# Cấu trúc quy tắc: định danh, điều kiện phát hiện và thông điệp

## Mục tiêu bài học

Trong **SAST (Static Application Security Testing)**, một quy tắc (*rule*) mô tả **mẫu mã hoặc luồng dữ liệu cần chú ý**, cách công cụ nhận biết mẫu đó và thông tin phải hiển thị khi phát hiện. Quy tắc được thiết kế tốt giúp lập trình viên sửa đúng vấn đề; quy tắc mơ hồ dễ gây cảnh báo sai, bỏ sót lỗ hổng hoặc làm đội ngũ mất niềm tin vào kết quả quét.

Đây là bài thuộc chương **Quy tắc SAST** của module **DEVSECOPS_SAST_DAST**. Module sử dụng các công cụ như **Semgrep**, **CodeQL** và **OWASP ZAP** để so sánh phát hiện trong mã nguồn với hành vi ứng dụng đang chạy. Bài này tập trung vào **cấu trúc một quy tắc SAST**; ZAP là công cụ DAST nên không dùng trực tiếp cùng định dạng quy tắc.

Sau bài học, bạn có thể:

- Giải thích ba phần cốt lõi của quy tắc: **định danh**, **điều kiện phát hiện**, **thông điệp**.
- Phân biệt các trường mở rộng như ngôn ngữ, mức nghiêm trọng, độ tin cậy và metadata.
- Đọc và viết một quy tắc Semgrep đơn giản dưới dạng YAML.
- Đối chiếu cấu trúc đó với một truy vấn CodeQL gồm metadata, điều kiện và mệnh đề trả kết quả.
- Kiểm tra quy tắc bằng ví dụ khớp/không khớp; nhận diện cảnh báo sai và điểm mù phát hiện.
- Tổ chức quy tắc trong CI/CD theo nguyên tắc ổn định, truy vết được và có kiểm thử hồi quy.

## 1. Một quy tắc SAST trả lời những câu hỏi nào?

Một quy tắc tối thiểu phải trả lời:

1. **Phát hiện này được gọi là gì?** Định danh duy nhất giúp theo dõi cùng một vấn đề qua nhiều lần quét.
2. **Điều kiện nào khiến nó xuất hiện?** Bộ máy SAST tìm mẫu cú pháp, cấu trúc chương trình hoặc đường đi của dữ liệu phù hợp với biểu thức phát hiện.
3. **Người nhận cần làm gì?** Thông điệp giải thích dấu hiệu rủi ro, ngữ cảnh cần xác minh và hướng khắc phục.

Trong thực tế, quy tắc còn cần các thông tin vận hành:

| Thành phần | Mục đích | Ví dụ |
| --- | --- | --- |
| Định danh (*ID*) | Truy vết ổn định, khử trùng lặp, baseline và liên kết ticket | demo.python.subprocess-shell-true |
| Ngôn ngữ/phạm vi | Xác định loại mã và cú pháp được phân tích | Python |
| Điều kiện phát hiện | Xác định mã, lời gọi API hoặc luồng dữ liệu thỏa tiêu chí | Gọi subprocess.run với shell=True |
| Thông điệp | Nêu vấn đề và hành động cần xem xét | Tránh truyền đầu vào không tin cậy vào shell; dùng argv |
| Mức nghiêm trọng (*severity*) | Hỗ trợ ưu tiên xử lý ban đầu | WARNING |
| Metadata | Giữ thông tin phụ cho phân loại, triage, báo cáo | CWE, category, confidence, tài liệu tham chiếu |
| Kiểm thử quy tắc | Ngăn hồi quy khi thay đổi điều kiện | Ví dụ phải khớp và không được khớp |

Ba phần đầu tạo nên bản sắc của quy tắc; những trường còn lại giúp tích hợp vào quy trình phát triển và quản trị. Cấu trúc cụ thể phụ thuộc công cụ: **Semgrep sử dụng tệp cấu hình quy tắc thường viết bằng YAML; CodeQL sử dụng truy vấn bằng ngôn ngữ QL kèm metadata**. Không có một schema quy tắc chung mà mọi công cụ SAST đều hiểu.

### Mô hình xử lý

~~~mermaid
flowchart LR
    A["Mã nguồn và cấu hình"] --> B["Parser / mô hình chương trình"]
    C["ID + điều kiện + metadata của quy tắc"] --> D["Bộ máy so khớp / truy vấn"]
    B --> D
    D --> E{"Có kết quả phù hợp?"}
    E -->|Có| F["Finding: rule ID, vị trí, thông điệp, severity"]
    E -->|Không| G["Không phát hiện theo điều kiện đã chạy"]
    F --> H["Dev / AppSec xác minh và xử lý"]
~~~

**Không phát hiện** chỉ có nghĩa công cụ không tìm được trường hợp thỏa điều kiện trong **phạm vi thực sự đã phân tích**. Nó không chứng minh ứng dụng không có lỗ hổng. Ngược lại, một finding chưa đủ để khẳng định có đường khai thác; cần xác minh bối cảnh.

