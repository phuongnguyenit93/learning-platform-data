# Xử lý máy chủ phân tích bất đồng bộ và chờ trạng thái cuối

## 1. Vì sao máy chủ phân tích thường xử lý bất đồng bộ?

Trong continuous inspection, scanner thường chạy trong CI để thu thập source, metadata build, test report và các dữ liệu phân tích khác. Sau khi gửi dữ liệu lên máy chủ, pipeline cần biết kết quả phân tích và quality gate trước khi quyết định có cho phép merge hoặc tiếp tục phát hành hay không.

Ở project nhỏ, máy chủ có thể xử lý yêu cầu ngay trong một lần gọi. Tuy nhiên, phân tích mã thường cần nhiều công việc: giải nén dữ liệu, nhận diện ngôn ngữ, chạy rule, tính measures, cập nhật database, tạo issue và đánh giá quality gate. Project lớn hoặc nhiều pipeline chạy đồng thời có thể khiến công việc kéo dài hơn thời gian một HTTP request nên chờ.

Vì vậy, nhiều nền tảng dùng mô hình **bất đồng bộ (asynchronous processing)**:

1. CI gửi dữ liệu phân tích lên máy chủ.
2. Máy chủ xác nhận đã nhận yêu cầu và trả về mã tham chiếu của task.
3. Task được đưa vào hàng đợi.
4. Worker phía máy chủ lấy task và thực hiện phân tích.
5. CI hoặc một thành phần tích hợp theo dõi trạng thái task.
6. Khi xử lý hoàn tất, máy chủ công bố kết quả và trạng thái quality gate.
7. Pipeline dùng kết quả cuối để quyết định bước tiếp theo.

Điểm quan trọng là **gửi task thành công không có nghĩa phân tích đã hoàn tất**. Pipeline phải đợi đến khi máy chủ xác nhận trạng thái cuối, sau đó mới đọc kết quả gate.

## 2. Các thành phần trong mô hình bất đồng bộ

Một kiến trúc điển hình có các thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| CI runner | Build, test, chạy scanner và điều phối các bước pipeline |
| Scanner/client | Thu thập dữ liệu, đóng gói và gửi báo cáo phân tích |
| Analysis API | Xác thực yêu cầu, nhận dữ liệu và tạo task |
| Task queue | Lưu task đang chờ xử lý và phân phối công việc |
| Analysis worker | Lấy task, chạy rule, tính measures và tạo findings |
| Result store/database | Lưu task state, issues, measures và metadata |
| Quality gate evaluator | Đánh giá kết quả theo điều kiện gate |
| Status API | Cho phép client tra cứu trạng thái task và kết quả |
| Webhook/event service | Gửi thông báo khi task hoặc gate có kết quả mới |
| CI status/check | Hiển thị kết quả và cho phép pipeline tiếp tục hoặc dừng |

Luồng khái niệm:

~~~mermaid
flowchart TD
    A[CI runner] --> B[Scanner thu thập và gửi report]
    B --> C[Analysis API]
    C --> D[Task ID và xác nhận tiếp nhận]
    D --> E[Task queue]
    E --> F[Analysis worker]
    F --> G[Phân tích rule và tính measures]
    G --> H[Result store]
    H --> I[Quality gate evaluator]
    I --> J[Trạng thái cuối và gate result]
    J --> K[Status API]
    J --> L[Webhook / event]
    K --> M[CI polling]
    L --> N[CI callback receiver]
    M --> O[Pipeline quyết định]
    N --> O
~~~

Các sản phẩm có thể gộp API, queue, worker hoặc gate evaluator vào cùng dịch vụ. Sơ đồ mô tả trách nhiệm logic, không khẳng định một triển khai phải có từng máy chủ riêng.

## 3. Phân biệt ba mốc trạng thái quan trọng

Khi tích hợp scanner vào CI, cần tách ba câu hỏi:

1. **Scanner đã gửi dữ liệu thành công chưa?**
2. **Máy chủ đã xử lý xong task chưa?**
3. **Quality gate của kết quả phân tích có đạt không?**

Đây là ba mốc khác nhau.

### 3.1. Scanner submission thành công

