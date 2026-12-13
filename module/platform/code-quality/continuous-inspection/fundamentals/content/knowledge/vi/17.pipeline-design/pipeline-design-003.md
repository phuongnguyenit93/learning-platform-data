# Thứ tự checkout, chuẩn bị môi trường, build, test và thu báo cáo

Một pipeline CI đánh giá chất lượng mã cần chạy các bước theo thứ tự có chủ đích để mọi kết quả đều được tạo từ đúng phiên bản mã và có thể kiểm chứng. Luồng cơ bản thường bắt đầu bằng việc xác định sự kiện và commit cần kiểm tra, checkout mã, chuẩn bị toolchain và dependency, build, chạy test, thu báo cáo, phân tích chất lượng và đánh giá quality gate. Thứ tự cụ thể có thể thay đổi theo ngôn ngữ, hệ thống build và công cụ phân tích, nhưng các bước phụ thuộc nhau phải dùng cùng đầu vào và chuyển giao kết quả rõ ràng.

Trong module đánh giá chất lượng mã liên tục, pipeline kết nối rule, quality profile, quality gate với các chỉ số coverage, duplication và complexity. Nếu checkout nhầm commit, build dùng dependency khác dự kiến, test chạy trên mã khác với scanner hoặc báo cáo không được lưu, kết quả gate có thể không đáng tin cậy. Vì vậy, thiết kế pipeline cần quan tâm cả thứ tự thực thi lẫn nguồn gốc của từng artifact.

## 1. Mục tiêu và luồng tổng thể

Pipeline nên trả lời được những câu hỏi sau:

- Mã nào đang được kiểm tra? Repository, nhánh, pull request (PR), commit SHA và commit cơ sở là gì?
- Môi trường nào được dùng? Phiên bản runtime, compiler, build tool, scanner và dependency có được xác định không?
- Mã có build được không? Build có dùng đúng cấu hình và dependency của phiên bản đó không?
- Hành vi có được kiểm tra không? Bộ test nào đã chạy, kết quả ra sao và coverage được tạo từ đâu?
- Chất lượng mã thế nào? Rule nào được áp dụng, có finding mới nào và các chỉ số thay đổi ra sao?
- Điều kiện chấp nhận có đạt không? Quality gate đánh giá đúng commit, cấu hình và báo cáo không?

Một luồng phổ biến:

```mermaid
flowchart TD
    A[Sự kiện CI và xác định commit] --> B[Checkout đúng phiên bản mã]
    B --> C[Chuẩn bị toolchain và môi trường]
    C --> D[Khôi phục dependency và cache phù hợp]
    D --> E[Build và kiểm tra biên dịch]
    E --> F{Build thành công?}
    F -->|Không| G[Thu log và trạng thái build]
    F -->|Có| H[Chạy test]
    H --> I[Thu kết quả test và coverage]
    I --> J[Phân tích chất lượng mã]
    J --> K[Thu finding và các chỉ số]
    G --> L[Lưu artifact và metadata]
    K --> L
    L --> M[Đánh giá quality gate]
    M --> N[Công bố trạng thái cho PR hoặc commit]
```

Sơ đồ biểu diễn thứ tự khái quát. Trong pipeline thực tế, thu log và artifact cần chạy cả khi một bước thất bại; quality gate chỉ có thể đánh giá đầy đủ khi những đầu vào bắt buộc đã có. Nếu build thất bại, pipeline vẫn nên lưu log và trạng thái thất bại, nhưng không được trình bày phân tích chưa chạy như một kết quả đạt.

## 2. Bước đầu tiên: xác định sự kiện và phiên bản mã

CI có thể được kích hoạt bởi push, pull request, merge queue, lịch chạy hoặc thao tác thủ công. Mỗi loại sự kiện có thể cung cấp ref và commit khác nhau. Trước khi checkout, pipeline cần xác định rõ mục tiêu kiểm tra.

### Các thông tin cần chốt

- **Repository:** định danh kho mã và dự án.
- **Sự kiện:** push, PR, merge queue, schedule hoặc manual run.
- **Commit nguồn:** SHA đầy đủ của mã cần kiểm tra.
- **Commit cơ sở:** SHA của nhánh đích hoặc baseline khi cần tính diff và mã mới.
- **PR và nhánh:** số PR, nhánh nguồn, nhánh đích để đặt kết quả vào đúng ngữ cảnh.
- **Pipeline revision:** phiên bản workflow hoặc cấu hình CI đang thực thi.

