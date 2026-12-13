# Định danh dự án, nhánh, commit và lần phân tích

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, đánh giá chất lượng mã được tích hợp vào commit, pull request (PR) và CI thông qua rule, quality profile, quality gate và các chỉ số như coverage, duplication, complexity. Để kết quả phân tích có thể tin cậy và so sánh được, hệ thống phải xác định chính xác **dự án nào**, **nhánh nào**, **commit nào** và **lần phân tích nào** đang được xử lý.

Bốn định danh này liên kết với nhau nhưng có vai trò khác nhau. Dự án xác định phạm vi mã và cấu hình chất lượng. Nhánh mô tả một dòng phát triển trong repository. Commit xác định chính xác phiên bản mã nguồn bất biến. Lần phân tích ghi nhận kết quả của một lần chạy công cụ trên một phiên bản mã với cấu hình và dữ liệu đầu vào cụ thể.

Nếu pipeline phân tích đúng mã nhưng gắn kết quả vào sai dự án, nhánh hoặc commit, dashboard có thể hiển thị dữ liệu sai, PR nhận trạng thái không đúng và nhóm không thể truy vết nguyên nhân. Vì vậy, định danh là nền tảng của kiến trúc đánh giá chất lượng liên tục.

## 1. Bốn khái niệm định danh cốt lõi

### 1.1. Dự án (Project)

Dự án là đơn vị quản lý mã nguồn và kết quả chất lượng trong hệ thống phân tích. Mỗi dự án thường có một khóa định danh ổn định, chẳng hạn project key, dùng để liên kết repository hoặc một phạm vi mã với cấu hình và dữ liệu phân tích.

Một dự án có thể lưu trữ:

- Khóa dự án và tên hiển thị.
- Repository hoặc đường dẫn nguồn được phân tích.
- Ngôn ngữ và loại dự án.
- Quality profile được áp dụng.
- Quality gate và các điều kiện chất lượng.
- Cấu hình loại trừ, thư mục nguồn và thư mục kiểm thử.
- Các nhánh, PR và lịch sử phân tích.
- Danh sách issue, metric và báo cáo.

Tên hiển thị có thể thay đổi để dễ đọc, nhưng khóa dự án thường cần ổn định để tích hợp CI và tham chiếu dữ liệu. Không nên tự tạo khóa mới cho mỗi nhánh hoặc mỗi commit nếu kiến trúc mong muốn quản lý chúng trong cùng một dự án.

Một repository có thể tương ứng với một dự án phân tích. Trong một số kiến trúc, một monorepo có thể được chia thành nhiều dự án phân tích theo dịch vụ hoặc thành phần. Quyết định này phụ thuộc ranh giới sở hữu mã, cấu hình và nhu cầu báo cáo của tổ chức.

### 1.2. Nhánh (Branch)

Nhánh là một tên tham chiếu đến dòng phát triển trong hệ thống quản lý phiên bản. Ví dụ:

- main: nhánh chính, thường đại diện cho trạng thái phát triển ổn định.
- develop: nhánh tích hợp các thay đổi đang phát triển, nếu quy trình của nhóm sử dụng.
- feature/refund-flow: nhánh triển khai một chức năng.
- release/2.4: nhánh chuẩn bị phát hành.
- hotfix/payment-timeout: nhánh sửa lỗi khẩn cấp.

Tên nhánh giúp hệ thống phân biệt ngữ cảnh phát triển và hiển thị kết quả cho đúng nơi. Tuy nhiên, nhánh là một tham chiếu có thể di chuyển: sau mỗi lần push, nó có thể trỏ đến commit mới.

Vì vậy, tên nhánh không đủ để xác định chính xác mã nguồn của một lần phân tích. Hệ thống cần cả tên nhánh và commit SHA tương ứng.

Một số nền tảng phân tích có khái niệm nhánh chính (main branch) và nhánh phụ. Nhánh chính thường là mốc để xem xu hướng chất lượng tổng thể hoặc xác định phần mã mới. Nhánh chính trong hệ thống phân tích cần khớp với nhánh mà repository và CI coi là nguồn chuẩn. Nếu cấu hình sai, dữ liệu lịch sử và phép so sánh New Code có thể không chính xác.

### 1.3. Commit

Commit là một bản ghi thay đổi trong hệ thống quản lý phiên bản. Commit SHA hoặc commit hash xác định một đối tượng commit cụ thể. Với Git, SHA là định danh nội dung có tính bất biến: khi mã thay đổi và tạo commit mới, SHA cũng thay đổi.

Một commit thường gắn với:

