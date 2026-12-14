# Cập nhật mạnh, cập nhật yếu và điều kiện sử dụng

## Mục tiêu học tập

Trong Java, một phép gán như `value = 7` khá dễ phân tích nếu `value` là biến cục bộ riêng biệt. Nhưng khi gặp `reference.field = 7`, `array[index] = 7` hoặc một lời gọi có thể sửa đối tượng, trình phân tích tĩnh phải trả lời câu hỏi quan trọng: **phép ghi đang thay đổi chính xác ô nhớ nào?** Nếu không thể xác định chắc chắn, việc coi một phép ghi là thay thế hoàn toàn giá trị cũ có thể khiến công cụ **bỏ sót lỗi**.

Đây là lý do phân tích bộ nhớ và alias sử dụng hai kiểu chuyển trạng thái:

- **Cập nhật mạnh** (*strong update*): có đủ bằng chứng rằng ô nhớ đích chắc chắn bị ghi, nên có thể **loại thông tin cũ** của chính ô đó và thay bằng thông tin mới.
- **Cập nhật yếu** (*weak update*): phép ghi có thể tác động đến một hoặc nhiều ô nhớ; đối với mỗi ô có thể bị tác động, cần **giữ cả khả năng giá trị cũ lẫn giá trị mới**.

Bài học thuộc chương **Bộ nhớ và alias** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Các nguyên tắc này được dùng trong phân tích tĩnh mã nguồn/bytecode, CFG, luồng dữ liệu, diễn giải trừu tượng, các quy tắc lỗi và bảo mật cũng như quá trình xử lý cảnh báo trong IDE, build và CI.

Sau bài học, bạn có thể:

1. Phân biệt **đối tượng cụ thể**, **vị trí bộ nhớ trừu tượng**, **points-to set**, **may-alias** và **must-alias**.
2. Viết phép chuyển của strong update và weak update, tính trạng thái trừu tượng sau một phép ghi Java.
3. Xác định **điều kiện đủ** để cập nhật mạnh một ô nhớ trừu tượng và hiểu vì sao `points-to` có một phần tử chưa luôn đủ.
4. Vẽ đường đi của các tham chiếu qua phép gán, truy cập field, mảng và lời gọi phương thức.
5. Nhận ra hậu quả của cập nhật sai: **false negative** khi xóa khả năng cũ không hợp lệ, hoặc **false positive** khi giữ quá nhiều khả năng không còn tồn tại.
6. Áp dụng các bước kiểm chứng alias/heap để điều tra cảnh báo nullness, giá trị nguy hiểm, tài nguyên và dữ liệu không tin cậy.

## 1. Đối tượng và tham chiếu trong Java

Java quản lý đối tượng qua **tham chiếu**. Hai biến tham chiếu có thể cùng trỏ đến một đối tượng; khi một biến dùng để sửa field, biến kia quan sát được thay đổi đó.

```java
public final class AliasIntroduction {
    static final class Box {
        int value;
        Box(int initial) {
            this.value = initial;
        }
    }

    static int example() {
        Box first = new Box(3);
        Box second = first;     // Hai tham chiếu cùng một đối tượng.
        second.value = 7;
        return first.value;    // 7, không phải 3.
    }
}
```

Trong ví dụ, `first == second` là `true` vì cả hai giữ tham chiếu tới cùng đối tượng. Phép gán `second = first` **sao chép giá trị tham chiếu**, không sao chép đối tượng. Cách nói “Java truyền tham chiếu bằng tham chiếu” là thiếu chính xác: Java luôn **truyền đối số bằng giá trị**; đối với biến kiểu tham chiếu, giá trị đó chỉ tới đối tượng mà caller và callee có thể cùng truy cập.

### 1.1. Một mô hình heap trừu tượng giản lược

Để suy luận, ta ký hiệu:

- `Pt(v)`: **tập các vị trí trừu tượng** mà tham chiếu `v` có thể trỏ đến (*points-to set*).
- `H(ℓ.f)`: thông tin trừu tượng về giá trị field `f` của đối tượng tại vị trí `ℓ`.
- `⊔`: **join** (phép hợp nhất) trong miền trừu tượng đang dùng.
- `⊥`: không có trạng thái khả thi; một ô chưa biết giá trị không đồng nghĩa với `⊥`.

Một trạng thái phân tích có thể mô tả bởi `(Env, Pt, H)`: ánh xạ biến và tham chiếu cùng với các giá trị heap trừu tượng. Các công cụ thật có thể dùng biểu diễn khác, nhưng ba thành phần này đủ cho ví dụ.

```text
Trước phép ghi:
Pt(first)  = {ℓA}
Pt(second) = {ℓA}
H(ℓA.value) = {3}

Lệnh: second.value = 7

Sau phép ghi:
H(ℓA.value) = {7}
```

