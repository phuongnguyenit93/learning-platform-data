# Giữ phản hồi ổn định khi chạy lại cùng mã và cấu hình

## 1. Vì sao phản hồi cần ổn định?

Continuous inspection đưa kết quả phân tích đến lập trình viên qua commit, pull request (PR), CI và dashboard. Kết quả có thể gồm finding, vị trí mã, coverage, duplication, complexity và trạng thái quality gate. Lập trình viên dùng các thông tin này để quyết định sửa mã, bổ sung test hoặc yêu cầu review.

Nếu chạy lại cùng một commit nhưng kết quả thay đổi liên tục, nhóm khó biết thay đổi đó đến từ source hay từ môi trường phân tích. Một PR có thể lúc pass, lúc fail; finding có thể xuất hiện rồi biến mất; comment có thể bị đăng lặp; coverage có thể dao động dù test và mã không đổi. Điều này làm giảm niềm tin vào scanner và khiến nhóm tìm cách bỏ qua phản hồi.

Một quy trình đáng tin cậy cần giữ ba đặc tính:

- **Tính lặp lại (repeatability):** khi chạy lại cùng mã và cùng đầu vào, kết quả có thể được tái tạo trong điều kiện tương đương.
- **Tính tái lập (reproducibility):** một người hoặc một runner khác có thể tạo lại kết quả bằng cách sử dụng cùng phiên bản công cụ, cấu hình, dữ liệu và quy trình đã ghi nhận.
- **Tính idempotent của tích hợp:** gửi hoặc xử lý lại cùng một kết quả không tạo thêm tác động trùng lặp, ví dụ nhiều comment giống nhau hoặc nhiều lần cập nhật trạng thái không cần thiết.

Ba đặc tính liên quan nhưng khác nhau. Một scanner có thể tạo cùng một report mỗi lần chạy nhưng bước publish vẫn đăng comment trùng. Ngược lại, API publish có thể idempotent nhưng kết quả scanner vẫn dao động vì rule database hoặc dependency advisory thay đổi.

Mục tiêu là để phản hồi thay đổi khi có nguyên nhân có thể giải thích: source thay đổi, test thay đổi, policy thay đổi hoặc dữ liệu bên ngoài cập nhật. Khi đầu vào không đổi, kết quả nên ổn định trong phạm vi mà công cụ cam kết.

## 2. Phân biệt kết quả phân tích và hành động phản hồi

Một luồng feedback thường có hai phần:

1. **Tạo kết quả:** build, test, scan, tính measures và đánh giá gate.
2. **Công bố kết quả:** cập nhật PR check, inline annotation, comment, artifact hoặc dashboard.

Cần quản lý riêng hai phần này.

| Phần | Đầu vào chính | Kết quả cần ổn định |
|---|---|---|
| Build và test | Source, dependency, toolchain, cấu hình | Artifact và test result |
| Coverage | Execution data, class/binary, source mapping | Coverage report |
| Static analysis | Source, scanner, profile, rule set | Findings và measures |
| Quality gate | Analysis result, baseline, conditions | Passed/failed hoặc trạng thái chưa đánh giá |
| PR feedback | Analysis ID, commit, finding identity | Check/annotation được cập nhật đúng, không nhân bản |
| Dashboard | Các analysis đã công bố | Lịch sử và xu hướng nhất quán |

Nếu report giống nhau nhưng PR có hai comment giống nhau, vấn đề nằm ở bước công bố. Nếu comment được cập nhật đúng nhưng gate thay đổi, cần điều tra dữ liệu phân tích hoặc điều kiện gate.

Không nên dùng một trạng thái chung như “pipeline không ổn định” cho mọi trường hợp. Hãy xác định chính xác giai đoạn nào tạo ra khác biệt.

## 3. Xác định thế nào là “cùng mã và cấu hình”

Cùng một nhánh hoặc cùng tên PR không đủ để kết luận hai lần chạy có cùng đầu vào. Một nhánh có thể nhận commit mới; dependency có thể được cập nhật; quality profile hoặc baseline có thể thay đổi mà source không đổi.

Để so sánh công bằng, cần xác định một **analysis input set** (tập đầu vào của lần phân tích), tối thiểu gồm:

- Commit SHA và trạng thái working tree.
- Branch, PR number và commit đích dùng để so sánh.
- Phiên bản scanner và runtime của scanner.
- Quality profile, rule set và tham số rule.
- Quality gate và threshold.
- Định nghĩa baseline/new code.
- Build tool, JDK và phiên bản plugin.
- Dependency lockfile hoặc dependency graph đã resolve.
- Test suite, test configuration và report đầu vào.
- Source/test/generated-code scope và exclusions.
- Dữ liệu ngoài có ảnh hưởng đến kết quả, ví dụ vulnerability database.
- Biến môi trường có ảnh hưởng đến build hoặc phân tích.

Nếu một trong các đầu vào này khác, hai lần chạy không hoàn toàn tương đương. Điều đó không có nghĩa kết quả mới sai; cần ghi nhận nguyên nhân để giải thích khác biệt.

## 4. Khóa source snapshot và định danh commit

### 4.1. Phân tích đúng một snapshot

Scanner và test cần chạy trên cùng source snapshot. CI nên checkout commit cụ thể và truyền commit SHA vào metadata của analysis.

Không nên để một job:

- Build từ commit A.
- Lấy coverage report được tạo từ commit B.
- Chạy scanner trên working tree đã được cập nhật sang commit C.
- Đọc gate của task thuộc một pipeline run khác.

Khi các đầu vào không cùng snapshot, measures và findings có thể không ánh xạ đúng source.

### 4.2. Phân biệt branch tip với commit được phân tích

Một PR có thể nhận thêm commit trong khi pipeline trước vẫn đang chạy. Kết quả của commit cũ có thể hoàn tất sau kết quả của commit mới.

Mỗi analysis cần gắn với commit SHA và pipeline run cụ thể. Khi publish PR feedback, kiểm tra kết quả có còn thuộc commit hiện tại hay không. Không dùng gate của commit cũ để phê duyệt commit mới.

### 4.3. Ghi nhận trạng thái working tree

Nếu CI cho phép thay đổi source trước khi scan, cần ghi nhận chính xác snapshot được phân tích. Trong pipeline thông thường, checkout sạch và build từ commit là lựa chọn dễ kiểm soát. Nếu có bước generate hoặc patch source, cần xác định artifact đó là một phần của đầu vào và ghi lại phiên bản/cấu hình tạo ra nó.

## 5. Khóa phiên bản toolchain và dependency

Phiên bản công cụ có thể ảnh hưởng đến cách compile, test và phát hiện issue.

Nên cố định hoặc ghi nhận:

- JDK/runtime version.
- Maven/Gradle wrapper và version.
- Compiler và build plugins.
- Scanner CLI/plugin và server analyzer version nếu có.
- Coverage tool và test framework.
- Formatter, linter và rule package.
- Dependency versions qua lockfile hoặc dependency constraints có thể tái lập.
- Container image theo version hoặc digest nếu pipeline dùng container.

Tránh dùng cấu hình trôi nổi như latest, version range không kiểm soát hoặc image tag có thể bị thay thế mà không ghi nhận. Nếu tổ chức chủ động cập nhật toolchain, hãy xem đó là một thay đổi có thể làm kết quả khác đi và ghi lại mốc áp dụng.

### 5.1. Build tool wrapper giúp giảm khác biệt môi trường

Với Maven hoặc Gradle, wrapper giúp repository chỉ định phiên bản build tool cần dùng. CI nên dùng wrapper đã được kiểm tra trong repository thay vì phụ thuộc vào phiên bản cài sẵn không rõ nguồn gốc trên runner.

Wrapper không tự khóa toàn bộ toolchain. JDK, plugin, dependency và container vẫn cần được quản lý riêng.

## 6. Giữ quality profile và rule set ổn định

Static analysis phụ thuộc rule được kích hoạt và tham số của rule. Cùng source nhưng profile khác có thể tạo tập finding khác.

Để kết quả có thể so sánh:

- Ghi nhận tên và phiên bản profile nếu nền tảng hỗ trợ.
- Quản lý thay đổi active rules và parameters có review.
- Không chỉnh rule giữa lúc hai job của cùng một commit đang chạy.
- Ghi lại thời điểm áp dụng thay đổi profile.
- Kiểm tra rule deprecated, rule mới và thay đổi severity sau khi nâng scanner.
- Dùng một cấu hình nhất quán cho các branch cần so sánh.

