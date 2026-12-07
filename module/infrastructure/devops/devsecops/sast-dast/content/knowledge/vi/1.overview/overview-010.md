# Thuật ngữ và thứ tự học để triển khai SAST/DAST từ cơ bản đến vận hành

## 1. Mục tiêu và bức tranh tổng thể

Trong DevSecOps, **SAST (Static Application Security Testing)** phân tích mã nguồn hoặc biểu diễn trung gian của chương trình để tìm các mẫu có khả năng gây lỗ hổng; **DAST (Dynamic Application Security Testing)** tương tác với ứng dụng đang chạy qua giao diện có thể truy cập, thường là HTTP/API, để quan sát những vấn đề bảo mật biểu hiện khi thực thi. Hai kỹ thuật có góc nhìn khác nhau và được sử dụng bổ sung cho nhau trong vòng đời phát triển phần mềm.

Sau bài này, người học có thể:

1. Giải thích đúng các thuật ngữ phổ biến trong một báo cáo SAST/DAST, đặc biệt là mức độ nghiêm trọng, độ tin cậy, bằng chứng và cảnh báo sai.
2. Nhận biết nên dùng SAST, DAST hoặc cả hai cho từng kiểu rủi ro.
3. Thực hiện một vòng kiểm tra cơ bản bằng **Semgrep**, **CodeQL** và **OWASP ZAP**, rồi đọc và xác minh kết quả.
4. Xếp thứ tự triển khai từ thử nghiệm trên máy cá nhân đến kiểm tra có kiểm soát trong CI/CD và vận hành định kỳ.
5. Đưa ra tiêu chí xử lý cảnh báo, sửa lỗi, ngoại lệ và tiêu chí chặn phát hành có thể kiểm chứng.

Điểm xuất phát quan trọng: **kết quả công cụ là tín hiệu cần điều tra**. Một cảnh báo không tự động chứng minh ứng dụng có thể bị khai thác; một lần quét sạch cũng không chứng minh ứng dụng không có lỗ hổng.

## 2. Từ vựng cốt lõi

### 2.1. Hai kỹ thuật chính và các kỹ thuật liên quan

| Thuật ngữ | Ý nghĩa và cách dùng |
| --- | --- |
| **SAST** | Phân tích mã, luồng dữ liệu hoặc cú pháp mà không cần gửi yêu cầu tấn công đến ứng dụng chạy thật. Hữu ích khi review pull request, tìm điểm sử dụng API không an toàn và lần theo đường đi của dữ liệu. |
| **DAST** | Gửi yêu cầu và phân tích phản hồi/hành vi của ứng dụng đang chạy. Hữu ích cho cấu hình HTTP, xác thực, phiên làm việc, đầu vào có thể khai thác và rủi ro xuất hiện sau triển khai. |
| **SCA (Software Composition Analysis)** | Kiểm tra thư viện/phụ thuộc và rủi ro đi kèm, như phiên bản có CVE. Đây là lớp kiểm tra riêng, không đồng nghĩa với SAST. |
| **Secret scanning** | Phát hiện khóa API, mật khẩu hoặc token vô tình được đưa vào mã/kho chứa. Có thể tích hợp vào quy trình kiểm tra nhưng là mục tiêu khác SAST/DAST. |
| **IAST** | Phân tích bảo mật từ bên trong quá trình thực thi bằng cơ chế quan sát/instrumentation; kết hợp một phần thông tin động và nội bộ ứng dụng. |
| **Threat modeling** | Phân tích tài sản, tác nhân, điểm tin cậy, luồng dữ liệu và kịch bản tấn công để quyết định nên kiểm tra gì trước. |
| **Attack surface (bề mặt tấn công)** | Tập giao diện có thể bị tương tác hoặc lạm dụng: endpoint, cổng, form, API, chức năng upload, tác vụ quản trị… |
| **Test scope (phạm vi kiểm tra)** | Ứng dụng, tên miền, API, tài khoản, môi trường và loại phép thử được phép kiểm tra. Đặc biệt quan trọng với DAST. |

**So sánh trong thực tế**

