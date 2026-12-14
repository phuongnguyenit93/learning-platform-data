# Theo dõi xu hướng cùng nguyên nhân thay đổi để tránh tối ưu số liệu

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta học phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến phát hiện lỗi và nguy cơ bảo mật. Khi đưa scanner vào một dự án Java đã tồn tại lâu năm, đội phát triển thường phải xử lý hàng trăm hoặc hàng nghìn finding cũ, nhiều module, nhiều phiên bản JDK và những lần thay đổi rule/model theo thời gian.

Trong bối cảnh đó, **một con số tại một thời điểm không đủ để đánh giá chất lượng**. Số warning có thể giảm vì bug đã được sửa, nhưng cũng có thể giảm vì module bị loại khỏi scope, rule bị tắt, suppression tăng hoặc scanner không hoàn tất. Ngược lại, số finding có thể tăng dù code vừa an toàn hơn, bởi phiên bản scanner mới phát hiện được những lỗi tồn tại từ nhiều năm trước.

Bài học thuộc chương **Áp dụng dự án cũ**, với đề mục **“Theo dõi xu hướng cùng nguyên nhân thay đổi để tránh tối ưu số liệu”**. Mục tiêu là xây dựng cách theo dõi dài hạn có thể giải thích được **điều gì thay đổi, thay đổi ở đâu, vì sao thay đổi và mức độ tin cậy của kết luận**.

Ta sẽ phân biệt finding mới do code thay đổi với finding cũ mới được công cụ phát hiện; chuẩn hóa định danh để theo dõi cùng một vấn đề qua refactor; theo dõi scope, rule coverage và completeness; đo tuổi tồn đọng, tỷ lệ xử lý và rủi ro; đồng thời thiết kế dashboard/CI gate không khuyến khích làm đẹp số liệu bằng cách che cảnh báo.

**Nguyên tắc trung tâm:** mọi xu hướng phải đi kèm định nghĩa metric, phạm vi đo, trạng thái phân tích và nguyên nhân thay đổi. Một đường biểu đồ đi xuống chỉ có ý nghĩa khi ta chứng minh công việc được đo vẫn tương đương.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao theo dõi xu hướng cần dữ liệu theo thời gian và metadata của từng lần scan.
2. Phân biệt **finding được giới thiệu bởi thay đổi code**, **finding cũ mới được phát hiện**, **finding được sửa**, **finding bị suppress** và **finding được xác nhận lại**.
3. Thiết kế baseline cho một dự án Java legacy và duy trì baseline qua commit, branch, release và phiên bản scanner.
4. Xây dựng định danh finding ổn định hơn line number để nhận diện cùng một root cause qua refactor.
5. Chọn denominator phù hợp như số method, KLOC, module hoặc thay đổi code; hiểu giới hạn của từng tỷ lệ.
6. Theo dõi tổng số finding, finding mới, finding đã xử lý, tuổi tồn đọng, severity, confidence và trạng thái xác minh.
7. Phân tích ảnh hưởng của tool version, rule profile, source/sink model, JDK, dependency, scope và suppression lên xu hướng.
8. Tách **introduced**, **newly detected**, **reopened**, **duplicate**, **resolved** và **accepted risk**.
9. Thiết kế dashboard theo cohort và category để nhận diện xu hướng thật thay vì một tổng số dễ gây hiểu nhầm.
10. Dùng so sánh cùng revision hoặc chạy song song phiên bản cũ/mới để quy nguyên nhân thay đổi.
11. Thiết lập quality gate cho code mới mà vẫn quản lý nợ kỹ thuật cũ minh bạch.
12. Xây quy trình audit, ownership, expiry và báo cáo có thể tái hiện.

## 2. Vì sao phải theo dõi xu hướng thay vì chỉ đếm warning?

Một lần scan cho biết trạng thái tại một thời điểm. Nó không tự giải thích dự án đang cải thiện hay xấu đi.

Ví dụ:

~~~text
Week 1: 420 open findings
Week 2: 390 open findings
Week 3: 350 open findings
Week 4: 310 open findings
~~~

Nhìn sơ bộ có vẻ số finding giảm 110. Nhưng trong bốn tuần đó có thể đã xảy ra một hoặc nhiều việc:

- Đội sửa lỗi thật.
- Một module cũ bị chuyển ra khỏi target scan.
- Một nhóm rule bị disable.
- Baseline được cập nhật để bỏ qua finding cũ.
- Tool không resolve được một phần classpath.
- Scanner bị timeout trước khi hoàn tất.
- Report filter thay đổi và chỉ hiển thị finding có severity cao.
- Finding bị suppress hàng loạt mà không có sửa code.

Nếu không lưu metadata, không thể biết nguyên nhân nào tạo ra đường đi xuống.

### 2.1. Số warning là kết quả của nhiều biến

Một mô hình khái niệm:

~~~text
Observed findings =
  code and bytecode state
  + analyzed scope
  + enabled rules and rule versions
  + analysis models and dependencies
  + scanner behavior
  + suppression and baseline policy
  + result normalization/deduplication
~~~

Đây không phải phép cộng số học. Nó nhắc rằng output phụ thuộc nhiều yếu tố. Khi một yếu tố đổi, so sánh trực tiếp tổng warning có thể không còn hợp lệ.

### 2.2. Một xu hướng tốt phải trả lời ba câu hỏi

1. **Kết quả thay đổi bao nhiêu?** Ví dụ open findings giảm 30.
2. **Phạm vi và cách đo có giữ nguyên không?** Cùng module, rule, toolchain và trạng thái complete?
3. **Điều gì tạo ra thay đổi?** Code sửa, code mới, rule mới, model mới, suppression hay scope drift?

Nếu thiếu câu thứ hai hoặc thứ ba, chỉ nên gọi đó là **thay đổi quan sát được**, chưa kết luận chất lượng code đã cải thiện.

## 3. Xây baseline có ý nghĩa cho dự án legacy

Một dự án legacy thường có lượng finding tồn đọng lớn. Chặn toàn bộ build ngay từ ngày đầu có thể khiến đội không thể triển khai scanner. Baseline giúp ghi nhận trạng thái ban đầu để đội quản lý nợ cũ trong khi ngăn vấn đề mới phát sinh.

**Baseline** là snapshot có định danh của findings trong một phạm vi, tại một revision và một cấu hình phân tích xác định.

### 3.1. Một baseline cần lưu những gì?

~~~text
Baseline ID:
  project/repository:
  source revision:
  scanner and plugin version:
  rule profile/version:
  custom source/sink/library models:
  JDK and Java source level:
  dependency/classpath snapshot:
  modules and source sets:
  generated-code policy:
  suppressions and exclusions:
  scan completion status:
  normalized finding identities:
  creation timestamp:
  owner/reviewer:
~~~

Baseline không chỉ là file chứa line number. Nó cần đủ metadata để xác định **finding nào được so sánh với finding nào** và lần scan có đủ điều kiện hợp lệ hay không.

### 3.2. Chỉ tạo baseline từ một lần scan hoàn tất

