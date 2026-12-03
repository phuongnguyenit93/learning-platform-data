# Rò rỉ bộ nhớ, giữ dữ liệu ngoài ý muốn và tích lũy cache

## 1. Vì sao bộ nhớ tiếp tục tăng dù chương trình vẫn hoạt động?

Một dịch vụ có thể khởi động với mức sử dụng bộ nhớ thấp, xử lý yêu cầu bình thường trong vài giờ rồi tăng dần RAM cho đến khi bị hệ điều hành kết thúc. Một ứng dụng desktop có thể mở và đóng nhiều tài liệu nhưng bộ nhớ không giảm. Một worker có thể xử lý xong công việc nhưng vẫn giữ hàng nghìn đối tượng đã dùng. Những hiện tượng này thường được gọi chung là «memory leak», dù nguyên nhân có thể rất khác nhau.

Ba tình huống cần phân biệt:

- **Rò rỉ bộ nhớ (memory leak):** vùng nhớ hoặc đối tượng không còn cần thiết nhưng không được thu hồi hoặc không thể được allocator/runtime tái sử dụng theo cách dự kiến.
- **Giữ dữ liệu ngoài ý muốn (unintended retention):** đối tượng vẫn còn reachable hoặc còn được xem là đang sử dụng vì một tham chiếu, cache, listener, queue hay cấu trúc quản lý chưa được loại bỏ.
- **Tích lũy cache (cache accumulation):** cache giữ dữ liệu để tăng tốc nhưng thiếu giới hạn, chính sách hết hạn hoặc cơ chế loại bỏ phù hợp, khiến dung lượng tăng theo thời gian.

Bài học thuộc chương **Vòng đời bộ nhớ** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Các nguyên lý áp dụng cho chương trình native, runtime có garbage collector, dịch vụ đa luồng, ứng dụng desktop, tiến trình nền và hệ thống phân tán.

**Ý chính:** bộ nhớ tăng không tự động chứng minh có memory leak. Cần xác định dữ liệu nào còn được giữ, ai đang giữ nó, vì sao nó còn sống, và liệu mức tăng có phù hợp với tải cũng như chính sách cache hay không.

## 2. Phân biệt leak, retention, cache growth và working set

| Hiện tượng | Điều đang xảy ra | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Memory leak** | Bộ nhớ không còn được sử dụng nhưng không được giải phóng hoặc thu hồi đúng cách | Thành phần nào không giải phóng vùng nhớ/tài nguyên? |
| **Unintended retention** | Đối tượng vẫn được tham chiếu nên runtime xem là còn sống | Tham chiếu nào đang giữ đối tượng và vì sao? |
| **Cache growth** | Cache tiếp tục giữ thêm mục mà không có giới hạn/eviction phù hợp | Cache có giới hạn dung lượng, TTL và chính sách loại bỏ không? |
| **Working set tăng hợp lý** | Chương trình giữ nhiều dữ liệu hơn vì tải, số phiên hoặc tập dữ liệu đang hoạt động tăng | Mức tăng có tương ứng với tải và có giảm khi tải giảm không? |
| **Allocator retention** | Đối tượng đã được giải phóng nhưng allocator giữ trang để tái sử dụng | Bộ nhớ đã free có được trả về hệ điều hành hay vẫn nằm trong arena/cache? |
| **Fragmentation** | Bộ nhớ trống bị chia thành các vùng khó tái sử dụng cho yêu cầu mới | Có đủ tổng dung lượng nhưng không có block phù hợp không? |

Các hiện tượng có thể cùng tồn tại. Ví dụ, cache không giới hạn có thể tạo unintended retention; allocator sau khi thu hồi đối tượng có thể vẫn giữ trang để tái sử dụng; RSS do đó không giảm ngay.

## 3. Vòng đời bộ nhớ ở mức khái quát

Một vùng nhớ hoặc đối tượng thường đi qua các giai đoạn:

1. **Cấp phát (allocation):** runtime/allocator cấp vùng lưu trữ hoặc tạo đối tượng.
2. **Khởi tạo (initialization):** dữ liệu được thiết lập theo trạng thái ban đầu hợp lệ.
3. **Sử dụng (use):** một hoặc nhiều thành phần đọc, ghi hoặc truyền tham chiếu tới dữ liệu.
4. **Ngừng sử dụng (last use):** chương trình không còn cần dữ liệu cho công việc hiện tại.
5. **Giải phóng/thu hồi (deallocation/reclamation):** vùng nhớ được trả lại cho allocator hoặc runtime thu hồi đối tượng.
6. **Tái sử dụng/trả hệ thống:** allocator có thể dùng lại vùng nhớ cho yêu cầu mới hoặc trả một phần trang về hệ điều hành.

Điểm dễ gây nhầm là **ngừng sử dụng về mặt nghiệp vụ** và **được runtime xem là có thể thu hồi** không nhất thiết xảy ra cùng lúc. Nếu còn tham chiếu, đối tượng có thể vẫn sống. Nếu vùng nhớ đã được free, allocator vẫn có thể giữ nó trong heap để tái sử dụng thay vì trả ngay cho hệ điều hành.

```mermaid
flowchart TD
    A["Cấp phát vùng nhớ / tạo đối tượng"] --> B["Khởi tạo và sử dụng"]
    B --> C["Công việc kết thúc / không còn cần"]
    C --> D{"Còn tham chiếu hoặc owner?"}
    D -->|"Có"| E["Đối tượng vẫn được giữ"]
    E --> F["Tìm và loại bỏ tham chiếu không cần"]
    F --> D
    D -->|"Không"| G["Runtime/allocator có thể thu hồi"]
    G --> H["Tái sử dụng hoặc trả trang cho hệ điều hành"]
```

Sơ đồ mô tả ý tưởng chung. Với quản lý bộ nhớ thủ công, chương trình gọi thao tác giải phóng; với garbage collection, runtime xác định đối tượng không còn reachable; với tài nguyên hệ thống, cần thao tác đóng/thu hồi tương ứng.

