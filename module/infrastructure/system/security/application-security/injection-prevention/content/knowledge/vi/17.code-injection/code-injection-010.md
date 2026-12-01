# Sandbox không tuyệt đối: Giới hạn của môi trường cô lập trước code injection

## 1. Vì sao “chạy trong sandbox” chưa đủ để an toàn?

**Code injection** xảy ra khi dữ liệu không đáng tin cậy được đưa vào một **bộ diễn giải hoặc bộ thực thi mã** và được hiểu thành chương trình, biểu thức, câu lệnh hoặc hành vi có thẩm quyền cao hơn vai trò dữ liệu ban đầu. Những điểm nhận input nguy hiểm có thể là `eval`, `exec`, `Function`, trình thông dịch script, template engine, hệ thống plugin, notebook hoặc trình chạy mã do ứng dụng cung cấp.

Khi không thể tránh việc thực thi mã không đáng tin cậy, người ta thường dùng một **sandbox**: môi trường cố hạn chế năng lực của mã bằng những ranh giới về API, tiến trình, người dùng hệ điều hành, filesystem, mạng, thời gian và bộ nhớ. Sandbox giúp **giảm khả năng và tác động** của mã được chạy, nhưng **không phải chứng minh tuyệt đối rằng mã đó vô hại**.

Ví dụ một ứng dụng chấm bài lập trình trực tuyến muốn chạy chương trình do học viên gửi. Nếu chương trình có thể:

- Đọc file cấu hình hoặc secret của backend.
- Kết nối tới dịch vụ nội bộ hoặc Internet.
- Sửa tài liệu người khác trong cùng thư mục làm việc.
- Dùng hết CPU, RAM, dung lượng đĩa hoặc số tiến trình.
- Gọi API được host cấp nhưng API đó thao tác dữ liệu vượt quyền.

thì việc nói “chúng tôi đã chạy nó trong một sandbox” vẫn chưa trả lời được **sandbox thực sự chặn những thao tác nào, tại ranh giới nào, với quyền gì và dưới những giả định nào**.

**Mệnh đề trọng tâm:** *sandbox là một lớp phòng vệ có giới hạn, không phải lý do để chuyển dữ liệu không đáng tin cậy thành mã thực thi*. Ưu tiên không thực thi mã ngoài nếu nhu cầu nghiệp vụ có thể được đáp ứng bằng một cấu trúc dữ liệu, parser hoặc ngôn ngữ con có kiểm soát.

Bài thuộc chương **Code injection**, trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module xem xét injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các phòng vệ liên quan có tham số hóa, output encoding, kiểm thử và kiểm soát theo ngữ cảnh. Ở đây, ta tập trung vào **tính hữu hạn của ranh giới sandbox** và thiết kế bảo mật khi phải xử lý mã hoặc biểu thức động.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **code injection**, **sandbox escape**, **logic abuse** và **resource exhaustion**.
2. Mô tả những ranh giới của sandbox ở các tầng ngôn ngữ, runtime, process, container, VM, browser và WebAssembly.
3. Giải thích vì sao bỏ bớt global variables hay chạy container mặc định **không đồng nghĩa** với cách ly bảo mật hoàn chỉnh.
4. Nhận diện quyền của host API, filesystem, network, credential, process identity và dữ liệu đầu vào/đầu ra.
5. Chọn kiến trúc **không eval**, ngôn ngữ biểu thức hạn chế hoặc worker cô lập có chính sách deny-by-default.
6. Xây threat model, bộ kiểm thử và tiêu chí vận hành cho chức năng thực thi mã không tin cậy.

## 2. Những thuật ngữ dễ bị gộp nhầm

| Khái niệm | Ý nghĩa | Câu hỏi cần hỏi |
| --- | --- | --- |
| **Code injection** | Dữ liệu bị bộ diễn giải coi thành cú pháp/mã ngoài dự kiến | Vì sao nguồn không tin cậy tới được một code sink? |
| **Arbitrary code execution** | Một chủ thể có thể khiến hệ thống chạy mã do họ kiểm soát | Đây là tính năng có chủ đích hay lỗ hổng? |
| **Sandbox** | Tập cơ chế giới hạn những khả năng mã được chạy có thể sử dụng | Giới hạn nào thực sự được cưỡng chế? |
| **Sandbox escape** | Mã vượt ra ngoài ranh giới cô lập đã được thiết kế | Có lối thoát qua lỗi triển khai hay năng lực được cấp? |
| **Capability abuse** | Mã dùng một API/quyền được sandbox cấp nhưng gây tác động không phù hợp | API được cấp có quyền quá rộng không? |
| **Denial of service** | Mã dùng hết tài nguyên hoặc khiến dịch vụ không đáp ứng | Có quota/timeout/giới hạn đồng thời? |
| **Authorization bypass** | Mã hay người gọi truy cập dữ liệu ngoài quyền | Quyền của người gọi được kiểm tra ở đâu? |
| **Defense in depth** | Nhiều lớp bảo vệ độc lập hạn chế lỗi đơn lẻ | Nếu một lớp thất bại, điều gì vẫn chặn tác động? |

**Sandbox escape không phải điều kiện cần để gây hại.** Mã có thể ở **bên trong sandbox** và vẫn đọc dữ liệu nhạy cảm nếu dữ liệu đó được mount vào, gọi API host có quyền cao, gửi request theo đường mạng được phép hoặc tiêu hao tài nguyên vượt hạn mức.

Tương tự, một sandbox có thể cách ly host rất tốt nhưng cho mã truy cập mọi bài nộp của người dùng trong cùng workspace. Đây là **lỗi phạm vi dữ liệu/authorization**, không nhất thiết là escape khỏi OS sandbox.

## 3. Trust boundary: mã được tin ở đâu, dữ liệu được tin ở đâu?

Một luồng thường gặp:

```mermaid
flowchart TD
    A["Người dùng / tài liệu / model output / plugin"] --> B["Backend nhận nội dung không tin cậy"]
    B --> C{"Có thực sự cần thực thi mã?"}
    C -->|"Không"| D["Schema + parser/DSL/AST được giới hạn"]
    D --> E["Thực hiện nghiệp vụ bằng code server cố định"]
    C -->|"Có"| F["Kiểm tra chính sách quyền + tạo job"]
    F --> G["Runner cô lập với quyền/secret tối thiểu"]
    G --> H["Runtime và mã chưa tin cậy"]
    H --> I{"Kênh ra ngoài"}
    I --> J["Filesystem/DB"]
    I --> K["Network/host API"]
    I --> L["CPU/RAM/process/output"]
    G --> M["Giới hạn OS/VM/network/quota/giám sát"]
    J --> N["Chỉ dữ liệu đã cấp quyền"]
    K --> N
    L --> N
```

Ở nhánh **không thực thi mã**, input chỉ cần được parse thành cấu trúc nghiệp vụ, còn server chọn thao tác thực tế. Ở nhánh **thực thi mã**, ta chủ động chấp nhận một chương trình không tin cậy và phải bảo vệ **toàn bộ kênh mà chương trình đó có thể tác động**.

