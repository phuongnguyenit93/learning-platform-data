# Giám sát Agent, integration và đường vận chuyển telemetry

Một máy chủ vẫn hoạt động, tiến trình Datadog Agent vẫn chạy, nhưng dashboard không có dữ liệu mới. Ở một hệ thống khác, host metrics vẫn đến trong khi logs ngừng gửi hoặc SDK không kết nối được tới đường nhận traces. Chỉ kiểm tra tiến trình Agent sẽ không phát hiện đầy đủ những tình huống này.

Để tin vào metrics, logs và APM khi điều tra lỗi hoặc độ trễ, đội vận hành cần giám sát cả hệ thống tạo và vận chuyển telemetry. Bài học thuộc chương **Vận hành và khắc phục**, trình bày cách quan sát Agent, các integration và từng chặng dữ liệu, thiết kế cảnh báo có hành động, rồi kiểm chứng sau khắc phục.

Các sơ đồ, tình huống, số liệu và ngưỡng trong bài là mô hình học tập. Các lệnh chỉ là ví dụ chẩn đoán cho môi trường được cấp quyền; bài học không yêu cầu chạy chúng trên máy đang sử dụng hoặc thay đổi production.

## 1. Tách bốn trạng thái sức khỏe

“Agent khỏe” cần được diễn giải thành các câu hỏi cụ thể:

| Lớp | Câu hỏi | Bằng chứng cần tìm |
|---|---|---|
| Tiến trình và tài nguyên | Agent có được khởi chạy và đủ tài nguyên không? | Trạng thái service, restart, CPU, memory và giới hạn hệ thống |
| Thu thập | Integration hoặc nguồn có tạo dữ liệu cần thiết không? | Check đã nạp, kết quả chạy, đầu vào và lỗi đọc |
| Vận chuyển | Dữ liệu có được gửi qua đúng đường không? | Lỗi gửi, retry, queue, drop và phản hồi kết nối |
| Đầu cuối | Dữ liệu mới có đến nơi người vận hành sử dụng không? | Điểm đo hoặc sự kiện mẫu với định danh và thời gian biết trước |

Một trạng thái tốt ở lớp trước không chứng minh lớp sau tốt. Check chạy không lỗi nhưng không tạo dữ liệu có thể là hợp lệ hoặc là cấu hình sai phạm vi. Gửi payload thành công cũng chưa chứng minh mọi truy vấn đang chọn đúng tổ chức, tags hoặc cửa sổ thời gian.

Hãy viết yêu cầu bằng hành vi:

> Trong các node được kỳ vọng thu thập checkout, cần phát hiện node không còn gửi telemetry, integration thiết yếu ngừng hoạt động và độ trễ dữ liệu vượt mức đội trực chấp nhận.

Câu này giúp chọn chỉ tiêu và cảnh báo. Nó cũng yêu cầu một danh sách node kỳ vọng; nếu chỉ nhìn các Agent đang còn gửi, những Agent biến mất có thể không xuất hiện để được so sánh.

Một dashboard giám sát đường telemetry nên trả lời ít nhất: thiếu ở đâu, thiếu loại dữ liệu nào, bắt đầu khi nào và ai chịu trách nhiệm.

## 2. Vẽ bản đồ đường dữ liệu trước khi chọn monitor

Mỗi loại telemetry có đường đi riêng. Sơ đồ sau là mô hình khái niệm, không mô tả mọi thành phần nội bộ:

```mermaid
flowchart LR
    A[Hạ tầng và ứng dụng] --> B[Agent checks]
    A --> C[Log source]
    A --> D[SDK hoặc client]
    B --> E[Thu thập và tổng hợp]
    C --> F[Logs Agent hoặc collector]
    D --> G[Điểm nhận tương ứng]
    E --> H[Đường gửi]
    F --> H
    G --> H
    H --> I[Endpoint theo sản phẩm và site]
    I --> J[Dữ liệu có thể sử dụng trong Datadog]
```

Trong triển khai cụ thể, có thể có proxy, collector trung gian, cluster component hoặc dịch vụ cloud nhận dữ liệu theo cơ chế khác. Cần vẽ đúng những thành phần đang dùng.

Mỗi mũi tên nên có:

```text
Nguồn và đích:
Giao thức hoặc cơ chế:
Cấu hình địa chỉ:
Danh tính hoặc quyền cần thiết:
Tín hiệu nhận/gửi:
Nơi xem lỗi:
Chủ sở hữu:
```

Ví dụ, việc host metrics đến không chứng minh đường Logs cũng kết nối được tới đích. Hai loại dữ liệu có thể dùng endpoint hoặc thành phần khác nhau.

Đối với một đoạn có collector trung gian, cần quan sát cả phía vào và phía ra. Chỉ đo số lượng nhận ở đầu collector sẽ bỏ sót trường hợp queue tăng ở đầu ra.

Bản đồ cũng cần chỉ ra điểm dữ liệu có thể bị lọc hoặc lấy mẫu theo chủ đích. Nếu không, đội trực có thể coi một thay đổi chính sách là lỗi vận chuyển, hoặc coi lỗi vận chuyển là hiệu quả giảm thu thập.

## 3. Theo dõi Agent đang báo dữ liệu và các lần khởi động

