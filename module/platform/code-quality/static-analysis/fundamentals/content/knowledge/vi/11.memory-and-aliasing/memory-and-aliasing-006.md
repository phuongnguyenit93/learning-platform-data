# Gộp đối tượng theo vị trí cấp phát và thông tin bị mất

Trong Java, một câu lệnh `new Box(...)` có thể được thực thi hàng nghìn lần, tạo ra hàng nghìn **đối tượng runtime khác nhau**. Phân tích tĩnh không thể luôn tạo một bản ghi riêng cho mọi lần cấp phát khi chạy: chương trình có vòng lặp, đệ quy, dữ liệu đầu vào chưa biết và lời gọi qua thư viện. Một cách xấp xỉ thường dùng là **gộp các đối tượng được tạo ở cùng vị trí cấp phát** (*allocation-site abstraction*) thành **một đối tượng trừu tượng**.

Sự gộp này khiến bài toán phân tích bộ nhớ trở nên hữu hạn và thường đủ nhanh, nhưng phải trả giá: công cụ có thể **không còn phân biệt hai đối tượng thật**, đánh mất thông tin về trường, quan hệ alias và thứ tự cập nhật. Khi đọc một cảnh báo về giá trị của `a.value`, ta cần biết liệu `a` thực sự có thể trỏ đến cùng đối tượng với `b`, hay chỉ **có thể trỏ tới cùng đại diện trừu tượng** vì hai đối tượng được cấp phát từ cùng một dòng mã.

Bài học thuộc chương **Bộ nhớ và alias** trong module phân tích tĩnh mã nguồn và bytecode Java. Mục tiêu là hiểu **điều được bảo toàn và điều bị mất** ở phép gộp theo vị trí cấp phát, cách nó ảnh hưởng phân tích luồng dữ liệu, nullability, taint và cảnh báo false positive, cùng những phương pháp tăng độ chính xác khi cần.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **đối tượng cụ thể**, **vị trí cấp phát** và **đối tượng trừu tượng**.
2. Giải thích tại sao hai tham chiếu trỏ tới những đối tượng riêng biệt vẫn có thể có cùng tập **points-to** ở mức phân tích.
3. Tính tay một ví dụ Java trong đó gộp theo allocation site làm mất giá trị trường chính xác.
4. Phân biệt **may-alias** với **must-alias**, **strong update** với **weak update**.
5. Hiểu tác động của vòng lặp, factory, lời gọi liên phương thức, alias và độ nhạy theo ngữ cảnh.
6. Nhận biết cơ chế giảm mất thông tin như object/context sensitivity, recency abstraction, phân tích theo trường và tập đối tượng duy nhất.
7. Đọc cảnh báo Java trong IDE/build/CI với ý thức về giới hạn của mô hình heap.

## 2. Ba lớp khái niệm: đối tượng thực, site và đại diện trừu tượng

### 2.1. Đối tượng cụ thể trong một lần chạy

Xét lớp Java (các đoạn phương thức `static` sau đây được hiểu là đặt trong một lớp thích hợp):

```java
final class Box {
    int value;

    Box(int value) {
        this.value = value;
    }
}

static Box fresh(int n) {
    return new Box(n);  // Vị trí cấp phát S1.
}

static void demo() {
    Box left = fresh(1);
    Box right = fresh(2);

    System.out.println(left == right); // false
    System.out.println(left.value);    // 1
    System.out.println(right.value);   // 2
}
```

Mỗi lần chạy đến `new Box(n)`, JVM cấp phát một đối tượng mới (giả định lời gọi hoàn thành bình thường). Hai lời gọi `fresh(1)` và `fresh(2)` tạo hai đối tượng cụ thể khác nhau:

```text
Lần gọi fresh(1) -> đối tượng cụ thể o1: value = 1
Lần gọi fresh(2) -> đối tượng cụ thể o2: value = 2

left  -> o1
right -> o2
o1 != o2
```

Việc chúng có cùng kiểu `Box` và cùng được tạo trong thân `fresh` **không** khiến chúng trở thành cùng một đối tượng runtime. Java so sánh danh tính tham chiếu bằng `==` trong ví dụ; kết quả là `false`.

### 2.2. Vị trí cấp phát (*allocation site*) là vị trí trong mã

**Vị trí cấp phát** là vị trí câu lệnh/lệnh trung gian tạo đối tượng, thường xác định từ:

- Biểu thức `new` trong mã Java;
- Lệnh `new` tương ứng trong JVM bytecode;
- Một vị trí cấp phát mảng như `new int[n]` hoặc các lệnh tạo mảng tương ứng;
- Những vị trí được mô hình hóa riêng cho đối tượng tạo bên trong API thư viện hoặc qua lời gọi đặc biệt.

Trong ví dụ, cả `o1` và `o2` được tạo tại **S1**, tức cùng một biểu thức `new Box(n)`. Site không phải một địa chỉ heap cụ thể, không phải địa chỉ máy, và cũng không phải số dòng trong một stack trace. Khi dùng bytecode, nó thường được định danh theo **method + vị trí lệnh**, hoặc khóa tương đương của IR.

Đừng nhầm `left = fresh(1)` và `right = fresh(2)` là hai allocation site: đó là **hai call site** khác nhau, còn trong bản phân tích không phân biệt ngữ cảnh, cả hai đi tới cùng một câu lệnh `new` bên trong `fresh`.

