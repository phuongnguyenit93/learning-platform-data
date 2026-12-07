# Đánh giá sai dương, bỏ sót và phạm vi ảnh hưởng trước khi áp dụng

## 1. Vì sao không nên bật ngay một quy tắc SAST mới?

Một nhóm phát triển muốn chặn mọi trường hợp SQL injection bằng Semgrep hoặc CodeQL. Họ thêm quy tắc mới vào pipeline và lập tức đánh dấu mọi cảnh báo là lỗi chặn merge. Kết quả: hàng trăm phát hiện xuất hiện trong code kiểm thử, các lời gọi SQL đã tham số hóa và những hàm dùng wrapper nội bộ. Các pull request không liên quan bị chặn, reviewer phải xử lý một lượng lớn cảnh báo chưa xác minh, trong khi một vài đường dữ liệu nguy hiểm qua helper tùy biến vẫn không được nhận diện.

Vấn đề không nằm ở việc “SAST không hữu ích”. Vấn đề là **một quy tắc bảo mật cũng là một sản phẩm kỹ thuật cần thử nghiệm, đo chất lượng, kiểm soát phạm vi và triển khai có trách nhiệm**.

Trong chương **Quy tắc SAST** của module **DEVSECOPS_SAST_DAST**, bài này hướng dẫn đánh giá quy tắc trước khi áp dụng đại trà. Module tập trung phân biệt SAST (phân tích mã nguồn) và DAST (kiểm thử ứng dụng đang chạy), đọc/xác minh kết quả, xử lý cảnh báo sai và đưa **Semgrep, CodeQL, OWASP ZAP** vào CI/CD. Bài học đi sâu vào cách trả lời ba câu hỏi:

1. **Quy tắc có báo sai không?** Một finding được công cụ đưa ra có thực sự phản ánh mẫu code rủi ro mà quy tắc tuyên bố tìm kiếm?
2. **Quy tắc có bỏ sót không?** Những trường hợp đã biết là không an toàn có được phát hiện trong phạm vi hỗ trợ không?
3. **Nếu bật quy tắc, ai và phần mã nào bị ảnh hưởng?** Bao nhiêu repository, file, module, chủ sở hữu, cảnh báo lịch sử, thời gian CI và quyết định release sẽ thay đổi?

Mục tiêu không nhất thiết là đạt “0 sai dương và 0 bỏ sót” — điều đó hiếm có thể chứng minh cho mọi chương trình. Mục tiêu là **đo lường rủi ro và giới hạn đã biết**, xây dựng cơ chế xác minh, rồi chọn cách triển khai tương xứng với giá trị của quy tắc.

### Sau bài này, người học có thể

- Phân biệt **true positive (TP)**, **false positive (FP)**, **false negative (FN)** và **true negative (TN)** theo một chính sách phát hiện cụ thể.
- Thiết kế tập kiểm thử có cả code nguy hiểm, code an toàn và biến thể khó.
- Tính và diễn giải **precision**, **recall**, tỷ lệ sai dương và giới hạn của các chỉ số khi bộ mẫu chưa đại diện.
- Đọc trace source–sink, xác minh sanitizer, phân biệt báo động sai với trường hợp chưa đủ dữ liệu.
- Đo phạm vi ảnh hưởng đối với mã nguồn, nhiều repository, CI/CD, quyền sở hữu và quy trình triage.
- Đề xuất cách chạy thử ở chế độ quan sát, so sánh baseline, triển khai theo giai đoạn và theo dõi chất lượng sau áp dụng.

## 2. Định nghĩa “đúng” phải bắt đầu bằng mục tiêu của quy tắc

Trước khi đo FP/FN, phải mô tả chính xác **mẫu hành vi quy tắc cần phát hiện**. Ví dụ:

> “Phát hiện đường đi dữ liệu từ đầu vào HTTP tới phần **câu lệnh SQL được xây dựng động**, khi chưa có cơ chế tách dữ liệu khỏi cấu trúc truy vấn phù hợp.”

Mô tả này rõ hơn “tìm SQL injection”, bởi nó xác định:

- **Source:** đầu vào HTTP do client có thể chi phối, như query/body/header.
- **Sink:** phần chuỗi SQL động được truyền tới driver/ORM API.
- **Tình huống nguy hiểm:** input được ghép vào cú pháp truy vấn.
- **Điều kiện an toàn cần xem xét:** bind parameter cho giá trị, hoặc allowlist hữu hạn cho định danh SQL động.
- **Phạm vi:** ngôn ngữ, framework, thư viện database và ranh giới phân tích giữa các hàm/file.

Quy tắc tìm **mẫu nguy cơ** không nhất thiết chứng minh được ứng dụng có thể bị khai thác trong môi trường triển khai. Ngược lại, một endpoint không tạo finding có thể vẫn tồn tại lỗi nếu quy tắc thiếu source, sink hoặc model phù hợp.

### 2.1. Đơn vị đánh giá phải nhất quán

Ta có thể đánh giá theo:

| Đơn vị | Ví dụ | Điểm cần chú ý |
|---|---|---|
**Vị trí code** | Một dòng gọi `execute()` | Một vị trí có thể có nhiều đường dữ liệu. |
**Đường source → sink** | Request → helper → câu SQL | Nhiều trace tới cùng sink có thể là một nguyên nhân gốc. |
**Finding do tool phát ra** | Một alert với rule ID + location | Tool có thể gộp/tách hoặc đổi location sau nâng phiên bản. |
**Vấn đề có thể sửa** | Một cách xây query không an toàn được dùng ở ba nơi | Tốt cho quản lý công việc và định lượng ảnh hưởng. |
**File/repository** | Module có ít nhất một finding | Dễ đo độ phủ nhưng không trực tiếp đo chính xác từng finding. |

Khi đo precision và recall, không được âm thầm chuyển từ “số alert” sang “số lỗ hổng” hoặc “số file”. Cần chọn một đơn vị và quy tắc **khử trùng lặp** trước khi đếm.

## 3. Ma trận sai dương, bỏ sót và phát hiện đúng

Với một bộ tình huống đã có nhãn đúng/sai theo chính sách:

| Thực tế \ Kết quả quy tắc | Công cụ cảnh báo | Công cụ không cảnh báo |
|---|---|---|
Có mẫu rủi ro thuộc phạm vi | **TP — True Positive** | **FN — False Negative** |
Không có mẫu rủi ro thuộc phạm vi | **FP — False Positive** | **TN — True Negative** |

**TP:** Quy tắc chỉ ra một đường input thực sự được ghép vào câu SQL động chưa được bảo vệ theo ngữ cảnh.

