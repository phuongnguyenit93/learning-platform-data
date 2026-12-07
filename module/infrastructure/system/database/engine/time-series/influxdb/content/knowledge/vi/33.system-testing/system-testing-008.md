# Mô phỏng mất mạng, timeout, retry và khởi động lại

> **Chương:** Kiểm thử hệ thống  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Thiết kế và thực hiện system test cho đường ghi time-series khi mạng gián đoạn, phản hồi chậm, client timeout, retry và InfluxDB/Telegraf khởi động lại. Nội dung phân biệt InfluxDB OSS 1.x, OSS 2.x và InfluxDB 3 Core; tập trung vào độ bền dữ liệu, tính đúng đắn của retry và khả năng phục hồi end-to-end.

## 1. Mục tiêu và mô hình lỗi

Một write request đi qua nhiều thành phần: producer, hàng đợi/buffer, DNS, TCP, proxy/load balancer, HTTP handler, InfluxDB write path, WAL, storage và response quay lại client. Lỗi ở bất kỳ chặng nào đều có thể làm client không biết chắc dữ liệu đã được ghi hay chưa.

System test cần chứng minh bốn khả năng:

1. **Chịu mất mạng:** producer vẫn giữ dữ liệu trong thời gian InfluxDB không truy cập được.
2. **Xử lý timeout đúng:** client phân biệt được lỗi chắc chắn chưa gửi với kết quả không xác định do response bị mất.
3. **Retry an toàn:** hệ thống thử lại lỗi tạm thời có giới hạn, có backoff và không tạo dữ liệu sai do replay.
4. **Phục hồi sau restart:** dữ liệu đã được xác nhận ghi vẫn tồn tại sau restart; dữ liệu đang buffer được gửi lại theo đúng chính sách.

Các kiểu lỗi cần mô phỏng:

| Failure mode | Mô tả | Rủi ro chính |
|---|---|---|
| DNS/connect failure | Không phân giải được host hoặc TCP không kết nối | Request chưa tới InfluxDB |
| Network blackhole | Gói tin bị drop, không có phản hồi | Client chờ đến deadline; kết quả có thể không xác định |
| Connection reset | Kết nối bị đóng giữa request hoặc response | Không biết server đã xử lý tới đâu |
| High latency | Response chậm hơn client timeout | Server có thể đã ghi nhưng client báo timeout |
| Packet loss | Một phần packet bị mất và phải retransmit | Latency tăng, request có thể timeout |
| HTTP 503/429 | Server tạm thời không nhận write hoặc backpressure | Cần retry theo chỉ dẫn server |
| Client restart | Producer/Telegraf dừng khi còn batch trong buffer | Mất dữ liệu nếu buffer chỉ nằm trong RAM |
| Server restart | InfluxDB restart khi có write gần đây | Phải kiểm tra WAL recovery và durability |
| Abrupt process termination | Process bị kill khi đang xử lý write | Phân biệt graceful shutdown với crash recovery |

Không xem một lần nhận HTTP 2xx là bằng chứng duy nhất của end-to-end delivery. Cần đối soát số điểm producer tạo, số điểm server chấp nhận, số điểm query được và số điểm còn trong buffer.

## 2. Những khái niệm phải phân biệt

### 2.1. Timeout không đồng nghĩa request thất bại

Client timeout chỉ nói rằng client không nhận được response trong khoảng thời gian cho phép. Có ít nhất ba khả năng:

- Request chưa rời khỏi client hoặc chưa tới server.
- Server đã nhận request nhưng chưa ghi xong.
- Server đã ghi thành công và gửi response, nhưng response bị trễ hoặc mất trên mạng.

Do đó, timeout sau khi gửi body là **kết quả không xác định**. Nếu client gửi lại ngay, cùng một point có thể được ghi lần nữa. Với InfluxDB TSM, ghi lại cùng measurement, tag set và timestamp sẽ hợp nhất field set; field trùng tên lấy giá trị mới. Nếu timestamp thay đổi theo thời điểm retry, request trở thành point khác và có thể tạo bản ghi trùng về nghiệp vụ.

### 2.2. Connect timeout và write/read timeout

- **Connect timeout:** giới hạn thời gian thiết lập kết nối TCP/TLS.
- **Write timeout:** giới hạn thời gian gửi request body hoặc ghi response tùy client/server.
- **Read/response timeout:** giới hạn thời gian chờ response sau khi gửi.
- **Overall deadline:** giới hạn tổng thời gian của một lần thử, gồm kết nối, gửi body và chờ response.

Một client có thể đặt connect timeout ngắn nhưng overall deadline dài hơn. Nếu chỉ cấu hình một timeout chung, rất khó biết giai đoạn nào gây chậm.

InfluxDB OSS 2.x có cấu hình server http-write-timeout; giá trị mặc định là 0 (không đặt timeout). Cấu hình này không thay thế deadline ở client. Hãy kiểm thử cả server setting và client setting trên đúng version.

### 2.3. Retry và replay là hai thao tác khác nhau

- **Retry:** gửi lại một request vì lỗi có thể tạm thời.
- **Replay:** phát lại dữ liệu từ queue/buffer sau khi hệ thống phục hồi.
- **Reconciliation:** kiểm tra dữ liệu đã được ghi trước đó hay chưa.
- **Deduplication/idempotency:** bảo đảm việc gửi lại cùng một logical event không tạo ra nhiều kết quả nghiệp vụ.

Một retry policy tốt phải biết phân loại lỗi. Không retry vô hạn lỗi cú pháp, sai token, sai database/bucket hoặc schema conflict.

### 2.4. Delivery guarantee

| Guarantee | Ý nghĩa | Hệ quả |
|---|---|---|
| At-most-once | Không gửi lại khi không chắc chắn | Có thể mất dữ liệu |
| At-least-once | Retry cho đến khi nhận xác nhận | Có thể gửi trùng; cần identity ổn định |
| Exactly-once | Mỗi event có hiệu lực đúng một lần | Cần cơ chế idempotency/transaction end-to-end; HTTP retry đơn thuần không cung cấp guarantee này |

Trong telemetry, cách triển khai thực tế thường là at-least-once với point identity ổn định, timestamp nguồn và cơ chế đối soát. Không tuyên bố exactly-once chỉ vì server nhận duplicate point.

## 3. Khác biệt về write durability và restart theo thế hệ

### 3.1. InfluxDB OSS 1.x

OSS 1.x nhận Line Protocol qua /write. Khi write thành công, API trả 204 No Content; cú pháp hoặc field type conflict thường trả 400. Ghi dữ liệu sử dụng WAL và cache của TSM engine.

