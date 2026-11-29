# Pattern nguyên thủy trong record pattern: cách viết còn áp dụng hiện nay

> Cập nhật theo trạng thái OpenJDK ngày 29-11-2026. Record Patterns là tính năng ổn định từ Java 21. OpenJDK đã quyết định ngừng phát triển phần mở rộng primitive type pattern và loại bỏ nó khỏi JDK 28; draft preview lần sáu đã bị rút. Với mã mới, hãy dùng `var` để lấy component primitive theo đúng kiểu khai báo của record, sau đó kiểm tra hoặc chuyển đổi giá trị bằng biểu thức Java thông thường.

Record pattern cho phép kiểm tra một đối tượng có thuộc một kiểu record hay không và đồng thời tách các component của record thành biến mẫu. Khi component của record có kiểu nguyên thủy như `int`, `long`, `float` hoặc `double`, ta vẫn có thể lấy giá trị đó bằng `var` trong record pattern ổn định. Cần phân biệt cách này với phần mở rộng *primitive type patterns* từng cho phép chỉ định một kiểu nguyên thủy khác để kiểm tra khả năng chuyển đổi an toàn của component.

Hai cú pháp trông gần giống nhau nhưng có trạng thái khác nhau:

| Cú pháp | Ý nghĩa | Trạng thái hiện nay |
| --- | --- | --- |
| `Reading(var value)` | Tách component và để compiler suy luận kiểu khai báo của component | Ổn định từ Java 21 cùng Record Patterns |
| `Reading(double value)` khi component đã là `double` | Tách component bằng kiểu trùng với kiểu khai báo | Cú pháp kiểu nguyên thủy tường minh thuộc phần mở rộng preview; không nên dùng cho mã mới |
| `Reading(float value)` khi component là `double` | Thử khớp component `double` với primitive type pattern `float`, yêu cầu phép chuyển đổi an toàn | Thuộc Primitive Types in Patterns preview; đã bị rút khỏi lộ trình và bị loại khỏi JDK 28 |

## 1. Record pattern và component kiểu nguyên thủy

Record Patterns được hoàn tất trong Java 21 theo JEP 440. Một record pattern có tên kiểu record và danh sách component pattern theo đúng thứ tự khai báo component. Khi pattern khớp, Java gọi accessor tương ứng để lấy giá trị và tiếp tục kiểm tra từng component.

```java
record SensorReading(double temperature, int batteryPercent) {}

class SensorMonitor {
    static void inspect(Object candidate) {
        if (candidate instanceof SensorReading(var temperature, var batteryPercent)) {
            // temperature có kiểu double
            // batteryPercent có kiểu int
            if (temperature > 80.0 && batteryPercent < 10) {
                System.out.println("Cảnh báo: thiết bị quá nóng và pin yếu");
            }
        }
    }
}
```

Trong ví dụ, `var` không biến component thành `Object` và cũng không đóng gói giá trị thành wrapper. Compiler suy luận `temperature` là `double` và `batteryPercent` là `int`, đúng theo khai báo của record. Vì vậy có thể dùng trực tiếp các toán tử số học và so sánh dành cho primitive.

Đây là cách ổn định để phân rã record có component nguyên thủy. Nó hoạt động với `instanceof`, `switch` statement và `switch` expression khi kết hợp với Record Patterns.

## 2. Dùng var để suy luận kiểu component

`var` trong danh sách component của record pattern có nghĩa là kiểu của biến mẫu được suy luận từ kiểu component tương ứng. Mỗi vị trí vẫn gắn với đúng component của record:

```java
record Measurement(long sequence, float voltage, boolean valid) {}

class MeasurementPrinter {
    static void printMeasurement(Object value) {
        if (value instanceof Measurement(var sequence, var voltage, var valid)) {
            // sequence: long
            // voltage: float
            // valid: boolean
            System.out.printf("#%d: %.2f V (valid=%s)%n", sequence, voltage, valid);
        }
    }
}
```

Không cần ghi lại kiểu primitive ở từng vị trí. Cách viết này còn giúp mã ít phụ thuộc vào chi tiết kiểu khi component được đổi từ `int` sang `long`: kiểu của biến mẫu sẽ được compiler suy luận lại theo khai báo record mới, còn các biểu thức sử dụng biến vẫn được kiểm tra kiểu ở compile time.

Nếu muốn thể hiện kiểu một cách tường minh, có thể dùng accessor sau khi đã khớp kiểu record:

```java
record Measurement(long sequence, float voltage, boolean valid) {}

class MeasurementAccessor {
    static void print(Object value) {
        if (value instanceof Measurement measurement) {
            long sequence = measurement.sequence();
            float voltage = measurement.voltage();
            boolean valid = measurement.valid();
            System.out.println(sequence + ": " + voltage + ", valid=" + valid);
        }
    }
}
```

