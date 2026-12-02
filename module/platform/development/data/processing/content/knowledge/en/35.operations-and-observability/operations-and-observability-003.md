# Đo độ trễ dữ liệu từ thời điểm phát sinh tới kết quả

## 1. Bài toán vận hành: dữ liệu đúng nhưng đến muộn

Trong **DATA_PROCESSING**, một pipeline có thể đọc dữ liệu từ ứng dụng, cơ sở dữ liệu, file hoặc message broker; chuẩn hóa, lọc, biến đổi, join, gom nhóm rồi tổng hợp bằng Java Collections, Stream API hoặc hệ thống batch, streaming và xử lý phân tán. Kết quả cuối có thể đúng về giá trị nhưng vẫn **không còn kịp thời** đối với người dùng hoặc dịch vụ downstream.

Ví dụ, đơn hàng phát sinh lúc 10:00 nhưng báo cáo doanh thu chỉ nhìn thấy lúc 10:06. Bước `map` và `filter` có thể chỉ mất vài mili-giây; phần lớn thời gian thực tế nằm ở lịch chạy, broker queue, chờ cửa sổ đóng, checkpoint, ghi kho dữ liệu hoặc cập nhật chỉ mục. Chỉ đo thời gian chạy hàm xử lý sẽ không phát hiện vấn đề này.

Chủ đề của chương **Quan sát và vận hành** là đo và duy trì **độ trễ dữ liệu từ thời điểm phát sinh tới kết quả có thể sử dụng**. Sau bài học, người học có thể:

- Định nghĩa chính xác mốc phát sinh, tiếp nhận, xử lý, commit và kết quả khả dụng.
- Tính độ trễ toàn luồng cùng các phần cấu thành, không nhầm với thời gian chạy một công đoạn.
- Đo **data freshness**, phát hiện nguồn im lặng, backlog và dữ liệu chưa có đầu ra.
- Thu thập metric, log, trace với giới hạn cardinality và nhận diện vấn đề lệch đồng hồ.
- Thiết kế ngưỡng cảnh báo, truy nguyên sự cố, xác minh phục hồi cho batch, streaming và pipeline phân tán.
- Kiểm tra rằng phép đo không bỏ sót dữ liệu bị lọc, retry, late event, backfill hoặc lỗi sink.

## 2. Vẽ dòng thời gian và đặt tên cho từng mốc

Trước khi gắn instrumentation, cần có sơ đồ các mốc mà nhóm phát triển và nhóm vận hành cùng hiểu:

```mermaid
flowchart LR
    A["t0: sự kiện phát sinh"] --> B["t1: nguồn phát / publish"]
    B --> C["t2: pipeline tiếp nhận"]
    C --> D["t3: xử lý hoàn tất"]
    D --> E["t4: sink xác nhận commit"]
    E --> F["t5: kết quả đọc được"]
```

| Mốc | Tên gợi ý | Ý nghĩa | Ai thường tạo timestamp? |
| --- | --- | --- | --- |
| `t0` | `occurredAt` / event time | Thời điểm sự kiện xảy ra theo hợp đồng nghiệp vụ | Hệ thống nguồn hoặc thiết bị phát sự kiện |
| `t1` | `publishedAt` | Bản ghi được phát hoặc được xác nhận vào nguồn phân phối | Producer/CDC connector/broker tùy định nghĩa |
| `t2` | `ingestedAt` | Pipeline nhận được bản ghi để bắt đầu xử lý | Consumer/source operator |
| `t3` | `processedAt` | Hoàn thành bước biến đổi, join, tổng hợp thuộc phạm vi đo | Worker |
| `t4` | `committedAt` | Sink xác nhận kết quả được ghi bền vững theo hợp đồng | Database/transaction/sink writer |
| `t5` | `visibleAt` | Truy vấn/downstream có thể quan sát kết quả mới | Cơ chế xác minh visibility hoặc downstream |

Không phải mọi pipeline đều có đủ sáu mốc. Hãy mô tả **mốc nào có thật, mốc nào được suy ra**, và trường hợp nào kết quả chỉ khả dụng sau refresh index, materialized view, batch publish hoặc checkpoint. Nếu API ghi thành công nhưng dữ liệu phải đợi thêm 20 giây mới xuất hiện trong báo cáo, `committedAt` và `visibleAt` khác nhau đáng kể.

Tất cả công thức dưới đây chỉ có ý nghĩa khi hai mốc nằm trên cùng đường nhân quả và cơ chế timestamp đủ tin cậy:

```text
Source-to-visible latency  = t5 - t0
Publish delay              = t1 - t0
Delivery / ingest delay    = t2 - t1
Internal processing delay  = t3 - t2
Commit delay               = t4 - t3
Visibility delay           = t5 - t4
```

Các khoảng có thể chồng lấp trong pipeline bất đồng bộ hoặc một output được tạo từ nhiều input. Khi đó không được cộng duration các worker riêng lẻ rồi coi là latency đầu-cuối; phải đo trực tiếp mốc bắt đầu và kết thúc của đơn vị nghiệp vụ đang xét.

### Ví dụ đối soát số đo

Giả sử một sự kiện đơn hàng có các mốc UTC như sau:

| Mốc | Timestamp | Hiệu so với mốc trước |
| --- | --- | ---: |
| Phát sinh `t0` | 10:00:00.000 | — |
| Publish `t1` | 10:00:00.090 | 90 ms |
| Ingest `t2` | 10:00:00.160 | 70 ms |
| Xử lý xong `t3` | 10:00:00.260 | 100 ms |
| Sink commit `t4` | 10:00:00.340 | 80 ms |
| Đọc được `t5` | 10:00:00.420 | 80 ms |

Source-to-visible là **420 ms**. Nếu chỉ đo `t3 - t2`, nhóm phát triển báo **100 ms**, bỏ sót 320 ms ở phần phát, chuyển, commit và visibility. Với pipeline tuần tự, tổng các khoảng liên tiếp của **chính sự kiện đó** bằng 420 ms; không được áp dụng phép cộng tương tự cho p95/p99 của từng công đoạn trên nhiều sự kiện khác nhau.

