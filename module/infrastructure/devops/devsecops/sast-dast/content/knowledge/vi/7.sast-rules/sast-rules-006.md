# Xử lý nhánh điều kiện, giá trị hằng và đường đi không khả thi

Khi đánh giá một cảnh báo SAST, câu hỏi quan trọng không chỉ là **“có dữ liệu không tin cậy đi tới hàm nguy hiểm không?”**, mà còn là **“có đường thực thi hợp lệ nào cho phép dữ liệu đó tới hàm nguy hiểm không?”**. Một bộ phân tích chỉ ghép các đoạn luồng dữ liệu mà không xét điều kiện nhánh có thể báo lỗi trên đường **không thể xảy ra**. Ngược lại, nếu công cụ loại bỏ nhầm một nhánh phụ thuộc cấu hình runtime, lỗi thật có thể bị bỏ sót.

Bài thuộc chương **Quy tắc SAST** của module **DEVSECOPS_SAST_DAST**. Mục tiêu là hiểu cách điều kiện, giá trị hằng (*constant*) và đường đi không khả thi (*infeasible path*) tác động tới rule của Semgrep, truy vấn CodeQL và kết quả triage; biết viết ví dụ kiểm thử để giảm cảnh báo sai; và đối chiếu bằng chứng tĩnh với kiểm thử động có kiểm soát bằng ZAP/API test trong CI/CD.

## 1. Bắt đầu từ đường thực thi, không chỉ từ dòng mã

Trong phân tích tĩnh, các khái niệm thường liên quan gồm:

| Khái niệm | Ý nghĩa | Câu hỏi kiểm chứng |
|---|---|---|
| **AST – Abstract Syntax Tree** | Biểu diễn cú pháp như `if`, phép gán, lời gọi hàm | Có mẫu lệnh đáng chú ý trong mã không? |
| **CFG – Control-Flow Graph** | Biểu diễn những bước có thể nối tiếp nhau theo điều kiện, ngoại lệ, vòng lặp | Đường thực thi từ source tới sink đi qua nhánh nào? |
| **Dataflow** | Theo dõi giá trị được gán, chuyển, biến đổi và sử dụng | Giá trị ở sink phụ thuộc đầu vào nào? |
| **Taint analysis** | Đánh dấu đầu vào không tin cậy, theo dõi tới thao tác nhạy cảm | Source chưa được xử lý phù hợp có đến sink không? |
| **Constant propagation** | Suy luận giá trị hằng của biến/biểu thức trong một phạm vi | Điều kiện nào luôn đúng hoặc luôn sai? |
| **Path sensitivity** | Xét các điều kiện cần đồng thời đúng trên cùng đường thực thi | Những nhánh được ghép thành flow có mâu thuẫn nhau không? |
| **Reachability** | Xác định đoạn mã có thể đến được từ điểm bắt đầu trong các giả định xét | Đường báo lỗi có thể được kích hoạt không? |

SAST khác nhau về mức phân tích: rule dựa trên pattern có thể tìm lời gọi nguy hiểm mà **không cần hiểu nhánh**; bộ phân tích dataflow có thể nối biến qua nhiều hàm; một số truy vấn còn xét control flow, hằng số và ràng buộc đường đi. **Không nên mặc định Semgrep hay CodeQL luôn chứng minh được tính khả thi của mọi đường đi**: mức hỗ trợ phụ thuộc ngôn ngữ, engine, rule/query, mô hình thư viện và phiên bản công cụ.

### 1.1. CFG của một nhánh đơn giản

```python
def choose_mode(allow_debug: bool) -> str:
    if allow_debug:
        return "debug"
    return "release"
```

```mermaid
flowchart TD
    A["Bắt đầu"] --> B{"allow_debug?"}
    B -->|"True"| C["return debug"]
    B -->|"False"| D["return release"]
    C --> E["Kết thúc"]
    D --> E
```

Có hai đường đi, mỗi đường đi gắn với một **điều kiện đường đi** (*path condition*):

- Đường 1: `allow_debug = True`.
- Đường 2: `allow_debug = False`.

Hai đường có thể đều hợp lệ khi `allow_debug` là đầu vào boolean do runtime xác định. Nếu biết `allow_debug` là hằng `False` trong bản build được kiểm tra, chỉ một đường còn khả thi **trong giả định đó**.

### 1.2. Đường không khả thi là gì?

Một đường từ nút đầu đến nút cuối trên CFG gọi là **không khả thi** nếu **không có tập đầu vào và trạng thái hợp lệ nào** thỏa tất cả điều kiện trên đường đó trong phạm vi giả định. Ví dụ với `x` là số nguyên không thay đổi:

```python
def inspect(x: int) -> None:
    if x < 0:
        if x > 10:
            print("Không thể tới với số nguyên x")
```

Điều kiện đường đi là:

```text
x < 0  AND  x > 10
⇒ không tồn tại x kiểu int thỏa đồng thời
⇒ đường đến print là không khả thi
```

Điều này khác với **đường hiếm khi xảy ra**. Ví dụ `if is_admin and maintenance_mode` có thể hiếm trong production nhưng vẫn **khả thi** khi một quản trị viên thao tác lúc bảo trì.

## 2. Giá trị hằng và constant propagation

**Constant propagation** là việc suy ra một giá trị tại các điểm trong chương trình khi những phép gán dẫn tới đó có thể xác định. Cách suy luận có thể làm biến mất nhánh không khả thi và tránh lan truyền taint sai.

### 2.1. Literal hằng

```python
def query_user(conn, request):
    DEBUG = False
    if DEBUG:
        sql = "SELECT * FROM users WHERE id = " + request.args["id"]
        conn.execute(sql)
    return conn.execute("SELECT id FROM users WHERE id = ?", (42,))
```

Trong đúng ví dụ này, nhánh `if DEBUG` luôn sai vì `DEBUG` được gán literal `False` và không đổi. Rule pattern đơn giản nhìn thấy `conn.execute(sql)` với phép nối input vẫn có thể cảnh báo. Một bộ phân tích hiểu điều kiện hằng có cơ sở loại đường đó khỏi tập đường thực thi **của phiên bản mã được phân tích**.

