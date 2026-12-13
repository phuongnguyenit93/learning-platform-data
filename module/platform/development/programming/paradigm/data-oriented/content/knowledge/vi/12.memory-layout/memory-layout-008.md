# Đồng bộ chỉ mục giữa các mảng khi thêm, xóa hoặc sắp xếp

Trong **Data Oriented Programming (DOP)**, dữ liệu có thể được lưu dưới dạng **Structure of Arrays (SoA)**: mỗi thuộc tính nằm trong một mảng riêng. Ví dụ một kho entity có các cột `ids[]`, `xs[]`, `ys[]`, `vxs[]`, `vys[]` và `scores[]`. Cách lưu này thuận lợi khi system chỉ cần quét một số cột bằng những vòng lặp liên tiếp, thay vì tải cả bản ghi cho mỗi bước tính.

Nhưng SoA có một hợp đồng thiết yếu: **mọi giá trị ở cùng chỉ số phải thuộc cùng một thực thể logic**. Nếu chỉ sort `scores[]`, quên di chuyển `xs[]` khi xóa, hoặc cập nhật map ID sai sau compact, chương trình có thể lặng lẽ gán tọa độ của thực thể này cho ID của thực thể khác. Lỗi có thể tồn tại rất lâu vì các mảng vẫn cùng kích thước và các giá trị vẫn đúng kiểu.

Bài thuộc chương **Bố trí bộ nhớ**. Ta sẽ học cách đồng bộ các cột khi **append, swap-remove, shift-remove, sort và compact**, dùng một phép hoán vị chung, giữ ID ổn định trước thay đổi vị trí, kiểm tra tính nhất quán và lựa chọn cách bố trí theo hiệu năng thực tế. Ví dụ dùng Java 17, có thể áp dụng nguyên lý cho C++, Rust, hệ thống ECS và bộ xử lý dữ liệu theo lô.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **định danh logic**, **chỉ số vị trí**, **bản ghi logic** và **địa chỉ bộ nhớ**.
2. Phát biểu bất biến về sự đồng bộ giữa các mảng cùng một SoA store.
3. Thêm một row mới mà mọi cột cùng nhận dữ liệu tại một chỉ số.
4. Xóa theo **swap-remove** hoặc **shift-remove**, sửa đúng ánh xạ ID → vị trí.
5. Sắp xếp bằng **một hoán vị chung**, không sort từng cột độc lập.
6. Phân biệt hoán vị `newToOld` và `oldToNew`, hiểu cách gather/scatter và làm mới chỉ mục.
7. Xác định khi nào cached slot bị lỗi thời, cần snapshot, version hoặc cơ chế đồng bộ.
8. Thiết kế test theo ID, đo chi phí cập nhật layout và đánh giá lợi ích AoS/SoA, ECS, batch/SIMD.

## 2. Một hàng logic, nhiều cột vật lý

Giả sử kho có bốn particle:

| Slot | ID | X | Y | Score |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 101 | 1.0 | 2.0 | 78 |
| 1 | 205 | 5.0 | 3.0 | 40 |
| 2 | 307 | 2.0 | 4.0 | 95 |
| 3 | 409 | 8.0 | 9.0 | 60 |

Biểu diễn SoA:

~~~text
slot       0     1     2     3
ids      [101,  205,  307,  409]
xs       [1.0,  5.0,  2.0,  8.0]
ys       [2.0,  3.0,  4.0,  9.0]
scores   [ 78,   40,   95,   60]
~~~

Row tại slot `2` chính là:

~~~text
Particle(id=307, x=2.0, y=4.0, score=95)
~~~

Có thể mô tả hàng logic:

~~~text
Row(i) = (ids[i], xs[i], ys[i], scores[i], ...)
~~~

Hợp đồng là các thành phần của `Row(i)` luôn thuộc **một entity**, không phải các giá trị độc lập chỉ tình cờ cùng vị trí.

### 2.1. Phân biệt ID và vị trí mảng

- **ID logic** như `307` định danh một entity trong miền.
- **Slot** như `2` là vị trí hiện tại trong một store.
- **Địa chỉ bộ nhớ** do runtime/quá trình cấp phát quyết định; không đồng nhất với ID hoặc slot.

Sau khi sort, `307` có thể chuyển từ slot `2` sang slot `3` mà vẫn giữ ID và thuộc tính. Vì thế một API lâu dài nên trao đổi **ID**, không coi slot là tham chiếu vĩnh viễn.

Để lookup theo ID, store có thể duy trì:

~~~text
idToIndex:
  101 -> 0
  205 -> 1
  307 -> 2
  409 -> 3
~~~

Sơ đồ:

~~~mermaid
flowchart LR
    A["Entity ID 307"] --> B["idToIndex[307] = 2"]
    B --> C["ids[2] = 307"]
    C --> D["xs[2], ys[2], scores[2]"]
~~~

## 3. Bất biến cần đúng trước và sau mọi thao tác

Giả sử tất cả cột có dung lượng `capacity` và vùng active là `[0,size)`.

Các điều kiện tối thiểu:

1. `0 <= size <= capacity`; mọi mảng đủ chỗ cho vùng `[0,size)`.
2. Mỗi slot active là **một bản ghi hoàn chỉnh** theo schema, không có cột bị dịch độc lập.
3. Không có ID trùng trong `ids[0..size)` nếu hợp đồng là mỗi ID định danh một row.
4. Với mọi `i` active: `idToIndex.get(ids[i]) == i`.
5. Với mọi cặp `id → i` trong map: `0 <= i < size` và `ids[i] == id`.
6. `idToIndex.size() == size` khi một entity có đúng một ID.
7. Giá trị trong mọi cột tuân theo bất biến kiểu và miền, ví dụ điểm và tọa độ hữu hạn.

Dưới dạng phương trình:

~~~text
idToIndex[ids[i]] = i                 mọi slot active
ids[idToIndex[id]] = id               mọi ID có trong map
~~~

**Độ dài mảng bằng nhau chưa đủ.** Nếu `ids[]` giữ thứ tự cũ trong khi `scores[]` đã sort, tất cả mảng có thể vẫn dài 4 nhưng dữ liệu đã sai.

### 3.1. Sai lầm điển hình: sort riêng cột điểm

~~~text
Trước:
ids      = [101, 205, 307]
scores   = [ 78,  40,  95]

