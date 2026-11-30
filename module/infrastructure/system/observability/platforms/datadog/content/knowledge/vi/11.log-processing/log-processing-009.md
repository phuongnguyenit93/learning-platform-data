# Phân biệt xử lý tại Agent, Observability Pipelines và phía Datadog

Cùng là thao tác parse, lọc hoặc che dữ liệu nhưng thực hiện ở các tầng khác nhau sẽ có kết quả vận hành khác nhau. Bỏ log tại Agent làm sự kiện không đi tiếp trên tuyến đó. Loại log khỏi index phía Datadog diễn ra sau khi dữ liệu đã được gửi đến nền tảng. Hai thao tác không có cùng phạm vi, khả năng khôi phục hoặc tác động tới lưu lượng.

Bài này giải thích vai trò của Agent, Observability Pipelines Worker và Log Management phía Datadog. Mục tiêu là đặt mỗi quy tắc ở đúng tầng, biết ai vận hành tầng đó và có bằng chứng về dữ liệu trước/sau xử lý.

## 1. Nhìn toàn bộ tuyến dữ liệu

Hai mô hình phổ biến:

```text
Ứng dụng → Agent → Datadog Log Management
```

và:

```text
Ứng dụng → Agent hoặc nguồn khác → Observability Pipelines Worker
                                     ├→ Datadog Log Management
                                     └→ Đích lưu trữ hoặc phân tích khác
```

Observability Pipelines không phải bước bắt buộc trong mọi hệ thống dùng Agent. Khi có Worker, nó là một thành phần xử lý và định tuyến cần được triển khai trong hạ tầng.

```mermaid
flowchart LR
    A["Ứng dụng và nguồn log"] --> B["Datadog Agent"]
    B -->|"Tuyến trực tiếp"| D["Datadog Log Management"]
    B -->|"Tuyến qua Worker"| W["Observability Pipelines Worker"]
    W --> D
    W --> R["Đích lưu trữ hoặc phân tích khác"]
    D --> P["Preprocessing và pipeline phía Datadog"]
    P --> I["Index, archive, metric hoặc đích đã cấu hình"]
```

Hai cạnh đi từ Agent minh họa các lựa chọn topology. Không bật đồng thời hai tuyến tới cùng Datadog intake rồi cho rằng nền tảng sẽ tự hiểu chúng là một bản sao duy nhất.

## 2. Bảng so sánh ba tầng xử lý

| Tiêu chí | Agent | Observability Pipelines Worker | Phía Datadog Log Management |
|---|---|---|---|
| Nơi thực thi | Máy, node hoặc môi trường chạy Agent | Hạ tầng do tổ chức triển khai Worker | Dịch vụ phía Datadog |
| Vai trò chính trong bài | Thu thập gần nguồn và xử lý cục bộ phù hợp | Tập trung biến đổi, kiểm soát và định tuyến | Chuẩn hóa log trong nền tảng, phục vụ tìm kiếm và tài sản |
| Dữ liệu đầu vào | File, container, journal, socket và input hỗ trợ | Các source connector hỗ trợ | Log đã được gửi vào tuyến intake |
| Dạng cấu hình | Cấu hình Agent, nguồn log, metadata workload | Pipeline gồm sources, processors, destinations | JSON preprocessing, pipelines, processors và cấu hình liên quan |
| Phạm vi ảnh hưởng | Nguồn hoặc mọi log của Agent tùy vị trí rule | Source, nhóm processor hoặc nhánh đích tùy thiết kế | Các log khớp filter pipeline hoặc index |
| Trách nhiệm tài nguyên | Đội vận hành Agent và host | Đội vận hành Worker, mạng và đích | Quản trị cấu hình và phạm vi xử lý trên nền tảng |
| Chứng minh thay đổi | Status/log Agent và lô thử | Health, deployment, số vào/ra từng component | Preview, log mới, trường chính thức và indexing |

Không suy ra hai processor cùng tên ở hai sản phẩm có cùng schema cấu hình, tập hàm hay quy tắc ưu tiên. Đọc tài liệu đúng tầng và đúng phiên bản.

## 3. Agent: xử lý gần nơi log được tạo

Agent đọc nguồn, gán ngữ cảnh thu thập và gửi dữ liệu. Một số thao tác thường đặt tại đây:

- Chọn file hoặc container cần thu thập.
- Gán service, source và tags theo nguồn.
- Ghép multiline để giữ đúng ranh giới event.
- Chọn encoding cho file.
- Lọc theo nội dung bằng rule được hỗ trợ.
- Che các chuỗi cụ thể trước khi gửi đi.

