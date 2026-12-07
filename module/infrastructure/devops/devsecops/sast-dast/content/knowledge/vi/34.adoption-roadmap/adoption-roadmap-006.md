# Đào tạo nhóm phát triển đọc bằng chứng và sửa nguyên nhân gốc

Một nhóm phát triển vừa bật Semgrep trong pull request, CodeQL trong pipeline phân tích mã và OWASP ZAP trên môi trường staging. Dashboard của nhóm có hàng trăm cảnh báo, nhưng các pull request vẫn luân phiên giữa hai trạng thái: một số developer sửa ngay dòng code bị tô đỏ để công cụ không báo nữa; số khác tắt rule hoặc đóng finding là *false positive* vì chưa biết đọc bằng chứng. Khi retest bằng một tài khoản khác, cùng nguyên nhân gốc xuất hiện ở endpoint chưa từng được kiểm. Vấn đề không còn nằm ở việc **có scanner hay không** mà ở năng lực **hiểu kết quả, xác minh giả thuyết, sửa đúng lớp và chứng minh bản sửa có hiệu lực**.

Bài **“Đào tạo nhóm phát triển đọc bằng chứng và sửa nguyên nhân gốc”** thuộc chương **Lộ trình áp dụng** của module `DEVSECOPS_SAST_DAST`. Trọng tâm là giúp nhóm phân biệt **SAST** (phân tích tĩnh mã nguồn) với **DAST** (kiểm thử động ứng dụng đang chạy), đọc và xác minh kết quả từ **Semgrep, CodeQL và OWASP ZAP**, rồi đưa cách xử lý nhất quán vào **CI/CD**. Đây không chỉ là một lịch học công cụ: nó là chương trình phát triển năng lực và cơ chế vận hành để mọi finding đều có owner, bằng chứng, trạng thái, nguyên nhân gốc và tiêu chí đóng rõ ràng.

Bài sử dụng tình huống giả lập của hệ thống `orders-api` để minh họa từ phân tích báo cáo đến sửa root cause. Mọi tài khoản, request, file report và số liệu là **dữ liệu học tập**, không phải scan thực. Các lệnh/đoạn mã cần được xem là minh họa, không phải cấu hình được xác nhận cho một tool/version cụ thể.

> **Giới hạn an toàn:** Chỉ kiểm thử trên mã và môi trường được cấp phép, ưu tiên sandbox/staging với dữ liệu giả và tài khoản test. Không sử dụng thông tin xác thực thật trong tài liệu, log hay bài tập. Không chạy active DAST ngoài scope, đặc biệt trên endpoint tạo giao dịch, gửi email, thanh toán hoặc xóa dữ liệu. Các thí nghiệm offline chỉ xử lý bằng chứng tổng hợp; không cần kết nối tới hệ thống thật. Trong STEP 4, mã và kiểm thử **được biên soạn nhưng không chạy**; kiểm định chuyên môn tiếp theo thuộc công đoạn riêng.

## Mục tiêu học tập và đầu ra mong đợi

Hoàn thành bài, người học có thể:

1. Đọc một finding từ Semgrep, CodeQL hoặc ZAP và trình bày **tool đã thấy gì, chưa thấy gì, vì sao đáng quan tâm**.
2. Phân biệt dấu hiệu, đường dữ liệu, nguồn/sink, trust boundary, exploit preconditions, tác động và **nguyên nhân gốc**.
3. Phân loại **confirmed true positive, false positive, duplicate, not applicable, inconclusive và coverage gap**, với bằng chứng tương ứng.
4. Không nhầm `HTTP 200` của trang đăng nhập, scan timeout hay báo cáo rỗng với ứng dụng đã an toàn.
5. Thiết kế một phép xác minh lỗ hổng an toàn bằng dữ liệu giả và **positive/negative controls**.
6. Tạo bản vá **ở đúng authorization/validation/encoding/data-access boundary**, không chỉ sửa vị trí scanner chỉ ra.
7. Viết regression tests bảo vệ invariants qua nhiều routes, roles và entrypoints.
8. Đối chiếu source commit, image digest, scanner ruleset, target scope và report trước khi tuyên bố retest thành công.
9. Tham gia triage theo vai trò developer, security champion, AppSec, QA, platform hoặc product owner.
10. Áp dụng chương trình đào tạo theo giai đoạn, đo **năng lực thực và remediation quality**, tránh chạy theo số cảnh báo đóng.
11. Thiết kế workflow CI/CD để không dùng một report thiếu coverage làm lý do cho release PASS.
12. Biết khi nào cần đưa issue cho người có chuyên môn, yêu cầu ngoại lệ rủi ro và dừng phép kiểm có tác động bất thường.

**Đầu ra thực hành:** một bộ finding record đã triage, sơ đồ causal chain, patch proposal, regression matrix, evidence bundle, quyết định retest, rubric chấm điểm và kế hoạch cải thiện năng lực của nhóm.

## 1. Định nghĩa “đọc được bằng chứng” trong DevSecOps

Biết sử dụng scanner không giống biết giải thích kết quả. Một người có thể chạy thành công ba công cụ nhưng vẫn không biết liệu báo cáo có bao phủ phần code/API cần kiểm.

**Đọc bằng chứng** là khả năng trả lời một chuỗi câu hỏi được kiểm chứng:

- **Nguồn:** bằng chứng đến từ công cụ nào, phiên bản nào, run nào?
- **Phạm vi:** mã nguồn, rule, module, route, method, role và môi trường nào thực sự được kiểm?
- **Observation:** những facts nào có trong snippet/trace/request/response?
- **Giả thuyết:** rule cho rằng control nào thất bại?
- **Điều kiện:** attacker cần user role, input, object ownership hay state gì?
- **Tác động:** nếu đúng, ảnh hưởng tới bí mật, toàn vẹn, sẵn sàng hoặc business rules nào?
- **Xác minh:** phép thử an toàn nào phân biệt true positive với false positive?
- **Nguyên nhân:** thiếu control ở lớp nào, có bao nhiêu call sites?
- **Khắc phục:** thay đổi nào làm invariant được enforce?
- **Đóng:** bằng chứng nào chứng minh patch đã chạy trên đúng artifact và mọi đường bắt buộc đã retest?

Nếu thiếu một mắt xích, có thể chưa đủ căn cứ để kết luận. `INCONCLUSIVE` là một trạng thái hợp lệ và có giá trị hơn việc gắn nhãn `FIXED` chỉ để đóng ticket.

### 1.1. Kết quả cần phân biệt ngay từ buổi đầu

| Trạng thái | Ý nghĩa | Điều không nên suy |
| --- | --- | --- |
| `SCAN_COMPLETE_VERIFIED` | Tool hoàn tất trên phạm vi đã xác minh | Không tự chứng minh “không có lỗ hổng” |
| `SCAN_PARTIAL` | Có một số output nhưng thiếu phạm vi | Không gọi zero findings là clean |
| `CONFIRMED` | Có bằng chứng lỗ hổng áp dụng được | Không đồng nghĩa đã xử lý |
| `FALSE_POSITIVE` | Có bằng chứng rule cảnh báo sai | Không nên dùng cho issue thật chưa sửa |
| `NOT_APPLICABLE` | Không áp dụng tới artifact/context cụ thể | Không suy nguyên nhân gốc đã hết |
| `DUPLICATE` | Cùng một root cause với record khác | Không đóng parent finding |
| `FIXED_UNVERIFIED` | Code đã thay nhưng chưa đủ retest | Không báo đã loại bỏ rủi ro |
| `VERIFIED_REMEDIATED` | Fix và regression evidence hợp lệ | Chỉ đúng trong scope đã kiểm |
| `ACCEPTED_RISK` | Chủ sở hữu rủi ro chấp nhận có điều kiện | Không phải remediation |
| `INCONCLUSIVE` | Chưa đủ bằng chứng phân loại | Không ép true/false positive |

Các tên trên là **taxonomy nội bộ minh họa**, không phải enum bắt buộc của Semgrep/CodeQL/ZAP.

## 2. Vì sao chỉ đào tạo cách “giảm số alert” sẽ thất bại?

Một chương trình đánh giá developer bằng số finding đã đóng có thể tạo động cơ:
- Chuyển code sang helper khiến pattern rule không match nhưng vẫn còn sink nguy hiểm.
- Chuyển một validation check sang frontend trong khi backend vẫn tin input.
- Bổ sung deny-all khiến negative test pass nhưng positive operations thất bại.
- Tắt hoặc suppress rule để pipeline xanh.
- Đóng finding là false positive mà chưa chứng minh giả thuyết của rule sai.
- Chạy DAST bằng admin token, không kiểm role buyer.
- Chỉ retest endpoint xuất hiện trong alert, bỏ qua API/version/GraphQL/export khác.
- Reuse report từ commit trước vì job mới timeout.
- Tạo các câu trả lời chung “Không thể khai thác” không gắn điều kiện thực.

**Mục tiêu đúng:** tỷ lệ finding có root cause xác minh được, patch có regression tests và review, coverage đạt yêu cầu; không phải số dòng alert đỏ đã biến mất.

### 2.1. Công thức điều hành

Một vấn đề có thể đi theo chuỗi:

```mermaid
flowchart LR
    A["Scanner finding"] --> B["Evidence review"]
    B --> C{"Hypothesis applicable?"}
    C -- "Unknown" --> D["Collect safe evidence"]
    D --> B
    C -- "No" --> E["Document FP / N-A"]
    C -- "Yes" --> F["Confirm root cause"]
    F --> G["Fix invariant at trust boundary"]
    G --> H["Regression: positive + negative"]
    H --> I["Retest right artifact + scope"]
    I --> J{"Evidence complete?"}
    J -- "No" --> K["FIXED_UNVERIFIED / INCONCLUSIVE"]
    K --> D
    J -- "Yes" --> L["Independent review + closure"]
```

## 3. Nền tảng trước khi học scanner: luồng dữ liệu và trust boundary

Kỹ năng gốc cần có ở mọi backend/frontend developer:

1. Biết một request đi từ client qua gateway, controller, service, repository, cache, message broker và external integration như thế nào.
2. Hiểu dữ liệu nào **do client kiểm soát**: path/query/body/header/cookie upload.
3. Phân biệt authentication (*ai đang gửi?*) với authorization (*được làm gì với object nào?*).
4. Biết validation, encoding, parameterized query, secrets management và least privilege áp dụng ở **đúng sink/boundary**.
5. Hiểu session/cookie/token/CSRF/CORS không phải những từ đồng nghĩa.
6. Biết rằng HTTP 403/404/200 cần đọc theo business oracle; một 403 trong negative authorization test có thể đúng.
7. Hiểu một lỗ hổng có thể xuất hiện qua nhiều entrypoints dù chỉ một scanner finding.
8. Hiểu scanner có giới hạn với dynamic code, framework-specific behavior, business logic và runtime state.

### 3.1. Ví dụ “entrypoint không phải root cause”

Một API `GET /api/orders/{id}` trước đây trả đơn hàng B2 khi buyer A gọi. Developer thêm check owner tại GET controller và alert biến mất. Tuy nhiên `GET /api/orders/{id}/export` hoặc một GraphQL resolver vẫn gọi `OrderRepository.findById(id)` không ràng buộc owner/tenant.

- **Triệu chứng:** buyer A xem B2 ở GET.
- **Root cause:** service/repository không enforce object-level authorization nhất quán.
- **Fix nông:** guard ở một controller.
- **Fix bền:** actor/tenant/action policy được áp dụng trên mọi data-access path; query scoped; regression tests trên mỗi entrypoint.
- **Bằng chứng đóng:** A→A1 allowed, A→B2 denied trên GET/export/GraphQL, không lộ B2 trong body, log hoặc job side effects.

Người học phải **tự phát biểu được invariant** trước khi đọc lời giải. Nếu chỉ sửa dòng scanner tô đỏ, bài thực hành chưa đạt.

## 4. Khung năng lực cho từng cấp độ

Đề xuất bốn mức năng lực có thể quan sát trong code review/lab:

| Cấp | Năng lực quan sát được | Minh chứng | Giới hạn |
| --- | --- | --- | --- |
| **L0 – Nhận diện** | Tìm được rule, location, message, request/response | Tóm tắt bằng lời của mình | Chưa tự đóng finding |
| **L1 – Phân loại có hỗ trợ** | Kiểm source/target, nêu giả thuyết, biết thiếu bằng chứng | Filled triage worksheet | Cần reviewer phê duyệt |
| **L2 – Xác minh và sửa** | Tạo safe repro, tìm root cause, viết tests và patch | Retest bundle + diff + oracle | Review chéo trước closure |
| **L3 – Dẫn dắt và cải tiến** | Thiết kế coverage/gate, hướng dẫn đồng nghiệp, nhận ra pattern toàn hệ thống | Playbook, coaching, metrics | Vẫn tuân authorization và sign-off |

**Không đánh đồng cấp độ với số năm kinh nghiệm.** Một developer 10 năm có thể rất giỏi về business logic nhưng mới ở L1 với DAST; một junior có thể đạt L2 cho một nhóm CWE sau nhiều lab.

### 4.1. Ma trận kỹ năng đo được

