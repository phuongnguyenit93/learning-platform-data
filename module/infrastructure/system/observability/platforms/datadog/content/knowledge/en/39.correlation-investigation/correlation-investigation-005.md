# Dùng logs để kiểm tra lỗi cụ thể và dữ liệu thực thi

Trace có thể cho biết một lời gọi sang dependency kéo dài, nhưng chưa luôn giải thích cấu hình timeout đang được dùng, đã retry bao nhiêu lần hoặc nhánh xử lý nào được chọn. Logs giúp kiểm tra những chi tiết mà ứng dụng thực sự ghi lại trong lần thực thi đó.

Giá trị của log nằm ở ngữ cảnh và mức bằng chứng. Một dòng “timeout” cho biết thành phần ghi log đã quan sát điều gì; nó chưa tự chứng minh dependency chết hoặc database có lỗi. Để dùng logs trong Datadog, cần tìm đúng sự kiện, đọc các thuộc tính đã được parse, nối các bước liên quan và đối chiếu với trace hoặc metrics khi cần.

Bài học dùng `checkout-api` gọi `inventory-api` làm ví dụ. Request đặt hàng thất bại sau hai lần thử giữ hàng. Các tên, ID, timestamp và số liệu dưới đây là minh họa, không phải dữ liệu của một sự cố thật.

## 1. Đặt câu hỏi cụ thể trước khi tìm log

Một truy vấn hữu ích bắt đầu từ điều cần xác minh. “Tìm tất cả lỗi production” thường quá rộng; “request đặt hàng này đã dùng deadline nào và thất bại ở bước nào?” giúp chọn phạm vi rõ ràng hơn.

| Câu hỏi | Bằng chứng nên tìm |
| --- | --- |
| Lỗi cụ thể là gì? | Loại lỗi, message, stack hoặc error code đã được ghi |
| Lỗi xuất hiện ở đâu? | Service, version, host/pod, operation và logger |
| Lần thực thi nào? | Trace ID, request ID, job/message ID theo cơ chế của ứng dụng |
| Điều gì xảy ra trước lỗi? | Bước bắt đầu, nhánh lựa chọn, dependency call, retry |
| Ứng dụng dùng dữ liệu/cấu hình nào? | Những giá trị đã được ghi có chủ đích, như timeout hoặc rule-set version |
| Kết quả cuối là gì? | Log kết thúc, response, trạng thái tác vụ và bằng chứng liên quan |
| Lỗi có lặp theo một nhóm không? | Tập log tương tự theo version, region hoặc operation |

Không phải ứng dụng nào cũng ghi đủ các giá trị trong bảng. Nếu trường cần kiểm tra không tồn tại, kết luận phải phản ánh giới hạn đó. Không tái dựng một giá trị bí mật, payload hay trạng thái đã ghi vào database chỉ từ một message không liên quan.

Một phiếu đầu vào cho ví dụ:

```text
Service: checkout-api
Env: prod
Khoảng thời gian: 14:10–14:12 UTC+07:00
Operation cần kiểm tra: reserve_inventory
Request ID đã biết: req-demo-42
Triệu chứng: đặt hàng kết thúc bằng timeout
Câu hỏi: đã có retry và deadline thực tế nào được dùng?
```

Giữ thời gian và múi giờ khi chuyển từ trace, RUM hoặc một cảnh báo sang Logs Explorer. Để một khoảng nhỏ trước và sau request giúp đọc bước khởi đầu, retry và kết quả cuối; chỉ mở đúng thời điểm có dòng error có thể bỏ mất nguyên nhân gần nhất.

## 2. Hiểu log như một record có cấu trúc

