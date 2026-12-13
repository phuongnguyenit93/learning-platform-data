# Phân tích nhánh chính sau merge và phát hiện sai khác với pull request

Phân tích chất lượng trên pull request (PR) và phân tích nhánh chính sau khi merge là hai lần kiểm tra ở hai thời điểm khác nhau của cùng một thay đổi. PR analysis giúp reviewer quyết định có nên tích hợp thay đổi hay không. Phân tích nhánh chính xác nhận trạng thái thực tế sau merge, khi mã đã được đưa vào nhánh mà các nhóm khác, pipeline phát hành và môi trường triển khai cùng sử dụng.

Kết quả của hai lần phân tích có thể khác nhau dù pull request đã đạt quality gate. Merge strategy, commit được phân tích, thay đổi trên nhánh đích, cấu hình scanner, baseline, test execution và cách xử lý conflict đều có thể làm thay đổi finding hoặc metrics. Nhóm cần lưu đủ bằng chứng để so sánh đúng revision, xác định sai khác có ý nghĩa hay chỉ do phạm vi đo, rồi xử lý theo nguyên nhân.

## 1. Hai thời điểm kiểm tra trong vòng đời thay đổi

Một thay đổi thường đi qua các bước:

~~~text
Developer tạo commit trên feature branch
                |
                v
          Tạo pull request
                |
                v
     PR analysis + test + quality gate
                |
                v
       Review và xử lý finding
                |
                v
          Merge vào main
                |
                v
     Phân tích nhánh chính sau merge
                |
                v
       So sánh kết quả và xác nhận
                |
                v
      Theo dõi chất lượng nhánh chính
~~~

PR analysis đánh giá thay đổi trong quan hệ với nhánh đích tại thời điểm phân tích. Nó cung cấp phản hồi cho reviewer về issue mới, điều kiện quality gate và các chỉ số liên quan tới phần mã thay đổi theo định nghĩa của công cụ.

Phân tích nhánh chính sau merge đánh giá revision thực tế đã trở thành trạng thái của nhánh chính. Tùy công cụ, phân tích này có thể bao gồm toàn bộ source scope của project, metrics trên new-code period và trạng thái issue được quản lý trên nhánh chính.

Hai kết quả có liên quan nhưng không phải hai bản sao của cùng một phép đo. Một PR pass không thay thế việc phân tích nhánh chính; một phân tích main pass cũng không chứng minh rằng mọi yêu cầu review của PR đã được thực hiện.

## 2. Phân biệt PR analysis và main branch analysis

| Khía cạnh | PR analysis | Phân tích nhánh chính sau merge |
| --- | --- | --- |
| Mục đích | Hỗ trợ quyết định tích hợp thay đổi. | Xác nhận và theo dõi trạng thái chất lượng của nhánh chính. |
| Revision | Commit head của PR hoặc merge result/synthetic merge revision do CI tạo, tùy nền tảng. | Commit thực tế trên main sau merge. |
| Phạm vi so sánh | Thay đổi của PR so với target branch/merge base theo cơ chế của công cụ. | Trạng thái nhánh chính và baseline/new-code period được cấu hình. |
| Người dùng kết quả | Author, reviewer và người quản lý thay đổi. | Nhóm phát triển, maintainer, release và nhóm vận hành. |
| Quality gate | Thường tập trung vào điều kiện của mã mới trong PR. | Áp dụng gate của nhánh chính và chính sách chất lượng của project. |
| Metrics | Có thể tập trung vào diff hoặc new code. | Có thể thể hiện toàn bộ branch và các metrics của new code. |
| Finding | Issue được phát hiện hoặc gắn với thay đổi PR. | Issue được phát hiện trên revision main và trạng thái issue của branch. |
| Coverage | Thường nhập report do pipeline PR tạo cho revision được phân tích. | Cần report gắn với class/source của revision main hoặc quy trình tích lũy phù hợp. |
| Kết quả lưu trữ | Gắn với PR/check và vòng đời của PR. | Gắn với branch chính và lịch sử phân tích lâu dài. |

Tên và phạm vi chính xác phụ thuộc scanner, SCM integration và CI provider. Một số nền tảng tạo merge commit tạm để phân tích PR; một số phân tích commit head và dùng metadata target branch để tính diff. Hãy xác minh hành vi của phiên bản đang dùng.

