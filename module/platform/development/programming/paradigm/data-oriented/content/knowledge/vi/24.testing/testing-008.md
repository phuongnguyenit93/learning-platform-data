# Kiểm thử thêm, xóa và sắp xếp khi nhiều mảng dùng chung chỉ mục

Trong bố trí **Structure of Arrays (SoA)**, các trường của một bản ghi được tách thành các mảng riêng. Ví dụ, dữ liệu từ cảm biến có thể được lưu bằng `sensorId[]`, `timestamp[]`, `reading[]` và `present[]`. Mỗi mảng đều có thể đúng về kiểu và độ dài nhưng **toàn bộ dữ liệu vẫn sai** nếu các cột không còn dùng cùng ánh xạ chỉ mục. Chỉ cần sắp xếp `timestamp[]` mà không di chuyển các cột khác, một giá trị có thể bị gán cho nhầm cảm biến.

Vì vậy, kiểm thử các thao tác **thêm, xóa và sắp xếp** không chỉ hỏi “hàm có chạy không?” hoặc “kích thước mảng có đúng không?”. Câu hỏi quan trọng hơn là: **sau mỗi thao tác, tại hàng `i`, các giá trị ở mọi cột còn thuộc cùng một bản ghi logic hay không?**

Bài thuộc chương **Kiểm thử** của module `DATA_ORIENTED_PROGRAMMING`. Module khám phá cách biểu diễn hợp đồng dữ liệu rõ ràng, giảm trạng thái biến đổi chia sẻ, tách xử lý khỏi mô hình dữ liệu, đồng thời cân nhắc bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD để đạt hiệu năng phù hợp. Với dữ liệu theo cột, các tối ưu ấy chỉ đáng tin khi invariant liên kết các cột đã được **chứng minh bằng kiểm thử**, không chỉ được ghi trong tài liệu.

Sau bài học, bạn có thể:

1. Phát biểu invariant “cùng chỉ số → cùng bản ghi” và phân biệt `row index` với ID logic ổn định.
2. Lập ma trận kiểm thử cho append, cập nhật, stable remove, swap-remove, reorder, sort và compact.
3. Kiểm tra đúng `missing` so với số 0, kích thước logic so với capacity và các bản ghi có khóa trùng để sắp xếp.
4. Dùng mô hình tham chiếu độc lập (*reference model/oracle*) để kiểm thử nhiều mảng song song.
5. Viết ví dụ Java 17 và JUnit Jupiter 5 có kiểm thử xác định lẫn các chuỗi thao tác sinh ngẫu nhiên bằng seed.
6. Phân biệt kiểm thử tính đúng với benchmark hiệu năng và với bảo đảm nhất quán khi có nhiều luồng.

## 1. Định nghĩa đối tượng cần kiểm thử

Giả sử mỗi phép đo logic có ba trường và trạng thái hiện diện:

```text
sensorId[]    = [101, 102, 103]
timestamp[]   = [7000, 7010, 7020]
reading[]     = [  15,    0,   -2]
present[]     = [true, false, true]
size          = 3

row 0 = (id=101, time=7000, reading=15)
row 1 = (id=102, time=7010, reading=MISSING)
row 2 = (id=103, time=7020, reading=-2)
```

Ở đây, `present[1] = false` có nghĩa **không có phép đo**, dù vùng nhớ `reading[1]` đang chứa số 0. Trái lại, `present[i] = true` và `reading[i] = 0` biểu thị **một phép đo hợp lệ bằng 0**.

### 1.1. Invariant cốt lõi: đồng bộ hàng

Với số hàng có hiệu lực là `size`:

\[
\forall i\in[0,size):
\operatorname{row}(i)=
(\operatorname{id}[i],\operatorname{time}[i],
\operatorname{value}[i],\operatorname{present}[i]).
\]

Tất cả cột phải có **ít nhất** `size` phần tử truy cập được. Nhưng **độ dài bằng nhau chỉ là điều kiện cấu trúc**, chưa chứng minh các phần tử ở cùng vị trí thuộc cùng bản ghi. Phải kiểm tra cả **quan hệ giữa ID, thời gian, giá trị và trạng thái hiện diện**.

Ví dụ phản chứng:

```text
Ban đầu:
id[]       = [101, 102, 103]
time[]     = [ 30,  10,  20]
value[]    = [  7,   8,   9]

Sai: chỉ sort time[]
id[]       = [101, 102, 103]
time[]     = [ 10,  20,  30]
value[]    = [  7,   8,   9]

Độ dài vẫn đúng, nhưng id=101 bị ghép time=10 thay vì 30.
```

Một test chỉ `assertEquals(3, size)` hoặc chỉ so thời gian có thứ tự tăng sẽ **không phát hiện lỗi này**.

### 1.2. Những invariant bổ sung nên xác định trước khi viết test

| Invariant | Điều cần chứng minh | Ví dụ lỗi nếu vi phạm |
| --- | --- | --- |
| **Miền hàng** | Chỉ các chỉ số `0 <= i < size` là dữ liệu logic. | Quét hết capacity và coi ô trống là bản ghi. |
| **Định danh** | Mỗi `sensorId` dương, duy nhất trong tập hiện hành theo ví dụ. | Append trùng ID khiến lookup mơ hồ. |
| **Liên kết cột** | Mọi cột cùng đi theo một row khi hoán vị/dịch chuyển. | Sort riêng `timestamp[]`. |
| **Presence** | `missing` khác `0`; cờ di chuyển cùng `reading`. | Copy giá trị nhưng quên `present`. |
| **Append** | Tạo đúng một hàng hoàn chỉnh và tăng `size` đúng một. | Tăng `size` trước khi ghi đủ cột. |
| **Stable remove** | Loại hàng cần xóa, giữ nguyên thứ tự tương đối các hàng còn lại. | Xóa sai offset hoặc chỉ dịch vài cột. |
| **Swap-remove** | Loại hàng cần xóa, chuyển hàng cuối cùng vào vị trí trống; không cam kết giữ thứ tự. | Quên di chuyển validity hoặc ID. |
| **Sort** | Đúng thứ tự theo khóa và bảo toàn từng bản ghi. | Dữ liệu đúng thứ tự nhưng ghép sai giá trị. |
| **Permutation** | Là song ánh các row cũ sang row mới. | Lặp một index, làm mất một hàng. |
| **Không thay đổi khi thất bại** | Input sai không làm sửa một phần trạng thái. | Reorder invalid làm đổi hai cột trước khi throw. |
| **Version/snapshot** | Reader không thấy các cột ở hai thời điểm khác nhau. | Writer sort giữa lúc reader truy cập. |

Một phép kiểm thử tốt cần kiểm tra **giá trị và danh tính**, không chỉ thứ tự hoặc số lượng.

### 1.3. ID ổn định không phải row index

`sensorId = 103` vẫn nhận diện cùng cảm biến trước và sau sort. Tuy nhiên, row index của cảm biến 103 có thể đổi từ 2 sang 0. Nếu caller giữ `row = 2` từ trước sort và tiếp tục coi đó là ID, nó sẽ đọc nhầm cảm biến.

Phân biệt:

- **ID logic:** dùng để đối chiếu dữ liệu xuyên các thao tác.
- **Row index:** vị trí hiện thời, có thể thay đổi sau xóa/sort/compact.
- **Generation handle (trong ECS):** có thể chứa slot và generation để tránh tham chiếu cũ trỏ nhầm entity mới khi slot tái sử dụng.

Khi kiểm thử, nên dùng **ID logic** để truy vết nguồn gốc các trường và chỉ số row để kiểm tra bố trí vật lý tại thời điểm hiện tại.

## 2. Lập ma trận kiểm thử thao tác

Một test đơn lẻ “thêm ba hàng rồi xóa hàng giữa” chưa đủ. Các thao tác khác nhau có rủi ro và hậu điều kiện riêng.

