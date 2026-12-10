# Kiểm tra retry có backoff mà không tạo giao dịch trùng

Retry giúp một thao tác vượt qua lỗi tạm thời như timeout, kết nối bị reset hoặc dependency trả lỗi quá tải. Nhưng trong hệ thống phân tán, timeout không cho biết chắc thao tác đã thất bại. Server có thể đã commit giao dịch rồi response bị mất trên đường về. Nếu client gửi lại như một thao tác mới, hệ thống có thể tạo hai đơn hàng, hai lần giữ chỗ hoặc hai khoản thanh toán cho cùng một ý định nghiệp vụ.

Một thiết kế retry đáng tin cậy cần giải quyết đồng thời hai vấn đề: **thử lại có kiểm soát** và **nhận diện cùng một ý định nghiệp vụ qua nhiều lần gửi**. Exponential backoff cùng jitter giảm áp lực lên dependency đang suy giảm; idempotency key và lưu trạng thái xử lý giúp ngăn side effect bị thực hiện lặp. Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, kết nối retry behavior với fault injection, SLI/SLO, tính nhất quán dữ liệu và bằng chứng phục hồi.

## 1. Vì sao retry có thể tạo giao dịch trùng

Giả sử client gửi yêu cầu tạo đơn hàng. Server ghi đơn vào database và commit thành công, nhưng kết nối bị ngắt trước khi response đến client. Client chỉ thấy timeout. Nếu gửi lại bằng một request mới, server có thể tạo đơn thứ hai vì không biết đó là lần thử lại của cùng một ý định.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Order Service
    participant D as Database
    C->>S: Create order (request A)
    S->>D: INSERT order
    D-->>S: COMMIT OK
    Note over S,C: Response bị mất trên mạng
    C--xS: Timeout
    C->>S: Retry như request mới (request B)
    S->>D: INSERT order lần nữa
    D-->>S: COMMIT OK
    Note over D: Hai order cho một ý định nghiệp vụ
