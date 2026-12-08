# Xử lý bản ghi trùng, nhiều dòng và dữ liệu đến muộn

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **log event**, **log entry**, **physical line**, **stream** và **dòng được Grafana hiển thị**; giải thích vì sao một sự kiện có thể xuất hiện nhiều lần hoặc bị tách thành nhiều dòng.
- Nhận diện các nguồn tạo bản ghi trùng: nhiều collector đọc cùng file, retry/forward lặp, ứng dụng ghi log lại, HA replicas, pipeline fan-out hoặc hai data sources cùng đưa một sự kiện vào dashboard.
- Phân biệt **deduplication khi hiển thị trong Grafana** với **lọc/deduplicate ở collector, ingestion pipeline hoặc nguồn phát**; hiểu giới hạn của các chế độ Exact, Numbers và Signature khi phiên bản hỗ trợ.
- Xử lý stack trace và log nhiều dòng bằng multiline processing ở collector/agent; phân biệt ghép nhiều physical lines thành một entry với việc Grafana wrap hoặc mở rộng một dòng trên giao diện.
- Giải thích **event time**, **ingestion time**, timestamp do collector gán, đồng hồ lệch và tác động của dữ liệu đến muộn lên truy vấn Loki.
- Điều tra log bị trễ, bị từ chối, nằm ngoài time range, bị giới hạn số dòng hoặc chỉ xuất hiện sau lần refresh tiếp theo.
- Viết LogQL để lọc, parse và đếm log lines đúng ngữ nghĩa; không coi số dòng log là số request duy nhất.
- Xây dựng quy trình kiểm chứng từ ứng dụng → collector → Loki → Grafana Explore/Logs visualization, đồng thời liên kết metrics Prometheus và traces Tempo khi có bằng chứng.
- Thiết kế dashboard, cảnh báo và quy trình vận hành không che giấu lỗi do duplicate, multiline parsing hoặc late arrival.

## 1. Một log event có thể được lưu và hiển thị theo nhiều cách

Khi một ứng dụng checkout phát sinh lỗi, người phát triển có thể ghi:

~~~text
2026-12-08T13:00:00.100+07:00 ERROR payment failed
  at PaymentService.charge(PaymentService.java:42)
  at CheckoutController.submit(CheckoutController.java:81)
Caused by: java.net.SocketTimeoutException: Read timed out
  at ...
~~~

Về mặt con người, đây có thể là **một sự kiện lỗi** với một stack trace. Nhưng nếu collector gửi từng physical line như một log entry độc lập, Loki có thể nhận nhiều entries:

| Timestamp | Nội dung entry | Có thể hiểu là |
| --- | --- | --- |
| 13:00:00.100 | ERROR payment failed | Dòng đầu của event |
| 13:00:00.101 | at PaymentService.charge... | Dòng tiếp theo |
| 13:00:00.102 | at CheckoutController.submit... | Dòng tiếp theo |
| 13:00:00.103 | Caused by: ... | Phần nguyên nhân |
| 13:00:00.104 | at ... | Dòng tiếp theo |

Ngược lại, một log event có thể được gửi **hai lần** do hai collector cùng đọc một file. Khi đó Grafana có thể hiển thị hai entries giống nhau, dù ứng dụng chỉ ghi một sự kiện.

Để chẩn đoán đúng, cần phân biệt:

- **Event:** điều xảy ra trong ứng dụng, ví dụ một request thất bại.
- **Physical line:** một dòng văn bản được ghi vào file hoặc stdout.
- **Log entry:** đơn vị có timestamp và nội dung được gửi tới Loki.
- **Stream:** tập entries có cùng bộ labels của Loki.
- **Rendered line:** nội dung Grafana Logs visualization vẽ trên giao diện; có thể được wrap, deduplicate hoặc mở rộng.

> Một dòng hiển thị không luôn tương đương một event, một request hoặc một lần ghi trong ứng dụng.

## 2. Bốn vấn đề cần phân biệt

| Hiện tượng | Biểu hiện | Lớp thường cần kiểm tra |
| --- | --- | --- |
| **Bản ghi trùng (duplicates)** | Cùng một sự kiện xuất hiện nhiều lần | Ứng dụng, collector, forwarding, ingestion, UI dedup |
| **Log nhiều dòng (multiline)** | Stack trace bị tách thành nhiều entries hoặc bị ghép nhầm | Ứng dụng, runtime, collector pipeline |
| **Dữ liệu đến muộn (late arrival)** | Log có timestamp cũ nhưng chỉ được ingest sau | Timestamp, buffering, retry, clock, Loki limits |
| **Hiển thị thiếu/trễ** | Không thấy log trong panel dù dữ liệu có thể tồn tại | Time range, refresh, query limits, sorting, permissions |

Các vấn đề có thể xuất hiện cùng nhau. Ví dụ một collector chậm gửi một stack trace nhiều dòng và retry cả batch, khiến cùng một event đến Loki trễ và bị lặp.

## 3. Bản ghi trùng: một event nhưng nhiều entries

Một log line lặp lại có thể xuất phát từ nhiều nguyên nhân.

### 3.1. Nhiều collector đọc cùng nguồn

Ví dụ:

~~~text
Application stdout
    ├── Agent A đọc /var/log/checkout/app.log
    └── Agent B cũng đọc /var/log/checkout/app.log
             │
             ▼
          Loki
~~~

Nếu hai agents cùng gửi một nội dung với timestamp tương tự, Loki có thể nhận hai bản ghi. Một trường hợp khác là file log được mount vào nhiều containers/hosts và cùng bị tail bởi nhiều collector.

### 3.2. Retry và forwarding

Một agent có thể retry khi gửi batch vì timeout hoặc kết nối bị gián đoạn. Hành vi retry phụ thuộc collector, protocol và trạng thái xác nhận của backend. Nếu phía gửi không biết chắc batch đã được ghi hay chưa, việc gửi lại có thể tạo entries lặp.

Không được mặc định rằng retry luôn exactly-once. Hãy kiểm tra:

- Log shipper có gửi lại batch sau timeout không?
- Backend có nhận batch đầu tiên trước khi kết nối bị đứt không?
- Có hai đường forwarding từ cùng một nguồn không?
- Có pipeline fan-out vừa gửi thẳng Loki vừa qua một aggregator không?

### 3.3. Ứng dụng ghi cùng lỗi nhiều lần

Một request có thể retry dependency và ghi:

~~~text
ERROR payment timeout, attempt=1
ERROR payment timeout, attempt=2
ERROR payment timeout, attempt=3
~~~

Ba entries này có thể là **ba lần thử khác nhau của cùng một request**. Xóa chúng bằng exact dedup sẽ làm mất thông tin quan trọng về số lần retry.

### 3.4. HA replicas và nhiều nguồn dữ liệu

Hai replicas có thể ghi cùng một thông báo nhưng thuộc hai pod khác nhau. Nếu labels chứa `pod`, đây là hai entries từ hai nguồn khác nhau; có thể chúng phản ánh cùng một lỗi toàn cục nhưng không nhất thiết là ingestion duplication.

Khi ghép logs từ hai data sources hoặc nhiều queries trong một dashboard, cùng một entry có thể xuất hiện hai lần ở kết quả cuối dù từng backend không lưu trùng.

## 4. Phân biệt trùng chính xác và trùng về ngữ nghĩa

