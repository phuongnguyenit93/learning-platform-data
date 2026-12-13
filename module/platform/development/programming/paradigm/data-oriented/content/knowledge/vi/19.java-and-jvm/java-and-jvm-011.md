# Giữ API có kiểu rõ trong khi thay đổi biểu diễn bên trong

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **hợp đồng API công khai** với **biểu diễn dữ liệu nội bộ**, hiểu vì sao giữ nguyên API không đồng nghĩa giữ nguyên mọi chi tiết triển khai.
2. Thiết kế API Java có kiểu rõ bằng `record`, `interface`, `Optional`, kiểu dữ liệu miền và phương thức có ngữ nghĩa cụ thể, thay vì rò rỉ `Object`, `Map<String,Object>` hoặc con trỏ nội bộ.
3. Chuyển một mô hình lưu trữ **Array of Structures (AoS)** dựa trên đối tượng sang **Structure of Arrays (SoA)** dựa trên mảng primitive mà vẫn giữ kết quả quan sát được.
4. Bảo vệ **invariant, validation, identity, thứ tự, snapshot và quyền sở hữu** khi thay đổi layout, thêm chỉ mục hoặc tối ưu hot path trên JVM.
5. Hiểu ranh giới của `record`, `final`, generic, `List.copyOf`, boxing, bytecode/JIT, garbage collector và Java Memory Model; không coi tính bất biến ở mức type là “đóng băng sâu” mọi dữ liệu.
6. Phân biệt **tương thích nguồn (source compatibility)**, **nhị phân (binary compatibility)**, **hành vi (behavioral compatibility)** và **schema/serialization compatibility**.
7. Xây dựng và đối chiếu hai implementation Java 17 của **cùng một typed interface**, có batch update, tra cứu theo ID, tính thống kê và kiểm thử hồi quy.
8. Đo lợi ích của thay đổi biểu diễn bằng **workload đại diện**, tính đủ chi phí tạo mảng/index, cấp phát, GC, cache locality, băng thông bộ nhớ và chi phí bảo trì.

---

## 1. Một API tốt không bắt người dùng biết dữ liệu nằm ở đâu

Giả sử một hệ thống theo dõi cảm biến có lời gọi:

```java
SensorView view = catalog.find(new SensorId("S-42"))
    .orElseThrow();
```

Người gọi cần biết:

- `SensorId` là định danh hợp lệ.
- `find` có thể không tìm thấy cảm biến.
- `SensorView` chứa dữ liệu đọc được, đơn vị nhiệt độ, trạng thái và phiên bản.
- Phương thức có chính sách lỗi, quyền truy cập và tính nhất quán rõ ràng.

Người gọi **không cần** biết nhiệt độ được lưu trong:

- Một object `Sensor` chứa nhiều field.
- Một mảng `SensorRow[]`.
- Các cột `double[] temperatureC`, `double[] thresholdC`, `byte[] enabled`.
- Một chunk/archetype ECS.
- Một buffer trực tiếp, cấu trúc nén hoặc snapshot được nạp từ file.

Khi hệ thống tăng từ vài trăm lên hàng triệu cảm biến, implementation có thể cần đổi cách bố trí bộ nhớ. Nếu API đã tiết lộ cấu trúc bên trong, mỗi lần đổi layout kéo theo sửa code nghiệp vụ, client, serialization và test ở nhiều nơi.

**Ý tưởng cốt lõi:** công khai **ý nghĩa dữ liệu và phép xử lý**, che giấu **cơ chế lưu trữ**.

Điều này phù hợp với **Data-Oriented Programming (DOP)**: dữ liệu có hợp đồng tường minh, phép xử lý tách khỏi hành vi ngầm, trạng thái biến đổi được quản lý rõ. Nó cũng hỗ trợ **Data-Oriented Design (DOD)**: có thể đổi AoS sang SoA, chỉ mục, batch hoặc SIMD khi mẫu truy cập thực tế cho thấy lợi ích.

### 1.1. API và implementation có thể tiến hóa độc lập

```mermaid
flowchart LR
    A["Application / use case"] --> B["Typed API<br/>SensorCatalog"]
    B --> C["Row-backed<br/>AoS implementation"]
    B --> D["Column-backed<br/>SoA implementation"]
    B --> E["Một implementation khác<br/>sau này"]
    C --> F["Private storage"]
    D --> G["Private primitive arrays"]
    E --> H["Private chunks/index"]
```

Sơ đồ không nói rằng lúc chạy API phải gọi cả ba backend. Thông thường hệ thống chọn **một implementation** qua factory, dependency injection hoặc cấu hình. Người dùng interface làm việc với **một hợp đồng ổn định**.

### 1.2. Có kiểu rõ không có nghĩa tối ưu cho mọi tác vụ

Một API typed tốt có thể trả `List<SensorView>` cho ứng dụng tương tác. Nhưng một hot loop cần quét 10 triệu nhiệt độ có thể chậm nếu mỗi lượt đều tạo 10 triệu `SensorView` object.

Vì vậy ta cần **hai mối quan tâm riêng biệt**:

1. **API cấp miền**: rõ ý nghĩa, dễ kiểm thử, an toàn để tiêu thụ.
2. **Đường xử lý nóng nội bộ**: đọc đúng cột/byte cần thiết, ít cấp phát, locality tốt.

Đừng đánh đổi hợp đồng công khai để tiết kiệm vài phép gán trong một vòng lặp. Thay vào đó, cung cấp **phép xử lý có mục đích** như `scanStatistics()` hoặc một interface batch chuyên biệt.

## 2. Trước khi sửa layout, xác định điều gì là hợp đồng

Một “API không đổi” chỉ có ý nghĩa khi chúng ta biết chính xác những hành vi nào phải giữ.

| Nhóm hợp đồng | Ví dụ | Hậu quả nếu vô tình đổi |
|---|---|---|
| **Kiểu dữ liệu** | `SensorId`, `SensorView`, `Optional<SensorView>` | Caller phải cast/sửa code, mất kiểm tra tĩnh |
| **Đơn vị/miền giá trị** | °C, nhiệt độ trong miền cho phép | Tính sai cảnh báo dù code compile |
| **Identity** | ID không trùng, ID không phụ thuộc slot | Nhầm cảm biến khi reorder/compact |
| **Presence/absence** | Không có ID trả `Optional.empty()` | Chuyển thành `null` hoặc exception ngoài hợp đồng |
| **Thứ tự** | Liệt kê theo thứ tự lúc khởi tạo | Kết quả đổi sau swap-remove |
| **Batch semantics** | Kiểm tra toàn bộ trước khi ghi | Một phần cập nhật dù batch lỗi |
| **Version/snapshot** | Version tăng một lần sau batch thành công | Reader thấy nửa batch, cache stale |
| **Số học** | So sánh `temperature > threshold`, không phải `>=` | Cảnh báo khác tại biên |
| **Sai số** | Kết quả số thực theo policy đã định | Regression khi đổi thứ tự reduction |
| **Thread-safety** | Các lời gọi API được đồng bộ trên một instance | Race khi chuyển sang mảng mutable |
| **Serialization** | DTO có tên/đơn vị/field ổn định | Client JSON/DB schema bị phá |
| **Lỗi** | Lỗi input khác lỗi ID không tồn tại | Caller retry sai hoặc che bug |

Đổi từ object sang primitive array là **thay đổi biểu diễn**, chỉ an toàn nếu các điểm quan sát được vẫn đáp ứng hợp đồng, hoặc việc đổi hợp đồng được **version hóa và thông báo có chủ đích**.

### 2.1. Hợp đồng không chỉ là chữ ký phương thức

Hai implementation có thể cùng khai báo:

```java
List<SensorView> snapshot();
```

nhưng một bản trả các object mutable còn bản kia trả dữ liệu bất biến; một bản giữ thứ tự, bản kia đảo thứ tự; một bản trả live view, bản kia trả point-in-time snapshot.

**Chữ ký giống nhau chưa đủ để tương thích hành vi**. Java compiler không thể chứng minh mọi invariant nghiệp vụ.

### 2.2. Đánh giá từ consumer, không từ field

Để kiểm soát API, hãy hỏi:

- Consumer gọi phương thức vì tác vụ nào?
- Consumer có lưu kết quả qua nhiều frame/request không?
- Consumer có quyền sửa kết quả không?
- Consumer có cần thời gian/phiên bản đọc không?
- Consumer có phụ thuộc thứ tự hay object identity (`==`) không?
- Consumer có serialize record ra JSON hoặc gửi qua mạng không?
- Consumer có chạy trên cùng một process/JVM không?

Nhiều bug khi tối ưu layout đến từ việc **chỉ xem code implementation, không xem cách API được sử dụng**.

## 3. Anti-pattern: xuất cấu trúc nội bộ thành API

### 3.1. Trả trực tiếp mảng để “khỏi copy”

```java
public double[] temperatures() {
    return internalTemperatures; // Rò rỉ mutable buffer.
}
```

Người dùng có thể:

```java
catalog.temperatures()[0] = Double.NaN;
```

Họ vừa bỏ qua validation, version, permission và bất biến “cột này khớp ID ở cột khác”. Khi chuyển sang chunk storage, bạn không còn trả được “mảng duy nhất” theo đúng nghĩa cũ mà không thay hợp đồng.

**Không công khai mảng mutable nội bộ** nếu không thật sự muốn trao quyền sở hữu và nhận trách nhiệm cho hợp đồng ấy.

### 3.2. Trả chỉ số dense như định danh nghiệp vụ

```java
int index = catalog.indexOf(new SensorId("S-42"));
double temperature = temperatures[index];
```

Điều này khóa caller với **quy tắc ánh xạ ID → slot**. Khi thêm/xóa/sort, slot có thể thay đổi. Một ID nghiệp vụ nên duy trì độc lập với vị trí trong bộ nhớ.

Nếu phải trao handle hiệu năng cao, hãy định nghĩa **API handle riêng**, vòng đời, generation/version và các điều kiện vô hiệu hóa một cách tường minh. Đừng giả vờ handle nội bộ là một domain ID vĩnh viễn.

### 3.3. Trả `Map<String,Object>` để “linh hoạt”

```java
Map<String, Object> reading = catalog.read("S-42");
double t = (Double) reading.get("temperature");
```

Dạng này chuyển lỗi tên trường và kiểu từ compile-time sang runtime. Nó có thể phù hợp ở **ranh giới JSON/dữ liệu động**, nhưng không nên là lựa chọn mặc định cho **core API** đã biết schema.

Trong core, ưu tiên:

```java
record SensorView(
    SensorId id,
    double temperatureC,
    double thresholdC,
    boolean enabled,
    long version
) {}
```

Dữ liệu có tên, kiểu và đơn vị rõ; refactor dễ phát hiện lỗi hơn.

## 4. Thiết kế public model: value types, interface và phép đọc có mục đích

### 4.1. Dùng record cho value carrier

Từ Java 16, `record` là một cách cô đọng để định nghĩa lớp mang dữ liệu với các component được công bố qua accessor, constructor, `equals`, `hashCode` và `toString` mặc định.

```java
public record SensorId(String value) {
    public SensorId {
        if (value == null ||
            value.isBlank() ||
            value.length() > 64 ||
            !value.equals(value.trim())) {
            throw new IllegalArgumentException(
                "SensorId không hợp lệ"
            );
        }
    }
}

public record SensorView(
    SensorId id,
    double temperatureC,
    double thresholdC,
    boolean enabled,
    long version
) {}
```

Đây là **kiểu miền và DTO**. ID không chỉ là String bất kỳ; tên `temperatureC` diễn đạt đơn vị °C.

