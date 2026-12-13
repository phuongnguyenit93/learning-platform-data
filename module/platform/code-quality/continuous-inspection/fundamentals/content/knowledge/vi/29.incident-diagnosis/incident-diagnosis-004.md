# Báo cáo không khớp source hoặc bytecode của commit được quét

Một báo cáo kiểm tra chất lượng mã chỉ đáng tin khi kết quả được tạo từ đúng phiên bản mã nguồn mà nhóm muốn đánh giá. Trong pipeline, commit được checkout, source được build, bytecode được tạo, scanner được chạy và report được lưu qua nhiều bước. Nếu một bước sử dụng workspace, artifact hoặc metadata của commit khác, báo cáo có thể trỏ đến dòng mã không còn tồn tại, phát hiện vấn đề đã được sửa, bỏ sót vấn đề mới hoặc hiển thị kết quả không thể tái lập.

Sự cố này thường xuất hiện dưới dạng report không khớp source hoặc bytecode của commit được quét. Ví dụ, PR đang kiểm tra commit mới nhưng scanner đọc class file từ lần build trước; report coverage được tạo từ test chạy trên revision cũ; scanner phân tích source trong checkout hiện tại nhưng lại nạp bytecode từ thư mục cache; hoặc CI gửi sai commit SHA cho nền tảng phân tích. Các thành phần riêng lẻ có thể đều chạy thành công, nhưng chúng không còn mô tả cùng một revision.

Để chẩn đoán, cần truy vết toàn bộ chuỗi provenance: commit nào được checkout, source nào được build, compiler và dependency nào được dùng, bytecode nào được tạo, scanner đọc những đầu vào nào, report thuộc analysis run nào và nền tảng gắn report với SHA nào. Sau khi xác định được điểm lệch, nhóm phải tạo lại kết quả từ một checkout sạch và xác minh source, bytecode, report cùng thuộc một revision.

## Vì sao source và bytecode có thể không khớp?

Source code là đầu vào mà developer review và sửa. Bytecode hoặc compiled artifact là kết quả của quá trình biên dịch, có thể được scanner dùng để hiểu kiểu, symbol, call graph hoặc luồng dữ liệu. Hai dạng dữ liệu này liên quan trực tiếp nhưng không đồng nhất. Bytecode phụ thuộc source, compiler, compiler flags, dependency, annotation processor, generated source và các bước transform sau compile.

Một pipeline có thể tạo ra trạng thái không nhất quán khi:

- Checkout commit mới nhưng giữ lại thư mục build từ commit trước.
- Build chỉ compile phần thay đổi, còn class file của module khác vẫn cũ.
- Scanner chạy trước khi build hoàn tất.
- Job phân tích tải artifact từ một pipeline khác hoặc từ cache không được khóa theo commit.
- Build và scan chạy ở hai workspace khác nhau nhưng truyền nhầm đường dẫn.
- Một job tạo coverage report từ test cũ, job khác scan source mới.
- CI gửi branch hoặc commit SHA sai cho server.
- Source được checkout ở commit A nhưng bytecode được tạo từ commit B.
- Generated source hoặc bytecode enhancement được tạo từ cấu hình khác.
- Scanner nhận source path và binary path thuộc hai project/module khác nhau.

Những lỗi này có thể không làm pipeline thất bại. Scanner vẫn đọc được file và tạo report, nhưng kết quả có thể sai về vị trí, trạng thái finding, coverage hoặc khả năng phân tích ngữ nghĩa.

## Phân biệt các loại revision trong một lần phân tích

Trước khi điều tra, cần thống nhất các revision có liên quan. Trong PR pipeline, chúng không phải lúc nào cũng giống nhau:

- **Checkout revision:** commit thực tế được lấy về workspace của job.
- **Head SHA:** commit mới nhất của nhánh nguồn PR.
- **Base SHA:** commit của nhánh đích tại thời điểm phân tích.
- **Merge base:** commit chung được dùng để xác định phần thay đổi.
- **Synthetic merge SHA:** commit tạm do nền tảng CI tạo để kiểm tra kết quả ghép nhánh.
- **Build revision:** revision của source được dùng để tạo artifact.
- **Analyzed revision:** revision mà scanner hoặc nền tảng ghi nhận cho analysis run.
- **Report revision:** revision mà report như coverage, test result hoặc SARIF thực sự đại diện.

Một PR có thể được checkout dưới dạng synthetic merge commit. Khi đó head SHA và analyzed revision có thể khác nhau một cách hợp lệ. Điều quan trọng là pipeline phải ghi nhận quan hệ giữa chúng và bảo đảm build, scan, test report cùng sử dụng revision dự kiến.

Không nên chỉ ghi tên branch. Branch có thể được cập nhật, rebase hoặc force-push trong khi pipeline đang chạy. Commit SHA đầy đủ là định danh chính xác hơn để liên kết kết quả.

### Ví dụ metadata revision

~~~yaml
scm:
  repository: commerce-platform
  source_branch: feature/payment-validation
  target_branch: main
  head_sha: 4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6
  base_sha: 8b12f0a1d2c3e4f5a6b7c8d9e0f1a2b3c4d5e6f7
  merge_base_sha: 8b12f0a1d2c3e4f5a6b7c8d9e0f1a2b3c4d5e6f7
  checkout_sha: 4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6
  build_sha: 4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6
  analyzed_revision: 4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6
  coverage_report_sha: 4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6
~~~

Các giá trị trên chỉ minh họa cấu trúc. Trong hệ thống thật, lấy SHA từ checkout và metadata do CI provider cung cấp; không tự tạo hoặc suy đoán SHA.

