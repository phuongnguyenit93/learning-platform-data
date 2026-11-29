# Phân biệt thông lượng xử lý với tốc độ công bố đầu ra

## 1. Hai câu hỏi hiệu năng không giống nhau

Trong module **DATA_PROCESSING**, pipeline dữ liệu có thể gồm **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** bằng Java Collections và Stream API. Khi đánh giá hiệu năng, ta cần phân biệt hai câu hỏi:

1. **Pipeline xử lý được bao nhiêu dữ liệu trong một khoảng thời gian?** Đây là câu hỏi về **thông lượng xử lý** (*processing throughput*).
2. **Người dùng hoặc hệ thống tiếp nhận nhìn thấy bao nhiêu kết quả được công bố trong khoảng thời gian đó?** Đây là câu hỏi về **tốc độ công bố đầu ra** (*output publication rate*, cũng có thể gọi là *emission rate* hoặc *sink output rate*, tùy ranh giới đo).

Chúng **không phải cùng một phép đo**. Pipeline có thể xử lý 200 giao dịch/giây nhưng chỉ công bố 6 bản ghi tổng hợp mỗi phút; điều đó hoàn toàn hợp lý nếu nghiệp vụ yêu cầu **một kết quả cho mỗi khu vực sau khi chốt cửa sổ một phút**. Ngược lại, một phép `flatMap` có thể tạo nhiều kết quả từ một bản ghi đầu vào, khiến tốc độ bản ghi đầu ra **cao hơn** thông lượng bản ghi đầu vào.

Điểm quan trọng là phải định nghĩa **đơn vị đếm, khoảng thời gian quan sát, thời điểm được coi là “xử lý xong” và thời điểm được coi là “đã công bố”**. Nếu chưa thống nhất bốn yếu tố này, so sánh hai con số trên dashboard dễ dẫn đến quyết định sai.

### Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt `input rate`, `processing throughput`, `result production rate`, `publication rate` và `end-to-end latency`.
- Giải thích tác động của `filter`, `flatMap`, `groupingBy`, join, batching và window đến số lượng bản ghi đầu ra.
- Thiết kế metric để nhận ra nghẽn ở **giai đoạn xử lý** hay **giai đoạn công bố/ghi sink**.
- Đo hai tốc độ bằng Java, có phân biệt bản ghi đã xử lý, bản ghi bị loại và kết quả được sink xác nhận.
- Kiểm chứng trong **batch, streaming và hệ thống phân tán**, kể cả retry, trùng lặp, backpressure và dữ liệu đến trễ.

## 2. Định nghĩa metric và đơn vị đo

Giả sử quan sát hệ thống trong khoảng thời gian `[t1, t2)` có độ dài `Δt` tính bằng giây. Với các bộ đếm tích lũy (*cumulative counters*), dùng phần tăng của bộ đếm trong khoảng đó:

\[
\text{processing throughput}
=\frac{\Delta\,\text{handled input records}}{\Delta t}
\quad\text{(input records/second)}
\]

\[
\text{publication rate}
=\frac{\Delta\,\text{acknowledged output records}}{\Delta t}
\quad\text{(output records/second)}
\]

Đây là **hai loại bản ghi khác nhau**. Cần ghi đơn vị cụ thể, ví dụ `source-record/s` và `published-aggregate/s`, không chỉ ghi chung chung `records/s`.

| Metric | Câu hỏi | Đơn vị gợi ý |
| --- | --- | --- |
| **Input arrival rate** | Có bao nhiêu bản ghi đến hoặc được nhận? | `source-record/s` |
| **Processing throughput** | Có bao nhiêu bản ghi đầu vào đã được xử lý đến trạng thái thành công hoặc bị loại theo chính sách? | `handled-source-record/s` |
| **Valid/accepted rate** | Bao nhiêu bản ghi hợp lệ đi tiếp sau kiểm tra? | `accepted-record/s` |
| **Result production rate** | Sau lọc, join, gom nhóm và window, có bao nhiêu kết quả sẵn sàng để ghi? | `result-record/s` |
| **Publication attempt rate** | Có bao nhiêu lần thử gửi kết quả tới sink? | `send-attempt/s` |
| **Acknowledged publication rate** | Có bao nhiêu bản ghi đầu ra được sink xác nhận ở mức đã quy định? | `acknowledged-output-record/s` |
| **Publication batch rate** | Có bao nhiêu lần gửi một lô đầu ra? | `batches/s` |
| **Published bytes rate** | Hệ thống công bố bao nhiêu byte dữ liệu? | `bytes/s` |

**Từ “xử lý xong” cần có hợp đồng rõ ràng.** Ví dụ, một bản ghi không hợp lệ nhưng đã được kiểm tra và đưa vào luồng lỗi có thể được tính là *handled*, không phải *accepted*. Một tác vụ đang xử lý dở, bị timeout hoặc thất bại chưa chắc được tính là xử lý thành công. Đừng dùng số lần hàm `map` được gọi để đại diện cho số sự kiện nghiệp vụ cuối cùng đã hoàn thành.

