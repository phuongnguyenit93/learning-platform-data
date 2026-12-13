# Theo dõi tỷ lệ phát hiện được xác nhận và tỷ lệ báo sai

Static analysis và continuous inspection tạo ra các finding để nhóm kiểm tra rủi ro, lỗi tiềm ẩn và vấn đề bảo trì. Tuy nhiên, không phải finding nào cũng là vấn đề thật trong ngữ cảnh của dự án. Một rule có thể phát hiện đúng mẫu cú pháp nhưng cảnh báo không áp dụng cho luồng dữ liệu cụ thể; một cấu hình thiếu context có thể tạo nhiều cảnh báo sai; hoặc nhiều finding có thể cùng mô tả một nguyên nhân. Nếu chỉ đếm số cảnh báo, nhóm không biết công cụ đang giúp phát hiện vấn đề hay đang tạo thêm công việc phân loại.

Để đánh giá chất lượng feedback, cần theo dõi **tỷ lệ phát hiện được xác nhận** và **tỷ lệ báo sai** dựa trên kết quả review có ghi nhận. Tỷ lệ phát hiện được xác nhận cho biết trong số finding đã được xác minh, bao nhiêu finding thực sự đúng và áp dụng. Tỷ lệ báo sai cho biết bao nhiêu finding đã được xác minh là không đúng hoặc không áp dụng. Hai tỷ lệ này cần có mẫu số rõ ràng, trạng thái chưa phân loại riêng và được phân tích theo rule, severity, ngôn ngữ, project và phiên bản analyzer.

Trong module **Continuous Inspection Fundamentals**, các rule, quality profile, quality gate và measures như coverage, duplication, complexity cung cấp dữ liệu để cải tiến. Theo dõi chất lượng phát hiện giúp nhóm quyết định rule nào hữu ích, rule nào cần tinh chỉnh, trường hợp nào cần context bổ sung và ngoại lệ nào cần quản lý. Mục tiêu không phải làm số cảnh báo giảm bằng mọi giá, mà là tăng độ tin cậy và khả năng hành động của mỗi finding.

## 1. Vì sao cần xác nhận finding?

Một finding là kết quả của rule hoặc analyzer trên source và cấu hình cụ thể. Nó là tín hiệu cần xem xét, không phải lúc nào cũng là kết luận đã được chứng minh.

Ví dụ:

- Rule phát hiện dữ liệu có vẻ đi vào câu lệnh SQL mà không được parameterize. Review cho thấy giá trị đã được giới hạn qua một API an toàn mà analyzer không nhận diện được.
- Rule cảnh báo tài nguyên có thể không được đóng. Review xác nhận framework tự quản lý vòng đời tài nguyên theo contract.
- Rule phát hiện đoạn mã trùng. Hai đoạn thực sự cùng logic và nên dùng chung; đây là finding đúng.
- Rule phát hiện complexity cao. Metric được tính đúng và cấu trúc thật sự khó kiểm thử; đây là finding đúng dù chưa gây bug.
- Một rule cảnh báo code generated. Finding có thể đúng theo cú pháp nhưng không thuộc phạm vi source mà nhóm muốn đánh giá trực tiếp; cần phân loại theo chính sách scope.

Nếu nhóm không xác nhận finding, các số liệu như “1.000 issue được phát hiện” không nói được bao nhiêu vấn đề có thật, bao nhiêu là nhiễu và developer mất bao lâu để xử lý.

### 1.1. Xác nhận tính đúng khác với quyết định sửa ngay

Một finding có thể là đúng nhưng chưa cần sửa trong PR hiện tại. Ví dụ, code smell là có thật nhưng rủi ro thấp; nhóm có thể tạo debt item để xử lý sau. Ngược lại, một finding có thể là false positive vì điều kiện rule không áp dụng.

Vì vậy, cần tách hai câu hỏi:

1. **Validation:** finding có đúng và áp dụng trong ngữ cảnh mã này không?
2. **Resolution:** nhóm quyết định sửa, chấp nhận rủi ro, hoãn, hay áp dụng ngoại lệ như thế nào?

Không được gán “false positive” chỉ vì nhóm quyết định chưa sửa. “Won't fix” hoặc “accepted risk” có thể vẫn là finding đúng.

## 2. Định nghĩa các trạng thái xác nhận

Để tính tỷ lệ nhất quán, nhóm cần dùng một bộ nhãn thống nhất. Tên nhãn trong công cụ có thể khác; điều quan trọng là định nghĩa và cách sử dụng không mơ hồ.