| Thao tác | Tiền điều kiện | Hậu điều kiện cần test | Trường hợp biên |
| --- | --- | --- | --- |
| Append | ID hợp lệ, không trùng; dữ liệu đúng miền. | Toàn bộ cột ở row mới đúng, `size+1`, hàng cũ không đổi. | Capacity 0; tăng capacity; `missing`; số 0. |
| Set reading | Row hợp lệ; giá trị có hoặc thiếu. | `value` và `present` đổi theo cùng row; ID/time không đổi. | `null` → 0 và 0 → `null`. |
| Stable remove | `0 <= row < size`. | Xóa đúng ID; thứ tự còn lại y nguyên; mọi cột được dịch đồng bộ. | Đầu, giữa, cuối; chỉ một hàng; hết hàng. |
| Swap-remove | Row hợp lệ; không yêu cầu giữ thứ tự. | ID bị xóa biến mất; hàng cuối chuyển vào chỗ trống; `size-1`. | Xóa đúng hàng cuối; một hàng; vị trí đầu. |
| Reorder | Permutation đủ phần tử, không trùng và trong miền. | Hàng mới lấy đúng hàng cũ theo `order[new]=old`. | Identity, reverse, empty, duplicate, out of range. |
| Sort | Comparator và tie-break được định nghĩa. | Danh sách row có thứ tự đúng, **không mất/sinh bản ghi**. | Khóa trùng, âm, cực trị, dữ liệu thiếu ở cột khác. |
| Compact/filter | Predicate rõ; có thể giữ thứ tự hoặc không. | Chỉ những row cần giữ còn lại; mọi cột và index phụ đồng bộ. | Giữ hết, bỏ hết, giữ xen kẽ. |

### 2.1. Stable remove và swap-remove khác hợp đồng

Trước khi xóa hàng 1:

```text
row:      0   1   2   3
id[]:    10  20  30  40
value[]:  1   2   3   4
```

**Stable remove(1):**

```text
id[]:    10  30  40
value[]:  1   3   4
```

**Swap-remove(1):**

```text
id[]:    10  40  30
value[]:  1   4   3
```

Cả hai xóa đúng ID 20 nhưng chỉ stable remove bảo toàn thứ tự tương đối. Nếu viết test chỉ hỏi “ID 20 không còn” thì **không kiểm tra đầy đủ hợp đồng** của từng phương pháp.

### 2.2. Khi nào thứ tự là một phần của hợp đồng?

Một số hệ thống yêu cầu:

- Dữ liệu thời gian tăng dần để tính cửa sổ.
- Hàng theo số thứ tự sự kiện, nơi việc đảo hàng sẽ làm thay đổi thứ tự phát.
- Hiển thị danh sách theo ưu tiên rồi ID.
- Một hệ ECS không yêu cầu thứ tự vật lý; chỉ cần ID và các component khớp đúng.

Phải định nghĩa rõ `sort key`, cách xử lý khóa bằng nhau và liệu có cần sort **stable** hay không. Không mặc định Java `Arrays.sort` trên primitive và object có cùng tính chất; nên kiểm tra hợp đồng cụ thể của thuật toán và dùng tie-break rõ khi muốn thứ tự kết quả xác định.

### 2.3. Test cả các thao tác không được làm gì

Với input sai, API cần có chính sách lỗi. Ví dụ trong bài:

- Append ID âm/0 hoặc trùng: ném `IllegalArgumentException`, không tăng `size`.
- Remove tại `row = -1` hay `row = size`: ném `IndexOutOfBoundsException`, không đổi bất kỳ row nào.
- Permutation có index trùng/thiếu/ngoài miền: từ chối **trước khi** thay thế dữ liệu.

Nếu thao tác có thể gây lỗi giữa chừng (memory allocation, I/O, callback), yêu cầu **strong exception safety** phải được thiết kế riêng; không suy rằng mọi cấu trúc mutable Java tự động rollback. Các API trong ví dụ chuẩn bị dữ liệu và kiểm tra input trước khi commit; vẫn chỉ giả định **một writer**.

## 3. Kiểm thử phải có oracle độc lập

Một lỗi rất thường gặp là viết test sử dụng **cùng phép dịch mảng sai** với code cần test:

```java
// Cách kiểm tra yếu: tự xây "expected" bằng cùng công thức
// index-copy với implementation nên có thể lặp lại cùng một lỗi.
expectedValue[i] = oldValue[permutation[i]];
actual.reorder(permutation);
assertArrayEquals(expectedValue, actual.valueColumn());
```

Nếu quên cột validity trong cả implementation lẫn expected setup, test sẽ xanh nhưng dữ liệu sai. Thay vào đó, hãy dùng **mô hình tham chiếu ở mức bản ghi**, có representation và phép biến đổi khác implementation.

Ví dụ oracle:

```java
record Sample(long id, long timestampMillis, Integer reading) {}
List<Sample> expectedRows = new ArrayList<>();
```

Với `List<Sample>`, một phép append là `expectedRows.add(sample)`; stable remove là `expectedRows.remove(index)`; sort là `expectedRows.sort(comparator)`. Những thao tác này mô tả **hàng logic**, trong khi implementation dưới kiểm thử di chuyển **bốn mảng primitive**. Hai cách triển khai khác nhau giúp giảm rủi ro cùng mắc lỗi lệch cột.

### 3.1. Đọc lại toàn bộ hàng, không chỉ một cột

Để so với oracle, implementation nên có method quan sát an toàn:

```java
List<Sample> observedRows = columns.rows();
assertEquals(expectedRows, observedRows);
```

`rows()` tạo các bản ghi immutable mới từ `id[i]`, `time[i]`, `value[i]` và `present[i]` cho mọi `i < size`. Nhờ đó, kiểm thử phát hiện cả:

- Giá trị đúng nhưng gắn sai ID.
- Timestamp đúng thứ tự nhưng bị gắn với value của hàng khác.
- Giá trị 0 bị nhầm với `missing`.
- Hàng bị nhân đôi, bị mất, hoặc xuất hiện ngoài miền `size`.

Oracle vẫn phải được rà soát độc lập: nếu người viết test hiểu sai yêu cầu sort hoặc xóa, hai implementation khác nhau vẫn có thể đồng ý về kết quả sai. Kết hợp oracle với **ví dụ bằng tay** và các **bất biến toán học**.

### 3.2. Sơ đồ kiểm thử theo vết thao tác

```mermaid
flowchart TD
    C["Command: append / remove / reorder / sort"] --> S["SoA implementation: 4 mảng"]
    C --> O["Oracle: List<Sample>"]
    S --> R["Đọc toàn bộ row snapshot"]
    O --> E["Expected rows theo hợp đồng"]
    R --> A{"Hai danh sách có bằng nhau?"}
    E --> A
    A -->|"Có"| N["Tiếp tục command kế tiếp"]
    A -->|"Không"| F["Ghi seed + command + bước lỗi"]
```

Với test ngẫu nhiên, **so sánh sau mỗi bước**, không chỉ sau command cuối. Nếu một lỗi xuất hiện rồi bị một thao tác tiếp theo “chữa tình cờ”, chỉ so kết quả cuối có thể bỏ sót nguồn lỗi.

## 4. Một số thuộc tính có thể kiểm tra mà không biết trước toàn bộ kết quả

Ngoài oracle, các **metamorphic relations** giúp tăng độ bao phủ:

### 4.1. Append rồi stable-remove hàng vừa thêm

Nếu append thành công và xóa **hàng cuối vừa thêm**, trạng thái logic phải quay về danh sách row trước đó:

\[
\operatorname{removeStable}(
  \operatorname{append}(S,x), |S|)=S.
\]

Phải kiểm tra từng trường sau phép biến đổi. Quan hệ này áp dụng khi ID của `x` chưa có trong `S` và không có side effect khác như tăng generation hoặc phát sự kiện được tính vào trạng thái kiểm thử.

### 4.2. Reorder identity

Với `order = [0,1,\ldots,size-1]`:

\[
\operatorname{reorder}(S,\operatorname{identity})=S.
\]

Với danh sách rỗng, permutation rỗng là hợp lệ. Nếu implementation vô tình xử lý size=0 bằng chia cho 0 hoặc truy cập `order[0]`, test này phát hiện.

### 4.3. Reorder và inverse permutation