Chỉ sort scores:
ids      = [101, 205, 307]
scores   = [ 40,  78,  95]
~~~

Bây giờ hệ thống cho rằng entity `101` có score `40`, mặc dù trước đó là `78`. Đây không chỉ là thay đổi thứ tự trình bày; đó là **đổi quan hệ giữa ID và dữ liệu**.

## 4. Các thao tác có ảnh hưởng đến layout

| Thao tác | Vị trí có thể đổi | Nghĩa vụ đồng bộ |
| --- | --- | --- |
| Append | Một slot cuối mới | Ghi mọi cột, map ID → slot, tăng size |
| Swap-remove | Slot bị xóa và slot cuối | Chuyển toàn bộ row cuối, sửa map |
| Shift-remove | Các slot phía sau | Dịch mọi cột, sửa nhiều entry map |
| Sort/reorder | Có thể mọi slot | Dùng cùng hoán vị cho tất cả cột |
| Compact | Tất cả phần tử còn sống có thể được gom | Dùng cùng danh sách row nguồn, rebuild index |
| Chỉ cập nhật `x[i]` | Không đổi slot | Không cần sửa map; phải đúng ID |

Phải phân biệt **đồng bộ hàng** (*row alignment*) và **thứ tự sort**. Cập nhật score của một entity sau sort có thể làm mất tính đã sắp xếp, nhưng các cột vẫn aligned vì thuộc tính mới vẫn gắn đúng ID.

## 5. Thêm phần tử: cùng một slot trên tất cả mảng

Giả sử `size=3` và cần thêm entity `502`:

~~~text
Trước:
slot     0    1    2    3
ids    [101, 205, 307, _]
xs     [1.0, 5.0, 2.0, _]
scores [ 78,  40,  95, _]

Append 502 vào slot=3:
ids    [101, 205, 307, 502]
xs     [1.0, 5.0, 2.0, 7.0]
scores [ 78,  40,  95,  60]
size=4
idToIndex[502]=3
~~~

Các bước:

1. Kiểm tra dữ liệu đầu vào, quy tắc ID và tính duy nhất.
2. Đảm bảo **mọi cột** có đủ capacity.
3. Lấy `index = size`.
4. Ghi mọi trường tại `index`.
5. Cập nhật map `idToIndex[id] = index`.
6. Công bố `size + 1` trong ranh giới sở hữu phù hợp.

Nếu `size` được tăng trước khi các cột đều sẵn sàng và có reader đồng thời, reader có thể thấy một hàng mới **được ghi dở**.

Thêm một ID đã tồn tại cần chính sách rõ: **từ chối**, **cập nhật row cũ (upsert)** hoặc **cấp ID mới**. Không được mặc nhiên `put` lại map cho slot mới, để lại slot cũ cùng ID nhưng không còn được tìm đúng theo map.

## 6. Xóa bằng swap-remove: giữ dữ liệu dày đặc

Trước khi xóa:

~~~text
slot      0    1    2    3
ids     [101, 205, 307, 409]
xs      [1.0, 5.0, 2.0, 8.0]
scores  [ 78,  40,  95,  60]
map     101:0,205:1,307:2,409:3
~~~

Xóa `205` ở slot `1`. Thay vì dịch toàn bộ những hàng sau đó, chuyển **row cuối** `409` từ slot `3` sang slot `1`:

~~~text
slot      0    1    2
ids     [101, 409, 307]
xs      [1.0, 8.0, 2.0]
scores  [ 78,  60,  95]
map     101:0,409:1,307:2
~~~

Quy trình:

1. Tìm vị trí cần xóa qua map.
2. Xóa ánh xạ của ID bị xóa.
3. Nếu đây **không** phải slot cuối, copy **mọi cột** từ slot cuối sang slot bị xóa.
4. Cập nhật map của entity cuối đã được chuyển.
5. Giảm size và xử lý vùng slot trống nếu cần.

Với số cột cố định, hash lookup/put kỳ vọng gần hằng số và không phải co capacity, swap-remove thường có chi phí kỳ vọng gần `O(1)`. **Đánh đổi:** nó không giữ thứ tự row.

### 6.1. Xóa chính phần tử cuối

Nếu `removeIndex == lastIndex`, không được cập nhật lại map của entity đang bị xóa. Chỉ cần xóa ánh xạ, xóa dữ liệu dư nếu muốn, rồi giảm size.

~~~java
if (removeIndex != lastIndex) {
    // copy tất cả cột từ lastIndex đến removeIndex
    // cập nhật map của movedId
}
~~~

Nếu bỏ điều kiện, ta có nguy cơ vô tình đưa ID vừa xóa trở lại map.

### 6.2. Quên một cột nghĩa là làm hỏng row

Khi bổ sung `temperature[]` vào một mô hình trước đó chỉ có `x/y/velocity`, phương thức swap-remove cũng phải di chuyển `temperature[last]` sang `temperature[removeIndex]`. Nếu không, mọi kiểm tra ánh xạ `ID → slot` vẫn có thể qua, nhưng dữ liệu nhiệt độ thuộc sai entity.

Đây là lý do thay đổi layout nên tập trung trong **một module sở hữu** các cột, có test theo ID, thay vì để nhiều system sửa trực tiếp từng mảng.

## 7. Xóa bằng shift-remove: giữ thứ tự

Khi thứ tự bản ghi là yêu cầu nghiệp vụ, có thể xóa bằng dịch chuyển:

~~~text
Trước:
ids     [101, 205, 307, 409]
scores  [ 78,  40,  95,  60]

Xóa 205, shift trái:
ids     [101, 307, 409]
scores  [ 78,  95,  60]
~~~

Phải dịch **tất cả cột** với cùng phạm vi, sau đó cập nhật map cho mọi entity bị dịch:

~~~text
idToIndex[307] = 1
idToIndex[409] = 2
~~~

Trong Java, có thể dùng `System.arraycopy`:

~~~java
int count = size - removeIndex - 1;

System.arraycopy(ids, removeIndex + 1, ids, removeIndex, count);
System.arraycopy(xs, removeIndex + 1, xs, removeIndex, count);
System.arraycopy(ys, removeIndex + 1, ys, removeIndex, count);
// Tương tự cho mọi cột còn lại.
~~~