| Nhãn xác nhận | Ý nghĩa | Tính vào mẫu số đã xác minh? |
|---|---|---|
| True positive (TP) / Confirmed | Finding phản ánh vấn đề có thật và áp dụng cho code/context đang xét | Có, tử số tỷ lệ xác nhận |
| False positive (FP) / False alarm | Rule kích hoạt nhưng vấn đề không tồn tại hoặc không áp dụng trong ngữ cảnh cụ thể | Có, tử số tỷ lệ báo sai |
| Duplicate | Finding trùng với một finding khác đã ghi nhận cùng một vấn đề | Xử lý theo quy tắc deduplication; không đếm như finding độc lập nếu đã gộp |
| Out of scope / Not applicable | Finding nằm ngoài phạm vi đo đã thống nhất, ví dụ generated/vendor code được loại theo policy | Báo riêng; không tự động tính là FP |
| Unresolved / Needs investigation | Chưa đủ bằng chứng để kết luận đúng hay sai | Không đưa vào mẫu số đã xác minh; phải báo riêng |
| Accepted risk / Won't fix | Finding đúng nhưng được chấp nhận hoặc hoãn theo quyết định có trách nhiệm | Là TP về tính đúng; resolution theo dõi riêng |
| Fixed | Finding đúng đã được sửa và xác minh lại | Là trạng thái resolution, không phải nhãn xác nhận ban đầu |

### 2.1. Không đồng nhất false positive với accepted risk

False positive nghĩa là cảnh báo không phản ánh vấn đề áp dụng. Accepted risk nghĩa là vấn đề có thật nhưng người có thẩm quyền chấp nhận rủi ro trong bối cảnh cụ thể. Nếu gộp hai loại này, tỷ lệ báo sai sẽ bị thổi phồng và nhóm mất khả năng biết rule có chính xác không.

### 2.2. Không đồng nhất duplicate với false positive

Duplicate thường là một finding lặp lại cùng một vấn đề hoặc cùng một vị trí được báo từ nhiều rule/run. Nó có thể là một vấn đề thật. Cần deduplicate theo định danh ổn định trước khi tính tỷ lệ, hoặc báo riêng số bản ghi trùng và số finding duy nhất.

### 2.3. Tách validation status và resolution status

Một mô hình dữ liệu hữu ích có hai trường độc lập:

```text
validation_status:
  confirmed | false_positive | unresolved | out_of_scope

resolution_status:
  open | fixed | accepted_risk | won't_fix | deferred
```

Ví dụ, một issue có `validation_status=confirmed` và `resolution_status=accepted_risk`. Một issue khác có `validation_status=false_positive` và resolution tương ứng là suppressed/closed theo quy trình. Không dùng một trạng thái duy nhất để diễn đạt cả hai chiều.

## 3. Tính tỷ lệ phát hiện được xác nhận

Trong vận hành static analysis, một cách đo thực tế là tỷ lệ finding được xác nhận đúng trong số finding đã được review và kết luận.

Gọi:

- (TP): số finding được xác nhận là đúng và áp dụng.
- (FP): số finding được xác nhận là báo sai.
- (U): số finding chưa kết luận.
- (D): số bản ghi trùng đã được loại khỏi tập finding duy nhất.

Tỷ lệ phát hiện được xác nhận (confirmed finding rate) được tính:

\[
\text{Confirmed Rate} = \frac{TP}{TP+FP}\times 100\%
\]

Mẫu số chỉ gồm finding duy nhất đã được xác minh là đúng hoặc sai. Finding chưa kết luận không được âm thầm coi là đúng hay sai.

### 3.1. Ví dụ tính tỷ lệ xác nhận

Một nhóm review 120 finding duy nhất:

- 84 finding được xác nhận là vấn đề thật.
- 21 finding được xác nhận là báo sai.
- 15 finding chưa đủ bằng chứng để kết luận.

Khi đó:

\[
\text{Confirmed Rate} = \frac{84}{84+21}\times 100\% = 80\%
\]

Kết quả là 80% trong số finding đã được xác minh. Không nên tính (84/120=70\%) rồi gọi đó là confirmed rate, vì 15 finding chưa kết luận không thuộc nhóm đã xác minh. Có thể báo thêm tỷ lệ chưa kết luận để người đọc hiểu độ bao phủ review.

### 3.2. Tỷ lệ review/adjudication coverage

Để biết kết quả 80% đại diện cho bao nhiêu finding, theo dõi thêm:

\[
\text{Review Coverage} = \frac{TP+FP}{N_{unique}}\times 100\%
\]

Trong đó (N_{unique}) là tổng finding duy nhất nằm trong phạm vi cần xác nhận. Với ví dụ trên, review coverage là (105/120=87,5\%). Còn 12,5% chưa có kết luận.

Nếu chỉ công bố confirmed rate mà không nói review coverage, một nhóm có thể review vài finding dễ nhất và báo tỷ lệ rất cao trong khi phần lớn cảnh báo chưa được kiểm tra.

## 4. Tính tỷ lệ báo sai và phân biệt thuật ngữ thống kê