Không tạo baseline từ kết quả:

- Scanner timeout hoặc bị kill.
- Một module production bị skip.
- Rule bắt buộc không chạy.
- Classpath thiếu hoặc build artifacts không đúng revision.
- Report chỉ chứa trang đầu do giới hạn hiển thị.
- Một phần source set bị exclude ngoài chính sách.

Nếu baseline thiếu findings do scan không đầy đủ, những lần scan sau có thể tạo ra lượng “finding mới” giả hoặc làm lệch xu hướng.

### 3.3. Baseline là mốc so sánh, không phải danh sách lỗi được miễn trừ vĩnh viễn

Một finding cũ có thể trở nên nghiêm trọng hơn khi code thay đổi; một rule mới có thể làm rõ đường dữ liệu trước đây chưa được phát hiện. Baseline không chứng minh finding cũ an toàn và không nên xóa trách nhiệm xử lý.

Nên có owner, trạng thái, lý do chấp nhận tạm thời và thời hạn xem xét cho các finding được giữ lại.

## 4. Phân biệt các loại thay đổi của finding

Khi so baseline và scan mới, không nên chỉ chia thành “có trong cả hai” và “chỉ có ở scan mới”. Cần taxonomy về vòng đời finding.

| Trạng thái thay đổi | Ý nghĩa | Có phải bug mới do code không? |
| --- | --- | --- |
| **Introduced** | Vi phạm mới được tạo bởi thay đổi code/config nghiệp vụ trong phạm vi đã định | Có thể, cần bằng chứng |
| **Newly detected** | Finding đã tồn tại nhưng tool/rule/model mới phát hiện | Không nhất thiết |
| **Resolved** | Vi phạm đã được sửa và không còn tái hiện trong scan hợp lệ | Không |
| **Reopened** | Finding từng resolved nhưng lại xuất hiện | Có thể do regression hoặc mapping |
| **Persisting** | Cùng finding vẫn còn tồn tại | Không mới |
| **Suppressed** | Finding bị loại khỏi hiển thị/gate theo exception policy | Không phải resolved |
| **Accepted risk** | Vi phạm được chấp nhận có thời hạn và owner | Vẫn là vi phạm |
| **Duplicate/merged** | Finding được gộp với root cause đã có | Không phải một lỗi mới độc lập |
| **Out of scope** | Không còn thuộc phạm vi đã định | Không chứng minh đã sửa |

### 4.1. Introduced khác newly detected

Giả sử một SQL injection đã tồn tại từ năm trước trong `LegacyRepository.search`. Phiên bản scanner mới thêm model cho framework và lần đầu phát hiện đường từ HTTP request tới JDBC sink.

Đây là **newly detected**, không phải code vừa tạo lỗi trong commit hôm nay.

Ngược lại, nếu một PR mới nối trực tiếp request parameter vào SQL query ở một method mới, và cùng scanner/config đã quét baseline trước đó đầy đủ, finding có thể là **introduced**.

Hai trường hợp đều cần xử lý, nhưng báo cáo xu hướng phải phân biệt để đánh giá đúng trách nhiệm và hiệu quả sửa code.

### 4.2. Resolved khác suppressed

- **Resolved:** code đã thay đổi và vi phạm không còn theo cùng rule/scope.
- **Suppressed:** công cụ có thể vẫn tìm thấy finding, nhưng policy yêu cầu không hiển thị hoặc không chặn.
- **Accepted risk:** tổ chức quyết định tạm chấp nhận vi phạm thật.
- **False positive confirmed:** rule/model được xác minh là báo sai cho trường hợp đó.

Không tính suppression hoặc accepted risk là “bug đã sửa”. Nếu gộp chúng vào resolved, dashboard sẽ thưởng cho việc che warning.

### 4.3. Reopened cần điều tra

Finding có thể xuất hiện lại vì:

- Code regression thực sự.
- Refactor làm fingerprint thay đổi.
- Baseline mapping sai.
- Rule/model được cập nhật.
- Dependency hoặc source/sink contract đổi.
- Lần scan trước không đầy đủ.

Chỉ sau khi đối chiếu code và metadata mới phân loại được reopened do regression hay do thay đổi phân tích.

## 5. Định danh finding qua thời gian

Một vấn đề có thể dịch chuyển dòng khi thêm import, format, tách method hoặc đổi tên biến. Nếu dùng riêng `file:line` làm ID, cùng một finding có thể bị coi là biến mất và xuất hiện mới sau refactor.

### 5.1. Những thành phần có thể tạo fingerprint

Một fingerprint khái niệm có thể kết hợp:

- Rule ID và rule family.
- Repository/module/path tương đối.
- Symbol hoặc method signature đã chuẩn hóa.
- Loại node/operation gây finding.
- Primary sink/expression hoặc vị trí AST đã chuẩn hóa.
- Source/sink endpoints và path signature với taint findings.
- Root cause hoặc object/field liên quan nếu tool cung cấp.
- Một phần normalized code context.

Không phải mọi tool có đủ dữ liệu để tạo fingerprint như vậy. Chọn thành phần có thể trích xuất ổn định và ghi phiên bản thuật toán.

### 5.2. Vì sao line number không đủ?

~~~java
final class LegacyService {
    String find(String id) {
        String query = "SELECT * FROM users WHERE id = '" + id + "'";
        return repository.execute(query);
    }
}
~~~

Sau khi thêm import, comment hoặc helper method, dòng của `repository.execute(query)` thay đổi. Nếu ID chỉ là `LegacyService.java:3`, cùng vấn đề có thể thành hai finding khác nhau.

### 5.3. Vì sao fingerprint quá rộng cũng nguy hiểm?

Nếu fingerprint chỉ là `ruleId + file`, hai lỗi SQL injection độc lập trong cùng file có thể bị gộp. Nếu fingerprint chứa toàn bộ source text, một thay đổi nhỏ có thể làm ID đổi dù root cause không đổi.

Cần cân bằng:

- **Stable enough:** giữ được identity qua thay đổi không ảnh hưởng.
- **Specific enough:** không gộp các issue độc lập.
- **Auditable:** có thể giải thích vì sao hai findings được match.
- **Versioned:** thuật toán fingerprint có phiên bản để xử lý migration.

### 5.4. Matching theo nhiều mức

Một hệ thống có thể dùng:

1. Exact fingerprint match.
2. Stable symbol + rule + normalized operation match.
3. Source/sink/path similarity cho data-flow finding.
4. Manual mapping/adjudication cho refactor lớn.
5. Unmatched nếu không đủ bằng chứng.

Không ép mọi unmatched thành introduced. Ghi **unclassified** hoặc **needs review** cho tới khi có mapping đáng tin.

## 6. Chọn denominator để theo dõi tỷ lệ

Tổng finding là số tuyệt đối. Muốn so dự án lớn dần, có thể chuẩn hóa bằng denominator, nhưng denominator phải được hiểu đúng.

