# Build xanh nhưng bước phân tích chưa thực sự chạy

Một pipeline có thể kết thúc với trạng thái `success` trong khi bước phân tích chất lượng mã chưa hề được thực thi. Build và unit test có thể hoàn tất bình thường, nhưng scanner bị bỏ qua do điều kiện workflow, task phân tích không được gọi, job bị đánh dấu không bắt buộc hoặc lỗi của scanner bị che thành cảnh báo. Kết quả là PR có màu xanh nhưng không có bằng chứng rằng mã mới đã được kiểm tra bằng rule và Quality Profile đã thống nhất.

Đây là một sự cố về tính đầy đủ của kiểm tra (check coverage), không đơn thuần là lỗi giao diện. Trạng thái build thành công chỉ chứng minh những bước thực sự chạy đã đạt theo cách chúng được cấu hình. Nó không chứng minh mọi bước phân tích bắt buộc đã chạy, đã phân tích đúng source, đã gửi report lên máy chủ hoặc Quality Gate đã được đánh giá.

Khi gặp hiện tượng này, cần lần theo chuỗi bằng chứng từ trigger đến job, lệnh scanner, report, analysis task và required status check. Không kết luận chỉ từ màu xanh tổng thể hoặc việc dashboard vẫn hiển thị kết quả cũ. Một kết quả đáng tin phải gắn với đúng repository, commit SHA, phạm vi source, phiên bản công cụ và lần chạy CI hiện tại.

## Phân biệt build thành công và phân tích thành công

Build, test, static analysis và Quality Gate là các hoạt động liên quan nhưng có mục tiêu và trạng thái riêng.

| Hoạt động | Điều nó chứng minh | Điều nó không tự chứng minh |
|---|---|---|
| Compile/build | Mã đã được biên dịch hoặc đóng gói theo các task đã chạy. | Scanner đã chạy hoặc mọi rule chất lượng đã được đánh giá. |
| Unit/integration test | Các test thực sự được phát hiện và thực thi đã đạt. | Static analysis, security scan hoặc coverage gate đã hoàn tất. |
| Scanner execution | Lệnh phân tích đã được khởi chạy và thực hiện theo cấu hình. | Report đã được upload, xử lý xong hoặc gate đã pass. |
| Report upload | Kết quả phân tích đã được gửi tới hệ thống đích. | Máy chủ đã xử lý report hoặc kết quả thuộc đúng PR/head SHA. |
| Analysis processing | Máy chủ đã xử lý snapshot và tạo kết quả. | Quality Gate đã đạt hoặc required check đã chặn merge đúng cách. |
| Quality Gate | Các điều kiện gate đã được đánh giá trên snapshot cụ thể. | Những kiểm tra khác ngoài phạm vi gate cũng đã chạy. |
| Required status check | Nền tảng SCM nhận trạng thái từ check được cấu hình. | Check đó thực sự đại diện cho phân tích hiện tại nếu cấu hình sai hoặc kết quả stale. |

Vì vậy, cần xem đây là một chuỗi các điều kiện độc lập. Nếu pipeline chỉ kiểm tra `build == success`, nó có thể bỏ sót hoàn toàn bước phân tích. Nếu scanner upload thành công nhưng máy chủ xử lý bất đồng bộ, trạng thái cuối cùng vẫn có thể đang chờ. Nếu gate pass dựa trên snapshot cũ, PR vẫn chưa có bằng chứng cho commit hiện tại.

## Dấu hiệu nhận biết phân tích chưa chạy

Các biểu hiện thường gặp:

- Pipeline tổng thể xanh nhưng không có job hoặc step mang tên scanner/analyze.
- Job phân tích hiển thị `skipped`, `not run`, `neutral`, `cancelled` hoặc trạng thái tương đương.
- Log không có dòng xác nhận scanner bắt đầu, phiên bản công cụ hoặc project key.
- Không có analysis/task ID mới sau thời điểm commit.
- Dashboard server vẫn hiển thị thời gian phân tích cũ.
- PR không có finding mới dù commit thay đổi nhiều mã nguồn thuộc phạm vi phân tích.
- Coverage, duplication hoặc complexity không được cập nhật.
- Scanner có chạy nhưng báo không tìm thấy source, report hoặc module cần phân tích.
- Lệnh scanner thất bại nhưng pipeline vẫn xanh vì lỗi được bỏ qua.
- Required check không xuất hiện, có tên khác hoặc đang trỏ tới job không thực hiện analysis.

