# Kiểm tra dữ liệu đầu vào đầy đủ trước khi đánh giá cổng

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Quality Gate chỉ có thể đưa ra quyết định đáng tin cậy khi dữ liệu dùng để đánh giá đã được tạo đầy đủ, thuộc đúng project và revision, có phạm vi rõ ràng, và được xử lý hoàn tất.

Một kết quả phân tích có thể trông hợp lệ dù dữ liệu đầu vào chưa đủ. Ví dụ, scanner hoàn tất nhưng không tìm thấy coverage report; một module không có dữ liệu test; một report rỗng được diễn giải thành coverage 0%; hoặc analysis hiện tại vô tình đọc metric của commit trước. Nếu pipeline vẫn đánh giá gate như thể mọi dữ liệu đã sẵn sàng, kết quả Passed hoặc Failed đều có thể gây hiểu nhầm.

Vì vậy, trước khi đánh giá cổng, cần có một bước xác minh tính sẵn sàng của dữ liệu. Bước này kiểm tra sự hiện diện, tính đầy đủ, tính hợp lệ, tính nhất quán, độ mới và nguồn gốc của từng đầu vào bắt buộc. Nó cũng phải phân biệt một phép đo hợp lệ bằng 0 với dữ liệu chưa được đo, và phân biệt metric không áp dụng với report bị thiếu.

Bài học này trình bày cách thiết kế hợp đồng dữ liệu cho Quality Gate, xác định các đầu vào bắt buộc, kiểm tra report và metric, xác minh project/branch/commit/baseline, xử lý dữ liệu thiếu hoặc sai lệch, và chỉ chuyển sang quyết định gate khi đủ bằng chứng.

## 1. Vì sao phải kiểm tra dữ liệu trước Quality Gate?

Quality Gate là tập điều kiện được đánh giá trên metric của một lần phân tích. Gate có thể kiểm tra issue, coverage, duplication, complexity hoặc các điều kiện chất lượng khác. Tuy nhiên, gate không thể tự bảo đảm mọi nguồn dữ liệu cần thiết đã được tạo đúng.

Có hai câu hỏi khác nhau:

- **Dữ liệu đã sẵn sàng chưa?** Các report và metric bắt buộc có tồn tại, hợp lệ, đúng phạm vi và đúng revision không?
- **Chất lượng có đạt không?** Các giá trị đã đo có thỏa ngưỡng và policy không?

Cần trả lời câu hỏi thứ nhất trước câu hỏi thứ hai.

Ví dụ, policy yêu cầu New Code coverage tối thiểu 80%. Nếu report hợp lệ cho thấy coverage là 65%, đó là kết quả không đạt. Nếu report không tồn tại, pipeline chưa có dữ liệu để đánh giá. Hai trường hợp này không thể dùng chung một trạng thái.

### 1.1. Thiếu dữ liệu không phải là chất lượng bằng 0

Giả sử một module có 100 dòng đủ điều kiện đo và không dòng nào được test thực thi. Nếu report hợp lệ ghi nhận 0 covered lines trên 100 lines to cover, coverage bằng 0% và đó là một phép đo thật.

Nếu không có report, không biết có bao nhiêu dòng đủ điều kiện hoặc test có chạy hay không. Khi đó coverage là Missing hoặc Unknown, không phải 0%.

Tương tự:
- Không có issue trong một analysis hoàn chỉnh có thể là số issue bằng 0.
- Không có issue report vì scanner không chạy là dữ liệu thiếu.
- Không có duplicated line trong một phép đo hợp lệ có thể là 0.
- Không có duplication metric vì source scope rỗng hoặc analyzer lỗi không tự động có nghĩa duplication bằng 0.

### 1.2. Gate xanh với dữ liệu thiếu tạo ra cảm giác an toàn giả

Một số script hoặc tích hợp có thể bỏ qua report khi file không tồn tại, rồi vẫn kết thúc với exit code 0. Một số pipeline đánh dấu metric không có giá trị thành N/A mà không kiểm tra lý do. Một số hệ thống giữ lại giá trị analysis trước đó nếu lần chạy mới chưa công bố metric.

Các tình huống này có thể làm Quality Gate Passed dù điều kiện bắt buộc chưa từng được kiểm tra. Đây là lỗi của quy trình dữ liệu, không phải bằng chứng mã nguồn đạt chất lượng.

### 1.3. Dữ liệu đầy đủ nhưng giá trị không đạt vẫn là kết quả hợp lệ

Không nên dùng bước kiểm tra completeness để che một metric thấp. Nếu report hợp lệ cho thấy:
- Coverage dưới ngưỡng.
- Duplication vượt ngưỡng.
- Có issue nghiêm trọng mới.
- Complexity violation vượt policy.

Thì dữ liệu đã sẵn sàng và Quality Gate cần trả kết quả Failed theo policy. Completeness check chỉ xác nhận dữ liệu đủ để ra quyết định; nó không thay đổi kết quả chất lượng.

## 2. Các chiều cần xác minh của dữ liệu đầu vào

Một đầu vào không thể được coi là hợp lệ chỉ vì file tồn tại. Cần xem xét nhiều chiều.