`System.arraycopy` cho phép vùng copy chồng lấn trong cùng mảng theo hợp đồng. Nhưng nếu tham số bắt đầu, đích hoặc chiều dài khác nhau giữa các cột, row alignment sẽ bị phá.

| Chiến lược | Độ phức tạp xóa điển hình | Thứ tự |
| --- | --- | --- |
| Swap-remove | Kỳ vọng gần `O(1)` | Không bảo toàn |
| Shift-remove | `O(n)` trong trường hợp xấu | Giữ tương đối |
| Tombstone/free list | Có thể gần `O(1)` | Slot khác ít bị di chuyển | 
| Compact định kỳ | `O(n)` cho một lần compact | Phụ thuộc quy tắc chọn và thứ tự |

DOP khuyến khích chọn chiến lược **phù hợp với hợp đồng trước**, rồi đo tốc độ trong workload cụ thể.

## 8. Sắp xếp: chỉ một hoán vị cho mọi cột

Sort thay đổi vị trí của nhiều row, do đó cần xác định **một thứ tự row** rồi áp dụng nhất quán.

Dữ liệu ban đầu:

~~~text
oldIndex:    0     1     2     3
ids:       [101,  205,  307,  409]
scores:    [ 78,   40,   95,   60]
xs:        [1.0,  5.0,  2.0,  8.0]
~~~

Sort tăng dần theo score cần lấy các row cũ theo thứ tự `1, 3, 0, 2`:

~~~text
newIndex:       0   1   2   3
orderNewToOld:  1   3   0   2
~~~

Dùng cùng mảng `orderNewToOld`:

~~~text
new.ids[i]    = old.ids[orderNewToOld[i]]
new.scores[i] = old.scores[orderNewToOld[i]]
new.xs[i]     = old.xs[orderNewToOld[i]]
new.ys[i]     = old.ys[orderNewToOld[i]]
~~~

Kết quả:

~~~text
newIndex:    0     1     2     3
ids:       [205,  409,  101,  307]
scores:    [ 40,   60,   78,   95]
xs:        [5.0,  8.0,  1.0,  2.0]
~~~

Các row vẫn nguyên vẹn: `205` tiếp tục gắn với score `40` và x `5.0`. Điều thay đổi chỉ là **vị trí**.

### 8.1. Gather: new index → old index

Với `orderNewToOld[i]` chỉ vị trí cũ được chuyển đến vị trí mới `i`:

~~~text
for i = 0..n-1:
    source = orderNewToOld[i]
    newColumn[i] = oldColumn[source]
~~~

Dữ liệu đích được ghi liên tiếp; đây là cách đơn giản và dễ test. Nó cần buffer mới hoặc cơ chế xử lý alias để không ghi đè giá trị nguồn trước khi đã đọc.

### 8.2. Scatter: old index → new index

Hoán vị nghịch `oldToNew[j]` chỉ slot mới của row cũ `j`:

~~~text
orderNewToOld = [1, 3, 0, 2]
oldToNew      = [2, 0, 3, 1]
~~~

Công thức scatter:

~~~text
for j = 0..n-1:
    destination = oldToNew[j]
    newColumn[destination] = oldColumn[j]
~~~

Điều kiện nghịch:

~~~text
oldToNew[orderNewToOld[i]] == i
~~~

**Không được nhầm hai chiều ánh xạ**. Trên một số hoán vị đặc biệt, dùng nhầm hướng có thể tình cờ cho cùng kết quả; hãy test với hoán vị không tự nghịch đảo.

### 8.3. Hoán vị phải hợp lệ

Đối với `n` row, một hoán vị hợp lệ phải có đúng `n` phần tử, mỗi phần tử trong khoảng `[0,n)` và mỗi old index xuất hiện đúng một lần.

~~~text
Sai: [1, 1, 0]    // old row 1 được dùng hai lần; row 2 biến mất
Đúng: [2, 1, 0]
~~~

Nếu hệ dùng index sort có khả năng nhận giá trị từ ngoài hoặc qua nhiều bước, cần kiểm tra tính duy nhất và phạm vi của index để tránh mất hoặc nhân bản row.

## 9. Stable sort và xử lý các khóa bằng nhau

Hai entity có thể có score bằng nhau. Nếu chỉ sort theo score, thứ tự giữa chúng có thể phụ thuộc thứ tự đầu vào hoặc thuật toán.

**Stable sort** giữ thứ tự tương đối của các phần tử được comparator xem là bằng nhau. Nhưng nếu báo cáo phải cho kết quả không phụ thuộc thứ tự đầu vào, nên dùng **khóa phụ xác định**, chẳng hạn:

~~~text
sortKey = (score tăng dần, id tăng dần)
~~~

Khi score bằng nhau, ID quyết định thứ tự. Với ID duy nhất, không có hai entity khác nhau có cùng khóa đầy đủ `(score,id)`.

Ví dụ Java dùng `Integer[]` chứa **vị trí cũ**, không trực tiếp sort các cột:

~~~java
Integer[] order = new Integer[size];
for (int i = 0; i < size; i++) {
    order[i] = i;
}

Arrays.sort(order, (a, b) -> {
    int byScore = Double.compare(scores[a], scores[b]);
    return byScore != 0
            ? byScore
            : Long.compare(ids[a], ids[b]);
});
~~~

Sau khi sort `order`, mọi cột được gather theo cùng chỉ số cũ. Lưu ý `Arrays.sort(Object[], Comparator)` là ổn định đối với object array trong Java, nhưng nếu comparator có khóa phụ ID duy nhất, tính tái lập còn được quy định ngay tại comparator.

## 10. Java 17: chương trình hoàn chỉnh đồng bộ các cột

Ví dụ sau quản lý:

- `ids[]`: ID logic;
- `xs[]`, `ys[]`: tọa độ;
- `vxs[]`, `vys[]`: vận tốc;
- `scores[]`: khóa để sort;
- `idToIndex`: vị trí hiện tại theo ID.

Store được thiết kế **đơn luồng**, có vùng dữ liệu mutable thuộc một owner. Kết quả đọc `Particle` là record chứa primitive, không lộ mảng nội bộ.

Lưu thành `AlignedColumnsDemo.java` và chạy trên Java 17 trở lên.

~~~java
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

