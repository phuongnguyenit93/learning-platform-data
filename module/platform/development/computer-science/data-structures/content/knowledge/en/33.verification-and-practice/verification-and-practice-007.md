# Đo hiệu năng với dữ liệu và tải thao tác đại diện

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta lựa chọn cấu trúc dữ liệu dựa trên bất biến, thao tác cần hỗ trợ và chi phí thời gian, bộ nhớ. Khi đã có một vài phương án như mảng, danh sách liên kết, bảng băm, cây tìm kiếm hoặc heap, phân tích Big-O giúp loại bỏ lựa chọn rõ ràng không phù hợp. Nhưng để quyết định trong một ứng dụng cụ thể, ta còn phải đo hiệu năng với **dữ liệu và tải thao tác đại diện**.

Một benchmark có ích phải trả lời câu hỏi: cấu trúc nào hoạt động tốt hơn dưới workload mà hệ thống thực sự gặp? Nếu dữ liệu thử quá nhỏ, khóa quá dễ băm, mọi truy vấn chỉ lặp lại một phần tử hoặc chỉ đo một thao tác cô lập, kết quả có thể rất khác khi chạy trong sản phẩm.

## 1. Big-O không thay thế phép đo

Big-O mô tả cách số bước tăng theo kích thước đầu vào trong một mô hình trừu tượng. Nó giúp so sánh xu hướng tăng trưởng, nhưng không trực tiếp cho biết thời gian thực thi trên một máy cụ thể.

Ví dụ:

- Mảng động có truy cập theo chỉ số O(1), nhưng chèn ở giữa cần dịch chuyển O(n) phần tử.
- Danh sách liên kết đôi có chèn/xóa O(1) khi đã có nút, nhưng tìm nút theo giá trị cần O(n).
- Bảng băm có tra cứu O(1) kỳ vọng, nhưng hiệu năng phụ thuộc chất lượng hàm băm, hệ số tải, va chạm và kích thước dữ liệu.
- Cây tìm kiếm cân bằng có tìm kiếm O(log n), nhưng mỗi bước có thể đi theo con trỏ đến một vùng nhớ khác, gây cache miss.
- Heap có lấy phần tử ưu tiên nhất O(1) và thêm/xóa đỉnh O(log n), nhưng không hỗ trợ tìm tùy ý theo khóa hiệu quả nếu không có chỉ mục bổ sung.

Trong thực tế, chi phí cấp phát bộ nhớ, độ liên tục của dữ liệu, cache CPU, bộ gom rác, khóa đồng bộ và hệ thống lưu trữ có thể ảnh hưởng mạnh đến thời gian chạy. Vì vậy, cần kết hợp phân tích lý thuyết với phép đo có kiểm soát.

Không nên dùng một con số benchmark để phủ nhận Big-O. Một mảng có thể nhanh hơn danh sách liên kết ở nhiều kích thước vừa phải nhờ locality, nhưng khi thao tác chèn/xóa và cách truy cập thay đổi, kết quả có thể đảo chiều. Phép đo chỉ có ý nghĩa trong phạm vi workload, môi trường và cách triển khai đã thử.

## 2. Bắt đầu từ workload của ứng dụng

Workload là tập thao tác mà ứng dụng thực hiện cùng tần suất, thứ tự và dữ liệu đầu vào tương ứng. Trước khi viết benchmark, hãy mô tả workload bằng những câu hỏi cụ thể:

1. Có bao nhiêu phần tử đang được lưu? Kích thước tăng theo thời gian hay ổn định?
2. Tỷ lệ đọc, thêm, cập nhật và xóa là bao nhiêu?
3. Truy cập theo khóa, theo chỉ số, theo thứ tự, theo khoảng hay theo ưu tiên?
4. Có nhiều lần truy cập lặp lại cùng một nhóm phần tử không?
5. Dữ liệu được thêm theo thứ tự tăng dần, giảm dần, ngẫu nhiên hay theo từng đợt?
6. Có khóa trùng, va chạm hash, giá trị lớn hoặc phần tử có kích thước khác nhau không?
7. Một hay nhiều luồng cùng truy cập? Mức tranh chấp dự kiến là bao nhiêu?
8. Ứng dụng thường chạy với dữ liệu nằm trong cache CPU, RAM hay phải đọc từ thiết bị?

