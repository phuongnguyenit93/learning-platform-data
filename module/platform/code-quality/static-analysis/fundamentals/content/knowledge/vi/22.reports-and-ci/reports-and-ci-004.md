# Thiết kế điều kiện chặn theo rủi ro và vi phạm mới

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta học cách phân tích tĩnh mã nguồn và bytecode Java: dựng luồng điều khiển (CFG), theo dõi luồng dữ liệu, dùng diễn giải trừu tượng, phát hiện lỗi và nguy cơ bảo mật; đồng thời biết đọc cảnh báo, nhận diện false positive và tích hợp công cụ vào **IDE, build, CI**. Phân tích được mã chỉ là một phần của quy trình. Muốn một cảnh báo tác động đúng tới quyết định merge hoặc phát hành, đội phát triển phải thiết kế **điều kiện chặn (quality gate)** rõ ràng.

Chương **Báo cáo và CI** tập trung vào đề bài **“Thiết kế điều kiện chặn theo rủi ro và vi phạm mới”**: quy tắc nào đáng làm CI thất bại, khi nào chỉ cần cảnh báo, làm sao phân biệt **nợ kỹ thuật có từ trước** với **vi phạm mới**, và làm sao tránh tình huống “pipeline xanh” vì scanner bị bỏ qua, scope bị thu hẹp hoặc finding bị ẩn.

Một quality gate hữu ích phải trả lời ít nhất ba câu hỏi riêng biệt:

1. **Phân tích đã chạy đủ và đáng tin cho phạm vi yêu cầu chưa?** Nếu chưa, trạng thái là **chưa xác minh**, không tự động đạt.
2. **Có finding nào vi phạm chính sách rủi ro của lần chạy này không?** Ví dụ một đường SQL injection mới có thể làm PR bị chặn.
3. **Những finding không chặn sẽ được theo dõi và xử lý thế nào?** Chúng không biến mất chỉ vì không nằm trong điều kiện fail CI.

**Thông điệp trung tâm:** Quality gate là **chính sách quyết định trên kết quả phân tích có phạm vi xác định**, không phải chứng minh hình thức rằng ứng dụng không có bug.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **finding**, **rule**, **severity**, **confidence**, **nguy cơ thực tế**, **baseline**, **new finding** và **CI gate**.
2. Đề xuất chính sách chặn theo loại lỗi, mức tác động, khả năng bị khai thác và ngữ cảnh ứng dụng, thay vì chỉ lấy số warning tổng.
3. Định nghĩa “vi phạm mới” theo mốc so sánh có thể tái hiện, nhận diện vấn đề về matching, rename, rule version và suppression.
4. Thiết kế ba trạng thái **PASS / FAIL / INCOMPLETE** và quy tắc riêng cho scanner fail, timeout, missing artifact hoặc phạm vi quét thiếu.
5. Tách **new-code gate** trong pull request khỏi **full-scan gate** và việc quản lý nợ kỹ thuật tồn đọng.
6. Viết chính sách dạng cấu hình giả định và mô tả một thuật toán đánh giá gate có kiểm soát đầu vào.
7. Phân tích ví dụ Java về SQL injection, null dereference, resource leak và vi phạm Checkstyle để quyết định mức xử lý khác nhau.
8. Giải thích vì sao false positive, accepted risk, duplicate và suppression cần cơ chế phân loại/quản trị khác nhau.
9. Thiết kế các ca kiểm thử dương/âm cho policy và theo dõi chỉ số không đánh đồng số cảnh báo với số lỗi thật.
10. Đọc báo cáo Gradle/Maven/CI và diễn giải trạng thái phù hợp với phạm vi, công cụ và ngữ nghĩa Java.

## 2. Quality gate là gì và không phải gì?

**Quality gate** là một tập điều kiện được kiểm tra tự động hoặc bán tự động trước một hành động, chẳng hạn:

- Chấp thuận pull request.
- Merge vào nhánh chính.
- Đóng gói bản phát hành.
- Triển khai lên môi trường nhất định.
- Công bố báo cáo tuân thủ một chính sách kỹ thuật.

Trong static analysis, đầu vào của gate có thể bao gồm **trạng thái scanner**, **tập findings**, **rule metadata**, **mức độ nghiêm trọng**, **phạm vi phân tích**, **mốc baseline** và **các ngoại lệ được phê duyệt**.

Ví dụ chính sách:

~~~text
Nếu xuất hiện một finding SQL injection mới, thuộc nhóm chặn,
trên module production và chưa có ngoại lệ hợp lệ:
  FAIL pull request.

Nếu chỉ có một cảnh báo style cũ nằm trong baseline:
  Không chặn vì riêng finding cũ ấy; vẫn theo dõi nợ kỹ thuật.

Nếu scanner bỏ qua module chứa HTTP entry point:
  INCOMPLETE, không coi là PASS.
~~~

Đây là **quy tắc vận hành minh họa**. Một tổ chức có thể chọn ngưỡng khác, nhưng phải định nghĩa bằng văn bản và có thể kiểm chứng.

### 2.1. Ba lớp không được trộn

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Phát hiện (detection)** | Engine đã nhận diện đường/ngữ cảnh đáng ngờ chưa? | Data flow từ HTTP input tới SQL sink |
| **Đánh giá rủi ro (risk assessment)** | Tính nghiêm trọng, mức tiếp xúc và độ tin cậy trong ứng dụng này? | Endpoint public, database nhạy cảm |
| **Thực thi chính sách (enforcement)** | Finding này có chặn PR, chặn release hay chỉ tạo ticket? | Block khi có new high-risk finding |

Một finding có thể **đúng** nhưng không chặn merge vì đã được chấp nhận rủi ro trong thời hạn nhất định. Ngược lại, một finding **chưa có nhân chứng lỗi hoàn chỉnh** vẫn có thể bị chính sách chặn để bắt buộc review. Chính sách chặn **không tự biến** cảnh báo “possible” thành “confirmed exploit”.

### 2.2. Gating theo chất lượng không thay thế test và build

~~~text
Compile/test gate           -> Mã biên dịch và các test đã chạy đạt
Style gate                  -> Quy ước mã nguồn đạt policy
Bug/security static gate    -> Không có finding vi phạm ngưỡng đã định
Completeness gate           -> Scanner và phạm vi quét đạt yêu cầu
Release approval            -> Quyết định phát hành theo các điều kiện tổ chức
~~~

Bốn điều kiện đầu có thể hỗ trợ quyết định cuối, nhưng **không điều kiện riêng lẻ nào** chứng minh không có mọi loại lỗi.

## 3. Tập đầu vào của một gate đáng tin

Một gate không nên chỉ nhận một số nguyên `warningCount`. Tối thiểu, thiết kế logic cần thông tin:

| Trường | Mục đích | Rủi ro nếu thiếu |
| --- | --- | --- |
| **revision/commit** | Đối chiếu scan với code đang xét | Đánh giá artifact từ commit cũ |
| **scanner/version** | Biết khả năng phân tích và định dạng finding | So sánh không tương thích |
| **rule profile** | Biết rule nào bật/tắt | `0 finding` vì không chạy rule |
| **scope** | Xác định module, source set, classes đã quét | Bỏ sót worker hoặc mã sinh |
| **scan status** | Hoàn tất, partial, failed, skipped | Nhầm không có kết quả thành không có lỗi |
| **findings** | Rule ID, vị trí, flow, mức độ, trạng thái | Không thể áp đúng ngưỡng |
| **baseline reference** | So với mốc nào để xác định vi phạm mới | Đếm nhầm vấn đề cũ/mới |
| **suppression/waiver** | Ngoại lệ nào đã được phê duyệt | Finding thật bị che hoặc bỏ qua vô thời hạn |
| **gate policy version** | Biết ngưỡng đã áp khi quyết định | Không tái hiện được kết quả CI |

Một hệ thống có thể **không cung cấp đủ từng trường**. Khi đó gate phải nói rõ các giả định còn thiếu; không tự tạo thông tin để có thể trả `PASS`.

### 3.1. Phân biệt raw, displayed và blocking findings

~~~text
Raw findings       : kết quả engine hoặc exporter cung cấp
Suppressed findings: finding được engine/policy loại theo cơ chế ngoại lệ
Visible findings   : finding UI đang hiển thị sau filter/baseline
Blocking findings  : finding thuộc điều kiện FAIL của gate
~~~