## 3. Sự kiện phát sinh là lúc nào? Chốt hợp đồng với nguồn

Độ trễ source-to-visible phụ thuộc nhiều vào tính đúng của `t0`. Các nguồn có cách định nghĩa “phát sinh” khác nhau:

| Loại nguồn | `t0` có thể là | Điều cần lưu ý |
| --- | --- | --- |
| API giao dịch | Lúc nghiệp vụ được xác nhận hoặc transaction commit | Không lấy thời gian UI mở form hay thời gian worker nhận request nếu không đúng nghiệp vụ |
| CDC từ database | Thời điểm transaction nguồn commit hoặc mốc thay đổi đã quy ước | Timestamp sự kiện CDC, timestamp connector đọc và timestamp broker khác nhau |
| Thiết bị/IoT | Lúc cảm biến đo giá trị | Đồng hồ thiết bị có thể lệch, mất mạng hoặc gửi dữ liệu tồn |
| Kafka/event bus | Thời điểm producer tạo sự kiện theo hợp đồng | Broker timestamp có thể là create time hoặc log append time tùy cấu hình |
| File/batch | Thời điểm nghiệp vụ của từng dòng, hoặc lúc hoàn tất file nếu chỉ biết ở cấp file | Mốc chạy batch thường muộn hơn thời điểm dữ liệu thực tế xuất hiện |
| Backfill | Thời điểm sự kiện lịch sử thực sự diễn ra | Tuổi dữ liệu có thể nhiều ngày, dù job replay chỉ mất vài giây |

Nên giữ riêng tối thiểu **business event time**, **source capture/publish time** và **pipeline ingest time**. Trường `eventTime` không phải một đồng hồ vạn năng: backfill xảy ra hôm nay có thể chứa giao dịch từ năm trước; một nguồn chỉ lưu ngày nghiệp vụ không thể tạo timestamp chính xác đến mili-giây.

Khuyến nghị đặt tên trường có nghĩa rõ ràng, lưu UTC dưới dạng `Instant` khi có thời điểm tuyệt đối và ghi rõ timezone nghiệp vụ khi cần phân nhóm theo ngày. Không lấy `LocalDateTime` không gắn timezone rồi trừ hai giá trị ở các máy khác nhau. Nếu chỉ có event date hoặc timestamp độ phân giải phút, phải ghi rõ độ bất định khi báo cáo latency.

## 4. Ba đại lượng dễ nhầm: độ trễ, tuổi dữ liệu và độ mới kết quả

**Độ trễ theo từng sự kiện (event latency)** trả lời: một sự kiện cụ thể mất bao lâu từ lúc phát sinh đến khi kết quả tương ứng khả dụng?

**Tuổi dữ liệu (data age)** trả lời: tại thời điểm quan sát, dữ liệu đang xem đã cũ bao lâu so với mốc nghiệp vụ gốc?

**Độ mới của kết quả (freshness)** trả lời: kết quả hiện được phục vụ đã bắt kịp nguồn đến thời điểm nào? Một số hệ thống đo bằng watermark, source offset/commit position hoặc timestamp mới nhất có bằng chứng đã xử lý hoàn tất, không nhất thiết bằng timestamp mới nhất xuất hiện trong một record.

| Metric | Công thức minh họa | Diễn giải |
| --- | --- | --- |
| `event_to_visible_seconds` | `visibleAt - occurredAt` | Mất bao lâu để kết quả của sự kiện trở nên khả dụng |
| `ingest_to_commit_seconds` | `committedAt - ingestedAt` | Mất bao lâu trong phần pipeline đo được |
| `data_age_seconds` | `now - occurredAt` của dữ liệu đang được đọc | Tuổi dữ liệu hiện tại; tăng khi xem lại dữ liệu cũ |
| `freshness_lag_seconds` | `now - latest_completely_visible_source_time` | Kết quả còn tụt sau nguồn bao lâu, nếu mốc bao phủ thật sự tin cậy |
| `source_silence_seconds` | `now - last_source_event_seen_at` | Nguồn không phát hoặc không có dữ liệu mới bao lâu |
| `processing_backlog` | Số phần tử/offset còn chờ xử lý | Áp lực tồn đọng, không tự quy đổi thành giây |

**Bẫy quan trọng:** `max(eventTime)` của các record đã nhìn thấy **không bảo đảm** rằng mọi record có `eventTime` nhỏ hơn đều đã được xử lý. Nếu một bản ghi mới đến trước nhiều bản ghi cũ, chỉ lấy max timestamp rồi báo “fresh” có thể đánh lừa vận hành. Mốc `latest_completely_visible_source_time` cần có hợp đồng bao phủ: ví dụ watermark có ý nghĩa xác định, checkpoint/offset tiến độ trên từng partition và bằng chứng sink đã commit.

Một nguồn hoàn toàn không có sự kiện mới cũng có thể khiến `now - last_event_time` tăng mãi, dù pipeline vẫn khỏe. Phải phân biệt **nguồn im lặng bình thường**, **nguồn ngừng gửi bất thường** và **pipeline kẹt** bằng heartbeat, lịch phát dự kiến, thời điểm quan sát từ broker và SLA của từng nguồn. Không có một biểu thức freshness duy nhất đúng cho mọi nguồn.

## 5. Đồng hồ: đo duration trong máy và timestamp qua nhiều máy

Java có hai nhóm đồng hồ sử dụng khác nhau:

- `System.nanoTime()` phù hợp đo **khoảng thời gian** của một đoạn thực thi trong một JVM: `long elapsed = System.nanoTime() - start`. Không diễn giải số nano là timestamp UTC, không trừ giữa hai process khác nhau.
- `Instant.now()` hoặc `Clock.instant()` phù hợp gắn **thời điểm UTC** vào event/log ở ranh giới dịch vụ. Khi trừ timestamp từ các máy khác nhau, độ chính xác phụ thuộc clock synchronization và độ chính xác của từng nguồn.

