# Hàng đợi thông điệp lỗi và thao tác xử lý lại

Một thông điệp có thể liên tục thất bại dù worker và Redis vẫn hoạt động bình thường: payload sai schema, một bản ghi nghiệp vụ chưa tồn tại, quyền truy cập downstream thay đổi hoặc một lỗi phần mềm chỉ xuất hiện với dữ liệu cụ thể. Nếu cứ thử lại không giới hạn, hệ thống tiêu tốn tài nguyên và che khuất tiến độ của các thông điệp hợp lệ. Nếu xác nhận rồi bỏ qua, hệ thống đánh mất trách nhiệm xử lý.

Hàng đợi thông điệp lỗi, thường gọi là dead-letter queue hoặc DLQ, là nơi nhận các trường hợp không thể hoàn tất theo chính sách xử lý thông thường. Với Redis, có thể dùng một Stream riêng làm DLQ. Giá trị của DLQ nằm ở cả quy trình phân loại, lưu bằng chứng, sửa nguyên nhân, phát lại có kiểm soát và xác nhận kết quả; chỉ tạo thêm một khóa Stream là chưa đủ.

## 1. Phân biệt retry, DLQ và replay

Ba thao tác có mục đích khác nhau:

| Thao tác | Mục đích | Khi phù hợp |
|---|---|---|
| Retry tự động | Thử lại cùng công việc khi lỗi có khả năng tự hết | Timeout tạm thời, giới hạn tốc độ, downstream gián đoạn ngắn |
| Chuyển sang DLQ | Tách trường hợp cần xử lý khác khỏi đường thông thường | Payload không hợp lệ, vượt giới hạn retry, lỗi cần điều tra |
| Replay hoặc redrive | Đưa công việc đã giữ lại vào đường xử lý được chỉ định | Sau khi sửa lỗi, bổ sung dữ liệu hoặc khôi phục downstream |

DLQ không đồng nghĩa thông điệp vô giá trị và cũng không phải bằng chứng hệ thống đã hoàn tất nghiệp vụ. Nó cho biết trách nhiệm đã chuyển sang một quy trình khác.

Ví dụ, dịch vụ hóa đơn xử lý `OrderPaid`. Nếu cơ sở dữ liệu tạm thời không truy cập được, retry có giãn cách thường hợp lý. Nếu payload thiếu `orderId`, retry ngay cùng payload gần như chắc chắn thất bại. Nếu phiên bản consumer hiện tại đọc sai một trường hợp thuế đặc biệt, thông điệp cần được giữ lại tới khi có bản sửa và có thể phát lại.

Các lệnh Streams không tự cung cấp toàn bộ chính sách DLQ, bộ đếm retry nghiệp vụ, lịch retry có giãn cách và vòng replay. Ứng dụng phải thiết kế những phần đó.

## 2. Chọn phạm vi DLQ theo bên chịu trách nhiệm

Giả sử luồng đơn hàng có hai consumer group: `invoice-v1` và `analytics-v1`. Một bản ghi có thể thành công ở phân tích nhưng thất bại ở hóa đơn.

Vì lỗi thuộc một bước xử lý cụ thể, DLQ cần giữ được danh tính handler hoặc group liên quan. Một quy ước khóa theo phân vùng và handler:

```text
msg:{prod|commerce|orders|p07}:stream
msg:{prod|commerce|orders|p07}:dlq:invoice-v1
msg:{prod|commerce|orders|p07}:replay:invoice-v1
```

Các khóa cùng hash tag `prod|commerce|orders|p07` nằm cùng hash slot trong Redis Cluster. Điều này hỗ trợ các thao tác phối hợp nhiều khóa bằng transaction hoặc Lua trong phạm vi phân vùng.

Không dùng chung một hash tag cho mọi phân vùng chỉ để thuận tiện thao tác. Khi đó các khóa cùng slot và tải sẽ bị gom vào một nơi. Khác hash tag cũng không bảo đảm khác node; cần kiểm tra phân bố slot và tải thực tế.