| Chiều kiểm tra | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| Presence | Đầu vào có tồn tại không? | Coverage XML được publish |
| Completeness | Có đủ thành phần bắt buộc không? | Đủ module và test suite cần thiết |
| Format validity | Có đọc được đúng định dạng không? | XML parse được và đúng schema mong đợi |
| Semantic validity | Giá trị có ý nghĩa không? | Denominator lớn hơn 0 khi yêu cầu tính tỷ lệ |
| Scope validity | Đúng project, module, branch và source scope không? | Danh sách module và exclusions |
| Revision integrity | Có thuộc đúng commit không? | Commit SHA trong pipeline manifest |
| Freshness | Có phải dữ liệu của lần chạy hiện tại không? | Pipeline run ID và timestamp |
| Consistency | Các đầu vào có khớp nhau không? | Source, class files và report cùng revision |
| Provenance | Biết ai/công cụ nào tạo dữ liệu không? | Scanner version, task ID, build ID |
| Policy compatibility | Dữ liệu được tạo theo đúng policy không? | Quality profile và baseline version |

### 2.1. Presence: có file chưa đủ

File report có thể:
- Không tồn tại.
- Có tồn tại nhưng kích thước bằng 0.
- Chỉ chứa phần header.
- Có cấu trúc hợp lệ nhưng không có test case.
- Được tải từ một pipeline run khác.
- Được ghi đè bởi artifact cũ.

Vì vậy, presence chỉ là bước đầu. Sau khi xác nhận file có mặt, cần parse và kiểm tra nội dung theo hợp đồng.

### 2.2. Completeness: đủ tất cả thành phần cần thiết

Một dự án multi-module có thể cần coverage report từ nhiều module. Nếu ba trong bốn module có report, dữ liệu tổng hợp chưa đầy đủ dù một report aggregate có thể vẫn được tạo.

Cần có danh sách module hoặc component bắt buộc và đối chiếu từng thành phần. Không nên chỉ kiểm tra một file tổng mà không xác minh các module nguồn đã được đưa vào.

### 2.3. Semantic validity: dữ liệu có ý nghĩa không?

Một report có thể parse thành công nhưng vẫn không thể dùng:
- Test report có 0 test được phát hiện dù dự án yêu cầu unit test.
- Coverage report có denominator bằng 0 trong khi module có source đủ điều kiện.
- Metric trả null hoặc không có counter bắt buộc.
- Report chỉ chứa dữ liệu của generated code.
- Source mapping trỏ đến file không thuộc project.

Semantic validation cần hiểu mục đích và loại project, không chỉ xác thực cú pháp.

### 2.4. Freshness và provenance

Một report hợp lệ của tuần trước vẫn không phải bằng chứng cho commit hôm nay. Cần xác nhận thời điểm tạo, pipeline run, revision và analysis task.

Một dữ liệu có provenance rõ giúp truy vết:
- Ai hoặc công cụ nào tạo?
- Từ project và commit nào?
- Theo cấu hình và phiên bản nào?
- Được tạo ở pipeline run nào?
- Có bị thay đổi sau khi tạo không?

## 3. Xác định danh sách đầu vào bắt buộc

Trước khi triển khai Quality Gate, nhóm cần lập data contract: danh sách dữ liệu mà gate cần và điều kiện để chấp nhận từng nguồn.

### 3.1. Đầu vào nhận diện project và revision

Tối thiểu cần xác định:
- Project/repository key.
- Branch hoặc PR identifier.
- Head commit SHA.
- Target branch và merge base nếu đánh giá PR.
- Pipeline run ID.
- Analysis task ID.
- Source scope và module list.
- Baseline/New Code definition.

Nếu thiếu project key hoặc commit SHA, pipeline không thể chứng minh metric thuộc đúng mục tiêu. Không nên suy ra revision chỉ từ tên artifact.

### 3.2. Đầu vào cho coverage

Coverage thường cần:
- Test execution report hoặc summary theo policy.
- Coverage XML report.
- Source files.
- Class files tương ứng.
- Danh sách module và source set.
- Execution data được tạo từ test run.
- Metadata về exclusions và test suite.

Nếu công cụ chỉ nhập coverage XML, report vẫn cần được kiểm tra nguồn gốc và scope trước khi scanner sử dụng.

### 3.3. Đầu vào cho duplication

Duplication thường được tính từ source analysis thay vì một test report riêng. Cần xác minh:
- Scanner đã phân tích đúng source scope.
- Ngôn ngữ và file extensions được nhận diện.
- Exclusions có hiệu lực đúng như policy.
- Analysis đã hoàn tất.
- Metric duplication được công bố cho phạm vi cần đánh giá.

Nếu metric không được nền tảng hỗ trợ cho loại project hoặc scope, cần đánh dấu N/A theo chính sách; không tự điền 0.

### 3.4. Đầu vào cho complexity

Cần xác minh:
- Analyzer đã chạy cho ngôn ngữ tương ứng.
- Rule/profile version được áp dụng.
- Metric được định nghĩa ở cấp hàm, class hay module.
- Analysis có dữ liệu cho tất cả module bắt buộc.
- Không có lỗi parser hoặc file bị bỏ qua ngoài dự kiến.

Không nên so sánh complexity nếu hai lần phân tích dùng metric hoặc analyzer version khác nhau mà không ghi chú.

### 3.5. Đầu vào cho issue và security findings

Nếu gate kiểm tra issue:
- Scanner phải hoàn tất.
- Issue set phải thuộc đúng analysis.
- Severity và category phải được phân loại.
- Finding ID và trạng thái phải có thể truy vết.
- Các ngoại lệ hoặc accepted risk phải có trạng thái và phạm vi rõ.
- Không lấy danh sách issue từ lần phân tích cũ.