Một workload đơn giản có thể được mô tả như sau:

| Thành phần | Ví dụ workload |
|---|---|
| Kích thước | 10.000, 100.000 và 1.000.000 phần tử |
| Thao tác | 70% tra cứu, 20% cập nhật, 10% thêm/xóa |
| Phân bố khóa | 80% truy cập vào 20% khóa nóng, phần còn lại phân bố đều |
| Trật tự | Truy vấn theo thứ tự ngẫu nhiên |
| Tải đồng thời | 1, 4 và 16 luồng |
| Điều kiện cache | Chạy sau warm-up và chạy với working set lớn hơn cache dự kiến |

Các tỷ lệ trên chỉ là ví dụ minh họa. Hãy lấy số liệu từ log, trace, telemetry hoặc phân tích luồng nghiệp vụ của ứng dụng nếu có. Nếu chưa có dữ liệu thực, ghi rõ giả định và tạo nhiều kịch bản để kiểm tra độ nhạy.

## 3. Tạo dữ liệu thử đại diện

Dữ liệu thử cần phản ánh các đặc điểm ảnh hưởng đến cấu trúc dữ liệu. Chỉ tăng số lượng phần tử mà giữ mọi yếu tố khác quá đơn giản có thể tạo ra một benchmark thiếu thực tế.

### Kích thước và working set

Thử nhiều quy mô, chẳng hạn:

- Nhỏ hơn bộ nhớ đệm CPU dự kiến.
- Lớn hơn cache CPU nhưng vẫn nằm trong RAM.
- Đủ lớn để tạo áp lực lên bộ cấp phát hoặc bộ gom rác.
- Nếu bài toán liên quan dữ liệu ngoài bộ nhớ, lớn hơn RAM và phải đo I/O riêng.

Working set là tập dữ liệu được truy cập thường xuyên trong một khoảng thời gian. Hai workload cùng có một triệu phần tử có thể khác xa nhau nếu một workload liên tục truy cập 1.000 phần tử nóng, còn workload kia phân bố truy cập trên toàn bộ một triệu phần tử.

### Phân bố và trật tự khóa

Với bảng băm, cần kiểm tra cả phân bố hash tốt lẫn tình huống va chạm nhiều. Với cây tìm kiếm, cần thử dữ liệu được chèn ngẫu nhiên, tăng dần và giảm dần; một cây không tự cân bằng có thể suy biến khi đầu vào đã có thứ tự. Với heap, cần thử giá trị tăng dần, giảm dần và phân bố hỗn hợp vì chúng ảnh hưởng đến đường đi khi thêm hoặc lấy phần tử.

Với khóa dạng chuỗi, độ dài, tiền tố chung và cách so sánh cũng ảnh hưởng chi phí. Với khóa số, cần bao gồm cả giá trị nhỏ, lớn, âm và các vùng phân bố khác nhau nếu ứng dụng sử dụng chúng.

### Truy cập đồng đều và truy cập lệch

Phân bố đều (uniform) giả định mọi khóa có xác suất được truy cập gần như nhau. Workload thực tế thường có độ lệch: một số khóa nóng được đọc rất nhiều, còn phần lớn khóa chỉ được đọc ít lần.

Có thể dùng phân bố Zipf hoặc một mô hình hot/cold đơn giản để tạo tải lệch. Mục tiêu không phải tạo dữ liệu phức tạp cho có, mà là kiểm tra locality và khả năng giữ phần tử nóng trong cache.

### Hit, miss và dữ liệu trùng

Nếu benchmark chỉ đo tra cứu thành công, nó không đại diện cho hệ thống có nhiều truy vấn không tìm thấy. Hãy tách các trường hợp:

- **Hit:** khóa tồn tại trong cấu trúc.
- **Miss:** khóa không tồn tại.
- **Duplicate/update:** khóa đã có và thao tác cập nhật giá trị.
- **Insert:** khóa mới.
- **Delete:** khóa đang tồn tại hoặc khóa không tồn tại.

Với cấu trúc cho phép phần tử trùng, hãy ghi rõ benchmark đo tìm một phần tử, tìm tất cả phần tử trùng hay loại bỏ một bản ghi cụ thể.