Trong nhiều nhóm phát triển, “tỷ lệ báo sai” được dùng để nói phần finding đã review nhưng bị xác định là false positive. Với cùng tập finding đã xác minh, tỷ lệ này là:

\[
\text{False Report Rate} = \frac{FP}{TP+FP}\times 100\%
\]

Nếu mọi finding đã xác minh đều được phân loại đầy đủ thành TP hoặc FP, thì:

\[
\text{False Report Rate} = 100\% - \text{Confirmed Rate}
\]

Trong ví dụ trước:

\[
\text{False Report Rate} = \frac{21}{84+21}\times 100\% = 20\%
\]

### 4.1. Đây không nhất thiết là false positive rate theo định nghĩa thống kê cổ điển

Trong thống kê phân loại, false positive rate (FPR) thường được định nghĩa:

\[
\text{FPR} = \frac{FP}{FP+TN}\times 100\%
\]

Trong đó (TN) là trường hợp âm tính thật: các trường hợp không có vấn đề và hệ thống cũng không báo finding. Với static analysis, nhóm thường chỉ review các finding đã được công cụ báo. Nhóm không có nhãn cho toàn bộ vị trí mà công cụ không báo, nên thường không biết (TN) và không thể tính classical FPR chỉ từ issue list.

Do đó, khi báo cáo từ finding triage, nên dùng tên rõ như **tỷ lệ finding bị xác nhận là báo sai** hoặc **false discovery proportion trên tập finding đã review**. Nếu tổ chức gọi chỉ số này là “false positive rate”, phải ghi công thức và mẫu số ngay cạnh để tránh hiểu nhầm.

### 4.2. Không thể suy ra recall chỉ từ finding được báo

Recall/sensitivity cần biết cả vấn đề thật mà công cụ phát hiện và vấn đề thật mà công cụ bỏ sót:

\[
\text{Recall} = \frac{TP}{TP+FN}\times 100\%
\]

Trong đó (FN) là vấn đề thật nhưng công cụ không phát hiện. Để ước lượng FN, nhóm cần một tập ground truth độc lập như audit thủ công có hệ thống, defect đã biết, benchmark hoặc seeded test cases. Không thể tính recall bằng cách chỉ review những finding đã được scanner tạo ra.

## 5. Chọn đơn vị đo và mẫu số nhất quán

Trước khi xây dashboard, phải xác định đang đếm finding, issue, clone group, rule violation hay bản ghi cảnh báo.

### 5.1. Finding duy nhất hay bản ghi finding?

Một lỗi có thể được báo:

- Trong nhiều lần scan của cùng commit.
- Trên nhiều branch hoặc PR.
- Bởi nhiều rule có liên quan.
- Ở nhiều vị trí nhưng cùng nguyên nhân gốc.
- Lặp lại do scanner gửi lại hoặc integration tạo duplicate record.

Nếu đếm mọi bản ghi như finding độc lập, tỷ lệ có thể bị chi phối bởi số lần chạy hoặc cách integration lưu issue. Hãy chọn một đơn vị ổn định, ví dụ unique finding trong một analysis snapshot hoặc unique issue lifecycle, rồi giữ định nghĩa đó xuyên suốt báo cáo.

### 5.2. Định danh finding

Có thể kết hợp project key, rule key, component/file, vị trí/symbol, message fingerprint và source revision để tạo identity. Không nên chỉ dùng line number vì dòng có thể dịch chuyển sau khi sửa. Công cụ có thể cung cấp issue key hoặc fingerprint ổn định; ưu tiên dùng định danh chính thức khi có.

### 5.3. Xử lý finding trùng

Quy định trước cách deduplicate:

- Cùng issue key ở nhiều lần scan có thể là một issue lifecycle.
- Cùng rule và cùng code location trong cùng analysis có thể là một finding.
- Hai vị trí clone khác nhau có thể là một duplication group hoặc nhiều location tùy cách công cụ định nghĩa.
- Hai rule khác nhau cùng báo một root cause cần giữ liên kết nhưng tránh đếm trùng khi mục tiêu đo là số vấn đề độc lập.

Nếu cần, báo song song số raw alerts và số unique findings để không làm mất thông tin vận hành.

## 6. Quy trình xác nhận finding có thể lặp lại

Tỷ lệ chỉ đáng tin khi cách xác nhận nhất quán. Nhóm cần quy trình triage có tiêu chí và người chịu trách nhiệm.

### 6.1. Tiếp nhận và chuẩn hóa

Khi finding được tạo:

1. Ghi project, commit SHA, analysis task và scanner/analyzer version.
2. Lưu rule key, severity, file/symbol, message và fingerprint.
3. Xác định finding thuộc new code hay overall code.
4. Deduplicate theo quy tắc đã thống nhất.
5. Đưa finding vào hàng đợi triage với owner hoặc nhóm phụ trách.

