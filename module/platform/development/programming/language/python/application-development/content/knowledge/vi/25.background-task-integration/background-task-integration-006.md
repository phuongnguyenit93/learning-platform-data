# Hiển thị tiến độ, hủy và phục hồi công việc bị kẹt qua CLI hoặc API

> **Trọng tâm bài học:** Thiết kế cùng một mô hình điều khiển để CLI và API hiển thị đúng tiến độ, tiếp nhận hủy và phục hồi công việc bị kẹt. **Nguyên tắc cốt lõi:** Mọi chuyển đổi phải kiểm tra phạm vi công việc, revision và quyền sở hữu attempt; tiến độ đầy không thay thế xác nhận kết quả bền vững, còn lease hết hạn không chứng minh worker cũ đã dừng.

## Mục tiêu học tập

- Phân biệt tiến độ, checkpoint, heartbeat và lease bằng đơn vị đo và điều kiện hợp lệ của từng tín hiệu.
- Thiết kế snapshot và hợp đồng CLI/API thể hiện attempt, revision, trạng thái cuối và giới hạn quan sát.
- Xác định chuyển trạng thái hợp lệ khi yêu cầu hủy cạnh tranh với hoàn tất hoặc khi worker mất liên lạc.
- Kiểm chứng phục hồi trên dữ kiện thời gian giả, kết hợp revision, fencing token, chống lặp và phân quyền theo tài nguyên.

Một công việc nền không kết thúc ở thời điểm đưa thông điệp vào hàng đợi. Người dùng còn cần biết công việc đã làm đến đâu, yêu cầu dừng khi không còn cần kết quả, và xử lý tình huống worker biến mất mà không để lại trạng thái cuối. Nếu ba khả năng này được thiết kế tách rời, giao diện có thể báo 100% dù kết quả chưa được lưu, nút hủy có thể chỉ xóa một thông điệp, còn thao tác phục hồi có thể làm cùng một nghiệp vụ chạy hai lần.

Trong ứng dụng Python, CLI và API nên là hai giao diện của cùng một lớp điều khiển công việc. Bài học này xây dựng mô hình trạng thái, hợp đồng tiến độ và nguyên tắc điều khiển an toàn cho cả hai. Các ví dụ đều là dữ liệu tổng hợp, hữu hạn, chạy theo thời gian giả định. Không có kết nối broker, gửi tác vụ thật, gọi dịch vụ ngoài, khởi động worker hay yêu cầu thực thi mã trong bài.

## 1. Xác định đối tượng cần quan sát và điều khiển

Giả sử ứng dụng tạo một bản tổng hợp từ tám lô dữ liệu giả. Một yêu cầu tạo công việc trả về `job_id`; việc tính toán có thể tiếp tục sau khi HTTP request ban đầu kết thúc hoặc sau khi CLI đã thoát.

Cần phân biệt bốn định danh:

| Định danh | Ý nghĩa | Có thay đổi khi thử lại? |
| --- | --- | --- |
| `job_id` | Công việc mà người dùng theo dõi | Không |
| `attempt` | Lần thực thi hiện tại của công việc | Có |
| `delivery_id` | Một lần broker chuyển thông điệp | Có thể có nhiều trong một attempt |
| `business_key` | Khóa chống lặp của một hiệu ứng nghiệp vụ | Thường phải giữ nguyên qua các attempt |

Một thông điệp được giao lại không nhất thiết tạo một công việc mới. Ngược lại, tạo một thông điệp mới không chứng minh rằng attempt cũ đã dừng. Giao diện nên hiển thị theo `job_id`, có chỉ rõ attempt khi có phục hồi; phía thực thi cần kiểm tra quyền sở hữu attempt trước mỗi lần ghi trạng thái hoặc công bố kết quả.

### Thành phần và nguồn sự thật

```mermaid
flowchart TD
    CLI["CLI"] --> API["API điều khiển: xác thực và phân quyền theo job"]
    UI["Giao diện người dùng"] --> API
    API --> STORE["Kho trạng thái bền vững"]
    STORE --> QUEUE["Bộ điều phối và hàng đợi"]
    QUEUE --> WORKER["Worker giữ lease và checkpoint"]
    WORKER --> STORE
```

Kho trạng thái ứng dụng là nguồn sự thật về trạng thái mà người dùng nhìn thấy. Broker chủ yếu quản lý việc chuyển thông điệp. Trạng thái trong một result backend có thể hữu ích, nhưng không tự giải quyết quyền truy cập, checkpoint nghiệp vụ, lịch sử phục hồi hay thời hạn lưu dữ liệu.

Không giữ trạng thái duy nhất trong một biến toàn cục của tiến trình WSGI/ASGI. Nhiều web worker không chia sẻ biến đó; tiến trình khởi động lại sẽ mất dữ liệu. Một HTTP request kết thúc cũng không phải là bằng chứng công việc nền đã kết thúc.

## 2. Thiết kế máy trạng thái trước khi thêm thanh tiến độ

Một tập trạng thái tối thiểu có thể gồm:

| Trạng thái | Ý nghĩa | Hành động có thể thực hiện |
| --- | --- | --- |
| `queued` | Đã được ghi nhận, chưa được một worker nhận quyền thực thi | Xem, hủy |
| `running` | Một worker đang có lease hợp lệ | Xem, yêu cầu hủy |
| `cancel_requested` | Đã ghi nhận ý định hủy, chưa xác nhận worker dừng | Xem, chờ xác nhận |
| `succeeded` | Kết quả cuối đã được lưu hoặc công bố thành công | Xem kết quả |
| `failed` | Attempt kết thúc với lỗi và không còn lần thử tự động đang chờ | Xem lỗi đã lọc |
| `cancelled` | Công việc đã kết thúc do hủy theo chính sách đã công bố | Xem phần việc đã hoàn tất, nếu được phép |

`stuck` không nhất thiết là một trạng thái lưu trữ. Nó thường là một nhận định suy ra từ trạng thái hiện tại, lease, heartbeat, thời điểm tiến độ thay đổi và chính sách vận hành. Giữ `running` kèm `health: lease_expired` giúp tránh nhầm rằng phát hiện bất thường đã tự hoàn tất việc phục hồi.

```text
queued ---------> running ------------> succeeded
   |                 |
   |                 +---------------> failed
   |                 |
   |                 v
   +-----------> cancel_requested ----> cancelled
   |                                      ^
   +--------------------------------------+

running + lease hết hạn + đủ điều kiện phục hồi
    -> queued của attempt mới

cancel_requested + lease hết hạn + đã khóa attempt cũ
    -> cancelled, không xếp lại để tiếp tục xử lý
```

Mũi tên `queued -> cancel_requested` có thể được rút gọn thành `queued -> cancelled` nếu chưa worker nào giành được quyền thực thi. Trong mô hình của bài, hủy khi đang chờ là kết thúc ngay; hủy khi đang chạy là hợp tác.

### Trạng thái cuối không được bị ghi lùi

Đối với cùng một attempt:

- `succeeded` không được quay lại `running` vì một heartbeat tới muộn.
- `cancelled` không được biến thành `succeeded` vì worker cũ vừa gửi kết quả.
- Không ghi đè lỗi của attempt mới bằng lỗi đến trễ từ attempt cũ.
- Giao thông điệp trùng phải không tạo thêm chủ sở hữu thực thi hợp lệ.

Nếu cho phép người dùng chạy lại một công việc đã `failed`, hãy quy định rõ đó là attempt mới của cùng job hay một job mới. Không âm thầm sửa bản ghi trạng thái cuối để che mất lịch sử.

### Hủy và hoàn tất xảy ra đồng thời