Nếu `ℓA` đại diện đúng **một đối tượng cụ thể duy nhất**, và mọi đường đến phép ghi đều dùng tham chiếu `second` trỏ tới đối tượng ấy, ta có thể **cập nhật mạnh** field của nó. Giá trị 3 bị loại khỏi thông tin của field.

## 2. Strong update và weak update khác nhau ở đâu?

Xem một phép ghi `p.value = 7` và ký hiệu `V = {7}` cho giá trị mới.

**Strong update** tại một ô nhớ đã biết chắc chắn bị ghi:

```text
H'(ℓ.value) = V
```

**Weak update** tại một ô nhớ *có thể* bị ghi:

```text
H'(ℓ.value) = H(ℓ.value) ⊔ V
```

Những ô nhớ chắc chắn không bị ảnh hưởng phải được giữ nguyên. Khi `Pt(p)` gồm nhiều ứng viên, một mô hình bảo thủ có thể áp dụng weak update với mỗi ứng viên.

| Tính chất | Strong update | Weak update |
| --- | --- | --- |
| Hiểu biết về đích ghi | Ô nhớ cụ thể bị ghi **chắc chắn và duy nhất** trong trạng thái đang xét | Một ô có thể được ghi, cũng có thể không |
| Thông tin trước phép ghi | Được **loại** cho ô chắc chắn được ghi | Được **giữ** và join với thông tin mới |
| Lý do | Không có đường nào giữ giá trị cũ của chính ô đó sau phép ghi | Có đường giữ giá trị cũ ở ô đó vì phép ghi có thể nhắm ô khác |
| Độ chính xác | Thường cao hơn khi áp dụng hợp lệ | Bảo thủ hơn; có thể thêm khả năng không thực |
| Rủi ro nếu dùng sai | Có thể bỏ mất giá trị thực → false negative/không sound | Có thể làm báo thừa, nhưng bảo toàn khả năng cần thiết nếu transfer sound |

**Không nên hiểu weak update là JVM thực hiện cả hai phép ghi.** Ở runtime, một phép gán field trên một đối tượng cụ thể thay đổi đúng field của đối tượng đó. Weak update là **phép tính của analyzer** khi chưa biết đó là đối tượng nào.

### 2.1. Đặt phép chuyển vào một trạng thái trừu tượng

Giả sử phép gán thực sự được thực hiện bình thường, receiver không null, và `Pt(p) = {ℓA, ℓB}`. Với mỗi `ℓ`:

```text
H'(ℓA.value) = H(ℓA.value) ⊔ {7}
H'(ℓB.value) = H(ℓB.value) ⊔ {7}
```

Ta không được thay cả hai ô thành `{7}` vì một lần thực thi chỉ có một đối tượng làm đích. Với một ô cụ thể, khả năng không phải đích ghi **phải giữ giá trị cũ**.

Khi đánh giá `p.value = 7`, Java có thể ném `NullPointerException` nếu `p == null`. Các công thức trên đang mô tả **đường ghi hoàn tất bình thường**. Phân tích đầy đủ còn cần mô hình hóa nhánh ngoại lệ và thứ tự đánh giá biểu thức.

## 3. Ví dụ chính: hai đối tượng, một tham chiếu chưa biết đích

Xét phương thức Java sau:

```java
public final class UpdateDemo {
    static final class Box {
        int value;
        Box(int initial) {
            value = initial;
        }
    }

    static int sumAfterWrite(boolean chooseLeft) {
        Box left = new Box(0);
        Box right = new Box(10);
        Box selected = chooseLeft ? left : right;

        selected.value = 7;
        return left.value + right.value;
    }
}
```

Chỉ có hai trường hợp:

| `chooseLeft` | Đích thực của `selected` | `left.value` sau ghi | `right.value` sau ghi | Giá trị trả về |
| --- | --- | ---: | ---: | ---: |
| `true` | `left` | 7 | 10 | 17 |
| `false` | `right` | 0 | 7 | 7 |

Không có trường hợp nào `left` và `right` **đồng thời** bị thay thành 7. Cũng không có trường hợp cả hai đều giữ nguyên: phép gán đã hoàn thành trên một đối tượng.

### 3.1. Points-to trước phép ghi

Đặt `ℓL` và `ℓR` là hai vị trí trừu tượng **khác nhau**, mỗi vị trí đại diện duy nhất một đối tượng cụ thể được tạo từ hai lệnh `new` ở ví dụ (khi xét một lần gọi và không gộp các lần gọi khác):

```text
Pt(left)     = {ℓL}
Pt(right)    = {ℓR}
Pt(selected) = {ℓL, ℓR}

H(ℓL.value) = {0}
H(ℓR.value) = {10}
```

```mermaid
flowchart LR
    S["selected"] -->|"có thể"| L["ℓL: left.value = 0"]
    S -->|"có thể"| R["ℓR: right.value = 10"]
    LV["left"] -->|"chắc chắn"| L
    RV["right"] -->|"chắc chắn"| R
```

