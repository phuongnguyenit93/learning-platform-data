# Java Vector API và yêu cầu tương thích với JDK được sử dụng

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **Java Vector API** khác gì với vòng lặp vô hướng, tự động vector hóa của JIT và API stream.
- Nhận biết ý nghĩa của module **jdk.incubator.vector**, giai đoạn **incubator** và rủi ro tương thích giữa các phiên bản JDK.
- Kiểm tra JDK dùng khi biên dịch, chạy, kiểm thử và triển khai; cấu hình đúng **--add-modules**.
- Viết một phép biến đổi mảng **float[]** bằng **FloatVector**, **VectorSpecies** và xử lý phần tử cuối (tail) an toàn.
- Dùng **VectorMask** khi có điều kiện phù hợp, đồng thời biết khi nào chỉ cần vòng lặp scalar cho phần dư.
- Tách logic miền dữ liệu khỏi kernel SIMD, giữ **scalar fallback** và kiểm thử kết quả, kể cả độ chính xác số thực.
- Phân tích khi nào SoA, tính cục bộ bộ nhớ, ECS và xử lý theo lô giúp SIMD có ích, và khi nào băng thông bộ nhớ lại là giới hạn.
- Lập kế hoạch tương thích JDK theo môi trường đích thay vì giả định mã chạy trên mọi phiên bản hoặc mọi CPU.

Bài thuộc chương **Vòng lặp và SIMD** của **DATA_ORIENTED_PROGRAMMING**. Trong module này, thiết kế lấy dữ liệu làm trung tâm nghĩa là biểu diễn hợp đồng dữ liệu rõ ràng, giảm trạng thái biến đổi ngoài dự kiến và tách xử lý khỏi mô hình lưu trữ. Vector API là một công cụ thực thi trên dữ liệu số được tổ chức phù hợp; nó không thay thế việc làm rõ hợp đồng, quyền sở hữu hay đo hiệu năng.

## 1. Từ vòng lặp scalar đến xử lý nhiều phần tử mỗi bước

Giả sử một hệ thống mô phỏng cập nhật tọa độ x của N thực thể:

\[
x_i' = x_i + v_i \times \Delta t,\qquad 0 \le i < N.
\]

Với vòng lặp scalar trong Java:

~~~java
static void advanceScalar(float[] x, float[] velocity, float dt) {
    if (x.length != velocity.length) {
        throw new IllegalArgumentException("Hai mảng phải cùng độ dài");
    }
    for (int i = 0; i < x.length; i++) {
        x[i] = x[i] + velocity[i] * dt;
    }
}
~~~

Về ngữ nghĩa, mỗi lần lặp đọc một phần tử x và velocity, tính phép nhân/cộng rồi ghi x. CPU hiện đại có các **thanh ghi vector** và đơn vị thực thi có thể áp dụng cùng phép toán cho nhiều lane dữ liệu trong một lần thực thi lệnh máy.

~~~text
Scalar (mô tả logic):

  x[0] + v[0] * dt  -> x'[0]
  x[1] + v[1] * dt  -> x'[1]
  x[2] + v[2] * dt  -> x'[2]
  x[3] + v[3] * dt  -> x'[3]

Vector (mô tả logic):

  X = [x0, x1, x2, x3]
  V = [v0, v1, v2, v3]
  D = [dt, dt, dt, dt]
  X' = X + V * D
~~~

Ví dụ vector có bốn lane chỉ mang tính minh họa. Số lane thực tế phụ thuộc kiểu phần tử, lựa chọn **VectorSpecies**, phiên bản JDK, JVM và phần cứng.

### 1.1. SIMD khác xử lý song song bằng nhiều luồng

**SIMD (Single Instruction, Multiple Data)** khai thác khả năng thực hiện một thao tác tương tự trên nhiều phần tử dữ liệu. **Multithreading** khai thác nhiều luồng, có thể chạy trên nhiều lõi, với chi phí lập lịch và đồng bộ riêng.

Một vòng lặp SIMD có thể chạy trên một luồng. Ngược lại, một chương trình chạy trên nhiều luồng vẫn có thể xử lý từng phần tử theo kiểu scalar. Hai kỹ thuật có thể kết hợp nhưng không đồng nghĩa.

### 1.2. Vector API khác Java Stream API

**java.util.stream.Stream** diễn đạt pipeline **map/filter/reduce** ở cấp API của các phần tử. Nó không tự bảo đảm một phép toán được biên dịch thành chỉ thị SIMD.

**jdk.incubator.vector** cung cấp các kiểu giá trị vector và thao tác trên lane, giúp lập trình viên biểu diễn việc nạp nhiều giá trị, tính toán và ghi nhiều giá trị cùng nhau.

Trong nhiều vòng lặp đơn giản, JIT đã có thể **tự động vector hóa** mà không cần Vector API. Vì vậy cần đo **vòng lặp scalar tối ưu bởi JIT** làm baseline trước khi cho rằng dùng Vector API chắc chắn nhanh hơn.

## 2. Tình trạng API và nguyên tắc tương thích JDK

Điều kiện quan trọng nhất của bài này: **không được coi Java Vector API là một API chuẩn ổn định trong mọi JDK chỉ vì mã dùng cú pháp Java thông thường**.

Trong **JDK 17**, Vector API được phân phối dưới dạng **incubating API** trong module:

~~~text
jdk.incubator.vector
~~~

Các kiểu thông dụng trong ví dụ gồm:

- **jdk.incubator.vector.FloatVector**
- **jdk.incubator.vector.IntVector**
- **jdk.incubator.vector.VectorSpecies**
- **jdk.incubator.vector.VectorMask**
- **jdk.incubator.vector.VectorOperators**

**Incubator** nghĩa là API được đưa vào JDK để thu thập phản hồi và phát triển thêm. **Tên, phương thức, hành vi hoặc khả năng tồn tại của API trong một bản JDK khác có thể thay đổi**; nó không có cam kết tương thích như những API Java SE đã hoàn thiện.

Vì vậy, mục tiêu tương thích của dự án phải được viết theo dạng:

> “Ứng dụng được biên dịch, kiểm thử và phát hành cho đúng tập phiên bản JDK có module jdk.incubator.vector cùng API được sử dụng; có phương án scalar khi môi trường không hỗ trợ.”

Không nên viết chung chung “Java 17 trở lên chạy được” nếu thực tế chưa kiểm tra trên từng JDK dự kiến hỗ trợ.

### 2.1. Incubator không phải preview feature

Hai cơ chế dễ nhầm:

| Cơ chế | Mục đích | Cách tiếp cận thường gặp |
|---|---|---|
| **Incubating module** | Thử nghiệm API trong module riêng | Bật module bằng **--add-modules jdk.incubator.vector** khi dùng qua classpath |
| **Preview language/VM feature** | Thử nghiệm tính năng ngôn ngữ hoặc VM | Dùng **--enable-preview** cùng các tùy chọn biên dịch/chạy tương ứng |

Trong ví dụ Vector API JDK 17 của bài này, **--add-modules** là yêu cầu liên quan trực tiếp. **--enable-preview không thay thế --add-modules** và không tự làm module incubator khả dụng.

