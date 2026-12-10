# Đối chiếu số yêu cầu đã gửi, hoàn thành, thất bại và còn chờ

Trong kiểm thử độ tin cậy và tải, số request mà công cụ phát ra không nhất thiết bằng số request mà hệ thống tiếp nhận, hoàn thành hoặc trả kết quả. Một request có thể bị mất trên đường truyền, bị từ chối, timeout trong khi server vẫn đang xử lý, được retry nhiều lần hoặc được tiếp nhận nhưng còn nằm trong hàng đợi. Nếu chỉ nhìn throughput hoặc tỷ lệ HTTP 2xx, nhóm có thể kết luận hệ thống xử lý tốt dù công việc đang tồn đọng, giao dịch bị mất hoặc một phần kết quả chưa xác định.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào mục tiêu SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Mục tiêu là phân biệt request attempt với thao tác nghiệp vụ, xác định các trạng thái đã gửi, được tiếp nhận, hoàn thành, thất bại và còn chờ, xây dựng phép đối chiếu số lượng ở cả client lẫn server, rồi dùng bằng chứng đó để phát hiện mất request, backlog, retry storm và kết quả chưa rõ sau timeout.

## 1. Vì sao phải đối chiếu số lượng?

Một bài kiểm thử có thể báo công cụ đã gửi 10.000 request mỗi giây, nhưng server chỉ tiếp nhận 8.000 request mỗi giây. Nếu 2.000 request còn lại bị chặn trước khi gửi, rớt do giới hạn của load generator hoặc timeout trên mạng, số liệu server-side sẽ không thể giải thích toàn bộ lượng tải dự kiến. Ngược lại, server có thể tiếp nhận 10.000 công việc mỗi giây nhưng chỉ hoàn thành 7.000; hàng đợi sẽ tăng dần dù API tiếp tục trả `202 Accepted` nhanh.

Đối chiếu số lượng giúp trả lời:

- Công cụ dự kiến phát bao nhiêu yêu cầu và thực sự gửi được bao nhiêu?
- Server hoặc gateway tiếp nhận bao nhiêu yêu cầu hợp lệ?
- Có bao nhiêu thao tác hoàn thành đúng kết quả nghiệp vụ?
- Có bao nhiêu thao tác thất bại cuối cùng và nguyên nhân thuộc nhóm nào?
- Có bao nhiêu thao tác còn trong hàng đợi hoặc đang xử lý tại thời điểm chụp số liệu?
- Có bao nhiêu request timeout hoặc mất kết nối mà chưa biết server đã thực hiện hay chưa?
- Retry có làm tăng số attempt, tạo trùng tác dụng phụ hoặc che giấu lỗi ban đầu không?
- Sau khi ngừng phát tải và chờ hệ thống xử lý hết backlog, còn công việc nào chưa được giải quyết?

Phép đối chiếu đặc biệt quan trọng trong soak test, overload test, fault injection, failover và kiểm thử xử lý bất đồng bộ. Nó cho biết hệ thống có thật sự hoàn tất công việc đã nhận hay chỉ tiếp tục nhận thêm yêu cầu trong khi năng lực xử lý phía sau đã suy giảm.

## 2. Phân biệt request attempt và thao tác nghiệp vụ

Trước khi đếm, cần xác định đơn vị đang được đếm. Một **attempt** là một lần gửi request qua mạng. Một **logical operation** là thao tác nghiệp vụ mà người dùng muốn thực hiện, chẳng hạn tạo một đơn hàng. Một logical operation có thể sinh nhiều attempt do retry, chuyển hướng hoặc gọi lại sau timeout.

Ví dụ, người dùng gửi yêu cầu tạo đơn với idempotency key `order-request-781`. Client timeout và gửi lại cùng yêu cầu hai lần. Hệ thống nhìn thấy ba request attempt, nhưng về nghiệp vụ chỉ có một logical operation và phải tạo tối đa một đơn hàng.