## Triệu chứng thường gặp

Report không khớp source hoặc bytecode có thể được nhận biết qua các dấu hiệu:

| Triệu chứng | Khả năng liên quan |
|---|---|
| Finding trỏ đến dòng không tồn tại | Source và report thuộc revision khác nhau, hoặc line mapping không đúng |
| Finding đã sửa vẫn xuất hiện trên commit mới | Scanner dùng bytecode cũ, cache cũ hoặc analysis result cũ |
| Finding mới không xuất hiện dù source đã thay đổi | Module không được build/scan, bytecode cũ hoặc scope sai |
| Scanner báo thiếu class, symbol hoặc type | Bytecode không tồn tại, sai module hoặc classpath không đầy đủ |
| Source analysis và binary analysis cho kết quả khác thường | Source/binary không cùng revision hoặc khác compiler inputs |
| Coverage tăng/giảm đột ngột mà test không đổi | Coverage report thuộc commit khác hoặc report cũ được tái sử dụng |
| PR annotation xuất hiện ở file/dòng sai | Report revision, diff revision hoặc source path mapping không khớp |
| Kết quả khác nhau giữa hai runner | Workspace, cache, artifact hoặc biến CI khác nhau |
| Chạy lại cùng commit nhưng finding biến mất | Build không sạch, dependency hoặc artifact đầu vào không ổn định |
| Report gắn với SHA không phải commit đã checkout | Sai metadata SCM hoặc scanner nhận nhầm branch/PR context |

Một triệu chứng riêng lẻ chưa đủ kết luận nguyên nhân. Ví dụ, finding trỏ sai dòng cũng có thể do compiler không tạo debug line information, generated code mapping hoặc source map không đúng. Cần đối chiếu revision, artifact và vị trí trước khi sửa cấu hình.

## Chuỗi provenance cần truy vết

Một lần phân tích có thể được mô hình hóa theo chuỗi:

~~~text
Git event
  -> checkout revision
  -> source workspace
  -> build inputs
  -> compiled bytecode/artifacts
  -> tests and coverage reports
  -> scanner inputs
  -> analysis run
  -> uploaded report
  -> server-side project/branch/PR association
~~~

Mỗi mũi tên là một điểm có thể phát sinh sai lệch. Cần lưu metadata ở từng bước để biết các đầu vào có thuộc cùng revision hay không.

### Thông tin cần lưu tại từng bước

| Bước | Bằng chứng nên lưu |
|---|---|
| Git event | Repository, event ID, branch, PR/MR ID, head/base SHA |
| Checkout | Checkout SHA, working directory, trạng thái working tree |
| Source | Commit SHA, danh sách file hoặc manifest source, trạng thái generated code |
| Build | Build ID, build command, compiler/runtime, build status, dependency snapshot |
| Bytecode | Artifact ID, module, output path, build SHA, checksum nếu cần |
| Test | Test run ID, test suite, revision, trạng thái pass/fail/skip |
| Coverage | Report ID, generator version, revision, scope, report status |
| Scanner | Scanner version, analysis ID, source/binary paths, project key, branch/PR context |
| Upload | Artifact checksum, upload status, server task/analysis ID |
| Server result | Analyzed revision, branch/PR association, timestamp, quality gate status |

Không nhất thiết phải lưu nội dung source hoặc bytecode vào manifest. Thường chỉ cần định danh, đường dẫn, checksum và provenance để liên kết tới artifact đã được lưu theo chính sách.

## Quy trình chẩn đoán theo thứ tự

Khi phát hiện mismatch, hãy điều tra từ revision gốc tới report cuối cùng. Không bắt đầu bằng việc xóa cache hoặc chạy lại scanner một cách ngẫu nhiên, vì điều đó có thể làm mất bằng chứng của lần chạy lỗi.

### Bước 1: Ghi nhận analysis run đang có vấn đề

Thu thập:

- Analysis ID hoặc task ID trên nền tảng.
- Pipeline ID, job ID và attempt number.
- Repository và project key.
- Branch, PR/MR ID và commit SHA mà report hiển thị.
- Scanner version và thời điểm chạy.
- Link tới log, SARIF, coverage report và build artifact.
- Trạng thái run: complete, partial, failed, canceled hoặc error.

Giữ lại report gốc và log trước khi chạy lại. Nếu pipeline retry hoặc tạo report mới, không ghi đè artifact cũ.

### Bước 2: Xác nhận commit thực tế trong workspace

Kiểm tra commit mà job đã checkout. Trong Git, có thể dùng các lệnh sau trong workspace của pipeline:

~~~bash
git rev-parse HEAD
git status --short
git log -1 --format=%H
~~~

Kết quả SHA phải khớp với checkout revision được ghi trong metadata pipeline. Nếu working tree có thay đổi chưa commit, cần xác định đó là generated file hợp lệ, patch do pipeline áp dụng hay thay đổi ngoài dự kiến.

Với PR, so sánh thêm head SHA và base SHA từ event payload. Nếu CI checkout synthetic merge commit, ghi rõ SHA này và không coi việc nó khác head SHA là lỗi tự động.

### Bước 3: Kiểm tra source workspace

Xác nhận scanner đọc đúng thư mục chứa source của checkout vừa xác minh:

- Working directory có phải repository root hoặc module root dự kiến không?
- Source path có bị truyền từ biến CI cũ không?
- File đã sửa có tồn tại trong workspace không?
- Có nhiều checkout hoặc submodule cùng tên không?
- Có file được copy từ workspace khác không?
- Có generated source được tạo từ revision khác không?
- Exclusions có loại nhầm file cần phân tích không?

