# Độ chính xác, độ bao phủ và chi phí tính toán của SAST

## Mục tiêu bài học

**SAST (Static Application Security Testing)** tìm các dấu hiệu lỗ hổng bằng cách phân tích mã nguồn, bytecode hoặc biểu diễn trung gian mà không cần chạy ứng dụng theo luồng nghiệp vụ thực tế. Công cụ như **Semgrep** và **CodeQL** có thể phát hiện mẫu mã nguy hiểm, theo dõi luồng dữ liệu và cung cấp vị trí cần xem xét trong quá trình phát triển. Tuy nhiên, chạy quét thành công không đồng nghĩa đã phát hiện mọi lỗ hổng, cũng không có nghĩa mọi cảnh báo là lỗ hổng thật.

Khi đưa SAST vào **DevSecOps**, nhóm luôn phải cân bằng ba yếu tố:

1. **Độ chính xác:** cảnh báo có bao nhiêu khả năng đúng? Lỗi nguy hiểm có bị bỏ sót không?
2. **Độ bao phủ:** những mã, ngôn ngữ, luồng dữ liệu và nhóm lỗ hổng nào thực sự được phân tích?
3. **Chi phí tính toán và vận hành:** mất bao lâu để quét, tốn bao nhiêu tài nguyên, và con người phải dành bao nhiêu công để xác minh?

Trong module **DEVSECOPS_SAST_DAST**, SAST được đặt cạnh **DAST (Dynamic Application Security Testing)**, chẳng hạn **ZAP**, để lựa chọn kỹ thuật phù hợp. Bài học này tập trung vào cơ chế và giới hạn của SAST; kết quả SAST cần được đọc, xác minh, xử lý cảnh báo sai và tích hợp vào **CI/CD** theo rủi ro.

Sau bài học, bạn có thể tính và diễn giải **precision**, **recall** trong một bộ dữ liệu đã có nhãn; xác định các chiều bao phủ của SAST; giải thích vì sao phân tích luồng sâu hơn thường tốn tài nguyên hơn; và thiết kế cách quét theo tầng mà vẫn ghi rõ phần chưa kiểm tra.

## 1. “Độ chính xác” của SAST có nhiều nghĩa

Một số nhóm gọi chung mọi chỉ số bằng từ “accuracy”, nhưng trong phát hiện lỗ hổng cần tách rõ **độ đúng của cảnh báo** và **khả năng tìm ra lỗ hổng thật**.

### 1.1. Ma trận kết quả

Giả sử có một tập mã **đã được kiểm chứng độc lập**, trong đó mỗi trường hợp có nhãn xác định là có hoặc không có lỗ hổng theo tiêu chí đánh giá. Khi đối chiếu dự đoán của SAST với nhãn thực:

| | Thực sự có lỗ hổng | Thực sự không có lỗ hổng |
| --- | --- | --- |
| **SAST cảnh báo** | **True Positive (TP):** phát hiện đúng | **False Positive (FP):** cảnh báo sai |
| **SAST không cảnh báo** | **False Negative (FN):** bỏ sót | **True Negative (TN):** không cảnh báo đúng |

Trong thực tế, nhãn “lỗ hổng thật” đòi hỏi xem cả mã, điều kiện, đường dữ liệu và tác động. Một nhãn severity hoặc thông báo “potential” từ scanner **không tự trở thành TP**. Một cảnh báo không được xác minh cũng **không tự trở thành FP**.

Với một quy tắc phát hiện cụ thể, có thể dùng:

- **Precision (độ đúng của các cảnh báo):** `TP / (TP + FP)`. Trong số các cảnh báo đã đối chiếu được, tỷ lệ nào thực sự đúng?
- **Recall (khả năng phát hiện):** `TP / (TP + FN)`. Trong số các lỗ hổng thật thuộc phạm vi đánh giá, scanner tìm được bao nhiêu?
- **False-positive rate (FPR):** `FP / (FP + TN)`, cần định nghĩa tập trường hợp âm tính rõ ràng.
- **F1-score:** `2 × precision × recall / (precision + recall)`, tóm tắt sự cân bằng của hai chỉ số khi cả hai đều xác định.

**Không nên nhầm precision với accuracy** (tỷ lệ dự đoán đúng trên toàn bộ mẫu, `(TP + TN) / (TP + FP + FN + TN)`). Số trường hợp không lỗi thường áp đảo, khiến accuracy cao dù scanner bỏ sót nhiều lỗi quan trọng. Tỷ lệ TN cũng khó xác định khi “không có lỗ hổng” không được mô hình hóa thành từng trường hợp đánh giá rõ ràng.

### 1.2. Ví dụ tính chỉ số

Một tập benchmark có đầy đủ nhãn, trong phạm vi kiểm tra SQL injection, có:

| Số liệu | Giá trị minh họa |
| --- | ---: |
| Cảnh báo đúng TP | 24 |
| Cảnh báo sai FP | 8 |
| Lỗ hổng thật bị bỏ sót FN | 6 |
| Tổng cảnh báo | 32 |
| Tổng lỗ hổng thật | 30 |

Khi đó:

~~~text
Precision = 24 / (24 + 8) = 75%
Recall    = 24 / (24 + 6) = 80%
F1        = 2 × 0.75 × 0.80 / (0.75 + 0.80)
          ≈ 77.4%
~~~

Diễn giải đúng là: **trên tập benchmark, theo cách gắn nhãn và đơn vị đếm đã nêu**, 75% cảnh báo là đúng và scanner phát hiện 80% lỗ hổng thật. Không được chuyển hai con số này thành “SAST luôn phát hiện 80% lỗ hổng” cho mọi ngôn ngữ, repository, phiên bản, rule hay nhóm lỗ hổng khác.

