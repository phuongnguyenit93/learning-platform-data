# Phân biệt scanner hoàn tất và máy chủ xử lý kết quả hoàn tất

## 1. Vì sao cần phân biệt hai trạng thái?

Trong quy trình kiểm tra chất lượng mã liên tục, scanner thường chạy trong môi trường commit, pull request (PR) hoặc CI. Scanner đọc mã nguồn, thu thập dữ liệu kiểm thử, áp dụng các rule có liên quan và tạo báo cáo phân tích. Báo cáo sau đó được gửi đến máy chủ chất lượng mã để xử lý và lưu kết quả.

Hai phần việc này có thể diễn ra ở hai tiến trình và hai thời điểm khác nhau. Scanner có thể đã tạo xong báo cáo và gửi báo cáo thành công, trong khi máy chủ vẫn đang xếp hàng hoặc tính toán kết quả. Máy chủ có thể cần thời gian để phân tích báo cáo, đối chiếu quality profile, cập nhật issue và measure, rồi tính quality gate.

Vì vậy, thông báo scanner kết thúc thành công chưa chắc đã có nghĩa là kết quả phân tích cuối cùng đã sẵn sàng. Nếu CI đánh dấu PR đạt ngay khi scanner thoát với mã thành công, pipeline có thể bỏ qua lỗi xử lý phía máy chủ hoặc đọc quality gate của lần phân tích trước.

Để thiết kế pipeline đúng, cần phân biệt:

- **Scanner hoàn tất:** công việc ở phía runner đã hoàn thành theo hợp đồng của scanner. Thông thường, báo cáo đã được tạo và máy chủ đã nhận hoặc chấp nhận yêu cầu xử lý.
- **Máy chủ xử lý hoàn tất:** tác vụ phân tích phía máy chủ đã đi đến trạng thái cuối cùng; kết quả của đúng lần phân tích đã được tính toán và lưu, bao gồm trạng thái quality gate nếu hệ thống có bước này.

Tên trạng thái và hành vi chờ có thể khác nhau giữa các sản phẩm, phiên bản và cấu hình. Cần dựa vào tài liệu của scanner và API của máy chủ đang dùng để xác định chính xác ý nghĩa của mã thoát và phản hồi upload.

## 2. Hai phía đảm nhiệm hai loại công việc

### 2.1. Scanner chạy trong môi trường CI

Scanner thường được cài hoặc tải trong runner của CI. Tùy hệ sinh thái, scanner có thể là CLI độc lập, plugin build hoặc một bước tích hợp với công cụ phân tích. Công việc thường gồm:

1. Đọc cấu hình dự án, branch, commit và thông tin kết nối máy chủ.
2. Xác định phạm vi source cần phân tích và các file bị loại trừ.
3. Thu thập thông tin build, dependency, cấu trúc chương trình hoặc dữ liệu biên dịch nếu cần.
4. Phân tích mã theo khả năng của scanner và rule được cung cấp ở phía client.
5. Đọc báo cáo test, coverage hoặc dữ liệu bổ sung mà pipeline cung cấp.
6. Đóng gói kết quả thành báo cáo theo định dạng mà máy chủ hỗ trợ.
7. Gửi báo cáo và thông tin định danh lần phân tích đến máy chủ.

Khi hoàn thành các bước này, scanner có thể kết thúc tiến trình. Phản hồi cuối cùng thường cho biết thao tác upload có thành công hay không, hoặc trả về mã định danh tác vụ để theo dõi. Một số tích hợp có thể chờ máy chủ xử lý ngay trong cùng bước CI; tích hợp khác kết thúc sau khi gửi báo cáo. Không nên suy ra hành vi này chỉ từ tên lệnh hoặc dòng log “success”.

### 2.2. Máy chủ tiếp nhận và xử lý báo cáo

Máy chủ chất lượng mã thường có các thành phần đảm nhiệm những công việc sau:

- **API tiếp nhận:** xác thực thông tin dự án, quyền truy cập, định dạng báo cáo và dữ liệu gửi lên.
- **Hàng đợi tác vụ:** ghi nhận yêu cầu và đưa tác vụ vào hàng chờ xử lý.
- **Bộ xử lý nền:** đọc báo cáo, áp dụng cấu hình phân tích phía máy chủ, tính toán chỉ số và cập nhật vấn đề.
- **Kho dữ liệu:** lưu kết quả phân tích, lịch sử, issue, measure và trạng thái liên quan.
- **Bộ đánh giá quality gate:** đối chiếu kết quả với điều kiện gate đang áp dụng cho dự án hoặc mã mới.
- **API/trang kết quả:** cung cấp trạng thái tác vụ, kết quả phân tích và quality gate cho CI, giao diện web hoặc tích hợp khác.

