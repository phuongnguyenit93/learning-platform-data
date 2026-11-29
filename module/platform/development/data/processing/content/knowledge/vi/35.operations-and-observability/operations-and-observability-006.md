# Cảnh báo khi dữ liệu dừng đến hoặc tồn đọng tăng

## 1. Vấn đề vận hành: pipeline vẫn chạy nhưng dữ liệu đã ngừng chảy

Một pipeline xử lý dữ liệu có thể giữ trạng thái **RUNNING**, JVM vẫn sống và API health check trả `200 OK`, nhưng dữ liệu đầu vào đã ngừng đến, consumer không đọc được message, hoặc kết quả bị giữ trong hàng đợi ngày càng lâu. Người dùng có thể nhìn thấy báo cáo cũ, số liệu tổng hợp trễ hoặc sự kiện nghiệp vụ chưa được phản ánh. Nếu chỉ cảnh báo khi tiến trình dừng, những lỗi này có thể kéo dài hàng giờ.

Bài học nằm trong chương **Quan sát và vận hành** của module **DATA_PROCESSING**. Module tập trung thiết kế pipeline **chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp** bằng Java Collections/Stream API; đồng thời phân biệt batch, streaming, xử lý phân tán và giải quyết **trạng thái, cửa sổ thời gian, backpressure, lỗi và kiểm chứng kết quả**. Với các pipeline như vậy, cảnh báo phải đo được **dòng dữ liệu thực sự đi qua các chặng**, không chỉ xem JVM hay container còn hoạt động.

Ví dụ một hệ thống tổng hợp đơn hàng:

~~~text
Nguồn DB / API
       |
       v
   Message broker
       |
       v
 Consumer Java  -- chuẩn hóa --> lọc --> groupBy --> tổng hợp
       |
       v
   Database báo cáo
~~~

Có ba sự cố khác nhau nhưng đều có thể biểu hiện ở báo cáo bị trễ:

- **Nguồn dừng phát dữ liệu**: không có message mới dù thời điểm đó đáng ra có đơn hàng.
- **Tồn đọng tăng**: nguồn vẫn phát nhưng consumer xử lý chậm hơn tốc độ đến hoặc bị lỗi, nên lag/hàng đợi phình ra.
- **Đích không cập nhật**: consumer đọc được dữ liệu nhưng ghi database thất bại, bị retry hoặc mắc kẹt ở bước join/window.

Sau bài học, người học cần có thể xác định tín hiệu quan sát, đặt điều kiện cảnh báo phù hợp với lịch phát sinh dữ liệu, viết quy tắc cảnh báo mẫu, điều tra nguyên nhân và kiểm chứng rằng cảnh báo phản ánh đúng trạng thái nghiệp vụ.

## 2. Phân biệt bốn khái niệm thường bị nhầm lẫn

| Tín hiệu | Định nghĩa | Trả lời câu hỏi nào? | Giới hạn |
| --- | --- | --- | --- |
| **Đầu vào im lặng (ingestion inactivity)** | Thời gian kể từ bản ghi cuối cùng được quan sát tại source/consumer | “Có dữ liệu mới đến không?” | Có thể bình thường vào giờ ít giao dịch |
| **Tồn đọng (backlog/lag)** | Lượng công việc đã đến nhưng chưa được xử lý hoặc chưa được xác nhận ở mốc đo đã chọn | “Công việc đang chờ nhiều đến đâu?” | Phải hiểu chính xác cách broker/queue định nghĩa lag |
| **Độ cũ đầu ra (output freshness)** | Thời gian kể từ kết quả nghiệp vụ cuối cùng được ghi thành công hoặc timestamp nghiệp vụ mới nhất đã xuất bản | “Người dùng đang xem dữ liệu mới đến mức nào?” | Có thể không có kết quả vì mọi bản ghi đã bị lọc hợp lệ |
| **Heartbeat/liveness** | Dịch vụ vẫn gửi tín hiệu sống, health check hoặc scrape metrics thành công | “Tiến trình còn hoạt động và quan sát được không?” | Không chứng minh pipeline vẫn tạo dữ liệu đúng |

### 2.1. Hai loại đồng hồ freshness

Phân biệt **processing time** (thời điểm hệ thống nhận hoặc ghi bản ghi) với **event time** (thời điểm sự kiện thực sự xảy ra).

Ví dụ: đơn hàng có `eventTime = 10:00` nhưng consumer nhận lúc `10:07` và sink ghi thành công lúc `10:08`. Lúc `10:10`:

- Tuổi từ lần nhận cuối: `10:10 - 10:07 = 3 phút`.
- Tuổi từ lần ghi sink cuối: `10:10 - 10:08 = 2 phút`.
- Độ trễ theo event time của dữ liệu vừa ghi: `10:08 - 10:00 = 8 phút`.
- Độ cũ của event time mới nhất đã xuất bản tính đến lúc 10:10: `10 phút`.

Đây là các số khác nhau. Một pipeline có thể liên tục nhận bản ghi **đến muộn**: metric “có dữ liệu vừa đến” vẫn đẹp, nhưng người dùng vẫn nhìn thấy dữ liệu cũ. Trong stream processing theo cửa sổ, watermark, late events và điều kiện đóng window ảnh hưởng độ tươi theo event time. Phải đặt tên metric và SLO chính xác để không dùng nhầm một loại đồng hồ cho loại khác.

