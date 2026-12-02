# Sensitive Data Scanner và vị trí xử lý dữ liệu

Một log chứa định danh khách hàng đã được che trong Log Explorer không chứng minh giá trị gốc chưa từng rời hệ thống của bạn. Để hiểu dữ liệu đã đi đâu, cần biết thành phần nào xử lý nó, xử lý trước hay sau ranh giới gửi ra ngoài, và bản sao nào được tạo trước thời điểm đó.

Sensitive Data Scanner, gọi tắt là SDS, giúp phát hiện các mẫu dữ liệu nhạy cảm và áp dụng hành động được cấu hình. Bài học tập trung vào telemetry trong Datadog, đặc biệt là logs: chọn vị trí xử lý, thiết kế rule có phạm vi rõ ràng và kiểm chứng bằng dữ liệu giả lập. Mục tiêu là giữ các tín hiệu cần cho điều tra lỗi, độ trễ và vận hành, đồng thời giảm dữ liệu không cần thu thập.

Ví dụ xuyên suốt là dịch vụ `checkout-api`. Các giá trị bắt đầu bằng `DEMO-CUSTOMER-` trong bài hoàn toàn giả lập và chỉ để kiểm tra rule; chúng không phải dữ liệu khách hàng hoặc credential thật.

## 1. Trước hết, xác định ranh giới cần bảo vệ

Hai yêu cầu sau khác nhau:

- Giá trị nhạy cảm không được gửi ra khỏi một môi trường đã xác định.
- Giá trị nhạy cảm không được hiển thị hoặc lưu dưới dạng gốc trong một đích xử lý cụ thể.

Yêu cầu thứ nhất đòi hỏi xử lý trước điểm gửi ra ngoài môi trường đó. Yêu cầu thứ hai còn cần xác định đích nào, loại lưu trữ nào và ai được phép truy cập. Một bộ lọc ở giao diện xem dữ liệu không trả lời đầy đủ cho cả hai.

### 1.1. SDS trên cloud nằm ở đâu?

Với SDS trên cloud, telemetry được gửi tới Datadog backend rồi mới được quét/xử lý; dữ liệu đã rời môi trường nguồn. Với logs, xử lý diễn ra trước indexing. Vì vậy, chọn SDS trên cloud không tự đáp ứng yêu cầu “giá trị gốc không rời môi trường nguồn”. [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/).

Đây là câu hỏi về đường đi của dữ liệu. Mã hóa đường truyền bảo vệ dữ liệu trong lúc truyền nhưng không làm phía nhận trở thành nơi chưa từng nhận giá trị gốc.

### 1.2. Một sơ đồ để đọc đúng kiến trúc

```mermaid
flowchart LR
    subgraph E["Môi trường do nhóm vận hành xác định"]
        A["Ứng dụng tạo sự kiện"] --> B["stdout / file / collector"]
        B --> C["Xử lý trước egress nếu có"]
    end
    C -->|"Ranh giới gửi dữ liệu"| D["Datadog intake"]
    D --> F["SDS trên cloud nếu cấu hình"]
    F --> G["Lưu trữ / truy vấn / sử dụng tiếp"]
    B -. "Một nhánh xuất khác có thể tồn tại" .-> H["Đích khác trong kiến trúc"]
```

Sơ đồ là mô hình giản lược để kiểm kê. Nó không khẳng định mọi hệ thống đều đi qua đúng một Agent hoặc một Worker. Cần thay từng ô bằng thành phần thật, ghi rõ nhánh nào có xử lý và nhánh nào có thể bỏ qua nó.

Ví dụ, ứng dụng gửi trực tiếp APM spans tới một đường khác, còn logs đi qua Worker. Xử lý logs ở Worker không chứng minh trường tương tự trong span đã được xử lý. Tương tự, một bản sao log được ship sang đích thứ hai trước bước che dữ liệu không được bảo vệ bởi thay đổi ở nhánh thứ nhất.

## 2. So sánh các vị trí xử lý

| Vị trí lựa chọn | Câu hỏi thiết kế cần trả lời | Bằng chứng nên thu thập |
| --- | --- | --- |
| Trong ứng dụng hoặc SDK trước khi phát | Có thể bỏ hẳn trường nào hoặc chỉ ghi thông tin cần cho vận hành? | Event được tạo ra đã đáp ứng thiết kế |
| Agent/collector tại nguồn | Nguồn nào đi qua cấu hình này, nguồn nào gửi theo đường khác? | Cấu hình được nạp và output của nguồn thử |
| Observability Pipelines trong hạ tầng | Worker có nằm trước mọi nhánh egress cần bảo vệ không? | Đường route, phiên bản pipeline, output của từng destination |
| SDS tại Datadog backend | Phạm vi telemetry/rule nào được bật và hành động gì được lưu? | Cấu hình scanner và event thử sau xử lý |

