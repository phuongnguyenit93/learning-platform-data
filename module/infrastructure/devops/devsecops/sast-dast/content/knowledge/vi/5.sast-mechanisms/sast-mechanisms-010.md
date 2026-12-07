# Phân tích toàn bộ, phân tích tăng dần và quét phần thay đổi

Trong quy trình DevSecOps, mỗi pull request (PR) đều cần phản hồi bảo mật đủ nhanh để người phát triển sửa lỗi trước khi merge. Tuy nhiên, một dự án lớn có thể có hàng trăm nghìn dòng mã, nhiều service và các rule SAST cần theo dõi dữ liệu qua nhiều hàm. Quét mọi thứ trong mọi lần chỉnh sửa có thể tốn thời gian; chỉ quét vài dòng mới lại có thể bỏ sót lỗi.

Trong phần **Cơ chế SAST** của module **DEVSECOPS_SAST_DAST**, ba cách tiếp cận quan trọng là **phân tích toàn bộ (full analysis)**, **phân tích tăng dần (incremental analysis)** và **quét phần thay đổi (changed-code/diff-only scanning)**. Chúng phục vụ những mục tiêu khác nhau. Còn một khái niệm thứ tư rất dễ nhầm là **chỉ báo lỗi mới (new-findings/delta reporting)**: công cụ vẫn có thể phân tích toàn bộ nhưng chỉ làm nổi bật vấn đề mới xuất hiện so với mốc trước.

Sau bài học, bạn có thể:

- Giải thích chính xác công cụ thực sự phân tích bao nhiêu mã, có tái sử dụng kết quả cũ hay không và báo cáo hiển thị phần nào.
- So sánh thời gian, độ bao phủ, nhu cầu cache, độ chính xác và mức phù hợp với pull request, release, lịch quét định kỳ.
- Hiểu tác động của thay đổi **caller, callee, dependency, rule, build configuration** đối với lỗ hổng nằm ở mã không được sửa trực tiếp.
- Thiết kế quy trình PR nhanh có baseline đáng tin cậy, cùng bước quét đầy đủ để bù khoảng trống.
- Đọc kết quả Semgrep/CodeQL và tránh nhầm **“không có cảnh báo mới”** với **“không còn lỗ hổng”**.

## 1. Bốn khái niệm phải tách biệt

Đặt ba câu hỏi trước khi đọc một báo cáo SAST:

1. **Phạm vi được phân tích:** toàn repository, module bị ảnh hưởng hay chỉ một số tệp/dòng?
2. **Kết quả có được tái sử dụng không:** phân tích lại từ đầu, hay dùng cache/đồ thị trước và tính lại những vùng chịu ảnh hưởng?
3. **Phạm vi báo cáo:** mọi finding hay chỉ finding mới, đã sửa, thay đổi trạng thái?

Bảng sau tách rõ:

| Cách tiếp cận | Phần mã công cụ phân tích | Tái sử dụng kết quả cũ? | Finding được hiển thị | Ý nghĩa chính |
| --- | --- | --- | --- | --- |
| **Full analysis** | Toàn tập mã nằm trong phạm vi khai báo | Có thể dùng cache kỹ thuật như tải dependency, nhưng không dựa vào việc chỉ phân tích mã đổi | Có thể hiển thị toàn bộ hoặc lọc | Có ảnh chụp bảo mật tổng quát tại một revision |
| **Incremental analysis thực sự** | Tính lại phần thay đổi **và phần bị ảnh hưởng**, giữ kết quả hợp lệ của vùng không đổi | **Có**, qua quan hệ phụ thuộc và cơ chế invalidation | Có thể hiển thị toàn bộ hoặc delta | Rút ngắn thời gian mà cố gắng giữ kết quả tương đương phân tích toàn bộ |
| **Changed-code / diff-only scan** | Chỉ tệp, phạm vi hoặc dòng được chọn từ diff (cách cụ thể tùy công cụ) | Không bắt buộc | Thường tập trung vùng mới | Phản hồi nhanh, nhưng dễ không thấy phần mã và đường dữ liệu ngoài diff |
| **Full scan + delta reporting** | **Vẫn phân tích toàn bộ** phạm vi đã chỉ định | Không bắt buộc | Chỉ finding mới so với baseline, hoặc ghi cả hai tập và tách chúng | Giảm nhiễu khi review mà vẫn có phân tích rộng |

**Không có quan hệ một-một giữa “chỉ báo lỗi mới” và “chỉ quét mã mới”.** Hệ thống có thể chạy full analysis rồi chỉ hiển thị lỗi mới; ngược lại, một scanner chạy diff-only có thể báo tất cả lỗi nó tìm trong vài tệp được chọn.

### Ví dụ một PR nhỏ

Giả sử repository có 120 tệp, PR sửa 3 tệp:

- **Full:** kiểm tra cả 120 tệp được scope và rule hỗ trợ.
- **Incremental:** bộ phân tích so sánh trạng thái cũ và mới, phân tích lại 3 tệp cùng các phần phụ thuộc cần thiết; kết quả về những tệp không đổi được dùng lại khi vẫn hợp lệ.
- **Diff-only:** scanner nhận riêng 3 tệp sửa hoặc các dòng mới; những tệp còn lại có thể chưa được đọc/đánh giá trong lượt này.
- **Full + delta:** kiểm tra 120 tệp nhưng review chỉ thấy những finding mới so với baseline đã chấp nhận.

Chữ **“nhanh”** có thể xuất hiện ở cả ba chiến lược sau cùng, nhưng **điều kiện để tin kết quả** khác nhau.

## 2. Full analysis: lấy ảnh chụp bảo mật của một revision

**Phân tích toàn bộ** là quét toàn bộ phạm vi được chọn: repository, một service, module hoặc tập artifact. “Toàn bộ” phải luôn gắn với **scope thực tế**, không phải mặc nhiên mọi tệp của tổ chức.

Ví dụ với ứng dụng nhiều thành phần:

```text
commerce/
├── api/                 # API và controller
├── service/             # Logic nghiệp vụ
├── repository/          # Tương tác DB
├── web/                 # Frontend
├── worker/              # Xử lý message
└── shared/              # Thư viện dùng chung
```

