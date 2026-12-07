# Ánh xạ quy tắc với CWE và hướng dẫn khắc phục

Một kết quả SAST có thể ghi “Potential SQL injection”, “Unsafe HTML output” hoặc “Missing authorization check”. Để đọc báo cáo nhất quán giữa các ngôn ngữ, công cụ và dự án, ta cần **ánh xạ phát hiện tới loại điểm yếu chuẩn hóa**. **CWE (Common Weakness Enumeration)** cung cấp danh mục các kiểu điểm yếu trong phần mềm/phần cứng. Trong DevSecOps, việc gắn CWE giúp người học và người review hiểu *lỗi thuộc cơ chế nào*, lựa chọn *biện pháp khắc phục nào* và thiết kế *kiểm thử hồi quy nào*.

Trong chương **Quy tắc SAST** của module **DEVSECOPS_SAST_DAST**, bài này hướng dẫn từ rule đến CWE và từ CWE đến hành động sửa mã, với các tình huống dùng Semgrep, CodeQL và xác minh động bằng OWASP ZAP khi thích hợp.

Sau bài học, bạn có thể:

- Giải thích quan hệ giữa **rule SAST, finding, CWE, CVE, CVSS và OWASP Top 10**.
- Chọn CWE đủ cụ thể từ cơ chế gây lỗi, thay vì gán mã dựa vào từ khóa hoặc mức độ nghiêm trọng.
- Hiểu khi nào một rule có thể liên quan nhiều CWE và khi nào cần tách thành nhiều finding.
- Viết metadata CWE cho một rule Semgrep minh họa và đọc đường dữ liệu của finding.
- Đề xuất cách sửa đúng bản chất cho SQL injection, XSS, command injection, path traversal, SSRF, lỗi phân quyền, secret lộ và các lớp lỗi khác.
- Xác minh cảnh báo sai, thêm regression test và đưa quy trình triage/khắc phục vào CI/CD.

## 1. CWE là gì và CWE không nói điều gì?

**CWE** là hệ thống danh mục có cấu trúc để mô tả **kiểu điểm yếu (weakness)**, ví dụ:

- **CWE-89:** xử lý không đúng các ký tự/phần tử đặc biệt trong lệnh SQL, thường dẫn tới SQL injection.
- **CWE-79:** xử lý không đúng đầu vào trong quá trình tạo trang web, thường dẫn tới cross-site scripting (XSS).
- **CWE-78:** xử lý không đúng các phần tử đặc biệt trong lệnh hệ điều hành, thường dẫn tới OS command injection.
- **CWE-862:** thiếu kiểm tra phân quyền.
- **CWE-798:** credential được mã hóa cứng trong chương trình.

CWE giúp phân loại **cơ chế sai** chứ không tự chứng minh một hệ thống cụ thể có thể bị khai thác.

### 1.1. Phân biệt các thuật ngữ đi cùng CWE

| Khái niệm | Câu hỏi trả lời | Ví dụ hoặc ý nghĩa |
| --- | --- | --- |
| **Rule SAST** | Công cụ dùng điều kiện nào để tìm mẫu/luồng nghi ngờ? | Rule phát hiện chuỗi từ HTTP request đi vào `executeQuery` |
| **Finding / alert** | Rule đã báo gì tại một vị trí hoặc đường dữ liệu cụ thể? | Cảnh báo ở `OrderRepository.java`, line 37 |
| **CWE** | Điểm yếu thuộc loại nào? | CWE-89: SQL injection |
| **CVE** | Một lỗ hổng được công bố và định danh riêng trong một sản phẩm/phiên bản là gì? | Một mã `CVE-YYYY-NNNN` đã được cấp cho lỗ hổng cụ thể |
| **CVSS** | Mức độ nghiêm trọng được chấm theo thang và vector đánh giá là bao nhiêu? | Một vector/điểm cho lỗ hổng theo bộ tiêu chí CVSS tương ứng |
| **OWASP Top 10** | Nhóm rủi ro phổ biến ở cấp danh mục ứng dụng web nào? | Nhóm rủi ro injection hoặc broken access control trong một phiên bản Top 10 |
| **Remediation** | Cần sửa thiết kế, mã hoặc cấu hình thế nào? | Truy vấn có tham số, kiểm tra quyền trên server, mã hóa đầu ra |

**CWE không phải severity, CVE hay danh sách payload.** Một finding gắn CWE-89 có thể có ảnh hưởng rất khác nhau tùy đường chạy, quyền gọi, dữ liệu và khả năng bị khai thác. Mã CWE cũng không là bằng chứng rằng mọi cảnh báo tương ứng đều đúng.

### 1.2. CWE có cấu trúc phân cấp

Danh mục CWE chứa những mục khái quát hơn và những mục cụ thể hơn. Một kiểu lỗi có thể là trường hợp con hoặc có quan hệ với các kiểu lỗi khác. Ví dụ:

- **CWE-20 – Improper Input Validation** mô tả vấn đề kiểm tra đầu vào ở mức rộng.
- **CWE-89 – SQL Injection** mô tả cơ chế cụ thể liên quan tạo và thực thi lệnh SQL.
- **CWE-22 – Path Traversal** mô tả đường dẫn truy cập tài nguyên vượt ranh giới dự kiến.
- **CWE-862 – Missing Authorization** mô tả việc thiếu cơ chế kiểm tra quyền ở thao tác cần bảo vệ.

Khi có bằng chứng về SQL injection, **CWE-89** thường hữu ích hơn chỉ gắn **CWE-20**. “Đầu vào chưa được kiểm tra” là nhận xét quá rộng và có thể dẫn đến biện pháp sửa không đúng, ví dụ chỉ xóa một vài ký tự khỏi chuỗi SQL thay vì parameterization.

**Nguyên tắc:** chọn CWE cụ thể nhất **mà bằng chứng thực sự hỗ trợ**. Nếu chỉ biết “có thể có dữ liệu không được validate”, chưa xác định sink hay cơ chế, không vội gán mã CWE quá chi tiết.

## 2. Từ một rule đến CWE: chọn theo cơ chế lỗi

Một rule SAST không tự “biết” CWE theo nghĩa xác minh mọi ngữ cảnh. Người viết rule hoặc nhà cung cấp công cụ xây tiêu chí phát hiện rồi gắn metadata CWE dựa trên **kiểu điểm yếu mà rule định tìm**.

### 2.1. Quy trình ánh xạ sáu bước

1. **Mô tả hành vi nguy hiểm:** lời gọi hoặc đường dữ liệu nào đang bị nghi ngờ? Ví dụ dữ liệu từ query string của HTTP đi tới SQL engine.
2. **Xác định ranh giới tin cậy:** ai điều khiển đầu vào, dữ liệu có thể thay đổi cú pháp/thao tác không, có kiểm soát nào ở giữa?
3. **Xác định sink và hậu quả:** SQL, shell, HTML, file system, outbound HTTP request, quyết định phân quyền hay ghi log nhạy cảm?
4. **Chọn CWE cụ thể:** dựa trên cơ chế xảy ra, không dựa trên tên rule hoặc severity. Đối chiếu mô tả, phạm vi, ví dụ và quan hệ của mục CWE.
5. **Kiểm tra bằng ví dụ dương/âm:** rule có phát hiện mã dễ bị tấn công thật không và tránh báo mã đã có kiểm soát đúng không?
6. **Gắn hướng sửa và kiểm thử:** CWE trong metadata phải dẫn đến biện pháp khắc phục khả thi và điều kiện xác minh, không chỉ là nhãn.

