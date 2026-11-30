# Workflow Automation cho tác vụ lặp lại với quyền được kiểm soát

Trong lúc ứng phó sự cố, nhiều thao tác thường lặp lại: lấy thông tin service, mở cửa sổ metrics, tìm log liên quan, gom bằng chứng, ghi kết quả vào incident hoặc thực hiện một bước giảm tác động đã có runbook.

Workflow Automation giúp chuẩn hóa chuỗi thao tác đó. Giá trị của tự động hóa không chỉ là giảm số lần bấm. Một workflow cần xác định rõ khi nào được chạy, chạy dưới danh tính nào, được tác động đến đâu và bằng chứng nào xác nhận kết quả.

Bài học này trình bày cách thiết kế tác vụ lặp lại trong Datadog với phạm vi quyền có thể kiểm tra. Hai tình huống xuyên suốt là thu thập bằng chứng cho incident và đề xuất tăng số worker trong một giới hạn đã định. Các tên tài nguyên, ngưỡng và đoạn mô tả cấu hình dưới đây là ví dụ học tập; chúng không phải bản workflow có thể nhập và chạy trực tiếp.

## 1. Chọn tác vụ có đầu vào và kết quả rõ

Một quy trình phù hợp để tự động hóa thường có:

- Đầu vào xác định được từ monitor, incident hoặc người chạy.
- Các bước đã được hiểu qua runbook.
- Điều kiện trước khi thực hiện có thể kiểm tra.
- Kết quả đầu ra có thể xác nhận.
- Phạm vi hệ thống đích có thể giới hạn.
- Cách xử lý lỗi và chuyển người tiếp nhận rõ ràng.

So sánh các ví dụ:

| Tác vụ | Phù hợp để bắt đầu? | Điều phải làm rõ |
| --- | --- | --- |
| Lấy metrics trong cửa sổ quanh cảnh báo | Có, nếu query và phạm vi rõ | Service, env, time range |
| Tạo bản tổng hợp bằng chứng vào incident đã chọn | Có, với quyền ghi phù hợp | Incident đích và chống ghi trùng |
| Mở một yêu cầu thay đổi theo mẫu | Có, nếu quy trình đã xác định | Đối tượng và người tiếp nhận |
| Tăng worker theo một bước đã có runbook | Cần kiểm soát thêm | Phạm vi, giới hạn, trạng thái hiện tại, xác minh |
| “Tự sửa mọi lỗi production” | Chưa đủ cụ thể | Thiếu tiêu chí chọn hành động và giới hạn |
| Phát lại toàn bộ đơn hàng lỗi | Chưa phù hợp nếu chưa rõ ngữ nghĩa | Tính lặp an toàn và tác dụng nghiệp vụ |

Đừng bắt đầu bằng một danh sách action thật dài. Viết trước một câu:

> Khi incident của service được chọn được khai báo, thu thập bộ bằng chứng đã xác định trong cửa sổ cố định và ghi một bản tổng hợp vào đúng incident.

Câu này đã nêu trigger, phạm vi, hành vi và kết quả. Nó giúp quyết định quyền cần cấp cho từng bước.

## 2. Phân biệt workflow, action, trigger và connection

Trong bài học:

| Khái niệm | Vai trò |
| --- | --- |
| Workflow | Toàn bộ luồng xử lý |
| Trigger | Sự kiện hoặc thao tác bắt đầu một lần chạy |
| Action | Một thao tác trong luồng |
| Input | Dữ liệu được đưa vào lần chạy |
| Output | Dữ liệu hoặc kết quả của bước/lần chạy |
| Connection | Cấu hình xác thực để action truy cập hệ thống liên quan |
| Run | Một lần thực thi cụ thể |