```

Điểm quan trọng là kết quả của request đầu có thể **không xác định đối với client** dù server đã hoàn tất. Đây là ambiguous outcome. Không thể giải quyết bằng cách chỉ tăng timeout hoặc giảm số lần retry; cần một định danh ổn định để server nhận ra các lần gửi thuộc cùng một thao tác.

Retry cũng có thể tạo trùng khi:

- Worker thực hiện side effect rồi chết trước khi ACK message.
- API gateway retry trong khi client cũng retry, tạo nhiều tầng gửi lại.
- Người dùng bấm nút nhiều lần hoặc ứng dụng mobile tự gửi lại sau reconnect.
- Hai request cùng lúc mang cùng ý định nhưng server không có cơ chế deduplicate nguyên tử.
- Idempotency record hết hạn trước khi client hoặc queue gửi lại.
- Một key được tái sử dụng cho payload khác nhưng server không phát hiện xung đột.

## 2. Phân biệt retry và idempotency

Hai cơ chế giải quyết hai vấn đề khác nhau:

- **Retry policy** quyết định có gửi lại hay không, gửi khi nào, tối đa bao nhiêu lần và dừng ở thời điểm nào.
- **Idempotency** bảo đảm nhiều lần gửi cùng một ý định không tạo thêm side effect sau lần xử lý hợp lệ đầu tiên.

Một thao tác idempotent có thể được gọi nhiều lần mà trạng thái cuối tương đương với một lần gọi. Ví dụ, đặt trạng thái đơn hàng thành `CANCELLED` có thể idempotent nếu cùng một lệnh không tạo thêm tác dụng phụ. Ngược lại, lệnh “trừ 100 đơn vị số dư” không tự idempotent: thực hiện hai lần sẽ trừ hai lần.

Idempotency key là một định danh do caller tạo hoặc nhận từ API, đại diện cho một ý định nghiệp vụ. Mọi lần retry của cùng ý định phải dùng lại key đó. Một thao tác mới có ý định khác phải có key mới, ngay cả khi payload giống nhau.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Retry | Có nên thử lại thao tác này không? | Timeout tạm thời, 503 hoặc 429 |
| Backoff | Chờ bao lâu trước lần thử tiếp theo? | Tăng thời gian chờ theo cấp số nhân |
| Jitter | Làm sao tránh nhiều client retry cùng lúc? | Thêm độ ngẫu nhiên vào thời gian chờ |
| Idempotency key | Các request nào thuộc cùng ý định? | `order-create:checkout-8172` |
| Deduplication | Server nhận ra request đã xử lý chưa? | Tìm operation theo key trong kho bền vững |
| Reconciliation | Kết quả bên ngoài có thực sự xảy ra không? | Tra cứu payment provider theo merchant reference |

Idempotency không đồng nghĩa với đảm bảo “exactly once” trên toàn bộ hệ thống. Thực tế thường là delivery at-least-once kết hợp deduplication và idempotent side effect để đạt hiệu quả nghiệp vụ tương đương một lần. Mỗi ranh giới bên ngoài cần cơ chế riêng hoặc quy trình đối soát.

## 3. Chọn lỗi nào được phép retry

Không phải mọi lỗi đều có thể khắc phục bằng cách gửi lại. Retry lỗi không thể phục hồi có thể làm tăng tải, kéo dài thời gian thất bại hoặc lặp side effect.

| Kết quả/lỗi | Chính sách thường phù hợp | Lý do |
|---|---|---|
| Connection reset trước khi có response | Có thể retry với cùng idempotency key | Kết quả có thể chưa rõ; server phải deduplicate |
| Timeout khi gọi dependency | Có thể retry nếu còn deadline và thao tác an toàn | Không biết server đã xử lý hay chưa |
| HTTP 502/503/504 | Thường retry có giới hạn | Có thể là lỗi tạm thời ở gateway/service |
| HTTP 429 | Tuân thủ `Retry-After` hoặc quota policy | Dependency đang giới hạn tốc độ |
| Validation error (4xx cụ thể) | Không retry tự động | Payload cần sửa, gửi lại không làm lỗi biến mất |
| Authentication/authorization failure | Không retry liên tục; làm mới credential nếu policy cho phép | Có thể tạo tải và che giấu lỗi quyền |
| Business conflict | Không retry mù quáng | Trạng thái nghiệp vụ cần được đọc và quyết định lại |
| Database deadlock/serialization conflict | Có thể retry transaction toàn phần nếu transaction được thiết kế an toàn | Cần chạy lại từ đầu với cùng ý định và khóa phù hợp |
| Idempotency key cùng payload khác | Không retry như request hợp lệ | Đây là xung đột hợp đồng, cần trả lỗi rõ |

Phân loại dựa trên semantics của API và dependency, không chỉ dựa vào mã HTTP. Ví dụ, một 500 có thể được trả sau khi side effect đã commit; một lỗi kết nối có thể xảy ra trước khi request rời client hoặc sau khi server nhận đủ dữ liệu. Dù phân loại nào, lần retry của cùng ý định vẫn phải giữ idempotency key.

## 4. Exponential backoff và jitter

Nếu nhiều client retry ngay lập tức khi dependency phục hồi, chúng có thể tạo một đợt tải đột biến (retry storm). Exponential backoff tăng khoảng chờ theo số lần thử để giảm tốc độ gọi lại.

Một công thức cơ bản:

\[
delay_n = \min(cap, base \times 2^{n-1})
\]

Trong đó `base` là thời gian chờ ban đầu, `cap` là giới hạn tối đa và `n` là số thứ tự lần retry. Nếu mọi client dùng cùng lịch, chúng vẫn có thể đồng bộ. Vì vậy, thêm jitter:

\[
sleep_n \sim Uniform(0, delay_n)
\]

Đây là full jitter: thời gian chờ được chọn ngẫu nhiên trong khoảng từ 0 đến `delay_n`. Một số hệ thống dùng equal jitter hoặc decorrelated jitter; cần chọn một policy nhất quán và đo tác động.

Ví dụ với `base = 200 ms`, `cap = 5 s`:

| Lần retry | Backoff tối đa trước jitter | Khoảng full jitter |
|---|---:|---:|
| 1 | 200 ms | 0–200 ms |
| 2 | 400 ms | 0–400 ms |
| 3 | 800 ms | 0–800 ms |
| 4 | 1.6 s | 0–1.6 s |
| 5 | 3.2 s | 0–3.2 s |
| 6 trở đi | 5 s (cap) | 0–5 s |

Các giá trị chỉ minh họa. `base`, `cap` và số lần retry cần dựa trên latency dependency, SLO, deadline người dùng và quota. Backoff không được làm request vượt deadline hoặc giữ tài nguyên không cần thiết quá lâu.

Nếu server trả `Retry-After`, client nên tuân thủ theo hợp đồng và vẫn có thể thêm jitter sau mốc tối thiểu để tránh nhiều client cùng thức dậy. Cần xử lý đúng cả dạng số giây và HTTP date nếu API hỗ trợ.

## 5. Giới hạn retry bằng deadline và retry budget

Số lần retry tối đa ở một client chưa đủ để kiểm soát tổng tải. Một request có thể đi qua gateway, service A, service B và database client; nếu mỗi lớp tự retry ba lần, một thao tác ban đầu có thể khuếch đại thành nhiều chục lời gọi.

Các giới hạn cần thiết:

- **Per-attempt timeout:** thời gian tối đa cho mỗi lần gọi.
- **End-to-end deadline:** tổng thời gian còn lại cho cả hành trình, gồm backoff và các lần thử.
- **Max attempts:** số lần thử tối đa, tính rõ có bao gồm lần đầu hay không.
- **Retry budget:** giới hạn tổng retry theo service, dependency, tenant hoặc khoảng thời gian.
- **Concurrency limit:** giới hạn số request đang retry để không chiếm hết worker/connection.
- **Circuit breaker:** tạm ngừng gọi dependency khi tỷ lệ lỗi hoặc latency vượt policy.

Trước mỗi lần retry, kiểm tra thời gian còn lại. Nếu `remaining_deadline` nhỏ hơn backoff cộng timeout tối thiểu cần thiết, dừng và trả trạng thái phù hợp. Không ngủ chờ nếu request đã hết hạn.

Nên chọn một lớp chịu trách nhiệm retry cho mỗi ranh giới gọi. Nếu cả client, SDK, gateway và service đều retry mà không phối hợp, số lần gọi tăng theo tích số. Ghi rõ lớp nào retry, lớp nào chỉ truyền lỗi và cách chia sẻ deadline/budget.

## 6. Idempotency key phải đại diện cho ý định nghiệp vụ

Key cần được tạo một lần ở ranh giới nơi ý định được hình thành, rồi giữ nguyên qua timeout, reconnect, queue redelivery và retry. Không tạo key mới trong mỗi lần thử.

Một key tốt cần:

- Duy nhất trong phạm vi được định nghĩa, thường kết hợp tenant/account, operation type và key do caller cung cấp.
- Không chứa thông tin bí mật hoặc dữ liệu cá nhân dễ đoán.
- Ổn định qua mọi lần retry của cùng một ý định.
- Không bị tái sử dụng cho một thao tác mới trong thời gian retention.
- Được ràng buộc với fingerprint của payload đã chuẩn hóa.

Ví dụ, caller tạo `Idempotency-Key: checkout-8172-payment-01` khi bắt đầu thanh toán. Nếu request timeout và caller gửi lại, nó phải gửi cùng key. Nếu người dùng thực hiện một khoản thanh toán khác, caller tạo key mới.

Server nên lưu cả key và payload fingerprint. Nếu cùng key nhưng payload khác, trả conflict thay vì trả lại response cũ hoặc thực hiện side effect mới. Fingerprint nên dựa trên các trường nghiệp vụ có ý nghĩa sau khi chuẩn hóa; bỏ qua trường không ảnh hưởng như thứ tự JSON key hoặc timestamp transport nếu hợp đồng cho phép.

## 7. Lưu idempotency record và side effect một cách nguyên tử

Đối với side effect nằm trong cùng database, idempotency record và thay đổi nghiệp vụ cần được commit trong cùng transaction hoặc bằng một cơ chế đảm bảo tương đương.

Một bảng lưu trữ có thể có cấu trúc:

```sql
CREATE TABLE idempotency_records (
    scope_id          VARCHAR(100) NOT NULL,
    idempotency_key   VARCHAR(200) NOT NULL,
    request_hash      VARCHAR(128) NOT NULL,
    operation_status  VARCHAR(30) NOT NULL,
    response_code     INTEGER,
    response_body     TEXT,
    resource_id       VARCHAR(100),
    created_at        TIMESTAMP NOT NULL,
    expires_at        TIMESTAMP NOT NULL,
    PRIMARY KEY (scope_id, idempotency_key)
);
```

Đây là schema minh họa; kiểu dữ liệu, partitioning và retention phụ thuộc database. Luồng xử lý cơ bản:

1. Nhận key, xác thực caller và chuẩn hóa payload.
2. Tính request fingerprint.
3. Bắt đầu transaction và tạo idempotency record với unique key.
4. Nếu record đã tồn tại, so fingerprint; nếu khác thì trả conflict; nếu đã hoàn tất thì trả kết quả đã lưu.
5. Nếu đây là request mới, thực hiện thay đổi nghiệp vụ trong cùng transaction.
6. Lưu resource ID và kết quả trả về trong idempotency record.
7. Commit transaction; chỉ sau đó trả response thành công.

Unique constraint là lớp bảo vệ quan trọng khi hai request cùng key đến đồng thời. Cả hai không được cùng đi qua nhánh “chưa tồn tại” rồi tạo hai giao dịch. Transaction isolation và xử lý unique conflict phải được kiểm tra trên database thực tế.

Nếu record được ghi ở một database còn side effect xảy ra ở hệ thống khác, hai thao tác không tự động nguyên tử. Khi đó cần dùng idempotency của provider, transactional outbox/inbox, saga hoặc quy trình reconciliation phù hợp; chỉ lưu key nội bộ là chưa đủ.

## 8. Xử lý request đồng thời cùng idempotency key

Hai request cùng key có thể đến trước khi request đầu hoàn tất. Hệ thống cần định nghĩa hành vi:

- Một request giành quyền xử lý theo unique constraint/lock/claim có lease.
- Request còn lại chờ trong giới hạn, nhận trạng thái `PROCESSING`, hoặc nhận response có thể retry theo hợp đồng.
- Khi request đầu hoàn tất, các request sau nhận cùng kết quả đã lưu.
- Nếu worker chết khi đang xử lý, lease hoặc trạng thái recovery cho phép tiếp tục mà không lặp side effect.
- Nếu không xác định được side effect bên ngoài đã xảy ra chưa, chuyển sang reconciliation thay vì chạy lại như request mới.

Không giữ transaction database mở trong thời gian gọi một dependency chậm nếu điều đó gây lock kéo dài hoặc cạn connection. Có thể dùng trạng thái `IN_PROGRESS` cùng lease/owner token, nhưng khi đó phải thiết kế recovery cho worker chết, lease hết hạn và side effect đã xảy ra trước khi trạng thái được cập nhật.

## 9. Khi side effect nằm ở hệ thống bên ngoài

Thanh toán, gửi email, vận chuyển hoặc cấp quyền bên ngoài thường không nằm trong cùng transaction database của service. Một transaction nội bộ không thể tự rollback side effect đã xảy ra ở provider.

Các biện pháp thường cần phối hợp:

- Gửi idempotency key ổn định tới provider nếu API hỗ trợ.
- Lưu provider request/reference ID cùng operation nội bộ.
- Dùng outbox để ghi ý định gửi lệnh cùng transaction dữ liệu nội bộ.
- Dùng inbox/deduplication ở consumer để nhận message lặp an toàn.
- Khi timeout không rõ kết quả, truy vấn provider bằng merchant reference hoặc idempotency key trước khi gửi lại.
- Đối soát định kỳ giao dịch nội bộ với provider để phát hiện thiếu/trùng.
- Dùng saga/compensation cho quy trình nhiều bước, nhưng hiểu rằng compensation là một tác dụng nghiệp vụ mới, không phải rollback vật lý.

Nếu provider không hỗ trợ idempotency và không có API tra cứu trạng thái, có thể không thể retry an toàn sau ambiguous outcome. Khi đó, chuyển giao dịch sang trạng thái cần đối soát/thủ công là an toàn hơn việc gửi lại mù quáng.

## 10. Retention của idempotency key và kết quả

Idempotency record phải tồn tại đủ lâu để bao phủ mọi khả năng retry hoặc redelivery hợp lệ:

- Thời gian retry tối đa của client và SDK.
- Queue retention, visibility timeout và dead-letter replay window.
- Retry từ gateway, job nền hoặc người dùng reconnect.
- Thời gian xử lý reconciliation và hỗ trợ khách hàng.
- Độ trễ tối đa của message/event có thể được phát lại.

Nếu key hết hạn quá sớm, một retry muộn có thể bị xem như ý định mới và tạo giao dịch trùng. Nếu giữ quá lâu, storage tăng và key có thể ngăn một ý định mới hợp lệ nếu caller tái sử dụng key. Cần quy định rõ scope, retention, cách dọn dẹp và response khi key đã hết hạn.

Không xóa idempotency record đang `IN_PROGRESS` hoặc `REQUIRES_REVIEW` chỉ vì TTL thông thường. Các trạng thái này cần policy xử lý riêng. Với giao dịch tài chính hoặc nghiệp vụ có yêu cầu audit, retention có thể dài hơn thời gian retry kỹ thuật và phải tuân theo chính sách dữ liệu.

## 11. Kết hợp retry với circuit breaker và load shedding

Backoff giảm tần suất retry nhưng không đủ khi dependency vẫn không khỏe. Circuit breaker có thể chặn lời gọi trong một khoảng thời gian, còn load shedding từ chối công việc vượt capacity để bảo vệ hệ thống.

Một policy hợp lý cần:

- Không retry lỗi validation hoặc business error.
- Dùng backoff có cap và jitter cho lỗi tạm thời.
- Tôn trọng deadline và retry budget.
- Mở circuit khi dependency có dấu hiệu suy giảm theo ngưỡng đã định.
- Cho phép số probe giới hạn ở Half-open.
- Không để retry queue chiếm hết worker hoặc connection.
- Dừng retry khi caller đã hủy hoặc deadline đã hết.
- Giữ idempotency key qua mọi lớp gọi và mọi lần phát lại.

Khi circuit mở, API có thể trả lỗi tạm thời hoặc đưa command vào hàng đợi nếu hợp đồng nghiệp vụ cho phép. Không được nhận một thao tác thanh toán như đã hoàn tất chỉ vì đã lưu nó vào queue; phải trả trạng thái pending và operation ID.

## 12. Thiết kế bài test: fault injection vào thời điểm nguy hiểm

Để chứng minh retry không tạo giao dịch trùng, test cần đưa fault vào các điểm có thể tạo ambiguous outcome, không chỉ làm request thất bại trước khi server xử lý.

| Fault scenario | Vị trí tiêm lỗi | Điều cần chứng minh |
|---|---|---|
| Response bị mất sau commit | Server commit database rồi proxy drop response | Retry cùng key trả cùng resource/result; chỉ một side effect |
| Timeout trước khi server nhận request | Chặn kết nối trước service | Retry cùng key có thể thực hiện một lần; không tạo record rỗng hoặc duplicate |
| Server chết sau commit trước response | Kill worker/process tại điểm sau commit | Request phát lại tìm thấy idempotency record và trả kết quả cũ |
| Worker chết sau side effect trước ACK | Dừng consumer trước khi ACK message | Redelivery không tạo tác dụng nghiệp vụ thứ hai |
| Nhiều request cùng key đồng thời | Gửi burst concurrent cùng key | Chỉ một operation thắng; các request còn lại nhận cùng operation/result hoặc PROCESSING |
| Cùng key, payload khác | Gửi hai payload không tương đương cùng key | Request thứ hai bị conflict; không thực hiện side effect |
| Provider timeout với kết quả chưa rõ | Proxy drop response từ provider | Service tra cứu trạng thái/reconcile trước khi gửi lại |
| Retry storm | Làm dependency trả 503/429 theo đợt | Backoff/jitter/budget giới hạn tải và không vượt SLO ngoài policy |
| Retry sau khi key hết hạn | Phát lại request sau TTL | Hành vi theo hợp đồng, không âm thầm tạo giao dịch mới |

Điểm fault quan trọng nhất là **sau khi side effect đã commit nhưng trước khi caller biết kết quả**. Nếu chỉ kiểm tra lỗi xảy ra trước khi xử lý, test chưa chứng minh được idempotency trong tình huống rủi ro nhất.

## 13. Đối soát để chứng minh không có giao dịch trùng

Đếm response thành công hoặc đếm số lần API được gọi không đủ để chứng minh không có duplicate. Cần đối chiếu ý định ban đầu với các side effect đã ghi nhận.

Với mỗi ý định test, lưu:

- `test_run_id`, `scenario_id` và `attempt_id`.
- Idempotency key và request fingerprint.
- `operation_id`, transaction ID và resource ID được tạo.
- Số lần request được gửi, số lần retry và các response quan sát được.
- Provider reference/transaction ID nếu có external side effect.
- Trạng thái cuối và timestamp commit/ACK.

Các invariant cần kiểm tra:

1. Một idempotency key trong cùng scope ánh xạ tới tối đa một operation nghiệp vụ.
2. Cùng key và cùng payload trả về cùng operation/resource hoặc trạng thái đang xử lý.
3. Cùng key nhưng payload khác bị từ chối, không tạo side effect.
4. Số side effect đã commit bằng số ý định hợp lệ cần thực hiện, không bằng số lần request gửi.
5. Mọi thao tác đã ACK được tìm thấy trong nguồn dữ liệu chuẩn.
6. Không có giao dịch trùng ở provider, database, ledger hoặc hệ thống downstream.
7. Retry/replay không làm đảo thứ tự các command có quan hệ phụ thuộc.

Đối soát cần nguồn độc lập hoặc truy vấn có thẩm quyền. Nếu chỉ dùng cùng code path tạo giao dịch để báo cáo số lượng, một lỗi ở code path đó có thể làm cả thao tác và phép kiểm tra cùng sai.

## 14. Đo SLI/SLO cho retry và duplicate prevention

Các chỉ số cần phân biệt kết quả người dùng với chi phí retry nội bộ:

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| User outcome | Success rate cuối cùng, end-to-end p95/p99 | Người dùng hoàn tất trong deadline không? |
| Retry behavior | Retry attempts/request, retry rate, backoff duration | Hệ thống có thử lại có kiểm soát không? |
| Dependency pressure | 429/503, connection count, request rate sau retry | Retry có khuếch đại sự cố không? |
| Idempotency | Duplicate-key hits, in-progress conflicts, payload mismatch | Deduplication có được sử dụng đúng không? |
| Correctness | Duplicate side effects, missing transaction, reconciliation mismatch | Có giao dịch trùng hoặc mất không? |
| Recovery | Time to success after dependency recovery, queue drain | Hệ thống phục hồi ra sao khi dependency khỏe lại? |

SLO nên quy định tỷ lệ thao tác hoàn tất đúng trong deadline, latency đầu-cuối và invariant dữ liệu. Duplicate side effect thường là invariant cứng: một giao dịch trùng đã được xác minh có thể làm test FAIL dù success rate và latency vẫn đạt.

Không dùng retry success rate riêng lẻ làm SLO người dùng. Một request thành công ở lần thứ năm sau 30 giây có thể được tính là thành công kỹ thuật nhưng đã vi phạm deadline trải nghiệm.

## 15. Ví dụ thực hành: thanh toán timeout sau khi provider đã thu tiền

Giả sử checkout gửi yêu cầu thanh toán 500.000 đồng đến provider. Provider xử lý và ghi nhận thanh toán, nhưng response bị mất. Service nhận timeout và chưa biết tiền đã được thu hay chưa.

**Thiết kế:** checkout tạo idempotency key ổn định cho ý định thanh toán, ví dụ `payment-order-8172-v1`. Service lưu operation cùng key và request fingerprint. Khi gọi provider, nó truyền cùng key hoặc merchant reference theo API provider hỗ trợ.

**Fault injection:** proxy cho phép request đi tới provider nhưng drop response sau khi provider xử lý. Client timeout và retry bằng cùng idempotency key.

**Hành vi mong đợi:**

- Provider hoặc service nhận diện cùng ý định và không thu tiền lần thứ hai.
- Nếu provider trả lại kết quả cũ, service cập nhật operation về trạng thái đã xác minh.
- Nếu provider không thể trả kết quả ngay, service tra cứu transaction bằng reference hoặc chuyển `REQUIRES_REVIEW`.
- Caller nhận cùng operation ID và trạng thái nhất quán qua các lần retry.
- Ledger nội bộ và provider có đúng một giao dịch thu tiền cho ý định đó.

**Đối soát:** so sánh idempotency key, order ID, provider transaction ID, số tiền, currency và trạng thái. Kiểm tra không có giao dịch thứ hai và order chỉ chuyển sang `PAID` khi có bằng chứng provider xác nhận.

Nếu test chỉ thấy HTTP 200 ở lần retry mà không đối soát provider ledger, chưa đủ bằng chứng để kết luận không có duplicate. Nếu provider không hỗ trợ idempotency và trạng thái không thể tra cứu, kết quả cần được phân loại theo khả năng chứng minh; không giả định retry an toàn.

## 16. Mẫu retry policy và idempotency contract

Mẫu sau minh họa một policy. Các giá trị cần thay theo SLO, deadline và hợp đồng dependency.

```yaml
retry_experiment:
  experiment_id: payment-ambiguous-timeout-01
  operation:
    type: create_payment
    idempotency_scope: tenant_and_operation
    key_source: stable_caller_generated_key
    request_fingerprint: normalized_business_payload
  retry_policy:
    retryable_conditions:
      - connection_reset
      - timeout_with_ambiguous_outcome
      - http_502_503_504
      - http_429_with_retry_after
    max_attempts: approved_limit
    backoff:
      strategy: exponential_full_jitter
      base_delay: approved_base
      max_delay: approved_cap
    deadline: approved_end_to_end_deadline
    retry_budget: approved_budget
  idempotency:
    atomic_record_and_local_side_effect: true
    concurrent_same_key: single_operation
    same_key_different_payload: reject_conflict
    retention: longer_than_all_retry_and_replay_windows
  fault:
    point: after_provider_commit_before_response
    fault_id: payment-response-drop-01
  assertions:
    - one_business_operation_per_key
    - same_key_returns_same_operation
    - payload_mismatch_has_no_side_effect
    - provider_and_internal_ledger_reconcile
    - retry_stays_within_deadline_and_budget