| Denominator | Ví dụ metric | Giới hạn |
| --- | --- | --- |
| **KLOC** | Findings / 1.000 LOC | LOC đổi do format/generated code |
| **Số method** | Findings / 1.000 methods | Method size/complexity khác nhau |
| **Số class** | Findings / 1.000 classes | Class có kích thước rất khác |
| **Số module** | Findings / module | Module có scope và vai trò khác |
| **Changed LOC** | Introduced findings / changed KLOC | Diff nhỏ có thể tác động flow liên module |
| **Call sites / sinks** | Taint findings / sink sites | Cần định nghĩa target và coverage |
| **Build/release** | Finding mới / release | Release cadence khác nhau |

### 6.1. Không có denominator hoàn hảo

KLOC có thể giảm vì formatter gộp dòng, generated code bị exclude hoặc code được chuyển sang thư viện. Số method có thể tăng do refactor tách method dù rủi ro không đổi.

Do đó, nên báo **cả số tuyệt đối và một hoặc nhiều tỷ lệ**. Không thay metric chính chỉ vì denominator mới làm biểu đồ đẹp hơn.

### 6.2. Ví dụ tỷ lệ theo KLOC

Giả sử:

~~~text
Release 1:
  300 open findings
  100 KLOC
  3.0 findings/KLOC

Release 2:
  270 open findings
  120 KLOC
  2.25 findings/KLOC
~~~

Số tuyệt đối giảm 30 và mật độ cũng giảm. Đây là tín hiệu tốt hơn so với chỉ nhìn một metric, nhưng vẫn phải kiểm tra scope/rule/completeness có giữ nguyên.

### 6.3. Tỷ lệ có thể đẹp lên trong khi rủi ro tăng

~~~text
Release 1:
  100 critical findings / 100 KLOC = 1.0 per KLOC

Release 2:
  110 critical findings / 200 KLOC = 0.55 per KLOC
~~~

Mật độ giảm, nhưng số critical findings tăng từ 100 lên 110. Không nên kết luận rủi ro critical giảm. Luôn xem **absolute count, rate và risk class** cùng nhau.

## 7. Theo dõi nhiều metric thay vì một vanity metric

Một dashboard legacy nên có các nhóm:

| Nhóm | Metric gợi ý | Câu hỏi |
| --- | --- | --- |
| **Inventory** | Open findings theo category/severity | Nợ hiện tại là bao nhiêu? |
| **Flow** | Introduced, resolved, reopened, newly detected | Dòng vào/ra thế nào? |
| **Age** | Median/p90 age, overdue count | Nợ tồn tại bao lâu? |
| **Risk** | Critical/high exposure, reachable sinks | Rủi ro nào cần ưu tiên? |
| **Quality** | TP/FP/unknown, confirmation rate | Finding đáng tin tới đâu? |
| **Coverage** | Expected vs analyzed modules/files/rules | Có quét đủ không? |
| **Operations** | Duration, memory, timeout, completion | Pipeline ổn định không? |
| **Governance** | Suppressions, waivers, expiry, ownerless | Nợ có được quản trị không? |

Không cần đưa tất cả metric lên cùng một biểu đồ. Mỗi panel nên trả lời một câu hỏi rõ và có định nghĩa đi kèm.

## 8. Dòng vào, dòng ra và tồn kho finding

Một mô hình inventory đơn giản:

~~~text
Open_end =
  Open_start
  + Introduced
  + Newly_detected
  + Reopened
  - Resolved
  - Merged_duplicates
  - Validated_false_positives
  - Other_explicit_removals
~~~

Đây là mô hình **reconciliation**; từng loại phải được định nghĩa để không trừ lặp. Suppression/accepted risk không nên tự động bị trừ khỏi open inventory nếu tổ chức vẫn xem chúng là vấn đề chưa sửa.

### 8.1. Ví dụ đối chiếu

Giả sử đầu tuần có 320 open findings:

- 18 finding được xác nhận introduced bởi code mới.
- 4 finding cũ mới được phát hiện do model được cập nhật.
- 12 finding được sửa và xác minh resolved.

Cuối tuần:

~~~text
Open_end = 320 + 18 + 4 - 12
         = 330
~~~

Số open tăng 10. Nhưng chỉ có **18 finding introduced bởi code mới**; 4 finding là nợ cũ mới được nhìn thấy. Nếu chỉ báo “tăng 10” thì mất thông tin nguyên nhân.

### 8.2. Tách newly detected theo nguồn thay đổi

Một finding mới xuất hiện trong report có thể do:

- Code mới.
- Rule mới hoặc rule logic thay đổi.
- Scanner version mới.
- Source/sink model mới.
- Dependency/annotation model thay đổi.
- Scope mới được đưa vào.
- Baseline/fingerprint migration.

Nên có trường **discovery cause** hoặc **change attribution** riêng thay vì suy mọi finding không match baseline là introduced.

## 9. Theo dõi cohort và tuổi tồn đọng

**Cohort** là nhóm finding được tạo/đưa vào inventory trong cùng một khoảng thời gian hoặc cùng nguyên nhân. Theo dõi cohort giúp biết nợ mới được xử lý nhanh hay đang tích tụ.

Ví dụ:

| Cohort | Finding ban đầu | Resolved sau 30 ngày | Còn mở |
| --- | ---: | ---: | ---: |
| Release A | 40 | 30 | 10 |
| Release B | 55 | 25 | 30 |
| Release C | 35 | 5 | 30 |

Số liệu minh họa. Cohort C mới hơn nên chưa thể so trực tiếp tỷ lệ resolved với A nếu thời gian quan sát khác nhau. Dùng **same-age window**, ví dụ trạng thái sau 30 ngày kể từ lúc phát hiện.

### 9.1. Finding age

Một số metric:

~~~text
Finding age = current date - first confirmed detection date

Median age = median(age of open findings)
P90 age    = 90th percentile of open finding age
Overdue    = count(open findings older than policy threshold)
~~~

Dùng ngày phát hiện đầu tiên đã xác minh, không reset tuổi mỗi khi đổi scanner hoặc fingerprint nếu cùng root cause.

### 9.2. Age theo severity/category

Một finding critical tồn tại 2 ngày và một finding low tồn tại 180 ngày có ý nghĩa khác nhau. Theo dõi:

- Median/p90 age theo severity.
- Số critical/high quá SLA.
- Tuổi finding theo module/owner.
- Tỷ lệ finding không có owner.
- Tỷ lệ accepted risk đã quá hạn.

### 9.3. Không chỉ nhìn tuổi trung bình

Một vài finding rất cũ có thể kéo mean lên; nhiều finding mới có thể làm mean giảm dù nợ cũ vẫn nằm nguyên. Median, p90 và age buckets thường dễ giải thích hơn.

Ví dụ buckets:

~~~text
0-7 days
8-30 days
31-90 days
91-180 days
over 180 days
~~~

Ngưỡng cần phù hợp chính sách của đội, không phải chuẩn chung.

## 10. Đo tốc độ xử lý và khả năng ngăn nợ mới

Một số metric dòng:

- **Introduced rate:** finding mới do thay đổi code trên mỗi PR/release hoặc mỗi KLOC changed.
- **Resolution rate:** finding được xác minh resolved trong kỳ / open inventory đầu kỳ hoặc cohort tương ứng.
- **Reopen rate:** finding reopened / finding đã resolved trước đó.
- **Aging rate:** tỷ lệ open findings vượt ngưỡng tuổi.
- **Net flow:** introduced + newly detected + reopened trừ resolved và những điều chỉnh được định nghĩa.
- **New-code compliance:** finding thuộc code mới/changed code theo policy.

Cần định nghĩa mẫu số và đơn vị trước khi so giữa team/module.

### 10.1. Resolution rate không được thưởng cho suppression

Nếu 50 findings bị suppress, 0 finding được sửa, thì **resolution rate do sửa code vẫn là 0**. Có thể báo riêng suppression rate và accepted-risk count.

### 10.2. Introduced rate theo PR

~~~text
Introduced findings per PR =
  count(confirmed introduced findings) / number of analyzed PRs
~~~

Chỉ số này dễ hiểu nhưng PR size khác nhau. Có thể bổ sung introduced findings per changed KLOC hoặc per changed method. Không nên chỉ dùng một denominator vì diff nhỏ có thể thay đổi một method dùng chung và tác động nhiều caller.

### 10.3. Dùng cohort để đo xử lý nợ mới

Ví dụ 50 findings được xác nhận trong tháng 1. Đo bao nhiêu được sửa sau 7, 30 và 90 ngày. So các cohort cùng tuổi để biết quy trình có cải thiện qua thời gian không.

## 11. Severity, confidence và risk trend

Severity của rule và risk thực tế không phải một. Cùng một SQL injection finding có thể khác exposure nếu sink chỉ chạy trong test harness hoặc nằm ở endpoint public.

Một risk model có thể xem:

~~~text
Risk assessment considers:
  impact
  reachability/exposure
  exploitability
  data sensitivity
  confidence/evidence
  affected asset
~~~

Không nên cộng các yếu tố này bằng công thức tùy tiện nếu chưa có policy rõ.

### 11.1. Theo dõi critical/high riêng

Dashboard nên có panel riêng cho:

- Critical/high open.
- Critical/high introduced.
- Critical/high resolved.
- Critical/high reopened.
- Critical/high overdue.
- Critical/high unknown hoặc incomplete evidence.

Một xu hướng tổng giảm nhưng critical tăng vẫn cần được chú ý.

### 11.2. Confidence không thay thế severity

Finding có confidence thấp có thể cần điều tra thêm, nhưng impact tiềm năng vẫn lớn. Không hạ severity chỉ vì scanner không chứng minh được toàn bộ path; ghi riêng confidence/uncertainty.

### 11.3. Risk-weighted inventory

Có thể xây inventory theo severity buckets hoặc risk bands đã được tổ chức phê duyệt. Khi dùng weighted score, lưu trọng số và version policy. Nếu trọng số đổi, không so trực tiếp điểm tổng trước/sau mà không tính lại lịch sử hoặc đánh dấu break in series.

## 12. Theo dõi false positive và chất lượng finding

Khi dự án legacy bắt đầu dùng scanner, đội có thể gặp nhiều false positives. Cần theo dõi cả số lượng lẫn **nguyên nhân**.

Taxonomy nguyên nhân FP:

- Path condition không khả thi.
- Guard/contract không được nhận diện.
- Library model sai hoặc thiếu.
- Alias/context bị hợp quá rộng.
- Sanitizer model quá thô.
- Exception/ownership semantics chưa được mô hình.
- Finding duplicate hoặc vị trí không đúng.
- Code thực sự nằm ngoài policy nhưng rule vẫn áp dụng.

### 12.1. FP rate cần denominator phù hợp

~~~text
Confirmed FP rate among reviewed findings =
  confirmed false positives / findings with final disposition
~~~

Không dùng toàn bộ finding chưa review làm FP. Cũng không loại unknown khỏi báo cáo mà không nêu tỷ lệ.

### 12.2. Track nguyên nhân để sửa tận gốc

Nếu nhiều FP do thiếu model cho cùng một API, thêm model được xác minh có thể giảm noise cho cả repository. Nếu chỉ suppress từng finding, số warning có thể giảm nhưng nguyên nhân vẫn còn và các call sites mới tiếp tục tạo FP.

### 12.3. FP confirmed khác “không muốn xử lý”

Một finding đúng nhưng chi phí sửa cao hoặc chưa có owner không phải false positive. Phân loại **accepted risk/deferred remediation** thay vì đổi nhãn để làm đẹp precision.

## 13. Theo dõi false negatives và giới hạn quan sát

Không có dashboard finding nào tự nhìn thấy lỗi scanner bỏ sót. Để theo dõi FN, cần nguồn ground truth hoặc kiểm tra độc lập:

- Regression fixtures positive.
- Bug/incident đã xác nhận.
- Security review và penetration test có liên quan.
- Code review phát hiện vấn đề scanner không báo.
- Benchmark corpus có nhãn.
- Mutation tests tạo biến thể lỗi có kiểm soát.

### 13.1. Không suy recall từ số warning

Số finding giảm có thể do ít bug hơn, nhưng cũng có thể do rule mất khả năng phát hiện. Nếu không có positive controls/benchmark định kỳ, không biết recall có giảm không.

### 13.2. Regression control theo category

Duy trì fixtures cho:

- Null dereference direct và interprocedural.
- SQL injection qua concatenation.
- PreparedStatement negative.
- Resource leak trên exceptional path.
- Bounds và overflow.
- Taint qua helper, field, collection và alias.
- Reflection/framework paths trong phạm vi tool hỗ trợ.

Chạy chúng khi nâng scanner, rule, JDK, dependency model hoặc build configuration.

### 13.3. Positive controls là một phần của trend

Ghi số positive controls pass/total theo version. Nếu một bản nâng cấp làm một nhóm positive fixture biến mất, cần điều tra trước khi coi số finding production giảm là cải thiện.

## 14. Scope drift: thay đổi phạm vi làm hỏng so sánh

Scope drift xảy ra khi hai lần scan không phân tích cùng phạm vi.

Ví dụ:

- Module worker không còn được include.
- Test source set bị loại.
- Generated classes không còn được đưa vào classpath.
- Package exclude được mở rộng.
- Scanner chỉ nhận source root thay vì cả compiled classes.
- Một profile Maven/Gradle không chạy ở branch mới.
- Repository chuyển module sang submodule mà config không cập nhật.

### 14.1. Theo dõi expected vs analyzed

Mỗi run nên lưu:

~~~text
Expected modules:
Expected source sets:
Expected source files/classes:
Expected rules:
Expected artifacts:
Analyzed modules:
Analyzed files/classes:
Executed rules:
Skipped targets:
Unresolved dependencies:
Timeout/truncation:
Completion status:
~~~

Nếu expected và analyzed khác nhau, đánh dấu **coverage change**. Không ghép điểm dữ liệu đó vào cùng chuỗi xu hướng mà không chú thích.

