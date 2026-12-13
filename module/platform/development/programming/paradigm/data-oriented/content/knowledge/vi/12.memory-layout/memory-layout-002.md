# Mảng đối tượng khác gì vùng dữ liệu nguyên thủy liên tiếp trong Java

Trong **DATA_ORIENTED_PROGRAMMING**, hai cấu trúc mang cùng ý nghĩa nghiệp vụ có thể dẫn tới cách CPU đọc bộ nhớ rất khác nhau. Một mảng `Reading[]` chứa **tham chiếu** đến nhiều đối tượng `Reading`; một mảng `float[]` hoặc `int[]` chứa **giá trị nguyên thủy** của các phần tử trong vùng dữ liệu của chính mảng đó. Sự khác biệt này liên quan trực tiếp đến số lần truy cập gián tiếp, cache, quản lý bộ nhớ và chi phí xử lý theo lô.

Bài thuộc chương **Bố trí bộ nhớ**. Mục tiêu không phải khẳng định “đối tượng luôn chậm” hay “mảng nguyên thủy luôn nhanh”, mà là hiểu mô hình lưu trữ, xác định mẫu truy cập thường xuyên và lựa chọn biểu diễn có hợp đồng rõ ràng. Tư duy lấy dữ liệu làm trung tâm vẫn ưu tiên dữ liệu có nghĩa, ít trạng thái biến đổi khó kiểm soát và phép xử lý tách khỏi nguồn dữ liệu; khi đường xử lý nóng cần tốc độ, ta mới xem xét bố trí liên tiếp, tính cục bộ, ECS, batch và SIMD.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích sự khác biệt giữa `int[]`, `Integer[]`, `Reading[]` và một tập mảng nguyên thủy biểu diễn nhiều trường dữ liệu.
- Phân biệt **mảng tham chiếu nằm liên tiếp** với việc **các đối tượng được tham chiếu có nằm liên tiếp hay không**.
- Ước lượng dung lượng dữ liệu ở mức mô hình, nhận diện ảnh hưởng của header, padding, kích thước tham chiếu và boxing mà không coi các con số đó là đặc tả chung của Java.
- Viết chương trình Java 17 minh họa hai biểu diễn cùng dữ liệu, chuyển đổi giữa chúng và kiểm tra tính đúng đắn.
- Phân tích hiệu ứng tới CPU cache, TLB, GC, vectorization và các phép quét theo lô.
- Đưa ra quyết định dùng AoS, SoA, mảng phẳng hay object theo workload, độ rõ ràng của hợp đồng và benchmark.

## 2. Một hàng dữ liệu, hai kiểu bố trí

Giả sử mỗi điểm đo có `temperature` và `humidity`. Một cách viết Java quen thuộc:

```java
record Reading(float temperature, float humidity) {}

Reading[] readings = {
    new Reading(21.5f, 61.0f),
    new Reading(22.25f, 63.0f),
    new Reading(19.0f, 59.0f)
};
```

`record` giúp biểu diễn một giá trị có hai trường; mỗi phần tử của `readings` là một **tham chiếu tới đối tượng `Reading`**, không phải hai số `float` được nhúng trực tiếp vào các ô của mảng. Các tham chiếu nằm trong vùng phần tử của mảng; các đối tượng `Reading` có vùng lưu trữ riêng và không được ngôn ngữ Java cam kết nằm cạnh nhau.

Một biểu diễn khác là hai mảng nguyên thủy tương ứng:

```java
float[] temperatures = {21.5f, 22.25f, 19.0f};
float[] humidities    = {61.0f, 63.0f, 59.0f};

// Bản ghi thứ i được biểu diễn bởi:
// (temperatures[i], humidities[i])
```

Ở đây, phần tử `float` được lưu trong vùng phần tử của chính mảng `float[]`. Trên các JVM phổ biến như HotSpot, vùng phần tử của một mảng nguyên thủy là một dãy giá trị cùng kiểu nằm liên tiếp trong bộ nhớ. Nhưng hai mảng `temperatures` và `humidities` **không nhất thiết** nằm sát nhau; liên hệ giữa hai trường được duy trì bằng **cùng chỉ số `i`**.

```text
Reading[] (mảng tham chiếu):

  mảng readings
  +---------+---------+---------+
  |  ref 0  |  ref 1  |  ref 2  |
  +----+----+----+----+----+----+
       |         |         |
       v         v         v
   Reading    Reading    Reading
   [t, h]     [t, h]     [t, h]
   (mỗi object có header và chỗ chứa trường)

Hai mảng float[]:

  temperatures: [21.5][22.25][19.0]
  humidities:   [61.0][63.0 ][59.0]
                    cùng chỉ số i
```

Hình không mô tả địa chỉ vật lý thật. GC có thể di chuyển đối tượng, và các object có thể tình cờ nằm gần nhau ở một thời điểm. **Không có hợp đồng Java nào bảo đảm các object trong `Reading[]` nằm liên tiếp chỉ vì các tham chiếu nằm liên tiếp.**