| Tiêu chí | SAST | DAST |
| --- | --- | --- |
| Đối tượng | Mã nguồn, mô hình cú pháp/luồng dữ liệu | Ứng dụng đang chạy, endpoint, HTTP/API |
| Thời điểm phù hợp | Khi viết mã, review PR, build CI | Sau khi triển khai môi trường kiểm thử/staging |
| Cần ứng dụng chạy? | Thường không; một số ngôn ngữ/kiểu phân tích cần bước build hoặc cơ sở dữ liệu mã | Có |
| Phát hiện tiêu biểu | Nối chuỗi thành SQL, dùng hàm nguy hiểm, kiểm tra quyền còn thiếu ở một đường đi mã | Header bảo mật thiếu, cookie cấu hình kém, phản hồi rò rỉ thông tin, hành vi endpoint bất thường |
| Bằng chứng điển hình | File, dòng mã, rule/query, đường đi từ nguồn đến điểm nguy hiểm | URL, phương thức, tham số, request/response đã làm sạch dữ liệu nhạy cảm |
| Giới hạn chính | Có thể không hiểu đủ ngữ cảnh runtime, cấu hình hoặc đường đi thực tế | Có thể bỏ sót nhánh chưa truy cập, logic cần đăng nhập, mã không lộ qua giao diện |
| Rủi ro khi quét | Tốn thời gian/CPU, báo nhiều cảnh báo | Có thể tạo tải, thay đổi dữ liệu hoặc kích hoạt hành vi nghiệp vụ tùy chế độ quét |

Ví dụ: SAST có thể phát hiện câu SQL được ghép từ đầu vào người dùng trong source. DAST chỉ phát hiện được hành vi liên quan nếu endpoint tương ứng đang hoạt động, scanner đi tới đúng trạng thái và có phép thử phù hợp. Ngược lại, DAST có thể chỉ ra một HTTP response thiếu header bảo mật ở cấu hình triển khai mà phân tích riêng mã nguồn không thấy.

### 2.2. Cách đọc một phát hiện

| Thuật ngữ | Cần hiểu chính xác |
| --- | --- |
| **Rule / query** | Quy tắc kiểm tra: mẫu mã, ràng buộc luồng dữ liệu hoặc điều kiện trên request/response. Mỗi rule có phạm vi và giới hạn riêng. |
| **Finding / alert** | Một kết quả công cụ gắn với vị trí và điều kiện cụ thể; chưa mặc nhiên là lỗ hổng xác thực. |
| **Evidence** | Dấu vết hỗ trợ kết luận: đoạn mã, luồng dữ liệu, request/response, log kiểm thử, ảnh chụp đã che thông tin nhạy cảm. |
| **Source / sink** | Trong phân tích dữ liệu nhiễm bẩn (taint analysis), source là nơi dữ liệu không đáng tin vào hệ thống; sink là thao tác nhạy cảm có thể bị tác động, chẳng hạn câu truy vấn SQL hoặc lệnh hệ điều hành. |
| **Sanitizer / validation** | Bước kiểm tra, mã hóa hoặc biến đổi dữ liệu để đáp ứng ngữ cảnh sử dụng. Không phải mọi cách làm sạch đều phù hợp với mọi sink. |
| **Reachability** | Một đường đi mã hoặc chức năng có thể thực sự được gọi trong ngữ cảnh vận hành đang xét. |
| **Severity** | Mức độ nghiêm trọng do công cụ hoặc nhóm đánh giá gán; cần xét thêm ảnh hưởng, tài sản, khả năng khai thác và phạm vi bị tác động. |
| **Confidence** | Độ chắc chắn của kết quả phân tích. Confidence cao không đồng nghĩa với tác động nghiệp vụ cao. |
| **True positive (TP)** | Phát hiện đã được xác minh là có vấn đề thật trong ngữ cảnh xét. |
| **False positive (FP)** | Công cụ báo nhưng sau khi xác minh, điều kiện bị báo không tạo thành vấn đề bảo mật như mô tả. |
| **False negative (FN)** | Có lỗ hổng thật nhưng phép kiểm tra không phát hiện. Không có alert vẫn có thể có FN. |
| **CWE / CVE / CVSS** | CWE phân loại kiểu điểm yếu; CVE định danh một lỗ hổng đã được công bố; CVSS là hệ thống chấm điểm mức độ nghiêm trọng. Một finding tự viết không nhất thiết có CVE. |
| **SARIF** | Định dạng dữ liệu chuẩn cho kết quả phân tích tĩnh, thường dùng để gom và hiển thị alert trong nền tảng phát triển. |
| **Baseline** | Tập kết quả đã biết hoặc trạng thái ban đầu dùng để so sánh lần quét mới, giúp phân biệt nợ bảo mật cũ với vấn đề mới. |
| **Suppression / exception** | Quyết định tạm bỏ qua một cảnh báo có lý do, người chịu trách nhiệm và thời hạn xem xét lại; không đồng nghĩa với sửa lỗ hổng. |
| **Quality / security gate** | Điều kiện tự động cho phép hoặc chặn một bước của pipeline dựa trên kết quả và chính sách đã thống nhất. |