Khi kiểm thử restart:

- Ghi một tập point có timestamp/ID đã biết.
- Chờ 204.
- Restart process.
- Query lại chính tập point đó.
- So sánh dữ liệu với manifest test.

WAL giữ các write gần đây qua system restart; khi engine khởi động lại, WAL được đọc lại vào in-memory state trước khi tiếp tục phục vụ đầy đủ. Không xóa thư mục WAL để “làm sạch” bài test.

OSS 1.x không có retry queue bền vững cho producer HTTP mặc định. Client hoặc Telegraf chịu trách nhiệm giữ batch khi server unreachable. Nếu client timeout sau khi server đã ghi, phải đối soát trước khi replay.

### 3.2. InfluxDB OSS 2.x

OSS 2.x ghi qua /api/v2/write. Trên OSS, write được xử lý đồng bộ: storage engine append request vào WAL, gọi fsync(), cập nhật cache và chỉ trả response thành công sau khi write được ghi an toàn xuống disk.

Khi engine restart:

1. WAL được đọc lại vào in-memory database.
2. Cache được khôi phục từ dữ liệu WAL.
3. Server tiếp tục phục vụ sau khi recovery hoàn tất.

Đây là cơ sở để test crash recovery. Một HTTP success trước restart phải còn queryable sau restart, với điều kiện storage/disk hoạt động đúng và không có lỗi filesystem.

Lưu ý InfluxDB Cloud có mô hình queue/asynchronous khác OSS; bài này tập trung OSS 2.x, không suy rộng tính queryable tức thì của OSS sang Cloud.

### 3.3. InfluxDB 3 Core

Core dùng WAL và object storage. Mặc định no_sync=false: server chỉ acknowledge sau khi write được flush từ write buffer vào WAL trong object storage. wal-flush-interval mặc định là 1s. Sau khi WAL persistence hoàn tất, dữ liệu chuyển sang queryable buffer; sau đó được snapshot/persist thành Parquet theo lịch engine.

no_sync=true cho response sớm hơn, trước khi WAL persistence hoàn tất. Nếu process hoặc host crash trước khi WAL được lưu bền vững vào object storage, write đã được acknowledge có thể bị mất. Vì vậy, test durability phải chạy với no_sync=false nếu mục tiêu là kiểm tra guarantee mặc định.

Khi Core restart, WAL state được replay trước khi node nhận write mới. Bài test cần kiểm tra:

- Write đã nhận response với no_sync=false có queryable sau restart không.
- Write vừa gửi với no_sync=true nhưng chưa flush có thể bị mất hay không.
- Node có hoàn tất WAL recovery trước khi client tiếp tục gửi batch không.
- Object store còn truy cập được và không có lỗi catalog/WAL.

Từ Core 3.12, giới hạn wal-max-buffered-writes được thực thi; khi buffer đạt giới hạn, write mới có thể nhận HTTP 429 với thông báo WAL buffer đầy. Test cần phân biệt backpressure này với mất mạng.

### 3.4. Bảng so sánh

| Thuộc tính | OSS 1.x | OSS 2.x | InfluxDB 3 Core |
|---|---|---|---|
| Write endpoint chính | /write | /api/v2/write | /api/v3/write_lp |
| Thành phần durability | WAL + cache/TSM | WAL + fsync() + cache/TSM | WAL trong object storage |
| Acknowledge mặc định | Sau xử lý write thành công | Sau WAL append/fsync | Sau WAL flush/persistence; mặc định no_sync=false |
| Recovery khi restart | Replay WAL | Replay WAL vào in-memory state | Replay WAL trước khi nhận write mới |
| Retry khi mạng lỗi | Client/Telegraf | Client/Telegraf | Client/Telegraf |
| Backpressure đặc thù | Phụ thuộc tài nguyên/HTTP | OSS không dùng 429 cho write thông thường | Core 3.12+ có thể trả 429 khi WAL buffer đầy |
| Điều cần kiểm chứng | WAL tồn tại và point còn sau restart | fsync/WAL recovery và query sau restart | Object-store WAL persistence, replay và no_sync |

## 4. Thiết kế lab cô lập

### 4.1. Thành phần

Dùng một môi trường riêng:

- Một InfluxDB instance với version được ghi rõ.
- Một producer test tạo Line Protocol có timestamp xác định.
- Một proxy có thể tạo latency, packet loss, reset hoặc ngắt kết nối, ví dụ Toxiproxy.
- Một volume riêng để kiểm tra persistence.
- Một script query/đối soát.
- Một Telegraf agent riêng nếu muốn kiểm tra output buffer.

Không chạy fault injection trên host, NIC, firewall hoặc endpoint đang phục vụ production. Dùng database/bucket test và token chỉ có quyền trên tài nguyên đó.

### 4.2. Luồng kiểm thử

~~~text
Producer / Telegraf
        |
        v
Fault proxy (latency / loss / reset / disabled)
        |
        v
InfluxDB test instance
        |
        +---- WAL / TSM / object storage
        |
        v
Query verifier
        |
        v
Expected-vs-actual reconciliation
~~~

Producer chỉ kết nối tới proxy trong lúc test. Proxy chuyển tiếp tới InfluxDB; khi tắt proxy, server vẫn chạy bình thường để phân biệt lỗi mạng với lỗi server.

### 4.3. Tạo proxy Toxiproxy

Ví dụ API quản trị Toxiproxy mặc định lắng nghe cổng 8474; proxy data dùng cổng 8666. Tên host upstream phải phân giải được từ container/process Toxiproxy.

Tạo proxy:

~~~bash
curl --request POST http://127.0.0.1:8474/proxies \
  --header "Content-Type: application/json" \
  --data-raw '{
    "name": "influx-write",
    "listen": "0.0.0.0:8666",
    "upstream": "influxdb:8086",
    "enabled": true
  }'
~~~

Producer dùng URL http://127.0.0.1:8666 thay vì kết nối trực tiếp tới cổng InfluxDB. Với Core, thay upstream bằng cổng Core, ví dụ influxdb3:8181.

Thêm độ trễ response từ server về client:

~~~bash
curl --request POST http://127.0.0.1:8474/proxies/influx-write/toxics \
  --header "Content-Type: application/json" \
  --data-raw '{
    "name": "slow-response",
    "type": "latency",
    "stream": "downstream",
    "attributes": {
      "latency": 3000,
      "jitter": 200
    }
  }'
~~~

Để gỡ toxic sau bài test:

~~~bash
curl --request DELETE \
  http://127.0.0.1:8474/proxies/influx-write/toxics/slow-response
~~~

