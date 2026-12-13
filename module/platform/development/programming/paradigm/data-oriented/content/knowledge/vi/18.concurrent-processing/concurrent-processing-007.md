# Phân vùng dữ liệu khác gì chỉ tăng số luồng thực thi

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **phân vùng dữ liệu (data partitioning)** với **tăng số luồng thực thi (thread-level parallelism)**, và giải thích tại sao chúng không thay thế nhau.
- Chọn ranh giới phân vùng theo **khoảng chỉ số**, **khóa nghiệp vụ**, **shard**, **không gian** hoặc **nhóm component** dựa trên mẫu truy cập.
- Thiết lập **quyền sở hữu dữ liệu**, phạm vi đọc/ghi, yêu cầu thứ tự và điểm đồng bộ để tránh data race, lost update và kết quả không nhất quán.
- Hiểu chi phí của khóa, tranh chấp bộ nhớ, false sharing, NUMA, memory bandwidth, lập lịch và phân vùng lệch tải.
- Thiết kế một phép xử lý mảng theo những đoạn không chồng lấn bằng **Java 17 ForkJoinPool**, so sánh với phiên bản tuần tự.
- Biết khi nào cần phân vùng theo khóa có thứ tự thay vì chia mảng theo chỉ số, và khi nào một phép xử lý phải dùng **halo/border data** hoặc một pha tổng hợp.
- Liên hệ với **Data-Oriented Programming**, SoA, ECS, chunk, SIMD và xử lý theo lô mà không đánh đồng mọi chiến lược tối ưu.
- Lập kế hoạch kiểm thử đồng thời và benchmark đầu-cuối trước khi kết luận thêm luồng hoặc đổi layout có lợi.

Bài thuộc chương **Xử lý đồng thời** của **DATA_ORIENTED_PROGRAMMING**. Module tập trung vào tư duy lấy dữ liệu làm trung tâm: hợp đồng rõ ràng, kiểm soát vùng có thể sửa, tách xử lý khỏi mô hình dữ liệu và tối ưu theo tính cục bộ, ECS, batch, SIMD. Trong xử lý đồng thời, một câu hỏi đặc biệt quan trọng là **ai sở hữu dữ liệu nào tại thời điểm nào?** Nếu chưa trả lời câu hỏi đó, chỉ tăng số luồng có thể khiến hệ thống chậm hơn hoặc sai dữ liệu.

## 1. Một ví dụ: tám luồng vẫn có thể chậm hơn một luồng

Giả sử một dịch vụ cập nhật trạng thái cho một triệu thực thể. Phiên bản đầu tiên dùng một vòng lặp:

~~~text
for entity in all_entities:
    update(entity)
~~~

Nhóm phát triển đổi sang tám luồng cùng chạy hàm **update** trên một danh sách chia sẻ. Ngay sau đó xuất hiện những vấn đề:

- Hai luồng có thể lấy trúng **cùng thực thể**, gây ghi chồng hoặc mất cập nhật.
- Mỗi thao tác phải khóa cả danh sách hoặc khóa một đối tượng chung, khiến các luồng **chờ nhau**.
- Các đối tượng có thể rải rác trên heap; CPU liên tục chờ **cache miss**.
- Các luồng cùng duyệt những trường không cần thiết, gây **tranh chấp băng thông bộ nhớ**.
- Các luồng tạo task quá nhỏ và tốn thời gian cho hàng đợi, lập lịch, đồng bộ.
- Một nhóm thực thể có nhiều công việc nặng, các luồng khác hoàn thành sớm rồi phải chờ.

Như vậy, **tăng số luồng chỉ tăng số tác nhân cố gắng thực hiện công việc**. Nó không tự quyết định tác nhân nào được đọc/ghi phần nào của tập dữ liệu, không tự cải thiện locality, không tự giảm chi phí đồng bộ.

Thay vì bắt đầu bằng số luồng, thiết kế theo dữ liệu sẽ hỏi:

1. Có thể chia tập thành những **phần không chồng lấn** không?
2. Một phép xử lý có phụ thuộc dữ liệu ở phần khác không?
3. Mỗi phần có thể do **một tác nhân sở hữu quyền ghi** trong một pha không?
4. Dữ liệu có thể nằm liên tục hoặc được gom theo các trường mà system cần không?
5. Sau khi các phần hoàn tất, kết quả được **tổng hợp/công bố** như thế nào?

Nếu trả lời rõ những câu này, mới có cơ sở lựa chọn một, bốn, tám hay nhiều luồng.

## 2. Định nghĩa chính xác hai khái niệm

### 2.1. Phân vùng dữ liệu

**Data partitioning** là chia một tập dữ liệu logic thành những miền có ranh giới được định nghĩa rõ. Ví dụ:

~~~text
Tập dữ liệu D có 12 phần tử:

D = [0 1 2 3 4 5 6 7 8 9 10 11]

P0 = [0 1 2 3]
P1 = [4 5 6 7]
P2 = [8 9 10 11]
~~~

Với các phép xử lý phần tử độc lập, ta thường mong muốn:

\[
D=P_0\cup P_1\cup\cdots\cup P_{k-1},
\]

và các phần **không chồng lấn**:

\[
P_i\cap P_j=\varnothing\quad\text{khi }i\ne j.
\]

Đây là mô hình tập hợp cho quyền sở hữu các phần tử chính. Trong những thuật toán cần dữ liệu lân cận, vùng **đọc** có thể chồng lấn giữa các phần; điều phải kiểm soát là **vùng ghi** và tính nhất quán của dữ liệu được đọc.

Phân vùng là quyết định về **dữ liệu và phạm vi trách nhiệm**. Nó có thể tồn tại ngay cả khi chương trình chỉ chạy một luồng.

### 2.2. Tăng số luồng

**Thread-level parallelism** là sử dụng nhiều luồng có thể cùng tiến hành công việc. Tùy runtime và hệ điều hành, các luồng có thể thực thi trên nhiều lõi hoặc luân phiên trên một lõi.

~~~text
Một tập dữ liệu D
        |
  nhiều thread gọi update(...)
        |
  Thread 1, Thread 2, Thread 3, ...
~~~

Nếu không có quy tắc phân chia công việc, các luồng có thể phải cạnh tranh cùng khóa, cùng hàng đợi, cùng vùng cache và cùng bộ nhớ.

**Nhiều luồng không đồng nghĩa nhiều vùng dữ liệu độc lập.** Một chương trình có thể có 32 luồng nhưng tất cả đều chờ một mutex duy nhất; hiệu năng còn có thể tệ hơn một luồng vì overhead.

### 2.3. Bốn trục phải tách bạch

| Trục thiết kế | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Data partition** | Miền dữ liệu nào thuộc phần nào? | Entity ID A–M, N–Z; hash theo account ID |
| **Task/chunk** | Một đơn vị công việc gồm bao nhiêu dữ liệu? | Xử lý 8.192 phần tử/lần |
| **Worker/thread** | Ai thực thi task và có bao nhiêu tác nhân? | ForkJoinPool 4 worker |
| **Physical layout** | Các byte nằm ở đâu và được đọc theo cách nào? | SoA, AoS, chunk liên tục, NUMA node |

Một partition có thể được xử lý bằng nhiều task **nếu hợp đồng cho phép**. Một worker có thể xử lý nhiều partition theo thời gian. Một task có thể được chạy bởi nhiều cấu hình worker khác nhau mà không đổi hợp đồng dữ liệu.

### 2.4. So sánh trực tiếp

| Câu hỏi | Chỉ tăng số luồng | Phân vùng dữ liệu có chủ đích |
|---|---|---|
| Ai được ghi vào phần tử i? | Có thể chưa rõ | Xác định theo partition/pha |
| Hai tác vụ có ghi chồng không? | Phải kiểm tra ở runtime | Có thể loại bỏ bằng ranh giới ghi không chồng |
| Giữ thứ tự theo khóa? | Không tự bảo đảm | Có thể định tuyến mọi sự kiện của khóa về cùng miền |
| Tính cục bộ bộ nhớ? | Không tự cải thiện | Có thể bố trí dữ liệu sát mẫu truy cập |
| Cân bằng tải? | Nhiều worker nhưng có thể cùng tranh chấp | Có thể chia nhỏ/chọn lịch theo lượng việc |
| Có thể chạy một luồng không? | Không phải mục tiêu | Có; partition vẫn có ích |
| Hiệu năng có tự tăng? | Không | Cũng không; cần đo |

**Kết luận sơ bộ:** phân vùng mô tả **cách chia dữ liệu và trách nhiệm**; số luồng mô tả **nguồn lực thực thi**. Muốn song song an toàn và hiệu quả, phải kết nối hai quyết định đó qua một lịch xử lý cụ thể.

