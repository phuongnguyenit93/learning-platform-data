# Loại bỏ kiểm tra biên, cấp phát và khóa khi đủ điều kiện

## 1. Vì sao JIT có thể loại bỏ công việc mà chương trình vẫn đúng?

Một chương trình Java thường thực hiện nhiều thao tác bảo vệ để giữ đúng ngữ nghĩa: kiểm tra chỉ số trước khi truy cập array, cấp phát object để biểu diễn giá trị trung gian, hoặc lấy monitor khi đi vào khối synchronized. Những thao tác này có ý nghĩa ở mức ngôn ngữ, nhưng không phải lúc nào cũng cần tạo ra công việc máy riêng trong mọi lần thực thi.

Just-In-Time compiler (JIT) phân tích bytecode, profile runtime và các quan hệ dữ liệu để tìm những thao tác có thể chứng minh là dư thừa trong một phạm vi thực thi cụ thể. Nếu chứng minh được rằng việc bỏ thao tác không làm thay đổi kết quả, exception, thứ tự side effect, visibility hay hành vi đồng bộ mà chương trình được phép quan sát, compiler có thể loại bỏ nó.

Bài học này tập trung vào ba nhóm tối ưu:

- **Loại bỏ kiểm tra biên (bounds-check elimination):** bỏ kiểm tra chỉ số array khi compiler chứng minh chỉ số luôn nằm trong giới hạn.
- **Loại bỏ cấp phát (allocation elimination):** bỏ allocation vật lý khi object không thoát ra ngoài và có thể thay bằng các giá trị riêng lẻ; thường gắn với escape analysis và scalar replacement.
- **Loại bỏ khóa (lock elimination):** bỏ thao tác monitor khi compiler chứng minh object khóa không thể được thread khác quan sát hoặc tranh chấp.

Ba tối ưu này thường xuất hiện trong HotSpot C2 và có thể phối hợp với inlining, loop optimization, escape analysis và speculative optimization. Quyết định thực tế phụ thuộc phiên bản JDK, compiler tier, kiến trúc, profile, cấu hình và workload. Không có bảo đảm rằng một mẫu source cụ thể luôn được tối ưu giống nhau trên mọi JVM.

Nguyên tắc cần nhớ: **JIT tối ưu dựa trên bằng chứng và phải bảo toàn ngữ nghĩa Java.** Không nên tự xóa kiểm tra hoặc synchronization chỉ vì một lần chạy thử chưa cho thấy lỗi.

```mermaid
flowchart TD
    A["Java source / bytecode"] --> B["Profile và phân tích dữ liệu"]
    B --> C["Chứng minh điều kiện an toàn"]
    C --> D{"Có thể bỏ thao tác?"}
    D -->|Có| E["Sinh mã máy đã tối ưu"]
    D -->|Không| F["Giữ kiểm tra / allocation / monitor"]
    E --> G["Guard hoặc metadata nếu cần"]
    G --> H["Deoptimization khi giả định không còn đúng"]
```

## 2. Loại bỏ kiểm tra biên của array

### 2.1. Kiểm tra biên bảo vệ điều gì?

Java yêu cầu kiểm tra chỉ số khi truy cập array. Với array có độ dài `a.length`, chỉ số hợp lệ phải thỏa:

```text
0 <= index && index < a.length
```

Nếu điều kiện không đúng, JVM phải ném `ArrayIndexOutOfBoundsException`. Nếu reference array là `null`, hành vi phải là `NullPointerException`. Đây là ngữ nghĩa quan sát được của Java, không phải chi tiết tùy chọn.

Ví dụ:

```java
static int read(int[] values, int index) {
    return values[index];
}
```

Ở mức bytecode, truy cập phần tử int thường được biểu diễn bằng lệnh như `iaload`. Interpreter hoặc mã máy tương ứng phải đảm bảo kiểm tra null và bounds trước khi đọc dữ liệu.

Nếu một vòng lặp thực hiện hàng triệu lần truy cập array, kiểm tra biên có thể trở thành một phần chi phí đáng kể. JIT tìm cách chứng minh điều kiện hợp lệ từ cấu trúc vòng lặp và quan hệ giữa chỉ số với độ dài array.

### 2.2. Vòng lặp chuẩn giúp compiler chứng minh giới hạn

Ví dụ:

```java
static long sum(int[] values) {
    long total = 0;
    for (int i = 0; i < values.length; i++) {
        total += values[i];
    }
    return total;
}
```

Trong vòng lặp này:

- `i` bắt đầu từ 0.
- Mỗi vòng lặp tăng `i` lên 1.
- Điều kiện tiếp tục là `i < values.length`.
- `values.length` cố định đối với một array đã được tạo.
- Không có phép biến đổi chỉ số khác giữa điều kiện và truy cập.

