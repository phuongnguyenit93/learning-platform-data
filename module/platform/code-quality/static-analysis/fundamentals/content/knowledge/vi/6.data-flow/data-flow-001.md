# Phân tích luồng dữ liệu là gì và quan hệ với CFG

Trong một phương thức Java, cùng một biến có thể mang nhiều giá trị tùy theo nhánh `if`, số lần lặp `while` hoặc kết quả lời gọi phương thức. Để phát hiện nguy cơ `NullPointerException`, đọc biến chưa khởi tạo, sử dụng dữ liệu chưa tin cậy hoặc rò rỉ tài nguyên, công cụ phân tích tĩnh phải trả lời câu hỏi: **tại một điểm chương trình, những thông tin nào về biến và trạng thái có thể đúng?**

**Phân tích luồng dữ liệu** (*data-flow analysis*) là nhóm kỹ thuật tính toán thông tin đó bằng cách truyền các **sự kiện phân tích** (*data-flow facts*) qua các điểm của chương trình. **Đồ thị luồng điều khiển** (*control-flow graph*, **CFG**) cung cấp các tuyến mà điều khiển có thể đi qua; phân tích luồng dữ liệu dùng những tuyến ấy cùng quy tắc xử lý câu lệnh để tính trạng thái trước và sau các nút.

Bài học nằm trong chương **Luồng dữ liệu** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, phục vụ việc hiểu phân tích tĩnh mã nguồn và bytecode Java, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng và luật phát hiện lỗi/bảo mật. Hiểu mối quan hệ giữa CFG và phân tích luồng dữ liệu còn giúp đọc các cảnh báo trong IDE, build, CI và đánh giá nguy cơ **false positive**.

## 1. Hai câu hỏi khác nhau nhưng bổ trợ nhau

Giả sử có mã:

~~~java
static int size(String input) {
    String value = input;
    if (value == null) {
        value = "guest";
    }
    return value.length();
}
~~~

- **CFG:** Có thể đi từ phép gán `value = input` đến nhánh `value == null` nào? Các nhánh có nhập lại trước `value.length()` không?
- **Phân tích luồng dữ liệu:** `value` có thể còn là `null` khi tới `value.length()` không? Câu `value = "guest"` đã thay đổi thông tin gì?
- **Luật kiểm tra:** Nếu receiver vẫn có khả năng `null` tại lời gọi, có cần phát cảnh báo hay không?

CFG chỉ cho biết những **bước điều khiển khả dĩ**. Phân tích luồng dữ liệu tính **trạng thái** ứng với những bước đó. Cả hai thường cần nhau để đưa ra kết luận đáng tin cậy.

~~~mermaid
flowchart LR
    A["Mã Java / bytecode"] --> B["AST / IR"]
    B --> C["CFG: khối và cạnh điều khiển"]
    C --> D["Hàm truyền trạng thái trên mỗi khối"]
    D --> E["Gộp trạng thái tại điểm nhập nhánh"]
    E --> F["Lặp đến kết quả ổn định nếu có chu trình"]
    F --> G["Facts tại từng điểm chương trình"]
    G --> H["Luật phân tích tĩnh"]
    H --> I["Chẩn đoán / finding"]
~~~

Đây là luồng xử lý minh họa, không phải pipeline bắt buộc của tất cả công cụ. Có luật chỉ cần AST; có luật cần thông tin liên phương thức hoặc mô hình bộ nhớ phức tạp hơn CFG nội phương thức.

### Phân biệt ba khái niệm thường bị nhầm

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Control flow / CFG** | Nơi điều khiển có thể chuyển đến | Từ nhánh `if` đúng chuyển đến phép gán `value = "guest"` |
| **Data-flow analysis** | Tính tập sự kiện hoặc trạng thái tại các điểm chương trình | Trước `value.length()`, `value` chắc chắn khác `null` |
| **Data-flow graph / dependence graph** | Biểu diễn quan hệ giữa định nghĩa và sử dụng giá trị, có thể được xây từ kết quả phân tích | Giá trị dùng trong `value.length()` đến từ `input` hoặc `"guest"` |

**Data-flow analysis** là **quá trình tính toán**, còn một **data-flow graph** là **một dạng cấu trúc** có thể hỗ trợ quá trình ấy. Chúng không đồng nghĩa với CFG.

## 2. Đọc CFG trước khi truyền dữ liệu

