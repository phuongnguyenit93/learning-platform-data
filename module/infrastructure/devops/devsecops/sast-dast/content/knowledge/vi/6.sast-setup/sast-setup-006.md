# Lựa chọn bộ quy tắc theo ngôn ngữ và rủi ro ứng dụng

## 1. Mục tiêu của việc chọn bộ quy tắc SAST

**SAST (Static Application Security Testing)** phân tích mã nguồn hoặc biểu diễn của chương trình để tìm những mẫu lập trình và luồng dữ liệu có nguy cơ bảo mật, thường trước khi ứng dụng được triển khai. Một công cụ như **Semgrep** hay **CodeQL** có thể cung cấp nhiều quy tắc (rules/queries), nhưng **bật càng nhiều quy tắc không tự động đồng nghĩa với bảo mật tốt hơn**: các quy tắc có thể không phù hợp ngôn ngữ, framework, thư viện, kiến trúc hoặc ranh giới tin cậy của ứng dụng; chúng có thể gây cảnh báo sai và làm chậm CI/CD.

Trong module `DEVSECOPS_SAST_DAST`, chương **Thiết lập SAST** hướng tới khả năng chọn đúng kỹ thuật phát hiện lỗ hổng trong mã nguồn, xác minh phát hiện với hành vi ứng dụng đang chạy bằng DAST (ví dụ OWASP ZAP), xử lý cảnh báo sai và tổ chức các phép kiểm tra trong pipeline. Bài này tập trung vào một quyết định nền tảng: **chọn những bộ quy tắc nào, cho thành phần nào, vì rủi ro nào và với tiêu chí chất lượng nào**.

Sau bài học, bạn có thể:

1. Lập danh mục ngôn ngữ, framework, mã do nhóm sở hữu và bề mặt tấn công của từng dịch vụ.
2. Phân biệt quy tắc theo mẫu cú pháp, quy tắc luồng dữ liệu, query chuyên sâu và kiểm thử nghiệp vụ.
3. Ưu tiên rule/query pack theo loại lỗ hổng, mức phơi lộ và mức độ nhạy cảm của dữ liệu.
4. Chọn cấu hình khởi đầu cho Semgrep/CodeQL, bổ sung rule riêng khi cần và kiểm tra rule trên ví dụ dương/âm.
5. Đánh giá cảnh báo thật/sai, đặt quality gate trong CI/CD và theo dõi khoảng trống chưa được bao phủ.

## 2. Hiểu đúng đối tượng lựa chọn

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Rule/query** | Một phép kiểm tra có điều kiện phát hiện cụ thể | Phát hiện lệnh hệ thống dùng dữ liệu không tin cậy; phát hiện dùng hàm giải mã không an toàn |
| **Ruleset/query suite/query pack** | Tập hợp nhiều rule/query có phạm vi nhất định | Bộ quy tắc Python; nhóm kiểm tra an ninh mở rộng của CodeQL |
| **Source** | Điểm dữ liệu có thể do người dùng/bên ngoài kiểm soát | HTTP query/body, webhook, thông điệp hàng đợi, nội dung tệp tải lên |
| **Sink** | Thao tác nhạy cảm khi nhận dữ liệu không được kiểm soát | SQL execution, command execution, HTML renderer, truy cập tệp, HTTP request ra ngoài |
| **Sanitizer/validator** | Kiểm soát có thể làm giảm hoặc loại bỏ đường truyền dữ liệu nguy hiểm trong một ngữ cảnh cụ thể | Parameterized SQL query, danh sách allowlist URL, kiểm tra đường dẫn và quyền |
| **Taint/data-flow analysis** | Theo dõi dữ liệu từ nguồn đến nơi sử dụng qua biến, hàm và thao tác | `request.args["next"]` → biến trung gian → `redirect(...)` |
| **Coverage** | Phần mã, ngôn ngữ, thành phần và loại rủi ro thực sự được kiểm tra | Repo Java được phân tích với build hợp lệ; API handler nằm trong phạm vi query |
| **Finding** | Cảnh báo công cụ sinh ra, cần xác minh | “Có thể SQL injection” tại một sink; chưa phải bằng chứng khai thác thành công |

### 2.1. Quy tắc theo mẫu và theo luồng dữ liệu

Một quy tắc cú pháp có thể tìm `eval(...)` hoặc `subprocess.run(..., shell=True)`. Nó rất hữu ích để phát hiện cách dùng API đáng chú ý, nhưng **sự xuất hiện của một hàm nguy hiểm không đủ để khẳng định lỗ hổng có thể khai thác**: tham số có thể là hằng an toàn, quyền thực thi có thể đã giới hạn, hoặc dữ liệu đã được kiểm soát.

Quy tắc dựa trên luồng dữ liệu theo dõi cách dữ liệu không tin cậy đi từ *source* đến *sink*. Cách này thường giảm nhiễu ở các loại lỗ hổng như SQL injection, command injection, SSRF hoặc path traversal, nhưng độ chính xác phụ thuộc mô hình ngôn ngữ, framework, thư viện, cách xác định sanitizer và khả năng theo vết liên hàm/liên tệp.