## 3. Xác định chính xác revision được phân tích

Muốn giải thích sai khác, trước tiên phải biết mỗi kết quả thuộc commit nào. Chỉ ghi tên branch hoặc số PR là chưa đủ.

### 3.1. Metadata cần lưu cho PR analysis

- Repository và project key.
- Pull request ID/number.
- Source branch và target branch.
- Source head SHA tại thời điểm phân tích.
- Target head SHA và merge base được dùng.
- Revision thực tế được checkout và build.
- Merge commit tạm hoặc synthetic merge SHA nếu CI tạo.
- Analysis/task ID từ scanner.
- Scanner, analyzer, plugin và quality profile version.
- Thời điểm chạy, trạng thái build/test/scan/gate.

### 3.2. Metadata cần lưu cho main analysis

- Main branch name và commit SHA sau merge.
- Merge commit SHA hoặc commit SHA được tạo bởi squash/rebase.
- Parent commit(s) và thông tin merge strategy nếu có.
- Analysis/task ID và thời điểm server xử lý.
- Source/test scope, binary directories và coverage report path.
- Rule/profile/gate version.
- New-code definition và baseline revision.
- Kết quả build, test và quality gate.

Các metadata này giúp xác định liệu PR analysis và main analysis có thực sự dùng cùng nội dung mã và cấu hình hay không.

### 3.3. Không so sánh chỉ bằng tên branch

Feature branch có thể được rebase, squash hoặc cập nhật sau lần PR analysis cuối. Main branch cũng có thể nhận thêm commit khác trước khi phân tích sau merge. Vì vậy, branch name giống nhau không chứng minh revision giống nhau.

Khi điều tra, hãy so sánh SHA và diff thực tế. Nếu PR analysis chạy trên commit A nhưng merge tạo commit M có nội dung khác do conflict resolution hoặc thay đổi trước khi merge, kết quả của A không đại diện hoàn toàn cho M.

## 4. Merge strategy ảnh hưởng tới kết quả như thế nào?

Merge strategy quyết định lịch sử commit và có thể ảnh hưởng tới revision mà CI phân tích.

| Chiến lược | Cách tạo lịch sử | Điểm cần xác minh |
| --- | --- | --- |
| Merge commit | Tạo commit có nhiều parent, giữ lịch sử nhánh. | Main analysis phải chạy trên merge commit thực tế; kiểm tra nội dung kết hợp từ hai parent. |
| Squash merge | Gộp các thay đổi PR thành một commit mới trên target branch. | SHA mới khác các commit trên PR; xác nhận patch cuối cùng tương ứng với nội dung đã review. |
| Rebase and merge | Đặt lại các commit PR trên đầu target branch và tạo SHA mới. | Commit SHA thay đổi; kiểm tra thứ tự và nội dung commit sau rebase. |
| Fast-forward | Di chuyển con trỏ target branch tới commit feature nếu điều kiện cho phép. | Xác nhận target branch thực sự trỏ tới revision đã kiểm tra. |

### 4.1. Merge commit

Với merge commit, nhánh chính có một commit kết hợp lịch sử của target branch và source branch. Nếu CI phân tích PR bằng synthetic merge revision, kết quả có thể gần với nội dung merge thực tế. Tuy nhiên, vẫn cần so sánh SHA và tree của revision được phân tích với merge commit cuối.

### 4.2. Squash merge

Squash merge tạo commit mới đại diện cho toàn bộ thay đổi PR. Nội dung source có thể tương đương patch đã review, nhưng metadata commit và đường lịch sử khác. Nếu pipeline phụ thuộc vào commit-level annotations, blame hoặc new-code period, hãy xác minh cách công cụ xử lý commit mới này.

### 4.3. Rebase and merge

Rebase thay đổi parent và SHA của commit. Nếu target branch có thêm thay đổi trong lúc PR mở, rebase có thể làm thay đổi base và cách áp dụng patch. Cần chạy lại test và PR analysis sau rebase theo chính sách repository.

### 4.4. Conflict resolution

Conflict được giải quyết trong lúc merge có thể tạo nội dung khác với phiên bản đã phân tích trên PR. Người merge có thể chỉnh tay đoạn conflict hoặc chọn một phía. Khi nội dung thay đổi, phải có kiểm tra lại trên revision kết quả. Không nên coi việc PR gate pass là bằng chứng cho phần conflict resolution chưa được phân tích.