**Điều kiện để tính recall có ý nghĩa:** phải biết cả các lỗ hổng **không bị cảnh báo**. Trong một kho mã thật, danh sách lỗ hổng bị bỏ sót thường chưa biết; báo cáo 0 finding **không đủ dữ liệu để tính recall**, cũng không đủ chứng minh “không có FN”.

### 1.3. Nên đếm theo “finding” hay theo “nguyên nhân lỗi”?

Một luồng dữ liệu nguy hiểm có thể tạo nhiều cảnh báo ở các tệp hoặc sink khác nhau; ngược lại, một cảnh báo có thể biểu thị một vị trí cần điều tra chứ chưa xác định được ranh giới lỗ hổng. Trước khi tính số liệu, cần chốt:

- Đơn vị đánh giá: **một cảnh báo tại vị trí mã**, một **source–sink path**, một **nguyên nhân gốc**, hay một **lỗ hổng có thể khai thác**?
- Cách gộp trùng: nhiều rule cùng chỉ một nguyên nhân, nhiều lần scan cùng một lỗi và nhiều trace cùng một sink.
- Ngữ cảnh: commit, ngôn ngữ, loại lỗ hổng, severity, phiên bản rule, bộ dữ liệu và người gắn nhãn.
- Tình trạng: **confirmed**, **false positive**, **needs investigation**, **accepted risk**, **fixed** — không gộp các trạng thái này.

Ví dụ, nếu 20 trace cảnh báo đều cùng một chỗ ghép chuỗi SQL, đếm chúng thành 20 “lỗ hổng” có thể thổi phồng số rủi ro cần xử lý. Quy tắc đếm phải nhất quán giữa các đợt đo.

## 2. Cơ chế phân tích tác động đến độ chính xác

SAST không phải một phép kiểm duy nhất. Những cách phân tích khác nhau nhìn được các quan hệ khác nhau trong mã; vì vậy chất lượng phát hiện và chi phí cũng khác nhau.

| Cách phân tích | Có thể quan sát | Hạn chế thường gặp | Chi phí tương đối |
| --- | --- | --- | --- |
| **Text/regex matching** | Chuỗi hoặc mẫu cú pháp đơn giản | Dễ nhầm ngữ cảnh, khó theo dõi giá trị và cấu trúc chương trình | Thường thấp |
| **AST/syntax pattern** | Cấu trúc biểu thức, lời gọi hàm, vị trí đoạn mã | Không tự hiểu đầy đủ nguồn dữ liệu và biến đổi giá trị | Thường thấp đến trung bình |
| **Control-flow analysis** | Nhánh, vòng lặp, luồng điều khiển khả dĩ | Số đường chạy tăng, điều kiện runtime có thể khó quyết định | Tùy độ sâu và mô hình |
| **Data-flow / taint analysis** | Dữ liệu từ **source** tới **sink**, các bước truyền và sanitizer | Phụ thuộc mô hình thư viện, alias, động học, đường liên thủ tục | Thường cao hơn pattern đơn giản |
| **Interprocedural / context-sensitive analysis** | Quan hệ dữ liệu qua nhiều hàm và ngữ cảnh gọi | Cần xây call graph và quản lý nhiều ngữ cảnh | Có thể rất cao |

Không nên suy rằng “CodeQL luôn chậm hơn Semgrep” hoặc “Semgrep chỉ kiểm tra mẫu AST”: **cả cách cấu hình lẫn loại rule/query quyết định công việc thực tế**. Semgrep có các quy tắc mẫu và khả năng phân tích taint; CodeQL xây cơ sở dữ liệu chương trình và dùng truy vấn, bao gồm nhiều phân tích dữ liệu/điều khiển. Kết quả và thời gian phụ thuộc ngôn ngữ, bản công cụ, bộ rule/query và cấu hình.

### 2.1. Ví dụ: từ mẫu cú pháp đến luồng dữ liệu

Xem mã Python minh họa:

~~~python
def lookup_order(conn, user_id):
    query = "SELECT * FROM orders WHERE owner = '" + user_id + "'"
    return conn.execute(query)

def lookup_order_safe(conn, user_id):
    query = "SELECT * FROM orders WHERE owner = ?"
    return conn.execute(query, (user_id,))
~~~

Ở hàm đầu tiên, **giá trị bên ngoài được ghép vào cú pháp SQL**. Một rule đơn giản có thể tìm thấy thao tác nối chuỗi trong `execute(...)` hoặc trong phép gán cho `query`. Nếu rule chỉ tìm biểu thức nối chuỗi ngay trong lời gọi `execute`, nó có thể **bỏ sót** ví dụ vì phép nối nằm ở dòng khác.

Một phép phân tích data-flow có mô hình phù hợp có thể nối:

~~~text
user_id (nguồn dữ liệu không tin cậy theo giả định)
  -> phép nối chuỗi
  -> biến query
  -> conn.execute(query) (điểm sử dụng nhạy cảm)
~~~

Ở hàm thứ hai, tham số được truyền riêng cho driver; nếu API thật sự hỗ trợ **parameterized query** theo cú pháp đã dùng, dữ liệu không thay đổi cấu trúc SQL. Một rule bỏ qua cơ chế binding này có thể gây cảnh báo sai.

**Hai điểm cần xác minh:** `user_id` có thực sự đến từ nguồn không tin cậy trong đường gọi tương ứng không, và `conn.execute` ở đây có thực sự là SQL API với ngữ nghĩa như giả định không? Scanner cần mô hình đúng về source, sink, wrapper và sanitizer; nếu thiếu, cả FP lẫn FN đều có thể xảy ra. Đoạn mã chỉ nhằm giải thích nguyên lý, không đại diện cho mọi database driver.

### 2.2. Những đánh đổi của phân tích tĩnh sâu

Khi độ sâu phân tích tăng, công cụ có thể theo dõi thêm các mối liên hệ nhưng phải xử lý nhiều trạng thái hơn:

- **Trong một hàm so với qua nhiều hàm:** quy tắc chỉ xét hàm hiện tại thường đơn giản; đi qua wrapper, helper và callback cần mô hình lời gọi phức tạp hơn.
- **Nhạy theo đường chạy (path-sensitive):** xem xét điều kiện `if/else` để loại bỏ những luồng không khả thi; đồng thời phải xử lý nhiều nhánh.
- **Nhạy theo ngữ cảnh gọi (context-sensitive):** phân biệt cùng một hàm được gọi với đối số hay ngữ cảnh khác nhau; số ngữ cảnh có thể lớn.
- **Nhạy theo trường/đối tượng (field-sensitive):** phân biệt `obj.safe_value` với `obj.user_input`; phải xây mô hình alias và đối tượng.
- **Mô hình framework/thư viện:** hiểu route, ORM, templating, sanitizer, async job và phương thức ghi dữ liệu. Thiếu mô hình có thể dẫn tới FP hoặc FN.
- **Ngôn ngữ động và reflection:** lời gọi, import hoặc tên thuộc tính có thể được quyết định khi chạy; call graph tĩnh phải xấp xỉ hoặc bỏ qua một số quan hệ.

Phân tích mở rộng quá nhiều đường đi có thể tạo **cảnh báo về những trường hợp không thể xảy ra** (FP). Phân tích cắt bớt nhánh hoặc không hiểu wrapper có thể **bỏ lỡ đường dẫn nguy hiểm** (FN). Không có cấu hình tăng độ sâu nào bảo đảm đồng thời precision, recall và tốc độ đều cải thiện.

### 2.3. Soundness, completeness và khả năng xác minh

Trong lý thuyết phân tích tĩnh, một phép phân tích được gọi là **sound đối với thuộc tính và mô hình đã nêu** nếu nó không bỏ sót trường hợp vi phạm thực sự thuộc những giả định của mô hình. Để bảo đảm như vậy, phân tích thường phải **xấp xỉ bao trùm** nhiều khả năng chạy, làm tăng số tình huống cần xem xét.

Ngược lại, một phép kiểm cố gắng chỉ báo khi có đủ bằng chứng thường có thể cho ít FP hơn nhưng bỏ sót trường hợp khó phân tích. Ở chương trình tổng quát, không tồn tại một công cụ hữu hạn vừa luôn đưa ra kết luận đúng hoàn toàn, vừa quyết định mọi thuộc tính hành vi không tầm thường cho mọi đầu vào. Trong sản phẩm thực tế, công cụ có thêm giới hạn ngôn ngữ, thư viện, độ sâu và tài nguyên.

**Lưu ý:** không được mặc nhiên tuyên bố Semgrep hoặc CodeQL là “sound toàn diện” hay “complete toàn diện”. Cần đọc tài liệu của **rule/query và chế độ phân tích cụ thể**, xác định mô hình và giới hạn. Một cảnh báo “đường dữ liệu có thể tới sink” là **bằng chứng để kiểm tra**, không tự động là chứng cứ có thể khai thác trong runtime.

## 3. Độ bao phủ của SAST không chỉ là phần trăm tệp

Giả sử CI in “scanned 100% files”. Con số đó có thể chỉ nói rằng tất cả tệp dự kiến đã được scanner đọc. Nó không khẳng định mọi hàm đều được hiểu đúng, mọi luồng liên thủ tục được theo dõi hoặc mọi nhóm lỗ hổng đều có rule tương ứng.

### 3.1. Các chiều bao phủ cần phân biệt

| Chiều bao phủ | Câu hỏi cần đặt | Ví dụ phần chưa được bao phủ |
| --- | --- | --- |
| **Repository/commit** | Đã phân tích đúng nguồn mã và phiên bản sẽ triển khai chưa? | PR scan một nhánh, còn build staging lấy từ commit khác |
| **Tệp/module** | Thư mục, generated code, thư viện nội bộ nào được include/exclude? | `src/legacy` bị ignore, nơi vẫn chứa API có thể truy cập |
| **Ngôn ngữ/framework** | Scanner và rule có hỗ trợ ngôn ngữ, framework và phiên bản không? | Service dùng hai ngôn ngữ nhưng chỉ chọn một |
| **Build/extraction** | AST/database/call graph có được tạo thành công cho phần cần quét? | Bước extract CodeQL không bao gồm module build quan trọng |
| **Rule/query & CWE** | Những kiểu lỗ hổng nào có rule khả dụng và đã bật? | Có rule SQL injection nhưng không có kiểm tra quyền truy cập theo tenant |
| **Đường dữ liệu** | Có theo được wrapper, callback, sanitizer và sink trong ứng dụng? | Source đi qua helper chưa được mô hình hóa |
| **Nhánh/điều kiện** | Có bỏ qua nhánh khó, cắt ngữ cảnh hoặc giới hạn thời gian? | Nhánh sâu không được phân tích hết |
| **Cấu hình & bí mật** | IaC, chính sách, cấu hình, secret có được kiểm tra bởi cơ chế phù hợp? | Chỉ chạy rule ngôn ngữ ứng dụng, không kiểm tra Kubernetes manifest |
| **Dependencies** | Mã phụ thuộc có trong phạm vi? Có công cụ đánh giá phiên bản thành phần không? | Mã thư viện đóng không thể xem; rủi ro phiên bản cần **SCA** riêng |
| **Nghiệp vụ** | Quy tắc sở hữu tài nguyên, hạn mức, phân quyền có được mô hình hóa? | BOLA hoặc bypass luồng phê duyệt không có rule tương ứng |

**SAST không thay thế SCA:** xác định thư viện có CVE đã biết theo version thường thuộc phân tích thành phần/phụ thuộc (**Software Composition Analysis**). Việc scanner phân tích cú pháp của mã nguồn không có nghĩa đã đánh giá đầy đủ tất cả lỗ hổng từ dependency.