Không phải mọi trường hợp không có finding đều là lỗi. Một commit chỉ thay đổi tài liệu hoặc file ngoài source scope có thể hợp lệ không tạo finding mới. Cần phân biệt “phân tích đã chạy và không phát hiện vấn đề” với “phân tích không chạy hoặc không có đủ dữ liệu”.

## Chuỗi thực thi cần xác minh

Để xác định analysis thực sự diễn ra, kiểm tra lần lượt các mắt xích:

```text
Commit / Pull Request event
          |
          v
Workflow được kích hoạt?
          |
          v
Job phân tích có được lập lịch?
          |
          v
Điều kiện job có cho phép chạy?
          |
          v
Scanner command/task có được gọi?
          |
          v
Scanner đọc đúng source, config và report?
          |
          v
Report được upload với đúng project và commit?
          |
          v
Máy chủ xử lý analysis task?
          |
          v
Quality Gate được đánh giá?
          |
          v
Required status check chặn merge đúng cách?
```

Mỗi mũi tên là một điểm có thể đứt. Ví dụ, workflow có thể chạy nhưng job bị skip; job có thể chạy nhưng task scanner không nằm trong build lifecycle; scanner có thể upload report nhưng report bị từ chối vì project key sai; server có thể xử lý xong nhưng CI không đợi kết quả gate.

## Nguyên nhân 1: Workflow hoặc job không được kích hoạt

### Trigger không bao phủ event thực tế

Workflow có thể chỉ chạy trên `push` vào nhánh chính mà không chạy trên `pull_request`, hoặc chỉ theo dõi một số loại event. Khi PR được mở, đồng bộ commit, reopen hoặc cập nhật target branch, trigger có thể không khớp.

Kiểm tra:

- Event thực tế là `push`, `pull_request`, merge queue, scheduled hay workflow dispatch?
- Workflow có khai báo đúng loại event và action cần thiết không?
- Có giới hạn branch/tag khiến PR branch không được bao phủ không?
- Có trigger riêng cho fork hoặc repository nội bộ không?
- Workflow có bị tắt, đổi tên hoặc không được nhận diện do file nằm sai vị trí không?

Tên event và cách xử lý PR khác nhau giữa các CI provider. Đối chiếu log event và tài liệu của nền tảng đang dùng thay vì giả định một cấu hình dùng được ở mọi nơi.

### Path filter bỏ qua workflow hoặc job

Một số pipeline chỉ chạy khi file thuộc một số đường dẫn thay đổi. Nếu pattern không bao phủ source, build file hoặc scanner config, workflow phân tích có thể không chạy.

Ví dụ, path filter chỉ theo dõi `src/**` nhưng thay đổi ở `pom.xml`, `build.gradle`, thư mục shared library hoặc scanner properties lại ảnh hưởng đến kết quả. Một thay đổi dependency hoặc Quality Profile integration có thể cần phân tích dù không có file source nào thay đổi.

Kiểm tra cả trường hợp ngược lại: workflow chạy do thay đổi tài liệu, nhưng job phân tích bị skip theo điều kiện `if` dựa trên danh sách file. Nếu chính sách yêu cầu required check luôn có kết quả, cần một check tổng hợp luôn báo rõ `not applicable` theo policy hoặc yêu cầu analysis, thay vì để trạng thái thiếu bị hiểu nhầm.

### Branch filter hoặc PR condition không khớp

Các điều kiện như branch pattern, target branch, draft status, fork status hoặc label có thể làm job không chạy. Một biểu thức điều kiện sai hoặc tham chiếu sai context có thể luôn trả false.

Kiểm tra giá trị thực tế của:

- Source/head branch và target/base branch.
- Event name/action và PR number.
- Draft/ready-for-review state.
- Actor hoặc repository owner nếu workflow có phân nhánh quyền.
- Output của job xác định file thay đổi.
- Biến và context được dùng trong biểu thức điều kiện.

Nếu một điều kiện chỉ dành cho tiết kiệm tài nguyên, xác nhận nó không vô tình loại bỏ các PR cần gate bắt buộc.

## Nguyên nhân 2: Job bị skip do điều kiện hoặc dependency