## 3. Quyền sở hữu dữ liệu quan trọng hơn việc tạo thêm thread

Giả sử một phần tử **x[i]** được cập nhật theo vận tốc **v[i]**:

\[
x_i'=x_i+v_i\Delta t.
\]

Nếu mỗi chỉ số i được giao cho đúng một task ghi trong một pha, các task có thể cập nhật những khoảng không chồng lấn mà không cần khóa từng phần tử.

~~~text
                   Mảng x
       +-------------+-------------+-------------+
       |    P0       |    P1       |    P2       |
       +-------------+-------------+-------------+
          Worker A      Worker B      Worker C
          ghi [0,4)     ghi [4,8)     ghi [8,12)

Mảng velocity là chỉ đọc trong pha.
~~~

Điều kiện để mô hình này an toàn:

1. **Vùng ghi không chồng lấn** giữa các task chạy đồng thời.
2. **Dữ liệu đọc** không bị luồng khác sửa trái hợp đồng trong khi đọc.
3. Mọi task hiểu cùng **số phần tử, thứ tự và mapping ID → chỉ số**.
4. Người đọc kết quả chỉ truy cập khi có **điểm công bố/happens-before** phù hợp.
5. Các thay đổi cấu trúc như thêm/xóa/sắp xếp không diễn ra đồng thời làm vô hiệu các khoảng chỉ số.

Không cần có một mutex quanh từng phần tử nếu ownership đảm bảo task A chỉ sửa [0,4) và task B chỉ sửa [4,8). Nhưng nếu cả hai cùng sửa **sharedTotal**, sự độc lập của vùng x không loại bỏ data race trên biến tổng đó.

### 3.1. Phân vùng đọc khác phân vùng ghi

Các phép đọc có thể cùng nhìn một vùng dữ liệu bất biến mà không cần sở hữu độc quyền. Chẳng hạn nhiều worker cùng đọc một bảng cấu hình:

~~~text
Shared immutable configuration
       /        |        \
 Worker A   Worker B   Worker C
~~~

Phân vùng đặc biệt quan trọng khi có **ghi**. Đối với dữ liệu chỉ đọc, ta có thể chia công việc theo phép toán và cho phép truy cập trùng vùng nhớ nếu hợp đồng/cơ chế công bố đảm bảo nội dung ổn định.

### 3.2. Một writer không có nghĩa mọi reader đều an toàn

Nếu task A đang cập nhật [0,4) và UI đọc đồng thời toàn bộ x, UI có thể thấy nửa trạng thái cũ, nửa trạng thái mới. Không có data race trên phần tử giữa **các writer** chưa đủ đảm bảo snapshot nhất quán giữa writer và reader.

Giải pháp tùy nhu cầu:

- **Phase barrier:** chờ hoàn thành cả pha ghi trước khi đọc.
- **Double buffering:** đọc từ phiên bản cũ, ghi vào buffer mới, công bố sau khi hoàn tất.
- **Snapshot/version:** tạo phiên bản dữ liệu nhất quán với vòng đời được quản lý.
- **Đồng bộ cụ thể:** khóa, message passing hoặc cơ chế atomic phù hợp với hợp đồng.

Đây là điểm nối trực tiếp với tư duy DOP: cập nhật tại chỗ có thể hợp lý **bên trong vùng được sở hữu**, còn người đọc bên ngoài chỉ thấy trạng thái hợp lệ theo hợp đồng.

## 4. Những cách phân vùng dữ liệu phổ biến

### 4.1. Phân vùng theo khoảng liên tục (range partitioning)

~~~text
Index 0 ....................................... N-1
      | P0 | P1 | P2 | P3 |
~~~

Thích hợp khi:

- Các phần tử được lưu liên tục.
- Mỗi phần tử cần lượng công việc tương đương.
- Phép xử lý không cần đọc/ghi ngẫu nhiên nhiều phần khác.
- Có thể chia thành khoảng **[begin,end)** và dùng cùng kernel.

Lợi ích: ít metadata, dễ bảo đảm vùng ghi không chồng lấn, thuận lợi cho cache và xử lý theo khối.

Rủi ro: nếu công việc mỗi phần tử khác nhau, các khoảng có cùng số lượng vẫn có thể chênh lệch thời gian. Nếu một thuật toán phụ thuộc phần tử lân cận, phải thiết kế vùng đọc biên.

### 4.2. Phân vùng theo khóa (key partitioning)

Ví dụ **(tenant_id, account_id)** là khóa miền thứ tự. Những sự kiện trên cùng tài khoản đi về một partition/queue, còn tài khoản khác có thể chạy song song.

~~~text
Events
   |
   +--> key=A --> Partition 0 --> ordered queue
   +--> key=B --> Partition 1 --> ordered queue
   +--> key=C --> Partition 0 --> ordered queue
~~~

Phù hợp khi:

- Trạng thái của một khóa phải được cập nhật tuần tự.
- Cần giữ thứ tự sự kiện theo khóa.
- Có chỉ mục đến trạng thái hoặc tài nguyên sở hữu cho từng khóa.

Nhược điểm: khóa nóng (hot key) có thể làm một partition quá tải. **Đưa mọi sự kiện cùng khóa đến một partition không tự bảo đảm thứ tự** nếu nhiều worker của partition ấy chạy đồng thời; cần hàng đợi có thứ tự, quyền sở hữu tuần tự hoặc kiểm tra sequence/version.

### 4.3. Hash partitioning

Một cách gán khóa vào P partition:

\[
p=\operatorname{floorMod}(h(\text{key}),P).
\]

Với hash ổn định và cùng P, cùng khóa thường được định tuyến về cùng partition. Cần quy định rõ cách mã hóa khóa và thuật toán hash khi đích định tuyến phải giống nhau giữa nhiều dịch vụ.

Tuy nhiên, tăng P từ 8 lên 9 có thể thay đổi partition của nhiều khóa. Nếu có yêu cầu thứ tự, phải thiết kế **bàn giao khóa, routing version và checkpoint** khi tái cân bằng. Hash partitioning không tự giải quyết quyền truy cập, khử trùng sự kiện hoặc giao dịch nhiều khóa.

### 4.4. Phân vùng theo thời gian hoặc shard lưu trữ

Với hệ thống phân tích log:

~~~text
2026-12-10 → dữ liệu ngày 10
2026-12-11 → dữ liệu ngày 11
2026-12-12 → dữ liệu ngày 12
~~~

Phân vùng theo thời gian có thể hỗ trợ quét/thu hồi theo khoảng ngày. Nhưng một phép truy vấn xuyên nhiều ngày vẫn phải đọc nhiều partition và hợp nhất.

Với hệ thống đã chia shard, nhóm thao tác theo shard có thể giảm truy cập chéo, song không làm transaction xuyên shard tự nguyên tử.

### 4.5. Phân vùng theo vùng không gian

Mô phỏng vật lý hoặc bản đồ có thể chia không gian thành các ô:

~~~text
 +-------+-------+-------+
 | Cell0 | Cell1 | Cell2 |
 +-------+-------+-------+
 | Cell3 | Cell4 | Cell5 |
 +-------+-------+-------+
~~~

Các thực thể trong cùng ô có thể tương tác nhiều hơn với nhau. Đặt chúng gần nhau có thể giúp giảm truy cập xa. Nhưng nếu thuật toán cần hàng xóm trong ô liền kề, phải có quy tắc xử lý **biên (boundary/halo)** để tránh đọc trạng thái chưa nhất quán.

### 4.6. Phân vùng theo component hoặc archetype trong ECS

Trong **Entity-Component-System (ECS)**, một MovementSystem chỉ cần entity có Position và Velocity. Có thể chia dữ liệu thành các chunk chứa component phù hợp:

~~~text
Archetype Position + Velocity
    |
    +--> Chunk 0: Position[] + Velocity[]
    +--> Chunk 1: Position[] + Velocity[]

Archetype Position + Velocity + Health
    |
    +--> Chunk 2: Position[] + Velocity[] + Health[]
~~~

Phân vùng theo tập component giúp bỏ qua dữ liệu không cần thiết cho system, tăng tính cục bộ và giảm bước tra cứu trên mỗi entity. Đổi lại, thêm/xóa component có thể buộc entity di chuyển giữa archetype/chunk và cập nhật mapping.

### 4.7. Bảng lựa chọn ranh giới