### 3.2. Planned scope và observed coverage

Phải lưu hai lớp thông tin:

1. **Phạm vi dự kiến:** các repository, commit, module, ngôn ngữ, bộ rule, kiểu lỗ hổng và đường dữ liệu được lên kế hoạch kiểm tra.
2. **Độ bao phủ quan sát được:** những tệp thực sự được đọc, module build/extraction thành công, rule thật sự chạy, các lỗi hoặc timeout, và exclusions.

Ví dụ:

~~~text
Target commit:          abc1234
Planned code:           api/, worker/, shared/
Observed SAST code:     api/, shared/
Unscanned:              worker/ (language extraction failed)
Enabled checks:         rule pack A, query suite B
Unsupported behavior:   dynamic plugin loading path
Scan exit status:       task completed with coverage gap
~~~

Mô tả phù hợp là “đã quét các thành phần `api/` và `shared/` trên commit `abc1234`; chưa có kết quả hợp lệ cho `worker/`”. Không được viết “toàn bộ backend an toàn” dù job scan trả exit code thành công.

### 3.3. Các tỷ lệ bao phủ nên dùng và không nên dùng

Có thể tính, khi mẫu số được xác định:

- **File coverage:** `số tệp đủ điều kiện đã được phân tích / số tệp đủ điều kiện trong planned scope`.
- **Module coverage:** `số module cần quét được xử lý thành công / tổng module dự kiến`.
- **Rule coverage theo yêu cầu:** `số yêu cầu bảo mật có phép kiểm phù hợp / số yêu cầu đã xác định`, nhưng một phép kiểm tồn tại **không chứng minh** phát hiện được mọi vi phạm.
- **Test-rule coverage:** số case test có nhãn mà một rule phát hiện đúng/bỏ sót, dùng khi đánh giá chất lượng rule.

Không thể quy đổi `90% file coverage` thành `90% vulnerability coverage`. Một module nhỏ chưa quét có thể chứa hầu hết logic phân quyền hoặc dữ liệu nhạy cảm; trọng số rủi ro của các tệp không đồng đều.

SAST thường không quan sát trực tiếp **đường thực thi thực tế**. Khi cần đánh giá lỗ hổng có biểu hiện trên ứng dụng đang chạy, **DAST với ZAP**, integration test hoặc xác minh thủ công có thể bổ sung bằng chứng. Ngược lại, DAST không thấy lỗi trong một lần test không chứng minh mã nguồn không có đường nguy hiểm.

## 4. Chi phí tính toán của SAST gồm những gì?

Thời gian thực thi và tài nguyên bị ảnh hưởng bởi kích thước nguồn, mức phân tích, tính khả dụng của build, rule/query, caching, phần cứng và số lượng công việc cùng chạy. Ngoài CPU/RAM còn có **chi phí con người** để triage findings.

### 4.1. Phân rã thời gian và tài nguyên

Một mô hình lập kế hoạch đơn giản:

~~~text
T_total ≈ T_prepare + T_parse_or_extract
        + T_analyze + T_generate_results
        + T_queue_or_wait

T_operational ≈ T_total + T_human_triage + T_retest
~~~

Trong đó:

- **Prepare:** lấy mã, cài tool, dependency, khởi tạo environment và cache.
- **Parse/extract:** đọc mã, phân tích cú pháp, tạo biểu diễn trung gian hoặc **CodeQL database** và thực hiện bước build/extraction cần thiết.
- **Analyze:** chạy pattern, data-flow, taint hoặc các query khác.
- **Generate results:** định dạng JSON/SARIF, gộp và upload artifact, loại bí mật.
- **Queue/wait:** chờ runner, CPU, RAM, I/O hoặc resource lock.
- **Human triage/retest:** xác minh cảnh báo, tìm nguyên nhân, sửa mã, thêm regression test và kiểm tra lại.

Công thức là **mô hình tư duy**, không phải thuật toán đo chính xác cho mọi công cụ; các bước có thể trùng nhau hoặc chạy song song.

### 4.2. Vì sao phân tích sâu có thể tốn tài nguyên?

Giả sử một chương trình có nhiều lời gọi gián tiếp, nhánh điều kiện, đối tượng alias và vòng lặp. Scanner muốn biết dữ liệu từ input có đi đến sink nguy hiểm hay không phải xây dựng một mô hình đủ chính xác nhưng vẫn thực thi được.

Các yếu tố làm chi phí tăng:

- **Tăng số tệp, dòng mã và phụ thuộc** thường kéo theo thêm dữ liệu cần parse/index và nhiều quan hệ có thể phân tích.
- **Call graph liên thủ tục** đòi hỏi nối nhiều hàm; tăng độ sâu gọi hoặc độ nhạy ngữ cảnh làm tăng số trạng thái.
- **Path-sensitive analysis** phân biệt nhiều nhánh; số đường đi tiềm năng có thể tăng rất nhanh theo số điều kiện, nên công cụ phải gộp trạng thái, dùng xấp xỉ hoặc giới hạn.
- **Taint tracking** qua framework, closure, async handler và object field cần theo dõi quan hệ dữ liệu phức tạp.
- **Rule/query rộng hoặc có nhiều phép nối quan hệ** có thể tốn CPU, RAM và thời gian hơn một pattern nhỏ.
- **Generated code**, monorepo lớn, thư viện trùng lặp và build không ổn định có thể làm quá trình extract/index tốn kém.
- **Thiếu cache, runner hạn chế bộ nhớ hoặc nhiều job đồng thời** làm tăng thời gian chờ và nguy cơ timeout.