**Không đánh đồng severity với priority.** Một cảnh báo có severity cao nhưng endpoint chỉ tồn tại trong công cụ thử nghiệm cô lập có thể được xử lý khác với một cảnh báo severity trung bình trên dịch vụ thanh toán internet-facing. Khi ưu tiên, nên cân nhắc bằng chứng khai thác, mức độ phơi lộ, tài sản bị tác động và biện pháp giảm thiểu đang tồn tại.

## 3. Thứ tự học và thứ tự triển khai

Mục tiêu học không phải chạy được thật nhiều công cụ ngay từ đầu mà là đi từ khả năng **hiểu kết quả**, **xác minh**, **sửa lỗi**, rồi mới **tự động chặn lỗi mới**.

~~~mermaid
flowchart TD
    A["0. Hiểu ứng dụng, rủi ro và phạm vi"] --> B["1. SAST cơ bản với Semgrep"]
    B --> C["2. Phân tích sâu với CodeQL"]
    C --> D["3. DAST trên staging với ZAP"]
    D --> E["4. Xác minh, sửa và quét lại"]
    E --> F["5. Đưa vào CI/CD theo mức rủi ro"]
    F --> G["6. Vận hành, đo lường và cải tiến"]
    G -->|Phản hồi để chỉnh rule và phạm vi| B
~~~

| Chặng | Kiến thức cần có | Bài thực hành tối thiểu | Đầu ra để chuyển chặng |
| --- | --- | --- | --- |
| **0 — Nền tảng** | HTTP, API, auth/session, trust boundary, OWASP Top 10, CWE cơ bản | Vẽ luồng dữ liệu và liệt kê endpoint/tài khoản được phép kiểm tra | Danh sách tài sản, phạm vi, giả định và môi trường thử |
| **1 — SAST nhập môn** | Rule, pattern matching, vị trí mã, severity/confidence | Chạy Semgrep trên một repository nhỏ và mở từng finding | Báo cáo có kết luận kiểm tra thủ công cho ít nhất vài alert |
| **2 — SAST theo luồng dữ liệu** | Source, sink, sanitizer, call path, query suite | Chạy CodeQL hoặc đọc kết quả CodeQL cho một project hỗ trợ | Giải thích được vì sao dữ liệu đi tới sink nguy hiểm |
| **3 — DAST cơ bản** | HTTP proxy, spider/crawl, quét thụ động/chủ động, session | Dùng ZAP baseline với staging/lab đã được cho phép | Xác nhận endpoint đã đi qua, báo cáo và ảnh hưởng quan sát được |
| **4 — Triage và remediation** | TP/FP/FN, mức ưu tiên, biện pháp sửa, regression test | Xác minh một finding, sửa và quét lại | Bằng chứng trước/sau và lý do đóng hoặc chấp nhận rủi ro |
| **5 — Tự động hóa** | Job CI, artifacts, SARIF, secrets, gate, staging deployment | Thêm SAST cho PR và DAST sau deploy staging | Pipeline chạy ổn định, chỉ ra ai xử lý khi job thất bại |
| **6 — Vận hành** | Baseline, ngoại lệ có hạn, ownership, SLAs nội bộ, metrics | Theo dõi alert mới và rà soát ngoại lệ định kỳ | Dashboard đơn giản, lịch quét và quy trình phản ứng rõ ràng |

Có thể triển khai Semgrep và ZAP song song nếu nhóm đã có nền tảng HTTP tốt; thứ tự trên ưu tiên việc hiểu và xử lý alert trước khi mở rộng số công cụ.

## 4. Chặng 0: Chuẩn bị đối tượng kiểm tra

