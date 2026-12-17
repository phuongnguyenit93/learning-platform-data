# Đánh giá độ chính xác và khả năng đối chiếu với nguồn chuẩn

## 1. Một tổng đúng chưa chứng minh các bản ghi đúng

Một bảng có đủ số dòng, không có null và tổng giá trị khớp nguồn vẫn có thể chứa các đơn hàng sai. Hai sai lệch trái dấu có thể triệt tiêu; một đơn hàng bị thiếu có thể được thay bởi một đơn hàng không tồn tại có cùng số tiền.

Độ chính xác cần trả lời: giá trị trong dữ liệu có phản ánh đúng sự kiện/thực thể theo một tiêu chuẩn có thẩm quyền, trong đúng phạm vi và thời điểm hay không?

Khả năng đối chiếu cần trả lời: ta có đủ khóa, phiên bản nguồn, quy tắc biến đổi và bằng chứng để kiểm tra phát biểu đó không?

Trong module **DATA_ENGINEERING**, hai câu hỏi này nối luồng thu thập, biến đổi bằng Spark/dbt, kho dữ liệu/lakehouse và quy trình DataOps. Một job chạy thành công hoặc một test schema pass chưa tự chứng minh nội dung đúng với nguồn nghiệp vụ.

Bài dùng tình huống học tập tự chứa, có dữ kiện và đơn vị rõ. Code Python thuần và SQL PostgreSQL 16 để người học tự chạy; chưa được thực thi khi soạn. Kết quả số trong bài là kỳ vọng tính từ fixture, không phải kết quả đo trên hệ thống thật.

## 2. Độ chính xác khác các thuộc tính gần nó

### 2.1. Những kiểm tra cần nhưng chưa đủ

| Kiểm tra | Chứng minh trong phạm vi nào? | Chưa chứng minh điều gì? |
|---|---|---|
| amount là integer | Giá trị có kiểu hợp lệ | 16000 có đúng thay cho 15000 không |
| status thuộc PAID/REFUNDED | Nằm trong miền cho phép | Đơn O104 thật sự ở trạng thái nào |
| order_id unique | Không trùng khóa trong relation được kiểm tra | Khóa đó có tồn tại trong nguồn chuẩn không |
| Không null | Field có giá trị | Giá trị có đúng không |
| Tổng khớp | Một control total bằng nhau | Từng record/key/field đều đúng |
| Freshness tốt | Một định nghĩa độ mới đạt | Mọi sự kiện trong kỳ đã đủ/chính xác |
| Job success | Runtime hoàn tất theo điều kiện task | Input/output có lineage và nội dung đúng |

Độ đầy đủ và độ chính xác có liên quan nhưng không đồng nhất. O105 bị thiếu là lỗi coverage/completeness; O101 có mặt nhưng amount sai là lỗi value accuracy. O999 xuất hiện ngoài nguồn chuẩn là lỗi membership/false inclusion theo scope của bài.

Một báo cáo chất lượng cần giữ các chiều này riêng thay vì gom thành một tỷ lệ “quality 99%” không có mẫu số.

### 2.2. Đối chiếu với chuẩn là một phép đo có điều kiện

Nếu nguồn chuẩn sai hoặc không cùng semantics, equality với nó chỉ chứng minh hai bảng giống nhau theo phép so đã định.

Cách nói có căn cứ:

```text
Đích khớp reference snapshot R_v7
theo contract reconciliation_v1
trên interval I và các fields được so.
```

Cách nói vượt bằng chứng:

```text
Toàn bộ dữ liệu đúng với thực tế tuyệt đối.
```

Khi cần kết luận thực tế nghiệp vụ, có thể phải kiểm tra chứng từ, sự kiện gốc, hệ thống có thẩm quyền hoặc adjudication của owner. Không mặc định mọi bảng tên master/golden/reference đều là chân lý đầy đủ.

### 2.3. Một trường có thể có nguồn có thẩm quyền khác trường khác

Ví dụ một hệ order có thể sở hữu order identity/status, còn hệ thanh toán sở hữu settlement amount; dữ liệu khách hàng có owner riêng cho thông tin liên hệ.

Không chọn một “nguồn chuẩn duy nhất cho mọi cột” chỉ để dễ join. Cần matrix:

```text
field/business meaning → authoritative owner/source
                      → effective time/version
                      → conflict resolution policy
```

Trong bài, reference snapshot được **giả định đã được owner xác nhận** cho ba fields currency, amount_minor và status của các orders trong scope. Đây là giả định học tập, không là kết quả một quy trình chứng nhận nguồn thật.

## 3. Chốt nguồn chuẩn và phạm vi trước khi so

### 3.1. Contract đối chiếu phải cụ thể

Tối thiểu cần xác định:

| Thành phần | Câu hỏi |
|---|---|
| Grain | Một row là order, order line, payment hay một phiên bản order? |
| Key | Khóa nào duy nhất ở grain này? Có namespace/tenant không? |
| Scope | Interval, trạng thái, source cut và partitions nào được xét? |
| Authority | Ai xác nhận reference đúng cho fields này? |
| Time | Event/effective/as-of/extraction time nào cần đồng bộ? |
| Units | Currency, amount unit, timezone, precision/rounding nào? |
| Transform | Mapping/aggregation nào khiến raw source không bằng đích trực tiếp? |
| Tolerance | Field nào exact, field nào có sai số được phê chuẩn? |
| Exclusions | Trường hợp nào loại có lý do, còn báo coverage ra sao? |
| Evidence | Snapshots, code/rule versions và report được giữ ở đâu? |

Nếu đích là daily total còn reference là transaction lines, cần aggregate/reference transform đúng grain trước. Join tổng ngày với từng payment rồi so mỗi row là phép so sai đơn vị.

### 3.2. Cùng interval chưa chắc cùng as-of

Hai bảng cùng order_date nhưng một bên lấy trước refund, bên kia lấy sau refund có thể khác status hợp lệ theo hai thời điểm.

Cần pin source snapshot/cut và target generation. Với late arrivals/corrections, ghi rõ “đúng as of cut nào” và cách mở lại kỳ.

Không để reference được đọc từ latest giữa lúc job đang chạy. Một retry ngày hôm sau có thể đánh giá đích cũ bằng nguồn đã sửa mà không lưu được lý do thay đổi.

Batch/streaming cần cùng cutoff hoặc một reconciliation policy có cửa sổ pending rõ. Watermark/progress runtime không tự là chứng nhận mọi dữ liệu event-day đã đầy đủ.

### 3.3. Nguồn chuẩn phải có bằng chứng độc lập thích hợp

Nếu reference được tạo từ chính target bằng một view hoặc copy cùng logic lỗi, việc khớp không phát hiện sai sót chung.

Có thể đối chiếu hai đường tính độc lập hoặc một hệ upstream có thẩm quyền, nhưng độc lập về kỹ thuật cũng chưa tự chứng minh đúng nghĩa nghiệp vụ. Cần owner và định nghĩa field.

Nếu source API có pagination/filter/retention, snapshot extract phải chứng minh scope đã đủ theo contract. Reference extract thiếu trang cuối có thể làm target đúng bị gọi là unexpected.

### 3.4. Kiểm tra reference trước khi dùng nó chấm điểm

Reference cần:

```text
đúng scope/version
key hợp lệ và cardinality đúng
required values đủ và types/units đúng
readable/committed
lineage và owner/rule rõ
```

Nếu reference có duplicate order_id ở grain một-row-mỗi-order, không tùy tiện chọn MAX amount hoặc row đầu để tiếp tục chấm target. Gắn trạng thái reference không hợp lệ/cần điều tra.

Reference unavailable, corrupt hoặc chưa đóng scope là **BLOCKED/NOT_EVALUATED**, không phải PASS với 0 mismatches. Report trống do không đọc được dữ liệu khác report có 0 sai lệch sau khi thực sự kiểm tra.

## 4. Fixture: số dòng và tổng currency cùng khớp

### 4.1. Contract của tình huống

Cùng interval ngày giả lập:

```text
I = [2026-01-01T00:00:00Z, 2026-01-02T00:00:00Z)
as_of = 2026-01-02T02:00:00Z

reference_snapshot = R_v7
target_generation = T_g3
rule_version = reconciliation_v1
grain = một current row/order_id trong cùng tenant giả lập
key = order_id
fields so = currency, amount_minor, status
```

Cả hai extracts đã được chốt theo cùng scope/owner contract. Không có records ngoài interval được đưa vào bảng dưới. Các ID chỉ thuộc một tenant; hệ nhiều tenants cần composite key tương ứng.