Chỉ biết `selected` có thể trỏ tới **một trong hai** đối tượng. Do đó, một phân tích không tách riêng các đường cần dùng **weak update**.

### 3.2. Tính weak update từng ô

Phép ghi `selected.value = 7` mang thông tin `V = {7}`. Nếu miền biểu diễn bằng tập các hằng có thể xảy ra:

```text
H'(ℓL.value) = {0}  ⊔ {7} = {0, 7}
H'(ℓR.value) = {10} ⊔ {7} = {7, 10}
```

Nếu dùng miền **khoảng** thay vì tập rời rạc:

```text
H'(ℓL.value) = [0, 7]
H'(ℓR.value) = [7, 10]
```

Những trạng thái trừu tượng này **bao phủ** hai kết quả thực tế. Chúng cũng cho phép những tổ hợp không có ở runtime, ví dụ `(left.value=7, right.value=7)` khi xem hai ô độc lập. Sự mất **tương quan** này có thể làm analyzer không chứng minh được một điều kiện trên tổng, dù ta đã tính được hai kết quả cụ thể là 17 và 7.

### 3.3. Vì sao strong update cả hai ô là sai?

Nếu viết nhầm:

```text
H'(ℓL.value) = {7}
H'(ℓR.value) = {7}
```

analyzer sẽ cho rằng kết quả trả về luôn 14. Nhưng trong cả hai lần chạy thực tế, tổng là **17 hoặc 7**, không phải 14. Phân tích này đã **loại mất mọi kết quả thật** và không còn là over-approximation sound.

Lỗi ngược lại cũng có thể xảy ra: nếu analyzer quá bảo thủ và coi phép ghi có thể không xảy ra, hoặc gộp nhiều vị trí hơn cần thiết, các giá trị không thực có thể còn nhiều hơn. Cần chọn phép cập nhật theo bằng chứng alias thực tế, không chỉ theo sở thích “càng mạnh càng tốt”.

### 3.4. Nếu tách đường điều khiển thì sao?

Một phân tích nhạy đường đi (*path-sensitive*) có thể giữ hai trạng thái:

```text
Nhánh chooseLeft == true:
    Pt(selected) = {ℓL}
    strong update ℓL.value = 7
    ℓR.value = 10

Nhánh chooseLeft == false:
    Pt(selected) = {ℓR}
    strong update ℓR.value = 7
    ℓL.value = 0
```

Mỗi nhánh được biết chính xác đích, nên **trong từng trạng thái nhánh**, có thể thực hiện strong update. Khi gộp hai trạng thái sau đó, analyzer vẫn cần giữ **cả hai khả năng**. Nếu gộp từng field độc lập, kết quả quay về các tập `{0,7}` và `{7,10}`; nếu giữ quan hệ giữa hai field, analyzer biết tổng chỉ thuộc `{7,17}`.

```mermaid
flowchart TD
    E([Entry]) --> C{"chooseLeft?"}
    C -- "true" --> T["selected = left; strong update ℓL.value = 7"]
    C -- "false" --> F["selected = right; strong update ℓR.value = 7"]
    T --> JT["Trạng thái thực: (7,10), sum = 17"]
    F --> JF["Trạng thái thực: (0,7), sum = 7"]
    JT --> J["Join: giữ cả hai trạng thái hoặc xấp xỉ"]
    JF --> J
    J --> X([Return])
```

**Rút ra:** strong/weak update phụ thuộc **độ chính xác của vị trí đích trong trạng thái phân tích tại phép ghi**, không phải bản thân cú pháp `.value = 7`.

## 4. Điều kiện dùng cập nhật mạnh: một đích thôi đã đủ chưa?

Một điều kiện đủ thường gặp để strong update một ô heap trừu tượng là:

1. **Đích ghi được xác định chắc chắn** trên đường thực thi đang phân tích; không có lựa chọn giữa các ô khác nhau.
2. **Vị trí trừu tượng là singleton concrete location**: ô được đại diện không gộp nhiều ô cụ thể khác nhau mà chỉ một số trong đó được ghi.
3. **Phép ghi thực sự hoàn thành** trên đường đang xét: không bị bỏ qua vì điều kiện, ngoại lệ trước phép ghi hoặc đường điều khiển khác.
4. **Đúng field/index và alias semantics** được mô hình hóa. Khi cập nhật, mọi tham chiếu khác cùng trỏ đến ô đó phải quan sát được giá trị mới.
5. Mô hình đang xét không bỏ qua những can thiệp có thể làm kết luận không còn đúng (ví dụ tác động của luồng khác trong phân tích đa luồng).

Nếu một trong các yếu tố quan trọng này không được chứng minh, công cụ thường phải cập nhật yếu hoặc tách/tinh chỉnh trạng thái.

### 4.1. Singleton points-to set chưa luôn đủ

