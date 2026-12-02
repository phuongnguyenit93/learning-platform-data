# Phân bố dữ liệu, số lượng giá trị khác nhau và độ lệch khóa

Trong một pipeline xử lý dữ liệu, việc biết có bao nhiêu bản ghi chưa đủ để dự đoán chi phí xử lý. Một triệu sự kiện có thể trải đều trên hàng nghìn khách hàng, hoặc một khách hàng có thể tạo ra hơn nửa tổng số sự kiện. Hai tập dữ liệu có cùng kích thước nhưng đòi hỏi cách phân vùng, gom nhóm, join và quản lý trạng thái rất khác nhau.

Bài học thuộc chương **Mô hình dữ liệu** của module **DATA_PROCESSING**. Các khái niệm ở đây giúp thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections, Stream API; đồng thời chuẩn bị cho các vấn đề về batch, streaming, xử lý phân tán, trạng thái, cửa sổ thời gian, điều tiết tải và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **phân bố dữ liệu** (distribution), **số lượng giá trị khác nhau** (cardinality/distinct count) và **độ lệch khóa** (key skew).
2. Tính tần suất của từng khóa, tỷ trọng khóa lớn nhất, tỷ lệ giá trị khác nhau và mức mất cân bằng.
3. Giải thích vì sao các đặc điểm này chi phối chi phí `groupBy`, `join`, phân vùng, lưu trạng thái và độ trễ.
4. Sử dụng Java Collections và Stream API để lập bảng tần suất và kiểm tra phân bố trước khi chọn thuật toán.
5. Chọn biện pháp xử lý phù hợp và kiểm chứng rằng kết quả nghiệp vụ không thay đổi.

## 2. Ba khái niệm thường bị nhầm lẫn

Xét tập sự kiện mua hàng, mỗi bản ghi có một `customerId`:

| Khách hàng | Số sự kiện |
|---|---:|
| A | 6 |
| B | 3 |
| C | 2 |
| D | 1 |
| **Tổng** | **12** |

Ký hiệu:

- `N`: tổng số bản ghi hợp lệ được đưa vào phép phân tích; ở đây `N = 12`.
- `K`: tập khóa phân biệt xuất hiện trong dữ liệu; ở đây `K = {A, B, C, D}`.
- `D = |K|`: **cardinality**, tức số khóa phân biệt; ở đây `D = 4`.
- `n(k)`: số bản ghi mang khóa `k`; ví dụ `n(A) = 6`.
- `p(k) = n(k) / N`: tỷ trọng của khóa `k`; ví dụ `p(A) = 50%`.

**Phân bố dữ liệu** mô tả các bản ghi được phân chia thế nào giữa các giá trị khóa. Ta có thể biểu diễn nó bằng bảng tần suất `n(k)` hoặc tỷ trọng `p(k)`. Phân bố đều nghĩa là các khóa có tần suất gần nhau; phân bố lệch nghĩa là một số khóa chiếm tỷ trọng vượt trội.

**Cardinality** là số giá trị **phân biệt** của một trường hoặc một bộ trường. Cardinality không phải tổng số bản ghi: 12 sự kiện ở ví dụ trên chỉ có 4 `customerId` khác nhau. Chẳng hạn, `eventId` có thể gần như duy nhất cho từng sự kiện, còn `countryCode` chỉ có một số ít giá trị.

**Key skew** là tình trạng tải theo khóa hoặc theo phân vùng bị lệch đáng kể. Ở ví dụ trên, A chiếm một nửa dữ liệu, dù chỉ là một trong bốn khóa. Khóa như A thường được gọi là **khóa nóng** (hot key/heavy hitter). Độ lệch phải được đánh giá theo **khóa đang dùng cho thao tác cụ thể**: dữ liệu có thể cân bằng theo `eventId` nhưng rất lệch theo `customerId`.