## 4. Memory leak trong quản lý bộ nhớ thủ công

Trong mô hình cấp phát/giải phóng tường minh, chương trình hoặc thành phần sở hữu vùng nhớ phải giải phóng khi không còn sử dụng. Nếu đường thực thi bỏ qua bước đó, vùng nhớ có thể bị mất khả năng truy cập nhưng allocator vẫn xem là đang được cấp phát.

Ví dụ pseudocode:

    function process_item(item):
        buffer = allocate_large_buffer()
        if item_is_invalid(item):
            return error
        use(buffer, item)
        free(buffer)
        return success

Ở nhánh dữ liệu không hợp lệ, hàm trả về trước khi gọi free. Mỗi lần nhánh này xảy ra, một buffer có thể bị rò rỉ.

### Nguyên nhân thường gặp

- Nhánh lỗi hoặc return sớm bỏ qua giải phóng.
- Một đối tượng được cấp phát nhưng con trỏ duy nhất tới nó bị ghi đè/mất.
- Hai thành phần cùng giả định bên kia chịu trách nhiệm giải phóng.
- Exception hoặc long jump bỏ qua cleanup thủ công.
- Cấu trúc dữ liệu xóa phần tử nhưng không giải phóng phần tài nguyên được cấp riêng.
- Tái cấp phát thất bại nhưng chương trình làm mất địa chỉ vùng nhớ cũ.

### Hướng phòng ngừa

- Dùng một quy tắc ownership rõ: ai tạo, ai được chuyển quyền, ai giải phóng.
- Gom cleanup vào một đường thoát hoặc dùng cơ chế scope/RAII/defer tương ứng với môi trường.
- Dùng wrapper quản lý vòng đời thay cho nhiều lệnh cấp phát/giải phóng rải rác.
- Kiểm tra cả đường thành công, lỗi, timeout, cancel và exception.
- Dùng công cụ phát hiện leak trong môi trường kiểm thử.

## 5. Vì sao garbage collection không loại bỏ mọi memory leak?

Trong runtime có garbage collector (GC), đối tượng thường được thu hồi khi không còn reachable từ các **GC roots** theo quy tắc của collector. GC giúp giảm nhiều lỗi quên giải phóng bộ nhớ thủ công, nhưng không tự biết đối tượng nào còn cần thiết về mặt nghiệp vụ.

Nếu một đối tượng không còn hữu ích nhưng vẫn được tham chiếu từ biến toàn cục, cache, listener, queue hoặc một object sống lâu, nó vẫn reachable. Collector phải giữ nó vì chương trình vẫn có thể truy cập.

Ví dụ:

    global_registry = []

    function handle_request(request):
        response = build_response(request)
        global_registry.append(response)
        send(response)

Nếu mỗi request đều thêm response vào registry nhưng không bao giờ loại bỏ, các response vẫn reachable từ biến toàn cục. GC không thể tự kết luận chúng đã hết giá trị nghiệp vụ.

**GC thu hồi đối tượng không còn reachable; GC không thay thế chính sách quản lý dữ liệu và vòng đời của ứng dụng.**

## 6. Reachability và GC roots

**Reachability (khả năng truy cập theo đồ thị tham chiếu)** mô tả việc một đối tượng có thể được đi tới từ một tập điểm gốc mà runtime xem là còn sống hay không.

GC roots có thể bao gồm:

- Biến toàn cục hoặc biến static đang được runtime theo dõi.
- Biến cục bộ và thanh ghi của các thread đang hoạt động.
- Stack frame và trạng thái tiếp tục của runtime.
- Handle được runtime đăng ký để giữ đối tượng.
- Một số vùng nhớ native hoặc callback mà runtime được thông báo là đang chứa tham chiếu.

Nếu đối tượng A được tham chiếu từ root, A có thể giữ B; B có thể giữ C. Cả chuỗi đều reachable dù ứng dụng chỉ còn dùng A.

```mermaid
flowchart TD
    ROOT["GC root: global registry"] --> A["Object A"]
    A --> B["Object B"]
    B --> C["Object C"]
    ROOT2["Một root khác"] --> D["Object D"]
    X["Object X"] -.-> Y["Object Y"]
```

Trong sơ đồ, A, B, C và D reachable từ roots; X và Y không có đường đi từ root nên có thể được GC thu hồi nếu không có root ẩn khác. Chu kỳ X tham chiếu Y và Y tham chiếu X không tự giữ chúng sống nếu cả cụm không còn reachable từ bất kỳ root nào.

### Chu kỳ tham chiếu không luôn là leak

Hai đối tượng tham chiếu lẫn nhau có thể tạo chu kỳ. Với collector theo reachability/tracing, chu kỳ không còn đường đi từ root vẫn có thể được thu hồi. Với một số cơ chế reference counting thuần túy, chu kỳ có thể giữ bộ đếm tham chiếu lớn hơn 0 và cần cycle collector, weak reference hoặc thiết kế tránh chu kỳ.

## 7. Unintended retention: đối tượng vẫn sống vì tham chiếu còn tồn tại

**Unintended retention** xảy ra khi một đối tượng còn được giữ bởi một tham chiếu hợp lệ về mặt kỹ thuật, nhưng tham chiếu đó tồn tại lâu hơn nhu cầu thực tế.

Ví dụ thường gặp:

- Registry toàn cục giữ mọi request đã xử lý.
- Listener đăng ký nhưng không được hủy khi màn hình hoặc thành phần bị đóng.
- Callback giữ closure capture tới một object lớn.
- Queue giữ các job đã hoàn tất hoặc job không thể xử lý.
- Thread-local giữ context của request trước sau khi worker xử lý xong.
- Cache giữ key có cardinality không giới hạn.
- Bảng session không xóa session hết hạn.