Với monorepo, kiểm tra từng module. Hai module có thể dùng cùng tên thư mục build nhưng nằm ở hai checkout hoặc hai workspace khác nhau.

### Bước 4: Xác nhận build revision

Build phải được thực hiện trên source workspace đã xác minh. Kiểm tra build log, task graph, checkout SHA và thời điểm tạo artifact.

Nếu build chạy trong job khác, cần xác nhận artifact được tạo từ cùng revision. Không chỉ dựa vào tên artifact hoặc branch label; dùng metadata như commit SHA, pipeline ID và checksum.

### Bước 5: Kiểm tra bytecode và classpath

Nếu scanner cần bytecode, xác nhận:

- Output directory thuộc đúng module.
- Class file được tạo trong lần build hiện tại.
- Không còn class file cũ từ build trước trong output directory.
- Classpath và dependency đúng với build.
- Scanner nhận đúng binary path.
- Các module phụ thuộc đã được build ở revision phù hợp.
- Compiler flags và language target được ghi nhận.

Có thể xem metadata file, thời gian tạo và checksum của artifact. Timestamp chỉ là dấu hiệu hỗ trợ, không phải bằng chứng đủ mạnh vì cache, copy hoặc clock skew có thể làm sai lệch thời gian. Nếu cần đối chiếu chặt, tạo checksum hoặc manifest artifact sau build.

### Bước 6: Kiểm tra test và coverage report

Coverage report phải được tạo từ test run trên cùng revision và binary tương ứng. Kiểm tra:

- Test job có checkout cùng SHA không?
- Report được tạo sau khi test hoàn tất không?
- Report có được lấy từ artifact của pipeline hiện tại không?
- Report path có trỏ vào workspace cũ hoặc cache không?
- Report có source path khớp với checkout không?
- Report có bị merge với dữ liệu của module/revision khác không?

Nếu test và scan chạy song song trên hai job, cần có dependency artifact rõ ràng. Không để scanner đọc report từ thư mục dùng chung mà job khác có thể ghi đè.

### Bước 7: Kiểm tra scanner invocation

Đọc lệnh scanner hoặc build plugin configuration đã được resolve:

- Project key có đúng không?
- Source và binary paths có đúng không?
- Branch/PR metadata có khớp event không?
- Report paths có đúng không?
- Scanner có đọc file cấu hình ở working directory dự kiến không?
- Có tham số CLI hoặc environment variable override giá trị trong file không?
- Có bật incremental analysis hoặc cache theo cách làm bỏ qua dữ liệu mới không?

Nếu log không hiển thị effective configuration, tạo manifest sanitized trước khi chạy để ghi lại giá trị đầu vào và nguồn cung cấp. Không in token hoặc secret.

### Bước 8: Xác nhận revision mà server ghi nhận

Sau khi scanner upload report, kiểm tra analysis ID/task ID và metadata server trả về:

- Project và branch được cập nhật.
- PR/MR ID nếu là phân tích PR.
- Revision/commit SHA được ghi nhận.
- Thời điểm xử lý report.
- Scanner task có hoàn tất hay không.
- Có report mới hơn ghi đè hoặc cập nhật cùng branch không?

Nếu server ghi SHA khác checkout/build SHA, kiểm tra SCM parameters và cách tích hợp CI provider. Nếu server nhận đúng SHA nhưng finding vẫn trỏ sai dòng, tiếp tục điều tra bytecode/source mapping và debug metadata.

## Nguyên nhân phổ biến và cách xác minh

### 1. Build output cũ còn trong workspace

Đây là nguyên nhân thường gặp khi runner tái sử dụng workspace. Source được cập nhật nhưng class file cũ vẫn còn trong thư mục output. Một incremental build có thể không xóa các class không còn tương ứng với source hiện tại.

Dấu hiệu:

- Finding vẫn xuất hiện sau khi source đã sửa.
- Class file có thời gian tạo trước checkout/build hiện tại.
- Build log chỉ compile một phần module.
- Chạy clean build làm kết quả thay đổi.

Cách xử lý:

1. Giữ lại artifact và log cũ để điều tra.
2. Xác nhận output directory và module bị ảnh hưởng.
3. Chạy clean build trong workspace cô lập.
4. So sánh checksum bytecode cũ và mới.
5. Chạy scanner trên binary mới và xác nhận finding.
6. Cấu hình clean/rebuild cho các job cần kết quả đầy đủ.

Không nhất thiết phải clean toàn bộ repository trong mọi pipeline nếu build system có incremental build đáng tin. Nhưng khi nghi ngờ artifact cũ, cần có một phép thử clean build để loại trừ nguyên nhân.

### 2. Artifact được tải từ pipeline hoặc commit khác

Pipeline có thể tải artifact bằng tên chung như latest, branch hoặc build-success. Nếu một pipeline khác hoàn thành sau, artifact được lấy có thể không thuộc commit đang scan.

Dấu hiệu:

- Artifact name đúng nhưng metadata commit không khớp.
- Build ID của artifact khác pipeline hiện tại.
- Hai job trên cùng branch chạy đồng thời.
- Report coverage hoặc bytecode có checksum khác lần build tương ứng.

Cách xử lý:

- Đặt tên artifact kèm pipeline ID và commit SHA.
- Truyền artifact ID cụ thể thay vì dùng latest.
- Gắn metadata revision trong manifest.
- Kiểm tra checksum sau khi tải.
- Từ chối artifact thiếu hoặc sai revision.