Tuy vậy, không nên **đóng một cảnh báo bảo mật chỉ vì tên biến là DEBUG**. Nếu giá trị thực được đọc từ environment, command-line argument, feature flag hoặc hệ thống cấu hình, nó có thể khác theo môi trường.

### 2.2. Hằng được suy ra qua biểu thức

```python
def get_label():
    limit = 2 * 5
    threshold = limit - 1
    if threshold > 20:
        return "unreachable-for-these-constants"
    return "normal"
```

Nếu các phép toán có ngữ nghĩa rõ và không có tác dụng phụ, bộ phân tích có thể suy ra `limit = 10`, `threshold = 9`, nên `threshold > 20` luôn sai. Nhưng với phép toán có overflow, loại số khác nhau, toán tử được overload hay dữ liệu nhận từ runtime, kết luận có thể thay đổi. Hãy **giữ rõ giả định về ngôn ngữ và kiểu dữ liệu** trong báo cáo.

### 2.3. Constant folding khác constant propagation

- **Constant folding:** rút gọn biểu thức hằng ngay tại chỗ, ví dụ `2 * 5` thành `10`.
- **Constant propagation:** lan truyền một giá trị đã biết qua các phép gán và điểm dùng, ví dụ biết `limit = 10` thì thay giá trị của `limit` ở điều kiện tiếp theo.
- **Dead code elimination:** loại đoạn mã không còn có thể chạy; thường là tối ưu hóa compiler, không nên đồng nhất với việc scanner đã hiểu mọi đường không khả thi.

Phân tích SAST có thể dùng thông tin hằng mà không thực sự sửa source code hoặc chạy compiler tối ưu hóa.

### 2.4. Giá trị “trông giống hằng” nhưng phụ thuộc runtime

```python
import os

MODE = os.getenv("APP_MODE", "safe")

def process(conn, request):
    if MODE == "legacy":
        sql = "SELECT * FROM users WHERE id = " + request.args["id"]
        return conn.execute(sql)
    return conn.execute(
        "SELECT * FROM users WHERE id = ?",
        (request.args["id"],)
    )
```

`MODE` có thể luôn bằng `"safe"` trong **một môi trường staging cụ thể**, nhưng code hỗ trợ `"legacy"` ở nơi khác. Nếu rule tắt cảnh báo dựa trên giá trị mặc định `"safe"` sẽ có nguy cơ **false negative**. Nên ghi kết luận chính xác: “nhánh legacy không được kích hoạt trong bản cấu hình đã kiểm thử”, không diễn giải thành “mã không có rủi ro SQL injection”.

**Mã không chạy ở staging hôm nay** vẫn có thể chạy khi deploy theo profile khác, khi đổi biến môi trường hoặc qua cờ tính năng.

## 3. Sự liên hệ giữa điều kiện nhánh và luồng taint

Với một cảnh báo injection, mô hình thường là:

```text
source (đầu vào không tin cậy)
   ↓
phép gán / truyền tham số
   ↓
điều kiện kiểm tra, nhánh, hàm xử lý
   ↓
sink (thao tác nhạy cảm)
```

Vấn đề đặt ra: có **cùng một đường thực thi hợp lệ** vừa lấy dữ liệu từ source, vừa chuyển dữ liệu đó tới sink mà chưa qua cơ chế bảo vệ phù hợp hay không?

### 3.1. Đường taint giả do hai nhánh mâu thuẫn

```python
import subprocess

def run_action(request, is_guest: bool):
    if is_guest:
        command = request.args["command"]
    else:
        command = "echo ready"

    if not is_guest:
        subprocess.run(command, shell=True)
```

Nhìn riêng dataflow, `command` có hai nguồn: input từ request và chuỗi hằng. Nếu engine **gộp trạng thái hai nhánh** mà không xét mối tương quan với `is_guest`, nó có thể kết nối:

```text
request.args["command"]
    → command
    → subprocess.run(command, shell=True)
```

Nhưng để input request đi tới `subprocess.run`, phải đồng thời thỏa:

```text
is_guest = True   (để command nhận đầu vào request)
is_guest = False  (để vào nhánh gọi subprocess.run)
⇒ True AND False ⇒ đường đi không khả thi
```

Ở đây, `is_guest` là cùng một tham số boolean và **không đổi giá trị** giữa hai điều kiện. Kết luận không áp dụng nguyên xi nếu code sau này gán lại `is_guest`, dùng hai lần gọi hàm có trạng thái thay đổi, hoặc phát sinh side effect khác.

**Lưu ý bảo mật:** `subprocess.run(..., shell=True)` vẫn có thể bị cấm bởi chính sách secure coding, kể cả khi chuỗi hằng `"echo ready"` không chịu điều khiển từ người dùng. Phát hiện “có dùng shell” khác với phát hiện “command injection do input request”. Không nên trộn hai loại rule.

### 3.2. Luồng thực sự khả thi

Nếu thay điều kiện cuối thành `if is_guest`:

```python
import subprocess

def run_action_vulnerable(request, is_guest: bool):
    if is_guest:
        command = request.args["command"]
    else:
        command = "echo ready"

    if is_guest:
        subprocess.run(command, shell=True)
```

Lúc này điều kiện cho đường input → sink là `is_guest = True AND is_guest = True`, **có nghiệm**. Đường dữ liệu không tin cậy thực sự có thể đi vào shell. Một hướng sửa là chuyển sang **tập lệnh tin cậy đã định nghĩa sẵn** và gọi process bằng danh sách tham số với `shell=False` theo API phù hợp, đồng thời kiểm soát quyền thực hiện hành động.

### 3.3. Nhánh guard có thể chặn đường nguy hiểm

```python
import subprocess

SAFE_ACTIONS = {
    "status": ["git", "status"],
    "version": ["git", "--version"]
}

def execute_action(action: str):
    argv = SAFE_ACTIONS.get(action)
    if argv is None:
        raise ValueError("Unsupported action")

    return subprocess.run(argv, shell=False, check=True)
```

