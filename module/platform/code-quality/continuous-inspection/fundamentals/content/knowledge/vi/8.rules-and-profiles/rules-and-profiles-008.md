# Đối chiếu quy tắc giữa IDE và CI

Lập trình viên thường nhận cảnh báo ngay trong IDE khi đang viết mã, còn CI phân tích thay đổi sau khi commit hoặc tạo pull request. Hai nơi này cần áp dụng các quy tắc chất lượng tương thích để người viết có thể xử lý vấn đề sớm và reviewer nhận được kết quả nhất quán. Nếu IDE không nhận ra một rule mà CI đang dùng, lỗi có thể chỉ xuất hiện sau khi push. Nếu IDE cảnh báo theo một cấu hình đã cũ, lập trình viên có thể mất thời gian sửa vấn đề không còn thuộc chính sách của dự án.

Đối chiếu quy tắc giữa IDE và CI là việc đồng bộ rule, quality profile, tham số, phiên bản công cụ và phạm vi phân tích trong khả năng hỗ trợ của từng môi trường. Mục tiêu là tạo một trải nghiệm phản hồi liên tục: IDE giúp phát hiện nhanh trong lúc viết mã; CI kiểm tra lại trên môi trường dùng chung và đưa ra kết quả chính thức cho pull request theo quality gate.

## 1. Vai trò của IDE và CI trong vòng phản hồi

IDE và CI phục vụ hai thời điểm khác nhau của cùng quy trình.

| Môi trường | Vai trò chính | Thời điểm phản hồi | Kết quả thường thấy |
| --- | --- | --- | --- |
| IDE | Phát hiện sớm lỗi và vấn đề chất lượng trong vùng mã đang chỉnh sửa. | Khi gõ, lưu file hoặc chạy lệnh phân tích cục bộ. | Gạch chân dòng mã, thông báo rule, quick fix hoặc liên kết tới mô tả. |
| CI | Phân tích revision dùng chung, kiểm tra toàn bộ phạm vi bắt buộc và đánh giá điều kiện tích hợp. | Sau commit, push hoặc cập nhật pull request. | Báo cáo issue, metrics, trạng thái job và kết quả quality gate. |

IDE thường ưu tiên tốc độ và phản hồi gần thời gian thực. Nó có thể phân tích file đang mở, module hiện tại hoặc một phần dự án; một số plugin dùng engine cục bộ, một số kết nối với máy chủ phân tích để lấy rule và profile. CI thường có workspace sạch, dependency đã cài theo lockfile và metadata của commit/pull request; pipeline có thể chạy build, test, coverage và phân tích đầy đủ.

Vì vậy, không phải mọi cảnh báo phải xuất hiện ở hai nơi theo cùng thời điểm. IDE có thể không hỗ trợ một rule yêu cầu toàn bộ dependency graph hoặc code flow liên module. CI có thể phát hiện vấn đề sau khi build tạo đủ metadata. Điều cần giữ là chính sách được hiểu rõ, khác biệt được giải thích và CI luôn kiểm tra lại các điều kiện bắt buộc.

## 2. Những thành phần cần được đối chiếu

Một cấu hình chỉ nhất quán khi các yếu tố quyết định kết quả được quản lý có chủ đích.

