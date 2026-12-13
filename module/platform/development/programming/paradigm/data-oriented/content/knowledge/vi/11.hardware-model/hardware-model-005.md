# Nạp trước dữ liệu và mẫu truy cập có thể dự đoán

Trong **Data-Oriented Programming (DOP)**, cùng một phép tính có thể chạy nhanh hoặc chậm đáng kể tùy **thứ tự dữ liệu được đọc từ bộ nhớ**. Một vòng lặp duyệt lần lượt các phần tử trong mảng có thể thuận lợi cho hệ thống cache và cơ chế **nạp trước dữ liệu** (*prefetching*), còn vòng lặp lần theo các tham chiếu rải rác trên heap thường khó đoán địa chỉ cần đọc tiếp theo. Sự khác biệt này quan trọng khi tập dữ liệu lớn hơn những vùng cache gần CPU.

Chủ đề thuộc chương **Mô hình phần cứng** của module `DATA_ORIENTED_PROGRAMMING`. Tư duy lấy dữ liệu làm trung tâm đòi hỏi hai việc đi cùng nhau: **biểu diễn hợp đồng và phép biến đổi rõ ràng, ít trạng thái chia sẻ**; đồng thời hiểu **bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD** để cân nhắc hiệu năng trong phần chương trình thực sự có tải lớn. Không vì nạp trước dữ liệu mà đánh đổi tính đúng đắn, độ chính xác hoặc quyền sở hữu dữ liệu.

Sau bài học, bạn có thể:

1. Giải thích prefetch khác việc CPU đọc theo yêu cầu và khác thao tác nạp toàn bộ dữ liệu vào RAM.
2. Nhận diện các mẫu truy cập tuần tự, theo bước nhảy cố định, theo khối, gián tiếp và lần theo con trỏ.
3. Phân tích sự liên quan giữa cache line, độ trễ bộ nhớ, băng thông, TLB và số truy cập độc lập đang chờ.
4. Viết vòng lặp Java trên mảng nguyên thủy, so sánh thứ tự duyệt và giữ nguyên hợp đồng nghiệp vụ.
5. Biết khi nào SoA, ECS, batch hoặc SIMD giúp mẫu truy cập dễ dự đoán hơn, và cách đo để xác nhận.

## 1. CPU thường không đợi đến lúc cần mới tìm toàn bộ dữ liệu

Một CPU hiện đại có nhiều lớp bộ nhớ với độ trễ và dung lượng khác nhau. Mô hình trực giác:

```mermaid
flowchart LR
    Core["Nhân CPU / lệnh load"] --> L1["Cache L1"]
    L1 --> L2["Cache L2"]
    L2 --> LLC["Cache cấp cuối / LLC"]
    LLC --> RAM["Bộ nhớ chính / DRAM"]
    PF["Bộ nạp trước phần cứng"] -. "Dự đoán địa chỉ sẽ cần" .-> L2
```

Đây là **sơ đồ khái niệm**, không mô tả chính xác mọi đường đi hay vị trí đích của một yêu cầu prefetch trên từng kiến trúc. Các bộ xử lý khác nhau có thể đưa dữ liệu vào các cấp cache khác nhau, có nhiều bộ prefetcher hoạt động song song và có cơ chế tối ưu riêng.

Khi lệnh chương trình yêu cầu đọc một địa chỉ, CPU tìm dữ liệu trong các cấp cache. Nếu không có ở cấp gần, cần lấy từ cấp xa hơn; nếu phải xuống DRAM, độ trễ thường lớn hơn đáng kể. Cơ chế nạp trước cố gắng **đưa cache line của địa chỉ có khả năng được sử dụng trong tương lai đến gần CPU trước khi lệnh đọc thực sự cần nó**.

Nói cách khác:

- **Demand load**: chương trình thực sự yêu cầu một giá trị; tải dữ liệu để phục vụ lệnh đó.
- **Hardware prefetch**: phần cứng quan sát chuỗi truy cập và phỏng đoán dòng cache tiếp theo, phát yêu cầu đọc sớm.
- **Software prefetch**: mã hoặc compiler phát một lời gợi ý nạp trước tại địa chỉ dự kiến; có thể được hỗ trợ hoặc bỏ qua tùy nền tảng.

Prefetch là **kỹ thuật tối ưu dự đoán**, không phải cơ chế bảo đảm dữ liệu đã có sẵn, không bảo đảm đọc luôn trúng cache và **không thay đổi ngữ nghĩa** của phép tính. Prefetch sai có thể chiếm băng thông và đẩy dữ liệu hữu ích khỏi cache.

### 1.1. Cache line quan trọng hơn một phần tử đơn lẻ

Các cache thường chuyển dữ liệu theo **cache line**, chứ không phải mỗi lệnh đọc `int` chỉ chuyển đúng bốn byte. Kích thước 64 byte là phổ biến trên nhiều CPU hiện nay, nhưng **không phải hằng số của mọi nền tảng**.

Ví dụ với cache line 64 byte và mảng `int[]` (mỗi phần tử 4 byte):

```text
Một đoạn cache line 64 byte
+---------------------------------------------------------------+
| int 0 | int 1 | int 2 | ... | int 13 | int 14 | int 15       |
+---------------------------------------------------------------+
  4 B     4 B     4 B          4 B       4 B       4 B

Các phần tử cùng dòng có thể được tận dụng nếu chương trình đọc liên tiếp.
```

