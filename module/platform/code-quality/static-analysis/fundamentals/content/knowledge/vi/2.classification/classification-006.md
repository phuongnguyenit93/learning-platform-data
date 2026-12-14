# Phát hiện mẫu lỗi, kiểm chứng thuộc tính và hỗ trợ tối ưu trình biên dịch

## Mục tiêu học tập

Trong phân tích tĩnh mã nguồn và bytecode Java, cùng một phép phân tích có thể được dùng để **tìm nguy cơ lỗi**, **kiểm tra một thuộc tính của chương trình** hoặc **hỗ trợ biến đổi mã để thực thi hiệu quả hơn**. Sau bài học, bạn có thể:

- Phân loại bài toán phân tích tĩnh theo ba mục đích trên, thay vì gọi mọi công cụ là “linter”.
- Hiểu sự khác biệt giữa **cảnh báo dựa trên mẫu**, **kết luận về một thuộc tính trên các đường thực thi** và **thông tin phục vụ tối ưu hóa**.
- Đọc được một ví dụ Java dưới góc nhìn của mỗi nhóm, bao gồm cách suy luận trên CFG, luồng dữ liệu và giá trị trừu tượng.
- Đánh giá mức độ bảo đảm, khả năng bỏ sót hoặc cảnh báo nhầm; biết nên dùng kết quả ở IDE, build, CI và khi rà soát mã.

Đây là một cách **phân loại theo mục đích sử dụng**. Nó không phải ba loại thuật toán loại trừ nhau: cùng một đồ thị luồng điều khiển (CFG), mô hình luồng dữ liệu hoặc kỹ thuật diễn giải trừu tượng có thể phục vụ nhiều mục đích.

## 1. Bản đồ ba nhóm mục đích

| Nhóm | Câu hỏi trọng tâm | Đầu ra mong muốn | Ví dụ trong Java | Mức bảo đảm điển hình |
| --- | --- | --- | --- | --- |
| **Phát hiện mẫu lỗi** (*bug-pattern detection*) | Mã có biểu hiện giống một lỗi đã biết không? | Cảnh báo gắn với vị trí, rule ID, mức ưu tiên và cách sửa gợi ý | So sánh nội dung `String` bằng `==`, bỏ qua kết quả một lời gọi, đóng tài nguyên sai cách | Thường là một **tín hiệu cần điều tra**; không chứng minh mọi cảnh báo đều là lỗi |
| **Kiểm chứng thuộc tính** (*property checking / verification*) | Một tính chất có đúng ở mọi đường thực thi thuộc phạm vi được xét không? | Thuộc tính được chứng minh trong mô hình, phản ví dụ/đường đi vi phạm, hoặc kết quả chưa xác định | Không chia cho 0, không dereference `null`, đầu vào không tin cậy không đến SQL sink | Phụ thuộc giả thiết, phạm vi và độ chặt chẽ của phương pháp |
| **Hỗ trợ tối ưu trình biên dịch** (*optimization analysis*) | Giá trị nào là hằng, phép tính nào không cần thiết, dữ liệu nào còn sống? | Thông tin để biến đổi mã hoặc bytecode **giữ nguyên ngữ nghĩa quan sát được** | Truyền hằng, loại bỏ gán không dùng, phân tích biến sống, phân tích đối tượng thoát phạm vi | Phép biến đổi đúng phải bảo toàn hành vi theo ngữ nghĩa và các giả thiết hợp lệ |

Đầu vào có thể là **AST** của mã nguồn, CFG, biểu diễn trung gian (IR), hoặc bytecode `.class`. Một hệ thống có thể đọc Java source để phát hiện mẫu; hệ thống khác đọc bytecode sau khi `javac` biên dịch. Compiler và JVM cũng thực hiện nhiều phép phân tích tĩnh nội bộ, dù mục tiêu chính của chúng có thể là tạo hoặc tối ưu mã máy.

```mermaid
flowchart TD
    A[Mã nguồn Java hoặc bytecode] --> B[AST, CFG, biểu diễn trung gian]
    B --> C[Phân tích luồng điều khiển và dữ liệu]
    C --> D[Quy tắc phát hiện mẫu lỗi]
    C --> E[Kiểm tra thuộc tính]
    C --> F[Phân tích phục vụ tối ưu]
    D --> G[Cảnh báo cần điều tra]
    E --> H[Chứng minh có điều kiện, phản ví dụ hoặc chưa rõ]
    F --> I[Thông tin cho biến đổi giữ nguyên hành vi]
```