Ví dụ này cho phép chọn **một trong các lệnh cố định** dựa trên khóa `action`; input không được ghép trực tiếp vào shell command. Đây là một thiết kế hạn chế rủi ro command injection. Tuy nhiên, quyền chạy process và tác động của các lệnh được cho phép vẫn phải được đánh giá: **allowlist không thay thế authorization**.

Một rule mô hình hóa chính xác API `subprocess.run(argv, shell=False)` có thể tránh báo cùng loại command injection như lời gọi `shell=True` với chuỗi điều khiển bởi request. Khả năng suy luận điều này phải được xác minh với **test rule** cho engine và phiên bản đang dùng.

## 4. Nhạy theo đường đi (path-sensitive) và không nhạy theo đường đi

### 4.1. Phân tích không nhạy theo đường đi

Bộ phân tích có thể gộp thông tin ở điểm hợp nhất CFG (*join point*):

```text
if is_guest:
    command = TAINTED
else:
    command = CONSTANT

# Gộp trừu tượng:
command ∈ {TAINTED, CONSTANT}
```

Khi đến `if not is_guest: sink(command)`, nếu engine không còn giữ tương quan giữa `is_guest` và nguồn của `command`, nó vẫn có thể báo taint tại sink.

Đây là **đánh đổi giữa khả năng mở rộng và độ chính xác**. Phân tích kiểu này thường nhanh hơn, nhưng dễ có **false positive** trên đường mà hai điều kiện loại trừ nhau.

### 4.2. Phân tích nhạy theo đường đi

Bộ phân tích nhạy đường đi lưu hoặc tái tạo **ràng buộc của từng nhánh**:

```text
Đường A:
  is_guest
  command = request_input
  not is_guest
  ⇒ unsatisfiable (không có nghiệm)

Đường B:
  not is_guest
  command = "echo ready"
  not is_guest
  ⇒ satisfiable (có nghiệm, nhưng command là hằng)
```

Trong các giới hạn mô hình, engine có thể loại đường A khỏi cảnh báo taint. Tuy nhiên **path-sensitive không đồng nghĩa có thể chứng minh mọi chương trình**: vòng lặp, đệ quy, concurrency, reflection, native code, dữ liệu external và thuật toán phức tạp khiến số đường và điều kiện tăng rất nhanh.

### 4.3. Symbolic execution và path constraints

Một số kỹ thuật phân tích dùng **giá trị tượng trưng** và bộ giải ràng buộc để hỏi liệu một đường có thể tồn tại. Ví dụ:

```text
Giả sử x là int:
P = (x >= 100) AND (x < 0)
SAT(P) = false

Q = (x >= 100) AND (x < 500)
SAT(Q) = true, ví dụ x = 200
```

Kết quả phụ thuộc **giả định kiểu, phạm vi số, mô hình thư viện, dữ liệu ngoại vi và trạng thái bộ nhớ**. “Solver tìm được nghiệm” trong một mô hình trừu tượng là bằng chứng gợi ý đường khả thi; vẫn cần hiểu input có đi qua hệ thống thật và quyền truy cập phù hợp không.

### 4.4. Ba trường hợp không được đánh đồng

| Trường hợp | Ví dụ | Cách ghi nhận |
|---|---|---|
| **Không khả thi theo ngôn ngữ/logic** | `if x > 5 and x < 0` với `x: int` không đổi | Đường mâu thuẫn; có thể loại nếu chứng minh được |
| **Không tới được trong một cấu hình** | `if MODE == "legacy"` khi staging đặt `MODE=safe` | Không kích hoạt ở cấu hình đang xét; vẫn xem xét build khác |
| **Chưa quan sát thấy trong thử nghiệm** | Scanner DAST không kích hoạt nhánh admin | **Coverage gap**, chưa chứng minh nhánh không khả thi |

Đặc biệt, “không thấy DAST phát hiện gì” **không phải bằng chứng** loại bỏ một đường tiềm ẩn mà SAST báo.

## 5. Condition guard, validation và sanitizer: phân biệt đúng vai trò

Một nhánh có thể kiểm tra **kiểu dữ liệu**, **nguồn dữ liệu**, **quyền truy cập** hoặc **giá trị an toàn cho một sink cụ thể**. Không phải mọi điều kiện `if` đều làm dữ liệu trở nên an toàn.

### 5.1. Validation kiểu dữ liệu

```python
def get_account(conn, user_id_text: str):
    if not user_id_text.isascii() or not user_id_text.isdecimal():
        raise ValueError("Invalid ID")

    user_id = int(user_id_text)
    return conn.execute(
        "SELECT id, name FROM accounts WHERE id = ?",
        (user_id,)
    )
```

Ở đây `isascii()` và `isdecimal()` ràng buộc định dạng trước khi chuyển kiểu, còn **truy vấn tham số hóa** bảo vệ cấu trúc SQL. Nên dùng API query an toàn thay vì cố “lọc hết ký tự nguy hiểm” theo những danh sách không đầy đủ.

Nếu rule phân tích `user_id_text` đi tới sink mà không nhận biết `conn.execute(..., (?,))` dùng bind parameter, nó có thể báo sai. Ngược lại, nếu rule coi mọi hàm bắt đầu bằng `validate` là sanitizer cho SQL, XSS và command injection, nó dễ bỏ sót lỗi thật.

### 5.2. Guard phân quyền

```python
def read_order(current_user, order_service, order_id):
    order = order_service.get(order_id)

    if order.tenant_id not in current_user.allowed_tenants:
        raise PermissionError("Not authorized")

    return order.to_public_dict()
```

Ràng buộc kiểm tra quyền nằm trên đường trả dữ liệu. Tuy nhiên phải xác minh:

- `allowed_tenants` đến từ danh tính và quyền đã được server xác thực, **không lấy trực tiếp từ request**.
- Không có nhánh khác trả dữ liệu trước khi guard.
- Không có side effect nhạy cảm xảy ra trước khi kiểm tra quyền.
- Các thao tác list/search/update/delete cũng có kiểm tra tương đương.