### 4.2. Record không làm mọi dữ liệu bất biến sâu

Record có các field `final`, nhưng nếu record chứa mảng mutable:

```java
record BadSnapshot(double[] temperatures) {}

double[] buffer = {20, 25};
BadSnapshot snapshot = new BadSnapshot(buffer);

buffer[0] = 999;
System.out.println(snapshot.temperatures()[0]); // 999
```

Không có deep copy mặc định. Ngay cả khi constructor copy mảng, accessor trả lại mảng cũng cần defensive copy nếu muốn caller không sửa.

```java
import java.util.Arrays;

record DefensiveSnapshot(double[] temperatures) {
    DefensiveSnapshot {
        temperatures = temperatures.clone();
    }

    @Override
    public double[] temperatures() {
        return temperatures.clone();
    }
}
```

**Đánh đổi:** copy toàn bộ mảng mỗi lần getter có thể rất đắt. Với đường hot path, nên đổi **API cấp thao tác/batch có quyền sở hữu rõ** thay vì làm getter mảng vừa lộ dữ liệu vừa tốn copy.

### 4.3. Interface che giấu layout

Một giao diện cấp miền có thể cung cấp:

```java
public interface SensorCatalog {
    Optional<SensorView> find(SensorId id);
    List<SensorView> snapshot();
    Statistics scanStatistics();
    BatchReceipt applyBatch(List<SensorUpdate> updates);
    long version();
}
```

Tên API quan tâm tới *công việc người dùng làm*, không bắt caller biết dữ liệu nằm trong `ArrayList`, `HashMap` hay `double[]`.

`find` trả `Optional` thay vì `null` vì “không tìm thấy ID” là trường hợp dự kiến. `applyBatch` có hợp đồng lỗi rõ (ví dụ ném exception đã định nghĩa hoặc trả kiểu result); chọn một kiểu rồi dùng nhất quán.

### 4.4. Giữ kiểu rõ bằng projection hợp mục đích

Nếu một tác vụ chỉ cần đếm cảm biến vượt ngưỡng, nó không cần `List<SensorView>`:

```java
Statistics stats = catalog.scanStatistics();
```

Implementation có thể quét cột primitive và trả **một record kết quả**. Đây là điểm kết nối giữa **typed API** và **data locality**: interface không rò rỉ chi tiết lưu trữ, nhưng vẫn có phương thức hỗ trợ mẫu truy cập nóng.

Không nên thêm hàng trăm phương thức vụn vặt chỉ để tối ưu trước. Chỉ bổ sung projection khi có **use case và số đo cụ thể**.

## 5. Từ AoS sang SoA mà caller không biết

Giả sử có \(N\) cảm biến với ID, nhiệt độ, ngưỡng và trạng thái bật.

### 5.1. AoS: mỗi phần tử là một bản ghi

```text
rows[0] -> { id=S-1, temp=31, threshold=35, enabled=true  }
rows[1] -> { id=S-2, temp=40, threshold=38, enabled=true  }
rows[2] -> { id=S-3, temp=25, threshold=30, enabled=false }
...
```

Trong Java, `SensorRow[]` chứa **các tham chiếu tới object** chứ không bảo đảm các object Row nằm liên tục trong heap theo layout một struct C/C++.

Ưu điểm AoS:

- Trực quan với read/write một entity.
- Dễ thêm trường riêng cho record.
- Ít bất biến “các cột cùng index”.
- Hợp lý khi phần lớn tác vụ cần đa số trường của một record.

Đánh đổi khi quét chỉ hai trường số: CPU có thể đi qua nhiều tham chiếu và object, phụ thuộc layout/JIT/GC.

### 5.2. SoA: mỗi trường nóng nằm trong một cột

```text
ids:       [ S-1, S-2, S-3, ... ]
temp:      [ 31,  40,  25,  ... ]  double[]
threshold: [ 35,  38,  30,  ... ]  double[]
enabled:   [  1,   1,   0,  ... ]  byte[]
```

Một vòng quét thống kê đọc `temp[i]`, `threshold[i]` và `enabled[i]` theo chỉ số tăng, không cần tạo object `SensorView` cho mỗi cảm biến.

### 5.3. Bố cục khác nhau, hợp đồng có thể giống nhau

```mermaid
flowchart LR
    C["SensorCatalog<br/>typed contract"] --> A["RowCatalog"]
    C --> B["ColumnCatalog"]
    A --> AR["SensorRow[] + index"]
    B --> BS["double[] temp<br/>double[] threshold<br/>byte[] enabled<br/>SensorId[] IDs<br/>index"]
    AR --> V["SensorView<br/>snapshot"]
    BS --> V
```

Điều cần **giữ ổn định**:

- Cùng ID có cùng ý nghĩa.
- Cùng điều kiện hợp lệ của nhiệt độ và ngưỡng.
- Cùng thứ tự khi liệt kê, nếu API có hứa.
- Cùng quy tắc cảnh báo `enabled && temp > threshold`.
- Cùng cách phát hiện không tồn tại/trùng batch.
- Cùng version và chính sách cập nhật.
- Không để caller sửa buffer của implementation.

### 5.4. Cái giá của SoA

| Lợi ích tiềm năng | Đánh đổi và rủi ro |
|---|---|
| Quét cột số liên tục | Mọi cột phải cùng độ dài và mapping ID |
| Giảm object/indirection | Thao tác chèn/xóa/reorder phức tạp hơn |
| Có thể tận dụng prefetch/cache/SIMD tốt hơn | Cần kiểm tra hotspot/compiler thực sự vectorize |
| Tách dữ liệu nóng và lạnh | Cần giữ metadata/index đồng bộ |
| Trả aggregate không tạo triệu DTO | Khi cần mọi field của một ID phải ghép các cột lại |
| Giảm pressure GC trong vài workload | Buffer lớn vẫn chiếm heap/RSS và cần quản lý vòng đời |

**Không mặc định SoA nhanh hơn.** Nếu 90% lời gọi là tìm một ID và đọc mọi thuộc tính, hoặc dữ liệu ít và thường chèn/xóa, AoS có thể đơn giản và đủ hiệu quả.

## 6. Chọn API từ access pattern thay vì cấu trúc class

Một catalog cảm biến có thể có các đường sử dụng:

| Đường xử lý | Mẫu truy cập | API typed gợi ý |
|---|---|---|
| Xem chi tiết một ID | Tra cứu thưa | `Optional<SensorView> find(SensorId)` |
| Dashboard đếm cảnh báo | Quét dày | `Statistics scanStatistics()` |
| Nhận số đo từ thiết bị | Cập nhật thưa theo ID, theo lô | `BatchReceipt applyBatch(List<SensorUpdate>)` |
| Xuất toàn bộ cảm biến | Duyệt toàn bộ, tạo output | `List<SensorView> snapshot()` |
| Truy vấn lịch sử | I/O, lọc thời gian | Repository/query có pagination riêng |
| Tìm cảm biến theo vị trí | Spatial/index | API/query chuyên biệt nếu có use case |

Một **typed interface** không bắt mọi tác vụ đi qua cùng hình thức `List<SensorView>`. Thiết kế API có thể mô tả **nhu cầu nghiệp vụ** tách biệt với cách lưu trữ.

### 6.1. Tại sao không tối ưu bằng cách trả mảng nội bộ?

Nếu `scanStatistics()` chỉ trả `Statistics`, implementation SoA có thể:

```java
for (int i = 0; i < temperatures.length; i++) {
    if (enabled[i] == 0) continue;
    ...
}
```

Không cần cấp phát một bản sao `double[]` hoặc đưa caller quyền đọc toàn bộ mảng. Nếu API bắt buộc trả `double[]` để caller tự đếm, thay đổi representation sẽ khó hơn và client dễ phụ thuộc thứ tự slot.

### 6.2. Có thể thiết kế thêm typed batch view khi thật sự cần

Một system CPU-bound có thể cần truy cập hàng triệu điểm dữ liệu trong một batch, không muốn tạo hàng triệu record.

Có thể cung cấp:

- Một phép aggregate có tham số typed.
- Một `forEachBatch` nhận consumer với **vòng đời và quyền truy cập** được định nghĩa rõ.
- Một immutable/read-only buffer view có version và giới hạn.
- Một streaming cursor với cursor contract, không hứa random access.
- Một snapshot chuyên dụng có `DoubleBuffer` read-only khi phù hợp.

Mỗi phương án tăng **bề mặt hợp đồng công khai**: một view có thể bị giữ sau khi buffer đổi phiên bản, một callback có thể gây reentrancy, một read-only buffer có thể còn alias tới nguồn mutable. Không tung ra “zero-copy API” trước khi xác định ownership và lifecycle.

## 7. Case study: hai implementation Java 17 của cùng hợp đồng

Chúng ta sẽ tạo một catalog giả lập có các quy tắc:

1. Mỗi cảm biến có `SensorId` duy nhất, không dựa vào vị trí trong mảng.
2. Nhiệt độ và ngưỡng được đo bằng °C; miền hợp lệ minh họa từ −100 đến 300, bao gồm hai đầu.
3. Mỗi cập nhật trong batch mang ID và nhiệt độ mới; **không cho ID trùng trong cùng batch**.
4. Nếu batch có ID không tồn tại hoặc phần tử không hợp lệ, **không phần tử nào được ghi**.
5. Batch rỗng là no-op, **không tăng version**.
6. Batch không rỗng thành công **tăng version một lần**.
7. `find` trả Optional; `snapshot` trả danh sách theo thứ tự khởi tạo.
8. Thống kê chỉ tính cảm biến `enabled`; một cảnh báo xảy ra khi `temperatureC > thresholdC`, không phải bằng ngưỡng.
9. Caller không được nhìn thấy mảng mutable nội bộ; các phương thức trên cùng catalog được **đồng bộ ở cấp instance**.
10. Không thực hiện database/network I/O, không cho thêm/xóa cảm biến sau khởi tạo trong ví dụ.

**Phạm vi cố ý giới hạn:** đây là demonstration của tính thay thế implementation, không phải sensor platform production. Dữ liệu đến từ mạng cần authentication, giới hạn bytes/rate và policy miền số thực được quy định theo thiết bị. Việc ghi bền vững qua restart và concurrency đa process phải được xử lý ở tầng khác.

### 7.1. Cấu trúc file demo

Các đoạn Java từ `8` đến `10` thuộc **một file** có tên `TypedCatalogDemo.java`. Có thể dùng Java 17 hoặc mới hơn vì mẫu dùng `record`. Không có dependency ngoài JDK.

```text
TypedCatalogDemo.java
  public class TypedCatalogDemo
    - SensorId, Definition, Reading, View, Statistics, Receipt
    - Catalog (typed interface)
    - shared validation helpers
    - RowCatalog (AoS)
    - ColumnCatalog (SoA)
    - main: contract checks
```

Để học từng bước, phần tiếp theo đưa code của lớp công khai trước rồi hai implementation bên dưới. Có thể ghép các block Java theo hướng dẫn mà không thêm thư viện khác.

## 8. Khai báo API có kiểu rõ và logic validation dùng chung

### 8.1. Kiểu value và hợp đồng

Code này bắt đầu file `TypedCatalogDemo.java` và mở lớp chính; **chưa đóng dấu ngoặc nhọn cuối lớp** vì các phần sau còn được đặt bên trong.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

public final class TypedCatalogDemo {
    private TypedCatalogDemo() {}

    public record SensorId(String value) {
        public SensorId {
            if (value == null ||
                value.isBlank() ||
                value.length() > 64 ||
                !value.equals(value.trim())) {
                throw new IllegalArgumentException(
                    "SensorId không hợp lệ"
                );
            }
        }
    }

