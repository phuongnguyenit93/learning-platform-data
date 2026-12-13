# Chỉ mục theo vị trí và ánh xạ từ định danh đến vị trí

Trong **Data Oriented Programming (DOP)**, việc tìm một thực thể theo định danh và việc duyệt hàng triệu giá trị để tính toán là **hai mẫu truy cập khác nhau**. Một hệ thống học tập có thể cần tìm tiến độ bằng `learnerId`, trong khi một hệ mô phỏng cần cập nhật vị trí của mọi entity ở từng khung hình. Nếu dùng định danh làm vị trí mảng, ID lớn hoặc phân tán sẽ gây lãng phí; nếu chỉ giữ mảng dày đặc, tìm một ID bất kỳ sẽ phải quét nhiều phần tử.

Giải pháp thường gặp là **tách định danh logic khỏi vị trí lưu trữ**, dùng một ánh xạ `ID → index` để nối hai thế giới: API làm việc với ID ổn định; thuật toán xử lý theo batch làm việc với các chỉ số liên tiếp. Điều này có thể cải thiện tính cục bộ bộ nhớ và tạo điều kiện cho SoA, ECS hay SIMD, nhưng kéo theo hợp đồng nhất quán rất quan trọng khi thêm, xóa, di chuyển hoặc tái sử dụng phần tử.

Bài thuộc chương **Cấu trúc lưu trữ**, tập trung vào việc xây đúng chỉ mục, chọn biểu diễn theo nhu cầu truy cập và hiểu giới hạn của phép tối ưu. Mọi ví dụ dùng Java 17 hoặc giả mã độc lập, không giả định rằng bố trí object trong JVM tương đương với struct của ngôn ngữ hệ thống.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **ID nghiệp vụ**, **slot/index nội bộ** và **địa chỉ bộ nhớ**.
2. Diễn đạt bất biến hai chiều của ánh xạ `idToIndex` với các mảng dữ liệu.
3. Thực hiện thêm, tra cứu và xóa nhanh theo **swap-remove** mà không làm sai chỉ mục.
4. Giải thích vì sao một chỉ số đã lưu có thể trở nên lỗi thời (*stale index*).
5. So sánh mảng tra trực tiếp, hash map, sparse set, stable slot và generation handle.
6. Vận dụng ID-to-index trong kho SoA và ECS, kể cả khi các loại component có thứ tự slot khác nhau.
7. Phân tích đánh đổi bộ nhớ, cache locality, tính đúng đắn khi đồng thời và chi phí cập nhật chỉ mục.

## 2. Định danh không đồng nghĩa với vị trí

Giả sử hệ thống có bốn entity đang hoạt động:

~~~text
Slot/index       0      1      2      3
ids[]           101    205    307    409
xs[]            1.0    5.0    2.0    8.0
ys[]            2.0    3.0    4.0    9.0

idToIndex:
  101 -> 0
  205 -> 1
  307 -> 2
  409 -> 3
~~~

Muốn đọc entity `307`:

~~~text
index = idToIndex[307]      // 2
position = (xs[2], ys[2])  // (2.0, 4.0)
~~~

**ID** trả lời “đây là thực thể nào?”. **Index** trả lời “hiện nó ở ô thứ mấy trong kho này?”. Index có thể đổi khi cấu trúc được nén, xóa hoặc sắp xếp. **Địa chỉ bộ nhớ** là vị trí vật lý hoặc địa chỉ ảo do runtime quản lý, không phải con số index hay ID.

| Khái niệm | Ví dụ | Có nên lộ ra API lâu dài? |
| --- | --- | --- |
| Định danh logic | `entityId=307`, `learnerId="U307"` | Có, nếu được thiết kế ổn định và phù hợp phạm vi |
| Slot/index | `2` trong mảng của một system | Thường không: có thể đổi sau thêm/xóa |
| Địa chỉ bộ nhớ | Nơi dữ liệu được JVM lưu | Không: phụ thuộc runtime và quản lý bộ nhớ |
| Generation handle | `(stableSlot=7, generation=3)` | Có thể, nếu có cơ chế xác thực vòng đời |

Lưu ý: hai kho khác nhau có thể cùng có slot `2` mà **không chứa cùng entity**. Index chỉ có ý nghĩa trong **đúng cấu trúc lưu trữ** đã cấp nó.

### 2.1. Vì sao `data[id]` không luôn hợp lý?

Nếu ID là `0, 1, 2, ..., 999` và hầu hết thực thể đều hiện diện, có thể dùng trực tiếp `data[id]`. Nhưng giả sử chỉ có 3 entity với ID `101`, `50_000_000` và `2_000_000_000`: muốn đặt mỗi entity đúng tại slot bằng ID sẽ phải cấp một mảng rất lớn, hầu hết ô bỏ trống.

Với ID UUID hoặc chuỗi, `data[id]` còn không phải cách truy cập mảng trực tiếp. Một lớp ánh xạ sang chỉ số dày đặc giải quyết vấn đề này.

## 3. Hai kiểu truy cập chính: quét dày đặc và tìm theo ID

Để cập nhật mọi vị trí:

~~~java
for (int i = 0; i < size; i++) {
    xs[i] += vxs[i] * dt;
    ys[i] += vys[i] * dt;
}
~~~

Vòng lặp này không cần biết ID của từng entity. Nó duyệt vùng `[0, size)` liên tục, thích hợp cho xử lý theo lô.

Để tìm vị trí của entity có ID bất kỳ, cách ngây thơ là quét:

~~~java
static int findIndex(long[] ids, int size, long target) {
    for (int i = 0; i < size; i++) {
        if (ids[i] == target) return i;
    }
    return -1;
}
~~~