## 2. Định danh quy tắc: rõ ràng, duy nhất và ổn định

### Vì sao ID quan trọng?

Khi quét qua hàng nghìn commit, hệ thống CI/CD có thể dùng ID để:

- Nhóm các phát hiện đến từ cùng quy tắc.
- So sánh cảnh báo cũ/mới trong baseline.
- Ánh xạ với ticket, dashboard, ngoại lệ có thời hạn và người sở hữu.
- Tìm đúng test hoặc tài liệu giải thích quy tắc.
- Theo dõi tác động khi một quy tắc được thay đổi hoặc thay thế.

Nếu liên tục đổi ID chỉ vì sửa chính tả thông điệp, hệ thống có thể coi các phát hiện cũ thành kết quả mới, làm mất tính liên tục khi thống kê. Nếu hai quy tắc khác nhau dùng cùng ID, báo cáo và bộ kiểm thử sẽ khó phân biệt.

### Quy ước đặt tên

Một kiểu đặt tên dễ đọc là:

~~~text
<nhóm-quy-tắc>.<ngôn-ngữ>.<dấu-hiệu-rủi-ro>

demo.python.subprocess-shell-true
company.java.user-controlled-query
company.javascript.insecure-redirect
~~~

Các chuỗi trên chỉ là ví dụ, không phải chuẩn bắt buộc của Semgrep hoặc CodeQL. Chọn quy ước phù hợp cơ chế của scanner, dùng cùng quy tắc trên các repository và đặt ID **duy nhất trong phạm vi quản lý**.

**Quy tắc thực hành:**

1. ID mô tả **điều kiện đang phát hiện**, tránh dùng nhãn quá rộng như security-001.
2. Đặt phần tên nhóm/namespace để phân biệt rule nội bộ với rule do nhà cung cấp phát hành.
3. Giữ ID ổn định khi tinh chỉnh cùng mục đích phát hiện; ghi changelog cho lần cập nhật.
4. Nếu thay đổi hoàn toàn ý nghĩa hoặc gộp/tách nhiều rule, lập kế hoạch chuyển ID và baseline để tránh trùng lặp hoặc mất dấu.
5. Không lấy mức nghiêm trọng làm một phần ID nếu mức đó có thể điều chỉnh theo ngữ cảnh.

Trong Semgrep, ID nằm ở trường **id** của từng rule. Trong CodeQL, định danh thường được khai báo bằng metadata **@id** của truy vấn; cú pháp và quy ước đặt tên hai công cụ khác nhau.

## 3. Điều kiện phát hiện: tìm đúng hành vi có nguy cơ

Điều kiện là phần quan trọng nhất của logic quét. Có ba kiểu tư duy thường gặp:

### 3.1. Mẫu cú pháp hoặc API nguy hiểm

Rule tìm một cấu trúc mã, chẳng hạn lời gọi hàm với tham số cấu hình nhạy cảm. Phân tích theo cấu trúc cú pháp thường chính xác hơn tìm chuỗi ký tự thuần túy vì bỏ qua nhiều khác biệt về khoảng trắng và định dạng.

Ví dụ: phát hiện lời gọi hàm Python **subprocess.run** có tham số **shell=True**. Mẫu này hữu ích vì chạy lệnh thông qua shell có thể tạo nguy cơ injection nếu chuỗi lệnh bị tác động bởi đầu vào không tin cậy.

Tuy nhiên, **shell=True không đồng nghĩa với lỗ hổng đã được chứng minh**. Một lệnh cố định, không chứa dữ liệu không tin cậy, có ngữ cảnh khác với lệnh được ghép từ query string của HTTP request. Người triage phải kiểm tra đường dữ liệu và các biện pháp bảo vệ.

### 3.2. Kết hợp điều kiện có/không và ngữ cảnh

Rule nâng cao có thể yêu cầu:

- Có mẫu A **và** điều kiện B.
- Một trong nhiều mẫu A **hoặc** B.
- Có mẫu A nhưng **không** nằm trong trường hợp loại trừ hợp lệ.
- Chỉ khớp trong ngữ cảnh của một hàm, khối xử lý hoặc cấu trúc cụ thể.
- Ràng buộc kiểu hoặc giá trị của một metavariable.

Trong Semgrep, các thành phần thường gặp gồm **pattern**, **patterns**, **pattern-either**, **pattern-not**, **pattern-inside**, **metavariable-regex** và những toán tử phù hợp tính năng/phiên bản. Mối quan hệ về **vùng khớp (match range)** rất quan trọng: chỉ thêm một điều kiện phủ định không bảo đảm loại trừ mọi trường hợp ngoài ý muốn.

Một rule ngày càng dài không mặc nhiên chính xác hơn. Phải kiểm thử từng điều kiện, nhất là khi thêm pattern-not hoặc khi logic phụ thuộc quan hệ giữa các lệnh ở những dòng khác nhau.

