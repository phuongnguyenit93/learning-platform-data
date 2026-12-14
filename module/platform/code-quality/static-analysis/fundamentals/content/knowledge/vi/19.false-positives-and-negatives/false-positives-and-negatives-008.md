# Kiểm tra bộ mẫu có nhãn trước khi thay ngưỡng toàn dự án

Một nhóm phát triển Java nhận quá nhiều cảnh báo từ công cụ phân tích tĩnh. Có người đề xuất tăng **ngưỡng tin cậy** (*confidence threshold*) từ `0.60` lên `0.80` để giảm số thông báo trong IDE và CI. Sau thay đổi, dashboard chỉ còn vài chục finding thay vì hàng trăm. Tuy nhiên, số cảnh báo giảm **không chứng minh chất lượng phát hiện tăng**: cùng lúc, những lỗi thật có điểm thấp hơn ngưỡng mới cũng có thể biến mất.

Cách ra quyết định có trách nhiệm là kiểm tra thay đổi trên một **bộ mẫu đã gán nhãn** (*labeled evaluation set*): mỗi trường hợp có dữ liệu, bối cảnh, nhãn đánh giá và bằng chứng cho biết lỗi thật có tồn tại hay không. Sau đó đo **true positive, false positive, false negative, precision, recall** và những chỉ số vận hành liên quan cho các ngưỡng ứng viên, đặc biệt theo **nhóm rule và mức rủi ro**.

Bài học thuộc chương **Cảnh báo sai và bỏ sót** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Mục tiêu là giúp bạn kiểm nghiệm chính sách lọc cảnh báo dựa trên **bằng chứng**, thay vì điều chỉnh một tham số toàn dự án chỉ để làm bảng điều khiển “xanh” hơn. Kiến thức áp dụng cho phân tích tĩnh mã nguồn và bytecode Java, bao gồm CFG, data flow, abstract interpretation, taint, nullness, resource ownership, cũng như quy trình IDE, build và CI.

> **Nguyên tắc:** Trước khi làm một cảnh báo **không còn xuất hiện**, phải biết nó là **false positive đã được xác minh**, **lỗi thật được chấp nhận rủi ro**, hay **lỗi thật sắp bị bỏ sót vì đổi ngưỡng**. Ba tình huống đó không tương đương nhau.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **điểm tin cậy**, **mức nghiêm trọng**, **ngưỡng báo cáo**, **bật/tắt rule** và **phạm vi quét**.
2. Thiết kế một bộ mẫu có nhãn gồm trường hợp lỗi thật, cảnh báo sai, trường hợp chưa rõ và mẫu không được cảnh báo.
3. Tính tay ma trận nhầm lẫn `TP/FP/FN/TN`, precision, recall, specificity và F1 ở nhiều ngưỡng.
4. Phát hiện vì sao thử trên **chỉ những finding đã hiển thị** sẽ đánh giá thiếu false negative.
5. Đánh giá riêng các nhóm rule bảo mật, nullness, resource và nhóm code-quality; không bị đánh lừa bởi chỉ số trung bình.
6. Tránh **data leakage**, thiên lệch chọn mẫu, nhãn sai, thay đổi ruleset/classpath và kết quả chưa hoàn tất.
7. Đề xuất cách thử, triển khai có kiểm soát, theo dõi và khôi phục cấu hình trong IDE, build và CI.

## 1. Xác định chính xác “ngưỡng” đang muốn thay

Không phải mọi static analyzer đều xuất một con số độ tin cậy. Một số công cụ chỉ báo **mức ưu tiên**, **severity**, **confidence category**, **rank**, **rule ID** hoặc trạng thái phát hiện. Việc chuyển các mức này thành score số học là một bước thiết kế bổ sung và phải được ghi rõ.

| Khái niệm | Câu hỏi | Có đồng nghĩa với xác suất lỗi thật không? |
|---|---|---|
| **Confidence / rank** | Công cụ tin bằng chứng của finding đến mức nào? | **Không mặc định**; thường là tín hiệu hoặc thứ hạng |
| **Severity / impact** | Nếu finding đúng, hậu quả dự kiến nghiêm trọng đến đâu? | Không; lỗi rất nghiêm trọng vẫn có thể confidence thấp |
| **Threshold** | Finding nào được hiển thị hoặc làm fail gate? | Không; đó là chính sách lọc |
| **Rule enable/disable** | Bộ phân tích có chạy quy tắc tương ứng không? | Không; tắt rule có thể loại hẳn khả năng phát hiện |
| **Include/exclude scope** | Tệp, class, method nào được kiểm tra? | Không; thiếu scope tạo khoảng trống bằng chứng |
| **Baseline / suppression** | Finding nào được chấp nhận hoặc ẩn đi? | Không; có thể không thay hành vi hay kết quả phân tích gốc |

Trong ví dụ minh họa của bài, giả sử một pipeline **thực sự có score** `s∈[0,1]` và quyết định hiển thị theo:

\[
\operatorname{alert}_{T}(c)=
\begin{cases}
1 & s(c)\ge T,\\
0 & s(c)<T.
\end{cases}
\]

`T` là ngưỡng được thử nghiệm, `c` là đơn vị có thể đánh giá, `s(c)` là score đầu ra đã được xác minh của hệ thống. Quy ước ở đây là **điểm càng lớn, càng ưu tiên cảnh báo**.

**Không được áp dụng quy ước này cho mọi công cụ.** Có công cụ cho *rank nhỏ là tốt hơn*, có công cụ không cho tùy chỉnh ngưỡng dạng số, hoặc cấu hình “priority” thực chất là severity. Trước khi chạy phép đánh giá, cần xem hợp đồng của **tool, phiên bản và rule**.

### 1.1. Ngưỡng không thay đổi chương trình Java

Giả sử source vẫn chứa:

```java
static int length(String value) {
    return value.length();
}
```

Tăng ngưỡng hiển thị không làm `value` khác null. Nó chỉ có thể **ẩn cảnh báo** về đường gọi `length(null)`. Muốn sửa lỗi cần thay code hoặc hợp đồng API đúng nghĩa, còn ngưỡng chỉ điều chỉnh **chính sách nhận tín hiệu**.

## 2. Đơn vị đánh giá phải rõ: finding, vị trí lỗi hay đường thực thi?

Nếu một lỗi thật bị phát hiện bởi ba rule hoặc ba đường trace, ta đang có **ba finding** hay **một bug**? Nếu một cảnh báo sinh ở nhiều call site, mẫu nào là đơn vị gán nhãn?

Có thể chọn:

- **Finding instance:** một cảnh báo ở vị trí/rule/trace cụ thể.
- **Logical defect:** một lỗi gốc mà nhiều finding cùng tham chiếu.
- **(Rule, code location, build):** một kết quả tại điểm mã cụ thể trong một phiên bản.
- **(Analysis target, rule):** một cơ hội phát hiện trên một method/class/sink được đánh giá.

Không có đơn vị duy nhất đúng cho mọi bài toán; nhưng mọi phép đếm `TP/FP/FN/TN` phải nhất quán.

### 2.1. Nguy cơ đếm trùng

```text
Raw findings:
  R-NULL at Service.java:42  -> bug B1
  R-NULL at Service.java:45  -> bug B1
  R-NULL at Service.java:48  -> bug B1
```

Nếu cả ba cùng xuất phát từ một lỗi gốc, đếm `TP=3` ở mức finding có thể hợp lệ **nếu mục tiêu là đánh giá chất lượng thông báo**. Nhưng nếu báo “đã bắt được ba bug”, đó là sai về mặt đơn vị. Khi mục tiêu là giảm **công sức sửa**, nên báo thêm số **logical defects** và số cảnh báo trùng.

### 2.2. Lưu định danh ổn định

Một bản ghi mẫu nên có:

```text
case_id
rule_id
logical_issue_id
project/module/source_set
commit + method/class + logical location
trace or evidence reference
score or tool ranking
gold_label + reason
labeling_status
tool/ruleset/classpath provenance
```

Không nên dùng số dòng thuần làm ID duy nhất: refactor có thể dịch vị trí dù lỗi không đổi. Có thể kết hợp **symbol, rule, source/sink trace và fingerprint** nếu tool hỗ trợ.

## 3. Bộ mẫu có nhãn là gì?

Một **bộ mẫu có nhãn** (*labeled corpus, adjudicated sample*) là danh sách trường hợp được đánh giá độc lập với quyết định cảnh báo của ngưỡng đang xét.

Trong bài toán nhị phân đơn giản:

- `Y=1`: có lỗi thật thuộc **định nghĩa rule** và thuộc phạm vi được kiểm tra.
- `Y=0`: không có lỗi đó trên những đường thực thi được xem xét, với bằng chứng đủ để kết luận.
- `Y=?`: chưa đủ chứng cứ; không được ép vào `0` chỉ để tăng precision.