Khác với leak do mất con trỏ trong quản lý thủ công, retention thường có thể lần theo một đường tham chiếu cụ thể. Câu hỏi chính là **ai đang giữ đối tượng và tại sao đối tượng đó chưa được loại bỏ?**

## 8. Các nguồn giữ tham chiếu ngoài ý muốn

| Nguồn giữ | Cách giữ dữ liệu | Dấu hiệu cần xem |
| --- | --- | --- |
| **Global/static registry** | Một root sống lâu giữ danh sách hoặc map đối tượng | Số entry tăng theo thời gian |
| **Event listener/subscription** | Publisher giữ listener; listener có thể giữ toàn bộ thành phần đăng ký | Thành phần đã đóng vẫn xuất hiện trong heap |
| **Callback/closure** | Hàm callback giữ biến được capture từ phạm vi bên ngoài | Closure giữ object lớn hơn mức cần thiết |
| **Queue/backlog** | Công việc chờ xử lý giữ payload và context | Queue depth và tuổi message tăng |
| **Thread-local storage** | Worker thread giữ dữ liệu qua nhiều tác vụ | Bộ nhớ tăng theo số thread hoặc sau request lớn |
| **Session/connection registry** | Entry không được xóa khi phiên kết thúc | Session/connection count tăng liên tục |
| **Timer/scheduler** | Timer chưa hủy giữ callback và đối tượng liên quan | Callback tiếp tục tồn tại sau khi component đóng |
| **Diagnostic history** | Log buffer, trace hoặc history giữ bản sao payload | Bộ nhớ tăng khi bật telemetry/debug |

### Listener và subscription

Một thành phần đăng ký listener với event bus. Nếu không hủy subscription khi thành phần kết thúc, event bus có thể tiếp tục giữ listener. Listener lại giữ tham chiếu tới UI, request context hoặc dữ liệu lớn.

Biện pháp:

- Hủy subscription trong thao tác dispose/close.
- Dùng subscription token có vòng đời rõ ràng.
- Dùng weak listener nếu mô hình và semantics cho phép.
- Kiểm thử tạo rồi hủy thành phần lặp lại để xem số listener có quay về mức nền không.

### Closure và callback

Closure có thể giữ các biến trong phạm vi nơi callback được tạo. Nếu callback chỉ cần một ID nhỏ nhưng capture cả request context lớn, đối tượng lớn vẫn có thể sống lâu.

Biện pháp:

- Capture đúng dữ liệu cần thiết.
- Hủy callback/timer khi công việc kết thúc.
- Tránh giữ toàn bộ object graph nếu chỉ cần một giá trị nhỏ.
- Kiểm tra callback bất đồng bộ có còn được đăng ký sau cancel/timeout không.

## 9. Cache: giữ dữ liệu có chủ đích nhưng cần chính sách

Cache lưu bản sao hoặc kết quả đã tính để giảm truy cập nguồn chậm. Cache thường giúp cải thiện latency và giảm tải hệ thống phía sau, nhưng mỗi entry đều tiêu thụ bộ nhớ và có thể giữ các đối tượng liên quan.

Một cache được thiết kế tốt cần trả lời:

1. **Giới hạn dung lượng:** tối đa bao nhiêu entry hoặc byte?
2. **Thời hạn:** entry có hết hạn theo TTL hay theo một sự kiện?
3. **Chính sách loại bỏ:** khi đầy thì bỏ entry nào?
4. **Cardinality:** key có thể tăng không giới hạn theo người dùng, URL, request hay phiên không?
5. **Kích thước entry:** có entry lớn bất thường hoặc giữ cả object graph không?
6. **Tính nhất quán:** khi dữ liệu nguồn đổi, cache được cập nhật hoặc invalidated ra sao?
7. **Quyền riêng tư:** dữ liệu nhạy cảm có được lưu cache quá lâu hoặc vượt phạm vi người dùng không?

### Cache không giới hạn

    cache[key] = result

Nếu key mới xuất hiện liên tục và không có eviction, số entry sẽ tăng theo tổng số key từng gặp, không phải chỉ theo số key đang được sử dụng. Một dịch vụ có thể bị tăng bộ nhớ ngay cả khi mỗi entry nhỏ.

### Cache có giới hạn

    cache.set(key, result)
    while cache.size > MAX_ENTRIES:
        cache.evict_least_recently_used()

Pseudocode minh họa cache có giới hạn số entry. Trong hệ thống thực tế, có thể cần giới hạn theo byte thay vì chỉ số entry vì kích thước mỗi entry khác nhau.

## 10. TTL, eviction và invalidation

Ba cơ chế thường dùng để quản lý vòng đời cache:

- **TTL (time to live):** entry hết hạn sau một khoảng thời gian kể từ khi được tạo hoặc làm mới.
- **Eviction:** loại bỏ entry để giải phóng chỗ khi cache đạt giới hạn hoặc theo chính sách.
- **Invalidation:** đánh dấu entry không còn hợp lệ khi dữ liệu nguồn hoặc điều kiện phụ thuộc thay đổi.

| Chính sách | Cách hoạt động | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| **LRU** | Loại entry ít được truy cập gần đây nhất | Giữ dữ liệu có tính locality | Một luồng truy cập quét qua nhiều key có thể đẩy entry hữu ích ra |
| **LFU** | Ưu tiên giữ entry được dùng thường xuyên | Phù hợp khi tần suất truy cập ổn định | Có thể giữ entry cũ từng phổ biến |
| **FIFO** | Loại entry được thêm sớm nhất | Đơn giản | Không xét mức độ sử dụng |
| **TTL** | Hết hạn theo thời gian | Giới hạn tuổi dữ liệu | Nhiều entry hết hạn cùng lúc có thể tạo tải dọn dẹp |
| **Size-based** | Giữ tổng dung lượng dưới ngưỡng | Kiểm soát byte tốt hơn | Cần ước lượng kích thước entry và chi phí đo |