Điểm chung là **suy luận về chương trình khi không cần chạy mọi tình huống thực tế**. Điểm khác là câu hỏi và cách diễn giải kết quả: một cảnh báo nghi vấn không phải một chứng minh; một thuộc tính được chứng minh không đồng nghĩa chương trình đáp ứng mọi yêu cầu nghiệp vụ; một phép tối ưu đúng không có nghĩa hệ thống hết lỗi.

## 2. Nhóm A — Phát hiện mẫu lỗi (bug-pattern detection)

### 2.1. Cách hoạt động

Một **mẫu lỗi** là đặc điểm cú pháp hoặc ngữ nghĩa thường đi cùng một sai sót. Bộ phát hiện có thể:

1. Duyệt AST để tìm cú pháp đáng ngờ, chẳng hạn so sánh hai `String` bằng `==`.
2. Xem lời gọi API, kiểu dữ liệu, annotation, modifier và chuỗi lệnh bytecode.
3. Kết hợp CFG hoặc luồng dữ liệu để giảm các cảnh báo vô ích, ví dụ chỉ báo bỏ kiểm tra `null` khi giá trị thực sự có thể là `null`.
4. Trả về rule ID, vị trí và thông tin giúp người viết mã tự kiểm chứng.

Độ phức tạp của quy tắc khác nhau. Một quy tắc phong cách có thể chỉ so khớp AST; quy tắc tìm tài nguyên bị rò rỉ thường phải xét nhiều nhánh và vòng đời đối tượng. **Không phải mọi rule đều đủ khả năng phân tích liên hàm hoặc chứng minh tính khả thi của đường đi.**

### 2.2. Ví dụ: dùng `==` để so sánh nội dung chuỗi

```java
class StateChecker {
    static boolean isActive(String state) {
        return state == "ACTIVE"; // So sánh tham chiếu, không so sánh nội dung
    }

    public static void main(String[] args) {
        String state = new String("ACTIVE");
        System.out.println(isActive(state)); // false, dù nội dung là ACTIVE
    }
}
```

Đoạn mã hợp lệ với `javac`. Tuy nhiên, hai đối tượng `String` có thể cùng nội dung mà khác tham chiếu. Một quy tắc phát hiện mẫu lỗi có thể chỉ ra phép so sánh và khuyên dùng:

```java
static boolean isActive(String state) {
    return "ACTIVE".equals(state); // null-safe, so sánh nội dung
}
```

Cách sửa có ý nghĩa vì hợp đồng của phương thức ở đây là so sánh **giá trị**. Nhưng không nên biến cảnh báo thành quy tắc “mọi phép `==` đều sai”: `==` phù hợp khi so sánh `enum`, kiểm tra một tham chiếu có `null` hay xác định hai biến trỏ đến **cùng một đối tượng**.

Một bộ phát hiện chỉ dựa trên mẫu có thể không biết ý định người viết. Vì vậy, câu hỏi đầu tiên khi xử lý cảnh báo là: **phép so sánh này định kiểm tra nội dung hay danh tính đối tượng?**

### 2.3. Các mẫu khác và mức độ suy luận

| Mẫu cần kiểm tra | Dấu hiệu đầu vào | Vì sao có thể nguy hiểm? | Điều phải xác nhận |
| --- | --- | --- | --- |
| Bỏ qua giá trị trả về từ đối tượng bất biến | Gọi `text.trim()` nhưng không dùng kết quả | `String` không bị sửa tại chỗ; thao tác có thể không có tác dụng dự định | Người viết có thật sự muốn lưu chuỗi sau xử lý không? |
| Gán giá trị rồi gán đè trước khi dùng | `x = 1; x = 2;` | Phép gán đầu có thể thừa hoặc biểu hiện logic bị bỏ sót | Vế phải có tác dụng phụ không? Có yêu cầu nghiệp vụ nào bị mất không? |
| Dùng `Statement` với chuỗi SQL ghép từ tham số HTTP | Chuỗi có nguồn không tin cậy đi vào API thực thi SQL | Cấu trúc truy vấn có thể bị điều khiển bởi đầu vào | Dữ liệu đã được tham số hóa đúng cách chưa? |
| Truy cập biến ở nhánh có thể là `null` | Theo CFG, biến vẫn có thể `null` trước lời gọi | Có thể phát sinh `NullPointerException` | Đường đi có khả thi theo hợp đồng thực tế không? |

