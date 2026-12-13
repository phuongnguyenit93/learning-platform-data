# So sánh theo thời gian khi cách đo hoặc phạm vi thay đổi

Các chỉ số chất lượng như coverage, duplication và complexity giúp nhóm theo dõi sức khỏe mã nguồn qua nhiều commit, pull request và lần phát hành. Tuy nhiên, một biểu đồ tăng hoặc giảm không phải lúc nào cũng phản ánh mã tốt lên hay xấu đi. Chỉ số có thể thay đổi vì nhóm sửa mã, nhưng cũng có thể thay đổi vì scanner được nâng cấp, rule được điều chỉnh, source scope được mở rộng, test được phân loại lại hoặc cách tạo báo cáo coverage đã khác.

Muốn đọc xu hướng chính xác, nhóm phải biết mỗi giá trị được đo bằng cách nào và trên tập dữ liệu nào. Khi cách đo hoặc phạm vi thay đổi, cần ghi nhận điểm chuyển đổi, xác định phần dữ liệu còn so sánh được và giải thích ảnh hưởng tới chuỗi lịch sử. Nếu bỏ qua bước này, nhóm có thể kết luận sai về hiệu quả cải tiến, đặt quality gate không phù hợp hoặc tạo áp lực sửa mã chỉ để bù cho thay đổi trong phép đo.

## 1. Điều kiện để hai số liệu có thể so sánh

Hai giá trị chỉ có ý nghĩa khi chúng đo cùng một khái niệm trên những tập dữ liệu tương đương, theo cùng một phương pháp hoặc đã có cách hiệu chỉnh được giải thích. Trước khi so sánh hai mốc thời gian, hãy xác định:

- **Định nghĩa metric:** coverage là line, branch hay condition coverage; duplication tính theo dòng, block hay cách nhận diện riêng của công cụ; complexity là cyclomatic, cognitive hay một biến thể khác.
- **Phạm vi mã:** dự án, module, ngôn ngữ, thư mục, source/test, mã sinh tự động, vendor và các exclusion được đưa vào.
- **Đơn vị tổng hợp:** toàn repository, từng module, từng nhánh, từng pull request hay chỉ mã mới.
- **Phương pháp đo:** scanner, phiên bản scanner, test runner, coverage engine, rule và tham số phân tích.
- **Mốc so sánh:** commit, base branch, release trước đó, thời gian hoặc định nghĩa mã mới.
- **Điều kiện tạo dữ liệu:** lệnh build/test, cấu hình môi trường, artifact, báo cáo đầu vào và trạng thái hoàn tất.

| Yếu tố | Ví dụ thay đổi | Ảnh hưởng có thể xảy ra |
| --- | --- | --- |
| Định nghĩa metric | Chuyển từ line coverage sang branch coverage. | Giá trị và ý nghĩa thay đổi; không thể nối trực tiếp hai chuỗi như cùng một metric. |
| Source scope | Bổ sung thư mục module trước đây bị loại trừ. | Mẫu số coverage và tập mã tính duplication/complexity thay đổi. |
| Test scope | Nhận diện thêm test files hoặc test report. | Coverage có thể thay đổi vì bằng chứng kiểm thử được thu thập khác. |
| Scanner hoặc engine | Nâng phiên bản có thuật toán hoặc bộ phân tích mới. | Số finding, duplication hoặc complexity có thể thay đổi dù source giữ nguyên. |
| Quality profile | Bật thêm rule hoặc đổi tham số. | Số issue và phân loại issue có thể tăng/giảm. |
| New-code baseline | Đổi mốc so sánh từ release sang nhánh đích. | Metrics và issue của phần mã mới có thể khác. |
| Quality gate | Đổi ngưỡng coverage hoặc severity được chặn. | Trạng thái đạt/không đạt đổi dù giá trị metric không đổi. |
| Cấu hình build/test | Thay coverage agent, test selection hoặc compiler flag. | Báo cáo đầu vào và tính đầy đủ của bằng chứng có thể khác. |