Giả sử `Pt(p) = {ℓLoop}` nhưng `ℓLoop` là vị trí **tóm tắt** (*summary location*), đại diện **nhiều đối tượng cụ thể được cấp phát ở cùng một dòng `new` qua nhiều lượt lặp**. Tập points-to chỉ có **một phần tử trừu tượng**, không có nghĩa trong runtime chỉ có **một đối tượng**.

Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;

final class AllocationSiteDemo {
    static final class Box {
        int value;
    }

    static int run() {
        List<Box> boxes = new ArrayList<>();
        for (int i = 0; i < 2; i++) {
            boxes.add(new Box()); // Cùng một allocation site, tạo hai đối tượng.
        }
        boxes.get(0).value = 7;
        return boxes.get(1).value; // 0
    }
}
```

Trong đoạn mã, hai lần thực hiện `new Box()` tạo **hai đối tượng khác nhau**, dù cùng vị trí nguồn/bytecode. Một heap abstraction dựa đơn thuần vào allocation site có thể gộp cả hai thành `ℓLoop`:

```text
ℓLoop ≈ {object tạo ở lượt 0, object tạo ở lượt 1}
```

Khi thấy `boxes.get(0).value = 7`, nếu công cụ chỉ biết đích thuộc `ℓLoop` mà chưa phân biệt đối tượng thứ nhất với thứ hai, **không được strong-update toàn bộ `ℓLoop.value` thành 7**: điều đó sẽ gán nhầm cho đối tượng thứ hai. Cần weak update hoặc heap abstraction tinh hơn, chẳng hạn tách theo đối tượng/đường gọi/vòng lặp khi có thể.

**Điều kiện thực chất là “singleton concrete object/cell”, không chỉ “một node trong points-to graph”.** Đây là khác biệt quan trọng giữa *singleton abstract object* và *summary abstract object*.

### 4.2. Must-alias không có nghĩa biết duy nhất object nào

```java
static void updateThroughAlias(Box left, Box right, boolean chooseLeft) {
    Box selected = chooseLeft ? left : right;
    Box alias = selected;      // selected và alias must-alias trên đường bình thường.
    alias.value = 7;
}
```

`selected` và `alias` chắc chắn tham chiếu cùng một đối tượng **trong mỗi lần thực thi**. Nhưng nếu `left` và `right` có thể khác nhau và analyzer chưa biết chọn bên nào, `Pt(alias)` vẫn có nhiều đích. Quan hệ **must-alias giữa hai biến** không đủ để mạnh tay thay field của **cả** `left` và `right`.

Công cụ có thể giữ quan hệ “đọc `selected.value` sau `alias.value=7` cho kết quả 7” nếu không có tác động xen giữa và chúng chắc chắn là cùng tham chiếu khác null. Tuy nhiên, việc cập nhật các **ô heap ứng viên** riêng lẻ vẫn cần tôn trọng khả năng chỉ một trong số chúng bị ghi.

### 4.3. Biến cục bộ khác field trên heap

Với một biến cục bộ primitive `int count`, phép gán `count = 7` trên một đường đang xét thường thay thế được giá trị cũ của **slot cục bộ đó**. Ví dụ:

```java
static int localOverwrite(int input) {
    int count = input;
    count = 7;              // count hiện chắc chắn bằng 7.
    return count;
}
```

Không có alias tới ô biến cục bộ Java primitive theo cách tồn tại với field của đối tượng. Tuy nhiên, khi gộp **nhiều đường** mà chỉ một đường thực hiện phép gán, kết quả vẫn cần join trạng thái từ các đường:

```java
static int conditionalOverwrite(int input, boolean enabled) {
    int count = input;
    if (enabled) {
        count = 7;
    }
    return count; // 7 hoặc input tùy enabled.
}
```

Ở nhánh `enabled=true`, `count=7` là một strong update hợp lệ; **sau điểm hội tụ**, không được khẳng định mọi lần chạy đều có `count=7`.

## 5. Mảng: chỉ số có biết chính xác không?

Một phép ghi mảng cũng là cập nhật bộ nhớ:

```java
static int sumAfterArrayWrite(boolean first) {
    int[] values = {0, 10};
    int index = first ? 0 : 1;
    values[index] = 7;
    return values[0] + values[1];
}
```

Nếu `index=0` thì mảng thành `[7,10]` và trả 17; nếu `index=1` thì thành `[0,7]` và trả 7.

Trong một phân tích không tách đường:

```text
Index có thể là {0,1}
H(array[0]) trước = {0}
H(array[1]) trước = {10}