public final class AlignedColumnsDemo {
    private long[] ids = new long[4];
    private double[] xs = new double[4];
    private double[] ys = new double[4];
    private double[] vxs = new double[4];
    private double[] vys = new double[4];
    private double[] scores = new double[4];

    private Map<Long, Integer> idToIndex = new HashMap<>();
    private int size;

    public record Particle(
            long id, double x, double y,
            double vx, double vy, double score
    ) {}

    public int size() {
        return size;
    }

    private static void finite(double value, String field) {
        if (!Double.isFinite(value)) {
            throw new IllegalArgumentException(
                    field + " không hữu hạn"
            );
        }
    }

    private void ensureCapacity(int required) {
        if (required <= ids.length) return;

        int capacity = Math.max(
                required, Math.multiplyExact(ids.length, 2)
        );

        long[] newIds = Arrays.copyOf(ids, capacity);
        double[] newXs = Arrays.copyOf(xs, capacity);
        double[] newYs = Arrays.copyOf(ys, capacity);
        double[] newVxs = Arrays.copyOf(vxs, capacity);
        double[] newVys = Arrays.copyOf(vys, capacity);
        double[] newScores = Arrays.copyOf(scores, capacity);

        ids = newIds;
        xs = newXs;
        ys = newYs;
        vxs = newVxs;
        vys = newVys;
        scores = newScores;
    }

    public boolean add(
            long id, double x, double y,
            double vx, double vy, double score
    ) {
        if (id <= 0) {
            throw new IllegalArgumentException("ID phải dương");
        }
        finite(x, "x");
        finite(y, "y");
        finite(vx, "vx");
        finite(vy, "vy");
        finite(score, "score");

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
        scores[i] = score;

        idToIndex.put(id, i);
        size++;
        return true;
    }

    public Optional<Particle> get(long id) {
        Integer slot = idToIndex.get(id);
        if (slot == null) return Optional.empty();

        int i = slot;
        return Optional.of(new Particle(
                ids[i], xs[i], ys[i],
                vxs[i], vys[i], scores[i]
        ));
    }

    private void copyRow(int from, int to) {
        ids[to] = ids[from];
        xs[to] = xs[from];
        ys[to] = ys[from];
        vxs[to] = vxs[from];
        vys[to] = vys[from];
        scores[to] = scores[from];
    }

    private void clearRow(int i) {
        ids[i] = 0L;
        xs[i] = 0.0;
        ys[i] = 0.0;
        vxs[i] = 0.0;
        vys[i] = 0.0;
        scores[i] = 0.0;
    }

    // Xóa nhanh, không giữ thứ tự.
    public boolean removeSwap(long id) {
        Integer removed = idToIndex.remove(id);
        if (removed == null) return false;

        int i = removed;
        int last = size - 1;
        if (i != last) {
            long movedId = ids[last];
            copyRow(last, i);
            idToIndex.put(movedId, i);
        }

        clearRow(last);
        size--;
        return true;
    }

    // Xóa giữ thứ tự tương đối.
    public boolean removeShift(long id) {
        Integer removed = idToIndex.remove(id);
        if (removed == null) return false;

        int i = removed;
        int moved = size - i - 1;

        System.arraycopy(ids, i + 1, ids, i, moved);
        System.arraycopy(xs, i + 1, xs, i, moved);
        System.arraycopy(ys, i + 1, ys, i, moved);
        System.arraycopy(vxs, i + 1, vxs, i, moved);
        System.arraycopy(vys, i + 1, vys, i, moved);
        System.arraycopy(scores, i + 1, scores, i, moved);

        size--;
        clearRow(size);

        for (int j = i; j < size; j++) {
            idToIndex.put(ids[j], j);
        }
        return true;
    }

    public void sortByScoreAscending() {
        if (size < 2) return;

        // order[newIndex] = oldIndex.
        Integer[] order = new Integer[size];
        for (int i = 0; i < size; i++) order[i] = i;

        Arrays.sort(order, (a, b) -> {
            int c = Double.compare(scores[a], scores[b]);
            return c != 0 ? c : Long.compare(ids[a], ids[b]);
        });

        int capacity = ids.length;
        long[] newIds = new long[capacity];
        double[] newXs = new double[capacity];
        double[] newYs = new double[capacity];
        double[] newVxs = new double[capacity];
        double[] newVys = new double[capacity];
        double[] newScores = new double[capacity];
        Map<Long, Integer> newIndex = new HashMap<>();

        for (int i = 0; i < size; i++) {
            int old = order[i];
            newIds[i] = ids[old];
            newXs[i] = xs[old];
            newYs[i] = ys[old];
            newVxs[i] = vxs[old];
            newVys[i] = vys[old];
            newScores[i] = scores[old];
            newIndex.put(newIds[i], i);
        }

        // Công bố trong phạm vi owner đơn luồng.
        ids = newIds;
        xs = newXs;
        ys = newYs;
        vxs = newVxs;
        vys = newVys;
        scores = newScores;
        idToIndex = newIndex;
    }

    public void advance(double dt) {
        finite(dt, "dt");
        if (dt < 0) {
            throw new IllegalArgumentException("dt âm");
        }
        for (int i = 0; i < size; i++) {
            xs[i] += vxs[i] * dt;
            ys[i] += vys[i] * dt;
        }
    }

    public void assertConsistent() {
        if (size < 0 || size > ids.length
                || size > xs.length || size > ys.length
                || size > vxs.length || size > vys.length
                || size > scores.length) {
            throw new IllegalStateException("Sai miền index");
        }
        if (idToIndex.size() != size) {
            throw new IllegalStateException("Sai số ID");
        }

        Set<Long> seen = new HashSet<>();
        for (int i = 0; i < size; i++) {
            if (ids[i] <= 0 || !seen.add(ids[i])) {
                throw new IllegalStateException("ID trùng/không hợp lệ");
            }
            Integer mapped = idToIndex.get(ids[i]);
            if (mapped == null || mapped != i) {
                throw new IllegalStateException(
                        "Sai map ở slot " + i
                );
            }
        }
    }

