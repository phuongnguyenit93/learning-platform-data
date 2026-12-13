# Duy trì nhiều mảng đồng bộ chỉ mục trong bố trí theo cột

Trong **Data-Oriented Programming (DOP)**, dữ liệu thường được tổ chức theo cách phù hợp với phép xử lý. Một lựa chọn phổ biến là **Structure of Arrays (SoA)**: thay vì lưu một object cho mỗi bản ghi, ta lưu mỗi trường trong một mảng riêng. Ví dụ, dữ liệu đo lường có thể được lưu thành `entityId[]`, `timestamp[]`, `value[]` và `present[]`. Khi một phép tính chỉ cần cột `value[]`, nó có thể duyệt liên tục mà không phải đọc các trường khác.

Đổi lại, các mảng phải luôn mô tả **cùng một tập bản ghi theo cùng một thứ tự hàng**. Nếu sắp xếp `timestamp[]` mà quên sắp xếp `value[]`, một giá trị có thể bị ghép với sai entity. Nếu xóa một hàng khỏi `entityId[]` nhưng không xóa cùng hàng ở những cột khác, dữ liệu mất tính nhất quán dù từng mảng riêng lẻ vẫn hợp lệ về kiểu và kích thước.

Bài thuộc chương **Java và JVM** của module `DATA_ORIENTED_PROGRAMMING`. Tư duy lấy dữ liệu làm trung tâm giúp biểu diễn rõ hợp đồng, giảm trạng thái biến đổi chia sẻ và tách xử lý khỏi mô hình dữ liệu. Khi dùng bố trí theo cột để cải thiện tính cục bộ, ECS, xử lý theo lô hoặc SIMD, ta cần một quy tắc rõ ràng để **duy trì đồng bộ chỉ mục qua mọi thao tác vòng đời dữ liệu**.

Sau bài học, bạn có thể:

1. Giải thích invariant “cùng chỉ số nghĩa là cùng bản ghi” trong SoA.
2. Phân biệt **ID nghiệp vụ ổn định** với **chỉ số hàng vật lý** trong mảng.
3. Cập nhật nhiều cột đúng cách khi append, sửa, xóa, hoán vị, sắp xếp, lọc và compact.
4. Giữ đúng trạng thái thiếu khi dùng validity column hoặc bitmap.
5. Thiết kế một lớp Java 17 đóng gói các mảng để tránh caller sửa lệch cột.
6. Cân nhắc chi phí copy, index map, đồng bộ và snapshot khi có nhiều luồng.

## 1. Bố trí theo cột và invariant đồng bộ

Giả sử có ba bản ghi:

```text
entityId[]  = [101, 102, 103]
timestamp[] = [1000, 1001, 1002]
value[]     = [12.5,   0,   8.0]
present[]   = [true, false, true]

row 0 -> (101, 1000, 12.5, true)
row 1 -> (102, 1001,    0, false)
row 2 -> (103, 1002,  8.0, true)
```

**Invariant cốt lõi:** tại mọi chỉ số `i` trong miền dữ liệu đang sử dụng, tất cả cột đều thuộc cùng một bản ghi logic:

\[
row(i) = (entityId[i], timestamp[i], value[i], present[i])
\]

Nếu số hàng đang dùng là `size`, mọi cột phải có ít nhất `size` phần tử có thể truy cập. Các phần tử từ `0` đến `size - 1` phải được đồng bộ; phần capacity dư ở cuối không thuộc dữ liệu logic.

### 1.1. Cùng chỉ số không có nghĩa là cùng ý nghĩa kiểu dữ liệu

Mỗi cột có kiểu và hợp đồng riêng:

| Cột | Kiểu ví dụ | Hợp đồng |
| --- | --- | --- |
| `entityId[]` | `int[]` hoặc `long[]` | ID logic ổn định, duy nhất trong phạm vi được quy định. |
| `timestamp[]` | `long[]` | Thời điểm cùng đơn vị, ví dụ epoch milliseconds. |
| `value[]` | `double[]` | Giá trị đo; chỉ có ý nghĩa khi `present[i]` là true. |
| `present[]` | `boolean[]` hoặc bitmap | Phân biệt “không có dữ liệu” với giá trị bằng 0. |

`value[i] == 0` không đủ để kết luận thiếu dữ liệu. Nếu `present[i] == false`, ô số có thể chứa giá trị mặc định hoặc giá trị không có ý nghĩa; nếu `present[i] == true`, số 0 có thể là một phép đo hợp lệ.

### 1.2. Độ dài bằng nhau là điều kiện cần, chưa phải điều kiện đủ

Nếu cả bốn mảng đều dài 100.000, điều đó chưa chứng minh hàng thứ 20.000 ở mỗi cột cùng thuộc một entity. Các mảng có thể đã bị sắp xếp theo thứ tự khác nhau nhưng tình cờ vẫn có cùng độ dài.

Vì vậy, hợp đồng cần giữ cả:

- **Cùng miền hàng:** `0 <= i < size`.
- **Cùng ánh xạ hàng:** mọi cột dùng cùng một phép hoán vị hoặc phép lọc.
- **Cùng vòng đời:** append/remove/compact cập nhật mọi cột như một thao tác logic.
- **Cùng phiên bản:** consumer không đọc một cột từ trạng thái cũ và cột khác từ trạng thái mới.
- **Cùng quyền sở hữu:** code bên ngoài không được sửa trực tiếp một mảng riêng lẻ nếu việc đó có thể phá invariant.

## 2. ID ổn định khác với row index

Đây là một trong những phân biệt quan trọng nhất khi dùng SoA.

