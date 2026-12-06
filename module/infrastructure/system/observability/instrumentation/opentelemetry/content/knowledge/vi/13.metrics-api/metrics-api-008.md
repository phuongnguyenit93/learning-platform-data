# Phân biệt ghi biến thiên với quan sát tổng tích lũy trong callback

Khi ghi một metric đếm sự kiện, OpenTelemetry Java cho phép ứng dụng cập nhật giá trị ngay lúc sự kiện xảy ra hoặc đọc tổng hiện có qua callback khi SDK thu thập metrics. Hai cách này có vẻ giống nhau vì đều có thể tạo ra một Counter, nhưng giá trị truyền vào API mang ý nghĩa khác nhau:

- Với **Counter đồng bộ**, ứng dụng ghi phần thay đổi phát sinh kể từ lần gọi trước, chẳng hạn `add(1)` khi hoàn tất một job hoặc `add(batchSize)` khi xử lý xong một batch.
- Với **ObservableCounter**, callback ghi tổng tích lũy hiện tại do nguồn dữ liệu quản lý, chẳng hạn tổng số job đã hoàn tất kể từ khi bộ đếm bắt đầu.

Phân biệt hai cách ghi này là điều kiện để SDK và backend tính đúng delta, cumulative value, rate và tổng số sự kiện. Nếu gửi tổng tích lũy vào Counter đồng bộ ở mỗi lần collection, dữ liệu sẽ bị cộng lặp. Nếu gửi phần biến thiên vào ObservableCounter, SDK có thể hiểu mỗi phần biến thiên là một tổng mới và diễn giải sai chuỗi số liệu.

## 1. Hai cách diễn đạt cùng một đại lượng

Giả sử một worker runtime đã hoàn tất tổng cộng 100 job ở lần quan sát thứ nhất, 120 job ở lần thứ hai và 145 job ở lần thứ ba.

Có thể đưa thông tin này vào OpenTelemetry theo hai cách:

1. **Ghi biến thiên:** khi job hoàn tất, ứng dụng gọi Counter với số job vừa hoàn tất. Các lần gọi lần lượt có thể là `add(100)`, `add(20)` và `add(25)` nếu đang mô phỏng ba khoảng thời gian.
2. **Quan sát tổng tích lũy:** callback đọc giá trị hiện tại từ nguồn và ghi lần lượt `100`, `120`, `145`.

```mermaid
flowchart TD
    A[Sự kiện job hoàn tất] --> B{Ứng dụng nhận được từng biến thiên?}
    B -->|Có| C[Counter.add(delta)]
    B -->|Không, nguồn có sẵn tổng hiện tại| D[ObservableCounter callback]
    C --> E[SDK aggregation]
    D --> E
    E --> F[MetricReader / Exporter]
    F --> G[Collector / Backend]
```

Hai đường có thể mô tả cùng một đại lượng nghiệp vụ, nhưng không thể dùng cùng một quy tắc ghi. Chọn đường theo nguồn dữ liệu: ứng dụng kiểm soát từng sự kiện thì ghi biến thiên; một thư viện hoặc runtime đã giữ bộ đếm tích lũy thì đọc tổng trong callback.

## 2. Counter đồng bộ nhận phần biến thiên

`Counter` là synchronous instrument có ngữ nghĩa tăng đơn điệu. Mỗi lần gọi `add()` cung cấp số lượng sự kiện mới phát sinh kể từ lần ghi trước. SDK cộng các lần ghi đó thành tổng của chuỗi thời gian.

```java
LongCounter completedJobs = meter.counterBuilder("app.jobs.completed")
    .ofLongs()
    .setDescription("Number of jobs completed")
    .setUnit("{job}")
    .build();

// Gọi đúng lúc một job hoàn tất.
completedJobs.add(1);
```

Nếu một batch hoàn tất 25 job, có thể ghi một lần với biến thiên 25:

```java
completedJobs.add(batch.completedCount());
```