Một CFG đơn giản của phương thức `size`:

~~~mermaid
flowchart TD
    E([Entry]) --> B1["B1: value = input"]
    B1 --> D{"D: value == null?"}
    D -->|true| B2["B2: value = \"guest\""]
    D -->|false| B3["B3: không gán lại"]
    B2 --> J["J: nhập nhánh"]
    B3 --> J
    J --> R["R: return value.length()"]
    R --> X([Normal exit])
~~~

Trong sơ đồ:

- **Nút** là khối lệnh, điều kiện hoặc nút tổng hợp.
- **Cạnh** biểu diễn khả năng chuyển điều khiển, có thể gắn điều kiện `true` hoặc `false`.
- **Predecessor** (*nút trước*) của `J` là `B2` và `B3`; **successor** (*nút sau*) của `D` là `B2` và `B3`.
- **Join point** là vị trí các đường điều khiển nhập lại. Tại đó, bộ phân tích phải kết hợp những thông tin đến từ nhiều đường.

Ở một phương thức có vòng lặp, CFG có **cạnh quay lại**, tức là trạng thái tính ở cuối vòng có thể ảnh hưởng trạng thái ở đầu vòng trong lượt tiếp theo. Vì vậy, nhiều phân tích luồng dữ liệu cần lặp đến khi kết quả không còn thay đổi.

> CFG có cạnh giữa hai nút không có nghĩa **mọi tổ hợp cạnh** đều khả thi. Để loại trừ các đường đi mâu thuẫn về giá trị, công cụ cần thêm suy luận về điều kiện và trạng thái.

## 3. Data-flow fact và trạng thái tại một điểm

Một **fact** là thông tin được công cụ quan tâm, chẳng hạn:

- `value` có thể là `null` hay không.
- Một phép gán nào có thể tạo giá trị đang được sử dụng.
- Biến `x` có thể được dùng tiếp trước khi gán lại hay không.
- Một tài nguyên đang mở, đã đóng, hoặc không xác định.
- Dữ liệu truyền tới một điểm nhạy cảm có thể đến từ nguồn không tin cậy.
- Giá trị số nguyên thuộc một khoảng nào đó.

Các fact được đặt vào **trạng thái phân tích** tại từng điểm. Với phân tích nullness, một miền trừu tượng đơn giản là:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `NULL` | Giá trị chắc chắn là `null` trên đường đang xét |
| `NON_NULL` | Giá trị chắc chắn khác `null` |
| `MAYBE_NULL` | Giá trị có thể là `null` hoặc khác `null` |

Đây là miền **minh họa**; công cụ thực tế có thể thêm trạng thái không thể tới, trạng thái chưa khởi tạo hoặc cách tổ chức khác. Tại đầu `size`, `input` có thể `null` nếu chưa có hợp đồng bổ sung, nên `value` bắt đầu ở `MAYBE_NULL`.

### IN và OUT của một khối

Thuật toán thường ký hiệu:

- `IN[B]`: trạng thái **trước** khi thực hiện khối `B`.
- `OUT[B]`: trạng thái **sau** khi thực hiện khối `B`.
- `F_B`: **hàm truyền** (*transfer function*) mô tả các câu lệnh của `B` biến đổi trạng thái đầu vào như thế nào.

Với phân tích tiến (*forward analysis*):

~~~text
IN[B]  = merge(OUT[P] với mọi predecessor P của B)
OUT[B] = F_B(IN[B])
~~~

Ở điểm vào phương thức, trạng thái ban đầu được đặt theo tham số, hợp đồng và giả định của phân tích. Công thức `merge` trên chỉ mang tính khái quát: toán tử kết hợp và phần tử khởi tạo phụ thuộc miền dữ liệu và loại phân tích.

Ví dụ, phép gán `value = "guest"` có hàm truyền làm `value` trở thành `NON_NULL`, vì literal chuỗi Java là tham chiếu khác `null`.

## 4. Tính nullness từng bước trên ví dụ Java

Đi dọc các cạnh từ Entry đến câu `return`:

| Vị trí | Trạng thái của `value` | Cơ sở |
| --- | --- | --- |
| Ngay sau `value = input` | `MAYBE_NULL` | `input` có thể bằng `null` |
| Trên cạnh `D --true→ B2` | `NULL` | Điều kiện `value == null` đúng |
| Sau `B2: value = "guest"` | `NON_NULL` | Đã thay bằng literal khác `null` |
| Trên cạnh `D --false→ B3` | `NON_NULL` | Điều kiện `value == null` sai |
| Sau `B3` | `NON_NULL` | Không có phép gán làm thay đổi `value` |
| Khi nhập hai nhánh tại `J` | `NON_NULL` | Cả hai đường đều chắc chắn khác `null` |
| Trước `value.length()` | `NON_NULL` | Không có phép gán hoặc thay đổi receiver giữa `J` và lời gọi |

Kết luận: với các giả định trên và theo luồng bình thường, `value.length()` không thể dereference `null`. Một luật kiểm tra NPE dựa trên nullness **không nên** cảnh báo tại đó.

### Phép gộp (*merge/join*) làm gì?

Tại `J`, các fact từ hai nhánh được kết hợp. Trong miền nullness đơn giản:

~~~text
merge(NON_NULL, NON_NULL) = NON_NULL
merge(NULL,     NON_NULL) = MAYBE_NULL
merge(MAYBE_NULL, NON_NULL) = MAYBE_NULL
~~~

Toán tử này cho kết quả **bảo thủ**: nó cho phép các khả năng có thể xảy ra ở bất kỳ nhánh nào. Nếu một nhánh có thể mang `null`, kết quả gộp cần phản ánh khả năng ấy.

Trong tài liệu lý thuyết, toán tử thường được gọi là **join** hoặc **meet** tùy thứ tự lattice và quy ước của khung phân tích. Khi đọc công thức, cần xem toán tử đang kết hợp thông tin theo ý nghĩa **may** hay **must**, thay vì mặc định từ "join" luôn có biểu thức tính giống nhau.

### Thay một câu lệnh, cảnh báo thay đổi

Giả sử thay nhánh gán mặc định bằng ghi log:

~~~java
static int riskySize(String input) {
    String value = input;
    if (value == null) {
        System.out.println("Missing input");
    }
    return value.length();
}
~~~

Bây giờ nhánh đúng **không thay đổi** `value`. Thông tin sau hai đường:

~~~text
Nhánh true:  value = NULL
Nhánh false: value = NON_NULL
Tại return: merge(NULL, NON_NULL) = MAYBE_NULL
~~~

Vì vậy `value.length()` có đường thực thi dẫn tới `NullPointerException`. Tình huống này minh họa cách cùng một CFG gần giống nhau nhưng **hàm truyền khác nhau** dẫn đến kết luận khác nhau. Chỉ viết câu kiểm tra `if (value == null)` không đủ để chứng minh an toàn.

## 5. Phân tích tiến và phân tích lùi

Không phải mọi bài toán đều truyền thông tin theo hướng thực thi.

| Loại | Hướng di chuyển thông tin | Câu hỏi tiêu biểu |
| --- | --- | --- |
| **Forward / tiến** | Từ Entry dọc cạnh điều khiển tới các nút sau | Đến đây, biến đã được gán chưa? Nó có thể `null`? Phép gán nào có thể tới đây? |
| **Backward / lùi** | Từ các nút sau ngược về các nút trước, thường bắt đầu từ Exit | Giá trị hiện tại còn được dùng về sau không? Biểu thức nào cần có trước để thỏa một điều kiện ở phía sau? |

Phân tích lùi có dạng:

~~~text
OUT[B] = merge(IN[S] với mọi successor S của B)
IN[B]  = F_back_B(OUT[B])
~~~

Chữ `IN`/`OUT` vẫn chỉ trạng thái theo **thứ tự thực thi**, còn thuật toán lan truyền thông tin theo chiều ngược lại. Điều kiện biên của phân tích lùi thường gắn với điểm kết thúc hoặc các điểm sử dụng quan tâm.

### Ví dụ liveness: biến còn được dùng không?

~~~java
int a = readValue();
int b = a + 1;
System.out.println(b);
~~~

Trong **live-variable analysis**, biến được coi là *live* tại một điểm nếu có đường tới một lần sử dụng giá trị hiện tại của biến trước khi biến bị gán lại.

- Trước `System.out.println(b)`, `b` live vì được đọc.
- Trước `int b = a + 1`, `a` live vì được dùng để tính `b`.
- Sau khi tính xong `b`, nếu không còn đọc `a`, `a` không còn live theo phần mã này.

Một công thức liveness thường dùng:

~~~text
IN[B] = USE[B] ∪ (OUT[B] \ DEF[B])
OUT[B] = ⋃ IN[S] với S là successor của B
~~~

Trong đó `USE[B]` gồm các biến được **đọc trước khi có định nghĩa trong khối B**, còn `DEF[B]` gồm các biến được khối định nghĩa. Đây là phân tích **may-liveness**: một biến live nếu có **ít nhất một** đường tương lai sẽ đọc giá trị hiện tại của nó.

### Vì sao cần phân tích lùi?

Liveness hỗ trợ tìm phép gán có giá trị không còn được sử dụng, tối ưu hóa và cấp phát thanh ghi. Trong kiểm tra mã nguồn, nó cũng giúp đặt câu hỏi liệu giá trị vừa tính ra có thực sự được dùng trước khi bị ghi đè hay không. Tuy nhiên, việc một biến Java không được đọc tiếp **không đủ** để kết luận an toàn xóa toàn bộ biểu thức gán: vế phải có thể có tác dụng phụ hoặc ném ngoại lệ.

## 6. May analysis, must analysis và cách gộp nhánh

Cùng một CFG có thể phục vụ hai loại câu hỏi:

- **May analysis:** Một sự kiện **có thể xảy ra** trên *ít nhất một* đường đi? Ví dụ: "Phép gán `x = 1` có thể là nguồn giá trị tại câu `print(x)` không?"
- **Must analysis:** Một tính chất **bảo đảm đúng** trên *mọi* đường đi được xét? Ví dụ: "Biến này chắc chắn đã được khởi tạo trước khi đọc chưa?"

Ví dụ:

~~~java
int x = 0;            // định nghĩa D0
if (flag) {
    x = 1;            // định nghĩa D1
}
System.out.println(x);
~~~

Phân tích **reaching definitions** tìm các phép gán có thể tới điểm sử dụng. Tại `println(x)`, tập kết quả là `{D0, D1}`: nếu `flag` sai, `D0` tới; nếu `flag` đúng, `D1` thay thế. Với reaching definitions theo kiểu **may**, việc nhập nhánh thường sử dụng **hợp tập hợp**.

~~~text
IN[B]  = union(OUT[P] của các predecessor)
OUT[B] = GEN[B] ∪ (IN[B] \ KILL[B])
~~~

`GEN[B]` là các định nghĩa được khối sinh ra và còn hiệu lực khi ra khỏi khối; `KILL[B]` là các định nghĩa cũ bị phép gán trong khối loại bỏ. Để mô hình hóa chính xác, các định nghĩa thường gắn với vị trí lệnh, không chỉ với tên biến.

Đối với bài toán "tất cả các đường tới điểm này đã gán biến chưa?", thông tin phải đúng trên **mọi đường**. Một khung phân tích tập hợp cho *must* thường gộp bằng **giao**, không phải hợp. Tùy cách tổ chức lattice, sách có thể định nghĩa toán tử meet thay vì join để đạt cùng mục tiêu.

**Điểm quan trọng:** Từ `may` hoặc `must` cho biết ý nghĩa logic của kết quả; công thức cụ thể còn phụ thuộc cách biểu diễn fact và quan hệ thứ tự đã chọn.

## 7. Vòng lặp, điểm cố định và thuật toán worklist

CFG có vòng lặp chứa **chu trình**, vì vậy trạng thái tại một nút có thể phụ thuộc kết quả tính từ chính nút đó qua cạnh quay lại.

~~~java
static int sumUpTo(int n) {
    int sum = 0;
    int i = 0;
    while (i < n) {
        sum += i;
        i++;
    }
    return sum;
}
~~~

~~~mermaid
flowchart TD
    E([Entry]) --> INIT["B0: sum = 0; i = 0"]
    INIT --> TEST{"B1: i < n?"}
    TEST -->|true| BODY["B2: sum += i; i++"]
    BODY --> TEST
    TEST -->|false| RETURN["B3: return sum"]
    RETURN --> X([Exit])
~~~

Với phân tích tiến, trạng thái vào `B1` nhận từ cả `B0` **và `B2`**. Không thể chỉ đi qua đồ thị đúng một lượt rồi khẳng định đã thu đủ trạng thái có thể xuất hiện ở đầu vòng.

### Thuật toán worklist ở mức khái niệm

~~~text
Khởi tạo fact IN/OUT theo miền và điều kiện biên
worklist = các khối cần xử lý (thường bắt đầu ở Entry)

