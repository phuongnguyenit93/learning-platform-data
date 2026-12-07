# Phân biệt quét hoàn tất, quét một phần, bị hủy và lỗi công cụ

## 1. Vì sao trạng thái của một lần quét DAST quan trọng như danh sách cảnh báo?

Giả sử pipeline CI/CD chạy **OWASP ZAP** trên ứng dụng staging và xuất một báo cáo không có cảnh báo mức cao. Có ít nhất bốn khả năng:

1. Những bước đã lên kế hoạch được thực hiện đầy đủ, công cụ hoàn thành bình thường và không tìm thấy cảnh báo trong **phạm vi đã kiểm tra**.
2. Crawler chỉ tìm được một phần API hoặc quá trình quét hết thời gian trước khi kiểm tra đủ endpoint, nhưng vẫn tạo báo cáo.
3. Người vận hành hoặc hệ thống CI chủ động **hủy** job đang chạy; báo cáo trung gian vẫn còn trên đĩa.
4. Công cụ hoặc môi trường gặp lỗi, chẳng hạn proxy không khởi động được, mất kết nối, thiếu bộ nhớ, add-on lỗi hoặc không ghi được artifact.

Nếu chỉ nhìn số cảnh báo hoặc sự tồn tại của file HTML/JSON, cả bốn trường hợp dễ bị hiểu nhầm là “quét xong, hệ thống an toàn”. Điều đó tạo **false assurance**: quá trình kiểm tra chưa diễn ra đầy đủ nhưng vẫn được dùng làm căn cứ phát hành.

Bài học thuộc chương **Cấu hình DAST** của module `DEVSECOPS_SAST_DAST`. Mục tiêu là học cách đọc, kiểm chứng và báo cáo kết quả kiểm thử động trên ứng dụng đang chạy; phân biệt các trạng thái vận hành của ZAP, đối chiếu với **SAST** (Semgrep, CodeQL), xử lý cảnh báo sai và xây dựng quality gate CI/CD không coi việc quét thất bại là kết quả bảo mật tốt.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **completed**, **partial**, **canceled** và **tool error** bằng dấu vết thực thi, không chỉ bằng exit code.
- Tách **trạng thái thực thi**, **độ bao phủ**, **tình trạng xác thực** và **phát hiện bảo mật** thành những chiều độc lập.
- Xác định bước nào của spider, passive scan, active scan, API import hoặc authenticated workflow đã chạy.
- Đọc tín hiệu từ log, report, hàng đợi quét, thời gian giới hạn, container/runner và báo cáo CI.
- Thiết kế quy trình xác minh trạng thái scan, chạy lại hợp lý và tránh báo cáo nhầm một lượt quét dở dang.
- Áp dụng chính sách gate khác nhau cho lỗi bảo mật thật, quét chưa đủ và lỗi hạ tầng/công cụ.

## 2. Bốn trạng thái cần phân biệt

| Trạng thái chính | Định nghĩa vận hành | Tín hiệu thường gặp | Quyết định báo cáo |
| --- | --- | --- | --- |
| **Hoàn tất – Completed** | Tất cả bước **bắt buộc theo kế hoạch quét** đã kết thúc hợp lệ và có bằng chứng đầu ra | Các job bắt buộc có kết quả, không bị hủy, scanner hoàn tất, báo cáo được lưu | Có thể đánh giá findings; vẫn phải báo riêng **coverage** |
| **Một phần – Partial** | Có một phần công việc có ích đã thực hiện nhưng **một hay nhiều bước bắt buộc không hoàn tất** mà không có sự kiện hủy chủ động rõ ràng hoặc lỗi công cụ là nguyên nhân chính đã xác định | Spider dừng vì giới hạn thời gian; active scan chưa hết; một API chưa được import; có dữ liệu trung gian | Không coi “0 alerts” là pass; ghi phần đã chạy và phần thiếu |
| **Bị hủy – Canceled** | Có yêu cầu dừng hoặc sự kiện hủy được xác nhận từ người vận hành, hệ thống điều phối hoặc chính sách hủy job | Cancel event, SIGTERM có nguồn rõ, CI superseded run, operator action, stop request | Ghi lý do, người/hệ thống hủy, thời điểm; không coi là quét hoàn tất |
| **Lỗi công cụ – Tool error** | Scanner, phần tích hợp hoặc môi trường không thực hiện được công việc vì lỗi kỹ thuật | Crash, start failure, add-on exception, OOM, mất quyền truy cập, không tạo được output bắt buộc | Sửa hạ tầng/cấu hình, có thể retry; không gọi là “không có lỗi bảo mật” |

Đây là **phân loại phục vụ vận hành**, không phải tên trạng thái cố định mà mọi phiên bản ZAP hoặc mọi CI đều trả về. Một run có thể có nhiều thuộc tính cùng lúc: **bị hủy sau khi đã quét 40%**, **lỗi công cụ sau khi hoàn thành spider**, hoặc **hoàn tất các job nhưng chỉ bao phủ một phần ứng dụng**.

**Quy tắc báo cáo:** chọn **một trạng thái nguyên nhân/kết thúc chính** cho vòng chạy và đồng thời ghi **độ bao phủ thực tế**. Ví dụ `execution_status: canceled` cùng `coverage_status: partial` đúng hơn việc chỉ ghi “partial” và che mất việc đã bị hủy.

## 3. Phân biệt trạng thái thực thi, độ bao phủ, xác thực và findings

Một báo cáo DAST đáng tin nên có bốn chiều:

| Chiều | Câu hỏi | Giá trị ví dụ |
| --- | --- | --- |
| **Execution status** | Những bước quét bắt buộc có chạy và kết thúc bình thường không? | `completed`, `partial`, `canceled`, `tool_error` |
| **Coverage status** | Những route, phương thức, vai trò, trạng thái và kịch bản quan trọng có được kiểm tra đủ không? | `sufficient`, `partial`, `blocked`, `unknown` |
| **Authentication/target health** | Scanner có truy cập đúng môi trường, có session/role hợp lệ, có bị redirect hoặc WAF chặn không? | `verified`, `degraded`, `failed` |
| **Security findings** | Trong phần đã kiểm tra, có alert nào và đã xác minh thế nào? | `confirmed`, `suspected`, `false_positive`, `none_observed` |