JIT có thể chứng minh rằng mỗi lần thực hiện `values[i]`, chỉ số `i` nằm trong khoảng hợp lệ. Khi chứng minh được điều đó, compiler có thể loại bỏ kiểm tra biên lặp lại hoặc đưa kiểm tra cần thiết ra ngoài vòng lặp.

Không nên khẳng định mọi vòng lặp có hình dạng này chắc chắn không còn bounds check. Quyết định còn phụ thuộc compiler, tier, code shape, profile, các nhánh và cách bytecode được tối ưu. Nhưng đây là dạng vòng lặp thân thiện với range-check elimination.

### 2.3. Dùng bytecode để hiểu điểm xuất phát

Biên dịch và xem bytecode:

```bash
javac ArraySum.java
javap -c -l ArraySum
```

Bytecode của vòng lặp có thể chứa lệnh tải chỉ số, so sánh với length và truy cập array. Bytecode giúp nhận diện cấu trúc source mà compiler nhận được, nhưng không chứng minh mã máy cuối cùng vẫn giữ từng phép kiểm tra đó.

JIT tối ưu sau khi class được nạp và method đủ điều kiện biên dịch. Vì vậy, muốn biết kiểm tra còn tồn tại trong mã máy nóng hay không, cần quan sát compiled code bằng công cụ phù hợp, không chỉ đọc output `javap`.

### 2.4. Loop range check elimination và loop predication

HotSpot có thể phân tích vòng lặp để xác định miền giá trị của induction variable. Với vòng lặp tăng đều, compiler có thể suy ra khoảng giá trị mà chỉ số sẽ nhận trong suốt vòng lặp.

Một số tối ưu liên quan:

- **Range check elimination:** bỏ kiểm tra lặp lại khi miền chỉ số đã được chứng minh nằm trong bounds.
- **Loop predication:** đưa một số kiểm tra ra trước vòng lặp dưới dạng guard; nếu guard thành công, đường chạy bên trong có thể bỏ các kiểm tra tương ứng.
- **Loop optimization:** biến đổi vòng lặp để compiler nhìn rõ hơn quan hệ giữa induction variable, điều kiện thoát và truy cập array.

Nếu guard bên ngoài thất bại, JVM phải đi theo đường xử lý bảo toàn ngữ nghĩa, chẳng hạn dùng đường code tổng quát hơn hoặc deoptimize tùy dạng tối ưu. Không được giả định mọi bounds check đều bị xóa bằng một guard duy nhất; cách triển khai thay đổi theo trường hợp và phiên bản HotSpot.

### 2.5. Nhiều array cần chứng minh riêng

Ví dụ:

```java
static void add(int[] left, int[] right, int[] output) {
    for (int i = 0; i < left.length; i++) {
        output[i] = left[i] + right[i];
    }
}
```

Điều kiện `i < left.length` chỉ chứng minh truy cập `left[i]` hợp lệ. Nó không chứng minh `right[i]` hay `output[i]` hợp lệ, trừ khi compiler có đủ thông tin để chứng minh quan hệ độ dài của chúng.

Nếu API yêu cầu ba array có cùng độ dài, cần xác thực hợp đồng đó:

```java
static void addChecked(int[] left, int[] right, int[] output) {
    if (left == null || right == null || output == null) {
        throw new NullPointerException();
    }
    if (left.length != right.length || left.length != output.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    for (int i = 0; i < left.length; i++) {
        output[i] = left[i] + right[i];
    }
}
```

Việc kiểm tra đầu vào một lần làm rõ hợp đồng API. Sau đó JIT có thể tận dụng các quan hệ độ dài đã được chứng minh nếu implementation và optimizer nhận diện được chúng. Không được xóa kiểm tra độ dài chỉ vì workload hiện tại thường truyền array cùng kích thước.

Nếu API có ý nghĩa là xử lý phần giao nhau của các array, hãy dùng giới hạn nhỏ nhất:

```java
static void addCommonPrefix(int[] left, int[] right, int[] output) {
    int length = Math.min(left.length, Math.min(right.length, output.length));
    for (int i = 0; i < length; i++) {
        output[i] = left[i] + right[i];
    }
}
```

Cách này diễn đạt rõ rằng chỉ phần prefix chung được xử lý. JIT có thể tối ưu kiểm tra biên dựa trên giới hạn đó, nhưng kết quả tối ưu cần được đo trên runtime thực tế.

### 2.6. Chỉ số biến đổi và nguy cơ tràn số

Ví dụ:

```java
static int sumEveryOther(int[] values) {
    int total = 0;
    for (int i = 0; i < values.length; i += 2) {
        total += values[i];
    }
    return total;
}
```

Đây vẫn là một induction variable có thể phân tích. Nhưng với phép biến đổi phức tạp như `values[i * 2 + offset]`, compiler phải chứng minh cả giới hạn dưới, giới hạn trên và khả năng overflow của phép toán số nguyên.