**FP:** Quy tắc cảnh báo đoạn code an toàn đã truyền SQL cố định và bind dữ liệu bằng parameter, hoặc trường hợp được chứng minh không khớp chính sách phát hiện.

**FN:** Một mẫu code nguy hiểm đã biết đi qua wrapper nội bộ nhưng quy tắc không nhận thấy source/sink nên không báo.

**TN:** Một trường hợp an toàn được kiểm thử và quy tắc không cảnh báo.

> **Điểm then chốt:** chỉ khi có *ground truth* (nhãn tham chiếu được đánh giá độc lập) mới có thể phân loại TP/FP/FN/TN. Không được coi mọi dòng không có cảnh báo trong repository là TN, hoặc mọi cảnh báo chưa xử lý là TP.

### 3.1. Kết quả chưa biết không nên bị ép thành FP hay TN

Khi đánh giá thực tế, cần thêm trạng thái vận hành:

- **Needs review:** chưa có đủ bằng chứng về cấu trúc truy vấn, dữ liệu đầu vào hoặc khả năng chạy.
- **Out of scope:** đoạn code không nằm trong chính sách đánh giá đã công bố; vẫn có thể là rủi ro cần một quy tắc khác.
- **Not scanned:** file không được parser nhận, bị ignore, vượt giới hạn, lỗi extractor hoặc chưa thuộc phạm vi scan.
- **Duplicate:** nhiều alert cùng một nguyên nhân gốc; áp dụng quy tắc dedup đã định nghĩa.

Không đưa các trạng thái trên vào mẫu số của precision/recall như thể đã có kết luận đúng/sai. Ghi chúng riêng trong báo cáo coverage và triage.

## 4. Ví dụ xuyên suốt: quy tắc phát hiện SQL động từ HTTP

Trong ví dụ Python/Flask sau, giả sử ứng dụng dùng SQLite, không xét đầy đủ phần xác thực và khởi tạo kết nối.

### 4.1. Trường hợp cần báo (positive)

```python
from flask import request

def lookup_unsafe(db):
    name = request.args.get("name", "")
    sql = f"SELECT id FROM users WHERE name = '{name}'"
    return db.execute(sql).fetchall()
```

`name` đến từ HTTP request, được nội suy vào **cấu trúc câu SQL**; đây là đường code có nguy cơ SQL injection. Một quy tắc phù hợp nên phát hiện sự phụ thuộc giữa đầu vào và chuỗi query.

### 4.2. Trường hợp không nên báo (negative)

```python
def lookup_safe(db):
    name = request.args.get("name", "")
    return db.execute(
        "SELECT id FROM users WHERE name = ?",
        (name,),
    ).fetchall()
```

Trong API SQLite, `?` là placeholder cho giá trị. Dữ liệu được bind thay vì trở thành cú pháp SQL. Quy tắc chỉ xét **đối số câu truy vấn** của `execute` nên không đánh đồng tham số `name` với chuỗi SQL nguy hiểm.

### 4.3. Trường hợp khó: có phép biến đổi nhưng chưa an toàn

```python
def normalize_name(raw):
    return raw.strip().lower()

def build_query(name):
    return "SELECT id FROM users WHERE name = '" + name + "'"

def lookup_via_helpers(db):
    raw = request.args.get("name", "")
    normalized = normalize_name(raw)
    return db.execute(build_query(normalized)).fetchall()
```

Một rule chỉ tìm `request.args.get(...)` và `execute(...)` trên cùng dòng có thể **FN**; phân tích taint liên hàm có thể cải thiện nhưng phụ thuộc engine, mode, phiên bản và thư viện. `strip()`/`lower()` không phải sanitizer cho SQL injection.

### 4.4. Trường hợp khó: allowlist hợp lệ

```python
ALLOWED_COLUMNS = {"name": "display_name", "created": "created_at"}

def list_users(db):
    requested = request.args.get("sort", "created")
    column = ALLOWED_COLUMNS.get(requested, "created_at")
    return db.execute(
        f"SELECT id FROM users ORDER BY {column}"
    ).fetchall()
```

Ví dụ này **chỉ chọn hằng định danh SQL do server sở hữu** từ allowlist, không đưa raw input vào tên cột. Một rule thô đánh dấu mọi f-string SQL là rủi ro có thể báo FP đối với chính sách đã định nghĩa. Tuy nhiên, phải xem allowlist có thực sự chỉ gồm giá trị cố định, không có nhánh khác hoặc dữ liệu có thể sửa ngoài ý muốn.

**Bài học:** hai đoạn code trông giống cú pháp có thể khác bản chất; công cụ và người review phải đánh giá **đường dữ liệu và ngữ cảnh API**, không chỉ ký tự `f` hay tên hàm.

## 5. Xây bộ kiểm thử quy tắc trước khi triển khai

Một quy tắc nên được kiểm tra bằng cả **bộ ví dụ có chủ đích (golden corpus)** và **mẫu code đại diện từ các repository thực**. Chỉ dùng một ví dụ dương tính đơn giản có thể khiến rule trông hoàn hảo nhưng bỏ sót hầu hết biến thể production.

### 5.1. Những chiều biến thiên cần đưa vào corpus

| Chiều kiểm thử | Trường hợp dương tính | Trường hợp âm tính hoặc cần phân loại |
|---|---|---|
Đường vào dữ liệu | `request.args`, JSON body, path parameter, wrapper nội bộ | Giá trị server tự tạo, hằng số. |
Biểu thức | Nối chuỗi, f-string, format, helper tạo query | SQL cố định và bind parameter. |
Đường đi | Source/sink cùng hàm, nhiều hàm/file, truy cập field/container | Hàm trả hằng hoặc ngăn taint thật sự. |
Driver/ORM | `execute()` với SQL động, raw query thiếu parameter | ORM builder dùng tham số hóa đúng. |
Nhánh chương trình | Nhánh có đường SQL động có thể chạy | Nhánh bất khả thi theo điều kiện được chứng minh. |
Sanitizer/validator | `strip()`, `lower()`, lọc ký tự thủ công không đủ | Allowlist định danh chặt hoặc API bind dữ liệu. |
Mã sinh, test, vendor | Đường code chạy thực tế dù nằm ngoài `src` | Fixture cố ý không an toàn nhưng không đi vào runtime; vẫn cần policy riêng. |
Khả năng parser | Alias, import khác tên, decorators, framework version | Tệp không được hỗ trợ/không parse phải đánh dấu thiếu coverage. |

Không cần tạo mọi tổ hợp theo cấp số nhân. Hãy chọn **ca biên, ca phổ biến và ca rủi ro cao** theo codebase đang triển khai.

### 5.2. Gán nhãn độc lập và ghi bằng chứng