### 3.3. Phân tích luồng dữ liệu (*taint analysis*)

Một phát hiện kiểu injection thường đáng tin hơn khi thấy được:

1. **Source:** dữ liệu đầu vào không tin cậy, ví dụ tham số HTTP hoặc nội dung do người dùng cung cấp.
2. **Propagation:** các bước gán, nối chuỗi, chuyển đổi hoặc truyền dữ liệu qua hàm.
3. **Sink:** thao tác nhạy cảm như thực thi shell, dựng câu SQL, ghi HTML hoặc tạo đường dẫn file.
4. **Sanitizer/barrier:** biện pháp loại bỏ hoặc ngăn dữ liệu nguy hiểm đi đến sink trong ngữ cảnh phù hợp.

~~~mermaid
flowchart LR
    SOURCE["Source: dữ liệu không tin cậy"] --> TRANSFORM["Biến đổi / truyền qua hàm"]
    TRANSFORM --> CHECK{"Được xử lý an toàn theo ngữ cảnh?"}
    CHECK -->|Chưa| SINK["Sink: thao tác nhạy cảm"]
    CHECK -->|Đã bảo vệ| SAFE["Đường đi được chặn hoặc an toàn"]
    SINK --> FINDING["Phát hiện cần xác minh"]
~~~

Semgrep có chế độ phân tích taint với các khai báo tương ứng source, sink và sanitizer; CodeQL có các thư viện truy vấn luồng dữ liệu và đường đi. **Khả năng liên hàm/liên tệp, xử lý framework và độ sâu phân tích phụ thuộc ngôn ngữ, engine, gói/tính năng và phiên bản sử dụng**. Không tự suy ra rằng một rule đơn giản sẽ theo được mọi đường dữ liệu.

Đặc biệt, sanitizer phải **phù hợp với sink**: HTML escaping không tự động bảo vệ câu SQL; thay ký tự đơn giản trong chuỗi chưa chắc ngăn được shell injection. Quy tắc chỉ được xác nhận chính xác sau khi chạy trên mã mẫu và tình huống thực tế.

## 4. Thông điệp: giúp người lập trình hành động

Thông điệp tốt trả lời được ba câu hỏi: **tìm thấy gì**, **vì sao cần quan tâm** và **nên xác minh hoặc sửa thế nào**.

| Kiểu thông điệp | Ví dụ | Nhận xét |
| --- | --- | --- |
| Quá mơ hồ | Security issue detected. | Không nói rõ rủi ro hay cách khắc phục |
| Kết luận quá mức | Đây chắc chắn là command injection. | Mẫu shell=True chưa chứng minh đầu vào do kẻ tấn công kiểm soát |
| Có ích và cân bằng | Phát hiện subprocess.run với shell=True. Kiểm tra nguồn dữ liệu của câu lệnh; ưu tiên truyền danh sách đối số và không đi qua shell. | Mô tả dấu hiệu, giới hạn kết luận và hướng sửa |

### Cách viết một thông điệp hiệu quả

- **Nêu chính xác API/mẫu được tìm thấy:** tránh những câu chung chung như “mã không an toàn”.
- **Nêu điều kiện gây nguy cơ:** chẳng hạn lệnh shell chịu tác động của đầu vào không tin cậy.
- **Đề xuất biện pháp cụ thể:** dùng argv và shell=False, truy vấn SQL tham số hóa, kiểm tra quyền ở server hoặc mã hóa đầu ra đúng ngữ cảnh.
- **Giữ mức chắc chắn tương xứng bằng chứng:** “có thể gây” hoặc “cần xác minh” nếu rule chỉ nhận diện API nguy hiểm.
- **Đủ ngắn để đọc trong PR:** có thể đính kèm liên kết đến tài liệu nội bộ cho hướng dẫn chi tiết.
- **Tránh tiết lộ dữ liệu nhạy cảm:** không chép token, mật khẩu, payload thực tế hoặc đoạn dữ liệu cá nhân vào message, log và ticket.

Semgrep có thể sử dụng metavariable trong message để làm rõ tên biến hoặc biểu thức mà rule đã khớp. Dù vậy, thông điệp và bằng chứng cần được xử lý như dữ liệu có thể nhạy cảm; không coi toàn bộ nội dung được đưa vào log là an toàn để chia sẻ.

## 5. Ví dụ cấu trúc một quy tắc Semgrep

Một rule Semgrep tối thiểu thường có **id, languages, severity, message** và **điều kiện phát hiện**. Ví dụ sau kiểm tra **subprocess.run** trong Python khi tham số **shell** được bật:

~~~yaml
rules:
  - id: demo.python.subprocess-shell-true
    languages:
      - python
    severity: WARNING
    message: >-
      Phát hiện subprocess.run với shell=True.
      Hãy xác minh câu lệnh có chịu tác động từ dữ liệu không tin cậy không.
      Nếu có thể, truyền danh sách đối số và không sử dụng shell.
    pattern: subprocess.run(..., shell=True, ...)
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-78: OS Command Injection"
~~~

