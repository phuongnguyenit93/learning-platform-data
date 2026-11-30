# Liên kết dữ liệu mạng với APM, logs và hạ tầng

Khi một request chậm, dữ liệu mạng có thể cho thấy RTT hoặc kết nối bất thường, APM cho biết đoạn xử lý nào kéo dài, logs giải thích lỗi cụ thể, còn metrics hạ tầng mô tả tình trạng tài nguyên. Mỗi nguồn chỉ nhìn một phần hệ thống. Liên kết đúng giúp biến các biểu đồ cùng tăng thành một giả thuyết có thể kiểm tra, thay vì quy mọi độ trễ cho mạng hoặc cho ứng dụng.

Bài học thuộc chương **Mạng và phụ thuộc**, hướng dẫn kết hợp Datadog Cloud Network Monitoring (CNM), APM, logs và hạ tầng theo định danh, phạm vi và thời gian. Các tên dịch vụ, ID, timeline và số liệu là ví dụ tự dựng. Không có thao tác cài đặt, sửa ứng dụng hay tạo tải thật được thực hiện trong bài.

## 1. Xác định mỗi nguồn trả lời điều gì

| Nguồn | Đối tượng quan sát chính | Câu hỏi điển hình | Giới hạn quan trọng |
| --- | --- | --- | --- |
| CNM | Giao tiếp giữa endpoint/workload | Luồng nào thay đổi, kết nối nào bất thường? | Không đồng nhất với từng request nghiệp vụ |
| APM | Trace và span được instrument/thu | Request chậm ở bước nào, dependency nào? | Có thể thiếu span hoặc không giữ mọi trace |
| Logs | Sự kiện do ứng dụng/nền tảng ghi | Lỗi, attempt và quyết định nào đã xảy ra? | Nội dung phụ thuộc cách ghi và pipeline |
| Host/container metrics | Tài nguyên theo đối tượng và thời gian | CPU, memory, I/O hoặc giới hạn có vấn đề không? | Tổng hợp không chỉ ra nguyên nhân từng request |
| Device/cloud telemetry | Thiết bị hoặc tài nguyên được quản lý | Đường mạng, interface, quota hoặc trạng thái nào đổi? | Phạm vi và độ trễ khác dữ liệu ứng dụng |

Mục tiêu không phải tìm một màn hình chứa mọi thứ. Cần chọn được đường chuyển từ triệu chứng sang nguồn giải thích tiếp theo, giữ đúng đối tượng trong mỗi lần chuyển.

Ví dụ một span HTTP mất hai giây chưa cho biết hai giây đó là DNS, connect, chờ server hay đọc body. Một CPU chart cao cùng lúc cũng chưa chứng minh CPU gây ra hai giây ấy. Liên kết tạo ngữ cảnh để kiểm tra, không tự hoàn thành suy luận nguyên nhân.

## 2. Phân biệt liên kết bằng ID với tương quan theo ngữ cảnh

**Liên kết theo request** dùng context như trace ID/span ID đã được tạo và truyền đúng. Một log nằm trong span đang hoạt động có thể mang ID để tìm về trace ấy.

**Tương quan theo ngữ cảnh** dùng service, endpoint, pod/host, thời gian và các chiều khác. Một flow mạng được tổng hợp có thể liên quan nhiều request, nhiều connection hoặc nhiều replica. Một điểm CPU trong một phút cũng có thể bao gồm nhiều công việc.

Không biến kiểu thứ hai thành khẳng định chính xác kiểu thứ nhất. Việc sidepanel đưa ra một tập trace liên quan không có nghĩa mỗi byte hoặc retransmit đã được ánh xạ duy nhất tới một span. Phải đọc phạm vi của dữ liệu và cách sản phẩm cung cấp liên kết.

Khi báo cáo, dùng câu rõ mức bằng chứng: “log này thuộc trace X”, “nhóm flow của cùng pod và cửa sổ có bất thường”, hoặc “CPU của host chứa pod đó tăng”. Ba câu đều hữu ích nhưng không có cùng độ chính xác.

## 3. Chuẩn bị định danh chung

