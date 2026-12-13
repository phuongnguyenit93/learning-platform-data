# Vector hóa tự động và giới hạn phụ thuộc vào JIT

Một vòng lặp Java có thể trông như đang xử lý từng phần tử một, nhưng CPU hiện đại đôi khi thực thi nó bằng các lệnh **SIMD** (*Single Instruction, Multiple Data*): một lệnh áp dụng cùng phép toán lên nhiều giá trị. Thay vì cộng từng cặp số thực, CPU có thể cộng nhiều cặp trong một thanh ghi vector. Trình biên dịch JIT có thể tự nhận ra mẫu phù hợp và sinh mã vector mà lập trình viên không cần viết lệnh SIMD trực tiếp.

Tuy vậy, **không phải vòng lặp nào cũng được vector hóa**. Kết quả phụ thuộc dạng phép tính, phụ thuộc dữ liệu giữa các lượt, khả năng phân tích của compiler, mức độ nóng của phương thức, JDK/JVM, kiến trúc CPU và workload. Vòng lặp ngắn gọn hay việc dùng mảng primitive không tự bảo đảm SIMD hoặc tốc độ cao hơn.

Bài thuộc chương **Vòng lặp và SIMD** của module `DATA_ORIENTED_PROGRAMMING`. Tư duy lập trình lấy dữ liệu làm trung tâm giúp làm rõ hợp đồng, giảm trạng thái biến đổi chia sẻ và tách xử lý khỏi mô hình dữ liệu. Khi đã có phép biến đổi độc lập trên dữ liệu rõ ràng, ta có thể xem xét bố trí bộ nhớ, tính cục bộ, xử lý theo lô và SIMD để cân nhắc giữa thiết kế dễ hiểu và hiệu năng.

Sau bài học, bạn có thể:

1. Phân biệt vector hóa tự động, SIMD tường minh và chạy đa luồng.
2. Nhận diện vòng lặp có lượt độc lập, phụ thuộc vòng lặp và phép giảm (*reduction*).
3. Hiểu vai trò của JIT, HotSpot C2 và cơ chế SuperWord ở mức khái niệm.
4. Nhận diện giới hạn do nhánh, truy cập gián tiếp, aliasing, tail và ngữ nghĩa số thực.
5. Viết ví dụ Java 17 với vòng lặp scalar và Vector API incubator, xử lý phần tử dư đúng cách.
6. Thiết kế benchmark JMH và kiểm tra mã máy khi cần, không suy luận SIMD chỉ từ cú pháp.

## 1. SIMD là gì?

Trong xử lý scalar, một phép cộng nhận hai giá trị và tạo một giá trị:

```text
a0 + b0 -> c0
```

Trong xử lý vector, một lệnh có thể áp dụng cùng phép cộng lên nhiều lane:

```text
[a0, a1, a2, a3] + [b0, b1, b2, b3]
                  |
                  v
          [c0, c1, c2, c3]
```

Mỗi lane là một vị trí dữ liệu trong vector. Một vector có thể chứa nhiều số nguyên hoặc số thực tùy độ rộng thanh ghi và kiểu phần tử. Số lane phụ thuộc phần cứng và kiểu dữ liệu; không có một con số cố định đúng cho mọi máy.

```mermaid
flowchart LR
    subgraph Scalar["Scalar"]
      S1["a0 + b0"] --> S2["c0"]
      S3["a1 + b1"] --> S4["c1"]
      S5["a2 + b2"] --> S6["c2"]
      S7["a3 + b3"] --> S8["c3"]
    end
    subgraph Vector["SIMD vector"]
      V1["[a0,a1,a2,a3] + [b0,b1,b2,b3]"] --> V2["[c0,c1,c2,c3]"]
    end
```

### 1.1. SIMD không đồng nghĩa với đa luồng

| Cách thực thi | Cách chia công việc | Ví dụ |
| --- | --- | --- |
| Scalar | Một phép toán trên một giá trị tại một thời điểm | `out[i] = a[i] + b[i]` |
| SIMD | Một lệnh xử lý nhiều lane dữ liệu | Cộng nhiều phần tử tùy vector width. |
| Multithreading | Nhiều luồng thực hiện các phần công việc khác nhau | Chia mảng thành các đoạn cho nhiều thread. |
| SIMD + multithreading | Mỗi thread xử lý một đoạn bằng lệnh vector | Nhiều core, mỗi core tính nhiều phần tử mỗi lượt. |

SIMD không tự tạo thread mới, không giải quyết race condition và không thay thế scheduler. Nó khai thác **song song ở mức dữ liệu trong một luồng thực thi**. Khi dùng thêm nhiều thread, cần quản lý partition, quyền sở hữu mảng, đồng bộ và băng thông bộ nhớ.

### 1.2. Khi nào SIMD có cơ hội hữu ích?