Chi phí tìm kiếm trong trường hợp xấu là `O(n)`. Nếu workload có rất nhiều lần lookup, ta có thể xây map:

~~~java
Map<Long, Integer> idToIndex = new HashMap<>();
idToIndex.put(101L, 0);
idToIndex.put(205L, 1);
idToIndex.put(307L, 2);

Integer i = idToIndex.get(307L); // 2
~~~

Tra trong hash map thường có chi phí **kỳ vọng gần `O(1)`** với phân bố hash phù hợp, nhưng không bảo đảm thời gian hằng số trong mọi tình huống. Map cũng tiêu tốn bộ nhớ cho cấu trúc bảng băm, các entry và có thể có boxing khi dùng `Long`/`Integer` trong Java.

**DOP không buộc phải dùng map.** Nếu chỉ quét toàn bộ dữ liệu một lần mỗi giây mà hầu như không tìm theo ID, chi phí xây và duy trì map có thể lớn hơn lợi ích. Hãy dựa trên **mẫu truy cập** trước khi chọn chỉ mục.

## 4. Bất biến phải giữ giữa map và các mảng

Xét kho gồm:

~~~text
ids[0..size)
xs[0..size)
ys[0..size)
vxs[0..size)
vys[0..size)
idToIndex
~~~

Trong đó `[0..size)` là các chỉ số từ `0` đến `size-1`. Các ô từ `size` đến `capacity-1` chỉ là dung lượng dự phòng, **không phải thực thể đang hoạt động**.

Bộ bất biến quan trọng:

1. `0 <= size <= capacity`; mọi mảng có đủ capacity.
2. `ids[0..size)` không có ID trùng.
3. Với mọi slot `i` hợp lệ: `idToIndex.get(ids[i]) == i`.
4. Với mọi khóa `id` trong map, đặt `i = idToIndex.get(id)`: `0 <= i < size` và `ids[i] == id`.
5. Nếu mỗi entity chiếm một slot, `idToIndex.size() == size`.
6. Tất cả cột dữ liệu dùng cùng trật tự entity: `xs[i]`, `ys[i]` và `vxs[i]` đều thuộc `ids[i]`.

Diễn đạt ngắn gọn:

~~~text
idToIndex[ids[i]] == i               cho mọi slot đang hoạt động
ids[idToIndex[id]] == id              cho mọi ID trong chỉ mục
~~~

Nếu chỉ cập nhật `ids[]` mà quên `idToIndex`, một lệnh tra ID có thể trả vị trí cũ. Nếu chỉ cập nhật map nhưng quên sao chép các cột, map sẽ trỏ đến thuộc tính của thực thể khác.

### 4.1. Kiểm tra bất biến trong unit test

Một phương thức bên trong lớp sở hữu dữ liệu có thể kiểm tra:

~~~java
void assertConsistent() {
    if (idToIndex.size() != size) {
        throw new IllegalStateException("Số phần tử của map và mảng lệch");
    }
    for (int i = 0; i < size; i++) {
        Integer mapped = idToIndex.get(ids[i]);
        if (mapped == null || mapped != i) {
            throw new IllegalStateException(
                    "ID không trỏ đúng slot " + i
            );
        }
    }
}
~~~

Đoạn này giả định lớp có các trường `ids`, `size`, `idToIndex`. Nó tốn `O(n)` cho mỗi lần chạy, nên đặc biệt hữu ích trong kiểm thử hoặc debug, không nhất thiết cần chạy sau mọi thao tác ở production.

## 5. Ví dụ Java 17 đầy đủ: kho dữ liệu dày đặc với ID-to-index

Chương trình dưới đây triển khai một kho đơn luồng. Các entity có ID kiểu `long`, tọa độ và vận tốc được giữ trong các mảng `double[]` riêng (SoA).

- Bên ngoài gọi qua **ID**, không giữ slot.
- `get` trả một record `Particle` mới, không lộ mảng nội bộ.
- `add` từ chối ID trùng, đầu vào không hữu hạn và ID không dương.
- `remove` dùng swap-remove và cập nhật ánh xạ của phần tử được chuyển.
- `advance` cập nhật mọi thực thể theo batch.

Có thể lưu vào `DenseParticles.java` và chạy trên Java 17 trở lên:

~~~java
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class DenseParticles {
    private long[] ids = new long[4];
    private double[] xs = new double[4];
    private double[] ys = new double[4];
    private double[] vxs = new double[4];
    private double[] vys = new double[4];

    private final Map<Long, Integer> idToIndex = new HashMap<>();
    private int size;

    public record Particle(
            long id, double x, double y, double vx, double vy
    ) {}

    private static void requireFinite(double v, String field) {
        if (!Double.isFinite(v)) {
            throw new IllegalArgumentException(field + " không hữu hạn");
        }
    }

    private void ensureCapacity(int required) {
        if (required <= ids.length) return;

        int next = Math.max(
                required, Math.multiplyExact(ids.length, 2)
        );

        // Chuẩn bị toàn bộ mảng mới trước khi gán các trường.
        long[] newIds = Arrays.copyOf(ids, next);
        double[] newXs = Arrays.copyOf(xs, next);
        double[] newYs = Arrays.copyOf(ys, next);
        double[] newVxs = Arrays.copyOf(vxs, next);
        double[] newVys = Arrays.copyOf(vys, next);

        ids = newIds;
        xs = newXs;
        ys = newYs;
        vxs = newVxs;
        vys = newVys;
    }

    public int size() {
        return size;
    }

    public boolean contains(long id) {
        return idToIndex.containsKey(id);
    }

    public boolean add(
            long id, double x, double y, double vx, double vy
    ) {
        if (id <= 0) {
            throw new IllegalArgumentException("ID phải dương");
        }
        requireFinite(x, "x");
        requireFinite(y, "y");
        requireFinite(vx, "vx");
        requireFinite(vy, "vy");

        if (idToIndex.containsKey(id)) return false;
        if (size == Integer.MAX_VALUE) {
            throw new IllegalStateException("Hết slot khả dụng");
        }
        ensureCapacity(size + 1);

        int i = size;
        ids[i] = id;
        xs[i] = x;
        ys[i] = y;
        vxs[i] = vx;
        vys[i] = vy;
        idToIndex.put(id, i);
        size++;
        return true;
    }

    public Optional<Particle> get(long id) {
        Integer index = idToIndex.get(id);
        if (index == null) return Optional.empty();

        int i = index;
        return Optional.of(new Particle(
                ids[i], xs[i], ys[i], vxs[i], vys[i]
        ));
    }

    public boolean remove(long id) {
        Integer removedIndex = idToIndex.remove(id);
        if (removedIndex == null) return false;

        int i = removedIndex;
        int last = size - 1;

        if (i != last) {
            long movedId = ids[last];

            ids[i] = movedId;
            xs[i] = xs[last];
            ys[i] = ys[last];
            vxs[i] = vxs[last];
            vys[i] = vys[last];

            // Bắt buộc cập nhật vị trí của entity được chuyển.
            idToIndex.put(movedId, i);
        }

        ids[last] = 0L;
        xs[last] = 0.0;
        ys[last] = 0.0;
        vxs[last] = 0.0;
        vys[last] = 0.0;
        size--;
        return true;
    }

    public void advance(double dt) {
        requireFinite(dt, "dt");
        if (dt < 0) {
            throw new IllegalArgumentException("dt phải >= 0");
        }

        for (int i = 0; i < size; i++) {
            xs[i] += vxs[i] * dt;
            ys[i] += vys[i] * dt;
        }
    }

    public void assertConsistent() {
        if (idToIndex.size() != size) {
            throw new IllegalStateException("Sai số phần tử");
        }

        for (int i = 0; i < size; i++) {
            Integer mapped = idToIndex.get(ids[i]);
            if (mapped == null || mapped != i) {
                throw new IllegalStateException(
                        "Sai ánh xạ tại slot " + i
                );
            }
        }
    }

    public static void main(String[] args) {
        DenseParticles store = new DenseParticles();

        store.add(101, 1, 2, 0.5, 0.0);
        store.add(205, 5, 3, 0.0, 0.5);
        store.add(307, 2, 4, 1.0, 0.0);
        store.add(409, 8, 9, 0.0, 1.0);

        System.out.println(store.get(307).orElseThrow().x()); // 2.0

        store.remove(205); // 409 đổi từ slot 3 thành slot 1.
        store.assertConsistent();

        System.out.println(store.contains(205)); // false
        System.out.println(store.contains(409)); // true
        System.out.println(store.size()); // 3

        store.advance(2.0);
        System.out.println(store.get(307).orElseThrow().x()); // 4.0
    }
}
~~~

### 5.1. Hợp đồng và quyền sở hữu trong ví dụ

**ID dương** chỉ là một quy ước của ví dụ. Hệ thống khác có thể cho ID bằng 0, dùng UUID hay chuỗi. Điểm cốt lõi là mọi đường thêm/tra/xóa phải thống nhất ngữ nghĩa và tính duy nhất của ID.

`get` trả record chứa primitive, vì vậy snapshot đã trả không đổi khi mảng nội bộ tiếp tục được cập nhật. Không có method nào trả thẳng `xs`, `ys` hoặc `idToIndex` ra ngoài, tránh bên gọi phá bất biến.

`advance` cố ý mutate các mảng **thuộc riêng store** để tính toán hiệu quả; đây là đột biến được giới hạn trong vùng xử lý, không phải trạng thái chia sẻ tùy tiện. Đây cũng là ví dụ cho thấy DOP không bắt buộc mọi thao tác đều tạo một bản sao mới.

### 5.2. Giới hạn của chương trình minh họa

`advance` kiểm tra tham số đầu vào hữu hạn, nhưng các phép nhân/cộng với số rất lớn **vẫn có thể tạo `Infinity`**. Nếu hợp đồng yêu cầu trạng thái sau tính toán luôn hữu hạn, cần tính trong buffer tạm, kiểm tra tất cả kết quả rồi commit, hoặc thiết kế rollback khi có lỗi. Chỉ thêm kiểm tra rồi ném ngoại lệ giữa vòng lặp có thể khiến một phần dữ liệu đã được cập nhật trước khi lỗi xảy ra.

`ensureCapacity` chuẩn bị tất cả mảng mới trước khi gán vào trường, giảm nguy cơ tình trạng một cột đã đổi capacity trong khi các cột khác chưa đổi. Trong thực tế, lỗi nghiêm trọng như thiếu bộ nhớ vẫn cần chính sách vận hành; đây không phải cơ chế giao dịch đầy đủ.

Kho `DenseParticles` **không thread-safe**: nhiều luồng không được tự ý gọi `add`, `remove`, `get` và `advance` đồng thời mà thiếu đồng bộ ở mức toàn bộ store.

## 6. Thêm dữ liệu: không được ghi đè ID đã có

Luồng thêm một entity thường gồm:

~~~text
validate ID và giá trị
       |
       v
kiểm tra ID chưa tồn tại
       |
       v
đảm bảo các mảng đủ capacity
       |
       v
index = size
       |
       v
ghi mọi cột tại cùng index
       |
       v
idToIndex[id] = index
       |
       v
size++
~~~