Không nên thêm **--enable-preview** chỉ để sử dụng Vector API nếu chương trình không dùng tính năng preview nào khác.

### 2.2. Các biến số cần chốt trước khi viết mã

| Điều kiện | Câu hỏi kiểm tra |
|---|---|
| Phiên bản JDK | Có đúng bản JDK đã được dự án hỗ trợ không? |
| Nhà phân phối JDK | Bản phân phối có chứa module mong muốn không? |
| API incubator | Tên lớp/phương thức của ví dụ có tồn tại đúng phiên bản đó không? |
| JVM runtime | Runtime có cùng khả năng module với môi trường biên dịch không? |
| Phần cứng | Kiểu vector và độ rộng lane nào mang lại lợi ích thực tế? |
| Công cụ build | Cờ module có được truyền cho compiler, test runner và ứng dụng không? |
| Môi trường production | Image/container/runtime rút gọn có mang theo module không? |
| Khả năng bảo trì | Có regression test và nhánh scalar không? |

**Đừng suy ra phiên bản JDK thực tế từ tên khóa học hoặc tên thư mục.** Trong một repository đang hoạt động, JDK phải được xác nhận từ toolchain và môi trường chạy được cấu hình.

## 3. Kiểm tra JDK và module trước khi biên dịch

Các lệnh sau giúp xác định JDK được gọi từ terminal:

~~~text
javac -version
java -version
java --list-modules
~~~

Trong danh sách module, hãy tìm đúng tên **jdk.incubator.vector**. Có thể xem thông tin chi tiết khi module tồn tại:

~~~text
java --describe-module jdk.incubator.vector
~~~

Nếu không tìm thấy module, **không được đoán** rằng thêm một cờ JVM sẽ tự cài được nó. Cần kiểm tra JDK khác phù hợp, cấu hình runtime image hoặc lựa chọn đường xử lý scalar.

### 3.1. Tránh javac và java đến từ hai JDK khác nhau

Một máy có thể cài nhiều JDK. Ví dụ:

~~~text
Terminal / IDE / CI
  |
  +--> javac từ JDK A
  +--> java từ JDK B
  +--> test runner từ JDK C
~~~

Nếu hai JDK dùng phiên bản API incubator khác nhau, mã có thể biên dịch thành công nhưng không liên kết hoặc chạy được ở môi trường khác. **Phải kiểm tra cả compiler và runtime**, không chỉ môi trường phát triển.

Trong thực tế, nên chốt một **JDK toolchain** cho dự án, ghi nhận JDK vendor/version của CI và container, đồng thời thử nghiệm trên các runtime được tuyên bố hỗ trợ.

### 3.2. Phạm vi ví dụ trong bài

Các đoạn mã hoàn chỉnh dưới đây dùng những API có mặt trong **JDK 17**. Mục đích là minh họa cách lập trình và cách cấu hình module cho đúng một phiên bản nền.

Với JDK khác, trước khi áp dụng cần kiểm tra tài liệu API tương ứng và chạy lại biên dịch, kiểm thử và benchmark. **Không coi đoạn mã JDK 17 là bằng chứng tương thích với mọi bản JDK về sau.**

## 4. Ví dụ Java 17 hoàn chỉnh với FloatVector

Chúng ta viết chương trình so sánh:

1. Một hàm **scalar** cập nhật mảng vị trí.
2. Một hàm **vector** cập nhật cùng dữ liệu bằng **FloatVector**.
3. Một phép kiểm tra kết quả để xác nhận logic không thay đổi.

Tệp minh họa có tên **VectorMotionDemo.java**:

~~~java
import java.util.Arrays;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorMotionDemo {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    static void advanceScalar(float[] x, float[] velocity, float dt) {
        if (x.length != velocity.length) {
            throw new IllegalArgumentException("Độ dài không khớp");
        }
        for (int i = 0; i < x.length; i++) {
            x[i] = x[i] + velocity[i] * dt;
        }
    }

    static void advanceVector(float[] x, float[] velocity, float dt) {
        if (x.length != velocity.length) {
            throw new IllegalArgumentException("Độ dài không khớp");
        }

        int i = 0;
        int upperBound = SPECIES.loopBound(x.length);
        int lanes = SPECIES.length();

        // Xử lý các đoạn đủ một vector.
        for (; i < upperBound; i += lanes) {
            FloatVector px = FloatVector.fromArray(SPECIES, x, i);
            FloatVector vx =
                FloatVector.fromArray(SPECIES, velocity, i);
            FloatVector next = px.add(vx.mul(dt));
            next.intoArray(x, i);
        }

        // Xử lý phần dư không đủ một vector.
        for (; i < x.length; i++) {
            x[i] = x[i] + velocity[i] * dt;
        }
    }

    public static void main(String[] args) {
        float[] position = {
            1.0f, 2.0f, 3.0f, 4.0f, 5.0f,
            6.0f, 7.0f, 8.0f, 9.0f
        };
        float[] velocity = {
            0.5f, 1.0f, 1.5f, 2.0f, 2.5f,
            3.0f, 3.5f, 4.0f, 4.5f
        };
        float dt = 0.5f;

        float[] expected = position.clone();
        float[] actual = position.clone();
        advanceScalar(expected, velocity, dt);
        advanceVector(actual, velocity, dt);

        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError("Kết quả không khớp");
        }
        System.out.println("Số lane: " + SPECIES.length());
        System.out.println("Kết quả: " + Arrays.toString(actual));
    }
}
~~~

**Lưu ý về so sánh:** dữ liệu mẫu sử dụng các giá trị thập phân biểu diễn chính xác trong nhị phân và phép toán đơn giản, nên so sánh bằng **Arrays.equals** phù hợp với demo này. Với số thực bất kỳ và các kernel phức tạp, cần xác định chính sách sai số, NaN, signed zero và tính xác định trước khi chọn phép so sánh.

### 4.1. Biên dịch trên JDK đã chọn

Đặt tệp nguồn vào một thư mục làm việc bình thường, chạy:

~~~text
javac --add-modules jdk.incubator.vector VectorMotionDemo.java
~~~

### 4.2. Chạy chương trình

~~~text
java --add-modules jdk.incubator.vector VectorMotionDemo
~~~

Cả bước **javac** và bước **java** đều cần thấy module incubator khi dùng đường classpath này. Khi biên dịch hoặc chạy, JDK có thể in cảnh báo về việc sử dụng một module incubating; cảnh báo đó không có nghĩa phép toán vector đã sai.

Nếu thiếu module hoặc tên API không khớp JDK đã chọn, hãy kiểm tra lại **phiên bản JDK, module hiện có, đường dẫn toolchain và source compatibility**, thay vì ngẫu nhiên thử các cờ JVM không liên quan.

### 4.3. Tại sao chọn SPECIES_PREFERRED?

**FloatVector.SPECIES_PREFERRED** mô tả hình dạng vector được JVM ưu tiên cho kiểu **float** trên nền thực thi hiện tại. Nó giúp code tránh việc mặc định độ rộng vector bằng một con số cứng.

