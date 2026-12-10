# Đo chỉ số khi một tài liệu chứa nhiều đối tượng cần đánh giá

Một API gửi sáu tài liệu JSON. Mỗi tài liệu có thể chứa nhiều đơn hàng; mỗi đơn lại chứa nhiều dòng hàng. Nếu chỉ đếm “tài liệu JSON hợp lệ”, một dòng hàng lỗi có thể bị che. Nếu mở rộng mọi dòng rồi dùng `COUNT(*)` để tính số tài liệu, tài liệu chứa nhiều dòng sẽ bị đếm nhiều lần. Nếu một tài liệu hỏng cú pháp, nó **không tạo ra dòng để đo**; loại nó khỏi mọi mẫu số khiến báo cáo chất lượng đẹp hơn nhưng che mất dữ liệu.

Bài **“Đo chỉ số khi một tài liệu chứa nhiều đối tượng cần đánh giá”** thuộc chương **Dữ liệu phân cấp**, module **DATA_QUALITY**, giải thích cách định nghĩa đúng **đơn vị đánh giá (grain), mẫu số, độ phủ và chính sách tổng hợp** trong cấu trúc **tài liệu → đơn hàng → dòng hàng**. Một kết quả đáng tin phải giải thích: **nhận được gì, kỳ vọng gì, quan sát được những thực thể nào, thực thể nào đủ điều kiện kiểm, lỗi tầng cha tác động ra sao và tỷ lệ nào đang được báo**.

Ví dụ xuyên suốt có **6 raw documents**, trong đó **5 parse được**, **4 có mảng orders đúng kiểu**, **9 đơn hàng quan sát**, **12 dòng hàng quan sát**. Có **4/9 đơn PASS** và **11/12 dòng hợp lệ về kiểu/miền**, nhưng chỉ **1/6 tài liệu đạt tất cả hard gates**. Nguồn cung cấp manifest độc lập kỳ vọng **12 đơn**, nên độ phủ trích xuất là **9/12** — khác hẳn tỷ lệ order PASS. Người học sẽ thực hành với **PostgreSQL `jsonb`** và **Java 17**, so sánh micro/macro metrics, rule dependency, tính đủ điều kiện và bài tập.

Trong **DATA_QUALITY**, chất lượng gồm **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, không chỉ kiểm định dạng. Mỗi chỉ số phải gắn **grain, nguồn, phiên bản, thời điểm as-of, tử số, mẫu số, điều kiện có thể đánh giá và cách xử lý unknown**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định grain tài liệu, đối tượng lồng nhau, phần tử mảng, rule result, finding và publication scope.
2. Phân biệt **raw count, parsed count, navigable document count, observed child count, expected child count và evaluable count**.
3. Tránh coi tài liệu malformed/sai cấu trúc là “0 đối tượng hợp lệ” rồi quên báo phần không quan sát được.
4. Đếm đúng cấp bằng `jsonb_array_elements`, `LATERAL` và `WITH ORDINALITY`; không nhân bản document qua join.
5. Tính **micro rate**, **macro rate**, **document-all-pass**, **order pass conditional** và **expected-order pass coverage**.
6. Phân biệt **line field validity**, **unique lineNo trong order**, **customer completeness**, **order total consistency** và **document readiness**.
7. Áp dụng `ALL/ANY/at least K`, xử lý mảng rỗng và tránh **vacuous truth** khi tất cả phần tử của tập rỗng “đều hợp lệ”.
8. Thiết kế rule dependency và kết luận `PASS/FAIL/UNKNOWN/NOT_EVALUATED/NOT_APPLICABLE`.
9. Dùng manifest nguồn đáng tin để đo expected-vs-observed, không tự suy expected từ số phần tử thực nhận.
10. Viết SQL PostgreSQL kiểm dữ liệu nhiều tầng, tạo status/finding và tổng hợp đúng 6/9/12.
11. Viết Java 17 đọc nested JSON, tránh sai kiểu, dùng số học tiền chính xác và tính các KPI theo grain.
12. Thiết kế dashboard theo source/tenant/schema version, biết khi nào dùng trọng số và tránh Simpson's paradox.
13. Kiểm thử lỗi **mảng rỗng, null, sai kiểu, ID trùng, reference unavailable, retry và correction đến muộn**.
14. Lưu numerator/denominator, rule version, evidence, lineage và đánh giá tác động tới downstream.
15. Giải các bài tập về tỷ lệ chất lượng khác nhau trên cùng một tập tài liệu.

## 2. Một tài liệu không phải một đối tượng duy nhất

Ví dụ:

~~~json
{
  "documentId": "D1",
  "orders": [
    {
      "orderId": "O101",
      "customerId": "C101",
      "lines": [
        {"lineNo": 1, "sku": "A", "qty": 2, "unitPrice": 100000},
        {"lineNo": 2, "sku": "B", "qty": 1, "unitPrice": 50000}
      ],
      "totalAmount": 250000
    },
    {
      "orderId": "O102",
      "customerId": "C102",
      "lines": [
        {"lineNo": 1, "sku": "C", "qty": 1, "unitPrice": 200000}
      ],
      "totalAmount": 200000
    }
  ]
}
~~~

Nó có **1 tài liệu**, **2 đơn**, **3 dòng**, hai phép đối soát `totalAmount`, một quyết định chất lượng tài liệu và nhiều rule checks ở các cấp khác nhau. Đếm một lần sai ở `$.orders[0].lines[1].qty` có thể làm **dòng → đơn → tài liệu** đều không được phát hành; nhưng một finding gốc **không cần bị nhân ba khi thống kê nguyên nhân**.

~~~mermaid
flowchart TD
  A["Raw document: source_record_id"] --> B{"Parse/root OK?"}
  B -- "Không" --> X["Document FAIL; children NOT_EVALUATED"]
  B -- "Có" --> C{"orders là array?"}
  C -- "Không" --> Y["Document FAIL; child grain UNOBSERVED"]
  C -- "Có" --> D["Observed orders: (raw_id, order_index)"]
  D --> E{"lines là array?"}
  E -- "Không/rỗng" --> F["Order FAIL; line rules skipped"]
  E -- "Có phần tử" --> G["Observed lines: (raw_id, order_index, line_index)"]
  G --> H["Line validity + within-order uniqueness"]
  H --> I["Order customer + arithmetic checks"]
  I --> J["Document ALL/ANY gate + metrics"]
  X --> K["Coverage/audit"]
  Y --> K
  J --> K
~~~

### 2.1. Grain đúng cho từng phép đếm

| Cấp | Khóa quan sát/logic | Chỉ số | Lỗi hay gặp |
|---|---|---|---|
| Raw arrival | `source_record_id` | Tất cả message/tệp nhận | Bỏ malformed khỏi mẫu số |
| Logical document | `(source,tenant,documentId,version)` | Uniqueness theo source/tenant | Gộp retry và correction thành một |
| Observed order | `(raw_id,order_index)` | Order pass, order coverage | Chỉ dùng `orderId` dù key null/trùng |
| Logical order | `(source,tenant,orderId,version)` | Business duplicate | Trộn ID giữa tenant |
| Observed line | `(raw_id,order_index,line_index)` | Line type/domain validity | Dùng `lineNo` làm path khi lineNo trùng |
| Logical line | `(orderKey,lineNo)` | Uniqueness trong order | Mất hai dòng trùng sau GROUP BY |
| Rule evaluation | `(entity,ruleId,policyVersion,runId)` | Rule coverage/pass/fail | Coi thiếu rule result là PASS |
| Finding | `(evaluationId,path,reasonCode)` | Root causes/errors | Nhân một lỗi qua ba cấp |

**`order_index`/`line_index` thường bắt đầu từ 0**, còn `lineNo` là giá trị nghiệp vụ. Khi hai dòng cùng `lineNo=1`, cả hai vẫn tồn tại ở vị trí khác nhau và phải được giữ để đối soát.

## 3. Sáu loại mẫu số dễ bị đánh đồng

1. **Received:** tất cả raw documents thực sự nhận.
2. **Parsed:** tài liệu parse JSON thành công.
3. **Navigable:** tài liệu có đúng cấu trúc parent để duyệt, ví dụ `orders` là array.
4. **Observed:** số child objects/elements thật sự đọc được, kể cả những child bị lỗi.
5. **Eligible/evaluable:** số đối tượng có đủ tiền đề **cho một rule cụ thể**.
6. **Expected:** số đối tượng đáng lẽ phải có theo **manifest độc lập hoặc hợp đồng nguồn**.

Ký hiệu:

\[
D=\#\mathrm{rawDocs},\quad D_p=\#\mathrm{parsedDocs},
\quad D_a=\#\mathrm{documentsWithOrdersArray}.
\]

\[
O_{\mathrm{obs}}=\sum_{d\in D_a}\#\mathrm{orders}(d),\quad
O_{\mathrm{exp}}=\sum_{d\in D}\mathrm{expectedOrders}(d).
\]

\[
L_{\mathrm{obs}}=\sum_{o:\,\mathrm{linesIsArray}(o)}
\#\mathrm{lines}(o).
\]