Cơ sở dữ liệu cần quyết định thứ tự bằng giao dịch hoặc cập nhật có điều kiện. Có hai kết quả hợp lệ:

1. Giao dịch hoàn tất đã commit trước: yêu cầu hủy trả về trạng thái `succeeded`, không tuyên bố đã hủy.
2. Giao dịch yêu cầu hủy commit trước: worker quan sát `cancel_requested`, dừng ở điểm an toàn và xác nhận `cancelled` theo chính sách của hệ thống.

Ví dụ trong bài chọn quy tắc thứ hai khi ý định hủy đã được lưu: thao tác hoàn tất thông thường không được vượt qua `cancel_requested`. Hệ thống khác có thể có một giai đoạn công bố kết quả không thể hủy, nhưng phải thể hiện giai đoạn đó trong hợp đồng API thay vì hứa hủy mọi lúc.

## 3. Tiến độ phải có đơn vị và phạm vi rõ ràng

### Những trường cần thiết

Một ảnh chụp trạng thái có thể có cấu trúc như sau; đây chỉ là dữ liệu minh họa, không phải phản hồi từ một dịch vụ đang chạy:

```json
{
  "job_id": "demo-summary-01",
  "state": "running",
  "attempt": 2,
  "revision": 18,
  "progress": {
    "phase": "aggregate",
    "completed": 3,
    "total": 8,
    "unit": "batch",
    "percent": 37.5
  },
  "checkpoint": {"completed": 2},
  "health": "healthy",
  "cancel_requested": false,
  "result": null,
  "error": null
}
```

`completed` là phần việc đã xử lý theo định nghĩa tiến độ; `checkpoint.completed` là phần việc đã được xác nhận bền vững và có thể dùng làm điểm tiếp tục. Hai số có thể khác nhau. Nếu chỉ lưu checkpoint sau mỗi hai lô, giao diện có thể đang báo ba lô nhưng chỉ có hai lô chắc chắn không cần tính lại sau sự cố.

Đừng công khai vị trí checkpoint nội bộ, đường dẫn hệ thống, dữ liệu nguồn hoặc bí mật chỉ để hiển thị tiến độ. Nếu người dùng chỉ cần số lô đã lưu, DTO trả đúng số đó.

### Phần trăm và công việc nhiều giai đoạn

Với tổng đã biết:

```text
percent = 100 * completed / total
```

Cần xử lý riêng `total = 0`: công việc không có phần tử có thể thành công mà không thực hiện vòng lặp; không thực hiện phép chia cho không. Khi tổng chưa biết, trả `total: null`, `percent: null` và hiển thị số lượng đã làm cùng pha hiện tại. Không dùng 0% để diễn đạt “chưa biết tổng”.

Với các pha có chi phí khác nhau, trung bình phần trăm theo số pha thường gây hiểu lầm. “Đọc 100 bản ghi” không tương đương “ghi một tệp kết quả”. Có thể:

- Hiển thị tiến độ riêng theo từng pha, dễ giải thích nhất.
- Dùng trọng số được xác định từ đặc tính công việc và công khai rằng đó là ước lượng.
- Chỉ hiển thị “đang công bố kết quả” khi chưa có thước đo đáng tin cậy.

Không báo thành công chỉ vì `completed == total`. Có thể vẫn còn bước kiểm tra, commit giao dịch hoặc công bố kết quả. `state == succeeded` mới là xác nhận hoàn tất; giao diện có thể ghi “8/8 lô, đang lưu kết quả” thay vì đổi ngay sang dấu hoàn tất.

### Tính đơn điệu và tần suất cập nhật

Trong một attempt, tiến độ đã công bố thường không giảm. Qua attempt mới, số hiển thị có thể lùi về checkpoint. Phải tăng `attempt` để người dùng hiểu sự thay đổi, không làm thanh tiến độ tự chạy lùi mà không giải thích.

Không nhất thiết ghi một bản cập nhật cho mỗi phần tử. Có thể cập nhật sau một số lô hoặc một khoảng thời gian, còn trạng thái cuối luôn phải được lưu. Giới hạn tần suất bảo vệ cơ sở dữ liệu và kênh thông báo; giới hạn này không được làm mất heartbeat quá lâu so với lease.

Heartbeat và tiến độ là hai tín hiệu khác nhau:

- Heartbeat mới: worker còn có khả năng liên lạc và gia hạn quyền thực thi.
- Tiến độ mới: công việc có tiến triển theo đơn vị được đo.
- Heartbeat vẫn mới nhưng tiến độ đứng lâu: có thể đang chờ I/O, xử lý một lô lớn hoặc vướng một pha không có tiến độ chi tiết.
- Mất heartbeat: có thể do worker chết, mất kết nối hoặc kho trạng thái không truy cập được. Chưa đủ để kết luận hiệu ứng bên ngoài chưa xảy ra.

## 4. Hợp đồng quan sát qua API và CLI

### API đọc trạng thái

Một API điều khiển có thể cung cấp:

| Thao tác | Hợp đồng minh họa |
| --- | --- |
| Đọc trạng thái | `GET /v1/jobs/{job_id}` |
| Yêu cầu hủy | `POST /v1/jobs/{job_id}/cancel` |
| Phục hồi có kiểm soát | `POST /v1/jobs/{job_id}/recover` |
| Đọc lịch sử nếu được cấp quyền | `GET /v1/jobs/{job_id}/events` |

Các đường dẫn chỉ là thiết kế giao diện. Không có địa chỉ máy chủ thật hoặc lệnh gửi yêu cầu trong bài.

Lần tạo công việc ban đầu thường trả `202 Accepted` cùng liên kết đọc trạng thái. Điều đó có nghĩa là đã tiếp nhận công việc, không có nghĩa là đã xử lý xong. Endpoint đọc trạng thái có thể trả `200` và một ảnh chụp nhất quán; các trường nên được đọc trong cùng một snapshot để tránh tổ hợp như “attempt mới nhưng tiến độ cũ”.

Một chiến lược polling đơn giản:

1. Đọc trạng thái và lưu `ETag`, chẳng hạn `"rev-18"`.
2. Chờ một khoảng có giới hạn, thêm jitter nhỏ để nhiều client không cùng truy vấn một lúc.
3. Gửi lần đọc sau với `If-None-Match`; `304 Not Modified` cho biết không có ảnh chụp mới.
4. Khi gặp giới hạn tải, tôn trọng `Retry-After`; khi lỗi tạm thời, backoff có trần.
5. Dừng polling khi có trạng thái cuối, hết ngân sách chờ, người dùng ngắt quan sát hoặc quyền truy cập không còn hợp lệ.

`Ctrl+C` khi đang theo dõi chỉ nên dừng client quan sát. Nó không mặc nhiên hủy công việc trên máy chủ. Người dùng cần thao tác hủy riêng, có định danh công việc và kiểm tra quyền rõ ràng.

SSE hoặc WebSocket giúp giảm độ trễ hiển thị nhưng không thay đổi nguồn sự thật. Sau khi nối lại, client vẫn phải đọc snapshot hoặc tiếp tục từ một con trỏ sự kiện hợp lệ. Sự kiện có thể trùng hoặc tới muộn: chỉ áp dụng bản cập nhật mới hơn theo revision của cùng job, không chỉ so sánh phần trăm. Kết nối đẩy cũng phải được xác thực, giới hạn số lượng và chấm dứt khi quyền truy cập bị thu hồi.

### CLI không nên tạo một giao thức khác

CLI nên gọi cùng lớp điều khiển hoặc cùng API, không chỉnh trực tiếp hàng đợi hay cơ sở dữ liệu theo một bộ quy tắc riêng. Các thao tác giao diện giả định có thể là:

```text
jobctl show JOB_ID
jobctl watch JOB_ID
jobctl cancel JOB_ID --if-revision REVISION
jobctl recover JOB_ID --if-revision REVISION --reason LY_DO
```

Đây là tên lệnh minh họa, không phải một công cụ được cài sẵn hoặc cần chạy. CLI phải hiển thị rõ tenant/tài khoản hiện hành và công việc được chọn trước thao tác điều khiển có tác động.

Khi đầu ra là terminal, có thể cập nhật một dòng tiến độ. Khi được chuyển vào tệp hoặc pipeline, nên xuất từng bản ghi có cấu trúc thay vì ký tự điều khiển terminal. Thông báo cho người vận hành đi ra `stderr`; dữ liệu để công cụ khác đọc đi ra `stdout`. Tên công việc và thông báo lấy từ dữ liệu không tin cậy cần được lọc ký tự điều khiển trước khi hiển thị.

Mã thoát cũng là một phần của hợp đồng. Ví dụ CLI `watch` có thể quy định 0 cho `succeeded`, một mã riêng cho `failed`, một mã cho `cancelled`, và một mã khác cho hết thời gian chờ của client. Không coi “client hết thời gian chờ” là “job thất bại”. Với lệnh `cancel`, mã thành công có thể chỉ nghĩa là yêu cầu hủy được tiếp nhận; nếu cần chờ tới `cancelled`, phải có tùy chọn chờ rõ ràng.

## 5. Hủy hợp tác tại ranh giới an toàn

Yêu cầu hủy là một ý định bền vững. Nó không phải tín hiệu khẳng định tiến trình đã dừng.

Quy trình thông thường:

1. Xác thực người yêu cầu và kiểm tra quyền với đúng job.
2. Cập nhật có điều kiện `running -> cancel_requested`, ghi thời điểm và chủ thể yêu cầu.
3. Worker kiểm tra cờ hủy giữa các đơn vị xử lý hoặc tại điểm chờ có giới hạn.
4. Worker hoàn tất hoặc rollback đơn vị hiện tại theo hợp đồng nghiệp vụ.
5. Lưu checkpoint cần thiết, dọn tài nguyên thuộc riêng job và ghi `cancelled`.

Khoảng trễ hủy phụ thuộc độ dài của đơn vị không thể ngắt. Nếu một bước I/O có thể chờ vô hạn, kiểm tra cờ giữa các lô chưa đủ; cần timeout có giới hạn cho bước đó. Với mã bất đồng bộ Python, cancellation của coroutine có thể giúp ngắt các điểm chờ phù hợp, nhưng không tự thu hồi một yêu cầu đã được dịch vụ ngoài chấp nhận. Với thư viện chặn luồng, việc hủy đối tượng chờ cũng không nhất thiết dừng công việc bên dưới.

### Phạm vi tài nguyên phải thuộc đúng công việc

Dọn dẹp chỉ được chạm tới tài nguyên đã được ghi nhận là do job hoặc attempt đó sở hữu. Ví dụ tệp tạm theo job, giao dịch hiện hành, hoặc handle được tạo trong attempt. Không dùng thao tác dừng toàn bộ worker pool, xóa cả queue hay đóng kết nối dùng chung như cách hủy một job.

Không nhận đường dẫn tùy ý từ yêu cầu hủy để xóa dữ liệu. Nếu cần dọn tệp, tra resource ID đã được hệ thống gắn với job, kiểm tra phạm vi tenant và chính sách lưu giữ. Tài nguyên dùng chung có thể có nhiều người sở hữu; một người hủy công việc không được làm gián đoạn người khác.

### Hủy không phải rollback mọi thứ

Nếu ba bản ghi đã được commit trước khi yêu cầu hủy tới, `cancelled` không tự làm ba bản ghi biến mất. Phải công bố rõ một trong các chính sách:

- Chỉ công bố kết quả một lần ở cuối; hủy trước đó làm kết quả tạm không hiển thị.
- Giữ phần kết quả đã commit và trả số lượng đã hoàn tất.
- Có quy trình bù trừ riêng cho hiệu ứng được phép đảo ngược.

Không hứa “không có gì xảy ra” nếu hệ thống chỉ đảm bảo “không bắt đầu thêm đơn vị mới”. Ghi thông điệp như “Đã dừng, 2/8 lô đã được lưu” thường đúng hơn “Đã hoàn tác”.

### Tính lặp an toàn của yêu cầu hủy

Gửi lại cùng yêu cầu hủy không được tạo thêm công việc hoặc đảo trạng thái cuối. Khi job đã `cancel_requested` hoặc `cancelled`, trả lại ảnh chụp hiện có. Khi job đã `succeeded` hoặc `failed`, trả rõ trạng thái cuối và cho biết không có chuyển đổi hủy mới.

Có thể dùng `200` khi đã trả ảnh chụp cuối và `202` khi yêu cầu hủy đang chờ worker xác nhận. Nếu dùng quy ước HTTP khác, điều quan trọng là client không suy ra `cancelled` chỉ từ mã thành công của request.

## 6. Nhận diện công việc bị kẹt bằng lease và nhiều tín hiệu

### Lease là quyền thực thi có thời hạn

Một worker nhận job cùng một lease. Trong khoảng thời gian đó, nó được quyền thực hiện và cập nhật attempt. Worker phải gia hạn trước khi lease hết hạn. Các mốc được so sánh theo thời gian đáng tin cậy của máy chủ hoặc cơ sở dữ liệu, không theo đồng hồ do client gửi.

Ví dụ giả định:

- Lease có độ dài 30 đơn vị thời gian.
- Worker gửi heartbeat thường xuyên hơn độ dài lease.
- Chỉ xem xét phục hồi sau khi lease hết hạn thêm 5 đơn vị đệm.
- Điều kiện biên là `now >= lease_until`: lease đã hết hạn.

Các con số chỉ dùng để minh họa. Trong triển khai thật, chọn ngưỡng dựa trên độ trễ kho trạng thái, thời gian tạm dừng tiến trình và đặc tính công việc. Khoảng đệm hạn chế phục hồi quá sớm nhưng không thay thế cơ chế ngăn worker cũ ghi kết quả.

### Phân loại trước khi quyết định

| Tín hiệu | Nhận định có thể có | Hành động ban đầu |
| --- | --- | --- |
| `queued` quá lâu, chưa có lease | Thiếu năng lực xử lý hoặc đường điều phối có vấn đề | Kiểm tra độ sâu hàng đợi và việc tiếp nhận, không tạo bản sao tùy tiện |
| `running`, lease còn hạn, tiến độ mới | Đang xử lý bình thường | Tiếp tục quan sát |
| `running`, heartbeat mới, tiến độ đứng lâu | Một bước chậm hoặc worker còn sống nhưng không tiến triển | So với giới hạn thời gian của pha, xem thông tin chẩn đoán đã lọc |
| `running`, lease hết hạn | Chủ sở hữu hiện tại không còn quyền ghi hợp lệ | Đánh giá checkpoint và tính an toàn trước phục hồi |
| `cancel_requested`, lease hết hạn | Chưa nhận xác nhận dừng | Khóa attempt cũ, kết thúc theo ý định hủy; không xếp lại để chạy tiếp |

Không chỉ dựa vào `updated_at`: một người sửa nhãn công việc cũng có thể làm trường đó đổi. Nên có `heartbeat_at`, `last_progress_at`, `phase_started_at` riêng nếu chính sách vận hành cần phân biệt các tín hiệu này.