```mermaid
flowchart TD
    A["Rule hoặc finding"] --> B["Đầu vào và source có không tin cậy?"]
    B --> C["Dữ liệu/điều kiện đi qua lớp nào?"]
    C --> D["Sink hoặc kiểm soát quyền nào bị ảnh hưởng?"]
    D --> E["Cơ chế gây điểm yếu cụ thể"]
    E --> F["Chọn CWE và kiểm tra phạm vi mã"]
    F --> G["Hướng sửa + regression test"]
    G --> H["Triage lại và quét/kiểm thử xác minh"]
```

### 2.2. Một rule có thể ứng với nhiều CWE?

Có, nhưng phải diễn giải cho đúng:

- **Một rule, một CWE chính:** tình huống phổ biến khi rule tập trung vào một cơ chế, ví dụ nối dữ liệu không tin cậy vào SQL → CWE-89.
- **Một rule, vài CWE liên quan:** rule tổng hợp nhiều mẫu hoặc chỉ ra vấn đề bảo mật có thể được phân loại ở nhiều mức; cần giải thích nguyên nhân vì sao mỗi mã phù hợp.
- **Nhiều rule, cùng một CWE:** các ngôn ngữ/framework khác nhau có thể cần rule riêng để tìm cùng một điểm yếu.
- **Một đoạn mã, nhiều điểm yếu độc lập:** ví dụ vừa ghép SQL không an toàn vừa thiếu kiểm tra quyền theo chủ sở hữu → có thể có **CWE-89 và CWE-862/CWE-639**, với đường khắc phục khác nhau.

Không nên thêm thật nhiều mã CWE vào một finding để “bao phủ cho chắc”. Một danh sách CWE dài, không được chứng minh bằng bằng chứng, làm giảm chất lượng báo cáo và khiến người sửa mã không biết lỗi chính nằm ở đâu.

### 2.3. Một số ví dụ ánh xạ

| Tình huống quan sát | CWE thường cần xem xét | Điều kiện để gắn chính xác |
| --- | --- | --- |
| Input HTTP được nối vào câu SQL rồi thực thi | **CWE-89** | Dữ liệu có thể ảnh hưởng cấu trúc SQL; chưa được parameterize đúng |
| Dữ liệu không tin cậy được đưa vào HTML/DOM ở sink nguy hiểm | **CWE-79** | Ngữ cảnh render không có escaping/sanitization phù hợp |
| Chuỗi người dùng ảnh hưởng cú pháp lệnh shell | **CWE-78** | Lệnh shell nhận chuỗi không tin cậy và kiểm soát không đủ |
| Đường dẫn do người dùng điều khiển thoát khỏi thư mục cho phép | **CWE-22** | Ứng dụng cho phép truy cập file ngoài vùng dự định |
| Người dùng quyết định URL mà server gọi đến tài nguyên nhạy cảm | **CWE-918** | Có nguy cơ SSRF, xét chính sách mạng/đích và redirect |
| Endpoint nhạy cảm không kiểm tra quyền | **CWE-862** | Thiếu cơ chế authorization tại điểm cần bảo vệ |
| Có kiểm tra quyền nhưng điều kiện sai | **CWE-863** | Authorization tồn tại nhưng không đúng/ngăn không đủ |
| Thay object ID để lấy đối tượng người khác | **CWE-639** | Vượt quyền bằng key do người dùng kiểm soát; đối chiếu nguyên nhân rộng hơn |
| Mật khẩu/khóa được ghi cố định trong source | **CWE-798** | Giá trị thật dùng để xác thực được hardcode |
| Token hoặc dữ liệu nhạy cảm bị ghi vào log | **CWE-532** | Thông tin nhạy cảm thực sự vào log có thể truy cập |
| Nhận dữ liệu không tin cậy rồi deserialize theo cơ chế nguy hiểm | **CWE-502** | Bất biến an toàn không được bảo đảm trong quá trình deserialize |
| Redirect tới đích do người dùng cung cấp không được kiểm soát | **CWE-601** | Người dùng điều khiển chuyển hướng ra đích không đáng tin |
| Sử dụng thuật toán mật mã đã hỏng/rủi ro cho mục đích bảo vệ | **CWE-327** | Cách dùng thuật toán thực sự gây rủi ro bảo mật |

**Lưu ý phân loại:** bảng là điểm xuất phát cho triage, không phải công thức gán tự động cho mọi trường hợp. Ví dụ **CWE-639** mô tả một dạng vượt quyền qua key do người dùng kiểm soát; **CWE-862** và **CWE-863** mô tả thiếu hoặc sai kiểm tra quyền. Có tình huống cần chọn một mã làm chính và các mã khác làm thông tin liên quan, tùy bằng chứng và quy ước phân loại.

## 3. Phân biệt ba mức độ: rule match, weakness và lỗ hổng xác nhận

Xét biểu thức sau:

```python
sql = "SELECT * FROM orders WHERE id = " + order_id
cursor.execute(sql)
```

Một rule chỉ tìm phép nối chuỗi có thể báo ngay. Nhưng kết luận phải tách ba lớp:

| Mức | Diễn giải | Điều còn thiếu |
| --- | --- | --- |
| **Pattern matched** | Công cụ thấy chuỗi SQL được xây bằng nối chuỗi | Chưa chắc `order_id` được người dùng điều khiển |
| **Weakness plausible** | Có đường từ input không tin cậy tới cấu trúc SQL, không có kiểm soát phù hợp | Chưa chắc code reachable hoặc ảnh hưởng thực tế |
| **Confirmed vulnerability** | Đường xử lý khả thi, có bằng chứng về điều kiện lỗ hổng và tác động trong phạm vi đã đánh giá | Cần đánh giá mức độ, ưu tiên sửa và kiểm thử lại |

Rule có thể mang metadata **CWE-89** ngay từ khi định nghĩa, còn finding vẫn cần được xác minh. **Severity cao trong rule không biến giả thuyết thành sự thật.**

### Dương tính giả và âm tính giả

- **False positive:** rule báo kiểu lỗi nhưng đoạn mã thật sự không có weakness trong ngữ cảnh đã xác minh; ví dụ phép nối chỉ sử dụng lựa chọn từ tập hằng tin cậy, có bằng chứng không thể nhận chuỗi tùy ý.
- **False negative:** lỗ hổng tồn tại nhưng rule không báo; ví dụ dữ liệu đi qua hàm wrapper, callback hoặc code framework mà phân tích không theo được.
- **Không kiểm được:** scanner gặp lỗi parse, thiếu module, rule tắt, hoặc tệp bị exclude. Đây là **coverage gap**, khác với “không có lỗ hổng”.

Không nên tắt toàn bộ rule khi gặp một false positive. Cần cải thiện điều kiện, test rule và dùng ngoại lệ hẹp có giải thích nếu thật sự cần.

## 4. CWE-89 — SQL injection: sửa ở lớp truy vấn

### 4.1. Mẫu lỗi

```python
# Ví dụ cố ý không an toàn.
def find_order_bad(conn, order_id):
    query = "SELECT id, owner_id, total FROM orders WHERE id = " + order_id
    return conn.execute(query).fetchone()
```