**Nhãn phải có định nghĩa trước.** Với rule `NullPointerException`, “lỗi thật” có nghĩa có **đường khả thi** dereference receiver null dưới giả định mô hình và entry points. Với resource leak, cần định nghĩa **ownership** và đường thoát. Với taint, cần xác định **source/sink/sanitizer** và chính sách bảo mật.

### 3.1. Ba loại nhãn cần lưu khi review

| Nhãn | Tiêu chuẩn | Ví dụ |
|---|---|---|
| **CONFIRMED_BUG** | Có witness/test, chứng minh đường khả thi hoặc bằng chứng chuyên môn đủ mạnh | Tham số có thể null đi tới dereference |
| **CONFIRMED_NOT_BUG** | Có guard/hợp đồng/đường đi loại được trạng thái nguy hiểm | Trên mọi đường tới sink, local đã được kiểm tra non-null |
| **UNDETERMINED** | Thiếu call graph, runtime assumption, owner, test hoặc model | Reflection chọn implementation chưa rõ |

Không nên gắn `CONFIRMED_NOT_BUG` chỉ vì “test hiện tại chưa tái hiện”. Với lỗi bảo mật, việc chưa tìm được input khai thác được **không chứng minh** đường taint bất khả thi.

### 3.2. Bằng chứng tối thiểu của nhãn

- Source/bytecode và commit của trường hợp.
- Rule specification và thuộc tính cần chứng minh.
- Trace, path conditions, CFG, method summary và alias assumptions nếu liên quan.
- Test thực nghiệm, review code và hợp đồng API khi phù hợp.
- Người gán nhãn, người review, thời điểm và mức bất đồng.
- Kết luận cuối cùng cùng lý do có thể kiểm tra lại.

Mỗi mẫu có nhãn phải **đọc lại được** khi tool hoặc rule được nâng cấp. Nhãn thiếu nguồn gốc dễ trở thành “chân lý giả” sau khi code thay đổi.

## 4. Phân loại false positive và false negative theo ngữ nghĩa rule

Ví dụ một bộ rule phân tích Java:

| Nhóm rule | Lỗi thật (positive label) | Lý do thường tạo cảnh báo giả |
|---|---|---|
| **Nullness** | Có đường dereference `null` khả thi | Mất guard qua join; nhầm field và local; thiếu summary |
| **Taint/SQL injection** | Input chưa tin cậy ảnh hưởng cấu trúc SQL ở sink | Không nhận diện prepared statement hoặc validator đúng hợp đồng |
| **Resource leak** | Owner rời scope mà chưa release/transfer đúng | Không biết close qua alias/wrapper hoặc ownership transfer |
| **Index bounds** | Có đường `index<0` hoặc `index>=array.length` | Miền khoảng không giữ `index=length-1` |
| **Unchecked return** | Caller bỏ kết quả mà hợp đồng bắt buộc dùng | API trả kết quả chỉ để tham khảo; effect chính hợp lệ |
| **Architecture rule** | Quan hệ class/module trái luật được duyệt | Pattern package quá rộng hoặc luật không còn đúng |

**Không nên trộn tất cả rule thành một nhãn “lỗi” duy nhất mà không giữ rule ID.** Một đề xuất tăng ngưỡng cho rule phong cách có thể ít rủi ro hơn thay đổi ngưỡng cho rule bảo mật nhận dữ liệu ngoài.

### 4.1. False positive không phải “lỗi không nghiêm trọng”

- **False positive:** cảnh báo nói có vấn đề nhưng trên thực tế không có vi phạm thuộc tính được định nghĩa.
- **True positive severity thấp:** vấn đề thật tồn tại nhưng hậu quả nhỏ.
- **Accepted risk:** vấn đề có thể thật nhưng nhóm chấp nhận theo policy.
- **Suppressed finding:** cảnh báo bị ẩn; chưa biết nó đúng hay sai nếu không có review.

Nếu gọi mọi cảnh báo “ít quan trọng” là false positive, bộ mẫu nhãn sẽ làm sai lệch precision và dẫn tới quyết định ngưỡng không đáng tin.

## 5. Lấy mẫu thế nào để không chỉ chọn những cảnh báo gây phiền?

Một sai lầm thường gặp là chọn 50 cảnh báo “hay bị than phiền” và gắn nhãn. Tập này hữu ích để nghiên cứu nguyên nhân gây nhiễu, nhưng **không đại diện** cho toàn bộ kết quả phân tích của dự án.

### 5.1. Các nhóm nên có

1. **Finding score cao:** kiểm tra liệu hệ thống có false positive ngay trong nhóm được tin nhất.
2. **Finding gần ngưỡng hiện tại:** quan trọng để dự đoán tác động khi đổi `T`.
3. **Finding gần ngưỡng đề xuất:** nơi quyết định hiển thị sẽ thay đổi.
4. **Finding score thấp:** có thể chứa lỗi thật mà ngưỡng mới sẽ ẩn.
5. **Không có finding nhưng code có rủi ro:** cần để đánh giá bỏ sót end-to-end.
6. **Rule nguy cơ cao:** auth, SQL injection, command/path injection, secret, resource/transaction.
7. **Module khác nhau:** gateway, billing, core library, test, generated code theo chính sách.
8. **Phiên bản hoặc kiểu code khác:** Java mới/cũ, source vs bytecode, reflection, DI, multi-module.

Nên ghi rõ mẫu lấy **ngẫu nhiên**, **phân tầng** (*stratified*) hay **chọn có chủ đích** để nghiên cứu ca khó. Có thể dùng cả ba, nhưng khi báo **ước lượng cho cả dự án**, phải xem xác suất chọn và trọng số phù hợp.

### 5.2. Mẫu chỉ chọn từ các finding đang hiển thị không đo được recall đầy đủ

Giả sử ngưỡng hiện tại là `0.60`. Nếu lấy dữ liệu từ báo cáo đã lọc ở `T=0.60`, ta **không thấy** mọi ứng viên có score `0.59`, `0.40` hay những bug mà analyzer không tạo ứng viên.

Nếu chỉ review 100 cảnh báo đang hiển thị, bạn có thể ước lượng precision **trong tập đó**. Nhưng không thể khẳng định recall end-to-end của analyzer vì chưa kiểm tra những lỗi thật **không được cảnh báo**.

**Muốn đo FN**, phải có nguồn mẫu positive **độc lập với báo cáo đã lọc**: review thủ công các target không cảnh báo, corpus bug được xác minh, lịch sử lỗi thật, test mutation/seeded bug có kiểm soát hoặc phân tích bằng phương pháp khác. Mỗi nguồn cũng có giới hạn và thiên lệch.

## 6. Thiết kế một bộ mẫu gọn nhưng có thể kiểm toán

Một schema minh họa:

```yaml
# Dữ liệu minh họa của tập đánh giá, không phải cấu hình tool thật.
caseId: FP-NPE-014
ruleId: NULL_DEREFERENCE
module: gateway
commit: abc123
method: com.example.auth.AuthHandler.handle
score: 0.82
goldLabel: CONFIRMED_NOT_BUG
evidence:
  - "Guard x != null dominates dereference for the same local value."
  - "No reassignment or unknown call between guard and dereference."
reviewedBy:
  - reviewerA
  - reviewerB
labelVersion: 1
```

Bộ mẫu thực tế nên dùng **định danh ổn định và dữ liệu riêng biệt**; không viết nội dung nhạy cảm, token thật hoặc thông tin khách hàng vào trace công khai.

### 6.1. Quy trình gán nhãn

1. Xây **rubric** cụ thể cho từng nhóm rule.
2. Hai reviewer đọc bằng chứng độc lập ở ca quan trọng, tránh nhìn nhãn của nhau trước.
3. Ghi **bất đồng** và lý do, không tự chọn nhãn theo số đông nếu câu hỏi chưa có đáp án.
4. Cho reviewer có chuyên môn cao phân xử những ca nhạy cảm hoặc đánh dấu `UNDETERMINED`.
5. Tái kiểm tra một số mẫu khi nâng tool, thay API contract hoặc thay classpath.
6. **Đóng băng bản mẫu** dùng để so ngưỡng; thay đổi nhãn phải có lịch sử.

Không cần cưỡng ép mọi ca thành bug hoặc non-bug ngay. Một nhóm `UNDETERMINED` lớn chính là thông tin rằng **chất lượng bằng chứng chưa đủ** để đưa ra một ngưỡng toàn dự án.

## 7. Ma trận nhầm lẫn: ngôn ngữ chung để đo tác động ngưỡng

Giả sử nhãn đúng đã được xác nhận và có một ngưỡng `T`. Dùng các ký hiệu:

| | **Thực tế có bug** (`Y=1`) | **Thực tế không có bug** (`Y=0`) |
|---|---:|---:|
| **Hiển thị cảnh báo** (`s≥T`) | **TP** (*true positive*) | **FP** (*false positive*) |
| **Không hiển thị cảnh báo** (`s<T`) | **FN** (*false negative*) | **TN** (*true negative*) |