**Không ngầm đặt \(\#lines=0\) khi parent không parse được.** Ở phần tổng hợp quan sát, có thể tính 0 phần tử được trích xuất từ tài liệu đó, nhưng kết luận phải là **UNOBSERVED/NOT_EVALUATED** thay vì “parent có mảng rỗng hợp lệ”.

### 3.1. Empty, missing, null và malformed khác nhau

| Input | Quan sát được mảng con? | Diễn giải |
|---|---|---|
| `"orders":[]` | Có, length=0 | Array rỗng; có thể FAIL minItems |
| `"orders":{}` | Không | Wrong type; child checks NOT_EVALUATED |
| Không có `orders` | Không | Missing required property |
| `"orders":null` | Không | JSON null, không phải array |
| Raw sai JSON syntax | Không | Không có cây để truy |
| `orders:[null,{}]` | Có 2 slots | Hai observed elements; một sai shape |

Cẩn thận PostgreSQL: **JSON null** là giá trị `'null'::jsonb`, khác **SQL NULL**. `->>` dễ làm mất phân biệt missing/null nếu dùng quá sớm.

## 4. Bộ dữ liệu xuyên suốt: sáu raw documents

Nguồn `SALES/T1` gửi sáu tài liệu, mỗi tài liệu có `expected_orders` từ **envelope/manifest được xác minh độc lập**, cùng phạm vi ngày nghiệp vụ **2026-12-09**. Expected count **không được suy từ** chính `orders.length` của payload đang được đánh giá.

| Raw ID | Parse? | `orders` array? | Expected orders | Observed orders | Observed lines | Lỗi chính |
|---|---|---|---:|---:|---:|---|
| **D1** | Có | Có | 2 | **2** | **3** | Không |
| **D2** | Có | Có | 3 | **3** | **5** | O202 qty null, O203 sai tổng |
| **D3** | Có | Có | 2 | **2** | **2** | O301 lines rỗng, O302 trùng lineNo |
| **D4** | Có | Có | 2 | **2** | **2** | O402 thiếu customerId |
| **D5** | Có | Không (`orders` là object) | 2 | Không thể duyệt | Không thể duyệt | ORDERS_NOT_ARRAY |
| **D6** | Không (malformed) | Không đánh giá | 1 | Không thể duyệt | Không thể duyệt | JSON_SYNTAX |
| **Tổng** | **5/6** | **4/6** | **12** | **9** | **12** | |

Không cộng “không thể duyệt” thành “mọi child sai kiểu”; chỉ biết phần này **không quan sát được**. Trong phạm vi nguồn, ta có thể báo **9 observed orders / 12 expected** nhưng phải kèm **2 documents chưa trích xuất được** để giải thích vì sao thấp.

### 4.1. Chín observed orders và kết luận

| Doc | Order | Customer | Lines | Line type validity | Calculated total | Declared total | Order outcome |
|---|---|---|---:|---|---:|---:|---|
| D1 | **O101** | C101 | 2 | 2/2 | **250.000** | 250.000 | **PASS** |
| D1 | **O102** | C102 | 1 | 1/1 | **200.000** | 200.000 | **PASS** |
| D2 | **O201** | C201 | 2 | 2/2 | **180.000** | 180.000 | **PASS** |
| D2 | **O202** | C202 | 2 | **1/2**: qty null | Không đủ tiền đề | 125.000 | **FAIL_LINE_INVALID** |
| D2 | **O203** | C203 | 1 | 1/1 | **100.000** | **110.000** | **FAIL_TOTAL_MISMATCH** |
| D3 | **O301** | C301 | **0** | Không có mẫu số line | Không đánh giá | 0 | **FAIL_LINES_EMPTY** |
| D3 | **O302** | C302 | 2 | 2/2 về type, `lineNo=1` hai lần | **100.000** | 100.000 | **FAIL_DUPLICATE_LINE_NO** |
| D4 | **O401** | C401 | 1 | 1/1 | **50.000** | 50.000 | **PASS** |
| D4 | **O402** | **Missing** | 1 | 1/1 | **80.000** | 80.000 | **FAIL_CUSTOMER_ID** |

Chính sách minh họa `DQ-HIER-V1`: order cần `orderId`, `customerId` nonblank; `lines` phải là array **ít nhất một phần tử**; từng line là object có `lineNo` positive integer không trùng trong order, `sku` nonblank, `qty` positive integer và `unitPrice` nonnegative integer VND; `totalAmount` nonnegative integer và bằng \(\sum qty\times unitPrice\) khi đủ tiền đề. **Document PASS khi parse/shape hợp lệ, có ít nhất một order và mọi order PASS**.

### 4.2. Mười hai observed line elements

| Order | Các dòng | Line valid / observed |
|---|---|---:|
| O101 | (1,A,2,100000); (2,B,1,50000) | **2/2** |
| O102 | (1,C,1,200000) | **1/1** |
| O201 | (1,D,1,100000); (2,E,2,40000) | **2/2** |
| O202 | (1,F,**null**,75000); (2,G,1,125000) | **1/2** |
| O203 | (1,H,1,100000) | **1/1** |
| O301 | `lines=[]` | **N/A, không phải 0/0 PASS** |
| O302 | (1,I,2,30000); (**1**,J,1,40000) | **2/2 về kiểu** |
| O401 | (1,K,1,50000) | **1/1** |
| O402 | (1,L,1,80000) | **1/1** |
| **Tổng** | | **11/12** |

O302 có hai line đúng kiểu nhưng một **rule uniqueness ở order** FAIL. Không biến duplicate `lineNo` thành “line type invalid” khi đang đo trường hợp khác.

## 5. Các tỷ lệ cần báo riêng

### 5.1. Parse và khả năng duyệt

\[
\mathrm{parseRate}=\frac56=\boxed{83{,}33\%};
\qquad
\mathrm{navigableDocRate}=\frac46=\boxed{66{,}67\%}.
\]

Trong số parse được, \(\mathrm{navigableGivenParsed}=4/5=80\%\). Phải nói rõ đây là **conditional** rate, không thay `4/6`.

### 5.2. Độ phủ theo manifest

\[
\mathrm{orderObservationCoverage}
=\frac{9}{12}
=\boxed{75\%}.
\]

Độ phủ chỉ có nghĩa nếu `expected_orders` đến từ nguồn độc lập đáng tin và cùng grain. Nếu expected count chưa xác minh, đánh **UNKNOWN** cho expected coverage thay vì làm tròn một tỷ lệ vô nghĩa.

### 5.3. Order pass rate theo observed orders

\[
\mathrm{observedOrderPassRate}
=\frac{4}{9}
\approx\boxed{44{,}44\%}.
\]

Có 5 FAIL: O202, O203, O301, O302, O402. Đây là **tỷ lệ trên các đơn quan sát**, không mô tả 3 đơn kỳ vọng chưa thấy.

### 5.4. Line field validity

\[
\mathrm{lineValidityRate}
=\frac{11}{12}
\approx\boxed{91{,}67\%}.
\]

Chỉ số này nói về **field/type/domain của line elements đã quan sát**, không phải mọi kiểm tra của order. O302 có hai dòng đúng kiểu nhưng trùng khóa nghiệp vụ `lineNo`.

### 5.5. Rule tổng tiền có điều kiện

Có **7/9 orders** đủ dữ liệu kiểm tổng: O101, O102, O201, O203, O302, O401, O402. Hai đơn không đủ tiền đề: **O202 qty null**, **O301 lines rỗng**. Trong bảy lần đánh giá, **6 PASS**, **1 FAIL_TOTAL_MISMATCH** (O203).

\[
\mathrm{totalRuleCoverage}=\frac79
=\boxed{77{,}78\%};
\quad
\mathrm{totalPassGivenEvaluable}=\frac67
=\boxed{85{,}71\%}.
\]

\[
\mathrm{totalMismatchGivenEvaluable}=\frac17
=\boxed{14{,}29\%}.
\]

Không tự gán O202 tổng **125.000 hợp lệ** chỉ vì đó là tổng của các line còn tính được: một line có qty null nên không đủ bằng chứng.

### 5.6. Document-all-pass và expected-order pass coverage

Chỉ **D1** đạt tất cả hard rules:

\[
\mathrm{documentAllPassRate}=\frac16
=\boxed{16{,}67\%}.
\]

Trong khi đó, số expected orders **vừa quan sát được vừa PASS**:

\[
\mathrm{expectedOrderPassCoverage}
=\frac4{12}
=\boxed{33{,}33\%}.
\]

Đây là một chỉ số **end-to-end kết hợp observation và quality**, không thay cho `4/9`. Báo cùng lúc `9/12`, `4/9` và `4/12` để thấy nguyên nhân.

## 6. Micro và macro: hai cách cân trọng số

Tỷ lệ line validity theo **micro** gộp từng line:

\[
R_{\mathrm{micro}}
=\frac{\sum_o\mathrm{validLines}(o)}
{\sum_o\mathrm{observedLines}(o)}
=\frac{11}{12}
=\boxed{91{,}67\%}.
\]

Tỷ lệ theo **macro** cho mỗi **order có ít nhất một line** trọng số ngang nhau. Có **7 orders đạt 100% line validity**, riêng O202 đạt 1/2=50%; O301 có mảng rỗng nên **N/A**, không tính 0/0 thành 100%.

\[
R_{\mathrm{macro}}
=\frac{7\times100\%+50\%}{8}
=\boxed{93{,}75\%}.
\]

| Chỉ số | Đơn vị có một phiếu | Trả lời câu hỏi |
|---|---|---|
| Micro line rate | Mỗi observed line | Một dòng được chọn ngẫu nhiên hợp lệ về type/domain không? |
| Macro line rate by order | Mỗi order có lines | Tỷ lệ dòng hợp lệ của một order điển hình? |
| Order pass rate | Mỗi observed order | Bao nhiêu đơn vượt qua mọi hard rule? |
| Document-all-pass | Mỗi raw document | Bao nhiêu tài liệu hoàn toàn đạt? |
| Expected-order coverage | Mỗi order kỳ vọng từ manifest | Bao nhiêu đơn phải có đã được quan sát? |

**Macro cần có metric riêng cho nhóm rỗng.** Loại O301 khỏi mẫu số macro line rate là hợp lý vì không có phần tử, nhưng phải báo `emptyLinesOrders=1`; nếu bỏ qua, chất lượng có thể “tốt” do các phần không đánh giá được không được tính.

### 6.1. Macro order pass rate theo document

Trong bốn tài liệu có mảng orders:

| Doc | PASS orders / observed | Tỷ lệ |
|---|---|---:|
| D1 | 2/2 | **100%** |
| D2 | 1/3 | **33,33%** |
| D3 | 0/2 | **0%** |
| D4 | 1/2 | **50%** |

Trung bình tỷ lệ không trọng số:

\[
\frac{100\%+33{,}33\%+0\%+50\%}{4}
\approx\boxed{45{,}83\%}.
\]

Còn micro order pass là \(4/9=44{,}44\%\). Không tự đưa D5/D6 vào phép trung bình bằng cách đặt **0/0=0% hoặc 100%**: chúng là **document-level failures**, còn child rates là **chưa quan sát được**.

### 6.2. Simpson's paradox và nguồn nhiều kích thước

Giả sử nguồn A có 100 dòng với 99 PASS, nguồn B có 2 dòng với 1 PASS. Trung bình hai tỷ lệ ngang trọng số là \((99\%+50\%)/2=74{,}5\%\), trong khi micro là \(100/102\approx98{,}04\%\). Không cái nào tự sai; chúng trả lời hai câu hỏi. Khi tỷ trọng nguồn thay đổi giữa các kỳ, chỉ số tổng có thể cải thiện dù từng cohort xấu đi. Hãy giữ **numerator/denominator và cohort weight**, không lưu mỗi số phần trăm cuối.

## 7. ALL, ANY, K và bẫy mảng rỗng

| Gate | Ý nghĩa | Ví dụ |
|---|---|---|
| **ALL lines valid** | Mọi line đều hợp lệ **và có ít nhất một line** | O101 PASS, O202 FAIL |
| **ANY line valid** | Có một line hợp lệ | O202 TRUE nhưng order **vẫn FAIL** |
| **At least K** | Có K line hợp lệ | Tùy contract |
| **No critical finding** | Không có CRITICAL **và required checks hoàn tất** | Không tự PASS khi rule missing |
| **ALL orders PASS** | Tài liệu có ít nhất một order và mọi order PASS | D1 PASS |
| **ANY order PASS** | Có ít nhất một order đạt | D1, D2, D4; **không phải** document-all-pass |

Trong toán học, \(\forall x\in\varnothing:P(x)\) là đúng hiển nhiên. Trong Java, `emptyList.stream().allMatch(...)` trả TRUE. Nhưng đơn hàng không có dòng hàng có thể **FAIL minItems**. Vì vậy điều kiện nghiệp vụ **ALL PASS** phải đi cùng **nonempty, shape và evaluation-coverage guard**.

Một tài liệu có 999/1000 orders PASS có `orderPassRate=99,9%` nhưng hard gate **document-all-pass=FAIL**. Ngược lại, một tài liệu có một order PASS không tạo mẫu số lớn để suy xu hướng. **Metric, quality gate, impact và coverage là các khái niệm khác nhau.**


## 8. Rule dependency: không nhân một lỗi thành nhiều lỗi

| Trường hợp | Lỗi có bằng chứng | Các rule chưa thể chạy |
|---|---|---|
| D6 malformed JSON | JSON_SYNTAX tại document | Orders và lines NOT_EVALUATED |
| D5 orders sai kiểu | ORDERS_NOT_ARRAY | Child extraction NOT_EVALUATED |
| O301 lines rỗng | LINES_EMPTY tại order | Kiểm tổng tiền NOT_EVALUATED |
| O202 qty là JSON null | LINE_QTY_INVALID tại line | Kiểm tổng tiền NOT_EVALUATED |
| O203 tổng tiền lệch | TOTAL_MISMATCH tại order | Không thiếu tiền đề |
| Customer master outage | Chưa biết reference đúng/sai | CUSTOMER_REFERENCE UNKNOWN |
| Job validation timeout | Rule coverage chưa đủ | EVALUATION_INCOMPLETE UNKNOWN |

Một finding gốc tại **$.orders[1].lines[0].qty** có thể dẫn xuất **order O202 FAIL** và **document D2 FAIL**. Không vì có ba cấp mà nhân ba nguyên nhân lỗi. Muốn chấm KPI cấp rule cần đủ **evaluated/pass/fail/unknown/not_evaluated counts**; sự vắng mặt của finding không đồng nghĩa rule đã PASS.

## 9. Bẫy COUNT(*) sau khi mở rộng nhiều tầng

JOIN documents → orders → lines tạo **một row theo line**, không phải tài liệu. INNER JOIN còn làm mất tài liệu malformed và order có lines rỗng.

~~~sql
-- Anti-pattern; KHÔNG dùng làm document count.
SELECT COUNT(*) AS wrongly_called_documents
FROM raw_documents d
JOIN order_rows o ON o.raw_id=d.raw_id
JOIN line_rows l ON l.raw_id=o.raw_id
                AND l.order_index=o.order_index;
~~~

Giải pháp: **một view theo một grain**, tổng hợp trước rồi LEFT JOIN lên cha. Cờ **parent_navigable** phải đi cùng child count: NULL là không duyệt được, 0 là array thực sự rỗng. Đừng dùng COALESCE(NULL,0) rồi tuyên bố hai tình huống tương đương.

## 10. PostgreSQL: raw manifest và sáu JSON documents

Ví dụ chạy trong **một session PostgreSQL**, dùng TEMP TABLE/VIEW, không sửa production. Mỗi raw có expected_orders từ **envelope hoặc manifest độc lập**.

~~~sql
CREATE TEMP TABLE dq_hier_raw (
  raw_id TEXT PRIMARY KEY,
  source_system TEXT NOT NULL DEFAULT 'SALES',
  tenant_id TEXT NOT NULL DEFAULT 'T1',
  expected_orders INTEGER NOT NULL CHECK (expected_orders>=0),
  raw_json TEXT NOT NULL
);

INSERT INTO dq_hier_raw(raw_id,expected_orders,raw_json)
VALUES
('D1',2,$j$ {
 "documentId":"D1","orders":[
 {"orderId":"O101","customerId":"C101","lines":[
   {"lineNo":1,"sku":"A","qty":2,"unitPrice":100000},
   {"lineNo":2,"sku":"B","qty":1,"unitPrice":50000}],
  "totalAmount":250000},
 {"orderId":"O102","customerId":"C102","lines":[
   {"lineNo":1,"sku":"C","qty":1,"unitPrice":200000}],
  "totalAmount":200000}
 ]}$j$),

('D2',3,$j$ {
 "documentId":"D2","orders":[
 {"orderId":"O201","customerId":"C201","lines":[
   {"lineNo":1,"sku":"D","qty":1,"unitPrice":100000},
   {"lineNo":2,"sku":"E","qty":2,"unitPrice":40000}],
  "totalAmount":180000},
 {"orderId":"O202","customerId":"C202","lines":[
   {"lineNo":1,"sku":"F","qty":null,"unitPrice":75000},
   {"lineNo":2,"sku":"G","qty":1,"unitPrice":125000}],
  "totalAmount":125000},
 {"orderId":"O203","customerId":"C203","lines":[
   {"lineNo":1,"sku":"H","qty":1,"unitPrice":100000}],
  "totalAmount":110000}
 ]}$j$),

('D3',2,$j$ {
 "documentId":"D3","orders":[
 {"orderId":"O301","customerId":"C301",
  "lines":[],"totalAmount":0},
 {"orderId":"O302","customerId":"C302","lines":[
   {"lineNo":1,"sku":"I","qty":2,"unitPrice":30000},
   {"lineNo":1,"sku":"J","qty":1,"unitPrice":40000}],
  "totalAmount":100000}
 ]}$j$),

('D4',2,$j$ {
 "documentId":"D4","orders":[
 {"orderId":"O401","customerId":"C401","lines":[
   {"lineNo":1,"sku":"K","qty":1,"unitPrice":50000}],
  "totalAmount":50000},
 {"orderId":"O402","lines":[
   {"lineNo":1,"sku":"L","qty":1,"unitPrice":80000}],
  "totalAmount":80000}
 ]}$j$),

('D5',2,$j$ {
 "documentId":"D5",
 "orders":{"orderId":"O501","customerId":"C501"}
}$j$),

('D6',1,$j$ {
 "documentId":"D6",
 "orders":[{"orderId":"O601","customerId":"C601"}
$j$);
~~~

D5 JSON hợp lệ nhưng orders là object. D6 thiếu ngoặc đóng array/root. Một hệ production cần thêm **payload hash, source/tenant, schema version, offsets, received_at, parser error class** để audit.

### 10.1. Parse từng raw mà không làm hỏng cả batch

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.hier_try_jsonb(
  p_raw TEXT
) RETURNS JSONB LANGUAGE plpgsql AS $fn$
BEGIN
  RETURN p_raw::jsonb;
EXCEPTION WHEN invalid_text_representation THEN
  RETURN NULL;
END
$fn$;

CREATE TEMP VIEW dq_hier_documents AS
SELECT raw_id,source_system,tenant_id,expected_orders,
       pg_temp.hier_try_jsonb(raw_json) AS doc
FROM dq_hier_raw;

SELECT COUNT(*) AS raw_docs,
       COUNT(doc) AS parsed_docs,
       COUNT(*) FILTER (
         WHERE jsonb_typeof(doc->'orders')='array'
       ) AS navigable_docs,
       SUM(expected_orders) AS expected_orders
FROM dq_hier_documents;
~~~

Kết quả: **6 raw, 5 parsed, 4 navigable, 12 expected orders**. Hàm demo chỉ bắt JSON syntax SQLSTATE 22P02, không thay cho giới hạn numeric/depth/bytes. JSON literal null **parse thành công** nhưng không đạt root-object gate.


## 11. PostgreSQL: trích xuất orders và lines an toàn

Chỉ gọi jsonb_array_elements trên array thật. **WITH ORDINALITY** trả số thứ tự 1-based; trừ 1 để ghi path JSON mảng theo 0-based.

~~~sql
CREATE TEMP VIEW dq_hier_orders AS
SELECT
  d.raw_id,d.source_system,d.tenant_id,
  o.ordinality::INTEGER-1 AS order_index,
  o.order_node
FROM dq_hier_documents d
CROSS JOIN LATERAL jsonb_array_elements(
  CASE
    WHEN jsonb_typeof(d.doc->'orders')='array'
      THEN d.doc->'orders'
    ELSE '[]'::jsonb
  END
) WITH ORDINALITY AS o(order_node,ordinality);

CREATE TEMP VIEW dq_hier_lines AS
SELECT
  o.raw_id,o.order_index,
  l.ordinality::INTEGER-1 AS line_index,
  l.line_node
FROM dq_hier_orders o
CROSS JOIN LATERAL jsonb_array_elements(
  CASE
    WHEN jsonb_typeof(o.order_node->'lines')='array'
      THEN o.order_node->'lines'
    ELSE '[]'::jsonb
  END
) WITH ORDINALITY AS l(line_node,ordinality);

SELECT
  (SELECT COUNT(*) FROM dq_hier_orders) AS observed_orders,
  (SELECT COUNT(*) FROM dq_hier_lines) AS observed_lines;
~~~

Kết quả là **9 orders, 12 lines**. Không dùng line view để đếm order: O301 tồn tại trong order view nhưng không tạo line vì mảng rỗng.

### 11.1. Phân biệt observed count NULL và zero

~~~sql
WITH order_counts AS (
  SELECT raw_id,COUNT(*) AS observed_orders
  FROM dq_hier_orders GROUP BY raw_id
)
SELECT
  d.raw_id,d.expected_orders,
  CASE
    WHEN d.doc IS NULL THEN 'JSON_SYNTAX'
    WHEN jsonb_typeof(d.doc)<>'object'
      THEN 'ROOT_NOT_OBJECT'
    WHEN jsonb_typeof(d.doc->'orders')<>'array'
      THEN 'ORDERS_NOT_ARRAY'
    ELSE 'NAVIGABLE'
  END AS extraction_status,
  CASE
    WHEN jsonb_typeof(d.doc->'orders')='array'
      THEN COALESCE(c.observed_orders,0)
    ELSE NULL
  END AS observed_orders
FROM dq_hier_documents d
LEFT JOIN order_counts c ON c.raw_id=d.raw_id
ORDER BY d.raw_id;
~~~

D5/D6 có **observed_orders=NULL**, không phải số 0 đã xác nhận. Trong phép đo **scope extraction yield**, tổng phần tử quan sát ở các parent hợp lệ vẫn là **9/12 expected**. Hai cách biểu diễn có mục đích khác nhau.

## 12. PostgreSQL: check từng line bằng NUMERIC

JSON number 2 là kiểu số; chuỗi JSON "2" hoặc null không tự chuyển thành 2. Helper dùng NUMERIC để tránh lỗi floating-point khi tính tiền VND.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.hier_pos_int(v JSONB)
RETURNS BOOLEAN LANGUAGE SQL IMMUTABLE AS $fn$
  SELECT CASE
    WHEN jsonb_typeof(v)='number' THEN
      (v::text)::numeric>0
      AND (v::text)::numeric=trunc((v::text)::numeric)
    ELSE FALSE
  END;
$fn$;

CREATE OR REPLACE FUNCTION pg_temp.hier_nonneg_int(v JSONB)
RETURNS BOOLEAN LANGUAGE SQL IMMUTABLE AS $fn$
  SELECT CASE
    WHEN jsonb_typeof(v)='number' THEN
      (v::text)::numeric>=0
      AND (v::text)::numeric=trunc((v::text)::numeric)
    ELSE FALSE
  END;
$fn$;
~~~

### 12.1. View line evaluation

~~~sql
CREATE TEMP VIEW dq_hier_line_results AS
SELECT
  l.raw_id,l.order_index,l.line_index,l.line_node,
  COALESCE(
    jsonb_typeof(l.line_node)='object'
    AND pg_temp.hier_pos_int(l.line_node->'lineNo')
    AND jsonb_typeof(l.line_node->'sku')='string'
    AND btrim(l.line_node->>'sku')<>''
    AND pg_temp.hier_pos_int(l.line_node->'qty')
    AND pg_temp.hier_nonneg_int(l.line_node->'unitPrice'),
    FALSE
  ) AS line_valid,
  CASE
    WHEN pg_temp.hier_pos_int(l.line_node->'qty')
     AND pg_temp.hier_nonneg_int(l.line_node->'unitPrice')
    THEN
      (l.line_node->>'qty')::numeric
      * (l.line_node->>'unitPrice')::numeric
    ELSE NULL
  END AS line_amount_vnd
FROM dq_hier_lines l;
~~~

Kết quả **12 line elements, 11 line_valid=TRUE**, line lỗi nằm ở **D2 / order_index=1 / line_index=0** (O202, qty JSON null). Phép nhân trong CASE chỉ chạy khi trường đủ tiền đề; không CAST bừa chuỗi, object hoặc null.

~~~sql
SELECT raw_id,order_index,line_index,line_valid,
       line_amount_vnd
FROM dq_hier_line_results
ORDER BY raw_id,order_index,line_index;
~~~

**Line validity là kiểm type/domain của một phần tử**, chưa bao gồm uniqueness giữa các lines. Do đó cả hai dòng của O302 vẫn line_valid=TRUE, mặc dù đơn hàng sẽ FAIL_DUPLICATE_LINE_NO ở cấp order.

### 12.2. Đếm line và số line đạt theo từng order

~~~sql
CREATE TEMP VIEW dq_hier_line_stats AS
SELECT
  raw_id,order_index,
  COUNT(*) AS observed_lines,
  COUNT(*) FILTER (WHERE line_valid) AS valid_lines,
  COALESCE(SUM(line_amount_vnd),0) AS sum_line_amount
FROM dq_hier_line_results
GROUP BY raw_id,order_index;
~~~

Order O301 không có nhóm trong view này. Khi LEFT JOIN trở lại order view, có thể dùng COALESCE(count,0) **chỉ khi đã xác nhận lines là array**. Không biến lines sai type thành một mảng rỗng hợp lệ.

### 12.3. Phát hiện duplicate lineNo trong phạm vi một order

~~~sql
CREATE TEMP VIEW dq_hier_line_dups AS
WITH valid_keys AS (
  SELECT raw_id,order_index,
         (line_node->>'lineNo')::numeric AS line_no
  FROM dq_hier_lines
  WHERE pg_temp.hier_pos_int(line_node->'lineNo')
),
duplicate_groups AS (
  SELECT raw_id,order_index,line_no,COUNT(*) AS n
  FROM valid_keys
  GROUP BY raw_id,order_index,line_no
  HAVING COUNT(*)>1
)
SELECT raw_id,order_index,
       COUNT(*) AS duplicate_line_no_groups
FROM duplicate_groups
GROUP BY raw_id,order_index;
~~~

D3/O302 có **1 duplicate group** (lineNo=1, xuất hiện hai lần). Một line trong raw có thể sai lineNo type: khi đó rule unique lineNo có thể được ghi **NOT_EVALUATED cho phần tử ấy**, và lỗi type được giữ riêng; không ép null thành một khóa trùng giả.

## 13. PostgreSQL: chấm order sau khi có đủ các thống kê con

Tạo một view ở đúng grain **(raw_id,order_index)**, trả **một status/đơn**. Thứ tự các điều kiện dưới đây ưu tiên lỗi dễ xác định trước để có một **primary_reason**; production nên lưu **toàn bộ independent findings** và xem primary_reason như một cách tóm tắt, không phải thay thế audit.

~~~sql
CREATE TEMP VIEW dq_hier_order_results AS
SELECT
  o.raw_id,o.order_index,
  o.order_node->>'orderId' AS order_id,
  COALESCE(s.observed_lines,0) AS observed_lines,
  COALESCE(s.valid_lines,0) AS valid_lines,
  COALESCE(d.duplicate_line_no_groups,0)
    AS duplicate_line_no_groups,
  CASE
    WHEN jsonb_typeof(o.order_node->'lines')='array'
     AND COALESCE(s.observed_lines,0)>0
     AND COALESCE(s.observed_lines,0)=COALESCE(s.valid_lines,0)
     AND pg_temp.hier_nonneg_int(
       o.order_node->'totalAmount'
     )
    THEN TRUE
    ELSE FALSE
  END AS total_rule_evaluable,
  CASE
    WHEN jsonb_typeof(o.order_node)<>'object'
      THEN 'ORDER_NOT_OBJECT'
    WHEN NOT COALESCE(
       jsonb_typeof(o.order_node->'orderId')='string'
       AND btrim(o.order_node->>'orderId')<>'',
       FALSE
    ) THEN 'ORDER_ID_INVALID'
    WHEN NOT COALESCE(
       jsonb_typeof(o.order_node->'customerId')='string'
       AND btrim(o.order_node->>'customerId')<>'',
       FALSE
    ) THEN 'CUSTOMER_ID_INVALID'
    WHEN jsonb_typeof(o.order_node->'lines') IS DISTINCT FROM 'array'
      THEN 'LINES_NOT_ARRAY'
    WHEN COALESCE(s.observed_lines,0)=0
      THEN 'LINES_EMPTY'
    WHEN COALESCE(s.valid_lines,0)<>COALESCE(s.observed_lines,0)
      THEN 'LINE_INVALID'
    WHEN COALESCE(d.duplicate_line_no_groups,0)>0
      THEN 'DUPLICATE_LINE_NO'
    WHEN NOT pg_temp.hier_nonneg_int(
       o.order_node->'totalAmount'
    ) THEN 'TOTAL_AMOUNT_INVALID'
    WHEN s.sum_line_amount <>
       (o.order_node->>'totalAmount')::numeric
      THEN 'TOTAL_MISMATCH'
    ELSE 'PASS'
  END AS primary_outcome
FROM dq_hier_orders o
LEFT JOIN dq_hier_line_stats s
  ON s.raw_id=o.raw_id AND s.order_index=o.order_index
LEFT JOIN dq_hier_line_dups d
  ON d.raw_id=o.raw_id AND d.order_index=o.order_index;
~~~

**Tại sao phép CAST tổng không làm SQL lỗi ở O202?** CASE chỉ đi tới nhánh tổng sau khi đã qua điều kiện line validity; với O202, nhánh LINE_INVALID được chọn. Trong production, nên tiếp tục tách phần **type validation** khỏi **numeric calculation** và không dựa vào ép kiểu implicit.

### 13.1. Kết quả từng đơn

~~~sql
SELECT raw_id,order_id,
       observed_lines,valid_lines,
       duplicate_line_no_groups,
       total_rule_evaluable,primary_outcome
FROM dq_hier_order_results
ORDER BY raw_id,order_index;
~~~

| Order | Total evaluable? | Primary outcome |
|---|---|---|
| O101 | TRUE | PASS |
| O102 | TRUE | PASS |
| O201 | TRUE | PASS |
| O202 | **FALSE** | **LINE_INVALID** |
| O203 | TRUE | **TOTAL_MISMATCH** |
| O301 | **FALSE** | **LINES_EMPTY** |
| O302 | TRUE | **DUPLICATE_LINE_NO** |
| O401 | TRUE | PASS |
| O402 | TRUE | **CUSTOMER_ID_INVALID** |

Có **4 PASS, 5 FAIL**, **7/9 tổng tiền evaluable**, **12 lines và 11 valid lines**.

**Cụ thể:** total rule evaluable ở O302 vẫn TRUE vì có thể tính số học, mặc dù lineNo trùng khiến order FAIL ở một rule khác. Nếu nghiệp vụ quy định trùng lineNo làm **mọi phép tổng vô nghĩa**, hãy thêm uniqueness vào tiền đề total; cần ghi policy version và tính lại coverage, không thay định nghĩa lén lút.


## 14. PostgreSQL: tổng hợp lại cấp tài liệu mà không mất parent

Một tài liệu PASS khi **parse thành công, root/object hợp lệ, orders là mảng không rỗng, đủ số order theo manifest và tất cả observed orders PASS**. Đó là một chính sách **hard gate**, không phải trung bình số học của các order scores.

~~~sql
CREATE TEMP VIEW dq_hier_document_results AS
WITH order_stats AS (
  SELECT
    raw_id,
    COUNT(*) AS observed_orders,
    COUNT(*) FILTER (
      WHERE primary_outcome='PASS'
    ) AS passed_orders
  FROM dq_hier_order_results
  GROUP BY raw_id
)
SELECT
  d.raw_id,d.expected_orders,
  d.doc IS NOT NULL AS parsed,
  (jsonb_typeof(d.doc->'orders')='array')
    AS navigable,
  CASE
    WHEN jsonb_typeof(d.doc->'orders')='array'
      THEN COALESCE(s.observed_orders,0)
    ELSE NULL
  END AS observed_orders,
  COALESCE(s.passed_orders,0) AS passed_orders,
  CASE
    WHEN d.doc IS NULL THEN 'JSON_SYNTAX'
    WHEN jsonb_typeof(d.doc) IS DISTINCT FROM 'object'
      THEN 'ROOT_NOT_OBJECT'
    WHEN jsonb_typeof(d.doc->'orders') IS DISTINCT FROM 'array'
      THEN 'ORDERS_NOT_ARRAY'
    WHEN COALESCE(s.observed_orders,0)=0
      THEN 'ORDERS_EMPTY'
    WHEN COALESCE(s.observed_orders,0)<>d.expected_orders
      THEN 'ORDER_COUNT_MISMATCH'
    WHEN s.passed_orders<>s.observed_orders
      THEN 'FAIL_CHILD_ORDER'
    ELSE 'PASS'
  END AS document_outcome
FROM dq_hier_documents d
LEFT JOIN order_stats s
  ON s.raw_id=d.raw_id;
~~~

~~~sql
SELECT raw_id,parsed,navigable,
       expected_orders,observed_orders,
       passed_orders,document_outcome
FROM dq_hier_document_results
ORDER BY raw_id;
~~~

| Doc | Parsed | Navigable | Observed / expected | Passed orders | Document |
|---|---|---|---|---:|---|
| D1 | TRUE | TRUE | 2/2 | 2 | **PASS** |
| D2 | TRUE | TRUE | 3/3 | 1 | **FAIL_CHILD_ORDER** |
| D3 | TRUE | TRUE | 2/2 | 0 | **FAIL_CHILD_ORDER** |
| D4 | TRUE | TRUE | 2/2 | 1 | **FAIL_CHILD_ORDER** |
| D5 | TRUE | FALSE | N/A / 2 | 0 | **ORDERS_NOT_ARRAY** |
| D6 | FALSE | không xác định | N/A / 1 | 0 | **JSON_SYNTAX** |

**Một chi tiết cần đọc đúng:** cột passed_orders=0 của D5/D6 chỉ nghĩa **chưa quan sát được order PASS**; nó không có nghĩa **hai/ một order kỳ vọng đã được chấm FAIL**. Không bao giờ dùng passed_orders một mình thay cho coverage.

### 14.1. Nếu tài liệu có array rỗng hoặc thiếu orders

Hàm tổng hợp trên luôn kiểm **parent shape** trước. Một tài liệu với orders rỗng sẽ trả ORDERS_EMPTY, không tự PASS vì không có order FAIL. Một tài liệu thiếu property orders sẽ trả ORDERS_NOT_ARRAY trong phiên bản rule tổng hợp này; nếu taxonomy cần phân biệt **MISSING_ORDERS** và **JSON_NULL_ORDERS**, nên thêm kiểm tồn tại key và jsonb_typeof trước khi kiểm array. **Không giả định missing, JSON null và array rỗng tương đương**.

## 15. PostgreSQL: các chỉ số từ một bộ đếm có grain rõ ràng

Thay vì một SELECT join cả ba cấp rồi đếm, các phép truy vấn sau mỗi truy vấn chỉ chọn grain cần thiết.

### 15.1. Document status và expected observation coverage

~~~sql
SELECT
  COUNT(*) AS raw_docs,
  COUNT(*) FILTER (WHERE parsed) AS parsed_docs,
  COUNT(*) FILTER (
    WHERE navigable IS TRUE
  ) AS navigable_docs,
  COUNT(*) FILTER (
    WHERE document_outcome='PASS'
  ) AS passed_docs,
  SUM(expected_orders) AS expected_orders,
  SUM(observed_orders) AS observed_orders,
  SUM(passed_orders) AS passed_orders
FROM dq_hier_document_results;
~~~

Kết quả: **6, 5, 4, 1, 12, 9, 4** theo thứ tự các cột.

Trong PostgreSQL, SUM bỏ qua các giá trị NULL. Đó là hành vi hữu ích cho **observed yield**, nhưng cần giữ bảng D5/D6 riêng cho phần không thể đánh giá: không được ngộ nhận các document đó có mảng rỗng.

### 15.2. Order metrics

~~~sql
SELECT
  COUNT(*) AS observed_orders,
  COUNT(*) FILTER (
    WHERE primary_outcome='PASS'
  ) AS passed_orders,
  COUNT(*) FILTER (
    WHERE primary_outcome<>'PASS'
  ) AS failed_orders,
  COUNT(*) FILTER (
    WHERE total_rule_evaluable
  ) AS total_evaluable,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE primary_outcome='PASS'
    ) / NULLIF(COUNT(*),0),2
  ) AS observed_order_pass_pct
FROM dq_hier_order_results;
~~~

Kết quả **9 observed, 4 PASS, 5 FAIL, 7 total evaluable, 44,44% observed order PASS**.

### 15.3. Rule tổng tiền riêng, không suy từ order PASS

~~~sql
CREATE TEMP VIEW dq_hier_total_rule_results AS
SELECT
  o.raw_id,o.order_index,
  o.total_rule_evaluable,
  CASE
    WHEN NOT o.total_rule_evaluable THEN 'NOT_EVALUATED'
    WHEN s.sum_line_amount =
       (q.order_node->>'totalAmount')::numeric
      THEN 'PASS'
    ELSE 'FAIL'
  END AS total_rule_outcome
FROM dq_hier_order_results o
JOIN dq_hier_orders q
  ON q.raw_id=o.raw_id AND q.order_index=o.order_index
LEFT JOIN dq_hier_line_stats s
  ON s.raw_id=o.raw_id AND s.order_index=o.order_index;
~~~

~~~sql
SELECT
  COUNT(*) AS orders,
  COUNT(*) FILTER (
    WHERE total_rule_evaluable
  ) AS evaluated,
  COUNT(*) FILTER (
    WHERE total_rule_outcome='PASS'
  ) AS passed,
  COUNT(*) FILTER (
    WHERE total_rule_outcome='FAIL'
  ) AS failed,
  COUNT(*) FILTER (
    WHERE total_rule_outcome='NOT_EVALUATED'
  ) AS skipped
FROM dq_hier_total_rule_results;
~~~

Kết quả **9 orders, 7 evaluated, 6 PASS, 1 FAIL, 2 NOT_EVALUATED**. O302 **total PASS** về toán học dù order FAIL vì duplicate lineNo; O402 **total PASS** dù order FAIL vì thiếu customer ID.

### 15.4. Line-level micro và order-level macro

~~~sql
SELECT
  COUNT(*) AS observed_lines,
  COUNT(*) FILTER (
    WHERE line_valid
  ) AS valid_lines,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE line_valid
    ) / NULLIF(COUNT(*),0),2
  ) AS line_micro_pct