### 3. Scanner chạy trước khi build hoàn tất

Nếu scan job không phụ thuộc vào build job hoặc task compile, scanner có thể đọc class file cũ hoặc thư mục rỗng.

Dấu hiệu:

- Timestamp scanner start trước build finish.
- Build và scan chạy song song mà không có artifact dependency.
- Log scanner báo thiếu class hoặc dùng binary path không đầy đủ.

Cách xử lý:

- Khai báo dependency giữa build, test, coverage và scan jobs.
- Dùng artifact được publish sau khi build thành công.
- Kiểm tra job graph, không chỉ thứ tự hiển thị trong YAML.
- Fail preflight nếu required build artifact chưa tồn tại hoặc sai revision.

### 4. Source và binary path thuộc các module khác nhau

Trong monorepo hoặc build nhiều module, một tham số source root có thể trỏ đến module A trong khi binary path trỏ đến output của module B.

Dấu hiệu:

- Finding có tên class không tồn tại trong source module đang mở.
- Scanner báo thiếu symbol hoặc type.
- Cùng tên file xuất hiện ở nhiều module.
- Kết quả chỉ sai với một số module.

Cách xử lý:

- Lưu module ID cùng source path và binary path.
- Dùng build plugin có project/module metadata nếu phù hợp.
- Kiểm tra mapping source-to-binary theo module.
- Không dùng wildcard rộng nếu nó thu thập class từ nhiều module hoặc revision.
- Xác nhận dependency graph và classpath.

### 5. Branch hoặc commit metadata bị truyền sai

Scanner có thể phân tích đúng source nhưng gửi sai branch hoặc SHA cho server. Khi đó report được gắn vào branch/PR khác hoặc baseline new code bị tính sai.

Dấu hiệu:

- Analysis xuất hiện trên project hoặc branch không mong đợi.
- Server ghi commit SHA khác checkout.
- PR annotation không khớp diff hiện tại.
- Số issue new code bất thường.

Cách xử lý:

- Dùng metadata từ event hiện tại của CI provider.
- Tránh tự dựng branch name từ chuỗi có thể bị escape hoặc rút gọn.
- Kiểm tra head/base/merge-base theo đúng loại pipeline.
- Xác nhận server-side analysis metadata sau upload.

### 6. Shallow clone hoặc thiếu SCM history

Một checkout nông có thể thiếu lịch sử cần thiết để xác định blame, merge base hoặc thay đổi giữa các revision. Điều này có thể làm sai phân loại new code hoặc liên kết finding với commit.

Dấu hiệu:

- Scanner log cảnh báo thiếu blame/SCM data.
- Baseline branch không được tìm thấy.
- PR analysis xử lý toàn bộ code như new code hoặc không xác định được changed lines.

Cách xử lý:

- Lấy đủ lịch sử cần thiết theo yêu cầu scanner.
- Fetch base branch hoặc revision được dùng làm baseline.
- Kiểm tra merge base tồn tại trong local repository.
- Xác minh blame data trên file liên quan.

Không phải mọi phân tích đều cần full clone. Hãy lấy đúng lượng history mà sản phẩm yêu cầu và ghi nhận nếu SCM metadata không đầy đủ.

### 7. Generated source hoặc code transformation

Một số dự án tạo mã từ schema, annotation processor, protocol compiler, transpiler hoặc bytecode enhancement. Source được scanner đọc có thể là file sinh ra, trong khi bytecode được tạo sau một bước transform khác.

Dấu hiệu:

- Finding trỏ vào generated file hoặc line mapping không có source.
- Bytecode chứa class/method không tồn tại trong source checkout.
- Kết quả thay đổi khi chạy generator hoặc annotation processor.

Cách xử lý:

- Xác định rõ source gốc và generated source.
- Ghi phiên bản generator và input schema.
- Chạy generation trước compile theo đúng build lifecycle.
- Lưu output generator hoặc checksum khi cần tái lập.
- Cấu hình exclusions có chủ đích, tránh loại nhầm source cần kiểm tra.
- Dùng source map hoặc mapping do công cụ hỗ trợ nếu muốn hiển thị finding trên source gốc.

### 8. Compiler hoặc build flags khác nhau

Bytecode có thể khác dù source SHA giống nhau nếu compiler version, target level, optimization, annotation processor hoặc build profile khác nhau.

Dấu hiệu:

- Local và CI tạo bytecode khác nhau từ cùng commit.
- Một số warning hoặc symbol chỉ xuất hiện ở một môi trường.
- Compiler/runtime version trong log không khớp.

Cách xử lý:

- Khóa compiler và build tool version.
- Dùng wrapper hoặc container image có version/digest xác định.
- Lưu compiler flags và build profiles.
- Kiểm tra dependency lock và annotation processor.
- Tạo lại bytecode từ checkout sạch để so sánh.

### 9. Cache không được khóa theo đầu vào

Cache có thể chứa build output, dependency hoặc report. Nếu cache key không bao gồm các yếu tố cần thiết, pipeline có thể khôi phục artifact cũ.

Dấu hiệu:

- Lỗi chỉ xảy ra khi cache hit.
- Chạy với cache disabled cho kết quả khác.
- Cache key chỉ dựa trên branch hoặc tên job.

Cách xử lý:

- Bao gồm commit, lockfile, compiler version và build configuration cần thiết trong cache key.
- Tách cache dependency khỏi build output nếu vòng đời khác nhau.
- Không cache report có tính chất theo commit mà không gắn revision.
- Có đường chạy clean để kiểm chứng khi nghi ngờ cache.