Nếu `order_id` đến từ URL/API và được xử lý như chuỗi do người dùng kiểm soát, nó có thể thay đổi cấu trúc câu SQL. **CWE-89** diễn tả đúng cơ chế sai: dữ liệu không tin cậy trở thành một phần của lệnh SQL.

### 4.2. Hướng khắc phục

Dùng **prepared statement / parameterized query**; đừng tự escape dấu nháy, xóa ký tự đặc biệt hoặc nối chuỗi sau một bước kiểm tra hình thức.

```python
# Ví dụ sqlite3 dùng placeholder ? cho giá trị.
def find_order_safe(conn, order_id: int, current_user_id: int):
    return conn.execute(
        "SELECT id, owner_id, total "
        "FROM orders WHERE id = ? AND owner_id = ?",
        (order_id, current_user_id),
    ).fetchone()
```

Hai yếu tố bảo mật **khác nhau** cùng xuất hiện:

1. Placeholder `?` tách dữ liệu khỏi cú pháp SQL → kiểm soát SQL injection.
2. Điều kiện `owner_id = ?` dùng danh tính server đã xác minh → kiểm soát truy cập theo đối tượng trong use case chỉ cho xem đơn của mình.

**Chỉ sửa injection không tự sửa BOLA/IDOR.** Ví dụ dùng query có tham số nhưng chỉ lọc `id = ?` vẫn có thể cho A xem đơn của B nếu không có kiểm tra quyền ở nơi khác.

Với các phần SQL không hỗ trợ parameterization kiểu giá trị, chẳng hạn tên cột trong `ORDER BY`, dùng **allowlist ánh xạ từ lựa chọn của người dùng sang tên cột hằng của hệ thống**, không chèn thẳng chuỗi nhập.

### 4.3. Regression test cần có

| Kiểm thử | Kỳ vọng |
| --- | --- |
| ID hợp lệ, thuộc người dùng hiện tại | Trả đúng đơn |
| ID hợp lệ, thuộc người khác | Không trả dữ liệu trái quyền |
| ID sai định dạng | API trả lỗi đầu vào theo contract |
| Chuỗi chứa ký tự đặc biệt | Không thay đổi cấu trúc SQL; không lỗi ngoài dự kiến |
| Quét SAST trên revision đã sửa | Đường nối input vào cú pháp SQL không còn; nếu vẫn cảnh báo cần triage |
| DAST/API test trên staging được phép | Hành vi kiểm soát truy vấn và quyền phù hợp |

## 5. CWE-79 — XSS: sửa ở nơi render và theo ngữ cảnh

### 5.1. Mẫu lỗi

Giả sử API trả tên sản phẩm do người bán nhập, frontend chèn vào DOM:

```javascript
// Nguy hiểm nếu product.name là dữ liệu không tin cậy.
nameNode.innerHTML = product.name;
```

Gán dữ liệu không tin cậy vào `innerHTML` có thể khiến trình duyệt diễn giải HTML không mong đợi, tùy nội dung và ngữ cảnh. Rule tìm sink DOM này có thể ánh xạ **CWE-79**.

### 5.2. Hướng khắc phục

Nếu chỉ cần hiển thị văn bản thuần, dùng API DOM không diễn giải HTML:

```javascript
nameNode.textContent = product.name;
```

Khi cần HTML từ dữ liệu người dùng, phải dùng **sanitization phù hợp với policy và ngữ cảnh render**, kết hợp cơ chế mã hóa đầu ra chính xác. Không có một hàm escape chung an toàn cho mọi vị trí: HTML text, thuộc tính HTML, URL và đoạn JavaScript có quy tắc khác nhau.

Nếu server render template, nên tận dụng cơ chế auto-escaping đúng cách của template engine và kiểm tra những đường bypass như “safe/raw”. **CSP (Content Security Policy)** có thể giảm tác động trong một số trường hợp, nhưng không thay thế sửa sink không an toàn.

### 5.3. Kiểm thử

- Dữ liệu được hiển thị như văn bản, không tạo thêm node/script ngoài ý muốn.
- Kiểm tra các ngữ cảnh render có thể nhận cùng dữ liệu: trang danh sách, trang chi tiết, thông báo, email HTML.
- Với ứng dụng có nhiều đường đi, xác minh trên staging bằng kịch bản DAST/DOM phù hợp.
- Không “loại trừ CWE-79” chỉ vì một nơi đã dùng `textContent`; có thể còn sink khác.

## 6. CWE-78 — OS command injection: đừng ghép lệnh shell

### 6.1. Mẫu lỗi

```python
import subprocess

def count_files_bad(directory):
    command = "find " + directory + " -type f"
    return subprocess.run(command, shell=True, capture_output=True, text=True)
```

Nếu `directory` do người dùng kiểm soát, giá trị này có thể ảnh hưởng cú pháp shell. Một rule có thể ánh xạ **CWE-78** khi thấy đường từ input tới lệnh hệ điều hành.

### 6.2. Hướng khắc phục

Ưu tiên **API thư viện** thay vì gọi shell. Nếu buộc gọi chương trình con, truyền chương trình và danh sách argument **tách biệt**, tránh `shell=True` khi không cần, đồng thời kiểm tra quyền và giới hạn đường dẫn.

```python
from pathlib import Path

def list_files(root: Path):
    # Thực hiện bằng API Python, không tạo câu lệnh shell.
    return [p for p in root.rglob("*") if p.is_file()]
```

Dùng `subprocess.run(["program", "arg1", user_value], shell=False)` cũng giúp tránh việc shell diễn giải ký tự đặc biệt, nhưng **vẫn cần** ngăn option injection khi chương trình con diễn giải argument bắt đầu bằng dấu trừ như option, và xác định chương trình/đường dẫn được phép.

### 6.3. Kiểm thử

Với chuỗi chứa dấu cách, ký tự đặc biệt hoặc tên bắt đầu bằng dấu `-`, ứng dụng vẫn xử lý như dữ liệu hợp lệ hoặc từ chối theo policy; không tạo thêm thao tác shell. Kiểm soát timeout, quyền tiến trình và thư mục được phép.

## 7. CWE-22 — Path traversal: bảo vệ ranh giới hệ thống file

### 7.1. Mẫu lỗi

```python
from pathlib import Path

ROOT = Path("/srv/app/uploads")

def read_upload_bad(filename):
    return (ROOT / filename).read_bytes()
```

Nếu `filename` được lấy từ request, đường dẫn có thể trỏ ra ngoài thư mục uploads thông qua cách viết đường dẫn tương đối hoặc tuyệt đối. **CWE-22** mô tả việc không giới hạn đúng đường dẫn truy cập tài nguyên.

### 7.2. Hướng khắc phục

- Tốt nhất là **không để người dùng chọn đường dẫn file thật**: dùng ID không đoán được để tra metadata và map sang tên file do server quản lý.
- Nếu buộc nhận đường dẫn tương đối, canonicalize rồi kiểm tra ranh giới thư mục bằng cơ chế phù hợp nền tảng.
- Hạn chế quyền filesystem của tiến trình, kiểm soát symlink và tác vụ thay đổi đồng thời.
- Không chỉ cấm chuỗi `../`: cách encode, separator trên từng OS, symlink và đường dẫn tuyệt đối có thể vượt qua kiểm tra chuỗi đơn giản.

Ví dụ đơn giản cho môi trường kiểm soát được, chưa giải quyết mọi vấn đề race/symlink:

```python
from pathlib import Path

ROOT = Path("/srv/app/uploads").resolve()

def path_under_root(relative_name: str) -> Path:
    candidate = (ROOT / relative_name).resolve()
    if not candidate.is_relative_to(ROOT):
        raise ValueError("Outside upload directory")
    return candidate
```

`Path.is_relative_to` cần Python phù hợp (từ Python 3.9). **Kiểm tra trước rồi mở file** có thể có race condition nếu đối tượng được thay đổi qua symlink giữa hai bước; hệ thống yêu cầu bảo vệ mạnh cần cơ chế mở file an toàn trên OS, quyền hạn tối thiểu và quy tắc quản lý thư mục.

### 7.3. Kiểm thử

Thử đường dẫn trong phạm vi, đường dẫn tương đối đi ra ngoài, đường dẫn tuyệt đối, dấu phân cách khác hệ điều hành, symlink và trường hợp file không tồn tại; chỉ thực hiện trên thư mục test đã cho phép.

## 8. CWE-918 — SSRF: kiểm soát đích gọi ra từ server

Một API nhận URL rồi server dùng HTTP client tải nội dung:

```python
# Minh họa rủi ro: đích URL do client quyết định.
def fetch_preview_bad(http_client, supplied_url):
    return http_client.get(supplied_url)
```

Nếu URL đến từ người dùng, server có thể truy cập endpoint nội bộ hoặc dịch vụ không dành cho người gọi. **CWE-918** liên quan đến server-side request forgery.

### Hướng khắc phục

- Ưu tiên **ID hoặc lựa chọn đã biết** thay vì nhận URL tùy ý.
- Dùng allowlist host/scheme/port và dịch vụ được phép.
- Chặn truy cập dải mạng nội bộ, loopback, link-local, metadata endpoint… bằng **kiểm soát egress ở tầng mạng**, cùng chính sách đích.
- Xem xét DNS resolution và chuyển hướng HTTP: một URL ban đầu hợp lệ có thể redirect đến host không hợp lệ; DNS có thể thay đổi giữa kiểm tra và kết nối.
- Đặt timeout, giới hạn kích thước response và không tự động gửi token/credential của server tới đích do người dùng chọn.

**Không có một regex URL duy nhất đảm bảo hết SSRF.** Rule ánh xạ CWE-918 nên kiểm tra source, HTTP client sink và những kiểm soát đích/redirect/network thực sự có hiệu lực.

## 9. CWE-862, CWE-863 và CWE-639 — lỗi phân quyền

Ba mã thường bị trộn khi đọc SAST:

| CWE | Trọng tâm | Tình huống minh họa |
| --- | --- | --- |
| **CWE-862 – Missing Authorization** | Thiếu kiểm tra quyền cần có | API đọc dữ liệu nhạy cảm nhưng chỉ xác thực người dùng, không kiểm tra quyền |
| **CWE-863 – Incorrect Authorization** | Có cơ chế kiểm tra nhưng áp dụng sai | Điều kiện cho phép vai trò không phù hợp hoặc chỉ kiểm tra ở một số nhánh |
| **CWE-639 – Authorization Bypass Through User-Controlled Key** | Người dùng thay key/ID để truy cập tài nguyên ngoài quyền | Đổi `order_id` để xem đơn thuộc người khác (dạng BOLA/IDOR) |

### 9.1. Ví dụ thiếu kiểm tra quyền

```python
# Giả định API đã xác thực, nhưng không hạn chế đối tượng.
def get_order_bad(repository, order_id, current_user):
    return repository.find_by_id(order_id)
```

Một rule SAST có thể chỉ ra đường truy cập theo ID không có kiểm tra owner/tenant, nhưng **phải xác minh** quyền có được áp dụng ở middleware, repository, policy service hoặc tầng khác không. Không phải cứ thấy `find_by_id` là chắc chắn CWE-862.

### 9.2. Hướng khắc phục

```python
def get_order_safe(repository, order_id, current_user):
    # current_user phải đến từ cơ chế xác thực server.
    return repository.find_by_id_and_owner(
        order_id, current_user.id
    )
```

Kiểm tra quyền theo **đối tượng và thao tác**, ở phía server, dùng danh tính đã xác minh. Nếu use case có chia sẻ đơn, admin hoặc tenant tổ chức, áp dụng chính sách tường minh thay vì giả định mọi dữ liệu đều chỉ có một owner.

### 9.3. Cách xác minh

Dùng dữ liệu test có tài khoản A, B và admin trong môi trường được phép:

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| A xem đơn thuộc A | Thành công |
| A xem đơn thuộc B | Bị từ chối hoặc không tìm thấy theo thiết kế |
| B xem đơn thuộc A | Bị từ chối hoặc không tìm thấy |
| A gọi endpoint admin | Bị từ chối |
| Admin gọi endpoint theo đúng quyền | Phù hợp chính sách |
| B thay ID/path/parameter | Không có đường bỏ qua kiểm tra quyền |

Đây là điểm mà **DAST hoặc kiểm thử API nhiều vai trò** thường bổ sung mạnh cho SAST: một kết quả 200/403 ở một tài khoản không thể chứng minh mọi quan hệ quyền đều đúng.

## 10. CWE-798 và CWE-532 — thông tin xác thực, log và xử lý sự cố

### 10.1. Credential hardcoded

```python
# Không dùng trong sản phẩm.
DB_PASSWORD = "example-fixed-password"
```

Nếu đây là credential thật được dùng để xác thực, nó phù hợp hướng đánh giá **CWE-798**. Cần phân biệt ví dụ trong tài liệu, chuỗi test giả và credential có hiệu lực. Secret scanner có thể bổ sung phát hiện theo mẫu hoặc xác minh khi được phép; SAST tìm hardcoded credential theo một số rule.

**Khắc phục:**
1. Bỏ credential khỏi source và tệp cấu hình được commit.
2. Cấp qua secret manager, workload identity hoặc kho bí mật CI phù hợp.
3. **Thu hồi/xoay vòng** credential cũ nếu nó đã xuất hiện ở repository, history hoặc nơi có người khác truy cập; xóa dòng code không tự vô hiệu hóa secret.
4. Giới hạn quyền, TTL và theo dõi audit logs.

### 10.2. Thông tin nhạy cảm trong log

```python
# Ví dụ không an toàn.
logger.info("Login token: %s", access_token)
```

**CWE-532** liên quan đưa thông tin nhạy cảm vào log. Phân biệt việc log một ID sự kiện không nhạy cảm với ghi token, session cookie, mật khẩu hoặc thông tin cá nhân vượt nhu cầu.

**Khắc phục:** không log secret ngay từ nguồn; redaction ở middleware/collector chỉ là lớp bảo vệ bổ sung. Hạn chế ai xem log, thời gian giữ, khả năng tải artifact và kiểm tra các bản log đã bị lộ. Nếu credential thật xuất hiện, xử lý như sự cố rò rỉ, không chỉ xóa log.

## 11. Một số CWE khác thường xuất hiện trong SAST

