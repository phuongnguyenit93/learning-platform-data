# Giá trị bằng 0, dữ liệu không có và chỉ số không áp dụng

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Khi đọc báo cáo, một điểm dễ gây hiểu nhầm là ba trạng thái trông có vẻ giống nhau: **giá trị bằng 0**, **không có dữ liệu** và **không áp dụng**.

Ba trạng thái này mang ý nghĩa khác nhau. Giá trị 0 là một kết quả đo hợp lệ. Không có dữ liệu nghĩa là hệ thống chưa có đủ bằng chứng để đưa ra kết quả. Không áp dụng nghĩa là chỉ số không có ý nghĩa đối với phạm vi đang xét. Nếu xem tất cả là số 0, nhóm có thể kết luận sai rằng mã không có vấn đề hoặc đã đáp ứng quality gate.

Bài học này giải thích cách phân biệt các trạng thái, cách đọc mẫu số và phạm vi đo, cách điều tra dữ liệu thiếu, và cách thiết kế quality gate để chỉ đưa ra quyết định khi có bằng chứng phù hợp.

## 1. Ba trạng thái cần phân biệt

### 1.1. Giá trị bằng 0 (Zero)

Giá trị 0 cho biết phép đo đã được thực hiện và kết quả thực sự bằng không trong phạm vi đã xác định.

Ví dụ:

- Có 250 dòng mã đủ điều kiện đo duplication và không có dòng nào bị tính là trùng lặp: số dòng trùng lặp bằng 0.
- Scanner hoàn tất, áp dụng rule đang bật và không phát hiện issue thuộc mức Blocker: số issue Blocker bằng 0.
- Có 120 dòng mã có thể thực thi, test chạy qua 0 dòng: line coverage bằng 0%.

Điểm quan trọng là kết quả 0 cần có bằng chứng rằng phép đo đã chạy thành công, phạm vi đo rõ ràng và dữ liệu đầu vào hợp lệ. Một con số 0 không kèm trạng thái phân tích, mẫu số hoặc nguồn dữ liệu có thể gây hiểu nhầm.

### 1.2. Không có dữ liệu (No data / Missing)

Không có dữ liệu nghĩa là hệ thống không thể cung cấp giá trị cho phép đo ở thời điểm hoặc phạm vi đang xem xét.

Một số nguyên nhân thường gặp:

- Pipeline chưa chạy phân tích.
- Scanner chạy thất bại hoặc chưa hoàn tất.
- Báo cáo coverage chưa được tạo.
- Báo cáo đã tạo nhưng không được nhập do sai đường dẫn hoặc định dạng.
- Job phân tích không có quyền truy cập dữ liệu cần thiết.
- Dữ liệu đến từ revision khác nên bị từ chối hoặc không thể liên kết.
- Nền tảng chưa nhận được metric cho nhánh hoặc PR đó.
- Lần phân tích mới đang được xử lý bất đồng bộ.

No data không cho biết chất lượng tốt hay xấu. Nó chỉ cho biết chưa có kết quả đủ tin cậy để kết luận. Ví dụ, coverage hiển thị dấu gạch ngang vì không có báo cáo không có nghĩa coverage bằng 0%.

### 1.3. Không áp dụng (Not applicable / N/A)

N/A nghĩa là chỉ số không có ý nghĩa đối với đối tượng hoặc phạm vi đang xét.

Ví dụ:

- Coverage không áp dụng cho một project chỉ chứa tài liệu hoặc tệp cấu hình không có mã có thể thực thi.
- Một metric chỉ dành cho ngôn ngữ nhất định không áp dụng cho thành phần dùng ngôn ngữ khác.
- Duplication không có mẫu số hợp lệ vì phạm vi phân tích không có tệp hoặc khối mã đủ điều kiện theo quy tắc của công cụ.
- Một chỉ số chỉ dành cho New Code không áp dụng khi báo cáo đang xem một phạm vi không có định nghĩa New Code tương ứng.

N/A là kết luận về tính phù hợp của phép đo, không phải kết quả tốt. Cần nêu lý do và phạm vi khiến chỉ số không áp dụng. Không nên dùng N/A để che giấu một bước phân tích bị lỗi hoặc một báo cáo đáng lẽ phải có nhưng chưa được tạo.

### 1.4. So sánh nhanh

