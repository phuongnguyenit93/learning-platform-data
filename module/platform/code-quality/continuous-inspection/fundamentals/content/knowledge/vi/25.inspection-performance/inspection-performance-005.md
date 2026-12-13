# Phân tích tăng dần và điều kiện cần quét đầy đủ

Continuous Inspection cần cung cấp phản hồi đủ nhanh để lập trình viên xử lý vấn đề ngay trong commit và pull request, đồng thời phải giữ được độ tin cậy khi đánh giá toàn bộ hệ thống. Quét toàn bộ repository sau mỗi thay đổi có thể tốn thời gian và tài nguyên; chỉ phân tích các dòng vừa sửa lại có nguy cơ bỏ sót vấn đề phụ thuộc vào file, module hoặc luồng dữ liệu ở nơi khác.

**Phân tích tăng dần (incremental analysis)** giúp giảm thời gian bằng cách tập trung vào phần mã thay đổi và những thành phần bị ảnh hưởng. **Quét đầy đủ (full analysis)** kiểm tra toàn bộ phạm vi được cấu hình để phát hiện vấn đề cần ngữ cảnh rộng hơn và xác nhận trạng thái tổng thể.

Hai cách này bổ trợ nhau. Pipeline cần biết khi nào có thể tin cậy kết quả tăng dần, dữ liệu nào được tái sử dụng, thay đổi nào làm mất hiệu lực cache hoặc baseline và điều kiện nào bắt buộc phải quét đầy đủ. Nếu chỉ tối ưu tốc độ mà không xác minh phạm vi phụ thuộc, báo cáo có thể nhanh nhưng thiếu finding.

## 1. Phân tích tăng dần và quét đầy đủ là gì?

### Phân tích tăng dần

Incremental analysis chỉ xử lý một phần phạm vi thay vì tính toán lại mọi thứ. Phần cần xử lý có thể gồm:

- File mới được thêm.
- File đã thay đổi.
- File bị xóa hoặc đổi tên.
- Các module phụ thuộc vào thành phần thay đổi.
- Các finding hoặc metric bị ảnh hưởng bởi thay đổi.
- Các kết quả trung gian có cache không còn hợp lệ.

Công cụ có thể dùng SCM diff, dependency graph, module graph, build metadata hoặc dữ liệu của lần phân tích trước để xác định phần cần xử lý. Phạm vi thực tế tùy sản phẩm và loại rule.

### Quét đầy đủ

Full analysis chạy phân tích trên toàn bộ phạm vi mã được cấu hình, thường bao gồm các file và thành phần đủ điều kiện trong project hoặc branch. Nó có thể:

- Tạo lại kết quả tổng thể.
- Phát hiện vấn đề cần ngữ cảnh nhiều file hoặc toàn dự án.
- Làm mới baseline và dữ liệu metrics theo cơ chế của công cụ.
- Xác minh các kết quả được tái sử dụng qua nhiều lần chạy.
- Phát hiện ảnh hưởng của thay đổi cấu hình hoặc phiên bản analyzer.

Full scan không nhất thiết chạy lại mọi tác vụ build và test; nó có thể chỉ quét đầy đủ phần inspection. Cần phân biệt full source analysis với full pipeline, vì build, test, coverage collection và scanner có thể có lịch chạy riêng.

### So sánh hai cách

| Tiêu chí | Incremental analysis | Full analysis |
|---|---|---|
| Phạm vi | Phần thay đổi và phạm vi phụ thuộc được xác định | Toàn bộ phạm vi được cấu hình |
| Thời gian | Thường nhanh hơn khi thay đổi nhỏ | Thường tốn thời gian và tài nguyên hơn |
| Ngữ cảnh | Phụ thuộc vào dữ liệu nền và khả năng phân tích tác động | Có ngữ cảnh rộng hơn trong một lần phân tích |
| Tái sử dụng kết quả | Thường dùng cache hoặc kết quả trước đó | Có thể tính lại và xác minh kết quả toàn cục |
| Phù hợp | Phản hồi nhanh cho commit/PR | Branch validation, release, nightly scan và thay đổi nền tảng |
| Rủi ro chính | Bỏ sót tác động ngoài phần được chọn hoặc dùng cache lỗi thời | Chi phí cao, thời gian phản hồi dài |
| Yêu cầu kiểm soát | Phải chứng minh phạm vi tác động và tính hợp lệ của cache | Phải bảo đảm toàn bộ scope và đầu vào được đưa vào phân tích |