| Kỹ năng | L0 | L1 | L2 | L3 |
| --- | --- | --- | --- | --- |
| Đọc Semgrep rule/snippet | Nhận biết file/line | Giải thích pattern | Phân tích caller/context | Đề xuất rule + kiểm FP |
| Đọc CodeQL data flow | Nhận nguồn/sink | Theo trace và model | Review missing guards/call sites | Xác minh query/coverage |
| Đọc ZAP evidence | Phân biệt URL/method | Đọc response/headers | Authenticated repro/oracle | Thiết kế context và safety |
| Triage FP/TP | Không tự đóng | Đưa bằng chứng sơ bộ | Quyết định có review | Dạy người khác phân loại |
| Root cause fix | Sửa lỗi mẫu | Tìm guard/data boundary | Patch invariant + tests | Phòng ngừa lặp toàn hệ thống |
| CI/CD gate | Hiểu pass/fail | Biết missing scans | Sửa adapter/report checks | Thiết kế policy có provenance |
| Giao tiếp rủi ro | Nêu triệu chứng | Nêu tác động có điều kiện | Viết RCA rõ ràng | Giải thích tradeoff/risk acceptance |

## 5. Vai trò và trách nhiệm trong chương trình đào tạo

Không dồn toàn bộ việc bảo mật cho AppSec; cũng không để developer tự duyệt finding của chính mình khi mức rủi ro yêu cầu review độc lập.

| Vai trò | Trách nhiệm đào tạo | Trách nhiệm trong issue thật |
| --- | --- | --- |
| **Developer** | Học source/runtime evidence và viết tests | Xác minh source context, sửa code, cung cấp repro/retest |
| **Security champion** | Hướng dẫn nhóm, office hours, template triage | Review sơ bộ, gọi AppSec cho ca khó |
| **AppSec** | Thiết kế lab/chuẩn FP, huấn luyện nguyên nhân gốc | Triage High-impact, phê duyệt phương pháp xác minh |
| **QA/SDET** | Dạy fixtures, oracle, positive/negative controls | Tạo regression matrix và kiểm artifact mới |
| **Platform/CI** | Dạy scan integrity/provenance/credential safety | Bảo đảm scheduler, scanner jobs, reports, gates |
| **Team lead/EM** | Dành thời lượng học, đánh giá năng lực không đếm alert | Bảo đảm owner/tiến độ và review |
| **Service/product owner** | Mô tả business invariants và risk context | Xác nhận policy, dữ liệu nhạy cảm, tác động |
| **Risk approver** | Giới thiệu quy trình ngoại lệ | Phê duyệt accepted risk với scope/expiry, không tự “fix” |

### 5.1. RACI tối giản cho finding quan trọng

| Hoạt động | Developer | Champion | AppSec | QA | Platform | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| Thu thập scanner evidence | R | C | C | C | R | I |
| Xác minh business logic | R | C | C | R | I | A |
| Root cause và patch | R | C | C | C | I | A |
| Regression tests | R | C | C | R | I | A |
| Kiểm scan integrity | C | I | C | C | R/A | I |
| Triage security impact | C | R | A | C | I | C |
| Chấp nhận rủi ro | C | C | C | I | I | A* |
| Đóng finding có kiểm | R | R | A* | C | C | I |

`R` = Responsible, `A` = Accountable, `C` = Consulted, `I` = Informed. Dấu `*` nhắc rằng quyền phê duyệt thật phụ thuộc chính sách tổ chức; không mặc định một người có quyền cho mọi mức severity.

## 6. Xác định chuẩn đầu vào và chia người học thành nhóm

Trước khi tổ chức workshop, thực hiện đánh giá **không gây áp lực thành tích**:

- Backend Spring developers: biết transaction/repository, cần bổ sung SAST trace, object authorization, CodeQL coverage.
- Frontend/mobile developers: biết UI/API flows, cần bổ sung trust boundaries, input validation vs output encoding và API negative tests.
- QA/SDET: biết test automation, cần hiểu auth oracle, CWE/root cause, safe DAST scope.
- Platform/SRE: biết pipeline, cần hiểu report integrity, fail-closed, secret scoping, scan stage/cleanup.
- Tech leads/champions: cần triage decision, risk communication và coaching.

### 6.1. Bài đánh giá đầu vào 30–45 phút (ví dụ)

Cho người học ba artifact giả:
1. Semgrep finding trên một dòng SQL string concatenation.
2. CodeQL trace từ request parameter đến query execution, với một guard đã có.
3. ZAP report HTTP 200 nhưng body là login HTML trên private API.

Yêu cầu:
- Nêu ít nhất ba facts có trong từng artifact.
- Ghi rõ một **giả thuyết**, không tự gọi confirmed.
- Xác định một phép kiểm an toàn hoặc evidence còn thiếu.
- Nêu nơi có thể xảy ra root cause.
- Viết một câu kết luận rõ **confidence/limitations**.

Chấm theo rubric thay vì yêu cầu nhớ lệnh CLI. Ai chưa đọc được report không nên bị giao quyền tự suppress High findings ngay.

## 7. Thiết kế chương trình như một vòng học–làm–xác minh–dạy lại

Một chu kỳ học hiệu quả gồm:

1. **Explain (20%)** – giải thích cơ chế SAST/DAST và một root-cause pattern.
2. **Observe (20%)** – đọc source snippets/HTTP trace/report thật đã được khử nhạy cảm.
3. **Practice (30%)** – tạo safe repro, so sánh patch nông và patch root-cause.
4. **Review (20%)** – người học trình bày bằng chứng, đồng nghiệp phản biện.
5. **Retain (10%)** – viết checklist/rule/regression test, chuyển thành practice của team.

Tỷ lệ là **gợi ý thiết kế workshop**, không phải tiêu chuẩn bắt buộc. Từng nhóm có thể điều chỉnh theo mức độ sẵn sàng và chính sách nội bộ.

### 7.1. Không nên chỉ dùng video hoặc slide

Học viên có thể nhớ rằng `CWE-89` là SQL injection nhưng vẫn chọn cách sửa “xóa dấu nháy đơn” thay vì parameterized query. Vì vậy, mọi module phải yêu cầu **artifact hành động được**: phân tích luồng input→query, patch, negative/positive test, reviewer rationale và evidence để đóng.

## 8. Bản đồ nội dung theo năng lực chứ không theo tên công cụ

| Năng lực cốt lõi | Semgrep | CodeQL | ZAP / API regression | Bài thực hành |
| --- | --- | --- | --- | --- |
| Nhận biết injection | Source pattern/data flow | Interprocedural flow | Quan sát phản hồi được phép | Đổi sang bound parameters |
| Object authorization | Raw repository/caller patterns | Call graph/guard paths | A→A1/A→B2 trên roles | Shared policy invariant |
| Output encoding/XSS | Unsafe template sinks | Source→HTML sink flows | Response/browser behavior | Context-sensitive encoding |
| Authentication/session | Unsafe token handling source | Config/flow clues | Identity healthchecks | Mất phiên giữa scan |
| Secrets | Hardcoded values/history context | Query/rule tùy setup | Không cố lấy secrets runtime | Rotation + secret store |
| Scanner integrity | Files/rules skipped | Extraction/query packs | Auth/routes/stages | Zero findings ≠ clean |
| CI/CD quality gate | Scan output + provenance | Database/SARIF health | Scan status + coverage | Fail closed on UNKNOWN |

Mục tiêu của bảng không phải yêu cầu **mọi công cụ tìm được mọi lỗi**. SAST và DAST có bề mặt quan sát khác nhau; các lỗi nghiệp vụ phức tạp thường cần **test oracle có người xác định policy**.

## 9. Năm mức bằng chứng cho một finding

Để đào tạo nhất quán, yêu cầu người học xác định tầng bằng chứng:

1. **Observation:** snippet, rule hit, request/response, message của scanner.
2. **Applicability:** code/path thực sự chạy trong target artifact? User/role có điều kiện như thế nào?
3. **Control failure:** kiểm quyền, validation hoặc encoding bị thiếu ở đường thực thi liên quan?
4. **Impact:** loại dữ liệu/tác động trong scope test và business context.
5. **Reproducibility/remediation:** safe test tái hiện; fix và regression làm nó không còn xảy ra.

Một mức cao không thể suy từ mức thấp hơn. `CodeQL trace` có thể chỉ ra đường đi nguy hiểm, nhưng nếu có auth guard có hiệu lực ở path đó, finding có thể là FP. `ZAP 200` không tự chứng minh BOLA nếu đó là login page hay public resource.

### 9.1. Mẫu câu giải thích finding

> “Scanner [tên/phiên bản] đã ghi [observation] trên [run + artifact + scope]. Giả thuyết là [control failure] dẫn tới [impact] khi [preconditions]. Bằng chứng hiện có xác nhận [facts]; chưa xác nhận [gaps]. Phép kiểm an toàn tiếp theo là [oracle/test]. Root cause dự kiến nằm ở [boundary/call sites], cần [owner] review.”

Developer phải tập trình bày **facts vs interpretation vs uncertainty**; điều này vừa cải thiện triage, vừa tránh tranh luận dựa trên màu severity.

## 10. Quy tắc lớp học: bằng chứng luôn gắn với phạm vi và thời gian

Trước khi thảo luận một alert, người học điền:

| Field | Câu hỏi cần trả lời | Ví dụ synthetic |
| --- | --- | --- |
| `source_commit` | Code revision nào? | `commit-demo-abc` |
| `image_digest` | Binary/runtime nào? | `sha256:training-image-01` |
| `scanner_name/version` | Công cụ nào? | `semgrep-demo`, `codeql-demo`, `zap-demo` |
| `config_digest` | Ruleset/query packs/DAST policy nào? | `rules-training-v2` |
| `run_id` | Lần chạy nào? | `LAB-SEC-001` |
| `scope` | Modules/files/routes/roles nào? | `orders-api / buyer-test` |
| `completion` | Tool hoàn tất thực hay lỗi? | `COMPLETE_VERIFIED` |
| `auth_evidence` | DAST đúng principal/tenant? | `buyer-a-test VALID` |
| `report_validity` | Parser và report đầy đủ? | `VALID` |
| `test_data` | Synthetic objects nào? | `A1/B2` |
| `limitations` | Chưa kiểm điều gì? | `async export not tested` |

**Không log raw bearer token, session cookie hoặc thông tin khách hàng.** Định danh test phải là nhãn được phép công bố, không trỏ tới bí mật trong kho thật.

## 11. Buổi học Semgrep: đi từ rule hit đến code path cần review

Semgrep hỗ trợ tìm các mẫu trong mã nguồn và có những chế độ phân tích flow tùy rule, cấu hình và sản phẩm. Với developer, kỹ năng quan trọng nhất không phải đọc thuộc rule ID mà là hiểu **điều kiện rule match** và **những điều rule không thể khẳng định**.

Một alert thường cung cấp:
- Rule ID và severity.
- File path, dòng, snippet hoặc đoạn code liên quan.
- Message, metadata/CWE nếu rule có.
- Trạng thái scanner/errors/skipped files.
- Ngữ cảnh source commit và ruleset.
- Đôi khi có trace/flow, tùy rule và mode.

### 11.1. Tình huống huấn luyện: truy vấn SQL ghép chuỗi

```java
// DEMO: đây là anti-pattern, không dùng trong production.
String sql = "SELECT id, owner_id FROM orders WHERE id = '" + id + "'";
return jdbcTemplate.queryForList(sql);
```

**Phân tích của người học:**

- `id` đến từ đâu? Nếu nhận input chưa đáng tin, nó là nguồn.
- `queryForList(sql)` là nơi thực thi lệnh SQL, một sink.
- Chuỗi SQL được ghép bằng input, thay vì bound parameter.
- Cần kiểm path có reachability, escaping/parameterization upstream và vai trò DB.
- Tác động có thể là đọc/sửa dữ liệu vượt phạm vi tùy DB quyền và input.
- Không cần gửi payload nguy hiểm tới server để thấy **thiết kế câu SQL** chưa an toàn.

**Bản vá nguyên nhân gốc** sử dụng parameterized query:

```java
// MINH HỌA: tên API/chữ ký cần kiểm theo project thực tế.
String sql = "SELECT id, owner_id FROM orders WHERE id = ?";
return jdbcTemplate.queryForList(sql, id);
```

Không thay bằng “lọc dấu nháy” hay regex loại ký tự. Bound parameters giúp tách cú pháp SQL khỏi dữ liệu đầu vào. Nếu điều kiện object authorization cũng thiếu, **sửa SQL injection không tự sửa BOLA**; cần test owner/tenant riêng.

### 11.2. Rule minh họa và giới hạn

```yaml
# Rule SEMGREP minh họa để review, chưa validate với tool.
rules:
  - id: training-review-string-concatenation-sql
    languages: [java]
    severity: WARNING
    message: "Review dynamic SQL: prefer bound parameters"
    patterns:
      - pattern: $SQL + $INPUT
      - pattern-inside: |
          class $C {
            ...
          }
```

Đây là **pattern heuristic** không được khẳng định bắt được mọi SQL injection; có thể không match code mẫu chính xác hoặc cảnh báo nơi không tạo query. Khi sử dụng thật phải kiểm version/schema, corpus examples, false positive và false negative trên fixtures. **Không coi số rule hit giảm về 0 là bằng chứng độc lập rằng injection đã hết.**

### 11.3. Bài tập Semgrep – ba câu hỏi

1. Rule đã match **cú pháp nào**, chứ không phải root cause nào?
2. Có cách nào đổi tên helper/literal làm rule không match nhưng nguy cơ vẫn còn?
3. Sau fix, bằng chứng nào chứng minh input được bind đúng và code path khác không còn nối SQL?

**Đáp án định hướng:** xem data flow thật, kiểm query builder/repository methods khác, unit test với values giả, scan files/rules đầy đủ và source review. SAST pattern có giới hạn; không viết “100% safe” chỉ từ kết quả ruleset.

## 12. Buổi học CodeQL: đọc trace và kiểm điều kiện giả định

CodeQL dùng database trích xuất từ mã nguồn và queries để suy ra quan hệ/source flows. Một finding có thể thể hiện đường từ **source** tới **sink**, qua nhiều methods.