    private static void checkTemperature(double celsius) {
        if (!Double.isFinite(celsius) ||
            celsius < -100.0 ||
            celsius > 300.0) {
            throw new IllegalArgumentException(
                "Nhiệt độ ngoài miền [-100, 300] °C"
            );
        }
    }

    public record Definition(
        SensorId id,
        double temperatureC,
        double thresholdC,
        boolean enabled
    ) {
        public Definition {
            Objects.requireNonNull(id, "id");
            checkTemperature(temperatureC);
            checkTemperature(thresholdC);
        }
    }

    public record Reading(
        SensorId id,
        double temperatureC
    ) {
        public Reading {
            Objects.requireNonNull(id, "id");
            checkTemperature(temperatureC);
        }
    }

    public record View(
        SensorId id,
        double temperatureC,
        double thresholdC,
        boolean enabled,
        long version
    ) {}

    public record Statistics(
        long version,
        int sensorCount,
        int enabledCount,
        int alertCount,
        double sumEnabledTemperatureC
    ) {}

    public record Receipt(
        long version,
        int updatedCount
    ) {}

    public interface Catalog {
        Optional<View> find(SensorId id);
        List<View> snapshot();
        Statistics scanStatistics();
        Receipt applyBatch(List<Reading> readings);
        long version();
    }

    private record SlotChange(int slot, double temperatureC) {}

    // Validate all thay đổi trước khi sửa bất kỳ cột/row nào.
    private static List<SlotChange> prepareBatch(
        List<Reading> input,
        Map<SensorId, Integer> indexById
    ) {
        Objects.requireNonNull(input, "input");
        List<Reading> snapshot = List.copyOf(input);

        Set<SensorId> seen = new HashSet<>();
        List<SlotChange> changes =
            new ArrayList<>(snapshot.size());

        for (Reading reading : snapshot) {
            if (!seen.add(reading.id())) {
                throw new IllegalArgumentException(
                    "Một ID xuất hiện nhiều lần trong batch: " +
                    reading.id().value()
                );
            }

            Integer slot = indexById.get(reading.id());
            if (slot == null) {
                throw new NoSuchElementException(
                    "Không có sensor: " + reading.id().value()
                );
            }

            changes.add(new SlotChange(
                slot,
                reading.temperatureC()
            ));
        }

        return changes;
    }

    private static List<Definition> checkedDefinitions(
        List<Definition> input
    ) {
        Objects.requireNonNull(input, "input");
        List<Definition> definitions = List.copyOf(input);

        Set<SensorId> seen = new HashSet<>();
        for (Definition definition : definitions) {
            if (!seen.add(definition.id())) {
                throw new IllegalArgumentException(
                    "SensorId trùng: " + definition.id().value()
                );
            }
        }

        return definitions;
    }
```

**Những quyết định API đáng chú ý:**

- `SensorId` là value object; hai ID có cùng chuỗi được so theo `equals` của record, không theo địa chỉ object.
- `Definition` và `Reading` validate ngay khi dựng; những giá trị vào từ JSON phải được parse/validate trước khi gọi constructor.
- `View`, `Statistics` và `Receipt` là giá trị công bố ra ngoài, không chứa mảng mutable.
- `Catalog` mô tả **công việc**, không nhắc đến AoS, SoA, primitive array hoặc cấu trúc chỉ mục.
- `prepareBatch` dùng một thuật toán validation chung cho hai implementation. Điều đó giảm rủi ro “bản mới chấp nhận batch mà bản cũ từ chối”.
- `List.copyOf(input)` không biến một danh sách đang bị thread khác sửa đồng thời thành snapshot nguyên tử. API giả định input được caller giữ ổn định trong lúc gọi hoặc đã có ranh giới đồng bộ.
- `List.copyOf` cũng từ chối phần tử `null`; hành vi này là một phần cần ghi vào tài liệu API (có thể là `NullPointerException`).

### 8.2. Vì sao dùng exception thay vì trả `boolean`?

Ví dụ chọn chính sách đơn giản:

- `IllegalArgumentException` cho miền dữ liệu sai hoặc ID trùng.
- `NoSuchElementException` cho ID cập nhật không tồn tại.
- `NullPointerException` cho đối số/phần tử bắt buộc không được null.
- `IllegalStateException` nếu version không còn tăng được.
- `Optional.empty()` cho `find` không tìm thấy: đây là trường hợp đọc dự kiến, không phải lỗi batch.

Một module khác có thể dùng `Result<T, Error>`/sealed hierarchy để biểu diễn lỗi tường minh. Điều quan trọng là **có một hợp đồng nhất quán**, không thay exception của caller chỉ vì layout mới.

Nếu API hiện tại đã công bố các exception cụ thể, thay sang kiểu result cũng là **đổi API**, cần migration/versioning chứ không phải “chỉ đổi implementation”.

## 9. Implementation AoS: mỗi cảm biến một Row nội bộ

Đây là phiên bản dễ đọc với object chứa trường của một cảm biến. Đoạn code tiếp theo vẫn đặt **bên trong lớp `TypedCatalogDemo`** sau code mục 8.

```java
    private static final class RowCatalog implements Catalog {
        private static final class Row {
            final SensorId id;
            double temperatureC;
            final double thresholdC;
            final boolean enabled;

            Row(Definition definition) {
                id = definition.id();
                temperatureC = definition.temperatureC();
                thresholdC = definition.thresholdC();
                enabled = definition.enabled();
            }

            View toView(long version) {
                return new View(
                    id,
                    temperatureC,
                    thresholdC,
                    enabled,
                    version
                );
            }
        }

        private final Row[] rows;
        private final Map<SensorId, Integer> indexById;
        private long version;

        RowCatalog(List<Definition> initial) {
            List<Definition> definitions =
                checkedDefinitions(initial);

            rows = new Row[definitions.size()];
            indexById = new HashMap<>();

            for (int i = 0; i < definitions.size(); i++) {
                Definition definition = definitions.get(i);
                rows[i] = new Row(definition);
                indexById.put(definition.id(), i);
            }
        }

        @Override
        public synchronized Optional<View> find(SensorId id) {
            Objects.requireNonNull(id, "id");
            Integer slot = indexById.get(id);

            return slot == null
                ? Optional.empty()
                : Optional.of(rows[slot].toView(version));
        }

        @Override
        public synchronized List<View> snapshot() {
            List<View> views = new ArrayList<>(rows.length);

            for (Row row : rows) {
                views.add(row.toView(version));
            }

            return List.copyOf(views);
        }

        @Override
        public synchronized Statistics scanStatistics() {
            int enabledCount = 0;
            int alertCount = 0;
            double sum = 0.0;

            for (Row row : rows) {
                if (!row.enabled) continue;

                enabledCount++;
                sum += row.temperatureC;

                if (row.temperatureC > row.thresholdC) {
                    alertCount++;
                }
            }

            return new Statistics(
                version,
                rows.length,
                enabledCount,
                alertCount,
                sum
            );
        }

        @Override
        public synchronized Receipt applyBatch(
            List<Reading> readings
        ) {
            List<SlotChange> changes =
                prepareBatch(readings, indexById);

            if (changes.isEmpty()) {
                return new Receipt(version, 0);
            }
            if (version == Long.MAX_VALUE) {
                throw new IllegalStateException(
                    "Version không thể tăng thêm"
                );
            }

            // Sau validation: không gọi callback ngoài.
            for (SlotChange change : changes) {
                rows[change.slot()].temperatureC =
                    change.temperatureC();
            }

            version++;
            return new Receipt(version, changes.size());
        }

        @Override
        public synchronized long version() {
            return version;
        }
    }
```

Trong `RowCatalog`, `indexById` chỉ dùng cho lookup/cập nhật theo ID. `scanStatistics` không hash mỗi phần tử mà đi qua các Row theo thứ tự khởi tạo. Đây là một baseline hợp lý để so với `ColumnCatalog`.

**Bảo vệ ownership:** `Row` là private và không được trả ra ngoài. `View` được tạo mới, chứa giá trị nguyên thủy và `SensorId` immutable. Caller không thể trực tiếp sửa `Row.temperatureC`.

**Bảo vệ đồng thời:** mỗi phương thức truy cập/ghi state được `synchronized` trên cùng instance. Điều đó bảo đảm một phương thức đang đọc không chen vào giữa các bước ghi của `applyBatch` trên **cùng Catalog object**. Nó không biến cập nhật RAM thành transaction database hoặc làm hai Catalog khác instance đồng bộ tự động.

## 10. Implementation SoA: thay storage mà không đổi chữ ký public

Bây giờ ta thay cách lưu Row bằng các cột primitive:

- `SensorId[] ids` giữ thứ tự và identity.
- `double[] temperaturesC` lưu nhiệt độ thay đổi theo batch.
- `double[] thresholdsC` lưu ngưỡng.
- `byte[] enabled` lưu trạng thái 0 hoặc 1.
- `Map<SensorId,Integer>` tra index khi cập nhật thưa.

Mọi lời gọi public vẫn thực hiện theo `Catalog` của mục 8; code sau cũng đặt **bên trong lớp `TypedCatalogDemo`**.

```java
    private static final class ColumnCatalog implements Catalog {
        private final SensorId[] ids;
        private final double[] temperaturesC;
        private final double[] thresholdsC;
        private final byte[] enabled;
        private final Map<SensorId, Integer> indexById;
        private long version;

        ColumnCatalog(List<Definition> initial) {
            List<Definition> definitions =
                checkedDefinitions(initial);

            int n = definitions.size();
            ids = new SensorId[n];
            temperaturesC = new double[n];
            thresholdsC = new double[n];
            enabled = new byte[n];
            indexById = new HashMap<>();

            for (int i = 0; i < n; i++) {
                Definition definition = definitions.get(i);

                ids[i] = definition.id();
                temperaturesC[i] = definition.temperatureC();
                thresholdsC[i] = definition.thresholdC();
                enabled[i] = (byte) (definition.enabled() ? 1 : 0);

                indexById.put(definition.id(), i);
            }
        }

        private View viewAt(int slot) {
            return new View(
                ids[slot],
                temperaturesC[slot],
                thresholdsC[slot],
                enabled[slot] != 0,
                version
            );
        }

        @Override
        public synchronized Optional<View> find(SensorId id) {
            Objects.requireNonNull(id, "id");
            Integer slot = indexById.get(id);

            return slot == null
                ? Optional.empty()
                : Optional.of(viewAt(slot));
        }

        @Override
        public synchronized List<View> snapshot() {
            List<View> views = new ArrayList<>(ids.length);

            for (int i = 0; i < ids.length; i++) {
                views.add(viewAt(i));
            }

            return List.copyOf(views);
        }

        @Override
        public synchronized Statistics scanStatistics() {
            int enabledCount = 0;
            int alertCount = 0;
            double sum = 0.0;

            // Hot path: không dựng View, không Map.get từng phần tử.
            for (int i = 0; i < temperaturesC.length; i++) {
                if (enabled[i] == 0) continue;

                enabledCount++;
                double temperatureC = temperaturesC[i];
                sum += temperatureC;

                if (temperatureC > thresholdsC[i]) {
                    alertCount++;
                }
            }

            return new Statistics(
                version,
                ids.length,
                enabledCount,
                alertCount,
                sum
            );
        }

        @Override
        public synchronized Receipt applyBatch(
            List<Reading> readings
        ) {
            List<SlotChange> changes =
                prepareBatch(readings, indexById);

            if (changes.isEmpty()) {
                return new Receipt(version, 0);
            }
            if (version == Long.MAX_VALUE) {
                throw new IllegalStateException(
                    "Version không thể tăng thêm"
                );
            }

            // Ownership nội bộ: chỉ gán vào cột nhiệt độ.
            for (SlotChange change : changes) {
                temperaturesC[change.slot()] =
                    change.temperatureC();
            }

            version++;
            return new Receipt(version, changes.size());
        }