| Đặc điểm | Câu hỏi cần trả lời | Ví dụ chỉ số |
|---|---|---|
| Quy mô | Có bao nhiêu bản ghi? | `N = 12` |
| Cardinality | Có bao nhiêu giá trị khóa khác nhau? | `D = 4` |
| Phân bố | Mỗi khóa chiếm bao nhiêu bản ghi? | A: 50%; B: 25%; C: 16,7%; D: 8,3% |
| Key skew | Khóa/partition nào đang nhận quá nhiều tải? | A có tần suất gấp 2 lần trung bình |

> **Lưu ý:** Cardinality cao không đồng nghĩa với phân bố đều; cardinality thấp cũng không tự động cho biết mức lệch giữa các khóa. Phải quan sát **cả số lượng khóa và tần suất từng khóa**. Phân bố theo khóa và phân bố tải thực tế giữa các worker cũng có thể khác nhau do chi phí xử lý của từng bản ghi.

## 3. Những chỉ số nên đo

Với `N > 0` và `D > 0`:

| Chỉ số | Công thức | Ý nghĩa |
|---|---|---|
| Cardinality | `D = COUNT(DISTINCT key)` | Số nhóm/khóa có thể hình thành |
| Tỷ lệ phân biệt | `D / N` | Mức gần-duy-nhất của khóa; không đo trực tiếp độ lệch |
| Tần suất trung bình trên khóa đã xuất hiện | `N / D` | Mốc tham chiếu cho một khóa |
| Tỷ trọng khóa nóng nhất | `max(n(k)) / N` | Phần dữ liệu dồn vào một khóa |
| Tỷ trọng top-k | Tổng `n(k)` của k khóa lớn nhất chia `N` | Mức tập trung của một nhóm khóa |
| Tỷ lệ lệch theo khóa | `max(n(k)) / (N / D)` | Khóa lớn nhất nặng gấp bao nhiêu lần trung bình |
| Tỷ lệ lệch theo partition | `max(load(partition)) / avg(load(partition))` | Mức mất cân bằng của các đơn vị chạy thực tế |

Đối với ví dụ 12 sự kiện: `D/N = 4/12 ≈ 33,3%`; tần suất trung bình `N/D = 3`; tỷ trọng top-1 là `6/12 = 50%`; tỷ lệ lệch theo khóa là `6/3 = 2`.

Những chỉ số này cần được đọc cùng nhau. Ví dụ, tập gồm 1.000.000 sự kiện có 901 `customerId` khác nhau, trong đó A có 550.000 sự kiện và 900 khách hàng còn lại mỗi người có 500 sự kiện:

- `N = 1.000.000`, `D = 901`, tỷ lệ phân biệt chỉ `0,0901%`.
- A chiếm **55%** tổng sự kiện.
- Tần suất trung bình khoảng `1.110` sự kiện/khóa, còn A có **550.000**: tỷ lệ lệch gần **496 lần**.

Nếu dùng `customerId` làm khóa phân vùng, tăng số partition từ 8 lên 16 không tự chia nhỏ 550.000 sự kiện của A: cơ chế hash thông thường vẫn đưa **cùng một khóa** vào **cùng một partition**.

### Cardinality phụ thuộc vào định nghĩa khóa và phạm vi quan sát

- Đếm `customerId` khác với đếm cặp `(customerId, productId)`. Thêm trường vào khóa thường làm cardinality tăng, nhưng cũng thay đổi ý nghĩa nhóm và kết quả phép gom.
- Đếm trong **toàn bộ tháng** khác đếm trong **mỗi cửa sổ 5 phút**. Một khách hàng có thể rất thường gặp theo tháng nhưng không nóng ở từng cửa sổ.
- `null`, chuỗi trắng, khác chữ hoa/thường và khoảng trắng có thể làm sai số distinct nếu không chuẩn hóa nhất quán. Cần quyết định liệu giá trị thiếu được loại bỏ, coi là một nhóm hay định tuyến sang luồng xử lý lỗi.
- Các chỉ số phải nói rõ được tính **trước hay sau lọc, loại trùng và chuẩn hóa**. Mọi bước này có thể làm thay đổi `N`, `D` và độ lệch.