| Trạng thái | Ý nghĩa | Có thể kết luận chất lượng? | Ví dụ |
|---|---|---|---|
| 0 | Đã đo và kết quả thực sự bằng không | Có, trong giới hạn của metric và phạm vi đo | 0 issue Blocker sau phân tích thành công |
| No data | Chưa có giá trị đo đáng tin cậy | Không | Coverage report không được nhập |
| N/A | Metric không phù hợp với phạm vi | Không dùng metric này để đánh giá phạm vi đó | Project chỉ có tài liệu, không có mã thực thi |

Có thể ghi nhớ bằng ba câu hỏi:

1. Phép đo có thực sự chạy và hoàn tất không?
2. Nếu đã chạy, kết quả số học có thực sự bằng 0 không?
3. Metric có ý nghĩa đối với loại mã và phạm vi đang xem không?

Chỉ khi trả lời rõ các câu hỏi này, nhóm mới nên diễn giải con số trong báo cáo.

## 2. Vì sao 0, No data và N/A thường bị nhầm?

Một số dashboard biểu diễn giá trị thiếu bằng dấu gạch ngang, ô trống, null hoặc dòng chữ N/A. Một số báo cáo xuất dữ liệu thiếu thành chuỗi rỗng. Nếu giao diện không phân biệt rõ, người đọc có thể coi ô trống như 0.

Sự nhầm lẫn cũng xuất hiện khi pipeline gộp nhiều bước thành một trạng thái chung. Ví dụ, job test không tạo coverage report nhưng bước scanner vẫn hoàn tất. Dashboard có thể hiển thị các metric phân tích khác, trong khi coverage không có dữ liệu. Người xem cần phân biệt thành công của scanner với việc nhập thành công báo cáo coverage.

Một số nguyên nhân phổ biến:

- **Mẫu số bằng 0:** phép chia không xác định; kết quả không tự động là 0%.
- **Báo cáo rỗng:** tệp tồn tại nhưng không có dữ liệu hợp lệ.
- **Phạm vi bị loại trừ:** scanner không phân tích tệp hoặc thư mục cần đo.
- **Không hỗ trợ:** công cụ không cung cấp metric cho ngôn ngữ hoặc cấu trúc đang dùng.
- **Chưa hoàn tất:** lần phân tích đang chờ xử lý hoặc chưa có kết quả cuối cùng.
- **Lỗi nhập dữ liệu:** báo cáo có nhưng parser không đọc được.
- **Giá trị thực sự bằng 0:** phép đo hoàn tất trên phạm vi hợp lệ và không ghi nhận phần tử nào thuộc metric.

Không nên suy luận từ cách hiển thị đơn thuần. Hãy xem trạng thái lần phân tích, nguồn dữ liệu, phạm vi và thông tin mẫu số nếu metric có mẫu số.

## 3. Đọc số 0 trong từng chỉ số chất lượng

### 3.1. Số lượng issue

Số lượng issue là một metric đếm. Giá trị 0 có thể là kết quả hợp lệ khi scanner hoàn tất, profile áp dụng đúng và không có phát hiện thuộc loại đang xem.

Ví dụ:

| Kết quả | Diễn giải |
|---|---|
| 0 issue Blocker | Không có issue Blocker được phát hiện trong phạm vi và lần phân tích |
| 0 vulnerability mới | Không có vulnerability mới được ghi nhận trong New Code theo cấu hình |
| 0 issue tổng thể | Không có issue được ghi nhận trong toàn bộ phạm vi đã phân tích |
| Trống hoặc null | Không có kết quả đáng tin cậy hoặc metric chưa được cung cấp |

Ngay cả khi issue count bằng 0, vẫn cần kiểm tra:

- Scanner có phân tích đúng source path không?
- Quality profile có bật các rule cần thiết không?
- Ngôn ngữ và tệp có được hỗ trợ không?
- Tệp có bị loại trừ ngoài ý muốn không?
- Lần phân tích có hoàn tất không?
- Có phải đang xem đúng project, branch, commit và New Code scope không?

Nếu profile không có rule phù hợp hoặc scanner bỏ qua toàn bộ mã nguồn, số issue bằng 0 không chứng minh mã không có vấn đề. Nó chỉ phản ánh không có issue được ghi nhận bởi lần phân tích đó.