weak update:
H'(array[0]) = {0,7}
H'(array[1]) = {10,7}
```

**Khi nào strong update được?** Khi analyzer chứng minh được đối tượng mảng là duy nhất, `index` chính xác và câu lệnh ghi hoàn thành bình thường, có thể mạnh tay cập nhật `array[0]` hoặc `array[1]` tương ứng.

Với mảng lớn, một số công cụ không giữ mỗi phần tử thành một ô mà dùng **array summary location**, gom các chỉ số vào cùng một miền. Khi đó `values[0] = 7` có thể phải được xử lý yếu trong miền tóm tắt nếu mô hình không có ô riêng cho phần tử 0.

Ngoài ra, Java còn có các đường lỗi như `NullPointerException` và `ArrayIndexOutOfBoundsException`. Một phép ghi không hoàn thành vì lỗi không thể được mô hình hóa như một cập nhật thành công trong trạng thái trước khi thoát bằng ngoại lệ.

## 6. Field sensitivity, alias và call graph

### 6.1. Phân biệt từng field

```java
static final class Session {
    int quota;
    boolean verified;
}

static void approve(Session session) {
    session.verified = true;
}
```

Một phân tích **field-sensitive** có thể theo dõi riêng `session.quota` và `session.verified`. Phân tích **field-insensitive** có thể gộp các field vào một biểu diễn rộng hơn, giảm chi phí nhưng mất độ chính xác. Dù field-sensitive, analyzer vẫn cần biết `session` trỏ tới đối tượng nào để quyết định strong/weak update.

### 6.2. Tác động của lời gọi liên phương thức

```java
static void setSafe(Box box) {
    box.value = 7;
}

static int invoke(Box original) {
    Box alias = original;
    setSafe(alias);
    return original.value;
}
```

Nếu `original` khác null và không có ghi đè sau lời gọi, giá trị được đọc ở cuối `invoke` là 7: `alias` và `original` chỉ cùng một đối tượng. Một analyzer liên phương thức muốn hiểu điều này cần **nội tuyến** phần thân `setSafe` hoặc dùng **summary** mô tả hiệu ứng `box.value := 7` trên đối tượng do tham số trỏ tới, cùng đường ngoại lệ khi receiver null.

Với call graph đa hình, `setSafe` có thể được thay bằng lời gọi phương thức ảo từ nhiều implementation; analyzer phải xét các đích khả thi. Nếu thiếu một đích có thể sửa field, kết quả phân tích có nguy cơ bỏ sót đường gây lỗi.

### 6.3. Định danh trừu tượng theo allocation site

Các cách tóm tắt heap thường dùng:

| Chiến lược biểu diễn | Ưu điểm | Nguy cơ với update |
| --- | --- | --- |
| Theo **allocation site** | Gọn, dễ mở rộng | Nhiều đối tượng runtime ở cùng site bị gộp; strong update có thể không hợp lệ |
| Theo **object/context sensitivity** | Tách thêm các đối tượng theo receiver/call context | Chi phí cao; vẫn có thể có summary location |
| **Access path** như `p.next.value` | Gần cú pháp Java, tiện mô tả field | Alias và thay đổi heap có thể làm access path trỏ sang ô khác |
| **Field-insensitive heap** | Rất gọn | Dễ làm lẫn thuộc tính, gây báo thừa |
| **Array index-sensitive** | Phân biệt một số phần tử | Tốn bộ nhớ; chỉ số ký hiệu vẫn có thể không chính xác |

Không có chiến lược nào “luôn strong update”. Chính sách cập nhật phải phù hợp với khả năng diễn đạt và bảo đảm của mô hình heap.

## 7. Kết nối với may-alias, must-alias, points-to và join

**May-alias** là quan hệ “hai tham chiếu **có thể** chỉ cùng một đối tượng trong ít nhất một lần thực thi”; **must-alias** nghĩa là “hai tham chiếu **chắc chắn** chỉ cùng đối tượng trong mọi trạng thái khả thi tại điểm xét” (với xử lý null phù hợp). **No-alias** nghĩa là không có trạng thái khả thi nào chúng chỉ cùng một đối tượng.

| Quan hệ | Ví dụ | Hệ quả khi viết `p.field = v` |
| --- | --- | --- |
| No-alias | Hai object mới khác nhau, được phân biệt chắc chắn | Ghi qua `p` không ảnh hưởng object mà `q` trỏ tới |
| Must-alias | `q = p` và không có phép gán lại | Ghi qua `p` được quan sát qua `q` nếu receiver hợp lệ |
| May-alias | `p` có thể chọn một trong hai object | Thường cần weak update cho từng ô ứng viên trong trạng thái đã gộp |
| Không biết đích | Reflection/native code/library model thiếu | Phải dùng phép xấp xỉ bảo thủ theo phạm vi heap có thể bị sửa |

### 7.1. Join sau nhánh có thể làm mất chính xác

Trong `UpdateDemo`, nếu giữ hai trạng thái riêng, mỗi nhánh có một đích ghi duy nhất. Nhưng sau khi gộp `Pt(selected)` thành `{ℓL, ℓR}` **trước phép ghi**, analyzer phải weak-update hai ô. Như vậy, thứ tự **tách trạng thái / join / thực hiện phép ghi** ảnh hưởng đến lượng thông tin còn giữ.

```text
Phân tích tách đường:
  đường A: strong update ℓL
  đường B: strong update ℓR
  join hai trạng thái sau khi ghi

