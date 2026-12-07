# Xác định điều kiện chặn dựa trên rủi ro và mức tin cậy

## 1. Quality gate bảo mật không chỉ là đếm số cảnh báo

Một **cổng chất lượng bảo mật (security quality gate)** là tập điều kiện được kiểm tra trước khi cho phép một hành động như hợp nhất pull request (PR), tạo bản phát hành hoặc triển khai ứng dụng. Trong DevSecOps, gate thường nhận kết quả từ **SAST (Static Application Security Testing)** như **Semgrep, CodeQL**, từ **DAST (Dynamic Application Security Testing)** như **OWASP ZAP**, cùng bằng chứng review, kiểm thử chức năng bảo mật và trạng thái môi trường.

Một chính sách kiểu *“có ít nhất một alert High thì chặn; ngược lại cho qua”* tuy đơn giản nhưng dễ sai ở cả hai chiều:

- **Chặn nhầm:** rule gán High cho một `innerHTML` chỉ dùng chuỗi constant hoặc ZAP cảnh báo một header trên tài nguyên công khai mà không có tác động như mô tả.
- **Bỏ sót:** scan trả `0 alerts` do chưa đăng nhập được, thiếu module CodeQL, Semgrep chỉ quét nửa kho mã hoặc DAST đang trỏ tới bản triển khai cũ.
- **Che nợ tồn đọng:** nhóm tắt hoặc baseline tất cả cảnh báo để tránh CI đỏ, trong đó có lỗi nghiêm trọng đã được xác minh.
- **Đánh đồng độ chắc chắn và nguy hiểm:** rule có confidence thấp không có nghĩa tác động nếu bị khai thác là thấp; ngược lại confidence cao với finding cấu hình nhỏ không mặc nhiên thành ưu tiên khẩn.

Trong chương **Cổng chất lượng** của **DEVSECOPS_SAST_DAST**, mục tiêu là thiết kế gate **dựa trên rủi ro và mức tin cậy**: phân biệt bản chất lỗi, độ phơi bày, tác động tới tài sản, bằng chứng thực tế, trạng thái triage, độ bao phủ và giới hạn của công cụ. Gate tốt không chỉ nói **PASS/FAIL** mà còn nói **vì sao**, **đã kiểm tra cái gì**, **cái gì chưa kiểm tra** và **ai có trách nhiệm xử lý**.

**Sau bài học, người học có thể:**

1. Phân biệt **risk, severity, impact, exploitability, exposure, confidence, priority** và **scan coverage**.
2. Xây bảng quyết định **PASS, FAIL, NEEDS_REVIEW, BLOCKED** cho PR và release theo chính sách minh bạch.
3. Đánh giá findings SAST/DAST dựa trên bằng chứng thay vì chỉ tin nhãn của scanner.
4. Kiểm soát **source commit, artifact digest, deployment, ruleset và môi trường** trước khi áp risk gate.
5. Xử lý legacy baseline, false positives, accepted risk và exceptions có thời hạn.
6. Thiết kế test cases, log quyết định và tích hợp **Semgrep, CodeQL, ZAP** vào CI/CD mà không tạo “xanh giả”.

## 2. Thuật ngữ: các trục quyết định không thể hoán đổi

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Finding/alert** | Scanner thấy tín hiệu nào? | Semgrep báo một phép gán `innerHTML` |
| **Vulnerability** | Có điểm yếu vi phạm chính sách thật không? | Dữ liệu query không tin cậy đến DOM sink |
| **Technical severity** | Nếu điều kiện phù hợp, mức độ nghiêm trọng kỹ thuật là gì? | Cao do vượt kiểm soát quyền đọc tài liệu |
| **Business impact** | Dữ liệu, tài khoản, nghiệp vụ nào bị tác động? | Đọc hồ sơ khách hàng khác tenant |
| **Exploitability** | Đường khai thác có các tiền điều kiện nào? | User thường phải đăng nhập và biết object ID |
| **Exposure** | Bề mặt có thể tới được rộng thế nào? | Internet, VPN, staging hay chỉ job nội bộ |
| **Confidence** | Bằng chứng đủ chắc cho kết luận cụ thể đến đâu? | Đã quan sát marker chéo tenant trong API test |
| **Risk** | Nguy cơ thực tế trong bối cảnh asset, threat và controls? | Tác động lớn, đường truy cập phổ biến |
| **Priority** | Phải làm gì trước, ai, lúc nào? | Chặn release và sửa guard trước triển khai |
| **Coverage** | Những route/file/role/trạng thái nào đã được kiểm tra? | CodeQL đủ module; ZAP đã vào API có đăng nhập |
| **Policy exception** | Ai được phép chấp nhận rủi ro nào, tới khi nào? | Ngoại lệ có phê duyệt, giới hạn service và expiry |

**Confidence cao không đồng nghĩa risk cao.** Một cấu hình thiếu header trên static page công khai có thể được xác nhận chắc chắn nhưng tác động thấp. **Confidence thấp cũng không đồng nghĩa risk thấp.** Một luồng từ input chưa tin cậy tới việc thực thi lệnh hệ thống có thể cần xác minh khẩn dù rule chưa mô hình hóa được mọi guard.

### 2.1. Đúng thứ tự suy luận

Đặt câu hỏi: *“Có điểm yếu gì, cần điều kiện nào, tác động tới tài sản nào, đã chứng minh tới mức nào, rồi gate phải xử lý ra sao?”* Không dùng một điểm `risk_score` tùy ý để che mọi câu hỏi trên. Một hệ thống có thể dùng CVSS hoặc phương pháp định lượng nội bộ, nhưng **phải giải thích nguồn giá trị và trường còn chưa biết**.

## 3. Hai trục chính: mức rủi ro và độ chắc của bằng chứng

Một thiết kế dễ hiểu đặt **risk tier** và **evidence confidence** thành hai trường riêng:

| Risk tier minh họa | Ý nghĩa thực tế | Ví dụ cần xem |
|---|---|---|
| **CRITICAL** | Ảnh hưởng nghiêm trọng tới tài sản trọng yếu, ranh giới tin cậy hoặc nghiệp vụ quan trọng | Đọc dữ liệu nhiều tenant, thay đổi vai trò quản trị, xử lý thanh toán trái quyền |
| **HIGH** | Tác động đáng kể hoặc đường khai thác mạnh nhưng blast radius hạn chế hơn | Injection tới dữ liệu riêng, workflow thay đổi trạng thái trái phép |
| **MEDIUM** | Rủi ro có điều kiện, tài sản hạn chế hoặc defense-in-depth quan trọng | Thiếu guard phụ trợ trên một route đã kiểm soát theo lớp khác |
| **LOW** | Tác động nhỏ trong threat model hiện có | Header hardening trên tài nguyên công khai, chưa có dữ liệu nhạy cảm |
| **UNASSESSED** | Chưa đủ thông tin để chấm risk tier | Không biết response chứa dữ liệu gì hoặc actor nào gọi được |

Các mức trên là **cách phân loại minh họa**, không phải điểm CVSS hay tiêu chuẩn công bố chính thức. Tổ chức cần gắn với data classification, phương pháp chấm, yêu cầu pháp lý/hợp đồng và SLA của mình.

| Confidence tier minh họa | Bằng chứng | Điều **chưa** thể nói |
|---|---|---|
| **CONFIRMED** | Runtime test hoặc code+invariant chứng minh hành vi trái policy trong phạm vi cụ thể | Không tự suy mọi tenant/route đều ảnh hưởng |
| **HIGH_CONFIDENCE** | Source–sink và preconditions được review tốt, nhưng chưa có impact oracle đầy đủ | Không ghi “tổn thất đã xảy ra” |
| **NEEDS_VALIDATION** | Rule/pattern hoặc phản hồi nghi ngờ, thiếu guard/role/context | Không tự khẳng định lỗi thật |
| **DISPROVED_IN_SCOPE** | Bằng chứng chứng minh giả định của alert sai ở path và build được đánh giá | Không tự kết luận code khác/phiên bản khác đều an toàn |

**Không đánh đồng confidence tier do scanner xuất với confidence sau triage.** Một CodeQL query có precision cao vẫn có thể phụ thuộc feature flag chưa bật; ZAP ghi “High confidence” cho header thực nhưng không xác nhận impact nghiệp vụ.

### 3.1. Hai chiều được diễn giải cùng nhau

Một alert `CRITICAL + NEEDS_VALIDATION` thường dẫn đến **review bắt buộc có thời hạn hoặc gate tạm chặn theo policy**, không tự thành PASS vì confidence chưa cao. Một finding `LOW + CONFIRMED` thường được ghi thành ticket hardening, có thể cho qua PR nếu không vi phạm baseline bắt buộc. Một finding `CRITICAL + CONFIRMED` là ứng viên chặn mạnh, ngay cả khi tồn tại trong code cũ.

## 4. Từ tín hiệu của scanner tới quyết định bảo mật

```mermaid
flowchart TD
    A["Semgrep / CodeQL / ZAP alert"] --> B["Xác nhận scan identity và coverage"]
    B --> C{"Scan có hợp lệ và đúng target?"}
    C -- "Không" --> X["BLOCKED / INCOMPLETE"]
    C -- "Có" --> D["Xác định asset, actor, source, sink"]
    D --> E["Điều kiện khai thác + guard + tác động"]
    E --> F["Gán risk tier và confidence riêng"]
    F --> G{"Đủ bằng chứng theo policy?"}
    G -- "Chưa" --> R["NEEDS_REVIEW + owner + deadline"]
    G -- "Đủ" --> H{"Vượt ngưỡng chặn?"}
    H -- "Có" --> I["FAIL: sửa hoặc containment / approved exception"]
    H -- "Không" --> J["PASS theo scope, lưu finding cần theo dõi"]
```

