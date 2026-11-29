# Giám sát độ trễ xử lý và khôi phục sau khi máy khách chết

Một pipeline Redis Streams có thể vẫn nhận lệnh đọc và ghi bình thường trong khi kết quả nghiệp vụ chậm hàng chục phút. Ngược lại, một consumer có thể không tạo thêm xác nhận vì không có thông điệp mới, chứ không phải vì đã chết. Để phân biệt các trường hợp này, cần nối số liệu Redis với các mốc thời gian của ứng dụng và một quy trình khôi phục công việc chưa hoàn tất.

Bài học dùng dịch vụ hóa đơn đọc sự kiện đơn hàng từ Stream, xử lý bằng Java và ghi kết quả vào cơ sở dữ liệu. Mục tiêu là biết thông điệp đang chờ ở đâu, nhận diện tiến trình không còn tạo ra tiến triển, chuyển giao pending an toàn và đo thời gian hệ thống bắt kịp sau sự cố.

## 1. Mô hình trạng thái cần quan sát

Giả sử phân vùng đang xét có:

```text
Stream: msg:{prod|commerce|orders|p07}:stream
Group: invoice-v1
Consumer A: invoice-pod-a-worker-1
Consumer B: invoice-pod-b-worker-1
```

Một thông điệp đi qua các trạng thái:

```text
Producer tạo sự kiện
    -> Redis nhận và giữ bản ghi
    -> Group chưa giao bản ghi
    -> Redis giao cho consumer, thêm vào PEL
    -> Tác vụ chờ hoặc đang chạy trong ứng dụng
    -> Nghiệp vụ đã commit
    -> XACK được Redis xử lý
```

PEL là Pending Entries List, tức danh sách bản ghi đã giao nhưng chưa được group xác nhận. Một mục pending có thể đang được xử lý bình thường, đang chờ trong thread pool, bị bỏ lại sau khi tiến trình chết hoặc đã commit nghiệp vụ nhưng xác nhận thất bại.

Vì vậy, pending không đồng nghĩa lỗi. Điều cần quan sát là số lượng, tuổi, tốc độ thay đổi và quan hệ với kết quả nghiệp vụ.

Nếu consumer chết sau khi nhận bản ghi, Redis không tự đưa toàn bộ pending của consumer đó cho lần đọc `>` tiếp theo của consumer khác. Danh tính consumer trong Stream cũng không phải một phiên kết nối tự mất khi socket đóng. Hệ thống cần chủ động phục hồi pending.

## 2. Định nghĩa độ trễ theo mốc thời gian

Một chỉ số tên chung là `message_latency` dễ gây hiểu nhầm. Nên xác định điểm bắt đầu, điểm kết thúc và đơn vị trước khi thu thập.

| Khoảng thời gian | Mốc bắt đầu và kết thúc | Câu hỏi được trả lời |
|---|---|---|
| Độ trễ trước Redis | Sự kiện nghiệp vụ phát sinh đến khi producer ghi được Redis | Outbox hoặc producer có chậm không |
| Chờ được giao | Ghi vào Redis đến khi consumer nhận | Group có backlog chưa giao không |
| Chờ trong ứng dụng | Consumer nhận đến lúc handler thực sự bắt đầu | Thread pool và hàng đợi cục bộ có quá tải không |
| Xử lý nghiệp vụ | Bắt đầu handler đến khi commit hoặc có kết quả cuối | Downstream hoặc logic xử lý có chậm không |
| Xác nhận | Bắt đầu gửi `XACK` đến khi nhận phản hồi | Đường Redis và client có chậm không |
| Độ trễ nghiệp vụ đầu cuối | Sự kiện phát sinh đến kết quả nghiệp vụ hoàn tất | Người dùng phải chờ bao lâu |

Không cộng hoặc trừ các giá trị p99 để suy ra p99 của khoảng khác. Ví dụ, p99 đầu cuối trừ p99 xử lý không bằng p99 thời gian chờ. Cần đo từng khoảng trên từng quan sát rồi tổng hợp bằng histogram phù hợp.

Với thông điệp được giao lại, mỗi lần xử lý có một độ trễ của lần thử, nhưng tuổi nghiệp vụ vẫn tính từ mốc ban đầu. Một lần retry hoàn tất trong 20 ms có thể đang xử lý một sự kiện đã chờ ba giờ.