Nếu `order[newRow] = oldRow` là song ánh, có thể tạo inverse `inverse[oldRow] = newRow`. Áp dụng `order` rồi `inverse` phải phục hồi **từng hàng**:

\[
\operatorname{reorder}(
  \operatorname{reorder}(S,p),p^{-1})=S.
\]

Đây là thuộc tính mạnh, nhưng phải kiểm tra cả `present` lẫn `value`. Nó không thay thế test về một permutation có expected tính bằng tay, vì một hàm reorder sai có thể vô tình có tính đối xứng trên vài input.

### 4.4. Sort hai lần phải ổn định về kết quả

Nếu comparator xác định đầy đủ thứ tự:

\[
\operatorname{sort}(\operatorname{sort}(S))=
\operatorname{sort}(S).
\]

Nếu chỉ sort theo timestamp và nhiều hàng có cùng timestamp, một thứ tự xác định có thể yêu cầu tie-break bằng ID. Nếu hợp đồng cho phép thứ tự bất kỳ trong nhóm khóa bằng nhau, đừng dùng so sánh vị trí tuyệt đối; hãy đối chiếu **đa tập bản ghi** và tính không giảm của khóa, hoặc chọn stable sort có quy tắc rõ.

### 4.5. Xóa không tạo giá trị mới

Sau remove/compact, tập hoặc đa tập các **ID logic** phải đúng bằng trước đó trừ những ID bị xóa. Không có ID mới; mọi ID còn lại giữ nguyên giá trị gắn với nó, trừ khi hợp đồng nói thao tác xóa còn có side effect.

### 4.6. Capacity growth là thay đổi vật lý, không đổi giá trị

Khi tăng capacity, toàn bộ `rows()` trước đó phải giữ nguyên. `size` tăng chỉ vì append một hàng hợp lệ, không vì cấp thêm chỗ trống. Không dùng `array.length` thay cho `size` trong phép kiểm tra số bản ghi.

## 5. Java 17: một đối tượng SoA để kiểm thử

Ví dụ dưới đây mô phỏng một bảng đo của cảm biến. Nó dùng bốn mảng:

- `long[] ids`: ID dương, duy nhất.
- `long[] timestamps`: mili giây không âm.
- `int[] readings`: giá trị nguyên; `0` và số âm có thể hợp lệ.
- `boolean[] present`: phân biệt giá trị tồn tại và `null`.

Lớp không trả mảng mutable cho caller, và mọi thao tác cấu trúc đều cập nhật **cả bốn cột**. Nó có stable remove, swap-remove và reorder theo permutation `order[newRow] = oldRow`. Sort chọn thứ tự `timestampMillis` tăng, sau đó `id` tăng để giải quyết timestamp trùng.

Đây là **fixture kiểm thử tự chứa**, không phải đề xuất mọi ứng dụng nên triển khai SoA theo cách này. Việc dùng `Integer[]` tạm để sort và quét tuyến tính khi tìm ID ưu tiên tính dễ hiểu; ứng dụng sản xuất có thể chọn index map hoặc primitive sort và cần test lại mọi invariant tương ứng.

