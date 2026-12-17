# Nghiệm thu việc nền bền vững qua trạng thái, retry, idempotency và phục hồi worker bị dừng

> **Trọng tâm bài học:** Nối phản hồi tiếp nhận với job đã commit, lịch retry, quyền xử lý và kết quả cuối qua các dấu vết tĩnh. **Nguyên tắc cốt lõi:** Mỗi kết luận phải dựa trên bất biến và bằng chứng lưu trữ; giao thông điệp lặp hoặc hết lease không được tạo thêm kết quả hay cấp quyền ghi cho phiên cũ.

## Mục tiêu học tập

- Chỉ ra dữ liệu bền vững nào phải tồn tại trước khi API báo đã tiếp nhận.
- Đọc máy trạng thái và xác định tác nhân được phép chuyển trạng thái.
- Tính ngân sách lần thử và thời điểm được retry từ chính sách đã công bố.
- Chứng minh nhiều lần giao thông điệp không tạo nhiều kết quả cho cùng một công việc trong fixture.
- Theo dõi công việc có phiên xử lý ngừng tiến triển, được thu hồi quyền xử lý rồi tiếp tục an toàn.
- Tách kết luận về thiết kế khỏi điều chưa được kiểm chứng trên triển khai thực tế.

Một API nhận yêu cầu tạo báo cáo có thể trả lời nhanh, nhưng điều đó chưa chứng minh công việc đã được lưu, sẽ được xử lý, hoặc không tạo kết quả trùng khi được nhận lại. Với ứng dụng Python có API, cơ sở dữ liệu và worker, nghiệm thu phải theo được một công việc từ lúc tiếp nhận đến kết quả nghiệp vụ cuối cùng.

Bài này thuộc đồ án ứng dụng tổng hợp. Mục tiêu là đọc hợp đồng xử lý nền, đối chiếu các dấu vết nhỏ và kết luận có căn cứ về tính bền vững. Người học cần phân biệt mất thông điệp, thực hiện lại, retry có chủ đích và phục hồi quyền xử lý đã hết hạn.

> **Phạm vi thực hành:** Chỉ phân tích sáu bộ dấu vết tĩnh được cung cấp trong bài cho ứng dụng báo cáo giả lập do nhóm học tập sở hữu. Mọi mốc thời gian, bản ghi, phản hồi và kết quả đều là dữ liệu minh họa, không phải bằng chứng của một lần chạy thật. Không khởi động dịch vụ, gửi request, chạy worker, dừng tiến trình, tạo tải hay gây lỗi hạ tầng. Kết luận của bài là kết luận rà soát mô hình, không phải chứng nhận một hệ thống triển khai.

## Đích nghiệm thu và những điều không được suy diễn

Ở đây, **bền vững** có nghĩa bản ghi nghiệp vụ và ý định xử lý đã được commit vào nơi lưu trữ được chọn; việc tiếp tục không phụ thuộc vào bộ nhớ riêng của API hoặc worker trước đó. Khái niệm này không đồng nghĩa chịu được mọi mất mát vật lý, lỗi cấu hình lưu trữ hay thảm họa. Các điều kiện vận hành như độ bền của cơ sở dữ liệu, cấu hình broker, lịch chạy bộ chuyển thông điệp và khả năng giám sát phải được xác nhận riêng khi triển khai.

Cũng không được kết luận “thực hiện đúng một lần” chỉ từ một dòng log thành công. Mô hình trong bài chấp nhận giao thông điệp lặp và có thể tính toán lại; cam kết là **tối đa một kết quả báo cáo đã commit cho một `job_id`**, đồng thời có cơ chế đưa việc chưa kết thúc đến trạng thái cuối khi các thành phần cần thiết tiếp tục hoạt động.

## Hợp đồng của ứng dụng báo cáo giả lập

### Dữ liệu và ranh giới nghiệp vụ

Ứng dụng có tên quy ước **ReportDesk**, dùng Python cho lớp API và worker. Mọi đường vào, kể cả công cụ dòng lệnh nếu có trong đồ án, phải gọi cùng lớp nghiệp vụ tiếp nhận công việc. Không được để CLI bỏ qua cơ chế chống trùng của API.

Toàn bộ ví dụ thuộc tenant học tập `T-DEMO`, với chủ thể đã được cho phép `U-OWNER`. Snapshot bất biến `S1` có đúng dữ liệu sau:

| Mã dòng | Giá trị |
|---|---:|
| R1 | 2 |
| R2 | 3 |
| R3 | 5 |

Nội dung chuẩn của fixture là `report_type=summary`, `snapshot_id=S1`, `format=json`, `label=main`. Trường nhãn `label` nhận chuỗi không rỗng và là một phần của ý định tạo báo cáo; đổi nhãn vẫn hợp lệ về lược đồ nhưng là nội dung yêu cầu khác. Báo cáo đúng có `row_count=3`, `total=10`. Snapshot không thay đổi giữa các lần thử, nên retry không vô tình đọc một tập dữ liệu mới.

Kết quả chỉ là một hàng JSON nhỏ trong bảng `report_results`, cùng cơ sở dữ liệu với `jobs`. Không có gửi email, thanh toán, webhook hay ghi tệp vào kho bên ngoài. Nhờ ranh giới này, việc ghi kết quả và đánh dấu công việc thành công có thể nằm trong cùng một giao dịch. Không mở rộng cam kết chống trùng của bài sang những tác dụng phụ ngoài giao dịch đó.

### Giao diện tiếp nhận và xem trạng thái

Các phản hồi dưới đây là hợp đồng riêng của ReportDesk, không phải quy tắc chung cho mọi API:

| Tình huống | Phản hồi theo hợp đồng | Thay đổi dữ liệu |
|---|---|---|
| Yêu cầu hợp lệ với khóa mới | `202`, có `job_id`, `status=queued`, `status_url` | Commit một job và một ý định phát thông điệp |
| Cùng khóa, cùng nội dung đã chuẩn hóa | `200`, cùng `job_id`, trạng thái hiện tại, `replayed=true` | Không tạo job hay ý định phát mới |
| Cùng khóa, khác nội dung đã chuẩn hóa | `409`, mã `IDEMPOTENCY_CONFLICT` | Không sửa yêu cầu cũ, không tạo job mới |
| Nội dung không hợp lệ | `422`, lỗi trường dữ liệu | Không nhận job |
| Đọc job hợp lệ thuộc chủ thể được phép | `200`, trạng thái và thông tin công khai tương ứng | Không kích hoạt xử lý lại |
| Job không tồn tại hoặc không được phép xem | `404` theo hợp đồng này | Không tiết lộ dữ liệu tenant khác |

`202 Accepted` chỉ cho biết đã tiếp nhận để xử lý, chưa phải hoàn tất; phản hồi nên giúp khách xem tiến độ. ReportDesk đặt thêm điều kiện tiếp nhận bền vững ở tầng ứng dụng. Chỉ mã HTTP không chứng minh điều kiện này. [RFC 9110, mục 15.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3).

Ví dụ phản hồi minh họa, không phải request để thực thi:

```json
{
  "job_id": "J-A",
  "status": "queued",
  "status_url": "/report-jobs/J-A",
  "attempt_count": 0,
  "result": null
}
```

`GET` trả `200` cả khi job có trạng thái `failed`: thao tác đọc đã thành công, còn kết quả nghiệp vụ nằm trong trường `status`. Khi thành công, phản hồi chứa kết quả được phép xem; khi thất bại, chứa mã lỗi đã làm sạch và không chứa stack trace, bí mật hay toàn bộ đầu vào.

### Khóa idempotency và phạm vi cam kết

Khóa chống trùng thuộc phạm vi `(tenant_id, operation, idempotency_key)`, với `operation=create_summary_report`. Quyền truy cập được kiểm tra trước khi trả về bản ghi trùng. Việc biết một khóa không cấp quyền đọc job.

Nội dung so sánh gồm phiên bản hợp đồng, loại báo cáo, snapshot, định dạng và nhãn sau khi kiểm tra, áp dụng giá trị mặc định và chuẩn hóa. Không so sánh JSON thô theo thứ tự thuộc tính. Không đưa thời điểm gửi, mã trace hay số lần khách gửi lại vào nội dung nghiệp vụ. Trong các trace, `P1` và `P2` chỉ là nhãn của hai nội dung chuẩn hóa khác nhau, **không phải checksum đã được tính**.