Trong sơ đồ, **NEEDS_REVIEW không mặc nhiên là PASS**: cơ chế release phải quy định liệu review này có chặn tạm, yêu cầu người phê duyệt hay có thể theo dõi sau với hạn xử lý. **BLOCKED** là gate không có bằng chứng đáng tin để đưa ra quyết định, khác với **FAIL** vì đã xác minh có vấn đề.

## 5. Tác động (impact): xác định điều gì thực sự đáng bảo vệ

Sử dụng mô hình **Confidentiality–Integrity–Availability (CIA)** cùng tài sản nghiệp vụ:

| Tài sản | Confidentiality | Integrity | Availability |
|---|---|---|---|
| **Dữ liệu khách hàng** | Đọc trái phép hồ sơ/đơn hàng | Sửa dữ liệu cá nhân, giá hoặc owner | Không thể truy cập/hồi phục dữ liệu |
| **Tài khoản/phiên** | Lộ session token hoặc recovery data | Đổi role/MFA/email trái phép | User hợp lệ bị khóa tài khoản |
| **Quy trình nghiệp vụ** | Lộ hợp đồng, giá nội bộ | Bỏ qua duyệt thanh toán/hoàn tiền | Ngừng tiếp nhận đơn/đối soát |
| **Hạ tầng/vận hành** | Lộ secret/cấu hình | Sửa deployment/config trái quyền | Mất một phần dịch vụ trọng yếu |

Các câu hỏi tối thiểu:

1. **Dữ liệu** thuộc loại public, internal, customer confidential hay secret?
2. **Actor** là anonymous, user thường, tenant khác, support/admin hay job nội bộ?
3. **Blast radius** đã chứng minh là một bản ghi, một user, nhiều tenant hay toàn dịch vụ?
4. Có **side effect** được xác nhận ở database, queue, state machine hay chỉ là phản hồi HTTP?
5. Chủ sở hữu dữ liệu/ứng dụng đã xác nhận **tác động nghiệp vụ** hay mới là giả thuyết?
6. Có **kiểm soát bù trừ đang thực thi** (authz, CSP, WAF, rate limits, isolation) không?

**Dùng marker tổng hợp để chứng minh**, không thu thập dữ liệu thật ngoài phạm vi. Nếu Alice đọc được marker đơn hàng của Carol thuộc tenant khác, có bằng chứng vi phạm bí mật *trong fixture*. Không được tự khẳng định toàn bộ dữ liệu production đã bị trích xuất.

## 6. Khả năng khai thác và độ phơi bày: không chỉ nhìn CVSS

Để gate có ý nghĩa, cần phân biệt **khả năng kỹ thuật** và **độ phơi bày hiện tại**.

| Yếu tố | Ví dụ có thể tăng rủi ro | Ví dụ giới hạn rủi ro |
|---|---|---|
| **Required privileges** | Anonymous hoặc user thường | Chỉ admin đã kiểm soát chặt |
| **Attack path** | Endpoint public nhận input tới sink | Code chỉ chạy trong migration một lần |
| **Victim interaction** | Không cần người dùng thao tác | Cần user click trong luồng hiếm |
| **Feature availability** | Flag bật cho mọi tenant | Flag tắt ở bản deploy hiện tại |
| **Data exposure** | Trả private data hoặc secret | Chỉ trả public catalog |
| **Compensating control** | Guard bị bypass/không có | Authentication + object policy kiểm chứng |
| **Deployment reachability** | Internet-facing production | Lab-only, chưa có trên bản phát hành |
| **Threat activity** | Có bằng chứng khai thác thực trên sản phẩm liên quan | Chưa có thông tin; không đồng nghĩa bằng 0 |

**Cẩn trọng với câu “chỉ trong mạng nội bộ”.** Mạng riêng có thể giảm exposure nhưng không thay thế kiểm tra quyền. Đánh giá gồm rủi ro insider, dịch vụ bị chiếm, service-to-service auth và phạm vi mạng thực.

### 6.1. Đừng nhân các nhãn thành một điểm giả chính xác

Một công thức `risk = impact × likelihood × confidence` đơn giản có thể gây hiểu nhầm nếu các giá trị chỉ là **nhãn định tính**. Confidence thấp có thể khiến một vấn đề cực kỳ nguy hiểm bị xếp thấp; điều đúng thường là **escalate verification** thay vì tự giảm hậu quả tiềm năng.

Nếu tổ chức dùng risk score, cần định nghĩa thang đo, nguồn và cách xử lý *unknown*, kiểm tra các trường hợp biên và cho phép reviewer giải thích. **Confidence nên điều khiển mức bằng chứng/hành động xác minh**, không tự động xóa impact.

## 7. Severity kỹ thuật, CVSS, CWE và EPSS: vai trò khác nhau

- **CWE** mô tả **nhóm điểm yếu**, không phải điểm rủi ro hoặc kết luận khai thác.
- **CVSS** là khung chấm severity kỹ thuật theo phiên bản và các thông số; đánh giá phải phản ánh preconditions, impact và môi trường theo đúng phương pháp được chọn. **Không tự tạo vector chính xác** khi thiếu dữ kiện.
- **EPSS** ước lượng khả năng lỗ hổng đã định danh phù hợp sẽ bị khai thác theo mô hình; **không đo tác động nghiệp vụ**, không áp máy móc cho một finding custom chưa có CVE phù hợp.
- **Scanner severity** là nhãn rule/result ban đầu, có thể độc lập với business asset hoặc môi trường.
- **Risk-based gate** kết hợp tín hiệu kỹ thuật, asset, exposure, bằng chứng và policy release.

| Thông tin đầu vào | Có thể dùng để | Không nên dùng để |
|---|---|---|
| `ruleId`, CWE | Định tuyến review theo loại root cause | Chốt một mức tiền thiệt hại |
| CVSS/vector có căn cứ | Chấm severity kỹ thuật tương đối nhất quán | Thay chủ sở hữu nghiệp vụ xác nhận impact |
| EPSS/KEV/threat intel liên quan | Tăng mức cấp bách xử lý | Giảm severity về 0 khi thiếu tín hiệu |
| Business criticality | Đặt SLA/priority | Tuyên bố khả năng khai thác nếu chưa có evidence |
| Tool confidence | Chọn độ sâu triage | Tự coi scanner luôn đúng |

Một finding mới về object authorization trên hệ thống chứa dữ liệu khách hàng có thể bị gate chặn theo chính sách **dù chưa có CVE**, vì lỗ hổng tự viết trong ứng dụng thường không có CVE/EPSS riêng.

## 8. Thang bằng chứng và điều kiện nâng confidence

| Mức bằng chứng | Ví dụ | Kết luận có thể dùng | Điều cần làm tiếp |
|---|---|---|---|
| **E0 — alert/config** | Semgrep thấy raw SQL string; ZAP thấy thiếu CSP | Có vấn đề đáng review | Tìm source, guard, endpoint, data |
| **E1 — reachable path** | Route đang deploy; input tới SQL/DOM sink | Đường có thể tới được | Xác minh guard và behavior |
| **E2 — controlled behavior** | Input test thay đổi output trái policy, marker HTML thành DOM | Có hành vi bất thường trong lab | Xác định actual impact và security invariant |
| **E3 — impact proof** | Alice đọc marker đơn Carol; role trái phép có hiệu lực | Tác động đã xác minh trong scope | Fix, scope review, regression |
| **E4 — verified remediation** | Fix trên đúng build; positive/negative controls PASS | Lỗi cụ thể đã sửa trong phạm vi kiểm tra | Theo dõi các biến thể cùng root cause |

Đây là thang **giáo dục** để minh họa, không phải chuẩn mặc định của các scanner. Không có yêu cầu phải khai thác thật hoặc gây thiệt hại để đi từ E1 sang E3: sử dụng **fixture tổng hợp và oracle vô hại** để chứng minh vi phạm bất biến.

### 8.1. Những bằng chứng chưa đủ

- `200 OK` trên URL không biết có đúng user, đúng role và đúng dữ liệu không.
- `403` nhưng request bị CSRF guard chặn hoặc token hết hạn, chưa chạm object authorization.
- Có `innerHTML` nhưng dữ liệu chỉ là constant không chịu điều khiển từ attacker.
- ZAP báo CORS wildcard nhưng chưa kiểm tra origin, credentials và browser có đọc được response không.
- Một response `500` được diễn giải thành DoS toàn hệ thống mà không có đo tài nguyên.
- CodeQL query không báo nữa nhưng database bị tạo thiếu module hoặc query pack đổi.

Khi thiếu điều kiện hoặc không tái hiện, trạng thái đúng có thể là `NEEDS_REVIEW` hoặc `BLOCKED`, **không phải tự động FALSE_POSITIVE**.

## 9. Điều kiện tiên quyết của gate: scan identity phải đúng

Trước khi cân nhắc mức rủi ro, CI phải biết **đối tượng nào được kiểm tra**:

| Định danh | SAST | DAST |
|---|---|---|
| **Source commit SHA** | Commit/tree chính xác được Semgrep/CodeQL đọc | Commit được liên kết với image qua build provenance |
| **Ruleset/query pack** | Version/ref/digest đã được phê duyệt | ZAP version, add-ons, scan config |
| **Build artifact digest** | Liên kết CI build nếu cần | Image/đối tượng runtime thực sự triển khai |
| **Deployment ID/config** | Không đủ để xác định chỉ từ source | Staging URL, rollout, feature flags, auth config |
| **Scan run/window** | Run ID, start/end, completion status | Run ID, thời điểm, target origin/scope |
| **Evidence artifact** | SARIF/JSON hash, scanner exit status | ZAP report/API tests, sanitized evidence |