- Danh sách thay đổi so với commit cha.
- Tác giả và người tạo commit.
- Thời điểm tạo commit.
- Thông điệp mô tả thay đổi.
- Tham chiếu đến commit cha.
- SHA dùng để truy xuất chính xác phiên bản.

Trong CI, commit SHA là bằng chứng quan trọng để xác nhận scanner đã phân tích đúng revision. Nếu job được kích hoạt bởi một PR nhưng checkout nhầm nhánh đích hoặc một commit cũ, kết quả phân tích có thể không phản ánh nội dung PR hiện tại.

Tên nhánh có thể trỏ sang commit khác trong lúc pipeline đang chạy. Vì vậy, pipeline nên ghi nhận SHA thực tế được checkout và sử dụng SHA đó xuyên suốt các bước build, test, coverage và phân tích.

### 1.4. Lần phân tích (Analysis)

Lần phân tích là một lần công cụ xử lý mã nguồn và dữ liệu liên quan, áp dụng cấu hình đã chọn rồi tạo ra kết quả. Một lần phân tích có thể được xem như một ảnh chụp kết quả tại thời điểm chạy.

Thông tin thường cần lưu hoặc truy xuất gồm:

- Project key.
- Branch name hoặc thông tin PR.
- Commit SHA.
- Thời điểm phân tích.
- Phiên bản scanner, analyzer hoặc engine.
- Quality profile và cấu hình liên quan.
- Phạm vi mã nguồn được phân tích.
- Báo cáo coverage và dữ liệu kiểm thử đã nhập.
- Issue, metric và trạng thái quality gate.
- Trạng thái hoàn tất hoặc lỗi của lần phân tích.

Một pipeline run và một analysis không nhất thiết là cùng một đối tượng. Pipeline run là lần thực thi workflow CI; nó có thể chứa nhiều job. Analysis là kết quả do công cụ phân tích tạo ra trong một job hoặc một bước cụ thể. Một pipeline có thể tạo nhiều kết quả phân tích cho các dự án hoặc nhánh khác nhau.

Nếu cùng một commit được phân tích nhiều lần với cấu hình khác nhau, các lần phân tích có thể tạo kết quả khác nhau. Khi điều tra, cần biết cả SHA và cấu hình được dùng ở lần phân tích đó.

## 2. Quan hệ giữa Project, Branch, Commit và Analysis

Có thể hình dung cấu trúc định danh như sau:

~~~mermaid
flowchart TD
    P["Project: project key"] --> M["Main branch: main"]
    P --> F["Feature branch: feature/refund-flow"]
    M --> C1["Commit: SHA A"]
    M --> C2["Commit: SHA B"]
    F --> C3["Commit: SHA C"]
    C1 --> A1["Analysis A1"]
    C2 --> A2["Analysis A2"]
    C3 --> A3["Analysis A3"]
    A1 --> R1["Issues + Metrics + Gate"]
    A2 --> R2["Issues + Metrics + Gate"]
    A3 --> R3["Issues + Metrics + Gate"]
~~~

Quan hệ cần giữ nhất quán:

- Một project quản lý một hoặc nhiều nhánh phân tích.
- Mỗi nhánh tại một thời điểm trỏ đến một commit cụ thể.
- Một commit có thể được phân tích một hoặc nhiều lần.
- Mỗi analysis cần tham chiếu đến đúng project và đúng revision.
- PR analysis cần gắn với đúng PR, nhánh nguồn, nhánh đích và commit nguồn được kiểm tra.

Nhánh là ngữ cảnh phát triển, commit là phiên bản mã cụ thể, analysis là kết quả của công cụ trên phiên bản đó. Khi báo cáo hiển thị issue hoặc metric, người dùng cần có khả năng truy ngược về đúng commit và lần phân tích.

### 2.1. Ví dụ quan hệ định danh

Giả sử repository payment-platform có project key payment-platform trong hệ thống phân tích. Developer tạo nhánh feature/refund-flow từ main, sau đó push commit a81f2c....

| Thuộc tính | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Project key | payment-platform | Đơn vị quản lý chất lượng |
| Repository | org/payment-platform | Nguồn mã |
| Main branch | main | Mốc phát triển chính |
| Branch | feature/refund-flow | Nhánh đang triển khai |
| Commit SHA | a81f2c... | Revision chính xác được phân tích |
| Pull request | #248 | Yêu cầu hợp nhất nhánh nguồn vào nhánh đích |
| Analysis ID | analysis-2026-04-18-001 | Ví dụ định danh kết quả phân tích |
| Quality gate | Failed | Kết quả áp dụng chính sách lên analysis |