- **ID logic** nhận diện entity/bản ghi qua thời gian. Ví dụ `entityId = 103` vẫn là entity 103 sau khi dữ liệu được sắp xếp lại.
- **Row index** là vị trí hiện tại của bản ghi trong các mảng. Sau sort, filter hoặc compaction, row index có thể thay đổi.

Ví dụ:

```text
Trước reorder:
row:       0    1    2
entityId: 101  102  103

Sau reorder theo timestamp giảm dần:
row:       0    1    2
entityId: 103  102  101
```

Entity 103 vẫn là entity 103; chỉ vị trí vật lý thay đổi. Không nên dùng row index như một ID tồn tại lâu dài nếu các thao tác reorder/remove có thể xảy ra.

### 2.1. Khi nào cần bảng ánh xạ ID → row?

Nếu thường xuyên tìm một entity theo ID, có thể duy trì index phụ:

`rowById: entityId -> rowIndex`

Khi append, thêm cặp ID/row. Khi swap-remove, cập nhật row của entity vừa chuyển vào chỗ trống. Khi stable remove hoặc reorder, cập nhật những row bị dịch chuyển. Index phụ tăng tốc lookup nhưng cũng là một cấu trúc phải duy trì đồng bộ.

| Chiến lược | Chi phí tìm ID | Chi phí sau reorder/remove |
| --- | --- | --- |
| Quét `entityId[]` | `O(N)` | Không cần index phụ. |
| `HashMap<ID, row>` | Trung bình gần `O(1)` | Phải cập nhật map cho các row bị dịch chuyển. |
| ID chứa slot/generation + sparse index | Có thể tra theo slot nhanh | Cần xử lý generation và slot tái sử dụng. |

Không tạo `HashMap` chỉ vì “lookup nhanh hơn” nếu chương trình hầu như chỉ quét tuần tự. Nó tiêu tốn bộ nhớ, allocation và thêm invariant. Hãy dựa vào tần suất truy vấn ID để chọn.

### 2.2. Handle có generation trong hệ thống entity

Trong ECS, ID có thể gồm `index` và `generation`. Khi slot được tái sử dụng, generation tăng để handle cũ không vô tình trỏ đến entity mới. Row index trong SoA vẫn là vị trí vật lý; nó không thay thế handle logic. Nếu bảng ánh xạ đổi row, handle ổn định vẫn cần tra đến vị trí hiện tại.

## 3. Mô hình hóa SoA an toàn trong Java

Java không có cú pháp SoA tự động cho một record. Với:

```java
record Measurement(int entityId, long timestamp, double value) {}
Measurement[] rows = new Measurement[100_000];
```

Trong Java 17 thông thường, `Measurement[]` là mảng tham chiếu tới các object `Measurement`; nó không tự trở thành một vùng chứa mọi `entityId`, rồi mọi `timestamp`, rồi mọi `value` liên tục. Nếu cần các cột primitive, phải tổ chức chúng rõ ràng:

```java
int[] entityIds = new int[100_000];
long[] timestamps = new long[100_000];
double[] values = new double[100_000];
boolean[] present = new boolean[100_000];
```

### 3.1. Đóng gói các cột trong một abstraction

Không nên đưa bốn mảng mutable cho nhiều module cùng sửa:

```java
// Dễ phá invariant:
public int[] entityIds;
public long[] timestamps;
public double[] values;
public boolean[] present;
```

Một module có thể sort riêng `timestamps`, một module khác xóa riêng `values`. Tốt hơn là đóng gói mảng thành một kiểu có API thao tác theo **hàng logic**: `append`, `removeAt`, `reorder`, `readingAt`, `findRowById`. Mảng bên trong chỉ được truy cập qua abstraction sở hữu invariant.

### 3.2. Capacity khác size

Các mảng thường có capacity lớn hơn số hàng hiện tại để giảm số lần cấp phát:

```text
capacity = 8
size     = 5

index:      0  1  2  3  4 | 5  6  7
logical:    [ hàng đang dùng ] [ capacity dư ]
```

Chỉ các hàng từ `0` đến `size - 1` thuộc dữ liệu. Mọi vòng lặp nghiệp vụ phải dừng ở `size`, không phải `array.length`. Nếu append, phải bảo đảm tất cả cột đều đủ capacity trước khi tăng `size`.

### 3.3. Giá trị thiếu: boolean column hay bitmap?

Hai cách phổ biến:

- `boolean[] present`: dễ đọc, mỗi hàng có một cờ; kích thước vật lý thực tế phụ thuộc JVM nhưng thường đơn giản để thao tác.
- `BitSet` hoặc `long[]` bitmap: nén nhiều cờ vào bit, có thể tiết kiệm bộ nhớ; đổi lại thao tác xóa, dịch hàng và hoán vị phức tạp hơn.

Khi reorder, validity flag phải được áp dụng cùng permutation với các cột số. Khi remove, bit của hàng bị xóa phải được dịch/compact cùng dữ liệu. Không được để `value[i]` mới đi cùng `present[i]` cũ.

## 4. Các thao tác làm thay đổi hàng phải cập nhật tất cả cột

### 4.1. Append

Append một bản ghi logic là append vào **mọi cột** tại cùng chỉ số `size`, sau đó mới tăng `size`:

```text
row = size
entityId[row]  = id
timestamp[row] = time
value[row]     = reading hoặc giá trị mặc định
present[row]   = reading có tồn tại hay không
size = size + 1
```

Thứ tự này quan trọng: nếu tăng `size` trước rồi một phép ghi thất bại, consumer có thể nhìn thấy một hàng chưa hoàn chỉnh. Trước khi ghi, validate dữ liệu và mở rộng capacity cho tất cả mảng.