```

## 17. PASS, FAIL và INCONCLUSIVE

**PASS** khi fault được xác minh, retry tuân thủ backoff/jitter/deadline/budget, cùng ý định giữ nguyên idempotency key, side effect chỉ xảy ra một lần, dữ liệu đối soát khớp và SLI/SLO đạt.

**FAIL** khi có bằng chứng retry tạo side effect trùng, giao dịch đã ACK bị mất, cùng key/payload bị xử lý sai, retry vượt budget gây khuếch đại sự cố, thao tác vượt deadline nhưng vẫn được báo thành công hoặc reconciliation không khớp.

**INCONCLUSIVE** khi fault không tác động đúng điểm, load generator/telemetry không hợp lệ, không truy cập được nguồn chuẩn bên ngoài để xác minh giao dịch hoặc test bị dừng trước khi có thể đối soát; chưa có vi phạm bắt buộc khác được xác minh.

Không kết luận PASS chỉ vì database nội bộ có một order nếu payment provider có thể đã thu tiền hai lần. Cũng không kết luận duplicate chỉ vì có nhiều request log; cần phân biệt số lần gửi với số side effect đã commit.

## 18. Những sai lầm thường gặp

- **Tạo idempotency key mới mỗi lần retry.** Server không nhận ra các lần gửi thuộc cùng ý định.
- **Retry mọi lỗi.** Validation/business errors không tự hết; retry làm tăng tải.
- **Dùng backoff nhưng không có jitter.** Nhiều client vẫn đồng bộ retry và tạo đợt tải mới.
- **Không có deadline hoặc retry budget.** Thao tác kéo dài và khuếch đại request qua nhiều lớp.
- **Chỉ lưu idempotency key trong memory.** Restart hoặc failover làm mất trạng thái deduplication.
- **Lưu key và side effect trong hai transaction không liên kết.** Crash giữa hai bước có thể gây duplicate hoặc mất operation.
- **Không xử lý request đồng thời cùng key.** Hai request có thể cùng tạo side effect trước khi record được lưu.
- **Không ràng buộc key với payload.** Cùng key cho hai ý định khác nhau có thể trả nhầm kết quả.
- **TTL quá ngắn.** Retry muộn hoặc queue replay tạo lại giao dịch.
- **Giả định provider ngoài có exactly-once.** Cần idempotency, query status hoặc reconciliation ở ranh giới đó.
- **Chỉ kiểm tra response, không đối soát ledger.** HTTP success không chứng minh chỉ có một side effect.

Retry có backoff giúp hệ thống thử lại mà không dồn thêm tải vào dependency đang suy giảm. Idempotency key ổn định, record bền vững, xử lý đồng thời có kiểm soát và reconciliation giúp các lần gửi lặp không tạo thêm giao dịch cho cùng một ý định. Một reliability test có giá trị phải tiêm lỗi đúng vào thời điểm kết quả chưa rõ, tiếp tục retry theo policy thực tế và đối soát side effect ở mọi hệ thống liên quan; khi đó nhóm mới có bằng chứng rằng retry vừa phục hồi được thao tác vừa giữ đúng trạng thái nghiệp vụ.