Tương tự, **“đã công bố” không nên đồng nghĩa chỉ gọi hàm `send()`**. Lời gọi gửi đi, được buffer, được broker xác nhận, được database commit và được người dùng nhìn thấy là những mốc khác nhau. Hãy chọn và đặt tên ranh giới đo chính xác.

### Quan hệ với độ trễ

Thông lượng và tốc độ công bố là các phép đo **số lượng trên thời gian**. **Độ trễ** đo thời gian một phần tử hoặc một kết quả đi qua hệ thống:

\[
\text{end-to-end latency}
=t_{\text{visible output}}-t_{\text{input arrival}}
\]

Với đầu ra tổng hợp theo nhiều bản ghi, phải quy định mốc đầu vào: thời điểm bản ghi sớm nhất của cửa sổ, thời điểm cửa sổ kết thúc, hay thời điểm đủ dữ liệu để kết quả được coi là cuối cùng. Một metric độ trễ không có định nghĩa mốc đo sẽ rất khó so sánh giữa các pipeline.

## 3. Ví dụ: xử lý 200 đơn/giây nhưng chỉ xuất 6 kết quả/phút

Một hệ thống thu thập sự kiện đơn hàng và tổng hợp doanh thu theo **6 khu vực**, mỗi phút chốt một lần:

- Nhận và xử lý **12.000 sự kiện hợp lệ trong 60 giây**.
- Mỗi khu vực có một bản ghi tổng doanh thu cho cửa sổ một phút.
- Sau khi cửa sổ đủ điều kiện chốt, xuất **6 bản ghi tổng hợp** thay vì xuất kết quả cho từng đơn.

Nếu quan sát ở trạng thái chạy ổn định qua nhiều cửa sổ, với cùng khoảng đo 60 giây:

| Chỉ tiêu | Số lượng trong 60 giây | Tốc độ trung bình |
| --- | ---: | ---: |
| Bản ghi đầu vào đã xử lý | 12.000 | 200 bản ghi nguồn/giây |
| Bản ghi tổng hợp được công bố | 6 | 0,1 bản ghi tổng hợp/giây |

**Không kết luận pipeline bị chậm gấp 2.000 lần** vì `200 / 0,1 = 2.000`. Phép chia đó chỉ phản ánh tỷ lệ **2.000 bản ghi đầu vào trên một kết quả tổng hợp trung bình**, không phải tỷ lệ tốc độ hay mức sử dụng CPU.

```mermaid
flowchart LR
    A["12.000 sự kiện / 60 giây"] --> B["Chuẩn hóa và lọc"]
    B --> C["Tổng hợp theo 6 khu vực"]
    C --> D["Giữ state trong cửa sổ 60 giây"]
    D --> E["Cửa sổ sẵn sàng công bố"]
    E --> F["6 kết quả / cửa sổ"]
    F --> G["Sink xác nhận"]
```

Ví dụ trên đơn giản hóa thời điểm chốt: trong một hệ thống dùng **event time** với sự kiện đến muộn, kết quả có thể được công bố sau khi cửa sổ kết thúc thêm một khoảng grace/watermark. Trong phút khởi động đầu tiên có thể **chưa có kết quả cuối**; vì vậy không suy luận tốc độ ổn định từ một khoảng quan sát quá ngắn.

**Trường hợp khác:** nếu hệ thống phát cập nhật tổng doanh thu **sau mỗi sự kiện**, nó có thể công bố nhiều bản ghi cập nhật cho cùng một khu vực trong một cửa sổ. Số bản ghi đầu ra tăng, nhưng chưa chắc thông lượng **xử lý dữ liệu nguồn** thay đổi. Cần phân biệt **bản cập nhật trung gian** với **kết quả cuối của cửa sổ**.

## 4. Số bản ghi đầu ra phụ thuộc phép biến đổi

Một pipeline Data Processing có thể thay đổi số bản ghi giữa các bước. Đó là **đặc tính ngữ nghĩa**, không tự thân là hiệu năng tốt hay xấu.

| Phép toán | Số kết quả so với đầu vào | Ví dụ |
| --- | --- | --- |
| `map` một-một | Thường bằng số bản ghi đầu vào hợp lệ | Chuẩn hóa tên khu vực |
| `filter` | Bằng hoặc ít hơn | Chỉ giữ đơn đã thanh toán |
| `flatMap` | Có thể ít hơn, bằng hoặc nhiều hơn | Một đơn tạo nhiều dòng sản phẩm |
| `distinct` / deduplication | Bằng hoặc ít hơn | Loại bản ghi trùng theo khóa đã định nghĩa |
| `groupingBy` | Một kết quả cho mỗi khóa nhóm tại thời điểm chốt | 10.000 đơn → 6 nhóm khu vực |
| Join một-một | Số dòng tùy loại join và khớp khóa | Bổ sung mã khách hàng |
| Join một-nhiều | Có thể nhân bản dòng | Một đơn ghép nhiều dòng chi tiết |
| Windowed aggregation | Phụ thuộc khóa, số cửa sổ, chính sách cập nhật | 6 khu vực × 24 cửa sổ |
| Batch publication | Số lần gọi sink có thể giảm, nhưng số output records không nhất thiết giảm | 1 lần gửi chứa 1.000 kết quả |