Nếu gọi `idToIndex.put(id, newIndex)` khi ID đã có mà không xử lý bản ghi cũ, map sẽ trỏ về slot mới, trong khi slot cũ vẫn nằm trong vùng active. Khi đó map và mảng không còn đồng nhất: hai slot có cùng ID hoặc một slot không có ánh xạ.

Một API có thể **từ chối ID trùng**, **upsert** các trường của thực thể đã có, hoặc **cấp ID mới**. Lựa chọn nào cũng cần rõ ràng. Không nên để việc `Map.put` trả giá trị cũ quyết định ngầm chính sách nghiệp vụ.

### 6.1. Giá của việc mở rộng dung lượng

Khi mảng dày đặc đầy, chương trình thường cấp mảng mới lớn hơn rồi sao chép nội dung. Nếu dung lượng tăng theo cấp số nhân, chi phí **khấu hao** của việc append có thể gần `O(1)`, nhưng một lần mở rộng riêng lẻ vẫn cần `O(n)` thời gian sao chép.

Trong cấu trúc có nhiều cột, mọi mảng phải được mở rộng nhất quán. Với dữ liệu rất lớn, có thể dùng chunked arrays, phân vùng hay các khối cố định để tránh sao chép một khối đơn quá lớn.

## 7. Xóa nhanh bằng swap-remove

Giả sử ta có:

~~~text
index       0    1    2    3
ids       [101, 205, 307, 409]
map        101:0, 205:1, 307:2, 409:3
size = 4
~~~

Muốn xóa `205` tại slot `1` mà vẫn giữ vùng active dày đặc, ta **chuyển entity cuối cùng vào chỗ trống**:

~~~text
Bước 1: xóa map[205]
Bước 2: movedId = ids[3] = 409
Bước 3: copy ID và TẤT CẢ cột ở slot 3 sang slot 1
Bước 4: map[409] = 1
Bước 5: size = 3

Kết quả:
index       0    1    2
ids       [101, 409, 307]
map        101:0, 409:1, 307:2
~~~

Chi phí kỳ vọng của thao tác này gần **O(1)** nếu số cột cố định và truy cập map theo hash có chi phí kỳ vọng gần hằng số.

Đánh đổi là **thứ tự duyệt thay đổi**. Entity `409` có cùng ID nhưng từ slot `3` chuyển sang slot `1`. Bất kỳ bên nào giữ index `3` cho `409` từ trước sẽ dùng một vị trí lỗi thời.

### 7.1. Xóa phần tử cuối khác xóa phần tử giữa

Nếu `removedIndex == size - 1`, ta chỉ cần loại ID khỏi map, xóa dấu vết phần tử cuối (nếu muốn) và giảm `size`. Không được “chuyển” chính entity vừa bị xóa và thêm nó lại vào map.

Đó là lý do trong code Java có điều kiện:

~~~java
if (i != last) {
    // Di chuyển phần tử cuối và cập nhật idToIndex[movedId].
}
~~~

### 7.2. Khi cần giữ thứ tự, swap-remove không phù hợp

Nếu có hợp đồng “thứ tự duyệt bằng thứ tự thêm”, xóa `205` bằng swap-remove sẽ phá hợp đồng. Có các lựa chọn:

| Chiến lược | Chi phí xóa điển hình | Thứ tự/slot | Đánh đổi |
| --- | --- | --- | --- |
| **Swap-remove** | Kỳ vọng gần `O(1)` | Thứ tự thay đổi | Phải sửa ánh xạ entity được chuyển |
| **Shift-remove** | `O(n)` trong trường hợp xấu | Giữ thứ tự tương đối | Phải sửa map cho nhiều entity bị dịch |
| **Tombstone + free list** | Có thể gần `O(1)` | Ít di chuyển entity đang sống | Vùng dữ liệu có lỗ, quét khó hơn |
| **Stable slot + dense indirection** | Tùy triển khai | Handle ổn định hơn | Thêm mức gián tiếp, thêm bộ nhớ |

Chọn cấu trúc theo ràng buộc về thứ tự và vòng đời tham chiếu **trước** khi tối ưu thời gian xóa.

## 8. Stale index: chỉ số hợp lệ hôm qua có thể sai hôm nay

Ví dụ:

~~~text
cachedIndexOf409 = 3
remove(205)          // 409 chuyển đến index 1
xs[cachedIndexOf409] // KHÔNG còn chỉ tới 409
~~~

Một **stale index** là chỉ số từng đúng nhưng không còn đại diện cho đối tượng mong muốn sau khi bố trí thay đổi. Nó có thể vẫn nằm trong giới hạn mảng, nên bug không nhất thiết phát sinh ngoại lệ; phần mềm có thể âm thầm đọc nhầm entity.

Các cách xử lý:

- **Ưu tiên lưu ID qua những ranh giới có thể đổi layout**, rồi tra map mỗi khi cần.
- Giới hạn slot chỉ dùng trong một pha tính toán mà store không thêm/xóa/sắp xếp.
- Dùng **layoutVersion** để phát hiện có thay đổi cấu trúc và buộc tra lại.
- Nếu cần tham chiếu ổn định, dùng bảng slot gián tiếp hoặc handle có generation.
- Với nhiều luồng, phải đồng bộ cả chuỗi “kiểm tra index → đọc mảng”; chỉ tra lại map một lần không giải quyết race.

### 8.1. Layout version

Có thể tăng `layoutVersion` mỗi khi thêm, xóa, compact hoặc sắp xếp. Cache vị trí lưu:

~~~text
CachedPosition(id=409, slot=3, layoutVersion=12)
~~~