## 4. Mô tả tải thao tác thay vì chỉ đo một lời gọi

Một benchmark tra cứu riêng lẻ giúp hiểu chi phí cơ bản của get, nhưng ứng dụng thường thực hiện chuỗi thao tác. Ví dụ, một cache LRU có thể chạy get rồi cập nhật thứ tự danh sách, hoặc put rồi loại bỏ phần tử cũ nhất. Đo riêng HashMap không thể hiện toàn bộ chi phí đó.

Nên xây dựng ít nhất hai cấp benchmark:

- **Microbenchmark:** đo một thao tác hoặc một nhóm thao tác nhỏ, chẳng hạn tìm kiếm hit/miss, thêm vào heap, duyệt một mảng.
- **Workload benchmark:** phát lại một chuỗi thao tác có tỷ lệ và thứ tự gần với ứng dụng, chẳng hạn 70% đọc, 20% cập nhật và 10% thêm/xóa.

Ví dụ, với cache LRU, một workload đại diện có thể dùng danh sách khóa được tạo trước, trong đó phần lớn truy vấn thuộc tập khóa nóng. Khi chạy, mỗi truy vấn gọi get; một tỷ lệ nhỏ gọi put với khóa mới hoặc khóa đã có. Cần giữ nguyên chuỗi thao tác giữa các cấu trúc so sánh để kết quả công bằng.

Đừng tạo toàn bộ dữ liệu ngẫu nhiên bên trong vùng đang đo nếu ứng dụng không làm như vậy. Việc tạo chuỗi truy vấn nên được thực hiện ở bước setup. Nếu chi phí sinh số ngẫu nhiên thực sự là một phần của ứng dụng, hãy đo riêng một kịch bản bao gồm nó.

## 5. Chọn chỉ số đo phù hợp

Không có một chỉ số duy nhất thể hiện toàn bộ hiệu năng.

| Chỉ số | Ý nghĩa | Khi cần quan tâm |
|---|---|---|
| Throughput | Số thao tác hoàn thành mỗi giây | Hệ thống xử lý nhiều yêu cầu |
| Latency | Thời gian hoàn thành một thao tác | API hoặc thao tác cần phản hồi nhanh |
| p50 | Phân vị 50%, gần với trung vị | Trải nghiệm điển hình |
| p95 / p99 | Phân vị 95% / 99% | Độ trễ đuôi, các yêu cầu chậm |
| Allocation rate | Lượng bộ nhớ cấp phát theo thời gian hoặc mỗi thao tác | Ứng dụng chạy trên JVM hoặc runtime có GC |
| GC time | Thời gian dành cho bộ gom rác | Ứng dụng có áp lực cấp phát |
| Memory footprint | Bộ nhớ cấu trúc giữ lại | Cache, index hoặc collection sống lâu |
| CPU utilization | Mức sử dụng CPU | Phân biệt giới hạn CPU và chờ đợi |
| Lock contention | Thời gian chờ khóa hoặc mức tranh chấp | Tải nhiều luồng |
| Cache hit/miss | Tỷ lệ truy cập thành công trong cache | Cache và cấu trúc nhiều tầng |
| I/O count/bytes | Số lần và lượng dữ liệu đọc/ghi | Cấu trúc ngoài bộ nhớ |

Throughput cao không đồng nghĩa latency thấp. Một hệ thống có thể xử lý nhiều yêu cầu mỗi giây nhưng một phần nhỏ yêu cầu vẫn có p99 rất cao. Với dịch vụ tương tác, nên báo cáo cả throughput và phân bố latency.

Đối với phép đo thời gian trung bình, các outlier có thể bị che khuất. Nếu độ trễ đuôi quan trọng, hãy dùng công cụ có thể lấy mẫu phân vị và báo cáo p50, p95, p99 cùng số mẫu. Không lấy trung bình của các giá trị p99 từ nhiều lần chạy như thể đó là một p99 tổng hợp; hãy giữ dữ liệu mẫu hoặc dùng phương pháp tổng hợp phù hợp.

## 6. Kiểm soát môi trường đo

Kết quả benchmark phụ thuộc phần cứng, hệ điều hành, runtime và trạng thái máy. Để so sánh công bằng:

- Chạy các phương án trên cùng máy, cùng phiên bản runtime và cùng cấu hình.
- Tránh chạy tác vụ nền nặng trong lúc đo.
- Ghi lại CPU, RAM, loại ổ đĩa, hệ điều hành, phiên bản JDK hoặc compiler.
- Ghi lại cấu hình heap, garbage collector, số luồng và các cờ runtime quan trọng.
- Dùng cùng dữ liệu đầu vào, cùng seed ngẫu nhiên và cùng chuỗi thao tác.
- Chạy nhiều lần độc lập; đổi thứ tự các phương án nếu có thể để giảm thiên lệch do nhiệt độ hoặc trạng thái máy.
- Tách thời gian khởi tạo dữ liệu khỏi thời gian thao tác nếu ứng dụng không tính khởi tạo vào đường đi nóng.

Không nên chạy một phương án lúc máy nhàn rỗi rồi phương án còn lại lúc máy đang tải. Cũng không nên thay đổi nhiều yếu tố cùng lúc, vì khi kết quả đổi ta sẽ không biết nguyên nhân nằm ở đâu.

Một báo cáo có thể ghi:

| Trường | Giá trị cần lưu |
|---|---|
| Máy đo | CPU, số lõi, RAM, loại lưu trữ |
| Phần mềm | OS, runtime/JDK, compiler, phiên bản thư viện |
| Cấu hình | Heap, GC, số luồng, tham số benchmark |
| Dữ liệu | Kích thước, phân bố, seed, working set |
| Workload | Tỷ lệ thao tác, hit/miss, thứ tự truy cập |
| Phương pháp | Warm-up, số vòng đo, số fork, thời lượng |
| Kết quả | Throughput, latency, p95/p99, bộ nhớ, allocation |
| Ghi chú | Outlier, lỗi, điều kiện bất thường |

## 7. Warm-up, JIT và benchmark trên JVM

Trong Java, mã bytecode có thể được trình biên dịch JIT tối ưu sau khi chạy đủ lâu. Một phép đo ngay sau khi khởi động có thể bao gồm chi phí nạp lớp, biên dịch, khởi tạo cấu trúc và các đường chạy chưa được tối ưu.

Vì vậy, cần tách:

- **Setup:** tạo collection, nạp dữ liệu và chuẩn bị chuỗi truy vấn.
- **Warm-up:** chạy các thao tác để runtime ổn định và JIT có cơ hội tối ưu.
- **Measurement:** thu thập số liệu sau warm-up.
- **Fork:** chạy trong JVM tiến trình mới để giảm ảnh hưởng trạng thái tích lũy giữa các lượt thử.

JMH (*Java Microbenchmark Harness*) là công cụ phù hợp để đo microbenchmark trên JVM. Nó xử lý nhiều vấn đề khó như warm-up, fork, tiêu thụ kết quả và đồng bộ vòng đo. Tự dùng System.currentTimeMillis() hoặc một vòng System.nanoTime() duy nhất thường dễ tạo kết quả sai do JIT, dead-code elimination, constant folding hoặc overhead của bộ đo.

JMH có các chế độ đo khác nhau: AverageTime đo thời gian trung bình mỗi thao tác; Throughput đo số thao tác trên một đơn vị thời gian; SampleTime lấy mẫu thời gian để xem phân bố và các phân vị. Ví dụ bên dưới dùng AverageTime, vì vậy nó không tự cung cấp p95/p99. Nếu cần phân vị latency, hãy chạy một benchmark SampleTime riêng và kiểm tra số lượng mẫu cùng độ ổn định của kết quả.

### Ví dụ JMH: so sánh HashMap và TreeMap