### 14.2. Tỷ lệ coverage

~~~text
Module coverage =
  analyzed required modules / expected required modules

Rule execution coverage =
  required rules completed / required rules configured

Target coverage =
  analyzed eligible targets / expected eligible targets
~~~

Các tỷ lệ này chỉ có ý nghĩa nếu expected set được định nghĩa độc lập và ổn định.

### 14.3. Coverage 100% không chứng minh rule chính xác

Coverage trả lời công cụ đã xử lý phạm vi được yêu cầu tới đâu, không trả lời nó phát hiện đúng tới đâu. Cần xem cùng precision/recall controls và completeness.

## 15. Scanner/rule/model drift: cùng code nhưng kết quả đổi

Giả sử cùng một commit Java, nhưng lần scan tuần này dùng scanner mới và thêm source model cho Spring request. Finding tăng không nhất thiết do code xấu đi.

Những biến cần theo dõi:

| Biến đổi | Tác động có thể có |
| --- | --- |
| Scanner version | Parser, data-flow engine, bug fixes |
| Rule version | Pattern, transfer function, severity |
| Rule profile | Rule bật/tắt, thresholds |
| Source/sink model | Tăng/giảm đường taint được nhận diện |
| Library summary | Nullness, side effects, sanitizer |
| JDK/source level | Semantics/parser/class resolution |
| Dependency version | API/implementation/contract thay đổi |
| Baseline/fingerprint algorithm | Mapping findings thay đổi |
| Suppression policy | Output/gate thay đổi |
| Scope/config | Số target được phân tích |

### 15.1. Không gộp tool upgrade vào code trend

Khi nâng scanner, nên chạy **cùng revision bằng cả phiên bản cũ và mới** nếu khả thi. Chênh lệch cho biết tác động analyzer/model; sau đó chạy phiên bản mới trên revision mới để xem tác động code.

Đây là thiết kế so sánh giúp tách hai nguồn thay đổi:

~~~text
Same code + old tool
Same code + new tool
New code + new tool
~~~

Từ đó phân loại:
- Old vs new tool trên cùng code: analyzer drift.
- Old code vs new code cùng tool: code drift.
- Các thay đổi config/model riêng: configuration drift.

### 15.2. Chạy song song để tạo cầu nối chuỗi thời gian

Nếu không thể giữ phiên bản cũ lâu dài, ít nhất tạo một giai đoạn overlap:

1. Chọn một revision cố định.
2. Chạy old/new tool cùng scope.
3. Export findings và metadata.
4. Review các finding mới/mất và fingerprint migrations.
5. Đặt baseline mới có mapping rõ.
6. Ghi **break in series** trên dashboard nếu metric không thể so trực tiếp.

## 16. Attribution: xác định nguyên nhân thay đổi

Một finding mới trong report có thể đến từ nhiều nguyên nhân. Nên có taxonomy attribution:

| Attribution | Bằng chứng gợi ý |
| --- | --- |
| **Code introduced** | Diff tạo đường lỗi mới, cùng analyzer/config và baseline hợp lệ |
| **Code refactor/exposed** | Thay đổi code làm lộ đường có thể tồn tại trước đó |
| **Analyzer improvement** | Cùng code, scanner/rule mới phát hiện thêm |
| **Model/config change** | Source/sink/library/scope/rule profile đổi |
| **Dependency/JDK change** | API/bytecode/contract thay đổi |
| **Fingerprint migration** | Finding cũ không match ID mới |
| **Duplicate merge/split** | Quy tắc grouping thay đổi |
| **Unknown attribution** | Chưa đủ bằng chứng |

### 16.1. Không kết luận introduced chỉ từ diff location

Một finding nằm trên dòng mới không luôn có nghĩa lỗi mới. Ví dụ, một helper cũ trả dữ liệu không tin cậy; PR mới chỉ thêm một call tới helper và sink. Đường nguy hiểm mới được kích hoạt bởi code mới, dù source dữ liệu cũ.

Ngược lại, finding tại dòng không đổi có thể xuất hiện do thay đổi callee hoặc model ở nơi khác.

### 16.2. Data-flow finding cần xem cả path

Với taint, thay đổi có thể ở:

- Source mới.
- Propagation qua helper.
- Field assignment.
- Sanitizer bị loại.
- Sink mới.
- Call graph target mới.
- Contract của thư viện thay đổi.

Attribution nên dựa trên **path diff** hoặc phân tích nguyên nhân tương đương, không chỉ primary location.

### 16.3. Khi không thể phân loại, giữ unknown

Không cần gán mọi finding vào introduced hoặc newly detected ngay lập tức. Một queue **needs attribution** là tốt hơn một nhãn sai làm hỏng thống kê.

## 17. Đọc trend qua nhiều release

Một bảng xu hướng có thể như sau:

| Release | Open đầu kỳ | Introduced | Newly detected | Resolved | Open cuối kỳ |
| --- | ---: | ---: | ---: | ---: | ---: |
| R1 | 300 | 25 | 0 | 20 | 305 |
| R2 | 305 | 18 | 12 | 35 | 300 |
| R3 | 300 | 14 | 30 | 40 | 304 |
| R4 | 304 | 10 | 2 | 55 | 261 |

Các số minh họa, giả định không có reopened/duplicate/FP adjustments. R3 có 30 newly detected có thể do rule/model cải tiến; dù open cuối kỳ vẫn tăng nhẹ, khả năng quan sát rủi ro có thể đã tốt hơn.

### 17.1. Đọc trend R3 đúng cách

- Introduced giảm từ 18 xuống 14.
- Resolved tăng từ 35 lên 40.
- Newly detected tăng do thay đổi analyzer/model (cần xác minh).
- Open inventory tăng 4.

Không thể kết luận “chất lượng code xấu đi” chỉ từ open inventory. Cũng không thể kết luận “đội làm tốt hơn” chỉ từ introduced giảm nếu scope giảm.

### 17.2. Chú thích sự kiện trên biểu đồ

Đánh dấu các mốc:

- Scanner upgrade.
- Rule profile change.
- New module onboarding.
- JDK migration.
- Dependency upgrade.
- Baseline migration.
- Suppression policy change.
- Major refactor/release.

Một biểu đồ không có event annotations dễ khiến người xem gán sai nguyên nhân.

## 18. Dashboard: bố cục đề xuất

Một dashboard có thể chia thành các vùng:

~~~text
A. Data validity
   Scan completion, expected/analyzed scope, rule coverage

B. Current inventory
   Open by severity/category/module, confirmed vs unknown

C. Flow over time
   Introduced, newly detected, resolved, reopened, suppressed

D. Aging and ownership
   Median/P90 age, overdue, ownerless, accepted-risk expiry

E. Detection quality
   TP/FP/unknown, positive-control pass, regression fixtures

F. Operations
   p50/p95 duration, peak memory, timeout/OOM, triage effort

G. Change attribution
   Code, analyzer, model, dependency, scope, fingerprint migration
~~~

Không cần đưa mọi metric vào một màn hình. Có thể dùng drill-down từ module → category → finding → evidence.