Có thể disable proxy trong bài test outage bằng API quản trị Toxiproxy, hoặc chặn riêng luồng từ producer tới proxy bằng rule của network namespace lab. Xác minh proxy và InfluxDB đều nằm trong lab trước khi thay đổi trạng thái.

### 4.4. Chuẩn bị dữ liệu có thể đối soát

Mỗi point test cần có identity ổn định:

~~~text
system_test,run_id=drill-20261207,producer=p1 sequence=1i,value=10.5 1796601600000000000
system_test,run_id=drill-20261207,producer=p1 sequence=2i,value=11.5 1796601601000000000
system_test,run_id=drill-20261207,producer=p1 sequence=3i,value=12.5 1796601602000000000
~~~

Trong ví dụ, run_id và producer là tag; sequence và value là field; timestamp được tạo trước khi gửi. Ghi một manifest phía producer gồm:

Lưu ba dòng trên thành file batch.lp và giữ nguyên file này trong suốt một lượt test. Manifest phải chứa checksum của đúng file đã gửi để có thể so sánh các lần retry.

- Run ID.
- Expected point count.
- Timestamp đầu/cuối.
- Sequence min/max.
- Payload checksum.
- Batch ID và lần thử gửi.
- Thời điểm bắt đầu/kết thúc từng request.

Không dùng timestamp hiện tại của lần retry làm timestamp point. Nếu tạo timestamp mới, không thể phân biệt retry của cùng event với event mới.

## 5. Thiết kế timeout và retry ở client

### 5.1. Đặt timeout theo từng pha

Ví dụ một policy lab:

| Tham số | Giá trị minh họa | Ý nghĩa |
|---|---:|---|
| Connect timeout | 2 giây | Chờ TCP/TLS |
| Per-attempt response timeout | 5 giây | Chờ response của một lần gửi |
| Overall retry deadline | 2 phút | Tổng thời gian cho batch |
| Max attempts | 7 | Giới hạn số lần thử |
| Initial backoff | 500 ms | Chờ trước lần retry đầu |
| Backoff cap | 20 giây | Giới hạn khoảng chờ |
| Jitter | Full jitter | Tránh nhiều producer retry cùng lúc |

Các giá trị chỉ là ví dụ cho lab, không phải mặc định của InfluxDB. Chọn timeout theo payload size, latency percentile, throughput và SLA thực tế. Timeout quá ngắn làm tăng retry không cần thiết; timeout quá dài làm backlog khó phục hồi.

### 5.2. Exponential backoff có jitter

Một công thức đơn giản:

~~~text
cap_n = min(max_backoff, initial_backoff * 2^attempt)
sleep_n = random(0, cap_n)
~~~

Ví dụ khoảng chờ tối đa tăng từ 0,5 giây, 1 giây, 2 giây, 4 giây, 8 giây rồi dừng ở 20 giây. Full jitter chọn ngẫu nhiên trong khoảng từ 0 đến cap để tránh đồng loạt retry khi server vừa phục hồi.

Nếu response có Retry-After, ưu tiên tuân thủ giá trị server yêu cầu, cộng thêm jitter nhỏ nếu cần để tránh đồng bộ. Không bỏ qua header này khi server trả 503 hoặc dịch vụ có rate limit trả 429.

### 5.3. Phân loại lỗi trước khi retry

| Tình huống | Có retry? | Hành động |
|---|---|---|
| DNS tạm thời, connection refused/reset | Có, có giới hạn | Backoff, kiểm tra endpoint |
| Client timeout sau khi gửi body | Có điều kiện | Kết quả không xác định; reconcile hoặc replay idempotent |
| HTTP 503 | Có | Tôn trọng Retry-After, backoff |
| HTTP 429 | Có khi server chỉ rõ temporary backpressure | Tôn trọng Retry-After/thông báo; Core 3.12+ WAL buffer có thể trả 429 |
| HTTP 400 do Line Protocol | Không retry nguyên payload | Sửa cú pháp |
| HTTP 401/403 | Không retry liên tục | Sửa token/quyền |
| HTTP 404 | Không retry liên tục | Sửa database/bucket/resource |
| HTTP 413 | Không retry cùng batch | Chia nhỏ payload |
| HTTP 422 semantic/schema | Không retry nguyên batch | Đọc rejected points, sửa schema/retention |
| HTTP 500 | Có điều kiện | Đọc body/log; retry có giới hạn nếu lỗi tạm thời |
| Response 2xx | Không retry | Ghi nhận batch đã được server xác nhận |

InfluxDB OSS 2.x không trả 429 cho write theo tài liệu OSS; 429 có thể xuất hiện ở dịch vụ Cloud hoặc ở Core 3.12+ do WAL buffer limit. Không viết retry policy chỉ dựa vào status code mà bỏ qua phiên bản.

### 5.4. Mã giả retry

~~~text
for attempt in 1..max_attempts:
    result = send(batch, connect_timeout, response_timeout)

    if result is 2xx:
        mark_batch_accepted()
        stop

    if result is 400, 401, 403, 404, 413, or 422:
        quarantine_or_fix(batch, result.body)
        stop

    if result is timeout_after_body_sent:
        mark_outcome_unknown()
        reconcile_by_run_id_and_timestamp()
        if batch_is_idempotent_and_missing_points_are_known:
            retry_only_missing_points()
        else:
            stop_and_escalate()

    if result is 429 or 503:
        delay = retry_after_or_exponential_backoff_with_jitter()
        wait(delay)
        continue

    if result is transient_network_error or retryable_5xx:
        wait(exponential_backoff_with_jitter())
        continue

    stop_and_escalate()
~~~

Đây là pseudocode mô tả logic, không phải API client cụ thể. Mỗi batch cần có trạng thái pending, in_flight, accepted, rejected hoặc unknown; không xóa payload khỏi queue chỉ vì request đã bắt đầu gửi.

## 6. Timeout sau khi server ghi: bài test quan trọng nhất

Đây là tình huống dễ tạo dữ liệu sai nhất:

1. Producer gửi batch tới proxy.
2. Proxy chuyển request tới InfluxDB.
3. InfluxDB ghi dữ liệu và gửi response.
4. Proxy giữ hoặc drop response.
5. Producer hết timeout và cho rằng request thất bại.
6. Producer retry batch.

Với latency toxic ở downstream, có thể tạo tình huống server đã xử lý request nhưng response tới client muộn hơn deadline.

Test:

~~~bash
curl --max-time 1 --include --request POST \
  "http://127.0.0.1:8666/write?db=system_test&precision=ns" \
  --header "Content-Type: text/plain" \
  --data-binary @batch.lp