Đối với từng testcase, nên có:

- ID, ngôn ngữ/framework/phiên bản thư viện, repository/path hoặc đoạn code minh họa.
- Mẫu rủi ro mong đợi theo **mục tiêu rule**.
- Nhãn `vulnerable`/`safe` hoặc `needs_review` với lý do.
- Điều kiện và giả định: dữ liệu nguồn, đặc điểm sink, sanitizer, nhánh có thể chạy.
- Người review và ngày quyết định; điểm chưa chắc chắn hoặc bất đồng chuyên môn.
- Kết quả scan từng phiên bản rule/engine để so sánh hồi quy.

Với ca khó, hai reviewer độc lập hoặc một reviewer và người phụ trách hệ thống cần thống nhất nhãn. Nếu tranh luận nằm ở **định nghĩa quy tắc**, hãy sửa đặc tả trước khi “chỉnh rule để qua test”. Tránh gán nhãn theo kết quả của chính scanner đang được đánh giá, vì như vậy không còn phép kiểm tra độc lập.

### 5.3. Tách tập phát triển và tập đánh giá

Nếu cứ chỉnh rule để đạt 100% trên đúng 10 ví dụ dùng khi phát triển, ta có thể đang **overfit**. Nên có:

1. **Development set:** ví dụ dùng để viết rule, sửa source/sink, barrier.
2. **Validation set:** biến thể độc lập để chọn phiên bản triển khai.
3. **Regression set:** ca lỗi từng được phát hiện/bỏ sót, bảo đảm lần nâng cấp sau không tái diễn.
4. **Pilot sample:** code thật tại các repository đại diện để đo nhiễu và tác động vận hành.

Với corpus nhỏ, hãy coi kết quả là tín hiệu định hướng, không phải bằng chứng tổng quát rằng quy tắc sẽ đạt cùng tỷ lệ trên mọi dự án.

## 6. Đo precision, recall và các tỷ lệ quan trọng

### 6.1. Công thức

Giả sử các nhãn đã được xác minh trên một tập testcase có đơn vị đếm nhất quán:

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

\[
\mathrm{False\ Positive\ Rate}=\frac{FP}{FP+TN}
\]

\[
\mathrm{False\ Negative\ Rate}=\frac{FN}{TP+FN}=1-\mathrm{Recall}
\]

**Precision** trả lời: *Trong các cảnh báo có thể phân loại, bao nhiêu cảnh báo đúng theo chính sách?* Nó ảnh hưởng trực tiếp số lần triage và niềm tin của developer.

**Recall** trả lời: *Trong các trường hợp rủi ro thuộc phạm vi đã có nhãn, quy tắc phát hiện được bao nhiêu?* Nó liên quan nguy cơ bỏ sót, nhưng **không cho biết tất cả lỗ hổng chưa biết trong sản phẩm**.

**False positive rate (FPR)** dùng mẫu số là **toàn bộ trường hợp thực sự âm tính** đã kiểm tra, khác với `1 - precision`. Đừng trộn FPR với tỷ lệ alert bị reviewer đóng là false positive.

### 6.2. Ví dụ tính toán minh họa

Một corpus thử nghiệm gồm 100 trường hợp **được gán nhãn độc lập**, phân bố:

| Nhãn đánh giá | Số trường hợp |
|---|---:|
TP — Báo đúng | 24 |
FP — Báo sai | 8 |
FN — Bỏ sót trường hợp rủi ro | 6 |
TN — Không báo đúng ở trường hợp an toàn | 62 |
**Tổng** | **100** |

Suy ra:

- **Precision:** `24 / (24 + 8) = 75%`.
- **Recall:** `24 / (24 + 6) = 80%`.
- **FPR:** `8 / (8 + 62) ≈ 11,4%`.
- **FNR:** `6 / (24 + 6) = 20%`.

Những số này chỉ minh họa. Nếu corpus **cố tình lấy nhiều case nguy hiểm hơn tỷ lệ thực tế** thì precision của lần quét production có thể thấp hơn nhiều. Recall của corpus cũng dễ bị cao giả tạo nếu bộ mẫu chỉ chứa những cú pháp rule đã được tối ưu.

### 6.3. Khi nào không tính được tỷ lệ?

Nếu chưa có mẫu dương tính được xác minh, không thể đánh giá recall vì mẫu số `TP + FN = 0`. Nếu rule không phát cảnh báo nào, precision `TP / (TP + FP)` có mẫu số bằng 0. Đừng tự báo 100% hoặc 0% trong hai tình huống đó: hãy ghi **không xác định trên tập mẫu hiện tại**.

Trong một repository lớn, hầu hết code không được gán nhãn theo mọi lỗ hổng có thể có. Do đó, thường **không thể biết tổng FN/TN của codebase chỉ từ kết quả SAST**. Để ước lượng, phải có phương pháp sampling, review hoặc bộ ca đã có ground truth; nêu rõ giới hạn suy rộng.

### 6.4. Bổ sung chỉ số có ý nghĩa vận hành

| Chỉ số | Cách đo | Vì sao hữu ích |
|---|---|---|
Alert mới mỗi PR | Số finding mới sau dedup so với baseline | Dự báo lượng việc review khi bật merge gate. |
Phút triage mỗi alert | Thời gian reviewer kiểm tra finding và evidence | Đo chi phí thực tế, không chỉ số lượng alerts. |
Tỷ lệ finding có đường đi giải thích được | Số finding có source/sink/path đủ đọc trên tổng finding | Giúp người sửa hiểu nguyên nhân và xác minh nhanh. |
Tỷ lệ suppressed/waived | Ngoại lệ có owner và lý do trên tổng finding | Phát hiện rule bị tắt ngầm hoặc suppression tích lũy. |
Mức bao phủ file/ngôn ngữ | Số file/module được phân tích theo inventory | Phát hiện vùng mù khi parser/extractor không chạy. |
Thời gian CI tăng | Chênh lệch runtime, CPU/RAM và lỗi job so với baseline | Đảm bảo quy tắc không phá vỡ quy trình phát triển. |
Lỗi lặp lại sau khắc phục | Ca regression tái xuất hiện | Đo khả năng giữ chất lượng dài hạn. |

Chỉ số tăng/giảm phải được diễn giải theo thay đổi rule, tập file được scan, phiên bản engine và số PR. Nhiều alert hơn không tự đồng nghĩa môi trường kém an toàn hơn.

## 7. Vì sao một quy tắc có thể báo sai?

### 7.1. Mô hình source–sink quá rộng

Rule đánh dấu toàn bộ đối số `db.execute(...)` là nguy hiểm có thể coi giá trị **được bind riêng** là dữ liệu đi vào câu SQL. Rule chính xác hơn cần phân biệt đối số truy vấn và đối số tham số.