### 3.1. Hoàn tất kỹ thuật nhưng coverage chưa đủ

Ví dụ ZAP spider kết thúc bình thường, passive scan xử lý hết các response được gửi tới, report được tạo; nhưng scanner chỉ thấy trang login, không có tài khoản để vào API riêng tư. **Execution có thể completed** theo kế hoạch chỉ quét công khai, nhưng **coverage của yêu cầu kiểm thử API có xác thực vẫn partial/blocked**. Nếu hợp đồng kiểm tra quy định bắt buộc quét authenticated API, run đó **không đạt acceptance criteria**, dù tiến trình ZAP kết thúc bình thường.

Không nên đánh tráo “đã chạy hết công việc cấu hình” với “đã kiểm tra hết bề mặt tấn công”.

### 3.2. Không có alert không có nghĩa không có lỗ hổng

Giả sử 20 endpoint thuộc scope nhưng crawler chỉ truy cập được 3 endpoint. Báo cáo `0 High alerts` chỉ nói không có alert mức cao **trong những gì ZAP đã quan sát và các rule đã chạy**; nó không phải kết luận về 17 endpoint còn lại. Tương tự, nếu CodeQL không đưa module Java vào database thì `0 findings` không chứng minh Java an toàn.

### 3.3. Cảnh báo thật không phụ thuộc run hoàn tất

Nếu một lượt quét bị hủy giữa chừng nhưng trước đó có bằng chứng hợp lệ của một lỗi cấu hình cookie hoặc một lỗ hổng đã được xác minh, finding đó vẫn có giá trị để triage. Tuy nhiên **kết quả quét tổng thể vẫn là canceled**, không được lấy một finding đúng làm bằng chứng rằng toàn bộ kế hoạch quét đã hoàn thành.

## 4. Kế hoạch quét là căn cứ để biết thế nào là “hoàn tất”

Không thể đánh giá completed/partial nếu trước khi chạy không biết **những công việc nào bắt buộc**. Một lần ZAP baseline chủ yếu thụ động và một lần quét có active scan được phép có tiêu chí hoàn tất khác nhau.

### 4.1. Những thông tin cần chốt trước khi chạy

- **Asset/target:** URL gốc, scheme, hostname, môi trường, commit/build đang triển khai, người sở hữu.
- **Scope:** host, path, API operation, các phần được loại trừ và lý do; chỉ quét tài sản được cấp phép.
- **Loại quét:** baseline/passive, authenticated spider, AJAX spider, API import, active scan được phê duyệt hoặc workflow riêng.
- **Các job bắt buộc:** khám phá, import, xác thực, passive scan chờ hàng đợi, active scan nếu được phép, kiểm tra coverage và xuất báo cáo.
- **Điều kiện bắt đầu/kết thúc:** phải truy cập được `/api/me` sau login? Có phải chờ passive queue về 0? Có yêu cầu hoàn thành toàn bộ kịch bản?
- **Giới hạn:** thời gian scan, số request, tốc độ, phạm vi active scan, account/fixture và quyền thay đổi dữ liệu.
- **Bằng chứng:** log, run ID, job ID, error list, kết quả health check, report, artifact checksum và cấu hình tool.
- **Policy:** khi có cảnh báo High, khi thiếu coverage, khi timeout, khi bị hủy và khi artifact hỏng thì pipeline làm gì?

### 4.2. Ví dụ kế hoạch kiểm thử staging

Giả sử dịch vụ học tập minh họa `learning-api` cần quét các endpoint web/API ở `https://staging.learning.example.test`:

| ID job | Công việc | Bắt buộc? | Điều kiện hoàn tất |
| --- | --- | --- | --- |
| **J01** | Kiểm tra target và scope | Có | Đúng HTTPS origin/staging, ứng dụng khỏe và đúng build |
| **J02** | Xác minh đăng nhập học viên A và giảng viên G | Có | `GET /api/me` hoặc endpoint kiểm chứng trả đúng danh tính/role |
| **J03** | Import OpenAPI cho API được cho phép | Có | Parse thành công, các operation quan trọng được nhận diện |
| **J04** | Spider/khám phá theo context | Có | Job kết thúc với kết quả có ghi nhận, không chỉ bị timeout |
| **J05** | Passive scan các response đã quan sát | Có | Hàng đợi passive đã xử lý tới mốc kết thúc theo kế hoạch |
| **J06** | Active scan đường dẫn được phê duyệt | Theo chính sách đợt quét | Scan kết thúc trên scope đã định, không bị stop bất thường |
| **J07** | API test quyền theo đối tượng A/B | Có, nhưng test độc lập | Có assertion quyền và dữ liệu mẫu sau request |
| **J08** | Xuất report, lưu metadata và đánh giá gate | Có | Artifact hợp lệ, kết quả liên kết đúng run/commit |

Nếu đợt này chỉ là **baseline passive** và J06 được định nghĩa **không áp dụng** từ đầu, không gọi run “partial” vì thiếu active scan. Ngược lại, nếu active scan là bước bắt buộc nhưng chỉ chạy được 30% trước timeout, không được công bố completed dù J08 vẫn tạo file HTML.

### 4.3. Hành trình thực thi và dấu vết

```mermaid
flowchart TD
    A["Kế hoạch + scope + build"] --> B["Khởi động ZAP / kết nối target"]
    B --> C["Xác thực / import API / spider"]
    C --> D["Passive scan chờ xử lý"]
    D --> E{"Active scan bắt buộc?"}
    E -->|"Có, được phép"| F["Active scan đúng scope"]
    E -->|"Không"| G["Kiểm tra coverage và evidence"]
    F --> G
    G --> H["Report + metadata + quality gate"]
    B -. "Lỗi kỹ thuật" .-> X["Tool error"]
    C -. "Dừng có xác nhận" .-> Y["Canceled"]
    D -. "Hết thời gian/thiếu job" .-> Z["Partial / coverage gap"]
```