### 3.2. Coverage

Coverage là tỷ lệ phần mã đủ điều kiện đã được thực thi khi chạy test. Với line coverage, công thức minh họa:

\[
\text{Line Coverage} =
\frac{\text{Số dòng có thể thực thi đã chạy}}
{\text{Tổng số dòng có thể thực thi}}
\times 100\%
\]

Giả sử phạm vi có 120 dòng có thể thực thi:

| Dòng đã chạy | Tổng dòng có thể thực thi | Coverage | Ý nghĩa |
|---:|---:|---:|---|
| 120 | 120 | 100% | Tất cả dòng đủ điều kiện đã được chạy |
| 60 | 120 | 50% | Một nửa số dòng đủ điều kiện đã được chạy |
| 0 | 120 | 0% | Phép đo hợp lệ nhưng test không chạy qua dòng nào |
| Không có báo cáo | 120 dự kiến | No data | Không thể kết luận coverage |
| Không có dòng đủ điều kiện | 0 | N/A hoặc undefined | Không có mẫu số để tính tỷ lệ |

Trường hợp 0/120 khác hoàn toàn trường hợp không có báo cáo. Trường hợp 0/0 cũng không thể được hiểu là 0%; phép chia không xác định. Công cụ có thể hiển thị N/A, dấu gạch ngang hoặc không trả metric, tùy nền tảng.

Khi coverage bằng 0, cần xác nhận test thực sự chạy và báo cáo phản ánh đúng revision. Nếu không có test nào được chạy, đó có thể là kết quả thực tế của phạm vi kiểm thử; nếu báo cáo bị thiếu, đó là vấn đề pipeline.

Coverage cao cũng không chứng minh assertion đúng. Một test có thể chạy qua dòng mã mà không kiểm tra kết quả mong đợi.

### 3.3. Duplication

Duplication đo mức độ trùng lặp trong các khối mã đủ điều kiện theo cách nhận diện của công cụ. Một công thức minh họa:

\[
\text{Duplication Density} =
\frac{\text{Số dòng được tính là trùng lặp}}
{\text{Tổng số dòng đủ điều kiện}}
\times 100\%
\]

Ví dụ, phạm vi có 500 dòng đủ điều kiện và 25 dòng được tính là trùng lặp thì duplication density là 5%.

| Dòng trùng lặp | Tổng dòng đủ điều kiện | Duplication density | Ý nghĩa |
|---:|---:|---:|---|
| 0 | 500 | 0% | Đã đo và không phát hiện dòng trùng lặp theo tiêu chí công cụ |
| 25 | 500 | 5% | Có một phần dòng bị tính là trùng |
| Không có kết quả | 500 dự kiến | No data | Chưa có phép đo hợp lệ |
| Không có dòng đủ điều kiện | 0 | N/A hoặc undefined | Không có mẫu số để tính |

Duplication density bằng 0 không có nghĩa toàn bộ mã được thiết kế tốt. Metric chỉ cho biết công cụ không nhận diện khối trùng theo tiêu chí của nó. Mã vẫn có thể có logic lặp về mặt nghiệp vụ nhưng khác cú pháp, hoặc có vấn đề thiết kế mà phép đo duplication không phản ánh.

### 3.4. Complexity

Complexity có thể được đo theo số lượng đường đi độc lập, độ phức tạp của hàm hoặc mức độ khó hiểu theo cách tính của công cụ. Cần xem rõ metric là tổng, trung bình, phân vị hay giá trị lớn nhất.

Cyclomatic complexity của một hàm thường có giá trị tối thiểu là 1 đối với một hàm có luồng điều khiển đơn giản. Vì vậy, complexity bằng 0 không nên được diễn giải chung là “mã không có độ phức tạp”. Nó có thể biểu thị:

- Không có hàm hoặc phần tử đủ điều kiện trong phạm vi.
- Metric không được tính hoặc không được cung cấp.
- Phạm vi phân tích rỗng.
- Một quy ước riêng của nền tảng hoặc báo cáo.

Với metric complexity, cần kiểm tra loại đo, đơn vị, số phần tử được tính và phạm vi. Nếu không có hàm nào trong scope, giá trị trung bình có thể không xác định; không nên tự gán thành 0.

## 4. Mẫu số và phạm vi đo quyết định cách diễn giải