### Fencing token ngăn kết quả đến muộn

Lease hết hạn không làm worker cũ tự biến mất. Một tiến trình có thể bị tạm dừng rồi tiếp tục, hoặc kết nối của nó có thể hồi phục. Vì vậy, mỗi quyền thực thi cần một số thế hệ tăng dần, thường gọi là fencing token.

Mọi lần ghi quan trọng phải kèm token đã nhận. Kho trạng thái chỉ chấp nhận nếu token vẫn là token hiện hành và lease vẫn hợp lệ. Khi phục hồi, tăng token trong giao dịch trước khi cho attempt mới chạy. Worker cũ có thể tiếp tục tính toán cục bộ nhưng không được ghi đè tiến độ, checkpoint hay kết quả của attempt mới.

Cơ chế này chỉ bảo vệ nơi thực sự kiểm tra token. Nếu worker gọi một hệ thống ngoài không hỗ trợ fencing, cần khóa chống lặp nghiệp vụ, quy trình đối soát hoặc thiết kế hiệu ứng an toàn riêng. Chỉ kiểm tra token ở đầu vòng lặp không bảo vệ được một hiệu ứng đã diễn ra sau đó nhưng trước lần kiểm tra tiếp theo.

## 7. Phục hồi là một giao dịch điều khiển, không phải nút “gửi lại”

Phục hồi an toàn thường cần các điều kiện:

1. Người gọi có quyền phục hồi đối với đúng công việc, không chỉ quyền đọc.
2. Trạng thái còn hoạt động và lease đã hết hạn theo chính sách.
3. Snapshot mà người gọi dựa vào còn hiện hành, kiểm tra bằng revision hoặc điều kiện tương đương.
4. Checkpoint tương thích với phiên bản mã và dữ liệu đầu vào.
5. Các hiệu ứng đã thực hiện có thể được chống lặp hoặc đối soát.
6. Số lần thử, thời gian tổng và ngân sách tài nguyên chưa vượt giới hạn.

Trong cùng một giao dịch, hệ thống có thể khóa bản ghi job, kiểm tra điều kiện, tăng fencing token, ghi lại attempt mới, đặt lại tiến độ về checkpoint và ghi một sự kiện điều phối bền vững. Mẫu transactional outbox giúp tránh khoảng trống “đã đổi sang queued nhưng chưa gửi thông điệp”. Bộ chuyển tiếp outbox có thể gửi lặp, do đó phía nhận vẫn cần cơ chế claim và chống lặp.

Không giữ giao dịch cơ sở dữ liệu mở trong suốt thời gian tính toán. Giao dịch bảo vệ các chuyển trạng thái ngắn; lease và fencing bảo vệ quyền thực thi qua thời gian dài.

### Tránh hai người cùng phục hồi

API có thể yêu cầu `If-Match: "rev-18"`. Nếu revision đã thay đổi, trả `412 Precondition Failed` và yêu cầu client đọc lại. Một xung đột quy tắc nghiệp vụ, chẳng hạn lease vẫn còn hạn, có thể trả `409 Conflict`. Không tự bỏ điều kiện chỉ vì client gặp xung đột.

Heartbeat cũng có thể làm revision thay đổi. Với công việc cập nhật rất thường xuyên, có thể tách phiên bản điều khiển khỏi phiên bản hiển thị để giảm xung đột giả. Dù chọn cách nào, việc kiểm tra trạng thái và lease vẫn phải diễn ra trong giao dịch.

Một `Idempotency-Key` cho thao tác phục hồi giúp client gửi lại sau khi mất phản hồi mà không tạo thêm attempt. Khóa phải được lưu bền vững, gắn với chủ thể, tenant, job, loại thao tác và nội dung yêu cầu. Dùng lại cùng khóa với nội dung khác phải bị từ chối. Revision chống cập nhật trên snapshot cũ; idempotency key chống lặp cùng một yêu cầu. Hai cơ chế không thay thế nhau.

### Khi không nên tự động phục hồi

Không tự động chạy lại khi chưa biết một hiệu ứng bên ngoài đã thành công hay chưa, khi checkpoint bị hỏng, khi phiên bản dữ liệu không còn tương thích hoặc khi lỗi lặp lại vượt ngưỡng. Chuyển sang trạng thái cần xem xét, giữ lịch sử và báo người có quyền xử lý. Tăng số lần thử không phải là cách sửa dữ liệu đầu vào không hợp lệ.

Khi ý định hủy đã được chấp nhận, phục hồi phần điều khiển phải bảo toàn ý định đó. Không biến “worker bị mất sau khi được yêu cầu hủy” thành một attempt mới tiếp tục làm việc.

## 8. Sản phẩm mẫu: mô hình Python thuần bộ nhớ để đọc chuyển trạng thái

Ví dụ sau chỉ mô tả một job hữu hạn gồm tám lô giả. Không có máy chủ HTTP, CLI thực, luồng, tiến trình, mạng, broker hoặc hiệu ứng nghiệp vụ. Thời gian là số nguyên truyền vào từ kịch bản minh họa, không phải dữ liệu người gọi được quyền tự quyết trong hệ thống thật. Không cần thực thi mã để theo dõi các chuyển đổi.

Để tập trung vào bất biến, mỗi lời gọi được xem như một bước tuần tự. Trong ứng dụng có nhiều worker, các bước kiểm tra rồi sửa này phải nằm trong giao dịch, khóa hoặc compare-and-swap thực sự; GIL không phải khóa phân tán.