| Thành phần | Cần đối chiếu | Rủi ro nếu lệch |
| --- | --- | --- |
| Rule set | Rule ID, trạng thái bật/tắt và phiên bản rule. | IDE bỏ sót rule CI đang chặn hoặc tạo cảnh báo không còn dùng. |
| Quality profile | Profile theo ngôn ngữ, framework hoặc loại dự án. | Cùng mã được kiểm tra theo hai bộ quy tắc khác nhau. |
| Tham số | Ngưỡng complexity, số lượng, pattern hoặc tùy chọn của rule. | Một nơi báo vượt ngưỡng, nơi khác lại chấp nhận. |
| Severity và phân loại | Loại issue, mức nghiêm trọng và cách ánh xạ. | Cảnh báo hiển thị mức khác nhau hoặc ưu tiên xử lý sai. |
| Phiên bản công cụ | IDE plugin, scanner, engine và phiên bản rule engine. | Thuật toán hoặc khả năng nhận diện khác nhau. |
| Ngôn ngữ và framework | Phiên bản runtime, compiler, SDK và mô hình thư viện. | IDE không phân tích đúng kiểu hoặc API mà CI hiểu được. |
| Source/test scope | Thư mục, loại tệp, inclusion và exclusion. | IDE và CI phân tích hai tập mã khác nhau. |
| Suppression/exclusion | Quy tắc bỏ qua finding, lý do và phạm vi ngoại lệ. | Một cảnh báo bị ẩn ở máy cá nhân nhưng vẫn chặn CI, hoặc ngược lại. |
| Baseline mã mới | Nhánh đích, merge base hoặc định nghĩa new code. | Kết quả trên mã mới không khớp với phạm vi pull request. |
| Build context | Dependency, compiler flags, generated code và cấu hình dự án. | IDE thiếu thông tin để phân tích ngữ nghĩa chính xác. |

Không phải mọi nền tảng đều cho phép chia sẻ toàn bộ các thành phần trên. Hãy xác định rõ trường nào được đồng bộ tự động, trường nào do IDE plugin hỗ trợ một phần và trường nào chỉ được CI đánh giá.

## 3. Chọn nguồn cấu hình chuẩn

Nhóm cần xác định nơi quản lý chính sách rule để IDE và CI cùng tham chiếu. Có hai mô hình phổ biến; có thể kết hợp chúng tùy công cụ.

### 3.1. Quality profile được quản lý tập trung

Một máy chủ phân tích có thể lưu quality profile, rule và tham số. IDE plugin kết nối tới máy chủ hoặc chế độ quản lý tập trung để nhận cấu hình; scanner trong CI cũng dùng cùng project/profile hoặc cùng bộ rule được gán.

Ưu điểm là nhóm có một nơi quản lý chính sách và có thể cập nhật profile cho nhiều dự án. Tuy nhiên, cần kiểm tra thời điểm đồng bộ của plugin, quyền truy cập máy chủ và khả năng tương thích phiên bản. IDE ngoại tuyến hoặc plugin chưa đồng bộ có thể tiếp tục dùng cấu hình cũ.

### 3.2. Cấu hình được quản lý cùng repository

Một số công cụ cho phép lưu cấu hình phân tích, rule tùy chỉnh hoặc tham số trong repository. Cấu hình đi cùng commit nên có thể review, version và thay đổi qua pull request. IDE và CI đọc cùng tệp hoặc cùng bộ cấu hình được tạo từ repository.

Ưu điểm là thay đổi chính sách có lịch sử Git và có thể kiểm thử trong pipeline. Nhóm cần tránh sao chép thủ công cùng một bộ rule vào nhiều tệp IDE và CI; bản sao dễ lệch theo thời gian.

### 3.3. Nguyên tắc lựa chọn

- Chỉ định một nguồn có thẩm quyền cho từng loại cấu hình.
- Ghi rõ cấu hình nào do máy chủ quản lý và cấu hình nào thuộc repository.
- Tránh chỉnh tay độc lập ở từng máy lập trình viên.
- Lưu phiên bản hoặc dấu vết thay đổi của profile, rule và tham số.
- Có quy trình thông báo khi cấu hình thay đổi.
- Nếu IDE không thể dùng chính xác cấu hình CI, công bố rõ phần chênh lệch và giữ CI làm nơi xác nhận cuối cùng.

Không nên mặc định mọi plugin IDE tự động sử dụng cùng profile với CI. Hãy xác minh bằng tài liệu và kết quả thực tế của sản phẩm đang dùng.