## 5. Vì sao kết quả sau merge có thể khác PR?

Sai khác không mặc nhiên là lỗi scanner. Trước khi sửa cấu hình, hãy xác định nhóm nguyên nhân.

### 5.1. Nội dung mã thực tế khác

- Merge conflict được giải quyết khác với nội dung PR đã review.
- Commit mới được push sau lần phân tích PR cuối.
- Target branch thay đổi trước khi merge.
- Squash/rebase tạo revision mới và thay đổi nội dung hoặc metadata.
- Hook, formatter, code generator hoặc build step tạo output khác trong main pipeline.
- File bị thêm, xóa hoặc di chuyển trong quá trình merge.

### 5.2. Baseline và phạm vi new code khác

PR analysis thường so sánh với target branch hoặc merge base. Main analysis có thể dùng previous version, release baseline, fixed date hoặc cấu hình new-code period riêng. Nếu hai lần phân tích dùng baseline khác nhau, một issue có thể được phân loại new ở PR nhưng existing trên main, hoặc ngược lại.

Điều này ảnh hưởng trực tiếp tới quality gate nếu gate kiểm tra new code. Hãy lưu baseline revision và định nghĩa new-code period cho cả hai lần chạy.

### 5.3. Scanner hoặc rule configuration khác

- Quality profile được thay đổi giữa hai lần phân tích.
- Rule parameter hoặc severity được cập nhật.
- Scanner/analyzer/plugin version khác nhau.
- Main pipeline dùng project settings khác PR pipeline.
- Source/test scope hoặc exclusion khác nhau.
- Branch-specific settings không đồng nhất.
- Server xử lý analysis bằng engine hoặc cấu hình đã thay đổi.

Nếu rule được bật hoặc threshold được thay đổi sau khi PR pass, main analysis có thể tạo finding hoặc gate result khác dù source giống nhau.

### 5.4. Build và test evidence khác

- PR và main dùng JDK hoặc compiler version khác.
- Dependency resolution khác do lockfile, repository hoặc version range.
- Generated source hoặc bytecode khác.
- Unit/integration test không chạy cùng tập test.
- Test thất bại hoặc bị bỏ qua trên main pipeline.
- Coverage report thiếu, cũ hoặc gắn với class files khác.
- Scanner không tìm thấy binary/source mapping trên một pipeline.

Coverage thay đổi có thể xuất phát từ test execution hoặc report mapping, không nhất thiết do source bị thay đổi.

### 5.5. Trạng thái issue khác nhau

Scanner có thể quản lý issue theo branch, project hoặc trạng thái lịch sử. Finding có thể được nhận diện lại, chuyển trạng thái, được xác nhận false positive hoặc accepted trên một nhánh nhưng chưa có trạng thái tương ứng trên nhánh khác. Không giả định mọi trạng thái issue của PR được sao chép nguyên trạng sang main.

## 6. Các kiểu sai khác thường gặp

Khi so sánh PR và main, phân loại finding theo trạng thái giúp điều tra có hệ thống.

| Quan sát | Khả năng cần kiểm tra |
| --- | --- |
| Finding xuất hiện trong PR và main | Vấn đề vẫn tồn tại trong nội dung đã merge; xác minh trạng thái và cách issue được theo dõi. |
| Finding xuất hiện trong PR nhưng không thấy trên main | Có thể đã được sửa trong merge, file/scope thay đổi, rule hoặc baseline khác, hoặc finding được xử lý theo trạng thái branch. |
| Finding không xuất hiện trong PR nhưng xuất hiện trên main | Có thể do merge resolution, target branch thay đổi, rule/profile khác, code path mới hoặc phân tích main có phạm vi rộng hơn. |
| Finding cùng vị trí nhưng rule/fingerprint khác | Có thể là finding mới hoặc cùng vấn đề được nhận diện lại; không tự động kế thừa ngoại lệ cũ. |
| Finding giống nhau nhưng severity khác | Kiểm tra rule version, parameter, security classification và cấu hình profile. |
| PR gate pass nhưng main gate fail | Kiểm tra nội dung merge, new-code baseline, metrics toàn branch và điều kiện gate của main. |
| PR gate fail nhưng main gate pass | Kiểm tra thay đổi đã được sửa trước merge, trạng thái finding, scope và baseline. |