Không phải mọi scanner đều có chế độ incremental giống nhau. Có công cụ chỉ lọc finding theo changed lines; công cụ khác phân tích lại file thay đổi và dependency; một số nền tảng chỉ dùng New Code để hiển thị hoặc gate nhưng vẫn thực hiện phân tích rộng ở phía server. Cần hiểu đúng cơ chế của sản phẩm trước khi diễn giải kết quả.

## 2. Vì sao incremental analysis giúp pipeline nhanh hơn?

Một repository lớn có thể có hàng nghìn file, nhiều module và nhiều rule. Một pull request nhỏ chỉ sửa một vài file. Nếu mỗi lần push đều thực hiện toàn bộ công việc phân tích từ đầu, thời gian CI có thể tăng và feedback đến muộn.

Incremental analysis có thể giảm chi phí bằng cách:

- Chỉ phân tích file thay đổi khi rule cho phép.
- Chỉ xây dựng lại module bị ảnh hưởng.
- Tái sử dụng parse result hoặc symbol index còn hợp lệ.
- Tái sử dụng dependency metadata và build cache.
- Tập trung review findings trên New Code.
- Chỉ chạy một số rule nặng khi có thay đổi liên quan.
- Tránh gửi lại toàn bộ finding cũ trong từng PR.

Ví dụ, một thay đổi chỉ sửa nội dung tài liệu không cần chạy lại toàn bộ static analysis của mã nguồn. Một thay đổi trong module tính giá có thể cần phân tích module đó cùng các thành phần phụ thuộc, nhưng không nhất thiết phải quét lại các service độc lập.

Tuy nhiên, quyết định bỏ qua một phần phân tích phải dựa trên khả năng ảnh hưởng. Không nên mặc định “file không thay đổi thì không thể có finding mới”, vì file đó có thể phụ thuộc vào API, cấu hình hoặc thư viện vừa thay đổi ở nơi khác.

## 3. Phân biệt changed files và impacted files

Đây là điểm quan trọng khi thiết kế incremental analysis.

- **Changed files:** file có nội dung, đường dẫn hoặc trạng thái thay đổi trong diff.
- **Impacted files/components:** file hoặc thành phần có thể bị ảnh hưởng bởi thay đổi, dù bản thân chúng không thay đổi.

Ví dụ:

~~~text
OrderController.java  (changed)
        |
        v
PricingService.java   (not changed, but called by controller)
        |
        v
TaxPolicy.java        (not changed, affects calculation)
~~~

Nếu thay đổi ở OrderController làm thay đổi cách gọi PricingService, việc chỉ quét OrderController có thể không đủ để phát hiện lỗi trong hợp đồng giữa các thành phần. Tùy loại rule, cần xem cả call graph, type information, API contract hoặc dependency graph.

Một hệ thống incremental đáng tin cậy cần xác định được phạm vi tác động phù hợp với từng loại phân tích. Với rule cục bộ, phạm vi có thể chỉ là file hoặc symbol. Với rule liên file, cần bao gồm các dependency liên quan. Với rule toàn dự án, có thể phải tính lại chỉ số hoặc quét rộng hơn.

### Ví dụ theo loại thay đổi

| Thay đổi | Phạm vi có thể cần xử lý |
|---|---|
| Sửa comment hoặc tài liệu | Có thể không cần source analysis nếu file không thuộc scope mã |
| Sửa một hàm thuần, không đổi API | File/symbol và test liên quan |
| Đổi chữ ký public method | File khai báo, caller và module phụ thuộc |
| Đổi interface hoặc schema dùng chung | Các implementation, caller và consumer liên quan |
| Đổi cấu hình compiler hoặc source level | Có thể cần rebuild và phân tích rộng |
| Nâng dependency dùng chung | Các module sử dụng dependency và kiểm tra SCA tương ứng |
| Đổi scanner rule profile | Phạm vi chịu ảnh hưởng của rule mới; thường cần phân tích lại rộng |
| Đổi baseline hoặc New Code Definition | Phải tính lại phạm vi mã mới theo định nghĩa mới |

Các phạm vi trên là hướng dẫn thiết kế. Công cụ có thể xác định dependency tự động hoặc yêu cầu pipeline cung cấp metadata.

## 4. Cách incremental analysis xác định phần cần phân tích

Một quy trình thường gồm:

1. Xác định commit đang phân tích và commit tham chiếu.
2. Tính tập file thay đổi bằng SCM diff.
3. Phân loại file thêm, sửa, xóa, đổi tên và di chuyển.
4. Ánh xạ file vào module hoặc component.
5. Tìm dependency và thành phần có thể bị ảnh hưởng.
6. Xác định rule và metric áp dụng cho phạm vi đó.
7. Kiểm tra cache hoặc kết quả trước có còn hợp lệ không.
8. Chạy phân tích trên phạm vi được chọn.
9. Hợp nhất kết quả mới với trạng thái nền theo quy tắc của công cụ.
10. Đánh dấu kết quả incomplete hoặc yêu cầu full scan nếu không thể chứng minh phạm vi đầy đủ.

### Pseudocode minh họa

~~~text
source_commit = current_commit()
base_commit = analysis_reference()
config_digest = digest(scanner, rules, exclusions, build_settings)

changed = scm_diff(base_commit, source_commit)
affected = dependency_closure(changed)

if cache_is_valid(
    base_commit,
    source_commit,
    config_digest,
    dependency_metadata
):
    results = analyze(affected)
    publish_incremental_result(results)
else:
    results = full_analysis()
    publish_full_result(results)
~~~

Đây là luồng khái niệm, không phải API chuẩn của mọi scanner. Một công cụ có thể sử dụng graph hoặc cache riêng; điều quan trọng là cache phải gắn với đúng commit, cấu hình và dependency metadata.

## 5. Quản lý cache và điều kiện hợp lệ

Cache giúp tránh tính lại dữ liệu đã có, nhưng chỉ an toàn khi biết dữ liệu được tạo từ đầu vào nào. Cache lỗi thời có thể làm scanner dùng parse result, dependency graph hoặc rule result không còn phù hợp với mã hiện tại.

Một cache key nên phản ánh những đầu vào có thể làm kết quả thay đổi, chẳng hạn:

- Commit hoặc content digest của file.
- Phiên bản scanner và plugin.
- Quality Profile và rule parameters.
- Phiên bản compiler, runtime và build tool.
- Dependency lockfile hoặc resolved dependency graph.
- Build flags và source level.
- Exclusions/inclusions và file scope.
- Baseline hoặc reference metadata nếu cache phụ thuộc phạm vi.
- Phiên bản parser, framework model hoặc analyzer database.

Không phải cache nào cũng cần toàn bộ trường trên. Hãy xác định dependency thực sự của từng loại cache và đưa đủ đầu vào vào key hoặc invalidation logic.

### Khi nào phải invalidate cache?

- File hoặc dependency mà kết quả phụ thuộc đã thay đổi.
- Scanner/plugin được nâng cấp.
- Rule được bật, tắt hoặc thay tham số.
- Build configuration hoặc compiler version thay đổi.
- Exclusion/inclusion thay đổi.
- Dependency graph không còn đồng nhất với lockfile hiện tại.
- Cache bị hỏng hoặc metadata không thể xác minh.
- Branch được rebase hoặc thay đổi base theo cách ảnh hưởng tới analysis state.

Nếu không thể xác định cache còn hợp lệ, cần bỏ cache liên quan và phân tích lại. Không nên coi cache hit là bằng chứng kết quả đúng; nó chỉ cho biết dữ liệu được tái sử dụng theo một key.

## 6. Những loại phân tích cần ngữ cảnh rộng

Một số rule dễ phân tích tăng dần hơn những rule khác.

| Loại phân tích | Ví dụ | Ngữ cảnh thường cần |
|---|---|---|
| Rule cú pháp cục bộ | Biến không dùng, format, pattern đơn giản | File hoặc symbol |
| Rule theo control flow | Nhánh điều kiện, null state, unreachable code | Hàm và control-flow graph |
| Rule liên file | API misuse, caller/callee contract | Call graph, type và dependency |
| Dataflow / taint analysis | Dữ liệu từ source tới SQL/command/file sink | Luồng dữ liệu qua nhiều hàm hoặc module |
| Dependency/SCA | Vulnerability trong thư viện | Manifest, lockfile, resolved dependency graph và advisory database |
| Duplication | Block trùng giữa nhiều file | Nhiều file trong scope |
| Complexity | Complexity của function/module | Đơn vị mã và cách tổng hợp metric |
| Architecture rule | Dependency cycle, layering violation | Module graph hoặc toàn repository |
| License/compliance | License của dependency | Dependency graph và policy toàn dự án |