**Lưu ý clock skew:** khi dùng đồng hồ từ nhiều máy hoặc timestamp do producer cung cấp, cần đồng bộ thời gian và kiểm soát timestamp sai/tương lai. Tránh coi giá trị âm do lệch đồng hồ là “độ tươi tuyệt vời”.

### 2.2. “Không có dữ liệu” chưa chắc là lỗi

Một batch chạy hàng ngày vào 02:00 không cần có bản ghi mới mỗi phút. Stream thanh toán có thể rất ít giao dịch ban đêm. Một source bị lọc hết bản ghi không có nghĩa consumer đã ngừng làm việc. Ngược lại, nhận heartbeat đều đặn có thể che giấu việc không có sự kiện nghiệp vụ.

**Điều kiện tiên quyết trước khi báo no-data:** tại thời điểm đó, hệ thống **được kỳ vọng sẽ có dữ liệu** theo lịch, phân vùng, mùa vụ hoặc hợp đồng với nguồn. Có thể cần lịch theo giờ, ngày nghỉ, độ trễ được phép và một grace period sau khi deploy/restart.

## 3. Bộ tín hiệu tối thiểu nên đo ở từng chặng

Với batch hoặc streaming, nên đánh dấu những ranh giới đủ rõ để vận hành hiểu được bản ghi đã đi đến đâu:

| Vị trí | Metric gợi ý | Kiểu/đơn vị | Ý nghĩa |
| --- | --- | --- | --- |
| Input nhận được | `pipeline_source_records_total` | Counter, bản ghi | Số bản ghi đã đọc/nhận thành công, kể cả sau đó bị lọc |
| Lần cuối nhận input | `pipeline_last_source_record_timestamp_seconds` | Gauge, Unix seconds | Mốc thời gian nhận bản ghi gần nhất |
| Bản ghi xử lý thành công | `pipeline_processed_records_total` | Counter, bản ghi | Số bản ghi đã hoàn thành bước xử lý theo hợp đồng |
| Bản ghi bị lọc | `pipeline_filtered_records_total` | Counter, bản ghi | Đầu vào hợp lệ nhưng không cần xuất đầu ra |
| Ghi sink thành công | `pipeline_sink_writes_total` | Counter, thao tác/batch | Số thao tác ghi được xác nhận thành công |
| Lần cuối ghi sink thành công | `pipeline_last_sink_success_timestamp_seconds` | Gauge, Unix seconds | Phát hiện output sink dừng cập nhật |
| Backlog hiện tại | `pipeline_backlog_records` | Gauge, bản ghi | Số bản ghi đang chờ tại một ranh giới rõ ràng |
| Tuổi bản ghi chờ cũ nhất | `pipeline_oldest_pending_age_seconds` | Gauge, giây | Một bản ghi đang chờ lâu bao nhiêu |
| Lỗi xử lý/ghi | `pipeline_errors_total` | Counter, lỗi | Gắn nhãn bước xử lý và loại lỗi ổn định |
| Batch gần nhất | `pipeline_last_successful_run_timestamp_seconds` | Gauge, Unix seconds | Job batch lần cuối kết thúc và commit thành công |
| Thời gian batch | `pipeline_run_duration_seconds` | Histogram, giây | Theo dõi job kéo dài bất thường |
| Kết quả nghiệp vụ | `pipeline_published_event_time_seconds` | Gauge, Unix seconds | Event time lớn nhất đã được xuất bản theo hợp đồng |

Tên metric ở đây là **quy ước minh họa**, không phải chuẩn bắt buộc của một thư viện cụ thể. Khi triển khai thực tế, chọn một quy ước nhất quán với công cụ quan sát đang dùng.

Một số điểm quan trọng khi định nghĩa:

- Counter như `*_total` không giảm trong vòng đời một tiến trình; khi tiến trình restart, counter khởi tạo lại. Dùng hàm phù hợp như `rate()`/`increase()` để phân tích, tránh trừ hai mẫu thô ở hai tiến trình khác nhau.
- Gauge backlog có thể tăng hoặc giảm; cần biết đó là số bản ghi trong **broker**, queue nội bộ, retry queue, hay tổng lượng công việc chưa commit vào sink.
- Với Kafka, *consumer lag* thường được ước lượng từ vị trí log mới nhất và vị trí đã commit/xử lý của consumer group. Cần hiểu semantics của broker, offset, retention, transaction và rebalancing; chênh lệch offset không luôn tương ứng chính xác số sự kiện nghiệp vụ chưa hoàn thành.
- Không được tự suy ra `source_records_total - sink_writes_total` là backlog. Pipeline có filter, join, aggregate, nhiều output trên một input hoặc batch write nên hai counter thường **khác đơn vị**.
- Metric “lần cuối ghi sink” chỉ nên cập nhật khi **sink xác nhận thành công**. Nếu chỉ vừa tạo request hoặc đưa vào retry queue thì chưa đủ.
- Metric cần có label ổn định như `pipeline`, `env`, `stage` và `result`. Tránh gắn ID đơn hàng, eventId, userId, token hoặc payload vào label: vừa tạo cardinality cao vừa có thể lộ dữ liệu.

### Phân vùng và worker phân tán