**Tag image có thể thay đổi**, nên để xác minh DAST phải ưu tiên digest bất biến và deployment identity được đối chiếu bằng hệ thống deploy/registry. Một biến `BUILD_SHA` được tự khai trong report không tự chứng minh runtime đang chạy SHA đó. Khi canary/rolling deployment chứa nhiều replicas khác digest, phải cố định target hoặc lưu request-level version evidence.

### 9.1. Ba loại sai lệch phải chặn trước khi chấm risk

1. **SAST source mismatch:** scan chạy trên PR head cũ, trong khi merge commit chứa thêm thay đổi từ main.
2. **DAST target mismatch:** PR đã tạo image mới nhưng staging vẫn chạy bản trước.
3. **Policy mismatch:** ruleset, exclusions hoặc scan context thay đổi không qua review, khiến gate so kết quả không tương đương.

Những trường hợp trên phải báo **BLOCKED/UNVERIFIED** theo policy, chứ không được chuyển sang PASS vì report trống.

## 10. Điều kiện tiên quyết thứ hai: coverage đủ cho quyết định

Một quality gate không nên chỉ assert “scanner exit code bằng 0”. Cần xem **những gì thực sự đã được quét**:

| Loại kiểm tra | Coverage cần lưu | Nếu thiếu |
|---|---|---|
| Semgrep | Files/languages/modules, config paths, exclusions, rule execution | `INCOMPLETE/BLOCKED` cho vùng bắt buộc |
| CodeQL | Database source/build, languages, queries, skipped modules, analysis status | Không dùng `0 findings` của DB thiếu module để PASS |
| ZAP | Target URL, context, auth role, endpoints, HTTP methods, forms, scan window | Không kết luận API đăng nhập an toàn nếu chỉ crawl login |
| Browser E2E | Browser/version, origin, DOM workflows, session/role | Không suy lỗi DOM XSS được phủ bởi HTTP spider |
| API authorization | Actor/tenant/owner fixtures, positive/negative controls | Không kết luận BOLA nếu không có tài khoản thứ hai |
| Secrets/config | Repo/IaC/CI paths và nguồn policy | Không chỉ xét source code ứng dụng |

### 10.1. Coverage là điều kiện của kết luận, không phải trang trí dashboard

Một route bắt buộc bị bỏ qua vì thiếu token là **không được kiểm thử**, dù công cụ chạy đủ 5 phút. Nếu CodeQL database của `billing-api` tạo thất bại nhưng `orders-api` thành công, báo kết quả **theo từng module**; không gộp thành “monorepo PASS” khi service trọng yếu chưa được đánh giá.

Không cần tuyên bố “100% URL” nếu ứng dụng có trạng thái vô hạn; thay vào đó đặt **inventory và tập workflow/roles bắt buộc**, kèm tỷ lệ và khoảng trống có owner.

## 11. Trạng thái của gate phải có ý nghĩa tường minh

| Trạng thái | Nghĩa | Hành động mặc định minh họa |
|---|---|---|
| **PASS** | Điều kiện cần có bằng chứng đạt và không còn finding mức chặn không được phê duyệt | Cho qua bước theo policy, vẫn theo dõi debt |
| **FAIL** | Có vi phạm ngưỡng/cấm rõ ràng đã xác minh hoặc finding mức chặn cần sửa | Chặn bước, tạo remediation ticket |
| **NEEDS_REVIEW** | Bằng chứng/risk classification không đủ để tự quyết nhưng không phải scanner hỏng | Đưa tới owner, deadline, release hold tùy policy |
| **BLOCKED** | Không đủ scan identity, coverage, auth, fixture, report integrity hoặc tool không chạy | Không dùng kết quả để quyết định PASS |
| **WAIVED/EXCEPTION** | Ngoại lệ được phê duyệt đúng scope, chưa hết hạn | Chỉ cho qua theo điều kiện, không đổi finding thành FIXED |
| **NOT_ASSESSED** | Thành phần không được kiểm tra trong run này | Hiển thị như khoảng trống, không coi là không có lỗi |

**PASS của PR gate khác PASS của release gate.** Một PR không tạo thêm finding mức chặn có thể được merge theo baseline, nhưng bản release vẫn có thể bị ngăn vì lỗi Critical tồn đọng đã xác minh hoặc vì runtime scan không đủ bối cảnh.

### 11.1. Policy cần xác định cách xử lý NEEDS_REVIEW

Tổ chức có thể yêu cầu **AppSec approval trước merge** cho `HIGH + NEEDS_VALIDATION`, hoặc cho merge PR nhỏ với ràng buộc không triển khai production khi review còn mở. Điều này cần **quy tắc rõ và audit**, không phải cứ thấy `NEEDS_REVIEW` là tự động PASS.

## 12. Ma trận quyết định rủi ro × confidence

Sau khi preflight/coverage PASS, một ma trận **minh họa**:

| Risk tier \ Confidence | CONFIRMED | HIGH_CONFIDENCE | NEEDS_VALIDATION | DISPROVED_IN_SCOPE |
|---|---|---|---|---|
| **CRITICAL** | **FAIL / escalate** | **FAIL hoặc mandatory security approval** | **HOLD for urgent review** | Chỉ đóng với evidence và reviewer |
| **HIGH** | **FAIL** nếu thuộc ngưỡng gate | **FAIL / mandatory review** | **NEEDS_REVIEW**, không tự PASS | False positive có phạm vi |
| **MEDIUM** | **Review / FAIL** theo policy và criticality | Review có SLA | Triage theo owner | Có thể dismiss có chứng cứ |
| **LOW** | Record + hardening SLA; FAIL nếu vi phạm hard policy | Record/review | Triage theo khả năng | Dismiss có lý do |
| **UNASSESSED** | Re-classify impact trước gate | Review asset | **BLOCKED/NEEDS_REVIEW** | Xem lại rule/asset |

Đây **không phải chuẩn chung**; với các tổ chức có yêu cầu nghiêm ngặt, `HIGH + HIGH_CONFIDENCE` có thể bắt buộc FAIL, và một policy cứng như “không được deploy secret còn hiệu lực” có thể FAIL ngay khi evidence đủ. Ngược lại, scanner confidence thấp **không tự làm một lỗi Critical trở thành Low**.

### 12.1. Ví dụ: khác nhau giữa CONFIRMED và NEEDS_VALIDATION

- **BOLA cross-tenant:** Alice nhận marker của Carol, đúng user/tenant, build, method và route → có bằng chứng tác động; gate mức chặn.
- **SQLi CodeQL:** dữ liệu HTTP đến `Statement.executeQuery` qua concat, nhưng chưa kiểm tra một guard/branch → confidence theo evidence review, có thể mandatory validation, không tự kết luận exploit đã xảy ra.
- **CSP missing:** ZAP xác minh header thiếu trên trang HTML công khai; cấu hình là CONFIRMED, nhưng tác động XSS **không** được chứng minh chỉ từ missing CSP.

## 13. Thứ tự thực thi gate: lỗi công cụ không phải lỗi bảo mật

```mermaid
flowchart TD
    A["PR / release candidate"] --> B["Identity: SHA, digest, config, scan manifests"]
    B --> C{"Đúng đối tượng?"}
    C -- "Không" --> X["BLOCKED: sửa nguồn bằng chứng"]
    C -- "Có" --> D["Tool health + report integrity"]
    D --> E{"Tool chạy và reports hợp lệ?"}
    E -- "Không" --> X
    E -- "Có" --> F["Coverage: files, endpoints, actors, workflows"]
    F --> G{"Đạt coverage bắt buộc?"}
    G -- "Không" --> X
    G -- "Có" --> H["Triage risk, evidence confidence, baseline"]
    H --> I{"Finding bị chặn theo policy?"}
    I -- "Có" --> J["FAIL: remediation/containment"]
    I -- "Chưa rõ" --> K["NEEDS_REVIEW: owner, deadline"]
    I -- "Không" --> L["PASS theo bước kiểm tra cụ thể"]
```

Sơ đồ nhấn mạnh **thứ tự**: nếu không biết scanner đã chạy đúng input và scope, phép cộng/trừ severity của findings **không đáng tin**. Một scanner crash có thể trả không có findings; đó là **BLOCKED**, không phải PASS.

## 14. Trường hợp 1 — BOLA: xác minh ranh giới quyền trước khi chặn

Ứng dụng staging giả định có ba account tổng hợp:

| Account | Role | Tenant | Tài nguyên |
|---|---|---|---|
| `alice-blue` | CUSTOMER | tenant-blue | `order-a`, marker `SYNTHETIC_ORDER_A` |
| `bob-blue` | CUSTOMER | tenant-blue | `order-b`, marker `SYNTHETIC_ORDER_B` |
| `carol-red` | CUSTOMER | tenant-red | `order-c`, marker `SYNTHETIC_ORDER_C` |

Phép kiểm `GET /api/orders/order-c` dùng **session Alice**, sau khi positive control xác nhận Carol đọc được chính order-c. Nếu Alice nhận status `200` với marker C, đó là **vi phạm confidentiality cross-tenant** trong fixture.

```http
GET /api/orders/order-c HTTP/1.1
Host: staging.example.test
Authorization: Bearer <SYNTHETIC_ALICE_TOKEN>
Accept: application/json
```