~~~text
Ví dụ mang tính minh họa:

128 bit / float32 = 4 lane
256 bit / float32 = 8 lane
512 bit / float32 = 16 lane
~~~

Đó chỉ là phép chia độ rộng bit, không phải cam kết rằng máy sẽ sử dụng các độ rộng nêu trên hoặc đạt hiệu năng tương ứng. Số lane thực tế được lấy từ **SPECIES.length()**.

Kích thước vector lớn hơn không luôn tốt hơn. Băng thông RAM, chi phí chuyển dữ liệu, kiến trúc CPU, chính sách tần số hoặc các ràng buộc khác có thể chi phối. Hãy đo trên máy đích.

## 5. Đọc kỹ vòng lặp vector: nạp, tính và ghi

Ba thao tác quan trọng:

~~~java
FloatVector px = FloatVector.fromArray(SPECIES, x, i);
FloatVector vx = FloatVector.fromArray(SPECIES, velocity, i);
px.add(vx.mul(dt)).intoArray(x, i);
~~~

**FloatVector.fromArray** nạp các lane từ vùng liên tục của mảng Java. **vx.mul(dt)** nhân từng lane vận tốc với giá trị chung dt; **px.add(...)** cộng từng lane; **intoArray** ghi các lane trở lại mảng vị trí.

Trong một vòng lặp vector, dữ liệu thường được tổ chức theo hai bước:

1. Tập các phần tử **cùng loại và cùng phép toán**.
2. Nạp từng nhóm đủ lane vào **vector**, áp dụng phép tính, rồi ghi kết quả.

Điều này gần với tư duy **Structure of Arrays (SoA)**. Tách vị trí, vận tốc và các cột khác giúp kernel chỉ đọc trường cần thiết.

### 5.1. Vì sao kiểm tra độ dài trước vòng lặp?

Đầu vào **x** và **velocity** phải mô tả cùng tập thực thể, theo cùng thứ tự. Nếu một mảng có 1.000 phần tử và mảng kia có 999 phần tử, tải đủ lane ở cuối có thể vượt biên hoặc cập nhật sai thực thể.

Đối với SoA đầy đủ, ngoài độ dài còn phải duy trì bất biến **x[i] và velocity[i] thuộc cùng ID**. Java Vector API không thể tự phát hiện rằng hai mảng bằng chiều dài nhưng đã bị sắp xếp lệch khóa.

### 5.2. Không đồng nhất vector API với thread safety

Trong ví dụ, mảng **x** được ghi tại chỗ. Nếu một luồng khác đọc x trong khi hàm cập nhật, nó có thể thấy một phần dữ liệu đã đổi và phần khác chưa đổi.

Không được coi một lệnh vector ghi nhiều lane là **transaction nguyên tử** cho cả mảng. Khi yêu cầu snapshot ổn định, hãy dùng bộ đệm kết quả riêng, ranh giới chuyển pha hoặc cơ chế đồng bộ/phát hành trạng thái phù hợp.

## 6. Phần dư (tail): không phải N luôn chia hết số lane

Nếu mảng có N phần tử còn species có L lane, số phần tử xử lý bằng vector đầy đủ là:

\[
\mathrm{upperBound}=\left\lfloor\frac{N}{L}\right\rfloor L.
\]

Phần dư có kích thước:

\[
r=N-\mathrm{upperBound},\qquad 0\le r<L.
\]

Ví dụ N = 10 và L = 4:

~~~text
Vector 0: phần tử 0..3
Vector 1: phần tử 4..7
Tail:     phần tử 8..9
~~~

Hàm **SPECIES.loopBound(N)** hỗ trợ xác định ranh giới trước phần dư để tránh tải vector đầy đủ vượt phạm vi mảng.

### 6.1. Cách đơn giản: vòng scalar cho tail

~~~java
int upper = SPECIES.loopBound(x.length);
int i = 0;

for (; i < upper; i += SPECIES.length()) {
    // Nạp, biến đổi và ghi đúng một vector đầy đủ.
}

for (; i < x.length; ++i) {
    x[i] += velocity[i] * dt;
}
~~~

Cách này thường dễ kiểm tra và là lựa chọn khởi đầu tốt. Khi mảng rất nhỏ, toàn bộ phép xử lý thậm chí có thể chạy bằng vòng tail scalar; kết quả vẫn đúng.

### 6.2. Cách khác: dùng VectorMask

API cũng có mặt nạ lane để chỉ những lane hợp lệ được đọc/ghi. Ví dụ minh họa cho JDK 17:

~~~java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

static void advanceMasked(
    float[] x,
    float[] velocity,
    float dt
) {
    if (x.length != velocity.length) {
        throw new IllegalArgumentException("Độ dài không khớp");
    }

    VectorSpecies<Float> species =
        FloatVector.SPECIES_PREFERRED;
    int lanes = species.length();

    for (int i = 0; i < x.length; i += lanes) {
        VectorMask<Float> mask =
            species.indexInRange(i, x.length);
        FloatVector px =
            FloatVector.fromArray(species, x, i, mask);
        FloatVector vx =
            FloatVector.fromArray(species, velocity, i, mask);
        px.add(vx.mul(dt)).intoArray(x, i, mask);
    }
}
~~~

Các lane bị mask loại khỏi lần nạp/ghi có thể được bỏ qua theo hợp đồng của phép nạp/ghi có mask. **Không được dùng phép nạp không mask tại chỉ số cuối nếu số phần tử còn lại ít hơn số lane**.

**So sánh hai cách:** scalar tail đơn giản, không cần load/store mask cho phần cuối; masked loop cho phép giữ kiểu xử lý vector đến hết mảng. Cách nào nhanh hơn phụ thuộc máy, kích thước dữ liệu và JIT; không có bảo đảm masked loop luôn nhanh hơn.

### 6.3. Phần tử bị loại bởi điều kiện nghiệp vụ

Mặt nạ cho tail khác với mặt nạ của **quy tắc nghiệp vụ**, ví dụ chỉ cập nhật entity đang active. Phải phân biệt:

- **Boundary mask:** lane có chỉ số nằm trong phạm vi mảng.
- **Business mask:** phần tử có được phép cập nhật hay không.

Nếu cả hai tồn tại, các lane ghi kết quả phải thỏa **cả hai**. Một cách khác là chia tập active thành vùng riêng để vòng xử lý không cần nhánh, nhưng chi phí duy trì nhóm active cần được đo.

## 7. Hợp đồng số thực: SIMD phải giữ đúng ngữ nghĩa

Phép toán trên vector vẫn phải thỏa quy tắc số học của chương trình. Những vấn đề cần xét:

### 7.1. Sai số làm tròn và thứ tự tính

Với dấu phẩy động, phép tính không luôn kết hợp được theo nghĩa bit chính xác:

\[
(a+b)+c \ne a+(b+c)
\]

với một số giá trị và thứ tự làm tròn nhất định. Một phép tổng theo vector thường gom các tổng theo lane rồi hợp nhất; kết quả có thể khác vòng scalar cộng từ trái sang phải.