Một rule chỉ xem `get(order_id)` có thể gắn cờ “IDOR” mà bỏ qua guard, tạo false positive; nhưng một rule giả định có guard ở mọi handler khác lại có nguy cơ false negative. **Tính khả thi phải đánh giá trên đúng đường có dữ liệu nhạy cảm.**

### 5.3. Guard bị đặt sai nhánh

```python
def broken_check(user, payload):
    if user.is_admin:
        audit("privileged access")
    apply_sensitive_change(payload)
```

Việc có `if user.is_admin` không bảo vệ lời gọi `apply_sensitive_change`, vì lệnh này nằm **sau điểm hợp nhất hai nhánh** và chạy bất kể `user.is_admin` đúng hay sai. Một rule chỉ tìm “trong hàm có kiểm tra is_admin” sẽ tạo kết luận sai.

Cách thiết kế đúng phải bảo đảm mọi đường tới thao tác nhạy cảm đều đã qua kiểm tra quyền bắt buộc và chặn khi không thỏa; trong thuật ngữ CFG, điều kiện chặn phù hợp cần **chi phối (dominate)** đường tới sink hoặc có cơ chế tương đương được kiểm chứng.

### 5.4. Không nhầm lọc dữ liệu với loại bỏ nhánh

| Cơ chế | Nó chứng minh điều gì? | Nó không tự chứng minh |
|---|---|---|
| `if not is_numeric: return` | Chỉ chuỗi đủ điều kiện đi tiếp | Truy vấn SQL ghép chuỗi an toàn trong mọi tình huống |
| `if not authorized: raise` | Một nhánh không được đi tiếp nếu guard đúng và không bị bypass | Mọi endpoint đều được guard bao phủ |
| HTML escaping | Bảo vệ nội dung theo ngữ cảnh HTML đã được escape | SQL/OS command injection đã được loại bỏ |
| SQL bind parameter | Giá trị dữ liệu không làm thay đổi cấu trúc câu SQL theo cơ chế bind phù hợp | Authorization và logic nghiệp vụ đã đúng |
| `if DEBUG: ...` | Có điều kiện cấu hình trước khi thực thi | DEBUG không bao giờ được bật ở mọi môi trường |

## 6. Những trường hợp làm suy luận đường đi phức tạp

### 6.1. Biến bị gán lại giữa hai phép kiểm

```python
def changed_flag(request, enabled: bool):
    if enabled:
        value = request.args["command"]
    else:
        value = "echo ready"

    enabled = True

    if enabled:
        run_command(value)
```

Trong ví dụ này, kết luận “nhánh đầu True thì nhánh sau False” **không còn đúng**: biến `enabled` được gán lại. Đường từ request tới `run_command` có thể khả thi. SAST không theo dõi các phép gán một cách chính xác có thể loại nhầm cảnh báo.

### 6.2. Hai lần gọi hàm có kết quả khác nhau

```python
if feature_flags.enabled("legacy"):
    candidate = request.args["value"]

if feature_flags.enabled("legacy"):
    use(candidate)
```

Không thể mặc định hai lần gọi hàm trả cùng giá trị. Feature flag có thể thay đổi, cache hết hạn hoặc trạng thái bên ngoài bị cập nhật. Ngoài ra, ví dụ còn có thể gặp biến chưa được gán ở đường thực thi khác; cần đánh giá theo ngữ nghĩa ngôn ngữ và code thật.

Để một điều kiện được coi là ổn định, phải chứng minh rõ trạng thái hoặc dùng một snapshot có phạm vi xác định. **Không coi hàm tên `isSafe()` là hằng nếu chưa biết side effect và đầu vào.**

### 6.3. Exception, return và finally

```python
def use_value(user_input: str):
    try:
        if user_input == "":
            return
        process(user_input)
    finally:
        record_audit_event()
```

Nhánh `return` không đi tới `process`, nhưng `finally` vẫn được thực thi trong các trường hợp phù hợp của Python. Công cụ thiếu mô hình exception/finally có thể nhầm đường thực thi hoặc đánh giá sai tác dụng phụ.

Với Java, Kotlin hay JavaScript, còn có các tình huống tương đương với `try/catch/finally`, early return và exception path; hãy kiểm tra đúng ngữ nghĩa ngôn ngữ được phân tích.

### 6.4. Vòng lặp và trạng thái

```python
def consume(items):
    safe = True
    for item in items:
        if item == "unsafe":
            safe = False
    if safe:
        run_safe_operation()
```

Tính khả thi của nhánh cuối phụ thuộc toàn bộ tập `items` và cách vòng lặp chạy. Nếu container/dữ liệu có thể thay đổi trong quá trình xử lý, phân tích còn phức tạp hơn. Vì số đường tăng nhanh, scanner có thể dùng tóm tắt, widening hoặc giới hạn phân tích; đây là giới hạn bình thường của phân tích tĩnh quy mô lớn.

### 6.5. Compiler flag và bản build

Ví dụ Java:

```java
static final boolean LEGACY_MODE = false;

void handle(String input) {
    if (LEGACY_MODE) {
        executeLegacy(input);
    }
}
```

Khi `LEGACY_MODE` là **compile-time constant** được Java hiểu rõ, nhánh bị vô hiệu trong artifact tương ứng. Nhưng nếu code đổi sang giá trị lấy từ properties, database hoặc feature flag, nhánh có thể chạy. Nếu có nhiều variant/build profile, phải ghi **artifact và cấu hình** của kết luận, không chỉ ghi một dòng source.

## 7. Viết và kiểm thử rule Semgrep liên quan nhánh điều kiện

Semgrep hỗ trợ cách kiểm tra theo mẫu cú pháp và các chế độ phân tích khác tùy phiên bản/engine/ngôn ngữ. Để hiểu khác biệt giữa **rule theo mẫu** và **chứng minh exploitability**, bắt đầu bằng một rule có chủ đích đơn giản.

### 7.1. Rule pattern tìm `shell=True`

```yaml
rules:
  - id: python-subprocess-shell-review
    languages: [python]
    severity: WARNING
    message: "Rà soát subprocess.run với shell=True và nguồn command"
    pattern: subprocess.run($CMD, shell=True)
```