        @Override
        public synchronized long version() {
            return version;
        }
    }
```

### 10.1. Phần nào thật sự thay đổi?

| Chi tiết | `RowCatalog` | `ColumnCatalog` |
|---|---|---|
| Biểu diễn nhiệt độ | Field trong `Row` object | `double[] temperaturesC` |
| Biểu diễn ngưỡng | Field trong `Row` object | `double[] thresholdsC` |
| Biểu diễn bật/tắt | `boolean` trong Row | `byte[] enabled` |
| Ánh xạ ID | `Map<SensorId,Integer>` | Giống nhau |
| Batch validation | `prepareBatch` dùng chung | Giống nhau |
| Version và atomicity cục bộ | Check rồi gán Row | Check rồi gán cột |
| Đọc một ID | Dựng `View` từ Row | Dựng `View` từ các cột |
| Đọc toàn bộ snapshot | Tạo danh sách `View` | Tạo danh sách `View` |
| Thống kê nóng | Duyệt object Row | Duyệt primitive arrays |
| Interface public | `Catalog` | **Không đổi** |

Ở đây **không chuyển mọi API sang `double[]`**. Ta chuyển **chỉ biểu diễn nội bộ** và dùng đúng phép xử lý chuyên dụng cho đường scan.

### 10.2. Các bất biến mới của SoA

Bản Row có ít rủi ro mapping cột. Bản Column phải bảo vệ:

\[
|ids|=|temperaturesC|=|thresholdsC|=|enabled|=N.
\]

Với mọi slot \(i\) thuộc `[0,N)`:

\[
indexById.get(ids[i])=i.
\]

Và `ids[i]` xác định **cùng cảm biến** cho nhiệt độ, ngưỡng và trạng thái ở index `i`.

Nếu sau này thêm thao tác xóa, thuật toán `swap-remove` có thể chuyển phần tử cuối vào slot vừa bị xóa. **Tất cả cột và Map phải cập nhật cùng lúc**; nếu chỉ chuyển `temperaturesC`, hệ thống có thể ghép nhiệt độ của cảm biến A với ngưỡng của B.

Bài demo cố ý **không hỗ trợ create/delete sau khi dựng**, để minh họa thay biểu diễn trong một hợp đồng ổn định. Thêm xóa là thay **ngữ nghĩa API và chi phí storage**, cần thiết kế riêng.

### 10.3. Tại sao `byte[]` thay vì `boolean[]`?

`boolean[]` cũng có thể chứa trạng thái bật/tắt. `byte[]` cho phép diễn đạt marker 0/1 và có kích thước phần tử 8 bit, thuận khi muốn giao tiếp với một số định dạng cột/bitset. Nhưng:

- Không suy cấu trúc heap object/array header chỉ từ số byte payload.
- Một bitset có thể tiết kiệm hơn `byte[]` khi \(N\) rất lớn, đổi lại thao tác bit.
- `enabled[i] != 0` và `enabled[i] == 1` khác nghĩa nếu buffer chứa giá trị 2; demo chỉ gán 0/1 và không công khai buffer.
- Cần benchmark theo workload thay vì mặc định byte tốt hơn boolean.

## 11. Hoàn thiện demo: factory typed và kiểm thử hai implementation

Phần code cuối sau đây vẫn đặt trong `TypedCatalogDemo`, và đóng lớp bằng dấu `}` cuối cùng.

```java
    public static Catalog rowCatalog(List<Definition> definitions) {
        return new RowCatalog(definitions);
    }

    public static Catalog columnCatalog(List<Definition> definitions) {
        return new ColumnCatalog(definitions);
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void requireEquivalent(
        Catalog left,
        Catalog right
    ) {
        require(
            left.version() == right.version(),
            "Version không giống nhau"
        );
        require(
            left.snapshot().equals(right.snapshot()),
            "Snapshot khác nhau"
        );
        require(
            left.scanStatistics().equals(
                right.scanStatistics()
            ),
            "Thống kê khác nhau"
        );
    }

    public static void main(String[] args) {
        SensorId a = new SensorId("S-1");
        SensorId b = new SensorId("S-2");
        SensorId c = new SensorId("S-3");

        List<Definition> initial = List.of(
            new Definition(a, 31, 35, true),
            new Definition(b, 40, 38, true),
            new Definition(c, 41, 40, false)
        );

        Catalog rows = rowCatalog(initial);
        Catalog columns = columnCatalog(initial);

        requireEquivalent(rows, columns);

        List<View> oldSnapshot = rows.snapshot();
        require(
            rows.scanStatistics().alertCount() == 1,
            "Ban đầu chỉ S-2 cảnh báo"
        );

        List<Reading> updates = List.of(
            new Reading(a, 37),
            new Reading(b, 36)
        );

        Receipt receiptA = rows.applyBatch(updates);
        Receipt receiptB = columns.applyBatch(updates);

        require(
            receiptA.equals(receiptB),
            "Receipt của hai backend khác nhau"
        );
        requireEquivalent(rows, columns);

        require(
            rows.scanStatistics().alertCount() == 1,
            "Sau cập nhật chỉ S-1 cảnh báo"
        );
        require(
            rows.find(a).orElseThrow().temperatureC() == 37,
            "Tra cứu theo ID sai"
        );
        require(
            oldSnapshot.get(0).temperatureC() == 31,
            "Snapshot cũ đã bị mutate"
        );
        require(
            rows.applyBatch(List.of()).version() == 1,
            "Batch rỗng phải giữ version"
        );

        List<View> beforeFailedBatch = rows.snapshot();
        long versionBefore = rows.version();

        try {
            rows.applyBatch(List.of(
                new Reading(a, 50),
                new Reading(new SensorId("missing"), 20)
            ));

            throw new AssertionError(
                "Batch có ID lạ phải bị từ chối"
            );
        } catch (NoSuchElementException expected) {
            // Hợp đồng: không commit nửa batch.
        }

        require(
            rows.version() == versionBefore,
            "Version đổi dù batch thất bại"
        );
        require(
            rows.snapshot().equals(beforeFailedBatch),
            "Trạng thái đổi dù batch thất bại"
        );

        require(
            rows.find(new SensorId("missing")).isEmpty(),
            "Find missing phải trả Optional.empty"
        );

        System.out.println("Typed API conformance: PASS");
        System.out.println(columns.scanStatistics());
    }
}
```

### 11.1. Chạy bản demo

Đặt lần lượt các đoạn Java trong mục 8, 9, 10 và 11 vào file `TypedCatalogDemo.java` theo đúng thứ tự, sau đó trên môi trường có JDK 17+:

```bash
javac --release 17 TypedCatalogDemo.java
java TypedCatalogDemo
```

Bài học **không tuyên bố đã chạy** lệnh biên dịch hoặc test trên máy của người đọc. Lệnh chỉ là hướng dẫn tự kiểm chứng.

### 11.2. Tại sao so sánh bằng record `equals`?

`View` và `Statistics` là Java record có các trường value, nên so bằng `equals` kiểm tra **nội dung được công bố** thay vì địa chỉ object.

`Double.equals` và semantics mặc định của record cho số thực có những chi tiết: NaN và signed zero cần chính sách riêng nếu đầu vào chứa chúng; demo loại NaN/Infinity bằng validation. Nếu sau này dùng reduction song song khác thứ tự, `sumEnabledTemperatureC` có thể khác bit thấp dù nằm trong tolerance nghiệp vụ.

**Kiểm thử tương đương phải theo hợp đồng**, không chọn một cách so sánh tùy tiện rồi mặc định đó là “sự thật của miền”.

### 11.3. Batch lỗi phải không tạo cập nhật một phần

Batch `[S-1 → 50, missing → 20]` khiến bản code sai có thể ghi S-1 trước rồi mới phát hiện ID lạ. Hai implementation đều dùng `prepareBatch` trước khi ghi, nên lỗi xảy ra trong giai đoạn **validate/resolve**. Đây là tính nguyên khối **trong phạm vi một object đồng bộ trên JVM**, không phải transaction database hoặc exactly-once publishing.

### 11.4. Điều test demo chưa chứng minh

- Hai backend có cùng tốc độ.
- Không có lỗi dưới mọi input ngẫu nhiên.
- Có thể đổi storage khi các reader giữ live buffer.
- Bản implementation bất kỳ tự động thread-safe.
- JSON serialization của `View` được giữ nguyên ở mọi phiên bản framework.
- Giao dịch với database có cùng semantics.

Cần thêm property tests, integration tests, profiling và đo tải thực.

## 12. Giá trị “có kiểu rõ” trên JVM: compiler giúp gì?

### 12.1. Type checking ở compile time

`Catalog` khai báo `find(SensorId)`. Nếu caller truyền String:

```java
// Không compile nếu không có overload String:
catalog.find("S-1");
```

Lỗi được phát hiện sớm. Với `Map<String,Object>`, caller có thể viết nhầm key hoặc cast sai mà compiler không nhận ra.

### 12.2. Generic có type erasure

`List<View>` có generic ở mã nguồn, nhưng Java generics chủ yếu sử dụng **type erasure** khi biên dịch bytecode. Điều đó dẫn tới:

- Generic không tự loại boxing/object allocation.
- Không thể viết `new T[100]` như một mảng primitive trực tiếp.
- Đổi generic signature có thể không đổi descriptor bytecode nhưng làm caller **không compile** hoặc gặp cast runtime.
- Raw types và unchecked casts có thể phá bảo đảm kiểu.

```java
// Phản ví dụ: raw type làm mất kiểm tra generic.
List raw = new ArrayList();
raw.add("không phải View");

// Không an toàn: cast sai có thể bộc lộ khi đọc.
List<TypedCatalogDemo.View> views = raw;
```

**Đừng dùng unchecked cast để che ranh giới layout.** Nếu dữ liệu đến từ schema động, parse sang kiểu miền ở adapter.

### 12.3. `List<Double>` khác `double[]`

Với một triệu giá trị:

- `List<Double>` có thể chứa tham chiếu đến `Double` object; tình trạng boxing/JIT quyết định overhead thực.
- `double[]` chứa primitive values theo index, cho phép quét số đều hơn và thường giảm indirection.
- Cả hai vẫn chịu bounds checks, GC, cache và JIT.

Đổi API từ `List<Double>` sang `double[]` **không phải chỉ đổi implementation**. Nó thay kiểu trả, mutation, nullability và lifecycle. Giữ mảng **private** hoặc thiết kế typed batch view chuyên biệt.

### 12.4. `var` vẫn có kiểu tĩnh

`var` suy luận kiểu biến cục bộ, không tương đương dynamic typing:

```java
var catalog = TypedCatalogDemo.columnCatalog(initial);
// Compiler vẫn biết kiểu trả về là TypedCatalogDemo.Catalog.
```

Tính typed nằm ở **hợp đồng khai báo và dữ liệu miền**, không ở độ dài cách viết tên kiểu.

### 12.5. Sealed types và kiểu kết quả

Với trạng thái nghiệp vụ có số biến thể đóng, Java 17 có thể dùng sealed types:

```java
sealed interface LookupResult
    permits Found, Missing {}

record Found(String id, double temperatureC)
    implements LookupResult {}

record Missing(String id)
    implements LookupResult {}