### 5.1. File minh họa `SensorColumns.java`

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public final class SensorColumns {
    // Hàng logic của oracle: null khác một giá trị nguyên 0.
    public record Sample(long id, long timestampMillis, Integer reading) {}

    private long[] ids;
    private long[] timestamps;
    private int[] readings;
    private boolean[] present;
    private int size;

    public SensorColumns(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("Capacity âm");
        }
        ids = new long[initialCapacity];
        timestamps = new long[initialCapacity];
        readings = new int[initialCapacity];
        present = new boolean[initialCapacity];
    }

    public int size() {
        return size;
    }

    public int indexOfId(long id) {
        for (int row = 0; row < size; row++) {
            if (ids[row] == id) {
                return row;
            }
        }
        return -1;
    }

    public void append(long id, long timestampMillis, Integer reading) {
        if (id <= 0 || timestampMillis < 0) {
            throw new IllegalArgumentException("ID/thời gian không hợp lệ");
        }
        if (indexOfId(id) >= 0) {
            throw new IllegalArgumentException("ID trùng: " + id);
        }
        int nextSize = Math.addExact(size, 1);
        ensureCapacity(nextSize);

        ids[size] = id;
        timestamps[size] = timestampMillis;
        readings[size] = reading == null ? 0 : reading;
        present[size] = reading != null;
        size = nextSize;
    }

    private void ensureCapacity(int required) {
        if (required <= ids.length) {
            return;
        }
        long target = Math.max(
            (long) required, Math.min(
                (long) Integer.MAX_VALUE, (long) ids.length * 2 + 1));
        int capacity = (int) target;
        // Cấp phát toàn bộ trước; không làm đổi kích thước logic.
        long[] newIds = Arrays.copyOf(ids, capacity);
        long[] newTimestamps = Arrays.copyOf(timestamps, capacity);
        int[] newReadings = Arrays.copyOf(readings, capacity);
        boolean[] newPresent = Arrays.copyOf(present, capacity);
        ids = newIds;
        timestamps = newTimestamps;
        readings = newReadings;
        present = newPresent;
    }

    public void setReading(int row, Integer reading) {
        Objects.checkIndex(row, size);
        readings[row] = reading == null ? 0 : reading;
        present[row] = reading != null;
    }

    private void copyRow(int from, int to) {
        ids[to] = ids[from];
        timestamps[to] = timestamps[from];
        readings[to] = readings[from];
        present[to] = present[from];
    }

    private void clearRow(int row) {
        ids[row] = 0L;
        timestamps[row] = 0L;
        readings[row] = 0;
        present[row] = false;
    }

    // Stable: các hàng đứng sau dịch trái một vị trí.
    public void removeStable(int row) {
        Objects.checkIndex(row, size);
        int count = size - row - 1;
        if (count > 0) {
            System.arraycopy(ids, row + 1, ids, row, count);
            System.arraycopy(timestamps, row + 1, timestamps, row, count);
            System.arraycopy(readings, row + 1, readings, row, count);
            System.arraycopy(present, row + 1, present, row, count);
        }
        size--;
        clearRow(size);
    }

    // Swap-remove: không giữ thứ tự của các hàng.
    public void removeSwap(int row) {
        Objects.checkIndex(row, size);
        int last = size - 1;
        if (row != last) {
            copyRow(last, row);
        }
        size--;
        clearRow(size);
    }

    // order[newRow] = oldRow. Phải validate permutation trước khi sửa.
    public void reorder(int[] requestedOrder) {
        Objects.requireNonNull(requestedOrder, "order");
        if (requestedOrder.length != size) {
            throw new IllegalArgumentException("Độ dài permutation sai");
        }
        int[] order = requestedOrder.clone();
        boolean[] seen = new boolean[size];
        for (int oldRow : order) {
            if (oldRow < 0 || oldRow >= size || seen[oldRow]) {
                throw new IllegalArgumentException(
                    "Permutation ngoài miền hoặc có chỉ số trùng");
            }
            seen[oldRow] = true;
        }

        long[] nextIds = new long[ids.length];
        long[] nextTimes = new long[timestamps.length];
        int[] nextReadings = new int[readings.length];
        boolean[] nextPresent = new boolean[present.length];
        for (int newRow = 0; newRow < size; newRow++) {
            int oldRow = order[newRow];
            nextIds[newRow] = ids[oldRow];
            nextTimes[newRow] = timestamps[oldRow];
            nextReadings[newRow] = readings[oldRow];
            nextPresent[newRow] = present[oldRow];
        }
        // Chỉ một writer: thay các mảng sau khi đã dựng đầy đủ.
        ids = nextIds;
        timestamps = nextTimes;
        readings = nextReadings;
        present = nextPresent;
    }

    public void sortByTimeThenId() {
        Integer[] order = new Integer[size];
        for (int row = 0; row < size; row++) {
            order[row] = row;
        }
        Arrays.sort(order,
            Comparator.comparingLong((Integer row) -> timestamps[row])
                .thenComparingLong(row -> ids[row]));
        int[] permutation = new int[size];
        for (int row = 0; row < size; row++) {
            permutation[row] = order[row];
        }
        reorder(permutation);
    }

    public Sample sampleAt(int row) {
        Objects.checkIndex(row, size);
        return new Sample(
            ids[row],
            timestamps[row],
            present[row] ? readings[row] : null);
    }

    // Snapshot giá trị độc lập cho test; không trả các mảng nội bộ.
    public List<Sample> rows() {
        List<Sample> result = new ArrayList<>(size);
        for (int row = 0; row < size; row++) {
            result.add(sampleAt(row));
        }
        return List.copyOf(result);
    }
}
```

### 5.2. Vì sao đây là đối tượng thích hợp để kiểm thử?

Tất cả các thao tác có điểm kiểm tra rõ:

- `append` kiểm tra ID và cấp capacity trước khi tăng `size`.
- `removeStable` dịch **mọi cột** với cùng số phần tử; `removeSwap` di chuyển **nguyên hàng**.
- `reorder` xác nhận song ánh trước khi tạo bốn mảng mới và áp cùng chỉ số nguồn.
- `sortByTimeThenId` tạo permutation từ khóa sort, không sort riêng `timestamps[]`.
- `sampleAt` và `rows()` dùng `present` để khôi phục `null` mà không nhầm với `0`.

**Giới hạn:** Đây là lớp mutable **không thread-safe**. Việc cập nhật nhiều field không phải một phép ghi nguyên tử trong Java Memory Model. Test đa luồng phải gắn với cách đồng bộ thực tế như lock, immutable snapshot hoặc một single-writer barrier; không lấy việc các unit test đơn luồng chạy tốt làm bằng chứng an toàn đa luồng.

## 6. JUnit Jupiter 5: kiểm thử từng thao tác và đối chiếu oracle

Đoạn dưới là một test class đầy đủ cho `SensorColumns`. Mỗi assert so sánh những `Sample` bất biến, bao gồm ID, timestamp và reading có thể là `null`.

Giả sử dự án Java 17 đã cấu hình **JUnit Jupiter 5** và có hai tệp minh họa:

```text
src/main/java/SensorColumns.java
src/test/java/SensorColumnsTest.java
```

Đặt hai lớp trong cùng package (hoặc cùng default package như mã minh họa). Hệ thống build cần có dependency của JUnit Jupiter và test runner tương ứng. **Đừng nhầm việc tài liệu chứa test với việc test đã được biên dịch/chạy**: phải thực thi chúng trong môi trường của dự án để xác nhận.

### 6.1. File minh họa `SensorColumnsTest.java`

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Random;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SensorColumnsTest {
    private static SensorColumns.Sample s(
            long id, long timestamp, Integer reading) {
        return new SensorColumns.Sample(id, timestamp, reading);
    }

    @Test
    void appendGrowingCapacityMustPreserveWholeRows() {
        SensorColumns columns = new SensorColumns(0);
        // Capacity = 0, rồi tăng nhiều lần.
        columns.append(11, 200, null);
        columns.append(12, 100, 0);
        columns.append(13, 300, -7);

        List<SensorColumns.Sample> expected = List.of(
            s(11, 200, null),
            s(12, 100, 0),
            s(13, 300, -7)
        );
        assertEquals(3, columns.size());
        assertEquals(expected, columns.rows());
        assertEquals(0, columns.indexOfId(11));
        assertEquals(1, columns.indexOfId(12));

        // Missing khác một phép đo thật có giá trị 0.
        assertNull(columns.sampleAt(0).reading());
        assertEquals(Integer.valueOf(0), columns.sampleAt(1).reading());

        // Lỗi không được thay đổi một row đã tồn tại.
        assertThrows(IllegalArgumentException.class,
            () -> columns.append(12, 400, 9));  // ID trùng.
        assertThrows(IllegalArgumentException.class,
            () -> columns.append(0, 400, 9));   // ID không hợp lệ.
        assertThrows(IllegalArgumentException.class,
            () -> columns.append(14, -1, 9));  // Thời gian âm.
        assertEquals(expected, columns.rows());
        assertEquals(3, columns.size());
    }

    @Test
    void stableRemoveMustShiftEveryColumnTogether() {
        SensorColumns columns = new SensorColumns(2);
        columns.append(10, 40, 1);
        columns.append(20, 30, null);
        columns.append(30, 20, 0);
        columns.append(40, 10, -4);

        columns.removeStable(1); // Xóa ID=20, giữ thứ tự còn lại.
        assertEquals(List.of(
            s(10, 40, 1),
            s(30, 20, 0),
            s(40, 10, -4)
        ), columns.rows());

        columns.removeStable(0); // Xóa đầu.
        assertEquals(List.of(
            s(30, 20, 0),
            s(40, 10, -4)
        ), columns.rows());

        columns.removeStable(1); // Xóa cuối.
        columns.removeStable(0); // Xóa hàng duy nhất còn lại.
        assertEquals(List.of(), columns.rows());
        assertEquals(0, columns.size());
        assertThrows(IndexOutOfBoundsException.class,
            () -> columns.removeStable(0));
    }

    @Test
    void swapRemoveMustMoveWholeLastRowNotJustOneField() {
        SensorColumns columns = new SensorColumns(4);
        columns.append(10, 40, 1);
        columns.append(20, 30, 2);
        columns.append(30, 20, null);
        columns.append(40, 10, 0);

        columns.removeSwap(1); // Hàng cuối (ID=40) vào row 1.
        assertEquals(List.of(
            s(10, 40, 1),
            s(40, 10, 0),
            s(30, 20, null)
        ), columns.rows());
        assertEquals(-1, columns.indexOfId(20));
        assertEquals(1, columns.indexOfId(40));

        columns.removeSwap(2); // Xóa đúng hàng cuối.
        assertEquals(List.of(
            s(10, 40, 1),
            s(40, 10, 0)
        ), columns.rows());

        columns.removeSwap(0);
        assertEquals(List.of(s(40, 10, 0)), columns.rows());
        columns.removeSwap(0);
        assertEquals(List.of(), columns.rows());
    }

    @Test
    void sortMustKeepReadingAndPresenceWithTheirIds() {
        SensorColumns columns = new SensorColumns(0);
        columns.append(40, 200, null);
        columns.append(20, 100, 0);
        columns.append(30, 200, -5);
        columns.append(10, 100, 7);

        assertEquals(3, columns.indexOfId(10));
        List<SensorColumns.Sample> beforeSort = columns.rows();
        columns.sortByTimeThenId();

        assertEquals(List.of(
            s(10, 100, 7),
            s(20, 100, 0),
            s(30, 200, -5),
            s(40, 200, null)
        ), columns.rows());
        assertEquals(0, columns.indexOfId(10));
        assertEquals(3, columns.indexOfId(40));
        assertEquals(beforeSort.size(), columns.size());

        // Snapshot cũ không bị sửa do những mảng nội bộ được sort.
        assertEquals(s(40, 200, null), beforeSort.get(0));

        List<SensorColumns.Sample> sorted = columns.rows();
        columns.sortByTimeThenId(); // Idempotence.
        assertEquals(sorted, columns.rows());
    }

    @Test
    void permutationMustBeBijectiveAndInvalidOnesDoNothing() {
        SensorColumns columns = new SensorColumns(3);
        columns.append(11, 10, 0);
        columns.append(22, 20, null);
        columns.append(33, 30, 8);

        List<SensorColumns.Sample> original = columns.rows();
        columns.reorder(new int[] {2, 0, 1});
        assertEquals(List.of(
            s(33, 30, 8), s(11, 10, 0), s(22, 20, null)
        ), columns.rows());

        // Inverse của [2,0,1] là [1,2,0].
        columns.reorder(new int[] {1, 2, 0});
        assertEquals(original, columns.rows());

        assertThrows(IllegalArgumentException.class,
            () -> columns.reorder(new int[] {0, 0, 2}));
        assertThrows(IllegalArgumentException.class,
            () -> columns.reorder(new int[] {0, 1, 3}));
        assertThrows(IllegalArgumentException.class,
            () -> columns.reorder(new int[] {1, 0}));
        assertThrows(NullPointerException.class,
            () -> columns.reorder(null));
        assertEquals(original, columns.rows());

        // Identity không đổi dữ liệu.
        columns.reorder(new int[] {0, 1, 2});
        assertEquals(original, columns.rows());
    }

    @Test
    void changingPresenceMustNotChangeRowIdentity() {
        SensorColumns columns = new SensorColumns(1);
        columns.append(7, 1234, null);

        columns.setReading(0, 0);
        assertEquals(List.of(s(7, 1234, 0)), columns.rows());

        columns.setReading(0, -9);
        assertEquals(List.of(s(7, 1234, -9)), columns.rows());

        columns.setReading(0, null);
        assertEquals(List.of(s(7, 1234, null)), columns.rows());
        assertThrows(IndexOutOfBoundsException.class,
            () -> columns.setReading(1, 5));
        assertEquals(List.of(s(7, 1234, null)), columns.rows());
    }

    @Test
    void emptyAndInvalidOperationsHaveDefinedBehavior() {
        assertThrows(IllegalArgumentException.class,
            () -> new SensorColumns(-1));

        SensorColumns empty = new SensorColumns(0);
        empty.sortByTimeThenId();
        empty.reorder(new int[0]);
        assertEquals(List.of(), empty.rows());
        assertEquals(-1, empty.indexOfId(99));
        assertThrows(IndexOutOfBoundsException.class,
            () -> empty.sampleAt(0));
        assertThrows(IndexOutOfBoundsException.class,
            () -> empty.removeSwap(-1));
        assertEquals(List.of(), empty.rows());
    }

    @Test
    void randomizedOperationTraceMatchesIndependentRowModel() {
        Comparator<SensorColumns.Sample> comparator =
            Comparator.comparingLong(
                SensorColumns.Sample::timestampMillis)
                .thenComparingLong(SensorColumns.Sample::id);

        // Seed cố định giúp tái lập chính xác khi thất bại.
        for (int trial = 0; trial < 24; trial++) {
            long seed = 0x5EED_2026L + trial;
            Random random = new Random(seed);
            SensorColumns actual = new SensorColumns(0);
            List<SensorColumns.Sample> expected = new ArrayList<>();
            long nextId = 1L;

            for (int step = 0; step < 700; step++) {
                // Cân bằng xác suất thêm/xóa để có cả bảng nhiều hàng.
                int op = expected.isEmpty() ? 0 : random.nextInt(7);
                switch (op) {
                    case 0, 6 -> { // Append.
                        long id = nextId++;
                        long time = random.nextInt(80);
                        Integer reading = random.nextInt(4) == 0
                            ? null : random.nextInt(21) - 10;
                        actual.append(id, time, reading);
                        expected.add(s(id, time, reading));
                    }
                    case 1 -> { // Stable remove.
                        int row = random.nextInt(expected.size());
                        actual.removeStable(row);
                        expected.remove(row);
                    }
                    case 2 -> { // Swap-remove.
                        int row = random.nextInt(expected.size());
                        int last = expected.size() - 1;
                        actual.removeSwap(row);
                        expected.set(row, expected.get(last));
                        expected.remove(last);
                    }
                    case 3 -> { // Sort.
                        actual.sortByTimeThenId();
                        expected.sort(comparator);
                    }
                    case 4 -> { // Reorder với permutation ngẫu nhiên.
                        int n = expected.size();
                        int[] order = new int[n];
                        for (int i = 0; i < n; i++) {
                            order[i] = i;
                        }
                        for (int i = n - 1; i > 0; i--) {
                            int j = random.nextInt(i + 1);
                            int temp = order[i];
                            order[i] = order[j];
                            order[j] = temp;
                        }
                        actual.reorder(order);
                        List<SensorColumns.Sample> old =
                            new ArrayList<>(expected);
                        for (int i = 0; i < n; i++) {
                            expected.set(i, old.get(order[i]));
                        }
                    }
                    case 5 -> { // Update presence/value.
                        int row = random.nextInt(expected.size());
                        SensorColumns.Sample old = expected.get(row);
                        Integer reading = random.nextInt(4) == 0
                            ? null : random.nextInt(21) - 10;
                        actual.setReading(row, reading);
                        expected.set(row,
                            s(old.id(), old.timestampMillis(), reading));
                    }
                    default -> throw new AssertionError("Sai loại lệnh");
                }
                assertEquals(expected, actual.rows(),
                    "seed=" + seed + ", step=" + step + ", op=" + op);
                assertEquals(expected.size(), actual.size());
            }
        }
    }
}
```