### 2.3. Đối tượng trừu tượng đại diện cho nhiều đối tượng

Trong mô hình **allocation-site-based**, ta tạo một đại diện `H_S1` cho tập các đối tượng có thể được cấp phát từ site `S1`:

```text
Đối tượng cụ thể:               Heap trừu tượng:

o1  (site S1) ----\
                  +----------> H_S1
o2  (site S1) ----/
o3  (site S1) ----/
...               /
```

`H_S1` là **summary object**, không phải đối tượng Java có thật. Nó là một phần tử trong bộ nhớ trừu tượng của analyzer. Số lần cấp phát ở runtime có thể rất lớn, nhưng một site chỉ cần một đại diện nếu dùng mức trừu tượng này.

Đây là **xấp xỉ nhiều-đến-một**: những khác biệt giữa `o1` và `o2` không còn được lưu đầy đủ trong `H_S1`.

## 3. Tập points-to và ý nghĩa đúng của may-alias

Một phân tích points-to xây ánh xạ:

\[
PT(v) = \{\text{các đối tượng trừu tượng mà }v\text{ có thể trỏ tới}\}.
\]

Ở ví dụ `fresh`, một phân tích không nhạy ngữ cảnh có thể suy ra:

```text
PT(left)  = {H_S1}
PT(right) = {H_S1}
```

Từ đó **không được kết luận** `left == right` khi chạy. Trong chương trình thật, cả hai đều nhận đối tượng vừa tạo từ hai lần gọi khác nhau nên `left != right`.

Hai tập points-to giao nhau thường chỉ tạo **khả năng alias theo mô hình trừu tượng** (*may-alias*); đó **không phải bằng chứng must-alias**.

| Điều quan sát | Kết luận hợp lệ (trong mô hình sound phù hợp) | Điều không thể kết luận |
| --- | --- | --- |
| `PT(a) ∩ PT(b) = ∅` | Có thể chứng minh không alias trong phạm vi đối tượng mà mô hình bao phủ. | Không nói gì về những đối tượng do mô hình thiếu hoặc đã giả định sai. |
| `PT(a) ∩ PT(b) ≠ ∅` | **Có thể alias** theo xấp xỉ. | Không chứng minh `a == b` ở runtime. |
| `PT(a) = PT(b) = {H_S1}` | Cả hai có thể trỏ tới những đối tượng được site `S1` đại diện. | Không chứng minh chúng trỏ tới **cùng một instance**. |
| Có bằng chứng `a == b` trên đường đang xét | Must-alias trên đường đó, nếu hai tham chiếu không thay đổi trước điểm dùng. | Không suy ra quan hệ vẫn còn sau mọi phép gán lại/lời gọi. |

Hai đối tượng ở **hai site khác nhau** không tự nhiên bị gộp trong mô hình cơ bản:

```java
Box a = new Box(10); // S2
Box b = new Box(20); // S3
```

Ở đây, `PT(a) = {H_S2}` và `PT(b) = {H_S3}`. Nếu `H_S2` và `H_S3` thực sự đại diện cho các vùng cấp phát riêng và không có phép gán tạo alias, ta có thể phân biệt chúng. **Cùng lớp `Box` chưa đủ để gộp** trong allocation-site abstraction; gộp theo **kiểu** là một dạng trừu tượng thô hơn.

## 4. Ví dụ xuyên suốt: gộp theo site làm mất thông tin trường

Chúng ta mở rộng `fresh`:

```java
static Box fresh(int n) {
    return new Box(n);         // S1
}

static int example() {
    Box left = fresh(1);
    Box right = fresh(2);

    left.value = 10;
    right.value = 20;

    return left.value;
}
```

### 4.1. Điều xảy ra trong thực thi cụ thể

Các phép gán và giá trị:

| Thời điểm | `left` | `right` | `o1.value` | `o2.value` |
| --- | --- | --- | --- | --- |
| Sau hai lời gọi `fresh` | `o1` | `o2` | `1` | `2` |
| Sau `left.value = 10` | `o1` | `o2` | `10` | `2` |
| Sau `right.value = 20` | `o1` | `o2` | `10` | `20` |
| Khi `return left.value` | `o1` | `o2` | **`10`** | `20` |

Nếu không có can thiệp đồng thời, hàm luôn trả `10`. Nguyên nhân là hai lần chạy đến `new Box(n)` tạo hai đối tượng khác nhau.

### 4.2. Điều analyzer giữ lại khi cùng một `H_S1` đại diện cả hai

Một phân tích field-sensitive nhưng chỉ dùng allocation-site abstraction có thể lưu:

```text
PT(left)  = {H_S1}
PT(right) = {H_S1}

Heap trừu tượng:
    H_S1.value -> tập giá trị có thể được thấy ở những instance từ S1
```

Giả sử miền giá trị là **tập hữu hạn** và việc ghi trường của summary object dùng **weak update**. Khi đó phép đọc `left.value` có thể nhận một xấp xỉ chứa các giá trị `10` và `20`; nếu còn giữ giá trị từ khởi tạo, xấp xỉ có thể chứa cả `1`, `2`. Tập nào còn lại chính xác phụ thuộc thuật toán, độ nhạy luồng và các phép loại trừ khác; **điểm chung** là mô hình site-only không còn đủ thông tin để kết luận riêng `left.value == 10`.