### 3.6. Ma trận đầu vào ví dụ

| Đầu vào | Bắt buộc khi nào? | Điều kiện hợp lệ |
|---|---|---|
| Project và commit metadata | Mọi analysis | Khớp PR head hoặc merge candidate |
| Source scope | Mọi analysis | Có danh sách include/exclude và module |
| Test result | Khi policy yêu cầu test | Report parse được, suite bắt buộc đã chạy |
| Coverage XML | Khi gate có điều kiện coverage | Report hợp lệ, đúng revision và scope |
| Static analysis result | Khi gate kiểm tra issue | Analysis hoàn tất, issue set hiện tại |
| Duplication metric | Khi gate có điều kiện duplication | Metric được tính trên source scope hợp lệ |
| Complexity metric | Khi gate có điều kiện complexity | Analyzer hoàn tất và metric có định nghĩa |
| Baseline | Khi đánh giá New Code | Mốc hợp lệ và khớp branch/PR policy |
| Quality profile version | Mọi policy-based analysis | Biết rule set được áp dụng |
| Analysis task status | Khi scanner xử lý bất đồng bộ | Trạng thái hoàn tất cuối cùng |

Không phải project nào cũng cần mọi đầu vào. Tính bắt buộc cần được xác định theo loại project và policy. Tuy nhiên, khi một điều kiện gate được bật, đầu vào cần để đánh giá điều kiện đó phải trở thành bắt buộc.

## 4. Mô hình trạng thái dữ liệu

Một data contract nên có trạng thái rõ ràng. Không nên chỉ dùng một boolean như valid/invalid vì sẽ khó phân biệt nguyên nhân.

| Trạng thái | Ý nghĩa | Có thể đánh giá gate? |
|---|---|---|
| Measured | Dữ liệu đầy đủ, hợp lệ và có giá trị đo | Có |
| Measured zero | Phép đo hợp lệ có giá trị bằng 0 | Có |
| Missing | Không có đầu vào bắt buộc | Không |
| Invalid | Có dữ liệu nhưng sai định dạng hoặc không hợp lệ | Không |
| Partial | Chỉ có một phần module/suite/phạm vi bắt buộc | Không, trừ khi policy cho phép |
| Pending | Phân tích hoặc report generation chưa hoàn tất | Chưa |
| Stale | Dữ liệu thuộc run hoặc revision cũ | Không |
| Inconsistent | Các nguồn mâu thuẫn hoặc không cùng revision | Không |
| Not applicable | Metric thực sự không áp dụng theo policy | Có điều kiện |
| Error | Không thể lấy hoặc xử lý dữ liệu do lỗi công cụ/hạ tầng | Không |

### 4.1. Measured zero

Measured zero là kết quả có giá trị 0 với bằng chứng hợp lệ.

Ví dụ:
- 0 issue mới trong một analysis hoàn tất.
- 0 duplicated lines trong một source scope có dữ liệu.
- 0 covered lines trên một denominator hợp lệ lớn hơn 0.
- 0 complexity violations trong một analysis hoàn tất.

Measured zero có thể đạt hoặc không đạt tùy metric và ngưỡng. Ví dụ, 0 issue mới thường là kết quả tốt; coverage 0% thường không đạt.

### 4.2. Missing

Missing có nghĩa đầu vào cần thiết chưa được tạo, publish, tải hoặc tìm thấy. Không được thay Missing bằng 0.

Ví dụ:
- Không có coverage XML.
- Không có test report.
- Không có analysis task ID.
- Không có metric bắt buộc trong response.
- Không có dữ liệu cho một module được yêu cầu.

### 4.3. Partial

Partial đặc biệt quan trọng trong multi-module. Một số module có report nhưng một số module chưa có. Nếu policy đánh giá toàn project, partial không đủ để đưa ra quyết định tổng thể.

Nếu policy cho phép một số module N/A, cần có danh sách và lý do rõ ràng. Không được tự coi module thiếu report là không áp dụng.

### 4.4. Not applicable

N/A cần được xác minh bằng metadata hoặc quy tắc project. Ví dụ, repository chỉ chứa tài liệu có thể không áp dụng coverage. Tuy nhiên, một service Java có source code nhưng không có coverage report không thể tự động được coi là N/A.

Mỗi N/A nên ghi:
- Metric nào không áp dụng.
- Scope nào.
- Lý do.
- Policy hoặc người phê duyệt.
- Thời điểm xem lại nếu bối cảnh có thể thay đổi.

## 5. Kiểm tra report theo cấu trúc và nội dung

### 5.1. Kiểm tra sự tồn tại và kích thước

Đối với artifact bắt buộc:
- Xác nhận đường dẫn đúng.
- Xác nhận file tồn tại.
- Kiểm tra file không rỗng.
- Kiểm tra artifact thuộc đúng pipeline run.
- Kiểm tra file được tải xuống từ đúng job.

Kích thước lớn hơn 0 vẫn chưa đủ; cần parse nội dung.

### 5.2. Kiểm tra cú pháp

Tùy định dạng:
- XML phải parse được.
- JSON phải parse được.
- CSV phải có header và số cột nhất quán.
- HTML report cần có các thành phần chính nếu được dùng để kiểm tra.
- Manifest phải có các trường bắt buộc.