Ví dụ `flatMap`: hệ thống xử lý **100 đơn/giây**, mỗi đơn có đúng **3 dòng sản phẩm** thì có thể tạo **300 dòng sản phẩm/giây**. `output records/s` cao hơn `input records/s` là bình thường; nó không chứng minh xử lý nhanh hơn theo nghĩa thời gian hoàn thành.

Ngược lại, nếu lọc 20% sự kiện hỏng, `handled rate` có thể vẫn là 200/s nhưng `accepted rate` còn 160/s. Điều này quan trọng khi giám sát chất lượng: **một pipeline xử lý nhanh nhưng loại bỏ sai dữ liệu không phải pipeline tốt**.

### Đừng nhầm số kết quả với số lần ghi

Một lô 1.000 bản ghi được gửi tới sink trong **một lời gọi API** có thể tương ứng:

- 1 lần gửi/lô (*batch call*),
- 1.000 bản ghi đầu ra,
- một lượng byte phụ thuộc kích thước serialization,
- 1 hoặc nhiều lần xác nhận/commit tùy API.

Vì vậy cần đo **calls/s, records/s và bytes/s** riêng. Tối ưu batching có thể giảm overhead của lời gọi mà không giảm số kết quả thực sự được công bố.

## 5. Giai đoạn nào là nút thắt?

Hãy hình dung pipeline có năm ranh giới đo:

```mermaid
flowchart LR
    S["Source"] -->|arrival| Q1["Hàng đợi đầu vào"]
    Q1 -->|handling| P["Parse / filter / join / aggregate"]
    P -->|result ready| Q2["Hàng đợi kết quả"]
    Q2 -->|send| O["Sink / output"]
    O -->|ack / commit| V["Kết quả đã công bố"]
```

Có ít nhất ba tình huống khác nhau:

1. **Nguồn nhanh hơn xử lý:** dữ liệu đến tăng nhưng `handled-source-record/s` không theo kịp; hàng đợi đầu vào, consumer lag hoặc thời gian chờ tăng.
2. **Xử lý nhanh hơn xuất kết quả:** số `results ready` tăng nhưng tốc độ sink xác nhận thấp; hàng đợi đầu ra và độ trễ công bố tăng.
3. **Đầu ra ít do tổng hợp/lọc:** bộ xử lý không tích tụ hàng đợi, sink khỏe, nhưng số kết quả công bố ít theo thiết kế; không phải bottleneck.

**Không lấy chênh lệch `processing throughput - publication rate` để tính backlog**, vì hai tốc độ dùng **đơn vị khác nhau**.

Nếu hàng đợi đầu vào tính bằng **bản ghi nguồn**, có thể viết phương trình cân bằng trong cùng miền đếm:

\[
Q_{\text{input}}(t_2)
=Q_{\text{input}}(t_1)
+N_{\text{enqueued input}}
-N_{\text{dequeued input}}
\]

Nếu hàng đợi đầu ra tính bằng **kết quả chờ công bố**:

\[
Q_{\text{output}}(t_2)
=Q_{\text{output}}(t_1)
+N_{\text{results enqueued}}
-N_{\text{results removed}}
\]

**Lưu ý:** “lấy khỏi queue” khác “sink đã xác nhận”. Với hệ thống giữ các kết quả đang gửi (*in-flight*), cần đo thêm số bản ghi đã lấy ra nhưng chưa ack. Khi xảy ra retry, ghi lặp hoặc mất ack, phải dùng định nghĩa bộ đếm phản ánh đúng trạng thái thay vì chỉ tính số lần gọi hàm.

Trong trạng thái ổn định, định luật Little có thể giúp kiểm tra quan hệ xấp xỉ `L = λ × W` giữa số công việc trung bình đang ở một hệ thống, tốc độ vào/ra và thời gian lưu trú trung bình, **khi ba đại lượng đo trên cùng loại công việc và cùng ranh giới**, và các giả thiết ổn định phù hợp. Không áp trực tiếp `input-record/s` với độ trễ của một bản ghi tổng hợp để suy ra số đơn hàng trong queue.

## 6. Ví dụ Java 11: đo xử lý riêng với công bố kết quả

Ví dụ sau là chương trình **Java 11+ tự chứa**, chỉ sử dụng JDK. Nó đọc một danh sách CSV nhỏ, chuẩn hóa và tổng hợp doanh thu theo khu vực, sau đó công bố **một kết quả cho mỗi khu vực** vào một sink trong bộ nhớ.

Để không đánh đồng hai giai đoạn:

- `received`: số dòng nguồn đã lấy để xử lý.
- `handled`: số dòng đã có quyết định cuối **accepted** hoặc **rejected** theo quy tắc ví dụ.
- `accepted` / `rejected`: số dòng hợp lệ/bị loại.
- `resultsReady`: số bản ghi tổng hợp đã hình thành.
- `publishedAcked`: số kết quả đã được sink của ví dụ xác nhận nhận.

```java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

public final class ProcessingVsPublishingDemo {
    static final class Metrics {
        long received;
        long handled;
        long accepted;
        long rejected;
        long resultsReady;
        long publishedAcked;
    }

    interface OutputSink {
        // Chỉ trả về khi sink đã xác nhận theo hợp đồng của nó.
        void publishAndAwaitAck(String region, long total) throws Exception;
    }

    static final class InMemorySink implements OutputSink {
        final Map<String, Long> values = new TreeMap<>();

        @Override
        public void publishAndAwaitAck(String region, long total) {
            values.put(region, total);
            // "Ack" ở đây chỉ là nhận thành công trong RAM,
            // không phải ghi bền vững vào DB/Kafka.
        }
    }

    static Map<String, Long> process(
            List<String> sourceRows, Metrics metrics) {
        Map<String, Long> totals = new TreeMap<>();

        for (String row : sourceRows) {
            metrics.received++;

            try {
                String[] fields = row.split(",", -1);
                if (fields.length != 2 ||
                        fields[0].trim().isEmpty()) {
                    throw new IllegalArgumentException("Sai CSV");
                }

                String region = fields[0]
                        .trim().toUpperCase(Locale.ROOT);
                long amount = Long.parseLong(fields[1].trim());
                if (amount < 0) {
                    throw new IllegalArgumentException("Amount âm");
                }

                totals.merge(region, amount, Math::addExact);
                metrics.accepted++;
            } catch (IllegalArgumentException badRecord) {
                // Chính sách minh họa: loại bản ghi sai có thể nhận diện;
                // hệ thống thực tế cần log/quarantine với ID nguồn.
                metrics.rejected++;
            }

            // Đã xử lý xong theo một trong hai quyết định trên.
            metrics.handled++;
        }

        metrics.resultsReady = totals.size();
        return totals;
    }

    static void publish(
            Map<String, Long> results, OutputSink sink, Metrics metrics)
            throws Exception {
        for (Map.Entry<String, Long> result : results.entrySet()) {
            sink.publishAndAwaitAck(result.getKey(), result.getValue());
            // Chỉ tăng sau khi lời gọi được sink xác nhận.
            metrics.publishedAcked++;
        }
    }

    static double perSecond(long count, long elapsedNanos) {
        return elapsedNanos <= 0
                ? Double.NaN
                : count * 1_000_000_000.0 / elapsedNanos;
    }

    public static void main(String[] args) throws Exception {
        List<String> input = Arrays.asList(
                "HN,120", "HCM,80", "hn,50", "DN,40",
                "HCM,20", " HN ,30", "BROKEN");

        Metrics metrics = new Metrics();
        InMemorySink sink = new InMemorySink();

        long processStart = System.nanoTime();
        Map<String, Long> results = process(input, metrics);
        long processEnd = System.nanoTime();

        publish(results, sink, metrics);
        long publishEnd = System.nanoTime();

        System.out.printf(Locale.ROOT,
                "received=%d handled=%d accepted=%d rejected=%d%n",
                metrics.received, metrics.handled,
                metrics.accepted, metrics.rejected);
        System.out.printf(Locale.ROOT,
                "resultsReady=%d publishedAcked=%d%n",
                metrics.resultsReady, metrics.publishedAcked);
        System.out.println("sink=" + sink.values);

        System.out.printf(Locale.ROOT,
                "processing=%.2f source-record/s%n",
                perSecond(metrics.handled, processEnd - processStart));
        System.out.printf(Locale.ROOT,
                "publishing=%.2f output-record/s%n",
                perSecond(metrics.publishedAcked, publishEnd - processEnd));
    }
}
```

**Các bộ đếm phải có giá trị:**

```text
received=7 handled=7 accepted=6 rejected=1
resultsReady=3 publishedAcked=3
sink={DN=40, HCM=100, HN=200}
```

Hai dòng tốc độ là **giá trị đo tại máy chạy**, không có đáp án số cố định. Với chỉ bảy dòng và sink trong RAM, chi phí JIT, khởi tạo lớp, GC và độ phân giải của đồng hồ dễ lấn át phép toán. **Không dùng ví dụ nhỏ này làm benchmark hoặc SLA.** Nó chỉ minh họa cách đặt bộ đếm và lấy thời gian.

### Phân tích các ranh giới đo