```mermaid
flowchart TD
    A["fresh(1) -> o1, fresh(2) -> o2"] --> B["Cả hai được cấp phát tại S1"]
    B --> C["PT(left) = PT(right) = {H_S1}"]
    C --> D["Ghi left.value = 10"]
    D --> E["Ghi right.value = 20"]
    E --> F["H_S1.value giữ nhiều khả năng"]
    F --> G["Đọc left.value có thể kém chính xác"]
```

Đây là hiện tượng **conflation**: công cụ nhập chung những đối tượng cụ thể vốn khác nhau nên thông tin của instance này có thể “tràn” sang instance kia trong kết quả phân tích.

### 4.3. Ví dụ cảnh báo dư

```java
static boolean check() {
    Box first = fresh(10);
    Box second = fresh(-5);
    return first.value < 0;
}
```

Ở runtime, kết quả luôn `false`: `first` nhận đối tượng có `value = 10`, còn đối tượng âm nằm ở `second`. Tuy nhiên, nếu một analyzer chỉ biết `PT(first) = PT(second) = {H_S1}` và hợp giá trị trường, nó có thể giữ khả năng `first.value < 0`.

Nếu luật báo “đường xử lý giá trị âm có thể tới được” chỉ dựa vào khả năng giả này, đó có thể là **false positive do gộp heap**. Không nên kết luận code thực sự lỗi chỉ từ sự trùng nhau của allocation-site.

## 5. Strong update và weak update: cơ chế của việc mất thông tin

Khi cập nhật bộ nhớ trừu tượng, có hai kiểu chuyển trạng thái quan trọng:

- **Strong update:** thay hoàn toàn thông tin cũ của **một vị trí chắc chắn được ghi**.
- **Weak update:** giữ lại thông tin cũ và thêm hiệu ứng mới, vì phép ghi có thể chỉ tác động đến **một số** vị trí cụ thể mà đại diện trừu tượng bao phủ.

### 5.1. Trường hợp có thể strong update

```java
Box box = new Box(1); // site S4, trong ví dụ cục bộ
box.value = 7;
int result = box.value;
```

Nếu phân tích chứng minh `box` trỏ đến **một đối tượng cụ thể duy nhất** ở thời điểm ghi, không có alias/hiệu ứng khác gây nhiễu và đối tượng không bị gộp với instance khác, có thể:

```text
H_S4.value trước ghi = {1}
H_S4.value sau strong update = {7}
```

Nhờ đó suy ra `result == 7`. Nhưng **không phải cứ points-to là singleton tập `{H_S4}` thì strong update luôn hợp lệ**. Một site trong vòng lặp hoặc factory có thể đại diện nhiều instance dù tập points-to chỉ có một phần tử trừu tượng.

### 5.2. Trường hợp phải weak update

Giả sử `H_S1` đại diện đồng thời `o1` và `o2`. Phép ghi `left.value = 10` chỉ thực sự thay trường của `o1`, **không thay `o2.value`**. Nếu engine thay toàn bộ `H_S1.value` bằng `{10}`, nó có thể loại mất giá trị thật của `o2`.

Một chuyển trạng thái bảo thủ đơn giản là:

\[
\operatorname{FieldAfter}(H_{S1}, value)
\supseteq
\operatorname{FieldBefore}(H_{S1}, value)\ \cup\ \{10\}.
\]

Ở đây `⊇` nhấn mạnh kết quả phải giữ đủ khả năng; cách biểu diễn chính xác của weak update phụ thuộc miền trừu tượng. Với miền tập giá trị giản lược:

```text
Trước: H_S1.value = {1, 2}
Ghi left.value = 10
Sau:   H_S1.value = {1, 2, 10}
```

Sau đó ghi `right.value = 20`:

```text
H_S1.value = {1, 2, 10, 20}
```

Tập này **thừa** so với heap thật tại cuối ví dụ (khi đó chỉ còn `10` và `20`), nhưng vẫn bao phủ các khả năng cần thiết. Một analyzer tinh hơn có thể loại được `1` và `2` theo lập luận riêng; điều quan trọng là việc gộp không cho phép tự động thay tất cả instance bằng một giá trị vừa ghi.

### 5.3. Bảng quyết định cập nhật

| Trường hợp | Dạng update thường hợp lý | Lý do |
| --- | --- | --- |
| Biến cục bộ primitive `x = 3` | Strong update biến `x` | Một vị trí biến cục bộ được gán rõ ràng. |
| Trường của đối tượng duy nhất đã chứng minh | Có thể strong update | Biết chính xác vùng nhớ nhận phép ghi. |
| `PT(p) = {H}` nhưng `H` tóm tắt nhiều instance | Thường weak update trường của `H` | Không được giả định mọi instance đã được ghi. |
| `PT(p) = {H1, H2}` | Thường weak update cả các vùng có thể nhận | Không biết phép ghi tác động vùng nào. |
| Tham chiếu có thể `null` | Cần thêm đường ngoại lệ/NPE | Không thể coi phép ghi luôn thành công. |
| Ghi qua lời gọi thư viện chưa biết | Cần hiệu ứng bảo thủ hoặc summary | Không biết chính xác vị trí heap được thay đổi. |