Nếu profile được quản lý tập trung trên server và có thể thay đổi độc lập với repository, cần lưu metadata hoặc snapshot cấu hình theo khả năng của nền tảng. Nếu không thể pin profile, ít nhất cần ghi nhận phiên bản/thời điểm và thông báo khi profile thay đổi.

Một lần bật rule mới có thể làm số finding tăng dù source không đổi. Đó là thay đổi phạm vi phát hiện, không nhất thiết là regression do developer vừa tạo ra.

## 7. Giữ quality gate và baseline nhất quán

Gate có thể thay đổi kết quả pass/fail mà không cần source thay đổi. Ví dụ, coverage giữ nguyên 78%, nhưng threshold được nâng từ 75% lên 80%; gate chuyển từ passed sang failed.

Để so sánh đúng:

- Lưu measure, comparator và threshold của gate.
- Ghi rõ gate áp dụng cho mã mới hay toàn bộ mã.
- Giữ ổn định định nghĩa new code và reference branch trong giai đoạn so sánh.
- Ghi nhận thay đổi baseline theo ngày, version hoặc reference branch.
- Không lấy finding của commit khác làm baseline cho PR hiện tại.
- Xác minh gate được đọc từ đúng analysis ID.

Baseline không phải một giá trị có thể thay tùy tiện để làm PR pass. Thay đổi baseline có thể phân loại lại finding cũ/mới và ảnh hưởng measures của mã mới.

Nếu cần chuyển baseline, hãy ghi lý do, thời điểm hiệu lực và tác động dự kiến. So sánh trước/sau cần đánh dấu rõ rằng phạm vi đo đã thay đổi.

## 8. Bảo đảm test và coverage không dao động

Test không ổn định là một nguồn gây feedback thay đổi dù source không đổi.

Các nguyên nhân phổ biến:

- Test phụ thuộc thời gian hiện tại hoặc timezone.
- Test dùng random value nhưng không cố định seed.
- Test phụ thuộc thứ tự chạy.
- Test dùng tài nguyên dùng chung giữa job song song.
- Test gọi API, database hoặc dịch vụ bên ngoài không ổn định.
- Test có race condition hoặc timeout không phù hợp.
- Test dùng dữ liệu fixture bị thay đổi giữa các lần chạy.
- Test task bị skip hoặc discovery khác nhau giữa môi trường.

Để cải thiện:

1. Dùng clock có thể kiểm soát trong test phụ thuộc thời gian.
2. Cố định random seed khi cần tái lập lỗi.
3. Tạo dữ liệu test riêng cho từng lần chạy.
4. Cô lập tài nguyên và namespace giữa job song song.
5. Mock hoặc kiểm soát dịch vụ ngoài khi mục tiêu là unit test.
6. Dùng retry có giới hạn để chẩn đoán flaky test, không che giấu tỷ lệ flaky.
7. Ghi test report và test selection để biết test nào thực sự chạy.

Coverage cũng có thể dao động nếu test suite khác nhau, execution data bị ghi đè hoặc report cũ được tái sử dụng. Hãy tạo execution data và report từ đúng commit/build, dùng đường dẫn riêng cho từng job và xác minh số liệu đã được import.

## 9. Kiểm soát dữ liệu bên ngoài thay đổi theo thời gian

Không phải mọi nguồn dữ liệu đều có thể hoặc nên được khóa vô thời hạn.

Ví dụ, SCA có thể dùng vulnerability database được cập nhật thường xuyên. Một dependency hôm qua chưa có advisory, hôm nay có thể được công bố lỗ hổng. Kết quả mới khác kết quả cũ là thay đổi hợp lệ của thông tin rủi ro.

Cần phân biệt:

- **Kết quả dựa trên source và cấu hình cố định:** nên lặp lại ổn định.
- **Kết quả phụ thuộc dữ liệu ngoài động:** có thể thay đổi theo thời gian dù source không đổi.
- **Kết quả do policy cập nhật:** thay đổi vì ngưỡng hoặc quy tắc chấp nhận thay đổi.

Với dữ liệu động, hãy ghi version, snapshot timestamp hoặc nguồn dữ liệu nếu công cụ cung cấp. Nếu không thể pin database, hãy lưu thời điểm quét và giải thích rằng SCA phản ánh dữ liệu advisory tại thời điểm đó.

Không nên trì hoãn cập nhật vulnerability data chỉ để giữ gate xanh. Thay vào đó, tách biến động do dữ liệu mới khỏi regression do source, đồng thời xử lý advisory mới theo chính sách bảo mật.