### 6.2. Review bằng chứng

Người xác nhận cần đọc rule description, vị trí mã, caller/callee, data flow và context thực thi. Với security finding, xem source/sink, trust boundary và khả năng khai thác. Với code smell, xem tác động bảo trì. Với coverage/duplication/complexity, xem cách tính và phạm vi đo.

Không xác nhận chỉ dựa trên tên rule hoặc màu severity. Nếu thiếu context, ghi unresolved và yêu cầu thêm bằng chứng.

### 6.3. Phân loại và ghi lý do

Mỗi quyết định cần có:

- Nhãn validation.
- Lý do ngắn và cụ thể.
- Bằng chứng trong code/config/test.
- Người xác nhận và thời điểm.
- Rule/analyzer version và revision đã xem.
- Resolution hoặc bước tiếp theo.

Ví dụ lý do false positive: “Giá trị được truyền vào query qua prepared statement tại repository method; rule không theo được wrapper API nội bộ.” Lý do như “không cần sửa” không đủ để kết luận false positive.

### 6.4. Adjudication khi có bất đồng

Nếu developer và reviewer không thống nhất, chuyển finding cho maintainer hoặc rule owner. Với finding security hoặc rủi ro cao, cần reviewer chuyên môn. Không tự động coi finding là FP chỉ vì tác giả PR không đồng ý.

### 6.5. Cập nhật trạng thái sau sửa

Khi finding được sửa, chạy lại scanner trên commit mới và xác nhận issue đã biến mất hoặc chuyển trạng thái theo đúng behavior của công cụ. Không đóng issue chỉ vì developer nói đã sửa; cũng không dùng việc finding biến mất sau exclusion như bằng chứng code đã được sửa.

## 7. Phân tầng tỷ lệ theo rule và ngữ cảnh

Một tỷ lệ tổng hợp cho toàn project có thể che giấu rule rất chính xác và rule tạo nhiều nhiễu. Nên phân tích theo các chiều sau:

| Chiều phân tích | Câu hỏi cần trả lời |
|---|---|
| Rule key | Rule nào có tỷ lệ xác nhận thấp hoặc cao? |
| Severity | Finding mức cao có được xác nhận thường xuyên không? |
| Language/framework | Rule có hoạt động khác nhau giữa ngôn ngữ/phiên bản không? |
| Project/module | Context của project nào tạo nhiều false alarm? |
| Analyzer version | Sau nâng cấp, tỷ lệ và phân bố finding thay đổi ra sao? |
| Quality profile | Parameter/profile nào tạo kết quả khác nhau? |
| New code/legacy code | Tỷ lệ có khác giữa code mới và code cũ không? |
| Source category | Generated, test, production hoặc adapter code có khác nhau không? |
| Time period | Tỷ lệ có cải thiện sau khi tinh chỉnh rule không? |

### 7.1. Không gộp các nhóm không tương đương

Một rule security có thể cần ngưỡng chấp nhận false positive thấp hơn rule style. Gộp chúng thành một tỷ lệ chung có thể làm kết quả đẹp lên nhờ số lượng code smell lớn nhưng che đi false alarm ở rule security. Báo cáo nên có tổng quan và breakdown theo nhóm rủi ro.

### 7.2. So sánh cùng phiên bản và cùng scope

Khi đánh giá trước/sau, ghi rõ analyzer version, rule parameters, profile, exclusions và project scope. Nếu các yếu tố này thay đổi, ghi nhận chúng và tránh kết luận thay đổi tỷ lệ chỉ do rule được cải thiện.

### 7.3. Theo dõi tuổi của finding chưa phân loại

Tỷ lệ unresolved cao hoặc tồn tại lâu làm giảm độ tin cậy của số liệu. Theo dõi số lượng và tuổi của unresolved findings, đồng thời đặt SLA triage theo severity/risk.

## 8. Ví dụ tính toán trên một đợt review

Giả sử một project có 200 raw alert trong một kỳ. Sau deduplication còn 180 finding duy nhất. Nhóm đã review 150 finding và phân loại:

| Kết quả review | Số lượng |
|---|---:|
| Confirmed true positive | 105 |
| False positive | 30 |
| Unresolved | 15 |
| Chưa review | 30 |
| Tổng unique findings | 180 |

Tỷ lệ phát hiện được xác nhận trong nhóm đã adjudicate:

\[
\frac{105}{105+30}\times 100\% \approx 77,8\%
\]

Tỷ lệ báo sai trong nhóm đã adjudicate:

\[
\frac{30}{105+30}\times 100\% \approx 22,2\%
\]

Review coverage:

\[
\frac{105+30}{180}\times 100\% = 75\%
\]

Unresolved share:

\[
\frac{15}{180}\times 100\% \approx 8,3\%
\]