### 10. Report được tái sử dụng hoặc merge sai

Coverage, test report hoặc SARIF có thể được tải từ artifact cũ hoặc gộp từ nhiều job. Nếu không kiểm tra provenance, report có thể đại diện cho revision khác.

Dấu hiệu:

- Report timestamp hoặc generator run không khớp pipeline.
- Report có file path/module không tồn tại trong checkout.
- Report checksum không đổi dù source/test đã thay đổi.

Cách xử lý:

- Gắn revision và run ID vào report manifest.
- Chỉ merge report từ các job cùng commit và cùng scope dự kiến.
- Fail hoặc đánh dấu partial khi thiếu module.
- Lưu report gốc trước khi merge để truy vết.

## Kiểm tra source và bytecode trong thực tế

Các bước cụ thể phụ thuộc ngôn ngữ và build tool. Mục tiêu là xác nhận source, compiled artifact và scanner input cùng đến từ một build.

### Kiểm tra repository và working tree

~~~bash
git rev-parse HEAD
git status --short
git diff --exit-code
~~~

Nếu pipeline cố ý áp patch hoặc tạo file trước build, hãy ghi nhận patch và trạng thái workspace. Không được giả định checkout SHA một mình mô tả toàn bộ source nếu working tree đã bị thay đổi.

### Kiểm tra build output

Với một dự án Java dùng Maven, một phép thử có thể là:

~~~bash
./mvnw clean verify
~~~

Với Gradle:

~~~bash
./gradlew clean build
~~~

Các lệnh này chỉ là ví dụ. Hãy dùng task chuẩn của dự án và bảo đảm nó tạo đủ bytecode/test report mà scanner yêu cầu. Nếu build có nhiều module, xác nhận toàn bộ module trong scope được xử lý.

### Kiểm tra class file

Trong dự án JVM, có thể dùng công cụ phù hợp như javap để kiểm tra class được tạo:

~~~bash
javap -classpath target/classes -c -l com.example.PaymentService
~~~

Thông tin bytecode và line number table có thể giúp kiểm tra method và dòng được ánh xạ. Tuy nhiên, javap không chứng minh class file thuộc commit nào. Cần kết hợp với build log, artifact manifest, checksum hoặc một clean build có provenance rõ ràng.

### Kiểm tra checksum artifact

Có thể tạo checksum cho artifact sau build và so sánh giữa producer job và scanner job. Ví dụ trên môi trường có sha256sum:

~~~bash
sha256sum target/classes/com/example/PaymentService.class
~~~

Checksum cho biết hai file có cùng nội dung hay không; nó không tự chứng minh nội dung đó được build từ commit nào. Vì vậy, cần ghi checksum cùng build ID, commit SHA, compiler version và module.

### Kiểm tra file mapping

Với scanner sử dụng source và binary cùng lúc, xác nhận:

- Source root tương ứng với module được build.
- Binary root chứa output của chính module đó.
- Package/class name khớp.
- Không có class file trùng tên từ module hoặc revision khác đứng trước trong classpath.
- Debug metadata đủ nếu scanner cần line mapping.
- Source map được tạo đúng nếu có transpilation hoặc bundling.

## Phân biệt source mismatch với line mapping mismatch

Hai sự cố này có thể trông giống nhau nhưng nguyên nhân khác nhau.

**Source mismatch** xảy ra khi source hoặc binary thuộc revision khác với revision được gắn cho report. Ví dụ, scanner đọc source mới nhưng class file cũ.

**Line mapping mismatch** xảy ra khi source và binary có thể cùng được build từ một revision, nhưng thông tin ánh xạ vị trí không còn chính xác hoặc không được tạo đúng. Ví dụ, compiler không giữ line number table, generated code không có source map hoặc scanner dùng source root sai.

| Dấu hiệu | Source/revision mismatch | Line mapping mismatch |
|---|---|---|
| Finding đã sửa vẫn còn | Thường gặp | Có thể xảy ra nếu vị trí sai |
| Class/method không có trong source hiện tại | Có thể | Có thể với generated code |
| SHA giữa checkout và build khác | Bằng chứng mạnh | Không nhất thiết |
| Source và bytecode cùng SHA nhưng line sai | Ít phù hợp | Có thể |
| Clean build trên cùng checkout sửa được | Thường có | Có thể nếu build bổ sung debug/source map |
| Source map/debug metadata thiếu | Không phải điều kiện bắt buộc | Bằng chứng liên quan |

Đừng sửa line offset thủ công để che mismatch. Hãy xác minh revision và mapping trước, sau đó cấu hình scanner/build đúng cách.

## Báo cáo coverage không khớp commit

Coverage thường được tạo bởi test runner hoặc coverage agent rồi được scanner nhập vào. Report có thể chứa đường dẫn source, class name, line coverage hoặc branch coverage. Nếu report được tạo từ commit khác, metric có thể phản ánh hành vi của mã cũ.

### Dấu hiệu

- Coverage thay đổi lớn mà không có thay đổi test hoặc source tương ứng.
- Report chứa file đã bị xóa hoặc đổi tên.
- Một file mới có coverage dù test chưa chạy qua file đó.
- Scanner cảnh báo không tìm thấy source file cho report.
- Coverage trên PR giống hệt lần chạy trước dù code đã thay đổi.

### Cách xác minh