Lưu ý rằng hai dòng cuối có thể được triển khai như **quy tắc bảo mật hoặc kiểm chứng thuộc tính** thay vì so khớp mẫu đơn giản. Sự phân nhóm chủ yếu phản ánh **mục tiêu của người dùng kết quả**, không buộc một công cụ chỉ thuộc một nhóm.

### 2.4. Công cụ thường thấy

- **PMD**, **SonarJava**: có nhiều rule mã nguồn, một số chỉ dựa trên cấu trúc, một số yêu cầu phân tích ngữ nghĩa.
- **SpotBugs**: đọc bytecode để phát hiện các mẫu lỗi; phù hợp khi dự án đã biên dịch thành công.
- **FindSecBugs**: plugin mở rộng SpotBugs cho nhiều mẫu bảo mật.
- **Checkstyle**: chủ yếu kiểm tra quy ước và cấu trúc mã; cảnh báo style không đồng nghĩa phát hiện lỗi runtime.

Bộ quy tắc, khả năng phân tích và cách tích hợp phụ thuộc phiên bản, plugin và cấu hình. Không nên gắn nhãn “bảo mật” cho toàn bộ cảnh báo từ một công cụ chỉ dựa vào tên công cụ.

## 3. Nhóm B — Kiểm chứng thuộc tính (property checking)

### 3.1. Thuộc tính là một mệnh đề có thể kiểm tra

Nếu tìm mẫu lỗi bắt đầu từ “dấu hiệu nào đáng ngờ?”, thì kiểm chứng thuộc tính bắt đầu từ **mệnh đề cần đúng**:

- “Mọi lần thực hiện phép chia đều có mẫu số khác 0.”
- “Không đường thực thi nào dereference đối tượng có giá trị `null`.”
- “Tài nguyên mở ở phương thức này luôn được đóng trên các đường thoát được mô hình hóa.”
- “Dữ liệu chưa được tin cậy không đến điểm thực thi truy vấn SQL theo dạng ghép chuỗi.”

Để tránh hiểu sai, một phép kiểm chứng phải chỉ rõ **phạm vi mã được xét**, **giả thiết về đầu vào và thư viện**, **mô hình ngoại lệ/luồng đồng thời** và **chính thuộc tính cần kiểm tra**. Không có công cụ tổng quát nào có thể quyết định hoàn toàn chính xác mọi tính chất không tầm thường của mọi chương trình Java.

Kết luận thường có ba dạng:

1. **Đã chứng minh trong mô hình**: mọi đường đi được mô hình hóa đều thỏa mệnh đề, với các giả thiết đã công bố.
2. **Có phản ví dụ hoặc đường đi đáng ngờ**: công cụ tìm ra điều kiện có thể vi phạm mệnh đề; cần kiểm tra đường đó có khả thi thật hay không.
3. **Chưa xác định**: ngân sách phân tích, độ chính xác mô hình hoặc thông tin đầu vào không đủ để kết luận.

Không nên ép “chưa xác định” thành “an toàn”.

### 3.2. Ví dụ: kiểm tra điều kiện trước phép chia

```java
static int average(int total, int count) {
    if (count < 0) {
        throw new IllegalArgumentException("count must be non-negative");
    }
    return total / count; // count == 0 vẫn có thể xảy ra
}
```

Trình biên dịch chấp nhận đoạn mã này. Quy tắc mẫu có thể đánh dấu phép chia vì nghi ngờ guard chưa đủ. Bộ phân tích thuộc tính có thể suy luận chính xác hơn bằng cách theo dõi **miền giá trị trừu tượng** của `count`:

| Điểm trong chương trình | Miền giá trị `count` | Kết luận |
| --- | --- | --- |
| Đầu phương thức | Mọi giá trị `int` | Chưa thể loại trừ 0 |
| Trong nhánh `count < 0` | Giá trị âm | Nhánh ném ngoại lệ, không tới phép chia |
| Sau nhánh kiểm tra (đường tiếp tục) | Từ 0 tới `Integer.MAX_VALUE` | **0 vẫn tồn tại** |
| Tại phép chia | Từ 0 tới `Integer.MAX_VALUE` | Chưa chứng minh được thuộc tính “mẫu số khác 0” |