### 6.2. Các test kiểm tra được điều gì?

**Append + capacity:** Bắt đầu capacity 0 buộc code tăng capacity. Kiểm tra các hàng cũ còn nguyên và lỗi duplicate/ID âm/timestamp âm không phá trạng thái.

**Stable remove:** Xóa lần lượt hàng giữa, đầu, cuối và hàng duy nhất; kiểm tra thứ tự và toàn bộ các trường còn lại. Nếu chỉ dịch `ids[]` mà quên `present[]`, so sánh `Sample` sẽ thất bại.

**Swap-remove:** Kiểm tra riêng vị trí bị xóa nhận **đúng tất cả trường** của hàng cuối, kể cả trạng thái `null`/0. Nó không dùng expected của stable remove vì hai hợp đồng khác nhau.

**Sort:** Hai timestamp trùng nhau buộc comparator dùng ID làm tie-break. Các giá trị `null`, `0` và `-5` giúp phát hiện việc sắp xếp một cột riêng lẻ.

**Reorder:** Một permutation có expected tự tính, inverse phục hồi trạng thái gốc, và những permutation sai đều bị từ chối **không thay đổi dữ liệu**.

**Trace ngẫu nhiên:** Một test đi qua nhiều trạng thái trung gian; reference model dùng `List<Sample>`, implementation dùng mảng riêng. Khi fail, thông báo cung cấp seed, bước và loại lệnh để điều tra.

### 6.3. Seed cố định giúp tái hiện, nhưng không phải bao phủ tuyệt đối

Seed cố định như `0x5EED_2026L` có hai lợi ích:

- Một lỗi có thể chạy lại chính xác trong CI và trên máy phát triển.
- Khi test fail, có thể lưu seed, bước, lệnh gần nhất, expected và actual trong báo cáo lỗi.

Nhưng một tập seed hữu hạn **không chứng minh** chương trình đúng với mọi dãy thao tác. Nên kết hợp:

1. Các tình huống biên viết tay.
2. Randomized/property-based test có seed tái lập.
3. Mutation testing để biết test có bắt các lỗi cố ý hay không.
4. Kiểm thử integration và concurrency phù hợp với kiến trúc triển khai.

Trong pipeline rộng hơn, có thể dùng thư viện property-based testing như jqwik hoặc QuickTheories, nhưng **không bắt buộc** để triển khai ý tưởng oracle + sinh chuỗi thao tác ở ví dụ này.

## 7. Phân tích một lỗi cụ thể: sort riêng một cột vẫn vượt qua test yếu

Giả sử code sai làm:

```java
Arrays.sort(timestamps, 0, size); // SAI nếu không di chuyển các cột khác.
```

Test yếu:

```java
assertEquals(4, columns.size());
assertTrue(isAscending(timestamps));
```

Test sẽ xanh nếu timestamp đã được sắp, dù `sensorId=40` có thể đang nhận timestamp của `sensorId=10`.

Test mạnh hơn dùng các giá trị phân biệt để nhận ra nguồn gốc:

```text
Input:
  (id=40, time=200, reading=MISSING)
  (id=20, time=100, reading=0)
  (id=30, time=200, reading=-5)
  (id=10, time=100, reading=7)

Expected sau sort time, rồi id:
  (id=10, time=100, reading=7)
  (id=20, time=100, reading=0)
  (id=30, time=200, reading=-5)
  (id=40, time=200, reading=MISSING)
```

Nếu chỉ sort một cột, ít nhất một tuple sẽ khác expected. Dữ liệu mẫu được chọn để **khóa sort không trùng hoàn toàn và reading không trùng hết**, khiến lỗi lệch cột khó ẩn hơn.