Đây là mô hình logic phổ biến. Một sản phẩm có thể gộp các thành phần vào cùng dịch vụ, dùng nhiều worker hoặc có thêm bước lập chỉ mục và đồng bộ dữ liệu. Điều cần quan tâm là việc nhận báo cáo và việc xử lý báo cáo là hai mốc riêng biệt.

## 3. Vòng đời của một lần phân tích

Một luồng tổng quát có thể được mô tả như sau:

```mermaid
sequenceDiagram
    participant CI as CI Runner
    participant Scanner as Scanner
    participant API as Server API
    participant Queue as Task Queue
    participant Worker as Analysis Worker
    participant Store as Result Store
    participant Gate as Quality Gate

    CI->>Scanner: Chạy phân tích cho commit
    Scanner->>Scanner: Đọc mã, build data, test report
    Scanner->>Scanner: Tạo report
    Scanner->>API: Upload report và metadata
    API->>API: Xác thực và tiếp nhận
    API->>Queue: Tạo task
    API-->>Scanner: Chấp nhận upload và trả task ID
    Scanner-->>CI: Tiến trình scanner kết thúc
    Queue->>Worker: Giao task xử lý
    Worker->>Worker: Phân tích report và tính measures/issues
    Worker->>Store: Lưu kết quả của analysis
    Worker->>Gate: Yêu cầu đánh giá gate
    Gate->>Store: Đọc measures và điều kiện gate
    Gate->>Store: Lưu trạng thái gate
    Worker->>Store: Đánh dấu task hoàn tất
    CI->>API: Tra cứu trạng thái theo task ID
    API-->>CI: Task hoàn tất và kết quả gate
```

Sơ đồ thể hiện một cách tổ chức thường gặp. Trong triển khai thực tế, việc tính gate có thể nằm trong worker hoặc dịch vụ riêng; task có thể được đánh dấu hoàn tất sau khi các kết quả cần thiết đã được lưu. CI cũng có thể nhận thông báo qua webhook thay vì tự truy vấn liên tục.

### 3.1. Các mốc cần nhận biết

| Mốc | Thành phần chịu trách nhiệm | Bằng chứng cần có |
|---|---|---|
| Scanner bắt đầu | CI runner | Log lệnh, project key, branch và commit |
| Phân tích cục bộ xong | Scanner | Log hoàn tất các bước phân tích và tạo report |
| Upload được tiếp nhận | Server API | Phản hồi upload hợp lệ, thường kèm task ID hoặc mã tham chiếu |
| Tác vụ được xếp hàng | Server | Task tồn tại với trạng thái chờ hoặc tương đương |
| Máy chủ đang xử lý | Worker/server | Task ở trạng thái đang chạy |
| Kết quả được lưu | Server/store | Analysis ID hoặc bản ghi kết quả tương ứng với task |
| Quality gate được tính | Dịch vụ gate/server | Trạng thái gate của đúng analysis |
| Tác vụ kết thúc | Server | Trạng thái cuối cùng thành công, thất bại hoặc bị hủy |

Không phải hệ thống nào cũng công khai từng mốc. Trong trường hợp chỉ có task ID và trạng thái cuối, CI nên dựa trên hai thông tin đó cùng kết quả gate được liên kết với task.

## 4. Ý nghĩa của “scanner thành công”

Scanner thành công thường chứng minh rằng bước chạy scanner đã hoàn thành theo hợp đồng của công cụ. Tùy công cụ, điều đó có thể bao gồm việc đọc cấu hình, phân tích mã, tạo báo cáo và upload báo cáo thành công.

Nó không tự động chứng minh rằng:

- Máy chủ đã xử lý xong báo cáo.
- Mọi chỉ số và issue đã được cập nhật trong kho kết quả.
- Quality gate của lần phân tích mới đã được tính.
- PR đang hiển thị kết quả thuộc đúng commit hiện tại.
- Các điều kiện quality gate đều đạt.