SIMD phù hợp hơn với phép tính áp dụng cùng một công thức lên nhiều phần tử, các lượt lặp không phụ thuộc kết quả của lượt trước, dữ liệu có thể đọc/ghi theo mẫu liên tục và kiểu phép toán được phần cứng hỗ trợ. Ví dụ: cộng hai mảng, nhân từng phần tử với hệ số, chuẩn hóa giá trị số hoặc cập nhật vị trí của nhiều thực thể.

SIMD thường ít hữu ích hơn khi mỗi phần tử cần gọi dịch vụ, tra cứu cấu trúc dữ liệu ngẫu nhiên hoặc phụ thuộc kết quả của phần tử trước. Chi phí chuẩn bị/chuyển đổi dữ liệu cũng có thể lớn hơn phần thời gian tiết kiệm được.

## 2. Vector hóa tự động trên JVM diễn ra thế nào?

Trong Java, mã nguồn được biên dịch thành bytecode. JVM có thể diễn giải bytecode hoặc biên dịch phương thức nóng thành mã máy. HotSpot có compiler C1/C2 và chế độ biên dịch theo tầng (*tiered compilation*); phương thức thường trải qua các giai đoạn thu thập thông tin và tối ưu khi đủ nóng.

```mermaid
flowchart TD
    A["Java source"] --> B["Bytecode"]
    B --> C["Interpreter / compiler mức thấp"]
    C --> D["Thu thập profile khi chạy"]
    D --> E["JIT compiler tối ưu phương thức nóng"]
    E --> F["Phân tích vòng lặp và phụ thuộc"]
    F --> G{"Có mẫu phù hợp?"}
    G -->|"Có"| H["Có thể phát lệnh vector / SIMD"]
    G -->|"Không"| I["Mã scalar hoặc chiến lược khác"]
    H --> J["CPU thực thi mã máy"]
    I --> J
```

**HotSpot C2** có các tối ưu vòng lặp, trong đó có cơ chế thường gọi là **SuperWord** để tìm những phép toán độc lập có thể đóng gói thành thao tác vector. Compiler có thể nhóm phép toán tương tự trên các phần tử lân cận và chọn lệnh phù hợp với CPU đang chạy.

Đây là **chi tiết triển khai của JVM**, không phải cam kết của đặc tả Java. JVM khác, phiên bản JDK khác hoặc workload khác có thể tạo mã khác. Cũng có trường hợp phương thức chưa đủ nóng để C2 biên dịch khi phép đo bắt đầu.

### 2.1. Vì sao JIT cần chạy trước khi tối ưu?

JIT thu thập thông tin về phương thức được gọi thường xuyên, nhánh thường xảy ra, kiểu thực tế tại điểm gọi đa hình và vòng lặp có đủ nóng để đầu tư tối ưu hay không. Vì vậy, đo ngay lần gọi đầu tiên thường phản ánh startup/interpreter hoặc mã chưa được tối ưu đầy đủ. Benchmark JVM cần warmup có kiểm soát.

### 2.2. JIT không biết hợp đồng nghiệp vụ

Compiler không biết `quantity` là số sản phẩm không âm, `priceVnd` là tiền phải giữ chính xác, hai cột SoA có cùng khóa dòng hay entity phải được cập nhật đúng một lần mỗi frame. Đó là hợp đồng do ứng dụng định nghĩa. Không được bỏ validation hoặc đổi kiểu số chỉ để compiler dễ vector hóa.

## 3. Vòng lặp dễ vector hóa và vòng lặp khó vector hóa

### 3.1. Các lượt lặp độc lập

```java
static void add(float[] a, float[] b, float[] out) {
    if (a.length != b.length || a.length != out.length) {
        throw new IllegalArgumentException("Các mảng phải cùng độ dài");
    }
    for (int i = 0; i < a.length; i++) {
        out[i] = a[i] + b[i];
    }
}
```

Mỗi lượt chỉ đọc `a[i]`, `b[i]` và ghi `out[i]`; không có lượt nào cần kết quả của lượt trước. Đây là dạng vòng lặp **có cơ hội** vector hóa: phần tử primitive, địa chỉ tính theo chỉ số, phép toán đơn giản và luồng dữ liệu tuần tự.

Ví dụ khác:

```java
for (int i = 0; i < values.length; i++) {
    values[i] = values[i] * scale + bias;
}
```

Mỗi giá trị được xử lý độc lập. Tuy nhiên, kết luận JIT sẽ phát SIMD còn phụ thuộc phép nhân/cộng, ngữ nghĩa dấu phẩy động, aliasing, bounds checks và kiến trúc CPU.

### 3.2. Phụ thuộc vòng lặp (*loop-carried dependency*)

```java
int state = 1;
for (int i = 0; i < input.length; i++) {
    state = state * 31 + input[i];
}
```