Sơ đồ là **mẫu logic**, không khẳng định mọi chế độ ZAP đều thực hiện theo chính xác thứ tự này. Một số thao tác nhận request mới trong khi passive scanner còn xử lý; muốn kết luận hoàn tất cần xác minh hàng đợi ở **sau bước tạo request cuối cùng** theo luồng scan thực tế.

## 5. Nhận diện quét hoàn tất (*completed*)

### 5.1. Các điều kiện tối thiểu

Một run có thể được đánh dấu `completed` khi có căn cứ rằng:

1. Scanner khởi động được, đúng bản cấu hình/ruleset/add-on dự kiến.
2. Target đúng môi trường, được phép, có phản hồi hợp lệ và **không vô tình quét trang login hoặc domain khác**.
3. Tất cả job **được đánh dấu required** đã kết thúc theo điều kiện riêng, không còn phần việc bỏ dở.
4. Không có sự kiện cancel hoặc lỗi kỹ thuật chưa được xử lý làm mất độ tin cậy của kết quả.
5. Phần quét thụ động đã có cơ hội phân tích những response thuộc phạm vi; nếu chạy active scan thì có bằng chứng kết thúc/không bị chặn giữa chừng.
6. Report cần thiết tồn tại, đọc được và gắn với đúng run ID, build, thời điểm, context và cấu hình.
7. Hệ thống điều phối đã đánh giá **coverage riêng** và không lấy việc ZAP kết thúc làm bằng chứng của mọi kịch bản nghiệp vụ.

Không phải tất cả điều kiện sẽ hiện thành cùng một trường `status` do ZAP trả về. Thường phải tổng hợp **kết quả job, log, trạng thái scanner, thời gian và phép kiểm tra mục tiêu**.

### 5.2. “100% spider” có đồng nghĩa 100% coverage?

**Không.** Con số hoàn thành của một job spider là tỷ lệ tiến trình của **phạm vi spider đã biết và có thể khám phá theo cấu hình**, không phải tỷ lệ mọi route API hoặc mọi hành trình ứng dụng. Crawler có thể không vào được admin route, không có fixture để gọi `PATCH` hoặc không thấy worker xử lý queue.

Tương tự, active scan hiển thị kết thúc không chứng minh mọi input đều được xử lý hoặc mọi lỗ hổng đã được kiểm tra. Cần ma trận route–method–role–state và danh sách loại kiểm tra đã chạy.

### 5.3. Không nhầm “completed” với “passed”

Hai kết luận tách biệt:

- `execution_status=completed`: kế hoạch thực thi đã được hoàn thành.
- `security_gate=failed`: run có thể hoàn thành nhưng **phát hiện lỗ hổng đã xác nhận** vượt ngưỡng chấp nhận.

Một run completed với finding nghiêm trọng là **quét tốt về mặt thực thi nhưng kết quả bảo mật không đạt**. Không được chuyển trạng thái completed thành tool_error chỉ vì công cụ phát hiện lỗi ứng dụng.

## 6. Nhận diện quét một phần (*partial*)

`Partial` mô tả run **chưa thực hiện hết bước bắt buộc** nhưng có một phần kết quả đáng giữ lại, khi nguyên nhân chính không phải cancel đã xác nhận hoặc tool crash.

### 6.1. Những tình huống thường gặp

| Hiện tượng | Dấu vết | Vì sao partial? |
| --- | --- | --- |
| Spider bị giới hạn bởi thời gian/ngân sách đã định trước khi khám phá đủ scope | Job kết thúc do giới hạn, còn route mục tiêu chưa được thử | Các bước khám phá bắt buộc chưa đạt điều kiện hoàn thành |
| ZAP chỉ import được một phần operation vì đặc tả hoặc cấu hình thiếu | Danh sách operation thực tế nhỏ hơn inventory bắt buộc | Một phần bề mặt dự kiến chưa được kiểm thử |
| Active scan còn dang dở khi đến cửa sổ thời gian quét | Tiến trình còn dưới mốc kết thúc, job bị ngừng theo time budget | Không đủ bằng chứng hoàn tất active scan |
| Passive scan chưa xử lý hết response | Queue còn mục chưa phân tích khi thu report | Report có thể bỏ sót các kết quả chưa xử lý |
| Authenticated workflow mất session giữa chừng | Nhiều endpoint chuyển về `401`/`302` login | Một số route có record nhưng không được thực thi ở role mong muốn |
| Một stage optional chạy không đủ | Có dữ liệu phần quét optional | Execution có thể **completed cho mandatory plan**, nhưng ghi coverage/optional stage là partial |

**Phân biệt:** nếu lỗi import là do parser/add-on crash, trạng thái nguyên nhân chính có thể là **tool_error** kèm coverage partial. Nếu người dùng chủ động hủy, dùng **canceled** kèm phần đã hoàn thành. Đừng ép mọi run có dữ liệu trung gian vào đúng một nhãn mà bỏ mất **nguyên nhân kết thúc**.

### 6.2. Ghi phần đã thực hiện

Một báo cáo partial có ích phải trả lời:

- **Đã làm được gì?** Ví dụ J01–J04 hoàn tất, 64 request hợp lệ, 12 operation đã exercised.
- **Chưa làm được gì?** J05 chưa hết hàng đợi, J06 chưa chạy, vai trò giảng viên thiếu session.
- **Vì sao?** Time budget, lỗi fixture, thiếu API schema hay giới hạn cấu hình.
- **Có thể tin phần nào?** Alert đã xuất hiện vẫn cần triage theo bằng chứng, nhưng “0 alerts” không có giá trị cho phần chưa chạy.
- **Bước tiếp theo?** Chạy lại toàn bộ, tiếp tục có kế hoạch được hỗ trợ hoặc bổ sung test riêng theo rủi ro.

Không được biến `partial` thành `completed` chỉ vì đã tạo file báo cáo hoặc pipeline hiện chỉ dựa vào số alert.

## 7. Nhận diện quét bị hủy (*canceled*)

### 7.1. “Bị hủy” cần có dấu vết nguyên nhân

Một run `canceled` có bằng chứng về yêu cầu dừng: người vận hành nhấn Cancel, workflow PR cũ bị supersede, scheduler dừng run theo chính sách, hệ thống điều phối gửi tín hiệu hủy hoặc quá trình ZAP được yêu cầu stop có kiểm soát.