Nhiều metric là tỷ lệ, nên giá trị tử số không đủ để kết luận. Phải biết mẫu số, đơn vị, phạm vi và quy tắc loại trừ.

Ví dụ, coverage 80% có thể được tính trên 10 dòng hoặc 10.000 dòng. Hai con số giống nhau về tỷ lệ nhưng có độ bao phủ tuyệt đối rất khác. Duplication density 0% trên một tệp nhỏ cũng không tương đương với 0% trên toàn bộ repository.

Khi đọc metric tỷ lệ, cần hỏi:

- Tử số đang đếm gì?
- Mẫu số gồm những phần tử nào?
- Những tệp hoặc dòng nào bị loại trừ?
- Metric tính trên toàn project, branch, PR hay New Code?
- Dữ liệu đến từ cùng commit và cùng lần chạy không?
- Cách tính có thay đổi giữa các phiên bản công cụ không?

### 4.1. Ví dụ coverage có cùng tỷ lệ nhưng phạm vi khác

| Phạm vi | Dòng đã chạy | Dòng đủ điều kiện | Coverage |
|---|---:|---:|---:|
| Thành phần A | 8 | 10 | 80% |
| Thành phần B | 800 | 1.000 | 80% |

Hai phạm vi có cùng coverage nhưng thành phần B có quy mô mã lớn hơn. Nếu mục tiêu là ưu tiên cải thiện, nhóm cần xem thêm số dòng chưa chạy, mức độ rủi ro của các nhánh và vai trò nghiệp vụ.

### 4.2. Scope bị loại trừ

Một số thư mục có thể bị loại khỏi phân tích như mã sinh tự động, thư viện bên thứ ba, mã build hoặc tệp không thuộc phạm vi dự án. Việc loại trừ có thể hợp lý, nhưng phải được cấu hình và ghi nhận rõ.

Nếu loại trừ nhầm thư mục source hoặc test, metric có thể giảm số dòng đủ điều kiện hoặc không còn phản ánh phần mã quan trọng. Khi scope thay đổi, so sánh với lần phân tích trước cần được diễn giải cẩn thận.

### 4.3. New Code và overall code

Metric trên New Code và toàn bộ codebase trả lời hai câu hỏi khác nhau. Coverage 90% trên mã mới không có nghĩa coverage toàn dự án cũng là 90%. Tương tự, duplication bằng 0 trên PR không chứng minh toàn bộ repository không có duplication.

Báo cáo nên nêu rõ scope trong nhãn hoặc metadata. Khi so sánh hai lần đo, phải bảo đảm đang so cùng phạm vi hoặc giải thích rõ khác biệt.

## 5. Các trạng thái dữ liệu thiếu thường gặp

Không phải mọi trường hợp thiếu dữ liệu đều có cùng nguyên nhân. Nên phân loại trước khi điều tra hoặc ra quyết định.

| Trạng thái | Mô tả | Ví dụ | Cách xử lý |
|---|---|---|---|
| Not run | Bước đo chưa được thực thi | Pipeline bỏ qua job coverage | Chạy bước còn thiếu hoặc xác định lý do bỏ qua |
| Running / Pending | Phân tích đang xử lý | Server đang xử lý report bất đồng bộ | Chờ trạng thái cuối cùng theo cơ chế nền tảng |
| Missing input | Thiếu dữ liệu đầu vào | Không có coverage report | Kiểm tra test và bước xuất báo cáo |
| Import error | Có dữ liệu nhưng không đọc được | XML sai định dạng hoặc đường dẫn sai | Sửa định dạng, đường dẫn và quyền truy cập |
| Unsupported | Công cụ không hỗ trợ metric cho loại mã | Metric không có cho ngôn ngữ này | Xác nhận khả năng hỗ trợ và chọn cách đo phù hợp |
| Excluded | Phạm vi bị loại khỏi phân tích | Thư mục source bị cấu hình exclusions | Kiểm tra và sửa scope nếu loại trừ sai |
| Empty scope | Không có phần tử đủ điều kiện đo | Không có dòng thực thi hoặc hàm trong scope | Xem xét N/A/undefined theo định nghĩa metric |
| Stale | Dữ liệu cũ hơn revision đang xem | Coverage report từ commit trước | Tạo lại report trên đúng commit |
| Permission error | Không truy cập được dữ liệu | CI không đọc được artifact | Sửa quyền hoặc cấu hình lưu trữ |
| Analysis failed | Lần phân tích không hoàn tất | Scanner hoặc server gặp lỗi | Điều tra log và chạy lại |