Không có một công thức Big-O chung áp dụng cho mọi SAST. Một rule AST đơn giản trên mã tuyến tính có hành vi rất khác một phân tích data-flow liên thủ tục; thậm chí hai query trên cùng CodeQL database cũng có chi phí khác nhau. Chỉ số đáng tin cậy để quyết định cấu hình là **đo trên repository và workload thực tế**, không gán một độ phức tạp duy nhất cho “SAST”.

### 4.3. Chi phí của cảnh báo sai và cảnh báo trùng

Ngoài thời gian máy chạy, một cảnh báo cần người đọc có thể tốn nhiều công hơn chi phí phát hiện:

~~~text
Ví dụ minh họa:
  Số cảnh báo từ một đợt quét:             120
  Cảnh báo bị gộp trùng:                    20
  Cảnh báo cần người xác minh:             100
  Thời gian triage trung bình giả định:  8 phút/cảnh báo
  Tổng công triage ước tính:          800 phút (~13,3 giờ)
~~~

Nếu bổ sung ngữ cảnh cho rule làm giảm 40 cảnh báo sai mà không làm mất khả năng bắt lỗi ưu tiên, nhóm có thể tiết kiệm đáng kể thời gian review. **Nhưng** nếu sửa rule bằng cách loại trừ quá rộng, số cảnh báo giảm có thể chỉ vì scanner bỏ sót thêm FN. Đo **chất lượng phát hiện và độ bao phủ cùng lúc** mới biết cải thiện là thật.

## 5. Mối quan hệ đánh đổi: accuracy, coverage và cost

Không có một nút “quét sâu hơn” luôn làm mọi chỉ số tốt hơn. Cần phân biệt cấu hình **giúp giảm FP**, cấu hình **tăng phạm vi/recall**, và cấu hình **giảm thời gian chạy**.

| Quyết định cấu hình | Lợi ích kỳ vọng | Giá phải trả/rủi ro | Bằng chứng cần đo |
| --- | --- | --- | --- |
| Bật thêm rule cho loại lỗ hổng mới | Có thể tăng bao phủ taxonomy và recall | Thêm cảnh báo/FP, thời gian chạy và triage | Rule coverage, test dương/âm, TP/FP theo rule |
| Mở rộng scan từ một module ra toàn repo | Tìm lỗi ở mã trước đó không quét | CPU/RAM, scan time, nhiễu từ mã cũ | File/module coverage, số lỗ hổng mới |
| Bật phân tích data-flow liên thủ tục | Có thể tìm luồng qua helper và wrapper | Tăng yêu cầu mô hình, tài nguyên, FP từ xấp xỉ | TP/FN trong bộ test có đường dài |
| Thêm modeling của sanitizer và thư viện | Có thể giảm FP, cải thiện đường truyền dữ liệu | Công bảo trì khi library/framework đổi | Regression cases cho sanitizer và source/sink |
| Chỉ quét phần mã thay đổi ở PR | Phản hồi nhanh, giảm tải CI | Bỏ sót ảnh hưởng từ mã không đổi, đường liên file và nợ bảo mật tồn tại | Delta coverage, lịch full scan |
| Exclude generated/vendor code | Giảm dung lượng và thời gian | Bỏ sót phần mã thực sự được chạy nếu không có kiểm tra thay thế | Danh sách exclude, kiểm tra rủi ro tương ứng |
| Chỉ báo finding độ tin cậy cao | Giảm nhiễu, tăng precision trong tập cảnh báo | Có thể hạ recall đối với lỗi khó xác minh tĩnh | Số TP/FP/FN theo benchmark và severity |
| Tăng timeout hoặc RAM cho phân tích | Giảm nguy cơ bỏ dở query sâu | Tăng chi phí runner và hàng đợi | Timeout, peak memory, scan time |

**Nguyên tắc:** giảm thời gian bằng cách bỏ quét phải được thể hiện như **thay đổi độ bao phủ**, không được trình bày như “tối ưu hóa không ảnh hưởng phát hiện”. Hạ cảnh báo chỉ dựa vào severity cũng cần quyết định rõ loại lỗi nào được xem là ưu tiên và ai chịu trách nhiệm với phần còn lại.

### 5.1. Khi nào nên ưu tiên precision?

Ví dụ nhóm có hàng trăm pull request mỗi ngày, mỗi PR yêu cầu phản hồi nhanh. Nếu mọi cảnh báo chưa xác minh đều chặn merge, việc triage có thể trở thành nút thắt. Có thể chọn:

- Bộ rule độ tin cậy cao, liên quan trực tiếp thay đổi và tài sản quan trọng để làm **gating**.
- Các cảnh báo khác vẫn được tạo artifact và đưa vào backlog/triage có owner; không biến mất khỏi tầm nhìn.
- Tinh chỉnh rule, thêm test dương/âm và suppression hẹp **có bằng chứng**, thay vì tắt cả nhóm kiểm tra.

Điều này cải thiện **khả năng hành động trên cảnh báo ở PR**, nhưng không chứng minh toàn bộ hệ thống đã đạt recall cao.

### 5.2. Khi nào nên ưu tiên coverage/recall?

Một đợt đánh giá định kỳ, trước phát hành quan trọng hoặc sau sự cố có thể chấp nhận scan lâu hơn:

- Mở rộng module và bộ rule/query theo threat model.
- Chạy kiểm tra luồng dữ liệu sâu hoặc toàn repository ở môi trường runner phù hợp.
- Dành thời gian triage và kiểm thử thủ công đối với nhóm nguy cơ cao.
- Đối chiếu với **ZAP/DAST** trên staging và các bài test vai trò, vì lỗ hổng logic nghiệp vụ không nhất thiết có pattern SAST phù hợp.

Lúc này vẫn phải theo dõi FP, timeout và phần mã bị bỏ qua, vì thêm nhiều cảnh báo không tự động đồng nghĩa phát hiện tốt hơn.