**Gate decision:** nếu ứng dụng có dữ liệu khách hàng và ranh giới tenant là kiểm soát trọng yếu, finding được xác minh như vậy thường là `CRITICAL/HIGH + CONFIRMED` theo policy, ứng viên **FAIL release** và escalation. Không cần thu thập nhiều dữ liệu thật để chứng minh lỗi.

**Giới hạn bằng chứng:** một fixture chứng minh lỗi ở một resource, không chứng minh toàn bộ tenants bị lộ. Nên ghi thêm các đường sử dụng chung guard cần review, nhưng không thổi phồng phạm vi quan sát.

### 14.1. SAST hỗ trợ nhưng không thay test quyền

CodeQL hoặc Semgrep có thể phát hiện repository lookup thiếu guard gần controller, nhưng service/filter có thể thực thi authorization ở nơi khác. Cần **source-to-policy review và API positive/negative controls**. Một rule chưa nhìn thấy guard không tự chứng minh BOLA.

## 15. Trường hợp 2 — SQL Injection: đường mã nghi ngờ và độ chắc

Ví dụ code Java cố ý nguy hiểm:

```java
// Không an toàn: input được ghép trực tiếp vào SQL text.
String sql = "SELECT id FROM orders WHERE reference = '" + reference + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
```

**Semgrep** có thể báo pattern nối chuỗi; **CodeQL** có thể cung cấp dataflow từ HTTP source tới SQL sink nếu model hỗ trợ. Nhưng khi đánh giá confidence còn cần xác định:

1. `reference` có thật sự do attacker kiểm soát trong route được deploy?
2. Có guard/allowlist/tách dữ liệu ở những lớp trung gian không?
3. SQL query có được thực thi trên phiên bản đang xét không, hay branch chết?
4. Tài khoản ứng dụng có quyền DB gì; dữ liệu nào có thể bị ảnh hưởng?
5. Bản sửa đã dùng **prepared statements/bind parameters** cho values và allowlist cho identifiers chưa?

Với đường HTTP input → raw concat → executable SQL đã review rõ, confidence có thể cao **mà không cần** thử payload phá hoại. Gate có thể chặn nếu risk tier/criteria đạt. Một bài test vô hại với dữ liệu tổng hợp giúp tăng bằng chứng runtime; không cần khai thác database thật.

### 15.1. Cách sửa nguyên nhân, không chỉ làm scanner im

```java
String sql = "SELECT id FROM orders WHERE reference = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, reference);
    try (ResultSet result = ps.executeQuery()) {
        // Xử lý kết quả được phép.
    }
}
```

Một `nosemgrep` comment, đổi tên wrapper hoặc WAF rule chặn vài input **không phải bằng chứng fix**. Sau sửa, kiểm tra source–sink và behavior trên đúng build, đồng thời bảo đảm authorization theo tenant vẫn được thực thi.

## 16. Trường hợp 3 — CORS: cấu hình sai và dữ liệu đọc được là hai kết luận khác nhau

Một ZAP alert có thể dựa vào phản hồi:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Content-Type: application/json
```

Muốn đánh giá **khả năng đọc dữ liệu riêng tư qua browser**, phải xác định:

- Endpoint trả **public data** hay thông tin cần xác thực.
- Origin ngoài allowlist có được server cho phép không, và policy có phản chiếu origin tùy ý không.
- Browser có **gửi cookie/credentials** theo `SameSite`, fetch `credentials` và các quy tắc browser không.
- Browser có cho JavaScript origin khác **đọc response body** không.
- Dữ liệu nhạy cảm có hiện diện trong response của test user không.

**Đặc biệt:** `Access-Control-Allow-Origin: *` **không cho phép JavaScript đọc credentialed response** khi request dùng credentials với wildcard theo cơ chế browser CORS. Vì vậy không được ghi “đã đọc private session data” chỉ từ header này. Tuy nhiên wildcard có thể vẫn không phù hợp cho một endpoint trả dữ liệu nhạy cảm không cần credentials hoặc các thiết kế khác; cần test theo threat model.

**Gate decision:** Có thể **FAIL** nếu endpoint nhạy cảm vi phạm một hard security policy đã được xác minh; nếu mục tiêu là chứng minh exfiltration qua browser nhưng chưa có browser evidence thì ghi **NEEDS_REVIEW**, không tự suy exploit thành công. Dùng marker tổng hợp trên hai origin staging thuộc quyền nhóm để xác minh.

## 17. Trường hợp 4 — Cookie/header findings và rủi ro account

| Finding ZAP | Bằng chứng thực | Impact cần xem | Gợi ý quyết định |
|---|---|---|---|
| Cookie `preference_theme` thiếu HttpOnly | Header cookie rõ ràng | Có phải secret/session không? | Hardening/review, không tự gọi ATO |
| Session cookie thiếu `Secure` | Cookie xác thực nhạy cảm | Transport, browser và TLS/proxy | Có thể vi phạm hard policy → FAIL |
| Cookie thiếu `SameSite` | Attribute thiếu | CSRF workflow, token/Origin guard | Review theo auth use case, không suy CSRF đã khai thác |
| CSP thiếu | Response không có enforce CSP | Có XSS source–sink không? | Defense-in-depth, mức chặn theo policy |
| Frame protection thiếu | Thiếu `X-Frame-Options` | Có `frame-ancestors` enforce không, trang có action nhạy cảm không? | Browser test và policy review |
| `Cache-Control: private` trên hồ sơ | Cho private cache, không shared | Policy có yêu cầu `no-store` không? | FAIL nếu vi phạm yêu cầu không lưu |

Một **hard-policy gate** có thể chặn cấu hình thiếu dù chưa chứng minh exploit, miễn là yêu cầu được viết trước, có lý do và áp đúng response/asset. Điều đó **khác với** tuyên bố lỗ hổng đã khai thác. Báo cáo cần tách `policy_violation_confirmed` và `exploit_impact_confirmed`.

## 18. Trường hợp 5 — Availability: tránh kiểm thử gây quá tải

Semgrep/CodeQL có thể chỉ ra một route cho phép khách hàng chọn `limit` không bị ràng buộc, hoặc ZAP nhận `500` với input bất thường. **Chưa đủ để gọi DoS nghiêm trọng** nếu chưa biết giới hạn DB/worker, timeout, rate limit và độ phơi bày.

Một bài xác minh an toàn nên:

1. Dùng **staging cô lập** với dataset tổng hợp và resource caps.
2. Review code/query complexity; không cần tăng số request vô hạn.
3. Kiểm tra server-side validation đối với `limit`, pagination, timeouts và quota.
4. Xác minh tài nguyên được giải phóng, request bị từ chối đúng và chức năng hợp lệ vẫn chạy.
5. Nhờ SRE/data owner xác nhận criticality, SLO và giới hạn tải được phép thử.

Một response `429` có thể là dấu hiệu rate limiter hoạt động, không tự là bằng chứng hệ thống sập. Nếu CI không thể chạy load test an toàn, dùng **static review và bounded integration tests**, ghi residual uncertainty; không thử DoS trên production để nâng confidence.

## 19. Baseline cũ: không chặn toàn bộ PR và không miễn trừ rủi ro

Đối với kho mã có nhiều nợ bảo mật, có thể xây **approved SAST debt baseline** cho findings đã kiểm kê, rồi chặn vấn đề **newly introduced** theo chính sách. Tuy nhiên:

- Baseline là **danh sách nợ đã biết**, **không phải quyết định `ACCEPTED_RISK` cho mọi finding**.
- Phải có source SHA, ruleset/query versions, scan scope, report hash, owner và ngày review.
- Một finding **Critical/High đã được xác minh** vẫn có thể chặn release dù tồn tại từ trước.
- Alert **newly detected** do nâng ruleset khác lỗi **newly introduced** do PR; cả hai cần triage đúng.
- Finding biến mất vì exclude/module unscanned không được ghi là `FIXED`.
- Code mới có thể làm **lỗi cũ reachable** từ public API; phải review exposure tăng dù fingerprint không đổi.

### 19.1. PR gate khác release gate

| Quyết định | PR gate | Release gate |
|---|---|---|
| New blocking SAST finding | Chặn/mandatory review | Thường cũng cần xử lý |
| Existing debt có owner/SLA | Có thể cho merge nếu PR không làm rủi ro tăng | Có thể chặn nếu asset/criticality yêu cầu |
| DAST chưa chạy | Có thể chưa áp dụng ở PR phase | `BLOCKED` nếu DAST là điều kiện release |
| Chưa xác minh artifact digest | Không phù hợp nếu chỉ source check | `BLOCKED` khi cần chứng minh runtime |
| Accepted risk chưa hết hạn | Chỉ hiệu lực đúng scope/decision | Cần xem release/environment có nằm trong scope |

Không tự cập nhật baseline từ kết quả main sau mỗi merge: cách đó có thể biến lỗi mới lọt qua thành “nợ cũ” mà không ai duyệt.

## 20. Semgrep trong gate: report riêng, policy riêng

Semgrep giúp tìm pattern/taint và có thể xuất JSON/SARIF. Đừng để **exit code hoặc số lượng raw findings** là quyết định duy nhất của gate. Nên tách:

1. **Scan execution:** đúng source SHA, config version, modules và output hợp lệ.
2. **Result normalization:** rule ID, path, line, fingerprint (nếu có), severity/confidence và code context.
3. **Baseline correlation:** new/existing/newly detected/reopened, với reviewer khi matcher mơ hồ.
4. **Risk triage:** tác động, exposure, guard và evidence.
5. **Policy evaluation:** PASS/FAIL/NEEDS_REVIEW/BLOCKED theo quy tắc đã duyệt.

```bash
# Quét đầy đủ; policy engine xử lý JSON sau khi kiểm tra exit status.
semgrep scan --config rules/security.yml \
  --json --output semgrep-results.json .
