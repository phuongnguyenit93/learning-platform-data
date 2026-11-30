# Thêm log probe, metric probe và span probe khi được hỗ trợ

Khi logs, metrics và traces hiện có chưa đủ giải thích một lỗi, có thể cần quan sát thêm ngay tại một vị trí trong code đang chạy. Probe cho phép thu thông tin có mục tiêu ở vị trí đó trong những môi trường được Datadog hỗ trợ, thay vì lập tức thêm debug code rồi triển khai lại.

Điểm quan trọng là chọn đúng loại dữ liệu, đúng phạm vi và đúng vòng đời. Một logpoint giúp đọc trạng thái cụ thể; metric giúp đo tần suất hoặc giá trị; span giúp hiểu khoảng thời gian và quan hệ trong trace. Chúng không thay thế lẫn nhau và không mặc định có cùng khả năng trên mọi runtime.

## 1. Hiểu tên gọi trong giao diện hiện tại

Trong tài liệu hoặc phiên bản giao diện khác nhau, có thể gặp “log probe”, “logpoint”, “metric probe” hoặc “dynamic instrumentation”. Trong bài, probe là tên khái quát cho một điểm thu telemetry được cấu hình động.

Datadog hiện phân biệt:

| Nhu cầu | Khả năng sản phẩm tương ứng |
| --- | --- |
| Thu log hoặc variable snapshot để điều tra | Logpoints trong Live Debugger |
| Tạo metric từ một vị trí code | Dynamic Instrumentation metric |
| Tạo span bao thao tác được hỗ trợ | Dynamic Instrumentation span |
| Bổ sung tag vào span có sẵn | Dynamic Instrumentation span tag |