**May-alias khác must-alias:** may-alias thường buộc analyzer giữ nhiều khả năng; một chứng minh **must-alias** cùng vùng duy nhất và các điều kiện singleton cần thiết có thể cho phép phép ghi mạnh hơn.

## 6. Vòng lặp: một site tạo nhiều instance

```java
import java.util.ArrayList;
import java.util.List;

static List<Box> makeBoxes(int count) {
    List<Box> list = new ArrayList<>();
    for (int i = 0; i < count; i++) {
        list.add(new Box(i));   // S5: một site, nhiều lần thực thi
    }
    return list;
}
```

Nếu `count == 3` thì `new Box(i)` ở `S5` chạy ba lần, tạo ba đối tượng `o0`, `o1` và `o2` có `value` lần lượt `0`, `1`, `2`. Trong phân tích theo site, cả ba có thể được gộp vào `H_S5`.

```text
Runtime, count = 3:
    list[0] -> o0(value=0)
    list[1] -> o1(value=1)
    list[2] -> o2(value=2)

Heap trừu tượng theo site:
    H_S5.value -> {0, 1, 2} hoặc một khoảng bao phủ chúng
    các phần tử list có thể trỏ -> H_S5
```

Nếu chỉ có thông tin `H_S5.value ∈ [0,2]`, analyzer có thể không chứng minh được `list.get(0).value == 0`, dù điều đó đúng trong ví dụ trên khi không có cập nhật sau đó. Để chứng minh, cần thông tin thêm về **thứ tự cấp phát, chỉ số phần tử** hoặc quan hệ giữa phần tử và vòng lặp.

### 6.1. Gộp để thuật toán kết thúc

Lợi ích rõ ràng của cách tiếp cận này: với vòng lặp có số lần chạy chưa biết, bộ phân tích vẫn dùng số lượng đại diện trừu tượng hữu hạn theo số site trong chương trình. Thay vì tạo `o0, o1, o2, ...` vô hạn trong mô hình, công cụ chỉ cập nhật `H_S5`.

Số phần tử trong heap trừu tượng vì vậy không tỷ lệ trực tiếp với số lần chạy của vòng lặp. **Đổi lại**, mọi thuộc tính khác nhau theo từng instance có thể bị hợp lại.

### 6.2. Đừng nhầm điểm cấp phát với điểm sử dụng

Trong ví dụ `makeBoxes`, một site trong loop tạo nhiều instance. Ở chiều ngược lại, một instance có thể được dùng qua nhiều tham chiếu:

```java
Box a = new Box(4);
Box b = a;            // Hai biến trỏ cùng một instance.
b.value = 9;
System.out.println(a.value); // 9
```

Đây là **alias thật**, không phải do gộp. Nếu phân tích cố tách `a` và `b` thành hai đối tượng chỉ vì là hai tên biến, nó sẽ **không sound**. Phân tích bộ nhớ cần vừa biết khi nào **hai đường truy cập có thể cùng vùng**, vừa tránh hợp nhầm những instance khác nhau.

## 7. Cấp phát qua factory và liên phương thức

Lời gọi factory là tình huống điển hình khiến hai đối tượng **khác nhau trong runtime** nhưng được phân tích là cùng site.

```java
static Box createForUser(int value) {
    return new Box(value);   // S6
}

static void caller() {
    Box userA = createForUser(3);
    Box userB = createForUser(8);
    // Hai lời gọi ở caller khác nhau nhưng đi qua cùng S6.
}
```

Một phân tích không phân biệt caller có thể sinh:

```text
Summary(createForUser):
    return -> H_S6
    H_S6.value phụ thuộc tham số value

Caller:
    PT(userA) = {H_S6}
    PT(userB) = {H_S6}
```

Summary giúp tái sử dụng công sức phân tích liên phương thức nhưng không lưu nguyên vẹn tính chất **mỗi lần gọi tạo instance mới** nếu không có mô hình bổ sung cho freshness, ngữ cảnh hoặc danh tính đối tượng.

### 7.1. Tác động khi áp dụng summary

Giả sử một summary của `createForUser` nói “trả về đối tượng `H_S6`, trường `value` nhận đối số”. Khi áp dụng hai lần với `3` và `8`, nếu `H_S6` là summary object nhiều instance, cập nhật trường phải bảo thủ. Kết quả có thể chứa cả `3` và `8`.

Một summary mạnh hơn có thể diễn đạt:

```text
returns fresh object
returned.value = input value
returned object does not alias previously reachable heap
```

Nếu engine hỗ trợ **freshness** và tách instance tại điểm gọi, nó có thể giữ tính phân biệt cần thiết. Nhưng phải xác minh factory thật sự cấp phát mới; một phương thức tên `create` vẫn có thể trả cache hoặc singleton.

### 7.2. Có thể mất thông tin bảo mật

Ví dụ với trường chứa dữ liệu:

```java
final class Message {
    String body;

    Message(String body) {
        this.body = body;
    }
}

static Message wrap(String body) {
    return new Message(body); // S7
}

static void process(String external) {
    Message safe = wrap("constant");
    Message untrusted = wrap(external);

    consumeForReview(safe.body);
    // untrusted.body không được truyền cho consumeForReview ở đây.
}
```