| Đơn vị | Được đếm khi nào? | Dùng để trả lời |
|---|---|---|
| Offered request | Bộ tạo tải dự kiến phát một request theo lịch | Mức tải mục tiêu được yêu cầu |
| Sent attempt | Client thực sự bắt đầu gửi một lần request | Khả năng phát tải và số lần thử trên mạng |
| Accepted request/job | Điểm tiếp nhận xác nhận đã nhận yêu cầu hợp lệ hoặc tạo job | Lượng công việc hệ thống đã nhận trách nhiệm xử lý |
| Logical operation | Một thao tác nghiệp vụ duy nhất theo operation ID/idempotency key | Số công việc người dùng thực sự yêu cầu |
| Completion | Thao tác đạt trạng thái cuối thành công theo quy tắc nghiệp vụ | Throughput hoàn thành hữu ích |
| Terminal failure | Thao tác kết thúc ở trạng thái thất bại theo quy tắc | Số công việc không thể hoàn tất thành công |
| Pending | Thao tác đã được tiếp nhận nhưng chưa có trạng thái cuối | Backlog và công việc còn tồn đọng |
| Unknown | Chưa đủ bằng chứng để xác định server đã nhận hoặc đã hoàn tất hay chưa | Khoảng trống đối soát cần điều tra |

Không được cộng số attempt với số logical operation trong cùng một phép cân đối. Hãy giữ riêng `attempt_id`, `request_id` và `operation_id` hoặc idempotency key. Khi retry, mỗi lần gửi có attempt ID riêng nhưng vẫn liên kết với cùng logical operation.

## 3. Mô hình vòng đời và trạng thái request

Một request đồng bộ đơn giản có thể đi từ client qua gateway đến service rồi trả kết quả. Một request bất đồng bộ có thể được tiếp nhận, đưa vào queue, xử lý bởi consumer và chỉ hoàn tất sau một khoảng thời gian. Vì vậy, cần định nghĩa trạng thái theo điểm quan sát.

### 3.1. Các mốc cơ bản

1. **Offered:** load generator lên lịch tạo request theo profile.
2. **Sent:** client bắt đầu gửi request; thời điểm này cần được ghi nhận ở phía client.
3. **Received/accepted:** gateway hoặc service xác nhận đã nhận và chịu trách nhiệm xử lý theo hợp đồng.
4. **Queued:** công việc đã được lưu vào hàng đợi hoặc outbox và chờ worker.
5. **Processing:** worker hoặc service đang xử lý thao tác.
6. **Completed:** thao tác đạt trạng thái thành công cuối cùng và đã được xác minh.
7. **Failed:** thao tác kết thúc thất bại, không còn chờ retry tự động trong phạm vi quy trình.
8. **Cancelled:** thao tác bị hủy theo quy tắc được hỗ trợ.
9. **Unknown:** client không biết kết quả hoặc không thể tìm thấy trạng thái cuối qua nguồn đối chiếu.

`Queued` và `Processing` thường là các trạng thái con của `Pending`. Một công việc được chấp nhận không có nghĩa là đã hoàn thành. Ví dụ, `202 Accepted` chỉ chứng minh server đã tiếp nhận theo hợp đồng API; nó không chứng minh consumer đã xử lý xong.

### 3.2. Sơ đồ trạng thái minh họa

```mermaid
stateDiagram-v2
    [*] --> Offered
    Offered --> Sent: Client phát request
    Sent --> Rejected: Gateway từ chối
    Sent --> Accepted: Server xác nhận tiếp nhận
    Sent --> Unknown: Timeout hoặc mất kết nối
    Accepted --> Queued: Lưu job/message
    Accepted --> Processing: Xử lý đồng bộ
    Queued --> Processing: Worker nhận job
    Processing --> Completed: Kết quả nghiệp vụ hợp lệ
    Processing --> Failed: Lỗi cuối cùng
    Processing --> Queued: Retry có kiểm soát
    Queued --> Cancelled: Hủy được chấp nhận
    Unknown --> Completed: Đối soát thấy đã hoàn tất
    Unknown --> Failed: Đối soát thấy thất bại
    Unknown --> Pending: Xác nhận vẫn đang xử lý
```

Sơ đồ này mô tả các trạng thái khái quát. Mỗi hệ thống cần định nghĩa rõ thời điểm một request được xem là accepted, khi nào lỗi trở thành terminal failure và quy trình xử lý một kết quả unknown. Không được chuyển unknown thành failed chỉ vì client hết thời gian chờ: server có thể đã commit tác dụng phụ trước khi kết nối bị ngắt.

## 4. Cân đối số lượng ở phía client

Với một tập request attempt được phát trong một cohort xác định, tại thời điểm chụp số liệu, mỗi attempt cần được phân loại thành một trạng thái quan sát được. Một phép cân đối ở client có thể viết:

\[
N_{sent} = N_{response\_success} + N_{response\_error} + N_{timeout/disconnect} + N_{in\_flight}
\]

