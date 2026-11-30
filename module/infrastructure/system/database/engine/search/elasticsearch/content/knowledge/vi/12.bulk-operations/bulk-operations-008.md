# Slicing, throttling và theo dõi tác vụ chạy bất đồng bộ

**Chương:** Thao tác hàng loạt  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Chia nhỏ tác vụ xử lý nhiều document thành các slice song song; giới hạn tốc độ bằng `requests_per_second`; khởi chạy reindex/update-by-query/delete-by-query bất đồng bộ; theo dõi, điều chỉnh tốc độ, hủy và đối soát task qua Tasks API. Nội dung phục vụ các hệ thống tìm kiếm Elasticsearch có ingest lớn, mapping/analyzer, Query DSL và tích hợp Java/Spring Data Elasticsearch.

## 1. Bài toán: chạy tác vụ lớn mà không làm cluster quá tải

Một nền tảng thương mại điện tử có hàng chục triệu document sản phẩm. Đội phát triển cần chuyển dữ liệu từ `products-v1` sang `products-v2` để đổi mapping, chuẩn hóa analyzer và bổ sung field phục vụ aggregation. Một tác vụ reindex duy nhất có thể kéo dài hàng giờ. Nếu gửi quá nhanh, nó tranh CPU, I/O, heap, network và tài nguyên shard với traffic tìm kiếm của người dùng.

Một nhóm khác cần cập nhật trạng thái cho hàng triệu document cũ theo Query DSL, hoặc xóa những document hết hạn. Các công việc này có thể mất nhiều thời gian, không phù hợp với một request HTTP mà ứng dụng giữ kết nối chờ đến khi hoàn tất.

Elasticsearch cung cấp ba nhóm cơ chế hỗ trợ:

1. **Slicing:** chia công việc thành các phần độc lập để xử lý song song.
2. **Throttling:** giới hạn tốc độ xử lý theo nhịp batch để giảm áp lực lên cluster.
3. **Asynchronous task execution:** trả task ID ngay, sau đó theo dõi tiến độ, thay đổi tốc độ hoặc yêu cầu hủy qua Tasks API.

Ba cơ chế giải quyết các vấn đề khác nhau. Slicing tăng khả năng song song; throttling kiểm soát tốc độ; Tasks API quản lý vòng đời quan sát và điều khiển công việc. Chúng không biến một tác vụ hàng loạt thành transaction nguyên tử, không tự rollback và không bảo đảm tác vụ chạy đúng một lần.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Chọn giữa `_reindex`, `_update_by_query` và `_delete_by_query` theo mục tiêu dữ liệu.
- Giải thích slicing tự động và slicing với số slice chỉ định.
- Chọn batch size, số slice và tốc độ ban đầu theo tải cluster.
- Dùng `requests_per_second` để throttling và `_rethrottle` để thay đổi tốc độ khi task đang chạy.
- Khởi chạy công việc bằng `wait_for_completion=false`, lưu task ID và theo dõi tiến độ.
- Đọc thống kê task, nhận diện conflict, retry, failure và phần công việc đã hoàn tất.
- Hủy tác vụ an toàn, hiểu rõ việc hủy không hoàn tác những batch đã ghi.
- Xây quy trình giám sát và điều phối task trong Java/Spring mà không biến Tasks API thành hàng đợi bền vững.

## 2. Phân biệt ba API xử lý hàng loạt

| API | Mục đích | Đọc dữ liệu từ | Ghi dữ liệu vào | Tình huống |
|---|---|---|---|---|
| `POST /_reindex` | Sao chép document sang index đích, có thể transform qua script | Index/alias/source được chỉ định | Index đích | Đổi mapping/analyzer, di chuyển dữ liệu, tạo index phiên bản mới |
| `POST /{index}/_update_by_query` | Tìm document khớp query rồi cập nhật từng document | Index chỉ định | Cùng index | Bổ sung field, sửa trạng thái, chuẩn hóa dữ liệu có chọn lọc |
| `POST /{index}/_delete_by_query` | Tìm document khớp query rồi xóa | Index chỉ định | Xóa document khỏi index | Dọn dữ liệu hết hạn hoặc loại bỏ nhóm document theo điều kiện |

Các API này có thể dùng slicing, throttling và chạy bất đồng bộ. Tuy nhiên, ngữ nghĩa của thao tác khác nhau:

- Reindex **không xóa dữ liệu nguồn**; nó ghi bản sao vào index đích. Nếu index đích đã có document cùng `_id`, chính sách ghi có thể thay thế nội dung tương ứng.
- Update-by-query có thể gặp version conflict khi document bị thay đổi trong lúc tác vụ chạy.
- Delete-by-query có thể bỏ sót document gặp conflict nếu chọn `conflicts=proceed`; cần xem thống kê và chạy đối soát nếu yêu cầu nghiệp vụ đòi hỏi đầy đủ.

**Không API nào cung cấp một transaction duy nhất bao trùm mọi document của toàn index.** Một số batch có thể đã ghi xong trước khi batch khác thất bại hoặc task bị hủy.

## 3. Slicing: chia một tác vụ thành nhiều phần

### 3.1. Ý tưởng

Thông thường, tác vụ by-query/reindex đọc document theo từng batch. Với slicing, Elasticsearch phân chia tập document nguồn thành nhiều phần độc lập. Mỗi slice xử lý một tập con, cho phép nhiều phần chạy song song.

~~~mermaid
flowchart TD
    A["Tập document nguồn"] --> B["Slicing"]
    B --> S0["Slice 0"]
    B --> S1["Slice 1"]
    B --> S2["Slice 2"]
    B --> S3["Slice 3"]
    S0 --> W["Worker / child task"]
    S1 --> W1["Worker / child task"]
    S2 --> W2["Worker / child task"]
    S3 --> W3["Worker / child task"]
    W --> T["Index đích / cập nhật / xóa"]
    W1 --> T
    W2 --> T
    W3 --> T
~~~

Mỗi slice xử lý một phần của tập document. Với task được chạy theo cơ chế parent/child, tác vụ cha điều phối các slice con và có thể tổng hợp tiến độ. Mỗi slice vẫn sử dụng tài nguyên tìm kiếm và ghi trên cluster.

### 3.2. Chọn số slice

Có thể dùng:

- `slices=auto`: Elasticsearch chọn số slice dựa trên shard nguồn và các đặc tính của tác vụ.
- `slices=N`: chỉ định số slice cụ thể để kiểm soát mức song song.

Ví dụ:

~~~http
POST /_reindex?slices=auto
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