Giả sử `external` là dữ liệu không tin cậy, còn `consumeForReview` là một **sink được rule bảo mật đang theo dõi**. Ở runtime, `safe.body` là chuỗi hằng `"constant"`, độc lập với `untrusted.body`.

Nếu analyzer gộp cả hai `Message` thành `H_S7`, rồi gắn nhãn `TAINTED` cho `H_S7.body` do lời gọi thứ hai, nó có thể báo `consumeForReview(safe.body)` nhận dữ liệu không tin cậy. Đó có thể là **false positive do heap conflation**.

Nhưng không thể sửa bằng cách xóa nhãn taint của `H_S7.body` một cách tùy ý: như vậy công cụ có thể bỏ sót **trường hợp thực sự đọc đối tượng untrusted ở vị trí khác**. Giải pháp là tăng độ chính xác phân biệt instance hoặc chứng minh quan hệ độc lập với luồng taint.

## 8. Những cách giảm thông tin bị mất

Không có một kỹ thuật duy nhất đủ cho mọi mã Java. Các chiều độ chính xác dưới đây có thể kết hợp, với chi phí khác nhau.

### 8.1. Context sensitivity và object sensitivity

Phân tích **context-insensitive** thường gộp trạng thái của một phương thức trên các lần gọi từ những caller khác nhau. Phân tích **context-sensitive** có thể phân biệt:

```text
(call site A, allocation S6) -> H_A_S6
(call site B, allocation S6) -> H_B_S6
```

Khi hai lời gọi `createForUser` đến từ hai điểm gọi khác nhau, mô hình theo ngữ cảnh có thể tách hai đại diện. Tuy nhiên, cùng một call site vẫn có thể chạy nhiều lần trong vòng lặp; chỉ thêm call context **không tự tách được mọi instance**.

Với mã hướng đối tượng, **object-sensitive analysis** dùng ngữ cảnh từ receiver/chuỗi cấp phát của receiver để phân biệt những lần gọi có cùng mã nhưng trên các đối tượng nhận khác nhau. Nó có thể tăng độ chính xác của call graph và heap nhưng không loại bỏ hoàn toàn việc gộp.

### 8.2. Recency abstraction: đối tượng mới nhất và các đối tượng cũ

Một cách tiếp cận là chia một site thành:

- **Recent object:** đại diện cho đối tượng **mới nhất** từ site đó trong điều kiện mô hình cho phép.
- **Summary object:** đại diện cho **những đối tượng được cấp phát trước đó**.

```text
S8:
    R_S8 -> instance mới nhất
    O_S8 -> các instance cũ

new tại S8:
    chuyển đối tượng recent trước đó vào tập old/summary
    recent mới đại diện lần cấp phát vừa xảy ra
```

Nếu có bằng chứng `R_S8` chỉ đại diện đúng một instance và các tham chiếu tới recent được cập nhật nhất quán, phân tích có thể **strong update** trường của recent. Những object cũ trong summary vẫn thường cần weak update.

Recency hữu ích cho vòng lặp tạo–khởi tạo–sử dụng đối tượng mới, nhưng khó hơn khi recent **escape**, có nhiều nhánh, alias, lời gọi đệ quy hoặc đồng thời. Không được mạnh tay coi mọi recent là singleton khi những giả định đó không được bảo đảm.

### 8.3. Field sensitivity

Một phân tích **field-sensitive** giữ thông tin riêng cho từng trường:

```text
H_S9.id      -> ...
H_S9.status  -> ...
H_S9.token   -> ...
```

Phân tích **field-insensitive** có thể hợp thông tin nhiều trường cùng đối tượng, gây mất chính xác thậm chí lớn hơn. Tuy nhiên, **field sensitivity không tách được hai instance ở cùng site**: `H_S9.status` vẫn có thể gộp trạng thái `status` của nhiều object khác nhau.

Các chiến lược tương tự xuất hiện với **array sensitivity/index sensitivity**: tách phần tử mảng theo chỉ số hoặc hợp mọi phần tử vào một vùng. Các chiến lược này độc lập một phần với allocation-site abstraction.

### 8.4. Flow sensitivity

Phân tích **flow-sensitive** tôn trọng thứ tự câu lệnh và có trạng thái trước/sau mỗi điểm CFG. Nó biết cập nhật xảy ra **lúc nào**. Phân tích **flow-insensitive** thường hợp hiệu ứng trên toàn phương thức hoặc phạm vi phân tích, nên có thể mất thông tin về thứ tự gán.

Nhưng flow sensitivity đơn thuần **không đủ** để tách `o1` và `o2` nếu cả hai đã được gộp trong `H_S1`. Có thể có phân tích rất nhạy luồng nhưng vẫn phải weak update tại summary object.

### 8.5. Escape và thông tin uniqueness

Nếu phân tích chứng minh một đối tượng **chưa escape**, không có alias từ ngoài và được cấp phát đúng một lần trên đường đang xét, có thể dùng thông tin **unique/singleton** để cập nhật chính xác hơn. Ngược lại, object được lưu vào trường static, collection chia sẻ, trả về caller hoặc truyền cho một lời gọi chưa biết có thể escape, làm khó việc theo dõi danh tính.