Rule minh họa chỉ khớp một dạng lời gọi `subprocess.run` **với cách viết tham số cụ thể**. Nó không tuyên bố rằng `$CMD` đến từ user, cũng không chứng minh nhánh chứa lời gọi có thể thực thi. Các biến thể thêm keyword argument, alias import, wrapper riêng hoặc API subprocess khác có thể cần rule bổ sung.

Đầu vào thử nghiệm:

```python
import subprocess

def constant_command():
    subprocess.run("echo ready", shell=True)  # Pattern có thể match; input hằng.

def flagged_branch(command, enabled):
    if False:
        subprocess.run(command, shell=True)    # Mã không khả thi trong ví dụ.

def dynamic_command(request):
    subprocess.run(request.args["command"], shell=True)  # Input không tin cậy.
```

Với pattern đúng như trên, cả ba lời gọi có thể được match về **cấu trúc cú pháp**, dù mức rủi ro khác nhau. Đây là **đặc tính thiết kế rule**, không nhất thiết là bug của scanner. Nếu mục tiêu chỉ là “liệt kê mọi chỗ dùng shell”, match chuỗi hằng vẫn hữu ích. Nếu mục tiêu là “phát hiện command injection có thể khai thác”, cần một phân tích dataflow/taint và reachability phù hợp.

### 7.2. Không lạm dụng loại trừ theo chuỗi điều kiện

Có thể xuất hiện đề xuất: “Nếu code có `if DEBUG` thì không báo lỗi”. Đây là cách xử lý sai nếu:

- `DEBUG` không thật sự là constant.
- `if DEBUG` không phải guard của lời gọi nguy hiểm.
- Guard có nhánh `else` vẫn tới sink.
- Giá trị DEBUG khác ở bản build/tenant/môi trường khác.
- Một hàm được gọi trong condition gây side effect hoặc exception.

Chỉ tạo ngoại lệ nếu có **điều kiện và phạm vi rõ ràng**, bằng chứng hành vi không khả thi và quy trình xem lại. Không tắt một rule trên toàn repository vì một phát hiện nằm trong `if False`.

### 7.3. Lập test rule theo ma trận positive/negative

| Test fixture | Rủi ro thực tế theo giả định | Kỳ vọng với rule pattern ở trên | Kỳ vọng với rule injection chuyên sâu |
|---|---|---|---|
| `subprocess.run("echo ready", shell=True)` | Không có input user vào command; vẫn cần review chính sách dùng shell | Match | Có thể không báo “user-input command injection” |
| Lệnh nằm dưới `if False` | Không thể thực thi trong phiên bản mã đó | Match | Nên được loại nếu engine chứng minh unreachable |
| Input user đi trực tiếp vào `shell=True` | Có nguy cơ command injection rõ ràng | Match | Cần phát hiện nếu có model tương ứng |
| Hai nhánh `flag` và `not flag` loại nhau | Đường input → sink không khả thi nếu flag không đổi | Match sink | Nên giảm false positive khi có hỗ trợ path condition |
| Input vào `subprocess.run([fixed_command, arg], shell=False)` | Không dùng shell; còn cần review tham số và quyền | Không match | Phân tích theo API/command cụ thể |
| Gọi `run` qua alias hoặc wrapper | Tùy implementation; có thể đáng ngại | Có thể bỏ sót | Cần model wrapper/call graph |

**Kỳ vọng với rule chuyên sâu là mục tiêu kiểm thử**, không phải bảo đảm rằng một phiên bản Semgrep cụ thể đã có đầy đủ path-sensitive reasoning. Chạy fixture thực tế, đọc output rồi ghi giới hạn của engine/rule đang dùng.

### 7.4. Khi nào nên dùng taint rule?

Nếu mục tiêu là input người dùng được đưa vào API nguy hiểm, định nghĩa cần có:

- **Sources:** dữ liệu nhận từ HTTP request, message queue, CLI argument hoặc nguồn không tin cậy thực tế.
- **Propagators:** phép gán và lời gọi cần theo dõi.
- **Sinks:** API nguy hiểm đúng overload và ngữ cảnh.
- **Sanitizers:** biện pháp xử lý *thực sự có hiệu quả* đối với rủi ro, tránh sanitizer quá rộng.
- **Test cases:** input vào sink qua nhánh khả thi, nhánh mâu thuẫn, giá trị hằng, wrapper, điều kiện thay đổi runtime.

Semgrep có chế độ taint với cú pháp cấu hình riêng; cần dựa trên **tài liệu đúng phiên bản** và chạy bộ test rule, không mặc định rule taint là solver tổng quát cho path feasibility.

## 8. Phân tích CodeQL: cấu trúc, dataflow và tính khả thi

CodeQL cho phép viết query dựa trên mô hình cú pháp và thư viện phân tích theo từng ngôn ngữ. Khi làm việc với điều kiện nhánh:

1. **AST query** tìm cấu trúc `if` hoặc lời gọi nguy hiểm là bước đầu.
2. **Control-flow analysis** có thể xác định các đường, điều kiện và quan hệ chi phối trong mô hình hỗ trợ.
3. **Dataflow/taint query** nối dữ liệu qua các biểu thức và lời gọi bằng model phù hợp.
4. **Path query** thường trình bày các bước truyền dữ liệu hỗ trợ việc triage, nhưng **đường dataflow được hiển thị không tự động là bằng chứng rằng mọi path condition đều khả thi**.
5. Kiểm tra ràng buộc thực tế, constant và runtime assumptions trước khi kết luận.

### 8.1. Hai truy vấn có câu hỏi khác nhau

```text
Truy vấn A (tìm mã cần review):
  Có lời gọi API thực thi shell với tùy chọn cho phép shell không?

Truy vấn B (phát hiện command injection):
  Có dữ liệu không tin cậy từ input đi tới shell command
  qua một đường khả thi mà không qua bảo vệ phù hợp không?
```