### 4.2. Sửa một trường

Nếu chỉ sửa `value[row]`, các cột khác không cần di chuyển, nhưng trạng thái hiện diện cũng phải được cập nhật theo cùng thao tác:

- Giá trị mới là `null`/thiếu: ghi giá trị mặc định và đặt `present[row] = false`.
- Giá trị mới là số 0: ghi 0 và đặt `present[row] = true`.
- Giá trị mới là số khác: ghi số và đặt `present[row] = true`.

Không công bố hai bước này cho reader đồng thời nếu chúng có thể quan sát trạng thái giữa chừng. Dùng lock hoặc snapshot/publication phù hợp.

### 4.3. Stable remove

Xóa hàng `r` nhưng giữ nguyên thứ tự tương đối của các hàng còn lại:

```text
Trước:
ids   = [101, 102, 103, 104]
value = [  1,   2,   3,   4]

remove row 1:
ids   = [101, 103, 104]
value = [  1,   3,   4]
```

Mỗi cột phải dịch trái cùng một đoạn. Chi phí là `O(N-r)` cho mỗi cột. Nếu lặp lại `removeAt` nhiều lần trong một batch lớn, tổng số phần tử phải dịch có thể rất lớn.

### 4.4. Swap-remove

Nếu thứ tự hàng không quan trọng, có thể chép hàng cuối vào vị trí bị xóa rồi giảm `size`:

```text
Trước:
ids   = [101, 102, 103, 104]
value = [  1,   2,   3,   4]

remove row 1 bằng swap-remove:
ids   = [101, 104, 103]
value = [  1,   4,   3]
```

Thao tác có thể là `O(1)` với số cột cố định, nhưng **thay đổi thứ tự**. Mọi index phụ `ID -> row` phải cập nhật row của entity cuối vừa được chuyển vào. Không dùng swap-remove nếu thứ tự là một phần của hợp đồng.

### 4.5. Sort và reorder

Một sort theo `timestamp` phải tạo ra một thứ tự hàng mới và áp dụng cùng thứ tự đó cho mọi cột. Có hai cách:

1. Tạo permutation `order[newRow] = oldRow`, rồi dựng lại mọi cột theo permutation.
2. Dùng thuật toán sort hoán đổi hàng, nhưng mỗi lần swap phải swap mọi cột và index phụ liên quan.

Không sort từng cột riêng. Nếu cần ổn định, tie-break hoặc giữ thứ tự ban đầu khi khóa bằng nhau, phải định nghĩa điều đó trong comparator.

### 4.6. Filter và compact

Lọc thường cần giữ các hàng thỏa predicate. Cách làm hiệu quả là tạo mask/bitmap hoặc chạy một lượt với hai chỉ số:

- `read`: đọc hàng nguồn.
- `write`: vị trí tiếp theo sẽ ghi hàng được giữ.

Nếu giữ hàng `read`, chép **tất cả cột** sang `write` khi hai chỉ số khác nhau, rồi tăng `write`. Cuối cùng đặt `size = write` và dọn phần đuôi nếu cần. Cách này giữ thứ tự tương đối và thường chỉ cần một lượt đọc.

### 4.7. Batch update

Nếu phải xóa hoặc lọc nhiều hàng, gom điều kiện thành một batch và compact một lần thường rẻ hơn gọi stable remove lặp lại. Nhưng nếu có command hoặc thao tác phụ thuộc thứ tự, không được gom/reorder tùy tiện. Xác định rõ các hàng được giữ, thứ tự đầu ra và các index phụ cần cập nhật.

## 5. Permutation là hợp đồng chung cho mọi cột

Một permutation biểu diễn thứ tự hàng mới bằng chỉ số hàng cũ:

```text
order = [2, 0, 1]

new row 0 lấy old row 2
new row 1 lấy old row 0
new row 2 lấy old row 1
```

Với các cột:

```text
Trước:
ids       = [101, 102, 103]
timestamp = [1000, 1001, 1002]
value     = [  12,   20,   30]

Sau cùng permutation [2, 0, 1]:
ids       = [103, 101, 102]
timestamp = [1002, 1000, 1001]
value     = [  30,   12,   20]
```

**Invariant được giữ** vì mọi cột dùng cùng `order`. Nếu chỉ đổi `ids` thành `[103, 101, 102]` mà giữ nguyên `value`, dữ liệu trở thành sai dù từng mảng đều có ba phần tử.

### 5.1. Validate permutation trước khi áp dụng

Một permutation hợp lệ của `N` hàng phải:

- Có đúng `N` phần tử.
- Mọi chỉ số thuộc miền `[0, N)`.
- Mỗi chỉ số xuất hiện đúng một lần.

Nếu có chỉ số trùng, một hàng sẽ bị nhân bản và hàng khác bị bỏ. Nếu thiếu hoặc ngoài miền, thao tác có thể lỗi hoặc tạo dữ liệu không hợp lệ. Validate trước khi ghi vào trạng thái đang được công bố.

### 5.2. Tạo permutation không đồng nghĩa với sort dữ liệu

Ta có thể sort một mảng chỉ số theo comparator dựa trên nhiều cột, sau đó apply permutation cho toàn bộ SoA. Cách này tách **quyết định thứ tự** khỏi **di chuyển dữ liệu**. Tuy nhiên, mảng permutation cũng chiếm bộ nhớ và sort chỉ số có thể tạo boxing nếu dùng `Integer[]`/collection. Với quy mô lớn, cân nhắc primitive index sorting hoặc thuật toán sort trực tiếp theo hàng.