FROM dq_hier_line_results;

SELECT ROUND(
  100.0 * AVG(
    valid_lines::numeric / NULLIF(observed_lines,0)
  ),2
) AS line_macro_by_order_pct
FROM dq_hier_order_results
WHERE observed_lines>0;
~~~

Kết quả **12 lines, 11 valid, micro=91,67%, macro=93,75%**. O301 không có mẫu số line, nên được loại khỏi phép tính macro nhưng vẫn **FAIL_LINES_EMPTY** và được tính trong order-level outcomes.

### 15.5. Macro tỷ lệ order PASS theo document

~~~sql
SELECT ROUND(
  100.0 * AVG(
    passed_orders::numeric / NULLIF(observed_orders,0)
  ),2
) AS order_pass_macro_by_document_pct
FROM dq_hier_document_results
WHERE navigable IS TRUE AND observed_orders>0;
~~~

Kết quả **45,83%** so với micro order PASS **44,44%**. Không áp giá trị 0/0 cho D5/D6 rồi gộp vào macro: chúng phải xuất hiện trong **document parse/shape coverage**.

### 15.6. Tổng hợp tỷ lệ end-to-end trong một bảng diễn giải

| Metric ID | Tử số | Mẫu số | Kết quả |
|---|---:|---:|---:|
| raw_parse_success | 5 | 6 | **83,33%** |
| raw_orders_navigable | 4 | 6 | **66,67%** |
| order_observation_coverage | 9 | 12 | **75,00%** |
| observed_order_pass | 4 | 9 | **44,44%** |
| expected_order_pass_coverage | 4 | 12 | **33,33%** |
| line_type_valid_micro | 11 | 12 | **91,67%** |
| line_type_valid_macro_by_order | Trung bình 8 tỷ lệ | 8 orders có lines | **93,75%** |
| total_rule_coverage | 7 | 9 | **77,78%** |
| total_pass_given_evaluable | 6 | 7 | **85,71%** |
| document_all_pass | 1 | 6 | **16,67%** |