```mermaid
flowchart TD
    A[Nhận total và count] --> B{count < 0?}
    B -->|Có| C[Ném IllegalArgumentException]
    B -->|Không| D[count có thể bằng 0]
    D --> E[total / count]
    E --> F[Nguy cơ ArithmeticException]
```

Với yêu cầu “số phần tử phải dương”, sửa điều kiện thành:

```java
static int average(int total, int count) {
    if (count <= 0) {
        throw new IllegalArgumentException("count must be positive");
    }
    return total / count;
}
```

Trên đường đi tới `total / count`, phép phân tích khoảng giá trị (*interval analysis*) có thể suy ra `count >= 1`. Nhờ đó, thuộc tính “không chia cho 0” được chứng minh **đối với phương thức và các giả thiết trong mô hình này**. Điều đó **không** chứng minh kết quả trung bình đúng theo nghiệp vụ (ví dụ phép chia số nguyên làm tròn về 0) hay giải quyết mọi vấn đề của phương thức.

### 3.3. Vì sao cần CFG, luồng dữ liệu và diễn giải trừu tượng?

- **CFG** chia chương trình thành các khối và cạnh rẽ nhánh. Nhờ CFG, bộ phân tích phân biệt đường có đi qua phép kiểm tra với đường bỏ qua kiểm tra.
- **Luồng dữ liệu** truyền trạng thái từ khối này sang khối khác, chẳng hạn “biến này có thể bằng 0”, “giá trị chưa được tin cậy” hoặc “tài nguyên chưa được đóng”.
- **Diễn giải trừu tượng** biểu diễn tập rất lớn giá trị thật bằng trạng thái gọn như khoảng số nguyên, `NULL / NON_NULL / MAYBE_NULL`, hoặc tập giá trị có nguồn không tin cậy.
- **Điểm cố định** (*fixed point*) cho phép phân tích vòng lặp: thông tin được cập nhật dần cho đến khi ổn định trong miền trừu tượng, đôi khi phải làm thô thêm để bảo đảm hội tụ.

Ví dụ, nếu hai nhánh cùng dẫn tới một dòng và một nhánh cho `count = 0`, nhánh kia cho `count = 2`, một miền khoảng có thể gộp thành `[0, 2]`. Mô hình đã giữ được khả năng chia cho 0 nhưng có thể bao gồm giá trị 1 vốn không hề xảy ra. Đây là **xấp xỉ**: hữu dụng để suy luận trên nhiều đường đi nhưng không luôn phản ánh chính xác tập trạng thái thật.

### 3.4. Bảo đảm, false positive và false negative

Một hệ thống phân tích **bảo thủ (sound) đối với loại lỗi đã mô hình hóa** có thể xấp xỉ *bao trùm* các trạng thái có thể xảy ra. Nếu nó kết luận **không có trạng thái vi phạm**, ta có một chứng cứ mạnh cho thuộc tính trong phạm vi các giả thiết; mặt khác, mô hình có thể sinh cảnh báo trên đường đi không khả thi (**false positive**).

Các công cụ tìm bug thực dụng đôi khi dùng heuristic, cắt bớt đường đi hoặc giới hạn phân tích liên hàm để chạy nhanh. Khi đó chúng có thể bỏ sót lỗi (**false negative**) và **không được tự động xem là bộ chứng minh an toàn**. Ngược lại, một phản ví dụ được sinh từ mô hình trừu tượng chưa chắc tái hiện được trên runtime.

Các phương pháp khác như *bounded model checking* kiểm tra một không gian trạng thái có giới hạn, hoặc kiểm chứng diễn dịch dùng đặc tả và tiền/hậu điều kiện để xây dựng nghĩa vụ chứng minh. Cách đọc kết quả luôn phải bám vào **giới hạn đã đặt**, không chỉ vào thông báo “pass”.

### 3.5. Bảo mật là một loại thuộc tính theo luồng dữ liệu

Với kiểm tra *taint analysis*, mô hình có thể phân loại:

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| **Source** | Tham số HTTP, nội dung file, dữ liệu từ hệ thống bên ngoài | Nguồn chưa được tin cậy |
| **Propagation** | Gán biến, nối chuỗi, truyền tham số qua phương thức | Đường lan truyền trạng thái không tin cậy |
| **Sanitizer / validation** | Kiểm tra hoặc chuyển đổi an toàn **phù hợp với từng loại sink** | Có thể làm thay đổi mức tin cậy theo một hợp đồng được mô hình hóa |
| **Sink** | API thực thi SQL, tạo lệnh hệ thống, xuất HTML | Nơi dữ liệu có thể gây tác động nguy hiểm |

