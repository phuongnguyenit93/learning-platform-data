# False sharing: nhiều tác vụ ghi vào cùng dòng bộ nhớ đệm

Trong **DATA_ORIENTED_PROGRAMMING**, việc tách dữ liệu thành các vùng mà mỗi tác vụ chỉ được sửa phần của mình giúp giảm xung đột logic và làm hợp đồng xử lý đồng thời dễ hiểu hơn. Tuy nhiên, ngay cả khi **hai luồng ghi vào hai biến hoàn toàn khác nhau**, CPU vẫn có thể phải liên tục chuyển quyền sở hữu một **dòng bộ nhớ đệm** (*cache line*) giữa các lõi. Hiện tượng đó gọi là **false sharing**: có sự chia sẻ ở **đơn vị quản lý cache**, dù chương trình không chủ ý chia sẻ một giá trị cần cập nhật.

False sharing là ví dụ điển hình cho việc **đúng về logic chưa chắc đã thuận lợi về bố trí bộ nhớ**. Một thiết kế có thể không có data race mà vẫn chạy chậm khi nhiều worker cập nhật trạng thái sát nhau trong RAM. Bài học thuộc chương **Xử lý đồng thời**, kết nối kiến thức cache coherence với việc tổ chức dữ liệu, quy định quyền ghi, xử lý theo lô, ECS và SIMD. Mục tiêu không phải đặt padding ở mọi nơi, mà là **nhận diện, đo và giảm trao đổi cache line không cần thiết** khi workload thực sự gặp vấn đề.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích cache line và cơ chế **cache coherence** ở mức khái niệm, phân biệt quyền sở hữu một dòng cache với quyền sở hữu biến theo hợp đồng chương trình.
- Phân biệt **true sharing**, **false sharing**, **data race**, **lock contention** và **memory bandwidth bottleneck**.
- Mô tả vì sao hai worker chỉ ghi vào những phần tử khác nhau của cùng mảng vẫn có thể làm một cache line bị chuyển qua lại giữa các lõi.
- Viết và diễn giải một thí nghiệm Java 17 dùng hai luồng ghi vào hai vị trí `long[]`, so sánh vị trí kề nhau với vị trí cách xa.
- Đề xuất phương án **tích lũy cục bộ rồi gộp**, chia vùng ghi theo lô, đệm/padding có điều kiện và phân tách dữ liệu nóng theo thread.
- Nhận diện đánh đổi của padding: tiêu tốn bộ nhớ, giảm mật độ cache và có thể tăng áp lực TLB.
- Áp dụng tư duy chống false sharing cho cột dữ liệu, ECS, SharedArrayBuffer/Atomics, các bộ đếm thống kê và hệ thống đa lõi.
- Thiết kế phép đo đủ phân biệt false sharing với overhead đồng bộ, JIT, GC và hiện tượng dùng chung dữ liệu thật.

## 2. Cache line: CPU trao đổi dữ liệu theo đơn vị nào?

Một biến `long` trong Java chứa giá trị 64 bit, tức **8 byte**. Tuy nhiên, cache của CPU thường không trao đổi đúng 8 byte riêng lẻ khi cần nạp hoặc giành quyền ghi dữ liệu. Thay vào đó, nó quản lý một **dòng cache** (*cache line*) có kích thước do phần cứng quyết định; **64 byte** là kích thước thường gặp trên nhiều CPU hiện đại, nhưng **không phải bảo đảm của mọi kiến trúc**.

Trong mô hình minh họa với dòng cache 64 byte:

```text
Một dòng cache L (64 byte):
+---------+---------+---------+---------+-------+
| long[0] | long[1] | long[2] | long[3] | ...   |
| 8 byte  | 8 byte  | 8 byte  | 8 byte  |       |
+---------+---------+---------+---------+-------+

Core A ghi long[0]             Core B ghi long[1]
       │                              │
       └────── cùng dòng L? ──────────┘
```

Nếu cả `long[0]` và `long[1]` thuộc cùng dòng cache, hai core không thể đồng thời giữ **quyền sửa độc quyền cùng một dòng** theo mô hình coherence thông dụng. Một core phải nhận lại quyền sở hữu dòng khi core còn lại vừa ghi vào dòng đó, dù hai thao tác sửa **hai offset khác nhau**.

**Địa chỉ gần nhau chưa đủ để chứng minh cùng dòng cache.** Hai phần tử kề nhau có thể nằm hai bên ranh giới dòng. Ngược lại, hai object được lập trình viên coi là độc lập đôi khi được allocator đặt đủ gần để nằm trong cùng dòng. Với ngôn ngữ quản lý bộ nhớ như Java, không được suy ra địa chỉ vật lý, căn hàng hay kích thước header từ một khai báo kiểu dữ liệu.

## 3. False sharing diễn ra thế nào?

Giả sử dữ liệu thật sự nằm trên cùng dòng `L`, core A chỉ sửa `counterA`, core B chỉ sửa `counterB`:

1. Core A muốn ghi `counterA`, nên nó cần trạng thái coherence cho phép **ghi** dòng `L`.
2. Core B cũng muốn ghi `counterB`. Vì `counterB` nằm trong cùng dòng `L`, core B có thể phải yêu cầu quyền ghi khiến bản sao phù hợp ở core A bị vô hiệu hóa hoặc thay đổi trạng thái.
3. Core A quay lại sửa `counterA`; quá trình chuyển quyền lại có thể diễn ra.
4. Khi cả hai core ghi liên tục, dữ liệu của **cả dòng** liên tục bị tranh quyền, mặc dù không luồng nào sửa biến của luồng còn lại.