### 6.1. Finding chỉ có trên PR

Các nguyên nhân có thể gồm:

- Finding đã được sửa trước khi merge.
- PR analysis dùng synthetic merge commit khác với commit main cuối.
- File bị loại hoặc di chuyển khỏi source scope trên main.
- Rule hoặc profile trên main không giống PR.
- Finding được đánh dấu trạng thái riêng trong PR nhưng chưa được xử lý tương đương trên main.
- Issue tracking trên branch và main khác nhau.

Hãy xác nhận bằng diff và scan mới trước khi kết luận finding đã được khắc phục.

### 6.2. Finding chỉ xuất hiện sau merge

Đây là loại cần điều tra sớm vì có thể chỉ ra khoảng trống trong quy trình PR:

- Conflict resolution đưa thêm lỗi vào main.
- Target branch đã thay đổi và PR không được cập nhật/phân tích lại.
- PR pipeline bỏ qua file hoặc rule mà main pipeline phân tích.
- Main profile có rule nghiêm ngặt hơn.
- Merge commit hoặc squash commit kích hoạt đường code khác.
- Main analysis có thêm binary, source hoặc generated files.
- Finding nằm ngoài diff PR nhưng xuất hiện do phân tích branch đầy đủ.

Không nên lập tức hạ severity hoặc thêm exclusion chỉ để làm main gate xanh. Trước tiên xác định finding có thật và vì sao PR không phát hiện.

## 7. So sánh metrics đúng cách

Không phải mọi metric đều có thể so sánh bằng cách lấy hai con số tổng trừ nhau. Cần so sánh cùng định nghĩa, cùng phạm vi và cùng loại metric.

| Metric | PR analysis | Main analysis | Lưu ý khi so sánh |
| --- | --- | --- | --- |
| New issues | Finding mới theo diff/baseline PR. | Finding mới theo baseline của main. | Hai baseline có thể khác nhau. |
| Total issues | Có thể chỉ hiển thị issue liên quan PR hoặc phạm vi branch. | Có thể bao gồm issue của toàn branch. | Không so trực tiếp nếu scope khác. |
| Coverage | Coverage của mã mới hoặc diff theo report PR. | Coverage branch và/hoặc new code theo report main. | Phải dùng report đúng revision và cùng class files. |
| Duplication | Duplication trong phần thay đổi hoặc new code. | Duplication trên branch hoặc new code. | Duplicated block có thể liên hệ với code cũ ngoài PR. |
| Complexity | Complexity của function/file thay đổi. | Metrics theo branch hoặc tập mã mới. | Thay đổi source scope hoặc generated code có thể làm số liệu khác. |
| Maintainability rating/debt | Có thể tập trung vào new code. | Có thể phản ánh toàn branch. | Cần xem metric được tính ở cấp nào. |
| Security findings | Finding liên quan thay đổi PR. | Finding trên branch main và trạng thái issue của branch. | Exposure/runtime context có thể khác sau triển khai. |

### 7.1. Coverage

Nếu PR đạt coverage threshold nhưng main có coverage thấp hơn, kiểm tra:

1. Main test pipeline có chạy đủ unit và integration tests không?
2. JaCoCo report có được tạo từ đúng commit main không?
3. Report có dùng class files mới nhất không?
4. Execution data có được hợp nhất đúng giữa các test task không?
5. Main có thêm source hoặc generated code vào denominator không?
6. Exclusion và source mapping có giống PR không?

Không lấy coverage report của PR rồi gắn vào main nếu bytecode hoặc source revision đã khác. Một report hợp lệ phải tương ứng với class files và source của lần phân tích.

### 7.2. Duplication

Một PR có thể tạo block trùng lặp với mã hiện có trên main. PR analysis có thể nhận diện duplication theo cách so sánh với target branch; main analysis có thể đánh giá các block trong toàn branch. Nếu duplicate block được chỉnh sửa hoặc di chuyển khi merge, kết quả có thể thay đổi.

Hãy kiểm tra các file/block thực tế và rule minimum token/line của công cụ. Không so sánh phần trăm duplication khi source scope hoặc file exclusions khác nhau.

### 7.3. Complexity