Một công cụ có thể hỗ trợ incremental cho một số loại rule nhưng cần full analysis cho loại khác. Không nên bật incremental mode như một cờ chung mà không biết mỗi nhóm rule có đảm bảo gì.

### Dataflow và taint analysis

Ví dụ, một file nhận dữ liệu từ request và file khác thực thi SQL. Nếu chỉ quét file chứa sink mà không cập nhật source model hoặc call graph, scanner có thể không nhìn thấy đường đi đầy đủ. Khi source, sanitizer, helper hoặc sink thay đổi, phạm vi phân tích cần bao gồm các node liên quan.

Nếu công cụ không thể tính dependency closure một cách đáng tin cậy, cần dùng full scan theo lịch hoặc ở những thay đổi có rủi ro cao.

## 7. Thay đổi xóa, đổi tên và di chuyển file

Incremental pipeline thường tập trung vào file được sửa hoặc thêm, nhưng file bị xóa và đổi tên cũng ảnh hưởng kết quả.

Cần xử lý:

- **File added:** đưa file vào scope phân tích.
- **File modified:** phân tích lại nội dung và thành phần phụ thuộc.
- **File deleted:** loại kết quả cũ gắn với file khỏi trạng thái hiện hành sau khi xác minh.
- **File renamed/moved:** xác định công cụ có nhận diện cùng file hay xem là xóa cộng thêm mới.
- **Directory moved:** cập nhật mapping module, exclusion và ownership.
- **Generated file changes:** xác minh file thuộc scope hay được tạo lại từ nguồn khác.

Nếu file bị xóa nhưng finding cũ vẫn được giữ như finding hiện hành, báo cáo có thể chứa issue không còn tồn tại. Ngược lại, nếu file được đổi tên mà công cụ không giữ identity, finding cũ có thể bị coi là finding mới hoặc mất lịch sử. Cần kiểm tra cơ chế issue tracking và SCM rename detection của công cụ.

## 8. Branch, merge-base và baseline ảnh hưởng incremental analysis

Incremental analysis thường cần một mốc để tính diff. Trong PR, mốc có thể dựa trên merge-base hoặc target commit; trong branch analysis, mốc có thể là previous version, specific analysis, number of days hoặc reference branch.

Nếu mốc tham chiếu thay đổi, tập changed files hoặc New Code có thể thay đổi dù source commit không đổi.

Các tình huống cần xem xét:

- Source branch được rebase.
- Target branch tiến lên.
- Merge-base thay đổi.
- PR chuyển target branch.
- Reference branch bị đổi tên hoặc xóa.
- New Code Definition được cập nhật.
- Baseline analysis không còn tồn tại hoặc không khớp project.

Trong các trường hợp này, kết quả incremental cũ có thể không còn đại diện cho đúng phạm vi. Cần tính lại diff và đánh giá liệu cache/dependency metadata có thể tái sử dụng hay không.

### Ví dụ

~~~text
T1:
main:    A---B---C
feature:     B---D---E

T2:
main:    A---B---C---F---G
feature:     B---D---E
~~~

Source HEAD vẫn là E, nhưng target đã chuyển từ C sang G. Merge result, diff context hoặc phạm vi analysis có thể cần cập nhật. Pipeline không nên dùng kết quả incremental cũ mà không xác minh target SHA và merge-base theo chính sách PR.

## 9. Khi nào bắt buộc quét đầy đủ?

Full scan nên được thực hiện khi có thay đổi hoặc sự kiện làm mất khả năng tin cậy của kết quả incremental.

Các trigger thường gặp:

| Điều kiện | Vì sao cần full scan hoặc re-index rộng |
|---|---|
| Lần phân tích đầu tiên | Chưa có baseline hoặc cache đáng tin cậy |
| Scanner/parser được nâng cấp | Cách phân tích hoặc mô hình dữ liệu có thể thay đổi |
| Quality Profile hoặc rule parameters thay đổi rộng | Nhiều file cũ có thể phát sinh hoặc mất finding |
| Build configuration/compiler/source level thay đổi | Cách hiểu mã và dependency có thể đổi |
| Dependency lockfile hoặc graph thay đổi lớn | Ảnh hưởng nhiều module và SCA |
| Exclusions/inclusions thay đổi | Phạm vi dữ liệu được phân tích đã khác |
| Baseline/New Code Definition thay đổi | Tập mã mới cần tính lại |
| Thay đổi module graph hoặc interface dùng chung | Tác động có thể vượt ra ngoài changed files |
| Cache không hợp lệ hoặc bị hỏng | Không thể bảo đảm dữ liệu tái sử dụng |
| Incremental result không đầy đủ hoặc lỗi | Không có bằng chứng cho toàn bộ phạm vi cần đánh giá |
| Trước release hoặc audit quan trọng | Cần xác nhận trạng thái toàn phạm vi theo policy |
| Theo lịch định kỳ | Đối chiếu kết quả tăng dần và phát hiện drift |