| Chiến lược | Ưu tiên | Điều kiện cần giữ |
|---|---|---|
| Range liên tục | Quét mảng số, xử lý đều | Vùng ghi không chồng, ranh giới chỉ số hợp lệ |
| Key/hash | Thứ tự và trạng thái theo entity/account | Routing nhất quán, per-key order, hot-key handling |
| Time | Dữ liệu lịch sử, retention | Truy vấn xuyên khoảng và dữ liệu đến muộn |
| Storage shard | Truy cập dữ liệu theo nơi sở hữu | Transaction/chỉ mục xuyên shard |
| Spatial tile | Phép tính hàng xóm, mô phỏng | Halo/boundary và di chuyển entity giữa ô |
| ECS archetype/chunk | System đọc các component đồng nhất | Mapping ID, chuyển archetype, quyền ghi từng system |

Không nên phân vùng theo “một khóa có sẵn” mà không kiểm tra xem khóa ấy có đúng với **miền phụ thuộc và quyền sở hữu** hay không.

## 5. Ví dụ Java 17: xử lý mảng theo các khoảng không chồng lấn

Ta dùng **ForkJoinPool** để thực hiện cùng phép cập nhật theo nhiều đoạn. Ví dụ không yêu cầu thư viện bên ngoài, chạy trên Java 17.

**Hợp đồng:**

- Mảng **position** và **velocity** có cùng độ dài, và chỉ số i của hai mảng thuộc cùng thực thể.
- **deltaTime** là số hữu hạn, không âm.
- Trong khi tác vụ chạy, không có luồng bên ngoài sửa position hoặc velocity.
- Mỗi task chỉ ghi vào phần tử position trong **[begin,end)** do nó sở hữu.
- Kết quả được dùng sau khi lời gọi pool **invoke** hoàn tất.
- Nếu một task lỗi, không mặc định trạng thái position đã được rollback; cần chiến lược khác nếu nghiệp vụ yêu cầu all-or-nothing.

### 5.1. Đoạn mã hoàn chỉnh

Tệp **PartitionVsThreadsDemo.java**:

~~~java
import java.util.Arrays;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveAction;

public final class PartitionVsThreadsDemo {
    private static final int MIN_CHUNK_SIZE = 16_384;

    private static void validate(
        float[] position, float[] velocity, float deltaTime
    ) {
        if (position == null || velocity == null) {
            throw new IllegalArgumentException("Mảng không được null");
        }
        if (position.length != velocity.length) {
            throw new IllegalArgumentException("Độ dài không khớp");
        }
        if (!Float.isFinite(deltaTime) || deltaTime < 0.0f) {
            throw new IllegalArgumentException("deltaTime không hợp lệ");
        }
    }

    static void advanceScalar(
        float[] position, float[] velocity, float deltaTime
    ) {
        validate(position, velocity, deltaTime);
        for (int i = 0; i < position.length; ++i) {
            position[i] += velocity[i] * deltaTime;
        }
    }

    private static final class MoveRange extends RecursiveAction {
        private final float[] position;
        private final float[] velocity;
        private final float deltaTime;
        private final int begin;
        private final int end;

        MoveRange(
            float[] position, float[] velocity,
            float deltaTime, int begin, int end
        ) {
            this.position = position;
            this.velocity = velocity;
            this.deltaTime = deltaTime;
            this.begin = begin;
            this.end = end;
        }

        @Override
        protected void compute() {
            if (end - begin <= MIN_CHUNK_SIZE) {
                for (int i = begin; i < end; ++i) {
                    position[i] += velocity[i] * deltaTime;
                }
                return;
            }

            int middle = begin + (end - begin) / 2;
            invokeAll(
                new MoveRange(
                    position, velocity, deltaTime, begin, middle
                ),
                new MoveRange(
                    position, velocity, deltaTime, middle, end
                )
            );
        }
    }

    static void advancePartitioned(
        float[] position, float[] velocity,
        float deltaTime, int workers
    ) {
        validate(position, velocity, deltaTime);
        if (workers <= 0) {
            throw new IllegalArgumentException("workers phải dương");
        }

        ForkJoinPool pool = new ForkJoinPool(workers);
        try {
            pool.invoke(
                new MoveRange(
                    position, velocity,
                    deltaTime, 0, position.length
                )
            );
        } finally {
            pool.shutdown();
        }
    }

    public static void main(String[] args) {
        int n = 131_072;
        float[] position = new float[n];
        float[] velocity = new float[n];
        for (int i = 0; i < n; ++i) {
            position[i] = i % 100;
            velocity[i] = (i % 7) * 0.25f;
        }

        float[] expected = position.clone();
        float[] actual = position.clone();
        advanceScalar(expected, velocity, 0.5f);
        advancePartitioned(actual, velocity, 0.5f, 4);

        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError("Kết quả khác nhau");
        }
        System.out.println("Kết quả khớp, N = " + n);
    }
}
~~~

Biên dịch và chạy với JDK 17:

~~~text
javac PartitionVsThreadsDemo.java
java PartitionVsThreadsDemo
~~~

Không cần thư viện ngoài hoặc module incubator cho ví dụ này. Chương trình chỉ nhằm minh họa **cách chia quyền ghi**, không phải một benchmark chứng minh rằng 4 worker nhanh hơn 1 worker.

### 5.2. Vì sao các khoảng không ghi chồng nhau?

Nếu một task phụ trách **[begin,end)**, nó chia thành:

~~~text
              [begin, end)
                  |
         middle = begin + (end-begin)/2
                  |
       +----------+----------+
       |                     |
 [begin, middle)       [middle, end)
~~~

Hai khoảng con không có chỉ số chung. Đệ quy tiếp tục chia cho đến khi đủ nhỏ. Vì vậy, trong một lần chạy hợp lệ, mỗi vị trí x[i] chỉ được ghi bởi một task.

**Điều kiện để lập luận đúng:** bên ngoài không chạy một lời gọi advancePartitioned khác trên cùng mảng position cùng lúc, không sửa cấu trúc mảng và không cập nhật vị trí từ luồng thứ ba.

### 5.3. Vì sao vẫn cần điểm chờ?

**ForkJoinPool.invoke** hoàn thành khi tác vụ gốc đã hoàn thành; các tác vụ con được đồng bộ thông qua **invokeAll**. Trong đường chạy thành công, caller có thể sử dụng kết quả sau khi invoke trả về.

Đây là một ranh giới đồng bộ. Nếu caller trao mảng cho một reader khác trước khi hàm hoàn tất, vẫn cần quy tắc công bố và đồng bộ riêng.

### 5.4. Vì sao không tạo một task cho mỗi phần tử?

Mỗi task có chi phí tạo, đưa vào queue và lập lịch. Với một phép nhân cộng rất nhỏ, tạo 131.072 task có thể tốn hơn nhiều so với xử lý phần tử. Trong ví dụ, mỗi task lá xử lý tối đa **16.384** phần tử, giúp khấu hao chi phí task.

Ngưỡng 16.384 là **tham số minh họa**, không phải một hằng số tối ưu cho mọi CPU. Dữ liệu nhỏ có thể chạy tốt hơn bằng vòng scalar, còn công việc nặng hơn có thể cần ngưỡng khác.

### 5.5. Có cần tạo ForkJoinPool ở mỗi lời gọi?

Ví dụ tạo rồi shutdown một pool để dễ hiểu vòng đời. Trong hệ thống thực, việc tạo thread pool liên tục có overhead. Có thể dùng pool được quản lý và tái sử dụng ở tầng dịch vụ, miễn giới hạn nguồn lực, quyền sở hữu và lifecycle được thiết kế rõ ràng.

### 5.6. Nếu cần all-or-nothing?

Phiên bản trên **cập nhật tại chỗ**. Nếu task hoặc dữ liệu lỗi ở giữa quá trình, một phần position có thể đã đổi.

Để công bố nguyên tử ở cấp tập về mặt quan sát, có thể:

1. Giữ **position** làm snapshot đầu vào chỉ đọc.
2. Tạo **nextPosition** riêng.
3. Cho các task ghi những khoảng không chồng lấn của nextPosition.
4. Chờ mọi task hoàn tất và kiểm tra kết quả.
5. Công bố nextPosition bằng cơ chế đồng bộ phù hợp; nếu lỗi thì bỏ phiên bản chưa công bố.

Chiến lược này tốn thêm bộ nhớ và có thể tăng băng thông ghi, nhưng giúp người đọc không thấy trạng thái cập nhật nửa chừng.

## 6. Phân vùng theo chỉ số khác với phân vùng theo khóa

Ví dụ Java trên phù hợp vì mỗi phần tử được xử lý **độc lập theo chỉ số**. Nhưng với một luồng sự kiện cập nhật số dư tài khoản:

~~~text
Tài khoản A:
  seq 1: +100
  seq 2: -40
  seq 3: +20

Tài khoản B:
  seq 1: +50
  seq 2: -10
~~~

Nếu chia sự kiện theo khoảng chỉ số input, hai task có thể xử lý các sự kiện của A khác thứ tự. Chia theo **account_id** phù hợp hơn vì bất biến nghiệp vụ yêu cầu trạng thái của A được cập nhật tuần tự.

### 6.1. Một router khóa đơn giản trong Java

~~~java
import java.util.Objects;

static int partitionFor(
    String tenantId, String accountId, int partitionCount
) {
    if (partitionCount <= 0) {
        throw new IllegalArgumentException("partitionCount phải dương");
    }
    int hash = Objects.hash(tenantId, accountId);
    return Math.floorMod(hash, partitionCount);
}
~~~

Với hai khóa là String và cùng số partition, phương pháp này cho kết quả gán lặp lại trong cùng quy ước hash. Đây chỉ là **ví dụ định tuyến**, không phải hàm hash bảo mật, cơ chế phân quyền hoặc công thức bảo đảm không va chạm.

Để dùng định tuyến bền vững giữa các dịch vụ/ngôn ngữ, cần quy định **thuật toán hash, encoding của khóa, thứ tự trường và routing version**. Nếu số partition thay đổi, nhiều khóa có thể được gán lại.

### 6.2. Từ route đúng đến thực thi đúng thứ tự

~~~text
Event A/seq=1 ──┐
Event A/seq=2 ──┼──> Partition 2 -> ordered queue -> one active owner
Event A/seq=3 ──┘

Event B/seq=1 ──────> Partition 0 -> independent owner
~~~

Để giữ thứ tự:

- Các sự kiện của cùng khóa phải được đưa vào một **miền có thứ tự**.
- Worker không được để sự kiện seq=3 hoàn tất trước seq=2 nếu ngữ nghĩa cấm.
- Có thể dùng **expected sequence/version** để phát hiện sự kiện thiếu hoặc đến trễ.
- Retry của seq=2 có thể chặn riêng khóa A mà không chặn khóa B.

**Nhiều worker xử lý cùng một partition** vẫn có thể đảo thứ tự nếu không có protocol. Chỉ định partition là bước tổ chức dữ liệu; trình tự thực thi cần hợp đồng riêng.

### 6.3. Phụ thuộc chéo giữa các khóa

Chuyển tiền từ tài khoản A sang B chạm cả hai tài khoản. Nếu A và B thuộc hai partition, xử lý từng partition độc lập không bảo đảm chuyển tiền nguyên tử.

Cần thiết kế giao dịch, giao thức điều phối hoặc cơ chế bù trừ tùy yêu cầu hệ thống. **Phân vùng theo khóa không giải quyết được mọi ràng buộc xuyên khóa**.

## 7. Phân vùng tĩnh và phân phối công việc động

### 7.1. Static partitioning

Chia tập thành P đoạn cố định, mỗi worker nhận một đoạn:

~~~text
Worker 0 -> [0, 25000)
Worker 1 -> [25000, 50000)
Worker 2 -> [50000, 75000)
Worker 3 -> [75000, 100000)
~~~

Ưu điểm: đơn giản, ít chi phí lập lịch, dễ dự đoán quyền sở hữu. Phù hợp khi lượng việc trên mỗi phần tử tương đối đồng đều.

Nhược điểm: một đoạn có nhiều phần tử nặng sẽ trở thành **straggler**; các worker khác xong sớm nhưng phải đợi.

### 7.2. Dynamic scheduling và work stealing

Chia dữ liệu thành nhiều chunk, worker rảnh lấy chunk tiếp theo:

~~~text
Chunks: C0 C1 C2 C3 C4 C5 C6 C7 ...
           |
       task queue
        /  |  \
       W0  W1  W2
~~~

Cách này có thể cân bằng tải tốt hơn khi chi phí mỗi chunk khác nhau, nhưng làm tăng overhead queue và yêu cầu quản lý **ownership của chunk**.

**Work stealing** cho phép một worker rảnh lấy task của worker khác. Nó phù hợp cho những task độc lập, nhưng cần thận trọng nếu task mang trạng thái/sequence của một khóa và không được đổi chủ khi chưa bàn giao.

### 7.3. Partition không phải task

Một **partition logic** có thể được chia thành nhiều task nhỏ theo thời gian. Ví dụ mọi sự kiện của tài khoản A thuộc partition P, nhưng chỉ một task đang hoạt động cho A tại một thời điểm; task tiếp theo tiếp tục từ sequence đã xác nhận.

Ngược lại, một worker có thể phục vụ hàng nghìn partition nhỏ lần lượt. Số partition không cần bằng số thread. Việc ép 1 partition = 1 thread có thể gây quá nhiều thread hoặc bỏ phí nguồn lực.

### 7.4. Granularity và chi phí lập lịch

Gọi c là chi phí cố định mỗi task và t là thời gian xử lý hữu ích một phần tử. Khi mỗi task chỉ xử lý một phần tử, overhead có thể tỷ lệ với N × c.

Nếu mỗi task xử lý B phần tử, số task xấp xỉ N/B và overhead tương ứng giảm. Tuy nhiên B quá lớn có thể làm giảm cân bằng tải hoặc vượt working set của cache.

Chọn kích thước chunk theo **thời gian xử lý, số byte, cache và chi phí lập lịch**, không chỉ theo số worker.

## 8. Tăng luồng không vượt được giới hạn thuật toán

### 8.1. Định luật Amdahl

Nếu phần tỷ lệ **s** của công việc bắt buộc tuần tự, còn phần **1−s** có thể song song lý tưởng trên P worker, giới hạn tăng tốc mô hình đơn giản:

\[
S(P)\leq \frac{1}{s+\frac{1-s}{P}}.
\]

Ví dụ, 20% thời gian là tuần tự:

\[
S(8)\leq\frac{1}{0{,}2+\frac{0{,}8}{8}}
       =\frac{1}{0{,}3}\approx 3{,}33.
\]

Dù có tám worker, trần lý tưởng theo giả định chỉ khoảng **3,33 lần**, chưa tính chi phí tạo task, khóa, cache miss, truyền dữ liệu và đồng bộ.

**Lưu ý:** đây là một mô hình cho workload cố định. Với workload tăng theo số worker hoặc thuật toán khác, có thể cần mô hình khác. Không nên dùng Amdahl như phép dự đoán chính xác throughput một dịch vụ mạng.

### 8.2. Bộ nhớ cũng có giới hạn thông lượng

Giả sử mỗi phần tử cần đọc 8 byte và ghi 4 byte theo một mô hình logic đơn giản. Với N phần tử, có tối thiểu khoảng:

\[
12N\text{ byte}
\]

lưu lượng logic nếu không tính tái sử dụng cache, metadata và write allocation. Với 10 triệu phần tử, đó là khoảng **120 MB** dữ liệu logic.

Nếu một vài worker đã dùng gần hết băng thông RAM khả dụng, thêm worker có thể không tăng throughput tương ứng. Thậm chí nhiều worker có thể gây cache contention hoặc khiến độ trễ tăng.

**SIMD** giúp thực hiện phép toán trên nhiều lane; **multithreading** giúp nhiều tác vụ chạy đồng thời; **partitioning** giúp xác định cách dữ liệu được chia. Cả ba đều không thể vượt giới hạn băng thông chỉ bằng việc đổi tên mô hình.

### 8.3. CPU-bound khác I/O-bound

Một tác vụ **CPU-bound** có thể hưởng lợi từ nhiều lõi nếu đủ độc lập và không bị giới hạn khác.

Một tác vụ **I/O-bound** có thể có nhiều luồng đang chờ mạng hoặc đĩa; tăng concurrency đôi khi cải thiện khả năng che giấu thời gian chờ, nhưng chỉ đến khi chạm quota, connection pool, giới hạn tài nguyên đích hoặc backpressure.

Với Java, nhiều thread chờ I/O không nhất thiết cần phân vùng dữ liệu vật lý liên tục. Vẫn phải xác định ranh giới ghi, thứ tự, số request đồng thời và idempotency.

## 9. Cache locality, false sharing và NUMA

### 9.1. Phân vùng liên tục giúp gì?

Khi một worker duyệt khoảng liên tục của mảng số, nhiều phần tử kề nhau có thể nằm trong cùng cache line. Prefetch có thể đưa dữ liệu đến trước, giảm thời gian chờ và giảm số byte không hữu ích.