Complexity có thể thay đổi do code được merge vào function hiện có, conflict resolution hoặc generated source. PR analysis có thể hiển thị metric cho file/function thay đổi; main analysis có thể tính lại toàn bộ function sau merge. Đọc source tại commit main để xác định cấu trúc thực tế.

## 8. Thiết kế pipeline để kiểm tra sau merge

Một quy trình vững chắc có hai điểm kiểm tra:

1. PR pipeline đưa ra quyết định trước merge.
2. Main pipeline phân tích lại commit thực tế sau merge và xác minh trạng thái branch.

### 8.1. PR pipeline

PR pipeline nên:

- Checkout đúng revision và lấy đủ Git metadata theo yêu cầu scanner.
- Nhận source branch, target branch, PR ID và target SHA chính xác.
- Build, chạy test và tạo coverage report cho revision đó.
- Phân tích bằng quality profile và scanner version được kiểm soát.
- Đánh giá quality gate theo chính sách PR/new code.
- Gắn kết quả với PR và commit SHA.
- Chạy lại khi source head hoặc target branch thay đổi theo chính sách.

### 8.2. Main pipeline sau merge

Main pipeline nên:

- Kích hoạt khi commit được tích hợp vào nhánh chính.
- Checkout đúng commit SHA sau merge.
- Dùng cùng toolchain, profile và source-scope policy với PR nếu mục tiêu là so sánh trực tiếp.
- Build sạch hoặc đảm bảo output không còn artifact cũ.
- Chạy test cần thiết và tạo report mới.
- Chạy branch analysis cho main branch.
- Chờ scanner xử lý xong và đọc quality gate của đúng analysis task.
- Lưu kết quả cùng commit SHA, task ID và baseline.
- So sánh với PR analysis tương ứng và tạo tín hiệu khi có sai khác đáng chú ý.

### 8.3. Sơ đồ pipeline hai giai đoạn

~~~text
                 Pull request
                      |
                      v
            PR build + tests + scan
                      |
                      v
               PR quality gate
                      |
                 Merge approved
                      |
                      v
              Main branch commit
                      |
                      v
           Main build + tests + scan
                      |
                      v
              Main quality gate
                      |
                      v
           Compare PR and main evidence
                      |
             +--------+--------+
             |                 |
          Consistent        Difference
             |                 |
             v                 v
        Record result     Triage and investigate
~~~

Main pipeline không nên chỉ tái sử dụng kết quả PR như thể đó là kết quả main. Có thể tái sử dụng dependency cache hoặc artifact bất biến nếu chúng được gắn với đúng commit và cấu hình, nhưng cần xác minh lại revision và report.

## 9. Giữ cấu hình PR và main nhất quán

Để phân biệt sai khác do source với sai khác do môi trường, hãy quản lý cấu hình như một phần của bằng chứng phân tích.

### 9.1. Những yếu tố cần đồng bộ

- Scanner CLI/plugin version.
- Analyzer và language plugin version.
- JDK/compiler version và target bytecode.
- Quality profile, rule parameters và severity.
- Quality gate conditions.
- Source/test roots và exclusions.
- Build command và dependency lock/constraints.
- Coverage tool version và report format.
- Branch/PR metadata và cách xác định baseline.
- Environment variables ảnh hưởng build hoặc scanner.

Không nhất thiết mọi pipeline phải giống hệt nhau. Ví dụ PR có thể chạy tập integration test rút gọn để phản hồi nhanh, còn main chạy đầy đủ. Khi đó, phải ghi rõ khác biệt và không so sánh coverage như thể hai lần chạy có cùng bằng chứng.

### 9.2. Quản lý thay đổi cấu hình

Khi quality profile hoặc gate thay đổi:

1. Ghi phiên bản/cấu hình mới và thời điểm áp dụng.
2. Chạy thử trên một revision đại diện.
3. Xác định PR và main pipeline dùng cấu hình nào.
4. Tránh thay đổi cấu hình giữa hai lần phân tích nếu mục tiêu là so sánh cùng một thay đổi.
5. Đánh dấu điểm chuyển đổi trong lịch sử metrics.

Nếu profile được quản lý tập trung trên server, lưu snapshot hoặc metadata version đủ để biết analysis nào đã dùng cấu hình nào.

## 10. Phát hiện sai khác tự động