Các câu hỏi tiên quyết:

- Ai cung cấp mã: user đã xác thực, người ngoài, nhà phát triển plugin, dữ liệu từ tài liệu, hay mô hình AI?
- Ai có thể chỉnh mã sau khi xét duyệt: thư viện, gói phụ thuộc, file workspace hay image/container?
- Mã cần **thực sự** những quyền gì: CPU, stdin, file tạm, thư viện chuẩn, Internet, dữ liệu đầu vào?
- Lỗ hổng nào nằm trong **threat model**: xóa file, đọc secret, truy cập mạng nội bộ, chạy nền, lạm dụng host API, DoS?
- Ai là chủ thể có quyền trên dữ liệu: user cuối, service account hay worker dùng chung?
- Nếu sandbox bị vượt qua hoặc cấu hình sai, hệ thống còn những lớp ngăn chặn nào?

Không có câu trả lời “sandbox an toàn” mà không mô tả cụ thể threat model và khả năng của môi trường.

## 4. Tầng 1: ngăn dữ liệu tới code sink

Một ví dụ code injection trực tiếp trong Python:

```python
# KHÔNG AN TOÀN: expression lấy từ request.
result = eval(request_json["expression"])
```

Ứng dụng có thể chỉ muốn người dùng tính `2 + 3`, nhưng `eval` được thiết kế để đánh giá **biểu thức Python**. Thao tác trên không phải phép tính số học có grammar hẹp: đầu vào đang có quyền chi phối **một bộ diễn giải mã**.

Trong JavaScript:

```javascript
// KHÔNG AN TOÀN: input được biên dịch và thực thi như code.
const calculate = new Function("return " + userExpression);
const result = calculate();
```

Trong nhiều template engine hoặc công cụ tự động hóa, việc biên dịch một chuỗi do client gửi thành **template source hoặc script** có cùng vấn đề ranh giới.

**Biện pháp mạnh nhất** là không cho đầu vào trở thành mã:

1. Nếu cần phép tính, nhận **các toán hạng và phép toán** hoặc parse một grammar số học hạn chế.
2. Nếu cần lọc dữ liệu, nhận JSON schema gồm field/operator/value và để server xây query.
3. Nếu cần chọn workflow, dùng enum và ánh xạ tới hàm cố định.
4. Nếu cần giao diện template, dùng template đã đăng ký và truyền dữ liệu qua variable binding.
5. Nếu cần chạy công cụ, server chọn executable/argument list, không gọi shell với script từ user.

**Một allowlist đặt phía trước `eval` chưa chắc đủ**, nếu allowlist chỉ kiểm tra “không có dấu chấm phẩy”, “không có từ khóa import” hoặc các blacklist ký tự. Một parser ngôn ngữ có nhiều cách viết biểu thức; cần giới hạn **chính ngôn ngữ được cho phép**, không chặn vài token phổ biến.

## 5. Ví dụ thay thế: ngôn ngữ biểu thức số học hẹp thay cho sandbox

Giả sử hệ thống chỉ cần cộng/trừ các số nguyên nhỏ. Ta có thể parse biểu thức bằng `ast.parse` nhưng **không gọi `eval` hoặc `exec`**, và chỉ đi qua các loại node do code chấp thuận.

### 5.1. Python AST evaluator chỉ cho cộng/trừ số nguyên

```python
import ast
import re

MAX_CHARS = 120
MAX_NODES = 48
MAX_DEPTH = 12
MAX_ABS = 1_000_000


def evaluate_small_arithmetic(raw: object) -> int:
    if type(raw) is not str or not (1 <= len(raw) <= MAX_CHARS):
        raise ValueError("Invalid expression length")

    # Hợp đồng ví dụ: chỉ số thập phân, dấu +/-, ngoặc và khoảng trắng.
    if re.fullmatch(r"[0-9+\-() \t]+", raw) is None:
        raise ValueError("Unsupported character")

    try:
        parsed = ast.parse(raw, mode="eval")
    except SyntaxError as exc:
        raise ValueError("Invalid arithmetic syntax") from exc

    if sum(1 for _ in ast.walk(parsed)) > MAX_NODES:
        raise ValueError("Expression too complex")

    def visit(node: ast.AST, depth: int) -> int:
        if depth > MAX_DEPTH:
            raise ValueError("Expression too deeply nested")

        if isinstance(node, ast.Expression):
            value = visit(node.body, depth + 1)
        elif isinstance(node, ast.Constant) and type(node.value) is int:
            value = node.value
        elif isinstance(node, ast.UnaryOp) and type(node.op) in (
            ast.UAdd,
            ast.USub,
        ):
            operand = visit(node.operand, depth + 1)
            value = operand if type(node.op) is ast.UAdd else -operand
        elif isinstance(node, ast.BinOp) and type(node.op) in (
            ast.Add,
            ast.Sub,
        ):
            left = visit(node.left, depth + 1)
            right = visit(node.right, depth + 1)
            value = (
                left + right
                if type(node.op) is ast.Add
                else left - right
            )
        else:
            raise ValueError("Unsupported arithmetic expression")

        if abs(value) > MAX_ABS:
            raise ValueError("Result out of range")
        return value

    return visit(parsed, 0)
```

Các đặc điểm quan trọng:

- Input phải là **string đúng kiểu**, ngắn và dùng ký tự trong grammar rất hẹp.
- AST chỉ chấp nhận `Expression`, hằng số nguyên, phép cộng/trừ và toán tử dấu đơn. `Call`, `Attribute`, `Subscript`, `Name`, `Lambda`, comprehension... không có nhánh xử lý và bị từ chối.
- Có trần cho chiều dài, số node, độ sâu và độ lớn kết quả.
- **Không có chỗ nào đánh giá node bằng Python code interpreter**.
- Ngay cả AST parsing cũng tiêu thụ tài nguyên, nên giới hạn input **trước** khi parse là có ý nghĩa.

Ví dụ sử dụng:

```python
assert evaluate_small_arithmetic("2 + (3 - 1)") == 4
assert evaluate_small_arithmetic("-5 + 2") == -3

for invalid in ("open('/tmp/x')", "2 ** 10000", "x + 1"):
    try:
        evaluate_small_arithmetic(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError("Unexpectedly accepted invalid input")
```

**Đây không phải “Python sandbox” cho phép chạy chương trình tùy ý.** Đây là một *interpreter cho ngôn ngữ con* với thao tác rất hạn chế. Nếu mở rộng sang hàm, lặp, truy cập object hay import, tính chất an toàn phải được đánh giá lại. Nếu cần số thập phân, chia, mũ hoặc công thức kinh doanh, phải định nghĩa riêng về overflow, precision, độ phức tạp và kiểu số.

### 5.2. Vì sao `ast.literal_eval` không tự giải quyết mọi vấn đề?