### 7.1. Mutation testing: cố ý tạo sai lệch

Các mutation đơn giản để kiểm tra độ nhạy của test:

| Mutation trong implementation | Test nên fail |
| --- | --- |
| Bỏ `System.arraycopy(present, ...)` trong stable remove. | `stableRemoveMustShiftEveryColumnTogether` và random trace. |
| Swap riêng `ids[]` nhưng không copy `readings[]`. | `swapRemoveMustMoveWholeLastRowNotJustOneField`. |
| Đảo chiều `order[newRow] = oldRow` thành `order[oldRow] = newRow`. | Permutation test bằng tay và random trace. |
| Chỉ sort `timestamps[]`. | `sortMustKeepReadingAndPresenceWithTheirIds`. |
| Biến `null` thành `0` trong `rows()`. | Append, sort và presence tests. |
| Cho phép duplicate ID khi append. | Append invalid-input test. |
| Quên giảm `size` sau remove. | Size và rows asserts. |
| Cho phép permutation có index trùng. | Invalid permutation test. |

Mutation testing không có nghĩa phải giữ mã sai trong sản phẩm. Đó là cách đánh giá liệu bộ kiểm thử có **khả năng phát hiện lỗi có chủ đích**. Một mutation bị “sống sót” có thể gợi ý thiếu tình huống test hoặc mutation tương đương về semantics; cần xem xét, không chỉ chạy theo phần trăm.

## 8. Kiểm thử các cấu trúc phụ: bitmap, ID → row và chỉ số vật lý

Trong sản phẩm thực, một bảng SoA có thể nhiều hơn bốn cột. Nó còn chứa validity `BitSet`, index `Map<ID, row>`, sparse-set cho ECS, offset tới vùng dữ liệu ngoài heap hoặc metadata phiên bản. **Những cấu trúc phụ này cũng dùng chung ánh xạ row** và phải được đưa vào ma trận test.

### 8.1. Validity bitmap phải dịch theo hàng, không chỉ xóa một bit

Nếu `present` được lưu bằng `BitSet`:

```java
// Minh họa một thao tác SAI khi removeStable(row):
present.clear(row); // Không dịch những bit ở hàng row+1 trở đi.
```

Ví dụ:

```text
Trước stable remove(row 1):
id:          [10, 20, 30, 40]
reading:     [ 7,  0,  0, -3]
present:     [ T,  F,  T,  F]

Expected sau xóa ID=20:
id:          [10, 30, 40]
reading:     [ 7,  0, -3]
present:     [ T,  T,  F]
```

Chỉ `clear(1)` sẽ để validity tại hàng 1 bằng false, làm mất phép đo 0 hợp lệ của ID 30. Với bitmap, test phải bao phủ **dịch bit**, **swap bit** và **reorder bit** cùng các cột.

### 8.2. Index `ID -> row` phải được cập nhật sau sort và xóa

Nếu có `rowById`, hãy kiểm thử hai chiều:

1. Với mỗi row hợp lệ, `rowById.get(ids[row]) == row`.
2. Với mỗi entry trong `rowById`, row thuộc `[0, size)` và `ids[row] == id`.
3. Không có ID đã bị xóa trong index.
4. Số entry bằng số ID logic hợp lệ, nếu ID là duy nhất.

Ví dụ sau swap-remove ID 20 trong `[10,20,30,40]`, ID 40 chuyển từ row 3 tới row 1. Một lỗi quên cập nhật map sẽ khiến lookup 40 trả row 3 dù `size` chỉ còn 3; hoặc tệ hơn, trả một row vẫn hợp lệ nhưng của entity khác.

### 8.3. Generation handle và lỗi ABA trong ECS

Với ECS, cùng một slot có thể được tái sử dụng. Nếu handle chỉ gồm slot index, một tham chiếu cũ có thể nhìn thấy entity mới (**ABA problem**). Nếu hợp đồng sử dụng `(slot, generation)`:

- Tạo entity mới tại slot trống phải có generation phù hợp.
- Xóa rồi tái sử dụng slot phải làm handle cũ trở nên stale.
- Tìm bằng handle stale phải trả “không tồn tại” hoặc lỗi xác định, không trả component của entity mới.
- Sort/chuyển row vật lý không được đổi identity logic của entity.

**Lưu ý:** `SensorColumns` trong ví dụ dùng ID duy nhất **trong tập hiện hành**, nhưng không cấm tái sử dụng một ID đã xóa ở lần append sau. Nếu sản phẩm yêu cầu ID không bao giờ tái sử dụng hoặc cần generation handle, phải bổ sung cấu trúc và test tương ứng; không giả định ví dụ tự có bảo đảm ấy.

### 8.4. Mảng kích thước cố định và buffer ngoài heap

Nếu dùng `ByteBuffer`, `IntBuffer` hoặc buffer ngoài heap thay cho mảng Java, invariant theo row vẫn vậy, nhưng cần test thêm:

- Byte order, stride/alignment và offset của từng cột.
- Capacity và limit của buffer; không đọc/ghi ngoài vùng đang sở hữu.
- Resize/compaction không để view cũ trỏ vào vùng đã giải phóng.
- Snapshot hoặc shared view có thể quan sát dữ liệu giữa lúc writer cập nhật hay không.

Đặc biệt, test chỉ kiểm tra độ dài mảng Java sẽ không bao phủ lỗi offset khi dữ liệu nằm trong buffer phẳng.

## 9. Tính nguyên tử, lỗi giữa chừng và hợp đồng thất bại

SoA là một nhóm mảng; một thao tác cấu trúc cần được xem như **một thay đổi logic của cả bản ghi**, ngay cả khi bên dưới có nhiều phép ghi. Unit test có thể xác minh input sai bị từ chối trước khi trạng thái logic thay đổi.

### 9.1. Strong exception safety có nghĩa gì?

Với những thao tác được thiết kế có đặc tính này:

> Nếu thao tác báo lỗi, trạng thái quan sát được sau lỗi phải giống trạng thái trước đó.

Ví dụ trong bài:

```java
List<SensorColumns.Sample> before = columns.rows();
assertThrows(IllegalArgumentException.class,
    () -> columns.reorder(new int[] {0, 0, 2}));
assertEquals(before, columns.rows());
```

Lớp `SensorColumns` validate permutation trước khi thay dữ liệu, nên test này phát hiện việc sửa một phần rồi mới ném lỗi do index trùng.

### 9.2. Không dùng exception để che lỗi nhất quán

Một anti-pattern:

```text
try:
    delete from ids[]
    delete from timestamps[]
    delete from readings[]  // exception giữa chừng
catch:
    log "failure"

Hệ thống tiếp tục dùng các mảng đã lệch nhau.
```

Nếu thao tác có khả năng lỗi sau khi đã sửa trạng thái, cần cơ chế phù hợp: validate/reserve trước, dựng bản sao rồi commit, journal/rollback, transaction hoặc cô lập vùng ghi chưa công bố. **Bắt exception mà không phục hồi invariant không phải xử lý lỗi đầy đủ.**

### 9.3. Fault injection

Nếu mã sản xuất dùng allocator tùy biến, I/O, callback, persistence hoặc nhiều bước có thể thất bại, có thể đưa *failure point* vào test:

```text
Failure point A: trước reserve capacity
Failure point B: sau tạo temporary columns, trước commit
Failure point C: khi rebuild ID->row index
Failure point D: trước publish snapshot
```

Với mỗi điểm, xác định kỳ vọng:

- Thất bại **trước commit**: old snapshot không đổi.
- Thất bại **sau commit**: trạng thái mới phải đầy đủ và có thể quan sát nhất quán.
- Nếu hệ thống chấp nhận partial progress trong batch, phải có checkpoint/idempotency để chạy lại; không gọi đó là một atomic operation.

Việc kích hoạt `OutOfMemoryError` làm kỹ thuật fault injection trong JVM thường không đáng tin cho unit test. Nên dùng lớp cấp phát/transaction adapter có thể giả lập lỗi xác định ở ranh giới thay vì cố làm cạn heap.