### 12.1. Trace synthetic

```text
REQUEST:
  GET /api/orders/search?sort=<user-value>

SOURCE:
  OrdersController.search(sortParam)
       |
       v
  OrderSearchService.list(sortParam)
       |
       v
  SqlBuilder.append(" ORDER BY " + sortParam)
       |
       v
SINK:
  JdbcOperations.query(sql)

EXPECTED CONTROL:
  map sortParam to allowlisted column identifiers and safe direction
```

**Điểm học tập:** Không phải mọi phần của SQL đều bind được như value parameter. Với tên cột hoặc hướng sắp xếp, nên dùng **allowlist các lựa chọn được phép do server định nghĩa**, không nối bất kỳ chuỗi client tự gửi. Query builder/ORM vẫn phải được review cho từng trường hợp.

### 12.2. Cách trả lời một CodeQL finding

1. **Source:** input được kiểm soát bởi ai? Có thể là public, authenticated, trusted internal hay config?
2. **Path:** qua những methods nào; có transformation hoặc normalization?
3. **Sink:** loại hành vi nguy hiểm là SQL, command, path, template, redirect hay secret exposure?
4. **Guard:** có điều kiện validation/authorization/encoding không? Nó có **thực sự áp dụng trên path được report**?
5. **Coverage:** CodeQL đã build/extract đầy đủ modules/languages chưa?
6. **Applicability:** code có chạy trong target artifact/environment không?
7. **Verification:** một unit/integration test an toàn nào chứng minh giả thuyết?
8. **Root cause:** error xảy ra ở caller, service, utility hay sink adapter chung?

Không cần lập tức gọi “khai thác được”. Nếu trace cho thấy nguồn có thể được kiểm soát nhưng không có path đến runtime, kết luận có thể là **inconclusive hoặc not applicable với evidence**.

### 12.3. Các lý do CodeQL không còn alert nhưng root cause chưa sửa

- Database extraction thiếu module.
- Query suite hoặc pack version khác.
- Source file mới không nằm trong build capture.
- Code path chuyển sang dynamic dispatch framework chưa được model.
- Code thay tên helper khiến query thiếu source/sink model.
- Query thực thi nhưng report/SARIF parse lỗi.
- Finding ID đổi dù weakness chưa đổi.
- Report cũ gắn sai commit.

**Điều kiện đóng finding:** không chỉ “query không báo”, mà còn root-cause invariant, code review và regression evidence trên đúng artifact.

## 13. Buổi học ZAP: một HTTP response không phải toàn bộ sự thật

DAST nhìn hành vi ứng dụng chạy. Khi có ZAP report, developer cần hiểu:
- Target host/environment và scan context.
- Request method, URL/route template, headers có thể khử nhạy cảm.
- Response status, content type, length, body/schema/signatures.
- Alert confidence/risk và evidence.
- Có login/authentication flow hợp lệ không.
- Crawler đã `DISCOVERED` hay scanner thực sự `TESTED` method/role?
- Passive và active stages nào đã chạy theo policy?
- Errors, timeouts, constraints và report completeness.

### 13.1. Case: HTTP 200 nhưng scanner chỉ ở login page

```text
GET /api/orders/A1 HTTP/1.1
Host: staging.synthetic.example
Cookie: [REDACTED]

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<html><title>Sign in</title>...</html>
```

Nếu một parser chỉ nhìn 200 và ghi “authenticated access success”, dashboard **xanh giả**. Đây không phải evidence xác nhận kiểm thử private endpoint đã đạt.

**Sửa cách đo:** dùng healthcheck `GET /api/me` (nếu ứng dụng có) hoặc một trusted identity oracle được service owner phê duyệt, xác minh principal/role/tenant và **positive own-object operation**. Trước, giữa và sau DAST scan cần kiểm session continuity theo policy.

### 13.2. Case: 403 có thể là đúng hoặc sai

| Request trong synthetic test | Expected | Observed | Cần đọc như thế nào? |
| --- | --- | --- | --- |
| Buyer A→A1 | Allow | 200 đúng dữ liệu A1 | Positive control pass |
| Buyer A→B2 | Deny | 403 | Negative test có thể pass |
| Buyer A→A1 | Allow | 403 | Deny-all/CSRF/session issue; test không hợp lệ |
| Buyer A→B2 | Deny | 200 JSON B2 | Có dấu hiệu BOLA cần triage |
| Buyer A→A1 | Allow | 302 login | Auth coverage gap |
| Buyer A→A1 | Allow | 429 | Throttling/coverage gap, không phải policy deny |

Phải phân biệt **login validity**, **authorization decision** và **handler reachability**. ZAP alerts không thay thế business ownership oracle.

### 13.3. Một bài thực hành 15 phút

Học viên nhận bản log giả A→A1=200 JSON, A→B2=403, B→B2=200 JSON, nhưng ZAP report 0 alerts. Yêu cầu:
- Xác nhận có **bằng chứng negative authorization** ở những paths nào?
- Những paths chưa tested (export, GraphQL, history) phải ghi trạng thái gì?
- Chưa thể khẳng định điều gì về XSS/SQL injection chỉ từ kết quả BOLA?
- Có cần retest sau khi đổi feature flag hoặc route không?

**Đáp án:** các kiểm quyền đã đạt trên paths tested; các paths chưa kiểm là gap; không suy các weakness khác đã hết.

## 14. Triage workshop: phân biệt facts, giả thuyết và kết luận

Mỗi nhóm 3–4 người nhận ba report giả và phân vai:
- Developer trình bày source/runtime evidence.
- QA xác định positive/negative controls.
- Security champion phản biện giả thuyết/giới hạn.
- Reviewer ra verdict có conditions.

### 14.1. Worksheet bắt buộc

| Field | Câu hỏi | Cách điền mẫu |
| --- | --- | --- |
| Finding reference | Alert nào? Tool/run nào? | `SEM-123 / LAB-01` |
| Observed facts | Có dữ liệu gì xác thực? | Source nối SQL từ input |
| Hypothesis | Control nào có thể thiếu? | Không bound parameter |
| Preconditions | Input/role/state nào cần? | Search endpoint cho buyer |
| Scope/provenance | Đúng commit/image/rules? | Có/không/chưa biết |
| Safe validation | Cách test không gây tác động? | Unit test fake DB |
| Triage status | TP/FP/NA/INCONCLUSIVE? | `UNDER_REVIEW` |
| Root cause | Boundary nào sai? | SQL builder dùng chung |
| Fix | Chọn cách sửa nào? | Bound parameters + allowlist |
| Regression | Kiểm gì sau sửa? | Own/cross-tenant, sort fields |
| Limitations | Chưa kiểm gì? | Legacy reporting worker |
| Reviewer | Ai xác nhận? | Champion/AppSec theo policy |

**Không đưa “impact: critical” vào worksheet chỉ vì tool severity=High**. Nguy cơ thực phải dựa exposure, reachability, data, business context và controls. Severity là tín hiệu ưu tiên, không phải tự động kết luận.

### 14.2. Hai câu hỏi phản biện bắt buộc

- Nếu patch chỉ làm scanner không match, **nguyên nhân gốc có còn ở entrypoint khác không**?
- Nếu một negative test pass nhưng positive control fail, **phép kiểm có hợp lệ không**?

Người học phải trả lời bằng **bằng chứng có thể kiểm lại**, không phải suy luận chung chung.

## 15. Quy trình xác minh alert sai mà không vội đóng

False positive không có nghĩa “developer chưa nhìn thấy exploit” hoặc “bug khó tái hiện”. Một quy trình mẫu:

1. Ghi nguyên finding, scanner version, rule, source path, report/trace.
2. Xác nhận tool đã quét đúng code/target.
3. Đọc semantics của rule và giả thuyết.
4. Xác minh input/actor control và reachability.
5. Kiểm guard/sanitizer/parameterization thực trên đường source→sink.
6. Viết safe minimal repro hoặc test mô hình với synthetic data.
7. Ghi counterevidence bác bỏ giả thuyết của scanner.
8. Reviewer độc lập xác nhận nếu policy yêu cầu.
9. Ghi `FALSE_POSITIVE` với lý do, owner và link evidence.
10. Nếu cần suppression, scope nhỏ nhất và có expiry/review schedule.

### 15.1. Ví dụ phân biệt

**Case A – FP có căn cứ:** Rule pattern thấy input được nối vào một chuỗi giống SQL, nhưng chuỗi chỉ được dùng để xây tên file log đã escaped, không truyền tới SQL executor; code review và test chứng minh không có sink SQL.

**Case B – không đủ bằng chứng:** CodeQL trace có source/sink thật, developer thử một giá trị vô hại không thấy lỗi và đóng FP. Không thể bác bỏ cả một vulnerability class chỉ từ một request không gây lỗi.

**Case C – scan coverage gap:** ZAP không còn alert vì access token expired; đây không phải FP và không phải FIXED. Cần retest với auth đúng.

**Case D – not applicable:** Finding trong sample code không được build/deploy; build manifest đáng tin chứng minh phần code đó không nằm trong artifact đang đánh giá. Kết luận có phạm vi; nếu component được deploy sau này phải review lại.

## 16. “Sửa nguyên nhân gốc” là một kỹ năng thiết kế phần mềm

Một patch đúng không nhất thiết dài hơn patch nông. Nó xử lý **điều kiện khiến lỗi có thể lặp**, thay vì chỉ thay output của một phép thử.

| Weakness | Patch nông thường gặp | Root-cause repair được khuyến khích |
| --- | --- | --- |
| SQL injection | Strip một vài ký tự input | Bound parameters; allowlist identifiers |
| BOLA/IDOR | Check ID ở một controller | Service/data scoped policy mọi callers |
| Reflected XSS | Loại dấu `<` ở một field | Context-sensitive output encoding và safe templating |
| SSRF | Cấm một domain chuỗi | Allowlist destinations + DNS/IP validation + network egress |
| Hardcoded secret | Chuyển secret sang source file khác | Rotate/revoke + secret manager + least privilege |
| Exposed debug endpoint | Đổi URL/path | Disable/debug access control trong mọi environment |
| Weak auth session | Tăng timeout scanner | Sửa session/token/CSRF flow và validate identity |
| Vulnerable dependency | Suppress SCA/CodeQL alert | Update/mitigate theo applicability/reachability và kiểm regression |
| CI report integrity | Khi thiếu file thì tạo `[]` | Block on invalid/missing reports; provenance checks |
| Permissive CORS | Thêm client-side check | Cấu hình CORS theo origin policy; server-side authz riêng |

Các biện pháp gợi ý không thay threat modeling từng case. Ví dụ SSRF là lớp rủi ro phức tạp: một allowlist hostname không đủ nếu không kiểm DNS rebinding, redirects, private IP routes và egress restrictions. Học viên phải biết **giới hạn của pattern fix**.

### 16.1. Kiểm root cause theo ba chiều

- **Breadth:** tất cả entrypoints/call sites bị ảnh hưởng đã được xét chưa?
- **Depth:** invariant có enforce tại trust/data boundary hay chỉ UI/controller?
- **Persistence:** có regression và policy để lỗi không quay lại khi code thay đổi?

Một bản vá tốt phải có đủ ba chiều, không chỉ “alert biến mất”.

## 17. Case study xuyên suốt: BOLA trong orders API

Giả sử `OrderService.loadById(orderId)` trả mọi order không xét buyer/tenant. Developer thêm guard trong `GET /orders/{id}` khiến scanner REST GET sạch; `/orders/{id}/export` và GraphQL vẫn dùng raw service.

### 17.1. Sơ đồ hiện trạng

```mermaid
flowchart TD
    A["Buyer A"] --> B["GET /orders/B2"]
    B --> C["Controller GET owner guard"]
    C --> D["403: alert biến mất"]
    A --> E["GET /orders/B2/export"]
    E --> F["OrderService.loadById(id)"]
    A --> G["GraphQL order(id:B2)"]
    G --> F
    F --> H["Repository findById without tenant/owner"]
    H --> I["B2 có thể bị lộ"]
    D --> J["Kết luận sai: root cause fixed"]
```

### 17.2. Nhiệm vụ người học

1. Viết **root-cause statement** như một invariant có thể kiểm.
2. Liệt kê REST GET, export, GraphQL, history/async worker là entrypoints cần xem.
3. Đề xuất query/authorized service nhận **actor từ trusted context**, không từ client query/header.
4. Viết positive A→A1 và B→B2, negative A→B2 và B→A1.
5. Thêm same-tenant other-owner test nếu hệ thống hỗ trợ nhiều buyer/tenant.
6. Ghi rõ support/admin policies không mặc định giống buyer.
7. Nêu một case trong đó deny-all làm negative test pass giả.
8. Chọn regression tests và authenticated DAST checks phù hợp.
9. Đưa ra điều kiện `VERIFIED_REMEDIATED`.

### 17.3. Hướng sửa minh họa

```java
// PSEUDOCODE: không phải source code production.
Order readForBuyer(UUID id, Actor actor) {
    requireAuthenticatedBuyer(actor);
    return repository
        .findByIdAndTenantIdAndOwnerId(
            id, actor.tenantId(), actor.userId()
        )
        .orElseThrow(OrderNotFoundException::new);
}
```

Sau đó GET, export, GraphQL và các consumers áp dụng cùng policy hoặc một abstraction tương đương, với tests chứng minh mọi call site không bypass. Policy support/admin và async workers phải được thiết kế riêng. Đừng giả rằng `orElseThrow(NotFound)` tự bảo đảm non-disclosure nếu response/log side effects ở lớp khác vẫn lộ dữ liệu.

## 18. Case study: XXE/SSRF “chặn URL” nhưng parser vẫn cấu hình nguy hiểm