Nếu store đang ở `layoutVersion=13`, cache phải bị vô hiệu hóa và tra lại. Cơ chế này có thể làm mất hiệu lực nhiều cache dù chỉ một phần tử đổi chỗ, nhưng đơn giản và dễ kiểm thử.

**Quan trọng:** version check không phải khóa đồng bộ. Nếu một luồng kiểm tra version rồi luồng khác xóa phần tử trước khi luồng đầu đọc mảng, vẫn có khả năng đọc sai. Cần mô hình sở hữu hoặc đồng bộ thích hợp.

## 9. Generation handle và tái sử dụng slot

Một hệ thống cần định danh một **vị trí cấp phát ổn định hơn dense index** có thể dùng handle gồm:

~~~text
Handle = (stableSlot, generation)
~~~

Khi slot `5` chứa entity A với generation `7`:

~~~text
handleA = (5, 7)
~~~

Xóa A, tăng generation của slot rồi tái sử dụng slot đó cho B:

~~~text
handleB = (5, 8)
~~~

Nếu code giữ `handleA` và tra lại, kiểm tra `generation[5] == 7` thất bại. Cơ chế này giúp tránh nhầm đối tượng mới với đối tượng cũ chỉ vì cùng số slot — một dạng phòng tránh vấn đề **ABA**.

### 9.1. Không trộn handle ổn định với dense slot

Với swap-remove, xóa một entity khiến **entity cuối cùng chuyển sang slot bị xóa**. Nếu handle chỉ giữ dense slot mà không có quy tắc cập nhật, handle của entity được chuyển cũng có thể sai.

Một thiết kế phổ biến là **hai tầng ánh xạ**:

~~~text
Handle(stableSlot, generation)
            |
            v
slotToDense[stableSlot] -----> denseIndex
                                    |
                                    v
                            Các cột SoA ở denseIndex
~~~

Dense index được phép đổi khi compact; stable slot và generation vẫn là đại diện định danh nội bộ có vòng đời riêng. Khi một entity đổi dense index, cập nhật `slotToDense` tương ứng.

Đổi lại, mỗi lần tra phải qua thêm một bước và hệ thống phải quản lý free list/generation. Generation có thể tràn nếu tái sử dụng quá nhiều, nên triển khai production phải quy định cách xử lý giới hạn của bộ đếm.

**ID nghiệp vụ và handle nội bộ không nhất thiết giống nhau.** Một ID như `courseId="C01"` có thể được quản lý bằng quy tắc riêng, không phụ thuộc số slot bộ nhớ.

## 10. Sparse set: mảng thưa dẫn đến dữ liệu dày đặc

Khi ID là số nguyên không âm thuộc **một miền không quá lớn**, ta có thể thay hash map bằng một mảng `sparseIndex[id]` trỏ đến dense index.

~~~text
denseIds      = [2, 7, 5]
denseData     = [A, B, C]
size          = 3

sparseIndex[2] = 0
sparseIndex[7] = 1
sparseIndex[5] = 2
ID không có    = -1
~~~

Tra ID `7`:

~~~text
i = sparseIndex[7]    // 1
denseIds[i] == 7      // true
=> denseData[1] = B
~~~

Một phép kiểm tra hiện diện an toàn ngay cả khi entry sparse có thể còn giá trị cũ:

~~~text
id >= 0
AND id < sparseIndex.length
AND i = sparseIndex[id] thỏa 0 <= i < size
AND denseIds[i] == id
~~~

Đối chiếu `denseIds[i] == id` giúp tránh dùng index cũ nếu một slot dense đã được tái sử dụng cho ID khác.

### 10.1. Ví dụ chỉ mục sparse đơn giản

~~~java
import java.util.Arrays;

final class SparseIndex {
    private final int[] indexById;
    private final int[] denseIds;
    private int size;

    SparseIndex(int maxIdInclusive) {
        if (maxIdInclusive < 0
                || maxIdInclusive == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Miền ID không hợp lệ");
        }

        indexById = new int[maxIdInclusive + 1];
        Arrays.fill(indexById, -1);
        denseIds = new int[maxIdInclusive + 1];
    }

    boolean contains(int id) {
        if (id < 0 || id >= indexById.length) return false;
        int index = indexById[id];
        return index >= 0 && index < size && denseIds[index] == id;
    }

    boolean add(int id) {
        if (id < 0 || id >= indexById.length) {
            throw new IllegalArgumentException("ID ngoài miền");
        }
        if (contains(id)) return false;

        denseIds[size] = id;
        indexById[id] = size;
        size++;
        return true;
    }

    boolean remove(int id) {
        if (!contains(id)) return false;

        int index = indexById[id];
        int last = size - 1;
        int movedId = denseIds[last];

        denseIds[index] = movedId;
        indexById[movedId] = index;

        indexById[id] = -1;
        size--;
        return true;
    }
}
~~~

Đây là mẫu mô phỏng **chỉ mục của tập ID**, chưa phải một kho chứa các cột component. Nếu cần lưu `Position`/`Velocity`, thao tác xóa phải di chuyển các cột tương ứng cùng với `denseIds`.

Bộ nhớ `indexById` và `denseIds` trong ví dụ tăng theo kích thước **toàn miền ID**, không theo số phần tử active. Vì vậy nó chỉ hợp lý với miền nhỏ hoặc có giới hạn hợp lý.

### 10.2. Khi nào chọn sparse set, khi nào chọn hash map?