1. Bảy dòng được nhận và đều có kết quả xử lý theo chính sách, gồm sáu dòng hợp lệ và một dòng hỏng được loại.
2. Sáu dòng hợp lệ được gom thành ba khóa `DN`, `HCM`, `HN`; do đó `resultsReady = 3`.
3. Một lần gọi `publishAndAwaitAck` ứng với một kết quả nhóm, tổng cộng ba lần. Bộ đếm tăng **sau khi** sink trả về.
4. `processEnd - processStart` là thời gian của giai đoạn xử lý; `publishEnd - processEnd` là thời gian của giai đoạn công bố. Hai tốc độ **dùng khoảng đo khác nhau** và **khác đơn vị**, nên không lấy chênh lệch để suy ra nghẽn.
5. Để lập dashboard vận hành, nên lấy phần tăng của các **bộ đếm tích lũy trên cùng khoảng thời gian**, ví dụ mỗi 60 giây; ghi thêm độ trễ riêng của từng giai đoạn.

Đối với sink thật, `publishAndAwaitAck` có thể tương ứng việc **chờ Kafka producer acknowledgment**, database commit hoặc xác nhận từ API, tùy hợp đồng đã định nghĩa. Ví dụ `InMemorySink` **không có bảo đảm bền vững**, vì dữ liệu sẽ mất nếu tiến trình kết thúc. Không đánh đồng lời gọi thành công trong RAM với dữ liệu đã được người dùng cuối nhìn thấy.

### Những điều ví dụ chưa giải quyết

- Parser CSV chỉ dành cho hai cột đơn giản, không xử lý dấu phẩy trong giá trị được bao dấu nháy.
- Dữ liệu bị loại chưa được ghi vào kênh lỗi hay lưu provenance; trong thực tế cần định danh và chính sách xử lý rõ ràng.
- `Math.addExact` làm phép tổng hợp thất bại nếu tràn `long`. Trường hợp này **khác** dữ liệu đầu vào sai có thể loại theo chính sách; nó không được âm thầm coi là một bản ghi hợp lệ.
- Các bộ đếm `long` chỉ an toàn trong ví dụ tuần tự. Khi nhiều worker cập nhật đồng thời, cần counter thread-safe (như `LongAdder`) hoặc metrics framework; tránh dùng `volatile long++` như một phép cộng nguyên tử.
- Nếu sink lỗi giữa chừng, `publishedAcked` chỉ đếm các lần công bố đã được xác nhận trước lỗi; một số kết quả có thể đang ở trạng thái **không biết đã commit hay chưa**, cần xử lý retry/idempotency.

## 7. Đo tốc độ đúng cách trong một hệ thống thực

### 7.1. Dùng khoảng thời gian và đơn vị nhất quán

Trong sản xuất, nên công bố metric dạng **cumulative counter** và tính `rate` từ phần tăng theo một cửa sổ quan sát phù hợp. Ví dụ:

```text
input_received_total
source_records_handled_total
source_records_accepted_total
source_records_rejected_total
aggregate_results_ready_total
output_send_attempts_total
output_records_acked_total
output_batches_acked_total
output_bytes_acked_total
```

Tên trên là **gợi ý cách đặt tên**, không phải metric tự động có sẵn trong mọi framework. Cần ghi rõ nhãn pipeline, giai đoạn, partition/instance khi cần, loại lỗi và phiên bản kết quả. Đừng đặt nhãn bằng ID bản ghi có số lượng giá trị quá lớn (*high-cardinality labels*), vì có thể khiến hệ thống giám sát quá tải.

Với hai lần lấy mẫu cách nhau 60 giây:

```text
handled input counter:     120000 -> 132000
acked output counter:        8000 ->   8006

processing throughput = (132000 - 120000) / 60 = 200 input-record/s
publication rate     = (  8006 -   8000) / 60 = 0.1 output-record/s
```

Trong ví dụ này, chênh lệch đếm phản ánh pipeline tổng hợp nhiều bản ghi thành vài bản ghi đầu ra; không phải bằng chứng sink bị nghẽn. Để phát hiện nghẽn, phải quan sát thêm **kết quả đã sẵn sàng nhưng đang chờ**, số bản ghi in-flight chưa ack và thời gian ack.

### 7.2. Theo dõi độ trễ và độ mới của dữ liệu

| Metric | Ý nghĩa |
| --- | --- |
| **Processing latency** | Thời gian bản ghi đầu vào qua các bước tính toán |
| **Queue wait time** | Thời gian chờ trước khi được worker xử lý |
| **Publication latency** | Thời gian từ lúc kết quả sẵn sàng đến mốc được sink xác nhận |
| **End-to-end latency** | Thời gian từ mốc đầu vào đã chọn đến lúc kết quả đạt tiêu chí công bố |
| **Output freshness/staleness** | Kết quả đang nhìn thấy đại diện cho dữ liệu mới đến thời điểm nào |
| **Consumer/source lag** | Mức chậm đọc hoặc xử lý so với nguồn, nếu nguồn cung cấp offset/lag |
| **Window completeness** | Cửa sổ đã đủ dữ liệu theo watermark/grace hoặc điều kiện chốt chưa |
| **Rejected/retried records** | Có bao nhiêu bản ghi lỗi hoặc phải gửi lại |