Datadog cung cấp Action Catalog cho các thao tác dùng trong Workflow Automation và App Builder. Chọn action theo hệ thống và thao tác cần làm; tên trường và yêu cầu xác thực phụ thuộc action cụ thể. [Action Catalog](https://docs.datadoghq.com/actions/actions_catalog/).

Không nên coi mọi action mang tên “get” là đủ an toàn hoặc mọi action mang tên “update” có cùng mức tác động. Đọc đối tượng đích, dữ liệu trả về và side effect thực tế.

Ví dụ, bước tìm log chủ yếu đọc dữ liệu nhưng có thể đưa nội dung nhạy cảm vào output. Bước ghi note không thay đổi hạ tầng nhưng vẫn thay đổi hồ sơ incident. Bước gọi HTTP nội bộ có thể làm bất kỳ việc gì mà endpoint đó hỗ trợ.

## 3. Vẽ chuỗi quyền của một lần chạy

Một mô hình hữu ích:

```mermaid
flowchart LR
    A[Người hoặc sự kiện kích hoạt] --> B[Quyền dùng workflow]
    B --> C[Danh tính Run as]
    C --> D[Quyền truy cập connection hoặc tài nguyên]
    D --> E[Credentials tại hệ thống đích]
    E --> F[Thao tác trên tài nguyên cụ thể]
    F --> G[Xác minh và ghi kết quả]
```

Không phải tất cả các khối đều dùng cùng một danh tính. Người bấm Run có thể khác danh tính workflow sử dụng; credentials của một connection đến cloud hoặc API nội bộ cũng có phạm vi riêng.

Do đó, với mỗi luồng cần trả lời ba câu hỏi tách biệt:

1. Ai được khởi chạy hoặc sửa workflow?
2. Lần chạy dùng danh tính Datadog nào?
3. Hệ thống đích nhận credentials nào và cho phép làm gì?

Một lỗi phổ biến là chỉ kiểm tra câu đầu. Quyền bấm Run có thể trở thành quyền sử dụng một quy trình được ủy quyền mạnh hơn quyền trực tiếp của người bấm.

Một lỗi khác là cấp quyền rất hẹp trong Datadog nhưng dùng connection có quyền rộng ở hệ thống đích. Bộ lọc trong canvas không thay thế được chính sách thực thi của hệ thống đó.

## 4. Hiểu Run as và quyền trên tài sản workflow

Datadog hỗ trợ Run as Owner, Initiator hoặc Service Account. Initiator dùng danh tính người kích hoạt và cần trigger có end user; Owner và Service Account dùng danh tính cố định tương ứng. Run as được chọn trong Settings → Edit permissions. Workflow có quyền Viewer, Runner, Editor; connection có Viewer, Resolver, Editor. Resolve bao gồm lấy connection và secret liên quan. Với service account, tài liệu nêu cần `workflows_run`, `connections_resolve` và Resolver trên connection dùng tới. [Access and Authentication](https://docs.datadoghq.com/actions/workflows/access_and_auth/).

Từ mô hình này, chọn danh tính theo nhu cầu của tác vụ:

| Nhu cầu thiết kế | Lựa chọn cần xem xét | Điều cần kiểm tra trong môi trường thật |
| --- | --- | --- |
| Chạy thủ công theo quyền cá nhân | Initiator | Trigger hỗ trợ, tài nguyên và connection người đó được dùng |
| Tác vụ chung của đội, chạy ổn định khi thay người | Service account dành riêng | Vai trò và credentials đúng phạm vi |
| Thử nghiệm tác vụ dưới quyền tác giả | Owner nếu phù hợp | Có vô tình dùng quyền rộng hơn dự kiến không? |
| Chạy từ sự kiện không gắn người dùng | Danh tính phù hợp trigger | Không mặc định có initiator là người dùng |

Bảng là hướng dẫn lựa chọn, không phải quy tắc bắt buộc cho mọi workflow.

Đặc biệt, Initiator không tự biến một request tới API ngoài thành request bằng tài khoản cá nhân của người đó. Cần đọc connection và cách action xác thực tại hệ thống đích. Nếu nhiều người dùng cùng một connection được phép, bên ngoài có thể vẫn thấy cùng một tài khoản kỹ thuật.

Với Owner hoặc service account, việc ủy quyền cho người chạy phải được hiểu là khả năng chạy đúng quy trình đã công bố, trong phạm vi đầu vào được kiểm soát. Nó không nên trở thành một đường gọi API tùy ý.

## 5. Thiết kế quyền dựa trên danh sách thao tác

Trước khi cấp quyền, lập bảng cho workflow thu thập bằng chứng:

| Bước | Thao tác cần thiết | Đích | Quyền không cần cho bước này |
| --- | --- | --- | --- |
| Đọc incident | Lấy ngữ cảnh incident | Incident được xác định | Sửa mọi thuộc tính incident |
| Lấy metrics | Đọc series theo preset | Service và cửa sổ đã chuẩn hóa | Sửa monitor hoặc dashboard |
| Tìm log | Đọc tập kết quả có giới hạn | Nguồn log liên quan | Thay đổi pipeline hoặc retention |
| Lấy thông tin triển khai | Đọc metadata | Nguồn triển khai được chọn | Triển khai phiên bản mới |
| Ghi tổng hợp | Ghi nội dung theo mẫu | Incident hoặc tài liệu đích | Thay đổi hạ tầng |
| Ghi kết quả chạy | Lưu trạng thái và liên kết | Hồ sơ vận hành | Xuất secret hoặc toàn bộ payload |

Đây là mô hình yêu cầu của ví dụ. Tên permission cụ thể phải đối chiếu action, RBAC và hệ thống đích. Không phải mọi nền tảng đều có quyền chi tiết đến từng dòng trong bảng.

Nếu một API chỉ cấp quyền ở phạm vi rộng hơn yêu cầu, ghi rõ giới hạn đó. Có thể cần tách connection, tách môi trường, dùng một endpoint trung gian có kiểm tra phạm vi hoặc chọn cách triển khai khác. Không ghi “đã giới hạn theo incident” chỉ vì query có incident ID nếu hệ thống quyền thực tế không bảo đảm điều đó.

Quyền sửa workflow cũng cần được xem là quyền quan trọng. Người sửa có thể thay action, connection, điểm nhận dữ liệu hoặc logic kiểm tra. Vì vậy, việc chỉ giới hạn ai được chạy nhưng cho quá nhiều người sửa vẫn không tạo được quy trình có phạm vi ổn định.

## 6. Tách connection theo mục đích

Connections có thể được dùng khi cần credentials riêng cho action hoặc API tùy chỉnh. Datadog khuyến nghị chỉ cấp quyền cần thiết và dùng connection riêng có phạm vi phù hợp cho các mục đích khác nhau. [Connections](https://docs.datadoghq.com/actions/connections/).

Trong tình huống học tập, có thể thiết kế:

```text
Connection A:
Đọc telemetry và metadata phục vụ điều tra.

Connection B:
Ghi bản tổng hợp vào công cụ đích đã chọn.

Connection C:
Thực hiện một thao tác worker được giới hạn trong môi trường thử nghiệm.
```

Các tên A, B, C chỉ minh họa sự tách biệt về mục đích. Một action có thể dùng integration credentials thay cho connection riêng; hãy kiểm tra cấu hình thực tế.

Một connection đọc log không cần quyền scale worker. Một connection dùng để thử nghiệm staging không nên mặc định truy cập production.

Không truyền secret dưới dạng input workflow thông thường hoặc ghi nó vào output để kiểm tra action. Chỉ truyền dữ liệu nghiệp vụ cần thiết; credentials nằm trong cơ chế xác thực phù hợp.

Nếu credentials đổi hoặc hết hiệu lực, workflow cần báo rõ bước nào không thể tiếp tục. Đừng tự chuyển sang một connection quyền rộng hơn chỉ để lần chạy thành công.

## 7. Chuẩn hóa đầu vào trước khi chạm hệ thống đích

Trigger có thể cung cấp dữ liệu, nhưng dữ liệu đó vẫn cần được xác thực. Một trường trong monitor message không trở thành một quyền truy cập chỉ vì workflow nhận được nó.

Contract đầu vào minh họa:

```json
{
  "incident_id": "incident-example",
  "service": "queue-worker",
  "environment": "staging",
  "region": "region-a",
  "window_start": "2026-11-29T10:00:00Z",
  "window_end": "2026-11-29T10:15:00Z",
  "operation": "collect_evidence"
}
```

Đây là contract do bài học đề xuất, không phải schema API của Datadog.

Các kiểm tra nên có:

| Trường | Kiểm tra thiết kế |
| --- | --- |
| Incident ID | Có tồn tại và thuộc luồng công việc dự kiến? |
| Service | Nằm trong danh sách service workflow phục vụ? |
| Environment | Giá trị được phép cho phiên bản workflow này? |
| Region | Nằm trong phạm vi hỗ trợ? |
| Time range | Hợp lệ, không đảo đầu/cuối, không quá rộng? |
| Operation | Thuộc danh sách tác vụ đã định, không phải lệnh tùy ý? |
| Target | Được ánh xạ từ cấu hình tin cậy thay vì URL tự do? |

Nếu đầu vào yêu cầu production trong khi workflow chỉ dành cho staging, kết quả phù hợp là từ chối trước action thay đổi. Không tự sửa thành production connection hoặc bỏ điều kiện vì “incident đang gấp”.

Datadog có input/output parameters và context variables để truyền dữ liệu giữa các bước. Khi cấu hình, chọn biến từ context thực tế mà editor cung cấp; không tự đoán mọi trigger đều có cùng đường dẫn dữ liệu. [Variables and parameters](https://docs.datadoghq.com/actions/workflows/variables/).

## 8. Không để đầu vào trở thành lệnh tùy ý

Một workflow có quyền giới hạn có thể mất giới hạn nếu nhận các input như:

```text
api_url = URL bất kỳ
http_method = phương thức bất kỳ
body = nội dung bất kỳ
command = lệnh bất kỳ
connection_name = connection bất kỳ
```

Nếu mục tiêu chỉ là lấy bằng chứng, không cần cho người chạy định nghĩa toàn bộ HTTP request.

Thiết kế tốt hơn là nhận ý định có cấu trúc:

```text
operation = collect_evidence
service = queue-worker
environment = staging
region = region-a
```

Sau đó ánh xạ tới target, query preset và connection đã được cấu hình. Giá trị input chỉ chọn trong phạm vi quy trình được thiết kế.

Tương tự, một nhánh “scale worker” nên nhận số lượng mong muốn có giới hạn hoặc một lựa chọn đã định, thay vì một script được gửi từ monitor.

Không ghép trực tiếp chuỗi input vào shell command hoặc query nhạy cảm. Nếu cần HTTP nội bộ, endpoint nên kiểm tra lại đối tượng và quyền phía server. Validation trong workflow giúp chuẩn hóa dữ liệu; chính sách tại hệ thống đích giúp thực thi ranh giới quyền.

## 9. Luồng đầu tiên: thu thập bằng chứng tự động

Bắt đầu với tác vụ điều tra có đầu ra rõ:

```mermaid
flowchart TD
    A[Incident hoặc yêu cầu thủ công] --> B[Chuẩn hóa đầu vào]
    B --> C{Phạm vi hợp lệ?}
    C -->|Không| D[Ghi lý do từ chối]
    C -->|Có| E[Đọc ngữ cảnh incident]
    E --> F[Lấy metrics theo preset]
    F --> G[Tìm log có giới hạn]
    G --> H[Lấy thay đổi liên quan]
    H --> I[Tạo bản tổng hợp]
    I --> J[Ghi vào incident đích]
    J --> K[Trả run ID và liên kết]
```

Một bản tổng hợp có ích:

```text
Service: queue-worker
Môi trường: staging
Cửa sổ: 10:00–10:15 UTC

Quan sát:
- Lượng công việc đến và hoàn tất.
- Độ dài queue và tuổi tác vụ lâu nhất.
- Nhóm lỗi đã tìm thấy trong phạm vi truy vấn.
- Thay đổi gần thời gian triệu chứng, nếu có nguồn dữ liệu.

Bằng chứng:
- Liên kết graph với time range cố định.
- Liên kết log view đã chọn bộ lọc.
- Liên kết change cụ thể.

Giới hạn:
- Nguồn không có dữ liệu hoặc bước đọc bị lỗi.
- Chưa kết luận nguyên nhân và chưa thực hiện thay đổi hạ tầng.
```

Nếu bước log thất bại nhưng metrics thành công, bản tổng hợp phải nêu rõ. Không điền “không có lỗi” cho một bước không đọc được dữ liệu.

Một workflow thu thập bằng chứng vẫn có phần ghi ra incident hoặc tài liệu. Hãy cấp quyền cho phần ghi đó một cách có chủ đích thay vì mô tả toàn bộ workflow là chỉ đọc.

## 10. Chọn trigger theo điểm cần hỗ trợ

Datadog có thể kích hoạt workflow thủ công, từ monitor, dashboard và incident; một workflow có thể có nhiều trigger. Trigger không có end user, như schedule hoặc webhook, cần Owner hoặc service account. [Trigger a workflow](https://docs.datadoghq.com/actions/workflows/trigger/).

Với tác vụ điều tra, lựa chọn có thể là:

| Trigger | Phù hợp khi | Điều phải kiểm tra |
| --- | --- | --- |
| Thủ công | Người trực chọn đúng service và cửa sổ | Input có đủ và được kiểm tra không? |
| Monitor | Có một loại cảnh báo lặp lại đã hiểu | Group và trạng thái nào cần kích hoạt? |
| Incident | Muốn gắn bằng chứng vào hồ sơ đang ứng phó | Tránh tự kích hoạt lại do chính note tạo ra |
| Dashboard | Người vận hành đang xem ngữ cảnh | Không nhầm bộ lọc hiển thị với quyền thực thi |
| Lịch định kỳ | Có tác vụ đã chuẩn hóa theo lịch | Có cần chạy khi không có incident không? |

Không bắt đầu bằng việc gắn một workflow thay đổi hạ tầng vào mọi monitor. Chọn một trigger và phạm vi trước để hiểu tần suất, đầu vào và kết quả.

Đặc biệt, một incident update do workflow tạo có thể liên quan tới điều kiện trigger khác. Thiết kế để không tạo vòng lặp chỉ vì “có cập nhật incident”.

## 11. Giới hạn tác động của một luồng thay đổi

Sau khi luồng điều tra ổn định, có thể thiết kế một luồng tác động trong môi trường học tập.

Ví dụ: queue-worker có 12 worker, cần tăng lên 14 theo runbook khi backlog tăng và capacity dependency cho phép.

Giới hạn thiết kế minh họa:

```text
Service duy nhất: queue-worker
Environment: staging
Region: region-a
Thao tác: đặt số worker mong muốn
Giới hạn mỗi lần: tăng tối đa 2 worker
Giới hạn tổng: không vượt 18 worker
Điều kiện đầu: trạng thái hiện tại được đọc và xác nhận
Thời gian chờ giữa lần tác động: theo chính sách đã định
Kết quả cần xác minh: worker sẵn sàng và backlog có xu hướng phù hợp
```

Những giới hạn này là chính sách do ví dụ đặt ra, không phải tính năng tự động được Datadog áp dụng chỉ vì ghi trong description.

Cần ánh xạ chúng thành kiểm tra có hiệu lực: logic workflow, API trung gian, quyền tại hệ thống đích hoặc cơ chế phối hợp phù hợp. Nếu nền tảng không hỗ trợ một ràng buộc, nêu rõ thay vì coi một chú thích trong canvas là hàng rào thực thi.

## 12. Tạo kế hoạch cụ thể trước bước tác động

Một bước thay đổi nên có một kế hoạch đủ rõ để kiểm tra:

```json
{
  "operation": "set_worker_count",
  "service": "queue-worker",
  "environment": "staging",
  "region": "region-a",
  "resource_id": "worker-group-example",
  "observed_count": 12,
  "desired_count": 14,
  "maximum_allowed_count": 18,
  "reason": "Backlog vượt điều kiện của runbook thử nghiệm",
  "incident_id": "incident-example",
  "plan_revision": "plan-example-1"
}
```

Đây là dữ liệu kế hoạch minh họa, không phải payload của một API scale cụ thể.

Kế hoạch cần thể hiện:

- Tài nguyên chính xác.
- Trạng thái đã quan sát.
- Giá trị dự kiến sau hành động.
- Phạm vi và giới hạn.
- Lý do chọn bước đó.
- Cách xác nhận kết quả.
- Điều kiện dừng hoặc chuyển người tiếp nhận.

Không chỉ ghi “scale service” vì người xem sẽ không biết scale tài nguyên nào, tới mức nào và bằng danh tính nào.

Nếu một quy trình yêu cầu người có trách nhiệm quyết định trước bước thay đổi, trình bày chính kế hoạch này. Thông tin cần được review là hành động cụ thể, không phải một câu chung “cho phép tự động sửa”.

## 13. Đặt quyết định của con người tại nơi chính sách yêu cầu

Không phải mọi workflow đều cần một bước phê duyệt cho từng lần chạy. Một luồng thu thập bằng chứng trong phạm vi đã cấp quyền có thể chạy tự động. Với bước thay đổi, chọn cơ chế quyết định theo tác động và chính sách của đội.

Có thể thiết kế các cấp:

| Cấp | Hành vi | Ví dụ |
| --- | --- | --- |
| Thu thập | Đọc và tổng hợp trong phạm vi đã định | Gom metrics, logs, changes |
| Đề xuất | Tạo kế hoạch, chưa tác động | Đề xuất tăng từ 12 lên 14 worker |
| Có người quyết định | Thực hiện sau quyết định đúng vai trò | Bước can thiệp cần kiểm tra ngữ cảnh |
| Tự động có giới hạn | Thực hiện khi toàn bộ điều kiện đã được chuẩn hóa và cho phép | Một thao tác lặp lại đã được vận hành kiểm chứng |

Nếu dùng bước tương tác hoặc hệ thống quản lý thay đổi, kiểm tra action hỗ trợ, danh tính người quyết định, trạng thái từ chối và thời gian chờ theo tích hợp thực tế. Không giả định một tin nhắn “OK” bất kỳ trong chat là một quyết định có hiệu lực.

Một yêu cầu quyết định nên chứa:

```text
Incident và service:
Tài nguyên, environment, region:
Trạng thái vừa đọc:
Thay đổi mong muốn:
Giới hạn:
Bằng chứng:
Danh tính sẽ thực thi:
Cách xác minh:
Thời điểm hết hiệu lực của kế hoạch theo chính sách:
```

Quyết định phải gắn với đúng kế hoạch. Nếu từ 12→14 đổi thành 12→18, đó là nội dung khác cần xử lý theo chính sách, không tái sử dụng một quyết định cũ một cách ngầm định.

Các cơ chế approval có ngữ nghĩa riêng. Chẳng hạn, với một action thay đổi feature flag yêu cầu approval, tài liệu Datadog mô tả action có thể tạo suggested change rồi trả lỗi kèm review link; workflow không tự tiếp tục sau khi approval được cấp. [Feature Flags và Workflow Automation](https://docs.datadoghq.com/feature_flags/concepts/workflow_automation/).

Ví dụ này cho thấy “đã có approval” và “workflow sẽ tự tiếp tục” là hai điều cần kiểm tra riêng ở từng action.

## 14. Kiểm tra lại trạng thái trước lúc ghi

Thời gian có thể trôi qua giữa lúc đọc trạng thái, tạo kế hoạch và thực hiện. Trong lúc đó, autoscaler hoặc người khác đã thay đổi số worker.

Tình huống:

```text
10:00:00 — Workflow đọc 12 worker.
10:00:10 — Tạo kế hoạch 12→14.
10:01:00 — Hệ thống khác đổi lên 16.
10:01:20 — Workflow chuẩn bị thực hiện kế hoạch cũ.
```

Nếu workflow chỉ đặt về 14 mà không xem lại, nó có thể giảm tài nguyên ngoài ý định ban đầu.

Trước action thay đổi:

1. Xác nhận target vẫn đúng.
2. Xác nhận incident và triệu chứng còn liên quan.
3. Đọc hoặc kiểm tra trạng thái hiện tại.
4. Kiểm tra phiên bản, revision hoặc điều kiện tương đương nếu API hỗ trợ.
5. Nếu trạng thái lệch khỏi kế hoạch, dừng và đánh giá lại.

Một lần “đọc lại rồi ghi” vẫn có thể có race condition. Khi hệ thống đích hỗ trợ cập nhật có điều kiện theo revision, sử dụng cơ chế đó. Nếu không hỗ trợ, cần cơ chế phối hợp phía thực thi phù hợp, thay vì tuyên bố hai bước riêng là một giao dịch nguyên tử.

Các giới hạn phải được kiểm tra tại thời điểm tác động, không chỉ khi workflow bắt đầu. Kế hoạch càng chờ lâu, khả năng ngữ cảnh thay đổi càng lớn.

## 15. Chống chạy trùng và thiết kế hành động có thể lặp an toàn

Một monitor có thể phát nhiều thông báo. Người trực có thể bấm Run hai lần. Một bước có thể retry sau timeout. Cần giả định yêu cầu có thể tới hơn một lần.

Ba vấn đề khác nhau:

| Vấn đề | Ví dụ | Cơ chế cần xem xét |
| --- | --- | --- |
| Trigger trùng | Cùng cảnh báo tạo hai run | Khóa chống trùng theo sự kiện và phạm vi |
| Run đồng thời | Hai run cùng sửa một tài nguyên | Phối hợp hoặc khóa theo tài nguyên |
| Retry một action | Request timeout rồi gửi lại | Idempotency hoặc kiểm tra trạng thái đích |

Một khóa thiết kế có thể dựa trên:

```text
incident + service + environment + region + operation + plan_revision
```

Không dùng mỗi service làm khóa nếu nhiều tác vụ hợp lệ khác nhau cần hoạt động độc lập. Cũng không dùng run ID mới làm khóa chống trùng cho cùng một ý định, vì mỗi run sẽ có khóa khác.

Đặt trạng thái mong muốn “worker count = 14” thường dễ suy luận hơn “tăng thêm 2” khi có retry. Tuy vậy, nó chỉ lặp an toàn trong ngữ cảnh phù hợp; vấn đề trạng thái cũ ở phần trước vẫn cần được xử lý.

Nếu dùng idempotency key hoặc khóa, xác nhận hệ thống nào lưu và thực thi nó. Không mặc định Datadog tự cung cấp xử lý exactly-once cho mọi action bên ngoài.

Lưu trạng thái đủ để trả lời:

```text
Chưa bắt đầu.
Đang thực hiện.
Đã xác nhận thành công.
Thất bại đã biết.
Kết quả chưa rõ, cần đọc lại hệ thống đích.
```

Trạng thái “chưa rõ” đặc biệt quan trọng khi request có thể đã được nhận nhưng response không trở lại.

## 16. Dùng retry theo ngữ nghĩa của thao tác

Datadog hỗ trợ cấu hình Interval và Max retries cho step, cùng error path tùy chọn. Không có error path thì workflow kết thúc sau khi hết retry. [Error handling](https://docs.datadoghq.com/actions/workflows/build/).

Cấu hình retry cần phụ thuộc loại lỗi và side effect:

| Tình huống | Cách xử lý thiết kế |
| --- | --- |
| Đọc metrics gặp lỗi tạm thời | Retry có giới hạn, giữ cùng cửa sổ |
| API trả rate limit | Tôn trọng hướng dẫn của API và giảm tần suất phù hợp |
| Sai input | Báo lỗi input; không gửi lại cùng dữ liệu vô hạn |
| Thiếu quyền | Ghi rõ action và danh tính; không tự nâng quyền |
| Timeout sau yêu cầu thay đổi | Kiểm tra trạng thái thực trước khi quyết định gửi lại |
| Đã tạo note nhưng mất response | Tìm dấu nhận diện để tránh tạo trùng |
| Tác vụ được nhận bất đồng bộ | Theo dõi trạng thái tác vụ thay vì gọi lại thao tác tạo |

Với action có side effect, “lỗi ở phía client” không đồng nghĩa “hệ thống đích chưa làm gì”.

Một error path có ích cần:

- Ghi bước nào thất bại.
- Giữ target và run ID.
- Phân biệt lỗi xác định với kết quả chưa rõ.
- Nêu hành động đã có thể xảy ra.
- Chuyển đầu việc cần kiểm tra tới đúng cơ chế vận hành đã được cấu hình.

Không gộp mọi lỗi thành một note “workflow failed” nếu người tiếp nhận còn cần biết hạ tầng đã thay đổi hay chưa.

## 17. Phân biệt thành công của action với thành công vận hành

Một API trả về “accepted” có thể chỉ xác nhận đã nhận yêu cầu. Worker mới có thể còn đang khởi động; backlog chưa chắc đã giảm.

Luồng tăng worker nên có các bước xác minh:

```text
Gửi yêu cầu đặt số worker
→ xác nhận yêu cầu được nhận
→ theo dõi trạng thái tài nguyên
→ xác nhận worker sẵn sàng
→ quan sát tốc độ xử lý và backlog
→ ghi kết quả cùng giới hạn
```

Tiêu chí minh họa:

| Lớp kết quả | Câu hỏi |
| --- | --- |
| Action | API có nhận và trả kết quả hợp lệ không? |
| Tài nguyên | Số worker thực tế đã đạt giá trị mong muốn chưa? |
| Sức khỏe | Worker có sẵn sàng và không lỗi khởi động không? |
| Hệ thống | Throughput có tăng và dependency còn chịu được tải không? |
| Người dùng | Tác vụ có hoàn tất trong thời gian mong đợi không? |

Nếu worker tăng nhưng database trở thành điểm nghẽn, không tiếp tục tăng vô hạn chỉ vì backlog còn cao. Điều kiện ban đầu của runbook cần được đánh giá lại.

Không tự đóng incident chỉ vì step cuối của workflow thành công. Một bản ghi phù hợp:

> Action tăng worker đã hoàn tất và số worker sẵn sàng đạt 14. Backlog đang giảm trong cửa sổ quan sát. Chưa xác minh toàn bộ tác vụ cũ đạt trạng thái cuối.

Kết luận này giữ rõ ranh giới giữa tự động hóa một thao tác và xác nhận phục hồi.

## 18. Xây dựng trên giao diện với phạm vi nhỏ

Có thể bắt đầu từ blueprint hoặc workflow mới. Trong builder, thêm trigger, thêm step và cấu hình input bằng context của lần chạy. [Build workflows](https://docs.datadoghq.com/actions/workflows/build/).

Trình tự thực hành gợi ý:

1. Đặt tên mô tả tác vụ, service và môi trường.
2. Ghi chủ sở hữu và mục đích.
3. Chọn danh tính Run as phù hợp.
4. Thêm trigger thủ công trước cho tình huống học tập.
5. Thêm bước chuẩn hóa và kiểm tra đầu vào.
6. Thêm một bước đọc dữ liệu.
7. Thêm bước tạo đầu ra có cấu trúc.
8. Kiểm tra kết quả và quyền thực tế.
9. Sau đó mới bổ sung nhánh thay đổi có giới hạn nếu nằm trong phạm vi đã được phép.

Blueprint là điểm xuất phát cho cấu trúc, không phải bằng chứng rằng permissions, target và thông báo đã phù hợp với tổ chức.

Khi map biến, dùng dữ liệu mà trigger thực tế có. Input từ incident và input từ monitor có thể cần được chuẩn hóa về một contract chung trước khi dùng chung các bước.

## 19. Hiểu đúng test, draft và publish

Datadog có thể test riêng một step, với dữ liệu test cho output của bước trước; branching và logic actions có giới hạn về test độc lập. Run History cho xem inputs, outputs, execution context và thông báo lỗi của step. [Test and debug](https://docs.datadoghq.com/actions/workflows/test_and_debug/).

Điểm quan trọng khi thiết kế bài thực hành: test một action có thể thực sự gọi hệ thống đích. Thay input không tự tạo ra một môi trường giả lập.

Với workflow đã publish, sửa đổi tạo draft; draft không thay đổi live version cho tới Publish Changes. Tuy vậy, draft chạy các step đã cấu hình như một workflow bình thường. Scheduled và triggered workflows cần publish để tự kích hoạt. [Publish và drafts](https://docs.datadoghq.com/actions/workflows/build/).

Vì vậy, phân biệt:

| Khái niệm | Điều có thể suy ra | Điều không được mặc định |
| --- | --- | --- |
| Draft | Thay đổi chưa thay live version | Mọi action đều không có side effect |
| Test step | Chạy kiểm tra step đã chọn | Chỉ mô phỏng, không gọi API thật |
| Test input | Dữ liệu cung cấp để kiểm tra | Credentials đã bị vô hiệu hóa |
| Chưa publish | Chưa cho tự kích hoạt theo cấu hình yêu cầu publish | Không thể chạy từ editor |
| Dry-run do đội tự thiết kế | Có thể trả kế hoạch nếu logic thực thi đúng | Chỉ thêm boolean đã đủ chặn mọi action ghi |

Nếu cần dry-run, thiết kế nhánh có hiệu lực: kiểm tra đầu vào, đọc dữ liệu, tạo kế hoạch rồi kết thúc trước mọi bước ghi hoặc tác động ngoài phạm vi cho phép. Với nhánh có side effect, dùng target và credentials thử nghiệm tương ứng.

Một input `dry_run=true` chỉ có ý nghĩa khi toàn bộ đường đi thực thi thực sự tôn trọng nó.

## 20. Kiểm tra các trường hợp ngoài đường thành công

Một workflow có quyền ghi cần được thử cả trường hợp từ chối và lỗi, trong môi trường đã được phép.

| Trường hợp kiểm tra | Kết quả mong đợi của thiết kế |
| --- | --- |
| Input hợp lệ cho thu thập | Tạo đúng bản tổng hợp và liên kết |
| Environment không được phép | Dừng trước action tác động |
| Thiếu incident ID cần thiết | Báo lỗi rõ, không ghi nhầm hồ sơ |
| URL hoặc operation ngoài danh sách | Từ chối, không gọi endpoint tự do |
| Tài nguyên đã thay đổi sau khi lập kế hoạch | Đánh giá lại theo chính sách |
| Hai yêu cầu cùng kế hoạch | Cơ chế chống trùng hoạt động theo thiết kế |
| Request thay đổi timeout | Đọc lại trạng thái, không tự lặp mù |
| Connection không đủ quyền | Báo đúng bước lỗi, không chuyển sang quyền rộng |
| Một nguồn telemetry không có dữ liệu | Tổng hợp nói rõ nguồn thiếu |
| Bước xác minh không đạt | Không ghi “đã phục hồi” |
| Quyết định bị từ chối hoặc hết hạn | Không đi vào nhánh thay đổi cần quyết định |
| Step cuối ghi note lỗi sau khi hạ tầng đã đổi | Kết quả phản ánh thay đổi đã xảy ra và lỗi ghi hồ sơ |

Không cần giả lập mọi lỗi của Internet. Chọn các trường hợp có thể làm thay đổi phạm vi quyền, lặp side effect hoặc khiến người vận hành hiểu sai kết quả.

Đầu ra kiểm thử nên ghi target đã dùng, danh tính, action nào thực sự được gọi và kết quả. Điều này giúp phân biệt “logic cho ra kế hoạch đúng” với “luồng có quyền và credentials đúng”.

## 21. Theo dõi workflow như một thành phần vận hành

Datadog có Workflows Overview dashboard và Audit Trail cho workflow edits/runs. Các metrics được tài liệu liệt kê gồm `datadog.workflows.executions.started` và `datadog.workflows.executions.completed`. [Track workflows](https://docs.datadoghq.com/actions/workflows/track/).

Một bộ quan sát của đội có thể theo dõi:

- Số lần chạy theo nguồn và tác vụ.
- Tỷ lệ lỗi và bước thường thất bại.
- Thời gian từ trigger đến kết quả.
- Số lần bị từ chối vì input hoặc phạm vi.
- Số kết quả chưa rõ cần người kiểm tra.
- Số hành động trùng đã ngăn được theo thiết kế.
- Tỷ lệ có kết quả xác minh vận hành sau action.

Các chỉ số này là đề xuất thiết kế. Không mặc định mọi chỉ số đều có sẵn với đúng tên; đối chiếu metrics và output thực tế trước khi tạo monitor.

Trong run record, giữ các định danh phục vụ truy vết:

```text
Workflow và phiên bản cấu hình được dùng.
Run ID.
Nguồn kích hoạt.
Danh tính thực thi.
Incident và tài nguyên đích.
Kế hoạch và quyết định liên quan nếu có.
Thời điểm action và kết quả xác minh.
```

Không đưa secret vào output hoặc log để làm hồ sơ đầy đủ hơn. Run History giúp debug, nhưng người có quyền xem dữ liệu chạy cũng cần được xét khi chọn nội dung input/output.

Run ID nên dùng cho liên kết chi tiết; không nhất thiết đưa mỗi run ID làm tag cho mọi custom metric.

## 22. Gắn kết quả vào hồ sơ incident

Một workflow hỗ trợ ứng phó nên để lại câu chuyện đủ hiểu:

```text
Tác vụ:
Thu thập bằng chứng hoặc can thiệp đã xác định.

Trigger:
Nguồn và thời điểm kích hoạt.

Phạm vi:
Service, environment, region, tài nguyên.

Danh tính:
Danh tính thực thi và connection theo cấu hình, không ghi secret.

Kết quả:
Bước nào đã hoàn tất, bước nào lỗi hoặc chưa rõ.

Xác minh:
Trạng thái tài nguyên và dữ liệu sau hành động.

Liên kết:
Run History, bằng chứng, thay đổi hoặc kế hoạch liên quan.

Còn lại:
Việc cần người tiếp nhận kiểm tra.
```

Với Incident Automations, tài liệu Datadog mô tả run xuất hiện trên timeline kèm tên, timestamp, link chi tiết và trạng thái. Đây là luồng tích hợp trong Incident Management; không nên suy ra mọi workflow từ mọi nguồn đều tự ghi đủ nội dung giải thích vào incident. [Incident Automations](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/automations/).

Nếu dùng một workflow thông thường, thiết kế rõ bước liên kết với incident phù hợp. Tránh tạo vòng lặp: workflow ghi incident update, update lại kích hoạt chính workflow và tiếp tục ghi.

Một run thành công nhưng không có bản tổng hợp dễ hiểu vẫn có thể làm người trực tốn thời gian. Nội dung cuối nên phản ánh kết quả vận hành, không chỉ tên action kỹ thuật.

## 23. Đưa vào sử dụng theo từng phạm vi

Một lộ trình triển khai có thể là:

| Giai đoạn | Phạm vi |
| --- | --- |
| Thử nghiệm | Input cố định, target thử nghiệm, đọc và lập kế hoạch |
| Thu thập dùng thật | Nguồn incident đã chọn, quyền đọc và ghi hồ sơ phù hợp |
| Can thiệp thủ công có kiểm soát | Người vận hành chọn chạy một tác vụ giới hạn |
| Tự động có giới hạn | Trigger và điều kiện đã được kiểm chứng cho một phạm vi cụ thể |
| Mở rộng | Thêm service hoặc environment sau khi đánh giá lại quyền và hành vi |

Mỗi lần mở rộng cần xem lại connection, target, quyền và tần suất. Việc một workflow chạy tốt trên staging không tự chứng minh an toàn cho production.

Xác định cách dừng tự kích hoạt và cách chuyển sang runbook thủ công. Dừng trigger không đồng nghĩa một action bên ngoài đã được hoàn tác; một request đã gửi có thể vẫn tiếp tục ở hệ thống đích.

Nếu cần dừng một run, xác nhận trạng thái action thực tế trước khi đưa ra kết luận. Hủy orchestration và hoàn nguyên tác động là hai việc khác nhau.

Khi đổi workflow, đọc thay đổi của quyền, target và action quan trọng như đọc thay đổi mã vận hành. Một chỉnh sửa nhỏ ở connection có thể thay đổi tài khoản hoặc phạm vi hệ thống bị tác động.

## 24. Kiểm soát tần suất và chi phí chạy

Một workflow giúp tiết kiệm thao tác có thể tạo tải đáng kể nếu trigger lặp hoặc query quá rộng.

Ví dụ các nguồn tạo nhiều lần chạy:

- Monitor nhiều group.
- Thông báo lặp lại theo chính sách.
- Incident cập nhật liên tục.
- Một run lỗi tự tạo sự kiện kích hoạt run khác.
- Nhiều người chạy cùng tác vụ vì không thấy trạng thái hiện có.

Kiểm soát bằng phạm vi trigger, logic chống trùng, giới hạn thời gian truy vấn và nguồn kết quả chung. Với tác vụ thu thập, ưu tiên preset query đúng câu hỏi thay vì lấy toàn bộ log của một ngày.

Billing Workflow Automation phụ thuộc số workflow runs và nguồn kích hoạt theo cơ chế hiện hành; cần đối chiếu chính sách billing của tổ chức khi đưa vào sử dụng. [Workflow Automation billing](https://docs.datadoghq.com/account_management/billing/workflow_automation/).

Không suy ra chi phí chỉ từ số step nhìn thấy trong canvas. Một run còn có thể phát sinh hoạt động ở hệ thống đích, như truy vấn, tài nguyên được tạo hoặc worker bổ sung.

Ghi service, team, môi trường và mục đích theo quy ước quản lý của đội để giải thích ai sở hữu workflow và tác vụ nào đang tạo giá trị.

## 25. Khi hệ thống đích ở mạng riêng

Nếu action cần chạy tới tài nguyên private, lựa chọn đường thực thi phải phù hợp kiến trúc. Datadog có Execution Policies cho private actions và Slack actions để kiểm soát ai chạy action nào và ở đâu. [Execution Policies](https://docs.datadoghq.com/actions/execution_policies/).

Không mặc định mọi workflow đều cần Private Action Runner. Chỉ thêm khi có nhu cầu mạng, credentials hoặc mô hình thực thi tương ứng.

Với hệ thống riêng, xác định:

- Action nào cần truy cập mạng nội bộ.
- Runner hoặc endpoint nào thực hiện.
- Credentials nào được sử dụng.
- Ai có thể sửa hoặc chọn đường thực thi.
- Hệ thống đích có kiểm tra lại target và operation không.
- Log kết quả nằm ở đâu khi một thành phần bị lỗi.

Một action được đưa vào mạng nội bộ không tự trở thành một action có quyền giới hạn. Cần phối hợp quyền Datadog với quyền của runner, endpoint và hệ thống đích.

## 26. Bài thực hành: tự động hóa một tác vụ trước

Thực hiện trong môi trường học tập đã được phép, với credentials và tài nguyên thử nghiệm.

### Bước 1: Chọn một tác vụ thu thập

Ví dụ, gom metrics và log view của queue-worker trong cửa sổ 15 phút. Viết đầu vào, đầu ra và nguồn dữ liệu.

### Bước 2: Lập bảng quyền

Với mỗi action, chỉ ra danh tính Datadog, connection hoặc integration credentials và thao tác tại hệ thống đích. Nêu rõ bước nào đọc và bước nào ghi.

### Bước 3: Tạo contract đầu vào

Giới hạn service, env, region, operation và time range. Dùng target được ánh xạ từ cấu hình đáng tin cậy.

### Bước 4: Xây luồng thu thập

Tạo workflow, map context đúng trigger, đọc dữ liệu và trả bản tổng hợp. Nếu ghi vào incident thử nghiệm, xác nhận đúng hồ sơ và tránh ghi trùng.

### Bước 5: Thử trường hợp từ chối

Đưa environment sai, thiếu input hoặc operation ngoài danh sách. Xác nhận luồng dừng trước bước không được phép.

### Bước 6: Thiết kế nhánh can thiệp dưới dạng kế hoạch

Mô tả 12→14 worker, giới hạn và cách xác minh. Nếu chưa có quyền hoặc môi trường để thực thi, kết quả bài thực hành vẫn có thể dừng ở kế hoạch cụ thể; không gắn credentials rộng hơn để vượt giới hạn.

### Bước 7: Kiểm tra xử lý lỗi

Chọn một lỗi đọc và một tình huống kết quả chưa rõ để mô tả error path. Nêu cách tránh retry gây tác động trùng.

### Bước 8: Viết note kết quả

Liên kết run, input, phạm vi và quan sát. Phân biệt step thành công với kết quả vận hành đã được xác minh.

Sản phẩm bài thực hành gồm contract, bảng quyền, sơ đồ luồng, kết quả các trường hợp đã kiểm tra và một bản tổng hợp đọc được.

## 27. Dấu hiệu thiết kế cần được điều chỉnh

| Dấu hiệu | Vấn đề cần giải quyết |
| --- | --- |
| Một connection dùng cho mọi tác vụ và môi trường | Khó giới hạn phạm vi credentials |
| Người chạy được nhập URL hoặc lệnh tùy ý | Quy trình có thể trở thành cổng thực thi ngoài ý định |
| Chỉ kiểm tra quyền người bấm Run | Chưa hiểu danh tính thực thi |
| Cho mọi người sửa workflow dùng quyền cao | Logic và đường dữ liệu có thể bị đổi |
| Retry mọi lỗi giống nhau | Có thể lặp side effect hoặc che lỗi quyền |
| Không đọc lại trạng thái trước thay đổi | Có thể thực hiện kế hoạch đã cũ |
| Coi draft là dry-run | Có thể gọi action thật trong lúc thử |
| Step thành công thì tự ghi “incident resolved” | Chưa xác minh ảnh hưởng người dùng |
| Chỉ có log “failed” | Không biết tài nguyên đã thay đổi hay chưa |
| Không biết ai sở hữu workflow | Khó sửa credentials, logic và runbook khi cần |
| Trigger liên tục tạo run giống nhau | Tăng tải, chi phí và nhiễu hồ sơ |

Một workflow có quyền được kiểm soát cần giữ được mối liên hệ giữa mục đích, đầu vào, danh tính và tài nguyên đích. Khi xảy ra lỗi hoặc thay đổi ngữ cảnh, nó phải tạo ra một kết quả đủ rõ để người vận hành tiếp tục, thay vì chỉ cố chạy cho đến khi có một trạng thái thành công.