`ast.literal_eval` có thể hữu ích để parse một tập Python literal được hỗ trợ mà không đánh giá lời gọi hàm tùy ý. Nhưng nó **không phải parser chung cho công thức số học** và không có bảo đảm rằng input quá lớn hoặc quá sâu **không thể làm cạn tài nguyên**. Không nên quảng bá nó như một sandbox hoàn chỉnh cho dữ liệu không tin cậy.

Tốt hơn: nếu API nhận JSON, dùng JSON parser có giới hạn kích thước/độ sâu và schema; nếu cần công thức, dùng một grammar chuyên biệt được kiểm tra tài nguyên và bảo đảm không có quyền I/O.

## 6. Tầng 2: “giới hạn global” hoặc “xóa builtins” không phải sandbox tin cậy

Một số ứng dụng cố chạy Python không tin cậy bằng cách chỉ định môi trường `globals` hạn chế:

```python
# KHÔNG DÙNG để bảo vệ trước code tùy ý.
result = eval(untrusted_expression, {"__builtins__": {}}, {})
```

Ý tưởng là “đã bỏ builtins nên không còn gọi được thao tác nguy hiểm”. Đây **không phải ranh giới an ninh đáng tin cậy** trước input cố ý đối kháng. Python runtime có hệ đối tượng phong phú, cơ chế introspection và nhiều tính năng mà một phép lọc dictionary không thể mô hình hóa đầy đủ. Ngoài ra, ngay cả biểu thức không có I/O vẫn có thể làm cạn CPU/RAM nếu không giới hạn.

Tương tự với JavaScript:

```javascript
// Không xem Node.js vm là cơ chế cô lập bảo mật cho code đối kháng.
import vm from "node:vm";

const context = vm.createContext({ value: 3 });
const result = vm.runInContext(userSuppliedCode, context);
```

`node:vm` cho phép thực thi mã trong một context riêng, **không có cam kết biến nó thành security sandbox** đối với code không tin cậy. Đưa object/hàm của host vào context còn có thể trao thêm năng lực ngoài ý định, tùy thiết kế và các ranh giới của runtime.

**Quy tắc:** sandbox dựa hoàn toàn vào các phép sửa global/object của ngôn ngữ động thường rất dễ sai. Không dùng nó làm lớp bảo vệ duy nhất khi có nhiều tenant, dữ liệu nhạy cảm hoặc người dùng đối kháng.

## 7. Tầng 3: tiến trình riêng không tự động cách ly quyền

Tạo process mới giúp tách không gian địa chỉ và quản lý thời gian chạy tốt hơn so với thực thi code ngay trong web server. Nhưng một tiến trình con có thể **thừa hưởng** những đặc quyền và tài nguyên nguy hiểm:

- UID/GID hoặc access token của dịch vụ cha.
- Environment variables chứa khóa API và database credentials.
- Quyền đọc/ghi các thư mục chia sẻ.
- Network reachability tới database nội bộ, cloud metadata hoặc dịch vụ quản trị.
- File descriptors, socket hoặc handle được kế thừa nếu cấu hình cho phép.
- Current working directory có dữ liệu nhạy cảm.
- Quyền tạo nhiều tiến trình con hoặc ghi quá nhiều dữ liệu.

Ví dụ việc gọi:

```python
# CHỈ minh họa tạo process, không phải biện pháp sandbox hoàn chỉnh.
subprocess.run(
    ["python3", "-I", "-S", script_path],
    shell=False,
    timeout=5,
)
```

không chứng minh rằng script an toàn. `-I` và `-S` thay đổi những khía cạnh khởi tạo của Python interpreter; chúng **không tự chặn filesystem, network, system calls hoặc quyền của account**. `shell=False` chặn một nhóm shell injection ở lời gọi process, nhưng script vẫn có thể thực hiện những thao tác mà interpreter và OS cho phép.

**Ranh giới process tốt hơn chạy trong cùng runtime**, nhưng chỉ có ý nghĩa bảo mật tương ứng với **các chính sách quyền do hệ điều hành thực sự cưỡng chế**.

## 8. Tầng 4: container là lớp cô lập hữu ích, không phải hộp kín tuyệt đối

Container thường dùng namespace, cgroup, mount và các cơ chế của hệ điều hành để đóng gói workload. Nó hữu ích để chạy job trong môi trường tái lập và hạn chế tài nguyên, nhưng nhiều môi trường container Linux **chia sẻ kernel của host**.

Một container có thể bị cấu hình quá rộng nếu:

- Chạy với `--privileged` hoặc capabilities không cần thiết.
- Mount `/var/run/docker.sock` hoặc control socket có quyền cao.
- Mount thư mục chứa secret, source code, dữ liệu user khác hoặc filesystem host ở chế độ ghi.
- Chạy dưới một UID/quyền không cần thiết, hoặc không dùng user namespace khi phù hợp.
- Có egress network tới tài nguyên nội bộ/Internet không cần thiết.
- Không giới hạn CPU, RAM, PID, disk và số job đồng thời.
- Cho phép sửa nội dung image, executable, cấu hình runtime hoặc policy giám sát.

**Container mặc định không phải lời hứa rằng untrusted code không thể chạm host.** Ngoài cấu hình, kernel/container runtime cũng có thể có lỗi; do đó cần quản lý patch, giảm bề mặt syscall, dùng cơ chế như seccomp và mandatory access control phù hợp (AppArmor/SELinux), và phân lớp cách ly cao hơn theo threat model.

### 8.1. Tập chính sách cho một code runner

Ví dụ yêu cầu thiết kế ở mức chính sách:

| Tài nguyên | Mặc định nên là gì? | Mở quyền khi nào? |
| --- | --- | --- |
| Filesystem host | Không mount | Chỉ mount dữ liệu đầu vào tối thiểu, ưu tiên read-only |
| Workspace | Riêng cho từng job/tenant | Chỉ tài nguyên đã cấp quyền, dọn khi kết thúc |
| Root filesystem | Read-only nếu workload cho phép | Có vùng tạm riêng được giới hạn |
| OS privileges | Non-root, bỏ capability không cần | Chỉ cấp từng quyền có lý do rõ ràng |
| Network | Deny egress và ingress theo mặc định | Chỉ mở đích/giao thức được phê duyệt qua policy cưỡng chế |
| Secrets | Không inject vào job untrusted | Trường hợp hiếm cần một capability hẹp, không phải key gốc |
| CPU/RAM/PID | Có quota | Theo ngân sách được phê duyệt |
| Runtime | Image/policy được quản lý | Không cho mã user sửa policy hoặc runtime |
| Logging/output | Giới hạn kích thước, loại bỏ secret | Chỉ gửi kết quả đã sanitize/kiểm tra quyền |

Trong thực tế, **lệnh Docker hoặc cấu hình Kubernetes đơn lẻ không tự bảo đảm tất cả các hàng trên**. Chẳng hạn network policy cần enforcement thực sự của CNI/firewall; quota lưu trữ và dung lượng log phải do hạ tầng kiểm soát; node/cluster có thể có đặc quyền và cấu hình riêng.

### 8.2. Cách ly cấp VM/microVM