Với cập nhật **x + v × dt**, một compiler hoặc API có thể chọn phép toán gộp **fused multiply-add** trong những điều kiện nhất định, dẫn đến sai khác làm tròn so với nhân rồi cộng riêng. Nếu nghiệp vụ yêu cầu bit-for-bit, phải xem chính xác phép toán và chế độ biên dịch được sử dụng.

### 7.2. NaN, vô cực và signed zero

Dữ liệu số thực có thể chứa:

- **NaN** (Not a Number).
- **+Infinity**, **-Infinity**.
- **+0.0** và **-0.0**.

Cần xác định đầu vào có cho phép những giá trị ấy không. Nếu không, xác thực tại ranh giới; nếu có, kiểm thử phép so sánh, reduction và kết quả mong đợi theo chuẩn số học đang dùng.

Không nên dùng một phép so sánh **==** đơn giản làm bộ kiểm thử duy nhất cho mọi kernel số thực; NaN không bằng chính nó theo phép so sánh số thực thông thường.

### 7.3. Sai số tuyệt đối và tương đối

Khi chấp nhận sai số, một chính sách kiểm tra có thể là:

\[
|a-b| \le \epsilon_{\mathrm{abs}}
        + \epsilon_{\mathrm{rel}}\max(|a|,|b|).
\]

Đây là công thức hữu ích cho những kết quả hữu hạn trong phạm vi đã xác định. **NaN, vô cực và signed zero cần quy tắc riêng**; không được âm thầm coi mọi giá trị đặc biệt là tương đương.

### 7.4. Không thay đổi phép reduce một cách thiếu kiểm soát

Một kernel tính tổng lớn có thể cho kết quả khác nếu chia thành nhiều vector, nhiều luồng hoặc nhiều chunk. Điều này không nhất thiết là lỗi nếu hợp đồng cho phép sai số, nhưng sẽ là lỗi nếu yêu cầu tái lập chính xác một thứ tự tính.

Trong các bài toán tiền tệ, việc dùng số nguyên ở đơn vị tiền nhỏ nhất hoặc kiểu số thập phân thích hợp thường quan trọng hơn việc ép mọi phép tính vào float vector.

## 8. Bố trí bộ nhớ: khi nào Vector API có cơ hội mang lại lợi ích?

### 8.1. Dãy primitive liên tục thuận lợi hơn object graph rời rạc

Vector API làm việc tốt với dữ liệu số đồng nhất có thể nạp/ghi theo lane. Ví dụ:

~~~java
float[] x;
float[] y;
float[] vx;
float[] vy;
~~~

Trong một hệ thống **AoS (Array of Structures)**:

~~~text
Entity 0: [x0 | y0 | vx0 | vy0 | name0 | ...]
Entity 1: [x1 | y1 | vx1 | vy1 | name1 | ...]
Entity 2: [x2 | y2 | vx2 | vy2 | name2 | ...]
~~~

muốn lấy các giá trị x liên tiếp có thể phải đọc các bản ghi với stride rộng hoặc thực hiện thao tác gather. Nếu phần lớn dữ liệu thuộc object riêng biệt, thêm nhiều lớp con trỏ có thể làm cache locality kém.

Trong **SoA (Structure of Arrays)**:

~~~text
x:  [x0 x1 x2 x3 ...]
y:  [y0 y1 y2 y3 ...]
vx: [v0 v1 v2 v3 ...]
vy: [w0 w1 w2 w3 ...]
~~~

kernel chuyển động chỉ cần x/y/vx/vy, không nhất thiết phải nạp các trường văn bản hoặc metadata không dùng. Đây là một lý do quan trọng để DOP quan tâm đến **mẫu truy cập**, không chỉ số lượng class.

### 8.2. SoA có chi phí quản lý

Nếu các cột được lưu riêng, cần giữ bất biến:

- Mọi cột cùng số phần tử hoặc có mapping rõ ràng.
- Cùng chỉ số mô tả cùng thực thể.
- Thêm/xóa phải cập nhật các cột liên quan và chỉ mục ID.
- Khi sort/nén/chuyển chunk, mapping entity ID sang vị trí được cập nhật.

Với API được nhiều system sử dụng, nên đóng gói thao tác thay đổi cấu trúc và kiểm tra bất biến tại ranh giới thay vì rải việc thêm/xóa trên từng mảng ở nhiều nơi.

### 8.3. Không nên sao chép SoA trước mỗi lần tính nếu không cần

Một hệ thống nhận đối tượng, chuyển sang SoA, chạy một kernel vector rồi chuyển lại đối tượng mỗi frame có thể tốn nhiều thời gian cấp phát/sao chép. Hãy đo **toàn bộ pipeline**, gồm cả chi phí chuyển layout.

SoA có thể có lợi rõ hơn khi được sử dụng làm biểu diễn chính qua nhiều lượt xử lý, hoặc khi chi phí chuyển đổi được khấu hao trên nhiều phép tính.

## 9. ECS, chunk và ranh giới cập nhật

Trong **Entity-Component-System (ECS)**:

- **Entity** thường là ID.
- **Component** là dữ liệu, ví dụ Position hoặc Velocity.
- **System** xử lý những entity có các component cần thiết.

Một MovementSystem có thể nhận các chunk chứa Position và Velocity, sau đó áp dụng cùng kernel lên vùng dữ liệu của mỗi chunk:

~~~text
Archetype Position + Velocity:

  Chunk 0: Position[] + Velocity[]
  Chunk 1: Position[] + Velocity[]
  Chunk 2: Position[] + Velocity[]

MovementSystem:
  for each matching chunk:
      apply vector kernel to numeric arrays
~~~

Lợi ích tiềm năng:

- Giảm tìm component từng entity.
- Giữ dữ liệu cùng loại gần nhau.
- Cung cấp đầu vào đồng nhất cho vector kernel.
- Cho phép chia công việc theo khối khi cần song song.

Nhưng **không phải mọi ECS đều dùng archetype/chunk**, và không phải mọi truy cập component đều liên tục. Một số ECS dùng sparse set, bảng chỉ mục hoặc bố trí khác; cần kiểm tra implementation cụ thể.

### 9.1. Chunk size và vector species

Nếu chunk có N phần tử, kernel có thể xử lý:

\[
\left\lfloor\frac{N}{L}\right\rfloor
\]

vector đầy đủ, mỗi vector gồm L lane, rồi xử lý phần dư. Không bắt buộc chunk size phải chia hết cho L nếu đã có tail handling.

Chunk rất nhỏ có thể khiến overhead gọi kernel tương đối lớn; chunk quá lớn có thể tăng working set vượt cache. Đơn vị chunk nên được chọn từ dữ liệu thực tế, cache, số worker và chi phí duy trì ECS.

### 9.2. Đọc đồng thời và double buffering

Một system có thể ghi vào mảng vị trí trong lúc một system khác muốn đọc trạng thái ổn định của cùng frame. Cần có chiến lược rõ:

~~~text
Frame R:   read buffer A
           write buffer B

Sau khi ghi B hoàn tất và không còn người đọc trái phép:
           publish B