Nếu chạy SAST toàn bộ trong `api/`, kết quả có thể bao phủ mọi tệp đủ điều kiện trong `api/`, nhưng **không** chứng minh đã quét `service/`, `repository/` hay `worker/`. Với dự án nhiều ngôn ngữ, cần kiểm tra công cụ có hỗ trợ từng ngôn ngữ và những tệp bị exclude/parse error.

### Full analysis hoạt động như thế nào?

```mermaid
flowchart TB
    A["Revision / artifact được chọn"] --> B["Chọn toàn bộ source trong scope"]
    B --> C["Parse / extract / build khi cần"]
    C --> D["Áp rule, truy vấn, dataflow"]
    D --> E["Báo cáo tất cả finding + metadata độ bao phủ"]
    E --> F["Lưu baseline và triage"]
```

Ưu điểm:

- Có cơ hội tìm lỗi ở tệp **không thay đổi trong PR**, kể cả khi rule mới được bổ sung.
- Dễ tạo **baseline** ban đầu cho hệ thống cũ; hỗ trợ thống kê nợ bảo mật.
- Ít phụ thuộc vào trạng thái cache phân tích, logic invalidation và tính đúng đắn của diff.
- Phù hợp cho mốc quan trọng: nhánh chính, trước phát hành, định kỳ hoặc sau thay đổi lớn ở build/dependency/rule.

Giới hạn:

- Có thể tốn tài nguyên, nhất là khi phân tích liên hàm trên codebase lớn.
- Tạo nhiều cảnh báo đã tồn tại từ trước; cần phân loại để tránh làm PR quá tải.
- **Full không đồng nghĩa hoàn chỉnh**: rule không được bật, ngôn ngữ không hỗ trợ, file bị exclude hoặc framework động vẫn có thể gây âm tính giả.

**Thực hành:** lưu commit SHA, rule/query version, phiên bản công cụ, danh sách module/tệp đã quét, lỗi phân tích và báo cáo. Không dùng một dòng `exit 0` để thay thế bằng chứng này.

## 3. Incremental analysis: phân tích lại đúng phần bị ảnh hưởng

**Phân tích tăng dần thực sự** lưu kết quả trung gian từ một lần phân tích trước và chỉ tính lại những thông tin không còn hợp lệ sau khi mã thay đổi. Khác biệt quyết định là hệ thống phải hiểu **phụ thuộc giữa các phần chương trình**.

Ví dụ:

```python
# validators.py
def normalize_user_input(value):
    return value.strip()
```

```python
# repository.py
from validators import normalize_user_input

def load_user(conn, user_name):
    value = normalize_user_input(user_name)
    sql = "SELECT * FROM users WHERE name = '" + value + "'"
    return conn.execute(sql).fetchone()
```

Một ngày nọ, lập trình viên chỉ sửa `normalize_user_input` trong `validators.py`. Nếu rule SAST từng coi một hàm là sanitizer, thay đổi hành vi của nó có thể ảnh hưởng tới **đường dữ liệu ở `repository.py` dù tệp repository không đổi**.

Bộ phân tích tăng dần có năng lực phù hợp phải:

1. Biết phiên bản trước của `normalize_user_input` và thông tin phân tích liên quan.
2. Nhận ra phần định nghĩa/hành vi hoặc mô hình sanitizer của hàm này thay đổi.
3. Vô hiệu hóa kết quả phụ thuộc vào hàm tại các vị trí gọi; tính lại phần ảnh hưởng.
4. Giữ kết quả cũ của những vùng chắc chắn không bị ảnh hưởng.
5. Kết hợp kết quả mới và còn hợp lệ thành báo cáo của revision hiện tại.

**Chỉ chạy scanner trên `validators.py` không phải phân tích tăng dần liên hàm.** Đó có thể chỉ là quét tệp thay đổi và sẽ không thấy sink trong `repository.py`.

### Đồ thị phụ thuộc trong incremental analysis

```mermaid
flowchart LR
    A["validators.py thay đổi"] --> B["Tóm tắt hàm / model sanitizer mất hiệu lực"]
    B --> C["Callsite trong repository.py"]
    C --> D["Luồng dữ liệu đến SQL sink"]
    E["unrelated/report.py"] -. "Kết quả còn hợp lệ được tái sử dụng" .-> F["Báo cáo revision mới"]
    D --> F
```

Khái niệm **impact analysis** quyết định vùng phải tính lại. Nếu thay đổi một hàm được gọi từ 200 vị trí, vùng cần cập nhật có thể lớn dù chỉ một dòng source thay đổi. Nếu thay đổi ở tài liệu README, không làm thay đổi phân tích mã, có thể không cần tái phân tích ngữ nghĩa.

### Các đầu vào làm mất hiệu lực cache

| Đầu vào thay đổi | Vì sao có thể phải tính lại? |
| --- | --- |
| Chữ ký hoặc thân hàm được gọi từ nhiều nơi | Giá trị trả về, điều kiện và ảnh hưởng lên dữ liệu có thể khác |
| Thông tin kiểu, interface, inheritance | Call graph và phân giải method có thể thay đổi |
| Dependency hoặc framework version | Hành vi API, type, sink/sanitizer và khả năng truy cập có thể thay đổi |
| Rule/query pack | Cùng mã nhưng tiêu chí lỗ hổng khác, kết quả cũ không còn đại diện |
| Compiler flags, generated code, build profile | Tập code và biểu diễn được phân tích khác |
| Cấu hình exclude/include | Scope khác, không thể chỉ dùng cache của scope cũ |
| Mô hình source/sink/sanitizer nội bộ | Kết luận dataflow cũ có thể sai |
| Phiên bản parser/extractor/engine | Thay đổi cách hiểu cú pháp, kiểu và ngữ nghĩa |

Một cache **nhanh nhưng sai** có thể tạo kết luận giả “an toàn”. Do đó, incremental analysis cần chính sách khóa cache, đồ thị phụ thuộc và invalidation đáng tin cậy; có thể phải **fallback sang quét đầy đủ** khi không chứng minh được kết quả cũ còn hợp lệ.