## 4. Đo phân bố bằng Java Collections và Stream API

Ví dụ Java 17+ dưới đây chuẩn hóa khóa, đếm tần suất, tính cardinality, tỷ trọng top-1 và tỷ lệ lệch. Dùng `long` cho bộ đếm vì lượng sự kiện thực tế có thể vượt giới hạn của `int`.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class KeyDistributionDemo {
    static String normalizeKey(String raw) {
        if (raw == null || raw.isBlank()) {
            return "__MISSING__";
        }
        return raw.strip().toUpperCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        // 6 A, 3 B, 2 C, 1 D sau khi chuẩn hóa.
        List<String> rawKeys = Arrays.asList(
                "a", " A ", "A", "a", "A", "A",
                "b", "B", "B", "C", "c", "D"
        );

        Map<String, Long> frequencies = new HashMap<>();
        for (String rawKey : rawKeys) {
            frequencies.merge(normalizeKey(rawKey), 1L, Long::sum);
        }

        long total = frequencies.values().stream()
                .mapToLong(Long::longValue)
                .sum();
        int distinct = frequencies.size();

        if (total == 0L) {
            System.out.println("Không có sự kiện hợp lệ.");
            return;
        }

        List<Map.Entry<String, Long>> ranked =
                new ArrayList<>(frequencies.entrySet());
        ranked.sort(
                Map.Entry.<String, Long>comparingByValue()
                        .reversed()
                        .thenComparing(Map.Entry::getKey)
        );

        long maxCount = ranked.get(0).getValue();
        double distinctRatio = 100.0 * distinct / total;
        double top1Share = 100.0 * maxCount / total;
        double skewRatio = (double) maxCount / ((double) total / distinct);

        System.out.printf(Locale.ROOT,
                "N=%d, D=%d, D/N=%.1f%%, top1=%.1f%%, max/mean=%.2f%n",
                total, distinct, distinctRatio, top1Share, skewRatio);

        ranked.forEach(entry -> System.out.printf(
                "%s: %d%n", entry.getKey(), entry.getValue()));
    }
}
```

Kết quả mong đợi:

```text
N=12, D=4, D/N=33.3%, top1=50.0%, max/mean=2.00
A: 6
B: 3
C: 2
D: 1
```

Một cách viết ngắn gọn hơn bằng Stream API là:

```java
// rawKeys là List<String> của ví dụ trước.
Map<String, Long> frequencies = rawKeys.stream()
        .map(KeyDistributionDemo::normalizeKey)
        .collect(java.util.stream.Collectors.groupingBy(
                java.util.function.Function.identity(),
                java.util.stream.Collectors.counting()
        ));
```

Cả hai cách đếm đều cần bộ nhớ phụ xấp xỉ `O(D)` cho các khóa đã xuất hiện; đoạn ví dụ đã có danh sách đầu vào trong RAM. Với luồng đầu vào rất lớn, đọc theo từng bản ghi và cập nhật map sẽ tránh phải gom toàn bộ `N` bản ghi vào một `List`. Nếu cần **chỉ số lượng**, dùng `counting()`; `groupingBy(key, toList())` lưu cả các phần tử vào từng nhóm và có thể tiêu thụ bộ nhớ theo `O(N)`.

Đếm xong có thể sắp xếp các nhóm theo tần suất để tìm top-k; sắp xếp toàn bộ `D` nhóm tốn khoảng `O(D log D)` thời gian. Với cardinality rất cao, sử dụng cấu trúc giữ top-k giới hạn thay vì sắp xếp mọi nhóm. `parallelStream()` hoặc `groupingByConcurrent()` không tự chữa được một khóa nóng, và **Java Stream API** dùng ở đây không đồng nghĩa với hệ thống **stream processing** chạy liên tục theo thời gian sự kiện.

### Xem tải theo partition, không chỉ theo khóa

Giả sử dùng hash đơn giản để mô phỏng 4 partition:

```java
int partitionCount = 4;
Map<Integer, Long> partitionLoads = new HashMap<>();