### 7.2. Không nhận diện được sanitizer phù hợp

Một validator chỉ cho phép chọn tên cột từ hai hằng do server định nghĩa có thể an toàn cho trường `ORDER BY`. Nếu rule không hiểu allowlist, nó có thể báo rằng f-string chứa dữ liệu HTTP. Nhưng **không phải mọi validator đều an toàn**: `strip()`, lọc vài ký tự hoặc HTML escaping không tự thay thế parameterized SQL.

### 7.3. Đường đi tĩnh không tới được trong cấu hình triển khai

SAST phân tích những đường đi **có thể xảy ra theo mô hình**. Một nhánh cũ không còn được router gọi hoặc một feature flag đã vô hiệu hóa có thể khiến finding ít khả năng bị khai thác tại môi trường cụ thể. Tuy nhiên, hãy kiểm tra code có thể được kích hoạt ở môi trường/phiên bản khác không trước khi gán FP.

### 7.4. Fixture và test code có chủ đích

Testcase có SQL không an toàn để kiểm thử scanner có thể báo đúng về **mẫu cú pháp** nhưng không phải đường thực thi production. Đây có thể là finding **ngoài phạm vi chính sách release**, không nhất thiết là FP của rule theo đặc tả ban đầu. Cần tách kết quả test fixture khỏi source thực thi thay vì sửa nhãn tùy tiện.

### 7.5. Metadata và loại tài nguyên không chính xác

Một rule gắn mức độ `ERROR` cho mọi lời gọi API nhạy cảm, không xét input và điều kiện, có thể tạo nhiều cảnh báo ưu tiên cao nhưng không có đường khai thác thực tế. Lỗi có thể nằm ở **severity, phạm vi áp dụng hoặc cách trình bày finding**, chứ không hoàn toàn ở pattern nhận diện.

## 8. Vì sao quy tắc bỏ sót?

| Nguyên nhân | Minh họa | Cách đánh giá/cải thiện |
|---|---|---|
Thiếu source | Rule nhận `request.args` nhưng không nhận wrapper `get_request_param()`. | Thêm ca dương tính và source model phù hợp. |
Thiếu sink | Chỉ kiểm tra `sqlite3.execute`, bỏ ORM/raw query API khác. | Kiểm kê các API được dự án dùng, mở rộng sink có chọn lọc. |
Lan truyền bị đứt | Input qua helper, field đối tượng, callback hoặc nhiều file. | Kiểm tra khả năng liên hàm của engine/query và thêm model. |
Đánh dấu sanitizer quá rộng | Rule coi mọi `clean_input()` là an toàn dù chỉ `strip()`. | Đánh giá barrier theo ngữ cảnh; tránh sanitizer không được kiểm chứng. |
Phạm vi quét thiếu | Bỏ `packages/common`, generated code, worker hoặc script. | Đối chiếu source inventory và log ignored/skipped. |
Không hỗ trợ ngôn ngữ/framework | Parser lỗi, query pack không có model cho thư viện. | Kiểm tra coverage và cập nhật query/model hoặc phương pháp bổ sung. |
Rule chỉ so khớp cú pháp đơn giản | SQL ghép qua nhiều thao tác không cùng một pattern. | Cân nhắc taint mode hoặc query luồng dữ liệu. |
Biến đổi/thi hành động | Reflection, dynamic dispatch, lưu DB rồi đọc ở service khác. | Kết hợp review, kiểm thử tích hợp, DAST với phạm vi được cấp phép. |
Suppression/ignore quá rộng | Toàn bộ thư mục hoặc rule bị tắt trong CI. | Kiểm toán ngoại lệ, log cơ chế lọc, giới hạn thời hạn. |

**Một lỗi không bị quy tắc tìm thấy có thể do nhiều nguyên nhân cùng lúc.** Đừng chỉ tăng số pattern mà bỏ qua nguồn dữ liệu và phạm vi phân tích.

### 8.1. FN nguy hiểm nhất là FN không đo được

Một bộ mẫu chỉ gồm `db.execute(f"...")` sẽ làm một rule regex rất hẹp trông hiệu quả. Nhưng nếu codebase thực tế dùng wrapper `repository.run_sql(query)` và dữ liệu đến từ queue, rule không hề nhìn đúng chương trình cần bảo vệ.

Để tránh điều này, hãy khảo sát **code thật** và bảo đảm corpus phản ánh:

- Framework/API được dùng ở những service quan trọng.
- Các wrapper nội bộ và nơi định nghĩa source/sink.
- Phân tích liên file/liên hàm, mẫu code đã sinh hoặc được import.
- Các module production, worker, migration và script có quyền cao.
- Những ca biến đổi input không hiển nhiên từ một dòng code.

## 9. Thực hành với một rule Semgrep minh họa

Để học cách đánh giá, có thể viết rule taint đơn giản cho Python/Flask. Mẫu dưới đây là **khởi điểm thử nghiệm**, không phải quy tắc production đã được chứng minh đầy đủ:

```yaml
rules:
  - id: demo.http-input-in-sql-query
    languages: [python]
    severity: WARNING
    mode: taint
    message: "Đầu vào HTTP có thể đi vào biểu thức SQL động."
    pattern-sources:
      - pattern: request.args.get(...)
      - pattern: request.args[...]
    pattern-sinks:
      - patterns:
          - pattern: $DB.execute($QUERY, ...)
          - focus-metavariable: $QUERY
```

**Phạm vi rule chủ ý hẹp:**

- Hai source mới gồm `request.args.get(...)` và `request.args[...]`. Nó chưa mô hình hóa JSON body, request form, wrapper nội bộ và message từ queue.
- Sink chỉ gồm lời gọi có tên `execute` với đối số `$QUERY`. Nó chưa hiểu mọi ORM hoặc database driver.
- `focus-metavariable: $QUERY` tập trung vào biểu thức câu truy vấn, tránh đánh đồng tham số bind ở đối số khác với chuỗi SQL.
- Rule chưa định nghĩa sanitizer và các bước lan truyền tùy biến; kết quả phụ thuộc khả năng của phiên bản Semgrep được chạy.

Nếu tạo **một file quy tắc trong dự án thực hành của người học** tên `rules/sql-taint.yml`, có thể chạy:

```bash
# Lệnh chạy mẫu; ví dụ này không tạo file rules/sql-taint.yml.
semgrep scan --config rules/sql-taint.yml .

# Xuất JSON để lưu bằng chứng và so sánh các lần chạy.
semgrep scan --config rules/sql-taint.yml \
  --json --output semgrep-rule-eval.json .
```