Điểm cần nhớ là **thay đổi phép đo** và **thay đổi chính sách chấp nhận** là hai sự kiện khác nhau. Ví dụ, tăng ngưỡng coverage trong quality gate từ 75% lên 80% không làm coverage đo được thay đổi; nó chỉ làm điều kiện đạt gate nghiêm hơn. Ngược lại, đổi cách tính coverage có thể làm giá trị thay đổi dù ngưỡng gate giữ nguyên.

## 2. Lưu định nghĩa metric cùng với giá trị

Một con số đơn lẻ không đủ để tái hiện hoặc giải thích kết quả. Mỗi bản ghi metric nên đi kèm metadata mô tả cách đo, phạm vi và revision. Tùy công cụ, dữ liệu có thể nằm trong report, analysis record, artifact hoặc kho dữ liệu riêng.

| Metadata | Nội dung nên lưu | Mục đích |
| --- | --- | --- |
| Project/module | Định danh dự án và module. | Tránh trộn dữ liệu giữa các phạm vi. |
| Revision | Commit SHA và branch. | Gắn số liệu với đúng phiên bản mã. |
| Timestamp | Thời điểm phân tích và khoảng thời gian dữ liệu. | Phân biệt thời điểm chạy với kỳ báo cáo. |
| Metric name/version | Tên, định nghĩa và phiên bản cách tính. | Phát hiện thay đổi định nghĩa metric. |
| Scanner/tool version | Phiên bản scanner, engine và công cụ tạo report. | Giải thích khác biệt do công cụ. |
| Scope fingerprint | Source/test paths, inclusion/exclusion và ngôn ngữ. | Xác định tập tệp được tính. |
| Rule/profile version | Bộ rule, tham số và profile được áp dụng. | Giải thích thay đổi issue. |
| Baseline | Base revision, branch hoặc new-code definition. | Biết metrics thuộc toàn bộ mã hay mã mới. |
| Report references | Test report, coverage report, dependency report và artifact ID. | Cho phép kiểm tra lại bằng chứng đầu vào. |
| Gate policy version | Điều kiện và ngưỡng quality gate. | Tách biến động phép đo khỏi biến động chính sách. |

Có thể tạo một **scope fingerprint** bằng cách chuẩn hóa danh sách đường dẫn, pattern, exclusions và loại tệp tham gia phép đo rồi lưu mã định danh của cấu hình. Không nhất thiết mọi công cụ có sẵn trường này; nhóm có thể lưu phiên bản cấu hình hoặc commit chứa cấu hình scanner để truy vết.

Ví dụ một bản ghi khái niệm:

~~~yaml
analysis:
  project: billing-service
  revision: 8f2a1c0
  analyzed_at: 2026-12-10T08:30:00Z
  scanner_version: "5.x"
  scope_version: "scope-v3"
  profile_version: "profile-v7"
  baseline: target-branch
metrics:
  line_coverage:
    value: 82.4
    unit: percent
    definition: executable-lines-covered
  duplication:
    value: 3.1
    unit: percent
    definition: duplicated-lines-over-eligible-lines
  cyclomatic_complexity:
    p90: 8
    unit: complexity-points-per-function
gate:
  policy_version: "gate-v4"
  status: OK
~~~

Đây là cấu trúc minh họa, không phải schema chuẩn của một scanner. Đơn vị, định nghĩa và trường bắt buộc cần khớp với công cụ thực tế. Không được giả định mọi sản phẩm dùng cùng công thức hoặc tên metric.

## 3. Nhận diện những thay đổi làm đứt tính liên tục của chuỗi

Một chuỗi thời gian có điểm gãy khi hai giai đoạn không còn đo cùng một tập dữ liệu hoặc cùng một khái niệm. Điểm gãy không có nghĩa dữ liệu cũ vô dụng; nó có nghĩa người đọc phải biết ranh giới và không diễn giải chênh lệch như một thay đổi chất lượng thuần túy.

### 3.1. Thay đổi source/test scope

Ví dụ, trước đây scanner chỉ đo **src/main**, sau đó nhóm bổ sung **modules/payment** và **modules/reporting**. Coverage có thể giảm vì thêm mã chưa được kiểm thử vào mẫu số. Duplication có thể tăng vì các module mới có đoạn mã trùng nhau. Complexity tổng thể có thể thay đổi vì số hàm và phân bố hàm trong tập đo lớn hơn.