Nếu report bị cắt giữa chừng hoặc malformed, trạng thái là Invalid.

### 5.3. Kiểm tra semantic

Ví dụ với JUnit XML:
- Có test suite mong đợi không?
- Có test case không?
- Số test được phát hiện có bất thường không?
- Có test bị skip ngoài chính sách không?
- Test report có cùng commit với coverage report không?

Ví dụ với JaCoCo XML:
- Có package/class phù hợp không?
- Có counter cần thiết không?
- Tổng covered và missed có hợp lý không?
- Có source/class mapping đúng không?
- Report có được tạo từ execution data của run hiện tại không?

### 5.4. Kiểm tra số lượng mong đợi

Có thể định nghĩa kỳ vọng theo loại project:
- Backend service cần ít nhất một test suite hoặc một số module cụ thể.
- Multi-module project cần report cho tất cả module có source đủ điều kiện.
- Một module không có test có thể cần lý do và policy riêng.
- Scanner cần tạo analysis task cho đúng project.

Không nên dùng một ngưỡng số lượng test chung cho mọi repository. Hãy xác định kỳ vọng theo cấu trúc project và lịch sử.

## 6. Xác minh metric và mẫu số

Một metric tỷ lệ cần cả tử số và mẫu số. Chỉ có phần trăm mà không có scope và denominator có thể che giấu vấn đề.

### 6.1. Coverage

Coverage có thể tính từ covered items và total eligible items:

\[
\text{Coverage} =
\frac{\text{Covered items}}
{\text{Eligible items}}
\times 100\%
\]

Nếu eligible items bằng 0, phép chia không xác định. Không nên tự gán 0% hoặc 100%. Cần xác định đó là N/A hợp lệ hay dữ liệu sai scope.

Ví dụ:
- Covered = 0, eligible = 100 → Measured 0%.
- Covered = 80, eligible = 100 → Measured 80%.
- Covered = 0, eligible = 0 → không có tỷ lệ có ý nghĩa; cần xem N/A hoặc Invalid.
- Không có report → Missing.

### 6.2. Duplication

Duplication density thường phụ thuộc duplicated lines và eligible lines:

\[
\text{Duplication density} =
\frac{\text{Duplicated lines}}
{\text{Eligible lines}}
\times 100\%
\]

Nếu eligible lines bằng 0, không thể kết luận density bằng 0. Cần kiểm tra source scope có thực sự không có mã đủ điều kiện hay scanner đã bỏ sót source.

### 6.3. Complexity

Complexity không phải lúc nào cũng là tỷ lệ. Có thể là:
- Số hàm vượt ngưỡng.
- Complexity của từng hàm.
- Tổng hoặc phân bố complexity theo module.
- Finding count từ rule.

Cần xác minh đơn vị, scope và định nghĩa. Nếu metric không có trong analysis response, trạng thái là Missing/Not supported tùy hợp đồng, không tự điền 0.

### 6.4. Issue count

Issue count bằng 0 chỉ có ý nghĩa nếu:
- Scanner hoàn tất.
- Rule profile được áp dụng.
- Source scope hợp lệ.
- Không có lỗi parser hoặc file bị bỏ qua ngoài dự kiến.
- Issue query thuộc analysis hiện tại.

Nếu scanner không chạy, số issue không phải 0 mà là Missing.

## 7. Xác minh scope và source exclusions

Một report có thể hợp lệ về cú pháp nhưng bao phủ sai phần mã.

Cần kiểm tra:
- Source include patterns.
- Exclusions.
- Test source scope.
- Generated code.
- Vendor hoặc third-party code.
- Module list.
- Ngôn ngữ được scanner nhận diện.
- File bị bỏ qua do parser hoặc cấu hình.

### 7.1. Scope rỗng

Nếu scanner báo 0 source files, cần xác minh:
- Repository có thực sự không chứa source không?
- Checkout có đúng thư mục không?
- Include pattern có sai không?
- Exclusion có quá rộng không?
- Scanner có nhận diện ngôn ngữ không?
- Submodule hoặc generated source có được checkout không?

Chỉ khi project type và policy xác nhận không có mã phù hợp, scope rỗng mới có thể là N/A.

### 7.2. Exclusion thay đổi mẫu số

Nếu coverage tăng từ 65% lên 90% sau khi loại một package khỏi scope, điều đó có thể là thay đổi cách đo chứ không phải test cải thiện.

Báo cáo cần lưu:
- Scope trước và sau.
- Exclusion patterns.
- Số dòng bị loại.
- Lý do.
- Người phê duyệt.
- Ngày hiệu lực.

Không so sánh trend nếu scope khác nhau mà không chú thích.

### 7.3. Module bị bỏ sót

Trong multi-module, cần đối chiếu danh sách module dự kiến với module thực tế trong report. Nếu một module không xuất hiện, kiểm tra:
- Build có chạy module đó không?
- Test task có được gọi không?
- Artifact có được publish không?
- Scanner có phân tích module không?
- Module có được đánh dấu N/A hợp lệ không?

Không dùng report tổng hợp thiếu module để đánh giá gate toàn project.

## 8. Kiểm tra tính nhất quán của revision và nguồn gốc

Dữ liệu đầu vào phải gắn với cùng một đối tượng phân tích.

### 8.1. Các định danh cần đối chiếu

Một manifest có thể lưu:

~~~yaml
analysis_input:
  project_key: checkout-service
  branch: feature/refund
  commit_sha: "a81f2c7"
  target_branch: main
  pipeline_run_id: "ci-4821"
  analysis_task_id: "analysis-913"
  source_scope_version: "scope-v4"
  quality_profile_version: "backend-profile-12"
  baseline: "main-merge-base"
  artifacts:
    test_report:
      path: reports/tests.xml
      run_id: "ci-4821"
      state: valid
    coverage_report:
      path: reports/jacoco.xml
      run_id: "ci-4821"
      commit_sha: "a81f2c7"
      state: valid
~~~

Đây là mẫu khái niệm. Tên trường và nơi lưu tùy CI platform. Không lưu token hoặc secret trong manifest.

### 8.2. Source, class files và coverage report phải cùng revision

Với JaCoCo, execution data, class files và source files cần tương ứng. Nếu test chạy trên commit A nhưng report dùng class files của commit B, coverage có thể sai hoặc bị bỏ qua.

Tương tự, scanner cần phân tích source của cùng commit mà report đại diện. Trong CI nhiều job, hãy truyền artifact theo pipeline run ID và commit SHA, không tải report mới nhất của branch.

### 8.3. Analysis task phải thuộc đúng project và commit

Scanner có thể trả task ID sau khi gửi dữ liệu. Pipeline cần lưu task ID và chờ đúng task hoàn tất. Không được đọc gate status từ task cũ hoặc từ project key khác.

Khi nhận kết quả:
- Project key phải khớp.
- Branch/PR phải khớp.
- Commit SHA phải khớp.
- Analysis task ID phải khớp.
- Thời điểm analysis phải thuộc run hiện tại.
- Gate result phải thuộc analysis đó.

### 8.4. Policy version cũng là một phần provenance

Cùng một source revision có thể có kết quả gate khác nếu quality profile, rule parameters, exclusions hoặc gate conditions thay đổi.

Lưu hoặc tham chiếu:
- Scanner version.
- Analyzer/plugin versions.
- Quality profile.
- Quality gate configuration.
- Baseline definition.
- Source exclusions.
- Build tool và JDK.

Không nhất thiết phải snapshot mọi cấu hình trong một file, nhưng phải có cách truy vết phiên bản đã áp dụng.

## 9. Kiểm tra độ mới và dữ liệu stale

Stale data là dữ liệu hợp lệ nhưng cũ so với revision hoặc lần chạy đang cần đánh giá.

### 9.1. Các dấu hiệu stale

- Report timestamp trước commit hiện tại.
- Artifact được tải từ pipeline run cũ.
- Analysis task ID thuộc một run trước.
- Check status gắn với commit cũ.
- Branch đã nhận thêm commit sau analysis.
- Quality profile đã đổi sau khi report được tạo.
- Baseline đã thay đổi nhưng report chưa được chạy lại.

### 9.2. Dùng freshness policy

Có thể xác định:
- Artifact phải được tạo trong cùng pipeline run.
- Report phải gắn với commit SHA hiện tại.
- Analysis phải bắt đầu sau khi checkout revision.
- Gate result phải được trả sau khi task của revision đó hoàn tất.
- Nếu branch head thay đổi, kết quả cũ được xem là stale.

Không nên chỉ dùng timestamp gần nhất để chọn report. Commit SHA và run ID là định danh quan trọng hơn thời gian.

### 9.3. Khi nào có thể tái sử dụng artifact?

Có thể tái sử dụng build artifact hoặc dependency cache nếu:
- Nội dung được xác định bằng commit và input hash.
- Cache key bao gồm các yếu tố ảnh hưởng.
- Artifact provenance được kiểm tra.
- Việc tái sử dụng không làm thay đổi kết quả đo.

Coverage report thường gắn với test execution và class files cụ thể; không nên tái sử dụng từ revision khác chỉ vì branch name giống nhau.

## 10. Thiết kế bước Data Readiness trước gate

Nên có một bước rõ ràng trước Quality Gate, có thể gọi là data readiness hoặc evidence validation. Bước này không tự đánh giá metric có đạt ngưỡng hay không; nó xác nhận các đầu vào đủ điều kiện được đưa vào gate.

### 10.1. Trình tự xác minh

1. Đọc pipeline context: project, branch, commit, run ID.
2. Xác nhận source scope và module list.
3. Kiểm tra required artifacts có được publish.
4. Parse report và xác minh semantic.
5. Đối chiếu revision, run ID và provenance.
6. Xác nhận analysis task hoàn tất.
7. Xác minh metric bắt buộc có mặt và có trạng thái hợp lệ.
8. Xác nhận baseline và policy version.
9. Tạo readiness result.
10. Chỉ khi readiness Passed mới gọi bước đánh giá Quality Gate.

~~~mermaid
flowchart TD
    A["Build / test / scan hoàn tất"] --> B["Thu thập pipeline metadata"]
    B --> C["Kiểm tra artifact bắt buộc"]
    C --> D{"Đủ file và report?"}
    D -->|Không| M["Missing / Partial"]
    D -->|Có| E["Parse và kiểm tra semantic"]
    E --> F{"Dữ liệu hợp lệ?"}
    F -->|Không| N["Invalid / Inconsistent"]
    F -->|Có| G["Đối chiếu project, commit, scope và baseline"]
    G --> H{"Đúng revision và phạm vi?"}
    H -->|Không| N
    H -->|Có| I["Chờ analysis hoàn tất"]
    I --> J{"Metric bắt buộc sẵn sàng?"}
    J -->|Chưa| K["Pending / Error"]
    J -->|Có| L["Data Readiness Passed"]
    L --> O["Đánh giá Quality Gate"]