| Kỹ thuật | Điểm phân biệt được thêm | Giới hạn thường gặp |
| --- | --- | --- |
| Allocation-site cơ bản | Các site `new` khác nhau | Gộp các lần chạy cùng site |
| Context-sensitive | Một số lần gọi khác nhau | Nhiều lần gọi trong cùng ngữ cảnh vẫn gộp |
| Object-sensitive | Ngữ cảnh theo receiver | Phụ thuộc độ chính xác của receiver/heap |
| Recency | Instance mới nhất với tập cũ | Escape, nhánh và đồng thời phức tạp |
| Field-sensitive | Các trường khác nhau | Không tự tách instance |
| Flow-sensitive | Thứ tự tác động | Không giải quyết hoàn toàn việc gộp site |
| Uniqueness/escape analysis | Những đối tượng duy nhất hoặc chưa thoát | Cần bằng chứng alias và lifetime đủ mạnh |

Tăng độ chính xác đồng nghĩa tăng số đại diện, số quan hệ cần theo dõi, chi phí lưu trữ và đôi khi chi phí lặp đến điểm cố định. Vì thế các analyzer thường chọn **mức độ vừa đủ cho loại cảnh báo cần phát hiện**.

## 9. Hai kiểu mất thông tin cần phân biệt

“Thông tin bị mất” không chỉ là giá trị trường bị hợp lại. Có ít nhất hai nhóm quan trọng:

### 9.1. Mất danh tính và tính phân biệt

```java
Box a = fresh(1);
Box b = fresh(2);
```

Mô hình site-only không giữ được bằng chứng “hai lời gọi `fresh` tạo **hai instance khác nhau**”, mặc dù đó là thuộc tính của mã cụ thể. Mất danh tính dẫn tới may-alias giả, từ đó ảnh hưởng cập nhật trường và kết luận về thao tác trên đối tượng.

### 9.2. Mất giá trị và quan hệ giữa thuộc tính

```java
Box a = fresh(1);
Box b = fresh(2);
int difference = b.value - a.value;
```

Runtime có `difference == 1`. Nếu cả hai phép đọc cùng tham khảo `H_S1.value ∈ {1,2}` và analyzer không giữ quan hệ giữa instance và từng tham số khởi tạo, nó có thể suy ra `difference` nằm trong một tập rộng hơn như `{-1,0,1}` (trong mô hình tổ hợp mọi khả năng).

Đây là **mất tương quan** giữa hai đường cấp phát và hai phép đọc, dù mỗi giá trị riêng lẻ đều được giữ trong một tập hợp đúng. Thêm một miền số học quan hệ mạnh hơn chưa chắc giải quyết được nếu **danh tính object đã bị gộp trước đó**.

### 9.3. False positive và false negative

Nếu analyzer gộp một cách **bảo thủ**, nó thường giữ thêm những khả năng không thực tế, dẫn đến false positive. **Không nên nói cứ gộp theo site là chắc chắn bỏ sót lỗi**: một over-approximation sound vẫn bao phủ đường thực trong mô hình của nó.

False negative có thể xuất hiện nếu **cách xử lý vùng đã gộp không sound**, chẳng hạn dùng strong update sai để loại các giá trị của instance khác, hoặc bỏ qua một đích gọi/hiệu ứng heap thực. Một lời khẳng định rằng `H_S1.value == 20` sau khi chỉ một instance được ghi là quá mạnh nếu các instance khác vẫn còn mang giá trị cũ.

## 10. Cách đọc cảnh báo bộ nhớ và alias trong Java

Giả sử một công cụ báo rằng `first.value` có thể âm, mặc dù người viết mã thấy `first` được khởi tạo với giá trị dương. Trước khi suppress, hãy điều tra:

1. **Vị trí cấp phát:** `first` và các đối tượng khác có xuất phát từ cùng câu `new` trong factory/loop không?
2. **Points-to:** tập đại diện của `first` gồm những allocation site nào? Có đại diện chung với tham chiếu khác không?
3. **Alias thật hay giả:** có đường nào `first == second` thật sự, hay chỉ do site abstraction không phân biệt lần gọi?
4. **Trường bị thay đổi:** có lời ghi hoặc lời gọi nào thay đổi `value` qua tham chiếu khác không?
5. **Kiểu update:** công cụ phải weak update vì summary object hay có đủ bằng chứng strong update?
6. **Mô hình lời gọi:** factory có được mô hình là luôn tạo đối tượng mới không? Có cache hoặc singleton thực tế không?
7. **Điều kiện đường đi:** có nhánh khiến đối tượng escape, chia sẻ, thay đổi từ thread khác hoặc giá trị bị gán lại không?
8. **Bằng chứng thực thi:** có đầu vào và chuỗi thao tác hợp lệ tái hiện vấn đề không? Nếu không, lập luận bất biến nào chứng minh cảnh báo dư?

### 10.1. Phân biệt giới hạn mô hình với lỗi thật

| Quan sát | Khả năng | Hướng kiểm tra |
| --- | --- | --- |
| Hai lời gọi factory ở hai call site, mỗi lần tạo `new` | Có thể bị gộp site-only | Kiểm tra freshness và context sensitivity |
| Hai biến gán `b = a` | Alias thật | Kiểm tra mọi phép ghi qua cả hai tên |
| Factory đôi khi trả object cache | Có thể alias thật dù caller khác nhau | Đọc hợp đồng/triển khai, không tự giả định fresh |
| Ghi field sau lời gọi thư viện chưa mô hình hóa | Hiệu ứng heap chưa biết | Kiểm tra library summary và escape |
| Cảnh báo dữ liệu taint từ instance khác cùng site | Có thể false positive do heap conflation | Kiểm tra object identity, nguồn và sink |
| Cảnh báo biến mất khi dùng strong update sai | Có thể false negative | Xác minh singleton/must-alias trước khi tin kết quả |