Record pattern ngắn gọn hơn khi cần nhiều component hoặc cần mở rộng thành pattern lồng nhau. Type pattern thông thường phù hợp khi chỉ cần giữ toàn bộ đối tượng và gọi một vài accessor.

## 3. Kết hợp record pattern với điều kiện nghiệp vụ

Nếu cần lọc theo giá trị primitive, hãy dùng `when` trong `switch` pattern hoặc biểu thức `if` sau khi đã tách component. Đây là cách ổn định để biểu diễn điều kiện nghiệp vụ mà không cần primitive type pattern.

```java
record Temperature(double celsius, int sensorId) {}

class TemperatureClassifier {
    static String classify(Object value) {
        return switch (value) {
            case null -> "Không có dữ liệu";
            case Temperature(var celsius, var sensorId) when celsius >= 80.0 ->
                "Cảm biến " + sensorId + ": quá nóng";
            case Temperature(var celsius, var sensorId) when celsius < 0.0 ->
                "Cảm biến " + sensorId + ": dưới điểm đóng băng";
            case Temperature(var celsius, var sensorId) ->
                "Cảm biến " + sensorId + ": " + celsius + " °C";
            default -> "Kiểu dữ liệu không được hỗ trợ";
        };
    }
}
```

`when` kiểm tra giá trị sau khi record pattern đã khớp. Biến `celsius` vẫn có kiểu `double`, còn `sensorId` có kiểu `int`. Các nhánh được sắp theo thứ tự cụ thể trước, tổng quát sau để mỗi trường hợp nhận đúng hành vi.

Record pattern có thể lồng nhau. Mỗi record con tiếp tục được phân rã bằng record pattern riêng:

```java
record Coordinate(double latitude, double longitude) {}
record Device(String id, Coordinate position, int batteryPercent) {}

class DeviceLocator {
    static void locate(Object value) {
        if (value instanceof Device(
                var id,
                Coordinate(var latitude, var longitude),
                var batteryPercent)) {
            System.out.printf(
                    "%s tại (%f, %f), pin %d%%%n",
                    id, latitude, longitude, batteryPercent);
        }
    }
}
```

`latitude` và `longitude` được suy luận là `double`; `batteryPercent` là `int`. Cấu trúc pattern thể hiện trực tiếp cấu trúc dữ liệu và tránh chuỗi lời gọi accessor lồng nhau.

## 4. Phân biệt var pattern ổn định và primitive type pattern preview

Phần mở rộng Primitive Types in Patterns từng cho phép một primitive type pattern ở component để kiểm tra liệu giá trị component có thể chuyển đổi an toàn sang kiểu primitive được nêu hay không. Ví dụ lịch sử sau có record component kiểu `double`, nhưng pattern thử khớp theo `float`:

```java
// Ví dụ lịch sử: chỉ hoạt động với preview Primitive Types in Patterns
record Cup(double volume) {}

class LegacyPrimitivePatternExample {
    static void inspectWithPrimitivePatterns(Object value) {
        if (value instanceof Cup(float volume)) {
            System.out.println("Có thể biểu diễn chính xác bằng float: " + volume);
        }
    }
}
```

Trong preview đó, `Cup(float volume)` không đơn thuần ép kiểu mọi giá trị `double` sang `float`. Pattern chỉ khớp khi phép chuyển đổi là an toàn theo quy tắc của preview; ví dụ giá trị không thể chuyển đổi mà mất thông tin sẽ không khớp. Đây là khác biệt với ép kiểu `(float) value`, vốn có thể làm tròn hoặc tràn phạm vi.

Không sử dụng cú pháp này trong mã mới. Primitive type patterns chỉ tồn tại dưới dạng preview từ JDK 23 đến JDK 27 và đã bị OpenJDK quyết định ngừng phát triển vào tháng 11-2026. Draft JEP 8393282 cho preview lần sáu bị rút; OpenJDK thông báo tính năng sẽ bị loại khỏi JDK 28 và không còn dùng được ở bản phát hành đó, kể cả khi bật `--enable-preview`. Record Patterns và `var` component patterns vẫn là tính năng ổn định.

## 5. Thay thế kiểm tra chuyển đổi bằng logic tường minh

Nếu chương trình cần biết một component `double` có thể biểu diễn chính xác bằng `float` hay không, hãy tách component bằng `var`, sau đó viết phép kiểm tra rõ ràng theo yêu cầu nghiệp vụ:

```java
record Cup(double volume) {}

class CupInspector {
    static void inspectCup(Object value) {
        if (value instanceof Cup(var volume)) {
            float asFloat = (float) volume;

            boolean exactlyRepresentable = Double.isFinite(volume)
                    && Double.compare((double) asFloat, volume) == 0;

            if (exactlyRepresentable) {
                System.out.println("Giá trị float chính xác: " + asFloat);
            } else {
                System.out.println("Không thể biểu diễn chính xác bằng float: " + volume);
            }
        }
    }
}
```