~~~

Nếu upstream là InfluxDB 2.x, dùng /api/v2/write và token; nếu Core, dùng /api/v3/write_lp. Timeout từ curl chỉ chứng minh client không nhận response trong một giây, không chứng minh server chưa ghi.

Sau khi bỏ latency toxic:

1. Query theo run_id và timestamp.
2. So sánh sequence đã tồn tại với manifest.
3. Xác định batch nào đã được ghi đủ, batch nào thiếu.
4. Replay phần thiếu bằng timestamp/identity gốc.
5. Query lại để xác minh số point và giá trị.

Nếu client retry toàn bộ batch với cùng point identity trên TSM, duplicate point thường hợp nhất field set thay vì tạo thêm một point có cùng identity. Tuy vậy, vẫn cần kiểm tra giá trị field: retry một payload cũ có thể ghi đè giá trị mới hơn ở cùng field/time. Không dùng cơ chế này thay cho idempotency ở tầng ứng dụng.

## 7. Mô phỏng mất mạng hoàn toàn

### 7.1. Mục tiêu

Kiểm tra producer giữ được dữ liệu khi server không thể truy cập, buffer tăng đúng dự kiến, và hệ thống gửi bù sau khi kết nối trở lại.

### 7.2. Trình tự

1. Ghi baseline: số point, sequence cuối, queue depth và write latency.
2. Tắt đường đi qua proxy hoặc chặn riêng network path trong lab.
3. Tiếp tục tạo một lượng point có kiểm soát trong 30–60 giây.
4. Xác nhận client ghi nhận connection failure và không xóa batch khỏi queue.
5. Quan sát retry/backoff và queue/buffer growth.
6. Khôi phục proxy/network.
7. Chờ queue drain.
8. Query toàn bộ run_id và so sánh sequence với manifest.

### 7.3. Kết quả mong đợi

- Trong outage, producer không báo accepted nếu chưa nhận success response.
- Queue tăng nhưng không vượt capacity đã thiết kế.
- Retry không tạo vòng lặp nóng hoặc quá tải server khi vừa phục hồi.
- Sau khi network trở lại, batch cũ được gửi trước hoặc theo chính sách ordering đã định.
- Tất cả sequence dự kiến có mặt sau khi queue drain.
- Không có khoảng trống dữ liệu không giải thích được.

### 7.4. Phân biệt lỗi DNS và TCP

Mất DNS khác với server unreachable:

- DNS failure xảy ra trước khi có IP đích.
- TCP connection refused thường cho biết IP reachable nhưng không có listener hoặc firewall chủ động reject.
- Timeout/blackhole thường không trả lỗi ngay.
- TLS failure xảy ra sau khi TCP kết nối, trước khi HTTP request được xử lý.

Ghi riêng loại lỗi trong metrics/log của producer. Nếu gom tất cả thành write_failed, khó biết retry có đang lặp lại một lỗi cấu hình vĩnh viễn hay lỗi mạng tạm thời.

## 8. Kiểm thử restart producer và Telegraf buffer

### 8.1. Buffer trong RAM

Telegraf có buffer riêng cho mỗi output. Khi destination unreachable, metric tích lũy trong buffer đến metric_buffer_limit; Telegraf thử flush lại ở các chu kỳ tiếp theo. Với buffer_strategy = memory (mặc định), metric buffer mất khi Telegraf process dừng; khi buffer đầy, metric cũ nhất bị loại để nhường chỗ.

Test:

1. Đặt destination đi qua proxy.
2. Ngắt proxy.
3. Cho Telegraf thu thập metric.
4. Xác nhận output buffer tăng.
5. Restart Telegraf trong lúc outage.
6. Khôi phục network.
7. Kiểm tra dữ liệu đã buffer trước restart.

Kết quả mong đợi: metric nằm trong RAM trước restart có thể mất. Đây là giới hạn đã biết của memory buffer, không phải InfluxDB làm mất dữ liệu.

### 8.2. Buffer trên disk

Telegraf hỗ trợ buffer_strategy = disk ở các phiên bản có tính năng này. Tính năng disk-backed metric buffer được giới thiệu trong Telegraf v1.32.0 dưới dạng experimental; kiểm tra release note và khả năng hỗ trợ của binary đang triển khai trước khi dựa vào nó trong production. Output persist buffer vào WAL file dưới buffer_directory; khi write thành công, entry được loại bỏ. Sau restart, Telegraf flush các entry đã lưu trước khi xử lý metric mới.

Ví dụ cấu hình minh họa:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "5s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8666"]
  token = "$INFLUX_TOKEN"
  organization = "operations"
  bucket = "system_test"
~~~

Cú pháp và tính sẵn có của disk buffer phụ thuộc phiên bản Telegraf. Kiểm tra cấu hình bằng binary đúng version trước khi triển khai. Disk buffer có thể tăng không giới hạn theo dung lượng filesystem; cần theo dõi disk usage và đặt capacity/alert ở lớp vận hành.

Kết quả test:

- Buffer entry vẫn tồn tại sau Telegraf restart.
- Khi InfluxDB trở lại, Telegraf gửi dữ liệu cũ trước dữ liệu mới theo hành vi buffer được tài liệu hóa.
- Sau khi flush thành công, buffer giảm.
- Không còn sequence bị thiếu so với manifest.

### 8.3. Destination không truy cập được lúc Telegraf khởi động

Tùy chọn startup_error_behavior điều khiển cách Telegraf xử lý output plugin không kết nối được lúc start:

- error: mặc định; Telegraf dừng và thoát.
- ignore: vô hiệu output plugin và tiếp tục các plugin khác.
- retry: thử khởi tạo lại plugin ở mỗi chu kỳ gather/write.
- probe: probe nếu plugin hỗ trợ; nếu không, hành vi tương tự ignore.

Với bài test phục hồi output, dùng retry nếu phù hợp với chính sách. Nếu dùng ignore, phải kiểm tra rõ output có được kích hoạt lại hay không; không giả định metric đã thu thập sẽ được lưu khi output bị disable.

### 8.4. Giới hạn buffer và drop

Nếu outage dài hơn capacity:

- Memory buffer đầy sẽ drop metric cũ nhất.
- Disk buffer có thể làm đầy filesystem nếu không giám sát.
- Khi buffer bị drop, retry không thể khôi phục metric đã mất.
- RPO của pipeline khi đó phụ thuộc buffer capacity và tốc độ ingest.

Ước lượng dung lượng tối thiểu:

~~~text
required_buffer_metrics >= input_metrics_per_second * outage_seconds * safety_factor
~~~