**Đừng đặt tất cả các tỷ lệ này dưới một nhãn chung “Quality Score”**. Chúng là những đại lượng khác nhau, có mẫu số và mục đích khác nhau.

## 16. Finding ở đúng path, status dẫn xuất ở tầng cha

Ví dụ những root-cause findings chính:

| Raw | JSON path | Rule | Grain |
|---|---|---|---|
| D2 | `$.orders[1].lines[0].qty` | LINE_QTY_INVALID | LINE |
| D2 | `$.orders[2].totalAmount` | TOTAL_MISMATCH | ORDER |
| D3 | `$.orders[0].lines` | LINES_EMPTY | ORDER |
| D3 | `$.orders[1].lines` | DUPLICATE_LINE_NO | ORDER |
| D4 | `$.orders[1].customerId` | CUSTOMER_ID_INVALID | ORDER |
| D5 | `$.orders` | ORDERS_NOT_ARRAY | DOCUMENT |
| D6 | `$` | JSON_SYNTAX | DOCUMENT |

Có **7 findings gốc minh họa trên 5 tài liệu bị ảnh hưởng**, trong khi có **5 observed orders FAIL** và **5 documents FAIL**. Một tài liệu có thể có nhiều findings, nhưng vẫn chỉ là **một document affected**; một lỗi cấp document có thể chặn khả năng quan sát nhiều orders mà **không tạo order-level findings giả**.