Khi phải xử lý code đối kháng có nguy cơ cao, có thể cân nhắc **VM/microVM** hoặc công nghệ cách ly hệ thống mạnh hơn container thường, với kernel/ranh giới riêng theo kiến trúc. Chúng có thể tăng chi phí vượt qua ranh giới, nhưng **không làm an toàn mọi host API, mạng, secret hay sai sót phân quyền**. Hơn nữa, hypervisor, firmware và lớp quản trị vẫn có thể có lỗi hoặc cấu hình sai.

Định nghĩa mức bảo đảm cần dựa trên threat model và bằng chứng kiểm thử, không dựa trên nhãn “VM”, “container”, “rootless” hay “secure runtime” đơn lẻ.

## 9. Browser sandbox, iframe và Same-Origin Policy

Trình duyệt có các cơ chế cách ly giữa trang, origin và context script, nhưng chúng không tương đương với một môi trường cho chạy mọi HTML/JS tùy ý rồi tin rằng sẽ an toàn.

Ví dụ một trang muốn nhúng HTML chưa tin cậy:

```html
<iframe sandbox src="https://untrusted.example/widget"></iframe>
```

Thuộc tính `sandbox` có thể giảm một số quyền theo tập token được cấp. Tuy nhiên:

- Các token như `allow-scripts`, `allow-same-origin`, `allow-forms` và top-navigation có hệ quả riêng.
- Sự kết hợp quyền không phù hợp có thể làm mất tác dụng cách ly mong đợi; đặc biệt cần cẩn thận với nội dung **cùng origin** và việc đồng thời cho script cùng same-origin.
- Same-Origin Policy là một phần của mô hình trình duyệt; nó không phải authorization đối với API backend.
- Cần xác minh `postMessage` với origin và schema cụ thể, không tin message từ mọi frame.
- CSP và Trusted Types (nếu áp dụng) có thể hỗ trợ giảm rủi ro DOM XSS, nhưng không chứng minh iframe hay nguồn dữ liệu là đáng tin cậy.

Ví dụ nhận message có kiểm tra nguồn:

```javascript
const allowedOrigin = "https://untrusted.example";

window.addEventListener("message", (event) => {
  if (event.origin !== allowedOrigin) return;

  const data = event.data;
  if (
    !data ||
    typeof data !== "object" ||
    data.type !== "render-complete" ||
    typeof data.jobId !== "string"
  ) {
    return;
  }

  // Kiểm tra thêm jobId thuộc phiên/người dùng nào trước khi cập nhật UI.
});
```

Đoạn trên minh họa **kiểm tra origin và schema**; một ứng dụng thực tế còn cần xác thực quan hệ giữa window/source, frame hiện hành và session/job, nhất là khi nhiều iframe cùng origin. Không dùng thông điệp phía client làm chứng cứ ủy quyền cho thao tác nhạy cảm.

## 10. WebAssembly và các runtime nhúng: host functions là ranh giới quyết định

WebAssembly (*Wasm*) cho phép thực thi module trong mô hình bộ nhớ và lệnh được giới hạn bởi runtime. Nó có thể là một nền tảng hữu ích để xây sandbox, nhưng **module có thể được cấp năng lực thông qua imports/host functions**.

Nếu host cung cấp các hàm như:

```text
read_document(document_id)
fetch_url(url)
write_report(report_id, bytes)
get_secret(name)
```

thì module chưa tin cậy có thể **gọi những hàm đó trong phạm vi mà host cho phép**, ngay cả khi nó không thoát khỏi bộ nhớ Wasm. Nếu host không kiểm tra tenant/ACL trên từng lời gọi, mã đối kháng có thể lợi dụng một capability hợp lệ để truy cập sai dữ liệu.

Bởi vậy:
- Chỉ expose imports tối thiểu; ưu tiên API read-only cho dữ liệu không nhạy cảm.
- Mỗi host call phải kiểm tra **subject, action, resource, context**.
- Giới hạn memory, stack, thời gian và, khi runtime hỗ trợ, **fuel/epoch interruption** hoặc cơ chế tương đương.
- Tắt các năng lực host không cần thiết: filesystem, clock, random, network, environment.
- Khi dùng WASI, quyền preopened directories, file descriptors và network phải được xem xét rõ.
- Không coi “Wasm memory-safe” là “toàn hệ thống không có lỗ hổng”. Host, runtime, import API, native extension và hạ tầng vẫn là attack surface.

**Capability-based security** đặc biệt hữu ích ở đây: mã chỉ sở hữu *handle* hoặc giao diện hẹp để thực hiện thao tác cho phép, thay vì được trao secret hoặc quyền DB/OS rộng.

## 11. Sandboxing template, expression và plugin không giống nhau

Một số hệ thống cung cấp “sandbox mode” cho template engine hoặc bộ đánh giá biểu thức. Sandbox có thể hạn chế truy cập thuộc tính, lời gọi hàm, filter, tag và object do host cung cấp. Nhưng những cấu hình này thường **có phạm vi bảo vệ cụ thể, không phải chứng chỉ chống mọi code injection**.

Ví dụ:
- **Template:** nếu người dùng chỉ được cung cấp dữ liệu, ứng dụng nên giữ template source cố định. Biên dịch template source do user nhập có thể là *server-side template injection* ngay cả khi engine có cơ chế sandbox.
- **Expression engine:** một grammar hẹp cho phép toán và so sánh có thể an toàn hơn cho công thức nghiệp vụ so với chạy một ngôn ngữ script chung.
- **Plugin:** plugin có thể là mã bên thứ ba “hợp lệ” nhưng vẫn chưa đáng tin; version, supply chain, imports, filesystem và egress cần được xem xét.
- **Notebook/code runner:** cho phép người dùng chạy code là tính năng chủ đích, nhưng cần cách ly account, secret, network, lưu trữ và tài nguyên cho từng job.
- **AI-generated code:** mã do một mô hình tạo từ dữ liệu hoặc prompt phải được xem như **mã không tin cậy** nếu chưa qua xác minh và policy; AI không tự cấp quyền cho code được sinh ra.

Một sandbox “chỉ cho gọi các hàm tiện ích” vẫn có thể nguy hiểm nếu các hàm tiện ích đang có quyền đọc tài liệu nhạy cảm, query dữ liệu không scope, chạy command hoặc gửi HTTP tới đích bất kỳ.

## 12. Host API và object được cấp vào sandbox: quyền trao nhầm

Trong các runtime nhúng, người phát triển có thể đưa object/hàm vào sandbox để code bên trong làm việc:

```javascript
// Pseudocode: minh họa nguy cơ capability quá rộng.
const sandboxApi = {
  loadReport: hostLoadReport,
  sendHttpRequest: hostHttpRequest,
  saveFile: hostSaveFile
};

executeUntrustedCodeWithApi(code, sandboxApi);
```

Nếu `hostLoadReport` cho phép truyền report ID bất kỳ và đọc bằng quyền service account, sandbox có thể trả báo cáo của người khác mà **không hề escape**. Nếu `sendHttpRequest` cho phép gọi URL tùy ý, dữ liệu có thể đi qua mạng. Nếu `saveFile` có thể ghi vào thư mục dùng chung, chương trình có thể ảnh hưởng đến job khác.