## 10. Quản lý cache để không dùng nhầm kết quả cũ

Cache giúp giảm thời gian CI nhưng có thể làm kết quả không đúng nếu cache key thiếu đầu vào quan trọng.

### 10.1. Cache key cần phản ánh đầu vào

Một cache key hợp lý có thể bao gồm:

- Commit hoặc hash source inputs.
- Lockfile/dependency resolution.
- Build tool và plugin versions.
- JDK/toolchain.
- Build configuration.
- Test configuration.
- Scanner version hoặc rule configuration nếu cache chứa dữ liệu phân tích.

Không phải cache nào cũng cần commit SHA. Cache dependency download có thể dùng key theo dependency lockfile và platform; cache build output cần thêm source và build configuration phù hợp. Điều quan trọng là key phải phản ánh mọi đầu vào ảnh hưởng đến artifact được cache.

### 10.2. Phân biệt cache dependency và cache report

- Dependency cache giúp tránh tải lại package nhưng cần xác minh artifact theo checksum/version.
- Build cache lưu output của task nếu các input/output được khai báo đầy đủ.
- Test result cache có thể bỏ qua việc chạy test khi build tool xác định task inputs không đổi.
- Coverage report cache có nguy cơ cao nếu report không gắn đúng execution data và class file.
- Scanner cache có thể lưu dữ liệu trung gian; cần tuân thủ cơ chế invalidation của sản phẩm.

Không dùng report cũ chỉ vì file tồn tại. Kiểm tra timestamp, commit metadata, task inputs và trạng thái job đã tạo report.

### 10.3. Làm sạch output có chọn lọc

Nếu cần xóa output cũ trước khi chạy, chỉ làm sạch thư mục thuộc job/workspace hiện tại. Tránh xóa thư mục output dùng chung khi job khác đang ghi dữ liệu. Tốt hơn là dùng workspace riêng hoặc thư mục artifact gắn với run ID.

## 11. Tránh race condition trong pipeline song song

Nhiều job có thể chạy cùng lúc cho một PR hoặc cùng project. Nếu chúng dùng chung đường dẫn report, file trạng thái hoặc PR comment, kết quả có thể ghi đè nhau.

Ví dụ:

- Job A tạo coverage XML.
- Job B ghi coverage XML vào cùng path.
- Scanner A đọc file sau khi job B đã thay thế.
- PR feedback của commit cũ đến sau và ghi đè check của commit mới.

Cách giảm rủi ro:

- Mỗi pipeline run dùng workspace và report directory riêng.
- Tên artifact gắn với run ID hoặc commit SHA.
- Task ID được lưu theo từng run.
- Chỉ publish kết quả cho commit còn phù hợp.
- Dùng cơ chế cập nhật có điều kiện hoặc compare-and-set nếu hệ thống hỗ trợ.
- Không để nhiều job cùng sửa một PR comment mà không có khóa hoặc cơ chế upsert.
- Chờ các report bắt buộc hoàn tất trước bước aggregate.

Song song hóa có thể giảm thời gian nhưng cần bảo đảm mỗi task có input/output tách biệt và dependency graph rõ ràng.

## 12. Giữ định danh finding ổn định

Finding có thể thay đổi vị trí dòng khi code được chèn hoặc xóa. Nếu hệ thống dùng riêng file và line number làm định danh, cùng một finding có thể bị xem như finding mới sau mỗi lần dịch chuyển.

Nền tảng có thể dùng rule ID, file, vị trí, fingerprint hoặc dữ liệu nội bộ khác để nhận diện finding. CI integration nên tận dụng finding identity do nền tảng cung cấp, thay vì tự tạo định danh chỉ từ số dòng.

Khi so sánh hai lần chạy:

- Dùng finding key/fingerprint ổn định nếu API cung cấp.
- Phân biệt finding mới, finding cũ còn tồn tại và finding đã đóng.
- Không coi thay đổi line number đơn thuần là lỗi mới nếu fingerprint xác nhận cùng finding.
- Ghi nhận khi rule/profile thay đổi làm finding được tạo mới.
- Kiểm tra file path sau rename/move.
- Tránh deduplicate quá rộng khiến hai issue khác nhau bị gộp.

Ổn định identity giúp PR annotation được cập nhật tại vị trí mới và giảm comment trùng lặp.