**Giải thích từng trường:**

| Trường | Vai trò |
| --- | --- |
| **rules** | Danh sách các quy tắc trong tệp cấu hình |
| **id** | Tên duy nhất để báo cáo và viết test |
| **languages** | Ngôn ngữ áp dụng, ở đây là Python |
| **severity** | Mức ưu tiên ban đầu của kết quả; WARNING không có nghĩa đã chứng minh khả năng khai thác |
| **message** | Hướng dẫn người tiếp nhận xác minh rủi ro và sửa mã |
| **pattern** | Điều kiện khớp cú pháp: lời gọi subprocess.run có shell=True |
| **metadata** | Thông tin phân loại bổ sung, ví dụ nhóm bảo mật, độ tin cậy đánh giá ban đầu, CWE |

Trong YAML, dấu **>** ở message biểu thị chuỗi dài có thể được viết trên nhiều dòng theo cú pháp folded scalar. Việc xuống dòng trong phần mô tả không làm thay đổi điều kiện rule. Các giá trị như confidence và cwe nằm trong metadata là thông tin hỗ trợ tổ chức sử dụng; không có nghĩa scanner tự tính độ tin cậy dựa trên những trường đó.

### 5.1. Ví dụ dương tính và âm tính

~~~python
import subprocess

def run_user_command(user_input: str):
    # Mẫu này khớp quy tắc.
    subprocess.run(user_input, shell=True, check=True)

def run_literal_command():
    # Mẫu này cũng khớp, nhưng phải xác minh ngữ cảnh.
    subprocess.run("echo ready", shell=True, check=True)

def run_with_argv():
    # Không khớp quy tắc vì shell=False và dùng argv.
    subprocess.run(["echo", "ready"], shell=False, check=True)
~~~

Kết quả mong đợi:

| Trường hợp | Rule khớp? | Kết luận bảo mật |
| --- | --- | --- |
| user_input, shell=True | Có | Cần truy vết nguồn user_input để xác nhận nguy cơ command injection |
| Lệnh cố định, shell=True | Có | Có thể là tín hiệu cần cải tiến nhưng không chứng minh injection |
| Danh sách argv, shell=False | Không | Chỉ nói rule này không khớp; không chứng minh mọi thành phần đều an toàn |
| subprocess.Popen với shell=True | Không, theo rule cụ thể ở trên | Điểm mù vì rule chỉ kiểm tra subprocess.run |

Quy tắc chỉ nhận diện cách sử dụng một API với một cấu hình. Nó không tự động phát hiện mọi thư viện wrapper, alias import, lời gọi gián tiếp hoặc đường dữ liệu khác. Nếu mục tiêu là phát hiện **đường dữ liệu người dùng tới shell sink**, cần mở rộng rule theo nguồn/sink hoặc thiết kế truy vấn luồng dữ liệu phù hợp.

### 5.2. Khi nào dùng nhiều điều kiện?

Giả sử muốn phát hiện nhiều API thực thi shell thay vì chỉ một hàm, có thể sử dụng cấu trúc OR:

~~~yaml
rules:
  - id: demo.python.shell-execution-api
    languages: [python]
    severity: WARNING
    message: >-
      Phát hiện cách gọi API thực thi lệnh hệ thống cần được xem xét.
      Xác minh dữ liệu đầu vào và cân nhắc API không qua shell.
    pattern-either:
      - pattern: os.system(...)
      - pattern: subprocess.run(..., shell=True, ...)
~~~

Hai pattern giúp mở rộng phạm vi, nhưng rule này vẫn chưa tự chứng minh có injection. Khi thiết kế một quy tắc mới, nên ưu tiên tiêu chí khớp có thể giải thích được và bổ sung các trường hợp test trước khi mở rộng sang nhiều API.

Đối với rule tinh vi hơn, Semgrep có thể cho phép kết hợp các điều kiện dạng AND/OR/NOT hoặc taint analysis. Không nên ghép điều kiện theo trực giác mà không xem phạm vi so khớp của từng toán tử và kiểm thử theo phiên bản công cụ thực tế.

## 6. Đối chiếu cấu trúc với CodeQL

CodeQL không viết rule theo schema YAML như Semgrep. Một truy vấn **.ql** gồm phần metadata trong comment, phần import thư viện, điều kiện truy vấn và phần **select** xác định kết quả được báo.

Ví dụ dưới đây chỉ nhằm minh họa **cấu trúc truy vấn**; nó tìm lời gọi phương thức có tên executeQuery trong mã Java, không chứng minh lỗ hổng SQL injection:

~~~ql
/**
 * @name Review calls named executeQuery
 * @description Finds method calls named executeQuery for manual review.
 * @kind problem
 * @problem.severity recommendation
 * @precision low
 * @id example/java/review-execute-query
 * @tags maintainability
 */