## 3. Phân biệt `int[]`, `Integer[]` và `Object[]`

Trước khi so sánh kiểu dữ liệu phức tạp, cần hiểu ba loại mảng thường bị nhầm:

| Cấu trúc | Phần tử thực sự nằm trong mảng | Có `null` ở vị trí phần tử? | Điểm đáng chú ý |
| --- | --- | --- | --- |
| `int[]` | Các giá trị `int` 32 bit | Không | Mỗi phần tử giữ giá trị nguyên thủy trực tiếp |
| `long[]`, `double[]`, `float[]` | Giá trị nguyên thủy cùng kiểu | Không | Dữ liệu số có kích thước phần tử xác định |
| `Integer[]` | Các tham chiếu tới `Integer` | Có | Đọc giá trị thường cần giải tham chiếu và unbox |
| `Reading[]` | Tham chiếu tới `Reading` | Có | Object chứa các trường; không được nhúng vào slot của mảng |
| `Object[]` | Tham chiếu tới các object thuộc nhiều lớp | Có | Có thể cần kiểm tra kiểu và giải tham chiếu |

`ArrayList<Integer>` là một trừu tượng collection tiện lợi, nhưng không tương đương `int[]`: cách cài đặt phổ biến của nó dùng một mảng tham chiếu tới `Integer`, cùng chi phí boxing/unboxing và quản lý đối tượng tùy trường hợp. `Integer.valueOf` có thể **tái sử dụng một số đối tượng** theo cơ chế cache nên không được tính máy móc rằng *mỗi phần tử Integer luôn có một object mới*. Tuy nhiên, về mô hình kiểu, `Integer[]` vẫn lưu **tham chiếu**, không lưu trực tiếp các bit của `int` trong từng slot.

```java
int[] primitive = {1, 2, 3};
Integer[] boxed = {1, 2, 3};

int x = primitive[0]; // Đọc giá trị int trong mảng
int y = boxed[0];     // Đọc tham chiếu, rồi unbox Integer

boxed[1] = null;      // Hợp lệ ở mức mảng tham chiếu
// int z = boxed[1];  // Nếu chạy sẽ ném NullPointerException khi unbox
```

Sự khác biệt không chỉ ở tốc độ: `null` có thể mang ý nghĩa “không có giá trị”, trong khi `int[]` luôn có một số ở mỗi vị trí. Nếu cần biểu diễn giá trị thiếu, có thể dùng **bitmap hiện diện** song song với mảng số, sentinel có hợp đồng rõ hoặc cấu trúc khác. Không nên loại bỏ thông tin nghiệp vụ chỉ để dùng mảng nguyên thủy.

## 4. Mô hình Java và chi tiết cài đặt JVM

Java quy định kiểu dữ liệu, chỉ số hợp lệ, tính an toàn kiểu và hành vi truy cập mảng. Nhưng **Java Language Specification/JVM Specification không hứa một số byte header hay địa chỉ vật lý cố định cho mọi object**. Vì vậy, khi nói về layout cần phân biệt:

1. **Đảm bảo ngữ nghĩa:** `int[]` là mảng các giá trị `int`, `Reading[]` là mảng các tham chiếu; các phần tử truy cập theo chỉ số, kiểm tra biên và kiểu.
2. **Cách cài đặt thường gặp:** HotSpot đặt vùng phần tử nguyên thủy trong payload mảng, còn object độc lập có header và vùng trường; tham chiếu có thể được nén (*compressed ordinary object pointers*, thường gọi compressed oops) tùy cấu hình và kích thước heap.
3. **Tối ưu của JIT/GC:** JVM có thể dùng escape analysis, scalar replacement, di chuyển/compact đối tượng hoặc tối ưu vòng lặp. Mã nguồn có `new` không đồng nghĩa chắc chắn sinh một object tồn tại trên heap trong **mọi** trường hợp; nhưng một mảng thực sự chứa các tham chiếu có thể quan sát tới nhiều đối tượng là một tình huống khác với object cục bộ không thoát.

Một layout giả định cho một object `Reading` trên một cấu hình HotSpot 64 bit có nén tham chiếu và căn hàng 8 byte có thể gồm:

```text
Reading object:
  object header               khoảng 12 byte (giả định)
  temperature (float)          4 byte
  humidity (float)             4 byte
  padding để căn hàng          4 byte
  ------------------------------------
  tổng minh họa               24 byte
```

**Con số trên chỉ là ví dụ giả định**, không phải hợp đồng của Java. Kích thước header, cách sắp trường, alignment, nén tham chiếu và các chế độ header của JVM có thể thay đổi theo phiên bản, tùy chọn và nền tảng. Muốn báo cáo kích thước thực của một object trên môi trường cụ thể, cần đo bằng công cụ phù hợp với JVM đang chạy và diễn giải kết quả cẩn thận.

## 5. Ước lượng dung lượng: một triệu điểm đo

Lấy `n = 1.000.000` bản ghi, mỗi bản có hai trường `float`. Chỉ xét payload và một số thành phần cố định để có cảm nhận bậc độ lớn:

| Biểu diễn | Payload/chi phí minh họa | Ước lượng với `n = 1.000.000` |
| --- | --- | --- |
| `float[] temperatures` + `float[] humidities` | `2 × n × 4` byte, cộng header/căn hàng của 2 mảng | **8 MB** payload số |
| Một `float[]` phẳng `[t0,h0,t1,h1,...]` | `2 × n × 4` byte, cộng header/căn hàng của 1 mảng | **8 MB** payload số |
| `Reading[]` trỏ đến một triệu object | `n × kích thước tham chiếu` + `n × kích thước Reading`, cộng header mảng | Ví dụ **khoảng 28 MB** nếu tham chiếu 4 byte và mỗi object 24 byte |
| `Integer[]` thay `int[]` | Mảng tham chiếu + object Integer được tham chiếu, phụ thuộc cache và chia sẻ | Không có một kích thước cố định suy ra từ số phần tử |

Ở bảng này **MB** dùng theo hệ thập phân (`1 MB = 1.000.000 byte`). Con số `28 MB` cho `Reading[]` đến từ giả định `4 MB` slot tham chiếu và `24 MB` các object; bỏ qua header mảng, metadata của allocator và các yếu tố runtime khác. Nếu không dùng nén tham chiếu, slot có thể lớn hơn; nếu header/alignment khác, kích thước object cũng khác.

Không nên hiểu `float[]` **luôn** tiết kiệm đúng một tỷ lệ cố định. Nếu mỗi bản ghi có ID chuỗi, trường tùy chọn, danh sách con hoặc cần các ràng buộc khác, phải tính cả index, bitmap hiện diện, đối tượng chia sẻ và chi phí chuyển dạng. Dù vậy, ví dụ cho thấy **một triệu header object và một triệu tham chiếu** có thể tạo overhead đáng kể so với chỉ lưu vài cột số.

### Dung lượng khác với băng thông truy cập

Tổng byte trên heap chỉ là một phần câu chuyện. Nếu thuật toán chỉ đọc nhiệt độ:

- Với `Reading[]`, CPU thường cần đọc một tham chiếu rồi truy cập trường `temperature` của object được tham chiếu; các object có thể nằm trên nhiều dòng cache hoặc trang nhớ.
- Với `float[] temperatures`, CPU có thể đọc liên tiếp các giá trị nhiệt độ, ít kéo theo trường `humidity` không dùng tới.
- Với `float[]` **xen kẽ** `[t0,h0,t1,h1,...]`, dữ liệu vẫn liên tiếp nhưng phép quét chỉ nhiệt độ phải đi qua vị trí xen kẽ của độ ẩm.

Cùng một lượng phần tử nhưng số byte cần tải lên các cấp cache và số lần truy cập gián tiếp có thể khác. Cache line có kích thước tùy CPU (64 byte là một ví dụ thông dụng); không nên dự đoán chính xác số cache miss chỉ bằng sơ đồ.

## 6. Tính cục bộ, indirection, TLB và GC

Việc chuyển từ mảng đối tượng sang dữ liệu số liên tiếp có thể tác động tới nhiều phần của hệ thống:

| Cơ chế | Mảng tham chiếu tới object | Mảng nguyên thủy liên tiếp |
| --- | --- | --- |
| **Indirection** | Cần đọc tham chiếu trước khi đọc trường object | Đọc trực tiếp phần tử theo offset chỉ số trong array |
| **Spatial locality** | Các tham chiếu liền nhau nhưng object có thể rải rác | Phần tử cùng mảng nằm kế tiếp trong payload của array trên JVM phổ biến |
| **CPU cache** | Có thể kéo theo header và trường không cần thiết của object | Có thể tập trung vào các giá trị được dùng thường xuyên |
| **TLB** | Dữ liệu rải trên nhiều trang có thể tăng tập trang truy cập | Truy cập tuần tự có thể tái sử dụng bản dịch trang tốt hơn |
| **GC** | Nhiều object để quản lý và có thể cần quét tham chiếu | Ít object hơn cho cùng payload số; mảng nguyên thủy không chứa tham chiếu phần tử |
| **Vectorization** | Truy cập qua con trỏ và kiểm tra null có thể làm vòng lặp phức tạp | Kiểu và bố trí số đồng nhất thường thuận lợi hơn cho tự vector hóa |

Đây là **cơ hội cải thiện**, không phải kết luận vô điều kiện. Nếu thuật toán thường dùng **toàn bộ các trường** của từng object và số bản ghi ít, mô hình object có thể phù hợp và chi phí chuyển dữ liệu sang cột khó thu hồi. JVM cũng có nhiều tối ưu như inlining, escape analysis và prefetch ở các lớp phần cứng; hiệu năng đo được phụ thuộc cách viết vòng lặp, phiên bản JVM, dữ liệu và bộ xử lý.