Trước khi quét, hãy trả lời những câu hỏi sau bằng tài liệu ngắn: repository nào thuộc phạm vi? Ứng dụng dùng ngôn ngữ/framework gì? Endpoint nào public, endpoint nào yêu cầu đăng nhập? Có môi trường staging hoặc lab cô lập không? Tài khoản nào được cấp riêng cho kiểm thử? Ai nhận báo cáo và ai có quyền quyết định ngoại lệ?

Chọn một ứng dụng thử nghiệm nhỏ có mã nguồn mà bạn kiểm soát. Với DAST, nên dùng **staging hoặc lab có quyền kiểm thử rõ ràng**, dữ liệu giả, khả năng khôi phục và giới hạn tốc độ. Không mặc định chạy active scan trên production: payload có thể làm thay đổi trạng thái, ghi dữ liệu, tăng tải hoặc kích hoạt hành vi không mong muốn. Ngay cả crawler của baseline scan cũng gửi request và có thể chạm vào endpoint tạo tác dụng phụ nếu thiết kế ứng dụng không tuân thủ HTTP semantics.

Một phạm vi mẫu đủ rõ gồm: URL staging, dải đường dẫn/API cho phép, tài khoản thử riêng, khoảng thời gian quét, loại phép thử được cho phép, giới hạn tốc độ và người liên hệ khi có sự cố. Phạm vi này là điều kiện đầu vào cho DAST, không phải phần cấu hình có thể bỏ qua.

## 5. Chặng 1: Học SAST bằng Semgrep

**Semgrep** dùng rule để tìm các mẫu mã hoặc luồng dữ liệu có ý nghĩa bảo mật. Bắt đầu bằng cấu hình rule có sẵn để tập đọc báo cáo, sau đó thu hẹp rule theo ngôn ngữ, framework và loại rủi ro thực tế.

Giả sử Semgrep CLI đã được cài và repository đang ở thư mục làm việc:

~~~bash
semgrep --version
semgrep scan --config auto .
semgrep scan --config auto --json --output semgrep.json .
~~~

Tùy cấu hình, lựa chọn **auto** có thể tải rule từ registry và cần truy cập mạng. Kết quả phụ thuộc bộ rule, phiên bản công cụ và mã được quét; không nên coi số lượng finding là thước đo trực tiếp của độ an toàn. Khi vận hành CI, cần chốt phiên bản Semgrep và bộ rule đã kiểm thử để kết quả có thể tái hiện.

Khi mở một cảnh báo, hãy đọc theo thứ tự: **rule → file/dòng → đoạn mã → đường đi dữ liệu → điều kiện khai thác → khuyến nghị sửa**. Đánh dấu phần nào là quan sát từ công cụ và phần nào là kết luận sau xác minh của bạn.

Ví dụ mã Node.js dưới đây có nguy cơ SQL injection nếu dữ liệu từ query string được nối trực tiếp vào câu SQL:

~~~javascript
app.get("/items", async (req, res) => {
  const name = req.query.name;
  const result = await pool.query(
    "SELECT id, name FROM items WHERE name = '" + name + "'"
  );
  res.json(result.rows);
});
~~~

Một rule phù hợp có thể chỉ ra thao tác nối chuỗi ở câu truy vấn. Cách sửa nên dùng **parameterized query**, chẳng hạn với PostgreSQL:

~~~javascript
app.get("/items", async (req, res) => {
  const name = req.query.name;
  const result = await pool.query(
    "SELECT id, name FROM items WHERE name = $1",
    [name]
  );
  res.json(result.rows);
});
~~~

Việc dùng tham số hóa xử lý đúng nguyên nhân chính là dữ liệu không được trở thành cú pháp SQL. Chỉ lọc một vài ký tự bằng biểu thức chính quy thường không phải cách thay thế đáng tin cậy.

**Bài tập kiểm chứng:** tìm một finding liên quan dữ liệu đầu vào, xác định được source và sink, kiểm tra mã sửa, thêm kiểm thử hồi quy cho đầu vào đặc biệt và chạy lại rule. Nếu không có finding, đừng tự kết luận hệ thống an toàn; hãy kiểm tra liệu rule và tệp cần quét có được bao phủ hay không.

## 6. Chặng 2: Hiểu phân tích sâu bằng CodeQL