Phân tích gộp sớm:
  Pt(selected) = {ℓL, ℓR}
  weak update ℓL và ℓR
```

Nếu cuối cùng đều join từng field độc lập, kết quả có thể giống nhau. Nhưng nếu một phân tích giữ **tương quan có điều kiện** giữa đích ghi và giá trị, nó có thể chứng minh thêm những tính chất mà phân tích weak-update không quan hệ chưa chứng minh được.

### 7.2. Weak update là over-approximation, không phải “lỗi thuật toán”

Giữ `{0,7}` cho `left.value` không phải khẳng định field sẽ nhận **cả hai giá trị cùng lúc**. Nó có nghĩa: do phân tích chưa biết đường thực thi, sau phép ghi field này **có thể vẫn là 0 hoặc đã thành 7**.

Khi xây dựng công cụ kiểm tra lỗi, giữ tập khả năng như vậy thường cần thiết để **không bỏ qua đường nguy hiểm thực tế**. Cảnh báo thừa là một đánh đổi thường thấy của xấp xỉ bảo thủ.

## 8. Ảnh hưởng đến các quy tắc tìm lỗi và bảo mật

### 8.1. Cảnh báo false positive do weak update

Giả sử đã có kiểm tra chắc chắn rằng `selected` trỏ đúng một object cụ thể trên đường hiện tại, nhưng analyzer gộp object đó với nhiều object khác vào một summary location. Sau lệnh `selected.value = 7`, nó có thể chỉ biết `selected.value ∈ {old,7}`. Nếu ở ngay sau có phép chia `100 / selected.value`, analyzer có thể báo chia cho 0 do giá trị cũ bao gồm 0.

Trong Java đơn luồng và không có can thiệp làm thay đổi receiver hoặc field giữa hai lệnh, **nếu phép ghi hoàn tất bình thường và lần đọc dùng cùng object/field**, giá trị đọc thực tế là 7. Một cảnh báo chia cho 0 chỉ do giữ giá trị cũ của chính object đó có thể là false positive. Cần kiểm tra liệu phân tích có bỏ qua alias, lời gọi can thiệp, luồng khác hoặc khả năng ngoại lệ hay không trước khi kết luận.

### 8.2. False negative khi strong update sai

Giả sử một field chứa trạng thái “đã xác thực”:

```java
static final class Account {
    boolean verified;
}