Giá trị truyền vào là số job vừa hoàn tất trong batch đó, không phải tổng số job đã hoàn tất từ lúc ứng dụng khởi động. Nếu tổng tích lũy hiện tại của runtime là 145, không gọi `completedJobs.add(145)` ở mỗi chu kỳ đọc.

### Khi nào dùng Counter đồng bộ?

Counter đồng bộ phù hợp khi code nhận biết sự kiện hoặc phần thay đổi tại thời điểm nó xảy ra:

- Một đơn hàng được tạo thành công.
- Một message được xử lý xong.
- Một lần retry được thực hiện.
- Một batch gồm một số lượng bản ghi đã hoàn tất.
- Một lần gọi API được tính vào tổng request.

Ưu điểm là ứng dụng không cần duy trì thêm một bộ đếm riêng chỉ để phục vụ callback. Instrument được cập nhật tại nơi nghiệp vụ xảy ra, còn SDK quản lý aggregation và xuất dữ liệu.

## 3. ObservableCounter callback ghi tổng tích lũy

`ObservableCounter` là asynchronous instrument. SDK gọi callback khi thu thập metrics; callback đọc tổng hiện tại từ nguồn và ghi observation bằng `record()`.

```java
ObservableLongCounter runtimeCompletedJobs = meter
    .counterBuilder("runtime.jobs.completed")
    .ofLongs()
    .setDescription("Cumulative jobs completed by the worker runtime")
    .setUnit("{job}")
    .buildWithCallback(measurement -> {
        long total = workerRuntime.completedJobCount();
        measurement.record(total);
    });
```

Trong ví dụ, `workerRuntime.completedJobCount()` phải trả về tổng tích lũy hiện tại của runtime. Callback không tính hiệu với lần đọc trước và không chỉ ghi số job mới kể từ lần collection trước. SDK nhận các observation tích lũy rồi áp dụng aggregation/temporality phù hợp với pipeline xuất.

Nếu nguồn bên ngoài đã có bộ đếm tích lũy, ObservableCounter giúp đưa giá trị đó vào OpenTelemetry mà không phải chuyển từng sự kiện của thư viện thành lệnh `add()`. Đây là lựa chọn phù hợp cho MBean, runtime, client thư viện hoặc hệ thống chỉ cung cấp snapshot của tổng số sự kiện.

### Callback chỉ quan sát, không cập nhật bộ đếm nguồn

Callback nên đọc giá trị từ nguồn dữ liệu và ghi observation. Không tăng bộ đếm nguồn trong callback, vì callback được gọi theo chu kỳ collection chứ không phải theo sự kiện nghiệp vụ.

```java
// Đúng: đọc tổng hiện tại.
measurement.record(workerRuntime.completedJobCount());

// Sai: tăng nguồn mỗi lần SDK thu thập metrics.
measurement.record(workerRuntime.incrementAndGetCompletedJobs());
```

Nếu callback tự tăng bộ đếm, chỉ riêng việc SDK thu thập metrics đã làm thay đổi đại lượng nghiệp vụ. Tần suất collection khi đó sẽ làm thay đổi kết quả đo, và số liệu không còn phản ánh số job thực sự hoàn tất.

## 4. Cùng một chuỗi sự kiện, hai cách ghi tương đương

Giả sử tổng số job hoàn tất tăng như sau:

| Lần quan sát | Tổng tích lũy ở nguồn | Biến thiên từ lần trước |
|---|---:|---:|
| T1 | 100 | 100 kể từ khi bắt đầu chuỗi |
| T2 | 120 | 20 |
| T3 | 145 | 25 |

Với Counter đồng bộ, ứng dụng ghi các biến thiên `100`, `20`, `25` tại thời điểm tương ứng. Với ObservableCounter, callback ghi tổng `100`, `120`, `145` ở các lần collection.

Tùy metric reader/exporter, dữ liệu có thể được xuất theo cumulative temporality hoặc delta temporality. Về khái niệm:

| Lần xuất | Cumulative value | Delta value |
|---|---:|---:|
| T1 | 100 | 100 |
| T2 | 120 | 20 |
| T3 | 145 | 25 |

Với dữ liệu cumulative, điểm dữ liệu biểu diễn tổng từ thời điểm bắt đầu của chuỗi tới thời điểm hiện tại. Với dữ liệu delta, điểm dữ liệu biểu diễn phần thay đổi trong một khoảng thời gian. API ghi đồng bộ và callback bất đồng bộ vẫn giữ ý nghĩa riêng của chúng; lựa chọn temporality ở SDK/exporter không làm thay đổi việc Counter nhận delta còn ObservableCounter nhận tổng tích lũy.

## 5. Không cộng lại tổng tích lũy bằng Counter

Một lỗi thường gặp là đọc tổng hiện tại của nguồn rồi cộng nó vào Counter mỗi lần polling:

```java
// Sai: total là tổng từ lúc runtime bắt đầu.
long total = workerRuntime.completedJobCount();
completedJobs.add(total);
```

Nếu các lần đọc trả về `100`, `120`, `145`, Counter đồng bộ sẽ cộng thành `365`, trong khi tổng thật là `145`. Counter hiểu mỗi giá trị là phần mới phát sinh, nên các tổng cũ bị cộng lại.

Nếu bắt buộc phải dùng Counter đồng bộ với nguồn chỉ cung cấp tổng tích lũy, ứng dụng phải tự quản lý snapshot trước đó và chỉ ghi phần chênh lệch hợp lệ:

```java
AtomicLong previousTotal = new AtomicLong(0);

void observeRuntimeTotal() {
    long currentTotal = workerRuntime.completedJobCount();
    long previous = previousTotal.getAndSet(currentTotal);

    if (currentTotal >= previous) {
        completedJobs.add(currentTotal - previous);
    } else {
        // Nguồn đã reset hoặc thay đổi bất thường; xử lý theo chính sách reset.
        handleCounterReset(previous, currentTotal);
    }
}
```

Đây là phương án chuyển đổi thủ công và phải tự xử lý concurrency, lần đọc đầu, reset và mất khoảng thời gian giữa các lần polling. Nếu nguồn đã có API trả về tổng tích lũy và mục tiêu là quan sát nó, ObservableCounter thường đơn giản và ít rủi ro hơn.

## 6. Không ghi biến thiên vào ObservableCounter

Một lỗi đối xứng là callback tính delta rồi ghi delta như thể đó là tổng:

```java
// Sai: callback chỉ ghi phần thay đổi kể từ lần collection trước.
long delta = currentTotal - previousTotal;
measurement.record(delta);
```

ObservableCounter có ngữ nghĩa monotonic cumulative. Callback phải ghi tổng hiện tại của mỗi chuỗi thuộc tính. Nếu callback lần lượt ghi `100`, `20`, `25`, SDK có thể diễn giải đây là một bộ đếm bị giảm từ 100 xuống 20 rồi tăng lên 25, chứ không hiểu đó là ba delta liên tiếp.

Hãy để SDK thực hiện chuyển đổi temporality từ các observation tích lũy theo cấu hình reader/exporter. Không tự tính delta trong callback trừ khi instrument được thiết kế theo ngữ nghĩa khác và API tương ứng được chọn.

## 7. Chọn ObservableUpDownCounter khi tổng có thể tăng và giảm

Không phải mọi snapshot đều là bộ đếm tích lũy tăng đơn điệu. Ví dụ số request đang hoạt động, số connection đang mở hoặc số task đang chờ có thể tăng rồi giảm. Nếu nguồn cung cấp giá trị tổng hiện tại qua callback và đại lượng có thể giảm, `ObservableUpDownCounter` thường phù hợp hơn `ObservableCounter`.