| CWE | Mẫu cần lưu ý | Hướng khắc phục có ý nghĩa |
| --- | --- | --- |
| **CWE-502 – Deserialization of Untrusted Data** | Dữ liệu không tin cậy được deserialize bằng cơ chế có thể tạo đối tượng/hiệu ứng nguy hiểm | Tránh deserialize đối tượng tùy ý; dùng định dạng dữ liệu và schema an toàn, hạn chế class/type cho phép |
| **CWE-601 – Open Redirect** | Tham số URL quyết định đích redirect bên ngoài | Dùng đích định sẵn hoặc allowlist; tránh tin URL bất kỳ |
| **CWE-327 – Use of a Broken or Risky Cryptographic Algorithm** | Dùng thuật toán mật mã không còn phù hợp với mục tiêu bảo vệ | Chọn primitive/mode được khuyến nghị theo yêu cầu hiện hành; dùng thư viện được bảo trì, quản lý khóa an toàn |
| **CWE-20 – Improper Input Validation** | Input được chấp nhận trái định dạng/ràng buộc theo chính sách | Validate kiểu, độ dài, phạm vi, cấu trúc và ngữ nghĩa ở server; ưu tiên CWE cụ thể hơn khi xác định được sink |
| **CWE-200 – Exposure of Sensitive Information to an Unauthorized Actor** | Dữ liệu nhạy cảm bị tiết lộ ngoài người được phép | Giới hạn trường response/log, kiểm tra quyền, xác định cơ chế cụ thể có liên quan |

### 11.1. Ví dụ deserialize không an toàn

```python
import pickle

# Nguy hiểm nếu raw_bytes do bên không tin cậy cung cấp.
def load_untrusted_bad(raw_bytes):
    return pickle.loads(raw_bytes)
```

**Không** dùng `pickle.loads` cho dữ liệu bên ngoài không tin cậy. Nếu cần trao đổi cấu trúc dữ liệu thông thường, có thể dùng JSON với schema và kiểm tra loại trường:

```python
import json

def load_profile_json(raw_text: str):
    obj = json.loads(raw_text)
    if not isinstance(obj, dict):
        raise ValueError("Expected JSON object")
    if not isinstance(obj.get("display_name"), str):
        raise ValueError("Invalid display_name")
    return {"display_name": obj["display_name"]}
```

Ví dụ này chỉ minh họa việc dùng parser dữ liệu và kiểm tra schema tối thiểu; ứng dụng thật còn cần giới hạn kích thước, trường hợp lồng sâu, độ dài chuỗi và chính sách dữ liệu. **Chuyển từ pickle sang JSON** giúp tránh cơ chế tạo đối tượng tùy ý của pickle nhưng không tự giải quyết mọi lỗ hổng xử lý input.

### 11.2. Tại sao không có hướng sửa chung “sanitize input”?

Với mỗi CWE, kiểm soát đúng nằm ở **ranh giới khác nhau**:

- SQL injection → **truy vấn có tham số**, allowlist cho định danh SQL.
- XSS → **encoding/safe DOM API** theo ngữ cảnh đầu ra.
- Command injection → **không gọi shell khi không cần**, truyền argument tách biệt, giới hạn thao tác.
- Path traversal → **giới hạn vùng file và cơ chế mở file an toàn**, không chỉ xóa `../`.
- SSRF → **kiểm soát đích và egress**, xử lý redirect/DNS.
- Authorization → **kiểm tra quyền theo đối tượng và hành động** dựa vào danh tính server.
- Hardcoded secret → **di chuyển secret và rotate/revoke**.
- Unsafe deserialization → **tránh loại deserialize nguy hiểm**, chỉ cho phép cấu trúc/type phù hợp.

Một trường dữ liệu có thể được validate đúng kiểu nhưng vẫn gây lỗi nếu sink được dùng sai.

## 12. Viết metadata CWE trong một rule Semgrep minh họa

Giả sử muốn phát hiện **phép nối chuỗi trực tiếp ngay tại lời gọi `execute` trong Python**. Đây là rule minh họa về cấu trúc, chưa phải rule phát hiện đầy đủ mọi SQL injection.

```yaml
rules:
  - id: training.python.sql-concat-at-execute
    languages:
      - python
    severity: WARNING
    message: >-
      SQL được nối chuỗi tại lời gọi execute; hãy kiểm tra nguồn dữ liệu
      và chuyển sang truy vấn có tham số nếu cấu trúc SQL bị điều khiển.
    metadata:
      category: security
      cwe:
        - "CWE-89"
      remediation: >-
        Sử dụng parameterized query; không nối input không tin cậy vào SQL.
    pattern: $DB.execute($LEFT + $RIGHT)
```

Ví dụ mã *có khả năng được khớp*:

```python
# Quy tắc minh họa sẽ tìm hình dạng nối chuỗi ngay tại execute.
conn.execute("SELECT * FROM users WHERE name = '" + supplied_name + "'")
```

Ví dụ không có phép nối trực tiếp ở sink:

```python
conn.execute(
    "SELECT * FROM users WHERE name = ?",
    (supplied_name,),
)
```

### 12.1. Những điều metadata chứng minh và không chứng minh

- `id` là định danh rule để quản lý và triage finding; nó không bắt buộc trùng mã CWE.
- `metadata.cwe` gắn loại điểm yếu dự định kiểm tra; metadata không tự xác nhận input là không tin cậy.
- `severity: WARNING` là mức ưu tiên tín hiệu của rule, **không phải CVSS** và không chứng minh khả năng khai thác.
- `pattern` chỉ khớp phép nối ngay trong argument của `execute`. Nếu code ghép SQL ở biến/hàm khác, rule này có thể **bỏ sót**.
- Nếu hai toán hạng là chuỗi hằng do hệ thống định nghĩa, rule vẫn có thể báo → cần triage và cải thiện rule.
- Tên `execute` được dùng bởi nhiều API, không chỉ driver SQL; rule cục bộ không phân giải đầy đủ kiểu của `$DB`.
- Metadata dạng chuỗi/list và các trường ngoài chuẩn (như `remediation`) nên được kiểm tra tương thích với phiên bản scanner và bộ tổng hợp báo cáo của tổ chức.

**Không sao chép rule đào tạo này làm security gate mặc định.** Muốn phát hiện CWE-89 hiệu quả cần rule đã được kiểm thử với ngôn ngữ/framework, mô hình source/sink, dataflow và các trường hợp parameterization thực tế.

### 12.2. Cách chạy trong project thử nghiệm

Giả sử đã lưu nội dung rule vào file `security/sql-rule.yml` trong repository thử nghiệm được phép:

```bash
semgrep scan --config security/sql-rule.yml --json \
  --output semgrep-sql-findings.json .
```

Sau chạy, kiểm tra:
1. Scanner đã nạp rule và hỗ trợ cú pháp chưa?
2. Bao nhiêu tệp Python thực sự được quét và bao nhiêu tệp bị bỏ qua?
3. Finding có đúng vị trí/hình dạng mã cần phát hiện không?
4. Ví dụ dùng parameterized query có bị báo sai không?
5. Những trường hợp SQL ghép ở biến/hàm khác có bị bỏ sót không?

Không dùng “0 finding” làm bằng chứng code an toàn nếu rule không nạp, parser lỗi hoặc tệp mục tiêu bị loại khỏi scope.

## 13. CodeQL và cách đọc CWE trong báo cáo

**CodeQL** tạo cơ sở dữ liệu mã và chạy query. Một query hoặc query pack bảo mật có thể tạo finding gắn với kiểu điểm yếu CWE, loại bảo mật và thông tin luồng dữ liệu, tùy truy vấn và phiên bản.