Ví dụ, producer chạy nhanh hơn sink 2 giây. Một sự kiện thực sự mất 200 ms có thể bị đo thành **âm 1,8 giây** nếu lấy trực tiếp hai wall clock. Không được ép mọi duration âm về 0 rồi xem là hợp lệ: làm như vậy che lỗi đồng bộ đồng hồ hoặc hợp đồng timestamp.

Cần xây dựng chính sách nhận diện:

1. Theo dõi tình trạng đồng bộ clock của host và nguồn phát; ghi sai số/offset khi có công cụ hạ tầng hỗ trợ.
2. Kiểm tra timestamp phát sinh lớn hơn thời điểm nhận một cách bất thường, timestamp không hợp lệ hoặc thứ tự nhân quả bị đảo.
3. Gắn trạng thái `INVALID_TIMESTAMP`/`CLOCK_SKEW_SUSPECTED` và giữ dấu vết để điều tra; tách khỏi histogram latency hợp lệ theo quy ước.
4. Không dùng `eventTime` để thay thế timestamp ingest hoặc dùng timestamp ingest để quyết định thứ tự nghiệp vụ nếu hệ thống có version/sequence đáng tin.
5. Với xử lý qua nhiều worker, dùng trace context liên kết các stage và đo từng duration cục bộ, kết hợp wall clock có kiểm soát tại các mốc biên.

Trong Java, tránh dùng `Duration.between` trên hai `LocalDateTime` thuộc timezone khác nhau. Đối với phép đo event-time kéo dài, thao tác bằng `Instant` và chuyển sang timezone nghiệp vụ khi cần hiển thị hoặc gom theo ngày.

## 6. Gắn correlation giữa input và kết quả

Với pipeline một sự kiện tạo một kết quả, có thể mang `eventId`/`correlationId` qua quá trình xử lý để biết đầu ra nào ứng với đầu vào nào. Với join/aggregate, một kết quả có thể phụ thuộc **nhiều** sự kiện; phải định nghĩa cách biểu diễn mốc nguồn:

- **Một-một:** kết quả của `eventId=E123`; latency tính từ `occurredAt(E123)` đến khi kết quả của E123 nhìn thấy.
- **Một-nhiều:** cùng sự kiện tạo nhiều output; cần chọn lần output đầu, lần cuối, hoặc từng output với correlation tới E123.
- **Nhiều-một:** kết quả tổng hợp phụ thuộc nhiều event; có thể đo từ **eventTime sớm nhất** (tuổi già nhất), từ **eventTime muộn nhất** (mức sẵn sàng cho cửa sổ), hoặc đo thời gian từ lúc cửa sổ đáng ra có thể kết thúc đến lúc công bố kết quả. Mỗi cách trả lời câu hỏi khác nhau.
- **Join theo trạng thái:** kết quả phụ thuộc record bên trái và snapshot từ bên phải; cần lưu version/mốc tính hợp lệ của từng nguồn khi phân tích freshness kết quả.

Ví dụ một window 10:00–10:05 có hàng trăm sự kiện. Một kết quả doanh thu có thể phát lần đầu lúc 10:05:10, rồi được hiệu chỉnh lúc 10:06:00 vì sự kiện đến muộn. Không được tuyên bố “kết quả cuối có latency 10 giây” nếu ở 10:05:10 output vẫn còn có thể thay đổi theo chính sách.

Với pipeline phân tán, trace/span giúp nối các đường đi để tìm chỗ chờ trên **critical path**. Span có thể lồng nhau hoặc chạy song song; không cộng tổng duration của tất cả span để ra độ trễ end-to-end. Bản ghi có thể bị fan-out, join lại hoặc bị filter hợp lệ; khi đó correlation và điểm hoàn tất phải phản ánh đúng semantics của nghiệp vụ.

## 7. Ví dụ Java 17: tính latency theo các mốc đã chuẩn hóa

Ví dụ dưới đây mô phỏng một dữ liệu có event time, publish time, ingest time, sink commit time và thời điểm **đã kiểm chứng đọc được**. Các timestamp phải là mốc đã được ghi nhận từ các thành phần tương ứng; code không tự suy ra visibility chỉ từ việc gửi lệnh ghi.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

public class DataFreshnessExample {