static boolean mayRemainUnverified(Account a, Account b, boolean chooseA) {
    a.verified = false;
    b.verified = false;

    Account selected = chooseA ? a : b;
    selected.verified = true;

    return !a.verified || !b.verified;
}
```

Nếu `a` và `b` là **hai đối tượng khác nhau**, sau phép ghi chỉ một đối tượng được đánh dấu `verified=true`; biểu thức trả về là `true`. Nếu `a==b`, cả hai tên cùng trỏ một object nên biểu thức trả về là `false`. Điều này minh họa rằng **điều kiện alias của đầu vào thay đổi kết quả**.

Một analyzer dùng strong update sai trên **cả** đối tượng ứng viên có thể kết luận `a.verified` và `b.verified` đều `true` ngay cả khi chúng khác nhau, từ đó bỏ sót trạng thái chưa xác thực. Đây là ví dụ về nguy cơ false negative do phép cập nhật không sound. Đối với code bảo mật thực tế, không được coi việc “đã kiểm tra một tham chiếu” là bằng chứng mọi object có thể liên quan đều đã được kiểm tra.

### 8.3. Taint tracking

Các bản tóm tắt liên phương thức có thể theo dõi dữ liệu **tainted** trong field của một object. Nếu một tham chiếu `selected` có thể trỏ tới nhiều object và `selected.payload` được thay bằng giá trị đã xử lý, việc xóa taint của **tất cả** object có thể trỏ tới là không an toàn: một object khác vẫn có thể chứa dữ liệu chưa xử lý.

Ngược lại, giữ taint trên object đã chắc chắn được thay bằng giá trị an toàn có thể gây cảnh báo thừa. Để phân loại chính xác, phải xem thao tác “xử lý dữ liệu” thực sự có an toàn cho sink cụ thể hay không; **gán field mới không tự động là sanitizer**.

### 8.4. Tài nguyên và trạng thái đối tượng

Một tool theo dõi `OPEN`/`CLOSED` của file, stream hoặc kết nối cũng gặp bài toán tương tự. Nếu `close()` được gọi qua một tham chiếu may-alias, không thể giả định mọi tài nguyên trong points-to set đều đã đóng. Summary của `close()` phải được áp dụng lên đối tượng đích khả thi, đồng thời xét các đường ném ngoại lệ và hành vi thư viện đã mô hình hóa.

## 9. Đồng thời và các giới hạn của phân tích heap

Các ví dụ đầu bài giả định **thực thi tuần tự** hoặc một trạng thái đơn luồng đã được kiểm soát. Trong chương trình đa luồng, một field có thể được sửa bởi luồng khác. Kết luận “ngay sau khi ghi chắc chắn đọc được 7” không còn hiển nhiên nếu có race hoặc hiệu ứng đồng bộ liên quan.

Một analyzer muốn phát hiện dữ liệu đua (*data race*) cần mô hình hóa thêm chia sẻ đối tượng, thứ tự happens-before, `synchronized`, `volatile`, các đối tượng atomic và ngữ nghĩa bộ nhớ Java (*Java Memory Model*). Không được giải quyết bài toán concurrency chỉ bằng việc nhìn kích thước points-to set.

Một số công cụ mô hình hóa thread theo cách bảo thủ, một số giới hạn phân tích vào code tuần tự, một số có rule riêng cho concurrency. Khi đọc cảnh báo, hãy xem **phạm vi và giả định của analyzer**, thay vì mặc định strong update từ một đường đơn luồng là kết luận về mọi lịch thực thi.

## 10. Cách điều tra một cảnh báo liên quan alias và update

Khi công cụ báo `Possible null dereference`, `Division by zero`, `Resource leak` hoặc `Untrusted data reaches sink` sau một phép ghi, có thể dùng quy trình sau:

1. **Khoanh vị trí read và write.** Xác định field/array element/resource state nào được ghi, chỗ nào được đọc và có lệnh nào xen giữa.
2. **Dựng points-to set tại phép ghi.** Receiver có thể trỏ tới mấy đối tượng? Có null không? Kết quả từ branch, polymorphism, library summary hay reflection?
3. **Phân biệt singleton và summary location.** Một phần tử points-to có thể đại diện nhiều concrete objects không? Allocation site có chạy nhiều lần hoặc bị gộp context không?
4. **Xác minh may-/must-alias.** Các biến nào chắc chắn trỏ cùng object, biến nào chỉ có khả năng, biến nào chắc chắn khác object?
5. **Kiểm tra phép chuyển heap.** Analyzer đã thực hiện strong hay weak update? Thông tin nào cũ đã bị loại, thông tin nào được giữ và phép join là gì?
6. **Lần theo CFG.** Ghi có hoàn thành bình thường ở mọi đường tới read không? Có nhánh bỏ qua phép gán, exception hoặc vòng lặp làm trạng thái thay đổi không?
7. **Kiểm tra interprocedural effects.** Lời gọi giữa write/read có thể sửa field không? Summary của helper đã mô hình hóa đúng heap, alias và ngoại lệ chưa?
8. **Xét Java semantics và concurrency.** Chỉ số mảng, null, overflow, thứ tự biểu thức và truy cập từ luồng khác có liên quan không?
9. **Dựng phản ví dụ thực.** Nếu tool cho một đường lỗi, tìm bộ đầu vào có thể đi qua tất cả điều kiện và tạo đúng alias graph đó. Nếu không dựng được, xem mất tương quan hoặc điểm trừu tượng hóa.
10. **Ra quyết định và lưu bằng chứng.** Sửa lỗi nếu đường khả thi; với false positive đã chứng minh, xem khả năng cải thiện mô hình, refactor cho rõ ownership, hoặc suppress có giải thích cụ thể.

### Checklist phân loại tại điểm ghi

| Câu hỏi | Có | Không / chưa chứng minh được |
| --- | --- | --- |
| Đã biết đúng một **ô cụ thể** là đích? | Có cơ sở mạnh để xét strong update | Weak update hoặc refine/tách đường |
| Vị trí trừu tượng đó đại diện **một** ô cụ thể? | Không gặp rào cản summary location | Không được strong-update toàn bộ summary cell |
| Ghi có hoàn thành trên đường đang xét? | Có thể loại giá trị cũ của ô đích | Phải giữ đường chưa ghi hoặc ngoại lệ |
| Alias khác tới cùng object có được cập nhật nhất quán? | Mô hình đọc lại có thể đúng | Có nguy cơ false positive/false negative |
| Có xử lý hết side effect/interleaving liên quan? | Kết luận phù hợp phạm vi mô hình | Giữ bất định và nêu giả định |

## 11. Bài tập thực hành bằng Java

Một số test JUnit 5 giúp kiểm tra *hành vi thực* của các ví dụ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class MemoryUpdateTest {
    @Test
    void strongUpdateThroughMustAliasChangesSameObject() {
        assertEquals(7, AliasIntroduction.example());
    }

    @Test
    void mayAliasWritesExactlyOneOfTwoObjects() {
        assertEquals(17, UpdateDemo.sumAfterWrite(true));
        assertEquals(7, UpdateDemo.sumAfterWrite(false));
    }

    @Test
    void arrayIndexChoiceChangesOneElement() {
        assertEquals(17, sumAfterArrayWrite(true));
        assertEquals(7, sumAfterArrayWrite(false));
    }

    private static int sumAfterArrayWrite(boolean first) {
        int[] values = {0, 10};
        int index = first ? 0 : 1;
        values[index] = 7;
        return values[0] + values[1];
    }
}
```