Trong hệ thống nhiều worker, tổng lượng input của pipeline có thể vẫn dương dù **một partition bị kẹt**. Vì thế cần đo tổng quan theo pipeline **và**, khi có ý nghĩa nghiệp vụ, theo partition/consumer group được cấu hình ổn định. Không tạo nhãn riêng cho từng event. Nếu số partition lớn, dùng dashboard tổng hợp và cảnh báo ở các nhóm quan trọng để kiểm soát số chuỗi metrics.

Đối với freshness chung của pipeline, “lần cuối có bản ghi ở bất kỳ worker nào” có thể tính bằng mốc thời gian lớn nhất. Nhưng chỉ số đó **che giấu partition bị ngừng**. Muốn giám sát từng partition thì phải có kỳ vọng input riêng theo partition; một partition im lặng hợp lệ không nên khiến hệ thống báo động.

## 4. Từ số đo đến điều kiện cảnh báo

### 4.1. Khi dữ liệu dừng đến

Gọi `t_now` là thời gian hiện tại và `t_last_source` là mốc nhận bản ghi cuối cùng:

\[
\text{source\_idle\_seconds}=t_{\text{now}}-t_{\text{last source}}
\]

Với luồng đơn hàng được kỳ vọng có bản ghi liên tục trong giờ hoạt động, có thể đưa ra **giả định minh họa**: thời gian im lặng vượt `5 phút` liên tục trong `5 phút` nữa thì cảnh báo. Nếu không có dữ liệu suốt khoảng này, độ trễ phát hiện có thể gần **10 phút** cộng chu kỳ đánh giá/scrape; không được diễn giải `for: 5m` là cảnh báo ngay sau 5 phút im lặng.

Trước khi bật cảnh báo production, phải điều chỉnh theo phân bố khoảng cách giữa các sự kiện bình thường và SLO nghiệp vụ. Có thể dùng các mức:

- **Warning:** im lặng đủ lâu để cần kiểm tra, hoặc vượt độ tươi mục tiêu nhưng vẫn trong thời gian khôi phục cho phép.
- **Critical:** vượt giới hạn dữ liệu cũ gây tác động rõ rệt cho người dùng.
- **Không cảnh báo:** vào khoảng mà nguồn được phép im lặng, thời gian bảo trì hoặc batch chưa đến hạn.

**Nhớ phân biệt mất metric với không có bản ghi.** Nếu tiến trình chết hoặc hệ thống monitoring không lấy được metric, biểu thức kiểm tra timestamp có thể không còn time series để đánh giá. Cần một cảnh báo riêng cho mất tín hiệu quan sát hoặc health/scrape, thay vì coi “không thấy metric” đồng nghĩa với “mọi thứ bình thường”.

### 4.2. Khi tồn đọng tăng

Một mô hình đơn giản cho số bản ghi chờ `B`:

\[
B(t+\Delta t) \approx \max(0,\ B(t)+(\lambda_{\text{in}}-\lambda_{\text{out}})\Delta t)
\]

Trong đó `λ_in` là tốc độ công việc *vào cùng ranh giới đo*, `λ_out` là tốc độ *hoàn thành công việc đó*, cùng đơn vị bản ghi/giây. Công thức chỉ là xấp xỉ, giả định không có dữ liệu bị mất, replay, phân nhánh hoặc thay đổi đơn vị công việc.

Giả sử đầu giờ có **1.800 bản ghi chờ**, nguồn đưa vào **120 bản ghi/giây**, consumer hoàn thành **100 bản ghi/giây**. Trong 10 phút:

\[
B_{\text{sau 10 phút}}=1800+(120-100)\times600=13\,800
\]

Tồn đọng **tăng thêm 12.000** dù consumer không hề dừng. Nếu tiếp tục xử lý ở 100 bản ghi/giây trong khi đầu vào vẫn 120 bản ghi/giây, backlog không thể tự giảm. Nếu mở rộng năng lực lên 150 bản ghi/giây và nguồn vẫn 120, tốc độ giảm ròng xấp xỉ 30 bản ghi/giây, mất khoảng `13.800 / 30 = 460 giây` để xả backlog, với giả định tốc độ ổn định.

Một chính sách cảnh báo nên xét cùng lúc:

1. **Mức tồn đọng tuyệt đối:** backlog vượt ngưỡng đủ gây rủi ro.
2. **Xu hướng:** backlog tăng liên tục, thay vì chỉ bùng lên ngắn khi ingest theo lô.
3. **Tuổi bản ghi cũ nhất:** có bản ghi chờ quá lâu dù số lượng tồn đọng không lớn.
4. **Tốc độ vào/ra:** liệu hệ thống có năng lực bắt kịp trước hạn SLO?
5. **Độ tươi đầu ra:** liệu người dùng đã chịu ảnh hưởng hay chưa?

Khi nguồn ngừng phát, consumer có thể tiêu hết backlog về `0`, tạo cảm giác “hệ thống rất khỏe”, trong khi thực tế dữ liệu đang thiếu. Vì vậy **phải theo dõi đồng thời no-data và backlog**, không suy tình trạng toàn pipeline từ một con số.

### 4.3. Khi job batch không chạy hoặc trễ

Với batch theo lịch, thường hữu ích hơn khi cảnh báo:

- Chưa có **run thành công** trước deadline đã cam kết.
- Run hiện tại chạy lâu hơn phân bố lịch sử hoặc thời hạn cho phép.
- Dữ liệu ở source của run thấp hơn kỳ vọng có cơ sở, khi hợp đồng yêu cầu một số bản ghi tối thiểu.
- Đầu ra không được commit đủ theo ngày/phiên xử lý, dù tiến trình đã kết thúc.

Ví dụ: job phải chốt dữ liệu ngày trước vào **02:30** mỗi ngày. Cần cảnh báo khi quá 02:30 mà vẫn chưa có bản ghi **run thành công cho ngày dữ liệu cần xử lý**. Không thể dùng `time() - last_source_record_timestamp > 300` cho pipeline batch này vì khoảng im lặng nhiều giờ là bình thường. Cần gắn định danh lịch chạy, kỳ dữ liệu và trạng thái commit với từng run.

## 5. Ví dụ phát tín hiệu từ ứng dụng Java

Để tách logic đo lường khỏi công cụ thu thập metrics, có thể dùng lớp nhỏ giữ các mốc thời gian và số lần xử lý. Ví dụ dưới đây sử dụng Java 17, `Clock` để dễ kiểm thử và các kiểu đồng bộ của JDK:

~~~java
import java.time.Clock;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

final class PipelineSignals {
    private final Clock clock;

    // 0 nghĩa là chưa quan sát sự kiện tương ứng kể từ khi khởi động.
    private final AtomicLong lastReceivedEpochSeconds = new AtomicLong(0L);
    private final AtomicLong lastSinkCommitEpochSeconds = new AtomicLong(0L);
    private final LongAdder receivedRecords = new LongAdder();
    private final LongAdder committedRecords = new LongAdder();

    // -1 nghĩa là chưa có mẫu backlog hợp lệ.
    private final AtomicLong backlogRecords = new AtomicLong(-1L);

    PipelineSignals(Clock clock) {
        this.clock = clock;
    }

    void onSourceRecordReceived() {
        receivedRecords.increment();
        lastReceivedEpochSeconds.set(clock.instant().getEpochSecond());
    }

    void onSinkCommitSucceeded(long outputRecords) {
        if (outputRecords < 0) {
            throw new IllegalArgumentException("outputRecords must be >= 0");
        }
        committedRecords.add(outputRecords);
        lastSinkCommitEpochSeconds.set(clock.instant().getEpochSecond());
    }

    void onBacklogSample(long pending) {
        if (pending < 0) {
            throw new IllegalArgumentException("backlog cannot be negative");
        }
        backlogRecords.set(pending);
    }

    Snapshot snapshot() {
        return new Snapshot(
                receivedRecords.sum(),
                committedRecords.sum(),
                lastReceivedEpochSeconds.get(),
                lastSinkCommitEpochSeconds.get(),
                backlogRecords.get());
    }

    record Snapshot(
            long sourceReceivedTotal,
            long sinkCommittedRecordsTotal,
            long lastSourceRecordEpochSeconds,
            long lastSinkCommitEpochSeconds,
            long backlogRecords) {}
}
~~~

Đặt `onSourceRecordReceived()` ngay sau khi nhận bản ghi từ source theo định nghĩa metric; đặt `onSinkCommitSucceeded()` **chỉ sau khi việc ghi có xác nhận thành công**, không đặt ngay trước lệnh ghi. Nếu sink ghi thành công một batch rỗng do lọc hợp lệ, việc cập nhật timestamp thành công cần được đặt tên nhất quán: đó là **lần commit thành công**, chưa chắc là **lần có đầu ra mới**. Muốn đo freshness đầu ra, theo dõi riêng timestamp của bản ghi được công bố hoặc watermark.

`PipelineSignals` chỉ chứa trạng thái trong JVM. Khi restart, counter và timestamp khởi tạo lại. Trình xuất metric (ví dụ Micrometer → Prometheus hoặc OpenTelemetry) có thể ánh xạ snapshot đến các metric có tên đã nêu, nhưng phải định nghĩa cụ thể cách xử lý giá trị `0` (chưa có lần nhận/commit) và `-1` (backlog chưa biết). **Không xuất `-1` như backlog thật** hoặc tự diễn giải timestamp `0` là “dữ liệu có từ năm 1970”. Thay vào đó dùng tín hiệu “chưa có mẫu” rõ ràng, đồng thời giám sát tính sẵn sàng của exporter.

Ví dụ dùng `Clock.fixed` trong unit test để khẳng định rằng chỉ **bản ghi thật** mới thay đổi timestamp đầu vào, còn heartbeat và truy vấn snapshot thì không; sau khi sink commit thành công mới cập nhật timestamp sink. Với hệ thống nhiều instance, mỗi instance nên có metric của nó; quy tắc tổng hợp phải tránh double count khi exporter scrape nhiều bản sao hoặc worker restart.

## 6. Ví dụ quy tắc cảnh báo Prometheus

Các quy tắc sau là **mẫu định hướng** cho một pipeline streaming có tên `orders-live` ở môi trường `prod`, **được kỳ vọng có dữ liệu thường xuyên trong thời gian được giám sát**. Chúng giả định các gauge timestamp tồn tại khi ứng dụng đã khởi tạo, các metric xuất dưới tên như ví dụ, và nguồn metrics được scrape ổn định. Ngưỡng cần hiệu chỉnh theo tải thực, giờ hoạt động và SLO; các mẫu này không phải cấu hình áp dụng nguyên xi cho mọi pipeline.