Có thể chọn một DLQ dùng chung nếu lưu đầy đủ topic, phân vùng, handler và quyền sở hữu. Đổi lại, việc phân quyền, retention, tìm kiếm và điều phối replay trở nên phức tạp hơn. Một DLQ cho mỗi thông điệp hoặc mỗi lỗi riêng lẻ lại gây bùng nổ số khóa. Quyết định nên dựa trên số pipeline, nhu cầu tách vận hành và khối lượng lỗi dự kiến.

## 3. Envelope của bản ghi lỗi

Chỉ lưu payload và chuỗi ngoại lệ thường không đủ để phục hồi đúng. Một bản ghi lỗi nên có các nhóm thông tin sau:

| Nhóm | Trường minh họa | Mục đích |
|---|---|---|
| Danh tính nghiệp vụ | `eventId`, `eventType`, `schemaVersion` | Nhận ra cùng sự kiện và chọn decoder |
| Nguồn | `sourceStream`, `sourceMessageId`, `sourceGroup` | Truy lại lần giao nhận gây lỗi |
| Danh tính lỗi | `failureId`, `rootFailureId` | Chống trùng bản ghi lỗi và nối các lần replay |
| Xử lý | `handlerName`, `handlerVersion`, `attemptCount` | Biết ai xử lý và đã thử ra sao |
| Thời gian | `firstFailedAt`, `lastFailedAt` | Tính tuổi lỗi và giới hạn thời gian retry |
| Nguyên nhân | `errorCode`, `errorCategory`, `errorSummary` | Phân loại và tìm kiếm |
| Dữ liệu | `payload`, `payloadRef`, `payloadHash` | Phục hồi nội dung và kiểm tra tính toàn vẹn |
| Điều phối | `routingKey`, `partitionVersion`, `correlationId` | Đưa lại đúng đường và nối với yêu cầu nghiệp vụ |

Không nhất thiết mọi trường đều nằm trực tiếp trong Redis. Với payload lớn, có thể lưu tham chiếu tới kho dữ liệu bền vững. Thời hạn giữ và quyền truy cập kho đó phải đủ cho cả vòng đời DLQ; một URL hết hạn sau vài phút không phải phương án lưu payload để điều tra trong nhiều ngày.

Cần phân biệt các ID:

- `eventId` xác định một sự kiện nghiệp vụ bất biến qua retry và replay.
- `sourceMessageId` xác định một bản ghi tại một Stream nguồn; hai lần `XADD *` có thể tạo hai ID cho cùng event ID.
- `failureId` xác định một lần chuyển trách nhiệm lỗi, có thể được suy ra ổn định từ Stream nguồn, group và message ID nguồn.
- `replayOperationId` xác định một yêu cầu phát lại; retry cùng yêu cầu phải giữ ID này.
- `rootFailureId` nối các lần thất bại sau replay về cùng một vụ việc để tránh mất dấu vòng lặp.

Thông báo lỗi cần đủ để chẩn đoán nhưng không chứa token, mật khẩu hoặc dữ liệu cá nhân ngoài nhu cầu xử lý. Không sao chép nguyên stack trace và mọi header HTTP vào DLQ theo mặc định. Có thể lưu mã lỗi, bản tóm tắt đã lọc và liên kết tới hệ thống log có quyền truy cập phù hợp.

## 4. Chính sách quyết định khi nào chuyển lỗi

Một chính sách nên xét loại lỗi, số lần thử và tuổi công việc. Không nên chỉ dùng một con số retry cho mọi tình huống.

| Loại lỗi | Cách xử lý thường phù hợp | Điều cần tránh |
|---|---|---|
| Kết nối downstream gián đoạn | Retry có backoff, giới hạn tổng thời gian | Retry dồn dập trên mọi worker |
| Downstream trả giới hạn tốc độ | Tôn trọng khoảng chờ và giảm tốc độ | Coi là payload hỏng rồi đẩy hàng loạt vào DLQ |
| Schema không hỗ trợ | Giữ lại để nâng cấp hoặc chuyển đúng handler | Parse lại liên tục cùng dữ liệu |
| Thiếu trường bắt buộc | DLQ với nguyên nhân rõ | Xác nhận và bỏ qua không lưu bằng chứng |
| Thiếu dữ liệu phụ thuộc có thể đến muộn | Retry có giới hạn hoặc chờ điều kiện nghiệp vụ | Kết luận hỏng ngay khi hệ thống có tính nhất quán cuối |
| Kết quả gọi API chưa rõ vì timeout | Đối soát theo ID ổn định | Thử lại tác dụng phụ nguy hiểm một cách mù quáng |
| Lỗi phần mềm có tính xác định | DLQ và sửa consumer | Cho retry vô hạn giữ nóng CPU |