`CodeQL` cung cấp mô hình phân tích ngữ nghĩa và truy vấn/data flow cho nhiều ngôn ngữ được hỗ trợ; `Semgrep` cung cấp khả năng kết hợp rule cú pháp và phân tích luồng dữ liệu theo loại rule và năng lực của phiên bản/ấn bản đang sử dụng. **Không mặc định rằng mọi rule hoặc mọi loại phân tích liên tệp đều có sẵn trong mọi cấu hình sản phẩm.** Kiểm tra tính hỗ trợ hiện hành của ngôn ngữ và chế độ phân tích khi thiết lập môi trường thực tế.

### 2.2. SAST không thay thế các lớp kiểm tra khác

| Cần phát hiện | Lựa chọn phù hợp |
| --- | --- |
| Mẫu lập trình không an toàn, dữ liệu đi vào sink nguy hiểm | **SAST** với rule/query theo ngôn ngữ và framework |
| Lỗi cấu hình cloud, Kubernetes, Terraform, Dockerfile | **IaC/configuration scanning**; có thể tích hợp công cụ/rule thích hợp nhưng quản lý phạm vi riêng |
| CVE trong thư viện/phụ thuộc | **SCA/dependency scanning** và quản lý SBOM/bản vá |
| Khóa/token được đưa vào kho mã | **Secret scanning** kết hợp quy trình thu hồi và xoay vòng |
| Lỗi khi ứng dụng chạy, header, cấu hình runtime, endpoint lộ ra | **DAST** như ZAP và kiểm thử API |
| BOLA/IDOR, phân quyền theo tenant hoặc luồng nghiệp vụ | **Kiểm thử chức năng/bảo mật theo vai trò** và rà soát logic; SAST/DAST hỗ trợ nhưng hiếm khi đủ độc lập |

Một kết quả “0 findings” chỉ mô tả những rule đã chạy trên phần mã được đưa vào phạm vi, không chứng minh ứng dụng không có lỗ hổng.

## 3. Bước 1: Lập hồ sơ công nghệ của từng thành phần

Không chọn “bộ rule cho công ty” khi chưa biết **ngôn ngữ và vùng tấn công ở cấp repo/thành phần**. Cùng một nền tảng học tập có thể chứa frontend TypeScript, API Java, worker Python, cấu hình YAML/Terraform và các thư viện không cùng mô hình rủi ro.

### 3.1. Những dữ liệu cần ghi nhận

- **Mã nguồn:** repo, thư mục, nhánh/commit, ngôn ngữ, phiên bản runtime, build system, mã sinh tự động và mã bên thứ ba.
- **Framework và thư viện:** ví dụ React/Next.js, Express, Spring Boot, FastAPI/Django, các ORM, template engine, HTTP client và parser.
- **Bề mặt tấn công:** public API, endpoint quản trị, webhook, tác vụ queue, xử lý upload, CLI nhận đầu vào, data pipeline, chức năng chạy command.
- **Dữ liệu cần bảo vệ:** hồ sơ người học, điểm số, access token, khóa API, bài nộp và dữ liệu cá nhân.
- **Ranh giới tin cậy:** Internet → API; tài khoản A → tài nguyên B; worker → file/object storage; API → database; CI → artifact/triển khai.
- **Năng lực công cụ:** ngôn ngữ có được hỗ trợ không, có cần build/compile để phân tích không, rule pack có sẵn hay cần tự định nghĩa.
- **Phạm vi và chủ sở hữu:** ai xử lý cảnh báo, ai chấp nhận ngoại lệ, đường dẫn nào được loại trừ có lý do.

### 3.2. Hồ sơ ví dụ

Giả sử một **hệ thống học tập minh họa** có ba thành phần sau:

| Tài sản | Ngôn ngữ/framework | Điểm vào/rủi ro chính | Hướng lựa chọn rule |
| --- | --- | --- | --- |
| `student-web` | TypeScript + React | Dữ liệu người dùng hiển thị trên DOM, URL điều hướng, token ở client | XSS/DOM sink, unsafe HTML, URL construction, lộ thông tin; rule phù hợp React |
| `enrollment-api` | Java + Spring Boot | REST API, CSDL, quyền học viên/giảng viên, upload | SQL injection, command injection, path traversal, cấu hình parser, hành vi authn/authz |
| `grade-worker` | Python | Đọc tệp bài nộp, queue message, subprocess và URL từ payload | Command injection, unsafe deserialization, path traversal, SSRF; quy tắc cho queue/parser |

Đây là ví dụ giả định, không phải danh sách repo thực tế của dự án. Mỗi môi trường cần kiểm chứng bằng manifest/build, mã nguồn và kiến trúc thực tế. Khi một monorepo có nhiều ngôn ngữ, phải dùng **nhiều bộ quy tắc tương ứng**, không lấy ngôn ngữ chiếm nhiều dòng nhất đại diện cho cả hệ thống.

## 4. Bước 2: Đối chiếu ngôn ngữ, framework và lớp rủi ro

Một bộ rule nền tảng thường gồm kiểm tra phổ biến theo ngôn ngữ; từ đó thêm các rule liên quan trực tiếp đến framework, thư viện và luồng dữ liệu trong hệ thống.

