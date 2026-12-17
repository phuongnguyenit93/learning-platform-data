# Đo số request, độ trễ, lỗi, truy vấn, hàng đợi, worker và tài nguyên hệ thống

> **Trọng tâm bài học:** đo request, độ trễ, lỗi, truy vấn, hàng đợi, worker và tài nguyên bằng những hợp đồng có thể đối chiếu trên fixture ngoại tuyến. **Nguyên tắc cốt lõi:** chỉ so sánh các số đo có cùng phạm vi, cửa sổ, đơn vị và mẫu số; không biến một tương quan hoặc một snapshot thành kết luận nguyên nhân.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tổng số sự kiện, tốc độ xảy ra sự kiện, giá trị tức thời và phân phối độ trễ.
- Quy định rõ request nào được đếm, lỗi nào thuộc mẫu số nào và thời gian nào được đo.
- Đọc số liệu truy vấn, thời gian chờ kết nối, tuổi hàng đợi và mức sử dụng worker cùng nhau.
- Tính CPU từ chênh lệch thời gian CPU, đọc bộ nhớ theo đúng phạm vi, tránh trộn phần trăm với số lõi.
- Thiết kế nhãn hữu hạn, không đưa dữ liệu nhạy cảm vào metrics và tự đối chiếu kết quả bằng fixture nhỏ.

## 1. Bối cảnh và kiến thức cần có

Một API Python trả lời chậm có thể đang đợi kết nối cơ sở dữ liệu, thực hiện quá nhiều truy vấn hoặc chờ một tài nguyên khác. Một tác vụ nền hoàn thành trong hai giây vẫn có thể khiến người dùng đợi nhiều phút nếu nó nằm lâu trong hàng đợi. Đếm dòng log `ERROR` hoặc chỉ xem phần trăm CPU không đủ để phân biệt những tình huống này.

Trong phát triển và phát hành ứng dụng Python, cần quan sát từ biên vào của chương trình đến công việc nền và tài nguyên mà nó sử dụng. Bài này xây dựng cách đo nhất quán cho dịch vụ WSGI/ASGI, tiến trình worker và công cụ dòng lệnh. Trọng tâm là hiểu ý nghĩa số đo, tính đúng trên dữ liệu và biết giới hạn của kết luận.

> **Phạm vi thực hành:** toàn bộ sự kiện và snapshot tài nguyên trong bài đều được tạo sẵn, giả lập và thuộc bài tập ngoại tuyến. Không gửi request, tạo tải, dò cổng, kết nối API/cơ sở dữ liệu/broker, đọc bí mật hoặc đo máy đang phục vụ người dùng. Mã minh họa chỉ xử lý các hằng dữ liệu trong bộ nhớ. Không cần cài máy chủ, exporter hay thư viện ngoài. Các con số đối chiếu là phép tính từ fixture, không phải kết quả benchmark.

Cần biết hàm, danh sách, `dataclass`, phép chia và xử lý ngoại lệ cơ bản. Mã dùng cú pháp Python 3.11 và thư viện chuẩn; đây là mốc tương thích của ví dụ, không phải yêu cầu chọn phiên bản triển khai cho mọi dự án.

## 2. Từ câu hỏi vận hành đến loại số đo

**Metric** là số có tên, đơn vị, thời điểm và tập thuộc tính xác định. **Log** giữ chi tiết một sự kiện; **trace** nối các bước của một thao tác. Trong bài này, metrics giúp tìm vùng bất thường; log và trace đã loại dữ liệu nhạy cảm giúp giải thích một trường hợp cụ thể. Không cần lưu mọi chi tiết của request thành nhãn metric.