frequencies.forEach((key, count) -> {
    int partition = Math.floorMod(key.hashCode(), partitionCount);
    partitionLoads.merge(partition, count, Long::sum);
});
```

Một khóa luôn đi tới một partition theo hàm hash này, nhưng nhiều khóa khác nhau có thể **đụng cùng partition**. Vì vậy, độ lệch theo khóa và độ lệch theo partition đều cần được đo. Đây chỉ là mô phỏng để giải thích nguyên lý; hệ thống thực tế có thể dùng hàm băm, bộ tuần tự hóa, virtual partition và chiến lược gán worker khác.

## 5. Vì sao phân bố ảnh hưởng đến thiết kế pipeline?

| Bước xử lý | Cardinality/phân bố tác động thế nào? | Rủi ro khi bỏ qua |
|---|---|---|
| Chuẩn hóa và lọc | Đổi giá trị khóa, hợp nhất biến thể hoặc làm phát sinh khóa “không xác định” | Gom nhầm nhóm; nhóm giá trị thiếu trở thành khóa nóng |
| `groupBy` / tổng hợp | Số nhóm xấp xỉ `D`; kích thước mỗi nhóm phụ thuộc `n(k)` | Map/trạng thái quá lớn hoặc một nhóm chiếm quá nhiều thời gian |
| `join` theo khóa | Số bản ghi khớp phụ thuộc tần suất khóa ở **hai bên** | Khóa nóng tạo lượng kết quả nhân bội, tốn RAM và thời gian |
| Hash partition / shuffle | Bản ghi cùng khóa thường dồn vào cùng partition | Worker mất cân bằng; một task hoàn thành rất muộn |
| Streaming có trạng thái | Số khóa và cửa sổ đang mở quyết định số state entry | State tăng không giới hạn; checkpoint lớn; khôi phục chậm |
| Batch xử lý phân tán | Partition lớn nhất có thể quyết định thời gian hoàn thành cả job | Tài nguyên rảnh ở nhiều worker nhưng một worker vẫn quá tải |

### 5.1. Gom nhóm và tổng hợp

Đếm số sự kiện trên khách hàng có thể thực hiện bằng `Map<String, Long>`: lưu một bộ đếm cho mỗi khóa. Trường hợp **cardinality cao**, phần lớn chi phí đến từ số mục trong map và overhead của chuỗi, object, hash table. Trường hợp **cardinality thấp nhưng lệch mạnh**, số nhóm có thể ít nhưng một nhóm phải xử lý vô số sự kiện.

Với các phép tổng hợp **có thể kết hợp** như đếm hoặc cộng, có thể tính tổng cục bộ rồi gộp kết quả. Tuy nhiên, thao tác như “lấy bản ghi đầu tiên theo thời gian” có thể cần bảo toàn thứ tự, hoặc phải định nghĩa quy tắc sắp thứ tự trước khi chia nhóm.

### 5.2. Join có khóa nóng

Giả sử join hai bảng theo `productId` và một mã sản phẩm X xuất hiện 1.000 lần bên trái, 700 lần bên phải. Nếu cả hai phía đều chứa các bản ghi trùng khóa và thực hiện equi-join theo ngữ nghĩa nhiều-nhiều, riêng X có thể tạo ra **1.000 × 700 = 700.000** cặp kết quả.

Vì thế, trước khi join phải xem **tần suất từng khóa ở cả hai đầu vào**, không chỉ nhìn cardinality hoặc kích thước bảng. Nếu một phía là bảng tra cứu có đúng một dòng cho mỗi khóa, kết quả và chiến lược join lại khác. `broadcast join` chỉ phù hợp khi phía được phát tán thực sự đủ nhỏ và đúng với mô hình join.

### 5.3. Phân vùng dữ liệu và khóa nóng

Hệ thống thường áp dụng `partition = hash(key) % số_partition` để đưa các bản ghi cùng khóa tới cùng một bộ xử lý. Quy tắc này thuận lợi cho tổng hợp/join theo khóa, nhưng làm khóa nóng trở thành điểm nghẽn. Thậm chí một tập có nhiều khóa vẫn có thể lệch partition nếu các khóa lớn rơi vào cùng một nơi.

Phải phân biệt **số bản ghi** với **chi phí xử lý**: hai partition có cùng 100.000 bản ghi nhưng một phía chứa bản ghi lớn hơn hoặc các phép biến đổi tốn CPU hơn thì tải vẫn lệch. Khi vận hành, cần theo dõi thêm byte, thời gian CPU, độ trễ, độ dài hàng đợi và tốc độ xử lý.

### 5.4. Streaming, cửa sổ và trạng thái

Với sự kiện chạy liên tục, phân bố khóa thay đổi theo thời gian: một sản phẩm bất ngờ nổi tiếng có thể nóng trong 10 phút rồi trở về bình thường. Mọi phép đo nên gắn với cửa sổ quan sát cụ thể, chẳng hạn 1 phút, 5 phút hoặc 1 giờ.

Nếu mỗi `(key, window)` cần một bộ đếm, tổng số state entry phụ thuộc số cặp khóa–cửa sổ **đang còn hoạt động**, không đơn thuần bằng distinct count trên toàn lịch sử. Cần xác định event time, watermark, chính sách sự kiện đến muộn, TTL và lúc giải phóng trạng thái. Dồn tải vào một khóa có thể gây **backpressure** ngay cả khi tổng bộ nhớ trạng thái còn đủ.

## 6. Quy trình phân tích trước khi tối ưu

```mermaid
flowchart LR
    A[Đọc dữ liệu] --> B[Chuẩn hóa và lọc]
    B --> C[Thống kê N, D và top-k]
    C --> D[Đo tải theo partition và cửa sổ]
    D --> E{Nghẽn ở đâu?}
    E -->|Nhiều khóa| F[Giảm hoặc giới hạn state]
    E -->|Một vài khóa nóng| G[Chia tải có kiểm soát]
    E -->|Join nhân bội| H[Kiểm tra ngữ nghĩa và kế hoạch join]
    F --> I[Đối chiếu kết quả]
    G --> I
    H --> I