Ví dụ, scanner upload một report và nhận phản hồi “đã tiếp nhận” cùng task ID. Sau đó worker phía máy chủ bắt đầu xử lý. Nếu worker gặp lỗi khi đọc report, cập nhật dữ liệu hoặc tính toán, scanner có thể đã thoát thành công từ trước nhưng lần phân tích vẫn thất bại.

Một số scanner hoặc plugin có tùy chọn chờ tác vụ phía máy chủ hoàn tất. Khi bật đúng tùy chọn và tài liệu xác nhận, bước CI có thể bao gồm cả thời gian xử lý nền. Tuy nhiên, cần xác minh chính xác tùy chọn đó chờ đến mốc nào: upload được nhận, task xử lý xong hay quality gate có kết quả. Các mốc này không nhất thiết giống nhau.

## 5. Ý nghĩa của “máy chủ xử lý hoàn tất”

Máy chủ xử lý hoàn tất nghĩa là tác vụ phân tích đã đi đến trạng thái cuối cùng theo giao thức của hệ thống. Khi trạng thái cuối là thành công, hệ thống thường đã:

- Đọc và xác thực báo cáo đã tiếp nhận.
- Tính các issue và measure trong phạm vi được hỗ trợ.
- Liên kết kết quả với dự án, branch, pull request hoặc commit tương ứng.
- Lưu kết quả và thông tin định danh lần phân tích.
- Tính quality gate nếu cấu hình và loại phân tích yêu cầu bước đó.

Điểm quan trọng là phải phân biệt **task xử lý thành công** với **quality gate đạt**. Đây là hai kết quả khác nhau:

| Trạng thái xử lý | Quality gate | Cách hiểu |
|---|---|---|
| Thành công | Passed | Phân tích hoàn tất và các điều kiện gate đã đạt |
| Thành công | Failed | Phân tích hoàn tất, nhưng một hoặc nhiều điều kiện gate không đạt |
| Thành công | Không áp dụng/chưa có | Phân tích hoàn tất nhưng loại phân tích hoặc cấu hình không tạo gate tương ứng; cần kiểm tra chính sách CI |
| Thất bại | Không có kết quả đáng tin cậy | Máy chủ không hoàn tất phân tích; cần điều tra lỗi task |
| Đang chờ/đang xử lý | Chưa có kết quả cuối | Chưa được phép kết luận gate đạt hay không đạt |

Quality gate thất bại không có nghĩa scanner hoặc máy chủ bị lỗi. Có thể hệ thống đã xử lý hoàn toàn chính xác và phát hiện chất lượng mã không đáp ứng ngưỡng. Ngược lại, task xử lý thành công không đồng nghĩa gate passed.

## 6. Mô hình trạng thái và các nhánh lỗi

Tên trạng thái phụ thuộc nền tảng, nhưng có thể ánh xạ vào mô hình khái niệm sau:

```mermaid
stateDiagram-v2
    [*] --> ScannerRunning
    ScannerRunning --> ReportReady: Phân tích cục bộ thành công
    ScannerRunning --> ScannerFailed: Lỗi cấu hình hoặc phân tích
    ReportReady --> Uploading
    Uploading --> UploadAccepted: Server tiếp nhận
    Uploading --> UploadFailed: Mạng, xác thực hoặc payload lỗi
    UploadAccepted --> Queued
    Queued --> Processing
    Processing --> ServerSucceeded: Kết quả đã lưu
    Processing --> ServerFailed: Worker xử lý lỗi
    Processing --> Canceled: Task bị hủy
    ScannerFailed --> [*]
    UploadFailed --> [*]
    ServerSucceeded --> [*]
    ServerFailed --> [*]
    Canceled --> [*]
```

Trong mô hình này, `UploadAccepted` chỉ có nghĩa máy chủ đã nhận yêu cầu. Nó chưa phải `ServerSucceeded`. Các tên trong sơ đồ là tên minh họa; khi triển khai, hãy ánh xạ sang giá trị trạng thái thực tế mà API cung cấp.

Các loại lỗi nên được phân loại riêng:

1. **Scanner failure:** thiếu cấu hình, không đọc được source, lỗi build integration, không tạo được report hoặc scanner gặp lỗi cục bộ.
2. **Upload failure:** token không hợp lệ, quyền không đủ, project không tồn tại, payload sai định dạng, giới hạn kích thước hoặc lỗi mạng.
3. **Queue/processing failure:** task được tiếp nhận nhưng không được xử lý, worker hết tài nguyên, report không hợp lệ hoặc lỗi nội bộ phía máy chủ.
4. **Quality gate failure:** tác vụ hoàn tất, kết quả hợp lệ nhưng không thỏa điều kiện chất lượng.
5. **Timeout/unknown:** CI hết thời gian chờ mà chưa quan sát được trạng thái cuối. Đây là trạng thái chưa xác định, không phải bằng chứng gate đạt.

Phân loại đúng giúp nhóm định tuyến sự cố đến đúng nơi: người duy trì pipeline, quản trị máy chủ, nhóm phát triển công cụ hoặc chủ sở hữu mã nguồn.

## 7. CI phải chờ đúng kết quả trước khi quyết định

Một pipeline đáng tin cậy cần thực hiện đủ ba việc: gửi phân tích, theo dõi đúng tác vụ và lấy quality gate của chính lần phân tích đó.

Luồng tổng quát:

1. Chạy scanner cho commit cụ thể.
2. Kiểm tra scanner exit code và xác nhận upload được chấp nhận.
3. Lấy task ID hoặc mã tham chiếu trả về từ lần upload.
4. Poll trạng thái task qua API hoặc chờ webhook đã được cấu hình.
5. Chỉ tiếp tục khi task vào trạng thái cuối.
6. Nếu task thành công, lấy quality gate được liên kết với analysis đó.
7. Đưa kết quả gate vào trạng thái CI: passed thì tiếp tục theo chính sách; failed thì đánh dấu kiểm tra chất lượng không đạt.
8. Nếu task lỗi hoặc hết thời gian chờ, báo trạng thái phân tích không hoàn tất để nhóm xử lý.

Pseudocode minh họa:

```text
task = run_scanner_and_upload(commit_sha)

if task.upload_not_accepted:
    fail_pipeline("Không gửi được báo cáo phân tích")

deadline = now() + configured_timeout

while now() < deadline:
    status = get_server_task_status(task.id)

    if status == "PENDING" or status == "IN_PROGRESS":
        wait_with_backoff()
        continue

    if status == "FAILED" or status == "CANCELED":
        fail_pipeline("Máy chủ không hoàn tất phân tích")

    if status == "SUCCESS":
        gate = get_quality_gate(task.analysis_id)
        if gate == "PASSED":
            pass_quality_check()
        elif gate == "FAILED":
            fail_quality_check()
        else:
            mark_result_inconclusive()

if now() >= deadline:
    mark_result_inconclusive("Hết thời gian chờ xử lý phía máy chủ")
```

Đây là pseudocode, không phải API hoặc cú pháp của một sản phẩm cụ thể. Tên trạng thái, cách lấy `analysis_id` và cách đọc gate phải theo hợp đồng của nền tảng đang tích hợp.

### 7.1. Không dùng mã thoát scanner làm đại diện cho quality gate

Mã thoát của scanner thường phản ánh kết quả chạy tiến trình scanner. Nếu scanner chỉ upload report rồi thoát, mã `0` có thể chỉ chứng minh bước scanner thành công. CI cần bước riêng để chờ server-side task và đánh giá gate.

Nếu công cụ có chế độ chờ quality gate, cần kiểm tra tài liệu cho phiên bản đang dùng và xác minh log cho thấy pipeline thực sự đợi đến khi có kết quả gate. Không nên dựa vào giả định rằng mọi plugin hoặc phiên bản scanner đều có cùng hành vi.

### 7.2. Xử lý timeout theo chính sách rõ ràng

Thời gian xử lý có thể tăng khi máy chủ có nhiều tác vụ, báo cáo lớn, nhiều module hoặc worker thiếu tài nguyên. CI nên có timeout phù hợp và thông báo rõ khi hết hạn.

Khi timeout, có thể giữ pipeline ở trạng thái chưa kết luận, retry truy vấn trạng thái trong giới hạn, hoặc đánh dấu job thất bại theo chính sách fail-closed. Không được tự chuyển sang passed chỉ vì không nhận được phản hồi lỗi. Nếu tổ chức cho phép merge khi hệ thống phân tích tạm thời không khả dụng, đó phải là một chính sách ngoại lệ được phê duyệt và ghi nhận riêng.

### 7.3. Polling cần có giới hạn