Không được tự bỏ kiểm tra hoặc thay phép tính chỉ số bằng một biểu thức khác mà không kiểm tra overflow. Java integer arithmetic có thể tràn theo quy tắc của kiểu; phép nhân chỉ số có thể làm kết quả âm hoặc quay vòng nếu miền giá trị không được giới hạn.

### 2.7. Khi nào bounds check thường vẫn cần?

Compiler có thể không loại bỏ kiểm tra khi:

- Chỉ số đến từ dữ liệu tùy ý và không có guard hoặc range proof.
- Vòng lặp có nhiều nhánh làm miền giá trị khó chứng minh.
- Chỉ số bị sửa bởi method call hoặc phép tính phức tạp.
- Vòng lặp có bước nhảy hoặc điều kiện thoát không chuẩn.
- Nhiều array có length độc lập và không có quan hệ được chứng minh.
- Có overflow hoặc aliasing làm phân tích khó hơn.
- Method chưa đủ nóng để được biên dịch tối ưu.
- Compiler không áp dụng được phép biến đổi trong code shape hiện tại.

Giữ bounds check không phải lỗi. Nó là cách JVM bảo đảm exception xảy ra đúng theo ngữ nghĩa Java.

## 3. Loại bỏ cấp phát object

### 3.1. Escape analysis đánh giá object thoát đến đâu

Một object được tạo bằng `new` có thể được tham chiếu trong method, truyền sang method khác, lưu vào field hoặc trả về cho caller. JIT phân tích đường đi của reference để xác định object có thoát khỏi phạm vi mà compiler kiểm soát hay không.

Có thể phân loại khái quát:

- **No escape:** reference chỉ được sử dụng trong phạm vi method/compiled scope và không được công bố ra ngoài.
- **Arg escape:** reference được truyền sang method khác; khả năng tối ưu phụ thuộc compiler có inline hoặc phân tích được method nhận hay không.
- **Global escape:** reference được lưu vào field dùng chung, static field, cấu trúc toàn cục, trả ra ngoài hoặc được công bố cho thread khác.

Tên gọi và mức phân loại chi tiết có thể khác theo compiler. Ý nghĩa chính là compiler cần biết object có thể được quan sát từ đâu và trong bao lâu.

### 3.2. Scalar replacement

Nếu object không thoát và các thao tác trên object có thể được thay bằng thao tác trực tiếp trên field, JIT có thể dùng **scalar replacement**. Thay vì tạo object có header và field trên heap, compiler giữ từng field như giá trị riêng trong register hoặc stack slot khi cần.