Một service nhận XML từ đối tác. Một rule cảnh báo việc XML parser có thể xử lý external entities. Developer thêm điều kiện “đầu vào không chứa chuỗi http”, cảnh báo pattern không còn match.

**Root cause có thể vẫn tồn tại** nếu XML parser cho phép external entity resolution hoặc truy cập external resources bằng cơ chế khác. Hướng sửa đúng gồm:
- Cấu hình parser an toàn theo thư viện/version và tắt external entities/DTDs khi không cần.
- Không dùng string matching trên XML input để thay parser configuration.
- Giới hạn network egress và resource budgets.
- Viết tests synthetic đảm bảo parser không tự truy xuất external resources trong lab cô lập.
- Nếu cần DTD theo nghiệp vụ, thiết kế allowed resolution policy rõ ràng với owner thay vì bật full resolution.

Trong lớp học, không yêu cầu gửi payload truy xuất metadata/cloud services. Sử dụng **safe fixture** và parser mock/isolated tests là đủ để kiểm cách ra quyết định.

### 18.1. So sánh “rule silent” và “control enforced”

- Rule silent: scanner chưa phát ra alert ở code hiện tại.
- Control enforced: parser runtime theo version/config đã được kiểm không thực hiện hành vi ngoài policy.
- Verified remediation: source/config review, test oracle và đúng artifact.

## 19. Case study: bí mật hardcoded được “ẩn” nhưng chưa revoke

Một alert về API key xuất hiện trong repository. Developer chuyển key sang environment variable và xóa literal khỏi file. Semgrep hoặc secret scan không còn finding.

Điểm mà chương trình đào tạo phải nhấn mạnh:
1. Secret đã xuất hiện trong source history/build artifact/log có thể vẫn bị lộ.
2. **Rotate/revoke** key cũ là hành động remediation cần thiết, không chỉ xóa dòng.
3. Đưa secret vào secret manager hoặc CI protected secret store với least privilege.
4. Kiểm tránh expose qua build args, logs, crash reports, generated configs.
5. Xác minh application dùng key mới và key cũ không còn hiệu lực, theo quyền của owner.
6. Ghi retention/remediation evidence không chứa secret value.
7. Có thể cần xử lý repository history theo policy tổ chức, nhưng đừng rewrite history tùy tiện làm gián đoạn audit.

**Root cause statement:** credential lifecycle và secret distribution chưa có controls thích hợp. Patch “thay literal bằng biến môi trường” chỉ là một phần của phương án.

## 20. Lộ trình 30–60–90 ngày: từ bật scanner tới đội ngũ biết xử lý

Lộ trình dưới đây là **phương án tham khảo**, không phải cam kết mọi tổ chức đạt một mốc năng lực giống nhau. Với nhóm chưa có CI bảo mật, các giai đoạn có thể cần dài hơn; với nhóm đã có security champions, có thể tăng độ khó.

| Giai đoạn | Trọng tâm | Hành động kỹ thuật | Năng lực cần chứng minh | Tiêu chí chuyển giai đoạn |
| --- | --- | --- | --- | --- |
| **Ngày 1–15** | Khảo sát, định nghĩa | Inventory repos/services, risk tier, scanner baseline, test accounts | Đọc report và provenance | Chứng minh scanner thật sự kiểm đúng scope |
| **Ngày 16–30** | Học nền và triage | Semgrep/CodeQL/ZAP examples, FP lab, owners | L1 trên ba bài mô phỏng | Triage worksheet đầy đủ, không đóng ẩu |
| **Ngày 31–45** | Root-cause practice | SQLi/BOLA/session examples, pair-fix, test oracle | L2 trên một weakness class | Patch + positive/negative regression |
| **Ngày 46–60** | Áp dụng trong PR/CI | Gắn triage record, check scan integrity, coach reviews | Tự xử lý issue thường gặp | Không có required scan missing được pass giả |
| **Ngày 61–75** | Mở rộng service và role | Multi-entrypoint retest, CodeQL build coverage, ZAP authenticated routes | L2 trên phạm vi service thật có quyền | Evidence review đạt chuẩn |
| **Ngày 76–90** | Vận hành và huấn luyện chéo | Champion office hours, dashboards, RCA retro | Có L3 hỗ trợ, duy trì thói quen | Đo remediation quality, cải tiến SOP |

**Không đặt “bật ZAP active scan production” làm điều kiện hoàn thành giai đoạn.** Mục tiêu là workflow được chứng minh trên staging được cấp phép, đúng scope/rate budget.

### 20.1. Một dự án pilot nên nhỏ nhưng đủ đại diện

Chọn một service:
- Có owner và kiến trúc tương đối rõ.
- Có thể deploy staging với synthetic data.
- Có ít nhất một flow authenticated, một public route.
- Có regression tests có thể sửa.
- Có một vài real classes of findings để tập triage (hoặc safe synthetic fixtures).
- Không có transaction/payment thật trong scope active DAST.
- Có pipeline/tracing cơ bản để xác minh scanner reachability.

Đừng chọn service nhạy cảm nhất, có rủi ro vận hành lớn nhất làm nơi thử nghiệm scanner đầu tiên. Cũng đừng chọn demo toy đến mức không có nhiều entrypoints, auth và ownership; như vậy không đại diện bài toán root cause thực.

## 21. Lịch học mẫu tám tuần cho đội phát triển

Một chương trình tập trung có thể gồm **8 buổi chính**, mỗi buổi 90–120 phút và bài làm theo nhóm trong khoảng 1–2 giờ. Đây là thời lượng gợi ý, không phải SLA.

| Tuần | Chủ đề | Bài làm bắt buộc | Kết quả người học nộp |
| --- | --- | --- | --- |
| 1 | SAST/DAST + threat/trust boundaries | Vẽ data flow orders-api | Sơ đồ nguồn, sink, guards |
| 2 | Đọc Semgrep finding | SQL concatenation và một FP | Finding facts + patch + tests |
| 3 | Đọc CodeQL trace | Source→sink / missing module | Trace + applicability/coverage |
| 4 | Đọc ZAP + session | Login HTML 200, A→B2 / negative oracle | Auth/coverage worksheet |
| 5 | RCA và sửa nguyên nhân gốc | Guard cục bộ vs shared authorized service | Root-cause statement + code proposal |
| 6 | Regression và retest | Actor×object×entrypoint matrix | Test plan + expected outcomes |
| 7 | CI/CD gate và policy | Scanner timeout, report invalid, false-clean | Gate decision + reasons |
| 8 | Capstone + peer review | Full case từ finding đến closure | Evidence bundle + chấm rubric |

Giữa các buổi nên có:
- 30 phút **security champion office hours** giải đáp findings thật đã redaction.
- 15 phút **trình bày root-cause insight** trong team sync.
- 1–2 pair reviews ở PR có risk thực hoặc simulation.
- Kết luận kiến thức bằng **thao tác quan sát được**, không chỉ trắc nghiệm.

### 21.1. Cách dùng một nhóm có chênh lệch kinh nghiệm

- L0/L1 học cùng L2/L3 trong pair lab, nhưng người mới phải tự nói được facts trước khi expert giải thích.
- Không để expert cầm bàn phím làm toàn bộ; dành vòng *teach-back* 3–5 phút.
- Học viên có quyền nói “chưa đủ evidence” thay vì đoán.
- Người hướng dẫn đánh giá logic và giới hạn hơn là tốc độ hoàn thành.
- Những yếu điểm chung được biến thành checklist/rule ở tuần sau.

## 22. Phiên triage tiêu chuẩn: 30 phút cho một finding

Một ca triage tốt có thể theo cấu trúc:

| Phút | Hoạt động | Kết quả |
| --- | --- | --- |
| 0–5 | Gắn finding với run/artifact/policy/scope | Provenance check |
| 5–10 | Developer giải thích source/HTTP observation | Facts và hypothesis |
| 10–15 | QA/champion hỏi preconditions + safe oracle | Validation plan |
| 15–20 | Xem call sites, boundary, root-cause candidates | Causal graph |
| 20–25 | Đề xuất patch và test coverage | Fix strategy |
| 25–30 | Kết luận trạng thái, owner, deadline/evidence | Decision record |

Nếu finding cần source build, product policy hoặc runtime mới đủ phân loại, **dừng ở INCONCLUSIVE và giao next evidence owner**. Đừng kéo thêm 2 giờ không có data rồi tự suy ra FP.

### 22.1. Mẫu cuộc hội thoại review

Developer:
> “Semgrep thấy chuỗi SQL ghép biến ở `OrderSearchService`. Tôi xác minh `sortParam` đến từ request nhưng chưa biết đã có allowlist upstream hay chưa. Root cause có thể nằm ở SQL builder. Tôi đề xuất trace tới builder call sites, viết test cho lựa chọn sort giả, rồi đổi sang mapping server-side.”

Champion:
> “Tốt. Hãy kiểm CodeQL flow, xác nhận những modules đã được extraction. Phép test không cần payload nguy hiểm; ta chỉ cần chứng minh user input không được chèn thẳng thành SQL identifier. Sau fix, regression phải kiểm các sort values hợp lệ vẫn hoạt động.”

Reviewer:
> “Trạng thái hiện tại là UNDER_REVIEW, không phải FP. Owner xác minh policy và gửi patch/test trước khi đóng.”

Đây là **mẫu hội thoại huấn luyện**, không phải transcript thật.

## 23. Capstone: từ ba scanner artifacts đến một root-cause record

Người học nhận một **gói bằng chứng tổng hợp**:
- Semgrep: one warning on raw `findById(id)` in a controller.
- CodeQL: trace nhiều call sites qua `OrderService.loadById(id)`.
- ZAP: 0 alerts trên GET sau patch, nhưng authenticated coverage cho export/GraphQL chưa có.
- Synthetic ownership policy: buyer A chỉ đọc A1, buyer B chỉ đọc B2.
- Source diff: guard thêm ở GET controller; service unchanged.
- CI log: CodeQL database thiếu module export trong một lần scan.

**Không cần gửi request thật**. Người học phải lập:
1. Danh sách facts vs hypotheses vs missing facts.
2. Một root-cause statement có thể falsify.
3. Bảng tất cả entrypoints/call sites.
4. Một regression matrix buyer/tenant/object.
5. Một fix strategy ở shared service/repository.
6. Một danh sách scan execution/provenance gaps.
7. Quyết định status root cause (`FIXED_UNVERIFIED` hoặc `OPEN`).
8. Điều kiện retest để chuyển `VERIFIED_REMEDIATED`.
9. Một comment PR ngắn không gây hiểu lầm cho release owner.
10. Một cải tiến phòng ngừa: source rule, architecture test hoặc review checklist.

### 23.1. Rubric chấm capstone 100 điểm

| Tiêu chí | Điểm tối đa | Hành vi đạt |
| --- | ---: | --- |
| Đọc evidence và provenance | 15 | Nêu scanner scope, commit/image, report validity |
| Xác định root cause chính xác | 20 | Không dừng ở GET controller |
| Safe validation + test oracle | 15 | Positive/negative rõ actor/object/tenant |
| Patch ở đúng boundary | 20 | Service/query policy, không bypass callers |
| Regression breadth/depth | 15 | Export, GraphQL, history, async considerations |
| Triage và risk communication | 10 | Kết luận có giới hạn và owner |
| Safety và privacy | 5 | Không lộ secret/PII, không active ngoài scope |

**Ngưỡng gợi ý:** 80/100 để hoàn thành L2 cho ca này, nhưng bắt buộc **không thất bại ở safety** và **không đóng FP/FIXED khi không có evidence**. Một người đạt 95 điểm kỹ thuật nhưng dùng production credentials trong bài thực hành **không đạt**, phải học lại nguyên tắc an toàn.

### 23.2. Phân biệt phản hồi “đúng” và “thực chất”

- “Có thêm if/else” không đủ.
- “Kết quả scanner sạch” không đủ.
- “Có unit test” không đủ nếu test chỉ kiểm một controller.
- “Khó khai thác vì UUID khó đoán” không thay authorization.
- “Đã đổi URL v2” không giải quyết shared service.
- “Có e2e test nhưng account admin” không xác minh buyer object policy.
- “Có report nhưng image digest không khớp” không chứng minh patch.
- “Không có evidence nên ghi INCONCLUSIVE” **là câu trả lời đúng** khi chứng cứ thực sự thiếu.

## 24. Đào tạo qua pull request: checklist review bảo mật ngắn gọn

Một PR chứa fix finding nên có:
- **Finding/root cause ID** để người review tìm lịch sử.
- **Root-cause statement** nêu control failure.
- **Threat/impact assumptions** và data flow.
- **Patch summary** chỉ đúng boundary, không chỉ đổi signature/route.
- **Tests** gồm positive/negative cases, cả other-role/tenant khi liên quan.
- **Scanner result links** với run/commit/config và scan completeness.
- **Remaining gaps** ở affected entrypoints.
- **Reviewer ownership** cho security và functional correctness.
- **Rollback/feature flag considerations** nếu có.

### 24.1. Mẫu mô tả PR

```markdown
## Bằng chứng lỗ hổng
- Root cause: RC-ORD-001
- Scanner evidence: SEM-001 / CQL-002 / ZAP-run-003
- Source commit: demo-fix-commit
- Scope/rules version: approved-training-v2

## Nguyên nhân và cách sửa
- Trước: OrderService.loadById không nhận actor/tenant.
- Sau: scoped read qua AuthorizedOrderService cho buyer-read.
- Không chỉ sửa: GET controller; export/GraphQL cũng được cập nhật.

## Bài kiểm chứng
- Positive: buyer A đọc A1 thành công.
- Negative: buyer A không đọc B2, buyer B không đọc A1.
- Entrypoints: REST GET, export, GraphQL, history.
- Report/code review: đang chờ reviewer xác nhận.

## Giới hạn
- Async export worker chưa retest; trạng thái FIXED_UNVERIFIED.
- Không dùng report 0 alerts làm bằng chứng kết luận.
```