Scanner có thể kết thúc với mã thoát thành công khi máy chủ đã nhận dữ liệu hoặc đã tạo task. Kết quả đó chỉ xác nhận bước gửi dữ liệu theo hợp đồng của scanner.

Task vẫn có thể đang chờ queue, đang được worker xử lý hoặc có thể thất bại sau đó do lỗi phân tích.

### 3.2. Server-side task hoàn tất

Máy chủ cần hoàn tất xử lý task: đọc dữ liệu, chạy rule, tính measures, lưu kết quả và thực hiện các bước cần thiết để công bố trạng thái phân tích.

Task có thể kết thúc thành công về mặt kỹ thuật nhưng quality gate vẫn không đạt. Đây không phải lỗi xử lý task; đó là kết quả đánh giá chất lượng.

### 3.3. Quality gate passed hoặc failed

Quality gate được đánh giá trên kết quả phân tích đã được xử lý. Gate có thể passed hoặc failed theo điều kiện như finding mới, coverage hoặc duplication.

Ví dụ:

| Mốc | Kết quả | Ý nghĩa |
|---|---|---|
| Scanner upload | Thành công | Máy chủ đã nhận dữ liệu |
| Server task | Thành công | Phân tích hoàn tất và kết quả được công bố |
| Quality gate | Failed | Kết quả không đáp ứng chính sách chất lượng |

Pipeline phải phân biệt gate failed với task failed. Gate failed thường là một quyết định chất lượng có chủ đích; task failed là vấn đề kỹ thuật khiến không có kết quả phân tích đáng tin cậy.

## 4. Task ID và mối liên hệ với commit

Khi nhận dữ liệu, máy chủ thường trả về một task ID hoặc một mã tham chiếu tương đương. CI cần lưu lại mã này để tra cứu đúng task.

Task ID nên được liên kết với:

- Project hoặc project key.
- Branch và pull request.
- Commit SHA được phân tích.
- Build number hoặc pipeline run ID.
- Thời điểm submit.
- Scanner version và cấu hình liên quan.

Không nên chỉ tra cứu “task mới nhất của project”. Nếu nhiều pipeline chạy đồng thời, task mới nhất có thể thuộc commit khác. Việc dùng sai task có thể khiến PR nhận kết quả gate của một build khác.

Một cách liên kết đáng tin cậy là lưu task ID ngay trong job đang gửi dữ liệu, sau đó truyền nó cho bước wait/poll và bước đọc gate. Mỗi pipeline run phải giữ tham chiếu riêng của mình.

### 4.1. Ví dụ metadata gắn với task

~~~text
project_key: payment-service
branch: feature/new-checkout
pull_request: 482
commit_sha: 8f2c...
pipeline_run: 19027
analysis_task_id: task-abc123
submitted_at: 2026-12-13T10:15:00Z
~~~

Đây là cấu trúc minh họa. Tên trường thực tế phụ thuộc CI và nền tảng phân tích. Không đưa token xác thực hoặc secret vào metadata này.

## 5. Vòng đời và trạng thái của task

Một task bất đồng bộ thường đi qua một số trạng thái. Tên chính xác tùy nền tảng, nhưng có thể quy về các nhóm sau:

| Nhóm trạng thái | Ý nghĩa | CI nên làm gì? |
|---|---|---|
| Submitted / Accepted | Máy chủ đã nhận yêu cầu | Lưu task ID và bắt đầu theo dõi |
| Pending / Queued | Task đang chờ worker | Tiếp tục chờ theo lịch polling |
| In progress / Processing | Worker đang xử lý | Chờ, không submit lại cùng task |
| Success / Completed | Phân tích hoàn tất | Đọc analysis result và quality gate |
| Failed / Error | Xử lý task thất bại | Dừng theo chính sách, thu thập lỗi và chẩn đoán |
| Canceled / Aborted | Task bị hủy | Xác định nguyên nhân và quyết định chạy lại |
| Expired / Unknown | Task không còn được tra cứu hoặc ID không hợp lệ | Kiểm tra retention, task ID và lịch sử pipeline |

Không phải nền tảng nào cũng công bố tất cả trạng thái này. Một số hệ thống chỉ có PENDING, IN_PROGRESS, SUCCESS và FAILED; một số dùng trạng thái riêng cho gate.

### 5.1. Trạng thái trung gian không phải kết quả cuối