Nếu vòng lặp đọc `data[0]` rồi `data[1]` và tiếp tục, nhiều giá trị kế tiếp có thể đã nằm trong line vừa tải. Nếu chỉ đọc `data[0]` rồi nhảy đến `data[16]`, mỗi truy cập có thể nằm trên một line khác (trong tình huống căn chỉnh phù hợp), khiến phần lớn các byte được chuyển không được tận dụng ngay.

Đây là **tính cục bộ không gian** (*spatial locality*). Ngoài ra còn **tính cục bộ thời gian** (*temporal locality*): đọc lại cùng dữ liệu khi nó vẫn còn trong cache.

### 1.2. Độ trễ và băng thông là hai vấn đề khác nhau

- **Latency**: thời gian để một yêu cầu nhớ riêng lẻ có dữ liệu phục vụ.
- **Bandwidth**: lượng dữ liệu có thể chuyển trong mỗi đơn vị thời gian khi có đủ yêu cầu.
- **Throughput của thuật toán**: lượng công việc hoàn thành mỗi giây, còn bị giới hạn bởi phép tính, nhánh, bộ nhớ và nhiều yếu tố khác.

Prefetch có thể **che giấu một phần độ trễ** nhờ bắt đầu tải sớm. Nó không tạo ra băng thông DRAM vô hạn. Khi vòng lặp đã sử dụng gần hết băng thông bộ nhớ, nạp trước nhiều hơn có thể không giúp và đôi khi gây cạnh tranh.

## 2. Khi nào phần cứng dự đoán được địa chỉ tiếp theo?

Bộ nạp trước phần cứng có thể nhận ra một số dạng truy cập lặp lại, chẳng hạn địa chỉ tăng đều qua các phần tử liên tục. Khả năng cụ thể **phụ thuộc vi kiến trúc CPU, trạng thái cache, vùng nhớ và chuỗi lệnh**: không có quy tắc rằng mọi CPU sẽ nhận ra mọi stride hay mọi stream.

### 2.1. Duyệt tuần tự (*sequential streaming*)

```java
long sum = 0L;
for (int i = 0; i < values.length; i++) {
    sum += values[i];
}
```

Nếu `values` là `int[]`, các phần tử nằm liên tiếp theo chỉ số. Lệnh đọc đi theo một mẫu dễ nhận ra:

```text
Chỉ số:   0  1  2  3  4  5  6  7  ...
Truy cập: ↑  ↑  ↑  ↑  ↑  ↑  ↑  ↑
Hướng:    ---------------------->
```

Mẫu này thuận lợi cho việc tận dụng từng cache line và có thể giúp phần cứng phát hiện stream. Tuy nhiên, với mảng quá nhỏ đã nằm trong L1, prefetch không mang lại lợi ích đáng kể; với mảng rất lớn, tốc độ có thể bị giới hạn bởi băng thông.

### 2.2. Bước nhảy cố định (*fixed stride*)

```java
long sampleSum = 0L;
for (int i = 0; i < values.length; i += 16) {
    sampleSum += values[i];
}
```

Đây là mẫu stride bằng 16 phần tử, tức khoảng **64 byte giữa những phần tử được chọn** của `int[]`. Một số prefetcher có thể nhận diện stride, nhưng nếu mỗi line chỉ dùng một `int`, **hiệu quả sử dụng dữ liệu truyền vào cache thấp**. Mẫu có thể dự đoán **không đồng nghĩa** mẫu đó tối ưu về băng thông.

Hai vòng lặp ở mục 2.1 và 2.2 **không làm cùng một phép tính** vì vòng stride bỏ qua phần tử. Chúng chỉ dùng để minh họa địa chỉ được đọc. Khi benchmark hai cách bố trí cho **cùng nghiệp vụ**, phải bảo đảm số lượng và nội dung phần tử xử lý tương đương.

### 2.3. Truy cập theo khối (*blocked/tiled*)

Nếu một phép tính tái sử dụng cùng đoạn nhỏ nhiều lần, có thể chia dữ liệu thành **khối vừa với working set**. Ví dụ nhân ma trận, tích chập hoặc duyệt vùng ảnh thường được tối ưu bằng tiling: nạp một khối, xử lý nhiều phép tính trên khối đó rồi chuyển tiếp.

Tiling cải thiện **tái sử dụng cache** và đôi khi làm chuỗi đọc dễ dự đoán hơn. Nhưng kích thước khối còn phụ thuộc số mảng tham gia, kích thước cache, xung đột cache set, layout, số luồng và phép tính. Không nên lấy một con số “block size tối ưu” từ máy khác rồi coi là quy tắc phổ quát.

### 2.4. Truy cập gián tiếp (*indexed/gather*)

```java
long sum = 0L;
for (int i = 0; i < indices.length; i++) {
    sum += values[indices[i]];
}
```

Các `indices[i]` có thể là `0, 1, 2, 3` hoặc một hoán vị gần ngẫu nhiên như `8, 1002, 5, 4096`. Trong trường hợp thứ hai, địa chỉ của lần đọc `values[...]` chỉ được biết sau khi tải phần tử chỉ số. Nếu chỉ số nhảy giữa nhiều vùng xa, dữ liệu hữu ích trên mỗi cache line giảm và phần cứng có thể khó nạp trước chính xác.

**Không phải cứ có mảng chỉ số là chậm:** nếu `indices` tương ứng với chuỗi gần tuần tự, dữ liệu đủ nhỏ nằm trong cache hoặc nhiều yêu cầu đọc có thể cùng hoạt động, hiệu năng có thể vẫn tốt.