~~~

### 10.2. Readiness result và Quality Gate result cần riêng biệt

Có thể công bố hai kết quả:
- Data Readiness: Passed, Missing, Invalid, Pending hoặc Error.
- Quality Gate: Passed hoặc Failed sau khi dữ liệu sẵn sàng.

Nếu readiness chưa Passed, Quality Gate nên ở trạng thái Not evaluated hoặc Pending, không được tự động Passed.

### 10.3. Fail closed cho đầu vào bắt buộc

Fail closed nghĩa là khi không thể xác minh đầu vào bắt buộc, pipeline không cho qua như thể kiểm soát đã đạt. Đây là lựa chọn phù hợp với required checks, coverage bắt buộc hoặc security analysis bắt buộc.

Tuy nhiên, cần phân biệt:
- Dữ liệu thiếu do lỗi pipeline.
- Dữ liệu chưa sẵn sàng do analysis Pending.
- Metric thực sự không áp dụng.
- Metric hợp lệ nhưng không đạt.

Thông báo và hành động tiếp theo cần khác nhau cho từng trường hợp.

## 11. Xử lý dữ liệu thiếu, sai và chưa hoàn tất

### 11.1. Missing report

Ví dụ coverage XML không tồn tại:
1. Kiểm tra test task đã chạy chưa.
2. Kiểm tra JaCoCo agent đã được nạp chưa.
3. Kiểm tra report task có trong Gradle task graph hoặc Maven lifecycle không.
4. Kiểm tra output path.
5. Kiểm tra artifact publish/download.
6. Chạy lại đúng revision sau khi sửa.

Không đổi Missing thành 0% hoặc N/A để tiếp tục gate.

### 11.2. Report rỗng

Report có kích thước 0 hoặc không có package/class:
- Kiểm tra test có được phát hiện không.
- Kiểm tra source scope.
- Kiểm tra execution data.
- Kiểm tra class files.
- Kiểm tra filter hoặc exclusions.
- Kiểm tra module có thực sự có code đủ điều kiện không.

Nếu project có code nhưng report rỗng, thường là Invalid hoặc Partial cho đến khi có giải thích.

### 11.3. Report parse được nhưng thiếu module

So sánh module list mong đợi với report. Nếu một module bắt buộc không có:
- Kiểm tra build graph.
- Kiểm tra module có test task riêng không.
- Kiểm tra report aggregation.
- Kiểm tra scanner source scope.
- Kiểm tra exclusion.

Không đánh giá project gate trên report partial nếu policy yêu cầu toàn bộ module.

### 11.4. Analysis Pending

Nếu server đang xử lý:
- Lưu analysis task ID.
- Chờ theo timeout và polling policy.
- Không đọc metric từ analysis cũ.
- Khi task Completed, xác minh project và commit rồi đọc metric.
- Nếu timeout hoặc task Error, báo trạng thái tương ứng.

### 11.5. Metric null hoặc không có trong response

Null có thể biểu thị:
- Metric không được tính.
- Metric không áp dụng.
- Dữ liệu chưa được tạo.
- API không trả trường đó.
- Lỗi phân tích.

Cần dựa vào contract của nền tảng và project metadata. Không tự chuyển null thành 0. Nếu metric là required mà không có giải thích N/A, readiness phải là Missing hoặc Invalid.

### 11.6. Giá trị bất thường

Một metric có thể nằm ngoài kỳ vọng do:
- Denominator bằng 0.
- Exclusion quá rộng.
- Source scope thay đổi.
- Report trộn revision.
- Analyzer nâng cấp.
- Dữ liệu bị lặp hoặc thiếu.
- Import report lỗi.

Có thể đặt sanity checks, ví dụ tỷ lệ phải nằm trong khoảng hợp lệ, covered không lớn hơn eligible, duplicated lines không âm, số module phân tích phù hợp với manifest. Sanity checks không thay thế hiểu biết nghiệp vụ nhưng giúp phát hiện lỗi rõ ràng.

## 12. Ví dụ data contract và readiness validation

Một data contract mô tả đầu vào cần có, điều kiện chấp nhận và cách xử lý nếu thiếu.

~~~yaml
quality_gate_input_contract:
  project: checkout-service
  revision:
    commit_sha: required
    branch: required
    pipeline_run_id: required
  scope:
    source_modules:
      required:
        - checkout-domain
        - checkout-application
        - checkout-api
    exclusions_version: required
  baseline:
    new_code_reference: required
  evidence:
    test_report:
      required: true
      validation:
        - parseable
        - expected_suites_present
        - revision_matches
    coverage_xml:
      required: true
      validation:
        - parseable
        - counters_present
        - class_and_source_scope_matches
        - revision_matches
    analysis:
      required: true
      validation:
        - task_completed
        - project_matches
        - commit_matches
        - metrics_published
  policy:
    quality_profile_version: required
    quality_gate_version: required
~~~

Đây là ví dụ khái niệm, không phải schema cố định của một CI platform. Cần điều chỉnh theo metric thực sự được gate sử dụng.

### 12.1. Kết quả readiness minh họa