Truy vấn A có thể được giải bằng mẫu cú pháp và hợp lệ khi báo cả chuỗi hằng. Truy vấn B cần hiểu source, propagation, sink, guard và điều kiện đường đi; độ phức tạp lớn hơn. **Không nên sửa truy vấn A để “không báo hằng” nếu yêu cầu ban đầu là audit việc dùng shell**.

### 8.2. Mã số lượng lớn và giới hạn tính khả thi

Khi kiểm thử CodeQL theo quy trình của tổ chức:

- Ghi đúng **query pack**, version, language, model library và commit/build dùng để tạo database.
- Bảo đảm đường source/sink thực có trong database và được extractor xử lý.
- Dùng bộ test query chứa ca đối chứng: nhánh reachable, nhánh impossible, feature flag, aliasing và hàm wrapper.
- So sánh **kết quả query với kỳ vọng đã lập**; không diễn giải “tool không báo” là solver đã chứng minh an toàn.
- Nếu rule mới giảm cảnh báo sai, thử lại ca dương để tránh tạo **false negative**.

Không nên giả định tất cả truy vấn CodeQL có cùng chiến lược path sensitivity, hoặc một query tự xây sẽ hoạt động giống bộ truy vấn mặc định. Khi cần hành vi cụ thể, kiểm tra tài liệu API CodeQL và thực nghiệm trên fixture với **phiên bản đang dùng**.

## 9. Quy trình triage một cảnh báo có nhánh điều kiện

Giả sử SAST báo **“User input reaches subprocess with shell=True”**. Trước khi xác nhận hoặc suppress, theo dõi các bước sau:

| Bước | Câu hỏi | Bằng chứng cần có |
|---|---|---|
| **1. Xác định mục tiêu rule** | Rule phát hiện việc dùng API hay phát hiện injection khả thi? | Rule ID, message, query/rule code và version |
| **2. Xác nhận source** | Giá trị từ user hay hằng được tin cậy? | Dòng source và nơi gán ban đầu |
| **3. Lần theo flow** | Các giá trị đi qua biến, hàm, wrapper nào? | Trace, code liên quan và kiểu dữ liệu |
| **4. Vẽ điều kiện nhánh** | Những điều kiện nào cần đồng thời đúng để input tới sink? | CFG đơn giản hoặc path conditions |
| **5. Kiểm tra hằng** | Biến cố định ở compile time, build hay runtime? | Định nghĩa constant, feature flag, cấu hình deploy |
| **6. Kiểm tra khả thi** | Các điều kiện có mâu thuẫn, có gán lại hoặc side effect không? | Bảng nhánh, test hoặc chứng minh logic nhỏ |
| **7. Kiểm tra bảo vệ** | Guard/sanitizer đúng loại rủi ro và bao phủ sink không? | Source, policy, kết quả test |
| **8. Xác minh động** | Đường có kích hoạt trong môi trường có quyền và dữ liệu giả không? | Test với điều kiện an toàn, log đã che dữ liệu |
| **9. Kết luận** | True positive, false positive, inconclusive hay coverage gap? | Ticket nêu giả định, kết quả và giới hạn |
| **10. Phòng hồi quy** | Có test đảm bảo rule và code không tái lỗi? | Test rule, regression test và scan lại |

### 9.1. Ví dụ báo cáo triage đủ ngữ cảnh

```yaml
findingId: SAST-CMD-017
rulePurpose: "User-controlled command may reach shell"
source: "request.args['command']"
sink: "subprocess.run(command, shell=True)"
pathConditions:
  - "is_guest == true for tainted assignment"
  - "is_guest == false for sink call"
assumptions:
  - "is_guest is one immutable boolean parameter"
  - "no reassignment or side-effect changes the condition"
assessment: FALSE_POSITIVE_FOR_USER_INPUT_INJECTION
otherConcern: "shell=True still requires independent policy review"
evidence: "source review and branch-condition test"
followUp: "retain regression case for correlated conditions"
```

Đây là báo cáo **minh họa**. Nếu `is_guest` được cập nhật giữa các nhánh, điều kiện có thể thay đổi và kết luận phải được đánh giá lại. Trong hệ thống thật, lưu commit, bản build, dữ liệu kiểm thử, owner và yêu cầu bảo mật liên quan.

### 9.2. Khi không chứng minh được đường khả thi hoặc không khả thi

**Không đoán.** Với reflection, concurrency, native call, feature flag hay điều kiện phức tạp, đánh dấu `INCONCLUSIVE` và mô tả dữ kiện còn thiếu. Sau đó bổ sung code review, cấu hình runtime, test có thể tái hiện và mô hình rule phù hợp.

Dễ mắc sai lầm khi đồng nhất “chưa tạo được request kích hoạt” với “đường không khả thi”: DAST có thể thiếu quyền đăng nhập, thiếu endpoint, feature flag hoặc dữ liệu để chạm tới nhánh.

## 10. Phối hợp DAST, unit test và kiểm tra theo môi trường

SAST xem các đường **có thể** xảy ra trong mô hình code; DAST như OWASP ZAP chỉ quan sát phản hồi trên **bản ứng dụng đã triển khai, endpoint và danh tính mà nó thực sự truy cập**.

### 10.1. Mỗi kỹ thuật đóng góp loại bằng chứng gì?

| Kỹ thuật | Bằng chứng mạnh | Giới hạn |
|---|---|---|
| **Semgrep pattern** | Lời gọi/cấu trúc cần review nằm tại file/dòng cụ thể | Có thể không xét taint và điều kiện đường đi |
| **SAST dataflow/CodeQL** | Source → propagation → sink theo mô hình ngôn ngữ/framework | Đường dataflow chưa chắc đồng nghĩa đường khai thác khả thi |
| **Unit test** | Hành vi của nhánh với dữ liệu và cờ đã cho | Không kiểm tra tất cả state hoặc config |
| **Integration/API test** | Mã chạy qua middleware/service thật ở môi trường kiểm thử | Bị giới hạn bởi fixture, quyền và bản build |
| **DAST/ZAP** | Request/response, header và hành vi quan sát được | Scanner không tự khám phá mọi nhánh ẩn, không xác định nguyên nhân mã nguồn |