Giá trị `state` của lượt `i+1` phụ thuộc kết quả lượt `i`. Không thể đơn giản tính các lượt độc lập bằng cách đóng gói nhiều phép nhân/cộng rồi ghép tùy ý, vì thứ tự phép biến đổi là một phần của kết quả. Một số thuật toán có thể được biến đổi toán học để tách thành phần độc lập, nhưng phải chứng minh tính tương đương.

### 3.3. Reduction: tổng, min, max

```java
long total = 0L;
for (int i = 0; i < values.length; i++) {
    total += values[i];
}
```

Đây là phép **reduction**: nhiều phần tử đóng góp vào một kết quả. Một cách vector hóa là tính tổng từng lane rồi kết hợp các lane. Khả năng tự động thực hiện tùy compiler và kiểu dữ liệu; reduction không giống vòng lặp element-wise độc lập.

Với số nguyên, Java định nghĩa overflow của `int`/`long` theo phép toán có wraparound. Nếu nghiệp vụ yêu cầu không tràn, cần dùng phép kiểm tra như `Math.addExact` và giữ đúng chính sách khi thay cách tính.

Với `float` và `double`, **thứ tự cộng ảnh hưởng kết quả làm tròn**. Java 17 áp dụng strict floating-point semantics cho mọi biểu thức. Nếu vector reduction cộng theo nhóm khác với thứ tự scalar tuần tự, kết quả có thể khác ở bit cuối. Chỉ chấp nhận nếu hợp đồng cho phép sai số; nếu cần kết quả bitwise giống thứ tự tuần tự, không được tùy tiện đổi thứ tự reduction.

### 3.4. Nhánh và điều kiện theo từng phần tử

```java
for (int i = 0; i < values.length; i++) {
    if (values[i] > threshold) {
        output[i] = values[i] * 2;
    } else {
        output[i] = 0;
    }
}
```

Nhánh phụ thuộc dữ liệu có thể làm vector hóa khó hơn, nhưng không phải luôn bất khả thi. Vector API có **mask** để chọn lane thỏa điều kiện; compiler cũng có thể chuyển một số nhánh thành phép chọn. Hiệu quả phụ thuộc phân bố dữ liệu, CPU và mã máy.

### 3.5. Truy cập gián tiếp và gather

```java
for (int i = 0; i < indices.length; i++) {
    output[i] = values[indices[i]] * scale;
}
```

Địa chỉ đọc phụ thuộc `indices[i]`. Nếu index gần ngẫu nhiên, dữ liệu có thể nằm ở nhiều cache line; compiler khó tạo một tải liên tục đơn giản. Một số kiến trúc có lệnh gather, nhưng chi phí và hỗ trợ phụ thuộc CPU/JVM. Không thể suy rằng cứ dùng Vector API là truy cập gián tiếp sẽ rẻ.

## 4. Những điều kiện khiến JIT khó vector hóa

| Yếu tố | Vì sao gây khó | Hướng xem xét |
| --- | --- | --- |
| Phụ thuộc giữa các lượt | Giá trị lượt sau cần kết quả lượt trước | Tìm phép biến đổi độc lập có thể chứng minh hoặc giữ scalar. |
| Truy cập pointer/gather | Địa chỉ dữ liệu khó dự đoán, cache miss | Tổ chức dữ liệu liên tục, SoA hoặc index phù hợp nếu workload cho phép. |
| Nhánh phức tạp | Các lane có thể cần đường xử lý khác nhau | Đo phân bố nhánh; cân nhắc mask hoặc tách nhóm dữ liệu. |
| Lời gọi method không inline | Compiler khó nhìn xuyên qua thân hàm | Đơn giản hóa đường nóng khi profiler chứng minh cần; không ép inline tùy tiện. |
| Kiểu dữ liệu không phù hợp | Phép toán hoặc chuyển đổi không có dạng vector hiệu quả | Chọn kiểu đúng nghiệp vụ trước; đo từng kiểu. |
| Bounds checks/loop shape phức tạp | Compiler khó chứng minh miền chỉ số an toàn | Dùng vòng đếm chuẩn, kiểm tra độ dài ở ngoài loop. |
| Tail không đủ một vector | Số phần tử còn lại nhỏ hơn vector width | Xử lý scalar hoặc mask cho phần dư. |
| Alias/dependence không rõ | Đọc/ghi có thể ảnh hưởng dữ liệu của lượt khác | Làm rõ ownership và không tạo overlap ngoài hợp đồng. |
| Vòng lặp quá nhỏ | Chi phí điều phối lớn hơn lợi ích | Giữ scalar hoặc xử lý nhiều phần tử theo batch. |
| Bộ nhớ đã bão hòa bandwidth | SIMD tăng tốc tính nhưng không tăng tốc đọc DRAM | Giảm bytes/element, tăng reuse hoặc cải thiện locality. |