| Nhóm công nghệ | Rủi ro đáng cân nhắc | Ngữ cảnh quan trọng để chọn rule |
| --- | --- | --- |
| **JavaScript/TypeScript (server)** | Injection, SSRF, path traversal, unsafe redirect, xử lý token không đúng | Express/NestJS/Node HTTP client; nguồn request đến DB, shell, URL, filesystem |
| **JavaScript/TypeScript (browser)** | DOM XSS, nguy cơ `dangerouslySetInnerHTML`, lộ dữ liệu, URL không tin cậy | React/Vue/Angular và API DOM thực tế; phân biệt render an toàn với raw HTML |
| **Java/Kotlin backend** | SQL injection, XXE, deserialization, command injection, path traversal, TLS sai cấu hình | Spring, JDBC/JPA, XML parser, code controller/service, build Java/Gradle/Maven |
| **Python backend/worker** | Unsafe deserialization, command injection, SQL injection, SSRF, dùng template không an toàn | Django/FastAPI/Flask, Celery, subprocess, pickle/YAML, SQLAlchemy |
| **Go** | SQL injection, SSRF, path traversal, command execution, crypto không phù hợp | `net/http`, `database/sql`, `os/exec`, template và router |
| **PHP** | SQL injection, file inclusion, XSS, command injection, upload | Laravel/Symfony hoặc PHP thuần, template và API xử lý file |
| **C/C++ hoặc Rust dùng mã không an toàn** | Memory safety, xử lý bộ đệm, use-after-free, FFI và unsafe block | Khả năng query của công cụ; cần thêm sanitizer, compiler checks và fuzzing khi phù hợp |
| **YAML/Terraform/Kubernetes/Dockerfile** | Quyền quá rộng, cấu hình mạng/secret, image/capability không an toàn | Dùng quy tắc IaC/config phù hợp định dạng; không gọi nhầm là kiểm thử luồng dữ liệu của ứng dụng |

Danh sách mang tính **định hướng rủi ro**, không phải khẳng định một bộ quy tắc cụ thể phát hiện hoàn hảo tất cả loại lỗi trên. Đối với từng ngôn ngữ, kiểm tra danh sách rule/query thực tế, phiên bản và tài liệu công cụ trước khi bật. Một quy tắc gắn nhãn OWASP Top 10/CWE chỉ mô tả loại nguy cơ; nhãn đó không đảm bảo tính đúng đắn hoặc độ phủ.

### 4.1. Chọn theo framework và cách viết code

Ví dụ một backend Java dùng **JPA với parameter binding** cần rule phân biệt truy vấn có tham số với truy vấn được ghép chuỗi người dùng. Một frontend React dùng cơ chế escape mặc định nên không nên báo mọi biểu thức JSX là XSS; cần chú ý đường đi đến `dangerouslySetInnerHTML` hoặc những API DOM không an toàn. Một worker Python lấy nội dung từ queue vẫn có đầu vào không tin cậy, dù **không nhận HTTP trực tiếp**.

Với framework không được công cụ mô hình hóa tốt, rule chung có thể **bỏ sót** dữ liệu truyền qua wrapper, helper hoặc thư viện nội bộ. Ghi khoảng trống này và cân nhắc custom source/sink/sanitizer hoặc security test có mục tiêu.

## 5. Bước 3: Ưu tiên theo rủi ro ứng dụng

Không nên đưa mọi cảnh báo vào cùng một hàng chờ. Trước khi triển khai, đánh giá **mức phơi lộ, dữ liệu bị ảnh hưởng, tác động nghiệp vụ và khả năng kiểm soát thực tế**.

| Trường hợp | Mức ưu tiên khởi đầu | Lý do |
| --- | --- | --- |
| Dữ liệu từ Internet đi đến SQL execution hoặc OS command | **P1** | Có nguy cơ ảnh hưởng dữ liệu hoặc thực thi thao tác nguy hiểm |
| Đọc tệp bài nộp từ người dùng bằng parser/serializer rủi ro | **P1** | Đầu vào không tin cậy ảnh hưởng dịch vụ xử lý nền |
| Endpoint công khai fetch URL người dùng cung cấp | **P1** | Nguy cơ SSRF tới dịch vụ nội bộ/metadata |
| Frontend cho phép nội dung bên ngoài vào DOM sink không an toàn | **P1/P2 tùy bối cảnh** | Tác động phụ thuộc khả năng điều khiển dữ liệu và quyền người dùng |
| Thuật toán/thuộc tính crypto cũ ở luồng ít nhạy cảm | **P2/P3 sau xác minh** | Cần đánh giá đường chạy, yêu cầu bảo mật và kiểm soát hiện có |
| Rule style/code smell không liên quan bảo mật | **P3 hoặc tách khỏi security gate** | Giúp chất lượng code nhưng không nên làm nhiễu báo cáo rủi ro |

**P1/P2/P3 ở đây là nhãn xếp hàng nội bộ**, không phải CVSS, mức nghiêm trọng cố định hay kết luận về lỗ hổng. Khi phát hiện thực tế, mức độ còn phụ thuộc khả năng khai thác, quyền cần có, dữ liệu, môi trường và các lớp phòng vệ.

### 5.1. Ma trận rủi ro để chọn rule

Một bản ghi quyết định có thể dùng bốn thành phần: **E** (phơi lộ), **D** (độ nhạy dữ liệu), **I** (tác động nếu bị khai thác), **C** (khoảng trống kiểm soát hiện có), mỗi điểm từ 1 đến 3. Có thể tính **E × D × I × C** như thước đo *sàng lọc để ưu tiên công việc*, nhưng **không dùng như điểm lỗ hổng hay xác suất khai thác**, và không nên thay thế nhận định của nhóm bảo mật.