Trong đó:

- `N_sent`: số attempt client thực sự gửi.
- `N_response_success`: số attempt nhận được response và response đáp ứng tiêu chí kỹ thuật đã định.
- `N_response_error`: số attempt nhận được response lỗi hoặc bị từ chối.
- `N_timeout/disconnect`: số attempt timeout, connection reset hoặc mất phản hồi trước khi biết kết quả.
- `N_in_flight`: số attempt vẫn đang chờ response tại thời điểm snapshot.

Đây là cân đối theo attempt. Nếu bộ tạo tải bỏ lỡ lịch phát trước khi gửi, số đó thuộc `offered_but_not_sent` và phải được báo riêng:

\[
N_{offered} = N_{sent} + N_{not\_sent}
\]

`N_not_sent` có thể do generator quá tải, giới hạn worker, rate limiter của công cụ hoặc lịch phát bị trễ. Không tính những request chưa gửi là lỗi server, nhưng phải công khai chúng vì bài thử không đạt tải mục tiêu đã định.

Một response kỹ thuật thành công chưa chắc là logical operation thành công. Ví dụ, response `202` được tính vào nhóm response accepted, nhưng logical operation vẫn pending cho đến khi kết quả cuối được xác minh.

## 5. Cân đối số lượng ở phía server

Ở phía server, nên cân đối theo các logical operation duy nhất đã được tiếp nhận. Tại một thời điểm snapshot, có thể dùng:

\[
N_{accepted} = N_{completed} + N_{failed} + N_{pending} + N_{cancelled} + N_{unresolved}
\]

Trong đó:

- `N_accepted`: số operation duy nhất mà điểm tiếp nhận đã xác nhận và chịu trách nhiệm xử lý.
- `N_completed`: operation đã hoàn tất thành công theo tiêu chí nghiệp vụ.
- `N_failed`: operation đã kết thúc ở trạng thái thất bại cuối cùng.
- `N_pending`: operation vẫn đang queued hoặc processing, chưa có trạng thái cuối.
- `N_cancelled`: operation được hủy theo quy tắc và trạng thái hủy đã được xác nhận.
- `N_unresolved`: operation đã được tiếp nhận nhưng chưa thể xác định trạng thái đáng tin cậy do thiếu log, lỗi trạng thái hoặc mất dữ liệu đối chiếu.

Các nhóm trong công thức phải loại trừ lẫn nhau tại cùng thời điểm. Nếu một operation chuyển từ pending sang completed, nó phải rời nhóm pending và được cộng vào completed; không cộng dồn các bộ đếm trạng thái hiện tại như thể chúng là sự kiện độc lập.

`N_unresolved` không phải một trạng thái nghiệp vụ mong muốn. Đây là nhóm đối soát để làm lộ khoảng trống bằng chứng. Nếu có operation unresolved, không được báo cáo rằng mọi công việc đã hoàn tất chỉ vì tổng completed và failed khớp với một con số kỳ vọng.

### 5.1. Phân rã pending

Để biết backlog nằm ở đâu, tách pending thành:

\[
N_{pending} = N_{queued} + N_{processing}
\]

Nếu hệ thống có nhiều queue hoặc stage, phân rã thêm theo queue, consumer group, partition hoặc loại công việc. Cần đảm bảo mỗi operation chỉ được tính một lần trong snapshot; một message đang retry không được tính đồng thời ở cả queue chính và retry queue nếu đó là cùng một logical operation.

### 5.2. Đếm unique operation và duplicate attempt

Trong hệ thống có retry, số lần request nhận được có thể lớn hơn số logical operation. Hãy dùng operation ID hoặc idempotency key để khử trùng ở cấp nghiệp vụ, đồng thời giữ số attempt để đo retry overhead.

Ví dụ: 1.000 logical operation tạo ra 1.120 attempt. Nếu 1.000 operation đều hoàn tất, throughput nghiệp vụ là 1.000 completion; 120 attempt bổ sung là retry overhead. Không báo 1.120 giao dịch hoàn tất.

## 6. Kết quả timeout và trạng thái unknown

Timeout thường bị diễn giải sai thành thất bại cuối cùng. Khi client không nhận được response, có ít nhất ba khả năng:

1. Request chưa đến server hoặc bị mất trước điểm tiếp nhận.
2. Server đã nhận nhưng chưa hoàn tất; công việc vẫn pending.
3. Server đã hoàn tất tác dụng phụ hoặc commit, nhưng response bị mất trên đường về client.