Nên ghi:

| Trường | Ý nghĩa |
| --- | --- |
| `cancel_source` | Operator, CI concurrency policy, scheduler, timeout controller hoặc dịch vụ điều phối |
| `cancel_requested_at` | Thời điểm yêu cầu dừng |
| `cancel_acknowledged_at` | Thời điểm scanner/job xác nhận hoặc tiến trình thực sự dừng |
| `completed_jobs` | Các bước đã xong trước sự kiện hủy |
| `interrupted_jobs` | Các bước bị cắt giữa chừng |
| `artifacts_status` | Có báo cáo trung gian hợp lệ không, có dữ liệu lỗi thời/thiếu không |
| `rerun_policy` | Có cần chạy lại trên commit hiện tại hay chỉ lưu như bằng chứng lịch sử |

Không suy luận máy móc rằng mọi exit code liên quan tín hiệu hệ điều hành đều do người dùng hủy. Trên runner Linux, tiến trình bị gửi `SIGTERM` có thể do cancel, hết time limit hoặc hệ thống điều phối; `SIGKILL` cũng có thể liên quan OOM hoặc hủy cưỡng bức. Cần đối chiếu **event của CI, log runner, tình trạng tài nguyên và timeline**.

### 7.2. Khi pipeline có nhiều lượt chạy

Ví dụ PR cập nhật commit mới, CI chủ động hủy lượt quét của commit cũ để tiết kiệm tài nguyên. Lượt cũ nên có `execution_status=canceled`; lượt mới phải chạy đủ các bước bắt buộc trên **commit mới**. Không chuyển report của lượt cũ thành bằng chứng cho bản mới.

Một lượt canceled có thể đã ghi alert đáng chú ý: giữ bằng chứng và thông báo người chịu trách nhiệm nếu cần, nhưng **không dùng lượt bị hủy để xác nhận quality gate của release hiện tại**.

### 7.3. Hủy an toàn

Khi hủy active scan, bảo đảm không còn request không mong muốn tiếp tục chạy, không để test fixture ở trạng thái không thể phục hồi và có người sở hữu việc dọn dữ liệu. Hủy CI job không đồng nghĩa mọi request server đang xử lý được hoàn nguyên; kiểm tra trạng thái ứng dụng thử nghiệm nếu kịch bản có side effect.

## 8. Nhận diện lỗi công cụ (*tool error*)

### 8.1. Các nhóm lỗi kỹ thuật

| Nhóm | Triệu chứng | Cách xác minh và khắc phục |
| --- | --- | --- |
| **Khởi động** | Không chạy được ZAP, cổng proxy bận, binary/add-on thiếu | Xem log khởi động, version, dependency, cấu hình runner |
| **Tài nguyên** | Container hết bộ nhớ, CPU quá tải, đĩa đầy | Đối chiếu event OOM, quota/limits, kích thước scan và log hệ thống |
| **Kết nối mạng** | DNS lỗi, proxy/TLS sai, route staging không tới được | Xác minh URL/CA/proxy, quyền truy cập và tình trạng target |
| **Xác thực/cấu hình** | Script auth báo exception, token thiếu, API import không parse được | Tách tool config error khỏi lỗi ứng dụng, kiểm tra fixture và cấu hình |
| **Add-on/scan job** | Exception khi spider/active scan, scanner không trả tiến trình | Ghi exception, job ID, phiên bản add-on, tái hiện trong môi trường được phép |
| **Report/artifact** | Không ghi được JSON/HTML/SARIF, file hỏng hoặc không đọc được | Kiểm tra đường dẫn, quyền ghi, dung lượng, định dạng và liên kết run |
| **CI integration** | Tool chạy nhưng job wrapper chết, sai mapping exit code | Kiểm tra wrapper, runner, event, timeout và chính sách exit |

**Không phải mọi HTTP `500` từ ứng dụng là lỗi ZAP.** HTTP `500` có thể là **bằng chứng cần điều tra của ứng dụng**; ZAP vẫn có thể hoàn thành lượt quét. Ngược lại, ZAP tự crash là lỗi công cụ dù ứng dụng đích không có lỗi.

### 8.2. Tool error và partial coverage có thể cùng xảy ra

Nếu spider hoàn thành, active scan chạy một nửa rồi add-on crash:

```yaml
execution_status: "tool_error"
coverage_status: "partial"
last_completed_job: "spider"
interrupted_job: "active_scan"
technical_cause: "scanner add-on exception"
security_gate: "not_evaluated"
```

Đừng chỉ ghi `partial` và bỏ đi lỗi kỹ thuật, vì người vận hành sẽ không biết phải **sửa scanner** trước khi chạy lại.

### 8.3. Khi nào phải retry?

Retry hợp lý cho lỗi tạm thời: runner bị mất mạng ngắn, container bị thu hồi, hoặc sự cố hạ tầng đã được khắc phục. Nhưng:

- Không retry vô hạn trên cùng một cấu hình sai.
- Không retry active scan gây side effect mà thiếu cơ chế reset fixture.
- Không gộp kết quả hai run trên các commit hoặc session khác nhau như một scan duy nhất.
- Sau retry, đối chiếu run ID/commit/context và xuất artifact mới; giữ lịch sử nguyên nhân lỗi của lần trước.
- Những sự cố do **scanner phát hiện một alert High** không phải lý do retry công cụ để “được kết quả xanh”.

## 9. Đọc ZAP đúng cách: log, tiến trình, báo cáo và exit code

### 9.1. Cần phân biệt lớp phát ra trạng thái

ZAP có thể được dùng qua **Desktop UI, API, Automation Framework, packaged scan scripts** (chẳng hạn baseline) hoặc một wrapper/container CI tự viết. Mỗi lớp có cách log, mã thoát và quy ước khác nhau. Không nên lấy một mã exit rồi quy đổi toàn bộ sang bốn trạng thái mà **không đọc hợp đồng của script/runner phiên bản đang dùng**.

