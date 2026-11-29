# Trạng thái Vector API từ Java 23 đến Java 27

Vector API là API của JDK dành cho các phép tính SIMD (Single Instruction, Multiple Data): một lệnh có thể xử lý nhiều phần tử dữ liệu cùng lúc. API này giúp lập trình viên mô tả phép toán theo từng lane trong Java, sau đó JVM có thể biên dịch chúng thành lệnh vector phù hợp với CPU đang chạy.

**Tại ngày 29/11/2026, Vector API vẫn là incubator API.** Java 23 đưa API vào vòng incubator thứ tám qua JEP 469; JDK 27, bản phát hành GA mới nhất tại thời điểm này, tiếp tục ở vòng thứ mười hai qua JEP 537. API chưa trở thành một phần ổn định của Java SE và vẫn có thể thay đổi hoặc bị loại bỏ trong một JDK tương lai.

## 1. Vector API giải quyết vấn đề gì?

Một vòng lặp vô hướng thường xử lý từng phần tử một:

```java
for (int i = 0; i < a.length; i++) {
    result[i] = a[i] * b[i];
}
```

Với dữ liệu đủ lớn và các phép tính độc lập, CPU có thể xử lý nhiều phần tử trong một lệnh vector. Đây là SIMD. Ví dụ, một vector 256 bit có thể chứa tám giá trị `float` 32 bit; một phép nhân vector có thể nhân tám cặp giá trị trong cùng một thao tác phần cứng.

HotSpot có thể tự vector hóa một số vòng lặp, nhưng khả năng này phụ thuộc vào cấu trúc vòng lặp, dữ liệu, trình biên dịch JIT và kiến trúc CPU. Vector API cung cấp cách biểu đạt SIMD tường minh bằng Java để JVM có thể ánh xạ các phép toán sang tập lệnh vector được CPU hỗ trợ, chẳng hạn AVX trên x86-64 hoặc NEON trên AArch64. Khi một phép toán không thể được biên dịch thành lệnh vector trên nền tảng hiện tại, API có triển khai vô hướng dự phòng.

Vector API phù hợp để thử nghiệm hoặc tối ưu các đoạn tính toán số học có nhiều phần tử độc lập, chẳng hạn xử lý ảnh, tín hiệu, biến đổi mảng và một số kernel tính toán trong machine learning. Nó không tự động làm mọi chương trình nhanh hơn; lợi ích phải được đo trên dữ liệu và phần cứng thực tế.

## 2. Trạng thái qua các phiên bản Java

Vector API được phát triển qua nhiều vòng incubator. Mỗi vòng cho phép nhóm phát triển tiếp tục hoàn thiện thiết kế và triển khai, nhưng việc xuất hiện ở một JDK mới không đồng nghĩa API đã ổn định.