Một chính sách minh họa có thể là tối đa 8 lần xử lý trong 6 giờ, với backoff tăng dần và jitter. Đây là ví dụ để làm rõ các chiều của chính sách, không phải giá trị phù hợp cho mọi nghiệp vụ.

```text
cap = min(maxDelay, baseDelay * 2^(attempt - 1))
delay = random(0, cap)
```

Giới hạn số mũ để tránh tràn số. Lưu thời điểm thử tiếp theo nếu lịch phải sống qua lần khởi động lại. Không giữ hàng nghìn thread Java ngủ để chờ retry dài.

Redis Streams không có trường thời gian làm thông điệp tự ẩn tới `nextAttemptAt`. Nếu cần retry theo lịch, có thể dùng Sorted Set lưu thời điểm đến hạn và một bộ lập lịch chuyển công việc trở lại đường xử lý. Cơ chế lấy việc đến hạn, chuyển giao, chống lặp và phục hồi bộ lập lịch vẫn phải được thiết kế; một lệnh `ZREM` trước khi gửi thành công có thể làm mất công việc.

Số lần delivery trong thông tin pending hữu ích để quan sát, nhưng không luôn bằng số lần ứng dụng đã gọi downstream. Các lần đọc lại, claim, xử lý một phần và retry nội bộ có thể khác nhau. Nếu chính sách cần số lần thực thi nghiệp vụ chính xác, hãy duy trì bộ đếm có định nghĩa rõ ràng.

## 5. Chuyển sang DLQ mà không đánh mất bản gốc

Thông điệp đang thất bại thường nằm trong Pending Entries List của group nguồn. Chỉ nên xác nhận nguồn sau khi DLQ hoặc nơi tiếp nhận khác đã giữ đủ thông tin để tiếp tục chịu trách nhiệm.

Thứ tự cơ bản:

```text
1. Xác định thông điệp đủ điều kiện chuyển lỗi.
2. Tạo failureId ổn định và envelope lỗi.
3. Ghi bản lỗi vào DLQ, kiểm tra kết quả.
4. XACK message ID nguồn trong đúng group nguồn.
```

Ví dụ bằng `redis-cli`:

```redis
XADD msg:{prod|commerce|orders|p07}:dlq:invoice-v1 * failureId fail-p07-invoice-1795900000000-0 eventId evt-order-815-paid-1 sourceStream msg:{prod|commerce|orders|p07}:stream sourceMessageId 1795900000000-0 sourceGroup invoice-v1 errorCode UNSUPPORTED_SCHEMA schemaVersion 4 attemptCount 1
```

Sau khi ghi thành công và đã giữ đầy đủ payload hoặc tham chiếu bền vững:

```redis
XACK msg:{prod|commerce|orders|p07}:stream invoice-v1 1795900000000-0
```

Các ID và field ở đây là minh họa; khi thực hiện phải dùng thông điệp thực tế. Không bỏ payload chỉ vì ví dụ lệnh đã lược bớt để dễ đọc.

### 5.1. Cửa sổ lỗi giữa hai lệnh

Nếu ghi DLQ thành công rồi tiến trình chết trước `XACK`, bản gốc còn pending. Lần phục hồi có thể ghi thêm một mục DLQ cho cùng lỗi. Vì vậy, phía quản lý DLQ phải nhận ra các mục có cùng `failureId`, hoặc tầng chuyển lỗi phải có cơ chế chống ghi trùng đáng tin cậy.

Nếu `XADD` bị timeout, kết quả chưa rõ. Không xác nhận bản gốc chỉ vì đã gửi lệnh. Có thể tra trạng thái theo failure ID hoặc retry bằng cùng failure ID và chấp nhận khả năng có bản ghi vật lý trùng nhưng chỉ một vụ việc logic.