## 13. Công bố PR feedback theo cách idempotent

Một lần chạy lại cùng analysis có thể được kích hoạt do runner lỗi, người dùng bấm rerun hoặc webhook gửi lại. Bước publish nên có khả năng xử lý lại an toàn.

### 13.1. Upsert thay vì luôn tạo mới

Nếu nền tảng PR hỗ trợ cập nhật check hoặc comment, hãy dùng định danh ổn định để cập nhật kết quả hiện có:

- Một check/run cho mỗi pipeline run hoặc commit theo quy ước.
- Một annotation cho mỗi finding identity và commit.
- Một summary comment được cập nhật thay vì đăng thêm comment giống nhau mỗi lần.
- Lưu external ID của comment/check để lần chạy sau tìm và cập nhật.

Cơ chế cụ thể phụ thuộc Git hosting provider và plugin. Không phải API nào cũng hỗ trợ upsert trực tiếp; có thể cần tra cứu trước khi tạo hoặc lưu ID ở nơi phù hợp.

### 13.2. Xử lý event lặp

Webhook hoặc callback có thể được gửi lại. Receiver cần:

- Kiểm tra event ID hoặc task ID.
- Xác nhận event thuộc đúng project, commit và run.
- Bỏ qua hành động đã hoàn tất cho cùng event nếu đã xử lý.
- Đọc trạng thái mới nhất nếu event đến trễ.
- Không tạo deploy hoặc merge action lần hai ngoài chủ đích.

### 13.3. Không công bố kết quả chưa hoàn tất

Nếu server analysis còn pending, không đăng trạng thái passed. Nếu task hoàn tất nhưng gate chưa được đánh giá, hãy giữ check ở trạng thái pending hoặc xử lý theo chính sách. Chỉ công bố kết quả cuối sau khi lấy đúng gate result của analysis.

## 14. Phân biệt thay đổi thật và nhiễu trong kết quả

Khi chạy lại cùng commit nhưng kết quả khác, hãy so sánh metadata trước khi sửa code.

| Khác biệt quan sát | Nguyên nhân cần kiểm tra |
|---|---|
| Finding tăng/giảm | Scanner version, profile, rule, source scope, baseline |
| Finding cùng nội dung nhưng line khác | Source diff, rename, fingerprint/issue identity |
| Coverage dao động | Test selection, flaky test, execution data, source mapping |
| Duplication thay đổi | File scope, exclusions, scanner version, generated code |
| Gate đổi pass/fail | Threshold, baseline, measures, analysis result |
| SCA findings đổi | Vulnerability database, dependency resolution, artifact |
| PR comments tăng | Publish không idempotent, event replay, identity không ổn định |
| Kết quả thuộc commit khác | Task ID hoặc commit correlation sai |
| Một job pass, job khác fail | Toolchain, env vars, cache, test order, workspace |
| Report thiếu module | Build graph, task selection, aggregation inputs |

Nên lưu một analysis manifest để so sánh hai lần chạy. Nếu manifest khác, trước tiên xác định thay đổi đó có chủ đích hay không. Nếu manifest giống nhưng kết quả khác, điều tra yếu tố không được ghi nhận hoặc tính không xác định của công cụ/test.

## 15. Analysis manifest: ghi lại đầu vào và kết quả

Một manifest giúp nhóm biết chính xác điều kiện của mỗi lần phân tích. Ví dụ:

~~~yaml
analysis:
  project: payment-service
  commit: 8f2c123...
  branch: feature/checkout
  pull_request: 482
  pipeline_run: 19027

toolchain:
  jdk: "21.0.x"
  build_tool: "Gradle 8.x"
  scanner: "scanner-version-pinned"
  coverage_tool: "coverage-version-pinned"

policy:
  quality_profile: "java-profile-revision"
  quality_gate: "pr-gate-revision"
  baseline: "main-merge-base"

inputs:
  dependency_lock_hash: "..."
  test_suite_revision: "..."
  source_scope_revision: "..."
  vulnerability_data_snapshot: "2026-12-13T10:00:00Z"

outputs:
  analysis_task_id: "task-abc123"
  analysis_id: "analysis-def456"
  gate_status: "PASSED"
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc. Không ghi token, password, secret hoặc dữ liệu nhạy cảm vào manifest. Hash và mã tham chiếu thường đủ để đối chiếu mà không cần sao chép nội dung đầu vào.