Kết luận phù hợp là: trong 135 finding đã được xác minh, 77,8% được xác nhận và 22,2% bị xác định là báo sai; 75% tổng finding duy nhất đã được adjudicate, còn 8,3% đang unresolved và 16,7% chưa được review. Không nên nói “scanner có độ chính xác 77,8% trên toàn bộ 180 finding” vì 45 finding chưa có kết luận.

## 9. Lấy mẫu khi không thể review toàn bộ findings

Với repository lớn, review mọi finding có thể tốn nhiều thời gian. Nhóm có thể lấy mẫu, nhưng cách chọn mẫu quyết định kết quả có đại diện hay không.

### 9.1. Lấy mẫu ngẫu nhiên

Chọn finding ngẫu nhiên từ một tập đã xác định giúp giảm thiên lệch chọn những cảnh báo dễ phân loại. Cần ghi lại phương pháp, kích thước mẫu, thời gian và phạm vi.

### 9.2. Lấy mẫu phân tầng

Chia finding theo rule, severity, ngôn ngữ hoặc project rồi lấy mẫu trong từng nhóm. Cách này bảo đảm rule ít xuất hiện hoặc severity cao vẫn được kiểm tra.

Nếu tỷ lệ mẫu giữa các tầng khác nhau, không lấy trung bình đơn giản các tỷ lệ tầng để đại diện toàn bộ. Có thể tính tỷ lệ có trọng số theo số finding trong từng tầng:

\[
\hat{p} = \sum_{h=1}^{H} W_h\hat{p}_h
\]

Trong đó (W_h) là tỷ trọng của tầng (h) trong tổng population và \hat{p}_h là tỷ lệ xác nhận của mẫu tầng đó. Cần lưu phương pháp chọn mẫu và trọng số.

### 9.3. Tránh chỉ review finding nghiêm trọng hoặc dễ thấy

Nếu chỉ review critical findings, kết quả chỉ đại diện cho nhóm critical. Nếu chỉ chọn finding developer đã sửa, mẫu có thể thiên về issue dễ xác nhận. Hãy nêu rõ population mà chỉ số đại diện.

### 9.4. Cỡ mẫu và độ bất định

Tỷ lệ từ 10 finding dao động mạnh hơn tỷ lệ từ hàng trăm finding. Khi công bố tỷ lệ theo rule ít finding, hiển thị cả số lượng như `4/5` thay vì chỉ ghi `80%`. Với quyết định quan trọng, có thể tính khoảng tin cậy nhị thức (ví dụ Wilson interval) và tránh so sánh các tỷ lệ nhỏ như thể chúng chính xác tuyệt đối.

## 10. Thiết kế dashboard và báo cáo

Dashboard nên giúp người đọc biết tỷ lệ, mẫu số, độ bao phủ review và xu hướng. Một bảng cơ bản:

| Rule | TP | FP | Unresolved | Reviewed | Confirmed rate | False report rate |
|---|---:|---:|---:|---:|---:|---:|
| RULE-A | 42 | 8 | 3 | 50 | 84,0% | 16,0% |
| RULE-B | 18 | 12 | 5 | 30 | 60,0% | 40,0% |
| RULE-C | 9 | 1 | 0 | 10 | 90,0% | 10,0% |

Các số trên chỉ là ví dụ. Với RULE-C, mẫu chỉ có 10 finding nên không nên kết luận rule tốt hơn RULE-A chỉ dựa vào 90%. Cần xem khoảng thời gian, scope, severity và mức độ đại diện.

### 10.1. Những trường nên hiển thị

- Số finding raw và unique sau deduplication.
- Số TP, FP, unresolved, out-of-scope và duplicate.
- Confirmed rate và false report rate cùng công thức.
- Review coverage và tuổi unresolved.
- Breakdown theo rule/severity/project/version.
- Khoảng thời gian và commit/analysis scope.
- Ghi chú về profile, baseline hoặc analyzer version thay đổi.

### 10.2. Hiển thị xu hướng theo thời gian

Theo dõi theo tuần/tháng hoặc theo release. Nên dùng cửa sổ thời gian đủ lớn để tránh dao động do ít finding. Đánh dấu thời điểm nâng cấp analyzer, thay đổi profile hoặc rollout rule để giải thích bước nhảy trong biểu đồ.

### 10.3. Không chỉ hiển thị một điểm tổng

Một điểm số duy nhất có thể che đi rule có false alarm cao. Cung cấp drill-down từ tổng quan tới rule, finding và lý do adjudication để người phụ trách có thể hành động.

## 11. Dùng kết quả để cải thiện rule và quality profile

Tỷ lệ báo sai cao là tín hiệu cần điều tra, không tự động là lý do tắt rule. Có thể có nhiều nguyên nhân:

- Rule quá rộng hoặc parameter chưa phù hợp.
- Analyzer không hiểu framework/API nội bộ.
- Source/binary/report hoặc symbol resolution không đầy đủ.
- Generated code hoặc vendor code chưa được phân loại đúng.
- Rule đúng nhưng message/context chưa đủ để developer hiểu.
- Người review chưa thống nhất tiêu chí xác nhận.
- Finding trùng hoặc mapping sai làm số liệu bị lệch.

### 11.1. Chọn hành động theo nguyên nhân

| Nguyên nhân | Hành động phù hợp |
|---|---|
| Parameter quá rộng | Tinh chỉnh parameter và thử trên project đại diện |
| Thiếu context framework | Bổ sung model/configuration hoặc cập nhật analyzer nếu hỗ trợ |
| Generated code lẫn vào scope | Sửa source classification hoặc exclusion hẹp có owner |
| Message khó hiểu | Cải thiện hướng dẫn, ví dụ và triage playbook |
| Finding duplicate | Sửa deduplication/integration identity |
| Tiêu chí review không nhất quán | Chuẩn hóa taxonomy và đào tạo reviewer |
| Analyzer regression | Pin/rollback phiên bản hoặc báo vendor, giữ bằng chứng |

### 11.2. Không tắt rule chỉ vì tỷ lệ báo sai cao trong mẫu nhỏ

Nếu một rule chỉ có 4 finding và 2 bị xác định FP, tỷ lệ báo sai là 50% nhưng mẫu quá nhỏ để kết luận rộng. Cần xem mức độ nghiêm trọng, loại project, độ đại diện của mẫu và khả năng cải thiện rule.

### 11.3. Rule có false positive nhưng vẫn hữu ích

Một rule security có thể có false positive nhất định nhưng vẫn phát hiện vấn đề nghiêm trọng mà nhóm không muốn bỏ lỡ. Quyết định giữ/tắt rule phải cân bằng giá trị phát hiện, chi phí triage và mức rủi ro bị bỏ sót. Không tối ưu tỷ lệ xác nhận bằng cách loại bỏ mọi rule khó.

## 12. Tỷ lệ xác nhận không đo được vấn đề bị bỏ sót

Một analyzer có thể có confirmed rate cao nhưng chỉ phát hiện một phần nhỏ các vấn đề thực tế. Ví dụ, scanner chỉ báo 10 finding và cả 10 đều đúng; confirmed rate là 100%, nhưng nó có thể bỏ sót nhiều lỗi khác.

Để đánh giá khả năng phát hiện (recall), cần nguồn ground truth độc lập:

- Audit thủ công một mẫu code không dựa trên scanner findings.
- Benchmark có nhãn lỗi đã biết.
- Test cases có chủ đích mô phỏng pattern lỗi.
- Review chuyên sâu sau incident hoặc defect đã xác nhận.
- Kiểm tra chéo với công cụ/phương pháp độc lập.

Sau đó mới có thể ước lượng TP và FN trong tập được đánh giá. Cần ghi rõ ground truth, phạm vi và giới hạn của phương pháp.

### 12.1. Kết hợp precision và recall

Khi có đủ dữ liệu, precision/confirmed rate và recall bổ sung cho nhau:

- Precision cao: finding được báo thường đúng.
- Recall cao: phần lớn vấn đề trong tập ground truth được phát hiện.
- Precision cao nhưng recall thấp: ít báo sai nhưng có thể bỏ sót nhiều vấn đề.
- Recall cao nhưng precision thấp: phát hiện được nhiều vấn đề nhưng tạo nhiều cảnh báo cần loại bỏ.

Không thể chọn một chỉ số duy nhất để đại diện cho chất lượng analyzer.

## 13. Quản trị dữ liệu và tính toàn vẹn của số liệu

Số liệu chỉ đáng tin khi trace được nguồn và không bị thay đổi tùy tiện.

### 13.1. Lưu metadata tối thiểu

Mỗi finding hoặc adjudication nên liên kết với:

- Project/repository và module.
- Commit SHA, branch/PR và analysis task ID.
- Rule key, severity, analyzer version và profile.
- Finding fingerprint hoặc issue key.
- File/symbol/location tại thời điểm phân tích.
- Validation label, resolution label và reason.
- Reviewer/owner, timestamp và lịch sử thay đổi nhãn.

Không lưu secret hoặc dữ liệu nhạy cảm không cần thiết trong record. Nếu source context có thông tin nhạy cảm, chỉ lưu reference được kiểm soát và tuân theo chính sách truy cập.

### 13.2. Giữ lịch sử thay đổi nhãn

Nếu một finding ban đầu được gắn FP rồi sau đó xác minh là TP, cần lưu cả lịch sử và lý do thay đổi. Không ghi đè nhãn cũ mà không có audit trail; điều này giúp hiểu vì sao tỷ lệ của kỳ trước được điều chỉnh.