Các giá trị trên chỉ minh họa cách liên kết dữ liệu. Tên trường, cách tạo analysis ID và mô hình lưu trữ phụ thuộc nền tảng.

## 3. Định danh trong quy trình commit và Pull Request

### 3.1. Phân tích commit

Khi developer push commit lên repository, webhook hoặc trigger CI có thể khởi chạy pipeline. Pipeline cần xác định:

1. Repository nào đã thay đổi.
2. Nhánh nào nhận commit.
3. Commit SHA nào cần build và phân tích.
4. Project key nào tương ứng với repository hoặc thành phần mã.
5. Báo cáo test và coverage nào thuộc commit đó.

Nếu commit được push liên tiếp nhiều lần, pipeline có thể chạy đồng thời cho nhiều SHA. Kết quả của mỗi lần chạy phải gắn với revision tương ứng để không ghi đè hoặc hiển thị nhầm kết quả.

Ví dụ:

~~~text
feature/refund-flow
  ├── commit A: thêm API hoàn tiền
  ├── commit B: bổ sung kiểm tra quyền
  └── commit C: sửa xử lý timeout

Pipeline A -> phân tích commit A
Pipeline B -> phân tích commit B
Pipeline C -> phân tích commit C
~~~

Khi pipeline C hoàn tất, PR cần hiển thị trạng thái của revision mới nhất được yêu cầu kiểm tra. Một pipeline cũ hoàn tất muộn không nên khiến PR hiển thị kết quả của commit cũ như thể đó là kết quả mới nhất. Nền tảng CI và tích hợp phân tích cần có cơ chế nhận diện revision và cập nhật trạng thái phù hợp.

### 3.2. Phân tích Pull Request

PR kết nối một nhánh nguồn (source branch) với một nhánh đích (target branch). Phân tích PR thường cần các thông tin:

- Project key.
- PR number hoặc ID.
- Tên nhánh nguồn.
- Tên nhánh đích.
- Commit SHA của revision PR đang kiểm tra.
- Mốc so sánh hoặc thông tin SCM cần thiết để xác định phần thay đổi.

Ví dụ, PR #248 có source branch feature/refund-flow và target branch main. Scanner cần phân tích nội dung của source revision tương ứng, đồng thời biết target branch để xác định phần thay đổi và gắn kết quả vào đúng PR.

PR analysis thường tập trung vào phần mã mới hoặc phần thay đổi trong PR. Tuy nhiên, phạm vi chính xác tùy nền tảng: có hệ thống phân tích toàn bộ source branch rồi tính New Code; có hệ thống dùng metadata PR và SCM để tạo kết quả gắn với diff.

Không nên suy luận rằng mọi issue xuất hiện trên PR đều được tạo bởi PR đó. Một issue có thể tồn tại ở nhánh nguồn từ trước hoặc được phát hiện trong phần mã cũ. Cần dựa vào phạm vi New Code, diff và thông tin issue để phân biệt.

### 3.3. Source branch và target branch

Hai nhánh có vai trò khác nhau:

- **Source branch:** chứa thay đổi được đề xuất.
- **Target branch:** nhánh mà thay đổi sẽ được hợp nhất vào.

Nếu source và target bị đảo, hoặc target không đúng nhánh đích thực tế, kết quả so sánh có thể sai. Điều này ảnh hưởng đến xác định New Code, issue mới, diff và trạng thái PR.

Khi PR được cập nhật sau mỗi lần push, SHA của source branch thay đổi. Pipeline cần phân tích SHA mới và gửi trạng thái cho đúng PR. Khi target branch thay đổi, một số nền tảng có thể yêu cầu phân tích hoặc cập nhật lại để phản ánh baseline mới.

## 4. Nhánh chính và đường cơ sở chất lượng

Nhánh chính đóng vai trò quan trọng trong việc theo dõi chất lượng tổng thể và xác định mã mới. Trong nhiều quy trình, main là nhánh chính, nhưng tên nhánh thực tế có thể khác.

### 4.1. Xác định đúng main branch

Cấu hình main branch cần nhất quán giữa:

- Repository và quy ước Git của nhóm.
- Thiết lập nhánh trong hệ thống phân tích.
- Cấu hình trigger CI.
- Chính sách merge và release.
- Mốc tham chiếu dùng cho New Code.

Nếu repository dùng trunk nhưng hệ thống phân tích vẫn coi master là nhánh chính cũ, dashboard có thể hiển thị sai ngữ cảnh. PR so với trunk cũng có thể bị tính dựa trên baseline không đúng.

