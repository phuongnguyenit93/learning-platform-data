# Điều tra GC, memory pressure và lỗi ứng dụng tái xuất hiện

Một dịch vụ Java có thể chậm dần, tăng bộ nhớ rồi tạm ổn sau khi restart. Vài giờ sau, timeout và exception lại xuất hiện. Chuỗi sự kiện này tạo ra một giả thuyết hữu ích, nhưng chưa đủ để kết luận dịch vụ bị memory leak hoặc GC là nguyên nhân gốc.

Bài thực hành dùng Datadog để nối runtime metrics, metrics của tiến trình/container, APM traces, logs và profiles trong cùng một cuộc điều tra. Đối tượng minh họa là ứng dụng Spring Boot `orders-api` trong môi trường `lab`. Người học sẽ tạo tải có giới hạn, xác định từng JVM, phân biệt cấp phát tạm thời với dữ liệu được giữ lại, rồi kiểm tra lỗi tái xuất hiện theo phiên bản.

Các số liệu và tình huống trong bài là dữ liệu minh họa do bài học đặt ra. Khi áp dụng, ghi lại kết quả thực tế của môi trường; không dùng các số này làm ngưỡng mặc định cho hệ thống khác.

## 1. Kết quả cần đạt và phạm vi thực hành

Khi hoàn thành, bạn cần trả lời được năm câu hỏi bằng bằng chứng:

1. Bộ nhớ nào đang tăng: Java heap, vùng ngoài heap, bộ nhớ tiến trình hay bộ nhớ được tính cho container?
2. GC đang thu hồi hiệu quả hay tiêu tốn nhiều tài nguyên trong khi lượng dữ liệu còn sống tiếp tục tăng?
3. Độ trễ và lỗi xuất hiện trước hay sau biến động bộ nhớ/GC, trên JVM nào?
4. Lỗi mới có đến từ bản sửa, từ instance cũ, từ dữ liệu cũ được xử lý lại hay từ một nguyên nhân khác?
5. Sau thay đổi, hệ thống ổn định dưới điều kiện nào và còn điều gì chưa được chứng minh?

Bộ đầu ra của buổi thực hành gồm một dashboard điều tra, một timeline có mốc thời gian tuyệt đối, bảng giả thuyết, liên kết đến các bằng chứng và kết luận kiểm chứng bản sửa. Bạn có thể lưu phần diễn giải trong Notebook hoặc tài liệu vận hành của nhóm.

Bài học giả định ứng dụng đã chạy được và đã có đường gửi dữ liệu đến Datadog. Nếu chỉ có traces mà chưa có runtime metrics hoặc profiles, hoàn thành bước kiểm tra tín hiệu trước khi tạo tải. Thiếu một nguồn dữ liệu phải được ghi thành giới hạn quan sát.

Dùng một môi trường thử nghiệm có hạn mức tài nguyên riêng. Không cần gây cạn bộ nhớ hay làm chết tiến trình để đạt mục tiêu học tập. Một đường heap tăng có giới hạn vẫn đủ để luyện cách đặt giả thuyết và phân biệt các dạng áp lực bộ nhớ.

## 2. Vẽ bản đồ bộ nhớ trước khi nhìn phần trăm sử dụng

Ba lớp quan sát thường xuất hiện cạnh nhau nhưng đo những đại lượng khác nhau:

| Lớp | Câu hỏi cần trả lời | Cách hiểu trong cuộc điều tra |
| --- | --- | --- |
| Java heap | Bao nhiêu không gian heap đang dùng, đã committed và có thể mở rộng đến đâu? | Gắn với đối tượng Java và hoạt động thu gom |
| Tiến trình JVM | Tiến trình chiếm bộ nhớ vật lý như thế nào? | Bao gồm nhiều thành phần ngoài heap |
| Container hoặc máy chủ | Cơ chế giới hạn đang tính những khoản bộ nhớ nào? | Phải đọc định nghĩa metric và phạm vi giới hạn cụ thể |

Heap used, committed và maximum không phải ba khoản để cộng. Used là phần đang sử dụng trong heap; committed là dung lượng JVM đã cam kết cho heap; maximum là giới hạn heap được báo cáo. Tương tự, không cộng RSS của tiến trình với heap used để tính “tổng bộ nhớ”, vì có phần chồng lấn.

Ngoài heap, cần nghĩ đến direct buffers, metaspace, code cache, stack của các thread và bộ nhớ native. Đây là danh sách định hướng điều tra, không phải một công thức kế toán có thể áp dụng bằng cách cộng mọi metric đang thấy. Một số phép đo không có cùng cách tính, thời điểm lấy mẫu hoặc phạm vi.

Trong container, đọc kỹ metric đang là usage, working set, RSS hay một giá trị khác. Bộ nhớ của sidecar cũng cần được xét đúng phạm vi: giới hạn của container ứng dụng và tổng quan của Pod phục vụ hai câu hỏi khác nhau.

Ví dụ: heap used quanh 350 MiB nhưng bộ nhớ container tiến gần giới hạn 1 GiB. Tăng heap chưa phải bước suy luận hợp lý. Cần kiểm tra phần ngoài heap và cách hệ thống tính memory trước. Ngược lại, heap used cao nhưng giảm rõ sau GC, latency ổn và còn đủ headroom có thể là hành vi bình thường của workload.

## 3. Chốt danh tính của từng lần chạy

Mỗi lần điều tra bắt đầu bằng một phiếu ngữ cảnh. Không chỉ ghi tên service:

| Thông tin | Giá trị minh họa | Mục đích |
| --- | --- | --- |
| Môi trường | `lab` | Tránh trộn với staging hoặc production |
| Service | `orders-api` | Nối các tín hiệu của ứng dụng |
| Phiên bản ứng dụng | `gc-lab-a` | So sánh trước và sau thay đổi |
| JVM cụ thể | runtime ID và instance/pod tương ứng | Tách các lần khởi động |
| Runtime | JDK distribution, phiên bản đầy đủ, GC collector | Giải thích khác biệt đo lường |
| Thu thập | Agent, Java tracer/SDK, profiler đã bật hay chưa | Xác định khả năng có tín hiệu |
| Tài nguyên | Heap flags, CPU quota, memory limit | Đọc mức sử dụng trong đúng giới hạn |
| Workload | Request rate, concurrency, payload, dataset | Tạo phép so sánh có ý nghĩa |
| Thời gian | UTC, mốc bắt đầu/kết thúc, thời điểm restart | Nối sự kiện theo cùng đồng hồ |