### 13.3. Đóng băng định nghĩa metric

Ghi rõ công thức, đơn vị, cách deduplicate, cách xử lý unresolved và phạm vi population. Nếu định nghĩa thay đổi, version metric hoặc đánh dấu mốc thay đổi trên dashboard. Không nối hai chuỗi số liệu khác định nghĩa thành một xu hướng liền mạch.

## 14. Tránh thiên lệch và hành vi tối ưu sai

Khi tỷ lệ xác nhận trở thành KPI, nhóm có thể vô tình tạo hành vi không mong muốn:

- Reviewer gắn TP cho finding mà không điều tra để tăng tỷ lệ.
- Developer suppress finding để giảm số FP.
- Rule owner tắt rule có tỷ lệ thấp thay vì cải thiện.
- Nhóm chỉ review finding dễ, để finding khó ở unresolved.
- Chỉ lấy mẫu từ project tốt và bỏ qua project có nhiều false alarm.
- Gộp accepted risk vào false positive để làm số liệu đẹp.

Để giảm thiên lệch:

- Định nghĩa taxonomy và hướng dẫn bằng ví dụ.
- Có reviewer thứ hai hoặc adjudication cho finding rủi ro cao/tranh chấp.
- Lấy mẫu đại diện và công bố review coverage.
- Theo dõi unresolved và tuổi tồn đọng.
- Tách validation khỏi resolution.
- Không thưởng/phạt cá nhân chỉ dựa trên tỷ lệ.
- Audit định kỳ một mẫu finding và quyết định triage.
- So sánh theo rule/project/version với bối cảnh tương đương.

## 15. Quy trình cải tiến theo vòng lặp

Một vòng lặp quản lý chất lượng phát hiện có thể thực hiện:

1. Thu thập finding từ scanner và chuẩn hóa identity.
2. Deduplicate theo quy tắc đã thống nhất.
3. Chọn population hoặc mẫu review đại diện.
4. Xác nhận TP, FP, unresolved và out-of-scope bằng bằng chứng.
5. Tính confirmed rate, false report rate và review coverage.
6. Phân tích theo rule, severity, project, language và analyzer version.
7. Xác định nguyên nhân tạo false alarm hoặc finding kém hữu ích.
8. Điều chỉnh rule/profile/integration hoặc hướng dẫn review.
9. Thử thay đổi trên project đại diện và so sánh trước/sau.
10. Rollout có kiểm soát, theo dõi tỷ lệ và tác động tới khả năng phát hiện.

### 15.1. Đặt mục tiêu cải tiến

Mục tiêu nên cụ thể và cân bằng, ví dụ:

- Giảm false report rate của một rule trong một project family mà không làm giảm phát hiện các mẫu lỗi đã biết.
- Tăng review coverage và giảm tuổi unresolved.
- Giảm duplicate records trong integration.
- Rút ngắn thời gian triage nhưng giữ chất lượng adjudication.
- Giảm false alarm ở generated code bằng source classification đúng.

Không đặt mục tiêu “mọi rule phải có confirmed rate 100%” nếu điều đó khiến nhóm tắt các rule có giá trị hoặc không ghi nhận bất định.

### 15.2. Đo lại sau khi thay đổi

Sau khi chỉnh rule/profile, dùng cùng population hoặc tập mẫu tương đương, ghi analyzer/profile version và so sánh:

- Confirmed rate và false report rate.
- Review coverage và unresolved share.
- Số finding theo severity.
- Thời gian triage.
- Vấn đề thật được phát hiện trong audit/benchmark.
- Ảnh hưởng đến CI duration và developer feedback.

Nếu chỉ false report rate giảm nhưng audit phát hiện nhiều false negatives hơn, thay đổi có thể đã làm rule quá chặt hoặc tắt quá nhiều cảnh báo.

## 16. Ví dụ: cải thiện một rule có nhiều false alarm

Một rule cảnh báo việc ghi log dữ liệu nhạy cảm trong Java service. Trong một tháng, rule tạo 80 unique findings; nhóm review 60 finding:

| Kết quả | Số lượng |
|---|---:|
| Confirmed | 36 |
| False positive | 18 |
| Unresolved | 6 |
| Chưa review | 20 |

Confirmed rate trên tập đã xác minh là (36/(36+18)=66,7\%). False report rate là 33,3%. Review coverage là (54/80=67,5\%).

Nhóm xem 18 false positive và phát hiện phần lớn xuất phát từ wrapper logging nội bộ đã redact dữ liệu trước khi ghi. Analyzer không nhận diện wrapper đó.

Nhóm thực hiện:

1. Security owner xác minh wrapper có thật sự redact mọi đường đi không.
2. Viết test cho wrapper và kiểm tra cấu hình log.
3. Bổ sung model/configuration cho analyzer nếu công cụ hỗ trợ; nếu không, tạo exclusion hẹp cho method đã xác minh.
4. Giữ rule bật cho các sink khác và không loại toàn bộ package logging.
5. Chạy lại trên project pilot và review mẫu mới.
6. Audit một mẫu code không có finding để kiểm tra khả năng bỏ sót.

Sau rollout, nhóm theo dõi cả tỷ lệ báo sai lẫn các mẫu rủi ro đã biết. Mục tiêu là giảm nhiễu mà vẫn giữ khả năng phát hiện dữ liệu nhạy cảm bị log.

## 17. Checklist theo dõi tỷ lệ xác nhận và báo sai

- [ ] Đã định nghĩa rõ true positive, false positive, unresolved, duplicate và out-of-scope.
- [ ] Validation status được tách khỏi resolution status.
- [ ] Đơn vị đếm là finding duy nhất hoặc issue lifecycle được mô tả rõ.
- [ ] Có quy tắc deduplicate trước khi tính tỷ lệ.
- [ ] Confirmed rate có công thức và mẫu số công bố.
- [ ] False report rate có công thức và mẫu số công bố.
- [ ] Không gọi tỷ lệ FP/(TP+FP) là classical FPR nếu không có TN.
- [ ] Review coverage và unresolved share được báo cùng tỷ lệ.
- [ ] Finding được xác nhận bằng code context, rule description và bằng chứng.
- [ ] Có cơ chế adjudication khi reviewer bất đồng.
- [ ] Dữ liệu gắn với commit SHA, task ID, rule và analyzer version.
- [ ] Dashboard có breakdown theo rule, severity, project và language.
- [ ] Mẫu review đại diện; có ghi sample size và phương pháp chọn.
- [ ] Tỷ lệ từ mẫu nhỏ được thể hiện cùng số lượng và độ bất định.
- [ ] Accepted risk không bị tính thành false positive.
- [ ] Thay đổi profile/analyzer/exclusion được đánh dấu trên chuỗi thời gian.
- [ ] Có audit độc lập nếu muốn ước lượng false negatives/recall.
- [ ] Không dùng tỷ lệ làm KPI cá nhân hoặc động cơ suppress findings.
- [ ] Rule được tinh chỉnh và thử nghiệm trước khi rollout rộng.
- [ ] Kết quả cải tiến được xác minh bằng cả độ chính xác và khả năng phát hiện.

## 18. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Finding | Cảnh báo/phát hiện do rule hoặc analyzer tạo ra |
| True positive (TP) | Finding được xác nhận là đúng và áp dụng |
| False positive (FP) | Finding được xác nhận là báo sai hoặc không áp dụng |
| True negative (TN) | Trường hợp không có vấn đề và công cụ không báo |
| False negative (FN) | Vấn đề thật nhưng công cụ không phát hiện |
| Confirmed rate | TP/(TP+FP), tỷ lệ finding đúng trong nhóm đã xác minh |
| False report rate | FP/(TP+FP), tỷ lệ finding bị xác nhận là báo sai trong nhóm đã xác minh |
| Classical false positive rate | FP/(FP+TN), tỷ lệ dương tính giả trên các trường hợp âm tính thật |
| Precision | Tỷ lệ dự đoán dương tính được xác nhận đúng; thường tương ứng TP/(TP+FP) |
| Recall | TP/(TP+FN), tỷ lệ vấn đề thật được phát hiện trong tập ground truth |
| Review coverage | Tỷ lệ finding duy nhất đã được adjudicate trên tổng population |
| Adjudication | Quá trình review và đưa ra nhãn xác nhận có căn cứ |
| Ground truth | Tập dữ liệu/nhãn tham chiếu độc lập dùng để đánh giá phát hiện |
| Deduplication | Quá trình gộp hoặc loại các bản ghi finding trùng |
| Unresolved | Finding chưa đủ bằng chứng để kết luận đúng hay sai |

Theo dõi tỷ lệ phát hiện được xác nhận và tỷ lệ báo sai giúp nhóm đánh giá chất lượng feedback thay vì chỉ đếm số cảnh báo. Hãy xác định đơn vị finding, chuẩn hóa TP/FP/unresolved, tách tính đúng của finding khỏi quyết định sửa hay chấp nhận rủi ro, rồi công bố công thức cùng mẫu số và review coverage. Phân tích theo rule, severity, project và phiên bản analyzer để tìm nguyên nhân; dùng mẫu đại diện và audit độc lập nếu muốn đánh giá khả năng bỏ sót. Khi cải thiện quality profile, mục tiêu là giảm cảnh báo sai mà vẫn giữ khả năng phát hiện vấn đề thật, từ đó làm cho continuous inspection đáng tin và hữu ích hơn với developer.