“Full scan” ở đây có thể là full source analysis, full dependency analysis hoặc full metrics recomputation tùy trigger. Một thay đổi scanner không nhất thiết bắt buộc chạy lại mọi test, nhưng có thể cần re-index toàn bộ source. Pipeline nên xác định rõ loại full work cần thực hiện thay vì dùng một bước “run everything” không phân biệt.

## 10. Kết hợp incremental và full scan theo tầng

Một mô hình thực tế là dùng incremental analysis cho feedback nhanh và full scan cho các mốc xác minh rộng.

| Thời điểm | Phân tích gợi ý | Mục đích |
|---|---|---|
| Local/IDE | Incremental theo file hoặc symbol | Phản hồi ngay khi lập trình |
| Mỗi commit | Incremental theo changed/impacted scope | Phát hiện sớm vấn đề trong thay đổi |
| Pull request | Incremental PR analysis và build/test phù hợp | Đưa finding và gate vào review |
| Merge queue | Phân tích/tích hợp trên merge result mới | Kiểm tra tương thích với target |
| Main branch sau merge | Branch analysis theo policy | Cập nhật trạng thái nhánh |
| Nightly/weekly | Full analysis hoặc full revalidation | Phát hiện vấn đề ngoài phạm vi incremental |
| Trước release | Full scan theo cấu hình phát hành | Xác minh toàn phạm vi |
| Sau thay đổi analyzer/policy | Full re-analysis theo phạm vi bị ảnh hưởng | Thiết lập baseline kết quả mới |

Không phải tổ chức nào cũng cần full scan mỗi đêm. Tần suất phụ thuộc quy mô, mức rủi ro, thời gian phân tích, khả năng incremental của công cụ và yêu cầu audit.

### Sơ đồ pipeline lai

~~~mermaid
flowchart TD
    A["Commit / PR event"] --> B["Resolve source, target, baseline"]
    B --> C["Check analyzer and cache validity"]
    C --> D{"Can incremental scope be trusted?"}
    D -->|Yes| E["Analyze changed and impacted components"]
    D -->|No| F["Run full analysis"]
    E --> G["Validate result completeness"]
    F --> G
    G --> H{"Complete and current?"}
    H -->|No| I["Mark incomplete/stale; schedule full run"]
    H -->|Yes| J["Publish findings and Quality Gate"]
    I --> K["Full re-analysis"]
    K --> G
~~~

Nếu công cụ không cung cấp cơ chế đánh giá completeness, pipeline cần dùng điều kiện và giới hạn do nhà cung cấp mô tả, rồi kiểm chứng trong POC. Không nên tự gắn nhãn “complete” chỉ vì scanner process exit code 0.

## 11. Incremental analysis và các metric chất lượng

Không phải metric nào cũng có thể tính chỉ từ file thay đổi.

### Coverage

Coverage thường được tạo từ test runner hoặc coverage collector, sau đó được nhập vào nền tảng inspection. Incremental analysis có thể tập trung vào mã mới hoặc test liên quan, nhưng báo cáo cần phân biệt:

- Coverage của mã mới.
- Coverage tổng thể.
- Report thuộc commit nào.
- File nào bị thiếu trong report.
- Test suite nào đã chạy.
- Mẫu số được tính theo phạm vi nào.

Nếu chỉ chạy một phần test, coverage report có thể không đại diện cho toàn bộ suite. Không nên so sánh coverage incremental với coverage full như thể chúng có cùng phạm vi nếu không có quy tắc tổng hợp rõ.

### Duplication

Một đoạn mã mới có thể trùng với block trong file cũ không thay đổi. Vì vậy, duplication analysis cần so sánh changed code với phần còn lại trong phạm vi phù hợp, không chỉ so sánh các file mới với nhau.

