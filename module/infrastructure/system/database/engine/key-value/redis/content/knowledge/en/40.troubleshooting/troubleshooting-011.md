# Tăng đột biến thông điệp chờ xác nhận trong Streams

Pending Entries List, viết tắt là PEL, theo dõi những bản ghi đã được consumer group giao nhưng chưa được xác nhận. Số pending tăng có thể báo worker chết, downstream chậm hoặc ACK không tới Redis. Nó cũng có thể là hệ quả dự kiến của một thay đổi batch/prefetch, trong khi hệ thống vẫn đang hoàn tất công việc bình thường.

Không nên xử lý bằng cách xác nhận hàng loạt để làm biểu đồ giảm. Cần biết thông điệp đang ở giai đoạn nào, vì sao chưa ACK và dữ liệu nào vẫn còn để phục hồi. Bài học dùng Redis Streams với một dịch vụ Java xử lý hóa đơn, tập trung vào quy trình phân biệt nguyên nhân và khôi phục tiến triển có kiểm chứng.

Các lệnh và hành vi minh họa lấy Redis 7.2 làm mốc. Client Java, framework consumer và cơ chế batching/ack cần được kiểm tra theo cấu hình thực tế.

## 1. Pending có nghĩa gì và không có nghĩa gì?

Giả sử:

```text
Stream: msg:{prod|commerce|orders|p07}:stream
Group: invoice-v1
Consumer: invoice-pod-a-worker-1
```

Consumer đọc thông điệp mới:

```redis
XREADGROUP GROUP invoice-v1 invoice-pod-a-worker-1 COUNT 20 BLOCK 2000 STREAMS msg:{prod|commerce|orders|p07}:stream >
```

Khi được giao theo cơ chế có theo dõi, bản ghi vào PEL của group và thuộc consumer nhận nó. Sau khi trách nhiệm nghiệp vụ hoàn tất:

```redis
XACK msg:{prod|commerce|orders|p07}:stream invoice-v1 1795900000000-0
```

ID trên chỉ minh họa hình dạng; ứng dụng phải dùng message ID thật nhận từ Stream, không dùng event ID nghiệp vụ thay thế.

Một pending entry có thể là:

- Công việc đang xử lý bình thường.
- Công việc chờ trong hàng đợi bộ nhớ của ứng dụng.
- Công việc bị bỏ lại sau khi consumer chết.
- Nghiệp vụ đã commit nhưng ACK chưa gửi hoặc gửi thất bại.
- Thông điệp lỗi đang retry hoặc chờ chuyển sang DLQ.

PEL không phải số thông điệp chưa được group đọc. Nó cũng không chứng minh payload gốc vẫn được giữ mãi trong Stream.

## 2. Xác minh đột biến có thật và đúng phạm vi

Trước hết xác định:

| Câu hỏi | Vì sao quan trọng |
|---|---|
| Một group hay nhiều group tăng? | Mỗi group có PEL riêng cho cùng một Stream |
| Một phân vùng hay toàn bộ topic? | Có thể là một key/tenant nóng hoặc một worker bị lỗi |
| Một consumer hay tất cả consumer? | Giúp phân biệt chết tiến trình với downstream diện rộng |
| Số liệu thật trong Redis có tăng không? | Dashboard có thể cộng trùng exporter hoặc đổi label sau rollout |
| Tuổi công việc có tăng không? | Pending cao nhưng quay vòng nhanh khác với mục bị bỏ quên lâu |

Không cộng pending của các group độc lập rồi hiểu đó là số event duy nhất chưa xử lý. Một event có thể đang pending ở nhiều pipeline với trách nhiệm khác nhau.

Cũng không dùng `XLEN` như số pending. Stream length gồm cả bản ghi đã xử lý và chưa được giao, theo phần lịch sử còn giữ.

## 3. Đọc trạng thái group, consumer và pending

Các lệnh đầu tiên:

```redis
XINFO GROUPS msg:{prod|commerce|orders|p07}:stream
XINFO CONSUMERS msg:{prod|commerce|orders|p07}:stream invoice-v1
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1
```

Xem một mẫu chi tiết:

```redis
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1 - + 20
```

Xem pending vượt ngưỡng idle minh họa:

```redis
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1 IDLE 60000 - + 20
```

Hoặc khoanh consumer:

```redis
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1 - + 20 invoice-pod-a-worker-1
```