Một job có thể xuất hiện trong workflow graph nhưng không chạy do `if`, `needs`, path filter hoặc điều kiện từ job trước. Build job thành công không đảm bảo job phân tích được lập lịch.

Ví dụ pseudocode:

```yaml
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: ./mvnw -B verify

  analyze:
    needs: build
    if: ${{ needs.build.outputs.analysis_required == 'true' }}
    runs-on: ubuntu-latest
    steps:
      - run: ./mvnw -B sonar:sonar
```

Nếu `analysis_required` không được tạo, tên output sai hoặc giá trị không đúng chính xác `true`, job `analyze` có thể bị bỏ qua dù build pass. Cần kiểm tra output thực tế và biểu thức điều kiện.

### Job phụ thuộc vào job bị skip

Khi một job dùng `needs` phụ thuộc vào job khác bị skip hoặc thất bại, job đó có thể không chạy theo mặc định của nền tảng. Điều này thường xảy ra khi có nhiều tầng điều kiện: detect-changes → build → analyze → aggregate.

Vẽ lại đồ thị phụ thuộc và xác định trạng thái từng node. Không chỉ nhìn job build. Nếu job phát hiện file thay đổi bị skip hoặc output rỗng, job analyze có thể bị loại bỏ theo chuỗi.

### Điều kiện `always()` và tổng hợp kết quả

Một bước tổng hợp thường cần chạy để báo cáo ngay cả khi một nhánh upstream thất bại. Tuy nhiên, dùng `always()` không tự bảo đảm gate đúng. Job tổng hợp phải đọc trạng thái của mọi job bắt buộc và trả failure khi phân tích bị skip, error hoặc thiếu report.

Ví dụ logic:

```text
if analysis is required:
    require analyze_job == success
    require analysis_report exists
    require analysis_task completed
    require quality_gate == passed
else:
    record explicit not-applicable reason
```

Trạng thái `skipped` không được tự động đổi thành `success` nếu phân tích là điều kiện bắt buộc. Với kiểm tra thực sự không áp dụng, phải có tiêu chí rõ ràng và bằng chứng về lý do không áp dụng.

## Nguyên nhân 3: Build chạy nhưng task scanner không được gọi

Đây là nguyên nhân phổ biến khi nhóm cho rằng lệnh build tự động bao gồm static analysis.

### Maven

`mvn verify` chạy các phase trong Maven lifecycle tới `verify`, nhưng không tự động có nghĩa SonarScanner đã được gọi. Nếu cấu hình không bind goal phân tích vào lifecycle, cần gọi goal scanner riêng hoặc dùng lệnh tích hợp đã được nhóm chuẩn hóa.

Ví dụ minh họa:

```bash
./mvnw -B clean verify sonar:sonar
```

Lệnh này chạy verify rồi gọi goal `sonar:sonar` theo cấu hình plugin tương ứng. Cần xác nhận phiên bản scanner, server và tham số project/branch/PR phù hợp. Không chỉ dựa vào exit code của `verify` để kết luận analysis đã chạy.

Nếu scanner được cấu hình trong profile Maven, profile đó có thể không được kích hoạt trong CI. Kiểm tra `-P`, active profiles, parent POM, plugin management và effective POM. Một plugin chỉ được khai báo trong `pluginManagement` nhưng không được đưa vào `plugins` theo cách cần thiết có thể không được thực thi như kỳ vọng.

### Gradle

`./gradlew build` chỉ chạy các task nằm trong task graph của `build`. Nếu task scanner như `sonar` không được phụ thuộc hoặc gọi riêng, analysis có thể không chạy.

Ví dụ minh họa:

```bash
./gradlew clean build sonar
```

Lệnh này yêu cầu Gradle thực thi cả `build` và task `sonar`, cùng các dependency của chúng theo plugin đã áp dụng. Tên task và cách cấu hình phụ thuộc plugin/version. Kiểm tra task graph bằng `./gradlew tasks` hoặc `./gradlew sonar --dry-run` khi phù hợp, nhưng nhớ rằng dry-run chỉ cho biết task graph dự kiến, không chứng minh scanner đã thực thi.

### Lint và analyzer độc lập

Lint, formatter check, SAST, dependency scan hoặc analyzer chuyên biệt có thể là command riêng. Build thành công không tự gọi chúng trừ khi pipeline đã khai báo. Kiểm tra script wrapper có thực sự gọi từng lệnh và có truyền exit code về shell hay không.