    record VisibilityObservation(
            String eventId,
            Instant occurredAt,
            Instant publishedAt,
            Instant ingestedAt,
            Instant committedAt,
            Instant visibleAt) {

        VisibilityObservation {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("Missing eventId");
            }
            Objects.requireNonNull(occurredAt, "occurredAt");
            Objects.requireNonNull(publishedAt, "publishedAt");
            Objects.requireNonNull(ingestedAt, "ingestedAt");
            Objects.requireNonNull(committedAt, "committedAt");
            Objects.requireNonNull(visibleAt, "visibleAt");
        }
    }

    // Dữ liệu có thể bị trễ, nhưng các mốc ghi nhận của cùng
    // đường đi phải theo thứ tự nếu đồng hồ đủ chính xác.
    static Map<String, Duration> durations(VisibilityObservation o) {
        if (o.publishedAt().isBefore(o.occurredAt())
                || o.ingestedAt().isBefore(o.publishedAt())
                || o.committedAt().isBefore(o.ingestedAt())
                || o.visibleAt().isBefore(o.committedAt())) {
            throw new IllegalArgumentException(
                    "Invalid timestamp order / possible clock skew");
        }

        Map<String, Duration> result = new LinkedHashMap<>();
        result.put("source_to_visible",
                Duration.between(o.occurredAt(), o.visibleAt()));
        result.put("publish_delay",
                Duration.between(o.occurredAt(), o.publishedAt()));
        result.put("delivery_delay",
                Duration.between(o.publishedAt(), o.ingestedAt()));
        result.put("ingest_to_commit",
                Duration.between(o.ingestedAt(), o.committedAt()));
        result.put("commit_to_visible",
                Duration.between(o.committedAt(), o.visibleAt()));
        return Map.copyOf(result);
    }

    public static void main(String[] args) {
        Instant origin = Instant.parse("2026-01-10T10:00:00Z");
        VisibilityObservation sample = new VisibilityObservation(
                "event-42",
                origin,
                origin.plusMillis(90),
                origin.plusMillis(160),
                origin.plusMillis(340),
                origin.plusMillis(420));

        durations(sample).forEach((name, value) ->
                System.out.printf("%s = %d ms%n",
                        name, value.toMillis()));
    }
}
```

Kết quả có thể xuất theo thứ tự bất kỳ vì `Map.copyOf` không cam kết thứ tự duyệt:

```text
source_to_visible = 420 ms
publish_delay = 90 ms
delivery_delay = 70 ms
ingest_to_commit = 180 ms
commit_to_visible = 80 ms
```

Code dùng API Java 17 trở xuống và ném lỗi nếu các mốc không thỏa thứ tự đã chọn. Trong production, một số bản ghi được **backfill** hợp lệ, hoặc nguồn có clock skew, nên không nhất thiết ném lỗi toàn batch: hãy phân loại input, cách ly metric bất thường, ghi số lượng và điều tra. Điều kiện kiểm tra ở đây là một **hợp đồng minh họa**, không bao gồm tất cả khả năng timing của pipeline không đồng bộ.

Đo thời gian riêng cho `normalize`, `filter`, `join` hoặc `aggregate` bằng `System.nanoTime()` quanh công việc thật sự thực thi (bao gồm terminal operation của Stream API). Những thời gian đó giúp tìm bottleneck **bên trong** pipeline, còn `source_to_visible` đánh giá mức độ kịp thời của kết quả đối với bên sử dụng.

## 8. Bắt đúng lúc “kết quả khả dụng”

Thành công của một lời gọi ghi chưa chắc là kết quả đã phục vụ được. Một số tình huống:

| Sink | Mốc commit/ack | Cần xác minh nếu SLA nói “đọc được” |
| --- | --- | --- |
| Database giao dịch | Transaction commit thành công | Query đúng isolation/replica; replication lag có thể còn |
| Search index | API nhận thao tác cập nhật | Refresh index hoàn tất và search thực sự thấy document/version |
| Object storage/file | Upload/rename/manifest hoàn tất theo giao thức | Người tiêu thụ nhìn thấy object/manifest hợp lệ và đủ dữ liệu |
| Broker output topic | Producer nhận xác nhận theo cơ chế cấu hình | Consumer đích đã đọc và áp dụng bản ghi nếu SLA bao gồm downstream |
| Materialized view | Job đã ghi state hoặc checkpoint | View/endpoint công bố snapshot tương ứng với version hoặc watermark cần đo |
| Báo cáo batch | File báo cáo được tạo | Manifest/catalog/pointer được công bố và người đọc chọn bản mới |

Chọn một **điểm hoàn tất có thể quan sát**. Nếu hệ thống có nhiều replica, yêu cầu “đọc được trên replica bất kỳ” khác với “đọc được trên leader”. Nếu chỉ đo tới commit vì không có cách thăm dò visibility, hãy đặt tên là `source_to_commit` và công bố giới hạn; không gắn nhãn `source_to_visible` khi chưa đo thực sự.

Không nhất thiết poll mỗi bản ghi cho tới khi thấy kết quả: chi phí thăm dò có thể làm hệ thống chậm. Có thể dùng sampling, synthetic canary với dữ liệu không nhạy cảm, change notification hoặc ack của downstream. Khi visibility được đo bằng poll mỗi 500 ms, độ phân giải quan sát cũng chỉ ở mức liên quan tới chu kỳ đó; cần ghi sai số và giới hạn.

## 9. Batch: freshness phải tính cả thời gian chờ lịch chạy

Với batch, có thể ghi mốc ở **cấp file/job** và **cấp bản ghi**, nhưng hai loại đo không giống nhau:

```text
Dữ liệu phát sinh -> nguồn tích lũy -> chờ lịch batch
                 -> đọc/biến đổi/join/tổng hợp
                 -> ghi output -> publish báo cáo
```

Ví dụ file giao dịch có bản ghi từ 09:00, batch được lên lịch 10:00, bắt đầu 10:03, hoàn thành commit lúc 10:05 và báo cáo đọc được lúc 10:06. Job duration khoảng 3 phút, nhưng bản ghi 09:00 có source-to-visible **66 phút**. Đây là lý do chỉ theo dõi thời gian chạy job có thể che khuất data freshness không đạt.

Các metric nên có:

- `scheduled_to_start_seconds`: job bị trì hoãn trong scheduler bao lâu.
- `source_to_batch_start_seconds` hoặc tuổi bản ghi đầu vào theo phân bố: dữ liệu đã chờ trước khi job bắt đầu.
- `batch_job_duration_seconds`: thời gian thực thi, kèm record count, bytes và schema.
- `batch_publish_delay_seconds`: từ lúc job hoàn thành đến khi snapshot/report hiện ra.
- `oldest_input_age_at_publish_seconds` và mốc bao phủ dữ liệu: kết quả được công bố bao gồm dữ liệu đến thời điểm nào.

Nếu chỉ có timestamp file, không có từng event time, hãy báo cáo latency ở **độ hạt file/job**; không tự tạo độ chính xác cấp bản ghi. Với incremental batch, nên lưu tiến độ source offset/watermark và lần chạy gần nhất thành công để phát hiện job hoàn thành nhưng thực tế không ingest được dữ liệu mới.

## 10. Streaming: queue, watermark, late event và checkpoint

Streaming vận hành liên tục nên latency phụ thuộc cả tốc độ đến và khả năng xử lý bền vững:

- **Ingest lag:** message đã có ở broker nhưng consumer chưa đọc; đo theo offset/time khi nền tảng hỗ trợ.
- **Queue wait/backpressure:** dữ liệu đã nhận nhưng chưa được worker xử lý; tăng khi bottleneck ở stage sau.
- **State/window wait:** phép tổng hợp phải đợi watermark hoặc điều kiện nghiệp vụ trước khi chốt kết quả.
- **Checkpoint/commit:** việc snapshot state và công bố output có thể làm tăng latency theo chu kỳ.
- **Late data:** event tới sau ngưỡng watermark có thể bị bỏ, đưa sang side output hoặc hiệu chỉnh kết quả, tùy chính sách.

**Event time** và **processing time** khác nhau. Một event 10:03 tới lúc 10:07 vẫn có thể thuộc cửa sổ 10:00–10:05; nếu policy cho phép late update, kết quả cửa sổ có thể thay đổi sau 10:05. Phải ghi rõ:

1. `first_result_latency`: khoảng thời gian từ mốc được chọn đến output đầu tiên.
2. `final_result_latency`: khoảng thời gian đến khi window đóng và kết quả cuối khả dụng.
3. `lateness_seconds`: mức trễ đến của sự kiện so với event time/watermark theo định nghĩa.
4. `late_dropped_total`, `late_updated_total` và số lượng side-output/quarantine.
5. `watermark_progress` và độ trễ từng partition; watermark không tự chứng minh sink đã commit output.

Với output aggregate, không áp dụng máy móc thời gian của **một event** cho cả window. Cần chọn mốc như window end, nguồn đã hoàn tất tới watermark nào hoặc record có event time muộn nhất được bao phủ, rồi ghi rõ chính sách.

Một pipeline có thể đạt processing latency 5 ms nhưng final-window latency 60 giây vì cố ý đợi allowed lateness. Điều đó có thể **đúng theo thiết kế**; SLO phải phù hợp với mốc và semantics đã được yêu cầu.

## 11. Distributed processing và dữ liệu đến từ nhiều nguồn

Khi join dữ liệu từ nhiều nguồn, độ trễ kết quả thường bị chi phối bởi nhánh chậm hoặc thao tác đồng bộ cuối:

```mermaid
flowchart LR
    A["Order stream"] --> J["Join theo key/time"]
    B["Customer state"] --> J
    J --> T["Transform"]
    T --> G["Aggregate / materialize"]
    G --> V["Kết quả khả dụng"]