Nếu CI tự truy vấn trạng thái, nên:

- Dùng khoảng chờ tăng dần (backoff) hoặc chu kỳ phù hợp với thời gian xử lý bình thường.
- Đặt deadline tổng thể và giới hạn số lần truy vấn.
- Ghi log trạng thái gần nhất và task ID khi timeout.
- Xử lý lỗi mạng tạm thời khác với trạng thái task thất bại.
- Tránh tạo nhiều vòng polling đồng thời cho cùng một task.

Polling quá dày làm tăng tải API và không khiến worker xử lý nhanh hơn. Với hệ thống hỗ trợ webhook, webhook có thể giảm nhu cầu truy vấn liên tục; vẫn cần xác thực nguồn gửi và có cách tra cứu lại khi thông báo bị mất.

## 8. Liên kết kết quả với đúng commit và PR

Một lỗi khó phát hiện là CI chờ nhầm task hoặc đọc nhầm kết quả của lần phân tích trước. Điều này thường xảy ra khi nhiều commit của cùng branch được phân tích gần nhau, nhiều PR dùng chung project hoặc pipeline chạy song song.

Để tránh nhầm lẫn, nên liên kết và lưu các thông tin:

- Task ID do máy chủ trả về sau khi nhận report.
- Analysis ID hoặc mã kết quả được task tạo ra.
- Commit SHA được scanner phân tích.
- Branch hoặc pull request key.
- Project key và môi trường máy chủ.
- Thời điểm upload và thời điểm task hoàn tất.

CI nên truy vấn theo task ID hoặc analysis ID của chính lần chạy hiện tại. Không nên chỉ hỏi “analysis mới nhất của project đã xong chưa?”, vì một pipeline khác có thể vừa tạo analysis mới hơn. Nếu phải truy vấn theo project hoặc branch, cần xác minh commit SHA trong kết quả trước khi dùng gate để quyết định.

Ví dụ: pipeline A phân tích commit `a1b2c3`, pipeline B phân tích commit `d4e5f6` trên cùng branch. Nếu A chỉ đọc kết quả mới nhất, nó có thể vô tình lấy gate của B. Mỗi pipeline cần giữ task ID riêng từ phản hồi upload và dùng mã đó xuyên suốt quá trình chờ.

## 9. Webhook và polling

### 9.1. Polling

Polling là cách CI chủ động hỏi máy chủ về trạng thái task theo chu kỳ. Cách này dễ triển khai và có thể phù hợp với pipeline ngắn, nhưng phải có backoff, deadline và xử lý lỗi mạng.

Ưu điểm:

- CI kiểm soát được thời gian chờ và logic retry.
- Không cần endpoint nhận callback từ bên ngoài.
- Có thể tiếp tục truy vấn sau khi một lần gọi API tạm thời thất bại.

Hạn chế:

- Tạo thêm request trong suốt thời gian chờ.
- Phát hiện hoàn tất chậm hơn chu kỳ polling.
- Có thể gây tải không cần thiết nếu quá nhiều job truy vấn dày.

### 9.2. Webhook

Webhook là thông báo từ máy chủ đến endpoint hoặc tích hợp của CI khi một sự kiện xảy ra, ví dụ task xử lý hoàn tất. Cách này phù hợp khi máy chủ có thể gửi callback và môi trường CI có cơ chế tiếp nhận đáng tin cậy.

Khi dùng webhook, cần:

- Xác thực chữ ký, token hoặc cơ chế xác thực do nền tảng hỗ trợ.
- Kiểm tra task ID và commit/analysis liên quan.
- Xử lý callback trùng lặp theo cách idempotent.
- Không giả định thông báo luôn đến đúng thứ tự hoặc không bị mất.
- Có đường tra cứu trạng thái dự phòng khi callback không đến.

Webhook có thể báo task hoàn tất nhưng CI vẫn cần lấy chi tiết quality gate nếu payload không chứa đầy đủ kết quả. Thông báo “task complete” cũng phải được phân biệt với “gate passed”.

## 10. Kết quả server hoàn tất nhưng giao diện chưa cập nhật

Trong một số kiến trúc, sau khi task xử lý hoàn tất, kết quả còn được đồng bộ sang chỉ mục tìm kiếm, cache, dashboard hoặc hệ thống tích hợp PR. Vì vậy, có thể xuất hiện một khoảng trễ giữa trạng thái task cuối cùng và lúc giao diện hiển thị dữ liệu mới.