Dữ liệu cần đọc gồm tổng số pending, owner, idle, số lần giao và tiến độ group. Không dump hàng triệu mục trong một lần điều tra ban đầu; lấy mẫu có giới hạn theo phạm vi rồi mở rộng khi cần.

Group lag, khi tính được, cho biết phần chưa giao theo cơ chế Redis theo dõi. Giá trị không xác định không được coi là bằng không. Pending và lag chưa giao cần được quan sát cùng nhau.

## 4. Đọc idle và số lần giao đúng nghĩa

Idle của pending liên quan tới lần giao/claim tương ứng, không phải thời điểm event nghiệp vụ đầu tiên phát sinh và cũng không phải heartbeat của pod.

Một thông điệp cũ vừa được claim có thể có idle thấp. Một pod vẫn heartbeat bình thường không tự đặt lại idle cho từng entry mà nó đang giữ.

Danh sách pending sắp theo message ID không phải danh sách sắp theo idle. ID nhỏ nhất trong summary không tự là entry idle lâu nhất. Muốn đo tuổi công việc đầu cuối, cần timestamp nghiệp vụ hoặc metadata xử lý phù hợp.

Số lần delivery cũng không luôn bằng số lần ứng dụng gọi downstream. Đọc lại, claim và retry nội bộ có cách tác động khác nhau. Nếu cần đếm attempt nghiệp vụ chính xác, phải định nghĩa và đo ở ứng dụng.

Không dùng XAUTOCLAIM như một lệnh chỉ để quan sát. Claim thay đổi owner và trạng thái theo dõi; dùng XPENDING/XINFO cho chẩn đoán ban đầu.

## 5. Mô hình tốc độ giúp phân biệt tăng tạm thời với mất tiến triển

Một mô hình gần đúng cho PEL của group:

```text
mức thay đổi pending
    ≈ số entry mới được giao
       - số entry được ACK thành công
       - số entry bị loại theo các cơ chế khác
```

Claim một pending đã có không tự tạo thêm một event mới trong PEL toàn group; nó chuyển quyền sở hữu. Nhưng claim quá nhiều có thể làm giảm năng lực hoàn tất hữu ích, từ đó góp phần khiến backlog tăng.

Các cơ chế loại khác có thể làm pending giảm mà nghiệp vụ chưa thành công, chẳng hạn dọn trạng thái hoặc cleanup những mục không còn payload theo phiên bản. Vì vậy, pending giảm phải được nối với kết quả nghiệp vụ, không chỉ được coi là tín hiệu tốt.

Trong trạng thái ổn định, một ước lượng hữu ích là:

```text
pending trung bình
    ≈ tốc độ giao mới × thời gian từ giao tới ACK trung bình
```

Ví dụ 4.000 thông điệp/giây với thời gian từ giao tới ACK trung bình 0,2 giây cho mức pending trung bình khoảng 800. Một con số 800 không tự là sự cố. Cần so với baseline, độ trễ đuôi và tuổi công việc.

## 6. Ma trận khoanh nguyên nhân

| Quan sát | Giả thuyết cần kiểm tra |
|---|---|
| Giao mới tăng, commit giảm, pending tăng | Worker/downstream không theo kịp |
| Commit vẫn cao, ACK giảm hoặc lỗi tăng | Đường xác nhận hoặc batching ACK có vấn đề |
| Một consumer giữ phần lớn pending và không còn tiến trình | Công việc bị bỏ lại, thiếu recovery |
| Pending tăng ngay sau tăng COUNT/prefetch | Hàng đợi cục bộ nhận quá nhiều |
| Delivery/claim tăng nhưng hoàn tất thấp | Claim/retry storm hoặc thông điệp lỗi |
| Lag chưa giao tăng nhưng pending thấp | Thiếu reader hoặc đường đọc lỗi |
| Redis count ổn nhưng dashboard tăng | Sai cách tổng hợp hoặc label/exporter |
| Pending giảm nhưng lỗi thiếu payload tăng | Retention/cleanup làm mất khả năng xử lý |

Các hàng là hướng kiểm tra, không phải kết luận chỉ dựa trên một metric. Cần nối với log, trace và trạng thái thật của worker.

## 7. Nguyên nhân thứ nhất: nhận nhiều hơn năng lực xử lý

`COUNT` giới hạn batch đọc, không giới hạn số tác vụ chạy đồng thời. Nếu reader tiếp tục đọc trong khi executor đã đầy, phần chưa chạy vẫn đã vào PEL.

