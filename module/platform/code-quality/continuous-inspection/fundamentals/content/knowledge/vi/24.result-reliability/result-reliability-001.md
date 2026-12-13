# Định nghĩa điều kiện để hai lần phân tích có thể so sánh

Kết quả kiểm tra chất lượng mã chỉ có ý nghĩa khi người đọc hiểu nó được tạo ra trên mã nào, trong phạm vi nào và bằng phương pháp nào. Khi dashboard cho thấy coverage tăng, duplication giảm hoặc số issue thay đổi, nhóm cần biết sự thay đổi đó đến từ mã nguồn hay do công cụ, rule, baseline, report đầu vào hoặc phạm vi phân tích đã đổi. Nếu hai lần phân tích dùng điều kiện khác nhau mà vẫn được đặt cạnh nhau như cùng một phép đo, nhóm có thể đưa ra kết luận sai về chất lượng.

Muốn so sánh hai lần phân tích, trước hết phải xác định câu hỏi cần trả lời. Nếu muốn kiểm tra tính ổn định của scanner, hãy phân tích lại cùng một commit với cùng cấu hình và dữ liệu đầu vào. Nếu muốn đánh giá tác động của một PR, hãy so sánh các commit khác nhau bằng cùng phương pháp và cùng định nghĩa metric. Nếu muốn xem xu hướng dài hạn, cần giữ ổn định baseline, phạm vi, rule profile và cách tính hoặc ghi nhận rõ những lần thay đổi phương pháp.

Một kết quả có thể được so sánh ở mức **tái lập chính xác**, **so sánh tương đương** hoặc chỉ **tham khảo xu hướng**. Mức độ so sánh phải được nêu rõ thay vì mặc định rằng mọi con số trên dashboard đều tương đương.

## Phân biệt tính lặp lại, khả năng tái lập và khả năng so sánh

Ba khái niệm này liên quan nhưng không đồng nghĩa:

- **Tính lặp lại (repeatability):** cùng một nhóm, cùng môi trường và cùng điều kiện chạy lại phép phân tích có tạo kết quả nhất quán không?
- **Khả năng tái lập (reproducibility):** một người hoặc môi trường khác có thể tái tạo kết quả khi dùng cùng revision, cấu hình, phiên bản công cụ và dữ liệu đầu vào không?
- **Khả năng so sánh (comparability):** hai kết quả có cùng ý nghĩa đo lường để đối chiếu chênh lệch hoặc xu hướng không?

Ví dụ, cùng commit được quét hai lần bằng cùng scanner nhưng lần thứ hai tải được dependency khác do không khóa phiên bản. Hai lần chạy không còn cùng điều kiện đầu vào, vì vậy không thể dùng chúng để kết luận scanner thiếu ổn định. Một trường hợp khác: hai commit khác nhau được quét bằng cùng phiên bản scanner, cùng profile và cùng phạm vi; chúng có thể so sánh để đánh giá tác động của thay đổi mã, dù kết quả không cần giống nhau.

| Mục tiêu | Điều kiện cốt lõi | Kết luận có thể rút ra |
|---|---|---|
| Kiểm tra repeatability | Cùng commit, cấu hình, công cụ, môi trường và dữ liệu đầu vào | Mức ổn định giữa các lần chạy |
| Tái lập kết quả | Cung cấp đầy đủ provenance và đầu vào cần thiết ở môi trường khác | Có thể tạo lại kết quả hoặc giải thích sai khác |
| So sánh hai commit | Phương pháp đo, phạm vi, baseline và định nghĩa metric tương đương | Thay đổi chất lượng có liên quan đến revision |
| So sánh xu hướng dài hạn | Quy tắc đo ổn định qua các kỳ hoặc có ghi nhận điểm gãy phương pháp | Xu hướng theo thời gian với giới hạn được nêu rõ |

Không nên dùng một lần chạy thành công làm bằng chứng duy nhất cho tính lặp lại. Cần chạy lại có kiểm soát và so sánh các kết quả đầu ra phù hợp, đồng thời phân biệt sai khác do mã với sai khác do môi trường.

## Xác định trước câu hỏi và phạm vi so sánh

Trước khi đặt hai report cạnh nhau, hãy viết rõ câu hỏi cần trả lời. Câu hỏi quyết định điều kiện nào phải giống nhau và yếu tố nào được phép thay đổi.

Các câu hỏi thường gặp:

- Scanner có tạo kết quả ổn định khi chạy lại cùng một commit không?
- PR mới có làm coverage của mã mới tăng hay giảm?
- Một lần refactor có giảm duplication trong module được sửa không?
- Nâng phiên bản analyzer có làm phát hiện thêm vấn đề hay chỉ thay đổi cách đo?
- Quality gate của hai nhánh có đang dùng cùng chính sách không?
- Tình trạng chất lượng của repository trong quý này thay đổi ra sao so với quý trước?

Sau đó xác định:

1. Đối tượng được so sánh: repository, project, module, branch, PR hay toàn hệ thống.
2. Hai revision hoặc hai analysis run cụ thể.
3. Metric cần so sánh và định nghĩa của từng metric.
4. Các điều kiện phải giữ nguyên.
5. Khác biệt nào được chấp nhận và cần ghi chú.
6. Mức kết luận được phép: chính xác, tương đương hay chỉ tham khảo.