Ví dụ rule riêng cho một nguồn lab:

```yaml
logs:
  - type: file
    path: /var/log/checkout/app.log
    service: checkout-api
    source: checkout
    tags:
      - env:lab
    log_processing_rules:
      - type: mask_sequences
        name: mask_synthetic_lab_token
        pattern: 'lab_token=TOKEN[0-9]+'
        replace_placeholder: 'lab_token=[masked]'
      - type: exclude_at_match
        name: exclude_successful_lab_healthcheck
        pattern: 'event=healthcheck result=ok'
```

Mẫu token trong ví dụ là dữ liệu tổng hợp dành cho lab. Các pattern là quy tắc theo nội dung, không phải parser hiểu toàn bộ schema nghiệp vụ.

Agent hỗ trợ các loại rule như include_at_match, exclude_at_match và mask_sequences. Rule nguồn đặt trong log_processing_rules, còn rule toàn cục thuộc cấu hình logs_config.processing_rules. [Advanced Log Collection](https://docs.datadoghq.com/agent/logs/advanced_log_collection/).

Nếu rule chỉ áp dụng checkout, đặt tại nguồn tương ứng thường dễ kiểm soát hơn một regex chạy lên mọi log trong Agent. Luôn kiểm tra cả sự kiện cần giữ để bảo đảm pattern không bắt nhầm.

## 4. Phạm vi cục bộ của Agent có ý nghĩa gì?

Giả sử log bị exclude tại Agent trước khi gửi:

```text
Ứng dụng đã ghi file
Agent đọc và loại event
Worker không nhận event
Datadog không nhận event theo tuyến đó
```

Một parser phía Datadog không thể phục hồi event chưa bao giờ được gửi đến. Nếu còn bản gốc ở nơi khác, replay là một thao tác riêng có ranh giới dữ liệu và thời gian rõ ràng.

Agent cũng tiêu thụ tài nguyên host. Một rule phức tạp chạy trên mọi message hoặc multiline không phù hợp có thể ảnh hưởng tốc độ đọc. Khi nguồn phát nhanh, backpressure có thể liên quan cả phần xử lý và phần gửi, rồi tác động tới khả năng đọc kịp file rotation.

Vì vậy, “xử lý càng sớm càng tốt” cần được hiểu theo mục tiêu. Các quyết định cục bộ rõ ràng có thể đặt gần nguồn; logic phân loại chung của hàng trăm ứng dụng có thể cần một tầng quản lý phù hợp hơn.

Không chuyển một nhiệm vụ về Agent chỉ vì nó làm được một phần. Xét khả năng triển khai thay đổi nhất quán và người chịu trách nhiệm khi rule sai.

## 5. Observability Pipelines: nơi chạy là Worker

Observability Pipelines cho phép xử lý và định tuyến dữ liệu trong hạ tầng của tổ chức. Worker là nơi thực thi. Giao diện Datadog cung cấp control plane để xây dựng, quản lý và triển khai cấu hình.

Việc tạo một pipeline trong UI không chứng minh dữ liệu đã chạy qua nó. Cần Worker được cài, cấu hình được triển khai và source thật gửi đến endpoint tương ứng. [Observability Pipelines](https://docs.datadoghq.com/observability_pipelines/).

Ba loại thành phần:

| Thành phần | Vai trò |
|---|---|
| Source | Nhận dữ liệu từ Agent hoặc nguồn hỗ trợ |
| Processor | Parse, chuyển đổi, enrich, lọc hoặc xử lý theo khả năng |
| Destination | Gửi dữ liệu đã xử lý tới đích |

Các nhánh có thể có quy tắc khác nhau. Ví dụ lưu rộng hơn vào object storage nhưng chỉ đưa một tập log có giá trị vào Datadog.

Tài liệu pipeline mô tả mô hình sources → processors → destinations và các phương thức quản lý cấu hình như UI, API hoặc Terraform. Chọn một cách quản lý có thể theo dõi phiên bản và triển khai nhất quán. [Set Up Pipelines](https://docs.datadoghq.com/observability_pipelines/configuration/set_up_pipelines/).

Không trộn cấu hình Worker thế hệ cũ với schema hiện hành. Các khả năng và processor có điều kiện phiên bản hoặc trạng thái phát hành riêng.

## 6. Khi nào đặt xử lý ở Worker?

Một số nhu cầu phù hợp để đánh giá Worker:

| Nhu cầu | Lý do xem xét |
|---|---|
| Áp dụng quy tắc chung cho nhiều collector | Có điểm điều phối logic tập trung |
| Parse hoặc enrich trước khi tới nhiều đích | Tránh mỗi đích nhận schema khác ngoài dự kiến |
| Gửi cùng dòng dữ liệu tới hai hệ thống | Có mô hình định tuyến rõ |
| Chỉ gửi một phần log tới một đích | Tách phạm vi từng nhánh |
| Điều chỉnh lưu lượng theo khả năng sản phẩm | Dùng processor hỗ trợ và đo tác động |
| Cần biến đổi trước khi dữ liệu ra khỏi một ranh giới hạ tầng | Đặt Worker và tuyến mạng đúng với ranh giới đó |

“Trong hạ tầng của tổ chức” không có nghĩa dữ liệu chưa từng rời máy nguồn. Khi Agent gửi tới Worker trung tâm, raw log có thể đã đi qua mạng nội bộ. Nếu yêu cầu là che trước khi rời host, chỉ che tại Worker có thể chưa đạt mục tiêu.

Một Worker nằm ở region khác cũng không tự đáp ứng yêu cầu “không rời region”. Vị trí triển khai, đường mạng và từng destination phải nằm trong mô tả kiến trúc.

Các processor của Observability Pipelines có khả năng parse, edit field, filter, sample, enrich và các chức năng khác tùy phiên bản. Dùng danh mục chính thức thay vì giả định mọi processor cloud đều chạy nguyên trên Worker. [Observability Pipelines Processors](https://docs.datadoghq.com/observability_pipelines/processors/).

## 7. Schema tại Worker không nhất thiết giống Log Explorer

Cùng thông tin source hoặc tags có thể nằm dưới các tên khác nhau ở từng chặng.

Với Datadog Agent source của Observability Pipelines, tài liệu lưu ý các trường từ Agent có dạng ddsource và ddtags thay vì source và tags. Các filter processor cần dùng đúng schema đầu vào. [Datadog Agent Source](https://docs.datadoghq.com/observability_pipelines/sources/datadog_agent/).

Một truy vấn Log Explorer như:

```text
source:checkout env:prod
```

không phải bằng chứng rằng có thể dán nguyên vào mọi filter trước intake. Đọc schema mẫu của component và cú pháp tìm kiếm của chính sản phẩm đó.

Khi chuyển đổi field tại Worker, ghi hợp đồng đầu ra:

```text
Field nào giữ nguyên?
Field nào được đổi tên?
Trace ID còn là chuỗi không?
Timestamp còn đúng đơn vị và timezone không?
Service/env/version được gửi theo hình thức đích hiểu không?
```

Một pipeline có số event ra đúng nhưng làm mất trace ID hoặc đổi kiểu số vẫn có thể phá dashboard và correlation phía sau.

## 8. Phía Datadog: parse, chuẩn hóa và enrich sau khi nhận

Log Management phía Datadog có JSON preprocessing, pipeline và processor để parse hoặc chuẩn hóa các log khớp điều kiện.

Các công việc thường gặp:

- Trích thuộc tính từ text bằng Grok.
- Chọn timestamp chính thức.
- Remap service, status, message, trace ID.
- Chuẩn hóa tên thuộc tính hoặc enrich theo ngữ cảnh có trong nền tảng.
- Chuẩn bị dữ liệu cho truy vấn, dashboard, log metric và monitor.

Datadog tự parse JSON hợp lệ; preprocessing xử lý các reserved attributes trước các pipeline tùy chỉnh. Pipeline áp dụng processor theo thứ tự cho log phù hợp. [Log Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

Xử lý tại đây thuận tiện khi mục tiêu là trải nghiệm chung trong Datadog. Nhưng nó diễn ra sau khi log đã đi qua ranh giới gửi tới nền tảng.

Nếu yêu cầu là “một chuỗi không được gửi tới Datadog”, che nó bằng một processor sau intake không phải cùng kết quả với che tại ứng dụng, Agent hoặc Worker trước điểm gửi đó.

Thay đổi pipeline cũng không tự viết lại toàn bộ log lịch sử. Dùng log mới để kiểm chứng hành vi ingest và một phương án riêng nếu cần phân tích lại dữ liệu cũ.

## 9. Index exclusion khác drop trước intake

Một index exclusion filter quyết định log nào không được giữ trong index tương ứng. Nó không đồng nghĩa event chưa từng được ingest.

Theo cấu hình, log bị loại khỏi index vẫn có thể đi qua Live Tail, được dùng tạo metric hoặc được archive. Các luồng đó phải được cấu hình; không mặc định mọi log bị loại đều có một bản lưu có thể truy hồi. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

So sánh:

| Thao tác | Log đã đến Datadog chưa? | Tác động chính |
|---|---|---|
| Exclude tại Agent | Chưa, theo tuyến bị loại | Event không được gửi tiếp từ Agent |
| Filter nhánh Datadog tại Worker | Chưa tới đích Datadog qua nhánh đó | Nhánh khác có thể còn giữ nếu thiết kế có |
| Exclude khỏi index | Đã đi vào luồng nền tảng | Không được index theo quy tắc |
| Xóa một thuộc tính trong cloud pipeline | Dữ liệu gốc đã tới tầng xử lý đó | Thay cấu trúc sự kiện đi tiếp |

Ví dụ Exclude Attribute Processor phía Datadog loại field thừa nhưng không giảm ingestion metering, vì metering diễn ra trước pipeline processing của processor này. Đừng dùng xóa một field ở đây như cách chứng minh byte đó chưa được gửi lên. [Exclude Attribute Processor](https://docs.datadoghq.com/logs/log_configuration/processors/exclude_attribute_processor/).

Khi đánh giá lượng dữ liệu, tách bytes đọc ở host, bytes gửi qua mạng, events ingest và events indexed. Một thay đổi có thể giảm một đại lượng nhưng không giảm đại lượng khác.

## 10. Ví dụ xuyên suốt: một dòng dữ liệu, nhiều đích

Giả sử có 1.000 event trong một lô thử:

- Agent loại 100 health check thành công đã được xác định là không cần giữ.
- Worker nhận 900 event.
- Nhánh archive của Worker nhận toàn bộ 900.
- Nhánh Datadog lọc thêm 200 event debug, còn 700 gửi tới Datadog.
- Datadog index exclusion loại 300 trong số đó khỏi index, còn 400 được index.

Bảng đối chiếu:

| Điểm quan sát | Số event dự kiến |
|---|---:|
| Ứng dụng phát | 1.000 |
| Sau Agent | 900 |
| Worker source nhận | 900 |
| Worker archive destination | 900 |
| Worker Datadog destination | 700 |
| Datadog ingest theo lô này | 700 |
| Index được chọn | 400 |

Tổng output của Worker là 900 + 700 = 1.600 lượt gửi. Con số lớn hơn 900 input là do fan-out, không tự chứng minh có 700 event bị trùng bên trong cùng một đích.

Ngược lại, nếu Agent đồng thời gửi trực tiếp 700 event tới Datadog và Worker cũng gửi 700 event đó tới cùng đích, có thể tạo bản sao ngoài dự kiến. Cần record_id để phân biệt.

Trong thiết kế này, 100 event bị Agent loại sẽ không có trong archive của Worker vì Worker chưa nhận chúng. Nếu muốn archive đầy đủ cả 1.000, vị trí lọc phải thay đổi hoặc có tuyến lưu riêng đã được thiết kế.

## 11. Thứ tự xử lý quyết định dữ liệu còn thấy ở đâu

Giả sử ứng dụng phát:

```text
event=checkout_failed result=error lab_token=TOKEN12345 record_id=lab-001
```

Agent mask chuỗi token trước khi gửi:

```text
event=checkout_failed result=error lab_token=[masked] record_id=lab-001
```

Worker parse và enrich, sau đó gửi các nhánh. Phía Datadog remap severity hoặc message theo schema đầu ra.

Nếu Worker cần phân loại theo result, việc mask token không làm mất field đó. Nhưng một rule quá rộng xóa cả phần cuối message có thể làm parser Worker không còn record_id hoặc result.

Thứ tự cần thể hiện rõ:

1. Điều gì phải được loại hoặc che tại nguồn?
2. Parser phía sau còn cần cấu trúc nào?
3. Rule áp dụng trước hay sau khi phân nhánh?
4. Đích nào nhận phiên bản dữ liệu nào?
5. Cloud pipeline còn xử lý thêm gì?

Không bật cùng một phép biến đổi hai lần nếu nó không idempotent. Ví dụ nhân duration từ mili giây sang đơn vị khác ở Worker rồi làm lại ở cloud có thể tạo giá trị sai một hệ số lớn.

## 12. Phân công sở hữu quy tắc

Một bảng sở hữu đơn giản giúp hạn chế xử lý chồng lấn:

| Quy tắc | Nơi thực thi đã chọn | Đội sở hữu | Hợp đồng đầu ra |
|---|---|---|---|
| Encoding và multiline | Agent | Đội ứng dụng/hạ tầng | Một event hoàn chỉnh |
| Mask mẫu cục bộ | Agent hoặc nguồn | Đội sở hữu dữ liệu | Không còn chuỗi mẫu trên tuyến gửi |
| Chuẩn hóa schema chung nhiều đích | Worker | Đội telemetry | Field và kiểu thống nhất |
| Routing theo destination | Worker | Đội telemetry | Tập event mỗi nhánh rõ |
| Official service/status/trace trong Datadog | Tầng đã chọn và kiểm chứng | Đội observability | Reserved fields đúng |
| Chọn retention/indexing | Datadog | Đội quản trị log | Phạm vi index theo mục tiêu |

Tầng thực thi là một quyết định kiến trúc, không chỉ là nơi một cá nhân có quyền chỉnh cấu hình. Một rule có phạm vi toàn cục cần người chịu trách nhiệm khi nó ảnh hưởng nguồn ngoài dự kiến.

Tài liệu vận hành nên ghi cả vị trí rule và định danh phiên bản/deployment. Cùng một UI có cấu hình mới chưa chứng minh mọi Agent hoặc Worker đã chạy cấu hình đó.

## 13. Quan sát chính luồng xử lý

Khi thêm Worker, có thêm một dịch vụ cần vận hành. Kiểm tra sức khỏe của source, processor, destination và tài nguyên Worker.

Các nhóm bằng chứng:

| Tầng | Cần quan sát |
|---|---|
| Agent | Nguồn đang tail, lỗi quyền, bytes đọc, lỗi gửi và backlog liên quan |
| Worker source | Có nhận đúng nguồn và lượng dự kiến không |
| Worker processor | Match, lỗi xử lý, drop có chủ đích và ngoài dự kiến |
| Worker destination | Event gửi, lỗi request, độ trễ và khả năng đích nhận |
| Datadog | Intake, pipeline, fields, indexing và tài sản dùng dữ liệu |
| Ứng dụng | Lượng event phát và ID đối chiếu |

Observability Pipelines cung cấp health graphs và thông tin Worker/component để theo dõi CPU, memory, errors và dữ liệu bị bỏ theo loại. [Monitoring Pipelines](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/monitoring_pipelines/).

Không kết luận đã giảm nhiễu thành công chỉ vì log đích giảm. Cần phân biệt intentional drop theo rule với thất bại gửi, parse error hoặc nhánh không có destination phù hợp.

Dung lượng buffer và cơ chế retry có giới hạn, phụ thuộc connector và cấu hình. Không coi việc thêm Worker là bảo đảm không mất dữ liệu trong mọi sự cố đích.

## 14. Khoanh vùng khi thiếu log

Bắt đầu với một record_id được biết ứng dụng đã phát:

1. Có trong file hoặc stream gốc không?
2. Agent có chọn nguồn và có rule loại nó không?
3. Agent đang gửi tới Datadog trực tiếp hay tới Worker?
4. Worker source có nhận được không?
5. Processor nào đã thay đổi, loại hoặc phân nhánh nó?
6. Destination có gửi đúng organization/site không?
7. Phía Datadog có nhận event nhưng đổi timestamp/service không?
8. Event có bị index filter hoặc exclusion loại khỏi nơi đang tìm không?

Tình huống quan sát:

| Triệu chứng | Tầng cần kiểm tra trước |
|---|---|
| Chỉ log một file không vào | Agent path, quyền, framing và rule nguồn |
| Mọi nguồn qua Worker cùng chậm | Worker, mạng hoặc destination |
| Worker nhận nhưng một nhánh không có output | Filter/routing/processor của nhánh |
| Có Live Tail nhưng không có Log Explorer trong scope | Index, exclusion, time range và bộ lọc |
| Đến hai lần ở Datadog | Tuyến trực tiếp cùng tuyến Worker hoặc fan-out cấu hình trùng |
| Có event nhưng thiếu field/trace | Schema sau từng tầng và pipeline chuẩn hóa |
| Mất sau deploy rule mới | Phạm vi match, deployment hiệu lực và record mẫu trước/sau |

Log xuất hiện ở Live Tail nhưng không có trong tập indexed là dấu hiệu cần xem index filters/exclusions, không mặc định phải cài lại Agent. [Logs Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/).

## 15. Thử nghiệm thay đổi theo từng tầng

Dùng lô log tổng hợp có lab_run và record_id riêng. Chuẩn bị cả event cần giữ, event cần loại và event gần giống điều kiện loại nhưng vẫn phải giữ.

Ví dụ:

| record_id | Nội dung | Kỳ vọng |
|---|---|---|
| lab-001 | Health check thành công | Bị loại ở tầng đã chọn |
| lab-002 | Health check lỗi | Vẫn được giữ |
| lab-003 | Checkout error có token giả | Token bị mask, event còn |
| lab-004 | Debug dành cho archive | Có ở archive, vắng ở nhánh Datadog theo thiết kế |
| lab-005 | Error có trace ID thật trong lab | Giữ correlation qua các tầng |

Quy trình:

1. Ghi topology và tuyến gửi đang dùng.
2. Chụp cấu hình hiệu lực của tầng sẽ thay.
3. Thử rule bằng mẫu hoặc simulation phù hợp.
4. Áp dụng trong lab/phạm vi đã chọn.
5. Phát lô mới và đối chiếu từng destination.
6. Đo cả số event và bytes khi mục tiêu liên quan lưu lượng.
7. Kiểm tra trường quan trọng không bị hỏng.
8. Giữ cách trở lại cấu hình trước nếu kết quả khác hợp đồng.

Đừng đồng thời đổi Agent rule, Worker routing và index filter trong cùng một bài thử ban đầu. Một thay đổi một tầng giúp kết luận nguyên nhân rõ hơn.

## 16. Cách quyết định nơi đặt một quy tắc

Trả lời lần lượt:

| Câu hỏi | Hướng quyết định |
|---|---|
| Dữ liệu phải được xử lý trước khi rời host? | Xem ứng dụng hoặc Agent |
| Cần cùng phép biến đổi trước nhiều đích? | Xem Worker trước điểm phân nhánh phù hợp |
| Chỉ phục vụ trải nghiệm và reserved fields trong Datadog? | Xem Log Management pipeline |
| Muốn giảm số log được index nhưng vẫn có luồng khác? | Xem index/exclusion và archive đã cấu hình |
| Muốn giảm event gửi vào Datadog? | Lọc trước intake, hiểu phần dữ liệu bị bỏ |
| Tập luật phức tạp có thể làm host quá tải? | Đánh giá phân bổ xử lý và năng lực Worker |
| Field ở tầng đó chưa tồn tại? | Parse/enrich trước hoặc chọn tầng có đủ dữ liệu |
| Đội nào sẽ xử lý khi rule sai? | Chọn nơi có sở hữu và bằng chứng vận hành rõ |

Câu trả lời không phải luôn chọn một tầng duy nhất. Một thiết kế tốt có thể ghép các tầng, nhưng mỗi quy tắc cần mục đích riêng và hợp đồng đầu ra không mâu thuẫn.

## 17. Câu hỏi tự kiểm tra

- Agent xử lý log tại đâu, Worker xử lý tại đâu và UI đóng vai trò gì?
- Vì sao tạo pipeline trong UI chưa chứng minh dữ liệu đang đi qua Worker?
- Che dữ liệu tại cloud có đáp ứng yêu cầu không gửi chuỗi gốc tới Datadog không?
- Drop tại Agent khác exclusion khỏi index như thế nào?
- Vì sao log bị Agent loại không xuất hiện trong archive phía Worker?
- Tổng output Worker lớn hơn input có chắc là duplicate không?
- Vì sao không dán nguyên query Log Explorer vào mọi filter Worker?
- Khi chỉ một destination thiếu log, nên kiểm tra lớp nào trước?
- Tại sao giảm số log tìm được chưa chứng minh giảm event ingest?
- Những bằng chứng nào phân biệt intentional drop với lỗi gửi?
- Quy tắc nào cần thực hiện trước khi phân nhánh để mọi đích cùng nhận phiên bản đã xử lý?
- Làm sao giữ trace ID và timestamp không bị hỏng khi chuyển schema qua nhiều tầng?

Phân biệt đúng các tầng giúp bạn đặt xử lý theo ranh giới dữ liệu, nhu cầu định tuyến và trách nhiệm vận hành. Kết quả cần được xác nhận bằng event cụ thể đi qua đúng tuyến, với số lượng và schema đúng ở từng đích.