```

Thực hiện theo thứ tự sau:

1. **Chọn đúng khóa và phạm vi:** `customerId`, `productId` hay khóa tổng hợp? Tính trên toàn batch hay cửa sổ 5 phút? Đang đếm trước hay sau khi lọc?
2. **Chuẩn hóa khóa:** quy định kiểu dữ liệu, chữ hoa/thường, khoảng trắng, múi giờ, mã thiếu và chính sách loại trùng. Một giá trị thiếu chung có thể biến thành hot key ngoài ý muốn.
3. **Thống kê:** thu thập `N`, `D`, top-1/top-10, `max/mean` và phân vị tần suất nhóm nếu có. So sánh giữa các khoảng thời gian, nguồn dữ liệu và phân vùng.
4. **Kiểm tra tải thật:** số bản ghi/byte theo partition, thời gian chạy task, throughput, queue lag, state size, checkpoint latency và tài nguyên của worker.
5. **Chọn thay đổi nhỏ nhất phù hợp với ngữ nghĩa nghiệp vụ**, rồi đối chiếu tính đúng đắn trên dữ liệu đại diện.

Không có một ngưỡng `max/mean` cố định dùng cho mọi hệ thống. Ví dụ tỷ lệ bằng 3 có thể chấp nhận được với tác vụ nhẹ, nhưng rất nguy hiểm nếu mỗi bản ghi của khóa nóng phải thực hiện truy vấn tốn kém. Hãy kết hợp số đo phân bố với giới hạn RAM, độ trễ mục tiêu và chi phí từng thao tác.

## 7. Những cách xử lý phổ biến và giới hạn của chúng

| Tình huống | Cách tiếp cận | Điều kiện và lưu ý |
|---|---|---|
| Cardinality cao, state/map quá lớn | Lọc sớm, chỉ lưu trường cần thiết, TTL, dọn cửa sổ, tổng hợp tăng dần; cân nhắc đếm distinct xấp xỉ | Không làm mất khóa còn cần cho kết quả chính xác |
| Một khóa rất nóng trong phép đếm/tổng hợp | Tổng hợp cục bộ, chia khóa nóng thành nhiều khóa phụ (salting), sau đó gộp lại | Phép tổng hợp phải hỗ trợ kết hợp kết quả đúng |
| Nhiều partition có tải lệch | Theo dõi hash/partition, cân bằng phân bố, cân nhắc thêm partition hoặc thay khóa | Thêm partition **không** tự tách một khóa nóng |
| Join bị lệch và nhân bội | Thống kê hai phía, dùng chiến lược xử lý skew, broadcast phía nhỏ nếu phù hợp; có thể salting đúng quy tắc | Phải giữ nguyên số cặp khớp và ngữ nghĩa join |
| Streaming có nhiều state entry | TTL, watermark, đóng cửa sổ, lưu state bền vững, điều chỉnh lịch checkpoint | Phải xác định rõ xử lý late event và replay |
| Chỉ cần ước lượng distinct/top-k trên dữ liệu cực lớn | HyperLogLog cho distinct; Count-Min Sketch hoặc thuật toán heavy-hitter cho tần suất/top-k | Đây là ước lượng, có sai số; cần nêu sai số và mục đích sử dụng |

### 7.1. Tổng hợp hai giai đoạn

Với phép **đếm**, thay vì chuyển tất cả sự kiện của A về một điểm gom, mỗi worker đếm cục bộ:

```text
Worker 1: A -> 120.000
Worker 2: A -> 140.000
Worker 3: A -> 135.000
Worker 4: A -> 155.000
                     |
                     v
                 A -> 550.000