### 2.1. Đồng hồ tường và đồng hồ đơn điệu

Các timestamp như `occurredAt` và `publishedAt` hữu ích để liên hệ nhiều dịch vụ, nhưng chịu ảnh hưởng của sai lệch đồng hồ. Cần đồng bộ thời gian và theo dõi sai lệch nếu dùng chúng để đánh giá SLO.

Message ID tự sinh thường chứa thành phần thời gian liên quan tới lúc ghi Stream. Tuy nhiên, nó không thay thế mọi mốc thời gian nghiệp vụ: ID có thể được chỉ định thủ công, thời gian máy chủ có thể dịch chuyển và sự kiện có thể đã nằm lâu ở producer trước khi được ghi. Không dùng phần mili giây của message ID như một phép đo tuyệt đối mà không nêu giả định.

Trong một tiến trình Java, dùng `System.nanoTime()` cho khoảng thời gian xử lý cục bộ:

```java
long started = System.nanoTime();
try {
    processAndCommit(message);
    processingTimer.recordSuccess(System.nanoTime() - started);
} catch (RuntimeException ex) {
    processingTimer.recordFailure(System.nanoTime() - started);
    throw ex;
}
```

Các API ghi số liệu trong ví dụ là giả mã. `nanoTime()` phù hợp để lấy chênh lệch trong cùng tiến trình, không dùng giá trị tuyệt đối của nó để so với một máy khác hoặc đưa thành timestamp nghiệp vụ.

Nếu dùng xử lý bất đồng bộ, bộ đo phải kết thúc khi transaction hoặc future nghiệp vụ hoàn tất, không phải khi vừa gửi tác vụ vào executor.

## 3. Những số liệu phải có ở ứng dụng

Redis chỉ nhìn thấy các lệnh và trạng thái Stream. Nó không biết một hóa đơn đã commit hay một API chuyển tiền thực sự thành công.

Một bộ số liệu ứng dụng nên có:

- Tốc độ nhận thông điệp mới và tốc độ nhận thông điệp phục hồi.
- Số lượng tác vụ đang chạy, số tác vụ chờ trong bộ nhớ và số bị từ chối vì hết năng lực.
- Thời gian xử lý thành công, thất bại và thời gian chờ downstream.
- Số kết quả nghiệp vụ đã commit hoặc đã xác định hoàn tất.
- Số lần phát hiện sự kiện đã xử lý trước đó bằng idempotency.
- Số lần xác nhận thất bại sau commit.
- Độ trễ đầu cuối và tuổi sự kiện chưa hoàn tất.
- Tốc độ claim, retry và chuyển DLQ.
- Thời điểm có tiến triển hữu ích gần nhất của từng worker hoặc phân vùng.

Nhịp sống của tiến trình và tiến triển nghiệp vụ là hai tín hiệu khác nhau. Một worker vẫn gửi heartbeat nhưng kẹt ở downstream có thể không hoàn tất công việc. Một worker không tạo `XACK` trong lúc không có đầu vào lại có thể hoàn toàn khỏe.

Không đưa event ID hoặc order ID vào label của metric cho mỗi thông điệp; số chuỗi thời gian sẽ tăng không kiểm soát. Các ID này phù hợp hơn trong log hoặc trace. Metric nên dùng tập label có giới hạn như topic, group, phân vùng và loại kết quả; danh tính pod thay đổi liên tục cũng cần chính sách thu thập phù hợp.

## 4. Đọc trạng thái Redis theo câu hỏi cụ thể

### 4.1. Stream còn giữ những gì?

```redis
XINFO STREAM msg:{prod|commerce|orders|p07}:stream
```

Thông tin này giúp hiểu độ dài và phạm vi lịch sử còn giữ. Nó không cho biết một group cụ thể còn bao nhiêu công việc chưa hoàn tất. `XLEN` cũng chỉ đếm bản ghi đang tồn tại trong Stream, kể cả các bản ghi mọi group đã xử lý.

### 4.2. Group có theo kịp đầu vào không?

```redis
XINFO GROUPS msg:{prod|commerce|orders|p07}:stream
```