```

Ví dụ về diff-aware scan trên các phiên bản Semgrep CLI có hỗ trợ:

```bash
# <MERGE_BASE_SHA> phải có thật trong Git history của checkout.
semgrep scan --config rules/security.yml \
  --baseline-commit <MERGE_BASE_SHA> \
  --json --output semgrep-pr-diff.json .
```

**Không coi diff scan 0 findings là full security pass**: các hàm cũ có lỗi có thể được gọi từ code mới, ruleset có thể thay đổi và scanner có thể bị exclude nhầm. Kiểm tra option theo bản CLI đang pin; job phải phân biệt **scanner failure** với “findings không vượt ngưỡng”.

### 20.1. Không che lỗi bằng suppressions tự động

```javascript
// Anti-pattern: biến userInput thành HTML, nhưng chỉ tắt rule scanner.
// nosemgrep: javascript.lang.security.audit.unsafe-innerhtml
element.innerHTML = userInput;
```

Comment trên **không làm source–sink an toàn**. Chỉ suppress false positive có evidence, scope và reviewer. Một suppression diện rộng hoặc tắt rule làm CI xanh giả; policy update phải có review độc lập.

## 21. CodeQL trong gate: coi database và query coverage là một phần kết quả

CodeQL giúp phân tích source/dataflow, tùy language/framework/query pack. Với Java/Spring, database tạo thiếu code hoặc query pack không được chạy đúng sẽ không cung cấp bằng chứng cần thiết cho những module đó.

```bash
# Database phải được tạo đúng source/build và có đủ language/module coverage.
codeql database analyze ./codeql-db \
  ./queries/security.qls \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

Khi import SARIF, đọc **tool/query version, rule ID, locations, code flows/fingerprints** nếu có và liên kết với **commit SHA** của scan run. Không mặc định mọi SARIF result đều có fingerprint hoặc `baselineState` đáng tin cho debt snapshot nội bộ. Cùng rule ID không bảo đảm cùng root cause.

### 21.1. Những lỗi cần BLOCKED thay vì PASS

- CodeQL database build thất bại hoặc chỉ có một module trong monorepo.
- Query suite không tồn tại, bị đổi ngầm hoặc bỏ qua các security queries yêu cầu.
- Query timeout hoặc analysis partial nhưng pipeline vẫn tạo file SARIF rỗng.
- CI lấy SARIF của commit khác hoặc report cũ từ cache artifact.
- PR có thay đổi trong language/service chưa được hỗ trợ nhưng gate đang tuyên bố full coverage.

Không cộng `0 CodeQL alerts` của module chưa scan vào `0 vulnerabilities`. Ghi gap, owner và phương án thay thế đã được phê duyệt nếu cần.

## 22. OWASP ZAP trong gate: sự thật runtime cần tiền điều kiện

ZAP cung cấp kiểm thử động trên HTTP/browser workflows và các HTTP headers; nhưng có thể tạo alerts sơ bộ không hiểu data classification hoặc rules nghiệp vụ.

```bash
# Ví dụ ZAP Baseline trên staging đã được cấp phép, chỉ sau scope/preflight.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

ZAP Baseline chủ yếu dùng spider và **passive scanning**, không tự xác minh BOLA/mass assignment theo nhiều role/tenant, không chạy hết SPA workflows và không phải DAST active scan đầy đủ. Spider có thể gây side effect nếu ứng dụng sai thiết kế GET. Chỉ chạy trên host được phép, có excludes, time/request bounds và fixture tổng hợp.

### 22.1. DAST preflight tối thiểu

1. Xác minh target staging URL/host, artifact digest và config revision.
2. Xác minh rollout đã ổn định (không trộn replicas cũ/mới).
3. Xác nhận account synthetic có role/tenant đúng qua `/api/me` hoặc oracle.
4. Xác nhận route/method trong inventory được gọi thành công và response đúng contract.
5. Ghi context, excluded paths, auth states, session handling, crawl/API coverage.
6. Tách **passive alerts**, **active findings có quyền**, **API negative tests** và **browser observations**.

Nếu ZAP chỉ nhận `401` cho route bắt buộc, gate **BLOCKED/INCOMPLETE** chứ không PASS. Với JS/SPA, có thể cần browser crawler hoặc E2E automation; không dùng số URL spider được như một chứng nhận coverage tuyệt đối.

## 23. Liên kết SAST với DAST mà không nhân đôi lỗi

Một đường CodeQL cho thấy `request.orderId → repository.findById` thiếu guard; API test runtime cho thấy Alice đọc order Bob. Hai findings có thể cùng root cause, nhưng phải đối chiếu:

| Yếu tố | SAST | DAST |
|---|---|---|
| Code/source identity | Full commit SHA, symbol, query/ruleset | Build artifact gắn với SHA đó |
| Đường thực thi | Static call/dataflow | Request method, URL, actor, state |
| Bằng chứng | Source/sink/guard review | Response marker, DB/side-effect oracle |
| Điều kiện | Feature flags, branch/path feasibility | Login, role, tenant, session, environment |
| Impact | Giả thuyết dựa trên code | Có thể xác minh trong fixture test |

**Không cộng hai lần severity chỉ vì cả Semgrep và ZAP đều báo.** Một logical issue có thể có nhiều occurrences, được giữ riêng để truy vết. Ngược lại, hai luồng khác nhau tới cùng sink có thể cần hai fixes hoặc cùng một policy được test đủ các entrypoint.

## 24. Policy-as-code: quy tắc cần nhìn thấy, test và version hóa

Một gate tốt không nên chứa hàng loạt `if` không giải thích trong pipeline. **Policy-as-code** nên có:

- **Versioned policy**: commit/digest, owner, reviewer, hiệu lực.
- **Input schema**: scan metadata, finding triage, baseline relation, exception status.
- **Decision rules**: điều kiện FAIL/NEEDS_REVIEW/BLOCKED/PASS.
- **Required checks**: preflight nào bắt buộc ở PR, staging, release.
- **Audit trail**: lý do, findings, test IDs và bằng chứng.
- **Test fixture**: unit tests cho policy trước khi áp vào CI.

### 24.1. YAML minh họa chính sách, không phải cú pháp của Semgrep/ZAP

```yaml
policy_id: devsecops-quality-gate
revision: security-policy-12
scope: release
required_preflight:
  - exact_source_sha
  - source_to_artifact_provenance
  - deployed_artifact_digest_verified
  - stable_rollout
  - valid_sast_and_dast_reports
  - mandatory_module_and_api_coverage
blocking_findings:
  - risk_tier: CRITICAL
    evidence: [CONFIRMED, HIGH_CONFIDENCE]
    exception: approved_scoped_unexpired_only
  - risk_tier: HIGH
    evidence: [CONFIRMED]
    exception: approved_scoped_unexpired_only
mandatory_review:
  - risk_tier: CRITICAL
    evidence: [NEEDS_VALIDATION]
    release_hold_until_decision: true
  - risk_tier: HIGH
    evidence: [HIGH_CONFIDENCE, NEEDS_VALIDATION]
    release_hold_until_decision: true
scan_failure: BLOCKED
missing_required_coverage: BLOCKED
unknown_target_digest: BLOCKED
false_positive_requires:
  - evidence_ref
  - reviewer
  - scope
  - review_expiry
accepted_risk_requires:
  - authorized_owner
  - scoped_finding_and_deployment
  - residual_risk
  - expiration
  - audit_reference
```

Đây là **một hợp đồng mẫu**, không tự được thực thi chỉ vì có file YAML. Cần policy evaluator và test. Ngưỡng CRITICAL/HIGH/MEDIUM khác nhau tùy asset và quy định; trường `release_hold_until_decision` cần implementation rõ để không bỏ qua `NEEDS_REVIEW`.

### 24.2. Viết rule từ invariant thay vì danh sách payload

Ví dụ một **hard policy**: *“Không được triển khai phản hồi dữ liệu hồ sơ khách hàng lên shared CDN cache”*. Test trên staging có thể kiểm tra `Cache-Control` và A/B marker, ngay cả khi ZAP chưa báo một alert phù hợp. Gate nên hỗ trợ **business/security invariants** cùng findings của scanner.

## 25. Bộ dữ liệu triage để gate phân tích

Một finding record minh họa, không phải format mặc định của công cụ:

```json
{
  "logicalFindingId": "SEC-201",
  "occurrenceIds": ["semgrep-1042-07", "zap-1044-03"],
  "service": "orders-api",
  "sourceCommit": "<SOURCE_SHA>",
  "artifactDigest": "sha256:<IMAGE_DIGEST>",
  "environment": "isolated-staging",
  "category": "object-authorization",
  "riskTier": "CRITICAL",
  "confidence": "CONFIRMED",
  "baselineRelation": "NEWLY_INTRODUCED",
  "asset": "synthetic-cross-tenant-order",
  "actor": "alice-blue",
  "evidence": ["api-test/AUTH-04", "sanitized-zap-observation"],
  "owner": "order-service-team",
  "triageState": "OPEN",
  "exceptionRef": null
}
```

Để đi tới quyết định, gate còn cần **scan manifest có quyền tin cậy** xác nhận SHA/digest/ruleset/coverage, không chỉ tin các trường tự ghi trong JSON. Một finding chứa `riskTier=CRITICAL` mà chưa có data owner hoặc policy criteria có thể cần review; trình phân tích không nên lấy mọi trường client input như ground truth.

### 25.1. Các trường tối thiểu của một scan manifest

| Trường | Vai trò |
|---|---|
| `scanRunId` | Phân biệt các lần quét |
| `sourceSha` | Xác định code tree |
| `artifactDigest/deploymentId` | Bắt buộc khi gate kiểm tra runtime |
| `environment/configRevision` | Xác định runtime context |
| `toolVersion/rulesetVersion` | Giải thích thay đổi detection |
| `scope/coverage` | Định nghĩa thứ thực sự được kiểm tra |
| `scanStatus` | completed, partial, failed |
| `reportSha256` | Kiểm tra report bytes không đổi |
| `startedAt/endedAt` | Đối chiếu rollout và cập nhật config |
| `authFixtureVersion` | Biết role/tenant/marker nào được dùng |

Hash report chỉ là **integrity check**, không thay chữ ký/attestation và bảo vệ kho artifact nếu có attacker sửa cả report lẫn manifest.

## 26. Pseudocode policy evaluator: preflight trước risk

Đoạn mã sau minh họa **logic xử lý**, không phải thư viện hay script CI sẵn chạy. Các input đã được normalize/validated bởi thành phần đáng tin; exceptions phải được kiểm tra với approval store.

```python
from dataclasses import dataclass