Cần phân biệt `FN` của **bộ lọc ngưỡng trên những case có score** với `FN` **end-to-end** của analyzer. Bug thật có thể bị bỏ sót **ngay từ bước phát hiện**, không có score để áp threshold; các FN ấy chỉ thấy được khi dùng tập kiểm thử độc lập.

### 7.1. Công thức

**Precision** — trong những cảnh báo được đưa ra, bao nhiêu là lỗi thật:

\[
\mathrm{Precision}=\frac{TP}{TP+FP}.
\]

**Recall / True Positive Rate (TPR)** — trong những lỗi thật của tập đánh giá, bao nhiêu được cảnh báo:

\[
\mathrm{Recall}=\frac{TP}{TP+FN}.
\]

**False Positive Rate (FPR)** — tỷ lệ trường hợp không có lỗi nhưng vẫn bị cảnh báo:

\[
\mathrm{FPR}=\frac{FP}{FP+TN}.
\]

**Specificity / True Negative Rate (TNR):**

\[
\mathrm{Specificity}=\frac{TN}{TN+FP}=1-\mathrm{FPR}.
\]

**F1** — trung bình điều hòa của precision và recall:

\[
F_1=\frac{2TP}{2TP+FP+FN}
=\frac{2PR}{P+R},
\]

với `P` và `R` lần lượt là precision và recall khi mẫu số hợp lệ.

Khi mẫu số bằng 0, cần ghi **undefined / N/A theo policy**, không tự gán 100%. Ví dụ không có cảnh báo nào có thể khiến precision không xác định, chứ không phải “precision hoàn hảo”.

### 7.2. Hai góc nhìn đều cần thiết

- **Precision** phản ánh mức nhiễu mà reviewer phải đọc; thường liên quan thời gian triage.
- **Recall** phản ánh khả năng không bỏ sót bug thật; đặc biệt quan trọng với các rule bảo mật.

Nếu chỉ tối ưu precision, giải pháp cực đoan **không báo cảnh báo nào** sẽ làm khối lượng triage giảm về 0 nhưng có thể khiến recall bằng 0.

## 8. Bộ dữ liệu minh họa gồm 20 trường hợp có nhãn

Để tính tay, giả sử có 20 đơn vị đánh giá đã được gán nhãn độc lập. Tất cả đều có score trong khoảng `[0,1]`; đây là **dữ liệu giả định phục vụ học**, không phải số đo từ Error Prone, SpotBugs, PMD hay một hệ thống cụ thể.

| ID | Nhóm rule | Nhãn đúng | Score | Bằng chứng rút gọn |
|---|---|---|---:|---|
| P01 | Nullness | Bug | 0.96 | Dereference null từ input |
| P02 | Taint | Bug | 0.92 | Input ngoài nối thành SQL |
| P03 | Resource | Bug | 0.89 | Owner thoát khi còn mở |
| P04 | Nullness | Bug | 0.84 | Nullable return không guard |
| P05 | Taint | Bug | 0.76 | Source đi qua field tới sink |
| P06 | Resource | Bug | 0.72 | Exception path bỏ qua close |
| P07 | Nullness | Bug | 0.63 | Field bị đặt null qua alias |
| P08 | Taint | Bug | 0.42 | Luồng qua callback động |
| N09 | Nullness | Không bug | 0.91 | Guard non-null chi phối read |
| N10 | Nullness | Không bug | 0.82 | Hai receiver không alias |
| N11 | Taint | Không bug | 0.78 | Prepared statement bind value |
| N12 | Resource | Không bug | 0.69 | Ownership chuyển cho caller |
| N13 | Nullness | Không bug | 0.58 | Đường giả tại join |
| N14 | Taint | Không bug | 0.54 | Validator đúng hợp đồng |
| N15 | Resource | Không bug | 0.48 | Close qua wrapper owned |
| N16 | Nullness | Không bug | 0.39 | Local snapshot đã guard |
| N17 | Taint | Không bug | 0.32 | Sink không nhận cú pháp |
| N18 | Resource | Không bug | 0.25 | Borrowed resource không cần đóng ở callee |
| N19 | Nullness | Không bug | 0.18 | Nhánh lỗi bất khả thi |
| N20 | Taint | Không bug | 0.10 | Giá trị hằng tin cậy |

Trong corpus giả định này có **8 bug thật** và **12 trường hợp không bug**. Con số `8/20` **không phải tỷ lệ bug thật của dự án**; nó phản ánh tập ví dụ được chọn để học phép tính.

### 8.1. Ở ngưỡng `T=0.60`

Quy tắc: `score≥0.60` thì hiển thị.

- **TP = 7:** P01–P07; P08 có score `0.42` bị bỏ.
- **FN = 1:** P08.
- **FP = 4:** N09, N10, N11, N12.
- **TN = 8:** N13–N20.

Tính:

\[
\begin{aligned}
\mathrm{Precision}&=\frac{7}{7+4}=\frac7{11}\approx63.64\%,\\
\mathrm{Recall}&=\frac{7}{7+1}=\frac78=87.50\%,\\
\mathrm{FPR}&=\frac4{4+8}=\frac4{12}\approx33.33\%,\\
F_1&=\frac{14}{14+4+1}=\frac{14}{19}\approx73.68\%.
\end{aligned}
\]

**Ý nghĩa:** có 11 cảnh báo được hiển thị nhưng 4 là cảnh báo sai theo nhãn; đồng thời **một bug thật** trong corpus vẫn không được hiển thị.

### 8.2. Ở ngưỡng `T=0.80`

- **TP = 4:** P01–P04.
- **FN = 4:** P05–P08.
- **FP = 2:** N09, N10.
- **TN = 10:** N11–N20.

Khi đó:

\[
\begin{aligned}
\mathrm{Precision}&=\frac4{4+2}\approx66.67\%,\\
\mathrm{Recall}&=\frac4{4+4}=50.00\%,\\
\mathrm{FPR}&=\frac2{2+10}\approx16.67\%,\\
F_1&=\frac8{8+2+4}\approx57.14\%.
\end{aligned}
\]

**Kết luận cốt lõi:** tăng ngưỡng từ `0.60` lên `0.80` giúp giảm **2 cảnh báo sai**, nhưng làm **3 lỗi thật khác không được cảnh báo**. Precision chỉ nhích khoảng **3.03 điểm phần trăm**, còn recall giảm **37.5 điểm phần trăm**.

Không nên gọi đây là cải thiện toàn diện chỉ vì số thông báo giảm từ **11 xuống 6**.

## 9. So sánh nhiều ngưỡng trên cùng bộ mẫu

Bảng kiểm tra bổ sung:

| Ngưỡng | TP | FP | FN | TN | Precision | Recall | F1 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| `0.50` | 7 | 6 | 1 | 6 | 53.85% | 87.50% | 66.67% |
| `0.60` | 7 | 4 | 1 | 8 | 63.64% | 87.50% | 73.68% |
| `0.70` | 6 | 3 | 2 | 9 | 66.67% | 75.00% | 70.59% |
| `0.80` | 4 | 2 | 4 | 10 | 66.67% | 50.00% | 57.14% |

Lưu ý **đây không phải đường cong thực nghiệm trên production**. Tập 20 mẫu được thiết kế để minh họa việc giảm noise thường đổi lấy giảm phát hiện lỗi thật.

### 9.1. F1 không phải mục tiêu duy nhất

Một ngưỡng có F1 cao nhất trên tập nhỏ không mặc định là ngưỡng nên áp dụng. Các yếu tố khác:

- **Thiệt hại của một FN** ở rule auth/taint có thể lớn hơn chi phí review nhiều FP.
- Mỗi nhóm rule có **base rate** và chất lượng score khác nhau.
- Có thể cần ràng buộc **recall tối thiểu** trước rồi mới tối ưu thời gian triage.
- Mức độ nghiêm trọng và trách nhiệm pháp lý/vận hành có thể khiến một rule **không được lọc bằng threshold toàn cục**.
- Bộ mẫu ít hoặc không đại diện khiến điểm tối ưu nhiễu mạnh.

Tối ưu F1 như một con số toàn dự án có thể vô tình ưu tiên những rule xuất hiện nhiều nhưng ít quan trọng.

## 10. Kiểm tra theo rule: trung bình toàn dự án có thể che mất rủi ro

Hãy xem riêng nhóm **taint** trong corpus:

```text
Positive taint cases:
    P02 score 0.92
    P05 score 0.76
    P08 score 0.42
```

Ở ngưỡng `0.60`, cảnh báo hai trong ba bug thật: **recall taint = 2/3 ≈ 66.67%**.

Ở ngưỡng `0.80`, chỉ cảnh báo P02: **recall taint = 1/3 ≈ 33.33%**.

