# Thiết kế quy tắc so khớp cú pháp và giới hạn của mẫu tìm kiếm

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chuyển một giả thuyết về mã nguồn không an toàn thành **quy tắc SAST có phạm vi và điều kiện so khớp rõ ràng**.
- Phân biệt tìm kiếm chuỗi, biểu thức chính quy và so khớp cấu trúc cú pháp (AST); hiểu vai trò của mẫu, metavariable và dấu ba chấm trong Semgrep.
- Kết hợp các mẫu theo điều kiện **AND/OR**, điều kiện ngữ cảnh và ngoại lệ, đồng thời giải thích tại sao các phép lọc đó vẫn có thể bỏ sót lỗ hổng hoặc tạo cảnh báo sai.
- Thiết kế bộ ví dụ đúng/sai, kiểm chứng kết quả, đo độ chính xác cơ bản và quản lý phiên bản quy tắc trong CI/CD.
- Nhận ra khi nào cần phân tích **luồng dữ liệu (taint/data flow)**, review thủ công hoặc DAST với OWASP ZAP thay vì tiếp tục mở rộng mẫu tìm kiếm cú pháp.

## 1. Bối cảnh: vì sao cần quy tắc so khớp cú pháp?

Trong module **DEVSECOPS_SAST_DAST**, SAST phân tích mã nguồn hoặc biểu diễn của mã nhằm tìm dấu hiệu có thể dẫn đến lỗ hổng. Các công cụ như **Semgrep** dùng quy tắc mô tả những cấu trúc mã cần phát hiện; **CodeQL** cho phép truy vấn cơ sở dữ liệu mã và các quan hệ cú pháp, ngữ nghĩa, luồng dữ liệu tùy ngôn ngữ. **DAST** như OWASP ZAP lại quan sát hành vi ứng dụng đang chạy thông qua giao diện HTTP(S). Ba cách tiếp cận bổ sung cho nhau, nhưng kết quả phải được giải thích đúng giới hạn.

**Quy tắc SAST** không đơn thuần là một từ khóa. Nó mô tả một hoặc nhiều điều kiện mà mã nguồn phải thỏa mãn để công cụ phát sinh một finding, chẳng hạn:

> Tìm những chỗ ứng dụng Python gọi hàm của module subprocess với tùy chọn shell=True, để người rà soát kiểm tra xem lệnh được xây dựng từ dữ liệu đáng tin cậy hay không.

Đây là một **tín hiệu rủi ro**, chưa phải khẳng định có lỗ hổng command injection. Một chuỗi lệnh cố định có thể vẫn được gọi bằng shell=True; ngược lại, lỗ hổng có thể tồn tại qua hàm bọc hoặc API khác mà mẫu không khớp.

Một quy tắc hữu ích phải trả lời: **phát hiện cấu trúc nào, trong ngữ cảnh nào, loại trừ gì, báo ở đâu, và kết quả có ý nghĩa bảo mật đến mức nào?**

## 2. Từ grep đến so khớp cú pháp

### 2.1. Tìm chuỗi ký tự