Các nhãn trên là mô hình phân loại để điều tra. Tên trạng thái thực tế tùy công cụ. Không nên tự chuyển mọi trường hợp thành N/A vì điều đó làm mất thông tin về lỗi pipeline.

## 6. Biểu diễn dữ liệu để không mất ý nghĩa

Khi lưu hoặc trao đổi metric giữa các hệ thống, cần giữ riêng giá trị, trạng thái, đơn vị và phạm vi. Chỉ lưu một con số có thể khiến các trạng thái khác nhau bị gộp lại.

Một cấu trúc khái niệm:

~~~yaml
metric:
  name: line_coverage
  value: 0
  state: measured
  unit: percent
  numerator: 0
  denominator: 120
  scope: new_code
  project_key: payment-platform
  branch: feature/refund-flow
  commit_sha: a81f2c7
  analysis_status: completed
  source: reports/coverage.xml
~~~

Trong ví dụ này, value bằng 0 là kết quả đo hợp lệ vì state là measured và mẫu số là 120.

Ví dụ không có dữ liệu:

~~~yaml
metric:
  name: line_coverage
  value: null
  state: missing
  reason: coverage_report_not_found
  scope: new_code
  commit_sha: a81f2c7
  analysis_status: completed
~~~

Ví dụ không áp dụng:

~~~yaml
metric:
  name: line_coverage
  value: null
  state: not_applicable
  reason: no_executable_source_in_scope
  scope: documentation_project
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc. Một số API biểu diễn giá trị thiếu bằng null, trường bị lược bỏ hoặc trạng thái riêng. Nhóm cần đọc hợp đồng dữ liệu của nền tảng và không giả định null, chuỗi rỗng hay trường vắng mặt luôn có cùng ý nghĩa.

### 6.1. Vì sao không nên dùng số 0 thay cho null?

Nếu hệ thống chuyển mọi giá trị thiếu thành 0, sẽ phát sinh các lỗi diễn giải:

- Coverage thiếu báo cáo bị hiểu là 0%, làm PR có vẻ tệ hơn thực tế.
- Issue count chưa có kết quả bị hiểu là không có issue, tạo cảm giác an toàn giả.
- Duplication không hỗ trợ bị hiểu là 0%, khiến metric có vẻ hoàn hảo.
- Complexity chưa tính được bị hiểu là 0, làm sai báo cáo tổng hợp.

Ngược lại, nếu chuyển giá trị đo bằng 0 thành null, hệ thống làm mất bằng chứng rằng phép đo đã chạy và không phát hiện phần tử nào.

Giữ đúng trạng thái giúp dashboard, API, báo cáo và quality gate đưa ra quyết định nhất quán.

## 7. Quality Gate xử lý dữ liệu thiếu như thế nào?

Quality gate áp dụng điều kiện lên metric hoặc số lượng issue. Để đánh giá đúng, mỗi điều kiện cần biết trạng thái dữ liệu của metric.

Ví dụ, gate có điều kiện coverage mã mới phải đạt ít nhất 80%:

| Giá trị và trạng thái | Có thể đánh giá điều kiện? | Diễn giải |
|---|---|---|
| 85%, measured | Có | Điều kiện đạt |
| 60%, measured | Có | Điều kiện không đạt |
| 0%, measured với mẫu số lớn hơn 0 | Có | Điều kiện không đạt |
| null, missing | Không | Chưa có bằng chứng |
| null, not_applicable | Tùy chính sách | Metric không phù hợp với phạm vi |
| null, pending | Chưa | Chờ phân tích hoàn tất |

Một gate có thể có trạng thái Passed, Failed, Error hoặc trạng thái chờ tùy nền tảng. Cần phân biệt “điều kiện được đánh giá và không đạt” với “không thể đánh giá do thiếu dữ liệu”.

### 7.1. Không coi dữ liệu thiếu là đạt

Nếu coverage là điều kiện bắt buộc nhưng report không được nhập, việc cho gate Passed có thể tạo ra lỗ hổng kiểm soát. Nhóm cần chọn chính sách rõ ràng:

- **Bắt buộc có dữ liệu:** thiếu metric làm bước kiểm tra thất bại hoặc ở trạng thái không đạt cho đến khi có dữ liệu.
- **Không áp dụng có điều kiện:** chỉ bỏ qua điều kiện khi có lý do N/A được xác minh và chính sách cho phép.
- **Chờ kết quả:** giữ trạng thái pending khi analysis chưa hoàn tất.
- **Không bắt buộc:** cho phép bỏ qua metric nếu nó không thuộc chính sách của loại project đó.

Fail-closed có thể phù hợp với một số điều kiện quan trọng, nhưng không phải mọi metric đều phải áp dụng như nhau. Chính sách cần phản ánh rủi ro, khả năng hỗ trợ của công cụ và quy trình xử lý lỗi hạ tầng.

### 7.2. Phân biệt Gate Failed và Analysis Failed

- **Gate Failed:** phân tích hoàn tất, dữ liệu đủ để đánh giá và ít nhất một điều kiện không đạt.
- **Analysis Failed:** công cụ hoặc pipeline không tạo được kết quả phân tích đáng tin cậy.
- **Pending:** hệ thống chưa hoàn tất xử lý.
- **N/A:** điều kiện không áp dụng theo cấu hình hoặc phạm vi đã xác minh.

Không nên báo một lần scanner lỗi như thể mã vi phạm quality gate. Cũng không nên báo Passed nếu một điều kiện bắt buộc chưa được đánh giá.

### 7.3. Ví dụ chính sách

~~~yaml
quality_gate:
  conditions:
    - metric: new_blocker_issues
      required_state: measured
      operator: equals
      value: 0
    - metric: new_coverage
      required_state: measured
      operator: greater_than_or_equal
      value: 80
  missing_data:
    action: fail_or_pending
  not_applicable:
    action: require_documented_approval
~~~

Đây là cấu hình khái niệm để thể hiện chính sách về trạng thái dữ liệu. Tên trường và khả năng cấu hình thực tế tùy nền tảng. Không nên sao chép nguyên mẫu này vào pipeline mà chưa đối chiếu tài liệu công cụ.

## 8. Điều tra dữ liệu thiếu trong CI

Khi metric trống, hãy lần theo luồng tạo và nhập dữ liệu.

### 8.1. Kiểm tra đúng revision

Xác nhận build, test, coverage và scanner đều dùng cùng commit SHA. Báo cáo từ revision cũ có thể không khớp với mã đang phân tích và bị hệ thống bỏ qua hoặc tạo kết quả sai.

### 8.2. Kiểm tra test đã chạy

Xem log để xác nhận:

- Job test có thực sự được thực thi không?
- Test có chạy trên đúng source path không?
- Test có bị skip do điều kiện hoặc cấu hình không?
- Lệnh test có tạo coverage report không?
- Job có kết thúc thành công không?

Một job test thành công chưa chắc đã tạo báo cáo coverage. Cần kiểm tra tệp đầu ra và log của công cụ coverage.

### 8.3. Kiểm tra định dạng và đường dẫn báo cáo

Xác nhận scanner hỗ trợ định dạng báo cáo, đường dẫn đúng với working directory và tệp được tạo trước khi scanner chạy. Một số công cụ cần đường dẫn tuyệt đối hoặc cấu hình riêng cho từng ngôn ngữ.

Nếu báo cáo nằm trong workspace tạm thời, job scanner cần nhận được artifact từ job test. Không nên giả định các job CI riêng biệt tự chia sẻ filesystem.

### 8.4. Kiểm tra source scope và exclusions

Nếu source path sai hoặc exclusions quá rộng, scanner có thể không phân tích phần mã dự kiến. Kiểm tra danh sách tệp được phân tích, ngôn ngữ nhận diện và cấu hình loại trừ.

Nếu project không có mã đủ điều kiện, N/A có thể hợp lý. Nếu mã bị loại trừ ngoài ý muốn, đây là lỗi cấu hình cần sửa.

### 8.5. Kiểm tra trạng thái server

Một số nền tảng nhận report trước rồi xử lý bất đồng bộ. Scanner có thể báo đã gửi dữ liệu nhưng analysis server chưa hoàn tất. Pipeline cần chờ trạng thái cuối cùng trước khi đọc metric hoặc gate.