Một script có thể chỉ in “Starting analysis” nhưng không chạy scanner, hoặc gọi lệnh ở background mà không đợi kết thúc. Cần xác nhận process đã chạy, exit code được thu thập và output/report được tạo.

## Nguyên nhân 4: Lỗi scanner bị che thành trạng thái xanh

Pipeline có thể chạy scanner nhưng bỏ qua lỗi. Các mẫu thường gặp:

```bash
# Anti-pattern: lỗi scanner bị bỏ qua
./scanner analyze || true
```

```bash
# Anti-pattern: chạy scanner rồi ép shell trả về success
./scanner analyze
echo "analysis finished"
exit 0
```

```yaml
# Ví dụ cấu hình cần xem xét: lỗi step được cho phép
continue-on-error: true
```

Trong CI khác có thể có `allow_failure: true`, `warn`, `soft_fail`, `ignore_errors` hoặc tùy chọn tương đương. Những cơ chế này có thể phù hợp với kiểm tra advisory trong giai đoạn rollout, nhưng không được dùng cho check bắt buộc mà không có bước tổng hợp chuyển kết quả thành quyết định đúng.

Kiểm tra:

- Exit code thực tế của scanner process.
- Exit code của shell script hoặc wrapper.
- Cấu hình `continue-on-error`/`allow_failure`.
- Pipeline có dùng `|| true`, `; exit 0`, `catch` rồi bỏ qua lỗi hay không.
- Job có đánh dấu warning nhưng summary lại coi warning là pass không.
- Scanner có timeout, out-of-memory hoặc bị kill mà wrapper vẫn trả success không.

Với PowerShell, kiểm tra cách script xử lý `$LASTEXITCODE` và `$ErrorActionPreference`; một native executable trả non-zero có thể không được truyền đúng qua các lệnh tiếp theo nếu script không kiểm tra. Với Bash, dùng `set -e` phù hợp và vẫn xử lý rõ các pipeline/command substitution có thể làm mất exit status.

## Nguyên nhân 5: Scanner chạy nhưng phân tích sai hoặc không có dữ liệu

Có thể thấy log scanner nhưng không có analysis hữu ích. Những trường hợp cần phân biệt:

- Scanner chạy trên thư mục sai hoặc checkout thiếu source.
- `sonar.sources` hoặc cấu hình tương đương không bao gồm module cần phân tích.
- File exclusions loại bỏ toàn bộ source.
- Build chưa tạo bytecode/classpath mà analyzer cần.
- Coverage report path sai hoặc report chưa được tạo.
- Project key, branch hoặc PR metadata sai.
- Scanner chạy ở chế độ validate/configuration nhưng không upload report.
- Scanner không có quyền kết nối server hoặc upload bị từ chối.
- Report được tạo nhưng rỗng, sai định dạng hoặc không khớp source revision.

Một dòng log “scanner started” chưa đủ. Hãy xác minh số file được phân tích, module được nhận diện, report được tạo, upload thành công và server tạo analysis task mới.

### Kiểm tra phạm vi source và test

Ghi nhận source roots, test roots, include/exclude patterns và module mapping. Nếu scanner báo zero source files hoặc số file thấp bất thường, điều tra path, working directory, case sensitivity và cấu hình đa module.

Generated code, vendor code và test source có thể được loại trừ theo policy, nhưng exclusion cần có lý do và không được vô tình loại bỏ toàn bộ phần mã mới. So sánh số file được scanner xử lý với số file dự kiến từ repository.

### Kiểm tra coverage report

Nếu Quality Gate yêu cầu coverage, xác minh test thực sự tạo execution data và report, report được upload/nhập thành công, mapping source đúng và snapshot thuộc đúng commit. Không coi report cũ trong workspace hoặc artifact store là report mới của PR hiện tại.

## Nguyên nhân 6: Analysis đã upload nhưng máy chủ chưa xử lý hoặc gate chưa được chờ

Một số nền tảng nhận report rồi xử lý bất đồng bộ. Scanner có thể kết thúc sau khi upload, trong khi server-side analysis task còn pending hoặc failed. Nếu pipeline không chờ trạng thái xử lý và Quality Gate, build có thể xanh trước khi có quyết định chất lượng cuối cùng.

Phân biệt các trạng thái:

1. Scanner process đã khởi chạy.
2. Report được tạo.
3. Report upload thành công.
4. Server nhận task/analysis ID.
5. Server xử lý task thành công.
6. Quality Gate được đánh giá.
7. CI nhận và công bố kết quả gate cho đúng PR/commit.

Nếu sản phẩm hỗ trợ chế độ chờ gate, cấu hình CI để đợi và trả trạng thái phù hợp. Ví dụ, một số phiên bản SonarScanner hỗ trợ `sonar.qualitygate.wait=true` để chờ Quality Gate; cần kiểm tra khả năng tương thích và timeout theo phiên bản đang dùng. Không nên giả định mọi scanner hoặc server đều dùng cùng tham số.

Khi server xử lý thất bại, kiểm tra analysis task ID, server log/quản trị console nếu có quyền, project key, license/quota, plugin compatibility và lỗi report. Không dùng gate result của lần phân tích trước để thay cho task hiện tại.

## Nguyên nhân 7: Required status check không đại diện cho analysis

Ngay cả khi scanner chạy đúng, PR vẫn có thể merge nếu status check được cấu hình sai.

Các tình huống thường gặp:

- Branch protection yêu cầu check tên cũ trong khi workflow đã đổi tên.
- Check bắt buộc trỏ tới job build, không phải job analysis hoặc aggregate.
- Analysis job bị skip nhưng check tổng hợp vẫn xanh.
- Check được gửi từ một commit SHA khác với head hiện tại.
- Workflow có nhiều job cùng tên/context gây nhầm lẫn.
- PR có check pass từ lần chạy cũ trong khi lần chạy mới chưa hoàn tất.
- Required check không được cấu hình cho nhánh đích hoặc ruleset đang áp dụng.

Hãy xác minh status check name/context, source app/provider, commit SHA, run ID và branch protection/ruleset. Nên dùng một check tổng hợp ổn định, chỉ pass khi tất cả điều kiện bắt buộc đã hoàn tất và gate pass.

## Quy trình chẩn đoán theo bằng chứng

Khi build xanh nhưng nghi ngờ analysis chưa chạy, thực hiện tuần tự:

### Bước 1: Chốt đúng lần chạy

Ghi lại repository/project, PR ID, source/head SHA, base SHA, branch, CI provider, workflow run ID và thời điểm. Nếu PR đã có commit mới, phân biệt run hiện tại với run cũ đã bị superseded.

### Bước 2: Kiểm tra workflow và trigger

Mở event payload và workflow graph. Xác nhận workflow được kích hoạt, đúng event/action, branch và path filter. Nếu workflow không chạy, điều tra trigger trước khi xem scanner.

### Bước 3: Kiểm tra trạng thái từng job/step

Ghi nhận `success`, `failure`, `skipped`, `cancelled`, `neutral`, `timed out` hoặc trạng thái tương đương. Tìm job analysis và job tổng hợp. Nếu không có job, kiểm tra workflow definition; nếu có nhưng skip, kiểm tra điều kiện và dependency.

### Bước 4: Xác minh scanner command/task

Đọc log thực thi, không chỉ đọc summary. Xác nhận lệnh scanner đã được gọi, process kết thúc, exit code được giữ lại và đúng phiên bản công cụ được dùng. Kiểm tra task graph của Maven/Gradle nếu scanner được tích hợp qua build tool.

### Bước 5: Xác minh dữ liệu đầu vào

Kiểm tra checkout SHA, working directory, source scope, exclusions, build output, classpath, test report và coverage report. So sánh số file/module dự kiến với số file/module scanner thực sự xử lý.

### Bước 6: Xác minh upload và server task

Tìm analysis/task ID mới, thời điểm upload, trạng thái xử lý và project/branch/PR mapping. Nếu không có task mới, điều tra scanner upload hoặc cấu hình kết nối. Nếu task lỗi, lấy thông báo cụ thể từ hệ thống.

### Bước 7: Xác minh Quality Gate

Đảm bảo gate result thuộc analysis ID và commit SHA hiện tại. Kiểm tra từng điều kiện, metric, new-code baseline và trạng thái dữ liệu thiếu. Không dùng dashboard snapshot cũ làm bằng chứng.

### Bước 8: Xác minh required check và merge policy

Đối chiếu check name/context, provider, commit SHA và branch protection/ruleset. Kiểm tra check tổng hợp có thể pass khi analysis bị skip hay không.