Tùy Semgrep CLI/rule syntax version, cần kiểm tra tính hợp lệ của rule, pattern và khả năng theo dõi giữa hàm; không mặc định một ví dụ minh họa đã bao phủ mọi driver. Các tệp trong đoạn lệnh là **tên giả định** cho bài thực hành, không có trong bài học được tạo.

### 9.1. Ma trận kỳ vọng trước khi chạy

| Case ID | Đoạn code/điều kiện | Nhãn ground truth | Kỳ vọng rule |
|---|---|---|---|
S01 | HTTP input được nội suy trong f-string SQL. | Rủi ro | Có finding. |
S02 | HTTP input nối chuỗi qua helper rồi vào SQL. | Rủi ro | Có finding nếu mô hình luồng hỗ trợ. |
S03 | Cùng input, câu SQL cố định với parameter binding. | An toàn đối với SQLi tại sink này | Không finding theo chính sách đã nêu. |
S04 | Tên cột chỉ lấy từ tập hằng allowlist. | An toàn tại sink đã đánh giá | Không finding, hoặc cần bổ sung model để giảm FP. |
S05 | JSON body qua wrapper vào raw SQL API khác. | Rủi ro | Bài kiểm tra FN dự kiến nếu source/sink chưa khai báo. |
S06 | Fixture minh họa SQLi trong `tests/fixtures`. | Mẫu không an toàn nhưng có thể ngoài release scope | Chạy rule và phân loại riêng, không tự gán FP. |

Nếu S05 không có finding, đó là **bằng chứng giới hạn của phiên bản rule được đánh giá**, không phải lý do đổi nhãn ground truth thành an toàn.

### 9.2. Quy trình cải thiện rule có kiểm soát

1. Chạy trên **development corpus**; sửa cấu hình source, sink hoặc barrier có cơ sở.
2. Chạy trên **validation corpus không dùng để viết rule**.
3. Ghi TP/FP/FN/TN và các ca `needs_review`, `not_scanned`.
4. Kiểm tra **các ca regressions** sau mỗi thay đổi, nhất là sanitizer và helper.
5. Chạy thử trên một hoặc vài repository đại diện, **không chặn PR** lúc đầu.
6. Xem sự khác biệt so với bản rule trước về findings, thời gian chạy và coverage.

Không nên bật hàng loạt suppressions để làm đẹp precision. Nếu mô hình nhận sai, nên sửa **nguyên nhân rule** hoặc ngoại lệ hẹp và có giải thích.

## 10. Đánh giá với CodeQL

**CodeQL** dùng các truy vấn trên database mã nguồn để phát hiện mẫu và luồng dữ liệu. Với những query hỗ trợ đường đi, SARIF có thể chứa thông tin trace giúp reviewer xác minh source → sink. Trước khi áp dụng query/customization mới, cần đánh giá **cùng các tiêu chí TP/FP/FN và phạm vi thực thi** như với Semgrep.

Ví dụ quy trình dùng CodeQL CLI trên dự án Python đã chuẩn bị:

```bash
# Tạo CodeQL database từ source root của dự án thực hành.
codeql database create codeql-db \
  --language=python --source-root=.

# Chạy bộ query tương ứng và xuất SARIF.
codeql database analyze codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-results.sarif
```

Tên pack, query suite, cấu hình build/extractor và API phân tích có thể thay đổi theo phiên bản. Trong một repository nhiều ngôn ngữ, cần đánh giá đúng ngôn ngữ và database thực sự được tạo. Một query mới hoặc model mở rộng cần có bộ test riêng, không chỉ dựa vào các cảnh báo cũ xuất hiện trở lại.

### 10.1. Những điểm cần kiểm tra trong kết quả CodeQL

| Điểm kiểm tra | Lý do |
|---|---|
Query ID, version và rule metadata | Biết chính xác truy vấn nào tạo kết quả. |
Source/sink/path nếu query có | Xác minh dữ liệu có thể di chuyển theo mô hình. |
Các bước propagation/barrier | Tìm bước lan truyền sai hoặc sanitizer chưa nhận diện. |
Thông tin database và extractor | Một phần code thiếu trong database làm recall thấp giả tạo. |
Đường dẫn và location trong SARIF | Khử trùng lặp và giao finding cho đúng owner. |
Lỗi parse, build hoặc không hỗ trợ API | Ghi `not_scanned`/coverage gap, không tính nhầm TN. |
Thời gian, bộ nhớ, số findings trước/sau | Đánh giá chi phí CI và lượng việc triage. |

Một alert có đường trace hợp lý **vẫn cần được xác minh** theo môi trường và cách dùng sink. Ngược lại, không có trace chi tiết không có nghĩa finding sai; phải xem loại query và chứng cứ có sẵn.

## 11. “Phạm vi ảnh hưởng” có hai nghĩa cần đánh giá

### 11.1. Phạm vi mã có nguy cơ nếu finding đúng

Với một finding đã xác minh, hỏi:

- Sink có được gọi qua **endpoint công khai**, tác vụ nội bộ, CLI hay cron?
- Ai có thể điều khiển source? Người dùng chưa xác thực, tài khoản thường, admin hay dịch vụ đối tác?
- Dữ liệu nào bị ảnh hưởng: public data, thông tin cá nhân, quyền truy cập, giao dịch hay tài nguyên cloud?
- Một helper dùng chung có ảnh hưởng **nhiều service hoặc tenant** không?
- Có lớp kiểm soát hiện hữu nào (parameterization, authorization, WAF, gateway) và nó được áp dụng ở những đường đi nào?
- Lỗi có thể lặp lại, tác động integrity/availability, hay chỉ là mẫu code chưa đủ thông tin khai thác?

Đây là **blast radius của lỗ hổng tiềm ẩn**. Severity gán sẵn bởi rule chỉ là một đầu vào, không thay thế phân tích mức độ tiếp cận và hậu quả.

### 11.2. Phạm vi thay đổi khi áp dụng quy tắc

Một quy tắc mới có thể ảnh hưởng cả những repository không có lỗ hổng:

- **Code scope:** số file, module, ngôn ngữ/framework và đường dẫn được phân tích.
- **Finding volume:** số finding mới, trùng lặp, có sẵn từ code cũ hay chỉ xuất hiện ở PR mới.
- **Developer impact:** số nhóm chịu trách nhiệm, số PR có thể bị chặn, thời gian triage.
- **CI impact:** thời gian build tăng, nhu cầu RAM/CPU, lỗi parser hoặc extractor, tài nguyên runner.
- **Policy impact:** thay đổi mức severity, gate, cách baseline hóa, cơ chế suppression.
- **Change-management impact:** tài liệu sửa lỗi, người duyệt ngoại lệ, yêu cầu training và hỗ trợ của AppSec.