### 2.5. Lần theo con trỏ (*pointer chasing*)

```java
final class Node {
    int value;
    Node next;
}

long sum(Node head) {
    long total = 0L;
    for (Node p = head; p != null; p = p.next) {
        total += p.value;
    }
    return total;
}
```

Ở mỗi bước, CPU thường phải đọc `p.next` để biết **địa chỉ node tiếp theo**. Đó là một **chuỗi phụ thuộc dữ liệu**; phần cứng khó dự đoán chính xác đích tiếp theo nếu các node phân bố không có quy luật. Một CPU có khả năng thực thi ngoài thứ tự (*out-of-order*) vẫn bị giới hạn khi lần tải thứ hai phụ thuộc vào kết quả của lần tải thứ nhất.

Trong Java, `LinkedList` là ví dụ điển hình của cấu trúc có các node liên kết; việc duyệt bằng iterator không làm các node tự biến thành một mảng nguyên thủy liên tục. Nhưng nếu danh sách nhỏ và đã nằm trong cache, chênh lệch thực tế có thể không đáng kể.

## 3. Có thể dự đoán, có thể tải sớm, hay có thể chạy song song?

Ba khả năng này gần nhau nhưng **không đồng nhất**:

| Khả năng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Dự đoán địa chỉ** | CPU biết hoặc suy đoán được địa chỉ đọc tiếp theo không? | `a[i], a[i+1]` thuận lợi hơn `nodes[nodes[i].next]`. |
| **Nạp trước đủ sớm** | Có đủ khoảng thời gian từ lúc bắt đầu tải đến lúc thật sự dùng không? | Stream dài thường tạo thêm cơ hội; stream ngắn có thể kết thúc trước khi prefetch phát huy. |
| **Tác vụ nhớ độc lập** | Có thể phát nhiều yêu cầu đọc đồng thời mà không phải chờ nhau không? | Đọc hai mảng `a[i]` và `b[i]` có thể độc lập; lần theo `next` lại phụ thuộc. |

CPU có thể sử dụng **memory-level parallelism (MLP)** để giữ nhiều truy cập nhớ chưa hoàn thành cùng lúc. Một vòng lặp có nhiều phép đọc độc lập đôi khi che giấu độ trễ tốt hơn một chuỗi con trỏ phụ thuộc, ngay cả khi không có hardware prefetch hoàn hảo.

Ngược lại, phát quá nhiều yêu cầu nạp trước cũng có giới hạn: tài nguyên theo dõi yêu cầu nhớ, hàng đợi, cache và băng thông hữu hạn. Prefetch không loại bỏ các giới hạn ấy.

### Phân biệt với dự đoán nhánh

*Branch prediction* dự đoán hướng của lệnh rẽ nhánh (`if`, vòng lặp). *Data prefetching* dự đoán **địa chỉ dữ liệu sẽ được tải**. Một vòng lặp có nhánh dễ dự đoán vẫn có thể truy cập dữ liệu ngẫu nhiên; một vòng lặp không có nhánh vẫn có thể phải lần theo con trỏ rải rác. Khi đo hiệu năng cần nhận diện đúng nút thắt, tránh đồng nhất “branchless” với “cache-friendly”.

## 4. Cấu trúc dữ liệu quyết định tính dễ dự đoán của mẫu đọc

### 4.1. Mảng nguyên thủy khác mảng tham chiếu

```java
int[] quantities = {2, 4, 1, 5};
Integer[] boxed = {2, 4, 1, 5};
```

Với `int[]`, từng `int` được lưu trực tiếp bên trong mảng. Với `Integer[]`, các ô trong mảng chứa tham chiếu tới object `Integer`; giá trị phải được đọc qua tham chiếu và có thể cần unboxing. Bố trí này làm phát sinh nguy cơ **pointer chasing hoặc truy cập heap phân tán**, dù trình tối ưu JVM đôi khi có thể loại bỏ những chi phí không quan sát được.

Sự khác biệt quan trọng trong Java: `record Particle(float x, float y)` đặt trong `Particle[]` **không trở thành một mảng struct inline kiểu C theo mặc định**. Mảng Java này chứa tham chiếu đến các object `Particle`. Khi cần giá trị số thực sự nằm liên tục, `float[]` hoặc `double[]` là biểu diễn dễ kiểm soát hơn.

### 4.2. Array of Structures (AoS) và Structure of Arrays (SoA)

Giả sử hệ thống mô phỏng có vị trí `x`, `y` và vận tốc `vx`, `vy` của mỗi thực thể.

**AoS ở mức logic**:

```java
record Particle(float x, float y, float vx, float vy) {}
Particle[] particles = new Particle[10_000];
// Mỗi phần tử Particle[] là một tham chiếu trong Java thông thường.
```

**SoA bằng mảng nguyên thủy**:

```java
float[] x  = new float[10_000];
float[] y  = new float[10_000];
float[] vx = new float[10_000];
float[] vy = new float[10_000];

for (int i = 0; i < x.length; i++) {
    x[i] += vx[i] * 0.016f;
    y[i] += vy[i] * 0.016f;
}
```