Cần quan sát số consumer, pending và lag khi trường lag có sẵn, có ý nghĩa trong trạng thái hiện tại. Lag phản ánh phần chưa giao theo cách Redis theo dõi, không bao gồm toàn bộ thời gian chờ hoặc tiến độ nghiệp vụ bên ngoài.

Trong một số trường hợp, chẳng hạn cách đặt vị trí đọc hoặc trạng thái lịch sử không cho phép tính đầy đủ, lag có thể không xác định. Không diễn giải giá trị thiếu thành bằng không.

### 4.3. Consumer nào đang giữ công việc?

```redis
XINFO CONSUMERS msg:{prod|commerce|orders|p07}:stream invoice-v1
```

Danh sách consumer giúp liên hệ số pending với tên instance. Các trường idle và inactive có ngữ nghĩa hoặc mức hỗ trợ khác nhau theo phiên bản Redis. Không mặc định một trường idle là thời gian kể từ kết quả nghiệp vụ thành công gần nhất.

Các lệnh đọc có thể làm thay đổi dấu thời gian tương tác mà vẫn không tạo ra kết quả nghiệp vụ. Kết hợp thông tin Redis với heartbeat ứng dụng và thời điểm commit gần nhất.

### 4.4. Pending đang tồn tại ra sao?

```redis
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1 - + 20
```

Dạng tổng quan cho biết quy mô pending và phân bố theo consumer. Dạng chi tiết cung cấp ID, chủ sở hữu, thời gian idle và số lần giao của các mục được trả về.

Ở phiên bản hỗ trợ tùy chọn `IDLE`, có thể tìm mục vượt ngưỡng:

```redis
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1 IDLE 60000 - + 20
```

Mọi giá trị thời gian ở ngưỡng ví dụ trên là mili giây. Lệnh chỉ trả một phần dữ liệu theo giới hạn và phạm vi đã chọn, không chứng minh rằng ngoài mẫu đó không có mục cũ hơn hoặc nhiều lỗi hơn.

Danh sách theo message ID không phải thứ tự tuyệt đối của thời gian idle. Một bản ghi rất cũ vừa được claim có thể có idle thấp, trong khi một bản ghi mới hơn bị giữ lâu lại có idle cao. Muốn theo dõi tuổi nghiệp vụ lớn nhất, cần dữ liệu timestamp hoặc chỉ mục bổ sung thay vì chỉ nhìn vài message ID đầu tiên.

## 5. Phân biệt lag, pending và độ trễ nghiệp vụ

Ba tình huống sau có hình dạng khác nhau:

| Hiện tượng | Lag chưa giao | Pending | Kết quả nghiệp vụ |
|---|---|---|---|
| Không đủ consumer để đọc | Tăng | Có thể thấp | Tốc độ hoàn tất thấp hơn đầu vào |
| Đọc quá nhanh rồi nghẽn downstream | Có thể thấp | Tăng | Độ trễ và tác vụ trong bộ nhớ tăng |
| Commit thành công nhưng ack lỗi | Có thể thấp | Tăng hoặc giữ cao | Kết quả nghiệp vụ vẫn tăng, lỗi xác nhận tăng |

Nếu chỉ cảnh báo pending, trường hợp thứ nhất có thể bị bỏ sót. Nếu chỉ cảnh báo lag, trường hợp thứ hai có thể bị bỏ sót. Nếu chỉ đếm commit, trường hợp thứ ba có thể chưa bị phát hiện dù sắp tạo nhiều lần giao lại.

Cũng cần theo dõi phân vùng riêng. Tổng hệ thống có thể còn năng lực nhưng một routing key nóng làm phân vùng `p07` chậm. Tăng worker cho các phân vùng khác không giải quyết điểm nghẽn đó, đặc biệt khi `p07` phải xử lý tuần tự để giữ thứ tự.

## 6. Thiết kế cảnh báo gắn với cam kết dịch vụ

Một SLO minh họa là phần lớn sự kiện phải tạo hóa đơn trong một phút, và không có sự kiện hợp lệ nào bị bỏ quên quá cửa sổ phục hồi đã cam kết. Các giá trị cụ thể phải do yêu cầu nghiệp vụ và năng lực hệ thống quyết định.