TTL và eviction không thay thế hoàn toàn nhau. Một cache có TTL dài nhưng không dọn entry hết hạn khỏi cấu trúc có thể vẫn giữ metadata và tham chiếu. Một cache có giới hạn số entry nhưng không có invalidation có thể giữ dữ liệu cũ. Cần chọn kết hợp phù hợp với semantics của dữ liệu.

## 11. Cardinality cao và key khó kiểm soát

**Cardinality** là số lượng giá trị phân biệt của một trường/key. Cache theo một tập key hữu hạn như mã quốc gia thường có cardinality thấp. Cache theo URL đầy đủ, query tùy ý, user-generated ID hoặc chuỗi tìm kiếm có thể có cardinality rất cao.

Ví dụ:

- Cache theo loại tiền tệ có thể chỉ có vài trăm key.
- Cache theo từng URL chứa query string ngẫu nhiên có thể tạo hàng triệu key.
- Cache theo ID phiên có thể tăng theo tổng số phiên từng tạo nếu không xóa phiên hết hạn.

Biện pháp:

- Chuẩn hóa key và bỏ phần không ảnh hưởng kết quả.
- Không cache mọi đầu vào tùy ý nếu hit rate thấp.
- Giới hạn theo byte và số entry.
- Dùng TTL/eviction và theo dõi key cardinality.
- Tránh dùng dữ liệu người dùng không tin cậy làm key có thể tạo vô hạn biến thể.

## 12. Queue và backlog cũng giữ bộ nhớ

Một queue chứa message đang chờ xử lý. Mỗi message có thể giữ payload, metadata, retry state và tham chiếu tới context. Nếu tốc độ producer cao hơn tốc độ consumer trong thời gian dài, queue tăng và giữ ngày càng nhiều bộ nhớ.

Không nên gọi mọi backlog là memory leak. Đây có thể là trạng thái tải thật; tuy nhiên, nếu queue không có giới hạn hoặc backpressure, nó có thể làm tiến trình hết bộ nhớ.

### Các biện pháp

- Giới hạn số message hoặc tổng byte trong queue.
- Áp dụng backpressure để giảm tốc producer.
- Đặt timeout, retry limit và dead-letter policy.
- Tránh giữ payload lớn nếu chỉ cần ID để tải dữ liệu khi xử lý.
- Theo dõi queue depth, tuổi message lâu nhất và tốc độ producer/consumer.
- Khi hủy job, loại bỏ payload và tham chiếu liên quan nếu không còn cần.

### Backpressure

Backpressure là cơ chế truyền tín hiệu ngược khi thành phần nhận không theo kịp thành phần gửi. Producer có thể chờ, giảm tốc, từ chối yêu cầu hoặc ghi dữ liệu vào một hàng đợi bền vững có giới hạn. Mục tiêu là giữ lượng công việc đang chờ trong giới hạn mà hệ thống có thể chịu.

## 13. Thread-local và context giữ dữ liệu quá lâu

Thread-local storage hữu ích để giữ context riêng cho từng worker thread, chẳng hạn request ID, vùng cấp phát hoặc trạng thái giao dịch. Nhưng thread pool thường tái sử dụng thread cho nhiều request; nếu context không được xóa sau mỗi request, dữ liệu của request trước có thể sống suốt vòng đời worker.

Ví dụ:

    thread_local current_request_context

    function handle(request):
        current_request_context = build_context(request)
        process(request)
        // thiếu bước clear/reset context

Nếu context giữ payload lớn, session hoặc tham chiếu tới object graph, mỗi worker có thể giữ lại dữ liệu sau khi xử lý xong.

Biện pháp:

- Dùng scope/context manager tự động reset khi kết thúc tác vụ.
- Xóa hoặc thay giá trị TLS ở cả đường thành công, lỗi và cancel.
- Tránh lưu dữ liệu lớn trong TLS nếu chỉ cần một phần nhỏ.
- Kiểm tra số worker và lượng dữ liệu còn giữ sau mỗi request.

## 14. Object pool và cache có thể trở thành nguồn retention

Object pool tái sử dụng đối tượng để tránh chi phí tạo mới. Sau khi một đối tượng được trả về pool, nó không còn được dùng cho tác vụ hiện tại nhưng vẫn được pool giữ để tái sử dụng.

Điều này là chủ đích nếu pool có giới hạn. Nếu pool không giới hạn, mỗi đợt tải đỉnh có thể làm pool giữ lại số lượng đối tượng rất lớn ngay cả khi tải đã giảm.

### Nguy cơ phổ biến

- Pool giữ tối đa số đối tượng từng cần trong đợt tải cao.
- Đối tượng trả về pool vẫn giữ payload hoặc tham chiếu tới tài nguyên lớn.
- Pool không reset trạng thái nhạy cảm trước khi tái sử dụng.
- Nhiều pool riêng cho từng thread giữ tổng bộ nhớ lớn.
- Đối tượng được lấy khỏi pool nhưng không bao giờ được trả lại.

### Chính sách pool

- Đặt max size và giới hạn theo byte nếu kích thước không đồng đều.
- Reset các trường và tham chiếu không cần trước khi trả về pool.
- Trim pool khi tải giảm hoặc khi có memory pressure.
- Theo dõi số object đang dùng, số object nhàn rỗi và tuổi object trong pool.
- Đảm bảo thao tác acquire/release an toàn giữa các thread.

Pool không phải lúc nào cũng cải thiện hiệu năng. Với allocator hiện đại, cấp phát đối tượng nhỏ có thể đã rất rẻ; pool phức tạp đôi khi làm tăng retention và contention.

## 15. Resource leak và memory leak

Một chương trình có thể không rò rỉ heap nhưng vẫn rò rỉ tài nguyên hệ thống. Ví dụ: tệp không được đóng, socket không được giải phóng, lock không được nhả hoặc handle hệ điều hành bị giữ.