Frame R+1: read phiên bản mới
~~~

Việc hoán đổi tham chiếu không tự bảo đảm an toàn bộ nhớ; cần cơ chế đồng bộ để người đọc không nhìn thấy trạng thái ghi dở hoặc vùng đã tái sử dụng.

Data-Oriented Programming không cấm cập nhật tại chỗ. Nó yêu cầu **quyền sửa và thời điểm công bố phải được diễn đạt rõ**.

## 10. Mẫu thiết kế: kernel scalar và kernel vector cùng một hợp đồng

Một cách giảm phụ thuộc vào incubating API là giữ logic miền dữ liệu độc lập với cách thực thi:

~~~java
interface MotionKernel {
    void advance(float[] position, float[] velocity, float dt);
}

final class ScalarMotionKernel implements MotionKernel {
    @Override
    public void advance(float[] position, float[] velocity, float dt) {
        if (position.length != velocity.length) {
            throw new IllegalArgumentException("Độ dài không khớp");
        }
        for (int i = 0; i < position.length; i++) {
            position[i] += velocity[i] * dt;
        }
    }
}
~~~

Đường vector có thể là một implementation khác, ví dụ **VectorMotionKernel**, dùng FloatVector và cùng phép biến đổi logic.

~~~text
Business/data layer
       |
       v
   MotionKernel interface
       |
       +--> ScalarMotionKernel (không phụ thuộc module incubator)
       |
       +--> VectorMotionKernel (yêu cầu JDK + module phù hợp)
~~~

**Quan trọng:** chỉ đặt hai class cạnh nhau **không tự bảo đảm fallback** trên runtime thiếu module. Nếu artifact buộc runtime liên kết lớp VectorMotionKernel sớm, JVM vẫn có thể gặp lỗi liên kết hoặc không giải quyết được module.

Thiết kế triển khai thực tế có thể:

- Giữ scalar implementation trong module/artifact cơ sở không phụ thuộc Vector API.
- Đưa vector implementation vào **artifact hoặc source set tùy chọn** gắn với JDK mục tiêu.
- Chỉ tải/khởi tạo vector implementation sau khi xác định module khả dụng và cấu hình runtime phù hợp.
- Có kiểm thử rõ việc chạy **chỉ với scalar** trên runtime không có module incubator.

Nếu tất cả môi trường đều được kiểm soát chặt và cùng dùng một JDK có Vector API, có thể giữ code trong một module; khi đó sự phụ thuộc vào JDK phải được ghi thành yêu cầu triển khai chính thức.

### 10.1. Kiểm tra kết quả bằng một bộ kiểm thử chung

Các implementation cùng hợp đồng nên dùng chung kiểm thử:

1. Mảng rỗng.
2. Một phần tử.
3. Mảng ngắn hơn số lane.
4. Mảng dài đúng bằng số lane.
5. Mảng dài hơn số lane một phần tử.
6. Mảng có độ dài không chia hết cho số lane.
7. Hai mảng khác độ dài.
8. Dữ liệu âm, zero, giá trị rất nhỏ và rất lớn.
9. NaN/vô cực nếu hợp đồng cho phép.
10. So sánh dữ liệu đầu ra và trạng thái của đầu vào không được sửa.

Mục tiêu là đảm bảo tối ưu không làm thay đổi hành vi nghiệp vụ hoặc giả định về bộ nhớ.

## 11. Cấu hình dự án, IDE và CI

Ví dụ chạy trực tiếp từ terminal là bước dễ thấy nhất, nhưng ứng dụng thực thường được biên dịch và kiểm thử bằng công cụ build hoặc IDE.

### 11.1. Classpath và module path khác nhau

Với ví dụ classpath JDK 17, dùng:

~~~text
javac --add-modules jdk.incubator.vector VectorMotionDemo.java
java  --add-modules jdk.incubator.vector VectorMotionDemo
~~~

Với ứng dụng Java có **module-info.java**, module ứng dụng có thể khai báo phụ thuộc:

~~~java
module example.motion {
    requires jdk.incubator.vector;
}
~~~

Trong trường hợp modular build, cách trình biên dịch/runtime giải quyết module phụ thuộc còn chịu ảnh hưởng module path và lệnh khởi chạy. Cần kiểm tra **đồ thị module thực tế**, không sao chép nguyên lệnh classpath rồi cho rằng mọi cấu hình module path đều tương đương.

### 11.2. Cờ compile không tự lan sang test/run

Các chặng thường tồn tại riêng:

~~~text
IDE compile  ->  unit tests  ->  integration tests  ->  package  -> production
      |               |                |                  |
   chọn JDK        chọn JDK         chọn JDK           chọn JDK
   và module       và JVM args      và JVM args        và module
~~~

Nếu IDE cho thấy import **FloatVector** hợp lệ nhưng test runner không bật module, kiểm thử vẫn có thể thất bại. Tương tự, một container có JRE/image tối giản thiếu module cũng có thể không khởi chạy được dù CI build thành công.

Hãy kiểm tra riêng:

- JDK dùng để **compile**.
- JDK và JVM args của **unit test**.
- JDK và JVM args của **integration test/benchmark**.
- Runtime image và launch command trong **production**.

### 11.3. Gradle/Maven và Java toolchains

Trong một dự án dùng Gradle hoặc Maven, nên quản lý **version JDK cố định hoặc dải phiên bản đã kiểm chứng**, rồi truyền tùy chọn module đến đúng task biên dịch, test và chạy ứng dụng.

Tên task và cách khai báo phụ thuộc phiên bản công cụ build, plugin và kiểu dự án. Không nên khẳng định một đoạn cấu hình Groovy/Kotlin DSL/Maven duy nhất chạy được cho mọi repository mà chưa xem toolchain thực tế.

Đối với bài học này, yêu cầu quan trọng là **kiểm tra pipeline build**, không tự động sửa các cấu hình khác hoặc chạy lệnh trên một dự án không được chỉ định.

### 11.4. Cẩn trọng với --release

**javac --release** hữu ích khi biên dịch mã dùng API Java SE được bảo đảm cho một phiên bản nền. Tuy nhiên **incubating API không có cùng hợp đồng tương thích với API Java SE đã hoàn thiện**.

Không được chỉ thêm **--release 17** vào một build chạy JDK mới hơn rồi kết luận có thể sử dụng đúng Vector API JDK 17 và chạy trên mọi JDK 17. Kiểm tra khả năng hiển thị module và API thật sự trong cấu hình compile; nếu không hỗ trợ, biên dịch bằng JDK mục tiêu đã kiểm chứng.

### 11.5. Runtime image rút gọn

Ứng dụng có thể được phân phối bằng runtime image tạo từ tập module tối thiểu. Nếu image không chứa module Vector API, tùy chọn khởi chạy không thể tự làm nó xuất hiện.

Phải xác định các module được đóng gói vào image. Nếu tính năng vector là tùy chọn, kiểm thử nhánh scalar trên image không kèm module.

## 12. Tương thích phần cứng và phần mềm là hai câu hỏi khác nhau

Một chương trình có thể:

1. **Tương thích nguồn:** biên dịch được với tên API và chữ ký phương thức hiện có.
2. **Tương thích runtime:** liên kết và chạy được với module trong JVM đã triển khai.
3. **Tương thích kiến trúc:** chạy đúng trên CPU hoặc hệ thống đích.
4. **Có lợi về hiệu năng:** nhanh hơn baseline đối với dữ liệu và phần cứng cụ thể.

Bốn điều này không tương đương. Việc có module và chạy đúng không chứng minh code đã tận dụng chỉ thị SIMD phần cứng, hay nhanh hơn vòng lặp scalar do JIT tự vector hóa.

### 12.1. VectorSpecies không phải cam kết phần cứng

**SPECIES_PREFERRED** chọn một species được runtime ưu tiên cho kiểu dữ liệu đang xét. Hiệu năng vẫn phụ thuộc backend của JVM, CPU, cách áp dụng các toán tử và đường truy cập bộ nhớ.

Nếu cùng mã được chạy ở hai máy có độ rộng vector khác nhau, số lần lặp vector và kích thước tail có thể thay đổi. Vì vậy **không được viết logic nghiệp vụ phụ thuộc hằng số lane bằng 4 hoặc 8** khi dùng SPECIES_PREFERRED.

### 12.2. Mất tính tương thích do thay JDK

Khi nâng JDK, có thể xảy ra:

- Tên hoặc hành vi API incubator thay đổi.
- Một toán tử, overload hoặc khả năng backend khác đi.
- Module thay đổi trạng thái phát triển.
- Bộ tối ưu JIT hoặc cơ chế codegen thay đổi hiệu năng.

Quy trình nâng cấp phải gồm **compile lại, test correctness, kiểm tra module của runtime, benchmark và quyết định fallback**, ngay cả khi các đoạn mã khác của dự án không đổi.

### 12.3. Không dùng chi tiết CPU làm quy tắc nghiệp vụ

Độ rộng vector là chi tiết thực thi. Hợp đồng miền dữ liệu nên nói:

> “Cập nhật tất cả N thực thể hợp lệ, giữ nguyên thứ tự và định danh.”

Không nên nói:

> “Cập nhật các thực thể theo nhóm tám và bỏ các phần tử không đủ tám.”

Phần dư và species phải được kernel xử lý; chúng không được làm biến đổi ý nghĩa dữ liệu.

## 13. Cường độ số học, băng thông và giới hạn tốc độ

Một vòng lặp trên các mảng float lớn có thể ít phép toán hơn so với số byte phải đọc/ghi:

~~~text
Đối với mỗi phần tử trong mô hình đơn giản:

  đọc x:        khoảng 4 byte
  đọc velocity: khoảng 4 byte
  ghi x:        khoảng 4 byte
  phép tính:    một nhân, một cộng
~~~

Đây là **mô hình lưu lượng logic tối thiểu**; byte thật sự đi qua RAM còn phụ thuộc cache line, write allocation, cache reuse và hệ thống bộ nhớ. Với các mảng nhỏ nằm trong cache, giới hạn có thể khác hoàn toàn.

### 13.1. Compute-bound và memory-bound

- **Compute-bound:** thông lượng tính toán/lệnh là giới hạn nổi bật; SIMD có thể giúp khi phép toán phù hợp.
- **Bandwidth-bound:** dữ liệu đến CPU không đủ nhanh; giảm byte truyền, tái sử dụng cache hoặc dùng layout hợp lý có thể quan trọng hơn.
- **Latency-bound:** các lần truy cập phụ thuộc, chẳng hạn lần theo con trỏ, làm chương trình chờ từng địa chỉ.

Khi vòng scalar đã đạt gần băng thông bộ nhớ khả dụng, phiên bản Vector API có thể ít lợi ích. Điều đó không có nghĩa SIMD vô dụng, mà chỉ cho thấy **nút thắt hiện tại** không phải khả năng tính toán.

### 13.2. Phép đo cần có

Khi so sánh scalar và vector, hãy đo:

- Thông lượng phần tử/giây.
- Thời gian xử lý một batch và thời gian đầu-cuối.
- Kích thước working set nhỏ hơn, gần và lớn hơn cache.
- CPU utilization, cache miss và memory bandwidth khi công cụ có hỗ trợ.
- Chi phí cấp phát, GC và chuyển layout.
- Độ trễ p50/p95/p99 nếu ứng dụng là dịch vụ.
- Mức tiêu thụ tài nguyên khi chạy nhiều luồng.

Nếu phiên bản vector làm mỗi vòng lặp nhanh hơn nhưng toàn hệ thống phải chuyển dữ liệu AoS → SoA → AoS mỗi lần gọi, có thể không có lợi.

## 14. Benchmark Java Vector API đúng cách

Một chương trình in thời gian của một vòng lặp duy nhất thường không đủ để đánh giá JVM. JIT cần warmup; runtime có thể tối ưu mạnh các phép tính không dùng kết quả; bộ nhớ và GC cũng gây nhiễu.

Một quy trình hợp lý:

1. **Xác thực kết quả:** chạy cùng dữ liệu bằng scalar và vector, so theo hợp đồng.
2. **Warmup:** chạy đủ lần để JVM có cơ hội tối ưu mã.
3. **Dùng dữ liệu đại diện:** chiều dài mảng, phân phối giá trị, phần tử active và cấu trúc lưu trữ như production.
4. **Đảm bảo kết quả được sử dụng:** tránh benchmark bị loại bỏ phép tính.
5. **Giữ điều kiện công bằng:** cùng JDK, cùng JVM args, cùng CPU và chính sách luồng.
6. **Đo cả kernel và pipeline:** kernel riêng hữu ích, nhưng phải đo cả chuẩn bị dữ liệu và công bố kết quả.
7. **Kiểm tra biến thiên:** lặp lại phép đo và ghi chênh lệch thay vì tin một con số.

**JMH (Java Microbenchmark Harness)** là một công cụ thường dùng cho benchmark JVM; nên sử dụng benchmark harness có warmup, fork và cơ chế chống dead-code elimination phù hợp. JMH không tự chứng minh tính đúng đắn; kết quả vẫn cần test độc lập.

### 14.1. Những biến dễ làm sai benchmark

- Chỉ đo mảng vài phần tử, trong khi production xử lý hàng triệu phần tử.
- Đọc dữ liệu luôn nằm trong cache ở benchmark nhưng nằm ngoài cache trong thực tế.
- So scalar chạy trên JDK khác với vector.
- Đo vector sau warmup nhưng scalar trước warmup.
- Tạo mảng và khởi tạo dữ liệu trong phép đo khi mục đích chỉ so kernel.
- Không tính chi phí chuyển layout khi ứng dụng thực phải trả chi phí đó.
- Cố định số lane trong benchmark nhưng lại dùng SPECIES_PREFERRED ở production.
- Đo thông lượng trung bình mà bỏ qua p99 latency hoặc bộ nhớ đỉnh.

### 14.2. Một cách ghi kết quả rõ ràng