    public static void main(String[] args) {
        AlignedColumnsDemo store = new AlignedColumnsDemo();

        store.add(101, 1, 2, 0.5, 0.0, 78);
        store.add(205, 5, 3, 0.0, 0.5, 40);
        store.add(307, 2, 4, 1.0, 0.0, 95);
        store.add(409, 8, 9, 0.0, 1.0, 60);

        Particle before = store.get(307).orElseThrow();
        store.removeSwap(205);
        store.add(502, 7, 1, 0.0, 0.0, 60);
        store.sortByScoreAscending();
        store.assertConsistent();

        // Sau sort: 409, 502, 101, 307.
        System.out.println(store.get(409).orElseThrow().score()); // 60.0
        System.out.println(store.get(307).orElseThrow().x()); // 2.0

        store.advance(2.0);
        System.out.println(store.get(307).orElseThrow().x()); // 4.0
        System.out.println(before.x()); // 2.0

        store.removeShift(502);
        store.assertConsistent();
        System.out.println(store.size()); // 3
    }
}
~~~

### 10.1. Những quyết định trong ví dụ

**`add`** dùng một slot cuối cho tất cả cột. **`removeSwap`** dùng một phương thức `copyRow` để tránh quên cột trong lúc di chuyển. **`removeShift`** dùng cùng phạm vi `arraycopy` cho mọi cột, rồi cập nhật lại map từ slot bị xóa đến cuối.

**`sortByScoreAscending`** không sort `scores[]` riêng. Nó sort **chỉ số cũ**, gather tất cả cột theo cùng `order[]` và tạo lại map từ `newIds[]`. Kết quả `get(id)` luôn ghép các giá trị của đúng entity, bất kể vị trí đã đổi.

**`get`** trả một record mới chứa primitive, nên snapshot đã đọc không thay đổi khi các mảng nội bộ tiếp tục được sửa. Điều này phù hợp với DOP: **vùng làm việc mutable có owner rõ**, còn ranh giới đọc xuất bản giá trị có hợp đồng rõ ràng.

### 10.2. Những giới hạn quan trọng

Chương trình là ví dụ **đơn luồng**; không có khóa bảo vệ các trường khi nhiều luồng cùng đọc/ghi. Các phương thức cũng không cam kết rollback nguyên tử trước mọi lỗi bất thường như thiếu bộ nhớ. Muốn đạt yêu cầu transactional/strong exception safety, cần giao thức chuẩn bị và commit phù hợp.

`advance` chấp nhận đầu vào hữu hạn nhưng phép nhân/cộng `double` vẫn có thể tạo vô cực nếu giá trị rất lớn. Nếu yêu cầu mọi tọa độ sau cập nhật đều hữu hạn, nên tính vào workspace tạm, kiểm tra toàn bộ rồi commit; nếu vừa cập nhật vừa phát hiện lỗi giữa vòng lặp, dữ liệu có thể bị cập nhật dở.

`assertConsistent` kiểm tra tính duy nhất và map hai chiều, nhưng **không thể tự chứng minh tọa độ thuộc đúng ID sau khi đã bị lệch từ trước** nếu không có mô hình tham chiếu. Đây là lý do test theo giá trị từng ID rất quan trọng.

## 11. Tính đúng đắn của sort không chỉ là index hợp lệ

Một phương thức sort có thể thoát mà không ném exception nhưng vẫn làm mất thông tin. Các thuộc tính cần kiểm tra:

- **Không mất hoặc nhân bản ID:** tập ID trước và sau bằng nhau.
- **Không đổi nội dung theo ID:** với mỗi ID, tất cả trường giữ nguyên nếu chỉ sort.
- **Thứ tự đúng:** khóa sort không giảm theo `(score,id)`.
- **Map đúng:** mọi ID trả về index mới, và `ids[index] == id`.
- **Kích thước không đổi:** `size` trước/sau bằng nhau.
- **Đầu ra không phụ thuộc trường không liên quan:** thay đổi `x` không nên làm đổi thứ tự nếu sort chỉ theo score và ID.

### 11.1. Mẫu kiểm tra theo ID

Giữ snapshot tham chiếu trước khi sort:

~~~text
beforeById[101] = (x=1.0, score=78)
beforeById[205] = (x=5.0, score=40)
beforeById[307] = (x=2.0, score=95)
beforeById[409] = (x=8.0, score=60)
~~~

Sau sort, đọc lại bằng ID và so giá trị; **không** đòi từng ID giữ nguyên slot. Nếu kết quả theo ID bị đổi nghĩa, sort đã làm hỏng row alignment.

### 11.2. Sửa khóa sort sau khi sắp xếp

Giả sử:

~~~text
scores = [40, 60, 78, 95]
ids    = [205,409,101,307]
~~~

Sau khi cập nhật score của `205` thành `100`:

~~~text
scores = [100,60,78,95]
ids    = [205,409,101,307]
~~~

Các cột vẫn **đồng bộ theo hàng**, nhưng **không còn sorted**. Hệ thống cần quy định khi nào sort lại, hoặc duy trì một index thứ cấp theo score mà không xáo trộn dữ liệu gốc.

## 12. Sort vật lý và sort một view chỉ số

Có hai phương án khác nhau:

**Sắp xếp vật lý:** di chuyển tất cả cột theo permutation. Vòng xử lý sau đó theo thứ tự mới có thể quét dữ liệu liên tục; nhưng phải copy nhiều cột, cập nhật map và vô hiệu hóa cached slot.

**Sắp xếp view:** chỉ giữ một mảng `order[]` và không di chuyển dữ liệu:

~~~text
Dữ liệu gốc:
slot     0   1   2   3
ids    101 205 307 409
score   78  40  95  60

order theo score tăng = [1,3,0,2]
~~~

Khi muốn hiển thị báo cáo:

~~~java
for (int index : order) {
    // Đọc ids[index], scores[index], ...
}
~~~

**Ưu điểm:** dữ liệu và map gốc không đổi, có thể giữ nhiều view theo nhiều cách sắp. **Đánh đổi:** truy cập theo `order[]` có thể gián tiếp hoặc không liên tiếp; view cũng lỗi thời khi store xóa/compact hoặc khóa sort thay đổi.

| Nhu cầu | Phương án đáng cân nhắc |
| --- | --- |
| Quét nhiều lần theo một thứ tự mới | Sort vật lý có thể bù chi phí copy |
| Chỉ một báo cáo cần thứ tự | Sort view thường dễ duy trì dữ liệu gốc |
| Nhiều kiểu sort cùng lúc | Các index/view riêng |
| Cập nhật row theo ID thường xuyên | Giữ bố trí gốc và index có thể hợp lý |
| Dữ liệu thay đổi liên tục | Đo chi phí rebuild/sửa view trước khi chọn |