```

Vì phép cộng có tính kết hợp, `sum(partialCount(A)) = count(A)`. Cách này giảm lưu lượng shuffle và chi phí gom cuối. Cần tính toán cẩn thận nếu sự kiện được gửi lại: yêu cầu **exactly-once** hoặc cơ chế khử trùng lặp phải được bảo đảm ở lớp xử lý có trạng thái.

### 7.2. Salting khóa nóng

Nếu bộ xử lý cần phân tán thêm một khóa A, có thể tạm tạo các khóa phụ `A#0`, `A#1`, …, `A#7` và phân phối sự kiện của A vào tám nhóm. Sau phép tổng hợp có thể kết hợp, bỏ phần salt để tạo lại kết quả cho A.

Với 550.000 sự kiện, nếu chia đều vào tám nhóm thì mỗi nhóm có khoảng 68.750 sự kiện. Đây là **ước lượng minh họa**, không phải đảm bảo phân bố đều: các nhóm có thể va chạm partition, và thuật toán chọn salt cũng có thể lệch.

Salting cần xét **ngữ nghĩa**:

- Đếm hoặc cộng có thể gộp tổng một cách trực tiếp; tính trung bình phải gộp **tổng và số lượng**, không lấy trung bình không trọng số của các trung bình cục bộ.
- Join theo khóa nhiều-nhiều không thể chỉ salt một phía rồi join như cũ. Phải thiết kế phân phối/bản sao của phía đối ứng để vẫn sinh đủ đúng các cặp khớp.
- Các phép cần thứ tự toàn cục theo khóa hoặc cập nhật tuần tự cùng một thực thể có thể không cho phép tách khóa theo cách này.

### 7.3. Ước lượng khi không thể giữ tất cả khóa

Với hàng trăm triệu khóa phân biệt, một `HashSet` để đếm distinct có thể không đáp ứng RAM. **HyperLogLog** ước lượng cardinality bằng bộ nhớ nhỏ và có sai số thống kê; **Count-Min Sketch** ước lượng tần suất với khả năng đếm thừa do va chạm; các thuật toán heavy-hitter như Space-Saving phù hợp tìm khóa phổ biến.