Một API tốt hơn nên:
1. Cấp **handle cho đúng tài nguyên** thay vì cho biết ID rồi truy vấn toàn bộ hệ thống.
2. Bind quyền vào **principal và job hiện tại**, không vào quyền toàn cục của backend.
3. Kiểm tra ACL/role/action trên **mỗi thao tác**, không tin tham số `userId` do sandbox truyền.
4. Giới hạn kích thước input/output và tần suất gọi API.
5. Cấm truy cập tài nguyên mà job không cần; tắt các hàm tổng quát như `runCommand` khi không có lý do.
6. Thu hồi capability khi job kết thúc, quyền thay đổi hoặc timeout.
7. Ghi audit có giới hạn và bảo vệ dữ liệu nhạy cảm.

**Sandbox là một điểm thực thi, còn authorization là chính sách xuyên qua mọi điểm tác động.** Việc cách ly bộ nhớ không tự sửa một API được cấp quyền quá rộng.

## 13. Network: “mã không ra Internet” chưa đủ để chặn mọi đường đi

Network access có nhiều lớp:

- Truy cập trực tiếp Internet qua HTTP/HTTPS.
- Truy cập **dịch vụ nội bộ** trong VPC/cluster.
- Truy cập database, cache, metadata endpoint hoặc message broker.
- Truy cập proxy, DNS resolver và những dịch vụ egress được cấp sẵn.
- Truy cập control plane hoặc API quản trị có network route.
- Gửi dữ liệu qua một **host API** dù network từ sandbox bị chặn trực tiếp.

Nếu code runner chỉ cần nhận input rồi xuất kết quả tính toán, nguyên tắc phù hợp là **không có network theo mặc định**. Nếu cần tải package hoặc gọi một dịch vụ ngoài, hãy cân nhắc tạo môi trường chuẩn bị riêng có kiểm soát; không mở egress tự do cho job untrusted.

Với allowlist domain, phải đánh giá thêm DNS/IP/redirect, proxy, endpoint nội bộ và tính hiệu lực của chính sách mạng. Một kiểm tra chuỗi hostname trước khi gửi request **không chứng minh** lưu lượng thực tế không tới địa chỉ ngoài danh sách. Quyền network cần được **cưỡng chế ở lớp phù hợp**, không chỉ qua lời hứa của mã trong sandbox.

### Secret và outbound channel

Ngay cả khi network trực tiếp bị tắt, không được mount secret vào workspace rồi tin rằng “không thể gửi ra ngoài”. Kết quả stdout, artifact đầu ra, log, lỗi, dữ liệu gửi qua host API hoặc job result có thể trở thành **kênh tiết lộ thông tin**. Chính sách bảo vệ phải giới hạn cả **quyền đọc secret** lẫn **kênh xuất dữ liệu**.

## 14. Filesystem, process identity và dữ liệu nhiều tenant

Một sandbox có thể chia sẻ thư mục cache hoặc volume với job khác. Nếu quyền hệ điều hành quá rộng, người chạy code có thể:

- Đọc input/output của một tenant khác.
- Sửa dependency, executable hoặc cấu hình mà job kế tiếp sử dụng.
- Tạo symlink hoặc thay đổi file giữa lúc kiểm tra và lúc dùng.
- Đọc file credential được mount hoặc thừa hưởng qua environment.
- Để lại artifact có cấu trúc nguy hiểm cho tầng xử lý tiếp theo.

Các lớp phòng vệ thích hợp:

- Workspace **riêng cho từng job**, không chia sẻ đường ghi tùy ý.
- Read-only mount cho input khi có thể; output vào vùng riêng có quota.
- Non-root và UID/GID phù hợp; không cho container/runner tự tăng quyền.
- Chặn ghi vào executable, policy và thư mục hệ thống.
- Quản lý symlink/path traversal/TOCTOU khi xử lý file do user tạo.
- Dọn workspace, tiến trình và credential sau job; không tái sử dụng một trạng thái bị mã trước sửa nếu chưa reset.
- Khi tải kết quả, kiểm tra lại **quyền của người nhận đối với artifact**, không chỉ quyền của job tạo artifact.

**Tách tenant bằng tên thư mục hoặc một biến môi trường không phải ranh giới bảo mật** nếu process vẫn có thể truy cập đường dẫn khác theo quyền OS.

## 15. Resource exhaustion: sandbox an toàn về quyền vẫn có thể bị DoS

Mã không cần quyền network hay file để tiêu hao tài nguyên:

```python
# Ví dụ tính toán hữu hạn để minh họa ngân sách CPU;
# không chạy những vòng lặp không giới hạn trong production.
def bounded_work(items):
    total = 0
    for item in items[:1000]:
        total += item
    return total
```

Ngay cả phép tính hợp lệ cũng có thể trở nên tốn kém khi input lớn, độ sâu đệ quy cao, có thuật toán độ phức tạp xấu hoặc được chạy đồng thời quá nhiều job. Những giới hạn phải được **cưỡng chế ngoài mã không tin cậy**, không dựa vào việc code trong sandbox tự dừng.

### Các ngân sách cần định nghĩa

| Tài nguyên | Nguy cơ | Cách giới hạn |
| --- | --- | --- |
| CPU | Tác vụ kéo dài hoặc tính toán quá lớn | CPU quota, wall-clock deadline, queue budget |
| RAM | Cấp phát vượt mức làm ảnh hưởng worker/node | Memory limit và cơ chế dừng |
| PID/thread | Tạo nhiều process/thread | Giới hạn PID và concurrency |
| Disk/tmp | Tạo file lớn hoặc rất nhiều file | Quota, giới hạn inode, cleanup |
| Stdout/stderr | Flood log hoặc giữ buffer quá lớn | Giới hạn byte, stream có trần |
| Network | Mở nhiều kết nối hoặc tải tài nguyên | Deny/egress quota/rate limit |
| API/DB host | Gọi lặp API được cấp | Quota mỗi capability, circuit breaker |
| Queue | Tạo vô hạn job con | Số job và chu kỳ thực thi tối đa |
| Output artifact | Tệp kết quả quá lớn hoặc độc hại | Kích thước, kiểm tra định dạng và quyền tải |

**Timeout của request HTTP không luôn dừng tác vụ thật.** Nếu backend trả `504` nhưng worker vẫn chạy, việc lạm dụng tài nguyên có thể tiếp tục. Phải xác minh tiến trình, process tree, container/VM và các job con được hủy hoặc thu hồi theo chính sách.

### Nhiều lớp giới hạn

Một thiết kế có thể kết hợp:
- Validation giới hạn input trước khi đưa vào runner.
- Cgroup/job object/quota ở OS.
- Giới hạn fuel/memory của runtime nếu có.
- Deadline ở orchestrator, cùng cơ chế kill chắc chắn.
- Hạn mức số job theo user/tenant.
- Autoscaling có trần và bảo vệ dịch vụ khác bằng resource isolation.