Không nên chỉ dựa vào tên nhánh như `feature/payment` hoặc nhãn `latest`. Nhánh có thể tiến lên commit mới trong lúc pipeline đang chạy. Hãy checkout SHA đã được sự kiện CI xác định và dùng cùng SHA đó trong các job build, test, scan.

### Checkout đúng ngữ cảnh PR

Với PR, một số nền tảng checkout commit tổng hợp (merge commit) để mô phỏng kết quả hợp nhất với nhánh đích; nền tảng khác checkout commit nguồn. Cả hai cách đều có thể hợp lệ nếu được hiểu và cấu hình nhất quán. Điều quan trọng là lưu rõ:

- Commit nguồn của PR.
- Commit cơ sở tại thời điểm phân tích.
- Commit thực tế được build và scan.
- Cách công cụ xác định mã mới và phạm vi diff.

Nếu cần blame, lịch sử commit hoặc phân tích nhánh, checkout quá nông (shallow clone) có thể khiến scanner thiếu dữ liệu. Hãy cấu hình độ sâu lịch sử theo yêu cầu của công cụ; không phải dự án nào cũng cần tải toàn bộ lịch sử repository.

## 3. Checkout: lấy đúng mã và giữ nguồn gốc rõ ràng

Checkout là bước đưa nội dung repository vào workspace của runner. Pipeline nên bảo đảm workspace chứa đúng commit đã chốt, đúng submodule hoặc thành phần phụ thuộc trong repository và không vô tình dùng file còn sót từ một lần chạy trước.

Các điểm cần lưu ý:

- Xác minh checkout hoàn tất và ghi commit SHA thực tế.
- Nếu dùng submodule, checkout đúng revision được tham chiếu.
- Nếu dùng Git LFS hoặc cơ chế tải file ngoài Git, bảo đảm nội dung cần thiết được lấy đầy đủ.
- Trong monorepo, xác định rõ thư mục hoặc package thuộc phạm vi build và phân tích.
- Tránh dùng chung workspace giữa các job không được kiểm soát; nếu tái sử dụng workspace, cần bảo đảm không có file sinh hoặc file cũ làm thay đổi đầu vào.
- Không ghi token hoặc thông tin xác thực vào log checkout.

### Lịch sử Git và phân tích PR

Một số công cụ chất lượng cần lịch sử Git để xác định mã mới, blame hoặc liên kết finding với commit. Khi công cụ yêu cầu, checkout phải cung cấp đủ commit nguồn và commit cơ sở. Nếu chỉ lấy một snapshot không có metadata Git, kết quả phân tích vẫn có thể chạy nhưng tính năng phân tích PR hoặc quy kết thay đổi có thể thiếu chính xác.

Sau checkout, có thể lưu metadata vào manifest của pipeline, chẳng hạn repository, commit SHA, base SHA, PR number và pipeline run ID. Manifest này được chuyển cùng các báo cáo về sau để người review biết chúng thuộc phiên bản nào.

## 4. Chuẩn bị môi trường thực thi

Sau khi mã đã được checkout, pipeline chuẩn bị môi trường có thể build, test và phân tích. Một runner dùng toolchain khác máy phát triển có thể tạo ra lỗi hoặc kết quả không lặp lại được. Do đó, cần định nghĩa phiên bản công cụ và các biến môi trường ảnh hưởng đến quá trình.

### Toolchain

Tùy công nghệ, toolchain có thể gồm:

- Runtime và SDK như JDK, .NET SDK, Node.js hoặc Python.
- Compiler và build tool như Maven, Gradle, MSBuild, npm hoặc pnpm.
- Công cụ kiểm thử, formatter, linter và scanner.
- Container runtime hoặc image nền nếu build trong container.
- Công cụ native hoặc thư viện hệ thống mà dependency yêu cầu.

Hãy cố định phiên bản theo chính sách của dự án, ví dụ bằng file cấu hình phiên bản runtime, container image có tag bất biến hoặc phiên bản tool được khai báo trong pipeline. Tránh dùng phiên bản trôi nổi như `latest` cho các công cụ có thể ảnh hưởng đến kết quả.

### Biến môi trường và cấu hình