Do đó, timeout ở client là kết quả của một attempt, không đủ để xác định trạng thái cuối của logical operation. Cần truy vấn trạng thái bằng operation ID, idempotency key hoặc correlation ID; đối chiếu log phía server, transaction marker và nguồn dữ liệu nghiệp vụ.

Nếu không thể xác định, giữ trạng thái unresolved/unknown và báo số lượng riêng. Retry chỉ an toàn khi API hỗ trợ idempotency hoặc có cơ chế deduplication phù hợp. Nếu client tạo operation ID mới cho mỗi lần retry, hệ thống có thể tạo tác dụng phụ trùng.

### 6.1. Quy tắc phân loại timeout

| Quan sát ở client | Bằng chứng phía server | Phân loại logical operation |
|---|---|---|
| Timeout trước khi có response | Không tìm thấy operation ở điểm tiếp nhận sau khi đối chiếu đầy đủ | Chưa được xác nhận tiếp nhận; cần ghi riêng với attempt timeout |
| Timeout | Operation có trạng thái queued/processing | Pending |
| Timeout | Operation đã commit và kết quả nghiệp vụ hợp lệ | Completed; response của attempt bị mất |
| Timeout | Operation có trạng thái thất bại cuối | Failed |
| Timeout | Thiếu log hoặc không truy vấn được trạng thái | Unresolved; không tự suy đoán |

Thời hạn chờ để đối soát cần được định nghĩa. Nếu chờ quá ngắn, công việc hoàn tất muộn bị gắn nhãn unresolved; nếu chờ vô hạn, lỗi mất message hoặc consumer bị kẹt sẽ bị che khuất. Ghi lại cả trạng thái tại thời điểm snapshot và kết quả cuối sau thời hạn drain/settlement.

## 7. Phân biệt event count, current state và cohort

Một nguyên nhân phổ biến khiến phép cân đối sai là trộn bộ đếm sự kiện với số lượng trạng thái hiện tại.

- **Event counter:** đếm số sự kiện xảy ra trong một khoảng, ví dụ số lần request được accepted trong một phút.
- **Current-state gauge:** đo số operation hiện đang pending hoặc đang processing tại thời điểm lấy mẫu.
- **Cohort count:** đếm các operation thuộc cùng nhóm theo thời điểm gửi hoặc tiếp nhận, rồi theo dõi kết quả cuối của nhóm đó.

Không thể lấy số accepted trong phút này trừ số completed trong cùng phút rồi kết luận chính xác backlog mới, vì completed trong phút này có thể thuộc các request được accepted từ phút trước. Muốn cân đối theo thời gian, cần gắn operation ID và theo dõi cohort hoặc dùng event ledger có timestamp và trạng thái.

### 7.1. Cửa sổ event-time và processing-time

Một operation có thể được gửi lúc 10:00, accepted lúc 10:00:01, completed lúc 10:00:40. Nếu thống kê theo thời điểm sự kiện xảy ra, accepted thuộc cửa sổ 10:00 nhưng completion có thể thuộc cửa sổ sau. Điều này bình thường và không có nghĩa request bị mất.

Nên lưu ít nhất:

- `sent_at`: thời điểm client bắt đầu gửi attempt.
- `accepted_at`: thời điểm điểm tiếp nhận xác nhận operation.
- `started_at`: thời điểm worker bắt đầu xử lý nếu có.
- `completed_at` hoặc `failed_at`: thời điểm trạng thái cuối được ghi nhận.
- `observed_at`: thời điểm hệ thống giám sát thu thập sự kiện.

Phân biệt event time với observation/processing time giúp xử lý sự kiện đến muộn, telemetry trễ và clock skew. Các đồng hồ cần được đồng bộ hoặc có cách hiệu chỉnh sai lệch phù hợp.

### 7.2. Theo dõi cohort đến khi kết thúc

Để kiểm tra đầy đủ, chọn một cohort operation được gửi trong khoảng thời gian xác định. Sau khi ngừng phát tải, tiếp tục theo dõi đến khi:

- Mọi operation đã có trạng thái cuối; hoặc
- Đạt deadline drain/settlement đã quy định và phần còn lại được báo pending/unresolved.