```

Một kiểu kết quả đóng có thể tốt hơn chuỗi `"status"`. Tuy nhiên không nên đổi mọi `Optional<T>` thành sealed hierarchy khi use case chỉ có “có hoặc không”.

## 13. Java Memory Model: layout mới vẫn phải đồng bộ đúng

Khi chuyển Row sang primitive arrays, không thể chỉ test kết quả trong một thread rồi khẳng định tương đương.

### 13.1. `synchronized` bảo vệ gì trong demo?

Các phương thức `find`, `snapshot`, `scanStatistics`, `applyBatch` và `version` đều `synchronized` trên **cùng instance**:

- Một thread nắm monitor instance khi thực hiện phương thức đó.
- Unlock và lock sau trên cùng monitor có quan hệ **happens-before** theo Java Memory Model.
- Reader thông qua API nhìn thấy trạng thái đã được ghi qua các lần gọi đồng bộ trước.
- `scanStatistics` không chen vào vòng commit của `applyBatch` trên cùng instance.

Dù `ColumnCatalog` giữ nhiều mảng mutable, caller chỉ thấy kết quả nhất quán **khi truy cập hợp lệ đều đi qua API đồng bộ**.

### 13.2. `volatile` trên version chưa đủ

`volatile long version` hỗ trợ visibility, nhưng không biến **một chuỗi cập nhật nhiều cột** thành giao dịch nguyên khối cho mọi reader.

```text
Writer:
  temperature[0] = 30
  temperature[1] = 31
  version = 12

Reader không được đồng bộ:
  đọc temperature[0]
  đọc temperature[1]
  đọc version
```

Reader có thể thấy hỗn hợp giá trị nếu không có giao thức snapshot phù hợp. Có thể dùng owner lock, immutable snapshot/copy-on-write, versioned read protocol được chứng minh đúng hoặc cấu trúc đồng thời chuyên dụng.

### 13.3. `final` không cấm mutation phía sau tham chiếu

```java
final double[] temperatures = {10, 20};
temperatures[0] = 30; // Hợp lệ.
```

`final` ngăn thay field/reference theo ngữ nghĩa Java; không đóng băng nội dung array. Những API sau cũng dễ bị hiểu nhầm:

- `Collections.unmodifiableList(list)` chặn sửa qua view, nhưng list gốc có thể đổi.
- `List.copyOf(list)` tạo danh sách không sửa được qua API, nhưng chỉ copy membership/tham chiếu.
- `record` có field final; record chứa array/map mutable vẫn có alias.
- `AtomicInteger` của một biến không bảo vệ bất biến nhiều field.
- `ConcurrentHashMap` không tự biến cập nhật hàng loạt ở nhiều collection thành nguyên khối.

### 13.4. Snapshot qua thay đổi storage

Nếu request giữ `List<View>` được trả bởi `snapshot`, cập nhật tiếp theo không được làm dữ liệu cũ **thay đổi âm thầm**. Demo dùng record mới với trường immutable, nên phù hợp hợp đồng snapshot.

Đổi lại, `snapshot()` cho hàng triệu cảm biến có thể tạo nhiều object/GC. Khi có nhu cầu, thêm API projection, pagination hoặc batch view có lifetime rõ; không làm getter trả mảng nội bộ writable.

## 14. Tính tương thích API có ít nhất bốn lớp

### 14.1. Source compatibility

Client cũ **biên dịch lại được** với API mới không?

`Optional<View> find(SensorId)` đổi thành `View find(SensorId)` trả null sẽ phá code cũ và nghĩa “không tìm thấy”. Đổi generic bounds, overload, visibility hoặc checked exception cũng có thể phá source API.

### 14.2. Binary compatibility

Client đã biên dịch thành `.class`/`.jar` có chạy với thư viện mới không? JVM liên kết method theo descriptor và class/interface. Thay chữ ký public có thể gây `NoSuchMethodError`, `AbstractMethodError` hoặc `IncompatibleClassChangeError` trong những tình huống cụ thể.

Thay `private Row[]` thành `private double[]` **thường không phá binary contract** nếu public descriptors được giữ, nhưng framework dùng reflection/serialization/bytecode enhancement vẫn cần integration test.

### 14.3. Behavioral compatibility

Hai bản compile được nhưng hành vi có thể khác:

- `find` từng trả `Optional.empty()`, nay ném exception.
- `snapshot` từng giữ thứ tự khởi tạo, nay trả thứ tự Map.
- Batch cũ all-or-nothing, nay ghi một phần khi lỗi.
- Ngưỡng cảnh báo từng dùng `>`, nay dùng `>=`.
- Version tăng một lần/batch, nay tăng mỗi phần tử.
- Snapshot cũ trở thành live view.
- Reduction đổi thứ tự cộng vượt dung sai hợp đồng.

Những lỗi này **khó thấy hơn lỗi compile** vì vẫn chạy bình thường.

### 14.4. Schema/serialization compatibility

Record Java không đồng nghĩa JSON schema công khai. Adapter/framework chuyển record sang JSON, Avro, Protobuf, JDBC hoặc cache theo cấu hình riêng.

```json
{
  "sensorId": "S-42",
  "temperatureC": 37.5,
  "thresholdC": 40.0,
  "enabled": true,
  "version": 12
}
```

Đổi field thành `temperature` không đơn vị có thể phá client JSON dù `Catalog` Java không đổi. Dùng typed DTO/mapper ở ranh giới và test schema với producer/consumer.

### 14.5. Ma trận tương thích

| Thay đổi | Source | Binary | Hành vi | Schema |
|---|---|---|---|---|
| `private Row[]` → `private double[]` | Thường giữ | Thường giữ | **Phải test** | Thường không tác động trực tiếp |
| `Optional<View>` → `View` | Phá | Có thể phá | Phá absence semantics | Tùy adapter |
| Đổi thứ tự `snapshot()` | Có thể giữ | Có thể giữ | **Có thể phá** | Có thể ảnh hưởng output |
| Đổi tên JSON field | Java có thể giữ | Java có thể giữ | Client thấy khác | **Phá** nếu không version |
| Thêm component public vào record `View` | Constructor/pattern cũ có thể phá | Canonical constructor đổi | `equals` và `toString` đổi | Có thể phá |
| Thêm method abstract vào interface | Source implementation cũ có thể thiếu method | Có thể phát lỗi khi gọi method mới | Phụ thuộc runtime | Không bắt buộc |
| Thêm `default` method | Thường ít ảnh hưởng hơn nhưng cần xem xung đột | Cần test implementation | Có thể thêm semantics | Không tự đổi |
| Đổi primitive `int` → `long` public | Có thể cần sửa caller | Descriptor đổi | Miền giá trị đổi | Có thể đổi |

Không được suy binary compatibility chi tiết chỉ từ bảng; phải kiểm tra đúng API, bytecode, Java version và consumer thực.

## 15. Record thuận tiện nhưng public API phải được bảo trì

### 15.1. Record components là một phần public contract

```java
public record TemperatureReading(
    SensorId id,
    double temperatureC
) {}
```

Caller có thể dựa vào constructor, accessor, `equals`, `hashCode`, record reflection và serialization. Thêm một component `observedAt` có thể đổi constructor và semantics value equality. **Không coi đó là thay đổi private layout.**

### 15.2. Khi cần DTO dễ tiến hóa hơn

Có thể dùng:

- Interface với accessor/operation ổn định và private implementation.
- Immutable class có builder/factory với default rõ.
- DTO versioned tại ranh giới HTTP/message.
- Request object có optional field và chính sách missing/default.

Không kỹ thuật nào miễn trách nhiệm versioning. Không cần quay về `Map<String,Object>` toàn bộ core để “linh hoạt”.

### 15.3. Identity và equality khác nhau

`record` phù hợp value object như `SensorId` hoặc `View` khi đó là semantics mong muốn. Nhưng một cảm biến có cùng `SensorId` dù nhiệt độ đổi; `View` cũ khác `View` mới **không phải hai thiết bị khác nhau**.

- Dùng `SensorId` cho identity.
- Dùng `View` cho giá trị ở một version.
- Không dùng array index hoặc `System.identityHashCode` làm ID nghiệp vụ.

## 16. Serialization và off-heap boundaries

### 16.1. Private layout không phải persistent schema

Nếu hệ thống lưu nguyên Java object graph rồi đổi layout, dữ liệu cũ có thể không đọc được. Một định dạng lưu trữ bền vững nên có:

- Schema và version.
- Đơn vị/miền giá trị.
- Quy tắc optional/missing/default.
- Kiểm tra kích thước/chất lượng dữ liệu.
- Migration từ bản cũ.
- Round-trip test và compatibility test.

Không serialize trực tiếp Row/SoA memory bytes như một hợp đồng lâu dài nếu không thiết kế rõ định dạng.

### 16.2. `ByteBuffer` và direct memory

Một implementation có thể dùng `ByteBuffer.allocateDirect(...)` hoặc native memory API phù hợp JDK để giảm copy ở ranh giới I/O. Phải xác định:

- Endianness.
- Alignment/offset/field widths.
- Phạm vi đọc/ghi hợp lệ.
- Ownership và vòng đời cleanup.
- Thread confinement và công bố snapshot.
- Logical count so với physical capacity.
- Resize/reuse buffer khi có reader đang sử dụng.

`asReadOnlyBuffer()` chặn ghi **qua view đó**, nhưng vẫn có thể nhìn thấy thay đổi từ writable alias dùng cùng backing storage. Nó **không phải snapshot immutable**.

### 16.3. API native memory phụ thuộc JDK

Các API vùng nhớ ngoài heap/Foreign Function & Memory đã trải qua những thay đổi giữa các phiên bản JDK. Cú pháp, trạng thái preview/final và lifetime rules phụ thuộc đúng JDK mục tiêu. Bài dùng **Java 17 + primitive heap arrays** để tập trung vào hợp đồng và không kéo dependency native.

### 16.4. Zero-copy có giá của nó

Không copy có thể giảm bandwidth/GC, nhưng tăng rủi ro:

- Nguồn bị writer sửa trong lúc consumer đọc.
- Buffer dùng lại khi tác vụ bất đồng bộ chưa hoàn tất.
- Consumer giữ view sau lifetime của backing memory.
- Byte order/layout khác schema.
- Ownership và đồng bộ phức tạp hơn chi phí copy.

Một defensive copy nhỏ ở ranh giới typed API có thể hợp lý hơn một zero-copy interface rất khó giữ đúng.

## 17. JVM runtime: đừng nhầm kiểu dữ liệu với layout vật lý

### 17.1. JVM có thể tối ưu object, nhưng không bảo đảm

JIT có thể inline, dùng escape analysis hoặc scalar replacement trong điều kiện phù hợp. GC có thể di chuyển object. Không được khẳng định:

- Mọi record nằm trên stack.
- Mọi Row đều được loại allocation.
- `SensorRow[]` chứa struct liên tiếp như C.
- Record tự tạo SIMD.
- Dùng `double[]` chắc chắn vectorize mọi vòng.
- Một microbenchmark trên laptop là performance production.

Những điều này cần đo trên VM, flags và workload cụ thể.

### 17.2. Object layout phụ thuộc cấu hình

Kích thước một object trên HotSpot có thể phụ thuộc headers, alignment, reference encoding, kiểu field, GC và architecture. Không lấy công thức “Row luôn 24 byte” để quyết định ngân sách production nếu chưa đo.

### 17.3. Payload SoA dễ ước lượng nhưng chưa phải RSS

Với \(N\) cảm biến:

- `double[] temperaturesC`: \(8N\) byte payload.
- `double[] thresholdsC`: \(8N\) byte.
- `byte[] enabled`: \(N\) byte.

\[
8N+8N+N=17N\text{ byte}.
\]

Với \(N=200.000\), ba cột có khoảng **3.400.000 byte (3,4 MB thập phân) payload**. Chưa gồm `SensorId[]`, các String, `Map`, headers, alignment, DTO snapshots, batch buffer, heap/GC và metadata JVM. Không được suy RSS bằng `17N`.

### 17.4. Đo theo đường truy cập thật

`scanStatistics()` của SoA chỉ đọc các cột nóng. Nếu Row chứa metadata lạnh rất lớn, SoA có thể tránh chúng khi quét.

Nhưng `find(ID)` lấy mọi trường của một record có thể hợp với AoS; thêm/xóa liên tục có thể làm SoA khó quản lý hơn. **Chọn layout theo read/scan/update ratio và số đo**, không theo tuyên bố “SoA luôn nhanh hơn”.

## 18. Phương thức hot path: giữ typed API nhưng tránh object hóa toàn bộ

Khi cần quét \(N\) cảm biến mỗi giây, gọi `snapshot()` rồi tự đếm cảnh báo sẽ tạo \(N\) record `View`:

```java
long alerts = catalog.snapshot().stream()
    .filter(View::enabled)
    .filter(v -> v.temperatureC() > v.thresholdC())
    .count();