**CodeQL** biểu diễn code thành cơ sở dữ liệu có thể truy vấn. Query có thể kiểm tra quan hệ giữa lời gọi hàm, kiểu dữ liệu và luồng từ source đến sink. Nó hữu ích khi một vấn đề không thể mô tả chỉ bằng một mẫu chuỗi đơn giản.

Ví dụ với một project JavaScript/TypeScript và CodeQL CLI cùng các query pack phù hợp đã được cài:

~~~bash
codeql database create codeql-db --language=javascript-typescript --source-root=.
codeql database analyze codeql-db codeql/javascript-queries --format=sarif-latest --output=codeql.sarif
~~~

Các ngôn ngữ khác có yêu cầu trích xuất hoặc build riêng; lệnh minh họa trên không phải cấu hình dùng nguyên xi cho mọi project. Hãy tham chiếu phiên bản CLI, query pack và chế độ build thích hợp với stack đang sử dụng.

Khi đọc trace của một query bảo mật, tập trả lời:

1. Dữ liệu không đáng tin đi vào từ đâu? (ví dụ: tham số HTTP hoặc file upload)
2. Nó đi qua những hàm, biến hoặc module nào?
3. Có kiểm tra, phân quyền, escape hoặc parameterization đúng ngữ cảnh trước khi đến sink không?
4. Đường đi có thể xảy ra trong ứng dụng thực tế không?
5. Bản sửa cần đặt ở điểm nào để ngăn **nguyên nhân gốc**, thay vì chỉ làm biến mất một cảnh báo?

Semgrep thường là điểm bắt đầu thuận tiện cho rule rõ ràng và phản hồi nhanh; CodeQL có giá trị khi muốn phân tích sâu các quan hệ trong mã. Cả hai đều vẫn cần kiểm tra ngữ cảnh và đối chiếu với test/runtime.

## 7. Chặng 3: Học DAST bằng OWASP ZAP

**OWASP ZAP (Zed Attack Proxy)** có thể quan sát HTTP traffic, khám phá đường dẫn và chạy các phép kiểm tra bảo mật. Cần phân biệt:

- **Passive scan:** phân tích các request/response đã quan sát mà không chủ động chèn payload tấn công vào chúng.
- **Spider/crawl:** gửi request để khám phá trang và endpoint. Dù không phải active attack, thao tác này vẫn tạo traffic và có thể ảnh hưởng ứng dụng.
- **Active scan:** gửi các payload/biến thể yêu cầu để thử khai thác lỗi; chỉ dùng khi được cho phép và trên phạm vi kiểm soát.

Với ứng dụng lab đang chạy ở cổng 3000 trên **máy Linux dùng Docker host networking**, có thể thử baseline scan:

~~~bash
docker run --rm --network host ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t http://127.0.0.1:3000
~~~

Môi trường Docker Desktop hoặc runner khác có quy tắc kết nối đến host riêng; cần thay cách kết nối và URL cho đúng mạng của ứng dụng. ZAP baseline thường dùng spider cùng passive scanner, giúp bắt đầu an toàn hơn active scan nhưng vẫn yêu cầu phạm vi được cấp quyền.

Với website có đăng nhập, kết quả quét khi chưa xác thực thường chỉ bao phủ trang công khai. Hãy thiết lập context, cơ chế xác thực và test user theo hướng dẫn của ZAP; nếu thiếu bước đó, báo cáo phải ghi rõ **không bao phủ luồng sau đăng nhập**. API dựa trên OpenAPI có thể cần import mô tả API để tăng khả năng khám phá endpoint; vẫn phải kiểm tra các request cần trạng thái nghiệp vụ.

Khi đọc alert ZAP, đối chiếu URL, phương thức, tham số, mức độ rủi ro, độ tin cậy và bằng chứng. Ví dụ một cảnh báo thiếu header trên trang public có thể xác minh bằng cách xem response headers và kiểm tra chính sách bảo mật tương ứng. Với SQL injection, baseline scan không đủ để kết luận khả năng khai thác; cần phép thử phù hợp trong lab/staging được cho phép và kiểm tra thêm log hoặc hành vi backend.

**Bài tập kiểm chứng:** ghi danh sách những route ZAP thực sự đã đi tới, phân biệt alert xác minh được với alert cần điều tra, nêu rõ điều kiện đăng nhập và chế độ scan. Đừng ghi “đã quét toàn bộ ứng dụng” nếu chưa đo độ bao phủ endpoint/luồng nghiệp vụ.