Nếu không xác định được câu hỏi, phạm vi thường bị chọn theo dashboard có sẵn. Điều này dễ dẫn đến việc so sánh số issue toàn repository với số issue trên mã mới, hoặc so sánh coverage của hai tập file khác nhau.

## Các điều kiện cần giữ ổn định

Không phải mọi thuộc tính đều phải giống nhau trong mọi phép so sánh. Tuy nhiên, các yếu tố ảnh hưởng trực tiếp đến ý nghĩa của metric phải giống nhau hoặc được chuẩn hóa, giải thích và đánh dấu.

### 1. Repository và revision

Mỗi report cần xác định repository/project và commit SHA đầy đủ của mã thực sự được phân tích. Tên nhánh không đủ vì nhánh có thể được rebase, force-push hoặc cập nhật bởi commit mới.

Với phân tích PR, nên ghi nhận các revision liên quan:

- Head commit của nhánh nguồn.
- Base commit của nhánh đích.
- Merge base dùng để xác định phần thay đổi.
- Synthetic merge commit nếu CI phân tích kết quả ghép nhánh.
- Analyzed revision mà scanner thực sự đọc.

Nếu lần phân tích A dùng head commit còn lần B dùng synthetic merge commit, cần hiểu hai kết quả đại diện cho hai trạng thái mã khác nhau. Không nên so sánh trực tiếp mà không ghi nhận khác biệt này.

### 2. Phạm vi source và module

Hai lần phân tích cần bao phủ cùng tập repository, module, thư mục, ngôn ngữ và loại file nếu muốn so sánh tổng thể. Cần ghi lại:

- Danh sách module được phân tích.
- File được bao gồm và bị loại trừ.
- Quy tắc nhận diện source, test và generated code.
- Thư mục build output, vendor hoặc dependency có được quét không.
- Ngôn ngữ nào được nhận diện và ngôn ngữ nào không được hỗ trợ.
- Module nào bị bỏ qua do build failure hoặc thiếu metadata.

Nếu lần A phân tích 12 module nhưng lần B chỉ phân tích 10 module, số issue giảm có thể chỉ vì phạm vi thu hẹp. Báo cáo phải đánh dấu partial hoặc scope changed, không coi đó là cải thiện chất lượng.

### 3. Baseline và định nghĩa new code

Baseline xác định mốc dùng để phân biệt mã mới với mã cũ. Hai lần phân tích cần dùng cùng cách xác định baseline khi so sánh metric new code.

Hãy lưu:

- Nhánh đích hoặc mốc baseline.
- Merge base hoặc revision dùng để so sánh.
- Định nghĩa new code: theo ngày, phiên bản, nhánh hoặc khoảng thay đổi.
- Thời điểm và lý do baseline được cập nhật.
- Cấu hình SCM/blame cần thiết để gán issue.

Nếu baseline đổi giữa hai lần chạy, số issue mới hoặc coverage new code có thể thay đổi dù source không đổi. Khi đó cần phân tích lại baseline cũ/mới hoặc đánh dấu điểm gãy trong chuỗi dữ liệu.

### 4. Công cụ, phiên bản và plugin

Phiên bản scanner, analyzer, server, plugin ngôn ngữ và thành phần hỗ trợ có thể ảnh hưởng đến rule, parser, thuật toán fingerprint và metric. Một phiên bản mới có thể sửa false positive, thêm rule hoặc thay đổi cách tính.

Ghi lại:

- Tên và phiên bản scanner.
- Phiên bản server hoặc dịch vụ phân tích.
- Phiên bản plugin/analyzer theo ngôn ngữ.
- Phiên bản parser/compiler integration.
- Phiên bản API hoặc schema report.
- Phiên bản công cụ chuyển đổi report nếu có.

Không nên so sánh số issue giữa hai phiên bản analyzer như thể phương pháp không đổi. Nếu cần nâng cấp, hãy chạy song song phiên bản cũ và mới trên cùng commit để đo ảnh hưởng trước khi nối kết quả mới vào dashboard xu hướng.

### 5. Quality profile và rule set

Quality profile quyết định rule nào được kích hoạt, mức độ ưu tiên và đôi khi cả tham số rule. Hai report chỉ có thể so sánh số finding theo cùng taxonomy nếu profile tương đương.

Ghi lại:

- Profile ID và version hoặc revision cấu hình.
- Rule ID được kích hoạt.
- Rule được thêm, tắt hoặc thay đổi tham số.
- Severity mapping.
- Custom rule và plugin liên quan.
- Ngoại lệ, suppression và false-positive status.

Nếu profile thay đổi, số finding có thể tăng do rule mới được bật hoặc giảm do rule bị tắt. Đó là thay đổi chính sách phân tích, không nhất thiết là thay đổi chất lượng mã.

### 6. Quality gate và ngưỡng metric

Quality gate là chính sách đánh giá kết quả, không phải dữ liệu source. Khi so sánh trạng thái pass/fail, cần giữ cùng gate, điều kiện, ngưỡng và cách xử lý missing data.

