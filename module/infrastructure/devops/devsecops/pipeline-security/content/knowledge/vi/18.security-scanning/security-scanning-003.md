# Phân tích mã tĩnh (SAST) và giới hạn của kết quả

Phân tích mã tĩnh (Static Application Security Testing, SAST) kiểm tra mã nguồn hoặc mã đã biên dịch để tìm các mẫu triển khai có thể dẫn đến lỗ hổng bảo mật mà không cần chạy ứng dụng như một người dùng thực. Trong pipeline CI/CD, SAST giúp phát hiện sớm lỗi như SQL injection, command injection, cross-site scripting, path traversal, sử dụng mật mã không an toàn hoặc kiểm tra quyền truy cập thiếu sót. Kết quả có thể được đưa vào pull request để developer sửa trước khi thay đổi được hợp nhất.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, SAST là một lớp của security gate. Nó cung cấp tín hiệu về rủi ro trong mã, nhưng không phải bằng chứng rằng ứng dụng an toàn. Một cảnh báo có thể là false positive do công cụ hiểu sai ngữ cảnh; một lỗ hổng có thể không được phát hiện vì ngôn ngữ, framework, luồng dữ liệu hoặc cấu hình chưa được công cụ hỗ trợ. Cần kết hợp SAST với review, test, SCA, kiểm tra secret, IaC/container scanning và kiểm thử động phù hợp.

## 1. SAST kiểm tra điều gì?

SAST phân tích cấu trúc và luồng trong mã để tìm cách dữ liệu không đáng tin hoặc quyền nhạy cảm có thể được sử dụng sai. Tùy công cụ, việc phân tích có thể dựa trên biểu thức, cây cú pháp trừu tượng (AST), luồng điều khiển (control flow), luồng dữ liệu (data flow), taint analysis hoặc mô hình ngữ nghĩa của framework.

Những nhóm vấn đề thường được kiểm tra:

- **Injection:** dữ liệu đầu vào được ghép vào câu lệnh SQL, shell, LDAP, template hoặc truy vấn khác mà không được tham số hóa/kiểm soát phù hợp.
- **XSS:** dữ liệu không tin cậy được đưa vào HTML, JavaScript, thuộc tính hoặc URL mà không encode theo đúng ngữ cảnh.
- **Path traversal:** đường dẫn do người dùng kiểm soát có thể thoát khỏi thư mục được phép.
- **Xác thực và phân quyền:** thiếu kiểm tra quyền ở server, kiểm tra chỉ ở client, hoặc dùng danh tính/role quá rộng.
- **Mật mã:** thuật toán, mode, key size hoặc cách sinh/đặt khóa không phù hợp.
- **Xử lý lỗi và dữ liệu nhạy cảm:** trả stack trace, log token/password, hoặc để dữ liệu nhạy cảm đi vào đầu ra không được bảo vệ.
- **Deserialization và parser:** giải tuần tự dữ liệu không tin cậy hoặc xử lý cấu trúc phức tạp theo cách có thể kích hoạt hành vi nguy hiểm.
- **SSRF và truy cập mạng:** dữ liệu đầu vào điều khiển URL hoặc đích kết nối mà không giới hạn host, scheme và địa chỉ.
- **Quản lý tài nguyên:** thiếu giới hạn kích thước, thời gian hoặc số lần lặp trong các đường xử lý có thể bị lạm dụng.

Một finding tốt nên chỉ rõ vị trí mã, quy tắc phát hiện, mức độ, dữ liệu đầu vào liên quan, sink nhạy cảm và lý do đường đi đó có thể nguy hiểm.

## 2. Phân biệt SAST với các loại kiểm tra khác

Các công cụ bảo mật có thể phát hiện một số vấn đề giống nhau nhưng nhìn hệ thống từ những góc khác nhau.