**Nhắc lại về TLB:** TLB cache **bản dịch địa chỉ ảo sang vật lý**, còn data cache giữ **dữ liệu**. Việc chạm nhiều trang có thể gây áp lực TLB, nhưng TLB miss khác page fault. Một `float[]` lớn vẫn trải trên nhiều trang; lợi ích đến từ **kiểu truy cập và mức tái sử dụng**, không phải từ việc “mảng nguyên thủy không dùng TLB”.

## 7. Java 17: hai biểu diễn, cùng một phép biến đổi

Ví dụ hoàn chỉnh sau có thể đặt trong tệp `MemoryLayoutDemo.java` và chạy với **Java 17 trở lên**. Nó minh họa cùng tập điểm đo dưới hai dạng:

1. `Reading[]`: mảng tham chiếu đến các `record` có hai trường nguyên thủy.
2. `Columns`: một đối tượng quản lý hai mảng `float[]` riêng biệt, dùng cùng chỉ số.

Chúng ta sẽ tính tổng nhiệt độ và tạo phiên bản nhiệt độ nhân đôi mà **không sửa snapshot cũ**. Ví dụ ưu tiên tính đúng và hợp đồng dữ liệu; đây **không phải benchmark**.

```java
import java.util.Objects;

public class MemoryLayoutDemo {
    record Reading(float temperature, float humidity) {}

    static double sumFromRecords(Reading[] rows) {
        Objects.requireNonNull(rows, "rows");
        double sum = 0.0;
        for (Reading row : rows) {
            if (row == null) {
                throw new IllegalArgumentException("row must not be null");
            }
            sum += row.temperature();
        }
        return sum;
    }

    static final class Columns {
        private final float[] temperatures;
        private final float[] humidities;

        // Chỉ nhận mảng mới hoặc mảng nội bộ chỉ được chia sẻ để đọc.
        private Columns(float[] temperatures, float[] humidities) {
            if (temperatures.length != humidities.length) {
                throw new IllegalArgumentException("Mismatched column lengths");
            }
            this.temperatures = temperatures;
            this.humidities = humidities;
        }

        static Columns fromRecords(Reading[] rows) {
            Objects.requireNonNull(rows, "rows");
            float[] t = new float[rows.length];
            float[] h = new float[rows.length];

            for (int i = 0; i < rows.length; i++) {
                Reading row = Objects.requireNonNull(rows[i], "row");
                t[i] = row.temperature();
                h[i] = row.humidity();
            }
            // t và h mới được tạo, không còn alias ghi từ caller.
            return new Columns(t, h);
        }

        int size() {
            return temperatures.length;
        }

        double sumTemperatures() {
            double sum = 0.0;
            for (int i = 0; i < temperatures.length; i++) {
                sum += temperatures[i];
            }
            return sum;
        }

        Columns scaledTemperatures(float factor) {
            if (!Float.isFinite(factor)) {
                throw new IllegalArgumentException("Invalid factor");
            }

            float[] next = temperatures.clone();
            for (int i = 0; i < temperatures.length; i++) {
                float value = temperatures[i] * factor;
                if (!Float.isFinite(value)) {
                    throw new IllegalArgumentException("Non-finite result");
                }
                next[i] = value;
            }

            // Chia sẻ cột độ ẩm nội bộ: không có phương thức sửa cột này
            // và không để lộ mảng có thể ghi ra ngoài.
            return new Columns(next, humidities);
        }

        float[] temperatureCopy() {
            return temperatures.clone(); // copy-out, không lộ buffer gốc
        }
    }

    public static void main(String[] args) {
        Reading[] rows = {
            new Reading(21.5f, 61.0f),
            new Reading(22.25f, 63.0f),
            new Reading(19.0f, 59.0f)
        };

        Columns columns = Columns.fromRecords(rows);
        System.out.println(sumFromRecords(rows));   // 62.75
        System.out.println(columns.sumTemperatures()); // 62.75

        Columns doubled = columns.scaledTemperatures(2.0f);
        System.out.println(doubled.sumTemperatures()); // 125.5
        System.out.println(columns.sumTemperatures()); // 62.75

        // Sửa mảng tham chiếu ban đầu không sửa snapshot Columns.
        rows[0] = new Reading(50.0f, 61.0f);
        System.out.println(columns.sumTemperatures()); // 62.75

        // Sửa bản sao đầu ra cũng không tác động đến Columns.
        float[] exposedCopy = columns.temperatureCopy();
        exposedCopy[0] = 999.0f;
        System.out.println(columns.sumTemperatures()); // 62.75
    }
}
```

### Hợp đồng và giới hạn của ví dụ