Ví dụ, gate A yêu cầu coverage mã mới tối thiểu 80%, còn gate B yêu cầu 85%. Một PR đạt gate A nhưng không đạt gate B không có nghĩa code quality đã giảm; chính sách đã thay đổi.

Ghi lại gate ID/version, ngưỡng, phạm vi metric, điều kiện bắt buộc và cách xử lý trạng thái pending/error/N/A.

### 7. Build, compiler và dependency

Một số analyzer cần bytecode, compile database, symbol resolution hoặc dependency graph. Nếu build thay đổi, kết quả phân tích có thể khác ngay cả khi source không thay đổi.

Ghi lại:

- Build tool và phiên bản.
- Compiler/runtime và target language level.
- Build flags, profiles và build tags.
- Dependency lockfile hoặc resolved dependency graph.
- Compile output và classpath/compile database.
- Trạng thái build từng module.
- Cách xử lý generated source và code transformation.

Nếu dependency không được khóa, hai lần chạy cùng commit có thể resolve các phiên bản khác nhau. Khi đó cần lưu lockfile hoặc snapshot dependency đã resolve để biết đầu vào thực tế.

### 8. Test và coverage input

Coverage là metric phụ thuộc test execution và report đầu vào. Để so sánh coverage, cần bảo đảm:

- Cùng test suite hoặc tập test có ý nghĩa tương đương.
- Cùng test configuration, profile và điều kiện chạy.
- Cùng công cụ đo coverage và phiên bản.
- Cùng định nghĩa line, branch hoặc condition coverage.
- Report được tạo từ đúng commit và đúng bytecode/source.
- Source path mapping chính xác.
- Không có report cũ được tái sử dụng ngoài ý muốn.
- Report đầy đủ, hợp lệ và không bị thiếu module.

Nếu một lần chạy không tạo report, không được coi coverage là 0 hoặc tự động chuyển thành N/A. Trạng thái phải là missing/error theo quy ước, vì chưa có phép đo để so sánh.

### 9. Môi trường thực thi

Môi trường có thể ảnh hưởng đến build, test và scanner. Các yếu tố cần lưu tùy mức ảnh hưởng gồm:

- Hệ điều hành và kiến trúc runner.
- JDK, Node, Python, .NET SDK hoặc runtime.
- Locale, timezone và encoding.
- Biến cấu hình không nhạy cảm.
- Container image và digest.
- Proxy, certificate và cấu hình kết nối.
- Resource limit, timeout và concurrency.
- Dịch vụ ngoài hoặc test fixture phụ thuộc thời gian.

Không cần ép mọi môi trường giống nhau nếu phép phân tích không phụ thuộc chúng. Tuy nhiên, phải ghi lại các yếu tố có thể ảnh hưởng đến kết quả và tránh lưu secret trong manifest.

### 10. Trạng thái hoàn tất và chất lượng dữ liệu

Hai report chỉ có thể so sánh metric nếu cả hai lần phân tích hoàn tất trên phạm vi cần thiết và dữ liệu đầu vào hợp lệ. Trước khi so sánh, kiểm tra:

- Scanner hoàn tất hay lỗi?
- Có module nào bị bỏ qua?
- Report có đủ và đọc được không?
- Có cảnh báo thiếu SCM history hoặc bytecode không?
- Có giới hạn phân tích hoặc timeout không?
- Có dữ liệu cũ được nhập lại không?
- Có ngoại lệ làm thay đổi phạm vi hoặc kết quả không?

Một lần phân tích partial không nên được đặt cạnh một lần complete mà không có cảnh báo. Nếu cần dùng kết quả partial để điều tra, hãy đánh dấu rõ và giới hạn kết luận.

## Ma trận điều kiện so sánh

Bảng dưới đây giúp nhóm xác định điều kiện nào phải giống nhau và điều kiện nào có thể thay đổi tùy mục tiêu.

| Điều kiện | Cùng commit để kiểm tra ổn định | Khác commit để so sánh thay đổi | Xu hướng dài hạn |
|---|---|---|---|
| Repository/project | Giữ nguyên | Giữ nguyên đối tượng | Giữ nguyên hoặc ghi rõ thay đổi cấu trúc |
| Commit SHA | Bắt buộc giống | Được phép khác; phải ghi đầy đủ | Khác theo thời gian |
| Scope/module | Bắt buộc giống | Giữ tương đương hoặc chuẩn hóa | Giữ ổn định, ghi nhận thay đổi |
| Baseline/new code | Giữ nguyên | Cùng định nghĩa | Cùng định nghĩa hoặc đánh dấu điểm gãy |
| Scanner/analyzer version | Giữ nguyên | Nên giữ nguyên | Ghi phiên bản và đánh giá khi nâng cấp |
| Rule/profile | Giữ nguyên | Giữ nguyên | Giữ ổn định hoặc chạy đối chiếu khi đổi |
| Quality gate | Giữ nguyên nếu so sánh pass/fail | Giữ nguyên nếu so sánh pass/fail | Ghi lịch sử thay đổi ngưỡng |
| Build/compiler/dependencies | Giữ nguyên hoặc khóa đầu vào | Giữ tương đương | Ghi phiên bản và thay đổi |
| Test/coverage method | Giữ nguyên | Giữ nguyên | Giữ định nghĩa và report provenance |
| Environment | Cố định yếu tố ảnh hưởng | Chuẩn hóa yếu tố ảnh hưởng | Ghi nhận thay đổi có tác động |
| Completion/scope status | Cả hai phải complete | Cả hai phải complete | Loại hoặc đánh dấu partial/error |