| Loại tài nguyên | Dấu hiệu | Hậu quả |
| --- | --- | --- |
| **File descriptor/handle** | Số handle mở tăng liên tục | Không mở thêm được tệp/socket |
| **Socket/kết nối** | Connection pool không trả kết nối hoặc session không timeout | Cạn kết nối, cạn port hoặc tăng tải server |
| **Lock** | Lock không được nhả khi lỗi | Deadlock hoặc thread chờ vô hạn |
| **Timer/subscription** | Timer/listener vẫn hoạt động sau khi component đóng | Callback và object graph tiếp tục được giữ |
| **GPU/device resource** | Buffer/texture/context không được giải phóng | Cạn bộ nhớ thiết bị hoặc tài nguyên driver |
| **Native allocation** | Vùng nhớ ngoài heap được cấp nhưng không giải phóng | RSS tăng dù heap managed ổn định |

Resource leak và memory leak có thể liên quan nhưng cần đo riêng. Ví dụ, một file handle bị rò rỉ có thể chỉ chiếm ít bộ nhớ nhưng cuối cùng làm dịch vụ không thể mở file mới.

### Quy tắc quản lý tài nguyên

- Đóng tài nguyên trong mọi đường thoát.
- Dùng scope-based cleanup hoặc cơ chế tự động đóng khi phù hợp.
- Đặt timeout cho kết nối và giao dịch.
- Có giới hạn pool và kiểm tra việc trả tài nguyên.
- Ghi log khi số handle/kết nối vượt ngưỡng.

## 16. Native memory, managed heap và RSS

Một tiến trình có thể sử dụng nhiều loại bộ nhớ:

- **Managed heap:** đối tượng do runtime/GC quản lý.
- **Native heap:** vùng nhớ được cấp phát qua allocator native hoặc thư viện bên ngoài.
- **Stack:** stack của các thread.
- **Memory-mapped regions:** vùng ánh xạ tệp, thư viện hoặc shared memory.
- **GPU/device memory:** tài nguyên bộ nhớ do thiết bị/driver quản lý.

Do đó, heap managed ổn định không chứng minh toàn bộ process memory ổn định. Một thư viện native có thể tăng allocation; số thread tăng có thể làm stack footprint tăng; mapping hoặc buffer thiết bị có thể làm tổng tài nguyên tăng.

### Các chỉ số cần phân biệt

| Chỉ số | Ý nghĩa | Giới hạn khi chẩn đoán |
| --- | --- | --- |
| **Managed heap used** | Bộ nhớ đối tượng mà runtime quản lý đang được sử dụng | Không bao gồm mọi native allocation hoặc mapping |
| **Heap committed/reserved** | Phần heap runtime đã xin hoặc dành chỗ | Có thể lớn hơn lượng đối tượng đang sống |
| **RSS/working set** | Trang của tiến trình đang hiện diện trong RAM theo cách công cụ báo cáo | Có thể gồm shared pages, stack, native và mapping |
| **Private bytes/private dirty** | Phần bộ nhớ riêng của tiến trình theo định nghĩa nền tảng | Không nhất thiết bằng lượng đối tượng hữu ích |
| **Virtual size** | Không gian địa chỉ ảo được map hoặc reserve | Không phải RAM vật lý thực dùng |
| **Native allocation** | Bộ nhớ cấp ngoài managed heap | Có thể cần profiler/allocator diagnostics riêng |
| **GPU memory** | Bộ nhớ thiết bị hoặc driver quản lý | Có thể không phản ánh trong heap/RSS thông thường |

Một ứng dụng có thể giải phóng nhiều đối tượng nhưng RSS vẫn cao vì allocator giữ trang để tái sử dụng. Ngược lại, heap managed ổn định nhưng RSS tăng do native allocation hoặc thread stack.

## 17. Fragmentation và allocator retention không nhất thiết là leak

**Fragmentation (phân mảnh)** xảy ra khi bộ nhớ trống không được bố trí theo dạng phù hợp với các yêu cầu cấp phát. Có thể phân biệt:

- **Internal fragmentation:** block được cấp lớn hơn dữ liệu cần, phần chênh bị lãng phí.
- **External fragmentation:** vùng trống bị chia nhỏ, không tạo thành block đủ lớn cho yêu cầu cần thiết.

**Allocator retention** xảy ra khi allocator giữ lại các trang đã được giải phóng ở mức đối tượng để tái sử dụng trong tương lai. Nó có thể không trả trang về hệ điều hành ngay.

Ví dụ: một workload tạo nhiều đối tượng ngắn hạn, sau đó giải phóng. Heap có thể trở về trạng thái có nhiều block trống, nhưng các trang vẫn được allocator giữ. RSS không giảm dù đối tượng không còn sống.

### Cách phân biệt

- Nếu số đối tượng sống và retained size tăng liên tục, tìm retention/leak.
- Nếu đối tượng sống giảm nhưng allocator committed/RSS vẫn cao, xem allocator retention hoặc fragmentation.
- Nếu RSS tăng trong khi heap managed ổn định, xem native memory, stack, mapping hoặc device resource.
- Nếu bộ nhớ tăng cùng queue depth hoặc số request đang chạy, xem backlog và giới hạn concurrency.

## 18. Đo và quan sát xu hướng bộ nhớ

Một ảnh chụp tại một thời điểm thường không đủ để kết luận leak. Cần quan sát theo thời gian và gắn dữ liệu bộ nhớ với tải ứng dụng.

### Các số liệu nên thu thập

| Nhóm | Số liệu |
| --- | --- |
| **Process** | RSS, private bytes, virtual size, số thread, số handle |
| **Runtime/heap** | Heap used, committed, số đối tượng sống, số lần GC, pause time |
| **Allocator** | Tổng allocation, free, active bytes, retained pages, fragmentation |
| **Cache** | Entry count, byte size, hit/miss, eviction, expiration, key cardinality |
| **Queue** | Queue depth, tổng byte, tuổi message, producer/consumer rate |
| **Resource pool** | Connection count, idle/in-use, timeout, acquire/release failures |
| **Workload** | Request rate, concurrency, session count, payload size, job duration |