| Loại kiểm tra | Đối tượng chính | Ví dụ phát hiện | Giới hạn điển hình |
|---|---|---|---|
| SAST | Mã nguồn hoặc bytecode, cấu trúc và luồng dữ liệu | Đầu vào không tin cậy đi đến câu lệnh SQL không tham số hóa | Có thể thiếu ngữ cảnh runtime, framework hoặc đường đi dữ liệu |
| SCA | Dependency và package bên thứ ba | Phiên bản thư viện có CVE, license không phù hợp | Không tự chứng minh lỗ hổng có thể khai thác trong ứng dụng cụ thể |
| Secret scanning | Nội dung repository và lịch sử được quét | Token hoặc private key bị commit | Không tìm được mọi bí mật được mã hóa, biến đổi hoặc lưu ngoài phạm vi quét |
| DAST | Ứng dụng đang chạy qua giao diện hoặc API | Endpoint phản hồi dữ liệu nhạy cảm hoặc có injection quan sát được | Chỉ kiểm tra các route, trạng thái và payload đã thực sự được thử |
| IAST | Mã đang chạy cùng agent theo dõi luồng | Luồng dữ liệu từ request đến sink trong runtime | Phụ thuộc độ phủ test và khả năng tích hợp agent |
| IaC scanning | Terraform, manifest, policy và cấu hình hạ tầng | Bucket công khai, quyền IAM quá rộng | Không mô tả đầy đủ trạng thái tài nguyên runtime |
| Container/image scanning | Image, package hệ điều hành và cấu hình container | Package hệ điều hành có CVE, chạy bằng root | Không thay thế phân tích logic ứng dụng hoặc runtime deployment |

SAST không thay thế SCA: mã ứng dụng có thể an toàn nhưng vẫn đóng gói dependency có lỗ hổng. Ngược lại, SCA không phát hiện mọi lỗi logic do nhóm phát triển viết. Dùng các lớp phù hợp với loại rủi ro và tránh coi một công cụ đơn lẻ là security gate toàn diện.

## 3. Cách phân tích luồng dữ liệu và taint

Một cách phổ biến để phát hiện lỗi injection là xác định nguồn dữ liệu (source), các phép biến đổi và điểm sử dụng nhạy cảm (sink). Công cụ có thể đánh dấu dữ liệu đầu vào là tainted, rồi theo dõi xem dữ liệu đó có đến sink mà không qua biện pháp bảo vệ phù hợp hay không.

- **Source:** request parameter, header, cookie, message queue, file upload, biến môi trường hoặc dữ liệu từ hệ thống ngoài.
- **Propagation:** gán biến, gọi hàm, truyền qua object, mapping, serialization hoặc lưu trữ rồi đọc lại.
- **Sanitizer/validator:** kiểm tra hoặc biến đổi dữ liệu theo đúng ngữ cảnh sử dụng.
- **Sink:** SQL execution, shell execution, HTML rendering, file operation, deserialization hoặc HTTP request.

Ví dụ mã giả có rủi ro:

```python
def find_user(request, db):
    name = request.query["name"]
    sql = "SELECT * FROM users WHERE name = '" + name + "'"
    return db.execute(sql)
```

Dữ liệu từ query parameter đi thẳng vào câu lệnh SQL. Cách sửa thông thường là dùng truy vấn tham số hóa:

```python
def find_user(request, db):
    name = request.query["name"]
    return db.execute(
        "SELECT * FROM users WHERE name = ?",
        [name]
    )
```

SAST có thể phát hiện mẫu nối chuỗi ở sink SQL hoặc nhận biết API truy vấn tham số hóa là safe. Tuy nhiên, kết quả phụ thuộc vào việc công cụ biết framework, wrapper database, hàm helper và cách dữ liệu được truyền giữa module. Nếu nhóm tự viết wrapper mà không cấu hình mô hình source/sink/sanitizer, công cụ có thể bỏ sót đường đi.

## 4. Source, sink và sanitizer phải đúng ngữ cảnh

Một phép kiểm tra hợp lệ trong ngữ cảnh này có thể không an toàn trong ngữ cảnh khác. Ví dụ, escape HTML không phải là cách bảo vệ SQL; kiểm tra một chuỗi là số không đảm bảo URL đích an toàn; chuẩn hóa đường dẫn không tự thay thế kiểm tra quyền truy cập file.