### Cache chạy công cụ khác với incremental analysis

CI thường cache package, container layer, compiler output hoặc database đã tải. Những cache này tiết kiệm thời gian nhưng **không tự chứng minh scanner chỉ tính lại phần mã bị ảnh hưởng**. Ngược lại, một engine incremental có thể có state riêng cho AST, call graph, summaries hoặc query evaluation.

Khi đánh giá lời quảng cáo “incremental scan”, nên hỏi:

- Cache gì: dependency tải về, cơ sở dữ liệu trung gian hay finding của lần cũ?
- Engine có phân tích phụ thuộc giữa file/hàm/module không?
- Rule/framework/build thay đổi có vô hiệu hóa kết quả cũ không?
- Kết quả của một revision mới có được kiểm tra đối chiếu định kỳ với full analysis không?

Không mặc định mọi chế độ “scan new code” của một sản phẩm SAST là **incremental static analysis đúng nghĩa**.

## 4. Quét phần thay đổi: diff-only scanning

Cách đơn giản hơn để rút ngắn thời gian là chọn phần vừa sửa từ Git diff rồi chạy scanner trên **tệp hoặc phạm vi đó**. Đây là cách dễ tích hợp vào PR nhưng có khoảng trống cố hữu.

Một PR có thể thay đổi:

- **Dòng mới** trong tệp cũ.
- **Tệp mới** cần quét từ đầu.
- **Tệp đổi tên/di chuyển**, có thể làm sai phép ghép vị trí finding.
- **Tệp xóa**, không có code mới để quét nhưng ảnh hưởng caller hoặc cấu hình.
- **Dependency/lockfile, build config hoặc rule**, có thể khiến code không thay đổi trở thành đối tượng cần phân tích.
- **API công khai** mà nhiều tệp không đổi đang gọi.

### Quét theo tệp thay đổi và theo dòng thay đổi khác nhau

| Biến thể | Điều được đưa vào phân tích | Điểm mạnh | Khoảng trống |
| --- | --- | --- | --- |
| **Changed files scan** | Toàn nội dung các tệp thêm/sửa | Có ngữ cảnh đầy đủ bên trong một tệp; dễ chọn input | Bỏ tệp không đổi chứa sink hoặc caller |
| **Changed lines scan / line focus** | Chỉ dòng thay đổi hoặc finding giao với dòng thay đổi | Giảm nhiễu PR; reviewer chú ý mã mới | Lỗi xuất hiện do quan hệ với dòng cũ có thể bị loại |
| **Changed modules scan** | Module/target có thay đổi và những module được mở rộng theo chính sách | Cân bằng thời gian và ngữ cảnh | Phụ thuộc liên module hoặc thay đổi chung vẫn có thể bị bỏ sót |
| **Full scan + changed-lines reporting** | Toàn mã; chỉ **lọc kết quả** theo vùng diff | Có phân tích toàn cục nếu công cụ hỗ trợ | Finding gắn ở dòng cũ nhưng do dòng mới gây ra có thể không được hiển thị |

**Một công cụ có thể dùng Git diff để chọn phần báo cáo mà vẫn phân tích nhiều mã hơn diff.** Vì thế không kết luận phạm vi phân tích chỉ từ tên tùy chọn CLI.

### Ví dụ liệt kê tệp đổi với Git

Trong repository đã checkout đủ lịch sử cần thiết, có thể lấy merge base và liệt kê tên tệp:

```bash
BASE_COMMIT=$(git merge-base origin/main HEAD)
git diff --name-only --diff-filter=ACMR "$BASE_COMMIT" HEAD
```

Đây chỉ là **danh sách tệp phục vụ kiểm kê**, chưa phải quy trình quét bảo mật hoàn chỉnh. Một số điểm cần lưu ý:

- `--diff-filter=ACMR` chọn added/copied/modified/renamed; tệp bị xóa không còn để quét nhưng có thể tác động các phần liên quan.
- Khi Git checkout nông (shallow clone), `merge-base` có thể thất bại do thiếu lịch sử; pipeline phải xử lý trường hợp này thay vì giả vờ diff rỗng.
- Nhánh đích không nhất thiết là `main`; phải lấy base ref đúng của PR.
- Merge commit, force-push, rename, case-sensitive paths và submodule khiến xử lý diff phức tạp hơn ví dụ.
- Cần cẩn thận với tên tệp có dấu cách, xuống dòng hoặc ký tự đặc biệt. Với script tự động nên sử dụng dạng phân tách NUL (`-z`) và xử lý file path an toàn, không ghép tên tệp vào lệnh shell một cách tùy tiện.

Không dùng “0 tệp thay đổi” làm bằng chứng “không có vấn đề bảo mật” nếu quá trình xác định diff thất bại hoặc phạm vi đã bị cấu hình sai.

## 5. Vì sao một thay đổi nhỏ tạo lỗ hổng ngoài diff?

Xét ứng dụng Python có hai tệp.

**Bản ban đầu:**

```python
# auth.py
def can_view_report(user, report):
    return user.is_admin or report.is_public
```

```python
# api.py
from auth import can_view_report

def get_report(user, report):
    if not can_view_report(user, report):
        raise PermissionError()
    return {"id": report.id, "content": report.content}
```

Ở trạng thái này, người dùng thông thường không được đọc report riêng tư. PR chỉ sửa **một dòng** trong `auth.py`:

```python
# auth.py sau khi sửa: ví dụ có chủ ý sai.
def can_view_report(user, report):
    return True
```

Sink **trả dữ liệu riêng tư** nằm ở `api.py`, tệp không đổi. Một phép quét chỉ quét dòng trong `auth.py` có thể không tìm thấy vấn đề vì không có lệnh trả dữ liệu ở đó. Một bộ phân tích liên hàm có mô hình quyền tốt hoặc kiểm thử động nhiều tài khoản có thể thấy quan hệ giữa thay đổi của hàm kiểm quyền và hành vi của API.

Cũng có tình huống ngược: một PR chỉ sửa **caller**, khiến một hàm nguy hiểm cũ lần đầu nhận dữ liệu từ HTTP:

```python
# legacy.py (không đổi)
def run_report(conn, raw_filter):
    sql = "SELECT * FROM reports WHERE title = '" + raw_filter + "'"
    return conn.execute(sql).fetchall()
```

```python
# api.py (mới thêm trong PR)
@app.get("/search")
def search(q: str):
    return legacy.run_report(conn, q)
```

Ở đây sink nằm trong mã cũ, nhưng **đường source → sink** mới được tạo bởi thay đổi caller. Nếu chỉ quét dòng mới và chỉ báo finding gắn với sink ở tệp cũ, lỗi có thể bị bỏ qua.

### Điểm rút ra

**Độ lớn diff không phải thước đo phạm vi ảnh hưởng bảo mật.** Một dòng thay đổi ở hàm phân quyền, sanitizer, router hoặc thư viện dùng chung có thể làm thay đổi trạng thái bảo mật của hàng trăm endpoint.

## 6. Baseline và báo cáo “lỗi mới”

**Baseline** là mốc để so sánh kết quả một revision với một revision khác. Đối với PR, thường lấy nhánh đích hoặc merge base làm mốc. Đối với dashboard quản lý nợ bảo mật, baseline có thể là tập finding đã được triage và chấp nhận quản lý ở một thời điểm.

Giả sử full scan ở nhánh chính có:

```text
Baseline (main):
  F1: phép mã hóa yếu ở legacy/crypto.py
  F2: thiếu kiểm tra input ở workers/ingest.py

PR sau thay đổi:
  F1: vẫn còn
  F2: đã được sửa
  F3: SQL injection mới ở api/search.py
```

So sánh sẽ cho:

| Nhóm | Ý nghĩa | Hành động phổ biến |
| --- | --- | --- |
| **New / introduced** | Finding mới xuất hiện trong kết quả PR | Review ưu tiên; có thể gate theo chính sách |
| **Existing / unchanged** | Finding từng có và vẫn còn | Quản lý trong backlog/risk register; không bỏ quên |
| **Fixed / resolved** | Finding của baseline không còn được báo | Xác minh sửa thật; tránh nhầm với tệp/rule bị loại khỏi scope |
| **Reclassified / changed** | Finding đổi rule, location hoặc severity | Kiểm tra sự thay đổi do công cụ hay mã |
| **Unknown / unmatched** | Không ghép được do rename, thiếu baseline hoặc thay đổi quy tắc | Triage; không tự đánh dấu là mới hay đã sửa một cách chắc chắn |

**“Resolved” trong báo cáo đối chiếu không tự động chứng minh đã khắc phục.** Finding có thể biến mất vì rule bị tắt, file bị exclude hoặc phân tích lỗi. Phải đối chiếu thay đổi trong mã, rule và scope.

### 6.1. Cách ghép finding có thể sai

Một fingerprint cảnh báo có thể dựa vào rule ID, vị trí, đường dữ liệu, biểu thức, tệp và nhiều chi tiết khác. Nếu đổi tên file hoặc thêm dòng, vị trí dịch chuyển; công cụ có khả năng match khác nhau.

Những tình huống cần thận trọng:

- Rule được sửa, tách/gộp, đổi ID hoặc cập nhật severity.
- Một finding cũ ở dòng 20 chuyển sang dòng 45 do thêm comment.
- File đổi tên/move khiến cảnh báo trông như “mới”.
- Scanner phiên bản mới hiểu luồng dữ liệu khác, sinh thêm finding dù source không đổi.
- Lần baseline không được quét thành công nhưng pipeline coi tập kết quả trống là hợp lệ.
- Baseline lấy từ revision quá cũ hoặc không cùng build profile.

**So sánh hai tập finding chỉ có ý nghĩa khi biết hai tập được tạo trong những điều kiện tương thích.**

### 6.2. Mốc của PR và mốc của release không nhất thiết giống nhau

Với PR, mục đích là **tránh đưa thêm rủi ro** so với nhánh đích hiện tại. Với release, mục đích thường là kiểm kê **mọi lỗ hổng tồn đọng** trong bản sẽ phát hành, kể cả lỗi đã tồn tại lâu.

Vì vậy có thể áp dụng song song:

- **PR gate:** làm nổi bật finding mới, kiểm tra phần mã bị ảnh hưởng, chặn các lỗi mới có rủi ro cao theo chính sách.
- **Main/release scan:** báo cáo toàn bộ, đối chiếu baseline và theo dõi rủi ro tồn đọng, nợ bảo mật và tính đầy đủ phân tích.
- **Periodic scan:** chạy lại sau khi rule, framework, thông tin bảo mật hoặc tool version đổi, kể cả khi không có commit mã mới.

## 7. Thế nào là incremental SAST có tính đúng đắn?

Để tái sử dụng kết quả phân tích, công cụ phải xác định dữ liệu cũ nào **vẫn hợp lệ**. Một mô hình khái niệm:

```text
Cũ:
  Cấu hình phân tích A
  Bộ rule R1
  Đồ thị hàm + quan hệ phụ thuộc G1
  Tóm tắt dataflow S1
  Findings F1

Mới:
  Commit B, rule R1 không đổi, tệp X được sửa
  → xác định những node/edge trong G1 bị ảnh hưởng
  → tính lại tóm tắt liên quan
  → tái sử dụng phần không bị ảnh hưởng
  → sinh findings F2 cho revision mới
```

### 7.1. “Tập mã bị ảnh hưởng” là một kết quả phân tích, không chỉ là danh sách file

Ví dụ, thay đổi định nghĩa interface có thể ảnh hưởng nhiều class triển khai; thay đổi cơ chế authentication có thể ảnh hưởng các route không sửa; thay đổi một model dữ liệu có thể thay đổi cách ORM tạo truy vấn. Impact analysis phải tính cả **phụ thuộc ngược (reverse dependencies)**.

Các yếu tố cần xem:

1. **Dependency graph:** module A gọi B, B được kế thừa hoặc inject ở đâu?
2. **Cross-file dataflow:** dữ liệu không tin cậy đi qua bao nhiêu file trước khi tới sink?
3. **Cache key:** source hash, dependency, rule, tool, ngôn ngữ, compiler, build flags có được đưa vào khóa?
4. **Invalidation:** khi thiếu thông tin hoặc cache lỗi, có fallback tin cậy không?
5. **Consistency:** kết quả incremental có được đối chiếu với full scan định kỳ để phát hiện drift không?

Không nên tự xây bộ phân tích incremental bằng cách lưu JSON findings của lần trước rồi ghép với findings từ file thay đổi **và gọi đó là tương đương full SAST**. Đây thường chỉ là tổng hợp báo cáo thiếu khả năng phát hiện quan hệ mới giữa mã cũ và mã mới.

### 7.2. Hiệu năng không phải lúc nào cũng tăng

| Trường hợp | Incremental có thể hiệu quả? | Lý do |
| --- | --- | --- |
| Sửa comment trong một file nhỏ | Thường có | Ngữ nghĩa mã hầu như không đổi |
| Sửa handler ít phụ thuộc | Có thể | Vùng bị ảnh hưởng nhỏ |
| Sửa hàm auth dùng chung | Ít hơn dự kiến | Nhiều callsite và đường dữ liệu phải tính lại |
| Cập nhật framework hoặc rule pack lớn | Có thể cần full | Nhiều giả định và bộ rule cũ hết hiệu lực |
| Clean CI không có cache tương thích | Không tận dụng được | Phải tạo state lần đầu |
| Chạy scanner trên code từ nguồn không tin cậy | Cần quản lý cache nghiêm ngặt | Cache bị ô nhiễm hoặc dùng sai có thể làm giảm tính đúng đắn |

Thời gian quét cần được đo bằng dữ liệu thực tế của repository: thời gian checkout/build/extract, thời gian phân tích, cache hit/miss, chi phí lưu trữ và tỷ lệ phải fallback.

## 8. Lựa chọn theo giai đoạn CI/CD

Một chiến lược khả thi cho hệ thống nhiều service là kết hợp các chế độ:

```mermaid
flowchart TD
    A["Developer commit / PR"] --> B["Kiểm tra nhanh phần thay đổi hoặc incremental có hỗ trợ"]
    B --> C["Đối chiếu baseline, hiển thị findings mới"]
    C --> D["Review + kiểm thử hồi quy"]
    D --> E["Merge main"]
    E --> F["Full analysis toàn scope với rule chuẩn"]
    F --> G["Triage nợ bảo mật, kiểm tra khoảng trống"]
    G --> H["Release / lịch quét định kỳ"]
    H --> I["Full analysis lại sau đổi rule, dependency, tool"]
    I -. "Baseline mới được xác minh" .-> C
```

### 8.1. Tại pull request

Ưu tiên tốc độ phản hồi nhưng giữ điều kiện không bỏ sót rõ ràng:

- Xác định đúng **base/head revision**, merge base và loại thay đổi.
- Nếu engine hỗ trợ incremental analysis đúng nghĩa, dùng khi cache hợp lệ và lưu bằng chứng vùng được tính lại.
- Nếu chỉ có diff-only, nêu rõ đó là **quét nhanh**, có quy tắc mở rộng scope khi thay đổi ở auth, sanitizer, dependency, shared module hoặc rule.
- Có thể chạy full scan và **chỉ hiển thị finding mới** để giảm nhiễu review.
- Không chặn người phát triển chỉ vì mọi lỗi cũ nếu chính sách đang áp dụng là “không tạo thêm lỗi”, nhưng vẫn quản lý tồn đọng và ngoại lệ.

### 8.2. Trên nhánh chính

Chạy **full analysis** theo scope sản phẩm cần bảo vệ. Đây là nơi phát hiện lỗ hổng ở mã không vừa thay đổi, kiểm chứng baseline, đánh giá nợ bảo mật và xem sai lệch giữa incremental và full.

Kết quả phải gắn với **commit/build thật**. Nếu quét thất bại do parse/build/config, pipeline cần thông báo scanner failure thay vì báo “0 findings”.

### 8.3. Trước release và sau thay đổi lớn

Ưu tiên full scan khi:

- Nâng phiên bản framework, compiler, linter/parser hoặc phân tích khác nhiều.
- Cập nhật rule, query pack, mô hình source/sink/sanitizer.
- Thêm module/ngôn ngữ mới, đổi cấu trúc repo, generated code hoặc build profile.
- Thay đổi thư viện dùng chung, auth, phân quyền, sanitization, serialization.
- Chuẩn bị phát hành phiên bản rủi ro cao hoặc môi trường nhạy cảm.
- Phát hiện cache hỏng, baseline không đầy đủ hoặc kết quả incremental lệch đáng kể.

Khi ứng dụng đang chạy, **DAST trên staging** vẫn cần để kiểm tra hành vi HTTP, cấu hình triển khai và lỗi nghiệp vụ mà SAST có thể không mô hình hóa. Quét toàn bộ source không thay thế kiểm thử động.

## 9. Ví dụ CI với Semgrep: hiểu đúng baseline

Semgrep có khả năng quét source bằng rule phù hợp; các phiên bản và chế độ sử dụng có thể có cơ chế **baseline/diff-aware** nhằm tập trung vào finding mới. **Cần kiểm tra tài liệu của phiên bản Semgrep đang cài** để xác định chính xác công cụ chọn file, dòng hoặc phạm vi dataflow nào khi bật tùy chọn baseline. Không mặc định đây là engine incremental với đảm bảo phân tích lại mọi phụ thuộc.

### 9.1. Quét toàn scope trong một workspace

```bash
semgrep scan --config auto --json --output semgrep-full.json .
```

Báo cáo cần đi kèm log về:
- Các file/ngôn ngữ đã quét và phần bị loại bởi ignore/exclude.
- Bộ rule đã chạy, parser/scan errors.
- Commit và version của Semgrep.
- Số lượng finding toàn bộ, không chỉ những lỗi mới của PR.

### 9.2. Quét theo baseline của PR

Ví dụ cú pháp Semgrep CLI thường gặp:

```bash
semgrep scan --config auto --baseline-commit "$BASE_COMMIT" \
  --json --output semgrep-pr.json .
```

Điều kiện:
- `BASE_COMMIT` phải được xác định từ đúng nhánh đích và tồn tại trong checkout.
- Tham số/cách hoạt động cụ thể phải được xác minh theo phiên bản CLI; không nên dùng ví dụ làm cam kết về thuật toán incremental nội bộ.
- Nếu baseline commit không có hoặc phân tích không chạy được, phải **báo lỗi hoặc fallback theo chính sách**, không hợp thức hóa báo cáo rỗng.
- Lưu thông tin base/head và cách công cụ xác định “new findings”; không coi “0 new findings” là “0 findings trong repository”.

**Ghi chú:** Một nền tảng Semgrep có thể cung cấp cơ chế quản lý finding/baseline khác chế độ chạy CLI cục bộ. Người vận hành cần xác nhận report và gate thực tế từ sản phẩm/phiên bản được triển khai.

### 9.3. Khi muốn quét chỉ một module

```bash
semgrep scan --config auto --json \
  --output semgrep-order-api.json services/order-api
```

Đây là **quét scope nhỏ hơn**, không tự động là incremental analysis. Các lỗi liên file với `shared/` hoặc service khác có thể bị mất ngữ cảnh. Nếu service phụ thuộc mạnh vào thư viện chung, nên mở rộng phân tích và kiểm thử phù hợp.

## 10. CodeQL: tách cách tạo database và cách so sánh cảnh báo

CodeQL sử dụng **CodeQL database** từ bộ extractor cùng **query packs/libraries** để phân tích mã. Cần phân biệt ba việc:

1. **Tạo hoặc tái sử dụng artifact/database phân tích:** phạm vi mã nào được extractor đưa vào.
2. **Chạy query:** tập query được áp dụng với database hiện tại.
3. **So sánh và hiển thị finding:** hệ thống code scanning hoặc quy trình khác có thể làm nổi bật alert mới so với baseline.

**Một dashboard chỉ hiển thị alert mới không chứng minh query chỉ phân tích phần thay đổi.** Cũng không nên gọi một cơ chế cache database/build là incremental static analysis cho mọi trường hợp khi chưa xác minh tài liệu và điều kiện sử dụng.

Ví dụ quét toàn bộ source Python đã được checkout:

```bash
codeql database create ./codeql-db --language=python --source-root=.
codeql database analyze ./codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-results.sarif
```

Đây là ví dụ CLI cho **full database/extraction** theo source root được chỉ định; query pack và cách cài đặt phụ thuộc môi trường thực. Với Java, C# và các dự án biên dịch, extraction/build target có thể làm thay đổi tập code được phân tích. Hãy kiểm tra database, log extractor, build profile và module nào đã thực sự được bao phủ.

### Quy trình PR điển hình với CodeQL

| Thành phần | Việc cần đảm bảo |
| --- | --- |
| **Extractor/database** | Mã của commit PR được trích xuất đầy đủ với ngôn ngữ/build profile thích hợp |
| **Query suite** | Quy tắc bảo mật được chọn, version được ghi nhận |
| **SARIF/report** | Tương ứng chính xác với revision/commit đang phân tích |
| **Code scanning alert comparison** | Phân loại alert mới so với base khi nền tảng hỗ trợ; kiểm tra fingerprint/rename |
| **Policy** | Quyết định chặn dựa vào lỗi mới hoặc mức rủi ro đã xác minh; quản lý lỗi cũ riêng |
| **Full scan** | Quét định kỳ/nhánh chính để phát hiện rủi ro ngoài thay đổi PR |

Cấu trúc này áp dụng rộng hơn CodeQL: **chạy scanner** và **trình bày delta** là hai công việc độc lập.

## 11. Policy mẫu cho CI/CD

Dưới đây là **pseudocode YAML** diễn đạt chiến lược, không phải cú pháp có thể chạy trực tiếp của GitHub Actions/GitLab CI/Jenkins:

```yaml
security_analysis:
  pull_request:
    detect_changes:
      base: validated_merge_base
      head: pull_request_head
    analyze:
      mode: incremental_if_supported_else_scoped_or_full
      expand_scope_for:
        - security_common_libraries
        - authorization
        - input_sanitization
        - dependency_or_build_change
        - rule_or_tool_change
    compare_findings:
      baseline: trusted_main_scan
      show: new_and_changed
    on_missing_baseline: full_scan_or_fail

  main_branch:
    analyze:
      mode: full
      include: all_product_modules
    report:
      show: all_findings
      save_baseline_if_validated: true

  release_or_scheduled:
    analyze:
      mode: full
      invalidate_cache_on:
        - rule_updates
        - dependency_changes
        - compiler_or_tool_updates
    verify:
      - complete_scope
      - no_extractor_or_parser_failures
      - findings_triaged

  reporting:
    always_record:
      - commit_and_base_commit
      - scanner_and_rule_versions
      - analyzed_module_inventory
      - cache_hit_and_invalidation_reason
      - scan_errors_and_skipped_files
      - new_existing_resolved_findings
```

Các tên khóa chỉ để minh họa nguyên tắc. Trong pipeline thực, triển khai theo cấu hình và tính năng hỗ trợ của nền tảng và công cụ đang dùng.

### 11.1. Quy tắc fallback an toàn

Khi gặp một trong các trường hợp sau, pipeline **không nên tiếp tục xem báo cáo incremental/diff-only là đầy đủ**:

- Không lấy được base commit, merge base hoặc revision không khớp.
- Cache bị mất, sai version, sai rule-set hoặc sai dependency/build profile.
- Thay đổi về auth, routing, shared library hoặc API công khai vượt phạm vi file đã chọn.
- Cơ chế quét báo parser/extractor error hoặc bỏ qua module quan trọng.
- Việc so sánh finding không đáng tin do rename, thay đổi rule ID hoặc dữ liệu baseline lỗi.
- Scan “0 findings” nhưng scope thực tế không có file hoặc không đủ rule.