Nên xác nhận nhánh chính khi tạo project, khi đổi quy ước repository hoặc khi di chuyển mã nguồn. Sau khi đổi, cần kiểm tra lịch sử và cách nền tảng xử lý dữ liệu của nhánh cũ.

### 4.2. New Code và baseline

New Code là phạm vi mã được xác định là mới theo một mốc tham chiếu. Tùy công cụ, mốc này có thể là:

- Một nhánh tham chiếu.
- Một phiên bản phát hành.
- Một commit cụ thể.
- Một khoảng thời gian.
- Một cơ chế xác định thay đổi do nền tảng cung cấp.

Baseline giúp hệ thống phân biệt vấn đề mới với nợ kỹ thuật đã tồn tại. Quality gate có thể áp dụng điều kiện lên New Code để ngăn PR đưa thêm vấn đề vào codebase mà không buộc mọi thay đổi phải giải quyết toàn bộ issue cũ.

Ví dụ, dự án đã có 120 issue code smell trên main branch. Một PR thêm 2 issue mới. Nếu gate chỉ theo dõi New Code, nhóm có thể yêu cầu PR không tạo issue nghiêm trọng mới và giữ coverage mã mới đạt ngưỡng, trong khi 120 issue cũ được quản lý qua backlog.

Để so sánh có ý nghĩa, baseline cần được định nghĩa ổn định. Nếu thay đổi mốc tham chiếu tùy tiện giữa các lần phân tích, số lượng issue mới và metric New Code có thể thay đổi dù mã nguồn không thay đổi tương ứng.

### 4.3. Phân biệt chất lượng toàn dự án và chất lượng mã mới

| Phạm vi | Mục đích | Câu hỏi |
|---|---|---|
| Toàn dự án (overall code) | Theo dõi tình trạng và nợ kỹ thuật tích lũy | Codebase hiện tại đang có chất lượng như thế nào? |
| Mã mới (New Code) | Kiểm soát tác động của thay đổi gần đây | Thay đổi này có đưa thêm vấn đề vào dự án không? |
| PR diff | Xem xét trực tiếp phần thay đổi được đề xuất | Dòng mã nào trong PR cần review hoặc sửa? |

Các phạm vi có thể dùng chung một số dữ liệu nhưng không nên đánh đồng. Dashboard toàn dự án có thể chứa issue cũ, còn PR gate có thể chỉ xét mã mới. Reviewer cần biết rõ phạm vi trước khi diễn giải số liệu.

## 5. Metadata cần truyền cho scanner và CI

Scanner cần nhận đủ thông tin để liên kết kết quả với đúng dự án và revision. Tùy nền tảng, một số metadata có thể được tự động phát hiện từ môi trường CI hoặc cần truyền qua tham số.

Một cấu hình khái niệm có thể biểu diễn như sau:

~~~yaml
analysis:
  project_key: payment-platform
  repository: org/payment-platform
  branch:
    name: feature/refund-flow
    main_branch: main
  revision:
    commit_sha: a81f2c7
  pull_request:
    id: "248"
    source_branch: feature/refund-flow
    target_branch: main
  inputs:
    source_paths:
      - src
    test_paths:
      - tests
    coverage_report: reports/coverage.xml
~~~

Đây là YAML minh họa cho mô hình metadata, không phải tệp cấu hình dùng trực tiếp cho một sản phẩm cụ thể. Tên tham số, cách truyền và khả năng tự phát hiện phụ thuộc scanner, CI provider và nền tảng phân tích.

### 5.1. Project key

Project key cần:

- Ổn định giữa các lần chạy.
- Duy nhất trong phạm vi hệ thống quản lý.
- Được cấp quyền phù hợp cho token hoặc tài khoản CI.
- Khớp với project đã được tạo và cấu hình.
- Được quản lý tập trung để tránh mỗi pipeline dùng một khóa khác nhau.

Nếu project key không đúng, scanner có thể từ chối phân tích hoặc tạo kết quả ở một project khác nếu quyền và cấu hình cho phép. Điều này gây phân mảnh lịch sử và dashboard.

### 5.2. Branch name và Pull Request metadata

Branch name phải khớp với tên nhánh thực tế theo quy ước của repository. Không nên tự ghép hoặc cắt tên nhánh từ chuỗi ref nếu không hiểu định dạng CI provider trả về.

Đối với PR, cần phân biệt biến môi trường của source branch, target branch và PR number. Một số CI checkout mã ở merge commit tổng hợp thay vì source commit thuần. Khi đó, cần hiểu scanner yêu cầu SHA hoặc metadata nào để nhận diện PR chính xác.

### 5.3. Commit SHA