amount_minor là số nguyên **1/100 của đơn vị currency ghi trên row** trong fixture. USD và EUR không cộng chéo; không có FX conversion. Số tiền là giá trị order gốc dương, kể cả status REFUNDED; bài không định nghĩa nó là net revenue hoặc ledger refund âm.

Exact matching cho cả ba fields, tolerance 0. Không có null trong base fixture. PAID/REFUNDED đều thuộc scope, không filter chỉ PAID trước join vì cần phát hiện status sai.

### 4.2. Reference snapshot R_v7

```csv
order_id,currency,amount_minor,status
O100,USD,10000,PAID
O101,USD,15000,PAID
O102,USD,20000,PAID
O103,EUR,8000,PAID
O104,USD,12000,REFUNDED
O105,USD,5000,PAID
```

Có6 orders duy nhất. Reference amount totals:

```text
USD = 10000+15000+20000+12000+5000 = 62000
EUR = 8000
```

Không viết một grand total 70000 như một giá trị tiền có nghĩa vì hai currencies khác nhau.

### 4.3. Target generation T_g3

```csv
order_id,currency,amount_minor,status
O100,USD,10000,PAID
O101,USD,16000,PAID
O102,USD,19000,PAID
O103,EUR,8000,PAID
O104,USD,12000,PAID
O999,USD,5000,PAID
```

Target cũng có 6 rows,6 keys, tổng USD 62000 và EUR 8000. Một gate chỉ dùng count và tổng theo currency sẽ pass.

Nhưng key/value details khác reference; không được tự gọi dataset chính xác vì các control totals đó bằng nhau.

### 4.4. Key-level findings

| Key | Reference | Target | Kết luận theo contract |
|---|---|---|---|
| O100 | USD 10000,PAID | Như reference | Khớp toàn bộ fields được so |
| O101 | USD 15000,PAID | USD 16000,PAID | amount +1000 |
| O102 | USD 20000,PAID | USD 19000,PAID | amount −1000 |
| O103 | EUR 8000,PAID | Như reference | Khớp toàn bộ fields được so |
| O104 | USD 12000,REFUNDED | USD 12000,PAID | status mismatch |
| O105 | USD 5000,PAID | Không có | Missing target |
| O999 | Không có | USD 5000,PAID | Unexpected target |

O101/O102 lệch trái dấu triệt tiêu trong tổng. O105 thiếu 5000 được O999 ngoài nguồn thay đúng 5000 nên count/tổng vẫn khớp. O104 sai status nhưng amount gốc không đổi.

Đây là ba cách aggregate control có thể che lỗi khác nhau. Không sửa chỉ một khoản tổng rồi giả các orders đã đúng.

### 4.5. Control totals chi tiết hơn

Nhóm theo currency và status:

| Currency/status | Reference | Target |
|---|---:|---:|
| USD/PAID | 50000 | 62000 |
| USD/REFUNDED | 12000 | 0 |
| EUR/PAID | 8000 | 8000 |

Bucket status cho thấy lệch 12000, nhưng vẫn không nói toàn bộ key errors. O105/O999 vẫn có thể triệt tiêu trong bucket PAID và O101/O102 vẫn bù nhau.

Dùng aggregate để phát hiện/drill down theo dimensions, sau đó key/field reconciliation để giải thích. Không xem nhóm nhỏ hơn là bằng chứng tuyệt đối nếu chưa xác minh membership/cardinality.


## 5. Định nghĩa mẫu số trước khi công bố một tỷ lệ

### 5.1. Ba câu hỏi, ba tỷ lệ

Với base fixture:

```text
N_reference = 6 keys
N_target = 6 keys
N_one_to_one_pairs = 5
N_exact_rows = 2
N_mismatched_rows = 3
N_missing_target = 1
N_unexpected_target = 1
```

Báo riêng:

| Metric | Công thức | Kết quả |
|---|---|---:|
| Coverage đối chiếu một-một trên reference | 5/6 | 83,33% |
| Khớp toàn row trên phần so một-một được | 2/5 | 40% |
| Reference keys được xác nhận exact | 2/6 | 33,33% |
| Target keys có identity trong reference | 5/6 | 83,33% |

Hai số83,33% có mẫu số/ý nghĩa khác nhau dù fixture tình cờ bằng nhau. Không gọi chúng là cùng một accuracy score.

2/6 nói bao nhiêu reference keys có một target exact đã xác nhận; nó không đếm O999 vào mẫu số, nên **vẫn phải báo unexpected target riêng**. Một gate chỉ dùng metric này có thể bỏ extra records.

2/5 là conditional agreement, không nói phần missing/ambiguous. Nếu bỏ toàn bộ records khó so, tỷ lệ này có thể tăng trong khi độ tin cậy giảm.

### 5.2. Field agreement có thể cao hơn row agreement

Có 5 cặp ×3 fields =15 field comparisons:

```text
currency mismatches = 0
amount mismatches   = 2
status mismatches   = 1
field matches       = 12
field agreement     = 12/15 = 80%
row exact agreement = 2/5 = 40%
```

80% không mâu thuẫn40%; một row phải khớp cả ba fields mới exact. Thêm hàng chục cột dễ khớp có thể làm field agreement cao mà critical amount/status vẫn sai.

Cần báo per-field metrics và criticality policy. Không dùng trọng số tùy ý để một lỗi số tiền nghiêm trọng bị bù bởi nhiều cột text đúng.

### 5.3. Signed error và absolute error

Với amount ở các cặp có cùng currency/units và giá trị đầy đủ:

```text
O101: target − reference = +1000 USD minor units
O102: target − reference = −1000 USD minor units

signed error sum = 0
absolute error sum = |1000| + |−1000| = 2000 USD minor units
```

Signed 0 là bằng chứng triệt tiêu, không là không có lỗi. Absolute 2000 là tổng độ lệch record ở các cặp so được, không phải net revenue missing, không tự cộng với lỗi status hoặc EUR.

Không tính numeric delta nếu currency/unit khác nhau. Một amount giống số nhưng currency sai vẫn là mismatch; cần phân loại trước khi tính error.

Một tỷ lệ relative error phải ghi denominator và xử lý reference 0. Không chia 0 hoặc gán lỗi 0 khi reference 0/target khác0. Nếu cần threshold, dùng policy đã phê chuẩn cho domain, không lấy một epsilon chung che mọi lỗi.

### 5.4. Biến thể độc lập: duplicate O101

Chạy một thí nghiệm khác, T_dup = T_g3 cộng thêm **một bản O101 giống hệt row đã có**:

```text
O101,USD,16000,PAID
```

Không cộng kết quả T_dup vào base run. Ở grain một-row/order, O101 có 2 candidate target rows và bị đánh dấu AMBIGUOUS_TARGET, chưa tự chọn row đầu.

Khi chỉ so các keys một-một còn lại:

```text
reference keys = 6
target raw rows = 7
target distinct keys = 6
one-to-one pairs = 4
exact rows = 2
mismatched rows trong pairs = 2
ambiguous reference key = O101
missing target key = O105
unexpected target key = O999
```

Conditional row agreement tăng từ2/5=40% lên2/4=50%, nhưng comparison coverage giảm từ5/6 xuống4/6. Đó **không là dữ liệu tốt lên**; một key lỗi đã ra khỏi mẫu số phần so được.

Raw USD total của T_dup thành78000, không phải62000. Nếu pipeline dedup hợp lệ theo delivery contract, cần ghi lại duplicate evidence và rule; bài chưa cấp quyền tùy ý dedup một relation vốn yêu cầu unique key.

Reference duplicate còn nghiêm trọng hơn cho phép đo: nếu reference không xác định row chuẩn, report nên BLOCKED cho scope ảnh hưởng thay vì chấm target bằng một row chọn ngẫu nhiên.

### 5.5. Unknown, missing field và null-safe comparison

Một target amount null khi reference có giá trị không phải bằng chứng hai bên bằng nhau. Trong report có thể ghi INSUFFICIENT_TARGET_VALUE đồng thời fail required-field contract.

Nếu cả hai null, null-safe equality chỉ nói cách so representation, không chứng minh giá trị nghiệp vụ đã được biết và đúng.