Phân biệt cấu hình không nhạy cảm với secret. Các biến như môi trường build, locale, timezone, cấu hình feature hoặc endpoint test có thể ảnh hưởng đến hành vi và cần được khai báo rõ. Token truy cập repository, registry hoặc dịch vụ phân tích phải lấy từ secret store của CI, giới hạn quyền và không được in ra log.

Không dùng dữ liệu production hoặc credential thật để chạy test thông thường. Nếu kiểm tra tích hợp cần thông tin xác thực, dùng tài khoản và dữ liệu thử nghiệm có phạm vi quyền tối thiểu.

### Tính lặp lại của môi trường

Để kết quả có thể tái hiện:

- Dùng lockfile hoặc cơ chế khóa phiên bản dependency phù hợp.
- Cố định phiên bản runtime, compiler, build tool và scanner.
- Khai báo locale, timezone và biến môi trường quan trọng.
- Hạn chế phụ thuộc vào dịch vụ bên ngoài không ổn định trong unit test.
- Ghi nhận image hoặc runner khi nó ảnh hưởng đáng kể đến kết quả.
- Tránh để các job tự tải cấu hình `latest` ở những bước có thể làm thay đổi phân tích.

Không phải mọi khác biệt môi trường đều cần được lưu chi tiết. Hãy ghi lại những yếu tố có khả năng làm thay đổi build, test, coverage hoặc finding để có thể điều tra khi hai lần chạy cho kết quả khác nhau.

## 5. Khôi phục dependency và sử dụng cache

Sau khi chuẩn bị toolchain, pipeline khôi phục dependency cần thiết cho build và test. Việc tải dependency nên dựa trên manifest và lockfile của dự án để các lần chạy có kết quả nhất quán.

### Thứ tự dependency

Một luồng thường gặp:

1. Đọc file khai báo dependency và lockfile từ commit đã checkout.
2. Khôi phục cache nếu cache key phù hợp.
3. Tải hoặc xác minh các package còn thiếu từ registry tin cậy.
4. Kiểm tra tính toàn vẹn và phiên bản theo cơ chế của hệ sinh thái.
5. Tiếp tục build bằng đúng tập dependency đã được khôi phục.

Cache giúp giảm thời gian pipeline nhưng không nên trở thành nguồn sự thật. Cache key cần phản ánh hệ điều hành hoặc môi trường, phiên bản toolchain và file lock/dependency quan trọng. Khi các đầu vào thay đổi, pipeline phải có khả năng tạo cache mới hoặc tải lại dependency.

### Phân biệt cache và artifact

| Thành phần | Mục đích | Ví dụ |
|---|---|---|
| Cache | Tăng tốc một lần chạy sau bằng cách tái sử dụng dữ liệu có thể tạo lại | Package đã tải, thư mục dependency, cache compiler |
| Artifact | Lưu kết quả của lần chạy để xem, tải, chuyển sang job khác hoặc truy vết | Test report, coverage report, scanner report, build package |

Không nên lưu báo cáo kết quả chỉ trong cache vì cache có thể bị thay thế hoặc hết hạn theo chính sách tối ưu hiệu năng. Artifact cần được gắn với CI run và commit tương ứng.

### Bảo vệ nguồn dependency

Chỉ sử dụng registry và nguồn package được dự án tin cậy. Hạn chế quyền ghi của token registry, tránh in thông tin xác thực và xem xét kiểm tra chữ ký hoặc checksum nếu hệ sinh thái hỗ trợ. Việc build thành công không tự chứng minh dependency an toàn; các kiểm tra thành phần hoặc bảo mật có thể là bước riêng trong pipeline.

## 6. Build: xác nhận mã có thể biên dịch và đóng gói

Build chuyển mã nguồn cùng dependency thành sản phẩm có thể chạy hoặc kiểm thử. Tùy dự án, bước này có thể bao gồm biên dịch, sinh mã, kiểm tra kiểu, đóng gói, xử lý resource và tạo container image.

Build nên:

- Chạy từ workspace chứa commit đã chốt.
- Dùng toolchain và dependency đã chuẩn bị.
- Dùng cấu hình build phù hợp với mục tiêu CI, ví dụ debug/test hoặc release validation.
- Thực thi các bước compile và kiểm tra cần thiết trước khi chạy test phụ thuộc vào output.
- Lưu log và trạng thái build.
- Tạo artifact build nếu job sau cần dùng chính output đó.