@dataclass
class Decision:
    status: str
    reasons: list[str]
    relevant_findings: list[str]

def evaluate_release_gate(scan_context, findings, policy, approvals):
    # Các preflight thiết yếu không được suy từ report rỗng.
    if not scan_context.identity_verified:
        return Decision("BLOCKED", ["target identity not verified"], [])
    if not scan_context.required_reports_valid:
        return Decision("BLOCKED", ["invalid/missing scanner output"], [])
    if not scan_context.mandatory_coverage_met:
        return Decision("BLOCKED", ["mandatory coverage incomplete"], [])

    failures = []
    reviews = []

    for finding in findings:
        if finding.triage_state == "FALSE_POSITIVE":
            if approvals.false_positive_valid(finding, scan_context):
                continue
            reviews.append(finding.id)
            continue

        if approvals.accepted_risk_valid(finding, scan_context):
            # Ngoại lệ chỉ áp vào đúng scope và trong thời hạn hiệu lực.
            continue

        if finding.risk_tier == "CRITICAL":
            if finding.confidence in {"CONFIRMED", "HIGH_CONFIDENCE"}:
                failures.append(finding.id)
            else:
                reviews.append(finding.id)
        elif finding.risk_tier == "HIGH":
            if finding.confidence == "CONFIRMED":
                failures.append(finding.id)
            else:
                reviews.append(finding.id)
        elif finding.risk_tier == "UNASSESSED":
            reviews.append(finding.id)

    if failures:
        return Decision("FAIL", ["unaccepted blocking finding"], failures)
    if reviews:
        return Decision("NEEDS_REVIEW", ["risk validation required"], reviews)
    return Decision("PASS", ["required evidence met under policy"], [])
```

**Cần hiểu chính xác giới hạn của ví dụ:**

- Đây chỉ là **pseudocode**, không có định nghĩa lớp `Finding`, `ScanContext`, `ApprovalStore`, chưa kiểm tra signatures, deadlines, stale policy, scan windows hoặc exception approval permissions.
- `policy` là tham số minh họa nhưng các ngưỡng vẫn được viết trực tiếp trong logic trên; **triển khai thật phải đọc và kiểm thử policy revision** để bảo đảm chúng không sai khác.
- Một finding `MEDIUM` chưa vào gate trong ví dụ không có nghĩa được bỏ qua nghiệp vụ; policy thật cần ticket/SLA và có thể chặn nếu critical asset hoặc hard requirement.
- `NEEDS_REVIEW` không tự cho release; **caller phải đặt hold cho môi trường này** nếu quy tắc yêu cầu.
- Thứ tự ưu tiên `FAIL` và `BLOCKED` trong ví dụ là lựa chọn thiết kế: **BLOCKED preflight** đứng trước mọi risk conclusion, nhưng nhiều findings có thể được báo kèm. Không dùng kết quả này để tuyên bố “không có lỗ hổng”.

### 26.1. Đừng để code đánh giá policy tự tin vào input không đáng tin

PR không nên được quyền sửa `risk_tier`, `approved_by` hay `scan_status` trong một file self-declared để tự thông qua. Triage/approval được lưu ở hệ thống có phân quyền, scan manifests được đối chiếu với CI/registry/deployment và policy được bảo vệ qua code review.

## 27. Bảng kiểm thử policy engine bắt buộc

| ID | Scenario | Input nổi bật | Kỳ vọng |
|---|---|---|---|
| `GATE-01` | Confirmed cross-tenant BOLA | CRITICAL + CONFIRMED, không ngoại lệ | **FAIL** |
| `GATE-02` | Suspected critical sink | CRITICAL + NEEDS_VALIDATION | **NEEDS_REVIEW/hold** |
| `GATE-03` | Confirmed minor hardening | LOW + CONFIRMED, không vi phạm hard rule | **PASS + ticket** theo policy |
| `GATE-04` | Scan thiếu module | Required CodeQL module chưa scan | **BLOCKED** |
| `GATE-05` | Wrong runtime digest | ZAP scan image cũ | **BLOCKED** |
| `GATE-06` | False positive có evidence | Reviewer hợp lệ và scope khớp | Không chặn finding đó, vẫn ghi audit |
| `GATE-07` | Suppression hết hạn | Expired/owner không đủ quyền | **NEEDS_REVIEW** hoặc FAIL theo policy |
| `GATE-08` | Accepted risk đúng hạn | Chính sách cho phép đúng finding/env | Gate có thể cho qua, finding vẫn **OPEN/ACCEPTED_RISK** |
| `GATE-09` | Legacy Critical confirmed | Baseline cũ, risk chưa được phê duyệt | **FAIL release** nếu policy yêu cầu |
| `GATE-10` | Rule upgrade phát hiện mới | NEWLY_DETECTED trên code cũ | **Triage**, không tự gán newly introduced |
| `GATE-11` | Scanner crash, JSON rỗng | Tool exit fail/invalid report | **BLOCKED** |
| `GATE-12` | Positive control hỏng | API luôn trả 401, auth fixture sai | **BLOCKED**, không phải security PASS |

**Để kiểm thử aggregator**, cần thêm case **nhiều findings** với mức khác nhau, cách sắp xếp trạng thái, và logic fail-closed khi hệ thống triage/approval store không truy cập được. Hệ thống thật nên có test cho việc thay policy revision/exception hết hạn và attacker sửa input.

## 28. Quản lý exception: ai có quyền cho qua, với điều kiện gì?

Một quality gate thực tế đôi khi cần exception, nhưng phải khác với tắt công cụ:

| Loại quyết định | Có thể hợp lệ khi | Điều bắt buộc |
|---|---|---|
| **FALSE_POSITIVE** | Giả định của rule đã được chứng minh sai | Code/path/runtime evidence, reviewer, scope, expiry/recheck |
| **ACCEPTED_RISK** | Lỗ hổng thật nhưng risk owner chấp nhận tạm theo policy | Owner có quyền, impact, mitigation, hạn, audit |
| **TEMPORARY_BYPASS** | Incident vận hành làm một scan chưa khả thi | Chỉ theo quy trình khẩn, mục tiêu release/scope, expiry và retest |
| **MITIGATED** | WAF, disable feature hoặc thu hẹp quyền giảm rủi ro | Không đổi thành FIXED; ticket sửa gốc và residual risk |
| **FIXED_VERIFIED** | Nguyên nhân đã sửa, đúng build, tests đủ | Link fix commit, artifact, scan/test evidence |

### 28.1. Mẫu exception có thể kiểm toán

```yaml
exception_id: EX-2026-041
finding_id: SEC-417
decision: ACCEPTED_RISK
scope:
  service: orders-api
  environment: isolated-staging
  artifact_family: "orders-api signed release channel"
reason: "Legacy function is isolated; replacement is scheduled."
residual_risk: "Confirmed issue remains in restricted workflow."
mitigations:
  - "feature disabled for unapproved users"
approver: security-risk-owner
approved_at: "2026-12-01T09:00:00Z"
expires_at: "2027-01-15T09:00:00Z"
evidence_ref: "reviews/SEC-417"
revalidate_if:
  - "feature_flag_changed"
  - "new_external_route"
  - "asset_classification_changed"
```

Đây là **mô hình dữ liệu minh họa**, không phải ngoại lệ đã được cấp thật. **Không lưu secret hoặc token** trong exception. Cần kiểm tra approval từ nguồn có quyền, không tin chuỗi `approver` do PR tự ghi.

### 28.2. Ngoại lệ hết hạn không được tự gia hạn

Sau khi hết hạn hoặc thay scope, gate phải xem lại finding theo policy. Cơ chế nhắc việc/owner giúp ngăn exception trở thành bỏ qua vĩnh viễn. Khi một lỗ hổng tăng exposure, phải re-triage dù `expires_at` chưa tới.

## 29. PR gate và release gate phải tách phạm vi

Một kiến trúc CI/CD hữu ích có hai lớp chính:

```mermaid
flowchart TD
    A["Pull request"] --> B["SAST Semgrep/CodeQL + unit security tests"]
    B --> C["PR identity/coverage + new-finding policy"]
    C --> D{"PR gate đạt?"}
    D -- "Không" --> X["FAIL / HOLD / BLOCKED"]
    D -- "Có" --> E["Merge / build immutable artifact"]
    E --> F["Deploy isolated staging, verify digest"]
    F --> G["DAST ZAP + API/browser tests"]
    G --> H["Release identity/coverage + impact/exception policy"]
    H --> I{"Release gate đạt?"}
    I -- "Không" --> Y["FAIL / HOLD / BLOCKED"]
    I -- "Có" --> J["Release approval + audit evidence"]
    K["Scheduled full SAST main scan"] --> L["Legacy backlog, risk/owner/SLA"]
    L --> C
    L --> H