### 10.2. Bộ test tối thiểu cho ví dụ nhánh mâu thuẫn

Với `run_action(request, is_guest)` ở mục 3:

1. `is_guest=True`: đầu vào giả được gán vào `command`; nhánh gọi shell phải **không chạy**.
2. `is_guest=False`: câu lệnh sử dụng giá trị hằng `"echo ready"`; **không có dữ liệu request** đi vào lời gọi.
3. Đổi thành `run_action_vulnerable`: ca `is_guest=True` phải được rule injection phù hợp phát hiện ở mức mã.
4. Thay nguồn bằng cấu hình runtime hoặc gán lại cờ: phân tích lại, không dùng kết luận “nhánh mâu thuẫn” cũ.

Trong môi trường thử nghiệm, có thể **mock** lời gọi `subprocess.run` để ghi đối số thay vì thực thi process thật. Mục tiêu là kiểm tra nhánh và dữ liệu truyền vào sink, không cần dùng lệnh nguy hiểm hay payload khai thác. Nếu muốn kiểm chứng một lỗi web đang chạy, chỉ thực hiện phép thử trong phạm vi được cấp phép với dữ liệu giả, lưu request/response đã che thông tin nhạy cảm.

## 11. Đưa việc kiểm chứng nhánh và hằng vào CI/CD

Một rule có ít false positive hơn chỉ thực sự hữu ích nếu vẫn bắt được đường lỗi khả thi sau khi thay code, rule hoặc engine.

```mermaid
flowchart TD
    A["Thay mã / thay rule"] --> B["Chạy unit tests\nnhánh, guard, giá trị hằng"]
    B --> C["Chạy rule fixtures\nca dương và ca âm"]
    C --> D["SAST Semgrep / CodeQL\nđúng source và config"]
    D --> E["Triage alerts\nsource-flow-sink-path"]
    E --> F["Deploy staging\nnếu cần kiểm chứng runtime"]
    F --> G["API test / ZAP có kiểm soát"]
    G --> H["Đánh giá kết quả và quality gate"]
```

### 11.1. Trường hợp nên có fixture hồi quy

| Fixture | Vì sao cần |
|---|---|
| Nhánh `if False`/`if (false)` | Đo phản ứng của rule trước code không chạy |
| Nhánh mâu thuẫn `flag` và `not flag` | Phát hiện false positive do mất tương quan |
| Cờ bị gán lại giữa hai nhánh | Chống false negative do giả định sai về hằng |
| Feature flag từ environment | Kiểm tra bản phân tích không xem default thành bất biến mọi môi trường |
| Guard nằm sau sink | Bảo đảm rule không nhầm kiểm soát quyền là bảo vệ đủ |
| Guard ở nhánh `if` không bao phủ `else` | Phát hiện đường bypass vẫn khả thi |
| Input đi thẳng tới sink | Chống rule bị làm quá chặt rồi bỏ sót |
| Tham số được bind an toàn | Kiểm tra rule phân biệt API an toàn với nối chuỗi nguy hiểm |

### 11.2. Khi nào quality gate nên chặn?

- Phát hiện injection/authorization mới được **xác minh là khả thi** theo chính sách chất lượng của dự án.
- Rule/query quan trọng không còn phát hiện canary dương sau một thay đổi.
- SAST thiếu source hoặc lỗi trích xuất khiến không thể đánh giá các đường quan trọng.
- Test nhánh/kiểm tra quyền hồi quy thất bại.
- Có phát hiện mới **chưa đủ dữ kiện** nhưng policy yêu cầu triage trước phát hành.

Không nên dùng `0 findings` làm tiêu chí duy nhất. Khi tăng path sensitivity để giảm nhiễu, cần so sánh số alert giảm với **test dương vẫn phát hiện được lỗi thật**; nếu chỉ giảm cảnh báo mà làm mất đường nguy hiểm thì đó là suy giảm hiệu quả.

### 11.3. Mẫu kết quả kiểm chứng rule

```yaml
ruleId: python-subprocess-shell-review
tool: Semgrep
sourceCommit: abc1234
ruleVersion: 1.2
fixtures:
  directTaintedInput:
    expected: "Pattern match; injection validation separate"
    observed: "Match"
  unreachableIfFalse:
    expected: "Pattern match for syntax-only rule"
    observed: "Match"
  constantShellCommand:
    expected: "Pattern match for syntax-only rule"
    observed: "Match"
  correlatedBranches:
    expected: "Requires path-aware evaluation for injection rule"
    observed: "Not evaluated by this pattern-only rule"
reviewOutcome: "Pattern audit behavior matches intended scope"
```

Đây là **số liệu minh họa**, không phải bản ghi scanner đã chạy. Khi CI tạo báo cáo thật, ghi ID chính xác, tập file scan, version công cụ và kết quả thực tế từ job. Đừng điền sẵn `PASS` cho kiểm tra mà pipeline không thực hiện.

## 12. Bài tập thực hành

### Bài 1 — Chứng minh đường không khả thi

Đọc code:

```python
def handle(x: int):
    if x < 0:
        if x >= 100:
            dangerous_operation()
```

**Câu hỏi:** đường tới `dangerous_operation()` có khả thi không? Điều kiện nào cần đúng?

**Đáp án gợi ý:** cần `x < 0 AND x >= 100`, không có nghiệm với `x` là số nguyên giữ nguyên. Nếu scanner báo đường này, có thể là cảnh báo do phân tích chưa xét path condition. Vẫn phải xác minh kiểu dữ liệu và logic trước khi suppress.

### Bài 2 — Hằng compile time hay runtime?

```python
import os
ALLOW_LEGACY = os.getenv("ALLOW_LEGACY") == "true"

if ALLOW_LEGACY:
    run_legacy_handler()
```

**Câu hỏi:** có thể loại nhánh legacy vì máy phát triển đặt biến môi trường là `false` không?

**Đáp án gợi ý:** Không. Giá trị phụ thuộc environment. Chỉ khẳng định nhánh không kích hoạt với cấu hình cụ thể đã kiểm chứng; phải xem các môi trường được hỗ trợ, điều kiện deploy và quyền bật cờ.