## 10. Kiểm thử đa luồng: một reader không được thấy hai phiên bản cột

Test đơn luồng xác minh row alignment trong thứ tự command tuần tự. Nhưng nếu writer sắp xếp `ids[]` rồi `timestamps[]`, đồng thời reader truy cập, reader có thể thấy **nửa cũ, nửa mới**. Điều đó xảy ra ngay cả khi implementation đúng trong môi trường single-thread.

### 10.1. Vì sao `volatile size` không đủ?

Việc cập nhật `volatile size` không biến bốn phép ghi/reference assignment thành một transaction nguyên tử. Nếu reader đọc các mảng ở nhiều thời điểm, nó vẫn có thể nhận dữ liệu từ các phiên bản khác nhau. Đây là vấn đề **publication và ownership**, không thể giải quyết chỉ bằng thêm nhiều assert sau khi writer kết thúc.

### 10.2. Những mô hình hợp lệ để thiết kế và test

| Mô hình | Quy tắc | Điều test cần xác minh |
| --- | --- | --- |
| **Single writer + barrier** | Writer hoàn tất structural changes trước khi reader bắt đầu pha tiếp theo. | Reader ở mỗi pha chỉ thấy phiên bản đã commit. |
| **Lock chung** | Cả reader/writer giữ cùng lock trong vùng đọc/ghi trạng thái hàng. | Không có observer đọc nửa thao tác khi writer đang giữ lock. |
| **Immutable snapshot** | Writer dựng toàn bộ state mới rồi publish **một reference**; sau publish không sửa arrays bên trong. | Reader giữ một snapshot xuyên suốt lần đọc và thấy dữ liệu nhất quán. |
| **Double-buffer + fence/barrier** | Writer ghi buffer không được reader dùng; swap tại barrier. | Buffer đang đọc không bị writer sửa sớm; không có reuse trước khi reader xong. |
| **Partition không chồng lấn** | Mỗi worker ghi vùng row của riêng mình; không sort/remove giữa các vòng xử lý. | Không có overlap/write race, snapshot kết quả ghép đúng. |

Sơ đồ bất biến snapshot:

```mermaid
flowchart LR
    W["Writer: dựng trọn State v2"] --> V["Validate invariant"]
    V --> P["Publish một State reference"]
    P --> R2["Reader mới giữ v2"]
    OLD["Reader cũ giữ State v1"] --> Q["Đọc đủ mọi cột từ v1"]
    R2 --> Q2["Đọc đủ mọi cột từ v2"]
```

### 10.3. Test concurrency có kiểm soát, không dựa vào `Thread.sleep`

Để kiểm tra một implementation có lock hoặc snapshot:

1. Tạo trạng thái `v1` với hai bản ghi đủ khác nhau để nhận diện.
2. Dùng `CountDownLatch`/`CyclicBarrier` để điều phối thời điểm reader lấy snapshot và writer chuẩn bị `v2`.
3. Reader giữ **cùng một snapshot reference** khi đọc tất cả các cột; writer publish `v2` một lần theo contract.
4. Assert reader đã lấy `v1` thấy **toàn bộ v1**, reader sau publish thấy **toàn bộ v2**; không được có “ID của v2, value của v1”.
5. Đặt timeout để tránh test treo khi synchronization sai.

Không nên test bằng cách cho hai thread lặp triệu lần và hy vọng race tự xuất hiện; test xanh không chứng minh không có race. Các stress test và công cụ phân tích concurrency có thể bổ trợ, nhưng bảo đảm chính đến từ **thiết kế đồng bộ và quan hệ happens-before**.

### 10.4. Snapshot copy có nghĩa gì?

Hàm `rows()` trong ví dụ tạo ra `List<Sample>` bất biến ở **thời điểm một thread sở hữu đang đọc**. Danh sách sau khi tạo không đổi khi bảng bị sort. Nhưng nếu writer sửa các mảng **trong lúc** `rows()` đang chạy, nó có thể ghép các trường từ hai trạng thái. Không được dùng `rows()` như một “atomic snapshot” đa luồng khi lớp chưa có lock/publication đúng.

## 11. Kiểm thử cấu trúc trước khi benchmark

SoA được chọn vì có thể tăng tính cục bộ, giảm overhead object và thuận lợi cho vòng lặp batch/SIMD. Nhưng benchmark không có giá trị nếu data alignment sai.

### 11.1. Chi phí các thao tác theo số hàng

| Thao tác | Độ phức tạp khái quát | Chi phí đặc thù |
| --- | --- | --- |
| Append trong capacity có sẵn | `O(1)` theo số cột cố định, nếu không tính tìm ID | Ví dụ phải scan tìm duplicate ID `O(N)`. |
| Append khi tăng capacity | `O(N)` cho lần resize | Copy toàn bộ các mảng. |
| Stable remove tại row `r` | `O(N-r)` với số cột cố định | Dịch các đoạn mảng; bandwidth. |
| Swap-remove | `O(1)` với số cột cố định | Copy một hàng, không giữ thứ tự. |
| Sort theo comparator | Thường `O(N\log N)` khi dùng comparison sort | Sort `Integer[]` tạo boxing; reorder cần thêm `O(N)`. |
| Reorder bằng mảng mới | `O(N)` mỗi cột | Cấp bộ nhớ tạm, copy theo permutation. |
| Tạo `rows()` cho test | `O(N)` | Tạo object để quan sát; không đưa vào hot path benchmark nếu không chủ ý. |
| Tra ID bằng scan | `O(N)` | Muốn lookup nhanh cần index và thêm test đồng bộ index. |

Con số `O(1)` của append chỉ đúng **nếu không tính việc duyệt ID để chống trùng** trong phiên bản minh họa. Một bài kiểm thử hiệu năng nên tách các yếu tố: kiểm tra ID, reserve capacity, copy khi reorder, vòng xử lý trên các cột và chi phí GC.

### 11.2. So sánh performance không được đổi semantics

Nếu thay stable remove bằng swap-remove để nhanh hơn, test phải xác nhận workload **không yêu cầu bảo toàn thứ tự**. Nếu ứng dụng cần duyệt theo thời gian, swap-remove có thể phá kết quả dù mọi cột vẫn khớp nhau.

Tương tự, có thể chuyển từ `boolean[] present` sang bitmap để tiết kiệm RAM; nhưng test `missing` vs `0`, permutation và compaction phải tiếp tục xanh trước khi chấp nhận cải thiện bộ nhớ.

### 11.3. Một bộ benchmark phù hợp

Đo trên nhiều kích thước và phân bố:

- `N = 0, 1, 100, 10.000, 1.000.000`, tùy tài nguyên máy.
- Append có/không resize; tần suất duplicate check.
- Xóa đầu/giữa/cuối; stable so với swap theo hợp đồng.
- Sort dữ liệu đã sắp, đảo ngược, ngẫu nhiên và nhiều timestamp trùng.
- Giá trị hợp lệ/missing xen kẽ; working set vừa và vượt cache.
- Reorder identity, reverse và permutation ngẫu nhiên.

Đối với JVM, dùng warmup, nhiều iteration/fork và công cụ như **JMH** khi cần so sánh microbenchmark. Ghi allocation rate, GC, memory peak và throughput/latency. Việc bật SIMD/JIT chỉ có giá trị khi kết quả **đã được đối chiếu đúng** với oracle trên cùng input; không suy ra tính đúng từ kết quả tốc độ.

### 11.4. ECS và batch structural changes

Trong ECS, các component có thể dùng chung mapping entity→row hoặc archetype/chunk storage. Khi thêm/xóa component hay xóa entity, các row có thể di chuyển. Cần test:

- Mỗi entity có đúng các component theo hợp đồng sau playback command.
- Query đang duyệt không bị invalidation ngoài chính sách engine.
- Entity ID/generation không bị ghép nhầm với component của entity khác.
- Thứ tự command và điểm barrier được xác định; hai command xung đột được xử lý theo chính sách.
- Nếu engine thực hiện batch compaction, mọi cột component và metadata di chuyển đồng bộ.