~~~json
{
  "project": "checkout-service",
  "commit_sha": "a81f2c7",
  "pipeline_run_id": "ci-4821",
  "readiness": "passed",
  "inputs": {
    "test_report": "measured",
    "coverage_xml": "measured",
    "analysis_task": "completed",
    "baseline": "valid",
    "source_scope": "complete"
  },
  "quality_gate": "ready_for_evaluation"
}
~~~

Nếu coverage report thiếu, readiness phải là Missing. Nếu analysis task đang chạy, readiness là Pending. Nếu report thuộc commit khác, readiness là Invalid hoặc Inconsistent. Không nên ghi readiness Passed khi còn required input chưa xác minh.

## 13. Ví dụ xuyên suốt: Quality Gate cho PR hoàn tiền

Một PR bổ sung luồng hoàn tiền cho checkout service. Policy yêu cầu:
- Build thành công.
- Unit test report hợp lệ.
- Coverage XML hợp lệ.
- Static analysis hoàn tất.
- New Code coverage đạt tối thiểu 80%.
- Không có issue nghiêm trọng mới.

### 13.1. Trường hợp A: dữ liệu đầy đủ và gate đạt

Pipeline xác nhận:
- Project và commit khớp.
- Ba module bắt buộc có source analysis.
- Test report parse được và có các suite cần thiết.
- Coverage XML thuộc đúng run.
- Analysis task Completed.
- New Code coverage được đo là 88%.
- Issue nghiêm trọng mới bằng 0 trong analysis hoàn tất.

Data Readiness Passed. Quality Gate được đánh giá và trả Passed.

### 13.2. Trường hợp B: coverage report bị thiếu

Build và test job kết thúc thành công nhưng coverage XML không được publish. Scanner vẫn phân tích source và có thể trả analysis Completed, nhưng coverage metric không có.

Kết quả:
- Test execution: Passed.
- Coverage input: Missing.
- Analysis: Completed nhưng thiếu required metric.
- Data Readiness: Missing.
- Quality Gate: Not evaluated.

Hành động là điều tra JaCoCo task hoặc artifact transfer, sau đó chạy lại trên đúng commit. Không được gán coverage 0 hoặc dùng coverage của commit trước.

### 13.3. Trường hợp C: coverage đo được bằng 0%

Coverage XML hợp lệ, source scope có 240 dòng đủ điều kiện và 0 dòng được test thực thi.

Kết quả:
- Coverage: Measured 0%.
- Data Readiness: Passed.
- Quality Gate: Failed vì 0% thấp hơn ngưỡng 80%.

Đây là một lần đo thật và gate phải phản ánh kết quả không đạt.

### 13.4. Trường hợp D: một module bị thiếu report

Checkout service có ba module bắt buộc. Hai module có coverage report, module thứ ba không có report. Report tổng hợp chỉ chứa hai module.

Kết quả:
- Coverage: Partial.
- Data Readiness: Partial/Failed theo policy.
- Quality Gate tổng project: Not evaluated.

Cần khôi phục report của module còn thiếu hoặc xác minh module đó N/A theo policy. Không dùng tỷ lệ của hai module để đại diện toàn project.

### 13.5. Trường hợp E: report thuộc commit cũ

Coverage report được tải từ artifact của pipeline run trước. Nội dung XML parse được và có số liệu hợp lý, nhưng commit SHA không khớp PR head.

Kết quả:
- Report format: Valid.
- Revision integrity: Invalid.
- Data Readiness: Invalid/Stale.
- Quality Gate: Not evaluated.

Cần tải artifact đúng run hoặc tạo report mới. Tính hợp lệ về cú pháp không bù được sai lệch revision.

## 14. Thông báo trạng thái và hành động tiếp theo

Developer cần biết pipeline đang thiếu dữ liệu hay mã không đạt chất lượng.

| Tình huống | Trạng thái nên hiển thị | Hành động |
|---|---|---|
| Report bắt buộc không tồn tại | Missing | Kiểm tra job tạo và publish report |
| XML sai cú pháp | Invalid | Sửa bước tạo report |
| Report thuộc commit cũ | Stale/Invalid | Tạo report đúng revision |
| Một module thiếu report | Partial | Bổ sung module hoặc xác minh N/A |
| Analysis server đang xử lý | Pending | Chờ task hiện tại |
| Coverage đo được dưới ngưỡng | Quality Gate Failed | Bổ sung test |
| Coverage đo được bằng 0 với denominator hợp lệ | Quality Gate Failed | Điều tra test scope và bổ sung test |
| Metric không áp dụng có xác minh | Not applicable | Ghi lý do và tiếp tục theo policy |
| Scanner hoặc server lỗi | Error | Retry có giới hạn hoặc điều tra hạ tầng |

Thông báo nên có:
- Project và commit.
- Pipeline run ID.
- Tên artifact hoặc metric.
- Trạng thái readiness.
- Nguyên nhân cụ thể.
- Liên kết log/report.
- Bước cần thực hiện tiếp theo.

Tránh thông báo chung chung như “Quality Gate failed” khi thực tế gate chưa được đánh giá do thiếu report.

## 15. Kiểm soát retry và tránh dùng dữ liệu cũ

Retry có thể khôi phục một lỗi tạm thời nhưng cũng có thể tạo dữ liệu trộn nếu pipeline không gắn định danh.

### 15.1. Retry theo nguyên nhân