Ví dụ, một rule SSRF dành cho public API nhận URL người dùng nên được ưu tiên hơn rule SSRF dành cho công cụ nội bộ chỉ lấy URL cố định. Nhưng nếu phát hiện có bằng chứng rằng dịch vụ nội bộ kết nối tới hệ thống đặc biệt nhạy cảm, thứ tự có thể đảo ngược; hồ sơ rủi ro phải cho phép điều chỉnh.

## 6. Quy trình chọn và kiểm nghiệm ruleset

Một quy trình có thể lặp lại gồm tám bước:

1. **Xác định phạm vi:** liệt kê repo, thư mục, ngôn ngữ, framework, phiên bản, môi trường triển khai và owner.
2. **Ánh xạ rủi ro:** lập danh sách nguồn dữ liệu không tin cậy, sink nhạy cảm, ranh giới quyền và yêu cầu bảo mật riêng.
3. **Chọn tập mặc định phù hợp:** bắt đầu từ bộ kiểm tra bảo mật được công cụ duy trì cho ngôn ngữ/framework đang dùng; ghi rõ tên pack, phiên bản và chế độ phân tích.
4. **Đọc từng nhóm rule quan trọng:** xem mô tả, điều kiện match, mức tin cậy, ví dụ sai/đúng, nhãn CWE và các giới hạn phân tích.
5. **Đối chiếu rule với code thật:** xác nhận APIs và wrapper hiện diện; rule không áp dụng cần được loại khỏi gate với lý do rõ ràng.
6. **Chạy baseline trên commit xác định:** thu thập số lượng finding theo rule/severity/thành phần; xem mẫu đại diện để đo độ chính xác và công sức xử lý.
7. **Tạo test cho khoảng trống:** bổ sung rule tùy chỉnh hoặc query bổ sung khi công cụ chưa nhận diện đường đi dữ liệu quan trọng; có ví dụ dương/âm.
8. **Triển khai CI/CD theo giai đoạn:** trước tiên báo cáo không chặn, sau đó chặn các cảnh báo mới, có độ tin cậy cao và đã được thẩm định; theo dõi ảnh hưởng hiệu năng và cập nhật định kỳ.

### 6.1. Bảng quyết định có thể audit

| Thuộc tính | Ý nghĩa cần ghi |
| --- | --- |
| `asset_id` / `repository` / `commit` | Bộ mã thực sự được phân tích |
| `language` / `framework` | Nền công nghệ áp dụng |
| `tool` / `ruleset` / `version` | Nguồn và phiên bản rule; phục vụ tái hiện |
| `risk` / `entry_point` / `data_class` | Rủi ro và dữ liệu tạo ra nhu cầu quét |
| `rule_id` / `cwe` | Rule cụ thể và loại vấn đề |
| `enabled` / `gate` | Rule có chạy không, có chặn build không |
| `owner` / `decision_reason` | Người phụ trách và lý do chọn/loại |
| `coverage_limit` | Ngôn ngữ, helper, build mode hoặc luồng chưa được phủ |
| `last_reviewed` | Ngày đánh giá gần nhất và khi nào phải xem lại |

Không dùng duy nhất chỉ số “tổng rule đã bật” để báo cáo coverage. Nhiều rule trùng nhau có thể tạo nhiều finding trên cùng một lỗi; ngược lại, hàng trăm rule chung vẫn có thể bỏ sót lỗi phân quyền của từng bản ghi.

## 7. Thực hành chọn quy tắc với Semgrep

### 7.1. Chạy thử và xem kết quả

Giả sử đã cài **Semgrep CLI** theo hướng dẫn của nhà cung cấp và đang đứng trong repo thử nghiệm được phép kiểm tra:

```bash
# Chạy cấu hình gợi ý để khảo sát ban đầu.
semgrep scan --config auto --json --output semgrep-baseline.json .

# Sau khi đã có rule riêng trong thư mục rules/:
semgrep scan --config rules/ --json --output semgrep-custom.json .
```

`--config auto` có thể chọn rule từ nguồn bên ngoài theo ngữ cảnh công cụ; trong tổ chức có yêu cầu bảo mật/mạng chặt chẽ, cần xem xét **nguồn ruleset và cách mã/kết quả được xử lý**, hoặc dùng bản rule đã được kiểm duyệt và cố định phiên bản. Tên pack từ registry, danh sách rule và hỗ trợ phân tích có thể thay đổi; kiểm tra cấu hình đã resolve thay vì cho rằng `auto` luôn áp dụng một tập cố định.

Chạy baseline để hiểu tín hiệu trước. Xem lại rule ID, tệp, dòng, mức nghiêm trọng, message, nguồn dữ liệu và sink (nếu có). Một finding “HIGH” chưa được xác minh là một **cảnh báo**, không phải bằng chứng sẵn có của một đường khai thác.

### 7.2. Quy tắc tùy chỉnh minh họa

Ví dụ worker Python cần chú ý khi chương trình thực thi lệnh qua shell:

```yaml
# rules/python-process.yml
rules:
  - id: python.subprocess-shell-true
    languages: [python]
    severity: WARNING
    message: >-
      subprocess.run(..., shell=True) can be unsafe when command
      content is influenced by untrusted input. Review the data flow.
    metadata:
      category: security
      cwe: "CWE-78"
      technology: [python]
    pattern: subprocess.run(..., shell=True, ...)
```

Rule này nhắm tới **cách gọi có nguy cơ**: `shell=True`. Nó có thể báo cả đoạn mã chỉ chạy chuỗi lệnh cố định, không nhận dữ liệu bên ngoài; vì vậy cần đọc ngữ cảnh trước khi kết luận command injection. Mục tiêu là xác định nơi cần rà soát; để khẳng định đường khai thác, có thể cần phân tích luồng dữ liệu hoặc kịch bản kiểm thử bổ sung.

Ví dụ dùng để kiểm tra hành vi rule:

```python
import subprocess

# ruleid: python.subprocess-shell-true
subprocess.run(command_from_request, shell=True)

# ok: python.subprocess-shell-true
subprocess.run(["git", "status"], check=True)
```

Trong bộ test quy tắc của Semgrep, đặt mẫu mã có nhãn `ruleid`/`ok` theo cách công cụ hỗ trợ để xác nhận trường hợp cần bắt và trường hợp không được bắt. Tùy phiên bản CLI, dùng lệnh kiểm tra rule/test tương ứng được tài liệu chính thức mô tả; đừng đưa rule mới vào gate khi chưa có mẫu dương, âm và thử nghiệm trên code thật.

### 7.3. Khi cần rule dựa trên taint

Nếu ứng dụng có wrapper nội bộ, ví dụ `request_data()` đọc HTTP body rồi chuyển qua `run_task()`, quy tắc cú pháp nhìn một lệnh đơn lẻ có thể không đủ. Ta cần định nghĩa *source* (dữ liệu từ HTTP), *sink* (nơi chạy shell), đường lan truyền qua hàm và những sanitizer **đúng ngữ cảnh**. Cần phân biệt “kiểm tra chuỗi ký tự” với kiểm soát thực sự như dùng API không gọi shell hoặc truyền danh sách tham số đã giới hạn.

Khi taint rule báo ít finding hơn pattern rule, **không tự suy ra nó đúng hơn**; có thể nguồn dữ liệu chưa được mô hình hóa hoặc luồng liên tệp chưa nằm trong chế độ hỗ trợ. Giữ các kiểm thử hồi quy và rà soát thủ công ở những luồng có tác động lớn.

## 8. Thực hành chọn bộ query với CodeQL

CodeQL phân tích mã trong **CodeQL database** được tạo cho từng ngôn ngữ/commit với cấu hình phù hợp. Kết quả phụ thuộc cả **nguồn mã đã lập chỉ mục, chất lượng quá trình build/analysis và query suite** đã dùng. Không xem thông báo “scan passed” là đủ để kết luận phần lớn mã được phân tích nếu build sai hoặc một ngôn ngữ trong monorepo bị bỏ quên.

Trong các tích hợp CodeQL code scanning, có những lựa chọn phổ biến:

| Nhóm query | Mục đích chọn | Cân nhắc |
| --- | --- | --- |
| **Bộ mặc định (default)** | Bắt đầu với các kiểm tra bảo mật có độ chính xác và giá trị thực tiễn tốt theo cấu hình hiện có | Cần xác nhận chính xác tập query/phiên bản và loại rủi ro được phủ |
| **`security-extended`** | Mở rộng phạm vi kiểm tra an ninh khi nhóm có khả năng triage thêm | Có thể tăng thời gian phân tích và số finding cần xác minh |
| **`security-and-quality`** | Gộp thêm kiểm tra chất lượng mã khi chương trình có nhu cầu đó | Không nên coi mọi cảnh báo chất lượng như lỗ hổng bảo mật |
| **Custom query/query pack** | Xử lý API, sanitizer, wrapper, nguồn/sink riêng của tổ chức | Cần người duy trì, test query và quản lý phiên bản |

Ví dụ cấu hình **minh họa cho tích hợp GitHub CodeQL code scanning**:

```yaml
# codeql-config.yml
name: "Security-focused CodeQL"
queries:
  - uses: security-extended
paths-ignore:
  - "generated/**"
```

File trên mô tả chọn nhóm query và giới hạn đường dẫn; việc chọn **ngôn ngữ và build mode** nằm trong cấu hình workflow/runner tương ứng. `paths-ignore` có cách áp dụng và giới hạn tùy ngôn ngữ/chế độ phân tích, đặc biệt với ngôn ngữ biên dịch: cần kiểm tra behavior của tích hợp đang dùng, **không xem cấu hình này như cơ chế tuyệt đối ngăn mọi tệp bị phân tích**. Chỉ loại bỏ mã sinh tự động khi đã xác minh cách tạo, chủ sở hữu và tác động của nó.

### 8.1. Chọn query theo luồng rủi ro