Ghi riêng số liệu tại thời điểm ngừng phát và sau khi drain. Nếu chỉ chụp ngay lúc dừng tải, các operation hợp lệ đang xử lý có thể bị nhầm thành thất bại. Nếu không chụp snapshot ban đầu, backlog tồn tại trước bài thử có thể bị gán nhầm cho workload mới.

## 8. Throughput, backlog và thời gian chờ

Throughput cần được đo ở nhiều điểm:

- Offered rate: tốc độ request mà profile yêu cầu.
- Sent rate: tốc độ attempt client thực sự gửi.
- Accepted rate: tốc độ logical operation được tiếp nhận.
- Completion rate: tốc độ logical operation hoàn tất đúng.
- Failure rate: tốc độ operation đi vào trạng thái thất bại cuối.

Trong một hệ thống ổn định, sau giai đoạn warm-up, completion rate dài hạn cần theo kịp accepted rate nếu backlog không được phép tăng liên tục. Nếu accepted rate cao hơn completion rate trong thời gian dài, pending sẽ tích lũy.

Backlog không chỉ là số lượng job. Hãy đo cả tuổi công việc lâu nhất (*oldest pending age*), thời gian chờ trong queue, queue depth theo từng loại, consumer lag và tốc độ drain. Một queue có 10.000 job nhưng xử lý 5.000 job/giây có thể ít rủi ro hơn queue 100 job mà không có consumer hoạt động.

### 8.1. Quan hệ giữa backlog, arrival và completion

Trong một khoảng thời gian, thay đổi số công việc chưa hoàn tất có thể mô tả đơn giản:

\[
Backlog_{end} = Backlog_{start} + Accepted - Terminal\_outcomes
\]

Trong đó `Terminal_outcomes` là số operation chuyển sang completed, failed hoặc cancelled trong cùng phạm vi và cửa sổ. Nếu số accepted lớn hơn số terminal outcomes, backlog tăng; nếu nhỏ hơn, backlog giảm. Cần dùng cùng đơn vị logical operation và cùng phạm vi thời gian.

### 8.2. Little's Law

Trong hệ thống ổn định, quan hệ Little thường được biểu diễn:

\[
L = \lambda W
\]

Trong đó:

- `L` là số công việc trung bình trong hệ thống (đang chờ cộng đang xử lý).
- `λ` là throughput trung bình của công việc đi qua hệ thống.
- `W` là thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu hệ thống ổn định ở mức 200 operation/giây và thời gian trung bình từ accepted đến completion là 2 giây, số operation trung bình trong hệ thống xấp xỉ 400. Quan hệ này hữu ích để kiểm tra tính hợp lý của metric queue và latency.

Little's Law giả định hệ thống ổn định và các đại lượng được đo nhất quán. Khi backlog tăng không giới hạn hoặc workload chưa ổn định, không dùng công thức để suy ra thời gian chờ một cách máy móc.

## 9. Xây dựng phép đối chiếu bằng ID và event ledger

Muốn giải thích chênh lệch giữa client và server, cần có định danh xuyên suốt. Một cấu trúc dữ liệu kiểm thử có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| `operation_id` | ID duy nhất cho logical operation |
| `attempt_id` | ID riêng cho từng lần gửi/retry |
| `idempotency_key` | Khóa ngăn tác dụng phụ trùng khi thao tác được gửi lại |
| `correlation_id` | Liên kết sự kiện qua gateway và nhiều dịch vụ |
| `sent_at` | Mốc client bắt đầu gửi |
| `accepted_at` | Mốc server xác nhận tiếp nhận |
| `terminal_status` | completed, failed, cancelled hoặc chưa có trạng thái cuối |
| `terminal_at` | Thời điểm trạng thái cuối được ghi nhận |
| `result_reference` | Mã giao dịch hoặc bản ghi nghiệp vụ để đối soát |

Event ledger nên lưu sự kiện append-only hoặc một nguồn kỳ vọng độc lập đủ tin cậy để tái dựng lịch sử. Với mỗi operation, có thể có nhiều event như accepted, queued, processing, retry, completed. Không ghi đè lịch sử khiến nhóm mất khả năng giải thích vì sao operation đã retry hoặc chuyển trạng thái.

Ví dụ một record event:

```json
{
  "operation_id": "op-000781",
  "attempt_id": "attempt-03",
  "idempotency_key": "create-order-781",
  "correlation_id": "trace-9af2",
  "event": "completed",
  "event_time": "2026-12-10T10:15:32.120+07:00",
  "result_reference": "order-781"
}
```