Đây là **blast radius của chính quy tắc**. Một rule rất chính xác nhưng được áp dụng rộng với `ERROR` và chặn merge ngay lập tức vẫn có thể tạo gián đoạn lớn nếu codebase chứa nhiều lỗi lịch sử chưa có người xử lý.

### 11.3. Ví dụ phân loại theo mức ưu tiên

| Tình huống | Rủi ro finding | Tác động khi bật rule | Cách triển khai gợi ý |
|---|---|---|---|
Một đường SQL động mới trong endpoint công khai | Cao nếu xác minh đúng | Một nhóm, một PR | Triage nhanh, có thể chặn PR theo chính sách đã duyệt. |
Hàng trăm finding trong mã legacy | Có thể nhiều mức, chưa xác minh đồng loạt | Nhiều nhóm, backlog lớn | Chạy quan sát, baseline nợ cũ, xử lý theo rủi ro và chủ sở hữu. |
Rule báo cả parameterized SQL | Nhiều FP | Chặn nhầm hầu hết PR truy cập DB | Sửa model/rule trước khi bật gate. |
Rule chạy tốt cho Python nhưng chưa hỗ trợ Java | Thiếu coverage | Cảm giác an toàn giả với một phần hệ thống | Giới hạn phạm vi công bố; bổ sung rule/query riêng cho Java. |
Rule taint mới tăng thời gian scan đáng kể | Chưa kết luận chất lượng | Tốn runner và trì hoãn CI | Profile, điều chỉnh phạm vi, lịch chạy hoặc engine phù hợp. |

## 12. Đánh giá tác động trước triển khai bằng pilot

### 12.1. Bản kê quy tắc (rule card)

Trước khi bật quy tắc, tạo một bản ghi có thể review:

| Trường | Nội dung cần ghi |
|---|---|
`rule_id` và mô tả | Tình huống bảo mật cụ thể, source/sink và trường hợp không định bắt. |
`owner` | Người duy trì model, xử lý FP/FN và xem lại ngoại lệ. |
`languages/frameworks` | Những ngôn ngữ, phiên bản, API mà rule đã được kiểm thử. |
`tool_version`, `rule_version` | Phiên bản công cụ, bộ rule/query, thời điểm đánh giá. |
`scope` | Repository, thư mục, branch và loại code có thể được quét. |
`golden_corpus` | Case dương/âm, khó, giới hạn và nhãn độc lập. |
`quality_metrics` | Precision/recall trên corpus, số ca chưa đủ dữ liệu, tỷ lệ bị skip. |
`pilot_results` | Finding mới theo repo/owner, thời gian triage, thời gian CI. |
`rollout_policy` | Observe → warn → gate; điều kiện chuyển bước và rollback. |
`suppressions` | Điều kiện cho phép, owner, thời hạn kiểm tra lại. |

### 12.2. Thử trong chế độ quan sát

Chạy rule ở **non-blocking/monitoring mode** trên một tập đại diện, giữ nguyên pipeline hiện có. Trong pilot:

1. Ghi **số finding mới** và vị trí code, phân biệt các kết quả code cũ và thay đổi mới.
2. Lấy mẫu có phân tầng theo service/nhóm/framework để review, không chỉ chọn những alert dễ xử lý.
3. Xác minh số FP và tình huống thiếu model; thu thập ca FN từ bug thực tế, security review và regression corpus.
4. Theo dõi thời gian CI, RAM/CPU, lỗi scanner, file bị skip.
5. Hỏi developer liệu gợi ý sửa có đủ rõ và có dẫn đến **sửa đúng nguyên nhân** hay chỉ suppress để qua kiểm tra.

Một pilot trong một service Python không đủ chứng minh rule sẽ hoạt động tương đương ở microservice Java hoặc codebase dùng ORM khác. Khi mở rộng, cần đánh giá lại theo từng **nhóm hệ thống có đặc điểm tương tự**.

### 12.3. So sánh baseline với phiên bản mới

Để so sánh công bằng:

- Giữ cố định commit/source snapshot khi so hai phiên bản rule.
- Ghi tool version, flags, source root, ignore patterns, quyền truy cập, query pack.
- Dùng quy tắc match/dedup ổn định; location có thể dịch chuyển khi code đổi.
- So sánh **các finding mới, finding biến mất và đường trace thay đổi**.
- Chạy lại corpus cố định để phát hiện rule giảm recall sau khi thêm sanitizer hoặc lọc scope.

Không kết luận “rule tốt hơn” chỉ vì số finding giảm; số giảm có thể là FP được loại bỏ **hoặc** TP bị bỏ sót do một thay đổi quá rộng.

## 13. Quyết định khi nào được bật cảnh báo chặn merge

Một lộ trình hợp lý:

```mermaid
flowchart TD
    A["Định nghĩa mục tiêu rule + owner"] --> B["Tạo corpus có nhãn độc lập"]
    B --> C["Chạy rule và đo FP/FN/coverage"]
    C --> D{"Chất lượng đủ cho pilot?"}
    D -- "Chưa" --> E["Sửa source/sink/barrier hoặc scope"]
    E --> B
    D -- "Có" --> F["Pilot non-blocking trên repo đại diện"]
    F --> G{"Tác động CI/triage chấp nhận được?"}
    G -- "Không" --> H["Điều chỉnh mức gate, baseline, phạm vi"]
    H --> F
    G -- "Có" --> I["Bật warning / gate có kiểm soát"]
    I --> J["Theo dõi FP/FN và rollback nếu cần"]
```

### 13.1. Giai đoạn 1 — Informational

Kết quả chỉ dùng để hiểu chất lượng, không ảnh hưởng trạng thái PR. Cần quan sát số findings theo nhóm, đánh giá ca khó và khả năng scan những thư mục trọng yếu.

### 13.2. Giai đoạn 2 — Warning có owner

Đưa cảnh báo vào code review với đường dẫn, quy tắc, giải thích source/sink và cách sửa. Khuyến khích triage finding mới, đồng thời bổ sung test cases để giảm nhiễu.

### 13.3. Giai đoạn 3 — Chặn theo rủi ro

Chỉ chặn merge cho những loại finding đáp ứng chính sách rõ ràng, chẳng hạn **rule đã được chứng minh có độ chính xác cao đối với trường hợp cụ thể**, mức độ tác động đáng kể và phát hiện mới trong PR. Những lỗi tồn đọng có thể được quản lý qua **baseline và kế hoạch khắc phục riêng**, không dùng blanket suppression để che toàn bộ.