Ví dụ:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int squaredDistance(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
```

Nếu object `Point` chỉ được tạo, đọc field và không thoát khỏi method, compiler có thể thay việc tạo object bằng hai giá trị số. Mã máy cuối cùng có thể chỉ tính trực tiếp từ `x` và `y`.

Điều này không có nghĩa JVM cấp phát object trên stack theo một quy tắc ngôn ngữ. Scalar replacement có thể khiến allocation vật lý biến mất hoàn toàn. Khái niệm “stack allocation” thường được dùng trong giải thích đơn giản nhưng không nên coi là mô tả chính xác cho mọi implementation HotSpot.

### 3.3. Inlining mở rộng phạm vi phân tích

Xét:

```java
static int calculate(int value) {
    return helper(new Point(value, value + 1));
}

static int helper(Point point) {
    return point.x + point.y;
}
```

Nếu compiler inline `helper` vào `calculate`, nó có thể nhìn thấy toàn bộ đường sử dụng của `Point`. Khi đó escape analysis có thêm thông tin để chứng minh object không thoát và có thể scalar-replace.

Nếu `helper` không được inline hoặc là method mà compiler không thể phân tích, object có thể bị xem là escape qua lời gọi đó và allocation có thể được giữ lại.

Đây là một lý do inlining có thể gián tiếp làm giảm allocation. Tối ưu không chỉ đến từ việc bỏ chi phí gọi method; nó còn mở rộng vùng code mà compiler có thể phân tích cùng lúc.

### 3.4. Object không escape nhưng vẫn không được scalar-replace

Không phải object nào không escape cũng chắc chắn được loại bỏ. Compiler có thể không tối ưu khi:

- Object có cấu trúc hoặc kích thước phức tạp.
- Có array hoặc field access mà optimizer không thể scalarize hiệu quả.
- Object identity cần được quan sát.
- Object được dùng trong cách thức không được hỗ trợ bởi phân tích hiện tại.
- Code chưa được biên dịch tối ưu hoặc budget compiler không đủ.
- Method không được inline và reference đi qua một ranh giới khó phân tích.

Vì vậy, escape analysis là điều kiện quan trọng nhưng không phải lời hứa rằng mọi allocation local sẽ biến mất.

### 3.5. Allocation elimination và object identity

Java object có identity. Các thao tác như so sánh reference bằng `==`, gọi `System.identityHashCode` hoặc dùng object làm monitor có thể khiến identity trở nên quan sát được.

JIT chỉ có thể loại bỏ allocation nếu vẫn bảo toàn các quan sát hợp lệ. Một object có thể được biểu diễn ảo trong compiled code và chỉ được materialize thành object thật khi cần, miễn là hành vi Java vẫn đúng.

Không nên dựa vào giả định rằng hai object có field giống nhau có thể thay thế cho nhau. `equals` và object identity là hai khái niệm khác nhau.

## 4. Loại bỏ khóa và tối ưu monitor

### 4.1. Vì sao synchronized có chi phí?

Một khối `synchronized` dùng intrinsic monitor gắn với object. JVM phải bảo đảm mutual exclusion và memory visibility theo Java Memory Model (JMM).

Ví dụ:

```java
synchronized (lock) {
    updateState();
}
```

Tùy tình huống và implementation, thao tác monitor có thể cần kiểm tra trạng thái lock, cập nhật header hoặc lock record, thực hiện atomic operation, đi vào runtime slow path nếu tranh chấp và phối hợp với scheduler khi thread phải chờ.

Không phải mỗi lần vào synchronized đều dẫn đến syscall hoặc context switch. HotSpot có các đường tối ưu cho uncontended locking; chi phí thực tế phụ thuộc trạng thái monitor, phiên bản JDK, kiến trúc và mức tranh chấp.

### 4.2. Lock elimination khi object khóa không escape

Nếu JIT chứng minh object được dùng làm monitor chỉ tồn tại trong phạm vi một thread và không thể được thread khác lấy reference, lock có thể không cần thiết để bảo vệ mutual exclusion.

Ví dụ:

```java
static int compute(int value) {
    Object lock = new Object();

    synchronized (lock) {
        return value * 2;
    }
}
```

Object `lock` mới tạo chỉ được dùng trong method và không được công bố. Nếu compiler chứng minh không có thread nào khác có thể truy cập cùng monitor, việc lấy khóa không tạo thêm bảo vệ quan sát được. JIT có thể loại bỏ allocation của lock và cả thao tác monitor tương ứng.

Đây là ví dụ khái niệm. Cần profile và kiểm tra mã máy để biết một JDK cụ thể có thực hiện tối ưu hay không.

### 4.3. Escape analysis liên hệ với lock elimination

Escape analysis không chỉ phục vụ scalar replacement. Nó còn giúp compiler biết monitor object có thể bị thread khác quan sát hay không.

Nếu object không escape, compiler có thể suy ra:

- Không có thread khác giữ cùng reference để tranh chấp monitor.
- Không có giao tiếp đồng bộ nào thông qua monitor đó.
- Các thao tác khóa/mở khóa có thể không cần thiết cho hành vi quan sát được của chương trình.

Nếu object được lưu vào static field, field dùng chung, collection chia sẻ hoặc truyền sang thread khác, compiler không thể dựa vào giả định thread-confined đơn giản đó.

### 4.4. Lock coarsening

Một tối ưu khác là **lock coarsening**: gộp các vùng synchronized liền kề trên cùng monitor để giảm số lần vào/ra monitor.

Ví dụ source:

```java
synchronized (lock) {
    updateA();
}

synchronized (lock) {
    updateB();
}
```

Nếu không có hành động quan sát được nào yêu cầu nhả monitor ở giữa hai vùng và compiler chứng minh có thể bảo toàn thứ tự, JIT có thể gộp chúng thành một vùng đồng bộ lớn hơn:

```java
synchronized (lock) {
    updateA();
    updateB();
}
```

Đây là minh họa ý tưởng, không phải phép refactor source luôn tương đương trong mọi trường hợp. Trong chương trình Java, một thread khác có thể chen vào giữa hai vùng synchronized ban đầu. Nếu hành vi đó có thể quan sát được hoặc cần thiết, compiler không được gộp hai vùng làm thay đổi kết quả.

Lock coarsening là quyết định compiler tại runtime; không tự sửa code source dựa trên ví dụ đơn giản.

### 4.5. Lock elimination khác lock coarsening

| Tối ưu | Việc compiler làm | Điều kiện khái quát |
|---|---|---|
| Lock elimination | Bỏ hẳn monitor enter/exit | Monitor không thể bị thread khác quan sát/tranh chấp và việc bỏ không làm thay đổi hành vi |
| Lock coarsening | Gộp nhiều vùng khóa thành vùng lớn hơn | Có thể kéo dài vùng khóa mà không làm thay đổi hành vi đồng bộ quan sát được |
| Fast/lightweight locking | Giảm chi phí thực hiện thao tác lock còn cần thiết | Phụ thuộc cơ chế lock của phiên bản JVM; không đồng nghĩa loại bỏ khóa |

Tên gọi và cơ chế locking thay đổi giữa các phiên bản HotSpot. Không nên giả định mọi JDK hiện đại đều dùng cùng một cơ chế như biased locking của các bản JDK cũ.

### 4.6. Không xóa synchronized bằng tay nếu lock có ý nghĩa

Một monitor có thể cung cấp hai thuộc tính quan trọng:

- **Mutual exclusion:** chỉ một thread tại một thời điểm được vào vùng bảo vệ cùng monitor.
- **Happens-before:** unlock trên monitor happens-before lần lock tiếp theo trên cùng monitor.

Nếu nhiều thread thật sự chia sẻ state, bỏ synchronized có thể tạo data race, visibility bug hoặc corruption. JIT chỉ loại bỏ monitor khi đã chứng minh những hiệu ứng đồng bộ đó không thể được quan sát hoặc không cần thiết trong compiled scope.

Không thay synchronized bằng biến boolean thông thường hoặc giả định “chỉ có một thread trong thực tế” nếu hợp đồng chương trình không bảo đảm điều đó.

## 5. Ba tối ưu có thể phối hợp như thế nào?

Một đoạn code có thể chứa cả kiểm tra biên, allocation và synchronization:

```java
static int process(int[] input, int index) {
    Result result = new Result();

    synchronized (result) {
        if (index >= 0 && index < input.length) {
            result.value = input[index];
        }
    }

    return result.value;
}
```

Nếu object `result` không thoát khỏi method, JIT có thể có cơ hội:

- Scalar-replace object `Result` nếu chỉ có field primitive và identity không cần quan sát.
- Loại bỏ monitor trên object thread-confined.
- Tối ưu kiểm tra biên nếu đã có điều kiện chứng minh chỉ số hợp lệ.

Tuy nhiên, các tối ưu không độc lập hoàn toàn. Nếu object bị loại bỏ bằng scalar replacement, monitor trên object đó có thể cũng được loại bỏ. Nếu method được inline, compiler có thể nhìn thấy điều kiện index và đường sử dụng object. Một quyết định tối ưu có thể mở ra cơ hội cho quyết định khác.

Không thể kết luận source ở trên chắc chắn mất cả ba thao tác. Kết quả phụ thuộc code thực tế, JIT tier, profile và compiler.

## 6. Speculative optimization, guard và deoptimization

### 6.1. Tối ưu dựa trên giả định có kiểm soát

JIT có thể dùng profile để đưa ra giả định về kiểu dữ liệu, nhánh, class hierarchy hoặc tần suất đường chạy. Với một số tối ưu, compiler tạo guard để kiểm tra giả định tại runtime.

Nếu guard đúng, chương trình chạy đường mã nhanh. Nếu guard sai, JVM phải chuyển sang đường tổng quát hoặc deoptimize compiled activation để tiếp tục theo trạng thái Java hợp lệ.

Ví dụ, một call site ban đầu chỉ nhận một implementation có thể được inline dựa trên type profile. Khi implementation mới xuất hiện, guard có thể thất bại và runtime xử lý đường dispatch khác.

Đối với bounds check, compiler cũng có thể dùng guard hoặc loop predication trong một số phép biến đổi. Nhưng không phải mọi bounds-check elimination đều là speculative optimization; nhiều trường hợp được chứng minh hoàn toàn từ cấu trúc vòng lặp và range analysis.

### 6.2. Deoptimization khôi phục trạng thái chương trình

Khi compiled code không còn phù hợp với giả định, JVM có thể:

1. Xác định điểm deoptimization hoặc uncommon trap.
2. Đọc metadata của compiled code.
3. Khôi phục logical method và bytecode index.
4. Tái tạo local variable, operand stack, monitor và object cần thiết.
5. Tiếp tục ở interpreter hoặc một đường compiled khác.

Deoptimization không phải chạy lại method từ đầu. Runtime phải tiếp tục từ trạng thái tương ứng để không lặp side effect.

### 6.3. Object bị scalar-replace có thể được materialize

Nếu JIT loại bỏ allocation của object, nhưng sau đó cần khôi phục trạng thái Java tại điểm deoptimization, runtime có thể cần materialize object. Metadata của compiled code mô tả field và giá trị để dựng lại object ảo.

Vì vậy, việc không thấy object trong heap ở một thời điểm không có nghĩa object không tồn tại theo ngữ nghĩa chương trình. Nó có thể được biểu diễn bằng scalar values trong compiled code và chỉ được tạo vật lý khi cần quan sát hoặc deoptimization.

### 6.4. Deoptimization không phải dấu hiệu tự thân của lỗi

Deoptimization là cơ chế bình thường của runtime. Một số lần deopt có thể là hệ quả tự nhiên của speculative optimization. Chỉ khi deopt xảy ra quá thường xuyên và ảnh hưởng đáng kể đến hiệu năng mới cần điều tra thêm.

Cần phân biệt:

- Một deoptimization đơn lẻ sau khi profile thay đổi.
- Deoptimization lặp đi lặp lại do workload thay đổi liên tục.
- Compiler không thể tối ưu vì profile không ổn định.
- Lỗi logic hoặc exception thực tế của ứng dụng.

Không nên tắt JIT hoặc thay đổi flags chỉ vì thấy một thông báo deoptimization trong log.

## 7. Những điều kiện khiến compiler không thể bỏ thao tác

### 7.1. Bounds check

Compiler cần chứng minh chỉ số hợp lệ trên mọi đường chạy đã được tối ưu. Nếu chỉ số phụ thuộc input không giới hạn, array length khác nhau hoặc phép tính có thể overflow, check phải được giữ lại hoặc được thay bằng guard bảo toàn semantics.

### 7.2. Allocation

Allocation thường phải được giữ khi object escape, identity quan sát được hoặc compiler không thể scalar-replace. Các trường hợp phổ biến:

- Trả object ra khỏi method.
- Lưu reference vào field dùng chung hoặc static field.
- Đưa object vào collection/queue được thread khác truy cập.
- Truyền object sang native code hoặc API mà compiler không thể phân tích.
- Dùng object identity theo cách cần object vật lý.
- Object graph hoặc array quá phức tạp để scalar replacement.

### 7.3. Lock

Monitor thường phải được giữ khi object khóa có thể được nhiều thread cùng truy cập hoặc khi synchronization tạo ra visibility cần thiết.

Các dấu hiệu compiler khó loại bỏ lock:

- Monitor reference được chia sẻ.
- Lock bảo vệ field mutable được nhiều thread truy cập.
- Vùng synchronized chứa wait/notify hoặc tương tác monitor có thể quan sát.
- Lock ordering và thứ tự nhả khóa ảnh hưởng hành vi.
- Object identity/monitor state được quan sát ở nơi khác.

Các điều kiện cụ thể phụ thuộc implementation và tối ưu được áp dụng. Không nên dùng danh sách này như quy tắc thay thế phân tích JMM.

## 8. Đo lường và quan sát tối ưu của JIT

### 8.1. Bắt đầu bằng benchmark đúng cách

Không nên so sánh hai đoạn code bằng cách gọi mỗi đoạn một lần rồi đo System.currentTimeMillis(). JIT cần warmup, profile ổn định và workload đại diện.

Dùng JMH khi cần microbenchmark:

- Đưa workload vào benchmark method.
- Cho phép warmup và nhiều measurement iteration.
- Tránh dead-code elimination bằng cách tiêu thụ kết quả đúng cách.
- Dùng fork để tách JVM state giữa các trường hợp.
- Đo nhiều lần và báo cả độ biến động.
- Giữ input distribution giống workload thật.

Không dùng benchmark để chứng minh correctness. Trước tiên cần xác nhận hai implementation có cùng kết quả và cùng exception behavior.

### 8.2. Xem compilation và inlining trên HotSpot

Có thể bật diagnostic output:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
```

- `PrintCompilation` hiển thị method được biên dịch.
- `PrintInlining` hiển thị quyết định inline tại call site.
- `UnlockDiagnosticVMOptions` mở nhóm tùy chọn chẩn đoán.

Các flag này là tùy chọn HotSpot và output có thể lớn, ảnh hưởng timing. Chúng không trực tiếp liệt kê mọi bounds check, allocation hoặc monitor đã bị loại bỏ.

### 8.3. Log compiler để phân tích sâu hơn

HotSpot có thể ghi compiler log bằng tùy chọn:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation -XX:LogFile=jit.xml -jar app.jar
```

Có thể dùng JITWatch hoặc công cụ tương thích để phân tích XML compilation log, xem method được biên dịch, inlining và một số thông tin tối ưu. Chi tiết log thay đổi theo JDK và compiler; không nên viết script phụ thuộc vào một schema không được bảo đảm.

Để xác nhận assembly, có thể dùng profiler hỗ trợ disassembly như JMH perfasm trong môi trường phù hợp. Việc đọc assembly cần biết kiến trúc CPU, compiler và mapping từ native code về source/bytecode.

### 8.4. JFR và profiler

JFR có thể cung cấp bối cảnh về allocation, lock contention, execution samples và GC. Tùy JDK và cấu hình, có thể xem các event như:

- `jdk.ObjectAllocationSample`.
- `jdk.JavaMonitorEnter`.
- `jdk.ExecutionSample`.
- Các event GC và compilation được runtime hỗ trợ.

Bắt đầu recording:

```bash
jcmd <pid> JFR.start name=optimization settings=profile duration=60s filename=optimization.jfr
```

Xem tổng quan:

```bash
jfr summary optimization.jfr
```

JFR allocation sample là dữ liệu lấy mẫu, không phải phép đếm chính xác từng allocation. Monitor-enter event thường giúp tìm contention; nếu lock đã được loại bỏ thì event tương ứng có thể không xuất hiện vì không còn monitor operation vật lý. JFR không cung cấp một event portable ghi lại từng bounds check bị xóa.

### 8.5. Xem bytecode và mã máy là hai cấp quan sát khác nhau

Lệnh `javap -c` cho biết bytecode trước JIT. Compiler log cho biết quá trình biên dịch và một số quyết định tối ưu. Assembly/profiler cho biết mã máy thực tế được thực thi tại một thời điểm.

Ba loại bằng chứng này trả lời ba câu hỏi khác nhau:

| Công cụ | Quan sát | Giới hạn |
|---|---|---|
| `javap -c` | Bytecode do compiler Java sinh | Không thể hiện tối ưu JIT runtime |
| Compilation log | Method compile, tier, inlining và compiler decisions được log | Không phải lúc nào cũng giải thích mọi tối ưu |
| JFR/profiler | Allocation, lock contention, samples và runtime behavior | Sampling không ghi mọi instruction |
| Assembly/perfasm | Native instructions của compiled code | Cần mapping và hiểu kiến trúc |
| Benchmark | Hiệu năng trên workload đo | Không chứng minh code path hoặc correctness |

## 9. Ví dụ thực hành tổng hợp

### 9.1. Vòng lặp truy cập array

Tạo một benchmark có vòng lặp chuẩn:

```java
public final class ArrayKernel {
    public static long sum(int[] values) {
        long total = 0;
        for (int i = 0; i < values.length; i++) {
            total += values[i];
        }
        return total;
    }
}
```

Kiểm tra:

1. Dùng `javap -c -l` để hiểu bytecode.
2. Dùng JMH để warmup và đo nhiều iteration.
3. Dùng compiler diagnostics hoặc perfasm nếu cần kiểm tra bounds check trong compiled code.
4. Thử workload với nhiều kích thước array và phân bố dữ liệu khác nhau.
5. So sánh kết quả với implementation có kiểm tra rõ ràng để xác nhận semantics.

Không xóa điều kiện kiểm tra trong source chỉ để benchmark nhanh hơn. JIT có thể tự loại bỏ check nếu chứng minh được.

### 9.2. Object tạm thời có thể scalar-replace

Ví dụ:

```java
final class Pair {
    final int first;
    final int second;

    Pair(int first, int second) {
        this.first = first;
        this.second = second;
    }
}

public final class PairKernel {
    public static int combine(int value) {
        Pair pair = new Pair(value, value + 1);
        return pair.first * 31 + pair.second;
    }
}
```

Object `Pair` không được trả ra ngoài, lưu vào field hoặc truyền sang thread khác. Nếu method đủ nóng và compiler tối ưu được, allocation có thể bị scalar-replace.

Để kiểm tra:

- Đo allocation bằng JFR hoặc allocation profiler.
- Chạy cùng workload ở JVM đã warmup.
- Xem compilation log nếu cần xác nhận method đã được compile.
- So sánh với biến thể thực sự làm object escape, chẳng hạn lưu vào collection được giữ bên ngoài.

Kết quả có thể thay đổi nếu thêm logging, debug hook hoặc method call khiến object escape.

### 9.3. Monitor trên object local

Ví dụ:

```java
public final class LocalLockKernel {
    public static int calculate(int value) {
        Object lock = new Object();
        int result;

        synchronized (lock) {
            result = value * 2;
        }

        return result;
    }
}
```

Nếu lock object không escape, JIT có thể loại bỏ allocation và monitor. Để so sánh, tạo biến thể chia sẻ cùng một lock qua field và nhiều thread. Khi monitor thật sự được chia sẻ, compiler không thể giả định không có contention.

Không dùng biến thể local-lock làm mẫu để bỏ synchronization trong code bảo vệ state dùng chung.

### 9.4. Phân biệt tối ưu với thay đổi workload

Khi benchmark, hãy giữ nguyên:

- Kích thước và phân bố input.
- Số thread và mức concurrency.
- Tỷ lệ cache hit/miss nếu có.
- Số lần gọi và thời gian warmup.
- JDK, flags, collector và phần cứng.

Một biến thể nhanh hơn có thể do workload vô tình dễ hơn, code path khác hoặc JIT chưa warmup như nhau. Cần lặp lại và kiểm tra profile trước khi kết luận.

## 10. Những lỗi tối ưu thủ công cần tránh

### 10.1. Xóa bounds check hoặc validation của API

Nếu API cần ném exception khi index sai hoặc array length không hợp lệ, xóa validation sẽ thay đổi hợp đồng. Hãy viết điều kiện đúng và để JIT tối ưu phần check lặp lại khi có thể.

### 10.2. Dùng object pool không cần thiết

Object pool có thể giữ object sống lâu, tăng live set, thêm synchronization và làm giảm hiệu quả của generational GC. Với object nhỏ, allocation bằng TLAB có thể rẻ hơn việc lấy object từ pool.

Chỉ dùng pool khi đo được allocation cụ thể là bottleneck, object có chi phí khởi tạo lớn hoặc có yêu cầu tài nguyên đặc biệt, và lợi ích vượt chi phí quản lý vòng đời.

### 10.3. Bỏ synchronized vì benchmark đơn luồng nhanh hơn

Benchmark đơn luồng không đo được mutual exclusion và visibility cần thiết trong môi trường đa luồng. Nếu bỏ lock bảo vệ state dùng chung, lỗi có thể chỉ xuất hiện dưới tải hoặc trên kiến trúc khác.

Hãy xác định invariant, thread ownership và quan hệ happens-before trước khi thay synchronization.

### 10.4. Viết lại source để bắt chước assembly

Source code dễ đọc và diễn đạt invariant rõ thường giúp compiler tối ưu tốt hơn. Viết thủ công các mẹo bitwise, index arithmetic hoặc biến phụ không có bằng chứng có thể khiến code khó hiểu và cản trở optimizer.

Chỉ giữ micro-optimization khi benchmark đại diện cho workload chứng minh có lợi ích ổn định và correctness được xác nhận.

### 10.5. Dùng -Xint để kết luận về tối ưu JIT

`-Xint` chạy bytecode bằng interpreter và thay đổi timing, allocation behavior quan sát được, scheduling và profile. Đây là chế độ đối chiếu, không phải mô hình production tương đương nhưng thiếu JIT.

Khi so sánh JIT và interpreter, phải giữ input và logic giống nhau, đồng thời hiểu rằng hiệu năng và concurrency behavior có thể thay đổi.

## 11. Quy trình quyết định có nên tối ưu hay không

1. **Xác định bottleneck:** CPU cao, allocation rate cao, GC dày hay lock contention? Dùng JFR, profiler và metric phù hợp.
2. **Tìm code path nóng:** xác định method, call site, loop, object hoặc monitor liên quan.
3. **Đọc semantics:** kiểm tra exception, null behavior, array bounds, object identity, side effect và happens-before.
4. **Tạo baseline:** dùng workload đại diện, warmup đúng, nhiều lần đo và lưu JDK/flags/phần cứng.
5. **Kiểm tra cơ hội JIT:** xem bytecode, compilation log, allocation profile, monitor events hoặc assembly nếu cần.
6. **Chỉ sửa source khi cần:** làm invariant rõ hơn, giảm object trung gian hoặc điều chỉnh cấu trúc loop mà không đổi hợp đồng.
7. **Đo lại:** so sánh throughput, latency, CPU, allocation, GC và contention.
8. **Kiểm tra correctness đa luồng:** đặc biệt khi thay đổi synchronization hoặc chia sẻ object.
9. **Ghi lại giới hạn:** tối ưu phụ thuộc JDK/compiler và workload; xác nhận lại sau khi nâng cấp runtime.

## 12. Bảng tổng hợp ba nhóm tối ưu

| Nhóm | Bằng chứng JIT cần | Tác động có thể đạt được | Điều cần giữ đúng |
|---|---|---|---|
| Bounds-check elimination | Chứng minh miền index hợp lệ hoặc guard bảo đảm điều kiện | Ít phép kiểm tra trong vòng lặp nóng | Exception và array access semantics |
| Allocation elimination | Object không escape và có thể scalar-replace | Giảm heap allocation, GC pressure và object header traffic | Object identity, field value và side effect |
| Lock elimination | Monitor object không thể bị thread khác quan sát/tranh chấp | Bỏ monitor enter/exit và có thể bỏ allocation lock object | Mutual exclusion và happens-before |
| Lock coarsening | Có thể gộp vùng khóa mà không đổi hành vi quan sát | Giảm số lần vào/ra monitor | Thứ tự nhả khóa và cơ hội thread khác chen vào |

## 13. Ghi nhớ

JIT có thể loại bỏ bounds check khi chứng minh chỉ số array luôn hợp lệ, loại bỏ allocation khi object không escape và có thể scalar-replace, hoặc loại bỏ monitor khi lock object không thể được thread khác quan sát. Inlining, range analysis, escape analysis và loop optimization thường tạo thêm cơ hội cho các quyết định này.

Những tối ưu đó không phải giấy phép xóa validation hay synchronization trong source. Java yêu cầu giữ nguyên exception behavior, object identity, side effect và quan hệ happens-before. Khi compiler không chứng minh được điều kiện, nó phải giữ thao tác hoặc dùng guard/đường xử lý tổng quát phù hợp.

Để xác nhận lợi ích, hãy đo trên JDK và workload thực tế. `javap` giúp hiểu bytecode; compiler log cho biết compilation và inlining; JFR/profiler cho thấy allocation và contention; assembly giúp xác nhận native code. Kết luận tối ưu phải dựa trên correctness cùng số liệu throughput, latency, allocation, GC và CPU.
