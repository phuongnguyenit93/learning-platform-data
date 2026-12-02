# Exception Replay và dữ liệu trạng thái tại thời điểm lỗi

Stack trace cho biết một đường code liên quan tới lỗi, nhưng thường chưa trả lời được các biến có giá trị gì và vì sao chương trình đi vào nhánh đó. Exception Replay bổ sung ngữ cảnh thực thi cùng variable snapshots cho những exception được hỗ trợ, giúp người điều tra có thêm bằng chứng ngay trong Error Tracking.

Tên “Replay” không có nghĩa Datadog tự gửi lại request, chạy lại giao dịch hoặc phục hồi nguyên một tiến trình về quá khứ. Trong workflow của bài, người vận hành xem dữ liệu đã được thu quanh một lần exception, rồi dùng nó để đặt giả thuyết và thiết kế ca tái hiện phù hợp.

## 1. Exception Replay bổ sung gì cho Error Tracking?

| Nguồn | Câu hỏi thường trả lời |
| --- | --- |
| Issue trong Error Tracking | Những lỗi nào được nhóm lại và có mức ảnh hưởng nào? |
| APM trace | Request đi qua các service/dependency ra sao? |
| Stack trace | Những frame nào liên quan tới lỗi được báo cáo? |
| Exception Replay snapshot | Giá trị trạng thái nào đã được thu ở các frame/vị trí liên quan? |
| Logs nghiệp vụ | Các sự kiện và kết quả được ứng dụng chủ động ghi lại |