Ma trận này là khung ra quyết định, không phải yêu cầu mọi trường phải giống tuyệt đối. Điều quan trọng là biết biến nào ảnh hưởng đến phép đo và công bố khác biệt trước khi diễn giải kết quả.

## Ba mức kết luận khi so sánh

Để tránh kết luận quá mức, có thể gắn nhãn mức độ so sánh cho từng cặp analysis run.

### Mức A — Có thể tái lập trực tiếp

Hai lần phân tích dùng cùng commit, scope, tool version, profile, baseline, build inputs, report và môi trường có ảnh hưởng. Nếu kết quả khác nhau, nhóm có cơ sở điều tra tính không xác định, trạng thái dịch vụ hoặc dữ liệu không ổn định.

Mức này phù hợp để kiểm tra scanner có tạo kết quả lặp lại không hoặc để xác minh một lỗi pipeline đã được khắc phục.

### Mức B — Có thể so sánh tương đương

Hai lần phân tích dùng commit khác nhau nhưng phương pháp đo, phạm vi, profile, baseline rule, định nghĩa metric và nguồn dữ liệu tương đương. Đây là mức thường dùng để đánh giá tác động của PR hoặc xu hướng chất lượng giữa các phiên bản.

Kết luận nên gắn với phần mã đã thay đổi và các metric tương ứng. Nếu repository có thêm module hoặc đổi kiến trúc, cần chuẩn hóa theo phạm vi hoặc so sánh ở cấp module.

### Mức C — Chỉ tham khảo xu hướng

Một hoặc nhiều yếu tố đo lường đã thay đổi, chẳng hạn scanner version, profile, scope hoặc cách tính metric. Có thể dùng dữ liệu để đặt câu hỏi hoặc quan sát xu hướng tổng quát, nhưng không nên khẳng định toàn bộ chênh lệch do chất lượng mã.

Nếu thay đổi phương pháp đáng kể, hãy tạo điểm gãy chuỗi thời gian và thiết lập baseline mới. Có thể chạy hai phiên bản công cụ song song trên cùng commit để ước lượng phần chênh lệch do công cụ.

| Mức | Điều kiện | Cách trình bày |
|---|---|---|
| A — Reproducible | Cùng revision và điều kiện phân tích | So sánh trực tiếp kết quả giữa các lần chạy |
| B — Comparable | Revision khác nhưng phương pháp và phạm vi tương đương | So sánh thay đổi metric và finding theo commit |
| C — Trend only | Có khác biệt phương pháp/phạm vi chưa chuẩn hóa | Ghi chú giới hạn, không quy toàn bộ chênh lệch cho code |

## Định nghĩa metric trước khi so sánh

Ngay cả khi cùng tên metric, hai hệ thống có thể tính theo cách khác nhau. Cần ghi rõ công thức, tử số, mẫu số, đơn vị, phạm vi và cách xử lý trường hợp không có dữ liệu.

### Coverage

Coverage có thể là line coverage, branch coverage, condition coverage hoặc một metric khác. Một con số 82% không đủ nếu không biết đó là loại coverage nào và phạm vi file nào.

Ví dụ:

- Lần A: 820 dòng được cover trên 1.000 dòng executable.
- Lần B: 850 dòng được cover trên 1.000 dòng executable.

Nếu định nghĩa và scope giống nhau, coverage tăng từ 82% lên 85%, tức tăng **3 điểm phần trăm**. Không nên diễn đạt là tăng 3% nếu ý muốn nói chênh lệch tuyệt đối theo thang phần trăm.

Nếu lần B loại generated code khỏi denominator nhưng lần A không loại, hai giá trị không tương đương dù report cùng ghi “line coverage”.

### Duplication

Duplication có thể được đo theo duplicated lines, duplicated blocks, token threshold hoặc density. Cần ghi:

- Quy tắc xác định block trùng.
- Số dòng hoặc token tối thiểu.
- File type được xét.
- Exclusions cho generated code, test hoặc file cấu hình.
- Denominator dùng để tính density.

Không so sánh tỷ lệ duplication nếu một lần quét cả test code còn lần kia chỉ quét production code.

### Complexity

Complexity có thể là Cyclomatic Complexity, Cognitive Complexity, số nhánh, số hàm vượt ngưỡng hoặc phân phối complexity theo module. Cần xác định metric và aggregation method.

Ví dụ, trung bình complexity của toàn bộ hàm có thể giảm chỉ vì thêm nhiều hàm đơn giản, trong khi hàm quan trọng nhất vẫn phức tạp. Khi đánh giá, nên xem cả phân phối, số hàm vượt ngưỡng và các điểm nóng, không chỉ một giá trị trung bình.

### Issue count và severity

Số issue có thể thay đổi do rule được thêm/tắt, fingerprint được cập nhật, severity mapping đổi hoặc scope phân tích khác. Khi so sánh, cần giữ taxonomy và quy tắc đếm. Nên tách:

- Issue mới được phát hiện.
- Issue đang mở được nhìn thấy lại.
- Issue đã xử lý và xác minh.
- Issue tái xuất hiện.
- Issue bị loại khỏi scope hoặc không đủ dữ liệu để đánh giá.

Không nên lấy số finding của report làm số lượng khoản nợ độc lập nếu nhiều finding cùng nguyên nhân hoặc bị trùng giữa các công cụ.

### Remediation effort và technical debt

Effort do công cụ ước lượng có thể thay đổi khi rule, phiên bản analyzer hoặc mô hình ước lượng đổi. Nếu cần so sánh debt effort, phải giữ cùng cách tính hoặc chạy đối chiếu hai phiên bản trên cùng tập issue. Không nên diễn giải effort ước lượng như thời gian thực tế đã tiêu tốn.

## Kiểm soát baseline và new code

New code thường được dùng để đặt quality gate theo thay đổi mới. Tuy nhiên, metric new code chỉ có thể so sánh nếu baseline được xác định nhất quán.

Các kiểu baseline thường gặp:

- **Reference branch:** so sánh với nhánh tham chiếu như main.
- **Previous version:** so sánh với phiên bản phát hành trước.
- **Date-based:** xem phần mã được thêm hoặc thay đổi sau một mốc thời gian.
- **PR diff:** chỉ xem phần thay đổi trong pull request theo merge base.

Mỗi cách trả lời câu hỏi khác nhau. Không nên so sánh coverage new code theo PR diff với coverage new code theo mốc ngày mà không ghi rõ khác biệt.

### Khi baseline cần thay đổi

Baseline có thể được cập nhật khi bắt đầu release mới, thay đổi chiến lược nhánh hoặc chuyển từ dự án cũ sang quy tắc new code mới. Khi thay đổi:

1. Ghi baseline cũ và baseline mới.
2. Ghi lý do, người phê duyệt và thời điểm.
3. Xác định metric và finding nào bị ảnh hưởng.
4. Nếu có thể, chạy lại phân tích trên cùng commit theo cả hai baseline.
5. Đánh dấu điểm gãy trong dashboard.
6. Không xóa lịch sử issue hoặc coi việc thay baseline là xử lý nợ.

Nếu không thể chạy lại baseline cũ, hãy ghi rõ chuỗi dữ liệu trước và sau không hoàn toàn tương đương.

## Xử lý khi tool version hoặc rule profile thay đổi

Nâng cấp analyzer là cần thiết để nhận bản vá, hỗ trợ ngôn ngữ mới và cải thiện độ chính xác. Tuy nhiên, phiên bản mới có thể thay đổi parser, rule, severity, fingerprint hoặc metric. Nếu cập nhật trực tiếp rồi so sánh số liệu như không có gì thay đổi, dashboard có thể tạo ra biến động giả.

### Chạy song song để đo ảnh hưởng

Một cách kiểm soát là chạy phiên bản cũ và mới trên cùng commit, cùng scope và cùng report đầu vào. Sau đó phân loại:

- Finding chỉ có ở phiên bản cũ.
- Finding chỉ có ở phiên bản mới.
- Finding xuất hiện ở cả hai nhưng severity thay đổi.
- Finding có cùng ý nghĩa nhưng fingerprint thay đổi.
- Metric thay đổi do thuật toán hoặc quy tắc đếm.
- Module/file được hỗ trợ thêm hoặc bỏ đi.

Kết quả đối chiếu giúp nhóm biết phần thay đổi nào đến từ analyzer. Có thể dùng một giai đoạn chuyển tiếp để review finding mới trước khi đưa vào gate.

### Rule profile thay đổi

Khi thêm hoặc tắt rule, lưu revision profile và danh sách rule thay đổi. Nếu cần so sánh chất lượng mã qua thời gian, có thể chạy profile cũ và mới trên cùng revision để ước lượng tác động. Không nên thay profile và baseline cùng lúc nếu không cần thiết, vì khó xác định yếu tố nào gây ra chênh lệch.

### Điểm gãy của chuỗi metric

Nếu phương pháp mới làm metric không tương đương, hãy đánh dấu ngày/analysis run thay đổi phương pháp. Dashboard có thể hiển thị hai giai đoạn với ghi chú thay đổi, thay vì nối liền một đường xu hướng gây hiểu nhầm.

## Kiểm tra dữ liệu đầu vào trước khi so sánh

Report đầu vào là một phần của phép đo. Trước khi so sánh, cần xác minh:

- Build thành công và tạo đúng bytecode/compile database.
- Test suite đã chạy đúng phạm vi.
- Coverage report được tạo từ commit đang phân tích.
- Report có đúng schema và phiên bản được hỗ trợ.
- Source path mapping khớp với checkout.
- Dependency graph/lockfile tương ứng với revision.
- SCM history đủ để xác định blame và merge base nếu cần.
- Không dùng artifact cũ từ workspace hoặc cache ngoài ý muốn.
- Không có module bị skip hoặc timeout mà không được đánh dấu.

Nếu một lần phân tích thiếu report coverage, không thể so sánh coverage với lần đầy đủ. Nếu scanner không đọc được bytecode, số issue có thể thiếu. Nếu report được tái sử dụng từ commit trước, metric có thể không phản ánh mã hiện tại.