Không coi một thiết lập `timeout=5` đơn lẻ là bằng chứng mọi CPU, RAM, disk và child process đã được giải phóng.

## 16. Một kiến trúc code runner thực tế theo phòng vệ nhiều lớp

Một môi trường chấm bài hoặc tính toán mã được nộp có thể thiết kế thành các thành phần:

```mermaid
flowchart TD
    A["Client gửi source + ngôn ngữ + input"] --> B["API authenticate, validate, authorize"]
    B --> C["Job spec schema có giới hạn"]
    C --> D["Queue có quota theo principal"]
    D --> E["Orchestrator tạo runner mới"]
    E --> F["Runner non-root, FS riêng, không secret"]
    E --> G["Policy: network deny, syscall/OS isolation, CPU/RAM/PID quota"]
    F --> H["Compile / execute code"]
    G --> H
    H --> I["Thu output có giới hạn"]
    I --> J["Đánh giá trạng thái, làm sạch artifact"]
    J --> K["Lưu kết quả với ACL theo job"]
    K --> L["Client tải kết quả qua authorization"]
```

### Phân chia trách nhiệm

| Thành phần | Việc phải làm | Điều không được giả định |
| --- | --- | --- |
| API | Authenticate, kiểm tra quyền và schema job | Một token đúng nghĩa user có quyền chạy vô hạn |
| Queue | Giới hạn số job, ưu tiên, retry, dedup | Retry không làm tăng chi phí |
| Orchestrator | Tạo môi trường, gán tài nguyên, thu hồi | Runner tự luôn kết thúc đúng lúc |
| Runtime | Thực thi mã theo ngôn ngữ/phiên bản cho phép | Runtime không bao giờ có lỗi |
| OS isolation | Cưỡng chế filesystem/network/process/quota | Container mặc định chặn mọi host access |
| Host API | Chỉ cấp thao tác tối thiểu có kiểm tra quyền | Module có quyền đọc dữ liệu tùy ý |
| Result store | Lưu đầu ra có ACL/TTL | Kết quả do user tạo là an toàn để render |
| Observability | Ghi trạng thái, độ trễ, giới hạn, sự cố | Log có thể chứa raw code/secret không hạn chế |

**Không nên cho web server trực tiếp chạy mã user trong cùng process, cùng account và cùng vùng secret.** Nên tách worker và thiết kế rõ khi nào một job được nhận, chạy, thu hồi và cấp quyền tải kết quả.

### 16.1. Phân tách build/compile khỏi run

Một số ngôn ngữ cần biên dịch mã trước khi chạy. Giai đoạn build có thể tải dependency, chạy build script, gọi compiler/plugin và ghi tệp. **Build cũng là thực thi mã hoặc xử lý input không tin cậy**, không được coi là hoàn toàn an toàn chỉ vì “chưa chạy chương trình cuối”.

Nếu cần dependencies:
- Dùng bộ dependency được kiểm soát hoặc registry/proxy có chính sách rõ.
- Không cấp token registry/secret cho build của user.
- Không cho script cài đặt chạy trong môi trường có quyền cao.
- Áp dụng quota và isolation cho cả build lẫn run.
- Kiểm tra integrity/image provenance phù hợp, nhưng không coi package ký số là bằng chứng không gây hại.

### 16.2. Không chia sẻ runtime state giữa các job

Tái sử dụng interpreter/context hoặc container giữa nhiều user có thể để lại global state, module cache, file tạm, process hoặc dữ liệu. Nếu phải tái sử dụng để tối ưu chi phí, cần chứng minh cơ chế **reset/recreation** đáp ứng threat model; khởi tạo mới cho mỗi job thường đơn giản hơn về ranh giới tin cậy.

## 17. Một “sandbox API” có thể bị dùng sai mà không hề có escape

Giả sử mã trong sandbox được cung cấp công cụ:

```text
tool: generate_report(report_id)
tool: read_database_row(table, id)
tool: fetch_document(url)
```

Nếu host không cưỡng chế quyền, mã có thể thử một `report_id` hoặc `id` ngoài tenant mà không cần phá isolation. Lỗi là **ủy quyền quá rộng cho capability**.

**Cách thiết kế đúng hơn:**
- Không expose `read_database_row(table,id)` tổng quát nếu job chỉ được xem một tập dữ liệu.
- Cấp handle cho một file/dataset cụ thể, chỉ đọc và có giới hạn.
- Đặt tenant, principal và action permission ở host policy, không tin chúng do sandbox khai.
- Kiểm tra mỗi request bằng chính quyền hiện hành; cache kết quả phải được scope đúng.
- Giới hạn số lời gọi, byte tải về và thời gian.
- Thu hồi quyền sau job hoặc khi user bị thu hồi access.

Đây là sự khác biệt giữa **sandbox giới hạn lệnh thực thi** và **authorization xác định tác động nào được phép**. Hai lớp phải có bằng chứng kiểm thử riêng.

## 18. Các quan niệm sai thường gặp

**“Chạy trong Docker là sandbox an toàn tuyệt đối.”** Không. Cần xem cấu hình quyền, mount, namespace, kernel, network, secret, quota và lỗi triển khai.

**“Bỏ `__builtins__` khiến Python `eval` an toàn.”** Không đủ để tin cậy trước code đối kháng; còn có bề mặt runtime và vấn đề tài nguyên. Đừng dùng cách đó làm security boundary.

**“Node `vm` tạo một context khác nên là security sandbox.”** Một execution context không phải bảo đảm cô lập bảo mật với code không tin cậy. Cần dùng ranh giới phù hợp và hạn chế host capabilities.

**“Không cho network thì không còn rò rỉ dữ liệu.”** Không nếu mã vẫn đọc secret và gửi qua stdout, artifact, log hoặc host API.

**“Mã Wasm không thể truy cập file nên mọi host function đều an toàn.”** Không. Khả năng được host cấp có thể truy cập dữ liệu vượt quyền hoặc gây DoS.

**“Timeout HTTP 5 giây sẽ tự tắt mọi code nguy hiểm.”** Không. Cần xác minh process/VM/job đã dừng và tài nguyên được thu hồi.

**“Sandbox đủ mạnh nên không cần authorization.”** Sai. Người dùng phải có quyền với dữ liệu, hành động, tool và đầu ra; sandbox thường không hiểu chính sách nghiệp vụ.

**“Code được model AI tạo nên an toàn hơn code user.”** Không nên suy ra điều đó. Output từ mô hình là một nguồn mã cần kiểm tra và cô lập như những nguồn chưa tin cậy khác.

**“Một blacklist keyword đủ để bảo vệ `eval`.”** Không. Ngôn ngữ lập trình có nhiều cơ chế biểu diễn và tính toán; nên tránh code sink hoặc dùng một grammar nhỏ rõ ràng.

**“Thư viện sandbox đã được cập nhật nên không còn nguy cơ escape.”** Cập nhật làm giảm rủi ro đã biết, không chứng minh hết lỗi mới/cấu hình sai/quyền host quá rộng.

