# Phân biệt mô hình dataflow với thiết kế hướng dữ liệu

Dataflow programming và Data-Oriented Design (DOD) đều quan tâm đến dữ liệu, nhưng chúng giải quyết hai bài toán khác nhau.

- **Mô hình dataflow** mô tả cách tính toán được tổ chức và thực thi: bước nào phụ thuộc vào dữ liệu nào, khi nào một node đủ điều kiện chạy, dữ liệu đi qua graph ra sao và các stage phối hợp thế nào.
- **Thiết kế hướng dữ liệu** mô tả cách tổ chức dữ liệu trong bộ nhớ và cách chương trình truy cập dữ liệu: field nào được đọc cùng nhau, dữ liệu có nằm liên tục trong memory không, có thể giảm allocation và tận dụng cache/CPU vectorization như thế nào.

Dataflow trả lời câu hỏi **“công việc nào có thể chạy tiếp khi dữ liệu đã sẵn sàng?”**. DOD trả lời câu hỏi **“nên biểu diễn và truy cập dữ liệu thế nào để phần cứng xử lý hiệu quả?”**. Hai cách tiếp cận có thể kết hợp trong cùng một hệ thống.

Một graph xử lý đơn hàng có thể dùng dataflow để nối các bước validate, enrich, calculate và persist. Bên trong node calculate, DOD có thể tổ chức hàng triệu giá trị thành các mảng primitive theo cột để giảm pointer chasing và cải thiện locality. Graph quyết định thứ tự phụ thuộc; layout quyết định cách node đọc và ghi dữ liệu.

Bài này phân biệt hai khái niệm theo mục tiêu, mô hình, cấu trúc và trade-off; làm rõ các thuật ngữ gần nghĩa như data-driven design; đưa ra tiêu chí lựa chọn; và xây dựng ví dụ Java 17 kết hợp CompletableFuture với cấu trúc dữ liệu Structure of Arrays (SoA).

## 1. Hai câu hỏi thiết kế khác nhau

Hãy bắt đầu từ hai tình huống.

**Tình huống A — Điều phối công việc**

Một event đến hệ thống. Sau khi kiểm tra hợp lệ, hai bước có thể chạy độc lập: tra cứu hồ sơ khách hàng và tính phí vận chuyển. Khi cả hai hoàn tất, bước quyết định ưu đãi mới có thể chạy. Vấn đề chính là quan hệ phụ thuộc, xử lý bất đồng bộ, join kết quả và failure propagation.

Đây là bài toán dataflow:

```mermaid
flowchart LR
    I["Order event"] --> V["Validate"]
    V --> P["Load customer profile"]
    V --> S["Calculate shipping"]
    P --> J["Join"]
    S --> J
    J --> D["Select offer"]
    D --> O["Output"]
```

**Tình huống B — Xử lý số lượng lớn**

Một node cập nhật vị trí của hàng triệu particle. Mỗi particle có tọa độ, vận tốc và khối lượng. Chương trình thường đọc toàn bộ tọa độ và vận tốc, cập nhật chúng theo cùng một công thức. Nếu dữ liệu được lưu trong nhiều object rời rạc, CPU có thể phải tải nhiều field không cần thiết và nhảy qua nhiều vùng memory.

Đây là bài toán DOD: tổ chức dữ liệu theo cách phù hợp với access pattern, ví dụ lưu tất cả tọa độ X trong một mảng, tất cả tọa độ Y trong một mảng khác.

Hai tình huống có thể xuất hiện cùng lúc: node xử lý particle là một stage trong dataflow graph, còn dữ liệu bên trong stage được tổ chức theo SoA.

## 2. Mô hình dataflow là gì?

Dataflow biểu diễn computation bằng các node và dependency edge. Node thường đại diện cho một phép biến đổi, tác vụ, actor hoặc stage. Edge thể hiện dữ liệu hoặc điều kiện cần có trước khi node downstream thực thi.

Một node có thể:

- Nhận một hay nhiều input.
- Chờ đủ input hoặc demand.
- Thực hiện một phép biến đổi.
- Phát một hay nhiều output.
- Chạy đồng bộ, bất đồng bộ hoặc theo stream.
- Báo lỗi, hoàn tất hoặc bị hủy theo semantics của runtime.

### 2.1. Dependency quyết định readiness