Manifest nên được lưu cùng artifact hoặc metadata của pipeline để reviewer có thể truy lại. Nếu một trường không thể lấy được từ nền tảng, ghi là không có thay vì tự suy đoán.

## 16. Quy trình điều tra khi chạy lại cho kết quả khác

Khi có hai lần chạy cùng commit nhưng feedback khác nhau, thực hiện theo thứ tự:

1. **Xác nhận commit:** hai run có cùng SHA và cùng PR target không?
2. **So sánh manifest:** scanner, profile, gate, baseline, toolchain và dependency có giống nhau không?
3. **Kiểm tra source scope:** exclusions, generated source và module selection có giống nhau không?
4. **Kiểm tra test:** test suite nào đã chạy, có flaky/skip/failure không?
5. **Kiểm tra report:** coverage/test XML có thuộc đúng run và không bị ghi đè không?
6. **Kiểm tra dữ liệu ngoài:** vulnerability DB hoặc metadata từ server có thay đổi không?
7. **Kiểm tra task correlation:** CI có đọc đúng task ID và analysis ID không?
8. **Kiểm tra publish:** annotation/check/comment có được cập nhật hay tạo mới?
9. **Kết luận nguyên nhân:** source regression, policy update, environment drift, test flakiness hay lỗi tích hợp.
10. **Khắc phục và chạy lại:** sửa đúng nguyên nhân, lưu manifest mới và xác nhận kết quả.

Không nên chạy lại vô hạn với hy vọng nhận kết quả pass. Nếu kết quả thay đổi giữa các lần chạy cùng input, cần tìm nguồn không xác định và ghi lại bằng chứng.

## 17. Ví dụ: PR rerun tạo comment trùng

Giả sử một PR có ba finding. Lần chạy đầu tạo summary comment và ba annotation. Runner bị gián đoạn sau khi publish hai annotation. Khi rerun, script tạo thêm một summary comment và ba annotation mới.

Kết quả là PR có nội dung trùng dù analysis không thay đổi.

Cách thiết kế tốt hơn:

1. Tạo correlation key từ project, commit SHA, analysis ID và loại feedback.
2. Tìm check/comment hiện có theo external ID hoặc marker ổn định.
3. Cập nhật summary hiện có.
4. Với mỗi finding, dùng finding identity để cập nhật annotation.
5. Chỉ tạo mới khi chưa có đối tượng tương ứng.
6. Lưu trạng thái publish để lần retry biết bước nào đã hoàn tất.

Nếu API provider không hỗ trợ tìm comment bằng marker, có thể lưu comment ID trong metadata của pipeline hoặc một store phù hợp. Cần xử lý race nếu hai job publish đồng thời cho cùng một commit.

## 18. Ví dụ: cùng commit nhưng coverage thay đổi

Giả sử commit SHA không đổi và coverage lần đầu là 82%, lần sau là 76%.

Không nên kết luận source đã suy giảm ngay. Hãy kiểm tra:

- Cả hai run có chạy cùng test task không?
- Có test bị skip hoặc flaky không?
- Test dùng dữ liệu ngẫu nhiên hoặc thời gian hệ thống không?
- Execution data có bị ghi đè giữa module không?
- Report có được tạo từ cùng class/binary không?
- Exclusions hoặc source mapping có thay đổi không?
- Có report cũ được lấy từ cache không?

Nếu test selection và report khác nhau, hai coverage result không cùng điều kiện đo. Nếu tất cả đầu vào được xác nhận giống nhau nhưng coverage vẫn khác, hãy điều tra tính không ổn định của test/runtime hoặc lỗi công cụ. Không nên thay threshold để che sự dao động.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Chỉ dùng tên branch để so sánh | Có thể đang phân tích hai commit khác nhau | Gắn kết quả với commit SHA |
| Dùng latest cho scanner hoặc image | Toolchain thay đổi không được ghi nhận | Pin version hoặc ghi digest/version |
| Thay profile mà không đánh dấu | Finding thay đổi bị hiểu là regression source | Version hóa và ghi nhận policy |
| Dùng baseline mới nhất tùy tiện | New-code findings bị phân loại lại | Quản lý baseline có phê duyệt |
| Tái sử dụng report cũ | Coverage không thuộc commit hiện tại | Gắn report với run ID và xác minh input |
| Retry submit sau timeout một cách mù quáng | Tạo task phân tích trùng | Tra cứu task cũ hoặc dùng idempotency |
| Publish comment theo kiểu luôn tạo mới | PR bị spam comment | Upsert theo finding/check identity |
| Coi SCA data luôn bất biến | Bỏ qua advisory mới | Ghi snapshot và thời điểm quét |
| Chỉ rerun đến khi pass | Che giấu flaky test hoặc race condition | Điều tra nguyên nhân không ổn định |
| Dùng một kết quả gate cho commit khác | Có thể merge mã chưa được phân tích | Correlate task, analysis và SHA |