```python
from dataclasses import dataclass

TERMINAL = {"succeeded", "failed", "cancelled"}
ACTIVE = {"running", "cancel_requested"}
LEASE_LENGTH = 30
RECOVERY_GRACE = 5


class Conflict(Exception):
    pass


class StaleRevision(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    tenant: str
    subject: str
    permissions: frozenset[str]


@dataclass
class Job:
    job_id: str
    tenant: str
    owner: str
    state: str = "queued"
    attempt: int = 1
    revision: int = 1
    epoch: int = 0
    completed: int = 0
    total: int = 8
    checkpoint: int = 0
    heartbeat_at: int | None = None
    lease_until: int | None = None


def authorized_job(
    jobs: dict[str, Job],
    principal: Principal,
    job_id: str,
    permission: str,
) -> Job:
    # Principal do lớp xác thực tin cậy tạo ra, không lấy tenant từ body.
    if permission not in principal.permissions:
        raise PermissionError("operation not permitted")
    job = jobs.get(job_id)
    if (
        job is None
        or job.tenant != principal.tenant
        or job.owner != principal.subject
    ):
        # Không phân biệt job vắng mặt với job ngoài phạm vi được xem.
        raise LookupError("job not found")
    return job


def check_revision(job: Job, expected: int) -> None:
    if job.revision != expected:
        raise StaleRevision("read the current snapshot first")


def live_worker(job: Job, token: int, now: int) -> None:
    if token != job.epoch or job.state not in ACTIVE:
        raise Conflict("worker no longer owns this attempt")
    if job.lease_until is None or now >= job.lease_until:
        raise Conflict("lease expired")


def claim(job: Job, expected: int, now: int) -> int:
    # Chỉ lớp worker nội bộ được gọi; không phải endpoint cho người dùng.
    check_revision(job, expected)
    if job.state != "queued":
        raise Conflict("job is not queued")
    job.epoch += 1
    job.state = "running"
    job.heartbeat_at = now
    job.lease_until = now + LEASE_LENGTH
    job.revision += 1
    return job.epoch


def heartbeat(job: Job, token: int, now: int) -> bool:
    live_worker(job, token, now)
    job.heartbeat_at = now
    job.lease_until = now + LEASE_LENGTH
    job.revision += 1
    return job.state == "cancel_requested"


def report_progress(
    job: Job,
    token: int,
    now: int,
    completed: int,
    durable_completed: int,
) -> None:
    live_worker(job, token, now)
    if job.state != "running":
        raise Conflict("observe cancellation before more work")
    if not job.completed <= completed <= job.total:
        raise ValueError("progress must be bounded and nondecreasing")
    if not job.checkpoint <= durable_completed <= completed:
        raise ValueError("checkpoint must be bounded and nondecreasing")
    job.completed = completed
    job.checkpoint = durable_completed
    job.heartbeat_at = now
    job.lease_until = now + LEASE_LENGTH
    job.revision += 1


def request_cancel(
    jobs: dict[str, Job],
    principal: Principal,
    job_id: str,
    expected: int,
) -> str:
    job = authorized_job(jobs, principal, job_id, "jobs:cancel")
    check_revision(job, expected)
    if job.state in TERMINAL or job.state == "cancel_requested":
        return job.state
    if job.state == "queued":
        job.state = "cancelled"
        job.epoch += 1
        job.lease_until = None
    elif job.state == "running":
        job.state = "cancel_requested"
    else:
        raise Conflict("unsupported state")
    job.revision += 1
    return job.state


def acknowledge_cancel(job: Job, token: int, now: int) -> None:
    live_worker(job, token, now)
    if job.state != "cancel_requested":
        raise Conflict("no cancellation to acknowledge")
    # Giả định worker đã xong ranh giới an toàn, không còn hiệu ứng đang chờ.
    job.state = "cancelled"
    job.epoch += 1
    job.lease_until = None
    job.revision += 1


def finish(job: Job, token: int, now: int) -> None:
    live_worker(job, token, now)
    if job.state != "running":
        raise Conflict("cancellation already accepted")
    if job.completed != job.total or job.checkpoint != job.total:
        raise Conflict("durable work is incomplete")
    # Trong ví dụ, không có kết quả bên ngoài cần công bố.
    job.state = "succeeded"
    job.epoch += 1
    job.lease_until = None
    job.revision += 1


def recover(
    jobs: dict[str, Job],
    principal: Principal,
    job_id: str,
    expected: int,
    now: int,
) -> str:
    job = authorized_job(jobs, principal, job_id, "jobs:recover")
    check_revision(job, expected)
    if job.state not in ACTIVE or job.lease_until is None:
        raise Conflict("no active attempt to recover")
    if now < job.lease_until + RECOVERY_GRACE:
        raise Conflict("recovery window has not opened")

    # Kiểm tra và các thay đổi sau phải commit nguyên tử trong bản thật.
    job.epoch += 1
    job.lease_until = None
    if job.state == "cancel_requested":
        job.state = "cancelled"
    else:
        job.state = "queued"
        job.attempt += 1
        job.completed = job.checkpoint
        job.heartbeat_at = None
    job.revision += 1
    return job.state
```

Các hàm nội bộ nhận `Job` và token chỉ đại diện cho lớp worker tin cậy. API công khai không được cho người dùng gửi tùy ý `epoch`, `owner`, `lease_until` hoặc gọi `claim`. Token không phải là cơ chế xác thực thay cho danh tính worker và phạm vi truy cập kho dữ liệu.

Hàm `authorized_job` cố ý áp dụng cả tenant và chủ sở hữu, kể cả thao tác phục hồi. Người vận hành phục hồi công việc của người khác cần một chính sách ủy quyền rõ ràng theo tenant và tài nguyên, không bỏ toàn bộ điều kiện chủ sở hữu vì có một cờ “admin”. Quyền đọc cũng cần một đường truy cập kiểm tra phạm vi tương tự trước khi tạo DTO.

### Những điều ví dụ có và chưa có

Ví dụ có kiểm tra revision, tiến độ không giảm trong attempt, lease có giới hạn, token thế hệ và ý định hủy. Nó chưa có lưu trữ bền vững, nhật ký audit, idempotency key HTTP, giao dịch thực, xác thực worker, giới hạn số lần phục hồi, transactional outbox hoặc bộ điều phối. Không dùng nguyên khối bộ nhớ này làm dịch vụ nhiều tiến trình.

`durable_completed` trong ví dụ là dữ kiện giả định đã được xác nhận. Trong ứng dụng thật, không nhận số này từ client không tin cậy. Worker chỉ nâng checkpoint sau khi phần kết quả tương ứng đã bền vững. Nếu hiệu ứng và checkpoint nằm ở hai hệ thống khác nhau, phải giải quyết cửa sổ lỗi bằng idempotency hoặc đối soát, không chỉ đặt tên trường là “durable”.

Các thời điểm truyền vào phải không đi lùi trong kịch bản. Trong hệ thống phân tán thật, dùng thời gian máy chủ nhất quán cho lease; đo khoảng thời gian cục bộ bằng đồng hồ đơn điệu khi thích hợp. Không so sánh trực tiếp timestamp đơn điệu của hai tiến trình khác nhau.

## 9. Đọc một kịch bản hữu hạn, không điều phối công việc thật

Giả sử có đúng một job `demo-summary-01` thuộc tenant `demo-a`, chủ sở hữu `learner-a`. Chủ thể minh họa chỉ được thao tác trên công việc thuộc phạm vi đó và có các quyền cần thiết. Job có tám lô giả, revision ban đầu là 1, attempt là 1, epoch là 0.

Phần này khép kín sản phẩm mẫu ở mục 8: từ job chờ, qua tiến độ, phục hồi về checkpoint rồi kết thúc do hủy. Đoạn nối sau dùng cùng các định nghĩa ở mục 8, chỉ thao tác trên đúng một đối tượng trong bộ nhớ; đọc để đối chiếu, không yêu cầu thực thi bài học.

```python
principal = Principal(
    tenant="demo-a",
    subject="learner-a",
    permissions=frozenset({"jobs:read", "jobs:cancel", "jobs:recover"}),
)
job = Job(job_id="demo-summary-01", tenant="demo-a", owner="learner-a")
jobs = {job.job_id: job}
token = claim(job, expected=1, now=100)
report_progress(job, token, now=105, completed=2, durable_completed=2)
report_progress(job, token, now=110, completed=3, durable_completed=2)
recover(jobs, principal, job.job_id, expected=4, now=146)
token = claim(job, expected=5, now=147)
request_cancel(jobs, principal, job.job_id, expected=6)
acknowledge_cancel(job, token, now=149)
visible = authorized_job(jobs, principal, job.job_id, "jobs:read")
snapshot = {
    "job_id": visible.job_id,
    "state": visible.state,
    "attempt": visible.attempt,
    "revision": visible.revision,
    "completed": visible.completed,
    "checkpoint": visible.checkpoint,
    "total": visible.total,
}
```

Sản phẩm cuối là snapshot `cancelled`, attempt 2, revision 8, đã xử lý và lưu 2/8 lô. Snapshot công khai không cần lộ epoch; cột epoch trong bảng dưới chỉ phục vụ phân tích nội bộ. Bảng là truy vết trên giấy của các hàm ở trên. Đơn vị thời gian là đơn vị giả định; không phải lịch thực hiện tác vụ.