Không có một ngưỡng precision/recall duy nhất phù hợp mọi tổ chức. Một rule nhằm phát hiện lỗi hiếm nhưng có tác động đặc biệt lớn có thể cần xử lý khác rule đảm bảo coding convention. Quyết định phải được ghi bằng **mức rủi ro, khả năng triage và nhu cầu phát hiện sớm**, không chỉ số phần trăm.

### 13.4. Rollback quy tắc khác rollback bản vá ứng dụng

Nếu rule gây nhiễu nghiêm trọng hoặc làm CI lỗi, cần có khả năng trở về phiên bản rule/policy đã được phê duyệt. Rollback có thể **giảm tác động lên quy trình**, nhưng không tự sửa lỗ hổng do finding đúng phát hiện. Các lỗ hổng xác minh được vẫn cần ticket/owner và kế hoạch khắc phục ngay cả khi tạm ngừng gate.

## 14. Quản lý suppression, ngoại lệ và kết quả triage

Một suppression hợp lệ nên tối thiểu có:

- **Finding hoặc rule/path cụ thể**; tránh tắt trên toàn repository nếu chỉ một ca có lý do ngoại lệ.
- **Lý do kỹ thuật:** parameterized SQL, allowlist, không thể tới sink, fixture không chạy ở production, hoặc quyết định chấp nhận rủi ro rõ ràng.
- **Evidence:** đoạn code, trace, điều kiện runtime, bài test hoặc link review.
- **Người chịu trách nhiệm**, ngày phê duyệt, ngày rà soát lại hoặc điều kiện hết hiệu lực.
- **Cách phát hiện tái xuất hiện:** testcase hồi quy nếu quy tắc trước đây FN hoặc lỗi từng tồn tại.

**Sai dương không phải ngoại lệ rủi ro.** Nếu code đã được chứng minh an toàn theo chính sách phát hiện, ưu tiên sửa rule và ghi FP để cải thiện chất lượng. Nếu code thật sự nguy hiểm nhưng tổ chức tạm chấp nhận rủi ro, đó là **risk acceptance**, phải có kiểm soát riêng; không gán nhãn FP để làm sạch dashboard.

Tương tự, “WAF đã chặn payload DAST” không phải bằng chứng rule SAST báo sai: WAF là lớp kiểm soát ở runtime, còn SAST đánh giá code có đường không an toàn hay không. Phải xác minh code hoặc luồng dữ liệu trước khi đóng finding.

### 14.1. Nhật ký quyết định triage mẫu

```yaml
# Chỉ là ví dụ schema quản trị nội bộ, không phải cấu hình Semgrep/CodeQL.
rule_evaluation:
  rule_id: demo.http-input-in-sql-query
  rule_version: "candidate-2"
  target: services/orders
  review_result: needs_model_update
  evidence:
    - "S03: parameterized query an toàn, không tạo alert"
    - "S05: JSON wrapper nguy hiểm chưa được bắt"
  classification:
    false_positive_cases: 1
    false_negative_cases: 1
    unreviewed_cases: 2
  owner: appsec-team
  rollout_stage: observe
  action: "Mở rộng source model và chạy lại regression corpus"
```

Các con số trong ví dụ là minh họa mẫu ghi chép, **không liên quan corpus 100 trường hợp ở mục 6**. Chúng không tự chứng minh độ chính xác của rule và không phải cú pháp tự động thực thi của bất kỳ scanner nào.

## 15. Tích hợp đánh giá quy tắc trong CI/CD

Chất lượng rule không nên được kiểm tra duy nhất vào thời điểm ban đầu. Khi nâng cấp Semgrep, CodeQL, query pack, framework hoặc thay đổi codebase, FP/FN và runtime có thể đổi.

```mermaid
flowchart LR
    A["Thay đổi rule/query/model"] --> B["Rule validation + corpus tests"]
    B --> C["Snapshot regression"]
    C --> D["Pilot trên repository mẫu"]
    D --> E["Review chất lượng + blast radius"]
    E --> F["Phê duyệt version + rollout"]
    F --> G["Theo dõi feedback/FP/FN"]
    G -. "Cập nhật rule" .-> A
```

### 15.1. Hai pipeline bổ sung nhau

| Pipeline | Khi chạy | Mục tiêu |
|---|---|---|
**Rule CI** | Khi thay đổi YAML rule, CodeQL query/model hoặc công cụ | Kiểm tra cú pháp, bộ testcase có nhãn, regression và thay đổi chất lượng. |
**Application CI** | Khi ứng dụng thay đổi | Chạy rule đã pin trên mã liên quan, lưu finding và kiểm tra theo policy. |

Một rule chưa qua validation không nên tự động chuyển sang gate ở tất cả repository ngay khi được commit. Có thể dùng chiến lược phát hành version rule cố định, thử nghiệm trước, rồi nâng version từng nhóm.

### 15.2. Các điều kiện fail nên phân loại rõ

- **RULE_INVALID:** lỗi cấu hình, parse hoặc query không chạy.
- **COVERAGE_GAP:** source root, ngôn ngữ, model hoặc database extract không bao phủ phần code trọng yếu.
- **QUALITY_REGRESSION:** rule mất các testcase TP đã bắt trước đây hoặc phát thêm FP vượt chính sách.
- **POLICY_FINDING:** code ứng dụng có finding thuộc loại phải chặn theo gate đã phê duyệt.
- **TESTED_NO_FINDING:** bài quét hoàn tất theo phạm vi được đo và không tìm thấy trường hợp thuộc rule đó.

Không đánh đồng `RULE_INVALID` hoặc `COVERAGE_GAP` với “sạch lỗ hổng”. Một job lỗi mà artifact rỗng **không phải lần quét PASS**.

### 15.3. Khi nào phối hợp với DAST?

Nếu quy tắc SAST phát hiện đường HTTP input → SQL động, DAST bằng **OWASP ZAP** trên môi trường staging được phép có thể hỗ trợ quan sát endpoint và xác minh hành vi runtime. Nhưng:

- DAST có thể thiếu auth/session, gặp rate limit hoặc bị WAF chặn nên không tái hiện lỗi.
- Một response `403` không chứng minh code đã sửa.
- DAST cũng có thể phát hiện một hành vi nguy hiểm mà rule SAST bỏ sót do thiếu source/sink hoặc không quét đúng mã.

Vì vậy, kết quả DAST là **bằng chứng bổ sung**, không phải nguồn quyết định duy nhất cho việc gán FP/FN của quy tắc SAST. Một FN tốt cần có testcase mã nguy hiểm đã được xác minh và tương ứng với mục tiêu rule.

## 16. Bài thực hành: quyết định có nên triển khai quy tắc không