### 18.1. Màu sắc và trạng thái

Định nghĩa màu nhất quán, ví dụ:
- Đỏ: critical/high vượt policy.
- Vàng: overdue/needs attribution/unknown.
- Xanh: resolved được xác minh.
- Xám: out of scope/suppressed theo policy.

Không dùng màu xanh cho suppression nếu người xem có thể hiểu nhầm là bug đã sửa.

### 18.2. Dashboard cần hiển thị data freshness

Mỗi panel nên cho biết:
- Timestamp lần scan mới nhất.
- Revision được phân tích.
- Tool/config version.
- Completion status.
- Scope coverage.
- Số unknown hoặc unresolved attribution.

Một dashboard hiển thị số mới nhưng lấy từ scan cũ có thể gây quyết định sai.

## 19. Cảnh báo xu hướng và ngưỡng

Có thể đặt alert khi:

- Critical/high introduced tăng vượt ngưỡng.
- Finding quá SLA tăng.
- Reopen rate tăng.
- FP rate/unknown rate tăng mạnh sau nâng version.
- Module/rule coverage giảm.
- Timeout/OOM/completion failure tăng.
- Suppression hoặc accepted-risk quá hạn.
- Positive control bị fail.

### 19.1. Ngưỡng theo policy, không phải theo vanity metric

Ví dụ:

~~~text
Block PR if:
  new confirmed critical finding > 0
  OR required analysis incomplete

Warn if:
  high findings introduced exceed agreed threshold
  OR p95 scan time exceeds workflow budget

Escalate if:
  accepted risk expires without review
  OR required module coverage falls below policy
~~~

Ngưỡng thực tế cần được tổ chức thống nhất. Đây là mẫu minh họa, không phải chính sách mặc định.

### 19.2. Alert cần gắn với nguyên nhân có thể hành động

Alert “warning count tăng 20%” chưa đủ. Alert tốt hơn cho biết:
- Category nào tăng.
- Module nào thay đổi.
- Bao nhiêu finding introduced vs newly detected.
- Tool/rule/model có đổi không.
- Scan có complete không.
- Owner cần kiểm tra gì.

## 20. Ngăn tối ưu số liệu (metric gaming)

Khi một team bị đánh giá theo tổng warning, có động cơ làm giảm con số bằng những cách không cải thiện code.

Những cách làm sai thường gặp:

| Hành vi | Số liệu trông thế nào | Rủi ro thật |
| --- | --- | --- |
| Tắt rule gây nhiều warning | Tổng giảm | Mất khả năng phát hiện |
| Exclude module khó | Tổng giảm | Scope thiếu |
| Suppress hàng loạt | Open count giảm | Bug vẫn tồn tại |
| Đổi severity xuống thấp | Critical count giảm | Rủi ro bị che |
| Gộp finding quá rộng | Finding count giảm | Nhiều root causes bị ẩn |
| Không ghi reopened | Resolved tăng | Regression không được phản ánh |
| Bỏ run timeout | Thời gian trung bình giảm | Completion rate xấu bị giấu |
| Đổi denominator sang LOC lớn hơn | Density giảm | Absolute risk có thể tăng |
| Xóa baseline finding | New findings giảm | Mất lịch sử và trách nhiệm |
| Chỉ báo module xanh | Dashboard đẹp | Không biết module bị skip |

### 20.1. Nguyên tắc chống gaming

- Version hóa rule profile và scope.
- Không cho phép tự sửa baseline mà không có audit.
- Suppression cần lý do, owner và expiry.
- Hiển thị expected/analyzed coverage.
- Tách resolved khỏi suppressed/accepted.
- Báo absolute counts cùng normalized rates.
- Giữ lịch sử run thất bại.
- Duy trì positive regression controls.
- Review các thay đổi bất thường về rule/config.
- Không xếp hạng team bằng một tổng warning đơn lẻ.

### 20.2. Đừng biến metric thành mục tiêu duy nhất

Khi số warning là mục tiêu thưởng/phạt, người dùng có thể tối ưu số đo thay vì tối ưu chất lượng. Hãy dùng nhiều chỉ số cân bằng và yêu cầu evidence cho mọi trạng thái thay đổi.

## 21. Ví dụ Java legacy: cùng finding qua refactor

Revision cũ:

~~~java
final class UserRepository {
    String find(String name) {
        String sql =
                "SELECT id FROM users WHERE name = '" + name + "'";
        return execute(sql);
    }

    String execute(String sql) {
        return jdbcStatement.executeQuery(sql);
    }
}
~~~

Scanner báo SQL injection ở `executeQuery` hoặc tại lời gọi `execute(sql)` tùy cách định vị.

Revision mới tách helper:

~~~java
final class UserRepository {
    String find(String name) {
        String sql = buildQuery(name);
        return execute(sql);
    }

    String buildQuery(String name) {
        return "SELECT id FROM users WHERE name = '" + name + "'";
    }

    String execute(String sql) {
        return jdbcStatement.executeQuery(sql);
    }
}
~~~

Root cause vẫn là dữ liệu `name` được nối vào SQL. Nếu fingerprint chỉ dùng line number hoặc method signature cũ, dashboard có thể ghi:
- Finding cũ resolved.
- Finding mới introduced.

Điều này sai về mặt root cause. Cần path/symbol matching hoặc manual mapping để giữ identity khi refactor không sửa luồng nguy hiểm.

### 21.1. Refactor thật sự loại bỏ lỗi

~~~java
final class UserRepository {
    String find(String name) throws java.sql.SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (java.sql.PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, name);
            try (java.sql.ResultSet rows = statement.executeQuery()) {
                return rows.next() ? rows.getString("id") : null;
            }
        }
    }
}
~~~

Ở đây giá trị được bind, nên đường SQL injection qua concatenation đã được loại bỏ. Khi scanner scan đủ và oracle xác minh, finding cũ có thể được đánh dấu **resolved**.

Không nên chỉ xóa finding khỏi baseline; lưu liên kết từ finding cũ tới commit sửa và regression fixture.

## 22. Ví dụ phân biệt code introduced và newly detected

Giả sử cùng commit `A` được scan:

~~~text
Old scanner + old models:
  100 findings

New scanner + new models:
  112 findings

Difference on same code:
  8 newly detected legacy issues
  3 fingerprint remappings
  1 duplicate split
~~~

Sau đó commit `B` thêm code:

~~~text
New scanner + new models on commit B:
  116 findings

Delta from commit A:
  4 confirmed introduced findings
~~~

Không được báo 16 “bug mới do developer tạo”. Chỉ 4 được xác minh là introduced trong ví dụ; 8 là detection improvement và 4 còn lại là thay đổi mapping/grouping.

### 22.1. Giữ bảng attribution

| Change | Count | Interpretation |
| --- | ---: | --- |
| Newly detected legacy | 8 | Tool/model phát hiện thêm |
| Fingerprint remapped | 3 | Cùng issue, identity thay đổi |
| Duplicate split | 1 | Grouping đổi |
| Introduced on code B | 4 | Vi phạm do code mới đã xác minh |