Không phải hai dòng giống nhau là cùng một event; cũng không phải hai dòng khác nhau là hai event độc lập.

| Log A | Log B | Có thể là duplicate? | Lý do |
| --- | --- | --- | --- |
| payment failed | payment failed | Có | Nội dung giống nhau, nhưng cần kiểm tra timestamp/source/event ID |
| timeout after 120 ms | timeout after 180 ms | Có thể | Thông báo cùng mẫu nhưng giá trị đo khác |
| request_id=abc failed | request_id=xyz failed | Thường không | Hai request IDs khác nhau |
| retry attempt=1 | retry attempt=2 | Thường không | Hai lần thử có ý nghĩa |
| Cùng message, hai pod | Cùng message, hai pod | Chưa thể kết luận | Có thể hai replicas thực sự gặp lỗi |
| Cùng trace ID, hai span | Cùng trace ID, hai span | Không nhất thiết | Một trace thường chứa nhiều spans |

Để xác định duplicate nghiệp vụ, cần một **định danh event ổn định** hoặc quy tắc so sánh có chủ đích, không chỉ dựa vào chuỗi message.

### 4.1. Event ID có ích hơn việc so chuỗi

Ứng dụng có thể ghi:

~~~json
{
  "timestamp": "2026-12-08T13:00:00.100+07:00",
  "level": "ERROR",
  "event_id": "evt-7f2a",
  "request_id": "req-91c4",
  "service": "checkout",
  "message": "payment failed"
}
~~~

Nếu hai entries có cùng `event_id` và cùng ý nghĩa nguồn, đó là dấu hiệu mạnh hơn về duplicate do pipeline. Nhưng event ID chỉ hữu ích khi:

- Được tạo ổn định cho cùng một event qua các lần retry.
- Không được tái sử dụng cho event khác.
- Không bị thay đổi bởi collector hoặc parser.
- Được bảo vệ như dữ liệu có thể nhạy cảm nếu nó liên kết tới request/user.

### 4.2. Không biến event ID thành label cardinality cao

Trong Loki, labels dùng để xác định stream và ảnh hưởng cardinality/index. Không nên thêm `request_id`, `trace_id` hoặc `event_id` có giá trị gần như duy nhất vào **indexed stream labels** chỉ để deduplicate.

Thường nên giữ các labels ổn định như:

~~~text
service_name
environment
cluster
namespace
pod
container
~~~

Các định danh biến động có thể được giữ trong **log body**, parsed fields hoặc **structured metadata** khi pipeline và schema hỗ trợ. Chọn cách lưu theo khả năng truy vấn và chính sách dữ liệu của tổ chức.

## 5. Deduplication trong Grafana Logs visualization

Grafana có các chế độ deduplication trong những Logs/Explore experiences hỗ trợ tính năng này. Tên tùy chọn thường gặp:

- **None:** hiển thị các entries theo kết quả trả về.
- **Exact:** nhóm các dòng có nội dung giống nhau.
- **Numbers:** nhóm những dòng có cùng cấu trúc nhưng khác phần số theo quy tắc của chế độ.
- **Signature:** nhóm những dòng được xem là tương tự sau khi chuẩn hóa một số thành phần biến động, chẳng hạn số, địa chỉ IP hoặc chuỗi dạng định danh theo triển khai.

Tên, vị trí, hành vi chi tiết và phạm vi hỗ trợ có thể thay đổi theo phiên bản Grafana và data source. Hãy kiểm tra mô tả trong giao diện đang dùng trước khi áp dụng cho dashboard vận hành.

### 5.1. Ví dụ Exact

~~~text
ERROR payment gateway unavailable
ERROR payment gateway unavailable
~~~

có thể được hiển thị thành một nhóm với số lần lặp, nếu chế độ dedup và visualization hỗ trợ. Điều này giúp người trực bớt nhiễu khi có nhiều dòng giống hệt.

### 5.2. Ví dụ Numbers

~~~text
request failed after 120 ms
request failed after 180 ms
request failed after 250 ms
~~~

Chế độ Numbers có thể xem các dòng này là cùng một mẫu message vì phần số thay đổi. Tuy nhiên, các giá trị 120/180/250 ms có thể rất quan trọng khi điều tra latency. Nếu chỉ nhìn một dòng đại diện, người trực có thể bỏ qua độ phân tán hoặc spike.

### 5.3. Ví dụ Signature

~~~text
connection from 10.1.2.3 refused
connection from 10.1.2.4 refused
connection from 10.1.3.9 refused
~~~

Signature-style dedup có thể nhóm các dòng tương tự dù địa chỉ thay đổi theo quy tắc chuẩn hóa. Nhưng nếu địa chỉ IP xác định **node hoặc dependency cụ thể**, việc gộp có thể che nguồn gây lỗi.

### 5.4. Dedup trên UI không xóa dữ liệu ở Loki

Deduplication trong Grafana chủ yếu thay đổi **cách hiển thị/nhóm kết quả**. Nó không:

- Xóa các entries trùng đã lưu trong Loki.
- Sửa collector đang gửi hai lần.
- Bảo đảm một event chỉ được ingest một lần.
- Biến nhiều retry thành một request.
- Làm các phép Count/alert ở backend tự động bỏ qua duplicates.

Nếu query LogQL đếm log lines, kết quả có thể vẫn bao gồm tất cả entries trùng, ngay cả khi Logs visualization đang nhóm chúng trên giao diện. Hãy kiểm tra query result và cách tính của panel riêng.

### 5.5. Chọn chế độ theo câu hỏi

| Mục tiêu | Cách bắt đầu | Cảnh báo |
| --- | --- | --- |
| Giảm các dòng giống hệt trong stack log lặp | Exact | Kiểm tra timestamp/source/event ID |
| Nhìn mẫu lỗi có số thay đổi | Numbers | Không bỏ qua giá trị số cần điều tra |
| Nhóm lỗi có IP/ID thay đổi | Signature | Có thể gộp các node khác nhau |
| Đếm số lần thử retry | Không dedup hoặc giữ attempt | Gộp có thể che số lần thử |
| Tính số request lỗi duy nhất | Dùng request/event ID và nguồn đếm đúng | UI dedup không phải distinct count |

## 6. Deduplicate ở đâu?

Có ba lớp xử lý phổ biến; mỗi lớp có mục đích và rủi ro khác nhau.

| Lớp | Ví dụ | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| **Nguồn phát/ứng dụng** | Idempotency key, không ghi cùng event hai lần | Biết ngữ nghĩa event | Có thể làm mất lần retry thật nếu thiết kế sai |
| **Collector/ingestion** | Tránh tail cùng file hai lần, dedup theo event ID trong pipeline có state | Giảm dữ liệu lặp trước khi lưu | Cần state/window, có thể drop nhầm hoặc không xử lý retry ngoài cửa sổ |
| **Grafana visualization** | Exact/Numbers/Signature | Giảm nhiễu trực quan, dễ bật/tắt | Không sửa dữ liệu gốc hoặc kết quả truy vấn |

### 6.1. Ưu tiên sửa nguyên nhân phát sinh duplicate

Nếu hai agents cùng tail một file, hãy sửa ownership/path/agent discovery. Nếu một pipeline có hai nhánh gửi Loki, hãy loại nhánh gửi trùng. Nếu ứng dụng log cùng event nhiều lần, xác định đó là lỗi ghi log hay những lần retry có giá trị vận hành.

Không dùng UI dedup để che một collector sai cấu hình trong thời gian dài.