Có thể tạo một bước hậu phân tích để so sánh PR evidence với main evidence. Bước này nên so sánh dữ liệu có cùng định danh và ghi nhận giới hạn khi scope khác nhau.

### 10.1. Đối chiếu theo commit

Liên kết các bản ghi theo:

- PR ID.
- Source head SHA đã được review.
- Target SHA/merge base tại thời điểm PR analysis.
- Merge commit hoặc squash/rebase commit trên main.
- Main analysis task ID.
- Thời gian merge và thời gian phân tích main.

Nếu merge commit không có liên kết trực tiếp tới PR metadata, có thể dùng SCM event hoặc merge record để truy vết. Không ghép hai analysis chỉ dựa vào branch name và thời gian gần nhau.

### 10.2. Đối chiếu finding

Với mỗi finding, lưu:

- Rule ID và issue/finding key.
- File path và symbol.
- Fingerprint hoặc code location.
- Severity/type.
- Trạng thái issue.
- New/existing classification.
- Revision được phân tích.

Sau đó phân loại:

- **Matched:** cùng finding xuất hiện trong cả PR và main.
- **PR-only:** chỉ thấy trong PR analysis.
- **Main-only:** chỉ thấy trong main analysis.
- **Changed:** finding tương ứng nhưng rule, location, severity hoặc trạng thái khác.
- **Uncomparable:** thiếu metadata hoặc scope không tương thích để kết luận.

Không coi fingerprint khác nhau luôn là issue khác nhau. Refactor, rename hoặc thay đổi rule có thể làm fingerprint đổi. Với trường hợp không rõ, chuyển sang review thủ công.

### 10.3. Đối chiếu quality gate

Ghi rõ từng condition:

| Điều kiện | PR | Main | Cách xử lý khi khác |
| --- | --- | --- | --- |
| New blocker/critical issues | Pass/Fail | Pass/Fail | Kiểm tra finding identity, baseline và rule profile. |
| New-code coverage | Giá trị PR | Giá trị main | Kiểm tra report, source scope và new-code definition. |
| Duplication on new code | Giá trị PR | Giá trị main | Kiểm tra block, threshold và file exclusions. |
| Complexity | Giá trị PR | Giá trị main | So sánh function/source tại revision được phân tích. |
| Gate status | Pass/Fail | Pass/Fail | Kiểm tra từng condition thay vì chỉ so trạng thái tổng. |

Chỉ so sánh condition có cùng định nghĩa. Nếu PR và main dùng baseline khác nhau, đánh dấu không tương đương và giải thích lý do.

## 11. Quy trình điều tra khi main khác PR

Khi phát hiện sai khác, hãy đi theo thứ tự để tránh sửa nhầm cấu hình.

### Bước 1: Xác minh đúng cặp analysis

Kiểm tra PR ID, source head SHA, target SHA, merge SHA, main SHA và task ID. Xác nhận main analysis chạy sau merge trên đúng commit.

### Bước 2: So sánh nội dung mã

So sánh tree hoặc diff giữa revision PR được phân tích và revision main sau merge. Kiểm tra conflict resolution, commit mới, generated output và file bị di chuyển.

### Bước 3: So sánh baseline và scope

Đối chiếu merge base, new-code period, source/test roots, exclusions và phạm vi branch. Nếu khác, ghi rõ metric/finding nào không thể so sánh trực tiếp.

### Bước 4: So sánh toolchain và profile

Kiểm tra scanner, analyzer, JDK, compiler, dependency resolution, quality profile, rule parameters và quality gate version.

### Bước 5: Kiểm tra test và coverage evidence

Xác minh test task, test count, execution data, report path, report timestamp và class/source mapping.

### Bước 6: Phân loại sai khác

Chọn một nguyên nhân chính hoặc nhiều nguyên nhân có bằng chứng:

- Nội dung merge khác.
- Baseline/scope khác.
- Tool/profile khác.
- Build/test/report khác.
- Issue lifecycle/branch tracking khác.
- Scanner hoặc pipeline lỗi.

### Bước 7: Hành động và chạy lại

Nếu finding là vấn đề thật, tạo công việc sửa hoặc hotfix theo mức độ. Nếu cấu hình không nhất quán, sửa pipeline/profile và chạy lại analysis trên revision đúng. Nếu chỉ do phạm vi metric khác nhau, ghi rõ và điều chỉnh báo cáo so sánh để tránh kết luận sai.