```mermaid
sequenceDiagram
    participant A as Core A
    participant C as Hệ thống coherence
    participant B as Core B
    Note over A,B: counterA và counterB khác biến nhưng cùng cache line L
    A->>C: Xin quyền ghi dòng L
    C-->>A: L có thể ghi
    B->>C: Xin quyền ghi dòng L
    C-->>A: Vô hiệu hóa / thu hồi quyền ghi L
    C-->>B: L có thể ghi
    A->>C: Lại xin quyền ghi dòng L
    C-->>B: Vô hiệu hóa / thu hồi quyền ghi L
    C-->>A: L có thể ghi
```

Đây là sơ đồ **khái niệm**, không phải trace bắt buộc của mọi bộ xử lý. Giao thức thực tế có thể dùng các trạng thái như `Modified`, `Exclusive`, `Shared`, `Invalid` trong một họ giao thức MESI/MOESI hoặc cơ chế khác. CPU cũng có write buffer, store coalescing, nhiều cấp cache và tối ưu riêng. Ý nghĩa cần nhớ là **coherence quản lý dòng cache, không biết biến nào thuộc tác vụ nghiệp vụ nào**.

False sharing thường đáng quan tâm nhất khi **hai hay nhiều core ghi thường xuyên**, cùng thời gian, vào những vị trí thuộc cùng dòng cache. Nếu chỉ đọc, các core thường có thể dùng chung dữ liệu theo cơ chế coherence; nếu mỗi worker chỉ ghi một lần rồi kết thúc, chi phí chuyển quyền thường không đáng kể.

## 4. True sharing khác false sharing và data race

| Hiện tượng | Ví dụ | Vấn đề chính | Hướng giải quyết |
| --- | --- | --- | --- |
| **True sharing** | Hai thread đều tăng **cùng một** bộ đếm | Cùng một giá trị logic cần cập nhật | Atomic/lock, phân vùng logic hoặc gộp partial result |
| **False sharing** | Thread A ghi `count[0]`, B ghi `count[1]`, hai phần tử nằm cùng cache line | Hai giá trị riêng nhưng cùng đơn vị coherence | Thread-local, padding, phân tách vùng ghi, đổi layout |
| **Data race** | Hai thread truy cập cùng biến, có ghi, thiếu quan hệ đồng bộ thích hợp | Hành vi không được bảo đảm theo memory model | Thiết lập đồng bộ/atomic/quyền sở hữu đúng |
| **Lock contention** | Nhiều thread chờ một mutex bảo vệ map | Phải chờ quyền vào vùng tới hạn | Giảm thời gian khóa, chia khóa, shard theo khóa |
| **Bandwidth bottleneck** | Nhiều core quét những mảng lớn riêng biệt | Giới hạn tốc độ truyền dữ liệu | Giảm byte tải, tăng locality, chia lô, tối ưu thuật toán |

**Không có data race không có nghĩa không có false sharing.** Mỗi thread có thể sở hữu **một phần tử riêng biệt** và tuân thủ memory model, nhưng phần cứng vẫn trao đổi cùng dòng cache. Ngược lại, nếu hai thread cùng sửa `count[0]` không đồng bộ, ta phải giải quyết **lỗi đúng/sai** trước khi nói tới tối ưu cache line.

Ví dụ hai thread dùng `AtomicInteger` riêng cho hai bộ đếm sẽ có cập nhật đúng theo ngữ nghĩa atomic, nhưng nếu hai vùng lưu nằm cùng dòng cache thì **atomic không xóa được false sharing**. Tính đúng của phép cập nhật và tính hiệu quả của bố trí bộ nhớ là hai vấn đề độc lập.

### Chỉ đọc có gây false sharing không?

Trong trường hợp thông thường, nhiều core **cùng đọc** một dòng cache không tạo ra sự chuyển quyền ghi lặp đi lặp lại như false sharing. Nếu một core ghi còn core khác đọc liên tục, dòng cache có thể phải được cập nhật/coherence, nhưng cần phân biệt: reader thực sự cần quan sát dữ liệu nào, có **true sharing** hay chỉ đang đọc một trường khác trên cùng dòng? Phân tích workload thực tế, không gọi mọi cache miss trong chương trình đa luồng là false sharing.

## 5. Ví dụ bố trí mảng và các ranh giới cache line

Với một `long[]` trên JVM thông dụng, các phần tử `long` nằm liên tiếp trong payload mảng, mỗi phần tử 8 byte. Nếu giả sử một dòng cache rộng 64 byte, **tám phần tử** có thể vừa đủ 64 byte dữ liệu, nhưng **cách chúng chia qua các dòng** phụ thuộc địa chỉ bắt đầu của payload:

```text
Trường hợp minh họa 1: payload căn theo dòng
  line L0: [0][1][2][3][4][5][6][7]
  line L1: [8][9][10][11][12][13][14][15]

Trường hợp minh họa 2: payload lệch ranh giới
  line L0: ...[0][1]
  line L1: [2][3][4][5][6][7][8][9]
```

Vì vậy `array[0]` và `array[1]` **có khả năng** cùng dòng, không phải đảm bảo tuyệt đối. Nếu `array[0]` và `array[16]` cách nhau **128 byte payload**, chúng không thể nằm trong **cùng một dòng 64 byte**, bất kể vị trí bắt đầu của mảng; nhưng cách tách đó có thể không đủ cho một kiến trúc có dòng lớn hơn hoặc cơ chế truyền dữ liệu khác.

**Padding** là kỹ thuật thêm khoảng trống giữa những vị trí ghi nóng để giảm khả năng chúng cùng cache line. Không nên chọn độ rộng padding bằng một hằng số rồi tuyên bố hoạt động trên tất cả CPU, mọi JVM và mọi phiên bản compiler. Với object, thứ tự field, alignment và mức độ nén layout còn phụ thuộc runtime; với mảng nguyên thủy, khoảng cách giữa các index thường dễ phân tích hơn.

## 6. Ví dụ Java 17: hai luồng ghi hai ô khác nhau