### Build một lần, dùng lại output khi phù hợp

Nếu test và scan cần output đã biên dịch, nên chuyển artifact build giữa các job hoặc dùng cùng một job để tránh build lại bằng môi trường khác. Build lại có thể tạo khác biệt nếu dependency, thời gian sinh mã hoặc môi trường không hoàn toàn cố định.

Một số analyzer yêu cầu build đầy đủ để hiểu symbol, dependency hoặc cấu trúc project. Với các công cụ đó, chạy scanner trước khi build có thể làm thiếu dữ liệu hoặc tạo cảnh báo không chính xác. Hãy theo tài liệu của analyzer và đặt bước scan sau bước build khi có phụ thuộc này.

### Khi build thất bại

Build failure thường là tín hiệu chặn các bước test phụ thuộc vào binary hoặc package. Pipeline vẫn nên thu log và metadata, sau đó đánh dấu run thất bại. Không được báo test hoặc quality gate đạt nếu các bước đó chưa thực sự chạy. Có thể chạy các kiểm tra độc lập với build nếu chúng có giá trị, nhưng trạng thái cuối cùng phải phản ánh build thất bại.

## 7. Test: kiểm tra hành vi trên đúng output

Sau khi build thành công, chạy các bộ test theo phạm vi và mức độ phù hợp. Nhiều dự án chia test thành nhiều tầng để cân bằng thời gian phản hồi và độ bao phủ.

| Loại test | Mục đích | Vị trí thường dùng trong pipeline |
|---|---|---|
| Unit test | Kiểm tra hàm, lớp hoặc thành phần nhỏ trong cô lập | Chạy sớm sau build hoặc theo module |
| Integration test | Kiểm tra tương tác giữa thành phần, database hoặc dịch vụ | Sau khi chuẩn bị service phụ thuộc hoặc môi trường test |
| Contract test | Xác minh hợp đồng giữa producer và consumer | Sau build, trước khi chấp nhận tích hợp |
| End-to-end test | Kiểm tra luồng nghiệp vụ xuyên hệ thống | Ở stage có môi trường phù hợp, thường tốn thời gian hơn |
| Regression test | Xác minh lỗi đã sửa không tái xuất hiện | Chạy cùng test suite tương ứng với thay đổi |

Không phải pipeline nào cũng chạy mọi loại test ở mỗi commit. Có thể chạy unit test nhanh trên mọi PR và chạy một số kiểm tra tích hợp hoặc end-to-end ở stage sâu hơn, miễn là chính sách chấp nhận và trạng thái cuối cùng thể hiện rõ phạm vi đã chạy.

### Thứ tự và song song hóa

Test có phụ thuộc cần chạy sau khi dependency hoặc service đã sẵn sàng. Các test độc lập có thể chạy song song để rút ngắn thời gian. Khi song song hóa:

- Chia test theo module hoặc nhóm ổn định.
- Tránh dùng chung dữ liệu hoặc tài nguyên có thể gây xung đột.
- Thu báo cáo từ mọi shard và hợp nhất theo định dạng được công cụ hỗ trợ.
- Đảm bảo một shard thất bại không bị bỏ qua khi tổng hợp trạng thái.
- Giữ thông tin shard và CI run để điều tra test flaky.

Test flaky (lúc đạt, lúc thất bại với cùng đầu vào) làm giảm độ tin cậy của pipeline. Hãy ghi nhận tỷ lệ tái hiện, log và nguyên nhân; không biến việc retry thành cách che giấu lỗi. Nếu có chính sách retry, trạng thái ban đầu và kết quả retry cần được giữ lại để reviewer hiểu điều đã xảy ra.

## 8. Thu báo cáo test và coverage

Kết quả test cần được xuất thành báo cáo máy có thể đọc và người phát triển có thể xem. Định dạng phụ thuộc hệ sinh thái, chẳng hạn JUnit XML cho test hoặc LCOV/Cobertura/OpenCover cho coverage. Tên định dạng chỉ là ví dụ; hãy dùng định dạng được runner, công cụ coverage và nền tảng CI hỗ trợ.

### Test report

Báo cáo test nên chứa:

- Tên suite, test case và module.
- Trạng thái pass, fail, skipped hoặc error.
- Thời gian thực thi.
- Thông báo lỗi và stack trace cần thiết.
- Mã định danh hoặc metadata giúp liên kết với CI run.