Với SQL, **truy vấn tham số hóa bằng `PreparedStatement`** mới là hướng giảm rủi ro phù hợp, không phải tự nối chuỗi và hy vọng đã lọc đủ ký tự đặc biệt. Một kết luận “không có đường source → sink” chỉ mạnh khi công cụ biết đúng các source, sink, sanitizer và quan hệ giữa các phương thức. Reflection, callback hoặc thư viện thiếu mô hình đều có thể ảnh hưởng kết quả.

## 4. Nhóm C — Phân tích hỗ trợ tối ưu trình biên dịch

### 4.1. Câu hỏi khác: biến đổi nào giữ nguyên hành vi?

Một bộ tối ưu không cần xuất cảnh báo cho lập trình viên. Nó cần trả lời: “Có thể viết lại mã theo cách nào để giảm tính toán, bộ nhớ hoặc truy cập dữ liệu **mà không làm thay đổi hành vi quan sát được**?”

Chẳng hạn:

```java
static int totalPrice(int units) {
    int base = 20;
    int extra = 5;
    int unitPrice = base + extra;
    return units * unitPrice;
}
```

**Truyền hằng** (*constant propagation*) có thể suy ra `base + extra = 25`. Một phép **gấp hằng** (*constant folding*) có thể thay phép cộng bằng giá trị 25; từ đó biểu thức tính cuối tương đương:

```java
static int totalPrice(int units) {
    return units * 25;
}
```

Đây là minh họa về **phép biến đổi có thể thực hiện**, không khẳng định một phiên bản `javac` hoặc JVM cụ thể sẽ sinh ra chính biểu diễn này trong mọi cấu hình. `javac` có thể xử lý một số hằng số ở giai đoạn biên dịch, còn JVM JIT có thể tối ưu thêm mã trong lúc ứng dụng chạy.

### 4.2. Những câu hỏi luồng dữ liệu phục vụ tối ưu

| Kỹ thuật | Câu hỏi được trả lời | Cơ hội tối ưu |
| --- | --- | --- |
| **Reaching definitions** | Những phép gán nào có thể cung cấp giá trị cho lần đọc này? | Phục vụ truyền hằng, đơn giản hóa biểu thức hoặc phát hiện giá trị bị gán đè |
| **Constant propagation** | Biến tại vị trí này có luôn mang cùng một giá trị không? | Gấp hằng và đơn giản hóa điều kiện rẽ nhánh |
| **Liveness analysis** | Giá trị của biến có còn được dùng trên đường đi nào trước khi bị gán lại không? | Loại bỏ phép gán không cần thiết; hỗ trợ phân bổ thanh ghi |
| **Dead code / dead store analysis** | Có đoạn tính toán nào không tác động tới kết quả quan sát được không? | Giảm mã và công việc dư thừa |
| **Alias / points-to analysis** | Hai tham chiếu có thể trỏ tới cùng một vùng dữ liệu không? | Quyết định thứ tự truy cập, hợp nhất hoặc loại bỏ thao tác |
| **Escape analysis** | Đối tượng có thể bị truy cập ngoài phạm vi đang xét không? | Một số JVM có thể loại bỏ cấp phát hoặc khóa trong trường hợp được chứng minh phù hợp |

Những phân tích này có chung nền tảng CFG và luồng dữ liệu với bộ kiểm tra lỗi. Khác biệt nằm ở việc dùng kết quả để **thay đổi cách thực thi**, thay vì chỉ tạo một cảnh báo.

### 4.3. “Giá trị không được dùng” chưa đủ để xóa mọi lệnh

Xét:

```java
static int compute() {
    int value = 3;
    value = 7; // Phép gán 3 không còn ảnh hưởng tới kết quả
    return value;
}
```

Với đoạn này, bỏ phép gán đầu là an toàn xét về hành vi quan sát được.

Nhưng nếu vế phải có tác dụng phụ:

```java
static int computeWithAudit() {
    int value = sendAuditEvent(); // Có thể ghi log, I/O, ném ngoại lệ...
    value = 7;
    return value;
}
```