Pending, Queued hoặc In progress chỉ cho biết task chưa kết thúc. CI không nên coi chúng là passed hoặc failed.

Nếu pipeline tiếp tục ngay sau khi nhận Accepted, có thể bước deploy chạy trước khi quality gate được đánh giá. Nếu pipeline dừng ngay khi thấy In progress, mọi phân tích mất nhiều thời gian đều bị coi nhầm là lỗi.

### 5.2. Success của task chưa chắc gate passed

Task Success thường nghĩa là máy chủ đã xử lý xong. Sau đó CI cần lấy trạng thái gate của đúng analysis. Gate có thể:

- Passed: mọi điều kiện đã cấu hình đều đạt.
- Failed: ít nhất một điều kiện không đạt.
- Not evaluated / no gate: chưa có điều kiện gate hoặc không áp dụng.
- Pending: gate chưa được đánh giá hoặc kết quả chưa được công bố.

Tên trạng thái và thứ tự cập nhật phụ thuộc nền tảng. Client cần dùng API hoặc cơ chế được tài liệu chính thức hỗ trợ để xác định gate cuối.

## 6. Polling: CI chủ động hỏi trạng thái

Polling là cách CI gọi Status API theo chu kỳ để hỏi task đã hoàn tất chưa.

Một chu trình tổng quát:

1. Scanner gửi dữ liệu và nhận task ID.
2. CI gọi endpoint trạng thái với task ID.
3. Nếu task còn pending hoặc processing, CI đợi một khoảng thời gian.
4. CI gọi lại Status API.
5. Khi nhận trạng thái cuối, CI thoát vòng lặp và xử lý kết quả.
6. Nếu quá thời gian chờ tối đa, CI kết thúc theo chính sách timeout.

Pseudo-code minh họa:

~~~text
task_id = submit_analysis(report)

deadline = now() + MAX_WAIT

while now() < deadline:
    task = get_task_status(task_id)

    if task.status == SUCCESS:
        gate = get_quality_gate(task.analysis_id)
        handle_gate(gate)
        exit

    if task.status in [FAILED, CANCELED]:
        fail_pipeline_with_task_error(task)

    sleep(POLL_INTERVAL)

fail_pipeline_with_timeout(task_id)
~~~

Đây là logic khái niệm, không phải API hoặc cú pháp dùng chung cho mọi sản phẩm.

### 6.1. Chọn khoảng polling hợp lý

Polling quá thường xuyên làm tăng tải cho Status API và CI runner mà không làm worker xử lý nhanh hơn. Polling quá thưa làm tăng độ trễ phát hiện kết quả cuối.

Có thể dùng khoảng chờ tăng dần (backoff), ví dụ:

| Lần kiểm tra | Khoảng chờ đề xuất |
|---|---:|
| 1 | 5 giây |
| 2 | 10 giây |
| 3 | 15 giây |
| Các lần tiếp theo | Tối đa 20–30 giây |

Giá trị thực tế cần theo SLA của nền tảng, thời gian phân tích điển hình và giới hạn API. Nếu máy chủ trả về Retry-After, client nên tôn trọng hướng dẫn đó.

### 6.2. Tránh busy polling

Không nên gọi API liên tục trong vòng lặp không có sleep hoặc dùng khoảng chờ quá nhỏ. Busy polling gây:

- Tăng số request không cần thiết.
- Tạo tải lớn khi nhiều job chạy đồng thời.
- Tăng khả năng bị rate limit.
- Làm log pipeline khó đọc.
- Không rút ngắn thời gian xử lý phía server.

Hãy ghi trạng thái khi có thay đổi hoặc theo chu kỳ đủ thưa, thay vì in log ở mỗi vòng lặp với tần suất cao.

## 7. Webhook và event: máy chủ chủ động thông báo

Webhook là cách máy chủ gửi thông báo đến một endpoint khi task hoàn tất hoặc gate có kết quả. So với polling, webhook có thể giảm số lần gọi Status API và giảm độ trễ khi có sự kiện.

Luồng tổng quát:

~~~mermaid
sequenceDiagram
    participant CI as CI runner
    participant API as Analysis API
    participant Q as Queue/Worker
    participant WH as Webhook receiver
    CI->>API: Submit report
    API-->>CI: Task ID
    API->>Q: Enqueue task
    Q->>Q: Process analysis
    Q->>WH: Notify task completion
    WH->>CI: Deliver event / update check
    CI->>API: Fetch final result and gate
    API-->>CI: Task result + gate status
~~~

Webhook thường cần endpoint có thể nhận kết nối từ máy chủ phân tích. Trong nhiều CI hosted, runner chỉ là process tạm thời và không có endpoint inbound ổn định. Khi đó, polling có thể đơn giản hơn hoặc cần một service trung gian nhận webhook và cập nhật trạng thái PR.

### 7.1. Xác thực webhook

Webhook cần được xác thực để tránh một bên không đáng tin gửi sự kiện giả. Tùy nền tảng, có thể dùng:

- Chữ ký HMAC trên payload.
- Secret token trong header.
- Mutual TLS hoặc cơ chế xác thực endpoint.
- IP allowlist như một lớp kiểm soát bổ sung, không phải bằng chứng duy nhất.

Receiver nên kiểm tra chữ ký, timestamp hoặc cơ chế chống replay nếu được hỗ trợ, xác minh event thuộc đúng project/task và xử lý payload theo schema đã công bố.

Không tin payload chỉ vì nó đến được endpoint. Sau khi nhận event, CI có thể gọi Status API bằng task ID để lấy kết quả cuối có thẩm quyền.

### 7.2. Xử lý webhook lặp và sai thứ tự

Webhook có thể được gửi lại nếu máy chủ không nhận được phản hồi xác nhận, hoặc các event đến trễ/sai thứ tự. Receiver nên:

- Xử lý idempotent: cùng event nhận nhiều lần không tạo nhiều hành động khác nhau.
- Dùng event ID hoặc task ID để phát hiện trùng.
- Không chuyển trạng thái từ terminal về processing vì một event cũ.
- Đối chiếu commit SHA và pipeline run.
- Lấy trạng thái mới nhất từ API nếu payload mâu thuẫn hoặc đến trễ.

Webhook là thông báo về sự kiện; API trạng thái có thể là nguồn xác nhận cuối theo thiết kế của sản phẩm.

## 8. Chọn polling hay webhook

| Tiêu chí | Polling | Webhook |
|---|---|---|
| Ai khởi tạo kiểm tra? | CI runner | Máy chủ phân tích gửi event |
| Cần endpoint inbound cho CI? | Thường không | Thường có hoặc cần service trung gian |
| Độ trễ | Phụ thuộc khoảng polling | Thường thấp hơn sau khi task hoàn tất |
| Số request | Nhiều lần gọi status | Ít request status hơn, nhưng có event delivery |
| Vận hành | Dễ triển khai trong job CI | Cần endpoint, xác thực và xử lý retry |
| Khả năng nhận event khi runner kết thúc | Không áp dụng | Cần receiver sống độc lập với runner |
| Trường hợp phù hợp | CI runner tạm thời, tích hợp đơn giản | Nền tảng có event service và receiver ổn định |

Có thể kết hợp cả hai: webhook thông báo nhanh, polling dự phòng khi event không đến trong thời gian quy định. Cần tránh để hai cơ chế tạo hai pipeline hoặc deploy action trùng lặp.

## 9. Thiết lập timeout và giới hạn thời gian chờ

Một pipeline không nên đợi vô hạn. Cần xác định thời gian chờ tối đa dựa trên:

- Thời gian phân tích trung vị và phân vị cao của project.
- Kích thước source và số lượng module.
- Tải queue và số worker của máy chủ.
- SLA của dịch vụ phân tích.
- Timeout tổng của job và pipeline.
- Thời gian còn lại trước deadline của PR hoặc release.

Timeout của bước chờ task phải nhỏ hơn hoặc bằng giới hạn tổng mà CI cho phép, có phần dự phòng cho bước đọc gate và lưu log.

### 9.1. Phân biệt timeout phía client và timeout phía server

- **Client wait timeout:** CI đã hết thời gian chờ; task phía server có thể vẫn đang chạy.
- **Server task timeout:** máy chủ đã hủy hoặc đánh dấu task thất bại vì xử lý vượt giới hạn.
- **HTTP request timeout:** một lần gọi API trạng thái bị chậm; không có nghĩa task đã thất bại.
- **Pipeline timeout:** toàn bộ job hoặc pipeline bị CI kết thúc.