Ví dụ tám reader, mỗi lần có thể nhận tới 500 entry, có thể đưa hàng nghìn mục vào ứng dụng chỉ trong một đợt. Nếu executor chỉ chạy 64 tác vụ và downstream chậm, phần còn lại chờ trong bộ nhớ với đồng hồ pending vẫn tăng.

Cần đo:

- Số tác vụ đang chạy và chờ.
- Thời gian từ nhận tới bắt đầu handler.
- Thời gian xử lý và commit.
- Số rejected task hoặc lỗi enqueue.
- Batch/prefetch và số vòng đọc đang hoạt động.

Giải pháp có thể là giới hạn in-flight, tạm ngừng nhận thêm, giảm batch hoặc phân bổ reader theo năng lực. Tăng thread không tự tăng connection pool database, quota API hoặc năng lực Redis.

Nếu sau thay đổi pending tăng nhưng vẫn quay vòng trong SLO và không tăng bộ nhớ vô hạn, đó có thể là trạng thái prefetch mới cần đánh giá. Nếu pending và thời gian chờ tiếp tục tăng, hệ thống đang tích lũy công việc ngoài năng lực bền vững.

## 8. Nguyên nhân thứ hai: xử lý nghiệp vụ chậm hoặc lỗi

Những nguồn thường gặp:

- Database chậm hoặc connection pool database cạn.
- API bên ngoài timeout/rate limit.
- Một loại payload gây xử lý CPU lâu.
- Retry nội bộ không giới hạn.
- Khóa ứng dụng hoặc thứ tự theo thực thể làm một tập công việc phải chờ.
- JVM pause, hết thread hoặc thiếu bộ nhớ.

Cần phân biệt thời gian handler với thời gian chờ trước handler. Một worker không dùng CPU nhiều có thể đang chờ downstream, không phải thiếu thread tính toán.

Nếu một phần dữ liệu lỗi có tính xác định, retry cùng payload ngay lập tức không tạo tiến triển. Cần chính sách lỗi, backoff và chuyển DLQ bền vững theo điều kiện đã định, rồi mới xác nhận nguồn.

Không xác nhận lỗi nghiệp vụ chỉ để giảm pending. Khi nguồn được ACK, group có thể không còn đường giao lại tự động cho công việc chưa hoàn tất.

## 9. Nguyên nhân thứ ba: đã commit nhưng ACK không hoàn tất

Đây là trường hợp cần metric riêng. Nghiệp vụ có thể đã thành công nhưng PEL vẫn giữ entry vì:

- Future ACK được tạo nhưng caller không theo dõi kết quả.
- Publisher reactive cho ACK không được nối vào chuỗi thực thi.
- Batch ACK chỉ flush theo ngưỡng không bao giờ đạt hoặc bị bỏ khi shutdown.
- ACK nằm trong executor đầy.
- Connection ACK bị chặn hoặc pool không còn tài nguyên.
- Key, group hoặc message ID truyền sai.
- Lỗi mạng, quyền hoặc topology làm ACK không có phản hồi rõ.

Một chuỗi Java dạng khái niệm:

```java
CompletionStage<Void> handle(StreamMessage message) {
    return business.processIdempotentlyAndCommit(message)
            .thenCompose(ignored -> redis.ack(
                    message.streamKey(),
                    "invoice-v1",
                    message.messageId()))
            .thenAccept(removed -> metrics.recordAckResult(removed));
}
```

Các API là abstraction của ứng dụng. Publisher/future trả về phải được tầng điều phối sở hữu và quan sát; không bỏ qua nó rồi coi toàn bộ workflow đã hoàn tất.

Nếu xử lý lỗi, bước ACK không được tự chạy như một `finally`. Nếu commit thành công nhưng ACK lỗi, giữ khả năng phục hồi và dựa vào idempotency khi nhận lại.

## 10. Kiểm tra ACK đúng đích và đọc kết quả

`XACK` dùng message ID của Redis Stream, không dùng `eventId` trong payload. Nó phải hướng tới đúng Stream và group đã giao bản ghi.

Các câu hỏi cần kiểm tra:

1. Serializer key có tạo đúng byte key không?
2. Tên group có bị đổi theo pod hoặc phiên bản ngoài ý định không?
3. Message ID có bị chuyển đổi, cắt hoặc nhầm với ID nghiệp vụ không?
4. ACK batch chỉ chứa những mục đã commit hay chứa cả batch đọc?
5. Client có đọc kết quả và báo lỗi không?

Giá trị trả về là số pending entry được loại. `0` có thể do đã ACK trước đó hoặc ID/group/key không khớp trong tình huống cụ thể; nó không chứng minh nghiệp vụ đã thành công. Cần đối chiếu với trạng thái xử lý và các attempt khác.

ACK không phụ thuộc vào việc caller hiện còn là owner ban đầu theo một lease độc quyền ở tầng ứng dụng. Một worker cũ có thể vẫn chạy sau claim. Không dùng thay owner trong Redis như cơ chế hủy tác vụ cũ hoặc ngăn mọi cạnh tranh tác dụng phụ.

## 11. Lệnh blocking có thể giữ đường ACK

Một reader có thể liên tục gọi `XREADGROUP BLOCK` trên connection, còn tác vụ khác muốn gửi XACK qua cùng đường đó. Nếu không có cơ chế cô lập phù hợp, ACK có thể phải chờ sau lệnh blocking mới.

Tương tự, một pool dùng chung bị mọi reader giữ lease có thể không còn connection cho ACK. Redis vẫn hoạt động nhưng pending không giảm theo tốc độ commit.

Cần đo thời gian:

```text
commit hoàn tất
    -> ACK được lên lịch
    -> mượn/gửi được lệnh
    -> nhận kết quả ACK
```

Chỉ đo thời gian từ lúc gửi lệnh sẽ bỏ qua một hàng đợi ACK lớn trước đó.

Có thể dành connection/pool cho reader blocking và đường lệnh ngắn phù hợp, giới hạn reader và giữ tài nguyên ACK tới khi các tác vụ đủ điều kiện đã được xử lý khi shutdown.

Nếu worker đọc–xử lý–ACK tuần tự rồi mới đọc tiếp, mô hình tài nguyên có thể khác. Không bắt buộc mọi worker đều cần cùng một số connection; cần xem concurrency và thời điểm lệnh blocking được bắt đầu.

## 12. Nguyên nhân thứ tư: consumer chết nhưng không có recovery

Consumer name không tự mất trạng thái pending khi socket đóng. Pod mới dùng tên khác và chỉ đọc `>` không tự thu hồi pending của pod cũ.

Những dấu hiệu:

- Một consumer cũ giữ nhiều entry idle lâu.
- Không còn instance tương ứng trong nền tảng.
- Consumer mới vẫn xử lý message mới bình thường.
- Không có tốc độ claim hoặc handler phục hồi.

Cần liên hệ consumer name với instance/worker và thời điểm rollout. Tên nên giúp phân biệt các tiến trình đang chạy; nhiều tiến trình cùng dùng một tên có thể làm owner và số liệu khó hiểu.

Không xóa consumer đang có pending để làm bảng thống kê sạch. Việc xóa trạng thái có thể làm mất đường phục hồi thông thường của những entry đó. Hãy xử lý hoặc chuyển quyền pending trước, rồi mới dọn consumer không còn cần.

## 13. Khôi phục pending bằng XAUTOCLAIM có giới hạn

Ví dụ lệnh:

```redis
XAUTOCLAIM msg:{prod|commerce|orders|p07}:stream invoice-v1 invoice-pod-b-worker-1 60000 0-0 COUNT 20
```

Nó tìm entry idle đủ ngưỡng và chuyển quyền sang consumer phục hồi. Mốc 60 giây chỉ minh họa; chọn ngưỡng theo thời gian xử lý hợp lệ, độ trễ đuôi, pause JVM, timeout downstream và thời gian khôi phục mong muốn.

Vòng phục hồi cần:

1. Dùng cursor trả về để tiếp tục lượt quét.
2. Không coi batch rỗng là kết thúc nếu cursor còn chỉ vị trí tiếp theo.
3. Giới hạn số claim, số tác vụ đồng thời và thời gian mỗi lượt.
4. Chạy cùng handler idempotent như đường thông điệp mới.
5. ACK sau commit hoặc xác định đã hoàn tất.
6. Ghi nhận entry thiếu payload và các lỗi không thể hoàn tất.