while worklist không rỗng:
    B = lấy một khối từ worklist
    newIn = merge(OUT[pred] với mọi pred của B)
    newOut = transfer(B, newIn)

    nếu trạng thái của B thay đổi:
        lưu IN[B], OUT[B] mới
        đưa các successor cần xét lại vào worklist

Trả về fact đã ổn định tại từng khối
~~~

Đây là pseudocode **giản lược cho phân tích tiến**. Một triển khai thực tế phải xử lý đúng điều kiện biên của Entry, khởi tạo trạng thái, thứ tự lattice, đường ngoại lệ, cách kiểm tra thay đổi và hướng truyền. Phân tích lùi có phiên bản tương tự nhưng cập nhật dựa trên successor và xếp lại predecessor.

**Điểm cố định** (*fixed point*) đạt được khi xử lý thêm các cạnh không làm kết quả thay đổi. Với một miền hữu hạn chiều cao và các hàm truyền đơn điệu phù hợp, quá trình lặp có thể hội tụ. Với miền vô hạn như khoảng số nguyên, công cụ thường cần chiến lược như **widening** để bảo đảm kết thúc; đôi khi áp dụng **narrowing** để tăng độ chính xác sau đó.

Không nên đánh đồng "đã hội tụ" với "đã biết đúng mọi giá trị cụ thể": kết quả là trạng thái **trong miền trừu tượng đã chọn**.

## 8. CFG cung cấp cạnh, phép phân tích quyết định ý nghĩa cạnh

Có ít nhất ba mức tinh chỉnh thường gặp:

### 8.1. Không nhạy theo đường đi (*path-insensitive*)

Khi nhiều đường nhập lại, công cụ gộp trạng thái mà không giữ điều kiện từng đường. Thích hợp cho phân tích nhanh nhưng có thể không giữ được tương quan giữa biến.

~~~java
static int length(String input) {
    boolean exists = input != null;
    if (exists) {
        return input.length();
    }
    return 0;
}
~~~

Trên đường thực thi tới `input.length()`, `input` khác `null`. Nhưng một phân tích thô chỉ ghi riêng `input = MAYBE_NULL` và `exists = MAYBE_TRUE_OR_FALSE`, không giữ quan hệ `exists ⇔ (input != null)`, có thể cảnh báo thừa.

### 8.2. Nhạy theo nhánh/đường đi (*branch/path-sensitive*)

Một bộ phân tích có thể tinh chỉnh `input` theo kết quả điều kiện hoặc lưu ràng buộc cho các đường được tách. Độ chính xác cao hơn giúp loại đường mâu thuẫn, nhưng số trạng thái tăng nhanh với nhiều `if` và vòng lặp. Công cụ thường cần gộp trạng thái, giới hạn độ sâu hoặc sử dụng biểu diễn quan hệ phù hợp.

### 8.3. Nhạy theo ngữ cảnh và đối tượng

Khi gọi hàm, phân tích có thể dùng mô hình tóm tắt (*summary*) hoặc theo dõi trạng thái qua các lời gọi. Phân tích **context-sensitive** phân biệt một số ngữ cảnh gọi khác nhau; **field/alias-sensitive** phân biệt các biến hoặc trường có thể trỏ cùng đối tượng.

Ví dụ, với `a.value = null; b.value.length()`, cần biết `a` và `b` có thể tham chiếu cùng đối tượng không. CFG riêng trong phương thức không đủ để suy ra điều ấy: cần **alias/points-to analysis** hoặc giả định thích hợp.

## 9. Ngoại lệ và lời gọi phương thức làm bài toán khó hơn

Trong Java, luồng điều khiển không chỉ là tuần tự, `if` và vòng lặp:

~~~java
static String readFirst(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
~~~

- Lời gọi `Files.newBufferedReader` có thể ném ngoại lệ.
- `reader.readLine()` có thể trả về `null` khi hết nội dung, hoặc ném `IOException`.
- `try-with-resources` bảo đảm gọi quy trình đóng tài nguyên trên các đường thích hợp, bao gồm nhiều đường hoàn thành bất thường; việc đóng cũng có thể tạo hoặc suppress ngoại lệ.

Nếu một phép phân tích tài nguyên bỏ qua cạnh ngoại lệ, nó có thể kết luận sai rằng tài nguyên luôn được đóng hoặc bị rò rỉ. Nếu một phân tích nullness tự giả định `readLine()` luôn trả chuỗi khác `null`, cảnh báo NPE ở nơi dùng kết quả có thể bị bỏ sót.

Các công cụ đọc bytecode xây CFG từ lệnh JVM, đích nhảy và bảng exception handler; công cụ đọc Java source thường dựng từ AST/IR. Cả hai có thể tính fact luồng dữ liệu nhưng khác nhau ở metadata, độ chính xác của lời gọi và cách ánh xạ cảnh báo về dòng nguồn.

## 10. Luồng dữ liệu phục vụ những loại luật nào?

| Bài toán | Dạng fact được theo dõi | Ví dụ chẩn đoán |
| --- | --- | --- |
| **Nullness** | `NULL`, `NON_NULL`, `MAYBE_NULL` | Có thể dereference một tham chiếu `null` |
| **Reaching definitions** | Các phép gán có thể tới điểm dùng | Một giá trị có thể đến từ nhánh nào |
| **Definite assignment** | Biến chắc chắn đã được khởi tạo trên mọi đường | Đọc biến cục bộ trước khi gán (Java compiler cũng kiểm tra) |
| **Liveness** | Biến còn được sử dụng ở tương lai | Gán giá trị không được sử dụng; hỗ trợ tối ưu hóa |
| **Constant / interval analysis** | Giá trị hằng hoặc khoảng số có thể có | Nguy cơ chia cho 0, chỉ số không hợp lệ |
| **Resource / typestate** | Tài nguyên đang mở, đã đóng, chưa rõ | Quên đóng tài nguyên trên đường có thể xảy ra |
| **Taint analysis** | Dữ liệu có thể chịu ảnh hưởng nguồn không tin cậy | Đường dữ liệu chưa tin cậy tới sink SQL hoặc lệnh hệ thống |

### Taint cũng cần CFG nhưng không chỉ có CFG

~~~java
String user = request.getParameter("name");
String sql = "SELECT * FROM users WHERE name = '" + user + "'";
statement.executeQuery(sql);
~~~

Giả sử công cụ biết `getParameter` là **source**, phép nối chuỗi truyền trạng thái không tin cậy và `executeQuery` là **sink**, phân tích luồng dữ liệu có thể nối đường `source → propagation → sink` để báo nguy cơ SQL injection. Muốn sửa nguyên nhân, sử dụng truy vấn tham số hóa (`PreparedStatement`) phù hợp.

Công cụ không thể khẳng định nguy cơ chỉ vì thấy tên biến `user` hoặc chuỗi `SELECT`. Cần phân giải lời gọi, mô hình thư viện, luồng giá trị và quy tắc source/sink thích hợp; nếu có nhánh hoặc lời gọi qua nhiều phương thức, CFG và mô hình liên phương thức cũng ảnh hưởng kết quả.

## 11. Vì sao cảnh báo có thể sai hoặc bị bỏ sót?

Một kết quả phân tích tĩnh thường là **xấp xỉ** hành vi chương trình:

- **False positive:** công cụ báo nguy cơ, nhưng trong môi trường thật đường gây lỗi không thể thực hiện; nguyên nhân có thể do gộp nhánh quá thô, thiếu hợp đồng non-null hoặc thiếu mô hình hàm bảo vệ.
- **False negative:** chương trình có lỗi nhưng công cụ không phát hiện; nguyên nhân có thể do giới hạn phân tích liên phương thức, reflection, native code, concurrency, exception hoặc model source/sink thiếu.
- **Chẩn đoán chưa đủ bằng chứng:** kết quả biết vị trí sink nhưng không cung cấp đường dữ liệu vì công cụ không lưu hoặc không trình bày provenance.

**Không phải** mọi xấp xỉ đều gây false negative. Một phân tích bảo thủ và sound đối với thuộc tính, giả định và phạm vi đã xác định có thể báo thừa nhưng vẫn bao phủ trường hợp lỗi trong phạm vi đó. Khi đánh giá công cụ, cần đọc giới hạn, cấu hình và mô hình mà nó sử dụng.

### Quy trình đánh giá finding trong Java

1. Xác định **điểm bị cảnh báo** và loại luật (nullness, resource, taint, giá trị, v.v.).
2. Dựng **đường điều khiển CFG** dẫn tới điểm ấy: rẽ nhánh nào, điểm nhập nhánh nào, vòng lặp/ngoại lệ nào?
3. Theo dõi **fact trước và sau từng phép gán/lời gọi**, đặc biệt tại nút nhập nhánh.
4. Kiểm tra **đường gây lỗi có khả thi** hay chỉ xuất hiện do mô hình gộp trạng thái.
5. Đối chiếu **annotation, model thư viện, classpath, phiên bản Java** và những giả định trong IDE/build/CI.
6. Sửa logic gây nguy cơ, chạy phân tích và kiểm thử lại; nếu thật sự là false positive, ghi lý do và chỉ suppress có chọn lọc.

Sự khác biệt giữa kết quả trong IDE và CI đôi khi bắt nguồn từ phiên bản công cụ, bộ luật, artifact bytecode, classpath hoặc các hợp đồng được cấu hình khác nhau. So sánh những điều kiện này trước khi quy kết một finding là sai.

## 12. Tự kiểm tra kiến thức

### Bài 1: Phân biệt CFG và fact

~~~java
int result = 0;
if (flag) {
    result = 10;
}
consume(result);
~~~

**Hỏi:** CFG cho biết gì và phân tích reaching definitions thêm gì?

**Đáp án:** CFG cho biết có hai đường tới `consume`: qua phép gán `result = 10` hoặc bỏ qua nó. Reaching definitions cho biết tại `consume(result)`, giá trị có thể đến từ `result = 0` hoặc `result = 10`.

### Bài 2: Gộp nullness

~~~java
String name = input;
if (flag) {
    name = "safe";
}
name.trim();
~~~

**Hỏi:** Nếu `input` có thể `null`, trạng thái trước `trim()` là gì?

**Đáp án:** `MAYBE_NULL`. Nhánh `flag == true` tạo `NON_NULL`; nhánh `flag == false` giữ `MAYBE_NULL`. Sau nhập nhánh, vẫn có đường tới `trim()` với `name == null`.

### Bài 3: Phân tích tiến hay lùi?

**Hỏi:** Để biết phép gán cho `count` có thể ảnh hưởng tới một lần `print(count)` về sau, nên quan tâm tới phân tích nào?

**Đáp án:** Có thể dùng **liveness** (thường là phân tích lùi) để xem giá trị hiện tại có còn được đọc; hoặc dùng **reaching definitions** (thường là tiến) để xác định phép gán nào tới lần đọc. Hai phép phân tích trả lời những phần khác nhau của cùng mối quan hệ.

### Bài 4: Vòng lặp

**Hỏi:** Tại sao không thể tính trạng thái của tất cả nút trong CFG có vòng `while` bằng một lượt đi từ đầu đến cuối?

**Đáp án:** Cạnh quay lại đưa trạng thái từ thân vòng tới điều kiện ở lần lặp tiếp theo. Cần cập nhật trạng thái lặp tới điểm cố định hoặc theo cơ chế hội tụ tương ứng để bao phủ các lần lặp.

### Bài 5: Cảnh báo do thiếu tương quan

~~~java
boolean ok = value != null;
if (ok) {
    value.toString();
}
~~~

**Hỏi:** Có đường thực thi bình thường nào đến `toString()` khi `value == null` không? Vì sao công cụ vẫn có thể cảnh báo?

**Đáp án:** Không, vì `ok` được tính từ `value != null` và không đổi trước `if`. Công cụ không giữ quan hệ giữa `ok` và `value` có thể gộp trạng thái quá thô rồi báo **false positive**.

## 13. Ghi nhớ

**CFG xác định đường đi; data-flow analysis truyền và gộp thông tin theo các đường ấy.** Một bài toán luồng dữ liệu cần xác định fact cần tính, hướng truyền (tiến/lùi), hàm truyền tại nút/khối, toán tử kết hợp tại điểm nhập nhánh và điều kiện hội tụ khi CFG có vòng lặp. Nullness, reaching definitions, liveness, tài nguyên và taint là các ứng dụng có mục đích khác nhau của cùng tư duy.

Khi đọc cảnh báo phân tích tĩnh Java, câu hỏi quan trọng không chỉ là *“đã có `if` kiểm tra chưa?”* mà còn là *“mọi đường tới điểm dùng đã biến đổi trạng thái như thế nào?”* Kết hợp CFG với sự kiện luồng dữ liệu và giới hạn mô hình giúp phân biệt lỗi thật, false positive và những trường hợp công cụ chưa đủ bằng chứng.