### 4.1. Bounds checks và vòng lặp đếm chuẩn

Java kiểm tra chỉ số mảng để bảo đảm an toàn. Với vòng lặp:

```java
for (int i = 0; i < values.length; i++) {
    output[i] = values[i] + 1;
}
```

JIT có thể chứng minh `i` nằm trong miền hợp lệ và loại bỏ hoặc gộp một số bounds checks (*range check elimination*). Nếu chỉ số thay đổi phức tạp, compiler khó chứng minh hơn. Không nên bỏ kiểm tra an toàn hoặc truy cập ngoài giới hạn chỉ để hy vọng tăng tốc.

### 4.2. Aliasing và quyền sở hữu

Nếu hai biến tham chiếu có thể trỏ tới cùng một mảng hoặc vùng nhớ, compiler cần bảo đảm thứ tự đọc/ghi không đổi kết quả. Với phép toán theo cùng chỉ số, alias chính xác đôi khi vẫn an toàn; với truy cập lệch chỉ số hoặc phụ thuộc giữa các lượt, có thể xuất hiện phụ thuộc bộ nhớ.

Một hợp đồng rõ ràng giúp cả người đọc và compiler dễ suy luận hơn:

- Mảng đầu vào không bị luồng khác sửa trong lúc xử lý.
- Đầu ra có vùng sở hữu rõ; nếu cho phép ghi tại chỗ, xác định trường hợp alias được phép.
- Không đọc/ghi chéo phần tử ngoài ý muốn.
- Độ dài mảng và quy tắc chỉ số được kiểm tra trước vòng nóng.

Không có annotation Java phổ quát để khai báo mọi mảng là `restrict` như một số ngôn ngữ native. **Đừng giả định JIT luôn biết hoặc luôn không biết alias**; hãy đo trên JVM mục tiêu.

## 5. Tail handling: xử lý phần tử không đủ một vector

Nếu vector chứa `W` phần tử, mảng có `N` phần tử có thể không chia hết cho `W`. Ví dụ 10 phần tử, mỗi vector xử lý 4 lane: hai lượt vector xử lý 8 phần tử, còn 2 phần tử cuối cần xử lý.

Ba chiến lược phổ biến:

1. **Scalar tail:** xử lý phần còn lại bằng vòng lặp scalar.
2. **Masked vector:** tạo mask cho các lane hợp lệ, chỉ đọc/ghi phần tử thuộc miền.
3. **Padding:** thêm phần tử đệm theo hợp đồng riêng nếu có thể chứng minh không làm sai kết quả.

Scalar tail đơn giản và thường đủ tốt. Không đọc vượt cuối mảng rồi hy vọng bộ nhớ có sẵn; điều đó vi phạm hợp đồng an toàn.

## 6. Ví dụ Java 17: vòng lặp có cơ hội được vector hóa tự động

Ta dùng phép cộng hai mảng số thực:

```java
public final class ScalarAdd {
    public static void add(float[] a, float[] b, float[] out) {
        if (a == null || b == null || out == null) {
            throw new NullPointerException("Mảng không được null");
        }
        if (a.length != b.length || a.length != out.length) {
            throw new IllegalArgumentException("Độ dài mảng phải bằng nhau");
        }
        for (int i = 0; i < a.length; i++) {
            out[i] = a[i] + b[i];
        }
    }
}
```

**Điều kiện nghiệp vụ:** ba mảng cùng độ dài; mỗi vị trí đại diện cùng một phần tử; kết quả là phép cộng IEEE 754 của hai giá trị `float`; không có thread khác sửa đầu vào trong lúc gọi. Đoạn code không tạo object cho mỗi phần tử và không chứa lời gọi bên ngoài trong vòng nóng.

Đây là dạng code mà HotSpot C2 **có cơ hội** vector hóa nếu phương thức đủ nóng, compiler chứng minh được các điều kiện phụ thuộc và CPU có lệnh thích hợp. Tuy nhiên, mã nguồn này **không chứng minh** SIMD đã được sinh ra. Để xác nhận, cần quan sát mã máy hoặc dùng profiler phù hợp.

### 6.1. Kiểm thử tính đúng trước khi đo

```java
import java.util.Arrays;

float[] a = {1.0f, 2.5f, -3.0f, 0.0f, 8.0f};
float[] b = {2.0f, 0.5f,  1.0f, 4.0f, 2.0f};
float[] out = new float[a.length];

ScalarAdd.add(a, b, out);
float[] expected = {3.0f, 3.0f, -2.0f, 4.0f, 10.0f};
if (!Arrays.equals(expected, out)) {
    throw new AssertionError("Kết quả scalar không đúng");
}
```