## 13. Compact sau tombstone: chọn những hàng còn sống

Một số hệ xóa bằng cách đánh dấu slot trống:

~~~text
slot     0    1    2    3    4
ids    [101,205,307,409,502]
alive    T    F    T    F    T
~~~

Muốn nén các row còn sống:

~~~text
selectedOldIndices = [0,2,4]

newIds    = [101,307,502]
newScores = [ 78, 95, 60]
~~~

Đây là **gather trên một tập con**, khác với permutation đủ `n` phần tử. Các row bị xóa không có vị trí mới; `size` giảm còn 3. Sau compact cần dựng lại `idToIndex` từ các ID còn sống.

Nếu dùng `selectedOldIndices` cho `ids[]` mà dùng một danh sách khác cho `scores[]`, các cột lại lệch. **Mọi phép di chuyển trong SoA cần một nguồn lựa chọn row duy nhất.**

## 14. ID-to-index và cached slot

Một row có thể đổi slot sau swap-remove, shift-remove, sort hoặc compact. Nếu system A giữ:

~~~text
cachedSlotOf307 = 2
~~~

sau sort, `307` có thể nằm ở slot `3`. Dùng index `2` khi đó có thể đọc entity khác.

Cách phòng tránh:

1. Giữ **ID** lâu dài, không giữ slot khi layout có thể thay đổi.
2. Tra lại `idToIndex[id]` tại ranh giới cần sử dụng.
3. Nếu cache slot, gắn `layoutVersion` và vô hiệu hóa sau thay đổi layout.
4. Trong các pha xử lý không thay đổi layout, có thể giữ slot tạm với vòng đời rõ ràng.
5. Khi nhiều luồng, version check cần đi cùng đồng bộ; check rồi đọc mảng vẫn có race nếu writer xen vào.

Các hệ cần handle bền hơn có thể dùng **stable slot + generation** trỏ đến dense index. Khi row đổi dense index, bảng stable-slot-to-dense được cập nhật; handle ổn định không nhất thiết phải chứa chính dense index.

## 15. Đồng thời: nhiều mảng không phải một cập nhật nguyên tử

Một lỗi tinh vi: writer tạo các mảng mới rồi lần lượt gán trường:

~~~text
ids = newIds
xs = newXs
ys = newYs
scores = newScores
idToIndex = newIndex
~~~

Nếu reader không đồng bộ đang đọc, nó có thể nhìn thấy **ids mới với scores cũ**, dù writer nghĩ rằng mọi bước nằm trong cùng một phương thức. Các phép gán tham chiếu riêng rẽ **không tạo nguyên tử cho toàn bộ aggregate**.

### 15.1. Một writer và các pha xử lý

Một engine có thể chia thành các pha:

~~~text
Nhận command thêm/xóa
          |
          v
Cập nhật layout và index
          |
          v
Chạy các system không đổi layout
          |
          v
Xuất snapshot cho reader khác
~~~

Các pha cần có quy tắc ownership rõ. Nếu chỉ một writer sở hữu toàn bộ các cột và không có reader truy cập đồng thời trong lúc mutate, implementation đơn giản hơn.

### 15.2. Khóa toàn bộ kho

Nếu nhiều luồng cần đọc/ghi trực tiếp, có thể dùng lock bảo vệ **map, size và tất cả mảng** theo một đơn vị logic. Chỉ thay `HashMap` bằng `ConcurrentHashMap` không bảo vệ sự tương thích giữa index và dữ liệu của các cột.

### 15.3. Công bố một snapshot aggregate

Một chiến lược là xây một **đối tượng snapshot** chứa tất cả mảng và map của cùng phiên bản, rồi xuất bản một **tham chiếu snapshot** bằng `AtomicReference<Snapshot>` hoặc một cơ chế đồng bộ phù hợp.

~~~text
Snapshot v7 = {ids[], xs[], scores[], idToIndex}
                  |
                  | xây dữ liệu mới riêng
                  v
Snapshot v8 = {newIds[], newXs[], newScores[], newIndex}

Publish một tham chiếu v8
Reader cũ giữ v7; reader mới có thể lấy v8
~~~

Điều kiện quan trọng: mảng/map trong mỗi snapshot **không được mutate sau khi đã công bố**. Nếu writer tái sử dụng buffer cũ khi reader còn giữ nó, snapshot không còn ổn định. Double buffering chỉ an toàn khi quyền sở hữu và vòng đời buffer được quản lý.

## 16. ECS: chỉ các cột trong cùng store mới chia sẻ slot

Trong **Entity–Component–System**, các loại component có thể có dense store khác nhau:

~~~text
Position store:
  ids = [101,205,307]
  xs  = [1.0,5.0,2.0]

Velocity store:
  ids = [205,307]
  vx  = [0.5,1.0]
~~~

Entity `307` có Position slot `2` nhưng Velocity slot `1`. Không được mặc định dùng `velocity[2]` chỉ vì `position[2]` là của `307`.

Đúng là:

~~~text
p = positionIndex[307]
v = velocityIndex[307]

positionX[p] += velocityX[v] * dt
~~~

Mỗi component store chịu trách nhiệm đồng bộ **các cột thuộc store đó**. Giữa các store, quan hệ được nối bằng **entity ID** hoặc được tổ chức qua archetype/chunk với hợp đồng riêng.

Khi entity chuyển archetype do thêm/xóa component, phải chuyển các dữ liệu cần giữ, sửa ánh xạ ID → archetype/slot và xử lý các slot trống ở nhóm cũ. Đây là một dạng thay đổi layout có phạm vi lớn hơn chỉ sort một mảng.

## 17. Locality, batch và SIMD phụ thuộc layout đúng

Với kho aligned, system có thể quét:

~~~java
for (int i = 0; i < size; i++) {
    xs[i] += vxs[i] * dt;
    ys[i] += vys[i] * dt;
}
~~~

Các cột số có truy cập liên tiếp, thuận lợi cho cache, prefetch và có thể tạo điều kiện vectorization/SIMD tùy compiler và phần cứng. Nhưng không có bảo đảm rằng JVM sẽ tự động sinh SIMD cho mọi loop.