Pipeline cần công bố kết quả test ngay cả khi có test thất bại để người review biết chính xác trường hợp nào lỗi. Một job chỉ trả mã exit khác không mà không lưu báo cáo sẽ khiến điều tra khó hơn.

### Coverage report

Coverage report phải được tạo từ cùng commit được build và test. Nếu scanner nhập coverage report, cần xác định rõ đường dẫn và định dạng mà scanner mong đợi. Kiểm tra file có tồn tại, không rỗng và có metadata phù hợp trước khi chuyển sang bước phân tích.

Coverage có thể gồm line, statement, function hoặc branch coverage tùy công cụ. Không nên gộp các định nghĩa khác nhau thành một con số duy nhất khi so sánh. Cần biết phạm vi file, chính sách loại trừ và loại coverage đang được quality gate sử dụng.

### Thu báo cáo ngay cả khi test thất bại

Nếu test thất bại giữa chừng nhưng đã tạo báo cáo một phần, pipeline nên cố gắng lưu báo cáo và log bằng cơ chế chạy khi job hoàn tất hoặc thất bại (ví dụ điều kiện `always`/`finally` tùy nền tảng). Bước thu thập không được ghi đè trạng thái test thất bại thành thành công. Nếu không có report vì test dừng quá sớm, ghi rõ artifact bị thiếu và lý do.

## 9. Phân tích chất lượng mã và thu finding

Khi build và các đầu vào cần thiết đã sẵn sàng, pipeline chạy công cụ phân tích chất lượng. Vị trí của bước này phụ thuộc vào yêu cầu công cụ:

- Phân tích tĩnh dựa trên source có thể chạy song song với một số test nếu không có phụ thuộc.
- Analyzer cần compiler hoặc build metadata phải chạy sau build.
- Scanner nhập coverage phải chạy sau khi coverage report được tạo.
- Phân tích PR cần metadata Git và commit cơ sở đúng.

Một pipeline có thể chạy các bước độc lập song song, nhưng cần giữ quan hệ nguồn gốc: tất cả kết quả phải gắn với cùng commit và cấu hình tương ứng.

### Rule và quality profile

Scanner áp dụng rule theo quality profile được cấu hình cho ngôn ngữ hoặc dự án. Cần cố định phiên bản scanner/analyzer và ghi lại profile hoặc snapshot cấu hình để so sánh được giữa các lần chạy. Nếu rule thay đổi, báo cáo cần thể hiện mốc cấu hình mới bắt đầu áp dụng.

### Finding và chỉ số

Tùy công cụ, báo cáo có thể chứa:

- Finding mới, finding cũ còn tồn tại và finding đã khắc phục.
- Loại vấn đề và mức độ nghiêm trọng.
- File, vị trí và rule ID.
- Coverage, duplication và complexity theo phạm vi công cụ đo.
- Thông tin bảo trì, độ tin cậy hoặc bảo mật.

Không nên chỉ lưu tổng số finding. Giữ dữ liệu chi tiết cần thiết để reviewer truy ngược đến file, rule và commit. Các đường dẫn hoặc dòng mã có thể thay đổi ở commit sau, vì vậy cần gắn kết quả với SHA.

### Định dạng báo cáo

Một số hệ thống hỗ trợ SARIF cho kết quả phân tích tĩnh hoặc security finding; những hệ thống khác có định dạng riêng. Báo cáo cần được lưu ở định dạng có thể nhập vào nền tảng review hoặc công cụ phân tích, đồng thời giữ bản gốc nếu cần điều tra. Đừng giả định mọi scanner hỗ trợ cùng định dạng hoặc cùng trường metadata.

## 10. Đánh giá quality gate sau khi đã có đầu vào

Quality gate là tập hợp điều kiện để quyết định kết quả phân tích có đáp ứng chuẩn đã thống nhất hay không. Gate nên được đánh giá sau khi các job bắt buộc hoàn tất và báo cáo cần thiết đã được nhập.

Ví dụ về điều kiện có thể được sử dụng:

- Không có lỗi nghiêm trọng mới theo phân loại của dự án.
- Coverage trên mã mới đạt ngưỡng đã thống nhất.
- Duplication mới không vượt giới hạn.
- Complexity hoặc một số rule cụ thể không vượt ngưỡng.
- Không có finding bảo mật thuộc mức chặn theo chính sách.