### Bước 9: Chạy lại có kiểm soát

Sau khi ghi nhận bằng chứng ban đầu, chạy lại analysis trên cùng commit với lệnh chuẩn và không bỏ qua lỗi. Nếu PR head đã thay đổi, chạy trên head SHA mới và đánh dấu run cũ là stale/superseded.

### Bước 10: Ghi nguyên nhân và phòng ngừa

Phân loại root cause: trigger, condition, task wiring, swallowed failure, input/scope, upload/server processing hoặc required check. Sửa cấu hình tại nguồn, thêm kiểm thử workflow và lưu bằng chứng xác nhận.

## Mẫu bằng chứng cần thu thập

| Bằng chứng | Câu hỏi cần trả lời |
|---|---|
| Event payload | Workflow được kích hoạt bởi event nào, PR/branch nào? |
| Workflow graph | Job analysis có tồn tại và được lập lịch không? |
| Job/step result | Job chạy, skip, cancel hay fail? |
| Command log | Scanner/task có thực sự được gọi không? |
| Exit code | Lỗi scanner có được truyền lên job không? |
| Tool version | Scanner, plugin, JDK và build tool nào đã chạy? |
| Source SHA | Scanner đã checkout đúng commit chưa? |
| Source/file count | Có file và module thuộc phạm vi cần phân tích không? |
| Report metadata | Coverage/test/analysis report được tạo lúc nào, từ run nào? |
| Upload response | Server có nhận report và cấp analysis/task ID không? |
| Server task result | Analysis xử lý thành công hay thất bại? |
| Quality Gate result | Gate nào, điều kiện nào và metric nào được đánh giá? |
| SCM status check | Check nào được công bố cho SHA nào? |
| Branch protection/ruleset | Merge có thực sự yêu cầu check analysis không? |

Không thu thập hoặc chia sẻ token, mật khẩu hay giá trị secret khi gửi log. Redact dữ liệu nhạy cảm trước khi đính kèm bằng chứng vào ticket.

## Ví dụ cấu hình: bảo đảm analysis job không bị skip âm thầm

Ví dụ dưới đây dùng GitHub Actions để minh họa một check tổng hợp. Cần điều chỉnh tên job, quyền, scanner và biểu thức theo repository thực tế.

```yaml
name: Build and quality

on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./mvnw -B clean verify

  analysis:
    needs: build
    if: ${{ always() && needs.build.result == 'success' }}
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./mvnw -B sonar:sonar

  quality-required:
    if: ${{ always() }}
    needs: [build, analysis]
    runs-on: ubuntu-latest
    steps:
      - name: Enforce required results
        env:
          BUILD_RESULT: ${{ needs.build.result }}
          ANALYSIS_RESULT: ${{ needs.analysis.result }}
        run: |
          test "$BUILD_RESULT" = "success"
          test "$ANALYSIS_RESULT" = "success"
```

Ví dụ này cho thấy job `analysis` phụ thuộc build và job `quality-required` được yêu cầu chạy để tổng hợp trạng thái. Nếu build fail, analysis không chạy và aggregate fail vì kết quả analysis không phải success. Nếu analysis bị skip hoặc fail, aggregate cũng fail.

Đây chưa phải workflow hoàn chỉnh cho mọi dự án. Cần lưu ý:

- Nếu scanner cần bytecode, phải bảo đảm job analysis có đúng build output. Hai job runner riêng không tự chia sẻ workspace; cần build lại hoặc truyền artifact có kiểm soát.
- Nếu scanner upload report nhưng Quality Gate được xử lý bất đồng bộ, bước analysis cần đợi gate hoặc aggregate cần kiểm tra gate status qua cơ chế tích hợp của nền tảng.
- Với path filter hợp lệ, cần có cách thể hiện `not applicable` rõ ràng và được policy cho phép; không để job bắt buộc bị skip rồi aggregate vẫn pass.
- Trong môi trường bảo mật chặt, pin action theo full commit SHA thay vì tag minh họa `@v4`.
- Nếu PR từ fork không được cấp credential server, thiết kế token/permission phù hợp; không cấp secret ghi hoặc quyền đặc quyền cho mã PR chỉ để làm scanner chạy.
- `needs.build.result` và `needs.analysis.result` là trạng thái job; chúng không tự chứng minh server đã xử lý report hoặc gate đã pass nếu scanner command không đợi kết quả đó.