## 6. Ví dụ Java 17: lớp SoA giữ đồng bộ khi append, reorder và remove

Ví dụ dưới đây dùng các mảng `int[]`, `long[]`, `double[]` và `boolean[]`. Nó minh họa append một hàng bằng cách ghi mọi cột trước khi tăng `size`, phân biệt phép đo thiếu với phép đo có giá trị 0, validate permutation rồi áp dụng đồng bộ cho tất cả cột, stable remove bằng cách dịch tất cả cột cùng nhau, và giữ mảng nội bộ private.

### 6.1. Mã Java 17 độc lập

```java
import java.util.Arrays;
import java.util.Objects;
import java.util.OptionalDouble;

public final class SynchronizedColumnsDemo {
    static final class Measurements {
        private int[] entityIds;
        private long[] timestamps;
        private double[] values;
        private boolean[] present;
        private int size;

        Measurements(int initialCapacity) {
            if (initialCapacity < 0) {
                throw new IllegalArgumentException("Capacity âm");
            }
            entityIds = new int[initialCapacity];
            timestamps = new long[initialCapacity];
            values = new double[initialCapacity];
            present = new boolean[initialCapacity];
        }

        int size() {
            return size;
        }

        void append(int entityId, long timestamp, Double reading) {
            if (entityId <= 0 || timestamp < 0) {
                throw new IllegalArgumentException("ID/thời điểm không hợp lệ");
            }
            if (findRowById(entityId) >= 0) {
                throw new IllegalArgumentException("ID bị trùng: " + entityId);
            }

            int nextSize = Math.addExact(size, 1);
            ensureCapacity(nextSize);

            // Ghi mọi cột tại cùng row; size chỉ tăng sau khi ghi xong.
            entityIds[size] = entityId;
            timestamps[size] = timestamp;
            if (reading == null) {
                values[size] = 0.0;
                present[size] = false;
            } else {
                values[size] = reading;
                present[size] = true;
            }
            size = nextSize;
        }

        private void ensureCapacity(int required) {
            if (required <= entityIds.length) {
                return;
            }
            long grown = entityIds.length == 0
                ? 1L
                : (long) entityIds.length + (entityIds.length >> 1) + 1L;
            int newCapacity = (int) Math.min(
                Integer.MAX_VALUE, Math.max((long) required, grown));

            // Tạo đủ mảng mới trước khi thay reference đang được dùng.
            int[] newIds = Arrays.copyOf(entityIds, newCapacity);
            long[] newTimestamps = Arrays.copyOf(timestamps, newCapacity);
            double[] newValues = Arrays.copyOf(values, newCapacity);
            boolean[] newPresent = Arrays.copyOf(present, newCapacity);

            entityIds = newIds;
            timestamps = newTimestamps;
            values = newValues;
            present = newPresent;
        }

        int findRowById(int entityId) {
            for (int row = 0; row < size; row++) {
                if (entityIds[row] == entityId) {
                    return row;
                }
            }
            return -1;
        }

        int entityIdAt(int row) {
            Objects.checkIndex(row, size);
            return entityIds[row];
        }

        long timestampAt(int row) {
            Objects.checkIndex(row, size);
            return timestamps[row];
        }

        OptionalDouble readingAt(int row) {
            Objects.checkIndex(row, size);
            return present[row]
                ? OptionalDouble.of(values[row])
                : OptionalDouble.empty();
        }

        void setReadingAt(int row, Double reading) {
            Objects.checkIndex(row, size);
            if (reading == null) {
                values[row] = 0.0;
                present[row] = false;
            } else {
                values[row] = reading;
                present[row] = true;
            }
        }

        void removeAt(int row) {
            Objects.checkIndex(row, size);
            int moved = size - row - 1;
            if (moved > 0) {
                System.arraycopy(entityIds, row + 1, entityIds, row, moved);
                System.arraycopy(timestamps, row + 1, timestamps, row, moved);
                System.arraycopy(values, row + 1, values, row, moved);
                System.arraycopy(present, row + 1, present, row, moved);
            }

            int last = --size;
            entityIds[last] = 0;
            timestamps[last] = 0L;
            values[last] = 0.0;
            present[last] = false;
        }

        // order[newRow] = oldRow
        void reorder(int[] requestedOrder) {
            Objects.requireNonNull(requestedOrder, "order");
            int[] order = requestedOrder.clone();
            if (order.length != size) {
                throw new IllegalArgumentException("Permutation sai độ dài");
            }

            boolean[] seen = new boolean[size];
            for (int oldRow : order) {
                if (oldRow < 0 || oldRow >= size || seen[oldRow]) {
                    throw new IllegalArgumentException(
                        "Permutation có chỉ số sai hoặc trùng: " + oldRow);
                }
                seen[oldRow] = true;
            }

            int[] newIds = new int[entityIds.length];
            long[] newTimestamps = new long[timestamps.length];
            double[] newValues = new double[values.length];
            boolean[] newPresent = new boolean[present.length];

            for (int newRow = 0; newRow < size; newRow++) {
                int oldRow = order[newRow];
                newIds[newRow] = entityIds[oldRow];
                newTimestamps[newRow] = timestamps[oldRow];
                newValues[newRow] = values[oldRow];
                newPresent[newRow] = present[oldRow];
            }

            // Công bố bộ cột mới sau khi tất cả đã được dựng xong.
            entityIds = newIds;
            timestamps = newTimestamps;
            values = newValues;
            present = newPresent;
        }
    }

    public static void main(String[] args) {
        Measurements rows = new Measurements(2);
        rows.append(101, 1_000L, 12.5);
        rows.append(102, 1_001L, null);
        rows.append(103, 1_002L, 0.0);

        rows.reorder(new int[] {2, 0, 1});
        if (rows.entityIdAt(0) != 103 ||
            rows.entityIdAt(1) != 101 ||
            rows.entityIdAt(2) != 102) {
            throw new AssertionError("Reorder làm sai ID");
        }
        if (rows.readingAt(0).orElseThrow() != 0.0 ||
            rows.readingAt(2).isPresent()) {
            throw new AssertionError("Mất trạng thái thiếu/zero");
        }

        rows.removeAt(1);
        if (rows.size() != 2 ||
            rows.entityIdAt(0) != 103 ||
            rows.entityIdAt(1) != 102 ||
            rows.readingAt(1).isPresent()) {
            throw new AssertionError("Remove làm lệch các cột");
        }

        System.out.println(rows.entityIdAt(0)); // 103.
        System.out.println(rows.readingAt(0));  // OptionalDouble[0.0].
        System.out.println(rows.readingAt(1));  // OptionalDouble.empty.
    }
}
```