Ví dụ sau đo tra cứu thành công và không tìm thấy khóa trong HashMap và TreeMap. Kích thước được chọn là lũy thừa của hai để chuỗi truy vấn có thể quay vòng bằng mặt nạ bit. Mảng truy vấn được tạo và xáo trộn trước khi đo; khóa truy vấn có cùng giá trị nhưng là đối tượng Long riêng để tránh chỉ đo trường hợp cùng tham chiếu đối tượng.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.NavigableMap;
import java.util.Random;
import java.util.TreeMap;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class MapLookupBenchmark {
    @Param({"1024", "65536"})
    public int size;

    private Map<Long, Long> hashMap;
    private NavigableMap<Long, Long> treeMap;
    private Long[] hitKeys;
    private Long[] missKeys;

    private int hitCursor;
    private int missCursor;

    @Setup(Level.Trial)
    public void setup() {
        hashMap = new HashMap<>(size * 2);
        treeMap = new TreeMap<>();

        hitKeys = new Long[size];
        missKeys = new Long[size];

        for (int i = 0; i < size; i++) {
            Long storedKey = Long.valueOf(i);

            hashMap.put(storedKey, storedKey);
            treeMap.put(storedKey, storedKey);

            // Tạo đối tượng truy vấn riêng nhưng bằng nhau theo giá trị.
            hitKeys[i] = Long.valueOf(i);
            missKeys[i] = Long.valueOf((long) size + i);
        }

        shuffle(hitKeys, new Random(17));
        shuffle(missKeys, new Random(29));
    }

    @Benchmark
    public Long hashMapHit() {
        return hashMap.get(nextHitKey());
    }

    @Benchmark
    public Long treeMapHit() {
        return treeMap.get(nextHitKey());
    }

    @Benchmark
    public Long hashMapMiss() {
        return hashMap.get(nextMissKey());
    }

    @Benchmark
    public Long treeMapMiss() {
        return treeMap.get(nextMissKey());
    }

    // Ước lượng chi phí lấy khóa tiếp theo từ chuỗi truy vấn.
    @Benchmark
    public Long querySequenceBaseline() {
        return nextHitKey();
    }

    private Long nextHitKey() {
        return hitKeys[hitCursor++ & (size - 1)];
    }

    private Long nextMissKey() {
        return missKeys[missCursor++ & (size - 1)];
    }

    private static void shuffle(Long[] values, Random random) {
        for (int i = values.length - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);

            Long temporary = values[i];
            values[i] = values[j];
            values[j] = temporary;
        }
    }
}
~~~

Mỗi benchmark method trả về kết quả để JMH tiêu thụ, tránh trình biên dịch loại bỏ thao tác vì kết quả không được sử dụng. Scope.Thread tạo trạng thái riêng cho mỗi luồng benchmark; ví dụ này đo đường đọc không tranh chấp, không đo hiệu năng nhiều luồng trên cùng một map.

Các kích thước trong ví dụ là tham số thử nghiệm, không phải khuyến nghị cho mọi ứng dụng. Với workload thật, hãy thay kiểu khóa, phân bố dữ liệu, tỷ lệ hit/miss và chuỗi truy vấn cho phù hợp. querySequenceBaseline giúp quan sát chi phí lấy phần tử tiếp theo từ mảng truy vấn; không nên trừ máy móc kết quả baseline khỏi các phép đo khác vì chi phí có thể tương tác với tối ưu hóa JIT và cache.

Để đo tải nhiều luồng, cần thiết kế benchmark riêng với trạng thái chia sẻ phù hợp, số luồng rõ ràng và các thao tác đồng thời đúng với hợp đồng của cấu trúc. Một benchmark dùng Scope.Thread không thể đại diện cho tranh chấp trên một collection dùng chung.

## 8. Tránh các lỗi benchmark phổ biến

**Đo quá ít lần.** Một lần chạy có thể bị ảnh hưởng bởi lịch CPU, GC hoặc tác vụ nền. Hãy dùng nhiều vòng warm-up, measurement và fork phù hợp.

**Dùng dữ liệu quá nhỏ.** Nếu toàn bộ dữ liệu nằm trong cache CPU và lặp lại cùng vài khóa, benchmark có thể đo một trường hợp nóng không giống ứng dụng.

**Dùng một khóa cố định.** Tra cứu cùng một khóa liên tục làm dữ liệu và đường đi rất dễ nằm trong cache. Hãy dùng chuỗi truy vấn thay đổi, có phân bố được kiểm soát.

**Tạo dữ liệu trong vùng đo ngoài ý muốn.** Nếu benchmark nhằm đo get, việc tạo khóa ngẫu nhiên, cấp phát chuỗi hoặc xây collection bên trong method sẽ làm sai câu hỏi. Đưa công việc chuẩn bị vào setup, trừ khi nó là phần của workload thật.