| Đặc điểm | Sparse array/set | Hash map `ID → index` |
| --- | --- | --- |
| Miền ID | Số nguyên giới hạn, tương đối nhỏ | Số thưa, rất lớn, UUID hoặc chuỗi |
| Lookup | Truy cập mảng trực tiếp | Tra hash, chi phí kỳ vọng thấp |
| Bộ nhớ chỉ mục | Tăng theo **max ID được hỗ trợ** | Tăng theo số ID đang lưu và overhead |
| Thêm ID vượt miền | Phải mở rộng hoặc từ chối | Có thể thêm nếu còn tài nguyên |
| Duyệt active | Duyệt dense array | Duyệt dense array đi kèm |
| Tái sử dụng ID | Cần chính sách rõ | Cũng cần chính sách rõ |
| Cập nhật sau swap-remove | Sửa `sparse[movedId]` | Sửa `map[movedId]` |

Ví dụ chỉ có 20.000 entity với ID lớn nhất hàng tỷ: cấp mảng theo `maxId` thường không hợp lý. Ngược lại, với ID dày trong khoảng vài trăm nghìn và truy vấn nhiều, sparse set có thể giảm overhead so với hash map. Đây là **giả thuyết hiệu năng cần đo**, không phải định luật cho mọi hệ.

## 11. ECS: các component của cùng entity có thể ở slot khác nhau

Trong **Entity–Component–System (ECS)**, mỗi loại component có thể có một kho dày đặc riêng:

~~~text
Position store:
  denseEntityIds = [101, 205, 307]
  Position slots = [  0,   1,   2]

Velocity store:
  denseEntityIds = [205, 307]
  Velocity slots = [  0,   1]

Health store:
  denseEntityIds = [101, 307, 409]
  Health slots   = [  0,   1,   2]
~~~

Entity `307` có thể ở:

~~~text
positionIndex[307] = 2
velocityIndex[307] = 1
healthIndex[307]   = 1
~~~

**Không được đọc `velocity[2]` chỉ vì `position[2]` thuộc entity 307.** Hai store có index riêng. Muốn xử lý entity có cả Position và Velocity, hệ thống phải join theo entity ID hoặc dùng một tổ chức archetype/chunk đặt các component cần thiết cạnh nhau.

### 11.1. Duyệt theo tập component nhỏ hơn

Một system cập nhật Position bằng Velocity có thể:

~~~text
for entityId in denseEntityIds của store nhỏ hơn:
    nếu entityId có trong store còn lại:
        p = positionIndex[entityId]
        v = velocityIndex[entityId]
        positionX[p] += velocityX[v] * dt
        positionY[p] += velocityY[v] * dt
~~~

Đây là phép **giao hai tập entity ID**. Khi mỗi store có map/sparse index, việc tra hiện diện có thể nhanh; khi nhiều hệ cần giao cùng các nhóm component mỗi khung, archetype/chunk có thể giảm số lần lookup và cải thiện locality.

Tuy nhiên, archetype cũng có chi phí chuyển entity giữa các nhóm khi thêm/xóa component. Cần xem entity thường xuyên thay đổi **giá trị component** hay thay đổi **sự hiện diện của component**.

## 12. AoS, SoA và tính cục bộ bộ nhớ

**Array of Structures (AoS)** nhóm các trường của cùng thực thể:

~~~text
Particle 101 = (x=1, y=2, vx=0.5, vy=0.0)
Particle 205 = (x=5, y=3, vx=0.0, vy=0.5)
Particle 307 = (x=2, y=4, vx=1.0, vy=0.0)
~~~

**Structure of Arrays (SoA)** nhóm cùng trường của nhiều thực thể:

~~~text
ids = [101, 205, 307]
xs  = [1.0, 5.0, 2.0]
ys  = [2.0, 3.0, 4.0]
vxs = [0.5, 0.0, 1.0]
vys = [0.0, 0.5, 0.0]
~~~

Trong Java, `List<ParticleRecord>` không bảo đảm các giá trị primitive của các record nằm liền nhau như mảng struct trong C. Dùng `double[]` tạo các cột primitive thực sự; vị trí và cách căn chỉnh các mảng vẫn do JVM quản lý.

| Mẫu truy cập | Biểu diễn có thể phù hợp |
| --- | --- |
| Đọc toàn bộ một thực thể | Record/AoS dễ hiểu |
| Tính toán một vài cột cho hàng triệu entity | SoA có thể thuận lợi |
| Tra entity theo ID | ID-to-index map hoặc sparse |
| Quét toàn bộ entity active | Dense array/list |
| Truy vấn giao nhiều component | Per-component index hoặc archetype |
| Xuất kết quả API | Record/snapshot có kiểu rõ ràng, không lộ mảng mutable |

`idToIndex.get(id)` có thể đòi hỏi truy cập bảng băm tương đối ngẫu nhiên; vì vậy dù mảng số được lưu dày đặc, **tra ngẫu nhiên liên tục theo ID vẫn có thể làm giảm locality**. Nếu công việc cho phép, gom các ID cần xử lý thành một batch, đổi thành index rồi duyệt theo thứ tự slot có thể cải thiện truy cập cache, nhưng chi phí gom/sắp xếp cũng phải được đo.

## 13. Xử lý theo lô và SIMD

Bước cập nhật hàng loạt không nhất thiết cần tra map:

~~~java
for (int i = 0; i < size; i++) {
    xs[i] += vxs[i] * dt;
    ys[i] += vys[i] * dt;
}
~~~

Vòng này duyệt `size` slot hợp lệ. Nếu các phép tính đồng dạng trên mảng primitive, compiler/JIT **có thể** tận dụng vectorization hoặc lệnh **SIMD** (*Single Instruction, Multiple Data*) trong những điều kiện phù hợp.

Nhưng không thể bảo đảm một vòng lặp dùng mảng, record hay hash map sẽ tự động được vector hóa. Các ràng buộc như thứ tự phép tính, nhánh điều kiện, truy cập gián tiếp, yêu cầu phát hiện tràn hoặc phụ thuộc giữa các bước có thể hạn chế tối ưu.