Ví dụ CLI **tham khảo** trên dự án Python đã có CodeQL CLI và query pack phù hợp:

```bash
codeql database create ./codeql-db --language=python --source-root=.
codeql database analyze ./codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-findings.sarif
```

Đầu ra SARIF thường có thông tin như:
- **Rule/query ID:** phép kiểm tra nào tạo finding.
- **Message:** mô tả vấn đề và khuyến nghị.
- **Location:** đường dẫn file và vị trí trong code.
- **Severity/level và metadata:** mức đánh giá của bộ quy tắc; có thể có tag/taxonomy CWE theo cách công cụ xuất.
- **Code flow (nếu query cung cấp):** đường đi từ nguồn dữ liệu tới sink, các bước truyền biến.
- **Tool/analysis metadata:** giúp xác định kết quả thuộc lần quét nào.

Không tự đoán CWE chỉ từ tên file báo cáo hoặc dấu hiệu “high”. Nếu query không có mapping CWE đủ tin cậy, cần đối chiếu tiêu chí query với mô tả CWE trước khi gắn mã bằng tay. Cấu trúc tag và cách biểu diễn CWE trong SARIF có thể khác theo công cụ/phiên bản; hệ thống ingest báo cáo nên chuẩn hóa có kiểm soát, tránh bỏ mất nguồn gốc mapping.

### 13.1. Đọc một finding có đường dữ liệu

Ví dụ diễn giải:

```text
Rule ID: training/sql-injection
CWE dự kiến: CWE-89
Source: HTTP query parameter "name"
Step 1: controller.search(name)
Step 2: repository.make_query(name)
Sink: sql_client.execute(query)
Location: repository.py, dòng tạo truy vấn
```

Cần tìm bằng chứng:

1. Tham số `name` thực sự đến từ request và có thể bị sửa bởi người gọi không?
2. Dữ liệu truyền qua hàm trung gian có bị thay thế bởi hằng/allowlist không?
3. `query` tới sink có cấu trúc SQL bị ảnh hưởng bởi input không?
4. Hàm `execute` có đúng là API thực thi SQL và có parameterization không?
5. Đường xử lý có thể đạt tới trên phiên bản ứng dụng đang được đánh giá không?
6. Sau khi sửa, rule còn báo do code cũ, do rule thiếu ngữ cảnh hay do vẫn có luồng nguy hiểm?

Khi cần xác minh ảnh hưởng thật, dùng unit/integration test và DAST/API test trên **môi trường được phép**, không tự thử payload lên hệ thống không nằm trong phạm vi.

## 14. Xây hướng dẫn khắc phục có thể thực thi

Một finding chỉ ghi “Fix CWE-89” rất khó dùng. Hướng dẫn khắc phục tốt cần trả lời:

1. **Gốc lỗi:** dữ liệu hoặc điều kiện nào vượt ranh giới tin cậy?
2. **Vị trí sửa:** frontend, controller, service, repository, cấu hình proxy hay pipeline?
3. **Thay đổi mong đợi:** API an toàn, chính sách quyền, giới hạn đích, tránh thực thi lệnh, rotation...
4. **Không làm gì:** các “fix” thường sai như escape thủ công SQL, chỉ validate ở frontend hoặc chỉ thêm regex vào URL.
5. **Bằng chứng đã sửa:** test/unit/integration/DAST phù hợp, cùng kết quả SAST trên revision mới.
6. **Rủi ro còn lại:** code path khác, môi trường khác, secret đã từng lộ, quyền của tài khoản DB hoặc vấn đề nghiệp vụ độc lập.

### 14.1. Mẫu ghi finding/triage

```yaml
# Ví dụ hồ sơ triage, không phải định dạng bắt buộc của Semgrep/CodeQL.
finding:
  rule_id: training.python.sql-concat-at-execute
  primary_cwe: CWE-89
  source: http_query_parameter
  sink: database_execute
  location: src/repository.py
  status: confirmed
  evidence: >
    Giá trị nhận từ request tham gia cấu trúc SQL qua phép nối chuỗi.
  impact_context: >
    Endpoint cho phép người dùng đã xác thực gọi trên staging kiểm thử.
  remediation: >
    Chuyển sang truy vấn có tham số và kiểm tra quyền theo đối tượng riêng.
  verification:
    - unit_test_special_characters
    - integration_test_query_parameterization
    - sast_rescan_on_fix_commit
    - authorized_staging_api_regression
  owner: backend_team
```

Trong báo cáo thực tế, cần lưu đúng **commit, scanner/rule version, người xác minh, bằng chứng có thể đọc lại và ngày xử lý**, đồng thời tránh đưa token/PII vào finding. `status: confirmed` trong ví dụ là giả định của tình huống đào tạo, không phải kết luận cho một hệ thống thật.

### 14.2. Tách “đã sửa code” và “đã xác minh”

Ví dụ với SQL injection:
- **Sửa mã:** thay chuỗi ghép bằng query có tham số.
- **Quét lại:** SAST không còn đường nối ở vị trí đó, hoặc kết quả còn lại được giải thích.
- **Kiểm thử hồi quy:** input hợp lệ và có ký tự đặc biệt đều hoạt động đúng.
- **Xác minh quyền:** dùng hai tài khoản để kiểm tra đối tượng thuộc người khác không bị trả nhầm.
- **Đối chiếu deployment:** đảm bảo staging/release đã chạy artifact chứa bản vá.

Chỉ nhìn cảnh báo biến mất là chưa đủ: rule có thể bị tắt, file bị exclude, scanner lỗi hoặc phạm vi quét thay đổi.

## 15. Đánh giá severity và ưu tiên xử lý sau khi gắn CWE

Mapping CWE hỗ trợ phân loại, còn **ưu tiên** cần xem ngữ cảnh. Cùng là CWE-89:

- Một endpoint Internet có quyền DB rộng và dữ liệu nhạy cảm có thể cần xử lý rất khẩn cấp.
- Một nhánh chỉ chạy trong công cụ nội bộ với dữ liệu giả, đã có kiểm soát khác, có thể có mức ưu tiên khác sau khi xác minh.
- Một rule báo sai ở code chỉ dùng hằng thì cần sửa mapping/triage, không đẩy thành sự cố nghiêm trọng.

Khung đánh giá có thể dùng:

| Yếu tố | Câu hỏi |
| --- | --- |
| **Độ tin cậy phát hiện** | Rule có dataflow đầy đủ hay chỉ khớp mẫu? Đã xác minh bằng code/test chưa? |
| **Khả năng tiếp cận** | Đường chạy có mở với người ngoài, người dùng thường hay chỉ admin? |
| **Điều kiện cần** | Có cần đặc quyền, trạng thái dữ liệu, tương tác nạn nhân hoặc tính năng đặc biệt? |
| **Tác động** | Có nguy cơ rò dữ liệu, sửa dữ liệu, thực thi mã hoặc gián đoạn dịch vụ không? |
| **Biện pháp giảm thiểu** | Có parameterization, phân quyền, network control, CSP hoặc sandbox thật sự hiệu lực không? |
| **Mức phơi lộ hiện tại** | Có trong artifact sẽ phát hành và môi trường sản xuất không? |
| **Khả năng khắc phục** | Có bản vá rõ ràng, regression test và chủ sở hữu xử lý không? |