Bảng này làm rõ lý do tổng finding tăng mà không đổ lỗi sai cho code mới.

## 23. Quản lý suppression, waiver và accepted risk theo thời gian

Một finding có thể không chặn build vì policy, nhưng phải giữ được lịch sử.

Metadata tối thiểu:

~~~text
Finding identity:
Status: SUPPRESSED / ACCEPTED_RISK
Reason:
Evidence/review reference:
Owner:
Approver:
Created date:
Expiry/review date:
Scope (file/rule/branch):
Compensating control:
Revalidation condition:
~~~

### 23.1. Suppression nên hẹp

Ưu tiên suppress theo finding/site cụ thể thay vì tắt rule toàn project. Nếu ngoại lệ rộng hơn cần có lý do và owner rõ.

### 23.2. Expiry tạo cơ chế xem xét lại

Khi API contract, dependency hoặc code path thay đổi, một suppression cũ có thể không còn hợp lệ. Đặt ngày review/expiry giúp tránh ngoại lệ tồn tại vô thời hạn.

### 23.3. Accepted risk vẫn thuộc inventory

Nếu một SQL injection đã xác nhận nhưng business chấp nhận rủi ro tạm thời, dashboard nên hiển thị nó trong **accepted risk**, không chuyển thành resolved. Báo riêng số accepted risk và thời hạn còn lại.

## 24. Quy trình vận hành theo chu kỳ

Một chu kỳ theo dõi legacy có thể:

1. Chạy scanner với scope/rule/config đã version hóa.
2. Kiểm tra completeness và metadata.
3. Normalize findings, fingerprint và deduplicate.
4. Match với baseline trước.
5. Phân loại introduced/newly detected/persisting/resolved/reopened.
6. Xác minh các trường hợp mới, unmatched hoặc risk cao.
7. Cập nhật owner, due date, accepted risk và suppression.
8. Tính inventory, flow, age, risk, quality và operations metrics.
9. Cập nhật dashboard kèm event annotations.
10. Review xu hướng và điều chỉnh kế hoạch remediation.
11. Lưu snapshot/report để tái hiện.
12. Chỉ tạo baseline mới khi có phê duyệt và mapping đầy đủ.

### 24.1. Baseline migration khi đổi tool

- Chạy old/new tool trên cùng revision nếu có thể.
- So findings theo category và source/sink.
- Map identity cũ/mới.
- Review findings xuất hiện/mất.
- Xác định break in series.
- Lưu baseline mới cùng version và evidence.
- Không tự động coi findings không match là resolved.

## 25. Theo dõi xu hướng theo team và module một cách công bằng

Module khác nhau có quy mô, độ phức tạp và exposure khác nhau. So sánh ranking đơn giản dễ gây hành vi sai.

Có thể phân tích theo:

- Vai trò module: API, domain, worker, adapter, test.
- Kích thước/complexity.
- Mức exposure và loại dữ liệu.
- Legacy age và tốc độ thay đổi.
- Rule/category.
- Scan coverage và mức confidence.
- Team ownership và khả năng remediation.

Không xếp hạng team theo số finding tuyệt đối mà không chuẩn hóa scope và rủi ro. Dashboard nên giúp **tìm nơi cần hỗ trợ**, không dùng một metric đơn lẻ để quy trách nhiệm.

### 25.1. So sánh cùng cohort

Nếu module A mới onboard tuần này còn module B đã được scan 12 tháng, so open count trực tiếp không công bằng. Dùng cohort theo thời gian onboard hoặc cùng số kỳ quan sát.

### 25.2. Tách code mới và legacy code

Một policy phổ biến là không cho **nợ mới** tăng trong code mới/changed code, đồng thời giảm dần nợ cũ. Nhưng cần định nghĩa changed code và interprocedural effects rõ; một PR nhỏ có thể tạo đường lỗi tới helper legacy không thay đổi.

## 26. Thay đổi code và nguyên nhân gốc trong data-flow analysis

Với rule cục bộ, finding thường nằm gần statement gây lỗi. Với taint, finding phụ thuộc cả source, propagation và sink. Chỉ xem file chứa sink không đủ để xác định nguyên nhân.

Ví dụ đường dữ liệu:

~~~text
HTTP parameter
  -> Controller argument
  -> Service helper
  -> mutable request field
  -> Repository query builder
  -> JDBC execution sink
~~~

Một PR có thể chỉ thay:
- Source model.
- Helper chuyển dữ liệu.
- Field mutation.
- Sink API.
- Sanitizer/validator.
- Dependency contract.

### 26.1. Path signature giúp attribution

Một path signature khái niệm có thể ghi:

~~~text
source identity
+ normalized call edges
+ relevant field/return propagation
+ sanitizer/guard decisions
+ sink identity
~~~

Khi path thay đổi, có thể so node/edge nào mới, mất hoặc đổi. Đây là dữ liệu hữu ích để phân loại introduced hay newly exposed.

### 26.2. Đừng chỉ nhìn diff của file sink

Nếu sink không đổi nhưng caller mới truyền dữ liệu untrusted, finding có thể được introduced do call path. Nếu sink file đổi nhưng đường dữ liệu đã tồn tại trước đó, thay đổi có thể chỉ là refactor.

## 27. Kiểm tra chất lượng dữ liệu xu hướng

Trước khi công bố dashboard, kiểm tra:

- Có run ID và revision không?
- Tool/rule/model versions có được lưu không?
- Expected/analyzed scope có đủ không?
- Scan completion status có hợp lệ không?
- Findings có normalized và deduplicated nhất quán không?
- Fingerprint algorithm version có ghi không?
- Unknown/unclassified có bị ép thành category khác không?
- Suppression/accepted risk có bị tính thành resolved không?
- Denominator có thay đổi định nghĩa không?
- Các event thay đổi config/tool có annotation không?
- Snapshot cũ có còn truy xuất được không?

Nếu một dữ liệu không đáp ứng điều kiện, đánh dấu **data quality warning** hoặc break in series thay vì vẽ tiếp một đường liên tục gây hiểu nhầm.

## 28. Bài tập thực hành có đáp án

### Bài A — Finding count giảm vì scope

Tuần 1 có 400 findings trên 10 module. Tuần 2 còn 280 findings nhưng chỉ phân tích 7 module.

**Câu hỏi:** Có thể kết luận chất lượng code cải thiện không?

**Đáp án:** Không. Scope thay đổi; cần kiểm tra ba module bị loại và đánh dấu coverage break. So sánh trên phần giao nhau của scope hoặc chạy lại đầy đủ.

### Bài B — Newly detected hay introduced?

Một scanner mới thêm model cho framework và phát hiện SQL injection đã tồn tại trong commit cũ.

**Đáp án:** **Newly detected**, không phải introduced bởi code mới. Ghi nguyên nhân analyzer/model change.

### Bài C — Suppression

Một finding critical được suppress vì chưa thể sửa trong release này.

**Câu hỏi:** Có tính là resolved không?