Đây có thể là cải thiện về độ bao phủ của phép đo: dashboard hiện nhìn thấy nhiều mã hơn. Không nên coi sự sụt giảm coverage đó là bằng chứng các commit mới làm giảm chất lượng. Cần ghi nhận ngày mở rộng scope, liệt kê phần mã mới được đưa vào và tạo mốc cơ sở mới.

Tình huống ngược lại cũng nguy hiểm. Nếu loại một thư mục có coverage thấp hoặc duplication cao, số liệu có thể trông tốt hơn dù chất lượng thực tế không đổi. Mọi exclusion ảnh hưởng đáng kể tới metric cần có lý do, người phê duyệt và lịch sử thay đổi.

### 3.2. Thay đổi scanner, engine hoặc rule

Phiên bản mới có thể sửa lỗi phân tích cú pháp, nhận diện thêm pattern hoặc thay đổi cách tính một metric. Vì vậy, số issue hoặc complexity có thể khác trên cùng một commit. Thay đổi quality profile cũng có thể làm số finding tăng vì thêm rule, hoặc giảm vì bỏ rule và điều chỉnh tham số.

Khi số issue tăng sau khi bật rule mới, hãy tách:

- Issue mới do mã thay đổi kể từ lần phân tích trước.
- Issue cũ được phát hiện thêm nhờ rule hoặc engine mới.
- Issue thay đổi trạng thái hoặc được phân loại lại.
- Finding biến mất vì rule bị tắt, phạm vi thay đổi hoặc thuật toán mới không còn nhận diện pattern cũ.

Không nên trình bày tổng số issue như một chuỗi liên tục nếu bộ rule đã thay đổi mà không ghi chú. Có thể giữ hai góc nhìn: số issue theo cấu hình hiện tại và lịch sử issue theo cấu hình tại thời điểm phân tích.

### 3.3. Thay đổi cách thu thập coverage

Coverage phụ thuộc test runner, instrumentation, compiler, cách chạy test và định dạng report. Khi đổi coverage agent, nâng compiler, chuyển test framework hoặc chỉ chạy một tập test khác, số liệu có thể thay đổi.

Trước khi so sánh, hãy xác minh:

- Cùng loại coverage đang được đo.
- Cùng source revision được instrument và được scanner phân tích.
- Cùng nhóm test hoặc có lý do rõ cho thay đổi test selection.
- Báo cáo có bao gồm đúng module và ngôn ngữ.
- Đường dẫn report được ánh xạ tới đúng source.
- Các test bị bỏ qua, flaky hoặc thất bại có được ghi nhận đúng.

Thiếu report không nên được ghi nhận thành coverage 0% nếu test chưa chạy hoặc artifact không được chuyển tới scanner. Cần biểu diễn trạng thái dữ liệu là thiếu hoặc không hợp lệ để tránh làm sai xu hướng.

### 3.4. Thay đổi baseline hoặc cách xác định mã mới

Metrics toàn bộ mã và metrics của mã mới trả lời các câu hỏi khác nhau. Nếu new-code definition chuyển từ “kể từ release gần nhất” sang “diff với nhánh đích”, tập mã được tính có thể đổi đáng kể. Khi đó, giá trị coverage hoặc duplication của mã mới ở hai giai đoạn không thể so sánh trực tiếp.

Hãy lưu baseline cùng mỗi analysis. Nếu cần đánh giá hiệu quả của một pull request, bảo đảm base revision, merge base và quy tắc xác định new code nhất quán. Khi thay đổi baseline, ghi nhận đây là một điểm gãy riêng.

## 4. Đọc đúng từng chỉ số khi phương pháp thay đổi

Không phải metric nào cũng nhạy với thay đổi phạm vi theo cùng cách. Nhóm cần lưu ý tử số, mẫu số, đơn vị tổng hợp và phân bố bên dưới giá trị tổng.

### 4.1. Coverage