## 4. Phân biệt đồng nhất chính sách và đồng nhất kết quả

Đồng nhất chính sách nghĩa là hai môi trường dùng cùng ý định kiểm tra: cùng rule cần áp dụng, cùng ngưỡng và cùng quy ước severity. Đồng nhất kết quả nghĩa là cùng revision tạo ra cùng finding ở cùng vị trí và cùng trạng thái. Mục tiêu thứ hai khó đạt tuyệt đối nếu môi trường phân tích khác nhau.

Một IDE có thể:

- Chỉ phân tích file đang mở hoặc module hiện tại.
- Không có đầy đủ dependency, generated source hoặc compiler metadata.
- Chạy một tập rule nhỏ để giữ tốc độ phản hồi.
- Chưa hỗ trợ rule cần phân tích toàn dự án hoặc truy vết liên module.
- Chưa tải profile mới vì plugin đang ngoại tuyến.

CI có thể:

- Phân tích toàn bộ source scope và test scope.
- Dùng dependency đã khóa trong lockfile.
- Có thông tin branch, pull request và baseline.
- Chạy rule tốn thời gian hoặc kiểm tra artifact sau build.
- Đánh giá metrics và quality gate trên mã mới.

Vì thế, nhóm nên đặt mục tiêu **cùng chính sách trong phạm vi hỗ trợ**, đồng thời ghi rõ rule nào chỉ chạy trên CI. Với rule quan trọng, cần có phản hồi sớm nhất mà IDE hỗ trợ; nếu IDE không thể chạy rule đó, có thể cung cấp lệnh scan cục bộ hoặc hướng dẫn kiểm tra trước khi push.

## 5. Đồng bộ rule và profile theo vòng đời thay đổi

Một quy trình đồng bộ tốt giúp mọi người biết khi nào cấu hình được cập nhật và cách xác nhận máy của mình đã nhận cấu hình mới.

### Bước 1: Xác định profile áp dụng cho dự án

Chọn quality profile theo ngôn ngữ và loại dự án. Ghi lại rule bắt buộc, rule tùy chọn, tham số và severity. Nếu dự án có nhiều ngôn ngữ, xác định profile riêng cho từng ngôn ngữ và cách áp dụng chúng trong IDE/CI.

### Bước 2: Kiểm tra khả năng của IDE plugin

Xác minh plugin hỗ trợ kết nối profile tập trung hay đọc cấu hình repository, hỗ trợ những rule nào, phiên bản engine nào và cách làm mới cấu hình. Kiểm tra cả chế độ ngoại tuyến và cách plugin hiển thị rule không được hỗ trợ.

### Bước 3: Cấu hình CI theo cùng nguồn chuẩn

Pipeline cần dùng scanner và cấu hình đã được thống nhất. Cố định phiên bản công cụ khi có thể; truyền đúng project, branch, pull request và source/test scope. Nếu quality profile được quản lý trên server, xác minh CI đang phân tích bằng profile dự kiến.

### Bước 4: Cập nhật và đồng bộ khi profile thay đổi

Khi bật/tắt rule hoặc đổi tham số, ghi lý do, người thay đổi và ngày hiệu lực. Cập nhật cấu hình chuẩn, để IDE plugin đồng bộ hoặc nâng phiên bản cần thiết, rồi chạy thử trên một commit đại diện. Thông báo cho nhóm về rule mới và cách xử lý finding.

### Bước 5: Xác nhận bằng cùng một revision

Chọn commit đại diện, chạy phân tích trong IDE và CI với cấu hình mới. So sánh finding trong phần giao nhau của phạm vi hỗ trợ. Ghi lại khác biệt đã biết như rule chỉ chạy trên CI, file IDE chưa phân tích hoặc kết quả phụ thuộc build metadata.

### Bước 6: Duy trì khả năng truy vết