Nếu P05/P08 là đường input ngoài tới sink nguy hiểm, tăng ngưỡng vì “giảm 2 false positive toàn cục” có thể là quyết định sai. Về mặt thiết kế policy:

- Rule bảo mật trọng yếu có thể cần **ngưỡng riêng** hoặc chế độ review bắt buộc.
- Rule phong cách hoặc dead code có thể chấp nhận cách ưu tiên khác.
- Một số rule cần tinh chỉnh **summary, entry points, alias/call graph**, không phải chỉ đổi threshold.
- Khi mẫu cho một rule quá ít, không kết luận từ vài phần trăm làm tròn.

### 10.1. Báo cáo phân tầng

Một báo cáo hữu ích nên có:

| Chiều phân tầng | Vì sao cần? |
|---|---|
| `rule_id` hoặc nhóm rule | Phân biệt taint, nullness, resource, style |
| Severity/impact | Không che lỗi nghiêm trọng bằng chỉ số chung |
| Module | Gateway khác billing và test utility |
| Source vs bytecode | Phân tích có tiền đề/classpath khác nhau |
| Confidence bucket | Biết lỗi thật phân bố ở điểm nào |
| New vs baseline | Không gộp nợ cũ với finding mới |
| Entry point/critical sink | Có thể tác động đến mô hình đe dọa |
| Tool/version | Một bản nâng cấp có thể đổi score và distribution |

Nếu chỉ số gộp cải thiện nhưng nhóm critical security giảm recall đáng kể, kết luận cần **đánh dấu sự đánh đổi**, không thông báo chung “precision tốt hơn”.

## 11. Khác biệt giữa lọc ứng viên và khả năng phát hiện end-to-end

Một pipeline có thể có các bước:

```text
[Source/class inventory]
          |
          v
[Parser / CFG / call graph]
          |
          v
[Rule engine generates candidates]
          |
          v
[Candidate score/rank]
          |
          v
[Threshold T]
          |
          v
[Suppression / baseline]
          |
          v
[Report / IDE / CI]
```

Nếu một bug bị bỏ ngay ở **call graph** vì không mô hình reflection, bước threshold không có cơ hội cân nhắc bug đó. Nếu file bị exclude, không có candidate. Nếu analyzer timeout, “0 finding” không thể dùng làm nhãn âm tính.

### 11.1. Hai loại FN cần phân biệt

1. **FN do threshold:** analyzer tạo candidate có score, nhưng score dưới ngưỡng nên không báo.
2. **FN do detector/scope:** rule không tạo candidate, không chạy, thiếu model hoặc chưa quét file chứa bug.

Bảng ma trận trên 20 mẫu mô tả loại thứ nhất khi các case đều có score. Để đo **recall toàn quy trình**, cần thêm ca lỗi thật được thu thập độc lập và xác minh chúng có bị bỏ qua **trước khi chấm điểm** hay không.

### 11.2. Cách lấy ca không cảnh báo

- Random review các method/entry point được quét nhưng không xuất finding.
- Kiểm tra những vị trí có nullable return, resource acquisition hoặc security sink bằng rule/query độc lập.
- Dùng corpus lỗi đã xác minh trước đó, bao gồm bug từng bị bỏ sót.
- Dùng fault injection hoặc mutation tạo lỗi có chủ đích trong sandbox rồi xem tool có phát hiện được không.
- Đối chiếu với analyzer khác, manual security review, test động khi thích hợp.

**Seeded bugs không tự đại diện bug production**. Một mẫu cố ý đặt `x=null; x.length();` dễ hơn lỗi taint qua reflection nhiều tầng. Vì thế cần báo tách **recall trên corpus được gán nhãn**, **recall trên injected bugs**, và **coverage thực tế**.

## 12. Precision phụ thuộc tỷ lệ bug thật trong quần thể

Ngay cả khi TPR và FPR giữ nguyên, precision quan sát được thay đổi theo tỷ lệ bug thật (*prevalence / base rate*).

Gọi `π=P(Y=1)` là tỷ lệ positive trong quần thể, thì:

\[
\operatorname{Precision}
=\frac{\mathrm{TPR}\cdot \pi}
       {\mathrm{TPR}\cdot \pi+\mathrm{FPR}\cdot(1-\pi)}.
\]

Ví dụ giả định `TPR=0.80`, `FPR=0.10`:

- Nếu `π=0.10`: precision khoảng `0.08/(0.08+0.09)=47.06%`.
- Nếu `π=0.01`: precision khoảng `0.008/(0.008+0.099)=7.48%`.

Điều này lý giải vì sao precision trên một corpus **cố tình lấy nhiều bug thật** có thể cao hơn trong dự án production mà phần lớn code không có loại bug đó.

### 12.1. Khi lấy mẫu phân tầng phải công bố trọng số

Nếu lấy đúng 100 positive và 100 negative để tiện kiểm tra, precision tính trực tiếp trên sample **không đại diện prevalence production** trừ khi tình cờ quần thể cũng cân bằng.

Có thể dùng trọng số theo xác suất chọn mẫu hoặc ước lượng prevalence từ một khung lấy mẫu độc lập. Nếu không có dữ liệu ấy, nên viết:

> “Precision trên **bộ mẫu này** là X%; chưa có ước lượng không thiên lệch cho toàn dự án.”

Trình bày rõ phạm vi tốt hơn là cung cấp một số đẹp nhưng không có cơ sở.

## 13. Score cao không mặc định là xác suất đã hiệu chuẩn

Một score `0.90` có thể là:

- Thứ hạng do heuristic rule.
- Giá trị từ mô hình học máy.
- Mức ưu tiên được ánh xạ thành số.
- Tỷ lệ hỗ trợ của một path proof.
- Một thông số nội bộ không được thiết kế để diễn giải xác suất.

**Không mặc định** 100 finding có score `0.90` sẽ có khoảng 90 bug thật.

Nếu công cụ thực sự tuyên bố score là xác suất hoặc nhóm muốn dùng score cho quyết định rủi ro, cần kiểm tra **calibration**: trong những nhóm score gần `0.8`, tỷ lệ lỗi thật quan sát có gần 80% không? Có thể dùng reliability diagram, calibration curve hoặc Brier score khi dữ liệu và giả định phù hợp.

### 13.1. Thứ hạng và ngưỡng là hai vấn đề khác nhau

Một hệ thống có thể sắp xếp bug thật lên trên bug giả tương đối tốt (*ranking quality*), nhưng score tuyệt đối thay đổi giữa hai version. Khi đó ngưỡng `0.80` ở phiên bản A không có cùng ý nghĩa với `0.80` ở phiên bản B.

Để đánh giá ranking trên corpus đủ lớn, có thể xem **precision–recall curve** và **PR-AUC**; để chọn chính sách, vẫn phải kiểm tra **ngưỡng cụ thể, tải triage và rủi ro FN**. Với base rate thấp, ROC-AUC cao chưa bảo đảm precision vận hành cao.

## 14. Tránh data leakage và “chọn ngưỡng để thắng bài kiểm tra”

Nếu thử 30 ngưỡng trên một tập nhỏ rồi chỉ công bố ngưỡng cho F1 cao nhất **trên chính tập đó**, số đo sẽ lạc quan do quá khớp (*overfitting to evaluation data*).

Một thiết kế tốt:

1. **Development set:** khảo sát rule, tìm lỗi labeling, đề xuất ngưỡng ứng viên.
2. **Validation set:** lựa chọn phương án theo policy đã định.
3. **Holdout/test set:** đánh giá **một lần** quyết định gần cuối để ước lượng khả năng áp dụng ngoài mẫu.
4. **Production monitoring:** phát hiện distribution drift hoặc false negative sau rollout.

Không nhất thiết phải có mô hình ML mới có leakage. **Tối ưu threshold trên cùng bộ mẫu rồi báo precision như phép kiểm định độc lập** cũng là một dạng chọn theo dữ liệu.

### 14.1. Tách theo logical bug, project hoặc thời gian

Hai finding khác dòng nhưng cùng bug gốc có thể xuất hiện ở cả training và holdout. Việc chia ngẫu nhiên từng dòng khiến thông tin tương tự rò sang tập kiểm định.

Các cách tách đáng cân nhắc:

- Theo `logical_issue_id` hoặc nhóm clone gần nhau.
- Theo module/project khi muốn kiểm tra tổng quát sang codebase khác.
- Theo commit/thời gian để mô phỏng dữ liệu tương lai.
- Theo rule family với mục tiêu kiểm tra khả năng áp dụng cho loại rule mới (chỉ khi có cơ sở).

Cách split phải phù hợp mục tiêu triển khai. Nếu ngưỡng chỉ dùng trong **cùng dự án**, tập holdout theo thời gian có thể hữu ích; nếu muốn áp dụng cho **nhiều service**, nên có dữ liệu từ nhiều service.

## 15. Cỡ mẫu nhỏ và độ bất định: đừng phóng đại phần trăm