Trong Java Collections/Stream API thuần, `HashMap` và `HashSet` cung cấp kết quả chính xác cho dữ liệu vừa bộ nhớ. Các kỹ thuật ước lượng cần thư viện hoặc hiện thực chuyên dụng và phải chọn tham số theo ngân sách sai số. Không thay phép đếm chính xác bằng ước lượng cho tính phí, đối soát hoặc yêu cầu nghiệp vụ đòi độ chính xác tuyệt đối.

## 8. Ví dụ thiết kế: một triệu sự kiện theo khách hàng

Giả sử pipeline cần tạo số sự kiện trên khách hàng trong từng cửa sổ 5 phút. Trong một cửa sổ có 1.000.000 sự kiện: khách hàng A tạo 550.000, còn 900 khách hàng khác tạo 500 sự kiện mỗi người.

**Nếu hash partition theo `customerId`:** tất cả 550.000 sự kiện A có thể tập trung vào một partition. Với 16 partition, tải trung bình lý tưởng là 62.500 sự kiện/partition; partition chứa A đã mang ít nhất 550.000 sự kiện, chưa kể khóa khác. Worker đó có nguy cơ quyết định độ trễ toàn cửa sổ.

**Thiết kế có thể áp dụng cho phép đếm:**

1. Chuẩn hóa `customerId`, xác định rõ sự kiện hợp lệ và chính sách loại trùng.
2. Đếm top khóa theo cửa sổ; đánh dấu A là khóa nóng dựa trên số đo.
3. Tính đếm cục bộ hoặc chia A thành các khóa phụ nếu cách phân phối thực tế cần điều đó.
4. Gộp partial count về `(customerId, windowStart)`; giữ nguyên ranh giới cửa sổ.
5. So sánh tổng đầu vào và tổng các bộ đếm sau gộp; giám sát lag, thời gian checkpoint và phân bố partition.

**Đánh đổi:** salting và tổng hợp hai giai đoạn tăng số công đoạn và yêu cầu gộp đúng. Nếu A cần duy trì thứ tự giao dịch theo khóa để cập nhật một trạng thái tuần tự, giải pháp chia khóa có thể làm sai logic; khi đó cần xem lại thuật toán trạng thái, định nghĩa khóa hoặc cách phân phối công việc không phụ thuộc thứ tự.

## 9. Kiểm chứng kết quả và quan sát khi chạy

Với tác vụ đếm đơn giản, bất biến cơ bản là:

```text
Tổng số bản ghi hợp lệ = tổng số count của các khóa
count(A) trước tối ưu = tổng partial count(A) sau tối ưu
```

Khi có `filter` hoặc `deduplication`, “tổng số bản ghi hợp lệ” phải được tính **sau đúng các bước đó**. Khi tính tổng theo số tiền, phải kiểm tra tổng tiền sau gom bằng tổng tiền trước gom theo quy tắc số học và cách làm tròn được chọn. Với join, cần kiểm tra tổng số cặp khớp, khóa không khớp, xử lý `null` và khả năng sinh bản ghi trùng.

Các trường hợp kiểm thử có giá trị:

| Bộ dữ liệu | Điều muốn phát hiện |
|---|---|
| Không có sự kiện | Tránh chia cho 0; không sinh nhóm giả |
| Mọi sự kiện cùng khóa | Cực trị `D = 1`; tải tập trung và salting |
| Các khóa xuất hiện gần đều | Mốc so sánh với phân bố lệch |
| Mỗi sự kiện một khóa | `D ≈ N`; nguy cơ bùng nổ state/map |
| Khóa `null`, trắng, khác chữ hoa/thường | Chuẩn hóa và chính sách dữ liệu thiếu |
| Hai phía join cùng có khóa lặp lớn | Phát hiện kết quả nhân bội |
| Sự kiện đến muộn, gửi lại, hoặc hot key đổi theo thời gian | Window, watermark, replay và tính đúng đắn tổng hợp |