- Lỗi network khi tải artifact: retry thao tác tải có giới hạn.
- Report generation thất bại: sửa hoặc chạy lại task tạo report.
- Analysis Pending: tiếp tục chờ task hiện tại.
- Analysis Error: xử lý nguyên nhân rồi submit analysis mới.
- Report sai revision: tạo lại report từ đúng commit.
- Metric thấp: không retry để hy vọng kết quả khác; cần thay đổi mã hoặc test.

### 15.2. Mỗi lần chạy cần định danh

Lưu pipeline run ID, attempt number, commit SHA và analysis task ID. Khi retry:
- Xác định artifact nào được tái sử dụng.
- Xác định artifact nào phải tạo lại.
- Không chọn artifact latest một cách mơ hồ.
- Không để task cũ ghi đè kết quả mới.
- Chỉ đánh giá gate trên bộ dữ liệu đã được xác minh cùng revision.

### 15.3. Không retry vô hạn để biến lỗi thành xanh

Retry có thể hữu ích cho lỗi tạm thời, nhưng không được dùng để lặp lại đến khi một lần ngẫu nhiên Passed rồi bỏ qua các lần thất bại. Cần ghi nhận retry count, nguyên nhân và kết quả cuối cùng. Flaky tests hoặc scanner không ổn định cần được xử lý như vấn đề reliability riêng.

## 16. Những anti-pattern thường gặp

1. **Coi thiếu report là 0:** biến dữ liệu chưa đo thành một phép đo giả.
2. **Coi null là N/A:** bỏ qua việc xác minh nguyên nhân metric không có.
3. **Chỉ kiểm tra file tồn tại:** không parse hoặc kiểm tra nội dung.
4. **Không xác minh denominator:** tỷ lệ có thể vô nghĩa khi scope rỗng.
5. **Đánh giá gate trước khi analysis hoàn tất:** có thể đọc metric cũ hoặc thiếu.
6. **Dùng artifact latest của branch:** có thể lấy dữ liệu của commit khác.
7. **Không kiểm tra module completeness:** report aggregate thiếu thành phần.
8. **Không ghi exclusions:** metric thay đổi nhưng không giải thích được.
9. **Coi scanner exit code 0 là đủ:** scanner có thể không nhập report coverage.
10. **Gộp partial report:** tạo số liệu tổng không đại diện toàn project.
11. **Retry không giới hạn:** che giấu lỗi dữ liệu hoặc hạ tầng.
12. **Dùng một boolean readiness:** không phân biệt Missing, Invalid, Pending và Error.
13. **Cho gate Passed khi metric required không có:** tạo false confidence.
14. **Dùng số liệu cũ khi revision mới chưa có kết quả:** vi phạm tính toàn vẹn.
15. **Không lưu provenance:** không thể tái hiện quyết định sau này.

## 17. Checklist kiểm tra dữ liệu trước Quality Gate

Trước khi đánh giá gate, hãy kiểm tra:

- [ ] Project/repository key đã xác định đúng.
- [ ] Branch, PR và commit SHA khớp với revision cần đánh giá.
- [ ] Pipeline run ID và analysis task ID thuộc cùng lần chạy.
- [ ] Source scope, module list và exclusions được ghi nhận.
- [ ] Baseline/New Code definition hợp lệ.
- [ ] Quality profile và gate configuration version được xác định.
- [ ] Tất cả artifact bắt buộc đã được publish và tải đúng run.
- [ ] Report parse được và có cấu trúc cần thiết.
- [ ] Test suite bắt buộc đã được phát hiện và chạy.
- [ ] Coverage XML có counter và source mapping hợp lệ.
- [ ] Denominator của metric tỷ lệ có ý nghĩa.
- [ ] Mọi module bắt buộc đều có dữ liệu hoặc N/A được phê duyệt.
- [ ] Duplication và complexity metric có mặt khi gate yêu cầu.
- [ ] Issue set thuộc analysis hiện tại.
- [ ] Không có dữ liệu stale hoặc mâu thuẫn revision.
- [ ] Metric zero được phân biệt với Missing.
- [ ] Null, Partial, Invalid và N/A được xử lý riêng.
- [ ] Analysis server đã hoàn tất.
- [ ] Data Readiness Passed trước khi đánh giá Quality Gate.
- [ ] Quality Gate result được liên kết với đúng analysis và commit.
- [ ] Log, artifact, manifest và quyết định có thể truy vết.

## Kết luận

Quality Gate chỉ đáng tin khi dữ liệu đầu vào đã được xác minh đầy đủ, hợp lệ, nhất quán và thuộc đúng revision. Pipeline cần kiểm tra sự hiện diện, nội dung, semantic, scope, denominator, module completeness, baseline, provenance và freshness của report cùng metric. Measured zero là một phép đo hợp lệ; Missing, Invalid, Partial, Pending, Stale và N/A mang ý nghĩa khác nhau và cần cách xử lý riêng. Nên có bước Data Readiness trước Quality Gate, giữ riêng trạng thái sẵn sàng dữ liệu với kết quả chất lượng, và không dùng artifact cũ hoặc dữ liệu thiếu để tạo kết luận Passed. Khi có data contract rõ, kiểm tra theo từng metric và thông báo nguyên nhân cụ thể, nhóm có thể tin cậy quyết định của gate và điều tra nhanh khi pipeline không có đủ bằng chứng.