**CWE là nhãn loại lỗi, không phải thứ tự ưu tiên cố định.** Không xếp tất cả finding CWE-79 cao hơn mọi finding CWE-862 hoặc ngược lại mà không đánh giá bề mặt và tác động. Điểm CVSS, nếu có, cũng cần áp dụng đúng đối tượng lỗ hổng và phiên bản phương pháp đánh giá, không suy trực tiếp từ mã CWE.

## 16. Đưa CWE mapping và remediation vào CI/CD

Quy trình thường dùng:

```mermaid
flowchart LR
    A["Developer / PR"] --> B["SAST: Semgrep, CodeQL"]
    B --> C["Finding + rule + CWE metadata"]
    C --> D["Triage: xác minh đường lỗi và ngữ cảnh"]
    D --> E["Sửa đúng cơ chế + regression test"]
    E --> F["SAST quét lại đúng commit"]
    F --> G["DAST/API test trên staging nếu phù hợp"]
    G --> H["Chặn/phê duyệt phát hành theo policy"]
```

### 16.1. Các lớp quản lý kết quả

- **Tại rule:** khai báo mục tiêu, ngôn ngữ, điều kiện phát hiện, CWE dự kiến, hướng sửa và ví dụ test.
- **Tại scanner run:** lưu revision, rule version, tệp được quét, parse/extraction errors và report. Không bỏ qua scanner failure.
- **Tại finding:** lưu location, source/sink, chứng cứ, CWE, trạng thái triage, owner và liên kết commit sửa.
- **Tại gate:** áp chính sách dựa trên **finding mới đã xác nhận hoặc rủi ro được định nghĩa rõ**, không dựa duy nhất vào số lượng CWE.
- **Tại release:** kiểm tra lỗi tồn đọng, ngoại lệ có thời hạn và bằng chứng bản vá đã vào artifact chạy thật.

Một SAST có thể quét toàn bộ code nhưng chỉ **hiển thị finding mới** so với baseline. Cần phân biệt việc lọc báo cáo với việc chỉ phân tích tệp mới; nếu chỉ chạy diff-only, những sink ở tệp không đổi có thể bị bỏ sót.

### 16.2. Ví dụ policy khái niệm

```yaml
# Pseudocode để thiết kế policy, không phải cấu hình chạy được.
security_gate:
  pull_request:
    require_scanner_success: true
    require_valid_scope: true
    review_new_findings: true
    block:
      - confirmed_high_risk_new_issues
    allow_exception_only_with:
      - owner
      - evidence
      - reason
      - expiry_date

  release:
    require_full_scope_review: true
    require_regression_tests_for_fixed_findings: true
    review_open_high_risk_findings: true

  reporting:
    keep:
      - rule_id_and_version
      - primary_cwe
      - source_and_sink_evidence
      - scanner_and_commit
      - triage_status
      - remediation_and_verification
```

Không dùng pseudocode này nguyên dạng trong GitHub Actions hoặc công cụ CI khác. Cần chuyển sang cấu hình tương ứng của nền tảng và kiểm tra cách công cụ export CWE/metadata thực tế.

### 16.3. Khi nào DAST bổ sung giá trị?

| Kết quả SAST | Xác minh động có ích | Giới hạn |
| --- | --- | --- |
| CWE-89, luồng request đến SQL | Thử API trên staging, kiểm tra phản hồi và hồi quy với input đặc biệt | Endpoint phải có thể truy cập và có dữ liệu test |
| CWE-79, dữ liệu tới DOM sink | Kiểm tra render/DOM với dữ liệu test được phép | Phải đi đúng workflow và context trình duyệt |
| CWE-862/CWE-639, nghi vấn thiếu quyền | Thử A/B/admin trên các đối tượng khác nhau | Scanner tự động dùng một account có thể bỏ sót |
| CWE-918, server gọi URL từ request | Kiểm tra cơ chế allowlist/network trong môi trường kiểm thử cô lập | Không thử truy cập tài nguyên ngoài scope |
| CWE-798, hardcoded credential | Ưu tiên xác minh trong code và xoay vòng secret | DAST không thay thế xử lý vòng đời secret |
| CWE-532, token trong log | Kiểm tra pipeline logging/redaction và phạm vi truy cập log | Tránh tạo thêm bản sao token thật |

**Không mặc định DAST sẽ xác minh được mọi finding SAST.** Một số code path chỉ chạy trong worker, tác vụ nền hoặc công cụ nội bộ; khi đó cần test động qua giao diện phù hợp hoặc review thủ công.

## 17. Kiểm thử chính rule và độ chính xác CWE mapping

Một rule tốt cần có **positive test** và **negative test** tương ứng.

### 17.1. Ví dụ bộ dữ liệu thử rule SQL đơn giản

| Case | Code/hành vi | Kỳ vọng với rule phát hiện CWE-89 |
| --- | --- | --- |
| P1 | `conn.execute("SELECT ..." + user_input)` | Rule pattern trực tiếp có thể báo |
| P2 | `query = "SELECT ..." + user_input; conn.execute(query)` | Rule pattern trực tiếp có thể bỏ sót; cần rule dataflow phù hợp |
| N1 | `conn.execute("SELECT ... WHERE id = ?", (id,))` | Không báo SQL injection do cấu trúc query được tham số hóa |
| N2 | Chọn tên cột qua allowlist hằng rồi ghép `ORDER BY` | Không coi là injection nếu có bằng chứng allowlist đóng và không có đường gán khác |
| N3 | Chuỗi SQL chỉ trong comment/tài liệu | Không báo lỗi runtime |
| P3 | Chuỗi từ request đi qua hai hàm rồi tới query | Rule liên hàm phù hợp nên phát hiện khi dataflow có hỗ trợ |

Nếu rule cục bộ chỉ bắt P1 nhưng bỏ sót P2/P3, không nên gọi đó là bộ phát hiện SQL injection hoàn chỉnh. Cách báo cáo đúng là **rule có độ bao phủ giới hạn**, có thể bổ sung taint analysis hoặc query phù hợp.

### 17.2. Chất lượng metadata cũng cần test

Bên cạnh test kết quả quét, cần kiểm tra:
- ID rule duy nhất, ổn định và mô tả rõ điều kiện phát hiện.
- CWE thuộc loại lỗi được rule thực sự xác định; không gắn nhãn tổng quát vô căn cứ.
- Guidance có cách sửa tương ứng với CWE, không chỉ “validate input”.
- Link/tài liệu tham khảo có nguồn đáng tin và được duy trì.
- Thay đổi rule/query version không làm dashboard đột ngột mất lịch sử finding mà không có ghi nhận.
- Đường báo cáo CWE qua JSON/SARIF/CI có giữ lại metadata hay bị hệ thống trung gian bỏ mất.
- Nếu thay mapping CWE, ghi lý do và xem xét phân loại lại những finding đang mở.

## 18. Tình huống tự thực hành

### Tình huống A — Truy vấn đã parameterize nhưng thiếu quyền

```python
def get_order(conn, order_id):
    return conn.execute(
        "SELECT id, owner_id FROM orders WHERE id = ?",
        (order_id,),
    ).fetchone()
```

**Câu hỏi:** nên gắn CWE-89 không? Nếu người A xem được đơn người B, mã nào phù hợp hơn?