**Không tiêu thụ kết quả.** Trình biên dịch có thể loại bỏ phép tính không ảnh hưởng kết quả chương trình. Hãy trả về kết quả hoặc dùng Blackhole của JMH.

**So sánh các thao tác không tương đương.** Ví dụ một cấu trúc đo tìm kiếm thành công còn cấu trúc khác đo tìm kiếm thất bại; hoặc một phương án cập nhật thứ tự LRU còn phương án kia chỉ đọc map. Hãy bảo đảm cùng ngữ nghĩa trước khi so thời gian.

**Bỏ qua chi phí cấp phát.** Một cấu trúc có thể có thời gian thao tác nhỏ nhưng tạo nhiều đối tượng tạm, gây GC và tăng tail latency. Hãy đo allocation và GC nếu runtime có bộ gom rác.

**Không kiểm tra kết quả.** Một cấu trúc chạy nhanh nhưng trả về sai dữ liệu không phải lựa chọn hợp lệ. Trước hoặc sau benchmark, xác minh các phương án tạo cùng kết quả trên bộ dữ liệu kiểm thử.

**Chỉ báo cáo con số tốt nhất.** Chọn lượt chạy nhanh nhất dễ che giấu biến động. Hãy báo cáo trung vị hoặc trung bình phù hợp, độ phân tán, số lần chạy và các phân vị latency cần thiết.

## 9. Đo tải nhiều luồng

Khi nhiều luồng cùng truy cập, kết quả không còn chỉ phụ thuộc cấu trúc dữ liệu. Khóa đồng bộ, false sharing, tranh chấp cache line, phân vùng dữ liệu và cách phân phối công việc đều có thể ảnh hưởng.

Nên thử các mức tải như 1, 2, 4, 8 hoặc số luồng gần với số lõi vật lý của máy. Ghi rõ số luồng benchmark và số luồng ứng dụng. Không giả định throughput tăng tuyến tính theo số luồng; điểm bão hòa thường xuất hiện khi CPU, bộ nhớ hoặc khóa trở thành nút thắt.

Với mỗi cấu trúc, hãy phân biệt:

- **Read-only:** nhiều luồng chỉ đọc dữ liệu không thay đổi.
- **Read-heavy:** phần lớn thao tác đọc, một tỷ lệ nhỏ ghi.
- **Write-heavy:** nhiều thao tác thêm, xóa hoặc cập nhật.
- **Mixed workload:** đọc/ghi xen kẽ theo phân bố thực tế.

Nếu một thao tác logic cần nhiều bước để giữ bất biến, benchmark phải đo cả thao tác hoàn chỉnh. Ví dụ cache LRU cần đồng bộ HashMap và danh sách đôi trong cùng một vùng khóa. Đo riêng HashMap.get() sẽ bỏ qua chi phí chuyển nút và tranh chấp khóa.

Cũng cần đo latency khi tải cao. Throughput tổng thể có thể tăng trong khi p99 xấu đi do các luồng phải chờ khóa lâu hơn.

## 10. Đọc và diễn giải kết quả

Khi có số liệu, đừng chỉ nhìn cột thời gian thấp nhất. Hãy đặt kết quả trong bối cảnh:

- Cấu trúc nào thắng ở kích thước nhỏ, vừa và lớn?
- Điểm giao nhau xuất hiện ở quy mô nào?
- Phương án nào có throughput tốt nhưng p99 cao?
- Chênh lệch có lớn hơn biến động giữa các lần chạy không?
- Cấu trúc nào dùng nhiều bộ nhớ hoặc cấp phát nhiều hơn?
- Kết quả có giữ nguyên khi đổi phân bố khóa hoặc tỷ lệ đọc/ghi không?
- Cấu trúc nào phù hợp với chi phí cập nhật và yêu cầu nhất quán của ứng dụng?

Ví dụ, nếu HashMap nhanh hơn TreeMap cho tra cứu bằng khóa nhưng ứng dụng cần duyệt theo thứ tự và truy vấn khoảng thường xuyên, chỉ số tra cứu đơn lẻ chưa đủ để quyết định. Cần benchmark cả workload tổng thể, gồm truy vấn khoảng, cập nhật và chi phí duy trì thứ tự.

Một bảng kết quả nên ghi rõ đơn vị và kịch bản:

| Cấu trúc | Kích thước | Workload | Throughput | p95 | p99 | Bộ nhớ / allocation |
|---|---:|---|---:|---:|---:|---|
| Phương án A | ... | ... | ... | ... | ... | ... |
| Phương án B | ... | ... | ... | ... | ... | ... |

Không điền số đo giả định vào báo cáo. Nếu dùng dữ liệu minh họa, hãy ghi rõ đó là dữ liệu mô phỏng, không phải kết quả đo trên máy.

## 11. Quy trình benchmark có thể lặp lại

Một quy trình thực tế có thể thực hiện theo thứ tự:

1. **Nêu câu hỏi:** ví dụ “HashMap hay TreeMap phù hợp hơn cho tra cứu khóa và cập nhật ở workload này?”
2. **Định nghĩa ngữ nghĩa:** xác nhận các phương án trả về cùng kết quả và hỗ trợ đúng thao tác cần đo.
3. **Mô tả workload:** số phần tử, tỷ lệ thao tác, hit/miss, phân bố khóa, working set và mức đồng thời.
4. **Chuẩn bị dữ liệu:** dùng seed cố định, tạo dữ liệu ngoài vùng đo và lưu lại cấu hình.
5. **Chọn công cụ:** dùng JMH cho microbenchmark JVM; dùng benchmark tích hợp hoặc replay trace cho workload lớn hơn.
6. **Warm-up và đo:** chạy nhiều iteration và fork; giữ cấu hình giống nhau giữa các phương án.
7. **Thu thập nhiều chỉ số:** throughput, latency, phân vị, bộ nhớ, allocation, GC và mức tranh chấp nếu liên quan.
8. **Lặp với kịch bản khác:** thay kích thước, phân bố, tỷ lệ thao tác và số luồng.
9. **Kiểm tra tính đúng:** so sánh kết quả với mô hình tham chiếu hoặc bộ kiểm thử độc lập.
10. **Lưu báo cáo:** ghi môi trường, dữ liệu, seed, tham số, kết quả thô và nhận xét.

Khi benchmark được chạy lại sau một thay đổi code hoặc nâng cấp runtime, hãy dùng cùng bộ cấu hình để so sánh. Một báo cáo có thể tái tạo giúp phân biệt cải thiện thật với biến động môi trường.

## 12. Từ kết quả đo đến quyết định cấu trúc dữ liệu

Chọn cấu trúc dựa trên toàn bộ yêu cầu, không chỉ một thao tác:

- Nếu cần truy cập theo chỉ số và duyệt tuần tự nhiều, mảng động thường có locality tốt.
- Nếu cần thêm/xóa ở hai đầu thường xuyên, deque hoặc danh sách phù hợp hơn tùy cách truy cập.
- Nếu cần tìm theo khóa và không cần thứ tự, bảng băm là ứng viên mạnh.
- Nếu cần thứ tự khóa, truy vấn khoảng và tìm kiếm ổn định theo logarit, cây tìm kiếm cân bằng có thể phù hợp.
- Nếu cần lấy phần tử ưu tiên nhất liên tục, heap thường phù hợp.
- Nếu cần cache có giới hạn và loại mục theo độ gần đây, có thể kết hợp HashMap với danh sách đôi để xây LRU.

Sau khi chọn được ứng viên, hãy kiểm tra thêm các yêu cầu ngoài hiệu năng: tính đúng đắn, khả năng cập nhật đồng thời, bộ nhớ tối đa, độ phức tạp triển khai, khả năng bảo trì và hành vi khi tải tăng đột biến.

## Kết luận

Đo hiệu năng có ý nghĩa khi dữ liệu, phân bố truy cập và chuỗi thao tác phản ánh ứng dụng cần phục vụ. Big-O cho biết xu hướng tăng trưởng; benchmark cho biết hành vi trên workload và môi trường cụ thể. Hãy chuẩn bị dữ liệu đại diện, tách setup khỏi vùng đo, warm-up runtime, dùng công cụ phù hợp như JMH, đo throughput cùng latency và bộ nhớ, lặp lại thử nghiệm và kiểm tra tính đúng đắn. Quyết định cuối cùng cần dựa trên workload tổng thể và các bất biến mà cấu trúc dữ liệu phải duy trì.