Với phép cộng từng phần tử này, vector hóa không thay đổi thứ tự cộng trong mỗi lane, nên có thể kiểm tra bằng so sánh chính xác cho ví dụ hữu hạn đơn giản. Với reduction hoặc công thức có đổi thứ tự phép toán, phải xác định dung sai và semantics trước.

## 7. Vector API trong Java 17: viết phép toán vector tường minh

Từ Java 17, **Vector API** được cung cấp dưới dạng incubator module theo JEP 414. API cho phép biểu đạt thao tác vector ở mức Java; JVM/JIT ánh xạ chúng sang lệnh vector phù hợp khi nền tảng hỗ trợ.

Đây **không phải API Java SE ổn định ở thời điểm Java 17**. Cần bật module `jdk.incubator.vector` khi biên dịch/chạy; chữ ký API có thể thay đổi ở các bản JDK incubator tiếp theo.

### 7.1. Cộng mảng bằng FloatVector và xử lý tail

```java
import java.util.Objects;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorAdd {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    public static void add(float[] a, float[] b, float[] out) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        Objects.requireNonNull(out, "out");
        if (a.length != b.length || a.length != out.length) {
            throw new IllegalArgumentException("Độ dài mảng phải bằng nhau");
        }

        int upperBound = SPECIES.loopBound(a.length);
        int i = 0;
        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.add(vb).intoArray(out, i);
        }
        // Các phần tử không đủ một vector được xử lý scalar.
        for (; i < a.length; i++) {
            out[i] = a[i] + b[i];
        }
    }
}
```

Biên dịch và chạy trên JDK 17:

```bash
javac --add-modules jdk.incubator.vector ScalarAdd.java VectorAdd.java
java --add-modules jdk.incubator.vector YourTestMain
```

Giải thích:

- `SPECIES_PREFERRED` chọn species vector được runtime ưu tiên trên nền tảng hiện tại; số lane không được hard-code.
- `loopBound` trả giới hạn phần đầu mảng có thể xử lý thành các vector đầy đủ.
- `fromArray` tải một vector từ vị trí `i`; `add` cộng các lane tương ứng; `intoArray` ghi kết quả.
- Vòng scalar tail xử lý phần còn lại và không đọc vượt cuối mảng.
- Vector API vẫn phụ thuộc JIT và CPU; không mặc định mọi phép toán tạo đúng một lệnh phần cứng hay nhanh hơn scalar.

Để chạy test, dùng cùng input cho `ScalarAdd.add` và `VectorAdd.add` rồi so sánh đầu ra. Với phép cộng từng lane, kết quả nên khớp theo semantics phép cộng `float`; với reduction hoặc đổi nhóm toán học, phải đánh giá sai số theo hợp đồng.

### 7.2. Mask cho điều kiện theo lane

Vector API có thể tạo mask:

```java
FloatVector values = FloatVector.fromArray(SPECIES, input, i);
var mask = values.compare(
    jdk.incubator.vector.VectorOperators.GT, threshold);
FloatVector doubled = values.mul(2.0f);
doubled.blend(FloatVector.zero(SPECIES), mask.not())
       .intoArray(output, i);
```

Đoạn minh họa ý tưởng chọn kết quả theo mask: lane có giá trị lớn hơn ngưỡng giữ giá trị đã nhân đôi; lane khác nhận 0. Khi viết code thật, cần kiểm tra tên API và semantics đúng với bản incubator đang dùng, đồng thời xử lý tail. Mask không đảm bảo nhánh hoàn toàn miễn phí; nó chỉ biểu đạt điều kiện theo lane để implementation lựa chọn cách thực thi.

### 7.3. Vector API không thay thế mô hình dữ liệu

Vector API nhận các giá trị và vector; nó không giải quyết:

- Hai mảng có cùng thứ tự dòng hay không.
- Giá tiền có dùng đúng kiểu số không.
- Một entity đã bị hủy hoặc handle đã stale chưa.
- Nhiều thread có đang ghi cùng buffer không.
- Dữ liệu thiếu có bị đánh đồng với số 0 không.

Các điều kiện đó phải được bảo đảm trước khi bước vào lõi vector.

## 8. Những giới hạn của tự động vector hóa trong thực tế

### 8.1. Vòng lặp có nhiều loại công việc trộn lẫn

Một vòng lặp vừa tra cứu map, kiểm tra chuỗi, xử lý exception, gọi method đa hình và tính số có thể không tạo được mẫu vector đơn giản. Có thể tách thành các stage: xác thực và giải quyết quan hệ ở ranh giới; đưa giá trị số đã hợp lệ vào mảng primitive; thực hiện phép tính độc lập trên batch; rồi ánh xạ kết quả về khóa hoặc bản ghi nghiệp vụ.

Tách stage có thể làm lõi tính toán dễ vector hóa hơn, nhưng tạo chi phí copy và lưu buffer. Cần đo cả pipeline.