- `record Reading` có các trường nguyên thủy và không cung cấp phương thức sửa, nhưng **mảng `Reading[]` vẫn mutable**: caller có thể thay thế phần tử hoặc gán `null`.
- `Columns.fromRecords` tạo hai mảng mới rồi nắm quyền sở hữu chúng. Đối tượng `Columns` không công khai phương thức sửa; `temperatureCopy()` trả bản sao bảo vệ.
- `scaledTemperatures` chỉ tạo lại cột bị thay đổi, **chia sẻ an toàn cột độ ẩm không đổi**. Đây là dạng chia sẻ cấu trúc đơn giản; không nên làm như vậy nếu một nơi khác được phép sửa `humidities`.
- Ví dụ không xác thực miền nhiệt độ và độ ẩm theo yêu cầu thiết bị; ở hệ thống thật cần quy định miền, đơn vị, xử lý `NaN`/`Infinity` và bước giải mã đầu vào không tin cậy.
- Sử dụng `double` để cộng các giá trị `float` giảm một số sai số so với tích lũy trực tiếp bằng `float`, nhưng **không biến tổng dấu phẩy động thành số học chính xác tuyệt đối**. Nếu chọn thứ tự cộng khác hoặc áp dụng SIMD, kết quả làm tròn có thể khác.

**Không suy ra kết quả tốc độ** từ ví dụ ba phần tử. Hai vòng lặp có chi phí khác nhau, nhưng chỉ benchmark đủ lớn và hợp lệ mới cho biết lợi ích trên môi trường thực.

## 8. AoS, SoA và dạng phẳng xen kẽ

Các thuật ngữ bố trí dữ liệu thường xuất hiện trong lập trình hướng dữ liệu:

| Dạng | Ví dụ Java | Ưu điểm thường gặp | Đánh đổi |
| --- | --- | --- | --- |
| **AoS - Array of Structures** theo nghĩa khái niệm | `Reading[]` | Mỗi bản ghi có tên trường và hợp đồng riêng | Trong Java thường là mảng **tham chiếu tới object**, không phải một dãy struct inline như một số ngôn ngữ khác |
| **SoA - Structure of Arrays** | `float[] temperatures`, `float[] humidities` | Duyệt một trường số liên tiếp, tránh tải trường không cần | Cần giữ đồng bộ độ dài, cùng chỉ số và quy tắc xóa/chèn |
| **Mảng phẳng xen kẽ** | `float[] interleaved = {t0,h0,t1,h1,...}` | Một buffer số liên tiếp; có thể thuận tiện khi xử lý tất cả trường cùng bản ghi | Quét một trường phải đi theo stride, API truy cập kém tự mô tả |

### Mảng phẳng không đồng nghĩa với nhiều object

```java
float[] interleaved = {
    21.5f, 61.0f,
    22.25f, 63.0f,
    19.0f, 59.0f
};

int fieldCount = 2;
for (int i = 0; i < interleaved.length / fieldCount; i++) {
    float temperature = interleaved[2 * i];
    float humidity = interleaved[2 * i + 1];
    System.out.println(temperature + " / " + humidity);
}
```

Trên HotSpot, payload của mảng này là một dãy `float` liên tiếp. Ta tiết kiệm các object `Reading`, nhưng phải kiểm soát **số trường trên mỗi bản ghi**, phép tính offset và đồng nhất schema. Nếu có thêm trường tùy chọn hoặc định dạng thay đổi theo phiên bản, sử dụng chỉ số `2*i + 1` viết rải rác sẽ rất dễ sai; nên có hàm truy cập, kiểu bao bọc và kiểm thử hợp đồng.

### Khi truy cập tất cả trường thì sao?

Nếu mỗi bước cần `temperature` **và** `humidity` của cùng bản ghi, mảng phẳng xen kẽ có thể hữu ích vì hai số nằm gần nhau. Nếu chỉ đọc `temperature`, SoA với cột nhiệt độ riêng có thể tránh tải phần độ ẩm không cần. Nếu logic thường xử lý cả nhiều trường phức tạp (chuỗi, trạng thái nhiều biến thể, mảng con), mô hình object có thể giúp mã dễ đọc và việc chuyển về mảng nguyên thủy có thể không mang lại lợi ích.

Không có chiến lược layout tốt nhất cho **mọi thao tác**. Có thể lưu mô hình nghiệp vụ dưới dạng object dễ hiểu, rồi chỉ **chuyển khối dữ liệu cần tính toán** sang mảng số khi đo thấy phép chuyển đổi có lợi.

## 9. Java `int[][]` khác một ma trận phẳng

Một hiểu lầm khác là `int[][]` hoặc `double[][]` tự động tạo ra một khối chữ nhật liên tiếp như ma trận C kiểu `int rows[R][C]`. Trong Java, `int[][]` là **mảng các tham chiếu đến những mảng `int[]`**; từng hàng là một array riêng, có thể có độ dài khác nhau và có thể là `null`.

```java
int[][] jagged = {
    {1, 2, 3},
    {4},
    {5, 6}
};

System.out.println(jagged[0].length); // 3
System.out.println(jagged[1].length); // 1
```

Nếu cần ma trận chữ nhật `rows × cols` lưu trong **một mảng nguyên thủy duy nhất**, có thể dùng cách ánh xạ *row-major*:

```java
int rows = 3;
int cols = 4;
double[] matrix = new double[Math.multiplyExact(rows, cols)];

// Hàng r, cột c được lưu tại offset r * cols + c.
int r = 1;
int c = 2;
matrix[r * cols + c] = 7.5;
System.out.println(matrix[6]); // 7.5
```