Cảnh báo nên kết hợp điều kiện theo thời gian:

```text
Có đầu vào hoặc có backlog cần xử lý
VÀ không có tiến triển hữu ích trong một khoảng đủ dài
```

Hoặc:

```text
Tuổi công việc chưa hoàn tất vượt ngưỡng
VÀ không giảm qua nhiều lần quan sát
```

Không dùng một lần đo ngắn để kết luận tiến trình chết. Ngược lại, một mục rất cũ trong hệ thống tài chính có thể đáng điều tra dù tổng pending nhỏ.

Các tín hiệu nên có gồm:

- Độ trễ đầu cuối vượt SLO trong một cửa sổ bền vững.
- Pending idle vượt ngưỡng phục hồi hợp lệ.
- Có pending nhưng vòng claim không chạy hoặc không tạo tiến triển.
- Có backlog nhưng không còn worker sẵn sàng cho một phân vùng.
- Lỗi xác nhận sau commit tăng mạnh.
- Tốc độ thất bại hoặc DLQ tăng đột biến.
- Dữ liệu bị thiếu khi đọc lại pending.
- Cửa sổ retention còn lại quá nhỏ so với thời gian dự kiến để bắt kịp.

Một heartbeat chỉ xác nhận tiến trình còn thực hiện được đường gửi heartbeat. Đừng để nó thay thế kiểm tra năng lực xử lý thực tế.

## 7. Điều gì xảy ra khi máy khách chết?

Giả sử consumer A nhận ba thông điệp:

```text
M1: chưa bắt đầu xử lý
M2: transaction đang chạy, chưa commit
M3: đã commit nhưng chưa XACK
```

Tiến trình A bị dừng đột ngột. Redis có thể vẫn ghi cả ba mục trong PEL của A. Consumer B gọi:

```redis
XREADGROUP GROUP invoice-v1 invoice-pod-b-worker-1 COUNT 20 BLOCK 2000 STREAMS msg:{prod|commerce|orders|p07}:stream >
```

Lệnh đó nhận các bản ghi mới của group, không tự lấy ba mục pending của A. Nếu ứng dụng chỉ có vòng đọc này, M1, M2 và M3 có thể bị bỏ lại vô thời hạn dù worker mới vẫn xử lý thông điệp mới.

Cần một đường phục hồi chủ động:

```text
phát hiện pending đủ điều kiện
    -> chuyển quyền sở hữu sang worker phục hồi
    -> chạy handler idempotent
    -> commit hoặc xác định đã hoàn tất
    -> XACK
```

Không cần chứng minh tuyệt đối rằng A đã chết mới có thể claim. Tuy nhiên, chính sách phải chấp nhận khả năng A chỉ chậm, bị ngắt mạng hoặc tạm dừng JVM rồi tiếp tục. Claim thay đổi quyền sở hữu trong Redis, không hủy một tác vụ đang chạy trên A.

## 8. Khôi phục bằng XAUTOCLAIM

Với Redis hỗ trợ `XAUTOCLAIM` từ phiên bản 6.2:

```redis
XAUTOCLAIM msg:{prod|commerce|orders|p07}:stream invoice-v1 invoice-pod-b-worker-1 60000 0-0 COUNT 20
```

Lệnh tìm pending đã idle ít nhất 60 giây và chuyển các mục phù hợp cho consumer B. Giá trị 60 giây là ví dụ; chọn ngưỡng dựa trên phân bố thời gian xử lý hợp lệ, khoảng dừng JVM, timeout downstream và thời gian phục hồi mong muốn.

Ngưỡng nhỏ hơn thời gian xử lý bình thường sẽ tạo xử lý chồng lấn. Ngưỡng quá lớn làm công việc chờ lâu sau khi worker thực sự chết. Sử dụng p99 hoặc một độ trễ đuôi quan sát được chỉ là đầu vào của quyết định; các tác vụ dài bất thường vẫn cần chính sách riêng.

### 8.1. Cursor và vòng quét có giới hạn

`XAUTOCLAIM` trả cursor để tiếp tục quét. Vòng phục hồi cần:

1. Bắt đầu một lượt quét từ `0-0`.
2. Xử lý các bản ghi được trả về bằng handler thông thường có idempotency.
3. Dùng cursor trả về cho lần gọi tiếp theo.
4. Khi cursor về `0-0`, kết thúc lượt; chạy lượt mới theo lịch.
5. Giới hạn số bản ghi hoặc thời gian phục hồi mỗi vòng để không chiếm toàn bộ năng lực.

Một lần trả batch rỗng không luôn có nghĩa lượt quét đã hoàn tất. Phải đọc cursor. Cũng không nên khởi động lại ở `0-0` sau mọi batch mà bỏ qua cursor, vì có thể quét lặp một đoạn và phục hồi kém hiệu quả.

Cấu trúc kết quả và cách thông báo các mục có payload đã bị xóa khác nhau giữa phiên bản Redis. Client phải giải mã theo phiên bản được hỗ trợ; trường hợp thiếu payload cần được ghi nhận như một vấn đề dữ liệu, không phải thành công xử lý.

### 8.2. Claim là thao tác thay đổi trạng thái

Không dùng `XAUTOCLAIM` hoặc `XCLAIM` như một lệnh chỉ để đo số liệu. Claim thay đổi chủ sở hữu, thời điểm idle và có thể ảnh hưởng bộ đếm giao theo tùy chọn. Dùng `XPENDING` và `XINFO` cho quan sát, dùng claim trong đường phục hồi có kiểm soát.

Heartbeat riêng của ứng dụng không tự đặt lại idle của từng mục trong PEL. Nếu một công việc hợp lệ kéo dài lâu, cần chọn ngưỡng thích hợp hoặc thiết kế cơ chế theo dõi tiến độ và quyền xử lý rõ ràng. Không mặc định một heartbeat đang chạy sẽ ngăn claim công việc đó.

## 9. Nhận lại pending của chính consumer

Khi một consumer còn dùng đúng danh tính cũ, nó có thể đọc các pending đã thuộc về mình bằng ID lịch sử thay vì `>`:

```redis
XREADGROUP GROUP invoice-v1 invoice-pod-a-worker-1 COUNT 20 STREAMS msg:{prod|commerce|orders|p07}:stream 0
```

Cách đọc này có ngữ nghĩa khác đọc thông điệp mới. Cần phân trang theo ID được trả về và áp dụng chính sách retry để không lặp nóng cùng một mục thất bại.

Nếu lần khởi động mới dùng consumer name khác, đọc pending của tên mới không thu hồi pending của tên cũ. Khi đó cần claim hoặc cơ chế chuyển giao được thiết kế riêng.

Một trường hợp dễ bỏ sót là phản hồi `XREADGROUP` bị mất: Redis đã giao bản ghi và thêm vào PEL, nhưng client không nhận được payload. Kết nối lại rồi chỉ đọc `>` có thể để bản ghi đó bị giữ lại. Đường đọc pending hoặc claim định kỳ giải quyết cả trường hợp không biết mình đã nhận công việc.

## 10. Xử lý lại phải an toàn với tác dụng phụ đã có

Sau khi phục hồi, M1 và M2 có thể cần thực hiện nghiệp vụ, còn M3 đã có kết quả. Worker mới không phân biệt chắc chắn được chỉ từ PEL.

Một mẫu xử lý với cơ sở dữ liệu quan hệ:

```text
BEGIN TRANSACTION
    ghi (handlerName, eventId) vào bảng có unique constraint nếu chưa có
    nếu vừa ghi mới: áp dụng thay đổi nghiệp vụ trong cùng transaction
    nếu đã tồn tại: không áp dụng lại tác dụng phụ
COMMIT
XACK
```

Dấu chống lặp phải nằm cùng transaction với thay đổi nghiệp vụ nếu muốn tránh khoảng hở giữa hai trạng thái. Một khóa Redis đặt trước hoặc sau commit cơ sở dữ liệu không tự tạo tính nguyên tử xuyên hai hệ thống.

Với API bên ngoài, cần dùng idempotency key được hệ thống đích hỗ trợ hoặc tra cứu, đối soát kết quả chưa rõ. Timeout sau một yêu cầu chuyển tiền không chứng minh giao dịch chưa được thực hiện.