### 10.2. Code review có thể làm gì?

Nhiều khi không cần thay đổi mã đúng chỉ để làm analyzer yên lặng. Có thể:

- Cung cấp hợp đồng đáng tin cho factory, ví dụ **trả đối tượng mới** nếu API thật sự bảo đảm điều đó.
- Tránh che giấu tính độc lập quan trọng của đối tượng qua helper không có summary thích hợp.
- Chọn checker có phân tích points-to/context/heap phù hợp với loại lỗi cần tìm.
- Khi đã chứng minh false positive, ghi rõ lý do suppress ở phạm vi hẹp, không vô hiệu toàn bộ rule.
- Chạy thử nghiệm tái hiện và kiểm tra đường dữ liệu; **không có cảnh báo không phải bằng chứng chương trình an toàn**.

## 11. Khi phân tích từ bytecode và đưa công cụ vào build/IDE/CI

Ở mức bytecode JVM, phân tích thường bắt đầu từ những lệnh cấp phát như `new`, `newarray`, `anewarray` hoặc `multianewarray`, kết hợp local slots, operand stack và lời gọi constructor. Một câu lệnh nguồn có thể tạo nhiều thao tác IR; vì vậy định danh allocation site thường gắn với một lệnh hoặc nút IR cụ thể.

Không phải mọi đối tượng runtime đều được thấy bằng một lệnh `new` ngay trong phương thức nguồn đang xét: thư viện, reflection, đối tượng được cung cấp từ môi trường, chuỗi, boxing, callback hoặc native code có thể cần **vùng heap trừu tượng và summary đặc biệt**. Nếu mô hình bỏ qua những nguồn đó, kết luận points-to có thể thiếu.

| Nơi sử dụng | Cách chọn mức độ phân tích | Điều cần chú ý |
| --- | --- | --- |
| **IDE** | Ưu tiên phản hồi nhanh; dùng points-to/heap cục bộ hoặc summary đã có | Cảnh báo có thể thô khi factory/alias trải qua nhiều phương thức |
| **Build** | Có thể phân tích bytecode hoặc source cùng classpath đầy đủ | Kiểm tra plugin/tác vụ đã được cấu hình; đủ dependency giúp phân giải lời gọi |
| **CI** | Dành ngân sách cao hơn cho rule quan trọng, vấn đề mới và nguồn–sink liên phương thức | Xem mức bao phủ, giả định mô hình, timeout và false positive |
| **Quét chuyên sâu** | Tăng context sensitivity, phân tích heap và gọi động khi cần | Chi phí bộ nhớ, thời gian và số trạng thái tăng |

Lệnh `mvn verify` hay `gradlew check` **không tự chạy mọi công cụ points-to hoặc alias analysis**; chỉ những plugin/task đã nối vào quy trình mới được chạy. Và ngay cả một analyzer có heap model cũng không nhất thiết dùng đúng allocation-site abstraction: có công cụ dùng loại hình trừu tượng khác hoặc kết hợp nhiều kỹ thuật.

## 12. Bài tập thực hành có đáp án

### Bài 1. Hai lần gọi factory

```java
static Box fresh(int n) {
    return new Box(n); // S1
}

Box first = fresh(4);
Box second = fresh(9);
```

**Câu hỏi:** Runtime có thể xảy ra `first == second` không? Một phân tích points-to không nhạy ngữ cảnh theo site có thể cho những tập gì?

**Đáp án:** Với body `fresh` như trên và lời gọi hoàn thành bình thường, hai lần gọi luôn cấp phát đối tượng mới nên `first != second`. Phân tích có thể cho `PT(first) = PT(second) = {H_S1}`. Sự trùng nhau của đại diện không chứng minh hai tham chiếu alias trong runtime.

### Bài 2. Hai site khác nhau

```java
Box a = new Box(1); // S2
Box b = new Box(2); // S3
```

**Câu hỏi:** Có bắt buộc phải gộp `a` và `b` vì cùng kiểu `Box` không?

**Đáp án:** Không. Trong phân tích theo allocation site, `PT(a) = {H_S2}` và `PT(b) = {H_S3}` có thể khác nhau; cùng kiểu không đủ để gộp. Một phân tích chỉ dựa trên kiểu sẽ thô hơn trong trường hợp này.

### Bài 3. Weak update trên summary object

Giả sử `H_S4.value = {2, 5}`, đại diện cho nhiều object. Phép ghi `p.value = 8` xảy ra khi `PT(p) = {H_S4}`, nhưng chưa chứng minh `H_S4` chỉ chứa một instance.

**Câu hỏi:** Có thể thay cả tập bằng `{8}` không? Một weak update đơn giản tạo kết quả gì?

**Đáp án:** Không thể tự động strong update, vì những object khác trong `H_S4` có thể vẫn mang `2` hoặc `5`. Một weak update dạng tập đơn giản cho `{2, 5, 8}`; analyzer có thể tinh chỉnh nếu có thêm bằng chứng.