Ví dụ 200 metric/giây, outage 900 giây, safety factor 1,5:

~~~text
200 * 900 * 1.5 = 270000 metrics
~~~

Đây là số metric, không phải số byte. Cần đo kích thước metric thực tế để tính dung lượng disk buffer.

## 9. Kiểm thử restart InfluxDB server

### 9.1. Graceful restart

Graceful restart kiểm tra shutdown theo quy trình:

1. Ngừng phát batch mới.
2. Chờ request đang in-flight hoàn tất.
3. Chờ client nhận response.
4. Stop InfluxDB bằng service manager hoặc container stop.
5. Start lại cùng version, cùng data path/object store.
6. Chờ readiness.
7. Query các point đã xác nhận.
8. Gửi batch mới và xác minh.

Ví dụ lab với container:

~~~bash
docker stop influxdb-test
docker start influxdb-test
~~~

Tên container và cách khởi động phụ thuộc deployment. Không thay volume hoặc image version trong bài test restart thông thường.

### 9.2. Abrupt restart / process crash

Abrupt restart kiểm tra WAL recovery khi process dừng bất ngờ. Chỉ thực hiện trên container/VM lab có data volume riêng:

~~~bash
docker kill --signal=KILL influxdb-test
docker start influxdb-test
~~~

SIGKILL không cho process thực hiện graceful shutdown. Không dùng lệnh này trên production. Ghi lại thời điểm kill, batch đang in-flight, batch đã nhận response và batch chưa rõ kết quả.

### 9.3. InfluxDB OSS 1.x

- Gửi batch A và đợi HTTP 204.
- Gửi batch B, mô phỏng reset/kill khi request đang xử lý.
- Restart server.
- Query batch A và B theo timestamp/sequence.
- Xác định batch B có thể đã ghi một phần hay chưa dựa trên response/log/query.
- Chỉ replay phần thiếu.

WAL là cơ chế bảo vệ write gần đây. Không xóa WAL để buộc test sạch; làm vậy phá hủy chính dữ liệu cần kiểm tra.

### 9.4. InfluxDB OSS 2.x

Storage engine append write vào WAL, thực hiện fsync(), cập nhật cache và trả response thành công. Khi restart, WAL được đọc lại vào in-memory database.

Test:

- Batch đã nhận response 204 phải queryable sau restart.
- Batch timeout khi đang gửi cần được reconcile.
- Dữ liệu còn trong WAL phải được phục hồi.
- Không thay engine path, Bolt path hoặc SQLite path trong test restart.
- Nếu dùng container, volume phải được persist qua container replacement.

Đừng dùng docker rm -v hoặc xóa volume khi mục tiêu là kiểm tra restart recovery.

### 9.5. InfluxDB 3 Core

Mặc định Core đợi WAL flush tới object storage trước khi acknowledge. WAL flush interval mặc định là 1 giây. Test restart với no_sync=false:

1. Gửi batch và nhận response success.
2. Ghi nhận timestamp/sequence.
3. Restart Core process, giữ nguyên node ID và object store.
4. Chờ WAL replay/recovery hoàn tất.
5. Query lại batch đã xác nhận.
6. Gửi batch mới và xác minh.

Test riêng no_sync=true chỉ trong lab để chứng minh khác biệt durability. Khi server acknowledge trước WAL persistence, abrupt crash ngay sau response có thể làm mất write chưa được lưu bền vững. Không dùng kết quả test no_sync=true để suy rộng sang cấu hình mặc định.

Từ Core 3.12+, khi wal-max-buffered-writes đạt cap, write mới bị từ chối tạm thời bằng 429. Mô phỏng object-store chậm hoặc write pressure có thể làm buffer tăng; kiểm tra log, 429, Retry-After nếu có và hành vi retry của client. Không tăng buffer vô hạn để che một object-store outage.

## 10. Test matrix: lỗi, kỳ vọng và bằng chứng

| ID | Fault injection | Kỳ vọng client | Kỳ vọng server | Bằng chứng |
|---|---|---|---|---|
| NET-01 | DNS không phân giải | Connect failure, retry có giới hạn | Không nhận request | Client log, query không có point |
| NET-02 | Proxy disabled | Connection error/timeout | Không nhận request | Proxy state, server log |
| NET-03 | 10% packet loss | Latency/retry tăng | Ghi các request đến thành công | Latency histogram, point manifest |
| NET-04 | Response latency 3s, client timeout 1s | Timeout, outcome unknown | Có thể đã ghi | Query theo run_id/timestamp |
| NET-05 | Reset sau khi gửi body | Kết quả không xác định | Có thể đã ghi hoặc chưa | Server log và reconciliation |
| RET-01 | Server trả 503 | Backoff, tuân thủ Retry-After | Nhận lại request sau phục hồi | Retry attempt log |
| RET-02 | Core 3.12+ WAL buffer 429 | Retry ngắn có jitter | Nhận write sau khi buffer drain | 429 count, WAL metrics |
| RET-03 | Payload sai 400 | Không retry mù | Reject theo endpoint semantics | Response body |
| CLI-01 | Telegraf memory buffer + restart | Buffer RAM mất | Không thể nhận metric đã mất | Sequence gap |
| CLI-02 | Telegraf disk buffer + restart | Buffer được replay | Nhận lại metric cũ | Buffer files và query |
| DB-01 | InfluxDB graceful restart | Chờ readiness rồi gửi | WAL/data còn | Query before/after |
| DB-02 | InfluxDB abrupt kill | Retry/reconcile in-flight | WAL recovery | Logs, sequence check |
| DB-03 | Core no_sync=false | Success sau WAL persistence | Point phục hồi sau restart | Query after restart |
| DB-04 | Core no_sync=true + crash sớm | Success không bảo đảm persistence | Có thể mất write chưa flush | So sánh acknowledged vs queryable |

Không phải mọi test đều phải chạy trong một lần. Chọn các trường hợp đại diện theo RPO/RTO, criticality và version đang triển khai.

## 11. Đo lường kết quả và tiêu chí PASS/FAIL

### 11.1. Các số liệu cần thu thập

| Metric | Ý nghĩa |
|---|---|
| generated_points | Số point producer tạo |
| submitted_batches | Số batch đã gửi |
| acknowledged_batches | Số batch nhận response success |
| unknown_outcome_batches | Số batch timeout/reset sau khi gửi body |
| retry_attempts | Tổng lần retry |
| rejected_points | Số point bị server từ chối |
| buffer_depth | Số metric đang chờ gửi |
| buffer_dropped | Số metric bị loại do buffer đầy |
| write_latency_p50/p95/p99 | Phân vị latency |
| recovery_duration | Thời gian từ lúc fault kết thúc tới khi backlog drain |
| missing_sequences | Sequence không có trong database |
| duplicate_business_events | Event trùng theo business identity |