Datadog Unified Service Tagging dùng `env`, `service`, `version` để tạo ngữ cảnh nhất quán giữa các loại telemetry được hỗ trợ. Version nên phân biệt các bản ứng dụng để có thể đọc tác động rollout. [Datadog: Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Một hồ sơ tự thiết kế cho app thử nghiệm:

```text
env: staging
service: orders-api
version: 2026.11.29.1
cluster: staging-a
namespace: commerce
pod: orders-api-demo-1
host/node: node-demo-a
```

Tên field trong từng nguồn không nhất thiết giống cách ghi hồ sơ này. Log có reserved `service`, CNM có chiều client/server, metrics host có identity host và tag riêng. Kiểm tra dữ liệu mẫu rồi lập cách đối chiếu.

Không kỳ vọng một biến môi trường trên app tự gắn mọi tag vào metric router hoặc cloud database. Tag chỉ được áp dụng nếu nguồn thu và cấu hình tương ứng hỗ trợ. Giữ định danh tài nguyên thật bên cạnh service logic để tránh nối nhầm các đối tượng cùng tên.

## 4. Khóa phạm vi client và server

Một request outbound có ít nhất hai phía: service gọi và service/endpoint được gọi. Trên CNM, lọc cặp tương ứng, ví dụ:

```text
client_service:orders-api server_service:inventory-api
```

Cú pháp trên minh họa tìm kiếm trong CNM, không phải query phổ quát của Logs Explorer hoặc metrics monitor. Khi chuyển nguồn, chuyển ý nghĩa bộ lọc sang field thực tế của nguồn ấy.

Ghi cả account/region/cluster khi cần phân biệt. Một `inventory-api` ở staging không phải instance production cùng tên. Một pod có thể đổi IP qua vòng đời; IP lịch sử cần được đối chiếu với metadata ở thời điểm sự cố.

Với phía đích, host của span client thường gắn với nơi app gọi đang chạy, không phải chứng minh đó là host database hay server từ xa. Xác định remote endpoint bằng thông tin phù hợp và metadata được thu, tránh gán tài nguyên client sang server chỉ vì nó xuất hiện trong cùng panel.

## 5. Đồng bộ thời gian trước khi so biểu đồ

Chọn cửa sổ tuyệt đối, ghi múi giờ và mốc sự cố. Kiểm tra timestamp thực của log đã được parser/remapper xử lý đúng. Nếu timestamp hiển thị là thời gian intake thay vì sự kiện, log có thể bị đặt muộn hơn request thực tế. [Datadog: Logs Not Showing the Expected Timestamp](https://docs.datadoghq.com/logs/guide/logs-not-showing-expected-timestamp/).

Clock lệch giữa host còn có thể làm thứ tự sự kiện nhìn không hợp lý. Không lấy timestamp client trừ timestamp server để tính một chiều latency khi chưa có cơ sở đồng bộ clock phù hợp. Ưu tiên duration do cơ chế đo cùng phạm vi cung cấp.

CNM, APM, logs và cloud metrics có độ phân giải/độ trễ khác nhau. Một spike ngắn có thể bị gom vào bucket rộng, còn cloud data có thể được bổ sung vào quá khứ sau đó. [Datadog: Cloud Metric Delay](https://docs.datadoghq.com/integrations/guide/cloud-metric-delay/).

Lúc điều tra cảnh báo, lưu cả trạng thái từng thấy lúc sự cố và dữ liệu lịch sử đã tới đủ sau đó. Một biểu đồ mở lại trông bình thường không chứng minh monitor đã có đủ dữ liệu vào lúc chạy.

## 6. Nghiệm thu log–trace correlation bằng một request

Log correlation cần trace/span context thực từ tracer hoặc instrumentation phù hợp. Log phải được gửi có cấu trúc hoặc parse thành attribute mà Datadog dùng để nối. Thấy ID dưới dạng một chuỗi trong message chưa đủ nếu pipeline không nhận đúng field. [Datadog: Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

Quy trình nghiệm thu nhỏ:

1. Gửi một request lab có thể nhận diện, không chứa dữ liệu nhạy cảm.
2. Tìm trace và span của service đang kiểm tra.
3. Tìm log phát trong span ấy, kiểm tra ID, env/service/version đã parse.
4. Chuyển log→trace và trace→log theo khả năng UI có sẵn.
5. Xác nhận đang xem cùng request, không chỉ cùng một service.

Các option injection và logging framework khác nhau theo ngôn ngữ/tracer. Chọn hướng dẫn tương thích với ứng dụng thực, không bật một biến môi trường rồi mặc định mọi logger đã phát context.

Trace và log có thể có chính sách giữ dữ liệu khác nhau. Log chứa trace ID nhưng không tìm được trace không tự chứng minh lỗi injection; có thể trace không được ingest hoặc giữ lại. Kiểm tra điều đó trước khi thay ID.

## 7. Không tự tạo hoặc biến đổi ID tùy ý

Ví dụ JSON thể hiện **hình dạng mong muốn**, với placeholder phải được tracer thay bằng giá trị thực:

```json
{
  "timestamp": "2026-11-29T03:10:00.125Z",
  "message": "outbound_call_failed",
  "service": "orders-api",
  "env": "staging",
  "version": "2026.11.29.1",
  "dd.trace_id": "<TRACE_ID_DO_TRACER_CHEN>",
  "dd.span_id": "<SPAN_ID_DO_TRACER_CHEN>",
  "dependency": "inventory-api",
  "stage": "connect",
  "attempt": 1,
  "elapsed_ms": 850
}
```

Tên field ID, format và mapping phải theo integration Datadog/OpenTelemetry đang dùng; JSON trên không phải cấu hình injection hoàn chỉnh. Giữ ID theo kiểu chuỗi và quy tắc của thư viện để tránh mất độ chính xác hoặc đổi sai biểu diễn.

Không dùng UUID tự sinh để gán vào `dd.trace_id` rồi mong nối tới trace có thật. Nếu ứng dụng có business request ID riêng, giữ field riêng và giải thích phạm vi của nó. Với async, log cần context của tác vụ đang chạy; không giữ nhầm context request trước trong thread hoặc logger dùng lại.

Không đưa trace ID, span ID hay request ID thành tag của custom metric. Các giá trị gần như duy nhất tạo cardinality lớn; dùng chúng để tra cứu sự kiện cụ thể trong nguồn phù hợp.

## 8. Bắt đầu từ tác động ứng dụng khi có request lỗi

Khoanh service, endpoint, version và khoảng thời gian. Đọc error rate, latency và lượng request từ nguồn phù hợp. Sau đó mở một số trace đại diện: thành công bình thường, thành công chậm và thất bại.

Một trace mẫu dài không đại diện toàn bộ hệ thống. Kiểm tra số lượng, phân phối và cơ chế giữ trace; tránh chọn duy nhất outlier rồi quy nguyên nhân cho mọi request. Cũng không chỉ xem trace thành công nếu timeout có thể làm span cuối thiếu hoặc không được xuất.

Đọc đường găng và ranh giới span: root kéo dài vì nhiều lời gọi nối tiếp, một dependency chậm, retry hay khoảng chưa có span? Nếu lời gọi song song, tổng duration span con có thể lớn hơn duration request; không cộng để kết luận mạng đã tiêu hết ngần ấy thời gian.

Từ đây chọn một dependency và nhóm tài nguyên cụ thể để chuyển sang CNM, thay vì mở toàn bản đồ mạng rồi tìm bằng mắt trong hàng nghìn cạnh.

## 9. Chuyển từ trace sang dữ liệu mạng theo dependency

Giữ service gọi, endpoint đích, host/pod liên quan và cửa sổ. Trong CNM, tìm cặp giao tiếp tương ứng; nếu đích chưa gắn service, dùng metadata/IP/domain được xác minh thay vì tự gán tên.

CNM sidepanel có các góc nhìn Flows, Logs, Traces và Processes để hỗ trợ chuyển giữa ngữ cảnh mạng và ứng dụng/hạ tầng. Tập trace liên quan phải được kiểm tra theo phạm vi thực tế và dữ liệu có sẵn. [Datadog: Network Analytics sidepanel](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/#sidepanel).

Đọc volume, throughput, RTT, retransmits và lỗi kết nối có được. So nhóm chậm với nhóm bình thường cùng workload nếu có thể. Một chart toàn service có thể che vài pod lỗi; đi xuống pod/host để kiểm tra mức tập trung.

Không thấy bất thường mạng không loại trừ mọi vấn đề mạng. Có thể mất coverage, thiếu kết nối mới, bucket quá rộng hoặc vấn đề nằm ngoài metric đang xem. Ghi mức bằng chứng: “không thấy trong phạm vi này”, không viết “mạng hoàn toàn bình thường”.

## 10. Bắt đầu từ mạng khi có một luồng bất thường

Nếu triệu chứng đầu là RTT/retransmits tăng hoặc connection failures trên một cặp endpoint, khoanh client/server, host/pod và thời gian. Kiểm tra lượng traffic để biết bất thường có xuất hiện cùng thay đổi nhu cầu hay không.

Sau đó mở trace liên quan để xem ứng dụng có latency/lỗi cùng phạm vi. Nếu không có APM, dùng logs và metric ứng dụng được thu, đồng thời ghi rõ chưa có ngữ cảnh từng request.

Một dependency có kết nối lỗi có thể là health check cũ, tác vụ nền hoặc retry sau khi traffic nghiệp vụ đã chuyển. Xác nhận nó nằm trên đường tác động thực tế trước khi ưu tiên như sự cố người dùng.

Khi phát hiện nhiều cặp cùng lỗi, nhóm theo host, zone hoặc đích chung để tìm phạm vi. Không coi nhiều edge đỏ là nhiều root cause; cũng không ép chúng thành một root cause nếu thời gian và điều kiện khác nhau.

## 11. Tách DNS, connect, TLS và thời gian ứng dụng

| Giai đoạn | Bằng chứng phù hợp | Dữ liệu dễ bị dùng sai |
| --- | --- | --- |
| Resolve tên | Resolver logs, DNS Monitoring, timing client | Chỉ nhìn HTTP timeout chung |
| Kết nối | TCP failures, connect timing, listener/policy | Coi HTTP 500 luôn là connect lỗi |
| TLS | Handshake timing, certificate/exception | Coi RTT TCP thấp là TLS chắc chắn tốt |
| Chờ/phản hồi app | Server span, dependency span, logs | Gán mọi thời gian client span cho mạng |
| Đọc/chuyển đổi dữ liệu | Client body processing, payload, CPU | Chỉ nhìn thời điểm server tạo response |

Connection pooling và keepalive có thể khiến nhiều request không tạo DNS/connect/TLS mới. HTTP multiplexing còn có thể cho nhiều request dùng chung một connection. Không chia connection count cho request count rồi mặc định ra một tỷ lệ thành công có ý nghĩa.

Với timeout, ghi tầng nào đặt deadline và bước nào đã hoàn tất. SDK hết tổng ngân sách khác TCP timeout do hệ điều hành. Một downstream write cũng có thể hoàn tất sau khi caller bỏ cuộc, nên kiểm tra kết quả nghiệp vụ và retry/idempotency khi cần.

## 12. Không quy đổi RTT thành latency request

TCP RTT mô tả round trip theo cơ chế đo TCP; request còn có queue, scheduling, xử lý ứng dụng, dependency và truyền dữ liệu nhiều vòng. Một API có thể mất một giây trong khi RTT chỉ vài mili giây.

Ví dụ giả định: client span 900ms, server span 820ms, RTT nhóm kết nối khoảng 2ms và retransmits không thay đổi. Bằng chứng hướng ưu tiên vào thời gian server/dependency, nhưng chưa xác định nguyên nhân CPU hay database. Cần xem breakdown và dữ liệu tài nguyên.

Không lấy `client duration - server duration` rồi gọi toàn bộ chênh lệch là latency mạng. Hai span có ranh giới đo khác, có thể thiếu context, clock hoặc gồm proxy/queue khác nhau.

Nếu RTT và lỗi TCP tăng rõ trong nhóm bị ảnh hưởng, đó là bằng chứng bổ sung cho hướng mạng. Vẫn cần đối chiếu route, phạm vi host, traffic và dữ liệu thiết bị/đường đi để khoanh nguyên nhân cụ thể.

## 13. Nối pod, container, host và process đúng thời điểm

Từ endpoint đáng chú ý, lấy pod/container/host thực ở giai đoạn sự cố. Một service logic có thể chạy trên nhiều node; một node có nhiều workload không liên quan. Phải xác định phía client hay server đang được kiểm tra.

Ví dụ sơ đồ định danh:

```mermaid
flowchart TB
    A[orders-api version B] --> B[Pod orders-b1]
    B --> C[Container app và sidecar]
    B --> D[Host node-7]
    D --> E[Zone-b]
    B -->|Giao tiếp được quan sát| F[inventory endpoint]
```

Sơ đồ là quan hệ context, không phải đường hop packet. Sidecar, host networking, NAT và endpoint quản lý có thể đổi cách attribution hiển thị. Xác nhận metadata thay vì ghép chỉ theo tên.

Khi IP được tái sử dụng hoặc pod tạo lại, inventory hiện tại có thể chỉ đối tượng mới. Ghi timestamp, container identity hoặc UID phù hợp nếu nguồn cung cấp. PID cũng có phạm vi host và vòng đời, không phải định danh toàn hệ thống.

## 14. Đọc metrics hạ tầng theo giả thuyết

Chọn metric có khả năng kiểm tra một cơ chế cụ thể:

| Giả thuyết | Dữ liệu nên đối chiếu | Giới hạn cần giữ |
| --- | --- | --- |
| Server bị CPU hạn chế | CPU usage/throttling, process và latency server | Host tổng thấp vẫn có thể có container bị limit |
| Memory/GC gây gián đoạn | Memory, GC/runtime, restart và logs | Một memory peak không đủ chứng minh leak |
| I/O chậm | Disk latency/queue, DB/storage metrics | Có thể do workload khác trên tài nguyên chung |
| Pool/thread queue | Queue/pool metrics, trace và log giai đoạn | Không phải mọi thời gian chờ đều là network |
| Host/network bị áp lực | Interface, connections, tài nguyên và lỗi cùng host | Metric tổng không ánh xạ từng request |

Metric hạ tầng không nhất thiết mang `service`. Nếu query theo service trả rỗng, xác minh bằng host/container identity thay vì tự gắn tag rộng vào mọi metric để “nối cho được”.

Giữ workload chung trong tầm nhìn. Một batch trên cùng node có thể làm API chậm; correlation theo service đơn lẻ có thể không thấy batch ấy. Process view hoặc metric phù hợp giúp tìm công việc chia sẻ tài nguyên, nếu đã được thu và có quyền xem.

## 15. Managed service, proxy và load balancer tạo các đoạn khác nhau

Đường ứng dụng có thể là client→proxy→load balancer→backend. APM có thể giữ một span logic cho dependency, còn CNM thấy các kết nối cụ thể ở vị trí được quan sát. Không ép số edge bằng số span.

Với managed database, CPU của host Agent bên cạnh nó không phải CPU database. Dùng đúng cloud/database integration hoặc DBM để đọc tài nguyên đích. Tương tự, thấy tag zone của load balancer không chứng minh backend xử lý cùng zone.

Nếu CNM chưa phân giải endpoint, kiểm tra cloud metadata/đường phân giải được hỗ trợ và cấu hình của môi trường. Không coi unknown là một service tên “unknown” có owner xác định; giữ nó thành khoảng trống cần xử lý.

Với đoạn mạng vật lý hoặc thiết bị, NDM/flow export/Network Path có thể bổ sung bằng chứng. Bản đồ phụ thuộc workload không tự chứng minh switch port nào đã chuyển packet của request.

## 16. Dùng logs để xác nhận điều ứng dụng thực sự quyết định

Logs hữu ích cho attempt, deadline còn lại, lỗi thư viện, target được chọn và kết quả nghiệp vụ. Ghi các mốc có ý nghĩa thay vì toàn bộ payload. Một trường stage phải được đo từ code/runtime, không điền theo suy đoán sau incident.

Ví dụ một request thất bại gồm ba attempt. APM có thể hiện retry thành các span riêng hoặc một span dài tùy instrumentation. Log attempt giúp xác nhận thời gian nào thuộc chờ/backoff và endpoint nào đã được chọn.

Một dòng “request sent” không chứng minh server đã nhận. Một dòng “response received” cũng cần mã/trạng thái và kết quả đúng để nói nghiệp vụ thành công. Nếu timeout xảy ra sau thao tác ghi, đối chiếu trạng thái downstream trước khi kết luận cần retry an toàn.

Logs không nên trở thành kênh thu bí mật. Tránh Authorization header, URL có credential, query parameter nhạy cảm và hostname chứa dữ liệu cá nhân. Correlation cần ID và metadata vừa đủ, không cần toàn bộ request body.

## 17. Missing link khác sự cố của hệ thống được quan sát

| Tình huống | Cần kiểm tra |
| --- | --- |
| Log có trace ID nhưng không có trace | Trace có được ingest/retained, thời gian và quyền xem |
| Trace có service nhưng không có flow mong đợi | Coverage CNM, endpoint/proxy, thời gian và group |
| CNM có flow nhưng không có APM | App đã instrument, trace được giữ, giao thức hỗ trợ |
| Service metrics có nhưng host query rỗng | Metric có service tag thật hay cần host/container filter |
| Log xuất hiện muộn | Timestamp parsing, buffering, ingestion và timezone |
| Dữ liệu chỉ thiếu với một nhóm pod | Collector/tag/runtime và vòng đời pod |

Đừng thay định dạng ID hoặc xóa bộ lọc ngẫu nhiên chỉ vì link không hiện. Kiểm tra theo chuỗi: phát dữ liệu, thu, parse/tag, ingest, giữ lại, quyền truy cập và điều kiện tìm kiếm.

Khi một nguồn thiếu, vẫn có thể làm điều tra với các nguồn còn lại nhưng cần giới hạn kết luận. Không tự điền zero hoặc gọi không có lỗi để làm bảng đầy đủ.

Với dữ liệu đã bị loại trước ingest, việc đổi query sau đó không tái tạo được quá khứ. Chuẩn bị các đường correlation quan trọng trước incident và nghiệm thu lại khi đổi tracer, logger hoặc pipeline.

## 18. Tình huống: API chậm do xử lý ở server

Dữ liệu giả định trong cùng cửa sổ và cặp dependency:

| Nguồn | Quan sát |
| --- | --- |
| APM client | Calls tới inventory tăng từ 100ms lên gần 900ms |
| APM server | Thời gian xử lý inventory tăng cùng nhóm request |
| Logs | Cùng trace có bước tính toán kéo dài, không có connect error |
| CNM | RTT và retransmits không tăng trong phạm vi đã phủ |
| Container metrics | CPU throttling tăng ở nhóm pod inventory mới |

Giả thuyết mạnh hơn là nhóm server bị giới hạn CPU hoặc công việc tính toán tăng; chưa có bằng chứng mạng là phần gây tăng chính. Kiểm tra version, workload và đoạn tính toán, rồi thử một thay đổi được phép trong lab/canary.

Không chỉ nâng CPU rồi tuyên bố root cause. Có thể bản mới tạo thuật toán tốn hơn, lượng dữ liệu lớn hơn hoặc một limit được đặt sai. Đo lại thời gian từng bước, request volume và tài nguyên để biết cơ chế nào được xác nhận.

Kết luận giữ phạm vi: “chưa thấy mạng bất thường ở nhóm đã quan sát” không phải bảo đảm mọi request hay đường mạng khác đều tốt.

## 19. Tình huống: lỗi tập trung theo host/đường mạng

Dữ liệu giả định khác: nhiều service trên node-7 đồng thời tăng connect timeout tới các đích, CNM có failures/retransmits liên quan nhóm kết nối ấy, trong khi cùng service ở node khác ổn. APM server ở các đích không cho thấy xử lý chậm tương ứng ở phần request đã nhận.

Ưu tiên kiểm tra phạm vi node-7 và đường đi: policy/config, tài nguyên host, route, interface hoặc thành phần mạng liên quan. Logs xác nhận giai đoạn connect và endpoint. Dữ liệu NDM/Network Path có thể bổ sung nếu hệ thống có và đang phủ đúng đoạn.

Một node tập trung lỗi chưa xác định ngay thiết bị hỏng. Workload trên node có thể dùng một resolver, proxy hoặc nhóm địa chỉ riêng. Cần phản chứng bằng các nguồn/destinations và phân bố workload tương đương.

Nếu thực hiện chuyển traffic hoặc thử thay cấu hình theo quyền được giao, ghi trước giả thuyết, phạm vi và điều kiện dừng. Lỗi giảm sau chuyển node vẫn cần xét việc tải, cache và đường đi cùng thay đổi trước khi kết luận tuyệt đối.

## 20. Tình huống: traffic tăng vì retry

Sau deploy, throughput mạng và connection churn tăng, CPU đích cũng tăng. Nếu chỉ đọc volume, có thể nghĩ nhu cầu người dùng tăng. APM/logs cho biết mỗi request phát nhiều attempt hơn và deadline thường bị chạm.

Đếm request nghiệp vụ, số attempt và volume cùng phạm vi. Một retry loop có thể tự khuếch đại tải rồi làm dependency chậm hơn, tiếp tục sinh retry. Mối quan hệ giữa các đường chart có hai chiều chứ không nhất thiết một nguyên nhân đơn giản.

Kiểm tra chính sách retry, backoff, deadline và idempotency của thao tác. Tăng connection pool hoặc timeout toàn cục có thể chỉ làm giữ nhiều công việc chờ hơn. Thử thay đổi đúng cơ chế trong phạm vi kiểm soát và quan sát tỷ lệ hoàn tất, latency, attempts, tải đích cùng mạng.

Không dùng số span được giữ làm số request toàn hệ thống nếu sampling không cho phép suy như vậy. Chọn metric đầy đủ phù hợp hoặc ghi giới hạn của số đếm.

## 21. Xây một timeline bằng chứng và phản chứng

Một bảng điều tra có thể dùng cấu trúc:

| Thời gian | Nguồn/đối tượng | Quan sát | Liên kết và mức chắc chắn |
| --- | --- | --- | --- |
| 10:00 | Deploy orders B | B bắt đầu nhận traffic | Mốc thay đổi xác nhận |
| 10:02 | APM endpoint | Lỗi tăng ở B | Theo metric/version được thu |
| 10:02–10:05 | CNM nhóm pod B→đích | Kết nối thất bại tăng | Tương quan theo nhóm/thời gian |
| 10:03 | Log trong trace X | Attempt connect timeout | Liên kết request bằng ID |
| 10:03–10:05 | Host liên quan | Một điều kiện tài nguyên đổi | Tương quan, cần kiểm tra cơ chế |

Cần cả điều làm giả thuyết yếu đi: host khác có cùng tài nguyên nhưng không lỗi, một đích cùng đường vẫn tốt, hoặc latency đã tăng trước deploy. Những quan sát đó giúp tránh chọn một câu chuyện thuận mắt.

Phân biệt sự kiện đo được, suy luận và bước kiểm chứng. Không viết “do network” chỉ vì network panel nằm cạnh error chart. Một kết luận tốt có thể nói rõ đang nghi phạm vi network/client nhưng chưa xác định được đoạn gây thất bại.

## 22. Chuẩn bị dashboard và đường chuyển có chủ đích

Một dashboard điều tra gọn có thể đặt tác động ứng dụng ở trên, dependency/network ở giữa và tài nguyên hai phía ở dưới. Mốc deploy/config giúp định hướng nhưng cần ghi lúc có hiệu lực thực.

Giữ bộ lọc chung có thể đối chiếu, nhưng cho phép từng widget dùng đúng field nguồn. Nếu một widget là tổng database instance còn widget APM là một version app, phải chú thích rõ. Không gắn bộ lọc version vào mọi nguồn rồi bỏ các widget rỗng khỏi view.

Chuẩn bị đường mở từ service/trace sang logs, CNM và host tương ứng. Kiểm chứng link giữ được thời gian và identity; một link mở đúng trang nhưng mất hết scope vẫn làm người trực dễ xem nhầm.

Theo dõi chất lượng telemetry như phần riêng: missing data, parse/tag lỗi và collector coverage. Đừng để dashboard toàn màu xanh chỉ vì các nguồn không còn báo hoặc monitor đang giữ trạng thái cũ.

## 23. Thực hành liên kết trên môi trường lab

Chuẩn bị hai service thử có APM, logs có cấu trúc và CNM/hạ tầng đã được phép thu. Dùng dữ liệu giả, số request giới hạn và không gửi thông báo tới kênh vận hành thật nếu chưa được giao.

### Bước 1: Nghiệm thu identity và thời gian

Gửi một request bình thường. Xác nhận env/service/version, trace/log IDs, pod/host và timestamp. Ghi nguồn nào đã có correlation chính xác, nguồn nào chỉ có context theo nhóm.

### Bước 2: Lấy đường cơ sở

Lưu một trace bình thường, log liên quan, flow dependency và metrics hai phía trong cùng cửa sổ. Chỉ kiểm tra lượng dữ liệu đủ đại diện, không bật debug hoặc payload capture rộng.

### Bước 3: Tạo chậm ở tầng ứng dụng có kiểm soát

Trong lab, dùng endpoint giả lập delay nhỏ hoặc công việc thử có hạn mức. Quan sát span server/client, log stage và network. Ghi metric nào thay đổi, metric nào không đủ dữ liệu và giới hạn diễn giải.

### Bước 4: Quan sát một lỗi kết nối lab

Dùng endpoint thử có trạng thái connect được kiểm soát, không chặn traffic production. So exception/stage ở app với dữ liệu CNM và host. Không mặc định mọi công cụ đo cùng deadline hoặc cùng số lỗi.

### Bước 5: Đặt hai giả thuyết cạnh nhau

Ví dụ chậm do server xử lý hay do connect. Viết bằng chứng ủng hộ, phản chứng và phép thử tiếp. Mục tiêu là kiểm tra chuỗi suy luận, không chọn nhãn root cause càng sớm càng tốt.

### Bước 6: Kết thúc

Dừng nguồn request, khôi phục endpoint/cấu hình lab và tắt debug bổ sung. Lưu query, mốc thời gian, link context và kết luận. Nếu một nguồn thiếu, ghi rõ phần chưa nghiệm thu thay vì cố làm mọi link trông hoàn chỉnh.

## 24. Mẫu bàn giao cuộc điều tra

```text
Tác động:
  Service/endpoint/version, thời gian và mức ảnh hưởng:

Phạm vi chung:
  Client/server, account/region/cluster:
  Pod/container/host và vòng đời liên quan:

Bằng chứng từng nguồn:
  APM: trace/span và ranh giới duration:
  Logs: ID, stage, attempt và lỗi đã parse:
  CNM: cặp endpoint, metric, hướng, grouping và coverage:
  Hạ tầng: identity, tài nguyên và nguồn đo:

Chất lượng liên kết:
  Nối chính xác bằng ID ở đâu:
  Chỉ tương quan theo context/thời gian ở đâu:
  Sampling, độ trễ, clock và dữ liệu thiếu:

Kết luận:
  Điều xác nhận, giả thuyết, phản chứng:
  Bước kiểm chứng/thay đổi tiếp, phạm vi và owner:
  Tiêu chí thành công và cách thu hồi:
```

Liên kết dữ liệu đạt yêu cầu khi giữ được cùng đối tượng và giai đoạn, đồng thời không che ranh giới của từng nguồn. APM khoanh tác động request, logs giải thích sự kiện cụ thể, CNM mô tả giao tiếp và hạ tầng giúp kiểm tra cơ chế tài nguyên. Kết hợp các bằng chứng ấy với phản chứng và phép thử có kiểm soát để đưa ra quyết định vận hành có thể kiểm tra lại.