Mã trên giả định `0 ≤ r < rows` và `0 ≤ c < cols`; các chỉ số phải được kiểm tra khi đến từ dữ liệu ngoài. `Math.multiplyExact` giúp phát hiện tràn số nguyên khi tính kích thước, nhưng các ràng buộc về kích thước cấp phát vẫn cần được hệ thống quản lý. Ma trận phẳng thuận lợi cho phép quét liên tiếp theo hàng; các bước quét theo cột có thể cần **blocking/tiling** để cải thiện locality.

## 10. Hợp đồng sở hữu và biến đổi dữ liệu

Chuyển từ object sang primitive arrays là thay đổi cách lưu, **không cho phép bỏ qua hợp đồng dữ liệu**. Ví dụ hai cột:

```text
temperatures[i] và humidities[i] thuộc cùng bản ghi thứ i.
0 <= i < count.
Hai cột luôn có count phần tử hợp lệ.
```

Nếu một hàm xóa phần tử `temperatures[10]` nhưng không xóa phần tử tương ứng trong `humidities`, hệ thống sẽ ghép sai hai giá trị. Trong hệ thống có ID, cần ánh xạ ổn định từ ID sang index hoặc có chính sách cập nhật/vô hiệu hóa index; **cùng vị trí mảng không tự tạo ra danh tính nghiệp vụ**.

Một cách thiết kế:

1. **Biên nhận:** giải mã input `unknown`/JSON, kiểm tra kiểu, đơn vị, ID và miền giá trị.
2. **Chuyển thành snapshot số:** tạo các mảng nguyên thủy theo schema, giữ quyền sở hữu một nơi. Nếu có trường thiếu, lưu chính sách rõ ràng (bitmap hoặc kiểu dữ liệu khác).
3. **Biến đổi thuần hoặc in-place có hợp đồng:** một hàm tính tổng chỉ đọc; một hàm cập nhật lô chỉ được ghi vào buffer do bước đó sở hữu độc quyền.
4. **Biên trả:** công bố kết quả với thứ tự, phiên bản và ý nghĩa xác định; không trả bộ đệm mutable nội bộ nếu muốn bảo đảm snapshot bất biến.

```mermaid
flowchart LR
    A["JSON / object nghiệp vụ"] --> B["Giải mã + kiểm tra hợp đồng"]
    B --> C["Snapshot mảng nguyên thủy"]
    C --> D["Vòng lặp / batch"]
    D --> E["Kết quả theo hợp đồng"]
    E --> F["API / lưu trữ / báo cáo"]
```

Cần xem chi phí chuyển đổi là một phần của pipeline. Nếu đầu vào vốn đã là một tập mảng nguyên thủy có quyền sở hữu rõ ràng, không cần dựng lại hàng triệu object chỉ để đi qua một lớp API rồi lại tách chúng ra. Ngược lại, nếu API cần các đối tượng giàu ý nghĩa và dữ liệu ít, dùng object trực tiếp có thể đơn giản hơn.

### Cấu trúc bất biến và cấp phát cục bộ

Không có mâu thuẫn giữa **giữ hợp đồng bất biến** và **dùng mảng mutable trong một bước tính**. Ví dụ `Columns.fromRecords` tạo một buffer cục bộ, điền các phần tử, rồi trả snapshot chỉ đọc bằng API. Điều quan trọng là **không có alias có quyền ghi** thoát ra ngoài và làm thay đổi trạng thái sau khi công bố. Còn ở đường xử lý cực nóng, có thể chuyển quyền sở hữu một buffer từ bước này sang bước khác theo giao thức rõ ràng để tránh copy.

## 11. Batch, ECS và SIMD: lợi thế gắn với mẫu truy cập

### Xử lý theo lô (*batch processing*)

Nếu cần cộng nhiệt độ cho một triệu điểm đo, một vòng lặp trên `float[] temperatures` duyệt cùng kiểu giá trị theo thứ tự địa chỉ, thường thuận lợi cho prefetch và khả năng giữ nhiều dữ liệu hữu ích trong cache. Nếu mỗi bản ghi còn phải truy cập mạng hoặc database, chi phí I/O có thể lấn át mọi khác biệt layout; nên tách I/O khỏi bước tính trước khi đo.

### Entity Component System (ECS)

Trong một ECS, các thực thể có component như `Position`, `Velocity`, `Health`. Một hệ thống chỉ cập nhật vị trí từ vận tốc có thể hưởng lợi khi hai tập component được bố trí thành mảng số hoặc các nhóm dữ liệu liên tiếp phù hợp cho vòng lặp. Tuy nhiên, ECS còn phải giải quyết **quan hệ entity ID ↔ slot dữ liệu**, thêm/xóa component, archetype, khả năng truy cập đa hệ thống và điều kiện đồng bộ. Không thể chỉ thay `Entity[]` bằng `float[]` rồi coi như đã xây ECS.

### SIMD và vectorization