~~~text
Array x:
  Cache line A | x0 x1 x2 ... x15 |
  Cache line B | x16 ...     x31 |
  ...
~~~

Ví dụ minh họa giả định **float32** và cache line 64 byte; không phải mọi CPU dùng cùng kích thước line.

Nếu thay vào đó mỗi phần tử là một đối tượng riêng có nhiều cấp con trỏ, CPU có thể phải thực hiện nhiều truy cập ngẫu nhiên. Thêm luồng có thể tạo thêm yêu cầu bộ nhớ nhưng cũng tăng tranh chấp.

### 9.2. False sharing: khác phần tử nhưng cùng cache line

Hai luồng ghi vào hai biến riêng, nhưng các biến ở cùng cache line. Cơ chế cache coherence phải chuyển quyền ghi line giữa các lõi dù về mặt logic hai biến độc lập.

~~~text
Một cache line:
  [counter_A | counter_B | ...]
       ^           ^
    Worker A    Worker B
~~~

Đây gọi là **false sharing**. Nó không phải data race nếu mỗi biến thật sự được sở hữu riêng; vẫn có thể gây chậm vì chi phí coherence.

Các cách giảm khi có bằng chứng:

- Chia vùng ghi theo chunk đủ lớn và ranh giới hợp lý.
- Dùng bộ tích lũy riêng cho mỗi worker rồi merge sau pha.
- Bố trí biến ghi nóng không dùng cùng cache line nếu phù hợp.

Đừng padding mọi biến một cách máy móc: padding làm tăng working set, có thể giảm hiệu quả cache khi đọc và tốn bộ nhớ.

### 9.3. NUMA: vị trí RAM cũng ảnh hưởng

Trên máy nhiều socket hoặc kiến trúc **NUMA**, lõi truy cập RAM cục bộ có thể nhanh hơn truy cập RAM gắn với nút khác.

Khi phân vùng dữ liệu lớn:

- Có thể gắn worker với vùng dữ liệu gần node của nó khi nhu cầu thực tế đòi hỏi.
- Tránh di chuyển task liên tục giữa node nếu làm mất locality.
- Cân nhắc nơi trang nhớ được cấp hoặc chạm lần đầu.

Tuy nhiên, **NUMA-aware scheduling** là tối ưu phụ thuộc môi trường; không cần cho ứng dụng nhỏ trên một máy đơn giản. Chỉ triển khai khi profiler cho thấy chi phí đáng kể.

## 10. AoS, SoA, ECS và phân vùng theo thao tác

### 10.1. AoS: gom trường theo thực thể

~~~cpp
struct Entity {
    float x, y, vx, vy;
    int id;
    bool active;
};

std::vector<Entity> entities;
~~~

Trong C++, vector các bản ghi giữ đối tượng liên tục. AoS thuận lợi khi thao tác cần nhiều trường của cùng entity. Nhưng MovementSystem chỉ dùng x/y/vx/vy có thể đọc các trường không cần thiết trong cùng stride.

### 10.2. SoA: gom trường theo phép xử lý

~~~text
ids[]        [id0  id1  id2  ...]
x[]          [x0   x1   x2   ...]
y[]          [y0   y1   y2   ...]
vx[]         [vx0  vx1  vx2  ...]
vy[]         [vy0  vy1  vy2  ...]
active[]     [a0   a1   a2   ...]
~~~

Một worker chỉ cần xử lý khoảng **[begin,end)** của các cột liên quan; nó không nhất thiết đọc metadata lạnh. Nếu cột số liên tục và phép toán đồng nhất, **SIMD** có thể có lợi.

SoA đòi hỏi bảo trì các cột đồng bộ và ánh xạ ID → vị trí. **Các cột cùng chiều dài chưa đủ** nếu chúng bị sắp xếp lệch thực thể.

### 10.3. ECS: system và chunk làm ranh giới

Trong ECS, system có thể chọn những chunk có đủ component rồi đưa các chunk vào worker pool:

~~~text
MovementSystem
       |
       v
matching chunks with Position and Velocity
       |
       +--> Chunk 0 → worker
       +--> Chunk 1 → worker
       +--> Chunk 2 → worker
~~~

Mỗi chunk có thể là đơn vị quyền ghi nếu các chunk không chồng lấn vùng dữ liệu. Nhưng nếu một system khác cũng ghi Position cùng pha, cần điều phối dependency giữa system, không chỉ giữa chunk.

Ví dụ, **DamageSystem** và **HealingSystem** cùng thay Health. Phân vùng entity không giải quyết việc hai system cùng ghi một component nếu chúng chạy đồng thời trên cùng entity. Có thể xếp hai pha theo thứ tự hoặc dùng một cơ chế gộp thay đổi được định nghĩa rõ.

### 10.4. Không nhầm SIMD và thread partition

SIMD xử lý nhiều lane **trong một worker**; thread partition cho phép nhiều worker xử lý những vùng khác nhau. Một phép xử lý có thể áp dụng cả hai:

~~~text
Tập N phần tử
     |
  Chia thành chunk không chồng
     |
  Mỗi chunk -> worker
     |
  Worker chạy vector kernel + xử lý tail
~~~

Nhưng chuyển AoS → SoA hoặc sao chép dữ liệu trước/sau mỗi kernel cũng có chi phí. Đo end-to-end, không chỉ tốc độ vòng kernel.

## 11. Khi các partition có phụ thuộc: stencil và halo

Một số thuật toán không thể chỉ cập nhật từng phần tử độc lập. Ví dụ tính giá trị mới của ô i dựa trên cả hai hàng xóm:

\[
next_i=\frac{old_{i-1}+old_i+old_{i+1}}{3}.
\]

Nếu mỗi worker **ghi trực tiếp vào old** và worker khác cũng đang đọc old, kết quả phụ thuộc thứ tự cập nhật và có thể sai ngữ nghĩa của phép tính “tất cả ô dùng trạng thái cũ”.

### 11.1. Phân vùng vùng ghi, chia sẻ vùng đọc bất biến

~~~text
old (đọc, giữ nguyên trong pha):
  ... [P0] [P1] [P2] ...
         ^     ^
      biên giữa các partition

next (ghi):
  Worker 0 chỉ ghi next thuộc P0
  Worker 1 chỉ ghi next thuộc P1
  Worker 2 chỉ ghi next thuộc P2
~~~

Mỗi worker có thể đọc old ở vùng hàng xóm **qua biên** để tính ô rìa. Đó là **halo/border data**. Vùng đọc được phép chồng lấn, nhưng vùng ghi next phải độc lập.

### 11.2. Vì sao cần double buffering?

Với thuật toán cần tất cả giá trị cùng dựa trên trạng thái cũ, **old** là snapshot của bước hiện tại, còn **next** là kết quả. Sau khi mọi worker hoàn thành, công bố next thành trạng thái mới.

Nếu chỉ dùng một mảng và cập nhật tại chỗ, muốn đúng kết quả snapshot phải có thuật toán đồng bộ tương đương; không được giả định giá trị hàng xóm chưa đổi.

### 11.3. Partition boundary có chi phí

Phân vùng quá nhỏ có thể làm tỷ lệ phần dữ liệu halo trên phần dữ liệu nội bộ tăng, khiến nhiều dữ liệu biên bị đọc hoặc truyền qua node. Phân vùng quá lớn lại làm khó cân bằng tải và tận dụng nhiều lõi.

Đây là một ví dụ cho thấy tối ưu đồng thời không chỉ là tăng thread; kích thước và hình dạng **partition** có thể quyết định lượng giao tiếp giữa các worker.

## 12. Reduction: nhiều phần xử lý nhưng một kết quả

Giả sử cần tổng doanh thu của N dòng hàng. Nếu mọi worker cùng cộng vào một **sharedTotal** có khóa, các worker có thể phải chờ nhau sau mỗi dòng.

Một cách thường hiệu quả hơn:

1. Mỗi partition tính **localTotal** riêng.
2. Sau khi các task hoàn thành, một bước **reduce/merge** gộp các tổng cục bộ.

~~~text
P0 -> total0 ─┐
P1 -> total1 ─┤
P2 -> total2 ─┼─> merge -> total
P3 -> total3 ─┘
~~~

### 12.1. Những điều kiện cần xác định

- Phép gộp có kết hợp được về mặt ngữ nghĩa không?
- Nếu dùng số thực, thay đổi thứ tự cộng có làm vượt sai số chấp nhận không?
- Nếu dùng số nguyên độ rộng cố định, có thể tràn số không?
- Một partition lỗi có làm cả phép tổng hợp không hợp lệ không?
- Có cần công bố kết quả theo revision đầu vào không?