**Đánh giá hiệu năng nên tách ít nhất:**

- Chi phí lookup ID → slot.
- Chi phí thêm/xóa và cập nhật index.
- Chi phí quét batch trên từng kiểu biểu diễn.
- Chi phí cấp phát/GC và bộ nhớ sống.
- Chi phí chuyển đổi từ dữ liệu API/AoS sang SoA.
- Chi phí đồng bộ/snapshot nếu có nhiều luồng.
- Độ trễ toàn bộ pipeline, không chỉ thời gian một vòng cộng.

Việc tối ưu theo DOP là **thay biểu diễn phù hợp với thao tác thường gặp**, không phải tự động dùng mọi kỹ thuật cấp thấp.

## 14. Tính nhất quán khi nhiều luồng cùng truy cập

Kho `DenseParticles` ở mục 5 có mutable arrays và `HashMap`. Một luồng đọc có thể thấy index mới trong khi cột dữ liệu chưa được cập nhật hết, nếu luồng khác đang xóa/chuyển entity.

Các chiến lược hợp lệ gồm:

**Một writer sở hữu store.** Các nơi khác gửi lệnh hoặc đọc snapshot ở những ranh giới đã xác định; không tự ý mutate các mảng.

**Lock bao trùm cả map lẫn mảng.** Nếu dùng khóa, phải bảo vệ toàn bộ chuỗi thao tác liên quan đến tính nhất quán, không chỉ lời gọi `HashMap.get`.

**Immutable snapshot.** Sau khi xử lý batch, xuất bản một bản đọc ổn định. Nếu snapshot chỉ giữ tham chiếu đến mảng tiếp tục bị sửa thì **không phải snapshot bất biến**; cần sao chép hoặc quản lý vòng đời buffer đủ chặt.

**Version/generation.** Phát hiện cached slot có thể lỗi thời; bản thân phép kiểm tra không tạo ra tính nguyên tử nếu luồng ghi có thể xen giữa.

### 14.1. Thứ tự ghi và lỗi khi cập nhật nhiều cột

Một thao tác thêm/xóa có thể cần sửa `ids[]`, `xs[]`, `ys[]`, `vxs[]`, `vys[]`, map và `size`. Nếu lỗi giữa chừng, trạng thái có thể bị phá bất biến.

Vì vậy cần chuẩn bị đầu vào và capacity trước khi publish, giữ quyền sửa trong một owner, rồi xác định cách rollback hoặc commit nếu một bước có khả năng thất bại. Với workload đòi tính nguyên tử mạnh, có thể xây trạng thái kế tiếp trong workspace riêng trước khi đổi tham chiếu công khai.

**Đừng coi sự có mặt của map là cơ chế giao dịch.** Map chỉ là một cấu trúc chỉ mục; giao thức cập nhật và quyền sở hữu mới bảo vệ tính đúng đắn.

## 15. Những lỗi thiết kế thường gặp

**1. Dùng ID lớn trực tiếp làm chỉ số mảng.** Bộ nhớ thưa quá lớn hoặc truy cập vượt giới hạn. Cân nhắc map/sparse index theo miền ID.

**2. Swap-remove nhưng quên sửa map của entity được chuyển.** Tra ID trả slot cũ. Phải sửa cả dữ liệu dense và reverse mapping.

**3. Chỉ chuyển một cột.** `x[i]` và `y[i]` có thể thuộc hai thực thể khác nhau. Đóng gói việc di chuyển mọi cột trong một thao tác.

**4. Giữ slot lâu dài bên ngoài store.** Slot có thể đổi sau thêm/xóa/compact. Ưu tiên ID hoặc handle có vòng đời được thiết kế.

**5. Cho phép ID trùng mà không có chính sách.** `Map.put` ghi đè ánh xạ, để lại bản ghi mồ côi trong vùng active. Kiểm tra uniqueness hoặc chọn một mô hình multimap rõ ràng.

**6. Giả định slot Position cũng là slot Velocity trong ECS.** Hai component store có thứ tự riêng. Phải join theo ID hoặc dùng layout archetype phù hợp.

**7. Dùng sparse array theo ID có miền quá rộng.** Bộ nhớ tăng theo max ID, không theo số entity active.

**8. Cho rằng `HashMap` thread-safe.** Ngay cả map thread-safe cũng không tự làm đồng bộ nhiều cột. Cần bảo vệ cả đơn vị cập nhật logic.

**9. Nhầm layout index với địa chỉ bộ nhớ.** Slot là vị trí logic, không phải con trỏ ổn định có thể lưu hoặc truyền qua mạng.

**10. Tối ưu batch mà không đo chi phí tạo/chuyển index.** Chi phí chuyển dữ liệu và xử lý thiếu ID có thể lớn hơn phần tiết kiệm khi duyệt.

## 16. Bài tập thực hành

### 16.1. Bài tập 1 — Di chuyển slot bằng swap-remove

Cho trạng thái:

~~~text
ids = [11, 22, 33, 44, 55]
map = {11:0, 22:1, 33:2, 44:3, 55:4}
size = 5
~~~

Thực hiện:

1. Xóa `22` bằng swap-remove.
2. Xóa `11` bằng swap-remove.
3. Thêm `66` vào cuối.
4. Tra chỉ số của `44` và `66`.
5. Nêu một cached index đã không còn đúng.

**Gợi ý:**

~~~text
Sau xóa 22: [11, 55, 33, 44]
map: {11:0, 55:1, 33:2, 44:3}

Sau xóa 11: [44, 55, 33]
map: {44:0, 55:1, 33:2}

Sau thêm 66: [44, 55, 33, 66]
map: {44:0, 55:1, 33:2, 66:3}
~~~