- **Java Spring API:** ưu tiên query theo nguồn request đến SQL/command/file path và parser nguy hiểm; đối chiếu controller, service, repository và build Maven/Gradle.
- **TypeScript frontend:** ưu tiên query về DOM XSS, URL không tin cậy, xử lý dữ liệu HTML và các API trình duyệt nhạy cảm; kiểm tra query có hiểu framework/library đang dùng không.
- **Python worker:** ưu tiên query về dữ liệu từ queue/file đến deserialization, shell, filesystem, HTTP client và template; cần mô hình hóa nguồn ngoài HTTP.

Một query có thể phát hiện đoạn mã sink cụ thể nhưng không khẳng định route thực sự truy cập được. Nếu nghi có SSRF ở API staging, đối chiếu finding với route, kiểm tra chính sách allowlist và dùng kiểm thử tích hợp/DAST an toàn để xác minh đường đi mà không gửi request đến hệ thống không được phép.

### 8.2. Tiêu chí để mở rộng từ mặc định

Chuyển sang `security-extended` hoặc custom pack khi: rủi ro quan trọng chưa có coverage; team có năng lực xử lý finding; pipeline đủ tài nguyên; rule/query mới được kiểm tra trên code thật và có owner. Nếu mở rộng làm số cảnh báo nhiễu tăng đột biến, đo tỷ lệ xác nhận và chi phí triage trước khi bật gate cho toàn tổ chức.

## 9. Thiết kế bộ quy tắc theo lớp và theo dịch vụ

Một chiến lược dễ vận hành là chia quy tắc thành các lớp:

| Lớp | Ví dụ | Phương án áp dụng |
| --- | --- | --- |
| **A. Bắt buộc phổ quát** | Secret hard-coded, dùng API nguy hiểm rõ ràng, injection có độ tin cậy cao | Chạy mọi PR cho các ngôn ngữ được hỗ trợ, chú ý tránh trùng với secret scanner |
| **B. Theo ngôn ngữ/framework** | Java SQL, React DOM XSS, Python subprocess/deserialization | Chạy khi repo có framework và code path tương ứng |
| **C. Theo bề mặt rủi ro** | SSRF ở webhook/URL fetcher, upload path traversal, query SQL ở report API | Chạy theo dịch vụ, điểm vào và mức ưu tiên rủi ro |
| **D. Theo thư viện/kiến trúc riêng** | Wrapper nội bộ cho DB, sanitizer, custom API gateway | Rule/query riêng, có owner, test và lịch xem lại |
| **E. Khảo sát** | Rule mới, mức độ tin cậy chưa cao, nhóm rủi ro chưa hiểu rõ | Chạy báo cáo trước; không chặn CI đến khi xác minh |

**Một rule có thể nằm nhiều lớp về mặt khái niệm; trong cấu hình nên định danh rõ rule ID, nguồn và phiên bản để tránh hai pack sinh cảnh báo trùng lặp không cần thiết.**

### 9.1. Ma trận ví dụ cho hệ thống học tập

| Dịch vụ | Bộ rule/query khởi đầu | Bổ sung theo rủi ro | Test bổ trợ |
| --- | --- | --- | --- |
| `student-web` (React/TS) | Bộ rule bảo mật JS/TS + query mặc định CodeQL | DOM sink, unsafe redirect, client token, source từ URL | ZAP/web test cho XSS và hành vi trình duyệt |
| `enrollment-api` (Spring/Java) | Bộ rule Java + CodeQL security queries | SQLi, kiểm tra quyền gián tiếp, file upload, parser | API test hai tài khoản học viên; integration test query và phân quyền |
| `grade-worker` (Python) | Bộ rule Python + query bảo mật phù hợp | Queue source, subprocess, parser, path traversal, SSRF | Unit/integration test với tệp và sự kiện mẫu |

Đối với **IDOR/BOLA**, không nên tạo chất lượng ảo bằng cách chỉ thêm rule “endpoint cần auth” rồi tuyên bố đã phủ ủy quyền. Việc xác thực người dùng không tự chứng minh rằng người đó có quyền với **bản ghi cụ thể**. Phải có test theo role, đối tượng và tenant.

## 10. Triage cảnh báo và xử lý false positive

### 10.1. Quy trình xác minh có bằng chứng

Khi nhận finding, đọc đủ:

1. **Rule ID và ý nghĩa:** rule tìm API nguy hiểm, source–sink hay cấu hình framework? Có nhãn CWE phù hợp?
2. **Đường mã:** dữ liệu nguồn nào điều khiển sink; có wrapper, validator hoặc sanitizer thực sự hiệu quả không?
3. **Khả năng tiếp cận:** đoạn mã có được build, chạy, gọi từ điểm vào hoặc xử lý dữ liệu ngoài tin cậy không?
4. **Tác động:** dữ liệu/quyền có thể bị ảnh hưởng; có kiểm soát bổ sung như parameter binding hoặc allowlist không?
5. **Kết quả xác minh:** confirmed, false positive, accepted risk, needs investigation; gắn người xử lý và bằng chứng.
6. **Kiểm thử lại:** sau fix hoặc cập nhật rule, chạy lại SAST và test hành vi tương ứng; xem phát hiện có biến mất do sửa thật hay vì giảm coverage.

Ví dụ, rule báo `subprocess.run(..., shell=True)` ở một script nội bộ. Nếu input là chuỗi hằng, không chịu ảnh hưởng người dùng và chạy trong môi trường khóa quyền phù hợp, đó có thể là cảnh báo cần giảm ưu tiên hoặc ngoại lệ có lý do; nếu input đến từ tên tệp trong hàng đợi của học viên, phải phân tích kỹ trước khi kết luận và sửa phù hợp.