| Nguồn dữ liệu | Có thể cho biết | Không đủ để khẳng định |
| --- | --- | --- |
| **Process/container exit code** | Tiến trình kết thúc theo quy ước của công cụ hoặc hệ điều hành | Toàn bộ endpoint/role đã được quét |
| **Log ZAP và automation jobs** | Job nào bắt đầu/kết thúc, exception, timeout, cancel, cảnh báo | Chắc chắn không còn route chưa khám phá |
| **Scanner progress/status** | Spider/active scan đạt trạng thái kết thúc cho job đang theo dõi | Full coverage ứng dụng |
| **Passive scan queue** | Còn response đang chờ xử lý hay không | Mọi request/operation quan trọng đều đã được tạo |
| **HTML/JSON report** | Alert, evidence và đôi khi thông tin scan được xuất | Bằng chứng mọi job hoàn tất hoặc target đúng build |
| **CI event timeline** | Job được hủy, timeout hoặc bị thay thế; runner lỗi | Một alert của ứng dụng có thật hay sai |
| **Coverage inventory** | Route–method–role–journey nào phải được kiểm tra | Kết luận lỗi nếu thiếu bằng chứng kiểm tra thực tế |

### 9.2. Mã thoát không đồng nghĩa scan status

Các packaged scripts và wrapper có thể dùng exit code để biểu thị **kết quả alert theo ngưỡng** (WARN/FAIL), lỗi thực thi hoặc trường hợp khác. Vì vậy:

- **Exit code 0** có thể biểu thị hoàn thành theo quy ước script, nhưng vẫn cần kiểm tra target, auth và coverage.
- **Exit code khác 0** có thể do finding vượt quality gate, không nhất thiết ZAP bị crash.
- **Exit code khác 0** cũng có thể do thiếu quyền ghi báo cáo, lỗi môi trường hoặc cancel; cần xem log và event.
- **Không hard-code** quy tắc “mọi exit code 1 là tool error” nếu script đang dùng định nghĩa code đó là lỗi bảo mật tìm thấy.
- Một pipeline có `continue-on-error` hoặc wrapper nuốt exit code có thể xanh dù scanner gặp lỗi; phải kiểm tra artifacts và trạng thái thực.

Tương tự, log dòng “scan completed” chỉ có nghĩa theo **job** đã in dòng đó; cần đối chiếu với toàn bộ job được xác định bắt buộc.

### 9.3. Kiểm tra API progress có giới hạn

Khi điều phối ZAP qua API, nhóm có thể đọc trạng thái spider/active scan theo scan ID, theo dõi hàng đợi passive scanning và dùng timeout rõ ràng. Tuy nhiên **không giả định một giá trị `100` duy nhất là toàn bộ scan đã xong**: passive queue có thể còn dữ liệu, hoặc một job mới vẫn tiếp tục gửi request.

Nên ghi:

```text
run_id
target_origin + commit/build
job_id + job_type
job_started_at / job_finished_at
job_progress / terminal_reason
passive_queue_after_last_request
auth_health_check_result
alerts_summary + rule policy
report_path + report_validation
ci_cancel_event / runner_error
```

## 10. Ví dụ chạy ZAP baseline trong môi trường được phép

Ví dụ với runner Linux có Docker, thư mục làm việc được phép ghi và đích **staging do nhóm sở hữu**:

```bash
# Ví dụ minh họa ZAP packaged baseline scan.
# Chỉ chạy khi staging.learning.example.test nằm trong phạm vi được phê duyệt.
docker run --rm \
  -v "$PWD":/zap/wrk/:rw \
  -t ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.learning.example.test \
  -J zap-baseline.json \
  -r zap-baseline.html
```

**Ý nghĩa và giới hạn:**

- `zap-baseline.py` thường được dùng để **khám phá một phạm vi web giới hạn và phân tích thụ động** các response quan sát được; không được hiểu đây là lượt **active scan toàn diện**.
- Các tùy chọn và cách đóng gói có thể thay đổi theo bản ZAP; phải kiểm tra tài liệu/`-h` của **phiên bản đã chọn** trước khi đưa lệnh vào production pipeline.
- Việc image không cố định digest/phiên bản làm giảm khả năng tái hiện giữa các lần chạy. Pipeline tổ chức nên quản lý version/image digest và chính sách nâng cấp.
- Nếu không có quyền ghi vào `/zap/wrk`, không có kết nối target hoặc container bị hủy, có thể không có report hợp lệ.
- Report tồn tại và chứa `0 alerts` vẫn chưa chứng minh spider đã khám phá mọi route bảo vệ, đặc biệt khi không cấu hình authentication hoặc API import.

Đối với active scan trên staging, chỉ thêm bước khi có **phê duyệt phạm vi, chính sách an toàn, dữ liệu fixture và cách hoàn nguyên**. Không tự động thay baseline bằng quét chủ động trên production chỉ để tăng coverage.

### 10.1. Phân biệt baseline hoàn tất với full DAST plan

Nếu kế hoạch đợt quét chỉ yêu cầu baseline công khai:

```text
J01 target check       COMPLETED
J02 public spider      COMPLETED
J03 passive scan wait  COMPLETED
J04 report             COMPLETED
Active scan            NOT_APPLICABLE_BY_PLAN
Execution             COMPLETED
Coverage              PUBLIC_BASELINE_ONLY
```

Nếu kế hoạch còn yêu cầu authenticated API và active scan thì **cùng kết quả baseline trên không thể dùng thay**. Trạng thái completed chỉ có nghĩa các job của **kế hoạch baseline** hoàn tất.

## 11. Quy trình phân loại kết thúc run có tính kiểm toán

### 11.1. Thứ tự đặt câu hỏi

1. **Có cancel event được xác nhận không?** Nếu có, ghi `canceled`; giữ lại coverage/finding đã quan sát và nguyên nhân dừng.
2. **Có tool/runner error làm mất khả năng hoàn tất không?** Nếu có, ghi `tool_error` (và coverage partial/unknown tương ứng).
3. **Tất cả job bắt buộc có kết thúc hợp lệ không?** Nếu không, ghi `partial`, nêu rõ job và lý do.
4. **Nếu tất cả job bắt buộc đã hoàn tất**, ghi `completed` cho execution.
5. **Độc lập với bước 4**, kiểm tra coverage và authentication/target health.
6. **Độc lập với các bước trên**, đánh giá alerts và kết quả xác minh theo security policy.