import java

from MethodAccess call
where call.getMethod().getName() = "executeQuery"
select call, "Review SQL construction here; this match alone does not prove SQL injection."
~~~

| Thành phần CodeQL | Ý nghĩa tương ứng |
| --- | --- |
| **@id** | Định danh ổn định của truy vấn |
| **@name / @description** | Tên và mô tả phục vụ giao diện, tài liệu và báo cáo |
| **@kind** | Loại truy vấn và cách công cụ diễn giải kết quả |
| **@problem.severity / @precision** | Mức nghiêm trọng và nhận định độ chính xác của truy vấn |
| **import** | Nạp thư viện CodeQL cho ngôn ngữ đang phân tích |
| **from / where** | Khai báo đối tượng cần xét và điều kiện phát hiện |
| **select** | Chọn vị trí được báo và thông điệp đi kèm |

Ví dụ lựa chọn theo tên phương thức có **precision thấp** vì nhiều lời gọi executeQuery dùng truy vấn cố định hoặc tham số hóa an toàn; cũng có thể khớp phương thức cùng tên không thuộc JDBC. Muốn xây dựng một truy vấn SQL injection thực sự, cần xác minh kiểu API, nguồn dữ liệu không tin cậy, vị trí sink và luồng dữ liệu tương ứng. CodeQL có loại truy vấn đường đi **path-problem** dùng để biểu diễn đường truyền dữ liệu khi truy vấn được thiết kế đúng; việc chuyển từ problem sang path-problem đòi hỏi điều kiện và kết quả có cấu trúc phù hợp, không chỉ đổi một dòng metadata.

### So sánh ba phần cấu trúc

| Câu hỏi | Semgrep | CodeQL |
| --- | --- | --- |
| ID đặt ở đâu? | Trường id trong YAML | Metadata @id của .ql |
| Điều kiện phát hiện ở đâu? | pattern, patterns, pattern-either hoặc mode taint và các thành phần tương ứng | Mô hình chương trình, from/where, thư viện truy vấn và dataflow |
| Thông điệp đặt ở đâu? | Trường message; có thể tham chiếu metavariable phù hợp | Thông thường nằm trong select và có thể dùng thêm metadata mô tả |
| Phạm vi ngôn ngữ | languages và khả năng engine/rule | Thư viện, extractor và database theo ngôn ngữ |
| Severity/metadata | severity và metadata tùy quy ước | @problem.severity, @precision, @tags và metadata khác |
| Kết quả cần xác minh | Vị trí khớp và ngữ cảnh mã | Kết quả select, có thể kèm đường đi với truy vấn phù hợp |

Đừng nhầm **mã định danh rule** với **mã lỗ hổng CWE**. Một CWE mô tả lớp vấn đề bảo mật, còn một ID rule mô tả cách công cụ nhận diện một trường hợp cụ thể. Nhiều rule có thể cùng ánh xạ tới một CWE, và một rule có thể cần nhiều metadata hơn để phản ánh ngữ cảnh.

## 7. Severity, confidence và CWE không phải một thứ

Ba thông tin này phục vụ ba câu hỏi khác nhau:

| Thuộc tính | Câu hỏi nó trả lời | Lưu ý |
| --- | --- | --- |
| **Severity** | Nếu phát hiện đúng, mức ưu tiên xử lý ban đầu là gì? | Không thay cho đánh giá rủi ro thực tế hoặc CVSS |
| **Confidence / precision** | Rule có khả năng báo đúng tín hiệu hay sinh nhiều false positive? | Phụ thuộc loại phân tích, rule và dữ liệu kiểm chứng |
| **CWE** | Phát hiện thuộc lớp điểm yếu nào? | Là taxonomy, không phải mức nghiêm trọng hoặc kết luận khai thác |

Một quy tắc có confidence cao vẫn có thể gặp false positive do framework hoặc luồng mã thực tế. Một finding có severity cao nhưng chỉ xuất hiện trong mã thử nghiệm không thể chạy production có thể được xử lý khác một finding lộ ra ở API công khai.

**Không nên chuyển thẳng WARNING/ERROR của scanner thành quyết định chặn phát hành mà không có chính sách.** Chính sách có thể xét finding mới, mức độ đã xác minh, phạm vi tài sản, độ tin cậy, môi trường và ngoại lệ có thời hạn.

## 8. Kiểm thử quy tắc: phải khớp, không được khớp và giới hạn đã biết

Một rule cũng là mã nguồn cần kiểm thử hồi quy. Bộ kiểm thử tốt nên có:

1. **Positive case:** mã chắc chắn đáp ứng điều kiện rule.
2. **Negative case:** mã tương tự nhưng không thỏa điều kiện.
3. **Boundary case:** biến thể sát ranh giới như alias import, wrapper, biểu thức nhiều dòng, lời gọi gián tiếp.
4. **Context case:** mã tạo cảnh báo nhưng có biện pháp giảm thiểu; giúp đánh giá false positive.
5. **Performance case:** rule có chạy trong ngân sách CPU/RAM/thời gian ở repository thật không?