## 12. Ví dụ: PR gate pass nhưng main gate fail

Một PR thêm tính năng xử lý hoàn tiền. PR analysis chạy trên source head A và target branch main ở SHA T1. Coverage mã mới đạt ngưỡng, không có issue nghiêm trọng mới và gate pass.

Trong lúc merge, main đã nhận commit T2 làm thay đổi một interface. PR được merge bằng merge commit M, trong đó conflict resolution chỉnh lại một method xử lý trạng thái. Main analysis trên M phát hiện một nhánh xử lý exception mới không được test và một issue correctness.

Quy trình điều tra:

1. Xác nhận PR analysis dùng A/T1 và main analysis dùng M.
2. So sánh diff A với tree M để tìm phần conflict resolution và thay đổi từ T2.
3. Kiểm tra test coverage report được tạo từ class files của M.
4. Xác nhận finding correctness có thể xảy ra trong nhánh mới.
5. Sửa logic và bổ sung test cho exception path.
6. Chạy lại main analysis và xác nhận gate đạt.
7. Cập nhật quy trình để conflict resolution hoặc merge queue tạo revision mới phải được kiểm tra trước khi hoàn tất merge.

Trong ví dụ này, PR gate pass không sai: nó phản ánh revision đã được phân tích. Khoảng trống nằm ở nội dung cuối cùng sau merge chưa được kiểm tra tương ứng.

## 13. Ví dụ: finding main-only do cấu hình khác

Một PR không có finding về một API sử dụng dữ liệu đầu vào. Sau merge, main analysis báo một security issue ở cùng method.

Điều tra cho thấy PR scanner dùng quality profile P1, còn main scanner dùng P2 với rule mới được bật. Source SHA và nội dung method giống nhau.

Hành động:

- Xác nhận rule và điều kiện phát hiện của P2.
- Kiểm tra P1 có thiếu rule hay tham số khác không.
- Đồng bộ cấu hình nếu PR và main cần cùng policy.
- Nếu rule mới được chủ ý bật trên main, cập nhật PR pipeline và thông báo thời điểm áp dụng.
- Chạy lại analysis với cấu hình nhất quán để xác định finding có thể phát hiện trước merge hay không.

Sai khác này là configuration drift. Không nên xóa finding hoặc thêm suppression chỉ vì nó xuất hiện sau merge.

## 14. Xử lý khi main analysis thất bại hoặc chưa có kết quả

Phân biệt các trạng thái:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Analysis succeeded, gate passed | Main analysis hoàn tất và đạt điều kiện gate. | Lưu bằng chứng và tiếp tục theo dõi. |
| Analysis succeeded, gate failed | Phân tích hoàn tất nhưng có condition không đạt. | Triage finding/metric và xử lý theo policy main. |
| Build/test failed | Không tạo đủ bằng chứng cho analysis hoặc coverage. | Sửa lỗi build/test; không diễn giải là gate pass. |
| Scanner upload failed | Report chưa được gửi thành công. | Kiểm tra kết nối, credentials, server và retry an toàn. |
| Server processing pending | Task đang xử lý. | Chờ đúng task ID trong timeout budget. |
| Analysis timed out | Chưa có kết quả cuối trong thời gian chờ. | Kiểm tra task server-side và trạng thái trước khi retry. |
| Analysis missing | Không có task/report tương ứng với merge SHA. | Điều tra trigger, branch filter và pipeline condition. |
| Stale analysis | Kết quả thuộc commit main cũ hơn head hiện tại. | Không dùng làm trạng thái hiện tại; chạy analysis cho head SHA mới. |

Không coi việc main pipeline không chạy hoặc scanner timeout là trạng thái quality gate pass. Required check nên phản ánh chính xác trạng thái chưa có bằng chứng.

## 15. Chính sách vận hành đề xuất

Để giảm sai khác khó giải thích:

1. PR pipeline và main pipeline dùng chung định nghĩa source scope, toolchain và profile khi mục tiêu là so sánh trực tiếp.
2. Mọi kết quả đều gắn với commit SHA và analysis/task ID.
3. PR được phân tích lại khi source head hoặc target branch thay đổi theo policy.
4. Merge queue hoặc cơ chế tương đương có thể chạy kiểm tra trên merge result trước khi cập nhật main.
5. Main pipeline luôn phân tích commit thực tế sau merge.
6. Conflict resolution hoặc thay đổi nội dung trong lúc merge phải được kiểm tra trên revision cuối.
7. Quality gate fail trên main cần có quy trình triage và khắc phục rõ ràng.
8. Baseline và new-code definition được quản lý tập trung, có version hoặc lịch sử thay đổi.
9. Scanner/profile upgrade được triển khai có kế hoạch và ghi nhận điểm chuyển đổi metrics.
10. Báo cáo so sánh phân biệt sai khác thật với sai khác do scope, baseline hoặc toolchain.

Không nhất thiết mọi dự án phải chạy toàn bộ test trên cả PR và main. Có thể dùng test nhanh trong PR và test đầy đủ sau merge, nhưng phải nêu rõ mức bằng chứng của từng lần chạy.

## 16. Những sai lầm thường gặp

**Coi PR gate pass là bảo đảm main sẽ pass:** revision sau merge có thể khác. Phân tích lại commit main thực tế.

**So sánh chỉ bằng branch name:** cùng tên branch không bảo đảm cùng SHA hoặc baseline. Lưu commit và merge metadata.

**Dùng lại coverage report của PR cho main:** report có thể không khớp bytecode sau merge. Tạo report cho revision main.

**Cho rằng mọi issue cũ biến mất khi merge:** issue lifecycle và branch tracking có thể khác nhau. Đối chiếu finding identity và trạng thái.

**Bỏ qua merge conflict resolution:** phần giải quyết conflict có thể chưa từng được scan. Chạy kiểm tra trên merge result cuối.

**Không đồng bộ quality profile:** PR và main có thể đánh giá hai chính sách khác nhau. Quản lý cấu hình và thời điểm áp dụng.

**So sánh tổng issue hoặc coverage mà không xem scope:** branch analysis và PR analysis có thể đo phạm vi khác nhau. Chỉ so condition có định nghĩa tương đương.

**Tự động coi main-only finding là false positive:** finding có thể là vấn đề thật được đưa vào bởi merge. Điều tra code path và bằng chứng.

**Không xử lý main analysis bị thiếu:** thiếu kết quả không có nghĩa đạt gate. Kiểm tra trigger và trạng thái task.

**Không liên kết PR với merge analysis:** nhóm không thể xác định thay đổi nào tạo ra sai khác. Lưu PR ID, SHA và analysis ID.

## 17. Checklist xác minh PR và main sau merge

- [ ] PR analysis lưu source head SHA và target SHA.
- [ ] Main analysis lưu commit SHA thực tế sau merge.
- [ ] Merge strategy và conflict resolution được truy vết.
- [ ] PR analysis và main analysis dùng đúng source/test scope.
- [ ] Scanner, analyzer, JDK và quality profile version được ghi nhận.
- [ ] New-code definition và baseline được lưu cho từng analysis.
- [ ] Test và coverage report thuộc đúng revision.
- [ ] Main pipeline được kích hoạt sau merge và chờ đúng analysis task.
- [ ] Kết quả stale hoặc thiếu không được coi là gate pass.
- [ ] Finding được đối chiếu bằng rule, key, fingerprint và code context.
- [ ] PR-only và main-only findings được phân loại trước khi kết luận.
- [ ] Metrics chỉ được so sánh khi định nghĩa và scope tương đương.
- [ ] Gate conditions được so sánh từng điều kiện, không chỉ trạng thái tổng.
- [ ] Sai khác do source, baseline, profile, build hoặc issue lifecycle được ghi rõ.
- [ ] Main gate fail có owner, hành động và kết quả xác minh sau sửa.
- [ ] Lịch sử analysis và liên kết PR-to-merge được giữ để audit.

PR analysis giúp kiểm soát thay đổi trước khi tích hợp; main branch analysis xác nhận chất lượng của nội dung thực tế sau merge. Khi mỗi kết quả gắn với đúng revision, baseline, profile và test evidence, nhóm có thể phát hiện sai khác có ý nghĩa, giải thích được nguyên nhân và cải thiện quy trình merge thay vì chỉ nhìn hai trạng thái pass/fail.