Đây là **taxonomy minh họa**; trong production có thể có nhiều findings độc lập trên cùng đối tượng, cần nguyên tắc severity/dedup và không xóa findings để ép số về một record.

### 16.1. Audit record gợi ý

~~~text
validation_run_id = dq-20261210-001
raw_id = D2
entity_grain = LINE
entity_path = $.orders[1].lines[0]
rule_id = LINE_QTY_POSITIVE_INTEGER
outcome = FAIL
reason_code = JSON_NULL_NOT_ALLOWED
source_manifest_version = manifest-v1
schema_version = order-nested-v1
policy_version = DQ-HIER-V1
reference_snapshot_id = none
evaluated_at = 2026-12-10T10:00:00+07:00
parent_order_key = (D2,1)
parent_order_outcome = FAIL_LINE_INVALID
~~~

Không lưu tên người dùng, raw PII hoặc toàn bộ payload lỗi trong log phân tích nếu không cần thiết. Dùng **path, mã lỗi, raw hash và reference có kiểm soát** để truy vết và bảo vệ thông tin.


## 17. Java 17: đo chỉ số nhiều cấp trên JSON tree

**Java 17 không có JSON tree parser tiêu chuẩn trong JDK cơ bản.** Ví dụ dùng **Jackson 2.x** để giữ đúng kiểu JSON và chủ động phát hiện duplicate object keys trước khi dựng cây. Dependency Maven dưới đây chỉ minh họa; production nên chọn phiên bản đã được tổ chức phê duyệt, quản lý qua BOM/dependency lock và cập nhật theo quy trình kiểm tra bảo mật.

~~~xml
<dependency>
  <groupId>com.fasterxml.jackson.core</groupId>
  <artifactId>jackson-databind</artifactId>
  <version>2.17.3</version>
</dependency>
~~~

Chương trình dưới đây là một lớp Java tự chứa về logic, cần thư viện Jackson trên classpath. Nó tái tạo đúng 6 raw documents bằng **fixture strings** và giữ riêng các đối tượng **Raw, DocumentResult, OrderResult**. Dữ liệu nguồn thật phải được tạo bằng serializer/đọc raw bytes, **không nối JSON từ chuỗi không tin cậy** như helper cố định trong demo.