Ngưỡng phải phù hợp với nền tảng, loại mã và rủi ro nghiệp vụ; không có một bộ số chung đúng cho mọi dự án. Nên ưu tiên kiểm soát mã mới để ngăn chất lượng tiếp tục suy giảm, đồng thời có kế hoạch xử lý nợ cũ theo mức độ ảnh hưởng.

### Phân biệt trạng thái pipeline và quality gate

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Pipeline failed | Một bước bắt buộc như checkout, build hoặc test thất bại | Điều tra bước lỗi; không coi gate là đạt |
| Analysis incomplete | Scanner hoặc bước nhập báo cáo chưa hoàn tất | Chạy lại hoặc sửa cấu hình; chưa đủ bằng chứng để quyết định |
| Quality gate failed | Phân tích hoàn tất nhưng một hay nhiều điều kiện không đạt | Xem điều kiện cụ thể và xử lý finding hoặc xin ngoại lệ theo chính sách |
| Quality gate passed | Các điều kiện gate đã cấu hình đều đạt trên dữ liệu đầu vào | Review thêm hành vi và rủi ro ngoài phạm vi gate trước khi hợp nhất |

Một pipeline có thể chạy thành công về mặt kỹ thuật nhưng quality gate thất bại. Ngược lại, scanner có thể trả gate passed nhưng job test thất bại. Trạng thái cuối của PR cần tổng hợp cả các điều kiện bắt buộc, không chỉ lấy một nhãn gate đơn lẻ.

## 11. Thu thập, lưu và công bố artifact

Artifact giúp reviewer xem kết quả và giúp nhóm điều tra lại một lần chạy. Cần xác định artifact nào phải được lưu, nơi lưu, thời hạn lưu và cách liên kết với commit.

### Các artifact thường cần

- Build log và package hoặc binary cần chuyển sang stage tiếp theo.
- Test report và log thất bại.
- Coverage report.
- Scanner report, danh sách finding và quality gate detail.
- Metadata về commit, base commit, PR, CI run và cấu hình công cụ.
- Log của các bước thu thập hoặc tổng hợp báo cáo.

Không phải mọi file tạm đều cần được lưu lâu dài. Hãy giữ các artifact cần cho review, truy vết và điều tra; dùng chính sách retention phù hợp với yêu cầu dự án. Cache có thể hết hạn hoặc bị thay thế nên không thay thế kho artifact.

### Manifest liên kết bằng chứng

Một manifest chung giúp các job khác nhau liên kết kết quả với cùng một lần đánh giá. Ví dụ minh họa:

```json
{
  "repository": "order-service",
  "event": "pull_request",
  "pull_request": 247,
  "source_commit": "a18c42f9d2e765b104567890abcdef0123456789",
  "base_commit": "c31b8d7e6f5a43210987654321abcdef012345678",
  "ci_run_id": "quality-9182",
  "environment": {
    "runtime": "JDK 21",
    "build_tool": "Gradle 8.x",
    "scanner": "5.x"
  },
  "results": {
    "build": "passed",
    "tests": "passed",
    "coverage_report": "artifacts/coverage.xml",
    "analysis_report": "artifacts/analysis.sarif",
    "quality_gate": "passed"
  }
}
```

Các giá trị chỉ là ví dụ, không phải cấu hình chạy được cho mọi nền tảng. Trong dự án thật, hãy dùng phiên bản tool và SHA thực tế, định dạng báo cáo được công cụ hỗ trợ và đường dẫn artifact có thể truy cập. Không ghi secret hoặc token vào manifest.

### Công bố trạng thái PR

Trạng thái được công bố cần chỉ ra commit mà nó đại diện. Khi PR có commit mới, trạng thái cũ phải được nhận diện là thuộc phiên bản trước. Nếu pipeline có nhiều job, nên tổng hợp kết quả bắt buộc sau khi tất cả job hoàn tất và liên kết đến báo cáo chi tiết.

## 12. Tổ chức pipeline nhanh nhưng vẫn đáng tin cậy

Tốc độ pipeline quan trọng vì phản hồi chậm làm giảm khả năng sửa vấn đề ngay trong PR. Có thể cải thiện thời gian mà vẫn giữ chất lượng bằng cách:

- Chạy kiểm tra nhanh, rẻ và có khả năng chặn sớm trước các bước tốn kém.
- Cache dependency và cache compiler theo key dựa trên đầu vào ổn định.
- Chia test thành shard độc lập và hợp nhất báo cáo có kiểm soát.
- Chỉ build hoặc phân tích module bị ảnh hưởng khi cơ chế xác định dependency đủ tin cậy.
- Chạy song song các bước độc lập, chẳng hạn một số test và phân tích source-only.
- Tái sử dụng build artifact giữa các job thay vì build lại không cần thiết.
- Giữ scanner, dependency và cấu hình được cố định để giảm việc tải và phân tích lại do thay đổi bất ngờ.

Không tối ưu bằng cách bỏ qua test hoặc bỏ bước thu báo cáo bắt buộc. Nếu dùng kiểm tra theo phạm vi thay đổi, cần có cách xử lý phụ thuộc xuyên module và định kỳ chạy full analysis để phát hiện vấn đề nằm ngoài phạm vi diff.

### Ma trận và nhiều môi trường

Một số dự án cần build trên nhiều phiên bản runtime, hệ điều hành hoặc cấu hình. Có thể dùng ma trận để chạy test song song, nhưng cần phân biệt job nào là điều kiện bắt buộc và job nào chỉ cung cấp thêm thông tin. Báo cáo tổng hợp phải chỉ rõ môi trường của từng kết quả; không gộp coverage hoặc test report từ các cấu hình không tương đương nếu công cụ không hỗ trợ.

## 13. Bảo mật và độ tin cậy của pipeline

Pipeline có quyền đọc mã, tải dependency và có thể truy cập dịch vụ nội bộ. Thiết kế sai có thể làm lộ secret hoặc cho phép mã từ PR không đáng tin cậy sử dụng quyền của pipeline.

Các nguyên tắc cơ bản:

- Cấp quyền tối thiểu cho token checkout, registry và dịch vụ phân tích.
- Không cấp secret nhạy cảm cho job chạy mã từ fork hoặc nguồn không tin cậy trừ khi có cơ chế bảo vệ phù hợp.
- Không in biến môi trường chứa token hoặc credential.
- Dùng runner hoặc container sạch cho job cần mức cô lập cao.
- Tách quyền build/test với quyền publish artifact hoặc deploy nếu rủi ro khác nhau.
- Kiểm soát nguồn dependency, action/plugin và phiên bản công cụ.
- Lưu log đủ để điều tra nhưng tránh đưa dữ liệu nhạy cảm vào artifact.
- Bảo vệ artifact và metadata khỏi bị ghi đè trái phép.

Nếu pipeline chỉ thực hiện build, test và phân tích chất lượng, không cần cấp quyền triển khai production. Các quyền publish hoặc deploy nên nằm ở stage riêng với điều kiện và phê duyệt phù hợp.

## 14. Ví dụ cấu hình pipeline ở mức khái niệm

Đoạn YAML sau mô tả quan hệ giữa các bước, không phải file cấu hình có thể chạy nguyên trạng trên một nền tảng CI cụ thể. Tên job, cú pháp điều kiện và action cần được thay bằng cú pháp của nền tảng dự án sử dụng.

```yaml
pipeline:
  trigger:
    - push
    - pull_request

  variables:
    runtime_version: "<pinned-version>"
    scanner_version: "<pinned-version>"

  stages:
    - checkout:
        actions:
          - resolve_event_commit
          - checkout_exact_commit
          - record_source_and_base_sha

    - prepare:
        depends_on: checkout
        actions:
          - setup_runtime
          - setup_build_tool
          - restore_dependency_cache
          - install_locked_dependencies

    - build:
        depends_on: prepare
        actions:
          - compile
          - package
          - publish_build_artifact

    - test:
        depends_on: build
        actions:
          - run_unit_tests
          - run_required_integration_tests
          - export_test_report
          - export_coverage_report

    - analysis:
        depends_on: [build, test]
        actions:
          - run_static_analysis
          - import_coverage_report
          - export_findings_and_metrics

    - quality_gate:
        depends_on: analysis
        actions:
          - evaluate_configured_gate
          - publish_pr_status

    - finalize:
        always_run: true
        actions:
          - collect_logs
          - upload_reports_and_manifest
```