Đừng dùng tổng point count duy nhất để xác minh. Duplicate cùng point identity có thể không tăng số row/point như dự kiến; cần đối chiếu sequence, field values và timestamp.

### 11.2. Tiêu chí PASS

Một kịch bản có thể PASS khi:

- Fault chỉ tác động tới lab, không ảnh hưởng hệ thống khác.
- Client phân loại lỗi và không retry lỗi cấu hình vô hạn.
- Batch không bị xóa khỏi queue trước khi được xác nhận.
- Timeout sau khi gửi body được đánh dấu unknown và được reconcile.
- Backoff có giới hạn, có jitter và tôn trọng Retry-After.
- Buffer không vượt capacity; nếu drop, số drop được phát hiện và báo cáo.
- Point đã acknowledged và thuộc durability guarantee của cấu hình còn sau restart.
- Batch pending được replay sau khi kết nối phục hồi.
- Không có missing sequence ngoài RPO đã chấp nhận.
- Không có duplicate business event hoặc field bị ghi đè ngoài dự kiến.
- Read/write/query hoạt động trở lại và backlog drain trong RTO.

### 11.3. Tiêu chí FAIL

- Client xóa batch ngay sau khi gửi, dù chưa nhận response.
- Retry liên tục 400/401/403/404/413/422.
- Không phân biệt timeout trước khi gửi body với timeout sau khi gửi.
- Retry đồng loạt không backoff gây overload sau recovery.
- Buffer memory đầy nhưng không có cảnh báo/drop metric.
- Telegraf restart làm mất disk buffer dù cấu hình kỳ vọng bền vững.
- Write đã acknowledge theo guarantee mặc định nhưng mất sau restart.
- Core no_sync=true được bật ngoài dự kiến cho dữ liệu quan trọng.
- Producer tạo timestamp mới khi retry và làm tăng duplicate nghiệp vụ.
- Không thể đối soát point với manifest.

## 12. Runbook thực hiện một buổi system test

### Giai đoạn A — Baseline

1. Ghi version chính xác của InfluxDB và Telegraf.
2. Ghi config timeout, retry, buffer và endpoint.
3. Tạo run ID duy nhất.
4. Gửi baseline batch không fault.
5. Query và lưu kết quả.
6. Đo throughput/latency bình thường.

### Giai đoạn B — Inject fault

1. Bật proxy.
2. Tạo latency hoặc disable proxy.
3. Gửi batch test trong thời gian fault.
4. Thu thập response, timeout và retry log.
5. Không thay payload giữa các lần retry.
6. Theo dõi buffer depth và disk usage.

### Giai đoạn C — Recovery network

1. Bỏ toxic hoặc enable proxy.
2. Chờ client retry theo backoff.
3. Theo dõi backlog drain.
4. Không khởi động đồng loạt tất cả producer nếu server chưa sẵn sàng.
5. Query run ID và đối chiếu sequence.
6. Ghi missing/rejected/duplicate count.

### Giai đoạn D — Restart producer

1. Tạo outage lần nữa.
2. Đợi Telegraf/producer buffer có dữ liệu.
3. Restart agent khi outage còn hiệu lực.
4. Phục hồi network.
5. Xác minh memory buffer và disk buffer khác nhau.
6. Đối soát các sequence đã tạo.

### Giai đoạn E — Restart database

1. Gửi batch đã xác nhận.
2. Gửi batch thứ hai để tạo in-flight window.
3. Thực hiện graceful restart.
4. Lặp lại với abrupt kill trong lab.
5. Chờ recovery/readiness.
6. Query dữ liệu trước/sau restart.
7. Đánh giá durability theo thế hệ và config.

### Giai đoạn F — Kết thúc

- Gỡ toàn bộ fault toxic/rule.
- Xác minh proxy không còn chặn traffic.
- Xác minh không có retry loop hoặc queue backlog.
- Lưu log, manifest, query output và version.
- Tính RPO/RTO thực tế.
- Tạo action item có owner và deadline.

## 13. Ví dụ lệnh kiểm tra end-to-end

### 13.1. Gửi batch baseline tới InfluxDB OSS 1.x

~~~bash
curl --connect-timeout 2 --max-time 10 \
  --include --request POST \
  "http://127.0.0.1:8666/write?db=system_test&precision=ns" \
  --header "Content-Type: text/plain" \
  --data-binary @batch.lp
~~~

HTTP 204 nghĩa batch được ghi thành công. Nếu curl báo timeout, kiểm tra server bằng query trước khi retry.

### 13.2. Gửi tới InfluxDB OSS 2.x

~~~bash
curl --connect-timeout 2 --max-time 10 \
  --include --request POST \
  "http://127.0.0.1:8666/api/v2/write?org=operations&bucket=system_test&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
~~~

OSS 2.x xử lý write đồng bộ. Khi response 204 trả về, dữ liệu đã được chấp nhận và queryable. Nếu client timeout sau khi gửi body, outcome vẫn có thể unknown.

### 13.3. Gửi tới InfluxDB 3 Core

~~~bash
curl --connect-timeout 2 --max-time 10 \
  --include --request POST \
  "http://127.0.0.1:8666/api/v3/write_lp?db=system_test&precision=nanosecond&no_sync=false" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
~~~

Để kiểm tra độ trễ response mà vẫn giữ durability mặc định, dùng no_sync=false. Không bật no_sync=true chỉ để làm test timeout dễ tái hiện; đó là thay đổi guarantee write.

### 13.4. Kiểm tra query sau restart

InfluxQL cho 1.x:

~~~sql
SELECT COUNT("value")
FROM "system_test"
WHERE "run_id" = 'drill-20261207';
~~~

Flux cho OSS 2.x:

~~~flux
from(bucket: "system_test")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "system_test")
    |> filter(fn: (r) => r.run_id == "drill-20261207")
    |> sort(columns: ["_time"])
~~~

SQL cho Core:

~~~sql
SELECT time, run_id, producer, sequence, value
FROM system_test
WHERE run_id = 'drill-20261207'
ORDER BY time;
~~~

Tên database/bucket/table và field phải khớp với schema test thực tế. Không dùng query count duy nhất nếu cần phát hiện duplicate event; hãy đối chiếu sequence và identity.