**Độ trễ công bố** và **độ mới của dữ liệu** không hoàn toàn giống nhau. Một sink có thể xác nhận rất nhanh nhưng chỉ nhận báo cáo mỗi 24 giờ, nên dữ liệu người dùng nhìn thấy vẫn cũ. Ngược lại, hệ thống có nhiều bản cập nhật tạm thời nhưng thời gian công bố kết quả cuối dài vì phải đợi sự kiện trễ.

Đo p50/p95/p99 latency giúp nhận ra “đuôi chậm” mà trung bình che khuất. Nên tách thời gian **xử lý CPU**, **chờ I/O**, **chờ queue**, **ghi/ack sink** và **chờ window chốt** thay vì chỉ đo một khoảng cuối.

### 7.3. Phân biệt đã gửi, đã ack, đã bền vững và đã hiển thị

Trong hệ thống ghi bất đồng bộ:

```text
Result ready
   -> send() được gọi
   -> client buffer/queue nhận
   -> broker hoặc server xác nhận
   -> dữ liệu được commit/ghi bền vững theo hợp đồng
   -> truy vấn hoặc người dùng nhìn thấy
```

Các mốc không phải lúc nào cũng xảy ra đồng thời. Ví dụ Kafka producer API có thể trả về một Future ngay khi gọi gửi; cần đợi Future/callback thành công mới có **broker acknowledgment** theo cấu hình. Việc người dùng truy vấn thấy kết quả còn phụ thuộc consumer, hệ thống đích, cache, transaction hoặc index.

Định nghĩa `output_records_acked_total` phải chỉ rõ **ack của hệ thống nào**; nếu SLA yêu cầu dữ liệu hiển thị ở dashboard, metric ack ghi vào topic trung gian là chưa đủ.

## 8. Batch, streaming và cửa sổ công bố

### 8.1. Batch: tính xong trước, xuất sau

Một job batch xử lý 10 triệu bản ghi trong 100 giây, tiếp tục cần 20 giây để ghi 100.000 kết quả. Có thể báo cáo:

- **Thông lượng giai đoạn xử lý:** `10.000.000 / 100 = 100.000` bản ghi nguồn/giây.
- **Tốc độ công bố trong giai đoạn ghi:** `100.000 / 20 = 5.000` kết quả/giây.
- **Thời gian end-to-end:** khoảng 120 giây nếu hai giai đoạn tuần tự, chưa tính chuẩn bị và các bước khác.

Tốc độ `5.000` kết quả/giây không chứng minh sink nhanh hay chậm hơn bước tính toán. Để đánh giá nghẽn, cần đo chi phí nguồn/đích với **cùng loại công việc** hoặc xét ngân sách thời gian/SLA của toàn job.

### 8.2. Streaming: kết quả cuối có thể đến theo nhịp window

Trong pipeline streaming, **processing throughput** có thể được cập nhật từng giây khi worker liên tục xử lý sự kiện. Nhưng **final output publication rate** có thể thành từng đợt ở thời điểm cửa sổ chốt:

```text
Thời gian:             10:00 ------ 10:01 ------ 10:02 ------ 10:03
Sự kiện được xử lý:    liên tục ---- liên tục ---- liên tục ---- liên tục
Kết quả tạm:           cập nhật tùy chính sách (có thể không xuất)
Kết quả window cuối:              [6]           [6]           [6]
```

Nếu sử dụng event time, một sự kiện có `eventTime=10:00:45` nhưng đến lúc 10:01:10 có thể cập nhật lại cửa sổ 10:00–10:01, tùy watermark/grace. Do đó phải nói rõ dashboard đang đếm **bản cập nhật tạm thời** hay **kết quả đã chốt cuối cùng**.

Java `Stream.collect(groupingBy(...))` trên một batch hữu hạn thường chỉ trả kết quả ở **terminal operation** khi hoàn tất lượt xử lý, không có cơ chế tự động phát cập nhật theo event time hoặc quản lý state/window liên tục. Với Kafka Streams, Flink hoặc Spark Structured Streaming, cần cấu hình thời gian, trạng thái, điều kiện phát kết quả và checkpoint theo engine.

### 8.3. Phân tán: công bố theo partition hoặc một kết quả toàn cục

Một engine có thể xử lý nhanh trên 20 worker nhưng cần shuffle để hợp nhất dữ liệu về một số khóa. Nếu tất cả kết quả cuối phải được ghi qua **một sink hoặc một partition**, tốc độ công bố có thể bị giới hạn dù tổng thông lượng xử lý cao.

Ngược lại, nhiều partition có thể xuất kết quả song song. **Tổng tốc độ toàn cụm** phải được cộng từ các bộ đếm không chồng lặp, có xét retry và task attempt; không chỉ lấy throughput của một worker rồi nhân số worker khi tải phân phối lệch.

## 9. Backpressure: giới hạn đầu vào dựa trên năng lực toàn pipeline

Nếu dữ liệu vào liên tục tăng nhưng bước công bố chậm, kết quả sẵn sàng có thể tích tụ trong RAM. Bỏ qua hàng đợi chỉ làm hệ thống “có vẻ xử lý nhanh” trong một thời gian trước khi hết bộ nhớ, timeout hoặc mất dữ liệu.