| JDK | JEP | Trạng thái |
|---|---:|---|
| Java 23 | [JEP 469](https://openjdk.org/jeps/469) | Incubator lần thứ 8 |
| Java 24 | [JEP 489](https://openjdk.org/jeps/489) | Incubator lần thứ 9 |
| Java 25 | [JEP 508](https://openjdk.org/jeps/508) | Incubator lần thứ 10 |
| Java 26 | [JEP 529](https://openjdk.org/jeps/529) | Incubator lần thứ 11 |
| Java 27 | [JEP 537](https://openjdk.org/jeps/537) | Incubator lần thứ 12 |

JDK 27 được phát hành ngày 15/09/2026. Release Notes của Oracle vẫn xếp Vector API vào nhóm **Twelfth Incubator** và gọi đây là một incubating API. Vì vậy, mô tả “incubator lần 8 ở Java 23” là đúng với thời điểm Java 23, còn khi cập nhật theo JDK GA mới nhất thì trạng thái cần ghi là “incubator lần 12 ở Java 27”.

Ở JDK 27, API nằm trong module `jdk.incubator.vector`. Các kiểu vector chuyên biệt hiện có là `ByteVector`, `ShortVector`, `IntVector`, `LongVector`, `FloatVector` và `DoubleVector`. Các thành phần thường dùng gồm:

- `Vector<E>` và các kiểu vector chuyên biệt: biểu diễn một dãy lane có cùng kiểu phần tử.
- `VectorSpecies<E>`: mô tả kiểu phần tử và hình dạng vector, từ đó xác định số lane.
- `VectorMask<E>`: xác định lane nào được tham gia vào phép toán hoặc truy cập bộ nhớ.
- `VectorShuffle<E>`: điều khiển việc sắp xếp hoặc di chuyển dữ liệu giữa các lane.
- `VectorOperators`: cung cấp các toán tử dùng trong những phép toán lane-wise.

Một vector có số lane cố định theo species của nó. Các vector tham gia cùng một phép toán lane-wise thông thường phải có cùng species để các lane tương ứng được ghép chính xác.

## 3. Incubator khác Preview và API ổn định như thế nào?

Ba trạng thái này có cơ chế sử dụng và mức cam kết khác nhau:

| Trạng thái | Ý nghĩa | Cách bật |
|---|---|---|
| Incubator | API thử nghiệm ở module `jdk.incubator.*`; thiết kế có thể thay đổi đáng kể hoặc bị loại bỏ | Thêm module bằng `--add-modules` hoặc khai báo `requires` trong module descriptor |
| Preview | Tính năng/API đang được lấy phản hồi trước khi ổn định; có thể thay đổi qua các vòng preview | Bật bằng `--enable-preview` và dùng đúng phiên bản JDK tương ứng |
| Stable Java SE API | API đã được chuẩn hóa trong Java SE | Không cần cờ incubator hay preview |

Vector API là **incubator**, không phải preview feature. Vì vậy, `--enable-preview` không bật module này. Khi dùng trên JDK 27, ứng dụng chạy trên classpath cần thêm module ở cả bước biên dịch và chạy:

```bash
javac --add-modules jdk.incubator.vector VectorMultiply.java
java --add-modules jdk.incubator.vector VectorMultiply
```

Ứng dụng có tên module khai báo phụ thuộc trong `module-info.java`:

```java
module com.example.app {
    requires jdk.incubator.vector;
}
```

Khi biên dịch hoặc chạy, JDK có thể hiển thị cảnh báo rằng ứng dụng đang sử dụng incubator module. Đây là tín hiệu về trạng thái thử nghiệm của API, không phải bằng chứng rằng chương trình đã bật một Java preview feature.

## 4. Ví dụ dùng API hiện có trong JDK 27

Ví dụ sau nhân hai mảng `float`. `SPECIES_PREFERRED` chọn species phù hợp với nền tảng đang chạy; `indexInRange` tạo mask cho phần tử còn lại ở cuối mảng, tránh truy cập ngoài phạm vi.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;
import java.util.Arrays;

public final class VectorMultiply {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    private VectorMultiply() {
    }

    public static void multiply(float[] left, float[] right, float[] result) {
        if (left.length != right.length || left.length != result.length) {
            throw new IllegalArgumentException("Các mảng phải có cùng độ dài");
        }

        for (int i = 0; i < left.length; i += SPECIES.length()) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, left.length);
            FloatVector a = FloatVector.fromArray(SPECIES, left, i, mask);
            FloatVector b = FloatVector.fromArray(SPECIES, right, i, mask);
            a.mul(b).intoArray(result, i, mask);
        }
    }

    public static void main(String[] args) {
        float[] left = {1.0f, 2.0f, 3.0f, 4.0f, 5.0f};
        float[] right = {2.0f, 3.0f, 4.0f, 5.0f, 6.0f};
        float[] result = new float[left.length];

        multiply(left, right, result);
        System.out.println(Arrays.toString(result));
    }
}
```

`SPECIES_PREFERRED` quan trọng đối với tính di động. Không phải CPU nào cũng hỗ trợ mọi độ rộng vector mà API mô tả. Chọn một độ rộng cố định như 512 bit có thể khiến JVM phải dùng đường thực thi vô hướng trên CPU chỉ hỗ trợ vector 256 bit. Species được nền tảng ưu tiên giúp thuật toán thích nghi tốt hơn với phần cứng hiện tại.

Mask cũng là một phần của thiết kế, không chỉ là cách xử lý phần tử dư. Mask cho phép tải, tính toán và ghi có điều kiện theo từng lane. Với ví dụ trên, những lane nằm ngoài độ dài mảng không được đọc hoặc ghi.

## 5. Giới hạn và cách đánh giá hiệu năng

Vector API mô tả phép toán theo SIMD, nhưng không bảo đảm mọi lần gọi đều tạo ra lệnh vector hoặc chạy nhanh hơn vòng lặp vô hướng. Hiệu quả phụ thuộc vào CPU, JDK, khả năng biên dịch JIT, kích thước dữ liệu, cách truy cập bộ nhớ và lượng công việc trong mỗi lane. Nếu nền tảng không hỗ trợ phép toán vector tương ứng, triển khai vô hướng có thể được dùng thay thế.

Trước khi đưa API vào một đoạn mã, nên kiểm tra các điểm sau:

1. **Đo trước khi tối ưu.** Xác định vòng lặp thực sự chiếm thời gian đáng kể; dùng JMH hoặc quy trình benchmark có warm-up, nhiều lần đo và dữ liệu đại diện.
2. **So sánh cùng một công việc.** Đối chiếu kết quả và thời gian của phiên bản scalar với phiên bản Vector API trên đúng JDK và phần cứng mục tiêu.
3. **Ưu tiên species của nền tảng.** Dùng `SPECIES_PREFERRED` trừ khi thuật toán có lý do rõ ràng để yêu cầu một shape cụ thể.
4. **Xử lý phần tử cuối bằng mask.** Không giả định kích thước mảng luôn chia hết cho số lane.
5. **Kiểm tra nhiều kiến trúc.** Một kết quả tốt trên CPU x86-64 không chứng minh cùng hiệu quả trên ARM hoặc CPU khác.
6. **Giữ phạm vi phụ thuộc nhỏ.** Cô lập phần triển khai dùng Vector API trong module nội bộ để có thể thay đổi hoặc thay bằng phiên bản scalar khi nâng cấp JDK.

API thường hữu ích nhất với vòng lặp có dữ liệu liên tục, nhiều phép toán độc lập và đủ lớn để bù chi phí xử lý. Vòng lặp nhỏ, nhiều nhánh, truy cập bộ nhớ rời rạc hoặc phụ thuộc kết quả giữa các vòng lặp có thể không thu được lợi ích. SIMD cũng không đồng nghĩa với chạy nhiều luồng: một lệnh vector xử lý nhiều lane trong một luồng thực thi; nó không tự tạo thêm thread.

Do API vẫn ở trạng thái incubator, không nên xem các kiểu `Vector` là hợp đồng Java SE ổn định cho API công khai của thư viện. Nếu một ứng dụng có kiểm soát phiên bản JDK và cần tối ưu một kernel đã được đo đạc, có thể thử nghiệm có chủ đích, ghim phiên bản JDK và kiểm thử lại khi nâng cấp. Với mã cần khả năng tương thích dài hạn trên nhiều JDK, hãy giữ triển khai scalar làm phương án nền.

## 6. Hướng phát triển sau JDK 27

Tại thời điểm cập nhật bài viết, JEP 548 — **Vector API (Thirteenth Incubator)** — đang được đề xuất cho JDK 28 và chưa phải một tính năng của bản JDK 28 GA. Đề xuất này bổ sung hỗ trợ vector cho số dấu phẩy động 16 bit theo chuẩn IEEE 754 binary16 (`Float16` / `Float16Vector`). Tài liệu Early Access của JDK 28 đã có các kiểu liên quan, nhưng chúng không thuộc baseline JDK 27 và không nên được dùng như API đã phát hành ổn định.

Vector API tiếp tục phụ thuộc vào tiến triển của Project Valhalla. Hướng thiết kế hiện tại là chờ các khả năng value class cần thiết của Valhalla có mặt dưới dạng preview, sau đó điều chỉnh API và cách triển khai trước khi chuyển Vector API từ incubator sang preview. Điều đó có nghĩa là việc JEP 548 được đề xuất cho JDK 28 vẫn không đồng nghĩa Vector API đã chuyển sang preview hoặc stable.

## 7. Kết luận áp dụng

- Với **JDK 27**, trạng thái chính xác là Vector API ở vòng incubator thứ mười hai, JEP 537, module `jdk.incubator.vector`.
- Với **Java 23**, trạng thái lịch sử là vòng incubator thứ tám, JEP 469.
- Có thể dùng API hiện tại để nghiên cứu SIMD và thử nghiệm tối ưu các kernel tính toán có benchmark chứng minh lợi ích; cần bật module rõ ràng và chấp nhận rủi ro thay đổi API.
- Không bật `--enable-preview` cho Vector API, không xem nó là API Java SE ổn định và không lấy các thay đổi JDK 28 Early Access làm cam kết cho JDK GA.

## Tài liệu tham khảo

- [JEP 469 — Vector API (Eighth Incubator), JDK 23](https://openjdk.org/jeps/469)
- [JEP 489 — Vector API (Ninth Incubator), JDK 24](https://openjdk.org/jeps/489)
- [JEP 508 — Vector API (Tenth Incubator), JDK 25](https://openjdk.org/jeps/508)
- [JEP 529 — Vector API (Eleventh Incubator), JDK 26](https://openjdk.org/jeps/529)
- [JEP 537 — Vector API (Twelfth Incubator), JDK 27](https://openjdk.org/jeps/537)
- [JEP 548 — Vector API (Thirteenth Incubator), đề xuất cho JDK 28](https://openjdk.org/jeps/548)
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Java SE 27 API — package `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [Java SE 27 API — class `Vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [JDK 28 Early Access API — class `Vector`](https://download.java.net/java/early_access/jdk28/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