### 6.2. Dedup ở collector cần có quy tắc rõ

Một bộ dedup có state có thể cần:

- **Key:** event ID, source ID + timestamp + content hash hoặc khóa khác có ý nghĩa.
- **Window:** khoảng thời gian mà hai lần xuất hiện được coi là duplicate.
- **Scope:** theo host, file, container, tenant hay toàn hệ thống.
- **State retention:** giữ dấu vết dedup trong bao lâu.
- **Overflow behavior:** xử lý khi cache/state đầy.
- **Late arrival:** event đến sau cửa sổ dedup có bị xem là mới không?

Không có một key/window phù hợp cho mọi loại logs. Nếu dùng content hash mà bỏ qua request ID hoặc attempt, những retry độc lập có thể bị xóa nhầm.

### 6.3. Không có bảo đảm exactly-once chỉ vì collector có retry

Trong pipeline phân tán, gửi lại sau timeout có thể gặp tình huống phía gửi không biết batch đầu tiên đã được backend chấp nhận hay chưa. Cần xem khả năng idempotency/dedup của toàn đường truyền và backend cụ thể. Không tuyên bố exactly-once nếu chưa có thiết kế, hợp đồng và kiểm thử chứng minh.

## 7. Multiline: ghép stack trace trước khi gửi tới Loki

Một stack trace thường bắt đầu bằng dòng có timestamp/level, sau đó là nhiều dòng không có timestamp. Nếu mỗi dòng được gửi riêng, query:

~~~logql
{service_name="checkout"} |= "SocketTimeoutException"
~~~

có thể tìm ra dòng Caused by, nhưng không dễ nhìn thấy dòng đầu mô tả event hoặc toàn bộ ngữ cảnh. Một cách xử lý là **multiline stage ở collector** để ghép nhiều physical lines thành một log entry.

### 7.1. Quy tắc firstline

Multiline processor thường cần một biểu thức xác định **dòng bắt đầu event mới**. Ví dụ:

~~~regex
^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}
~~~

Ý nghĩa dự kiến: một dòng mở đầu bằng timestamp ISO-like sẽ bắt đầu một event; các dòng tiếp theo nối vào event đó cho đến khi gặp firstline mới hoặc đạt điều kiện flush.

Regex phải khớp format thật của ứng dụng. Nếu dùng regex quá rộng:

- Mỗi dòng có thể bị coi là event mới, stack trace vẫn tách rời.
- Một dòng bình thường có thể bị ghép vào event trước.
- Một dòng timestamp sai format có thể làm nhiều events dính thành một.

### 7.2. Tham số giới hạn cần hiểu

Các multiline stages thường có cấu hình tương đương:

- **firstline:** nhận diện đầu event.
- **max_wait_time:** thời gian chờ dòng tiếp theo trước khi flush event đang mở.
- **max_lines:** số physical lines tối đa được gom.
- **max_bytes hoặc giới hạn tương ứng:** giới hạn kích thước nếu stage/runtime hỗ trợ.

Tên và khả năng của tham số tùy agent/version. Cần cấu hình giới hạn để một event không giữ buffer vô thời hạn hoặc tạo một entry quá lớn.

### 7.3. Ví dụ cấu hình kiểu Promtail cho hệ thống hiện hữu

Đoạn sau minh họa một pipeline multiline theo cú pháp Promtail:

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - localhost
        labels:
          job: checkout
          service_name: checkout
          __path__: /var/log/checkout/app.log
    pipeline_stages:
      - multiline:
          firstline: '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}'
          max_wait_time: 3s
          max_lines: 128
~~~

Đây là ví dụ minh họa để hiểu **vị trí và vai trò** của multiline stage, không phải cấu hình production đầy đủ. Đường dẫn, labels, regex và giới hạn phải khớp môi trường thật. Khi vận hành một collector đời cũ, hãy kiểm tra vòng đời hỗ trợ và kế hoạch chuyển đổi phù hợp.

### 7.4. Ví dụ khái niệm với Grafana Alloy

Trong pipeline `loki.process` của Grafana Alloy, có thể cấu hình stage multiline theo cấu trúc tương tự:

~~~hcl
loki.process "checkout" {
  stage.multiline {
    firstline     = "^\\d{4}-\\d{2}-\\d{2}T"
    max_wait_time = "3s"
    max_lines     = 128
  }
}
~~~

Đoạn HCL chỉ minh họa stage; một pipeline thực cần receiver/source, relabeling và `forward_to` phù hợp. Kiểm tra schema đúng phiên bản Alloy đang triển khai.

### 7.5. Multiline khác line wrapping trong Grafana

| Cơ chế | Thực hiện ở đâu | Tác động |
| --- | --- | --- |
| **Multiline processing** | Collector/agent trước khi push | Nhiều physical lines được ghép thành một log entry |
| **Line wrapping** | Logs visualization trong Grafana | Một entry dài được xuống dòng để dễ đọc |
| **Expand/collapse entry** | Giao diện Grafana | Mở rộng nội dung đang được hiển thị |
| **Show context** | Explore/Logs experience khi data source hỗ trợ | Lấy thêm entries lân cận để điều tra |

Bật line wrapping **không ghép** năm log entries thành một event. Ngược lại, multiline collector có thể gửi một entry chứa ký tự newline; Grafana vẫn cần hiển thị/expand để người đọc xem hết.

## 8. Multiline sai có thể làm mất ranh giới event

Giả sử firstline regex chỉ nhận timestamp ISO:

~~~regex
^\d{4}-\d{2}-\d{2}T
~~~

Nhưng ứng dụng lại ghi dòng bắt đầu bằng:

~~~text
2026/12/08 13:00:00 ERROR payment failed
~~~

Regex không nhận ra dòng bắt đầu event. Các dòng tiếp theo có thể bị ghép vào một buffer cũ hoặc flush theo timeout/limit. Kết quả có thể tạo một entry chứa nhiều sự kiện.

### 8.1. Các dấu hiệu multiline sai

- Một log entry có kích thước lớn bất thường.
- Nội dung của hai requests xuất hiện trong cùng một entry.
- Dòng đầu không có timestamp/level dù ứng dụng đã ghi.
- Stack trace bị cắt ở `max_lines` hoặc giới hạn kích thước.
- Log chỉ xuất hiện sau `max_wait_time` dù ứng dụng đã ghi trước đó.
- Các entries khác nhau có cùng timestamp do timestamp stage áp dụng cho cả event.

### 8.2. Kiểm tra bằng mẫu dữ liệu thật

Lấy một đoạn log đại diện gồm:

1. Event bình thường một dòng.
2. Stack trace có nhiều dòng.
3. Event tiếp theo đến ngay sau stack trace.
4. Event có dòng đầu không đúng format chuẩn.
5. Event dài hơn `max_lines` hoặc giới hạn byte dự kiến.

Kiểm tra collector output trước khi gửi Loki và kết quả sau khi truy vấn. Không chỉ test một stack trace ngắn rồi cho rằng mọi loại exception đều được ghép đúng.

### 8.3. Không gom mọi dòng không có timestamp thành một event

Một ứng dụng có thể ghi log debug nhiều dòng, JSON pretty-print, SQL hoặc payload. Regex firstline phải phù hợp định dạng event. Nếu tất cả dòng không có timestamp đều nối vào event trước, một lỗi parser có thể tạo một entry chứa nhiều sự kiện không liên quan.