DOP đặt câu hỏi:

- System chủ yếu **quét cả tập** hay **tra từng ID ngẫu nhiên**?
- Cần mấy cột trong một phép tính?
- Có bao nhiêu thao tác thêm/xóa/sort mỗi giây?
- Có cần giữ thứ tự bản ghi qua nhiều pha không?
- Việc sort hoặc compact có cải thiện locality đủ để bù chi phí di chuyển không?
- Cần đồng bộ giữa nhiều luồng hay có thể dùng một writer?

Một layout tối ưu cho quét batch có thể kém thuận lợi cho truy cập ngẫu nhiên theo ID. Nếu sort lại mỗi frame, chi phí sort `O(n log n)` có thể áp đảo lợi ích của loop số học.

### 17.1. Những phép đo nên tách riêng

| Workload | Phần cần đo |
| --- | --- |
| Append nhiều row | Grow capacity, copy mọi cột, cập nhật map |
| Xóa thường xuyên | Swap-remove so với shift-remove |
| Sort theo score | Sort index, gather các cột, rebuild map |
| Quét số lớn | Cache locality và số lần đọc dữ liệu |
| Tra ID ngẫu nhiên | Hash/index overhead, truy cập không liên tiếp |
| Sort view | Chi phí index phụ và truy cập gián tiếp |
| Nhiều reader | Snapshot, copy, lock hoặc đồng bộ |
| Chuỗi thao tác hoàn chỉnh | Tổng độ trễ và tổng cấp phát/GC |

Không kết luận từ một microbenchmark riêng lẻ rằng toàn bộ ứng dụng sẽ nhanh hơn. Đo với số phần tử, phân bố ID, tần suất cập nhật và kích thước batch đại diện.

## 18. Kiểm thử tính đồng bộ theo giá trị từng ID

`assertConsistent()` có thể xác minh map và phạm vi index, nhưng không thể chứng minh các cột không từng bị xáo trộn sai. Vì vậy cần test **ngữ nghĩa bản ghi**, không chỉ cấu trúc mảng.

### 18.1. Các test quan trọng

1. Append vài bản ghi, đọc lại mọi giá trị qua ID.
2. Append ID trùng, kiểm tra không tăng size và không sửa row cũ.
3. Xóa đầu/giữa/cuối bằng swap-remove, kiểm tra ID còn sống và đủ cột.
4. Xóa đầu/giữa/cuối bằng shift-remove, xác nhận thứ tự tương đối được giữ.
5. Sort và xác nhận điểm tăng dần, khóa phụ ID hoạt động.
6. Sau sort, xác nhận **mọi row theo ID vẫn có dữ liệu cũ**.
7. Thử hai row có score bằng nhau.
8. Test kho rỗng, một phần tử và ID không tồn tại.
9. Thêm đủ row để vượt capacity ban đầu.
10. Đọc snapshot record trước khi update/sort và xác nhận snapshot cũ không đổi.

### 18.2. Mô hình tham chiếu để bắt lỗi lệch cột

Dùng `Map<Long, Particle>` đơn giản làm mô hình chuẩn.

~~~text
Trước sort:
  expected[101] = (x=1.0, score=78)
  expected[205] = (x=5.0, score=40)
  expected[307] = (x=2.0, score=95)

Sau sort:
  store.get(101) phải bằng expected[101]
  store.get(205) phải bằng expected[205]
  store.get(307) phải bằng expected[307]
~~~

Không so sánh slot trước/sau vì slot được phép đổi. So sánh **tập ID và giá trị mọi trường theo ID** sẽ phát hiện lỗi ghép score của entity A với tọa độ entity B.

### 18.3. Property-based testing

Sinh chuỗi thao tác ngẫu nhiên:

~~~text
Add(id, particle)
RemoveSwap(id)
RemoveShift(id)
Sort()
Advance(dt)
Get(id)
~~~

Sau mỗi thao tác, kiểm tra:

- Không có ID trùng.
- Số row bằng số ID trong map.
- Map hai chiều đúng.
- Dữ liệu theo ID khớp mô hình tham chiếu.
- Sort không tạo/mất entity.
- Xóa không thay đổi thuộc tính của entity còn sống.
- Không truy cập ngoài vùng active.

Nếu giá trị floating-point được cập nhật, cần định nghĩa cách so sánh theo hợp đồng số học; với test hoán vị thuần túy, giá trị được copy nguyên nên có thể so trực tiếp.

## 19. Những sai lầm thường gặp

**Sai lầm 1 — Sort từng cột độc lập.** Phá quan hệ giữa ID và thuộc tính. Dùng một permutation chung.

**Sai lầm 2 — Thêm một cột nhưng không cập nhật hàm remove/sort.** Một trường mới dễ bị quên. Tập trung thay đổi layout trong một owner.

**Sai lầm 3 — Swap-remove quên sửa map của phần tử cuối.** Tra ID có thể trỏ slot cũ hoặc row khác.

**Sai lầm 4 — Shift-remove chỉ sửa một entry map.** Mọi row bị dịch cần index mới.

**Sai lầm 5 — Dùng nhầm `oldToNew` và `newToOld`.** Hoán vị sai có thể tạo kết quả khó phát hiện. Ghi rõ chiều và kiểm tra nghịch đảo.

**Sai lầm 6 — Sort theo score rồi sửa score nhưng vẫn giả định dữ liệu sorted.** Alignment và sortedness là hai bất biến khác nhau.

**Sai lầm 7 — Giữ cached index qua thao tác đổi layout.** Dùng ID, tra lại hoặc vô hiệu hóa cache theo version.

**Sai lầm 8 — Đồng nhất slot của hai component store ECS.** Mỗi store có index riêng; join theo entity ID.

**Sai lầm 9 — Dùng map thread-safe rồi cho rằng toàn bộ SoA thread-safe.** Cần bảo vệ mọi cột và size theo một đơn vị logic.

**Sai lầm 10 — Cho rằng gán nhiều mảng mới là publish nguyên tử.** Reader có thể thấy phiên bản trộn nếu thiếu đồng bộ.

**Sai lầm 11 — Chỉ đo thời gian scan.** Phải tính cả chi phí sort/copy/GC và duy trì chỉ mục.