Trong Datadog, một log có phần ngữ cảnh như service, host, container, version và phần nội dung gồm message cùng attributes được trích xuất hoặc bổ sung qua pipeline. Log side panel cho phép xem hai phần này. [Log Side Panel](https://docs.datadoghq.com/logs/explorer/side_panel/).

Ví dụ JSON mô phỏng một record kết thúc operation:

```json
{
  "timestamp": "2026-11-29T07:10:31.890Z",
  "service": "checkout-api",
  "env": "prod",
  "version": "checkout-2026.11.29.1",
  "status": "error",
  "message": "Inventory reservation failed after retries",
  "event": "inventory_reservation_failed",
  "operation": "reserve_inventory",
  "request_id": "req-demo-42",
  "attempt_count": 2,
  "duration_ms": 1890,
  "dependency": {
    "name": "inventory-api"
  },
  "error": {
    "kind": "DependencyTimeout",
    "message": "Reservation deadline exceeded"
  },
  "execution": {
    "timeout_ms": 900,
    "rule_set_version": "stock-policy-7"
  }
}
```

Đây là schema do ví dụ lựa chọn, không phải mẫu mà mọi integration tự sinh. Khi áp dụng, cần xác nhận các giá trị nằm ở attributes thực tế sau xử lý, và service/env/version đã được thu thập, chuẩn hóa theo cấu hình của tổ chức.

### 2.1. Phân biệt thông điệp, mức log và trạng thái nghiệp vụ

- `message` là lời mô tả do ứng dụng hoặc thành phần ghi log tạo ra.
- `status` là mức log được Datadog nhận diện, chẳng hạn info, warn hoặc error.
- `event` và `operation` trong ví dụ là attributes tùy chỉnh giúp phân loại diễn biến.
- `error.kind` và `error.message` mô tả lỗi mà record ghi nhận.
- `duration_ms` và `attempt_count` là dữ liệu số với ý nghĩa được nhóm quy định.

Một HTTP 500 không tự biến mọi record liên quan thành `status:error`. Một log error cũng không tự chứng minh request cuối thất bại: ứng dụng có thể xử lý lỗi rồi thành công ở lần thử tiếp theo. Cần đọc hợp đồng logging và kết quả cuối của operation.

### 2.2. Kiểu dữ liệu và đơn vị là một phần của bằng chứng

Trong JSON, `duration_ms: 1890` khác một chuỗi `duration_ms: "1890 ms"`. Để lọc hoặc phân tích số, cần biết kiểu đã được parse và đơn vị. Không so sánh `duration_ms` với một trường duration tính theo nanosecond mà không chuyển đổi.

Tương tự, `execution.timeout_ms` mô tả deadline ứng dụng ghi lại, còn `duration_ms` ở record cuối có thể là tổng operation gồm nhiều lần thử và khoảng chờ. Hai trường không bằng nhau chưa phải dữ liệu sai; cần biết mỗi trường đo phần nào.

Nếu log dùng tên khác nhau cho cùng ý nghĩa, Datadog có cơ chế attributes và aliasing để thống nhất quy ước. Khi điều tra, đọc giá trị đã được chuẩn hóa và nguồn gốc của nó thay vì tự đoán tên field. [Attributes and Aliasing](https://docs.datadoghq.com/logs/log_configuration/attributes_naming_convention/).

## 3. Tìm từ phạm vi rộng vừa đủ đến một thực thi

Chọn đúng organization, nguồn dữ liệu/index có quyền truy cập và khoảng thời gian trước khi xây query. Sau đó đi từ service tới error mẫu, rồi dùng ID để nối những record của cùng thực thi.

### 3.1. Tìm một mẫu lỗi

```text
env:prod service:checkout-api status:error
```

Nếu đã có mã request và trường đó được parse như ví dụ:

```text
env:prod service:checkout-api @request_id:"req-demo-42"
```

Để tìm loại sự kiện kết thúc đã được quy ước:

```text
env:prod service:checkout-api @event:inventory_reservation_failed
```

Trong Logs Explorer, reserved attributes như `service`, `status`, `host` không cần tiền tố `@`; attributes tùy chỉnh dùng `@`. Tìm attributes/tags không bắt buộc tạo facet; với điều kiện so sánh số cần cấu hình numeric facet phù hợp. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

Tên và giá trị trong query phải khớp dữ liệu thật. `@request_id` là tên của ví dụ; ứng dụng khác có thể dùng `request.id` hoặc một tên đã được alias. Dùng side panel của một record để thêm điều kiện theo thuộc tính thực tế sẽ ít sai hơn gõ theo trí nhớ.

### 3.2. Chọn cách tìm text đúng mục đích

Khi chưa biết field chứa lỗi, có thể dùng text để khám phá, rồi chuyển sang lọc attributes cụ thể khi đã xác định chúng.

```text
env:prod service:checkout-api timeout
```

Hoặc full-text trên các thuộc tính:

```text
env:prod service:checkout-api *:timeout
```

Free-text và full-text có phạm vi khác nhau; cú pháp full-text `*:` không dùng được trong mọi nơi như Live Tail hoặc các bộ lọc cấu hình pipeline/index. Giá trị attribute có ký tự đặc biệt nên được quote hoặc escape theo cú pháp. [Phạm vi text search và escaping](https://docs.datadoghq.com/logs/explorer/search_syntax/).

Không dùng một từ `timeout` để thay cho toàn bộ lỗi liên quan. Các record retry có thể ghi `deadline_exceeded`, còn kết quả cuối dùng một event name khác. Ngược lại, một message có chữ timeout có thể chỉ mô tả cấu hình được nạp, chưa có request nào thất bại.

### 3.3. Bỏ filter lỗi khi dựng lại thực thi

Sau khi tìm được `req-demo-42`, bỏ `status:error` để xem cả bước bắt đầu, warn retry và kết quả:

```text
env:prod service:checkout-api @request_id:"req-demo-42"
```

Nếu request ID được truyền thống nhất giữa các service, có thể mở rộng có chủ đích:

```text
env:prod @request_id:"req-demo-42"
```

Phải xác nhận quy ước ID trước khi dùng query thứ hai. Một số hệ thống cấp ID mới tại từng hop; một số ID chỉ duy nhất trong phạm vi service hoặc một khoảng thời gian. Không coi hai chuỗi giống nhau là bằng chứng toàn cục khi cơ chế tạo ID không bảo đảm điều đó.

## 4. Mở log mẫu và kiểm tra ngữ cảnh trước khi đọc nguyên nhân

Một record phù hợp query mới là điểm bắt đầu. Mở side panel để xác nhận service, version, host/container và các attributes bên trong. Có thể thêm các cột request ID, operation, event, attempt và duration vào danh sách để dễ đối chiếu các record trong tập nhỏ.

### 4.1. Xác nhận thời gian chính thức

Datadog chọn timestamp từ các trường được hỗ trợ hoặc từ date remapper; nếu không có timestamp phù hợp và không cấu hình trường riêng, thời điểm nhận log có thể trở thành thời gian của record. Vì vậy cần kiểm tra thời gian chính thức đang phản ánh event hay thời điểm nhận. [Log Date Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_date_remapper/).

Trong JSON ví dụ, `07:10:31.890Z` tương ứng `14:10:31.890` tại UTC+07:00. Không so trực tiếp với giờ local rồi kết luận log đến trước request bảy giờ.

Với queue hoặc buffering, log có thể đến Datadog trễ hơn thời điểm thực thi. Với nhiều máy, đồng hồ có thể lệch. Dùng ID, số thứ tự của operation nếu có và quan hệ trace để hỗ trợ dựng diễn biến; không xem thứ tự record xuất hiện trên màn hình là một thứ tự nhân quả toàn hệ thống.

### 4.2. Kiểm tra log đã được parse đủ chưa

Nếu record chỉ có một chuỗi JSON nằm trong `message`, các trường nhìn thấy trong chuỗi chưa chắc đã thành attributes có thể lọc. Nếu query `@request_id` không ra dữ liệu, mở record mẫu để xem cấu trúc thực tế trước khi đổi ID.

Datadog hỗ trợ kiểm tra parser bằng sample log. Khi cần sửa định dạng, nên xác nhận từng phần trích xuất như timestamp, mức log và trường cần dùng, thay vì tạo một biểu thức lớn rồi chỉ xem nó có khớp hay không. [Thực hành parsing log](https://docs.datadoghq.com/logs/guide/log-parsing-best-practice/).

Trong quá trình điều tra, ghi nhận vấn đề parsing nếu phát hiện; thay đổi pipeline là một công việc cấu hình cần phạm vi và mẫu xác minh riêng. Không thay hàng loạt parser chỉ để làm một query hiện tại có kết quả.

### 4.3. Đọc exception cùng dữ liệu đi kèm

Khi có stack trace, xác định loại exception, message, operation, nơi bắt lỗi và chuỗi exception được ghi. Một `DependencyTimeout` ở caller có thể là kết quả của deadline cục bộ. Nó chưa phân biệt được server chưa nhận request, server xử lý chậm, phản hồi bị trễ hay caller đã hết thời gian chờ.

Một frame ném lỗi cho biết vị trí phát hiện hoặc phát ra exception, chưa luôn là nơi tạo dữ liệu sai. Dòng cuối cùng của một chuỗi exception cũng không tự xác nhận nguyên nhân nghiệp vụ sâu nhất. Dùng stack để chọn chỗ kiểm tra, rồi đối chiếu đầu vào, cấu hình và kết quả thực thi đã có bằng chứng.

Nếu stack bị tách thành nhiều log, cần kiểm tra dữ liệu cùng nguồn/file và cơ chế multiline của đường thu thập. Đừng nối ngẫu nhiên hai phần stack từ các request đồng thời chỉ vì chúng đứng cạnh nhau.

### 4.4. Dùng View in context có giới hạn rõ ràng

**View in context** mở các log gần record được chọn, có thể gồm record không khớp query ban đầu, dựa trên ngữ cảnh như host, service, filename hoặc container. Nó hữu ích để tìm các thông điệp khởi đầu và kết thúc bị filter loại ra. [Xem log trong ngữ cảnh](https://docs.datadoghq.com/logs/explorer/side_panel/).

Các record gần nhau vẫn có thể thuộc nhiều request. Kiểm tra lại request/trace/operation ID trước khi đưa một dòng vào timeline. Nếu một pod xử lý hàng trăm request, “cùng pod” là phạm vi tìm kiếm, không phải định danh cùng thực thi.

## 5. Dựng timeline của request mẫu

Giả sử đã xác nhận các record sau cùng thuộc request `req-demo-42`. Bảng dùng thời gian tương đối từ lúc operation bắt đầu để dễ đọc:

| Mốc | Mức log | Event minh họa | Dữ liệu quan trọng |
| --- | --- | --- | --- |
| 0 ms | info | `reservation_started` | timeout mỗi lần thử: 900 ms, tối đa 2 lần |
| 2 ms | info | `dependency_call_started` | attempt 1, dependency inventory |
| 902 ms | warn | `dependency_attempt_timeout` | attempt 1, elapsed 900 ms |
| 930 ms | info | `dependency_retry_scheduled` | chuẩn bị attempt 2 |
| 980 ms | info | `dependency_call_started` | attempt 2 |
| 1.880 ms | warn | `dependency_attempt_timeout` | attempt 2, elapsed 900 ms |
| 1.890 ms | error | `inventory_reservation_failed` | attempt_count 2, tổng operation 1.890 ms |

Đây là timeline giả định được dựng từ những log mà ứng dụng đã chọn ghi. Trong hệ thống thật, chỉ đưa các dòng đã tìm thấy và đối chiếu; nếu thiếu bước retry scheduled, không điền nó như một sự kiện đã quan sát chỉ vì code có cơ chế retry.

### 5.1. Điều có thể xác nhận

Từ timeline này có thể ghi:

- Caller đã ghi hai lần thử gọi inventory trong cùng operation.
- Mỗi lần caller quan sát timeout ở deadline 900 ms.
- Operation kết thúc với event thất bại sau khoảng 1.890 ms.
- Tổng thời gian gồm nhiều lần thử và khoảng chuyển tiếp, không phải một lời gọi đơn dài 1.890 ms.

Chưa thể xác nhận:

- Inventory hoàn toàn không nhận request.
- Inventory đã hoặc chưa ghi dữ liệu giữ hàng.
- Database bị quá tải.
- Retry là nguyên nhân đầu tiên của sự cố.

Nếu caller timeout nhưng dependency vẫn hoàn tất sau đó, trạng thái nghiệp vụ cuối có thể cần được kiểm tra ở nguồn sở hữu. Một log “reservation started” không chứng minh giao dịch đã commit, và việc không tìm thấy “reservation succeeded” cũng không tự chứng minh rollback.

### 5.2. Phân biệt request, attempt và lỗi được log

Trong bảng có hai warn timeout và một error tổng kết. Đây là ba log liên quan tới một operation thất bại, không phải ba người dùng hoặc ba đơn hàng lỗi.

Một exception còn có thể được ghi ở nhiều tầng: HTTP client, service nghiệp vụ và handler. Trước khi tính phạm vi, xác định event nào đại diện cho kết quả cuối và ID nào đại diện cho đơn vị cần đếm. Nếu không có quy ước đó, số log error chủ yếu phản ánh cách logging, không phải một tỷ lệ lỗi nghiệp vụ đáng tin cậy.

## 6. Kiểm tra dữ liệu thực thi và giả thuyết

Logs hữu ích khi giúp phân biệt các lời giải thích cạnh tranh. Thay vì tìm một message khớp suy đoán sẵn có, lập các dấu hiệu cần thấy và dấu hiệu có thể bác bỏ giả thuyết.

| Giả thuyết | Bằng chứng log cần kiểm tra | Dữ liệu đối chiếu |
| --- | --- | --- |
| Bản mới dùng timeout thấp hơn | Deadline được ghi ở operation và version tương ứng | Hồ sơ cấu hình runtime, bản phát hành |
| Chỉ một nhánh xử lý lỗi | Rule-set hoặc feature flag đã chọn trong request | Nhóm request tương tự đi nhánh khác |
| Retry làm request kéo dài | Attempt, khoảng chờ và kết quả cuối | Trace waterfall và policy retry |
| Caller gửi dữ liệu không hợp lệ | Validation code và thông tin đầu vào tối thiểu đã được ghi | Hợp đồng API, lỗi nhận tại dependency |
| Một instance có cấu hình khác | Host/pod, version và dấu hiệu cấu hình | Nhóm instance bình thường |

Không dùng giá trị cấu hình hiện tại để khẳng định cấu hình của request xảy ra trước một lần thay đổi. Log ghi tại thời điểm thực thi có thể hỗ trợ điều đó nếu chứa giá trị cần kiểm tra; nếu không, phải đối chiếu lịch sử cấu hình hoặc artifact tương ứng.

### 6.1. Đầu vào và nhánh xử lý

Một log có `execution.rule_set_version=stock-policy-7` giúp biết phiên bản rule được chọn trong mẫu. Nó không cho biết toàn bộ nội dung rule trừ khi có nguồn tương ứng. Một log có `cart_item_count=4` không chứng minh danh sách item cụ thể hoặc giá trị tồn kho.

Nên kiểm tra những thuộc tính có thể giải thích hành vi: operation, nhánh chọn, số lượng phần tử, mã kết quả, timeout, attempt hoặc phiên bản cấu hình. Không cần ghi toàn bộ request/response để có khả năng điều tra. Nếu một thuộc tính không được ghi, đánh dấu là chưa biết thay vì dùng dữ liệu của request khác để lấp chỗ trống.

### 6.2. Lọc các record số để tìm mẫu tương tự

Khi các trường đã được parse kiểu số và được cấu hình numeric facet phù hợp, có thể dùng query minh họa:

```text
env:prod service:checkout-api @attempt_count:>=2 @duration_ms:>1500
```

Điều kiện này tìm record có dữ liệu tương ứng, không bảo đảm mọi record là lỗi. Có thể thêm event kết thúc mong muốn sau khi biết schema. Đơn vị 1.500 trong ví dụ là mili giây do tên trường quy định; không sao chép ngưỡng sang `duration` của nguồn khác mà chưa kiểm tra đơn vị.

### 6.3. Kiểm tra một mẫu bình thường

So sánh với request thành công cùng operation, env và cấu hình tương đương. Tìm khác biệt có ý nghĩa: cùng timeout nhưng một lần chỉ dùng attempt 1, hoặc cùng endpoint nhưng lỗi tập trung ở rule-set mới.

Giữ phạm vi so sánh rõ ràng. Một log thành công từ staging hoặc một endpoint đọc dữ liệu không đủ phủ định lỗi ở operation giữ hàng production. Nếu hai nhóm khác cả version, region và payload shape, cần tiếp tục tách nhỏ thay vì gán nguyên nhân cho biến đầu tiên nhìn thấy.

## 7. Đối chiếu với trace và metrics

Logs–traces correlation dựa vào trace ID/span ID cùng các thuộc tính như service, env và version được ghi, parse đúng. Datadog khuyến nghị cấu hình theo tracer/ngôn ngữ phù hợp để các giá trị được đưa vào log. [Kết nối logs và traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

Khi mở trace liên quan, đối chiếu hai lời gọi inventory và khoảng chờ với timeline log. Trace giúp xác nhận quan hệ gọi; log giúp giải thích attempt hoặc deadline mà span tổng quát chưa thể hiện. Nếu hai nguồn không khớp, kiểm tra ID, timestamp, phần instrument và ý nghĩa duration trước khi chọn một nguồn làm kết luận.

Không tự tạo trace ID cho log lịch sử hoặc thay ID để làm hai nguồn khớp. Nếu không có context đã được truyền, có thể dùng request ID hay dữ liệu điều phối khác với mức chắc chắn được ghi rõ.

Datadog cũng cho phép chuyển giữa log và metrics liên quan, chẳng hạn mở Metrics tab trong log panel. Cần kiểm tra đúng host/container hoặc service scope trước khi diễn giải. [Liên kết logs với metrics](https://docs.datadoghq.com/logs/guide/correlate-logs-with-metrics/).

Một metric pool wait tăng ở inventory có thể hỗ trợ giả thuyết chờ tài nguyên. Nhưng nếu log mẫu thuộc checkout và metric đang xem thuộc một host khác không nằm trên đường gọi, sự trùng thời gian là chưa đủ. Luôn nối lại service, instance và cửa sổ thời gian đang kiểm tra.

## 8. Từ lỗi cụ thể sang một mẫu cần điều tra

Sau khi hiểu một request, mới mở rộng để biết mẫu đó xuất hiện ở đâu và từ khi nào. Chọn event hoặc error kind ổn định thay vì một message chứa nhiều ID động.

Ví dụ:

```text
env:prod service:checkout-api @event:inventory_reservation_failed
```

Sau đó nhóm hoặc so sánh theo version, host/pod, region hoặc rule-set nếu những trường này có trong dữ liệu. Kiểm tra cả khoảng trước và trong sự cố để phân biệt mẫu mới xuất hiện với một thông điệp lâu nay đã có.

Datadog Patterns gom những log có nội dung tương tự và hỗ trợ mở các mẫu để xem record liên quan. Tính năng này hữu ích khi nhiều dòng nhiễu che mất nhóm lỗi khác; kết quả mẫu vẫn cần được đọc và xác nhận bằng log cụ thể. [Grouping Logs Into Patterns](https://docs.datadoghq.com/logs/explorer/analytics/patterns/).

### Không dùng log count làm số giao dịch thất bại một cách mặc định

Giả sử 50 request lỗi, mỗi request ghi hai warn timeout và một error tổng kết. Tập này có 150 record ở các mức được chọn. Nếu handler còn log lại exception, số dòng có thể tăng dù số request không đổi.

Muốn đo request lỗi từ log, phải xác định event kết thúc đại diện và cơ chế định danh đủ rõ. Nếu log bị sampling hoặc bị lọc theo mức, tập đó còn có thể thiếu. Dùng metrics hoặc nguồn nghiệp vụ thích hợp khi cần một mẫu số đáng tin cậy; log mẫu phục vụ giải thích diễn biến chứ không tự cung cấp toàn bộ tỷ lệ.

### Chọn một nhóm so sánh để tránh kết luận vội

Ví dụ lỗi tập trung trên `checkout-2026.11.29.1`, nhưng version đó cũng chỉ chạy ở một region. Chưa thể tách tác động của version khỏi region chỉ bằng bảng đếm. Kiểm tra phân bố lưu lượng, cấu hình, instance và request thành công trong nhóm đó trước khi gán nguyên nhân.

Khi thay đổi filter, ghi lại câu hỏi đang được đặt. Query theo `error.kind` trả lời nhóm exception; query theo event kết thúc trả lời một loại kết quả operation; query theo request ID trả lời diễn biến một thực thi. Chúng có thể trả các số lượng khác nhau mà không mâu thuẫn.

## 9. Khi không tìm thấy log hoặc dữ liệu bị thiếu

Không tìm thấy record trong query hiện tại chỉ có nghĩa record chưa xuất hiện trong tập dữ liệu mà query, thời gian và quyền hiện tại cho phép xem. Cần khoanh vùng đường dữ liệu trước khi kết luận ứng dụng không ghi hoặc lỗi không xảy ra.

```mermaid
flowchart LR
    A["Ứng dụng tạo log"] --> B["Collector / forwarder"]
    B --> C["Parsing và enrichment"]
    C --> D["Lưu giữ và phạm vi tìm kiếm"]
    D --> E["Query và quyền của người xem"]
```

Sơ đồ là cách phân lớp kiểm tra, không phải cam kết mọi hệ thống dùng cùng một collector hoặc kho lưu trữ.

| Kiểm tra | Câu hỏi cụ thể |
| --- | --- |
| Thời gian | Đang dùng giờ sự kiện hay giờ nhận, có sai múi giờ không? |
| Phạm vi nguồn | Đúng organization, env, service, index hoặc loại dữ liệu chưa? |
| Schema | ID có nằm trong attribute thật hay chỉ trong message? |
| Mức log | Ứng dụng có ghi mức đó và đường thu thập có giữ nó không? |
| Thu thập | Collector có đọc đúng file/container và gửi được không? |
| Xử lý | Parser/remapper có làm đổi tên, mức hoặc timestamp không? |
| Lưu giữ | Tập đang tìm có còn trong thời hạn, bị loại hoặc giới hạn quota không? |
| Quyền | Người điều tra có quyền nhìn thấy đúng nguồn log không? |

Datadog mô tả restriction query, quyền truy cập index, quota và sai lệch timestamp là các nguyên nhân thường gặp khi log không xuất hiện. Cần kiểm tra theo phạm vi nguồn bị ảnh hưởng, không mặc định yêu cầu mở rộng quyền cho mọi dữ liệu. [Logs Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/).

### 9.1. Phân biệt log đang đến với log lịch sử

Live Tail cho phép xem log streaming sau xử lý, bao gồm cả log được index và không được index. Khi lượng log khớp quá lớn, kết quả hiển thị có thể được sampling; nên thu hẹp query khi kiểm tra một nguồn. [Live Tail](https://docs.datadoghq.com/logs/explorer/live_tail/).

Thấy log mới trong Live Tail không chứng minh record lịch sử cần điều tra đã được giữ để tìm kiếm. Ngược lại, không thấy record cũ trong Live Tail là điều không giúp kết luận về lịch sử, vì đây là màn hình cho dữ liệu đang chảy vào.

Indexes cho phép phân tách retention, quota và phạm vi dữ liệu tìm kiếm. Kiểm tra lựa chọn index cùng chính sách lưu giữ khi query không có kết quả. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

Nếu tổ chức có archive hoặc kho dữ liệu khác cho khoảng cần điều tra, xác định phạm vi có thật và cách truy cập theo quy trình đã thiết lập. Không hứa có thể khôi phục mọi record: việc đó phụ thuộc dữ liệu đã được giữ ở đâu, có đầy đủ không và cơ chế tìm kiếm tương ứng.

### 9.2. Có trace ID nhưng không mở được trace

Logs và traces được lấy mẫu độc lập. Một log có thể chứa trace ID nhưng trace tương ứng không được nhận hoặc không được giữ, nên thiếu trace không tự chứng minh injection sai. [Lưu ý sampling khi nối logs và traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

Trong trường hợp này, vẫn có thể dùng ID đã ghi để tìm những log cùng context nếu dữ liệu đó còn được giữ. Ghi rõ trace chi tiết chưa có để đối chiếu; không biến một nhóm log cùng ID thành một trace hoàn chỉnh tự dựng.

### 9.3. Message hoặc stack bị cắt

Nếu chỉ thấy phần đầu exception hoặc thiếu thuộc tính, kiểm tra record nguồn, parsing, multiline và giới hạn kích thước trên đường gửi. Datadog có thể truncate log quá lớn; một message đã bị cắt không cung cấp bằng chứng rằng phần cuối không tồn tại ở nguồn. [Xử lý truncated logs](https://docs.datadoghq.com/logs/troubleshooting/).

Không giải quyết bằng cách mặc định ghi payload lớn hơn. Tách thông tin điều tra cần thiết thành trường có cấu trúc, giữ lỗi và context đủ dùng, rồi quản lý artifact lớn theo nhu cầu riêng.

## 10. Cải thiện logging sau khi xác định khoảng trống

Một cuộc điều tra có thể cho thấy thiếu attempt number, cấu hình deadline hoặc event kết thúc. Hãy biến khoảng trống thành một thay đổi cụ thể, kiểm tra được, thay vì bật debug cho toàn hệ thống vô thời hạn.

Ví dụ đề xuất cho `reserve_inventory`:

| Nhu cầu | Trường/sự kiện đề xuất của nhóm | Lý do |
| --- | --- | --- |
| Nối các bước của một operation | Request/operation ID theo quy ước | Phân biệt các thực thi đồng thời |
| Hiểu retry | Attempt và event bắt đầu/kết thúc phù hợp | Không nhầm tổng thời gian với một lần gọi |
| Xác định cấu hình | Deadline hoặc phiên bản cấu hình cần thiết | So sánh với artifact và thời điểm sự cố |
| Xác nhận kết quả | Event kết thúc và outcome | Phân biệt lỗi tạm thời với thất bại cuối |
| Nối sang telemetry khác | Trace context và service/env/version đúng | Mở rộng bằng chứng theo cùng request |

Không phải mỗi request đều cần mọi sự kiện ở mọi mức. Chọn thông tin phục vụ câu hỏi vận hành, giữ mức log nhất quán và tránh ghi lại cùng exception ở quá nhiều tầng mà không thêm ngữ cảnh.

Với thông tin đầu vào, ưu tiên những giá trị mô tả hành vi như số item, loại thao tác, mã validation hoặc rule-set version. Token, mật khẩu, dữ liệu thanh toán và toàn bộ thông tin cá nhân không cần xuất hiện để xác nhận một retry đã chạy. Nếu cần ID để nối thực thi, dùng định danh theo quy ước được phép của hệ thống.

Nếu phải tăng mức log tạm thời, xác định service/instance hoặc operation, thời gian áp dụng, điều kiện dừng và người thu lại cấu hình. Sau khi có đủ bằng chứng, kiểm tra log mới có giải quyết được câu hỏi và khối lượng phát sinh có phù hợp không.

Bản sửa logging cần được xác nhận bằng một request thành công, một lỗi dự kiến và một trường hợp retry trong môi trường phù hợp. Đừng chỉ xác nhận “có log mới”; cần kiểm tra field đúng kiểu, ID đúng context, timestamp đúng và không lộ dữ liệu ngoài mục tiêu.

## 11. Bài thực hành: kiểm chứng một giả thuyết timeout

Trong môi trường thực hành, dùng một service có structured logs và một lời gọi dependency có thể tạo độ trễ kiểm soát được. Không cần gây lỗi ở production để thực hành thao tác tìm kiếm.

### Chuẩn bị ba trường hợp

1. Request thành công ở attempt đầu, cùng operation với trường hợp lỗi.
2. Attempt đầu timeout nhưng attempt sau thành công.
3. Cả hai attempt timeout, operation kết thúc thất bại.

Đảm bảo ứng dụng đã có những log cần thiết để đọc kết quả; nếu chưa có, ghi rõ phần còn thiếu trước khi đưa ra kết luận.

### Thực hiện

| Bước | Việc cần làm | Bằng chứng đầu ra |
| --- | --- | --- |
| 1 | Chọn thời gian, env và service | Query cùng phạm vi rõ ràng |
| 2 | Tìm một event lỗi mẫu | Log kết thúc có request/operation ID |
| 3 | Bỏ filter mức lỗi, tìm theo ID | Tập record gồm các bước liên quan |
| 4 | Dựng timeline | Attempt, deadline, kết quả từng bước đã quan sát |
| 5 | So sánh trường hợp thành công | Khác biệt có ý nghĩa về attempt hoặc cấu hình |
| 6 | Mở trace/metrics nếu có | Đối chiếu context và thời gian |
| 7 | Viết kết luận | Điều đã xác nhận, giả thuyết và dữ liệu còn thiếu |

Với trường hợp thứ hai, kiểm tra người học có tránh đếm warn timeout thành giao dịch thất bại hay không. Với trường hợp thứ ba, kiểm tra có tránh khẳng định dependency đã rollback chỉ vì caller ghi timeout hay không.

Thử thêm một query sai tên attribute hoặc giữ `status:error` trong lúc tìm timeline. Người học cần nhận ra vì sao kết quả bị thiếu và sửa đúng phạm vi tìm kiếm, thay vì kết luận các bước trước lỗi chưa từng chạy.

## 12. Ghi kết luận có thể đối chiếu

Một ghi nhận ngắn cho ví dụ có thể viết:

```text
Đã xác nhận:
  Request req-demo-42 ở checkout-api/prod thực hiện 2 attempt giữ hàng.
  Log ghi timeout 900 ms cho mỗi attempt.
  Event kết thúc ghi outcome lỗi với tổng duration 1.890 ms.

Chưa xác nhận:
  Inventory nhận và xử lý từng attempt ra sao.
  Trạng thái dữ liệu giữ hàng cuối cùng.
  Cơ chế gây chậm ở dependency.

Bước tiếp theo:
  Đối chiếu context của lời gọi tại inventory và dữ liệu thực thi tương ứng.

Bằng chứng thực tế cần lưu:
  Query, khoảng thời gian/múi giờ, log mẫu, ID và link trace nếu có.
```

Đây là cách trình bày mẫu; các giá trị trong công việc thật phải đến từ dữ liệu đã kiểm tra. Một kết luận tốt nêu rõ trường nào được log ghi nhận, phép nối nào đã được xác minh và phần nào vẫn là giả thuyết.

Bước điều tra bằng logs hoàn tất khi đã tìm đúng thực thi, đọc được lỗi trong ngữ cảnh, kiểm tra dữ liệu thực thi cần thiết và xác định giới hạn của tập log. Từ đó, trace hoặc metrics được dùng để kiểm tra phần còn thiếu thay vì thay thế bằng suy đoán.