Với JSON logs, ưu tiên **mỗi event là một JSON object trên một dòng** nếu ứng dụng có thể cấu hình. Điều này thường dễ parse, stream và query hơn JSON pretty-print nhiều dòng.

## 9. Timestamp: event time khác ingestion time

Khi một log entry xuất hiện ở Loki, có ít nhất hai khái niệm thời gian:

- **Event timestamp / event time:** thời điểm sự kiện thực sự xảy ra theo ứng dụng hoặc nguồn.
- **Ingestion/arrival time:** thời điểm collector/backend nhận hoặc xử lý log.

Ví dụ:

~~~text
Event xảy ra:         13:00:00
Collector giữ buffer: 13:00:00 → 13:05:00
Loki nhận entry:      13:05:00
Timestamp trong log:  13:00:00
~~~

Nếu pipeline dùng timestamp bên trong log, Grafana thường định vị entry theo **event timestamp**. Khi người trực xem Last 5 minutes lúc 13:05, entry có timestamp 13:00 có thể nằm ngay biên hoặc ngoài khoảng tùy điều kiện query/time range, dù vừa được ingest.

### 9.1. Vì sao log đến muộn?

- Collector buffer khi mạng/backend không sẵn sàng.
- Batch retry sau timeout.
- File được đọc lại sau khi agent restart hoặc positions được phục hồi.
- Ứng dụng flush log muộn hoặc ghi ra file theo batch.
- Clock của host/container lệch.
- Pipeline parse timestamp hoặc timezone sai.
- Một hệ thống xử lý bất đồng bộ phát event có timestamp nghiệp vụ cũ.
- Log được replay/backfill sau một sự cố.

### 9.2. Timestamp được chọn từ đâu?

Một pipeline có thể dùng:

1. Timestamp từ payload/log line.
2. Timestamp do collector ghi nhận khi đọc.
3. Timestamp do runtime/container cung cấp.
4. Timestamp fallback khi parse thất bại.

Không mặc định Grafana nhìn thấy timestamp trong message là timestamp đã được Loki sử dụng để index/query. Kiểm tra **timestamp metadata của entry** và cấu hình stage timestamp thực tế.

### 9.3. Timezone và clock skew

Chuỗi `2026-12-08T13:00:00+07:00` và `2026-12-08T06:00:00Z` biểu diễn cùng một thời điểm. Nếu timezone bị parse sai hoặc offset bị bỏ, log có thể lệch nhiều giờ.

Kiểm tra:

- Timezone/offset trong format timestamp.
- Host/container có đồng bộ thời gian (NTP/chrony hoặc cơ chế tương đương) không.
- Timestamp parser có xử lý đúng định dạng và độ chính xác không.
- Có fallback timestamp nào được dùng khi parse lỗi không.
- Grafana timezone đang hiển thị local hay UTC; đổi cách hiển thị không sửa timestamp nguồn.

## 10. Dữ liệu đến muộn trong Loki và Grafana

Loki lưu log entries với timestamps do pipeline gửi tới. Khi entry đến sau khi một dashboard đã truy vấn khoảng thời gian tương ứng, **lần truy vấn cũ không tự thay đổi**. Người dùng cần truy vấn lại hoặc refresh để thấy dữ liệu mới được ingest.

Ví dụ:

~~~text
13:00:00  Event xảy ra
13:00:10  Dashboard truy vấn Last 15 minutes
13:05:00  Entry đến Loki với timestamp 13:00:00
13:05:10  Dashboard chưa refresh → màn hình vẫn là kết quả cũ
13:06:00  Refresh/re-run cùng time range → entry có thể xuất hiện
~~~

### 10.1. Late arrival khác time range sai

Nếu người dùng đang xem Last 5 minutes ở 13:06, entry event time 13:00 có thể nằm ngoài khoảng. Dù nó vừa được ingest lúc 13:05, Grafana không nhất thiết hiển thị nó vì **query chọn theo timestamp của entry**, không mặc định theo thời gian nhận.

### 10.2. Loki có giới hạn dữ liệu cũ/không theo thứ tự

Khả năng chấp nhận entries đến không theo thứ tự, độ trễ tối đa, giới hạn sample cũ và cách xử lý batch phụ thuộc **phiên bản Loki, cấu hình limits và tenant**. Một entry quá cũ có thể bị từ chối hoặc xử lý theo chính sách của hệ thống.

Không dùng một con số “late window” chung cho mọi cluster. Kiểm tra:

- Loki distributor/ingester logs và metrics.
- Cấu hình giới hạn tuổi log cũ và out-of-order writes.
- Tenant-specific limits nếu có.
- Timestamp của entry so với thời điểm ingest.
- Response lỗi khi push batch và hành vi retry của collector.

### 10.3. Backfill và replay

Nếu replay logs cũ để điều tra, hãy tách **event timestamp gốc** và thời điểm replay. Dùng nhãn/metadata nguồn phù hợp để biết đây là backfill khi cần; tránh đổi event timestamp thành “now” chỉ để làm log xuất hiện trong dashboard hiện tại vì sẽ phá vỡ dòng thời gian sự cố.

## 11. Timestamp stage và lỗi parse

Một collector có thể parse timestamp từ log line:

~~~text
2026-12-08T13:00:00.100+07:00 ERROR payment failed
~~~

Nếu parser kỳ vọng UTC không offset hoặc format khác, timestamp có thể parse thất bại. Hành vi fallback phụ thuộc pipeline; log vẫn có thể được gửi với timestamp collector hoặc bị xử lý theo chính sách stage.

### 11.1. Kiểm tra các trường hợp

| Input | Điều cần xác minh |
| --- | --- |
| ISO 8601 có Z | Parser hiểu UTC đúng |
| ISO 8601 có +07:00 | Parser giữ offset |
| Timestamp có nanoseconds | Độ chính xác và format hỗ trợ |
| Timestamp không có timezone | Quy ước timezone mặc định |
| Timestamp rỗng/sai format | Fallback hoặc parse error |
| Timestamp tương lai | Giới hạn chấp nhận và đồng hồ nguồn |
| Timestamp rất cũ | Chính sách reject/accept và tenant limits |

### 11.2. Không dùng message text làm bằng chứng timestamp metadata

Một log line có thể chứa chuỗi 13:00:00 nhưng entry metadata lại mang timestamp 13:05 do collector gán. Logs visualization có thể hiển thị time từ metadata hoặc trường parsed tùy cách cấu hình. Kiểm tra **thời gian của entry** và trường JSON trong body riêng biệt.

### 11.3. Parse lỗi có thể làm query/filter sai

Nếu pipeline parse JSON timestamp thất bại, LogQL parser có thể gắn lỗi parse vào kết quả theo cơ chế của Loki. Khi cần debug, kiểm tra error labels như `__error__` theo cú pháp LogQL và phiên bản; không lọc bỏ chúng ngay nếu mục tiêu là phát hiện parser đang lỗi.

## 12. LogQL: kiểm tra duplicate và multiline

LogQL giúp lọc streams, lọc nội dung và parse fields. Nó **không tự biến một tập entries thành event duy nhất** nếu không có một phép xử lý/định danh phù hợp.

### 12.1. Xem entries của một service

~~~logql
{service_name="checkout",environment="production"}
~~~

Query này chọn log streams theo labels. Dùng nó làm baseline trước khi thêm bộ lọc nội dung hoặc parser.