~~~yaml
groups:
  - name: data-processing-flow-alerts
    rules:
      - alert: PipelineNoSourceRecords
        expr: |
          time() -
          max(pipeline_last_source_record_timestamp_seconds{
            pipeline="orders-live", env="prod"
          }) > 300
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "orders-live không nhận bản ghi mới"
          description: "Xác nhận lịch nguồn và kiểm tra ingest, broker, consumer."

      - alert: PipelineSourceMetricsMissing
        expr: |
          absent_over_time(pipeline_last_source_record_timestamp_seconds{
            pipeline="orders-live", env="prod"
          }[10m])
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Mất tín hiệu last-source-record của orders-live"
          description: "Kiểm tra exporter, scrape, restart và thay đổi nhãn."

      - alert: PipelineBacklogHigh
        expr: |
          sum(pipeline_backlog_records{
            pipeline="orders-live", env="prod"
          }) > 50000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "orders-live tồn đọng vượt ngưỡng"
          description: "Kiểm tra tốc độ vào/ra và tuổi bản ghi chờ."

      - alert: PipelineOldestPendingTooOld
        expr: |
          max(pipeline_oldest_pending_age_seconds{
            pipeline="orders-live", env="prod"
          }) > 600
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "orders-live có bản ghi chờ quá lâu"
          description: "Kiểm tra worker kẹt, retry, lỗi sink và partition skew."
~~~

Cách hiểu:

- `time()` trả thời gian đánh giá hiện tại tính bằng Unix seconds; trừ timestamp nhận bản ghi gần nhất để tính số giây im lặng.
- `max(...)` lấy timestamp mới nhất ở các instance. Nó phù hợp cho **mức pipeline tổng thể**, nhưng có thể che giấu partition hoặc worker riêng bị kẹt.
- `absent_over_time(metric[10m])` giúp phát hiện không có mẫu cho selector trong cả cửa sổ 10 phút. Một metric bị đổi tên hoặc exporter dừng có thể làm cảnh báo này kích hoạt; cần kết hợp với `up`, tình trạng scrape và tín hiệu của hệ giám sát.
- `sum(pipeline_backlog_records...)` chỉ đúng nếu mỗi series đại diện **một phần backlog không trùng**. Nếu cùng backlog được phát từ nhiều replica, phép cộng này sẽ đếm đôi; khi đó phải thay cách tổng hợp theo kiến trúc thật.
- `max(pipeline_oldest_pending_age_seconds...)` bắt bản ghi cũ nhất tại các partition, ngay cả khi tổng backlog thấp.
- `for: 5m` yêu cầu biểu thức tiếp tục đúng trong 5 phút; nếu các mẫu tạm rơi dưới ngưỡng hoặc mất series, bộ đếm chờ có thể bị đặt lại. Thời gian phát hiện còn phụ thuộc chu kỳ scrape và evaluation.
- Các ví dụ dùng selector pipeline cố định nên không sinh cảnh báo cho pipeline khác; mỗi pipeline cần policy do người sở hữu định nghĩa.

**Chú ý quan trọng:** Nếu gauge `last_source_record_timestamp_seconds` bằng `0` do chưa từng có bản ghi, biểu thức no-data sẽ kích hoạt ngay khi có mẫu. Hãy cấu hình giai đoạn khởi động, điều kiện “nguồn dự kiến có traffic” và cách biểu diễn “chưa từng nhận bản ghi” trước khi đưa vào production. Cảnh báo mất metric không phát hiện được nếu exporter vẫn phát gauge `0`; cần thêm startup/expectation logic.

Để đo xu hướng tồn đọng, có thể dựng dashboard từ `deriv(pipeline_backlog_records[10m])` với backlog gauge có mẫu đều và nhãn ổn định. `deriv` biểu diễn tốc độ thay đổi ước lượng **bản ghi/giây**; nó dễ nhiễu khi xử lý theo batch, reset, partition rebalance hoặc nhảy số lớn. Quy tắc trực chiến nên xác nhận xu hướng kết hợp ngưỡng backlog, tuổi chờ và độ tươi ở sink thay vì chỉ cảnh báo mỗi giá trị đạo hàm dương.

### 6.1. Thông lượng có bằng 0 nghĩa là dừng dữ liệu?

Có thể quan sát tốc độ input bằng biểu thức:

~~~promql
sum(increase(pipeline_source_records_total{
  pipeline="orders-live", env="prod"
}[10m]))
~~~

Giá trị bằng `0` nghĩa là **không có tăng counter trong cửa sổ có dữ liệu đủ để đánh giá**, theo cách `increase` xử lý counter restart và ngoại suy. Nhưng nếu metric **hoàn toàn không xuất hiện**, biểu thức tổng hợp có thể trả về kết quả rỗng thay vì một số 0. Cần kiểm tra `absent_over_time` hoặc nguồn scrape. Khi nhận bản ghi theo lô, hãy chọn cửa sổ lớn hơn khoảng trống bình thường giữa các lần nhận.

Một pipeline có input tăng nhưng sink output không tăng có thể đang filter toàn bộ bản ghi đúng thiết kế. Phải xác nhận quy tắc nghiệp vụ, đếm riêng `filtered_records_total` và theo dõi tình trạng commit trước khi coi đó là lỗi.