**Phân tích:** câu truy vấn dùng parameterized query nên đoạn này không thể kết luận SQL injection chỉ từ input ID. Nếu không có authorization ở nơi khác và A truy cập được đơn B bằng thay ID, cần xem **CWE-639** và nguyên nhân thiếu/sai authorization **CWE-862/CWE-863**. Sửa tại chính sách quyền phía server và kiểm thử nhiều tài khoản.

### Tình huống B — Sanitizer tên hay nhưng không đúng sink

```python
def clean(value):
    return value.replace("'", "")

def search(conn, raw):
    sql = "SELECT id FROM users WHERE email = '" + clean(raw) + "'"
    return conn.execute(sql).fetchall()
```

**Câu hỏi:** có thể bỏ cảnh báo CWE-89 không?

**Phân tích:** không nên kết luận an toàn vì hàm xóa một ký tự, đặc biệt khi có sự khác biệt về SQL dialect, encoding, ngữ cảnh và nhiều cú pháp khác. Sửa bằng parameterization, sau đó kiểm thử dữ liệu hợp lệ/ký tự đặc biệt và quét lại.

### Tình huống C — Script xử lý thư mục tải lên

Backend nhận `filename` từ request rồi ghép với thư mục `uploads`. Scanner báo CWE-22; người viết code nói đã cấm chuỗi `../`.

**Phân tích:** kiểm tra canonicalization, absolute paths, separator và symlink; khuyến nghị map ID → tên file do server quản lý hoặc áp dụng kiểm soát ranh giới đường dẫn an toàn. Chỉ cấm `../` thường không đủ.

### Tình huống D — Scanner gắn CWE-79 cho nội dung chỉ hiển thị text

Rule báo vì dữ liệu API đi vào DOM, nhưng code dùng `textContent`.

**Phân tích:** xác minh sink: `textContent` hiển thị văn bản và không phân tích chuỗi như HTML. Nếu không có đường render nguy hiểm khác, đây có thể là false positive hoặc rule quá rộng. Sửa rule/ngoại lệ hẹp với bằng chứng, không tắt toàn bộ CWE-79.

### Tình huống E — API proxy lấy URL bên ngoài

Một service nhận `url` từ client và dùng HTTP client theo URL. SAST gắn CWE-918. Người phát triển thêm check `url.startsWith("https://")`.

**Phân tích:** kiểm tra scheme HTTPS là chưa đủ: đích có thể là host nội bộ hoặc redirect tới tài nguyên không được phép. Cần allowlist đích, xử lý DNS/redirect và egress policy; kiểm thử chỉ trong môi trường cô lập được phép.

### Tình huống F — Token thử nghiệm trong repository

Secret scanner báo một chuỗi giống API key; người viết code nói “chỉ là test”.

**Phân tích:** cần xác minh loại token và ngữ cảnh **mà không đăng lại giá trị bí mật**. Nếu token thật đã từng có hiệu lực, thu hồi/xoay vòng và rà soát audit. CWE-798 phù hợp với hardcoded credential được sử dụng; chuỗi dữ liệu mẫu không tự là lỗ hổng. Secret scanning và triage bổ sung cho rule SAST.

### Tình huống G — Finding mới sau cập nhật rule

Không thay code, nhưng bộ rule mới báo thêm CWE-89 ở mã cũ.

**Phân tích:** “finding mới được phát hiện” không đồng nghĩa “lỗ hổng vừa được PR tạo ra”. Ghi rõ rule version, baseline và commit. Triage vấn đề thực, đồng thời phân biệt nợ bảo mật có sẵn với regression mới.

### Tình huống H — Một endpoint có SQL injection và BOLA

```python
def get_order(conn, order_id, current_user):
    return conn.execute(
        "SELECT * FROM orders WHERE id = " + order_id
    ).fetchone()
```

**Phân tích:** nếu `order_id` là input không tin cậy, cần xem CWE-89. Nếu endpoint cho người dùng A đọc đơn người B vì không kiểm tra quyền ở nơi khác, có thêm điểm yếu authorization. Phải sửa **cả** truy vấn SQL và chính sách truy cập; mỗi vấn đề có điều kiện xác minh riêng.

## 19. Checklist khi ánh xạ CWE và khắc phục finding

### Khi chọn CWE

- [ ] Biết rule thực sự khớp **cấu trúc hay luồng dữ liệu** nào.
- [ ] Đã xác định source, sink hoặc điểm thiếu kiểm soát quyền phù hợp.
- [ ] CWE được chọn đủ cụ thể và phù hợp bằng chứng, không chỉ dựa vào từ khóa.
- [ ] Có phân biệt CWE với CVE, CVSS, mức severity nội bộ và OWASP Top 10.
- [ ] Nếu có nhiều CWE, từng mã đều có lý do; xác định primary CWE nếu quy trình cần.
- [ ] Biết giới hạn rule và các tình huống dễ false positive/false negative.

### Khi triage finding

- [ ] Ghi commit, file/line, rule ID/version, scanner và phạm vi quét.
- [ ] Kiểm tra dataflow, điều kiện nhánh, sanitizer và sink thật.
- [ ] Đối chiếu quyền, role, tenant, dữ liệu và môi trường triển khai.
- [ ] Không nhầm scan failed/không bao phủ với 0 finding.
- [ ] Không in hoặc sao chép token, cookie, PII vào báo cáo.
- [ ] Có trạng thái triage, người chịu trách nhiệm và bằng chứng quyết định.

### Khi khắc phục

- [ ] Fix đúng cơ chế: parameterization, output encoding, authorization, allowlist hoặc quản lý secret.
- [ ] Không dùng một hàm “sanitize” chung cho mọi loại sink.
- [ ] Có unit/integration/regression test cho đường lỗi và trường hợp hợp lệ.
- [ ] Đã quét lại đúng commit và kiểm tra rule vẫn được bật, file vẫn trong scope.
- [ ] Nếu dùng DAST, chỉ kiểm thử trên host/vai trò/dữ liệu được cho phép.
- [ ] Đảm bảo artifact phát hành chứa bản sửa; xem xét các đường xử lý tương tự.
- [ ] Cập nhật guideline/rule khi phát hiện mẫu lỗi lặp lại hoặc mapping sai.

### Ghi nhớ

- **Rule SAST** xác định điều kiện phát hiện; **finding** là kết quả ở mã cụ thể; **CWE** mô tả kiểu điểm yếu. Ba thứ này không đồng nghĩa một lỗ hổng đã được xác nhận.
- Ánh xạ CWE phải dựa vào **cơ chế lỗi và bằng chứng**, ưu tiên mục cụ thể phù hợp thay cho nhãn quá rộng.
- **CWE không phải severity hoặc CVE**. Mức ưu tiên xử lý còn phụ thuộc khả năng truy cập, tác động, dữ liệu và kiểm soát thực tế.
- Hướng khắc phục phải **đúng ranh giới**: SQL injection dùng query có tham số; XSS dùng cách xuất an toàn theo ngữ cảnh; phân quyền phải kiểm tra ở server; secret bị lộ cần thu hồi/xoay vòng.
- **Semgrep và CodeQL** giúp phát hiện và gắn metadata bảo mật; người review vẫn phải xác minh, sửa, bổ sung regression test và phối hợp DAST khi cần chứng cứ runtime.
- Chất lượng báo cáo DevSecOps là sự kết hợp của **CWE mapping chính xác, triage có bằng chứng, remediation cụ thể và coverage minh bạch**.