Nếu worker cũ tỉnh lại sau khi bị claim, hai worker có thể đồng thời xử lý. Unique constraint, điều kiện phiên bản hoặc cơ chế idempotency ở hệ thống đích phải bảo vệ tác dụng phụ. Nếu yêu cầu quyền xử lý độc quyền nghiêm ngặt, có thể cần fencing token mà hệ thống đích kiểm tra; thời hạn lease một mình không dừng được worker cũ.

Không xác nhận trong `finally`. Chỉ xác nhận sau khi nghiệp vụ đã commit, đã xác định xử lý trước đó, hoặc đã chuyển trách nhiệm bền vững sang DLQ hay một hệ thống tiếp theo được thiết kế cho mục đích đó.

## 11. Tích hợp vòng đọc và vòng phục hồi trong Java

Một cấu trúc ứng dụng có thể gồm:

```text
new-message reader
    -> nhận bản ghi mới theo giới hạn năng lực

recovery scanner
    -> claim pending đủ điều kiện theo ngân sách phục hồi

bounded processing executor
    -> chạy cùng một handler idempotent
    -> commit thành công rồi xác nhận

metrics and health reporting
    -> ghi độ trễ, kết quả, tiến triển và lỗi
```

Giả mã:

```java
void processOne(StreamMessage message) {
    long startNanos = System.nanoTime();
    try {
        businessHandler.processIdempotentlyAndCommit(message);
        metrics.businessCompleted(message.origin(),
                System.nanoTime() - startNanos);
    } catch (RuntimeException processingFailure) {
        metrics.businessFailed(message.origin(),
                System.nanoTime() - startNanos);
        retryPolicy.recordFailure(message, processingFailure);
        return; // Không xác nhận một công việc chưa hoàn tất.
    }

    long ackStartNanos = System.nanoTime();
    try {
        redis.ack(message.streamKey(), "invoice-v1", message.id());
        metrics.ackCompleted(System.nanoTime() - ackStartNanos);
    } catch (RuntimeException ackFailure) {
        metrics.ackFailedAfterCommit();
        ackRetry.record(message, ackFailure);
    }
}
```

Đây là mã minh họa ranh giới trách nhiệm. Cơ chế ghi retry, ack retry, DLQ và thu thập số liệu phải có mức bền vững phù hợp; không mặc định một danh sách trong bộ nhớ sẽ sống qua tiến trình chết.

Cả bản ghi mới và bản ghi claim nên đi qua cùng quy tắc nghiệp vụ. Nếu có đường phục hồi riêng bỏ qua kiểm tra schema hoặc idempotency, sự cố có thể chỉ xuất hiện khi hệ thống đang khôi phục.

Vòng đọc blocking cần kết nối và timeout phù hợp với Redis client. Không dùng một kết nối bị `XREADGROUP BLOCK` chiếm để mong nó đồng thời phục vụ mọi lệnh xác nhận. Timeout lệnh phía client nên tính đến khoảng BLOCK và dư địa mạng; việc timeout liên tục do cấu hình có thể tạo reconnect và pending ngoài ý muốn.

Redis Cluster còn yêu cầu các khóa trong một lệnh nhiều Stream cùng slot. Với phân vùng nằm ở các slot khác nhau, thường cần các vòng đọc riêng được client Cluster điều hướng đúng. Theo dõi số kết nối blocking khi tăng số phân vùng và số group.

## 12. Điều chỉnh tốc độ phục hồi để bắt kịp

Khôi phục có hai mục tiêu: xử lý công việc cũ và tiếp tục phục vụ đầu vào mới. Nếu tiếp tục đọc quá nhiều trong khi downstream vẫn chậm, pending và bộ nhớ ứng dụng sẽ tăng nhanh hơn tốc độ hoàn tất.

Một ước lượng đơn giản:

```text
thời gian bắt kịp ≈ backlog / (năng lực hoàn tất - tốc độ đầu vào)
```

Công thức chỉ có ý nghĩa khi năng lực hoàn tất lớn hơn đầu vào và các đại lượng dùng cùng đơn vị công việc.