Những tập này **không nhất thiết có quan hệ đếm đơn giản** giữa mọi công cụ; có engine áp suppression trước lúc xuất báo cáo. Vì vậy, khi thống kê phải dùng đúng dữ liệu mà tool cung cấp và ghi rõ tầng xử lý. **Số `0 visible findings` không đủ chứng minh số `blocking findings` hay `raw findings` bằng 0** nếu hai tầng dùng chính sách khác nhau.

## 4. Mức độ nghiêm trọng của rule không đồng nhất với rủi ro ứng dụng

Nhiều scanner gắn nhãn `Critical`, `High`, `Medium`, `Low` hoặc `Info`. Đó là **điểm khởi đầu**, không phải một phép đo rủi ro hoàn chỉnh.

Rủi ro thực tế có thể phụ thuộc:

- **Impact:** nếu lỗi thật xảy ra, tác động tới dữ liệu, tiền, tính sẵn sàng và người dùng?
- **Exposure:** đường lỗi có đến từ API public, message queue, admin tool hay mã chỉ chạy trong test?
- **Reachability:** có đường đầu vào và chuỗi lời gọi khả thi tới sink không?
- **Exploitability:** có điều kiện khai thác nào đã được xác minh?
- **Confidence:** cảnh báo có witness hay chỉ là may-analysis qua thư viện không có model?
- **Asset/data sensitivity:** ảnh hưởng hệ thống thanh toán hay log demo?
- **Existing controls:** có kiểm soát khác được xác nhận, không chỉ tuyên bố chung?
- **Rule/category:** SQL injection khác đặt tên method không theo convention.

**Không được đồng nhất confidence thấp với rủi ro thấp.** Một finding bảo mật có tác động cao nhưng chưa đủ thông tin có thể cần **bắt buộc review** thay vì tự bỏ qua.

### 4.1. Ma trận quyết định rủi ro minh họa

| Loại finding | Ngữ cảnh | Chính sách PR gợi ý | Cần kiểm tra |
| --- | --- | --- | --- |
| SQL injection mới ở endpoint public | Dữ liệu không tin cậy tới SQL ghép chuỗi | **Chặn để sửa hoặc review có phê duyệt** | Source-to-sink, tính khả thi, tham số hóa |
| Null dereference mới trong luồng thanh toán | Có đường input hợp lệ dẫn tới NPE | **Chặn hoặc yêu cầu sửa trước merge** | Guard, contract, call chain |
| Resource leak mới trong batch ít chạy | Rủi ro tài nguyên, impact phụ thuộc tần suất | Theo ngưỡng/đội sở hữu; có thể chặn release | Ownership, exceptional exit |
| Naming/whitespace mới | Mã production viết tay | Style gate theo chính sách đội | Checkstyle config, generated code |
| Warning style cũ trong baseline | Không do PR hiện tại đưa vào | Không chặn `new-code gate`, vẫn theo dõi | Baseline còn hợp lệ |
| Finding bị đánh dấu accepted risk | Có quyết định, owner, thời hạn và phạm vi | Áp chính sách ngoại lệ được phê duyệt | Không tự đổi thành false positive |
| Analyzer không chạy | Không có kết quả đáng tin | **INCOMPLETE**, xử lý theo chính sách fail-on-incomplete | Logs, artifact, source set |

Bảng chỉ là **ví dụ thiết kế**, không định nghĩa chuẩn rủi ro cố định cho mọi dự án.

## 5. Hai trục chính: mức rủi ro và tính mới

Một gate thực tế thường cần hai phép kiểm tra độc lập:

1. **Risk threshold:** finding nào đủ quan trọng để chặn?
2. **New violation condition:** finding đó mới so với mốc đã chọn hay đã tồn tại?

Ví dụ:

~~~text
newHighRisk = new findings
              ∩ production scope
              ∩ blocking rule categories
              ∩ policy severity/risk threshold
              − valid, reviewed exceptions
~~~

Ký hiệu này là **mô hình tập hợp**, không phải công thức trừ được dùng trực tiếp trong config scanner.

Một warning cũ rất nguy hiểm có thể **không chặn PR** theo chính sách “không tạo nợ mới”, nhưng vẫn có thể **chặn release** theo chính sách “không phát hành với rủi ro tồn đọng chưa được xử lý”. Hai gate có **mục tiêu khác nhau** và nên được đặt tên rõ.

### 5.1. Tại sao không dùng “tổng warning phải bằng 0” ngay?

Ở codebase legacy, hàng nghìn cảnh báo có thể có từ trước. Một quality gate yêu cầu `totalWarnings == 0` ngay lập tức có thể:

- Làm mọi PR thất bại dù không tạo thêm lỗi.
- Khuyến khích tắt rule hoặc exclude source để CI xanh.
- Khiến developer bỏ qua toàn bộ tín hiệu vì quá nhiều nhiễu.
- Ngăn các bản sửa an toàn chỉ vì nợ tồn đọng không liên quan.

Chính sách **“không thêm vi phạm mới”** có thể giúp triển khai dần. Nhưng phải có **quy trình xử lý nợ cũ độc lập**, không biến baseline thành nơi lưu rủi ro vĩnh viễn.

### 5.2. Khi nào cần gate rủi ro tổng thay vì chỉ vi phạm mới?

Ví dụ:

- Kiểm tra phát hành cho hệ thống dữ liệu nhạy cảm.
- Đợt nâng mức bảo đảm theo tiêu chí kiểm toán.
- Một rule critical mới phát hiện lỗi nghiêm trọng trong mã cũ.
- Có cảnh báo tồn đọng đã đến hạn xử lý.
- Một ngoại lệ được phê duyệt đã hết hạn.

Khi ấy chính sách có thể chặn dựa trên **tổng rủi ro chưa được giải quyết**, không chỉ vấn đề phát sinh trong PR.

## 6. Định nghĩa “vi phạm mới” phải chính xác

Một **finding mới** không luôn đồng nghĩa “nằm ở một dòng mới thêm”. Có những cách định nghĩa khác nhau:

| Khái niệm | Ý nghĩa | Điều dễ nhầm |
| --- | --- | --- |
| **New finding** | Vấn đề có trong kết quả hiện tại nhưng không khớp finding ở baseline | Có thể do đổi rule ID, rename hoặc line drift |
| **New-code finding** | Vấn đề gắn với mã mới/thay đổi theo quy tắc của tool | Data-flow từ dòng cũ tới sink mới có thể khó gắn vị trí |
| **Newly introduced defect** | Lỗi thật được thay đổi này tạo ra | Cần chứng minh nguyên nhân, không chỉ so line |
| **Newly detected issue** | Scanner vừa phát hiện, dù bug đã tồn tại | Có thể do rule/model/version được nâng |
| **Reintroduced issue** | Lỗi từng được sửa nhưng xuất hiện lại | Không nên tự xem là legacy debt |

Một gate cần **chọn định nghĩa** và mô tả cách matching. Nhiều dashboard dùng thuật ngữ “new” nhưng có chính sách mốc thời gian, branch hoặc chu kỳ riêng; không được đồng nhất chúng.

### 6.1. Ví dụ dòng cũ trở thành lỗi sau sửa call site

~~~java
// Repository đã có từ trước:
static int getValue(java.util.List<Integer> values, int index) {
    return values.get(index);
}
~~~

Giả sử phiên bản trước mọi caller đã kiểm tra `0 <= index < values.size()`. PR mới thêm caller đưa `index = values.size()`. Lệnh `get(index)` nằm ở **dòng cũ**, nhưng một **đường lỗi mới có thể thực thi** được PR đưa vào.

Nếu policy chỉ chặn warning có primary location trên dòng được thêm, nó có thể **không bắt được tình huống này**. Khi thiết kế cho data-flow/interprocedural findings, cần xem tool có hỗ trợ matching theo **flow, call-site, commit và ownership** hay không, không chỉ line number.

### 6.2. Ví dụ rule mới phát hiện nợ cũ

Hôm nay bật thêm rule phát hiện resource leak; scanner báo một lỗi ở code không thay đổi suốt hai năm.

- **Newly detected**: có.
- **Newly introduced by this PR**: không.
- **Bug thật cần xử lý**: có thể có, tùy điều kiện xác minh.
- **Có chặn PR hiện tại không?** Phụ thuộc chính sách rollout và ngưỡng rủi ro.

Đây là lý do nên tách **quá trình cải thiện năng lực scanner** khỏi **việc quy trách nhiệm một PR cụ thể**.