## 6. Chiến lược quét nhiều tầng trong CI/CD

Thiết kế CI/CD cần tạo phản hồi sớm nhưng vẫn có đủ thời gian và tài nguyên để quét sâu. Một cách tổ chức:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["SAST nhanh: rule ưu tiên, delta/target đã định"]
    B --> C{"Rule chặn đáng tin, cần xử lý?"}
    C -->|Có| D["Triage và sửa, thêm regression test"]
    D --> A
    C -->|Không| E["Build/test và lưu artifact SAST"]
    E --> F["Merge hoặc chuẩn bị bản phát hành"]
    F --> G["SAST đầy đủ: code + data-flow/query sâu"]
    G --> H["DAST ZAP ở staging và test thủ công theo rủi ro"]
    H --> I["Gộp findings, xác minh và ghi coverage gaps"]
    I --> J{"Đạt release policy?"}
    J -->|Chưa| D
    J -->|Đạt| K["Phê duyệt phát hành với bằng chứng"]
~~~

### 6.1. Tầng quét ở pull request

Ưu tiên bộ kiểm tra mang lại tín hiệu nhanh và phù hợp với phần mã vừa thay đổi. Ghi rõ:

- Commit/PR, ngôn ngữ và module được đưa vào scan.
- Rule/query set, phiên bản scanner, các bước thất bại hoặc đã bị skip.
- Findings mới theo baseline, cùng các finding cũ vẫn tồn tại nếu phạm vi hiển thị yêu cầu.
- Ngưỡng chặn và quy trình triage/exception; tránh chặn chỉ vì số cảnh báo chưa xác minh tăng.

**Lưu ý:** delta scan theo các tệp mới đổi có thể không thấy việc thay đổi một helper làm lộ lỗ hổng ở caller không đổi. Đó là lý do cần tầng full/deep scan riêng và có chính sách xử lý nợ bảo mật.

### 6.2. Tầng quét định kỳ hoặc trước release

Chạy trên commit/bản build chính xác, đánh giá toàn bộ phần mã đã được giao trong scope, bật các rule/query bổ sung theo rủi ro, cấp tài nguyên phù hợp. Lưu thời gian chạy, timeout, lỗi extraction, phần bị exclude, số cảnh báo theo rule/severity và liên kết issue.

Kết hợp kết quả từ **Semgrep** và **CodeQL** có thể tạo thêm bằng chứng ở các cấp phân tích khác nhau, nhưng cũng có finding trùng. Cần gộp theo nguyên nhân gốc và mã nguồn; không cộng số finding của hai công cụ rồi suy ra số lỗ hổng riêng biệt.

### 6.3. Khi chạy DAST để bổ sung

DAST (ví dụ **ZAP**) có thể kiểm tra phản ứng của ứng dụng thực tế ở các endpoint đã được phép thử. Khi muốn xác minh một phát hiện SAST:

1. Xác định mã nguồn, commit, source/sink và giả thuyết tác động của finding.
2. Đảm bảo staging đang chạy đúng bản build, endpoint nằm trong phạm vi có ủy quyền và có dữ liệu test an toàn.
3. Thiết kế phép thử có thể kiểm chứng kỳ vọng; ghi request/response và trạng thái ứng dụng mà không để lộ dữ liệu thật.
4. Nếu DAST không tái hiện được, xem xét thiếu quyền, dữ liệu, đường chạy hoặc điều kiện môi trường; **không tự động kết luận SAST là false positive**.
5. Khi có bằng chứng, sửa nguyên nhân trong mã, bổ sung regression test và chạy lại kỹ thuật phù hợp.

DAST là **bằng chứng bổ sung**, không phải một oracle cho toàn bộ TP/FP của SAST.

### 6.4. Phân biệt trạng thái pipeline

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| **SCAN_PASSED_NO_FINDINGS** | Công cụ chạy hợp lệ trên phạm vi quan sát, không tạo finding theo cấu hình | Lưu report và coverage; không gọi là an toàn tuyệt đối |
| **FINDINGS_REQUIRE_TRIAGE** | Có cảnh báo cần người đánh giá | Xác minh FP/TP, ưu tiên sửa và ghi trạng thái |
| **SCAN_FAILED** | Công cụ lỗi, extract lỗi hoặc query không hoàn tất | Sửa pipeline hoặc môi trường, chạy lại; không đồng nhất với “no finding” |
| **COVERAGE_INCOMPLETE** | Một phần planned scope bị bỏ qua, chưa hỗ trợ hoặc hết timeout | Ghi gap, owner, test thay thế hoặc lịch bổ sung |
| **SCAN_NOT_EXECUTED** | Bước bị skip hoặc không đủ điều kiện thực thi | Ghi lý do và thẩm quyền xử lý |

Một job báo xanh về mặt kỹ thuật vẫn có thể có **coverage gap**. Quality gate nên đọc cả **trạng thái kiểm tra, ngữ cảnh và finding**, không chỉ exit code.

## 7. Cách đánh giá SAST trên dự án một cách có căn cứ

Không cần chờ có đủ nhãn cho toàn repository mới có thể cải thiện rule. Có thể bắt đầu bằng một tập mẫu nhỏ được **người có chuyên môn kiểm tra độc lập**, vừa đủ phản ánh ngôn ngữ, framework và kiểu lỗi ưu tiên.

### 7.1. Xây tập kiểm tra có nhãn

Một quy trình thực tế:

1. Chọn các nhóm lỗi có giá trị cao theo threat model, chẳng hạn SQL injection, command injection, unsafe deserialization hoặc xử lý dữ liệu nhạy cảm.
2. Tạo/thu thập **ca dương (vulnerable)** và **ca âm (safe)** với hành vi gần nhau, trong đó ca âm có thể dùng parameterization, validation hoặc sanitizer đúng.
3. Có cả luồng trực tiếp, qua helper/wrapper, điều kiện nhánh và trường hợp dùng framework thật. Không chỉ đưa một ví dụ dễ khớp pattern.
4. Xác minh nhãn bằng code review, mô hình API/thư viện và test có kiểm soát khi cần. Ghi lại trường hợp còn bất định, không ép thành TP hoặc FP.
5. Chạy các rule/query cụ thể, gộp trùng theo quy ước, tính TP/FP/FN, precision/recall **chỉ trên tập đã nhãn đầy đủ**.
6. Ghi tài nguyên và thời gian chạy trên cùng runner, cùng commit, version, config và cache condition. Lặp lại phép đo khi đổi rule.

**Không dùng finding mà scanner tự tạo làm toàn bộ ground truth** vì như vậy không biết các lỗi bị bỏ sót. Nếu chỉ triage một mẫu cảnh báo, có thể ước lượng precision trên mẫu được chọn phù hợp, nhưng **không tính được recall toàn dự án** nếu chưa có cách tìm FN.

### 7.2. Bảng đánh giá minh họa hai cấu hình

Tập chuẩn giả lập có **30 trường hợp lỗ hổng thật** và các trường hợp an toàn đã xác minh; hai cấu hình được đánh giá trên **cùng tập và quy ước đếm**:

| Chỉ số | Cấu hình A: rule nhanh | Cấu hình B: thêm data-flow |
| --- | ---: | ---: |
| TP | 18 | 24 |
| FP | 3 | 8 |
| FN | 12 | 6 |
| Precision | 85,7% | 75,0% |
| Recall | 60,0% | 80,0% |
| Thời gian scan trên runner giả định | 35 giây | 150 giây |
| Peak memory trên runner giả định | 0,6 GiB | 2,5 GiB |

Số liệu **chỉ để minh họa**, không phải benchmark chính thức của Semgrep, CodeQL hoặc bất kỳ sản phẩm nào. Cấu hình B tìm thêm 6 TP nhưng cũng tạo thêm 5 FP và tốn nhiều tài nguyên hơn. Kết luận phù hợp không phải “A tốt hơn B” hoặc ngược lại, mà là **cấu hình cần phù hợp ngân sách CI, loại rủi ro và công triage**.

Với pull request, nhóm có thể dùng A để phản hồi sớm và lên lịch B quét sâu. Với API xử lý dữ liệu nhạy cảm, nhóm có thể yêu cầu B trước release. Bất kỳ phương án nào cũng phải ghi rõ loại lỗi/case B bắt được mà A bỏ sót.

### 7.3. Kiểm tra chất lượng rule trước khi mở rộng

Một quy tắc tốt cần đi qua vòng lặp:

~~~mermaid
flowchart LR
    A["Giả thuyết lỗ hổng và source/sink"] --> B["Rule/query SAST"]
    B --> C["Test dương + âm + tình huống framework"]
    C --> D["Đo TP, FP, FN và runtime"]
    D --> E["Review kết quả, sửa rule/model"]
    E --> C
    D --> F["Triển khai có kiểm soát vào CI"]
    F --> G["Theo dõi FP, regression và coverage"]
    G --> E
~~~

Trong review một cảnh báo cụ thể, nên hỏi:

- Đường mã này có thuộc đúng build và phạm vi đã quét không?
- Dữ liệu có thực sự không đáng tin, có thể đi tới sink không, và sanitizer/model có được áp dụng đúng?
- Việc xác minh dựa trên điều kiện thực tế hay chỉ dựa trên nhãn severity của scanner?
- Nếu cảnh báo sai, nên sửa model/rule hoặc suppress **đúng trường hợp** nào, với lý do và hạn xem lại?
- Nếu cảnh báo đúng, bản sửa có loại nguyên nhân và có test ngăn tái diễn không?

## 8. Những cách hiểu sai phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “SAST chạy hết tệp nên bao phủ 100% lỗ hổng.” | File coverage khác vulnerability coverage; còn ngôn ngữ, rule, data-flow và nghiệp vụ. |
| “Không thấy finding tức recall 100%.” | Recall đòi hỏi biết FN; không thể suy ra chỉ từ output scanner. |
| “Ít cảnh báo nghĩa là precision tốt.” | Số cảnh báo giảm có thể vì rule hẹp hơn hoặc bỏ sót nhiều hơn. Phải xác minh TP/FP và FN. |
| “Tăng rule luôn tăng độ chính xác.” | Có thể tăng recall hoặc phạm vi nhưng thêm FP và tăng chi phí. |
| “Quét data-flow luôn tìm được lỗi thực.” | Kết quả vẫn phụ thuộc mô hình source/sink/sanitizer và điều kiện thực thi. |
| “CodeQL/Semgrep luôn có một mức độ phức tạp cố định.” | Thời gian/tài nguyên phụ thuộc workload, cách cấu hình, query/rule và bước build/extraction. |
| “DAST không khai thác được nghĩa là SAST sai.” | Test runtime có thể chưa tới đường mã; cần đối chiếu build, vai trò và tiền điều kiện. |
| “False positive là rủi ro được chấp nhận.” | FP là cảnh báo không đúng theo bằng chứng; risk acceptance là quyết định đối với rủi ro có thật. |
| “Chạy scan thành công đồng nghĩa CI bảo vệ đủ.” | Phải xét coverage, lỗi extraction, exclusions, rule set và việc xử lý findings. |

## 9. Bài tập tự kiểm tra

### Bài tập A — Tính precision, recall

Một bộ test có nhãn ghi nhận scanner phát 50 cảnh báo; sau khi xác minh, 35 cảnh báo đúng, 15 cảnh báo sai. Người đánh giá độc lập còn tìm thấy 15 lỗ hổng thật không bị cảnh báo.

**Yêu cầu:** tính TP, FP, FN, precision và recall.