```java
ObservableLongUpDownCounter activeConnections = meter
    .upDownCounterBuilder("db.client.connections.active")
    .ofLongs()
    .setDescription("Current number of active database connections")
    .setUnit("{connection}")
    .buildWithCallback(measurement ->
        measurement.record(connectionPool.getActiveConnections()));
```

Callback ghi số connection hiện tại. Giá trị có thể là 12 ở lần đọc đầu, 15 ở lần sau và 9 ở lần tiếp theo. Điều đó hợp lệ với một tổng không đơn điệu. Không dùng ObservableCounter cho đại lượng có thể giảm như vậy.

## 8. Chọn ObservableGauge khi chỉ cần giá trị quan sát

Một số snapshot không mang ngữ nghĩa tổng có thể cộng qua các instance. Ví dụ tỷ lệ heap utilization, nhiệt độ hoặc giá trị trạng thái riêng lẻ. Với những đại lượng này, `ObservableGauge` phù hợp hơn.

```java
ObservableDoubleGauge heapUtilization = meter
    .gaugeBuilder("jvm.memory.heap.utilization")
    .ofDoubles()
    .setUnit("1")
    .buildWithCallback(measurement -> {
        MemoryUsage usage = memoryMxBean.getHeapMemoryUsage();
        if (usage.getMax() > 0) {
            measurement.record((double) usage.getUsed() / usage.getMax());
        }
    });
```

Gauge ghi giá trị quan sát tại thời điểm collection. Không có quy tắc cộng dồn như Counter. Nếu backend tổng hợp dữ liệu từ nhiều JVM, cần chọn phép tổng hợp có ý nghĩa cho đại lượng đó; không cộng tỷ lệ heap của nhiều instance rồi gọi kết quả là heap utilization toàn service.

## 9. Mỗi tập attributes là một chuỗi tích lũy riêng

ObservableCounter có thể ghi nhiều observations với các tập attributes khác nhau. Mỗi tập attributes xác định một chuỗi metric riêng và cần duy trì tổng tích lũy nhất quán cho chuỗi đó.

```java
AttributeKey<String> queueKey = AttributeKey.stringKey("queue.name");

ObservableLongCounter completedByQueue = meter
    .counterBuilder("worker.jobs.completed")
    .ofLongs()
    .buildWithCallback(measurement -> {
        measurement.record(queueA.completedTotal(),
            Attributes.of(queueKey, "priority"));
        measurement.record(queueB.completedTotal(),
            Attributes.of(queueKey, "standard"));
    });
```

Ở mỗi lần callback, giá trị cho `priority` phải là tổng tích lũy của queue đó; giá trị cho `standard` phải là tổng tích lũy của queue còn lại. Không thay đổi ý nghĩa một attribute set giữa các lần collection, chẳng hạn lần trước ghi tổng của queue A nhưng lần sau ghi tổng của queue B dưới cùng `queue.name`.

Attributes cần có số lượng giá trị giới hạn. Không dùng job ID, request ID hoặc user ID làm attribute của metric vì mỗi giá trị có thể tạo một chuỗi thời gian mới. Nếu một queue bị xóa hoặc một nguồn ngừng tồn tại, cần hiểu cách SDK/backend xử lý chuỗi không còn được quan sát và tránh tạo lại cùng identity với một bộ đếm mới mà không có quy tắc reset rõ ràng.

## 10. Reset, restart và tính đơn điệu

ObservableCounter yêu cầu tổng quan sát tăng đơn điệu trong vòng đời của một chuỗi. Nguồn dữ liệu có thể reset khi runtime khởi động lại, MBean được tạo lại hoặc bộ đếm bị đặt về 0. Nếu callback trả về giá trị thấp hơn lần trước, chuỗi đã thay đổi vòng đời hoặc nguồn không còn tuân theo ngữ nghĩa monotonic.

Các tình huống cần phân biệt:

- **Process restart:** thường tạo một vòng đời service instance mới. Resource như `service.instance.id` và start time mới giúp backend phân biệt chuỗi mới với chuỗi cũ.
- **Nguồn counter reset trong cùng process:** cần xác định API nguồn có cung cấp reset/start time hay không và SDK/exporter/backend diễn giải reset như thế nào.
- **Nguồn tạm thời không đọc được:** không trả về 0 như thể tổng đã reset nếu thực tế chỉ là lỗi đọc. Cần ghi nhận lỗi và giữ chính sách quan sát phù hợp.
- **Đổi attributes:** một bộ attributes mới tạo chuỗi riêng; không dùng thay đổi attributes để che giấu việc reset của cùng một chuỗi logic.

Không tự ép giá trị giảm thành giá trị cũ hoặc cộng bù tùy tiện nếu chưa hiểu nguồn reset. Cách xử lý phải giữ được tính đúng của start time, temporality và identity của chuỗi. Nếu nguồn không bảo đảm bộ đếm tăng đơn điệu, hãy chọn instrument có ngữ nghĩa phù hợp hơn.

## 11. Callback phải nhẹ, an toàn khi đọc và không gây side effect

SDK gọi callback trong quá trình collection. Callback nên đọc snapshot từ nguồn nhanh và ổn định:

- Dùng API đọc trạng thái có thời gian phản hồi dự đoán được.
- Nếu nguồn được cập nhật đồng thời, dùng cơ chế thread-safe như atomic hoặc snapshot nhất quán.
- Không gọi API làm tăng counter, tạo job hoặc thay đổi trạng thái nghiệp vụ.
- Không gọi database hoặc dịch vụ mạng chậm chỉ để lấy tổng nếu có thể dùng snapshot được cập nhật riêng.
- Giữ tên và attributes ổn định giữa các lần collection.
- Không tạo instrument hoặc đăng ký callback mới bên trong callback.

Ví dụ với `AtomicLong`:

```java
AtomicLong completedTotal = new AtomicLong();

// Tại nơi job thực sự hoàn tất:
void onJobCompleted() {
    completedTotal.incrementAndGet();
}

// Callback chỉ đọc tổng tích lũy:
ObservableLongCounter completed = meter.counterBuilder("jobs.completed")
    .ofLongs()
    .buildWithCallback(measurement ->
        measurement.record(completedTotal.get()));
```

Nếu ứng dụng tự kiểm soát sự kiện hoàn tất, một Counter đồng bộ được tăng trực tiếp tại `onJobCompleted()` thường đơn giản hơn. Ví dụ ObservableCounter trên phù hợp khi cần minh họa một nguồn tích lũy có sẵn hoặc một adapter phải đọc snapshot. Không nên duy trì `AtomicLong` chỉ để thay thế một Counter đồng bộ không có yêu cầu tích hợp nào khác.

## 12. So sánh cách ghi và cách xuất

| Khía cạnh | Counter đồng bộ | ObservableCounter |
|---|---|---|
| Thời điểm ghi | Khi sự kiện xảy ra | Khi SDK gọi callback để collection |
| Giá trị API nhận | Phần biến thiên mới phát sinh | Tổng tích lũy hiện tại |
| Ai quản lý tổng nguồn | SDK aggregation cộng các lần `add()` | Nguồn dữ liệu bên ngoài duy trì tổng; callback đọc nó |
| Callback | Không cần | Có |
| Cách xử lý delta/cumulative khi export | Reader/exporter áp dụng temporality cho aggregation | SDK chuyển từ observation tích lũy theo temporality đã chọn |
| Phù hợp với | Code kiểm soát từng sự kiện | Runtime/thư viện chỉ cung cấp tổng hiện tại |
| Lỗi điển hình | Cộng lại tổng snapshot ở mỗi lần đọc | Ghi delta thay vì tổng tích lũy trong callback |

API instrument và temporality xuất là hai lớp khác nhau. Counter đồng bộ nhận biến thiên từng lần gọi; ObservableCounter nhận tổng tích lũy mỗi lần callback. Sau đó SDK có thể xuất cumulative hoặc delta theo cấu hình và khả năng của reader/exporter. Không thay đổi ý nghĩa đầu vào chỉ vì backend đang mong đợi một temporality khác.