`version` ở đây là phiên bản ứng dụng do nhóm triển khai khai báo. Ghi riêng phiên bản Agent, tracer và JDK; một giá trị `version` trên service không thay thế cho ba thông tin đó.

Đối với Java runtime metrics, Datadog hỗ trợ tag `runtime_id` để nối metric với từng lần chạy ứng dụng. Khi đối chiếu trong giao diện, bảo đảm `env` khớp chính xác giữa các tín hiệu. [Datadog Runtime Metrics](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/).

Dựng bảng ánh xạ runtime ID → container/pod → phiên bản → thời gian sống. Sau restart, tạo một hàng mới. Không nối hai đường heap của hai lần chạy thành một chuỗi liên tục rồi nhận xét rằng “heap đã tự giảm”.

Nếu có hai replica, giữ chúng tách biệt trong các biểu đồ đầu tiên. Trung bình của một JVM ổn định và một JVM tăng liên tục có thể che giấu đúng tiến trình cần điều tra.

## 4. Xác nhận đường truyền runtime metrics và profiling

Với ứng dụng Java đã gắn Datadog SDK, cấu hình minh họa cho đường gửi runtime metrics qua DogStatsD như sau. Đây là nội dung cấu hình của ứng dụng, không phải một bộ lệnh triển khai:

```text
DD_ENV=lab
DD_SERVICE=orders-api
DD_VERSION=gc-lab-a
DD_RUNTIME_METRICS_ENABLED=true
DD_RUNTIME_METRICS_RUNTIME_ID_ENABLED=true
DD_AGENT_HOST=<dia-chi-Agent-ma-ung-dung-truy-cap-duoc>
DD_DOGSTATSD_PORT=8125
DD_PROFILING_ENABLED=true
```

Thay placeholder bằng địa chỉ phù hợp topology. Với lựa chọn DogStatsD, Agent nhận metrics qua UDP 8125 theo cấu hình mặc định; networking của container phải cho phép đường truyền tương ứng. Traces đang đến được Agent không chứng minh runtime metrics cũng đến được. [Datadog Runtime Metrics](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/).