Ví dụ, còn 900.000 bản ghi cần hoàn tất, đầu vào là 1.000 bản ghi/giây và năng lực hoàn tất bền vững là 1.500 bản ghi/giây. Phần dư là 500 bản ghi/giây, nên ước lượng bắt kịp khoảng 1.800 giây, tức 30 phút. Retry, điểm nóng phân vùng và biến động downstream có thể làm thời gian dài hơn.

Đếm số lần đọc hoặc số lần gọi handler không phản ánh năng lực hoàn tất hữu ích. Một retry storm có thể tạo nhiều lượt xử lý nhưng hầu như không giảm công việc còn lại.

Cần đặt ngân sách cho recovery: số claim mỗi giây, số tác vụ đồng thời, số pending được đưa vào bộ nhớ và tỷ lệ năng lực dành cho việc mới. Nếu nghiệp vụ cần thứ tự nghiêm ngặt theo phân vùng, có thể phải phục hồi phần cũ trước và điều phối một chủ sở hữu xử lý tuần tự; consumer group không tự bảo đảm thứ tự hoàn tất khi nhiều worker chạy song song.

## 13. Runbook khi có cảnh báo độ trễ

Một trình tự điều tra có thể như sau:

1. **Xác định phạm vi.** Một phân vùng, một group, một tenant hay toàn hệ thống bị ảnh hưởng? Có đầu vào mới không?
2. **Xem kết quả nghiệp vụ.** Tốc độ commit và độ trễ đầu cuối có suy giảm thực sự không, hay chỉ metric bị gián đoạn?
3. **So sánh lag với pending.** Chưa đọc kịp hay đã đọc nhưng chưa hoàn tất?
4. **Liên hệ consumer với tiến trình.** Pod còn chạy, heartbeat còn mới và có tiến triển không? Có JVM pause, hết thread hoặc cạn connection pool không?
5. **Kiểm tra downstream.** Lỗi hoặc độ trễ cơ sở dữ liệu, API, quota và timeout có tăng không?
6. **Kiểm tra Redis và đường mạng.** Tài nguyên, persistence, replication, chuyển slot và reconnect có bất thường không?
7. **Khôi phục có giới hạn.** Claim mục đủ điều kiện, chạy handler idempotent và quan sát tốc độ hoàn tất.
8. **Đánh giá cửa sổ dữ liệu.** Có đủ retention để bắt kịp không? Payload có bị trim hoặc mất không?

Một số lệnh chẩn đoán Redis bổ sung:

```redis
INFO commandstats
INFO memory
INFO persistence
INFO replication
SLOWLOG GET 10
LATENCY LATEST
```

Dữ liệu `LATENCY` phụ thuộc việc giám sát latency đã được cấu hình. Slow log chủ yếu giúp hiểu thời gian thực thi phía Redis, không phải tổng thời gian gồm mạng, hàng đợi trong client, thời gian chờ nghiệp vụ và downstream. Redis không có lệnh chậm vẫn có thể đi cùng một pipeline xử lý chậm.

Tránh quét toàn bộ dữ liệu chi tiết hoặc ghi payload hàng loạt chỉ để cập nhật dashboard thường xuyên. Dùng truy vấn có giới hạn và chỉ đi sâu khi điều tra một phạm vi cụ thể.

## 14. Những thao tác dễ làm tình hình xấu hơn

| Thao tác | Nguy cơ | Hướng xử lý phù hợp hơn |
|---|---|---|
| Xác nhận tất cả pending để làm sạch biểu đồ | Xóa đường giao lại của công việc chưa hoàn tất | Điều tra, phục hồi hoặc chuyển DLQ bền vững |
| Xóa consumer đang còn pending | Có thể làm mất đường claim thông thường của các mục đó | Chuyển quyền hoặc xử lý pending trước khi dọn |
| Xóa rồi tạo lại group | Mất trạng thái tiến độ, có thể bỏ sót hoặc đọc lại nhiều | Giữ group, sửa đường đọc và phục hồi |
| Tự tạo group ở `$` sau mọi lỗi NOGROUP | Có thể bỏ qua lịch sử đã có | Điều tra nguyên nhân và chọn điểm bắt đầu có chủ đích |
| Giảm min-idle thật thấp | Nhiều worker cùng xử lý một tác dụng phụ | Dùng phân bố thời gian xử lý và cơ chế idempotency |
| Tăng COUNT và thread vô hạn | Đẩy nghẽn sang bộ nhớ, connection pool và downstream | Giới hạn in-flight và điều chỉnh tốc độ nhận |
| Dùng TTL ngắn để giảm bộ nhớ Stream | Mất cả dữ liệu và trạng thái group | Chính sách retention và dung lượng theo nhu cầu phục hồi |