### So sánh sau khi tải giảm

Một phép thử hữu ích:

1. Ghi nhận baseline khi dịch vụ nhàn rỗi.
2. Tạo tải ổn định trong khoảng thời gian xác định.
3. Dừng tải và chờ công việc đang xử lý hoàn tất.
4. Ghi lại heap used, RSS, cache size, queue depth và resource count.
5. Lặp lại chu kỳ vài lần.

Nếu sau mỗi chu kỳ mức nền tăng đều, cần điều tra retention, leak hoặc cache không giới hạn. Nếu mức dùng tăng trong lúc tải rồi giảm về vùng ổn định, đó có thể là working set hoặc cache có chính sách hợp lý.

Không nên yêu cầu RSS phải trở về đúng con số ban đầu ngay lập tức. GC, allocator, page cache và hệ điều hành có thể giữ bộ nhớ để tái sử dụng.

## 19. Heap snapshot và cách tìm đối tượng đang được giữ

Với runtime có heap profiler, **heap snapshot** ghi lại các đối tượng đang tồn tại tại một thời điểm cùng quan hệ tham chiếu mà công cụ có thể quan sát.

Khi so sánh hai hoặc nhiều snapshot:

- Tìm loại đối tượng tăng số lượng hoặc tổng kích thước.
- Xem **retained size**: lượng bộ nhớ có thể được giải phóng nếu một đối tượng và các đối tượng chỉ được giữ thông qua nó trở nên không reachable.
- Tìm **dominator**: đối tượng mà mọi đường đi từ root tới một nhóm đối tượng đều phải đi qua.
- Lần theo đường tham chiếu từ root để tìm thành phần giữ đối tượng.
- So sánh sau khi đóng màn hình, kết thúc request hoặc xóa cache để xem đối tượng có biến mất không.

### Shallow size và retained size

- **Shallow size** là kích thước trực tiếp của một đối tượng, không tính toàn bộ đối tượng khác mà nó tham chiếu.
- **Retained size** ước lượng lượng bộ nhớ sẽ trở nên có thể thu hồi nếu đối tượng đó không còn giữ các đối tượng phụ thuộc chỉ qua nó.

Một registry có shallow size nhỏ nhưng retained size rất lớn nếu nó giữ một danh sách gồm hàng triệu object. Vì vậy, chỉ sắp xếp theo kích thước từng object có thể bỏ sót root gây retention.

### Ví dụ đường giữ đối tượng

    GC root
      -> GlobalEventBus
          -> ListenerRegistry
              -> Listener
                  -> ClosedWindow
                      -> ImageCache
                          -> nhiều image buffer

Nếu cửa sổ đã đóng nhưng listener chưa bị gỡ khỏi registry, toàn bộ object graph phía dưới có thể tiếp tục sống. Sửa đúng chỗ là hủy subscription hoặc loại bỏ listener theo vòng đời, không phải chỉ xóa một trường dữ liệu ngẫu nhiên trong image buffer.

## 20. Chẩn đoán native leak và managed retention

### Managed retention

Dấu hiệu:

- Heap snapshot cho thấy số object sống tăng.
- Một số root như static registry, listener, queue hoặc cache giữ object graph lớn.
- Sau khi dừng tải, số đối tượng sống không giảm như kỳ vọng.

Hướng xử lý: so sánh snapshot, tìm dominator và đường tham chiếu, sau đó sửa vòng đời hoặc chính sách giữ dữ liệu.

### Native memory leak

Dấu hiệu:

- RSS/private bytes tăng nhưng managed heap tương đối ổn định.
- Native allocator báo số allocation đang sống tăng.
- Thư viện ngoài hoặc buffer native có vòng đời không khớp.

Hướng xử lý: dùng native memory profiler, allocator statistics, leak detector hoặc tracing phù hợp với nền tảng. Kiểm tra API cấp phát/giải phóng và đường lỗi trong thư viện native.

### Resource leak

Dấu hiệu:

- Số file handle, socket, connection hoặc GPU resource tăng.
- Lỗi «too many open files», cạn connection pool hoặc không tạo được tài nguyên mới.
- Heap không nhất thiết tăng tương ứng.

Hướng xử lý: theo dõi acquire/release, đóng trong mọi đường thoát, đặt timeout và kiểm tra owner.

## 21. Cache accumulation: cách thiết kế giới hạn

Một cache cần giới hạn rõ ràng theo một hoặc nhiều chiều:

| Kiểu giới hạn | Ví dụ | Khi hữu ích |
| --- | --- | --- |
| **Số entry** | Tối đa 10.000 key | Entry tương đối đồng đều |
| **Tổng byte** | Tối đa 256 MiB | Kích thước entry khác nhau |
| **Theo tenant/user** | Giới hạn 100 MiB mỗi tenant | Tránh một tenant chiếm toàn bộ cache |
| **TTL** | Entry hết hạn sau 15 phút | Dữ liệu có thời gian hợp lệ rõ |
| **Idle timeout** | Loại entry không được truy cập trong một khoảng thời gian | Dữ liệu có locality |
| **Admission policy** | Chỉ cache khi key có khả năng được dùng lại | Tránh cache các key chỉ xuất hiện một lần |

Ngoài giới hạn, cần có:

- Metric cho entry count, byte size, hit rate và eviction rate.
- Chính sách khi cache đầy: loại entry, từ chối cache hay fallback.
- Cơ chế xử lý entry đang được sử dụng khi eviction.
- Invalidation khi nguồn dữ liệu thay đổi.
- Kiểm thử key cardinality cao và payload bất thường.

### Hit rate cao không chứng minh cache an toàn

Cache có thể có hit rate tốt nhưng vẫn tăng bộ nhớ không giới hạn. Hit rate đo tỷ lệ truy cập tìm thấy entry; nó không đo tổng dung lượng hoặc tuổi của dữ liệu. Cần xem hit rate cùng byte size, entry count và eviction.