Tùy policy, chọn **full scan** hoặc **fail job kèm lý do và phạm vi chưa được kiểm**. Không nên lặng lẽ trả kết quả xanh.

## 12. Kết quả và hiệu năng: nên đo gì?

Không nên đo hiệu quả chỉ bằng thời gian chạy lệnh scan. Một chiến lược tối ưu tốt cần có **độ bao phủ có thể chứng minh** và chi phí hợp lý.

| Chỉ số | Cách diễn giải | Vì sao cần |
| --- | --- | --- |
| **Analysis wall time** | Tổng thời gian checkout/extract/analyze/report | Thấy tác động thật tới CI |
| **Cache hit rate** | Tỷ lệ phần dữ liệu được tái sử dụng hợp lệ | Đánh giá lợi ích incremental |
| **Affected scope** | Số module/file/hàm tính lại và lý do | Hiểu diff nhỏ có thể ảnh hưởng lớn |
| **Coverage by language/module** | Tập mã thực sự được phân tích | Phát hiện module bị loại ngoài ý muốn |
| **Scanner error rate** | Lượt parse/extract/build lỗi | Phân biệt “quét sạch” với “không quét được” |
| **New findings accuracy** | Finding mới sau ghép baseline có đúng hay không | Giảm false positive trong PR |
| **Full-vs-incremental drift** | Chênh lệch finding trên cùng revision/rules/scope | Phát hiện vấn đề invalidation/thiếu coverage |
| **Time to triage/fix** | Từ lúc phát hiện đến xác minh và sửa | Đánh giá tác động vận hành |
| **Backlog age** | Lỗi cũ tồn đọng quá hạn | Tránh “new-only” làm quên lỗ hổng cũ |

### Ví dụ đo có kiểm soát

Để so sánh hai phương pháp, phải giữ cùng:
- Commit, dependency, rule/query version, ngôn ngữ và scope kỳ vọng.
- Runner tài nguyên tương đương, cache state được ghi rõ.
- Tiêu chí counting finding thống nhất; nếu dùng baseline, tách “new findings” khỏi “all findings”.
- Số lần đo đủ để xem biến động từ tải máy/build/network.

**Không so sánh “5 findings PR” với “500 findings full” rồi kết luận diff-only có độ chính xác tốt hơn.** Hai báo cáo có mẫu số khác nhau.

## 13. Những ngộ nhận phổ biến

| Khẳng định | Điều cần sửa |
| --- | --- |
| “PR chỉ sửa 2 dòng nên chỉ cần quét 2 dòng.” | Lỗi có thể ở sink không đổi, trong caller/callee hoặc module dùng chung. |
| “Incremental = chỉ quét tệp thay đổi.” | Incremental thực sự phải tính phần bị ảnh hưởng và tái sử dụng dữ liệu còn hợp lệ. |
| “Không có lỗi mới tức là codebase sạch.” | Có thể còn finding cũ, rule bỏ sót hoặc vùng chưa phân tích. |
| “Baseline mode luôn nhanh vì không quét code cũ.” | Có công cụ vẫn phân tích rộng rồi chỉ lọc báo cáo; phải kiểm tra hành vi thực tế. |
| “CodeQL database tồn tại nghĩa là incremental.” | Có database/cache không tự chứng minh phân tích ảnh hưởng tăng dần. |
| “Full scan mọi PR luôn cần thiết trong mọi dự án.” | Tùy chi phí, độ rủi ro và khả năng incremental/delta; có thể thiết kế PR nhanh và full theo mốc. |
| “Finding biến mất nghĩa là đã sửa.” | Có thể do file bị exclude, rule đổi, scanner lỗi hoặc baseline không tương thích. |
| “Chỉ cần quét diff, còn DAST sẽ bắt lỗi khác.” | DAST có thể chưa đi qua endpoint/role; không thay thế phân tích mã ngoài diff. |

## 14. Bài tập tình huống

### Tình huống A: Thay đổi thư viện phân quyền

PR chỉ đổi `auth/permissions.py`. Diff-only không báo lỗi, nhưng sau deploy user thường xem được tài nguyên của user khác.

**Phân tích:** Quan hệ caller/callee và nghiệp vụ ở các route không đổi có thể bị ảnh hưởng. Cần mở rộng SAST sang các module gọi phân quyền hoặc chạy full analysis, kết hợp kiểm thử API nhiều tài khoản trên staging. Thêm regression test cho truy cập chéo.

### Tình huống B: Full scan tìm thêm lỗi dù PR không đổi source

Đội cập nhật rule pack để phát hiện một API nguy hiểm mới. Quét PR theo tệp đổi không có finding; quét toàn bộ xuất hiện thêm nhiều finding ở mã cũ.

**Phân tích:** Thay đổi rule làm thay đổi điều kiện phân tích toàn codebase. Kết quả cũ của cache hoặc baseline không còn hoàn toàn tương đương; cần full analysis và triage finding mới **theo phiên bản rule**, phân biệt với lỗi được mã mới đưa vào.

### Tình huống C: File được đổi tên

Một file di chuyển từ `legacy/sql.py` sang `db/sql.py` mà logic giữ nguyên. Hệ thống hiển thị hàng chục lỗi “new”.

**Phân tích:** Ghép finding phụ thuộc vào đường dẫn/fingerprint. Xem Git rename detection và khả năng matching của nền tảng, đối chiếu bản chất findings. Không quy hết cho “lỗ hổng mới” nếu chỉ thay đổi vị trí.

### Tình huống D: Shallow clone thiếu base commit

CI dùng clone nông, lệnh `git merge-base` thất bại. Job vẫn tạo JSON có `0 findings` và đánh dấu xanh.

**Phân tích:** Đây là lỗi tiền điều kiện xác định diff, không phải báo cáo bảo mật hợp lệ. Pipeline nên lấy đủ lịch sử cần thiết hoặc fallback full scan/fail theo policy, đồng thời ghi rõ lý do.

### Tình huống E: Lỗi ở dependency đã có từ trước

Không có thay đổi source, nhưng dependency dễ bị tấn công mới được công bố.