Trường hợp cùng lúc có cancel và error cần lưu **timeline** để chọn primary cause có chứng cứ: lỗi công cụ xảy ra trước rồi người vận hành hủy cleanup khác với người dùng hủy hợp lệ trước khi tool ghi lỗi do bị ngắt. Không dùng một quy tắc ưu tiên cứng làm mất thông tin thực tế.

### 11.2. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Run kết thúc / mất liên lạc"] --> B{"Có bằng chứng cancel?"}
    B -->|"Có"| C["Execution: canceled"]
    B -->|"Không"| D{"Có tool/runner error gây thất bại?"}
    D -->|"Có"| E["Execution: tool_error"]
    D -->|"Không"| F{"Mọi required job xong hợp lệ?"}
    F -->|"Không"| G["Execution: partial"]
    F -->|"Có"| H["Execution: completed"]
    C --> I["Đánh giá coverage thực tế"]
    E --> I
    G --> I
    H --> I
    I --> J["Đánh giá auth/scope + findings"]
    J --> K["Kết luận gate và hành động tiếp theo"]
```

### 11.3. Pseudocode phân loại (không phụ thuộc CLI)

```text
classify_run(run):
    assert run.scope_and_plan_were_recorded

    if run.has_confirmed_cancel_event:
        execution = CANCELED
    else if run.has_fatal_tool_or_runner_error:
        execution = TOOL_ERROR
    else if not all_required_jobs_completed_with_evidence(run):
        execution = PARTIAL
    else:
        execution = COMPLETED

    coverage = evaluate_route_method_role_journey_coverage(run)
    auth_health = evaluate_authenticated_targets(run)
    findings = triage_observed_alerts(run)

    # SECURITY PASS không được suy ra từ exit code hoặc 0 alert.
    return execution, coverage, auth_health, findings
```

Chức năng `all_required_jobs_completed_with_evidence` phải biết job nào **required/optional/not applicable**, có kết quả hợp lệ hay timeout, passive queue đã xử lý phần được quan sát chưa và report gắn đúng run không. Đây là pseudocode nhằm làm rõ tư duy; không phải bộ xử lý trạng thái ZAP được cung cấp sẵn.

## 12. Chứng cứ tối thiểu cho mỗi trạng thái

### 12.1. Bảng kiểm chứng

| Trạng thái | Cần lưu ít nhất | Không được suy ra |
| --- | --- | --- |
| **Completed** | Plan ID, target/build, job checklist đủ, log hoàn tất, report hợp lệ, thời gian | Tất cả role/route đã an toàn |
| **Partial** | Job đã xong, job thiếu, giới hạn/timeout, phần scope thực sự đã chạy | “Không có High” trên phần chưa chạy |
| **Canceled** | Cancel event, nguồn, thời điểm, job gián đoạn, artifact còn lại | Chỉ số alert là kết quả release đầy đủ |
| **Tool error** | Exit/event/log lỗi, môi trường/phiên bản, stack/exception đã khử nhạy cảm, ảnh hưởng đến job | Một response HTTP `500` là lỗi scanner |

**Không ghi token, cookie, mật khẩu hoặc dữ liệu học viên thật** vào log/metadata/report được chia sẻ. Đường dẫn artifact và request tham chiếu cần có quyền truy cập; nếu log lỗi có thể chứa URL kèm secret, phải biên tập/ẩn dữ liệu trước khi chia sẻ.

### 12.2. Mẫu metadata độc lập với report ZAP

```yaml
assessment:
  id: "DAST-EXAMPLE-RUN-042"
  service: "learning-api-example"
  environment: "staging"
  commit: "commit-under-test"
  plan_id: "authenticated-api-baseline-v1"
  approved_scope: "staging.learning.example.test"
execution:
  status: "partial"
  start: "2026-12-07T02:00:00Z"
  end: "2026-12-07T02:10:00Z"
  termination_reason: "time_budget_reached"
  canceled_by: null
  fatal_tool_error: false
jobs:
  - id: "J01"
    name: "target-and-auth-health"
    required: true
    state: "completed"
  - id: "J02"
    name: "api-import"
    required: true
    state: "completed"
  - id: "J03"
    name: "authenticated-spider"
    required: true
    state: "partial"
    reason: "time_budget"
  - id: "J04"
    name: "passive-scan-wait"
    required: true
    state: "not_completed"
coverage:
  status: "partial"
  required_cases: 18
  verified_cases: 7
  uncovered_cases: 11
  authenticated_access: "verified-for-student-only"
findings:
  confirmed: 0
  suspected: 2
  not_evaluated_for_uncovered_scope: true
artifacts:
  report_json: "zap-report-sanitized.json"
  report_validated: true
security_gate: "not_evaluated"
follow_up:
  owner: "appsec-team"
  action: "rerun-with-authenticated-fixtures-and-sufficient-budget"