Một phép tính `result[i] = a[i] + b[i]` trên các mảng số cùng kiểu có thể phù hợp để JVM hoặc thư viện vector hóa xử lý nhiều phần tử mỗi lệnh trên phần cứng có hỗ trợ. Nhưng việc mảng liên tiếp **không tự bảo đảm** JIT sẽ vector hóa:

- Điều kiện rẽ nhánh phức tạp, dữ liệu thiếu, phụ thuộc giữa các vòng lặp và cách xử lý ngoại lệ có thể hạn chế tối ưu.
- Một số API dùng Vector API trên các JDK phù hợp, nhưng cần đối chiếu phiên bản, trạng thái module và nền tảng khi triển khai; không nên coi đây là tính năng mặc định của mọi môi trường Java.
- Vectorization hoặc thay đổi thứ tự cộng dấu phẩy động có thể làm thay đổi **sai số làm tròn**. Cần kiểm tra sai số cho phép theo hợp đồng số học.

### Bộ nhớ ngoài heap

`ByteBuffer.allocateDirect` và các API truy cập vùng nhớ ngoài heap trong những phiên bản JDK phù hợp là lựa chọn khác khi cần tương tác I/O/native hoặc kiểm soát bố trí byte. Chúng **không phải cách thay thế miễn phí** cho mọi `float[]`: có chi phí quản lý vòng đời, quyền sở hữu, thứ tự byte, kiểm tra offset và truy cập có thể khác. Những lựa chọn này chỉ nên được đưa vào khi yêu cầu thực tế chứng minh lợi ích; một `float[]` trên heap đã là vùng payload số liên tiếp trong những JVM thông dụng.

## 12. Đo hiệu năng sao cho có thể tin được

Không nên so sánh `Reading[]` với `float[]` bằng cách chạy một vòng lặp đúng một lần rồi in `System.nanoTime()`. JVM có JIT, GC, tối ưu khởi tạo, warm-up và nhiều biến động của hệ điều hành. Một benchmark tốt cần:

1. **Cùng phép tính nghiệp vụ:** ví dụ tổng nhiệt độ của cùng tập `n` bản ghi, cùng quy tắc với NaN và thứ tự cộng.
2. **Phân biệt thời gian chuyển dạng với thời gian xử lý:** nếu mọi request bắt đầu ở `Reading[]`, chuyển sang SoA có chi phí; phải đo cả đường đi, không chỉ vòng lặp sau chuyển đổi.
3. **Dữ liệu đại diện:** dùng cỡ nhỏ/vừa/lớn, tần suất truy cập các trường, mật độ `null` nếu có, cách phân bố và mức tái sử dụng snapshot giống thực tế.
4. **Lặp đủ và khởi động JIT:** dùng một framework benchmark Java như **JMH** khi có thể; tránh tự suy ra kết luận từ một lần chạy.
5. **Chống tối ưu xóa công việc:** bảo đảm kết quả được tiêu thụ/kiểm chứng, tránh compiler loại bỏ phép tính không ảnh hưởng đến đầu ra.
6. **Đo nhiều chỉ số:** throughput, độ trễ, số byte cấp phát, số lần/pause GC, heap sử dụng sau GC, CPU cache misses và TLB-related counters nếu công cụ/nền tảng hỗ trợ.
7. **Xác định cấu hình JVM:** phiên bản JDK, bộ thu gom rác, heap, compressed oops, số luồng, kiến trúc CPU và các cờ ảnh hưởng tới kết quả.

Nên thử ít nhất ba workload:

| Workload | Câu hỏi cần kiểm tra |
| --- | --- |
| **Chỉ đọc một trường** | SoA có giảm dữ liệu thừa được đọc và cải thiện locality không? |
| **Đọc đầy đủ các trường** | Cấu trúc mảng phẳng xen kẽ hay object có lợi hơn khi dùng tất cả dữ liệu? |
| **Cập nhật và thêm/xóa bản ghi** | Chi phí giữ đồng bộ nhiều cột, cấp phát và GC có vượt lợi ích quét không? |

Nếu việc đọc tập dữ liệu không nằm trên đường nóng (ví dụ chỉ vài trăm bản ghi/giờ), chi phí phát triển và độ khó bảo trì của SoA có thể không đáng. Nếu một truy vấn quét hàng triệu bản ghi nhiều lần mỗi giây, chênh lệch về số lần giải tham chiếu và locality có thể đáng kể, nhưng vẫn cần số đo.

## 13. Sai lầm thường gặp