Line coverage thường được tính từ số dòng có thể thực thi đã được chạy chia cho tổng số dòng có thể thực thi trong phạm vi đo. Branch coverage đo các nhánh điều khiển đã được thực thi so với tổng số nhánh được công cụ nhận diện. Tùy công cụ, cách xác định dòng/nhánh có thể khác nhau.

Khi so sánh coverage, hãy lưu ít nhất:

- Loại coverage (line, branch, condition hoặc loại khác).
- Số dòng/nhánh được bao phủ.
- Tổng số dòng/nhánh có thể thực thi.
- Source scope và test report tương ứng.
- Revision và cách tạo report.

Ví dụ, coverage tăng từ 70% lên 78% có thể là do nhóm bổ sung test. Nhưng nếu tổng số dòng đo giảm mạnh vì loại một module khỏi scope, phần trăm tăng chưa chắc phản ánh chất lượng test tốt hơn. Vì vậy, hãy xem cả tỷ lệ và số lượng tử số/mẫu số.

Khi tổng hợp nhiều module, không nên lấy trung bình cộng phần trăm coverage của từng module nếu kích thước chúng khác nhau. Nếu định nghĩa metric cho phép, tính tỷ lệ từ tổng số dòng/nhánh được bao phủ chia cho tổng số dòng/nhánh có thể thực thi. Nếu công cụ cung cấp cách tổng hợp khác, hãy dùng cùng phương pháp qua mọi kỳ và ghi rõ.

### 4.2. Duplication

Duplication thường được trình bày dưới dạng số dòng hoặc block trùng lặp và tỷ lệ so với tổng số dòng đủ điều kiện. Công cụ có thể bỏ qua một số cấu trúc, ngôn ngữ hoặc tệp theo quy tắc riêng.

Để so sánh, hãy lưu:

- Số dòng hoặc block được xác định là trùng lặp.
- Tổng số dòng đủ điều kiện.
- Ngưỡng tối thiểu và quy tắc nhận diện block.
- Loại tệp, source scope và exclusions.
- Phiên bản engine phân tích.

Nếu tỷ lệ duplication tăng sau khi thêm module vào scope, hãy kiểm tra xem module mới có đưa vào các bản sao đã tồn tại hay không. Nếu engine mới thay đổi cách nhận diện block, đánh dấu điểm chuyển đổi. Không nên xóa hoặc trích xuất code chỉ để giảm chỉ số khi các đoạn giống nhau có ý nghĩa nghiệp vụ khác nhau.

### 4.3. Complexity

Complexity có nhiều cách đo. Cyclomatic complexity thường phản ánh số đường đi độc lập qua cấu trúc điều khiển; cognitive complexity hướng tới mức khó theo dõi luồng logic. Không thể coi hai thước đo này là một chuỗi duy nhất.

Khi theo dõi complexity, hãy lưu định nghĩa metric và xem phân bố thay vì chỉ nhìn trung bình:

- Số hàm được đo.
- Trung vị và phân vị cao (ví dụ p90).
- Số hàm vượt ngưỡng đã thống nhất.
- Complexity cao nhất và vị trí liên quan.
- Phạm vi ngôn ngữ, module và loại tệp.

Trung bình có thể giảm khi thêm nhiều hàm nhỏ vào scope, dù một số hàm quan trọng vẫn rất phức tạp. Ngược lại, trung bình có thể tăng khi nhóm bổ sung một module nghiệp vụ có logic nhiều nhánh. Phân vị cao và số hàm vượt ngưỡng thường giúp nhận diện vùng cần review tốt hơn, miễn là cách tính và tập hàm được giữ nhất quán.

### 4.4. Issue và severity

Số issue chịu ảnh hưởng trực tiếp bởi rule, profile, mức severity, exclusions, trạng thái xử lý và khả năng nhận diện của engine. Khi một rule mới được bật, số issue có thể tăng dù mã không thay đổi. Khi severity mapping thay đổi, số issue ở nhóm Critical hoặc Major có thể dịch chuyển mà tổng số finding giữ nguyên.

Nên theo dõi riêng:

- Tổng số finding được phát hiện theo từng rule.
- Issue mới trong kỳ và issue tồn đọng.
- Issue mở, resolved, accepted hoặc false positive.
- Phân bố theo loại và severity.
- Phiên bản rule/profile đã tạo kết quả.

Không dùng một tổng số issue duy nhất để đánh giá xu hướng nếu cấu hình rule đã thay đổi. Có thể tạo báo cáo so sánh trên cùng một profile hoặc ghi chú rõ những rule được thêm, bỏ và điều chỉnh.

## 5. Quy trình quản lý một lần thay đổi cách đo

Mỗi lần thay đổi scope hoặc phương pháp đo nên được xử lý như một thay đổi có kiểm soát trong quy trình chất lượng.

### Bước 1: Mô tả lý do và phạm vi thay đổi

Ghi rõ điều gì cần thay đổi, vì sao, những module hoặc metric nào bị ảnh hưởng, thời điểm dự kiến áp dụng và người chịu trách nhiệm. Ví dụ: bổ sung module mới vào source scope, nâng scanner để hỗ trợ ngôn ngữ mới hoặc chuyển từ line coverage sang branch coverage.

### Bước 2: Lưu mốc trước thay đổi

Trước khi cập nhật cấu hình, lưu report, metrics, commit SHA, scanner version, profile, scope fingerprint, baseline và gate policy hiện hành. Giữ lại cấu hình cũ để có thể tái chạy hoặc giải thích số liệu lịch sử.

### Bước 3: Phân loại ảnh hưởng

Xác định thay đổi ảnh hưởng tới:

- Phép đo metric.
- Tập source/test được tính.
- Rule và issue.
- Baseline mã mới.
- Gate threshold hoặc chính sách merge.
- Dashboard, báo cáo và dữ liệu lịch sử.

Không gộp nhiều thay đổi không liên quan trong một lần chuyển đổi nếu điều đó khiến nhóm khó xác định nguyên nhân biến động.

### Bước 4: Chạy song song khi có thể

Trong một khoảng chuyển tiếp, chạy cấu hình cũ và cấu hình mới trên cùng commit hoặc cùng một tập revision đại diện. So sánh kết quả để xác định khác biệt do phạm vi, thuật toán hoặc rule. Chạy song song không phải lúc nào cũng khả thi; nếu không thể, ghi rõ lý do và dùng một tập commit mẫu đã lưu làm dữ liệu đối chiếu.

### Bước 5: Quyết định cách xử lý lịch sử

Có ba lựa chọn chính:

1. **Tái tính dữ liệu lịch sử:** dùng cùng định nghĩa mới để phân tích lại các revision cũ, nếu source, report và công cụ còn sẵn. Cách này tạo chuỗi đồng nhất hơn nhưng có thể tốn tài nguyên hoặc không thể tái tạo môi trường cũ.
2. **Giữ chuỗi cũ và bắt đầu chuỗi mới:** đánh dấu ngày chuyển đổi, lưu metric version mới và không nối chênh lệch qua điểm gãy như một thay đổi chất lượng.
3. **Hiệu chỉnh hoặc ánh xạ:** chỉ áp dụng khi có phương pháp đối chiếu được kiểm chứng, giải thích được sai số và được người chịu trách nhiệm chấp thuận. Không tự quy đổi phần trăm hoặc severity bằng một hệ số ước lượng.

### Bước 6: Cập nhật dashboard và quality gate

Gắn chú thích vào biểu đồ tại ngày thay đổi. Cập nhật tên metric, đơn vị, định nghĩa, phạm vi và baseline. Nếu thay đổi gate, ghi riêng phiên bản policy và ngày hiệu lực. Thông báo cho reviewer để họ hiểu vì sao trạng thái pass/fail có thể thay đổi.

### Bước 7: Theo dõi sau chuyển đổi

Trong các lần phân tích đầu tiên, kiểm tra số tệp, tổng dòng/nhánh, số test, số issue và các chỉ số tổng hợp. Nếu dữ liệu bất thường, xác minh cấu hình và report trước khi dùng kết quả làm căn cứ cho quyết định merge.

## 6. Điểm gãy chuỗi thời gian và cách trình bày