Với các CI provider khác, áp dụng cùng nguyên tắc: job tổng hợp phải chờ các job bắt buộc, đọc trạng thái thật và thất bại khi analysis bị thiếu, skip hoặc error.

## Ví dụ: Maven build xanh nhưng Sonar analysis không có snapshot mới

Một repository chạy lệnh sau trong CI:

```bash
./mvnw -B clean verify
```

Build và test thành công. Tuy nhiên, dashboard chất lượng vẫn hiển thị analysis từ ngày hôm trước. Điều tra cho thấy pipeline nghĩ `verify` đã bao gồm scanner, nhưng goal phân tích không được bind vào lifecycle. Không có scanner process, không có upload và không có analysis task mới.

Nhóm sửa bước CI thành lệnh chuẩn có gọi scanner:

```bash
./mvnw -B clean verify sonar:sonar
```

Sau đó xác minh log có scanner version, project key và upload response; server tạo analysis task mới cho đúng commit; Quality Gate hoàn tất; required check tổng hợp phản ánh trạng thái gate. Build xanh trước đây chỉ chứng minh compile/test, không chứng minh phân tích đã chạy.

## Ví dụ: scanner fail nhưng pipeline vẫn xanh

Một script gọi scanner trong chế độ advisory:

```bash
./scanner analyze || true
```

Scanner thất bại vì token hết hạn, nhưng shell tiếp tục và trả exit code 0. Job CI được đánh dấu success. Dashboard không có analysis mới, nhưng PR vẫn được merge do branch protection chỉ yêu cầu job này.

Nhóm xử lý bằng cách bỏ cơ chế nuốt lỗi cho check bắt buộc, đưa token vào secret store với quyền tối thiểu, kiểm tra upload response và tạo aggregate check yêu cầu analysis hoàn tất. Nếu tổ chức đang rollout và cho phép advisory, trạng thái đó phải được thể hiện riêng, không được đặt tên hoặc dùng như required Quality Gate.

## Những anti-pattern cần loại bỏ

- Chỉ kiểm tra trạng thái `build` mà không kiểm tra job analysis.
- Giả định `mvn verify` hoặc `gradle build` luôn chạy scanner.
- Dùng `|| true`, `continue-on-error` hoặc `allow_failure` cho analysis bắt buộc mà không có aggregate enforcement.
- Bỏ qua job analysis khi output detect-changes bị thiếu hoặc không xác định.
- Dùng path filter chỉ bao phủ source mà bỏ qua build/scanner configuration.
- Đánh dấu job tổng hợp thành success khi job analysis bị skipped.
- Coi scanner upload thành công là Quality Gate pass.
- Coi dashboard có kết quả là kết quả của commit hiện tại.
- Dùng report/artifact từ run cũ hoặc commit khác.
- Dùng required check tên cũ hoặc check không đại diện cho analysis.
- Không xác minh số file/module thực sự được scanner phân tích.
- Không có timeout hoặc trạng thái lỗi rõ cho server-side analysis task.

## Phòng ngừa tái diễn

Để tránh build xanh giả trong tương lai:

1. Duy trì một lệnh hoặc task phân tích chuẩn được version control.
2. Định nghĩa rõ event, branch, path và điều kiện khiến analysis bắt buộc chạy.
3. Dùng check tổng hợp ổn định và cấu hình branch protection/ruleset yêu cầu check đó.
4. Phân biệt pass, fail, skipped, not applicable, error, pending và cancelled.
5. Bảo đảm lỗi scanner và upload được truyền lên trạng thái CI.
6. Xác minh report, analysis ID và Quality Gate thuộc đúng source SHA.
7. Kiểm tra định kỳ một PR mẫu có thay đổi source để chứng minh analysis thật sự chạy.
8. Kiểm tra PR chỉ thay đổi tài liệu hoặc file ngoài scope để xác minh `not applicable` theo policy.
9. Thử tình huống scanner lỗi, token hết hạn, report thiếu, server pending và job bị timeout.
10. Rà soát workflow condition, shared workflow và branch protection sau mỗi lần thay đổi pipeline.

### Kiểm thử pipeline bằng tình huống dương và âm

Một workflow đáng tin cần được kiểm thử không chỉ khi mọi thứ thành công:

| Tình huống | Kết quả mong đợi |
|---|---|
| PR thay đổi source và scanner pass | Analysis mới được tạo, gate được đánh giá, aggregate pass nếu mọi điều kiện đạt. |
| PR thêm finding blocking | Analysis chạy và aggregate fail theo policy. |
| Scanner command không tồn tại | Job/aggregate fail rõ ràng. |
| Token upload hết hạn | Upload/analysis fail; không được coi build xanh là đủ. |
| Report coverage bị thiếu | Gate báo thiếu dữ liệu hoặc fail theo policy. |
| Analysis job bị skip ngoài dự kiến | Aggregate fail nếu analysis bắt buộc. |
| PR chỉ đổi tài liệu | Theo policy: analysis chạy hoặc được đánh dấu not applicable có lý do. |
| Server analysis còn pending | Check ở trạng thái chờ, không pass sớm. |
| Server task thất bại | Check fail và giữ task ID/log để điều tra. |
| PR có commit mới khi run cũ còn chạy | Run cũ stale/superseded; kết quả mới gắn với head SHA mới. |

## Chỉ số theo dõi tính đầy đủ của phân tích

Ngoài thời gian build, nên theo dõi:

- Tỷ lệ PR cần phân tích nhưng có analysis task mới.
- Tỷ lệ analysis job bị skip, cancelled, timeout hoặc error.
- Tỷ lệ scanner upload thành công và server task hoàn tất.
- Tỷ lệ Quality Gate result gắn đúng head SHA.
- Số PR có build xanh nhưng thiếu analysis/gate result.
- Số lần dùng stale report hoặc status check của commit cũ.
- Tỷ lệ report coverage/test được nhập thành công.
- Số lần analysis scope rỗng hoặc thiếu module ngoài dự kiến.
- Thời gian từ event PR đến analysis task hoàn tất và gate result.
- Số ngoại lệ advisory hoặc `not applicable` còn hiệu lực.

Chỉ số này giúp phân biệt pipeline nhanh vì tối ưu thật với pipeline nhanh vì bỏ qua công việc. Tỷ lệ analysis đầy đủ và tính đúng đắn của status check quan trọng không kém build duration.

## Checklist xử lý sự cố build xanh nhưng analysis chưa chạy

- [ ] Đã ghi repository, PR, source SHA, base SHA và CI run ID.
- [ ] Workflow được kích hoạt bởi đúng event/action.
- [ ] Branch filter, path filter và điều kiện PR bao phủ trường hợp cần phân tích.
- [ ] Job analysis xuất hiện trong workflow graph và không bị skip ngoài dự kiến.
- [ ] Dependency `needs`/stage không làm job phân tích bị bỏ qua.
- [ ] Scanner task/command thực sự được gọi, không chỉ build/test.
- [ ] Scanner version, project key và cấu hình hiệu lực được ghi nhận.
- [ ] Exit code scanner được truyền lên job; không có cơ chế nuốt lỗi ngoài policy.
- [ ] Source scope, module, bytecode/classpath và report input đầy đủ.
- [ ] Scanner tạo report và upload thành công.
- [ ] Server tạo analysis/task ID mới cho đúng commit.
- [ ] Server-side processing hoàn tất và Quality Gate đã được đánh giá.
- [ ] Missing, skipped, error, pending và cancelled không bị coi là pass.
- [ ] Required status check đúng tên, đúng provider và đúng head SHA.
- [ ] Branch protection/ruleset thực sự yêu cầu check tổng hợp analysis.
- [ ] Đã thử tình huống scanner lỗi, report thiếu và PR không cần phân tích.
- [ ] Đã lưu bằng chứng, root cause và thay đổi phòng ngừa.

Build xanh nhưng bước phân tích chưa thực sự chạy là dấu hiệu pipeline đang chứng minh ít hơn điều nhóm tưởng. Hãy xác minh toàn bộ chuỗi từ trigger, điều kiện job, scanner command, source/report input, upload, server task đến Quality Gate và required status check. Chỉ cho phép PR đạt khi các kiểm tra bắt buộc đã hoàn tất trên đúng commit và có bằng chứng mới; trạng thái skipped, missing, error hoặc stale phải được thể hiện rõ. Khi check tổng hợp phản ánh đúng từng mắt xích, màu xanh của pipeline mới có ý nghĩa là mã đã qua quy trình kiểm tra mà repository yêu cầu.