Trong môi trường thực tế, theo dõi thêm phân vị thời gian xử lý (p95/p99), dung lượng state, lượng byte shuffle, backlog/consumer lag, thời gian checkpoint và phân bố tài nguyên giữa các worker. Chỉ số trung bình toàn hệ thống có thể che lấp một partition bị nghẽn.

## 10. Những sai lầm hay gặp

1. **Chỉ dùng cardinality để kết luận dữ liệu cân bằng.** Hai tập có cùng `D` vẫn có phân bố khác hẳn nhau.
2. **Nhầm cardinality với số lượng bản ghi.** `COUNT(*)` và `COUNT(DISTINCT key)` trả lời hai câu hỏi khác nhau.
3. **Chỉ xem tần suất toàn lịch sử.** Điểm nóng của luồng có thể tồn tại trong vài phút; cần cửa sổ và event time phù hợp.
4. **Nhóm tất cả bản ghi thành `List`.** Nếu chỉ cần count/sum, lưu toàn bộ nhóm gây lãng phí bộ nhớ, nhất là với khóa nóng.
5. **Tăng số partition và mặc định vấn đề biến mất.** Hash theo khóa vẫn giữ toàn bộ bản ghi cùng khóa trong một partition.
6. **Salt khóa tùy tiện khi join hoặc xử lý trạng thái có thứ tự.** Việc này có thể làm mất bản ghi ghép hoặc phá vỡ quy tắc nghiệp vụ.
7. **Bỏ qua khóa thiếu/sai định dạng.** Một giá trị mặc định duy nhất dễ biến thành hot key; việc gộp khóa sai có thể tạo kết quả nghiệp vụ sai.
8. **Chỉ kiểm chứng tốc độ, không kiểm chứng kết quả.** Mọi tối ưu phân vùng, join, gom nhóm và window phải đi kèm bất biến dữ liệu tương ứng.

## 11. Câu hỏi tự luyện

1. Có 100.000 bản ghi, 1.000 khóa khác nhau và một khóa xuất hiện 30.000 lần. Hãy tính `D/N`, tỷ trọng top-1 và `max/mean`. Bạn có thể kết luận các partition cân bằng không? Vì sao?
2. Một pipeline cần tính doanh thu trung bình theo khách hàng. Nếu chia khóa nóng thành bốn khóa phụ, dữ liệu trung gian cần lưu gì để gộp đúng trung bình?
3. Một phép join theo `productId` tạo nhiều kết quả hơn dự tính. Bạn sẽ đo thông tin nào ở hai phía trước khi sửa cách join?
4. Tại sao cardinality của `(customerId, windowStart)` và trạng thái đang hoạt động quan trọng hơn cardinality `customerId` toàn lịch sử đối với hệ thống streaming?
5. Trong trường hợp nào bạn chọn đếm distinct chính xác, và khi nào có thể chấp nhận HyperLogLog?

**Gợi ý câu 1:** `D/N = 1%`; top-1 = `30%`; trung bình 100 bản ghi/khóa nên `max/mean = 300`. Chưa thể khẳng định độ cân bằng của partition nếu chưa biết hàm phân vùng và các khóa còn lại được phân phối ra sao.

## 12. Ghi nhớ

Khi thiết kế pipeline DATA_PROCESSING, hãy bắt đầu bằng ba câu hỏi: **Có bao nhiêu bản ghi (`N`)? Có bao nhiêu khóa (`D`)? Các bản ghi tập trung vào những khóa và partition nào (`n(k)`, top-k, skew)?** Chỉ sau khi trả lời cả ba mới có thể chọn hợp lý cách gom nhóm, join, phân vùng, quản lý trạng thái và giới hạn tải. Bất kỳ cách tối ưu nào cũng phải được kiểm tra lại bằng kết quả nghiệp vụ và số đo vận hành.
