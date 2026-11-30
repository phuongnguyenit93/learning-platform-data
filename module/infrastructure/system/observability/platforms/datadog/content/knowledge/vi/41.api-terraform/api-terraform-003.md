# Phân trang, giới hạn tốc độ, retry và xử lý lỗi

## 1. Mục tiêu: hoàn thành đúng công việc khi API không luôn trả kết quả ngay

Automation Datadog có thể cần đọc nhiều trang logs, liệt kê tài nguyên hoặc cập nhật dashboard và monitor qua Terraform. Một request thành công chưa chắc toàn bộ công việc đã hoàn tất; một request timeout cũng chưa chắc thao tác ghi chưa xảy ra.

Bài thuộc chương **API và Terraform**, hướng dẫn thiết kế việc gọi API theo bốn phần gắn với nhau:

- **Phân trang**: lấy đủ tập dữ liệu theo contract của endpoint.
- **Giới hạn tốc độ**: điều tiết các request cùng dùng tài nguyên API.
- **Retry**: thử lại lỗi phù hợp với giới hạn thời gian và số lần.
- **Xử lý lỗi**: phân biệt lỗi đầu vào, quyền, dữ liệu chưa đủ và kết quả ghi chưa rõ.

Sau bài học, bạn cần mô tả được điều kiện kết thúc, checkpoint, retry budget và bằng chứng hoàn tất cho một job. Với Terraform, bạn cần biết provider retry và số thao tác đồng thời khác nhau, đồng thời biết cách đánh giá một apply thất bại sau khi đã thay đổi một phần.

Ví dụ, cursor, headers, ID và số liệu trong bài là **dữ liệu giả lập**. Tên trường và tính năng được đối chiếu tài liệu ngày 29/11/2026; kiểm tra endpoint, SDK và provider version thực tế trước khi áp dụng. Bài không yêu cầu chạy API hoặc Terraform trên tài khoản thật.

## 2. Đọc contract của đúng endpoint

Đừng bắt đầu từ vòng lặp retry chung cho mọi API. Trước tiên ghi contract của thao tác cần làm:

| Nội dung | Điều phải xác nhận |
| --- | --- |
| Site và base URL | Đúng organization/site và API host |
| Method và path | Endpoint đọc, truy vấn hay thay đổi tài nguyên |
| Authentication | Danh tính, credential và scope phù hợp |
| Pagination | Cursor hay page/offset, tên trường và điều kiện hết |
| Response | Dữ liệu, metadata, warnings và trạng thái nghiệp vụ |
| Rate limit | Header, bucket và phạm vi áp dụng |
| Retry | Lỗi nào có thể thử, thao tác có an toàn để lặp không |
| Giới hạn công việc | Deadline, số trang, số record, lượng dữ liệu |
| Đầu ra | Lưu ở đâu và chống xử lý trùng bằng cách nào |