### 17.1. Chương trình HierarchicalQualityMetricsDemo.java

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class HierarchicalQualityMetricsDemo {
    static final ObjectMapper MAPPER = new ObjectMapper(
        JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build()
    );

    static {
        MAPPER.enable(
            DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
    }

    record Raw(
        String rawId, int expectedOrders, String json
    ) {}

    record OrderResult(
        String orderId,
        int observedLines,
        int validLines,
        boolean totalEvaluable,
        boolean totalMatched,
        String outcome
    ) {}

    record DocumentResult(
        String rawId,
        int expectedOrders,
        boolean parsed,
        boolean navigable,
        List<OrderResult> orders,
        String outcome
    ) {
        DocumentResult {
            orders = List.copyOf(orders);
        }
    }

    static BigInteger integerOrNull(JsonNode n) {
        if (n == null || !n.isNumber()) {
            return null;
        }

        try {
            return n.decimalValue().toBigIntegerExact();
        } catch (ArithmeticException ex) {
            return null;
        }
    }

    static boolean positive(JsonNode n) {
        BigInteger x = integerOrNull(n);
        return x != null && x.signum() > 0;
    }

    static boolean nonnegative(JsonNode n) {
        BigInteger x = integerOrNull(n);
        return x != null && x.signum() >= 0;
    }

    static boolean requiredString(JsonNode n) {
        return n != null && n.isTextual()
            && !n.asText().isBlank();
    }

    static OrderResult evaluateOrder(JsonNode order) {
        if (order == null || !order.isObject()) {
            return new OrderResult(
                "[invalid]",0,0,false,false,
                "ORDER_NOT_OBJECT");
        }

        JsonNode lines = order.get("lines");
        boolean linesArray = lines != null && lines.isArray();
        int count = 0;
        int validCount = 0;
        BigInteger computed = BigInteger.ZERO;
        Set<BigInteger> seenLineNos = new HashSet<>();
        boolean duplicateLineNo = false;

        if (linesArray) {
            for (JsonNode line : lines) {
                count++;

                if (line == null || !line.isObject()) {
                    continue;
                }

                JsonNode lineNo = line.get("lineNo");
                JsonNode sku = line.get("sku");
                JsonNode qty = line.get("qty");
                JsonNode unitPrice = line.get("unitPrice");

                boolean lineNoOK = positive(lineNo);
                boolean qtyOK = positive(qty);
                boolean priceOK = nonnegative(unitPrice);

                if (lineNoOK && !seenLineNos.add(
                        integerOrNull(lineNo))) {
                    duplicateLineNo = true;
                }

                boolean lineValid = lineNoOK
                    && requiredString(sku)
                    && qtyOK && priceOK;

                if (lineValid) {
                    validCount++;
                }

                // Tổng có thể tính ở những line đủ kiểu,
                // nhưng không chấm tổng cả order nếu
                // bất kỳ line bắt buộc nào invalid.
                if (qtyOK && priceOK) {
                    computed = computed.add(
                        integerOrNull(qty).multiply(
                            integerOrNull(unitPrice)));
                }
            }
        }

        JsonNode declaredNode = order.get("totalAmount");
        boolean totalEvaluable = linesArray
            && count > 0
            && validCount == count
            && nonnegative(declaredNode);

        boolean totalMatched = totalEvaluable
            && computed.equals(integerOrNull(declaredNode));

        String result;

        if (!requiredString(order.get("orderId"))) {
            result = "ORDER_ID_INVALID";
        } else if (!requiredString(order.get("customerId"))) {
            result = "CUSTOMER_ID_INVALID";
        } else if (!linesArray) {
            result = "LINES_NOT_ARRAY";
        } else if (count == 0) {
            result = "LINES_EMPTY";
        } else if (validCount != count) {
            result = "LINE_INVALID";
        } else if (duplicateLineNo) {
            result = "DUPLICATE_LINE_NO";
        } else if (!nonnegative(declaredNode)) {
            result = "TOTAL_AMOUNT_INVALID";
        } else if (!totalMatched) {
            result = "TOTAL_MISMATCH";
        } else {
            result = "PASS";
        }

        return new OrderResult(
            order.path("orderId").asText("[invalid]"),
            count,validCount,
            totalEvaluable,totalMatched,result);
    }

    static DocumentResult evaluateDocument(Raw raw) {
        JsonNode root;

        try {
            root = MAPPER.readTree(raw.json());
        } catch (JsonProcessingException ex) {
            return new DocumentResult(
                raw.rawId(),raw.expectedOrders(),
                false,false,List.of(),"JSON_SYNTAX");
        }

        if (root == null || !root.isObject()) {
            return new DocumentResult(
                raw.rawId(),raw.expectedOrders(),
                root != null,false,List.of(),
                "ROOT_NOT_OBJECT");
        }

        JsonNode ordersNode = root.get("orders");

        if (ordersNode == null || !ordersNode.isArray()) {
            return new DocumentResult(
                raw.rawId(),raw.expectedOrders(),
                true,false,List.of(),"ORDERS_NOT_ARRAY");
        }

        List<OrderResult> orders = new ArrayList<>();

        for (JsonNode node : ordersNode) {
            orders.add(evaluateOrder(node));
        }

        String outcome;

        if (orders.isEmpty()) {
            outcome = "ORDERS_EMPTY";
        } else if (orders.size() != raw.expectedOrders()) {
            outcome = "ORDER_COUNT_MISMATCH";
        } else if (orders.stream().anyMatch(
                o -> !"PASS".equals(o.outcome()))) {
            outcome = "FAIL_CHILD_ORDER";
        } else {
            outcome = "PASS";
        }

        return new DocumentResult(
            raw.rawId(),raw.expectedOrders(),
            true,true,orders,outcome);
    }

    // Fixture helpers: chỉ ghép dữ liệu hằng đã biết.
    static String line(
        int lineNo,String sku,String qtyJson,long price
    ) {
        return "{\"lineNo\":" + lineNo
            + ",\"sku\":\"" + sku
            + "\",\"qty\":" + qtyJson
            + ",\"unitPrice\":" + price + "}";
    }

    static String array(String... nodes) {
        return "[" + String.join(",",nodes) + "]";
    }

    static String order(
        String id,String customerId,
        String linesJson,long total
    ) {
        String customer = customerId == null ? ""
            : ",\"customerId\":\"" + customerId + "\"";

        return "{\"orderId\":\"" + id + "\""
            + customer + ",\"lines\":" + linesJson
            + ",\"totalAmount\":" + total + "}";
    }

    static String document(
        String id,String ordersJson
    ) {
        return "{\"documentId\":\"" + id
            + "\",\"orders\":" + ordersJson + "}";
    }

    static List<Raw> fixtures() {
        return List.of(
            new Raw("D1",2,document("D1",array(
                order("O101","C101",array(
                    line(1,"A","2",100000),
                    line(2,"B","1",50000)
                ),250000),
                order("O102","C102",array(
                    line(1,"C","1",200000)
                ),200000)
            ))),

            new Raw("D2",3,document("D2",array(
                order("O201","C201",array(
                    line(1,"D","1",100000),
                    line(2,"E","2",40000)
                ),180000),
                order("O202","C202",array(
                    line(1,"F","null",75000),
                    line(2,"G","1",125000)
                ),125000),
                order("O203","C203",array(
                    line(1,"H","1",100000)
                ),110000)
            ))),

            new Raw("D3",2,document("D3",array(
                order("O301","C301",array(),0),
                order("O302","C302",array(
                    line(1,"I","2",30000),
                    line(1,"J","1",40000)
                ),100000)
            ))),

            new Raw("D4",2,document("D4",array(
                order("O401","C401",array(
                    line(1,"K","1",50000)
                ),50000),
                order("O402",null,array(
                    line(1,"L","1",80000)
                ),80000)
            ))),

            new Raw("D5",2,document("D5",
                "{\"orderId\":\"O501\"," +
                "\"customerId\":\"C501\"}")),

            // Raw JSON cố ý thiếu ] và } cho root.
            new Raw("D6",1,
                "{\"documentId\":\"D6\"," +
                "\"orders\":[{\"orderId\":\"O601\"," +
                "\"customerId\":\"C601\"}")
        );
    }

    public static void main(String[] args) {
        List<DocumentResult> results = fixtures().stream()
            .map(HierarchicalQualityMetricsDemo::evaluateDocument)
            .toList();

        int rawCount = results.size();
        int parsed = 0,navigable = 0,docPass = 0;
        int expectedOrders = 0,observedOrders = 0;
        int passedOrders = 0,observedLines = 0,validLines = 0;
        int totalEvaluable = 0,totalMatched = 0;
        int macroLineN = 0,macroOrderN = 0;
        double macroLineSum = 0,macroOrderSum = 0;

        for (DocumentResult d : results) {
            expectedOrders += d.expectedOrders();
            if (d.parsed()) parsed++;
            if (d.navigable()) navigable++;
            if ("PASS".equals(d.outcome())) docPass++;

            int localPass = 0;

            System.out.println(
                d.rawId() + " document=" + d.outcome());

            for (OrderResult o : d.orders()) {
                observedOrders++;
                observedLines += o.observedLines();
                validLines += o.validLines();

                if ("PASS".equals(o.outcome())) {
                    passedOrders++;
                    localPass++;
                }
                if (o.totalEvaluable()) totalEvaluable++;
                if (o.totalMatched()) totalMatched++;

                if (o.observedLines() > 0) {
                    macroLineN++;
                    macroLineSum += (double) o.validLines()
                        / o.observedLines();
                }

                System.out.println(
                    "  " + o.orderId()
                    + " lines=" + o.validLines()
                    + "/" + o.observedLines()
                    + " total_evaluable=" + o.totalEvaluable()
                    + " outcome=" + o.outcome());
            }

            if (d.navigable() && !d.orders().isEmpty()) {
                macroOrderN++;
                macroOrderSum += (double) localPass
                    / d.orders().size();
            }
        }

        System.out.printf(Locale.ROOT,
            "raw=%d parsed=%d navigable=%d " +
            "expected_orders=%d observed_orders=%d " +
            "passed_orders=%d observed_lines=%d " +
            "valid_lines=%d total_evaluable=%d " +
            "total_matched=%d document_pass=%d%n",
            rawCount,parsed,navigable,
            expectedOrders,observedOrders,passedOrders,
            observedLines,validLines,totalEvaluable,
            totalMatched,docPass);

        System.out.printf(Locale.ROOT,
            "order_micro=%.2f%% line_micro=%.2f%% " +
            "line_macro=%.2f%% order_macro=%.2f%% " +
            "document_pass=%.2f%%%n",
            100.0 * passedOrders / observedOrders,
            100.0 * validLines / observedLines,
            100.0 * macroLineSum / macroLineN,
            100.0 * macroOrderSum / macroOrderN,
            100.0 * docPass / rawCount);
    }
}
~~~

### 17.2. Đầu ra kỳ vọng

~~~text
D1 document=PASS
  O101 lines=2/2 total_evaluable=true outcome=PASS
  O102 lines=1/1 total_evaluable=true outcome=PASS
D2 document=FAIL_CHILD_ORDER
  O201 lines=2/2 total_evaluable=true outcome=PASS
  O202 lines=1/2 total_evaluable=false outcome=LINE_INVALID
  O203 lines=1/1 total_evaluable=true outcome=TOTAL_MISMATCH
D3 document=FAIL_CHILD_ORDER
  O301 lines=0/0 total_evaluable=false outcome=LINES_EMPTY
  O302 lines=2/2 total_evaluable=true outcome=DUPLICATE_LINE_NO
D4 document=FAIL_CHILD_ORDER
  O401 lines=1/1 total_evaluable=true outcome=PASS
  O402 lines=1/1 total_evaluable=true outcome=CUSTOMER_ID_INVALID
D5 document=ORDERS_NOT_ARRAY
D6 document=JSON_SYNTAX
raw=6 parsed=5 navigable=4 expected_orders=12 observed_orders=9 passed_orders=4 observed_lines=12 valid_lines=11 total_evaluable=7 total_matched=6 document_pass=1
order_micro=44.44% line_micro=91.67% line_macro=93.75% order_macro=45.83% document_pass=16.67%
~~~

Khi báo kết quả, lưu ý **O301 lines=0/0** trong log là hai số đếm, không phải một phép chia tỷ lệ hợp lệ; mã Java chỉ cộng vào macro khi **observedLines>0**.

### 17.3. Giới hạn của ví dụ Java

- **Jackson là thư viện ngoài**; không tuyên bố ví dụ chạy chỉ bằng JDK không có dependency.
- Bộ code tạo JSON từ các literal cố định; với nguồn không tin cậy, **dùng serializer** thay vì ghép chuỗi.
- `Map/Set` local không bảo đảm duy nhất business order ID xuyên nhiều worker; cần namespace, idempotent sink và unique constraint theo grain.
- Parser strict có thể phát hiện duplicate object fields nhưng code demo gom lỗi parser vào JSON_SYNTAX; production cần phân biệt **DUPLICATE_JSON_KEY, SYNTAX, LIMIT_EXCEEDED**.
- Không mô phỏng reference/customer master, schema registry, window late arrivals hoặc retry/transaction; cần status **UNKNOWN** và versioning ngoài các rule đã chọn.
- **Số học dùng BigInteger**, không dùng double để tính tiền; các giá trị tỷ lệ phần trăm vẫn dùng double chỉ ở bước trình bày KPI, không dùng cho tiền.
- Dữ liệu của bài có mọi observed order là JSON object; nếu array chứa null/scalar, hàm trả ORDER_NOT_OBJECT nhưng vẫn bảo toàn một observed slot.
- Phải có **điều kiện max bytes/depth/elements/numeric digits** ở production để chống JSON gây tiêu tốn tài nguyên.

### 17.4. Cách kiểm thử logic Java với dữ liệu mở rộng

Sau khi mô phỏng đúng kết quả trên, thêm fixture một đơn có **lines=[]** và dùng `allMatch`: xác minh nó **không tự PASS**. Thêm một đơn có ba line nhưng phần tử thứ hai là JSON null: **observedLines=3, validLines=2**, không tự bỏ phần tử lỗi khỏi mẫu số. Đổi D5 thành orders array rỗng: document chuyển từ **ORDERS_NOT_ARRAY** sang **ORDERS_EMPTY**, hai trường hợp vẫn không được PASS.


## 18. Chọn mẫu số theo quyết định nghiệp vụ

Một yêu cầu “tỷ lệ đơn đạt chất lượng” có thể mang những nghĩa khác nhau:

- **Observed-order quality:** số đơn đã đọc được và PASS / số đơn đã đọc được, tương ứng 4/9.
- **Expected-order pass coverage:** số đơn đã quan sát và PASS / số đơn kỳ vọng theo manifest, tương ứng 4/12.
- **Document release readiness:** số tài liệu đủ mọi điều kiện / tổng raw documents, tương ứng 1/6.

Không có “tỷ lệ chuẩn duy nhất”. Chọn theo **câu hỏi nghiệp vụ** và luôn hiển thị các thành phần coverage/conditional-quality. Nếu expected count chưa có chứng cứ độc lập, chỉ số coverage theo expected phải là **UNKNOWN**, không được giả định expected=observed để tạo tỷ lệ 100%.

### 18.1. Khi denominator bằng 0

Nếu một order có **lines=[]**, line-level rate của order đó là **N/A**, không phải 100% hay 0% theo suy đoán. Đồng thời **LINES_EMPTY=FAIL** ở cấp order nếu contract yêu cầu ít nhất một dòng. Nếu parent không parse được, các child rules là **NOT_EVALUATED** chứ không phải một loạt FAIL giả. Nếu rule chưa chạy do timeout, **absence of findings không phải PASS**.

### 18.2. Về trọng số theo số tiền

Một lỗi tiền trên một đơn giá trị lớn có thể nghiêm trọng hơn hàng chục lỗi nhỏ. Có thể đo **failed_value_exposure/evaluable_value_exposure**, nhưng chỉ khi số tiền của đối tượng đủ tin cậy. O202 có qty null: không thể khẳng định exposure bằng cách cộng giá các dòng hợp lệ và bỏ qua dòng thiếu. Nếu chưa đủ dữ liệu, phải có **unknown exposure count/value** riêng.

## 19. Duy nhất ở nhiều phạm vi: không đếm nhầm

| Phạm vi | Ví dụ | Cách đo |
|---|---|---|
| Duplicate object key trong raw JSON | Hai property cùng tên qty | Parser strict trước JSONB |
| Duplicate lineNo trong cùng order | O302 có hai lineNo=1 | Group theo (order key, lineNo) |
| Duplicate logical order trong một document | Hai slots cùng orderId | Group theo order identity; vẫn giữ cả slots |
| Duplicate logical order giữa documents | Hai document cùng source/tenant chứa orderId giống nhau | Key namespace, version và source authority |
| Duplicate delivery | Broker gửi lại cùng message ID | Idempotency theo event/payload hash |

Nếu hai phần tử cùng orderId tồn tại, có thể có **2 observed slots**, **1 distinct ID**, **1 excess occurrence**, **2 records involved** và **1 duplicate group**. Cả năm số đo đều có ý nghĩa khác nhau. Không dùng DISTINCT để loại dữ liệu ngay trước khi profiling, vì có thể làm mất xung đột nguồn.

**Raw arrival** khác **logical document**: một retry cùng message ID không phải document nghiệp vụ mới; một correction có document ID cũ nhưng version hợp lệ không nhất thiết là duplicate sai. Cần source event ID, schema version, document version, payload hash và ordering contract.

## 20. Dữ liệu đến muộn, correction và phiên bản báo cáo

Giả sử D5/v1 có orders sai kiểu. Một bản đã được sửa **D5/v2** chứa hai orders hợp lệ và cả hai PASS. Nếu source manifest vẫn kỳ vọng 12 orders, ta có thể quan sát thêm hai orders và báo:

- **Current observation coverage:** từ 9/12 lên **11/12**.
- **Current observed-order PASS rate:** từ 4/9 lên **6/11**, nếu cả hai đơn mới đều PASS.
- **Historical as-of view:** vẫn giữ được D5/v1 và chỉ số cũ để tái lập báo cáo.

Đây chỉ là **kịch bản giả định về correction**, không phải kết quả của SQL đã viết. Nếu giữ cùng lúc D5/v1 và D5/v2 trong denominator current, tỷ lệ sẽ bị nhân đôi đối tượng.

### 20.1. Metadata cần version hóa

| Metadata | Mục đích |
|---|---|
| source/tenant | Namespace thực thể |
| raw_id và source_message_id | Phân biệt raw arrivals |
| documentId/documentVersion | Chọn logical document |
| raw_payload_hash | Chứng minh input đã kiểm |
| source_manifest_version | Tái lập expected denominator |
| schema_version | Chọn đúng cấu trúc |
| policy_version và run_id | Tái lập kết quả rule |
| reference_snapshot_id | Accuracy theo as-of |
| evaluation_as_of | Trả lời KPI tại thời điểm nào |
| publication_generation | Chọn current canonical version |
| correction_reason/supersedes | Dấu vết bản thay thế |
| reviewer/approval | Kiểm soát nguồn sửa |
| consumer_ack/lineage | Downstream đã phản ánh bản mới? |

Không UPDATE quality result cũ thành kết quả mới mà không có evaluation version: một dashboard tháng trước phải có thể tái hiện **số nào đã được công bố theo bộ chứng cứ nào**.

### 20.2. Missing chưa chắc là permanently absent

Nếu stream watermark chưa chốt hoặc source batch chưa đóng, đơn chưa nhận có thể **PENDING/UNKNOWN**. Sau khi source close/cutoff hợp lệ, thiếu so expected mới trở thành finding completeness theo contract. Không nhầm **ingestion time** với business event time khi sự kiện đến lệch thứ tự.

## 21. Publication gate không phải quality score

Một gate để công bố **toàn document** có thể yêu cầu:

~~~text
raw_parse=PASS
root_shape=PASS
orders_array=PASS
orders_nonempty=TRUE
expected_order_count_matched=TRUE
all_order_required_fields=PASS
all_line_types=PASS
all_within_order_lineNo_unique=PASS
all_evaluable_totals_match=PASS
all_required_references=PASS
no_blocking_UNKNOWN=TRUE
evaluation_coverage=COMPLETE
~~~

Một document 999/1000 orders PASS vẫn có thể bị chặn nếu hard gate là **ALL PASS**. Nếu nghiệp vụ cho phép công bố từng order, cần thiết kế **per-order publish**, giữ rõ trạng thái document **PARTIAL/FAIL**, các order bị quarantine và bằng chứng về coverage. Không tự biến một partial release thành một tài liệu hoàn toàn hợp lệ.

**PASS về schema hoặc tổng nội bộ không chứng minh accuracy theo nguồn.** Customer/SKU/price phải đối chiếu master/ledger có thẩm quyền theo thời điểm hiệu lực. Nếu reference unavailable, rule cần **UNKNOWN** và publication gate có thể chặn.

## 22. Dashboard: đo “được kiểm tới đâu” trước “kiểm đúng bao nhiêu”

| KPI | Grain | Nguy cơ khi bị bỏ |
|---|---|---|
| Raw arrival count | Message/tệp | Không thấy source outage |
| Parse success | Raw document | Mất malformed khỏi denominator |
| Navigable document share | Raw document | Không thấy schema drift |
| Expected order coverage | Source manifest/order | Child missing do parent hỏng |
| Observed order pass rate | Observed order | Không biết quality trên phần thấy |
| Expected order PASS coverage | Expected order | Không biết end-to-end yield |
| Line validity micro/macro | Line/order | Dùng sai trọng số |
| Empty lines/order count | Order | Vacuous ALL true |
| Total rule evaluability | Order | Conditional pass đẹp giả |
| Duplicate logical order/line groups | Key scope | Sai uniqueness |
| Reference UNKNOWN count | Rule | Master outage bị coi là PASS |
| Document-all-pass | Raw document | Không biết release readiness |
| Evaluation coverage | Entity × rule | Missing rule không bị phát hiện |
| Quarantine age/time-to-repair | Affected entity | Lỗi tồn đọng |
| Correction/restatement count | Report version | Lịch sử bị đổi im lặng |

Cảnh báo cần xem **absolute count, numerator/denominator, minimum sample size, severity, cohort và baseline**, không chỉ phần trăm. Line validity tăng lên 99% trong khi order observation coverage giảm xuống 30% có thể phản ánh **nhiều tài liệu khó kiểm đã biến mất khỏi mẫu số**, không phải dữ liệu thật sự tốt hơn.

### 22.1. Theo dõi phân phối và performance

Nên đo P50/P95/P99 **orders/document**, **lines/order**, kích thước JSON, độ sâu nesting, tỷ lệ parent sai shape, cùng sự thay đổi theo source/tenant/schema version. Mở JSON nhiều cấp có thể fan-out hàng triệu rows; cần **max bytes, max depth, max children, max numeric digits, timeout và safe quarantine**. Nếu vượt budget, đánh **LIMIT_EXCEEDED/UNKNOWN**, không tự coi là PASS vì chưa có finding.


## 23. Ma trận kiểm thử bắt buộc cho dữ liệu phân cấp

| Kịch bản | Điều kiện | Kỳ vọng |
|---|---|---|
| Raw JSON malformed | Không parse được D6 | Document FAIL_SYNTAX, child rules NOT_EVALUATED |
| Root JSON null/scalar | Parse thành công nhưng root không object | ROOT_NOT_OBJECT, không duyệt orders |
| orders bị omit | Không có property | ORDERS_REQUIRED/NOT_ARRAY, không báo 0 PASS |
| orders JSON null | Parent value null | WRONG_TYPE/NULL_NOT_ALLOWED |
| orders là object | D5 | ORDERS_NOT_ARRAY, expected vẫn giữ từ manifest |
| orders array rỗng | [] | Observed=0, document FAIL_MIN_COUNT nếu contract yêu cầu |
| orders array chứa null | Một slot null | Giữ slot, ORDER_NOT_OBJECT |
| lines array rỗng | O301 | Order FAIL_LINES_EMPTY, line rate N/A |
| line qty=null | O202 | LINE_INVALID; TOTAL_NOT_EVALUATED |
| line qty="2" | JSON string thay number | TYPE_FAIL; không tự ép sang 2 |
| lineNo trùng | O302 | 2 observed lines vẫn giữ, one duplicate group |
| total sai | O203 | TOTAL_MISMATCH khi toàn bộ tiền đề đủ |
| customerId bị omit | O402 | CUSTOMER_ID_INVALID |
| external master unavailable | Customer/SKU reference outage | UNKNOWN, không auto PASS |
| Duplicate raw delivery | Cùng event/payload hash | Raw arrivals ≠ logical documents; idempotent handling |
| Cross-doc duplicate orderId | Cùng logical key ở hai documents | Phân biệt conflict/correction/version |
| Manifest không có expected count | Không đủ authority | Expected coverage UNKNOWN |
| Manifest số expected thay đổi | Source version mới | Version mẫu số và KPI mới |
| JSON array cực dài | Quá tài nguyên | LIMIT_EXCEEDED, quarantine/alert |
| Correction đến muộn | Snapshot mới của D5 | Tạo version, không cộng v1/v2 đồng thời |
| Không có child findings vì rule timeout | Evaluation chưa chạy hết | UNKNOWN/INCOMPLETE, không PASS |
| Dùng INNER JOIN tới lines | Mất O301 và D5/D6 | Test kiểm row counts giữa các tầng |
| Hai query dashboard đọc hai phiên bản | Publication đổi giữa các query | Ghim snapshot/report generation |
| ALL trên empty array | vacuous true | minItems guard bắt buộc |

**Kiểm thử phải assert cả tử số và mẫu số.** Một pipeline trả 100% line validity nhưng chỉ còn 1/100 expected orders có line là lỗi nghiêm trọng mà unit test chỉ kiểm tỷ lệ PASS có thể bỏ sót.

## 24. Bài tập thực hành: năm tài liệu, ba cấp

Một source mới gửi **5 raw documents**, mỗi raw có số expected orders theo manifest độc lập:

| Raw | Expected orders | Parse? | Orders array? | Observed orders | Chi tiết |
|---|---:|---|---|---:|---|
| **X1** | 3 | Có | Có | **3** | Q101, Q102, Q103 đều đúng |
| **X2** | 2 | Có | Có | **2** | Q201 có một qty null; Q202 có lines=[] |
| **X3** | 1 | Có | Có | **1** | Q301 lines đúng type nhưng total lệch |
| **X4** | 2 | Có | **Không** (object) | Không thể duyệt | Sai shape |
| **X5** | 1 | **Không** | Không đánh giá | Không thể duyệt | Malformed JSON |

Dữ liệu line cụ thể:

| Order | Lines và giá trị | Total khai báo | Tình trạng |
|---|---|---:|---|
| **Q101** | line1 qty2 × 10.000; line2 qty1 × 20.000 | **40.000** | Đúng |
| **Q102** | line1 qty1 × 50.000 | **50.000** | Đúng |
| **Q103** | line1 qty2 × 15.000; line2 qty1 × 10.000 | **40.000** | Đúng |
| **Q201** | line1 qty=null × 30.000; line2 qty1 × 20.000 | **20.000** | Một line sai |
| **Q202** | lines=[] | 0 | Không có item |
| **Q301** | line1 qty2 × 30.000; line2 qty1 × 40.000 | **90.000** | Sai tổng |

Giả định tất cả field order/line khác đều hợp lệ, order IDs duy nhất, không có master outage, các tài liệu đến trong kỳ đã chốt và mọi rule cần thiết chạy xong.

### 24.1. Câu hỏi

1. Có bao nhiêu raw documents, parseable documents và navigable documents?
2. Có bao nhiêu expected orders, observed orders, và orders chưa quan sát được?
3. Tính tỷ lệ parse success và navigable/raw.
4. Có bao nhiêu order PASS, FAIL? Tính observed-order pass rate.
5. Tính expected-order pass coverage.
6. Có bao nhiêu observed lines, line valid và line field-valid micro rate?
7. Tính line-valid macro rate theo những orders có lines.
8. Tại sao Q202 không nên được đưa vào macro line rate với giá trị 100%?
9. Có bao nhiêu orders đủ tiền đề kiểm tổng, bao nhiêu TOTAL_MATCH PASS/FAIL và NOT_EVALUATED?
10. Tính tỷ lệ kiểm tổng đủ tiền đề và conditional total pass rate.
11. Tính số raw documents PASS toàn bộ và document-all-pass rate.
12. Tính macro order-pass rate trên những documents navigable có orders.
13. Tại sao X4/X5 không thể được ghi là “hai/một order đều PASS” hoặc “đều FAIL qty”?
14. Sự khác biệt giữa `orders=[]` và `orders={}` là gì?
15. Nếu source manifest của X5 bị thiếu, có nên công bố một tỷ lệ expected coverage chính xác không?
16. Q201 có totalAmount=20.000, bằng tổng line thứ hai; vì sao không coi TOTAL_MATCH là PASS?
17. Viết SQL phác thảo count observed orders mà không xóa raw documents malformed khỏi báo cáo raw.
18. Viết công thức tính line micro rate và macro by-order, và nêu vì sao chúng khác nhau.
19. Nếu X4 được sửa ở version 2 thành hai orders hợp lệ, KPI current có thể thay đổi ra sao?
20. Nêu ít nhất 12 metadata cần lưu để tái lập chỉ số và quyết định cũ.
21. Nêu năm tình huống cần `UNKNOWN` hoặc `NOT_EVALUATED` chứ không được đánh PASS.
22. Đề xuất năm kiểm thử ngăn **denominator inflation hoặc denominator disappearance**.
23. Nếu thêm source Y với nhiều documents nhưng mỗi document chỉ có một line, chỉ số micro/macro có thể đổi như thế nào?
24. Khi nào nên dùng **atomic document gate**, khi nào có thể dùng **per-order release**?
25. Vì sao `SUM(qty * unitPrice)` nội bộ khớp vẫn chưa chứng minh giá đúng theo invoice?

### 24.2. Đáp án và phép tính

**Câu 1.** **5 raw**, **4 parseable** (X1–X4), **3 navigable** (X1–X3). Tỷ lệ parse **4/5=80%**; navigable/raw **3/5=60%**; navigable conditional on parsed **3/4=75%**.

**Câu 2.** Tổng expected = \(3+2+1+2+1=\boxed{9}\). Tổng observed = \(3+2+1=\boxed{6}\). Có **3 expected-order positions chưa được quan sát**, nhưng **không biết danh tính/validity từng order** trong X4/X5. Coverage \(6/9\approx66{,}67\%\).

**Câu 3.** Parse success \(4/5=80\%\). Navigable/raw \(3/5=60\%\). Không thay tỷ lệ 60% bằng conditional 75% khi muốn đo chất lượng end-to-end raw.

**Câu 4.** Q101, Q102, Q103 PASS = **3 orders**. Q201 LINE_INVALID, Q202 LINES_EMPTY, Q301 TOTAL_MISMATCH = **3 orders FAIL**. Observed-order pass rate \(3/6=\boxed{50\%}\).

**Câu 5.** Expected-order pass coverage \(3/9=\boxed{33{,}33\%}\). Nó khác 50% vì còn ba expected orders chưa quan sát được.

**Câu 6.** Lines của X1: \(2+1+2=5\); X2: \(2+0=2\); X3: 2. Tổng **9 line elements**, trong đó chỉ Q201 line đầu qty null không hợp lệ; **8 valid**. Micro \(8/9=\boxed{88{,}89\%}\).

**Câu 7.** Có **5 orders có ít nhất một line**: Q101, Q102, Q103, Q201, Q301. Bốn đơn đạt line validity 100%, Q201 đạt 1/2=50%. Macro \( (4\times100\%+50\%)/5=\boxed{90\%}\).

**Câu 8.** Q202 có `lines=[]` nên denominator line=0; phép \(0/0\) **không có giá trị tỷ lệ**. Không coi `allMatch` trên mảng rỗng là bằng chứng business PASS; order này FAIL_LINES_EMPTY.

**Câu 9.** Q101, Q102, Q103 và Q301 có toàn bộ line có kiểu/miền hợp lệ và `totalAmount` có thể so: **4 orders evaluable**. Q101/Q102/Q103 tổng khớp = **3 PASS**; Q301 có \(2\times30000+1\times40000=100000\), trong khi khai 90000 ⇒ **1 TOTAL_MISMATCH**, chênh **10.000 VND**. Q201 và Q202 không đủ tiền đề ⇒ **2 NOT_EVALUATED**.

**Câu 10.** Total rule coverage \(4/6=\boxed{66{,}67\%}\). Conditional total PASS \(3/4=\boxed{75\%}\), conditional mismatch \(1/4=\boxed{25\%}\). Không lấy 3/6 để thay 3/4 mà không nêu tên chỉ số.

**Câu 11.** Chỉ **X1 PASS toàn bộ**, vì ba đơn của nó đều PASS và shape/manifest đủ. Document-all-pass \(1/5=\boxed{20\%}\). X2, X3 có child failures; X4 sai parent shape; X5 malformed.

**Câu 12.** Trong ba tài liệu navigable: X1 pass \(3/3=100\%\), X2 \(0/2=0\%\), X3 \(0/1=0\%\). Macro by document \((100\%+0\%+0\%)/3=\boxed{33{,}33\%}\), khác order micro 50%.

**Câu 13.** X4 có `orders` sai kiểu, X5 parse lỗi; child entries **không quan sát được**, không có evidence để áp rule customer/qty/total. Phát lỗi parent, giữ manifest expected và rule-level NOT_EVALUATED/UNKNOWN phù hợp.

**Câu 14.** `orders=[]` là **array thực sự có độ dài 0**, có thể FAIL minItems nhưng count có thể đo được. `orders={}` sai kiểu, không có array để duyệt; phải chặn child checks.

**Câu 15.** Không. Nếu expected X5 chưa được xác minh, denominator expected tổng 9 **không còn chắc chắn**; báo UNKNOWN hoặc chỉ tính trên nhóm có manifest đầy đủ, kèm tỷ lệ manifest coverage, không tự gọi \(6/8\) là toàn bộ nguồn.

**Câu 16.** Q201 có line đầu qty null; tổng từ line thứ hai không chứng minh total của **toàn order**. Kết quả rule tổng **NOT_EVALUATED**, còn line qty rule **FAIL**.

**Câu 17.** Phác thảo:

~~~sql
WITH observed_orders AS (
    SELECT d.raw_id,
           COUNT(o.value) AS observed
    FROM raw_documents d
    LEFT JOIN LATERAL jsonb_array_elements(
       CASE WHEN jsonb_typeof(d.doc->'orders')='array'
            THEN d.doc->'orders'
            ELSE '[]'::jsonb END
    ) AS o(value) ON TRUE
    GROUP BY d.raw_id
)
SELECT d.raw_id,d.parse_status,
       d.expected_orders,
       CASE WHEN d.parse_status='PARSED'
             AND jsonb_typeof(d.doc->'orders')='array'
            THEN x.observed ELSE NULL END AS observed_orders
FROM raw_documents d
LEFT JOIN observed_orders x
  ON x.raw_id=d.raw_id;
~~~

Đây là **phác thảo có tên bảng raw_documents**; SQL đầy đủ với dữ liệu demo ở mục 10–15. Cột parse_status phải lấy từ parser/evaluation, không coi `doc IS NULL` JSON literal null là parse failure.

**Câu 18.** Micro \(\sum validLines/\sum observedLines=8/9\). Macro theo order \(avg(validLines(o)/observedLines(o))\) cho năm orders nonempty \(=90\%\). Micro đặt trọng số theo line volume, macro theo order.

**Câu 19.** Nếu X4/v2 có hai observed orders mới và cả hai PASS, chọn canonical current versions thì observed từ 6 lên **8**, coverage từ 6/9 thành **8/9≈88,89%**, passed orders từ 3 lên **5**, observed-order PASS từ 3/6 thành **5/8=62,5%**. Đây là giả định correction; phải giữ X4/v1 trong lịch sử nhưng không cộng cả v1/v2 vào current denominator.

**Câu 20.** Ví dụ: source_system, tenant_id, raw_id, source_event_id, documentId, documentVersion, raw_payload_hash, source_manifest_version, expected_orders, parsed_count, observed_orders, schema_version, rule_policy_version, evaluation_run_id, evaluation_as_of, entity_grain, entity_path, rule_id, outcome, reason, reference_snapshot_id, approval, publish_generation, supersedes_version, downstream_ack.

**Câu 21.** Ví dụ: JSON malformed khiến child rules NOT_EVALUATED; orders không phải array; lines=[] khiến total NOT_EVALUATED; qty sai kiểu khiến total NOT_EVALUATED; reference source unavailable khiến accuracy UNKNOWN; validation timeout khiến evaluation UNKNOWN; source chưa chốt khiến completeness PENDING/UNKNOWN.

**Câu 22.** Gợi ý: test malformed vẫn tăng raw_count; wrong-type parent không bị coi array length0 hợp lệ; inner join không làm mất order có lines rỗng; duplicate delivery không nhân logical order; current report không cộng cả document v1/v2; GROUP BY ở line grain không dùng COUNT(*) làm order denominator; kiểm known sample 5/4/3/9/6/9.

**Câu 23.** Một source mới nhiều documents nhưng ít lines mỗi document thay đổi tỷ trọng **documents, orders và lines** khác nhau. Micro rate sẽ đặt trọng số theo số line; macro by-order/source đặt trọng số khác. So sánh theo source/cohort và giữ numerator/denominator, không chỉ một tỷ lệ tổng.

**Câu 24.** **Atomic document gate** khi cần tất cả orders nhất quán và công bố nguyên khối. **Per-order release** khi nghiệp vụ cho phép công bố từng order độc lập, có thể quarantine order lỗi và vẫn phải minh bạch document partial/missing coverage, idempotency và lineage.

**Câu 25.** Tổng tiền chỉ chứng minh **nhất quán số học nội bộ**; muốn accuracy phải kiểm giá/qty theo invoice, price history, tax, discount, currency, reference as-of và source authority. Một tổng tự nhất quán vẫn có thể dựa trên hai số cùng sai.

## 25. Checklist triển khai

- [ ] Đã xác định **grain raw/document/order/line/rule/finding**.
- [ ] Đã tách **raw arrivals** khỏi logical business entities và versions.
- [ ] Đã có **source manifest độc lập**, expected count và close/as-of policy.
- [ ] Đã giữ raw malformed, không loại khỏi denominator.
- [ ] Đã phân biệt **parse success** với **parent navigable**.
- [ ] Đã phân biệt **NULL do không duyệt được** với **array thực sự rỗng**.
- [ ] Đã dùng JSON array expansion an toàn với **WITH ORDINALITY**.
- [ ] Đã giữ **order_index và line_index** kể cả khi logical keys sai/trùng.
- [ ] Đã đảm bảo không dùng count ở **line grain** làm document/order denominator.
- [ ] Đã kiểm **nonempty/minItems** trước ALL gate.
- [ ] Đã kiểm type/range trên từng item và unique key trong đúng phạm vi.
- [ ] Đã dùng số học **NUMERIC/BigInteger**, không double tính tiền.
- [ ] Đã chấm tổng tiền chỉ khi đầy đủ rule dependencies.
- [ ] Đã lưu **UNKNOWN/NOT_EVALUATED/NOT_APPLICABLE** minh bạch.
- [ ] Đã tính và đặt tên tách biệt **conditional quality và observation coverage**.
- [ ] Đã định nghĩa **micro/macro/weighted average** cùng sample size.
- [ ] Đã báo **document-all-pass** riêng khỏi line/order pass rates.
- [ ] Đã phân tầng KPI theo source/tenant/schema/policy/time.
- [ ] Đã kiểm reference theo as-of và quality dimensions cần thiết.
- [ ] Đã giữ nguyên root-cause findings, tránh nhân lỗi qua nhiều cấp.
- [ ] Đã kiểm duplicate object keys, lineNo, orderId và redeliveries theo scope.
- [ ] Đã có giới hạn JSON bytes/depth/array cardinality và quarantine an toàn.
- [ ] Đã version hóa raw, manifest, evaluation và publication.
- [ ] Đã có replay/late correction/restatement và downstream reconciliation.
- [ ] Đã có alert khi **parse coverage hoặc observation coverage** giảm bất thường.
- [ ] Đã chạy kiểm thử tình huống empty/missing/null/malformed/duplicate/correction.
- [ ] Đã lưu numerator/denominator/coverage_reason cho mọi số liệu tổng hợp.

## 26. Ghi nhớ

- Một document chứa nhiều orders và lines nên **document count, order count, line count và finding count** có grain khác nhau.
- **Không thể quan sát** không có nghĩa dữ liệu không tồn tại hoặc mọi child đều sai; cần manifest và trạng thái NOT_EVALUATED.
- **6 raw → 5 parsed → 4 navigable → 9 observed orders → 12 observed lines** là các tập có quy tắc đo khác nhau.
- Bộ ví dụ có **4/9 observed orders PASS**, **11/12 observed lines hợp lệ**, nhưng chỉ **1/6 raw documents PASS toàn bộ**.
- Khi manifest kỳ vọng **12 orders**, coverage là **9/12**, còn expected-order PASS coverage là **4/12**.
- **7/9 orders** đủ tiền đề kiểm tổng và **6/7** tổng khớp; không chấm total của O202 khi qty null.
- **Micro line rate 91,67%** và **macro by-order 93,75%** đều có nghĩa riêng; phải nêu trọng số, không trộn.
- Mảng rỗng cần **minItems guard**: ALL trên tập rỗng có thể TRUE về logic nhưng FAIL nghiệp vụ.
- Trùng **JSON keys, lineNo, orderId và message delivery** là bốn bài toán khác nhau.
- **Một finding gốc** có thể làm nhiều parent statuses FAIL nhưng không được đếm thành nhiều root causes.
- **Số liệu current** chỉ dùng phiên bản canonical hiện hành; lịch sử correction cần evaluation version và as-of.
- **Coverage + conditional quality + sample size + severity** mới giúp kết luận đáng tin; chỉ báo một tỷ lệ PASS rất cao có thể che phần dữ liệu chưa được đánh giá.

Trong **DATA_QUALITY**, đo chỉ số khi một tài liệu chứa nhiều đối tượng là bài toán **định nghĩa đúng quần thể và tập đối tượng có bằng chứng**, trước cả khi viết phép chia. Khi pipeline giữ nguyên raw, trích xuất từng grain không làm mất cha, tính tỷ lệ theo mẫu số được đặt tên, tách rule dependency và quản lý phiên bản, tổ chức có thể đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** của dữ liệu phân cấp mà không làm đẹp giả kết quả do mất mảng, sai kiểu hoặc nhầm trọng số.