Chương trình sau **chạy được trên Java 17 trở lên**, không yêu cầu thư viện ngoài. Mỗi thread liên tục ghi giá trị vào **chỉ một ô riêng** của một `long[]`. Để bộ biên dịch không loại bỏ hoặc gom những lần ghi vì không có quan sát phù hợp, ví dụ sử dụng `VarHandle.setVolatile` trên phần tử mảng. Hai thread **không bao giờ ghi cùng index**.

Ta so sánh hai cấu hình:

- `distance = 1`: vị trí `0` và `1`, **dễ** nằm cùng một dòng cache.
- `distance = 16`: vị trí `0` và `16`, cách nhau `16 × 8 = 128` byte payload.

### 6.1. Mã nguồn đầy đủ

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.util.concurrent.CountDownLatch;

public final class FalseSharingDemo {
    private static final VarHandle LONG_ELEMENT =
        MethodHandles.arrayElementVarHandle(long[].class);

    private static final int ITERATIONS = 2_000_000;

    private static void writer(
        long[] counters,
        int index,
        int iterations,
        CountDownLatch ready,
        CountDownLatch start
    ) {
        ready.countDown();
        try {
            start.await();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return;
        }

        for (int value = 1; value <= iterations; value++) {
            // Volatile store vào ô riêng của thread này.
            LONG_ELEMENT.setVolatile(counters, index, (long) value);
        }
    }

    private static long trial(int distance, int iterations)
        throws InterruptedException {

        long[] counters = new long[distance + 1];
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        Thread a = new Thread(
            () -> writer(counters, 0, iterations, ready, start),
            "writer-A"
        );
        Thread b = new Thread(
            () -> writer(counters, distance, iterations, ready, start),
            "writer-B"
        );

        a.start();
        b.start();
        ready.await(); // Cả hai thread đã đến điểm chờ.

        long begin = System.nanoTime();
        start.countDown(); // Cho hai thread bắt đầu gần nhau.
        a.join();
        b.join();
        long elapsed = System.nanoTime() - begin;

        if ((long) LONG_ELEMENT.getVolatile(counters, 0) != iterations ||
            (long) LONG_ELEMENT.getVolatile(counters, distance)
                != iterations) {
            throw new AssertionError("Giá trị cuối không đúng");
        }
        return elapsed;
    }

    public static void main(String[] args)
        throws InterruptedException {

        // Làm nóng các đường chạy; chưa dùng làm số liệu kết luận.
        for (int i = 0; i < 3; i++) {
            trial(1, 100_000);
            trial(16, 100_000);
        }

        for (int i = 0; i < 5; i++) {
            long adjacent = trial(1, ITERATIONS);
            long separated = trial(16, ITERATIONS);

            System.out.printf(
                "Lượt %d: gần = %.3f ms, xa = %.3f ms%n",
                i + 1,
                adjacent / 1_000_000.0,
                separated / 1_000_000.0
            );
        }
    }
}
```

Có thể lưu vào `FalseSharingDemo.java` và chạy bằng:

```text
javac FalseSharingDemo.java
java FalseSharingDemo
```

**Đây là thí nghiệm minh họa, không phải benchmark chuyên nghiệp.** Hai trường hợp đều làm cùng số volatile store, nhưng thời gian còn phụ thuộc lịch chạy của hệ điều hành, core được cấp, hyper-threading/SMT, CPU frequency, JIT, độ dài vòng, trạng thái cache và mức độ thật sự cùng dòng. Ngay cả khi hai thread cùng chạy, vị trí kề nhau **không chắc** thuộc cùng một line; trong một lần chạy kết quả có thể không thể hiện false sharing rõ ràng.

### 6.2. Đọc kết quả sao cho không kết luận quá mức

- Nếu cấu hình `distance = 1` thường chậm hơn cấu hình `distance = 16` trong những lần đo được kiểm soát, **false sharing là một giả thuyết hợp lý**, chưa phải bằng chứng duy nhất.
- Nếu hai trường hợp gần như bằng nhau, không có nghĩa CPU “không có cache coherence”: có thể hai phần tử không nằm cùng line, hai thread không chạy trên hai lõi khác nhau, workload chưa đủ nóng hoặc chi phí khác chiếm ưu thế.
- Nếu cấu hình xa chậm hơn, cũng không chứng minh padding là xấu nói chung: cache, phân bổ thread và nhiễu phép đo có thể ảnh hưởng.
- `setVolatile` được dùng để giữ mỗi lần ghi có ý nghĩa quan sát được theo memory model. Volatile store có chi phí riêng; thí nghiệm đo **cả overhead volatile** lẫn các tương tác coherence có thể xảy ra, chứ không cô lập hoàn toàn false sharing.
- Kết quả chỉ có ý nghĩa cho **cấu hình máy đang đo**, không phải số liệu để đưa vào hợp đồng hiệu năng của mọi bản triển khai.

Để xác định nút thắt đáng tin cậy, hãy dùng một framework như **JMH** với phương án benchmark phù hợp, số lần warm-up/measurement rõ ràng, nhiều fork, thí nghiệm đối chứng và bộ đếm phần cứng nếu nền tảng hỗ trợ. Phần này không yêu cầu chạy benchmark trong quá trình học.

## 7. Tách điều kiện đúng/sai khỏi lựa chọn bố trí

Trong ví dụ, hai thread ghi hai biến riêng và main thread gọi `join` trước khi đọc kết quả. Vì vậy các vị trí dữ liệu khác nhau không có tranh chấp về **giá trị logic**; volatile store giúp xác định rõ hành vi truy cập trong thí nghiệm.

Ngược lại, nếu cả hai thread đều thực hiện:

```java
// SAI nếu hai thread cùng cập nhật một ô mà không đồng bộ.
counter[0] = counter[0] + 1;
```

thì đây là **true sharing với read-modify-write không an toàn**, có thể làm mất lượt tăng và vi phạm hợp đồng đồng thời. Chuyển `counter[0]` sang một dòng cache khác **không giải quyết** được việc hai thread cùng ghi một biến. Cần dùng `AtomicLong`, khóa, phân vùng dữ liệu theo chủ sở hữu hoặc cộng vào counter cục bộ rồi gộp sau khi đồng bộ.

Tương tự, nếu mỗi thread được giao `counter[threadId]` nhưng toàn bộ counter nằm sát nhau, chương trình có thể **đúng về giá trị** mà vẫn chịu false sharing. Đây là trường hợp ta mới cân nhắc padding hoặc thay đổi cách cập nhật.

## 8. Giải pháp thường tốt nhất: tổng hợp cục bộ rồi gộp

Nếu hai worker xử lý 1 triệu số liệu độc lập, thay vì sau **mỗi phần tử** lại ghi vào một bộ đếm chung hoặc slot chia sẻ, mỗi worker có thể tích lũy trong biến cục bộ:

```text
Worker 0: localSum0 = tổng phần dữ liệu 0
Worker 1: localSum1 = tổng phần dữ liệu 1
...
Khi các worker hoàn tất:
    total = localSum0 + localSum1 + ...