## 14. Các lỗi thường gặp khi kiểm thử

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Xem client timeout là server không ghi | Gửi lại mù và có thể ghi đè | Đánh dấu outcome unknown, query/reconcile |
| Retry 400 hoặc 401 liên tục | Tạo tải và log noise | Sửa payload hoặc quyền |
| Retry không jitter | Nhiều client cùng dồn tải khi server phục hồi | Exponential backoff + jitter |
| Tạo timestamp mới khi retry | Cùng event thành point khác | Giữ timestamp nguồn |
| Không lưu batch trước khi gửi | Không thể replay sau process crash | Queue bền vững hoặc disk buffer |
| Chỉ test graceful restart | Không kiểm tra WAL recovery sau crash | Thêm abrupt kill trong lab |
| Test Core với no_sync=true rồi kết luận mặc định | Hiểu sai durability | Ghi rõ no_sync trong test manifest |
| Không chờ readiness sau restart | Producer tạo thêm lỗi trong startup recovery | Chờ health/readiness và query smoke test |
| Không kiểm tra Telegraf buffer limit | Metric cũ bị drop khi outage dài | Tính capacity, alert buffer usage |
| Bật fault trên NIC production | Ảnh hưởng ngoài phạm vi | Dùng network namespace/proxy lab |
| Gửi batch song song cùng point identity | Thứ tự cập nhật không xác định | Serialize batch khi cần ordering |
| Chỉ nhìn HTTP status | Bỏ qua partial/unknown outcome | Lưu body, query và manifest |

## 15. Bài tập tình huống và lời giải

### Bài 1 — Mất mạng trước khi gửi

Producer không kết nối được TCP tới InfluxDB và request body chưa gửi. Có thể retry không?

**Đáp án:** Có. Đây là lỗi kết nối trước khi request tới server. Dùng backoff có jitter và giữ batch trong queue.

### Bài 2 — Timeout sau khi gửi body

Client gửi xong body nhưng response timeout. Server có thể đã ghi không?

**Đáp án:** Có. Kết quả không xác định; query/reconcile theo run ID và timestamp trước khi replay.

### Bài 3 — Response bị trễ

Proxy giữ response ba giây nhưng client timeout sau một giây. Server có thể trả 204 sau đó không?

**Đáp án:** Có. Đây là test mô phỏng timeout phía client dù server có thể đã xử lý write thành công.

### Bài 4 — HTTP 503

Server trả 503 và Retry-After. Client nên làm gì?

**Đáp án:** Giữ batch, đợi theo Retry-After và retry có giới hạn. Không tạo timestamp mới.

### Bài 5 — Core 3.12 trả 429

WAL buffer đạt giới hạn và Core trả 429. Có nên retry ngay liên tục?

**Đáp án:** Không. Đợi ngắn có jitter, giảm áp lực producer nếu cần và theo dõi WAL flush/backpressure.

### Bài 6 — HTTP 400

InfluxDB trả 400 do Line Protocol malformed. Có nên retry sau 1 giây?

**Đáp án:** Không. Sửa cú pháp trước; retry nguyên payload sẽ tiếp tục thất bại.

### Bài 7 — OSS 2.x restart

Batch nhận 204 trước khi server restart. Sau restart query không thấy dữ liệu. Cần điều tra gì?

**Đáp án:** Kiểm tra đúng data/engine path và volume, WAL recovery log, filesystem/fsync, bucket/time range và server version. Không xóa WAL hoặc tạo data path rỗng.

### Bài 8 — Telegraf memory buffer

Telegraf đang giữ 5.000 metric trong memory buffer. Restart agent khi InfluxDB còn down. Điều gì xảy ra?

**Đáp án:** Metric buffer trong RAM mất khi Telegraf dừng. Đây là giới hạn memory strategy; disk strategy hoặc queue bền vững cần được thiết kế nếu phải chịu restart.

### Bài 9 — Telegraf disk buffer

Disk buffer có 50.000 metric; Telegraf restart rồi InfluxDB trở lại. Kết quả mong đợi?

**Đáp án:** Telegraf đọc lại buffer WAL trên disk và flush các entry cũ trước metric mới theo tài liệu pipeline. Xác minh buffer giảm và sequence đủ.

### Bài 10 — Retry cùng timestamp

Một batch đã ghi nhưng response mất. Client gửi lại cùng measurement, tag set và timestamp. Có nhất thiết tạo thêm point không?

**Đáp án:** Với TSM, cùng point identity được hợp nhất; field trùng tên lấy giá trị mới. Vẫn phải đối chiếu field values và tránh timestamp mới.

### Bài 11 — Graceful restart

Server stop theo service manager và start lại. Test này chứng minh điều gì?

**Đáp án:** Nó kiểm tra shutdown/startup bình thường, nhưng chưa đủ để chứng minh crash recovery khi process bị kill đột ngột.

### Bài 12 — Abrupt kill

InfluxDB container bị SIGKILL trong khi write đang in-flight. Có nên coi mọi batch timeout là mất dữ liệu?

**Đáp án:** Không. Kiểm tra batch đã được server ghi, WAL replay và query sau restart; chỉ replay phần thiếu.

### Bài 13 — Core no_sync

Core trả response nhanh khi no_sync=true. Điều đó có nghĩa dữ liệu đã bền vững trong object storage chưa?

**Đáp án:** Chưa. Server acknowledge trước khi WAL persistence hoàn tất; crash sớm có thể làm mất write.

### Bài 14 — Core mặc định

Core chạy no_sync=false và trả success. Sau đó restart process. Cần xác minh gì?

**Đáp án:** Query lại point sau khi WAL recovery hoàn tất, kiểm tra object store và node state. Mặc định response được gửi sau WAL persistence.

### Bài 15 — Retry storm

Sau outage 60 giây, 500 producer cùng retry ngay lập tức. Cách ngăn?

**Đáp án:** Exponential backoff có full jitter, giới hạn concurrency, tôn trọng Retry-After và phục hồi producer theo từng đợt.

### Bài 16 — Buffer đầy

Outage kéo dài làm Telegraf memory buffer đầy. Hệ quả?

**Đáp án:** Metric cũ nhất bị drop để nhường chỗ. Cần cảnh báo buffer usage, tính capacity theo ingest rate và dùng disk buffer nếu phù hợp.

### Bài 17 — 2.x và Cloud

Tài liệu Cloud nói write có thể queue bất đồng bộ. Có thể áp dụng điều đó cho OSS 2.x không?

**Đáp án:** Không. OSS 2.x xử lý write đồng bộ; phải đọc đúng tài liệu edition.

### Bài 18 — Test không có manifest

Producer tạo 10.000 point, sau outage query thấy 9.999 point. Không có sequence manifest. Có thể kết luận point nào thiếu không?