```

### 29.1. PR gate

Mục tiêu: **không cho code mới tạo rủi ro bị cấm**, rà hot paths và không che scan failure. Thường tập trung source commit, Semgrep/CodeQL và regression unit/integration; dùng baseline có kiểm soát nếu legacy backlog lớn.

### 29.2. Release gate

Mục tiêu: xác minh **artifact đã build và môi trường triển khai**, các luồng DAST/API/browser, tài sản nhạy cảm, exception và lỗi nghiêm trọng tồn đọng. Nó có thể chặn một release dù PR SAST đã PASS.

### 29.3. Gate không thay threat modeling

Một PR chỉ thay đổi cấu hình identity provider, proxy/CDN, tenant model hoặc feature flag có thể tạo đường khai thác mới mà scanner SAST không bắt được. Policy cần kích hoạt review/DAST bổ sung theo **change risk**, không chỉ dựa trên số alerts mới.

## 30. Tích hợp CI/CD: tách scan, normalize, review và decision

Một workflow minh họa **không phải YAML chạy ngay** của bất kỳ CI provider:

```yaml
workflow: risk-confidence-security-gates
policy_revision: security-policy-12
stages:
  - name: checkout_and_identity
    require_exact_commit: true
    require_clean_tree: true
    outputs: [source_sha, dependency_lock_refs]
  - name: sast
    tools: [Semgrep, CodeQL]
    required_modules: [orders-api, billing-api, customer-ui]
    outputs: [json_reports, sarif_reports, tool_versions, ruleset_versions]
    on_failure: BLOCKED
  - name: normalize_and_triage
    inputs: [scan_manifests, approved_baseline, risk_policy]
    outputs: [normalized_findings, risk_tiers, confidence, review_queue]
  - name: pr_gate
    require_valid_reports: true
    require_mandatory_coverage: true
    fail_on_unaccepted_new_blocking_findings: true
  - name: deploy_staging
    require_artifact_digest: true
    require_stable_rollout: true
    outputs: [deployment_id, artifact_digest, config_revision]
  - name: dast
    tools: [OWASP_ZAP, api_authorization_tests, browser_tests]
    synthetic_fixtures_only: true
    require_auth_preflight: true
    output: sanitized_runtime_evidence
    on_failure: BLOCKED
  - name: release_gate
    require_runtime_identity_and_coverage: true
    enforce_risk_and_confidence_policy: true
    respect_only_approved_unexpired_exceptions: true
  - name: publish_audit
    outputs: [decision, reasons, scan_manifest, report_hashes, owner]
```

Để triển khai thực tế cần **engine đánh giá policy**, jobs cụ thể, các bước ký/xác minh artifact, quyền secrets và cách báo trạng thái. Không thể chỉ ghi `on_failure: BLOCKED` trong file không có consumer rồi cho rằng pipeline đã an toàn.

### 30.1. Ba trường hợp phải tránh trong shell/CI

```bash
# Anti-pattern 1: che mọi lỗi scanner, kể cả crash/config error.
semgrep scan --config rules/security.yml . || true

# Anti-pattern 2: quét xong nhưng bỏ qua source SHA và report validity.
# Anti-pattern 3: lấy JSON rỗng do scanner timeout thành "0 findings".
```

Một thiết kế đúng sẽ **phân biệt kết quả scanner thành công có findings** với **scanner thất bại**, và chỉ cho policy evaluator xử lý dữ liệu đã validated. CLI flags và exit-code behaviors thay đổi giữa phiên bản/tool, vì vậy pipeline phải test chúng trên version đã pin.

## 31. Kiểm soát nguồn policy và chống can thiệp từ PR

Một PR không đáng tin có thể cố thay `rules/security.yml`, `exclude`, script normalize report, exception list hoặc tên job để làm gate “xanh”. Vì vậy:

- Tách **policy repository/approved revision** khỏi quyền tự do sửa của PR khi cần.
- Yêu cầu **code review có owner bảo mật** khi ruleset hoặc allowlist thay đổi.
- Giới hạn secrets trong PR không đáng tin; không dùng production credentials để chạy code tùy ý.
- Chỉ đưa report từ **trusted scanner job** vào approval engine; kiểm tra hash và source SHA.
- Ghi mọi thay đổi policy/version/exceptions vào audit trail có quyền kiểm soát.
- Khi tool hoặc endpoint triage không sẵn sàng, dùng **BLOCKED** hoặc emergency exception theo quy trình, không `allow all`.
- Bảo vệ thông tin trong SARIF/JSON/ZAP evidence: có thể có source snippets, paths, headers, token; cần redact và retention.

**Không để account developer tự duyệt exception cho finding của chính PR** nếu chính sách yêu cầu phân tách nhiệm vụ. Nếu cần thực thi thủ công, reviewer phải có bằng chứng và giới hạn thời gian.

## 32. Kết quả gate phải giải thích được cho developer và stakeholder

Một quyết định tốt nên trả:

```json
{
  "gate": "release-security",
  "status": "FAIL",
  "policyRevision": "security-policy-12",
  "sourceSha": "<SOURCE_SHA>",
  "artifactDigest": "sha256:<IMAGE_DIGEST>",
  "environment": "isolated-staging",
  "scanStatus": "complete",
  "requiredCoverageMet": true,
  "blockingFindings": [
    {
      "id": "SEC-201",
      "riskTier": "CRITICAL",
      "confidence": "CONFIRMED",
      "reason": "Cross-tenant order read with synthetic fixture",
      "evidenceRef": "api-test/AUTH-04",
      "owner": "order-service-team"
    }
  ],
  "nextAction": "Fix tenant guard; rebuild and retest on exact digest."
}
```

**Đây là kết quả minh họa**, không phải một lần scan thật. Khi trạng thái `PASS`, vẫn cần ghi **phạm vi và các exceptions còn hiệu lực**. Khi `BLOCKED`, ghi nguyên nhân kỹ thuật, module/route chưa quét, người xử lý và điều kiện chạy lại. Không chỉ cho ra một icon đỏ/xanh không có bằng chứng.

### 32.1. Tránh tiết lộ secrets qua artifact

Không đưa raw `Authorization`/`Cookie`, JWT, private data, signed URLs hoặc payload chứa PII vào job summary. Dùng test accounts/markers tổng hợp và sanitized evidence. Với raw evidence cần giữ để điều tra, dùng kho riêng có quyền, retention và audit theo quy định.

## 33. Chỉ số giúp đo hiệu quả gate

| Metric | Ý nghĩa | Cạm bẫy |
|---|---|---|
| **Gate pass rate** | Tỷ lệ bước có đủ bằng chứng và đạt policy | Không xem tăng PASS là an toàn nếu giảm coverage |
| **Blocked scans** | Số lần thiếu kết quả tin cậy | Không cộng vào PASS |
| **Time to triage** | Độ trễ xử lý NEEDS_REVIEW | Không để review tồn vô hạn |
| **Confirmed blocking findings** | Vấn đề cần sửa/escalate | Không chỉ đếm raw alerts |
| **New vs existing findings** | Nợ mới và tồn đọng | Nhiễu nếu ruleset đổi |
| **False-positive rate by rule** | Chất lượng detector và burden triage | Phải có evidence review, không chỉ dismiss vô cớ |
| **Coverage by module/role** | Phần thực sự được quét | `0 alerts` ở route chưa test không có nghĩa safe |
| **Exception expiration** | Tỷ lệ ngoại lệ còn hiệu lực/quá hạn | Không để auto-renew |
| **Verified remediation time** | Thời gian từ xác nhận lỗi tới bản sửa được retest | Đừng chỉ đo PR merged |
| **Reopened findings** | Lỗi quay lại hoặc matcher sai | Cần xem nguyên nhân, versions và controls |

### 33.1. Mẫu báo cáo theo tuần

Có thể trình bày ba số liệu **song song**: mức chặn được xác minh, số ca `NEEDS_REVIEW` quá hạn và số lần `BLOCKED` do tool/coverage. Dashboard chỉ báo ít alert nhưng có nhiều scans bị chặn cần cảnh báo mạnh hơn một pipeline có nhiều findings đã được triage minh bạch.

## 34. Bài thực hành: đưa ra quyết định không dựa vào màu sắc scanner

Một tổ chức có policy minh họa ở phần 24. Các kết quả dưới đây là **dữ liệu giả trên staging**:

| Case | Tín hiệu | Độ tin cậy | Ngữ cảnh |
|---|---|---|---|
| **A** | CodeQL SQL concatenation, risk tiềm năng HIGH | NEEDS_VALIDATION | Chưa rõ input có do HTTP client kiểm soát |
| **B** | ZAP/API test Alice đọc marker Carol | CONFIRMED | Dữ liệu thử cross-tenant, đúng digest |
| **C** | Semgrep báo `innerHTML`, rule High | DISPROVED_IN_SCOPE | Chỉ gán HTML constant do server kiểm soát, đã review |
| **D** | Semgrep/CodeQL report rỗng | Không áp dụng | CodeQL database thiếu `billing-api` |
| **E** | ZAP CSP header missing ở trang catalog | CONFIRMED cho header | Không có dữ liệu riêng, XSS chưa được chứng minh |
| **F** | Existing Critical finding có owner | CONFIRMED | Đang trong debt baseline, không có accepted risk |
| **G** | High finding đã có accepted risk | CONFIRMED | Exception hợp lệ nhưng chỉ cho staging, PR định deploy production |
| **H** | Semgrep mới báo 20 findings | NEEDS_REVIEW | Ruleset vừa nâng cấp; source không đổi |

### 34.1. Nhiệm vụ

1. Chọn `PASS/FAIL/NEEDS_REVIEW/BLOCKED` cho A–H ở **PR gate** và **release gate**, nói rõ các điều kiện chưa biết.
2. Vì sao B có cơ sở chặn mạnh hơn A dù A là High từ static tool?
3. Vì sao D **không thể PASS** dù số alert bằng 0?
4. Phân biệt **policy violation được chứng minh** với **XSS exploit được chứng minh** ở E.
5. Khi F đã tồn tại lâu, vì sao baseline không tự cho phép release?
6. Vì sao exception của G không áp được cho production dù chưa hết hạn?
7. Với H, thiết kế dual-run cùng commit/ruleset cũ–mới và cách triage findings mới thấy.
8. Viết ít nhất ba test cases cho policy evaluator và một ví dụ log quyết định có owner.

### 34.2. Hướng giải tham khảo

| Case | Hành động đúng theo dữ kiện | Lý do |
|---|---|---|
| **A** | **NEEDS_REVIEW**, có thể hold nếu policy yêu cầu | Thiếu đường HTTP source→sink/guard; không tự FAIL như exploit confirmed |
| **B** | **FAIL release/escalate** | Cross-tenant confidentiality violation đã xác minh |
| **C** | Có thể dismiss đúng scope sau review | False positive có bằng chứng, không bỏ review các `innerHTML` khác |
| **D** | **BLOCKED** | Required module không được phân tích |
| **E** | Hard-policy fix/review theo tài sản; không tự gán XSS | Thiếu CSP khác với script execution |
| **F** | Kiểm tra ngưỡng release: có thể **FAIL** theo policy | Legacy finding không đồng nghĩa accepted risk |
| **G** | **Không áp exception** cho production; cần review/FAIL theo risk | Environment vượt scope được phê duyệt |
| **H** | **Rule-migration triage** | Newly detected không đồng nghĩa PR giới thiệu lỗi |

Đây là hướng giải theo policy ví dụ. PR gate có thể chưa chạy DAST; không nên bắt PR phải có một ZAP report nếu workflow chỉ định DAST ở release, nhưng release gate phải có bằng chứng runtime khi bắt buộc.

## 35. Acceptance criteria Gherkin cho risk-based quality gate

```gherkin
Feature: Quality gate dựa trên rủi ro và mức tin cậy

  Scenario: Chặn một lỗi cross-tenant đã xác minh
    Given staging chạy đúng artifact digest của release candidate
    And actor Alice và Carol có session/tenant tổng hợp hợp lệ
    And API test xác minh Alice đọc được marker riêng của Carol
    When release gate đánh giá finding CRITICAL và CONFIRMED
    Then kết quả gate là FAIL
    And báo cáo ghi finding ID, asset, scope, evidence và owner

  Scenario: Finding High chưa đủ bằng chứng được đưa vào review
    Given CodeQL báo một SQL sink nhưng preconditions còn chưa rõ
    And finding được triage HIGH và NEEDS_VALIDATION
    When PR gate chạy theo policy yêu cầu review
    Then finding được đưa tới AppSec reviewer có hạn xử lý
    And pipeline không tự đổi thành PASS vì confidence thấp

  Scenario: Quét thiếu module quan trọng phải bị chặn
    Given billing-api thuộc danh sách module bắt buộc
    And CodeQL database không chứa billing-api
    When SAST report trả không có alert ở billing-api
    Then trạng thái scan là BLOCKED
    And release không được coi billing-api không có lỗ hổng

  Scenario: Ngoại lệ chỉ có tác dụng trong đúng phạm vi
    Given finding SEC-417 có accepted risk cho isolated-staging
    And thời hạn phê duyệt chưa hết
    When policy evaluator xét release lên production
    Then ngoại lệ không được áp cho production
    And finding vẫn chịu điều kiện chặn của production

  Scenario: Không coi lỗi cũ bị exclude là đã sửa
    Given baseline có finding ở orders-api
    And current scan loại orders-api khỏi phạm vi
    When comparator không còn thấy finding trong report mới
    Then finding được ghi NOT_ASSESSED
    And gate không đánh dấu FIXED_VERIFIED

  Scenario: Scanner thất bại không làm pipeline xanh
    Given Semgrep hoặc CodeQL không tạo được báo cáo hợp lệ
    When policy evaluator xử lý job
    Then gate báo BLOCKED với nguyên nhân tool/report
    And không coi file kết quả rỗng là 0 lỗi bảo mật

  Scenario: Fix phải được kiểm tra trên đúng bản triển khai
    Given fix nằm trong commit c2 và image digest d2
    And staging vẫn chạy digest d1
    When ZAP scan staging không còn thấy alert
    Then runtime verification của d2 là BLOCKED
    And finding không được đóng FIXED_VERIFIED