Khi client timeout, không nên mặc định submit lại ngay. Trước tiên hãy tra cứu task ID cũ hoặc xác nhận trạng thái phía server để tránh tạo phân tích trùng.

### 9.2. Khi timeout xảy ra

Ghi lại:

- Task ID.
- Project, commit và pipeline run.
- Thời điểm submit và thời điểm timeout.
- Trạng thái cuối cùng mà CI quan sát được.
- Số lần polling và khoảng chờ.
- HTTP status/error nếu có.
- Link tới log hoặc trang task trên nền tảng.

Sau đó kiểm tra queue delay, worker health, task duration và server error. Nếu task vẫn đang xử lý, chính sách có thể cho phép chờ thêm hoặc theo dõi ngoài pipeline, nhưng không được coi kết quả chưa biết là passed.

## 10. Retry: khi nào có thể thử lại?

Không phải mọi lỗi đều nên retry. Cần phân biệt lỗi tạm thời với lỗi xác định.

| Tình huống | Hướng xử lý |
|---|---|
| HTTP 429 hoặc rate limit | Tôn trọng Retry-After hoặc backoff |
| HTTP 5xx tạm thời khi hỏi status | Retry có giới hạn |
| Lỗi mạng tạm thời | Retry request status với backoff |
| HTTP 401/403 | Kiểm tra token và quyền; không retry liên tục |
| Task ID không tồn tại | Xác minh ID, project và retention |
| Task FAILED do dữ liệu không hợp lệ | Sửa nguyên nhân; không lặp lại cùng dữ liệu |
| Task FAILED do worker/server transient | Theo chính sách retry của nền tảng |
| Gate FAILED | Không retry để tìm trạng thái xanh; xử lý điều kiện chất lượng |
| Task CANCELED | Xác định ai/hệ thống hủy và có cần submit mới không |

### 10.1. Retry polling khác retry submit

Đây là khác biệt quan trọng:

- **Retry polling:** gọi lại API trạng thái cho cùng task ID khi request bị lỗi tạm thời.
- **Retry submit:** gửi lại dữ liệu và có thể tạo một task phân tích mới.

Retry polling thường ít rủi ro hơn nếu request đọc trạng thái là idempotent. Retry submit có thể tạo task trùng hoặc ghi đè trạng thái liên quan nếu client không có idempotency key hoặc cơ chế chống trùng.

Nếu request submit bị timeout sau khi gửi, client không biết server đã nhận task hay chưa. Trước khi gửi lại, hãy dùng cơ chế tra cứu hoặc idempotency mà nền tảng hỗ trợ.

### 10.2. Không retry vô hạn

Mỗi loại retry cần:

- Số lần tối đa.
- Khoảng chờ và backoff.
- Phân loại lỗi có thể retry.
- Log và correlation ID.
- Hành vi cuối khi hết retry.

Retry vô hạn có thể giữ runner và tài nguyên CI trong thời gian dài, đồng thời làm nặng thêm sự cố server đang quá tải.

## 11. Đọc kết quả cuối và xử lý quality gate

Khi task kết thúc thành công, CI cần lấy kết quả gate gắn với đúng analysis hoặc task. Không nên suy ra gate từ mã thoát của scanner hoặc từ việc server task có trạng thái success.

Một trình tự xử lý:

1. Xác nhận task đã ở trạng thái cuối thành công.
2. Lấy analysis ID hoặc mã tham chiếu kết quả.
3. Tra cứu quality gate của analysis đó.
4. Đọc trạng thái gate và các điều kiện không đạt.
5. Ghi kết quả vào PR/check hoặc pipeline summary.
6. Nếu gate passed, tiếp tục theo chính sách.
7. Nếu gate failed, đánh dấu pipeline không đạt và hiển thị nguyên nhân.
8. Nếu gate chưa được đánh giá hoặc không có dữ liệu, xử lý theo chính sách thiếu kết quả.

Ví dụ:

| Task status | Gate status | Diễn giải | Kết quả pipeline thường gặp |
|---|---|---|---|
| SUCCESS | PASSED | Phân tích hoàn tất, điều kiện chất lượng đạt | Tiếp tục |
| SUCCESS | FAILED | Phân tích hoàn tất, có điều kiện không đạt | Fail theo gate |
| FAILED | Không có kết quả | Phân tích không hoàn tất | Fail theo lỗi kỹ thuật |
| CANCELED | Không có kết quả | Task bị hủy | Dừng hoặc chạy lại có kiểm soát |
| SUCCESS | PENDING / UNKNOWN | Kết quả gate chưa sẵn sàng hoặc không tra cứu được | Chờ ngắn có giới hạn hoặc fail theo chính sách |

Tên và khả năng trả trạng thái có thể khác giữa nền tảng. Không tự giả định SUCCESS luôn đi kèm gate result ngay lập tức nếu sản phẩm xử lý gate ở một bước riêng.

### 11.1. Hiển thị lý do gate failed

Một thông báo hữu ích nên nêu:

- Gate status.
- Điều kiện nào không đạt.
- Measure hiện tại và threshold.
- Commit và PR tương ứng.
- Link đến báo cáo chi tiết.

Ví dụ:

~~~text
Quality Gate: FAILED
Commit: 8f2c...
Conditions not met:
- New-code coverage: 72% (required >= 80%)
- New blocker issues: 1 (required = 0)
Analysis: <link tới trang phân tích>
~~~

Đây là nội dung minh họa. Không đưa secret, token hoặc dữ liệu nhạy cảm vào log pipeline.

## 12. Xử lý pipeline chạy đồng thời và kết quả đến trễ

Nhiều commit trong cùng một PR có thể tạo nhiều task. Nếu pipeline không gắn kết quả với commit cụ thể, một task cũ có thể cập nhật trạng thái sau task mới và làm PR hiển thị kết quả sai.

Cần thiết kế để:

- Mỗi lần submit lưu task ID riêng.
- Task liên kết với commit SHA cụ thể.
- PR status/check có thể phân biệt các commit hoặc run.
- Event đến trễ không ghi đè kết quả mới hơn.
- Bước deploy chỉ dùng kết quả của commit/artifact đang được phát hành.
- Job retry không vô tình đọc task của run khác.

Nếu PR có commit mới trong khi task cũ đang chạy, cần xác định chính sách: cho task cũ hoàn tất nhưng không dùng nó để phê duyệt commit mới; hoặc hủy task cũ nếu nền tảng hỗ trợ và điều đó an toàn. Không nên dùng gate của commit cũ để quyết định cho commit mới.

## 13. Chính sách fail-open và fail-closed

Khi máy chủ phân tích không sẵn sàng hoặc kết quả không thể lấy được, pipeline cần một chính sách rõ ràng.

- **Fail-closed:** không cho merge/deploy khi chưa có kết quả phân tích đáng tin cậy. Phù hợp với quy trình có yêu cầu kiểm soát chặt.
- **Fail-open:** cho phép tiếp tục trong một số tình huống gián đoạn dịch vụ, thường đi kèm ngoại lệ, phê duyệt và ghi nhận rủi ro.

Không nên để fail-open xảy ra ngầm chỉ vì script polling bỏ qua lỗi hoặc timeout. Nếu tổ chức cho phép tiếp tục khi dịch vụ phân tích gián đoạn, cần xác định:

- Những branch, project hoặc loại release nào được áp dụng.
- Ai có quyền phê duyệt.
- Thời gian ngoại lệ tối đa.
- Bằng chứng và lý do phải lưu.
- Cách chạy bù phân tích sau khi dịch vụ phục hồi.
- Cách ngăn deploy nếu phát hiện rủi ro nghiêm trọng trong lần quét bù.

Đối với kết quả gate failed, fail-open không nên được dùng như cách bỏ qua điều kiện chất lượng thông thường. Sự cố hạ tầng và vi phạm chính sách chất lượng là hai trường hợp khác nhau.

## 14. Bảo mật và tính tin cậy của luồng tích hợp

Task status và report có thể chứa thông tin về cấu trúc mã, issue, dependency và cấu hình dự án. CI cần bảo vệ cả dữ liệu gửi lên lẫn thông tin trả về.

Các điểm cần kiểm soát:

- Dùng TLS khi truyền dữ liệu và gọi Status API.
- Token scanner chỉ có quyền cần thiết cho project.
- Lưu token trong secret store của CI, không ghi ra log.
- Giới hạn quyền đọc task/result theo project và identity.
- Xác thực webhook và chống replay nếu có.
- Không tin task ID do input bên ngoài cung cấp nếu chưa xác minh quyền truy cập.
- Không đưa report hoặc log có secret vào artifact công khai.
- Ghi nhận ai hoặc pipeline nào đã tạo task và đọc kết quả.

Không nên nhúng credential trong script, repository hoặc URL query string nếu nền tảng hỗ trợ header/token store an toàn hơn.

## 15. Quan sát và chẩn đoán hiệu năng phân tích

Để biết vì sao pipeline chờ lâu, cần phân biệt thời gian ở từng giai đoạn:

- **Upload duration:** thời gian scanner gửi dữ liệu.
- **Queue wait:** thời gian task nằm chờ worker.
- **Processing duration:** thời gian worker thực hiện phân tích.
- **Gate evaluation duration:** thời gian đánh giá điều kiện chất lượng.
- **Result fetch duration:** thời gian CI lấy kết quả cuối.

Các chỉ số vận hành hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Queue depth | Số task đang chờ |
| Queue wait time | Thời gian trước khi worker bắt đầu |
| Task duration | Thời gian xử lý từ bắt đầu đến kết thúc |
| Success/failure rate | Tỷ lệ task hoàn tất và thất bại |
| Timeout rate | Tỷ lệ CI hết thời gian chờ |
| Retry count | Số lần client phải thử lại |
| API latency / 429 rate | Độ trễ và mức rate limit của Status API |
| Webhook delivery latency | Độ trễ từ lúc hoàn tất đến khi receiver nhận event |

Nếu mọi project đều chậm, có thể queue hoặc worker đang quá tải. Nếu chỉ một project chậm, xem kích thước report, số file, rule active và cấu hình build. Nếu upload nhanh nhưng queue wait dài, vấn đề có thể nằm ở năng lực xử lý server hơn là CI runner.

## 16. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Scanner báo thành công nhưng pipeline không có gate | Client chỉ xác nhận upload/task creation | Lấy task ID và chờ trạng thái cuối |
| Pipeline đọc gate quá sớm | Chưa đợi worker hoàn tất hoặc gate chưa được công bố | Poll task rồi mới đọc gate |
| Task cứ ở pending | Queue backlog, worker không hoạt động hoặc task bị kẹt | Kiểm tra queue, worker health và server logs |
| Task processing rất lâu | Project lớn, rule tốn thời gian hoặc worker quá tải | So sánh queue wait và processing duration |
| Status API trả 404 | Sai task ID, task hết retention hoặc thiếu quyền | Kiểm tra metadata và quyền truy cập |
| Status API trả 401/403 | Token hết hạn hoặc scope không đủ | Kiểm tra secret và quyền project |
| Nhiều request 429 | Polling quá thường xuyên hoặc nhiều job đồng thời | Backoff, tôn trọng Retry-After và giảm polling |
| CI timeout nhưng server vẫn chạy | Client timeout ngắn hơn task duration | Tra cứu task cũ trước khi submit lại |
| Pipeline lấy nhầm kết quả | Tra cứu task mới nhất thay vì task ID của run | Truyền task ID và commit SHA theo từng job |
| Webhook không đến | Endpoint không truy cập được, chữ ký sai hoặc delivery thất bại | Kiểm tra receiver, delivery log và cơ chế dự phòng |
| Gate status không rõ sau task success | Gate evaluation chưa xong hoặc API khác nhau | Tra cứu theo analysis ID với giới hạn chờ |
| Task failed do report lỗi | XML/schema, source mapping hoặc metadata không hợp lệ | Xem server task error và xác minh report |

## 17. Ví dụ pipeline tổng quát

Một pipeline có thể chia thành các bước logic như sau:

~~~text
1. Checkout commit và build
2. Chạy test, tạo coverage/test report
3. Chạy scanner và upload dữ liệu
4. Lưu task ID gắn với commit và pipeline run
5. Chờ task server hoàn tất:
   - pending/processing -> đợi và hỏi lại
   - failed/canceled -> dừng với lỗi kỹ thuật
   - success -> lấy analysis result