Nếu file bị xóa, đổi tên hoặc exclusion thay đổi, duplication index có thể cần cập nhật rộng hơn. Một full scan định kỳ giúp xác minh chỉ số toàn dự án.

### Complexity

Complexity của function mới hoặc function thay đổi có thể được tính cục bộ nếu parser có đủ ngữ cảnh. Nhưng metric tổng thể của project cần được tổng hợp trên toàn bộ function trong scope. Thay đổi định nghĩa metric hoặc parser có thể yêu cầu tính lại toàn bộ.

### Findings

Finding mới có thể được hiển thị theo changed lines hoặc New Code, nhưng finding cũ vẫn cần được giữ và quản lý theo issue lifecycle. Khi incremental result không chứa file cũ, hệ thống không được hiểu việc thiếu finding trong lần chạy đó là bằng chứng finding cũ đã được sửa.

## 12. Phân biệt “không có finding mới” với “đã phân tích đầy đủ”

Đây là một trong những lỗi nguy hiểm nhất khi dùng incremental analysis.

- **No new findings:** phạm vi đã phân tích không tạo ra finding mới theo rule và cấu hình đã dùng.
- **Analysis complete:** tất cả phạm vi và bước bắt buộc đã được xử lý thành công.
- **No findings in scope:** không có finding trong một phạm vi cụ thể.
- **No data:** không có dữ liệu hoặc report để kết luận.
- **Not analyzed:** thành phần chưa được phân tích.
- **Stale result:** kết quả thuộc commit hoặc cấu hình cũ.

Một PR chỉ có kết quả incremental trên changed files không chứng minh toàn repository sạch. Một scanner không nhận được coverage report không thể kết luận coverage bằng 0 hoặc đạt ngưỡng. Một file không nằm trong incremental scope không có nghĩa file đó đã được kiểm tra trong lần chạy này.

Báo cáo và Quality Gate cần phản ánh rõ trạng thái completeness. Nếu không đủ dữ liệu bắt buộc, trạng thái nên là Pending, Incomplete hoặc Error theo workflow, không được chuyển thành Passed.

## 13. Xác minh incremental và full scan có kết quả nhất quán

Trước khi tin cậy incremental mode, cần so sánh nó với full analysis trên cùng snapshot và cấu hình.

Một quy trình kiểm chứng:

1. Chọn commit đại diện có các thay đổi cục bộ, liên file và dependency.
2. Chạy full analysis và lưu findings/metrics.
3. Chạy incremental analysis trên cùng commit với baseline đã cố định.
4. Chuẩn hóa kết quả theo finding identity, rule, component và location.
5. So sánh findings trong phạm vi mà incremental được cam kết bao phủ.
6. Xác minh finding cũ không bị xóa chỉ vì file không được xử lý.
7. Kiểm tra file rename/delete, dependency change và configuration change.
8. Lặp lại với các tình huống cache hit, cache miss và cache invalidation.
9. Ghi nhận chênh lệch và giới hạn được công cụ công bố.
10. Chỉ bật incremental blocking khi độ bao phủ và hành vi đã được xác minh.

Không phải lúc nào kết quả incremental và full cũng phải giống hệt toàn bộ metadata. Thời gian, run ID và trạng thái có thể khác; điều cần đối chiếu là tập findings và metrics trong cùng định nghĩa, scope và điều kiện.

### Các trường hợp kiểm thử quan trọng

| Tình huống | Kết quả mong đợi |
|---|---|
| Sửa một file độc lập | Chỉ phạm vi liên quan được phân tích lại |
| Đổi public interface | Các caller/consumer bị ảnh hưởng được xử lý |
| Đổi helper sanitizer | Các source-to-sink path liên quan được đánh giá lại |
| Thay dependency lockfile | Dependency analysis cập nhật theo graph mới |
| Xóa file có finding | Finding cũ không còn bị báo như issue hiện hành sau khi xác minh |
| Đổi tên file | Issue identity và history được xử lý đúng |
| Thay rule profile | Cache/rule result liên quan bị invalidated |
| Thay exclusion | Scope và metrics được tính lại phù hợp |
| Rebase PR | Diff, merge-base và phạm vi analysis được cập nhật |
| Cache bị hỏng | Pipeline không publish kết quả thiếu hoặc sai |
| Incremental scan lỗi giữa chừng | Analysis không được coi là complete |
| Full scan khác incremental | Có cảnh báo, điều tra và quy tắc chọn kết quả có thẩm quyền |