### 8.2. Dữ liệu không liên tục và cache miss

SIMD tăng số phép tính mỗi lệnh, nhưng nếu mỗi lane cần một địa chỉ ngẫu nhiên, thời gian tải dữ liệu có thể chi phối. Với vòng loop đã bị giới hạn bởi memory bandwidth, vectorization có thể không tăng throughput nhiều. Hãy xem xét spatial locality, working set, AoS/SoA, stride, gather/scatter, prefetch và chi phí chuyển đổi dữ liệu.

### 8.3. Độ rộng vector và phần dư

Vector width có thể khác theo CPU. Dùng `SPECIES_PREFERRED` giúp code không khóa một độ rộng cụ thể, nhưng hiệu năng vẫn thay đổi theo phần cứng. Mảng không chia hết cho số lane phải xử lý tail; với batch nhỏ, phần tail có thể chiếm phần lớn công việc.

### 8.4. Số thực và tính tái lập

Java 17 luôn sử dụng strict floating-point semantics. Nếu vector reduction cộng theo nhóm khác với vòng tuần tự, thứ tự nhóm phép cộng thay đổi và sai khác làm tròn có thể xuất hiện. Với thống kê có thể chấp nhận dung sai, hãy ghi dung sai và kiểm thử; với đối soát tài chính cần chính xác, chọn mô hình số phù hợp và giữ quy tắc làm tròn.

### 8.5. JVM, JDK và CPU khác nhau

HotSpot C1/C2, GraalVM hoặc JVM khác có pipeline tối ưu khác nhau. Phiên bản JDK thay đổi compiler và thư viện; CPU có ISA và vector width khác nhau; cờ JVM, GC, profiling, tiered compilation và workload ảnh hưởng mã được sinh ra. Một số phép toán có hỗ trợ vector, một số phép toán phải hạ về chuỗi lệnh scalar hoặc nhiều lệnh.

**Không có quy tắc portable rằng “Java loop này luôn dùng AVX/NEON”.** Muốn khẳng định cần đo/kiểm tra đúng môi trường triển khai.

## 9. Kiểm tra JIT có sinh mã vector hay không

### 9.1. Compilation log không phải bằng chứng SIMD đầy đủ

Có thể bật log chẩn đoán HotSpot:

```bash
java -XX:+UnlockDiagnosticVMOptions \
  -XX:+PrintCompilation -XX:+PrintInlining YourMain
```

Log cho biết phương thức nào được biên dịch và một số quyết định inline. Nó **không tự chứng minh** vòng lặp có lệnh SIMD.

Để xem mã máy, một số môi trường dùng JITWatch để phân tích log JIT; JMH profiler kiểu `perfasm` trên Linux khi có `perf` và disassembler phù hợp; `-XX:+PrintAssembly` trên HotSpot với `hsdis`; hoặc profiler của vendor để xem instruction mix/vector instructions nếu CPU và công cụ hỗ trợ.

Các cờ và công cụ trên **không phải API Java portable**; output khác theo build, quyền hệ điều hành và phiên bản. Một assembly dump dài cũng cần đọc đúng kiến trúc, không chỉ tìm một chuỗi chữ “vector”.

### 9.2. Đọc mã máy và dữ liệu benchmark cùng nhau

Ngay cả khi thấy lệnh vector, vẫn cần biết vòng lặp nóng có thực sự chạy đoạn mã đó không, có bao nhiêu phần tử mỗi vector, tail xử lý ra sao, có nhiều lần tải/ghi bộ nhớ không, có fallback/deoptimization không, và đầu ra đúng cùng thời gian toàn pipeline có cải thiện không.

Mã máy xác nhận **cách thực thi**, còn benchmark cho biết **hiệu quả trong workload**. Cả hai cần được đặt trong cùng điều kiện JDK/CPU và cùng dữ liệu.

## 10. JMH: so sánh scalar và Vector API công bằng

Một benchmark cần tránh tính thời gian tạo input trong một biến thể nhưng không tính ở biến thể khác, warmup không đồng đều, số phần tử khác nhau, đầu ra không tương đương, đo cả startup khi mục tiêu là steady-state hoặc để compiler loại bỏ kết quả.

### 10.1. Ví dụ benchmark

Benchmark sau dùng chung mảng đầu vào, cùng mảng kết quả và cùng kích thước. Nó giả định hai lớp `ScalarAdd` và `VectorAdd` đã biên dịch cùng JDK 17; chạy với incubator module được bật.

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 6)
@Fork(2)
public class VectorizationBench {
    @Param({"128", "16384", "1048576"})
    public int size;

    private float[] a;
    private float[] b;
    private float[] out;

    @Setup(Level.Trial)
    public void setup() {
        a = new float[size];
        b = new float[size];
        out = new float[size];
        for (int i = 0; i < size; i++) {
            a[i] = (i % 101) * 0.25f;
            b[i] = (i % 37) * 0.5f;
        }
    }