Khi group thật sự không tồn tại, xử lý đó là thay đổi trạng thái quan trọng, không phải một lỗi kết nối có thể bỏ qua. Khởi tạo cần phân biệt group đã tồn tại, sai kiểu khóa, sai quyền và group bị xóa ngoài ý muốn.

## 15. Điều kiện dữ liệu để khôi phục thành công

PEL không giữ payload riêng vô thời hạn. Trim có thể loại các bản ghi vẫn pending hoặc chưa được group chậm đọc tới. TTL hoặc eviction có thể xóa toàn bộ khóa Stream. Do đó, cửa sổ retention phải bao phủ downtime, thời gian phát hiện, thời gian bắt kịp và khoảng replay được cam kết.

Ví dụ, sự cố được phát hiện sau 20 phút, sửa trong 40 phút và cần 30 phút bắt kịp thì lịch sử một giờ có thể không đủ, nhất là khi lưu lượng tăng trong lúc phục hồi. Cần tính theo tải cao điểm và thêm dư địa thích hợp.

Persistence và replication cũng ảnh hưởng khả năng phục hồi. Một bản ghi `XADD` đã được primary trả lời có thể chưa được bảo vệ ở mọi mức lưu bền và replication mong muốn. Ngược lại, mất trạng thái `XACK` gần nhất trong failover có thể làm công việc được giao lại. Thiết kế nên có nguồn phát lại cho dữ liệu bị thiếu và idempotency cho dữ liệu lặp.

Nếu phát hiện một mục cần xử lý nhưng payload không còn, không xác nhận nó như thể nghiệp vụ thành công. Cần ghi nhận mất khả năng phục hồi từ Stream, tìm dữ liệu ở outbox hoặc nguồn sự thật, rồi đối soát theo quy trình đã xác định.

## 16. Kiểm chứng bằng các điểm dừng có chủ đích

Các tình huống sau giúp kiểm tra cả giám sát lẫn phục hồi:

1. Dừng worker ngay sau khi đọc: pending được phát hiện và claim sau ngưỡng dự kiến.
2. Dừng sau commit nhưng trước `XACK`: worker mới nhận lại nhưng không lặp tác dụng phụ.
3. Làm mất phản hồi đọc: thông điệp đã vào PEL vẫn được tìm thấy.
4. Cho một tác vụ chạy lâu hơn ngưỡng idle: xử lý chồng lấn không phá ràng buộc nghiệp vụ.
5. Để backlog chỉ nằm ở phần chưa giao: cảnh báo không phụ thuộc riêng vào pending.
6. Làm downstream chậm trong khi Redis nhanh: dashboard chỉ ra thời gian xử lý và hàng đợi ứng dụng tăng.
7. Gây lỗi xác nhận sau commit: metric phân biệt với lỗi nghiệp vụ và idempotency bảo vệ lần giao lại.
8. Giữ một phân vùng nóng: chỉ số theo phân vùng làm lộ độ lệch mà trung bình toàn hệ thống che khuất.
9. Phục hồi một backlog lớn: ngân sách recovery không làm lưu lượng mới vượt SLO ngoài phạm vi đã chấp nhận.
10. Cho retention hết trước khi bắt kịp: hệ thống báo thiếu dữ liệu và kích hoạt đối soát thay vì báo thành công giả.

Một quy trình khôi phục đáng tin cậy phải đo được từ lúc công việc ngừng tiến triển tới khi kết quả nghiệp vụ được xác nhận đầy đủ. Redis cung cấp tiến độ Stream, PEL và các lệnh claim; ứng dụng bổ sung mốc thời gian, tính idempotent, giới hạn tải và bằng chứng hoàn tất. Khi hai phần nối với nhau, việc máy khách chết trở thành một tình huống có thể phát hiện, phục hồi và kiểm chứng.