Giá trị trả về của `sendAuditEvent()` không còn được dùng, **nhưng không được tự ý loại bỏ lời gọi** khi chưa chứng minh lời gọi không có tác dụng phụ quan sát được. Tương tự, một phép tối ưu không được tùy tiện thay đổi ngoại lệ, thứ tự thao tác bộ nhớ cần bảo toàn theo Java Memory Model, truy cập `volatile` hoặc ràng buộc đồng thời.

Đây là lý do compiler cần phân tích hiệu ứng, alias, ngoại lệ và các điều kiện đúng đắn trước khi biến đổi.

### 4.4. `javac`, bytecode và JIT ở đâu trong bức tranh?

Đường thực thi phổ biến:

```text
Java source (.java)
      │
      ▼
javac: kiểm tra ngôn ngữ, sinh bytecode và một số xử lý compile-time
      │
      ▼
Bytecode (.class)
      │
      ├── SpotBugs / bộ phân tích bytecode (cảnh báo cho lập trình viên)
      │
      ▼
JVM: interpreter, profiling, JIT tùy runtime
      │
      ▼
Mã máy đã được tối ưu trong những trường hợp phù hợp
```

**Phân tích tĩnh trong compiler** và **phân tích bytecode trong công cụ chất lượng** không đồng nhất về mục đích. Một compiler có thể dùng thông tin luồng dữ liệu để tối ưu, trong khi SpotBugs dùng bytecode để báo nguy cơ lỗi. JVM JIT còn có thể kết hợp thông tin thu thập lúc chạy và *deoptimization* nếu các giả thiết tối ưu không còn đúng. Vì vậy, “phân tích tĩnh” là một **thành phần** của hệ thống tối ưu JIT, không phải toàn bộ quá trình JIT đều là tĩnh.

Về hiệu năng, một phép biến đổi có vẻ hợp lý chưa bảo đảm chương trình thực tế nhanh hơn. Nếu cần kết luận hiệu năng, hãy đo với bài benchmark đáng tin cậy, ví dụ JMH cho Java, và kiểm soát warm-up cùng điều kiện chạy.

## 5. Cùng một phương thức, ba cách đặt câu hỏi

Xét ví dụ nghiệp vụ giả định:

```java
static int calculateUnitCost(int total, int quantity) {
    final int serviceFee = 10;

    if (quantity < 0) {
        throw new IllegalArgumentException("quantity");
    }

    int unitCost = total / quantity;
    int fee = serviceFee + 0;
    return unitCost + fee;
}
```

| Góc nhìn | Câu hỏi | Kết quả hợp lý |
| --- | --- | --- |
| **Phát hiện mẫu lỗi** | Có phép chia với kiểm tra mẫu số có vẻ thiếu trường hợp bằng 0 không? | Sinh cảnh báo về guard hoặc phép chia, tùy rule; yêu cầu người viết kiểm tra |
| **Kiểm chứng thuộc tính** | Có chứng minh được `quantity != 0` trên mọi đường đi tới phép chia không? | Không: nhánh tiếp tục cho phép `quantity == 0`, nên có phản ví dụ cụ thể |
| **Hỗ trợ tối ưu** | `serviceFee + 0` có thể được rút gọn mà giữ nguyên hành vi không? | Có thể rút gọn thành 10; phép rút gọn này **không chữa** lỗi chia cho 0 |

Nếu quy tắc nghiệp vụ yêu cầu `quantity > 0`, cách sửa đúng là đổi guard thành `quantity <= 0` và thêm kiểm thử cho `quantity == 0`, không chỉ thay đổi phép tối ưu. Nếu chính sách cho phép `quantity == 0` mang một ý nghĩa riêng, người viết mã phải định nghĩa hành vi đó trước khi sửa.

Bảng này cho thấy **cùng thông tin luồng dữ liệu có thể hỗ trợ ba quyết định khác nhau**. Đừng đánh giá chất lượng một công cụ tối ưu bằng số cảnh báo mà nó tạo ra, hoặc đánh giá một analyzer bằng tốc độ máy chạy chương trình sau khi phân tích.

## 6. Phân loại theo kỹ thuật và theo mục đích là hai trục khác nhau

Ngoài ba mục tiêu của bài này, tài liệu kỹ thuật thường dùng những cặp thuật ngữ sau:

| Trục | Một hướng | Hướng còn lại | Liên hệ tới ba mục đích |
| --- | --- | --- | --- |
| **Đầu vào** | Phân tích mã nguồn/AST | Phân tích bytecode/IR | Cả hai đều có thể tìm lỗi hoặc kiểm tra thuộc tính; IR còn phục vụ tối ưu |
| **Ngữ cảnh** | Nội hàm (*intraprocedural*) | Liên hàm (*interprocedural*) | Theo dấu đường truyền dữ liệu qua nhiều phương thức thường cần liên hàm |
| **Luồng điều khiển** | Không nhạy đường đi | Nhạy đường đi (*path-sensitive*) | Nhạy đường đi giảm một số cảnh báo nhầm nhưng có thể tốn chi phí |
| **Biến đổi giá trị** | Flow-insensitive | Flow-sensitive | Xét vị trí phép gán thường quan trọng khi chứng minh nullness hoặc tính biến sống |
| **Cách kết luận** | Heuristic, ưu tiên tín hiệu hữu ích | Kiểm chứng với mô hình và giả thiết rõ ràng | Cảnh báo khả nghi khác với chứng minh vắng mặt lỗi trong phạm vi quy định |

“Phân tích bảo mật”, “linters”, “rule-based analysis” hay “dataflow analysis” cũng không phải nhãn thay thế duy nhất cho ba mục tiêu. Ví dụ, *taint analysis* là một **kỹ thuật theo dõi dữ liệu**; nó có thể phục vụ một rule bảo mật hoặc một thuộc tính không cho phép đầu vào chưa tin cậy chạm tới sink.

## 7. Cách dùng từng nhóm trong IDE, build và CI

Đưa công cụ vào chuỗi làm việc nên dựa trên **kết quả người phát triển cần xử lý**:

1. **IDE:** bật các rule mẫu lỗi phản hồi nhanh để phát hiện sai sót khi gõ mã; hiển thị vị trí và cách sửa nếu có. Với kiểm chứng thuộc tính cần annotation, phải thống nhất hợp đồng giữa nhóm.
2. **Build:** chạy các bộ phân tích được cấu hình rõ ràng. Với công cụ đọc bytecode, bước biên dịch phải hoàn tất trước khi phân tích. Kết quả cần đi kèm phiên bản công cụ và bộ quy tắc.
3. **Pull request / CI:** ưu tiên cảnh báo mới, lỗi có đường tái hiện rõ và thuộc tính quan trọng như nullness hoặc dữ liệu không tin cậy. Không biến mọi cảnh báo style thành cổng chặn release.
4. **Review:** với *pattern alert*, reviewer đánh giá ý định mã; với *property result*, kiểm tra giả thiết và đường đi; với đề xuất *optimization*, cân nhắc tính quan sát được và đo hiệu năng khi cần.
5. **Bảo trì:** quản lý baseline cảnh báo cũ, ghi lý do suppression, cập nhật quy tắc và xem lại các giả thiết về thư viện khi nâng phiên bản.

Ví dụ, trong dự án Maven:

```bash
mvn -B clean verify
```

Lệnh này chỉ chạy các goal đã được khai báo hoặc ràng buộc trong vòng đời Maven. **Nó không tự bật PMD, SpotBugs hay bộ kiểm chứng thuộc tính.** Người duy trì phải cấu hình plugin, goal, thứ tự chạy và ngưỡng thất bại phù hợp. Các tối ưu của `javac` hoặc JVM JIT cũng không phải một “quality gate” tương đương cảnh báo tĩnh.

### Đọc thông báo từ công cụ cho đúng

| Kết quả được hiển thị | Cách hiểu thận trọng | Hành động tiếp theo |
| --- | --- | --- |
| “Suspicious use of `==` on strings” | Có **mẫu** dễ sai, chưa biết ý định người lập trình | Xem có chủ ý so sánh danh tính không; nếu cần so sánh giá trị, sửa và test |
| “Possible division by zero” | Có **đường đi được mô hình hóa** mà mẫu số có thể 0 | Tìm điều kiện gây lỗi; sửa guard và thử ca biên |
| “Nullness check passed” | Thuộc tính nullness được kiểm tra **theo phạm vi và giả thiết của checker** | Kiểm tra annotation, thư viện và phần mã chưa được phân tích |
| “Constant propagated / dead store eliminated” | Compiler/JIT có thể thay đổi cách thực thi nhưng giữ ngữ nghĩa cần thiết | Không suy ra “hết bug”; đo hiệu năng nếu kết quả quan trọng |
| “No issues found” | Bộ quy tắc cấu hình không đưa ra phát hiện | Không suy ra đã chứng minh toàn bộ chương trình an toàn |