Đây là một mốc trình bày khác với xử lý phân tích. Khi gặp tình huống này:

1. Kiểm tra task status và analysis ID qua API chính thức.
2. Xác minh kết quả thuộc đúng commit và branch.
3. Kiểm tra quality gate qua endpoint hoặc tích hợp được khuyến nghị.
4. Nếu API đã có kết quả nhưng UI chưa cập nhật, kiểm tra cache, chỉ mục hoặc quá trình đồng bộ giao diện.
5. Nếu API cũng chưa có kết quả, điều tra task hoặc dịch vụ xử lý nền.

Không nên kết luận server task thất bại chỉ vì dashboard chưa refresh. Ngược lại, không nên dùng một dashboard cũ để khẳng định gate mới đã đạt. CI cần chọn một nguồn trạng thái có hợp đồng rõ ràng và ổn định.

## 11. Chẩn đoán theo triệu chứng

| Triệu chứng | Khả năng cần kiểm tra | Bằng chứng nên thu thập |
|---|---|---|
| Scanner trả lỗi trước upload | Cấu hình, quyền đọc source, build, dependency hoặc lỗi phân tích cục bộ | Exit code, log scanner, commit và cấu hình runner |
| Scanner thành công nhưng không có task ID | Phản hồi upload, phiên bản tích hợp hoặc cách ghi log | HTTP/API response, log upload và project key |
| Có task ID nhưng task chờ lâu | Hàng đợi, tải worker, giới hạn tài nguyên hoặc backlog | Task status, thời gian chờ, độ dài queue nếu có |
| Task chuyển sang failed | Report không hợp lệ, lỗi worker, dữ liệu không tương thích hoặc lỗi máy chủ | Task error detail, server log và task ID |
| Task success nhưng gate failed | Điều kiện gate thực sự không đạt | Analysis ID, gate conditions, issue và measures |
| Gate không có hoặc chưa xác định | Chưa tính gate, loại phân tích không có gate hoặc cấu hình chưa áp dụng | Loại analysis, cấu hình project và API gate |
| CI passed nhưng UI còn kết quả cũ | CI có thể đã đọc nhầm task/gate hoặc UI chưa đồng bộ | Task ID, commit SHA, analysis ID và thời điểm cập nhật UI |
| Timeout nhưng task sau đó thành công | Deadline CI ngắn hoặc polling không theo dõi đủ lâu | Thời gian xử lý, lịch sử polling và timeout cấu hình |

Khi điều tra, cần lưu cả log phía scanner lẫn mã tham chiếu phía server. Chỉ log “scanner success” không đủ để tìm nguyên nhân nếu tác vụ nền bị lỗi.

## 12. Các biện pháp thiết kế để pipeline đáng tin cậy

### 12.1. Dùng định danh xuyên suốt

Tạo một bản ghi hoặc log cho mỗi lần phân tích với task ID, analysis ID, project key, commit SHA, branch/PR và thời gian. Giữ các thông tin này trong log CI để có thể nối kết scanner, API và worker.

### 12.2. Tách ba kết quả của pipeline

Nên phân biệt tối thiểu:

- **Analysis submission:** scanner có gửi được report và server có tiếp nhận không?
- **Server processing:** server có xử lý xong task không?
- **Quality decision:** kết quả cuối có đạt quality gate không?

Ba kết quả này nên được thể hiện riêng trong log hoặc trạng thái job. Nhờ đó, nhóm biết pipeline thất bại vì hạ tầng, vì xử lý phân tích hay vì chất lượng mã.

### 12.3. Bảo đảm retry có kiểm soát

Lỗi mạng có thể khiến CI không nhận được phản hồi dù server đã tiếp nhận report. Nếu chạy lại toàn bộ scanner một cách tùy tiện, hệ thống có thể nhận nhiều task cho cùng một commit. Cần xác định hành vi retry của nền tảng, lưu task ID ngay khi nhận được và kiểm tra trạng thái trước khi gửi lại nếu có thể.

Không nên giả định server tự loại bỏ mọi báo cáo trùng. Nếu có nhiều task cùng commit, CI vẫn phải xác định task nào thuộc pipeline hiện tại và task nào được dùng làm căn cứ quyết định.

### 12.4. Giữ cấu hình phân tích nhất quán