Theo tài liệu Datadog hiện tại, Exception Replay hỗ trợ các exception từ APM của những runtime được liệt kê; nó không áp dụng trực tiếp cho mọi lỗi nguồn Logs hoặc RUM. Việc một issue có stack trace không tự chứng minh issue đó có dữ liệu replay. [Tài liệu Exception Replay in Error Tracking](https://docs.datadoghq.com/error_tracking/backend/exception_replay/).

Mục tiêu là giảm khoảng trống giữa “đã biết có lỗi” và “đã biết điều kiện cụ thể của một lần lỗi”. Snapshot vẫn là bằng chứng quan sát có giới hạn, không phải kết luận root cause hoàn chỉnh.

## 2. Hiểu đúng “trạng thái tại thời điểm lỗi”

Dữ liệu có thể gồm local variables, parameters và thông tin của các frame được capture theo cơ chế runtime. Cần đọc chúng cùng vị trí và thời gian capture.

Không nên suy rằng một snapshot là:

- Bản chụp nguyên tử của mọi thread trong tiến trình.
- Toàn bộ heap hoặc tất cả field của mọi object.
- Toàn bộ request body và response từ dependency.
- Trạng thái database đúng cùng thời điểm.
- Lịch sử thay đổi mọi biến trước khi exception xảy ra.

Ví dụ một biến `itemCount` bằng 0 ở frame đã capture là bằng chứng tại frame/lần thu đó. Nó chưa cho biết biến được đặt thành 0 ở đâu, có bị thread khác thay đổi không hoặc mọi occurrence cùng issue đều có giá trị giống nhau.

Với nhiều frame hoặc nhiều sample, không ghép các giá trị từ những occurrence khác nhau thành một trạng thái tưởng tượng của cùng request. Giữ định danh sample, trace/span liên quan, version và timestamp trong quá trình điều tra.

## 3. Điều kiện sử dụng cần kiểm tra

Các yếu tố quan trọng:

| Nhóm | Cần xác nhận |
| --- | --- |
| Nguồn lỗi | Exception thuộc APM và đường instrumentation được hỗ trợ |
| Runtime/SDK | Ngôn ngữ, phiên bản SDK và các giới hạn runtime |
| Agent/site | Agent cùng Datadog site có hỗ trợ chức năng |
| Enablement | Môi trường/service thực sự đã bật theo đường cấu hình phù hợp |
| Remote Configuration | Cần thiết cho những đường bật/quản lý trong ứng dụng tương ứng |
| Identity | Service, env, version khớp artifact đang chạy |
| Dữ liệu snapshot | Đường log ingest/index và quyền xem đáp ứng yêu cầu |

Đường bật mặc định, trong giao diện hoặc qua biến môi trường có yêu cầu phiên bản khác nhau. Không lấy phiên bản tối thiểu của một cách bật áp cho tất cả cách còn lại. Kiểm tra bảng setup cho tổ hợp SDK/Agent đang dùng.

Một khai báo bật thủ công có thể là:

```text
DD_EXCEPTION_REPLAY_ENABLED=true
```

Đây là phần cấu hình minh họa, không thay thế setup APM, Agent, identity và support. Nếu cấu hình runtime yêu cầu restart/rollout để nhận biến, việc sửa manifest chưa làm process cũ tự nhận giá trị mới. Cũng cần kiểm tra nguồn cấu hình có quyền ưu tiên thực tế, không chỉ một toggle trên giao diện.

## 4. Hiểu đường dữ liệu snapshot

Có thể hình dung:

```text
Exception xảy ra trên đường APM được hỗ trợ
    ↓
SDK chọn/capture ngữ cảnh theo cơ chế và giới hạn
    ↓
Redaction và giới hạn dữ liệu tại đường thu
    ↓
Snapshot được gửi như dữ liệu log có liên kết APM
    ↓
Ingest/index/retention theo cấu hình
    ↓
Error Tracking hiển thị sample cùng ngữ cảnh replay
```

Vì snapshot và span có đường lưu/tìm kiếm liên quan nhưng khác nhau, trace có thể còn trong khi snapshot không còn khả dụng, hoặc snapshot đã được thu nhưng không tìm được trong phạm vi quyền/thời gian/index hiện tại.

Exception Replay snapshots dùng nguồn `source:dd_debugger` theo hướng dẫn Datadog. Kiểm tra tuyến log này thay vì chỉ xem log file nghiệp vụ của ứng dụng. Cấu hình index cần giữ được dữ liệu mong muốn và không bị một tuyến ưu tiên trước loại ngoài ý định.

Log đi vào index đầu tiên có filter khớp; exclusion filters có thể loại log khỏi indexing. Một index đặt sau catch-all không tự cứu được log đã đi vào tuyến trước. [Tài liệu Logs Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

Không mở retention rộng cho toàn bộ logs chỉ để sửa một khoảng trống snapshot. Xác định đúng source, phạm vi và yêu cầu lưu dữ liệu trước.

## 5. Bắt đầu điều tra từ issue và một occurrence cụ thể

Khi có lỗi cần xem:

1. Chọn đúng service, môi trường và khoảng thời gian.
2. Mở issue, đọc error type/message và các sample.
3. Xác định sample có Exception Replay data.
4. Ghi version, timestamp, process cùng trace/span liên quan.
5. Mở stack/frame và variable data được cung cấp.
6. Đối chiếu code của artifact tương ứng.

Query được Datadog hướng dẫn để tìm errors có dữ liệu debug đã capture là:

```text
@error.debug_info_captured:true
```

Dùng trong Error Tracking Explorer phù hợp, kết hợp phạm vi service/env và thời gian cần điều tra. Cú pháp field và giao diện cần được xác nhận theo nguồn hiện tại; không thay nó thành một query log tùy ý rồi kỳ vọng cùng kết quả.

Một issue có thể có nhiều sample theo nhiều version. Chọn đúng occurrence cần giải thích, đặc biệt trong rolling deployment. Sample cuối cùng của issue không tự đại diện cho mọi request của release mới.

## 6. Nối stack với source code đúng version

Source Code Integration giúp hiển thị code preview và các giá trị đã capture trong ngữ cảnh source phù hợp. Điều cần tin cậy không chỉ là tên file mà còn là commit/build của artifact đang chạy.

Ví dụ lỗi ở:

```text
UnitPriceCalculator.calculate
OrderPricingService.quote
OrderController.create
```

Nếu source preview trỏ branch mới hơn production, một số dòng hoặc local variables có thể đã khác. Đối chiếu version/deployment với repository reference trước khi diễn giải.

Stack được báo cáo cũng có ngữ nghĩa theo tracer. Datadog mô tả rằng stack trên error span có thể là stack ở nơi lỗi được xử lý, không luôn là chính vị trí throw trong mọi ngôn ngữ/phiên bản. Không bỏ qua cause chain hoặc cho rằng frame đầu hiển thị luôn là nơi tạo nguyên nhân gốc. [Tài liệu Stack Traces in Error Tracking](https://docs.datadoghq.com/tracing/error_tracking/stack_traces/).

Đọc từ frame ứng dụng có ý nghĩa, sau đó đi lên caller để xem dữ liệu tới từ đâu. Một frame framework ghi nhận exception thường là ranh giới quan sát, chưa phải đoạn code cần sửa.

## 7. Đọc giá trị null, bị che và thiếu dữ liệu khác nhau

| Hiển thị/tình trạng | Cách diễn giải đúng |
| --- | --- |
| `null` được capture rõ | Giá trị null của biến/field tại điểm thu tương ứng |
| Redacted | Giá trị đã bị che; chưa biết giá trị thực |
| Truncated/limited | Chỉ có một phần theo giới hạn capture/serialization |
| Không có biến | Có thể ngoài scope, không được chọn/capture hoặc thiếu thông tin runtime |
| Capture/evaluation error | Đường đọc hoặc biểu diễn giá trị gặp lỗi |
| Không có snapshot cho occurrence | Chưa có bằng chứng trạng thái qua Exception Replay cho occurrence đó |

Không biến “redacted” thành chuỗi rỗng trong ca tái hiện, cũng không điền `null` cho mọi biến không hiển thị. Những lựa chọn đó sẽ tạo một đầu vào mới không được snapshot chứng minh.

Nếu một collection chỉ hiển thị một phần, không kết luận đó là toàn bộ collection. Nếu có count/size được thu, đọc thêm thông tin đó; vẫn kiểm tra ý nghĩa theo công cụ và giới hạn.

Một số biến có thể đã thay đổi qua các bước xử lý. Chỉ so sánh các giá trị khi biết chúng thuộc frame/vị trí và occurrence nào. “Cùng tên biến” ở hai method không làm chúng trở thành cùng một đối tượng.

## 8. Redaction là một phần của bằng chứng

Exception Replay áp dụng cơ chế che dữ liệu, bao gồm mode và các quy tắc theo identifier/type theo khả năng runtime. Strict và Targeted có mức thu/che khác nhau; tên field, kiểu dữ liệu và mẫu nhạy cảm có thể ảnh hưởng những gì được hiển thị.

Dùng tài liệu scrubbing để hiểu chính sách và kiểm chứng bằng dữ liệu thử; không đổi mode hoặc nới identifier rules chỉ vì một field bị che trong lúc điều tra. Có thể câu hỏi được trả lời bằng số, Boolean hoặc nhãn phân loại thay vì nội dung gốc. [Tài liệu Sensitive Data Scrubbing](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/).

Ví dụ:

| Câu hỏi | Dữ liệu thường đủ để bắt đầu |
| --- | --- |
| Có chia cho 0 không? | Giá trị divisor hoặc count đã capture |
| Có dùng fallback không? | Boolean hoặc kết quả nhánh |
| Danh sách có vượt ngưỡng không? | Count/kích thước phù hợp |
| Token nào chính xác đã dùng? | Thường không cần để bắt đầu; kiểm tra trạng thái xác thực và metadata an toàn |

Snapshot là dữ liệu ứng dụng cần quyền truy cập và retention phù hợp. Khi đưa vào báo cáo hoặc ca kiểm thử, trích phần cần thiết hoặc tạo dữ liệu giả giữ đúng đặc tính gây lỗi, không sao chép nguyên context thật sang nơi khác.

## 9. Ví dụ một exception do dữ liệu không thỏa invariant

Code Java minh họa:

```java
BigDecimal calculateUnitPrice(BigDecimal total, int itemCount) {
    return total.divide(
            BigDecimal.valueOf(itemCount),
            2,
            RoundingMode.HALF_UP);
}
```

Giả sử nhóm có một sample ArithmeticException và snapshot ghi nhận:

```yaml
service: orders-api
env: staging
version: 2.7.1
frame: UnitPriceCalculator.calculateUnitPrice
observed_variables:
  itemCount: 0
  total: REDACTED
  fallbackUsed_in_related_frame: false
```

Đây là mẫu ghi chép minh họa, không phải schema snapshot thực tế của Datadog. `fallbackUsed` ở frame liên quan chỉ được dùng khi đã xác nhận nó thuộc cùng occurrence và có ý nghĩa tương ứng.

Có thể kết luận hẹp rằng divisor từ `itemCount` bằng 0 trong lần thực thi được quan sát, phù hợp với exception chia cho 0. Chưa thể kết luận mọi lỗi cùng issue đều có cùng nguyên nhân, hoặc `total` có một giá trị cụ thể.

Các câu hỏi tiếp theo:

- Hợp đồng `calculateUnitPrice` có cho phép order rỗng không?
- Validation ở caller có bị bỏ qua trên một nhánh không?
- `itemCount` là dữ liệu nhận vào, số sau lọc hay số sau loại phần tử lỗi?
- Có thay đổi code/config trong version này ảnh hưởng count không?
- Có đường song song hoặc cập nhật trạng thái khiến count khác dự kiến không?

Không sửa bằng cách âm thầm thay 0 thành 1 chỉ để exception biến mất. Cần chọn hành vi đúng với nghiệp vụ, chẳng hạn từ chối đầu vào không hợp lệ hoặc xử lý order rỗng theo hợp đồng rõ ràng.

## 10. Từ snapshot tới ca tái hiện an toàn

Bản capture có thể cho một điều kiện quan trọng nhưng thiếu phần lớn môi trường. Xây một ca tối thiểu từ invariant đã biết:

```text
Đầu vào giả:
  itemCount = 0
  total = một số tiền giả hợp lệ cho bài thử

Đường chạy:
  gọi cùng method/caller theo hợp đồng cần kiểm tra

Kỳ vọng trước sửa:
  tái hiện failure phù hợp hoặc xác nhận còn điều kiện thiếu

Kỳ vọng sau sửa:
  hành vi với order rỗng đúng hợp đồng, không có phép chia không hợp lệ
```

Nếu không tái hiện được, không sửa snapshot bằng cách đoán thêm giá trị để buộc ra exception rồi gọi đó là cùng lỗi. Ghi những gì còn thiếu: cấu hình, trạng thái dependency, dữ liệu đã qua biến đổi, concurrency hoặc lifecycle.

Với lỗi liên quan đồng thời, giá trị của một snapshot có thể chưa mô tả thứ tự sự kiện giữa các thread. Cần thêm evidence như log timeline, trace relation, lock state hoặc kiểm thử concurrency phù hợp.

Với lỗi gọi dịch vụ ngoài, dùng dữ liệu giả và stub/môi trường thử để tái hiện loại response/timeout. Không phát lại nguyên request giao dịch thật chỉ vì tên tính năng có chữ Replay.

## 11. Không nhầm capture mới với phục hồi lịch sử

Nếu tính năng chưa bật tại thời điểm lỗi cũ, bật hôm nay không tự lấy lại các biến của request đã kết thúc hôm qua. Nó tạo khả năng thu dữ liệu của những occurrence phù hợp trong tương lai theo cơ chế SDK.

Một số runtime cần quan sát exception trước khi có thể capture ở occurrence tiếp theo. Ngoài ra, rate limit, loại frame và các giới hạn thu có thể làm không có snapshot ngay lần đầu thử.

Khi xác minh:

```text
Thời điểm bật/hiệu lực cấu hình
    ↓
Lần phát sinh exception mới có kiểm soát
    ↓
Điều kiện capture thực sự được thỏa
    ↓
Snapshot mới được ingest/index
```

Không dùng sample cũ chỉ có stack để chứng minh bật không thành công. Ngược lại, một snapshot lịch sử còn lưu không chứng minh process mới đang tiếp tục capture sau khi cấu hình đã thay đổi.

## 12. Rate limit làm snapshot khác bộ đếm lỗi

Exception Replay có giới hạn capture để kiểm soát chi phí. SDK còn có các cấu hình về khoảng cách capture, số frame hoặc giới hạn phân tích tùy ngôn ngữ và phiên bản. Đọc cấu hình đúng runtime thay vì sao chép giá trị của SDK khác. [Tham chiếu cấu hình Java SDK](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Vì vậy:

- Một issue nhiều occurrences có thể chỉ có một số ít snapshots.
- Snapshot count không phải error count hoặc failed-request count.
- Những snapshot nhìn thấy được không tự là mẫu ngẫu nhiên đại diện mọi biến thể đầu vào.
- Một frame không có dữ liệu có thể do giới hạn thu, không phải frame đó không chạy.

Ví dụ 10.000 lỗi và 2 snapshots không cho phép kết luận “chỉ 2 request có giá trị biến bất thường”. Chỉ có thể nói có hai lần capture được quan sát theo giới hạn hiện tại.

Dùng Error Tracking/traffic metrics thích hợp để đo tác động và dùng snapshots để giải thích từng trường hợp. Nếu thiếu coverage cho một giả thuyết cụ thể, cân nhắc một logpoint/probe có mục tiêu trong môi trường được hỗ trợ, thay vì lập tức giảm mọi giới hạn capture.

## 13. Quy trình khi chưa thấy dữ liệu replay

| Dấu hiệu | Điều cần kiểm tra |
| --- | --- |
| Issue chỉ từ Logs hoặc RUM | Nguồn đó không tự đáp ứng phạm vi APM Exception Replay |
| APM có lỗi nhưng không có snapshot | Enablement, support, occurrence mới và capture limits |
| Có snapshot ở version cũ, không có ở mới | Rollout, SDK/runtime khác, identity và thời điểm cấu hình hiệu lực |
| Một số frame không có variables | Scope/symbol, frame exclusions và giới hạn capture |
| Variables bị che | Redaction mode/identifier/type rules và dữ liệu thử |
| Đã có debug capture metadata nhưng không mở được | Quyền, khoảng thời gian, index/retention và liên kết dữ liệu |
| Logs `source:dd_debugger` không có trong tìm kiếm | Tuyến ingest/index, exclusion filters, quota và thời gian |
| Capture không tới ngay lần đầu | Runtime có thể cần occurrence tiếp theo và có rate limit |
| Chỉ một số instance hoạt động | SDK, Agent, config và artifact theo từng nhóm |

Đừng đổi mọi thành phần cùng lúc. Tách lỗi theo chuỗi: supported source → cấu hình hiệu lực → capture → upload → indexing → quyền/tìm kiếm. Mỗi bước cần một bằng chứng.

Nếu cần xem diagnostic logs, thu trong phạm vi và thời gian vừa đủ. Không đưa toàn bộ startup environment hoặc snapshot vào một báo cáo công khai để chẩn đoán một cờ cấu hình.

## 14. Kết hợp với logpoints, traces và profiling

Mỗi công cụ có điểm mạnh khác nhau:

| Công cụ | Khi nên dùng |
| --- | --- |
| Exception Replay | Cần context của exception được hỗ trợ |
| Live Debugger logpoint | Cần quan sát một điều kiện/nhánh không nhất thiết ném exception |
| Dynamic span/tag | Cần ranh giới thời gian hoặc phân loại bổ sung trong trace |
| APM trace | Cần đường gọi service/dependency và tác động request |
| Continuous Profile | Cần code dùng CPU, allocation hoặc chờ tài nguyên theo nguồn hỗ trợ |

Live Debugger cho phép đặt điểm quan sát có điều kiện và có vòng đời Debug Session. Nó không tự biến thành bản ghi đầy đủ của mọi lần lỗi; cần quản lý rate limit, location, capture và dữ liệu tương tự. [Tài liệu Live Debugger](https://docs.datadoghq.com/tracing/live_debugger/).

Ví dụ `itemCount=0` đã được thấy nhưng chưa biết nó trở thành 0 sau bước nào. Có thể thêm logpoint chỉ ghi count và nhãn nhánh tại ranh giới xử lý trước đó, trong phạm vi thử phù hợp. Không cần capture toàn bộ order ở mọi dòng.

Nếu snapshot chỉ cho thấy thread chờ, dùng trace/profile/runtime evidence để xác định khoảng chờ, dependency hoặc lock. Một local variable không phải phép đo thời gian hay bằng chứng về lịch lập lịch của các thread khác.

## 15. Kiểm chứng fix bằng dữ liệu và hành vi

Sau khi xác nhận nguyên nhân:

1. Viết ca kiểm chứng từ invariant/đường chạy đã biết, dùng dữ liệu giả.
2. Sửa logic theo hợp đồng nghiệp vụ.
3. Kiểm tra ca bình thường, ca biên và ca thất bại liên quan.
4. Triển khai theo phạm vi được quản lý, ghi version và thời điểm.
5. So sánh error rate/occurrences trong workload thích hợp.
6. Kiểm tra các request mới đi qua nhánh đã sửa.
7. Xác nhận không chuyển failure thành kết quả nghiệp vụ sai hoặc lỗi khác.

Trong ví dụ order rỗng, fix có thể là validation rõ hoặc hỗ trợ trường hợp rỗng theo thiết kế. Ca sau sửa cần kiểm tra cả HTTP status/kết quả, thông điệp phù hợp và đường xử lý; không chỉ kiểm tra ArithmeticException không còn xuất hiện.

Không có snapshot mới sau fix chưa đủ chứng minh lỗi hết, vì capture có thể bị giới hạn. Cần nguồn lỗi và traffic độc lập với số snapshot, cùng ca tái hiện từng gây lỗi.

Nếu lỗi hiếm hoặc theo batch, ghi thời gian cần quan sát tiếp. Resolve issue phải dựa trên bằng chứng triển khai và kiểm chứng của nhóm, không chỉ việc bảng Variables đang trống.

## 16. Quản lý dữ liệu, quyền và vòng đời cấu hình

Trạng thái thu và trạng thái lưu là hai việc riêng:

```text
Tắt capture mới
    ≠
Xóa dữ liệu snapshot đã lưu
```

Khi đổi cấu hình hoặc dừng thu, xác nhận nó có hiệu lực trên đúng service/environment/process. Dữ liệu cũ còn hiển thị có thể do retention; dữ liệu mới không xuất hiện có thể do rate limit. Dùng timestamp để phân biệt.

Với một sự cố, bản ghi điều tra nên chứa:

| Nội dung | Mục đích |
| --- | --- |
| Issue/sample/trace links | Giữ đường truy ngược bằng chứng |
| Service/env/version/time | Không trộn các occurrence khác nhau |
| Frame và giá trị cần thiết | Nêu điều kiện đã quan sát |
| Field bị che/thiếu | Giới hạn kết luận |
| Giả thuyết và ca tái hiện | Nối từ bằng chứng tới hành động |
| Fix và version triển khai | Kiểm chứng kết quả |
| Owner và thời điểm xem lại cấu hình | Quản lý thu dữ liệu tiếp tục |

Không sao chép raw snapshots vào mọi ticket hoặc message. Dùng link có quyền và phần tóm tắt tối thiểu; giữ các artifact chẩn đoán theo chính sách dữ liệu đang áp dụng.

## 17. Những kết luận dễ sai

| Kết luận vội | Cách hiểu cần sửa |
| --- | --- |
| Replay tự chạy lại request lỗi | Đây là workflow xem context đã thu, không tự thực thi giao dịch |
| Bật hôm nay sẽ có locals của lỗi hôm qua | Dữ liệu chỉ có nếu đã được thu cho occurrence phù hợp |
| Có stack là chắc có replay | Nguồn, support và capture còn cần đáp ứng |
| Snapshot là toàn bộ process tại một thời điểm nguyên tử | Nó là phần context được capture với giới hạn |
| Field không hiện nghĩa null | Có thể redacted, ngoài scope, thiếu hoặc bị giới hạn |
| Mọi sample cùng issue có cùng trạng thái | Cần đọc từng occurrence và grouping |
| Một snapshot chứng minh mọi lỗi có cùng nguyên nhân | Nó chỉ trực tiếp chứng minh trường hợp được capture |
| Số snapshot là số request lỗi | Rate limit và capture policy làm hai đơn vị khác nhau |
| Không có snapshot mới là fix đã thành công | Kiểm tra traffic/error metrics và ca tái hiện |
| Nới redaction là bước đầu tiên để debug | Ưu tiên dữ liệu số/Boolean/phân loại đủ mục tiêu |
| Trace còn thì snapshot luôn còn | Retention, indexing và quyền có thể khác |
| Thay divisor 0 thành 1 là đã sửa lỗi | Cần giữ đúng hợp đồng nghiệp vụ |

## 18. Bài thực hành

Trong môi trường thử nghiệm được hỗ trợ, dùng một lỗi APM có thể tạo có kiểm soát bằng dữ liệu giả.

Thực hiện:

1. Ghi runtime/SDK/Agent, service/env/version và cách bật Exception Replay.
2. Xác nhận tuyến snapshot logs, retention và quyền xem cần thiết.
3. Tạo occurrence mới phù hợp, đọc giới hạn capture của runtime trước khi kỳ vọng dữ liệu.
4. Tìm sample có replay, ghi timestamp, version và trace/span liên quan.
5. Đọc một frame có biến quan trọng, phân biệt giá trị thật với redacted/missing/truncated.
6. Đối chiếu source của artifact đã deploy, không dùng branch khác để giải thích số dòng.
7. Viết giả thuyết từ bằng chứng hẹp và tạo ca tái hiện tối thiểu bằng dữ liệu giả.
8. Sửa theo hợp đồng, kiểm tra ca bình thường và ca biên liên quan.
9. Đối chiếu kết quả sau triển khai bằng traffic/errors, không chỉ số snapshots.
10. Ghi điều đã xác nhận, dữ liệu còn thiếu và cách quản lý cấu hình thu tiếp theo.

Bài thực hành đạt mục tiêu khi có thể dùng snapshot để giải thích một điều kiện lỗi cụ thể, biết giới hạn của trạng thái đã thu và chuyển bằng chứng đó thành ca kiểm chứng cùng thay đổi đúng nghiệp vụ.