### 6.2. Cảnh báo batch theo deadline

Đối với batch chạy theo lịch, tạo tín hiệu **trạng thái run theo kỳ dữ liệu**: `run_id`, ngày dữ liệu, start time, success time, commit state và deadline. Có thể lưu trạng thái ở scheduler hoặc bảng điều khiển đã được truy cập bởi công cụ giám sát. Điều kiện cảnh báo là “đã đến deadline mà kỳ dữ liệu này vẫn chưa có run **commit thành công**”, không chỉ “lâu rồi không có bản ghi” trên một tiến trình.

Không dùng `run_id` thay đổi liên tục làm label Prometheus vì tăng cardinality và khiến time series khó duy trì. Giữ `run_id` trong log, trace hoặc bảng run metadata; xuất metric theo pipeline/môi trường/trạng thái ổn định.

## 7. Đặt ngưỡng từ SLO và tải thực tế

Ngưỡng trong ví dụ chỉ để giải thích kỹ thuật. Để thiết kế cảnh báo hữu ích, cần biết:

1. **SLO nghiệp vụ:** bản ghi phải xuất hiện ở sink trong bao lâu kể từ event time hoặc thời điểm nhận?
2. **Quy luật nguồn:** có dữ liệu đều, theo giờ, theo mùa, theo lịch batch hay không?
3. **Tải và năng lực:** tốc độ đầu vào p50/p95, tốc độ xử lý, burst, kích thước backlog bình thường, độ trễ của join/window.
4. **Độ chậm quan sát:** scrape interval, evaluation interval, propagation delay từ broker, checkpoint và yêu cầu `for`.
5. **Khả năng xử lý của on-call:** cảnh báo phải có người sở hữu, mức ưu tiên và hành động phù hợp.

Ví dụ bảng **chỉ mang tính giả định**:

| Loại pipeline | Điều kiện mong đợi | Cảnh báo gợi ý | Lý do |
| --- | --- | --- | --- |
| Stream giao dịch giờ cao điểm | Bản ghi đến hầu như mỗi phút | Không có input 5 phút, tiếp diễn 5 phút | Phát hiện nguồn im lặng bất thường |
| Stream thấp lưu lượng ban đêm | Có thể 30 phút không có sự kiện | Dựa trên heartbeat từ hệ nguồn + freshness của dữ liệu cần có | Tránh báo động khi không có giao dịch thật |
| Consumer đơn hàng | Backlog thường dưới 2.000 bản ghi | Backlog cao kéo dài, có xu hướng tăng và tuổi chờ vượt SLO | Phát hiện năng lực xử lý không theo kịp |
| Batch tổng hợp ngày | Commit hoàn thành trước 02:30 | Chưa có run thành công cho kỳ dữ liệu lúc quá deadline | Theo hợp đồng lịch, không theo traffic từng phút |
| Stream cửa sổ 10 phút | Đợi watermark/late data theo hợp đồng | Watermark tiến chậm hoặc output event time cũ | Phát hiện kẹt trạng thái/window |

Nếu nguồn phát một đợt dữ liệu lớn rồi yên lặng theo lịch, backlog sẽ tăng mạnh tức thời. Một cảnh báo chỉ dựa trên `B > threshold` có thể tạo nhiễu. Hãy dùng `for` phù hợp, kiểm tra tuổi chờ, tốc độ xả và lịch burst.

Cần chú ý **cảnh báo phân cấp**: một outage ở broker có thể đồng thời gây lỗi scrape, no-data, sink stale và retry. Gắn cùng nhãn pipeline/source/dependency để nhóm thông báo, giảm paging trùng và ưu tiên cảnh báo phản ánh tác động nghiệp vụ.

## 8. Phân biệt nguyên nhân bằng các tín hiệu liên quan

| Hiện tượng | Khả năng thường gặp | Bước kiểm tra tiếp theo |
| --- | --- | --- |
| Source input = 0, backlog = 0, consumer vẫn sống | Producer/upstream dừng; traffic thấp hợp lệ; filter ở nguồn | Kiểm tra lịch nguồn, producer heartbeat, bảng/source upstream |
| Source input > 0, backlog tăng, sink writes thấp | Consumer chậm, xử lý lỗi, retry, backpressure, sink chậm | Xem consumer lag, CPU/GC, lỗi và thời gian ghi sink |
| Backlog cao nhưng đang giảm đều | Hệ thống đang xả đợt tải lớn | Tính ETA xả backlog, so với SLO |
| Backlog nhỏ, tuổi bản ghi chờ rất cao | Một partition/key kẹt, poison message, blocked retry | Xem tuổi chờ theo partition, DLQ, retry queue |
| Source input > 0, xử lý thành công, sink không có output | Filter hợp lệ, window chưa đóng, lỗi ghi hoặc mất xác nhận | Kiểm tra số bị lọc, watermark, transaction, sink ACK |
| Cả metric biến mất | JVM chết, exporter/scrape lỗi, đổi nhãn | Kiểm tra `up`, service discovery, deploy và giám sát hạ tầng |
| Batch kết thúc “success” nhưng dữ liệu đích thiếu | Không commit đủ, xử lý sai kỳ, mất dữ liệu nguồn | Kiểm tra run metadata, số lượng theo nguồn/đích, phép đối soát |
| Sink vẫn ghi nhưng published event time không tiến | Dữ liệu đến muộn, replay, watermark kẹt | Xem event-time lag, lateness và checkpoint |