| Sink | Kiểm soát thường cần | Lưu ý |
|---|---|---|
| SQL query | Prepared statement/parameterized query, allowlist cho tên bảng/cột động | Không ghép input trực tiếp vào cú pháp truy vấn |
| Shell/process | API gọi executable với argument array, tránh shell interpolation | Kiểm tra executable và option; dữ liệu vẫn có thể bị hiểu là option |
| HTML | Output encoding theo HTML text, attribute, JavaScript hoặc URL context | Không dùng một hàm escape cho mọi ngữ cảnh |
| File path | Canonicalize, giới hạn base directory, kiểm tra symlink và quyền | Kiểm tra đường dẫn sau chuẩn hóa và trước thao tác file |
| HTTP client | Allowlist scheme/host/port, chặn địa chỉ nội bộ/metadata khi phù hợp | Giảm SSRF và redirect đến đích không mong muốn |
| Deserialization | Định dạng an toàn, kiểu dữ liệu cho phép, giới hạn kích thước/depth | Không deserialize object tùy ý từ nguồn không tin cậy |

Không đánh dấu một hàm là sanitizer chỉ vì tên của nó có chữ `sanitize`, `escape` hoặc `validate`. Review hành vi thực tế, ngữ cảnh sink và cách framework xử lý dữ liệu. Nếu sanitizer được triển khai nội bộ, mô hình hóa trong SAST và kiểm thử để tránh công cụ báo sai hoặc tin nhầm.

## 5. Những yếu tố quyết định chất lượng kết quả

Độ chính xác của SAST phụ thuộc vào nhiều yếu tố:

- **Ngôn ngữ và phiên bản:** parser có hỗ trợ cú pháp, compiler flag và tính năng ngôn ngữ mà dự án dùng không?
- **Framework:** công cụ có nhận diện routing, ORM, template engine, dependency injection và middleware không?
- **Build configuration:** có cần compile database, build graph, generated source hoặc profile riêng để phân tích đầy đủ không?
- **Phạm vi source:** source code, test, generated code, vendor code, submodule và file cấu hình nào được quét?
- **Interprocedural analysis:** công cụ có theo dõi luồng dữ liệu qua hàm, module, service hoặc process boundary không?
- **Custom API:** wrapper nội bộ có được khai báo đúng là source, sink hoặc sanitizer không?
- **Rule quality:** rule có phù hợp phiên bản framework và pattern sử dụng thực tế không?
- **Exclusion:** có đường dẫn hoặc loại file bị bỏ qua khiến vùng mã quan trọng không được quét không?

Kết quả “0 finding” có thể chỉ có nghĩa là công cụ không phát hiện vấn đề trong phạm vi và cấu hình đã chạy. Nó không chứng minh toàn bộ mã đã được phân tích, mọi đường đi đều an toàn hoặc mọi loại lỗ hổng đều được hỗ trợ.

## 6. Giới hạn của SAST: false positive và false negative

### False positive

False positive là cảnh báo mà sau khi xem xét ngữ cảnh, đường đi dữ liệu hoặc điều kiện khai thác không tạo ra lỗ hổng như rule dự đoán. Ví dụ:

- Input đã được tham số hóa hoặc encode đúng ngữ cảnh nhưng công cụ không nhận ra wrapper nội bộ.
- Giá trị đến từ hằng số hoặc allowlist nhưng bị xem là dữ liệu không tin cậy.
- Sink chỉ chạy trong test fixture không được đưa vào sản phẩm.
- Một nhánh code không thể được gọi theo cấu hình thực tế nhưng phân tích tĩnh không chứng minh được điều đó.

Không đóng cảnh báo chỉ bằng nhãn false positive. Ghi rõ vị trí, luồng dữ liệu, kiểm soát hiện có và lý do kỹ thuật; nếu nhiều cảnh báo cùng mẫu, cải thiện rule/model để giảm nhiễu.

### False negative

False negative là lỗ hổng tồn tại nhưng công cụ không báo. Nguyên nhân có thể gồm:

- Ngôn ngữ, framework, API hoặc cú pháp chưa được hỗ trợ.
- Luồng dữ liệu đi qua reflection, dynamic dispatch, native extension, generated code hoặc nhiều service.
- Source/sink/sanitizer tùy chỉnh chưa được mô hình hóa.
- File, thư mục hoặc loại mã bị exclude.
- Rule không bao phủ loại lỗ hổng hoặc pattern cụ thể.
- Build không hoàn tất hoặc công cụ phân tích thiếu thông tin compile.
- Lỗ hổng phụ thuộc cấu hình runtime, dữ liệu production hoặc thứ tự gọi mà phân tích tĩnh không mô hình hóa.