1. **Nghĩ `Reading[]` đặt các `Reading` liền nhau:** mảng chứa các **tham chiếu** liền nhau; không bảo đảm các object nằm cạnh nhau.
2. **Nghĩ object trong Java có kích thước cố định giữa các JVM:** header, alignment, nén tham chiếu và chiến lược GC khác nhau theo nền tảng/cấu hình.
3. **Dùng `Integer[]` nhưng tưởng đã dùng primitive array:** `Integer` là wrapper; unboxing và khả năng `null` thay đổi cả chi phí lẫn ngữ nghĩa.
4. **Coi `int[][]` là ma trận phẳng:** mỗi hàng là một `int[]` riêng; có thể không cùng độ dài.
5. **Chỉ xét số byte mà bỏ qua mẫu truy cập:** một mảng liên tiếp vẫn có thể chậm nếu thuật toán truy cập rời rạc hoặc phải tải nhiều trường không cần.
6. **Chuyển AoS sang SoA rồi không duy trì cùng chỉ số:** các cột lệch nhau làm sai dữ liệu dù từng mảng còn hợp lệ.
7. **Bỏ `null` và trường tùy chọn mà không đổi hợp đồng:** mảng primitive không chứa `null`, nên phải có biểu diễn thay thế có ý nghĩa.
8. **Tin rằng JIT luôn vector hóa mảng nguyên thủy:** kết quả phụ thuộc vòng lặp, kiểu số, JVM và CPU; cần đo.
9. **Sao chép mảng ở mọi giai đoạn rồi chỉ benchmark phép tính cuối:** chi phí chuyển đổi/cấp phát có thể ăn hết lợi ích.
10. **Tối ưu layout nhưng để lộ mảng mutable nội bộ:** phá bất biến và quyền sở hữu làm hệ thống khó kiểm thử, nhất là khi nhiều bước xử lý cùng dùng dữ liệu.
11. **Tưởng `new record(...)` luôn có cùng chi phí heap ở mọi trường hợp:** escape analysis và các tối ưu của JVM có thể làm thay đổi cấp phát thực tế.
12. **Đánh đồng cache miss, TLB miss và page fault:** đây là các cơ chế khác nhau; phải đo đúng nút thắt.

## 14. Bài tập vận dụng

Một nền tảng mô phỏng có **2 triệu thực thể**. Mỗi thực thể có `entityId`, tọa độ `x`, `y`, vận tốc `vx`, `vy` và trạng thái hoạt động. Phần lớn thời gian chạy dành cho phép `x += vx * dt`, `y += vy * dt` trên các thực thể đang hoạt động. Giao diện quản trị vẫn cần đọc đầy đủ từng bản ghi.

1. Thiết kế một mô hình hướng đối tượng với `Entity[]` (hoặc một `record[]` khi chỉ đọc) và một mô hình dữ liệu dạng SoA với mảng số. Mô tả rõ entity ID ánh xạ tới index như thế nào.
2. Với `x`, `y`, `vx`, `vy` dùng `float`, hãy tính dung lượng payload tối thiểu của bốn cột cho 2 triệu thực thể. So sánh với dung lượng mô hình `Entity[]` bằng **những giả định kích thước tham chiếu/object được ghi rõ** thay vì đưa ra số đo tuyệt đối.
3. Nếu trạng thái hoạt động được biểu diễn bằng một `boolean[]` hoặc bitmap, hãy giải thích cách bảo đảm lọc đúng thực thể. Không được lặng lẽ dùng `0` làm giá trị thiếu của tọa độ khi `0` là vị trí hợp lệ.
4. Viết một hàm `updatePositions` duyệt các cột theo lô, chỉ cập nhật thực thể hoạt động. Quy định API có sửa các mảng đầu vào hay trả snapshot mới; kiểm thử rằng các cột không bị lệch index.
5. Nêu cách xuất một `EntityView` cho UI từ SoA mà không tiết lộ các buffer mutable nội bộ. Xác định các phép chuyển dạng nào cần tính vào tổng thời gian request.
6. Thiết kế benchmark so sánh quét toàn bộ, quét một trường và thêm/xóa thực thể cho AoS/SoA/mảng phẳng. Nêu ảnh hưởng của JIT, cache, GC, số luồng và mức sử dụng SIMD.
7. Đối với hàng nghìn bản ghi nhỏ thay vì hàng triệu thực thể, bạn có còn chọn SoA không? Hãy đưa ra quyết định dựa trên tính rõ ràng của API và chi phí bảo trì.

**Gợi ý tính toán:** bốn cột `float[]` cho 2.000.000 phần tử mỗi cột có `4 × 2.000.000 × 4 = 32.000.000` byte (**32 MB** payload số), chưa tính header, dữ liệu ID, bitmap hoạt động và index. Nếu dùng `long[]` cho ID thì cần thêm `2.000.000 × 8 = 16.000.000` byte payload. Đây là phép tính phần tử, không phải số đo dung lượng heap thực tế.

**Ghi nhớ:** trong Java, `T[]` với `T` là một lớp/record thường lưu **tham chiếu đến object**, còn `int[]`, `float[]`, `double[]` lưu **giá trị nguyên thủy trong payload của mảng**. Chọn giữa object array, SoA và mảng phẳng dựa trên hợp đồng dữ liệu, cách truy cập và chi phí đo được; không đánh đổi tính nhất quán chỉ để tiết kiệm byte. Trên đường tính toán nóng, tính cục bộ và khả năng xử lý theo lô/SIMD có thể quan trọng, nhưng tính đúng và quyền sở hữu dữ liệu vẫn là nền tảng.