Lưu profile version, scanner version, plugin version và commit cấu hình trong báo cáo hoặc tài liệu dự án. Khi có bất đồng, các thông tin này giúp xác định nguyên nhân đến từ mã, cấu hình hay môi trường.

## 6. Ví dụ cấu hình đồng bộ ở mức khái niệm

Ví dụ dưới đây mô tả cách dự án ghi nhận cấu hình phân tích chung. Đây là cấu trúc minh họa, không phải cú pháp của một scanner hoặc IDE cụ thể.

~~~yaml
inspection:
  project: billing-service
  policy:
    profile: backend-service
    profile_version: profile-v7
    ruleset_revision: 4

  analysis:
    source_scope:
      - src/main
    test_scope:
      - src/test
    excluded:
      - build
      - generated

  rules:
    - id: resource-must-be-closed
      enabled: true
      severity: major
    - id: method-complexity-limit
      enabled: true
      parameters:
        max_complexity: 12
    - id: legacy-style-rule
      enabled: false

  environments:
    ide:
      mode: connected
      fast_feedback: true
    ci:
      full_analysis: true
      quality_gate_required: true
~~~

Trong triển khai thật, không nhất thiết lưu một tệp cấu hình duy nhất. Điều quan trọng là xác định được profile, rule và tham số thực tế mà mỗi môi trường đã dùng. Các trường mode, full_analysis hoặc quality_gate_required trong ví dụ chỉ mô tả ý định vận hành.

Pipeline có thể được mô tả ở mức khái niệm như sau:

~~~text
Pull request / commit
        |
        v
CI checkout đúng revision
        |
        v
Build + test + coverage
        |
        v
Scanner dùng profile/ruleset chuẩn
        |
        v
Phân tích đầy đủ và đánh giá quality gate
        |
        v
Trả finding và trạng thái về pull request
        |
        v
Lập trình viên đối chiếu finding với IDE
~~~

CI phải chạy lại phân tích trên revision đã checkout. Kết quả IDE giúp lập trình viên sửa sớm nhưng không thay thế báo cáo CI, vì CI có thể có phạm vi và metadata đầy đủ hơn.

## 7. Quy trình làm việc của lập trình viên

Một vòng làm việc thực tế có thể diễn ra như sau:

1. Mở repository và xác nhận IDE đang dùng đúng project configuration, plugin version và quality profile.
2. Chỉnh sửa mã; xem cảnh báo xuất hiện trong editor và mở mô tả rule để hiểu điều kiện.
3. Chạy các kiểm tra cục bộ cần thiết, bao gồm formatter, lint, test và local scan nếu dự án hỗ trợ.
4. Sửa finding có thể xác minh; nếu nghi ngờ false positive, thu thập ngữ cảnh và ghi lại lý do để review.
5. Commit và push nhánh làm việc.
6. CI chạy scanner trên đúng commit, dùng profile và source scope của dự án.
7. So sánh finding CI với kết quả IDE. Xử lý finding chỉ xuất hiện trên CI theo phạm vi và bằng chứng của rule.
8. Push commit sửa và xác nhận CI chạy lại; kiểm tra quality gate trước khi merge.

Nếu IDE hiển thị một finding nhưng CI không có, hãy xác minh rule đó có được bật trong profile CI không, finding có thuộc source scope không và CI có phân tích đúng revision không. Không tự động bỏ qua cảnh báo chỉ vì nó không xuất hiện trong CI.

Nếu CI có finding mà IDE không có, hãy kiểm tra plugin có hỗ trợ rule không, cấu hình đã đồng bộ chưa, IDE đã nạp đủ project context chưa và finding có thuộc tệp/đường đi chỉ được phân tích trong full scan hay không.