Ví dụ node C cần output của cả A và B. C chỉ đủ điều kiện chạy sau khi hai dependency đã hoàn tất hoặc đã cung cấp đủ dữ liệu theo contract.

```mermaid
flowchart TD
    A["A: fetch account"] --> C["C: calculate decision"]
    B["B: fetch risk score"] --> C
    C --> D["D: persist decision"]
```

Nếu A hoàn tất trước B, C vẫn chờ B. Khi B hoàn tất, C có thể được scheduler đưa vào thực thi. Đây là dependency readiness, không phải quy tắc về cách A và B bố trí object trong memory.

### 2.2. Dataflow có thể dùng nhiều execution style

- **Static dataflow/SDF:** production và consumption rate được khai báo cố định, hỗ trợ phân tích repetition vector và static schedule.
- **Dynamic dataflow:** readiness và số lượng dữ liệu được quyết định tại runtime.
- **Streaming dataflow:** node xử lý liên tục các event/token, thường cần watermark, window, backpressure và state.
- **Asynchronous task graph:** node biểu diễn tác vụ/future và dependency giữa các tác vụ.

Những mô hình này có semantics khác nhau, nhưng đều tập trung vào luồng dữ liệu và quan hệ phụ thuộc của computation.

### 2.3. Dataflow không tự động làm chương trình nhanh hơn

Biểu diễn graph có thể giúp tìm concurrency, tách stage, kiểm soát queue và theo dõi dependency. Tuy nhiên, nó cũng có chi phí:

- Scheduler và coordination overhead.
- Serialization hoặc copy dữ liệu giữa node.
- Queueing và context switching.
- Backpressure, retry và cancellation phức tạp.
- Khó debug khi state trải qua nhiều stage.

Nếu graph chỉ có vài bước tuần tự, một lời gọi hàm thông thường có thể đơn giản và hiệu quả hơn. Dataflow hữu ích khi dependency, concurrency, stream hoặc orchestration là vấn đề thực sự.

## 3. Data-Oriented Design là gì?

Data-Oriented Design tổ chức chương trình quanh dữ liệu và cách dữ liệu được sử dụng. Thay vì bắt đầu từ hierarchy object hoặc trách nhiệm class, DOD bắt đầu bằng các câu hỏi:

1. Workload thường đọc field nào cùng nhau?
2. Workload duyệt dữ liệu theo thứ tự nào?
3. Dữ liệu có thể đặt liên tục trong memory không?
4. Có field nào được tải nhưng không được dùng không?
5. Có thể xử lý nhiều phần tử bằng một vòng lặp hoặc vectorized operation không?
6. Allocation, object indirection và memory bandwidth đang tốn bao nhiêu?

DOD không đơn giản là thay mọi class bằng array. Cần hiểu workload và đo bottleneck trước khi thay đổi representation.

### 3.1. Array of Structures (AoS)

AoS nhóm các field của một entity trong một object/record:

```java
record Particle(
        double x,
        double y,
        double vx,
        double vy,
        double mass) {}

Particle[] particles;
```

Mỗi phần tử chứa toàn bộ thuộc tính của một particle. Cách này tự nhiên khi logic thường thao tác trên một entity hoàn chỉnh.

### 3.2. Structure of Arrays (SoA)

SoA lưu cùng một field của nhiều entity trong một mảng riêng:

```java
final class ParticleBatch {
    final double[] x;
    final double[] y;
    final double[] vx;
    final double[] vy;
    final double[] mass;
}
```

Khi cập nhật tọa độ, vòng lặp đọc các mảng x, y, vx và vy. Nó không cần tải mass nếu phép tính không dùng mass. Các phần tử cùng field nằm gần nhau trong memory, tạo cơ hội tốt hơn cho cache locality và vectorization.

### 3.3. So sánh AoS và SoA

| Khía cạnh | AoS | SoA |
| --- | --- | --- |
| Representation | Mỗi entity giữ tất cả field | Mỗi field có một mảng |
| Truy cập một entity | Tự nhiên, gom field liên quan | Cần truy cập nhiều mảng |
| Quét một field trên nhiều entity | Có thể phải đi qua object/field không cần | Truy cập mảng liên tục |
| Allocation | Có thể nhiều object và reference | Có thể ít object lớn, nhiều primitive array |
| Cache locality | Phụ thuộc layout và access pattern | Tốt khi quét theo cột/field |
| Vectorization | Có thể khó hơn tùy JVM/layout | Có thể thuận lợi hơn với loop đơn giản |
| Tính biểu đạt domain | Thường dễ đọc theo entity | Có thể cần wrapper để giữ ngữ nghĩa |