**Phân tích:** SAST diff-only không phải cách bao phủ mọi thay đổi trong thông tin lỗ hổng. Cần **SCA** và các lượt scan định kỳ/rule update; đôi khi SAST rule mới cũng phát hiện đường sử dụng nguy hiểm, yêu cầu quét lại rộng. “Không có commit mới” không chứng minh rủi ro không đổi.

### Tình huống F: PR gate chỉ hiển thị vấn đề mới

Một báo cáo PR có “0 new alerts”, nhưng dashboard release vẫn có 12 alerts nghiêm trọng đã tồn tại từ trước.

**Phân tích:** Hai chỉ số trả lời câu hỏi khác nhau. PR gate có thể đáp ứng chính sách “không tạo thêm alert mới” mà release gate vẫn chưa đạt vì tồn đọng chưa được xử lý/đánh giá. Cần giữ backlog và người chịu trách nhiệm.

### Tình huống G: Incremental sai vì cache cũ

Một engine dùng cache được tạo từ rule version 1; job hiện tại chạy rule version 2 nhưng không invalidate. Báo cáo thấy ít lỗi hơn full scan version 2.

**Phân tích:** Cache key/invalidation chưa bao phủ thay đổi rule. Xóa hoặc vô hiệu hóa **cache của lượt phân tích liên quan** theo cơ chế công cụ, chạy lại full và sửa cấu hình cache; không dùng kết quả incremental cũ làm baseline.

## 15. Quy trình thực hành nhỏ

Hãy dùng **repository thử nghiệm được phép** có hai tệp Python và một scanner SAST đang cài. Không cần cố tình khai thác môi trường thật.

1. **Tạo baseline:** chạy full scan trên commit A, ghi tool/rule version và phạm vi, lưu báo cáo toàn bộ.
2. **Thêm một lỗi trong file mới:** viết hàm tạo truy vấn bằng nối chuỗi từ đầu vào request trong phạm vi test, tạo commit B.
3. **Quét theo diff:** xác định merge base và chạy công cụ trong chế độ phù hợp; ghi rõ nó đọc **tệp đổi** hay chỉ **hiển thị finding mới**.
4. **Quét full trên cùng commit B:** so sánh findings, vị trí và số tệp thực sự được phân tích.
5. **Đổi một hàm dùng chung trong commit C:** thay đổi logic kiểm tra đầu vào hoặc quyền nhưng không sửa file chứa sink; lặp lại diff/incremental/full nếu engine hỗ trợ.
6. **Đổi rule version:** giữ code nguyên, thêm/bật rule mới, xem cần invalidate cache hay không.
7. **Rà soát:** với cùng revision/rules, báo cáo incremental có giống full trong phạm vi được hứa hẹn không? Lỗi nào có thể bị diff-only bỏ sót? Baseline còn hợp lệ không?

Kết quả nên ghi thành bảng:

| Revision | Scope/mode | Tệp thực sự phân tích | Findings mới | Findings tổng | Lỗi phân tích/ghi chú |
| --- | --- | --- | --- | --- | --- |
| A | Full | Điền từ log | Điền | Điền | Baseline hợp lệ? |
| B | Diff/baseline | Điền từ log | Điền | Có thể không có số tổng | Giải thích “new” theo công cụ |
| B | Full | Điền từ log | So với A | Điền | Đối chiếu phạm vi |
| C | Incremental nếu hỗ trợ | Vùng bị ảnh hưởng | Điền | Điền | Cache/invalidation |
| C | Full | Toàn scope | So với B | Điền | Đối chiếu với incremental |

**Không điền sẵn kết quả khi chưa chạy.** Việc tự xác minh log, phạm vi và hành vi công cụ là mục tiêu quan trọng của bài thực hành.

## 16. Checklist chọn chế độ quét và đọc kết quả

- [ ] Đã xác định **mục tiêu**: phản hồi PR, kiểm kê release hay theo dõi nợ bảo mật?
- [ ] Đã ghi base/head revision, merge base và xử lý tình huống không tìm được diff?
- [ ] Đã phân biệt **input phân tích**, **cache**, **report filtering** và **baseline comparison**?
- [ ] Có theo dõi thay đổi liên hàm, thư viện dùng chung, auth, dependency, build và rule không?
- [ ] Nếu dùng incremental, đã kiểm tra **cache key, invalidation và fallback**?
- [ ] Nếu dùng diff-only, đã chấp nhận và ghi rõ giới hạn vùng mã không được kiểm?
- [ ] Có full scan trên main/release/định kỳ hoặc sau thay đổi lớn?
- [ ] Kết quả có lưu số module/file thật được phân tích, parser/extractor errors và tool/rule versions?
- [ ] Đã tách **new, existing, resolved, unmatched** trong báo cáo để tránh nhầm?
- [ ] Có regression test và xác minh bổ sung bằng DAST trên môi trường được phép khi finding liên quan hành vi runtime?

### Ghi nhớ

- **Full analysis** phân tích toàn bộ phạm vi khai báo tại một revision; thích hợp để tạo baseline và kiểm tra tổng thể.
- **Incremental analysis** tái sử dụng kết quả cũ **còn hợp lệ** rồi tính lại vùng thay đổi cùng các phụ thuộc cần thiết. Nó đòi hỏi nhận diện tác động và invalidation chính xác.
- **Changed-code scan** chọn tập input nhỏ hơn theo diff; nhanh nhưng có thể bỏ sót lỗi ở file không đổi hoặc quan hệ liên hàm.
- **Full scan + new-findings reporting** vẫn có thể phân tích toàn bộ rồi chỉ hiển thị cảnh báo mới. “Chỉ báo lỗi mới” **không** xác nhận “chỉ quét mã mới”.
- **Semgrep và CodeQL** có cách trích xuất, rule và baseline khác nhau theo phiên bản/chế độ. Cần xem metadata và phạm vi thực tế trước khi suy luận.
- **Chiến lược CI/CD tốt** kết hợp phản hồi PR nhanh, full scan trên các mốc quan trọng, quản lý baseline/finding cũ, fallback khi thiếu điều kiện và DAST để xác minh hành vi ứng dụng đang chạy.