## 13. Ví dụ lựa chọn trong ứng dụng Spring Boot

Giả sử ứng dụng có một thư viện worker cung cấp `completedJobCount()` là tổng số job đã hoàn tất kể từ khi worker runtime khởi động. Ứng dụng không nhận callback cho từng job, nhưng có thể đọc tổng hiện tại. ObservableCounter phù hợp:

```java
@Component
public class WorkerRuntimeMetrics {
    private final ObservableLongCounter completedJobs;

    public WorkerRuntimeMetrics(
            OpenTelemetry openTelemetry,
            WorkerRuntime workerRuntime) {
        Meter meter = openTelemetry.getMeter("com.example.worker");

        this.completedJobs = meter.counterBuilder("worker.jobs.completed")
            .ofLongs()
            .setDescription("Cumulative jobs completed by worker runtime")
            .setUnit("{job}")
            .buildWithCallback(measurement ->
                measurement.record(workerRuntime.completedJobCount()));
    }
}
```

Nếu ứng dụng kiểm soát từng lần hoàn tất job, hãy dùng Counter đồng bộ:

```java
@Component
public class JobMetrics {
    private final LongCounter completedJobs;

    public JobMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter("com.example.worker");
        this.completedJobs = meter.counterBuilder("worker.jobs.completed")
            .ofLongs()
            .setUnit("{job}")
            .build();
    }

    public void onCompleted() {
        completedJobs.add(1);
    }
}
```

Hai ví dụ là hai cách tích hợp thay thế nhau cho cùng một ý nghĩa metric. Không bật cả hai cùng xuất cùng tên, cùng Resource và cùng attributes vào một pipeline nếu chúng cùng phản ánh một tập job; dữ liệu sẽ bị trùng hoặc khó phân biệt nguồn.

## 14. Kiểm tra tính đúng của số liệu

Một bài kiểm tra nhỏ có thể xác nhận callback và Counter đồng bộ đang dùng đúng ngữ nghĩa:

1. Khởi tạo tổng nguồn bằng 0.
2. Hoàn tất 10 job và xác nhận Counter đồng bộ nhận tổng biến thiên là 10, hoặc callback đọc tổng tích lũy là 10.
3. Hoàn tất thêm 4 job; Counter đồng bộ ghi thêm 4, ObservableCounter callback ghi tổng 14.
4. Thu thập metrics nhiều lần mà không có job mới; Counter không nhận thêm `add()`, ObservableCounter tiếp tục quan sát tổng 14.
5. Hoàn tất thêm 3 job; biến thiên mới là 3 và tổng quan sát mới là 17.
6. Kiểm tra metric export ở cả cumulative và delta temporality nếu pipeline hỗ trợ, xác nhận kết quả phù hợp với cấu hình.
7. Thử reset/restart nguồn trong môi trường kiểm thử và xác nhận start time/instance identity được xử lý đúng.
8. Kiểm tra callback không thay đổi counter nguồn và không tạo side effect.

Ví dụ bảng kết quả mong đợi về mặt khái niệm:

| Sự kiện | Counter đồng bộ nhận | ObservableCounter callback đọc |
|---|---:|---:|
| 10 job hoàn tất | `add(10)` | `record(10)` |
| Không có job mới, collection tiếp theo | Không gọi `add()` | `record(10)` |
| 4 job hoàn tất | `add(4)` | `record(14)` |
| Không có job mới, collection tiếp theo | Không gọi `add()` | `record(14)` |
| 3 job hoàn tất | `add(3)` | `record(17)` |

Với cumulative temporality, tổng được biểu diễn tăng từ 10 lên 14 rồi 17. Với delta temporality, các khoảng có biến thiên tương ứng 10, 4 và 3; các lần collection không có sự kiện mới có delta bằng 0 hoặc không tạo điểm dữ liệu tùy hành vi aggregation/exporter. Hãy kiểm tra theo SDK và exporter đang dùng.