Một dashboard nên cho người đọc nhận biết rõ giai đoạn nào có thể so sánh. Có thể dùng các chuỗi riêng, nhãn phiên bản metric hoặc chú thích chuyển đổi.

Ví dụ:

| Kỳ | Line coverage | Scope | Scanner | Cách diễn giải |
| --- | ---: | --- | --- | --- |
| Tuần 1 | 81% | **src/main** | 4.x | Chuỗi cũ, phạm vi hẹp. |
| Tuần 2 | 82% | **src/main** | 4.x | Có thể so sánh với tuần 1. |
| Tuần 3 | 74% | **src/main** + **modules/payment** | 5.x | Điểm gãy: thêm module và nâng scanner. |
| Tuần 4 | 76% | **src/main** + **modules/payment** | 5.x | Có thể so sánh với tuần 3 nếu các yếu tố khác giữ nguyên. |

Các giá trị trên chỉ là ví dụ. Không nên diễn giải mức giảm từ 82% xuống 74% như regression do lập trình viên gây ra, vì scope và scanner đã thay đổi cùng lúc. Từ tuần 3 trở đi, nhóm có thể đánh giá xu hướng mới; muốn so sánh với chuỗi cũ cần tái tính hoặc có một phép đối chiếu đã kiểm chứng.

Nếu có thể, dùng biểu đồ thể hiện:

- Đường metric theo từng metric version.
- Vạch dọc hoặc chú thích tại ngày thay đổi scope/tool/profile.
- Kích thước tập đo hoặc mẫu số bên cạnh tỷ lệ.
- Trạng thái dữ liệu: complete, partial, missing hoặc invalid.
- Gate policy version riêng với metric version.

Không nên nối liền hai giai đoạn bằng một đường không chú thích nếu cách đo khác nhau. Cách trình bày đó khiến người xem tin rằng các điểm dữ liệu cùng một định nghĩa.

## 7. Ví dụ: mở rộng source scope làm coverage giảm

Một nhóm ban đầu chỉ đưa thư mục **src/main** vào phân tích. Coverage line được ghi nhận là 84%. Sau đó, nhóm thêm **modules/payment** vào source scope vì module này trước đây bị bỏ sót.

Sau thay đổi:

- Tổng số dòng có thể thực thi tăng đáng kể.
- Module payment có một số luồng chưa được kiểm thử.
- Coverage tổng hợp giảm còn 77%.
- Coverage của **src/main** gần như giữ nguyên.

Nếu chỉ nhìn phần trăm tổng, nhóm có thể nghĩ chất lượng test vừa giảm. Nhưng bằng chứng cho thấy phạm vi đo đã mở rộng. Cách xử lý phù hợp:

1. Lưu số liệu cũ và cấu hình scope cũ.
2. Ghi nhận **modules/payment** là phần được bổ sung.
3. Kiểm tra coverage riêng của **src/main** và **modules/payment**.
4. Xác định các nhánh nghiệp vụ trong module payment cần bổ sung test.
5. Tạo baseline cho scope mới và đánh dấu điểm gãy trên dashboard.
6. Theo dõi các commit tiếp theo bằng cùng scope mới.

Trong quality gate, nhóm có thể đặt ngưỡng cho mã mới hoặc cho module mới theo chính sách phù hợp. Không nên nới gate âm thầm chỉ để giữ trạng thái xanh sau khi mở rộng phạm vi. Nếu cần giai đoạn chuyển tiếp, hãy ghi thời hạn, chủ sở hữu và điều kiện kết thúc.

## 8. Phân biệt thay đổi chất lượng với thay đổi phép đo

Khi một metric thay đổi, hãy kiểm tra các nguyên nhân theo thứ tự:

1. **Mã có thay đổi không?** So sánh commit, diff và module chịu ảnh hưởng.
2. **Tập dữ liệu có thay đổi không?** Kiểm tra source/test scope, inclusion/exclusion, generated code và baseline.
3. **Công cụ có thay đổi không?** So sánh scanner, engine, compiler, test runner và coverage agent.
4. **Quy tắc có thay đổi không?** Kiểm tra rule, quality profile, tham số và severity mapping.
5. **Bằng chứng đầu vào có đầy đủ không?** Kiểm tra test report, coverage report, artifact và trạng thái test.
6. **Chính sách có thay đổi không?** Kiểm tra gate threshold và điều kiện required check.