### Bài 3 — Sai lầm khi gộp hai nhánh

```python
def dispatch(input_value, flag: bool):
    if flag:
        data = input_value
    else:
        data = "constant"

    if not flag:
        sensitive_sink(data)
```

**Câu hỏi:** input người dùng có thể tới sink không khi `flag` không đổi? Nếu gán `flag = False` ngay trước điều kiện thứ hai thì sao?

**Đáp án gợi ý:** ban đầu đường tainted cần `flag AND NOT flag`, không có nghiệm; khi gán lại `flag=False`, đường dữ liệu từ nhánh `flag=True` **có thể** đi tới sink. Việc coi điều kiện bất biến sẽ tạo false negative.

### Bài 4 — Guard chưa đủ

```python
def change_account(user, account):
    if user.is_admin:
        log("admin action")
    account.balance = 0
    save(account)
```

**Câu hỏi:** `if user.is_admin` có bảo vệ thao tác thay đổi tài khoản không?

**Đáp án gợi ý:** Không. Lệnh thay đổi chạy sau điểm hợp nhất nhánh nên chạy cả với người không phải admin. Cần đặt kiểm tra quyền và trả lỗi trước thao tác, đồng thời kiểm tra quyền **trên tài khoản cụ thể**.

### Bài 5 — Thiết kế test rule

Hãy lập ma trận sáu fixture: input tới sink trực tiếp, input vào nhánh không thể chạy, input trong hai nhánh mâu thuẫn, flag bị gán lại, command hằng, API an toàn dùng tham số. Ghi kỳ vọng cho một **rule pattern** và một **rule taint**. Chạy theo phiên bản Semgrep/CodeQL thật và giải thích các điểm khác kỳ vọng. Tách sai lệch do rule, thiếu model framework và thiếu phạm vi quét.

### Bài 6 — Đối chiếu SAST với DAST

Một rule báo đường SQL injection dưới `if FEATURE_ENABLED`. ZAP baseline không có alert, staging đặt cờ false, production có thể đặt true.

**Câu hỏi:** có thể đóng phát hiện không?

**Đáp án gợi ý:** Chưa. Cần kiểm tra code xây SQL, nguồn và tính khả thi khi flag true, cấu hình các môi trường được hỗ trợ và phạm vi quyền kiểm thử. ZAP baseline không xác minh injection đầy đủ; staging không kích hoạt nhánh nên kết quả âm chỉ nói về phạm vi staging. Ưu tiên sửa query không an toàn trong source rồi scan/test lại.

## 13. Checklist khi đọc và cải thiện cảnh báo theo nhánh

- [ ] Xác định rule nhằm tìm **cấu trúc nguy hiểm** hay **dòng dữ liệu nguy hiểm khả thi**.
- [ ] Xác nhận source, propagation, sink, cơ chế bảo vệ và đúng file/commit.
- [ ] Vẽ được các điều kiện cần đúng trên cùng đường từ source tới sink.
- [ ] Phân biệt nhánh không khả thi về logic với nhánh chưa được kích hoạt ở môi trường hiện tại.
- [ ] Xem các giá trị hằng đến từ literal, biểu thức, compiler hay cấu hình runtime.
- [ ] Kiểm tra việc gán lại biến, alias, side effect, callback, exception và vòng lặp.
- [ ] Đánh giá guard có bao phủ **mọi đường tới sink** hay chỉ một nhánh.
- [ ] Không mặc định một hàm tên `validate` hoặc `sanitize` là an toàn cho mọi loại rủi ro.
- [ ] Với Semgrep, kiểm tra rule pattern/taint đang chạy và test case dương/âm.
- [ ] Với CodeQL, kiểm tra query, model, database/extractor và giới hạn path/dataflow.
- [ ] Không suy từ đường trace được hiển thị rằng tất cả path conditions đã được chứng minh khả thi.
- [ ] Khi có nghi ngờ, xác minh bằng unit/integration test hoặc DAST trên môi trường có quyền và dữ liệu giả.
- [ ] Phân biệt `TRUE_POSITIVE`, `FALSE_POSITIVE`, `INCONCLUSIVE` và `COVERAGE_GAP` trong báo cáo.
- [ ] Khi suppress một alert, ghi lý do, giả định cấu hình, chủ sở hữu và điều kiện phải xem lại.
- [ ] Sau khi sửa rule nhằm giảm nhiễu, vẫn phải chạy lại canary/test dương để tránh false negative.
- [ ] CI/CD theo dõi hiệu quả kiểm tra, phạm vi quét, nguyên nhân lỗi và kết quả triage, không chỉ số lượng findings.

**Kết luận:** Nhánh điều kiện quyết định **đường nào có thể đi đến một sink**, còn giá trị hằng giúp loại một số đường không khả thi trong giả định rõ ràng. Rule chỉ dò mẫu cú pháp thường phát hiện được lời gọi cần review nhưng không chứng minh đường khai thác. Phân tích dataflow và path-sensitive có thể cải thiện độ chính xác song vẫn phụ thuộc model, ngôn ngữ và cấu hình. Để quyết định một cảnh báo SAST có ý nghĩa, phải đọc cả **source – đường truyền dữ liệu – điều kiện nhánh – sink**, kiểm tra khả thi và bảo vệ theo đúng ngữ cảnh; sau đó xác minh bằng test phù hợp và đưa kết quả vào CI/CD.

## Tài liệu tham khảo

- [Semgrep Documentation](https://semgrep.dev/docs/) — cơ chế rule, pattern matching, taint analysis và kiểm tra rule.
- [Semgrep Rule Syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — cú pháp và phạm vi của quy tắc.
- [CodeQL Documentation](https://codeql.github.com/docs/) — AST, control flow, dataflow, taint tracking và viết truy vấn.
- [CodeQL: Analyzing Data Flow in Python](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-python/) — ví dụ về dataflow theo ngôn ngữ.
- [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — xác minh logic và điều kiện kiểm soát trong mã.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kết hợp kiểm thử động và bằng chứng khi ứng dụng chạy.