### 6.2. Vì sao `size` chỉ tăng sau khi ghi các cột?

`append` xác thực ID và timestamp, kiểm tra trùng ID, tính `nextSize` và bảo đảm capacity trước. Sau đó nó ghi cả bốn cột tại cùng hàng rồi mới cập nhật `size`. Reader dùng `size` sẽ không coi ô đang ghi dở là một hàng hợp lệ.

`ensureCapacity` tạo tất cả mảng mới vào biến cục bộ trước khi gán lại các field. Nếu một lần cấp phát thất bại, các reference cũ vẫn còn nguyên. Sau khi các mảng mới đã được tạo đủ, việc gán reference hoàn tất thay đổi capacity.

Đây là bảo vệ **ở mức logic cho một luồng sở hữu**; nó không làm lớp trở thành thread-safe. Nhiều thread cùng gọi `append`, `removeAt` hoặc `reorder` vẫn cần đồng bộ.

### 6.3. Vì sao `reorder` dựng bộ cột mới?

`reorder` kiểm tra permutation trước, sau đó tạo bốn mảng mới và chép mọi cột bằng cùng `oldRow`. Chỉ khi quá trình dựng hoàn tất, nó mới thay reference các cột hiện tại. Cách này giảm nguy cơ một lỗi validation làm dữ liệu đang dùng bị đổi một phần.

Nó cần bộ nhớ tạm gần bằng dữ liệu cột đang dùng và thực hiện `O(N)` lần đọc/ghi cho mỗi cột. Với dữ liệu rất lớn, có thể dùng thuật toán hoán đổi tại chỗ để giảm bộ nhớ tạm, nhưng phải xử lý chu trình permutation cẩn thận và cập nhật mọi cột cùng nhau.

### 6.4. Giới hạn của ví dụ

- `findRowById` quét tuyến tính `O(N)` để giữ ví dụ ngắn và không có index phụ. Hệ thống lookup nhiều cần cân nhắc map ID → row.
- `reorder` nhận một permutation đã được tạo; nó chưa cài thuật toán sort.
- `boolean[]` giúp minh họa validity; nếu dùng bitmap, thao tác remove/reorder phải dịch bit đồng bộ.
- Lớp giả định một thread sở hữu dữ liệu. Không được chia sẻ trực tiếp các mảng cho writer khác.
- ID trong ví dụ là số dương duy nhất trong tập hiện tại; ECS thực tế có thể cần generation handle.

## 7. Sắp xếp, lọc và compact nhiều cột

### 7.1. Sort theo một cột nhưng giữ các cột còn lại

Giả sử muốn sắp xếp theo `timestamp` tăng dần. Có thể:

1. Tạo mảng `order` gồm các chỉ số `0..size-1`.
2. Sắp xếp `order` theo `timestamp[order[i]]`, dùng `entityId` làm tie-break nếu cần.
3. Gọi `reorder(order)` để mọi cột được sắp cùng nhau.

Ví dụ tạo permutation bằng wrapper cho quy mô vừa:

```java
import java.util.Arrays;
import java.util.Comparator;

Integer[] boxedOrder = new Integer[size];
for (int i = 0; i < size; i++) {
    boxedOrder[i] = i;
}
Arrays.sort(boxedOrder,
    Comparator.comparingLong((Integer row) -> timestamps[row])
              .thenComparingInt(row -> entityIds[row]));
```

Đoạn này chỉ minh họa cách tạo thứ tự; nó dùng `Integer[]` và comparator nên có boxing/indirection. Với dữ liệu lớn, cân nhắc primitive index sort hoặc một chiến lược sort trực tiếp theo hàng. Dù cách nào, **kết quả cuối cùng phải là một permutation áp dụng đồng bộ cho mọi cột**.

### 7.2. Stable filter bằng read/write cursor

Ví dụ lọc giữ các phép đo hợp lệ:

```java
int write = 0;
for (int read = 0; read < size; read++) {
    if (!present[read]) {
        continue;
    }
    if (write != read) {
        entityIds[write] = entityIds[read];
        timestamps[write] = timestamps[read];
        values[write] = values[read];
        present[write] = present[read];
    }
    write++;
}
size = write;
```

Vòng lặp giữ nguyên thứ tự tương đối của các hàng được giữ. Trong lớp thật, đoạn này phải nằm trong một method private hoặc API filter của abstraction để caller không thể chỉ compact một cột. Có thể dọn phần đuôi sau khi cập nhật `size`; với primitive array, việc dọn chủ yếu phục vụ tính rõ ràng và không để giá trị cũ bị nhầm là hàng hợp lệ.