Nếu xác nhận trước rồi ghi DLQ, tiến trình chết ở giữa có thể làm bản gốc không còn pending và DLQ chưa có dữ liệu. Đây là thứ tự cần tránh.

### 5.2. Transaction hoặc Lua không thay thế việc xử lý lỗi

Các khóa cùng slot cho phép phối hợp ghi DLQ và xác nhận nguồn trong transaction hoặc script Redis. Điều đó giúp tránh client khác quan sát một phần quá trình trong lúc thao tác đang chạy.

Tuy nhiên, Redis không cung cấp rollback tổng quát cho những lệnh ghi đã chạy trước một lỗi runtime. Trong `MULTI/EXEC`, một lệnh lỗi lúc thực thi không tự hủy tác dụng của mọi lệnh còn lại. Ví dụ, nếu ghi DLQ lỗi vì sai kiểu khóa mà ứng dụng vẫn xác nhận nguồn, công việc có thể bị bỏ sót.

Một thiết kế dùng Lua cần kiểm tra đầu vào, kiểu dữ liệu, group, trạng thái nguồn và các điều kiện liên quan trước khi thay đổi. Một thiết kế dùng transaction phải kiểm tra từng kết quả, không chỉ kiểm tra rằng `EXEC` đã trả lời. Cả hai vẫn cần xử lý timeout chưa rõ kết quả, replication, persistence và khả năng nhận lại cùng yêu cầu.

Đối với Redis Cluster, không thể tùy ý gom Stream nguồn và DLQ ở hai slot khác nhau vào cùng một transaction hoặc script. Nếu chủ đích đặt DLQ ở nơi khác để tách tải hoặc tăng mức lưu bền, cần cơ chế chuyển giao có retry và chống lặp qua ranh giới đó.

## 6. Ranh giới xử lý trong ứng dụng Java

Giả mã dưới đây minh họa thứ tự chuyển lỗi. `appendFailure` chỉ trả về thành công khi đã nhận kết quả ghi; nếu kết quả chưa rõ, nó phải báo trạng thái phù hợp để tầng điều phối retry hoặc đối soát.

```java
void moveToDlq(StreamMessage message, FailureReason reason) {
    FailureEnvelope failure = FailureEnvelope.from(
            message,
            "invoice-v1",
            stableFailureId(message, "invoice-v1"),
            reason);

    DlqReceipt receipt = dlqPublisher.appendFailure(failure);
    if (!receipt.confirmed()) {
        throw new TransferNotConfirmedException(failure.failureId());
    }

    // Đến đây DLQ đã nhận trách nhiệm theo cam kết của publisher.
    // Nếu ack lỗi, nguồn có thể được phục hồi và chuyển lỗi lần nữa.
    redis.ack(message.streamKey(), "invoice-v1", message.id());
}
```

Publisher và hệ quản lý DLQ phải giải quyết bản ghi trùng theo failure ID nếu dùng cách chuyển ít nhất một lần. Không biến `receipt.confirmed()` thành một biến được đặt ngay sau khi đưa lệnh vào hàng đợi trong bộ nhớ.

Cũng không đặt `ack` trong `finally`, vì ghi DLQ có thể thất bại. Khi dùng `CompletableFuture`, nối bước xác nhận với future ghi đã hoàn tất thành công, không với thời điểm future vừa được tạo.

Nếu handler đã commit một phần tác dụng phụ trước khi quyết định chuyển lỗi, envelope cần ghi được trạng thái có thể có đó. Replay phải có idempotency hoặc đối soát. DLQ không rollback một hóa đơn, email hay lệnh chuyển tiền đã được thực hiện.

## 7. Tách dữ liệu bất biến khỏi trạng thái điều tra

Một Stream phù hợp để giữ nhật ký bản ghi lỗi. Nhưng trạng thái hiện tại của một vụ việc thường thay đổi: mới phát hiện, đã phân loại, được phê duyệt replay, đang chạy, thành công hoặc tiếp tục lỗi.