Live Debugger và Dynamic Instrumentation dùng chung nền tảng instrumentation nhưng có vòng đời khác nhau. Logpoints thuộc Debug Session có thể tự hết hạn; dynamic metrics/spans/tags tồn tại tới khi được vô hiệu hóa. [Tài liệu Dynamic Instrumentation](https://docs.datadoghq.com/tracing/trace_collection/dynamic_instrumentation/).

Không tìm một mục “Log probe” trong giao diện mới rồi kết luận dịch vụ không được hỗ trợ chỉ vì tên chức năng đã khác. Ngược lại, cũng không áp nguyên hướng dẫn của một runtime hoặc giao diện cũ lên mọi môi trường.

## 2. Bắt đầu từ một câu hỏi chưa có bằng chứng

Ví dụ `orders-api` có request tính giá chậm nhưng trace chỉ cho thấy khoảng thời gian trong service. Nhóm nghi một nhánh fallback được dùng nhiều hơn sau release.

Ba câu hỏi dẫn tới ba cách quan sát:

| Câu hỏi | Loại dữ liệu phù hợp |
| --- | --- |
| Nhánh fallback nhận đầu vào phân loại nào? | Logpoint có message/biến được chọn |
| Fallback chạy bao nhiêu lần trên traffic hiện tại? | Count metric tại ranh giới phù hợp |
| Bước tính giá mất bao lâu trong request? | Dynamic span quanh phương thức được hỗ trợ |

Không bật cả ba chỉ để “có thêm dữ liệu”. Chọn điểm quan sát nhỏ nhất có thể xác nhận hoặc bác bỏ giả thuyết. Nếu một span hiện tại chỉ thiếu thuộc tính phân loại, thêm span tag có thể đủ mà không cần một span mới.

Ghi trước kết quả mong đợi: dữ liệu nào sẽ khiến nhóm chuyển hướng điều tra, và khi nào đã đủ để dừng probe.

## 3. Kiểm tra hỗ trợ trước khi cấu hình

Khả năng thêm probe phụ thuộc tổ hợp:

```text
Datadog site và quyền của tài khoản
Language/runtime và phiên bản SDK
Datadog Agent và Remote Configuration
Cơ chế enablement của service/environment
Loại probe và vị trí code
Thông tin symbol/source của artifact đang chạy
```

Không suy “đã có APM nên mọi probe đều dùng được”. Một runtime có thể hỗ trợ method instrumentation nhưng không hỗ trợ file/line tương ứng, hoặc một tính năng đang ở trạng thái giới hạn/preview.

Với Live Debugger, kiểm tra yêu cầu của đúng ngôn ngữ, đường chuyển log và quyền đọc/ghi Debug Session. Với Dynamic Instrumentation, kiểm tra quyền quản lý instrumentation cùng phạm vi môi trường. Cấu hình đúng trong giao diện chưa đủ nếu Agent không nhận Remote Configuration hoặc SDK chưa hỗ trợ.

Nếu cần bật thủ công cho một Java service theo hướng dẫn SDK phù hợp, cấu hình có thể gồm:

```text
DD_SERVICE=orders-api
DD_ENV=staging
DD_VERSION=2.7.1
DD_DYNAMIC_INSTRUMENTATION_ENABLED=true
```

Đây chỉ là phần khai báo minh họa cho runtime được hỗ trợ, không phải thay thế toàn bộ setup Agent/SDK/permissions. Một số phiên bản hỗ trợ bật trong ứng dụng Datadog; một số đường bật thủ công có thể cần restart/rollout ban đầu. “Thêm probe không redeploy” giả định nền tảng đã sẵn sàng.

## 4. Chọn đúng artifact, method và vị trí

Một probe đúng tên class nhưng trỏ sai version có thể không cài được hoặc quan sát sai code. Trước khi thêm:

| Thông tin | Cách xác nhận |
| --- | --- |
| Service/env/version | Đúng nhóm process đang có vấn đề |
| Repository/commit | Khớp artifact đã deploy |
| Class/module và method | Đúng tên, overload/signature nếu cần |
| File/line | Chỉ dùng khi runtime và artifact hỗ trợ, line khớp bản deploy |
| Entry/exit/line scope | Biến muốn đọc có tồn tại ở thời điểm đó không? |

Source Code Integration giúp chọn vị trí và đối chiếu với code. Nếu không có source view, vẫn cần thông tin artifact/symbol đáng tin cậy; không dùng số dòng của branch đang phát triển để đặt probe vào production version cũ.

Ví dụ hợp đồng code dùng trong bài:

```java
QuoteResult calculateQuote(List<LineItem> items, String channel)
```

Giả sử:

- `channel` là một nhãn đã kiểm soát như `web`, `mobile`, `other`.
- `QuoteResult` có các field `fallbackUsed`, `itemCount` và `outcome`.
- Phương thức là đồng bộ trong ví dụ.

Các field trên là dữ liệu giả định của ứng dụng, không phải thuộc tính Datadog tự sinh.

## 5. Expression language không phải trình chạy Java tùy ý

Probe dùng expression language riêng để đọc context và định nghĩa điều kiện/giá trị. Không coi nó là nơi gọi bất kỳ method nào của ứng dụng hoặc chạy một đoạn script sửa trạng thái.

Ví dụ khái niệm:

```text
len(items)
channel == "web"
@return != null
@return.fallbackUsed == true
```

`@return` và `@duration` chỉ có ý nghĩa tại những vị trí/context được hỗ trợ, thường gắn với method exit. Metric expression phải cho ra số; condition phải cho ra Boolean. Template message dùng biểu thức trong dấu ngoặc nhọn theo cú pháp sản phẩm. [Tài liệu Expression Language](https://docs.datadoghq.com/tracing/trace_collection/dynamic_instrumentation/expression-language/).

Không thay `len(items)` bằng `items.size()` chỉ vì ứng dụng viết bằng Java. Cũng không tự dùng biểu thức số học hoặc syntax native nếu expression language hiện tại không hỗ trợ.

Phân biệt:

| Tình trạng | Ý nghĩa |
| --- | --- |
| Condition false | Dữ liệu không được emit vì điều kiện không khớp |
| Evaluation error | Biểu thức không đọc/tính được trong context |
| Redacted/missing/truncated | Giá trị bị giới hạn hoặc che theo chính sách/capture |
| Không có execution | Code chưa chạy qua điểm probe |

Không diễn giải cả bốn thành “biến bằng null” hoặc “nhánh không xảy ra”.

## 6. Log probe/logpoint: đọc trạng thái có mục tiêu

Dùng logpoint khi cần một số mẫu để hiểu dữ liệu hoặc nhánh thực thi. Với ví dụ tính giá, chọn method exit nếu runtime hỗ trợ và cần đọc kết quả.

Thiết kế message minh họa:

```text
quote outcome={@return.outcome} fallback={@return.fallbackUsed} items={@return.itemCount} channel={channel}
```

Điều kiện minh họa cho runtime hỗ trợ:

```text
@return != null && @return.fallbackUsed == true
```

Message này chỉ hợp lệ nếu các field có trong context thật và kết quả không bị redaction/capture limit ngoài ý định. Kiểm tra evaluation errors thay vì giả định template sẽ hoạt động với mọi loại return value.

Quy trình trên Live Debugger:

1. Tạo Debug Session cho đúng service/environment.
2. Chọn code location tương ứng artifact.
3. Khai message ngắn và condition phù hợp.
4. Chỉ bật capture variables cần thiết nếu message chưa đủ.
5. Áp dụng, chờ xác nhận instrumentation rồi chạy ca thử.
6. Xem log events trong session hoặc Logs Explorer theo đường ingest/index đã cấu hình.

Logpoints không dừng ứng dụng như breakpoint truyền thống. Tuy nhiên, thu/evaluate/serialize/upload vẫn là công việc runtime cần được quản lý. Live Debugger có giới hạn khác nhau giữa logpoint có capture variables và logpoint chỉ message; dữ liệu bị giới hạn không nên dùng như một bộ đếm tuyệt đối mọi lần gọi. [Tài liệu Live Debugger](https://docs.datadoghq.com/tracing/live_debugger/).

## 7. Chọn biến thay vì capture toàn bộ object graph

Một vài giá trị phân loại có thể đủ trả lời giả thuyết:

| Nên cân nhắc | Vì sao |
| --- | --- |
| `itemCount` | Kích thước công việc mà không cần payload |
| `fallbackUsed` | Nhánh xử lý |
| `outcome` thuộc tập giá trị đã định nghĩa | Kết quả thao tác |
| `channel` có số giá trị giới hạn | Phân nhóm nghiệp vụ phù hợp |

Capture toàn bộ order, customer hoặc request có thể kéo theo token, dữ liệu cá nhân, payload lớn và nhiều field không liên quan. Giới hạn depth/size hoặc redaction cũng có thể làm snapshot thiếu một phần, nên không xem snapshot là bản dump toàn bộ trạng thái ứng dụng.

Datadog có cơ chế scrubbing cho logs và variable snapshots. Dùng chính sách thu phù hợp và kiểm tra dữ liệu thực tế; không coi built-in redaction là bảo đảm mọi giá trị nhạy cảm với tên field bất kỳ đều được nhận diện. [Tài liệu Live Debugger Sensitive Data Scrubbing](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/).

Đừng mở ngoại lệ redaction chỉ để template hiện một trường chưa được hiểu. Trước hết kiểm tra câu hỏi có thể được trả lời bằng count, Boolean hoặc nhóm giá trị an toàn hơn không.

## 8. Metric probe: đếm hoặc đo giá trị theo điểm code

Metric phù hợp khi cần xu hướng/tần suất thay vì đọc từng mẫu. Chọn loại theo ngữ nghĩa:

| Loại | Ví dụ nhu cầu | Cách đọc |
| --- | --- | --- |
| Count | Số lần đi qua nhánh fallback | Đếm event tại đúng điểm instrument |
| Gauge | Một giá trị trạng thái được ghi nhận | Giá trị gần nhất theo series và cách tổng hợp |
| Histogram | Phân bố số item hoặc duration | Phân tích phân bố theo metric semantics thực tế |

Ví dụ tạo histogram cho số item tại method entry:

```text
Tên logic: orders.quote.item_count
Metric expression: len(items)
Vị trí: calculateQuote entry
Phạm vi: service=orders-api, env=staging, version=2.7.1
```

Datadog có prefix cho dynamic metric, hiện được tài liệu nêu là `dynamic.instrumentation.metric.probe.`. Xác nhận tên metric sau tạo để không thêm prefix lặp ngoài ý định. [Hướng dẫn tạo dynamic metrics](https://docs.datadoghq.com/tracing/trace_collection/dynamic_instrumentation/#creating-dynamic-metrics).

Để đếm fallback, chọn một line trong nhánh đó nếu runtime hỗ trợ line instrumentation, hoặc một method riêng thực sự đại diện cho fallback. Không đặt count ở entry của mọi quote rồi đặt tên “fallback count”. Tên metric không làm thay đổi tập execution được đếm.

Nếu đo duration bằng `@duration`, xác nhận context exit và đơn vị mà expression trả về; không tự chia/nhân bằng cú pháp số học không được hỗ trợ. Đặt đơn vị metric và công thức dashboard đúng với giá trị thực tế.

## 9. Metric probe không có cùng giới hạn với log capture

Một điểm rất quan trọng trong tài liệu Dynamic Instrumentation hiện tại: metric instrumentations chạy trên mọi invocation phù hợp và không được rate limit như logpoints có capture.

Vì vậy, một probe đặt vào method rất nóng có thể evaluate rất nhiều lần dù lượng dữ liệu metric được tổng hợp. Ví dụ:

```text
5.000 lần gọi/giây/instance
24 instance khớp phạm vi
→ khoảng 120.000 lần thực thi điểm metric mỗi giây
```

Đây là mô hình tần suất code đi qua, chưa phải số điểm dữ liệu gửi tới backend. Đừng dùng số log snapshots nhìn thấy được để ước lượng số lần metric probe chạy.

Các instrumentation có thể áp lên tất cả instance khớp service/environment/version được cấu hình. Không giả định chọn service rồi chỉ một instance nhận probe. Nếu muốn thử nhỏ, dùng phạm vi version/environment thực sự được công cụ hỗ trợ và hiểu số instance khớp.

Giữ metric name và tag ổn định. Không đưa order ID, request ID hoặc giá trị động vô hạn vào tên/tag metric. Việc dùng metric thay log chỉ giúp khi thiết kế series và tập giá trị có kiểm soát.

## 10. Span probe: làm rõ một ranh giới thời gian

Dùng dynamic span khi cần nhìn một method được hỗ trợ như một bước riêng trong trace. Ví dụ `calculateQuote` nằm giữa HTTP entry và các dependency nhưng chưa có ranh giới nghiệp vụ.

Cây trace mong muốn:

```text
HTTP POST /orders
└─ calculateQuote                 ← dynamic span tại method
   ├─ HTTP pricing-provider       ← auto instrumentation nếu có
   └─ SQL lookup                  ← auto instrumentation nếu có
```

Quy trình:

1. Chọn Span trong Dynamic Instrumentation.
2. Chọn service, environment, version và method/location được hỗ trợ.
3. Áp dụng và kiểm tra tình trạng nhận/cài instrumentation.
4. Tạo request mới đi qua method đó.
5. Mở trace để kiểm tra parent/child và duration.
6. Chạy ca lỗi có kiểm soát để kiểm tra thông tin exception theo khả năng runtime.

Dynamic span đo theo ranh giới mà instrumentation hỗ trợ. Với method trả future hoặc publisher, không mặc định duration của method bằng toàn bộ thời gian async hoàn tất. Kiểm tra hợp đồng async của tính năng/SDK trước khi dùng số đó làm end-to-end latency.

Nếu cùng method đã có `@Trace`, OpenTelemetry custom span hoặc một instrumentation khác, tránh tạo span trùng cùng ý nghĩa. Thêm probe phải giải quyết khoảng trống quan sát, không làm trace dày hơn mà khó đọc hơn.

## 11. Span probe và span tag probe phục vụ hai mục tiêu

Nếu chỉ cần phân loại theo `fallbackUsed`, có thể dùng dynamic span tag trên span phù hợp thay vì thêm một span mới.

| Lựa chọn | Khi phù hợp |
| --- | --- |
| Dynamic span | Cần thêm khoảng thời gian cho một thao tác |
| Dynamic span tag | Cần metadata cho span đã có |

Datadog cho phép chọn tag vào active span hoặc service entry span trong các trường hợp được hỗ trợ. Chọn đích có chủ ý:

```text
Tag: orders.fallback_used
Giá trị logic: kết quả fallbackUsed trong context phù hợp
Đích: span cần được tìm/nhóm theo nhu cầu điều tra
```

Nếu tag nằm trên một span con, query nhắm entry span không tự có thuộc tính đó. Ngược lại, đưa tag lên service entry có thể giúp tìm request nhưng cần bảo đảm ý nghĩa đúng cho toàn request.

Span được tạo hoặc được bổ sung tag chưa chắc đã được retention index thành đối tượng searchable riêng. Tìm trong Live/ingested data và tìm indexed history có thể khác nhau. Xác nhận cả vị trí tag và dataset trước khi kết luận probe không hoạt động.

## 12. Phân biệt cấu hình được tạo, được cài và đang phát dữ liệu

Một thao tác lưu thành công trên giao diện chỉ là đầu chuỗi:

```text
Cấu hình được tạo
    ↓ Remote Configuration/đường phân phối phù hợp
SDK nhận cấu hình
    ↓ kiểm tra location, symbol và khả năng instrument
Instrumentation được cài hoặc báo lỗi
    ↓ code thực sự chạy và điều kiện khớp
Telemetry được emit
    ↓ upload/ingest/index
Người vận hành tìm được kết quả
```

Các bước có thể mất thời gian và khác nhau giữa instance. Theo dõi diagnostics/status mà sản phẩm cung cấp; không tuyên bố “đã capture” chỉ vì đã có probe ID.

Khi chưa thấy dữ liệu, kiểm tra tuần tự:

| Tầng | Câu hỏi |
| --- | --- |
| Target | Đúng service/env/version và artifact không? |
| Delivery | Agent/SDK có nhận cấu hình không? |
| Install | Method/line có instrument được không, lỗi gì? |
| Execution | Có traffic đi qua nhánh đó không? |
| Expression | Condition có khớp, có evaluation error không? |
| Capture | Giá trị có bị redacted, giới hạn hoặc không nằm trong scope không? |
| Transport | Telemetry có đến backend không? |
| Search | Đúng nguồn, thời gian, index hoặc retention không? |

Một probe ở nhánh hiếm có thể đã cài đúng nhưng chưa emit. Trước khi tăng capture, chứng minh nhánh đã chạy bằng nguồn phù hợp.

## 13. Đọc log, metric và span cùng nhau

Ví dụ sau khi triển khai bản thử:

| Dữ liệu | Quan sát minh họa | Điều giúp trả lời |
| --- | --- | --- |
| Logpoint có điều kiện | Một số ca fallback có `itemCount` lớn | Hình dạng đầu vào trong các mẫu quan sát |
| Count metric ở nhánh fallback | Tần suất tăng trong cửa sổ có tải tương đương | Nhánh có thực sự xảy ra nhiều hơn không |
| Dynamic span | Thời gian calculateQuote tăng khi fallback chạy | Ranh giới thời gian liên quan |
| Dependency spans | Provider có timeout hoặc nhiều lần gọi | Bằng chứng để điều tra nguyên nhân sâu hơn |

Không lấy tỷ lệ logpoint có capture làm tỷ lệ fallback toàn traffic vì logpoint có thể bị giới hạn và có condition. Không cộng duration span cha với con để tính request latency.

Nếu muốn tính tỷ lệ fallback:

```text
Fallback ratio = số thao tác fallback theo nguồn đếm phù hợp
                 / số thao tác quote cùng phạm vi và cửa sổ
```

Kiểm tra mỗi quote có thể fallback nhiều lần hay không. Nếu có retry, tử số “số lần gọi fallback” không cùng đơn vị với “số quote có fallback”; cần đổi vị trí đếm hoặc đổi tên chỉ số.

Mỗi probe bổ sung một loại bằng chứng. Root cause vẫn cần được xác nhận bằng đường gọi, dữ liệu và logic code, không chỉ bằng ba biểu đồ cùng tăng.

## 14. Quản lý overhead, volume và tuổi thọ probe

Một probe không dừng chương trình vẫn có chi phí: kiểm tra điều kiện, đọc field, serialize dữ liệu, tạo telemetry và gửi đi. Trước khi mở rộng, đo CPU/memory/latency cùng lượng dữ liệu trong workload đại diện.

Một ước lượng volume log đơn giản, dùng tốc độ thực sự được phép emit sau các giới hạn:

```text
Volume ≈ log events/giây × kích thước trung bình/event × thời gian
```

Không xem đó là hóa đơn hoặc số bytes ingest chính xác; metadata, encoding, compression và pipeline có thể khác. Với metrics, quan tâm cả cardinality; với spans, quan tâm số lần gọi, kích thước metadata và retention.

Ghi một hợp đồng vận hành ngắn:

```text
Mục tiêu và giả thuyết
Service/env/version cùng code location
Loại probe và dữ liệu được phép thu
Owner
Thời gian bắt đầu và mốc xem lại
Điều kiện dừng
Cách vô hiệu hóa và kiểm tra đã dừng
```

Ghi mốc kết thúc trong tài liệu không có nghĩa công cụ tự áp TTL cho mọi loại instrumentation. Live Debugger session có cơ chế hết hạn riêng; dynamic metric/span/tag cần được vô hiệu hóa hoặc quản lý theo lifecycle thực tế.

## 15. Một ca thực hành từ giả thuyết tới gỡ probe

Giả thuyết: version 2.7.1 dùng fallback nhiều hơn vì danh sách item vượt một điều kiện mà logs hiện tại không mô tả.

### Giai đoạn 1: Chứng minh nhánh và trạng thái

Dùng logpoint tại vị trí phù hợp, chỉ ghi outcome, fallbackUsed và itemCount. Giới hạn phạm vi version/environment, đặt condition cho ca cần điều tra nếu runtime hỗ trợ. Kiểm tra symbol, evaluation và redaction bằng dữ liệu giả.

### Giai đoạn 2: Đo tần suất

Nếu cần tỷ lệ thật, thêm count metric ở điểm có semantics rõ. So với tổng quote cùng phạm vi, kiểm tra retry và các lần method bị gọi lặp.

### Giai đoạn 3: Khoanh vùng latency

Nếu vẫn chưa biết thời gian nằm trong bước nào, thêm span tại method chưa có ranh giới. Mở trace để xem phần xử lý nội bộ và dependency; không đổi sampling toàn service chỉ để làm một ca thử dễ tìm.

### Giai đoạn 4: Xác nhận và giữ quan sát cần thiết

Sau khi code và dữ liệu xác nhận nguyên nhân, triển khai fix theo quy trình. Nếu instrumentation có giá trị lâu dài, cân nhắc đưa nó thành instrumentation trong code/config được quản lý thay vì giữ một probe tạm không có owner.

### Giai đoạn 5: Dừng thu và kiểm tra lại

Disable logpoint/session và dynamic instrumentations không còn cần. Xác nhận instance nhận thay đổi và không tiếp tục emit dữ liệu mới ngoài ý định. Dữ liệu lịch sử vẫn có thể hiện theo retention; đừng nhầm nó với probe còn chạy.

## 16. Xử lý giới hạn thay vì ép một cách làm cho mọi runtime

| Giới hạn gặp phải | Hướng xử lý |
| --- | --- |
| Không hỗ trợ line instrumentation | Chọn method được hỗ trợ hoặc instrumentation trong code |
| Không có local variable tại vị trí chọn | Dùng parameter/field/return có scope phù hợp hoặc đổi vị trí |
| Expression không hỗ trợ lời gọi method | Dùng field và built-in expression hợp lệ, không tìm cách chạy code tùy ý |
| Không hỗ trợ condition cho trường hợp cụ thể | Thu hẹp target bằng cơ chế có thật hoặc dùng hướng instrumentation khác |
| Async lifecycle không thể hiện đúng | Dùng integration hoặc code-based instrumentation kiểm soát completion |
| Site/runtime chưa hỗ trợ | Dùng logs/metrics/traces hiện có và triển khai bổ sung qua quy trình code |
| Probe cài trên quá nhiều instance | Xem lại scope thực sự và số instance khớp trước khi mở rộng |
| Metric probe làm method nóng chịu thêm chi phí | Chọn điểm đo khác hoặc đưa counter ổn định vào instrumentation được quản lý |

“Không redeploy” là một lợi thế khi nền tảng và use case phù hợp. Nó không phải mục tiêu cần giữ bằng mọi giá nếu một thay đổi code nhỏ có semantics rõ và vòng đời tốt hơn.

## 17. Những sai lầm thường gặp

| Sai lầm | Cách kiểm tra lại |
| --- | --- |
| Có APM nghĩa mọi probe đều dùng được | Đối chiếu runtime/site/SDK/Agent và loại probe |
| Lưu probe thành công nghĩa đã thu dữ liệu | Kiểm tra delivery, install, execution và ingest |
| Condition không emit nghĩa biến bằng null | Xem evaluation errors, scope và traffic |
| Capture tất cả là cách nhanh nhất | Chọn giá trị tối thiểu trả lời giả thuyết |
| Built-in redaction bảo đảm mọi dữ liệu đều an toàn | Kiểm tra schema, field và policy thực tế |
| Metric probe cũng bị giới hạn như log snapshots | Đọc semantics rate limit và invocation của từng loại |
| Gauge thay cho bộ đếm tổng | Chọn metric type theo câu hỏi |
| Count entry method chính là số request | Một request có thể gọi nhiều lần hoặc retry |
| Tạo span mới chỉ để thêm một tag | Dùng span tag khi đã có ranh giới phù hợp |
| Tag trên span con tự xuất hiện trên entry span | Xác nhận đích gắn tag và query target |
| Method trả future đo được toàn bộ async job | Kiểm tra completion lifecycle hỗ trợ |
| Probe tạm sẽ tự hết hạn dù không đặt vòng đời | Phân biệt Debug Session với dynamic instrumentation lâu dài |

## 18. Bài thực hành

Trong môi trường thử nghiệm được hỗ trợ, chọn một phương thức nghiệp vụ có parameter, return value và một nhánh dự phòng rõ ràng.

Thực hiện:

1. Ghi câu hỏi cần trả lời và khả năng probe thực tế của runtime.
2. Xác nhận service/env/version, source/commit và method/location.
3. Tạo logpoint chỉ ghi những field phân loại cần thiết.
4. Kiểm tra ca condition khớp, không khớp và một expression lỗi có kiểm soát.
5. Tạo metric phù hợp, giải thích đơn vị cùng số lần point được thực thi.
6. Tạo span hoặc span tag nếu nó bổ sung thông tin chưa có.
7. Chạy workload giới hạn, đối chiếu logs, metrics, trace cùng dữ liệu đầu vào đã biết.
8. Đo overhead/volume trong phạm vi thử và kiểm tra không có dữ liệu ngoài ý định.
9. Ghi kết luận, chuyển quan sát lâu dài vào quy trình quản lý nếu cần.
10. Disable các probe tạm và xác nhận không tiếp tục có telemetry mới.

Bài thực hành đạt mục tiêu khi có thể chỉ ra probe nào trả lời câu hỏi nào, nó được áp dụng ở đâu, dữ liệu quan sát có giới hạn gì và việc thu bổ sung đã được dừng hoặc được quản lý vòng đời rõ ràng.