### Bài 4. Vòng lặp cấp phát

```java
List<Box> list = new ArrayList<>();
for (int i = 0; i < 3; i++) {
    list.add(new Box(i));  // S5
}
```

**Câu hỏi:** Có bao nhiêu instance cụ thể được tạo ở `S5`? Có bao nhiêu đại diện khi chỉ trừu tượng theo site?

**Đáp án:** Ba instance cụ thể, nhưng một đại diện `H_S5` trong mô hình site-only. Thông tin riêng của từng instance có thể bị hợp lại, khiến việc suy ra chính xác `list.get(0).value` khó hơn.

### Bài 5. Alias thật hay alias giả?

```java
Box a = new Box(1);
Box b = a;
b.value = 7;
```

**Câu hỏi:** Giá trị `a.value` sau phép gán là gì? Đây có phải false positive do gộp không?

**Đáp án:** `a.value == 7` vì `b` là alias thật của `a`. Không phải hiện tượng gộp sai. Một bộ phân tích bỏ qua phép ghi qua `b` sẽ bỏ sót tác động thật.

### Bài 6. Taint từ đối tượng khác

```java
Message safe = wrap("ok");
Message unsafe = wrap(userInput);
consumeForReview(safe.body);
```

Giả sử `wrap` luôn `return new Message(...)` tại cùng một site và `userInput` là dữ liệu không tin cậy.

**Câu hỏi:** Vì sao analyzer có thể báo dư `safe.body` bị taint? Cần thông tin gì để loại cảnh báo?

**Đáp án:** Hai instance được gộp trong `H_wrap` nên taint của `unsafe.body` có thể lan sang thông tin chung về `safe.body`. Cần phân biệt instance theo lời gọi hoặc chứng minh freshness và rằng `safe` không alias `unsafe`, đồng thời bảo đảm các đường dữ liệu thật vẫn được theo dõi.

### Bài 7. Strong update có an toàn?

Một phân tích chỉ biết `PT(p) = {H}`, và `H` đại diện nhiều đối tượng được tạo từ cùng site trong vòng lặp.

**Câu hỏi:** Có thể strong update `H.field` vì tập points-to chỉ có một phần tử không?

**Đáp án:** Không. Singleton của **tập points-to trừu tượng** không chứng minh chỉ có **một đối tượng cụ thể**. Strong update cần thêm bằng chứng vùng ghi là duy nhất/must-target và không tóm tắt các instance khác.

### Bài 8. Chọn kỹ thuật nâng độ chính xác

Một factory cấp phát tại cùng `new`, được gọi từ hai nơi khác nhau, và cảnh báo dư xảy ra vì thông tin của hai kết quả bị gộp.

**Câu hỏi:** Kỹ thuật nào có thể giúp? Nếu factory được gọi nhiều lần trong **cùng một vòng lặp**, câu trả lời có thay đổi không?

**Đáp án:** Phân tích **context-sensitive theo call site** có thể tách hai trường hợp ở hai call site khác nhau. Khi cùng call site chạy lặp lại, cách đó chưa đủ; có thể cần recency abstraction, uniqueness/escape reasoning hoặc phân tích theo chỉ số/đường đi nếu chi phí cho phép.

## 13. Tổng kết

1. **Allocation site là vị trí trong mã, không phải instance runtime.** Một site có thể tạo nhiều đối tượng khác nhau qua vòng lặp, đệ quy hoặc nhiều lần gọi factory.
2. **Gộp theo site** dùng một đại diện trừu tượng cho nhiều instance, giúp bộ phân tích có mô hình heap hữu hạn và có khả năng mở rộng.
3. **Points-to chung không chứng minh must-alias.** Hai tham chiếu có thể khác nhau thật dù cùng trỏ tới `H_S1` trong mô hình.
4. **Giá trị trường và quan hệ giữa các object có thể bị mất.** Việc nhập thông tin từ các instance có thể tạo false positive, đặc biệt trong nullability và taint analysis.
5. **Weak update** thường cần thiết khi ghi vào summary object; **strong update** chỉ hợp lệ khi có đủ chứng cứ về vùng đích duy nhất và ngữ nghĩa phép ghi.
6. **Context sensitivity, recency, field/flow sensitivity và uniqueness** có thể cải thiện những loại thông tin khác nhau, nhưng tăng chi phí và không kỹ thuật nào tự giải quyết mọi trường hợp.
7. **Java thực tế** có heap, alias, mảng, thư viện, bytecode, đồng thời và lời gọi động; tính đúng của phân tích phụ thuộc mô hình bao phủ những hành vi liên quan.

**Kết luận:** Gộp đối tượng theo vị trí cấp phát là một đánh đổi trung tâm của phân tích bộ nhớ: **đơn giản hóa vô số instance runtime thành số hữu hạn đại diện**, đổi lại mất danh tính, giá trị trường và tương quan giữa những đối tượng riêng biệt. Hiểu chỗ mất thông tin giúp đọc cảnh báo static analysis Java thận trọng hơn, chọn hướng tăng độ chính xác khi có false positive và tránh những phép cập nhật trừu tượng quá lạc quan dẫn đến bỏ sót lỗi thật trong IDE, build và CI.