Có thể dùng Hash Redis hoặc một cơ sở dữ liệu vận hành để lưu trạng thái theo `failureId`, trong khi giữ bản gốc của lỗi làm bằng chứng. Ví dụ:

```text
NEW
  -> TRIAGED
  -> REPLAY_REQUESTED
  -> REPLAY_DISPATCHED
  -> SUCCEEDED
```

Các nhánh khác có thể là:

```text
TRIAGED -> IGNORED_WITH_REASON
REPLAY_DISPATCHED -> FAILED_AGAIN
REPLAY_DISPATCHED -> OUTCOME_UNKNOWN
```

`REPLAY_DISPATCHED` chỉ nói công việc đã được gửi tới đường xử lý. Nó không đồng nghĩa tác dụng phụ đã thành công. `OUTCOME_UNKNOWN` hữu ích khi không thể kết luận sau timeout hoặc thiếu phản hồi; không ép mọi tình huống vào thành công hoặc thất bại chắc chắn.

Các chuyển trạng thái nên kiểm tra phiên bản hoặc trạng thái mong đợi để hai người hoặc hai worker không đồng thời tạo các lệnh replay ngoài ý muốn. Có thể dùng compare-and-set trong cơ sở dữ liệu, Lua hoặc `WATCH` phù hợp với nơi lưu trạng thái.

Nếu thêm consumer group cho DLQ để chia việc điều tra, `XACK` của group đó chỉ kết thúc pending của group DLQ. Nó không tự chứng minh replay đã thành công và không xóa bản ghi lỗi. Nhóm điều tra, nhóm xử lý chính và nhóm replay là các phạm vi khác nhau.

## 8. Chọn đường replay theo phạm vi tác động

Có ba hướng thường gặp:

| Đường replay | Ưu điểm | Điều cần kiểm soát |
|---|---|---|
| Ghi lại vào Stream nguồn | Dùng lại hạ tầng xử lý thông thường | Mọi group theo dõi nguồn có thể nhận sự kiện mới |
| Ghi vào Stream replay của riêng handler | Giới hạn bên nhận, dễ đặt hạn mức | Cần vòng đọc và chính sách vận hành riêng |
| Tạo job sửa chữa trong hệ thống bền vững khác | Phù hợp tác vụ đối soát hoặc sửa dữ liệu đặc biệt | Cần theo dõi chuyển giao và kết quả xuyên hệ thống |

Nếu chỉ dịch vụ hóa đơn cần xử lý lại, ghi vào Stream nguồn có thể khiến cả phân tích và thông báo nhận lại sự kiện. Chỉ chọn hướng này khi các handler liên quan chấp nhận replay và có idempotency phù hợp.

Một Stream replay riêng có thể là:

```text
msg:{prod|commerce|orders|p07}:replay:invoice-v1
```

Tạo group phục vụ replay:

```redis
XGROUP CREATE msg:{prod|commerce|orders|p07}:replay:invoice-v1 invoice-replay-v1 0 MKSTREAM
```

Điểm bắt đầu `0` cho phép đọc phần dữ liệu đang giữ trong Stream. Dùng `$` khi đã có job replay trong Stream có thể bỏ qua các job trước thời điểm tạo group.

Group replay có thể mang tên khác, nhưng danh tính idempotency của nghiệp vụ cần được giữ đúng. Nếu handler chính chống lặp theo `(invoice-v1, eventId)`, đường replay không nên tự đổi thành `(invoice-replay-v1, eventId)` chỉ vì tên consumer group thay đổi. Việc đổi namespace như vậy có thể khiến tác dụng phụ đã hoàn tất được áp dụng lại.

## 9. Giữ nguyên sự kiện và phân biệt yêu cầu sửa dữ liệu

Replay cùng một sự kiện nên giữ nguyên event ID và nội dung nghiệp vụ ban đầu. Các metadata vận hành mới có thể gồm:

```text
replayOperationId
rootFailureId
replayRequestedAt
replayReason
replayAttempt
```

Nếu cần sửa payload do producer đã phát sai, không âm thầm thay đổi nội dung nhưng giữ cùng danh tính bất biến. Cần một quy tắc riêng: tạo sự kiện sửa lỗi mới có ID mới và liên kết tới sự kiện gốc, hoặc thực hiện một quy trình sửa dữ liệu được audit với hợp đồng rõ ràng.