### Provenance của report

Mỗi report nên lưu metadata về nguồn tạo:

| Trường | Ý nghĩa |
|---|---|
| Report type | Test, coverage, dependency, scanner result hoặc build metadata |
| Source revision | Commit SHA tạo report |
| Generator/tool version | Phiên bản công cụ tạo report |
| Input scope | Module, file hoặc test suite được đo |
| Created at | Thời điểm report được tạo |
| Artifact ID/checksum | Định danh và kiểm tra tính toàn vẹn nếu cần |
| Status | Complete, partial, missing, invalid |

Provenance giúp xác định report có thuộc đúng analysis run hay không. Một file report tồn tại không chứng minh nó hợp lệ hoặc được tạo từ commit hiện tại.

## Đánh giá mức độ hoàn tất của analysis run

Trước khi so sánh, phân loại trạng thái lần chạy:

| Trạng thái | Ý nghĩa | Có nên dùng để so sánh metric? |
|---|---|---|
| Complete | Các bước và phạm vi bắt buộc đã hoàn tất, dữ liệu hợp lệ | Có, nếu các điều kiện khác tương đương |
| Partial | Một số module, file hoặc bước chưa hoàn tất | Chỉ dùng cho phần dữ liệu đã xác minh và phải ghi giới hạn |
| Failed | Scanner/build hoặc bước bắt buộc thất bại | Không dùng như kết quả hoàn chỉnh |
| Canceled | Lần chạy bị hủy trước khi hoàn tất | Không |
| Missing input | Thiếu report hoặc dữ liệu bắt buộc | Không cho metric phụ thuộc input đó |
| Invalid report | Report sai schema, hỏng hoặc mapping không đúng | Không cho metric phụ thuộc report |

Quality gate Error khác Failed theo ý nghĩa thường dùng: Failed có thể là phân tích hoàn tất nhưng điều kiện chất lượng không đạt; Error có thể là không thể đánh giá vì scanner hoặc input lỗi. Hệ thống cụ thể có thể dùng tên trạng thái khác, vì vậy phải đọc semantics của nền tảng.

Không nên đưa số liệu partial vào cùng tổng số complete mà không đánh dấu. Nếu cần báo cáo vận hành, có thể hiển thị cả hai nhưng tách riêng trạng thái và phạm vi.

## So sánh kết quả theo một quy trình nhất quán

Một quy trình thực tế có thể gồm:

1. Chọn hai analysis run và xác định mục tiêu so sánh.
2. Xác nhận cùng repository/project và nhận diện commit/revision.
3. So sánh scope, module và file được phân tích.
4. So sánh baseline, merge base và định nghĩa new code.
5. So sánh tool version, plugin, profile, rule set và quality gate.
6. Kiểm tra build, dependency, test và coverage input.
7. Xác nhận cả hai run complete và report hợp lệ.
8. Xác nhận metric có cùng định nghĩa, đơn vị và mẫu số.
9. Phân loại các điều kiện khác biệt và quyết định mức A/B/C.
10. Tính chênh lệch và xem finding cụ thể, không chỉ tổng số.
11. Ghi chú thay đổi phương pháp và giới hạn kết luận.
12. Lưu kết quả đối chiếu để người khác có thể kiểm tra lại.

~~~mermaid
flowchart TD
    A[Chọn hai analysis run] --> B[Xác định câu hỏi và metric]
    B --> C[So sánh revision và scope]
    C --> D[So sánh baseline, tool, profile và gate]
    D --> E[Kiểm tra build, test và report input]
    E --> F{Cả hai run complete và dữ liệu hợp lệ?}
    F -->|Không| G[Đánh dấu partial/error, giới hạn hoặc dừng so sánh]
    F -->|Có| H{Phương pháp và metric tương đương?}
    H -->|Có| I[So sánh trực tiếp hoặc tương đương]
    H -->|Không| J[Chạy đối chiếu, chuẩn hóa hoặc đánh dấu trend only]
    I --> K[Phân tích delta và finding cụ thể]
    J --> K
    K --> L[Lưu kết luận và provenance]
~~~

Kết quả cuối cùng nên ghi rõ điều kiện đã kiểm tra, khác biệt còn lại, metric được so sánh và mức độ tin cậy. Không chỉ xuất một bảng delta mà thiếu thông tin provenance.

## Ví dụ 1: Cùng commit nhưng hai lần quét cho kết quả khác nhau

Commit a91f... được scanner chạy hai lần trong cùng ngày. Lần A báo 42 issue, lần B báo 39 issue. Trước khi kết luận scanner không ổn định, nhóm kiểm tra metadata:

| Điều kiện | Run A | Run B |
|---|---|---|
| Commit | a91f... | a91f... |
| Scanner | 5.2 | 5.2 |
| Profile | Java-default-v3 | Java-default-v3 |
| Scope | 8 module | 8 module |
| Build | Complete | Complete |
| Dependency | Lockfile version 12 | Lockfile version 12 |
| Report | Complete | Complete |
| Environment | Runner image X | Runner image X |