Một kết quả “recall tăng từ 66.7% lên 75%” có thể chỉ tương ứng **một case** trong một nhóm ít positive. Với 3 bug taint, một bug được phát hiện hay bị bỏ đã đổi tỷ lệ **33.3 điểm phần trăm**.

### 15.1. Báo số đếm cùng tỷ lệ

Nên trình bày:

```text
Taint recall: 2/3 (66.7%), limited sample.
Resource recall: 2/2 (100%), limited sample.
```

thay vì chỉ:

```text
Taint recall = 66.7%
Resource recall = 100%
```

Câu “100%” trên **2 mẫu positive** không chứng minh rule không thể bỏ sót lỗi thật.

### 15.2. Khoảng tin cậy và điều kiện áp dụng

Với mẫu ngẫu nhiên độc lập đủ điều kiện, có thể dùng **Wilson interval** hoặc phương pháp thích hợp để biểu diễn độ bất định của precision/recall. Nhưng nếu corpus được chọn có chủ đích, từ bug lịch sử hoặc từ những cảnh báo gây phiền, một khoảng tin cậy nhị thức thông thường **không chữa được thiên lệch chọn mẫu**.

Cần ưu tiên: **cách lấy mẫu minh bạch**, **số lượng mẫu** và **bằng chứng nhãn**. Một phần trăm có ba chữ số thập phân không khiến 20 mẫu trở thành đại diện cho hàng nghìn finding.

## 16. Java minh họa: đánh giá ngưỡng bằng dữ liệu có nhãn

Ví dụ Java 17 dưới đây thể hiện **phép tính**, không phải API của một static analyzer thật. Các `Example` là bộ dữ liệu mô phỏng đã có gold label; score không được diễn giải là xác suất chưa có chứng minh hiệu chuẩn.

```java
import java.util.List;
import java.util.Locale;

public final class ThresholdEvaluation {
    private ThresholdEvaluation() {}

    record Example(String id, String rule, boolean realBug, double score) {}

    record Metrics(int tp, int fp, int fn, int tn) {
        double precision() {
            return tp + fp == 0 ? Double.NaN : (double) tp / (tp + fp);
        }

        double recall() {
            return tp + fn == 0 ? Double.NaN : (double) tp / (tp + fn);
        }

        double f1() {
            int denominator = 2 * tp + fp + fn;
            return denominator == 0
                    ? Double.NaN
                    : (double) (2 * tp) / denominator;
        }
    }

    static Metrics evaluate(List<Example> examples, double threshold) {
        if (!Double.isFinite(threshold) || threshold < 0 || threshold > 1) {
            throw new IllegalArgumentException("Threshold must be in [0,1]");
        }

        int tp = 0, fp = 0, fn = 0, tn = 0;

        for (Example c : examples) {
            boolean predictedAlert = c.score() >= threshold;
            if (predictedAlert && c.realBug()) {
                tp++;
            } else if (predictedAlert) {
                fp++;
            } else if (c.realBug()) {
                fn++;
            } else {
                tn++;
            }
        }
        return new Metrics(tp, fp, fn, tn);
    }

    public static void main(String[] args) {
        List<Example> cases = List.of(
            new Example("P01", "NULL", true,  0.96),
            new Example("P02", "TAINT", true, 0.92),
            new Example("P03", "RESOURCE", true, 0.89),
            new Example("P04", "NULL", true, 0.84),
            new Example("P05", "TAINT", true, 0.76),
            new Example("P06", "RESOURCE", true, 0.72),
            new Example("P07", "NULL", true, 0.63),
            new Example("P08", "TAINT", true, 0.42),
            new Example("N09", "NULL", false, 0.91),
            new Example("N10", "NULL", false, 0.82),
            new Example("N11", "TAINT", false, 0.78),
            new Example("N12", "RESOURCE", false, 0.69),
            new Example("N13", "NULL", false, 0.58),
            new Example("N14", "TAINT", false, 0.54),
            new Example("N15", "RESOURCE", false, 0.48),
            new Example("N16", "NULL", false, 0.39),
            new Example("N17", "TAINT", false, 0.32),
            new Example("N18", "RESOURCE", false, 0.25),
            new Example("N19", "NULL", false, 0.18),
            new Example("N20", "TAINT", false, 0.10)
        );

        for (double threshold : List.of(0.50, 0.60, 0.70, 0.80)) {
            Metrics m = evaluate(cases, threshold);
            System.out.printf(
                Locale.ROOT,
                "T=%.2f TP=%d FP=%d FN=%d TN=%d P=%.2f R=%.2f F1=%.2f%n",
                threshold, m.tp(), m.fp(), m.fn(), m.tn(),
                m.precision(), m.recall(), m.f1()
            );
        }
    }
}
```

Output dự kiến, làm tròn hai chữ số:

```text
T=0.50 TP=7 FP=6 FN=1 TN=6 P=0.54 R=0.88 F1=0.67
T=0.60 TP=7 FP=4 FN=1 TN=8 P=0.64 R=0.88 F1=0.74
T=0.70 TP=6 FP=3 FN=2 TN=9 P=0.67 R=0.75 F1=0.71
T=0.80 TP=4 FP=2 FN=4 TN=10 P=0.67 R=0.50 F1=0.57
```

Lệnh minh họa nếu lưu chương trình trong file `ThresholdEvaluation.java` và dùng JDK 17 trở lên:

```bash
javac ThresholdEvaluation.java
java ThresholdEvaluation
```

**Không chạy các lệnh này trên dự án thật chỉ để chứng minh analyzer đúng.** Đây chỉ là phép tính độc lập trên dữ liệu gán nhãn, nhằm minh họa logic chọn ngưỡng. Trong sản phẩm, cần nhập score, nhãn và rule ID từ **bộ dữ liệu có provenance**, không hardcode theo ví dụ.

### 16.1. Cách mở rộng chương trình đánh giá

Trước khi dùng trong dự án thật, nên bổ sung:

- Validation dữ liệu: score hợp lệ, không trùng case ID, label rõ ràng.
- Kiểm tra `UNDETERMINED` và tách khỏi thống kê có nhãn.
- Kết quả **theo rule/severity/module**, không chỉ tổng thể.
- Trọng số lấy mẫu nếu muốn ước lượng cho quần thể.
- Đối chiếu cùng case ở các cấu hình trước/sau.
- Kết quả riêng cho **bug không có candidate score** để đo recall end-to-end.
- Kiểm tra provenance, completion và khả năng truy hồi evidence.

Không nhất thiết tăng độ phức tạp code bằng một thư viện ML: cốt lõi là **dữ liệu nhãn chất lượng và định nghĩa metric đúng**.

## 17. Ví dụ thực tế Java: true bug, cảnh báo sai và ca chưa đủ chứng cứ

Bộ mẫu tốt phải có **lý do ngữ nghĩa** đằng sau mỗi nhãn, không phải chỉ đánh dấu từ phản ứng của developer.

### 17.1. True positive nullness: có witness cụ thể

```java
static int length(String input) {
    String copy = input;
    return copy.length();
}
```

Gọi `length(null)` làm `copy` null và dereference gây NPE. Nếu rule báo possible NPE ở `copy.length()`, đó là **TP** đối với mục tiêu phát hiện đường null của API cho phép input null.

Bằng chứng gán nhãn có thể là **input witness `null`**, trace `input → copy → length` và hợp đồng tham số. Nếu contract bắt buộc non-null nhưng caller vi phạm, cần xác định rule đang kiểm tra **callee safety**, **caller contract** hay cả hai trước khi gắn nhãn.

### 17.2. False positive nullness: guard của local đủ mạnh