```

Trong Java, một cách diễn đạt đơn giản:

```java
static long sumRange(long[] values, int from, int to) {
    long local = 0L;
    for (int i = from; i < to; i++) {
        local = Math.addExact(local, values[i]);
    }
    return local;
}

// Mỗi worker tính local và chỉ ghi vào partial[workerId] MỘT LẦN.
// Sau khi join toàn bộ worker:
long total = 0L;
for (long partialSum : partials) {
    total = Math.addExact(total, partialSum);
}
```

Ý tưởng này giảm số lần ghi vào vùng nhớ chia sẻ trong **vòng lặp nóng**, đồng thời tránh cạnh tranh trên cùng một atomic counter. Các biến cục bộ có thể được giữ trong thanh ghi hoặc vị trí gần core hơn theo tối ưu của compiler. Một lần ghi vào `partials[workerId]` sau mỗi batch thường ít nhạy với false sharing hơn hàng triệu lần ghi.

Tuy nhiên:

- Nếu cần **thống kê trực tuyến** trong lúc các worker đang chạy, gộp ở cuối có thể không đáp ứng yêu cầu về độ mới. Có thể chọn gộp định kỳ theo batch và định nghĩa độ trễ cập nhật.
- Với số nguyên cần chính xác, dùng miền đủ rộng và kiểm tra tràn; `Math.addExact` của Java có chính sách ném lỗi khi tràn.
- Với số thực, thứ tự gộp partial sum có thể làm thay đổi kết quả làm tròn. Nếu cần tái lập, hãy quy định thứ tự reduction, thuật toán số học và dung sai.
- Với phép toán không kết hợp, chẳng hạn cập nhật chuỗi phụ thuộc thứ tự hoặc ghi giao dịch, không thể tùy tiện chia rồi gộp mà giữ nguyên ngữ nghĩa.

**Gom theo batch** là chiến lược dữ liệu, không đơn thuần là mẹo phần cứng: nó làm rõ đầu vào, kết quả của từng worker, ranh giới công bố và chính sách xử lý lỗi.

## 9. Padding, phân tách và căn hàng

Nếu worker bắt buộc phải cập nhật một slot riêng nhiều lần và consumer cần quan sát slot đó trong khi chạy, padding có thể hữu ích:

```text
Không padding:
  worker0 -> counters[0]
  worker1 -> counters[1]  // có khả năng cùng cache line

Có khoảng cách theo slot:
  worker0 -> counters[0]
  worker1 -> counters[16] // 128 byte giữa hai long