Nếu server từ chối dữ liệu, kiểm tra log task, quyền truy cập và thông báo lỗi. Không nên dùng kết quả của analysis trước đó như thể nó thuộc lần chạy hiện tại.

## 9. So sánh metric giữa các lần phân tích

Một metric chỉ có thể so sánh khi các điều kiện đo đủ tương đồng.

Trước khi kết luận metric tăng hoặc giảm, kiểm tra:

- Cùng project và cùng branch hoặc phạm vi PR.
- Cùng định nghĩa New Code hoặc baseline.
- Cùng loại metric và đơn vị.
- Cùng source scope và exclusions.
- Báo cáo coverage có cùng cách đo.
- Phiên bản công cụ và quy tắc tính không có thay đổi đáng kể.
- Cùng trạng thái hoàn tất và nguồn dữ liệu đáng tin cậy.

Ví dụ:

| Lần phân tích | Coverage | Trạng thái | Phạm vi |
|---|---:|---|---|
| A | 82% | Measured | New Code, 100 dòng |
| B | — | Missing | Báo cáo chưa được nhập |
| C | 0% | Measured | New Code, 120 dòng |
| D | N/A | Not applicable | Không có dòng thực thi trong scope |

Không thể nói coverage đã giảm từ 82% xuống 0% chỉ dựa trên việc lần B và C nằm cạnh nhau. Cần xác minh lần C có thực sự đo trên phạm vi hợp lệ hay không và phạm vi New Code có tương đương lần A không. Lần B không có giá trị để tính xu hướng.

### 9.1. Không tính trung bình từ các giá trị không hợp lệ

Khi tổng hợp metric của nhiều project hoặc module, không đưa missing hoặc N/A vào phép tính như số 0.

Với coverage tổng hợp, nếu có số dòng đã chạy và tổng số dòng đủ điều kiện của từng thành phần, có thể cộng tử số và mẫu số rồi tính tỷ lệ:

\[
\text{Overall Coverage} =
\frac{\sum \text{Covered Lines}}
{\sum \text{Executable Lines}}
\times 100\%
\]

Cách này thường khác với trung bình cộng đơn giản của các tỷ lệ coverage. Chỉ cộng dữ liệu của các phạm vi có phép đo hợp lệ và định nghĩa tương thích.

Nếu một module thiếu report, không tự gán coverage bằng 0 để tính tổng. Cần báo rõ tổng hợp chưa đầy đủ hoặc xử lý theo chính sách dữ liệu của tổ chức.

### 9.2. Ghi nhận trạng thái cùng metric

Dashboard hoặc báo cáo nên hiển thị đủ thông tin để người đọc hiểu giá trị:

- Giá trị và đơn vị.
- Trạng thái measured, missing, pending hoặc N/A.
- Phạm vi và thời điểm đo.
- Tử số/mẫu số nếu metric là tỷ lệ.
- Revision hoặc analysis ID.
- Lý do thiếu hoặc không áp dụng nếu có.

Một ô trống không có giải thích khiến người đọc phải đoán và có thể dẫn đến quyết định sai.

## 10. Ví dụ xuyên suốt: đọc báo cáo của một PR

Giả sử PR bổ sung luồng hoàn tiền. Báo cáo hiển thị:

| Metric | Giá trị hiển thị | Trạng thái |
|---|---:|---|
| New Blocker Issues | 0 | Measured |
| New Vulnerabilities | 0 | Measured |
| New Code Coverage | — | Missing |
| New Duplication Density | 0% | Measured |
| Complexity | N/A | Not applicable |

Cách diễn giải:

- Không có Blocker hoặc Vulnerability mới được ghi nhận trong phạm vi phân tích đã hoàn tất.
- Coverage chưa có dữ liệu. Nhóm cần kiểm tra test job, báo cáo coverage và bước nhập report.
- Duplication density bằng 0% là kết quả đo hợp lệ nếu scanner đã phân tích phạm vi có dòng đủ điều kiện.
- Complexity không áp dụng theo báo cáo; cần xem lý do. Có thể phạm vi không có phần tử phù hợp để tính metric.