Các hàng là lựa chọn trong kiến trúc; không cần triển khai cả bốn chỉ để hoàn tất một checklist. Chọn theo yêu cầu dữ liệu, khả năng thay ứng dụng, phạm vi nguồn và năng lực vận hành đường thu thập.

Observability Pipelines Worker chạy trong hạ tầng của bạn để thu thập, xử lý và route dữ liệu tới các đích. Nếu dùng vị trí này cho kiểm soát trước egress, topology triển khai phải thực sự đặt nó trên đường dữ liệu cần kiểm soát. [Observability Pipelines](https://docs.datadoghq.com/observability_pipelines/).

### 2.1. Ưu tiên giảm dữ liệu từ nơi tạo

Với `checkout-api`, trước khi thiết kế regex, nhóm ứng dụng nên trả lời vì sao event cần một định danh trực tiếp. Để điều tra lỗi thanh toán, có thể chỉ cần mã request kỹ thuật, kết quả và loại lỗi. Một trường không được tạo ra sẽ không xuất hiện trong file tạm hoặc một exporter vô tình chưa cấu hình scanner.

Đây là quyết định về schema log của ứng dụng, không phải một tùy chọn SDS. Giữ thông tin có mục đích vận hành cụ thể và thống nhất tên trường để người điều tra biết còn dùng được gì sau xử lý.

### 2.2. Kiểm tra cả bản sao trước scanner

Nếu ứng dụng đã ghi raw event vào file rồi Agent mới thay chuỗi khi gửi, file nguồn vẫn là một vị trí cần quản lý. Nếu Worker có buffer hoặc hệ thống có debug dump, hãy xác định nội dung có thể tồn tại ở đó và cơ chế truy cập tương ứng. Không suy ra đặc tính của buffer từ một event đã che trong Datadog.

Hồ sơ nên nêu rõ điểm kiểm chứng: “output của collector đã thay chuỗi” khác với “không có thành phần nào trong máy nguồn từng giữ raw event”. Chỉ ghi kết luận đúng với bằng chứng đang có.

## 3. Phân biệt phát hiện, biến đổi và kiểm soát truy cập

Ba hoạt động này giải quyết những câu hỏi khác nhau:

| Hoạt động | Câu hỏi được trả lời | Không tự chứng minh |
| --- | --- | --- |
| Phát hiện hoặc gắn nhãn | Có mẫu nào khớp rule trong phạm vi đã quét? | Giá trị gốc đã bị thay thế |
| Thay thế dữ liệu | Giá trị sau xử lý còn gì? | Mọi nhánh xuất và bản sao cũ đã được xử lý |
| Giới hạn truy cập | Danh tính nào xem được dữ liệu ở đích? | Dữ liệu gốc chưa từng được gửi tới đích |

Một event có tag `sensitive_data` vẫn cần đọc cấu hình hành động. Không kết luận dữ liệu đã được redact chỉ vì thấy finding hoặc nhãn cảnh báo.

### 3.1. Hành động khi khớp rule

SDS processor của Observability Pipelines hỗ trợ redact, partially redact và hash. Redact thay toàn bộ phần khớp; partial redact thay một phần; hash thay bằng một định danh. Những thao tác này không thể đảo ngược bằng hành động unmask. [Sensitive Data Scanner Processor](https://docs.datadoghq.com/observability_pipelines/processors/sensitive_data_scanner/).

| Lựa chọn thiết kế | Kết quả minh họa | Đánh đổi trong điều tra |
| --- | --- | --- |
| Redact toàn bộ | `DEMO-CUSTOMER-0042` thành `[customer_removed]` | Không còn phân biệt hai giá trị gốc từ trường đó |
| Partial redact | Giữ lại một phần đã được quyết định trước | Vẫn lộ phần được giữ, cần có lý do sử dụng |
| Hash | Dùng một giá trị thay thế do cơ chế hash tạo ra | Có thể giữ khả năng liên kết; cần đánh giá có cần điều đó không |
| Chỉ phát hiện | Event không bị thay theo thiết kế quan sát | Phải xử lý quyền truy cập và dữ liệu gốc phù hợp |

Các đầu ra trong bảng là mục tiêu thiết kế, không mô phỏng thuật toán hash của Datadog. Không tự điền một digest giả rồi coi đó là kết quả kiểm thử sản phẩm.

Hash không đồng nghĩa dữ liệu đã trở nên vô danh trong mọi ngữ cảnh. Nếu cùng giá trị tạo được cùng định danh trong phạm vi đang dùng, người nhận có thể tiếp tục liên kết hoạt động. Dữ liệu có ít giá trị có thể đoán cũng cần được đánh giá riêng. Chọn hash vì có nhu cầu phân tích đã xác định, không vì muốn giữ toàn bộ khả năng nối dữ liệu mà bỏ qua câu hỏi quyền truy cập.

### 3.2. Mask có thể unmask khác với redact

Với hành động Mask của SDS, người có quyền `Data Scanner Unmask` có thể xem lại dữ liệu qua khả năng unmask được hỗ trợ trong Datadog. Tài liệu hiện mô tả việc này cho indexed logs, APM spans và RUM events; không suy rộng sang mọi sản phẩm hoặc mọi đường truy cập. [Manage Sensitive Logs Data Access — Mask action](https://docs.datadoghq.com/logs/guide/manage-sensitive-logs-data-access/#mask-action).

Vì thế, “nhìn như bị che” là bằng chứng không đủ để khẳng định giá trị không còn khả năng được xem lại. Với credential thật đã lọt vào telemetry, cần xử lý vòng đời credential và phạm vi lộ; che cách hiển thị không làm khóa mất hiệu lực.

Tên `mask_sequences` của Agent được dùng cho quy tắc thay chuỗi khi thu thập logs. Không đồng nhất tên đó với hành động Mask có quyền unmask của SDS trên cloud. Đọc cơ chế và output thực tế, không chỉ đọc chữ “mask”.

## 4. Thiết kế phạm vi quét trước khi chọn regex

Một rule có thể đúng với mẫu thử nhưng không bảo vệ được đường dữ liệu vì group không chọn đúng event, sản phẩm chưa bật hoặc trường nhạy cảm nằm ngoài tập attributes được quét.

Với SDS cho telemetry trên cloud, scanning group chọn dữ liệu bằng query và sản phẩm; scanning rule xác định mẫu cùng hành động. Group mới tạo mặc định chưa được bật. Khi dùng chế độ sampling dữ liệu, không thể chọn các hành động obfuscate; để biến đổi các mẫu khớp, phải quét toàn bộ dữ liệu khớp query của group. [Set Up Sensitive Data Scanner for Telemetry Data](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/telemetry_data/).

### 4.1. Hồ sơ rule minh họa

```text
Tên thiết kế: redact-demo-customer-ref
Môi trường thử: lab
Service thử: checkout-api
Đường dữ liệu: logs của nguồn được liệt kê trong bài thực hành
Loại mẫu: định danh giả lập DEMO-CUSTOMER- và bốn chữ số
Hành động dự kiến: thay toàn bộ phần khớp bằng [customer_removed]
Điểm áp dụng: phải ghi rõ cloud hoặc trước egress
Owner: nhóm quản lý đường thu thập thử nghiệm
Bằng chứng: input/output có case ID, phạm vi đã quét, kết quả
```

Không đưa chuỗi nhạy cảm thật vào tên rule, replacement text hoặc tag. Một nhãn dùng để thống kê chỉ cần mô tả loại dữ liệu, không cần mang giá trị đã phát hiện.

### 4.2. Một event có thể chứa nhiều bản sao

Ví dụ giả lập trước xử lý:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "request_id": "demo-req-017",
  "message": "checkout failed for DEMO-CUSTOMER-0042",
  "customer": {
    "ref": "DEMO-CUSTOMER-0042",
    "segment": "trial"
  },
  "request_path": "/checkout?customer_ref=DEMO-CUSTOMER-0042",
  "error_type": "payment_timeout"
}
```

Nếu chỉ thay `message`, trường `customer.ref` và `request_path` vẫn có bản sao. Nếu chỉ scan trường structured, chuỗi trong message có thể còn nguyên. Lập danh sách vị trí thay vì xem một ô đã che trong Explorer là kết quả cho cả event.

Ở môi trường thử, mục tiêu có thể là xóa cả ba lần xuất hiện của định danh giả lập, giữ `request_id`, `error_type` và `service` để điều tra. Đây là một tiêu chí kiểm chứng cụ thể: có thể đối chiếu input/output và ghi trường nào được giữ có chủ đích.

### 4.3. Kiểu dữ liệu cũng nằm trong phạm vi

Tài liệu cloud SDS nêu không scan giá trị kiểu integer, float hoặc double; chuỗi số dưới dạng string được scan. Với APM, đối tượng được quét là các giá trị span attributes; với RUM/events là event attribute values. Cần đối chiếu đúng loại dữ liệu của sản phẩm, không coi cấu hình quét logs là bảo vệ mọi payload. [Telemetry data overview](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/telemetry_data/#overview).

Vì vậy, một phép thử chỉ dùng string không đủ để kết luận về trường cùng tên đang được ứng dụng khác ghi dưới dạng số. Với trường không cần thu thập, loại bỏ từ schema ứng dụng là một phương án cần xem xét thay vì chỉ đổi kiểu để một scanner có thể đọc được.

### 4.4. Đừng làm phạm vi hẹp thành khoảng trống không ai biết

Query minh họa `env:lab service:checkout-api` giúp thử nghiệm trên luồng xác định. Khi áp dụng cho phạm vi khác, phải liệt kê service/env/nguồn cần được bảo vệ và kiểm tra event thiếu tag, tag sai hoặc service mới.

Một rule không khớp event ngoài query là đúng theo cấu hình; đó vẫn có thể là thiếu sót của thiết kế. Phân biệt “scanner không tìm thấy mẫu” với “event chưa được scan”.

## 5. Chọn library rule và xây custom rule có giới hạn rõ ràng

Library của Datadog có các rule phát hiện những mẫu phổ biến và các keywords đề xuất. Cần xem cột nguồn dữ liệu được hỗ trợ của từng rule, không mặc định một rule có mặt ở một sản phẩm sẽ dùng được ở mọi sản phẩm khác. [Sensitive Data Scanner Library Rules](https://docs.datadoghq.com/security/sensitive_data_scanner/scanning_rules/library_rules/).

Bắt đầu từ nhu cầu dữ liệu: loại định danh nào có thể xuất hiện, có những cách biểu diễn nào và cần giữ lại thông tin gì. Sau đó chọn library rule phù hợp hoặc viết rule cho định dạng riêng.

### 5.1. Một regex chỉ phục vụ ví dụ giả lập

Mẫu:

```regex
\bDEMO-CUSTOMER-[0-9]{4}\b
```

Nó nhằm khớp prefix cố định cùng đúng bốn chữ số trong bộ dữ liệu thử của bài. Nó không phải một bộ phát hiện định danh khách hàng tổng quát.

Custom rule của SDS hỗ trợ một tập con cú pháp PCRE2. Kiểm tra regex trong công cụ test của đúng nơi sẽ chạy, thay vì suy từ kết quả của một thư viện regex khác. [Sensitive Data Scanner Custom Rules](https://docs.datadoghq.com/security/sensitive_data_scanner/scanning_rules/custom_rules/).

| Case thử | Input giả lập | Kỳ vọng của rule ví dụ |
| --- | --- | --- |
| Giá trị ở dạng standalone | `DEMO-CUSTOMER-0042` | Khớp và thay toàn bộ |
| Giá trị trong message | `failed: DEMO-CUSTOMER-0042` | Khớp phần định danh |
| Hai lần xuất hiện | `DEMO-CUSTOMER-0042 DEMO-CUSTOMER-0101` | Cả hai lần được xử lý |
| Số chưa đủ độ dài | `DEMO-CUSTOMER-042` | Không khớp theo định dạng ví dụ |
| Khác chữ hoa/thường | `demo-customer-0042` | Không khớp với rule đang viết |
| Prefix khác | `DEMO-ORDER-0042` | Không khớp |
| Trường không chứa định danh | `payment_timeout` | Không bị thay |

Nếu hệ thống thật dùng chữ thường, số dài hơn hoặc ký tự Unicode, không xem các case “không khớp” trên là thành công về bảo vệ dữ liệu. Chúng cho biết giới hạn của rule, là đầu vào để sửa yêu cầu hoặc xử lý từ nguồn.

### 5.2. False positive và false negative

False positive là match mà mục tiêu của bạn không muốn xử lý; false negative là dữ liệu cần xử lý nhưng bị bỏ sót. Một regex quá rộng có thể làm mất mã lỗi hoặc thông tin phục vụ điều tra. Một regex quá hẹp có thể bỏ qua cách viết mới của cùng loại dữ liệu.

Thêm keywords hoặc exclusions là một thay đổi về điều kiện nhận diện. Sau mỗi thay đổi, chạy lại cả case cần khớp và case cần giữ nguyên. Không giảm số finding rồi kết luận chất lượng tăng nếu chưa biết dữ liệu cần bảo vệ có bị bỏ sót không.

Đừng dùng credential thật đang hoạt động để “test detector”. Dùng bộ dữ liệu tổng hợp đã biết kỳ vọng, hoặc mẫu đã được xử lý theo quy trình của tổ chức; tránh tạo thêm đường lộ qua màn hình test, screenshot và ticket.

## 6. Ví dụ che chuỗi tại Agent trước khi gửi logs

Agent hỗ trợ `log_processing_rules` với loại `mask_sequences` để thay các chuỗi khớp bằng `replace_placeholder`. Cú pháp regex ở Agent theo Go regexp; nó khác với việc chọn action trong cloud SDS. Nhiều processing rules của Agent được áp dụng tuần tự trên kết quả trước đó. [Advanced Log Collection Configurations](https://docs.datadoghq.com/agent/logs/advanced_log_collection/).

Trích đoạn YAML minh họa cho một nguồn file trong môi trường thử Linux, sau khi đã thiết lập log collection:

```yaml
logs:
  - type: file
    path: /var/log/checkout/demo.log
    service: checkout-api
    source: app
    log_processing_rules:
      - type: mask_sequences
        name: remove_demo_customer_ref
        pattern: '\bDEMO-CUSTOMER-[0-9]{4}\b'
        replace_placeholder: '[customer_removed]'
```

Đây là cấu hình ví dụ cho nguồn chỉ định, không phải chỉ thị ghi vào máy đang vận hành. Cần đặt đúng file cấu hình integration/collection, xác nhận Agent hỗ trợ và kiểm tra nó đã nạp cấu hình trong môi trường thử.

Input giả lập trong file:

```text
level=error request_id=demo-req-017 customer_ref=DEMO-CUSTOMER-0042 error_type=payment_timeout
```

Output mong đợi ở đường gửi sau rule:

```text
level=error request_id=demo-req-017 customer_ref=[customer_removed] error_type=payment_timeout
```

Kết quả đó chưa chứng minh file nguồn được sửa. Ứng dụng tạo file trước bước collection; nếu mục tiêu không cho raw event tồn tại trong file, phải đổi cách ứng dụng tạo log hoặc đặt kiểm soát trước vị trí đó.

Nếu đóng gói cấu hình vào JSON annotation/label, cần escape theo lớp định dạng của JSON; không copy nguyên chuỗi YAML rồi giả định hai định dạng giống nhau. Đồng thời kiểm tra nguồn container/file thật có dùng rule này, tránh sửa một cấu hình mà Agent không đọc.

## 7. Ví dụ đặt SDS trong Observability Pipelines

Dùng Worker trước điểm gửi dữ liệu khi cần xử lý logs tại hạ tầng. Vẽ đường thực tế của từng source và destination, sau đó đặt processor ở phần mà các luồng cần bảo vệ đều đi qua.

```mermaid
flowchart LR
    A["Log sources đã kiểm kê"] --> B["Parse cần thiết"]
    B --> C["SDS: xử lý trường đã xác định"]
    C --> D["Route ra các đích"]
    D --> E["Datadog"]
    D --> F["Đích lưu trữ khác"]
```

Đây là topology thiết kế cho ví dụ, không phải khẳng định thứ tự mặc định của mọi pipeline. Nếu có nhánh rẽ trước C, nhánh đó cần kiểm soát riêng.

Các processor groups được thực thi từ trên xuống và filter quyết định event nào được processor xử lý. Thứ tự quan trọng vì các bước sau nhìn thấy kết quả của bước trước. [Observability Pipelines Processors](https://docs.datadoghq.com/observability_pipelines/processors/).

Với SDS processor, event không khớp filter vẫn đi tới bước tiếp theo; filter của processor không tự drop những event đó. Khi chọn excluded attributes, còn có hành vi đặc biệt: nếu giá trị khớp ở attribute được loại trừ cũng có ở attribute đang scan trong cùng event, match có thể bị bỏ theo cơ chế false-positive. Cần thử đúng trường hợp hoặc dùng Specific Attributes khi phù hợp. [Sensitive Data Scanner Processor](https://docs.datadoghq.com/observability_pipelines/processors/sensitive_data_scanner/).

Trong ví dụ ba bản sao `DEMO-CUSTOMER-0042`, không được tự loại `customer.ref` rồi chỉ nhìn vào `message`. Đặt một case kiểm thử tái hiện đúng cấu hình fields đã chọn, đọc output cả event và xác nhận từng bản sao đã đạt kỳ vọng.

Một pipeline có biểu tượng SDS chưa đủ để kết luận toàn bộ output sạch. Bằng chứng phải gắn với source, filter, trường, rule, action, thứ tự và destination.

## 8. Kiểm chứng kết quả trên đường dữ liệu thật

Một bộ test regex trong giao diện giúp kiểm tra điều kiện match. Một lần gửi event giả lập qua source thật giúp kiểm tra thêm cấu hình được nạp, route, vị trí scan và output. Hai phép thử bổ sung cho nhau.

### 8.1. Tách kiểm thử rule và kiểm thử đường đi

Quy trình đề xuất cho môi trường riêng:

1. Lập sơ đồ source, collector/Worker, điểm egress và mọi destination.
2. Chọn vị trí xử lý phù hợp với yêu cầu đã ghi.
3. Kiểm tra rule bằng các case giả lập cần khớp và cần giữ nguyên.
4. Đưa cấu hình vào consumer thử và xác nhận bản cấu hình đang có hiệu lực.
5. Gửi các event có case ID riêng qua đúng source đó.
6. Đọc event sau bước xử lý và ở từng destination trong phạm vi cần kiểm chứng.
7. Đối chiếu cả trường bị thay, trường được giữ và event ngoài phạm vi.

Không dùng kết quả của event cũ để đánh giá rule mới. Ghi thời điểm gửi và case ID để phân biệt dữ liệu trước/sau thay đổi, đồng thời kiểm tra đúng time range và filter khi truy vấn.

### 8.2. Output mong đợi cho ví dụ nhiều bản sao

Với mục tiêu thay cả ba lần xuất hiện ở ví dụ trước, event sau xử lý cần có dạng tương đương:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "request_id": "demo-req-017",
  "message": "checkout failed for [customer_removed]",
  "customer": {
    "ref": "[customer_removed]",
    "segment": "trial"
  },
  "request_path": "/checkout?customer_ref=[customer_removed]",
  "error_type": "payment_timeout"
}
```

Đây là kết quả kỳ vọng của bài thực hành, chưa phải bằng chứng hệ thống nào đã chạy. Người thực hành phải tự đối chiếu event nhận được với tiêu chí.

Giữ `request_id` giúp nối log với các tín hiệu điều tra theo thiết kế ứng dụng. Nó cũng cần được chọn sao cho không mang định danh nhạy cảm mà bạn vừa bỏ ở trường khác. Nếu một mã request được xây từ email hoặc số tài khoản, thay tên trường không loại bỏ vấn đề dữ liệu.

### 8.3. Ma trận tối thiểu để tránh kết luận quá rộng

| Chiều kiểm tra | Case giả lập cần có | Điều cần xác nhận |
| --- | --- | --- |
| Scope event | Đúng env/service và một event ngoài scope | Event nào thực sự đi vào scanner |
| Scope trường | Message, nested attribute, URL/path | Từng bản sao được xử lý đúng |
| Kiểu dữ liệu | Chuỗi, số, null hoặc trường không tồn tại | Không suy từ một kiểu sang kiểu khác |
| Biểu diễn | Chữ hoa/thường, nhiều lần xuất hiện, độ dài khác | Giới hạn regex được ghi rõ |
| Route | Mỗi source/destination trong phạm vi | Không có nhánh bỏ qua bước kiểm soát |
| Thời điểm | Event trước và sau cấu hình có hiệu lực | Không nhầm dữ liệu lịch sử với rule mới |
| Quyền truy cập | Người xem thường và người có quyền đặc biệt nếu dùng Mask | Đúng hành vi xem lại được chấp nhận |
| Giá trị điều tra | Mã request, loại lỗi, service và thông tin cần giữ | Không làm mất khả năng chẩn đoán đã yêu cầu |

Không cần ghi dữ liệu nhạy cảm thật để xây ma trận. Mỗi case có thể dùng mẫu giả lập kèm mô tả kỳ vọng. Lưu bằng chứng theo case ID và output đã được kiểm soát; tránh đưa raw event thật vào tài liệu test.

## 9. Quản lý quyền và vận hành cảnh báo

Quyền xem kết quả, chỉnh cấu hình scanner và unmask là những quyền khác nhau: `data_scanner_read`, `data_scanner_write`, `data_scanner_unmask`. Người điều tra finding không vì thế cần quyền thay rule hoặc xem lại mọi giá trị bị mask. [Recommended Secure Configuration](https://docs.datadoghq.com/account_management/guide/secure-configuration/).

Hồ sơ vận hành nên nêu ai chịu trách nhiệm cho nguồn phát, ai sửa đường thu thập và ai nhận finding. Một nhóm sở hữu schema log cần biết vì sao rule xuất hiện, để có thể sửa nguồn thay vì để scanner gánh một lỗi logging lâu dài.

### 9.1. Cảnh báo gắn với hành động xử lý

Đối với log findings, Datadog hiện khuyến nghị security notification rules từ Findings explorer hoặc finding panel. Với APM/RUM, tài liệu hướng dẫn monitor theo tags SDS thêm vào. Notifications cho log findings chứa ngữ cảnh và liên kết tới finding, không có log samples. [Create Alerts for Sensitive Data](https://docs.datadoghq.com/security/sensitive_data_scanner/guide/create-alerts-for-sensitive-data/).

Một thông báo thiết kế cho nhóm vận hành có thể gồm:

```text
Có finding dữ liệu cần xử lý trong phạm vi đã đăng ký.
Service / environment / rule / khoảng thời gian: lấy từ ngữ cảnh finding.
Owner: nhóm chịu trách nhiệm source và đường thu thập tương ứng.
Thao tác đầu: xác nhận đây là dữ liệu thật hay mẫu thử, tìm nguồn phát,
kiểm tra hành động scanner và đánh giá những nơi đã nhận dữ liệu.
Bằng chứng trao đổi: liên kết finding và ID; không sao chép giá trị nhạy cảm.
```

Không tự thêm raw sample vào một kênh có nhiều người đọc chỉ để làm thông báo dễ thấy hơn. Khả năng điều tra nên đến từ liên kết và quyền truy cập phù hợp.

### 9.2. Số finding bằng không chưa chứng minh độ bao phủ

Không có match có thể do nguồn không phát mẫu, rule không phù hợp, query chọn sai, group bị tắt, đường dữ liệu bỏ qua scanner hoặc bộ lọc tìm kiếm đang loại finding. Để phân biệt, cần biết có bao nhiêu dữ liệu đi vào phạm vi và case giả lập đã qua bước kiểm soát chưa.

Theo dõi thay đổi schema, service/env, nguồn gửi mới và phiên bản cấu hình. Một rule từng đúng vẫn có thể bỏ sót khi một phiên bản ứng dụng chuyển định danh từ message sang một attribute mới.

Nếu có yêu cầu giám sát tính hoạt động của đường quét, thiết kế event kiểm tra giả lập theo lịch được quản lý và một dấu hiệu nhận được ở đích. Nó chỉ xác minh những đường/case đã chọn, không chứng minh mọi dữ liệu thực tế đã được phân loại đầy đủ.

## 10. Dữ liệu đã gửi trước khi thêm rule cần xử lý riêng

Thêm một rule cho luồng mới không phải bằng chứng dữ liệu đã có trong các hệ thống khác được thay thế. Hướng dẫn của Datadog yêu cầu xác định phạm vi, sửa nguồn phía trước và xử lý dữ liệu đã gửi; những vị trí cần kiểm tra có thể gồm indexes, archives và notification có log samples. [Manage Sensitive Logs Data Access](https://docs.datadoghq.com/logs/guide/manage-sensitive-logs-data-access/).

Một hồ sơ xử lý nên ghi:

- Khoảng thời gian sự kiện và phiên bản ứng dụng bắt đầu phát dữ liệu.
- Service/env/source cùng query dùng xác định phạm vi, không chứa secret trong query được chia sẻ.
- Đường thu thập, nhánh xuất và các nơi có thể có bản sao.
- Thay đổi ngăn dữ liệu mới và bằng chứng đã có hiệu lực.
- Biện pháp với từng vị trí dữ liệu cũ, owner và trạng thái xử lý.

Không coi “không còn thấy trong Explorer bằng tài khoản này” là bằng chứng đã xóa ở mọi nơi. Hạn chế truy cập, thay dữ liệu đang streaming, xóa dữ liệu và chấm dứt hiệu lực của credential là các kết quả khác nhau; phải xác nhận đúng kết quả được yêu cầu.

Nếu dữ liệu cũ chứa API key hoặc token đang hoạt động, xử lý credential theo quy trình sự cố. Đồng thời sửa nguồn đã log giá trị đó, nếu không khóa mới có thể lại xuất hiện trong cùng luồng.

### Không nhầm telemetry scanner với quét kho lưu trữ

SDS có các quy trình thiết lập riêng cho telemetry, cloud storage, code repositories và những nguồn được hỗ trợ khác. Cấu hình một nguồn không có nghĩa những nguồn còn lại tự được bật. [Sensitive Data Scanner Setup](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/).

Vì vậy, bật scanner cho logs mới không phải một phép quét toàn bộ bucket archive lịch sử. Nếu có nhu cầu kiểm tra dữ liệu trong kho lưu trữ, xác minh riêng chế độ triển khai, vị trí đọc dữ liệu và loại kết quả sản phẩm cung cấp.

## 11. Theo dõi khối lượng, hiệu năng và thay đổi

Phạm vi quét phải là một quyết định được ghi nhận. Mở rộng sang mọi service có thể làm tăng lượng dữ liệu xử lý; thu hẹp trường có thể bỏ sót bản sao. Mỗi thay đổi cần đi cùng lý do và bộ case kiểm chứng phù hợp.

Datadog cung cấp metric ước lượng `datadog.estimated_usage.sds.scanned_bytes` để theo dõi số bytes SDS quét cho Logs, APM, RUM và Events. Dùng nó như tín hiệu usage theo mô tả sản phẩm, không dùng số finding thay cho số bytes hoặc tự suy ra hóa đơn từ một metric. [Estimated Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/).

Một cách quan sát trước/sau thay đổi:

| Nhóm tín hiệu | Câu hỏi cần trả lời |
| --- | --- |
| Khối lượng vào phạm vi | Có nguồn mới, thay query hay event lớn hơn không? |
| Match theo rule/service | Có loại dữ liệu mới hoặc một nguồn đang phát sai schema không? |
| Output và độ trễ đường thu thập | Có backlog, mất dữ liệu hoặc thay đổi thời gian nhận ở đích không? |
| Tài nguyên Worker/collector khi tự vận hành | Cấu hình mới có làm thành phần xử lý quá tải không? |
| Giá trị điều tra sau thay đổi | Các trường cần thiết cho xử lý lỗi còn hoạt động không? |

Với usage và chi phí thực tế, đối chiếu màn hình usage/billing cùng điều khoản của organization. Không chọn một tỷ lệ sampling chỉ để giảm usage rồi tiếp tục mô tả thiết kế như một lớp redact toàn bộ dữ liệu cần bảo vệ.

### Kế hoạch khi thành phần xử lý không hoạt động

Với kiểm soát trước egress, diễn tập trong môi trường riêng các tình huống Worker dừng, cấu hình rule không hợp lệ, queue tăng và nguồn được chuyển sang đường dự phòng. Xác minh output thực tế: bị giữ lại, bị drop, retry hay đi theo một route khác phụ thuộc thiết kế và thành phần đang dùng.

Không mặc định một failure sẽ chặn raw data. Cũng không tự tạo đường bypass để khôi phục lưu lượng mà chưa đối chiếu yêu cầu dữ liệu. Chọn hành vi khi lỗi trước khi triển khai và quan sát được nó bằng dữ liệu giả lập.

Khi rollback rule để khôi phục thông tin chẩn đoán, kiểm tra liệu raw data có được phát lại hay không. Một rollback kỹ thuật có thể thay đổi kết quả bảo vệ dữ liệu; hồ sơ thay đổi cần thể hiện cả hai.

## 12. Bài thực hành: chọn đúng điểm xử lý cho checkout-api

### Tình huống A — Chỉ xử lý tại cloud

Dùng dữ liệu giả lập và một nguồn thử đã biết. Tạo thiết kế scanning group/rule cho phạm vi thử, chọn hành động redact và xác minh event mới sau cấu hình có hiệu lực. Ghi rõ kết luận chỉ về các event/case đã kiểm chứng.

Sau đó trả lời: tại thời điểm scanner xử lý, dữ liệu đã qua ranh giới nào? Có thể chứng minh gì về output ở Datadog và chưa thể chứng minh gì về đường trước intake? Câu trả lời phải đi kèm sơ đồ, không chỉ một screenshot có placeholder.

### Tình huống B — Yêu cầu xử lý trước egress

Chọn Agent hoặc Worker phù hợp với kiến trúc thử. Đặt bước xử lý trước điểm gửi ra ngoài và kiểm tra không có nhánh đã liệt kê nào bỏ qua nó. Gửi cùng bộ case giả lập, xác nhận output ở từng đích.

Ghi thêm vị trí raw event có thể tồn tại trước scanner. Nếu mục tiêu còn bao gồm không ghi giá trị vào file nguồn, đề xuất thay schema ở ứng dụng và thử lại từ nơi tạo event.

### Tình huống C — Xuất hiện một nhánh gửi mới

Giả sử một phiên bản ứng dụng thêm exporter hoặc một nguồn gửi trực tiếp, không đi qua Worker đang dùng. Cập nhật sơ đồ và chỉ ra khoảng trống. Chọn thay đổi cần làm, owner và phép thử để chứng minh đường mới đáp ứng cùng yêu cầu.

Không đánh dấu đường mới đạt chỉ vì dashboard tổng của Worker vẫn có matches từ nguồn cũ. Bằng chứng cần gắn với nguồn và destination mới.

### Hồ sơ hoàn tất bài thực hành

Hồ sơ gồm yêu cầu dữ liệu, sơ đồ ranh giới, danh sách source/destination, vị trí xử lý, rule/filter/action, bộ case và kết quả từng case. Kèm owner, phiên bản cấu hình, thời điểm kiểm chứng và phạm vi chưa được kiểm chứng.

Khi có finding, nhóm vận hành cần biết nguồn nào phát dữ liệu, tại đâu giá trị được xử lý và nơi nào có thể vẫn còn bản sao. Đó là cơ sở để vừa điều tra lỗi hiệu quả, vừa chọn đúng thay đổi cho đường thu thập thay vì chỉ che một trường đang nhìn thấy.