    @Benchmark
    public float[] scalar() {
        ScalarAdd.add(a, b, out);
        return out;
    }

    @Benchmark
    public float[] vectorApi() {
        VectorAdd.add(a, b, out);
        return out;
    }
}
```

Chạy JMH với module vector:

```bash
java --add-modules jdk.incubator.vector \
  -jar target/benchmarks.jar VectorizationBench
```

Nếu build JMH bằng Maven/Gradle, cần cấu hình module flag cho **cả compile và forked JVM** của benchmark. Lệnh trên minh họa chạy một executable JMH jar đã build đúng; không thay thế cấu hình project.

### 10.2. Đọc kết quả

| Kết quả | Cách diễn giải |
| --- | --- |
| Vector API nhanh hơn ở mảng lớn, tương đương ở mảng nhỏ | Có thể lợi ích xuất hiện khi công việc đủ lớn; overhead cố định ảnh hưởng mảng nhỏ. |
| Hai bản gần như nhau | JIT có thể đã vector hóa scalar, hoặc workload bị giới hạn bởi memory bandwidth. |
| Vector API chậm hơn | Có thể do chi phí vector API/loop, tail, chuyển đổi, code chưa warmup hoặc implementation chưa tốt. |
| Kết quả thay đổi mạnh giữa máy | ISA, JVM, cache, CPU frequency và memory system khác nhau. |
| Throughput tăng nhưng sai số kết quả vượt ngưỡng | Không chấp nhận cho tới khi semantics được xác định lại. |

Benchmark này đo **lõi cộng mảng** với input đã chuẩn bị. Nó không tính chi phí tải dữ liệu từ DB, chuyển từ object sang primitive arrays, serialize hoặc đồng bộ nhiều thread. Hãy đo end-to-end nếu quyết định triển khai ở cấp hệ thống.

## 11. DOP giúp chuẩn bị dữ liệu cho vectorization

Vectorization thường dễ hơn khi lõi tính toán nhận các cột primitive rõ ràng và mỗi lượt xử lý độc lập:

```mermaid
flowchart LR
    A["Input: records / events"] --> B["Validate IDs, units, missing values"]
    B --> C["Snapshot / SoA columns"]
    C --> D["Independent vector-friendly loop"]
    D --> E["Validate output / map to business result"]
    E --> F["Commit or publish"]
```

### 11.1. AoS và SoA

**AoS (Array of Structures)** ở mức mô hình Java:

```java
record Measurement(int sensorId, float reading, long timeMillis) {}
Measurement[] measurements = new Measurement[100_000];
```

Trong Java 17 thông thường, `Measurement[]` là mảng tham chiếu đến object; các giá trị trường không tự động trở thành một vector dữ liệu inline.

**SoA (Structure of Arrays)**:

```java
int[] sensorIds = new int[100_000];
float[] readings = new float[100_000];
long[] timeMillis = new long[100_000];