### 7.3. Swap-remove và index phụ

Nếu `rowById` là map ID → row và xóa hàng `r` bằng cách đưa hàng cuối vào `r`, sau khi chép tất cả cột:

1. Lấy `movedId = entityIds[last]` trước khi ghi đè.
2. Cập nhật `rowById.put(movedId, r)`.
3. Xóa entry của ID bị xóa.
4. Giảm `size`.

Nếu dùng stable remove, mọi ID ở các hàng sau `r` có row mới; phải cập nhật map cho toàn bộ đoạn dịch. Đây là một lý do index phụ không miễn phí.

## 8. Bitmap và trạng thái thiếu trong bố trí theo cột

Với `boolean[]`, mỗi hàng có một giá trị hiện diện dễ truy cập. Với `BitSet`, nhiều cờ được nén thành bit. Dù chọn cách nào, validity phải là **một cột logic đồng bộ**.

Nếu dùng `BitSet`:

- Append giá trị có: `present.set(row)`.
- Append thiếu: `present.clear(row)`.
- Reorder: tạo bitmap mới và đặt bit `newRow` theo bit `oldRow`.
- Stable remove: phải dịch các bit phía sau về trái; không thể chỉ gọi `clear(row)` rồi giữ nguyên những bit khác.
- Compact/filter: chỉ sao chép bit của hàng được giữ.

Không nên giả định `BitSet` tự dịch chỉ số khi xóa một hàng. `clear(row)` chỉ xóa bit đó; các bit ở `row + 1` trở đi vẫn nằm nguyên vị trí.

### 8.1. Giá trị mặc định không thay thế validity

Java khởi tạo mảng primitive bằng 0/false. Nếu dùng riêng `double[] values`, ta không thể biết `values[i] == 0.0` là một phép đo thực sự bằng 0, một hàng chưa được ghi, một hàng đã bị xóa nhưng chưa dọn, hay một ô capacity dư ngoài `size`.

Validity column và `size` phân biệt những trạng thái đó. Hợp đồng có thể chọn `NaN` làm sentinel trong một số miền số, nhưng chỉ khi `NaN` không phải dữ liệu hợp lệ và mọi phép toán đều xử lý sentinel nhất quán. Bitmap thường biểu đạt rõ hơn.

## 9. Đồng bộ khi nhiều thread đọc/ghi

Giữ invariant giữa các cột trong một thread chưa đủ khi có concurrent readers/writers.

### 9.1. Vì sao chỉ dùng `volatile size` là chưa đủ?

Giả sử writer thay mảng `entityIds`, rồi thay `timestamps`, rồi thay `values`, rồi mới cập nhật `size`. Nếu reader chạy xen giữa, nó có thể thấy `entityIds` mới nhưng `timestamps` cũ. `volatile size` đơn lẻ không biến bốn lần gán reference thành một thao tác nguyên tử.

Các lựa chọn thường gặp:

- **Single-writer ownership:** một thread duy nhất thay đổi cấu trúc; reader chạy sau barrier.
- **Lock:** bảo vệ toàn bộ thao tác trên tất cả cột; reader/writer dùng cùng lock.
- **Immutable snapshot:** dựng một trạng thái mới hoàn chỉnh rồi công bố một reference duy nhất; reader giữ snapshot đó trong toàn bộ lượt xử lý.
- **Double buffering:** writer ghi vào bộ cột chưa được đọc, sau khi hoàn tất thì đổi snapshot hiện hành tại điểm đồng bộ.

### 9.2. Công bố snapshot bằng một reference

Một mô hình có thể dùng `volatile State current`, trong đó `State` giữ các mảng đã dựng xong và không bị sửa sau khi công bố. Writer tạo State mới, rồi gán `current = next`; reader đọc `State snapshot = current` một lần và dùng mọi cột từ snapshot đó. Quy tắc Java Memory Model cho volatile reference giúp công bố các ghi trước đó cho reader, nhưng **không làm mảng bất biến tự động**: nếu writer tiếp tục sửa các mảng đã công bố, race vẫn có thể xảy ra.

### 9.3. Partition theo hàng

Nếu phép tính trên từng hàng độc lập, có thể chia miền hàng thành các đoạn không chồng lấn. Mỗi worker chỉ ghi các chỉ số thuộc partition của mình. Tuy nhiên:

- Không worker nào được sort/compact toàn bộ mảng khi worker khác còn đọc.
- Append/remove toàn cục cần barrier hoặc một giai đoạn riêng.
- Nếu có index phụ, cập nhật index phải theo chính sách đồng bộ.
- Nhiều worker ghi các cột của cùng một hàng vẫn cần một owner hoặc quy tắc hợp nhất.

**Bộ đệm lệnh hoặc batch** có thể gom ý định structural change rồi áp dụng ở barrier, nhưng không thay thế quyền sở hữu và synchronization cho mọi phép ghi giá trị.

## 10. Tối ưu hiệu năng và chi phí giữ đồng bộ

SoA giúp các phép quét cột liên tục, nhưng mọi thao tác cấu trúc phải duy trì nhiều mảng. Hãy đánh giá cả chi phí đọc và chi phí thay đổi:

| Thao tác | Chi phí thường gặp | Yếu tố cần đo |
| --- | --- | --- |
| Quét một cột | `O(N)` trên một mảng primitive | Cache locality, bandwidth, SIMD/JIT. |
| Append | Amortized `O(1)` khi còn capacity | Tần suất resize và số cột phải copy. |
| Stable remove | `O(N-r)` cho mỗi cột | Số hàng bị dịch và số cột. |
| Swap-remove | `O(1)` cho cột cố định | Có được phép đổi thứ tự; chi phí cập nhật ID map. |
| Reorder | `O(N × C)` với `C` cột | Bộ nhớ tạm, bytes copied, allocation/GC. |
| Stable filter/compact | `O(N × C)` | Tỉ lệ giữ, số byte di chuyển. |
| Lookup theo ID bằng scan | `O(N)` | Tần suất lookup và kích thước dữ liệu. |
| Lookup qua map | Trung bình gần `O(1)` | Bộ nhớ index, cache miss, chi phí cập nhật map. |
| Snapshot | Thường `O(N × C)` nếu copy sâu các cột | Peak heap và tần suất snapshot. |

### 10.1. Chi phí nhiều cột tăng theo số trường

Nếu có 20 cột, một thao tác reorder phải duy trì cả 20 cột. Bỏ sót một cột ít được dùng vẫn làm dữ liệu sai. Có thể nhóm cột theo **vòng đời và khóa hàng**: cột nào luôn thuộc cùng một entity phải nằm trong cùng abstraction hoặc cùng cơ chế permutation.

Không phải mọi dữ liệu trong hệ thống đều cần cùng SoA. Một phần có thể là bảng entity, phần khác là log append-only, phần khác là index phụ. Quan trọng là xác định **khóa quan hệ** và cách đồng bộ giữa các vùng.

### 10.2. Batch update có thể rẻ hơn cập nhật lẻ

Nếu phải xóa 10.000 hàng trong 1 triệu hàng:

- Gọi `removeAt` 10.000 lần có thể dịch cùng một phần tử nhiều lần.
- Tạo mask giữ/xóa rồi compact một lần có thể chỉ quét và chép các hàng được giữ một lượt.

Tuy nhiên, batch cần bộ nhớ cho mask/permutation và có độ trễ trước khi thay đổi có hiệu lực. Nếu mỗi xóa phải có hiệu lực ngay do hợp đồng, không thể trì hoãn chỉ vì benchmark đẹp hơn.

### 10.3. SoA, cache locality và SIMD

Khi một system chỉ cần `values[]`, SoA tránh đọc `entityIds[]` và `timestamps[]` trong vòng nóng. Dữ liệu primitive liên tục có thể giúp cache line được dùng hiệu quả hơn và tạo điều kiện cho JIT vector hóa. Nhưng nếu thao tác luôn cần mọi trường của một hàng, một bố trí khác có thể phù hợp hơn.

SIMD xử lý nhiều giá trị trong một lệnh; nó không sửa lỗi lệch chỉ mục. Nếu `values[i]` bị ghép nhầm với `entityIds[i]`, vector hóa chỉ làm phép tính sai nhanh hơn. **Tính đúng của quan hệ hàng phải được chứng minh trước khi tối ưu vòng lặp.**

## 11. Kiểm thử invariant cho mọi thao tác

Một bộ kiểm thử cần xác nhận không chỉ số lượng phần tử mà cả **quan hệ giữa các cột**:

1. Append: mọi cột có dữ liệu đúng ở hàng mới; `size` tăng đúng một.
2. Capacity growth: nội dung các hàng cũ không đổi sau khi tất cả mảng được mở rộng.
3. Duplicate ID: bị từ chối theo hợp đồng, không làm thay đổi size hoặc hàng hiện tại.
4. Set reading: `null`/missing khác số 0; cột validity đổi cùng cột value.
5. Stable remove: mọi hàng sau vị trí xóa dịch cùng nhau, thứ tự còn lại không đổi.
6. Swap-remove: hàng cuối chuyển vào đúng vị trí ở mọi cột; ID map được cập nhật.
7. Reorder: permutation hợp lệ áp dụng cùng cho mọi cột.
8. Invalid permutation: độ dài sai, chỉ số ngoài miền hoặc chỉ số trùng bị từ chối trước khi trạng thái hiện hành thay đổi.
9. Filter: chỉ giữ đúng hàng theo predicate, các cột vẫn khớp khóa.
10. Snapshot: thay đổi nguồn hoặc trạng thái mới không làm snapshot cũ đổi ngoài hợp đồng.
11. Concurrency: reader không thấy các cột thuộc hai phiên bản khác nhau.
12. Index map: mọi ID trỏ tới đúng row sau append/remove/reorder/compact.

### 11.1. Kiểm thử chéo bằng ID

Trong test, tạo một mô hình tham chiếu đơn giản như `Map<Integer, ExpectedRow>` hoặc `List<Measurement>` bất biến. Sau mỗi thao tác ngẫu nhiên (append, remove, reorder, update), đọc SoA theo từng row và so sánh với mô hình tham chiếu theo **entity ID**, không chỉ theo row index. Cách này phát hiện lỗi permutation mà việc kiểm tra độ dài không phát hiện được.

Nếu dùng property-based testing, tạo chuỗi thao tác ngẫu nhiên nhưng giới hạn seed để có thể tái lập lỗi. Sau mỗi thao tác, kiểm tra invariant và toàn bộ ID/giá trị. Khi test fail, lưu seed và dãy command để tái hiện.

### 11.2. Các trường hợp biên