6. Đọc quality gate:
   - passed -> tiếp tục
   - failed -> dừng và hiển thị điều kiện không đạt
   - unknown/not evaluated -> xử lý theo chính sách
7. Lưu log, link report và trạng thái vào PR
8. Chỉ phát hành artifact gắn với commit đã được kiểm tra
~~~

Pseudo-code minh họa:

~~~bash
set -euo pipefail

# Scanner command and task ID extraction are product-specific.
TASK_ID="$(submit_analysis_and_return_task_id)"

# Poll only the task created by this pipeline run.
wait_for_analysis_task "$TASK_ID" --timeout 15m

# Read the gate for the completed analysis, not the latest project task.
GATE_STATUS="$(read_quality_gate_for_task "$TASK_ID")"

case "$GATE_STATUS" in
  PASSED)
    echo "Quality gate passed"
    ;;
  FAILED)
    echo "Quality gate failed"
    exit 1
    ;;
  *)
    echo "Quality gate result is unavailable"
    exit 2
    ;;
esac
~~~

Đây là pseudo-code để minh họa thứ tự và ranh giới trách nhiệm. Các lệnh submit_analysis_and_return_task_id, wait_for_analysis_task và read_quality_gate_for_task không phải lệnh tiêu chuẩn; cần thay bằng CLI, plugin hoặc API được nền tảng đang dùng hỗ trợ. Với Bash, set -euo pipefail là lựa chọn phổ biến; cú pháp và mã thoát cần được điều chỉnh theo CI thực tế.

## 18. Checklist thiết kế bước chờ trạng thái cuối

### Khi submit task

- [ ] Scanner gửi dữ liệu của đúng project, branch, PR và commit.
- [ ] Client nhận được task ID hoặc mã tham chiếu tương đương.
- [ ] Task ID được lưu cho chính pipeline run hiện tại.
- [ ] Token và metadata nhạy cảm không xuất hiện trong log.

### Khi chờ task

- [ ] Polling chỉ truy vấn task ID đã submit.
- [ ] Trạng thái trung gian được xem là đang chờ.
- [ ] Có sleep, backoff và giới hạn request.
- [ ] Có timeout tổng và log đủ để điều tra.
- [ ] Retry polling được phân biệt với retry submit.
- [ ] Không coi timeout phía client là task server failed nếu chưa xác minh.

### Khi đọc kết quả

- [ ] Chỉ đọc gate sau khi task đã hoàn tất thành công.
- [ ] Gate được liên kết với đúng analysis và commit.
- [ ] Task failed được xử lý như lỗi kỹ thuật.
- [ ] Gate failed được hiển thị như kết quả chất lượng.
- [ ] Gate unknown hoặc không có dữ liệu có chính sách rõ ràng.

### Khi vận hành lâu dài

- [ ] Có correlation ID và log liên kết giữa CI với server.
- [ ] Có giám sát queue, worker, task duration và API latency.
- [ ] Webhook được xác thực và xử lý idempotent nếu sử dụng.
- [ ] Có chính sách cho pipeline chạy đồng thời và event đến trễ.
- [ ] Fail-open/fail-closed được quy định rõ và có phê duyệt.
- [ ] Có cơ chế chạy bù hoặc tra cứu task sau khi timeout.

## 19. Nguyên tắc cần nhớ

Trong mô hình phân tích bất đồng bộ, CI gửi dữ liệu và nhận task ID trước; máy chủ xử lý sau qua queue và worker. Trạng thái Accepted hoặc In progress chỉ cho biết công việc đã được tiếp nhận hoặc đang chạy. Pipeline phải chờ trạng thái cuối, lấy kết quả của đúng task/commit rồi mới đọc quality gate.

Thiết kế bước chờ cần có polling hoặc webhook phù hợp, timeout, backoff, retry có giới hạn, correlation ID và chính sách rõ khi dịch vụ không sẵn sàng. Đặc biệt, cần phân biệt scanner upload thành công, server task hoàn tất và quality gate passed. Khi giữ được ba ranh giới này, CI tránh dùng kết quả cũ, tránh deploy trước khi phân tích xong và đưa ra quyết định nhất quán dựa trên đúng kết quả của commit đang kiểm tra.