### 12.2. Tìm log lỗi

~~~logql
{service_name="checkout",environment="production"} |= "ERROR"
~~~

`|= "ERROR"` lọc **nội dung log line** có chuỗi ERROR. Nếu multiline đã được ghép thành một entry, dòng đầu hoặc nội dung bất kỳ trong entry có thể làm query khớp theo nội dung entry; nếu chưa ghép, một stack trace có thể tạo nhiều entries khác nhau.

### 12.3. Parse JSON để xem event ID

~~~logql
{service_name="checkout",environment="production"}
  | json
  | event_id != ""
~~~

Đây là ví dụ với log JSON có field `event_id`. Parser `json` trích field cho pipeline filter; cú pháp cụ thể cần phù hợp schema thực tế. Nếu event_id chỉ nằm trong body nhưng parser không chạy hoặc field tên khác, filter có thể trả rỗng.

### 12.4. Đếm log lines theo service

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production",service_name=~"checkout|payment"} |= "ERROR" [5m]
  )
)
~~~

Đây là **số log entries khớp trong cửa sổ 5 phút**, không phải số event duy nhất hay số HTTP requests thất bại. Nếu một lỗi bị gửi hai lần, count có thể tăng hai lần.

### 12.5. Kiểm tra parser error

~~~logql
{service_name="checkout"}
  | json
  | __error__ != ""
~~~

Ví dụ này minh họa cách tìm entries mà JSON parser gắn error label. Tên/behavior của pipeline error labels và điều kiện filter cần được xác minh với phiên bản Loki. Đừng loại `__error__` trước khi xác định tại sao parse thất bại.

### 12.6. Query không tự deduplicate theo event ID

Nếu hai entries có cùng `event_id`, query trên có thể vẫn trả hai entries. Parse field và filter không đồng nghĩa với distinct count. Nếu cần số event duy nhất, phải có thiết kế dedup ở nguồn/pipeline hoặc hệ thống phân tích có phép distinct phù hợp, đồng thời giữ khả năng điều tra các lần gửi lặp.

## 13. Tại sao không nên dùng high-cardinality labels để sửa duplicate?

Một giải pháp có vẻ dễ là đưa `request_id` hoặc `event_id` thành stream label để query từng event. Cách này có thể tạo một stream cho gần như mỗi request.

Hệ quả:

- Số stream tăng nhanh.
- Index và chi phí metadata tăng.
- Query theo labels trở nên khó quản lý.
- Dữ liệu nhạy cảm có thể bị lộ qua labels/URLs/metrics.
- Dashboard variable liệt kê event IDs trở nên khổng lồ.

Thay vào đó:

- Dùng labels ổn định, ít biến động như service/environment/cluster/namespace.
- Giữ event ID trong log body hoặc structured metadata khi được hỗ trợ.
- Parse event ID trong LogQL để điều tra một mẫu cụ thể.
- Nếu cần dedup theo ID ở collector, giữ state ở lớp có khả năng thực hiện đúng và ghi rõ window.

**Không thêm nhãn chỉ để làm cho Grafana dễ tìm một event đơn lẻ.**

## 14. Dữ liệu đến muộn ảnh hưởng cảnh báo và SLO ra sao?

Một dashboard có thể được refresh sau khi log đến muộn và hiển thị event ở timestamp quá khứ. Điều đó **không bảo đảm alert đã phát ra đúng lúc sự kiện xảy ra**.

### 14.1. Dashboard query lại và alert evaluation khác nhau

- Dashboard query theo thao tác người dùng/refresh interval.
- Alert rule đánh giá theo lịch, cửa sổ và trạng thái riêng.
- Một alert đã được đánh giá ở thời điểm trước không mặc định được tính lại như thể log đến đúng hạn.
- Late logs có thể làm thay đổi kết quả truy vấn quá khứ khi chạy lại, nhưng không tự tạo notification hồi tố.

### 14.2. Chọn cửa sổ quan sát có tính đến độ trễ

Nếu pipeline thường có độ trễ ingest, một panel “log errors trong 5 phút gần nhất” có thể tạm thời thiếu entries. Cần đo **ingestion lag** và quyết định:

- Dashboard có cần một cửa sổ trễ an toàn (ví dụ xem dữ liệu đến một vài phút trước) không?
- Có panel riêng cho pipeline lag/collector health không?
- Có cách phát hiện batch bị retry hoặc bị từ chối không?
- SLO/alert có dựa vào metrics request trực tiếp thay vì logs có độ trễ không?

Không tăng time range tùy tiện để che pipeline chậm. Một cửa sổ dài hơn thay đổi semantics của phép đếm và có thể làm trễ phát hiện sự cố.

### 14.3. Định nghĩa SLO từ nguồn phù hợp

Nếu SLO là tỷ lệ HTTP requests thành công, metric counter đã instrument đúng thường phù hợp hơn việc đếm log ERROR. Logs có thể thiếu, trùng, bị sampling hoặc đến muộn. Có thể dùng logs làm **bằng chứng điều tra**, nhưng phải nêu rõ giới hạn nếu dùng chúng để tính chỉ số vận hành.

## 15. Grafana Logs visualization: sắp xếp, expand và giới hạn

Logs visualization có thể trình bày nhiều entries theo thời gian, cho phép người dùng xem labels, nội dung, thời điểm và chi tiết theo khả năng của phiên bản.

### 15.1. Sort direction

Một số giao diện cho phép xem entries mới nhất trước hoặc cũ nhất trước. Khi kiểm tra late arrival:

- Xác nhận sort direction.
- Đặt time range đủ rộng để chứa event timestamp.
- Refresh/re-run query sau khi collector gửi xong.
- Kiểm tra timestamp metadata chứ không chỉ chuỗi giờ trong message.

Log cũ có thể nằm sâu dưới danh sách nếu kết quả được sắp theo thời gian; không kết luận nó không tồn tại chỉ vì đang nhìn đầu trang.

### 15.2. Line limit và query limit

Một panel chỉ hiển thị một số lượng entries giới hạn. Giới hạn có thể nằm ở query editor, datasource, Loki API hoặc UI. Nếu có hàng nghìn dòng, việc chỉ nhìn một phần kết quả không chứng minh backend chỉ lưu từng ấy dòng.

Kiểm tra:

- Query limit/line limit.
- Pagination hoặc cơ chế load thêm nếu được hỗ trợ.
- Query range và sort direction.
- Có nhiều streams/labels khiến kết quả bị chia trang không.

### 15.3. Expand entry khác multiline collector

Nếu một entry chứa newline, UI có thể cho expand/collapse. Nếu mỗi stack frame là entry riêng, expand một entry không thể tự ghép các entries lân cận thành cùng event. Cần sửa collector pipeline hoặc dùng context view khi điều tra.

### 15.4. Show context

Một số Logs/Explore experiences có thể cho lấy entries lân cận của một log line. Context hữu ích để xem dòng trước/sau, nhưng không thay thế việc group multiline ở nguồn và không bảo đảm những entries đó thuộc cùng một request. Kiểm tra stream labels, timestamp và event ID.

## 16. Quy trình điều tra duplicate

Khi người trực thấy một lỗi xuất hiện 20 lần, hãy thực hiện:

1. **Chọn một mẫu cụ thể:** ghi timestamp, stream labels, message và event/request ID nếu có.
2. **Tắt UI dedup:** xem các entries riêng biệt trong phạm vi được phép.
3. **So timestamp và labels:** cùng pod/container/file hay khác nguồn?
4. **So event ID:** cùng ID hay chỉ cùng message?
5. **Kiểm tra ứng dụng:** có retry và ghi log mỗi lần thử không?
6. **Kiểm tra collector topology:** có nhiều agents đọc cùng file hoặc forwarding hai nhánh không?
7. **Kiểm tra retry/ingestion:** batch nào được gửi lại, có timeout/response lỗi không?
8. **Kiểm tra query:** dashboard có hợp nhất nhiều queries hoặc hai data sources không?
9. **Đo lại count:** so số entries trong LogQL với số nhóm hiển thị sau dedup.
10. **Chọn nơi sửa:** app, collector, pipeline hoặc chỉ visualization nếu mục tiêu là giảm nhiễu.

### 16.1. Dấu hiệu để phân biệt

| Bằng chứng | Giả thuyết mạnh hơn |
| --- | --- |
| Cùng event ID, cùng timestamp, cùng labels, xuất hiện hai lần | Duplicate do forwarding/retry hoặc replay |
| Cùng message, khác request ID | Nhiều requests thật có cùng thông báo |
| Cùng event ID, labels khác nhau | Nhiều collectors/replicas hoặc fan-out |
| Nhiều lần attempt tăng dần | Retry nghiệp vụ, không nên gộp thành một lần |
| Một query trả một bản, dashboard hiện hai | Query merge/transformation/UI hoặc hai queries |
| Explore một data source trả hai bản | Entries đã có ở backend hoặc backend response |

Không có một bằng chứng đơn lẻ luôn chứng minh nguyên nhân; cần đối chiếu source và pipeline.

## 17. Quy trình điều tra log nhiều dòng

1. Chọn một stack trace thật, đã được phép sử dụng.
2. Xem raw output ở nguồn hoặc collector trước multiline.
3. Xác định dòng đầu của event và quy luật các dòng tiếp theo.
4. Kiểm tra firstline regex có khớp mọi loại log event không.
5. Kiểm tra max_wait_time, max_lines và giới hạn bytes.
6. Xác nhận collector đang dùng đúng pipeline và đúng source.
7. Push vào Loki ở môi trường thử, query bằng stream labels.
8. Xem một entry có chứa newline hay nhiều entries độc lập.
9. Thử một event kế tiếp đến sát event trước để kiểm tra ranh giới.
10. Thử event malformed, event quá dài và event đến chậm.
11. Kiểm tra parser JSON/regex phía LogQL không làm mất message.
12. Chỉ triển khai sau khi xác nhận không ghép hai requests thành một entry.

### 17.1. Bảng kiểm thử multiline

| Test case | Kết quả mong đợi |
| --- | --- |
| Event một dòng có timestamp | Một entry |
| Stack trace nhiều dòng | Một entry chứa đầy đủ các dòng thuộc cùng event |
| Event kế tiếp có firstline hợp lệ | Entry mới bắt đầu, không dính event trước |
| Một dòng continuation đến chậm | Được ghép nếu nằm trong wait window, nếu không thì theo chính sách flush |
| Event vượt max_lines | Có hành vi cắt/flush được xác định, không buffer vô hạn |
| Dòng đầu malformed | Có fallback/metric lỗi rõ; không âm thầm ghép sai hàng loạt |
| JSON pretty-print nhiều dòng | Được xử lý theo định dạng đã thiết kế hoặc chuyển sang JSON một dòng |

## 18. Quy trình điều tra dữ liệu đến muộn

Khi log event time 13:00 nhưng xuất hiện trong Grafana lúc 13:05:

1. **Ghi hai thời điểm:** event timestamp và thời điểm collector/backend nhận nếu quan sát được.
2. Kiểm tra timezone và clock của host/container.
3. Xem collector có buffer, queue hoặc retry không.
4. Kiểm tra response khi push batch; có log rejected/too old/out of order không.
5. Xem pipeline timestamp stage đã parse đúng chưa.
6. Chạy lại cùng LogQL trong **absolute time range** chứa event time.
7. Kiểm tra query limit, sort direction và tenant.
8. Refresh panel/Explore sau khi entry được ingest.
9. Đo ingestion lag trên nhiều entries, không chỉ một ví dụ.
10. Xác định alert/SLO có bị ảnh hưởng bởi độ trễ và chọn nguồn metric phù hợp.

### 18.1. Bảng chẩn đoán

| Quan sát | Nguyên nhân có thể | Phép kiểm tra |
| --- | --- | --- |
| Log chỉ xuất hiện sau refresh | Query cũ đã chạy trước lúc ingest | Re-run cùng absolute range |
| Log có timestamp cũ | Event time khác arrival time | Kiểm tra timestamp metadata |
| Log lệch nhiều giờ | Timezone/clock skew/parser | So UTC, offset và NTP |
| Log bị từ chối khi push | Quá cũ, out of order hoặc limits | Distributor/ingester errors, tenant config |
| Log nằm ngoài Last 5 minutes | Event time ở ngoài range | Chọn time range rộng hơn |
| Log có ở Explore nhưng không ở panel | Filter, variable, limit hoặc transformation | So query nội suy |
| Chỉ thấy một phần entries | Line/query limit hoặc pagination | Kiểm tra limits và load thêm |
| Log mới hơn nhưng nằm dưới | Sort direction | Sắp xếp theo thời gian |

### 18.2. Late data có thể sửa kết quả lịch sử

Một query LogQL chạy lúc 13:01 có thể đếm 5 entries trong cửa sổ 13:00–13:01. Sau khi 3 entries đến muộn với timestamp trong cửa sổ đó, chạy lại query lúc 13:06 có thể cho kết quả 8.

Đó là **kết quả truy vấn quá khứ thay đổi vì dữ liệu được bổ sung**, không nhất thiết là metric gốc đổi. Khi làm báo cáo sự cố, ghi rõ thời điểm truy vấn và thời điểm dữ liệu được ingest nếu độ trễ quan trọng.

## 19. Liên kết logs với metrics Prometheus và traces Tempo

Logs là một phần của observability; duplicate/multiline/late arrival ảnh hưởng trực tiếp việc đối chiếu với metrics và traces.

### 19.1. Metrics cho thấy sự kiện ở đâu

Ví dụ PromQL:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[5m]
  )
)
~~~

Query cho biết tốc độ HTTP 5xx theo service tại các bước đánh giá. Đây thường là tín hiệu để phát hiện bất thường; logs giúp hiểu message và dependency.

### 19.2. Loki cho biết chi tiết log

~~~logql
{environment="production",service_name="checkout"} |= "payment failed"
~~~

Nếu cùng một event được gửi lặp, LogQL có thể trả nhiều entries. Đối chiếu event ID, timestamp, pod và request ID trước khi đếm hoặc kết luận số lỗi.

### 19.3. Tempo cho biết trace nếu đã được lưu

~~~traceql
{ resource.service.name = "checkout" }
~~~

Nếu log có trace ID thật, mở trace tương ứng qua Grafana/Tempo theo cơ chế được cấu hình. Một trace có nhiều spans; số spans không bằng số requests. Sampling, retention và search limits cũng có thể làm trace không xuất hiện.

### 19.4. Không ghép log count với HTTP request count một cách máy móc

Một request có thể ghi nhiều log lines; một lỗi dependency có thể ảnh hưởng nhiều requests; một log entry có thể được gửi hai lần. Vì vậy:

- **HTTP request count/error rate:** ưu tiên metric counter được instrument đúng.
- **Log line count:** số entries khớp LogQL.
- **Distinct request/event count:** cần định danh và cách deduplicate có định nghĩa.
- **Trace count:** số traces được trả về trong điều kiện search; không tự là tổng traffic.

## 20. Dashboard design cho duplicate, multiline và late arrival

Một dashboard logs hữu ích nên giúp người trực biết **đang xem raw hay deduplicated**, có bao nhiêu kết quả và phạm vi timestamp nào.

### 20.1. Bố cục gợi ý

~~~text
Logs – Checkout production
  Environment | Service | Cluster | Time range

  [Log ingestion lag] [Entries/min] [Parser errors]

  [Logs – raw entries]
  [Logs – deduplicated view (nếu hỗ trợ)]

  [Multiline / stack trace details]
  [Related metrics and trace links]
~~~

Các panel tổng hợp cần title nói rõ đơn vị:

- “Log entries/min” không phải “requests/min”.
- “Số entries sau query” không phải “số events duy nhất”.
- “Ingestion lag” phải có cách tính từ hai timestamp thực.

### 20.2. Không giấu duplicate mà không để lại đường kiểm tra

Nếu dùng UI dedup:

- Nêu rõ chế độ dedup trong mô tả hoặc tên panel.
- Cung cấp cách xem raw entries.
- Không dùng kết quả hiển thị đã dedup để làm số liệu chính thức nếu chưa xác minh phép đếm.
- Giữ request/event ID hoặc labels cần thiết cho điều tra, nhưng tránh high-cardinality indexed labels.

### 20.3. Multiline phải giữ được ngữ cảnh

Logs panel cần đủ chiều rộng, line wrapping hoặc expand để đọc stack trace. Nhưng **đừng phụ thuộc UI wrap** để khôi phục ranh giới event đã mất ở collector. Nếu pipeline gửi từng dòng độc lập, hãy ghi rõ cách điều tra context hoặc sửa pipeline.

### 20.4. Late arrival cần hiển thị độ trễ

Nếu ingestion lag thường xuyên, một panel riêng theo dõi pipeline health giúp người trực không diễn giải thiếu logs thành hệ thống không lỗi. Có thể dùng metric từ collector/Loki hoặc timestamps event/arrival nếu pipeline cung cấp; không tự dựng ingestion lag chỉ từ timestamp trong message nếu không có arrival timestamp độc lập.

## 21. Các lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Bật Exact dedup rồi coi số hiển thị là số events | Bỏ qua duplicates ở backend hoặc retry thật | So raw query, event ID và nguồn |
| Dùng Numbers/Signature cho latency/ID quan trọng | Gộp các giá trị khác nhau | Chọn mode theo mục tiêu, xem raw |
| Hai agents tail cùng file | Entries bị gửi trùng | Sửa ownership/discovery |
| Nhầm retry nghiệp vụ với duplicate collector | Mất thông tin attempt | Giữ request ID/attempt và semantics |
| Đưa request_id thành stream label | Cardinality tăng mạnh | Giữ trong body/structured metadata |
| Không dùng multiline stage cho stack trace | Mỗi frame thành entry riêng | Group ở collector trước push |
| Regex firstline quá rộng | Ghép hai event thành một | Kiểm thử regex trên log thật |
| max_wait_time quá ngắn | Stack trace bị cắt thành nhiều entries | Đo khoảng cách dòng và điều chỉnh |
| max_wait_time quá dài | Log đầu event xuất hiện trễ | Cân bằng độ trễ và completeness |
| max_lines quá nhỏ | Entry bị cắt | Đặt giới hạn theo event lớn nhất hợp lý |
| Bật line wrap và nghĩ đã xử lý multiline | Entries vẫn tách rời | Phân biệt UI wrap với ingestion stage |
| Parser JSON sau multiline nhưng input sai format | Field thiếu hoặc parse error | Xác minh raw entry và parser |
| Timestamp stage sai timezone | Log lệch nhiều giờ | Kiểm tra format, offset, clock |
| Chỉ xem Last 5 minutes khi logs đến muộn | Không thấy event có timestamp cũ | Dùng absolute range hoặc khoảng rộng hơn |
| Cho rằng refresh tự lấy lại dữ liệu cũ | Dashboard vẫn giữ kết quả query trước | Re-run cùng range và xác minh ingest |
| Không kiểm tra Loki rejection/limits | Log bị từ chối mà không biết | Xem collector/distributor/ingester logs |
| Dùng LogQL Count làm số request | Sai ngữ nghĩa do nhiều logs/request | Dùng metric hoặc event ID đúng |
| Dedup raw logs ở collector bằng content hash đơn giản | Xóa nhầm retry/event khác | Thiết kế key/window theo nghiệp vụ |
| Chỉ xem deduplicated panel | Mất bằng chứng nguồn | Giữ raw view hoặc Explore link |
| Xem trace search count là request count | Sampling/limits làm sai số | Dùng metric request chuẩn |
| Không ghi thời điểm query khi làm incident report | Kết quả lịch sử khó tái hiện | Ghi event time, ingest time và query time |

## 22. Bài thực hành có hướng dẫn

**Điều kiện:** Có Grafana, Loki và một collector hỗ trợ pipeline multiline; nếu có Prometheus/Tempo thì dùng thêm. Dữ liệu ví dụ có thể được tạo trong môi trường lab riêng. Không đưa log nhạy cảm, token hoặc dữ liệu cá nhân vào bài thực hành.

### Phần A — Nhận diện duplicate

1. Ghi một event giả định có `event_id` cố định và gửi hai lần trong môi trường lab.
2. Truy vấn raw bằng LogQL:

   ~~~logql
   {service_name="checkout",environment="lab"} |= "payment failed"
   ~~~

3. Ghi số entries raw, timestamps, labels và event ID.
4. Bật Exact dedup trong Logs/Explore nếu phiên bản hỗ trợ.
5. So số dòng được nhóm với số entries raw.
6. Đổi nội dung để hai entries chỉ khác số milliseconds; thử Numbers.
7. Đổi IP trong message; thử Signature nếu hỗ trợ.
8. Ghi rõ những thông tin nào bị che khi dedup.
9. Tắt dedup và xác minh raw entries vẫn còn trong kết quả.

### Phần B — Multiline stack trace

10. Tạo một event gồm một dòng đầu timestamp và ít nhất ba dòng stack trace.
11. Query trước khi bật multiline; ghi số entries và nội dung.
12. Cấu hình multiline firstline theo format của event lab.
13. Gửi lại một event khác, kiểm tra có đúng một entry chứa các dòng liên quan.
14. Gửi hai events sát nhau, xác minh không ghép nhầm.
15. Thử một dòng malformed và một event vượt giới hạn lines.
16. Kiểm tra max_wait_time, max_lines và log output của collector.
17. Thử line wrapping/expand trong Grafana và ghi rõ khác biệt với collector multiline.

### Phần C — Dữ liệu đến muộn