Nếu chỉ cần cập nhật tọa độ, phiên bản SoA duyệt các stream mảng liên tiếp với địa chỉ được tính đơn giản từ chỉ số `i`. Điều này **có thể** thuận lợi cho cache, prefetch và vectorization. Nhưng không phải SoA luôn thắng: khi mỗi thao tác cần mọi thuộc tính của một thực thể, một cách tổ chức gọn theo thực thể có thể tận dụng locality tốt hơn. Cần đo cả chi phí chuyển đổi và kiểm soát đồng bộ chỉ số giữa các cột.

### 4.3. ECS: nhóm dữ liệu cần xử lý

Trong **Entity Component System (ECS)**, một system có thể chỉ đọc `Position` và `Velocity`. Khi các component cần dùng được lưu theo những nhóm dày đặc (*dense chunks/archetype tables*), system có thể duyệt các nhóm tương đối tuần tự thay vì tìm từng entity qua nhiều cấu trúc rời rạc.

Tuy nhiên, **ECS không tự động bảo đảm cache hit hoặc hardware prefetch**. Cấu trúc cụ thể của engine, số component, thay đổi cấu trúc giữa các frame, độ dày chunk và cách truy cập quan hệ giữa entity đều ảnh hưởng. Một system thường xuyên tra cứu component của entity khác bằng ID ngẫu nhiên vẫn có thể gặp những lần đọc khó dự đoán.

### 4.4. Xử lý theo lô để giảm chuyển qua lại giữa các vùng nhớ

Thay vì đọc một bản ghi từ database, tính một ít, rồi lại truy vấn bản ghi liên quan, có thể:

1. Chọn những trường thực sự cần và giải mã chúng tại ranh giới I/O.
2. Gom một nhóm bản ghi có cùng phép biến đổi.
3. Chuẩn hóa và ghép quan hệ theo chỉ mục hoặc join trước khi vào vòng tính toán nóng.
4. Lưu các cột số quan trọng trong mảng hoặc buffer có chủ sở hữu rõ.
5. Duyệt lần lượt từng khối và chỉ xuất kết quả sau khi dữ liệu của khối hợp lệ.

Cách này có thể giảm lượt đi lại I/O, giảm pointer chasing và tăng tính cục bộ. Nhưng nếu để gom batch quá lớn phải giữ toàn bộ kết quả trong RAM, có thể phát sinh áp lực GC, **backpressure**, độ trễ và mất khả năng xử lý dữ liệu đến muộn. Cần đặt giới hạn bộ nhớ và độ trễ công bố kết quả.

## 5. Trật tự duyệt cũng quan trọng khi dữ liệu không đổi

Ta không nhất thiết phải đổi biểu diễn mới tận dụng được truy cập tuần tự. Hãy xét mảng một chiều được dùng làm ma trận hai chiều theo quy ước **row-major**:

```java
int rows = 512;
int columns = 256;
int[] matrix = new int[Math.multiplyExact(rows, columns)];
// Giả sử các giá trị đã được khởi tạo theo hợp đồng.

long sumByRows = 0L;
for (int row = 0; row < rows; row++) {
    for (int col = 0; col < columns; col++) {
        sumByRows += matrix[row * columns + col];
    }
}

long sumByColumns = 0L;
for (int col = 0; col < columns; col++) {
    for (int row = 0; row < rows; row++) {
        sumByColumns += matrix[row * columns + col];
    }
}

System.out.println(sumByRows == sumByColumns); // true.
```

Hai vòng lặp đọc **chính xác cùng tập phần tử** và tính tổng bằng `long`, nhưng theo hai trật tự:

- **Theo hàng:** `matrix[0]`, `matrix[1]`, `matrix[2]`,... rồi sang hàng tiếp; truy cập gần liên tiếp.
- **Theo cột:** `matrix[0]`, `matrix[columns]`, `matrix[2 * columns]`,...; nhảy một hàng sau mỗi lần đọc.

Với `columns = 256`, stride theo cột ở đây khoảng **1.024 byte giữa hai `int` liên tiếp được chọn**. Nó có thể tận dụng line kém hơn trong một số cấu hình làm việc. Đổi thứ tự vòng lặp thường là một tối ưu đơn giản **nếu các phép toán độc lập hoặc tính toán vẫn đúng khi đổi thứ tự**.

**Cẩn thận với phép toán không giao hoán:** không được tùy tiện đổi thứ tự cập nhật nếu có phụ thuộc đọc–ghi, phép tính số thực cần thứ tự cộng xác định hoặc thao tác có side effect. Với tổng số nguyên có kiểm soát tràn, trật tự duyệt thay đổi không làm đổi giá trị toán học; với số thực dấu phẩy động, thứ tự cộng có thể tạo kết quả hơi khác vì sai số làm tròn.

Java `int[][]` là **mảng các mảng**; từng hàng là một object mảng độc lập, không có cam kết toàn bộ ma trận nằm trong một vùng liên tục như `int[]` phẳng. Nếu chọn biểu diễn hai chiều, phải phân biệt layout và chi phí tham chiếu.

## 6. Ví dụ Java 17 hoàn chỉnh: cùng dữ liệu, hai thứ tự truy cập

Ta mô phỏng một batch gồm `quantity` và `unitPriceVnd` cho các dòng đơn hàng. Mục tiêu là tính tổng tiền bằng VND. Lõi xử lý không lấy dữ liệu mới từ cache hoặc database, không sửa input và có thể duyệt theo một thứ tự bất kỳ **miễn đó là một hoán vị hợp lệ của tất cả dòng**.

Yêu cầu hợp đồng:

1. `quantity` là số nguyên không âm; `unitPriceVnd` là số nguyên không âm, đều dùng đơn vị có nghĩa đã định nghĩa.
2. Hai cột có cùng độ dài; chỉ số `i` ở hai cột là **cùng một dòng nghiệp vụ**.
3. Danh sách thứ tự duyệt có đúng mỗi chỉ số từ `0` đến `N-1` **một lần**, không bỏ hoặc lặp dòng.
4. Tính tiền bằng phép nhân và cộng có kiểm soát tràn, không tự chuyển sang số thực.
5. Bước xử lý làm việc trên **snapshot có quyền sở hữu**, không quan sát dữ liệu bị sửa giữa chừng.

Đoạn mã:

```java
import java.util.Arrays;
import java.util.Objects;
import java.util.Random;

public final class PredictableAccessDemo {
    static final class PriceBatch {
        private final int[] quantities;
        private final long[] unitPricesVnd;

        private PriceBatch(int[] quantities, long[] unitPricesVnd) {
            this.quantities = quantities;
            this.unitPricesVnd = unitPricesVnd;
        }

        static PriceBatch snapshot(int[] rawQuantities, long[] rawPrices) {
            Objects.requireNonNull(rawQuantities, "quantities");
            Objects.requireNonNull(rawPrices, "unitPricesVnd");
            if (rawQuantities.length != rawPrices.length) {
                throw new IllegalArgumentException("Hai cột khác độ dài");
            }
            // Sao chép tại ranh giới ownership; caller giữ bản gốc.
            int[] q = rawQuantities.clone();
            long[] p = rawPrices.clone();
            for (int i = 0; i < q.length; i++) {
                if (q[i] < 0 || p[i] < 0) {
                    throw new IllegalArgumentException(
                        "Số lượng hoặc giá âm ở dòng " + i);
                }
            }
            return new PriceBatch(q, p);
        }

        int size() {
            return quantities.length;
        }

        long sumByPermutation(int[] externalOrder) {
            Objects.requireNonNull(externalOrder, "order");
            int[] order = externalOrder.clone();  // Snapshot thứ tự.
            checkPermutation(order, size());      // Bỏ khỏi benchmark lõi.

            long totalVnd = 0L;
            for (int i = 0; i < order.length; i++) {
                int row = order[i];
                long amount = Math.multiplyExact(
                    (long) quantities[row], unitPricesVnd[row]);
                totalVnd = Math.addExact(totalVnd, amount);
            }
            return totalVnd;
        }
    }

    static void checkPermutation(int[] order, int size) {
        if (order.length != size) {
            throw new IllegalArgumentException("Không đủ số dòng");
        }
        boolean[] seen = new boolean[size];
        for (int row : order) {
            if (row < 0 || row >= size || seen[row]) {
                throw new IllegalArgumentException(
                    "Chỉ số ngoài miền hoặc lặp lại: " + row);
            }
            seen[row] = true;
        }
    }

    static int[] sequentialOrder(int n) {
        int[] order = new int[n];
        for (int i = 0; i < n; i++) order[i] = i;
        return order;
    }

    static int[] shuffledOrder(int n, long seed) {
        int[] order = sequentialOrder(n);
        Random random = new Random(seed);
        for (int i = n - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);
            int old = order[i];
            order[i] = order[j];
            order[j] = old;
        }
        return order;
    }

    public static void main(String[] args) {
        int[] quantity = {2, 3, 1, 4};
        long[] price = {5_000L, 12_000L, 7_000L, 3_000L};
        PriceBatch batch = PriceBatch.snapshot(quantity, price);

        int[] sequential = sequentialOrder(batch.size());
        int[] reordered = {2, 0, 3, 1};
        long a = batch.sumByPermutation(sequential);
        long b = batch.sumByPermutation(reordered);
        if (a != 65_000L || b != a) {
            throw new AssertionError("Tổng tiền không đúng");
        }
        System.out.println("Tổng: " + a + " VND"); // 65000 VND.

        quantity[0] = 99; // Sửa nguồn không đổi snapshot.
        if (batch.sumByPermutation(sequential) != 65_000L) {
            throw new AssertionError("Snapshot bị sửa ngoài ý muốn");
        }
    }
}
```

Trong mẫu nhỏ, hai thứ tự đều cho **65.000 VND**. Ở batch rất lớn, nếu `shuffledOrder` được chuẩn bị sẵn bằng một hoán vị giả ngẫu nhiên, truy cập `quantities[row]` và `unitPricesVnd[row]` có thể rải rác trên nhiều cache line hơn thứ tự tuần tự. Đây là **giả thuyết cần đo**, không phải kết luận rằng trường hợp ngẫu nhiên luôn chậm hơn bao nhiêu phần trăm.

**Vì sao dùng cùng hàm `sumByPermutation` cho hai trường hợp?** Vì nó giữ nguyên số phép toán và cách lấy giá trị, chỉ đổi dãy chỉ số. Tuy nhiên, hàm còn **clone và kiểm tra** dãy chỉ số. Khi benchmark mục đích so sánh chi phí truy cập thuần túy, phải đưa việc tạo hoán vị, sao chép và kiểm tra **ra ngoài vùng đo** theo một hợp đồng nội bộ an toàn, và dùng cùng lõi tính toán cho cả hai. Không nên so sánh một vòng lặp có validation với một vòng lặp không validation rồi quy mọi chênh lệch cho prefetch.