Sự kiện sửa lỗi và replay có thể đòi hỏi logic nghiệp vụ khác nhau. Ví dụ, phát lại `OrderPaid` cũ để tạo hóa đơn bị thiếu khác với phát một sự kiện điều chỉnh số tiền sau khi hóa đơn đã tồn tại.

Nếu nghiệp vụ đã thay đổi từ thời điểm sự kiện gốc, cũng cần xác định replay dùng luật hiện tại hay luật tại thời điểm xảy ra. Việc đưa payload cũ vào bản consumer mới mà không kiểm tra ngữ nghĩa có thể tạo kết quả khác mong đợi dù không có lỗi kỹ thuật.

## 10. Quy trình replay một vụ việc

Một quy trình có thể thực hiện theo các bước sau:

1. **Xác định phạm vi.** Chọn failure ID hoặc tập lỗi có cùng nguyên nhân; tránh chọn mọi mục chỉ vì chúng cùng mã lỗi chung.
2. **Kiểm tra điều kiện.** Payload còn truy cập được, schema được hỗ trợ, nguyên nhân đã sửa, downstream sẵn sàng và dấu idempotency còn ý nghĩa.
3. **Kiểm tra tác dụng phụ trước đó.** Tra event ID, trạng thái nghiệp vụ hoặc ID yêu cầu ở hệ thống đích để biết công việc có thể đã hoàn tất một phần hay toàn bộ.
4. **Ghi yêu cầu replay bền vững.** Có replay operation ID, người hoặc hệ thống yêu cầu, lý do, đường đích và hạn mức.
5. **Phát thử một tập nhỏ.** Quan sát kết quả nghiệp vụ, không chỉ quan sát Redis nhận lệnh ghi.
6. **Mở rộng có giới hạn.** Tăng tốc độ trong phạm vi downstream và không để replay làm nghẽn lưu lượng mới.
7. **Đối soát kết quả.** Gắn thành công, thất bại lại hoặc chưa rõ kết quả về đúng operation ID và failure ID.
8. **Đóng vụ việc có bằng chứng.** Giữ lịch sử theo retention và audit đã quy định.

Một replay operation ID được giữ nguyên khi công cụ vận hành retry cùng yêu cầu do mất kết nối. Nếu mỗi lần bấm thử lại tạo ID mới, hệ thống khó phân biệt một thao tác bị gửi lặp với một đợt replay chủ động mới.

Không đánh dấu `SUCCEEDED` ngay sau `XADD` vào Stream replay. Khi đó mới biết Redis đã nhận bản ghi theo cam kết của kết nối, chưa biết handler đã commit kết quả. Có thể nhận kết quả qua một bản ghi trạng thái bền vững, event kết quả hoặc tra dấu đã xử lý trong cơ sở dữ liệu nghiệp vụ.

## 11. Replay và thứ tự theo thực thể

Một sự kiện cũ đưa từ DLQ trở lại có thể đến sau nhiều sự kiện mới. Cùng routing key đưa chúng vào cùng phân vùng không tự đưa sự kiện cũ về vị trí lịch sử ban đầu.

Ví dụ:

```text
OrderCreated phiên bản 1: thành công
OrderPaid phiên bản 2: vào DLQ
OrderCancelled phiên bản 3: đã được xử lý
Sau đó replay OrderPaid phiên bản 2
```

Nếu consumer áp dụng mọi sự kiện không kiểm tra trạng thái, replay có thể đưa đơn hàng về trạng thái sai hoặc tạo tác dụng phụ không còn hợp lệ.

Các chiến lược có thể gồm:

- Kiểm tra phiên bản aggregate và từ chối cập nhật cũ đã bị thay thế.
- Tạm dừng hoặc giữ các sự kiện kế tiếp của cùng thực thể khi có khoảng trống bắt buộc phải lấp.
- Dựng lại trạng thái từ nguồn sự thật rồi phát một hành động sửa chữa có chủ đích.
- Xử lý bù nếu tác dụng phụ đã xảy ra và nghiệp vụ hỗ trợ bù.