## 7. Baseline: mốc so sánh, không phải chứng chỉ an toàn

**Baseline** là tập các finding hoặc trạng thái đã biết tại một mốc được chọn. Ví dụ một nhóm có thể lấy kết quả scan của nhánh chính ở commit nền của PR làm baseline.

~~~text
Baseline at reference revision:
  B = {finding A, finding B, finding C}

Candidate revision:
  C = {finding A, finding C, finding D}

Potential new finding:
  C - B = {finding D}

Potential resolved finding:
  B - C = {finding B}
~~~

Phép trừ tập hợp là **minh họa sau khi đã có cơ chế matching đáng tin**. Không được so đơn giản số warning hoặc chỉ tên file rồi mặc định phân biệt được A/B/C/D.

### 7.1. Baseline phải cố định và tái hiện được

Cần lưu:

- Commit hoặc revision baseline.
- Phiên bản scanner.
- Rule profile và phiên bản policy.
- Bộ source modules/source sets/artifacts.
- JDK, dependency context và mô hình thư viện quan trọng.
- Điều kiện suppression/filter áp dụng.
- Thời điểm, lý do và người chịu trách nhiệm mốc baseline.

Nếu baseline được tự động cập nhật mỗi khi thêm warning mà không review, vi phạm mới có thể trở thành “nợ cũ” ngay lập tức và gate mất ý nghĩa.

### 7.2. Kết quả PR so với nhánh nền nào?

Các phương án có ý nghĩa khác nhau:

- **Merge base:** so với commit chung của nhánh tính năng và nhánh chính.
- **Latest default branch:** so với trạng thái nhánh chính mới nhất.
- **Cố định theo đợt rollout:** so với một mốc tổ chức chọn để kiểm soát nợ.
- **Previous successful scan:** có thể là một tham chiếu phù hợp, nhưng phải biết version/scope có tương thích không.

Không có một lựa chọn tối ưu cho mọi workflow. Với PR, cần bảo đảm baseline và candidate được scan với **cấu hình có thể so sánh**, đồng thời xử lý các thay đổi trên default branch xảy ra sau khi tách nhánh.

### 7.3. Matching theo fingerprint thay vì chỉ dòng

Một finding có thể có:

~~~text
rule_id
qualified_method_or_symbol
primary_location
message_or_normalized_issue_kind
data_flow_origin_and_sink
fingerprint_from_tool
~~~

Số dòng thay đổi khi thêm import, rename file hoặc format code. Do đó, chỉ dùng `file:line` làm khóa có thể gây **false new** hoặc **false resolved**.

Nhưng fingerprint cũng **không phải danh tính hoàn hảo**: một refactor lớn có thể đổi fingerprint dù bug cũ vẫn tồn tại; hai bug tương tự có thể va chạm nếu fingerprint quá thô. Tốt nhất dùng khả năng matching của tool/exporter được xác minh và xem xét ngoại lệ.

## 8. Bẫy so sánh finding giữa hai lần chạy

| Thay đổi | Triệu chứng | Cách xử lý |
| --- | --- | --- |
| **Rename/move file** | Cùng vấn đề bị đếm là new | Matching theo symbol/flow nếu có |
| **Thêm dòng phía trên** | Primary line drift | Không chỉ dựa vào số dòng |
| **Đổi rule ID hoặc version** | Warning cũ hiện như finding mới | Migration mapping và báo tách loại |
| **Đổi severity** | Finding cũ vượt threshold mới | Xác định gate áp cho risk tăng hay chỉ newly introduced |
| **Tăng scope scanner** | Nhiều finding vừa xuất hiện ở module cũ chưa quét | Phân loại **newly covered**, không quy cho PR |
| **Thay source/sink summary** | Dữ liệu được nối qua đường mới | Kiểm chứng model và khả năng đường thật |
| **Baseline được cập nhật** | Warning biến khỏi tập new | Kiểm tra quyền thay đổi baseline |
| **Suppression mới** | Finding biến khỏi báo cáo | Kiểm tra lý do, owner, expiry |
| **Scanner timeout ở một revision** | Ít warning giả tạo | Không so số liệu khi phân tích chưa đủ |
| **Đổi Java/JDK/compiler** | Parser/IR/path khác | Cố định toolchain hoặc phân loại drift |

Bất kỳ so sánh nào nhằm tuyên bố “PR không tạo vấn đề mới” đều cần **đủ khả năng giải thích những loại thay đổi này**.

## 9. Ba trạng thái gate: PASS, FAIL và INCOMPLETE

Một sai lầm phổ biến là dùng một biến Boolean:

~~~text
passed = (warningCount == 0)
~~~

Nó bỏ qua chất lượng đầu vào. Một thiết kế đáng tin nên có ba kết quả:

| Trạng thái | Điều kiện | Hành động thường phù hợp |
| --- | --- | --- |
| **PASS** | Scanner đã hoàn tất với phạm vi tối thiểu yêu cầu và không vi phạm ngưỡng policy | Cho phép tiến tới bước tiếp theo theo chính sách |
| **FAIL** | Phân tích có kết quả hợp lệ và có finding chặn, hoặc policy violation khác | Chặn; tạo đường sửa/review |
| **INCOMPLETE** | Scanner fail, skip, timeout, mất target quan trọng, thiếu model cần thiết hoặc không có dữ liệu so sánh đáng tin | Không công bố an toàn; xử lý scanner hoặc yêu cầu phê duyệt ngoại lệ vận hành |

**INCOMPLETE không phải PASS**. Việc pipeline chặn hay cho phép đi tiếp khi INCOMPLETE là quyết định fail-open/fail-closed phải được thiết kế riêng, nhưng trạng thái báo cáo **không được đổi tên thành pass**.

### 9.1. Fail-open và fail-closed

- **Fail-closed:** nếu không đánh giá được gate, không cho phép merge/release cho tới khi scanner hoạt động hoặc có phê duyệt.
- **Fail-open có kiểm soát:** cho phép đi tiếp trong một tình huống vận hành đã định, nhưng phải ghi rõ **phân tích chưa hoàn tất**, owner, lý do và công việc bù đắp.

Với gate bảo mật quan trọng ở sản phẩm nhạy cảm, fail-closed thường giúp tránh việc “tắt scanner là được merge”. Nhưng với một check style không quan trọng hoặc scanner bị outage, một tổ chức có thể chọn fail-open tạm thời nếu có thủ tục kiểm soát phù hợp.

**Điều cấm kỵ:** cố tình chuyển scanner error/timeout thành “0 finding” rồi báo đạt chất lượng.

### 9.2. Hai gate độc lập

~~~text
Completeness gate:
  Scanner có chạy không?
  Scope có đầy đủ không?
  Artifact và classpath phù hợp không?
  Scan có bị partial/timeout không?

Risk gate:
  Có finding mới vượt threshold không?
  Có finding tồn đọng thuộc nhóm không được phép release không?
  Ngoại lệ nào hợp lệ?
~~~

**PASS của risk gate không có giá trị khẳng định bảo đảm** nếu completeness gate chưa đạt hoặc chưa đủ bằng chứng.

## 10. Thiết kế một chính sách chặn đa chiều

Thay vì chỉ dùng severity, có thể định nghĩa gate theo:

~~~text
GatePolicy = (
  included modules and source sets,
  required scanner/rule profiles,
  severity or risk thresholds,
  rule/category overrides,
  new-vs-total baseline semantics,
  exception/waiver rules,
  completeness requirements,
  rollout phase
)
~~~

Ví dụ ngữ nghĩa:

- Với **production code**, chặn **new security findings** thuộc nhóm rủi ro cao và cần được xác minh.
- Với **style**, chặn những vi phạm mới của một số check bắt buộc; các check không bắt buộc chỉ báo.
- Với **test source**, có thể dùng ngưỡng khác và không coi warning test-only như security runtime production.
- Với **release**, cân nhắc cả rủi ro critical tồn đọng chưa được phê duyệt.
- Với **scanner**, chặn hoặc báo INCOMPLETE nếu không phân tích được các module bắt buộc.

### 10.1. Chính sách theo category