## 22. Kiểm soát backlog và concurrency

Một hệ thống có thể tạo nhiều đối tượng tạm vì số request đang xử lý cùng lúc quá lớn. Nếu mỗi request giữ 2 MiB dữ liệu và có 500 request đồng thời, riêng phần dữ liệu theo request đã có thể cần khoảng 1.000 MiB, chưa tính overhead.

Đây không nhất thiết là leak; đó có thể là **mức concurrency vượt quá capacity**.

Các biện pháp:

- Giới hạn số request/job đang chạy đồng thời.
- Dùng bounded queue và backpressure.
- Giới hạn kích thước payload.
- Đặt timeout và hủy công việc không còn cần thiết.
- Stream dữ liệu lớn thay vì giữ toàn bộ trong RAM.
- Tránh tạo nhiều bản sao không cần thiết của payload.
- Dùng batch size phù hợp và giải phóng batch sau khi xử lý.

Khi concurrency giảm, bộ nhớ theo request nên giảm theo. Nếu không, cần kiểm tra các tham chiếu còn sót hoặc cache giữ dữ liệu sau khi request hoàn tất.

## 23. Phòng ngừa bằng thiết kế vòng đời

Một số nguyên tắc có thể giảm cả leak lẫn retention:

1. **Ownership rõ ràng:** mỗi tài nguyên có owner chịu trách nhiệm đóng/giải phóng.
2. **Scope rõ ràng:** dữ liệu tạm gắn với request, transaction, task hoặc component có điểm kết thúc.
3. **Cleanup có cấu trúc:** xử lý cả success, error, timeout, cancellation và exception.
4. **Giới hạn cấu trúc giữ dữ liệu:** cache, queue, registry, history và pool cần cap/TTL/eviction.
5. **Tránh tham chiếu dài hạn không cần thiết:** không để callback hoặc listener giữ object graph sau khi component kết thúc.
6. **Giảm dữ liệu capture:** callback chỉ giữ trường cần dùng, không giữ toàn bộ context lớn.
7. **Quản lý thread-local:** reset context sau mỗi tác vụ trong thread pool.
8. **Theo dõi tài nguyên ngoài heap:** file, socket, native buffer, GPU và connection.
9. **Thiết kế backpressure:** không cho producer tạo công việc nhanh hơn khả năng xử lý vô hạn.
10. **Kiểm thử vòng đời lặp:** tạo, dùng, đóng và lặp lại component/request nhiều lần để phát hiện mức nền tăng.

## 24. Tình huống vận dụng: dịch vụ xử lý ảnh

Một dịch vụ nhận ảnh, tạo thumbnail và lưu kết quả. Sau vài giờ, RSS tăng từ 500 MiB lên 4 GiB dù số request hiện tại không cao.

### Những giả thuyết khác nhau

| Giả thuyết | Bằng chứng cần tìm | Hướng xử lý |
| --- | --- | --- |
| Image cache không giới hạn | Cache entry/byte tăng theo số ảnh từng xử lý | Đặt byte cap, TTL, eviction và normalize key |
| Listener giữ request context | Heap snapshot có đường từ event registry tới ảnh/request | Hủy listener sau tác vụ, giảm closure capture |
| Queue backlog | Queue depth/tuổi message tăng | Bounded queue, backpressure, tăng consumer phù hợp |
| Native image buffer leak | RSS tăng nhưng managed heap ổn định; native allocation còn sống tăng | Kiểm tra release buffer và API thư viện ảnh |
| Thread-local giữ ảnh cũ | Mỗi worker giữ context/buffer sau request | Reset TLS và trim worker cache |
| Allocator giữ trang | Object count giảm nhưng RSS không giảm tương ứng | Xem allocator stats, fragmentation và khả năng trim |

### Quy trình điều tra

1. Gắn RSS và heap metrics với request rate, concurrency, queue depth và cache size.
2. Dừng tải và chờ các tác vụ hiện tại hoàn tất.
3. Chụp heap snapshot và so sánh số lượng image object/buffer.
4. Nếu heap không giải thích được RSS, đo native allocation và memory mapping.
5. Kiểm tra cache, listener, thread-local và pool theo từng worker.
6. Thực hiện chu kỳ tải lặp lại để xem mức nền có tăng sau mỗi lần hay không.
7. Sửa đúng nguồn giữ hoặc nguồn cấp phát; chạy lại cùng workload để xác nhận.

Không nên chỉ tăng memory limit trước khi hiểu nguyên nhân. Tăng giới hạn có thể trì hoãn sự cố nhưng không sửa leak, cache không giới hạn hoặc backlog không được kiểm soát.

## 25. Checklist chẩn đoán

- [ ] Xác định chỉ số đang tăng: heap used, committed, RSS, private bytes, native memory hay GPU memory.
- [ ] Ghi nhận tải đồng thời, request rate, session count và queue depth cùng thời điểm.
- [ ] So sánh bộ nhớ sau khi workload dừng và các tác vụ hoàn tất.
- [ ] Kiểm tra cache entry count, byte size, TTL, eviction và key cardinality.
- [ ] Kiểm tra queue/backlog và giới hạn concurrency.
- [ ] Tìm global/static registry, listener, subscription, timer và callback chưa được hủy.
- [ ] Kiểm tra thread-local context và worker pool sống lâu.
- [ ] Kiểm tra object pool và arena có giữ bộ nhớ nhàn rỗi quá mức không.
- [ ] So sánh heap snapshot; tìm retained size, dominator và đường từ GC root.
- [ ] Đo native allocation nếu managed heap không giải thích được RSS.
- [ ] Theo dõi file handle, socket, connection và tài nguyên thiết bị.
- [ ] Kiểm tra allocator retention và fragmentation trước khi kết luận leak từ RSS.
- [ ] Lặp lại workload sau khi sửa để xác nhận mức nền ổn định.