Với SQL, điều kiện `target.amount <> reference.amount` có thể trả UNKNOWN khi có null và không xuất row lỗi trong WHERE. Cần null handling rõ theo contract. PostgreSQL có `IS DISTINCT FROM`, còn Spark 3.5.7 có `<=>` cho null-safe equality; chúng vẫn cần required-value/unknown rules riêng. [PostgreSQL comparisons](https://www.postgresql.org/docs/16/functions-comparison.html), [Spark NULL semantics](https://spark.apache.org/docs/3.5.7/sql-ref-null-semantics.html).

Nếu không có cặp so được, tỷ lệ agreement là N/A/NOT_EVALUATED với count 0, không mặc định100%. Nguồn rỗng hợp lệ và nguồn không đọc được là hai trạng thái khác nhau.

## 6. Quy trình đối chiếu không làm mất lỗi

### 6.1. Stage 1: kiểm tra scope và reference readiness

Chốt manifests/table snapshots của R_v7/T_g3, interval/as-of, rule/code versions và quyền đọc. Kiểm tra source extract đã hoàn tất, target đã commit và reference owner đã xác nhận semantics.

Không thấy reference không phải một phép đối chiếu có 0 mismatches. Ghi blocker và ngăn publication nếu reference là gate bắt buộc.

### 6.2. Stage 2: cấu trúc, key validity và cardinality

Trước join:

```text
reference null/invalid keys
target null/invalid keys
count rows theo key ở hai phía
duplicate key groups và số rows liên quan
required fields/types/units
```

Một inner join có thể vừa làm biến mất missing/unexpected keys vừa nhân rows do duplicates. Nếu reference key có m rows và target có n rows, join key có thể tạo m×n cặp; count sau join chưa là số thực thể đã kiểm tra.

SQL join tạo rows theo matches của join condition. Chọn đúng grain/cardinality trước khi dùng kết quả chấm điểm. [PostgreSQL table expressions và joins](https://www.postgresql.org/docs/16/queries-table-expressions.html).

Không dùng DISTINCT ở cuối để “sửa” join explosion mà không giải thích duplicate source. Không dùng MAX amount để ép một key thành một row chuẩn.

### 6.3. Stage 3: key coverage ở hai hướng

Tạo union keys hoặc full outer join trên **key sets đã biết cardinality**:

```text
reference có, target không → MISSING_TARGET
reference không, target có → UNEXPECTED_TARGET
cả hai có, cardinality1:1 → candidate value comparison
cardinality khác contract → AMBIGUOUS/BLOCKED phù hợp
```

Missing và unexpected cần riêng biệt. Inner join chỉ cho phần giao, không đủ đánh giá toàn scope.

Với keys null, đừng ghép mọi null với nhau bằng null-safe key join; null chưa là identity. Đưa chúng vào invalid-key audit trước.

### 6.4. Stage 4: chuẩn hóa có lý do rồi so fields

Chuẩn hóa được phép có thể gồm timezone conversion, mã trạng thái mapping hoặc đơn vị số tiền. Mỗi rule cần version và business approval.

Không normalize quá mức:

| Cách làm nguy hiểm | Vì sao có thể che lỗi |
|---|---|
| Xóa mọi dấu/space/case của customer ID | Có thể gộp hai identities thật |
| Ép null và chuỗi rỗng thành cùng giá trị | Mất nghĩa unknown/empty |
| Làm tròn amount tới hàng nghìn | Che lỗi có ý nghĩa |
| Chỉ so ngày sau khi bỏ timezone | Có thể chuyển sai interval |
| Map mọi status lạ thành PAID | Đổi nghĩa để tăng match rate |
| Lấy latest theo timestamp không có tie-break | Chọn row không xác định giữa retries |

Giữ raw values và normalized values trong evidence theo access policy. Report phải nói match sau transformation nào, không giả raw source đã bằng nhau.

### 6.5. Stage 5: tổng hợp nhưng giữ khả năng drill down

Báo metrics theo snapshot/partition/currency/status/critical fields, cùng key-level findings/report reference.

Một discrepancy row nên có:

```text
reconciliation_run_id
reference_snapshot + target_generation
rule_version
key + grain
issue code/field
reference value + target value theo access policy
normalization/tolerance rule nếu có
decision/evidence/status/owner
```

Đừng gộp nhiều field findings thành “ba rows sai” rồi mất fields nào sai. Cũng không đếm ba findings trên một row là ba orders sai. Row grain, field grain và issue grain phải tách.

### 6.6. Stage 6: gate, adjudicate và phục hồi

Mỗi issue cần người/lớp sở hữu phù hợp: ingestion missing, transform amount, status mapping, reference extraction hoặc source correction.

Fixture policy là exact reconciliation cho critical fields: missing, unexpected, duplicate/ambiguous, unknown required values và mismatches đều chặn publication. Aggregate totals bằng nhau không override gate.

Nếu discrepancy là timing/as-of khác hợp lệ, sửa alignment/request hoặc dùng pending category theo contract đã định. Không miễn trừ vô thời hạn rồi xóa nó khỏi mọi denominator.

Sau fix, tạo target generation mới hoặc scoped repair có version/commit semantics, rerun checks với cùng reference đã pin nếu mục tiêu là sửa run cũ. Nếu reference được owner sửa, ghi version mới và phân biệt đó là một phép đánh giá khác.


## 7. Lab Python thuần: report có coverage và discrepancies

### 7.1. Phạm vi code

Code tự chứa dùng thư viện chuẩn. Không gọi database/network, không ghi file và không import dbt/Spark. Số tiền là integers theo amount_minor của fixture; không dùng binary float để tính delta.

Model yêu cầu reference hợp lệ trước khi chấm target. Target được phân loại theo key/cardinality/required values. Các totals của target luôn ghi rõ số rows amount chưa biết; không gọi một partial known sum là full amount total.

Biến thể duplicate chạy độc lập, không cộng vào base report. Sau đó có test reference invalid, unknown amount và sửa target về đúng reference.

### 7.2. Code tự chứa

```python
import copy
from collections import Counter, defaultdict

FIELDS = ("currency", "amount_minor", "status")
ALLOWED_CURRENCIES = {"USD", "EUR"}
ALLOWED_STATUSES = {"PAID", "REFUNDED"}

REFERENCE = [
    {"order_id": "O100", "currency": "USD",
     "amount_minor": 10000, "status": "PAID"},
    {"order_id": "O101", "currency": "USD",
     "amount_minor": 15000, "status": "PAID"},
    {"order_id": "O102", "currency": "USD",
     "amount_minor": 20000, "status": "PAID"},
    {"order_id": "O103", "currency": "EUR",
     "amount_minor": 8000, "status": "PAID"},
    {"order_id": "O104", "currency": "USD",
     "amount_minor": 12000, "status": "REFUNDED"},
    {"order_id": "O105", "currency": "USD",
     "amount_minor": 5000, "status": "PAID"},
]

TARGET = [
    {"order_id": "O100", "currency": "USD",
     "amount_minor": 10000, "status": "PAID"},
    {"order_id": "O101", "currency": "USD",
     "amount_minor": 16000, "status": "PAID"},
    {"order_id": "O102", "currency": "USD",
     "amount_minor": 19000, "status": "PAID"},
    {"order_id": "O103", "currency": "EUR",
     "amount_minor": 8000, "status": "PAID"},
    {"order_id": "O104", "currency": "USD",
     "amount_minor": 12000, "status": "PAID"},
    {"order_id": "O999", "currency": "USD",
     "amount_minor": 5000, "status": "PAID"},
]


def valid_field(field, value):
    if field == "currency":
        return isinstance(value, str) and value in ALLOWED_CURRENCIES
    if field == "status":
        return isinstance(value, str) and value in ALLOWED_STATUSES
    if field == "amount_minor":
        return type(value) is int and value >= 0
    raise ValueError("Unknown comparison field")


def group_rows(rows):
    grouped = defaultdict(list)
    invalid_keys = []
    for position, row in enumerate(rows):
        key = row.get("order_id")
        if not isinstance(key, str) or not key:
            invalid_keys.append(position)
        else:
            grouped[key].append(row)
    return dict(grouped), invalid_keys


def validate_reference(rows):
    grouped, invalid_keys = group_rows(rows)
    if invalid_keys:
        raise ValueError("REFERENCE_INVALID_KEY")
    if any(len(group) != 1 for group in grouped.values()):
        raise ValueError("REFERENCE_NON_UNIQUE_KEY")
    for row in rows:
        if set(row) != {"order_id", *FIELDS}:
            raise ValueError("REFERENCE_SCHEMA_MISMATCH")
        if not all(valid_field(field, row.get(field)) for field in FIELDS):
            raise ValueError("REFERENCE_REQUIRED_VALUE_INVALID")
    return grouped


def amount_controls(rows):
    # known_totals không phải full totals nếu unknown_rows > 0.
    totals = defaultdict(int)
    unknown_rows = 0
    for row in rows:
        currency = row.get("currency")
        amount = row.get("amount_minor")
        if (
            valid_field("currency", currency)
            and valid_field("amount_minor", amount)
        ):
            totals[currency] += amount
        else:
            unknown_rows += 1
    return {
        "row_count": len(rows),
        "known_totals": dict(totals),
        "unknown_amount_or_currency_rows": unknown_rows,
    }


def percent(numerator, denominator):
    return None if denominator == 0 else 100 * numerator / denominator


def reconcile(reference, target, ref_id="R_v7", target_id="T_g3"):
    ref_groups = validate_reference(reference)
    target_groups, invalid_target_positions = group_rows(target)

    findings = []
    field_stats = {
        field: {"evaluated": 0, "matched": 0, "unknown": 0, "invalid": 0}
        for field in FIELDS
    }
    signed_errors = defaultdict(int)
    absolute_errors = defaultdict(int)

    for key in sorted(set(ref_groups) | set(target_groups)):
        refs = ref_groups.get(key, [])
        targets = target_groups.get(key, [])

        if not refs:
            findings.append({
                "order_id": key,
                "status": "UNEXPECTED_TARGET",
                "target_rows": len(targets),
            })
            continue
        if not targets:
            findings.append({
                "order_id": key,
                "status": "MISSING_TARGET",
            })
            continue
        if len(targets) != 1:
            findings.append({
                "order_id": key,
                "status": "AMBIGUOUS_TARGET",
                "target_rows": len(targets),
            })
            continue

        reference_row = refs[0]
        target_row = targets[0]
        mismatches = []
        unknown_fields = []
        invalid_fields = []

        for field in FIELDS:
            value = target_row.get(field)
            stats = field_stats[field]
            if value is None:
                unknown_fields.append(field)
                stats["unknown"] += 1
            elif not valid_field(field, value):
                invalid_fields.append(field)
                stats["invalid"] += 1
            else:
                stats["evaluated"] += 1
                if value == reference_row[field]:
                    stats["matched"] += 1
                else:
                    mismatches.append(field)

        if invalid_fields:
            row_status = "INVALID_TARGET_VALUE"
        elif unknown_fields:
            row_status = "INSUFFICIENT_TARGET_VALUE"
        elif mismatches:
            row_status = "MISMATCH"
        else:
            row_status = "MATCH"

        finding = {
            "order_id": key,
            "status": row_status,
            "mismatched_fields": mismatches,
            "unknown_fields": unknown_fields,
            "invalid_fields": invalid_fields,
        }
        if (
            target_row.get("currency") == reference_row["currency"]
            and valid_field("amount_minor", target_row.get("amount_minor"))
        ):
            delta = target_row["amount_minor"] - reference_row["amount_minor"]
            currency = reference_row["currency"]
            signed_errors[currency] += delta
            absolute_errors[currency] += abs(delta)
            finding["amount_delta_minor"] = delta
            finding["delta_currency"] = currency

        findings.append(finding)

    status_counts = Counter(row["status"] for row in findings)
    comparable = sum(
        1 for row in findings
        if row["status"] in {
            "MATCH", "MISMATCH",
            "INSUFFICIENT_TARGET_VALUE", "INVALID_TARGET_VALUE",
        }
    )
    exact = status_counts["MATCH"]
    total_field_evaluated = sum(
        stats["evaluated"] for stats in field_stats.values()
    )
    total_field_matched = sum(
        stats["matched"] for stats in field_stats.values()
    )
    duplicate_target_groups = {
        key: len(rows)
        for key, rows in target_groups.items()
        if len(rows) > 1
    }

    return {
        "reference_snapshot": ref_id,
        "target_generation": target_id,
        "rule_version": "reconciliation_v1",
        "findings": findings,
        "status_counts": dict(status_counts),
        "invalid_target_key_positions": invalid_target_positions,
        "duplicate_target_groups": duplicate_target_groups,
        "reference_keys": len(ref_groups),
        "target_distinct_valid_keys": len(target_groups),
        "one_to_one_pairs": comparable,
        "exact_rows": exact,
        "coverage_percent": percent(comparable, len(ref_groups)),
        # Tỷ lệ exact trên candidates 1:1, có unknown sẽ giảm exact.
        "exact_pair_percent": percent(exact, comparable),
        "confirmed_reference_percent": percent(exact, len(ref_groups)),
        "field_stats": field_stats,
        "field_agreement_percent": percent(
            total_field_matched, total_field_evaluated
        ),
        "signed_error_by_currency": dict(signed_errors),
        "absolute_error_by_currency": dict(absolute_errors),
        "reference_controls": amount_controls(reference),
        "target_controls": amount_controls(target),
        "gate": (
            "PASS"
            if all(row["status"] == "MATCH" for row in findings)
            and not invalid_target_positions
            else "FAIL"
        ),
    }


def by_status(report, status):
    return {
        row["order_id"]
        for row in report["findings"]
        if row["status"] == status
    }


if __name__ == "__main__":
    base = reconcile(REFERENCE, TARGET)
    assert base["one_to_one_pairs"] == 5
    assert base["exact_rows"] == 2
    assert by_status(base, "MATCH") == {"O100", "O103"}
    assert by_status(base, "MISMATCH") == {"O101", "O102", "O104"}
    assert by_status(base, "MISSING_TARGET") == {"O105"}
    assert by_status(base, "UNEXPECTED_TARGET") == {"O999"}
    assert base["gate"] == "FAIL"
    assert base["reference_controls"] == base["target_controls"]
    assert base["target_controls"]["known_totals"] == {
        "USD": 62000, "EUR": 8000,
    }
    assert base["signed_error_by_currency"]["USD"] == 0
    assert base["absolute_error_by_currency"]["USD"] == 2000
    assert base["field_agreement_percent"] == 80.0
    assert base["exact_pair_percent"] == 40.0

    duplicate_case = TARGET + [copy.deepcopy(TARGET[1])]
    duplicate_report = reconcile(
        REFERENCE, duplicate_case, target_id="T_dup"
    )
    assert duplicate_report["one_to_one_pairs"] == 4
    assert duplicate_report["exact_pair_percent"] == 50.0
    assert by_status(
        duplicate_report, "AMBIGUOUS_TARGET"
    ) == {"O101"}
    assert duplicate_report["target_controls"]["known_totals"]["USD"] == 78000
    assert duplicate_report["gate"] == "FAIL"

    unknown_case = copy.deepcopy(TARGET)
    unknown_case[0]["amount_minor"] = None
    unknown_report = reconcile(
        REFERENCE, unknown_case, target_id="T_unknown"
    )
    assert by_status(
        unknown_report, "INSUFFICIENT_TARGET_VALUE"
    ) == {"O100"}
    assert unknown_report["exact_rows"] == 1
    assert unknown_report["target_controls"][
        "unknown_amount_or_currency_rows"
    ] == 1
    assert unknown_report["gate"] == "FAIL"

    invalid_reference = REFERENCE + [copy.deepcopy(REFERENCE[0])]
    try:
        reconcile(invalid_reference, TARGET)
    except ValueError as error:
        assert str(error) == "REFERENCE_NON_UNIQUE_KEY"
    else:
        raise AssertionError("Invalid reference accepted")

    fixed = reconcile(
        REFERENCE, copy.deepcopy(REFERENCE), target_id="T_fixed"
    )
    assert fixed["gate"] == "PASS"
    assert fixed["one_to_one_pairs"] == 6
    assert fixed["exact_rows"] == 6
    assert fixed["confirmed_reference_percent"] == 100.0

    empty = reconcile([], [], ref_id="R_empty", target_id="T_empty")
    assert empty["coverage_percent"] is None
    assert empty["exact_pair_percent"] is None
    # PASS của empty chỉ là equality của fixture rỗng hợp lệ đã cấp.
    # Nó không tự chứng minh scope này được business cho phép rỗng.
    assert empty["gate"] == "PASS"

    for label, report in [
        ("base", base),
        ("duplicate", duplicate_report),
        ("unknown", unknown_report),
        ("fixed", fixed),
    ]:
        print(label, report["gate"])
        print("status_counts", report["status_counts"])
        print(
            "coverage/exact_pair",
            report["coverage_percent"],
            report["exact_pair_percent"],
        )
        print("findings", report["findings"])
```

### 7.3. Hiểu các metrics của code

`one_to_one_pairs` đo joinability theo key/cardinality, kể cả row có một target field unknown. Field unknown được ghi riêng, không được tính là match; gate exact fail.

`field_agreement_percent` dùng số field values đã đánh giá được làm mẫu số, nên luôn phải đọc cùng unknown/invalid counts. Nếu chỉ công bố tỷ lệ này mà giấu unknown, có thể tạo một tỷ lệ đẹp giả.

Reference validation ném exception trước scoring. Một pipeline thật phải bắt đúng loại lỗi và lưu report status BLOCKED/NOT_EVALUATED cho run, không catch rồi trả PASS.

T_fixed sao chép reference trong test chỉ để chứng minh detector nhận một fixture khớp. Đây không là hướng dẫn sửa production target bằng copy mù mọi reference fields: cần owner-approved correction và lineage.

### 7.4. Những lỗi model cố ý tránh

- Không dùng inner join rồi quên O105/O999.
- Không chọn một row O101 khi duplicate làm key ambiguous.
- Không cộng USD/EUR thành một grand total tiền.
- Không dùng float tolerance khi contract là exact integers.
- Không gọi amount controls bằng nhau là gate pass.
- Không coi missing/null/duplicate là row exact.
- Không chia 0 thành100% khi không có pairs.
- Không chấm target khi reference keys không unique.

Model không chứng minh reference phản ánh thực tế ngoài giả định bài. Nó cũng không kiểm tra incremental deletes/CDC hoặc hiệu năng scan dataset lớn; các trường hợp đó cần contract/implementation bổ sung.


## 8. SQL đối chiếu ở grain khóa trước khi chấm fields

### 8.1. Query PostgreSQL 16 tự chứa

Query chỉ đọc fixture trong CTE, không tạo/sửa bảng. Nó kiểm tra reference, đếm cardinality trước join và giữ keys ở cả hai hướng.

Các rows null-key target được báo riêng thay vì join mọi null thành một identity. Nếu reference invalid, query trả REFERENCE_INVALID thay vì chấm target.

```sql
WITH
reference_rows(order_id, currency, amount_minor, status) AS (
    VALUES
        ('O100'::text, 'USD'::text, 10000::bigint, 'PAID'::text),
        ('O101', 'USD', 15000, 'PAID'),
        ('O102', 'USD', 20000, 'PAID'),
        ('O103', 'EUR', 8000, 'PAID'),
        ('O104', 'USD', 12000, 'REFUNDED'),
        ('O105', 'USD', 5000, 'PAID')
),
target_rows(order_id, currency, amount_minor, status) AS (
    VALUES
        ('O100'::text, 'USD'::text, 10000::bigint, 'PAID'::text),
        ('O101', 'USD', 16000, 'PAID'),
        ('O102', 'USD', 19000, 'PAID'),
        ('O103', 'EUR', 8000, 'PAID'),
        ('O104', 'USD', 12000, 'PAID'),
        ('O999', 'USD', 5000, 'PAID')
),
reference_counts AS (
    SELECT order_id, count(*) AS n
    FROM reference_rows
    WHERE order_id IS NOT NULL AND order_id <> ''
    GROUP BY order_id
),
target_counts AS (
    SELECT order_id, count(*) AS n
    FROM target_rows
    WHERE order_id IS NOT NULL AND order_id <> ''
    GROUP BY order_id
),
reference_issues AS (
    SELECT 'INVALID_REFERENCE_ROW'::text AS reason
    FROM reference_rows
    WHERE order_id IS NULL OR order_id = ''
       OR currency IS NULL OR currency NOT IN ('USD', 'EUR')
       OR amount_minor IS NULL OR amount_minor < 0
       OR status IS NULL OR status NOT IN ('PAID', 'REFUNDED')

    UNION ALL

    SELECT 'NON_UNIQUE_REFERENCE_KEY'
    FROM reference_counts
    WHERE n <> 1
),
reference_gate AS (
    SELECT count(*) AS issue_count
    FROM reference_issues
),
reference_unique AS (
    SELECT r.*
    FROM reference_rows r
    JOIN reference_counts c USING (order_id)
    WHERE c.n = 1
),
target_unique AS (
    SELECT t.*
    FROM target_rows t
    JOIN target_counts c USING (order_id)
    WHERE c.n = 1
),
key_space AS (
    SELECT
        coalesce(r.order_id, t.order_id) AS order_id,
        coalesce(r.n, 0) AS reference_rows,
        coalesce(t.n, 0) AS target_rows
    FROM reference_counts r
    FULL OUTER JOIN target_counts t USING (order_id)
),
paired AS (
    SELECT
        k.*,
        r.currency AS reference_currency,
        t.currency AS target_currency,
        r.amount_minor AS reference_amount_minor,
        t.amount_minor AS target_amount_minor,
        r.status AS reference_status,
        t.status AS target_status
    FROM key_space k
    LEFT JOIN reference_unique r USING (order_id)
    LEFT JOIN target_unique t USING (order_id)
),
classified AS (
    SELECT
        *,
        CASE
            WHEN reference_rows = 0 THEN 'UNEXPECTED_TARGET'
            WHEN target_rows = 0 THEN 'MISSING_TARGET'
            WHEN target_rows <> 1 THEN 'AMBIGUOUS_TARGET'
            WHEN target_currency IS NULL
              OR target_amount_minor IS NULL
              OR target_status IS NULL
                THEN 'INSUFFICIENT_TARGET_VALUE'
            WHEN target_currency NOT IN ('USD', 'EUR')
              OR target_amount_minor < 0
              OR target_status NOT IN ('PAID', 'REFUNDED')
                THEN 'INVALID_TARGET_VALUE'
            WHEN reference_currency IS DISTINCT FROM target_currency
              OR reference_amount_minor IS DISTINCT FROM target_amount_minor
              OR reference_status IS DISTINCT FROM target_status
                THEN 'MISMATCH'
            ELSE 'MATCH'
        END AS issue
    FROM paired
),
findings AS (
    SELECT
        order_id,
        issue,
        reference_rows,
        target_rows,
        reference_currency,
        target_currency,
        reference_amount_minor,
        target_amount_minor,
        reference_status,
        target_status,
        CASE
            WHEN reference_rows = 1 AND target_rows = 1
             AND reference_currency = target_currency
             AND target_amount_minor IS NOT NULL
             AND target_amount_minor >= 0
            THEN target_amount_minor - reference_amount_minor
            ELSE NULL
        END AS amount_delta_minor
    FROM classified
    WHERE (SELECT issue_count FROM reference_gate) = 0

    UNION ALL

    SELECT
        order_id,
        'INVALID_TARGET_KEY',
        0::bigint,
        1::bigint,
        NULL::text,
        currency,
        NULL::bigint,
        amount_minor,
        NULL::text,
        status,
        NULL::bigint
    FROM target_rows
    WHERE (order_id IS NULL OR order_id = '')
      AND (SELECT issue_count FROM reference_gate) = 0

    UNION ALL

    SELECT
        NULL::text,
        'REFERENCE_INVALID',
        issue_count,
        0::bigint,
        NULL::text,
        NULL::text,
        NULL::bigint,
        NULL::bigint,
        NULL::text,
        NULL::text,
        NULL::bigint
    FROM reference_gate
    WHERE issue_count > 0
)
SELECT *
FROM findings
ORDER BY order_id NULLS FIRST, issue;
```

Ở SQL này, một row vừa unknown field vừa mismatch field được xếp primary issue INSUFFICIENT_TARGET_VALUE trước; raw values vẫn có trong report để drill down. Python giữ thêm field-level arrays. Khi triển khai cần thống nhất taxonomy/multiple findings, không chỉ so tên primary status rồi giả mọi chi tiết giống nhau.

### 8.2. Kết quả base cần có

```text
O100 MATCH
O101 MISMATCH          amount_delta_minor=+1000 USD
O102 MISMATCH          amount_delta_minor=−1000 USD
O103 MATCH
O104 MISMATCH          amount_delta_minor=0, status khác
O105 MISSING_TARGET
O999 UNEXPECTED_TARGET
```

O104 có delta 0 nhưng vẫn fail vì status. Missing/unexpected không được gán delta 0 để giả không có ảnh hưởng; chúng không là paired numeric comparisons.

Để xem summary, giữ nguyên các CTE của query và thay final SELECT bằng:

```sql
SELECT
    count(*) FILTER (WHERE issue = 'MATCH') AS exact_rows,
    count(*) FILTER (WHERE issue = 'MISMATCH') AS mismatched_rows,
    count(*) FILTER (WHERE issue = 'MISSING_TARGET') AS missing_target,
    count(*) FILTER (WHERE issue = 'UNEXPECTED_TARGET') AS unexpected_target,
    count(*) FILTER (WHERE issue = 'AMBIGUOUS_TARGET') AS ambiguous_target,
    count(*) FILTER (WHERE issue = 'REFERENCE_INVALID') AS reference_blockers
FROM findings;
```

Expected exact 2, mismatch 3, missing 1, unexpected 1, ambiguous 0, reference_blockers 0. Bản summary này chưa có đủ mọi unknown/invalid counts cho một dashboard production; thêm các categories bắt buộc thay vì che chúng.

### 8.3. Kiểm thử duplicate và reference blocker

Trong target VALUES, thêm row O101/16000/PAID giống row đã có rồi chạy lại như một case độc lập. Query phải cho O101 AMBIGUOUS_TARGET, không tạo hai paired mismatch rows cho cùng key.

Trong reference VALUES, thêm O100 duplicate ở một case độc lập. Query phải trả REFERENCE_INVALID; không được lấy một O100 bất kỳ rồi tiếp tục chấm.

Không thêm các rows của mọi case vào cùng query và gọi đó là fixture base. Mỗi mutation test có report ID/expected riêng.

### 8.4. Chuyển sang Spark SQL hoặc warehouse khác

Không copy PostgreSQL-specific syntax rồi mặc nhiên coi chạy mọi nơi. Spark 3.5.7 có null-safe equality `<=>`; có thể biểu diễn “khác có xét null” bằng NOT(left <=> right), nhưng vẫn giữ unknown/required-value policy trước.

Kiểu numeric, integer overflow, timestamp parsing/timezone, decimal scale và collation có thể khác engine/config. Pin types/rules và đối chiếu fixture trên runtime thực tế.

Full outer key coverage, pre-join cardinality checks và explicit categories là nguyên tắc thiết kế; syntax adapter là phần cần triển khai/kiểm thử riêng.

## 9. Tích hợp với dbt và pipeline DataOps

### 9.1. Một singular data test trả failing rows

Sau khi đã có hai models/views snapshot-pinned và một model findings tương đương query trên, có thể thêm test:

```sql
-- tests/orders_reconciliation_has_no_issues.sql
{{ config(severity='error', error_if='!=0', warn_if='!=0') }}

select *
from {{ ref('orders_reconciliation_findings') }}
where issue <> 'MATCH'
```

Đây là fragment trong project dbt đã có, không là project chạy độc lập. `orders_reconciliation_findings` phải thực sự dùng đúng R_v7/T_g3/scope/rules và trả cả REFERENCE_INVALID blockers.

dbt data tests dùng queries tìm records vi phạm; một test có 0 failing rows pass theo semantics test. Điều đó chỉ hữu ích khi query/scope thực sự được đánh giá đúng. [dbt data tests](https://docs.getdbt.com/docs/build/data-tests).

Nếu model findings không được tạo do reference unavailable, không được biến thành một relation rỗng mặc định rồi test pass. Orchestration/gate phải phân biệt execution error, not evaluated và0 observed violations.

### 9.2. Test unique/not_null không thay reconciliation

Trước test compare, cần tests/prerequisites cho reference/target keys, required fields và scope metadata. Generic uniqueness/null checks bắt lỗi cấu trúc nhưng O101 amount 16000 vẫn hợp lệ kiểu và unique.

Một common failure là chỉ chọn generic tests rồi báo “dbt pass nên values đúng”. Cần required reconciliation test selection và evidence gắn đúng artifacts.

Nếu findings model có 7 rows trong base, test trên trả5 issues: O101,O102,O104,O105,O999. Mismatch row count3 khác failing rows5 vì coverage issues cũng fail gate.

### 9.3. Severity/threshold là policy, không thay số đo

dbt cho phép severity/error_if/warn_if cấu hình hành động theo failure count. [Test severity](https://docs.getdbt.com/reference/resource-configs/severity).

Fixture yêu cầu exact critical fields, nên nonzero issues là error. Đổi severity thành warn không làm amount/status đúng; chỉ đổi phản ứng của pipeline.

Trong production có thể có SLA/tolerance theo domain, nhưng cần báo count/rate/magnitude/coverage và ai phê chuẩn threshold. Không lấy “dưới1% mismatches” làm chung cho mọi trường, mọi population sizes và severity.

Với tests có fail_calc custom, số failures có thể không còn là count rows thông thường; dashboard phải biết đơn vị. Một test pass do threshold 10 không phải0 discrepancies.

### 9.4. Gate yêu cầu đúng evidence

Trước publication:

```text
reference ready/valid
AND target generation committed
AND required tests executed, không missing/skipped
AND report đúng input/reference identities
AND coverage/unknown/membership/value thresholds đạt
AND exceptions được version/owner/expiry rõ
```

Lưu run_results/manifest/report references cùng project/adapter/rule versions. Không chỉ kiểm tra một string PASSED từ run trước.

Chi tiết lỗi/sample rows có thể nhạy cảm. Ghi vào report storage được kiểm soát; orchestrator chỉ giữ status/counts/ref nhỏ theo access policy.

### 9.5. Khắc phục có lineage

Với fixture base, target sửa đúng cần:

```text
O101 amount16000 →15000
O102 amount19000 →20000
O104 PAID →REFUNDED
thêm O105 đúng reference
loại/quarantine O999 theo membership contract
```

Đây là corrections của fixture đã cho reference owner-approved. Trong hệ thật, cần truy nguyên ingestion/mapping/source correction và tác động downstream trước khi sửa.

Tạo target generation mới, chạy lại reconciliation và quality gates rồi cutover theo protocol. Không sửa report bằng tay thành PASS hoặc thay expected totals để che findings.

Nếu source chuẩn được cập nhật hợp lệ, lưu R_v8 cùng reason/effective time; report mới phải nói so với R_v8, không viết lại evidence cũ R_v7 như chưa từng có khác biệt.


## 10. Tolerance, sampling và giới hạn của kết luận

### 10.1. Exact hay approximate phải theo nghĩa field

Fixture amount_minor là integer theo đơn vị 1/100 currency, cùng semantics và không có FX/rounding transform. Exact tolerance 0 là yêu cầu phù hợp của bài.

Một nguồn khác có đo lường sensor hoặc numeric computation gần đúng có thể cần tolerance. Contract có thể chọn rule minh họa:

```text
abs(target − reference)
    <= max(absolute_tolerance,
           relative_tolerance × abs(reference))
```

Đây là một kiểu policy có thể định nghĩa, không là công thức bắt buộc mọi domain. Cần ghi units, boundary, reference 0, null, NaN/Infinity và rounding order. Không dùng tolerance để hợp thức hóa lỗi business key/status/currency.

Nếu amount có decimal semantics, pin precision/scale và rounding trước so. PostgreSQL phân biệt numeric/decimal exact với floating-point inexact; storage cast cũng có thể làm tròn theo scale. [PostgreSQL numeric types](https://www.postgresql.org/docs/16/datatype-numeric.html).

Không cast float thành decimal sau khi sai số/rounding đã xảy ra rồi tuyên bố đã phục hồi giá trị nguồn. Cũng không làm tròn hai phía quá mạnh chỉ để tăng match rate.

### 10.2. Timing tolerance khác numeric tolerance

Một status khác vì reference as-of sau refund còn target as-of trước refund là vấn đề time alignment. Thêm epsilon cho amount không sửa nó.

Có thể định nghĩa pending period cho late arrivals hoặc nguồn chuẩn cập nhật trễ, nhưng cần cutoff/expiry/recheck rules. Records pending vẫn được đếm/report, không xóa khỏi population rồi công bố accuracy 100%.

Một period “mới nhất” thay đổi từng ngày cần pin evaluated_at/reference_snapshot. Người đọc phải biết report hôm qua và hôm nay so hai mốc khác nhau hay thật sự target đã được sửa.

### 10.3. Sampling phù hợp với chi phí, không thay full coverage ngầm

Full reconciliation có thể tốn scan/join lớn hoặc làm nguồn operational quá tải. Có thể dùng reference extracts/snapshots được cấp, partition controls rồi sampling/drill-down có kế hoạch.

Nếu chỉ sample O100/O103 của fixture, cả hai khớp và sample agreement 100%, trong khi base one-to-one row agreement thực là 40% và còn missing/extra. Sample đó không đại diện vì chọn đúng hai rows dễ khớp.

Báo cáo sampling phải nêu:

```text
population và sampling frame
cách chọn sample/risk strata
sample size
fields/periods đã kiểm tra
số không có reference hoặc không so được
kết quả và giới hạn suy rộng
```

Không nói “toàn dataset đúng” từ một sample pass. Muốn ước lượng thống kê cần thiết kế lấy mẫu/giả định/confidence phù hợp, không chỉ chọn vài rows rồi gắn nhãn 95% confidence.

Có thể ưu tiên risk-based strata như amounts lớn, schema/source changes hoặc late corrections. Nhưng một sample có chủ đích không tự trở thành random sample để suy toàn bộ population bằng cùng công thức.

### 10.4. Hash controls và aggregate controls là các lớp phát hiện

Checksums của files/rows có thể giúp phát hiện khác biệt nhanh khi canonicalization ổn định, nhưng cần:

- Cùng fields/ordering/null encoding/types.
- Key/cardinality/membership checks.
- Versioned transformations.
- Drill-down khi mismatch.
- Semantics kiểm tra toàn vẹn khác authority/accuracy.

Hash bytes bằng nhau là bằng chứng representation được hash giống nhau trong giả định phù hợp, không tự chứng minh reference đúng nghiệp vụ. Hash khác cũng chưa nói field nào sai hoặc magnitude bao nhiêu.

Sum/count theo partitions/currencies hữu ích để khoanh vùng; fixture chứng minh chúng có thể pass dù key-level errors tồn tại. Dùng nhiều lớp, đừng thay một điểm mù bằng một nhãn kiểm tra khác không được giải thích.

## 11. Khả năng đối chiếu là một thuộc tính phải thiết kế

### 11.1. Nếu không truy được nguồn chuẩn, không thể xác nhận accuracy

Một target row không còn source key, source position/version hoặc transform lineage có thể đúng tình cờ, nhưng khó đưa ra bằng chứng tái lập.

Nên giữ references phù hợp:

```text
source system/entity key
source snapshot/cut hoặc effective version
ingestion batch/position theo connector
transform/project/rule version
target generation/artifact/snapshot
reconciliation run/report reference
```

Không cần nhét mọi raw payload vào mỗi fact row. Có thể dùng lineage registry/manifest/audit table với retention/access thích hợp, miễn truy nguyên được theo grain cần kiểm tra.

Nếu privacy/security policy không cho lưu raw identifiers ở report phổ biến, dùng tokenized keys/report quyền hạn riêng; vẫn phải có authorized path để adjudicate, không coi masking là xóa nhu cầu trace.

### 11.2. Lưu discrepancy lifecycle

Một issue có thể đi qua:

```text
DETECTED
    → TRIAGED
    → CONFIRMED_SOURCE_OR_TARGET_ERROR
    → FIX_PREPARED
    → RECHECKED
    → RESOLVED

hoặc:
    → APPROVED_PENDING/EXCEPTION có owner và expiry
    → RECHECK_REQUIRED
```

Tên states tùy hệ thống. Điểm quan trọng là exceptions không biến mất khỏi denominator/history một cách âm thầm.

Lưu reason để phân biệt false alarm do scope mismatch với target value thật sai. Nếu reference được sửa, report mới cần version nguồn mới thay vì edit findings cũ thành không từng xảy ra.

### 11.3. Tái lập report cần nhiều hơn SQL text

Report evidence nên có:

| Nhóm | Nội dung |
|---|---|
| Inputs | Reference/target snapshot IDs, interval/as-of, schema |
| Rules | Normalization, key mapping, tolerance, exclusions, rule version |
| Execution | Query/job/invocation ID, engine/adapter/code version, time |
| Results | Row/key/field counts, denominators, unknown/blockers, magnitude theo currency |
| Actions | Gate outcome, issue owner, exception/fix/recheck version |
| Access | Nơi lưu detailed discrepancies và quyền truy cập |

Một SQL query đọc hai bảng mutable không tái lập được chỉ vì text query được lưu. Cần versioned inputs hoặc extract snapshot được giữ theo policy.

Một report summary có aggregate totals nhưng không có key findings/report reference có thể phát hiện khác biệt nhưng khó giải thích. Thiết kế audit path đủ cụ thể cho điều tra.

### 11.4. Giữ tải đối chiếu trong giới hạn

Đối chiếu không nên scan trực tiếp một operational source quá tải mỗi phút. Có thể dùng read replica/extract/CDC snapshot được cấp, chia partition và chạy theo capacity windows.

Ở tầng Spark/SQL, dùng partition pruning, phù hợp types/keys, xử lý skew và materialize evidence theo cardinality. Không broadcast một reference lớn vô hạn hoặc collect discrepancies về driver chỉ để in log.

Orchestrator truyền snapshot/report references và bounded counts. Detailed dataset/findings ở storage/warehouse, không qua XCom. Pool/rate/admission cần bảo vệ nguồn chuẩn cũng như target.

Tối ưu không được đổi semantics âm thầm: sample, filters, approximate aggregations hoặc bỏ partitions phải xuất hiện trong report coverage.

## 12. Các bẫy thường gặp và cách nhận biết

| Bẫy | Dấu hiệu trong fixture/triển khai | Cách sửa thiết kế |
|---|---|---|
| Chỉ kiểm count/sum | T_g3 pass dù có 5 issue keys | Key coverage + field comparison |
| Inner join chấm accuracy | O105/O999 biến mất | Hai hướng key reconciliation |
| Join trước kiểm cardinality | Duplicate nhân rows/cặp | Key counts và ambiguous category |
| Bỏ records khó so | Conditional rate tăng giả | Báo coverage/unknown/blockers |
| So amount khác currency | Numeric delta không có nghĩa | Validate units trước magnitude |
| SQL <> với null | Field missing không được select | Required/null policy và null-safe syntax |
| Ref latest | Retry cho report khác mà không biết vì sao | Pin snapshot/as-of |
| Expected từ chính output | Lỗi chung pass cả hai phía | Authority/independence contract |
| Rule warn bị gọi0 lỗi | Publication pass theo action config | Báo actual failures + severity |
| Reference unavailable trả rỗng | Report0 discrepancies giả | BLOCKED/NOT_EVALUATED |
| Sửa source/target cho khớp tổng | Aggregate pass nhưng identities sai | Owner-approved record repair + recheck |
| Dùng dataset test pass làm truth claim | Không có evidence nghiệp vụ | Nêu phạm vi kết luận có điều kiện |

Một check có thể tốt trong đúng phạm vi nhưng bị diễn giải quá mức. Đánh giá chất lượng cần đọc cả predicate, inputs và denominators, không chỉ tên test hoặc màu status.

Kết quả có ích cho vận hành là “key nào/field nào sai, theo chuẩn nào và cần hành động gì”, cùng mức coverage/uncertainty đủ để người dùng quyết định có công bố dữ liệu hay chưa.


## 13. Bài tập tự làm

Dùng duy nhất R_v7, T_g3 và các biến thể độc lập đã nêu. Giữ nguyên interval/as-of, grain, ba comparison fields và amount_minor theo currency. Không tự quy đổi USD/EUR hoặc thêm records để làm tổng khác.

### Bài 1 — Chọn kết luận đúng phạm vi

Một dashboard báo:

“R_v7 và T_g3 đều 6 rows,6 unique keys, USD 62000 và EUR 8000. Vì vậy target chính xác 100%.”

Chỉ ra điều đã được kiểm tra và điều chưa được chứng minh. Liệt kê các key-level issues trong fixture. Vì sao cả schema, uniqueness và aggregate tests đều có thể pass mà row accuracy thấp?

### Bài 2 — Grain, scope và authority

Viết reconciliation contract ngắn cho fixture gồm key/grain, fields, interval/as-of, reference/target versions, units, null/tolerance và authority assumption.

Nếu reference được lấy bằng một view từ chính T_g3 hoặc được đọc từ latest thay vì R_v7, kết luận bị yếu đi như thế nào? Cùng order_date có đủ pin nội dung nguồn không?

### Bài 3 — Mẫu số và field agreement

Tính:

1. One-to-one coverage trên reference.
2. Exact row agreement trên các cặp1:1.
3. Reference keys được xác nhận exact.
4. Field agreement trên 15 comparisons của base.
5. Missing/unexpected counts.

Tại sao không ghép các số này thành một tỷ lệ chung không giải thích? Nếu không có cặp nào để so, nên trả rate 100% hay N/A?

### Bài 4 — Signed errors và control totals

Tính amount deltas của O101/O102, signed sum và absolute sum theo USD. Nêu vì sao tổng USD vẫn khớp và vì sao không cộng EUR 8000 để tạo một grand total tiền.

Sau khi nhóm currency/status, bucket nào lệch? Bucket pass có chứng minh O105/O999 hoặc O101/O102 đúng không?

### Bài 5 — Duplicate và null biến thể độc lập

Với T_dup = T_g3 cộng một bản O101 giống hệt:

- Raw rows, distinct keys và USD total là bao nhiêu?
- Key O101 được so value trực tiếp hay ambiguous?
- One-to-one pairs, exact rows, conditional agreement và coverage là bao nhiêu?
- Vì sao tỷ lệ conditional tăng không có nghĩa target tốt hơn?

Trong T_unknown riêng, amount O100=null. Cần phân loại thế nào? Điều kiện SQL target.amount<>reference.amount có luôn bắt được không? Hai null bằng nhau theo null-safe comparison có chứng minh value nghiệp vụ chính xác không?

### Bài 6 — Đọc SQL và dbt gate

Giải thích vì sao SQL đếm cardinality trước khi join, giữ cả hai hướng keys và dùng reference gate.

Với base, dbt singular test `issue <> 'MATCH'` trả bao nhiêu failing rows? Vì sao không chỉ3? Nếu reference duplicate hoặc unavailable, có được trả một relation rỗng rồi test pass không?

Đổi severity warn hoặc error_if thành threshold cao có sửa dữ liệu không?

### Bài 7 — Sửa dữ liệu và kiểm tra lại

Lập correction plan cho T_g3 dựa trên reference owner-approved trong bài. Giữ report cũ, tạo target generation mới và chọn checks cần chạy trước cutover.

Nếu owner cập nhật nguồn chuẩn thành R_v8, vì sao không sửa report R_v7 cũ như thể discrepancy chưa từng có? Nếu lỗi chỉ do as-of mismatch hợp lệ, cần sửa lớp nào trước?

### Bài 8 — Evidence và giới hạn sampling

Một analyst chỉ sample O100/O103, cả hai pass rồi kết luận dataset accuracy 100%.

Nêu kết luận nào được sample chứng minh, giới hạn suy rộng và thông tin cần báo thêm. Thiết kế một report evidence đủ cho người khác tái lập đối chiếu và điều tra key errors.

Chọn ba failure-injection tests cần giữ để ngăn false PASS khi đưa query/model vào pipeline Spark/dbt/orchestrator.

## 14. Tự đối chiếu

### Đáp án 1

Count/key uniqueness và tổng amount theo currency khớp trong scope đã xét. Chúng không chứng minh key membership hoặc từng field đúng.

Findings:

```text
O100 MATCH
O101 amount +1000 USD minor units
O102 amount −1000 USD minor units
O103 MATCH
O104 status sai
O105 MISSING_TARGET
O999 UNEXPECTED_TARGET
```

O101/O102 bù tổng 0; O105 thiếu 5000 được O999 ngoài nguồn thay5000; status O104 đổi nhưng amount không đổi. Các rows vẫn đúng type, status nằm trong allowed set và target keys unique.

Vì vậy exact row agreement trên các cặp1:1 chỉ 2/5=40%, và gate exact của fixture FAIL. Không có bằng chứng100% chính xác.

### Đáp án 2

Contract:

```text
grain: một current row/order_id, một tenant giả lập
key: order_id, required/unique
fields: currency, amount_minor, status
interval: [2026-01-01T00:00:00Z, 2026-01-02T00:00:00Z)
as_of: 2026-01-02T02:00:00Z
reference: R_v7
target: T_g3
amount: integer minor units =1/100 currency unit trên row
currency: USD/EUR riêng, không FX
amount meaning: order gross value dương, không net refund revenue
comparison: exact, tolerance0
required values: không unknown/null trong reference/base
authority: owner đã xác nhận R_v7 cho fields/scope này theo giả định bài
```

Reference view từ chính target có thể lặp cùng lỗi, nên agreement không là kiểm tra độc lập thích hợp. Latest có thể đổi nội dung giữa execution/retry; không tái lập được kết luận as-of nếu không pin version.

Order_date xác định một filter/partition, không tự freeze current record status/corrections. Cần snapshot/as-of/semantic alignment.

### Đáp án 3

```text
reference keys6
target keys6
one-to-one pairs5
exact rows2
mismatched rows3
missing1
unexpected1

coverage =5/6 ≈83,33%
exact paired rows =2/5 =40%
confirmed reference keys =2/6 ≈33,33%

field matches =12
evaluated fields =5×3 =15
field agreement =12/15 =80%
```

Mẫu số/đơn vị khác nhau: keys reference, paired rows và field comparisons. Không gộp thành một score không giải thích.

2/6 chưa tính extra target O999 vào mẫu số, nên cần unexpected count riêng. 80% có thể cao hơn40% vì một row sai một field vẫn có hai field đúng.

Không có pairs thì conditional agreement N/A/NOT_EVALUATED với count 0. Không chia 0 hoặc gán 100%. Empty scope hợp lệ vẫn cần business policy; reference unavailable không phải empty hợp lệ.

### Đáp án 4

```text
O101:16000−15000=+1000 USD minor units
O102:19000−20000=−1000 USD minor units
signed sum=0
absolute sum=2000 USD minor units
```

Signed 0 không nghĩa0 errors. Amounts của O104 không đổi, O105/O999 cùng 5000 nên totals USD 62000 vẫn khớp.

EUR 8000 thuộc đơn vị/currency khác; không cộng trực tiếp với USD 62000 thành một khoản tiền 70000 có nghĩa. Không có FX contract trong fixture.

USD/PAID: reference50000, target62000, lệch+12000.
USD/REFUNDED: reference12000, target0, lệch−12000.
EUR/PAID:8000 cả hai.

Bucket detail phát hiện status effect nhưng các errors O101/O102 và O105/O999 vẫn có thể bù nhau trong PAID. Cần key/field checks để giải thích toàn bộ.

### Đáp án 5

T_dup có 7 raw rows,6 distinct keys và USD 78000. EUR vẫn8000. O101 có 2 target rows nên AMBIGUOUS_TARGET theo one-row/order contract, không chọn một row ngẫu nhiên.

Các pairs1:1 còn O100/O102/O103/O104:4 pairs; exact O100/O103:2 rows. Conditional agreement 2/4=50%; coverage 4/6≈66,67%.

Tỷ lệ conditional tăng vì O101 rời tập paired, không vì lỗi được sửa. Coverage giảm và ambiguous key phải báo/gate FAIL. Không cộng metrics T_dup vào base.

T_unknown amount O100=null là INSUFFICIENT_TARGET_VALUE theo model, đồng thời vi phạm required value. SQL <> trả UNKNOWN khi một phía null và có thể không select row trong WHERE; cần null/required policy rõ.

Null-safe equality cho hai null chỉ khớp representation. Nó không chứng minh business amount đã được biết và đúng. Hai unknowns không trở thành hai giá trị được xác nhận.

### Đáp án 6

Pre-join counts bảo vệ grain và tránh many-to-many row multiplication. Hai hướng key coverage giữ O105/O999 thay vì biến chúng khỏi inner join. Reference gate chặn scoring khi chuẩn chưa hợp lệ.

Base test trả5 issue rows: O101,O102,O104,O105,O999. Ba là value-mismatch rows; hai còn lại là membership/coverage errors.

Reference duplicate phải BLOCKED/REFERENCE_INVALID hoặc report tương đương; unavailable là execution/readiness blocker. Không trả rỗng để tạo0 failing rows giả.

Severity/threshold chỉ đổi phản ứng/status của test. Warn vẫn có discrepancies; threshold cao không làm field values hoặc coverage đúng. Report actual counts/magnitudes/denominators phải còn nguyên.

### Đáp án 7

Fixture-approved fixes:

```text
O101 amount15000
O102 amount20000
O104 statusREFUNDED
thêm O105 USD5000 PAID
loại/quarantine O999 theo membership contract
```

Giữ report/evidence T_g3, tạo T_fixed hoặc generation mới theo output protocol. Kiểm tra keys/cardinality/required values, scope/snapshot, full coverage, exact fields, totals theo currency/status và gate/report identity rồi mới cutover.

T_fixed expected6 pairs,6 exact rows, không missing/extra/ambiguous/unknown và totals USD 62000/EUR 8000. Đó là equality trong fixture authority assumption, không là lời hứa thực tế tuyệt đối.

R_v8 là một chuẩn/version mới. Lưu reason/effective time và tạo report mới so đúng R_v8; không viết lại lịch sử R_v7 để xóa bằng chứng thay đổi.

Nếu as-of khác hợp lệ, sửa time alignment/request/snapshot hoặc pending policy trước khi gọi mismatch là transform error. Không dùng numeric tolerance để che status/time semantics.

### Đáp án 8

Sample chỉ chứng minh O100/O103 khớp ba fields với R_v7 trong scope đã chọn. Nó không đại diện các keys khác: base đã có ba value mismatches cùng missing/extra.

Báo sampling frame, selection method, size, fields/period, unknown/exclusions và giới hạn suy rộng. Sample có chủ đích không tự có một mức confidence cho toàn dataset. Không công bố dataset100% từ 2 selected rows.

Evidence tái lập cần R_v7/T_g3 snapshot identities, interval/as-of/grain/key/units, normalization/tolerance/rule versions, engine/code/query/job IDs, row/key/field metrics với denominators, detailed findings ref và gate/owner/recheck history.

Ba tests quan trọng có thể là:

1. Reference duplicate/unavailable: pipeline BLOCKED/NOT_EVALUATED, không false PASS.
2. Tổng/count khớp nhưng record errors như base: gate vẫn FAIL với đủ 5 issues.
3. Target duplicate/null/missing/extra: cardinality/null/two-sided checks giữ findings và coverage, không bị inner join hoặc SQL UNKNOWN làm mất.

Có thể thêm stale snapshot/report identity và currency mismatch tests khi mở rộng. Unit model/SQL fixture tests chưa thay integration check với actual snapshots, adapter và publication gate.