## 8. Chặng 4: Triage, cảnh báo sai và sửa lỗi

Một quy trình xử lý alert nên có cùng cấu trúc, bất kể công cụ:

1. **Chuẩn hóa:** lưu công cụ, phiên bản, rule/query ID, thời điểm, commit hoặc bản triển khai, vị trí/URL, severity, confidence và evidence.
2. **Xác minh phạm vi:** tệp có nằm trong code chạy thật không? Endpoint có truy cập được không? Vai trò nào có thể gọi? Có cấu hình hoặc bảo vệ runtime làm thay đổi kết luận không?
3. **Xác minh nguyên nhân:** lần theo input đến sink (SAST) hoặc tái hiện hành vi trên staging (DAST), dùng dữ liệu và tài khoản kiểm thử.
4. **Phân loại:** xác nhận TP, FP, trùng lặp, chưa đủ dữ liệu, hoặc rủi ro có thật được tạm chấp nhận theo quy trình.
5. **Khắc phục:** sửa nguyên nhân gốc; thêm unit/integration/security regression test phù hợp.
6. **Quét lại và đóng:** lưu bằng chứng kết quả mới, commit chứa bản sửa, người xác minh và lý do đóng.

Ví dụ một cảnh báo SQL injection có thể là **false positive** nếu truy vấn thực tế luôn dùng tham số hóa đúng ngữ cảnh, còn chuỗi bị gắn cờ không bao giờ trở thành SQL được thực thi. Tuy nhiên, không được coi là FP chỉ vì “chạy thử chưa thấy lỗi”. Cần có lập luận kỹ thuật gắn với dòng mã, đường đi dữ liệu và điều kiện chạy.

Ghi nhận mẫu tối thiểu cho một alert:

| Trường | Ví dụ |
| --- | --- |
| ID | SEC-2026-014 |
| Nguồn | Semgrep / rule ID / commit |
| Vị trí | File, dòng mã hoặc endpoint |
| Kết luận | TP: dữ liệu query string đi thẳng vào SQL |
| Mức ưu tiên | Cao vì endpoint public và có dữ liệu quan trọng |
| Người xử lý | Chủ sở hữu service |
| Biện pháp | Dùng prepared statement và thêm integration test |
| Bằng chứng đóng | PR sửa lỗi, kết quả kiểm thử, lần quét lại |

Một ngoại lệ/suppression hợp lệ nên có **lý do cụ thể, liên kết bằng chứng, người duyệt, phạm vi chính xác và ngày hết hạn**. Tránh tắt cả bộ rule chỉ để pipeline trở lại màu xanh. Nếu cần chấp nhận rủi ro, đó là quyết định được ghi nhận và xem xét lại, không phải xử lý như false positive.

## 9. Chặng 5: Đưa kiểm tra vào CI/CD

Một lộ trình tích hợp giúp nhóm có phản hồi sớm mà vẫn kiểm soát cảnh báo:

~~~mermaid
flowchart LR
    A["Commit / Pull Request"] --> B["SAST: Semgrep, CodeQL"]
    B --> C["Triage alert mới"]
    C --> D["Build và kiểm thử"]
    D --> E["Deploy staging"]
    E --> F["DAST: ZAP baseline"]
    F --> G{"Kết quả cần xử lý?"}
    G -->|Có| H["Sửa, xác minh và quét lại"]
    H --> A
    G -->|Không| I["Đánh giá gate phát hành"]
~~~

**Vị trí đặt phép kiểm tra:**

| Điểm trong pipeline | Phép kiểm tra | Chính sách khởi đầu |
| --- | --- | --- |
| Trước commit hoặc trong IDE | Rule SAST nhanh và tập trung | Phản hồi sớm cho tác giả |
| Pull request | Semgrep và/hoặc CodeQL với rule phù hợp stack | Ưu tiên **alert mới** và có độ tin cậy đủ cao; lưu báo cáo |
| Sau build/triển khai staging | ZAP baseline; quét API hoặc luồng đã xác thực khi cấu hình được | Thu thập bằng chứng, kiểm tra độ bao phủ; không scan production theo mặc định |
| Lịch kiểm tra staging đã được phê duyệt | DAST có phạm vi sâu hơn, bao gồm active scan nếu được cho phép | Có hạn chế tốc độ, dữ liệu test và đầu mối xử lý |
| Trước phát hành | Đối chiếu rủi ro còn mở, ngoại lệ và kết quả scan | Gate theo chính sách rủi ro của tổ chức, có người chịu trách nhiệm |