```

Nếu `Order` đã tới từ 10:00:01, còn trạng thái `Customer` cần thiết mãi 10:00:20 mới có, kết quả join không thể hình thành đầy đủ trước khi nguồn thứ hai sẵn sàng. Hệ thống nên có metric **tiến độ theo từng input**, thời gian chờ join/buffer, kích thước state và số record timeout/missing key.

Với xử lý phân tán, cần phân tích theo partition, worker và node. Một partition nóng hoặc một nhánh dữ liệu chậm có thể kéo dài end-to-end trong khi metric trung bình toàn cụm vẫn tốt. Tracing liên kết với data lineage có thể cho biết record nào đi qua stage nào; tuy nhiên không đưa `eventId` hay `customerId` làm nhãn Prometheus vì cardinality tăng mạnh.

Khi fan-in tạo kết quả từ nhiều input, có thể công bố cả:

- `source_coverage_time`: mốc nguồn mà kết quả có thể khẳng định đã bao phủ **đầy đủ**.
- `oldest_contributing_event_time`: tuổi lớn nhất của input tham gia.
- `newest_contributing_event_time`: input mới nhất tham gia.
- `materialization_time`: mốc kết quả được commit/hiển thị.

Những đại lượng này bổ sung nhau. Chỉ nhìn timestamp mới nhất có trong output có thể báo giả rằng kết quả đã bắt kịp nguồn dù một partition khác chưa được xử lý.

## 12. Mô hình metric, log và trace phục vụ vận hành

Một hệ thống quan sát tốt phải trả lời ba câu hỏi: dữ liệu còn chậm bao nhiêu, chậm ở phần nào, và sự chậm đó có làm sai hoặc mất dữ liệu không?

### Metric gợi ý

| Tên metric minh họa | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `data_event_to_visible_seconds` | Histogram | Phân bố latency của các event có kết quả được xác nhận khả dụng |
| `data_event_to_commit_seconds` | Histogram | Latency từ event time đến sink commit |
| `data_ingest_to_commit_seconds` | Histogram | Thời gian pipeline từ ingest đến commit |
| `data_queue_wait_seconds` | Histogram | Thời gian chờ queue trong pipeline |
| `data_latest_covered_source_timestamp_seconds` | Gauge | Mốc thời gian nguồn đã được bao phủ đầy đủ theo hợp đồng |
| `data_latest_visible_result_timestamp_seconds` | Gauge | Thời gian thực mới nhất một kết quả thành công trở nên khả dụng |
| `data_source_last_seen_timestamp_seconds` | Gauge | Thời gian gần nhất thấy hoạt động/heartbeat của nguồn |
| `data_input_events_total` | Counter | Số input nhận theo loại và outcome |
| `data_output_committed_total` | Counter | Số output commit thành công |
| `data_late_or_invalid_timestamp_total` | Counter | Late/invalid/clock skew theo nhóm hữu hạn |
| `data_retries_total` / `data_sink_failures_total` | Counter | Retry và lỗi sink |
| `data_partition_backlog` | Gauge | Backlog theo partition hoặc nhóm phân vùng có kiểm soát |

Đây là tên và hợp đồng **minh họa**, không phụ thuộc một thư viện cụ thể. Chọn đơn vị thống nhất; với hệ metric kiểu Prometheus, latency thường đo bằng **seconds**, còn timestamp tuyệt đối có thể ghi bằng Unix seconds.

Histogram cần label cardinality thấp, chẳng hạn `pipeline`, `stage`, `source_type`, `outcome`, `environment`. Không dùng `eventId`, `orderId`, timestamp tuyệt đối, địa chỉ email hay raw URL làm label. Correlation ID đặt trong log/trace và áp dụng chính sách sampling, che thông tin nhạy cảm, thời hạn lưu trữ phù hợp.

### Log có cấu trúc và trace

Log cho một lần xử lý nên chứa các trường hữu ích như `traceId`, `pipeline`, `stage`, `sourcePartition`, `sourceOffset`, `schemaVersion`, `eventTime`, `ingestedAt`, `resultVersion`, `outcome`, `reason` và duration. Không ghi payload chứa thông tin cá nhân hoặc secret chỉ để quan sát latency.

Span/traces cho biết thời gian stage, network, queue wait, retry, read/write, commit và fan-in. Trong thời điểm lỗi, trace của một vài event chậm giúp tìm critical path; metric tổng hợp cho biết ảnh hưởng đến toàn hệ thống.

**Chú ý chi phí:** nếu mỗi record ghi hàng chục log, pipeline có thể tự tạo bottleneck. Dùng metric tổng hợp cho luồng thường, sampling cho traces, log lỗi có điều kiện và chỉ tăng mức chi tiết khi điều tra.

## 13. Đánh giá percentile và SLO mà không che giấu dữ liệu mất

Giả sử mục tiêu nghiệp vụ là: **ít nhất 99% sự kiện hợp lệ phải có kết quả khả dụng trong vòng 60 giây từ lúc phát sinh**, trong khoảng đánh giá 15 phút. Đây là **SLO giả định** để minh họa, không phải ngưỡng bắt buộc cho mọi pipeline.

Định nghĩa rõ tập eligible event: dữ liệu có timestamp hợp lệ, trong loại luồng và trạng thái phải sinh output, không thuộc luồng backfill được đặc cách nếu hợp đồng tách backfill. Với input bị filter hợp lệ, quy định riêng “xử lý xong” theo outcome.

```text
Eligible events  = số sự kiện thuộc phạm vi SLO trong cửa sổ
On-time events   = số eligible có output thật sự khả dụng <= 60s
                   kể từ occurredAt