| Category | Ví dụ | PR gate minh họa | Ghi chú |
| --- | --- | --- | --- |
| **Security injection** | SQL injection, command injection | Chặn khi finding mới đạt ngưỡng đã định | Kiểm tra source-to-sink và model |
| **Critical correctness** | Null dereference, out-of-bounds trên đường quan trọng | Chặn theo risk, reachability và confidence | Không mọi NPE đều có impact như nhau |
| **Resource/availability** | Leak tài nguyên, vòng lặp không chặn | Cảnh báo hoặc chặn theo ngưỡng/đường chạy | Xem ownership và exceptional path |
| **Code quality/style** | Checkstyle naming, imports, braces | Chặn vi phạm mới trên source viết tay được chọn | Bản chất là policy, không phải proof security |
| **Architectural constraints** | Phụ thuộc module trái quy định | Chặn khi new forbidden dependency | Xác minh đường import/call |
| **Dependency inventory** | Artifact version bị gắn advisory | Có gate riêng cho dependency nếu tổ chức chọn | Không nhầm với source static analysis |

Không nên lấy số severity của hai công cụ khác nhau rồi so trực tiếp nếu không có ánh xạ và quy tắc đã kiểm chứng. Nhãn `High` của một check naming có thể chỉ là **mức chặn theo chính sách code style**, không có cùng ý nghĩa với một lỗ hổng SQL injection.

### 10.2. Confidence và yêu cầu con người review

Một policy có thể chia:

- **Auto-block:** finding mới có độ rủi ro cao theo các điều kiện đủ rõ của rule.
- **Review-required:** finding có thể nghiêm trọng nhưng thiếu dữ liệu; phải có reviewer xác nhận hoặc phân loại.
- **Warn-only:** finding dưới threshold, tạo ticket hoặc báo cáo định kỳ.
- **Suppressed with approval:** finding đã được đánh giá và có ngoại lệ còn hiệu lực.

Các trạng thái này là **quyết định xử lý**, không đồng nghĩa phân loại sự thật `TP`/`FP`. Một warning có thể là TP nhưng được để trong warn-only có kiểm soát.

## 11. Ví dụ Java: SQL injection mới nên xử lý thế nào?

Giả sử PR thêm phương thức:

~~~java
final class CustomerRepository {
    void searchByName(java.sql.Statement statement, String inputName)
            throws java.sql.SQLException {

        String sql = "SELECT id FROM customers WHERE name = '" +
                inputName + "'";

        try (java.sql.ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                // Đọc dữ liệu.
            }
        }
    }
}
~~~

Nếu `inputName` đến từ request hoặc message queue không tin cậy, dữ liệu được đưa vào câu SQL bằng phép nối. Một taint analyzer có model phù hợp có thể báo **đường source-to-sink mới**.

### 11.1. Cách đọc gate và finding

1. **Finding thuộc loại gì?** Rule injection có mô tả dữ liệu không tin cậy tới raw SQL sink không?
2. **Nó có mới không?** Method/call chain được PR thêm, hay scanner vừa bật rule?
3. **Nó có trong scope không?** Module chứa `CustomerRepository` và entry point đã được scan?
4. **Path có khả thi không?** Caller có thể đưa dữ liệu chưa được ràng buộc đến `searchByName` không?
5. **Có barrier đúng ngữ cảnh không?** Một lệnh `trim()` không làm chuỗi an toàn để nối SQL.
6. **Policy yêu cầu gì?** Auto-block hay review trước merge?

Một finding được policy coi là nghiêm trọng **có thể chặn PR trước khi có test tấn công hoàn chỉnh**. Nhưng không được diễn giải nó thành “đã xảy ra sự cố khai thác”.

### 11.2. Sửa bằng API tham số hóa

~~~java
final class CustomerRepository {
    void searchByName(java.sql.Connection connection, String inputName)
            throws java.sql.SQLException {

        String sql = "SELECT id FROM customers WHERE name = ?";

        try (java.sql.PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setString(1, inputName);

            try (java.sql.ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    // Đọc dữ liệu.
                }
            }
        }
    }
}
~~~

`PreparedStatement` tách **giá trị** khỏi cú pháp SQL cho trường hợp này. Điều đó không tự giải quyết authorization, tên bảng/cột động hoặc các loại lỗ hổng khác.

Sau sửa, kiểm tra rằng:

- Đúng call site runtime sử dụng phiên bản an toàn.
- Test regression xác nhận truy vấn đúng với đầu vào có ký tự đặc biệt.
- Scanner chạy lại **cùng scope**, rule và model.
- Finding biến mất **vì luồng dữ liệu tới sink được xử lý đúng**, không phải vì rule/source bị loại.

## 12. Ví dụ Java: nullness, tính khả thi và mức chặn

~~~java
static int lengthOfDisplayName(String displayName) {
    return displayName.length();
}
~~~

Một nullness checker có thể báo `possible-null-dereference`. Tuy nhiên, tính nghiêm trọng phụ thuộc:

- `displayName` có thể nhận `null` trên đường gọi hợp lệ không?
- Caller có kiểm tra null hoặc có tiền điều kiện được bảo đảm không?
- Lỗi xảy ra ở worker thử nghiệm hay luồng production quan trọng?
- NPE gây trả lỗi thông thường, thất bại giao dịch hay mất khả dụng rộng hơn?

Nếu caller thực sự đưa được `null`, finding là một vấn đề cần sửa theo hợp đồng:

~~~java
static int lengthOfDisplayName(String displayName) {
    if (displayName == null) {
        return 0;
    }
    return displayName.length();
}
~~~

Trả `0` là **chính sách minh họa**, không mặc định phù hợp nghiệp vụ. Một phương án khác là yêu cầu nonnull rõ và kiểm tra tại ranh giới.

### 12.1. Một warning có thể là false positive

~~~java
static int safeLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
~~~

Ở đoạn mã này, đường `input == null` thoát trước dereference. Nếu scanner vẫn báo tại `length()`, cần xem CFG, path conditions, source artifact và rule. Một finding được chứng minh là **FP** có thể được xử lý bằng sửa model/rule hoặc suppression hẹp.

**Không nên tắt toàn bộ rule nullness** chỉ vì một FP; làm vậy có thể che những NPE mới và ảnh hưởng trực tiếp đến mục tiêu gate.

## 13. Ví dụ Java: resource leak trong đường ngoại lệ

~~~java
static int firstByte(java.nio.file.Path path) throws java.io.IOException {
    java.io.InputStream stream =
            java.nio.file.Files.newInputStream(path);

    int value = stream.read();
    stream.close();
    return value;
}
~~~

Nếu `read()` ném `IOException`, lời gọi `close()` phía sau không chạy. Một resource analyzer có thể báo đường leak qua exceptional exit.

### 13.1. Xác định rủi ro và gate

- Đường này có được gọi nhiều lần trên request/worker không?
- Quyền sở hữu stream có thuộc method không? Với `Files.newInputStream`, caller có nghĩa vụ đóng.
- Có mức rủi ro cạn file descriptor hoặc ảnh hưởng availability không?
- Finding được đưa vào bởi PR hay là legacy code?

Nếu chính sách xếp resource leak mới trong production là mức phải sửa, gate có thể chặn. Nếu tác động thấp hơn, nó vẫn nên được ghi và theo dõi, không tự biến thành “không có lỗi”.

### 13.2. Sửa đúng nguyên nhân

~~~java
static int firstByte(java.nio.file.Path path) throws java.io.IOException {
    try (java.io.InputStream stream =
                 java.nio.file.Files.newInputStream(path)) {
        return stream.read();
    }
}
~~~

`try-with-resources` bảo đảm gọi đóng stream khi rời khối theo ngữ nghĩa Java, kể cả trên đường exception sau khi mở thành công.

Trong CI, kiểm tra finding biến mất do thay đổi cấu trúc tài nguyên, không do rule resource leak bị tắt.

## 14. Ví dụ Checkstyle: vi phạm mới nhưng rủi ro khác bug runtime

~~~java
final class customer_service {
    static void print( int count ){
        if(count>0)
            System.out.println(count);
    }
}
~~~

Nếu Checkstyle bật `TypeName`, `NeedBraces`, `WhitespaceAround` và những check phù hợp khác, mã có thể vi phạm quy ước tên class, thiếu ngoặc nhọn và spacing.

### 14.1. Điều kiện chặn có thể phù hợp

Với policy **“không đưa vi phạm style mới vào mã production viết tay”**, một warning `NeedBraces` mới có thể khiến PR fail. Đây là **chính sách maintainability/consistency**, không phải khẳng định đoạn mã là lỗ hổng bảo mật.

Một phiên bản tuân quy ước hơn:

~~~java
final class CustomerService {
    static void print(int count) {
        if (count > 0) {
            System.out.println(count);
        }
    }
}
~~~