**Gợi ý lời giải:** TP = 35, FP = 15, FN = 15; precision = `35 / 50 = 70%`; recall = `35 / (35 + 15) = 70%`. Kết quả chỉ có ý nghĩa cho bộ test đã được gắn nhãn và đơn vị đánh giá nêu rõ.

### Bài tập B — Phần trăm tệp và độ bao phủ bảo mật

Repository có 200 tệp trong planned scope, công cụ đã phân tích 180 tệp. 20 tệp chưa quét thuộc module thanh toán vì bước build/extraction thất bại.

**Yêu cầu:** file coverage là bao nhiêu? Có thể viết “SAST bao phủ 90% lỗ hổng” không?

**Gợi ý lời giải:** file coverage = `180 / 200 = 90%`. Không thể suy ra tỷ lệ lỗ hổng được bao phủ; module thanh toán có thể có rủi ro cao dù chiếm ít tệp. Cần đánh dấu coverage incomplete, sửa extraction và đánh giá kiểm thử thay thế nếu cần.

### Bài tập C — Thời gian chạy so với số cảnh báo

Cấu hình X chạy 30 giây, báo 10 finding. Cấu hình Y chạy 3 phút, báo 25 finding. Chưa xác minh finding, chưa biết case nào bị bỏ sót.

**Yêu cầu:** có đủ bằng chứng để nói Y “chính xác hơn” hay không?

**Gợi ý:** chưa. Cần gắn nhãn và gộp trùng, tính precision/recall trên tập có ground truth, xem loại rule, coverage, TP/FP/FN và chi phí triage. 25 finding chỉ là số lượng đầu ra.

### Bài tập D — Chọn mức quét cho CI/CD

Một đội có pull request liên tục, mỗi PR chỉ cho phép tối đa 2 phút SAST; ngoài giờ làm có runner mạnh và thời gian quét dài. Hệ thống có API nhạy cảm và các đường dữ liệu qua nhiều helper.

**Yêu cầu:** đề xuất cấu hình quét và cách lưu giới hạn.

**Gợi ý:** chạy rule ưu tiên/độ tin cậy cao ở PR để phản hồi nhanh; chạy full/deep scan định kỳ hoặc trước release trên commit chính xác, bổ sung data-flow liên thủ tục nếu phù hợp. Lưu metric thời gian, module/rule coverage, timeout, exclusions; dùng DAST/thủ công xác minh rủi ro runtime, quản lý findings tồn đọng.

### Bài tập E — Triage cảnh báo SQL injection

SAST cảnh báo lời gọi SQL nhận giá trị từ người dùng. Người phát triển nói “nó đã được kiểm tra bằng regex” và muốn suppress. Một API khác dùng prepared statement đúng ngữ nghĩa nhưng cũng bị cảnh báo.

**Yêu cầu:** cách xác minh hai trường hợp khác nhau?

**Gợi ý:** với regex, phải xét ràng buộc đầy đủ theo ngữ cảnh, cách giá trị đi vào cú pháp SQL và các đường gọi; không tự mặc định regex là sanitizer an toàn. Với prepared statement, xác minh driver thực sự bind giá trị tách khỏi cú pháp SQL, sau đó cân nhắc FP có bằng chứng và điều chỉnh rule/suppression hẹp. Thêm test dương và âm để tránh tái phát FP/FN.

## 10. Checklist trước khi tin vào kết quả SAST

- [ ] Báo cáo gắn với đúng repository, commit/build và thời điểm.
- [ ] Danh sách ngôn ngữ, module, tệp và exclusions được ghi đầy đủ.
- [ ] Bước parse/build/extraction thành công cho mọi phần planned scope hoặc có ghi coverage gap.
- [ ] Rule/query set, version, mức phân tích và những loại lỗ hổng được kiểm tra được xác định.
- [ ] Có bằng chứng về những đường dữ liệu hoặc framework chưa được mô hình hóa nếu chúng ảnh hưởng đáng kể.
- [ ] Finding được gộp trùng và xác minh theo TP/FP/needs investigation; không coi severity là sự thật hiển nhiên.
- [ ] Precision/recall chỉ được công bố khi đã định nghĩa ground truth và đơn vị đếm.
- [ ] Scan time, peak memory, timeout, lỗi, chi phí triage và thay đổi chất lượng được theo dõi khi đổi rule.
- [ ] “Không có finding”, “scan lỗi”, “chưa chạy” và “coverage không đầy đủ” được báo cáo khác nhau.
- [ ] Có lịch full/deep scan hoặc kiểm tra bù khi PR chỉ quét phần thay đổi.
- [ ] Phần lỗ hổng nghiệp vụ/runtime cần bổ sung DAST hoặc kiểm thử thủ công có phạm vi được phép.
- [ ] Bằng chứng, suppression và quyết định về rủi ro có owner, lý do và thời điểm xem lại.

## Ghi nhớ

**Độ chính xác của cảnh báo, độ bao phủ phân tích và chi phí tính toán là ba chiều khác nhau nhưng tác động lẫn nhau.** Precision trả lời “trong các cảnh báo, có bao nhiêu cảnh báo đúng”; recall trả lời “trong các lỗ hổng thật thuộc tập kiểm chứng, tìm được bao nhiêu”. Coverage phải xét phạm vi mã, ngôn ngữ, rule, data-flow và những gì công cụ thật sự phân tích; không thể suy ra từ mỗi số lượng tệp. Chi phí gồm thời gian parse/extract, phân tích, tài nguyên runner và công xác minh của con người. Khi sử dụng Semgrep, CodeQL cùng ZAP trong CI/CD, hãy đo và công bố **kết quả, giới hạn và phần chưa kiểm tra**, rồi chọn mức quét theo rủi ro thay vì tối ưu một chỉ số đơn lẻ.