## 19. Kiểm thử bảo mật sandbox: đánh giá hành vi bị cấm

Không chỉ kiểm thử “chạy một chương trình hợp lệ ra kết quả đúng”. Cần kiểm thử **những khả năng phải bị chặn** và **khả năng khôi phục sau lỗi**.

### 19.1. Ma trận kiểm thử

| Tình huống | Thuộc tính cần chứng minh | Kỳ vọng |
| --- | --- | --- |
| Công thức `2+(3-1)` | Grammar hẹp | Tính đúng mà không chạy Python code |
| Biểu thức có function call | No-eval parser | Bị từ chối trước đánh giá |
| Biểu thức quá dài/sâu | Input/resource bound | Bị từ chối |
| User chưa có quyền chạy code | Job authorization | Không tạo job |
| Mã được yêu cầu đọc file secret | Filesystem isolation | Không đọc được |
| Mã thử kết nối dịch vụ ngoài policy | Network isolation | Không kết nối được |
| Mã yêu cầu host API đọc dữ liệu tenant khác | Capability authorization | Bị từ chối |
| Mã tạo nhiều process/thread | PID quota | Bị giới hạn |
| Mã sinh output rất lớn | Output limit | Cắt/hủy theo chính sách |
| Mã chạy quá deadline | Process/VM lifecycle | Dừng và thu hồi tài nguyên |
| Mã tạo file tạm rồi lỗi | Cleanup | Không để lại dữ liệu cho job khác |
| Hai job khác tenant chạy đồng thời | Cross-tenant isolation | Không đọc/ghi dữ liệu lẫn nhau |
| Worker có mount cấu hình nhạy cảm | Secret management | Mount không tồn tại hoặc không đọc được |
| Job bị hủy giữa chừng | Cancellation | Không tiếp tục chạy ngầm |
| Runner dùng image lỗi thời | Patch management | Bị chặn hoặc có quy trình cập nhật |
| API nhận artifact HTML từ code | Output XSS | Kết quả không được render như script tùy ý |
| Mã được build từ dependency bên ngoài | Supply-chain boundary | Build cũng bị cô lập |
| Khôi phục job từ cache | Ownership/TTL | Cache không lộ dữ liệu khác tenant |
| Host API thay đổi quyền trong lúc chạy | Authorization freshness | Kiểm tra theo chính sách hiện hành |
| Nâng cấp sandbox runtime | Regression | Bộ test ranh giới chạy lại |

Các ca kiểm thử nên thực hiện trong **môi trường cô lập được phép**, dùng tài nguyên giả và mục tiêu kiểm tra rõ ràng. Không cần sử dụng chuỗi khai thác phá hoại hoặc làm gián đoạn hạ tầng thật để xác minh những hành vi bị cấm.

### 19.2. Unit test grammar thay cho `eval`

Với hàm `evaluate_small_arithmetic` ở mục 5:

```python
import pytest

@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("2 + (3 - 1)", 4),
        ("-5 + 2", -3),
        ("100 - 20 - 3", 77),
    ],
)
def test_allowed_arithmetic(expression, expected):
    assert evaluate_small_arithmetic(expression) == expected


@pytest.mark.parametrize(
    "expression",
    [
        "open('file')",
        "x + 1",
        "1 ** 100",
        "[1, 2]",
        "2 * 3",
        "1 + " + "1" * 121,
        None,
        2,
    ],
)
def test_rejects_unsupported_expressions(expression):
    with pytest.raises(ValueError):
        evaluate_small_arithmetic(expression)
```

Các test này chứng minh hàm cố tình **không có khả năng chạy Python tùy ý**, chứ không đo sức mạnh của một OS sandbox. Với các chức năng thực thi code thực sự, cần integration test các quyền và giới hạn OS/network/host API riêng.

### 19.3. Integration test runner

Khi có runner thật, cần chứng minh:

1. Job chạy bằng principal OS ít quyền, không có secret không cần thiết.
2. Filesystem và working directory được tạo riêng, reset/cleanup đúng sau job.
3. Network policy thực sự được cưỡng chế, không chỉ là một thuộc tính cấu hình.
4. Host API từ chối request ngoài tenant/ACL ngay cả khi runner còn hoạt động.
5. Output/log/artifact có trần byte, quota, TTL và ownership.
6. Hết deadline sẽ dừng **thực sự** process group, container/VM và job con theo chính sách.
7. Build/compile stage chịu cùng chính sách hoặc mạnh hơn run.
8. Lỗi ở một job không làm ảnh hưởng worker hoặc dữ liệu của job khác.
9. Image/runtime được cập nhật và quyền/surface được review khi nâng cấp.
10. Telemetry đủ để điều tra sự cố nhưng không ghi raw secret hoặc code/data nhạy cảm vượt chính sách.

Đánh giá phải gắn với cấu hình thật của runner và nền tảng triển khai. Test chạy dưới tài khoản quản trị hoặc local developer có thể không phản ánh đúng ranh giới production.

### 19.4. Review ngoại lệ quyền

Nếu một job cần mở network hoặc mount file đặc biệt, đó là một **ngoại lệ** cần ghi lại:
- Lý do nghiệp vụ và tác vụ cụ thể.
- Tài nguyên được phép và thời hạn.
- Chứng cứ rủi ro đã được đánh giá.
- Chủ sở hữu chính sách và quy trình thu hồi.
- Test được bổ sung cho capability đó.
- Tác động tới cross-tenant isolation và quota.

Mục tiêu không phải “sandbox không bao giờ được phép làm gì”, mà là **mỗi quyền được cấp có chủ đích và được kiểm chứng**.

## 20. Phân biệt sandbox escape với những lỗi bảo mật khác

Có thể quan sát cùng một hậu quả là “đọc được dữ liệu không mong muốn”, nhưng nguyên nhân khác nhau:

| Hiện tượng | Nguyên nhân có thể | Cách sửa tương ứng |
| --- | --- | --- |
| Mã trong sandbox đọc secret được mount | Secret được đưa vào phạm vi runner | Không inject/mount secret, quyền FS tối thiểu |
| Mã gọi API host đọc tenant khác | Thiếu authorization tại host API | Ràng buộc principal/ACL mỗi lời gọi |
| Mã gửi dữ liệu qua endpoint đã được phép | Egress policy/host API quá rộng | Hạn chế đích, khả năng xuất dữ liệu |
| Mã tạo quá nhiều file/process | Thiếu quota | Giới hạn OS, cleanup, số job |
| Mã vượt kernel isolation | Lỗi kernel/runtime hoặc cấu hình | Patch, giảm surface, tăng lớp cô lập |
| Parser biểu thức cho phép gọi function | Grammar quá rộng, code sink | Không eval; AST whitelist/DSL |
| Artifact HTML chạy script trong trình duyệt | Output XSS | Encode/iframe sandbox/CSP và policy |
| Job khác đọc được file chung | Cross-tenant FS isolation sai | Workspace riêng, quyền OS và ACL |