Hoặc:

~~~http
POST /_reindex?slices=4
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

Với Update-by-query và Delete-by-query, cách dùng tương tự:

~~~http
POST /products/_update_by_query?slices=auto
{
  "query": {
    "term": {
      "status": "legacy"
    }
  },
  "script": {
    "source": "ctx._source.status = 'archived'",
    "lang": "painless"
  }
}
~~~

~~~http
POST /products/_delete_by_query?slices=4
{
  "query": {
    "range": {
      "expires_at": {
        "lt": "2025-01-01T00:00:00Z"
      }
    }
  }
}
~~~

Ngày trong ví dụ Delete-by-query chỉ minh họa cú pháp điều kiện; trước khi chạy trên dữ liệu thật, phải xác nhận timezone, chính sách retention và tập document dự kiến bị xóa.

### 3.3. Slicing có làm nhanh hơn theo tỷ lệ không?

Không. Tăng số slice chỉ làm tăng khả năng song song, không tự tạo thêm CPU, disk throughput hay khả năng ghi của cluster.

| Số slice | Tác động có thể gặp | Rủi ro |
|---|---|---|
| 1 | Một luồng xử lý chính, ít overhead | Không tận dụng được nhiều tài nguyên song song |
| Vừa phải | Có thể tăng throughput nếu cluster còn dư tài nguyên | Tranh chấp search/write và merge |
| Quá lớn | Nhiều child task và request đồng thời | Tăng context, heap, queue, network, rejections; có thể chậm hơn |

Các nguyên tắc:

- Bắt đầu với `slices=auto` hoặc một số nhỏ, đo thực tế rồi mới điều chỉnh.
- Số shard nguồn, kích thước shard, phân bố document và routing ảnh hưởng đến hiệu quả slicing.
- Số slice lớn hơn số shard nguồn không mặc nhiên giúp tăng tốc; có thể tạo thêm overhead mà không có thêm dữ liệu để đọc song song hiệu quả.
- Số slice và số worker không nên được xem là một cấu hình độc lập với giới hạn concurrency toàn cluster.
- Khi nguồn là alias trỏ nhiều index hoặc có routing đặc biệt, cần kiểm tra hành vi trên môi trường staging; không suy ra hiệu quả chỉ từ tổng shard.

### 3.4. Slicing không chia nhỏ một document

Slice phân chia **tập document**, không cắt một document lớn thành nhiều phần để index. Một document có `_source` rất lớn vẫn phải được xử lý theo giới hạn bộ nhớ và mapping của thao tác tương ứng.

Nếu một số document có kích thước bất thường, tăng số slice không nhất thiết giải quyết được nút thắt. Cần phân tích kích thước source, số nested document, pipeline ingest và mapping.

## 4. Batch size và mối quan hệ với slicing

Các tác vụ reindex/by-query xử lý dữ liệu theo batch. Batch size quyết định số document được lấy/xử lý trong một đợt. Với Reindex API, có thể cấu hình `source.size`; các API by-query cũng có tham số/cơ chế batch phù hợp theo API và phiên bản.

Ví dụ:

~~~http
POST /_reindex?slices=2
{
  "source": {
    "index": "products-v1",
    "size": 500
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

Ở đây mỗi slice có thể xử lý theo batch size đã cấu hình; tổng số document đang được xử lý đồng thời có thể lớn hơn một batch đơn lẻ vì nhiều slice chạy song song.

### Batch nhỏ và batch lớn

| Lựa chọn | Ưu điểm | Nhược điểm |
|---|---|---|
| Batch nhỏ | Bộ nhớ cho mỗi batch thấp hơn, phản ứng nhanh hơn khi cần dừng/điều chỉnh | Nhiều vòng request/scroll, overhead lớn |
| Batch lớn | Giảm số vòng lấy dữ liệu, có thể tăng throughput | Tăng bộ nhớ, thời gian xử lý từng batch và độ trễ phản hồi; lỗi một batch có thể tốn công hơn |

Không có con số batch size tối ưu chung. Hãy đo với kích thước document, mapping, pipeline, số slice và năng lực cluster thực tế.

### Kết hợp batch size với throttling

Throttling của các API by-query/reindex thường điều tiết theo batch bằng cách chờ giữa các batch. Do đó batch size ảnh hưởng trực tiếp đến thời gian chờ cần thêm để đạt tốc độ mục tiêu.

Nếu batch quá lớn:

- Một batch có thể chiếm tài nguyên lâu trước khi task có cơ hội phản ứng với điều chỉnh.
- Một lần retry hoặc lỗi batch có thể gây chi phí cao.
- Tốc độ thực tế dao động mạnh theo kích thước document và thời gian ghi.

Nếu batch quá nhỏ:

- Request overhead tăng.
- Throttling có thể tạo nhiều khoảng chờ ngắn.
- Throughput có thể thấp dù cluster còn khả năng xử lý.

Hãy điều chỉnh batch size và tốc độ cùng nhau bằng thử nghiệm có kiểm soát.

## 5. Throttling bằng `requests_per_second`

### 5.1. Giới hạn tốc độ để bảo vệ workload

Các API reindex, update-by-query và delete-by-query hỗ trợ tham số `requests_per_second` để điều tiết công việc.

- `requests_per_second=-1`: không giới hạn bởi cơ chế throttling này.
- Giá trị dương: đặt tốc độ mục tiêu theo hợp đồng API.
- Tốc độ thực tế phụ thuộc batch size, kích thước document, thời gian ghi, độ trễ shard và các yếu tố khác.

Tên tham số là `requests_per_second`, nhưng cơ chế throttling trong các tác vụ by-query/reindex thường **chờ giữa các batch** dựa trên kích thước batch và tốc độ mục tiêu. Không hiểu nó như bộ giới hạn cứng cho từng HTTP request của người dùng hay bảo đảm một số document/giây chính xác trong mọi thời điểm.

Ví dụ khởi chạy reindex với giới hạn:

~~~http
POST /_reindex?requests_per_second=200
{
  "source": {
    "index": "products-v1",
    "size": 500
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

Với batch size 500 và tốc độ mục tiêu 200, thời gian xử lý batch và thời gian chờ sẽ được điều tiết theo cơ chế của API. Đây là giá trị cấu hình minh họa, không phải khuyến nghị cho mọi cluster.

### 5.2. Throttling không thay thế backpressure

Throttling giúp giảm tốc độ của tác vụ cụ thể. Nó không thay thế:

- Giới hạn số tác vụ bulk/reindex chạy đồng thời.
- Giới hạn concurrency của indexing worker và ứng dụng.
- Giám sát write thread pool, search thread pool và rejected requests.
- Kiểm soát disk watermark, heap, CPU, network và merge.
- Retry budget và backoff cho những request lỗi.

Một tác vụ bị giới hạn tốc độ vẫn có thể quá nặng nếu có nhiều slice hoặc document lớn. Ngược lại, cluster có thể dư tài nguyên nhưng task vẫn chạy chậm nếu tốc độ mục tiêu đặt quá thấp.

### 5.3. Điều chỉnh tốc độ khi task đang chạy: `_rethrottle`

Có thể thay đổi tốc độ của một tác vụ đang chạy mà không phải khởi động lại từ đầu.

Với Reindex:

~~~http
POST /_reindex/<task_id>/_rethrottle?requests_per_second=500
~~~

Với Update-by-query:

~~~http
POST /_update_by_query/<task_id>/_rethrottle?requests_per_second=100
~~~

Với Delete-by-query:

~~~http
POST /_delete_by_query/<task_id>/_rethrottle?requests_per_second=50
~~~

`<task_id>` là placeholder, thay bằng ID nhận được từ response khi khởi chạy bất đồng bộ. Với task có slicing, thao tác rethrottle qua task cha được dùng để điều chỉnh các slice con theo cơ chế hỗ trợ của API.

**Tăng tốc và giảm tốc có thể có độ trễ khác nhau:**

- Tăng tốc có thể được áp dụng nhanh.
- Giảm tốc thường đợi batch đang xử lý hoàn thành trước khi áp dụng thời gian chờ mới, nhằm tránh làm hỏng nhịp scroll đang diễn ra.

Vì thế sau khi rethrottle, đừng kỳ vọng tốc độ quan sát thay đổi tức thời ở đúng mili giây. Theo dõi task status và metric thực tế.

### 5.4. Chọn tốc độ ban đầu

Một cách tiếp cận an toàn:

1. Đo baseline search latency và indexing throughput khi không có tác vụ nền.
2. Chạy một tác vụ thử với ít slice và tốc độ thấp.
3. Tăng tốc theo từng bước nhỏ khi p95/p99, CPU, heap, disk và thread pool vẫn ổn.
4. Giảm tốc hoặc tạm dừng khi search latency/rejections vượt ngưỡng vận hành.
5. Ghi lại tốc độ, batch size, số slice và trạng thái cluster để lần sau có thể tái lập.

Không đặt `requests_per_second=-1` cho tác vụ rất lớn trên production chỉ vì muốn hoàn tất nhanh. Cần có cửa sổ bảo trì hoặc ngân sách tài nguyên được phê duyệt trong kế hoạch vận hành.

## 6. Chạy bất đồng bộ với `wait_for_completion=false`

### 6.1. Vì sao không nên giữ một HTTP request mở quá lâu?

Mặc định, các API by-query/reindex thường chờ tác vụ hoàn thành trước khi trả kết quả nếu không chọn chế độ bất đồng bộ. Với dữ liệu lớn, kết nối có thể bị gateway/client timeout trước khi tác vụ kết thúc.

Thêm `wait_for_completion=false` để Elasticsearch trả về task ID sau khi khởi chạy:

~~~http
POST /_reindex?wait_for_completion=false&slices=auto&requests_per_second=200
{
  "source": {
    "index": "products-v1",
    "size": 500
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

Response minh họa:

~~~json
{
  "task": "node-abc123:98765"
}
~~~

Task ID ở trên là ví dụ. Ứng dụng phải lưu chính xác chuỗi task ID được trả về. Task ID có cấu trúc định danh node và task; không tự dựng ID từ tên index.

### 6.2. Luồng điều phối

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Java Job Coordinator
    participant E as Elasticsearch
    participant DB as Job Metadata Store
    A->>E: POST _reindex?wait_for_completion=false
    E-->>A: task ID
    A->>DB: Lưu task ID + job ID + cấu hình
    loop Theo dõi định kỳ
      A->>E: GET /_tasks/{task_id}
      E-->>A: running/status hoặc completed response
      A->>DB: Cập nhật tiến độ và trạng thái
    end
    A->>E: POST /_tasks/{task_id}/_cancel (nếu cần)
    E-->>A: Kết quả yêu cầu cancel
~~~

Đây là kiến trúc điều phối ứng dụng minh họa. Metadata store (database/job table) là phần do ứng dụng quản lý; Tasks API không thay thế một hệ thống workflow bền vững.

### 6.3. Task ID không phải ID nghiệp vụ

Không dùng task ID làm khóa duy nhất của đợt migration. Một job nghiệp vụ có thể khởi chạy nhiều task (ví dụ reindex, đối soát, chuyển alias). Nên lưu:

- `job_id`: ID do ứng dụng sinh.
- `task_id`: ID do Elasticsearch trả.
- Loại thao tác, source/destination index hoặc query đã được phê duyệt.
- Thời điểm bắt đầu, người khởi chạy, cấu hình slice/batch/throttle.
- Trạng thái quan sát gần nhất, tiến độ, lỗi, số lần điều chỉnh.
- Phiên bản ứng dụng và index template/mapping liên quan.

Task API phục vụ quản lý tiến trình Elasticsearch; không coi nó là message queue, transaction coordinator hoặc sổ cái nghiệp vụ.

## 7. Theo dõi tác vụ bằng Tasks API

### 7.1. Lấy trạng thái một task

~~~http
GET /_tasks/node-abc123:98765
~~~

Nếu task đang chạy, response có thể chứa:

- `completed: false`
- `task`: action, node, start time, running time và các thông tin liên quan.
- `status`: tiến độ riêng của tác vụ nếu action cung cấp.
- `description`: mô tả công việc, ví dụ index nguồn/đích hoặc query.

Khi task hoàn thành, API có thể trả kết quả hoàn tất và `completed: true`. Cấu trúc chi tiết phụ thuộc action và phiên bản Elasticsearch.

### 7.2. Liệt kê tác vụ đang chạy

~~~http
GET /_tasks?detailed=true&actions=*reindex
~~~

Với các tác vụ by-query:

~~~http
GET /_tasks?detailed=true&actions=*byquery
~~~

Có thể lọc theo node, parent task hoặc action theo khả năng Task API. Dùng `detailed=true` khi cần mô tả task để điều tra; không gọi polling quá dày trên cluster đông task.

### 7.3. Theo dõi parent và child task khi slicing

Khi task dùng slicing, Elasticsearch có thể tạo task cha và các task con tương ứng. Dùng parent task ID để xem các child:

~~~http
GET /_tasks?parent_task_id=node-abc123:98765&detailed=true
~~~

Task cha giúp quan sát công việc tổng thể; task con giúp xác định slice nào chậm hoặc thất bại. Khi điều tra, cần đối chiếu:

- Slice đã hoàn tất bao nhiêu phần?
- Child task nào đang chạy lâu?
- Có slice nào thất bại hoặc có conflict?
- Task cha đã hoàn tất hay đang đợi các child?

Không suy ra tổng tiến độ bằng cách đếm số child task đang tồn tại. Số slice là mức song song; khối lượng document mỗi slice có thể không đều.

### 7.4. Những trường tiến độ cần quan sát

Các response task của reindex/by-query có thể cung cấp các trường như:

| Trường | Ý nghĩa |
|---|---|
| `total` | Số document thuộc phạm vi tác vụ theo cách API thống kê |
| `created` | Số document được tạo ở đích trong reindex |
| `updated` | Số document được cập nhật |
| `deleted` | Số document đã xóa trong các tác vụ phù hợp |
| `batches` | Số batch đã xử lý |
| `version_conflicts` | Số xung đột phiên bản được ghi nhận |
| `noops` | Số document không cần thay đổi theo logic thao tác |
| `retries.bulk` | Số lần retry liên quan đến bulk/write |
| `retries.search` | Số lần retry liên quan đến search/scroll |
| `throttled_millis` | Thời gian bị throttling tích lũy |
| `requests_per_second` | Tốc độ mục tiêu đang cấu hình |
| `throttled_until_millis` | Thông tin thời điểm/thời lượng chờ throttling theo response |
| `failures` | Các lỗi mà tác vụ ghi nhận |

Không phải mọi trường đều xuất hiện trong mọi API hoặc mọi trạng thái. Hãy đọc response thật và schema tài liệu đúng phiên bản; không mặc định `created`, `updated`, `deleted` luôn có mặt cùng lúc.

### 7.5. Tiến độ không đồng nghĩa dữ liệu đích đã sẵn sàng

Task báo đã xử lý xong số document không có nghĩa index đích đã đủ điều kiện cutover. Trước khi chuyển alias, cần:

- Kiểm tra `failures`, conflict, lỗi từng batch và chính sách xử lý lỗi.
- Đối chiếu số lượng document nguồn/đích trong cùng phạm vi lọc.
- Kiểm tra mapping, analyzer, settings, alias và trạng thái shard.
- Kiểm thử các query quan trọng, relevance, aggregation và phân quyền.
- Đồng bộ các thay đổi phát sinh trong lúc reindex nếu nguồn vẫn đang ghi.

Task completed chỉ là một tín hiệu về vòng đời thực thi, không phải phê duyệt phát hành index mới.

## 8. Hủy tác vụ và ý nghĩa của cancellation

Yêu cầu hủy:

~~~http
POST /_tasks/node-abc123:98765/_cancel
~~~

Lệnh này yêu cầu Elasticsearch hủy task theo cơ chế hỗ trợ của action. Việc hủy là bất đồng bộ; response xác nhận yêu cầu hủy được gửi/ghi nhận, không nhất thiết có nghĩa mọi hoạt động con đã dừng ngay tức thì.

**Hủy task không rollback những batch đã hoàn thành.** Ví dụ:

- Reindex: document đã ghi vào index đích vẫn tồn tại.
- Update-by-query: những document đã được cập nhật vẫn giữ thay đổi.
- Delete-by-query: document đã xóa không tự xuất hiện lại.

Nếu task thất bại/hủy giữa chừng, cần quyết định:

1. Có thể tiếp tục bằng một task mới trên cùng index đích không?
2. Có thể xóa index đích lab rồi chạy lại từ đầu không?
3. Có cần xóa dữ liệu đích đã xử lý một phần và tái tạo?
4. Có cần đối soát nguồn/đích và ghi nhận các document thất bại?

Không xóa index đích đang được ứng dụng sử dụng để “rollback” một task mà chưa đánh giá ảnh hưởng. Với reindex đổi mapping, dùng index phiên bản riêng và alias thường giúp rollback dễ kiểm soát hơn.

### Cancel khác với timeout

| Sự kiện | Điều đã xảy ra | Hành động tiếp theo |
|---|---|---|
| Client hết timeout khi khởi chạy task | Không biết response chứa task ID có đến client hay không | Đối chiếu danh sách task theo action/description và job metadata trước khi khởi chạy lại |
| Client hết timeout khi polling | Chỉ mất một lần đọc trạng thái | Poll lại cùng task ID |
| Gửi yêu cầu cancel và mất response | Không biết cancel đã được ghi nhận chưa | Kiểm tra task hiện còn chạy không; không tạo task mới ngay |
| Task hoàn tất với failures | Công việc có kết quả một phần hoặc lỗi | Phân loại lỗi, đối soát và chạy tác vụ sửa chữa có mục tiêu |
| Task bị hủy | Các batch trước đó có thể đã ghi | Kiểm tra dữ liệu đích, tiếp tục hoặc làm sạch có kiểm soát |

## 9. Slicing, throttling và task có thể kết hợp ra sao?

Một lệnh reindex có thể đồng thời dùng cả ba:

~~~http
POST /_reindex?wait_for_completion=false&slices=auto&requests_per_second=300
{
  "source": {
    "index": "products-v1",
    "size": 500
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

Ý nghĩa:

- `wait_for_completion=false`: trả task ID để ứng dụng theo dõi bất đồng bộ.
- `slices=auto`: tự chia công việc thành các slice theo cơ chế của Elasticsearch.
- `requests_per_second=300`: đặt giới hạn tốc độ mục tiêu cho tác vụ.
- `source.size=500`: đặt batch size cho quá trình đọc.

Các tham số có tương tác với nhau. Tăng số slice có thể tăng số request/batch chạy đồng thời; giữ nguyên throttle tổng thể có thể khiến mỗi slice có nhịp chờ khác so với khi chỉ có một slice. Không nhân tốc độ mục tiêu lên theo số slice một cách tùy tiện.

~~~mermaid
flowchart TD
    A["Khởi chạy tác vụ lớn"] --> B["Chọn API và query"]
    B --> C["Chọn batch size"]
    C --> D["Chọn slices"]
    D --> E["Đặt requests_per_second"]
    E --> F["wait_for_completion=false"]
    F --> G["Lưu task ID"]
    G --> H["Poll Tasks API + metric cluster"]
    H --> I{"Tải cluster và tiến độ ổn?"}
    I -- "Quá tải" --> J["Giảm tốc bằng _rethrottle"]
    J --> H
    I -- "Có thể tăng" --> K["Tăng tốc có kiểm soát"]
    K --> H
    I -- "Đã đủ" --> L["Đối soát kết quả"]
    I -- "Cần dừng" --> M["Cancel và đánh giá dữ liệu đã ghi"]
~~~

## 10. Lab 1 — Reindex bất đồng bộ có slicing và throttling

**Môi trường:** Elasticsearch development/staging có quyền tạo index và quản lý task. Dùng Kibana Dev Tools hoặc REST client. Các index `bulk-slice-source-lab` và `bulk-slice-dest-lab` dành riêng cho lab.

### Bước 1 — Tạo nguồn và đích

~~~http
PUT /bulk-slice-source-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price_cents": { "type": "long" },
      "status": { "type": "keyword" }
    }
  }
}

PUT /bulk-slice-dest-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price_cents": { "type": "long" },
      "status": { "type": "keyword" },
      "migration_tag": { "type": "keyword" }
    }
  }
}
~~~

Đích có thêm `migration_tag` để minh họa transform bằng script ở bước sau. Một số shard/không replica chỉ là cấu hình lab, không phải mẫu production.

### Bước 2 — Nạp document nguồn

~~~http
POST /bulk-slice-source-lab/_bulk
{"index":{"_id":"P-001"}}
{"product_id":"P-001","title":"Elasticsearch for Java","category":"books","price_cents":250000,"status":"active"}
{"index":{"_id":"P-002"}}
{"product_id":"P-002","title":"Spring Data Search","category":"books","price_cents":310000,"status":"active"}
{"index":{"_id":"P-003"}}
{"product_id":"P-003","title":"Laptop Developer","category":"hardware","price_cents":25000000,"status":"active"}
{"index":{"_id":"P-004"}}
{"product_id":"P-004","title":"Database Fundamentals","category":"books","price_cents":180000,"status":"archived"}
~~~

Kiểm tra response Bulk có `errors=false` hoặc xem từng item thành công; sau đó:

~~~http
POST /bulk-slice-source-lab/_refresh
GET /bulk-slice-source-lab/_count
~~~

Kỳ vọng bốn document nếu toàn bộ item ghi thành công.

### Bước 3 — Khởi chạy reindex bất đồng bộ

~~~http
POST /_reindex?wait_for_completion=false&slices=2&requests_per_second=2
{
  "source": {
    "index": "bulk-slice-source-lab",
    "size": 2
  },
  "dest": {
    "index": "bulk-slice-dest-lab"
  },
  "script": {
    "source": "ctx._source.migration_tag = 'v2'",
    "lang": "painless"
  }
}
~~~

Response dự kiến có dạng:

~~~json
{
  "task": "<node_id>:<task_number>"
}
~~~

Ghi lại **task ID thực tế**. Vì bộ dữ liệu nhỏ, tác vụ có thể hoàn tất trước khi bạn kịp poll. Nếu muốn quan sát nhiều trạng thái, hãy tăng dữ liệu trong staging và chọn tốc độ thấp hơn, đồng thời tránh tạo tải quá mức.

### Bước 4 — Poll trạng thái task

~~~http
GET /_tasks/<node_id>:<task_number>
~~~

Thay placeholder bằng task ID thực tế. Poll lại sau một khoảng thời gian hợp lý; không gửi hàng chục request mỗi giây để đọc trạng thái một task.

Để xem các reindex task đang chạy:

~~~http
GET /_tasks?detailed=true&actions=*reindex
~~~

Để xem child task theo parent task ID:

~~~http
GET /_tasks?parent_task_id=<node_id>:<task_number>&detailed=true
~~~

Các placeholder phải được thay bằng ID thật. Nếu task đã hoàn thành, danh sách task đang chạy có thể không còn trả nó; dùng Get Task API với ID đã lưu để đọc kết quả nếu task result còn được quản lý theo cơ chế của phiên bản.

### Bước 5 — Đối chiếu index đích

~~~http
GET /bulk-slice-source-lab/_count
GET /bulk-slice-dest-lab/_count

GET /bulk-slice-dest-lab/_search
{
  "size": 10,
  "query": {
    "match_all": {}
  },
  "_source": [
    "product_id",
    "title",
    "migration_tag"
  ]
}
~~~

Nếu task hoàn tất và không có failure, kỳ vọng số document đích bằng số nguồn trong ví dụ, đồng thời mỗi document có `migration_tag: "v2"`. Với tác vụ thật, chỉ so tổng count là chưa đủ; cần đối chiếu ID, dữ liệu, mapping, query và lỗi theo batch.

### Bước 6 — Thử rethrottle khi task còn chạy

Nếu task vẫn chạy, thay ID thật:

~~~http
POST /_reindex/<node_id>:<task_number>/_rethrottle?requests_per_second=10
~~~

Quan sát status sau khi điều chỉnh. Nếu task đã hoàn tất, API rethrottle không còn mục tiêu đang chạy; không xem đó là lỗi dữ liệu.

### Bước 7 — Thử cancellation trên một task lab riêng

Để quan sát cancel, hãy tạo một tác vụ lab đủ lâu bằng dữ liệu lớn hơn và throttle thấp, sau đó gửi:

~~~http
POST /_tasks/<node_id>:<task_number>/_cancel
~~~

Kiểm tra trạng thái task và index đích. Một số document có thể đã được ghi trước khi cancellation hoàn tất; không mong đợi đích tự quay về rỗng.

### Bước 8 — Dọn index lab

~~~http
DELETE /bulk-slice-source-lab
DELETE /bulk-slice-dest-lab
~~~

Chỉ xóa hai index thử nghiệm đã tạo. Xác nhận tên và môi trường trước khi thực hiện; không chạy trên index nghiệp vụ.

## 11. Lab 2 — Update-by-query và Delete-by-query có throttle

Tác vụ by-query dùng cùng tư duy quản lý batch/slice/task nhưng thay đổi document nguồn.

### Bước 1 — Tạo dữ liệu trạng thái

~~~http
PUT /bulk-query-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "record_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "expires_at": { "type": "date" },
      "updated_by_job": { "type": "keyword" }
    }
  }
}