Trong pipeline thực tế, nếu test thất bại thì job analysis hoặc quality gate có thể bị bỏ qua theo chính sách, nhưng stage finalize vẫn cần thu báo cáo một phần và trạng thái lỗi. Nếu analyzer không phụ thuộc vào test, có thể chạy song song; nếu analyzer nhập coverage, phần nhập coverage phải chờ test report được tạo. Các phụ thuộc cần thể hiện rõ trong đồ thị job.

## 15. Xử lý lỗi và chẩn đoán theo từng bước

Khi pipeline thất bại, hãy xác định bước đầu tiên không đạt thay vì chỉ xem trạng thái tổng thể.

| Bước | Dấu hiệu lỗi thường gặp | Hướng điều tra |
|---|---|---|
| Resolve/checkout | SHA không tồn tại, ref sai, thiếu quyền hoặc lịch sử Git | Kiểm tra event payload, quyền repository và commit cơ sở |
| Prepare environment | Runtime hoặc toolchain không đúng phiên bản, thiếu package hệ thống | Đối chiếu phiên bản khai báo, image runner và log setup |
| Dependency restore | Registry lỗi, lockfile không khớp, cache cũ | Kiểm tra registry, lockfile, cache key và checksum |
| Build | Compile error, generated source lỗi, dependency conflict | Đọc log compiler, so sánh môi trường và output build |
| Test | Assertion thất bại, timeout, service test không sẵn sàng | Xem test report, log service và khả năng tái hiện |
| Coverage collection | Không tìm thấy report, report rỗng hoặc sai định dạng | Kiểm tra lệnh tạo report, đường dẫn và cấu hình importer |
| Analysis | Scanner không khởi chạy, thiếu metadata hoặc lỗi kết nối | Kiểm tra phiên bản, token, Git history và log scanner |
| Quality gate | Điều kiện không đạt hoặc dữ liệu chưa được nhập | Xem chi tiết gate, finding và trạng thái analysis |
| Artifact upload | Đường dẫn sai, quyền lưu trữ hoặc retention không phù hợp | Kiểm tra danh sách file, quyền và log upload |

Không nên sửa cấu hình quality gate để làm pipeline xanh khi nguyên nhân thực tế là scanner chưa chạy hoặc coverage report bị thiếu. Trước tiên phải xác định trạng thái chính xác của từng bước và khôi phục bằng chứng hợp lệ.

## 16. Checklist thiết kế pipeline

- [ ] Sự kiện CI, commit nguồn, commit cơ sở và phạm vi PR được xác định rõ.
- [ ] Checkout đúng SHA và lấy đủ Git history nếu analyzer yêu cầu.
- [ ] Toolchain, runtime, build tool và scanner được cố định phiên bản.
- [ ] Biến môi trường quan trọng được khai báo; secret được quản lý an toàn.
- [ ] Dependency được khôi phục từ lockfile hoặc cơ chế khóa phiên bản.
- [ ] Cache key phản ánh toolchain và dependency; cache không thay thế artifact.
- [ ] Build chạy trên đúng workspace và output được tái sử dụng khi phù hợp.
- [ ] Test chạy sau khi build và service phụ thuộc sẵn sàng.
- [ ] Test report và coverage report được xuất, kiểm tra và liên kết với commit.
- [ ] Scanner chạy theo đúng yêu cầu build/coverage/Git của công cụ.
- [ ] Finding, coverage, duplication và complexity được thu với metadata cần thiết.
- [ ] Quality gate chỉ đánh giá khi các đầu vào bắt buộc đã hoàn tất.
- [ ] Pipeline phân biệt build/test failure, analysis incomplete và gate failed.
- [ ] Log và artifact được lưu cả khi job thất bại trong phạm vi có thể.
- [ ] Trạng thái PR chỉ rõ commit được đánh giá và liên kết đến báo cáo.
- [ ] Quyền CI theo nguyên tắc tối thiểu và job từ nguồn không tin cậy không nhận secret nhạy cảm.

Một pipeline chất lượng mã đáng tin cậy bắt đầu từ checkout đúng commit, chuẩn bị môi trường có thể tái hiện, build và test trên cùng đầu vào, rồi thu báo cáo trước khi đánh giá quality gate. Khi từng bước có phụ thuộc rõ ràng, artifact được liên kết với CI run và trạng thái thất bại được thể hiện trung thực, nhóm nhận được phản hồi sớm, có thể điều tra kết quả và cải thiện chất lượng mã qua từng commit và pull request.