Không kết luận chỉ từ một biểu đồ. Xem **chuỗi thời gian trước và sau điểm bắt đầu bất thường**, các thay đổi cấu hình/deploy, trạng thái dependency và log có correlation ID để phân biệt nguyên nhân với hệ quả.

### Backpressure và hàng đợi trong Java

Khi xử lý bằng `ExecutorService`, `BlockingQueue` hoặc pipeline nhiều bước, có thể có **backlog nội bộ** ngoài broker. Số message đã poll khỏi broker chưa chắc đã được commit vào sink. Ví dụ consumer poll nhanh, đưa vào queue nội bộ rồi ghi sink chậm: broker lag có thể thấp nếu offset bị commit quá sớm, nhưng queue nội bộ vẫn tăng và có nguy cơ mất dữ liệu khi crash.

Vì thế cần ghi rõ ranh giới “đã hoàn thành” và quan sát cả:

- Queue depth + tuổi chờ của buffer nội bộ.
- Số task đang thực thi, độ trễ từng stage, tỷ lệ thất bại/retry.
- Lag của consumer group theo checkpoint/offset **được commit an toàn**.
- Thời điểm sink ghi thành công và dữ liệu đích đã thực sự hiện hữu.

Với phép tổng hợp theo trạng thái hoặc cửa sổ thời gian, “chưa ra output” có thể do waiting for watermark hợp lệ; nhưng watermark không tiến lâu hơn kỳ vọng vẫn cần được phát hiện. Không ép ghi cửa sổ chưa hoàn tất chỉ để làm cho metric output có vẻ tươi.

## 9. Runbook khi cảnh báo kích hoạt

Một cảnh báo hữu ích cần có hành động đi kèm; người trực vận hành có thể đi theo trình tự sau:

1. **Xác nhận tác động:** pipeline nào, môi trường nào, dữ liệu hoặc báo cáo nào bị trễ, người dùng có bị ảnh hưởng không? Tính tuổi output và kiểm tra deadline/SLO.
2. **Xác nhận kỳ vọng:** lúc này có phải giờ hoạt động, ngày có batch, mùa vụ ít dữ liệu hay khoảng bảo trì đã biết?
3. **Kiểm tra khả năng quan sát:** exporter, `up`, điểm cuối scrape, clock skew và label còn tồn tại không?
4. **Khoanh vùng chặng lỗi:** so lần cuối có input, backlog/tuổi chờ, processing success, retry/error, lần cuối sink commit, watermark.
5. **Kiểm tra nguyên nhân:** producer/broker, phân quyền secret, mạng, tài nguyên CPU/heap/GC, queue, partition skew, database sink, connection pool, schema lỗi, poison message.
6. **Khôi phục có kiểm soát:** tái kết nối, sửa nguồn, tăng tài nguyên theo giới hạn, giảm tải/backpressure, xử lý poison message hoặc replay theo checkpoint. Tránh commit offset vượt quá dữ liệu thực sự đã xử lý bền vững.
7. **Đối soát:** kiểm tra số bản ghi đầu vào, bản ghi hợp lệ, bản ghi bị lọc, sự kiện duy nhất, tổng hợp đầu ra và tác dụng phụ sau retry/replay.
8. **Đóng sự cố:** kiểm tra backlog hạ, tuổi chờ xuống, output đạt freshness/SLO; ghi nhận nguyên nhân, thời gian phát hiện và cải tiến cảnh báo.

Khi tăng số worker để xả backlog, cần xác nhận sink có đủ năng lực, quota và chính sách retry; tăng concurrency không luôn giải quyết được nghẽn nằm ở database hoặc một partition đơn. Với exactly-once/idempotency, chỉ replay hoặc thay đổi checkpoint theo quy trình bảo đảm dữ liệu không bị mất hay đếm đôi.

Một cảnh báo gửi đi nên có **pipeline, env, độ lệch hiện tại, ngưỡng, thời gian bắt đầu, liên kết dashboard và liên kết runbook**. Không đính kèm payload khách hàng, token hoặc secret kết nối vào thông báo.

## 10. Kiểm chứng cảnh báo trước khi đưa vào vận hành

Cảnh báo là một phần chức năng cần test, không chỉ copy quy tắc rồi chờ lỗi thật. Có thể làm thử với dữ liệu giả, môi trường staging và đồng hồ kiểm soát được.