Nếu chỉ mã thay đổi và các yếu tố đo giữ nguyên, biến động metric có cơ sở để được xem là tín hiệu chất lượng. Nếu nhiều yếu tố thay đổi cùng lúc, cần tách ảnh hưởng trước khi kết luận.

Một cách hữu ích là chạy lại hai cấu hình trên cùng một commit:

| Cấu hình chạy | Revision | Scope | Tool/profile | Kết quả |
| --- | --- | --- | --- | --- |
| Cũ | Cùng commit X | Scope A | Scanner A / Profile A | Metric A |
| Mới | Cùng commit X | Scope B | Scanner B / Profile B | Metric B |

Vì revision không đổi, chênh lệch giữa hai kết quả cho biết tác động tổng hợp của thay đổi cách đo và phạm vi. Nếu muốn tách riêng tác động từng yếu tố, thay đổi từng yếu tố một trong các lần chạy đối chiếu.

## 9. Dùng xu hướng để cải tiến có bằng chứng

Sau khi xác định chuỗi dữ liệu có thể so sánh, nhóm có thể dùng xu hướng để chọn hành động cải tiến. Không nên tối ưu một metric tách rời khỏi hành vi và mục tiêu sản phẩm.

- Coverage giảm liên tục trong cùng scope có thể cho thấy thay đổi mới chưa được bổ sung test tương xứng. Xem các nhánh nghiệp vụ quan trọng và chất lượng assertion.
- Duplication tăng trong cùng định nghĩa có thể cho thấy logic được sao chép giữa module. Kiểm tra ý nghĩa của các đoạn lặp trước khi trích xuất abstraction.
- Số hàm complexity cao tăng có thể chỉ ra logic đang tập trung vào một số thành phần. Review phân bố, trách nhiệm và khả năng chia nhỏ.
- Issue nghiêm trọng mới tăng có thể đến từ thay đổi mã hoặc rule mới. Phân biệt hai nguồn trước khi quy trách nhiệm.
- Gate failure tăng sau khi đổi threshold là thay đổi chính sách. Đánh giá tác động tới quy trình và khả năng xử lý của nhóm.

Nên xem cả xu hướng theo thời gian và thay đổi theo từng pull request. Trung bình dài hạn có thể che giấu một regression mới; một pull request đơn lẻ cũng có thể dao động do kích thước hoặc loại thay đổi. Dùng cùng baseline, cùng phạm vi và các phân vị hoặc số lượng tuyệt đối phù hợp để hiểu rõ hơn.

Khi đặt mục tiêu cải tiến, ghi rõ metric, scope, kỳ đo, người chịu trách nhiệm và kết quả mong đợi. Ví dụ: giảm số hàm có cyclomatic complexity vượt ngưỡng trong module thanh toán qua các sprint, trong khi giữ nguyên định nghĩa metric và tập mã. Mục tiêu như vậy có thể kiểm tra được và tránh tạo động lực làm đẹp con số bằng cách thay đổi phạm vi.

## 10. Quản lý quality gate khi phép đo thay đổi

Quality gate là chính sách ra quyết định dựa trên kết quả phân tích. Khi metric definition hoặc scope thay đổi, cần xem gate đang tham chiếu metric nào và liệu ngưỡng hiện tại còn phù hợp không.

Một số nguyên tắc:

- Giữ phiên bản gate policy tách biệt với phiên bản metric definition.
- Thử gate mới trên các commit đại diện trước khi đặt thành required check.
- Nếu scope mở rộng, phân tích tác động của mẫu số và module mới tới điều kiện coverage/duplication.
- Nếu rule hoặc severity mapping thay đổi, kiểm tra số issue và điều kiện issue mới.
- Không biến trạng thái “thiếu report” thành “đạt” hoặc “0%” một cách tùy tiện.
- Nếu áp dụng thời gian chuyển tiếp, ghi rõ ngày kết thúc và người có quyền chấp thuận ngoại lệ.