Không phải mọi kết quả toàn tập đều có thể gộp từ vài scalar đơn giản. Trung vị chính xác, xếp hạng toàn cục hoặc kiểm tra trùng giữa các partition có thể cần thêm chỉ mục hoặc pha hợp nhất.

### 12.2. Shared mutable counter và contention

Một bộ đếm atomic có thể tránh lost update, nhưng nếu mọi worker cùng cập nhật nó sau mỗi phần tử, contention vẫn có thể làm chậm. **Đúng về đồng thời không đồng nghĩa hiệu quả về hiệu năng.**

Nếu kết quả cuối cho phép, dùng bộ đếm riêng theo partition và tổng hợp một lần thường giảm số lần truy cập vào cùng một cache line.

## 13. Phân vùng lệch tải và nhóm dữ liệu nóng

### 13.1. Partition bằng nhau nhưng công việc không bằng nhau

Giả sử mỗi worker nhận 25.000 bản ghi, nhưng một phần có payload nặng gấp 100 lần. Tách đều số bản ghi có thể tạo một worker chạy quá lâu.

Cần cân nhắc chia theo:

- Tổng **byte** hoặc kích thước payload.
- Chi phí tính toán ước lượng.
- Mức độ phức tạp của thao tác.
- Khóa nghiệp vụ khi bắt buộc giữ thứ tự.

Dynamic scheduling có thể giúp với các task độc lập. Nếu ràng buộc per-key không cho phép thay đổi thứ tự, cần điều phối theo khóa và tránh hai task cùng sở hữu khóa một lúc.

### 13.2. Hot key

Một tài khoản hoặc tenant nhận 90% sự kiện có thể khiến partition của nó quá tải. Tăng từ 4 lên 16 thread không chắc giúp vì 90% công việc vẫn bị khóa bởi thứ tự của một khóa.

Giải pháp tùy nghiệp vụ:

- Nếu các thực thể con độc lập, chia theo **khóa nhỏ hơn** như (tenant, entity).
- Nếu các thao tác trên cùng khóa có thể được gộp, thử **coalescing** theo quy tắc cho phép.
- Nếu bắt buộc giữ thứ tự toàn khóa, cần tăng hiệu quả xử lý tuần tự hoặc thay đổi hợp đồng.
- Dùng quota/fair scheduling để nhóm nóng không làm các nhóm khác đói tài nguyên.

### 13.3. Không ghép partition bằng cách làm mất tính toàn vẹn

Thay đổi khóa phân vùng để cân bằng tải có thể làm mất thứ tự giao dịch, phá vỡ trạng thái chỉ mục hoặc khiến cùng entity có hai writer. Một kế hoạch rebalancing phải bao gồm **chuyển quyền sở hữu, điểm dừng, checkpoint và routing version**.

## 14. Backpressure và giới hạn concurrency

Nếu nguồn sinh 20.000 sự kiện/giây mà worker chỉ xử lý 8.000 sự kiện/giây, backlog sẽ tăng:

\[
20.000-8.000=12.000\text{ sự kiện/giây}.
\]

Nếu không có giới hạn hàng đợi, bộ nhớ có thể tăng mãi và độ trễ không còn chấp nhận được.

**Backpressure** là cách hệ thống điều tiết tốc độ từ nguồn đến nơi xử lý. Có thể dùng:

- Queue có giới hạn số phần tử và tổng byte.
- Giảm tốc độ producer khi queue đầy.
- Tạm dừng đọc từ stream có cơ chế demand.
- Ghi dữ liệu sang nơi lưu bền vững khi phù hợp.
- Từ chối hoặc hợp nhất sự kiện chỉ khi hợp đồng nghiệp vụ cho phép.

### 14.1. Tăng thread có giải quyết được backlog?

Chỉ có thể khi các tác vụ thực sự song song được và còn tài nguyên chưa sử dụng. Nếu cơ sở dữ liệu đã đạt giới hạn connection/băng thông hoặc một partition phải xử lý tuần tự, thêm thread có thể làm tăng contention.

### 14.2. Hạn mức theo partition

Một hàng đợi chung có thể bị chiếm bởi tenant lớn. Có thể dùng queue giới hạn theo tenant/partition, các ngưỡng ưu tiên hoặc scheduler công bằng, miễn vẫn bảo toàn thứ tự theo khóa khi cần.

Đo **queue age**, **backlog theo partition** và **p95/p99 latency**, không chỉ thông lượng tổng.

## 15. Lỗi, hủy tác vụ và kết quả không đầy đủ

### 15.1. Một partition lỗi không có nghĩa các partition khác rollback

Nếu partition A đã cập nhật một nửa bản ghi rồi gặp exception, partition B có thể đã hoàn tất. Cần định nghĩa:

- **Partial success** có được phép không?
- Toàn batch có cần all-or-nothing không?
- Nếu cần rollback, cơ chế nào hỗ trợ rollback thật sự?
- Khi retry, những thao tác đã thành công được nhận biết bằng cách nào?

Một **try/catch** quanh task không biến cập nhật nhiều vùng nhớ thành một transaction.

### 15.2. Idempotency và retry

Với I/O hoặc tác dụng phụ ngoài tiến trình, timeout không chứng minh server chưa xử lý. Khi retry partition, có thể gửi lại những thao tác đã hoàn thành.

Hợp đồng có thể cần:

- ID thao tác/idempotency key ổn định cho từng sự kiện.
- Trạng thái xử lý theo khóa/sequence.
- Checkpoint sau khi kết quả đã được ghi bền vững.
- Quy tắc retry có giới hạn, backoff và xử lý lỗi kéo dài.

**Exactly-once end-to-end** không tự có chỉ vì partition chỉ có một worker. Phải xác định rõ điểm commit, cách khử trùng và nguồn sự thật.

### 15.3. Hủy công việc

Khi hủy một tác vụ song song, các task đã chạy có thể đã sửa một phần dữ liệu. Nếu cần hủy an toàn:

1. Dùng vùng kết quả riêng chưa công bố.
2. Đặt cờ/hợp đồng hủy được worker kiểm tra ở các điểm an toàn.
3. Chờ hoặc quản lý vòng đời những task còn chạy.
4. Chỉ công bố kết quả khi toàn pha được chấp nhận.

Với API Java, việc gọi hủy hay interrupt **không tự động hoàn tác** những ghi nhớ đã xảy ra. Bài toán ở cấp dữ liệu phải được giải quyết riêng.

## 16. Kiểm thử đồng thời: đúng trước, nhanh sau

Một phép song song có thể chạy đúng ở một lần thử nhưng lỗi ngẫu nhiên trên môi trường khác. Cần kiểm tra cả **ngữ nghĩa** lẫn **tương tranh**.

### 16.1. Bộ kiểm thử chức năng

- Mảng rỗng, một phần tử, kích thước nhỏ hơn chunk.
- Kích thước chia hết và không chia hết chunk.
- Số worker bằng 1, 2, 4, 8.
- Dữ liệu âm, zero và các giá trị biên hợp lệ.
- Dữ liệu đầu vào thiếu hoặc hai cột khác chiều dài.
- Các phần tử độc lập cho kết quả tương đương scalar.
- Tác vụ có thứ tự theo khóa không bị đảo sequence.
- Đọc/ghi qua partition boundary ở thuật toán hàng xóm.
- Khi lỗi/timeout, kết quả được công bố đúng hợp đồng.

### 16.2. Kiểm thử lịch thực thi

Có thể dùng dữ liệu và scheduler làm tăng khả năng lộ lỗi:

- Cố ý thêm độ trễ nhỏ vào những task nhất định.
- Cho phép task kết thúc khác thứ tự bắt đầu.
- Chạy lặp lại dưới các số worker khác nhau.
- Cố ý tạo hot key, retry hoặc lỗi tại ranh giới chuyển partition.
- Kiểm tra rằng cùng ID không có hai writer hoạt động trái hợp đồng.

Không nên coi việc “chạy 10 lần đều đúng” là bằng chứng tuyệt đối không có data race. Đối với ngôn ngữ/toolchain có hỗ trợ, dùng sanitizer hoặc công cụ kiểm tra đồng thời phù hợp.

### 16.3. Kiểm thử tính nhất quán của snapshot

Nếu reader cần snapshot:

1. Cho writer chạy trên vùng kết quả riêng.
2. Tạo reader đọc liên tục phiên bản đã công bố.
3. Xác nhận reader không thấy pha cập nhật dở.
4. Đảm bảo vùng cũ không bị tái sử dụng khi reader còn giữ tham chiếu.