Datadog cung cấp `datadog.agent.running` với giá trị 1 khi Agent đang chạy và báo về Datadog; `datadog.agent.started` phản ánh các lần khởi động. Service check `datadog.agent.up` và các cơ chế giám sát tương ứng hỗ trợ quan sát kết nối. Cần phân biệt tín hiệu nhận được ở nền tảng với trạng thái tiến trình tại máy. [Tài liệu Getting Started with the Agent](https://docs.datadoghq.com/getting_started/agent/).

Các câu hỏi vận hành có thể đặt ra:

| Tín hiệu | Câu hỏi cần đánh giá |
|---|---|
| Không còn heartbeat ở một node kỳ vọng | Node ngừng hoạt động, Agent ngừng gửi hay metadata đã đổi? |
| Khởi động lặp lại | Có rollout, lỗi tiến trình hoặc giới hạn tài nguyên không? |
| Chỉ một nhóm node mất tín hiệu | Có cùng phiên bản, subnet, cluster hoặc cấu hình không? |
| Toàn bộ một môi trường mất tín hiệu | Có thay đổi đường mạng, quyền hoặc nguồn giám sát chung không? |

Đừng suy ra “tiến trình đã chết” chỉ từ no-data ở nền tảng. Mất mạng cũng có thể làm heartbeat không đến.

Ngược lại, kiểm tra service tại node cho thấy running chỉ chứng minh supervisor hoặc hệ điều hành đang thấy tiến trình. Cần thêm bằng chứng thu thập và vận chuyển.

Với môi trường co giãn, phải tách node đã chủ động kết thúc khỏi node vẫn được kỳ vọng. Quy tắc này cần dựa trên inventory hoặc vòng đời hạ tầng phù hợp, không dựa duy nhất vào danh sách Agent còn xuất hiện trong Datadog.

Một cảnh báo thiếu Agent nên có danh tính ổn định, môi trường, vai trò và đường truy cập runbook. Group theo quá nhiều định danh tạm thời có thể tạo nhiều nhóm khó xử lý, nên chọn chiều phù hợp với trách nhiệm vận hành.

## 4. Lấy snapshot trạng thái trước khi thay đổi

Ví dụ lệnh Linux khi đã có quyền trên host đích:

```bash
sudo systemctl status datadog-agent
sudo datadog-agent status
sudo datadog-agent health
```

Lệnh service status xem lớp tiến trình; các subcommand của Agent cung cấp trạng thái và health theo phiên bản. Docker, Kubernetes và Windows có cách gọi phù hợp với môi trường, nên cần dùng hướng dẫn nền tảng tương ứng. [Tài liệu Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/), [Tài liệu Troubleshoot an Agent Check](https://docs.datadoghq.com/agent/troubleshooting/agent_check_status/).

Không cần chạy mọi lệnh một cách máy móc. Chọn câu hỏi rồi lấy bằng chứng đủ để trả lời.

Snapshot nên ghi:

- Thời điểm lấy, cùng timezone hoặc UTC.
- Host, node, pod hoặc container đang kiểm tra.
- Agent version và thời điểm khởi động.
- Cấu hình đang nạp và đường dữ liệu liên quan.
- Trạng thái integration, lỗi và queue ở thời điểm đó.
- Thay đổi gần nhất có thể liên quan.

Agent Status Page cung cấp các phần như Running Checks, lỗi cấu hình hoặc nạp check, Forwarder và Logs Agent; cách hiển thị có thể khác giữa phiên bản. Các số tích lũy phải được đọc cùng thời điểm Agent khởi động. [Tài liệu Agent Status Page](https://docs.datadoghq.com/agent/configuration/agent-status-page/).

Không restart trước khi lấy bằng chứng chỉ vì đó là thao tác quen thuộc. Restart có thể đổi trạng thái queue hoặc bộ đếm, làm mất một phần dấu vết cần giải thích. Nếu cần restart để khắc phục, ghi rõ căn cứ và cách xác nhận sau đó.

Khi so hai snapshot, hãy kiểm tra Agent có khởi động lại giữa hai lần không. Một counter giảm về nhỏ hơn không tự chứng minh hệ thống đã xử lý hết công việc; nó có thể đã bắt đầu một chu kỳ mới.

## 5. Giám sát integration theo instance và theo dữ liệu mong đợi

Một integration có thể có nhiều instance. Một instance thu thập thành công không chứng minh mọi đích đều thành công.

Tập bằng chứng nên gồm:

| Câu hỏi | Thông tin cần xem |
|---|---|
| Cấu hình đã được nạp chưa? | Instance hoặc check có thực sự tồn tại trong cấu hình chạy |
| Check có được lập lịch không? | Dấu hiệu đã chạy và thời gian liên quan |
| Có lỗi kết nối hoặc xác thực không? | Lỗi cụ thể của instance |
| Có dữ liệu phù hợp không? | Số mẫu và metric hoặc service check kỳ vọng |
| Thời gian chạy có bất thường không? | So sánh với nhịp chạy và baseline |
| Dữ liệu đã tới nơi dùng chưa? | Truy vấn với tags và cửa sổ đúng |

Ví dụ lệnh chẩn đoán check trên Linux theo tài liệu Datadog:

```bash
sudo -u dd-agent datadog-agent check <CHECK_NAME>
```

Cần thay tên check bằng tên được tài liệu integration xác nhận. Một lần chạy thủ công có thể truy cập hệ thống đích và tạo đầu ra chẩn đoán; hãy sử dụng trong phạm vi được phép, thay vì xem nó chỉ là đọc một tệp có sẵn. [Tài liệu Troubleshoot an Agent Check](https://docs.datadoghq.com/agent/troubleshooting/agent_check_status/).

Đừng coi 0 mẫu luôn là lỗi. Một integration theo sự kiện hoặc một đối tượng đã hết công việc có thể không tạo dữ liệu mới. Cần biết “không có dữ liệu” là trạng thái hợp lệ hay vi phạm kỳ vọng của nguồn đó.

Với dịch vụ thiết yếu, có thể định nghĩa một dữ liệu kiểm tra dự kiến hoặc một metric ổn định phù hợp. Câu hỏi quan trọng là liệu kiểm tra ấy chứng minh đúng chức năng đang cần giám sát hay chỉ chứng minh đích trả lời được một kết nối.

## 6. Phân loại lỗi thu thập trước khi đổ lỗi cho mạng

Khi một integration thiếu dữ liệu, hãy kiểm tra từ nơi tạo dữ liệu tới chặng gần nhất đã có bằng chứng:

| Nhóm lỗi giả định | Dấu hiệu | Bước làm rõ |
|---|---|---|
| Không có cấu hình instance | Không thấy đối tượng dự kiến trong trạng thái | Kiểm tra cấu hình hiệu lực và cơ chế phát hiện |
| Cấu hình không nạp được | Có lỗi parse hoặc loading | Xem lỗi cụ thể cùng phiên bản check |
| Sai quyền hoặc credentials | Đích từ chối thao tác cần thiết | Kiểm tra quyền của danh tính đang dùng |
| Đích không có dữ liệu phù hợp | Check chạy nhưng không có mẫu kỳ vọng | Đối chiếu đối tượng, query và khoảng thời gian |
| Quá chậm hoặc timeout | Thời gian thực thi tăng | Kiểm tra tải đích, đường kết nối và phạm vi thu thập |
| Dữ liệu có nhưng sai tags | Thấy ở phạm vi khác | Xác định nơi gắn và biến đổi metadata |

Một kiểm tra cấu hình có thể dùng:

```bash
sudo datadog-agent configcheck
```

Đầu ra cần được xử lý như thông tin cấu hình: xem đúng instance và che thông tin không cần thiết trước khi chia sẻ. Tài liệu Agent mô tả `configcheck` cho cấu hình đã được nạp và giải quyết của Agent đang chạy. [Tài liệu Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

Nếu một người quản trị chạy thử thành công nhưng Agent thất bại, hãy kiểm tra sự khác biệt về user, môi trường, namespace mạng, file mount và nguồn credentials. Một lệnh thành công ngoài container không chứng minh đường trong container tương ứng cũng hoạt động.

Sau khi sửa, cần xác nhận instance chạy trở lại và dữ liệu mới có đúng tags. Hết dòng lỗi trong log chỉ là một phần của tiêu chí khôi phục.

## 7. Dùng telemetry nội bộ đúng phiên bản integration

Integration **Datadog Agent** hiện thu telemetry nội bộ qua OpenMetrics và thay thế integration Agent Metrics cũ dựa trên `go_expvar`. Tên, type và tags có khác biệt; một số counter mới dùng hậu tố `.count`. Cần kiểm tra phiên bản, tập metric có sẵn và mapping trước khi dùng lại dashboard cũ. [Tài liệu Datadog Agent integration](https://docs.datadoghq.com/integrations/datadog-agent-openmetrics/).

Một số metric hiện hành để bắt đầu đánh giá:

| Metric | Ý nghĩa cần đọc đúng |
|---|---|
| `datadog.agent.forwarder.transactions.success.count` | Transactions gửi thành công |
| `datadog.agent.forwarder.transactions.errors.count` | Transactions lỗi, phân loại theo error type |
| `datadog.agent.forwarder.transactions.retry_queue_size` | Số transactions đang chờ retry |
| `datadog.agent.forwarder.transactions.dropped.count` | Transactions bị drop |
| `datadog.agent.logs_agent.logs_sent.count` | Log entries được gửi |
| `datadog.agent.logs_agent.destination_errors.count` | Lỗi mạng của đường Logs Agent |

Nguồn tên và ngữ nghĩa metric: [Datadog Agent integration](https://docs.datadoghq.com/integrations/datadog-agent-openmetrics/).

Bảng không phải danh sách mọi metric cần bật. Chỉ chọn những gì phục vụ đường dữ liệu đang giám sát, rồi xác nhận chúng thực sự có điểm và tags ở hệ thống.

Một transaction không bằng một log, một span hoặc một metric sample. Payload có thể gom nhiều đơn vị dữ liệu. Vì vậy, không lấy số transactions thành công trừ số log gửi rồi coi chênh lệch là dữ liệu mất.

Type cũng quan trọng. Gauge queue biểu diễn trạng thái tại thời điểm; count lỗi biểu diễn một lượng theo cách gửi và truy vấn của metric. Cần chọn cách hiển thị rate hoặc tổng phù hợp, tránh biến gauge thành “tổng queue trong ngày” không có ý nghĩa vận hành.

Nếu nâng Agent hoặc đổi integration, kiểm tra lại các truy vấn quan trọng trước khi mở rộng rollout. Một monitor ngừng có dữ liệu sau đổi tên metric có thể trông giống đường thu thập bị hỏng; cần phân biệt hai trường hợp bằng bằng chứng tại nguồn.

## 8. Đọc queue, retry và drop cùng với throughput

Queue tăng là dấu hiệu có chênh lệch giữa tốc độ vào và tốc độ xử lý, nhưng chưa tự chỉ ra nguyên nhân. Một đợt tải ngắn có thể tạo queue rồi tự được xử lý; một đường gửi bị chặn có thể khiến queue tăng kéo dài.

Mô hình đơn giản để suy luận:

```text
Q: số đơn vị đang chờ trong mô hình
λ: tốc độ vào
μ: tốc độ xử lý ra

Nếu λ > μ trong một khoảng, queue có xu hướng tăng.
Nếu μ > λ và các giả định giữ nguyên:
  thời gian xả phần queue hiện tại xấp xỉ Q / (μ - λ).
```

Đây là mô hình toán học, không phải công thức của từng queue trong Datadog Agent. Đơn vị và cách đo λ, μ phải tương thích.

Ví dụ giả định: Q = 1.200 đơn vị, vào 80 đơn vị/phút, ra 100 đơn vị/phút. Phần xử lý dư là 20 đơn vị/phút, nên mô hình dự báo khoảng 60 phút để xả queue nếu tốc độ giữ nguyên.

Từ đó có thể thiết kế cách đọc:

| Quan sát | Giả thuyết cần xem |
|---|---|
| Queue tăng, lỗi gửi tăng | Đích hoặc đường kết nối có vấn đề |
| Queue tăng, không thấy lỗi nhưng nguồn tăng mạnh | Năng lực xử lý có thể chưa theo kịp tải |
| Queue giảm, throughput ra tăng | Có thể đang phục hồi và xả backlog |
| Queue giảm, drop tăng | Chưa đủ căn cứ nói dữ liệu đã được giao |
| Queue không có dữ liệu | Cần phân biệt không tồn tại, không thu hoặc đường tự giám sát bị mất |

Trạng thái Forwarder trong Agent hiển thị các counters và queue liên quan; cần phân biệt retries, errors và drops khi đọc snapshot. [Tài liệu Agent Status Page](https://docs.datadoghq.com/agent/configuration/agent-status-page/#forwarder).

Không tăng buffer hoặc timeout một cách tự động. Cần biết nút thắt, giới hạn tài nguyên và ảnh hưởng tới độ trễ. Queue lớn có thể giữ thêm công việc chờ nhưng không sửa một endpoint sai hoặc credentials không hợp lệ.

Sau khi kết nối phục hồi, vẫn phải theo dõi backlog và dữ liệu đến muộn. Hết lỗi kết nối không có nghĩa độ trễ đã trở lại bình thường.

## 9. Kiểm tra mạng theo đúng đích và đúng nơi chạy

Agent khởi tạo kết nối ra Datadog; đích phụ thuộc sản phẩm và Datadog site. Vì vậy, cần đối chiếu endpoint của đường dữ liệu đang lỗi, không dùng một phép thử tới tên miền bất kỳ để đại diện cho mọi sản phẩm. [Tài liệu Network Traffic](https://docs.datadoghq.com/agent/configuration/network/).

Một chuỗi kiểm tra khái niệm:

| Lớp | Câu hỏi |
|---|---|
| Cấu hình đích | Site và endpoint hiệu lực có đúng tổ chức không? |
| DNS | Tên đích có được phân giải từ nơi Agent chạy không? |
| Đường kết nối | Có route, firewall hoặc policy phù hợp không? |
| Proxy | Agent có đang đi qua đúng proxy và cấu hình không? |
| TLS | Chuỗi chứng chỉ, tên đích và thời gian hệ thống có phù hợp không? |
| Phản hồi dịch vụ | Đích trả lời gì và lỗi thuộc lớp nào? |
| Payload | Đường gửi có chấp nhận dữ liệu cần vận chuyển không? |

Một ví dụ subcommand chẩn đoán:

```bash
sudo datadog-agent diagnose
```

Chức năng và tùy chọn cần được đọc theo `--help` của phiên bản cài đặt. [Tài liệu Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

Kiểm tra từ cùng host hoặc namespace mạng liên quan. Một laptop truy cập được Datadog không chứng minh Agent trong pod dùng proxy khác cũng truy cập được.

Đừng dùng ping thành công làm bằng chứng duy nhất rằng đường HTTPS của telemetry hoạt động. Tương tự, một lỗi TLS cần được giải thích bằng cấu hình và bằng chứng; tắt kiểm tra chứng chỉ không phải tiêu chí khôi phục một đường gửi đáng tin.

Nếu cấu hình site hoặc API key là giả thuyết, đối chiếu giá trị hiệu lực qua cơ chế được phép mà không chép secrets vào phiếu điều tra. Tài liệu troubleshooting của Datadog cũng yêu cầu kiểm tra site, key và proxy cùng trạng thái Agent. [Tài liệu Agent Troubleshooting](https://docs.datadoghq.com/agent/troubleshooting/).

Một thay đổi mạng dùng chung có thể tạo nhiều cảnh báo dữ liệu cùng lúc. Hãy nhóm theo đích, site, subnet hoặc proxy để tìm phần phụ thuộc chung trước khi xử lý từng host riêng.

## 10. Giám sát Logs từ nguồn mới ghi tới bản ghi có thể tìm

Với Logs, đường đầu vào có thể hỏng dù core Agent còn báo host metrics.

Các bằng chứng cần nối lại:

```text
Ứng dụng ghi log mới
  -> file/stdout hoặc nguồn tương ứng
  -> collector phát hiện và đọc được
  -> log được xử lý
  -> đường gửi hoạt động
  -> dữ liệu xuất hiện trong phạm vi sử dụng đã thiết kế
```

Tài liệu Datadog lưu ý phải có log mới để kiểm tra collection; quyền đọc file và quyền đi qua thư mục cũng cần đúng với user của Agent. Log rotation có thể làm thay đổi quyền hoặc đối tượng mà đường thu thập đọc. [Tài liệu Log Collection Troubleshooting Guide](https://docs.datadoghq.com/logs/guide/log-collection-troubleshooting-guide/).

Một tình huống giả định:

- Trước rotation, log mới đến bình thường.
- Sau rotation, ứng dụng vẫn ghi nhưng collector báo không đọc được đích.
- Host metrics và heartbeat vẫn đến.
- Lỗi tập trung ở một nguồn file.

Trong tình huống này, nên kiểm tra path, mount và quyền sau rotation trước khi đổi endpoint cloud.

Nếu collector đọc và gửi có bằng chứng nhưng truy vấn vẫn rỗng, cần chuyển sang kiểm tra phạm vi sau vận chuyển: tổ chức, site, thời gian, tags, parser, chính sách lưu và quyền xem. Không kết luận mất mạng chỉ từ màn hình tìm kiếm.

Dùng một log lab có định danh biết trước giúp kiểm tra đường đầu cuối. Nội dung nên tối giản, không mang dữ liệu khách hàng và không tạo thêm tải đáng kể.

Cũng cần kiểm tra log bị gộp dòng hoặc biến đổi: số dòng file không luôn bằng số log events ở đầu ra. Khi đối chiếu lượng, hãy nêu đơn vị và bước xử lý liên quan.

## 11. Giám sát APM và dữ liệu ứng dụng trên đường riêng

Nếu ứng dụng dùng SDK gửi tới Agent, có ít nhất hai chặng cần phân biệt:

1. Ứng dụng hoặc SDK tới điểm nhận trong môi trường.
2. Thành phần nhận tới Datadog.

Host metrics có mặt chỉ hỗ trợ hiểu một phần đường thứ hai; nó không chứng minh SDK đã kết nối được tới điểm nhận traces.

Datadog hướng dẫn tìm lỗi kết nối SDK–Agent trong tracer startup logs hoặc debug logs của ứng dụng. Các bằng chứng này giúp phân biệt ứng dụng chưa gửi được tới Agent với tình huống Agent nhận nhưng đường sau có vấn đề. [Tài liệu APM Connection Errors](https://docs.datadoghq.com/tracing/troubleshooting/connection_errors/).

Câu hỏi nên kiểm tra:

| Phần | Câu hỏi |
|---|---|
| Instrumentation | SDK có được bật và chạy trong tiến trình cần quan sát không? |
| Địa chỉ nhận | SDK dùng host, socket hoặc URL nào trong cấu hình hiệu lực? |
| Namespace | `localhost` đang trỏ tới container hoặc môi trường nào? |
| Điểm nhận | Thành phần nhận có bật đúng cơ chế và tiếp cận được không? |
| Phạm vi dữ liệu | Có request hoặc công việc mới để tạo tín hiệu không? |
| Chính sách | Sampling hoặc lựa chọn giữ có giải thích dữ liệu thiếu không? |
| Phạm vi tìm | Service, env và thời gian có đúng không? |

Bảng không yêu cầu mở mọi cổng hoặc bật mọi listener. Cần theo kiến trúc triển khai thực tế.

Nếu dùng OpenTelemetry hoặc collector trung gian, thêm từng chặng vào bản đồ và quan sát đầu vào/đầu ra tương ứng. Đừng áp tên metric nội bộ Agent cho một collector khác mà chưa kiểm tra ngữ nghĩa của nó.

Đối với DogStatsD hoặc đường nhận metric ứng dụng, nguyên tắc tương tự: xác minh client thực sự phát dữ liệu, đúng địa chỉ và định dạng, rồi mới kiểm tra bước gửi tiếp. Một cổng có listener chưa chứng minh mọi payload đã được parse và dùng đúng.

## 12. Đo độ mới dữ liệu và tính sẵn dùng đầu cuối

Liveness trả lời một thành phần còn hoạt động hay không. Freshness trả lời dữ liệu mới nhất có đủ gần hiện tại để sử dụng hay không.

Có thể định nghĩa chỉ tiêu nội bộ cho một nguồn:

```text
Tuổi dữ liệu sử dụng =
  thời điểm kiểm tra
  - thời điểm nguồn của dữ liệu mới nhất đã xác minh

Độ trễ của sự kiện kiểm tra =
  thời điểm quan sát được tại đích
  - thời điểm phát sự kiện kiểm tra
```

Cần ghi rõ timestamp nào được dùng. Timestamp trong payload, thời điểm đọc và thời điểm xử lý không phải luôn cùng nhau.

Ví dụ giả định: một nguồn phát mỗi phút. Agent vẫn gửi nhưng queue làm sự kiện mới nhất tại đích chậm 15 phút. Nếu đội trực cần điều tra biến động trong vài phút, heartbeat xanh chưa đáp ứng yêu cầu của họ.

Một kiểm tra đầu cuối có thể dùng tín hiệu lab định kỳ với:

| Thuộc tính do đội thiết kế | Mục đích |
|---|---|
| Định danh nguồn kiểm tra | Biết đường nào được thử |
| Sequence hoặc mã sự kiện | Phân biệt lần phát |
| Thời điểm phát | Tính độ trễ có căn cứ |
| Env và service | Tìm đúng phạm vi |
| Thời điểm quan sát tại đích | Chứng minh có thể sử dụng |

Đây là hợp đồng kiểm tra nội bộ, không phải fields mặc định của Datadog.

Không cần đưa một sequence duy nhất vào tag metric tạo chuỗi mới liên tục. Có thể thiết kế tín hiệu có các chiều ổn định và giữ định danh chi tiết ở dạng phù hợp với loại telemetry.

Đồng hồ cũng cần được kiểm tra. Nếu nguồn và nơi quan sát lệch giờ, phép trừ có thể tạo độ trễ âm hoặc rất lớn. Agent status có thông tin clock hỗ trợ đối chiếu, nhưng vẫn cần hiểu đồng hồ của chính nguồn ứng dụng. [Tài liệu Agent Status Page](https://docs.datadoghq.com/agent/configuration/agent-status-page/#clocks).

Đối với nguồn vốn không phát liên tục, freshness cần gắn với nhịp nghiệp vụ. Không cảnh báo chỉ vì một nguồn theo lịch chưa tạo dữ liệu trước lịch dự kiến.

## 13. Thiết kế cảnh báo theo tác động và xử lý no-data

Không nên tạo một cảnh báo riêng cho mọi counter. Hãy chọn các tình huống làm đội vận hành mất khả năng sử dụng telemetry:

| Tình huống cần phát hiện | Căn cứ có thể dùng | Hành động đầu tiên |
|---|---|---|
| Agent kỳ vọng không còn báo | Inventory cùng heartbeat hoặc host monitor | Xác nhận node còn tồn tại và phạm vi mất tín hiệu |
| Integration thiết yếu lỗi kéo dài | Trạng thái instance và dữ liệu kỳ vọng | Xem lỗi cụ thể, quyền và đích |
| Đường gửi suy giảm | Lỗi gửi cùng queue hoặc throughput | Xác định endpoint và nhóm bị ảnh hưởng |
| Có drop | Bộ đếm hoặc dấu hiệu drop đúng loại | Ghi khoảng rủi ro mất bằng chứng và xử lý nút thắt |
| Dữ liệu đến chậm | Kiểm tra freshness đầu cuối | Phân biệt backlog, clock và nhịp nguồn |
| Mất tự giám sát | Tín hiệu nội bộ không còn trong khi inventory còn | Dùng đường quan sát độc lập |

Host monitor của Datadog có thể theo dõi việc host có còn gửi dữ liệu dựa trên service check Agent; cần chọn phạm vi và điều kiện phù hợp nền tảng. Nó bổ sung cho việc kiểm tra integration và dữ liệu đầu cuối, không thay thế các kiểm tra đó. [Tài liệu Host Monitor](https://docs.datadoghq.com/monitors/types/host/).

Với mỗi cảnh báo, xác định:

```text
Đối tượng kỳ vọng:
Nhịp dữ liệu:
Cửa sổ đánh giá:
Thời gian chờ khi khởi tạo:
Cách xử lý no-data:
Điều kiện khôi phục:
Nhóm nhận:
Runbook và dữ liệu cần xem:
```

No-data không phải số 0. Nếu không còn quan sát lỗi gửi vì Agent mất kết nối, biến phần thiếu thành 0 sẽ tạo cảm giác đường gửi không có lỗi. Cần giữ trạng thái “không biết” khi chưa đủ bằng chứng.

Đối với máy co giãn hoặc job ngắn, cảnh báo cần hiểu vòng đời. Một nhóm mới cần thời gian khởi tạo hợp lý; một node đã được xóa có chủ đích không nên tạo cảnh báo kéo dài như node quan trọng đang mất telemetry.

Khi nhiều host cùng mất một đường gửi, nhóm theo phụ thuộc chung có thể giúp giảm nhiều thông báo trùng nhau. Tuy vậy, cần giữ được danh sách phạm vi bị ảnh hưởng để biết những hệ thống nào đang thiếu bằng chứng.

Điều kiện khôi phục nên đòi hỏi tín hiệu có ích trở lại qua cửa sổ phù hợp. Một điểm heartbeat đơn lẻ chưa đủ chứng minh backlog, drop và freshness đã ổn định.

## 14. Theo dõi tài nguyên, thay đổi cấu hình và chi phí tự giám sát

Agent cũng dùng tài nguyên. Khi CPU, memory, file handles hoặc giới hạn container trở thành nút thắt, hoạt động thu thập có thể bị ảnh hưởng.

Một bảng điều tra theo triệu chứng:

| Quan sát | Phần cần xem |
|---|---|
| Restart đi cùng memory tăng | Giới hạn tài nguyên, nguyên nhân kết thúc và cấu hình thu thập |
| Check chạy chậm sau thêm instance | Số đối tượng, phạm vi query và tải đích |
| Queue tăng khi traffic tăng | Khả năng xử lý, mạng và kích thước dữ liệu |
| Nhiều context metric mới | Tags hoặc cardinality phát sinh |
| Debug tạo lượng lớn log nội bộ | Phạm vi và hạn kết thúc debug |
| Chỉ phiên bản mới gặp lỗi | Khác biệt cấu hình, metric và hành vi qua rollout |

Bảng định hướng điều tra, không suy ra một nguyên nhân chỉ từ một dấu hiệu.

Nên ghi phiên bản Agent, phiên bản check, cách cài đặt và thay đổi cấu hình cùng thời điểm. Khi dữ liệu biến động sau rollout, nhóm theo cohort phiên bản có thể giúp tìm phần ảnh hưởng.

Việc giám sát Agent cũng cần kiểm soát dữ liệu tạo thêm. Thu mọi metric nội bộ và group theo mọi định danh tạm có thể tăng chi phí mà không tăng khả năng hành động. Chọn tập chỉ tiêu nhỏ có câu hỏi rõ ràng, bổ sung chi tiết khi điều tra có phạm vi.

Một cấu hình debug tạm thời cần có:

- Mục tiêu điều tra.
- Nhóm host hoặc component áp dụng.
- Thời điểm bắt đầu và hạn kết thúc.
- Người chịu trách nhiệm.
- Nơi lưu cùng quyền truy cập.
- Cách trở lại mức log thông thường.

Không chỉnh nhiều giới hạn cùng lúc để làm biểu đồ đẹp hơn. Mỗi thay đổi cần có giả thuyết, kết quả mong đợi và bằng chứng xác nhận. Nếu không, đội có thể làm lỗi tạm biến mất nhưng không hiểu rủi ro tái diễn.

## 15. Runbook: tìm chặng hỏng bằng bằng chứng gần nhất

Khi nhận cảnh báo thiếu dữ liệu, dùng một trình tự ưu tiên phạm vi và bằng chứng.

### Bước 1: xác định tác động

Ghi loại telemetry, dịch vụ, môi trường, thời điểm dữ liệu cuối cùng và phần hạ tầng kỳ vọng. Hỏi dữ liệu có thiếu toàn bộ hay chỉ một nhóm.

Không dùng câu “Datadog đang lỗi” làm kết luận ban đầu; đó chỉ là mô tả nơi đang nhìn thấy triệu chứng.

### Bước 2: xác định chặng cuối đã được chứng minh

Một bảng ngắn có thể dùng:

| Chặng | Có bằng chứng mới không? | Bằng chứng |
|---|---|---|
| Nguồn phát | Có / không / chưa biết | Sự kiện hoặc điểm đo mẫu |
| Thu thập | Có / không / chưa biết | Trạng thái nguồn và instance |
| Xử lý | Có / không / chưa biết | Dữ liệu hoặc lỗi liên quan |
| Gửi | Có / không / chưa biết | Trạng thái, counters và phản hồi |
| Sử dụng tại đích | Có / không / chưa biết | Truy vấn đúng phạm vi |

Đi tới đoạn giữa “đã biết có” và “chưa chứng minh có” để chọn kiểm tra tiếp theo. Cách này thu hẹp điều tra hơn việc chạy mọi lệnh có sẵn.

### Bước 3: so sánh với nhóm không bị ảnh hưởng

Nếu cùng một service chỉ lỗi ở một subnet, so cấu hình mạng và phiên bản. Nếu cùng một node chỉ logs lỗi, so các đường sản phẩm thay vì xem mọi thành phần Agent như một khối.

Một nhóm đối chứng hữu ích cần có điều kiện đủ giống; không so máy lab chưa có tải với production rồi kết luận khác biệt là lỗi.

### Bước 4: kiểm chứng giả thuyết và thay đúng một phạm vi

Ví dụ giả thuyết: sau rotation, Agent không đọc được file mới. Kiểm tra user, path và quyền của chính file mới. Nếu bằng chứng phù hợp, sửa theo quyền hạn và quy trình, rồi tạo hoặc chờ dữ liệu mới để xác nhận.

Nếu giả thuyết sai, ghi kết quả loại trừ để người khác không lặp lại cùng bước.

### Bước 5: khôi phục khả năng sử dụng

Kiểm tra dữ liệu mới tới, tags đúng, queue xử lý được và độ trễ về mức chấp nhận. Ghi riêng khoảng dữ liệu cũ có thể thiếu; không tuyên bố đã khôi phục lịch sử chỉ vì luồng mới hoạt động.

Một runbook tốt kết thúc bằng kết quả có thể chứng minh, không chỉ bằng thao tác restart hoặc thay cấu hình.

## 16. Ba tình huống luyện phân biệt nguyên nhân

### Tình huống A: host metrics đến, integration cơ sở dữ liệu thiếu

Dữ liệu giả định:

| Quan sát | Kết quả |
|---|---|
| Heartbeat Agent | Có điểm mới |
| Host metrics | Có điểm mới |
| Một integration instance | Báo lỗi xác thực |
| Forwarder | Không có dấu hiệu suy giảm tương ứng |
| Nhóm instance khác | Vẫn có dữ liệu |

Hướng ưu tiên là danh tính, quyền hoặc credentials của instance đó. Chưa có căn cứ cho rằng toàn bộ đường gửi tới Datadog đã hỏng.

Tiêu chí xác nhận: instance chạy phù hợp, dữ liệu mới có đúng phạm vi và không cần thay đổi các đường đang hoạt động.

### Tình huống B: queue tăng sau đổi proxy

Dữ liệu giả định:

| Thời điểm | Lỗi gửi trong cửa sổ | Queue cuối cửa sổ | Dữ liệu đầu cuối |
|---|---:|---:|---|
| Trước thay đổi | Thấp theo baseline | Nhỏ theo baseline | Đúng nhịp |
| Sau thay đổi | Tăng | Tăng liên tục | Chậm dần |
| Sau sửa đường kết nối | Giảm | Đang giảm | Còn đến muộn |

Bảng không dùng tên metric hay ngưỡng mặc định; nó minh họa quan hệ cần kiểm tra.

Sau khi sửa, chưa nên đóng sự cố ở dòng thứ ba chỉ vì lỗi đã giảm. Cần xác nhận queue xả và dữ liệu sử dụng đủ mới. Nếu có drop, cần ghi nhận khoảng bằng chứng bị ảnh hưởng.

### Tình huống C: logs mất sau rotation nhưng core Agent còn tốt

Dữ liệu giả định:

- Ứng dụng vẫn ghi file mới.
- Agent status cho nguồn log có lỗi đọc.
- Host metrics và heartbeat vẫn có.
- Vấn đề bắt đầu đúng đợt rotation.
- File cũ và mới có cấu hình quyền khác nhau.

Hướng ưu tiên là path, mount, quyền và cơ chế rotation. Không cần đổi site hoặc tăng timeout cloud để giải quyết một lỗi đọc tại nguồn đã có bằng chứng.

Sau khắc phục, kiểm tra bằng log mới có định danh biết trước, đồng thời xác nhận rotation tiếp theo giữ đúng quyền. Một lần đọc được hiện tại chưa đủ để ngăn lỗi tái diễn ở lần xoay file sau.

Cả ba tình huống đều dùng cùng nguyên tắc: tìm chặng cuối có bằng chứng, chọn giả thuyết giải thích được phạm vi và xác nhận kết quả ở đường sử dụng.

## 17. Thực hành thiết kế giám sát cho một nhóm lab

Bài thực hành có thể hoàn thành bằng thiết kế trên giấy. Nếu có môi trường thử nghiệm được cấp quyền, chỉ kiểm chứng trong phạm vi đó; không cần cố làm hỏng đường production.

### Phạm vi giả định

Có năm node lab dự kiến chạy Agent. Mỗi node có host metrics; một nhóm có integration ứng dụng; một dịch vụ tạo logs và traces.

Lập bảng:

| Node | Được kỳ vọng hoạt động? | Vai trò | Chủ sở hữu | Đường telemetry cần có |
|---|---|---|---|---|
| lab-1 | Có | Checkout | Team ứng dụng | Host, logs, traces |
| lab-2 | Có | Checkout | Team ứng dụng | Host, logs, traces |
| lab-3 | Có | Database lab | Team dữ liệu | Host, integration |
| lab-4 | Có | Worker | Team ứng dụng | Host, metrics ứng dụng |
| lab-5 | Có | Worker | Team ứng dụng | Host, metrics ứng dụng |

Đây là inventory của bài tập, không phải dữ liệu khám phá từ tài khoản.

### Thiết kế tín hiệu

Với mỗi đường, ghi:

```text
Tín hiệu tại nguồn:
Tín hiệu thu thập:
Tín hiệu gửi:
Kiểm tra đầu cuối:
Nhịp bình thường:
Trạng thái no-data hợp lệ:
Điều kiện cảnh báo:
Điều kiện khôi phục:
```

Ví dụ, lab-3 cần có một integration instance đúng đích, không chỉ một heartbeat Agent. Checkout cần một dấu hiệu cho chặng SDK đến Agent và một bằng chứng có thể tìm ở đích.

### Xử lý tình huống inventory

Giả định chỉ bốn trong năm node có heartbeat mới. Chưa kết luận coverage là tốt vì dashboard chỉ hiển thị bốn node xanh.

Cần hỏi node còn lại có thực sự vẫn được kỳ vọng không. Nếu có, ghi thiếu 1/5 đối tượng kỳ vọng trong mô hình. Nếu node được chủ động kết thúc, cập nhật inventory theo quy trình và nêu thời điểm hiệu lực.

Không xóa node khỏi mẫu số chỉ để cảnh báo tự hết khi chưa có căn cứ vòng đời.

### Kiểm chứng trên lab nếu được phép

Có thể chọn một kiểm tra có phạm vi, như quan sát một integration với dữ liệu biết trước hoặc gửi một sự kiện lab tối giản theo đường đã có. Ghi thời điểm, định danh, cấu hình và kết quả ở từng chặng.

Nếu thử nghiệm có thay đổi, cần có phương án trở lại cấu hình phù hợp và tiêu chí kết thúc. Bài học không yêu cầu chạy các lệnh thay đổi hoặc tạo sự cố thực tế.

Sản phẩm hoàn thành gồm bản đồ đường dữ liệu, inventory kỳ vọng, tập monitor đề xuất và một runbook có bằng chứng đầu cuối. Không cần tạo thật mọi monitor để chứng minh đã hiểu thiết kế.

## 18. Xác nhận phục hồi và lưu bằng chứng vận hành

Trước khi đóng một vấn đề telemetry, cần trả lời:

| Nội dung | Bằng chứng mong muốn |
|---|---|
| Thành phần hoạt động | Trạng thái tiến trình và health phù hợp |
| Integration phục hồi | Instance và dữ liệu mới đáp ứng kỳ vọng |
| Đường gửi phục hồi | Kết nối, throughput và lỗi được giải thích |
| Backlog được xử lý | Queue và freshness trở lại mức cần dùng |
| Không che phần mất | Drop hoặc khoảng thiếu dữ liệu được ghi nhận |
| Metadata đúng | Host, service, env và định danh nguồn phù hợp |
| Cảnh báo phục hồi đúng | Điều kiện hết cảnh báo có căn cứ |
| Ngăn tái diễn | Có thay đổi cấu hình, quyền hoặc runbook cần theo dõi |

Nếu cần chuyển cho bộ phận hỗ trợ, gói thông tin nên có phạm vi, timeline, phiên bản, topology rút gọn, lỗi đã che thông tin không cần thiết và các kiểm tra đã làm.

Agent Flare là cơ chế gom cấu hình và logs chẩn đoán để gửi Datadog Support; công cụ có bước kiểm tra trước khi upload. Việc tạo hoặc gửi cần nằm trong quy trình được phép của tổ chức, với nội dung được xem xét phù hợp trước khi chia sẻ. [Tài liệu Agent Flare](https://docs.datadoghq.com/agent/troubleshooting/send_a_flare/).

Không cần đưa toàn bộ secrets hoặc dữ liệu ứng dụng vào phiếu sự cố để giải thích đường vận chuyển. Chọn bằng chứng đủ để xác định thành phần, thời điểm và lỗi.

Một ghi chú kết thúc có thể viết:

```text
Nguyên nhân đã xác minh:
Phạm vi ảnh hưởng:
Khoảng thời gian:
Thay đổi khắc phục:
Bằng chứng luồng mới:
Trạng thái backlog và độ trễ:
Dữ liệu lịch sử còn thiếu hoặc chưa xác minh:
Hành động tiếp theo và chủ sở hữu:
```

Giám sát telemetry đạt mục tiêu khi đội vận hành biết tín hiệu nào còn tin cậy, đoạn nào đang thiếu bằng chứng và cách chứng minh dữ liệu đã trở lại trạng thái sử dụng được.