Trong Redis 7.2, quá trình auto-claim có thể nhận diện và dọn những PEL entry mà payload nguồn không còn, với thông tin tương ứng trong kết quả. Cần xử lý cấu trúc reply đúng phiên bản và client, không biến việc dọn dấu pending thành thành công nghiệp vụ.

Claim không dừng worker cũ. Nếu worker chỉ bị chậm hoặc tạm ngắt mạng, hai bên có thể cùng thực hiện. Idempotency, unique constraint hoặc cơ chế kiểm soát phiên bản ở hệ thống đích vẫn cần thiết.

## 14. Claim quá sớm có thể tạo retry storm

Một ngưỡng idle quá thấp so với thời gian xử lý bình thường có thể tạo chuỗi:

```text
A nhận message và xử lý lâu
B claim vì idle vượt ngưỡng
A vẫn chạy
C lại claim sau một khoảng ngắn
nhiều attempt cạnh tranh, downstream thêm tải
```

PEL toàn group không nhất thiết tăng chỉ do chuyển owner, nhưng năng lực hữu ích giảm và thông điệp mới tiếp tục tích lũy.

Cần xem tỷ lệ claim, delivery count, phát hiện duplicate và số commit thực. Không đếm mọi lần chạy handler là một công việc đã hoàn tất.

Backoff của retry và ngưỡng claim là hai chính sách khác nhau. Streams không tự có lịch ẩn thông điệp đến một thời điểm tương lai giống mọi loại broker khác. Nếu cần scheduler retry, phải thiết kế nơi giữ trách nhiệm, chuyển giao và phục hồi tương ứng.

## 15. Idempotency giúp phân biệt công việc chưa làm với ACK bị mất

Một message nhận lại có thể chưa được xử lý hoặc đã commit trước khi tiến trình chết. Redis không biết transaction cơ sở dữ liệu bên ngoài đã hoàn tất ra sao.

Một mẫu thường dùng:

```text
BEGIN DATABASE TRANSACTION
    ghi (handlerName, eventId) vào bảng có unique constraint nếu chưa có
    nếu vừa ghi mới: áp dụng thay đổi nghiệp vụ
COMMIT
XACK đúng Stream, group và message ID
```

Dấu xử lý và thay đổi nghiệp vụ cần nằm trong cùng transaction thích hợp. Đặt một khóa Redis “done” trước commit database có thể bỏ sót công việc; đặt sau commit có thể để lại khoảng lặp.

Nếu tác dụng phụ là API bên ngoài, cần idempotency key hoặc đối soát trạng thái chưa rõ theo hợp đồng API. Timeout không chứng minh tác dụng phụ chưa xảy ra.

Khi đã có bằng chứng bền vững một tập event hoàn tất, có thể thiết kế đường hoàn tất ACK tương ứng. Không suy ra mọi pending của consumer đó đều đã commit chỉ vì một số mẫu kiểm tra có kết quả.

## 16. Retention có thể làm phục hồi không còn đủ dữ liệu

Stream trim, XDEL, TTL hoặc eviction có thể làm payload biến mất trước khi pending được xử lý. PEL không tự giữ một bản sao payload độc lập vô thời hạn.

Có thể kiểm tra một ID cụ thể:

```redis
XRANGE msg:{prod|commerce|orders|p07}:stream 1795900000000-0 1795900000000-0 COUNT 1
```

Nếu bản ghi không còn, cần tìm nguồn phục hồi như outbox, event store hoặc dữ liệu nghiệp vụ theo quy trình. Không ACK rồi báo thành công giả cho một tác vụ chưa có nội dung để thực hiện.

Retention cần bao phủ thời gian ngừng, tuổi backlog, thời gian bắt kịp và replay đã cam kết. Tăng trim để giảm độ dài Stream có thể làm sự cố pending khó phục hồi hơn.

Đồng thời phải bảo vệ các group khác. Một group xử lý xong và ACK không cho phép xóa bản ghi ngay nếu group khác còn cần. Chính sách dọn lịch sử phải hiểu cả phần chưa giao lẫn phần pending cần giữ.

## 17. Hạ tải và phục hồi mà không bỏ quên việc mới

Sau khi sửa nguyên nhân, cần đủ năng lực dư để giảm backlog. Một ước lượng cho phần thực sự còn cần xử lý:

```text
thời gian bắt kịp
    ≈ công việc còn lại / (năng lực hoàn tất - tốc độ đầu vào)
```