| Bước | Thời điểm | Chuyển đổi | Trạng thái sau bước | Attempt / revision / epoch | Tiến độ / checkpoint | Lease tới |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 100 | Claim với revision 1 | `running` | 1 / 2 / 1 | 0 / 0 | 130 |
| 2 | 105 | Báo đã xử lý 2, lưu bền 2 | `running` | 1 / 3 / 1 | 2 / 2 | 135 |
| 3 | 110 | Báo đã xử lý 3, lưu bền 2 | `running` | 1 / 4 / 1 | 3 / 2 | 140 |
| 4 | 146 | Phục hồi với revision 4 | `queued` | 2 / 5 / 2 | 2 / 2 | Không có |
| 5 | 147 | Claim với revision 5 | `running` | 2 / 6 / 3 | 2 / 2 | 177 |
| 6 | 148 | Yêu cầu hủy với revision 6 | `cancel_requested` | 2 / 7 / 3 | 2 / 2 | 177 |
| 7 | 149 | Worker token 3 xác nhận dừng | `cancelled` | 2 / 8 / 4 | 2 / 2 | Không có |

### Phân tích thiết kế và nhánh ngoại lệ

- Bước 4 hợp lệ vì lease 140 đã hết và khoảng đệm kết thúc ở 145. Tiến độ lùi từ 3 về 2 nhưng attempt tăng, nên giao diện phải ghi nhận việc tiếp tục từ checkpoint.
- Bước 4 không trực tiếp thực thi lô nào. Nó chỉ đổi quyền sở hữu và trạng thái. Trong hệ thống thật, một sự kiện điều phối bền vững còn cần được xử lý sau đó.
- Bước 6 không làm job thành `cancelled` ngay. Trạng thái giữa chừng thể hiện đúng việc đang đợi worker tới ranh giới an toàn.
- Một cập nhật đến trễ với token 1 không còn quyền ghi, kể cả nếu mang số tiến độ lớn hơn.
- Sau bước 7, một heartbeat với token 3 cũng bị từ chối. Trạng thái cuối không bị mở lại.

Nếu thay bước 7 bằng việc worker mất liên lạc, sau khi lease 177 hết hạn và qua khoảng đệm, phục hồi phần điều khiển sẽ đưa `cancel_requested` tới `cancelled`. Nó không tăng attempt để chạy tiếp. Trước khi báo rằng mọi tài nguyên đã dừng, hệ thống thật vẫn phải bảo đảm hiệu ứng bên ngoài đã được xử lý theo hợp đồng; việc ghi trạng thái không tự ngắt một lời gọi đang tồn tại ở nơi khác.

### Một yêu cầu phục hồi từ giao diện

Người dùng có thể nhìn thấy bản xem trước như sau:

```text
Công việc: demo-summary-01
Phạm vi: demo-a / learner-a
Trạng thái: running, lease đã hết hạn
Attempt hiện tại: 1
Tiến độ gần nhất: 3/8 lô
Checkpoint có thể tiếp tục: 2/8 lô
Điều kiện: revision phải còn là 4
Kết quả dự kiến: attempt 2, tiếp tục từ lô sau checkpoint 2
```

Bản xem trước không phải quyền ghi. Khi xác nhận thao tác, máy chủ phải kiểm tra lại toàn bộ điều kiện. Nếu worker đã gia hạn hoặc trạng thái đã đổi, trả xung đột và ảnh chụp mới thay vì phục hồi theo dữ liệu cũ.

## 10. Bảo mật, quan sát và giới hạn tài nguyên

### Phân quyền ở mọi đường vào

`job_id` khó đoán không thay thế phân quyền. Kiểm tra phạm vi khi đọc trạng thái, theo dõi sự kiện, tải kết quả, hủy và phục hồi. Danh tính tenant phải đến từ ngữ cảnh xác thực đáng tin cậy, không từ một trường do client tự điền.

Một chính sách tối thiểu có thể tách `jobs:read`, `jobs:cancel`, `jobs:recover` và `jobs:read-result`. Endpoint điều khiển cũng cần bảo vệ phù hợp với phương thức xác thực: chẳng hạn chống CSRF nếu dùng cookie trình duyệt. Không đưa token bí mật vào URL để tiện sao chép lệnh.

Kết quả và thông báo lỗi có thể chứa dữ liệu nhạy cảm. API chỉ trả mã lỗi ổn định và lời giải thích được phép công bố; stack trace đầy đủ thuộc kênh chẩn đoán có kiểm soát. Liên kết tải kết quả phải có phạm vi và thời hạn phù hợp, không cấp quyền rộng hơn quyền xem job.

### Nhật ký và đo lường

Mỗi chuyển đổi điều khiển nên có: job, tenant trong phạm vi được phép ghi log, attempt, revision trước/sau, chủ thể, lý do, thời điểm, kết quả và mã tương quan. Lưu yêu cầu hủy tách với xác nhận hủy để đo được độ trễ thực tế.

Các chỉ số hữu ích gồm:

- Độ trễ từ `queued` tới `running`.
- Thời gian từ yêu cầu hủy tới `cancelled`.
- Số job có lease hết hạn và số job chỉ đứng tiến độ nhưng vẫn có heartbeat.
- Số lần phục hồi thành công, bị từ chối vì stale revision và vượt ngân sách.
- Số cập nhật bị từ chối do token cũ.
- Tần suất và chi phí truy vấn trạng thái.

Không dùng `job_id` không giới hạn làm nhãn metric tổng hợp vì dễ tạo số chuỗi quá lớn. Giữ định danh chi tiết trong log hoặc trace; metric nên nhóm theo loại công việc, trạng thái và nhóm phạm vi có giới hạn.

### Ngân sách vận hành

Giới hạn số lần phục hồi, số lần retry tự động, số công việc đang hoạt động theo tenant và tần suất yêu cầu điều khiển. Backoff cần có trần và điểm dừng; một worker lỗi không được tạo vòng phục hồi vô hạn làm cạn queue hoặc cơ sở dữ liệu.

Có thể đặt thời hạn tổng cho job, tách khỏi lease của từng attempt và timeout theo từng thao tác I/O. Gia hạn lease không được vô tình gia hạn deadline nghiệp vụ mãi mãi. Công việc đã quá hạn cần chuyển theo chính sách rõ ràng, có thể là yêu cầu hủy hoặc chờ xử lý thủ công.

Thời hạn lưu trạng thái phải dài hơn thời gian client được phép theo dõi. Khi xóa lịch sử, cần phân biệt job chưa từng tồn tại, job không thuộc phạm vi và job đã hết thời hạn theo chính sách riêng tư. Không xóa idempotency record quá sớm trong khi một yêu cầu cũ vẫn có thể được gửi lại hợp lệ.

## 11. Kiểm thử bằng đồng hồ giả và bảng bất biến

Không cần chờ thật 30 đơn vị hay khởi động broker để kiểm tra máy trạng thái. Dùng đồng hồ giả, snapshot giả và thứ tự sự kiện định trước. Với cơ sở dữ liệu thật, một lớp kiểm thử riêng mới xác minh khóa và giao dịch dưới cạnh tranh; mô hình tuần tự không chứng minh tính nguyên tử của triển khai.