Ràng buộc duy nhất ở cơ sở dữ liệu phân xử trường hợp hai giao dịch cùng nhận một khóa. Thao tác “đọc thấy chưa có rồi ghi” không đủ nếu đứng riêng. Với PostgreSQL, ràng buộc `UNIQUE` trên một nhóm cột có thể bảo vệ tổ hợp khóa; các cột khóa ở đây còn phải `NOT NULL`. [PostgreSQL 17: Unique Constraints](https://www.postgresql.org/docs/17/ddl-constraints.html#DDL-CONSTRAINTS-UNIQUE-CONSTRAINTS).

Trong bài, ánh xạ khóa đến job được giữ suốt vòng đời các tình huống, không có hết hạn hay xóa khóa. Một khóa mới với cùng nội dung được phép tạo job mới. Nếu triển khai có thời hạn lưu khóa, phải công bố thời hạn và hành vi sau khi hết hạn; không hứa chống trùng vô thời hạn trong khi đã xóa ánh xạ.

## Mô hình lưu trữ và các bất biến

### Không đánh đồng những định danh khác nhau

| Định danh | Ý nghĩa | Có thể thay đổi khi xử lý lại? |
|---|---|---|
| `request_id` | Một lần khách gửi yêu cầu | Có |
| `idempotency_key` | Một ý định gửi được khách giữ lại khi gửi lại | Không, trong cùng ý định |
| `job_id` | Công việc nghiệp vụ lâu bền | Không |
| `event_id` | Ý định phát thông điệp trong outbox | Retry theo ứng dụng tạo event mới; phát lại cùng event vẫn giữ ID |
| `delivery_id` | Một lần broker giao thông điệp | Có, kể cả cùng event |
| `attempt_no` | Một lần giành quyền xử lý thành công | Tăng khi claim thành công, không tăng chỉ vì nhận thông điệp |
| `lease_epoch` | Thế hệ quyền ghi của phiên xử lý | Tăng khi cấp quyền xử lý mới |

Một job có thể có nhiều delivery nhưng chỉ một attempt. Một job được retry có thể có nhiều attempt nhưng chỉ một hàng kết quả cuối. Vì thế đếm số message, số log bắt đầu và số báo cáo là ba phép đo khác nhau.

### Những bản ghi phải giải thích được

| Nơi lưu | Trường quan trọng | Bảo vệ bắt buộc trong mô hình |
|---|---|---|
| `jobs` | ID, tenant, khóa, nội dung chuẩn hóa, trạng thái, số attempt, lịch chạy lại, chủ lease, epoch, hạn lease, mã lỗi, mốc cập nhật | Khóa chính `job_id`; tổ hợp khóa idempotency duy nhất, không null |
| `job_attempts` | Job, số attempt, epoch, bắt đầu, kết thúc, outcome, mã nguyên nhân | Duy nhất `(job_id, attempt_no)`; không sửa lịch sử thành attempt khác |
| `outbox` | Event, job, thứ tự phát, `available_at`, trạng thái phát | Duy nhất `(job_id, dispatch_seq)`; chỉ dữ liệu đã commit mới được phát |
| `report_results` | Job, snapshot, số dòng, tổng | `job_id` là khóa chính đồng thời tham chiếu job |

Các bất biến dùng để chấm bài:

- **I1, tiếp nhận:** Mọi `202` tạo mới có một commit chứa cả job và event outbox tương ứng trước phản hồi.
- **I2, chống trùng đầu vào:** Một tổ hợp khóa idempotency chỉ ánh xạ đến một job và một nội dung chuẩn hóa.
- **I3, quyền xử lý:** Chỉ phiên có trạng thái `running`, đúng chủ lease, đúng epoch và lease còn hạn được ghi tiến độ hoặc hoàn tất.
- **I4, giới hạn:** `0 <= attempt_count <= 3`; delivery bị bỏ qua không làm tăng bộ đếm.
- **I5, kết quả:** Job `succeeded` có đúng một hàng kết quả đúng snapshot, `row_count=3`, `total=10`. Job `failed` không có hàng kết quả đã commit trong phạm vi bài.
- **I6, trạng thái cuối:** `succeeded` và `failed` không quay về trạng thái đang xử lý do message đến muộn.
- **I7, khả năng tiếp tục:** Việc chưa kết thúc phải có đường xử lý được lưu: event đến hạn, lease hợp lệ, hoặc điều kiện phục hồi lease hết hạn. Không được chỉ còn bộ hẹn giờ trong RAM.

Những bất biến này là lựa chọn thiết kế của bài, không phải chức năng tự có của mọi thư viện hàng đợi.

## Máy trạng thái và giao dịch

### Các trạng thái công khai

| Trạng thái | Nghĩa chính xác | Điều kiện rời trạng thái |
|---|---|---|
| `queued` | Job và ý định xử lý đã commit; có thể chưa phát đến broker | Một phiên claim thành công |
| `running` | Có attempt đang giữ lease | Hoàn tất, lỗi, hoặc lease hết hạn và được thu hồi |
| `retry_wait` | Đã quyết định thử lại, có thời điểm đến hạn và ý định phát bền vững | Đến hạn và claim thành công |
| `succeeded` | Kết quả và trạng thái thành công cùng commit | Không tự rời trạng thái |
| `failed` | Lỗi không retry hoặc đã hết ngân sách | Không tự rời trạng thái |

Sơ đồ dưới đây mô tả chuyển trạng thái, không mô tả số message:

```mermaid
flowchart LR
    Q["queued: job và outbox đã commit"]
    R["running: attempt giữ lease"]
    W["retry_wait: lịch và event đã commit"]
    S["succeeded: kết quả cùng commit"]
    F["failed: trạng thái cuối"]
    Q -->|Claim nguyên tử thành công| R
    R -->|Hoàn tất với quyền ghi hợp lệ| S
    R -->|Lỗi tạm thời còn lượt| W
    R -->|Thu hồi lease hết hạn còn lượt| W
    W -->|Đến hạn và claim thành công| R
    R -->|Lỗi không retry hoặc hết lượt| F
    R -->|Thu hồi lease hết hạn và hết lượt| F
```

Không tạo trạng thái “đã gửi lên broker” thay cho trạng thái nghiệp vụ. Việc một event đã được phát không có nghĩa worker đã claim, càng không có nghĩa báo cáo đã thành công.

### Bốn ranh giới commit cần nghiệm thu

**Tiếp nhận:** Trong một giao dịch, ghi job `queued` và event khởi đầu. Chỉ trả `202` sau commit. Nếu giao dịch rollback, không có job được nhận. Nếu commit thành công nhưng khách không nhận được phản hồi, khách gửi lại cùng khóa sẽ tìm lại đúng job.

**Phát thông điệp:** Bộ chuyển outbox chỉ đọc event đã commit và đến hạn. Nó đánh dấu đã phát sau khi có xác nhận phù hợp từ transport. Nếu không biết broker đã nhận hay chưa, event vẫn có thể được phát lại với cùng ID. Outbox giải quyết khoảng hở giữa ghi dữ liệu và phát thông điệp bằng cách lưu ý định trong cùng giao dịch, nhưng bên nhận vẫn cần chịu được trùng. [AWS Prescriptive Guidance: Transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

**Claim:** Giao dịch ngắn kiểm tra trạng thái có thể nhận, lịch đến hạn và ngân sách; sau đó cấp lease mới, tăng epoch và `attempt_count`, tạo hàng attempt. Hai bên tranh cùng job phải được phân xử bằng khóa hàng hoặc cập nhật có điều kiện trong cơ sở dữ liệu. Không giữ giao dịch mở trong toàn bộ thời gian tính báo cáo.

**Hoàn tất:** Giao dịch kiểm tra lại quyền ghi, lưu một hàng kết quả và chuyển job thành `succeeded`, đồng thời đóng attempt. Nếu một điều kiện không còn đúng, toàn bộ giao dịch không được tạo tác dụng nghiệp vụ. Tính nguyên tử của giao dịch bảo đảm nhóm thay đổi được commit cùng nhau hoặc không được commit, nhưng không tự bao phủ broker hay hệ thống lưu trữ ngoài cơ sở dữ liệu. [PostgreSQL 17: Transactions](https://www.postgresql.org/docs/17/tutorial-transactions.html).

Mã giả phục vụ rà soát, không phải chương trình thực thi:

```text
NHẬN_YÊU_CẦU:
  xác thực và kiểm tra quyền; kiểm tra, chuẩn hóa nội dung
  trong giao dịch:
    tìm hoặc thử tạo ánh xạ khóa duy nhất
    nếu khóa cũ: so sánh nội dung, trả cùng job hoặc báo xung đột
    nếu khóa mới: ghi job queued và outbox khởi đầu
  sau commit: trả phản hồi theo hợp đồng

HOÀN_TẤT(job, owner, epoch, kết_quả):
  trong giao dịch, khóa hàng job và đọc thời gian cơ sở dữ liệu:
    yêu cầu status=running, owner đúng, epoch đúng, lease_until > thời_gian
    nếu không đạt: không ghi gì; kết luận STALE_ATTEMPT
    nếu đạt: ghi kết quả duy nhất, đóng attempt, chuyển succeeded
  chỉ xác nhận xử lý message sau commit tương ứng
```

Nhánh khóa cũ không thêm event. Nếu va chạm ràng buộc duy nhất làm giao dịch bị hủy, lớp tiếp nhận phải rollback rồi đọc bản ghi thắng cuộc theo cách phù hợp với cơ sở dữ liệu; không tiếp tục dùng một giao dịch đã lỗi.

Tương tự, giao dịch chuyển sang `retry_wait` phải đóng attempt hiện tại, xóa quyền lease đang hoạt động, ghi `next_run_at` và event chạy lại trong cùng commit. Nếu chỉ đổi trạng thái rồi đặt lịch trong bộ nhớ, I7 chưa đạt.

## Retry có giới hạn và phục hồi quyền xử lý

### Chính sách cố định của bài

Mỗi tình huống là độc lập. Các giá trị sau chỉ là tham số học tập, không phải khuyến nghị vận hành cho mọi ứng dụng:

| Thuộc tính | Giá trị |
|---|---|
| Tổng số attempt tối đa | 3, bao gồm lần đầu |
| Chờ sau attempt 1 bị lỗi tạm thời | 10 giây kể từ mốc ghi nhận lỗi |
| Chờ sau attempt 2 bị lỗi tạm thời | 20 giây kể từ mốc ghi nhận lỗi |
| Sau attempt 3 bị lỗi tạm thời | `failed`, mã tổng kết `RETRY_EXHAUSTED` |
| Lease mỗi lần claim | 30 giây theo đồng hồ cơ sở dữ liệu |
| Khi lease hết hạn | Đóng attempt với `INTERRUPTED`; áp dụng ngân sách và khoảng chờ như lỗi tạm thời |
| Jitter trong trace | Không có, để đối chiếu chính xác |
| Thử lại job đã cuối | Không tự động; yêu cầu nghiệp vụ mới phải có khóa mới |

Lỗi nghiệp vụ cố định như `SNAPSHOT_NOT_FOUND` không retry. Lỗi tạm thời đã phân loại, ký hiệu `TEMP_READ`, được retry trong ngân sách. Lỗi chưa biết không mặc nhiên là lỗi tạm thời; cần được phân loại, ghi mã an toàn và xử lý theo chính sách có giới hạn. Không dùng mọi ngoại lệ làm lý do thử vô hạn.

Các trace dùng đơn vị giây tương đối tính từ `t0` riêng của từng tình huống. Đồng hồ này là dữ kiện tĩnh thay cho việc chờ thật. Điều kiện đến hạn là `db_now >= next_run_at`; lease hợp lệ khi `db_now < lease_until`. Tại đúng hạn lease, phiên cũ không còn quyền ghi.

### Lease và hàng rào chống ghi cũ

Hết lease không chứng minh tiến trình vật lý đã biến mất. Nó chỉ cho phép hệ thống thu hồi quyền xử lý theo hợp đồng. Vì vậy cần **fencing**, tức kiểm tra thế hệ quyền ghi để chặn kết quả đến từ phiên cũ.

Bộ đối soát phục hồi xét job còn `running` nhưng đã hết lease bằng thao tác nguyên tử có điều kiện. Nếu phiên hiện tại vừa hoàn tất trước đó, điều kiện không còn khớp và không được phục hồi lần nữa. Nếu thu hồi thành công, đóng attempt một lần; còn ngân sách thì chuyển `retry_wait` và lưu event, hết ngân sách thì `failed`. Claim tiếp theo cấp epoch lớn hơn. Ghi heartbeat, tiến độ, lỗi và kết quả đều phải kiểm tra quyền, không chỉ riêng bước thành công.

Mô hình bài chỉ ghi kết quả trong cùng cơ sở dữ liệu, nên việc chặn phiên cũ có thể thực hiện tại ranh giới giao dịch. Nếu đồ án đổi sang kho tệp hoặc dịch vụ bên ngoài, cần thiết kế riêng cách chống ghi đè và xuất bản kết quả; một điều kiện trên hàng `jobs` không tự bảo vệ nơi lưu khác.

### Khi dùng Celery trong đồ án Python

Celery `retry()` tạo message mới nhưng giữ `task-id`; `max_retries` đếm số lần retry. `PENDING` còn có thể biểu thị task chưa được biết đến. Do đó không lấy những giá trị này thay cho `job_id`, bộ đếm attempt hoặc bằng chứng tiếp nhận của ứng dụng. [Celery: Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html).

`acks_late` không tự bảo đảm phục hồi mọi trường hợp worker dừng; hành vi còn liên quan cấu hình như `task_reject_on_worker_lost` và phiên bản sử dụng. Cần đọc đúng tài liệu của bản triển khai, không suy từ tên tùy chọn. [Celery: Configuration, task_reject_on_worker_lost](https://docs.celeryq.dev/en/stable/userguide/configuration.html#task-reject-on-worker-lost).

Trong thiết kế tham chiếu này, **cơ sở dữ liệu ứng dụng quản lý lịch và ngân sách retry**; hàng đợi chỉ vận chuyển thông báo để xét claim. Không bật thêm một vòng retry nghiệp vụ độc lập rồi cộng chồng với lịch trong `jobs`. Redelivery vẫn có thể xảy ra và luôn phải đi qua điều kiện claim. Bài không yêu cầu sửa cấu hình Celery hay tạo sự cố worker.

## Bộ dấu vết tĩnh dùng để nghiệm thu

Mỗi ca dưới đây có kho dữ liệu giả lập riêng, khởi đầu rỗng. Không cộng số job, số event hay thời gian giữa các ca. `rows(job)` là số hàng kết quả đã commit cho job đó; các phép đếm chỉ giới hạn trong tenant và ca đang xét. Nhãn `C-*` là commit, `E-*` là event. Dòng mô tả một kết quả mong đợi là **đáp án của fixture**, không phải quan sát từ hệ thống thật.

### T01: Tiếp nhận bền vững trước khi phát thông điệp

Khóa `K-A`, nội dung `P1`, job `J-A`.

| Mốc | Dữ kiện tĩnh |
|---|---|
| t0 | `C-A1`: commit job `queued`, attempt=0 và event `E-A-1`, outbox=`pending`, available_at=0 |
| t1 | Phản hồi `202`, job=`J-A`, status_url trỏ đến `J-A` |
| t2 | Snapshot DB vẫn có job và event; chưa có thông điệp được giao, chưa có attempt |
| t3 | Bộ chuyển outbox ghi nhận phát `E-A-1`; job vẫn `queued` |
| t4 | Claim thành công: `running`, attempt=1, epoch=1, lease_until=34 |
| t6 | `C-A2`: kết quả và `succeeded` cùng commit; attempt 1 kết thúc thành công |

**Bằng chứng mong đợi:** Phản hồi đứng sau `C-A1`; snapshot ở t2 có cả hai bản ghi; việc xử lý về sau dùng cùng `J-A`, không tạo lại từ bộ nhớ API. Kết thúc có `attempt_count=1`, `rows(J-A)=1`, `row_count=3`, `total=10`.

Khoảng t1 đến t3 minh họa rằng nhận job và phát message không cần cùng thời điểm. Nếu chỉ có một dòng log “queued” mà thiếu commit và event ở t2, chưa đủ bằng chứng I1 hoặc I7.

### T02: Gửi lại yêu cầu và xung đột nội dung

Khóa `K-B`, job `J-B`. Hai lần đầu cùng nội dung `P1`; lần thứ ba dùng `P2`, trong đó nhãn đổi từ `main` thành `revised`.

| Nhãn | Dữ kiện tĩnh |
|---|---|
| B1 | Hai giao dịch nhận cùng khóa `K-B`, cùng `P1`; ràng buộc duy nhất chọn một bản ghi thắng cuộc |
| B2 | Giao dịch thắng commit `J-B` và `E-B-1`; phản hồi tạo mới `202` |
| B3 | Giao dịch còn lại đọc lại bản ghi đã commit sau khi xử lý va chạm; phản hồi `200`, job=`J-B`, replayed=true |
| B4 | Một yêu cầu tiếp theo dùng `K-B` nhưng nội dung `P2`; phản hồi `409`, `IDEMPOTENCY_CONFLICT` |
| B5 | Snapshot sau ba lần gửi: một job `J-B`, một ánh xạ khóa, một event khởi đầu, attempt=0, không có kết quả |

**Bằng chứng mong đợi:** Dữ liệu yêu cầu gốc vẫn là `P1`; B3 và B4 không tạo event phụ. Không có `J-B2`. B5 vẫn có outbox đang chờ nên job chưa kết thúc vẫn có đường xử lý.

Ca này chứng minh chống trùng ở đầu vào, chưa chứng minh chống trùng ở worker. Việc cùng khóa trả cùng job nhưng hai delivery vẫn tạo hai báo cáo là lỗi khác.

### T03: Lỗi tạm thời rồi thành công trong ngân sách

Khóa `K-C`, job `J-C`, event khởi đầu `E-C-1`.

| Mốc | Dữ kiện tĩnh |
|---|---|
| t0 | Job `queued` và `E-C-1` đã commit |
| t1 | Claim attempt 1, epoch=1, lease_until=31 |
| t5 | `TEMP_READ`: đóng attempt 1; commit `retry_wait`, next_run_at=15 và `E-C-2` available_at=15; xóa lease hoạt động |
| t14 | Một delivery lặp của `E-C-1` đến; kiểm tra lịch chưa đến hạn, không claim, attempt_count vẫn 1 |
| t15 | `E-C-2` đến hạn; claim attempt 2, epoch=2, lease_until=45 |
| t18 | Commit một kết quả đúng và `succeeded`; đóng attempt 2 |

**Bằng chứng mong đợi:** Lịch bằng `5 + 10 = 15`, không phải `1 + 10`. Attempt 1 có outcome lỗi tạm thời, attempt 2 thành công; `attempt_count=2`, `rows(J-C)=1`. Delivery ở t14 không xóa event `E-C-2` đang chờ và không làm mất đường tiếp tục. Sau thành công không còn lịch retry hiệu lực.

Việc xác nhận bỏ qua một delivery cũ chỉ an toàn ở đây vì lịch đến hạn và event tương lai đã được lưu. Nếu hệ thống bỏ qua message duy nhất mà không giữ đường tiếp tục nào, I7 sẽ không đạt.

### T04: Hết ngân sách phải có trạng thái cuối rõ ràng

Khóa `K-D`, job `J-D`; cả ba attempt đều gặp `TEMP_READ`.

| Mốc | Dữ kiện tĩnh |
|---|---|
| t1 | Claim attempt 1 |
| t5 | Đóng attempt 1; `retry_wait`, next_run_at=15; commit event cho lượt sau |
| t15 | Claim attempt 2 |
| t17 | Đóng attempt 2; `retry_wait`, next_run_at=37; commit event cho lượt sau |
| t37 | Claim attempt 3 |
| t40 | Đóng attempt 3; commit `failed`, failure_code=`RETRY_EXHAUSTED`, last_error=`TEMP_READ`, next_run_at=null, không tạo event attempt 4 |

Điểm khởi đầu của ca này là job và event khởi đầu đã commit ở t0. Các claim đều có lease 30 giây và hoàn tất trong hạn.

**Bằng chứng mong đợi:** `17 + 20 = 37`; có đúng ba hàng attempt; `attempt_count=3`, `rows(J-D)=0`. Phản hồi xem job thể hiện thất bại có mã lỗi an toàn. Không để `running` mãi, không quay về `queued`, không reset bộ đếm để thử thêm. Event lịch sử đã phát có thể còn được lưu, nhưng không có lịch xử lý mới hiệu lực sau t40.

Với lỗi nghiệp vụ không retry, cũng cần trạng thái cuối nhưng không bắt buộc dùng hết ba lượt. Ngân sách là trần, không phải số lần phải thực hiện cho mọi lỗi.

### T05: Phiên xử lý ngừng tiến triển và phục hồi bằng lease

Khóa `K-E`, job `J-E`. Dữ kiện đầu vào ghi nhận phiên `a1` ngừng tiến triển trước commit kết quả. Không có thao tác dừng worker thật trong bài.

| Mốc | Dữ kiện tĩnh |
|---|---|
| t0 | Commit `queued` và `E-E-1` |
| t1 | `W-A` claim a1: attempt=1, epoch=1, lease_until=31 |
| t4 | a1 đã tính xong trong bộ nhớ nhưng chưa commit; từ đây không có tiến độ hoặc gia hạn lease |
| t30 | Snapshot: vẫn `running`, epoch=1, rows=0; chưa đủ điều kiện thu hồi |
| t31 | Đối soát thấy hết lease; commit a1=`INTERRUPTED`, job=`retry_wait`, next_run_at=41, event `E-E-2` available_at=41, không còn lease hoạt động |
| t41 | `W-B` claim a2: attempt=2, epoch=2, lease_until=71 |
| t42 | Đề nghị ghi kết quả cũ từ a1 mang epoch=1 được xét; bị từ chối `STALE_ATTEMPT`, không đổi dữ liệu |
| t43 | a2 commit kết quả và `succeeded` trong một giao dịch |
| t44 | Delivery lặp của `E-E-1` gặp job đã cuối; không claim, không tạo attempt 3 |

Đề nghị tại t42 là một mục dữ liệu tĩnh biểu diễn thông tin hoàn tất cũ đến muộn, không phải chỉ dẫn cho một tiến trình sống lại. Mục đích là kiểm tra quyền ghi, không suy đoán nguyên nhân tiến trình ngừng tiến triển.

**Bằng chứng mong đợi:** Không thu hồi trước t31; lịch phục hồi là `31 + 10 = 41`. Có đúng một lần đóng a1 và một event phục hồi. Quyền epoch=1 không thể ghi vào phiên epoch=2. Kết thúc có hai attempt, `rows(J-E)=1`, kết quả đúng; không có hàng kết quả mồ côi từ a1.

Chỉ đổi tên worker hoặc dùng lại cùng `task_id` không thay thế kiểm tra epoch. Cũng không được coi “đã tính xong trong RAM” ở t4 là báo cáo đã hoàn thành.

### T06: Đã commit thành công nhưng thông điệp được giao lại

Khóa `K-F`, job `J-F`, event `E-F-1`.

| Mốc | Dữ kiện tĩnh |
|---|---|
| t0 | Commit `queued` và event khởi đầu |
| t1 | Claim attempt 1, epoch=1, lease_until=31 |
| t5 | Commit kết quả đúng và `succeeded`; attempt 1 kết thúc |
| t6 | Dữ kiện ghi nhận xác nhận message chưa chắc chắn; broker giao lại cùng event dưới delivery khác |
| t7 | Bên nhận đọc job đã cuối, ghi quyết định `IGNORE_TERMINAL`, không claim, không ghi kết quả lần nữa |
| t8 | Snapshot vẫn `succeeded`, attempt_count=1, rows=1 |

**Bằng chứng mong đợi:** Từ t5 đến t8, ID hàng kết quả và nội dung không thay đổi; không có attempt 2. Đường xử lý cho job đã cuối không gọi lại tính toán hay tác dụng phụ rồi mới kiểm tra trùng. Xác nhận message và commit kết quả không phải một giao dịch phân tán; cửa sổ giao lại được giải quyết bằng đọc trạng thái và bảo vệ ghi, không bằng giả định cửa sổ không tồn tại.

## Sản phẩm mẫu: hồ sơ bằng chứng và quyết định nghiệm thu

### Kịch bản đầu-cuối và sản phẩm bàn giao

Nhóm học tập cần bàn giao hồ sơ rà soát ReportDesk, không bàn giao một worker đang chạy. Đầu vào là hợp đồng `T-DEMO`/`U-OWNER`, snapshot `S1` gồm các giá trị 2, 3, 5 và sáu trace T01–T06 độc lập. Đầu ra gồm bản chiếu kết quả dự kiến, bảng nối bằng chứng với bất biến, quyết định từng cửa nghiệm thu và phần chưa xác minh. Không gộp các job của sáu ca thành một lượt chạy.

Theo riêng T05, chuỗi đầu-cuối là: tiếp nhận `J-E` và outbox tại t0; a1 claim t1; chưa có kết quả đã commit ở t4; thu hồi đúng t31; lưu lịch t41; a2 claim với epoch=2; bác ghi cũ t42; commit kết quả t43; bỏ qua delivery muộn t44. Dưới đây là **bản ghi tổng hợp hoàn chỉnh do người rà soát lập từ fixture**, không phải phản hồi đã lấy từ API hay đầu ra của mã đã chạy. `expected_public_job` là bản chiếu dự kiến cho chủ thể được phép; phần `review` chỉ thuộc hồ sơ nội bộ của bài.

```json
{
  "fixture": "T05",
  "tenant_id": "T-DEMO",
  "request": {
    "operation": "create_summary_report",
    "idempotency_key": "K-E",
    "report_type": "summary",
    "snapshot_id": "S1",
    "format": "json",
    "label": "main"
  },
  "expected_public_job": {
    "job_id": "J-E",
    "status": "succeeded",
    "status_url": "/report-jobs/J-E",
    "attempt_count": 2,
    "result": {
      "snapshot_id": "S1",
      "row_count": 3,
      "total": 10
    }
  },
  "review": {
    "method": "static_trace_review",
    "outcome": "ĐẠT theo fixture",
    "result_rows": 1,
    "attempt_1_outcome": "INTERRUPTED",
    "attempt_2_outcome": "succeeded",
    "late_write_decision": "STALE_ATTEMPT",
    "implementation_verified": false
  }
}
```

Ba lựa chọn thiết kế giải thích sản phẩm này:

1. **Giữ cùng job và snapshot qua phục hồi:** a2 tiếp tục `J-E` trên `S1`, nên tổng vẫn là `2 + 3 + 5 = 10`; tạo một job mới sẽ làm mất chuỗi truy vết và có thể né ngân sách ba attempt.
2. **Lưu đường tiếp tục thay vì hẹn giờ trong RAM:** t31 commit cả đóng a1, `retry_wait`, lịch t41 và event phục hồi. Vì vậy hồ sơ có thể giải thích việc tiếp tục dù phiên a1 không còn tiến triển; riêng tên worker mới không phải bằng chứng đó.
3. **Kiểm tra quyền và commit kết quả cùng trạng thái:** epoch=1 bị bác ở t42; a2 ghi kết quả trong giao dịch t43. Một hàng kết quả và trạng thái cuối nhất quán là cam kết cần đối chiếu, không phải lời hứa chỉ tính toán một lần.

**Nhánh ngoại lệ đã có trong fixture:** Ở t30, lease chưa hết nên không được thu hồi; tại t42, dù job đang `running`, đề nghị của a1 vẫn bị bác vì không giữ quyền hiện tại. Nhánh độc lập T04 minh họa hết ngân sách thì `failed` với không hàng kết quả, không cố ép mọi hồ sơ về thành công. Các bảng bằng chứng và rubric dưới đây hoàn thiện hồ sơ cho cả sáu ca, nhưng không nâng kết luận thành nghiệm thu triển khai.

### Bằng chứng nào trả lời câu hỏi nào?

Các nhãn sau là các phần cần đánh dấu **trong hồ sơ rà soát tĩnh của bài**, không yêu cầu tạo tệp hoặc thu thập dữ liệu hệ thống thật:

| Nhãn | Nội dung cần trình bày | Sai lầm mà nó giúp phát hiện |
|---|---|---|
| EVID-ACCEPT | Phản hồi tiếp nhận ghép với commit job và outbox của T01 | Báo nhận trước commit, mất việc giữa hai lần ghi |
| EVID-KEY | Phạm vi khóa, nội dung chuẩn hóa và snapshot B5 của T02 | Trùng job, thay nội dung dưới khóa cũ |
| EVID-STATE | Chuỗi trạng thái cùng bản ghi attempt cho T03, T04 | Nhảy trạng thái, tăng bộ đếm theo delivery |
| EVID-RETRY | Phép tính thời điểm 15 và 37, giới hạn ba attempt | Retry sớm, lệch một lượt, thử vô hạn |
| EVID-RECOVER | Mốc 31, 41, epoch cũ/mới và quyết định t42 của T05 | Thu hồi sớm, phiên cũ ghi đè phiên mới |
| EVID-RESULT | Số hàng, snapshot, row_count, total ở T01, T03, T05, T06 | Thành công giả, kết quả trùng hoặc sai dữ liệu |
| EVID-TERMINAL | Không có attempt mới ở T04 sau t40 và T06 sau t5 | Job cuối bị mở lại bởi message muộn |

Nhật ký có ích để nối chuỗi sự kiện bằng `job_id`, `event_id`, attempt và epoch. Tuy nhiên nhật ký đơn lẻ không thay được snapshot dữ liệu đã commit hay ràng buộc lưu trữ. Không ghi toàn bộ payload nhạy cảm chỉ để nối trace; fixture này không có dữ liệu cá nhân.

### Rubric rà soát

Dùng ba nhãn kết luận: **ĐẠT theo fixture**, **KHÔNG ĐẠT hợp đồng**, **CHƯA ĐỦ BẰNG CHỨNG**. Thiếu dữ liệu không được tự điền bằng giả định thuận lợi. Một điểm sai không được bù bằng điểm tốt ở mục khác.

| Cửa nghiệm thu | Điều kiện đạt | Trường hợp không đạt điển hình |
|---|---|---|
| Tiếp nhận bền vững | Có EVID-ACCEPT và đường tiếp tục còn lưu | Trả `202` trước commit; chỉ phát message mà không lưu job |
| Máy trạng thái | Chuyển trạng thái hợp lệ, có tác nhân và điều kiện | Ghi `succeeded` trước khi commit kết quả |
| Retry | Phân loại lỗi, đúng lịch, đúng ngân sách, hết lượt về cuối | Tăng lượt do mọi delivery; tự thử lần thứ tư |
| Idempotency | Bảo vệ cả đầu vào và kết quả nghiệp vụ | Cùng khóa tạo hai job hoặc cùng job có hai kết quả |
| Phục hồi | Hết lease mới thu hồi, lưu lịch, cấp epoch mới | Dựa vào tên worker; chỉ hẹn giờ trong RAM |
| Ghi cũ và kết thúc | Phiên cũ bị chặn; trạng thái cuối không bị mở lại | a1 ghi đè a2; duplicate kích hoạt tính toán mới |
| Chất lượng bằng chứng | Có định danh, mốc, commit, snapshot và phạm vi kết luận | Chỉ có ảnh log “SUCCESS” không nối được job |

Với đúng sáu fixture đã cho, các cửa trên có thể được đánh dấu đạt ở mức mô hình. Không suy rộng thành “đã kiểm thử chạy thật”, “không bao giờ mất dữ liệu” hoặc “xử lý đúng một lần trong mọi trường hợp”.

### Mẫu biên bản ngắn

```text
Đối tượng: ReportDesk, hợp đồng summary/S1/json, tenant T-DEMO
Phương pháp: Rà soát sáu trace tĩnh T01–T06, không thực thi dịch vụ
Bất biến: I1–I7, đối chiếu EVID-ACCEPT, EVID-KEY, EVID-STATE, EVID-RETRY,
          EVID-RECOVER, EVID-RESULT và EVID-TERMINAL
Kết quả: ĐẠT theo fixture nếu giữ nguyên toàn bộ dữ kiện và điều kiện đã nêu
Ranh giới: một hàng báo cáo JSON cùng DB; không có tác dụng phụ bên ngoài
Chưa xác minh: mã triển khai, migration, giao dịch thực, broker, lưu trữ và vận hành
Kết luận: mô hình có bằng chứng tĩnh; chưa phải nghiệm thu triển khai
```

Nếu đánh giá một đồ án cụ thể mà không có bằng chứng tương ứng, phải thay dòng kết quả bằng “CHƯA ĐỦ BẰNG CHỨNG” và nêu chính xác mục thiếu. Không chép mẫu này như báo cáo đã thực hiện kiểm thử.

## Lỗi thường gặp và cách sửa

Chỉ nhận diện lỗi trong hợp đồng và dữ kiện tĩnh; các cách sửa dưới đây là yêu cầu đối với thiết kế hoặc hồ sơ, không phải yêu cầu sửa/chạy hệ thống trong bài.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể khi rà soát |
|---|---|---|
| Dùng riêng `202` hoặc dòng log “queued” để cho đạt tiếp nhận | Mã HTTP không chứng minh job và outbox đã commit; việc có thể chỉ còn trong RAM | Sai: chỉ trích t1. Đúng: nối `C-A1` t0, phản hồi t1 và snapshot t2 của T01; thiếu commit thì ghi chưa đủ bằng chứng |
| Đọc khóa chưa có rồi coi thao tác tạo job luôn an toàn | Hai giao dịch có thể cùng đi qua bước đọc, tạo hai job hoặc sửa nội dung gốc | Yêu cầu tổ hợp khóa `UNIQUE` và `NOT NULL`, rồi đối chiếu B3 trả cùng `J-B`, B4 trả `409`; số job và event khởi đầu vẫn 1 |
| Tăng attempt khi nhận bất kỳ delivery nào | Nhầm vận chuyển với quyền xử lý; trùng message làm cạn ngân sách dù chưa claim | Đếm theo claim đã commit; delivery t14 của T03 và t7 của T06 không tăng bộ đếm |
| Tính lịch retry từ lúc claim hoặc cho phép attempt 4 | Sai điểm gốc thời gian hoặc nhầm ba retry với ba attempt; có thể chạy sớm hoặc vượt trần | T03: `5 + 10 = 15`; T04: `17 + 20 = 37`, sau attempt 3 chuyển `failed` và không tạo lịch mới |
| Hết lease là đủ để phiên cũ được ghi nếu job vẫn `running` | Nhầm trạng thái job với quyền của một phiên; a1 có thể ghi đè kết quả a2 | Kiểm tra trạng thái, chủ lease, epoch và hạn lease trong cùng giao dịch ghi; t42 của T05 phải là `STALE_ATTEMPT` |
| Cho đạt vì thấy `succeeded`, không đối chiếu hàng kết quả | Trạng thái và kết quả có thể không cùng commit hoặc có nhiều kết quả | Đối chiếu khóa duy nhất theo job, số hàng bằng 1, `S1`, ba dòng, tổng 10 và commit chung; T06 không thêm hàng sau delivery lặp |
| Lấy log thành công của một ca để tuyên bố toàn hệ thống không mất dữ liệu | Không phân biệt fixture với triển khai và che khuất phần thiếu bằng chứng | Ghi rõ “ĐẠT theo fixture”, giữ mục chưa xác minh về mã, giao dịch, broker và lưu trữ; không cộng dữ liệu giữa T01–T06 |

## Bài thực hành

Mỗi bài độc lập, chỉ đọc các trace đã cho và lập câu trả lời trên giấy hoặc trong câu trả lời học tập. Không tạo tệp chương trình, gọi API, chạy mã, chạy test, khởi động hoặc dừng worker.

1. **Nối bằng chứng tiếp nhận.** Dùng T01: t0 commit job và event; t1 trả `202`; t2 snapshot còn cả hai, attempt=0; t6 commit kết quả và `succeeded`. Lập bảng ba dòng cho I1, I5, I7, mỗi dòng có mốc chứng cứ và kết luận có giới hạn. Nêu vì sao không cần delivery tại t2 để chứng minh tiếp nhận, nhưng chưa thể kết luận đã hoàn tất tại mốc đó.
2. **Phân xử gửi lại và xung đột.** Dùng T02 với B2 tạo `J-B`/`E-B-1`, B3 cùng `K-B`/`P1`, B4 cùng `K-B` nhưng đổi nhãn sang `P2`; chưa có claim. Lập bảng sau B2, B3, B4 gồm mã phản hồi, job được tạo hoặc trả lại, số job, event khởi đầu và attempt. Giải thích ở B4 có được thay `P1` bằng `P2` không và vì sao một khóa mới là ý định khác theo hợp đồng.
3. **Rà lịch và ngân sách.** T03 có lỗi attempt 1 tại t5. T04 có lỗi các attempt 1, 2, 3 lần lượt tại t5, t17, t40; ngân sách ba attempt, chờ lần lượt 10 rồi 20 giây. Lập bảng bốn quyết định sau lỗi gồm trạng thái, lịch tiếp theo và có/không có event mới. Ghi tổng số attempt và retry của từng ca sau khi đã theo hết trace; không cộng thời gian hoặc số lượt giữa hai ca.
4. **Tổng hợp phục hồi và chống trùng kết quả.** Dùng T05 tại t30, t31, t41, t42, t43, t44 với lease của a1 hết t31, của a2 hết t71; dùng riêng T06 đã thành công t5 rồi giao lại t6–t7. Lập ma trận quyết định cho sáu mốc T05, ghi rõ được claim, thu hồi, ghi hay bỏ qua và bằng chứng quyền tương ứng. Sau đó ghi hai bản tổng hợp độc lập `(trạng thái cuối, attempt_count, rows)` cho T05 và T06 cùng một kết luận phân biệt đạt mô hình với chưa xác minh triển khai.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Tiếp nhận:** I1: t0 trước t1, job và outbox cùng commit nên đạt theo fixture. I5: t6 có một kết quả `S1`, `row_count=3`, `total=10` cùng commit với `succeeded`, nên đạt ở cuối ca, chưa đạt mốc hoàn tất tại t2. I7: t2 còn job và outbox chờ, vì vậy còn đường xử lý bền vững dù chưa có delivery. Không dùng `202` một mình thay cho ba mảnh bằng chứng này.
2. **Gửi lại:** B2: `202`, tạo `J-B`, số job/event/attempt là `1/1/0`. B3: `200`, trả cùng `J-B`, vẫn `1/1/0`. B4: `409`, không tạo hoặc trả job như một replay thành công, vẫn `1/1/0`. Cả B3 và B4 không phát sinh event mới. Không đổi yêu cầu gốc `P1`: nhãn là thành phần nội dung chuẩn hóa nên B4 là xung đột. Khóa mới được phép tạo job khác, không phải tiếp tục cùng ý định chống trùng.
3. **Lịch retry:** T03 sau lỗi t5: `retry_wait`, next_run_at=15, có event mới; sau thành công t18 tổng cộng hai attempt và một retry. T04 sau lỗi t5: `retry_wait`, lịch 15, có event; sau lỗi t17: `retry_wait`, lịch 37, có event; sau lỗi t40: `failed`, lịch null, không event mới. T04 có ba attempt và hai retry. Mốc cộng là lúc ghi nhận lỗi; ngân sách bao gồm lần đầu nên không có attempt 4.
4. **Phục hồi:** T05 t30: không thu hồi vì `30 < 31`; t31: thu hồi a1 đúng hạn, đóng `INTERRUPTED`, lưu lịch và event cho t41; t41: claim a2, attempt=2, epoch=2; t42: bác ghi từ epoch=1 dù job đang `running`; t43: a2 ghi hợp lệ trước t71 và commit kết quả cùng `succeeded`; t44: bỏ qua vì job đã cuối, không claim thêm. Tổng hợp T05 là `(succeeded, 2, 1)`, T06 là `(succeeded, 1, 1)` vì giao lại không cấp thêm attempt hay kết quả. Hai ca phù hợp hợp đồng trên dữ kiện tĩnh; chưa có bằng chứng thực thi để khẳng định bản triển khai đạt các bất biến.

</details>

## Câu hỏi tự kiểm tra

Chỉ dùng dữ kiện có sẵn, không sửa mã hoặc chạy thêm tình huống.

1. Ở T01 t2, vì sao chưa có delivery vẫn có thể coi yêu cầu đã được tiếp nhận bền vững theo hợp đồng?
2. Ở T02, những số đếm nào phải không đổi sau B3 và B4? Vì sao cùng khóa chưa đủ để quyết định trả lại job?
3. Nếu đổi duy nhất `next_run_at` ở T03 từ 15 thành 14 mà giữ nguyên chính sách, kết luận cửa retry thế nào?
4. Ở T04, tổng số retry sau lần đầu là bao nhiêu? Tại sao không có attempt 4?
5. Nếu bỏ kiểm tra epoch trong đề nghị t42 của T05 nhưng vẫn kiểm tra `status=running`, điều gì còn thiếu?
6. Nếu T06 t8 có `rows=2` dù trạng thái vẫn là `succeeded`, những bất biến nào đã bị vi phạm hoặc cần điều tra?
7. Hãy viết một câu kết luận không vượt quá phạm vi bằng chứng của bài.

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. `C-A1` đã lưu cả job và ý định phát trước phản hồi. Snapshot t2 chứng minh đường tiếp tục còn tồn tại; không phụ thuộc việc API còn giữ yêu cầu trong RAM. Điều này dựa trên giả định độ bền của DB trong hợp đồng, không dựa riêng mã `202`.
2. Số job, ánh xạ khóa và event khởi đầu đều giữ nguyên bằng 1; attempt vẫn 0 trong ca này. Cần so sánh nội dung chuẩn hóa và kiểm tra quyền: cùng khóa khác nội dung phải báo xung đột, không trả như một yêu cầu giống hệt.
3. Không đạt chính sách lịch: lỗi ở t5 cộng 10 giây là t15. Nếu chỉ thiếu bằng chứng thời điểm lỗi thì phải ghi chưa đủ bằng chứng thay vì tự tính lại từ một mốc khác.
4. Có hai lần retry sau lần đầu, tổng cộng ba attempt. Attempt 3 hết ngân sách nên chuyển `failed`; một delivery muộn không cấp thêm ngân sách.
5. Ở t42 job đang `running` cho a2. Chỉ nhìn trạng thái không phân biệt a1 và a2. Cần kiểm tra quyền của phiên hiện tại, gồm chủ lease, epoch và hạn lease, trong cùng giao dịch với tác dụng ghi.
6. I5 không đạt và ràng buộc một kết quả cho mỗi job không được bảo vệ như mô hình yêu cầu. Cần xem khóa kết quả, phạm vi phép đếm và ranh giới giao dịch. Không thể cho đạt chỉ vì trường trạng thái là `succeeded`.
7. Ví dụ: “Sáu trace tĩnh phù hợp hợp đồng tiếp nhận, retry và chống trùng của ReportDesk; chưa có bằng chứng thực thi cho một bản triển khai.”

</details>

## Checklist nghiệm thu

- [ ] Gắn mỗi phản hồi tạo mới `202` của T01 với commit job và outbox đứng trước phản hồi, không chỉ với dòng log.
- [ ] Đối chiếu cùng khóa/cùng nội dung trả cùng job và cùng khóa/khác nội dung trả `409` ở T02, không sửa payload gốc.
- [ ] Ghi rõ phạm vi khóa gồm tenant và operation, nội dung chuẩn hóa, ràng buộc duy nhất và điều kiện không null.
- [ ] Chỉ đếm claim đã commit là attempt; chỉ ra delivery bị bỏ qua ở T03 và T06 không tăng bộ đếm.
- [ ] Tính lại mốc retry 15 và 37 từ thời điểm ghi nhận lỗi, phân biệt hai retry với ba attempt ở T04.
- [ ] Xác nhận T04 kết thúc `failed`, không hàng kết quả, không lịch hay event attempt 4.
- [ ] Xác nhận T05 không thu hồi t30, thu hồi t31 và lưu cả lịch t41 lẫn event phục hồi trong commit.
- [ ] Đối chiếu trạng thái, chủ lease, epoch và hạn lease tại ranh giới ghi; chỉ ra vì sao epoch=1 bị bác ở T05 t42.
- [ ] Đối chiếu kết quả `S1`, `row_count=3`, `total=10` và đúng một hàng kết quả trong từng ca thành công, không cộng giữa các ca.
- [ ] Xác nhận trạng thái cuối không mở lại và delivery muộn không tạo attempt hoặc kết quả mới ở T05, T06.
- [ ] Ghi “CHƯA ĐỦ BẰNG CHỨNG” nếu thiếu commit/snapshot cần thiết, không thay bằng giả định thuận lợi hoặc log thành công.
- [ ] Giữ kết luận ở mức rà soát fixture; nêu phần chưa xác minh triển khai và không tiến hành chạy dịch vụ, test hay gây gián đoạn worker.

## Tổng kết

Nghiệm thu việc nền phải nối được yêu cầu, dữ liệu đã commit, các lần thử và kết quả cuối. Outbox giữ đường tiếp tục qua ranh giới tiếp nhận; ngân sách và lịch lưu trong DB giữ retry hữu hạn; ràng buộc duy nhất cùng giao dịch bảo vệ kết quả; lease và epoch ngăn một phiên cũ ghi sau khi quyền xử lý đã chuyển đi. Bộ bằng chứng tốt cũng nói rõ điều chưa biết, thay vì biến một dấu vết thành công thành lời hứa quá rộng.

## Tài liệu tham khảo

Các nguồn dưới đây giải thích cơ chế và giới hạn; các mã job, mốc thời gian, ngân sách ba attempt và kết luận fixture là thiết kế của bài, không phải bảo đảm mặc định từ tài liệu thư viện.

1. [RFC 9110, mục 15.3.3: 202 Accepted](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3) — Tra ý nghĩa tiếp nhận chưa hoàn tất và biểu diễn giúp theo dõi trạng thái; không dùng mã HTTP làm chứng cứ commit.
2. [PostgreSQL 17: Unique Constraints](https://www.postgresql.org/docs/17/ddl-constraints.html#DDL-CONSTRAINTS-UNIQUE-CONSTRAINTS) — Tra ràng buộc duy nhất trên nhóm cột và cách xử lý null khi thiết kế phạm vi khóa chống trùng.
3. [PostgreSQL 17: Transactions](https://www.postgresql.org/docs/17/tutorial-transactions.html) — Tra tính nguyên tử, commit và rollback để đối chiếu nhóm ghi job/outbox hoặc kết quả/trạng thái.
4. [AWS Prescriptive Guidance: Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) — Tra vấn đề ghi DB và phát sự kiện ở hai hệ thống, cùng yêu cầu chịu được message trùng.
5. [Celery: Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html) — Tra các mục Retrying, `Task.max_retries`, States và `acks_late` để phân biệt retry của thư viện với attempt nghiệp vụ.
6. [Celery: Configuration and defaults, task_reject_on_worker_lost](https://docs.celeryq.dev/en/stable/userguide/configuration.html#task-reject-on-worker-lost) — Tra giới hạn của xác nhận muộn khi tiến trình thực hiện task kết thúc bất thường; cần đối chiếu phiên bản triển khai, không thay đổi cấu hình trong bài.