Một nhóm tạo rule tìm SQL query động trong Python. Pilot đầu tiên cho kết quả giả định:

| Chỉ số | Kết quả |
|---|---:|
Repository đại diện | 4 |
Finding mới | 80 |
Finding đã được reviewer xác minh | 40 |
Trong 40 finding đã review: TP | 18 |
Trong 40 finding đã review: FP | 14 |
Trong 40 finding đã review: chưa đủ thông tin | 8 |
Ca nguy hiểm trong golden corpus | 25 |
Ca nguy hiểm golden corpus được phát hiện | 20 |
Thời gian CI tăng trung vị | 35 giây |

### 16.1. Câu hỏi thực hành

1. Có thể tuyên bố precision của rule bằng `18/40 = 45%` không? Vì sao 8 trường hợp chưa đủ thông tin cần tách ra?
2. Precision trên **32 finding đã kết luận** là bao nhiêu? Có thể suy rộng tỷ lệ này cho 80 finding nếu mẫu 40 finding không được lấy đại diện không?
3. Recall trên golden corpus là bao nhiêu? Nó nói gì và **không nói gì** về các lỗ hổng chưa biết trong repository?
4. Nếu 18 TP nằm trong một module được gọi từ nhiều service, cần đánh giá thêm gì về phạm vi ảnh hưởng của **lỗi**?
5. Nếu bật rule chặn merge ngay lập tức, những nhóm phát triển và quy trình nào có thể bị tác động?
6. Đề xuất một kế hoạch quan sát, sửa rule và rollout; khi nào nên dừng, quay lại bản rule trước hoặc giữ ở chế độ cảnh báo?

### 16.2. Gợi ý lời giải

- Đối với **32 finding đã có nhãn TP/FP**, precision đo được là `18/(18+14) = 56,25%`. Tám finding `needs_review` không được mặc định là FP; cũng không tính vào mẫu đã phân loại.
- Với **25 ca nguy hiểm có nhãn trong golden corpus**, recall là `20/25 = 80%`. Năm ca FN cần được phân loại theo nguyên nhân: thiếu source, sink, propagation hay bị bỏ qua.
- Không thể suy ra precision chính xác cho **toàn bộ 80 finding** từ mẫu 40 nếu cách chọn mẫu thiên lệch. Cần review bổ sung hoặc lấy mẫu có phương pháp.
- Chênh lệch CI trung vị 35 giây chưa đủ kết luận chấp nhận được: còn cần p95, lỗi runner, số repository/PR và SLO của pipeline.
- Với mức nhiễu chưa được giải quyết, cách hợp lý là **giữ non-blocking**, bổ sung các ca FP/FN vào regression set, sửa model/coverage, đánh giá lại trên mẫu độc lập trước khi bật gate.

### 16.3. Phiếu đánh giá trước triển khai

| Tiêu chí | Trạng thái nên ghi |
|---|---|
Đã có đặc tả rule và điều kiện an toàn/ngoại lệ? | Có / Chưa |
Có ground truth độc lập, đủ case dương/âm/biến thể? | Có / Chưa |
Đã tính precision/recall trên đúng tập được gán nhãn? | Có / Không thể tính / Chưa |
Có danh sách các FN đáng kể và kế hoạch xử lý? | Có / Chưa |
Có đo coverage file/ngôn ngữ/repository? | Có / Chưa |
Có đánh giá findings mới, ảnh hưởng PR và thời gian CI? | Có / Chưa |
Có owner, quy trình suppress, baseline và rollback rule? | Có / Chưa |
Đã thử non-blocking trên nhóm repository đại diện? | Có / Chưa |
Gate theo rủi ro đã được nhóm chịu ảnh hưởng đồng thuận? | Có / Chưa |

## 17. Những ngộ nhận thường gặp

**“Rule ít alert thì ít false positive.”** Sai. Có thể rule quá hẹp và bỏ sót nhiều trường hợp nguy hiểm; phải đo trên bộ ca có nhãn và kiểm tra coverage.

**“Không báo lỗi nghĩa là true negative.”** Sai. Chỉ kết luận TN cho ca an toàn đã được xác minh trong phạm vi rule và được scanner thực sự phân tích.

**“Mọi cảnh báo chưa sửa là false positive.”** Sai. Còn trạng thái chưa review, không đủ dữ liệu, duplicate hoặc rủi ro đã chấp nhận.

**“Có 100% precision trên 5 ví dụ là đủ bật rule chặn toàn công ty.”** Sai. Kết quả mẫu nhỏ, chưa đại diện không đo được tác động đến codebase và workflow thực tế.

**“Suppress nhiều finding làm rule tốt hơn.”** Sai. Suppression có thể che FP nhưng cũng che TP; phải đánh giá rule và nguyên nhân, giới hạn ngoại lệ.

**“Đổi `WARNING` thành `ERROR` giúp phát hiện tốt hơn.”** Sai. Severity chỉ ảnh hưởng biểu diễn/chính sách gate, không làm tăng recall hoặc giảm false negative.

**“DAST không tái hiện được thì SAST sai.”** Sai. DAST có giới hạn về auth, coverage, WAF và trạng thái runtime; cần đánh giá riêng đường code.

## 18. Tổng kết

Trước khi áp dụng một quy tắc SAST, nhóm cần **định nghĩa chính xác điều quy tắc muốn phát hiện, thử trên các ví dụ có nhãn độc lập và đo cả sai dương lẫn bỏ sót**. Precision cho biết mức đáng tin của alert đã phân loại; recall cho biết khả năng tìm đúng những ca nguy hiểm trong bộ mẫu. Không có finding hoặc không có dữ liệu ground truth **không chứng minh chất lượng rule**.

Sau đó phải đánh giá **phạm vi ảnh hưởng của finding đối với ứng dụng** và **phạm vi ảnh hưởng của chính quy tắc đối với repository, developer, CI/CD và quy trình release**. Chạy pilot không chặn merge, ghi rõ coverage, nguồn nhiễu, owner và phương án rollback; chỉ bật gate theo rủi ro khi chất lượng và tác động đã được kiểm chứng.

Với **Semgrep** và **CodeQL**, quy trình này giúp team sửa đúng mô hình source–sink, xử lý false positive có căn cứ, giảm false negative do thiếu model/phạm vi và quản lý chất lượng rule lâu dài. **OWASP ZAP** có thể bổ sung bằng chứng runtime trên môi trường được cấp phép, nhưng không thay thế việc kiểm chứng chất lượng quy tắc từ mã nguồn và dữ liệu đánh giá. Đây là nền tảng để tích hợp SAST/DAST vào CI/CD một cách có thể tin cậy.