| Tình huống tổng hợp | Kết quả cần đối chiếu |
| --- | --- |
| Đọc job thuộc tenant khác | Không trả nội dung hoặc tiết lộ trạng thái |
| Có quyền đọc nhưng không có quyền hủy | Yêu cầu hủy bị từ chối, trạng thái không đổi |
| Hủy khi còn `queued` | Kết thúc `cancelled`; claim tới muộn không thành công |
| Hủy khi `running` | Trước hết là `cancel_requested`, chưa phải xác nhận dừng |
| Gửi lại yêu cầu hủy trên snapshot hiện hành | Không tạo chuyển đổi hoặc tài nguyên mới |
| Gửi yêu cầu với revision cũ | Từ chối cập nhật, yêu cầu đọc lại |
| Báo tiến độ giảm trong cùng attempt | Từ chối |
| Checkpoint lớn hơn số đã xử lý | Từ chối |
| Gia hạn ở đúng `lease_until` | Từ chối vì lease đã hết hạn |
| Phục hồi trước hết khoảng đệm | Từ chối |
| Hai người cùng phục hồi một revision | Chỉ một chuyển đổi commit |
| Worker cũ báo kết quả sau phục hồi | Từ chối bằng token hoặc điều kiện cập nhật tương đương |
| Mất phản hồi sau phục hồi thành công | Gửi lại cùng idempotency key nhận kết quả cũ, không tạo attempt thứ ba |
| Job đang chờ hủy bị mất worker | Bảo toàn ý định hủy, không tự tiếp tục xử lý |
| Tiến độ 8/8 nhưng kết quả chưa commit | Không công bố `succeeded` |
| Client ngắt `watch` | Chỉ dừng quan sát; job không tự bị hủy |

Lưu ý: hai dòng về cạnh tranh giao dịch và idempotency key thuộc triển khai bền vững, không phải khả năng đã có trong đoạn mã bộ nhớ. Thử nghiệm phải chọn đúng lớp cần xác minh, tránh dùng một mô hình đơn giản để tuyên bố hệ thống phân tán đã an toàn.

### Các bất biến nên giữ xuyên suốt

1. Với một job, chỉ một epoch được quyền ghi ở mỗi thời điểm.
2. Worker chỉ ghi khi đúng epoch, đúng trạng thái và lease còn hạn.
3. Trong attempt hiện tại: `0 <= checkpoint <= completed <= total` khi tổng đã biết.
4. Trạng thái cuối không bị heartbeat hoặc kết quả tới muộn mở lại.
5. Mọi thao tác đọc và điều khiển đều kiểm tra phạm vi tài nguyên.
6. Phục hồi không bỏ qua ý định hủy đã được lưu.
7. Thành công chỉ được công bố sau khi phần kết quả cần thiết đã bền vững.
8. Retry hoặc recovery có giới hạn và để lại dấu vết, không âm thầm làm lại vô hạn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Giao diện báo thành công ngay khi thấy 8/8 lô | Đồng nhất số đã xử lý với commit kết quả; người dùng có thể nhận liên kết chưa dùng được | Giữ `running` và thông báo đang lưu; chỉ đánh dấu hoàn tất khi snapshot có `state: succeeded` |
| Hủy một job bằng cách dừng cả pool hoặc xóa cả queue | Nhầm tài nguyên dùng chung với tài nguyên của job; công việc khác bị gián đoạn | Ghi ý định hủy theo job, dừng hợp tác tại điểm an toàn và chỉ dọn resource ID thuộc job/attempt đó |
| Tự phục hồi vì thanh tiến độ đứng, dù heartbeat còn mới | Bỏ qua lease và độ dài pha; tạo thêm chủ thể thực thi khi chủ cũ còn hợp lệ | Đối chiếu lease, heartbeat, giới hạn pha; chỉ phục hồi sau khoảng đệm và khi checkpoint, ngân sách, hiệu ứng đều cho phép |
| Nhận kết quả token cũ vì số tiến độ cao hơn | Dùng phần trăm thay quyền sở hữu; attempt cũ ghi đè kết quả hoặc mở lại trạng thái cuối | Kiểm tra epoch, lease và trạng thái ngay tại mỗi lần ghi; tăng epoch nguyên tử khi phục hồi và từ chối cập nhật muộn |
| Cho xem hoặc hủy job chỉ vì người gọi biết `job_id` | Thiếu kiểm tra tenant, chủ sở hữu và quyền thao tác; làm lộ hoặc thay đổi tài nguyên ngoài phạm vi | Lấy danh tính từ xác thực, kiểm tra phạm vi trên mọi đường đọc/điều khiển và trả phản hồi không tiết lộ job ngoài quyền xem |

## Bài thực hành

Chỉ lập bảng hoặc viết hợp đồng từ dữ liệu tổng hợp dưới đây. Mỗi bài độc lập, không gọi API, khởi động worker, gửi tác vụ hay chạy mã trong bài học.

1. **Ảnh chụp tiến độ.** Job `demo-view-01` đang `running`, attempt 3, revision 15, `completed=7`, `checkpoint=6`, `total=12`, đơn vị lô. Hãy lập một dòng hiển thị gồm trạng thái, attempt, phần trăm làm tròn hai chữ số và checkpoint; nêu có được hiển thị nút tải kết quả hoàn tất hay chưa.
2. **Biên lease.** Một snapshot có `running`, attempt 2, revision 9, epoch 4, tiến độ 5/8, checkpoint 4, lease tới 200 và khoảng đệm 5. Xét riêng ba thời điểm giả 200, 204, 205, mỗi lần đều bắt đầu từ snapshot này; người gọi có đủ quyền, checkpoint an toàn và còn ngân sách. Lập bảng cho biết heartbeat còn được nhận không, phục hồi được phép chưa, và snapshot sau lần phục hồi hợp lệ. Không cộng dồn ba trường hợp.
3. **Cạnh tranh hủy và hoàn tất.** Job `running`, revision 12, epoch 6, lease tới 300, đã xử lý và lưu đủ 8/8 lô. Xét độc lập hai thứ tự tại thời điểm giả 290: yêu cầu hủy với revision 12 commit trước `finish`, hoặc `finish` commit trước yêu cầu hủy đó. Ghi trạng thái, revision và epoch sau mỗi bước; với nhánh hủy trước, worker xác nhận dừng tại 292; với nhánh hoàn tất trước, client đọc lại rồi gửi hủy bằng revision mới. Chỉ ra bước bị từ chối và vì sao.
4. **Hợp đồng chung CLI/API.** Chủ thể `demo-a/learner-a` có `jobs:read`, `jobs:cancel`, không có `jobs:recover`. Job `demo-contract-04` thuộc đúng chủ thể, `running`, revision 20, lease còn hạn; job `demo-other-04` thuộc tenant khác. Thiết kế bảng kết quả cho bốn thao tác độc lập trên snapshot ban đầu: đọc job của mình, đọc job tenant khác, hủy job của mình với revision 20, phục hồi job của mình. Mỗi dòng phải có phản hồi API, thông điệp CLI và thay đổi trạng thái. Chọn chính sách không phân biệt job ngoài quyền xem với job không tồn tại. Bổ sung quy tắc `watch` tối đa năm lần đọc, ngắt bằng Ctrl+C và phạm vi dọn dẹp khi hủy.

<details>
<summary>Đáp án gợi ý bài thực hành (1–4)</summary>