### Ví dụ file test cho Semgrep

Giả sử lưu quy tắc ở tệp rules/subprocess-shell.yml và tạo một file Python kiểm thử đi cùng bộ rule:

~~~python
import subprocess

def example_insecure(command):
    # ruleid: demo.python.subprocess-shell-true
    subprocess.run(command, shell=True)

def example_not_matched():
    # ok: demo.python.subprocess-shell-true
    subprocess.run(["echo", "ok"], shell=False)
~~~

Các comment **ruleid** và **ok** thể hiện kết quả mong đợi trong cách tổ chức test rule của Semgrep. Tên rule trong comment phải trùng định danh thật. Vị trí file fixture và các tham số CLI cần kiểm tra theo phiên bản Semgrep hiện có.

Một quy trình kiểm tra minh họa:

~~~bash
# Chạy thử rule trên mã mẫu thuộc phạm vi.
semgrep scan --config rules/subprocess-shell.yml example/

# Chạy kiểm thử rule nếu fixture được tổ chức theo quy ước phiên bản đang dùng.
semgrep test --config rules/
~~~

Không phải một lần test pass là đủ cho môi trường production. Cần xác nhận parser ngôn ngữ và rule chạy đúng ở codebase thật, rồi bổ sung mẫu từ false positive/false negative được ghi nhận. Đối với CodeQL, cũng cần test query với source mẫu, database test và bộ test tương ứng của hệ sinh thái CodeQL; phân biệt việc truy vấn biên dịch được với việc phát hiện đúng.

### Ma trận kiểm thử đơn giản

| Mẫu | Mong đợi | Ý nghĩa |
| --- | --- | --- |
| subprocess.run(input, shell=True) | Match | Nhận diện API/ràng buộc đã thiết kế |
| subprocess.run(argv, shell=False) | No match | Không báo mẫu không bật shell |
| subprocess.run("echo ok", shell=True) | Match, cần triage | Phát hiện cú pháp dù rủi ro thấp trong ngữ cảnh |
| subprocess.Popen(input, shell=True) | No match với rule cụ thể | Ghi nhận khoảng trống của rule; cân nhắc rule bổ sung |
| Lệnh chạy qua wrapper nội bộ | Phụ thuộc cách gọi | Cần xác định scope của phân tích liên hàm |

Khi đổi rule, phải xem lại **các finding đã suppression**: một ngoại lệ được phê duyệt cho điều kiện cũ có thể không còn hợp lệ khi phạm vi phát hiện thay đổi.

## 9. Đọc finding và xử lý cảnh báo sai

Giả sử CI báo:

~~~text
rule_id : demo.python.subprocess-shell-true
file    : app/worker.py
line    : 42
severity: WARNING
message : Phát hiện subprocess.run với shell=True...
~~~

Đây là **ví dụ minh họa định dạng thông tin**, không phải báo cáo thật của scanner. Người xử lý nên kiểm tra theo thứ tự:

1. **Đúng mã nguồn chưa?** Repository, commit, file, dòng và rule set có đúng bản đang phát hành không?
2. **Mẫu khớp thế nào?** Có shell=True thật hay do tương đồng cú pháp/alias/logic rẽ nhánh?
3. **Dữ liệu đến từ đâu?** Biến lệnh có chịu tác động của request, file upload, queue message hoặc dữ liệu không tin cậy không?
4. **Có lớp bảo vệ hợp lệ không?** Lời gọi có thực thi được? Có giới hạn đầu vào, tách đối số và quyền hệ điều hành không?
5. **Tác động thực tế là gì?** Worker có chạy production, quyền gì, có được tiếp cận bí mật/tài nguyên nhạy cảm không?
6. **Có sửa được nguyên nhân không?** Đổi sang argv với shell=False, sử dụng thư viện phù hợp hoặc hạn chế trường hợp gọi.
7. **Tái kiểm tra thế nào?** Bổ sung kiểm thử hồi quy, chạy lại rule trên commit đã sửa và xác minh hành vi.

### Phân biệt ba kết luận

| Kết luận | Ví dụ | Hành động |
| --- | --- | --- |
| **True positive** | Đầu vào người dùng được ghép thành câu lệnh shell rồi thực thi | Sửa nguyên nhân; kiểm thử lại và đánh giá phạm vi ảnh hưởng |
| **False positive** | Rule gắn nhãn injection nhưng có bằng chứng đường mã không thể nhận dữ liệu không tin cậy và không thể đến sink trong phạm vi xét | Ghi bằng chứng, giới hạn phạm vi và cân nhắc tinh chỉnh rule |
| **Needs information** | Chưa xác định được nguồn biến hoặc môi trường thực thi | Thu thập thêm dữ liệu, không vội đóng |