Ví dụ 120.000 công việc, đầu vào 600/giây và năng lực hoàn tất bền vững 900/giây cho mức dư 300/giây, ước lượng khoảng 400 giây nếu các giả định giữ được.

Không áp dụng máy móc số pending vào công thức nếu nhiều mục đã commit và chỉ chờ ACK. Khi đó cần đo năng lực đường xác nhận và đối soát, không chạy lại mọi tác dụng phụ như công việc hoàn toàn mới.

Có thể phân bổ ngân sách cho recovery và thông điệp mới. Nếu yêu cầu thứ tự theo phân vùng/thực thể, phải có chính sách xử lý phần cũ trước hoặc kiểm tra version; nhiều consumer trong cùng group không tự bảo đảm thứ tự hoàn tất.

Trong lúc giảm tốc độ nhận, lag chưa giao có thể tăng. Cần giữ trong cửa sổ retention và không đổi một hàng đợi bộ nhớ mất kiểm soát thành mất dữ liệu do trim mà không quan sát.

## 18. Shutdown và rollout cần giữ đường xác nhận

Một trình tự phù hợp:

1. Ngừng nhận công việc mới.
2. Dừng hoặc đánh thức reader blocking theo cơ chế client.
3. Chờ tác vụ đang chạy trong deadline shutdown.
4. Gửi/flush ACK cho những tác vụ đã đủ điều kiện.
5. Giữ phần chưa hoàn tất cho recovery theo policy.
6. Đóng tài nguyên ACK và client sau cùng theo quyền sở hữu.

Nếu đóng connection factory trước khi các task commit xong, batch ACK cuối có thể mất. Nếu xác nhận toàn bộ trước khi thoát, công việc chưa hoàn tất có thể bị bỏ sót.

Một rollout có pending tăng ngắn hạn rồi giảm theo tiến trình có thể là dự kiến. Pending của nhiều thế hệ consumer cũ cứ tích lũy qua mỗi rollout là dấu hiệu cơ chế drain/recovery chưa đầy đủ.

## 19. Những cách làm biểu đồ đẹp nhưng phá trách nhiệm dữ liệu

| Thao tác | Nguy cơ |
|---|---|
| XACK toàn bộ ID chưa đối soát | Bỏ đường giao lại của công việc chưa hoàn tất |
| Dùng NOACK để hết pending | Bỏ cơ chế theo dõi và phục hồi tương ứng |
| Xóa rồi tạo lại group | Mất tiến độ và trạng thái pending hiện tại |
| Tạo group lại ở `$` sau lỗi | Có thể bỏ qua lịch sử cần xử lý |
| Xóa consumer còn giữ pending | Làm mất đường xử lý/claim thông thường |
| Trim mạnh hoặc đặt TTL ngắn cho Stream | Mất payload và trạng thái cần phục hồi |
| Giảm min-idle tùy tiện | Tạo nhiều attempt chồng lấn và tải lặp |

Mỗi hành động thay đổi trạng thái cần xuất phát từ kết quả nghiệp vụ hoặc chính sách chuyển giao đã xác định, không chỉ từ mong muốn số pending bằng không.

## 20. Bằng chứng xác nhận sự cố đã được giải quyết

Cần thấy:

- Tốc độ commit và ACK tạo tiến triển hữu ích.
- Pending và tuổi công việc giảm hoặc trở lại baseline hợp lệ.
- Lag chưa giao không tăng ngoài năng lực/retention đã cam kết.
- Worker cũ được phục hồi pending trước khi dọn.
- Duplicate được xử lý an toàn, claim không lặp nóng.
- Lỗi ACK, payload thiếu và DLQ được quan sát riêng.
- Bộ nhớ ứng dụng và hàng đợi executor không tiếp tục tăng.
- Rollout hoặc một lần worker chết thử trong môi trường riêng không tái tạo cùng tồn đọng vô hạn.

Log/trace nên nối được event ID, Stream, message ID, group, consumer và kết quả commit/ACK. Metric dùng label có giới hạn như topic, group và phân vùng, tránh một chuỗi thời gian cho từng message.

Pending tăng đột biến là tín hiệu cần theo dõi dòng trách nhiệm từ lúc giao đến khi xác nhận. Khi phân biệt prefetch, xử lý, ACK và recovery, nhóm vận hành có thể giảm tồn đọng bằng tiến triển nghiệp vụ thật thay vì xóa mất dấu công việc đang chờ.