```

Thông tin trên **hoàn toàn minh họa**. `report_validated: true` chỉ chứng minh file có thể đọc, không đủ để chuyển trạng thái execution thành completed.

## 13. Thiết kế quality gate CI/CD theo hai trục độc lập

### 13.1. Phân biệt gate vận hành và gate bảo mật

| Execution / Coverage | Findings | Hành vi CI/CD hợp lý |
| --- | --- | --- |
| Completed, coverage đạt yêu cầu | Không có finding vượt ngưỡng | Có thể đạt quality gate, **trong phạm vi đã công bố** |
| Completed, coverage đạt yêu cầu | Finding đã xác minh vượt ngưỡng | **Security gate failed**, tạo việc sửa; công cụ không bị coi là lỗi |
| Completed, coverage thiếu | Không có alert | **Coverage gate failed/incomplete**, bổ sung test hoặc scope |
| Partial | Có hoặc không có alert | **Scan incomplete**, không phát hành chỉ dựa vào report đó |
| Canceled | Có hoặc không có alert | **Canceled / not evaluated**, chạy lại trên commit cần phát hành |
| Tool error | Chưa có kết quả tin cậy | **Infrastructure/tool gate failed**, sửa cấu hình rồi chạy lại |

Nếu một run lỗi vẫn chứa cảnh báo đáng chú ý, báo cáo finding để triage nhưng **không dùng run đó làm chứng nhận toàn bộ ứng dụng đạt kiểm tra**.

### 13.2. Không gộp exit code với lỗ hổng

Pipeline cần tách:

```text
scanner_process_result       = technical execution signal
scanner_policy_findings      = alert/rule classification
plan_job_completion          = mandatory steps finished?
authentication_verification  = did we scan intended roles?
coverage_validation         = expected scenarios exercised?
release_security_decision    = policy over verified evidence
```

Một script có thể kết thúc bằng nonzero code do **một alert được rule chấm là FAIL**. Nếu CI gắn trường hợp đó thành tool_error, nó làm mờ sự khác biệt giữa **ứng dụng có vấn đề** và **scanner không chạy được**. Ngược lại, nếu wrapper luôn `exit 0` để không làm đỏ pipeline, nó có thể giấu tool error. Cần đọc hợp đồng exit của đúng cách chạy ZAP mà nhóm sử dụng.

### 13.3. Lưu đồ gate theo hướng “fail visibly”

```mermaid
flowchart TD
    A["CI chạy DAST trên staging"] --> B{"Execution có hoàn tất?"}
    B -->|"Canceled / Tool error / Partial"| C["Không đánh dấu Security PASS<br/>ghi nguyên nhân + owner"]
    B -->|"Completed"| D{"Coverage và auth đủ?"}
    D -->|"Không"| E["Coverage incomplete<br/>bổ sung fixture/role/test"]
    D -->|"Có"| F{"Có finding vượt policy?"}
    F -->|"Có"| G["Security FAIL<br/>triage/sửa/test lại"]
    F -->|"Không"| H["PASS trong phạm vi kiểm tra"]