## 26. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Bộ nhớ tăng là chắc chắn có memory leak.» | Có thể do working set, cache, queue, concurrency, allocator retention hoặc fragmentation. |
| «Có garbage collector thì không thể leak.» | Đối tượng còn reachable nhưng không còn hữu ích vẫn được giữ. |
| «Đối tượng không còn được dùng thì GC sẽ thu hồi ngay.» | GC có lịch chạy và điều kiện reachability; thời điểm thu hồi không nhất thiết tức thì. |
| «Chu kỳ tham chiếu luôn gây leak.» | Collector tracing có thể thu hồi chu kỳ không còn reachable từ root. |
| «Cache có hit rate cao là cache tốt.» | Cần kiểm soát dung lượng, cardinality, tuổi và eviction ngoài hit rate. |
| «Xóa một entry nghĩa là RSS sẽ giảm ngay.» | Allocator/OS có thể giữ trang để tái sử dụng; RSS không phản ánh trực tiếp số object sống. |
| «Heap ổn định nghĩa là process memory ổn định.» | Native allocation, stack, mapping và GPU memory có thể tăng độc lập. |
| «Mọi object pool đều giúp giảm bộ nhớ.» | Pool không giới hạn có thể giữ lượng đối tượng lớn sau tải đỉnh. |
| «Thread-local dữ liệu tự biến mất sau mỗi request.» | Thread pool tái sử dụng thread; TLS có thể giữ context qua nhiều request nếu không reset. |
| «Queue tăng chỉ là vấn đề hiệu năng.» | Backlog không giới hạn có thể giữ payload và làm tiến trình hết bộ nhớ. |
| «Tăng memory limit là cách sửa leak.» | Nó chỉ tăng thời gian trước khi gặp giới hạn nếu nguồn giữ bộ nhớ vẫn tồn tại. |

## 27. Tự kiểm tra

**Câu 1.** Một đối tượng không còn cần cho nghiệp vụ nhưng vẫn được tham chiếu từ biến toàn cục. Vì sao garbage collector chưa thể thu hồi nó?

**Câu 2.** Hai đối tượng tham chiếu lẫn nhau nhưng không còn đường đi từ GC root. Với collector tracing, chúng có nhất thiết bị leak không?

**Câu 3.** Cache có hit rate 95% nhưng số entry tăng liên tục. Chỉ số và chính sách nào cần kiểm tra?

**Câu 4.** RSS tăng nhưng managed heap used ổn định. Những nguồn bộ nhớ nào cần xem tiếp?

**Câu 5.** Một worker thread xử lý request lớn rồi tiếp tục xử lý request nhỏ. Vì sao thread-local context có thể giữ bộ nhớ của request trước?

**Câu 6.** Một queue có payload lớn và producer nhanh hơn consumer. Vì sao đây có thể gây memory exhaustion dù từng message đều được xử lý đúng?

**Câu 7.** Sau khi giải phóng đối tượng, RSS vẫn cao. Có thể kết luận allocator bị leak không?

**Câu 8.** Một pool giữ lại số lượng object bằng peak concurrency. Chính sách nào giúp tránh giữ quá nhiều bộ nhớ sau tải đỉnh?

### Gợi ý đáp án

1. Vì đối tượng vẫn **reachable** từ GC root; collector không thể biết rằng tham chiếu đó không còn ý nghĩa nghiệp vụ.
2. **Không nhất thiết.** Collector tracing có thể thu hồi cả cụm chu kỳ nếu không còn đường đi từ root.
3. Kiểm tra entry count, tổng byte, key cardinality, TTL, eviction rate và đặt giới hạn theo số entry/byte.
4. Native heap/allocation, thread stack, memory mapping, shared/private pages, GPU/device memory và allocator retention.
5. Thread pool tái sử dụng thread; nếu không reset TLS, context cũ cùng payload/tham chiếu vẫn sống trong suốt vòng đời worker.
6. Message chờ xử lý giữ payload và metadata; backlog tăng làm tổng bộ nhớ bị giữ tăng dù mỗi message cuối cùng vẫn được xử lý.
7. **Không.** Allocator có thể giữ trang trống để tái sử dụng; cần xem object sống, allocator stats, private pages và khả năng trim.
8. Đặt max size/byte, flush hoặc trim khi tải giảm, reset object trước khi trả pool và theo dõi số object idle.

## 28. Ghi nhớ

Khi bộ nhớ tăng, hãy lần lượt hỏi:

1. **Chỉ số nào đang tăng?** Heap, RSS, native allocation, cache, queue hay resource count?
2. **Dữ liệu nào đang được giữ?** Đối tượng sống, block nhàn rỗi, payload chờ xử lý hay tài nguyên chưa đóng?
3. **Ai đang giữ nó?** GC root, listener, callback, cache, thread-local, pool hay allocator?
4. **Vì sao vẫn giữ?** Còn cần cho công việc, chính sách cache, thiếu cleanup hay lỗi ownership?
5. **Khi tải giảm, mức nền có trở về ổn định không?** Nếu không, hãy so sánh snapshot và số liệu qua nhiều chu kỳ.

Memory leak, unintended retention và cache accumulation đều có thể làm bộ nhớ tăng, nhưng cần cách điều tra khác nhau. Leak do thiếu giải phóng cần sửa đường vòng đời; retention cần loại bỏ tham chiếu không còn cần; cache cần giới hạn và eviction; backlog cần backpressure; allocator retention cần được phân biệt với đối tượng còn sống.

Đối với **runtime của chương trình và phần mềm nói chung**, hiểu đúng vòng đời và nguồn giữ dữ liệu giúp tránh kết luận sai từ một con số RSS, tìm được root cause trong đồ thị tham chiếu, thiết kế cache có giới hạn và duy trì mức sử dụng bộ nhớ ổn định khi tải thay đổi.