```

Trong ngôn ngữ cấp thấp, có thể yêu cầu kiểu dữ liệu **căn theo cache line** hoặc đặt các slot vào vùng có stride được kiểm soát. Trong Java/C#/JavaScript, layout object và byte alignment phụ thuộc runtime; khoảng cách theo **phần tử của mảng nguyên thủy** thường dễ dự đoán hơn vị trí hai object độc lập.

Một số phương án:

| Phương án | Ý tưởng | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Thread-local accumulation** | Giữ kết quả trong biến riêng, chỉ gộp cuối pha | Giảm số lần ghi chia sẻ nóng | Kết quả không luôn tức thời |
| **Padding theo slot** | Tách các counter thường xuyên ghi ra khỏi cùng cache line | Vẫn cho phép công bố từng counter | Tốn bộ nhớ, tăng footprint |
| **Tách vùng ghi theo worker** | Worker sở hữu chunk/mảng riêng | Quyền sở hữu rõ, dễ xử lý batch | Cần gộp/chuyển ownership khi cần |
| **SoA hoặc hot/cold split** | Tách cột được ghi bởi các system khác nhau | Hạn chế hai system tranh cùng dòng chứa nhiều trường | Truy vấn theo bản ghi có thể cần đọc nhiều cột |
| **Giảm tần suất ghi** | Gộp nhiều cập nhật thành một lần ghi | Giảm lưu lượng coherence | Thay đổi độ mới của số liệu |
| **Sharded counter / LongAdder** | Nhiều ô tích lũy cho một tổng logic | Giảm cạnh tranh trên cùng ô nóng | Cần gộp, thêm bộ nhớ; hành vi đọc tổng đang chạy có giới hạn |

### Padding không miễn phí

Giả sử có **1 triệu counter**, mỗi counter chỉ cần `long` 8 byte:

- Payload nguyên thủy không padding: `1.000.000 × 8 = 8.000.000 byte` (**8 MB** thập phân).
- Nếu cấp **128 byte/slot**: `1.000.000 × 128 = 128.000.000 byte` (**128 MB**).

Ta tăng payload **16 lần** trước cả overhead cấp phát. Khi số counter lớn, padding có thể khiến working set vượt cache, tăng số trang hoạt động, gây áp lực lên TLB và làm giảm throughput của các tác vụ đọc. Vì vậy, padding thường hợp lý nhất cho **một số ít ô ghi rất nóng**, không phải mọi bản ghi nghiệp vụ.

Một số JVM hoặc thư viện có cơ chế gợi ý tách field, ví dụ `@Contended` ở các môi trường phù hợp; chi tiết có thể phụ thuộc API nội bộ và cờ JVM. Không nên dựa vào một annotation cụ thể như hợp đồng portable của Java. Hãy kiểm tra tài liệu của runtime, điều kiện kích hoạt và layout đo được trước khi áp dụng.

## 10. Chia dữ liệu theo khối: chú ý ranh giới giữa hai worker

Giả sử một mảng `float[] positions` có 1 triệu phần tử và được chia cho bốn worker, mỗi worker chỉ sửa một khoảng chỉ số riêng:

```text
Worker A: [0 ................ 249999]
Worker B: [250000 ........... 499999]
Worker C: [500000 ........... 749999]
Worker D: [750000 ........... 999999]
```

Về logic, các worker không ghi trùng phần tử. Tuy nhiên, **hai phần tử ở hai phía ranh giới** có thể cùng nằm trong một dòng cache. False sharing có thể xảy ra **ngay tại ranh giới chunk**, đặc biệt nếu worker liên tục sửa những vị trí sát ranh giới.

Để giảm rủi ro:

1. Chia theo **đoạn liên tiếp đủ lớn**, tránh phân công kiểu worker A ghi chỉ số chẵn và worker B ghi chỉ số lẻ (hai worker gần như luôn đụng cùng các dòng cache).
2. Nếu nền tảng cho phép, cân nhắc căn ranh giới theo bội số số phần tử trên một dòng cache, **có xét địa chỉ bắt đầu thực tế** và các điều kiện alignment.
3. Giữ quyền sở hữu vùng ghi ổn định trong một batch, tránh liên tục chuyển phần tử giữa các worker đang chạy.
4. Nếu worker chỉ ghi phần tử ở ranh giới **một lần mỗi lượt**, chi phí chia sẻ giả có thể nhỏ; đừng thêm padding khi phép đo không cho thấy nút thắt.

**False sharing của phép quét theo khối thường ít nghiêm trọng hơn kiểu chia chẵn/lẻ**, vì phần lớn cache line nằm hoàn toàn trong đoạn của một worker; chỉ một vài line ở biên bị tác động. Đây là một lý do phân vùng theo vùng liên tiếp thường là lựa chọn khởi đầu tốt.

## 11. SoA, AoS và ECS: layout có tác động đến false sharing

Trong một hệ thống mô phỏng, mỗi entity có `Position`, `Velocity`, `Health`, `DisplayName`. Nếu lưu tất cả trường trong cùng một object AoS, hai system khác nhau có thể ghi vào hai trường **khác nhau nhưng gần nhau về vật lý**:

```text
Core A / Movement: ghi Position.x, Position.y
Core B / Damage:   ghi Health.current
```

Nếu các trường nằm trong cùng dòng cache, hệ thống có thể chịu false sharing **dù mỗi system có quyền ghi vào những trường riêng**. Việc tách `Position` và `Health` thành các cột hay vùng bộ nhớ khác nhau có thể giảm chia sẻ giả giữa hai kiểu cập nhật.

Nhưng không được kết luận rằng SoA luôn loại bỏ false sharing:

- Hai worker cùng ghi `positionsX[i]` và `positionsX[i+1]` có thể vẫn tranh một dòng của cùng cột `x`.
- Nếu một system ghi `x[]` và system khác ghi `y[]` trên hai mảng riêng, nguy cơ cùng line có thể giảm trong những bố trí phổ biến, nhưng layout/allocator thực tế vẫn phải xét.
- **Archetype/chunk ECS** lưu các cột cùng hàng để thuận tiện truy vấn nhiều component; cách một chunk được đặt và chia giữa các worker quyết định vùng ghi nào có thể chia sẻ cache line.
- Các thao tác **structural change** có thể di chuyển entity giữa chunk hoặc thực hiện swap-remove, làm mất hiệu lực index được lưu trước đó. Một cơ chế chống false sharing không được phá vỡ ánh xạ entity ID ↔ component.

Vì thế, thiết kế ECS đồng thời cần cả **read/write set của system** và **quy tắc cấp quyền sở hữu vùng ghi**. Hai system không được chạy song song chỉ vì chúng “được đặt ở hai mảng”; cần chắc chắn chúng không ghi cùng dữ liệu logic và không quan sát trạng thái dở dang trái hợp đồng. Sau đó mới tối ưu locality và false sharing.

### Gợi ý phân pha

```mermaid
flowchart LR
    A["Snapshot / dữ liệu đầu pha"] --> B["Chia chunk theo quyền ghi"]
    B --> C["Các worker xử lý vùng riêng"]
    C --> D["Partial result theo worker"]
    D --> E["Đồng bộ / reduction"]
    E --> F["Công bố kết quả cho pha tiếp"]
```

Khi đọc một snapshot bất biến và ghi vào các buffer đầu ra riêng, thiết kế này còn giúp xử lý lỗi và kiểm thử dễ hơn. Nếu dùng **in-place update**, phải quy định consumer nào được phép đọc trong lúc cập nhật và lúc nào dữ liệu được công bố nhất quán.

## 12. `Atomics` không tự chữa false sharing

Trong môi trường có bộ nhớ chia sẻ như `SharedArrayBuffer` và worker hỗ trợ, JavaScript cung cấp `Atomics` cho những phép truy cập atomic hợp lệ trên typed array. Hai worker có thể dùng hai index riêng của cùng `Int32Array`:

```ts
// Mô hình vùng nhớ chung có thể truyền tới nhiều worker.
const SLOT_STRIDE = 32; // 32 × 4 = 128 byte giữa hai slot
const shared = new SharedArrayBuffer(
  Int32Array.BYTES_PER_ELEMENT * (SLOT_STRIDE + 1)
);
const counters = new Int32Array(shared);