Chọn chiến lược theo ngữ nghĩa nghiệp vụ. Không mặc định replay bản ghi cũ luôn là cách khôi phục đúng.

## 12. Giới hạn tải và ngăn vòng lặp lỗi

Replay hàng triệu bản ghi vào hệ thống vừa phục hồi có thể gây sự cố lần nữa. Cần giới hạn ít nhất số bản ghi mỗi giây, số tác vụ đồng thời và số lượng replay chưa có kết quả.

Có thể dành một phần năng lực cho lưu lượng mới và một phần cho replay. Nếu cùng dùng một downstream, theo dõi độ trễ, lỗi và giới hạn của downstream để điều chỉnh tốc độ. `COUNT` khi đọc Stream chỉ giới hạn batch đọc, không tự giới hạn concurrency của thread pool.

Cần theo dõi chuỗi lỗi:

```text
lỗi gốc -> replay lần 1 -> lỗi lại -> replay lần 2 -> ...
```

Giữ `rootFailureId`, số lần replay tổng cộng và lý do mỗi lần thử. Sau một giới hạn hoặc khi nguyên nhân chưa thay đổi, chuyển sang can thiệp thay vì tự đẩy đi đẩy lại vô hạn.

Không tạo một event ID nghiệp vụ mới ở mỗi vòng để vượt dấu chống lặp. Làm vậy có thể khiến cùng tác dụng phụ được thực hiện nhiều lần và làm mất khả năng truy nguyên.

Nếu lỗi có tính diện rộng như toàn bộ downstream mất kết nối, nên giảm hoặc dừng nhận thêm theo khả năng phục hồi và retention đã thiết kế. Đẩy mọi thông điệp vào DLQ ngay lập tức có thể biến một gián đoạn ngắn thành chiến dịch replay khổng lồ.

## 13. Retention, bộ nhớ và mức bền vững của DLQ

DLQ thường có tuổi dữ liệu dài hơn đường xử lý thông thường, vì cần thời gian điều tra và sửa phần mềm. Chính sách giữ phải dựa trên thời gian phản hồi vận hành, yêu cầu replay và dữ liệu mà nghiệp vụ còn cho phép xử lý.

Ước lượng dung lượng payload tối thiểu:

```text
số bản lỗi mỗi giây × thời gian giữ tính bằng giây × kích thước payload trung bình
```

Cần cộng overhead của Stream, metadata, group, chỉ mục vận hành và bản sao. Trong một sự cố diện rộng, tỷ lệ lỗi có thể tăng gấp nhiều lần ngày thường; chỉ tính theo tỷ lệ lỗi trung bình dễ làm thiếu bộ nhớ.

Không đặt TTL ngắn cho khóa DLQ đang giữ vụ việc chưa giải quyết. Khi khóa hết hạn, cả dữ liệu và các group liên quan đều mất. `MAXLEN` cũng có thể trim các bản ghi chưa được xử lý xong. Cần tránh dùng độ dài tối đa như cam kết rằng dữ liệu chưa giải quyết luôn được giữ.

Nếu DLQ chỉ nằm trong Redis, mức bền vững của nó phụ thuộc persistence, replication, failover và chính sách bộ nhớ của Redis. Ghi được vào DLQ không tự đồng nghĩa đã lưu trên một kho bất biến lâu dài. Với yêu cầu lưu lịch sử cao hơn, có thể cần sao lưu hoặc lưu bằng chứng lỗi ở một nguồn bền vững khác.

Streams dùng làm công việc quan trọng cũng cần tránh eviction ngoài ý muốn khi dùng chung Redis với cache. Nếu chọn `noeviction`, phải xử lý lỗi ghi do hết bộ nhớ: chuyển DLQ thất bại không được kéo theo xác nhận nguồn.

Bản ghi đã giải quyết có thể được dọn hoặc chuyển kho lưu trữ theo chính sách. Đừng xóa ngay mọi dấu vết sau replay vì kết quả bị báo sai, khiếu nại hoặc nhu cầu đối soát có thể xuất hiện muộn hơn.

## 14. Quan sát cả đầu vào lỗi và kết quả sửa