```java
static int safeLength(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

Trên mọi đường đi tới `text.length()`, local `text` không bị gán lại sau guard nên khác null. Nếu rule vẫn báo NPE tại dereference ấy, đây là **ứng viên false positive có thể chứng minh** bằng CFG và giá trị local.

Không dùng kết luận này máy móc cho một **mutable field** được đọc lại qua getter: field có thể bị sửa trong lời gọi callback hoặc luồng khác; quan hệ “đã kiểm tra một lần” chưa chắc áp dụng cho lần đọc sau.

### 17.3. False positive resource: ownership transfer

```java
static java.io.InputStream openForCaller(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.newInputStream(path);
}
```

Nếu hợp đồng API nói rõ **caller sở hữu và phải đóng stream trả về**, không gọi `close()` trong factory là **chuyển ownership hợp lệ**, không mặc nhiên là resource leak. Một checker không hiểu transfer có thể báo giả.

Nhãn phải kèm **hợp đồng ownership**, đường return và khả năng resource còn mở. Nếu hợp đồng không rõ, nên để `UNDETERMINED` thay vì tùy tiện quyết định.

### 17.4. True positive taint: input ngoài vào SQL string

```java
static java.sql.ResultSet unsafe(
        java.sql.Connection connection, String external)
        throws java.sql.SQLException {

    String query = "SELECT id FROM users WHERE name = '" + external + "'";
    java.sql.Statement statement = connection.createStatement();
    return statement.executeQuery(query);
}
```

Đây là **mẫu minh họa không an toàn**, đồng thời resource ownership của `Statement/ResultSet` chưa được xử lý rõ ràng. Nếu `external` đến từ nguồn chưa tin cậy, nó có thể thay đổi cú pháp SQL; một taint rule đúng có thể báo **TP** tại query sink.

Không nên dùng đoạn này trong production. Để sửa, dùng truy vấn tham số hóa:

```java
static int countByName(
        java.sql.Connection connection, String external)
        throws java.sql.SQLException {

    String query = "SELECT id FROM users WHERE name = ?";
    int count = 0;

    try (java.sql.PreparedStatement statement =
            connection.prepareStatement(query)) {
        statement.setString(1, external);

        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                count++;
            }
        }
    }
    return count;
}
```

Một analyzer không phân biệt `PreparedStatement.setString` với nối input vào SQL có thể báo **false positive** ở ví dụ đã sửa. Nhưng kết luận cần xem **đúng sink, statement text và param binding**.

### 17.5. Ca “unknown”: callee động chưa được giải quyết

```java
interface Transformer {
    String transform(String input);
}

static String process(Transformer transformer, String external) {
    return transformer.transform(external);
}
```

Nếu chỉ có interface và không biết implementation, không thể kết luận `transform` chắc chắn làm sạch input hay chắc chắn đưa input đến sink. Nhãn an toàn/phạm lỗi phụ thuộc **implementation, call graph và hợp đồng**. Đây là lý do bộ mẫu cần nhãn `UNDETERMINED` và lưu giả định môi trường.

## 18. So sánh hai ngưỡng trên cùng một phiên bản công cụ

Để tách tác động **của threshold** khỏi tác động của code hoặc analyzer, hãy giữ cố định:

1. **Commit/source và artifact bytecode**.
2. **Analyzer version, plugin version và ruleset**.
3. **JDK/compiler, classpath, source set và entry points**.
4. **Include/exclude, timeout, heap/config và model summary**.
5. **Baseline/suppression và cách ghép logical issues**.
6. **Bản labeled corpus và định nghĩa nhãn**.

Sau đó áp ngưỡng `T_old` và `T_candidate` lên **cùng tập case** hoặc chạy hai cấu hình tương đương đã được kiểm soát, rồi so danh sách hiển thị theo case ID.

Nếu đồng thời nâng version analyzer và đổi threshold, một finding biến mất **không thể quy hết** cho ngưỡng: thay đổi thuật toán hoặc call graph cũng có thể là nguyên nhân.

### 18.1. Tạo bảng thay đổi quyết định

```text
case_id | gold_label | old_alert | new_alert | action
------------------------------------------------------
P05     | BUG        | true      | false     | LOST_TRUE_POSITIVE
P06     | BUG        | true      | false     | LOST_TRUE_POSITIVE
P07     | BUG        | true      | false     | LOST_TRUE_POSITIVE
N11     | NOT_BUG    | true      | false     | REMOVED_FALSE_POSITIVE
N12     | NOT_BUG    | true      | false     | REMOVED_FALSE_POSITIVE
```

Bảng này giúp người review thấy **đúng những finding bị ảnh hưởng**, thay vì chỉ nhận con số “warning giảm 45%”.

### 18.2. Trạng thái chưa hoàn tất không được tính là negative

Nếu một rule timeout hoặc file bị exclude ở lần chạy mới:

```text
case_id = P05
old = alert
new = no finding
analysis_status = TIMED_OUT
```

Không được tự gắn `new_alert=false` rồi xem như case âm tính do threshold. Trạng thái đúng là **chưa đủ kết quả để so sánh**, và quality gate phải ghi nhận việc thực thi chưa đầy đủ.

## 19. Chọn policy theo chi phí nhưng không đánh đổi mù quáng

Một nhóm có thể mô hình hóa thiệt hại giả định:

\[
L(T)=C_{\mathrm{FP}}\cdot FP(T)+C_{\mathrm{FN}}\cdot FN(T),
\]

với `C_FP` là chi phí trung bình khi điều tra một FP và `C_FN` là chi phí khi bỏ sót một lỗi thật. Công thức này **chỉ minh họa quyết định**, không thay thế đánh giá rủi ro thực tế.

### 19.1. Ví dụ tính

Từ bảng 20 mẫu:

- `T=0.60`: `FP=4, FN=1`.
- `T=0.80`: `FP=2, FN=4`.

Nếu giả định `C_FP=1` và `C_FN=10` (đơn vị chi phí tượng trưng):

\[
\begin{aligned}
L(0.60)&=4\cdot1+1\cdot10=14,\\
L(0.80)&=2\cdot1+4\cdot10=42.
\end{aligned}
\]

Theo giả định này, `T=0.80` tệ hơn dù số cảnh báo ít hơn.

**Không có một `C_FN` chung cho toàn dự án.** Một lỗi SQL injection ở endpoint quản trị, lỗi resource ở batch nội bộ và style warning có hậu quả rất khác nhau. Nếu cần cost model thực tế, phải phân tầng theo **rule/severity/attack surface** và công bố cách ước tính.

### 19.2. Ràng buộc trước khi tối ưu

Thay vì tối ưu một chỉ số trung bình, chính sách có thể nêu:

- **Không tăng FN** trên bộ mẫu đã xác minh của rule critical security.
- Recall trên một tập holdout trọng yếu phải đạt **ngưỡng tối thiểu** đã duyệt, với độ bất định được báo cáo.
- Khối lượng triage phải nằm trong ngân sách nhóm review.
- Không có regression ở **coverage thực thi** hay phạm vi source/bytecode.
- Các finding `UNDETERMINED` quan trọng phải có người review thay vì tự bị ẩn.

Các ràng buộc này giúp phân biệt “giảm nhiễu” với “giảm khả năng quan sát rủi ro”.

## 20. Không nhất thiết thay ngưỡng toàn dự án: những cách giảm nhiễu an toàn hơn

Nếu nguyên nhân chính là một số rule quá bảo thủ, tăng một ngưỡng toàn cục thường là công cụ thô. Hãy ưu tiên xử lý **nguyên nhân**:

| Nguyên nhân FP | Biện pháp nên thử trước |
|---|---|
| Mất guard qua nhánh | Tăng path sensitivity có kiểm soát; cải thiện rule/model |
| Thiếu annotation/contract | Bổ sung `@Nullable`/`@NonNull`, ownership hoặc summary hợp lệ |
| Gộp alias quá rộng | Cải thiện points-to/field sensitivity ở rule cần thiết |
| Reflection/DI thiếu model | Cung cấp entry points, classpath hoặc config được tool hỗ trợ |
| Một nhóm finding lịch sử lặp lại | Baseline có owner và hạn review, không giấu finding mới |
| Một rule style không phù hợp dự án | Điều chỉnh cấu hình **riêng rule** theo tiêu chuẩn code |
| Nhiều warning trùng cùng bug | Deduplicate/group bằng logical issue, không bỏ tất cả tín hiệu |
| CI chỉ muốn chặn bug nghiêm trọng | Tách **hiển thị**, **triage** và **merge gate** theo policy |

Thêm annotation hoặc suppression chỉ vì muốn số cảnh báo giảm có thể làm mô hình mất soundness. Cần xác minh **hợp đồng thật của code** trước khi cung cấp assumption cho analyzer.

### 20.1. Các lớp cấu hình nên độc lập

- **Detector scope:** những file/method/rule nào thực sự chạy.
- **Detection threshold:** xác định candidate hay finding.
- **Presentation threshold:** những finding nào hiển thị trong IDE/report.
- **Gate threshold:** finding nào chặn build/merge/release.
- **Suppression/baseline:** ngoại lệ đã review.

Trong một số công cụ, các lớp này không tách hoàn toàn hoặc có tên khác; cần kiểm tra chính xác. Dù thế nào, **ẩn ở presentation layer** vẫn khác **không chạy rule**. Nếu chỉ muốn tránh làm ngập IDE, đừng vô tình tắt phân tích bảo mật trong CI.

## 21. Quy trình thử nghiệm trước khi thay toàn dự án

Một kế hoạch kiểm nghiệm có thể tổ chức như sau.

### Giai đoạn A — Chốt mục tiêu và các điều kiện bất di bất dịch

1. Nêu vấn đề có số liệu: “triage mất X giờ/tuần”, “Y FP thuộc rule Z”.
2. Xác định chính xác tham số `T` và ngữ nghĩa của nó.
3. Đánh dấu các rule **không được phép giảm recall** theo policy.
4. Chốt đơn vị đo, thước đo thành công và cách xử lý `UNKNOWN`.
5. Tách quality gate bắt buộc khỏi các gợi ý trình bày ở IDE.

### Giai đoạn B — Tạo và thẩm định labeled corpus

1. Lấy mẫu theo rule/severity/module/score bucket.
2. Bổ sung target **không cảnh báo** và bug đã được xác minh để có thông tin FN.
3. Review độc lập, giải quyết bất đồng và giữ bằng chứng.
4. Ghi lại sai lệch do sampling và những vùng chưa đủ dữ liệu.
5. Tách validation và holdout; tránh dùng holdout để thử lặp lại vô hạn.

### Giai đoạn C — Đánh giá offline

1. Chạy hoặc lấy score từ **một lần phân tích hoàn tất** trên đúng input.
2. Thử một tập ngưỡng ứng viên đã xác định.
3. Lập confusion matrix tổng và **theo từng nhóm critical**.
4. Đếm từng **lost true positive**, nhất là finding có khả năng gây thiệt hại cao.
5. Xác minh độ bất định, cost, số lượng finding, tải triage.
6. Dùng holdout để kiểm tra quyết định và ghi kết quả chưa chắc chắn.

### Giai đoạn D — Thử nghiệm có kiểm soát

1. Bật **shadow mode**: ngưỡng mới tạo report phụ nhưng không thay gate chính thức.
2. So các finding thực tế giữa chính sách cũ và mới trên cùng commit.
3. Review mẫu những finding mới sẽ bị ẩn và những module nhiều noise.
4. Kiểm tra CPU, timeout, skipped units, report provenance và nguồn dữ liệu.
5. Nếu không đạt điều kiện hoặc có một regression nghiêm trọng, dừng triển khai.
6. Chỉ triển khai rộng khi có quyết định được duyệt và **đường rollback** rõ ràng.

### Giai đoạn E — Theo dõi sau thay đổi

- Theo dõi tỷ lệ warning/finding, số case được review, precision của mẫu mới được xác minh.
- Rà soát những bug production hoặc bug được review thủ công mà analyzer không báo.
- Theo dõi theo từng rule/severity, tránh chỉ tổng hợp toàn dự án.
- Cảnh báo khi **tool/ruleset/classpath thay đổi** làm score distribution dịch chuyển.
- Định kỳ đánh giá lại corpus và assumptions; không mặc định ngưỡng tốt mãi mãi.

## 22. Quality gate cho thay đổi ngưỡng

Một thay đổi cấu hình ngưỡng nên được review như **thay đổi khả năng phát hiện lỗi**, không chỉ chỉnh UI.

### 22.1. Ba trạng thái chính

| Trạng thái | Điều kiện |
|---|---|
| **PASS** | Corpus và provenance hợp lệ; phân tích hoàn tất; chỉ số và ràng buộc rủi ro đáp ứng policy; được duyệt |
| **REJECT/FAIL** | Ngưỡng đề xuất làm mất true positive critical, vượt giới hạn FN hoặc vi phạm policy |
| **INCOMPLETE/UNKNOWN** | Thiếu nhãn, thiếu FN sampling, rule timeout, file bị skip, score không so sánh được, report không đúng version |

Một tập 20 ca trong ví dụ **chưa đủ** để cho phép thay ngưỡng trên mọi rule trong hàng triệu dòng Java. Nó có thể đủ để **chứng minh có đánh đổi rõ ràng**, đặc biệt khi việc tăng ngưỡng làm mất các bug thật đã xác nhận.

### 22.2. Giả mã gate minh họa

```text
function evaluateThresholdChange(oldRun, candidateRun, corpus, policy):
    if not sameCommitAndInputs(oldRun, candidateRun):
        return INCOMPLETE("Non-comparable runs")

    if not bothRunsCompleteForRequiredRules:
        return INCOMPLETE("Timeout, skip or missing rule execution")

    if not labelsAndEvidenceValid(corpus):
        return INCOMPLETE("Unadjudicated or invalid corpus")

    oldMetrics = confusionMatrix(corpus, oldRun)
    newMetrics = confusionMatrix(corpus, candidateRun)

    lostTruePositives = confirmedBugCasesWhere(
        oldRun.alert == true && candidateRun.alert == false
    )

    if anyCritical(lostTruePositives):
        return REJECT("Critical true positive would disappear")

    if violatesPerRuleRecallOrCostConstraints(newMetrics, policy):
        return REJECT("Threshold violates approved guardrails")

    if not enoughRepresentativeEvidence(newMetrics, policy):
        return INCOMPLETE("Sample size or FN evidence insufficient")

    return PASS("Validated threshold candidate for declared scope")