POST /bulk-query-lab/_bulk
{"index":{"_id":"R-001"}}
{"record_id":"R-001","status":"legacy","expires_at":"2026-01-01T00:00:00Z"}
{"index":{"_id":"R-002"}}
{"record_id":"R-002","status":"legacy","expires_at":"2027-01-01T00:00:00Z"}
{"index":{"_id":"R-003"}}
{"record_id":"R-003","status":"active","expires_at":"2027-06-01T00:00:00Z"}

POST /bulk-query-lab/_refresh
~~~

### Bước 2 — Update-by-query bất đồng bộ

~~~http
POST /bulk-query-lab/_update_by_query?wait_for_completion=false&slices=2&requests_per_second=2&conflicts=proceed
{
  "query": {
    "term": {
      "status": "legacy"
    }
  },
  "script": {
    "source": "ctx._source.status = 'archived'; ctx._source.updated_by_job = params.job",
    "lang": "painless",
    "params": {
      "job": "archive-2026-01"
    }
  }
}
~~~

Lưu task ID và theo dõi qua `GET /_tasks/{task_id}`. `conflicts=proceed` cho phép tác vụ tiếp tục khi gặp version conflict, nhưng các document bị conflict **không tự được đảm bảo cập nhật lại**. Kiểm tra trường `version_conflicts` và danh sách `failures`; nếu cần đầy đủ, chạy quy trình đối soát có kiểm soát.