## 8. Xử lý các trường hợp kết quả không khớp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| IDE không cảnh báo, CI có finding | Rule chỉ chạy trong full scan; plugin cũ; IDE thiếu dependency hoặc build metadata; file nằm ngoài phạm vi IDE. | Kiểm tra rule ID, plugin/engine version, profile, source scope và log scanner. Dùng local scan nếu cần. |
| IDE cảnh báo, CI không có finding | Profile CI tắt rule; file bị loại khỏi CI scope; IDE đang dùng profile cũ; finding thuộc mã chưa commit. | So sánh profile version, revision, exclusions và trạng thái rule. Xác minh chính sách nào có thẩm quyền. |
| Cùng finding nhưng severity khác | Severity mapping hoặc profile khác nhau; một nơi dùng metadata cũ. | Đối chiếu cấu hình severity và phiên bản profile. Cập nhật nguồn chuẩn rồi đồng bộ lại. |
| Ngưỡng complexity khác | Tham số rule được đặt riêng tại IDE hoặc CI. | Kiểm tra tham số của rule trong profile và chạy lại trên cùng revision. |
| Finding nhấp nháy giữa các lần chạy | Revision, dependency graph, cache hoặc cấu hình phân tích thay đổi; rule phụ thuộc build context. | Cố định commit, lockfile và tool version; xóa cache phân tích lỗi theo hướng dẫn công cụ rồi chạy lại. |
| IDE chưa nhận rule mới | Plugin chưa refresh, phiên bản không tương thích hoặc quyền truy cập profile bị thiếu. | Đồng bộ lại cấu hình, xác minh đăng nhập/quyền và nâng plugin nếu cần. |
| CI gate thất bại dù IDE sạch | Gate có điều kiện trên metrics, mã mới, dependency hoặc issue chỉ có trong full scan. | Mở báo cáo gate, xem điều kiện cụ thể và nguồn bằng chứng. |

Khi so sánh, hãy dùng cùng commit SHA. So sánh kết quả IDE trên file chưa lưu với CI chạy trên commit cũ sẽ dẫn tới kết luận sai. Cũng cần phân biệt trạng thái job, analysis và quality gate: scanner upload thành công chưa có nghĩa gate đã đạt.

## 9. Quản lý suppression và ngoại lệ nhất quán

Suppression là cơ chế bỏ qua một finding hoặc một phạm vi kiểm tra. Nó có thể hữu ích khi finding không áp dụng hoặc có lý do kỹ thuật được chấp nhận, nhưng cách suppression giữa IDE và CI cần được quản lý rõ.

Các hình thức thường gặp gồm:

- Annotation hoặc comment tại dòng mã.
- Cấu hình exclusion theo tệp hoặc thư mục.
- Đánh dấu finding là false positive hoặc accepted risk trên nền tảng phân tích.
- Quy tắc ngoại lệ trong profile hoặc cấu hình scanner.

Không phải mọi cơ chế đều được chia sẻ giữa IDE và CI. Một comment có thể được IDE plugin hiểu nhưng CI scanner không hỗ trợ; một trạng thái accepted trên server có thể không làm IDE ẩn cảnh báo ngay lập tức.

Với ngoại lệ được chấp nhận, nên lưu:

- Rule ID hoặc finding ID liên quan.
- Vị trí và phạm vi áp dụng.
- Lý do kỹ thuật, kèm bằng chứng.
- Người phê duyệt hoặc người chịu trách nhiệm.
- Thời điểm tạo và ngày xem xét lại nếu có.

Ưu tiên ngoại lệ hẹp và có thể truy vết. Tránh tắt rule toàn dự án chỉ để bỏ một finding đơn lẻ. Sau khi thêm suppression, chạy lại cả local và CI để xác nhận phạm vi tác động đúng như mong muốn.

## 10. Quản lý phiên bản và thay đổi profile

Plugin IDE, scanner CI và server analysis có thể phát hành độc lập. Nhóm cần theo dõi ma trận tương thích được nhà cung cấp hỗ trợ, đặc biệt khi nâng engine hoặc thay đổi định dạng cấu hình.

Một thay đổi profile nên đi qua review:

1. Nêu rule được thêm, bỏ hoặc thay đổi tham số.
2. Giải thích lý do và nhóm mã chịu ảnh hưởng.
3. Chạy thử trên một số commit đại diện.
4. So sánh kết quả IDE và CI trong phạm vi chung.
5. Kiểm tra thời gian phân tích và số false positive.
6. Ghi phiên bản profile và thời điểm có hiệu lực.
7. Thông báo cho lập trình viên cách cập nhật plugin hoặc cấu hình cục bộ.

Nếu thay đổi rule làm xuất hiện nhiều issue cũ, hãy tách issue mới do code change khỏi issue được phát hiện nhờ rule mới. Có thể áp dụng chính sách mã mới để cải thiện dần, nhưng phải giữ rõ điều kiện quality gate và không che khuất các vấn đề nghiêm trọng.

## 11. Kiểm tra tính nhất quán trong CI

CI có thể thực hiện các kiểm tra cấu hình trước hoặc trong bước phân tích:

- Xác nhận scanner version thuộc phiên bản đã phê duyệt.
- Kiểm tra project key, profile hoặc ruleset revision đúng dự án.
- Xác nhận source/test scope và exclusions theo cấu hình chuẩn.
- Đảm bảo dependency được cài từ lockfile và build metadata có sẵn.
- Kiểm tra báo cáo coverage được tạo từ đúng commit.
- Ghi lại rule/profile version và analysis ID trong log hoặc artifact.
- Đảm bảo required check phản ánh quality gate của revision mới nhất.

Một pipeline khái niệm:

~~~yaml
jobs:
  quality:
    steps:
      - checkout_exact_commit
      - install_locked_dependencies
      - build_and_test
      - export_coverage
      - verify_analysis_configuration
      - run_full_static_analysis
      - wait_for_analysis_result
      - evaluate_quality_gate
      - publish_pull_request_check
~~~

Đây là ví dụ logic, không phải cấu hình chạy trực tiếp. Tên bước và cách xác thực profile phụ thuộc CI provider và scanner. Không nên cho pipeline tự động tải một cấu hình không được kiểm soát rồi áp dụng mà không lưu phiên bản, vì kết quả có thể đổi giữa hai lần chạy cùng commit.

## 12. Checklist đối chiếu IDE và CI

- [ ] Dự án có nguồn cấu hình chuẩn cho rule và quality profile.
- [ ] IDE plugin và scanner CI tương thích với phiên bản profile/rule đang dùng.
- [ ] Rule ID, trạng thái bật/tắt và tham số được đối chiếu.
- [ ] Severity mapping và loại issue có quy ước rõ.
- [ ] Source/test scope và exclusions được hiểu đúng ở từng môi trường.
- [ ] Các rule chỉ chạy trong full scan CI được ghi nhận rõ.
- [ ] IDE đã đồng bộ cấu hình mới và có thể hiển thị phiên bản đang sử dụng.
- [ ] CI phân tích đúng commit, dependency graph và build metadata.
- [ ] Kết quả được so sánh trên cùng revision khi điều tra chênh lệch.
- [ ] Suppression có lý do, phạm vi và người chịu trách nhiệm.
- [ ] Thay đổi profile được review, chạy thử và thông báo.
- [ ] Quality gate được đánh giá từ kết quả CI hoàn tất và gắn với đúng pull request.

Khi rule và profile được quản lý nhất quán, IDE có thể cảnh báo sớm theo khả năng phân tích tại máy, còn CI xác nhận đầy đủ trên revision dùng chung. Những khác biệt còn lại được ghi nhận theo nguyên nhân và phạm vi hỗ trợ. Nhờ vậy, lập trình viên nhận phản hồi dễ hiểu trong lúc phát triển, reviewer có bằng chứng tin cậy trước khi merge và nhóm duy trì được chính sách chất lượng ổn định qua các lần thay đổi.