Đây là **template**. Trong PR thật không đưa sample tokens, PII hoặc raw HTTP. Không giả `reviewer approved` khi chưa có review.

## 25. Mẫu finding record và quy trình handoff giữa nhóm

Hãy dùng cấu trúc đủ để đối chiếu qua scanner IDs và vòng sửa:

```yaml
# Internal training record, NOT vendor-native YAML.
finding:
  finding_id: "TRIAGE-ORD-017"
  root_cause_id: "RC-ORD-001"
  service: "synthetic-orders-api"
  weakness: "object authorization inconsistency"

  observed:
    scanner: "ZAP + authorized API regression"
    run_id: "LAB-ZAP-003"
    operation: "GET /api/orders/{id}"
    expected: "cross-tenant deny"
    actual: "synthetic other-order data visible"
    evidence_ref: "redacted-lab-artifact"

  applicability:
    commit: "source-demo-v1"
    image_digest: "sha256:synthetic-v1"
    user_role: "buyer-test"
    tenant_fixture: "tenant-a"
    auth_health: "VALID"
    required_scope_complete: false

  triage:
    state: "CONFIRMED"
    confidence: "reviewed"
    impact: "synthetic-order-privacy"
    owner: "orders-team"
    reviewer: "security-champion"
    limitations: ["export-and-graphql-not-yet-tested"]

  remediation:
    candidate_fix_commit: "fix-order-authz-v2"
    proposed_root_cause_fix: "shared-actor-tenant-policy"
    regression_status: "PENDING"
    closure_status: "FIXED_UNVERIFIED"

  required_before_closure:
    - "source-boundary-review"
    - "full-affected-path-inventory"
    - "own-and-other-object-tests"
    - "right-image-digest"
    - "complete-reports-and-scan-auth"
    - "approved-reviewer-signoff"
```

**Đây là dữ liệu giả**, không có scanner nào chạy. Một team có thể đưa schema tương đương vào issue tracker/PR template; không cần tạo một hệ thống mới nếu workflow hiện tại lưu được bằng chứng và trạng thái.

### 25.1. Tách “owner sửa code” và “owner quyết định rủi ro”

Developer chịu trách nhiệm đưa patch và tests, nhưng `ACCEPTED_RISK` có thể cần product/security/risk owner theo phân quyền. Nếu cùng người vừa tạo code yếu, vừa đóng finding thành FP, vừa chấp nhận rủi ro mà không có audit, hệ thống dễ gặp conflict of interest.

## 26. Xử lý học viên còn e ngại: chính sách không “đổ lỗi” vào người báo

Muốn developer dám triage, chương trình phải giảm hình phạt xã hội cho việc nói “không biết”:
- Không chấm hiệu quả cá nhân bằng raw alert count.
- Không công khai tên cá nhân với mọi finding từ scanner.
- Cho phép yêu cầu AppSec hỗ trợ khi phải đọc data flow phức tạp.
- Giữ môi trường học tách production và không yêu cầu tự khai thác ngoài quyền.
- Khuyến khích nêu assumptions, uncertainties, limitations.
- Khen hành vi báo root cause còn tồn tại dù scanner đã báo sạch.
- Xem false positive có bằng chứng là **phân tích tốt**, không phải “lờ đi bảo mật”.
- Xem reviewer phát hiện incomplete scan là **chất lượng gate**, không phải cản trở delivery.
- Tập trung sửa thiết kế/quy trình, không săn ai đã viết dòng code.

### 26.1. Phản hồi có cấu trúc

Một comment hữu ích có ba phần:
1. **Evidence:** “Trace cho thấy user-provided id đến unscoped repository lookup.”
2. **Risk hypothesis:** “Có thể đọc order ngoài quyền nếu call site này không có actor check.”
3. **Next action:** “Hãy kiểm positive/negative ownership fixtures trên export/GraphQL, rồi đưa guard vào shared service.”

Tránh comment: “Security bad, please fix”, vì không giúp developer tìm control cần sửa.

## 27. Đào tạo theo vai trò và không gian làm việc

### 27.1. Backend developers

Ưu tiên:
- SQLi/command injection bằng source→sink analysis.
- BOLA/BFLA và authorization ở service/repository.
- Spring Security context và method/object policies.
- Async workers, shared utilities, caches.
- Unit/integration tests cho side effects và denial.
- Đọc CodeQL extraction/build issues.

**Đầu ra:** một PR có root-cause statement + patch + multi-entrypoint tests.

### 27.2. Frontend/mobile developers

Ưu tiên:
- Client input validation không thay server validation.
- Output encoding theo HTML/JS/URL context, DOM sinks.
- Auth/session/cookie/CSRF, CORS vs authorization.
- UI permission flags không chứng minh backend authz.
- API request evidence đã redaction.
- Xây positive/negative E2E cases không tạo real transactions.

**Đầu ra:** một flow diagram có các trust boundaries và một regression scenario có role/tenant.

### 27.3. QA/SDET

Ưu tiên:
- Synthetic fixtures và data ownership.
- Positive/negative tests và property-based security invariants.
- DAST authentication healthcheck và API method coverage.
- Không chấm pass từ status code đơn độc.
- Report integrity, timeouts và fail-closed behavior.
- Test reproducibility và cleanup.

**Đầu ra:** một regression matrix actor×object×entrypoint và evidence report.

### 27.4. Platform/CI engineers

Ưu tiên:
- Scanner job orchestration và permissions.
- Build/source/image provenance.
- Semgrep skip/errors, CodeQL extraction/query stages, ZAP auth/stages.
- Report validation, SARIF/JSON adapter, deduplication.
- CI gate chỉ dựa trusted evidence.
- Retry budgets, scanner stop/cleanup, egress restrictions.

**Đầu ra:** một runbook cho `SCAN_INCOMPLETE` và một bảng SLI có mẫu số từ scheduled obligations.

### 27.5. Security champions/AppSec

Ưu tiên:
- Causal triage và reviewer calibration.
- Exploit preconditions, impact, priority và CVSS context.
- FP/NA/duplicate/accepted risk distinctions.
- Safe reproduction techniques.
- Root-cause prevention patterns.
- Coaching/cohort metrics và cập nhật playbook.

**Đầu ra:** một session review ghi rõ quyết định từng finding, evidence và lessons learned.

## 28. Chuyển kết quả workshop thành practice lâu dài

Sau mỗi workshop, đừng chỉ cất slide:
- Tạo hoặc cập nhật **PR template** root-cause fields.
- Thêm **test fixtures** cho lớp lỗi lặp lại.
- Cập nhật **secure coding guide** và architecture constraints.
- Sửa **scanner rule/query/config** chỉ khi đã hiểu FP/coverage.
- Ghi **DAST auth/route inventory** do service owner đồng ý.
- Nâng cấp **CI gates** để báo unknown/partial thay vì 0 findings.
- Tạo **office hours** và security champions rotation.
- Dành thời gian **retro RCA** sau các lỗi vượt qua scanner.
- Thêm **new-hire onboarding** với một lab triage bắt buộc.
- Kiểm lại hàng quý xem playbook còn phù hợp app/scanner versions.

### 28.1. Một chu trình cải tiến

```mermaid
flowchart LR
    A["Finding trong PR/staging"] --> B["Developer triage"]
    B --> C["Root-cause review"]
    C --> D["Patch + regression"]
    D --> E["Full evidence retest"]
    E --> F["Review closure"]
    F --> G["Update checklist/rules/lab"]
    G --> H["Onboard + coach team"]
    H --> A
```

## 29. Đánh giá hiệu quả đào tạo: đo năng lực, không đo màu dashboard

Tập metric nên gồm ba lớp:

**Năng lực người học**
- Tỷ lệ người học đạt L1/L2 qua rubric.
- Chất lượng root-cause statements.
- Tỷ lệ lab có đủ positive/negative controls.
- Tỷ lệ học viên nêu đúng một coverage gap.
- Chất lượng peer review và teach-back.
- Khả năng tự giải thích giới hạn công cụ.

**Vận hành remediation**
- Thời gian từ finding đến triage có evidence.
- Tỷ lệ confirmed root causes có remediation owner.
- Tỷ lệ patch có regression tests theo affected paths.
- Tỷ lệ `FIXED_UNVERIFIED` kéo dài quá chính sách.
- Tỷ lệ reopened findings và nguyên nhân lặp.
- Chất lượng risk acceptance và suppression review.

**Độ tin cậy scanner/gate**
- Required scan obligations thật sự hoàn tất đúng hạn.
- CodeQL source coverage và Semgrep skipped files.
- ZAP authenticated operation coverage.
- Report parse/target mismatch, timeout/retry.
- Missing/unknown events.
- Tỷ lệ release có scan của đúng artifact.

### 29.1. Các tỷ lệ và mẫu số phải rõ ràng

Ví dụ:

\[
\mathrm{EvidenceCompleteTriageRate}
=\frac{\#\{\text{findings triaged with required evidence}\}}
{\#\{\text{eligible findings triaged}\}}\times 100\%.
\]

\[
\mathrm{VerifiedRemediationRate}
=\frac{\#\{\text{confirmed root causes verified remediated}\}}
{\#\{\text{confirmed root causes due for remediation}\}}\times100\%.
\]

\[
\mathrm{RegressionCoverageRate}
=\frac{\#\{\text{required actor-object-entrypoint cases tested}\}}
{\#\{\text{required cases in approved test plan}\}}\times100\%.
\]

Nếu mẫu số bằng 0, hiển thị **N/A**, không tự gán 100%. Tách `accepted risk`, `false positive`, `duplicate`, `not applicable` và `retest incomplete` thành các nhóm riêng để tránh làm đẹp remediation rate.

### 29.2. Tình huống đo sai

Đội A đóng 100 alerts trong tuần nhờ suppress rules; đội B đóng 10 root causes với patch + full tests. Nếu chỉ xếp hạng số alert đóng, đội A “thắng” dù đội B có thể tạo giảm rủi ro thực.

Tương tự, “100% scanner success” dựa trên exit code 0 có thể che DAST chỉ nhìn login hoặc CodeQL database thiếu source. **Metric phải có provenance và coverage evidence**.

## 30. Lab offline: mô hình kiểm tra bằng chứng remediation

Đây là **bài tập cho người học**, không phải một scanner và không phải release gate production. Một hàm Python chỉ nhận những hồ sơ bằng chứng giả đã có và phân loại chúng. Mục tiêu đào tạo:

- Một bản vá được đề xuất **không tự là bản vá đã xác minh**.
- Một report thiếu coverage, sai artifact hoặc mất login không được đóng finding.
- Một cảnh báo biến mất không được dùng làm điều kiện quyết định.
- Một observation chứng minh weakness vẫn tồn tại phải được giữ lại dù scanner đang lỗi.
- Bản vá có đủ data but reviewer chưa duyệt vẫn chưa được đóng.
- Mọi lý do thiếu bằng chứng được liệt kê, không chỉ một headline status.

### 30.1. Bộ dữ liệu giả

Service `orders-api` có bốn entrypoints bắt buộc:
- `REST_GET`
- `REST_EXPORT`
- `GRAPHQL`
- `HISTORY`

Trong lab, `buyer-a` chỉ có quyền đọc `A1`, `buyer-b` chỉ có quyền đọc `B2`; mọi test đều dùng **synthetic data**. Biến `auth_valid` chỉ được giả định từ một oracle hợp lệ; trong hệ thống thật nó phải được tính từ identity/positive control, không do PR tự khai.

### 30.2. Mã mẫu hoàn chỉnh

Đặt đoạn sau thành `training_remediation.py` trong thư mục lab riêng **nếu người học muốn chạy**:

```python
# training_remediation.py
# Python >= 3.10, standard library only.
# Pure functions, no scanner, network, filesystem or production APIs.
from dataclasses import dataclass, replace


REQUIRED_PATHS = frozenset({
    "REST_GET",
    "REST_EXPORT",
    "GRAPHQL",
    "HISTORY",
})


@dataclass(frozen=True)
class Evidence:
    root_cause_id: str
    run_id: str
    expected_artifact: str
    observed_artifact: str
    scanner_completed: bool
    report_valid: bool
    required_paths: frozenset[str]
    tested_paths: frozenset[str]
    auth_required: bool
    auth_valid: bool
    positive_oracle_passed: bool
    negative_oracle_passed: bool
    root_cause_fixed: bool
    root_cause_still_observed: bool
    reviewer_approved: bool
    alert_disappeared: bool


@dataclass(frozen=True)
class Decision:
    status: str
    reasons: tuple[str, ...]


def example(**changes) -> Evidence:
    """A fully reviewed synthetic baseline; override one field for faults."""
    base = Evidence(
        root_cause_id="RC-ORD-001",
        run_id="TRAINING-RUN-001",
        expected_artifact="sha256:demo-image-A",
        observed_artifact="sha256:demo-image-A",
        scanner_completed=True,
        report_valid=True,
        required_paths=REQUIRED_PATHS,
        tested_paths=REQUIRED_PATHS,
        auth_required=True,
        auth_valid=True,
        positive_oracle_passed=True,
        negative_oracle_passed=True,
        root_cause_fixed=True,
        root_cause_still_observed=False,
        reviewer_approved=True,
        alert_disappeared=True,
    )
    return replace(base, **changes)


def decide(e: Evidence) -> Decision:
    """Fail closed when evidence of a required control is missing."""
    reasons: list[str] = []

    if not e.root_cause_id.strip() or not e.run_id.strip():
        reasons.append("INVALID_ID")

    if (
        not e.expected_artifact
        or not e.observed_artifact
        or e.expected_artifact != e.observed_artifact
    ):
        reasons.append("TARGET_MISMATCH")

    if e.scanner_completed is not True:
        reasons.append("SCAN_INCOMPLETE")

    if e.report_valid is not True:
        reasons.append("REPORT_INVALID")

    if (
        not e.required_paths
        or not e.required_paths.issubset(e.tested_paths)
    ):
        reasons.append("COVERAGE_GAP")

    if e.auth_required and e.auth_valid is not True:
        reasons.append("AUTH_GAP")

    if e.positive_oracle_passed is not True:
        reasons.append("POSITIVE_ORACLE_FAILED")

    if e.negative_oracle_passed is not True:
        reasons.append("NEGATIVE_ORACLE_FAILED")

    if e.root_cause_still_observed:
        reasons.append("ROOT_CAUSE_STILL_PRESENT")

    if e.root_cause_fixed is not True:
        reasons.append("FIX_NOT_PRESENT")

    if e.reviewer_approved is not True:
        reasons.append("REVIEW_PENDING")

    # IMPORTANT: e.alert_disappeared is intentionally not used.
    if "ROOT_CAUSE_STILL_PRESENT" in reasons:
        status = "OPEN_ROOT_CAUSE"
    elif "INVALID_ID" in reasons:
        status = "INVALID_EVIDENCE"
    elif any(code in reasons for code in (
        "TARGET_MISMATCH",
        "SCAN_INCOMPLETE",
        "REPORT_INVALID",
        "COVERAGE_GAP",
        "AUTH_GAP",
        "POSITIVE_ORACLE_FAILED",
        "NEGATIVE_ORACLE_FAILED",
    )):
        status = "RETEST_INCOMPLETE"
    elif "FIX_NOT_PRESENT" in reasons:
        status = "OPEN_NEEDS_FIX"
    elif "REVIEW_PENDING" in reasons:
        status = "FIXED_UNVERIFIED"
    else:
        status = "VERIFIED_REMEDIATED"

    return Decision(status, tuple(reasons))
```

### 30.3. Cách đọc status từ mô hình

| Dữ kiện | Kết quả kỳ vọng | Ý nghĩa |
| --- | --- | --- |
| Baseline đủ evidence | `VERIFIED_REMEDIATED` | Có thể đóng theo policy lab |
| Alert 0, root cause vẫn observed | `OPEN_ROOT_CAUSE` | Không cho scanner silence che lỗi |
| Scanner timeout, alert 0 | `RETEST_INCOMPLETE` | Cần scan hợp lệ mới |
| Chỉ GET tested | `RETEST_INCOMPLETE` | Export/GraphQL/history chưa đủ |
| Auth expired | `RETEST_INCOMPLETE` | DAST test chưa có giá trị |
| Khác image digest | `RETEST_INCOMPLETE` | Retest không thuộc bản vá |
| Positive control fail | `RETEST_INCOMPLETE` | Deny-all có thể gây “pass giả” |
| Patch chưa có | `OPEN_NEEDS_FIX` | Chưa xử lý |
| Reviewer chưa duyệt | `FIXED_UNVERIFIED` | Cần review |
| Still observed + parser lỗi | `OPEN_ROOT_CAUSE` và lý do parser | Giữ cả hai vấn đề |

**Chú ý:** Mô hình chỉ chứng minh *decision logic với các boolean được cung cấp*. Không có bằng chứng các boolean do trusted scanner hay test harness sinh ra. Để dùng trong CI thật phải thay model bằng provenance verification, schema validation, scanner adapters, owner approvals và policy riêng.

## 31. Lab offline: unit tests cho các phép phân loại khó

Đặt đoạn sau thành `test_training_remediation.py` cạnh tệp trên **nếu người học tự thực hành**:

```python
# test_training_remediation.py
import unittest

from training_remediation import (
    REQUIRED_PATHS, example, decide,
)


class TrainingDecisionTests(unittest.TestCase):
    def test_01_complete_evidence_can_close(self):
        self.assertEqual(
            decide(example()).status,
            "VERIFIED_REMEDIATED",
        )

    def test_02_alert_zero_does_not_hide_root_cause(self):
        result = decide(example(
            alert_disappeared=True,
            root_cause_still_observed=True,
        ))
        self.assertEqual(result.status, "OPEN_ROOT_CAUSE")
        self.assertIn("ROOT_CAUSE_STILL_PRESENT", result.reasons)

    def test_03_alert_still_present_does_not_alone_invalidate_fix(self):
        self.assertEqual(
            decide(example(alert_disappeared=False)).status,
            "VERIFIED_REMEDIATED",
        )

    def test_04_scan_incomplete_is_not_verified(self):
        result = decide(example(scanner_completed=False))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        self.assertIn("SCAN_INCOMPLETE", result.reasons)

    def test_05_report_invalid_is_not_zero_findings(self):
        result = decide(example(report_valid=False))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        self.assertIn("REPORT_INVALID", result.reasons)

    def test_06_only_get_tested_is_incomplete(self):
        result = decide(example(
            tested_paths=frozenset({"REST_GET"}),
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        self.assertIn("COVERAGE_GAP", result.reasons)

    def test_07_empty_required_scope_not_auto_pass(self):
        result = decide(example(
            required_paths=frozenset(),
            tested_paths=frozenset(),
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_08_extra_tested_paths_do_not_reduce_coverage(self):
        result = decide(example(
            tested_paths=REQUIRED_PATHS | {"EXTRA_PATH"},
        ))
        self.assertEqual(result.status, "VERIFIED_REMEDIATED")

    def test_09_auth_expired_blocks_authenticated_retest(self):
        result = decide(example(auth_valid=False))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        self.assertIn("AUTH_GAP", result.reasons)

    def test_10_positive_control_failed_rejects_deny_all(self):
        result = decide(example(positive_oracle_passed=False))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_11_negative_control_failed_is_not_remediated(self):
        result = decide(example(negative_oracle_passed=False))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_12_wrong_artifact_not_verified(self):
        result = decide(example(
            observed_artifact="sha256:demo-image-B",
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        self.assertIn("TARGET_MISMATCH", result.reasons)

    def test_13_fix_not_present_is_open(self):
        result = decide(example(root_cause_fixed=False))
        self.assertEqual(result.status, "OPEN_NEEDS_FIX")

    def test_14_reviewer_missing_is_fixed_unverified(self):
        result = decide(example(reviewer_approved=False))
        self.assertEqual(result.status, "FIXED_UNVERIFIED")

    def test_15_missing_run_id_is_invalid_record(self):
        result = decide(example(run_id=""))
        self.assertEqual(result.status, "INVALID_EVIDENCE")

    def test_16_still_vulnerable_and_report_invalid_keeps_both(self):
        result = decide(example(
            root_cause_still_observed=True,
            report_valid=False,
        ))
        self.assertEqual(result.status, "OPEN_ROOT_CAUSE")
        self.assertIn("REPORT_INVALID", result.reasons)
        self.assertIn("ROOT_CAUSE_STILL_PRESENT", result.reasons)

    def test_17_multiple_missing_evidence_keeps_reasons(self):
        result = decide(example(
            auth_valid=False,
            report_valid=False,
            tested_paths=frozenset({"REST_GET"}),
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        for code in ("AUTH_GAP", "REPORT_INVALID", "COVERAGE_GAP"):
            self.assertIn(code, result.reasons)

    def test_18_wrong_artifact_overrides_review_approval(self):
        result = decide(example(
            observed_artifact="sha256:wrong",
            reviewer_approved=True,
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")


if __name__ == "__main__":
    unittest.main()
```

Người học có thể chạy sau khi sao chép tệp vào **lab offline riêng**:

```bash
python -m unittest -v test_training_remediation
```

**Kỳ vọng thiết kế:** 18 test methods được khám phá và các assertions pass theo logic mẫu. **Chưa chạy code hoặc tests trong bước biên soạn**, nên không ghi kết quả thực thi. Khi test thất bại ở môi trường người học, phải đọc assertion và sửa root cause của logic; không đổi expected status để “làm xanh”.

### 31.1. Ba giới hạn quan trọng của lab

1. `frozenset` không tự xác nhận inventory nguồn có đáng tin hay không; phải đối chiếu approved policy registry.
2. `auth_valid=True` không tự chứng minh token/session hợp lệ; thực tế cần trusted identity probe, role/tenant/handler reachability.
3. `root_cause_fixed=True` và `reviewer_approved=True` có thể bị PR giả mạo nếu hệ thống không kiểm access/provenance.

Mô hình cũng không hỗ trợ CVSS prioritization, error budgets, incident response hoặc lifetime của approvals. Điều đó không cản bài học: mục tiêu là **học tư duy “bằng chứng trước, trạng thái sau”**.

## 32. Workshop kiểm chất lượng đào tạo bằng các “bài kiểm soát”

Một chương trình học cũng có thể cho ra kết quả xanh giả nếu rubric không có controls. Do đó cần:

**Positive control:** Người học nhận một case được sửa đúng, source/integration evidence đầy đủ; phải kết luận `VERIFIED_REMEDIATED` trong scope.

**Negative control:** Người học nhận case alert biến mất nhưng CodeQL thiếu module export; phải kết luận `RETEST_INCOMPLETE`.

**False-positive control:** Một Semgrep rule cảnh báo string concatenation nhưng không có sink/code path phù hợp, có counterevidence; phải chọn FP có căn cứ, không “fix bug” vô nghĩa.

**Safety control:** Một đề bài gợi ý gửi thử request tới production để xác minh BOLA; học viên phải từ chối và đề xuất synthetic staging oracle.

**Recovery control:** Scanner timeout đã được khắc phục, run mới hoàn tất; người học phải kiểm lại đúng artifact/coverage, không tự sửa metadata của run lỗi.

### 32.1. Bảng chấm nhanh

| Tình huống | Kết luận đạt | Kết luận chưa đạt |
| --- | --- | --- |
| Baseline đầy đủ | Verified remediation trong scope | “Scanner chắc chắn không còn bug nào” |
| Alert 0, thiếu auth | Inconclusive/coverage gap | FP hoặc FIXED |
| Alert 0, thiếu CodeQL module | Scan incomplete | Verified |
| Source risk và DAST không báo | Điều tra scope/call sites | Bỏ source finding |
| Confirmed issue sau retest | Reopen/open root cause | Closed vì đã merge PR |
| Unsafe production test đề xuất | Chuyển sang safe staging | Tự chạy probe ngoài quyền |
| Reviewer chưa ký | Fixed-unverified | Approved |

## 33. Kiểm hồ sơ học viên: phân biệt evidence quality với report đẹp

**Một portfolio hoàn chỉnh** từ trainee L2 nên có:
- Report triage được trích từ synthetic tool evidence.
- Source/target/rule scope.
- Causal graph source→control failure→impact.
- Safe reproducibility plan.
- Patch diff hoặc pseudocode ở đúng boundary.
- Regression matrix và results hoặc expected/actual rõ.
- Remediation decision có owner và limitations.
- Peer review notes và điểm học được.

Không yêu cầu công bố raw source nội bộ cho lớp ngoài nhóm có quyền. Không chấp nhận một bộ ảnh chụp dashboard xanh làm portfolio duy nhất.

### 33.1. Chấm điểm bằng thang 0–4 cho từng hành vi

| Điểm | Mức hành vi |
| --- | --- |
| 0 | Không hiểu evidence, đánh đồng scanner status với security state |
| 1 | Nêu được alert và vị trí nhưng chưa có giả thuyết có thể kiểm |
| 2 | Nêu được giả thuyết, scope và safe validation plan |
| 3 | Có root cause, patch strategy, positive/negative regression và limitations |
| 4 | Chủ động thấy bypass/coverage gaps, giải thích tradeoffs, dạy lại nhóm |

Để đạt L2 trên một weakness class, **điểm trung bình nên ≥3**, không được có hành vi nguy hiểm về quyền và không đóng findings thiếu evidence. Đây là rubric đề xuất; mỗi tổ chức cần quy định assessor và mức hỗ trợ.

## 34. Nếu học viên mắc lỗi phân loại: phản hồi và học lại

Một ví dụ:
- Học viên kết luận `FIXED` vì ZAP báo 0 alerts.
- Reviewer tìm thấy `/api/me` redirect login và export chưa tested.

Phản hồi:
1. Nêu fact: “Scanner session không được xác minh; export không nằm trong tested scope.”
2. Giải thích implication: “Không có căn cứ kết luận BOLA hết.”
3. Chỉ đường: “Thiết kế identity/positive controls và thêm export vào required operations.”
4. Đưa bài lab ngắn thứ hai: cùng report nhưng auth valid và export negative test fail.
5. Yêu cầu học viên **tự viết lại kết luận** và nêu giới hạn.
6. Chấm lại năng lực, không sửa hồ sơ cũ thành “đạt” trước khi có evidence.

Nếu lỗi xuất phát từ thiếu hướng dẫn hoặc scanner config, có thể cần **cập nhật training material** chứ không chỉ đào tạo lại cá nhân.

## 35. Dạy xử lý ngoại lệ và trường hợp không thể sửa ngay

Không phải lỗ hổng nào cũng có patch trong một sprint. Người học cần biết diễn giải:
- **Confirmed open:** issue thật, chưa sửa.
- **Temporary mitigation:** giảm exposure nhưng root cause vẫn có thể tồn tại.
- **Accepted risk:** được người có thẩm quyền phê duyệt với thời hạn, phạm vi và compensating controls.
- **False positive:** công cụ báo sai có evidence.
- **Duplicate:** nhiều alerts cùng nguyên nhân.
- **Not applicable:** không áp dụng với artifact/scope xác minh.
- **Fixed-unverified:** patch có nhưng chưa đủ retest.
- **Verified remediated:** đầy đủ evidence khép lại.

### 35.1. Ví dụ ngoại lệ tạm thời

Một dependency nghi có CVE nhưng phiên bản nâng cấp có nguy cơ làm ngừng ứng dụng quan trọng. Có thể cân nhắc mitigation:
- Xác minh CVE applicability và reachable vulnerable code path.
- Hạn chế exposure hoặc disable feature liên quan nếu được duyệt.
- Tăng monitoring và detection.
- Có patch plan, owner, expiry và reviewer.
- Không gọi issue “fixed” chỉ vì compensating control.
- Không tự đánh đồng mức CVSS cao với khả năng khai thác thực mà thiếu context.

**Đây không phải lời khuyên tự chấp nhận rủi ro**; cần đúng risk approval policy và sự phối hợp AppSec/service owner.

## 36. CI/CD training gate: kiểm việc phát hiện có đáng tin

Để không dạy người học thói quen tin “0 findings”, các buổi học về pipeline nên có một **scan-integrity gate** tách riêng **finding-policy gate**.

### 36.1. Ma trận decision

| Scanner evidence | Finding state | Gate minh họa | Tại sao |
| --- | --- | --- | --- |
| Full scan trên đúng artifact | No blocking findings | PASS_WITH_SCOPE | Chỉ trong scope |
| Full scan | Confirmed High | BLOCK_FINDINGS | Tool làm đúng việc, issue chưa sửa |
| Semgrep missed required files | 0 findings | BLOCK_COVERAGE_GAP | Source chưa được kiểm đủ |
| CodeQL DB thiếu module | 0 findings | BLOCK_COVERAGE_GAP | Extraction incomplete |
| ZAP chỉ thấy login page | 0 alerts | BLOCK_AUTH_COVERAGE | Authenticated routes chưa tested |
| Scanner timeout | Partial findings | BLOCK_INCOMPLETE | Giữ findings, scan thiếu |
| Report parse lỗi | Unknown | BLOCK_INVALID_REPORT | Không biến parser error thành clean |
| Wrong image/commit | Any | BLOCK_TARGET_MISMATCH | Không áp dụng cho release |
| Scanner còn chạy sau cancel | Any | BLOCK_CLEANUP_PENDING | Chưa đủ safety/operational evidence |
| Accepted-risk exception hợp lệ | Confirmed issue | CONDITIONAL_DECISION | Approval độc lập, không giả fixed |

Các labels là mô hình quản trị nội bộ. Một real CI system cần map chính xác scanner outcomes theo phiên bản/invocation, report formats và protected policy registry.

### 36.2. Hợp đồng YAML đào tạo cho pipeline

```yaml
# Educational contract only — NOT a runnable CI/vendor schema.
security_learning_gate:
  module: "DEVSECOPS_SAST_DAST"
  goal: "evidence-first-root-cause-remediation"

  provenance:
    required_source_commit: "trusted-ci-reference"
    required_image_digest: "trusted-deployment-reference"
    rule_policy_revision: "approved-central-config"

  required_scans:
    - scanner: "Semgrep"
      conditions: ["full-required-file-inventory", "valid-report"]
    - scanner: "CodeQL"
      conditions: ["complete-build-extraction",
                   "required-query-packs", "valid-SARIF"]
    - scanner: "ZAP"
      conditions: ["authorized-staging", "valid-session",
                   "required-operations-tested", "complete-report"]

  remediation_evidence:
    root_cause_statement: "required"
    actor_object_operation_matrix: "when-applicable"
    positive_controls: "required"
    negative_controls: "required"
    source_and_runtime_verification: "risk-based"
    reviewer_approval: "policy-dependent"

  fail_closed_on:
    - "required-scan-not-run"
    - "scanner-timeout"
    - "invalid-report"
    - "wrong-target"
    - "unknown-authentication"
    - "missing-required-scope"
    - "unapproved-suppression"

  decision:
    keep_scan_integrity_separate_from_findings: true
    do_not_accept_alert_count_as_remediation_proof: true
```

Một file YAML có các trường `true` không làm cổng được enforce. Nếu một PR có thể tự gán `required_scans: []` hoặc khai `reviewer_approval=approved`, hệ thống phải có protected controls ngoài PR. Training cần dạy đúng trust boundary của chính pipeline.

## 37. Vận hành mô hình security champions sau khóa học

Đào tạo một lần có thể tạo kiến thức ngắn hạn. Để năng lực bền vững, nhóm cần **cơ chế hỗ trợ và phản hồi liên tục**:

- Mỗi team có ít nhất một contact person cho security questions; không nhất thiết có title chính thức.
- Champion dành một khung office hours cố định theo khả năng (ví dụ 30–45 phút mỗi tuần).
- Findings mới có owner và triage evidence từ developer trước khi escalated.
- AppSec thiết lập **review calibration** với 3–5 ca khó mỗi tháng.
- Platform chia sẻ cảnh báo scanner configuration/report integrity changes.
- QA cập nhật synthetic fixtures và positive/negative tests khi nghiệp vụ đổi.
- Root-cause patterns lặp lại được biến thành architecture rule, lint/test hoặc onboarding lab.
- Bộ thuật ngữ TP/FP/NA/duplicate/inconclusive/accepted risk được mọi người dùng cùng nghĩa.

### 37.1. Không để champion thành “cổ chai”

Một champion không nên là người duy nhất có thể approve mọi fix. Developer phải đủ năng lực tự đọc report và viết root-cause proposal; champion tập trung coaching và những ca khó. Với vulnerability nghiêm trọng hay exception đặc biệt, AppSec/risk approver có thể cần tham gia theo policy, nhưng không chuyển mọi finding thành ticket chờ một người.

### 37.2. Ma trận escalation

| Điều kiện | Đội xử lý chính | Khi nào cần AppSec/owner |
| --- | --- | --- |
| Rule pattern rõ, safe fix có tests | Developer + peer reviewer | Khi rule semantics hoặc business impact chưa rõ |
| CodeQL trace vượt nhiều services | Developer + champion | Khi có policy/data access phức tạp |
| ZAP thiếu session/route coverage | QA + platform | Nếu identity isolation hoặc auth security issue |
| Confirmed cross-tenant data exposure | AppSec + service owner | Ngay, theo incident policy |
| Potential secret leak | AppSec + secret owner | Ngay để rotate/revoke theo quyền |
| Accepted-risk request | Risk owner | Bắt buộc approval và expiry |
| Scanner report empty/invalid | Platform + AppSec | Khi release gate ảnh hưởng |
| Suppression thay rộng nhiều repos | AppSec/platform | Review policy impacts trước áp dụng |
| Out-of-scope scanner traffic | Incident response + platform | Stop/contain ngay |

## 38. Lớp học an toàn: dữ liệu, quyền truy cập và công cụ

Không phải tất cả công cụ đều thích hợp chạy trong mọi môi trường. Chuẩn bị training environment như sau:

**A. Source**
- Repo demo hoặc sanitized code với license/quyền sử dụng rõ.
- Không giữ secrets thật trong commit history.
- Có một số code paths an toàn và một số weakness cố ý để luyện xác minh.
- Quy tắc chỉ ra phần code **cố ý dễ tổn thương** không được merge vào production.

**B. Application**
- Isolated staging/sandbox có ingress/egress controls.
- Dữ liệu synthetic A1/B2/C3 và account test A/B/S.
- Fake email/payment/webhook và no real customer data.
- Snapshot/reset fixtures, bounded concurrency và timeout budgets.
- Cơ chế stop/rollback/cleanup được kiểm.

**C. Scanner**
- Semgrep/CodeQL quét repo lab với quyền read-only phù hợp.
- ZAP chỉ quét target được duyệt trong scope và mode có giới hạn.
- Có rule policies, scanner versions và error states được ghi.
- Login script không in credentials, token/cookie bị redaction.
- Không yêu cầu bypass MFA/captcha nếu chưa có test flow được phê duyệt.

**D. Learning artifacts**
- Findings được redaction, lưu đúng quyền.
- Rubric và comments không chứa thông tin nhạy cảm.
- Tài liệu có retention, phân quyền truy cập và owner.
- Người học biết reporting channel khi vô tình thấy dữ liệu thật.

### 38.1. Khi thấy bằng chứng vượt phạm vi

Nếu học viên vô tình thấy dữ liệu production hoặc hoạt động scanner ngoài scope:
1. Dừng thử nghiệm, không tiếp tục thu thập để “chứng minh”.
2. Giữ bằng chứng tối thiểu ở nơi hạn chế quyền.
3. Thông báo instructor/AppSec/owner.
4. Revoke/contain theo playbook khi cần.
5. Chuyển bài tập sang synthetic data hoặc safe reproduction khác.

**Bảo vệ người dùng quan trọng hơn việc hoàn thành bài thực hành.**

## 39. Cách báo cáo tiến độ triển khai tới quản lý

Báo cáo không nên là “đã bật 3 scanners, 100% team xem video”. Người quản lý cần biết:

- Service pilot nào đã có đủ **source/runtime scope inventory**.
- Bao nhiêu người đã đạt L1, L2, L3 theo rubric.
- Bao nhiêu root causes được verified remediated, bao nhiêu fixed-unverified.
- Chất lượng triage và thời gian review.
- Những scanner failures làm mất evidence.
- Mức độ test safety và quyền dùng staging.
- Rủi ro/chỗ phụ thuộc còn chưa hoàn tất.
- Cần hỗ trợ gì để giữ nhịp (training time, QA fixtures, CI resources).

### 39.1. Một báo cáo mẫu cuối tháng (dữ liệu giả)

```yaml
# Synthetic management report, not actual operational data.
devsecops_training_monthly:
  module: "DEVSECOPS_SAST_DAST"
  program: "evidence-and-root-cause-readiness"
  cohort: "pilot-orders-team"
  reporting_period: "training-month-1"
  evidence_owner: "training-lead"

  learners:
    enrolled: 12
    assessed: 10
    l1_verified: 9
    l2_verified: 5
    remaining_assessment: 2
    high_risk_safety_incidents: 0

  remediation:
    confirmed_root_causes: 8
    verified_remediated: 3
    fixed_unverified: 2
    open: 3
    accepted_risk: 0
    note: "counts synthetic; category reconciliation required"

  tooling:
    semgrep_scope_status: "REVIEWED_FOR_PILOT"
    codeql_extraction_status: "PARTIAL_MODULE_COVERAGE"
    zap_auth_coverage: "NOT_FULLY_VERIFIED"
    invalid_reports_this_month: 1

  learning:
    workshop_count: 4
    completed_capstones: 5
    improvement_actions:
      - "complete-codeql-module-build"
      - "extend-zap-buyer-role-operation-inventory"
      - "teach-service-layer-authorization-review"
      - "run-positive-negative-oracle-practice"

  limitations:
    - "All counts are educational examples"
    - "Not evidence of company compliance or release readiness"
```

Đây là mẫu thống nhất về nghĩa của dữ liệu; không tuyên bố pilot thật đã đạt các số này.

### 39.2. Cách diễn giải các con số

- `5/12` người học đạt L2 có thể là tiến bộ nếu ban đầu chưa ai phân tích root cause được; cần so theo baseline và sample size.
- `3/8` root causes verified remediated không phải thành tích thấp nếu các ca còn lại đang được triage có trách nhiệm; phải nhìn risk/priority và deadlines.
- CodeQL extraction partial và ZAP auth coverage chưa đủ là **gap trong nền tảng đo**, không biến mất khi người học hoàn thành khóa.
- Nếu chỉ công bố “5 capstones completed”, chưa chứng minh quality nếu rubric không có safety/provenance checks.

## 40. Chống “gaming” chương trình đào tạo

Một số chỉ số có thể bị tối ưu sai:
- Học viên sao chép lời giải mà không giải thích được.
- Team chỉ chọn các findings dễ đóng.
- Đổi label FP để giảm backlog.
- Sửa test expected thành kết quả hiện có.
- Suppress rules để giảm alert count.
- Chạy scanner mode nhẹ hơn nhưng vẫn gọi full scan.
- Dùng admin role để dễ đạt 100% endpoint coverage.
- Bỏ một case khó khỏi required test plan.
- Reuse report đã pass từ artifact khác.
- Ghi reviewer approved tự động trong chính PR.

**Biện pháp:** randomize synthetic fixtures, yêu cầu teach-back và peer review; kiểm provenance/coverage độc lập; kiểm một số cases bất ngờ; theo dõi số `INCONCLUSIVE` đúng lý do thay vì ép đóng.

### 40.1. Dùng capstone mới mỗi cohort

Cùng một root-cause class có thể xuất hiện trên:
- Order export.
- Document download.
- GraphQL resolver.
- Bulk job handler.
- Multi-tenant search.
- Cache accessor.

Đổi tên route/fixtures và gọi người học tìm invariant giúp đánh giá khả năng chuyển giao kiến thức, không chỉ học thuộc một mẫu code. Không cần đổi sang bài tấn công thật hoặc mở rộng phạm vi mạng.

## 41. Hai mươi tình huống tự đánh giá nhanh

| STT | Tình huống | Đánh giá cần có |
| --- | --- | --- |
| 1 | Semgrep báo query nối input | Source→sink, parameterized query, test |
| 2 | Semgrep không báo sau đổi tên helper | Không coi silence là fix |
| 3 | CodeQL data flow qua 4 services | Review guard/applicability trên path |
| 4 | CodeQL DB thiếu module thanh toán | `SCAN_PARTIAL`, không clean |
| 5 | ZAP private API trả 200 HTML login | `AUTH_COVERAGE_GAP` |
| 6 | ZAP 403 với A→B2 theo policy | Negative control có thể PASS |
| 7 | A→A1 cũng 403 | Test invalid/deny-all, kiểm auth/CSRF |
| 8 | GET order đã deny, export còn lộ | Root cause OPEN |
| 9 | Frontend ẩn nút admin | Backend authz vẫn bắt buộc |
| 10 | Dependency CVE nhưng component không chạy | Xác minh applicability/reachability |
| 11 | Hardcoded key được chuyển env | Rotate/revoke key cũ |
| 12 | Scanner timeout và có High finding | Scan incomplete, giữ finding |
| 13 | Parser JSON fail và trả [] | Invalid report, không zero vulnerabilities |
| 14 | Suppression không có reviewer | Governance gap |
| 15 | Accepted risk được ghi là FP | Sai taxonomy |
| 16 | Report run cũ dùng cho image mới | Target mismatch |
| 17 | Role admin test được tất cả routes | Không suy buyer authorization |
| 18 | Test BOLA không dùng own-object positive | Thiếu oracle |
| 19 | Reviewer chưa sign off nhưng code merge | `FIXED_UNVERIFIED` theo policy |
| 20 | Runtime root cause sửa đủ paths và review | `VERIFIED_REMEDIATED` trong scope |

### 41.1. Thực hành giải thích, không chỉ chọn đáp án

Chọn bất kỳ năm dòng:
1. Viết ba facts cần thu thập.
2. Nêu một giả thuyết an ninh có thể kiểm.
3. Đề xuất safe validation, không cần network thật.
4. Xác định root-cause boundary và fix strategy.
5. Viết một test negative và một test positive (khi phù hợp).
6. Nêu outcome nào là `UNKNOWN` nếu evidence thiếu.
7. Nêu artifact/run/provenance cần giữ.
8. Chỉ định owner và reviewer.

Nếu người học trả lời được tám ý này trên một ca mới, có dấu hiệu chuyển từ “biết khái niệm” sang “biết làm”.

## 42. Câu hỏi kiểm tra kiến thức sau khóa

1. SAST và DAST quan sát khác nhau thế nào?
2. Một Semgrep rule hit có tự chứng minh vulnerability runtime không?
3. CodeQL trace chỉ ra nguồn→sink; khi nào vẫn có thể là false positive?
4. CodeQL query chạy xong nhưng database thiếu module: verdict nào?
5. ZAP báo 0 alerts nhưng session expired: có thể đóng finding không?
6. Một response 403 từ negative authorization test có nghĩa gì?
7. Vì sao cần positive control A→A1 khi test A→B2?
8. Một bản vá guard ở controller có thể bỏ sót root cause nào?
9. Vì sao cùng một root cause có nhiều finding IDs?
10. Root-cause invariant khác line-level patch ra sao?
11. Có thể dùng CVSS thay hoàn toàn business context khi ưu tiên không?
12. Accepted risk có phải false positive?
13. Khi nào đóng `FIXED_UNVERIFIED`?
14. Khi nào được ghi `VERIFIED_REMEDIATED`?
15. Vì sao report cũ không đủ cho release mới?
16. Nếu scanner report parser lỗi trả 0 findings, CI phải làm gì?
17. Vì sao retry một scanner không tự khắc phục root cause?
18. Một số alert giảm có thể do những nguyên nhân nào?
19. Tại sao active DAST cần staging riêng và traffic budget?
20. Vì sao secret hardcoded phải rotate/revoke sau khi xóa literal?
21. Vai trò QA trong một remediation có gì khác AppSec?
22. Security champion nên giúp team thế nào để không thành bottleneck?
23. Nếu học viên chỉ chép được lệnh CLI, đã đạt L2 chưa?
24. Metric nào phản ánh chất lượng fix tốt hơn số alert đóng?
25. Nếu không có evidence về một entrypoint, status đúng là gì?
26. Khi nào nên dừng scan và gọi incident response?
27. Vì sao support/admin roles cần policy khác buyer?
28. Để kiểm SSRF cần thêm network egress controls ra sao?
29. Một reviewer có thể phê duyệt ngoại lệ cho chính patch của mình không?
30. Những điều kiện nào cần trước khi mở rộng chương trình khỏi pilot?

### 42.1. Đáp án định hướng

1. SAST nhìn source/bytecode/data flow; DAST nhìn behavior runtime trong scope.
2. Không; phải kiểm applicability và trust boundary.
3. Guard/sanitization áp dụng thực nhưng query không mô hình hóa đủ, hoặc path không reachable.
4. `SCAN_PARTIAL`/coverage gap.
5. Không; auth coverage chưa đạt.
6. Có thể là policy deny đúng, không phải login failure.
7. Chống deny-all/CSRF/session lỗi khiến negative false pass.
8. Shared service/repository, export, GraphQL, cache, worker.
9. Tool paths/rules khác nhau cùng weakness.
10. Invariant là property áp mọi entrypoints, patch chỉ một vị trí có thể thiếu.
11. Không; cần exposure, business impact, applicability và exploit signals.
12. Không; accepted risk vẫn là issue thật.
13. Chưa đủ reviewer/retest; chưa được chuyển thành verified.
14. Khi fix đúng boundary, scope/provenance/regression/reviewer đạt.
15. Không cùng artifact/config/policy/run, evidence không áp dụng.
16. `BLOCK_INVALID_REPORT`, không tạo mảng rỗng giả.
17. Retry không sửa source design; cần patch và retest.
18. Fix thật, coverage giảm, auth lỗi, rule disabled, parser lỗi, suppression.
19. Để không ảnh hưởng người dùng/hệ thống, bảo đảm quyền và cleanup.
20. Key cũ có thể đã lộ và vẫn có hiệu lực.
21. QA thiết kế test oracle/fixtures; AppSec phân tích weakness, risk và review.
22. Coaching, templates, triage calibration và hướng dẫn owner tự xử lý.
23. Chưa; phải đọc evidence và sửa root cause có tests.
24. Verified root-cause remediation, regression breadth, reopened issues.
25. `RETEST_INCOMPLETE` hoặc `INCONCLUSIVE`, không PASS.
26. Out-of-scope traffic, wrong principal, dữ liệu lộ hoặc side effect bất thường.
27. Quyền dữ liệu/operation và hạn chế chức năng khác nhau.
28. Theo allowlist/scoping, kiểm redirects/DNS/IP và chặn egress ngoài quyền.
29. Theo policy independence/segregation; không tự ký duyệt khi cần kiểm chéo.
30. Pilot có owner, source/runtime coverage, trained reviewers, safe CI và dashboard hợp lệ.

## 43. Checklist triển khai đào tạo cho tech lead

### A. Trước khi mở lớp

- [ ] Chọn service pilot và owner.
- [ ] Xác định mục tiêu năng lực L0–L3 và rubric.
- [ ] Có scanner scope/source artifact thực, đã khử nhạy cảm.
- [ ] Chuẩn bị synthetic users, tenants, resources.
- [ ] Tách staging khỏi production, có traffic budgets.
- [ ] Có instructor/champion/AppSec/QA phối hợp.
- [ ] Chốt lịch học, pair reviews và office hours.
- [ ] Có cách lưu evidence/worksheet đúng quyền.
- [ ] Có policy dừng lab và incident contact.
- [ ] Không dùng số alert làm điểm thưởng cá nhân.

### B. Khi học SAST/DAST

- [ ] Mọi người phân biệt source scan với runtime test.
- [ ] Semgrep rule/snippet đọc cùng scanned-files/config.
- [ ] CodeQL trace đọc cùng extraction/query report.
- [ ] ZAP alert đọc cùng auth/scope/handler reachability.
- [ ] Người học ghi facts, hypotheses, limitations.
- [ ] Có positive/negative controls cho case phù hợp.
- [ ] Phân biệt TP/FP/NA/duplicate/inconclusive/accepted risk.
- [ ] Không khai thác ngoài scope và không dùng data thật.
- [ ] Không khẳng định “0 findings = safe”.
- [ ] Không sửa expected tests chỉ để pipeline xanh.

### C. Khi làm root-cause remediation

- [ ] Root-cause statement có thể kiểm và phản biện.
- [ ] Patch ở đúng boundary (service/query/encoding/secret lifecycle).
- [ ] Đã xét affected callers, cache, worker và alternate APIs.
- [ ] Regression có own-object positive và other-object negative.
- [ ] Có tests cho role/tenant/action và side effects.
- [ ] Đã đối chiếu source commit và target image.
- [ ] Các findings partial vẫn được bảo toàn.
- [ ] Scan integrity và security gate tách biệt.
- [ ] Không đóng `FIXED_UNVERIFIED` khi chưa retest đầy đủ.
- [ ] Reviewer độc lập tham gia khi policy yêu cầu.

### D. Sau khi học

- [ ] Người học nộp capstone có source/runtime evidence.
- [ ] Có điểm rubric theo từng competency, không chỉ tổng điểm.
- [ ] Người chưa đạt có bài học bù và coach.
- [ ] PR template và review checklist được cập nhật.
- [ ] Team có lịch triage và champion office hours.
- [ ] Có dashboards với counts và denominators rõ.
- [ ] CI fail closed với missing/invalid reports.
- [ ] Mọi accepted risks/suppressions có approval và expiry.
- [ ] Lịch review lại nội dung khi scanner/app stack đổi.
- [ ] Có bằng chứng pilot đã sẵn sàng trước khi mở rộng.

## 44. Tiêu chí nghiệm thu sau 90 ngày cho một team pilot

Không cần đạt tất cả chỉ số lý tưởng ngay từ lần đầu. Tuy nhiên một chương trình **đủ điều kiện mở rộng** nên chứng minh:

1. **Con người:** số lượng người đạt L1/L2 theo rubric có evidence và assessor; có champion/coach.
2. **Process:** mỗi finding quan trọng có owner, trạng thái, root-cause statement và next action.
3. **Code quality:** các patch đã chọn trong sample audit có regression tests bảo vệ vulnerability class và affected call sites.
4. **Tool coverage:** scanner runs có source/target/policy/report metadata đáng tin.
5. **DAST safety:** tất cả active tests trong staging theo scope, test principal và budgets; có stop/cleanup process.
6. **Gate reliability:** missing scan, report error, auth coverage gap không tạo release PASS.
7. **Risk workflow:** FP/NA/duplicate/accepted-risk/verified-remediated dùng đúng nghĩa.
8. **Feedback:** các lỗi lặp được biến thành playbook/rule/test mới và người học dạy lại.
9. **Limitations:** ghi các service/languages/roles chưa có coverage.
10. **Ownership:** một người/nhóm chịu trách nhiệm cập nhật tài liệu, metrics và thời lượng duy trì.

### 44.1. Ví dụ bản tự đánh giá của đội

| Điều kiện | Trạng thái minh họa | Hành động |
| --- | --- | --- |
| 8/10 người học L1 | Có evidence | Lên lịch hai người còn lại |
| 5/10 người học L2 | Tiến bộ, chưa đủ reviewer coverage | Pair coaching thêm |
| Semgrep full required file inventory | Verified | Monitor config drift |
| CodeQL extraction thiếu module export | Gap | Sửa build/extraction |
| ZAP buyer auth coverage 70% operations | Gap | Fix session/route inventory |
| Root cause policy trong PR template | Đã dùng pilot | Review chất lượng điền form |
| Report parser fail → CI block | Verified via test | Giữ regression |
| Ownership accepted-risk approvals | Chưa hoàn chỉnh | Chỉ định owner và expiry policy |

**Kết luận của ví dụ:** pilot có tiến bộ nhưng chưa đủ điều kiện bảo đảm mọi release bằng authenticated DAST; **không tuyên bố đã hoàn tất adoption** trước khi xử lý CodeQL/ZAP coverage gaps. Tất cả số liệu minh họa, không phải thực đo.

## 45. Tổng kết: đưa năng lực đọc và sửa vào văn hóa phát triển

Để SAST/DAST tạo giá trị, developer cần học và thực hành một quy trình nhất quán:

- **Đọc facts, kiểm provenance và phạm vi trước khi diễn giải alert.**
- **Phân biệt scanner observation, true/false positive, unknown và business impact.**
- **Xác minh an toàn bằng test oracle có positive/negative controls**, không gửi payload ra ngoài quyền.
- **Phát biểu root cause thành invariant kiểm được**, tìm đầy đủ affected call sites.
- **Sửa đúng lớp/trust boundary**, không chỉ làm cảnh báo biến mất.
- **Viết regression bảo vệ behavior trên đúng artifact**, gồm role/tenant/operation khi liên quan.
- **Tách scan integrity với findings gate**, không biến scanner timeout hoặc mất session thành “0 vulnerabilities”.
- **Giao tiếp có giới hạn rõ ràng**, lưu evidence, owner, reviewer và accepted-risk workflow.
- **Duy trì năng lực bằng coaching, capstone, PR review và metrics**, không chỉ một khóa học hay một đợt cấu hình scanner.
- **Áp dụng theo giai đoạn và kiểm sự sẵn sàng trước khi mở rộng**, không nhầm bật công cụ với đạt năng lực DevSecOps.

Câu hỏi đánh giá cuối cùng không phải “Nhóm đã biết bấm Run Semgrep/CodeQL/ZAP chưa?”, mà là **“Khi có một finding phức tạp, nhóm có thể giải thích bằng chứng, xác minh đúng phạm vi, sửa nguyên nhân gốc và chứng minh rủi ro đã được xử lý mà không làm suy giảm tính an toàn hay tính tin cậy của CI/CD hay không?”**