Giảm false negative bằng cách kiểm tra phạm vi scan, cấu hình build, rule coverage, API nội bộ và đối chiếu với review/test. Không đặt mục tiêu chỉ giảm số cảnh báo; cần theo dõi cả phần mã không được phân tích.

## 7. Phân loại mức độ và khả năng khai thác

Severity do scanner cung cấp là tín hiệu ban đầu. Nhóm cần đánh giá thêm khả năng khai thác, đường tiếp xúc và tác động trong hệ thống thực tế.

Các câu hỏi triage:

1. Có dữ liệu không tin cậy nào có thể đến source không?
2. Source có thể được điều khiển từ Internet, người dùng nội bộ, job khác hoặc dữ liệu đã lưu không?
3. Đường đi đến sink có thực sự tồn tại trong build/runtime configuration không?
4. Sanitizer hoặc authorization check có được thực thi trước sink không?
5. Sink chạy với quyền gì và có thể tác động đến dữ liệu/tài nguyên nào?
6. Có điều kiện khai thác bổ sung như xác thực, feature flag, quyền mạng hoặc cấu hình không?
7. Finding ảnh hưởng mã production, test-only hay code không được đóng gói?
8. Có biện pháp giảm thiểu hiện hữu và bằng chứng kiểm thử không?

Ghi nhận severity gốc từ công cụ và risk rating sau triage riêng biệt. Không hạ mức chỉ vì finding khó sửa hoặc tạo nhiều nhiễu; nếu chấp nhận rủi ro, cần owner, lý do, biện pháp bù và ngày hết hạn.

## 8. Tích hợp SAST vào pull request và pipeline đầy đủ

SAST nên chạy sớm để developer nhận phản hồi trước khi merge, đồng thời chạy lại trên revision phát hành để bảo đảm artifact được tạo từ đúng mã đã kiểm tra.

Một mô hình hợp lý:

- **Pull request:** quét diff hoặc phạm vi liên quan để phản hồi nhanh; kết quả phải gắn với commit head và workflow run.
- **Merge/protected branch:** chạy scan đầy đủ trên revision được hợp nhất, bao gồm source và cấu hình build chính thức.
- **Release:** xác minh kết quả SAST tương ứng với commit/digest đang phát hành; không dùng kết quả cũ của revision khác.
- **Scheduled scan:** quét lại toàn bộ mã theo lịch khi rule, scanner hoặc advisory được cập nhật, kể cả khi repository không có commit mới.

Nếu chỉ quét diff, một lỗ hổng cũ chưa được phát hiện có thể tiếp tục tồn tại. Nếu chỉ quét toàn bộ ở cuối pipeline, developer có thể nhận phản hồi quá muộn. Kết hợp scan nhanh cho pull request với scan đầy đủ theo lịch và trước phát hành.

Không cho phép mã pull request không đáng tin chạy scanner với secret hoặc quyền ghi registry. Scanner cần đọc source; thường không cần token production hoặc quyền deploy.

## 9. Thiết kế security gate dựa trên rủi ro

Gate cần có tiêu chí rõ ràng, ổn định và có khả năng giải thích. Không nên chỉ đặt điều kiện “không có cảnh báo” vì kết quả SAST có thể chứa false positive và thay đổi khi rule set được nâng cấp.

Ví dụ chính sách:

- Chặn merge/release khi có finding mức nghiêm trọng đã xác nhận trong mã mới hoặc đường đi có thể khai thác cao.
- Đặt SLA sửa theo severity và mức phơi nhiễm.
- Phân biệt finding mới với backlog đã được chấp nhận có kế hoạch xử lý.
- Không cho phép suppression không có owner, lý do và ngày hết hạn.
- Khi scanner lỗi, timeout hoặc không quét đủ phạm vi, trạng thái gate phải là failed/incomplete theo policy; không coi là passed.
- Ngoại lệ cần người có thẩm quyền phê duyệt và có thể bị thu hồi khi ngữ cảnh thay đổi.

Gate cần giữ bằng chứng: scanner/version, rule pack, commit, phạm vi file, thời gian, kết quả, trạng thái triage, suppression và quyết định. Nếu chỉ lưu tổng số finding, sẽ khó tái hiện lý do một lần phát hành được cho phép.