1. Kiểm tra test job checkout SHA nào.
2. Kiểm tra coverage generator version và command.
3. Kiểm tra report creation time, artifact ID và checksum.
4. Xác nhận report được publish từ cùng pipeline/commit.
5. Kiểm tra source path trong report có khớp workspace scanner không.
6. Xác nhận report không bị merge với module hoặc run khác.
7. Chạy lại test và coverage từ checkout sạch nếu cần.

Không chuyển report missing thành coverage 0. Nếu report không thuộc đúng revision hoặc không đủ scope, đánh dấu metric không hợp lệ cho lần phân tích đó.

## SARIF và các report phân tích tĩnh

Với report dạng SARIF, cần kiểm tra các trường mô tả tool, invocation, result và location. SARIF có thể mang artifact URI, region, partial fingerprint và thông tin version control provenance nếu tool xuất các trường đó.

Những điểm cần xác minh:

- Tool name và version trong run.
- Invocation status và thời gian thực thi.
- Artifact URI có tương ứng với repository root không?
- Region line/column có thuộc revision đã phân tích không?
- Fingerprint có được tạo từ đúng finding và source context không?
- Version control provenance có repository URI và revision ID không?
- Report có bị ghép từ nhiều run khác nhau không?

Không phải mọi SARIF report đều chứa commit SHA hoặc fingerprint đầy đủ. Nếu thiếu, pipeline cần lưu metadata bên ngoài và liên kết report với analysis run cụ thể. Không suy đoán revision từ tên file report.

## Thiết lập CI để ngăn mismatch tái diễn

Một pipeline đáng tin cần truyền cùng một revision xuyên suốt checkout, build, test, scan và report. Nên thiết kế job graph sao cho artifact chỉ được tiêu thụ sau khi producer hoàn tất và provenance đã được xác minh.

### Nguyên tắc thiết kế

1. Xác định một analyzed revision cho mỗi pipeline run.
2. Checkout revision rõ ràng, không dùng branch name làm định danh duy nhất.
3. Build và test từ cùng checkout hoặc artifact có provenance xác minh được.
4. Không chia sẻ build output giữa các run nếu không khóa theo revision.
5. Scanner chỉ chạy sau khi required build artifacts đã sẵn sàng.
6. Coverage report phải đến từ test run của cùng revision.
7. Artifact name và manifest cần có pipeline ID, commit SHA và module.
8. Server metadata phải được đối chiếu sau upload.
9. Nếu có mismatch, fail hoặc đánh dấu run invalid thay vì công bố pass.
10. Giữ lại log và report gốc để điều tra.

### Ví dụ pipeline theo thứ tự phụ thuộc

~~~yaml
jobs:
  checkout-and-build:
    steps:
      - checkout:
          revision: $CI_COMMIT_SHA
      - run: git rev-parse HEAD
      - run: ./mvnw clean verify
      - publish:
          artifact: build-output
          metadata:
            commit_sha: $CI_COMMIT_SHA
            pipeline_id: $CI_PIPELINE_ID

  quality-analysis:
    needs: [checkout-and-build]
    steps:
      - checkout:
          revision: $CI_COMMIT_SHA
      - download:
          artifact: build-output
          require_matching_commit: $CI_COMMIT_SHA
      - run: ./scripts/verify-artifact-provenance.sh
      - run: ./scripts/run-quality-scanner.sh
      - run: ./scripts/verify-analysis-revision.sh
~~~

Đây là pseudoconfiguration mang tính minh họa, không phải YAML có thể chạy trên mọi CI provider. Cú pháp checkout, artifact dependency và biến pipeline cần thay bằng cú pháp thật của hệ thống đang dùng. Điều quan trọng là artifact consumer xác minh commit SHA và pipeline ID trước khi scan.

### Dùng workspace cô lập

Nếu runner tái sử dụng workspace, cần có cơ chế dọn build output hoặc tạo workspace riêng cho từng pipeline. Workspace cô lập giúp tránh file thừa từ run trước và giảm rủi ro hai job ghi đè cùng thư mục.

Nếu dùng cache, chỉ cache dữ liệu có thể tái sử dụng an toàn. Cache key cần phản ánh các đầu vào ảnh hưởng đến kết quả như lockfile, compiler version, build configuration và revision khi cache chứa artifact theo commit.

### Không dùng artifact latest

Tên artifact như latest, current hoặc branch-latest dễ dẫn đến race condition khi nhiều pipeline chạy đồng thời. Nên tải artifact theo ID hoặc theo bộ khóa gồm repository, commit SHA, pipeline ID và module.

Nếu CI provider không hỗ trợ truy xuất artifact theo các metadata đó, tạo manifest kèm checksum và xác minh ngay sau khi tải.

## Preflight kiểm tra revision trước scanner

Trước khi gọi scanner, có thể thêm bước preflight để xác nhận source và artifact đồng nhất.

Preflight nên kiểm tra:

- Checkout SHA bằng analyzed revision dự kiến.
- Build manifest ghi cùng SHA.
- Artifact ID thuộc pipeline hiện tại.
- Source và binary paths tồn tại.
- Required modules có output build.
- Checksum artifact khớp manifest producer.
- Coverage report thuộc cùng revision và test run.
- SCM metadata đủ cho branch/PR analysis.
- Không có working tree mutation không được khai báo.

Nếu một điều kiện bắt buộc không đạt, preflight nên dừng scanner hoặc đánh dấu analysis invalid theo policy. Không nên tiếp tục rồi tạo report có vẻ thành công nhưng thiếu tính nhất quán.

### Ví dụ manifest build artifact