**Không sửa mọi vấn đề bằng cách tăng container isolation.** Một host API cho phép đọc dữ liệu ngoài quyền vẫn cần sửa chính sách authorization, cho dù runtime được chuyển từ container sang microVM.

## 21. Tình huống tổng hợp: hệ thống chấm bài lập trình

Một nền tảng học trực tuyến nhận:
- `sourceCode`: mã do học viên nhập.
- `language`: ngôn ngữ được chọn từ tập hỗ trợ.
- `testCaseId`: bộ kiểm thử đã đăng ký.
- `submissionId`: định danh bài nộp.

Thiết kế dễ gặp rủi ro là backend chạy mã ngay trong cùng process hoặc trong một container dùng chung, với database credential và đường network tới hệ thống nội bộ, rồi cho học viên tải log/output tự do.

**Thiết kế phòng thủ nên phân vai:**

1. **API xác thực/authorization:** kiểm tra học viên có quyền nộp bài trong khóa học, giới hạn số lần và kích thước source.
2. **Job schema:** nhận ngôn ngữ từ enum, test case từ dữ liệu server, không cho client tự chọn executable hoặc lệnh shell.
3. **Orchestration:** tạo worker riêng cho job, không dùng credential của backend ở runtime không tin cậy.
4. **Isolation:** hạn quyền OS, read-only base image, workspace/tệp đầu vào được cấp riêng; network deny theo mặc định.
5. **Compile/run:** cả hai pha chịu quota/timeout, không cấp khả năng tải package hoặc chạy script cài đặt tùy ý nếu không cần.
6. **Host APIs:** nếu có hàm truy cập testcase, chỉ cấp đúng test cases của job; không lộ đáp án bí mật qua API/volume.
7. **Output:** giới hạn byte, che secret, kiểm tra nội dung khi render web; log và artifact có ACL.
8. **Lifecycle:** cancel/retry có giới hạn, thu hồi process/worker, dọn workspace và thời hạn lưu.
9. **Giám sát:** theo dõi CPU/RAM/PID, lỗi policy và nỗ lực truy cập tài nguyên ngoài quyền.
10. **Security testing:** chạy test permission denial và cross-tenant, benchmark ngân sách tài nguyên, kiểm tra khi nâng cấp runtime.

### Câu hỏi vận dụng

- Nếu runner có network deny nhưng được cấp `fetch_document(url)` từ host API, điều gì còn phải kiểm tra?
- Nếu `sourceCode` được chạy bằng `python -I -S`, tại sao đó không phải một sandbox hoàn chỉnh?
- Khi có `limit=5s` ở HTTP gateway, vì sao worker vẫn có thể gây DoS?
- Nếu một container có mount secret read-only, “read-only” có bảo đảm không thể đọc secret không?
- Tại sao không nên dùng chung một interpreter giữa hai học viên không tin cậy?
- Nếu chỉ cần đánh giá công thức cộng/trừ, giải pháp nào giảm bề mặt code injection mạnh hơn chạy Python trong VM?
- Khi một plugin đã ký được phép gọi `read_database_row`, ai kiểm tra nó không truy cập dữ liệu tenant khác?
- Kết quả tạo ra trong sandbox được chèn vào HTML, tại sao vẫn cần output encoding?

**Gợi ý trả lời:** phân biệt *khả năng thực thi*, *quyền thao tác*, *nguồn dữ liệu*, *ngữ pháp tại sink*, *ngân sách tài nguyên* và *kênh đầu ra*. Một lớp sandbox không thể thay thế đồng thời tất cả các lớp đó.

## 22. Checklist code review và vận hành

Trước khi triển khai tính năng sử dụng sandbox, hãy kiểm tra:

1. **Có thể tránh thực thi mã không tin cậy bằng DSL/schema/AST giới hạn không?**
2. **Code sink chính xác là gì?** `eval`, `exec`, script engine, template source, shell, plugin, notebook?
3. **Threat model ghi rõ điều gì phải bị chặn?** File, network, host API, cross-tenant, DoS, escape?
4. **Mã do ai cung cấp, có thể bị sửa ở đâu?** User, dependency, agent, file, queue?
5. **Sandbox là tầng nào?** Language runtime, process, container, VM, browser hay Wasm?
6. **Có dựa vào một cơ chế không được thiết kế làm security boundary không?** Ví dụ `node:vm` hoặc `eval` với globals rỗng?
7. **Principal OS, capability, filesystem và network đã tối thiểu chưa?**
8. **Có secret, socket, image, config hoặc volume nhạy cảm nào được đưa vào runner không?**
9. **Host API nào được expose?** Có kiểm tra principal/tenant/action/resource cho từng call không?
10. **Có timeout/CPU/RAM/PID/disk/output/queue quotas được cưỡng chế từ ngoài không?**
11. **Tác vụ kết thúc có thu hồi process tree, container/VM, file tạm và capability không?**
12. **Các job/tenant có bị chia sẻ dữ liệu qua cache, workspace, log hoặc artifact không?**
13. **Output có được bảo vệ ở HTML/SQL/template/shell/LLM sink tiếp theo không?**
14. **Cấu hình runtime, kernel, dependency và sandbox policy có được cập nhật/audit không?**
15. **Có test thực tế những thao tác bị cấm, không chỉ test chức năng hợp lệ không?**
16. **Khi thêm ngoại lệ quyền, ai review và cấp phép, có thể thu hồi không?**
17. **Có kiểm tra authorization lại khi tải artifact hoặc chạy job bất đồng bộ không?**
18. **Lỗi hoặc sự cố isolation có trigger cảnh báo, dừng job và giới hạn tác động không?**

Không một dấu hiệu riêng lẻ như “container”, “VM”, “sandbox mode”, “không có shell” hoặc “chỉ một expression” đủ để kết luận an toàn. Để có cơ sở, cần **các ranh giới được định nghĩa và test bằng hành vi thực tế**.

## 23. Ghi nhớ

**Sandbox không tuyệt đối** nghĩa là môi trường cô lập luôn tồn tại **giả định tin cậy, cấu hình, đặc quyền được cấp, bề mặt tích hợp và giới hạn tài nguyên**. Nó có thể giảm mức độ ảnh hưởng của code injection hoặc mã được thực thi có chủ đích, nhưng không tự làm mã trở nên lành tính và không thay thế việc kiểm soát những gì code được phép tác động.

Thứ tự ưu tiên là: **tránh biến dữ liệu thành mã khi có thể; dùng grammar/AST/DSL có kiểm soát cho nhu cầu hẹp; nếu phải chạy mã ngoài, cô lập ở tầng phù hợp và áp dụng deny-by-default cho filesystem, network, secret, quyền OS, host API và tài nguyên**. Đừng quên authorization cấp người dùng/tài nguyên, vòng đời job và output encoding tại các sink tiếp theo.

Khi review, hãy hỏi: **“Nếu đoạn mã trong sandbox cố tình làm điều tồi tệ nhất mà các API/quyền hiện tại cho phép, hệ thống còn ranh giới nào cưỡng chế việc ngăn nó — và bằng chứng kiểm thử ở đâu?”**