Trong code thực tế, một yêu cầu phải xử lý dòng đơn đúng thứ tự có thể **không được phép** đảo ngẫu nhiên. Ví dụ so sánh chỉ có ý nghĩa vì phép tổng với số không âm và kiểm tra tràn cho cùng tập dòng có kết quả như nhau. Với cập nhật trạng thái theo thời gian, thứ tự sự kiện có thể là một phần của hợp đồng.

## 7. Khi nào chủ động nạp trước bằng phần mềm?

Đôi khi chương trình biết địa chỉ sẽ cần trước khi CPU tự suy luận được. Một số ngôn ngữ, trình biên dịch và kiến trúc hỗ trợ **lệnh gợi ý prefetch**. Mô hình:

```text
Vòng lặp ở vị trí i:
    gợi ý nạp trước dữ liệu dự kiến dùng ở i + d
    tính toán trên dữ liệu ở i
```

Khoảng cách `d` phụ thuộc thời gian xử lý mỗi vòng, độ trễ nhớ, kích thước mỗi phần tử và số yêu cầu bộ nhớ có thể đang chờ. Gợi ý quá gần có thể **đến trễ**; quá xa có thể **chiếm cache trước khi cần** hoặc kéo dữ liệu không bao giờ dùng.

Những trường hợp đáng cân nhắc:

- Vòng lặp rất dài trên dữ liệu lớn và profiler cho thấy nhiều cache miss quan trọng.
- Địa chỉ sắp dùng **được biết sớm bằng logic chương trình**, nhưng prefetcher phần cứng khó suy đoán.
- Có đủ công việc độc lập để che giấu thời gian tải.
- Thư viện hoặc nền tảng cung cấp API có ý nghĩa rõ; đã kiểm chứng trên CPU/JDK triển khai.

Những trường hợp thường **không nên** can thiệp:

- Mảng tuần tự mà hardware prefetch đã xử lý tốt.
- Working set nhỏ nằm trong cache.
- Vòng lặp bị giới hạn bởi phép tính, khóa đồng bộ hoặc băng thông đã bão hòa.
- Mã cần tính di động cao nhưng cơ chế prefetch chỉ tồn tại trên một phần cứng.
- Chưa có benchmark, chưa chứng minh được nút thắt do độ trễ truy cập.

**Trong Java 17 thông thường không có một hàm Java SE kiểu `prefetch(array, index)` phổ quát, bảo đảm tạo lệnh prefetch trên mọi JVM.** JIT có thể tự tối ưu vòng lặp. Nếu dùng API chuyên biệt/JNI hoặc thư viện native, phải tính thêm chi phí gọi, độ an toàn bộ nhớ và tính tương thích. Không tự viết lời gọi `prefetch` giả rồi coi nó đã được CPU thực thi.

## 8. Khi dữ liệu quá lớn: TLB, trang bộ nhớ và NUMA

Prefetch không chỉ liên quan cache. Địa chỉ ứng dụng là **địa chỉ ảo**; phần cứng phải dịch sang địa chỉ vật lý thông qua bảng trang, có bộ đệm dịch địa chỉ thường gọi là **TLB** (*Translation Lookaside Buffer*).

Nếu vòng lặp nhảy qua nhiều trang bộ nhớ theo cách khó dự đoán, ngoài cache miss còn có thể tăng **TLB miss**. Truy cập liên tục thường tận dụng được nhiều giá trị trên một trang và giảm số trang cần hoạt động trong một khoảng ngắn.

Với máy chủ nhiều socket hoặc kiến trúc **NUMA**, thời gian lấy dữ liệu còn có thể phụ thuộc vào việc trang bộ nhớ đang ở nút gần hay xa CPU chạy luồng đó. Khi batch cực lớn hoặc đa luồng, phân chia công việc và nơi cấp phát bộ nhớ có thể quan trọng hơn một lời gợi ý prefetch riêng lẻ.

Nhưng không nên quy mọi chậm trễ cho TLB hoặc NUMA. Hãy đo page walk, cache miss, bandwidth và phân bố luồng thực tế bằng profiler/counter phù hợp nền tảng. Tính hiệu quả của huge pages, thread pinning hoặc NUMA-aware allocation cũng là quyết định hệ thống cần kiểm thử, không phải tối ưu mặc định cho mọi chương trình.

## 9. Dữ liệu có thể dự đoán không đồng nghĩa dữ liệu phải biến đổi tại chỗ

Trong DOP, ranh giới giữa **lưu trữ, xử lý và trạng thái** cần rõ ràng. Chuyển sang mảng primitive để dễ prefetch không có nghĩa mọi hàm đều được sửa mảng đầu vào:

- **Snapshot bất biến hoặc thuộc quyền sở hữu riêng** có thể được đọc tuần tự ở nhiều bước mà không bị nguồn khác thay đổi bất ngờ.
- Với vòng lặp nóng, mutation **cục bộ** trên buffer được sở hữu độc quyền có thể phù hợp và tránh cấp phát liên tục.
- Nếu hai system đồng thời đọc/ghi buffer, phải có lịch truy cập, đồng bộ, phân vùng hoặc **double buffering** khi thích hợp.
- Nếu dữ liệu đến từ nhiều nguồn, cần kiểm tra khóa, phiên bản, đơn vị đo và tính nhất quán **trước** khi dựng các cột để tính.