## 10. Quản lý baseline và cảnh báo đã biết

Repository lớn có thể có backlog finding từ trước khi SAST được áp dụng. Chặn toàn bộ ngay lập tức có thể làm pipeline không thể sử dụng, nhưng bỏ qua toàn bộ backlog sẽ khiến gate mất tác dụng.

Có thể dùng baseline có kiểm soát:

- Chụp trạng thái finding hiện tại theo commit, rule ID, vị trí và fingerprint ổn định.
- Chặn finding mới hoặc finding cũ có mức độ tăng/đã có khai thác thực tế theo policy.
- Gán owner và hạn xử lý cho finding đã biết.
- Định kỳ đánh giá lại baseline khi scanner/rule pack thay đổi hoặc mã được refactor.
- Xóa finding khỏi baseline khi đã sửa và xác minh bằng scan mới.
- Không dùng baseline chung để bỏ qua toàn bộ thư mục hoặc rule có rủi ro cao.

Baseline cần được review như mã cấu hình bảo mật. Nếu ai cũng có thể thêm suppression hoặc cập nhật baseline mà không review, gate có thể bị vô hiệu hóa âm thầm.

## 11. Triage, suppression và xử lý finding

Mỗi finding cần một trạng thái rõ ràng, ví dụ: mới, đã xác nhận, đang sửa, đã khắc phục, false positive hoặc accepted risk. Trạng thái phải liên kết với rule, fingerprint, commit và owner.

Khi xử lý:

1. Mở vị trí code và xác định source, propagation, sanitizer và sink.
2. Đọc rule và tài liệu của scanner để hiểu điều kiện phát hiện.
3. Kiểm tra cấu hình runtime, framework và cách endpoint được gọi.
4. Xác định tác động và mức độ khai thác thực tế.
5. Sửa bằng API an toàn hoặc thay đổi thiết kế; không chỉ thêm sanitizer tùy tiện.
6. Viết test hồi quy để chứng minh input nguy hiểm bị xử lý đúng.
7. Chạy lại SAST và test liên quan trên revision mới.
8. Ghi owner, thời hạn và bằng chứng đóng finding.

Suppression chỉ dùng khi có lý do kỹ thuật cụ thể. Một suppression nên ghi rule ID, fingerprint/path, người phê duyệt, lý do, phạm vi, ngày hết hạn và điều kiện đánh giá lại. Tránh suppression toàn cục hoặc tắt rule chỉ vì một finding gây nhiễu.

## 12. Chất lượng scanner và bảo vệ công cụ

Scanner, rule pack, plugin và cấu hình scan cũng là thành phần của chuỗi cung ứng. Nếu scanner bị thay thế hoặc rule pack bị sửa, kết quả security gate có thể không đáng tin.

- Pin scanner/container image theo phiên bản hoặc digest đã phê duyệt.
- Xác minh nguồn tải, chữ ký và checksum của scanner/rule pack khi có.
- Quản lý custom rules trong repository được review và version control.
- Giới hạn quyền đọc source; scanner thường không cần secret runtime.
- Không để scanner có quyền sửa mã hoặc tự phê duyệt finding.
- Lưu version scanner, rule pack, cấu hình, plugin và thời điểm scan.
- Theo dõi thay đổi rule và kiểm tra tác động đến baseline/gate trước khi rollout.
- Chạy scanner trong môi trường cô lập khi xử lý mã không đáng tin.

Khi nâng cấp scanner, so sánh kết quả với phiên bản trước trên một tập mã đại diện. Điều tra sự tăng/giảm finding lớn để phân biệt thay đổi chất lượng phát hiện với thay đổi cấu hình hoặc phạm vi.

## 13. Định dạng kết quả và liên kết với quy trình phát triển

Kết quả nên được xuất ra định dạng có cấu trúc để tích hợp với pull request, hệ thống quản lý lỗ hổng và audit. SARIF là một định dạng phổ biến để trao đổi kết quả phân tích mã.

Một finding có ích nên bao gồm:

- Rule ID, tool name/version và severity.
- File, dòng, vị trí và fingerprint ổn định.
- Mô tả vấn đề, CWE hoặc phân loại liên quan nếu có.
- Luồng dữ liệu/source-sink hoặc bằng chứng giúp developer hiểu đường đi.
- Commit SHA, workflow run ID và thời điểm scan.
- Trạng thái triage, owner, ticket và suppression/exception nếu có.

Tránh đưa secret, dữ liệu production hoặc nội dung request nhạy cảm vào kết quả scan. Nếu scanner đính kèm code snippet, giới hạn quyền truy cập báo cáo và retention phù hợp.

## 14. Ví dụ luồng SAST trong pipeline

```mermaid
flowchart TD
    A[Pull request revision] --> B[Validate scanner and rule pack]
    B --> C[Run SAST on changed code]
    C --> D[Publish structured findings]
    D --> E[Triage new high-risk findings]
    E --> F{Policy gate passed?}
    F -->|No| G[Block merge/release and create remediation work]
    F -->|Yes| H[Merge reviewed revision]
    H --> I[Full SAST scan on merged commit]
    I --> J[Record scan evidence with commit and run ID]
    J --> K[Release gate checks current evidence]
```

Luồng này là mô hình tham khảo. Một nền tảng có thể chạy full scan trước merge thay vì sau merge, nhưng kết quả phải gắn với đúng revision được phát hành. Nếu commit thay đổi sau khi scan, cần scan lại hoặc chứng minh kết quả cũ vẫn áp dụng cho đúng nội dung.

## 15. Checklist triển khai SAST

- [ ] Đã xác định ngôn ngữ, framework, build mode và loại mã cần quét.
- [ ] Source, test, generated code và thư mục bị exclude được ghi rõ.
- [ ] Scanner, plugin và rule pack được pin, xác minh nguồn và quản lý phiên bản.
- [ ] Custom source/sink/sanitizer và framework nội bộ được mô hình hóa khi cần.
- [ ] SAST chạy trên pull request và có full scan trên revision phát hành/theo lịch.
- [ ] Kết quả gắn với commit SHA, workflow run ID/attempt và scanner version.
- [ ] Finding được triage theo exploitability, exposure, impact và context.
- [ ] False positive có lý do kỹ thuật; suppression có owner, approver và expiry.
- [ ] False negative được giảm bằng coverage review, rule validation và kiểm thử bổ sung.
- [ ] Gate chặn finding mới có rủi ro cao theo policy đã công bố.
- [ ] Scanner lỗi hoặc phạm vi scan không đầy đủ không bị coi là pass.
- [ ] Baseline/backlog có owner, SLA và lịch đánh giá lại.
- [ ] Finding đã sửa có test hồi quy và scan xác nhận.
- [ ] Báo cáo có cấu trúc (ví dụ SARIF) được bảo vệ và lưu theo retention policy.
- [ ] SAST được kết hợp với SCA, secret scanning, IaC/container scanning, review và DAST phù hợp.

## 16. Hồ sơ cần lưu để kiểm toán

Với mỗi lần scan và quyết định gate, lưu:

1. **Phạm vi:** repository, commit SHA, branch/PR, file được quét và exclusion.
2. **Công cụ:** scanner/version, rule pack, plugin, custom rule và cấu hình.
3. **Lần chạy:** CI platform, workflow, run ID/attempt, job, builder identity và thời điểm.
4. **Kết quả:** finding ID/fingerprint, rule, severity, vị trí, CWE, trạng thái và báo cáo SARIF nếu dùng.
5. **Triage:** source/sink, khả năng khai thác, tác động, owner, ticket và quyết định.
6. **Ngoại lệ:** suppression, lý do, phạm vi, người phê duyệt, ngày hết hạn và biện pháp bù.
7. **Gate:** ngưỡng policy, kết quả pass/fail/incomplete, bypass và người phê duyệt.
8. **Khắc phục:** commit sửa, test hồi quy, scan xác nhận và thời điểm đóng finding.

Rà soát lại khi thêm ngôn ngữ/framework, đổi build system, nâng scanner/rule pack hoặc thay policy gate. SAST có giá trị khi kết quả được hiểu trong ngữ cảnh, phạm vi phân tích được công khai, cảnh báo được xử lý có trách nhiệm và bằng chứng gắn chính xác với revision tạo artifact.