Khi refactor class public hoặc method được gọi qua reflection, cần kiểm tra tương thích API và chạy tests. Đổi tên và braces không tự chứng minh logic nghiệp vụ đúng.

### 14.2. Không lấy severity style làm security severity

Một Checkstyle violation có thể được gắn severity `error` để fail CI. Nhưng “error” ở đây là **mức độ chặn do team đặt**, không đồng nghĩa một finding security critical.

Nếu muốn tổng hợp rủi ro từ nhiều scanner, cần **ánh xạ category/metadata có chủ đích** chứ không chỉ so chuỗi `ERROR`, `High` hoặc `Critical`.

## 15. Thiết kế chính sách gate minh họa

Một bảng policy dễ review hơn công thức đếm warning chung:

| Bối cảnh | Điều kiện | Kết quả |
| --- | --- | --- |
| PR, production Java | Có **new critical/high injection** chưa có waiver hợp lệ | FAIL |
| PR, production Java | Có **new high correctness** thuộc rule đã duyệt | FAIL hoặc review bắt buộc |
| PR, code style | Có **new violation** của check bắt buộc trên source viết tay | FAIL |
| PR, legacy warnings | Chỉ có finding cũ khớp baseline | PASS new-code gate, vẫn quản lý debt |
| Release | Có critical issue tồn đọng **không có phê duyệt rủi ro** | FAIL release gate |
| Mọi gate | Scanner skipped, failed hoặc thiếu module bắt buộc | INCOMPLETE |
| Mọi gate | New finding có waiver **còn hiệu lực và đúng scope** | Xử lý theo policy ngoại lệ; vẫn ghi nhận |
| Mọi gate | Kết quả không thể khớp baseline do thay engine/config | INCOMPLETE hoặc migration process được duyệt |

### 15.1. Config dạng YAML **khái niệm**

Đoạn sau **không phải cú pháp chạy trực tiếp của Gradle, Maven, SonarQube, CodeQL hoặc một scanner cụ thể**. Nó mô tả những trường một bộ đánh giá policy tùy chỉnh có thể cần:

~~~yaml
policy_version: "example-v1"

scope:
  required_modules: [api, core, worker]
  required_source_sets: [main]
  require_completed_scan: true
  require_baseline_comparable: true

pull_request:
  baseline: reviewed_reference_revision
  block_on_new:
    - category: injection
      min_risk: high
    - category: correctness
      min_risk: high
    - category: style
      selected_rules: [NeedBraces, AvoidStarImport]
  legacy_findings:
    mode: track_not_block

release:
  block_on_unwaived_total:
    - category: security
      min_risk: critical

exceptions:
  require_owner: true
  require_reason: true
  require_review_or_expiry: true

on_scanner_incomplete: INCOMPLETE
~~~

**Không được copy config này vào công cụ rồi giả định nó sẽ được hiểu.** Khi triển khai, dùng đúng cơ chế policy của engine/platform, hoặc viết một bước đánh giá riêng có xác minh schema và dữ liệu nguồn.

### 15.2. Những điều config chưa thể tự quyết

Một policy machine-readable vẫn phải có định nghĩa:

- `category: injection` map tới rule ID nào, phiên bản nào?
- `min_risk: high` được tính từ severity scanner hay đánh giá ngữ cảnh?
- `new` dựa trên fingerprint, line diff hay issue matching?
- `waiver` có được phép áp dụng cho nhóm security critical không?
- Khi engine thiếu confidence, gate yêu cầu review hay coi là blocking?
- Khi cấu hình chưa map được rule mới, có tự bỏ qua không? **Không nên im lặng bỏ qua rule chưa hiểu**; cần một chính sách fallback rõ.

## 16. Thuật toán đánh giá gate ở mức khái niệm

Một bộ policy có thể xử lý theo thứ tự:

~~~text
1. Đọc metadata scan, revision, source scope, rule profile.
2. Kiểm tra tình trạng scanner và độ đầy đủ phạm vi.
   Nếu thiếu kết quả bắt buộc: INCOMPLETE.
3. Nạp baseline và kiểm tra tính tương thích.
   Nếu không thể so sánh đáng tin: INCOMPLETE
   hoặc chuyển sang quy trình migration đã được phê duyệt.
4. Chuẩn hóa finding theo rule, category, scope, identity.
5. Ghép finding hiện tại với baseline; ghi mới/cũ/đã hết.
6. Đánh giá risk theo rule + ngữ cảnh; không chỉ lấy severity thô.
7. Kiểm tra waiver/suppression hợp lệ theo identity, owner, hạn.
8. Áp policy riêng cho PR, main, release.
9. Nếu có vi phạm chặn: FAIL.
   Nếu không: PASS.
10. Ghi report với lý do quyết định, scope và evidence.
~~~

### 16.1. Pseudocode Python minh họa logic, không phụ thuộc scanner

~~~python
from enum import Enum