1. `demo-view-01 | running | attempt 3 | 7/12 lô (58.33%) | đã lưu 6/12 lô`. Chưa hiện kết quả hoàn tất vì trạng thái vẫn `running`; checkpoint thấp hơn tiến độ cho biết một lô chưa được xác nhận bền vững.
2. Tại 200 và 204: heartbeat đều bị từ chối vì `now >= lease_until`; phục hồi chưa được vì chưa tới 205. Tại 205: heartbeat vẫn bị từ chối, phục hồi được phép; kết quả `queued`, attempt 3, revision 10, epoch 5, tiến độ 4/8, checkpoint 4, lease trống. Khoảng đệm trì hoãn quyền phục hồi, không kéo dài lease của worker cũ.
3. Hủy trước: `cancel_requested / rev13 / epoch6`; `finish` bị từ chối, không thay đổi gì vì ý định hủy đã được lưu; xác nhận dừng tại 292 tạo `cancelled / rev14 / epoch7`, lease trống. Hoàn tất trước: `succeeded / rev13 / epoch7`, lease trống; hủy bằng rev12 bị từ chối do revision cũ, thường ánh xạ `412`. Sau đọc lại, hủy bằng rev13 trả `succeeded` mà không đổi revision/epoch, vì trạng thái cuối không bị viết lại. Hai nhánh đều dựa vào thứ tự commit, không dựa vào thời điểm client bấm nút.
4. Bảng hợp đồng gợi ý:

   | Thao tác | API | CLI | Thay đổi trạng thái |
   | --- | --- | --- | --- |
   | Đọc job của mình | `200`, snapshot revision 20 đã lọc | Hiện `running`, revision 20 | Không |
   | Đọc job tenant khác | `404`, không trả nội dung job | Không tìm thấy công việc trong phạm vi hiện tại | Không |
   | Hủy job của mình | `202`, `cancel_requested`, revision 21 | Đã tiếp nhận yêu cầu hủy, chưa xác nhận dừng | `running -> cancel_requested` |
   | Phục hồi job của mình | `403`, không tiết lộ thêm chi tiết nội bộ | Không có quyền phục hồi | Không |

   `watch` đọc tối đa năm snapshot, kết thúc sớm khi trạng thái cuối, mất quyền hoặc Ctrl+C; nếu hết ngân sách thì báo hết thời gian quan sát, không báo job thất bại. Ctrl+C không gọi thao tác hủy. Hủy chỉ dọn tài nguyên được ghi nhận thuộc job/attempt sau ranh giới an toàn, không chạm queue hoặc kết nối dùng chung. Cả CLI và API phải đi qua cùng kiểm tra quyền và điều kiện cập nhật để không tạo hai cách điều khiển trái nhau.

</details>

## Câu hỏi tự kiểm tra

Không chạy tác vụ hoặc gửi yêu cầu mạng. Với dữ liệu giả định sau, hãy xác định phản hồi điều khiển và giải thích bất biến liên quan:

1. Job đang `running`, revision 9, epoch 4, lease tới 200. Ở thời điểm 199, một người có đủ quyền yêu cầu phục hồi với revision 9. Có được tạo attempt mới không?
2. Với cùng job, lease đã hết, không có heartbeat mới. Ở thời điểm 206, yêu cầu phục hồi revision 9 đã commit và revision thành 10, epoch thành 5. Một yêu cầu thứ hai vẫn mang revision 9 tới ngay sau đó. Phản hồi thích hợp là gì?
3. Attempt cũ báo `completed = 8` bằng token 4 sau tình huống 2. Có nên nhận vì số tiến độ lớn hơn snapshot hiện tại không?
4. Job có tám lô, đã xử lý năm nhưng chỉ lưu bền bốn. Sau phục hồi, giao diện nên hiển thị thế nào?
5. Người dùng dừng CLI `watch` vì cần đóng terminal. Job có bị hủy không?
6. Job đang `cancel_requested`, worker mất lease. Một cơ chế phục hồi được cấp quyền phát hiện tình trạng này sau khoảng đệm. Nó có nên tạo attempt để xử lý phần còn lại không?
7. Một lô đã gửi hiệu ứng tới dịch vụ ngoài nhưng chưa ghi checkpoint. Có thể chỉ dựa vào checkpoint để kết luận hiệu ứng đó chưa xảy ra không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra (1–7)</summary>

1. Không. Lease còn hạn; ngay cả sau 200 vẫn phải chờ hết khoảng đệm của chính sách và kiểm tra các điều kiện khác. API có thể trả xung đột nghiệp vụ.
2. Từ chối do revision cũ, thường biểu diễn bằng `412`. Nếu đó là lần gửi lại của cùng yêu cầu có idempotency key đã được lưu, trả kết quả đã lưu theo hợp đồng thay vì tạo thêm attempt.
3. Không. Token 4 không còn là token hiện hành. Tiến độ lớn hơn không cấp lại quyền sở hữu và không chứng minh kết quả còn hợp lệ.
4. Attempt mới, 4/8 lô đã lưu, tiếp tục từ checkpoint. Có thể giải thích rằng phần tính toán chưa lưu sẽ được làm lại; không giữ 5/8 chỉ để thanh tiến độ trông đẹp hơn.
5. Không. Ngắt quan sát và yêu cầu hủy là hai hành động độc lập.
6. Không. Phải bảo toàn ý định hủy, khóa attempt cũ và kết thúc theo chính sách hủy. Không tự biến hủy thành tiếp tục làm việc.
7. Không. Đây là cửa sổ hiệu ứng chưa xác định; cần idempotency hoặc đối soát với hệ thống liên quan trước khi chạy lại an toàn.

</details>

## Checklist trước khi xuất bản

- [ ] Snapshot có đơn vị, attempt, revision và checkpoint; hợp đồng xử lý riêng tổng bằng 0 và tổng chưa biết, không lộ đường dẫn hay bí mật nội bộ.
- [ ] Trường hợp xử lý đủ lô nhưng chưa commit vẫn không công bố `succeeded` hoặc kết quả hoàn tất.
- [ ] Đối chiếu được hủy khi queued, yêu cầu hủy khi running và thứ tự commit giữa hủy với hoàn tất; không nhầm tiếp nhận với xác nhận dừng.
- [ ] Mọi đường đọc, theo dõi, tải kết quả, hủy và phục hồi đều kiểm tra tenant/tài nguyên/quyền; dọn dẹp chỉ chạm tài nguyên được job sở hữu.
- [ ] Bảng thời gian giả xác nhận không gia hạn tại đúng hạn lease và không phục hồi trước khi hết khoảng đệm.
- [ ] Cập nhật token cũ bị từ chối tại nơi ghi; heartbeat hoặc kết quả muộn không mở lại trạng thái cuối.
- [ ] Thiết kế bền vững có revision, idempotency record, audit và giới hạn thử lại; phục hồi không bỏ qua yêu cầu hủy hay hiệu ứng ngoài chưa xác định.
- [ ] CLI/API cùng hợp đồng quan sát; polling có trần, Ctrl+C chỉ dừng theo dõi, và thông báo hết ngân sách chờ không đổi trạng thái job.

## Tổng kết

Tiến độ đáng tin cậy cần một đơn vị đo rõ ràng, attempt và snapshot nhất quán. Hủy đáng tin cậy cần ý định bền vững, ranh giới dừng an toàn và phạm vi tài nguyên chính xác. Phục hồi đáng tin cậy cần lease, fencing, checkpoint, kiểm soát cạnh tranh và chống lặp hiệu ứng.

CLI và API chỉ là hai cách đi vào cùng một mô hình điều khiển. Khi cả hai tuân theo cùng bất biến, người dùng có thể đóng terminal, tải lại giao diện hoặc gặp mất kết nối mà không làm sai sự thật về công việc đang chạy.

## Tài liệu tham khảo

- [Python: Coroutines and Tasks](https://docs.python.org/3/library/asyncio-task.html)
  Tra cứu cancellation của task, timeout và giới hạn của việc hủy trong mã bất đồng bộ; không đồng nhất với hủy hiệu ứng nghiệp vụ đã commit.
- [Celery: Workers Guide](https://docs.celeryq.dev/en/stable/userguide/workers.html)
  Tra cứu mục revoking tasks để phân biệt yêu cầu thu hồi công việc với việc chấm dứt tiến trình; đối chiếu giới hạn thay vì dùng thao tác diện rộng để hủy một job.
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
  Tra cứu ETag, If-Match, If-None-Match và các mã 202, 304, 409, 412 khi thiết kế hợp đồng quan sát và cập nhật có điều kiện.