- Mảng rỗng, capacity bằng 0 và append đầu tiên.
- Xóa hàng đầu, hàng giữa, hàng cuối và hàng duy nhất.
- Reorder identity `[0, 1, 2, ...]` và reverse order.
- Reorder có duplicate, thiếu index hoặc index âm.
- Tất cả giá trị thiếu; tất cả giá trị có; giá trị 0 xen kẽ missing.
- Capacity tăng đúng lúc append.
- ID ở giới hạn kiểu số; timestamp âm hoặc vượt miền hợp đồng.
- Snapshot khi có reader; writer công bố phiên bản mới trong lúc reader còn giữ phiên bản cũ.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Sort từng mảng riêng | Các trường không còn cùng bản ghi | Sort permutation và áp dụng cho mọi cột. |
| Chỉ kiểm tra các mảng cùng length | Hàng có thể đã lệch nội dung | Test chéo bằng stable ID và dữ liệu tham chiếu. |
| Dùng row index làm ID lâu dài | Remove/reorder khiến tham chiếu trỏ nhầm | Dùng ID/handle ổn định, map sang row hiện tại. |
| Xóa một cột nhưng quên cột validity | Số 0 và missing bị nhầm | Coi validity là cột thuộc cùng record logic. |
| Tăng size trước khi ghi xong | Reader có thể thấy hàng chưa hoàn chỉnh | Ghi mọi cột trước, commit size sau. |
| Chia sẻ mảng public | Caller sửa một cột riêng lẻ | Encapsulate và cung cấp API theo hàng/batch. |
| Stable remove lặp nhiều lần | Dịch dữ liệu nhiều lần, tốn bandwidth | Batch filter/compact một lượt khi semantics cho phép. |
| Swap-remove dù thứ tự quan trọng | Kết quả mất thứ tự nghiệp vụ | Chọn stable remove hoặc giữ sequence key. |
| Có ID map nhưng không cập nhật sau reorder | Lookup trả row sai | Cập nhật map cùng thao tác hoặc rebuild sau batch. |
| Dùng `volatile size` như đồng bộ toàn bộ cột | Reader có thể thấy reference thuộc các phiên bản khác nhau | Lock hoặc publish một snapshot reference. |
| Dùng `BitSet` và chỉ `clear(row)` khi xóa | Các bit sau hàng xóa bị lệch | Dịch/rebuild bitmap theo cùng permutation. |
| Copy SoA toàn bộ cho mỗi phép tính nhỏ | Allocation/GC lấn át lợi ích | Đo vòng đời buffer và tái sử dụng có ownership rõ. |

## 13. Checklist thiết kế nhiều mảng đồng bộ

```text
Khóa logic/ID ổn định của mỗi hàng:
Các cột thuộc cùng một record logic:
Kiểu, đơn vị và miền giá trị của từng cột:
size và capacity được quản lý ở đâu:
Quy tắc missing/null và validity column/bitmap:
Row index có thay đổi sau sort/filter/remove không:
ID -> row map có cần thiết và cập nhật thế nào:
Append: validate, reserve capacity, ghi cột và commit size:
Remove: stable shift hay swap-remove; có giữ thứ tự không:
Sort/filter: permutation hoặc mask được áp dụng cho cột nào:
Index phụ, bitmap và metadata nào phải đồng bộ:
Snapshot/publication và quyền sở hữu của reader/writer:
Concurrency partition, barrier và data race:
Peak memory, bytes copied và allocation/GC:
Test chéo theo ID, permutation sai và trường hợp biên:
Benchmark workload quét cột, lookup ID và cập nhật batch:
```

**Bài tập thực hành.** Một hệ thống telemetry lưu 2 triệu phép đo với các trường `deviceId`, `timestampMillis`, `temperature?` và `quality`. `temperature?` có thể thiếu; giá trị `0.0` là hợp lệ. Hệ thống cần sắp xếp theo thời gian, lọc phép đo lỗi và tìm nhanh các hàng theo `deviceId`.

1. Thiết kế các cột primitive và validity bitmap, nêu invariant cho mỗi row.
2. Phân biệt `deviceId` ổn định với row index thay đổi sau sort/compact; xác định có cần `deviceId -> row` map hay không.
3. Viết `append`, stable remove, swap-remove và reorder. Nêu các cột/index phụ phải cập nhật trong từng thao tác.
4. Tạo permutation theo `timestampMillis` tăng dần, dùng `deviceId` làm tie-break và áp dụng cho mọi cột.
5. Lọc hàng theo `quality` bằng read/write cursor, bảo đảm `temperature` và validity không bị lệch.
6. Thiết kế test sinh chuỗi append/update/remove/reorder ngẫu nhiên và so sánh với mô hình tham chiếu theo ID.
7. Đề xuất cách công bố snapshot cho nhiều reader trong khi writer chuẩn bị batch mới; giải thích vì sao `volatile size` đơn lẻ không đủ.
8. Đo chi phí reorder/compact và lookup index, so sánh với scan tuần tự. Nêu trường hợp SoA không đáng dùng nếu dữ liệu thường xuyên cập nhật cấu trúc.

**Kết luận:** Bố trí theo cột có thể cải thiện tính cục bộ và giúp các vòng xử lý primitive đơn giản hơn, nhưng chỉ đúng khi **mọi cột giữ cùng ánh xạ hàng qua toàn bộ vòng đời dữ liệu**. Hãy phân biệt ID logic với row index, đóng gói các mảng trong một abstraction sở hữu invariant, và áp dụng cùng permutation/compaction cho cả giá trị lẫn validity/index phụ. Với nhiều luồng, cần công bố một snapshot nhất quán hoặc đồng bộ toàn bộ trạng thái. Khi những quy tắc này rõ ràng, SoA mới là nền tảng đáng tin cậy cho ECS, batch và SIMD thay vì trở thành nguồn lỗi lệch dữ liệu khó phát hiện.