## 20. Checklist giữ phản hồi ổn định

### Đầu vào phân tích

- [ ] Mỗi analysis gắn với commit SHA và PR target rõ ràng.
- [ ] Working tree và generated source được kiểm soát.
- [ ] JDK, build tool, plugin và scanner được pin hoặc ghi nhận.
- [ ] Dependency được khóa hoặc có metadata resolution.
- [ ] Quality profile, rule set và gate có revision rõ.
- [ ] Baseline/new-code definition được giữ nhất quán.
- [ ] Source scope và exclusions có lịch sử thay đổi.

### Test và report

- [ ] Test suite và test selection được ghi nhận.
- [ ] Test phụ thuộc thời gian/random được kiểm soát.
- [ ] Flaky test được theo dõi thay vì retry để che lỗi.
- [ ] Execution data thuộc đúng build và class files.
- [ ] Report path riêng cho từng run/module.
- [ ] Không sử dụng artifact cũ nếu chưa xác minh metadata.
- [ ] Cache key phản ánh đầu vào ảnh hưởng đến output.

### Task và kết quả

- [ ] Task ID và analysis ID gắn với đúng pipeline run.
- [ ] Chỉ đọc gate sau khi server analysis hoàn tất.
- [ ] Không dùng kết quả commit cũ cho commit mới.
- [ ] Dynamic external data có timestamp/version nếu có thể.
- [ ] Có manifest để đối chiếu hai lần chạy.

### Công bố feedback

- [ ] Check/comment/annotation có định danh ổn định.
- [ ] Rerun cập nhật kết quả cũ thay vì tạo bản sao.
- [ ] Webhook/event được xử lý idempotent.
- [ ] Event đến trễ không ghi đè kết quả mới.
- [ ] Chỉ công bố trạng thái cuối khi có kết quả gate đáng tin cậy.
- [ ] Có log để truy nguyên nguyên nhân khi kết quả khác nhau.

## 21. Nguyên tắc vận hành lâu dài

Tính ổn định không có nghĩa mọi kết quả phải bất biến. Source mới, rule mới, policy mới hoặc advisory mới có thể làm kết quả thay đổi hợp lệ. Điều cần bảo đảm là mỗi thay đổi có thể truy nguyên về đầu vào hoặc quyết định cụ thể.

Nên quản lý toolchain, profile, gate, baseline và pipeline như các thành phần có version. Duy trì manifest của mỗi analysis, theo dõi flaky tests, kiểm soát cache và tách workspace của các job song song. Với dữ liệu động, ghi rõ thời điểm hoặc snapshot để phân biệt thay đổi do threat intelligence với thay đổi do source.

Ở bước publish, dùng finding identity và cơ chế upsert để rerun không tạo comment trùng hoặc ghi đè trạng thái của commit khác. Khi phát hiện hai lần chạy cùng đầu vào cho kết quả khác, hãy so sánh manifest và điều tra theo từng giai đoạn trước khi thay đổi mã hoặc ngưỡng gate.

## 22. Kết luận

Giữ phản hồi ổn định khi chạy lại cùng mã và cấu hình đòi hỏi kiểm soát cả đầu vào phân tích lẫn cách công bố kết quả. Commit, toolchain, dependency, profile, gate, baseline, test, report và dữ liệu ngoài đều có thể ảnh hưởng đến kết quả. Task ID, analysis ID và finding identity cần được liên kết chính xác để tránh dùng nhầm hoặc nhân bản feedback.

Khi kết quả có thể tái lập, các thay đổi được ghi nhận và bước publish có tính idempotent, lập trình viên có thể tin rằng phản hồi phản ánh đúng thay đổi đang review. Điều đó giúp continuous inspection trở thành một phần ổn định của quy trình commit, pull request và CI, thay vì nguồn nhiễu trong công việc hằng ngày.