Java object layout không được ngôn ngữ đảm bảo thành một cấu trúc AoS liên tục giống C struct array. Mảng Particle chứa reference đến object Particle; mỗi object có header và có thể nằm ở vị trí khác nhau trong heap. Primitive arrays lưu các giá trị primitive liên tiếp trong từng array. Tuy vậy, lợi ích thực tế vẫn phụ thuộc JIT, GC, workload và CPU; cần benchmark thay vì giả định SoA luôn thắng.

### 3.4. Khi nào AoS vẫn là lựa chọn tốt?

- Logic thường xử lý tất cả field của một entity cùng lúc.
- Số lượng object nhỏ.
- Domain model và tính dễ bảo trì quan trọng hơn một hot loop chưa được chứng minh là bottleneck.
- API bên ngoài cần object-oriented representation.
- Dữ liệu có quan hệ phức tạp, truy cập ngẫu nhiên và khó biểu diễn bằng các mảng song song.

### 3.5. Khi nào SoA có thể hữu ích?

- Quét hàng triệu phần tử theo một vài field.
- Xử lý batch/columnar data.
- Tránh tải field không cần thiết.
- Giảm object allocation và pointer chasing.
- Có vòng lặp đơn giản, dễ tối ưu hoặc vectorize.
- Cần kiểm soát memory footprint và data locality.

## 4. Dataflow và DOD khác nhau ở đâu?

| Tiêu chí | Dataflow programming | Data-Oriented Design |
| --- | --- | --- |
| Trọng tâm | Dependency và execution graph | Data layout và access pattern |
| Câu hỏi chính | Node nào có thể chạy tiếp? | Dữ liệu nên nằm và được đọc thế nào? |
| Đơn vị tổ chức | Node, edge, token, stage, actor | Array, batch, column, component, memory block |
| Điều phối | Scheduler, readiness, queue, demand | Vòng lặp, batch traversal, memory access |
| Concurrency | Thể hiện qua dependency và runtime | Có thể hỗ trợ bằng partition/vectorization, nhưng không phải mục tiêu bắt buộc |
| Performance concern | Scheduling, queueing, parallelism, backpressure | Cache locality, allocation, bandwidth, vectorization |
| Failure concern | Dependency failure, retry, cancellation, partial completion | Data invariant, index alignment, mutation và ownership |
| Ví dụ | Event pipeline, stream graph, future graph | ECS, simulation arrays, columnar processing |

Hai khái niệm không phải hai lựa chọn loại trừ nhau. Dataflow có thể điều phối các node; mỗi node có thể áp dụng DOD cho dữ liệu nó xử lý.

## 5. Phân biệt thêm với Data-Driven Design

Một thuật ngữ dễ nhầm là **Data-Driven Design/Development**. Trong nhiều hệ thống, cụm này nói về việc hành vi hoặc quyết định được điều khiển bởi dữ liệu cấu hình, bảng rule, metadata hoặc nội dung thay vì hard-code logic.

Ví dụ:

- Một bảng cấu hình quyết định mức phí theo khu vực.
- Một rule table quy định ngưỡng duyệt giao dịch.
- Một workflow engine đọc định nghĩa bước từ database.

Điều đó khác với DOD:

- **Data-driven:** dữ liệu cấu hình quyết định hành vi nào được thực hiện.
- **Data-oriented:** representation và access pattern được tối ưu quanh dữ liệu.
- **Dataflow:** dependency graph mô tả cách dữ liệu đi qua các computation.

Một ứng dụng có thể dùng cả ba: rule table quyết định mức phí, dataflow điều phối bước tính phí và DOD tối ưu batch giao dịch trong bước tính.

## 6. Ví dụ cùng một bài toán nhìn từ hai góc

Giả sử hệ thống nhận một batch giao dịch và cần:

1. Validate record.
2. Enrich thông tin tài khoản.
3. Tính điểm rủi ro.
4. Tính tổng theo account.
5. Ghi kết quả.

### 6.1. Góc nhìn dataflow

Graph thể hiện dependency:

```mermaid
flowchart LR
    S["Read batch"] --> V["Validate"]
    V --> A["Load account data"]
    V --> R["Calculate risk"]
    A --> R
    R --> G["Group by account"]
    G --> W["Write results"]
```