Đây là dữ liệu giả lập. Không đưa token, thông tin cá nhân hoặc dữ liệu thanh toán vào ledger kiểm thử nếu không cần thiết. Có thể dùng ID tổng hợp để liên kết log, trace và kết quả nghiệp vụ.

## 10. Đối chiếu trong các kiểu kiểm thử độ tin cậy

### 10.1. Load test và capacity test

Ở mỗi mức tải, ghi offered, sent, accepted, completed, failed, pending và unresolved. Nếu sent rate thấp hơn offered rate, kiểm tra load generator. Nếu accepted rate thấp hơn sent rate, kiểm tra gateway, network, rate limit và lỗi kết nối. Nếu completion rate thấp hơn accepted rate kéo dài, kiểm tra worker capacity, dependency, queue và database.

Không tuyên bố hệ thống chịu được một mức RPS chỉ dựa trên offered rate. Phải nêu rõ mức tải đã thực sự gửi, được tiếp nhận và hoàn tất đúng.

### 10.2. Soak/endurance test

Theo dõi các bộ đếm tích lũy và gauge pending theo thời gian. Một hệ thống có thể bắt đầu với completion rate bằng accepted rate nhưng dần suy giảm do memory leak, pool cạn hoặc consumer lag. Nếu pending tăng liên tục dù offered rate không đổi, cần kiểm tra xu hướng và oldest pending age.

Sau khi ngừng tải, đo thời gian drain và xác minh không còn operation thất lạc. Một bài soak chỉ được xem là hoàn tất khi nhóm đã đối soát cohort hoặc ghi rõ công việc chưa kết thúc.

### 10.3. Overload và backpressure

Khi tải vượt capacity, hệ thống có thể từ chối sớm, giới hạn queue hoặc áp dụng backpressure. Đây có thể là hành vi đúng nếu được thiết kế để bảo vệ chức năng cốt lõi. Cần phân loại request bị từ chối rõ ràng và xác minh chúng không bị báo nhầm là completed.

Quan sát:

- Tỷ lệ offered-to-sent và sent-to-accepted.
- Số request bị reject do rate limit hoặc capacity.
- Pending, queue depth và oldest age.
- Retry rate và số attempt trên mỗi operation.
- Completion rate sau khi tải giảm.
- Số operation unresolved hoặc bị mất.

Nếu hệ thống từ chối có kiểm soát và backlog không tăng vô hạn, nó có thể có resilience tốt hơn một hệ thống tiếp nhận tất cả nhưng không bao giờ xử lý hết.

### 10.4. Fault injection và failover

Khi làm dependency chậm, dừng node hoặc ngắt mạng, theo dõi từng operation qua ID. Một số attempt có thể timeout nhưng operation vẫn hoàn tất sau đó. Kiểm tra client retry có dùng cùng idempotency key, server có deduplicate và trạng thái cuối có thể truy vấn được hay không.

Sau failover, đối chiếu:

- Số operation đã accepted trước sự cố.
- Số operation completed/failed/cancelled tại snapshot.
- Số operation pending trong queue hoặc đang xử lý.
- Số operation unresolved do response hoặc log bị mất.
- Số duplicate attempt và tác dụng phụ nghiệp vụ thực tế.
- RTO/RPO và trạng thái cuối sau khi backlog được drain.

### 10.5. Kiểm thử khôi phục dữ liệu

Sau restore, không chỉ kiểm tra database có mở được. Đối chiếu manifest operation đã accepted trước sự cố với dữ liệu khôi phục, trạng thái terminal và message liên quan. Xác minh các giao dịch đã xác nhận còn tồn tại, các công việc chưa hoàn tất có thể tiếp tục an toàn và không tạo tác dụng phụ trùng khi phát lại.

## 11. Ví dụ: đối chiếu một bài thử API tạo đơn

Giả sử load generator lên lịch 10.000 logical operation tạo đơn. Do mỗi operation có thể retry, tổng số attempt thực tế là 10.400.

Phía client ghi nhận:

| Chỉ số | Số lượng |
|---|---:|
| Offered logical operations | 10.000 |
| Sent attempts | 10.400 |
| Attempt nhận response thành công kỹ thuật | 9.850 |
| Attempt nhận response lỗi | 250 |
| Attempt timeout/mất kết nối | 200 |
| Attempt còn in-flight tại snapshot | 100 |