**Đáp án:** Không đáng tin cậy. Cần run ID, sequence hoặc event identity để đối soát từng point.

### Bài 19 — Retry sau 401

Token hết quyền và server trả 401. Retry theo exponential backoff có giải quyết không?

**Đáp án:** Không. Sửa token hoặc permission; lỗi authorization là lỗi cấu hình cho đến khi được khắc phục.

### Bài 20 — PASS system test

Điều kiện nào chứng minh test mất mạng/timeout/restart đạt?

**Đáp án:** Batch được giữ, retry đúng loại lỗi, acknowledged data còn sau restart theo durability config, queue drain, không có missing sequence ngoài RPO, không có duplicate business event và RTO đạt.

### Câu hỏi tự kiểm tra

1. **Timeout có chứng minh server không ghi không?** Không; response có thể bị mất sau khi write thành công.
2. **Connect timeout khác response timeout thế nào?** Connect timeout giới hạn thiết lập kết nối; response timeout giới hạn chờ kết quả.
3. **Outcome unknown là gì?** Client không biết server đã ghi request hay chưa.
4. **Retry là gì?** Gửi lại request do lỗi có thể tạm thời.
5. **Replay là gì?** Phát lại dữ liệu từ queue/buffer sau outage.
6. **Reconciliation là gì?** Đối chiếu dữ liệu thực tế với manifest/expected set.
7. **At-least-once có rủi ro gì?** Có thể gửi trùng.
8. **Exactly-once có được HTTP retry tự cung cấp không?** Không.
9. **Vì sao giữ timestamp nguồn?** Để giữ point identity khi retry.
10. **Point identity của TSM gồm gì?** Measurement, tag set và timestamp.
11. **Duplicate TSM point được hợp nhất thế nào?** Field set hợp nhất; field trùng tên lấy giá trị mới.
12. **Khi nào không retry?** Lỗi cú pháp, auth, resource, payload size hoặc semantic chưa sửa.
13. **Retry-After dùng để làm gì?** Chỉ thời điểm/khoảng chờ trước lần thử tiếp theo.
14. **Exponential backoff giải quyết gì?** Giảm áp lực lên server khi lỗi kéo dài.
15. **Jitter giải quyết gì?** Tránh nhiều client retry cùng thời điểm.
16. **OSS 2.x write có đồng bộ không?** Có.
17. **OSS 2.x ghi vào WAL theo bước nào?** Append, fsync, cập nhật cache rồi acknowledge.
18. **OSS 2.x restart phục hồi WAL thế nào?** Đọc WAL lại vào in-memory database.
19. **InfluxDB 1.x write endpoint là gì?** /write.
20. **InfluxDB 2.x write endpoint là gì?** /api/v2/write.
21. **Core native write endpoint là gì?** /api/v3/write_lp.
22. **Core no_sync mặc định là gì?** false.
23. **Core no_sync=false acknowledge khi nào?** Sau WAL persistence/flush tới object storage.
24. **Core no_sync=true có tradeoff gì?** Latency thấp hơn nhưng rủi ro mất write trước persistence cao hơn.
25. **Core WAL flush interval mặc định là bao lâu?** 1 giây.
26. **Core WAL có vai trò gì khi restart?** Giữ write gần đây và được replay trước khi nhận write mới.
27. **Core 3.12+ có thể trả 429 khi nào?** WAL buffered-write limit đạt cap.
28. **Telegraf buffer mặc định lưu ở đâu?** Memory.
29. **Khi Telegraf memory buffer đầy, điều gì xảy ra?** Metric cũ nhất bị drop.
30. **Telegraf disk buffer lưu bằng cơ chế gì?** WAL files trong buffer_directory.
31. **Telegraf restart với disk buffer có hành vi gì?** Flush các entry đã persist trước metric mới.
32. **metric_buffer_limit áp dụng thế nào?** Giới hạn số metric chờ trong mỗi output buffer.
33. **startup_error_behavior=retry làm gì?** Thử khởi tạo lại plugin ở mỗi chu kỳ.
34. **Vì sao phải test server graceful và abrupt restart?** Hai đường shutdown/recovery khác nhau.
35. **SIGKILL có phù hợp production test không?** Không; chỉ dùng lab cô lập.
36. **Vì sao cần sequence manifest?** Để xác định chính xác missing/duplicate points.
37. **Vì sao không retry batch song song cùng identity?** Thứ tự cập nhật field có thể không xác định.
38. **HTTP 204 có thay thế query verification không?** Không; system test vẫn cần đối soát end-to-end.
39. **Buffer drain time là gì?** Thời gian cần để gửi hết backlog sau phục hồi.
40. **Khi nào đóng test?** Khi backlog drain, dữ liệu được đối soát, durability đạt và mọi fault đã được gỡ.

## 16. Tài liệu tham khảo chính thức

- [InfluxDB OSS 1.x — Write API](https://docs.influxdata.com/influxdb/v1/api/write/).
- [InfluxDB OSS 1.x — WAL glossary](https://docs.influxdata.com/influxdb/v1/concepts/glossary/).
- [InfluxDB OSS 2.x — Write API](https://docs.influxdata.com/influxdb/v2/api/write/).
- [InfluxDB OSS 2.x — Storage engine and WAL](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/).
- [InfluxDB OSS 2.x — Configuration options and HTTP write timeout](https://docs.influxdata.com/influxdb/v2/reference/config-options/).
- [InfluxDB OSS 2.x — Troubleshoot writes](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
- [InfluxDB 3 Core — Write API](https://docs.influxdata.com/influxdb3/core/api/write-data/).
- [InfluxDB 3 Core — WAL durability and ingest path](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/).
- [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
- [InfluxDB 3 Core — Troubleshoot writes](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/).
- [Telegraf — Data pipeline and buffering](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/).
- [Telegraf — Output plugin buffering and delivery](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/).
- [Telegraf — Common plugin options and startup behavior](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/).

**Ghi nhớ:** Timeout chỉ cho biết client không nhận được response đúng hạn; nó không chứng minh server chưa ghi. Hãy giữ payload và timestamp gốc, đối soát trước khi replay, retry lỗi tạm thời bằng backoff có jitter và bảo vệ producer bằng queue/buffer phù hợp. Khi restart, kiểm tra WAL recovery theo đúng thế hệ: OSS 1.x/2.x dùng TSM WAL trên disk, Core dùng WAL trong object storage và mặc định chỉ acknowledge sau persistence. Một system test đạt phải chứng minh được dữ liệu, buffer, retry và recovery end-to-end bằng manifest có thể đối soát.