Logs API v2 có endpoint tìm kiếm bằng POST tại `/api/v2/logs/events/search`; query có `filter`, `sort` và `page`. Quyền đọc tương ứng là `logs_read_data`. [Search logs (POST)](https://docs.datadoghq.com/api/latest/logs/search-logs-post/)

POST trong ví dụ này dùng để truy vấn. Không suy từ chữ POST rằng mọi thao tác đều tạo tài nguyên, và cũng không suy rằng mọi POST đều có thể retry như truy vấn này.

Nếu dùng SDK hoặc provider, kiểm tra phiên bản và các hành vi đã có sẵn. Một wrapper không biết SDK đang retry có thể vô tình nhân số lần gọi.

## 3. Phân trang là một phần của tính đúng đắn

Các kiểu thường gặp:

| Kiểu | Cách tiếp tục | Điểm cần lưu ý |
| --- | --- | --- |
| Cursor | Dùng token do server trả | Không tự giải mã hoặc tự chế cursor |
| Page number | Tăng số trang theo contract | Xác nhận trang bắt đầu và điều kiện hết |
| Offset | Dịch vị trí đọc theo contract | Tập dữ liệu thay đổi có thể ảnh hưởng kết quả |
| Next link | Theo đường dẫn được trả | Kiểm tra origin và xử lý authentication phù hợp |
| Time partition | Chia cửa sổ truy vấn | Không tự thay thế pagination nếu endpoint còn giới hạn |

Tên trường không thống nhất giữa sản phẩm. Logs v2 dùng `meta.page.after` để gửi lại thành `page.cursor`; Metrics inventory có endpoint dùng `meta.pagination.next_cursor`. [Logs pagination](https://docs.datadoghq.com/logs/guide/collect-multiple-logs-with-pagination/), [Metrics inventory API](https://docs.datadoghq.com/api/latest/metrics/list-all-metrics-with-volumes-and-query-activity/)

Vì vậy nên có adapter cho từng endpoint thay vì một hàm cố lấy `next_cursor` ở mọi response.

Một trang có ít record hơn page size không tự là điều kiện kết thúc cho mọi API. Nếu contract còn cursor tiếp, phải xử lý theo cursor đó. Ngược lại, một trang đủ record nhưng không có thông tin tiếp không có nghĩa client được tự tính một cursor mới.

Trong sổ job, ghi riêng:

```text
Endpoint:
Filter:
Thời gian từ–đến:
Sort:
Page size:
Cursor đã xử lý gần nhất:
Số trang thành công:
Số record đã lưu:
Trạng thái đầy đủ hay còn dở:
```

## 4. Ví dụ Logs API v2 với cửa sổ thời gian cố định

Dùng query giả phục vụ điều tra checkout:

```http
POST /api/v2/logs/events/search
Content-Type: application/json
```

Body đầu tiên:

```json
{
  "filter": {
    "from": "2026-11-27T09:00:00Z",
    "to": "2026-11-27T09:15:00Z",
    "query": "service:checkout-api env:lab"
  },
  "sort": "timestamp",
  "page": {
    "limit": 100
  }
}
```

Page size 100 là lựa chọn minh họa, không phải khẳng định về mặc định hoặc trần của mọi endpoint.

Response rút gọn tự soạn:

```json
{
  "data": [
    {"id": "LOG-LAB-001", "type": "log"},
    {"id": "LOG-LAB-002", "type": "log"}
  ],
  "meta": {
    "page": {"after": "CURSOR-LAB-NEXT"},
    "request_id": "REQUEST-LAB-001",
    "status": "done"
  }
}
```

Request tiếp theo giữ filter và sort, thêm cursor:

```json
{
  "filter": {
    "from": "2026-11-27T09:00:00Z",
    "to": "2026-11-27T09:15:00Z",
    "query": "service:checkout-api env:lab"
  },
  "sort": "timestamp",
  "page": {
    "limit": 100,
    "cursor": "CURSOR-LAB-NEXT"
  }
}
```

Datadog mô tả việc lấy cursor từ kết quả trước và gửi lại để đọc tiếp. Dùng thời gian tuyệt đối giúp kiểm soát một lượt quét thay vì để cửa sổ `now` dịch chuyển giữa các trang. [Collect multiple logs with Pagination](https://docs.datadoghq.com/logs/guide/collect-multiple-logs-with-pagination/)

Cửa sổ cố định vẫn không tự bảo đảm một snapshot bất biến của dữ liệu. Log đến trễ, quyền, index hoặc dữ liệu lưu trữ thay đổi có thể ảnh hưởng tập đọc. Ghi thời điểm chạy và xử lý late arrival theo nhu cầu.

Các mẫu HTTP trên không chứa credential. Khi dùng thật, cấu hình đúng API host và cơ chế xác thực được endpoint hỗ trợ; tránh ghi secret vào log chẩn đoán.

## 5. Vòng lặp phân trang và checkpoint

Thuật toán minh họa cho một truy vấn đọc:

```text
cursor = checkpoint hợp lệ hoặc không có
seen_cursors = tập rỗng

lặp:
    nếu hết deadline hoặc vượt giới hạn trang:
        kết thúc ở trạng thái chưa hoàn tất

    response = đọc trang bằng cùng filter/sort và cursor
               với retry có giới hạn

    xác minh HTTP, schema, status và warnings
    nếu trang không đáp ứng chính sách đầy đủ:
        dừng hoặc chuyển sang xử lý dữ liệu chưa đủ

    lưu record theo khóa ổn định, chống xử lý trùng
    chỉ khi lưu trang thành công:
        lưu checkpoint tương ứng với trang đã commit

    next_cursor = adapter đọc cursor tiếp
    nếu không còn next_cursor theo contract:
        đánh dấu hoàn tất lượt quét
        kết thúc

    nếu next_cursor lặp hoặc không tiến triển:
        báo lỗi phân trang, giữ checkpoint đã commit

    thêm next_cursor vào seen_cursors
    cursor = next_cursor
```

Đây là thuật toán do bài học đề xuất, không phải implementation của Datadog SDK.

Thứ tự lưu rất quan trọng. Nếu checkpoint tiến lên trước khi record được lưu bền vững, job có thể bỏ mất trang khi khởi động lại. Nếu record được lưu nhưng checkpoint chưa lưu, job có thể đọc lại trang; đầu ra cần chịu được việc lặp đó.

Trong hệ thống thật, có thể dùng transaction để commit record cùng checkpoint nếu kho dữ liệu hỗ trợ. Nếu không, thiết kế việc ghi lại cùng record không tạo tác động trùng không mong muốn.

Checkpoint nên gắn với:

| Trường | Mục đích |
| --- | --- |
| Job và query fingerprint | Không dùng cursor của query khác |
| Site và danh tính/phạm vi liên quan | Tránh resume sang tập dữ liệu khác |
| Cửa sổ, sort, page size | Giữ contract của lượt đọc |
| Cursor tiếp sau trang đã commit | Biết vị trí tiếp tục |
| Số record và số trang đã lưu | Phục vụ đối chiếu |
| Thời điểm và phiên bản adapter | Chẩn đoán sau thay đổi |
| Trạng thái | Còn dở, hoàn tất hoặc cần điều tra |

Không coi cursor là credential, nhưng cũng không cần phát tán toàn bộ cursor trong kênh công khai. Nó có thể chứa hoặc tham chiếu ngữ cảnh truy vấn; log theo quy định dữ liệu của tổ chức.

## 6. HTTP thành công chưa chắc dữ liệu đầy đủ

Logs search response có `meta.status` như `done` hoặc `timeout`, cùng `meta.warnings`; warnings có thể đi kèm partial results. Có `request_id` để đối chiếu request. [Logs response model](https://docs.datadoghq.com/api/latest/logs/search-logs-post/)

Thiết kế một chính sách rõ:

| Tình huống | Cách xử lý minh họa |
| --- | --- |
| HTTP thành công, schema đúng, không có cảnh báo ảnh hưởng đầy đủ | Tiếp tục đọc và commit theo contract |
| HTTP thành công nhưng status timeout | Không tự đánh dấu đầy đủ |
| Có warning về index hoặc nguồn | Ghi phạm vi thiếu, không coi mọi nguồn đã được đọc |
| Body sai schema hoặc không parse được | Lỗi protocol/contract, không tiến checkpoint |
| Trang rỗng có cursor tiếp | Kiểm tra contract và tiến triển; không suy kết thúc chỉ từ số record |
| Cursor lặp | Dừng để tránh vòng lặp và tải vô hạn |

Nếu job dùng dữ liệu để đối soát, dữ liệu chưa đủ có thể cần làm job thất bại có kiểm soát. Nếu dùng báo cáo tham khảo, có thể xuất kết quả kèm nhãn giới hạn. Quyết định này thuộc yêu cầu công việc, không chỉ thuộc HTTP client.

Chia cửa sổ thời gian nhỏ hơn có thể giúp một số truy vấn, nhưng phải giữ quy tắc biên. Đừng giả định mọi endpoint dùng khoảng `[from, to)`; xem semantics và chống trùng theo ID khi đọc các cửa sổ liền nhau hoặc chồng lấn.

Không đọc lại toàn bộ cửa sổ liên tục chỉ để tìm sự chắc chắn. Cần có giới hạn lần thử, mốc kết thúc và cách báo phần dữ liệu còn thiếu.

## 7. Đọc rate-limit headers và điều tiết request

Datadog trả HTTP 429 khi vượt giới hạn áp dụng. Các endpoint có thể dùng bucket riêng hoặc chung; không có một ngưỡng request duy nhất cho mọi API. Các headers cần nhận diện: [Rate Limits](https://docs.datadoghq.com/api/latest/rate-limits/)

| Header | Ý nghĩa |
| --- | --- |
| `X-RateLimit-Limit` | Số request được phép trong kỳ |
| `X-RateLimit-Period` | Độ dài kỳ, tính bằng giây |
| `X-RateLimit-Remaining` | Số request còn lại trong kỳ |
| `X-RateLimit-Reset` | Số giây tới lần reset tiếp |
| `X-RateLimit-Name` | Tên giới hạn để đối chiếu |

Response giả lập:

```http
HTTP/1.1 429 Too Many Requests
X-RateLimit-Limit: 300
X-RateLimit-Period: 60
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 12
X-RateLimit-Name: lab-query-bucket
```

Trong ví dụ, Reset là số giây chờ tới reset, không phải Unix timestamp. Không cần đợi trọn 60 giây nếu contract và header cho biết còn 12 giây; cũng không được hiểu Period=60 thành 60 request mỗi giây.

Giả sử một bucket có 300 request trong 60 giây:

```text
Tốc độ trung bình tương đương = 300 / 60 = 5 request/giây
```

Đây là phép tính mô tả ví dụ. Nó không có nghĩa client được gửi 300 request đồng thời, hoặc 5 request/giây luôn tránh được 429 khi nhiều job cùng dùng bucket.

Thiết kế cần tính toàn bộ consumer: Terraform, job inventory, báo cáo và script của người dùng. Mỗi job tự giữ mức nhỏ vẫn có thể vượt giới hạn khi cộng lại.

Có thể dùng hàng đợi và bộ điều tiết dùng chung theo bucket đã nhận diện. Giảm tốc trước khi hết Remaining giúp tránh việc mọi worker cùng nhận 429 rồi cùng thức dậy.

## 8. Retry với backoff, jitter và deadline

Retry làm tăng tải lên hệ thống đang gặp lỗi. Backoff tăng khoảng cách giữa các lần thử; jitter phân tán thời điểm thử để các client không quay lại cùng lúc. Cần tránh retry ở nhiều lớp mà không biết tổng số lần. [Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)

Một công thức minh họa do bài học chọn:

```text
k = 0 cho lần retry đầu tiên
local_cap(k) = min(cap, base × 2^k)
local_wait(k) = random_uniform(0, local_cap(k))
wait = max(server_min_wait, local_wait(k))
```

Ví dụ `base=1 giây`, `cap=8 giây` cho các khoảng jitter lần lượt là 0–1, 0–2, 0–4, 0–8, 0–8 giây. Những con số này là tham số bài tập, không phải mặc định Datadog.

Nếu server yêu cầu tối thiểu 12 giây mà local cap là 8, vẫn cần tôn trọng 12 giây. Cap của phần backoff cục bộ không được dùng để rút ngắn yêu cầu chờ của server. Nếu không còn đủ deadline để đợi, kết thúc có kiểm soát.

Theo HTTP, `Retry-After` có thể là số giây hoặc HTTP-date. Không giả định mọi Datadog endpoint đều trả header này; dùng khi hiện diện và phù hợp contract. [RFC 9110: Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3)

Nguyên tắc xử lý thời gian:

| Loại thời gian | Cách dùng |
| --- | --- |
| Per-attempt timeout | Giới hạn một lần gọi |
| Job deadline | Giới hạn toàn công việc, gồm chờ và retry |
| Server wait | Hướng dẫn chờ từ response |
| Retry budget | Số lần hoặc lượng request cho phép thử lại |
| Clock cho deadline | Dùng đồng hồ đơn điệu trong implementation |
| HTTP-date | Parse theo chuẩn và đổi thành thời gian chờ phù hợp |

Kiểm tra header thiếu, sai định dạng, giá trị âm hoặc quá lớn. Không để một lỗi parse tạo vòng lặp retry tức thì. Nếu server wait lớn hơn budget, báo trạng thái có thể tiếp tục sau thay vì ngủ vô hạn.

## 9. Phân loại lỗi trước khi quyết định thử lại

| Tình huống | Hướng xử lý mặc định của thiết kế minh họa |
| --- | --- |
| 400 hoặc schema/query không hợp lệ | Sửa đầu vào; không lặp cùng request |
| 401 | Kiểm tra authentication và credential |
| 403 | Kiểm tra permission, scope và các điều kiện truy cập |
| 404 | Kiểm tra path, site, ID và trạng thái tài nguyên |
| 409 hoặc lỗi xung đột | Đọc contract và trạng thái; không tự coi mọi xung đột là tạm thời |
| 429 | Chờ theo thông tin hợp lệ, điều tiết và retry trong budget nếu thao tác phù hợp |
| 500/502/503/504 | Cân nhắc retry có giới hạn theo semantics thao tác |
| Mất kết nối hoặc timeout | Phân biệt đọc với ghi; thao tác ghi có thể đã xảy ra |
| HTTP 2xx nhưng dữ liệu chưa đủ | Xử lý tính đầy đủ, không đánh dấu hoàn tất chỉ từ mã HTTP |
| Response sai schema | Lỗi contract/protocol, giữ checkpoint an toàn |

Bảng là chính sách thiết kế cần điều chỉnh theo endpoint. Không phải mọi 4xx đều có cùng nguyên nhân, và không phải mọi 5xx đều an toàn để lặp thao tác ghi.

Với lỗi quyền, retry cùng credential không làm role hoặc scope tự thay đổi. Chỉ tiếp tục khi đã xác định và sửa điều kiện truy cập hoặc có quy tắc đồng bộ phù hợp.

Với response lỗi, lưu thông tin đủ chẩn đoán:

```text
operation_id
endpoint_family
method
attempt_number
http_status
error_class
request_id nếu có
elapsed_ms
retry_wait_ms
decision: retry / stop / reconcile / incomplete
```

Không ghi toàn bộ Authorization header, API/application key hoặc nội dung log nhạy cảm. Error body cũng có thể chứa ngữ cảnh dữ liệu; xử lý theo chính sách của tổ chức.

## 10. Retry thao tác ghi và kết quả chưa xác định

HTTP phân biệt semantics idempotent với thao tác không thể tự giả định lặp an toàn. RFC 9110 không khuyến nghị client tự retry một thao tác không idempotent nếu không biết semantics thực tế an toàn hoặc không biết request trước chưa được áp dụng. [RFC 9110: Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2)

So sánh:

| Thao tác | Khi timeout |
| --- | --- |
| Truy vấn logs chỉ đọc | Có thể đọc lại trong budget, rồi chống trùng đầu ra |
| Tạo monitor mới | Có thể server đã tạo nhưng response bị mất |
| Cập nhật một tài nguyên | Có thể đã áp dụng; cần đối chiếu trạng thái |
| Xóa tài nguyên | Kiểm tra semantics endpoint và trạng thái còn tồn tại |
| Gửi notification hoặc hành động bên ngoài | Có thể tạo tác động trùng nếu lặp |

Tình huống giả lập:

```text
T0: Client gửi yêu cầu tạo monitor.
T1: Server tạo MONITOR-LAB-42.
T2: Kết nối mất trước khi client nhận response.
T3: Client thấy timeout.
```

T3 không chứng minh monitor chưa được tạo. Gửi lại thao tác tạo có thể tạo thêm tài nguyên nếu endpoint không có cơ chế idempotency phù hợp.

Cách thiết kế:

1. Định nghĩa một operation ID của công việc để theo dõi.
2. Chỉ dùng idempotency key nếu endpoint thực sự hỗ trợ theo contract.
3. Giữ ID tài nguyên ngay khi nhận được.
4. Khi kết quả ghi chưa rõ, chuyển sang trạng thái cần đối chiếu.
5. Đọc trạng thái remote và xem dấu vết trước khi tạo lại.
6. Xác nhận có một tài nguyên đúng với công việc, không chỉ một response thành công.

Operation ID nội bộ không tự làm API idempotent. Gắn tên giống nhau cũng không chứng minh tài nguyên là duy nhất. Nếu cần nhận diện tài nguyên, phải chọn cách được endpoint và quy trình quản lý hỗ trợ.

Thuộc tính idempotent nói về tác động dự kiến khi lặp, không bảo đảm mọi response trả về giống nhau hoặc không có log/audit bổ sung.

## 11. Giới hạn retry ở một nơi có thể hiểu được

Một job có thể đi qua các lớp:

```text
CI runner → wrapper script → SDK/provider → HTTP transport → API
```

Nếu SDK thực hiện tối đa 4 lần gọi cho một request logic, wrapper chạy lại 3 lần, tổng có thể tới 12 lần gọi. Nếu wrapper chạy lại cả job nhiều trang, các trang đã thành công còn có thể bị đọc hoặc xử lý lại.

Trong thiết kế, cần ghi:

| Giới hạn | Ví dụ minh họa |
| --- | --- |
| Tổng attempts cho một trang | 4, tính cả lần đầu |
| Deadline một job | Một giá trị do yêu cầu công việc quyết định |
| Tổng request của job | Có trần, tính cả retry |
| Giới hạn trang | Dừng có checkpoint thay vì chạy vô hạn |
| Giới hạn record/bytes | Tránh tải tập dữ liệu lớn ngoài dự kiến |
| Concurrency | Điều tiết cùng các consumer khác |
| Trạng thái dừng | Hoàn tất, còn dở, lỗi cố định, kết quả ghi cần đối chiếu |

Phân biệt rõ `max_retries` với `max_attempts`. Trong quy ước bài học, 3 retry sau lần đầu tương đương tối đa 4 attempts; thư viện thực tế phải được đọc theo tài liệu của nó.

Không lấy “đã retry nhiều lần” làm điều kiện thành công. Khi hết budget, trả thông tin công việc đã hoàn tất đến đâu, checkpoint nào bền vững và có được phép resume hay không.

Một job đang bị 429 lặp lại cần được điều tiết hoặc lập lịch lại. Tăng retries có thể kéo dài thất bại và chiếm thêm quota của các công việc khác.

## 12. Terraform: provider retry, parallelism và apply thất bại

Datadog provider hiện có các tùy chọn như `http_client_retry_enabled`, `http_client_retry_max_retries`, `http_client_retry_jitter` và timeout cho retry. Tài liệu mô tả retry với 429 và 5xx; kiểm tra schema của phiên bản provider được dự án chọn. [Datadog provider](https://registry.terraform.io/providers/DataDog/datadog/latest/docs)

Ví dụ cấu hình minh họa, chưa phải bộ tham số phù hợp mọi dự án:

```hcl
provider "datadog" {
  api_url = var.datadog_api_url

  http_client_retry_enabled     = "true"
  http_client_retry_max_retries = 3
  http_client_retry_jitter      = 1
}
```

Credential cần được cấp bằng cơ chế được dự án quản lý. Không hard-code secret vào ví dụ hoặc tự thay schema theo suy đoán.

Terraform có `-parallelism` để giới hạn số thao tác đồng thời khi đi qua graph. Nó không phải bộ giới hạn request/giây của Datadog. `plan` còn đọc trạng thái remote để tính thay đổi nên cũng có thể tạo API traffic. [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan)

Ví dụ để thảo luận trong môi trường đã cấu hình:

```text
terraform plan -parallelism=2
```

Giá trị 2 chỉ minh họa cách giảm concurrency. Một resource có thể gọi nhiều API, và nhiều workspace có thể cùng tiêu thụ một bucket. Giảm parallelism cần được đánh giá cùng thời gian chạy và tổng tải.

Khi apply lỗi, Terraform ghi nhận các thay đổi đã xảy ra vào state và không tự rollback một apply hoàn tất một phần. [Errors during an apply operation](https://developer.hashicorp.com/terraform/cli/commands/apply#errors-during-an-apply-operation)

Trình tự xử lý:

1. Giữ log và xác định lỗi ở request/resource nào.
2. Đối chiếu state cùng tài nguyên remote, nhất là thao tác tạo bị mất response.
3. Sửa nguyên nhân như quota, quyền, cấu hình hoặc nguồn dữ liệu.
4. Tạo lại plan và đọc các thay đổi còn lại.
5. Tiếp tục theo quy trình áp dụng của dự án.

Không dùng vòng lặp vô hạn chạy lại apply. Không xóa state hoặc bỏ lock chỉ để làm lệnh tiếp tục; chúng là cơ chế khác với xử lý 429. Một plan hoặc state có thể chứa dữ liệu nhạy cảm và cần được quản lý như artifact của công việc.

## 13. Quan sát chính automation đang gọi API

Một client gọi API cũng là một thành phần cần quan sát. Khi chỉ thấy “job failed”, người trực khó biết lỗi do quyền, quota, dữ liệu chưa đủ hay thao tác ghi chưa xác định.

Các số đo tự đề xuất:

| Số đo | Mục đích |
| --- | --- |
| Request attempts | Biết tải thực, gồm retry |
| Logical operations | Phân biệt công việc với số lần gọi |
| 429 count và wait time | Theo dõi áp lực quota |
| Latency mỗi attempt | Phát hiện chậm ở một endpoint |
| Thời gian toàn job | Bao gồm chờ, phân trang và lưu dữ liệu |
| Pages committed | Biết tiến độ bền vững |
| Records read và records written | Phát hiện sai lệch đầu ra |
| Partial/warning count | Không che dữ liệu chưa đủ |
| Retry budget exhausted | Biết job dừng vì hết giới hạn |
| Cursor loop detected | Phát hiện client không tiến triển |
| Unknown write outcome | Buộc đối chiếu thao tác ghi |

Nếu tạo metric riêng, các tên là do nhóm thiết kế; không nhầm với metric có sẵn của Datadog. Chọn tag ổn định như endpoint family, operation và error class; tránh dùng cursor, request ID hoặc secret làm tag metric.

Datadog có API rate-limit visibility metrics trong namespace `datadog.apis.rate_limit.usage.*` cùng dashboard để xem tiêu thụ và request bị chặn theo phạm vi hỗ trợ. [API usage metrics](https://docs.datadoghq.com/api/latest/rate-limits/)

Log chẩn đoán tự soạn:

```json
{
  "job_id": "JOB-LAB-17",
  "operation": "logs_search",
  "page_number": 3,
  "attempt_number": 2,
  "http_status": 429,
  "error_class": "rate_limited",
  "wait_ms": 12000,
  "checkpoint_state": "previous_page_committed",
  "decision": "wait_within_deadline"
}
```

Không ghi body logs gốc chỉ để debug vòng retry. Với dữ liệu xuất, áp dụng quyền, retention và nơi lưu phù hợp như mọi nguồn telemetry khác.

Một cảnh báo hữu ích nên chỉ ra ảnh hưởng: “job chưa đọc hết cửa sổ 09:00–09:15” cụ thể hơn “có 429”. 429 đơn lẻ đã được phục hồi không có cùng tác động với job hết deadline và thiếu dữ liệu.

## 14. Tình huống giả lập: đọc logs qua nhiều trang khi quota thay đổi

Giả sử job có cửa sổ và query ở mục 4. Các sự kiện sau được dựng cho bài:

| Bước | Quan sát |
| --- | --- |
| 1 | Trang đầu trả thành công, được lưu và checkpoint đã commit |
| 2 | Trang tiếp trả 429 với Reset còn 12 giây |
| 3 | Job còn 40 giây deadline nên có thể chờ theo chính sách |
| 4 | Retry đọc lại cùng cursor, trang trả thành công |
| 5 | Record của trang đã lưu nhưng process dừng trước khi cập nhật checkpoint |
| 6 | Job khởi động lại từ checkpoint cũ và đọc lại trang |
| 7 | Kho đầu ra xử lý theo log ID nên không tạo bản ghi logic trùng |
| 8 | Trang sau trả HTTP 200 nhưng warning cho biết một nguồn thiếu |
| 9 | Job dừng với trạng thái dữ liệu chưa đầy đủ, giữ phần đã commit |

Cách đánh giá:

**Bước 2–4:** retry đúng trang, không đổi filter hoặc tự nhảy cursor. Thời gian chờ phải tính vào deadline.

**Bước 5–7:** checkpoint không thể loại bỏ mọi khả năng đọc lại. Cần đầu ra có hành vi ghi phù hợp khi cùng ID xuất hiện lần nữa.

**Bước 8–9:** HTTP 200 không đủ cho báo cáo đối soát yêu cầu đầy đủ. Giữ request ID và warning để điều tra, không báo toàn cửa sổ đã hoàn tất.

Biến thể về deadline:

```text
Server wait: 12 giây
Thời gian job còn lại: 9 giây

Quyết định:
Không rút server wait xuống 8 hoặc 9 giây để tiếp tục gọi.
Dừng có checkpoint và trạng thái còn dở theo chính sách.
```

Biến thể về thao tác ghi:

```text
Một request tạo dashboard timeout.
Không biết server đã tạo hay chưa.

Quyết định:
Chuyển sang đối chiếu tài nguyên/state.
Không dùng cơ chế retry truy vấn logs để tạo lại ngay.
```

Một hồ sơ hoàn tất tình huống cần ghi rõ kết quả đầu ra, phần cửa sổ đã commit, nguồn còn thiếu và bước tiếp theo. “Đã chạy đến trang 4” là tiến độ, không phải bằng chứng đủ dữ liệu.

## 15. Bộ ca kiểm tra thiết kế

Các ca sau dùng fake transport, response dựng sẵn và kho dữ liệu giả khi triển khai client. Bài học chỉ mô tả kỳ vọng, chưa chạy test trên API hoặc môi trường thật.

| Ca | Đầu vào giả | Kết quả mong đợi |
| --- | --- | --- |
| P1 | Một trang, không có cursor tiếp | Lưu một lần, hoàn tất nếu metadata đạt |
| P2 | Nhiều trang có cursor | Giữ filter/sort, đi đủ chuỗi |
| P3 | Trang ít record nhưng có cursor | Không kết thúc chỉ vì ít record |
| P4 | Cursor lặp | Dừng có lỗi, không vòng lặp vô hạn |
| P5 | Crash sau lưu record trước checkpoint | Resume không tạo tác động trùng |
| R1 | 429 rồi thành công | Chờ hợp lệ, thử lại cùng trang |
| R2 | Reset lớn hơn deadline còn lại | Dừng có kiểm soát, không gọi sớm |
| R3 | Header sai định dạng | Fallback hoặc lỗi theo chính sách, không tight loop |
| E1 | 400/403 | Không retry cùng request vô ích |
| E2 | 503 trên truy vấn đọc | Retry trong budget nếu policy cho phép |
| E3 | HTTP 200 kèm warning ảnh hưởng đầy đủ | Không tự báo hoàn tất |
| E4 | Body không parse được | Không tiến checkpoint |
| W1 | Timeout sau tạo tài nguyên | Đánh dấu cần đối chiếu |
| B1 | SDK và wrapper đều retry | Kiểm tra tổng attempts thực tế |
| T1 | Terraform apply lỗi sau một phần thay đổi | Đối chiếu state/remote và tạo plan mới |

Khi triển khai, inject đồng hồ, random và sleep vào phần retry để kiểm tra mà không phải đợi thời gian thật. Đếm số attempt ở transport thay vì chỉ đếm số lần gọi hàm cấp cao.

Các bất biến nên được kiểm tra:

```text
- Không tiến checkpoint trước khi trang được commit.
- Không vượt total request budget.
- Không ngủ ngắn hơn server minimum hợp lệ.
- Không bắt đầu attempt mới sau deadline.
- Không tự retry thao tác ghi chưa rõ kết quả.
- Không báo đầy đủ khi policy đánh dấu partial.
- Không ghi credential vào log lỗi.
```

Những phép kiểm tra này đánh giá hành vi của công việc khi lỗi xảy ra, không chỉ so rằng một công thức backoff trả ra một con số.

## 16. Thuật toán tham chiếu cho một client chỉ đọc

Pseudocode sau tổng hợp các phần. Đây là thiết kế minh họa, không phải code SDK và không phù hợp để dùng nguyên cho thao tác ghi.

```text
function run_read_job(contract, query, checkpoint, budgets):
    verify checkpoint belongs to query and contract
    cursor = checkpoint.next_cursor
    committed_pages = checkpoint.committed_pages
    seen_cursors = checkpoint.cursor_history_if_available

    while true:
        ensure job deadline and page/request budgets remain

        request = contract.build_page(query, cursor)
        response = read_with_retry(request, contract, budgets)

        page = contract.parse_and_validate(response)
        if page.completeness_not_acceptable:
            return INCOMPLETE with checkpoint and safe diagnostics

        output.commit_idempotently(page.records)
        checkpoint = persist_next_position_after_commit(page)

        committed_pages += 1
        next_cursor = contract.next_cursor(page)

        if contract.pagination_finished(page, next_cursor):
            return COMPLETE with counts and scope

        if next_cursor does not advance or is in seen_cursors:
            return PAGINATION_ERROR with checkpoint

        seen_cursors.add(next_cursor)
        cursor = next_cursor
```

Phần retry của truy vấn đọc:

```text
function read_with_retry(request, contract, budgets):
    for attempt in 1..max_attempts:
        ensure total deadline and total request budget remain
        timeout = min(per_attempt_timeout, remaining_deadline)

        outcome = send request with timeout
        count this transport attempt

        if outcome is acceptable HTTP response:
            return outcome
            # metadata completeness được kiểm tra ở lớp page

        decision = contract.classify(outcome)

        if decision is permanent or protocol_error:
            raise classified failure

        if decision is not retryable_for_read:
            raise classified failure

        if attempt is last or retry budget exhausted:
            raise retry_exhausted

        server_wait = parse applicable valid wait hints
        local_wait = jittered_backoff(attempt)
        wait = max(server_wait, local_wait)

        if wait leaves no time for another allowed attempt:
            raise deadline_exhausted

        wait without exceeding job cancellation/deadline policy
```

Các chi tiết còn phải được implementation chốt:

| Chi tiết | Vì sao không bỏ qua |
| --- | --- |
| Cancellation | Người vận hành có thể cần dừng job |
| Commit failure | Không tiến checkpoint khi kho đầu ra lỗi |
| Cursor hết hiệu lực | Cần cách resume theo contract, không tự chế token |
| Late arrival | Lượt quét cố định không tự chứng minh mọi log đã đến |
| Dữ liệu trùng | Đọc lại trang hoặc cửa sổ có thể lặp record |
| Quyền thay đổi | Tập dữ liệu nhìn thấy có thể thay đổi giữa các lượt |
| Diagnostics | Không được đưa secret và dữ liệu gốc vào lỗi |
| Schema mới | Adapter cần phát hiện contract thay đổi |
| Giới hạn bộ nhớ | Không giữ toàn bộ tập log nếu mục tiêu có thể stream |

Nếu yêu cầu phải bảo đảm một ảnh dữ liệu bất biến hoặc đầy đủ tại một thời điểm, cần xác nhận API có khả năng đó. Không tự gọi một cursor loop là cơ chế snapshot.

## 17. Bài thực hành và bàn giao khi job dừng

### Bài tập A: Phân trang

Dựng ba response giả: trang có cursor, trang ít record vẫn có cursor và trang cuối không còn cursor. Viết thứ tự request và thời điểm commit checkpoint. Thêm một response cursor lặp rồi nêu cách dừng.

### Bài tập B: Tính chờ

Giả sử local jitter tạo ra 3 giây, Reset hợp lệ là 12 giây:

- Nếu deadline còn 40 giây, nêu thời gian chờ tối thiểu.
- Nếu deadline còn 9 giây, nêu trạng thái dừng.
- Nếu header không parse được, mô tả policy fallback có giới hạn.

Không dùng cap 8 giây của local backoff để cắt server wait 12 giây.

### Bài tập C: Retry và ghi trùng

Phân tích một timeout sau thao tác tạo monitor. Nêu dữ liệu cần giữ để đối chiếu, cách nhận diện tài nguyên remote và điều kiện mới được thử lại. Giải thích vì sao operation ID nội bộ chưa đủ làm endpoint idempotent.

### Bài tập D: Terraform

Một apply thất bại sau khi hai tài nguyên được cập nhật và một request bị 429. Viết kế hoạch gồm kiểm tra retry của provider, tổng consumer cùng bucket, state/remote, parallelism và plan mới. Không đề xuất xóa state hoặc lặp apply vô hạn.

### Mẫu bàn giao

```text
JOB
Mục tiêu, endpoint, site, danh tính thực thi

PHẠM VI
Query, cửa sổ tuyệt đối, sort, page size

BUDGET
Deadline, attempts, total requests, pages, concurrency

TIẾN ĐỘ BỀN VỮNG
Checkpoint, số trang/record đã commit

LỖI
HTTP/error class, request ID, warning, server wait

QUYẾT ĐỊNH
Hoàn tất / còn dở / lỗi cố định / ghi cần đối chiếu

DỮ LIỆU VÀ TÀI NGUYÊN
Nguồn có thể thiếu, output đã tạo, tài nguyên remote liên quan

BƯỚC TIẾP
Resume, sửa quyền/query, đối chiếu ghi, điều tiết hoặc plan lại

NGƯỜI PHỤ TRÁCH
Chủ job và người xử lý phần còn lại
```

Một người tiếp nhận cần biết job đã làm xong phần nào và việc tiếp tục có thể tạo trùng dữ liệu hoặc tài nguyên hay không.

## 18. Tài liệu đối chiếu

Các nguồn chính thức để kiểm tra contract và hành vi:

- [Datadog Rate Limits](https://docs.datadoghq.com/api/latest/rate-limits/): headers, bucket và visibility.
- [Search logs (POST)](https://docs.datadoghq.com/api/latest/logs/search-logs-post/): request, metadata và lỗi.
- [Collect multiple logs with Pagination](https://docs.datadoghq.com/logs/guide/collect-multiple-logs-with-pagination/): cursor và luồng đọc logs.
- [Metrics inventory API](https://docs.datadoghq.com/api/latest/metrics/list-all-metrics-with-volumes-and-query-activity/): ví dụ contract pagination khác.
- [Datadog Terraform provider](https://registry.terraform.io/providers/DataDog/datadog/latest/docs): retry settings theo phiên bản.
- [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan): đọc remote state và parallelism.
- [Terraform apply](https://developer.hashicorp.com/terraform/cli/commands/apply): xử lý lỗi và thay đổi một phần.
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): semantics retry, idempotency và Retry-After.
- [AWS: Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/): thiết kế retry và tránh khuếch đại tải.

Lưu contract, checkpoint, budget và bằng chứng kết quả của công việc. Chỉ đánh dấu hoàn tất khi đã xác nhận phạm vi dữ liệu hoặc trạng thái tài nguyên cần đạt; khi chưa đủ, trả trạng thái rõ ràng để có thể tiếp tục an toàn.