## 8. Bài tập áp dụng

### Tình huống A: phân loại phát hiện

Bạn thấy ba thông báo sau trong một dự án Java:

- “`String` compared by reference at line 24.”
- “Cannot prove divisor non-zero on every feasible path.”
- “Local `rate` is constant; multiplication can use folded value.”

**Câu hỏi:** mỗi thông báo tương ứng mục đích nào? Có thông báo nào tự nó chứng minh ứng dụng đúng nghiệp vụ không?

**Gợi ý giải:** lần lượt là phát hiện mẫu lỗi, kiểm chứng thuộc tính (chưa chứng minh được), và thông tin phục vụ tối ưu. Không có thông báo nào xác nhận đầy đủ tính đúng đắn nghiệp vụ.

### Tình huống B: điều kiện kiểm tra mẫu số

```java
static int share(int total, int members) {
    if (members != 0) {
        return total / members;
    }
    return 0;
}
```

**Câu hỏi:** thuộc tính “không chia cho 0” có đúng trong đoạn này không? Có đồng nghĩa kết quả trả 0 khi không có thành viên là đúng nghiệp vụ không?

**Gợi ý giải:** guard khiến phép chia chỉ xảy ra khi `members != 0`, nên thuộc tính đúng theo ngữ nghĩa của đoạn mã. Việc trả 0 là một **quyết định nghiệp vụ khác** cần được xác nhận bằng yêu cầu hoặc test.

### Tình huống C: phép gán không cần thiết

```java
int result = 10;
result = expensiveCall();
return result;
```

**Câu hỏi:** có thể bỏ `result = 10` không? Có thể bỏ `expensiveCall()` vì “expensive” không?

**Gợi ý giải:** phép gán đầu có thể bị loại vì giá trị bị ghi đè trước khi đọc; còn `expensiveCall()` tạo ra giá trị trả về và có thể có tác dụng phụ/ngoại lệ, nên không thể loại bỏ chỉ vì tên hàm hoặc chi phí cao.

### Tình huống D: rà soát cảnh báo bảo mật

Một công cụ không tìm thấy đường dữ liệu từ request tới SQL sink. Dự án dùng reflection để gọi một thư viện tạo truy vấn mà bộ phân tích chưa mô hình hóa.

**Câu hỏi:** có thể kết luận không có SQL injection không?

**Gợi ý giải:** không. Kết quả chỉ phản ánh phạm vi có thể nhìn thấy của bộ phân tích. Cần xem cách xử lý tham số ở thư viện, dùng truy vấn tham số hóa và bổ sung kiểm thử tích hợp phù hợp.

## 9. Những điểm cần ghi nhớ

- **Phát hiện mẫu lỗi** giỏi phát hiện dấu hiệu lặp lại, nhưng cảnh báo là một giả thuyết phải được xác nhận trong ngữ cảnh mã.
- **Kiểm chứng thuộc tính** đưa ra kết luận mạnh hơn khi mệnh đề, giả thiết và phạm vi được xác định rõ; “không xác định” không được đánh đồng với “an toàn”.
- **Phân tích hỗ trợ tối ưu** dùng dữ liệu tương tự để tìm phép biến đổi giữ nguyên hành vi, không có nhiệm vụ tự sửa toàn bộ lỗi logic hay bảo mật.
- **CFG, luồng dữ liệu và diễn giải trừu tượng** là cơ sở chung của cả ba, còn AST/bytecode/IR quyết định cách tiếp cận chương trình.
- Trong quy trình Java, nên liên kết **cảnh báo → xác nhận đường đi → sửa và test → review → CI**, đồng thời để compiler/JVM chịu trách nhiệm cho các tối ưu hợp lệ theo ngữ nghĩa.

Nắm được khác biệt giữa **dấu hiệu nghi ngờ**, **thuộc tính đã được chứng minh trong một mô hình**, và **phép biến đổi ngữ nghĩa tương đương** sẽ giúp bạn chọn đúng công cụ, đặt đúng kỳ vọng và giải thích kết quả phân tích tĩnh một cách có trách nhiệm.