| Chỉ số | Scalar | Vector API | Ghi chú |
|---|---:|---:|---|
| JDK/runtime | ghi phiên bản | cùng phiên bản | Không trộn toolchain |
| Mảng N phần tử | N | N | Cùng dữ liệu |
| Thời gian kernel | đo thực tế | đo thực tế | Có warmup |
| Thời gian chuẩn bị layout | đo thực tế | đo thực tế | Quan trọng nếu có chuyển đổi |
| Tổng thời gian | đo thực tế | đo thực tế | Dùng để quyết định |
| Bộ nhớ đỉnh | đo thực tế | đo thực tế | Quan sát vùng trung gian |
| Kết quả đúng? | baseline | so với baseline | Bao gồm tail và dữ liệu biên |

Không tự điền những số hiệu năng giả định vào bảng rồi trình bày như số đo thực tế. Một kết luận đáng tin phải được gắn với môi trường JDK/CPU và workload cụ thể.

## 15. Chiến lược tương thích khi cần hỗ trợ nhiều JDK

Có thể xem xét ba chiến lược.

### 15.1. Chuẩn hóa một JDK đã được kiểm chứng

Nếu nhóm kiểm soát tất cả máy chủ và container, có thể chốt một bản JDK có module Vector API phù hợp, ghi rõ yêu cầu triển khai, cấu hình compile/test/run và test nâng cấp trước khi đổi phiên bản.

**Lợi ích:** dễ kiểm thử và quản lý tối ưu. **Chi phí:** phụ thuộc chặt vào API incubator và chu kỳ nâng cấp JDK.

### 15.2. Scalar baseline cho môi trường chung, vector tối ưu có điều kiện

Giữ kernel scalar với những API Java ổn định, đưa vector kernel vào thành phần tùy chọn như phần trước.

**Lợi ích:** có thể phục vụ runtime không chứa incubator. **Chi phí:** thêm nhánh triển khai, test và cấu hình module; cần tránh tải lớp vector khi module không khả dụng.

### 15.3. Dựa vào auto-vectorization khi phù hợp

Với vòng lặp số rất đơn giản, JIT có thể tự vector hóa, giúp dự án tránh phụ thuộc trực tiếp vào một incubating API. Tuy nhiên, không phải mọi vòng lặp đều được tự động vector hóa, và hành vi phụ thuộc JDK/CPU.

**Lợi ích:** bề mặt API đơn giản hơn. **Chi phí:** ít khả năng điều khiển trực tiếp kiểu phép toán vector và lựa chọn species.

### 15.4. So sánh quyết định

| Điều kiện dự án | Hướng cân nhắc đầu tiên |
|---|---|
| Có thể cố định một JDK/runtime | Thử Vector API và đo |
| Cần nhiều JDK, ít khả năng kiểm soát thiết bị | Scalar hoặc auto-vectorization baseline |
| Một kernel số chiếm phần lớn thời gian và dữ liệu liên tục | Benchmark vector kernel trên runtime mục tiêu |
| Dữ liệu nằm trong object graph rời rạc | Xem xét layout/locality trước |
| Chương trình bị giới hạn bởi I/O hoặc mạng | Tối ưu pipeline/I/O trước khi tối ưu SIMD |
| Nghiệp vụ yêu cầu kết quả bit-for-bit | Kiểm tra ngữ nghĩa số học và thứ tự trước khi đổi kernel |

Không nên chọn Vector API vì “JDK có module thì sẽ nhanh”. Hãy dùng nó khi đã biết kernel quan trọng, hợp đồng số học phù hợp và môi trường triển khai có thể được kiểm soát.

## 16. Những lỗi thường gặp

### 16.1. Quên --add-modules lúc chạy

Biên dịch thành công không có nghĩa runtime đã giải quyết module incubator. Hãy kiểm tra cả javac, test runner và java production; không chỉ IDE.

### 16.2. Dùng --enable-preview thay cho --add-modules

Preview feature và incubating module là hai cơ chế khác nhau. Vector API JDK 17 trong bài dùng module **jdk.incubator.vector** và cần nó được giải quyết đúng.

### 16.3. Dùng một JDK để compile và JDK khác để chạy

API incubator có thể thay đổi giữa các bản phát hành. Chỉ thành công ở bước compile không bảo đảm tương thích nhị phân hoặc runtime.

### 16.4. Cố định số lane mà quên SPECIES_PREFERRED có thể đổi

Một máy có thể ưu tiên species khác. Luôn lấy **SPECIES.length()** và xử lý tail; không bỏ các phần tử ở cuối.

### 16.5. Tải vector vượt biên mảng

Nếu N không chia hết L mà vẫn tải một vector đầy đủ cuối cùng, chương trình có thể lỗi phạm vi. Dùng **loopBound + scalar tail** hoặc **masked loads/stores**.

### 16.6. Các cột SoA bằng chiều dài nhưng lệch ID

Phép toán đúng số học vẫn sai nghiệp vụ nếu x[i] và velocity[i] thuộc hai thực thể khác nhau. Kiểm soát thêm/xóa/sắp xếp và ID mapping.

### 16.7. Coi Vector API là công cụ đồng bộ

Vector API không tạo transaction nguyên tử cho mảng. Nếu có reader khác, phải xác định quyền sở hữu và thời điểm công bố dữ liệu.

### 16.8. Cho rằng mọi CPU đều thực thi vector như nhau

Độ rộng ưu tiên, JIT backend và năng lực phần cứng khác nhau. Một runtime có thể chạy đúng nhưng không có lợi ích hiệu năng so với scalar.

### 16.9. So sánh số thực bằng một chính sách thiếu dữ liệu biên

Phép reduce, FMA, NaN hoặc signed zero có thể tạo khác biệt. Hợp đồng test phải quy định sai số và các giá trị đặc biệt.

### 16.10. Chỉ benchmark vòng kernel mà bỏ chi phí chuyển layout

Một hệ thống phải đóng gói dữ liệu trước/sau mỗi lần gọi có thể mất toàn bộ lợi ích của kernel vector. Đo end-to-end.

## 17. Quy trình áp dụng an toàn trong dự án

1. **Chốt JDK mục tiêu:** ghi rõ phiên bản, vendor và môi trường production.
2. **Kiểm tra module:** dùng java --list-modules hoặc --describe-module.
3. **Viết scalar baseline:** đơn giản, độc lập incubator và có test đầy đủ.
4. **Làm rõ hợp đồng:** ID, thứ tự, độ dài, trạng thái thiếu, sai số, quyền sửa.
5. **Chọn dữ liệu nóng:** xem xét mảng primitive liên tục hoặc SoA khi hợp lý.
6. **Viết kernel vector:** dùng species thay vì hằng số lane.
7. **Xử lý tail:** loopBound + scalar hoặc mask.
8. **Cấu hình toàn pipeline:** compiler, IDE, test runner, packaging, runtime image.
9. **Kiểm thử nhiều kích thước:** đặc biệt nhỏ hơn, bằng và không chia hết lane.
10. **Đo performance:** JMH/profiler trên máy mục tiêu, xét bandwidth và allocation.
11. **Kiểm tra phương án fallback:** môi trường không có module hoặc không đạt lợi ích.
12. **Khi nâng JDK:** biên dịch, kiểm thử và benchmark lại trước khi phát hành.