### Bước 3 — Thay đổi tốc độ Update-by-query

~~~http
POST /_update_by_query/<task_id>/_rethrottle?requests_per_second=5
~~~

Thay `<task_id>` bằng task ID thực. Quan sát trạng thái sau khi thay đổi; giảm tốc có thể có hiệu lực sau batch hiện hành.

### Bước 4 — Delete-by-query có giới hạn

Chỉ chạy nếu dữ liệu trong lab có document hết hạn đúng với điều kiện:

~~~http
POST /bulk-query-lab/_delete_by_query?wait_for_completion=false&slices=2&requests_per_second=1&conflicts=proceed
{
  "query": {
    "range": {
      "expires_at": {
        "lt": "2026-06-01T00:00:00Z"
      }
    }
  }
}
~~~

Theo dõi task, kiểm tra `deleted`, `version_conflicts` và `failures`. Với ví dụ, R-001 có thể khớp điều kiện hết hạn; R-002/R-003 chưa đến hạn. Không chạy điều kiện ngày trên index thật nếu chưa xác minh múi giờ và chính sách retention.

### Bước 5 — Dọn lab

~~~http
DELETE /bulk-query-lab
~~~

Chỉ xóa index lab sau khi đã lưu lại kết quả cần học.

## 12. Theo dõi sức khỏe cluster khi task chạy