~~~json
{
  "repository": "commerce-platform",
  "commit_sha": "4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6",
  "pipeline_id": "98142",
  "build_id": "98142-build",
  "module": "payment-service",
  "build_tool": "Maven",
  "compiler": "JDK 21",
  "artifact": "payment-service-classes.zip",
  "artifact_sha256": "example-checksum",
  "build_status": "success"
}
~~~

Checksum trong ví dụ chỉ là placeholder. Hệ thống thật cần tính checksum từ artifact thực và xác minh giá trị ở bước download. Manifest không thay thế chữ ký hoặc cơ chế bảo vệ artifact nếu threat model yêu cầu xác thực nguồn phát hành.

## Phân tích sự cố trong monorepo và multi-module

Monorepo làm tăng khả năng nhầm lẫn vì nhiều module có thể build ở các job khác nhau, dùng compiler hoặc dependency khác nhau và tạo artifact vào thư mục có tên tương tự.

Với mỗi module, nên lưu:

- Module ID và repository root.
- Source root.
- Build command/task.
- Compiler/runtime version.
- Dependency snapshot.
- Binary output path.
- Artifact ID/checksum.
- Commit SHA.
- Scanner scope và report status.

### Trường hợp module phụ thuộc

Nếu module A được build dựa trên module B, bytecode của B phải tương ứng với dependency revision mà A sử dụng. Có thể module B không nằm trong PR hiện tại nhưng artifact của nó vẫn phải được xác định rõ: được build từ cùng commit, được lấy từ dependency repository đã khóa version hay dùng artifact release đã phát hành.

Không nên trộn class file từ nhiều build không rõ nguồn vào cùng classpath. Khi dependency là artifact đã phát hành, lưu version và checksum thay vì giả định nó thuộc commit của repository hiện tại.

### Phân tích từng module khi tổng hợp report

Nếu một module build thất bại, report tổng thể phải cho biết module đó không được phân tích. Không nên báo toàn bộ run complete nếu một phần scope bắt buộc bị bỏ qua mà không có chính sách cho phép.

## Khi nào cần chạy clean build?

Clean build là phép kiểm tra hữu ích khi nghi ngờ stale artifact, nhưng không nhất thiết phải dùng cho mọi pipeline nếu chi phí quá lớn và incremental build đã được kiểm soát.

Nên chạy clean build khi:

- Finding không biến mất sau khi sửa code.
- Class file có timestamp hoặc checksum không khớp build hiện tại.
- Kết quả giữa runner khác nhau.
- Build task chỉ compile một phần module.
- Có generated source hoặc annotation processor thay đổi.
- Cache có dấu hiệu trả artifact cũ.
- Scanner báo symbol hoặc class không tương ứng source.

Sau khi clean build, so sánh kết quả với run ban đầu trên cùng commit và cùng scanner/profile. Nếu kết quả thay đổi, xác định chính xác artifact hoặc bước build nào đã gây lệch trước khi sửa pipeline lâu dài.

## Phân biệt lỗi dữ liệu với lỗi scanner

Không nên quy mọi mismatch cho scanner. Cần phân loại nguyên nhân:

| Nhóm nguyên nhân | Ví dụ | Bằng chứng |
|---|---|---|
| SCM metadata | Server nhận sai commit SHA | Checkout SHA và analyzed revision khác |
| Workspace | Source tree chứa thay đổi ngoài dự kiến | Git status hoặc file manifest |
| Build | Bytecode cũ hoặc build thiếu module | Build log, artifact timestamp/checksum |
| Dependency | Classpath dùng dependency khác | Lockfile/resolved dependency manifest |
| Cache/artifact | Tải nhầm output từ pipeline khác | Artifact ID, pipeline ID, checksum |
| Coverage/test | Report thuộc test run hoặc revision khác | Test run ID, report manifest |
| Source mapping | Line table/source map không chính xác | Debug metadata và source map |
| Scanner configuration | Sai source/binary/report path | Effective config và scanner log |
| Scanner defect | Cùng đầu vào hợp lệ nhưng output sai hoặc không ổn định | Reproducer nhỏ, run metadata và log đầy đủ |

Chỉ kết luận scanner defect sau khi đã xác minh đầu vào và cấu hình. Một reproducer nhỏ trên checkout sạch giúp nhà cung cấp hoặc nhóm phát triển scanner điều tra nhanh hơn.

## Tạo reproducer có thể tái lập

Khi nghi ngờ scanner xử lý sai dù source và bytecode đã khớp, hãy tạo một reproducer:

1. Chọn commit tối thiểu thể hiện lỗi.
2. Tạo checkout sạch đúng SHA.
3. Khóa build tool, compiler và dependency.
4. Chạy build theo command đã ghi.
5. Tạo manifest và checksum cho artifact.
6. Chạy scanner với cấu hình đã resolve.
7. Lưu log, report, analysis ID và server metadata.
8. Ghi expected result và actual result.
9. Lặp lại trên cùng điều kiện để kiểm tra tính ổn định.
10. Loại bỏ secret và dữ liệu nhạy cảm trước khi chia sẻ.

Một reproducer tốt phải nhỏ nhất có thể nhưng vẫn giữ nguyên điều kiện gây lỗi. Không gửi toàn bộ source repository hoặc dữ liệu production nếu một module mẫu đã đủ chứng minh vấn đề.

## Bảo toàn bằng chứng và tránh sửa sai dữ liệu

Khi xử lý mismatch, không xóa ngay workspace hoặc artifact của lần chạy lỗi. Bằng chứng có thể cần để tìm ra bước tạo ra dữ liệu sai.

Nên giữ:

- Pipeline log và job graph.
- Checkout SHA và trạng thái working tree.
- Build log và dependency snapshot.
- Bytecode artifact hoặc checksum.
- Test/coverage report gốc.
- Scanner invocation đã che secret.
- Scanner log và report gốc.
- Analysis ID và server-side metadata.
- Kết quả clean rebuild để đối chiếu.

Sau khi điều tra, có thể dọn artifact theo retention policy. Không lưu source, bytecode hoặc report lâu hơn mức cần thiết nếu chính sách dữ liệu yêu cầu giới hạn.

## Những sai lầm thường gặp khi chẩn đoán

- **Chỉ nhìn tên branch:** không xác định commit thực tế.
- **Tin rằng build thành công nghĩa là bytecode mới:** incremental build có thể giữ class cũ.
- **Chỉ kiểm tra source path:** bỏ qua binary path và classpath.
- **Dùng artifact latest:** tải nhầm artifact từ pipeline chạy đồng thời.
- **Chạy scanner song song với compile:** scanner đọc output chưa hoàn tất.
- **Không kiểm tra report coverage:** dùng report từ revision hoặc test run khác.
- **Xóa cache ngay lập tức:** mất bằng chứng cần thiết để tìm nguyên nhân.
- **Chỉ dựa vào timestamp:** không chứng minh artifact thuộc commit nào.
- **Coi head SHA luôn là analyzed SHA:** bỏ qua synthetic merge commit.
- **Bỏ qua shallow clone:** thiếu history làm sai blame hoặc new-code baseline.
- **Gộp report nhiều module mà không kiểm tra revision:** dữ liệu tổng hợp không nhất quán.
- **Sửa line offset thủ công:** che lỗi source mapping hoặc revision mismatch.
- **Đánh dấu run complete dù module bị bỏ qua:** tạo cảm giác phạm vi đã được quét đầy đủ.
- **Kết luận scanner defect quá sớm:** chưa loại trừ lỗi build, cache, dependency và metadata.
- **Không giữ report gốc:** không thể so sánh trước và sau khi sửa pipeline.

## Quy trình khắc phục và xác nhận sau sửa

Sau khi xác định nguyên nhân, thực hiện sửa đổi nhỏ nhất có thể và xác nhận bằng cùng commit:

1. Ghi nguyên nhân gốc và bằng chứng.
2. Sửa checkout, build dependency, artifact selection, scanner path hoặc SCM metadata tại đúng nguồn.
3. Tạo workspace sạch hoặc clean build khi cần.
4. Xác nhận source SHA, build SHA và report SHA khớp theo thiết kế.
5. Xác nhận bytecode được tạo trong build hiện tại.
6. Xác nhận test/coverage report thuộc đúng revision.
7. Chạy scanner và kiểm tra effective configuration.
8. Xác nhận server ghi đúng project, branch/PR và analyzed revision.
9. Mở finding đại diện và kiểm tra file/line mapping.
10. So sánh report trước/sau và lưu evidence.
11. Thêm kiểm tra hồi quy vào CI để ngăn lỗi tái diễn.

Không chỉ xác nhận pipeline xanh. Cần xác minh nội dung report đã đúng với source và artifact, vì pipeline có thể trả exit code thành công dù phân tích sai revision.

## Checklist chẩn đoán source/bytecode mismatch

- [ ] Đã lưu analysis ID, pipeline ID, job ID và report gốc.
- [ ] Đã xác định repository, head SHA, base SHA, merge base và analyzed revision.
- [ ] Checkout SHA đã được xác minh trong workspace.
- [ ] Working tree không có thay đổi ngoài dự kiến.
- [ ] Scanner đọc đúng source root và module.
- [ ] Build được thực hiện trên đúng checkout revision.
- [ ] Build tool, compiler, flags và dependency được ghi nhận.
- [ ] Bytecode/binary path thuộc đúng module và build hiện tại.
- [ ] Không có class file cũ hoặc artifact từ pipeline khác.
- [ ] Artifact ID, pipeline ID, commit SHA và checksum được đối chiếu.
- [ ] Scanner chạy sau khi build và required report hoàn tất.
- [ ] Test/coverage report thuộc cùng revision và test run.
- [ ] Source path, binary path và source mapping khớp.
- [ ] Branch/PR metadata và server-side analyzed revision chính xác.
- [ ] Scope/module bị bỏ qua được thể hiện rõ.
- [ ] Clean build hoặc reproducer đã được dùng khi cần.
- [ ] Nguyên nhân gốc được xác nhận bằng bằng chứng.
- [ ] CI có preflight hoặc artifact validation để ngăn tái diễn.

## Kết luận

Báo cáo không khớp source hoặc bytecode thường bắt nguồn từ việc các bước checkout, build, test, artifact transfer, scanner và upload không cùng đại diện cho một revision. Chẩn đoán cần bắt đầu bằng việc ghi nhận analysis run và xác minh checkout SHA, sau đó lần theo source workspace, build inputs, bytecode, coverage report, scanner invocation và metadata mà server lưu. Clean build, artifact manifest, checksum và source mapping là các bằng chứng hữu ích để phân biệt stale artifact, sai workspace, sai SCM metadata và lỗi scanner thực sự. Pipeline nên gắn artifact với commit SHA và pipeline ID, kiểm tra provenance trước khi scan, tránh dùng artifact latest và không báo kết quả complete khi phạm vi bắt buộc chưa được phân tích. Khi mỗi report được liên kết rõ với source, bytecode và commit tương ứng, nhóm có thể tin cậy finding, coverage và quality gate hơn, đồng thời tái lập được sự cố khi cần điều tra.