Vậy `44` có slot mới `0`, `66` có slot `3`. Cache trước đó lưu `slot=3` cho `44` sẽ trỏ nhầm sang `66`.

### 16.2. Bài tập 2 — Map hay sparse set?

Hai tập dữ liệu:

~~~text
A: ID trong khoảng 0..999_999, có 800_000 entity active
B: ID rải từ 1 đến 2_000_000_000, có 20_000 entity active
~~~

Hãy so sánh dung lượng chỉ mục, chi phí lookup, khả năng mở rộng miền và độ phức tạp duyệt entity active. Nêu giải pháp sơ bộ rồi thiết kế benchmark xác thực.

**Gợi ý:** A có thể phù hợp với sparse array nếu ngân sách RAM đủ; B thường phù hợp hơn với hash map. Cả hai còn phụ thuộc kích thước phần tử, tần suất tra, số lần xóa và yêu cầu thứ tự.

### 16.3. Bài tập 3 — Truy vấn ECS

~~~text
Position IDs: [101, 205, 307]
Velocity IDs: [205, 307]
Health IDs:   [101, 307, 409]
~~~

Hãy xác định:

- Entity nào có cả Position và Velocity?
- Entity nào có cả Position và Health?
- Tại sao không thể lấy `velocity[2]` để xử lý `position[2]` của `307`?
- Khi xóa Velocity của `205` bằng swap-remove, index của `307` bên Velocity đổi thành gì?
- Nên duyệt store nào trước khi query giao Position và Velocity, và vì sao?

**Gợi ý:** giao Position/Velocity gồm `205` và `307`; giao Position/Health gồm `101` và `307`. Velocity của `307` ở slot `1` ban đầu, sau khi xóa `205` chuyển sang slot `0`. Thường duyệt tập có ít entity hơn rồi tra tập kia.

### 16.4. Bài tập 4 — Kiểm thử bất biến

Viết test cho `DenseParticles`:

1. Thêm một ID hợp lệ, tra đúng dữ liệu.
2. Thêm ID trùng, kiểm tra `size` không đổi và không ghi đè dữ liệu cũ.
3. Xóa ID không tồn tại, xác nhận trả `false` và dữ liệu khác giữ nguyên.
4. Xóa phần tử đầu, giữa và cuối; gọi `assertConsistent()` sau mỗi thao tác.
5. Thêm sau khi xóa và kiểm tra slot mới không làm mất entity còn sống.
6. Lưu snapshot `Particle`, gọi `advance`, xác nhận snapshot cũ vẫn giữ các giá trị đã chụp.
7. Kiểm tra `NaN`, `Infinity`, `dt` âm và ID không dương.
8. Thêm vượt capacity ban đầu và kiểm tra mọi cột vẫn thống nhất.

Thử mở rộng bằng *property-based testing*: phát sinh nhiều thao tác ngẫu nhiên, giữ một `Map<Long, Particle>` đơn giản làm mô hình tham chiếu rồi so sánh **tập ID và dữ liệu theo ID**, không so sánh slot vì slot có thể thay đổi.

## 17. Câu hỏi tự kiểm tra

1. Định danh logic, index và địa chỉ bộ nhớ khác nhau ở đâu?
2. Bất biến hai chiều nào giúp `idToIndex` và `ids[]` không lệch nhau?
3. Vì sao `data[id]` không phù hợp với ID rất lớn và thưa?
4. Khi thêm ID trùng, thao tác `Map.put` đơn thuần có thể gây lỗi gì?
5. Swap-remove khác shift-remove về thứ tự và độ phức tạp như thế nào?
6. Vì sao xóa phần tử cuối không được đưa ID đó trở lại map?
7. Stale index là gì, và vì sao version check không tự đồng bộ nhiều luồng?
8. Handle gồm stable slot và generation giúp phát hiện điều gì?
9. Khi dùng swap-remove, tại sao handle của entity được chuyển cũng cần được xem xét?
10. Sparse set khác hash map thế nào về miền ID và bộ nhớ?
11. Trong ECS, các component của cùng entity có luôn nằm ở cùng slot không?
12. Khi nào vòng lặp `for i in 0..size` có lợi về locality?
13. Vì sao việc trả mảng mutable nội bộ có thể phá hỏng hợp đồng dữ liệu?
14. Những chỉ số nào cần đo trước khi chọn SoA và ánh xạ ID-to-index?

## 18. Tổng kết

**ID logic** biểu diễn thực thể; **index** biểu diễn vị trí hiện tại của dữ liệu. Một ánh xạ **ID → index** cho phép giữ khóa ổn định ở API trong khi xử lý dữ liệu nội bộ bằng các mảng dày đặc.

Giá trị của kỹ thuật này đi cùng trách nhiệm duy trì bất biến: thêm, xóa, nén và di chuyển phải cập nhật **map, ID, các cột dữ liệu và số phần tử** nhất quán. Swap-remove giúp xóa nhanh nhưng làm thay đổi slot. Sparse set giúp tra trực tiếp khi miền ID phù hợp; stable slot và generation giúp phát hiện tham chiếu lỗi thời. Trong ECS, mỗi component store có thể có thứ tự riêng nên việc nối nhiều component vẫn phải dựa trên entity ID hoặc layout tương đương.

Theo tinh thần **Data Oriented Programming**, hãy tách hợp đồng định danh khỏi chi tiết bố trí, giữ mutation trong một chủ sở hữu rõ ràng, xuất snapshot ổn định khi cần chia sẻ và chọn hash map, sparse set, AoS, SoA, batch hay SIMD bằng **mẫu truy cập và phép đo hiệu năng thực tế**.