Nên lấy SHA từ revision đã checkout trong job, không lấy từ một tham chiếu có thể thay đổi sau đó. Nếu pipeline có bước checkout nhiều lần hoặc chuyển nhánh giữa các job, phải bảo đảm các bước build, test và analysis dùng cùng revision.

Có thể lưu SHA trong log hoặc artifact metadata để đối chiếu khi điều tra. Không nên chỉ lưu tên nhánh vì nhánh có thể đã tiến lên commit mới.

### 5.4. Nguồn mã và báo cáo test

Định danh đúng vẫn chưa đủ nếu scanner đọc sai phạm vi mã hoặc nhập nhầm báo cáo coverage. Pipeline cần bảo đảm:

- Source path trỏ đến mã thuộc project.
- Test path được nhận diện đúng theo cấu hình.
- Báo cáo coverage được tạo bởi test của cùng revision.
- Định dạng và đường dẫn báo cáo phù hợp scanner.
- Generated code, vendor code hoặc mã ngoài phạm vi được xử lý theo chính sách rõ ràng.

Nếu báo cáo coverage từ job khác hoặc commit khác được nhập vào, metric có thể không khớp với mã đang phân tích. Hãy gắn artifact với commit SHA hoặc pipeline run để tránh trộn dữ liệu.

## 6. Luồng kiến trúc từ repository đến kết quả chất lượng

Một kiến trúc tích hợp phổ biến gồm repository, CI, scanner, hệ thống phân tích và nơi hiển thị kết quả.

~~~mermaid
flowchart LR
    A["Git Repository"] --> B["CI Trigger"]
    B --> C["Checkout exact commit"]
    C --> D["Build và Test"]
    D --> E["Coverage Report"]
    C --> F["Scanner"]
    E --> F
    F --> G["Analysis Server"]
    G --> H["Project / Branch / PR"]
    G --> I["Issues và Metrics"]
    I --> J["Quality Gate"]
    J --> K["PR Status / Dashboard"]
    K --> L["Review và quyết định merge"]
~~~

### 6.1. Repository

Repository là nguồn chuẩn của mã. Nó cung cấp commit, nhánh, tag, lịch sử thay đổi và thông tin PR thông qua nền tảng quản lý mã nguồn. Mỗi lần phân tích phải bắt đầu từ revision có thể xác định và truy xuất lại.

### 6.2. CI runner

CI runner thực thi workflow. Runner checkout mã, cài đặt phụ thuộc, build, chạy test và gọi scanner. CI cần giữ nhất quán project key, branch/PR metadata và commit SHA qua các bước.

Runner có thể chạy trên máy ảo tạm thời hoặc môi trường container. Vì môi trường có thể được tạo mới ở mỗi lần chạy, cấu hình phân tích nên được quản lý trong repository hoặc hệ thống CI để tái lập.

### 6.3. Scanner và analyzer

Scanner thu thập mã nguồn, cấu hình, dữ liệu SCM và báo cáo kiểm thử rồi gửi dữ liệu đến hệ thống phân tích. Analyzer áp dụng rule/profile và tính hoặc tổng hợp các metric mà nền tảng hỗ trợ.

Phiên bản scanner và analyzer có thể ảnh hưởng kết quả. Khi nâng cấp, nên ghi nhận phiên bản và theo dõi thay đổi để giải thích nếu issue hoặc metric biến động.

### 6.4. Analysis server

Analysis server tiếp nhận dữ liệu, xử lý kết quả và lưu theo project cùng branch hoặc PR. Nó cung cấp issue, metric, lịch sử và trạng thái gate cho dashboard hoặc tích hợp PR.

Một lần scanner gửi dữ liệu thành công chưa chắc đồng nghĩa analysis đã xử lý hoàn tất. Một số nền tảng xử lý bất đồng bộ. Pipeline nên chờ trạng thái phân tích cuối cùng theo cơ chế tích hợp được hỗ trợ trước khi kết luận gate Passed hoặc Failed.

### 6.5. PR và dashboard

Kết quả cuối cùng cần được hiển thị đúng nơi:

- Dashboard project cho tình trạng tổng thể.
- Dashboard branch cho dòng phát triển cụ thể.
- PR decoration hoặc check status cho thay đổi đang review.
- Báo cáo chi tiết để mở issue, xem metric và theo dõi nguyên nhân.

Nếu định danh bị sai, kết quả có thể xuất hiện ở dashboard khác hoặc PR không nhận trạng thái. Do đó, cần kiểm tra cả dữ liệu phân tích và vị trí hiển thị.