Kết quả có thể khác nhau nếu scanner và server dùng phiên bản không tương thích, quality profile thay đổi giữa các lần chạy hoặc dữ liệu coverage thuộc commit khác. Nên ghi nhận phiên bản scanner, máy chủ, profile, gate và nguồn test report. Khi so sánh kết quả, xác minh các điều kiện đo có tương đương.

### 12.5. Không bỏ qua trạng thái chưa xác định

Nếu task không được tìm thấy, API không truy cập được hoặc timeout xảy ra, pipeline cần thể hiện trạng thái “chưa có kết luận”. Chính sách tổ chức có thể quyết định chặn merge hoặc yêu cầu người có thẩm quyền xử lý ngoại lệ, nhưng trạng thái kỹ thuật chưa xác định không được đổi thành quality gate passed.

## 13. Ví dụ: một PR có scanner thành công nhưng server đang xử lý

Giả sử PR thay đổi module tính phí. CI chạy scanner và log cho biết:

```text
Scanner analysis completed.
Report uploaded successfully.
Server task: task-7f31
```

Tại thời điểm đó, CI biết scanner đã hoàn thành và server đã nhận report. CI chưa biết quality gate của PR có đạt hay không.

Một thời gian sau, API trả về:

```text
task_id: task-7f31
status: IN_PROGRESS
```

Pipeline tiếp tục chờ theo chu kỳ đã cấu hình. Sau đó API trả về:

```text
task_id: task-7f31
status: SUCCESS
analysis_id: analysis-91ac
```

CI dùng `analysis-91ac` để lấy quality gate. Nếu kết quả là `FAILED`, pipeline đánh dấu bước quality check không đạt và hiển thị điều kiện vi phạm. Nếu kết quả là `PASSED`, pipeline có thể tiếp tục theo các kiểm tra phát hành còn lại.

Trong ví dụ này, scanner hoàn tất trước khi server xử lý xong. Pipeline chỉ có thể kết luận chất lượng sau khi đã nhận trạng thái cuối của đúng task và gate tương ứng. Nếu API vẫn trả `IN_PROGRESS` khi hết deadline, kết quả cần được ghi là chưa kết luận hoặc thất bại do timeout theo chính sách đã định.

## 14. Checklist triển khai tích hợp scanner với máy chủ

- [ ] Xác định scanner đang thực hiện phân tích cục bộ, upload hay chờ cả xử lý phía máy chủ.
- [ ] Đọc tài liệu về ý nghĩa exit code và phản hồi cuối của phiên bản scanner đang dùng.
- [ ] Xác nhận upload được tiếp nhận và lưu task ID hoặc mã tham chiếu.
- [ ] Theo dõi trạng thái task đến trạng thái cuối bằng API hoặc webhook.
- [ ] Phân biệt task success với quality gate passed.
- [ ] Lấy gate theo task/analysis của đúng commit, branch và PR.
- [ ] Có timeout, backoff, giới hạn retry và cách xử lý trạng thái chưa xác định.
- [ ] Phân loại riêng scanner failure, upload failure, server processing failure và gate failure.
- [ ] Ghi log task ID, analysis ID, commit SHA, project key và thời gian.
- [ ] Xác minh hành vi khi có nhiều pipeline phân tích cùng project chạy đồng thời.
- [ ] Có phương án khi webhook bị mất hoặc UI chưa đồng bộ.
- [ ] Không đánh dấu quality gate đạt chỉ dựa vào scanner exit code hoặc trạng thái upload accepted.

## 15. Nguyên tắc cần nhớ

Scanner và máy chủ là hai phần của một quy trình phân tích phân tán. Scanner đảm nhiệm việc thu thập dữ liệu và gửi báo cáo từ môi trường CI; máy chủ tiếp nhận, xếp hàng, xử lý, lưu kết quả và đánh giá quality gate. Một phần việc có thể hoàn tất trong khi phần còn lại vẫn đang chạy.

Khi tích hợp vào commit, PR và CI, hãy theo dõi đúng task của lần phân tích hiện tại, chờ trạng thái cuối phía máy chủ và đọc quality gate của đúng analysis. Cách làm này giúp pipeline phân biệt được lỗi công cụ, lỗi hạ tầng và vấn đề chất lượng mã, đồng thời tránh quyết định merge dựa trên kết quả cũ hoặc chưa hoàn tất.