Các nhóm attempt ở đây phải được hiểu theo cùng một snapshot; nếu attempt có nhiều lần response hoặc retry, event ledger cần phân biệt từng attempt và kết quả cuối của operation. Con số 9.850 response thành công kỹ thuật không đồng nghĩa 9.850 đơn hàng đã hoàn tất.

Sau khi đối chiếu operation ID với server, nhóm thu được:

| Trạng thái logical operation tại snapshot | Số lượng |
|---|---:|
| Completed đúng nghiệp vụ | 8.900 |
| Failed cuối cùng | 300 |
| Pending (queued hoặc processing) | 650 |
| Cancelled hợp lệ | 50 |
| Unresolved | 100 |
| **Tổng accepted unique operations** | **10.000** |

Phép cân đối server-side khớp 10.000 operation đã accepted. Tuy nhiên, 650 operation còn pending và 100 unresolved cho thấy bài thử chưa thể kết luận tất cả công việc đã được xử lý. Sau khi ngừng tải và chờ drain theo deadline, nhóm đối chiếu lại. Nếu 600 pending hoàn tất, 30 thất bại cuối và 20 vẫn pending quá deadline; 100 unresolved được điều tra thành 70 completed, 20 failed và 10 chưa đủ bằng chứng, báo cáo cuối phải phản ánh các trạng thái mới và giữ 10 unresolved.

Nhóm cũng kiểm tra 10.400 attempt so với 10.000 operation để xác định 400 attempt bổ sung đến từ retry. Nếu retry không tạo đơn trùng, cơ chế idempotency hoạt động trong tình huống thử. Nếu có 40 đơn trùng, dù số operation được báo completed vẫn cao, bài thử không đạt bất biến nghiệp vụ.

## 12. Các chỉ số cần báo cáo

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Phát tải | Offered rate, offered count, not-sent count | Bộ tạo tải có đạt profile mục tiêu không? |
| Client | Sent attempts, response success/error, timeout, in-flight | Điều gì xảy ra với từng lần gửi? |
| Tiếp nhận | Accepted unique operations, reject rate | Hệ thống nhận trách nhiệm xử lý bao nhiêu công việc? |
| Kết quả | Completed, failed terminal, cancelled | Bao nhiêu công việc có trạng thái cuối? |
| Tồn đọng | Pending, queued, processing, oldest pending age | Còn bao nhiêu công việc và chúng đã chờ bao lâu? |
| Đối soát | Unresolved, missing ID, duplicate side effect | Khoảng trống hoặc sai lệch dữ liệu là bao nhiêu? |
| Retry | Attempt per operation, retry rate, deduplication count | Chi phí retry và hiệu quả idempotency ra sao? |
| Hiệu năng | Completion throughput, latency p50/p95/p99 | Công việc hoàn tất đúng với tốc độ và thời gian nào? |
| Phục hồi | Drain time, RTO, RPO, post-recovery backlog | Hệ thống xử lý hết công việc tồn sau lỗi ra sao? |

Nên phân rã theo endpoint, loại operation, tenant, dependency, vùng và giai đoạn thử khi phù hợp. Tránh dùng operation ID hoặc request ID làm nhãn metric có cardinality cao; lưu ID trong log/trace hoặc ledger để truy vết từng trường hợp.

## 13. Quy trình thực hiện phép đối chiếu

1. **Chốt đơn vị đếm:** phân biệt offered operation, sent attempt, accepted unique operation và kết quả nghiệp vụ.
2. **Định nghĩa trạng thái:** nêu rõ accepted, completed, failed, pending, cancelled và unresolved.
3. **Thiết lập ID:** tạo operation ID, attempt ID, idempotency key và correlation ID xuyên suốt.
4. **Định nghĩa cohort và cửa sổ:** xác định nhóm operation theo thời điểm gửi/accepted, snapshot time và deadline drain.
5. **Thiết lập nguồn đo hai phía:** thu metric/event từ load generator, gateway, service, queue, worker và hệ thống dữ liệu.
6. **Đo baseline:** xác minh phép cân đối khớp trong điều kiện tải bình thường trước khi tăng tải hoặc gây lỗi.
7. **Chạy workload và fault:** theo dõi các trạng thái, retry, timeout, backlog và kết quả trong từng giai đoạn.
8. **Ngừng phát và drain:** tiếp tục theo dõi cohort đến khi hoàn tất hoặc hết deadline đã định.
9. **Đối soát:** so sánh ID, event ledger, dữ liệu nghiệp vụ và các bộ đếm; điều tra mọi chênh lệch.
10. **Báo cáo:** nêu tải thực tế, throughput hoàn thành, thất bại, pending, unresolved, retry overhead và giới hạn bằng chứng.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Định nghĩa operation và attempt] --> B[Phát tải và ghi ID]
    B --> C[Đo sent và accepted]
    C --> D[Theo dõi completed, failed, pending]
    D --> E[Chụp snapshot và ngừng phát tải]
    E --> F[Drain đến deadline]
    F --> G[Đối chiếu client, server và dữ liệu nghiệp vụ]
    G --> H{Cân đối và bất biến đạt?}
    H -->|Có| I[Lưu bằng chứng và kết luận]
    H -->|Không| J[Phân loại chênh lệch và điều tra]