Ta có thể chạy Load account data và một số bước kiểm tra độc lập song song. Calculate risk chỉ chạy khi có cả dữ liệu hợp lệ và account data.

Dataflow giúp trả lời:

- Node nào độc lập?
- Node nào phải chờ?
- Có thể xử lý batch tiếp theo trong khi batch trước đang ghi không?
- Nếu Load account data lỗi thì nhánh nào bị ảnh hưởng?
- Queue giữa Validate và Calculate risk cần bounded thế nào?

### 6.2. Góc nhìn DOD

Trong node Calculate risk, nếu phải quét hàng triệu giao dịch, representation có thể ảnh hưởng lớn đến CPU và memory:

```java
final class TransactionBatch {
    final long[] accountIds;
    final long[] amountCents;
    final int[] countryCodes;
    final int[] riskScores;
}
```

Nếu hot loop chỉ cần amountCents và countryCodes, SoA cho phép quét hai mảng này liên tục mà không tải toàn bộ object giao dịch.

DOD giúp trả lời:

- Field nào cần cho từng pass?
- Có nên lưu amount và country code trong primitive arrays?
- Có thể chia batch thành chunk để giảm working set?
- Có cần chuyển dữ liệu thành columnar format?
- Có thể giảm allocation của intermediate result không?

### 6.3. Kết hợp hai góc nhìn

Dataflow xác định node Calculate risk phụ thuộc vào Validate và Load account data. Khi node đó bắt đầu, nó xử lý TransactionBatch theo layout SoA. Output batch tiếp tục đi qua node Group by account.

```mermaid
flowchart TD
    S["Read batch"] --> V["Validate"]
    V --> A["Load account data"]
    V --> R["Calculate risk"]
    A --> R
    R --> G["Group by account"]
    G --> W["Write results"]
    D["SoA arrays inside risk node"] -.-> R
```

Graph và memory layout là hai lớp thiết kế độc lập nhưng phối hợp với nhau.

## 7. Java 17: CompletableFuture graph xử lý batch SoA

Ví dụ dưới đây dùng:

- SoA để lưu vị trí và vận tốc của particle trong các primitive arrays.
- CompletableFuture để biểu diễn dependency giữa các computation.
- Hai nhánh phân tích đọc cùng một batch đã cập nhật.
- thenCombine để ghép kết quả của hai nhánh.