Phép kiểm tra trên thực hiện chuyển đổi sang `float`, chuyển kết quả trở lại `double` rồi so sánh với giá trị ban đầu. `Double.isFinite` loại trừ `NaN` và vô cực; `Double.compare` cũng phân biệt `-0.0` với `+0.0`. Nếu yêu cầu chỉ là giới hạn miền giá trị thay vì giữ nguyên chính xác từng bit, hãy kiểm tra giới hạn nghiệp vụ tương ứng trước khi ép kiểu.

Không nên dùng phép ép kiểu rồi mặc định kết quả luôn hợp lệ. Với chuyển đổi số, cần quyết định rõ chương trình chấp nhận làm tròn, tràn phạm vi, `NaN` và vô cực như thế nào.

## 6. Null và thứ tự component

Giá trị `null` không khớp với record pattern ở cấp ngoài. Nếu đối tượng đầu vào có thể là `null`, hãy xử lý trường hợp này riêng, ví dụ bằng `case null` trong `switch` hoặc kiểm tra `value != null` trước `instanceof`.

Các component được khớp theo đúng thứ tự trong khai báo record, không theo tên biến mẫu:

```java
record Range(int minimum, int maximum) {}

class RangeQuery {
    static boolean contains(Object value, int candidate) {
        return value instanceof Range(var minimum, var maximum)
                && candidate >= minimum
                && candidate <= maximum;
    }
}
```

Trong ví dụ, vị trí đầu là `minimum`, vị trí thứ hai là `maximum`. Vì cả hai component đều là `int`, compiler suy luận hai biến mẫu có kiểu `int`. Record pattern không tự xác minh bất biến `minimum <= maximum`; nếu đây là điều kiện bắt buộc, hãy bảo đảm nó trong constructor của record hoặc kiểm tra rõ ràng trong logic sử dụng.

## 7. Trạng thái theo phiên bản Java

| Phiên bản | Record Patterns | Primitive Types in Patterns |
| --- | --- | --- |
| Java 21 | Ổn định theo JEP 440 | Chưa có phần mở rộng primitive type pattern |
| Java 23 | Ổn định | Preview lần 1, JEP 455 |
| Java 24 | Ổn định | Preview lần 2, JEP 488 |
| Java 25 | Ổn định | Preview lần 3, JEP 507 |
| Java 26 | Ổn định | Preview lần 4, JEP 530 |
| Java 27 | Ổn định | Preview lần 5, JEP 532 |
| Java 28 | Ổn định | OpenJDK đã quyết định loại bỏ phần mở rộng; draft preview lần 6 (JEP 8393282) bị rút, tính năng sẽ không có trong bản phát hành JDK 28 |

Ở JDK 27, primitive type patterns vẫn là preview và muốn thử nghiệm phải bật preview cho cả biên dịch lẫn chạy. Tuy nhiên, OpenJDK đã thông báo ngừng phát triển tính năng và loại bỏ nó khỏi JDK 28. Lý do được nêu là định nghĩa chuyển đổi số chính xác cần được xem xét cùng hướng phát triển kiểu số mới của Project Valhalla; chốt quy tắc hiện tại có thể quá sớm. Vì vậy không nên bắt đầu dự án hoặc thiết kế API mới dựa trên cú pháp preview này. Khi nâng cấp JDK, mã phụ thuộc vào primitive type patterns cần được chuyển sang record pattern dùng `var` và các phép kiểm tra/chuyển đổi tường minh.

Với mã hiện đại, có thể sử dụng Record Patterns và `var` component patterns mà không bật preview trên JDK 21 trở lên. Kiểm tra lại `--release` của dự án để bảo đảm cú pháp được hỗ trợ bởi JDK mục tiêu.

## Tài liệu tham khảo

- [JEP 440 — Record Patterns (Java 21, tính năng ổn định)](https://openjdk.org/jeps/440)
- [Oracle Java 27 — Record Patterns](https://docs.oracle.com/en/java/javase/27/language/record-patterns.html)
- [JEP 455 — Primitive Types in Patterns, instanceof, and switch (Java 23, preview lần 1)](https://openjdk.org/jeps/455)
- [JEP 532 — Primitive Types in Patterns, instanceof, and switch (Java 27, preview lần 5)](https://openjdk.org/jeps/532)
- [OpenJDK Inside Java — Withdrawing the Primitive Patterns Preview Feature, 11-11-2026](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/)
- [Thông báo trên Amber spec-experts — rút preview lần sáu và lý do liên quan đến hướng phát triển kiểu số](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/)