Các test mô tả hai giá trị đầu vào của từng phương thức minh họa. Chúng không trực tiếp kiểm chứng phép join hoặc points-to set **bên trong một analyzer**; để đánh giá kết quả tĩnh, cần xem trạng thái mà công cụ tính được và so sánh với tập kết quả thực. Nội dung bài chưa chạy build hoặc test tự động.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Khác biệt quan trọng nhất giữa strong update và weak update là gì?

**Đáp án:** Strong update loại thông tin cũ của **ô chắc chắn được ghi**; weak update giữ khả năng cũ và join với giá trị mới vì ô đang xét **có thể không phải đích** của phép ghi.

**Câu 2.** Với `Pt(selected)={ℓL,ℓR}`, `H(ℓL.value)={0}`, `H(ℓR.value)={10}` và lệnh `selected.value=7`, một phân tích tập hằng độc lập thu được gì?

**Đáp án:** `H'(ℓL.value)={0,7}` và `H'(ℓR.value)={7,10}`. Không thể mạnh tay thay cả hai thành `{7}`.

**Câu 3.** Trong `UpdateDemo.sumAfterWrite`, hai giá trị trả về thực tế là gì?

**Đáp án:** `17` khi `chooseLeft=true` và `7` khi `chooseLeft=false`. Không có trường hợp cả hai field đều thành 7.

**Câu 4.** Vì sao `Pt(p)` chỉ có một phần tử chưa đủ để strong update?

**Đáp án:** Một phần tử có thể là **summary location**, đại diện nhiều đối tượng cụ thể như các object được tạo ở cùng allocation site qua các lượt lặp. Ghi một object không đồng nghĩa ghi tất cả.

**Câu 5.** Nếu `q=p` nhưng `p` có thể trỏ `ℓL` hoặc `ℓR`, có thể strong-update đồng thời cả hai heap cells không?

**Đáp án:** Không. `q` và `p` must-alias nhau trong từng lần chạy, nhưng đích vẫn có hai khả năng ở mức phân tích đã gộp.

**Câu 6.** Với `values[index]=7` và `index∈{0,1}`, nếu hai phần tử ban đầu là `0` và `10` thì weak update các phần tử thành gì?

**Đáp án:** Phần tử 0 có khả năng `{0,7}`; phần tử 1 có khả năng `{10,7}`. Ở runtime, chỉ một phần tử được ghi trong mỗi lần chạy.

**Câu 7.** Tại sao summary của một helper trả `void` vẫn cần mô tả tác động lên heap?

**Đáp án:** Helper có thể sửa field của object caller vẫn giữ tham chiếu tới. Nếu bỏ side effect, analyzer có thể dùng giá trị field lỗi thời khi caller đọc sau lời gọi.

**Câu 8.** Weak update có thể gây false positive như thế nào?

**Đáp án:** Nó có thể giữ giá trị cũ ở một ô mà một đường thực đã chắc chắn ghi mới, khiến analyzer tiếp tục tin giá trị nguy hiểm còn có thể xuất hiện. Muốn kết luận cảnh báo sai cần chứng minh phép ghi, alias và đường đọc thực sự bảo đảm loại giá trị đó.

**Câu 9.** Strong update sai có thể nguy hiểm cho quy tắc bảo mật ra sao?

**Đáp án:** Nếu một trong nhiều object được “đánh dấu đã xác thực”, cập nhật mạnh sai trên tất cả object sẽ xóa khả năng object khác vẫn chưa xác thực, dẫn tới false negative.

## Ghi nhớ

- **Strong update** chỉ hợp lệ khi ô đích được xác định chắc chắn và phép ghi thực sự thay thế giá trị của **chính ô cụ thể** đang được mô hình hóa.
- **Weak update** giữ giá trị cũ và giá trị mới cho các ô **có thể bị ghi**, nhằm không loại nhầm trạng thái thật.
- **Points-to singleton chưa đủ** nếu node là summary object đại diện nhiều concrete objects; **must-alias giữa hai biến** cũng chưa có nghĩa biết duy nhất heap cell đích.
- **Độ nhạy đường đi, heap abstraction, field/index sensitivity và summary liên phương thức** quyết định thông tin còn giữ sau phép ghi.
- Khi xử lý cảnh báo Java trong IDE, build hoặc CI, hãy truy vết **đích ghi → points-to/alias → strong/weak transfer → điểm đọc → đường thực thi**, rồi phân loại false positive hoặc true positive bằng bằng chứng cụ thể.