Tasks API cho biết tiến độ tác vụ; để biết task có đang làm ảnh hưởng workload hay không, cần quan sát cả cluster và ứng dụng.

| Nhóm | Chỉ số cần theo dõi | Dấu hiệu cảnh báo |
|---|---|---|
| Search | p50/p95/p99 latency, timeout, error rate | Người dùng tìm kiếm chậm hoặc lỗi tăng |
| Indexing | Ingest throughput, bulk latency, write rejections | Worker bị chậm, 429/rejection tăng |
| CPU | CPU theo node, load, task execution | Node thường xuyên bão hòa |
| Heap/GC | JVM heap, GC pause, allocation | Pause dài, áp lực bộ nhớ |
| Disk/I/O | Disk usage, disk watermarks, IOPS/latency | Merge/reindex thiếu I/O hoặc đĩa gần đầy |
| Thread pool | Search/write/bulk queue và rejected | Queue tích tụ, tác vụ bị từ chối |
| Shard | Cluster health, allocation, recovery | Shard chưa active, recovery kéo dài |
| Segment/merge | Segment count, merge time, throttling | Merge cạnh tranh với search/indexing |
| Task | Tổng task, child task, batches, failures, throttled time | Task đứng lâu, conflict/failure tăng |

Một tác vụ có `throttled_millis` tăng không nhất thiết đang lỗi; đó có thể là dấu hiệu throttling hoạt động đúng. Ngược lại, `throttled_millis=0` không chứng minh cluster đang khỏe; task có thể chậm do search, write, I/O hoặc rejections.

### 12.1. Polling có kiểm soát

Không poll Tasks API mỗi 100 ms trong production. Chọn chu kỳ phù hợp với thời gian tác vụ, độ nhạy của dashboard và chi phí request. Có thể dùng backoff cho polling:

- Task mới bắt đầu: poll sau vài giây.
- Task dài: tăng khoảng cách poll khi trạng thái ổn định.
- Gần deadline/cần điều khiển: giảm khoảng cách trong giới hạn hợp lý.
- Khi task hoàn tất: dừng polling và lưu kết quả.

Nếu có nhiều job, coordinator nên gom lịch polling để không tạo hàng loạt request giám sát đồng thời.

### 12.2. Phân biệt task chậm với task bị treo

Một task có số `batches` không đổi trong một khoảng ngắn chưa đủ kết luận bị treo. Có thể:

- Đang chờ throttling.
- Một batch lớn đang xử lý.
- Một shard chậm hoặc recovery.
- Search/scroll hoặc write đang retry.
- Task đang chờ child slice.

Đối chiếu task status, `throttled_until_millis`, retries, node metrics, thread pool và log trước khi can thiệp.

## 13. Thiết kế coordinator trong Java/Spring

Ứng dụng Java nên tách **khởi chạy tác vụ**, **theo dõi**, **điều chỉnh** và **nghiệm thu** thành các trách nhiệm riêng.

### 13.1. Mô hình dữ liệu job

Một bảng job có thể lưu:

| Field ứng dụng | Ý nghĩa |
|---|---|
| `job_id` | ID nghiệp vụ ổn định |
| `task_id` | ID trả từ Elasticsearch |
| `operation` | REINDEX / UPDATE_BY_QUERY / DELETE_BY_QUERY |
| `source`, `destination` | Index hoặc alias nguồn/đích |
| `slices`, `batch_size`, `requests_per_second` | Cấu hình lúc chạy và lần điều chỉnh gần nhất |
| `state` | SUBMITTED / RUNNING / COMPLETED / FAILED / CANCEL_REQUESTED / CANCELLED / UNKNOWN |
| `submitted_at`, `last_polled_at`, `completed_at` | Dấu thời gian |
| `progress_json` | Snapshot tiến độ và lỗi gần nhất |
| `owner`, `correlation_id` | Người/luồng khởi chạy và dấu vết tương quan |

Các trạng thái này là **mô hình ứng dụng đề xuất**, không phải enum do Elasticsearch định nghĩa. Đặc biệt `UNKNOWN` hữu ích khi request khởi chạy mất response trước khi ứng dụng nhận task ID.