## 7. Những lỗi định danh thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Kết quả xuất hiện trong project khác | Project key sai hoặc biến CI dùng nhầm | Kiểm tra tham số scanner và project key trong log |
| Nhánh không xuất hiện trong dashboard | Branch name không được truyền hoặc sai quy ước | Đối chiếu tên branch tại checkout và metadata gửi lên |
| PR không nhận trạng thái phân tích | Thiếu PR ID, source/target branch sai hoặc token thiếu quyền | Kiểm tra metadata PR, quyền tích hợp và log scanner |
| Dashboard hiển thị commit cũ | Job phân tích revision cũ hoặc pipeline cũ hoàn tất muộn | So sánh commit SHA trong CI với SHA trên dashboard |
| Coverage trống hoặc không khớp | Báo cáo không được tạo, sai đường dẫn hoặc thuộc revision khác | Kiểm tra artifact coverage, SHA và log import |
| Issue mới tăng bất thường | Baseline, main branch hoặc phạm vi New Code sai | Kiểm tra cấu hình nhánh chính và mốc tham chiếu |
| Phân tích bị ghi nhận nhiều lần | Nhiều job gửi kết quả cho cùng project/branch/revision hoặc retry không được kiểm soát | Kiểm tra trigger, job matrix và lịch sử analysis |
| PR bị so sánh với nhánh đích sai | Target branch metadata không chính xác | Đối chiếu cấu hình PR với repository |

### 7.1. Checkout nhầm revision

Một lỗi phổ biến là pipeline được kích hoạt từ PR nhưng job checkout nhánh mặc định của repository. Scanner khi đó phân tích mã của main branch thay vì source revision.

Cách kiểm tra:

1. Xem commit SHA được checkout trong log.
2. So sánh SHA đó với revision của PR.
3. Kiểm tra CI trigger và chiến lược checkout.
4. Xác minh các job build, test và analysis đều dùng cùng revision.
5. Chạy lại pipeline trên revision đúng.

### 7.2. Shallow clone và thiếu lịch sử SCM

Một số pipeline checkout repository với lịch sử rút gọn (shallow clone) để tiết kiệm thời gian. Tuy nhiên, scanner hoặc tính năng phân tích PR có thể cần lịch sử SCM, merge base hoặc thông tin blame để xác định thay đổi.

Nếu thiếu lịch sử, hệ thống có thể không xác định đúng dòng mới, tác giả hoặc phạm vi so sánh. Cần kiểm tra yêu cầu của nền tảng và cấu hình fetch depth. Khi cần, cấu hình CI lấy đủ lịch sử hoặc các commit liên quan theo hướng dẫn của scanner.

### 7.3. Detached HEAD và tên nhánh

Một số CI checkout trực tiếp commit SHA trong trạng thái detached HEAD. Mã nguồn vẫn đúng nhưng tên nhánh có thể không có sẵn như khi checkout branch thông thường.

Nếu scanner không tự nhận diện branch name từ metadata CI, pipeline cần truyền branch name rõ ràng theo cơ chế được hỗ trợ. Không nên suy luận tên nhánh từ chuỗi ref mà không xử lý các trường hợp PR, tag và merge ref.

### 7.4. Nhiều job ghi kết quả đồng thời

Trong pipeline có job matrix hoặc nhiều workflow, nhiều scanner có thể cùng gửi kết quả cho một project và branch. Nếu chúng đại diện cho các module hoặc cấu hình khác nhau nhưng cùng ghi vào một phạm vi, dữ liệu có thể bị trộn hoặc trạng thái mới nhất không rõ ràng.

Nên xác định ranh giới project và trách nhiệm của từng job. Nếu một project có nhiều bước phân tích, cần dùng cơ chế tổng hợp hoặc thứ tự xử lý mà nền tảng hỗ trợ. Tránh để các job độc lập cùng ghi một kết quả branch mà không có quy ước.

## 8. Tổ chức project trong monorepo và nhiều repository

Không phải lúc nào một repository cũng tương ứng một project phân tích. Với monorepo, một repository có thể chứa nhiều dịch vụ, thư viện hoặc ứng dụng. Nhóm cần quyết định phân tích ở cấp repository hay chia thành nhiều project.

### 8.1. Một project cho toàn monorepo

Cách này phù hợp khi:

- Các thành phần có cùng vòng đời phát triển.
- Cùng một nhóm sở hữu và chịu trách nhiệm chất lượng.
- Cấu hình rule/profile và quality gate tương đối đồng nhất.
- Nhóm cần báo cáo chất lượng tổng thể cho toàn repository.