## 14. Quản lý trạng thái và publish kết quả an toàn

Incremental và full scan có thể chạy song song hoặc hoàn tất theo thứ tự khác nhau. Pipeline cần gắn kết quả với:

- Repository/project.
- Branch hoặc PR.
- Source commit SHA.
- Target/base SHA và merge-base nếu có.
- Scanner và plugin version.
- Quality Profile và Quality Gate version.
- Baseline và New Code Definition.
- Analysis mode: incremental hoặc full.
- Run ID và attempt.
- Cache key hoặc dependency metadata version.
- Trạng thái completeness.

Một kết quả incremental cũ không được ghi đè trạng thái hiện hành sau khi commit mới hoặc full scan mới đã hoàn tất. Trước khi publish, xác minh commit và target refs vẫn khớp; dùng thao tác update có điều kiện hoặc cơ chế commit-bound nếu hệ thống hỗ trợ.

Nếu full scan phát hiện finding mà incremental trước đó không có, cần điều tra xem:

- Finding nằm ngoài phạm vi incremental?
- Dependency closure có thiếu không?
- Cache có stale không?
- Rule có yêu cầu context toàn cục không?
- Baseline hoặc scope có thay đổi không?
- Scanner có lỗi hoặc thiếu dữ liệu trong lần chạy incremental không?

Không nên tự động xóa finding chỉ vì một lần incremental không trả lại nó.

## 15. Đo hiệu năng và chất lượng của incremental mode

Mục tiêu không chỉ là làm scan nhanh hơn. Cần đo cả thời gian tiết kiệm được và mức độ giữ nguyên chất lượng phát hiện.

| Chỉ số | Ý nghĩa |
|---|---|
| Incremental analysis duration | Thời gian phân tích phần thay đổi |
| Full analysis duration | Thời gian quét toàn bộ scope |
| PR feedback latency | Thời gian từ push tới kết quả usable |
| Cache hit rate | Tỷ lệ cache được tái sử dụng |
| Cache invalidation rate | Tần suất cache bị vô hiệu hóa |
| Impacted scope size | Số file/module được kéo vào do dependency |
| Full-scan fallback rate | Tỷ lệ lần chạy phải fallback sang full |
| Analysis completeness rate | Tỷ lệ lần chạy có đủ phạm vi và dữ liệu bắt buộc |
| Finding parity | Mức độ nhất quán findings incremental so với full trong phạm vi kiểm chứng |
| Missed finding count | Finding tham chiếu mà incremental không phát hiện |
| Resource consumption | CPU, memory, I/O và storage |
| Stale result rate | Tỷ lệ kết quả không còn khớp commit/policy hiện hành |

### Đo speedup

Có thể tính speedup đơn giản:

`Speedup = Full analysis duration / Incremental analysis duration`

Ví dụ full analysis mất 12 phút, incremental mất 3 phút thì speedup là 4 lần. Nhưng con số này chỉ có ý nghĩa khi incremental đã phân tích đúng phạm vi cần thiết và đạt yêu cầu về completeness/parity.

Không nên tối ưu speedup bằng cách giảm scope đến mức bỏ sót finding. Một incremental scan nhanh nhưng missed finding nghiêm trọng không phải là cải thiện hiệu năng có thể chấp nhận.

## 16. Ví dụ pipeline lai cho pull request

Một workflow khái niệm:

~~~text
on pull_request:
    source_sha = get_source_sha()
    target_sha = get_target_sha()
    merge_base = calculate_merge_base(target_sha, source_sha)

    config = load_trusted_analysis_config()
    cache_key = build_cache_key(
        scanner_version,
        config.digest,
        dependency_lock_digest,
        build_settings
    )

    changed_files = diff(merge_base, source_sha)
    impacted_scope = resolve_dependencies(changed_files)

    if full_scan_required(
        scanner_changed,
        profile_changed,
        baseline_changed,
        cache_invalid,
        dependency_graph_changed
    ):
        result = full_analysis(source_sha)
    else:
        result = incremental_analysis(
            source_sha,
            impacted_scope,
            cache_key
        )

    if not result.complete:
        result = full_analysis(source_sha)

    save_result_with_commit_and_config(result)

    if source_sha != current_pr_source_sha()
       or target_sha != current_pr_target_sha():
        mark_stale(result)
        do_not_publish_current_status()
    else:
        publish_commit_bound_result(result)