Một cảnh báo về **hành vi không khuyến nghị** như shell=True trong mã lệnh cố định có thể vẫn là true positive đối với rule “phát hiện shell=True”, ngay cả khi **không có lỗ hổng injection**. Cần phân biệt “rule khớp đúng” với “rủi ro khai thác đã xác nhận” trước khi gắn trạng thái false positive. Nếu rule đặt mục tiêu tìm injection nhưng chỉ dựa vào shell=True, nên cân nhắc đổi tên, mục tiêu hoặc độ tin cậy của rule.

**Suppression/ignore không phải bản sửa.** Nếu cần ngoại lệ, phải có lý do cụ thể, chủ sở hữu, giới hạn tác động và ngày rà soát. Tránh tắt toàn bộ rule trên toàn repository chỉ để pipeline thành công.

## 10. Đưa quy tắc vào CI/CD có kiểm soát

Quy tắc nên được quản lý như mã:

~~~mermaid
flowchart LR
    SPEC["Mô tả rủi ro và mục tiêu rule"] --> WRITE["Viết rule + message + metadata"]
    WRITE --> TEST["Test positive / negative / boundary"]
    TEST --> PILOT["Chạy thử trên dự án thật"]
    PILOT --> TRIAGE["Đo false positive và độ phủ"]
    TRIAGE --> REVIEW{"Đủ chất lượng?"}
    REVIEW -->|Chưa| WRITE
    REVIEW -->|Đạt| RELEASE["Review, phiên bản hóa, triển khai CI"]
    RELEASE --> MONITOR["Theo dõi finding và hồi quy"]
    MONITOR --> SPEC
~~~

### Quy trình phát hành một rule mới

1. **Định nghĩa mục tiêu:** muốn phát hiện hành vi không an toàn, sự thiếu kiểm soát hay đường dữ liệu dẫn tới sink? Viết rõ điều kiện đúng và trường hợp không đủ bằng chứng.
2. **Chọn ngôn ngữ và phạm vi:** rule áp dụng cho Python, Java hay JavaScript; có cần framework hoặc mode phân tích đặc thù?
3. **Đặt ID và thông điệp:** dùng ID có namespace, message có nguyên nhân và hành động, mức độ thận trọng phù hợp.
4. **Viết kiểm thử:** tối thiểu một mẫu phải khớp, một mẫu không khớp và một mẫu biên; bổ sung biến thể khi phát hiện bug.
5. **Chạy thử ngoài chế độ chặn:** đo lượng finding, phần mã được phân tích, hiệu năng, độ nhiễu và tỷ lệ khớp đúng.
6. **Review chuyên môn:** Dev và AppSec kiểm tra điều kiện khớp cùng hướng dẫn sửa; Platform xác nhận cấu hình job và thời gian chạy.
7. **Triển khai có phiên bản:** lưu rule cùng lịch sử thay đổi, gắn phiên bản rule set với kết quả quét, xác định chủ sở hữu.
8. **Đặt chính sách CI/CD:** quyết định cảnh báo nào chỉ thông báo, cảnh báo nào chặn khi mới và đã đạt tiêu chí; quản lý ngoại lệ có hạn.
9. **Theo dõi và cải thiện:** khi có false positive, false negative hoặc nâng cấp công cụ/framework, cập nhật rule và test hồi quy.

### Những trường cần gắn với kết quả quét

| Trường trong báo cáo | Vì sao cần |
| --- | --- |
| Repository, commit và đường dẫn | Tái hiện đúng mã đã quét |
| Tool và phiên bản, rule set và phiên bản | Giải thích khác biệt kết quả qua các lần chạy |
| Rule ID, severity và message | Xác định loại phát hiện và gợi ý xử lý |
| Vị trí/đường đi và bằng chứng đã ẩn dữ liệu nhạy cảm | Hỗ trợ xác minh |
| Trạng thái quét và độ phủ | Phân biệt không tìm thấy với quét lỗi/thiếu tệp |
| Owner, kết luận triage và ngoại lệ | Theo dõi sửa lỗi và các quyết định rủi ro |

Không chỉ dựa vào số finding để đo chất lượng rule. Một rule quá rộng có thể tạo hàng nghìn cảnh báo, còn một rule quá hẹp có thể im lặng dù tồn tại lỗ hổng. Chất lượng cần được xem qua mẫu kiểm thử, độ phủ, độ chính xác và mức hữu ích khi khắc phục.

## 11. Những lỗi thiết kế quy tắc thường gặp