Ưu điểm là quản lý tập trung và dễ theo dõi bức tranh chung. Tuy nhiên, issue và metric có thể khó phân bổ cho từng dịch vụ nếu phạm vi mã lớn và nhiều nhóm cùng làm việc.

### 8.2. Nhiều project theo thành phần

Cách này phù hợp khi:

- Các dịch vụ có chủ sở hữu và lịch phát hành khác nhau.
- Công nghệ hoặc quality profile khác nhau.
- Quality gate cần điều kiện riêng.
- Nhóm muốn dashboard và backlog chất lượng độc lập.

Khi chia nhỏ, cần quy ước project key nhất quán và xác định source path riêng. Một thay đổi trong monorepo có thể kích hoạt phân tích nhiều project nếu ảnh hưởng đến thư viện dùng chung. Pipeline cần tránh phân tích thừa nhưng vẫn bảo đảm các thành phần phụ thuộc được kiểm tra.

### 8.3. Bảng quyết định tham khảo

| Tiêu chí | Một project | Nhiều project |
|---|---|---|
| Chủ sở hữu | Nhóm thống nhất | Nhiều nhóm độc lập |
| Quality profile | Tương tự nhau | Khác nhau đáng kể |
| Quality gate | Chính sách chung | Chính sách riêng theo thành phần |
| Vòng đời phát hành | Gần như cùng nhau | Độc lập |
| Báo cáo | Cần bức tranh toàn repository | Cần phân tích và trách nhiệm riêng |

Không có một cách chia phù hợp cho mọi monorepo. Cần cân bằng giữa tính độc lập, khả năng truy vết, độ phức tạp vận hành và nhu cầu báo cáo.

## 9. Bảo đảm khả năng truy vết và tái lập

Một kết quả phân tích chỉ hữu ích lâu dài khi nhóm có thể biết nó được tạo ra từ đâu và có thể điều tra lại.

Mỗi lần phân tích nên có thể truy vết ít nhất các thông tin sau:

| Nhóm dữ liệu | Thông tin cần lưu hoặc tra cứu |
|---|---|
| Nguồn mã | Repository URL hoặc định danh, project key |
| Ngữ cảnh Git | Branch, PR ID nếu có, target branch |
| Revision | Commit SHA được checkout |
| CI | Pipeline run ID, job ID, thời điểm chạy |
| Công cụ | Scanner/analyzer version |
| Cấu hình | Quality profile, gate và tham số quan trọng |
| Phạm vi | Source paths, exclusions, test paths |
| Dữ liệu kiểm thử | Loại báo cáo coverage, revision tạo báo cáo |
| Kết quả | Analysis ID, issue, metric, gate status |

Không nhất thiết mọi nền tảng đều hiển thị tất cả trường trong một trang. Nhóm có thể kết hợp log CI, artifact và metadata của analysis để tái dựng ngữ cảnh.

### 9.1. Tách dữ liệu ổn định và dữ liệu thay đổi

Một số thông tin ổn định trong thời gian dài:

- Project key.
- Repository mapping.
- Quy ước main branch.
- Chính sách quality gate.
- Quy tắc phân chia project trong monorepo.

Một số thông tin thay đổi theo mỗi lần chạy:

- Branch head SHA.
- PR ID hoặc trạng thái PR.
- Pipeline run ID.
- Analysis ID.
- Phiên bản công cụ.
- Coverage report và metric.
- Gate status.

Nên quản lý phần ổn định trong cấu hình có kiểm soát phiên bản hoặc thiết lập quản trị. Metadata theo lần chạy cần được ghi lại tự động để tránh sai sót thủ công.

### 9.2. Dùng cùng một revision xuyên suốt pipeline

Build, test, tạo coverage và phân tích chất lượng cần dùng cùng một commit. Nếu các bước chạy trên những revision khác nhau, báo cáo sẽ không còn nhất quán.

Ví dụ sai lệch:

- Build dùng commit A.
- Test chạy sau khi checkout commit B.
- Coverage được tạo từ commit B.
- Scanner phân tích commit C.

Khi đó, coverage và issue không mô tả cùng một mã nguồn. Pipeline có thể vẫn hoàn tất nhưng kết quả không đáng tin cậy.

Một nguyên tắc vận hành là cố định SHA ngay khi job bắt đầu và truyền giá trị đó qua các bước cần thiết. Nếu pipeline tạo merge commit tổng hợp cho PR, cần ghi nhận rõ loại revision đó và cách scanner liên kết nó với PR.

### 9.3. Quản lý quyền truy cập

Scanner thường cần token hoặc thông tin xác thực để gửi kết quả đến analysis server và có thể cần quyền đọc metadata PR. Nên:

- Dùng token có phạm vi quyền tối thiểu cần thiết.
- Lưu secret trong secret store của CI.
- Không ghi token vào log hoặc artifact.
- Phân biệt quyền đọc repository với quyền gửi analysis.
- Luân chuyển token theo chính sách tổ chức.
- Kiểm tra quyền của integration app khi PR decoration không hoạt động.

Lỗi xác thực hoặc quyền truy cập cần được phân biệt với lỗi chất lượng. Scanner không gửi được kết quả vì token hết hạn không có nghĩa quality gate Failed.

## 10. Ví dụ xuyên suốt: một PR từ commit đến quality gate

Giả sử nhóm phát triển dịch vụ thanh toán trong repository payment-platform. Project key là payment-platform, nhánh chính là main.

Developer mở PR #248 với source branch feature/refund-flow và target branch main. Commit mới nhất là a81f2c7.

Luồng xử lý:

1. Repository phát sự kiện khi PR được tạo hoặc cập nhật.
2. CI nhận PR ID, source branch, target branch và revision cần kiểm tra.
3. Runner checkout commit a81f2c7.
4. Build và test chạy trên revision đó.
5. Công cụ coverage tạo báo cáo từ chính lần chạy test.
6. Scanner gửi project key, PR metadata, commit SHA, source code và coverage report.
7. Analysis server xử lý dữ liệu, tạo issue và metric.
8. Quality gate áp dụng điều kiện đã cấu hình.
9. Trạng thái được gắn với PR #248 và revision tương ứng.
10. Reviewer xem kết quả cùng với diff và test report để quyết định bước tiếp theo.

Ví dụ kết quả:

| Thuộc tính | Kết quả |
|---|---|
| Project | payment-platform |
| PR | #248 |
| Source branch | feature/refund-flow |
| Target branch | main |
| Commit | a81f2c7 |
| Analysis | Hoàn tất |
| New Code coverage | 87% |
| New Code duplication | 2,1% |
| Issue nghiêm trọng mới | 0 |
| Quality gate | Passed |

Nếu PR nhận commit mới d912b6e, pipeline cần tạo kết quả cho revision mới. Reviewer phải kiểm tra trạng thái gắn với d912b6e, không dựa vào trạng thái Passed của a81f2c7.

Nếu pipeline cũ hoàn tất sau pipeline mới, hệ thống tích hợp cần giữ đúng quan hệ revision để không làm trạng thái PR lùi về kết quả cũ. Đây là lý do commit SHA và metadata PR phải được truyền nhất quán.

## 11. Checklist cấu hình định danh cho dự án

Khi thiết lập hoặc điều tra tích hợp continuous inspection, hãy kiểm tra:

- [ ] Project key ổn định và trỏ đến đúng repository hoặc thành phần mã.
- [ ] Tên hiển thị và project key được phân biệt rõ.
- [ ] Main branch trong hệ thống phân tích khớp với nhánh chính của repository.
- [ ] CI xác định đúng branch name cho từng lần chạy.
- [ ] Commit SHA được lấy từ revision thực tế đã checkout.
- [ ] Build, test, coverage và scanner dùng cùng revision.
- [ ] PR ID, source branch và target branch được truyền đúng.
- [ ] Scanner gửi kết quả vào đúng project và đúng branch/PR.
- [ ] Baseline New Code được cấu hình và duy trì nhất quán.
- [ ] Source path, test path và exclusions phản ánh đúng phạm vi mã.
- [ ] Coverage report thuộc cùng commit đang phân tích.
- [ ] Lịch sử SCM đủ cho chức năng branch/PR cần sử dụng.
- [ ] Các job không ghi đè kết quả của nhau ngoài ý muốn.
- [ ] Analysis ID, pipeline run ID và commit SHA có thể truy vết.
- [ ] Token và quyền tích hợp được quản lý an toàn.
- [ ] PR hiển thị trạng thái của revision mới nhất cần kiểm tra.

## Kết luận

Project, branch, commit và analysis là bốn lớp định danh liên kết để bảo đảm kết quả continuous inspection có đúng ngữ cảnh. Project xác định phạm vi quản lý chất lượng; branch xác định dòng phát triển; commit xác định chính xác phiên bản mã; analysis ghi nhận kết quả của công cụ trên revision và cấu hình cụ thể. Khi CI truyền đúng project key, branch/PR metadata và commit SHA, đồng thời gắn coverage và báo cáo với cùng revision, nhóm có thể theo dõi New Code, truy vết issue, đọc quality gate và đưa ra quyết định review/merge dựa trên dữ liệu đáng tin cậy.