Giả sử nhóm muốn tìm lời gọi eval trong JavaScript và chạy tìm kiếm văn bản chứa chuỗi eval(.

~~~javascript
// TODO: xem lại chỗ dùng eval(...) trong tài liệu cũ
const example = "eval(userInput)";

function calculate(expression) {
  return eval(expression);
}
~~~

Một phép tìm chuỗi đơn giản có thể tìm thấy cả comment, string và lời gọi thật. Nó còn có thể bỏ sót trường hợp có khoảng trắng, xuống dòng hoặc cú pháp khác mà trình so khớp văn bản không bao quát. **Regex** giúp mô tả những biến thể ký tự, nhưng không tự hiểu đâu là lời gọi hàm, biến cục bộ, scope hay đường dữ liệu chạy qua chương trình.

### 2.2. So khớp cấu trúc cú pháp

**AST (Abstract Syntax Tree)** là biểu diễn cấu trúc của mã sau khi phân tích cú pháp. Công cụ tìm mẫu theo AST có thể nhận ra một biểu thức gọi hàm dù mã được thụt lề hoặc xuống dòng khác nhau.

Ví dụ mẫu Semgrep:

~~~yaml
pattern: eval($EXPR)
~~~

Ý nghĩa:

- **eval** là tên hàm được mô tả trong mẫu.
- **$EXPR** là metavariable đại diện cho một biểu thức tương ứng tại vị trí đối số; tên metavariable viết bằng chữ hoa là quy ước dễ nhận biết.
- Quy tắc tìm **cấu trúc lời gọi** thay vì chuỗi ký tự trong comment.
- Mẫu **không** biết đối số có nguồn gốc từ người dùng hay không. Cả eval("1 + 2") lẫn eval(userInput) đều có thể khớp.

Sơ đồ tư duy về quá trình:

~~~mermaid
flowchart LR
    A[Mã nguồn] --> B[Parser theo ngôn ngữ]
    B --> C[Cấu trúc cú pháp]
    C --> D[Điều kiện mẫu và ngữ cảnh]
    D --> E[Finding ứng viên]
    E --> F[Xác minh ngữ nghĩa và tác động]
    F --> G[Quyết định xử lý]
~~~

**Lưu ý:** AST là khái niệm nền tảng; Semgrep sử dụng trình phân tích và biểu diễn riêng để so khớp theo ngôn ngữ. Không nên suy rằng một mẫu dùng được ở Python sẽ dùng nguyên xi cho JavaScript, hoặc rằng bộ phân tích hiểu mọi macro, code sinh tự động hay lời gọi động.

### 2.3. Ba lớp khẳng định khác nhau

| Cấp độ | Câu hỏi | Loại bằng chứng thường có | Giới hạn |
|---|---|---|---|
| Từ vựng | Có chuỗi shell=True hay không? | Trận khớp text/regex | Có thể nằm trong comment, ví dụ hoặc string |
| Cú pháp | Có lời gọi subprocess.run với đối số shell=True không? | Cây cú pháp, vị trí file/dòng | Chưa chứng minh đầu vào không đáng tin cậy |
| Luồng dữ liệu/ngữ nghĩa | Đầu vào do người dùng kiểm soát có đến vị trí thực thi lệnh không, qua những phép biến đổi nào? | Source, sink, đường dữ liệu, điều kiện | Mô hình có thể thiếu sanitizer, alias, đường chạy hoặc ràng buộc runtime |

Hãy lựa chọn mức phân tích tương xứng với câu hỏi. Nếu chỉ muốn rà soát việc sử dụng một API nguy hiểm, mẫu cú pháp thường là điểm bắt đầu hợp lý. Nếu muốn khẳng định đầu vào không tin cậy đi tới API đó, chỉ nhìn vào tên hàm sẽ không đủ.

## 3. Thiết kế quy tắc từ giả thuyết bảo mật

Một quy trình có thể lặp lại gồm:

1. **Nêu chính xác nguy cơ:** Ví dụ “ứng dụng có thể đưa chuỗi lệnh chịu ảnh hưởng của người dùng vào shell”.
2. **Chọn tín hiệu quan sát được:** Những lệnh gọi subprocess.run hoặc subprocess.Popen chứa shell=True.
3. **Chọn ngôn ngữ, API và phạm vi repo:** Python; module chứa mã ứng dụng của nhóm; không quét nhầm toàn bộ artifact build.
4. **Chọn vị trí báo:** Nơi gọi API, nơi dữ liệu đi vào sink hay nơi khai báo cấu hình? Một finding cần vị trí đủ hữu ích để người phát triển hành động.
5. **Chuẩn bị ví dụ dương và âm:** Trường hợp phải cảnh báo, trường hợp không nên cảnh báo; thêm trường hợp có ngữ cảnh gây nhầm lẫn.
6. **Định nghĩa ý nghĩa finding:** “Cần review sử dụng shell=True” khác với “Đã khai thác command injection”.
7. **Kiểm thử và điều chỉnh:** Đánh giá cảnh báo sai, trường hợp bỏ sót, sau đó mới đưa quy tắc vào CI.

Nên viết tiêu chí trước khi viết YAML. Ví dụ:

| Tiêu chí | Quyết định cho quy tắc minh họa |
|---|---|
| Tên vấn đề | Gọi API subprocess với shell=True |
| Ngôn ngữ | Python |
| Nơi bắt đầu | subprocess.run và subprocess.Popen |
| Kết quả mong muốn | Cảnh báo tại lời gọi; yêu cầu review nguồn đầu vào |
| Không khẳng định | Không tự kết luận biến đầu vào do attacker kiểm soát |
| Giới hạn nhận biết | Có thể bỏ sót alias, wrapper, thao tác xây lệnh ở nhiều hàm |
| Dữ liệu thử | Cặp ví dụ shell=True, shell=False và một wrapper |

## 4. Viết quy tắc Semgrep cơ bản

Quy tắc Semgrep thường được lưu dưới dạng YAML. Ví dụ đầu tiên cố ý chỉ bao phủ **một lời gọi**:

~~~yaml
rules:
  - id: py-subprocess-run-shell-true
    languages: [python]
    severity: WARNING
    message: "Phát hiện subprocess.run với shell=True; hãy xác minh nguồn lệnh và lý do cần shell."
    pattern: subprocess.run(..., shell=True, ...)
~~~

Các trường:

- **rules:** danh sách những quy tắc trong file cấu hình.
- **id:** định danh ổn định để gắn finding với quy tắc và so sánh giữa các lần quét.
- **languages:** ngôn ngữ mà parser phải hiểu; ở đây là Python.
- **severity:** mức cảnh báo do người viết quy tắc đặt, **không tự động là mức nghiêm trọng thực tế** của từng nơi khớp.
- **message:** điều cần người xử lý xem xét; tránh khẳng định vượt quá bằng chứng.
- **pattern:** biểu thức mã cần khớp; dấu **...** biểu thị các thành phần cú pháp trung gian có thể bỏ qua tùy vị trí và ngôn ngữ.

Mẫu trên nhằm tìm lời gọi có đối số từ khóa **shell=True**, kể cả khi hàm nhận thêm những đối số khác. Trong Semgrep, dấu ba chấm của mẫu có ý nghĩa cú pháp riêng, không phải biểu thức chính quy .*. Tên đối số và giá trị phải được parse thành cú pháp hợp lệ của ngôn ngữ tương ứng.

Ví dụ kỳ vọng:

~~~python
import subprocess

filename = request.args["file"]  # giả định có trong web handler

# Được dự kiến phát hiện: cần review nguồn filename và rủi ro của shell.
subprocess.run("convert " + filename, shell=True, check=True)

# Vẫn được dự kiến phát hiện: lệnh cố định, vì quy tắc đang tìm cấu hình shell=True.
subprocess.run("echo READY", shell=True)

# Không khớp mẫu này: không có shell=True.
subprocess.run(["echo", "READY"], check=True)
~~~

**Vì sao cảnh báo dòng thứ hai?** Quy tắc đang tìm **cách gọi API**, không tìm được một luồng dữ liệu độc hại. Đây có thể là false positive nếu người đọc kỳ vọng quy tắc chỉ báo lỗ hổng đã xác nhận; nhưng lại là true positive nếu chính sách tổ chức yêu cầu review mọi shell=True. **Định nghĩa ground truth phải bám theo mục tiêu quy tắc**.

### 4.1. Mở rộng tập API bằng OR

Khi muốn xét cả run và Popen, dùng **pattern-either**:

~~~yaml
rules:
  - id: py-subprocess-shell-true
    languages: [python]
    severity: WARNING
    message: "Có lời gọi subprocess sử dụng shell=True; kiểm tra nguồn lệnh và kiểm soát đầu vào."
    pattern-either:
      - pattern: subprocess.run(..., shell=True, ...)
      - pattern: subprocess.Popen(..., shell=True, ...)
~~~

Một nhánh khớp là đủ để quy tắc báo. Có thể thêm các API liên quan khi đã có trường hợp thử nghiệm thực tế. Không nên đưa tất cả hàm “có vẻ nguy hiểm” vào cùng một quy tắc nếu mỗi hàm có ngữ nghĩa và phương án sửa khác nhau.

**Giới hạn:** Quy tắc như trên tập trung vào cú pháp gọi API trực tiếp. Các wrapper như run_legacy_command(command), lời gọi qua biến hàm, tên module được biến đổi hoặc ngôn ngữ khác có thể không khớp; khả năng nhận ra import alias còn tùy parser, cơ chế chuẩn hóa tên và cú pháp. Phải kiểm thử bằng mã của chính dự án thay vì mặc định alias luôn được tìm thấy hoặc luôn bị bỏ sót.

### 4.2. Metavariable dùng để ràng buộc các vị trí

Trong mẫu như:

~~~javascript
$EL.innerHTML = $VALUE
~~~

**$EL** đại diện cho biểu thức đối tượng nhận thuộc tính, còn **$VALUE** là biểu thức được gán. Khi một metavariable xuất hiện nhiều lần trong cùng điều kiện, trình so khớp có thể yêu cầu các vị trí dùng cùng metavariable phù hợp với nhau. Điều này khác với dùng dấu ba chấm để bỏ qua những thành phần bất kỳ.

Metavariable **không có nghĩa là kiểm tra kiểu, nguồn taint hoặc quyền truy cập**. Một tên metavariable là $USER_INPUT không tự khiến rule hiểu đây là dữ liệu người dùng. Chỉ có thêm điều kiện hoặc phép phân tích thích hợp mới hỗ trợ khẳng định đó.

## 5. Kết hợp AND, OR, ngữ cảnh và ngoại lệ

### 5.1. OR: nhiều dạng cú pháp mang cùng ý nghĩa rà soát

**pattern-either** ghép các lựa chọn. Ví dụ vừa dùng hai API subprocess; hai nhánh cùng gửi một thông điệp “cần kiểm tra shell=True”.

### 5.2. AND: nhiều điều kiện cùng phải đúng

**patterns** ghép các điều kiện theo hướng AND. Một ví dụ yêu cầu lời gọi eval nằm trong hàm Flask có decorator route:

~~~yaml
rules:
  - id: py-flask-route-eval
    languages: [python]
    severity: WARNING
    message: "Phát hiện eval trong Flask route; xác minh đầu vào và thay thế cách đánh giá biểu thức nếu có thể."
    patterns:
      - pattern-inside: |
          @app.route(...)
          def $HANDLER(...):
              ...
      - pattern: eval($EXPR)
~~~

**pattern-inside** giới hạn vùng mã được xem xét; **pattern** chọn vị trí phát hiện trong vùng đó. Đây là quy tắc về **cú pháp và ngữ cảnh**, không phải chứng minh $EXPR đến từ request. Nó có thể bỏ sót decorator khác tên, route của Blueprint, hàm async hoặc cách đăng ký route bằng API khác; vì thế phạm vi matcher phải được mô tả cụ thể.

### 5.3. Ngoại lệ có kiểm soát bằng pattern-not

Ví dụ sau tìm nơi gán **innerHTML** trong JavaScript/TypeScript, nhưng loại trừ đúng biểu thức gán chuỗi rỗng:

~~~yaml
rules:
  - id: js-innerhtml-assignment
    languages: [javascript, typescript]
    severity: WARNING
    message: "Gán nội dung vào innerHTML; kiểm tra nguồn dữ liệu và cách xử lý HTML."
    patterns:
      - pattern: $NODE.innerHTML = $HTML
      - pattern-not: $NODE.innerHTML = ""
~~~

Tại sao loại trừ? Gán chuỗi rỗng thường là thao tác xóa nội dung và ít hữu ích để cảnh báo XSS. Nhưng **pattern-not** chỉ trừ đi cấu trúc khớp điều kiện âm mà bạn viết. Nó không chứng minh mọi nhánh còn lại đều nguy hiểm và cũng không biết chuỗi động có được sanitize đúng không.

Với **pattern-not-inside**, ngoại lệ áp dụng cho vùng ngữ cảnh bao quanh. Một ngoại lệ quá rộng có thể làm mất cả finding thực sự trong vùng đó. Khi dùng phép trừ, cần có **trường hợp thử nghiệm đảm bảo không vô tình bỏ sót**; không tắt cảnh báo hàng loạt chỉ để giảm số finding.

### 5.4. Lọc metavariable bằng nội dung ký tự

Semgrep còn có những điều kiện như **metavariable-regex**, cho phép giới hạn văn bản được metavariable bắt bằng regex. Kỹ thuật này hữu ích khi tên API, nhãn cấu hình hoặc hằng số có quy ước rõ, nhưng vẫn là điều kiện **trên văn bản biểu diễn của một phần cú pháp**. Nó không thể tự xác định độ tin cậy của giá trị runtime.

Ví dụ về ý tưởng: tìm lời gọi các hàm log có tên debug/trace và chỉ cảnh báo khi xuất hiện trong một phạm vi cần rà soát. Regex tên hàm có thể hẹp hơn tìm mọi lời gọi log, nhưng không xác định được liệu thông tin log có nhạy cảm hay không. Cần kiểm thử cách parser ràng buộc metavariable và cách regex đối sánh giá trị thực tế ở phiên bản công cụ sử dụng.

### 5.5. Mục đích và hệ quả của từng toán tử

| Cấu trúc | Ý nghĩa trực quan | Dùng khi | Lỗi thiết kế thường gặp |
|---|---|---|---|
| pattern | Một cấu trúc phải khớp | Tín hiệu đơn giản, rõ ràng | Đánh đồng lời gọi API với lỗ hổng |
| pattern-either | Một trong nhiều cấu trúc | API tương đương, các biến thể mã | Gộp quá nhiều ngữ nghĩa khác nhau |
| patterns | Các điều kiện đều đúng | Kết hợp điều kiện ngữ cảnh và biểu thức | Quên rằng điều kiện giao nhau có thể loại bỏ finding |
| pattern-inside | Chỉ xét trong cấu trúc bao quanh | Một handler, class hoặc block cụ thể | Bỏ sót đường đi ngoài cú pháp đã mô tả |
| pattern-not | Trừ một cấu trúc cụ thể | Một ngoại lệ có căn cứ và có test | Loại trừ quá rộng hoặc không cùng phạm vi trận khớp |
| pattern-not-inside | Loại trừ vùng ngữ cảnh | Mã mẫu/khối được phép có chủ đích | Che giấu lỗi thật trong vùng bị loại |
| metavariable-regex | Lọc văn bản một metavariable | Tên, chuỗi/hằng tuân theo quy ước | Coi regex như kiểm tra luồng dữ liệu |

Các toán tử được trình bày ở mức khái niệm và cú pháp thông dụng của Semgrep. Với quy tắc thực tế, cần kiểm tra bản cấu hình hợp lệ và chạy trên những phiên bản ngôn ngữ/framework dự án đang dùng.

## 6. Giới hạn của mẫu tìm kiếm cú pháp

### 6.1. Không biết dữ liệu đến từ đâu

Đặt cạnh nhau hai lời gọi:

~~~python
import subprocess

subprocess.run("echo BUILD_OK", shell=True)

user_value = request.args["file"]
subprocess.run("process " + user_value, shell=True)
~~~

Cùng một cấu trúc **shell=True**, nhưng rủi ro thực tế phụ thuộc nguồn dữ liệu, cách biến đổi, ràng buộc lệnh, môi trường chạy và quyền tiến trình. Một pattern scan chỉ nhìn vào lời gọi có thể báo cả hai. Để đánh giá đường dữ liệu từ **source** như request.args đến **sink** như nơi chạy shell, cần phân tích luồng dữ liệu/taint và kiểm tra thủ công các **sanitizer** hoặc quy tắc validation.

### 6.2. Không bao phủ mọi dạng tương đương về hành vi

~~~python
def execute_legacy_command(command):
    return subprocess.run(command, shell=True, check=True)

execute_legacy_command(request.args["command"])
~~~

Mẫu trực tiếp có thể cảnh báo ở định nghĩa wrapper nhưng không tự kết luận mỗi nơi gọi wrapper nhận dữ liệu xấu. Một mẫu chỉ tìm execute_legacy_command có thể bỏ sót cách gọi động, biến thể tên, code nằm ở gói khác hoặc nguồn dữ liệu truyền qua nhiều tầng. Quy tắc tìm kiếm cú pháp không mặc nhiên giải được **call graph**, **type inference**, đa file hay dispatch runtime.

### 6.3. Chưa hiểu đầy đủ logic bảo mật

Giả sử ứng dụng kiểm tra quyền ở middleware trước khi gọi controller. Một rule chỉ quan sát controller có thể báo “thiếu xác thực” vì không thấy kiểm tra ngay trong hàm; ngược lại, một rule nhìn thấy hàm checkPermission ở gần sink không biết chắc kiểm tra ấy luôn được thực hiện trên mọi nhánh hoặc đúng đối tượng.

Hãy thận trọng với:

- **Nhánh điều kiện:** kiểm tra nằm sau thao tác nhạy cảm hoặc chỉ có ở một số nhánh.
- **Alias và wrapper:** API đổi tên qua import, hàm trung gian hoặc dependency injection.
- **Mã phát sinh và framework magic:** route được khai báo qua annotation, code generator, decorator, plugin hoặc reflection.
- **Đa file/đa repo:** nguồn vào và nơi sử dụng có thể cách nhau nhiều module.
- **Giá trị runtime:** biến môi trường, feature flag, cấu hình proxy và giá trị do database trả về.
- **Sanitization theo ngữ cảnh:** encode HTML không thay thế encode SQL hay escape shell; phép kiểm tra đúng với ngữ cảnh này chưa chắc đúng với ngữ cảnh khác.

Mẫu cú pháp là bằng chứng về **hình dạng mã**, không tự chứng minh một đường khai thác thực sự khả thi.

### 6.4. False positive và false negative

**False positive (FP)** là cảnh báo không thỏa tiêu chí bảo mật đã định khi được xác minh. **False negative (FN)** là trường hợp cần phát hiện nhưng quy tắc bỏ sót. Hai khái niệm phụ thuộc mục tiêu: một rule “báo mọi shell=True” có thể đúng về cú pháp, trong khi rule “báo command injection khai thác được” dùng cùng pattern có quá nhiều FP.

| Tình huống | Mẫu đơn giản có thể làm gì? | Bước cần làm |
|---|---|---|
| Lệnh cố định với shell=True | Báo dù không có dữ liệu ngoài | Triage theo chính sách; cân nhắc tách rule cấu hình và rule taint |
| Chuỗi lệnh nhận đầu vào request nhưng gọi qua wrapper | Chỉ báo wrapper, không chỉ ra lời gọi nguy hiểm | Thử taint/data flow và truy vết wrapper |
| Gán innerHTML bằng chuỗi đã sanitize đúng ngữ cảnh | Vẫn báo | Xác minh sanitizer, đường chạy và ngữ cảnh DOM |
| DOM XSS qua insertAdjacentHTML, v-html, API khác | Bỏ sót nếu chỉ tìm innerHTML | Bổ sung sink có căn cứ và bộ test độc lập |
| Mã nguy hiểm nằm trong file được exclude | Không được quét | Kiểm tra tệp thực sự nằm trong tập đã phân tích |
| Cấu hình bảo mật được thêm bởi reverse proxy | SAST backend có thể cho rằng thiếu header | DAST hoặc test cấu hình ở môi trường triển khai |

## 7. Khi nào cần chuyển sang phân tích luồng dữ liệu?

Trong các bài toán như SQL injection, command injection, XSS hoặc truyền token nhạy cảm tới log, điểm quan trọng thường là **dữ liệu nào đi từ nguồn không tin cậy đến thao tác nhạy cảm** và có được làm sạch đúng cách hay không.

Ví dụ:

~~~python
def search_users(request, cursor):
    name = request.args["name"]
    sql = "SELECT id, name FROM users WHERE name = '" + name + "'"
    return cursor.execute(sql)
~~~

Quy tắc chỉ tìm cursor.execute(...) sẽ báo cả truy vấn tham số hóa an toàn lẫn truy vấn ghép chuỗi. Quy tắc chỉ tìm dấu + có thể bỏ sót f-string, format, phép nối ở nhiều hàm hoặc dữ liệu truyền qua đối tượng.

Mô hình taint thường bao gồm:

| Thành phần | Trong ví dụ | Vai trò |
|---|---|---|
| Source | request.args["name"] | Điểm nhận dữ liệu có thể do caller kiểm soát |
| Propagator | Phép nối chuỗi và gán sql | Cách dữ liệu được chuyển tiếp |
| Sink | cursor.execute(sql) khi SQL được ghép thành cú pháp | Thao tác nhạy cảm cần xác minh |
| Sanitizer/barrier | Tham số hóa truy vấn đúng API và ngữ nghĩa | Cách tách dữ liệu khỏi cú pháp SQL |

Semgrep có chế độ taint với **pattern-sources**, **pattern-sinks** và các cấu hình phù hợp; CodeQL có thư viện truy vấn luồng dữ liệu cho nhiều ngôn ngữ. Khả năng truy vết đa hàm, framework, sanitizer và ngữ cảnh tùy thuộc công cụ, phiên bản, chế độ phân tích và mô hình cụ thể. **Không có công cụ nào tự biết chính sách quyền và nghiệp vụ của mọi ứng dụng.**

So sánh cách xác minh:

- **SAST mẫu cú pháp:** “Có lời gọi cursor.execute tại vị trí này”.
- **SAST taint:** “Có thể có đường dữ liệu từ nguồn không tin cậy tới sink theo mô hình của rule”.
- **Review/test ứng dụng:** “Dữ liệu đầu vào trong bối cảnh này có thực sự làm thay đổi cú pháp SQL hoặc truy cập vượt quyền không?”.
- **DAST:** “Ứng dụng đang chạy phản hồi ra sao khi gửi request kiểm thử được cho phép?”. DAST cung cấp bằng chứng hành vi cho một luồng cụ thể, nhưng không thay thế việc phân tích toàn bộ đường mã chưa được thực thi.

## 8. Thiết kế test cho quy tắc thay vì chỉ viết YAML

### 8.1. Xây bộ trường hợp kiểm thử có chủ đích

Mỗi quy tắc cần có **test dương** (được kỳ vọng báo) và **test âm** (không được kỳ vọng báo), bao gồm ngoại lệ và biến thể cú pháp. Ví dụ cho quy tắc py-subprocess-shell-true ở mục 4.1:

~~~python
import subprocess

# ruleid: py-subprocess-shell-true
subprocess.run("echo ready", shell=True)

# ruleid: py-subprocess-shell-true
subprocess.Popen("echo ready", shell=True)

# ok: py-subprocess-shell-true
subprocess.run(["echo", "ready"], shell=False)

# ok: py-subprocess-shell-true
subprocess.run(["echo", "ready"], check=True)

# Trường hợp cần quan sát thêm: matcher có nhận ra alias hay không?
import subprocess as sp
sp.run("echo ready", shell=True)
~~~

Các comment **ruleid:** và **ok:** là kiểu đánh dấu kỳ vọng thường dùng trong test quy tắc Semgrep. Trường hợp alias được để **không gắn nhãn kỳ vọng** trong ví dụ này nhằm nhấn mạnh phải kiểm tra trên công cụ/phiên bản thực tế rồi quyết định có mở rộng mục tiêu hoặc không; khi đưa vào bộ test chính thức cần định nghĩa kỳ vọng rõ ràng.

### 8.2. Chạy scan trên fixture

Giả sử file rule đã lưu tại rules/py-subprocess-shell.yaml và test tại tests/subprocess_cases.py:

~~~bash
semgrep scan --config rules/py-subprocess-shell.yaml tests/subprocess_cases.py
~~~

Đọc danh sách finding: rule ID, đường dẫn, dòng, đoạn mã, thông điệp và số lượng báo. Kiểm tra từng kết quả đối chiếu với kỳ vọng; nếu dùng chế độ test quy tắc của Semgrep, tổ chức fixture theo cách phiên bản CLI hỗ trợ. Không chỉ dựa vào việc YAML được parser chấp nhận để kết luận rule hoạt động đúng.

Để lưu kết quả dưới dạng máy đọc trong CI:

~~~bash
semgrep scan --config rules/py-subprocess-shell.yaml --json tests/subprocess_cases.py
~~~

Trong pipeline thật, lưu artifact đầu ra và thông tin phiên bản công cụ/rule, áp dụng chính sách exit code phù hợp; không coi câu lệnh ví dụ là một pipeline hoàn chỉnh. Đối với rule vừa sửa, hãy chạy lại test dương/âm trước khi mở rộng sang repo chính.

### 8.3. Đặt tiêu chí chất lượng

Giả sử người rà soát đã gán nhãn một tập 14 trường hợp độc lập: quy tắc phát hiện đúng 8 trường hợp (**TP**), báo sai 2 (**FP**), bỏ sót 4 (**FN**). Khi đó:

~~~text
Precision = TP / (TP + FP) = 8 / (8 + 2) = 80%
Recall    = TP / (TP + FN) = 8 / (8 + 4) ~ 66,7%
~~~

**Precision** phản ánh tỷ lệ cảnh báo đúng trong các cảnh báo công cụ tạo ra. **Recall** phản ánh tỷ lệ trường hợp cần phát hiện mà công cụ đã tìm được. Đây là kết quả **của tập test có nhãn**, không phải cam kết độ chính xác của công cụ trên mọi dự án. Khi không biết đủ các trường hợp bỏ sót, không thể đo recall thực một cách đáng tin cậy chỉ từ báo cáo scan.

Nên duy trì thêm các số liệu vận hành: finding mới trên mỗi pull request, thời gian triage, tỷ lệ bị đánh dấu FP có bằng chứng, mức bao phủ ngôn ngữ/thư mục và số lần quy tắc bị thay đổi.

## 9. Đưa quy tắc vào CI/CD có kiểm soát

Trong module DEVSECOPS_SAST_DAST, mục tiêu không chỉ là tìm một dấu hiệu trên laptop mà còn biến quy tắc thành kiểm tra lặp lại được.

Một quy trình có thể mô tả như sau:

~~~mermaid
flowchart TD
    PR[Pull request] --> V[Validate config va test rule]
    V --> S[Scan source theo phạm vi]
    S --> N[So sanh finding moi voi baseline]
    N --> T[Triage va phan cong]
    T --> R[Fix, xac minh lai hoac ghi ngoai le co han]
    R --> M[Merge theo chinh sach nhom]
    M --> D[DAST co pham vi tren staging neu phu hop]
~~~

### 9.1. Thông tin nên lưu cùng mỗi rule

| Thuộc tính | Lý do |
|---|---|
| ID ổn định | Theo dõi finding qua nhiều commit |
| Mô tả ngắn và mục tiêu | Tránh nhầm tín hiệu tìm kiếm với lỗ hổng đã xác nhận |
| Ngôn ngữ/framework được hỗ trợ | Giúp xác định phạm vi bao phủ |
| Severity, nguồn rủi ro và cách khắc phục | Hỗ trợ ưu tiên và triage |
| Chủ sở hữu và người review | Có người chịu trách nhiệm khi rule nhiễu hoặc bỏ sót |
| Bộ fixture dương/âm | Ngăn thay đổi rule làm sai hành vi cũ |
| Phiên bản rule và công cụ | Kết quả có thể đổi khi parser/engine cập nhật |
| Các trường hợp bị loại trừ | Cho phép kiểm tra lý do và thời điểm rà soát lại |

Một số hệ thống cho phép metadata như CWE hoặc danh mục OWASP. Chỉ gắn mã phân loại khi thực sự phù hợp với **hành vi mà rule nhận diện**; không gắn nhãn SQL injection cho mọi lời gọi execute(...) hoặc XSS cho mọi assignment innerHTML nếu rule chỉ đang tìm API cần review.

### 9.2. Phạm vi chạy và chính sách báo lỗi

- Ở **pull request**, ưu tiên finding mới có ý nghĩa, nhưng phải rõ có quét toàn bộ mã thay đổi và dependency liên quan hay không.
- Ở **nhánh chính/release**, chạy tập rule ổn định trên đúng revision; định kỳ kiểm tra lại các thư mục bị exclude.
- Dùng **baseline** có lý do để tách nợ kỹ thuật cũ khỏi lỗi mới. Baseline không đồng nghĩa vấn đề cũ đã được khắc phục.
- Với rule mới hoặc có tỷ lệ FP cao, có thể triển khai ở chế độ cảnh báo trước khi chặn merge; phải có tiêu chí chuyển sang gate và cơ chế triage.
- Giữ bí mật/token và dữ liệu nhạy cảm khỏi log/JSON artifact; báo cáo chỉ cần đoạn mã đủ để xác minh.
- Khi quy tắc bị chỉnh, chạy lại fixture rồi đối chiếu kết quả trên phạm vi nguồn đã biết. Không đổi logic rule trong CI mà không lưu phiên bản hoặc review.

**Điểm kiểm tra thiết yếu:** Một job scan thành công không chứng minh mọi mã của sản phẩm đã được quét. Phải biết **repo, commit, thư mục, ngôn ngữ, rule version, số file thực sự phân tích và lý do file bị bỏ qua**.

## 10. Từ finding ứng viên đến quyết định xử lý

Ví dụ Semgrep cảnh báo tại lời gọi:

~~~python
subprocess.run(build_command(filename), shell=True, check=True)
~~~

Người triage nên làm rõ:

1. **Tính xác thực của mẫu:** Đây có thật là lời gọi API trong nhánh chạy hay chỉ là fixture, generated code hoặc dead code?
2. **Nguồn đầu vào:** filename có thể do người dùng hoặc thành phần kém tin cậy kiểm soát không? Có bị biến đổi qua wrapper không?
3. **Cách tạo lệnh:** build_command có tạo chuỗi đi qua shell, hay có ràng buộc allowlist và escaping đúng ngữ cảnh?
4. **Điều kiện chạy:** Lời gọi có nằm trên đường request có thể tiếp cận, một tác vụ nội bộ hay script quản trị hạn chế quyền?
5. **Ảnh hưởng:** Tiến trình chạy với quyền nào, có khả năng thực thi lệnh ngoài ý muốn hoặc gây mất dữ liệu không?
6. **Xử lý:** Có thể thay bằng API không đi qua shell, tách thành danh sách đối số, giới hạn đầu vào và kiểm thử hồi quy không?

Nếu thử nghiệm động là phù hợp, chỉ kiểm tra trên ứng dụng và môi trường đã được phép, dùng dữ liệu không gây hại; OWASP ZAP có thể giúp quan sát request/response HTTP liên quan. Không suy rằng ZAP sẽ tự xác nhận mọi lỗi command injection: một số đường đi không có HTTP endpoint hoặc cần kiểm thử nghiệp vụ có kiểm soát.

Một quyết định triage có thể là **confirmed risk**, **false positive có bằng chứng**, **accepted risk có chủ sở hữu/thời hạn**, hoặc **cần thêm dữ kiện**. Mỗi trạng thái cần ghi rõ lý do, commit, quy tắc, điều kiện tái hiện và phạm vi ảnh hưởng. Không loại bỏ finding chỉ vì người phát triển nói “đoạn mã này an toàn”.

## 11. Bài thực hành: phát triển và giới hạn một rule

**Bối cảnh:** Nhóm phát triển có ứng dụng Python dùng subprocess. Nhóm muốn cảnh báo các chỗ sử dụng shell=True, sau đó xem xét các cảnh báo để ưu tiên xử lý.

**Nhiệm vụ 1 — Viết rule:** Dùng YAML Semgrep tạo ID py-subprocess-shell-true, hỗ trợ Python, phát hiện cả subprocess.run và subprocess.Popen với shell=True. Viết message thể hiện **yêu cầu review**, không tuyên bố mọi trận khớp là command injection.

**Nhiệm vụ 2 — Thiết kế fixture:** Chuẩn bị ít nhất sáu trường hợp: hai lời gọi khớp trực tiếp, một shell=False, một lời gọi không có shell, một import alias và một wrapper. Đánh dấu kỳ vọng và kiểm chứng trên phiên bản Semgrep của dự án.

**Nhiệm vụ 3 — Phân tích giới hạn:** Đọc hai đoạn sau:

~~~python
# Truong hop A: cau truc bi canh bao, dau vao co dinh
subprocess.run("echo READY", shell=True)

# Truong hop B: dau vao tu request qua ham trung gian
def run_tool(command):
    subprocess.run(command, shell=True)

run_tool(request.args["cmd"])
~~~

Giải thích vì sao một rule tìm shell=True **không tự biết** A có thể được chấp nhận theo chính sách, còn B có đường dữ liệu đáng kiểm tra. Đề xuất cách review hoặc dùng phân tích taint/data flow cho B. Không cần thực thi các lệnh trên ứng dụng thật.

**Nhiệm vụ 4 — Cải tiến có kiểm soát:** Thử bổ sung một trường hợp thứ ba, chẳng hạn lời gọi qua API subprocess khác nếu nhóm thực sự sử dụng. Chạy lại fixture để phát hiện cả tăng FP và giảm FN; chỉ thêm API khi có căn cứ.

**Nhiệm vụ 5 — CI/CD:** Trình bày cách lưu rule và fixture trong repository, chạy kiểm tra trên pull request, ghi lại commit và phiên bản Semgrep, rồi triage finding mới. Nêu lúc nào cần xác minh qua DAST và những phần không thể kết luận từ một lần quét cú pháp.

### Tiêu chí đánh giá

| Mức | Biểu hiện |
|---|---|
| Cần bổ sung | Chỉ tìm chuỗi shell=True; không giải thích nguy cơ FP/FN |
| Đạt cơ bản | Có rule YAML đúng mục tiêu, ít nhất một test dương và một test âm |
| Đạt tốt | Phân biệt cú pháp và luồng dữ liệu, có test alias/wrapper, xác minh finding |
| Vững | Có tiêu chí chất lượng, giới hạn phạm vi, phiên bản rule và kế hoạch CI/triage |

## 12. Câu hỏi tự kiểm tra

1. Vì sao tìm chuỗi eval( bằng grep khác với mẫu eval($EXPR) theo cú pháp?
2. Vì sao mẫu subprocess.run(..., shell=True, ...) không chứng minh đã tồn tại command injection?
3. Khi nào sử dụng pattern-either, patterns, pattern-inside và pattern-not?
4. Một thay đổi giúp giảm 20 cảnh báo sai nhưng bỏ sót 3 trường hợp có nguy cơ thật có luôn là cải tiến không? Cần đo và cân nhắc điều gì?
5. Khi nào cần chuyển từ syntax pattern sang taint/data flow hoặc kiểm thử động?
6. Tại sao một quy tắc đã chạy xanh trong CI vẫn có thể bỏ sót mã của bản triển khai?

**Gợi ý trả lời ngắn:** (1) grep đọc ký tự, pattern đọc cấu trúc được parser hiểu; (2) chưa xác minh nguồn, đường đi và khả năng kiểm soát dữ liệu; (3) lần lượt là OR, AND, vùng ngữ cảnh và ngoại lệ; (4) không, cần xem FN, mục tiêu rule, ảnh hưởng và độ bao phủ; (5) khi tính nguy hiểm phụ thuộc nguồn dữ liệu, sanitizer, logic chạy hoặc hành vi thực; (6) vì scope, commit, ngôn ngữ, exclude và rule set có thể không trùng bản chạy.

## Tổng kết

**Quy tắc so khớp cú pháp** là công cụ chuyển giả thuyết bảo mật thành tín hiệu có thể tự động hóa, đặc biệt hữu ích để tìm những API hoặc cấu hình cần review. Thiết kế rule tốt phải bắt đầu từ mục tiêu rõ ràng, dùng mẫu và ngữ cảnh phù hợp, có bộ test dương/âm, mô tả giới hạn và đo chất lượng trên tập dữ liệu có nhãn. Khi rủi ro phụ thuộc luồng dữ liệu, ngữ nghĩa nghiệp vụ hoặc môi trường chạy, hãy bổ sung phân tích taint/CodeQL, review và DAST có phạm vi. Trong CI/CD, kết quả chỉ đáng tin khi đi cùng thông tin source revision, file được phân tích, rule version và bằng chứng xử lý cảnh báo.