18. Tạo một log event với event timestamp lùi lại vài phút nhưng gửi tới Loki sau đó.
19. Chạy query cho Last 5 minutes trước khi gửi và ghi kết quả.
20. Gửi entry, chờ collector/backend xác nhận.
21. Re-run cùng absolute time range; xác nhận entry xuất hiện hay bị từ chối theo cấu hình lab.
22. Thử time range Last 5 minutes mới hơn event timestamp để thấy entry có thể nằm ngoài khoảng.
23. Kiểm tra timezone/UTC offset và timestamp metadata.
24. Nếu backend từ chối log quá cũ/out of order, ghi lại response và cấu hình limits liên quan; không tự tăng giới hạn production.

### Phần D — Đối chiếu metrics và traces

25. Nếu có Prometheus, so HTTP request/error counter với LogQL count; ghi rõ một bên là requests, một bên là log lines.
26. Nếu có trace ID trong log, mở trace tương ứng trong Tempo.
27. Ghi rõ trace search count có thể bị sampling/retention/limits ảnh hưởng.

### Bảng nghiệm thu

| Kiểm tra | Bằng chứng cần có | Kết quả |
| --- | --- | --- |
| Duplicate raw | Entries và event IDs trước dedup | PASS / FAIL / NOT TESTED |
| UI dedup | Exact/Numbers/Signature được kiểm tra nếu hỗ trợ | PASS / FAIL / NOT TESTED |
| UI không xóa raw | Query raw vẫn có entries | PASS / FAIL / NOT TESTED |
| Multiline | Stack trace được ghép đúng ranh giới | PASS / FAIL / NOT TESTED |
| Event boundary | Hai events liên tiếp không bị nối nhầm | PASS / FAIL / NOT TESTED |
| Multiline limits | Wait time/lines/size được thử | PASS / FAIL / NOT TESTED |
| Late arrival | Event time khác arrival/query time được xác minh | PASS / FAIL / NOT TESTED |
| Timestamp | Timezone/clock/parser được kiểm tra | PASS / FAIL / NOT TESTED |
| Loki limits | Log rejected/out-of-order được nhận diện | PASS / FAIL / NOT TESTED |
| Metrics correlation | Không nhầm log lines với requests | PASS / FAIL / NOT TESTED |
| Trace correlation | Trace ID thật và quyền Tempo được xác minh | PASS / FAIL / NOT TESTED |

## 23. Câu hỏi tự đánh giá

### Câu 1

Grafana Logs visualization gom 10 entries giống nhau thành một nhóm. Loki có còn 10 entries không?

**Gợi ý:** UI dedup chủ yếu thay đổi cách hiển thị; cần truy vấn raw để xác nhận dữ liệu ở backend.

### Câu 2

Một request có ba log lines ERROR cho ba lần retry. Có nên Exact dedup thành một entry không?

**Gợi ý:** Không mặc định. Attempt là thông tin vận hành; nếu mỗi lần retry có ý nghĩa riêng, phải giữ chúng.

### Câu 3

Tại sao không đưa request ID thành stream label để deduplicate?

**Gợi ý:** Cardinality tăng cao, index nặng và có thể làm lộ định danh; giữ trong body/structured metadata phù hợp hơn.

### Câu 4

Bật line wrapping trong Grafana có ghép các stack frames đã được gửi thành nhiều entries không?

**Gợi ý:** Không. Line wrapping chỉ đổi cách vẽ một entry; multiline processing cần xảy ra ở collector/agent trước khi gửi.

### Câu 5

Một event xảy ra lúc 13:00 nhưng tới Loki lúc 13:05. Vì sao panel Last 5 minutes có thể không hiện nó?

**Gợi ý:** Query thường lọc theo event timestamp; event 13:00 nằm ngoài cửa sổ mới hơn dù arrival time là 13:05.

### Câu 6

Tại sao query LogQL Count 300 không chứng minh có 300 HTTP requests lỗi?

**Gợi ý:** Một request có thể sinh nhiều log entries; duplicates và retries cũng làm count tăng.

### Câu 7

Khi một stack trace bị ghép nhầm hai requests, cần kiểm tra điều gì?

**Gợi ý:** Firstline regex, timestamp format, max_wait_time, max_lines, thứ tự dòng và pipeline collector.

### Câu 8

Một entry bị Loki từ chối vì timestamp cũ. Bật dedup trong Grafana có sửa được không?

**Gợi ý:** Không. Phải kiểm tra timestamp, ingestion limits, tenant policy và collector retry; UI chỉ hiển thị dữ liệu đã truy vấn được.

## 24. Checklist vận hành

- [ ] Đã phân biệt event, physical line, log entry, stream và rendered line.
- [ ] Đã xác định duplicate có phải cùng event ID hay chỉ giống message.
- [ ] Không gộp retry attempts có ý nghĩa thành một lỗi duy nhất.
- [ ] Đã kiểm tra topology agents/collectors và tránh tail cùng nguồn hai lần.
- [ ] Đã xác minh retry/forwarding và batch ingestion.
- [ ] UI dedup mode được ghi rõ; raw entries vẫn có đường kiểm tra.
- [ ] Không coi Exact/Numbers/Signature là backend dedup hoặc distinct event count.
- [ ] Không thêm request/event/trace IDs làm indexed labels cardinality cao.
- [ ] Multiline firstline regex khớp log format thật.
- [ ] max_wait_time, max_lines và giới hạn kích thước được thử trên events dài.
- [ ] Đã kiểm tra ranh giới giữa hai events liên tiếp và trường hợp malformed.
- [ ] Phân biệt collector multiline với Grafana line wrapping/expand/context.
- [ ] Event timestamp, ingestion time và query time được ghi riêng khi cần.
- [ ] Timezone, clock sync và timestamp parser được xác minh.
- [ ] Late/out-of-order/old samples được kiểm tra theo limits và tenant thực tế.
- [ ] Query limit, line limit, sort direction và pagination được hiểu đúng.
- [ ] LogQL count được đặt tên là log entries, không tự gọi là requests.
- [ ] Metrics Prometheus và traces Tempo được đối chiếu theo đúng semantics.
- [ ] Dashboard có chỉ báo ingestion lag/parser errors khi phù hợp.
- [ ] Quyền Loki/Grafana và dữ liệu nhạy cảm được kiểm soát ở backend.
- [ ] Những hành vi chưa thử được đánh dấu NOT TESTED, không ghi PASS.

## 25. Ghi nhớ

**Bản ghi trùng, log nhiều dòng và dữ liệu đến muộn là ba vấn đề khác nhau, dù chúng có thể cùng làm người trực đọc sai một sự cố.** Grafana có thể nhóm các dòng tương tự để giảm nhiễu, nhưng UI dedup không xóa dữ liệu ở Loki và không bảo đảm số lần event được ingest. Multiline phải ghép các physical lines thuộc cùng event ở collector trước khi push; line wrapping chỉ làm nội dung dễ đọc. Late arrival cần phân biệt event timestamp, ingestion time và query time, đồng thời kiểm tra timezone, buffering, retry và giới hạn Loki.

Khi số log lines thay đổi, hãy kiểm tra raw entries, event ID, stream labels và pipeline trước khi sửa panel. Khi stack trace bị tách, xác minh firstline và ranh giới event bằng dữ liệu thật. Khi log xuất hiện muộn, chạy lại cùng absolute time range và kiểm tra timestamp metadata. Dùng Prometheus để đo traffic/error theo semantics metric, Loki để đọc log entries và Tempo để mở trace thật nếu có; **đừng biến số dòng log, số lần hiển thị hoặc số traces tìm thấy thành số request duy nhất khi chưa có định nghĩa và bằng chứng phù hợp.**