## 15. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Gọi `Counter.add(total)` ở mỗi lần polling | Tổng bị cộng lặp | Dùng ObservableCounter hoặc tự tính delta đúng cách |
| Callback ghi `deltaSinceLastRead` vào ObservableCounter | Observation có thể giảm và sai ngữ nghĩa monotonic | Ghi tổng tích lũy hiện tại |
| Callback tăng bộ đếm nguồn | Tần suất collection làm thay đổi số liệu | Callback chỉ đọc snapshot, không có side effect |
| Dùng ObservableCounter cho số lượng có thể giảm | Vi phạm ngữ nghĩa tăng đơn điệu | Dùng ObservableUpDownCounter hoặc ObservableGauge |
| Dùng ObservableGauge cho tổng sự kiện tích lũy | Không thể hiện đúng ngữ nghĩa sum monotonic | Dùng ObservableCounter |
| Đọc nguồn chậm trong callback | Collection bị kéo dài hoặc timeout | Dùng snapshot/cache được cập nhật riêng |
| Một attribute set đổi sang nguồn khác | Chuỗi metric mất tính liên tục về ý nghĩa | Giữ identity ổn định hoặc tạo chuỗi mới có chủ đích |
| Nguồn reset nhưng không xử lý start time | Delta/rate có thể sai hoặc bị hiểu là giảm bất thường | Xác định reset semantics và instance identity |
| Cùng một đại lượng được xuất qua cả hai cách | Dữ liệu trùng hoặc bị cộng gộp sai | Chọn một nguồn có thẩm quyền cho metric đó |

## 16. Quy trình chọn cách ghi

Trước khi tạo instrument, hãy trả lời các câu hỏi:

1. Ứng dụng có nhận biết từng sự kiện hoặc phần thay đổi không?
2. Nếu có, có thể gọi `add(delta)` ngay tại nơi sự kiện xảy ra không?
3. Nếu không, nguồn có cung cấp một tổng tích lũy tăng đơn điệu không?
4. Nguồn có thể reset hoặc giảm trong cùng vòng đời không?
5. Giá trị là tổng có thể cộng qua các instance hay chỉ là trạng thái hiện tại?
6. Attributes có xác định một chuỗi tích lũy ổn định không?
7. Reader/exporter đang xuất cumulative hay delta temporality?
8. Callback có thể đọc snapshot nhanh, thread-safe và không gây side effect không?

Nếu ứng dụng kiểm soát sự kiện, chọn Counter đồng bộ và ghi phần biến thiên. Nếu nguồn bên ngoài chỉ cung cấp tổng tích lũy, chọn ObservableCounter và ghi tổng đó trong callback. Nếu snapshot có thể tăng/giảm, xem xét ObservableUpDownCounter; nếu chỉ là giá trị hiện tại không mang ngữ nghĩa tổng, dùng ObservableGauge.

## 17. Nguyên tắc thiết kế

Counter đồng bộ nhận phần thay đổi phát sinh tại thời điểm sự kiện xảy ra. ObservableCounter callback ghi tổng tích lũy hiện tại mà nguồn đã duy trì. SDK và metric reader/exporter xử lý aggregation cùng temporality sau đó; ứng dụng không nên đảo ngược hai ý nghĩa này để phù hợp với cách backend xuất dữ liệu.

Chọn Counter khi code kiểm soát từng sự kiện; chọn ObservableCounter khi cần quan sát một bộ đếm tích lũy có sẵn. Giữ callback chỉ đọc, bảo đảm tổng tăng đơn điệu cho từng attribute set, xử lý reset theo vòng đời nguồn và kiểm tra cả cumulative lẫn delta output. Khi phân biệt rõ biến thiên với tổng tích lũy, metrics sẽ phản ánh đúng số sự kiện và không bị đếm lặp theo chu kỳ collection.