```

Cách này có thể đúng về logic, nhưng **lặp việc chuyển từ representation nội bộ sang DTO** cho mỗi lượt quét. Bản `ColumnCatalog.scanStatistics()` có thể đọc các primitive arrays và chỉ tạo **một** `Statistics` ở cuối.

### 18.1. Không nhất thiết gọi getter cho từng phần tử

Một API typed tốt có thể đưa phép xử lý ở **gần dữ liệu**:

```java
Statistics stats = catalog.scanStatistics();
```

Điều đó không có nghĩa nhét mọi luật nghiệp vụ vào lớp lưu trữ. Hãy phân biệt:

- **Phép quét chung** trên cột dữ liệu, như count/min/max/sum với hợp đồng rõ.
- **Luật nghiệp vụ** như phân quyền, quyết định ghi đơn hàng, gửi cảnh báo và transaction.
- **I/O** như SQL, HTTP, Kafka, file, vốn có lỗi/timeout và ranh giới riêng.

Một phép quét thuần có thể được thiết kế là strategy/function được gọi từ adapter bên trong mà không xuất buffer. Nhưng đừng đưa một callback có I/O bất định vào vòng lặp đang giữ lock và tưởng đó là tối ưu.

### 18.2. Có nên cung cấp iterator hoặc stream public không?

Một API:

```java
Stream<View> stream();
```

có thể thuận cho consumer, nhưng phải quy định:

- Stream dựa trên **snapshot ổn định** hay live state?
- Có cần đóng resource sau khi duyệt?
- Có thể gọi parallel mà vẫn thread-safe không?
- Khi consumer dừng sớm thì buffer/lock được giải phóng lúc nào?
- Có tạo DTO từng phần tử hay giữ tham chiếu tới buffer mutable?
- Thứ tự duyệt được hứa hay không?

Nếu API trả stream trực tiếp trên storage đang mutable mà không có snapshot/ownership, người dùng rất dễ hiểu sai lifetime. Một phương án dễ duy trì hơn là **phân trang hoặc trả snapshot immutable**, đổi lại allocation. Với hot path thật sự, có thể thiết kế typed batch accessor có version/ownership tường minh.

### 18.3. Typed batch view có hợp đồng giới hạn

Một ví dụ API chuyên dụng cho caller nội bộ tin cậy:

```java
interface SensorBatchReader extends AutoCloseable {
    int size();
    SensorId idAt(int position);
    double temperatureCAt(int position);
    double thresholdCAt(int position);
    boolean enabledAt(int position);
    long version();

    @Override
    void close();
}
```

Đây chỉ là **đề xuất interface**, không phải implementation được cài trong demo. Dù các phương thức có kiểu, việc công khai `position` tạo thêm một hợp đồng:

- Index chỉ hợp lệ trong **lifetime của reader**.
- Reader có thể cần giữ một snapshot hoặc lock.
- Không được giữ vị trí làm ID nghiệp vụ.
- Iterator/buffer không được dùng sau `close()`.
- Nếu implementation đổi chunk layout, accessor vẫn phải giữ cùng semantics.

**Kiểu rõ cần đi cùng vòng đời rõ.** Không đủ để có `double` và `int` trong chữ ký.

### 18.4. API cấp batch hay API cấp entity?

| Tác vụ | API phù hợp hơn | Lý do |
|---|---|---|
| Giao diện một cảm biến | `find(SensorId)` | Tra thưa, giá trị rõ |
| Tính thống kê toàn catalog | `scanStatistics()` | Không phải tạo triệu View |
| Xuất JSON nhiều dòng | Streaming/pagination DTO | Giới hạn memory |
| Xử lý số độc lập, CPU-bound | Typed batch/chunk với ownership | Locality, ít allocation |
| Cập nhật 50 ID | `applyBatch(List<Reading>)` | Validate mọi ID, commit một lượt |
| Transaction nhiều bảng | Repository/use case typed | Có atomicity storage |
| Dữ liệu động chưa có schema | Parse/adapter rồi convert | Không làm core phụ thuộc raw Map |

## 19. Tách dữ liệu lạnh ra khỏi đường quét mà không phá API

Giả sử thời gian đầu mỗi Row có thêm:

```java
record SensorMetadata(
    String displayName,
    String building,
    String installationNote
) {}
```

Đường `scanStatistics()` không cần metadata này. Một implementation mới có thể giữ:

```text
Hot:
  temperaturesC[], thresholdsC[], enabled[]

Cold:
  metadataById: Map<SensorId, SensorMetadata>

Lookup:
  indexById: Map<SensorId, Integer>
  ids[]
```

Khi `find(id)` được gọi, adapter ghép các trường cần thiết thành typed DTO. Khi quét thống kê, nó không cần tra metadata.

Nhưng nếu DTO `View` public đã chứa `displayName`, không thể tự ý bỏ field rồi bảo “đây chỉ là layout mới”. API phải tiếp tục trả field có ý nghĩa đúng hoặc công bố một phiên bản projection khác.

### 19.1. Chi phí của nhiều representation

Đôi khi một giá trị xuất hiện ở hai index để phục vụ hai mẫu truy cập:

- `Map<ID,slot>` giúp cập nhật thưa.
- `double[]` giúp quét dày.
- `Map<ID,Metadata>` giúp tra chi tiết.

Đây không phải “trùng dữ liệu vô nghĩa” nếu mỗi index có mục tiêu và nguồn sự thật rõ. Nhưng cần:

- Chọn **canonical source of truth**.
- Thiết lập cập nhật/xóa cùng phiên bản.
- Không để hai bản mutable cập nhật độc lập không có giao thức.
- Có cách rebuild index sau khi load dữ liệu hoặc crash.
- Ghi nhận peak RAM khi hai representation cùng tồn tại.

### 19.2. Điều kiện thay đổi index

Nếu có xóa cảm biến:

```text
ids:        [A, B, C, D]
temps:      [1, 2, 3, 4]
indexById:  A→0, B→1, C→2, D→3
```

Swap-remove B bằng D:

```text
ids:        [A, D, C]
temps:      [1, 4, 3]
indexById:  A→0, D→1, C→2
```

Nếu một cột khác không swap, hoặc index D vẫn bằng 3, dữ liệu có thể bị ghép **sai ID**. Đó là lý do phần lưu trữ nên thuộc quyền sở hữu một component, không để caller tự thao tác array và Map từ bên ngoài.

## 20. Đo hiệu năng: đổi biểu diễn vì bằng chứng, không vì khẩu hiệu

### 20.1. Một giả thuyết có thể bác bỏ

Ví dụ:

> “Đường quét 200.000 cảm biến mỗi giây đang bị chi phối bởi việc đọc object phân tán và cấp phát DTO. Dùng primitive columns và quét trực tiếp có thể giảm CPU time/GC mà không tăng peak RSS quá ngân sách.”

Giả thuyết này cần có **số đo trước và sau**, không dựa trên nhận định chung rằng “primitive array luôn nhanh”.

### 20.2. Tách ba loại chi phí

Đặt:

- \(T_b\): thời gian xây representation/index.
- \(T_q\): thời gian một lần query/scan.
- \(Q\): số lượt scan trong vòng đời representation.

Mô hình tổng giản lược:

\[
T_{\mathrm{total}} = T_b + Q \cdot T_q + T_{\mathrm{updates}}.
\]

Nếu xây SoA một lần, quét hàng nghìn lượt, chi phí build được phân bổ. Nếu mỗi request parse một danh sách nhỏ, chuyển sang SoA rồi quét một lần, `T_b` có thể lớn hơn phần tiết kiệm ở `T_q`.

### 20.3. Ví dụ break-even bằng số giả định

Giả sử:

| Thành phần | AoS | SoA |
|---|---:|---:|
| Xây dữ liệu/index | 5 ms | 18 ms |
| Quét một lượt | 2 ms | 0,8 ms |
| Batch update | Bỏ qua trong ví dụ | Bỏ qua trong ví dụ |

Bất đẳng thức khi SoA có lợi:

\[
18+0{,}8Q < 5+2Q
\Rightarrow 13 < 1{,}2Q
\Rightarrow Q>10{,}83.
\]

Vì \(Q\) nguyên, mô hình này gợi ý **từ 11 lượt quét** trở lên SoA có tổng thời gian thấp hơn.

**Đây chỉ là số giả định để học cách quyết định**, không phải benchmark đã chạy. Thực tế `T_q` còn phụ thuộc N, cache, JIT, heap và đồng thời; cập nhật, snapshot output và GC cũng phải được đo.

### 20.4. JMH: khung benchmark Java có chuẩn bị dữ liệu

JMH là công cụ đo microbenchmark JVM có warm-up, fork và quản lý measurement. Đoạn code sau **cần dependency/cấu hình JMH**, không tự compile bằng JDK đơn thuần.

```java
import java.util.ArrayList;
import java.util.List;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class CatalogLayoutBenchmark {
    @Param({"100", "10000", "200000"})
    public int count;

    private TypedCatalogDemo.Catalog rows;
    private TypedCatalogDemo.Catalog columns;

    @Setup
    public void setup() {
        List<TypedCatalogDemo.Definition> definitions =
            new ArrayList<>(count);

        for (int i = 0; i < count; i++) {
            definitions.add(
                new TypedCatalogDemo.Definition(
                    new TypedCatalogDemo.SensorId("S-" + i),
                    20 + (i % 40),
                    50,
                    i % 3 != 0
                )
            );
        }

        rows = TypedCatalogDemo.rowCatalog(definitions);
        columns = TypedCatalogDemo.columnCatalog(definitions);
    }

    @Benchmark
    public TypedCatalogDemo.Statistics rowScan() {
        return rows.scanStatistics();
    }

    @Benchmark
    public TypedCatalogDemo.Statistics columnScan() {
        return columns.scanStatistics();
    }
}
```

### 20.5. Đọc kết quả benchmark đúng ngữ cảnh

- `@Setup` xây hai catalog **ngoài đoạn đo scan**. Đây là phép thử scan đã có dữ liệu, **không phải tổng build+scan**.
- `Scope.Thread` giúp mỗi JMH thread có state riêng, giảm tranh chấp giữa các benchmark workers; production có thể có nhiều request cùng truy cập **một catalog**. Muốn đo contention phải thiết kế phép thử khác.
- Cả hai phương thức trả `Statistics` để framework quan sát kết quả.
- `scanStatistics()` vẫn dùng `synchronized`, và cả hai implementation đều chịu overhead monitor.
- Dữ liệu cần có **cùng distribution** để phép so sánh công bằng.
- Nên chạy nhiều warm-up/measurement iterations, fork độc lập và thử kích thước vượt cache.
- Nếu muốn so chi phí tạo snapshot DTO, thêm benchmark `snapshot()`; nếu muốn so lookup, thêm benchmark `find()` với hit/miss cùng tỷ lệ.
- JMH microbenchmark không thay thế load test end-to-end, đặc biệt khi request còn DB/network/serialization.

### 20.6. Những metric cần theo dõi

| Metric | Câu hỏi |
|---|---|
| **CPU time / operation** | Layout mới giảm chi phí tính thật không? |
| **Allocation rate** | Có bớt tạo object/array trung gian không? |
| **GC pause / frequency** | Thay representation có giảm áp lực collector không? |
| **Peak heap/RSS** | Cột, index, snapshots cùng tồn tại tốn bao nhiêu RAM? |
| **Memory bandwidth/cache misses** | Đường quét có hưởng lợi locality không? |
| **Lookup p50/p95** | `Map` và ghép View có bị chậm hơn không? |
| **Batch update cost** | Validate, dedupe, lookup, commit có đủ nhanh không? |
| **Tail latency under concurrency** | Lock, GC, nhiều request có làm p99 xấu đi? |
| **Correctness** | Output, thứ tự, version, error semantics giữ nguyên? |
| **Build/migration cost** | Chuyển representation có xứng đáng không? |

### 20.7. Không “tăng tốc” bằng cách bỏ công việc

Một benchmark SoA bỏ qua các cảm biến `enabled=false` là đúng nếu AoS cũng bỏ qua. Nhưng nếu bản SoA không validate batch, không tạo version hay không xử lý lỗi ID lạ, việc nhanh hơn đến từ **làm thiếu công việc**.

**Benchmark chỉ có ý nghĩa sau khi đạt contract tests.**

## 21. Cách triển khai thay layout an toàn trong hệ thống đang chạy

### 21.1. Bước 1 — chụp hợp đồng hiện tại

Ghi lại:

- Public interface/class, constructor/factory, exceptions.
- Miền giá trị, đơn vị, absent/null semantics.
- Thứ tự kết quả, identity và equality.
- Snapshot vs live view, version.
- Thread-safety, ownership.
- JSON/database/message schema.
- Các tình huống input biên đang được hỗ trợ.

Một test suite định nghĩa hành vi quan sát được là **tài sản của migration**, không chỉ test implementation cũ.

### 21.2. Bước 2 — tạo adapter typed trước khi chuyển layout

Nếu hiện tại code đọc trực tiếp:

```java
legacySensorList.get(index).temperatureC;
```

có thể bước đầu tạo một `SensorCatalog` adapter **vẫn dùng implementation cũ**, rồi chuyển consumer sang gọi API typed. Khi consumer không còn phụ thuộc field/slot, có thể thay backend an toàn hơn.

```mermaid
flowchart LR
    A["Consumer cũ"] --> B["Typed Catalog API"]
    B --> C["Legacy Row backend"]
    B --> D["New Column backend"]
    C --> T["Contract test suite"]
    D --> T