### 10.2. Phân biệt các trạng thái

| Trạng thái | Dùng khi | Bằng chứng cần có |
| --- | --- | --- |
| `confirmed` | Đã xác minh rủi ro thực tế trong mã/cấu hình | Nguồn–sink, điều kiện khai thác hoặc kết quả test an toàn |
| `false_positive` | Rule áp dụng sai hoặc đã có kiểm soát loại bỏ được rủi ro được báo | Đoạn code và lập luận kỹ thuật, phiên bản scanner |
| `accepted_risk` | Rủi ro có thật nhưng tổ chức chấp nhận có thời hạn | Owner, lý do nghiệp vụ, kiểm soát bù trừ, người phê duyệt, thời hạn xem lại |
| `needs_investigation` | Chưa đủ dữ liệu để xác minh | Câu hỏi cần giải, người xử lý và hạn hoàn thành |
| `fixed_and_retested` | Đã sửa và xác minh lại | Commit/PR, regression test, phiên bản triển khai hoặc kết quả quét lại |

Không lạm dụng các suppression dạng comment để “làm sạch” báo cáo; mỗi ngoại lệ phải gắn với finding cụ thể và kiểm soát thay đổi. Trong kết quả từ code scanning, cảnh báo trùng giữa pack/rule nên được nhóm để xử lý nguyên nhân gốc, không cộng số finding như thể là những lỗ hổng độc lập.

## 11. Tích hợp bộ quy tắc vào CI/CD

| Giai đoạn | Nội dung kiểm tra | Tiêu chí quyết định |
| --- | --- | --- |
| **PR, vòng phản hồi nhanh** | Rule mức tin cậy cao phù hợp phần mã thay đổi; chạy Semgrep theo repo/ngôn ngữ; CodeQL khi có pipeline phù hợp | Chặn finding mới đã được xác minh nghiêm trọng; để lại đường xử lý ngoại lệ |
| **Sau merge / build chính** | Bộ rule đầy đủ hơn, CodeQL security suite, nhiều ngôn ngữ và mã nền | Xác nhận build/phân tích hoàn chỉnh, ghi report gắn commit |
| **Theo lịch** | Security extended, rule thử nghiệm, kiểm tra lại baseline và suppression | Triage theo đợt, đo nhiễu, cập nhật rule khi nguồn nguy cơ thay đổi |
| **Sau deploy staging** | ZAP và test API theo luồng được phép | Kiểm chứng hành vi runtime của những finding quan trọng; không mặc định DAST thấy mọi nhánh |
| **Sau sửa lỗi / thay framework** | Regression test của rule và test nghiệp vụ | Không tái xuất hiện lỗi, không làm mất coverage do cấu hình mới |

### 11.1. Ví dụ cách tổ chức lệnh trong pipeline

Sau khi chọn bộ rule nội bộ trong thư mục `rules/`, pipeline có thể gọi:

```bash
# Chạy cùng commit với bản build cần kiểm tra.
semgrep scan --config rules/ --json --output semgrep-results.json .

# Chỉ dùng chế độ fail-on-findings khi rule đã đủ độ tin cậy
# và chính sách xử lý finding đã được xác định rõ.
semgrep scan --config rules/ --error .
```

`--error` có thể khiến job thất bại vì finding được quy tắc tìm thấy; nếu đưa vào hệ thống chưa triage baseline, nhiều cảnh báo cũ có thể làm PR của mọi nhóm bị chặn. Các tổ chức thường phân biệt *finding mới* với nợ bảo mật hiện hữu, áp dụng quality gate theo mức độ/tính chắc chắn và có cơ chế ngoại lệ có kiểm soát. Cần xác nhận cách tính finding mới của công cụ/CI đang dùng thay vì tự xem đầu ra hai lần quét là so sánh chính xác.

CodeQL cũng cần nhận biết nhánh và sự kiện chạy, chọn đúng ngôn ngữ, query suite và cơ chế upload/hiển thị báo cáo nếu dùng code scanning. Bản quét trên code chưa compile đúng hoặc thiếu module phải được ghi là **coverage incomplete**, không phải “pass security”.

### 11.2. Chỉ số nên báo cáo

- **Language/repository coverage:** số repo/ngôn ngữ cần quét được phân tích thành công trên tổng phạm vi.
- **Risk-rule coverage:** các đường rủi ro quan trọng có rule/query hoặc test thay thế với bằng chứng, kèm khoảng trống.
- **Finding validation rate:** tỷ lệ finding được xác minh so với số đã triage, tách theo rule và ngôn ngữ.
- **False positive burden:** thời gian dành cho cảnh báo sai và những rule tạo nhiễu lớn.
- **Time to remediate:** thời gian sửa finding đã xác minh, phân theo mức ưu tiên.
- **Pipeline health:** thời gian quét, tỷ lệ chạy thành công và các lần không phân tích được ngôn ngữ/build.

**Tránh coi “nhiều findings = quét tốt” hoặc “ít findings = code an toàn”.** Chỉ số hữu ích nhất là những đường rủi ro quan trọng đã được phân tích và có kiểm chứng.