Lỗi vòng đời và công bố dữ liệu có thể xảy ra dù mỗi partition ghi vùng không chồng.

## 17. Benchmark: khi nào thêm worker thật sự có ích?

### 17.1. Chọn baseline công bằng

So sánh:

1. **Một luồng scalar** xử lý cùng dữ liệu.
2. **Một luồng theo chunk** để tách lợi ích của phân vùng và khả năng tái sử dụng dữ liệu.
3. **Nhiều worker theo chunk** để đo riêng lợi ích song song.
4. **Nhiều worker với layout tối ưu**, nếu muốn đánh giá SoA/SIMD.

Chỉ so phiên bản cũ gồm đối tượng rời rạc với phiên bản mới đồng thời dùng SoA, SIMD, chunk và 16 worker sẽ khó biết lợi ích đến từ đâu.

### 17.2. Các chỉ số hữu ích

| Chỉ số | Ý nghĩa |
|---|---|
| Thời gian đầu-cuối | Quyết định tác động thực đến người dùng |
| Throughput phần tử/giây | Tốc độ xử lý toàn tập |
| Speedup = T1/TP | Tăng tốc so với baseline có cùng công việc |
| Hiệu suất TP = Speedup/P | Mức sử dụng worker lý tưởng hóa |
| p95/p99 latency | Độ trễ đuôi và các nhóm bị chậm |
| Cache miss / bandwidth | Phát hiện giới hạn do truy cập bộ nhớ |
| Lock contention | Các worker chờ chung một vùng khóa |
| Số task, queue age | Overhead và mất cân bằng lịch |
| Bộ nhớ đỉnh / GC | Chi phí buffer, object và cấp phát |
| Skew theo partition | Phát hiện nhóm nóng và straggler |

Đối với Java, dùng benchmark harness phù hợp như **JMH** cho microbenchmark JVM, kèm warmup, nhiều lần chạy và kết quả được sử dụng thật để tránh dead-code elimination. Kết quả kernel cần được đặt cạnh chi phí **tạo pool, chuẩn bị layout, gom kết quả và công bố dữ liệu** nếu những bước đó xuất hiện trong ứng dụng.

### 17.3. Thử nhiều quy mô dữ liệu

Một tập nhỏ nằm trong cache có thể không đủ công việc để bù overhead thread pool. Tập lớn vượt cache có thể bão hòa RAM sớm. Vì vậy nên đo:

- Tập nhỏ.
- Tập trung bình.
- Tập lớn gần hoặc vượt các tầng cache.
- Tập có dữ liệu lệch tải hoặc nhiều khóa nóng.

Các mốc “nhỏ/lớn” phải dựa trên máy và workload mục tiêu, không dùng một số tuyệt đối cho mọi hệ thống.

### 17.4. Thử số worker có kiểm soát

Ví dụ ghi bảng:

| Worker | Thời gian đo | Throughput | Bộ nhớ đỉnh | Ghi chú |
|---:|---:|---:|---:|---|
| 1 | đo thực tế | đo thực tế | đo thực tế | Baseline |
| 2 | đo thực tế | đo thực tế | đo thực tế | Kiểm tra scale |
| 4 | đo thực tế | đo thực tế | đo thực tế | Kiểm tra bandwidth |
| 8 | đo thực tế | đo thực tế | đo thực tế | Kiểm tra contention |

Không điền số đo giả như thể là kết quả benchmark. Nếu throughput ngừng tăng khi worker tăng, xem lại băng thông, lock, thời gian hợp nhất, số partition đang hoạt động và giới hạn hệ thống đích.

## 18. Bảng quyết định: phân vùng hay tăng số luồng?

| Tình huống | Điều nên làm trước | Vì sao |
|---|---|---|
| Một mảng số lớn, mỗi phần tử độc lập | Chia khoảng ghi, đo theo chunk | Giảm overlap, thuận lợi locality |
| Rất nhiều cập nhật trên cùng tài khoản | Xác định per-key order/owner | Thêm thread không bỏ được phụ thuộc |
| Nhiều tài khoản độc lập | Route theo account key rồi chọn worker | Song song giữa khóa mà giữ thứ tự trong khóa |
| Quét dữ liệu nhưng CPU chờ RAM | Xem layout và byte đọc/ghi | Nhiều worker có thể bão hòa bandwidth sớm |
| Mọi worker đợi một mutex | Phân lại quyền sở hữu hoặc dùng local aggregation | Tránh cập nhật điểm nóng chia sẻ |
| Mỗi task chỉ xử lý một số nhỏ | Tăng kích thước chunk/batch | Giảm setup/scheduling overhead |
| Một partition quá nóng | Tìm khóa nhỏ hơn hoặc giảm chi phí một khóa | Thêm worker không giúp nếu vẫn một owner |
| Thuật toán cần dữ liệu hàng xóm | Snapshot old + halo + output partition | Tránh đọc dữ liệu bị thay đổi giữa pha |
| Một phép reduce toàn tập | Local reduce rồi merge | Tránh lock trên từng phần tử |
| Nhiều API I/O | Giới hạn concurrency và backpressure | Tránh quá tải nguồn/đích |
| Thao tác liên shard nguyên tử | Transaction/điều phối theo hợp đồng | Partition không tạo atomicity |
| ECS nhiều component | Chia theo archetype/chunk và system dependencies | Tăng locality, giữ quyền ghi |

## 19. Những nhầm lẫn thường gặp

### 19.1. “Mỗi thread nhận một list là đã phân vùng tốt”

Không chắc. Hai list có thể chứa tham chiếu tới cùng đối tượng hoặc cùng trạng thái con; vùng ghi vẫn chồng lấn. Cần kiểm tra **quyền sở hữu thực**, không chỉ số lượng danh sách.

### 19.2. “Nhiều thread sẽ tự sử dụng hết CPU”

Không nếu bị khóa chung, I/O, thiếu task độc lập hoặc chờ RAM. Nhiều thread còn có thể gây oversubscription, context switching và contention.

### 19.3. “Dữ liệu ở hai partition chắc chắn độc lập”

Không nếu phép tính cần hàng xóm, giao dịch liên thực thể, trạng thái tổng hợp hoặc một chỉ mục dùng chung. Phải khai báo phụ thuộc và điểm đồng bộ.

### 19.4. “Không có data race nghĩa là không có vấn đề hiệu năng”

False sharing và tranh chấp băng thông có thể làm chậm ngay cả khi mỗi luồng sửa biến riêng. Tính đúng đắn và hiệu năng là hai điều kiện khác nhau.

### 19.5. “Phân vùng theo key đã bảo đảm thứ tự”

Chưa đủ. Nhiều worker trên cùng key vẫn có thể hoàn thành ngược thứ tự. Cần queue/owner có thứ tự, sequence/version và quy tắc retry.

### 19.6. “Chia đúng số lõi là tối ưu”

Không luôn đúng. Có thể cần nhiều task hơn worker để cân bằng tải, nhưng số task quá lớn gây overhead; I/O-bound còn có nhu cầu concurrency khác CPU-bound.

### 19.7. “Một mutex quanh mọi cập nhật giúp chương trình vừa đúng vừa nhanh”

Khóa có thể giúp tránh race nhưng tạo điểm tuần tự. Nếu có thể phân vùng dữ liệu và mỗi worker sở hữu phần riêng, có thể giảm số khóa cần dùng.

### 19.8. “Double buffering luôn miễn phí”

Nó cần thêm vùng nhớ và lượng byte ghi. Đổi lại, người đọc có thể nhận một phiên bản hoàn chỉnh. Phải cân nhắc theo yêu cầu snapshot, cache và RAM.

### 19.9. “SoA hoặc SIMD tự động giải quyết đồng thời”

SoA là layout; SIMD là cách thực thi phép toán; không cái nào tự tạo quyền sở hữu hoặc giải quyết thứ tự và transaction.

### 19.10. “Phép đo kernel đủ để quyết định”

Nếu còn chi phí chuyển layout, xây partition, tạo task, merge hoặc retry, cần đo **toàn pipeline** để biết thay đổi có lợi hay không.

## 20. Quy trình thiết kế thực tế

Một quy trình cho nhóm phát triển:

1. **Mô tả bất biến:** ID, thứ tự, trạng thái thiếu, giá trị hợp lệ và điều kiện nguyên tử.
2. **Xác định đơn vị phụ thuộc:** phần tử, khóa nghiệp vụ, nhóm thực thể, tile hay toàn tập.
3. **Chọn partition:** range, hash, time, shard hoặc ECS component sao cho giữ được bất biến.
4. **Chỉ rõ quyền ghi:** ai sở hữu phần tử/chunk nào trong một pha?
5. **Chỉ rõ dữ liệu được đọc chung:** immutable, snapshot hay cần halo?
6. **Chọn task granularity:** số phần tử, tổng byte, chi phí tính và giới hạn thời gian.
7. **Chọn worker pool:** số worker, queue, scheduler và affinity chỉ khi có căn cứ.
8. **Xác định điểm đồng bộ:** barrier, local reduction, publish version hoặc transaction.
9. **Thiết kế lỗi:** partial success, retry, idempotency, cancellation và checkpoint.
10. **Giới hạn tải:** backpressure, quota, fairness cho các partition nóng.
11. **Kiểm thử:** correctness theo scalar baseline, lịch chạy bất thường và dữ liệu biên.
12. **Benchmark:** từ 1 đến nhiều worker, nhiều kích thước tập, đo cả đầu-cuối.

Nếu kết quả không tăng tốc, quay lại profiler. Có thể nguyên nhân là băng thông, lock contention, setup, allocation, workload lệch hoặc thuật toán không đủ độc lập. **Không tăng thêm thread chỉ vì chỉ số worker đang thấp.**

## 21. Bài tập vận dụng

### Bài 1. Phân biệt partition và thread

Một tập 1.200.000 phần tử được chia thành 12 chunk, mỗi chunk 100.000 phần tử. Hệ thống chỉ có 4 worker.

**Câu hỏi:** Có phải số partition bằng số thread không? Một worker có thể xử lý bao nhiêu chunk?

**Đáp án:** Không. Có 12 chunk và 4 worker; mỗi worker có thể xử lý nhiều chunk theo thời gian. Nếu công việc đều và lịch cân bằng lý tưởng, trung bình khoảng 3 chunk/worker.

### Bài 2. Kiểm tra hai vùng ghi có chồng không

Worker A ghi [0,500), worker B ghi [500,1000). Hai vùng có chồng không? Nếu B đổi thành [499,1000), điều gì xảy ra?

**Đáp án:** Hai khoảng đầu không chồng vì end exclusive. Nếu B bắt đầu 499, cả A và B đều có thể ghi phần tử 499; cần sửa ranh giới hoặc phối hợp ghi.

### Bài 3. Tính ngưỡng Amdahl

Một chương trình có 25% thời gian bắt buộc tuần tự, phần còn lại song song lý tưởng. Với 6 worker, speedup trần theo Amdahl là bao nhiêu?

**Đáp án:** \(S(6)=1/(0{,}25+0{,}75/6)=1/0{,}375\approx 2{,}67\). Đây là trần mô hình, chưa tính overhead.

### Bài 4. Chọn range hay key

Một phép cập nhật vị trí từng entity không phụ thuộc entity khác. Một phép cập nhật số dư tài khoản phụ thuộc chuỗi giao dịch theo account ID.

**Câu hỏi:** Chọn partition khởi đầu cho mỗi trường hợp và giải thích?

**Gợi ý:** Range/chunk cho vị trí; per-account key cho giao dịch. Không được đảo thứ tự trong cùng tài khoản.

### Bài 5. Phân biệt owner và reader

Mỗi worker ghi vùng position riêng nhưng RenderSystem đồng thời quét tất cả position. Hệ thống có chắc cung cấp snapshot hoàn chỉnh không?

**Gợi ý:** Không. Ghi không chồng giữa writer không loại bỏ reader thấy dữ liệu nửa cũ nửa mới. Dùng barrier, double buffering, snapshot hoặc đồng bộ phù hợp.

### Bài 6. Chọn thuật toán hàng xóm

Giá trị mới của ô i là trung bình old[i−1], old[i], old[i+1]. Hệ thống có 4 partition.

**Câu hỏi:** Tại sao worker phải đọc qua biên và có thể tránh race bằng cách nào?

**Gợi ý:** Dùng old chỉ đọc với vùng halo, mỗi worker ghi một khoảng next riêng và công bố next khi tất cả hoàn thành.

### Bài 7. Hot partition

Tenant A phát 80% sự kiện; mỗi tenant được một worker xử lý tuần tự. Vì sao thêm 8 worker có thể không giảm lag của A?

**Gợi ý:** Phần lớn công việc vẫn bị giới hạn bởi một owner. Chia theo entity con nếu các entity độc lập, hoặc tối ưu công việc tuần tự.

### Bài 8. False sharing

Hai luồng cập nhật hai biến đếm riêng nhưng chúng nằm cùng một cache line. Điều gì có thể làm chậm dù không có data race?

**Gợi ý:** Cache coherence phải chuyển line giữa các lõi. Có thể thử bộ đếm cục bộ và merge; chỉ padding khi có đo đạc.

### Bài 9. Reduction

Một nghìn worker cùng cập nhật sharedTotal sau mỗi phần tử; lock contention rất cao.

**Câu hỏi:** Hãy thiết kế lại cách tính tổng?

**Gợi ý:** Local total theo task/partition rồi hợp nhất sau khi hoàn thành; kiểm tra tràn số và sai số dấu phẩy động.

### Bài 10. Backpressure

Producer phát 20.000 sự kiện/giây, consumer chỉ xử lý 8.000 sự kiện/giây. Nếu tốc độ không đổi, backlog tăng bao nhiêu trong 30 giây?

**Đáp án:** Chênh 12.000 sự kiện/giây, trong 30 giây tăng **360.000 sự kiện**. Cần queue giới hạn và điều tiết hoặc mở rộng năng lực thực sự có ích.

### Bài 11. Số luồng và băng thông

Một kernel mảng lớn tăng từ 1 lên 4 worker được lợi rõ, từ 4 lên 16 worker gần như không cải thiện. Profiler cho thấy RAM bandwidth gần bão hòa.

**Câu hỏi:** Vì sao thêm worker không giúp nhiều và nên thử thay đổi gì?

**Gợi ý:** Băng thông là nút thắt. Giảm byte không cần đọc/ghi, tái sử dụng cache, SoA/hot-cold separation hoặc đổi thuật toán.

### Bài 12. Đổi số partition

Một hệ thống dùng hash(account_id) modulo 8, sau đó đổi sang modulo 12 khi vẫn còn batch cũ trong hàng đợi.

**Câu hỏi:** Rủi ro đối với thứ tự và ownership?

**Gợi ý:** Cùng account có thể nằm ở partition cũ và mới, hai worker cùng cập nhật. Cần routing version, checkpoint và bàn giao quyền sở hữu có kiểm soát.

### Bài 13. Bắt lỗi trong bài toán cộng điểm

Hai worker cùng cộng điểm thưởng cho một học viên bằng lệnh dạng score = score + 10. Kết quả đôi khi chỉ tăng 10 thay vì 20.

**Câu hỏi:** Lỗi gì và có những cách khắc phục nào?

**Gợi ý:** Lost update do read-modify-write không đồng bộ. Có thể dùng một owner theo student ID, atomic update hoặc transaction; chọn theo hợp đồng và đo contention.

### Bài 14. Lập benchmark công bằng

Nhóm tuyên bố phiên bản 8 worker nhanh gấp 3 lần, nhưng chỉ đo vòng tính toán mà không tính tạo pool, chuyển AoS → SoA và merge kết quả.

**Câu hỏi:** Cần bổ sung những phép đo nào trước khi triển khai?

**Gợi ý:** Thời gian đầu-cuối, số task, memory allocation, chi phí pool/layout/merge, p99, cache miss, bandwidth; so đúng dữ liệu và kiểm tra kết quả với baseline.

## Tổng kết

**Phân vùng dữ liệu** là quyết định về **ranh giới dữ liệu, quyền sở hữu và phụ thuộc**, còn **tăng số luồng** là quyết định về **số tài nguyên thực thi**. Chỉ tăng thread không tự loại bỏ data race, khóa chung, false sharing, dữ liệu rời rạc hoặc giới hạn băng thông. Ngược lại, phân vùng có chủ đích giúp một worker xử lý vùng dữ liệu riêng, giữ thứ tự theo khóa và dùng locality, chunk hoặc ECS hiệu quả hơn.

Trong **DATA_ORIENTED_PROGRAMMING**, hãy thiết kế từ hợp đồng: phần nào được đọc chung, phần nào chỉ một tác nhân được sửa, phụ thuộc nào cần rào chắn và khi nào trạng thái mới được công bố. Sau đó chọn số task, số worker, layout AoS/SoA, khả năng SIMD và backpressure theo phép đo trên tải thật. **Đúng dữ liệu và quyền sở hữu trước; tăng concurrency chỉ khi công việc thực sự song song được và tài nguyên còn khả năng đáp ứng.**