```

Không cần chuyển hàng trăm consumer và storage trong cùng một thay đổi lớn. Mỗi bước có phạm vi kiểm chứng riêng.

### 21.3. Bước 3 — chạy chung contract tests

Một bộ test nên chạy **cùng dữ liệu và kỳ vọng** với:

- `RowCatalog`.
- `ColumnCatalog`.
- Bất kỳ backend mới sau này.

Có thể dùng factory `Supplier<Catalog>` để tái sử dụng cùng test. Không chỉ test một request happy path.

### 21.4. Bước 4 — so sánh kết quả theo workload đại diện

Chọn tập dữ liệu và chuỗi lệnh đại diện:

```text
Init 100.000 records
  -> 50 batch updates
  -> 10.000 random lookup
  -> 10.000 full scan
  -> 1.000 snapshot export
  -> batch lỗi ở cuối
  -> thử ID trùng/null/boundary
```

Sau mỗi bước quan trọng, so **kết quả public** và version; kiểm tra snapshot cũ không bị mutate. Nếu domain cho phép một sai số floating-point, xác định tolerance trước khi so.

### 21.5. Bước 5 — triển khai có khả năng rollback

Một kế hoạch vận hành có thể gồm:

1. Build/index phiên bản mới từ nguồn dữ liệu chuẩn.
2. Kiểm tra consistency và version của snapshot.
3. Chọn backend bằng cấu hình/factory ở thời điểm khởi tạo service.
4. Bật dần dưới giới hạn tải có quan sát metric.
5. Giữ đường rollback về implementation đã biết đúng.
6. Dừng hoặc đảo rollout khi correctness, latency, memory vượt ngân sách.

Trong hệ thống phân tán, chạy hai representation cùng lúc đòi hỏi **nguồn sự thật và giao thức cập nhật** rõ. Không thể chỉ “ghi vào cả hai Map” rồi tuyên bố trạng thái luôn đồng bộ.

### 21.6. Cẩn thận khi giữ cả hai representation trong rollout

Trong quá trình chuyển, peak RAM có thể tăng đáng kể vì:

- Rows cũ vẫn được reader giữ.
- Columns mới đã được build.
- Index và snapshot DTO của cả hai cùng tồn tại.
- GC chưa thu hồi object cũ.
- Event/update backlog tăng khi rebuild.

Hãy đo **peak heap/RSS trong giai đoạn migrate**, không chỉ memory ở trạng thái ổn định sau rollout.

## 22. Kiểm thử bổ sung: từ ví dụ nhỏ đến property và concurrency

### 22.1. Ma trận test bắt buộc

| Trường hợp | Kỳ vọng trên cả hai backend |
|---|---|
| Init rỗng | `snapshot().isEmpty()`, count=0, version=0 |
| Một sensor | Lookup, scan, snapshot đúng |
| ID trùng khi init | Bị từ chối trước khi công bố catalog |
| ID có khoảng trắng đầu/cuối | Từ chối theo hợp đồng SensorId |
| Nhiệt độ NaN/Infinity | Từ chối tại constructor/adapter |
| Nhiệt độ −100 hoặc 300 | Được chấp nhận theo miền ví dụ |
| Nhiệt độ ngoài miền | Bị từ chối |
| `find` ID lạ | `Optional.empty()` |
| `find` ID null | `NullPointerException` theo demo |
| Batch rỗng | Không đổi version, updatedCount=0 |
| Batch một ID hợp lệ | Chỉ một sensor thay đổi, version +1 |
| Batch nhiều ID | Các giá trị đúng, version +1 |
| Batch có ID trùng | Không cập nhật gì |
| Batch có ID lạ cuối danh sách | Không cập nhật gì |
| Batch có phần tử null | Từ chối trước commit |
| Sensor disabled vượt ngưỡng | Không tính cảnh báo |
| Nhiệt độ bằng ngưỡng | Không cảnh báo |
| Snapshot cũ sau update | Giá trị/version cũ giữ nguyên |
| Lookup theo ID bất kỳ sau update | Không phụ thuộc slot nội bộ |
| Hai caller cùng update một instance | Không quan sát nửa batch qua API đồng bộ |

### 22.2. Property-based testing

Sinh ngẫu nhiên:

- \(N\) từ 0 đến kích thước thử nghiệm.
- Các `SensorId` duy nhất.
- Nhiệt độ và ngưỡng nằm trong miền hợp lệ.
- Tập sensor enabled/disabled với nhiều tỷ lệ.
- Batch ID hợp lệ, trùng hoặc lạ.
- Trình tự update/lookup/scan/snapshot.

Sau mỗi lệnh, so **hai backend** với một reference model đơn giản. Đặc biệt test bất biến:

\[
\forall id:\ find_{\text{Row}}(id)=find_{\text{Column}}(id).
\]

\[
Statistics_{\text{Row}}=Statistics_{\text{Column}}
\]

theo chính sách so sánh số học đã định nghĩa.

Không chỉ so **số lượng**: hai tập sensor khác nhau có thể có cùng alertCount. Cần so đúng ID, version và các giá trị khi cần.

### 22.3. Test tính bất biến của snapshot

Một snapshot public không chỉ cần trả đúng data ngay lúc tạo. Phải thử:

1. Lấy `snapshotOld`.
2. Gọi `applyBatch` nhiều lần.
3. Đọc lại `snapshotOld`.
4. Khẳng định mọi `View` vẫn giữ value/version cũ.
5. Thử sửa danh sách qua `add/remove` và kiểm tra bị từ chối theo hợp đồng.
6. Nếu có payload array/map trong DTO tương lai, kiểm tra aliasing/deep copy.

### 22.4. Test concurrency không chỉ là chạy hai thread

Với `synchronized` của demo, cần kiểm tra nhiều reader/writer và xác minh không thấy version/data hỗn hợp qua API. Nhưng một test chạy 100 lần không chứng minh hoàn toàn **không có data race** ở những implementation khác.

Có thể dùng stress tests và công cụ quan sát JVM phù hợp, thiết kế invariants có thể kiểm tra và mô hình ownership rõ. Nếu mở rộng bằng `volatile`, lock-free hoặc `VarHandle`, mức chứng minh cần cao hơn rất nhiều.

## 23. Sai lầm thường gặp khi đổi layout nhưng muốn giữ API

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Trả `double[]` nội bộ | Caller sửa không qua validation | API typed snapshot/aggregate, encapsulation |
| Thay `Optional` bằng null | Thay absent semantics | Giữ kiểu trả và hợp đồng |
| Đổi `Map` lookup thành scan toàn mảng | Lookup p95 tăng | Giữ index theo ID khi workload cần |
| Dùng index mảng làm domain ID | Reorder gây nhầm identity | Value object `SensorId` |
| Đổi order khi dùng swap-remove | Kết quả export sai | Giữ order hoặc công bố thay đổi |
| Chỉ copy List, payload còn mutable | Snapshot cũ thay đổi | Copy/ownership sâu phù hợp |
| Record chứa `double[]` rồi gọi là immutable | Lộ alias mutable | Defensive copy hoặc API thao tác |
| Đổi thứ tự reduce float | Sai lệch kết quả bitwise | Hợp đồng precision/tolerance |
| Chỉ dùng `volatile version` | Reader thấy nửa batch | Lock/snapshot/version protocol đúng |
| Version tăng trên từng reading | Client mất batch semantics | Commit xong tăng một lần |
| Ghi giá trị trước khi validate toàn batch | Trạng thái một phần khi lỗi | Prepare/validate trước commit |
| Đổi kiểu/constructor record công khai | Source/binary consumer bị phá | Version API/DTO, compatibility tests |
| Expose implementation class | Caller phụ thuộc layout | Factory trả interface |
| Serialize object graph nội bộ | Migration schema khó | DTO/storage schema versioned |
| Dùng generic raw/unchecked để “linh hoạt” | Lỗi cast runtime | Typed adapter/parse |
| Giả định object heap layout cố định | Memory estimate sai | Đo JVM/config cụ thể |
| Chỉ đo vòng SoA không tính build | Quyết định sai workload | Đo build+scan+update+GC |
| Đổi layout khi DB-bound | Ít cải thiện latency | Trace toàn request, tối ưu I/O trước |
| Thêm tối ưu SIMD không kiểm tra kết quả | Có thể đổi precision/overflow | Reference tests và profiler |
| Bật backend mới không có rollback | Rủi ro production | Feature toggle, metric, canary phù hợp |
| Chạy hai backend mà không có source of truth | Divergence | Version, journal/replay và reconcile |
| Dùng chung writable buffer qua API | Race và snapshot stale | Owner rõ, immutable read model |

## 24. Bài tập thực hành

### Bài 1 — tách API khỏi storage

Một service có public method `ArrayList<SensorRow> getAllRows()`, client đọc và sửa field Row trực tiếp.

**Yêu cầu:** đề xuất interface typed thay thế và hai implementation khác layout. Nêu ít nhất ba điểm dễ phá compatibility.

**Gợi ý:** `Optional<View> find(ID)`, `List<View> snapshot()` và `Statistics scan()`; xem aliasing, thứ tự và validation.

### Bài 2 — typed value object

Một API nhận `String deviceId` ở 12 nơi. Có nhiều trường hợp ID rỗng, chứa khoảng trắng và bị nhầm với user ID.

**Yêu cầu:** thiết kế `DeviceId` record có validation, giải thích lợi ích và giới hạn của record.

**Gợi ý:** domain type giúp compile-time khác `UserId`; record không bảo đảm cả payload nested immutable.

### Bài 3 — phân tích AoS và SoA

Có 200.000 sensor, mỗi giây quét temperature/threshold/enabled; một lần/phút tra chi tiết một ID.

**Yêu cầu:** đề xuất hot/cold layout, index và API không cần trả buffer nội bộ.

**Gợi ý:** cột primitive cho scan, `Map<ID,slot>` cho lookup, typed DTO khi xuất.

### Bài 4 — tính payload

Mỗi sensor có hai `double` và một `byte` trong SoA.

**Yêu cầu:** tính payload ba cột khi \(N=200.000\). Liệt kê ít nhất năm thành phần ngoài payload.

**Gợi ý:** 3.400.000 byte, chưa có IDs, HashMap, headers, snapshots, GC, batch buffers.

### Bài 5 — batch lỗi cuối danh sách

Batch gồm 99 ID hợp lệ, phần tử 100 là ID chưa đăng ký. Code cũ đã cập nhật 99 phần tử.

**Yêu cầu:** sửa thành validate/resolve toàn bộ rồi commit. Chỉ ra tại sao dùng `synchronized` vẫn chưa đủ nếu thuật toán ghi quá sớm.

**Gợi ý:** synchronized ngăn reader chen vào, nhưng vẫn để lại **state sai sau exception**.

### Bài 6 — snapshot alias

Một record `Snapshot(double[] data)` nhận mảng rồi trả nguyên mảng ở accessor.

**Yêu cầu:** tạo phiên bản chống alias trong constructor và accessor; phân tích chi phí khi gọi thường xuyên.

**Gợi ý:** `clone()` cả hai phía; hot path nên cân nhắc API khác.

### Bài 7 — tương thích Java/JVM

Một thư viện đổi public method từ `List<Double> read()` thành `double[] read()`.

**Yêu cầu:** phân tích source, binary và behavioral compatibility. Đề xuất cách giữ API cũ và thêm đường đọc hiệu năng cao mới mà không phá caller.

**Gợi ý:** giữ method cũ, thêm typed batch view/projection với lifecycle rõ hoặc interface versioned.

### Bài 8 — record API evolution

Một public record `Reading(ID, value)` được đổi thành `Reading(ID, value, observedAt)`.

**Yêu cầu:** chỉ ra ảnh hưởng tới constructor, equality, reflection và serialization. Đề xuất migration.

**Gợi ý:** DTO có version, overload/factory khi phù hợp, consumer contract tests.

### Bài 9 — Java Memory Model

Writer sửa `temperature[0]`, `temperature[1]` rồi ghi `volatile version`. Reader đọc hai giá trị không lock.

**Yêu cầu:** vì sao có thể nhận hỗn hợp state? Đề xuất snapshot/owner protocol.

**Gợi ý:** visibility một biến không tương đương atomic read của toàn bộ tập field.

### Bài 10 — Index mapping

Sau khi xóa phần tử giữa `ids[]` và nén mảng, `indexById` chưa được cập nhật.

**Yêu cầu:** nêu một tình huống lookup trả nhầm dữ liệu và đề xuất cách rebuild hoặc update mapping.

**Gợi ý:** ID là danh tính, index là vị trí có thể đổi.

### Bài 11 — hai loại hiệu năng

SoA build mất 18 ms, AoS build 5 ms; quét SoA mất 0,8 ms/lượt, AoS mất 2 ms/lượt.

**Yêu cầu:** tìm số lượt quét tối thiểu để SoA có tổng thời gian ít hơn, khi bỏ qua các chi phí khác.

**Gợi ý:** \(18+0,8Q<5+2Q\) ⇒ \(Q\ge11\).

### Bài 12 — tìm bottleneck thật

Một request mất 125 ms, 95 ms chờ SQL, 20 ms serialize và 10 ms tính số trên ArrayList.

**Yêu cầu:** phân tích mức cải thiện end-to-end nếu phần tính số được tăng tốc 2 lần. Nên điều tra gì trước?

**Gợi ý:** 125 → 120 ms, giảm 4% latency; SQL và output có thể ưu tiên hơn.

### Bài 13 — binary vs behavior

Một thư viện giữ tất cả public descriptors nhưng đổi thứ tự `snapshot()` từ thứ tự khởi tạo sang hash-map iteration order.

**Yêu cầu:** caller có thể compile/chạy nhưng bị lỗi nghiệp vụ nào? Cách test compatibility?

**Gợi ý:** sorted export, stable UI, deterministic replay; test thứ tự khi contract yêu cầu.

### Bài 14 — JMH công bằng

Nhóm A đo AoS bằng `snapshot().stream().filter().count()`; nhóm B đo SoA bằng `scanStatistics()`.

**Yêu cầu:** phép so đã công bằng chưa? Cần so hai trường hợp nào?

**Gợi ý:** đó là hai đường API khác nhau; đo cùng nhiệm vụ thực và tách riêng chi phí tạo DTO/snapshot nếu muốn hiểu nguyên nhân.

### Bài 15 — rollout hai representation

Trong lúc nâng cấp, service phải giữ Row và Column cùng tồn tại.

**Yêu cầu:** đề xuất nguồn sự thật, cơ chế cập nhật, reconciliation và rollback. Metric nào phải theo dõi khi peak RAM tăng?

**Gợi ý:** snapshot/version/event log có giao thức, không ghi hai bản mutable độc lập không kiểm tra.

### Bài 16 — streaming view và ownership

Một API cấp `DoubleBuffer.asReadOnlyBuffer()` rồi worker khác sửa backing buffer.

**Yêu cầu:** tại sao read-only view không phải immutable snapshot? Đề xuất hai chính sách an toàn.

**Gợi ý:** copy/snapshot riêng hoặc khóa/lease read-only với thời hạn, không tái sử dụng khi reader còn sống.

### Bài 17 — bản ghi tài chính

Một nhóm muốn đổi `BigDecimal` sang `double[]` để tính tổng tiền nhanh hơn.

**Yêu cầu:** phân tích vì sao thay này không thể coi là thay layout không đổi semantics. Đề xuất kiểu số và chính sách hợp đồng phù hợp.

**Gợi ý:** decimal/đơn vị tiền integer, rounding, overflow và audit quan trọng hơn SIMD.

### Bài 18 — ECS và domain identity

Một ECS engine lưu entity tại dense index và cho consumer dùng index làm ID bền vững. Sau swap-remove, consumer tra nhầm entity.

**Yêu cầu:** thiết kế typed ID/handle phù hợp với lifecycle, generation và mapping, nhưng giữ domain ID không đổi.

**Gợi ý:** phân biệt `EntityHandle(slot,generation)` và `DomainId`.

## 25. Checklist trước khi thay đổi biểu diễn nội bộ

1. **Hợp đồng public có kiểu rõ chưa?** Không rò rỉ mutable array, index, layout hoặc raw Map không cần thiết.
2. **Đã liệt kê consumer chưa?** Java clients, JSON, reflection, persistence, test và những tích hợp ngoài process?
3. **Đơn vị/miền giá trị rõ chưa?** Nullability, NaN, overflow, signed zero, thời gian và encoding?
4. **Identity tách khỏi vị trí chưa?** ID không đổi nếu sort/swap/compact?
5. **Output order có được hứa không?** Nếu có, representation mới vẫn giữ?
6. **Snapshot là giá trị hay live view?** Có alias nào cho phép đổi dữ liệu cũ không?
7. **Cần đồng bộ gì?** Lock, immutable snapshot, version, owner, reader-writer protocol?
8. **Batch có all-or-nothing không?** Validate mọi phần tử trước ghi?
9. **Lỗi API có giữ nguyên không?** Optional/exception/result và null handling?
10. **Index đồng bộ với cột chưa?** Cùng N, cùng mapping ID → slot?
11. **Serialization có tách khỏi storage không?** Schema version, mapper, compatibility tests?
12. **Đã chạy chung contract tests trên hai backend chưa?**
13. **Có reference implementation/test property không?** Dữ liệu biên, ID trùng, batch lỗi, snapshot cũ?
14. **Có số đo hot path không?** Scan, lookup, update, allocation, GC, cache/bandwidth?
15. **Có tính đủ build và conversion không?** Một lần hay hàng nghìn lượt dùng?
16. **Có giới hạn peak RAM khi migration không?** Hai representation cùng tồn tại, snapshot cũ?
17. **Có chiến lược rollback không?** Có thể quay về implementation cũ khi quan sát sai lệch?
18. **Lợi ích có đáng độ phức tạp không?** Nếu N nhỏ hoặc request DB-bound, giữ code đơn giản hơn.

## 26. Ghi nhớ

- **API typed mô tả ý nghĩa dữ liệu và thao tác**, còn mảng, object, chunk, index hay off-heap là chi tiết implementation.
- **AoS → SoA không nhất thiết là breaking change** nếu public interface, identity, thứ tự, errors, version, snapshots và serialization contracts được bảo vệ.
- **Java record giúp mô tả dữ liệu rõ**, nhưng không tự deep-freeze array/map và không miễn việc version hóa DTO public.
- **Primitive arrays có thể giảm boxing/indirection** cho đường quét số, nhưng hiệu quả phụ thuộc workload, JIT, GC, cache và chi phí build.
- **Dùng projection và phép xử lý có mục đích** như `scanStatistics()` để hot loop không phải xây triệu DTO chỉ vì API cấp bản ghi tồn tại.
- **Giữ buffer mutable private**, quản lý ownership, generation/index mapping và commit theo lô; nếu lộ live view thì đổi layout sau này sẽ khó hơn.
- **Java Memory Model vẫn áp dụng**: `final`/`volatile` không tự bảo đảm snapshot nhiều field; lock hoặc giao thức công bố trạng thái phải đúng.
- **Source, binary, behavioral và schema compatibility là các trục khác nhau**. Code compile được không có nghĩa kết quả nghiệp vụ không đổi.
- **Đổi layout theo bằng chứng**: đo cả build, update, scan, snapshot, GC, RSS, p95/p99 và workload đa request.
- **Thay đổi từng bước có contract tests và rollback** giúp triển khai representation mới mà không bắt toàn bộ consumer đổi theo.

Khi thiết kế Java/JVM theo tư duy Data-Oriented Programming, hãy hỏi **“người dùng API cần biết dữ liệu nào và được phép làm gì?”** trước khi hỏi **“dữ liệu được đặt ở object, mảng primitive hay chunk nào?”**. Một interface có kiểu rõ, bất biến dễ kiểm chứng và ranh giới ownership chặt cho phép thay đổi biểu diễn để cải thiện locality, batch processing hay SIMD mà không lan sự phức tạp vào nghiệp vụ. **Giữ API ổn định là giữ hợp đồng quan sát được, không chỉ giữ tên phương thức**; mọi tối ưu nên được xác minh bằng test và phép đo trên workload thực.