Ví dụ `quantity[i]` và `unitPriceVnd[i]` chỉ tạo thành một dòng hợp lệ khi hai mảng được căn theo **cùng khóa dòng**. Sắp xếp một mảng mà không sắp xếp mảng còn lại có thể làm phép nhân rất nhanh nhưng cho **kết quả hoàn toàn sai**. Tốc độ không bù được việc phá hợp đồng.

### Prefetch và SIMD không thay thế nhau

**SIMD** xử lý nhiều phần tử bằng một nhóm lệnh vector khi phần mềm, JIT và phần cứng cho phép. **Prefetch** cố đưa dữ liệu vào cache trước khi dùng. Chúng có thể hỗ trợ lẫn nhau nhưng giải quyết hai vấn đề khác nhau: một bên là **năng lực tính toán theo nhóm**, một bên là **độ trễ truy cập dữ liệu**.

Vòng lặp đọc liên tục nhưng có phụ thuộc tính toán hoặc xử lý lỗi phức tạp không chắc được vector hóa. Ngược lại, một vòng tính vector trên dữ liệu rất lớn có thể vẫn bị giới hạn bởi bandwidth. Trên Java, cần kiểm tra cách JIT biên dịch thực tế hoặc kết quả benchmark thay vì suy từ cú pháp mảng.

## 10. Đo thế nào để không gán nhầm mọi cải thiện cho prefetch?

### 10.1. Thiết kế phép so sánh công bằng

Nếu đo truy cập tuần tự và ngẫu nhiên trên cùng hai cột:

1. Chuẩn bị **cùng dữ liệu** đầu vào và bảo đảm thứ tự ngẫu nhiên là một hoán vị thật, không nhân bản hay bỏ dòng.
2. Giữ **cùng phép toán** và chính sách xử lý tràn/số thiếu.
3. Tạo/kiểm tra `indices` trước benchmark; không cho thời gian shuffle làm sai kết quả.
4. Dùng nhiều kích thước dữ liệu: nhỏ hơn cache, xấp xỉ cache và lớn hơn cache.
5. Đo nhiều vòng sau warmup để JIT ổn định; chống dead-code elimination bằng cách tiêu thụ kết quả.
6. Quan sát cả **throughput, latency, allocation, GC và mức sử dụng bandwidth**; nếu có phần cứng hỗ trợ, xem thêm cache/TLB miss và thông tin prefetch.
7. Chạy trong điều kiện CPU/JDK tương đương và lặp lại trên môi trường triển khai dự kiến.

**JMH** thường thích hợp để đo microbenchmark JVM. Tuy nhiên, số đếm sự kiện phần cứng phụ thuộc CPU, hệ điều hành và công cụ; không phải máy nào cũng có counter “prefetch hit” đọc được hoặc định nghĩa giống nhau.

### 10.2. Các nguồn gây nhiễu

| Yếu tố | Vì sao khiến kết luận sai? |
| --- | --- |
| Tập dữ liệu vừa trong L1/L2 | Hai kiểu truy cập đều trúng cache; không phản ánh tình huống DRAM. |
| Khởi tạo dữ liệu ngay trước phép đo | Cache còn nóng hoặc có page fault ở vòng đầu. |
| So sánh nhiều phép toán khác nhau | Chênh lệch do arithmetic/branch chứ không chỉ layout. |
| Shuffle nằm trong thời gian đo | Đo cả chi phí tạo hoán vị thay vì chỉ truy cập. |
| Tính tổng không được dùng | JIT có thể tối ưu bỏ một phần hoặc toàn bộ công việc. |
| Chạy một iteration | Chưa warmup, ảnh hưởng nhiễu hệ điều hành và GC. |
| Nhiều luồng cùng dùng bandwidth | Giới hạn băng thông/NUMA có thể che lấp lợi ích cục bộ. |
| Dùng `Integer[]` thay `int[]` cùng lúc đổi thuật toán | Không tách được tác động boxing, layout và thứ tự truy cập. |
| So sánh `int[]` với `List<Integer>` ở kích thước logic khác nhau | Kết quả không có cùng khối lượng công việc. |

### 10.3. Cách đọc kết quả

- Nếu tuần tự nhanh hơn khi tập dữ liệu vượt cache, **các nguyên nhân có thể gồm** tận dụng cache line tốt hơn, ít TLB miss hơn, dễ prefetch hơn và có nhiều khả năng đọc độc lập hơn.
- Nếu kết quả gần như bằng nhau, có thể dữ liệu đã ở cache, hardware xử lý tốt cả hai, hoặc vòng lặp đang bị giới hạn bởi phép tính.
- Nếu tối ưu tạo thêm mảng/chuyển đổi mà pipeline end-to-end chậm hơn, giải pháp không cải thiện mục tiêu người dùng dù microbenchmark cục bộ có tốt.
- Nếu tốc độ tăng nhưng số liệu sai hoặc tính xác định giảm, tối ưu không được chấp nhận.

**Không thể suy ra “cơ chế prefetch đã đem lại X%” chỉ từ một con số thời gian**. Muốn quy nguyên nhân, cần thí nghiệm kiểm soát và bằng chứng profiler/counter.