Các điều kiện chính giống nhau nhưng kết quả khác. Nhóm tiếp tục xem scanner log, trạng thái server, dữ liệu cache và rule có yếu tố thời gian hay không. Có thể lần chạy B nhận dữ liệu advisory mới từ dịch vụ dependency; nếu vậy, nguồn dữ liệu ngoài là biến đầu vào chưa được khóa. Kết luận đúng là cần kiểm tra feed/version của dữ liệu advisory, không phải ngay lập tức kết luận scanner có lỗi ngẫu nhiên.

Nếu mọi đầu vào đều giống và không có phụ thuộc thời gian, chênh lệch còn lại là bằng chứng để điều tra repeatability.

## Ví dụ 2: Coverage tăng nhưng phạm vi đã thay đổi

Dashboard cho thấy coverage tăng từ 74% lên 89%. Tuy nhiên, khi kiểm tra:

- Run A phân tích 10 module.
- Run B chỉ phân tích 7 module vì ba module không build được.
- Run B loại generated source khỏi phạm vi.
- Run A dùng line coverage, còn Run B hiển thị branch coverage đã được chuyển đổi sai nhãn.

Hai giá trị không thể so sánh trực tiếp. Nhóm cần khôi phục phân tích đầy đủ, thống nhất metric và phạm vi, sau đó chạy lại. Cho đến khi có kết quả tương đương, dashboard phải ghi dữ liệu mới là partial/invalid cho phép so sánh coverage.

## Ví dụ 3: Analyzer nâng phiên bản làm số issue tăng

Một dự án nâng analyzer từ 4.8 lên 5.0. Số code smell tăng từ 120 lên 157 trên cùng commit. Nhóm chạy cả hai phiên bản trên cùng revision và profile tương đương, sau đó thấy:

- 120 issue có ở cả hai phiên bản.
- 25 issue chỉ được phiên bản mới phát hiện nhờ rule mới.
- 8 issue thay đổi fingerprint sau khi thuật toán định danh được sửa.
- 4 issue cũ không còn xuất hiện do rule được sửa false positive.

Số issue tăng không có nghĩa mã vừa xấu đi. Đây là thay đổi độ bao phủ và hành vi analyzer. Nhóm cần phân loại finding mới, map fingerprint khi có thể và ghi điểm gãy phiên bản trước khi tiếp tục chuỗi xu hướng.

## Ví dụ 4: So sánh hai PR với baseline nhất quán

Hai PR cùng thay đổi module order-service, được phân tích trên cùng scanner version, profile, test suite và định nghĩa new code. PR A có coverage new code 84%, duplication 1,2%; PR B có coverage 88%, duplication 0,7%.

Nếu cả hai report complete và cùng phương pháp, có thể so sánh metric như bằng chứng hỗ trợ review. Tuy nhiên, không nên kết luận PR B tốt hơn toàn diện chỉ từ hai số này. Cần xem complexity, issue severity, logic nghiệp vụ, test assertion và phạm vi thay đổi. Metric hỗ trợ quyết định chứ không thay thế đánh giá kỹ thuật.

## Lưu hồ sơ điều kiện so sánh

Để tránh phải suy luận sau này, mỗi analysis run nên có manifest hoặc metadata đủ để kiểm tra tính tương đương. Có thể lưu một cấu trúc khái niệm như sau:

~~~yaml
analysis:
  id: AN-2026-0042
  status: complete
  analyzed_revision: a91f0123456789abcdef0123456789abcdef0123
  repository: commerce-platform
  scope:
    modules:
      - order-service
      - payment-service
    exclusions_version: scope-v3
  scm:
    branch: main
    baseline_revision: 7b1200abcdef1234567890abcdef1234567890ab
    new_code_definition: reference-branch
  tools:
    scanner: 5.2.1
    java_analyzer: 3.8.0
    profile: java-default-v3
    profile_revision: 19
    quality_gate: new-code-gate-v2
  build:
    tool: Maven
    version: 3.9.9
    jdk: 21
    lockfile_or_dependency_snapshot: dependency-snapshot-12
  tests:
    framework: JUnit
    suite: required-ci-suite-v4
    coverage_tool: JaCoCo
    coverage_report: target/site/jacoco/jacoco.xml
    coverage_report_status: complete
  environment:
    runner_image: ci-java21-v5
    architecture: x86_64
  comparison:
    method_version: quality-comparison-v1
    comparability: B
~~~

Đây là cấu trúc tham khảo. Tổ chức có thể dùng JSON, database hoặc metadata của nền tảng. Không ghi secret, token hoặc dữ liệu cá nhân vào manifest. Các định danh cần trỏ tới artifact/provenance có thể truy cập theo quyền.

## Dashboard nên thể hiện điều kiện và điểm gãy phương pháp

Dashboard không nên chỉ vẽ đường coverage hoặc số issue. Nó cần giúp người đọc biết các kết quả có còn tương đương không.

Nên hiển thị:

- Commit SHA hoặc phiên bản phát hành.
- Analysis ID và thời điểm.
- Scanner/tool version.
- Profile và quality gate revision.
- Baseline/new code definition.
- Scope/module coverage.
- Trạng thái complete/partial/error.
- Report input status.
- Metric definition và đơn vị.
- Sự kiện thay đổi phương pháp.