```

**Không nhất thiết mọi trạng thái đều phải chặn toàn bộ hoạt động của tổ chức**: quyết định phát hành cuối cùng phụ thuộc chính sách, độ nhạy dịch vụ, ngoại lệ được phê duyệt và kiểm soát bù trừ. Nhưng một run incomplete phải được hiển thị **rõ ràng là incomplete**, không được tô xanh như một kết quả bảo mật đạt.

## 14. Các kịch bản điển hình trong cùng một ứng dụng

Giả sử dịch vụ học tập staging có 16 tổ hợp route–method–role–journey cần kiểm tra.

### Tình huống A — Hoàn tất đúng kế hoạch, nhưng có lỗi

- Target và tài khoản mẫu được xác minh đúng.
- J01–J08 bắt buộc đã hoàn tất, report hợp lệ.
- Có 16/16 ca được thực thi với assertion; một lỗi phân quyền được xác nhận.

**Kết luận:** `execution=completed`, `coverage=sufficient`, `security_gate=failed`. Không gọi `tool_error` chỉ vì tìm thấy lỗi.

### Tình huống B — Chỉ quét được bề mặt công khai

- ZAP tự chạy xong spider và passive scan, tạo report 0 High.
- Authenticated API nằm trong plan nhưng login script lỗi hoặc tài khoản test hết hạn; 5/16 ca có bằng chứng.

**Kết luận:** nếu auth là **bước bắt buộc chưa hoàn thành**, `execution=partial` hoặc `tool_error` tùy nguyên nhân xác minh; `coverage=blocked/partial`. Nếu plan chỉ bao gồm quét công khai, execution của **public baseline** có thể completed, nhưng **không đủ cho acceptance criteria** của authenticated API.

### Tình huống C — Run bị hủy do PR cập nhật

- J01–J04 hoàn thành, active scan đang chạy thì CI hủy do có commit mới.
- Có một alert cần xem xét, nhưng report đầy đủ chưa sinh.

**Kết luận:** `execution=canceled`, `coverage=partial`, ghi commit cũ và cancel event. Chạy lại trên commit mới, vẫn có thể giữ alert cũ để triage.

### Tình huống D — Container gặp lỗi tài nguyên

- Spider đã hoàn thành, active scan bắt đầu.
- Runner báo OOM, process bị kết thúc bất thường; có log và report trung gian.

**Kết luận:** `execution=tool_error`, `coverage=partial/unknown`, `security_gate=not_evaluated`. Sửa memory limit hoặc giảm workload theo chính sách trước khi quét lại.

### Tình huống E — Tool chạy tốt, nhưng quét sai đích

- ZAP chạy xong, report hợp lệ, không alert.
- Target là môi trường thử nghiệm cũ hoặc host ngoài phạm vi được phê duyệt.

**Kết luận:** không chấp nhận run để đánh giá **release đích**; `target_health=failed` hoặc `invalid_scope` trong metadata, không được dùng báo cáo làm bằng chứng. Nếu có dấu hiệu quét ngoài phạm vi, dừng và xử lý theo quy trình được phép. Việc scanner kết thúc bình thường không làm kết quả hợp lệ cho mục tiêu khác.

## 15. Cách phân biệt false positive, false negative và chạy dở

| Tình huống | Có phải FP/FN? | Phân loại đúng bước đầu |
| --- | --- | --- |
| ZAP báo lỗ hổng nhưng kiểm tra mã/hành vi chứng minh kiểm soát loại bỏ nguy cơ | **Có thể FP**, sau khi xác minh | Finding false positive, execution có thể vẫn completed |
| Lỗ hổng nằm trong route ZAP chưa khám phá | Không tự suy ra FN của một rule đã chạy | **Coverage gap** hoặc run partial |
| Tool crash trước khi kiểm tra endpoint | Không đánh giá được độ chính xác phát hiện | **Tool error**, không kết luận không có lỗ hổng |
| Run bị hủy trước active scan | Không có ground truth cho phần chưa chạy | **Canceled + partial coverage** |
| DAST đã kiểm tra đúng endpoint/điều kiện, lỗi có bằng chứng từ kiểm thử khác nhưng rule dự kiến không báo | **Có thể FN của rule/kỹ thuật cụ thể** | Điều tra input, model/rule và test case |
| DAST báo `500` và suy luận injection, nhưng server lỗi vì dữ liệu fixture hỏng | Cần xác minh nguyên nhân | `Suspected` cho đến khi có bằng chứng |

**Điểm trọng tâm:** thiếu phát hiện vì scanner **không chạy** khác với lỗi phát hiện của scanner **đã chạy trong đúng điều kiện**. Không đưa những trường hợp quét chưa tới mục tiêu vào mẫu thống kê **true negative** hoặc **false negative** mà không có định nghĩa và bằng chứng phù hợp.

## 16. Bài thực hành: phân loại bốn log scan giả định

Cho một plan gồm các bước bắt buộc: `target-check`, `auth-check`, `api-import`, `spider`, `passive-scan-wait`, `report`. `active-scan` **không bắt buộc trong đợt baseline này**.

### Log 1

```text
target-check: done
auth-check: done
api-import: done
spider: done
passive-scan-wait: done (queue empty after final request)
report: done
alerts-high: 1
ci-cancel-event: none
fatal-tool-error: none
```

**Đáp án:** `completed` về thực thi. Cảnh báo High cần triage và có thể làm security gate fail; không phải tool error. Còn cần đánh giá coverage role/route để quyết định có đạt yêu cầu release không.

### Log 2

```text
target-check: done
auth-check: done
api-import: done
spider: stopped at configured time budget
passive-scan-wait: skipped
report: done (intermediate)
alerts-high: 0
ci-cancel-event: none
fatal-tool-error: none
```

**Đáp án:** `partial`. Report có thể hữu ích cho phần đã thấy, nhưng 0 High không chứng minh scope được kiểm tra đầy đủ. Cần điều chỉnh time budget/fixture/target để đạt điều kiện plan.

### Log 3

```text
target-check: done
auth-check: done
api-import: done
spider: running
ci-cancel-event: superseded-by-new-commit
scanner-process: terminated after cancel
report: absent
```

**Đáp án:** `canceled` với coverage chưa đủ. Ghi commit bị hủy và chạy lại cho commit mới. Không gọi tool error chỉ vì process dừng sau sự kiện cancel.

### Log 4

```text
target-check: done
auth-check: done
api-import: done
spider: started
scanner-process: crashed
runner-event: out-of-memory
ci-cancel-event: none
report: incomplete
```

**Đáp án:** `tool_error` với coverage partial/unknown. Kiểm tra giới hạn memory/add-on và chạy lại sau khi khắc phục. Đừng ghi `passed` hay suy ra không có lỗ hổng.

### Câu hỏi mở rộng

1. **Nếu log 1 chỉ có 3/20 endpoint authenticated reachable thì sao?** Execution của plan có thể completed, nhưng `coverage=partial` và không đáp ứng tiêu chí release nếu 20 endpoint là bắt buộc.
2. **Nếu log 2 có alert High được xác minh thì sao?** Vẫn là partial về thực thi; alert đã xác minh vẫn cần sửa, không được bỏ qua vì run dở.
3. **Nếu log 3 có exception sau lệnh cancel thì sao?** Xem timeline để xác định exception là hậu quả dừng hay lỗi có trước; ghi cả hai sự kiện, không gộp tùy tiện.
4. **Nếu log 4 có report JSON đọc được thì sao?** Điều đó không xóa lỗi OOM, vẫn không chứng minh scan hoàn tất.
5. **Nếu packaged script trả exit code khác 0 vì một rule WARN/FAIL thì sao?** Đọc quy ước exit code của script thực tế và phân tách `security finding` khỏi `tool execution`.

## 17. Checklist trước khi công bố kết quả DAST trong CI/CD

- [ ] Plan của đợt quét có target, build/commit, scope được phê duyệt và loại scan.
- [ ] Có danh sách từng job bắt buộc/optional/not applicable cùng điều kiện hoàn tất.
- [ ] ZAP khởi động và kết nối đúng đích; không vô tình quét login page hoặc môi trường khác.
- [ ] Authentication được xác minh bằng tài khoản test có vai trò và dữ liệu đúng.
- [ ] API import, spider, passive scan và active scan (nếu bắt buộc) có dấu vết bắt đầu/kết thúc.
- [ ] Hàng đợi passive đã được xử lý đúng sau request cuối thuộc kế hoạch.
- [ ] Không suy diễn `100% spider` thành `100% route–method–role–journey coverage`.
- [ ] Không suy diễn file report tồn tại hoặc exit code 0 thành completed.
- [ ] Có timeline và nguồn nếu run bị hủy, timeout, crash hoặc mất kết nối.
- [ ] `Execution status`, `coverage status`, `auth/target health` và `findings` được ghi riêng.
- [ ] Các cảnh báo đã xác minh vẫn được xử lý kể cả khi run canceled/partial/tool_error.
- [ ] Các case chưa kiểm tra được ghi `not-tested`/`blocked`, không coi như true negative.
- [ ] Exit code theo đúng công cụ/wrapper được giải nghĩa trước khi đặt quality gate.
- [ ] Retry có kiểm soát, không lặp vô hạn, không làm hỏng dữ liệu fixture hoặc trộn run/commit khác nhau.
- [ ] Active scan chỉ chạy trên phạm vi được cấp phép, có giới hạn tải và cách phục hồi dữ liệu.
- [ ] Artifacts/report được xác minh, khử cookie/token/dữ liệu cá nhân và lưu đúng quyền.
- [ ] CI/CD phân biệt security gate failed với scan incomplete, canceled và infrastructure/tool error.
- [ ] Báo cáo có owner, nguyên nhân, khoảng trống độ phủ và hành động kiểm chứng tiếp theo.

**Ghi nhớ:** DAST được coi là **hoàn tất** khi những bước bắt buộc của **một kế hoạch xác định** thực sự kết thúc hợp lệ; **một phần** khi chưa làm xong kế hoạch; **bị hủy** khi có sự kiện dừng được xác nhận; và **lỗi công cụ** khi scanner/hạ tầng thất bại về kỹ thuật. Các nhãn đó không thay thế việc đánh giá **độ bao phủ và lỗ hổng**. Chỉ khi tách rõ execution, coverage, authentication và findings, đội DevSecOps mới có thể dùng ZAP cùng Semgrep, CodeQL và kiểm thử API để đưa ra quyết định CI/CD có bằng chứng.