```

## 14. Những sai lầm thường gặp

- **Đếm attempt như giao dịch:** retry làm số request lớn hơn số thao tác nghiệp vụ duy nhất.
- **Coi `202 Accepted` là completed:** công việc có thể vẫn queued hoặc processing.
- **Coi timeout là failed cuối cùng:** server có thể đã commit nhưng response bị mất.
- **Chỉ dùng bộ đếm client:** không biết server đã tiếp nhận và hoàn tất gì.
- **Chỉ dùng bộ đếm server:** bỏ qua request load generator không gửi được hoặc mất trước điểm tiếp nhận.
- **Cộng event counter với gauge trạng thái:** trộn các đơn vị và cửa sổ khiến phép cân đối sai.
- **So accepted và completed trong cùng phút mà không theo cohort:** công việc hoàn tất có thể thuộc cohort trước.
- **Không theo dõi pending sau khi dừng tải:** backlog có thể tiếp tục tồn tại dù bài thử đã kết thúc.
- **Gộp unknown vào failed hoặc bỏ qua:** làm mất thông tin về kết quả chưa xác định và rủi ro giao dịch.
- **Không đối chiếu tác dụng phụ:** operation có thể được báo completed nhưng tạo đơn, thanh toán hoặc message trùng.
- **Không kiểm tra load generator:** công cụ không đạt offered rate nhưng kết quả bị diễn giải là giới hạn server.
- **Không lưu ID xuyên suốt:** không thể giải thích request nào bị mất, retry hoặc hoàn tất muộn.

## 15. Tiêu chí hoàn tất và báo cáo

Một bài kiểm thử có phép đối chiếu đáng tin cậy cần ghi:

1. Định nghĩa rõ request attempt, logical operation và điểm xác nhận accepted.
2. Công thức cân đối phía client và server, với các nhóm loại trừ lẫn nhau.
3. Cohort, cửa sổ event-time, snapshot time và deadline drain.
4. Số offered, sent, not-sent, accepted, completed, failed, pending, cancelled và unresolved.
5. Retry overhead, số attempt trên mỗi operation và kết quả deduplication/idempotency.
6. Throughput hoàn thành, latency, queue depth, oldest pending age và thời gian drain.
7. Bằng chứng từ load generator, gateway, service, queue, worker và nguồn dữ liệu nghiệp vụ.
8. Kết quả đối soát missing/duplicate operation, dữ liệu và tác dụng phụ.
9. Giới hạn telemetry, sai lệch đồng hồ, request không truy vết được và giả định còn lại.

Trước khi kết luận, xác minh các bộ đếm dùng cùng đơn vị và phạm vi, trạng thái pending được chụp tại một thời điểm rõ ràng, các operation timeout đã được đối soát hoặc giữ ở unresolved, và cohort đã được theo dõi đến deadline. Nếu số lượng không khớp, báo chính xác phần chênh lệch và nguồn bằng chứng còn thiếu; không tự phân bổ chênh lệch vào nhóm completed hoặc failed để làm cho tổng bằng nhau.

Đối chiếu số yêu cầu đã gửi, hoàn thành, thất bại và còn chờ giúp phân biệt tải mà hệ thống được yêu cầu xử lý với công việc thực sự được hoàn tất. Khi tách attempt khỏi logical operation, theo dõi trạng thái xuyên suốt, đo backlog và xử lý timeout như một kết quả có thể chưa xác định, nhóm có thể phát hiện request bị mất, retry gây trùng, consumer chậm và backlog không được drain — những vấn đề mà một con số RPS hoặc tỷ lệ response thành công đơn lẻ không thể chỉ ra.