~~~

Đây là pseudocode minh họa. Trong hệ thống thật, kiểm tra refs và publish cần được thực hiện theo cơ chế nguyên tử hoặc commit-bound để tránh branch thay đổi giữa hai thao tác.

Nếu full scan fallback cũng thất bại, pipeline phải báo Analysis Error hoặc Incomplete và không công bố Quality Gate Passed dựa trên kết quả chưa đầy đủ.

## 17. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ quét changed files cho mọi loại rule | Bỏ sót vấn đề liên file hoặc toàn cục | Xác định impacted scope theo dependency và loại rule |
| Coi cache hit là kết quả hợp lệ | Dùng dữ liệu được tạo từ config hoặc dependency cũ | Cache key/invalidation đầy đủ và có xác minh |
| Không xử lý file xóa/rename | Finding cũ còn treo hoặc history bị mất | Theo dõi file lifecycle và issue identity |
| Không full scan sau thay đổi profile | Finding cũ không được đánh giá lại theo rule mới | Trigger full re-analysis theo policy |
| Dùng PR diff thay mọi baseline | Scope New Code có thể sai | Phân biệt merge-base, reference branch và New Code Definition |
| Coi không có finding là scan complete | Báo cáo Passed dù thiếu dữ liệu | Kiểm tra completeness và trạng thái report |
| Chỉ đo thời gian | Tối ưu tốc độ nhưng không biết missed findings | Đo parity, recall và missed finding |
| Incremental cũ ghi đè full scan mới | Trạng thái hiện hành bị lùi | Version-aware publish theo commit và analysis identity |
| So sánh incremental với full trên commit/config khác | Chênh lệch không thể diễn giải | Cố định snapshot, policy và input |
| Không có full scan định kỳ | Drift và lỗi ngoài phạm vi incremental có thể tồn tại lâu | Đặt lịch full validation theo rủi ro |

## 18. Checklist quyết định incremental hay full scan

- [ ] Đã xác định source commit, target commit, merge-base và baseline dùng để tính diff.
- [ ] Changed files được phân biệt với impacted files/components.
- [ ] Dependency graph và module metadata còn hợp lệ.
- [ ] Rule được phân loại theo phạm vi cục bộ, liên file hay toàn dự án.
- [ ] Cache key bao gồm các đầu vào ảnh hưởng kết quả.
- [ ] Cache được invalidate khi scanner, rule, build config, dependency hoặc scope thay đổi.
- [ ] File added, modified, deleted, renamed và moved được xử lý đúng.
- [ ] Baseline/New Code Definition thay đổi kích hoạt tính lại phạm vi.
- [ ] Các trigger full scan được định nghĩa rõ.
- [ ] Kết quả có trạng thái completeness và analysis mode.
- [ ] No findings được phân biệt với No data, Not analyzed và Incomplete.
- [ ] Coverage, duplication, complexity và findings được tính theo đúng scope.
- [ ] Incremental được so sánh với full trên cùng commit/config.
- [ ] Có kiểm tra các tình huống dependency, rename/delete, cache invalidation và rebase.
- [ ] Kết quả cũ không thể ghi đè trạng thái commit mới.
- [ ] Có full scan định kỳ hoặc tại các mốc release/risk phù hợp.
- [ ] Theo dõi cả speedup, completeness, finding parity và missed findings.

## Kết luận

Incremental analysis rút ngắn thời gian phản hồi bằng cách xử lý phần mã thay đổi và các thành phần bị ảnh hưởng. Full analysis cung cấp góc nhìn rộng để xác minh các rule liên file, dependency, metrics tổng thể và tác động của thay đổi cấu hình. Để incremental đáng tin cậy, pipeline cần xác định đúng changed/impacted scope, quản lý cache theo đầu vào, xử lý file xóa/đổi tên và fallback khi không chứng minh được kết quả đầy đủ.

Một mô hình lai thường phù hợp: incremental cho commit và pull request, full analysis cho các mốc branch, lịch định kỳ, release hoặc thay đổi nền tảng. Quyết định tối ưu phải cân bằng tốc độ với completeness và finding parity. Chỉ khi kết quả tăng dần đã được kiểm chứng trên cùng commit và policy, nhóm mới nên dùng nó làm căn cứ cho Quality Gate blocking.