Nếu quality gate yêu cầu coverage mã mới ít nhất 80%, gate chưa thể kết luận đạt chỉ từ báo cáo này. Pipeline cần tạo hoặc nhập được coverage report. Nếu metric thực sự N/A theo chính sách cho project đó, người có thẩm quyền cần xác nhận ngoại lệ hoặc áp dụng profile/gate phù hợp.

Sau khi sửa pipeline, test tạo báo cáo hợp lệ với 104 dòng đã chạy trên 120 dòng đủ điều kiện. Coverage mới là 86,7%. Scanner phân tích lại đúng commit, gate đánh giá các điều kiện và PR nhận trạng thái cuối cùng.

Ví dụ này nhấn mạnh rằng số 0 có thể là kết quả tốt trong một metric, nhưng một metric bị thiếu vẫn là khoảng trống bằng chứng cần xử lý.

## 11. Thiết kế dashboard và báo cáo dễ hiểu

Để tránh nhầm lẫn, dashboard nên dùng quy ước hiển thị nhất quán:

| Trạng thái | Cách hiển thị gợi ý | Thông tin bổ sung |
|---|---|---|
| Measured = 0 | 0 hoặc 0% | Ghi phạm vi và mẫu số |
| Measured > 0 | Giá trị thực | Ghi đơn vị và phạm vi |
| Missing | Chưa có dữ liệu | Nêu lý do nếu biết |
| Pending | Đang xử lý | Hiển thị trạng thái lần phân tích |
| N/A | Không áp dụng | Nêu lý do và phạm vi |
| Error | Lỗi thu thập hoặc tính toán | Liên kết log hoặc mã lỗi |
| Stale | Dữ liệu cũ | Hiển thị revision/thời điểm dữ liệu |

Không nên dùng cùng một ký hiệu cho 0, missing và N/A. Nếu giao diện dùng dấu gạch ngang, cần có nhãn hoặc tooltip giải thích. Màu sắc có thể hỗ trợ nhận diện, nhưng không nên là cách duy nhất truyền đạt trạng thái.

Báo cáo tổng hợp cần cho biết có bao nhiêu project đã đo thành công, bao nhiêu thiếu dữ liệu và bao nhiêu N/A. Nếu chỉ hiển thị một giá trị trung bình, người đọc không biết kết quả có bao phủ toàn bộ phạm vi hay không.

## 12. Checklist đọc và xử lý metric

Khi thấy giá trị 0, ô trống hoặc N/A trong báo cáo, hãy kiểm tra:

- [ ] Lần phân tích đã hoàn tất chưa?
- [ ] Metric có được cung cấp và phép đo có chạy thành công không?
- [ ] Giá trị 0 có mẫu số hợp lệ hoặc có bằng chứng đếm rõ ràng không?
- [ ] Nếu là tỷ lệ, đã biết tử số và mẫu số chưa?
- [ ] Phạm vi là toàn dự án, branch, PR hay New Code?
- [ ] Source path và exclusions có đúng không?
- [ ] Báo cáo test hoặc coverage có được tạo từ đúng commit không?
- [ ] Dữ liệu có được nhập thành công vào analysis server không?
- [ ] N/A có lý do phù hợp với định nghĩa metric không?
- [ ] Quality gate có xử lý missing và N/A theo chính sách đã thống nhất không?
- [ ] Khi so sánh xu hướng, các lần đo có cùng định nghĩa và phạm vi không?
- [ ] Báo cáo có giữ trạng thái dữ liệu bên cạnh giá trị metric không?

## Kết luận

Giá trị 0, dữ liệu không có và chỉ số không áp dụng là ba trạng thái khác nhau. Số 0 là kết quả đo thực tế khi phép đo hoàn tất trên phạm vi hợp lệ; No data cho biết chưa có bằng chứng đáng tin cậy; N/A cho biết metric không phù hợp với phạm vi đang xét. Nhóm cần xem trạng thái phân tích, nguồn dữ liệu, tử số, mẫu số và scope trước khi diễn giải coverage, duplication, complexity hoặc số lượng issue. Quality gate chỉ có thể đưa ra quyết định có ý nghĩa khi biết metric đã được đo, bị thiếu hay không áp dụng theo chính sách. Giữ đúng sự khác biệt này giúp dashboard trung thực, pipeline dễ điều tra và quyết định chất lượng dựa trên bằng chứng.