| Lỗi | Hậu quả | Hướng khắc phục |
| --- | --- | --- |
| ID trùng hoặc đổi tùy tiện | Mất liên kết baseline, tạo finding trùng | Dùng namespace và quản lý thay đổi ID |
| Message chỉ ghi “unsafe code” | Người nhận không biết vì sao và sửa gì | Nêu mẫu khớp, rủi ro có điều kiện, cách khắc phục |
| Rule chỉ tìm từ khóa thuần túy | Báo trong comment hoặc đoạn không liên quan | Dùng cấu trúc cú pháp/mô hình chương trình phù hợp |
| Chỉ phát hiện một API trong khi có nhiều đường tương đương | False negative | Ghi giới hạn và bổ sung điều kiện/rule với test |
| Coi có sink nguy hiểm là đã có injection | Severity phóng đại, nhiều false positive | Thêm dữ kiện về source/flow hoặc diễn đạt message thận trọng |
| Suppression quá rộng | Che mất lỗi mới | Loại trừ hẹp, có lý do và thời hạn |
| Không kiểm tra parse/timeout/coverage | Báo xanh dù mã chưa được phân tích | Đọc log và kiểm soát trạng thái quét |
| Bật gate trước khi chạy thử | Chặn CI hàng loạt, đội ngũ bỏ qua rule | Pilot, review và chọn tiêu chí chặn minh bạch |

## 12. Bài tập thực hành

Bạn được giao thiết kế một quy tắc Semgrep để phát hiện **lời gọi os.system** trong Python. Giả định tổ chức muốn tạo cảnh báo **review**, vì không phải mọi lời gọi os.system đều nhận dữ liệu từ bên ngoài.

**Yêu cầu:**

1. Tạo ID mô tả đủ rõ hành vi và không trùng quy tắc khác.
2. Viết điều kiện phát hiện lời gọi os.system.
3. Viết message nêu rõ cần kiểm tra nguồn câu lệnh và đề xuất API phù hợp hơn.
4. Chọn severity và metadata thể hiện đây là cảnh báo cần xác minh.
5. Đề xuất test case dương tính, âm tính và trường hợp có thể gây nhiễu.

### Lời giải tham khảo

~~~yaml
rules:
  - id: demo.python.os-system-call
    languages: [python]
    severity: WARNING
    message: >-
      Phát hiện lời gọi os.system.
      Hãy kiểm tra nguồn của chuỗi lệnh; tránh ghép dữ liệu không tin cậy
      và cân nhắc subprocess.run với danh sách đối số, shell=False.
    pattern: os.system(...)
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-78: OS Command Injection"
~~~

| Input | Match dự kiến | Lý do |
| --- | --- | --- |
| os.system(user_input) | Có | Đúng tên API và hình dạng lời gọi |
| os.system("echo ready") | Có | Rule phát hiện cách gọi, chưa đánh giá nguồn dữ liệu |
| subprocess.run(["echo", "ready"], shell=False) | Không | Không phải os.system |
| Alias hoặc wrapper che lời gọi os.system | Có thể không | Giới hạn cần được xem xét với mã thực |

Đề xuất thử trên thư mục Python mẫu, xác minh rule không khớp comment và không gán “lỗ hổng đã khai thác” từ một lời gọi đơn lẻ. Nếu mục tiêu chính sách là **command injection có dòng dữ liệu không tin cậy**, cần thiết kế quy tắc nâng cao mô tả source, sink, sanitizer và kiểm thử nhiều luồng dữ liệu.

## 13. Checklist khi review một quy tắc trước khi bật CI

- [ ] ID duy nhất, rõ hành vi và có chủ sở hữu.
- [ ] Ngôn ngữ, framework và phạm vi tệp tương thích phiên bản scanner đang dùng.
- [ ] Điều kiện phát hiện thể hiện đúng mục tiêu, không nhầm dấu hiệu cú pháp với bằng chứng khai thác.
- [ ] Message nêu dấu hiệu, rủi ro và hành động kiểm tra/sửa, không kết luận quá mức.
- [ ] Severity và metadata mô tả phù hợp bản chất rule; không dùng CWE thay cho mức rủi ro.
- [ ] Có test positive, negative, boundary và ví dụ gây nhiễu đã biết.
- [ ] Scanner chạy trên đúng mã nguồn, không lỗi parse/timeout/bỏ sót ngoài dự kiến.
- [ ] Rule đã được pilot, triage các finding đại diện và đo ảnh hưởng CI.
- [ ] Rule set được phiên bản hóa; có quy trình update/suppression với lý do và thời hạn.
- [ ] Kết quả lưu đủ commit, rule ID, vị trí, thông điệp, trạng thái và độ phủ.

## Ghi nhớ

Một quy tắc SAST hữu ích phải có **định danh ổn định**, **điều kiện phát hiện kiểm chứng được** và **thông điệp giúp người xử lý hành động đúng**. Semgrep diễn đạt điều kiện bằng YAML và các mẫu cú pháp/taint phù hợp; CodeQL dùng truy vấn QL, metadata và kết quả select. Đừng đánh đồng match của rule với lỗ hổng đã xác nhận. Hãy kiểm thử quy tắc trên mã dương tính, âm tính, trường hợp biên, theo dõi false positive/false negative và quản lý thay đổi trong CI/CD như đối với mã sản phẩm.