SLI on-time = On-time events / Eligible events
SLO đạt nếu SLI on-time >= 0,99
```

**Denominator là trọng tâm:** không chỉ lấy các kết quả đã thành công rồi tính phần trăm nhanh. Nếu 10.000 event đến nhưng chỉ 9.000 output thành công, `p99` của 9.000 output có thể rất đẹp trong khi hệ thống đang mất 1.000 event. Cần đo số event **đang pending**, lỗi, timeout, bị từ chối, đi vào DLQ, duplicate và các record bị lọc hợp lệ theo hợp đồng.

Một histogram `source_to_visible` chỉ ghi những sự kiện **đã có kết quả** là cần thiết nhưng không đủ để tính SLI của toàn bộ sự kiện đang chờ. Khi tới deadline 60 giây, sự kiện eligible chưa có output phải được tính là **chưa đạt** trong đánh giá deadline, trừ khi hợp đồng SLO cho phép loại trừ công khai và có lý do kiểm chứng. Cửa sổ đánh giá cần cân nhắc độ trễ ingest/báo cáo metric để tránh kết luận quá sớm.

Theo dõi cả p50, p95, p99, max và count trong cửa sổ đo. Không lấy trung bình p99 của từng worker rồi báo là p99 toàn cụm; cần gộp histogram tương thích hoặc tính trên tập sự kiện cùng hợp đồng. Dữ liệu backfill nhiều ngày có thể làm percentile source-to-visible cực lớn; gắn nhãn loại luồng có cardinality thấp để phân tích riêng nhưng không âm thầm xóa các sự kiện ấy khỏi báo cáo.

## 14. Cảnh báo thông minh: kết hợp latency, freshness và tiến độ

Một cảnh báo vận hành chỉ dựa vào p99 có hai điểm mù: không có event nào hoàn tất thì histogram có thể không phát mẫu; và một nguồn im lặng có thể làm hệ thống “trông khỏe” dù không còn dữ liệu mới.

Nên phối hợp các nhóm tín hiệu:

| Tín hiệu | Điều kiện cần chú ý | Cần đối chiếu |
| --- | --- | --- |
| p95/p99 source-to-visible | Vượt ngưỡng nhiều cửa sổ liên tiếp | Count, errors, partial outputs, profile event, backfill |
| Freshness lag theo mốc bao phủ | Tăng liên tục khi nguồn vẫn có dữ liệu | Watermark/offset từng partition, checkpoint, sink visibility |
| Source silence | Không thấy dữ liệu hoặc heartbeat đúng lịch | Nguồn có thật sự được kỳ vọng phát ở thời điểm đó không |
| Backlog/consumer lag | Tăng khi input rate cao hơn completed rate | Worker, partition skew, throttling, retry |
| Sink/index visibility delay | Commit thành công nhưng downstream chưa đọc được | Replication, refresh, cache, version read-after-write |
| Invalid timestamps | Duration âm hoặc event time tương lai nhiều bất thường | Clock skew, timezone, producer schema |
| Data quality & completion | Input không đối soát được output/reject; DLQ tăng | Đếm dedup/filter, join cardinality, lỗi parser |
| Checkpoint & state | Checkpoint lâu/lỗi, state restore chậm | Window latency, rebalance, GC, disk/network |

Ví dụ biểu thức **PromQL minh họa cho classic histogram**, khi exporter tạo đúng các chuỗi `_bucket` theo quy ước:

```promql
histogram_quantile(
  0.99,
  sum by (le, pipeline) (
    rate(data_event_to_visible_seconds_bucket[5m])
  )
)
```

Biểu thức này ước lượng p99 **trên các event đã quan sát thấy output** trong 5 phút. Không tự tính số event mất/chờ. Với loại histogram khác, câu truy vấn có thể khác và cần theo tài liệu của hệ thống metric đang dùng.

Một metric freshness minh họa khi `data_latest_covered_source_timestamp_seconds` thật sự là thời điểm **nguồn đã được bao phủ đầy đủ**:

```promql
time() - data_latest_covered_source_timestamp_seconds
```

Giá trị này là khoảng cách so với thời gian hiện tại, chịu ảnh hưởng clock skew và đặc tính nguồn. Đối với nguồn không phát liên tục, nó có thể tăng khi mọi thứ vẫn bình thường; phải ghép thêm `last_seen`/heartbeat, lịch phát và tiến độ nguồn. Nếu kết quả đến từ nhiều partition, không dùng `max` của một partition nhanh để che partition đang kẹt; cần điều kiện “mọi partition cần thiết đã tiến tới mốc nào”.

Các ngưỡng cảnh báo thực tế nên dựa trên SLO đã thống nhất, thời gian duy trì vi phạm, số lượng mẫu và mức độ hậu quả. Có thể dùng **burn rate** cho error budget nếu SLI on-time có denominator đáng tin; kết hợp dashboard và quy trình xử lý sự cố thay vì gửi một loạt alert rời rạc cho cùng nút thắt.

## 15. Kiểm thử hệ thống quan sát và tính đúng dữ liệu

Instrumentation cũng có thể sai. Hãy thiết kế bộ kiểm thử có mốc timestamp và output kỳ vọng, dùng clock inject được trong đơn vị Java, kết hợp integration test trên broker/database/sink.

| Ca | Input/kịch bản | Kỳ vọng |
| --- | --- | --- |
| E01 – đường đi bình thường | `occurredAt`, `ingestedAt`, `committedAt`, `visibleAt` có quan hệ rõ | Duration đúng và histogram tăng count đúng |
| E02 – producer clock nhanh | `occurredAt > ingestedAt` vượt ngưỡng chấp nhận | Có invalid timestamp/clock skew signal; không đưa âm vào histogram hợp lệ |
| E03 – backfill | Event time cách hiện tại nhiều ngày | Phân loại backfill, giữ đầy đủ đối soát; không trộn sai vào SLO realtime |
| E04 – sink commit chậm | Xử lý Java nhanh, DB commit chậm | `ingest_to_commit` tăng; trace cho thấy commit delay |
| E05 – index refresh chậm | Sink trả ACK nhưng query chưa nhìn thấy output | `commit_to_visible` tăng; không báo output sẵn dùng sớm |
| E06 – nguồn im lặng | Không nhận bản ghi và heartbeat dù có lịch phát | Source silence alert; không dựa vào histogram latency rỗng |
| E07 – duplicate/replay | Cùng `eventId` gửi lại sau restart | Không cộng lại side effect; số event eligible/metric phân loại theo hợp đồng |
| E08 – late event | Event tới sau watermark/window | Late counter và output cuối theo policy, mốc finalization đúng |
| E09 – join thiếu dữ liệu | Đầu vào bên trái đợi nguồn bên phải | Truy ra thời gian chờ và missing-key policy |
| E10 – checkpoint/worker restart | Worker chết sau sink commit trước offset commit | Output, progress và dedup không lệch; metric phục hồi có ý nghĩa |
| E11 – nhiều partition | Một partition đứng yên, partition khác vẫn tiến | Freshness coverage phản ánh partition chậm; không báo đã bắt kịp |
| E12 – filtered hợp lệ | Bản ghi không sinh output theo điều kiện filter | Được đếm vào filtered/completed theo đúng hợp đồng, không thành missing output |

**Kiểm chứng dữ liệu:** trong batch/stream, số bản ghi đọc khác số bản ghi output nếu filter, join hoặc aggregate có thay đổi cardinality. Cần invariant cho mỗi công đoạn: số accepted/rejected/duplicate; số nhóm; tổng giá trị; key set; phiên bản đã xử lý; offset/checkpoint; kết quả vàng theo event time. Đo độ trễ không được thay thế kiểm thử đúng dữ liệu.

Kiểm tra với tải tăng và lỗi downstream: latency metric có còn được ghi khi timeout hay retry nhiều lần? Nếu sink down, đã có cảnh báo không tiến độ và pending quá deadline chưa? Sau khi phục hồi, các sự kiện đến trễ có được đưa vào báo cáo đúng outcome không?

## 16. Quy trình điều tra khi freshness vượt ngưỡng

Giả sử dashboard cho biết báo cáo cập nhật chậm hơn 15 phút. Một quy trình vận hành có thể thực hiện theo thứ tự:

1. **Xác nhận sự cố:** kiểm tra mốc dữ liệu cuối cùng thật sự nhìn thấy, mốc nguồn đã bao phủ, đồng hồ/timezone, loại nguồn và SLO. Xác định đây là thiếu event, nguồn ngừng phát, backfill hay pipeline chậm.
2. **Kiểm tra nguồn:** có bản ghi mới hoặc heartbeat không; producer/CDC/file delivery có lỗi không; publish rate và timestamp có hợp lệ không.
3. **Kiểm tra backlog:** consumer lag, queue depth, thời gian chờ, input rate so completed rate; xem từng partition hoặc key nóng, không chỉ trung bình toàn cụm.
4. **Tìm bottleneck ở stage:** read/normalize/filter/join/group/aggregate, state store, network, JDBC connection, GC và CPU; dùng trace ca chậm để tìm critical path.
5. **Kiểm tra sink và visibility:** sink write/commit có thành công không; replica/search index/materialized view đã công bố version mới chưa; có pending retry hoặc DLQ không.
6. **Đối chiếu correctness:** đảm bảo không bỏ event, không trùng side effect, không sai version/window; kiểm tra checkpoint và khả năng replay nếu cần chạy bù.
7. **Phục hồi có kiểm chứng:** giảm overload/backpressure theo quy trình, sửa nguồn hoặc downstream, để backlog rút dần rồi xác nhận **source coverage, visible output và SLO** đã trở lại mục tiêu.
8. **Lưu bằng chứng:** incident timeline, phạm vi dữ liệu ảnh hưởng, trace/metric, kết quả đối soát và nguyên nhân để điều chỉnh alert/runbook.

Bảng định hướng chẩn đoán:

| Triệu chứng | Giả thuyết cần kiểm tra | Bằng chứng hữu ích |
| --- | --- | --- |
| Source silence tăng, consumer lag thấp | Nguồn không phát, connector hỏng hoặc nguồn chủ động im lặng | Producer/CDC heartbeat, scheduler, file arrival |
| Consumer lag tăng, CPU cao | Thiếu năng lực xử lý hoặc partition nóng | Tốc độ đến/hoàn thành, partition skew, CPU/throttling |
| Service time nhỏ, E2E lớn | Queue wait, lịch chạy hoặc visibility chậm | Timeline từng mốc, queue depth, output publish |
| Sink commit thành công, output chưa đọc được | Replica/index refresh, cache, catalog publish | Read-after-write probe, replica lag, manifest version |
| p99 giảm nhưng số output giảm | Error/timeout/rejection không được tính vào mẫu | Eligible input, completed, DLQ, retry và data quality |
| Watermark đứng, nhiều event mới vẫn được đọc | Partition idle, event-time skew hoặc checkpoint | Watermark/partition tiến độ, late count, state/restore |
| Latency âm hoặc bất thường nhiều ngày | Clock skew, timezone, backfill, timestamp format | Producer/host clock status, schema, eventTime contract |

Không mặc định “tăng worker” là biện pháp đầu tiên. Nếu nút thắt ở sink hoặc nguồn gửi dữ liệu muộn, tăng worker có thể làm tình hình xấu hơn. Đưa ra thay đổi dựa trên chỗ đang chi phối độ trễ và đo lại cả hiệu năng lẫn kết quả nghiệp vụ.

## 17. Bài thực hành: từ timeline đến quyết định vận hành

Một pipeline nhận sự kiện thanh toán, chuẩn hóa, join thông tin khách hàng rồi tổng hợp doanh thu. Sau khi sinh event lúc **11:00:00.000 UTC**, hệ thống ghi:

```text
occurredAt    = 11:00:00.000
publishedAt   = 11:00:00.100
ingestedAt    = 11:00:02.100
processedAt   = 11:00:02.180
committedAt   = 11:00:02.400
visibleAt     = 11:00:03.400
```

Yêu cầu thực hành:

1. Tính source-to-visible, publish delay, delivery delay, ingest-to-commit và commit-to-visible theo mili-giây.
2. Nếu SLO yêu cầu 99% kết quả khả dụng trong vòng 2 giây, bản ghi này có đạt không? Vì sao chỉ đọc processing service time không đủ?
3. Kết quả được ghi vào database lúc 11:00:02.400 nhưng search index cập nhật muộn. Metric nào giúp tách vấn đề sink commit và visibility?
4. Nếu nguồn đột ngột không phát bản ghi trong 30 phút và histogram trống, cần metric/cảnh báo nào để nhận diện sự cố?
5. Nếu pipeline xử lý dữ liệu sự kiện của hôm qua do backfill, có nên trộn trực tiếp vào SLO realtime theo event time không? Những chỉ số nào vẫn phải bảo toàn?
6. Nếu kết quả là tổng hợp cửa sổ 5 phút, nên chọn ranh giới nào khi công bố latency của kết quả **cuối**, và làm sao chứng minh mọi partition cần thiết đã được bao phủ?

**Đối chiếu:** source-to-visible = **3.400 ms**; publish delay = **100 ms**; delivery delay = **2.000 ms**; ingest-to-commit = **300 ms**; commit-to-visible = **1.000 ms**. Bản ghi này không đạt deadline 2 giây, dù bước xử lý `processedAt - ingestedAt` chỉ **80 ms**. Cần kiểm tra delivery/broker lag và index refresh. Nếu 99% trong 2 giây là mục tiêu trên **tập sự kiện**, một sự kiện vi phạm chưa đủ kết luận toàn bộ cửa sổ SLO thất bại; phải tính đúng mẫu số, trường hợp pending và số sự kiện đúng hạn.

Nguồn im lặng cần heartbeat/lịch phát để phân biệt bình thường với bất thường. Backfill cần phân loại, ghi latency và số lượng đầy đủ, có SLO riêng nếu nghiệp vụ cho phép. Với window, kết quả cuối phải gắn với policy watermark/allowed lateness và bằng chứng sink đã công bố kết quả cuối của toàn bộ input cần thiết.

## 18. Checklist đưa phép đo vào vận hành

Trước khi đánh dấu dashboard và cảnh báo là sẵn sàng, xác minh:

1. **Đã định nghĩa mốc** occurred/published/ingested/processed/committed/visible và owner của từng timestamp.
2. **Có hợp đồng dữ liệu** cho event time, source capture time, timezone, bản ghi backfill và độ chính xác timestamp.
3. **Có đo end-to-end thật sự** trên output khả dụng; không suy từ API gửi/ghi thành công khi còn index/replica delay.
4. **Có phân biệt** event latency, ingest-to-commit, data age, source silence, watermark/coverage và backlog.
5. **Có xử lý clock skew** và timestamp bất thường; duration âm không bị âm thầm thay bằng 0.
6. **Có metric count/outcome** cho success, filter, dedup, retry, timeout, rejection, DLQ và pending.
7. **Có SLO denominator rõ ràng** và cơ chế phát hiện event quá deadline chưa có output.
8. **Có partition/source-level progress** để một nhánh nhanh không che nguồn đang kẹt.
9. **Có alert về nguồn im lặng**, checkpoint, sink visibility, chất lượng dữ liệu và latency đuôi.
10. **Có chạy thử lỗi và phục hồi**, ghi nhận incident timeline, correctness và xác nhận dữ liệu đã bắt kịp.

## 19. Ghi nhớ

**Đo độ trễ dữ liệu từ thời điểm phát sinh tới kết quả** nghĩa là đo hành trình nghiệp vụ từ **event time có hợp đồng rõ ràng** đến **output thực sự khả dụng**, không chỉ bấm giờ quanh `map`, `filter`, `join` hay `collect`. Trong **DATA_PROCESSING**, cần liên kết timestamp nguồn, tiến độ ingest, stage, checkpoint và sink; phân biệt latency từng event với freshness/coverage toàn nguồn; giám sát cả dữ liệu đang chờ, lỗi, nguồn im lặng và phần đuôi phân bố. Một hệ thống quan sát tốt không chỉ báo “chậm bao nhiêu” mà còn giúp chứng minh dữ liệu đã đầy đủ, đúng và phục hồi được khi pipeline chịu tải hoặc gặp lỗi.