```

Các kịch bản Gherkin chỉ là **điều kiện nghiệm thu**. CI thật cần step definitions, fixture, trusted scan manifests, policy evaluator và những assertions có thể chạy. Một file YAML tự khai trạng thái `PASS` không phải một phép kiểm đã được thực hiện.

## 36. Checklist trước khi đưa quality gate vào production

- [ ] Có định nghĩa **risk tier**, **confidence tier**, severity, exposure và business impact tách bạch.
- [ ] Chính sách phân biệt **pattern/config finding** với **hành vi/tác động đã xác minh**.
- [ ] Có data/service owner xác nhận ranh giới tenant, dữ liệu nhạy cảm và nghiệp vụ quan trọng.
- [ ] Risk cao nhưng confidence thấp không được tự giảm thành Low; có owner và hạn xác minh.
- [ ] Confidence scanner được tách khỏi confidence của bằng chứng triage.
- [ ] CVSS/CWE/EPSS chỉ được sử dụng đúng mục đích, không thay business decision.
- [ ] Source SHA, ruleset/query pack và tool versions được pin/ghi trong manifest.
- [ ] DAST gắn với đúng image digest, deployment ID, config revision và stable rollout.
- [ ] Scan health, report integrity và coverage được kiểm **trước** risk evaluation.
- [ ] Required module thiếu scan, auth preflight lỗi hoặc ZAP không tới API phải báo `BLOCKED`.
- [ ] PASS/FAIL/NEEDS_REVIEW/BLOCKED được định nghĩa cùng release-hold behavior.
- [ ] PR gate và release gate có mục tiêu, phạm vi và policy riêng.
- [ ] Baseline tồn đọng không tự biến mọi finding cũ thành accepted risk.
- [ ] Các findings newly detected do ruleset upgrade được phân biệt với newly introduced.
- [ ] Các đường rủi ro tăng reachability vì code mới được review dù finding cũ.
- [ ] Semgrep/CodeQL outputs được triage theo source–sink, scope và model coverage.
- [ ] ZAP/passive alerts và business/API tests được phân biệt; spider không thay authz tests.
- [ ] Có positive controls để chứng minh tính năng hợp lệ vẫn chạy.
- [ ] Có negative controls với marker tổng hợp và trước–sau state cho confidentiality/integrity.
- [ ] Availability tests dùng budget/stop conditions, không gây quá tải production.
- [ ] False positive có reviewer, evidence, scope và thời hạn kiểm tra lại.
- [ ] Accepted risk chỉ hợp lệ khi đúng owner, environment, artifact/scope và expiry.
- [ ] Không dùng suppression hoặc `|| true` để làm scanner crash thành PASS.
- [ ] Policy repository và approval store không bị PR không đáng tin sửa để tự duyệt.
- [ ] Quyết định gate có reason, IDs, links, remediation/retest actions và audit trail.
- [ ] Không lưu token/cookie/secret/PII thật trong scan artifacts hoặc CI summary.
- [ ] Có policy unit tests cho missing coverage, expired exception, wrong digest và multiple findings.
- [ ] Đã chạy thử gate trên findings giả để kiểm tra fail-open/fail-closed theo thiết kế.
- [ ] Metrics hiển thị findings đã xác minh, review backlog, blocked scans và scan coverage.
- [ ] Lỗi chỉ đóng khi source/runtime fix được xác minh trên đúng build theo policy.

## 37. Tổng kết

**Xác định điều kiện chặn dựa trên rủi ro và mức tin cậy** không phải lựa chọn một ngưỡng High/Critical rồi để scanner quyết định tất cả. Cần đánh giá **tài sản và tác động, đường khai thác, độ phơi bày, guard, độ chắc của bằng chứng**, đồng thời bảo đảm **source/build/environment và scan coverage đều đúng**. Finding đã xác minh với impact nghiêm trọng có thể cần FAIL, finding nguy hiểm nhưng thiếu evidence cần review có thời hạn, còn thiếu scan/target identity phải BLOCKED — không bao giờ được đổi thành PASS chỉ vì báo cáo rỗng.

Trong **DEVSECOPS_SAST_DAST**, dùng **Semgrep/CodeQL** để tìm nguồn–sink và kiểm soát code mới; dùng **OWASP ZAP cùng API/browser tests** để xác minh hành vi runtime trên đúng artifact với dữ liệu tổng hợp. Quản trị baseline, false positives, mitigations và exceptions bằng owner/approval/expiry, phân biệt **PR gate** với **release gate**, và thực thi policy-as-code có kiểm thử, báo cáo giải thích được. **Quality gate đáng tin phải chặn rủi ro có căn cứ, buộc làm rõ những điều chưa chắc chắn và không bao giờ biến khoảng trống kiểm thử thành bằng chứng an toàn.**