Profiler được tích hợp trong Datadog Java SDK và được bật bằng cấu hình profiling. Kiểm tra ma trận tương thích JDK, hệ điều hành và SDK trước khi chọn profile type; danh sách hỗ trợ giữa Linux và Windows có khác biệt. [Bật Java Continuous Profiler](https://docs.datadoghq.com/profiler/enabling/java/).

Thực hiện kiểm tra bằng dữ liệu đã đến Datadog:

- Có heap metric của đúng `env:lab`, `service:orders-api` và runtime đang sống.
- Có trace mới tạo từ một request thử nghiệm, đúng phiên bản ứng dụng.
- Có application log với thời gian sự kiện và định danh instance.
- Có profile trong khoảng thử nghiệm, thuộc đúng service và phiên bản.
- Có metric tiến trình/container nếu cần so sánh heap với giới hạn hạ tầng.

Nếu thiếu profile, ghi rõ profile nào thiếu và kiểm tra tương thích/cấu hình. Không suy rằng profile trống nghĩa là ứng dụng không cấp phát bộ nhớ. Nếu runtime metrics mất trong khi traces vẫn đến, kiểm tra riêng exporter, địa chỉ Agent, giao thức, tags và mạng.

Chỉ bắt đầu kịch bản tải khi ít nhất dữ liệu heap, hoạt động request và định danh JVM đã được xác nhận. Các bước phân tích cần Live Heap có thể được đánh dấu chưa thực hiện nếu nền tảng không hỗ trợ.

## 5. Lập danh mục metric và xây dashboard theo từng JVM

Bắt đầu từ một bảng nhỏ, có kiểm tra metadata trong tài khoản đang dùng:

| Metric Java tham khảo | Nội dung cần đọc |
| --- | --- |
| `jvm.heap_memory` | Heap used, đơn vị byte |
| `jvm.heap_memory_committed` | Heap committed, đơn vị byte |
| `jvm.heap_memory_max` | Heap maximum, đơn vị byte |

Các tên và đơn vị trên thuộc bộ Java runtime metrics của Datadog. Kiểm tra thêm metrics GC thực sự có trong môi trường; tên chứa `count` hoặc `time` chưa đủ để quyết định cách biến đổi dữ liệu. [Datadog Runtime Metrics](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/).

Hai truy vấn khởi đầu để kiểm tra heap từng runtime:

```text
max:jvm.heap_memory{env:lab,service:orders-api} by {runtime_id}
max:jvm.heap_memory_max{env:lab,service:orders-api} by {runtime_id}
```

Giữ đơn vị byte hoặc chuyển đồng nhất sang MiB trong hiển thị. Khi tính tỷ lệ used/max, ghép hai giá trị của cùng JVM và cùng thời điểm. Không lấy tổng used của nhiều replica chia cho max của một replica.

Dashboard thực hành có sáu nhóm:

1. Lưu lượng request, lỗi và latency theo service/phiên bản.
2. Heap used, committed và max theo runtime ID.
3. GC activity cùng phép đo pause hoặc thời gian GC đã xác định nguồn.
4. Bộ nhớ tiến trình/container, giới hạn và số lần restart.
5. Allocation/profile trong những cửa sổ được chọn.
6. Timeline deployment, thay đổi workload và các lỗi đại diện.

Với GC, ghi bên cạnh widget: collector, metric type, unit, phép rollup và ý nghĩa thống kê. Counter tích lũy có thể reset khi restart; rate đã được tính sẵn không nên lại bị lấy rate. Thời gian thu gom tích lũy, tỷ lệ thời gian GC và phân phối từng pause là ba phép đo khác nhau.

Nếu không có histogram pause, đừng gắn nhãn p99 GC pause cho một biểu đồ tổng thời gian GC. Có thể dùng GC events/logs hoặc nguồn đo khác được xác nhận để bổ sung. Sự rõ ràng của nhãn widget giúp tránh một kết luận sai ngay từ dữ liệu đầu vào.

## 6. Lấy baseline và đọc hình dạng của heap

Chạy một workload nhỏ, cố định và ghi lại thời gian warm-up. Tách giai đoạn khởi động khỏi giai đoạn dùng để so sánh: class loading, khởi tạo cache và JIT có thể làm đoạn đầu khác hẳn hành vi ổn định.

Một baseline minh họa:

```text
Môi trường: lab
Service / version: orders-api / gc-lab-a
Số replica: 1
Tải: 5 request/giây, concurrency tối đa 2
Payload: khoảng 8 KiB, cùng tập dữ liệu giả lập
Warm-up: 3 phút
Quan sát ổn định: 10 phút
Mốc thời gian: ghi UTC tuyệt đối ở cả đầu và cuối
```

Đây là điểm xuất phát cho một môi trường đủ tài nguyên; giảm tải nếu máy thử nghiệm nhỏ. Không tăng tải chỉ vì muốn có một hình răng cưa rõ hơn.

Trong mỗi chu kỳ quan sát, ghi heap trước/sau các sự kiện GC đã xác định. Giá trị thấp nhất của một bucket metric chỉ là đáy được lấy mẫu; chưa chắc đúng thời điểm ngay sau GC. Nếu cần kết luận về bộ nhớ sau thu gom, đối chiếu với GC event hoặc nguồn có thời điểm thu gom.

Ba hình dạng cần phân biệt:

| Hình dạng minh họa | Giả thuyết ban đầu | Bằng chứng cần bổ sung |
| --- | --- | --- |
| Heap tăng rồi giảm, vùng đáy tương đối ổn định | Vòng đời đối tượng và thu gom có thể bình thường | Latency, chi phí GC, workload ổn định |
| Nhiều đỉnh/chu kỳ hơn, vùng đáy gần mức cũ | Cấp phát tạm thời tăng | Allocation profile và số byte/request |
| Vùng đáy tăng qua các lần thu gom so sánh được | Lượng dữ liệu còn sống tăng | Live Heap, tuổi tiến trình, cache/backlog và thời gian giữ |

Một cache có giới hạn có thể làm vùng đáy tăng đến khi đạt trạng thái ổn định. Vì vậy, “đáy tăng trong 5 phút” là một quan sát, chưa phải chứng minh leak. Cần xem nó có đạt plateau trong điều kiện giữ nguyên tải và dữ liệu hay không.

Ghi thêm bộ nhớ tiến trình/container trong cùng khoảng thời gian. Nếu heap ổn nhưng bộ nhớ ở lớp ngoài tăng, chuyển hướng điều tra thay vì cố ép mọi triệu chứng vào giả thuyết Java heap leak.

## 7. Thiết kế ba lượt thử có thể so sánh

Chuẩn bị ba lượt thử độc lập. Trở về trạng thái baseline trước mỗi lượt; ghi rõ nếu bạn phải restart để đặt lại trạng thái. Không dùng một lần restart âm thầm để làm đẹp biểu đồ.

| Lượt | Thay đổi duy nhất | Điều muốn quan sát | Điều không được suy diễn |
| --- | --- | --- | --- |
| A: churn | Tạo thêm đối tượng tạm thời trong một đường xử lý | Allocation và tác động lên GC/latency | Allocation cao tự động là leak |
| B: retention có giới hạn | Giữ một lượng payload tối đa đã tính trước | Heap/live data tăng rồi có thể ổn định | Plateau có giới hạn là leak không giới hạn |
| C: lỗi quay lại | Bật/tắt một nhánh ném exception có kiểm soát qua các phiên bản lab | Cách phân biệt regression với instance cũ | Mọi exception sau deployment đều do bản mới |

Đặt ngân sách trước khi chạy. Ví dụ, phần payload được giữ trong lượt B tối đa 8 MiB; đây chưa bao gồm object header và cấu trúc chứa. Chỉ dùng cấu hình này nếu môi trường thực hành còn đủ headroom. Với máy nhỏ, giảm số entry hoặc kích thước block.

Điều kiện dừng do người thực hành đặt ra có thể gồm: latency vượt hai lần baseline liên tiếp, lỗi request vượt mức chấp nhận của lab, bộ nhớ tiến gần giới hạn đã chốt, hoặc một nguồn telemetry chính bị mất. Khi chạm điều kiện dừng, ngắt tác nhân thử nghiệm và ghi mốc thời gian. Mục tiêu là thu bằng chứng đủ dùng.

Giữ workload đầu vào cố định giữa các lượt: cùng concurrency, payload, thời lượng và cách chọn dữ liệu. Nếu thay đổi workload, mở một lượt thử mới. Với cơ chế retry, phải biết nó có hoạt động hay không; 5 request/giây từ client có thể tạo nhiều lần xử lý bên trong.

Các nhánh thử chỉ được gọi trong môi trường lab. Dùng dữ liệu giả lập, tên đường xử lý rõ ràng và một cơ chế tắt. Bài học không yêu cầu tạo public endpoint cho hành vi giữ bộ nhớ.

## 8. Mã minh họa cho churn và retention có giới hạn

Lớp dưới đây minh họa hai cơ chế để gắn vào một ứng dụng lab sẵn có. Nó không phải một ứng dụng Spring Boot hoàn chỉnh. Gọi tuần tự trong lượt thử đầu tiên để dễ giải thích kết quả; dùng cùng kích thước block khi so sánh.

```java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Deque;

public final class MemoryLab {
    private static final int MAX_BLOCK_BYTES = 32 * 1024;
    private static final int MAX_TRANSIENT_BLOCKS = 32;
    private static final int MAX_RETAINED_BLOCKS = 256;

    private final Deque<byte[]> retained = new ArrayDeque<>();
    private volatile int checksum;

    public int transientWork(int blocks, int blockBytes) {
        checkBlockSize(blockBytes);
        if (blocks < 1 || blocks > MAX_TRANSIENT_BLOCKS) {
            throw new IllegalArgumentException("blocks out of lab range");
        }

        int result = 0;
        for (int i = 0; i < blocks; i++) {
            byte[] payload = new byte[blockBytes];
            Arrays.fill(payload, (byte) i);
            result += Arrays.hashCode(payload);
        }
        checksum = result;
        return checksum;
    }

    public synchronized int retainOne(int blockBytes) {
        checkBlockSize(blockBytes);
        if (retained.size() >= MAX_RETAINED_BLOCKS) {
            retained.removeFirst();
        }
        byte[] payload = new byte[blockBytes];
        Arrays.fill(payload, (byte) 7);
        retained.addLast(payload);
        return retained.size();
    }

    public synchronized void releaseRetained() {
        retained.clear();
    }

    private static void checkBlockSize(int blockBytes) {
        if (blockBytes < 1 || blockBytes > MAX_BLOCK_BYTES) {
            throw new IllegalArgumentException("blockBytes out of lab range");
        }
    }
}
```

Với cấu hình tối đa, `transientWork` tạo payload tổng cộng 1 MiB cho mỗi lần gọi. Các tham chiếu trong phương thức không được đưa vào một bộ sưu tập sống lâu. Tuy nhiên, phương thức cũng tiêu thụ CPU để ghi và tính hash; khi latency tăng, phải phân biệt chi phí tính toán với chi phí GC.

`retainOne` giữ tối đa 256 block. Nếu mỗi block là 32 KiB thì payload đang được giữ tối đa 8 MiB, cộng overhead. Sau khi đủ entry, mỗi lần thêm loại một entry cũ trước; đây là mô hình retention có giới hạn. Việc nêu rõ cơ chế này giúp bạn biết kết quả kỳ vọng từ thiết kế, thay vì gán tên “leak” cho mọi biểu đồ đi lên.

Một trình tự thực hành:

1. Ghi baseline và số lần gọi thành công.
2. Lượt A: gọi `transientWork` với tham số cố định trong một khoảng ngắn đã chốt; sau đó dừng và quan sát.
3. Đặt lại điều kiện thử. Lượt B: gọi `retainOne` đến khi đạt giới hạn; tiếp tục một khoảng quan sát ngắn.
4. Gọi `releaseRetained` một lần trong lab và ghi thời điểm.
5. Quan sát những lần GC tự nhiên tiếp theo; không coi thời điểm clear collection là thời điểm bộ nhớ chắc chắn đã được thu hồi.

Số byte cấp phát trong chương trình không bảo đảm tạo ra một độ lớn y hệt trên mọi profile. Trình biên dịch, sampling và phần việc khác của ứng dụng ảnh hưởng dữ liệu nhìn thấy. Nếu tín hiệu nhỏ so với độ phân giải hiện có, ghi giới hạn đó hoặc dùng profile phù hợp; không tự tăng ngân sách cho đến khi gây áp lực nguy hiểm.

## 9. Dùng đúng loại profile để chọn đường mã cần xem

Trong Java profiling, Allocations/Allocated Memory bao gồm cả đối tượng được cấp phát rồi đã được thu hồi; Live Heap hướng đến đối tượng hoặc bộ nhớ còn chưa được thu gom. CPU profile của Java không bao quát mọi hoạt động nội bộ của JVM. Vì vậy, không dùng một flame graph CPU như phép đo toàn bộ chi phí GC. [Datadog Profile Types](https://docs.datadoghq.com/profiler/profile_types/).

Mở hai cửa sổ có cùng độ dài: baseline và lượt thử. Giữ cùng service, phiên bản và nhóm instance trước khi so sánh. Nếu UI cho phép lọc đến runtime cụ thể, xác nhận nó trùng với JVM trên dashboard; nếu chỉ lọc được nhóm rộng hơn, ghi rõ phạm vi của profile.

Đối với lượt A, tìm đường mã `transientWork` hoặc các phương thức được gọi từ đó trong profile allocation. Hỏi:

- Tỷ trọng và lượng cấp phát có tăng cùng số lần gọi không?
- So sánh theo request hoặc theo đơn vị công việc có còn tăng không?
- Đường mã tăng allocation có phải đường mã tạo latency hay chỉ là tác vụ chạy đồng thời?
- Sau khi dừng tác nhân, lượng cấp phát và chi phí quan sát được có về gần baseline không?

Đối với lượt B, xem bằng chứng về lượng dữ liệu được giữ qua thời gian. Profile có thể giúp chọn lớp đối tượng và stack cấp phát để điều tra; cần đọc cơ chế giữ tham chiếu trong mã để giải thích vì sao dữ liệu còn sống. Stack cấp phát chỉ ra nơi đối tượng được tạo, chưa chắc là nơi đang giữ nó.

Nếu Live Heap không có trên nền tảng/JDK đang dùng, nêu rõ bước này chưa thực hiện. Có thể phối hợp heap trend, kiểm tra cấu trúc giữ dữ liệu và công cụ chẩn đoán JVM phù hợp. Không thay biểu đồ allocation bằng nhãn Live Heap.

Kết quả mong đợi của bài lab là tìm được đường mã ứng viên, không phải suy ra chính xác mọi byte retained chỉ từ một profile. Với dữ liệu giữ có giới hạn, quan sát plateau và phản ứng sau khi clear collection giúp kiểm tra giả thuyết về vòng đời đối tượng.

## 10. Nối GC với latency bằng timeline và phản chứng

Lập một bảng thời gian trước khi viết kết luận nguyên nhân. Dùng mốc tuyệt đối và phân biệt thời gian sự kiện với thời gian dữ liệu đến Datadog.

Ví dụ giả lập:

| Thời điểm UTC | Quan sát | Phạm vi | Diễn giải còn cần kiểm tra |
| --- | --- | --- | --- |
| 09:10:00 | Bắt đầu lượt A | runtime R1 | Tác nhân đã biết |
| 09:10:20 | Allocation tăng | profile của R1 hoặc nhóm chứa R1 | Xác nhận đúng đường mã |
| 09:10:25 | Hoạt động GC tăng | R1 | Xác nhận loại metric và collector |
| 09:10:30 | p95 request tăng | phiên bản lab A | Tìm request trên R1 |
| 09:10:35 | Timeout bắt đầu | một endpoint | Kiểm tra dependency và deadline |
| 09:11:00 | Dừng tác nhân | R1 | Quan sát khả năng hồi phục |

Đây là một thứ tự phù hợp với giả thuyết allocation → GC pressure → latency, nhưng chưa chứng minh chuỗi nguyên nhân. Có thể CPU dùng để tạo payload làm request chậm ngay cả khi GC chưa đáng kể. Một dependency chậm cũng có thể giữ nhiều request đang bay, làm tăng lượng dữ liệu sống trong heap.

Chọn vài slow traces trong chính khoảng đó. Đọc critical path, thời gian ở ứng dụng, dependency, lock/I/O nếu có tín hiệu phù hợp. Một span dài có thể chứa nhiều dạng chờ; nó không tự ghi rõ toàn bộ thời gian dừng của JVM.

Dùng các câu hỏi phản chứng:

- Replica không nhận nhánh thử có cùng bị chậm không?
- Khi dừng allocation thử nghiệm, latency có giảm trong khi request rate giữ nguyên không?
- Heap tăng nhưng GC không đổi thì cần xem workload đang giữ gì?
- GC tăng sau khi dependency đã chậm thì giả thuyết ban đầu có bị đảo chiều không?
- CPU quota có khiến tiến trình thiếu thời gian chạy và làm kéo dài xử lý không?

Một vòng khuếch đại cần chú ý là timeout → retry → nhiều công việc đồng thời → tăng allocation/retention → thêm latency. Muốn khẳng định có vòng này, cần thấy cả số lần thử và số công việc thực thi, không chỉ tổng request ngoài cổng.

Kết luận nên ở dạng: “Các tín hiệu X, Y, Z phù hợp với giả thuyết H; chưa loại trừ K vì thiếu bằng chứng M.” Khi chưa có GC events đủ chi tiết, không gán toàn bộ phần tăng latency cho pause GC.

## 11. Phân biệt OutOfMemoryError, OOM kill và restart

Không cần cố tạo các tình huống kết thúc tiến trình trong lab. Có thể luyện phân loại bằng sự kiện đã có hoặc bảng mô phỏng sau:

| Quan sát | Có thể kết luận ban đầu | Cần kiểm tra tiếp |
| --- | --- | --- |
| Log có `java.lang.OutOfMemoryError` | JVM đã báo một dạng lỗi cấp phát tài nguyên | Thông điệp cụ thể, heap/native/direct/thread, thời điểm và tiến trình |
| Container có lý do `OOMKilled` | Có bằng chứng nền tảng về kết thúc do OOM | Giới hạn áp dụng, phạm vi container/node, các metric trước khi chết |
| Exit code 137 | Tiến trình bị kết thúc theo đường có thể liên quan SIGKILL trong môi trường phù hợp | Lý do kết thúc và sự kiện nền tảng; riêng mã này chưa chứng minh OOM |
| Restart count tăng | Một lần chạy đã được thay thế | Liveness failure, deployment, crash, OOM hoặc thao tác vận hành |
| Heap giảm mạnh cùng runtime ID mới | Đang nhìn một lần chạy mới | Không coi đó là bằng chứng tiến trình cũ tự hồi phục |

Trong Kubernetes, sự kiện vượt giới hạn bộ nhớ có thể đi kèm trạng thái container `OOMKilled` và lần chạy mới theo restart policy. Đọc trạng thái kết thúc cùng events thay vì suy từ biểu đồ heap. [Kubernetes: memory requests và limits](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/).

Khi ứng dụng bị kết thúc từ bên ngoài, nó có thể không kịp ghi một Java exception cuối cùng hoặc gửi profile cuối. Khoảng trống telemetry gần lúc chết phải được giữ trong hồ sơ điều tra.

Với một `OutOfMemoryError`, ghi toàn bộ loại lỗi và thông điệp đã loại bỏ dữ liệu nhạy cảm. Lỗi Java heap space, direct buffer hay việc không tạo được native thread dẫn đến các hướng điều tra khác nhau. Không gom tất cả dưới một nhãn “heap đầy”.

Nếu có nhu cầu giảm tác động bằng restart, lưu các liên kết và định danh đang có trước khi làm. Sau restart, giữ cửa sổ trước sự cố để tiếp tục điều tra. Việc dịch vụ tạm hồi phục chỉ xác nhận trạng thái đã được đặt lại; chưa xác nhận nguyên nhân gốc đã được sửa.

## 12. Điều tra lỗi tái xuất hiện theo phiên bản và lần chạy

Dựng lượt C bằng một nhánh lỗi hữu hạn trong lab: với một tập mã yêu cầu giả lập cố định, bản `gc-lab-a` ném một exception đã biết; bản `gc-lab-b` sửa điều kiện đó. Chỉ phát một batch nhỏ có số lượng được ghi lại. Không tạo vòng lặp ném exception liên tục.

Sau khi bản B hoạt động, tạo các thẻ tình huống để phân tích:

| Tình huống | Bằng chứng phân biệt | Kết luận có thể chấp nhận |
| --- | --- | --- |
| Exception mới thuộc runtime bản A còn sống | Version và instance chỉ về A | Rollout hoặc traffic chưa rời bản cũ |
| Log đến muộn, thời gian sự kiện trước bản B | Event timestamp và ingestion time khác nhau | Chưa chứng minh lỗi xảy ra lại sau sửa |
| B xử lý lại một message cũ rồi phát lỗi | Thời điểm xử lý mới, dữ liệu nghiệp vụ cũ | Cần kiểm tra bản sửa và cơ chế replay |
| B gặp exception cùng tên nhưng stack/điều kiện khác | Đường mã hoặc dữ liệu khác | Có thể là một lỗi khác |
| B gặp lại đúng điều kiện đã sửa | Runtime, version, input và stack khớp | Ứng viên regression cần xác minh |

Nếu dùng Datadog Error Tracking, issue đã RESOLVED có thể được mở lại khi lỗi xảy ra ở phiên bản mới theo cơ chế regression; dữ liệu không có version cũng ảnh hưởng cơ chế này. Xem Activity Timeline và các phiên bản lỗi đã biết. Nhãn Regression là một tín hiệu cần điều tra cùng lịch sử triển khai. [Datadog Regression Detection](https://docs.datadoghq.com/error_tracking/regression_detection/).

Ngay cả khi không có Error Tracking, bạn vẫn làm được bảng đối chiếu bằng logs và APM. Dùng exception type, stack, service, version, instance, thời gian và tập input đã kiểm soát. Trace ID giúp mở một lần xử lý cụ thể khi trace đó còn có thể truy vấn.

Không đặt user ID, request ID hoặc toàn bộ exception message thành tag metric để đếm mỗi biến thể lỗi. Giữ định danh có độ phân tán cao trong sự kiện cần điều tra và chọn các chiều tổng hợp có giới hạn, chẳng hạn service, environment và version được quản lý.

Kết quả của lượt C phải nêu rõ điều kiện tái hiện và nhóm phiên bản bị ảnh hưởng. Câu “lỗi vẫn còn trên service” chưa đủ để xác định bản B có lỗi hay một nhóm instance cũ vẫn đang phục vụ.

## 13. Bổ sung chẩn đoán JVM khi dữ liệu chưa đủ

Ưu tiên những tín hiệu đã thu thập được trước khi mở thêm công cụ chẩn đoán. Nếu cần hỏi trực tiếp JVM trong lab, chọn đúng PID của lần chạy đang điều tra, đúng namespace/container và tài khoản phù hợp.

Ví dụ cú pháp; thay `<PID>` bằng PID đã xác nhận trước khi sử dụng:

```text
jcmd <PID> help
jcmd <PID> VM.version
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
jcmd <PID> JFR.check
```

`jcmd` yêu cầu ngữ cảnh máy và quyền người dùng phù hợp với JVM. Dùng `help` để xem lệnh thực sự được hỗ trợ. Không dùng PID 0 trong bài thực hành vì nó có thể gửi yêu cầu đến tất cả JVM. `GC.heap_info` có mức tác động Medium theo tài liệu JDK 21; heap dump và class histogram có thể có tác động cao hơn. [Oracle JDK 21: jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html).

Ghi mỗi lần lấy chẩn đoán vào timeline. Một phép đo được thu sau khi đổi workload hoặc restart không đại diện cho trạng thái tại thời điểm lỗi.

Nếu xem GC logs hoặc JFR recording đã có, ghi lại collector, thời gian JVM uptime và phép chuyển sang thời gian tuyệt đối. Tránh ghép một log theo uptime của JVM cũ với metrics của JVM mới chỉ vì tên pod gần giống nhau.

Heap dump là một bước riêng khi cần phân tích quan hệ tham chiếu sâu hơn. Trước khi thu, phải có chỗ lưu đủ, phạm vi truy cập phù hợp và phương án tránh làm xấu thêm tình trạng dịch vụ. Nội dung dump có thể chứa dữ liệu ứng dụng. Bài lab cơ bản không cần dump để chứng minh lớp minh họa có một deque giữ tối đa số entry đã biết.

Không gọi `System.gc()` hoặc một lệnh ép GC như bước mặc định để “làm sạch” số liệu. Nó thay đổi điều kiện thí nghiệm và hành vi cụ thể còn phụ thuộc runtime. Nếu một thí nghiệm riêng cần ép thu gom, phải ghi rõ giả định, tác động và không trộn kết quả đó với baseline thu gom tự nhiên.

Đầu ra của bước này là bằng chứng bổ sung cho một câu hỏi cụ thể: heap thực tế của PID nào, flags nào đang có hiệu lực, hoặc thời điểm thu gom nào trùng với biến động. Không thu mọi loại dump chỉ vì công cụ cho phép.

## 14. Chọn thay đổi theo cơ chế đã có bằng chứng

Sau các lượt thử, lập bảng giả thuyết và chọn một thay đổi chính cho vòng kiểm chứng tiếp theo:

| Giả thuyết | Bằng chứng hỗ trợ | Thay đổi ứng viên | Dấu hiệu cần thấy sau sửa |
| --- | --- | --- | --- |
| Tạo nhiều đối tượng tạm cho mỗi request | Đường allocation tăng trong cùng workload | Giảm chuyển đổi/trung gian không cần thiết, xử lý theo khối phù hợp | Giảm allocation trên cùng đơn vị công việc |
| Cache hoặc collection giữ dữ liệu lâu | Live data tăng, cơ chế giữ tham chiếu khớp mã | Giới hạn dung lượng/thời gian giữ và kiểm tra eviction | Tăng đến plateau trong ngân sách |
| Backlog giữ nhiều công việc đang chờ | Queue/in-flight tăng trước heap | Backpressure, giới hạn concurrency, xử lý dependency | Hàng chờ hữu hạn và hồi phục |
| Bộ nhớ ngoài heap tăng | Heap ổn, lớp ngoài tăng, có tín hiệu bổ sung | Điều tra buffer, thread hoặc thư viện liên quan | Phần bộ nhớ mục tiêu ngừng tăng bất thường |
| Bản mới vẫn chứa lỗi đã biết | Tái hiện trên đúng version và input | Sửa điều kiện cụ thể, bổ sung quan sát cần thiết | Input cũ xử lý đúng trên bản sửa |
| Rollout còn instance cũ | Lỗi chỉ thuộc version cũ | Hoàn thiện rollout/routing theo quy trình nhóm | Không còn traffic ngoài chủ đích vào cohort cũ |

Việc tăng `-Xmx` có thể thay đổi headroom nhưng không tự làm mất tham chiếu giữ đối tượng. Nếu container có giới hạn cố định, tăng heap còn làm thay đổi khoảng dành cho những thành phần khác của JVM. Chỉ cân nhắc thay đổi bộ nhớ sau khi hiểu mức dùng và ngân sách toàn tiến trình.

Tương tự, đổi GC collector hoặc tuning flags là một thí nghiệm riêng. Ghi JDK, flags, CPU quota, workload và mục tiêu trước khi so sánh. Không sửa cache, tăng heap và đổi collector cùng lúc rồi gán toàn bộ kết quả cho một thay đổi.

Với lỗi tái xuất hiện, giảm log level không phải bằng chứng đã sửa lỗi. Giới hạn retry có thể giảm vòng khuếch đại nhưng vẫn cần xử lý nguyên nhân của lần thất bại đầu. Phân biệt biện pháp giảm tác động với thay đổi sửa nguyên nhân.

Mỗi thay đổi phải có điều kiện quay lại cấu hình trước và một cách nhận biết không đạt mục tiêu. Trong lab, hoàn nguyên nhánh thử và tham số workload cũng là một phần của thiết kế thí nghiệm.

## 15. Thiết kế cảnh báo có ngữ cảnh và kiểm tra no data

Dashboard phục vụ khám phá; monitor cần một câu hỏi vận hành rõ. Không bắt đầu bằng “cảnh báo khi heap cao” nếu chưa biết heap cao trong điều kiện nào dẫn đến tác động.

Một bộ thiết kế minh họa:

| Tín hiệu | Ý định | Điều kiện cần cân nhắc |
| --- | --- | --- |
| Heap sát mức trần kéo dài | Phát hiện ít headroom | Theo từng JVM, bỏ riêng giai đoạn khởi động khi phù hợp |
| GC activity và latency cùng xấu đi | Phát hiện chi phí có tác động | Hiểu đúng đơn vị GC và cửa sổ của từng tín hiệu |
| Bộ nhớ container gần giới hạn | Phát hiện rủi ro ở lớp giới hạn | Giới hạn và usage cùng scope, không chỉ nhìn heap |
| Restart hoặc OOM event | Phát hiện lần chạy bị gián đoạn | Gắn với lý do kết thúc và phiên bản |
| Exception đã sửa quay lại | Đưa cohort đáng ngờ vào điều tra | Version, loại lỗi và lịch sử issue |
| Runtime metrics mất | Phát hiện mất khả năng quan sát | Phân biệt JVM ngừng chạy với đường thu thập lỗi |

Ngưỡng thử nghiệm được chọn từ baseline và ngân sách của môi trường lab. Lưu lý do chọn và thời lượng vi phạm cần thiết. Một đỉnh ngắn trong chu kỳ GC có thể khác một mức cao dai dẳng kèm latency xấu.

Không nhất thiết gửi cảnh báo cho mỗi runtime ID. Trong dashboard, chiều này hữu ích để tách JVM; trong monitor, cần cân nhắc số nhóm và vòng đời rất ngắn của instance. Thiết kế nhóm cảnh báo theo đối tượng mà người vận hành có thể hành động, đồng thời giữ liên kết để đi sâu đến JVM cụ thể.

Kiểm tra ba tình huống: có vi phạm, đã hồi phục và không còn dữ liệu. No data không đồng nghĩa giá trị bằng 0; một tiến trình chết có thể khiến đường heap biến mất ngay lúc cần quan sát nhất.

Nội dung thông báo mẫu:

```text
Service: orders-api
Environment: lab
Cohort / version: <gia-tri-da-xac-nhan>
Khoảng thời gian UTC: <bat-dau> đến <ket-thuc>
Tác động quan sát: <latency/loi/headroom>
Bước đầu: mở dashboard, tách runtime và kiểm tra restart/OOM
Bằng chứng: <lien-ket-widget-trace-log-profile>
Tác nhân lab còn bật: <co/khong/chua-biet>
Người phụ trách và điều kiện dừng: <thong-tin-cua-buoi-thu>
```

Sau buổi học, tắt hoặc điều chỉnh monitor thử để không tạo cảnh báo kéo dài cho workload đã được dỡ bỏ. Giữ lại mô tả thiết kế và bằng chứng đã thu được.

## 16. Kiểm chứng bản sửa bằng điều kiện tương đương

Đặt tên bản sửa khác với bản lỗi, chẳng hạn `gc-lab-b`. Xác nhận tag version trên dữ liệu mới trước khi diễn giải chênh lệch. Việc ghi nhãn B trong tài liệu không chứng minh process thực tế đã chạy B.

Lặp lại workload với cùng tập input và cùng cấu hình tài nguyên. Nếu phải đổi số replica, concurrency, runtime hoặc giới hạn, ghi rõ thay đổi đó và giới hạn của phép so sánh.

Bảng nghiệm thu nên được điền bằng kết quả thực tế:

| Tiêu chí | Trước sửa | Sau sửa | Điều kiện để so sánh |
| --- | --- | --- | --- |
| Tải xử lý thành công | Số request và thời gian | Số request và thời gian | Không chỉ nhìn tải gửi vào |
| Allocation | Profile/cửa sổ tương ứng | Profile/cửa sổ tương ứng | Cùng phép đo và cách lấy mẫu |
| Bộ nhớ sau các lần GC quan sát được | Giá trị và xu hướng | Giá trị và xu hướng | Cùng tuổi tiến trình/giai đoạn workload |
| GC cost/pause | Nguồn và thống kê | Nguồn và thống kê | Cùng collector hoặc nêu khác biệt |
| Latency và tỷ lệ lỗi | Cửa sổ, cohort, số mẫu | Cửa sổ, cohort, số mẫu | Cùng endpoint và input |
| Headroom tiến trình/container | Usage và giới hạn | Usage và giới hạn | Cùng phạm vi tính |
| Exception mục tiêu | Input tái hiện | Kết quả cùng input | Đúng phiên bản và instance |
| Restart | Mốc và lý do | Mốc và lý do | Không che reset trong biểu đồ |

Nếu profile cho phép ước lượng lượng allocation trong cửa sổ, có thể đối chiếu với số đơn vị công việc của cùng cửa sổ. Ghi đó là phép chuẩn hóa theo dữ liệu đo được, có ảnh hưởng của sampling và công việc nền; không biến nó thành một con số byte/request tuyệt đối thiếu điều kiện.

Chọn thời gian theo dõi đủ để đi qua cơ chế từng gây vấn đề. Nếu trước đây lỗi xuất hiện sau khi cache đầy hoặc message được retry, một vài request thành công sau deploy chưa kiểm tra được cơ chế ấy. Ghi rõ “chưa tái hiện trong cửa sổ X với workload Y” khi đó là kết luận mà bằng chứng hỗ trợ.

Đối với retention có giới hạn, cần xem mức ổn định có nằm trong ngân sách và latency có chấp nhận được không. Plateau không tự có nghĩa thiết kế tốt nếu nó vẫn quá gần giới hạn hoặc giữ dữ liệu lâu hơn nhu cầu nghiệp vụ.

Đối với regression, xác nhận tập input mục tiêu đã thực sự đi qua bản B. Nếu không có request hay message phù hợp trong cửa sổ theo dõi, không thấy exception vẫn là một bằng chứng yếu.

## 17. Viết báo cáo điều tra có thể được kiểm tra lại

Một báo cáo hữu ích giúp người khác mở đúng dữ liệu và nhận ra những chỗ kết luận còn có điều kiện. Không cần chụp toàn bộ mọi widget.

Mẫu báo cáo:

```text
Vấn đề:
orders-api tăng latency trong lượt thử allocation ở môi trường lab.

Phạm vi:
Version, runtime ID, instance, JDK/collector, Agent/SDK.
Thời gian UTC; tuổi JVM; heap flags; CPU và memory limit.

Workload:
Request rate, concurrency, input, số lần xử lý thành công,
retry có bật hay không; thời gian warm-up và thời gian đo.

Quan sát:
Các mốc thay đổi allocation, heap, GC, latency và exception.
Link dữ liệu; phạm vi, unit và phép tổng hợp của mỗi biểu đồ.
Các lần restart hoặc khoảng trống telemetry.

Giả thuyết:
Cơ chế nghi ngờ và bằng chứng ủng hộ.
Bằng chứng phản bác hoặc điều chưa đo được.

Thay đổi:
Một thay đổi chính; phiên bản sửa; thời gian áp dụng.
Điều kiện hoàn nguyên.

Kiểm chứng:
Kết quả lặp workload; input từng lỗi; thời gian theo dõi.
Những tiêu chí đạt, chưa đạt hoặc chưa kiểm tra được.

Kết luận:
Mức độ chắc chắn; giới hạn còn lại; hành động tiếp theo.
```

Ví dụ một kết luận có phạm vi phù hợp với lab:

> Trong lượt B, collection giữ tối đa 256 payload theo thiết kế. Heap tăng trong giai đoạn nạp rồi quan sát được vùng ổn định; sau khi clear, bộ nhớ giảm ở những lần thu gom tiếp theo. Bằng chứng này phù hợp với retention có giới hạn trong nhánh thử. Chưa có bằng chứng về leak không giới hạn từ nhánh đó.

Ví dụ cho lỗi quay lại:

> Các sự kiện sau deploy được tách theo event time, version và runtime. Nhóm exception mục tiêu vẫn đến từ bản A đang nhận một phần traffic. Với batch input đã kiểm soát trên bản B, chưa quan sát lại lỗi trong cửa sổ thử. Cần hoàn tất routing/rollout và tiếp tục theo dõi workload đại diện trước khi kết luận sự cố đã chấm dứt.

Nếu dữ liệu thực tế không khớp ví dụ, ghi đúng sự khác biệt. Một kết quả “chưa đủ bằng chứng” đi kèm bước đo tiếp theo có giá trị hơn một kết luận memory leak được suy từ một đỉnh heap.

Giữ liên kết với khoảng thời gian tuyệt đối. Khi dữ liệu có thời hạn lưu, ghi các giá trị cần thiết và ngữ cảnh để người đọc sau này biết phép suy luận đã dựa vào đâu.

## 18. Kết thúc lab và tự kiểm tra cách suy luận

Dừng workload thử, tắt các nhánh tạo allocation/retention/exception và giải phóng collection lab. Xác nhận traffic trở về bình thường, các monitor thử không còn gửi thông báo ngoài chủ đích và không còn tác nhân chạy nền.

Nếu đã đổi flags hoặc cấu hình thu thập để phục vụ buổi học, ghi cấu hình cuối cùng và quyết định giữ hay hoàn nguyên theo môi trường. Profiles, GC logs và dumps nếu có cần được lưu/xóa theo phạm vi và thời hạn đã chọn; giữ tài liệu kết luận cùng các liên kết được phép dùng.

Trước khi bàn giao kết quả, tự trả lời:

1. Bạn đang gọi “memory pressure” dựa trên headroom, chi phí GC, độ trễ hay sự kiện nền tảng nào?
2. Đáy heap được lấy từ sampling hay thực sự gắn với một sự kiện GC?
3. Có bằng chứng nào cho thấy allocation cao nhưng dữ liệu sống không tăng?
4. Bộ nhớ container tăng trong khi heap ổn sẽ làm hướng điều tra thay đổi thế nào?
5. Profile được chọn đo cấp phát, dữ liệu còn sống hay thời gian thực thi?
6. Một restart có làm mất hoặc đổi phạm vi của chuỗi bằng chứng không?
7. Exception sau deploy thuộc phiên bản mới, instance cũ hay một sự kiện đến muộn?
8. Bản sửa đã gặp đúng input từng gây lỗi chưa?
9. Thời gian quan sát đã bao phủ điều kiện tái xuất hiện trước đây chưa?
10. Bạn có thể chỉ ra một bằng chứng khiến giả thuyết hiện tại phải được xem xét lại không?

Một cuộc điều tra hoàn chỉnh nối được từ triệu chứng người dùng đến từng JVM, từ hành vi bộ nhớ đến đường mã ứng viên, rồi từ bản sửa đến kết quả đo dưới điều kiện xác định. Bộ nhớ giảm sau restart hoặc issue được chuyển trạng thái chỉ là một mốc trong chuỗi đó.

Bằng chứng tốt phải chỉ rõ điều gì đã quan sát được, điều gì mới là giả thuyết và điều kiện nào có thể làm kết luận thay đổi.