### 13.2. Luồng xử lý đề xuất

~~~mermaid
stateDiagram-v2
    [*] --> SUBMITTING
    SUBMITTING --> RUNNING: Nhận task ID và lưu
    SUBMITTING --> UNKNOWN: Mất response / không rõ task đã tạo
    UNKNOWN --> RUNNING: Đối soát tìm thấy task
    UNKNOWN --> FAILED: Xác nhận không khởi chạy được
    RUNNING --> COMPLETED: Task hoàn tất, không có failure cần xử lý
    RUNNING --> FAILED: Task có lỗi cần dừng/quyết định sửa
    RUNNING --> CANCEL_REQUESTED: Người vận hành yêu cầu hủy
    CANCEL_REQUESTED --> CANCELLED: Xác nhận đã dừng
    CANCEL_REQUESTED --> COMPLETED: Task hoàn tất trước khi hủy
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

Khi trạng thái là UNKNOWN, không tự khởi chạy một tác vụ destructive mới. Hãy tìm task đang chạy theo action, node, description và thông tin job; nếu không thể xác định, cần đối soát index/dữ liệu trước khi quyết định.

### 13.3. Java pseudocode

~~~java
// PSEUDOCODE: minh họa điều phối, không phải API Java Client cố định cho mọi version.
JobId startReindex(ReindexCommand command) {
    JobId jobId = jobStore.createSubmitting(command);
    try {
        TaskSubmission response = elasticsearch.submitReindex(
            command.source(),
            command.destination(),
            command.slices(),
            command.batchSize(),
            command.requestsPerSecond(),
            false // wait_for_completion
        );
        jobStore.markRunning(jobId, response.taskId());
    } catch (ResponseLostException ex) {
        jobStore.markUnknown(jobId, ex.getMessage());
        scheduleTaskReconciliation(jobId);
    } catch (Exception ex) {
        jobStore.markFailed(jobId, ex.getMessage());
    }
    return jobId;
}

void pollJob(JobId jobId) {
    Job job = jobStore.get(jobId);
    if (job.taskId() == null) {
        reconcileByActionAndDescription(job);
        return;
    }
    TaskSnapshot snapshot = elasticsearch.getTask(job.taskId());
    jobStore.saveProgress(jobId, snapshot);
    if (snapshot.isCompleted()) {
        scheduleResultValidation(jobId, snapshot);
    }
}
~~~

`ReindexCommand`, `TaskSubmission`, `TaskSnapshot`, `JobStore` và các phương thức Elasticsearch trong ví dụ là **abstraction của ứng dụng**. Tên request builder/response field cụ thể phụ thuộc phiên bản Elasticsearch Java API Client và Spring Data Elasticsearch. Kiểm tra API đúng phiên bản trước khi chuyển pseudocode thành code biên dịch.

### 13.4. Spring Data Elasticsearch có tự quản lý task không?

Spring Data Elasticsearch cung cấp abstraction để làm việc với entity, repository và `ElasticsearchOperations`. Với tác vụ vận hành dài như reindex, update-by-query, delete-by-query, slicing và Tasks API, có thể cần sử dụng Elasticsearch Java API Client/REST API trực tiếp ở một adapter riêng.

Không nên nhét toàn bộ lifecycle task vào repository method của một request web thông thường. Một coordinator riêng giúp:

- Không giữ HTTP connection người dùng mở trong nhiều phút/giờ.
- Lưu task ID và tiến độ để dashboard/ops theo dõi.
- Có chính sách giới hạn số job đồng thời.
- Có quyền riêng cho người được phép rethrottle/cancel.
- Kiểm tra dữ liệu đích trước khi chuyển alias.

## 14. Các giới hạn và rủi ro cần biết

### 14.1. Slicing không bảo đảm cân bằng tuyệt đối

Một slice có thể xử lý nhiều document hơn slice khác do phân bố dữ liệu/routing. Khi một child task chậm, parent task có thể phải đợi. Tăng slice count không sửa được phân bố dữ liệu lệch nếu nguyên nhân nằm ở một shard nóng hoặc document lớn.

### 14.2. Throttling không phải rate limiter toàn cluster

`requests_per_second` điều tiết tác vụ cụ thể. Nếu nhiều task cùng chạy, tổng tải vẫn có thể vượt khả năng cluster. Cần coordinator hoặc chính sách vận hành quản lý tổng số task và tổng concurrency.

### 14.3. Task hoàn thành không có nghĩa không có lỗi

Một tác vụ có thể hoàn tất nhưng có `failures`, `version_conflicts` hoặc số document bỏ qua. Đọc kết quả task trước khi đánh dấu job nghiệp vụ thành công.

### 14.4. Hủy không rollback

Cancel chỉ dừng công việc tiếp tục theo cơ chế task; các batch đã ghi vẫn còn. Với thao tác xóa/cập nhật, cần lưu kế hoạch phục hồi hoặc chạy job bù nếu yêu cầu.

### 14.5. Task API không thay thế workflow bền vững

Task ID và trạng thái trong Elasticsearch phục vụ quản lý tác vụ. Nếu ứng dụng cần bảo đảm công việc sống sót qua restart của chính ứng dụng, cần lưu job metadata bên ngoài. Nếu cluster restart hoặc node rời đi, phải xác minh trạng thái task và dữ liệu; không giả định mọi tác vụ sẽ tự chạy tiếp.

### 14.6. Reindex không tự đồng bộ các ghi mới trong nguồn

Nếu nguồn vẫn tiếp tục nhận document update trong lúc reindex, snapshot/timing của tác vụ có thể không bao phủ mọi thay đổi sau thời điểm bắt đầu. Cần chiến lược dual-write, CDC, outbox hoặc một đợt đồng bộ bù trước cutover. Alias switch chỉ đổi đường truy cập, không giải quyết data lag.

## 15. Quy trình vận hành một migration index

Một quy trình có thể áp dụng cho dự án tìm kiếm:

1. **Chuẩn bị index đích:** tạo mapping/analyzer/settings qua index template hoặc API, kiểm tra shard/replica và alias.
2. **Mô phỏng:** thử query và mapping trên dữ liệu mẫu; xác định document count và bộ truy vấn đánh giá.
3. **Khởi chạy reindex:** dùng slicing hợp lý, batch size đo được, throttle ban đầu và `wait_for_completion=false`.
4. **Lưu task ID:** ghi vào job store cùng source/destination, cấu hình và correlation ID.
5. **Theo dõi:** poll Tasks API với chu kỳ phù hợp; giám sát search latency, CPU, heap, disk, queue, shard và merge.
6. **Điều chỉnh:** rethrottle khi tải tăng/giảm; chỉ cancel khi có quyết định và hiểu dữ liệu đã ghi một phần.
7. **Đối soát:** kiểm tra task result, failures, version conflicts, count, ID mẫu, field mapping, dữ liệu và quyền truy cập.
8. **Đồng bộ phần chênh lệch:** áp dụng các thay đổi phát sinh trong lúc reindex bằng cơ chế nguồn có thứ tự/đối soát.
9. **Cutover:** chuyển read/write alias bằng một request alias phù hợp sau khi nghiệm thu.
10. **Theo dõi và rollback:** giữ index cũ trong thời gian theo dõi; chuyển alias về cũ nếu có vấn đề và xác định cách xử lý các ghi phát sinh sau cutover.

Không xóa index nguồn ngay sau khi task hoàn tất. Giữ lại theo chính sách retention/rollback và xác minh backup/snapshot theo quy định.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Reindex chạy chậm dù có nhiều slice | Cluster thiếu CPU/I/O, source shard nóng, destination write bottleneck | Xem metric từng node/shard, giảm tải hoặc điều chỉnh slice/batch |
| Search p95 tăng trong lúc migration | Task nền cạnh tranh tài nguyên | Giảm tốc bằng rethrottle, giới hạn concurrency, chọn cửa sổ chạy |
| Task ID không nhận được do HTTP timeout | Request có thể đã được submit | Tìm task theo action/description và đối soát trước khi submit lại |
| Task không thấy trong danh sách đang chạy | Task đã hoàn tất, bị hủy hoặc node/task thay đổi | Dùng task ID đã lưu và Get Task API; đối soát trạng thái |
| Một child slice chậm | Phân bố dữ liệu lệch hoặc shard nóng | Kiểm tra child task và shard metrics; không tăng slice mù quáng |
| `version_conflicts` tăng | Document bị writer khác thay đổi trong lúc by-query | Xác định có thể bỏ qua hay phải chạy đối soát/đợt sửa bù |
| Bulk/write rejections tăng | Tốc độ tác vụ cao hoặc concurrency quá lớn | Giảm requests_per_second, batch, slices hoặc số job đồng thời |
| Disk gần watermark | Index đích và merge/recovery tiêu tốn dung lượng | Dừng/tạm giảm tác vụ, giải phóng dung lượng theo kế hoạch |
| Cancel xong nhưng dữ liệu đích vẫn có | Các batch trước đó đã ghi | Làm sạch index lab hoặc đối soát và chạy job bù |
| Alias chuyển xong nhưng thiếu document mới | Reindex không bao phủ các cập nhật sau snapshot | Đồng bộ delta/CDC trước hoặc sau cutover theo thiết kế |

## 17. Câu hỏi tự kiểm tra

1. Slicing khác batch size ở điểm nào?
2. Khi nào dùng `slices=auto`, khi nào cần chỉ định số slice?
3. Tại sao tăng số slice quá cao có thể làm task chậm hơn?
4. `requests_per_second` điều tiết tác vụ theo cơ chế nào? Vì sao không phải rate limit cứng cho mọi request của cluster?
5. `_rethrottle` giải quyết tình huống nào và vì sao giảm tốc có thể không có hiệu lực ngay giữa batch?
6. `wait_for_completion=false` trả về thông tin gì và ứng dụng cần lưu gì?
7. Làm thế nào tìm child task khi task dùng slicing?
8. Những trường nào trong task status giúp biết task có conflict hoặc bị throttling?
9. Vì sao task completed vẫn cần đọc `failures` và đối soát dữ liệu?
10. Cancel có rollback document đã xử lý không?
11. Khi request khởi chạy task bị timeout trước khi nhận task ID, vì sao không nên submit lại ngay?
12. Nếu reindex chạy trong khi source vẫn có ghi mới, làm sao tránh mất delta trước cutover?
13. Vì sao Tasks API không thay thế job store hoặc message queue của ứng dụng?
14. Bạn sẽ theo dõi những metric cluster nào để quyết định tăng hay giảm throttle?

### Bài tập tình huống

Một hệ thống có 12 primary shard ở index nguồn, traffic tìm kiếm cao vào giờ làm việc và cần reindex 80 triệu document sang mapping mới. Search p95 không được vượt SLO; đội vận hành chỉ có thể dành một phần tài nguyên cho migration. Trong lúc chạy, một số document tiếp tục được cập nhật từ PostgreSQL qua CDC.

Hãy viết kế hoạch gồm:

- Cách chọn `slices`, batch size và `requests_per_second` ban đầu.
- Cách chạy bất đồng bộ và lưu task ID/job metadata.
- Chu kỳ polling, dashboard, metric và ngưỡng rethrottle/cancel.
- Cách phát hiện child slice chậm, version conflict và failures.
- Cơ chế bắt delta CDC và đối soát trước cutover.
- Tiêu chí nghiệm thu mapping, analyzer, document count, query relevance và alias.
- Kế hoạch rollback khi task lỗi, disk gần đầy hoặc search p95 vượt SLO.

Không có một bộ số slice/throttle tối ưu cho mọi cluster. Hãy giải thích giả định về CPU, heap, disk, kích thước document, shard và traffic; đề xuất một thử nghiệm nhỏ để hiệu chỉnh trước khi chạy toàn bộ 80 triệu document.

## 18. Tài liệu tham khảo

- [Reindex API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex) — slicing, throttling, asynchronous execution và rethrottle.
- [Update by query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update-by-query) — slicing, conflict handling và task execution.
- [Delete by query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-delete-by-query) — xóa theo query, conflicts và throttling.
- [Tasks API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-tasks-list) — liệt kê và theo dõi task.
- [Get task API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-tasks-get) — lấy trạng thái/kết quả task theo ID.
- [Cancel tasks API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-tasks-cancel) — yêu cầu hủy tác vụ.

**Tiêu chí hoàn thành:** Người học tự khởi chạy được một tác vụ reindex hoặc by-query bất đồng bộ có slicing/throttling; lưu và tra cứu task ID; đọc được tiến độ, conflict, retry và failure; thay đổi tốc độ hoặc hủy task có kiểm soát; và chứng minh dữ liệu đã được đối soát trước khi chuyển alias. Bài học hoàn tất về mặt kỹ thuật khi giải thích được rằng slicing tăng song song, throttling điều tiết tải và cancellation không rollback các batch đã ghi.