Ví dụ workflow GitHub Actions **tối thiểu cho Semgrep trên pull request**, minh họa bước kiểm tra có thể thực thi:

~~~yaml
name: security-sast
on:
  pull_request:
jobs:
  semgrep:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install Semgrep
        run: python -m pip install semgrep
      - name: Scan high-severity matches
        run: semgrep scan --config auto --error --severity ERROR .
~~~

Tham số **--error** khiến job trả mã lỗi khi có finding khớp điều kiện của lần quét; **--severity ERROR** lọc severity theo phân loại rule Semgrep. Đây là gate minh họa, chưa thay thế quy trình baseline/triage. Khi áp dụng thật, hãy **pin phiên bản** action, công cụ và bộ rule đã kiểm thử, định nghĩa chính sách cảnh báo mới, xử lý cảnh báo tồn đọng và lưu artifact theo chính sách lưu trữ của nhóm. Không bật chế độ chặn mọi finding ngay trên repository có nhiều nợ bảo mật chưa phân loại.

Với **CodeQL**, thêm job tạo database/analyze hoặc dùng tích hợp CodeQL phù hợp nền tảng Git để xuất/hiển thị SARIF và theo dõi finding theo commit. Với **ZAP**, thêm job sau khi deploy staging thành công; job nhận URL, context và tài khoản thử qua cấu hình/secret an toàn, chạy baseline trước, xuất báo cáo và chỉ mở rộng sang active scan sau khi xác nhận phạm vi. Không đưa credential, cookie, token hoặc dữ liệu người dùng thật vào log và artifact scan.

Chính sách gate tăng dần nên đi qua ba mức: **quan sát** (chạy, lưu kết quả), **cảnh báo có người phụ trách** (triage alert mới theo hạn xử lý), rồi **chặn có chọn lọc** (chỉ các trường hợp đã xác định về mức độ rủi ro, độ tin cậy và không có ngoại lệ hợp lệ). Nếu công cụ lỗi mạng, lỗi cài đặt hoặc không truy cập được staging, hãy phân loại đó là **scan failure**; không được ghi thành “không có lỗ hổng”.

## 10. Chặng 6: Vận hành sau khi pipeline đã chạy

Vận hành SAST/DAST là một vòng phản hồi liên tục:

- **Ownership:** mỗi repository/service có người tiếp nhận alert và người chịu trách nhiệm chính sách ngoại lệ.
- **Cadence:** SAST chạy theo thay đổi mã; DAST chạy sau thay đổi staging đáng kể và theo lịch phù hợp với độ phơi lộ của hệ thống.
- **Coverage:** theo dõi ngôn ngữ/repository được SAST bao phủ, endpoint/luồng đăng nhập thực sự được DAST đi qua, và khu vực chưa thể quét.
- **Triage:** đo tỷ lệ alert được xác minh, cảnh báo sai, thời gian phân loại và số finding đang quá hạn theo chính sách nội bộ.
- **Remediation:** theo dõi thời gian từ xác nhận đến sửa/kiểm thử lại, lỗi tái xuất hiện và phần nợ bảo mật còn được chấp nhận.
- **Rule tuning:** giảm nhiễu bằng rule phù hợp framework, cấu hình loại trừ tệp sinh tự động, suppression hẹp có hạn và kiểm thử rule trước khi phát hành.
- **An toàn quét:** giới hạn lưu log, che dữ liệu nhạy cảm, kiểm soát lịch và tần suất, có cách dừng scan khi ảnh hưởng môi trường.

Không nên lấy **số alert giảm** làm chỉ số thành công duy nhất: số này có thể giảm vì đã sửa lỗi, nhưng cũng có thể giảm vì scanner bỏ sót endpoint, cấu hình rule bị thu hẹp quá mức hoặc job ngừng chạy. Hãy đọc số alert cùng với mức độ bao phủ, chất lượng xác minh và kết quả remediation.