## 11. Sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng khắc phục |
| --- | --- | --- |
| Nghĩ prefetch là nạp trước toàn bộ dữ liệu vào RAM | Đánh giá sai độ trễ cache và DRAM | Hiểu prefetch là gợi ý/chủ động đưa cache line vào cấp cache trước lúc dùng. |
| Nghĩ truy cập stride luôn nhanh vì “có quy luật” | Mỗi cache line chỉ dùng vài byte | Đo hiệu quả sử dụng line và working set; cân nhắc layout. |
| Nghĩ `int[]` chắc chắn kích hoạt SIMD | JIT có thể không vector hóa vòng lặp | Dựa vào benchmark và khả năng JIT/CPU mục tiêu. |
| Dùng danh sách liên kết cho vòng quét số học lớn | Chuỗi tải theo con trỏ khó che giấu latency | Cân nhắc mảng nguyên thủy/buffer dày đặc. |
| Đổi traversal order khi phép toán phụ thuộc thứ tự | Kết quả nghiệp vụ thay đổi | Xác định tính giao hoán/phụ thuộc trước khi đổi. |
| Dùng record array Java như một mảng struct inline | Đánh giá sai bố trí vật lý | Hiểu mảng tham chiếu và dùng primitive arrays khi cần. |
| Chỉ tối ưu vòng lặp, bỏ chi phí chuẩn hóa/boxing/copy | Pipeline tổng thể chậm hơn | Đo end-to-end và tách chi phí chuyển đổi. |
| Tiền tệ chuyển sang `float[]` để “dễ SIMD” | Có thể mất độ chính xác và sai đối soát | Giữ đơn vị/kiểu số có kiểm soát tràn và làm tròn. |
| SoA bị sắp xếp sai một cột | Giá và số lượng không còn cùng dòng | Áp dụng cùng hoán vị, có khóa hoặc chỉ mục nhất quán. |
| Phát prefetch thủ công quá xa | Cache pollution, tăng bandwidth | Chỉ thử khi profiler cho thấy nút thắt và nền tảng hỗ trợ. |
| Bỏ qua TLB/NUMA khi truy cập tập rất lớn | Tối ưu nhầm khu vực | Đo tập cache/TLB/bandwidth và phân bố bộ nhớ trước. |

## 12. Checklist trước khi tối ưu mẫu truy cập

```text
Hợp đồng dữ liệu, đơn vị đo và tính chính xác phải giữ:
Khối lượng dữ liệu: số phần tử, byte, số stream, working set:
Trạng thái dữ liệu: immutable snapshot hay buffer có quyền sở hữu:
Mẫu đọc: tuần tự / stride / theo khối / gián tiếp / pointer chasing:
Kích thước cache line và dữ liệu hữu ích trên mỗi line (ước lượng):
Chi phí cache/TLB miss so với arithmetic và I/O:
Có bao nhiêu tải độc lập hay chuỗi phụ thuộc địa chỉ:
Dữ liệu có bị đọc lại nhanh để tận dụng temporal locality không:
Liệu đổi layout có tăng chi phí copy/boxing/gather ở nơi khác không:
Thay đổi trật tự có phá tính đúng, thứ tự nghiệp vụ hoặc float rounding không:
Có thể dùng SoA/ECS chunk, batching hoặc tiling hợp lý không:
SIMD/JIT và phần cứng mục tiêu có hỗ trợ dạng vòng lặp này không:
Benchmark: cùng dữ liệu, warmup, nhiều kích thước và loại trừ setup:
Theo dõi throughput, latency, allocation/GC, bandwidth, cache/TLB:
Đã đo toàn pipeline và kiểm thử output trước/sau tối ưu chưa:
```

**Bài tập thực hành.** Một ứng dụng mô phỏng có một triệu thực thể, mỗi thực thể có `positionX`, `positionY`, `velocityX`, `velocityY` và `entityId`. Một hệ thống dùng mảng object `Particle[]`, hệ thống khác dùng các cột `float[]`. Hãy:

1. Viết vòng cập nhật vị trí theo thứ tự tăng dần và theo một hoán vị index; yêu cầu kết quả cuối cùng **giống nhau theo từng `entityId`** nếu mỗi entity chỉ được cập nhật một lần và không có phụ thuộc giữa entity.
2. Giải thích mẫu truy cập nào thuận lợi hơn cho hardware prefetch, vì sao record array trong Java khác SoA thật.
3. Giả sử một cache line có 64 byte và mỗi `float` có 4 byte: ước lượng một line có thể chứa tối đa bao nhiêu giá trị, đồng thời nêu giới hạn của phép ước lượng.
4. Lập kế hoạch JMH đo các kích thước từ nhỏ đến lớn hơn cache, tách riêng thời gian chuẩn bị/hoán vị và thời gian xử lý.
5. Mở rộng sang hai ECS system cùng đọc/ghi `Position`, đề xuất lịch cập nhật hoặc buffer kép, bảo đảm không có đọc–ghi ngoài dự kiến.
6. Nêu trường hợp truy cập ngẫu nhiên vẫn có thể chấp nhận được và khi nào không nên chuyển đổi toàn bộ dữ liệu sang SoA.

**Kết luận:** Nạp trước dữ liệu phát huy giá trị khi chương trình có **mẫu truy cập đủ dễ dự đoán, đủ công việc phía trước và chi phí bộ nhớ là nút thắt**. Duyệt tuần tự, nhóm theo khối và bố trí dữ liệu theo phép xử lý thường thuận lợi cho cache, TLB và memory-level parallelism hơn các chuỗi truy cập phụ thuộc khó đoán. Nhưng prefetch không phải phép màu: một hệ thống DOP tốt trước hết phải giữ **hợp đồng, quan hệ dòng dữ liệu và quyền sở hữu** chính xác, rồi dùng profiler và benchmark để quyết định khi nào nên áp dụng SoA, ECS, batch hoặc SIMD.