### 11.3. Bảo vệ dữ liệu và tính tái hiện

Kết quả quét có thể chứa đoạn code, tên đường dẫn nội bộ, bằng chứng dữ liệu và đôi khi là thông tin nhạy cảm. Chỉ tải báo cáo lên vị trí được phép; tránh đưa secret/token thật vào log và artifact. Ghi lại phiên bản Semgrep/CodeQL, ruleset/query pack, commit, ngôn ngữ, cấu hình build và thời gian quét. Cố định phiên bản rule/pack được kiểm duyệt hoặc áp dụng quy trình review khi nâng phiên bản để hạn chế thay đổi bất ngờ.

## 12. Bài tập thực hành có đáp án định hướng

**Tình huống:** nền tảng học tập thêm endpoint `POST /api/submissions/import` (Java) nhận tệp CSV, phát sự kiện sang worker Python, và frontend TypeScript hiển thị phản hồi nhập dữ liệu. Nền tảng hiện chạy bộ rule JavaScript chung, chưa có rule Java/Python. Báo cáo SAST hiện tại là “0 findings”.

**Yêu cầu 1 — Lập bảng phạm vi tối thiểu.** Xác định ba thành phần, ngôn ngữ, điểm vào, dữ liệu do người học điều khiển và các sink:

| Thành phần | Nguồn không tin cậy | Sink có thể nguy hiểm | Rule cần cân nhắc |
| --- | --- | --- | --- |
| API Java | Multipart CSV, tên tệp, metadata | Parser, truy cập tệp, CSDL, phát queue | File/path traversal, injection và kiểm tra parser phù hợp Java |
| Worker Python | Nội dung sự kiện, dữ liệu tệp được đọc lại | Parser, subprocess, filesystem, HTTP client | Command injection, unsafe deserialization, path traversal, SSRF |
| Frontend TypeScript | Thông điệp lỗi/tên tệp từ API | HTML/DOM renderer, điều hướng URL | DOM XSS, raw HTML, URL không tin cậy |

**Yêu cầu 2 — Chọn công cụ và độ phủ.** Thêm ruleset Java/Python phù hợp, giữ rule TypeScript/frontend, đối chiếu CodeQL theo ngôn ngữ có hỗ trợ, và tạo test cho import CSV/queue/DOM. Không cho rằng Semgrep chạy xong trên frontend đồng nghĩa với API Java hay worker Python đã được quét.

**Yêu cầu 3 — Xử lý cảnh báo.** Semgrep phát hiện worker có `shell=True`, nhưng vị trí đó chạy một lệnh cố định không nhận dữ liệu từ queue. Phân tích đường dữ liệu; có thể giảm ưu tiên hoặc đánh dấu false positive nếu có bằng chứng đủ mạnh. Nếu có chuỗi lệnh ghép từ tên tệp do người dùng gửi, ưu tiên xử lý và xác minh an toàn trước khi đóng.

**Yêu cầu 4 — CI/CD.** Cho rule mới chạy ở chế độ báo cáo trên PR trong giai đoạn hiệu chỉnh; bổ sung test dương/âm, người chịu trách nhiệm và policy; khi dữ liệu triage đủ tin cậy, mới bật gate theo mức rủi ro phù hợp. Dùng DAST/API test trên staging được phép để quan sát luồng import, nhưng không suy diễn ZAP có thể quét trực tiếp mọi nội dung trong worker không có HTTP endpoint.

## 13. Checklist lựa chọn bộ quy tắc trước khi chốt cấu hình

- [ ] Đã liệt kê repo, ngôn ngữ, framework, module cần build và phiên bản thực tế.
- [ ] Có bản đồ điểm vào, dữ liệu nhạy cảm, source–sink và ranh giới tin cậy cho từng dịch vụ.
- [ ] Mỗi bộ rule có lý do gắn với rủi ro cụ thể và thông tin nguồn/phiên bản.
- [ ] Rule/query hỗ trợ đúng ngôn ngữ, framework và chế độ phân tích đang sử dụng.
- [ ] Đã xác minh các khoảng trống do thư viện wrapper, code sinh tự động, mô hình taint và build mode.
- [ ] Custom rule có mẫu dương/âm và có người bảo trì.
- [ ] Baseline đã được chạy trên commit rõ ràng, các phát hiện quan trọng được triage với bằng chứng.
- [ ] Rule chặn CI đã được hiệu chỉnh; có chính sách xử lý nợ bảo mật và ngoại lệ có kiểm soát.
- [ ] Các luồng nghiệp vụ khó phát hiện tĩnh có test bổ trợ; DAST dùng đúng scope staging.
- [ ] Có thống kê coverage, tỷ lệ xác nhận, false positive, thời gian quét và lịch đánh giá lại ruleset.

**Kết luận học tập:** Bộ quy tắc SAST tốt phải **phù hợp mã đang viết**, **gắn với nguy cơ của ứng dụng**, **được xác minh trên dữ liệu thực tế** và **có thể duy trì trong CI/CD**. Semgrep và CodeQL tạo ra tín hiệu từ mã nguồn; công việc của người làm DevSecOps là chuyển tín hiệu đó thành kết quả kiểm tra có căn cứ, kết hợp DAST và test nghiệp vụ để không bỏ sót những rủi ro nằm ngoài khả năng của rule.