class GateResult(Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    INCOMPLETE = "INCOMPLETE"

def evaluate_gate(scan, baseline, policy):
    if not scan.completed or not scan.required_scope_covered:
        return GateResult.INCOMPLETE

    if baseline is None or not baseline.comparable_with(scan):
        return GateResult.INCOMPLETE

    findings = normalize_and_match(scan.findings, baseline)
    blocking = []

    for finding in findings:
        if not finding.in_required_scope:
            continue

        if valid_reviewed_waiver(finding, policy):
            continue

        if policy.blocks(finding):
            blocking.append(finding)

    return GateResult.FAIL if blocking else GateResult.PASS
~~~

Các hàm `normalize_and_match`, `valid_reviewed_waiver` và `policy.blocks` là **hàm khái niệm chưa được triển khai**. Đây không phải script có thể chạy ngay. Một triển khai thật phải kiểm tra input schema, xử lý lỗi parse, thay đổi rule version, duplicate, concurrency và bảo vệ chống cấu hình bị chỉnh trái phép.

### 16.2. Vì sao kiểm tra completeness trước số finding?

Nếu scanner không đọc được `worker`, mọi finding của worker có thể biến mất. Nếu gate chỉ nhìn `blocking.length == 0`, sự cố này có thể khiến pipeline **PASS giả**.

Chính sách ba trạng thái buộc pipeline nhận ra **“không có thông tin đáng tin”** khác **“đã phân tích và không có vi phạm chặn”**.

## 17. Luồng CI và các điểm cần kiểm chứng

~~~mermaid
flowchart TD
    A["Checkout revision cần xét"] --> B["Build/generate đúng toolchain"]
    B --> C["Chạy source + bytecode + security scanners cần thiết"]
    C --> D{"Scan và required scope đầy đủ?"}
    D -->|Không| X["INCOMPLETE: báo lỗi hoặc quy trình phê duyệt"]
    D -->|Có| E["Đọc findings, metadata, rule profile"]
    E --> F{"Baseline so sánh được?"}
    F -->|Không| X
    F -->|Có| G["Match findings, phân loại new/legacy"]
    G --> H["Áp risk policy và reviewed waivers"]
    H --> I{"Có blocking findings?"}
    I -->|Có| J["FAIL: sửa hoặc xử lý exception được duyệt"]
    I -->|Không| K["PASS policy, tiếp tục pipeline"]
    J --> L["Lưu báo cáo, evidence và audit trail"]
    K --> L
    X --> L
~~~

Sơ đồ áp dụng cho một chính sách có baseline. Với gate phát hành dựa hoàn toàn trên **tổng finding chưa được xử lý**, một baseline có thể **không bắt buộc**; lúc đó nhánh kiểm tra tính tương thích baseline được thay bằng kiểm tra dữ liệu phát hành phù hợp. Điều quan trọng là **không giả định baseline luôn cần cho mọi gate**.

### 17.1. Tách build failure khỏi finding violation

| Tình huống | Phân loại nên ghi |
| --- | --- |
| Compiler lỗi | BUILD FAILED; scan có thể chưa đủ input |
| Test thất bại | TEST FAILED; khác với static finding |
| Scanner không nạp config | ANALYSIS FAILED/INCOMPLETE |
| Scanner timeout | ANALYSIS PARTIAL/INCOMPLETE |
| Scanner hoàn tất, có new blocking finding | QUALITY GATE FAIL |
| Scanner hoàn tất, không có blocking finding | QUALITY GATE PASS theo scope/policy |
| Scanner hoàn tất, chỉ thấy low legacy issues | Có thể PASS PR gate, vẫn có backlog |

Không gọi một bước scanner `SKIPPED` là “không có lỗi” chỉ vì hệ thống CI dùng biểu tượng màu xanh cho cả job.

## 18. Gradle và Maven: tích hợp với điều kiện chặn

Trong dự án Java, đầu tiên cần chạy **đúng scanner** với đúng source roots, compiled artifact và classpath. Phần đánh giá risk/new finding có thể nằm ở scanner platform hoặc bước CI riêng.

### 18.1. Gradle: phân biệt task chạy và rule kết luận

Những lệnh **minh họa**:

~~~bash
# Nếu project đã áp dụng Gradle Checkstyle plugin:
./gradlew checkstyleMain

# Nếu task check kết nối với các verification task phù hợp:
./gradlew check
~~~

Lệnh `checkstyleMain` kiểm tra source set main khi task tương ứng tồn tại. Nó **không** tự thay thế scanner phát hiện SQL injection hoặc NPE.

Để có bug/security gate, dự án cần tích hợp thêm công cụ phù hợp và xác minh:

- Plugin hoặc CLI scanner đã thực sự được bật.
- Project/module/source set nào được chọn.
- Bytecode đầu vào có được build từ đúng revision chưa.
- Classpath và external models đầy đủ cho rule cần kiểm tra chưa.
- Kết quả có đủ rule metadata và vị trí để so với baseline không.

**Không có một Gradle task tên chung áp dụng được cho mọi SAST engine.** Dùng tài liệu tool tương ứng khi cấu hình.

### 18.2. Maven: plugin goal và lifecycle khác nhau

Các lệnh **minh họa**:

~~~bash
# Chỉ khi POM đã cấu hình những plugin phù hợp:
mvn verify

# Nếu Maven Checkstyle Plugin có mặt trong dự án:
mvn checkstyle:check
~~~

`mvn verify` chỉ chạy những goal thực sự được binding vào lifecycle. Việc có dependency tới một plugin **không chứng minh** plugin đó đã được chạy, và việc sinh report HTML/XML **không đồng nghĩa đã có gate chặn**.

Với multi-module Maven, lựa chọn `-pl`/`-am` có thể giới hạn những module được build/scan. Cần so danh sách module dự kiến với **log module đã phân tích**, không chỉ exit code.

### 18.3. Không nên khóa gate vào một định dạng output tự đoán

Scanner có thể xuất SARIF, XML, JSON hoặc dữ liệu qua API. Một công cụ xuất SARIF không đảm bảo mọi thông tin policy như **risk đã hiệu chỉnh**, **waiver expiration** hoặc **scope completeness** có sẵn ở cùng một trường.

Nếu xây gate bên ngoài, cần:

1. Chọn dữ liệu được nhà cung cấp hỗ trợ.
2. Xác minh schema và parser.
3. Chuẩn hóa rule ID, location, fingerprint theo cách có kiểm thử.
4. Lưu metadata của lần scan cùng artifact.
5. Chọn hành vi khi thiếu trường quan trọng: **UNKNOWN/INCOMPLETE** hoặc quy trình phê duyệt, không tự cho mặc định an toàn.

## 19. Ba tầng chính sách: pull request, nhánh chính và release

Các giai đoạn phát triển có thể sử dụng những ngưỡng khác nhau:

| Giai đoạn | Mục tiêu | Gate thích hợp |
| --- | --- | --- |
| **IDE/local build** | Phản hồi nhanh cho developer | Cảnh báo và fail các rule cơ bản nếu được chọn |
| **Pull request** | Không đưa thêm vi phạm rủi ro mới | Chặn new blocking findings, kiểm tra completeness |
| **Default branch/nightly** | Đánh giá toàn bộ codebase và nợ kỹ thuật | Full scan, theo dõi total risk, aging/coverage |
| **Release** | Không phát hành với rủi ro nghiêm trọng chưa duyệt | Full-scope release gate, kiểm tra waiver/expiry |
| **Sau phát hành** | Theo dõi lỗi được phát hiện sau đó | Triaging, remediation SLA, không tự sửa quá khứ |

### 19.1. PR gate không nên bỏ qua mã cũ một cách mù quáng

Một PR có thể sửa call site mới khiến method cũ trở thành đường lỗi. Dù primary location nằm trong mã cũ, issue có thể **được đưa vào bởi thay đổi mới**.

Nếu tool chỉ báo theo changed lines, cần hiểu đó là **reporting policy** hay **giới hạn engine phân tích**. Một báo cáo “0 new issues” không chứng minh không có tác động liên phương thức ở những dòng cũ.

### 19.2. Full scan giải quyết câu hỏi khác

Full scan có thể phát hiện vấn đề tồn đọng mà new-code gate bỏ qua. Để tránh tích tụ mãi mãi:

- Gán owner và mức độ ưu tiên cho backlog.
- Theo dõi số ngày finding tồn đọng.
- Review nợ critical/high theo chính sách công bố.
- Bắt buộc hết hạn hoặc tái phê duyệt waiver.
- Theo dõi trend nhưng giữ logic matching nhất quán khi tool thay version.

Không nên dùng full-scan tổng warning để **quy trách nhiệm trực tiếp** cho một PR không liên quan nếu policy ban đầu chỉ bảo đảm không thêm nợ mới.

## 20. Áp dụng gate theo từng giai đoạn thay vì tắt scanner

Một chiến lược rollout thường dễ chấp nhận hơn khi có lộ trình:

### Giai đoạn 0 — Quan sát

- Chạy scanner ở chế độ **không chặn** để có dữ liệu nền.
- Kiểm tra scope, classpath, rule profile và độ ổn định của finding IDs.
- Phân loại các nhóm FP, xác định mô hình thư viện còn thiếu.
- Định nghĩa mapping rule/category/risk và nguồn baseline.
- Thiết lập tính đầy đủ của scan như một chỉ số độc lập.

### Giai đoạn 1 — Chặn rủi ro mới rõ ràng

- Bật gate cho **new blocking security findings** theo policy đã duyệt.
- Có quy trình review khi finding có rủi ro cao nhưng tính khả thi chưa rõ.
- Bảo đảm scanner fail/skip không bị biến thành PASS.
- Tạo đường xin ngoại lệ có phê duyệt và thời hạn.

### Giai đoạn 2 — Mở rộng correctness và quy ước

- Bổ sung nullness/resource/architecture rules được nhóm kiểm chứng.
- Áp quy tắc style mới trên phần source sở hữu; hạn chế ngoại lệ quá rộng.
- Theo dõi precision/triage effort để tránh làm developer bỏ qua scanner.

### Giai đoạn 3 — Xử lý tổng nợ và release risk

- Thiết lập SLA riêng cho backlog có rủi ro cao.
- Kiểm soát finding tồn đọng chưa waiver ở release gate.
- Kiểm tra suppression cũ và những module chưa có coverage.
- Báo trend theo nhóm rủi ro và trạng thái thay vì chỉ số tổng.

Rollout nên được công bố rõ version để người review biết vì sao cùng một finding chặn merge ở tuần này nhưng trước đó chỉ cảnh báo.

## 21. Triage, false positive và exception trong gate

Một gate muốn đáng tin phải có đường xử lý finding không chỉ gồm “sửa” hoặc “tắt rule”.

### 21.1. Các trạng thái cần phân biệt

| Phân loại | Sự thật về finding | Hành động phù hợp |
| --- | --- | --- |
| **True positive** | Có vấn đề thực | Sửa, hoặc chấp nhận rủi ro với phê duyệt |
| **False positive đã chứng minh** | Đường lỗi không khả thi hoặc rule áp sai | Sửa model/rule hoặc suppression hẹp |
| **Unverified / needs investigation** | Chưa đủ bằng chứng | Bổ sung phân tích, test, hợp đồng |
| **Accepted risk** | Vấn đề thật, được quyết định tạm chấp nhận | Owner, lý do, phạm vi, expiry và audit |
| **Duplicate** | Nhiều finding cùng vấn đề gốc | Gộp issue theo policy, không tự gọi FP |
| **Out of scan scope** | Không thuộc target/rule hiện tại | Ghi rõ giới hạn, không diễn giải là bug đã loại |

Một warning được suppress không nhất thiết là FP; một **TP accepted risk vẫn là TP**.

### 21.2. Mẫu record ngoại lệ

~~~text
Waiver ID:
Rule ID / category:
Exact module / location / issue identity:
Reason: confirmed FP / accepted risk / other approved reason
Evidence:
Owner:
Approver:
Created at:
Expires or must-review-at:
Risk impact / compensating control:
Reference issue / PR:
Review triggers: code change, tool/model upgrade
~~~

Đây là **mẫu quản trị**, không phải cấu hình suppression bắt buộc của một scanner. Việc có ngoại lệ không có nghĩa engine luôn xuất bản raw finding đã suppressed; phải hiểu cách tool xử lý.

### 21.3. Ngăn bypass bằng suppression hoặc baseline

Một policy có thể yêu cầu:

- Suppression mới trong security rules cần reviewer có thẩm quyền.
- Thay đổi baseline cần ghi lý do và danh sách finding được chuyển sang legacy.
- Ngoại lệ phải **khớp chính xác rule/issue/location**, không dùng wildcard tùy tiện.
- Waiver hết hạn không tiếp tục tự động pass.
- Rule profile và file exclusion thay đổi phải được review như **thay đổi năng lực phát hiện**, không chỉ “tối ưu CI”.
- Các ngoại lệ critical có thể cần gate release kiểm tra lại.

**Tránh tuyệt đối lối tắt**: “scanner báo High → thêm ignore toàn bộ module để PR xanh”.

## 22. Đo hiệu quả gate mà không đánh lừa chính mình

Các chỉ số có thể theo dõi:

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| **Coverage** | Module/files/classes expected vs analyzed | Đủ phạm vi không? |
| **Reliability** | Scanner completed, failed, timeout, skipped | Gate có dữ liệu đáng tin không? |
| **Risk** | New blocking findings theo category | Chất lượng thay đổi mới |
| **Debt** | Total open, aging, backlog theo impact | Rủi ro tồn đọng |
| **Exceptions** | Waiver count, expired/unreviewed | Nợ quản trị ngoại lệ |
| **Triage** | Confirmed TP/FP, unresolved findings | Khả năng xử lý tín hiệu |
| **Throughput** | Thời gian và số lần rerun CI | Chi phí áp dụng gate |
| **Effectiveness** | Bugs phát hiện sau merge và regression cases | Dấu hiệu các lỗ hổng còn bỏ sót |

### 22.1. Precision và recall cần ground truth

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
~~~

Không thể suy hai chỉ số này chỉ từ tổng warning. Muốn đo recall phải có **phương pháp tìm lỗi thật bị bỏ sót** như benchmark, test, kiểm toán độc lập hoặc dữ liệu incident có phân loại đáng tin.

Trong một tập kết quả chỉ review những finding scanner tạo ra, bạn có thể ước lượng precision trên mẫu review, nhưng **không biết có bao nhiêu FN** nếu không khảo sát phần không được báo.

### 22.2. Số warning giảm có thể là tín hiệu xấu

Trước cấu hình:

~~~text
Scanned modules: api, core, worker
Enabled security rules: 12
Visible warnings: 45
~~~

Sau cấu hình:

~~~text
Scanned modules: api
Enabled security rules: 3
Visible warnings: 2
~~~

Số warning giảm từ 45 còn 2 **không chứng minh rủi ro giảm**. Chính sách đã mất module và rule. Cần so sánh đồng thời **scope, scanner status, rule profile, raw/visible findings và code revision**.

### 22.3. Không khuyến khích gaming chỉ số

Nếu team chỉ được đánh giá theo số warning thấp, họ có thể có động lực suppress hoặc exclude quá rộng. Các chỉ số nên thưởng cho:

- Finding thật được sửa và có test.
- Phạm vi phân tích rõ ràng, đầy đủ.
- Ngoại lệ có bằng chứng, review và hạn.
- Độ ổn định và khả năng tái hiện của scan.
- Giảm nợ rủi ro thật theo thời gian.

## 23. Thiết kế kiểm thử cho chính sách gate

Giống như rule static analysis, chính sách chặn cũng cần **test dương, test âm và test lỗi hạ tầng**. Không nên triển khai chỉ bằng một ví dụ happy path.

| Test | Dữ liệu đầu vào của policy | Kết quả mong đợi |
| --- | --- | --- |
| **New high injection** | Finding mới, scope production, chưa waiver | **FAIL** |
| **Existing high in baseline** | Finding cũ khớp baseline, PR policy chỉ chặn new | **PASS new-code gate**, vẫn hiển thị debt |
| **New low style** | Rule không blocking | **PASS** hoặc warning, theo policy |
| **New NeedBraces** | Style rule bắt buộc trên main handwritten | **FAIL** |
| **Waiver hợp lệ** | Đúng rule/location, owner, chưa hết hạn | Theo policy waiver, ghi evidence |
| **Waiver hết hạn** | Finding blocking với ngoại lệ quá hạn | **FAIL** hoặc review required theo policy |
| **Scanner skipped** | Không có findings, status skipped | **INCOMPLETE** |
| **Module thiếu** | `worker` bắt buộc nhưng không được phân tích | **INCOMPLETE** |
| **Baseline không tương thích** | Scanner/rule versions khác không có migration | **INCOMPLETE** hoặc quy trình tái baseline được duyệt |
| **Dòng code bị dịch** | Cùng vấn đề thay line number | Không tự đếm là new nếu matching hỗ trợ |
| **Rule tăng severity** | Finding cũ được gắn High thay Medium | Áp quy tắc risk/reclassification đã định |
| **Finding trùng lặp** | Hai report chỉ cùng root cause | Matching/dedup đúng chính sách |
| **Fixed issue trở lại** | Finding từng resolved, PR thêm lại | Xem là reintroduced theo policy, thường cần chặn |
| **Suppress toàn class** | Che cả warning mới ngoài ngoại lệ dự kiến | Test phải phát hiện phạm vi suppression quá rộng |

### 23.1. Kiểm thử end-to-end

Một pipeline thí điểm nên có một module Java test nhỏ với:

- Một rule Checkstyle cố tình vi phạm để xác nhận style gate chạy.
- Một nullness hoặc security test fixture có đường lỗi rõ cho scanner tương ứng.
- Một phiên bản đã sửa để xác nhận finding được giải quyết.
- Một source set hoặc module bắt buộc bị bỏ có chủ đích để thử completeness gate.
- Một waiver hợp lệ và một waiver hết hạn để thử quản trị ngoại lệ.

**Không** nhúng những ca có chủ đích nguy hiểm vào ứng dụng production. Dùng fixture hoặc repository test riêng có phạm vi và quyền kiểm soát phù hợp.

## 24. Checklist triển khai gate trong CI

Trước khi bật điều kiện chặn cho dự án Java, kiểm tra:

1. **Mục tiêu gate là gì?** PR new issues, full release risk hay style convention?
2. **Phạm vi cần quét** gồm module, source set, generated source và bytecode nào?
3. **Commit, JDK, dependency và scanner version** đã được pin/ghi nhận chưa?
4. **Rule profiles** có đầy đủ cho rủi ro cần bảo vệ không?
5. **Nguồn baseline** có được xác định bằng revision/scope rõ và review khi đổi không?
6. **New finding matching** có xử lý line drift, rename, duplicate và nâng scanner chưa?
7. **Severity/risk mapping** có phân biệt injection, correctness, resource và style không?
8. **Waiver** có bằng chứng, đúng phạm vi, người duyệt và hạn review chưa?
9. **Suppression và report filtering** có bị nhầm với sửa bug không?
10. **Scanner fail/timeout/skip** có được phân loại INCOMPLETE thay vì 0 warning không?
11. **Classpath, generated code và external models** có phù hợp rule liên phương thức không?
12. **CI gate của PR và release** có mục tiêu khác nhau được ghi rõ không?
13. **Raw/visible/blocking findings** có được phân biệt theo khả năng của tool không?
14. **Test cases** cho PASS/FAIL/INCOMPLETE và ngoại lệ đã có chưa?
15. **Người xử lý khi gate fail** có biết xem report và cách yêu cầu review không?
16. **Báo cáo cuối** có ghi rõ phần nào chưa kiểm tra và mức bảo đảm của kết quả không?

## 25. Bài tập thực hành có đáp án

### Bài A — Tổng warning và warning mới

Một repository có 220 findings trong baseline. Một PR xuất hiện ba finding mới: một SQL injection High, một `NeedBraces` mới và một finding Low khác. Policy chặn new High injection và `NeedBraces` trên main.

**Câu hỏi:** Gate kết luận gì nếu scanner hoàn tất, scope đủ, không có waiver?

**Đáp án:** **FAIL**, vì có ít nhất hai finding thuộc nhóm chặn. 220 findings cũ không tự chặn PR theo chính sách new-code này, nhưng vẫn phải được quản lý; finding Low mới có thể chỉ cảnh báo.

### Bài B — Scanner không chạy

Một job có `Findings: 0`, nhưng trạng thái `Scanner: SKIPPED` và module `worker` chưa được quét.

**Câu hỏi:** Có được trả PASS?

**Đáp án:** Không. Kết quả là **INCOMPLETE** theo mô hình ba trạng thái; policy vận hành quyết định có chặn merge hay xin ngoại lệ hạ tầng, nhưng không được tuyên bố đã xác minh an toàn.

### Bài C — Baseline dịch dòng

Một developer thêm 20 dòng import. Warning cũ ở dòng 50 chuyển thành dòng 70, không đổi symbol hay nguyên nhân.

**Câu hỏi:** Có nên tính là new warning chỉ vì line number đổi?

**Đáp án:** Không. Cần matching theo rule, symbol, code flow/fingerprint hoặc cách nhận diện của công cụ đã kiểm chứng. Chỉ dùng `file:line` có thể báo “new” sai.

### Bài D — Rule mới được bật

Không có thay đổi source nhưng CI nâng version scanner và bật thêm rule kiểm tra resource leak, phát hiện 10 findings trong code cũ.

**Câu hỏi:** Đây là “newly introduced bugs” hay “newly detected findings”?

**Đáp án:** Đây là **newly detected findings**; không có bằng chứng PR đã đưa 10 bug vào. Vẫn cần triage và quản lý rủi ro, nhưng nên xử lý bằng quy trình nâng khả năng scanner/baseline thay vì tự quy cho PR.

### Bài E — Không đồng nhất severity

Một rule Checkstyle `NeedBraces` xuất `ERROR` và một rule taint xuất `High SQL injection`.

**Câu hỏi:** Có thể nói chúng có mức tác động bảo mật bằng nhau không?

**Đáp án:** Không. `ERROR` của Checkstyle có thể là mức fail build theo quy ước, trong khi High injection là phân loại nguy cơ bảo mật. Policy phải có category/rule mapping riêng.

### Bài F — Accepted risk và false positive

Có một finding resource leak thật nhưng được chủ sở hữu duyệt hoãn sửa trong 30 ngày.

**Câu hỏi:** Có được đánh dấu FP không, và gate cần làm gì khi hết 30 ngày?

**Đáp án:** Không, nó vẫn là **true positive với accepted risk**. Phải ghi owner, phê duyệt, tác động, phạm vi và expiry. Khi hết hạn, gate hoặc quy trình review phải yêu cầu xử lý/tái phê duyệt, không tiếp tục pass tự động vì waiver cũ.

### Bài G — Dòng cũ có đường lỗi mới

PR thêm caller đưa `index = list.size()` vào method cũ `list.get(index)`. Primary finding ở method cũ và không nằm trên changed lines.

**Câu hỏi:** Chỉ report những finding trên changed lines có thể bỏ sót gì?

**Đáp án:** Nó có thể bỏ sót **một đường lỗi được PR đưa vào** dù sink nằm ở dòng cũ. Cần định nghĩa “new” gắn với data-flow/call-site hoặc dùng công cụ/kiểm tra phù hợp, không coi changed-line reporting là toàn bộ new-defect analysis.

### Bài H — Tắt rule để đạt gate

Scanner báo nhiều FP nullness, nhóm đề xuất tắt rule nullness toàn bộ dự án cho CI xanh.

**Câu hỏi:** Vì sao nguy hiểm? Có phương án nào tốt hơn?

**Đáp án:** Tắt rule loại bỏ khả năng phát hiện NPE thật. Nên phân nhóm FP, kiểm tra hợp đồng thư viện/flow, cải thiện model, thêm test rule và suppression hẹp có bằng chứng. Nếu quyết định tắt, phải ghi rõ mất coverage và có phê duyệt tương ứng.

### Bài I — Raw, visible và blocking

Một engine có 30 raw findings, dashboard chỉ hiển thị 8 High findings, policy chặn 2 new findings trong 8 finding đó.

**Câu hỏi:** Đếm số bug “đã sửa” bằng `30 - 8 = 22` có hợp lý không?

**Đáp án:** Không. 22 finding có thể chỉ bị **lọc khỏi view**, chưa được sửa. Gate cũng chỉ chặn **hai finding theo policy**, không có nghĩa 6 finding High còn lại không có rủi ro.

### Bài J — Viết một rule gate cho Java

Dự án có ba module `api`, `domain`, `worker`. Mục tiêu: không cho merge PR tạo new SQL injection hoặc high-confidence null dereference trên main; style warning không chặn; scanner thiếu module thì không PASS.

**Gợi ý đáp án:**

~~~text
Required scope: api/main, domain/main, worker/main
Required status: all selected scanners completed
PR baseline: reviewed reference revision with compatible configuration

FAIL if:
  new, unwaived SQL injection finding in required scope; or
  new, unwaived high-confidence null dereference above risk threshold.

INCOMPLETE if:
  scanner failed/skipped/timed out; or
  required module missing; or
  baseline cannot be compared.

PASS otherwise:
  still include nonblocking style/debt findings in report.
~~~

Đây là **ngữ nghĩa policy**, cần mapping rule IDs và nguồn metadata theo scanner đang dùng trước khi triển khai tự động.

### Bài K — Phân biệt hai loại gate

Một bản phát hành có một finding Critical từ 6 tháng trước, chưa sửa, không có waiver. Pull request mới không tạo finding nào.

**Câu hỏi:** PR new-code gate và release full-risk gate có thể cho kết quả gì?

**Đáp án:** PR gate có thể **PASS** vì không có new blocking finding, nếu scan đủ và policy chỉ xét mới. Release gate có thể **FAIL** vì Critical tồn đọng không được chấp nhận. Hai kết quả không mâu thuẫn; chúng kiểm tra hai chính sách khác nhau.

### Bài L — Đọc một báo cáo không đáng tin

~~~text
Commit: abc123
Scanner: success
Expected modules: 5
Analyzed modules: 3
Rule profile: unknown
Baseline revision: unknown
Visible new issues: 0
~~~

**Câu hỏi:** Có thể tuyên bố “đã chứng minh không có vấn đề mới” không?

**Đáp án:** Không. Hai module chưa quét, rule profile và baseline không rõ. Báo **INCOMPLETE**, hoàn thiện scope/configuration/baseline rồi mới đánh giá new violations.

## 26. Tổng kết cần nhớ

- **Quality gate là chính sách quyết định**, không phải phép chứng minh mã Java tuyệt đối an toàn. Một finding không chặn vẫn có thể là lỗi thật.
- **Risk threshold và new-violation condition là hai trục riêng**. Dùng chúng để tránh PR bị chặn bởi toàn bộ nợ cũ, nhưng vẫn theo dõi và xử lý rủi ro tồn đọng.
- **“Mới” phải được định nghĩa**: newly introduced khác newly detected; changed-line finding khác data-flow issue mới; baseline cần mốc, rule/profile và matching đáng tin.
- **PASS, FAIL và INCOMPLETE khác nhau**. Scanner bị skip/timeout, thiếu module, classpath hoặc baseline không tương thích **không được ngầm đổi thành PASS**.
- **Severity, confidence, impact và exposure không tương đương**. Một High injection và một Checkstyle error cần được đánh giá theo category/rule policy phù hợp.
- **Suppression, accepted risk, duplicate và false positive** có ngữ nghĩa khác nhau. Ngoại lệ phải có bằng chứng, phạm vi, owner, reviewer và thời hạn.
- **CI cần xác minh đủ input**: đúng commit, source set, compiled artifact, JDK, dependency, rule profile, source/sink models và task đã chạy.
- **Không đo thành công chỉ bằng số warning giảm**; theo dõi thêm coverage, completeness, new blocking findings, backlog, waiver debt và bằng chứng sửa lỗi thật.
- **New-code PR gate và full-risk release gate có thể đưa ra quyết định khác nhau** mà vẫn hợp lý vì mục tiêu và phạm vi khác nhau.
- Trong **IDE, build và CI**, kết luận có trách nhiệm là: **“Phân tích đã hoàn tất trong phạm vi được nêu và không có finding vi phạm chính sách gate này”**, chứ không phải **“0 lỗi trên toàn hệ thống”**.