Một thiết kế có điều tiết tải:

```mermaid
flowchart LR
    A["Nguồn: có thể tạm dừng / giới hạn tốc độ"] --> Q["Queue đầu vào hữu hạn"]
    Q --> P["Worker xử lý"]
    P --> R["Queue kết quả hữu hạn"]
    R --> S["Sink với số in-flight có giới hạn"]
    R -. "Đầy" .-> B["Giảm nhịp nhận / phản hồi quá tải"]
    B -.-> A
```

Các biện pháp cần xem xét:

1. **Bounded queue:** giới hạn bộ nhớ khi upstream sản xuất nhanh hơn downstream.
2. **In-flight limit:** giới hạn số Future/requests chưa ack, ví dụ dùng `Semaphore` hoặc connection pool.
3. **Backpressure/pause:** giảm tốc nhận hoặc tạm ngừng đọc nguồn khi sink không theo kịp, phù hợp khả năng của nguồn.
4. **Batching:** gửi theo lô có thể tăng số bản ghi/giây trên sink, nhưng cần đo tác động tới độ trễ của bản ghi cuối và tình huống lỗi một phần.
5. **Phân vùng tải:** tăng worker/partition nếu phần nghẽn thực sự mở rộng được, tránh hot key.
6. **Retry có giới hạn:** áp dụng backoff, idempotency, dead-letter/quarantine khi phù hợp; không retry vô hạn.

**Quan trọng:** nếu hệ thống tổng hợp 2.000 bản ghi thành một kết quả, không thể lấy `2.000 input-record/s` rồi kỳ vọng sink phải ghi `2.000 output-record/s`. Hãy tính **tốc độ tạo kết quả sẵn sàng** và so nó với **tốc độ sink thực sự phục vụ cùng loại kết quả** để đánh giá hàng đợi đầu ra.

## 10. Lỗi, retry và tính đúng đắn của chỉ số công bố

Một kết quả đã xử lý có thể:

- được gửi nhưng chưa ack;
- được sink nhận nhưng client timeout nên trạng thái ack không rõ;
- được retry và tạo hai lần ghi nếu sink không idempotent;
- được commit nhưng chưa hiển thị ở tầng truy vấn;
- bị loại bởi quy tắc nghiệm thu dữ liệu đầu ra.

Khi có retry, cần phân biệt:

\[
\text{send attempts} \ne \text{unique acknowledged results}
\]

Nếu gửi cùng một kết quả ba lần vì timeout, `send_attempts_total` có thể tăng ba, nhưng **số kết quả nghiệp vụ duy nhất** vẫn chỉ là một. Nếu engine phân tán chạy lại task, bộ đếm “đã xử lý” ở cấp attempt cũng có thể tăng mà số sự kiện nghiệp vụ xử lý duy nhất không đổi.

Vì vậy nên duy trì:

- bộ đếm **attempts**, **successful acknowledgments**, **failures**;
- định danh kết quả (ví dụ `windowStart + region + reportVersion`) để phục vụ upsert/deduplicate;
- trạng thái commit hoặc checkpoint để tránh báo thành công quá sớm;
- metric về **kết quả đầu ra duy nhất**, nếu nghiệp vụ cần so sánh sau retry.

Không mặc định `CompletableFuture.cancel()` sẽ hủy được thao tác I/O thực tế, cũng không mặc định Kafka hoặc framework xử lý sự kiện bảo đảm exactly-once cho **mọi hệ thống đích bên ngoài**. Bảo đảm đầu-cuối phụ thuộc source, xử lý trạng thái, sink và cách cấu hình transaction/idempotency.

## 11. Bộ kiểm thử kiểm chứng hai tốc độ

### 11.1. Kiểm chứng logic đầu ra trước khi đo hiệu năng

Với dữ liệu từ chương trình Java mục 6, các bất biến là:

```text
received = handled = accepted + rejected = 7
accepted = 6
rejected = 1
resultsReady = 3
publishedAcked = 3         (khi sink thành công với cả ba kết quả)
sum(input accepted amounts) = sum(published group totals) = 340
```

Nếu sink lỗi sau khi xác nhận hai nhóm, `publishedAcked` chỉ bằng 2; không được báo 3 “đã công bố thành công” dù xử lý đã tạo đủ 3 kết quả. Nếu source có một bản ghi mới nhưng bị loại vì sai schema, `handled` tăng 1, còn `accepted` và doanh thu không tăng.

### 11.2. Kiểm thử nghẽn sink

Dùng một **fake sink** có thể chặn hoặc làm chậm ack có kiểm soát (chẳng hạn bằng `CountDownLatch` khi test tích hợp). Khi pipeline xử lý và công bố trên các worker riêng, kiểm chứng:

1. **Kết quả sẵn sàng** tăng trong giới hạn đã cấu hình.
2. **Ack đầu ra** chưa tăng khi fake sink chưa trả kết quả.
3. Queue/in-flight không vượt giới hạn; hệ thống giảm nhịp nhận hoặc từ chối có kiểm soát.
4. Sau khi thả fake sink, các kết quả được xác nhận đúng số lượng và thứ tự cần thiết theo hợp đồng.
5. Nếu timeout hoặc retry, đầu ra không bị cộng trùng nếu nghiệp vụ yêu cầu idempotency.

Một fake sink chỉ mô phỏng một số hành vi; muốn đánh giá throughput thật cần test tích hợp với nguồn, serialization, mạng và sink đại diện cho môi trường vận hành.

### 11.3. Kiểm thử window và publication cadence

Với cửa sổ tumbling một phút và 6 khu vực, sinh sự kiện có timestamp gần biên `10:00:59.999` và `10:01:00.000`. Kiểm chứng:

- Sự kiện được gán đúng cửa sổ `[start,end)`.
- Số bản ghi nguồn đã xử lý được đo riêng với số kết quả **cuối cùng** được phát.
- Khi thay đổi watermark/grace, thời điểm công bố có thể đổi nhưng kết quả đã chốt vẫn theo hợp đồng.
- Nếu có cập nhật tạm thời, metric `intermediate_updates` không bị gộp nhầm vào `final_results_published`.

Trong hệ thống phân tán, kiểm tra cả trường hợp task retry, một partition chậm, hot key, sink mất kết nối và lag sau restart. Đếm cả **kết quả đã ghi** và **kết quả nhìn thấy từ hệ thống truy vấn** khi SLA yêu cầu.

## 12. Quy trình đo đạc và tối ưu

Một quy trình ra quyết định thực tế:

1. **Vẽ các giai đoạn**: nhận → xử lý → tạo kết quả → chờ ghi → sink ack → hiển thị. Chỉ rõ ranh giới đo và đơn vị.
2. **Đặt bộ đếm đúng nghĩa**: received, handled, accepted, rejected, results ready, attempts, acked, unique output; theo dõi số byte và số batch nếu cần.
3. **Theo dõi hàng đợi/in-flight**: tách queue đầu vào khỏi queue đầu ra; đừng trừ hai tốc độ khác đơn vị.
4. **Thêm latency/freshness**: p50/p95/p99 cho từng giai đoạn, độ mới của kết quả, cửa sổ đã chốt, consumer lag và tỷ lệ lỗi.
5. **Đo trên cùng khoảng quan sát**: dùng `Δcounter/Δt`; với batch có thể đo riêng thời gian xử lý, thời gian ghi và end-to-end.
6. **Xác định cardinality**: tỷ lệ input→output thay đổi bởi lọc, nhóm, join, window và update; hiểu ngữ nghĩa trước khi kết luận nghẽn.
7. **Tối ưu đúng nút thắt**: thêm CPU nếu processing bão hòa; cải thiện sink/batch/network nếu publication chậm; điều tiết tải nếu queue tăng.
8. **Đối soát tính đúng**: đảm bảo không làm mất hoặc cộng trùng bản ghi; theo dõi phiên bản logic và replay/retry.
9. **Kiểm chứng với tải đại diện**: đo throughput, latency, RAM/GC, CPU, I/O và tỷ lệ lỗi trên quy mô thích hợp; không suy ra từ microbenchmark vài dòng.

### Tóm tắt cách diễn giải dashboard

| Quan sát | Kết luận hợp lý ban đầu | Điều phải kiểm tra tiếp |
| --- | --- | --- |
| Processing cao, publication thấp, queue đầu ra không tăng | Có thể do aggregation/window hoặc xuất kết quả theo nhịp | Cardinality, policy công bố, cửa sổ đã chốt |
| Processing cao, kết quả sẵn sàng tăng nhưng ack thấp | Có thể nghẽn sink hoặc mạng | Ack latency, in-flight, retry, lỗi ghi |
| Arrival cao, handled thấp, queue đầu vào tăng | Xử lý không theo kịp nguồn | CPU, I/O, phân vùng, hot key, backpressure |
| Output rate rất cao sau retry | Có thể xuất trùng hoặc phát nhiều cập nhật | Unique result IDs, send attempts, idempotency |
| Publication rate đều nhưng dữ liệu người dùng cũ | Có thể công bố kết quả của cửa sổ cũ | Event time, watermark, freshness, lag |
| Publication rate thấp nhưng sink rảnh | Không đủ để kết luận lỗi | Tần suất tạo kết quả, filter, suppression, schedule |

**Ghi nhớ:** **thông lượng xử lý** trả lời *“bao nhiêu bản ghi nguồn đã được xử lý?”*; **tốc độ công bố đầu ra** trả lời *“bao nhiêu kết quả đã được đưa tới mốc xuất bản được định nghĩa?”*. Hai con số có thể chênh lệch lớn vì **cardinality, batching, grouping, cửa sổ thời gian và thời điểm xác nhận**. Muốn tối ưu đúng, hãy đo riêng từng giai đoạn, so sánh các đại lượng **cùng đơn vị** và kiểm chứng độ đúng của kết quả trước khi tăng tốc.