Đây là minh họa kiến trúc và cách biểu diễn. Nó không phải benchmark chứng minh SoA nhanh hơn AoS trên mọi JVM.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class DataflowAndDodDemo {
    static final class ParticleBatch {
        private final double[] x;
        private final double[] y;
        private final double[] vx;
        private final double[] vy;
        private final double[] mass;

        private ParticleBatch(
                double[] x,
                double[] y,
                double[] vx,
                double[] vy,
                double[] mass) {
            int size = x.length;
            if (y.length != size || vx.length != size
                    || vy.length != size || mass.length != size) {
                throw new IllegalArgumentException("Column lengths must match");
            }
            this.x = x;
            this.y = y;
            this.vx = vx;
            this.vy = vy;
            this.mass = mass;
        }

        static ParticleBatch copyOf(
                double[] x,
                double[] y,
                double[] vx,
                double[] vy,
                double[] mass) {
            return owned(
                    x.clone(), y.clone(), vx.clone(), vy.clone(), mass.clone());
        }

        private static ParticleBatch owned(
                double[] x,
                double[] y,
                double[] vx,
                double[] vy,
                double[] mass) {
            return new ParticleBatch(
                    x, y, vx, vy, mass);
        }

        int size() {
            return x.length;
        }

        double xAt(int index) {
            return x[index];
        }

        double yAt(int index) {
            return y[index];
        }

        double vxAt(int index) {
            return vx[index];
        }

        double vyAt(int index) {
            return vy[index];
        }

        double massAt(int index) {
            return mass[index];
        }

        double[] copyVx() {
            return vx.clone();
        }

        double[] copyVy() {
            return vy.clone();
        }

        double[] copyMass() {
            return mass.clone();
        }
    }

    record Analysis(double totalKineticEnergy, int fastParticleCount) {}

    static ParticleBatch advance(ParticleBatch input, double deltaTime) {
        int size = input.size();
        double[] nextX = new double[size];
        double[] nextY = new double[size];
        double[] nextVx = input.copyVx();
        double[] nextVy = input.copyVy();
        double[] mass = input.copyMass();

        // SoA traversal: read the columns needed by this transformation.
        for (int i = 0; i < size; i++) {
            nextX[i] = input.xAt(i) + nextVx[i] * deltaTime;
            nextY[i] = input.yAt(i) + nextVy[i] * deltaTime;
        }

        return ParticleBatch.owned(nextX, nextY, nextVx, nextVy, mass);
    }

    static double totalKineticEnergy(ParticleBatch batch) {
        double total = 0.0;
        for (int i = 0; i < batch.size(); i++) {
            double vx = batch.vxAt(i);
            double vy = batch.vyAt(i);
            total += 0.5 * batch.massAt(i) * (vx * vx + vy * vy);
        }
        return total;
    }

    static int countFastParticles(
            ParticleBatch batch,
            double speedThreshold) {
        int count = 0;
        double thresholdSquared = speedThreshold * speedThreshold;
        for (int i = 0; i < batch.size(); i++) {
            double vx = batch.vxAt(i);
            double vy = batch.vyAt(i);
            if (vx * vx + vy * vy >= thresholdSquared) {
                count++;
            }
        }
        return count;
    }

    static void shutdown(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException error) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        ExecutorService cpuExecutor = Executors.newFixedThreadPool(3);

        ParticleBatch input = ParticleBatch.copyOf(
                new double[] {0.0, 1.0, 2.0, 3.0},
                new double[] {0.0, 1.0, 2.0, 3.0},
                new double[] {1.0, 2.0, 3.0, 4.0},
                new double[] {0.0, 1.0, 0.0, 1.0},
                new double[] {1.0, 2.0, 1.0, 0.5});

        try {
            // Node 1: one computation produces a shared immutable-by-contract batch.
            CompletableFuture<ParticleBatch> advanced =
                    CompletableFuture.supplyAsync(
                            () -> advance(input, 0.5),
                            cpuExecutor);

            // Nodes 2a and 2b depend on the same completed batch and can run independently.
            CompletableFuture<Double> energy =
                    advanced.thenApplyAsync(
                            DataflowAndDodDemo::totalKineticEnergy,
                            cpuExecutor);

            CompletableFuture<Integer> fastCount =
                    advanced.thenApplyAsync(
                            batch -> countFastParticles(batch, 2.5),
                            cpuExecutor);

            // Join node waits for both analysis branches.
            CompletableFuture<Analysis> analysis =
                    energy.thenCombine(fastCount, Analysis::new);

            ParticleBatch result = advanced.join();
            System.out.println("particles=" + result.size());
            System.out.println("firstPosition=("
                    + result.xAt(0) + ", " + result.yAt(0) + ")");
            System.out.println("analysis=" + analysis.join());
        } finally {
            shutdown(cpuExecutor);
        }
    }
}
```

Lưu thành `DataflowAndDodDemo.java`, biên dịch và chạy bằng JDK 17+:

```text
javac DataflowAndDodDemo.java
java DataflowAndDodDemo
```

Output dự kiến:

```text
particles=4
firstPosition=(0.5, 0.0)
analysis=Analysis[totalKineticEnergy=14.25, fastParticleCount=2]
```

### 7.1. Điều gì là dataflow trong ví dụ?

- advanced là node cập nhật batch.
- energy và fastCount là hai node downstream phụ thuộc vào advanced.
- Hai nhánh có thể chạy đồng thời vì đều chỉ đọc kết quả advanced.
- analysis là join node, chỉ hoàn tất khi cả hai nhánh có kết quả.
- Executor và CompletableFuture cung cấp cơ chế thực thi; graph dependency được biểu diễn bằng chuỗi stage.

### 7.2. Điều gì là DOD trong ví dụ?

- x, y, vx và vy được lưu trong các primitive arrays riêng.
- Vòng lặp advance truy cập các cột theo index.
- Các phép phân tích đọc đúng những field cần thiết.
- Batch đầu vào không bị sửa tại chỗ; advance tạo output arrays mới để hai nhánh downstream có thể đọc chung an toàn.

### 7.3. Giới hạn của ví dụ

Ví dụ copy arrays để giữ ownership rõ ràng. Với batch lớn, việc copy có thể tốn memory bandwidth và allocation. Production có thể dùng buffer pool, ownership transfer, chunked processing hoặc immutable memory segment phù hợp. Mỗi lựa chọn cần xác định rõ lifetime, mutation và concurrency safety.

## 8. Chọn mô hình theo vấn đề cần giải quyết

| Dấu hiệu của bài toán | Hướng ưu tiên | Lý do |
| --- | --- | --- |
| Nhiều tác vụ có dependency rõ ràng | Dataflow | Graph thể hiện readiness và join |
| Event đến liên tục, cần xử lý theo stream | Dataflow/stream processing | Quản lý stage, state, window và backpressure |
| Tác vụ độc lập có thể chạy song song | Dataflow hoặc task graph | Scheduler có thể khai thác concurrency |
| Hot loop quét hàng triệu record | DOD | Tối ưu layout và sequential access |
| CPU cache miss/pointer chasing cao | DOD | Giảm indirection và cải thiện locality |
| Allocation/GC là bottleneck | DOD và memory ownership design | Giảm object churn hoặc tái sử dụng buffer có kiểm soát |
| Cần biểu diễn workflow bằng config | Data-driven design | Hành vi được điều khiển bởi rule/metadata |
| Ứng dụng nhỏ, tuần tự, ít bottleneck | Cấu trúc đơn giản | Tránh overhead graph hoặc tối ưu sớm |

### 8.1. Dùng dataflow khi

- Có dependency graph phức tạp.
- Có nhánh độc lập và điểm join.
- Có stream/event liên tục.
- Cần điều phối bất đồng bộ và backpressure.
- Cần theo dõi trạng thái, lỗi và retry theo stage.

### 8.2. Dùng DOD khi

- Profiling cho thấy memory access là bottleneck.
- Workload quét batch lớn theo một số field.
- Object allocation hoặc pointer chasing gây chi phí đáng kể.
- Có thể tổ chức dữ liệu thành contiguous arrays/chunks.
- Cần tận dụng vectorization hoặc cache locality.

### 8.3. Kết hợp khi

- Graph có nhiều stage và một số stage là hot path.
- Một stage xử lý batch lớn hoặc columnar data.
- Cần tách orchestration khỏi data representation.
- Các stage có thể trao đổi batch immutable hoặc buffer với ownership rõ ràng.

## 9. Những trade-off cần cân nhắc

### 9.1. Dataflow trade-off

**Lợi ích**

- Dependency được biểu diễn rõ.
- Có thể chạy các nhánh độc lập song song.
- Dễ quan sát queue, readiness và stage failure nếu runtime hỗ trợ.
- Phù hợp với stream, async workflow và pipeline.

**Chi phí**

- Scheduler/coordination overhead.
- Queue và buffer tiêu tốn memory.
- Retry/cancellation/partial failure khó hơn.
- Copy hoặc serialization giữa stage.
- Ordering và exactly-once semantics cần thiết kế riêng.

### 9.2. DOD trade-off

**Lợi ích**

- Có thể cải thiện cache locality.
- Quét theo field hiệu quả hơn.
- Giảm object indirection và allocation trong một số workload.
- Dễ chia batch/chunk và tối ưu vòng lặp.

**Chi phí**

- Code có thể ít trực quan theo domain object.
- Nhiều mảng phải giữ cùng length và cùng index.
- Mutation/ownership cần kỷ luật.
- Convert giữa object model và data layout có chi phí.
- Tối ưu cho một access pattern có thể làm pattern khác chậm hơn.

### 9.3. Chi phí ở ranh giới giữa node

Kết hợp dataflow với DOD có thể thất bại nếu mỗi node liên tục chuyển:

Object records → SoA arrays → serialized batch → object records.

Chi phí convert, copy và allocation có thể lớn hơn lợi ích locality. Hãy chọn representation phù hợp qua một đoạn pipeline đủ dài, hoặc chỉ chuyển tại ranh giới thực sự cần.

## 10. Các lỗi thường gặp khi lựa chọn

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Nghĩ dataflow và DOD là hai tên của cùng một mô hình | Một bên nói về execution dependency, bên kia nói về data representation | Đánh giá hai trục riêng |
| Nghĩ dataflow tự động tối ưu memory | Graph không quyết định object layout | Profile memory và chọn layout |
| Nghĩ SoA luôn nhanh hơn AoS | Access pattern và runtime quyết định kết quả | Benchmark workload đại diện |
| Chuyển toàn bộ code sang primitive arrays quá sớm | Tăng độ phức tạp mà chưa chứng minh lợi ích | Tối ưu hot path trước |
| Chia mọi hàm thành node nhỏ | Scheduler và data movement có thể tốn hơn computation | Chọn granularity theo cost |
| Chạy song song các node có shared mutable state | Race condition và kết quả không xác định | Immutable result hoặc ownership/partition rõ |
| Copy batch ở mọi edge | Memory bandwidth và GC tăng | Giảm copy, dùng buffer ownership có kiểm soát |
| Dùng data-driven thay cho data-oriented | Rule/config không đồng nghĩa memory layout | Xác định đúng vấn đề cần giải quyết |

## 11. Quy trình quyết định và triển khai

Một quy trình thực tế có thể đi theo các bước:

1. **Mô tả dependency:** vẽ các stage, input/output, nhánh song song và join.
2. **Đo workload:** xác định node nào tốn CPU, I/O, allocation hoặc memory bandwidth.
3. **Chọn execution model:** dùng dataflow nếu dependency/stream/orchestration cần được quản lý tường minh.
4. **Chọn data representation:** giữ AoS nếu nó phù hợp; thử SoA/columnar/chunked layout tại hot path khi có bằng chứng.
5. **Định nghĩa ownership:** xác định node nào sở hữu, được sửa hoặc chỉ đọc batch.
6. **Kiểm soát queue và concurrency:** đặt capacity, backpressure và giới hạn in-flight.
7. **Đo lại:** so sánh throughput, p95/p99 latency, allocation, GC, cache miss và memory footprint.
8. **Kiểm tra correctness:** xác nhận thứ tự, isolation, deterministic behavior và không có data race.

### 11.1. Chỉ số nên theo dõi

| Nhóm | Chỉ số |
| --- | --- |
| Dataflow | Node duration, queue wait, queue depth, in-flight, backpressure, retry |
| Throughput | Records/s, batches/s, bytes/s |
| DOD/memory | Allocation rate, object count, heap footprint, GC pause |
| CPU/memory hierarchy | Cache miss, memory bandwidth, vectorization nếu công cụ hỗ trợ |
| End-to-end | p50/p95/p99 latency, error rate, deadline miss |

Không dùng một chỉ số đơn lẻ để kết luận. Throughput tăng nhưng p99, memory hoặc error rate xấu đi có thể là trade-off không chấp nhận được.

## 12. Checklist lựa chọn

Trước khi chọn hoặc kết hợp hai cách tiếp cận, hãy trả lời:

- [ ] Vấn đề chính nằm ở dependency/execution hay data layout/access?
- [ ] Có dependency graph, stream hoặc async stage đủ phức tạp để cần dataflow không?
- [ ] Có hot loop hoặc workload batch đủ lớn để cần DOD không?
- [ ] Đã profile trước khi thay representation chưa?
- [ ] Access pattern đọc theo entity hay theo field?
- [ ] AoS hay SoA phù hợp với phần lớn workload thực tế?
- [ ] Batch có immutable hoặc ownership rõ khi nhiều nhánh đọc chung không?
- [ ] Copy/serialization giữa node có làm mất lợi ích tối ưu không?
- [ ] Queue, buffer và in-flight work có giới hạn không?
- [ ] Đã benchmark trên JVM, dữ liệu và phần cứng đại diện chưa?
- [ ] Đã kiểm tra correctness, ordering và concurrency safety chưa?

## 13. Tổng kết

Dataflow programming là mô hình tổ chức computation theo graph dependency và luồng dữ liệu. Nó giúp xác định node nào có thể chạy, node nào phải chờ, cách phối hợp các nhánh và cách quản lý stream hoặc task bất đồng bộ.

Data-Oriented Design tổ chức representation và access pattern quanh dữ liệu. Nó tập trung vào locality, allocation, memory bandwidth và cách quét dữ liệu để tận dụng phần cứng.

Hai cách tiếp cận bổ sung cho nhau. Một hệ thống có thể dùng dataflow để điều phối pipeline và dùng DOD bên trong các node xử lý nặng. Hãy chọn theo bottleneck đã đo: dependency cần orchestration thì xem xét dataflow; memory access cần tối ưu thì xem xét DOD; nếu cả hai cùng xuất hiện, kết hợp chúng qua các boundary có ownership và chi phí dữ liệu rõ ràng.