Khi tool version, profile hoặc scope thay đổi, dashboard nên hiển thị marker hoặc ghi chú. Nếu metric không còn tương đương, tách chuỗi dữ liệu hoặc hiển thị hai giai đoạn. Tránh nối các điểm đo không cùng định nghĩa thành một xu hướng liền mạch.

## Các sai lầm thường gặp khi so sánh hai lần phân tích

- **Chỉ so sánh số tổng:** không xem revision, scope, profile và report input.
- **So sánh theo tên branch:** bỏ qua việc branch đã trỏ tới commit khác.
- **Không phân biệt head và merge commit:** so sánh hai trạng thái mã khác nhau.
- **Đổi baseline mà không ghi nhận:** số new code thay đổi dù source không đổi.
- **Nâng analyzer và nối thẳng dashboard:** không đo ảnh hưởng của rule và thuật toán mới.
- **Thay profile cùng lúc với scanner:** khó xác định yếu tố tạo chênh lệch.
- **So sánh coverage khác định nghĩa:** line coverage, branch coverage hoặc mẫu số khác nhau.
- **Bỏ qua report thiếu:** coi dữ liệu không có là số 0 hoặc N/A.
- **Bỏ qua module bị skip:** số issue giảm do scope thu hẹp.
- **Dùng report cũ:** report không thuộc commit đang phân tích.
- **Không khóa dependency:** cùng commit nhưng build input khác nhau.
- **So sánh partial với complete:** kết luận sai về xu hướng.
- **Chỉ nhìn quality gate pass/fail:** ngưỡng gate có thể đã thay đổi.
- **Không lưu provenance:** không thể giải thích chênh lệch sau vài tháng.
- **Không đánh dấu điểm gãy:** dashboard tạo ấn tượng xu hướng liên tục dù phương pháp đã đổi.

## Quy ước vận hành đề xuất

Nhóm có thể thống nhất các quy ước sau:

1. Mỗi report ghi repository, analyzed revision và analysis run ID.
2. Lưu scope, danh sách module, exclusions và trạng thái hoàn tất.
3. Lưu scanner, analyzer, plugin, profile, rule set và quality gate version.
4. Lưu baseline và định nghĩa new code cho các metric liên quan.
5. Lưu build tool, compiler, dependency snapshot và dữ liệu test/coverage cần thiết.
6. Định nghĩa rõ công thức, đơn vị và phạm vi của từng metric.
7. Chỉ so sánh trực tiếp khi hai run complete và phương pháp tương đương.
8. Chạy song song khi nâng scanner/profile để đo ảnh hưởng trên cùng revision.
9. Đánh dấu điểm gãy khi phương pháp hoặc scope thay đổi đáng kể.
10. Không coi missing, invalid, skipped hoặc partial là giá trị metric hợp lệ.
11. Giữ lại manifest và artifact để người khác có thể kiểm tra kết luận.
12. Nêu rõ mức độ so sánh và giới hạn trong báo cáo quản trị.

## Checklist trước khi kết luận hai kết quả có thể so sánh

- [ ] Đã xác định câu hỏi và metric cần so sánh.
- [ ] Hai report thuộc cùng repository/project hoặc có mapping rõ ràng.
- [ ] Commit SHA và loại revision được ghi nhận đầy đủ.
- [ ] Scope, module, file type và exclusions tương đương.
- [ ] Baseline và định nghĩa new code được giữ nhất quán.
- [ ] Scanner, analyzer, plugin và schema report được ghi lại.
- [ ] Quality profile, rule set và severity mapping tương đương.
- [ ] Quality gate và ngưỡng giống nhau nếu so sánh trạng thái gate.
- [ ] Build tool, compiler, dependency và compile inputs được kiểm tra.
- [ ] Test suite, coverage tool, metric definition và report provenance tương đương.
- [ ] Môi trường có ảnh hưởng đến kết quả đã được kiểm soát hoặc ghi nhận.
- [ ] Cả hai analysis run complete trên phạm vi cần thiết.
- [ ] Không có report missing, invalid hoặc artifact cũ được dùng nhầm.
- [ ] Các khác biệt về phương pháp đã được đo, chuẩn hóa hoặc đánh dấu.
- [ ] Kết luận nêu rõ mức A/B/C và giới hạn diễn giải.

## Kết luận

Hai lần phân tích chỉ có thể được so sánh khi nhóm hiểu rõ revision, phạm vi, baseline, công cụ, rule profile, build/test input, môi trường và trạng thái hoàn tất của từng lần chạy. Với cùng commit và cùng điều kiện, nhóm kiểm tra tính lặp lại; với các commit khác nhau nhưng phương pháp ổn định, nhóm có thể đánh giá thay đổi chất lượng; khi phương pháp hoặc phạm vi thay đổi, kết quả chỉ nên được xem là xu hướng có giới hạn cho đến khi được chuẩn hóa. Định nghĩa metric, provenance của report và trạng thái complete/partial phải được lưu cùng kết quả. Khi nâng scanner, profile hoặc baseline, hãy chạy đối chiếu trên cùng revision và đánh dấu điểm gãy trong dashboard. Cách làm này giúp nhóm phân biệt thay đổi thực sự của mã nguồn với thay đổi do phép đo, từ đó đưa ra kết luận đáng tin cậy và có thể kiểm chứng.