Các chỉ số vận hành nên gồm:

| Chỉ số | Điều cần biết |
|---|---|
| Tốc độ phát sinh lỗi theo handler và mã lỗi | Có lỗi mới hoặc sự cố diện rộng không |
| Số vụ việc chưa giải quyết và tuổi lớn nhất | Trách nhiệm có bị bỏ quên không |
| Tỷ lệ ghi DLQ thất bại | Đường chuyển giao lỗi có đang hỏng không |
| Bản ghi trùng theo failure ID | Retry chuyển lỗi hoặc thiếu chống lặp có tăng không |
| Số replay đang chờ, đang chạy và chưa rõ kết quả | Năng lực thực thi có theo kịp điều phối không |
| Tỷ lệ thành công sau replay | Bản sửa có giải quyết nguyên nhân không |
| Tỷ lệ thất bại lại theo root failure | Có vòng lặp hoặc phân loại sai không |
| Độ trễ và lỗi của lưu lượng mới | Replay có ảnh hưởng dịch vụ chính không |
| Payload thiếu hoặc tham chiếu hết hạn | Dữ liệu cần phục hồi còn dùng được không |

Độ dài Stream DLQ không luôn là số vụ việc đang mở. Một Stream có thể chứa bản ghi trùng, lịch sử đã xử lý hoặc nhiều lần thất bại của cùng một vụ việc. Trạng thái điều tra bền vững mới trả lời được còn bao nhiêu trách nhiệm chưa hoàn tất.

Một vụ việc nên tìm được theo event ID, failure ID, replay operation ID và ID nghiệp vụ. Quan hệ giữa chúng giúp phân biệt lỗi lặp của một thông điệp với nhiều sự kiện độc lập cùng mắc lỗi.

Quyền phát lại cần tương ứng với tác dụng phụ có thể xảy ra. Công cụ vận hành nên ghi ai yêu cầu, phạm vi, lý do, bản consumer xử lý và kết quả. Với thao tác có ảnh hưởng lớn, quy trình kiểm soát phải là yêu cầu nghiệp vụ được định nghĩa sẵn thay vì một lệnh tùy ý sửa payload rồi phát lại.

## 15. Các tình huống kiểm tra quy trình DLQ

Có thể dùng những tình huống sau để kiểm chứng thiết kế trước vận hành:

1. Ghi DLQ thành công rồi dừng tiến trình trước `XACK`: hệ thống nhận ra bản lỗi logic trùng và không làm mất trách nhiệm.
2. Làm mất phản hồi ghi DLQ: bản gốc không bị xác nhận chỉ vì publisher đã gửi yêu cầu.
3. Cho khóa DLQ sai kiểu dữ liệu hoặc từ chối ghi: lỗi được quan sát, nguồn còn đường phục hồi.
4. Hai operator gửi lại cùng replay operation ID: không tạo hai yêu cầu logic ngoài ý muốn.
5. Replay một sự kiện đã commit trước đó: idempotency của handler ngăn lặp tác dụng phụ.
6. Replay một sự kiện cũ sau trạng thái mới: quy tắc phiên bản hoặc đối soát cho kết quả nghiệp vụ đúng.
7. Phát lại vào Stream nguồn có nhiều group: mọi bên bị ảnh hưởng đều xử lý lặp đúng theo hợp đồng.
8. Payload tham chiếu đã hết hạn: hệ thống báo thiếu dữ liệu, không đánh dấu thành công giả.
9. Replay tiếp tục gặp cùng lỗi: root failure và giới hạn vòng lặp ngăn chạy vô hạn.
10. Downstream bắt đầu chậm khi tăng tốc replay: bộ điều phối giảm tải trước khi ảnh hưởng nghiêm trọng tới lưu lượng mới.

Một DLQ có ích là một đường xử lý có chủ sở hữu, dữ liệu đủ để phục hồi, chuyển giao không bỏ sót và kết quả replay có thể kiểm chứng. Khi các phần đó được thiết kế cùng Redis Streams, idempotency và chính sách giữ dữ liệu, thông điệp lỗi trở thành công việc được quản lý thay vì một kho dữ liệu bị quên.