// Trong worker A (giữ tham chiếu tới shared):
// Atomics.add(counters, 0, 1);

// Trong worker B (cũng dùng shared):
// Atomics.add(counters, SLOT_STRIDE, 1);
```

Đây là **phác thảo vị trí lưu dữ liệu**, không phải một chương trình tạo worker đầy đủ. Khi chạy thật, phải chuyển cùng `SharedArrayBuffer` cho các worker theo API của môi trường; trên trình duyệt, quyền dùng SharedArrayBuffer có thể chịu các yêu cầu bảo mật và cross-origin isolation. Với các thao tác atomic, phải xét giới hạn kiểu số và tính đúng của phép cộng; `Int32Array` có ngữ nghĩa số nguyên 32 bit, có thể tràn.

Nếu thay `SLOT_STRIDE` bằng `1`, hai vị trí có khả năng nằm cùng dòng cache. `Atomics.add` bảo đảm **tính atomic ở mức phần tử được hỗ trợ**, nhưng coherence vẫn quản lý dòng cache. Atomic trên **hai vị trí độc lập** không đồng nghĩa chúng có thể được ghi song song mà không tốn cache-line transfer.

Nếu hai worker cùng cộng vào **một index**, đó là true sharing; tách chúng ra hai index mà không có quy tắc gộp sẽ **thay đổi mô hình dữ liệu**. Việc phân chia phải đi kèm phép reduction và hợp đồng về lúc nào có thể đọc tổng.

## 13. `LongAdder`, atomic counter và thống kê đang chạy

Khi nhiều thread thường xuyên tăng **cùng một số đếm logic**, một `AtomicLong` duy nhất có thể trở thành điểm tranh chấp. Trong Java, `LongAdder` thường được dùng cho bộ đếm có rất nhiều lần tăng đồng thời, vì nó phân tán cập nhật theo các ô nội bộ rồi gộp khi đọc. Đây là lựa chọn API giải quyết **true sharing nóng**, có liên quan tới tư duy phân vùng cache line nhưng không thay thế mọi bài toán đếm.

Lưu ý:

- `LongAdder.sum()` **không phải snapshot nguyên tử của tất cả cập nhật đang diễn ra**. Nếu cần một giá trị nhất quán tại thời điểm giao dịch, phải dùng cơ chế đồng bộ/công bố phù hợp.
- Không dựa vào layout của các ô nội bộ như một hợp đồng do ứng dụng tự kiểm soát; chi tiết triển khai có thể thay đổi.
- `AtomicLong` vẫn phù hợp khi cần một giá trị logic có cập nhật/đọc atomic và lượng tranh chấp chấp nhận được.
- Nếu không cần đọc số đếm khi worker đang chạy, **local aggregation + join + reduction** có thể đơn giản hơn cả một cấu trúc atomic phức tạp.

Không có cấu trúc bộ đếm nào tự thay thế **transaction** hoặc logic idempotency khi kết quả được ghi ra database/message broker. Tránh đánh đồng chuyện chia sẻ cache line với việc cùng sửa một số liệu nghiệp vụ có yêu cầu nhất quán.

## 14. False sharing, SIMD và băng thông bộ nhớ

**SIMD** cho phép xử lý nhiều phần tử đồng nhất trong một lượt; các cột `Float32Array` hoặc `float[]` liên tiếp thường thuận tiện cho phép toán vector. Nhưng nhiều worker vector hóa trên cùng một mảng vẫn cần phân vùng ghi đúng cách:

```text
Worker A:  vector store lên phần tử 0..K-1
Worker B:  vector store lên phần tử K..N-1
```

Nếu một cửa sổ vector của A và B ghi vào cùng cache line ở ranh giới, false sharing có thể xảy ra dù các lane không trùng phần tử. Ghi vector không làm mất yêu cầu coherence; nó chỉ thay đổi cách các phép toán và store được nhóm.

Mặt khác, nếu workload chỉ **đọc** một vùng lớn và ghi kết quả vào buffer riêng của từng worker, nút thắt có thể là **băng thông DRAM** chứ không phải false sharing. Các dấu hiệu cần tách:

| Dấu hiệu quan sát | Giả thuyết cần kiểm tra |
| --- | --- |
| Thêm core làm throughput giảm khi ghi counter kề nhau | False sharing hoặc tranh chấp/coherence |
| Tách slot ra xa giúp throughput tăng rõ | Có thể là false sharing; cần đối chứng |
| Mọi worker quét dữ liệu lớn và bão hòa băng thông | Bandwidth bottleneck |
| Nhiều thread chờ cùng lock | Lock contention hoặc true sharing được bảo vệ |
| Quét mảng ngẫu nhiên có nhiều cache/TLB miss | Locality/working set không phù hợp |
| SIMD nhanh khi một thread nhưng chậm khi nhiều thread | Cần xét bandwidth, cache coherence, chia chunk, NUMA |

**NUMA** (*Non-Uniform Memory Access*) là một yếu tố bổ sung trên hệ thống nhiều nút bộ nhớ: vị trí cấp phát dữ liệu và core chạy worker có thể ảnh hưởng độ trễ/băng thông. NUMA không đồng nghĩa false sharing; một phép đo đa lõi có thể bị chi phối bởi cả hai. Không thay đổi chính sách affinity hoặc cấp phát NUMA chỉ dựa trên phỏng đoán về cache line.

## 15. Chẩn đoán: chứng minh bằng nhiều đối chứng

Để phân biệt false sharing với những nguyên nhân khác, thực hiện theo trình tự:

1. **Chọn một đường nóng thật:** ví dụ các worker cập nhật `processedCount[workerId]` sau mỗi sự kiện hoặc hai system cùng ghi các trường gần nhau.
2. **Xác định biến nào được ghi:** lập bảng `worker → địa chỉ/slot logic → tần suất ghi`. Bảo đảm không có **data race hay true sharing ngoài ý muốn** trước khi tối ưu.
3. **Tạo biến thể đối chứng:** giữ nguyên số lượng phép tính và cùng bộ nhớ được đọc, chỉ thay khoảng cách giữa các slot ghi; thêm một biến thể **tích lũy cục bộ** nếu phép toán cho phép.
4. **Cố định giao thức đo:** warm-up, số worker, thời gian chạy, input, phân vùng, phiên bản JDK/runtime và cấu hình CPU càng ổn định càng tốt.
5. **Đo nhiều lượt và đổi thứ tự thử:** tránh trường hợp luôn đo phiên bản A khi CPU nguội, phiên bản B khi CPU nóng hoặc bị throttle.
6. **Theo dõi chỉ số:** throughput, latency, CPU cycles, CPU utilization, số byte cấp phát/GC, và **coherence/HITM-related events** nếu PMU/công cụ cho phép.
7. **Đo toàn pipeline:** padding có giảm chi phí ghi nhưng tăng footprint/GC/TLB và làm chậm phần đọc hay không?
8. **Kiểm tra lại tính đúng:** cùng tổng số lượt xử lý, không mất cập nhật, không đọc nhầm slot, đúng thứ tự công bố nếu có yêu cầu.

Các sự kiện phần cứng liên quan đến cache-line ownership, invalidation và **HITM** (*Hit Modified*) có thể giúp củng cố giả thuyết false sharing trên một số CPU. Tuy nhiên, tên sự kiện, độ chính xác, cách lấy mẫu và công cụ (chẳng hạn chế độ phân tích chia sẻ cache trên Linux) **phụ thuộc kiến trúc, hệ điều hành và quyền truy cập PMU**. Không phải hệ thống nào cũng đo được trực tiếp “số false sharing”. Chỉ số cache miss hoặc CPU utilization chung **không đủ** để kết luận.

### Ma trận benchmark khuyến nghị

| Biến thể | Vùng ghi | Tần suất cập nhật | Bộ nhớ thêm | Thông tin cần đo |
| --- | --- | --- | --- | --- |
| A: Slot kề nhau | `counter[workerId]` | Mỗi phần tử | Thấp | Throughput, coherence, CPU |
| B: Slot cách xa | `counter[workerId * stride]` | Mỗi phần tử | Cao hơn | Độ giảm chuyển quyền cache line |
| C: Thread-local rồi gộp | Giá trị cục bộ + ghi cuối lô | Theo batch | Thấp/vừa | Throughput và độ trễ công bố |
| D: Vùng ghi riêng từng chunk | Mảng được chia theo khoảng liên tiếp | Theo phần tử/chunk | Phụ thuộc layout | False sharing ở biên và cache locality |

Không điền số liệu giả định vào bảng. Khi kết quả thay đổi theo phần cứng hoặc scheduler, hãy ghi rõ độ dao động thay vì chọn một lượt chạy đẹp nhất.

## 16. Kiểm thử hợp đồng đồng thời

Một thay đổi layout chống false sharing **không được thay đổi giá trị nghiệp vụ**. Với mô hình nhiều worker đếm số bản ghi, nên kiểm tra:

| Tình huống | Kỳ vọng |
| --- | --- |
| Hai thread ghi hai slot khác nhau | Không cập nhật nhầm slot; tổng sau khi join đúng |
| 1 worker thay vì 2 | Giá trị đúng; không phụ thuộc vào padding |
| Nhiều worker hơn số slot dự kiến | Từ chối cấu hình hoặc cấp đủ slot, không ghi trùng chỉ số |
| Khoảng cách slot thay từ 1 sang 16 | Kết quả logic không đổi |
| Batch cuối ít phần tử | Không đếm trùng hoặc bỏ sót |
| Không có dữ liệu | Tổng bằng 0, không tạo vòng cập nhật không cần thiết |
| Kết quả cộng vượt miền số | Áp dụng chính sách kiểm tra tràn hoặc kiểu số đủ rộng |
| Thử lại một batch đã commit | Không cộng đôi nếu hợp đồng yêu cầu idempotent |
| Reader lấy tổng khi worker đang chạy | Có quy tắc snapshot/đồng bộ rõ ràng |
| ECS chuyển entity/chunk trong lúc xử lý | Không ghi sang entity khác và không dùng index cũ |
| Nhiều worker ghi cùng logical counter | Có atomic/lock/reduction phù hợp; padding không được dùng thay đồng bộ |

Khi kiểm thử dữ liệu theo slot, hãy dùng phép gộp sau khi **mọi worker đã hoàn tất**, hoặc một giao thức đọc đồng bộ được xác định rõ. Nếu reader đọc partial counters ngay giữa lúc writer còn chạy, số đếm có thể ở nhiều thời điểm khác nhau dù từng phép đọc là atomic.

Một tính chất đơn giản cho phân vùng theo worker:

```text
Tập bản ghi đầu vào = hợp rời nhau của các partition được giao.
Mỗi bản ghi có đúng một worker sở hữu.
Mỗi worker xuất đúng một partial result cho mỗi batch đã hoàn tất.
Gộp tất cả partial result đúng một lần theo khóa batch.
```

Đó là **hợp đồng logic**. Padding và bố trí cache line là tối ưu có thể thay đổi mà không được phá các tính chất trên.

## 17. Những sai lầm thường gặp

1. **Coi hai biến khác nhau chắc chắn không tranh cache line:** coherence thường hoạt động theo dòng, không theo từng biến nghiệp vụ.
2. **Coi false sharing là data race:** false sharing có thể tồn tại khi mọi cập nhật đều hợp lệ và có quyền sở hữu rõ ràng; data race cần xử lý để bảo đảm tính đúng.
3. **Dùng padding để sửa lost update:** hai thread cùng tăng một biến vẫn phải atomic/lock hoặc chia và gộp kết quả.
4. **Giả định dòng cache luôn 64 byte trên mọi CPU:** kích thước dòng và cấu trúc cache phụ thuộc nền tảng.
5. **Giả định hai field của object Java luôn cùng dòng hoặc luôn ở hai dòng khác nhau:** layout JVM không được ngôn ngữ cam kết theo địa chỉ byte cụ thể.
6. **Chia mảng chẵn/lẻ cho hai worker:** có thể làm mỗi line bị hai core ghi liên tục; chia đoạn liên tiếp thường giảm trùng cache line hơn.
7. **Padding mọi phần tử:** làm bộ nhớ tăng mạnh, giảm mật độ cache và có thể tăng cache/TLB miss.
8. **Chỉ đo hai thread trong một lần chạy:** scheduler, JIT, SMT và CPU frequency có thể làm nhiễu kết quả.
9. **Đánh đồng throughput giảm với false sharing:** còn nhiều nguyên nhân như lock contention, true sharing, GC, bandwidth hoặc NUMA.
10. **Dùng `volatile`/atomic rồi tưởng cache line không còn bị tranh:** tính đúng của thao tác atomic không loại bỏ chuyển quyền sở hữu dòng.
11. **Dùng `LongAdder.sum()` như một snapshot transaction trong lúc cập nhật:** tổng đang chạy có thể không đại diện cho một thời điểm nguyên tử.
12. **Cho hai worker ghi hai cột ECS nhưng không kiểm tra quyền đọc/ghi:** layout tối ưu không thay thế đồng bộ và hợp đồng hệ thống.
13. **Quên ranh giới chunk:** hai worker ghi những phần tử liền nhau ở biên có thể cùng đụng một line.
14. **Tối ưu benchmark mà bỏ qua workflow:** giảm thời gian ghi counter nhưng tăng chi phí cấp phát, GC và quét dữ liệu có thể khiến tổng hệ thống chậm hơn.

## 18. Bài tập vận dụng

Một nền tảng mô phỏng có **8 worker** xử lý sự kiện theo từng batch. Mỗi worker nhận một vùng dữ liệu riêng và ghi số sự kiện đã xử lý vào `processedCount[workerId]` sau **mỗi sự kiện**. Tổng số sự kiện có thể lên tới 100 triệu mỗi giờ. Đồng thời, một dashboard cần xem tiến độ khoảng mỗi giây, không cần một giá trị cập nhật ngay ở từng sự kiện.

1. Vẽ sơ đồ giả định tám `long` 8 byte nằm trong một dòng cache 64 byte. Chỉ rõ vì sao dù worker ghi các phần tử riêng, toàn bộ dòng có thể phải chuyển quyền ghi giữa nhiều core.
2. Phân biệt false sharing, true sharing và data race trong hệ thống. Nêu trường hợp nào thuộc về tính đúng và trường hợp nào thuộc hiệu năng.
3. Đề xuất ba thiết kế: **slot kề nhau**, **slot có khoảng cách 128 byte**, và **tổng cục bộ + ghi kết quả sau mỗi batch**. Ghi rõ hợp đồng cập nhật và thời điểm dashboard được đọc.
4. Nếu dùng stride 16 phần tử `long` cho 8 worker, chỉ tính payload phần tử của các slot: cần tối thiểu bao nhiêu phần tử để chứa các chỉ số `0,16,32,...,112`? So sánh với 8 slot không padding. Đừng quên khác biệt giữa phần tử được cấp và byte payload.
5. Với 1 triệu counter thay vì 8 counter, giải thích vì sao padding 128 byte/slot có thể làm chương trình **chậm hơn**, dù nó giảm xác suất hai slot cùng dòng cache.
6. Dựa trên ví dụ Java 17, thiết kế benchmark có nhiều lượt warm-up, nhiều số worker và hai biến thể khoảng cách. Nêu các thông tin phần cứng/runtime cần công bố cùng kết quả.
7. Chuyển hệ thống sang SoA chứa `positionX[]`, `positionY[]` và `health[]`. Nếu Movement và Damage cùng chạy, xác định read/write set và cách chia chunk sao cho đúng trước khi tối ưu false sharing.
8. Khi tốc độ không tăng sau padding, nêu ít nhất bốn giả thuyết khác nhau và phép đo để kiểm chứng.
9. Nếu dashboard cần **tổng chính xác tại một thời điểm thống nhất**, hãy thiết kế cơ chế công bố snapshot hoặc ranh giới đồng bộ, thay vì chỉ đọc các partial counter trong khi worker đang ghi.

**Gợi ý tự kiểm tra:** tám slot cách nhau 16 phần tử cần các chỉ số từ 0 tới 112, nên một mảng có độ dài tối thiểu **113 phần tử `long`**, tức **904 byte payload**; nếu cấp đủ một vùng 16 phần tử cho **mỗi** worker thì là `8 × 16 × 8 = 1024 byte`. Tám slot liên tiếp chỉ cần **64 byte payload**. Hai cách tính padding dùng hai quy tắc cấp phát khác nhau; phải nói rõ mình đang tính kiểu nào. Việc các slot xa nhau có thực sự tăng tốc vẫn phải đo.

**Ghi nhớ:** false sharing xảy ra khi các tác vụ sửa **những biến logic khác nhau** nhưng phần cứng phải phối hợp quyền ghi trên **cùng dòng cache**. Đây chủ yếu là vấn đề **bố trí bộ nhớ và tần suất ghi**, không phải bằng chứng có data race. Hãy đảm bảo tính đúng bằng hợp đồng sở hữu và đồng bộ, ưu tiên tổng hợp cục bộ/chia vùng ghi theo batch, chỉ padding các ô nóng khi số đo cho thấy cần thiết, rồi kiểm chứng tác động lên throughput, cache/TLB, ECS và toàn pipeline.
