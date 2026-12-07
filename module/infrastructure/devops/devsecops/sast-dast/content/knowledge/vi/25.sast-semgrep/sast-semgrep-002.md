# Chạy quét đầu tiên và đọc vị trí cảnh báo

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Trình bày Semgrep nằm ở đâu trong quy trình **SAST** của module **DEVSECOPS_SAST_DAST** và phân biệt kết quả của nó với phép kiểm thử **DAST** trên ứng dụng đang chạy.
- Chuẩn bị một thư mục mã Java mẫu, một **rule Semgrep cục bộ** và chạy phép quét đầu tiên trong phạm vi được phép.
- Đọc đúng **rule ID, mức cảnh báo, thông điệp, đường dẫn, dòng và cột bắt đầu/kết thúc** từ terminal, JSON và SARIF khi công cụ hỗ trợ.
- Mở đúng phiên bản file được quét, đối chiếu vùng code bị đánh dấu và hiểu giới hạn của **pattern match** trước khi kết luận có lỗ hổng.
- Phân biệt **phát hiện đúng mẫu**, **lỗ hổng đã xác minh**, **false positive** và **false negative**; không biến kết quả không có cảnh báo thành cam kết “ứng dụng an toàn”.
- Xác định nguyên nhân phổ biến khi quét không có kết quả: sai đường dẫn, rule không khớp, file bị exclude, sai ngôn ngữ, output lỗi hoặc scan chưa hoàn tất.
- Ghi lại bằng chứng một cách an toàn, phân công triage và sử dụng kết quả đầu tiên để thiết kế phản hồi trong pull request/CI mà không chặn nhầm vì cảnh báo chưa được review.

## 1. Semgrep làm gì trong bài toán SAST và DAST?

Trong **DEVSECOPS_SAST_DAST**, mục tiêu là biết **chọn kỹ thuật phù hợp** để phát hiện và kiểm chứng vấn đề bảo mật trong mã nguồn hoặc ứng dụng đang chạy. Hai nhóm kỹ thuật bổ trợ nhau:

| Đặc tính | SAST với Semgrep | SAST với CodeQL | DAST với OWASP ZAP |
|---|---|---|---|
| Đối tượng chính | Mã nguồn/cấu trúc cú pháp, rule và luồng dữ liệu theo khả năng được cấu hình | Cơ sở dữ liệu mã và các truy vấn phân tích cú pháp/luồng | HTTP/API và hành vi của ứng dụng đang chạy |
| Cần server đang chạy? | **Không**, cho lần quét source cục bộ thông thường | **Không** cần ứng dụng chạy, nhưng có thể cần build/trích xuất source | **Có**, hoặc một đích HTTP/API chạy trong phạm vi được phép |
| Kết quả thường thấy | Rule, file, dòng, cột, message, metadata | Rule/query, file/line, có thể có dataflow | Endpoint, request/response, alert và bằng chứng runtime |
| Ví dụ | Lời gọi API nguy hiểm, cấu hình sai, ghi log dữ liệu | Đường request input đi tới SQL sink | Response thiếu header, lỗi phân quyền theo đối tượng khi có ca test phù hợp |
| Giới hạn | Rule khớp không tự chứng minh exploitability; có thể bỏ sót đường phức tạp | Mô hình chưa hiểu mọi framework/business rule | Không đọc mọi code path; không tự hiểu toàn bộ logic quyền/tenant |

Semgrep có thể được sử dụng để kiểm tra các mẫu cụ thể trong Java/Spring, JavaScript, Python, YAML và nhiều ngôn ngữ khác tùy parser/rule được hỗ trợ. **Một kết quả SAST là giả thuyết có vị trí cần review**, không mặc định là lỗ hổng đã được khai thác.

### 1.1. Vì sao học bằng một rule nhỏ trước?

Nếu lần chạy đầu tiên dùng ngay một bộ quy tắc bảo mật lớn, người mới dễ gặp hàng chục cảnh báo nhưng chưa hiểu:

- Semgrep đọc những file nào?
- Rule nào tạo alert?
- Cột và dòng trong kết quả tham chiếu phiên bản source nào?
- Công cụ chỉ tìm cú pháp hay theo dõi dữ liệu từ source tới sink?
- Một alert xuất hiện lại nhiều lần có phải là nhiều lỗ hổng?
- Một kết quả không thấy alert là do code an toàn hay rule không chạy?

Vì vậy bài thực hành bắt đầu bằng **một pattern đơn giản, có kết quả dự đoán được**, sau đó mới mở rộng sang tình huống bảo mật thực tế và CI.

### 1.2. Hệ thống quét tối giản

~~~mermaid
flowchart LR
    A[File Java/YAML trong repo lab] --> C[Semgrep scan]
    B[Rule YAML cục bộ] --> C
    C --> D[Terminal findings]
    C --> E[JSON/SARIF nếu xuất]
    D --> F[Đọc file, dòng, rule và giả thuyết]
    E --> F
    F --> G[Kiểm chứng, false positive hay issue cần sửa]
    G --> H[PR review / issue / CI gate theo policy]
~~~

Phép quét đầu tiên trong bài này chỉ làm việc với **mã mẫu do người học sở hữu**. Không dùng scanner để quét hệ thống, repository hoặc dữ liệu của bên khác khi chưa có quyền; không đưa dữ liệu thật, token hay mật khẩu vào ví dụ.

## 2. Chuẩn bị môi trường và phạm vi quét

### 2.1. Điều kiện trước khi bắt đầu

Một môi trường học tập nên có:

1. Terminal Bash/PowerShell, quyền đọc thư mục mã mẫu và quyền ghi báo cáo vào nơi đã chọn.
2. **Semgrep CLI** được cài bằng phương pháp được tổ chức chấp thuận; chọn và ghi lại phiên bản, tránh tự động nâng tool giữa các lần so sánh.
3. Một editor có hiển thị **line numbers** và khả năng mở file bằng đường dẫn.
4. Một thư mục lab riêng, không chứa secrets hoặc dữ liệu khách hàng; rule local để không phụ thuộc registry trong lần chạy đầu.
5. Nếu cần xuất/đọc JSON: có thể dùng editor hoặc công cụ như jq; jq **không bắt buộc** để chạy Semgrep.

Kiểm tra CLI trước:

~~~bash
semgrep --version
semgrep scan --help
~~~

**Lưu ý phiên bản:** Tên tùy chọn CLI, định dạng message và khả năng xuất báo cáo có thể thay đổi theo phiên bản. Hãy đối chiếu trợ giúp của bản Semgrep đã được pin trước khi sử dụng script trong CI. Bài này trình bày **các lệnh thực hành minh họa**, không khẳng định chúng đã được chạy trên máy người học.

Nếu lệnh không tồn tại, kiểm tra trước việc cài đặt, đường dẫn executable và Python/package environment theo quy định tổ chức. Không cần cài một bản CLI không kiểm chứng từ đường dẫn bất kỳ chỉ để hoàn thành bài.

### 2.2. Thư mục lab được giả định

Tạo **trong workspace thử nghiệm của chính bạn** cấu trúc:

~~~text
semgrep-first-scan/
├── demo/
│   └── HelloService.java
└── rules/
    └── first-scan.yml
~~~

Trong tài liệu, các đường dẫn tương đối giả định terminal đang đứng tại thư mục **semgrep-first-scan**. Khi chạy ở CI, đổi đường dẫn theo checkout root thật; đừng chép kết quả của một repository khác rồi dùng để kết luận cho repository hiện tại.

### 2.3. File Java để có một finding dự đoán được

Nội dung file **demo/HelloService.java**:

~~~java
package training;

public final class HelloService {
    public void greet(String userInput) {
        String greeting = "Hello, " + userInput;
        System.out.println(greeting);
    }
}
~~~

Điểm cần nhớ:

- Dòng **6** có lời gọi **System.out.println(greeting)**.
- Đây là **fixture đào tạo**, không có chức năng mạng và không chứa secret.
- Việc in ra console **không tự đồng nghĩa một lỗ hổng**; tổ chức có thể cấm ghi thông tin nhạy cảm hoặc dùng console thay logger chuẩn, nhưng cần xem chính sách logging và dữ liệu thực.
- Ta cố ý dùng một mẫu dễ nhận diện để tập trung vào **đọc location** và **diễn giải rule**, thay vì tranh luận về khả năng khai thác.

### 2.4. File rule Semgrep đầu tiên

Nội dung **rules/first-scan.yml**:

~~~yaml
rules:
  - id: training.java.review-console-output
    languages:
      - java
    severity: WARNING
    message: >-
      Rà soát dữ liệu được ghi ra console;
      pattern này chưa chứng minh có rò rỉ thông tin nhạy cảm.
    pattern: System.out.println($VALUE);
~~~

Giải thích các thành phần:

| Field | Vai trò | Giá trị trong ví dụ |
|---|---|---|
| rules | Danh sách một hoặc nhiều rule | Một rule dùng cho bài đầu |
| id | Định danh rule trong kết quả | training.java.review-console-output |
| languages | Ngôn ngữ mà parser/rule áp dụng | java |
| severity | Nhãn mức cảnh báo của rule | WARNING |
| message | Lời nhắc để reviewer biết điều gì cần kiểm tra | Chưa chứng minh rò dữ liệu |
| pattern | Biểu thức AST/cú pháp cần khớp | Lời gọi System.out.println với một đối số |
| $VALUE | Metavariable khớp biểu thức tại vị trí đó | greeting trong Java fixture |

Rule này **không phải rule bảo mật dùng production**. Nó không phân tích dữ liệu nào được ghi, không kiểm tra masking, không nói lời gọi đó reachable từ request hay không. Mục tiêu duy nhất là tạo một kết quả có vị trí rõ để người học luyện đọc.

### 2.5. Hai loại dữ liệu đầu vào không được trộn

~~~text
Source file: demo/HelloService.java
    └─ dữ liệu được Semgrep phân tích

Rule file: rules/first-scan.yml
    └─ xác định mẫu, ID, message và severity
~~~

Nếu bạn sửa **rule** để không còn khớp, kết quả có thể biến mất dù source code không đổi. Nếu bạn sửa **source** nhưng quét nhầm một folder, kết quả cũng biến mất. Vì thế cần lưu cả **rule version/config và code revision** khi so sánh những lần quét.

## 3. Chạy phép quét đầu tiên

### 3.1. Lệnh đơn giản nhất với rule local

Tại root của thư mục lab:

~~~bash
semgrep scan --config rules/first-scan.yml demo/
~~~

Diễn giải:

- **semgrep scan**: chạy quét cục bộ với CLI.
- **--config rules/first-scan.yml**: chỉ định rule file đang kiểm thử.
- **demo/**: phạm vi source được quét trong ví dụ.
- Semgrep sẽ phân tích mã bằng rule Java ở trên, không gửi request tới ứng dụng.

Với fixture và rule đúng như tài liệu, kỳ vọng có **một cảnh báo tại demo/HelloService.java, dòng 6**. Format terminal thực tế phụ thuộc phiên bản, màu, cách CLI render message và rule config.

### 3.2. Ví dụ terminal output giản lược

~~~text
Scanning demo/ with rules/first-scan.yml

demo/HelloService.java
  rule: training.java.review-console-output
  line: 6
  code: System.out.println(greeting);
  severity: WARNING
  message: Rà soát dữ liệu được ghi ra console ...

Illustrative summary: 1 finding
~~~

**Đây là output mô phỏng để học cách đọc**, không phải stdout nguyên văn của một phiên bản Semgrep. Cách xác minh thực tế là chạy lệnh trên fixture của bạn rồi đối chiếu **rule ID, file, line và đoạn code**.

### 3.3. Nếu lệnh không cho kết quả như dự kiến

Đừng vội kết luận chương trình không có lỗi. Kiểm tra tuần tự:

1. Terminal đang đứng đúng root của workspace mẫu.
2. Hai file có tên/đuôi chính xác: **HelloService.java** và **first-scan.yml**.
3. Semgrep CLI khởi động được, cú pháp rule parse được.
4. File nằm trong **demo/**, không ở folder khác.
5. Dòng Java vẫn là **System.out.println(greeting)**, chưa bị sửa.
6. Rule dùng **languages: java** và đúng tên phương thức.
7. Không có exclude hoặc cấu hình ẩn nào làm file không được quét.
8. Tool thực sự hoàn tất, không timeout/crash/scan partial.

Khi điều tra, nên ghi **command, version, rule path, target path và error message** (đã che dữ liệu nhạy cảm) thay vì chỉ chụp màn hình với số lượng alert.

### 3.4. Không nhầm exit code và số finding

Chế độ CLI có thể sử dụng exit code khác nhau tùy cờ và phiên bản. Có chế độ trả thành công về mặt kỹ thuật dù tìm thấy findings; có tùy chọn/chế độ làm job trả khác 0 theo chính sách cảnh báo. Bởi vậy:

~~~text
Process succeeded             ≠ không có finding
Process failed                ≠ chắc chắn có lỗ hổng
Report contains 0 results     ≠ toàn bộ ứng dụng an toàn
File output exists            ≠ mọi source file đã được scan
~~~

Với lần quét đầu tiên, ưu tiên **xác nhận rule chạy và đọc kết quả**. Khi đưa vào CI, phải tách **scan health failure** khỏi **security policy gate**; không đặt quy tắc “exit code khác 0 = phát hiện lỗ hổng” khi chưa kiểm chứng CLI.

## 4. Đọc vị trí cảnh báo trong terminal và editor

### 4.1. Một finding trả lời được những câu hỏi gì?

Khi có cảnh báo, hãy đọc theo trật tự:

1. **Rule ID:** Quy tắc nào được áp dụng và giả thuyết nó đang kiểm tra là gì?
2. **File path:** Đường dẫn tương đối tới source root nào?
3. **Start line/column:** Điểm bắt đầu của đoạn code mà rule khớp là đâu?
4. **End line/column:** Vùng match kéo dài tới đâu? Có thể gồm nhiều dòng.
5. **Message/severity:** Lời giải thích và nhãn của rule; chưa phải priority đã triage.
6. **Code context:** Giá trị đến từ đâu, chạy trong phương thức nào, có được bảo vệ bởi guard, sanitizer hay policy khác không?
7. **Revision/scan ID:** File đang mở có phải chính file đã quét không?

Với ví dụ mẫu:

~~~text
finding
  check_id: training.java.review-console-output
  path: demo/HelloService.java
  start: line 6, column ở vị trí lời gọi System.out.println
  message: Rà soát dữ liệu được ghi ra console...
  severity: WARNING
~~~

Bạn mở **demo/HelloService.java**, bật số dòng, tới dòng **6**, rồi đọc **phương thức greet** và tham số **userInput**. Việc chỉ xem một dòng bị đánh dấu mà không đọc context dễ dẫn đến kết luận sai.

### 4.2. Sơ đồ đường đi từ cảnh báo về code

~~~mermaid
flowchart LR
    A[Terminal/JSON: file + start line] --> B[Repository root đã quét]
    B --> C[demo/HelloService.java]
    C --> D[Dòng 6: System.out.println]
    D --> E[Đọc biến greeting và nguồn userInput]
    E --> F[Đối chiếu logging policy và tính nhạy cảm]
    F --> G[Review / fix / false positive có lý do]
~~~

**Một dòng được gắn cảnh báo không luôn là dòng tạo ra rủi ro.** Với rule phân tích luồng, vị trí chính có thể ở sink và các bước nguồn/propagation nằm ở file khác. Semgrep rule đơn giản trong bài chỉ có **một pattern match**, chưa có dataflow.

### 4.3. Column không phải số thứ tự ký tự hiển thị trong mọi editor

Khi đối chiếu cột:

- Semgrep thường hiển thị start/end positions từ parser và output format.
- Editor có thể đếm cột khác khi có **tab, ký tự Unicode hoặc source được chuyển đổi**.
- Nhiều định dạng báo cáo sử dụng vị trí bắt đầu/kết thúc trên một vùng source.
- Một rule khớp biểu thức nhiều dòng sẽ có **start line** và **end line** khác nhau.

Nếu cột không khớp tuyệt đối do tab/encoding, ưu tiên đối chiếu **file, revision, dòng và AST match**. Không tự dịch vị trí trong SARIF hoặc sửa số dòng để “khớp mắt nhìn” nếu chưa kiểm chứng.

### 4.4. Khi cùng một dòng có nhiều cảnh báo

Một dòng Java có thể đồng thời:

- Ghi log dữ liệu;
- Ghép chuỗi SQL;
- Gọi API có nguy cơ;
- Vi phạm một quy tắc style liên quan bảo mật.

**File + line không phải issue ID duy nhất.** Cần giữ rule ID, ngữ nghĩa finding, thông tin context và khi có thì source-to-sink flow. Không gộp hai cảnh báo thành một lỗ hổng chỉ vì chúng cùng dòng.

### 4.5. Trường hợp file đã thay đổi sau scan

~~~text
Scan revision c100: HelloService.java:6
Developer thêm 12 dòng: HelloService.java:18
PR checkout hiện tại: c101
~~~

Nếu báo cáo từ c100 được mở trong source c101, cảnh báo có thể trỏ sai chỗ. Khi triage một finding của PR hoặc baseline, phải biết **commit SHA, tool/rule version và source root**. Đặc biệt với báo cáo SARIF được đưa lên code review, annotation có thể không hiện đúng diff khi file bị đổi tên, dịch dòng hoặc bản quét không khớp commit.

## 5. Xuất JSON để đọc kết quả có cấu trúc

### 5.1. Lệnh xuất báo cáo

Tại root của lab:

~~~bash
semgrep scan --config rules/first-scan.yml \
  --json --output semgrep-results.json demo/
~~~

Tệp **semgrep-results.json** chứa kết quả ở định dạng máy đọc được nếu lần quét hoàn tất và xuất thành công. Nó có thể chứa cả metadata về lỗi quét, thống kê hoặc những field phụ thuộc phiên bản. Không chỉ kiểm tra tệp có tồn tại; cần xác nhận command exit status và nội dung hợp lệ.

**PowerShell:** Những ví dụ nhiều dòng ở trên viết theo **Bash** (dấu backslash nối dòng). Trên Windows PowerShell, dùng một dòng lệnh:

~~~powershell
semgrep scan --config rules/first-scan.yml --json --output semgrep-results.json demo/
~~~

Các đường dẫn dùng dấu gạch chéo thuận có thể áp dụng trong nhiều CLI cross-platform; nếu cấu hình terminal của bạn xử lý khác, dùng đường dẫn tương ứng và xác minh file thực tế. Lệnh chỉ viết file báo cáo vào workspace lab; **không** nên ghi đè artifact quan trọng của lần scan trước khi còn cần triage.

### 5.2. Ví dụ JSON giản lược

~~~json
{
  "results": [
    {
      "check_id": "training.java.review-console-output",
      "path": "demo/HelloService.java",
      "start": {
        "line": 6,
        "col": 9
      },
      "end": {
        "line": 6,
        "col": 37
      },
      "extra": {
        "message": "Rà soát dữ liệu được ghi ra console; pattern này chưa chứng minh có rò rỉ thông tin nhạy cảm.",
        "severity": "WARNING"
      }
    }
  ]
}
~~~

**Đây là JSON minh họa đã rút gọn**, không phải bản xuất nguyên gốc của một Semgrep version cụ thể; cột end và các key bổ sung phải lấy từ output thật. Không dùng bản ví dụ để thay thế kết quả scan thực tế hoặc khẳng định CLI đã chạy trên thiết bị.

| Đường dẫn JSON | Cách hiểu |
|---|---|
| results | Mảng các kết quả được báo cáo |
| results[].check_id | ID rule nguồn |
| results[].path | Đường dẫn file theo cách exporter xuất |
| results[].start.line / .col | Vị trí bắt đầu |
| results[].end.line / .col | Vị trí kết thúc |
| results[].extra.message | Lời giải thích của rule |
| results[].extra.severity | Mức thông báo nguồn |

Semgrep có thể đưa vào thêm các trường, như metadata, snippets hoặc thông tin khác tùy loại scan. Cần dựa trên **file thật**, không giả định mọi trường tùy chọn đều luôn tồn tại.

### 5.3. Đọc nhanh với jq nếu đã cài

~~~bash
# Chạy trên báo cáo của chính lab. jq chỉ đọc và in dữ liệu.
jq -r '
  .results[]
  | [
      .check_id,
      .path,
      (.start.line | tostring),
      (.start.col | tostring),
      (.extra.severity // "UNKNOWN"),
      (.extra.message // "")
    ]
  | @tsv
' semgrep-results.json
~~~

Lệnh trên hữu ích để in một bảng **rule | file | line | col | severity | message**. Nhưng message hoặc code snippet trong báo cáo thật có thể chứa dữ liệu nhạy cảm từ source; **không in nguyên bản vào log CI công khai** nếu chưa kiểm tra quyền và chính sách che dữ liệu.

Nếu không có jq, mở JSON trong editor rồi tìm **"results"**, **"check_id"** hoặc **"path"**. Với dữ liệu dài, đừng dò thủ công từng finding mà nên dùng parser và bảo toàn bản gốc.

### 5.4. Phân biệt các kiểu “không có kết quả”

| Trường hợp | Điều biết được | Điều chưa biết |
|---|---|---|
| results là mảng rỗng, scan đầy đủ | Rule đã áp dụng và không match trong scope quét | Những rule khác, ngôn ngữ khác và runtime behavior |
| results rỗng nhưng rule không nạp | Không có tín hiệu từ rule mong đợi | Mã có vi phạm mẫu đó không |
| File JSON không được tạo | Xuất báo cáo thất bại hoặc job không chạy | Số findings thực |
| Báo cáo có errors, scan partial | Chỉ một phần mã có thể đã được xét | Những phần thiếu coverage |
| Chỉ quét demo/ trong repo lớn | Scope giới hạn vào demo/ | Toàn bộ phần ngoài demo/ |
| Report cũ của commit khác | Kết quả thuộc revision cũ | Trạng thái code hiện tại |

**Không gán kết quả UNKNOWN thành 0.** Một pipeline cho phép scanner fail mà vẫn báo “no findings” sẽ tạo cảm giác an toàn giả.

## 6. Xuất SARIF và hiểu giới hạn khi gắn cảnh báo vào pull request

### 6.1. Khi nào dùng SARIF?

**SARIF 2.1.0** là một định dạng trao đổi kết quả phân tích tĩnh. Nó hữu ích khi nền tảng code scanning/CI có thể nhập báo cáo và hiển thị finding ở source location. Với Semgrep, kiểm tra trợ giúp của **CLI được pin** trước khi xuất SARIF:

~~~bash
semgrep scan --config rules/first-scan.yml \
  --sarif --output semgrep-results.sarif demo/
~~~

**PowerShell, cùng ý nghĩa trên một dòng:**

~~~powershell
semgrep scan --config rules/first-scan.yml --sarif --output semgrep-results.sarif demo/
~~~

Không giả định mọi nền tảng tự hiển thị inline comment ngay sau khi có file SARIF. Consumer có thể yêu cầu **upload phù hợp với quyền, repository, commit, category, path mapping và giới hạn sản phẩm**.

### 6.2. Những trường SARIF thường cần đọc

~~~text
version
runs[]
  tool.driver.name
  tool.driver.rules[]
  results[]
    ruleId
    level
    message.text
    locations[].physicalLocation.artifactLocation.uri
    locations[].physicalLocation.region.startLine
    locations[].physicalLocation.region.startColumn
    codeFlows[] khi producer hỗ trợ
    fingerprints / partialFingerprints khi có
~~~

Semgrep JSON và SARIF có **cấu trúc khác nhau**. Đặc biệt:

| Nội dung | Semgrep JSON (thường gặp) | SARIF 2.1.0 |
|---|---|---|
| Rule ID | results[].check_id | runs[].results[].ruleId |
| File path | results[].path | artifactLocation.uri |
| Dòng bắt đầu | results[].start.line | region.startLine |
| Cột bắt đầu | results[].start.col | region.startColumn |
| Message | results[].extra.message | result.message.text hoặc dạng message được schema cho phép |
| Mức | extra.severity | result.level hoặc metadata rule; không có mapping severity nghiệp vụ phổ quát |

**Đừng sửa location hoặc severity khi chuyển đổi chỉ để báo cáo “trông hợp lý”.** Nếu producer không có codeFlow, không tự bịa đường dữ liệu. Nếu consumer không map được file, cần sửa root/commit/path ở nguồn hoặc dùng summary thay vì gắn một dòng sai.

### 6.3. Ví dụ đọc một vùng vị trí SARIF

~~~json
{
  "ruleId": "training.java.review-console-output",
  "level": "warning",
  "message": {
    "text": "Rà soát dữ liệu được ghi ra console."
  },
  "locations": [
    {
      "physicalLocation": {
        "artifactLocation": {
          "uri": "demo/HelloService.java"
        },
        "region": {
          "startLine": 6,
          "startColumn": 9
        }
      }
    }
  ]
}
~~~

**Đây chỉ là một phần result minh họa**, không phải một file SARIF đầy đủ; một file SARIF hợp lệ còn có **version, runs, tool** cùng các cấu trúc theo schema. Giá trị level **warning** không tự bằng mức HIGH/CRITICAL của hệ thống quản trị rủi ro.

### 6.4. Vị trí cảnh báo có nằm trong diff không?

Trong PR, cần tách:

1. **Source location của finding:** đoạn code Semgrep/CodeQL nhận diện.
2. **Dòng thay đổi trong diff:** đoạn code developer vừa thêm/xóa/sửa.
3. **Mối liên quan nghiệp vụ:** code mới có mở đường gọi vào sink cũ hay đổi kiểm soát quyền không?

Một finding có thể liên quan mạnh tới PR dù primary location ở **file không đổi**, đặc biệt với rule hỗ trợ dataflow. Nếu nền tảng không cho comment ở dòng đó, nên để trong **PR summary hoặc code scanning alert có link**, không sửa vị trí gốc.

### 6.5. Lưu nguồn gốc để tránh double-count

Một finding cần ít nhất:

~~~text
repository + source revision + tool/version + ruleset/config
+ rule ID + file/location + scan run ID
+ triage status + owner + evidence reference nếu có
~~~

Không dùng file + line làm ID duy nhất qua các lần quét: thêm một dòng ở đầu file hoặc đổi tên file sẽ làm location thay đổi. Khi so nhiều scan, cần fingerprint/identity tương thích và bước review khi ngữ nghĩa vấn đề thay đổi.

## 7. Từ vị trí match tới quyết định triage

### 7.1. Quy trình kiểm tra một finding

Với cảnh báo của Semgrep, đừng chỉ đánh giá một dòng bị tô màu. Dùng quy trình:

~~~mermaid
flowchart TD
    A[Semgrep báo rule + file + vùng mã] --> B[Kiểm tra scan run, rule và revision]
    B --> C[Đọc code tại start/end và các caller]
    C --> D{Rule tìm cú pháp hay theo luồng?}
    D -->|Pattern| E[Kiểm tra liệu pattern có thực sự nguy hiểm ở ngữ cảnh này]
    D -->|Dataflow| F[Kiểm tra source, propagation, sink, guard/sanitizer]
    E --> G[Đánh giá reachability, dữ liệu và policy]
    F --> G
    G --> H{Bằng chứng đủ cho kết luận?}
    H -->|Có| I[Confirmed issue hoặc false positive có lý do]
    H -->|Chưa| J[NEEDS_REVIEW / INCONCLUSIVE + câu hỏi còn thiếu]
    I --> K[Owner + fix/test hoặc suppression có kiểm soát]
~~~

### 7.2. Bảng những điều cần chứng minh

| Câu hỏi | Với rule console-output của lab | Với rule nghi injection thật |
|---|---|---|
| Rule nhận diện mẫu gì? | Lời gọi System.out.println | Việc ghép input vào SQL/shell sink |
| Input đến từ đâu? | greet(userInput), rồi greeting | Request/header/body/database/env? |
| Tại sao dữ liệu có thể nguy hiểm? | Nếu chứa secret/PII và log bị truy cập trái quyền | Nếu input ảnh hưởng cú pháp hoặc command |
| Có biện pháp bảo vệ? | Redaction, logging policy, kiểm soát log | Parameter binding, allowlist, sanitizer đúng ngữ cảnh |
| Có đường thực thi? | Ai có thể gọi greet? | Endpoint/feature flag/guard nào dẫn tới sink? |
| Bằng chứng nào đủ? | Policy logging + loại dữ liệu thực + đường log | Review flow, test cô lập phù hợp, không chỉ pattern |
| Hành động tiếp theo? | Dùng logger/policy hoặc ghi lý do không vi phạm | Sửa code, regression test, đánh giá ảnh hưởng |

**Rule ID nói “tool thấy gì”; issue đã xác nhận nói “vấn đề bảo mật nào thực sự tồn tại”.** Không đồng nhất hai câu hỏi.

### 7.3. Ba kết luận khác nhau với cùng cảnh báo

Rule **training.java.review-console-output** đã khớp đúng dòng 6. Nhưng sau review:

**Trường hợp A — Có nguy cơ cần xử lý:** Một phiên bản thật của greet được dùng với thông tin định danh nhạy cảm, log được gửi đến nơi mà vai trò không phù hợp có thể đọc. Cần xem logging policy, data classification, quyền truy cập, masking và sửa.

**Trường hợp B — Pattern đúng, giả thuyết rò dữ liệu sai:** Mã chỉ in một chuỗi công khai cố định trong môi trường demo, không có dữ liệu cần bảo vệ. Rule vẫn phát hiện đúng lời gọi; nếu mục tiêu của rule là “rà soát console output”, kết quả là một **review task đúng** nhưng có thể không thành security vulnerability. Ghi lý do, tránh gọi nhầm tool sai.

**Trường hợp C — Không đủ thông tin:** Chưa biết nguồn userInput, quy định logging và quyền truy cập log. Đặt **NEEDS_REVIEW**, không tự chốt HIGH hoặc FALSE_POSITIVE.

Tình huống tương tự áp dụng khi một rule tìm **lời gọi ProcessBuilder, SQL concatenation, deserialization**: việc xuất hiện API nhạy cảm không tự chứng minh input đến từ actor trái quyền hoặc có khả năng khai thác.

### 7.4. Cảnh báo sai: phải nói sai phần nào

Một finding có thể bị đánh giá false positive vì:

- Rule định nghĩa quá rộng so với policy thực tế;
- Công cụ không nhận ra một sanitizer hoặc validation đã được áp dụng;
- Dữ liệu đến từ enum hoặc constant do server kiểm soát, không phải input attacker;
- Đường code unreachable trong bản build/môi trường đang xét;
- Đối tượng kiểm tra thuộc generated/test fixture đã được loại trừ đúng chính sách.

Tuy nhiên, cần phân biệt:

1. **Match sai cú pháp:** Rule được cho là tìm method A nhưng thực tế match method B.
2. **Match đúng, cảnh báo an ninh sai:** Code có mẫu cần review nhưng không có rủi ro mà message giả định.
3. **Lỗ hổng có thật nhưng rủi ro thấp hơn dự đoán:** Không phải false positive; là **risk assessment**.
4. **Không kiểm tra được:** Không phải false positive; là **INCONCLUSIVE**.

Lưu bằng chứng: **rule version, commit, đường gọi, kiểm soát đúng ngữ cảnh, người review, phạm vi quyết định**. Không suppress tất cả cảnh báo mang cùng rule ID khi chưa chứng minh mọi lần match tương đương.

### 7.5. Cảnh báo âm tính giả: không match dù lỗi tồn tại

Rule ví dụ chỉ match cách viết **System.out.println($VALUE)**. Nó có thể không báo những trường hợp:

~~~java
// Những dạng log khác có thể cần rule/policy khác.
logger.info("User input: {}", userInput);
System.err.println(userInput);
auditSink.write(userInput);
~~~

Không có cảnh báo từ rule đơn giản này **không chứng minh** không có nguy cơ lộ thông tin qua log. Trong bảo mật thực tế, cách xử lý input có thể đi qua helper, facade, reflection hoặc framework mà một pattern không bao phủ.

**False negative** là một lý do để kết hợp rule, test, review và khi có thể cả quan sát runtime. Đừng cố điều chỉnh một rule để phát hiện mọi lỗi của toàn bộ ứng dụng.

### 7.6. Severity của công cụ không tự là priority của đội

Giả sử Semgrep báo WARNING. Khi triage cần xem:

| Trục | Ví dụ cần đánh giá |
|---|---|
| Độ chắc chắn | Chỉ pattern hay có flow/source-to-sink được review? |
| Tác động | Lộ PII, thay đổi dữ liệu, thực thi ngoài ý muốn, chỉ style? |
| Khả năng tiếp cận | API public, cần auth, admin-only, code không được gọi? |
| Tài sản | Service nhạy cảm hay fixture nội bộ? |
| Môi trường | Code PR, staging, production build nào? |
| Biện pháp bảo vệ | Validation/guard/masking/parameter binding có đủ? |
| Phạm vi ảnh hưởng | Một call site hay nhiều service/gateway? |

Một WARNING có thể chỉ là review-only và không chặn PR; một vấn đề có impact cao đã xác nhận dù nhãn scanner thấp vẫn cần được ưu tiên theo chính sách. Đây là lý do nên **tách severity nguồn, confidence và priority của triage**.

## 8. Ví dụ bảo mật tiếp theo: đọc một cảnh báo liên quan SQL ở Spring

### 8.1. Code chứa một đường dữ liệu đáng kiểm tra

Giả sử trong ứng dụng Java/Spring tồn tại:

~~~java
@RestController
class ReportController {
    private final ReportRepository repository;

    @GetMapping("/api/reports/search")
    List<Report> search(@RequestParam String title) {
        return repository.searchByTitle(title);
    }
}
~~~

Và repository:

~~~java
@Repository
class ReportRepository {
    private final JdbcTemplate jdbc;

    List<Report> searchByTitle(String title) {
        // CỐ Ý KHÔNG AN TOÀN: ghép giá trị từ request vào SQL.
        String sql = "SELECT id, title FROM reports WHERE title = '"
                   + title + "'";
        return jdbc.query(sql, reportMapper);
    }
}
~~~

Đây là **mã mô phỏng cho giáo dục**, không được đưa vào production. Với giả định **title đến từ request không tin cậy** và chạy tới câu SQL như trên, việc ghép thẳng vào literal SQL tạo nguy cơ injection.

### 8.2. Nếu Semgrep báo ở sink, hãy đọc cả source

Một mô hình đọc finding:

~~~text
Source: ReportController.search(@RequestParam title)
  → Argument: repository.searchByTitle(title)
  → Sink: jdbc.query(sql, reportMapper)
  → SQL được tạo từ dữ liệu title
~~~

Tuy nhiên một **rule pattern thông thường** có thể chỉ tô sáng dòng ghép chuỗi hoặc dòng jdbc.query; nó không nhất thiết có bằng chứng dataflow toàn phần. **Không tự diễn giải một finding pattern thành một trace đã được công cụ chứng minh.** Phần source-to-sink trên là suy luận từ **mã mẫu** đang được đọc.

Hãy trả lời:

- **Rule ID nào?** Nó tìm câu SQL ghép chuỗi hay chỉ tìm lời gọi JDBC?
- **Location nào?** Dòng nối chuỗi hay điểm thực thi?
- **Data source?** title từ @RequestParam có thể do client cung cấp không?
- **Sanitizer?** Có parameter binding hoặc allowlist trước khi tạo câu SQL không?
- **Guard/reachability?** Endpoint có thể được gọi trong phiên bản deploy mục tiêu không?
- **Scope?** Repository và controller có cùng source revision với báo cáo không?

### 8.3. Một hướng sửa an toàn

~~~java
@Repository
class ReportRepository {
    private final JdbcTemplate jdbc;

    List<Report> searchByTitle(String title) {
        String sql = "SELECT id, title FROM reports WHERE title = ?";
        return jdbc.query(sql, reportMapper, title);
    }
}
~~~

Hàm **query(..., title)** ở ví dụ truyền dữ liệu làm **tham số** thay vì nối vào cú pháp SQL. Cần bảo đảm overload JDBC đang dùng thật sự thực hiện binding và phương thức rowMapper được khai báo đúng trong ứng dụng. Với tên cột, tên bảng hoặc ORDER BY động, **không** thể chỉ parameterize tên identifier; phải dùng allowlist đúng ngữ cảnh.

Bản sửa còn cần giữ **authorization/tenant filtering** nếu reports là dữ liệu riêng. Tránh nghĩ “đã sửa SQL injection” đồng nghĩa mọi vấn đề bảo mật truy vấn đã được giải quyết.

### 8.4. Lần quét lại cần kết hợp với kiểm thử

Sau thay đổi mã:

1. Chạy lại **cùng Semgrep rule/ruleset** trên cùng module, đúng revision.
2. Xem finding còn hay không và rule có thực sự phân tích đường code không.
3. Kiểm tra code review để xác nhận query đã dùng tham số đúng cách.
4. Chạy unit/integration test với dữ liệu giả, kiểm tra kết quả tìm kiếm đúng.
5. Nếu đã có ca regression cho injection hoặc quyền report, xác nhận chúng đạt.
6. Lưu commit fix, scan run và phạm vi đã kiểm tra trước khi đóng issue.

**Không còn cảnh báo** do rule bị tắt, file bị loại khỏi scope hoặc build/scan lỗi **không đủ** để nói đã sửa. Không thử payload gây thay đổi dữ liệu thật; dùng môi trường test cô lập theo quyền được cấp.

### 8.5. Khi nào dùng công cụ khác?

- **Semgrep** phù hợp để tìm nhanh pattern và rule theo ngôn ngữ/framework; một số rules/phân tích có thể mô hình hóa taint.
- **CodeQL** hữu ích nếu cần query phân tích dữ liệu/call graph phức tạp trên code database và các nguồn/sink được mô hình hóa.
- **ZAP/DAST** hữu ích khi cần quan sát response và hành vi API trên **build được deploy trong scope**, không phải thay thế code review.

Ví dụ với nghi vấn **BOLA**: Semgrep báo controller có đường dùng ID trực tiếp chưa chắc chứng minh thiếu phân quyền; cần xem guard ở service/filter và test actor **MEMBER_A / MEMBER_B** trên object test có owner rõ. ZAP tự chạy mặc định không bảo đảm hiểu chính sách sharing/tenant; cần ca test cụ thể, identity đúng và bằng chứng an toàn.

### 8.6. Không mở rộng phạm vi kiểm thử ngoài quyền

Người học không cần truy cập API production để hiểu location của Semgrep. Mọi ví dụ runtime chỉ nên dùng:

- Server/staging được cấp phép;
- Account test và dữ liệu tổng hợp;
- Phương thức được phép thử;
- Cơ chế dọn fixture hoặc rollback với thao tác có side effect.

Nếu chưa có quyền, ghi **BLOCKED_SCOPE/NOT_RUN**, không tự quét hay gửi request tới đích ngoài phạm vi.

## 9. Troubleshooting: vì sao không có alert hoặc vị trí bị lệch?

### 9.1. Bảng tìm lỗi theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hành động kiểm chứng |
|---|---|---|
| Terminal báo không tìm thấy semgrep | CLI chưa cài hoặc executable không trong PATH | Kiểm tra phương án cài chuẩn và semgrep --version |
| Rule YAML không parse | Sai indent, sai field, pattern không hợp lệ | Mở đúng rule file; đối chiếu output lỗi và phiên bản CLI |
| Không có finding ở HelloService | Quét nhầm folder, file đổi, rule khác, bị ignore | Kiểm tra cwd, path, source line 6 và rule config |
| Rule chỉ áp cho Java nhưng target là JS | Sai languages | Tách rule/ngôn ngữ đúng |
| Chỉ thấy một phần files được quét | Ignore/exclude, timeout, giới hạn file | Kiểm tra scan log, coverage và config |
| JSON output không có results | Scan thật không match **hoặc** scan không hoàn tất | Kiểm tra error/process status, expected fixture |
| File JSON không tồn tại | Đường output không ghi được, CLI fail | Xem stderr/exit status, quyền ghi và path |
| Một finding có start/end khác editor | Sai commit, tab, Unicode, source generation | So revision, mở file gốc, kiểm tra region |
| Cùng một finding hiện nhiều lần | Scan trùng job, hai rules, hai paths, baseline | So rule ID/run ID và root cause trước khi dedup |
| Finding biến mất sau khi đổi rule | Rule semantics/coverage khác | Không tự chuyển FIXED_VERIFIED |
| SARIF nhập được nhưng PR không có annotation | Vị trí ngoài diff, commit/path map sai, quyền consumer | Kiểm tra raw report, source revision, quyền upload |
| Job CI báo xanh dù scanner crash | Ignore exit status hoặc optional check bị dùng nhầm | Tách scan-health gate khỏi security gate |

### 9.2. Các vấn đề về ignore/exclude

Repository thật có thể có **.gitignore**, file cấu hình ignore của Semgrep hoặc flags exclude (tùy phiên bản/chế độ). Chúng giúp tránh generated/vendor code và giảm thời gian quét, nhưng dễ gây **coverage gap** nếu bỏ nhầm thư mục chứa service thực.

Ví dụ:

~~~text
Expected scope: src/main/java/com/example/api/
Actual scope:   src/test/java/
Result:         no matches
Meaning:        chưa kiểm tra API code
~~~

Không chỉ lưu “0 findings”; ghi **expected files/modules vs actual scanned files**, rule IDs và những đường dẫn bị bỏ qua. Khi sửa cấu hình ignore, quét lại với cùng code revision nếu muốn biết chênh lệch do scope.

### 9.3. Đọc lỗi rule khác với đọc finding

Ví dụ metadata:

~~~text
Rule parse failed
file: rules/first-scan.yml
reason: invalid syntax or unsupported construct
~~~

Đó là **FAIL_SCAN/CONFIG_ERROR**, không phải “Semgrep thấy một vulnerability ở first-scan.yml”. Khi Semgrep phát hiện một finding bình thường, nó phải chỉ về code theo rule/target tương ứng. Đừng trộn **lỗi cấu hình của scanner** và **cảnh báo bảo mật trong source**.

### 9.4. Cách kiểm tra khi không có finding dù fixture rõ ràng

Thực hiện tuần tự trong thư mục lab:

~~~bash
semgrep --version
semgrep scan --config rules/first-scan.yml demo/
semgrep scan --config rules/first-scan.yml \
  --json --output semgrep-results.json demo/
~~~

Sau đó:

1. Mở lại **demo/HelloService.java** và xác nhận lời gọi ở dòng 6.
2. Mở **rules/first-scan.yml** và xác nhận pattern, language, rule ID.
3. Đọc **stderr và scan summary**, xem rule và target có được thực thi không.
4. Kiểm tra **JSON results**, thay vì chỉ quan sát terminal đã in ít chữ.
5. Nếu vẫn không khớp, dùng chính **semgrep scan --help** và tài liệu đúng phiên bản để xác định cờ/cú pháp khác biệt, không thay rule một cách ngẫu nhiên.

Không cần tự quét một repository lớn để chẩn đoán bài lab. **Fixture nhỏ có expected result** là cách kiểm tra pipeline đang thực sự phát hiện.

### 9.5. Khi report chỉ có một finding nhưng code chứa nhiều vấn đề

Rule của bài chỉ nhằm tìm **System.out.println**. Vì vậy nó không có trách nhiệm phát hiện:

- Broken access control trên API;
- SQL injection trong repository;
- Cấu hình CORS/CSRF sai;
- Secrets trong file khác nếu rule không tìm;
- Phân quyền tenant ở runtime;
- Một logic path traversal không có đúng mẫu đang quét.

Kết quả **1 finding** không có nghĩa source chỉ có một rủi ro. Hãy chọn **ruleset theo threat model và ngôn ngữ**, kiểm tra scope, và sử dụng review, integration tests, CodeQL/ZAP khi cần.

### 9.6. Tái quét sau khi sửa code

Giả sử đổi Java fixture thành:

~~~java
package training;

public final class HelloService {
    public String greet(String userInput) {
        return "Hello, " + userInput;
    }
}
~~~

Sau đó chạy lại rule. Kết quả không match **System.out.println** là điều mong đợi, vì lời gọi đã bị xóa. Tuy nhiên:

- Điều này chỉ xác nhận **mẫu đã biến mất trong scope**.
- Không xác minh mọi nơi khác không còn ghi dữ liệu nhạy cảm.
- Không xác minh người dùng đã nhận response phù hợp hay các lỗi khác.
- Nếu dùng một logger khác, rule sẽ không match nhưng logging policy có thể vẫn bị vi phạm.

Để đánh giá security fix, cần test đúng **giả thuyết vấn đề** thay vì chỉ “làm số alert từ một xuống không”.

## 10. Đưa phép quét đầu tiên vào quy trình code review và CI

### 10.1. Không tự chuyển rule đào tạo thành hard blocker

Rule **training.java.review-console-output** cố ý match nhiều lời gọi log hợp lệ. Nếu bật thành **fail-closed gate cho mọi PR** và coi WARNING là confirmed vulnerability, các PR có thể bị chặn sai liên tục.

Một chiến lược phát triển chất lượng rule:

1. Chạy **observe/warn** trong một phạm vi kiểm soát.
2. Đọc các findings mẫu, xác định false positives và false negatives.
3. Tinh chỉnh rule hoặc xây rule dữ liệu nhạy cảm/taint chính xác hơn.
4. Viết test fixture dương/âm cho rule.
5. Thống nhất scope và severity/priority mapping.
6. Mới đưa những control đủ tin cậy vào gate theo policy.

Không có quy định mọi cảnh báo phải bị chặn. Quyết định cần xem **rủi ro, confidence, thời hạn triage, nợ cũ và yêu cầu bảo mật của sản phẩm**.

### 10.2. Blueprint CI trung lập nền tảng

~~~yaml
# Mô hình học thuật, KHÔNG phải cú pháp thực thi của một CI runner.
workflow: first-sast-scan
event: pull_request
source:
  repository: example/reports-api
  revision: "<PR_HEAD_SHA>"
  expected_language: java
steps:
  - name: verify-tool
    action: "Record approved Semgrep version and ruleset hash"
  - name: scan
    action: "semgrep scan --config rules/security.yml --json ..."
  - name: validate
    action: "Check exit meaning, output schema, scan completion and coverage"
  - name: triage
    action: "Classify findings as new/backlog/needs-review/confirmed"
  - name: feedback
    action: "Show exact file/line when valid; otherwise PR summary"
  - name: policy-gate
    action: "Apply organization-specific severity, confidence and risk policy"
security:
  secrets_in_untrusted_job: false
  preserve_original_findings: true
  redact_sensitive_values: true
~~~

Đây là **blueprint khái niệm**, không được đưa vào GitHub Actions/GitLab CI/Jenkins như file chạy được. Cần chuyển sang syntax của nền tảng, pin đúng tool/action versions và thử với fixture trước khi bật gate.

### 10.3. Một chuỗi việc có ý nghĩa hơn việc “bắt mọi PR đỏ”

~~~mermaid
flowchart TD
    A[PR tạo hoặc cập nhật] --> B[Checkout đúng SHA và ruleset tin cậy]
    B --> C[Semgrep scan trên phạm vi yêu cầu]
    C --> D{Scanner hoàn tất và report hợp lệ?}
    D -->|Không| E[FAIL_SCAN, sửa cấu hình hoặc retry]
    D -->|Có| F[Đọc rule, path, line, message]
    F --> G[So baseline và loại thông tin trùng]
    G --> H[Review/triage, giữ vấn đề cũ]
    H --> I[PR annotation hoặc summary có nguồn]
    I --> J[Policy gate theo mức rủi ro]
    J --> K[Fix + test + scan lại theo commit]
~~~

**Hai gate cần tách:**

| Loại gate | Mục tiêu | Khi thất bại |
|---|---|---|
| Scan-health gate | Biết tool/rule/scope thực sự chạy và output đọc được | FAIL_SCAN/INCONCLUSIVE; không báo “0 lỗi” |
| Security gate | Quyết định finding nào vượt ngưỡng theo policy và triage | HOLD/FAIL_SECURITY hoặc approved exception |

Lần quét đầu tiên trên một rule đào tạo không phải cơ sở để khẳng định repository đủ coverage cho một release bảo mật.

### 10.4. Đối chiếu với mã vừa thay đổi

Một alert ở dòng 6 có thể:

- Nằm trên **dòng mới** do PR thêm;
- Là **finding tồn đọng** đã có từ baseline;
- Nằm ở **sink cũ** được một controller mới gọi tới;
- Có line number thay đổi do refactor nhưng cùng issue;
- Đến từ **rule mới** phát hiện mẫu vốn tồn tại từ trước.

Vì vậy, không nên chỉ tính “cảnh báo nằm trên diff” là “lỗ hổng do PR tạo ra”. Đối với các rule có dataflow, hãy xem **source-to-sink relation**; với pattern đơn giản, hãy review context và bản baseline.

### 10.5. Cẩn trọng với PR từ fork

Nếu một contributor không tin cậy gửi PR:

- Runner quét nên có **quyền tối thiểu**, không chứa deploy credentials.
- Các bước build hoặc cài dependency có thể thực thi mã do PR cung cấp.
- Ruleset/policy quan trọng nên lấy từ nguồn đáng tin hoặc có review cho thay đổi.
- Một trusted job để upload/đăng comment không được **thực thi script từ artifact PR**.
- Không tự bật một workflow có quyền cao rồi checkout và build source của fork.
- Nếu quyền upload báo cáo bị hạn chế, ghi **BLOCKED_PUBLISH/NEEDS_REVIEW**, không biến thành PASS_SECURITY.

Semgrep là công cụ phân tích hữu ích, nhưng **chạy một scanner không tự biến code PR thành dữ liệu đáng tin**. Mọi phần CI khác vẫn cần quản lý ranh giới đặc quyền.

### 10.6. Bảo vệ dữ liệu trong cảnh báo

Kết quả JSON/SARIF có thể mang code snippet, đường dẫn repository, literal chứa secret hoặc message phản ánh dữ liệu nội bộ. Khi dùng trong PR:

- Không đưa token, cookie, private key hoặc dữ liệu khách hàng vào file mẫu.
- Không in toàn bộ báo cáo nhạy cảm trong log công khai.
- Có thể che snippet nhạy cảm trước khi chia sẻ ra hệ thống ngoài.
- Lưu raw artifact trong kho có kiểm soát quyền, retention và nguồn gốc rõ.
- Không gửi DAST request/response chứa PII vào hệ thống code review không có quyền phù hợp.
- Giữ bản gốc/secure evidence reference để reviewer có quyền có thể xác minh.

**Không gắn nhãn false positive chỉ vì không muốn công bố thông tin nhạy cảm.** Hãy xử lý dữ liệu báo cáo một cách an toàn và triage vấn đề riêng.

## 11. Bài thực hành: quét, xác định dòng và đưa ra nhận định

### 11.1. Mục tiêu và giới hạn phòng lab

Mục tiêu không phải “càng nhiều alert càng tốt” mà là **biết mỗi alert nói gì và không nói gì**. Người học làm trên thư mục **semgrep-first-scan** với Java/rule của bài. Nếu không thể chạy Semgrep trên máy, có thể giải phần đọc JSON và triage bằng **fixture minh họa** dưới đây, nhưng phải ghi **chưa xác minh runtime/CLI**.

Các hoạt động chỉ đọc mã và xuất báo cáo lab; không gửi request tới hệ thống khác và không dùng dữ liệu khách hàng.

### 11.2. Nhiệm vụ A — Xác minh lần quét đầu

Giả sử bạn có:

~~~text
semgrep-first-scan/
  demo/HelloService.java
  rules/first-scan.yml
~~~

Hãy:

1. Ghi lại câu lệnh kiểm tra phiên bản Semgrep.
2. Ghi câu lệnh scan chỉ thư mục **demo/** bằng rule local.
3. Chỉ ra **rule ID, severity, file và start line** dự kiến.
4. Giải thích biến **$VALUE** trong rule khớp với biểu thức nào.
5. Nêu vì sao output **một WARNING** chưa khẳng định có rò dữ liệu thật.

**Bằng chứng cần nộp:** command, tool version, source line 6 và đoạn giải thích khoảng 3–5 câu.

### 11.3. Nhiệm vụ B — Đọc JSON có nhiều kết quả

Cho fixture:

~~~json
{
  "results": [
    {
      "check_id": "training.java.review-console-output",
      "path": "demo/HelloService.java",
      "start": {"line": 6, "col": 9},
      "end": {"line": 6, "col": 37},
      "extra": {
        "message": "Review console output.",
        "severity": "WARNING"
      }
    },
    {
      "check_id": "training.java.review-console-output",
      "path": "demo/SecondService.java",
      "start": {"line": 21, "col": 5},
      "end": {"line": 21, "col": 31},
      "extra": {
        "message": "Review console output.",
        "severity": "WARNING"
      }
    }
  ]
}
~~~

Hãy trả lời:

- Có bao nhiêu **source alerts** trong fixture?
- Chúng ở những file/dòng/cột bắt đầu nào?
- Có được kết luận **hai lỗ hổng bảo mật đã xác nhận** không?
- Nếu hai findings cùng rule nhưng ở hai file, có thể gộp làm một issue không?
- Để đọc vị trí, bạn nên mở file ở **revision nào** nếu báo cáo đến từ commit c120?

### 11.4. Nhiệm vụ C — Thay đổi mã để hiểu đúng độ bao phủ

Thử hai thay đổi **trong thư mục lab**:

1. Đổi **System.out.println(greeting)** thành lời gọi logger có chức năng tương tự, nhưng không sửa rule.
2. Chuyển lời gọi System.out.println sang một hàm phụ trong một file Java khác nằm ngoài phạm vi **demo/**.

Dự đoán số finding của rule **training.java.review-console-output** khi chỉ quét **demo/**, và giải thích:

- Không match vì **cú pháp thay đổi** khác với không còn rủi ro logging.
- Không match vì **file ngoài scope** khác với code không chứa pattern.
- Tại sao phải có rule/risk model phù hợp thay vì chỉ sửa code để “làm sạch scanner”?

Lưu ý khi thay mã: cần bảo đảm Java fixture vẫn có cú pháp hợp lệ; đừng kết luận từ một lần parser không đọc được file.

### 11.5. Nhiệm vụ D — Cảnh báo ở sai dòng sau refactor

Giả sử:

~~~text
Run c100: demo/HelloService.java:6
Commit c101: chèn 15 dòng ở đầu file
Editor hiện tại: c101
Finding người review nhận: báo cáo từ c100
~~~

Hãy giải thích vì sao mở file hiện tại ở dòng 6 có thể đọc sai, cần bổ sung **commit SHA, rule ID, source path và scan ID** như thế nào. Có nên sửa trực tiếp **start.line** trong file JSON/SARIF thành 21 rồi gọi đó là báo cáo gốc không?

### 11.6. Nhiệm vụ E — Đọc một cảnh báo SQL trong Spring

Cho đoạn code ở mục 8 với controller nhận **title** từ @RequestParam rồi repository ghép giá trị vào SQL. Hãy phân tích:

1. Source không tin cậy là gì?
2. Sink thực hiện query ở đâu?
3. Đoạn ghép chuỗi nào có vấn đề?
4. Một Semgrep rule chỉ báo lời gọi jdbc.query có chứng minh đầy đủ user-controlled flow không?
5. Đề xuất bản sửa tối thiểu dùng parameter binding.
6. Test nào cần có để kiểm tra chức năng search và điều kiện owner/tenant?

Không cung cấp payload phá hoại hay dùng database thật. Trả lời dựa trên **luồng dữ liệu trong fixture** và nguyên tắc an toàn.

### 11.7. Nhiệm vụ F — Triage một cảnh báo chưa rõ

Semgrep báo rule **training.java.review-console-output** trên một service nội bộ. Dev nói “đây là false positive vì đã bật log masking”, nhưng reviewer chưa được xem cấu hình logging hoặc loại dữ liệu trong greeting.

Hãy:

- Gắn **NEEDS_REVIEW, CONFIRMED, FALSE_POSITIVE hoặc INCONCLUSIVE** ở thời điểm hiện tại.
- Đặt ba câu hỏi bằng chứng cần có.
- Nêu điều kiện để kết luận giả thuyết lộ dữ liệu được phủ định.
- Giải thích tại sao **rule match đúng lời gọi println** và **vấn đề bảo mật đã được phủ định** có thể đồng thời đúng.
- Nêu cách lưu quyết định nếu muốn suppress, tránh suppress mọi occurrence.

### 11.8. Nhiệm vụ G — Giải thích một scan không có findings

CI có kết quả sau:

~~~text
Command expected:
  semgrep scan --config rules/security.yml src/main/java/

Run observed:
  process status: FAILED_CONFIG
  output file: empty
  findings shown in dashboard: 0
  included files: unknown
~~~

Bạn có được ghi **PASS_SECURITY** không? Nêu hai trạng thái riêng:

~~~text
scan_health = ?
security_decision = ?
~~~

Đề xuất ít nhất bốn bước để khôi phục nguồn tín hiệu đúng: rule parse, CLI version, target path, scan completion, expected fixtures hoặc các kiểm tra phù hợp khác.

### 11.9. Nhiệm vụ H — Lựa chọn công cụ SAST/DAST

Với mỗi mục tiêu sau, chọn **Semgrep, CodeQL, ZAP, integration test** hoặc kết hợp và giải thích:

| Mục tiêu | Bạn cần xem bằng chứng gì? |
|---|---|
| Tìm mọi lời gọi System.out.println trong mã Java | Source locations theo rule |
| Điều tra dòng request input có thể tới shell sink qua nhiều hàm | Dataflow source–sink và guards |
| Xác minh API chỉ cho MEMBER_A xem báo cáo của A | Actor/object/tenant policy và response |
| Kiểm tra security header thực sự có trên một response staging | HTTP response theo host và route |
| Kiểm tra rule mới có match đúng AST mong đợi | Fixture dương/âm và bản rule được pin |

Nhớ rằng **bất kỳ kiểm thử runtime nào cũng cần phạm vi được cho phép**; Semgrep không tự thay thế kiểm thử quyền business logic.

### 11.10. Nhiệm vụ I — Tính số liệu cảnh báo

Một nhóm đã dùng Semgrep và công cụ khác trên PR:

~~~text
Source alerts:                         48
Observations trùng do scan lặp:        10
Remaining observations:                38
Candidates sau correlation review:     26
Candidates đã được triage:             20
Trong 20 đã triage:
  Confirmed issues:                    8
  False positive:                      7
  Inconclusive:                        5
Chưa triage:                            6
~~~

Tính tỷ lệ false positive và confirmed **trong tập đã triage**. Vì sao không thể lấy **7/48** làm tỷ lệ false positive của các **issue đã review**, và vì sao không được nói “48 source alerts = 48 lỗ hổng”?

### 11.11. Nhiệm vụ J — Viết một phản hồi có thể hành động

Viết comment PR cho finding mẫu ở **demo/HelloService.java:6**, tối đa tám dòng, có:

- Tên rule và vị trí;
- Điều rule thực sự phát hiện;
- Điều chưa được xác minh;
- Bước tiếp theo và owner gợi ý;
- Giới hạn dữ liệu được chia sẻ (không dán secret).

Sau đó viết thêm một câu giải thích khi finding thực sự liên quan tới **dòng cũ ngoài diff**: phải hiển thị bằng PR summary/link thay vì bịa một location trên hunk.

## 12. Gợi ý đáp án và cách tự đánh giá

### A — Lệnh, rule và dòng

~~~bash
semgrep --version
semgrep scan --config rules/first-scan.yml demo/
~~~

Kết quả dự kiến: một source alert với **training.java.review-console-output**, severity **WARNING**, **demo/HelloService.java**, **start line 6**. Metavariable **$VALUE** khớp với biểu thức **greeting**. Vì code fixture không chứa secrets và chưa biết chính sách logging, warning này chỉ yêu cầu review, không xác nhận dữ liệu bị lộ.

### B — Đọc JSON

Có **hai source alerts**, lần lượt ở **HelloService.java:6, cột 9** và **SecondService.java:21, cột 5**. Chúng không tự là hai vulnerabilities; có thể là hai code locations cần review. Chỉ gộp issue nếu có bằng chứng root cause/chính sách liên quan, không dựa duy nhất vào rule ID. Để đọc đúng line, mở source tại **commit c120** mà scan sử dụng.

### C — Scope và pattern

Đổi sang logger không còn khớp pattern **System.out.println** dù chính sách logging có thể vẫn cần review. Chuyển lời gọi sang file ngoài demo/ cũng không được scan khi target chỉ là demo/. Vì vậy trong các trường hợp được nêu, có thể thấy **0 match** nhưng điều đó **không chứng minh 0 rủi ro**. Cần ghi rõ rule scope và source scope.

### D — Revision và đường dẫn

Báo cáo c100 trỏ tới **line 6 ở file c100**. Tại c101 vị trí có thể là 21 hoặc khác tùy các thay đổi. Không tự sửa báo cáo gốc để giả làm finding mới. Hãy mở file đúng revision hoặc re-run scanner trên c101, lưu finding mới với provenance riêng và đối chiếu identity/flow.

### E — SQL

Source là **title** của @RequestParam; repository truyền title vào string ghép SQL, rồi **jdbc.query** dùng câu SQL đó. Pattern chỉ nhận diện cú pháp không tự chứng minh taint qua controller. Sửa với placeholder **?** và bind **title**, kèm integration fixture để kiểm tra input được xử lý như dữ liệu và quyền owner/tenant không bị bỏ qua.

### F — Cảnh báo cần review

Trạng thái phù hợp là **NEEDS_REVIEW**: người review chưa kiểm tra dữ liệu và masking. Cần hỏi:

1. greeting có thể chứa secret/PII và có log ở môi trường thực không?
2. Masking được áp tại call site, appender hay downstream, và có test?
3. Ai đọc được log và policy yêu cầu gì?

Nếu evidence xác minh dữ liệu không nhạy cảm hoặc được bảo vệ đúng policy, giả thuyết security issue có thể bị phủ định trong phạm vi cụ thể. Rule tìm println **vẫn khớp đúng**. Nếu suppress, gắn đúng finding/path/version, reviewer và lý do; không tắt mọi rule match.

### G — Scanner lỗi

~~~text
scan_health = FAIL_SCAN / CONFIG_ERROR
security_decision = UNKNOWN / HOLD nếu Semgrep là required control
~~~

Không báo PASS_SECURITY. Sửa rule parse, xác nhận version, target path/include/exclude, chạy fixture expected positive, kiểm tra output và process completion. Sau khi có run hợp lệ mới đánh giá findings theo policy.

### H — Chọn công cụ

| Mục tiêu | Phương pháp hợp lý |
|---|---|
| Lời gọi println | **Semgrep** với rule local đơn giản |
| Request input → shell sink xuyên hàm | **CodeQL** hoặc rule Semgrep có dataflow phù hợp, cộng review |
| MEMBER_A/MEMBER_B có đọc sai object không | **Integration test quyền** và DAST/API test có kiểm soát; SAST hỗ trợ tìm guard |
| Security header staging | **ZAP/HTTP inspection** trong scope |
| Rule khớp AST | **Semgrep** với fixture dương/âm |

Các phương pháp bổ trợ, không có một công cụ mặc định đúng cho mọi loại lỗi.

### I — Mẫu số đúng

Tỷ lệ false positive trong **20 candidates đã triage** = **7/20 = 35%**. Tỷ lệ confirmed = **8/20 = 40%**. Còn **5/20 = 25% inconclusive**. Số 48 là **source alerts**, có observations trùng và chưa review; nó không phải số canonical issues hay số vulnerabilities được xác minh.

### J — Mẫu phản hồi PR

~~~text
SAST / NEEDS_REVIEW
Rule: training.java.review-console-output
Location: demo/HelloService.java:6
Quan sát: System.out.println(greeting) khớp rule.
Chưa rõ: greeting có thông tin nhạy cảm và log được truy cập thế nào?
Đề nghị: kiểm tra dữ liệu, logging policy, masking và môi trường.
Owner: nhóm sở hữu HelloService; không đính kèm dữ liệu thật.
~~~

Nếu finding nằm ở source cũ ngoài diff nhưng liên quan PR, hãy giữ **primary location gốc** và dùng summary/link đến báo cáo; **không bịa line mới** để ép inline comment.

### 12.1. Tiêu chí đạt bài thực hành

- Xác định đúng **lệnh CLI, path config, target folder** và nguồn kết quả.
- Đọc được **rule ID, path, start/end line/column và message** từ JSON hoặc SARIF.
- Biết một WARNING là finding nguồn, **không phải** lỗ hổng đã xác nhận.
- Có ít nhất một lời giải thích rõ cho **false positive** và **false negative**.
- Không nhầm scanner lỗi, thiếu coverage hoặc quét sai commit với mã không có vấn đề.
- Biết đối chiếu vị trí với đúng **source revision** và diff.
- Có hành động kế tiếp: owner, review, fix/test hoặc suppression có bằng chứng.
- Tính đúng các chỉ số triage với đúng mẫu số.
- Chỉ đề xuất kiểm thử DAST trên hệ thống, tài khoản và dữ liệu **được phép**.

## 13. Checklist trước khi kết luận lần quét đầu đã thành công

### Môi trường và lệnh

- [ ] Đã xác định đúng **repository/source root** và chỉ quét mã có quyền.
- [ ] Có Semgrep CLI được cài qua nguồn đáng tin, ghi **semgrep --version**.
- [ ] Có file rule YAML cục bộ và file Java fixture đúng nội dung.
- [ ] Đã chạy lệnh **semgrep scan --config ... demo/** trên workspace mẫu.
- [ ] Đã xác minh rule parse và **đã thực sự được áp dụng** cho file Java.
- [ ] Không đưa secret, dữ liệu khách hàng hay HTTP evidence thật vào fixture.

### Đọc cảnh báo

- [ ] Có **check_id/ruleId** và hiểu rule đang tìm pattern gì.
- [ ] Đã đối chiếu **path** với đúng root và đúng source revision.
- [ ] Đã mở đúng **start.line** và hiểu **start.col/end.line/end.col** nếu có.
- [ ] Đã đọc các dòng caller, dữ liệu đầu vào và policy xung quanh vị trí.
- [ ] Không tự suy severity nguồn bằng priority hoặc finding confirmed.
- [ ] Không gộp mọi alerts cùng file/line thành một issue mà chưa đối chiếu ngữ nghĩa.
- [ ] Với codeflow, đã phân biệt source, propagation và sink; không bịa codeflow nếu rule chỉ match cú pháp.

### Kết quả và tính đầy đủ

- [ ] Terminal/report không có lỗi parse, timeout hoặc bất thường bỏ qua file.
- [ ] JSON (nếu xuất) có cấu trúc và **results** đọc được, không chỉ là file rỗng.
- [ ] SARIF (nếu xuất) được phân biệt rõ với Semgrep JSON và được consumer kiểm thử tương thích.
- [ ] Có bản ghi **tool/version, ruleset, target scope, revision, scan run**.
- [ ] Không ghi “0 findings = an toàn” nếu rule hoặc coverage bị thiếu.
- [ ] Có ít nhất một **fixture dương** để chứng minh rule thực sự phát hiện đúng mẫu.
- [ ] Sau khi sửa code, scan lại và có test xác minh giả thuyết đã được xử lý.

### Triage và tích hợp quy trình

- [ ] Finding có owner và trạng thái **NEEDS_REVIEW/CONFIRMED/FALSE_POSITIVE/INCONCLUSIVE**.
- [ ] False positive có lý do/bằng chứng cụ thể và phạm vi áp dụng.
- [ ] Không disable toàn bộ rule chỉ để giảm số cảnh báo.
- [ ] Trong PR, chỉ tạo inline annotation ở **vị trí hợp lệ**; finding ngoài diff vẫn có summary.
- [ ] Scan-health failure và security policy violation được hiển thị riêng.
- [ ] Runner CI phân tích code PR không tin cậy không giữ secrets hoặc quyền triển khai không cần thiết.
- [ ] Báo cáo được bảo vệ, không phát tán token/PII qua log và PR comment.
- [ ] Khi chuyển sang DAST, đã có scope, môi trường và tài khoản test được cấp phép.

## 14. Bảng ghi nhớ ngắn

| Nếu bạn nhìn thấy... | Hãy nghĩ trước tiên... | Không được vội kết luận... |
|---|---|---|
| Một WARNING ở HelloService.java:6 | Rule console-output đã khớp mẫu tại dòng 6 | Có rò thông tin nhạy cảm |
| check_id trong JSON | ID rule Semgrep | ID issue bảo mật đã triage |
| start.line và start.col | Điểm bắt đầu của vùng mã được đánh dấu | Điểm bắt đầu của toàn bộ đường tấn công |
| extra.message | Hướng dẫn/giả thuyết do rule cung cấp | Bằng chứng runtime đã xác nhận |
| SARIF result với location | Kết quả có thể trao đổi với consumer | PR chắc chắn có inline comment |
| Không có result sau khi sửa code | Pattern không còn match trong scope đã quét | Mọi lỗ hổng đã được loại bỏ |
| Scanner process lỗi | Không có nguồn dữ liệu đủ tin cậy | 0 vulnerabilities |
| Report từ commit c100 | Phải mở source ở c100 | Dòng hiện tại ở c101 luôn giống |
| Semgrep + CodeQL cùng sink | Có thể có hai nguồn evidence liên quan | Hai lỗ hổng độc lập |
| ZAP ở staging không thấy alert | Runtime test trong phạm vi đã thực sự chạy | Semgrep/CodeQL cảnh báo chắc chắn sai |

## Tổng kết

Bài **“Chạy quét đầu tiên và đọc vị trí cảnh báo”** bắt đầu từ một Java fixture nhỏ và rule **training.java.review-console-output** để người học xác minh đúng câu hỏi: **Semgrep đã đọc file nào, rule nào khớp, cảnh báo nằm ở dòng/cột nào và thông điệp có ý nghĩa gì?** Khi mở đúng source revision và đọc đủ ngữ cảnh, một WARNING trở thành **đầu mối triage có thể hành động**, thay vì một kết luận bảo mật chưa có bằng chứng.

Trong module **DEVSECOPS_SAST_DAST**, Semgrep là một công cụ **SAST** để phát hiện mẫu mã và các vấn đề luồng dữ liệu theo rule/model được sử dụng. Kết quả có thể đọc ở terminal, **Semgrep JSON** hoặc **SARIF**, với các cấu trúc field khác nhau. **CodeQL** giúp phân tích những câu hỏi mã/luồng khác trong phạm vi của nó; **OWASP ZAP/DAST** giúp kiểm tra hành vi HTTP của một ứng dụng đã chạy ở môi trường được cho phép. Các công cụ này bổ sung nhau nhưng không tự xác nhận mọi lỗ hổng chỉ bằng số lượng findings.

Khi áp dụng vào dự án thật, hãy giữ **rule, file, dòng, commit, phạm vi quét và bằng chứng triage** cùng nhau; phân biệt scanner failure với một kết quả âm tính hợp lệ, phân biệt pattern match với vulnerability đã xác minh, và chỉ đưa gate vào CI/CD theo **chính sách rủi ro có kiểm chứng**. Một phép quét đầu tiên có giá trị không phải vì nó tạo nhiều cảnh báo, mà vì bạn có thể **giải thích từng cảnh báo chính xác, kiểm tra nó và biết cần làm gì tiếp theo**.