Một gate có thể thất bại sau khi chính sách nghiêm hơn dù metric không thay đổi. Ngược lại, gate có thể đạt sau khi nới ngưỡng mà chất lượng mã không cải thiện. Dashboard nên hiển thị cả giá trị metric lẫn gate policy version để reviewer phân biệt hai tình huống.

## 11. Những lỗi thường gặp khi so sánh metrics

**So sánh phần trăm mà bỏ qua mẫu số:** coverage tăng do loại bớt mã khỏi scope có thể bị hiểu nhầm là test tốt hơn. Hãy lưu số dòng/nhánh được bao phủ và tổng số đủ điều kiện.

**Nối chuỗi trước và sau khi đổi metric definition:** line coverage và branch coverage không phải cùng một đại lượng. Hãy tạo chuỗi riêng hoặc tái tính lịch sử nếu có thể.

**Bỏ qua thay đổi scanner hoặc rule:** số finding có thể tăng vì engine phát hiện tốt hơn. Hãy ghi phiên bản và so sánh cùng một revision khi cần.

**Đổi source/test scope mà không lưu mốc cũ:** nhóm không thể giải thích biến động. Hãy lưu cấu hình và report trước khi chuyển đổi.

**Lấy trung bình cộng các tỷ lệ module:** module nhỏ và module lớn có trọng số như nhau dù số dòng rất khác. Hãy dùng cách tổng hợp nhất quán dựa trên tử số/mẫu số hoặc báo cáo từng module.

**Chỉ xem complexity trung bình:** một vài hàm rất phức tạp có thể bị che bởi nhiều hàm đơn giản. Hãy theo dõi phân vị và số hàm vượt ngưỡng.

**Nhầm gate policy với metric:** đổi ngưỡng làm pass/fail đổi nhưng không làm giá trị đo đổi. Lưu phiên bản policy riêng.

**Gộp nhiều thay đổi đo trong một lần chuyển đổi:** khó xác định nguyên nhân. Hãy thay đổi có kiểm soát hoặc chạy song song để đối chiếu.

**Không đánh dấu dữ liệu thiếu hoặc không hợp lệ:** dashboard có thể hiển thị số 0 như một kết quả thật. Hãy phân biệt zero, missing, partial và invalid.

**Điều chỉnh scope để đạt mục tiêu:** exclusion không có lý do làm metric mất ý nghĩa. Mọi thay đổi phạm vi cần có chủ sở hữu, lý do và lịch sử.

## 12. Checklist trước khi công bố xu hướng chất lượng

- [ ] Metric có cùng định nghĩa và đơn vị ở các mốc được so sánh.
- [ ] Source/test scope, inclusion và exclusion đã được kiểm tra.
- [ ] Baseline và định nghĩa mã mới nhất quán.
- [ ] Scanner, engine, rule/profile và cách tạo report được ghi nhận.
- [ ] Coverage có cả tử số, mẫu số và loại coverage.
- [ ] Duplication có số dòng/block và tập dòng đủ điều kiện.
- [ ] Complexity có tên thước đo, số hàm và thông tin phân bố phù hợp.
- [ ] Issue được phân tích theo rule/profile và trạng thái xử lý.
- [ ] Gate policy version được hiển thị riêng với metric definition.
- [ ] Các điểm gãy do thay đổi cách đo hoặc phạm vi được chú thích trên báo cáo.
- [ ] Dữ liệu lịch sử đã được tái tính, tách chuỗi hoặc hiệu chỉnh bằng phương pháp được kiểm chứng.
- [ ] Kết luận cải tiến dựa trên thay đổi mã và bằng chứng, không chỉ dựa vào biến động con số.

Khi cách đo, phạm vi và chính sách được lưu cùng kết quả, nhóm có thể giải thích vì sao metrics thay đổi và phân biệt tiến bộ thực sự với thay đổi trong phép đo. Điều đó giúp xu hướng coverage, duplication, complexity và issue trở thành cơ sở đáng tin cậy cho quyết định cải tiến cũng như vận hành quality gate.