Điều kiện **đúng ngữ nghĩa** cần được chứng minh trước. Điều kiện **nhanh hơn** chỉ có thể được kết luận từ phép đo trong môi trường cụ thể.

## 18. Bài tập vận dụng

### Bài 1. Vì sao phải xác định JDK?

Một nhóm dùng JDK 17 để phát triển nhưng đóng gói ứng dụng chạy trên một runtime chưa được kiểm tra. Nhóm cho rằng chỉ cần thêm **--add-modules jdk.incubator.vector** là đủ.

**Câu hỏi:** giả định nào có thể sai và cần kiểm tra gì?

**Gợi ý:** Runtime có thể không có module hoặc có API incubator khác. Kiểm tra java/javac version, module runtime, image và biên dịch/kiểm thử trên JDK thực sự được hỗ trợ.

### Bài 2. Incubator khác preview

Một lập trình viên thêm **--enable-preview** nhưng vẫn gặp lỗi khi import **FloatVector**.

**Câu hỏi:** cần kiểm tra gì trước tiên?

**Gợi ý:** Kiểm tra module **jdk.incubator.vector** tồn tại không và module có được giải quyết bằng **--add-modules** trong cấu hình classpath phù hợp không. Preview không thay thế incubator.

### Bài 3. Tính phần dư

Một mảng có **N = 29** phần tử và VectorSpecies có **L = 8** lane.

**Câu hỏi:** có bao nhiêu vector đầy đủ, upperBound bằng bao nhiêu, và còn bao nhiêu phần tử scalar?

**Đáp án:** Có \(\lfloor29/8\rfloor=3\) vector đầy đủ, **upperBound = 24**, còn **5** phần tử cuối.

### Bài 4. Phạm vi lỗi khi không xử lý tail

Một kernel chỉ chạy vòng vector với **SPECIES.loopBound(N)** và không có vòng tail hoặc mask.

**Câu hỏi:** kết quả sai trong trường hợp nào?

**Gợi ý:** Khi N không chia hết số lane, các phần tử từ upperBound đến N−1 không được xử lý. Với mảng nhỏ hơn số lane, có thể không phần tử nào được xử lý.

### Bài 5. Thiết kế layout

Một đối tượng Entity chứa vị trí, vận tốc, tên dài và metadata. MovementSystem chỉ dùng vị trí và vận tốc trên hai triệu entity.

**Câu hỏi:** đề xuất một layout để thử Vector API và nêu chi phí bảo trì?

**Gợi ý:** SoA/chunk với x/y/vx/vy dạng primitive array; cần giữ các cột cùng chiều dài, cùng ID, xử lý thêm/xóa và chi phí chuyển layout.

### Bài 6. Giữ chính xác số thực

Một tác vụ tính tổng hàng triệu giá trị float chuyển từ scalar sang vector reduction và kết quả khác một vài đơn vị ở chữ số cuối.

**Câu hỏi:** đây có nhất thiết là bug không? Cần ghi điều gì trong hợp đồng?

**Gợi ý:** Chưa chắc, vì thứ tự cộng và làm tròn có thể đổi. Quy định sai số chấp nhận, NaN/vô cực và yêu cầu tái lập nếu có.

### Bài 7. Kiểm thử kết quả trên nhiều kích thước

Hãy đề xuất các độ dài mảng để kiểm tra một kernel khi số lane L có thể thay đổi giữa các máy.

**Gợi ý:** 0, 1, L−1, L, L+1, 2L−1, 2L, 2L+3, và một N lớn không chia hết L. Tính L từ species thực tế thay vì cố định 4/8.

### Bài 8. Tương thích nhiều runtime

Một thư viện phải chạy trên môi trường có và không có module incubator.

**Câu hỏi:** nên tổ chức code theo hướng nào?

**Gợi ý:** Giữ scalar core không phụ thuộc incubator; vector implementation trong thành phần tùy chọn, chỉ được tải khi môi trường/module tương thích; kiểm thử nhánh fallback độc lập.

### Bài 9. Compute-bound hay memory-bound?

Một vòng xử lý đã được vector hóa nhưng trên mảng rất lớn thời gian gần như không đổi; công cụ đo cho thấy băng thông RAM đã gần giới hạn.

**Câu hỏi:** vì sao SIMD không giúp nhiều và có hướng cải thiện nào?

**Gợi ý:** Bộ nhớ đang là nút thắt. Cân nhắc giảm byte đọc/ghi, tránh trường thừa, tái sử dụng cache, batching hoặc tối ưu thuật toán.

### Bài 10. Cấu hình CI

IDE biên dịch VectorMotionDemo thành công nhưng unit test và container production không chạy được.

**Câu hỏi:** cần đối chiếu những lớp cấu hình nào?

**Gợi ý:** JDK compile, test JVM, runtime/container, module availability, --add-modules, module path/classpath và runtime image có chứa module hay không.

### Bài 11. ECS và quyền sở hữu

MovementSystem ghi vào mảng Position, RenderSystem đọc cùng mảng. Hai system chạy trên các worker khác nhau.

**Câu hỏi:** Vector API có tự bảo đảm snapshot nhất quán không? Hãy nêu giải pháp.

**Gợi ý:** Không. Cần ranh giới pha, double buffering với quản lý reader, snapshot hoặc đồng bộ phù hợp; vectorization không thay thế ownership.

### Bài 12. Benchmark công bằng

Nhóm báo rằng vector kernel nhanh gấp hai lần scalar, nhưng mỗi lần gọi phải tạo hai mảng mới và chuyển dữ liệu từ đối tượng sang mảng.

**Câu hỏi:** cần đo thêm điều gì trước khi quyết định triển khai?

**Gợi ý:** Đo thời gian chuyển dữ liệu, bộ nhớ đỉnh, cấp phát/GC, tổng thời gian pipeline và mức chênh trên JDK/CPU production.

## Tổng kết

**Java Vector API** cho phép biểu diễn rõ những phép xử lý SIMD trên dữ liệu số, với các kiểu như **FloatVector**, **VectorSpecies** và **VectorMask**. Tuy nhiên, ví dụ trong bài dùng module incubator **jdk.incubator.vector** của JDK 17: sự tồn tại và tương thích của API phải được kiểm tra trên **JDK biên dịch, kiểm thử và chạy thực tế**. Cần cấu hình module đúng, xử lý tail an toàn, xác định hợp đồng số thực và có đường scalar khi cần.

Trong **DATA_ORIENTED_PROGRAMMING**, lợi ích của SIMD phụ thuộc vào cách dữ liệu được tổ chức và quyền truy cập được quản lý. Hãy bắt đầu từ bài toán và phép biến đổi rõ ràng, cân nhắc SoA/ECS/chunk để tăng tính cục bộ, rồi đo hiệu năng trên workload thật. **Đúng hợp đồng trước, đúng JDK sau, và chỉ kết luận nhanh hơn khi đã benchmark đầu-cuối.**