SIMD có thể làm nhanh thao tác số trên cột, nhưng **không xác nhận các cột đang cùng mô tả một entity**. Test semantic alignment phải độc lập với benchmark SIMD.

## 12. Các ngộ nhận khi kiểm thử nhiều mảng cùng chỉ mục

| Ngộ nhận / sai lầm | Vì sao test dễ bỏ sót | Cách khắc phục |
| --- | --- | --- |
| “Mọi array cùng length nghĩa là khớp.” | Sắp lệch từng cột vẫn cùng độ dài. | So mọi row với oracle theo ID. |
| “Số hàng trước/sau remove đúng là đủ.” | Xóa nhầm row hoặc dịch thiếu một cột vẫn giữ size mong muốn. | Kiểm tra tuple đầy đủ và ID đã xóa. |
| “Sort tăng dần là đúng.” | Một cột tăng dần nhưng không cùng bản ghi. | So expected tuple; test timestamp trùng và tie-break. |
| “Swap-remove và stable remove phải trả cùng thứ tự.” | Hai hợp đồng khác nhau. | Viết expected riêng cho từng chiến lược. |
| “Giá trị `0` tức là không có dữ liệu.” | Mất phép đo 0 hợp lệ. | Presence column/bitmap; test cả `null` và 0. |
| “Sau sort, row index vẫn là identity.” | Row index thay đổi. | Dùng stable ID hoặc generation handle. |
| “Oracle dùng cùng arraycopy với implementation cũng độc lập.” | Cùng lỗi có thể xuất hiện ở expected và actual. | Oracle `List<Sample>`, golden examples, properties. |
| “Mọi test pass một lần nghĩa là race-free.” | Race phụ thuộc lịch thực thi. | Đồng bộ đúng, latch/barrier, snapshot tests. |
| “`volatile size` đủ làm bốn mảng thành nguyên tử.” | Ghi nhiều reference không commit cùng lúc. | Publish một immutable State hoặc lock. |
| “Test invalid permutation chỉ cần bắt exception.” | Trạng thái có thể đã bị sửa một phần. | Lưu before, assert after equals before. |
| “Random seed thay đổi mỗi lần sẽ tìm được nhiều lỗi hơn.” | Fail khó tái lập và so sánh regression. | Lưu seed; dùng bộ seed cố định + fuzz bổ sung. |
| “Benchmark nhanh hơn nghĩa là thuật toán đúng.” | Có thể bỏ hàng, bỏ validity hoặc sai sort. | Test semantic equivalence rồi mới đo. |
| “BitSet.clear(row) tự dịch bit của các row sau.” | Chỉ xóa bit tại row đó. | Test dịch/rebuild validity cùng cột. |
| “Đổi sang SoA chắc chắn tăng tốc.” | Layout phụ thuộc workload, số cột, update pattern. | Đo đọc, ghi, copy, GC và toàn pipeline. |

## 13. Checklist thực hiện kiểm thử trước khi giao tính năng

```text
Các cột nào dùng chung row index?
Row index có thể thay đổi sau remove/reorder/sort không?
ID logic có duy nhất và ổn định trong phạm vi nào?
Có generation handle hoặc slot reuse không?
Miền row [0, size) và capacity có được phân biệt rõ?
Giá trị null/missing/zero được biểu diễn ra sao?
Append có xác thực ID/field và commit toàn bộ row?
Capacity growth giữ nguyên các row cũ?
Stable remove có giữ thứ tự các hàng còn lại?
Swap-remove có copy nguyên hàng cuối và cập nhật ID map?
Sort dùng comparator/tie-break nào, có xử lý key trùng?
Permutation có đủ size, không trùng và không ngoài miền?
Validity bitmap có chuyển theo cùng permutation/compaction?
Input sai có bị từ chối trước khi sửa trạng thái?
Có test đầu/giữa/cuối/rỗng/1 hàng và các giới hạn kiểu số?
Có golden examples và oracle khác representation?
Có property tests, random sequence với seed có thể tái lập?
Có mutation test để phát hiện việc bỏ quên một cột?
Reader/writer có lock, barrier hoặc immutable snapshot?
Snapshot có giữ nhất quán giữa các cột qua mọi reader?
Có kiểm tra index phụ, ECS handle và stale references?
Benchmark có giữ cùng semantics và được chạy sau test đúng?
CI lưu seed, bước lỗi, input, expected và actual để điều tra?
```

## 14. Bài tập tổng hợp

Một bộ cảm biến lưu các cột `id[]`, `time[]`, `reading[]` và `present[]`. Quy tắc là ID dương, không trùng trong tập hiện tại; timestamp không âm; một phép đo có thể thiếu; `0` là giá trị hợp lệ.

**Vết thao tác ban đầu:**

```text
append(id=10, time=300, reading=MISSING)
append(id=20, time=100, reading=0)
append(id=30, time=200, reading=9)
append(id=40, time=100, reading=-3)

sortByTimeThenId()
removeStable(row=1)
append(id=50, time=150, reading=-1)
removeSwap(row=0)
```

### 14.1. Yêu cầu

1. Viết danh sách row kỳ vọng **sau từng command**, không chỉ sau command cuối.
2. Sau sort, hãy lý giải tie-break khi `id=20` và `id=40` đều có `time=100`.
3. Sau stable remove, xác định ID nào bị xóa và thứ tự còn lại.
4. Sau swap-remove ở row 0, xác định **toàn bộ** hàng cuối nào được di chuyển, bao gồm validity.
5. Viết test so sánh actual `rows()` với một oracle dùng `List<Sample>`.
6. Thêm test permutation `[2,0,1]` và inverse tương ứng; thử permutation trùng và index âm, xác nhận trạng thái không đổi khi lỗi.
7. Cố ý bỏ thao tác copy validity trong swap-remove rồi chứng minh test fail.
8. Mở rộng mô hình thêm `Map<ID, row>` và viết invariant hai chiều sau mọi thao tác.
9. Giả lập writer sort ở giữa lượt đọc và thiết kế cách publication snapshot có thể kiểm thử **xác định**.
10. Nếu buộc giữ thứ tự thời gian cho hệ thống cảnh báo, giải thích vì sao swap-remove có thể không phù hợp dù nhanh hơn.

### 14.2. Đáp án tham chiếu cho vết thao tác

Sau sort theo `time` tăng, rồi `id` tăng:

```text
(20, 100, 0)
(40, 100, -3)
(30, 200, 9)
(10, 300, MISSING)
```

Sau `removeStable(row=1)`, ID 40 bị xóa và thứ tự ba hàng khác giữ nguyên:

```text
(20, 100, 0)
(30, 200, 9)
(10, 300, MISSING)
```

Sau append ID 50:

```text
(20, 100, 0)
(30, 200, 9)
(10, 300, MISSING)
(50, 150, -1)
```

Sau `removeSwap(row=0)`, ID 20 bị xóa; hàng cuối ID 50 chuyển tới row 0:

```text
(50, 150, -1)
(30, 200, 9)
(10, 300, MISSING)
```

Ở kết quả cuối, dữ liệu **không còn được sắp theo timestamp** vì swap-remove không giữ thứ tự. Điều này không phải lỗi của thuật toán swap-remove nếu hợp đồng cho phép đổi thứ tự; nhưng là lỗi thiết kế nếu consumer tiếp tục giả định mảng đã được sort.

**Kết luận:** Khi nhiều mảng dùng chung chỉ mục, kiểm thử phải chứng minh rằng **mỗi ID logic luôn đi cùng đúng mọi trường dữ liệu và trạng thái hiện diện** sau append, stable remove, swap-remove, reorder, sort và compact. Chỉ kiểm tra `size` hay một cột là không đủ. Hãy kết hợp golden examples, oracle theo hàng bất biến, kiểm thử thuộc tính và chuỗi thao tác có seed, bổ sung lỗi đầu vào, cấu trúc index/bitmap và ranh giới đồng bộ. Sau khi tính đúng được xác nhận, mới đánh giá tác động của bố trí theo cột tới cache locality, ECS, batch, SIMD và hiệu năng JVM.