for (int i = 0; i < readings.length; i++) {
    readings[i] = readings[i] * 1.5f + 2.0f;
}
```

Vòng tính chỉ đọc `readings` nên không cần tải `sensorIds` hoặc `timeMillis`. Điều này có thể tăng locality và giúp compiler thấy mẫu liên tục. Nhưng phải giữ **cùng chỉ số dòng** giữa các cột; nếu sort hoặc lọc một cột riêng, quan hệ dữ liệu bị hỏng.

### 11.2. ECS và batch

Trong ECS, một system cập nhật nhiều entity có cùng component có thể duyệt chunk dữ liệu liên tục. Nếu system thực hiện cùng công thức trên `Position` hoặc `Velocity`, bố trí theo cột và batch có thể tạo điều kiện cho vectorization. Tuy nhiên, truy cập component theo ID ngẫu nhiên vẫn có thể tạo gather/cache miss; structural changes cần command buffer/barrier; system song song cần access declaration hoặc partition; batch quá lớn có thể tăng peak heap và latency. SIMD không thay thế validation, generation handles hay tính nhất quán component.

## 12. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ vòng lặp ngắn chắc chắn được vector hóa | JIT phụ thuộc workload và compiler | Kiểm tra mã máy và benchmark. |
| Nghĩ Java chạy SIMD ngay lần đầu | Mã có thể chưa qua JIT tối ưu | Warmup theo workload thực. |
| Đồng nhất SIMD với multithreading | Bỏ qua khác biệt lane và thread | Đo riêng vectorization và concurrency. |
| Dùng vòng lặp có phụ thuộc mà chờ SIMD tự giải quyết | Thứ tự tính không thể tùy ý thay đổi | Xác định dependency và chứng minh phép biến đổi. |
| Vectorize float reduction rồi đòi kết quả bitwise giống scalar | Thứ tự cộng có thể khác | Quy định tolerance hoặc giữ thứ tự chính xác. |
| Dùng `float` cho tiền để tận dụng vector | Sai số làm tròn phá nghiệp vụ | Giữ kiểu số đúng hợp đồng. |
| Bỏ tail hoặc đọc vượt cuối mảng | Kết quả sai hoặc vi phạm an toàn | Scalar tail hoặc mask hợp lệ. |
| Dùng Vector API Java 17 mà quên module flag | Compile/run không tìm thấy module | Bật `--add-modules jdk.incubator.vector`. |
| Coi Vector API incubator là API ổn định | Mã phụ thuộc version | Kiểm tra JDK và phiên bản API. |
| Nghĩ `SPECIES_PREFERRED` là độ rộng cố định | Khác máy có số lane khác | Dùng species và kiểm thử trên đích. |
| So sánh benchmark khác input hoặc không warmup | Kết luận không công bằng | Cùng dữ liệu, setup, JMH forks/warmup. |
| Thấy lệnh vector trong assembly rồi tuyên bố hệ thống nhanh hơn | Chưa tính memory/I/O/GC và toàn pipeline | Đo throughput/latency end-to-end. |
| Chuyển toàn bộ hệ thống sang SoA chỉ vì một loop | Chi phí chuyển đổi và độ phức tạp tăng | Tối ưu riêng đường nóng có bằng chứng. |

## 13. Checklist trước khi tối ưu vector hóa

```text
Phép tính và đơn vị dữ liệu cần giữ:
Các lượt lặp có độc lập hay phụ thuộc vòng lặp:
Có reduction không? Thứ tự phép toán có ảnh hưởng kết quả không:
Kiểu dữ liệu: int/long/float/double và chính sách overflow/rounding:
Mảng có liên tục, cùng độ dài và cùng ánh xạ chỉ số không:
Alias/ownership: đầu vào và đầu ra có thể trùng hoặc bị sửa đồng thời:
Nhánh, method call, exception hoặc gather trong vòng nóng:
Kích thước batch và tỷ lệ tail:
JDK/JVM/CPU/ISA và trạng thái JIT:
Scalar baseline đã warmup và kiểm thử đúng chưa:
Vector API có cần incubator module hay không:
Mã máy đã được kiểm tra bằng công cụ phù hợp chưa:
JMH cùng dữ liệu, setup, forks, warmup, throughput:
Đo allocation/GC, cache/bandwidth và end-to-end:
Chi phí AoS -> SoA, ECS, batch và xuất dữ liệu:
Tiêu chí chấp nhận: tốc độ, tính đúng, độ chính xác, bảo trì:
```

**Bài tập thực hành.** Một dịch vụ xử lý một triệu số đo `float` mỗi batch. Mỗi phần tử cần tính `output[i] = input[i] * 1.25f + 3.0f`. Đầu vào có thể có NaN và vô cực; thứ tự phần tử phải được giữ nguyên.

1. Viết vòng lặp scalar Java 17 và kiểm thử với mảng rỗng, kích thước nhỏ hơn vector width, kích thước chia hết và không chia hết cho vector width.
2. Viết phiên bản Vector API incubator có scalar tail; so sánh kết quả với scalar theo chính sách NaN, vô cực và sai số đã định.
3. Giải thích vì sao phép biến đổi từng phần tử dễ vector hóa hơn một reduction tổng tuần tự.
4. Đặt benchmark JMH với nhiều kích thước, cùng input, warmup và fork. Đo throughput và chi phí chuyển dữ liệu nếu có.
5. Trên máy mục tiêu, dùng log JIT/assembly profiler phù hợp để xác nhận scalar loop có phát lệnh vector hay không. Ghi rõ JDK, JVM, CPU và công cụ.
6. Thêm một phiên bản SoA có `sensorId[]` và `input[]`; đo riêng vòng tính và toàn pipeline chuyển đổi.
7. Nếu xử lý bằng nhiều thread, chia batch không chồng lấn và giải thích vì sao SIMD không thay thế đồng bộ hoặc quyền sở hữu dữ liệu.

**Kết luận:** Vector hóa tự động là khả năng của compiler/JIT khi nhận ra những phép toán độc lập có thể thực hiện trên nhiều lane; **nó không phải lời hứa của cú pháp Java**. Phụ thuộc vòng lặp, truy cập gián tiếp, nhánh, aliasing, tail, ngữ nghĩa số thực, kích thước batch và băng thông đều có thể giới hạn lợi ích. Hãy giữ hợp đồng dữ liệu và tính đúng trước, viết vòng lặp rõ ràng, warmup và đo bằng JMH, kiểm tra mã máy khi cần, rồi mới quyết định dùng Vector API, SoA, ECS hoặc batch cho workload thực tế.