**Sai lầm 12 — Test chỉ so số row.** Kích thước đúng không chứng minh score, x, y vẫn thuộc đúng ID.

## 20. Bài tập thực hành

### 20.1. Bài 1 — Xóa và đồng bộ tất cả cột

Ban đầu:

~~~text
ids     [11,22,33,44,55]
xs      [ 1, 2, 3, 4, 5]
scores  [50,70,40,90,60]
map     {11:0,22:1,33:2,44:3,55:4}
~~~

Thực hiện:

1. Xóa `22` bằng swap-remove.
2. Xóa `11` bằng shift-remove trên kết quả bước 1.
3. Viết lại mọi mảng và map sau từng bước.
4. Nêu những cached slot không còn đúng.

**Gợi ý:**

~~~text
Sau swap-remove 22:
ids     [11,55,33,44]
xs      [ 1, 5, 3, 4]
scores  [50,60,40,90]
map     {11:0,55:1,33:2,44:3}

Sau shift-remove 11:
ids     [55,33,44]
xs      [ 5, 3, 4]
scores  [60,40,90]
map     {55:0,33:1,44:2}
~~~

### 20.2. Bài 2 — Hoán vị và ánh xạ nghịch

Dữ liệu:

~~~text
ids     [A,B,C,D]
scores  [8,3,8,5]
xs      [1,2,3,4]
~~~

Sort tăng dần theo `(score,id)` với thứ tự ID chữ cái.

Hãy tìm `newToOld`, `oldToNew` và cả ba cột sau sort. Kiểm tra `oldToNew[newToOld[i]] == i` với mọi `i`.

**Gợi ý:**

~~~text
newToOld = [1,3,0,2]
oldToNew = [2,0,3,1]

ids     [B,D,A,C]
scores  [3,5,8,8]
xs      [2,4,1,3]
~~~

### 20.3. Bài 3 — Sort vật lý hay chỉ sort view?

Có 2 triệu entity, 10 cột số. Mỗi giây có 50.000 lần cập nhật theo ID, nhưng mỗi phút chỉ có một báo cáo sort theo score.

So sánh:

- Sort lại mọi cột sau mỗi batch cập nhật.
- Giữ dữ liệu gốc, tạo `order[]` khi báo cáo.
- Duy trì index thứ cấp theo score.

Đề xuất benchmark gồm chi phí tạo/chỉnh index, bộ nhớ, thời gian scan và độ trễ cập nhật. Chọn phương án từ **tổng workload**, không chỉ từ chi phí một lần sort.

### 20.4. Bài 4 — ECS và slot không đồng nhất

~~~text
Position:
  ids  [101,205,307]
  xs   [1.0,2.0,3.0]

Velocity:
  ids  [307,205]
  vxs  [0.5,1.5]
~~~

1. Velocity của entity `205` ở slot mấy?
2. Có được dùng Position slot của `205` để đọc Velocity không?
3. Nếu xóa Position của `307`, phải sửa mapping nào?
4. Việc xóa Position có buộc xóa Velocity không?

**Gợi ý:** Velocity của `205` ở slot `1`, nhưng nguyên tắc là phải tra đúng map của mỗi store. Xóa `307` ở cuối Position chỉ làm thay đổi Position store; chính sách xóa component khác phải được định nghĩa riêng.

### 20.5. Bài 5 — Viết test bất biến

Viết một test lấy snapshot `Map<ID, Particle>` trước khi sort, gọi sort, rồi so map theo ID trước/sau. Sau đó xóa một entity và xác nhận các entity khác giữ nguyên thuộc tính; cuối cùng thêm entity mới, lặp lại kiểm tra.

Tự mở rộng test bằng chuỗi thao tác ngẫu nhiên và `assertConsistent()`. Mục tiêu là chứng minh **đổi bố trí không đổi nghĩa dữ liệu**.

## 21. Câu hỏi tự kiểm tra

1. Vì sao hai mảng có cùng chiều dài vẫn có thể bị lệch hàng?
2. Bất biến nào gắn `ids[i]` với `xs[i]` và `scores[i]`?
3. Khi append, vì sao phải ghi cùng slot trên mọi cột?
4. Swap-remove di chuyển row nào và sửa map của ID nào?
5. Shift-remove giữ thứ tự nhưng phải sửa những ánh xạ nào?
6. Vì sao chỉ sort `scores[]` là sai?
7. `newToOld` và `oldToNew` khác nhau thế nào?
8. Hoán vị có index lặp sẽ gây hiện tượng gì?
9. Stable sort khác việc có khóa phụ ID ra sao?
10. Sau khi đổi score, alignment và sortedness thay đổi thế nào?
11. Khi nào chỉ sort view có lợi hơn hoán vị vật lý?
12. Vì sao cached slot lỗi thời sau sort hoặc compact?
13. Tại sao `ConcurrentHashMap` không giải quyết tính nhất quán của nhiều cột?
14. Trong ECS, vì sao các component của cùng entity có thể ở index khác nhau?
15. Muốn chứng minh một sort đúng, nên so sánh dữ liệu theo **ID** hay theo **slot**?

## 22. Tổng kết

**Đồng bộ chỉ mục giữa các mảng** là điều kiện cốt lõi của SoA: mỗi row logic được chia thành nhiều cột nhưng các giá trị cùng slot luôn phải thuộc **cùng thực thể**. Khi thêm, xóa, sort hoặc compact, mọi cột phải được cập nhật đồng nhất với ID và chỉ mục dẫn đến row.

Với **append**, ghi cùng một slot trên mọi cột; với **swap-remove**, chuyển toàn bộ row cuối rồi sửa map; với **shift-remove**, dịch mọi cột và sửa các index bị ảnh hưởng. Với **sort**, dùng một hoán vị chung, áp dụng cho tất cả cột, hoặc chỉ sort view nếu phù hợp mẫu truy cập. Không xem cached slot là định danh bất biến, và không để reader thấy các cột thuộc nhiều phiên bản khác nhau.

Theo tư duy **Data Oriented Programming**, hãy mô tả hợp đồng và quyền sở hữu dữ liệu rõ ràng, kiểm thử tương đương **theo ID thay vì theo slot**, rồi mới tối ưu locality, batch, ECS hay SIMD dựa trên **mẫu truy cập, chi phí duy trì layout và phép đo hiệu năng thực tế**.