## 11. Bài thực hành kết hợp: một đường đi từ mã đến ứng dụng

Hãy sử dụng ứng dụng thử nghiệm được phép kiểm tra, có ít nhất một endpoint nhận dữ liệu người dùng:

1. **Định nghĩa phạm vi.** Ghi repository, commit, URL staging/lab, endpoint mục tiêu và tài khoản thử; bảo đảm có thể reset dữ liệu.
2. **SAST.** Chạy Semgrep; nếu stack hỗ trợ, dùng CodeQL để phân tích sâu một đường đi từ input tới sink. Ghi chính xác rule, file/dòng và giả thuyết rủi ro.
3. **DAST.** Chạy ZAP baseline trên lab/staging; kiểm tra endpoint đã được khám phá chưa và lưu bằng chứng HTTP đã làm sạch dữ liệu nhạy cảm. Nếu muốn kiểm chứng hành vi cần active scan, chỉ thực hiện trong phạm vi được cấp phép.
4. **Triage.** So sánh finding mã nguồn với hành vi runtime. Xác định điểm nào được xác minh, điểm nào mới là giả thuyết và khu vực nào chưa được bao phủ.
5. **Sửa và regression.** Thay thao tác không an toàn bằng API phù hợp, thêm kiểm thử, chạy lại SAST và kiểm tra lại hành vi trên staging.
6. **Đưa vào pipeline.** Bật PR scan, báo cáo sau deploy và quy tắc nhận việc; thử chủ động tạo một finding trong nhánh lab để quan sát gate hoạt động.

**Tiêu chí hoàn thành:** người học trình bày được ít nhất một alert đầy đủ gồm nguồn phát hiện, điều kiện để rủi ro xảy ra, bằng chứng xác minh, cách xử lý và kết quả quét lại. Báo cáo cũng phải chỉ rõ phạm vi chưa được kiểm tra thay vì suy diễn rằng công cụ đã bảo đảm an toàn toàn bộ ứng dụng.

## 12. Các nhầm lẫn cần tránh và câu hỏi tự kiểm tra

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “SAST chạy không có alert nên code an toàn.” | Có thể thiếu rule, thiếu ngôn ngữ hỗ trợ, thiếu đường đi phân tích hoặc tồn tại lỗi logic. |
| “DAST scan xong nên mọi API đã được kiểm tra.” | Scanner chỉ kiểm tra các route và trạng thái đã đi tới với quyền truy cập được cung cấp. |
| “Severity cao nghĩa là phải sửa trước tất cả.” | Ưu tiên còn phụ thuộc xác minh, phơi lộ, tác động nghiệp vụ và biện pháp giảm thiểu. |
| “False positive là cảnh báo chưa thử tái hiện được.” | FP cần chứng cứ lý giải vì sao điều kiện công cụ nêu không tạo ra lỗ hổng trong ngữ cảnh đó. |
| “Baseline scan của ZAP không thể ảnh hưởng hệ thống.” | Spider vẫn gửi HTTP request; active scan có rủi ro lớn hơn và cần kiểm soát riêng. |
| “Thêm gate càng nghiêm càng tốt.” | Gate chỉ hiệu quả khi rule, baseline, cách xử lý ngoại lệ và người chịu trách nhiệm đủ rõ. |

Tự trả lời bốn câu hỏi sau trước khi chuyển sang bài học chuyên sâu:

1. Vì sao một đường đi input → SQL được SAST cảnh báo có thể không xuất hiện trong báo cáo DAST?
2. Khi ZAP chỉ thấy trang đăng nhập, điều gì còn thiếu để đánh giá API dành cho người dùng đã xác thực?
3. Bằng chứng nào đủ để đóng một finding là false positive và khi nào phải dùng risk acceptance thay thế?
4. Nếu CI báo quét thành công nhưng không kiểm tra được staging do lỗi mạng, trạng thái nào đúng và ai cần xử lý?

**Lộ trình ghi nhớ:** hiểu phạm vi → dùng Semgrep đọc cảnh báo mã → dùng CodeQL hiểu luồng dữ liệu → dùng ZAP quan sát ứng dụng chạy → xác minh và sửa → tích hợp CI/CD → đo độ bao phủ và vận hành. Mỗi công cụ đóng góp một phần bằng chứng cho quyết định bảo mật của nhóm.