**Đáp án:** Không. Nó là **suppressed/accepted risk** nếu được phê duyệt; vẫn thuộc inventory và cần owner/expiry.

### Bài D — Refactor và fingerprint

Một finding dịch từ line 40 sang line 65 sau khi method được tách, source-to-sink path không đổi.

**Đáp án:** Có thể là cùng root cause. Không dùng line number làm identity duy nhất; match theo rule, symbol/path signature và review nếu cần.

### Bài E — Inventory reconciliation

Đầu kỳ có 200 open; trong kỳ có 15 introduced, 7 newly detected, 22 resolved, 2 reopened.

**Đáp án:**

~~~text
Open_end = 200 + 15 + 7 + 2 - 22
         = 202
~~~

Open inventory tăng 2. Nhưng introduced do code mới là 15, newly detected là 7 và resolved là 22; cần báo từng dòng.

### Bài F — Density và absolute count

Release A có 80 critical trên 80 KLOC. Release B có 90 critical trên 180 KLOC.

**Đáp án:** Density giảm từ 1.0 xuống 0.5/KLOC nhưng absolute critical count tăng 10. Không kết luận critical risk đã giảm chỉ từ density.

### Bài G — Scan timeout

Một scan báo 0 findings nhưng log có timeout ở interprocedural solver.

**Đáp án:** Run là **INCOMPLETE** theo rule/scope bị ảnh hưởng. Không cập nhật baseline như scan hoàn tất và không tính 0 finding là trạng thái sạch.

### Bài H — Scanner upgrade

Cùng revision có 100 findings với tool cũ và 112 với tool mới; 8 finding mới được xác minh là issue cũ, 3 là fingerprint remapping và 1 là duplicate split.

**Đáp án:** 8 là newly detected legacy, 3 remapping, 1 grouping change. Không gọi 12 trường hợp là lỗi do code mới.

### Bài I — Reopened

Một finding đã resolved sau khi thay PreparedStatement, nhưng tuần sau xuất hiện lại ở cùng sink.

**Đáp án:** Đánh dấu **reopened** sau khi xác minh code regression, scope và fingerprint. Kiểm tra có ai đổi query trở lại concatenation hoặc mapping bị sai.

### Bài J — Đánh giá xu hướng theo tuổi

Cohort tháng 1 có 40 finding, 30 resolved sau 30 ngày. Cohort tháng 2 có 60 finding nhưng mới quan sát 10 ngày.

**Đáp án:** Không so trực tiếp 75% với tỷ lệ tháng 2 hiện tại. So ở cùng age window, ví dụ trạng thái sau 30 ngày.

### Bài K — Rule profile thay đổi

Tuần này team tắt rule resource leak vì nhiều warning, tổng open giảm 90.

**Đáp án:** Đây là **configuration drift**, không phải resolved. Giữ metadata rule profile và báo coverage change; không dùng số giảm để tuyên bố giảm nợ.

### Bài L — Root cause và nhiều findings

Một nguồn taint duy nhất chảy tới ba sink. Scanner báo ba findings, sau refactor gộp thành một.

**Đáp án:** Finding-level count giảm do dedup/grouping. Root-cause count có thể không đổi. Cần báo cả hai hoặc cố định một unit cho trend.

### Bài M — Introduced qua caller cũ

Helper legacy nhận một String và đưa vào SQL. PR mới thêm endpoint gọi helper với HTTP input, helper/sink file không đổi.

**Đáp án:** Có thể là introduced exposure/path do call graph mới, dù dòng sink cũ không đổi. Cần phân tích source-to-sink path và attribution theo code change.

### Bài N — Suppression hết hạn

Một accepted risk đã hết hạn nhưng finding vẫn bị suppress.

**Đáp án:** Tạo governance alert, xem xét lại risk và gỡ/renew suppression theo phê duyệt. Không âm thầm coi nó đã biến mất.

### Bài O — Đề xuất dashboard

Đội chỉ có biểu đồ total warnings theo tuần.

**Yêu cầu:** Đề xuất tối thiểu sáu panel bổ sung.

**Gợi ý đáp án:** Scan completeness/scope; introduced vs newly detected vs resolved; open theo severity/category; age/overdue/ownerless; FP/unknown/positive controls; suppressions/accepted-risk expiry; tool/rule/model changes; duration/memory/timeout.

## 29. Checklist theo dõi xu hướng đáng tin cậy

1. **Mỗi scan có run ID, revision, timestamp và trạng thái complete?**
2. Tool, rule, model, JDK, dependency và config versions có được lưu?
3. Expected scope có được cố định và đối chiếu analyzed scope?
4. Baseline có được tạo từ scan hoàn tất và có thể truy xuất?
5. Finding identity có ổn định qua refactor và có version?
6. Introduced, newly detected, resolved, reopened, suppressed và accepted risk có tách riêng?
7. Fingerprint migration và duplicate merge/split có được audit?
8. Absolute counts có đi cùng denominator/rate phù hợp?
9. Severity/category/age/owner được theo dõi riêng?
10. FP/unknown có được phân loại theo nguyên nhân?
11. Positive regression controls có chạy sau tool/rule/model changes?
12. Timeout, OOM, skipped, unresolved và partial paths có hiện rõ?
13. Thay đổi tool/scope/denominator có annotation hoặc break in series?
14. Suppression có reason, owner, approver và expiry?
15. Dashboard có thể drill-down tới evidence và run metadata?
16. Không xếp hạng team hoặc tuyên bố cải thiện chỉ từ tổng warning?
17. Mọi kết luận có giới hạn đúng theo scope và bằng chứng?

## 30. Ghi nhớ

- **Theo dõi xu hướng cần lịch sử và metadata**, không chỉ tổng warning của lần scan gần nhất.
- **Introduced khác newly detected:** một tool/model mới có thể phát hiện nợ cũ mà không có code mới tạo lỗi.
- **Resolved khác suppressed/accepted risk:** chỉ ghi resolved khi vi phạm đã được sửa và xác minh.
- **Fingerprint không nên chỉ dựa line number**; dùng rule, symbol, operation, source/sink path và review khi refactor lớn.
- **Báo số tuyệt đối cùng tỷ lệ:** denominator thay đổi có thể làm mật độ đẹp hơn trong khi số critical tăng.
- **Theo dõi inventory, flow, age, risk, quality, coverage và operations** để hiểu cả số lượng lẫn nguyên nhân.
- **Scope/tool/config drift phải được phát hiện:** module bị skip, rule bị tắt, timeout hoặc fingerprint migration có thể tạo xu hướng giả.
- **Giữ positive controls và ground truth độc lập** để phát hiện khả năng rule suy giảm, kể cả khi warning count giảm.
- **Suppression và accepted risk cần owner, lý do và expiry**, không được dùng như cách xóa nợ khỏi lịch sử.
- Trong dự án Java legacy, mục tiêu là giảm rủi ro có bằng chứng qua từng chu kỳ; **một dashboard đẹp không thay thế việc sửa lỗi, duy trì coverage và giải thích đúng nguyên nhân thay đổi**.