| Kịch bản kiểm thử | Cách mô phỏng | Kết quả mong đợi |
| --- | --- | --- |
| Im lặng bất thường | Dừng producer trong thời gian được kỳ vọng có dữ liệu | No-data firing sau ngưỡng + `for` |
| Im lặng hợp lệ | Chạy ở khung giờ không có traffic theo lịch | Không paging sai |
| Hệ giám sát mất metric | Tắt exporter hoặc đổi selector thử nghiệm | Cảnh báo mất tín hiệu hoạt động, không che lỗi |
| Consumer chậm hơn producer | Giảm năng lực xử lý trong khi tiếp tục phát input | Backlog tăng, tuổi chờ và output freshness trễ |
| Burst ngắn | Phát nhanh một lô rồi để consumer xả kịp | Không báo động nếu vẫn trong SLO |
| Một partition bị kẹt | Dừng xử lý partition có traffic | Cảnh báo partition/tuổi chờ nếu có policy theo partition |
| Sink không xác nhận commit | Giả lỗi ghi hoặc timeout | Source có input nhưng sink freshness không tiến; retry có giới hạn |
| Lọc hết dữ liệu đúng quy tắc | Đưa toàn bản ghi không phù hợp điều kiện | Không nhầm sink không có output thành lỗi nghiệp vụ |
| Batch trễ deadline | Không phát tín hiệu run thành công cho kỳ dữ liệu | Cảnh báo quá deadline |
| Restart/rebalance | Restart worker hoặc tái phân phối partition | Counter reset không làm cảnh báo sai kéo dài |
| Replay và retry | Phát lại cùng event ID sau lỗi | Tổng hợp và tác dụng phụ nghiệp vụ không bị tăng trùng |

### Ví dụ kiểm thử lớp tín hiệu Java

Để kiểm tra thời điểm cập nhật các mốc mà không phụ thuộc giờ hệ thống, dùng `Clock.fixed`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class PipelineSignalsTest {
    @Test
    void sourceAndSinkTimestampsReflectDifferentMilestones() {
        Clock fixed = Clock.fixed(
                Instant.parse("2026-01-15T10:00:00Z"),
                ZoneOffset.UTC);
        PipelineSignals metrics = new PipelineSignals(fixed);

        assertEquals(0L, metrics.snapshot().lastSourceRecordEpochSeconds());
        assertEquals(0L, metrics.snapshot().lastSinkCommitEpochSeconds());

        metrics.onSourceRecordReceived();
        assertEquals(
                fixed.instant().getEpochSecond(),
                metrics.snapshot().lastSourceRecordEpochSeconds());
        assertEquals(0L, metrics.snapshot().lastSinkCommitEpochSeconds());

        metrics.onSinkCommitSucceeded(1);
        assertEquals(
                fixed.instant().getEpochSecond(),
                metrics.snapshot().lastSinkCommitEpochSeconds());
        assertEquals(1L, metrics.snapshot().sourceReceivedTotal());
        assertEquals(1L, metrics.snapshot().sinkCommittedRecordsTotal());
    }
}
~~~

Test này chứng minh **thời điểm instrumentation** ở mức đơn vị; nó chưa chứng minh rule Prometheus hoạt động với giá trị scrape thật. Cần kiểm thử thêm bằng môi trường giám sát: tạo series, áp dụng rule, chờ khoảng đánh giá thích hợp, kiểm tra trạng thái **pending → firing → resolved**, cùng kịch bản metric biến mất và đường cảnh báo đến người trực. Với pipeline dùng Kafka, database hoặc scheduler thật, nên có integration test xác nhận các con số mang đúng ý nghĩa sau commit/ACK.

## 11. Bài tập vận dụng

**Bài tập 1 — xác định tín hiệu.** Với pipeline streaming đọc broker, chuẩn hóa đơn hàng, lọc bản ghi lỗi và ghi tổng hợp theo cửa sổ 10 phút, vẽ các điểm cần đo: input, filtered, processed, backlog, watermark, sink commit, event time mới nhất đã xuất bản. Giải thích vì sao `input - output` không bằng backlog.

**Bài tập 2 — điều chỉnh chính sách.** Giả sử stream A phát 100 sự kiện/phút ban ngày nhưng không phát ban đêm; stream B chỉ có 1 sự kiện mỗi 30 phút; batch C chạy lúc 02:00. Đặt điều kiện cảnh báo no-data phù hợp cho cả ba, bao gồm lịch hoạt động, timeout và cách xử lý metric mất tích.

**Bài tập 3 — tính backlog.** Bắt đầu với 1.800 bản ghi tồn, nguồn 120 bản ghi/giây, consumer xử lý 100 bản ghi/giây. Tính backlog sau 10 phút. Sau đó nâng xử lý lên 150 bản ghi/giây và giữ nguồn 120 bản ghi/giây; ước tính thời gian xả với giả định tốc độ không đổi. Thảo luận yếu tố làm xấp xỉ khác thực tế.

**Bài tập 4 — viết và kiểm thử cảnh báo.** Sử dụng Prometheus hoặc công cụ tương đương để mô phỏng pipeline im lặng, backlog tăng, exporter mất metric và batch trễ deadline. Lưu timeline lúc rule chuyển pending/firing, độ trễ phát hiện và nguyên nhân false positive nếu có.

**Bài tập 5 — runbook.** Viết runbook một trang cho trường hợp Kafka consumer lag tăng, output sink stale nhưng JVM vẫn healthy. Nêu các bước khoanh vùng, khôi phục, đối soát dữ liệu và xác nhận rằng replay không làm tăng số lượng/tác dụng phụ.

**Tiêu chí đạt:** Người học biết tách **no-data**, **backlog**, **output freshness** và **health**; đo đúng tại ranh giới source/processor/sink; đặt ngưỡng theo kỳ vọng và SLO; thiết kế cảnh báo phát hiện cả metric mất tích; diễn giải được kết quả trên batch, streaming và xử lý phân tán; có runbook và kiểm thử xác nhận cảnh báo giúp tìm đúng sự cố mà không tạo nhiễu quá mức.