```

Đây là **giả mã thiết kế**, không phải API của một công cụ phân tích Java cụ thể. Nếu tool thay đổi **tập candidate** theo threshold, không thể chỉ lọc một file score cố định: phải chạy từng cấu hình và đánh giá **end-to-end** với đủ scope.

## 23. Những lỗi triển khai thực tế và cách nhận diện

### 23.1. Thay score threshold nhưng đồng thời tắt rule

```text
Before:
    taintRule = enabled
    threshold = 0.60

After:
    taintRule = disabled
    threshold = 0.80
```

Đây **không phải thí nghiệm riêng về ngưỡng**. Mọi so sánh FN/FP phải ghi thay đổi rule; tốt nhất giữ rule enablement cố định trong phép thử ngưỡng.

### 23.2. Chỉ đếm warning bị ẩn, không đếm bug bị mất

```text
Reported warnings: 500 -> 200
Review time:        30h -> 12h
```

Đây là tín hiệu vận hành, nhưng chưa đủ. Cần biết trong 300 warning bị ẩn, có bao nhiêu là `CONFIRMED_BUG`, đặc biệt ở rule bảo mật hoặc nơi chương trình xử lý dữ liệu quan trọng.

### 23.3. Một reviewer tự xác nhận mọi nhãn

Khi một cá nhân đã quyết định ngưỡng `0.80`, họ có thể vô thức đánh giá các warning dưới `0.80` là “không quan trọng”. Nên review độc lập, rubric rõ và phân xử bất đồng.

### 23.4. Gộp label `UNDETERMINED` vào negative

Nếu 30 ca thiếu trace bị gắn “false positive” vì chưa tái hiện, precision sẽ bị đánh giá sai và khuyến khích làm mất thông báo. **Unknown không phải TN/FP** cho đến khi có đủ bằng chứng xác nhận.

### 23.5. Corpus chỉ đến từ code test nhỏ

Một tập nhỏ các chương trình toy không phản ánh callback, Spring DI, reflection, concurrency, generated classes hoặc JNI của production. Cần có mẫu từ kiến trúc, classpath và build thực tế.

### 23.6. Không kiểm tra báo cáo và scope mới

Ngưỡng thay đổi đúng nhưng task analyzer bị `NO-SOURCE`, parser lỗi hoặc module `gateway` bị exclude thì con số 0 không có ý nghĩa. Cần xác minh **expected units, analyzed units, rule status, version, commit**.

### 23.7. Dùng một threshold cho mọi severity

Score cao/thấp mô tả một tín hiệu; severity mô tả tác động khi lỗi thật. Không được dùng score thấp làm lý do tự động bỏ finding có tác động cao nếu policy yêu cầu reviewer xem xét.

### 23.8. Lặp lại thử nghiệm trên holdout đến khi ra kết quả đẹp

Nếu liên tục thay ngưỡng sau khi xem từng bug của holdout, holdout **không còn độc lập**. Cần làm mới bộ đánh giá hoặc xem đây là validation, và trình bày giới hạn thống kê.

## 24. Bài tập thực hành

### Bài 1 — Tính confusion matrix

Một tập có `12` bug thật, `18` trường hợp không bug. Với ngưỡng `T`, tool báo `9` bug thật và `6` trường hợp không bug. Hãy tính `TP, FP, FN, TN`.

### Bài 2 — Precision và recall

Dùng kết quả bài 1, tính precision, recall, FPR và F1. Điều gì xảy ra với recall nếu tăng ngưỡng và ba bug thật bị bỏ thêm, giả sử không có bug nào mới được phát hiện?

### Bài 3 — Tăng ngưỡng từ `0.60` lên `0.80`

Với corpus 20 ca của bài, bao nhiêu FP biến mất và bao nhiêu TP bị mất? Tại sao không được tuyên bố “đã cải thiện chất lượng” chỉ bằng số warning giảm?

### Bài 4 — Nhận diện rủi ro của một nhóm rule

Trong corpus, tại `T=0.80`, recall taint là bao nhiêu? Nêu một hướng ra quyết định thận trọng hơn áp dụng ngưỡng `0.80` cho toàn dự án.

### Bài 5 — Không có candidate

Một lỗi thật đi qua reflection mà analyzer không tạo finding và cũng không có score. Nó có xuất hiện như FN trong phép tính chỉ dựa trên 20 dòng `score+label` không? Cần thay đổi thiết kế đánh giá thế nào?

### Bài 6 — Nhãn chưa rõ

Một finding resource leak báo ở method trả `InputStream`, nhưng chưa rõ caller hay callee sở hữu stream. Có thể gắn ngay nhãn `CONFIRMED_NOT_BUG` không? Cần bằng chứng gì?

### Bài 7 — Thiên lệch lấy mẫu

Một corpus chọn 50 bug thật và 50 false positive từ danh sách ticket do developer tự gửi. Precision `75%` tính trên corpus ấy có thể được diễn giải là precision production không? Vì sao?

### Bài 8 — Data leakage

Một bug gốc xuất hiện ở hai call site gần giống nhau. Một finding được đặt ở development set, finding còn lại ở holdout. Rủi ro gì xảy ra và nên chia như thế nào?

### Bài 9 — Score và severity

Một warning command injection có confidence `0.45` nhưng impact critical, trong khi một warning naming có confidence `0.99` và impact low. Nên ưu tiên triage thế nào? Vì sao không chỉ dựa vào một ngưỡng score?

### Bài 10 — Bị mất do cấu hình scope

Sau khi tăng ngưỡng, tool báo 0 finding ở module `gateway`; log cho thấy task bị `SKIPPED`. Có thể kết luận cảnh báo dưới ngưỡng đã được lọc chính xác không? Gate nên là gì?

### Bài 11 — Áp dụng công thức cost

Cho `C_FP=1`, `C_FN=10` và dữ liệu `T=0.60` là `FP=4,FN=1`; `T=0.80` là `FP=2,FN=4`. Tính chi phí minh họa của mỗi ngưỡng và chỉ ra phương án ít chi phí hơn theo giả định.

### Bài 12 — Lập kế hoạch thử

Bạn được giao giảm cảnh báo ở một Java monorepo có Spring, Gradle và vài rule taint nặng. Nêu năm loại bằng chứng bắt buộc phải thu thập trước khi đề xuất đổi ngưỡng toàn dự án.

### Bài 13 — Phân biệt suppression và sửa lỗi

Một finding biến mất sau khi thêm annotation suppression, không đổi code. Có thể gắn nhãn `RESOLVED_BUG` hoặc xem finding đó là TN trong corpus không? Cần ghi gì?

### Bài 14 — Chính sách triển khai

Holdout ít mẫu cho thấy precision tăng nhẹ, nhưng một bug SQL injection đã xác nhận không còn được cảnh báo ở ngưỡng mới. Với policy “không mất TP critical”, quyết định `PASS`, `REJECT` hay `INCOMPLETE` là gì? Nếu hai lần quét còn khác classpath thì sao?

### Gợi ý đáp án

- **Bài 1:** `TP=9`; `FP=6`; `FN=12-9=3`; `TN=18-6=12`.
- **Bài 2:** Precision `9/15=60%`; recall `9/12=75%`; FPR `6/18≈33.33%`; F1 `18/(18+6+3)=18/27≈66.67%`. Nếu mất thêm 3 TP, recall giảm còn `6/12=50%`.
- **Bài 3:** Mất `2 FP` (N11, N12) nhưng cũng mất `3 TP` (P05–P07); số finding thấp không chứng minh ít rủi ro hơn.
- **Bài 4:** Taint recall `1/3≈33.33%`. Cân nhắc threshold riêng, giữ finding critical để review, cải thiện summary/model và lấy thêm mẫu trước khi quyết định.
- **Bài 5:** Không. Đây là FN end-to-end trước scoring. Cần bug corpus độc lập, kiểm tra những case không sinh candidate và đo recall của cả pipeline.
- **Bài 6:** Không. Cần xác định ownership/transfer contract, các đường exception, close qua caller/alias/wrapper và phạm vi tool đã phân tích.
- **Bài 7:** Không. Ticket tự gửi là mẫu thiên lệch theo khó chịu/độ nổi bật; còn có selection bias, prevalence và thiếu ca không được cảnh báo.
- **Bài 8:** Leakage vì hai mẫu mang thông tin cùng bug. Nên chia theo logical issue/group, project hoặc thời gian phù hợp mục tiêu.
- **Bài 9:** Cần review rủi ro cao theo policy dù score thấp, còn naming có thể xử lý ở mức style. Impact và confidence là hai chiều khác nhau.
- **Bài 10:** Không. Task skip làm không có chứng cứ phân tích hoàn tất. Gate `INCOMPLETE`; phải sửa scope trước khi so kết quả ngưỡng.
- **Bài 11:** `L(0.60)=4+10=14`, `L(0.80)=2+40=42`. Theo chi phí giả định, `0.60` ít thiệt hại hơn.
- **Bài 12:** Cần corpus có nhãn và bằng chứng, sample không cảnh báo/bug thật cho FN, phân tầng theo rule/severity/module, provenance analyzer/commit/classpath, manifest và completion, confusion matrix nhiều ngưỡng, holdout và policy rollback.
- **Bài 13:** Không. Ghi `SUPPRESSED` kèm lý do, người duyệt và contract; suppression không chứng minh bug không còn.
- **Bài 14:** Nếu dữ liệu so sánh hợp lệ và bug critical chắc chắn bị mất, `REJECT` theo policy. Nếu classpath khác nhau khiến hai lần quét không so được, `INCOMPLETE` cho đến khi thiết lập lại phép thử tương đương.

## 25. Checklist trước khi thay ngưỡng trên toàn dự án

- [ ] Đã xác định **tham số threshold thật sự có ý nghĩa gì** theo tool/version; không nhầm severity, confidence, rule enablement.
- [ ] Corpus có **đơn vị đánh giá rõ ràng** và định danh logical bug để tránh đếm trùng.
- [ ] Có **rubric và bằng chứng** cho mỗi nhãn; `UNDETERMINED` được báo riêng.
- [ ] Có mẫu đại diện theo **rule, severity, module, score bucket và loại code**.
- [ ] Có cách kiểm tra **bug không được cảnh báo**, không chỉ review những finding đã hiện.
- [ ] Đã phân biệt **FN do threshold** với **FN do detector/scope/model**.
- [ ] Báo cả `TP/FP/FN/TN` cùng precision, recall, FPR, F1 và **số mẫu**.
- [ ] Có bảng **lost true positives** cho chính những case bị ẩn bởi thay đổi.
- [ ] Rule critical security và entry point quan trọng được đánh giá **riêng**, không che bởi trung bình.
- [ ] Không diễn giải score là xác suất nếu chưa có kiểm tra hiệu chuẩn.
- [ ] Đã kiểm tra **prevalence, sampling bias, data leakage và độ bất định**.
- [ ] Hai lần quét có cùng **commit, JDK, artifact, classpath, ruleset, tool version, scope** hoặc khác biệt được kiểm soát.
- [ ] Không có `SKIPPED`, `TIMED_OUT`, parse error, missing dependency hay report cũ ảnh hưởng rule bắt buộc.
- [ ] Đã so cả **số finding** và **chất lượng finding**; không tối ưu số 0 đơn thuần.
- [ ] Đã thử giải pháp **per-rule, model improvement, grouping, baseline có kiểm soát** trước khi sửa threshold toàn cục.
- [ ] Có kế hoạch **shadow run, rollback, theo dõi sau rollout** và người duyệt thay đổi.
- [ ] Quality gate có trạng thái **PASS/REJECT/INCOMPLETE**, không biến thiếu dữ liệu thành PASS.

## 26. Tổng kết

**Ngưỡng cảnh báo là quyết định quản trị tín hiệu, không phải bản sửa cho lỗi trong mã.** Tăng ngưỡng có thể giảm false positive nhưng cũng có thể làm mất true positive, đặc biệt ở các rule khó như taint, nullness liên phương thức hoặc phân tích tài nguyên.

Muốn thay ngưỡng đáng tin cậy, trước hết phải có **bộ mẫu có nhãn độc lập, có chứng cứ và được chia theo nhóm rủi ro**. Từ đó tính confusion matrix và so sánh precision/recall ở các ngưỡng, kiểm tra chính những **bug thật sẽ không còn được báo**, và đo thêm false negative của **toàn bộ quy trình phát hiện**, không chỉ của bộ lọc score. Khi số mẫu nhỏ hoặc chọn có chủ đích, không được suy diễn phần trăm trực tiếp thành bảo đảm cho cả dự án.

Đối với Java, hiệu lực của một phép đánh giá còn phụ thuộc **CFG, data flow, points-to/alias, call graph, contract, source/bytecode, classpath và trạng thái hoàn tất**. Trước khi triển khai rộng trong IDE, build hoặc CI, hãy so sánh các ngưỡng trên cùng input và tool/ruleset, dùng holdout, thử shadow mode và chuẩn bị rollback. **Thành công không phải là “ít warning hơn”, mà là “giảm nhiễu có kiểm chứng mà vẫn giữ mức phát hiện lỗi thật theo chính sách đã duyệt”.**