Ba loại thường dùng là **counter** cho tổng tích lũy, **gauge** cho giá trị có thể tăng giảm và **histogram** cho phân phối quan sát. Counter có thể trở về đầu khi tiến trình khởi động lại; số request đang chạy phải là gauge, không phải counter. [Định nghĩa các loại metric của Prometheus](https://prometheus.io/docs/concepts/metric_types/).

| Câu hỏi | Số đo phù hợp | Cách đọc trong bài |
|---|---|---|
| Đã kết thúc bao nhiêu request? | Counter hoàn tất | Chênh lệch trong cửa sổ cho biết số sự kiện mới |
| Đang xử lý bao nhiêu request? | Gauge in-flight | Ảnh chụp tại thời điểm quan sát |
| Request thường mất bao lâu, phần đuôi chậm thế nào? | Histogram thời lượng | Xem số mẫu, trung bình, phân vị và tỷ lệ đạt ngưỡng |
| Còn bao nhiêu việc chờ? | Gauge ready/reserved/active tách biệt | Không cộng các trạng thái chồng lấn |
| Worker làm xong bao nhiêu lần thử? | Counter theo kết quả lần thử | Tách khỏi số tác vụ nghiệp vụ duy nhất |
| Đã dùng bao nhiêu thời gian CPU? | Counter giây CPU | Lấy chênh lệch chia thời gian thực |
| Đang dùng bao nhiêu bộ nhớ? | Gauge byte | So với ngân sách hoặc giới hạn cùng phạm vi |

Hai lăng kính thực dụng:

- Với thao tác: **lưu lượng, lỗi, thời lượng**. Bắt đầu từ ảnh hưởng mà người dùng nhìn thấy.
- Với tài nguyên: **mức sử dụng, mức chờ/bão hòa, lỗi**. Dùng để kiểm tra giả thuyết, không tự động quy nguyên nhân.

Ví dụ, CPU thấp nhưng pool kết nối hết chỗ vẫn có thể khiến request chậm. CPU cao nhưng độ trễ đạt mục tiêu và hàng đợi không tăng chưa chứng minh hệ thống gặp sự cố.

## 3. Viết hợp đồng đo trước khi viết mã

Một tên như `latency` chưa đủ. Mỗi phép đo cần ít nhất các phần sau:

| Thành phần hợp đồng | Ví dụ được chọn cho bài |
|---|---|
| Đối tượng | Một lần xử lý HTTP ở biên ứng dụng Python |
| Bắt đầu | Khi lớp biên ứng dụng nhận quyền xử lý request |
| Kết thúc | Khi xử lý tại biên đó kết thúc, gồm cả nhánh thất bại |
| Đơn vị | Giây trong metric; fixture nhập mili giây và đổi một lần |
| Phạm vi | Một dịch vụ, một môi trường, một loại thao tác |
| Kết quả | `ok`, `server_error`, `timeout`, từ tập hữu hạn |
| Cửa sổ | Các lần xử lý kết thúc trong `[0, 60)` giây giả lập |
| Quy tắc loại trừ | Không có health check trong fixture; nếu loại ở dự án thì phải công bố |
| Nguồn dữ liệu | Fixture đầy đủ, không lấy mẫu, không trùng sự kiện |

Sơ đồ sau mô tả luồng đối chiếu dữ liệu, không phải luồng gọi dịch vụ thật. Nhánh kiểm tra tách riêng để bản ghi không hợp lệ không bị âm thầm tính như kết quả thành công:

```mermaid
flowchart TD
    A["Fixture request, lần thử và snapshot giả lập"] --> B["Kiểm tra phạm vi, đơn vị và vòng đời"]
    B --> C{"Dữ liệu hợp lệ?"}
    C -->|Không| D["Ghi lý do loại hoặc thiếu dữ liệu"]
    C -->|Có| E["Chọn sự kiện trong cửa sổ đã công bố"]
    E --> F["Tính counter, gauge và phân phối"]
    F --> G["Đối chiếu mẫu số và các bất biến"]
    G --> H["Báo cáo cùng giới hạn kết luận"]
    D --> H
```

### 3.1 Request bắt đầu, request kết thúc và request đang chạy

Với một phạm vi không mất sự kiện:

```text
in_flight_cuối = in_flight_đầu + started - finished
```

`started` và `finished` là các biến cố khác nhau. Request bắt đầu trước cửa sổ nhưng kết thúc trong cửa sổ vẫn được tính vào throughput hoàn tất của cửa sổ. Không lấy `finished / started` cùng một phút làm tỷ lệ thành công khi công việc có thể vượt ranh giới phút đó.

Trong thiết kế instrumentation, tăng in-flight lúc vào và giảm đúng một lần trên mọi đường thoát. Không chỉ giảm ở nhánh thành công. Một lần xử lý chỉ có một kết quả cuối; một ngoại lệ được log ở hai lớp không tạo thành hai request thất bại.

### 3.2 Biên WSGI, ASGI và góc nhìn người dùng

Cần ghi rõ số đo dừng ở lúc tạo response, gửi header hay kết thúc body. Với WSGI, việc trả về iterable chưa bảo đảm body đã được duyệt hết. Với ASGI, lúc coroutine của handler trả về không nhất thiết giống biên thời gian mong muốn của luồng gửi response. Với streaming, một response có thể đã gửi status rồi mới lỗi giữa luồng.

Vì vậy, dùng hợp đồng của middleware/instrumentation đã chọn và kiểm tra bằng sự kiện giả lập: phản hồi thường, ngoại lệ, hủy thao tác, body kết thúc và đóng sớm. Không gọi thời lượng nội bộ ứng dụng là thời gian đầu cuối của trình duyệt. Hàng đợi ở proxy, đường truyền và thời gian phía client có thể nằm ngoài biên này.

### 3.3 Đồng hồ đo thời lượng

Trong một tiến trình, lấy hiệu hai mốc của đồng hồ phù hợp cho thời lượng, không lấy hiệu hai chuỗi giờ hiển thị. Python 3.11 cung cấp `time.perf_counter()` để đo khoảng ngắn, bao gồm cả thời gian chờ; `time.process_time()` đếm CPU của tiến trình và không bao gồm thời gian ngủ. Hai đại lượng không thay thế nhau. [Tài liệu `time` của Python 3.11](https://docs.python.org/3.11/library/time.html#time.perf_counter).

Trong bài, các khoảng thời gian đều đã có sẵn trong fixture. Không cần gọi các hàm đồng hồ. Khi dữ liệu đến từ hai máy khác nhau, chênh lệch timestamp chịu ảnh hưởng của độ lệch đồng hồ; thời gian chờ âm là dấu hiệu cần kiểm tra dữ liệu, không phải một tác vụ “chờ nhanh hơn không”.

## 4. Đếm request và phân loại lỗi có mẫu số rõ ràng

Với `N` request kết thúc trong cửa sổ dài `T` giây:

```text
throughput hoàn tất = N / T                       [request/giây]
tỷ lệ lỗi theo hợp đồng = số kết quả thất bại / N [0..1]
```

Không được chỉ đếm request thành công ở mẫu số. Khi `N = 0`, tỷ lệ lỗi và phân vị không có mẫu để tính; hiển thị “không có dữ liệu”, không gán mặc định thành 0% lỗi.

Phân biệt các cách phân loại sau:

- **Mã phản hồi HTTP:** 4xx và 5xx là hai nhóm khác nhau, không gộp mọi 4xx thành lỗi máy chủ. Một 404 dự kiến có thể là kết quả hợp lệ của thao tác tìm kiếm.
- **Không có response:** timeout hoặc ngắt trước khi phát status không có mã HTTP thật. Không tự gán mã 500 để lấp chỗ trống.
- **Thất bại nghiệp vụ:** trả 200 nhưng không thực hiện được mục tiêu nghiệp vụ cần một phép đo nghiệp vụ riêng.
- **Chấp nhận công việc:** 202 là thành công của bước tiếp nhận theo hợp đồng fixture, không chứng minh tác vụ nền đã thành công.
- **Retry:** một yêu cầu nghiệp vụ được thử ba lần có thể tạo ba lần gọi. Cần tách tỷ lệ lỗi lần thử và tỷ lệ thất bại cuối cùng của nghiệp vụ.

Trong fixture bên dưới, “lỗi terminal” gồm `server_error` và `timeout`. “Tỷ lệ HTTP 5xx trong các response có mã” là phép đo khác, có mẫu số khác. Đặt hai tên riêng sẽ tránh tranh luận khi hai biểu đồ hiển thị hai tỷ lệ khác nhau.

## 5. Đo độ trễ: trung bình, phân vị và tỷ lệ đạt ngưỡng

Cho các thời lượng không âm `d1, ..., dn`:

```text
trung bình = tổng thời lượng / số quan sát
p95 nearest-rank = phần tử thứ ceil(0.95 × n) trong dãy tăng dần
```

Bài dùng định nghĩa **nearest-rank**, đánh số từ 1. Các công cụ có thể dùng thuật toán phân vị khác; phải ghi thuật toán khi so kết quả mẫu nhỏ. Với sáu quan sát, p95 nearest-rank chính là giá trị lớn nhất, chưa phải ước lượng đáng tin cậy về hành vi dài hạn.

### 5.1 Không lấy trung bình của các trung bình hoặc phân vị

Hai worker có ba quan sát mỗi bên:

```text
A: 40, 80, 120 ms       -> p95 nearest-rank = 120 ms
B: 160, 600, 1000 ms    -> p95 nearest-rank = 1000 ms
Gộp: 40, 80, 120, 160, 600, 1000 ms -> p95 = 1000 ms
```

Trung bình hai p95 là 560 ms, không phải p95 của dịch vụ. Với trung bình thời lượng, gộp **tổng thời lượng / tổng số mẫu**, không trung bình các giá trị trung bình nếu số mẫu khác nhau.

Histogram giữ thông tin phân phối để có thể tổng hợp trước khi tính phân vị; các quantile đã tính sẵn của summary không cho phép gộp theo cách đó. Phân vị suy ra từ bucket là ước lượng, không phải bản sao của phân vị tính từ toàn bộ mẫu thô. [Histogram và summary trong Prometheus](https://prometheus.io/docs/practices/histograms/).

### 5.2 Bucket phục vụ câu hỏi cụ thể

Bài chọn histogram kiểu classic với ngưỡng tích lũy `0.05`, `0.1`, `0.2`, `0.5`, `1.0` và `+Inf`, đơn vị giây. Đây là lựa chọn minh họa, không phải cấu hình chung cho mọi dịch vụ hay mặc định của SDK nào.

| Ngưỡng trên, tính cả bằng ngưỡng | Số request trong fixture không vượt ngưỡng |
|---|---:|
| 0.05 s | 1 |
| 0.10 s | 2 |
| 0.20 s | 4 |
| 0.50 s | 4 |
| 1.00 s | 6 |
| +Inf | 6 |

Các bucket là **tích lũy**, không cộng `1 + 2 + 4 + 4 + 6 + 6` để đếm request. Số quan sát bằng bucket `+Inf`, ở đây là 6. Nếu chỉ còn bảng bucket, ta biết phần đuôi cần xét nằm trong khoảng trên 0.5 đến 1.0 giây, không khôi phục được từng mẫu ban đầu. Chọn bucket cùng schema giữa các nhóm cần gộp. [Cấu trúc classic histogram](https://prometheus.io/docs/concepts/metric_types/#histogram).

Nếu mục tiêu là “request không vượt 200 ms”, đặt đúng ranh giới 0.2 s cho phép tính tỷ lệ đạt ngưỡng trực tiếp: `4 / 6 = 66.67%`. Đây là mục tiêu học tập giả định, chưa phải cam kết chất lượng của một sản phẩm.

## 6. Truy vấn cơ sở dữ liệu: đếm thao tác và tách các khoảng chờ

Một request có thể có nhiều thao tác cơ sở dữ liệu. Đếm request không cho biết số truy vấn. Ngược lại, một tác vụ nền hay lệnh CLI cũng có thể thực hiện truy vấn mà không gắn với HTTP.

Nên phân biệt:

```text
đợi lấy kết nối -> gửi/thực hiện thao tác -> nhận/đọc kết quả -> ánh xạ/tuần tự hóa
        pool_wait          execute                 fetch             ứng dụng
```

- **Số lần thực hiện thao tác:** tính cả lần thất bại và retry theo hợp đồng. Không chỉ đếm số chuỗi SQL khác nhau.
- **Thời lượng thao tác:** ghi rõ có bao gồm fetch hết dữ liệu hay chỉ tới khi driver trả cursor. Tên biểu đồ phải phản ánh biên đó.
- **Thời gian chờ pool:** tách riêng để không quy mọi chậm trễ cho bộ máy cơ sở dữ liệu.
- **Số kết nối đang dùng và giới hạn pool:** cùng phạm vi tiến trình/pool. Nhiều tiến trình có pool riêng, nên giới hạn toàn dịch vụ có thể khác cấu hình của một pool.
- **Thao tác trên mỗi request:** tính trên nhóm request tương ứng, gồm cả request không có truy vấn nếu hợp đồng yêu cầu. Dùng nó để phát hiện tăng số lượt đi cơ sở dữ liệu.

Trong fixture, các số `db_ms` là thời lượng từng thao tác đã hoàn tất gắn với request đó; chúng không bao gồm chờ pool và không đại diện toàn bộ hoạt động của một máy chủ cơ sở dữ liệu. Có 9 thao tác trên 6 request, tức 1.5 thao tác/request. Trung bình một thao tác là `525 / 9 = 58.33 ms`; tổng thời gian DB gắn với request trung bình là `525 / 6 = 87.5 ms`. Hai số trả lời hai câu hỏi khác nhau.

Không lấy `p95_request - p95_db` để suy ra p95 của mã Python. Các phân vị có thể thuộc những request khác nhau. Nếu truy vấn chạy song song, tổng thời lượng truy vấn còn có thể lớn hơn thời gian request; muốn phân rã đường găng cần quan hệ cha-con và khoảng thời gian của từng thao tác.

Một route có số truy vấn tăng theo số bản ghi đầu ra gợi ý kiểm tra mẫu N+1. Dữ kiện đó chưa chứng minh N+1: có thể là retry hoặc ghi trùng instrumentation ở cả ORM lẫn driver. Trong bài này chỉ đối chiếu dữ liệu giả lập, không chạy truy vấn chẩn đoán lên cơ sở dữ liệu thật.

## 7. Hàng đợi và worker: tách thời gian chờ khỏi thời gian chạy

Đối với một **lần thử** của tác vụ:

```text
queue_wait = started_at - enqueued_at
run_time   = finished_at - started_at
end_to_end = finished_at - enqueued_at
```

Trong fixture, tất cả mốc cùng một trục thời gian giả lập, không có clock skew, retry hay tác vụ đang chạy dở. Trong hệ thống khác, cần công bố việc enqueue lại tạo timestamp mới hay giữ tuổi của tác vụ gốc.

### 7.1 Không có một con số “queue length” dùng cho mọi broker

Ghi rõ trạng thái được quan sát:

| Trạng thái | Ý nghĩa trong hợp đồng học tập |
|---|---|
| Ready | Có thể nhận để xử lý, chưa bị worker giữ |
| Reserved | Worker đã giữ nhưng chưa bắt đầu chạy |
| Active | Đang thực hiện |
| Delayed/retry scheduled | Chưa đến thời điểm được nhận lại |
| Failed/dead-letter | Đã rời luồng chờ thông thường theo chính sách |

Prefetch có thể làm ready giảm trong khi công việc vẫn chờ trong worker. Việc đã ACK có thể khác thời điểm xử lý xong, tùy cơ chế. Không suy ra thành công chỉ từ việc message biến mất khỏi broker. Tên và cách thống kê trạng thái phải đối chiếu với broker/thư viện được dùng; fixture không giả định semantics của một sản phẩm cụ thể.

Tuổi công việc ready lâu nhất trả lời “đã có việc đợi lâu đến đâu”. Histogram queue-wait của các việc **đã bắt đầu** trả lời một câu hỏi khác. Nếu worker ngừng nhận việc, histogram này có thể không thêm mẫu dù tuổi việc chờ liên tục tăng. Khi ready bằng 0, có thể xuất tuổi là 0 kèm số ready, hoặc biểu diễn không có giá trị theo hợp đồng; không để giá trị cũ trông như còn việc chờ.

### 7.2 Worker còn sống chưa chắc còn tiến triển

Cần xem đồng thời:

- Số tiến trình worker được kỳ vọng và số tiến trình có heartbeat gần đây.
- Số slot cấu hình, số slot đang bận, lượng hoàn tất và kết quả lần thử.
- Thời điểm hoàn tất gần nhất và tuổi việc chờ.
- Mức CPU, bộ nhớ và khoảng chờ phụ thuộc cùng cửa sổ.

Heartbeat là bằng chứng gần đây về kênh báo sống, không phải bảo đảm worker đang lấy đúng queue hay xử lý thành công. Một tiến trình có thể có nhiều slot; một slot không nhất thiết tương đương một lõi CPU.

Trong ví dụ, một tiến trình worker có hai slot. Snapshot cuối có heartbeat cách đó 2 giây, cả hai slot rảnh nhưng vẫn có 5 việc ready với tuổi lớn nhất 17 giây. Dữ liệu này gợi ý xem đường nhận việc, trạng thái tạm dừng hoặc ánh xạ queue trong cấu hình đã được cho phép; không đủ để kết luận “cần thêm worker”. Không cần và không được kết nối broker thật để hoàn thành bài.

## 8. Tài nguyên hệ thống: phạm vi, đơn vị và mẫu số

### 8.1 CPU không phải thời gian chờ

Giả sử counter CPU của **cùng một tiến trình, cùng vòng đời** tăng từ 12 lên 30 giây trong 60 giây thực:

```text
CPU tương đương lõi = (30 - 12) / 60 = 0.3 lõi
CPU theo một lõi    = 0.3 × 100%     = 30%
CPU theo 2 lõi được phân bổ = 0.3 / 2 × 100% = 15%
```

Một tiến trình đa luồng có thể sử dụng nhiều lõi tùy công việc và môi trường; không áp dụng trần 100% theo một lõi cho mọi kiểu triển khai. Luôn ghi biểu đồ đang chuẩn hóa theo một lõi, toàn máy hay hạn mức container. Nếu counter giảm do restart, không dùng chênh lệch âm như mức dùng CPU; cần tách vòng đời hoặc dùng công cụ hiểu reset.

Thời gian CPU của cả tiến trình không thể tự chia chính xác cho từng request đồng thời. Request mất một giây không có nghĩa nó đã dùng một giây CPU.

### 8.2 Bộ nhớ và I/O

Trong fixture, RSS cuối là 160 MiB, ngân sách học tập của tiến trình là 512 MiB: tỷ lệ RSS/ngân sách bằng 31.25%. `1 MiB = 1,048,576 byte`; MiB và MB không giống nhau. Đây không phải số đo mức sử dụng bộ nhớ của container.

Ở hệ thống thực, tách bộ nhớ tiến trình, bộ nhớ container và bộ nhớ host. Cộng RSS của nhiều tiến trình có thể tính lặp trang chia sẻ. Bộ nhớ do Python theo dõi cũng không đồng nhất với RSS: `tracemalloc` tập trung vào các block cấp phát được Python theo dõi, không thay thế số đo toàn bộ bộ nhớ tiến trình. [Phạm vi của `tracemalloc` trong Python 3.11](https://docs.python.org/3.11/library/tracemalloc.html).

Với I/O, lấy chênh lệch counter byte chia giây để được byte/giây. Fixture đọc thêm 6 MiB trong 60 giây cho tốc độ trung bình 0.1 MiB/s. Số byte đọc không cho biết độ trễ đọc; mức bận hay hàng đợi của thiết bị là những phép đo khác.

Các tín hiệu tài nguyên nên bổ sung khi hợp đồng triển khai có dữ liệu tương ứng:

| Nhóm | Cần phân biệt |
|---|---|
| Đĩa | Byte còn trống, inode còn trống, thời lượng I/O và phạm vi filesystem |
| Mạng | Byte gửi/nhận, lỗi và kết nối; không suy băng thông từ số request |
| File descriptor | Đang mở so với giới hạn cùng tiến trình |
| Container | Usage và limit/quota cùng container, kể cả dấu hiệu bị giới hạn CPU hoặc kết thúc do bộ nhớ |
| ASGI/event loop | Khoảng trễ lập lịch so với lịch dự kiến; có thể chậm dù CPU trung bình chưa cao |

Hai snapshot chỉ cho chênh lệch hoặc trạng thái tại hai thời điểm. Chúng có thể bỏ lỡ một đỉnh RSS hoặc một giai đoạn bận giữa cửa sổ. Không kết luận có rò rỉ bộ nhớ từ một lần tăng duy nhất.

## 9. Thiết kế tên và nhãn hữu hạn

Ví dụ tên tùy biến dưới đây dùng phong cách Prometheus. Không coi chúng là tên chuẩn OpenTelemetry hoặc tên mặc định của framework:

| Metric minh họa | Loại | Nhãn gợi ý có tập giá trị giới hạn |
|---|---|---|
| `app_http_requests_total` | Counter hoàn tất | `method`, `route`, `outcome` |
| `app_http_request_duration_seconds` | Histogram | `method`, `route` |
| `app_http_in_flight` | Gauge | `service` |
| `app_db_operations_total` | Counter | `operation`, `outcome` |
| `app_db_operation_duration_seconds` | Histogram | `operation` |
| `app_db_pool_wait_seconds` | Histogram | `pool` |
| `app_queue_ready` | Gauge | `queue` |
| `app_queue_oldest_age_seconds` | Gauge | `queue` |
| `app_job_attempts_total` | Counter hoàn tất | `job_type`, `outcome` |
| `app_job_queue_wait_seconds` | Histogram | `queue`, `job_type` |
| `app_job_run_seconds` | Histogram | `job_type` |
| `app_worker_busy_slots` | Gauge | `worker_group` |
| `app_worker_capacity_slots` | Gauge | `worker_group` |
| `app_worker_heartbeat_timestamp_seconds` | Gauge timestamp | `worker_group`, định danh worker được quản lý |
| `app_process_cpu_seconds_total` | Counter | Phạm vi tiến trình do nguồn thu thập quản lý |
| `app_process_rss_bytes` | Gauge | Cùng phạm vi tiến trình |

Một metric chỉ giữ một đại lượng và một đơn vị; ưu tiên giây, byte và hậu tố tổng tích lũy rõ ràng theo quy ước đã chọn. Mỗi tổ hợp nhãn tạo một chuỗi thời gian. Không đưa email, user ID hay tập giá trị không giới hạn vào nhãn. [Quy ước tên và nhãn của Prometheus](https://prometheus.io/docs/practices/naming/).

Dùng `route="/items/{item_id}"` thay cho đường dẫn có ID cụ thể. Đừng thay request ID bằng bản hash rồi coi là đã giảm số lượng giá trị. Không đưa URL query, token, cookie, body, SQL chứa literal hay thông báo ngoại lệ tự do vào metrics. Tên thao tác DB như `list_items` được quản lý trước hữu ích hơn chuỗi SQL nguyên văn. Route chưa khớp nên có chính sách hữu hạn riêng trong metrics tùy biến, không dùng mọi path lạ làm route mới.

OpenTelemetry định nghĩa `http.server.request.duration` là histogram đơn vị `s`; thuộc tính `http.route` là mẫu route có số lượng giá trị thấp khi framework cung cấp được. Đây là một hệ quy ước khác bảng tùy biến phía trên. Khi tích hợp, đối chiếu phiên bản SDK/instrumentation và semantic conventions, tránh phát cùng một thao tác hai lần hoặc tự đổi tên rồi giả định dashboard cũ vẫn đúng. [HTTP metrics của OpenTelemetry](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/#metric-httpserverrequestduration).

Một biến đếm Python trong bộ nhớ chỉ thuộc tiến trình đó. Nếu WSGI/ASGI chạy nhiều process, endpoint thu thập rơi vào một process không tự thấy toàn bộ các process còn lại. Cần chọn cơ chế tổng hợp phù hợp và công bố cách gộp gauge. Chế độ multiprocess của `prometheus_client` có các giới hạn riêng, không chỉ là bật một cờ cho mọi collector. Bài không cấu hình cơ chế này. [Tài liệu multiprocess chính thức của Python client](https://prometheus.github.io/client_python/multiprocess/).

## 10. Sản phẩm mẫu: báo cáo metrics bằng fixture ngoại tuyến

### 10.1 Dữ kiện và giả định

Đây là dữ liệu tự tạo của một dịch vụ danh mục và worker xuất báo cáo. Mốc 0 đến 60 chỉ là trục thời gian học tập. Tất cả request sau kết thúc trong `[0, 60)`:

| Request | Method/route | Status | Kết quả | Thời lượng ms | Các thao tác DB, ms |
|---|---|---:|---|---:|---|
| R1 | GET `/items` | 200 | ok | 40 | 10 |
| R2 | GET `/items` | 200 | ok | 80 | 10, 15 |
| R3 | GET `/items` | 200 | ok | 120 | 20, 20, 20 |
| R4 | POST `/exports` | 202 | ok | 160 | 30 |
| R5 | GET `/items` | 500 | server_error | 600 | 200, 200 |
| R6 | GET `/items` | không có | timeout | 1000 | không có |

Ba lần thử tác vụ, không retry, đều kết thúc trong cửa sổ:

| Lần thử | Enqueue s | Bắt đầu s | Kết thúc s | Kết quả |
|---|---:|---:|---:|---|
| J1 | 1 | 3 | 5 | ok |
| J2 | 2 | 8 | 12 | failed |
| J3 | 6 | 15 | 21 | ok |

Queue bắt đầu rỗng. Có đúng 8 enqueue ở các mốc `1, 2, 6, 43, 44, 45, 46, 47`; chỉ J1, J2, J3 bắt đầu. Không prefetch/reserved, không hết hạn, hủy, chuyển queue hay enqueue lại. Năm việc cuối chưa bắt đầu tại mốc 60. J2 thất bại và rời queue theo hợp đồng fixture, không có retry ngầm. Không suy ra đây là cấu hình khuyến nghị cho broker thực.

Snapshot tài nguyên là của **một tiến trình worker có hai slot**, cùng vòng đời, không reset counter. Thời gian CPU là tổng user và system CPU của tiến trình. Ngân sách 512 MiB và phân bổ 2 lõi là dữ kiện giả định để chuẩn hóa, không phải thông tin đọc từ hệ điều hành.

### 10.2 Mã Python minh họa

Đoạn mã tự chứa sau chỉ tính toán dữ liệu trên. Không có I/O, gọi mạng, sleep, tạo tiến trình hay lấy mẫu tài nguyên thực. Các `assert` là bất biến của fixture, không phải xử lý lỗi dành cho telemetry triển khai thực tế.

```python
from dataclasses import dataclass
from math import ceil, isfinite


@dataclass(frozen=True)
class Request:
    finished_s: float
    method: str
    route: str
    status: int | None
    outcome: str
    duration_ms: float
    db_ms: tuple[float, ...]


@dataclass(frozen=True)
class Attempt:
    enqueued_s: float
    started_s: float
    finished_s: float
    outcome: str


def nearest_rank(values: list[float], p: float) -> float | None:
    if not 0 < p <= 1:
        raise ValueError("p must be in (0, 1]")
    if not values:
        return None
    ordered = sorted(values)
    return ordered[ceil(p * len(ordered)) - 1]


def mean_or_none(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


requests = (
    Request(5, "GET", "/items", 200, "ok", 40, (10,)),
    Request(10, "GET", "/items", 200, "ok", 80, (10, 15)),
    Request(15, "GET", "/items", 200, "ok", 120, (20, 20, 20)),
    Request(20, "POST", "/exports", 202, "ok", 160, (30,)),
    Request(30, "GET", "/items", 500, "server_error", 600, (200, 200)),
    Request(40, "GET", "/items", None, "timeout", 1000, ()),
)
attempts = (
    Attempt(1, 3, 5, "ok"),
    Attempt(2, 8, 12, "failed"),
    Attempt(6, 15, 21, "ok"),
)

start_s, end_s = 0.0, 60.0
window_s = end_s - start_s
assert window_s > 0
completed = [r for r in requests if start_s <= r.finished_s < end_s]
for r in completed:
    assert r.outcome in {"ok", "server_error", "timeout"}
    assert all(isfinite(x) and x >= 0 for x in (r.duration_ms, *r.db_ms))

latency_ms = [r.duration_ms for r in completed]
db_ms = [value for r in completed for value in r.db_ms]
n = len(completed)
failed = sum(r.outcome != "ok" for r in completed)
responses = [r for r in completed if r.status is not None]
http_5xx = sum(500 <= r.status < 600 for r in responses)

# Đổi ms sang s đúng một lần trước khi phân bucket.
latency_s = [value / 1000 for value in latency_ms]
bounds_s = (0.05, 0.1, 0.2, 0.5, 1.0, float("inf"))
buckets = [(bound, sum(x <= bound for x in latency_s)) for bound in bounds_s]
assert buckets[-1][1] == n
assert all(a[1] <= b[1] for a, b in zip(buckets, buckets[1:]))

print(f"requests={n}, completed_rps={n / window_s:.3f}")
error_ratio = failed / n if n else None
http_5xx_ratio = http_5xx / len(responses) if responses else None
print(f"terminal_error_ratio={error_ratio:.4f}")  # Fixture này có mẫu.
print(f"http_5xx_response_ratio={http_5xx_ratio:.4f}")
print(f"latency_mean_ms={mean_or_none(latency_ms):.2f}")
print(f"latency_p95_ms={nearest_rank(latency_ms, 0.95):.2f}")
print(f"db_count={len(db_ms)}, db_mean_ms={mean_or_none(db_ms):.2f}")
print(f"db_per_request={len(db_ms) / n:.2f}")
print("cumulative_bucket_counts=", [count for _, count in buckets])

for a in attempts:
    assert start_s <= a.enqueued_s <= a.started_s <= a.finished_s < end_s
wait_s = [a.started_s - a.enqueued_s for a in attempts]
run_s = [a.finished_s - a.started_s for a in attempts]
e2e_s = [a.finished_s - a.enqueued_s for a in attempts]
assert all(w + run == e for w, run, e in zip(wait_s, run_s, e2e_s))
print(f"job_wait_mean_s={mean_or_none(wait_s):.2f}")
print(f"job_run_mean_s={mean_or_none(run_s):.2f}")
print(f"job_e2e_mean_s={mean_or_none(e2e_s):.2f}")
print(f"attempt_failed_ratio={sum(a.outcome == 'failed' for a in attempts) / len(attempts):.4f}")

enqueued_at_s = (1, 2, 6, 43, 44, 45, 46, 47)
ready_at_end_s = (43, 44, 45, 46, 47)
ready_start = 0
ready_end = ready_start + len(enqueued_at_s) - len(attempts)
assert ready_end == len(ready_at_end_s)
oldest_age_s = end_s - min(ready_at_end_s) if ready_at_end_s else 0.0
capacity_slots, busy_slots, alive_processes = 2, 0, 1
last_heartbeat_s = 58.0
assert 0 <= busy_slots <= capacity_slots
print(f"ready={ready_end}, oldest_ready_age_s={oldest_age_s:.2f}")
print(f"alive_processes={alive_processes}, busy_slots={busy_slots}/{capacity_slots}")
print(f"heartbeat_age_s={end_s - last_heartbeat_s:.2f}")

MIB = 1024 * 1024
snapshot_start = {"at_s": 0.0, "cpu_s": 12.0, "rss_bytes": 128 * MIB,
                  "read_bytes": 0}
snapshot_end = {"at_s": 60.0, "cpu_s": 30.0, "rss_bytes": 160 * MIB,
                "read_bytes": 6 * MIB}
cpu_allocation_cores = 2.0
memory_budget_bytes = 512 * MIB
dt = snapshot_end["at_s"] - snapshot_start["at_s"]
cpu_delta = snapshot_end["cpu_s"] - snapshot_start["cpu_s"]
read_delta = snapshot_end["read_bytes"] - snapshot_start["read_bytes"]
assert dt > 0 and cpu_delta >= 0 and read_delta >= 0
cpu_cores = cpu_delta / dt
print(f"cpu_cores={cpu_cores:.2f}")
print(f"cpu_one_core_pct={cpu_cores * 100:.2f}")
print(f"cpu_allocation_pct={cpu_cores / cpu_allocation_cores * 100:.2f}")
print(f"rss_mib={snapshot_end['rss_bytes'] / MIB:.2f}")
print(f"rss_budget_pct={snapshot_end['rss_bytes'] / memory_budget_bytes * 100:.2f}")
print(f"read_mib_per_s={read_delta / dt / MIB:.2f}")
```

Hàm tổng hợp có quy tắc trả `None` khi thiếu mẫu. Các dòng định dạng `.2f` và phép chia ở phần in kết quả dựa trên fixture không rỗng đã nêu; nếu mở rộng sang cửa sổ bất kỳ, phải định dạng `None` thành “không có dữ liệu” và bảo vệ mọi mẫu số. Không sao chép phần hiển thị cố định này thành bộ thu thập cho dữ liệu không kiểm soát.

### 10.3 Kết quả đối chiếu bằng phép tính

```text
requests=6, completed_rps=0.100
terminal_error_ratio=0.3333
http_5xx_response_ratio=0.2000
latency_mean_ms=333.33
latency_p95_ms=1000.00
db_count=9, db_mean_ms=58.33
db_per_request=1.50
cumulative_bucket_counts= [1, 2, 4, 4, 6, 6]
job_wait_mean_s=5.67
job_run_mean_s=4.00
job_e2e_mean_s=9.67
attempt_failed_ratio=0.3333
ready=5, oldest_ready_age_s=17.00
alive_processes=1, busy_slots=0/2
heartbeat_age_s=2.00
cpu_cores=0.30
cpu_one_core_pct=30.00
cpu_allocation_pct=15.00
rss_mib=160.00
rss_budget_pct=31.25
read_mib_per_s=0.10
```

Các điểm kiểm tra không phụ thuộc vào việc chạy mã:

1. Tổng thời lượng HTTP là 2000 ms, chia 6 được 333.33 ms. Có hai kết quả lỗi terminal trên sáu request.
2. Chỉ năm request có status; một trong số đó là 500, nên tỷ lệ HTTP 5xx theo response là 20%, không phải 33.33%.
3. Độ chờ của ba lần thử là 2, 6, 9 giây; thời gian chạy là 2, 4, 6 giây. Tổng đầu cuối là 4, 10, 15 giây.
4. Cân bằng ready: `0 + 8 - 3 = 5`. Năm việc còn lại có enqueue sớm nhất tại 43, nên tuổi lớn nhất tại 60 là 17 giây.
5. Gauge busy bằng 0 ở cuối không có nghĩa worker rảnh suốt 60 giây. Các mốc chạy cho thấy công việc đã xảy ra ở giữa cửa sổ.

### 10.4 Phân tích thiết kế và nhánh biên

- **Đếm ở biên hoàn tất:** lọc `finished_s` trong `[0, 60)` cho cả thành công lẫn thất bại để throughput, lỗi terminal và histogram cùng mô tả một tập. R6 không có status vẫn tham gia tập terminal; không tạo mã HTTP giả cho nó.
- **Giữ dữ liệu thô và đơn vị tường minh:** các lớp bất biến giữ `duration_ms`, `db_ms` và mốc `_s` riêng; chỉ đổi sang giây tại bước phân bucket. Nhờ đó bảng đối chiếu vừa phát hiện lỗi đơn vị vừa kiểm tra được p95 mà không lấy trung bình các phân vị.
- **Tách sự kiện khỏi snapshot:** thời gian chờ/chạy tính từ từng lần thử, còn ready, slot bận và RSS là trạng thái ở thời điểm nêu rõ. Cách tách này ngăn việc dùng busy cuối bằng 0 để phủ nhận công việc đã chạy giữa cửa sổ.
- **Công bố giả định vòng đời:** CPU và byte đọc chỉ lấy hiệu sau khi xác nhận cùng tiến trình, cùng vòng đời và thời gian tăng. Mẫu giảm sau restart không được biến thành mức sử dụng âm hoặc tự sửa thành 0.

**Nhánh biên cửa sổ rỗng:** nếu một cửa sổ độc lập dài 60 giây có danh sách request rỗng được xác nhận là đầy đủ, đầu ra cần là `requests=0`, `completed_rps=0`, `terminal_error_ratio=None`, `http_5xx_response_ratio=None`, `latency_mean_ms=None`, `latency_p95_ms=None`, `db_count=0`, `db_mean_ms=None`, `db_per_request=None` và sáu bucket đều bằng 0. Khi hiển thị, đổi `None` thành “không có dữ liệu”; không dùng định dạng số cố định cho `None` hay chia cho số request bằng 0. Các số liệu job và snapshot phải có nguồn riêng, không tự đặt về 0 theo request. Nếu nguồn thu thập bị thiếu thay vì biết chắc không có request, cả throughput cũng phải báo thiếu dữ liệu. Đây là hợp đồng mở rộng để đọc/đối chiếu, không yêu cầu chạy mã hay thay fixture chính.

## 11. Đọc dashboard như một chuỗi câu hỏi

Một bố cục hữu ích, dù chỉ phác thảo trên giấy, gồm:

1. **Ảnh hưởng:** throughput hoàn tất, số mẫu, tỷ lệ lỗi terminal, p50/p95 và tỷ lệ đạt ngưỡng theo route.
2. **Phụ thuộc:** số thao tác DB/request, thời lượng thao tác, pool wait và kết nối sử dụng/giới hạn.
3. **Công việc nền:** ready/reserved/active, tuổi ready lớn nhất, queue-wait, run-time, tỷ lệ lỗi lần thử và tốc độ hoàn tất.
4. **Năng lực:** worker có heartbeat, slot bận/tổng slot, CPU theo phân bổ, bộ nhớ theo ngân sách và I/O.
5. **Chất lượng dữ liệu:** lần cập nhật cuối, số sự kiện bị loại, dấu hiệu reset, thiếu nguồn thu thập hoặc nhãn tăng bất thường.

Khi đọc fixture, lỗi terminal cao và p95 lớn cho thấy cần xem nhóm R5/R6. Chưa đủ dữ kiện để nói CPU là nguyên nhân. Tương tự, ready còn việc trong khi slot rảnh khiến giả thuyết “thiếu slot” chưa thuyết phục. Cần giữ kết luận ở mức dữ kiện cho phép.

So sánh phải dùng cùng khoảng thời gian, timezone hiển thị, service, môi trường và nhóm route. Không so số liệu lỗi một phút với độ trễ trung bình một giờ rồi suy ra quan hệ nhân quả. Với dữ liệu nhiều phiên bản triển khai, ghi nhận phiên bản ở metadata có kiểm soát để phân biệt thay đổi, không tạo một nhãn khác nhau cho từng request.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hậu quả | Cách sửa và tự kiểm trên dữ liệu ngoại tuyến |
|---|---|---|
| Chỉ ghi thời lượng ở nhánh thành công | Request lỗi biến mất khỏi phân phối | Ghi một mẫu khi kết thúc ở mọi nhánh; đối chiếu số terminal event với số mẫu histogram |
| Đếm ở cả middleware và handler cùng phạm vi | Throughput gấp đôi vì một lần xử lý có hai chủ sở hữu phép đo | Chọn một lớp sở hữu bộ đếm; cho một event vào sổ, kiểm tra chỉ một terminal record |
| Trộn ms và s | Ngưỡng lệch 1000 lần | Gắn đơn vị vào trường, chỉ đổi một lần |
| Cộng bucket tích lũy | Một quan sát xuất hiện ở nhiều bucket nên tổng bị đếm lặp | Dùng bucket `+Inf` làm tổng count; với fixture lấy 6, không lấy tổng các bucket |
| Trung bình p95 của nhiều worker | Phân vị dịch vụ sai | Gộp dữ liệu thô hoặc phân phối tương thích trước |
| Xem retry là nhiều khách hàng | Nhu cầu nghiệp vụ bị phóng đại | Giữ hai hợp đồng: lần thử và thao tác logic |
| Chỉ xem queue length tại cuối phút | Bỏ lỡ chờ lâu hoặc công việc nằm ở reserved | Đọc thêm tuổi và trạng thái, không lẫn các tập |
| Xem heartbeat là hoàn tất công việc | Bỏ sót worker mất tiến triển | Đối chiếu completion và tuổi ready |
| Coi thiếu dữ liệu là 0 | Dashboard trông khỏe khi thu thập bị ngừng | Hiển thị độ mới dữ liệu và trạng thái thiếu mẫu |
| Gộp counter qua restart bằng phép trừ thường | Tốc độ âm hoặc mất phần tăng | Tách vòng đời trong fixture hoặc ghi reset rõ ràng |
| Cộng bộ nhớ/giới hạn khác phạm vi | Tỷ lệ bão hòa vô nghĩa | Đính kèm scope cho cả tử và mẫu |

Instrumentation cũng tiêu thụ CPU, bộ nhớ và băng thông lưu trữ. Giữ thao tác ghi nhận nhỏ, nhãn giới hạn và tránh biến đường xử lý nghiệp vụ thành chỗ gọi mạng đồng bộ cho từng event. Khi mô hình hóa lỗi exporter bằng fixture, nghiệp vụ cần giữ kết quả của chính nó, không bị biến thành lỗi mới chỉ vì báo cáo thất bại. Chính sách đệm, mất dữ liệu và lỗi thu thập phải được công bố, không âm thầm bỏ qua.

## Bài thực hành

Dưới đây là sáu bài độc lập, từ tính cơ bản đến xử lý biên và đề xuất cách đọc báo cáo. Mỗi bài có đầu vào riêng hoặc chỉ rõ tập dữ liệu dùng từ mục 10; không lấy kết quả bài trước làm đầu vào. Chỉ tính trên giấy hoặc đọc mã; không chạy bài học, tạo tải hay kết nối dịch vụ.

### Đề bài

1. **Nhóm request cơ bản.** Đầu vào: sáu request ở bảng 10.1, đều hoàn tất trong cửa sổ 60 giây. Tách GET `/items` và POST `/exports`. Đầu ra: bảng hai dòng gồm số request, throughput hoàn tất, trung bình và p95 nearest-rank cho từng nhóm; ghi một giới hạn khi đọc nhóm chỉ có một mẫu.
2. **Sửa mẫu số.** Đầu vào: 6 kết quả terminal gồm 4 `ok`, 1 `server_error` có status 500 và 1 `timeout` không status; 4 kết quả `ok` đều có status dưới 500. Một người dùng `2 / 5` vì “chỉ có năm response”. Đầu ra: chỉ ra sai ở đâu và viết hai phép đo hợp lệ kèm tử số, mẫu số và kết quả phần trăm.
3. **Kiểm tra ngưỡng và tập quan sát.** Đầu vào: thời lượng `40, 80, 120, 160, 600, 1000 ms`; hai mẫu cuối là lỗi terminal; mục tiêu giả định không vượt 200 ms. Đầu ra: số mẫu đạt, tỷ lệ đạt trên toàn bộ tập, tỷ lệ nếu chỉ giữ thành công và lý do không thể dùng tỷ lệ sau thay thế tỷ lệ ban đầu.
4. **Cân bằng công việc qua cửa sổ.** Một fixture độc lập có 3 công việc đang chạy đầu cửa sổ, 7 lần bắt đầu mới và 8 lần kết thúc, không mất hay trùng sự kiện. Đầu ra: số đang chạy cuối cửa sổ và bất biến kiểm tra. Nếu sổ dữ liệu ghi 11 lần kết thúc thay vì 8, nêu cách xử lý báo cáo thay vì xuất gauge âm. Không cộng ca này vào mục 10.
5. **Phân tích hàng đợi khi slot rảnh.** Đầu vào độc lập: ba lần thử có queue-wait `2, 6, 9 s`; tại mốc 60 có 5 việc ready với enqueue sớm nhất 43, busy `0/2`, heartbeat gần nhất tại 58. Đầu ra: so tuổi ready với queue-wait lớn nhất, giải thích vì sao không mâu thuẫn và đề xuất hai nhóm tín hiệu ngoại tuyến cần đối chiếu trước khi kết luận thiếu worker.
6. **Thiết kế báo cáo khi counter reset.** Một fixture độc lập dài 60 giây có CPU đầu 30 s, cuối 2 s sau restart. Đầu ra: đánh giá phép tính `(2 - 30) / 60`, ghi giá trị/nhãn nên hiển thị khi chưa đủ dữ liệu và liệt kê dữ kiện cần bổ sung để tính đúng. Không suy CPU từ độ trễ request hoặc tự đặt CPU về 0.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. GET có 5 request, `5/60 ≈ 0.0833 request/s`, tổng 1840 ms, trung bình 368 ms, p95 1000 ms. POST có 1 request, `1/60 ≈ 0.0167 request/s`, trung bình và p95 đều 160 ms. Một mẫu không đủ để suy rộng độ ổn định của POST.
2. Terminal error ratio phải dùng cả sáu kết quả terminal: `2/6 = 33.33%`. HTTP 5xx trong response có status dùng `1/5 = 20%`. Không trộn tử số của hợp đồng này với mẫu số của hợp đồng kia.
3. Có 4/6 request đạt 200 ms, tức 66.67%; nếu chỉ giữ thành công thì 4/4, tức 100%. Loại lỗi khỏi histogram tạo một tập quan sát khác; chỉ hợp lệ nếu đặt tên và công bố rõ, không dùng thay cho biểu đồ tất cả request vì đã bỏ hai trường hợp chậm nhất.
4. Còn `3 + 7 - 8 = 2` công việc đang chạy, giả sử không mất sự kiện và mỗi công việc kết thúc đúng một lần. Bất biến là `active_end = active_start + started - finished` và kết quả không âm. Với 11 lần kết thúc, kết quả -1 vi phạm hợp đồng: đánh dấu dữ liệu không hợp lệ, kiểm tra phạm vi cửa sổ, sự kiện thiếu/trùng; không báo -1 hoặc kẹp về 0 để che sai lệch.
5. Queue-wait lớn nhất của các việc đã bắt đầu là 9 giây. Tuổi ready là `60 - 43 = 17` giây cho một việc chưa bắt đầu. Đây là hai tập khác nhau; chỉ đo tập đã bắt đầu có thể che việc đang mắc lại. Đối chiếu (a) sổ trạng thái ready/reserved/active cùng completion theo thời gian và (b) dữ liệu giả lập về ánh xạ queue, trạng thái tạm dừng, heartbeat/slot và khoảng chờ phụ thuộc. Heartbeat mới 2 giây và slot rảnh tại cuối chưa chứng minh có thể nhận việc, cũng chưa chứng minh thiếu slot; không kết nối broker thật.
6. Không dùng phép trừ đó. Chênh lệch âm cho biết giả định cùng vòng đời bị vi phạm. Báo `CPU: không đủ dữ liệu sau reset`, không báo mức dùng âm hoặc 0%. Cần mốc restart, định danh vòng đời, các mẫu CPU và thời gian tương ứng trong từng vòng đời; hai điểm hiện có không đủ phục hồi toàn bộ CPU đã dùng, đặc biệt phần trước restart và quanh ranh giới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tổng request hoàn tất dùng counter còn request đang chạy dùng gauge?
2. `time.perf_counter()` và `time.process_time()` khác nhau thế nào khi thao tác có thời gian chờ?
3. Một response 202 chứng minh điều gì và không chứng minh điều gì về tác vụ nền?
4. Vì sao có thể gộp histogram tương thích trước khi ước lượng phân vị nhưng không lấy trung bình các quantile của summary?
5. Tổng thời lượng truy vấn gắn với một request lớn hơn thời lượng request có nhất thiết là sai dữ liệu không?
6. Hash request ID trước khi đặt vào nhãn metric có giải quyết vấn đề số lượng chuỗi thời gian không? Nên giữ chi tiết từng request ở đâu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tổng hoàn tất chỉ tích lũy sự kiện trong một vòng đời nên dùng counter; số đang chạy tăng lúc vào và giảm lúc ra nên dùng gauge. Counter reset khi tiến trình khởi động lại không biến nó thành gauge.
2. `perf_counter()` đo thời gian trôi qua, gồm chờ; `process_time()` đo CPU của tiến trình, không gồm ngủ/chờ không dùng CPU. Do đó một thao tác chờ lâu có thể tăng nhiều thời lượng nhưng tăng ít CPU; CPU tiến trình cũng không tự quy chính xác cho từng request đồng thời.
3. 202 cho biết bước tiếp nhận đã thành công theo hợp đồng đã chọn. Nó không bảo đảm công việc đã chạy hoặc hoàn tất; cần kết quả lần thử và kết quả nghiệp vụ riêng để theo dõi phần nền.
4. Histogram có schema tương thích cho phép cộng số đếm và các thành phần phân phối trước khi ước lượng. Quantile tính sẵn không giữ đủ thông tin về số mẫu và hình dạng phân phối để lấy trung bình thành phân vị chung; kết quả từ bucket vẫn là ước lượng.
5. Không nhất thiết: các truy vấn có thể chạy song song nên tổng thời lượng của chúng vượt thời gian trôi qua của request. Cần kiểm tra quan hệ cha-con, khoảng thời gian và biên đo, không lấy hiệu các p95 để suy ra thời gian của mã Python.
6. Không. Hash vẫn gần như giữ số lượng giá trị riêng biệt nên không giảm cardinality. Dùng route mẫu và nhãn hữu hạn cho metrics; chi tiết từng request chỉ giữ trong log/trace đã loại dữ liệu nhạy cảm theo chính sách phù hợp, không đưa token, cookie hay nội dung nhạy cảm vào nhãn.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi đối tượng, điểm bắt đầu/kết thúc, cửa sổ `[start, end)` và nguồn fixture cho từng phép đo.
- [ ] Đối chiếu mỗi kết quả terminal chỉ được đếm một lần, gồm thành công, timeout và ngoại lệ.
- [ ] Xác nhận tử số và mẫu số riêng của lỗi terminal và HTTP 5xx; cửa sổ rỗng không được hiện 0% lỗi.
- [ ] Kiểm tra đổi ms sang s đúng một lần, bucket tăng không giảm và `+Inf` bằng số quan sát.
- [ ] Ghi thuật toán phân vị, số mẫu và schema gộp; không trung bình p95 của các worker.
- [ ] Phân biệt số thao tác DB/request, thời lượng thao tác và pool wait; không suy đường găng từ hiệu các phân vị.
- [ ] Đối chiếu ready/reserved/active, tuổi ready và queue-wait theo đúng tập; không coi heartbeat là completion.
- [ ] Kiểm tra bất biến slot bận nằm trong `[0, capacity]` và cân bằng active/ready theo hợp đồng không mất sự kiện.
- [ ] Xác nhận CPU/I/O cùng vòng đời và thời gian dương; reset được đánh dấu thay vì xuất tốc độ âm.
- [ ] Gắn phạm vi cho RSS, ngân sách và CPU phân bổ; không trộn MiB/MB hoặc tiến trình/container/host.
- [ ] Rà nhãn có tập giá trị hữu hạn, không chứa ID tùy ý, SQL nguyên văn, URL query hoặc dữ liệu nhạy cảm.
- [ ] Đối chiếu bảng kết quả và nhánh thiếu dữ liệu bằng fixture ngoại tuyến; không chạy tải, dò hệ thống hay lấy snapshot tài nguyên thật.

## 12. Kết luận

Một bộ đo tốt bắt đầu bằng hợp đồng, không bắt đầu bằng số lượng biểu đồ. Đếm request và lỗi trên cùng tập sự kiện; lưu phân phối thời lượng thay vì chỉ trung bình; tách thao tác DB, chờ pool, chờ queue và thời gian chạy. Với worker và tài nguyên, luôn kèm phạm vi, đơn vị, thời điểm và mẫu số. Fixture nhỏ giúp phát hiện lỗi số học, nhãn và ranh giới quan sát trước khi cân nhắc tích hợp vào ứng dụng được phép vận hành.

## Tài liệu tham khảo

1. [Prometheus: Metric types](https://prometheus.io/docs/concepts/metric_types/) — Tra counter, gauge, histogram và cấu trúc bucket tích lũy của classic histogram.
2. [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — Tra cách tổng hợp phân phối, ý nghĩa và giới hạn của ước lượng quantile.
3. [Prometheus: Metric and label naming](https://prometheus.io/docs/practices/naming/) — Tra quy ước đơn vị, tên metric và nhãn; đối chiếu thiết kế tránh tập giá trị không giới hạn.
4. [Python 3.11: time](https://docs.python.org/3.11/library/time.html) — Tra phạm vi của `perf_counter()` và `process_time()` để phân biệt thời gian trôi qua với CPU.
5. [OpenTelemetry: HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/) — Tra hợp đồng `http.server.request.duration`, đơn vị và thuộc tính route của HTTP server metrics.
6. [Prometheus Python client: Multiprocess mode](https://prometheus.github.io/client_python/multiprocess/) — Tra cách tiếp cận và giới hạn khi tổng hợp metrics từ nhiều tiến trình Python, đặc biệt với gauge.
