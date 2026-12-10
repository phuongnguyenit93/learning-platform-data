# Chọn công cụ trong hệ sinh thái Java theo nhu cầu thiết kế

Kiểm thử dựa thuộc tính (*property-based testing*, PBT) tạo nhiều dữ liệu đầu vào theo một miền đã mô tả rồi kiểm tra các tính chất phải luôn đúng. Thay vì chỉ viết một vài ví dụ cố định, người kiểm thử mô tả quy tắc như “sắp xếp không làm mất phần tử”, “chuẩn hóa hai lần cho cùng kết quả như chuẩn hóa một lần” hoặc “gửi lại cùng yêu cầu không tạo giao dịch thứ hai”. Công cụ sinh dữ liệu sẽ tạo nhiều trường hợp, tìm phản ví dụ và thường rút gọn dữ liệu gây lỗi để dễ chẩn đoán.

Trong Java, có nhiều lựa chọn với cách tích hợp, mô hình generator và trải nghiệm phát triển khác nhau. Chọn công cụ cần dựa trên **ngôn ngữ và phiên bản Java, nền tảng test hiện có, cách mô tả dữ liệu, khả năng shrinking, khả năng tái hiện lỗi, loại thuộc tính cần kiểm tra và chi phí bảo trì**. Một framework có nhiều tính năng vẫn có thể là lựa chọn không phù hợp nếu nhóm khó đọc test, khó tích hợp CI hoặc không thể kiểm soát dữ liệu sinh ra.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kỳ vọng và khả năng truy vết rõ ràng. Bài học này so sánh các công cụ tiêu biểu trong hệ sinh thái Java, chỉ ra công cụ nào phù hợp cho PBT, công cụ nào bổ trợ cho việc sinh dữ liệu hoặc fuzzing, và cách chọn theo nhu cầu thiết kế thay vì chọn theo độ phổ biến.

## 1. Bắt đầu từ nhu cầu kiểm thử, không bắt đầu từ tên thư viện

Trước khi chọn framework, hãy xác định bài toán cần giải quyết. PBT có thể được dùng cho nhiều loại phần mềm:

- Hàm tính toán và biến đổi dữ liệu.
- Bộ phân tích cú pháp, serializer và deserializer.
- API nhận nhiều loại dữ liệu và tổ hợp tham số.
- Quy tắc nghiệp vụ có nhiều lớp tương đương và giá trị biên.
- Thuật toán tìm kiếm, sắp xếp, lọc và phân trang.
- Mô hình trạng thái, giao dịch và chuỗi sự kiện.
- Hệ thống cần bảo đảm tính idempotent, tính nhất quán hoặc các quan hệ giữa nhiều lần chạy.

Một số câu hỏi định hướng:

1. Mã được kiểm thử chủ yếu viết bằng Java, Kotlin hay Scala?
2. Dự án đang dùng JUnit 4, JUnit 5/JUnit Platform, TestNG hay một runner khác?
3. Cần sinh kiểu dữ liệu nguyên thủy, collection, object graph, JSON, ngày giờ hay chuỗi có cấu trúc?
4. Cần thu hẹp phản ví dụ tự động (*shrinking*) tới mức nào?
5. Có cần sinh chuỗi lệnh phụ thuộc trạng thái hay chỉ kiểm tra hàm thuần?
6. Cần tái hiện một lỗi ngẫu nhiên bằng seed hoặc dữ liệu cố định ra sao?
7. Bộ test sẽ chạy trong IDE, Maven/Gradle và CI như thế nào?
8. Nhóm có yêu cầu về giấy phép, bảo mật chuỗi cung ứng, phiên bản Java hoặc khả năng bảo trì không?

Nếu chưa trả lời được những câu hỏi này, việc chọn framework chỉ dựa trên một ví dụ nhỏ có thể dẫn đến phải thay đổi sau khi đã viết nhiều test.

## 2. Phân biệt các nhóm công cụ trong hệ sinh thái Java

Không phải mọi thư viện sinh dữ liệu đều là framework PBT. Có thể chia công cụ thành các nhóm:

| Nhóm | Vai trò | Ví dụ tiêu biểu |
|---|---|---|
| Framework PBT | Sinh nhiều đầu vào, chạy thuộc tính, báo phản ví dụ và hỗ trợ thu nhỏ | jqwik, QuickTheories, junit-quickcheck |
| Framework test tổng quát | Tổ chức và chạy test ví dụ, assertion, lifecycle | JUnit 5, JUnit 4, TestNG |
| Thư viện assertion | Viết điều kiện kiểm tra dễ đọc | JUnit Assertions, AssertJ, Hamcrest |
| Thư viện sinh object | Tạo object và object graph phục vụ test | Instancio và các thư viện fixture tương tự |
| Mock/stub | Kiểm soát phụ thuộc và phản hồi từ thành phần ngoài | Mockito và các công cụ mock tương tự |
| Fuzzing | Khám phá đầu vào, thường hướng theo coverage hoặc lỗi runtime | Jazzer, JQF và các công cụ fuzzing JVM |

Một dự án có thể dùng nhiều nhóm cùng lúc. Ví dụ, jqwik sinh `Order` và các biến thể dữ liệu; JUnit Platform chạy test; AssertJ kiểm tra kết quả; Mockito thay thế cổng thanh toán; Jazzer fuzz một bộ giải mã đầu vào. Mỗi công cụ giải quyết một phần khác nhau.

**JUnit không tự động là framework PBT.** JUnit tổ chức và chạy test; PBT cần thêm cơ chế sinh dữ liệu, lặp thử, thu hẹp phản ví dụ và quản lý seed hoặc dữ liệu sinh.

**Thư viện tạo object cũng không tự động là PBT.** Tạo một object ngẫu nhiên có thể giúp chuẩn bị fixture, nhưng chưa đủ nếu không có thuộc tính cần kiểm tra, chiến lược sinh miền dữ liệu và cơ chế tìm phản ví dụ.

## 3. Tổng quan các lựa chọn PBT chính cho Java

Ba lựa chọn thường được cân nhắc trong dự án Java là jqwik, QuickTheories và junit-quickcheck. Chúng đều hỗ trợ cách tiếp cận dựa thuộc tính nhưng khác nhau về tích hợp runner, API và mô hình phát triển.

| Tiêu chí | jqwik | QuickTheories | junit-quickcheck |
|---|---|---|---|
| Trọng tâm | PBT cho Java với tích hợp JUnit Platform | PBT cho Java với DSL generator và kiểm tra thuộc tính | PBT theo phong cách QuickCheck tích hợp JUnit 4 |
| Tích hợp test | Engine trên JUnit Platform; có thể cùng tồn tại với test Jupiter trong cấu hình phù hợp | Có thể gọi từ test Java/JUnit; không phải JUnit Platform engine theo cùng mô hình jqwik | Runner JUnit 4 riêng |
| Mô tả thuộc tính | Annotation như `@Property`, `@ForAll` và provider `@Provide` | DSL tạo nguồn dữ liệu và hàm kiểm tra | Annotation `@Property`, generator và annotation cấu hình dữ liệu |
| Sinh dữ liệu tùy chỉnh | `Arbitrary` và provider | Generator/Source DSL | Generator tùy chỉnh và annotation |
| Shrinking | Có cơ chế shrinking để rút gọn phản ví dụ | Có hỗ trợ shrinking; cần kiểm tra cách hoạt động với generator đang dùng | Có hỗ trợ shrinking theo cơ chế của thư viện; cần đánh giá với kiểu dữ liệu thực tế |
| Phù hợp | Dự án Java mới hoặc dự án dùng JUnit Platform muốn PBT là phần chính của test | Dự án thích DSL trực tiếp, muốn chạy thuộc tính trong test Java và có nhu cầu generator rõ ràng | Dự án JUnit 4 hiện hữu hoặc cần duy trì test PBT đã xây quanh runner này |
| Điểm cần đánh giá | Cách cấu hình engine, generator phức tạp, seed và tích hợp CI | Tổ chức test trong runner hiện có, khả năng đọc DSL và bảo trì | Mức độ phù hợp với nền tảng JUnit hiện tại và chi phí chuyển đổi nếu dự án đổi runner |

Bảng này là định hướng lựa chọn, không phải bảng xếp hạng. Trước khi chốt, cần kiểm tra phiên bản, tài liệu, tình trạng bảo trì, tương thích Java/JUnit, giấy phép và các giới hạn của phiên bản dự án sẽ sử dụng.

## 4. jqwik: lựa chọn phù hợp khi Java project dùng JUnit Platform

<text weight="semibold">jqwik</text> là framework PBT dành cho Java, tích hợp với JUnit Platform. Test được viết như các thuộc tính và tham số được cung cấp bởi generator. Cách tổ chức này phù hợp với dự án muốn đặt PBT cạnh các test JUnit hiện có và dùng cùng hệ sinh thái build, IDE, báo cáo.

### Khi nào nên cân nhắc jqwik?

- Dự án Java đang dùng JUnit 5/JUnit Platform hoặc có kế hoạch chuyển sang nền tảng này.
- Muốn mô tả thuộc tính bằng annotation và phương thức provider rõ ràng.
- Cần generator cho số, chuỗi, collection, enum, ngày giờ và kiểu domain tùy chỉnh.
- Cần shrinking để rút gọn dữ liệu gây lỗi.
- Muốn dùng PBT cho cả hàm thuần, quy tắc nghiệp vụ và cấu trúc dữ liệu.

### Ví dụ: kiểm tra tính chất của hàm sắp xếp

Một thuật toán sắp xếp cần giữ thứ tự không giảm và không làm mất hoặc thêm phần tử. Hai thuộc tính này độc lập hơn việc chỉ so sánh một vài ví dụ cố định.

```java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SortingProperties {

    @Property
    void resultIsInNonDecreasingOrder(@ForAll List<Integer> input) {
        List<Integer> result = new ArrayList<>(input);
        Collections.sort(result);

        for (int i = 1; i < result.size(); i++) {
            assertTrue(result.get(i - 1) <= result.get(i));
        }
    }

    @Property
    void sortingPreservesElementCounts(@ForAll List<Integer> input) {
        List<Integer> result = new ArrayList<>(input);
        Collections.sort(result);

        assertEquals(frequencies(input), frequencies(result));
    }

    private Map<Integer, Integer> frequencies(List<Integer> values) {
        Map<Integer, Integer> counts = new HashMap<>();
        for (Integer value : values) {
            counts.merge(value, 1, Integer::sum);
        }
        return counts;
    }
}
```

Ví dụ dùng `List<Integer>` do jqwik có thể cung cấp dữ liệu collection. Thuộc tính đầu kiểm tra thứ tự; thuộc tính thứ hai kiểm tra đa tập phần tử, bao gồm cả số lần xuất hiện của phần tử trùng. Trong dự án thực tế, thay `Collections.sort` bằng hàm của sản phẩm và giữ oracle độc lập với phần triển khai.

### Ví dụ: generator theo miền nghiệp vụ

Nếu một số lượng phải dương và không vượt giới hạn, hãy mô tả miền đó trực tiếp thay vì sinh mọi số nguyên rồi loại phần lớn bằng giả định.

```java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

class QuantityProperties {

    @Provide
    Arbitrary<Integer> validQuantities() {
        return Arbitraries.integers().between(1, 100);
    }

    @Property
    void acceptedQuantityIsWithinContract(
            @ForAll("validQuantities") int quantity) {
        // Gọi logic nghiệp vụ và kiểm tra kết quả theo hợp đồng.
        if (quantity < 1 || quantity > 100) {
            throw new AssertionError("Generator produced an invalid quantity");
        }
    }
}
```

Trong test sản phẩm, assertion nên kiểm tra kết quả của hàm hoặc API được kiểm thử. Assertion trong ví dụ chỉ minh họa cách kiểm soát generator; nó không thay thế oracle nghiệp vụ.

### Tạo generator tùy chỉnh

Khi kiểu dữ liệu có quy tắc phức tạp, hãy tạo provider trả về `Arbitrary<T>` và đặt tên theo ý nghĩa miền, chẳng hạn `validOrders`, `expiredTokens`, `supportedCurrencies` hoặc `nonEmptyCart`. Generator tốt giúp test đọc như mô tả nghiệp vụ và tránh lặp lại logic tạo fixture ở nhiều nơi.

Không nên dùng một generator `randomOrder()` chung cho mọi test nếu mỗi thuộc tính cần trạng thái khác nhau. Có thể tạo các generator chuyên biệt:

- Đơn hợp lệ với một hoặc nhiều dòng.
- Đơn có tổng tiền đúng sát ngưỡng.
- Đơn hết hạn.
- Đơn có mặt hàng không còn tồn kho.
- Đơn đã thanh toán nhưng chưa bàn giao.

### Lưu ý khi tích hợp jqwik

- Xác nhận jqwik engine được phát hiện bởi JUnit Platform trong Maven/Gradle và IDE.
- Xác định số lần thử cho test cục bộ và CI; tăng số lần thử không tự động làm test tốt hơn nếu generator kém.
- Lưu seed và thông tin phản ví dụ để tái hiện lỗi.
- Kiểm tra generator có tạo đủ các lớp và giá trị biên quan trọng hay không.
- Tránh dùng `filter` quá nhiều khiến phần lớn dữ liệu bị loại và số mẫu hợp lệ thực tế thấp.
- Với test bất đồng bộ hoặc phụ thuộc ngoài, kiểm soát thời gian, trạng thái và tính lặp lại.

## 5. QuickTheories: DSL trực tiếp cho thuộc tính và generator

<text weight="semibold">QuickTheories</text> cung cấp DSL Java để tạo nguồn dữ liệu và kiểm tra thuộc tính. Một test thường bắt đầu từ `qt()`, khai báo generator qua `forAll(...)`, rồi đưa ra điều kiện trong `check(...)`.

### Ví dụ: thuộc tính số học

```java
import static org.quicktheories.QuickTheory.qt;
import static org.quicktheories.generators.SourceDSL.integers;
import org.junit.jupiter.api.Test;

class IntegerProperties {

    @Test
    void addingZeroDoesNotChangeAnInteger() {
        qt()
            .forAll(integers().all())
            .check(value -> value + 0 == value);
    }
}
```

Ví dụ minh họa cấu trúc DSL. Khi viết thuộc tính số học, phải chú ý kiểu dữ liệu và tràn số. Chẳng hạn, tính giao hoán của phép cộng `int` trong Java vẫn đúng theo số học modulo của kiểu 32-bit, nhưng một quy tắc nghiệp vụ tiền tệ có thể cần `long` hoặc `BigDecimal` với scale và làm tròn được xác định rõ.

### Khi nào QuickTheories phù hợp?

- Nhóm muốn DSL generator và property check ngắn gọn.
- Test tập trung vào kiểu dữ liệu và quan hệ có thể diễn đạt trực tiếp bằng predicate.
- Dự án Java muốn gọi PBT từ test Java hiện có mà không nhất thiết chuyển toàn bộ tổ chức test sang một engine riêng.
- Nhóm có thể chuẩn hóa cách tích hợp với JUnit, build và báo cáo.

### Điều cần kiểm tra trước khi chọn

- Cách nhóm tổ chức test và hiển thị kết quả trong IDE/CI.
- Khả năng generator tùy chỉnh cho kiểu domain và collection lồng nhau.
- Chất lượng shrinking với các kiểu dữ liệu thực tế.
- Cách cố định và tái hiện seed khi một phản ví dụ xuất hiện.
- Khả năng kết hợp với test JUnit hiện có và cách báo cáo lỗi.
- Tình trạng bảo trì, phiên bản tương thích và tài liệu của bản dự án sẽ dùng.

QuickTheories có thể phù hợp với một dự án thích DSL trực tiếp. Tuy nhiên, không nên chọn chỉ vì ví dụ đầu tiên ngắn hơn; hãy thử generator domain, shrinking và CI với một thuộc tính thật của sản phẩm.

## 6. junit-quickcheck: cân nhắc trong dự án JUnit 4 hiện hữu

<text weight="semibold">junit-quickcheck</text> là một lựa chọn PBT theo phong cách QuickCheck, tích hợp với JUnit 4 thông qua runner riêng và annotation thuộc tính. Nó có thể phù hợp khi dự án đang có nhiều test JUnit 4 và việc chuyển runner hoặc nền tảng test là một thay đổi lớn.

### Khi nào nên cân nhắc?

- Dự án cũ đang chuẩn hóa quanh JUnit 4.
- Có sẵn generator hoặc test PBT cần tiếp tục duy trì.
- Nhóm muốn thêm PBT từng phần mà chưa chuyển toàn bộ test suite sang JUnit Platform.

### Ví dụ cấu trúc test

Ví dụ khái quát dưới đây minh họa ý tưởng annotation và runner; tên import, annotation ràng buộc miền và cấu hình phải được đối chiếu với phiên bản thư viện thực tế của dự án.

```java
import com.pholser.junit.quickcheck.Property;
import com.pholser.junit.quickcheck.runner.JUnitQuickcheck;
import org.junit.runner.RunWith;

import static org.junit.Assert.assertEquals;

@RunWith(JUnitQuickcheck.class)
public class AmountProperties {

    @Property
    public void addingZeroPreservesValue(int amount) {
        assertEquals(amount, amount + 0);
    }
}
```

### Điểm cần cân nhắc

- Runner riêng có thể ảnh hưởng cách nhóm tổ chức test JUnit 4.
- Khi dự án chuyển sang JUnit 5/JUnit Platform, cần đánh giá chi phí duy trì runner cũ hoặc chuyển đổi test.
- Generator tùy chỉnh, shrinking và cách tái hiện lỗi cần được thử với kiểu dữ liệu thật.
- Cần kiểm tra trạng thái bảo trì, tương thích Java và tài liệu của phiên bản đang dùng trước khi đưa vào dự án mới.

junit-quickcheck không nên được chọn mặc định cho mọi dự án Java chỉ vì có chữ JUnit trong tên. Lợi thế chính là phù hợp với một số codebase JUnit 4 hiện hữu; với dự án mới, hãy so sánh chi phí tích hợp và lộ trình nền tảng test trước.

## 7. Công cụ JVM khác và khi nào chúng phù hợp

### Kotest Property Testing

Kotest có hỗ trợ property testing trong hệ sinh thái Kotlin. Nó phù hợp với dự án Kotlin/JVM hoặc nhóm chấp nhận viết test bằng Kotlin để dùng generator, matcher và DSL của Kotest.

Nếu mã sản phẩm viết bằng Java, vẫn có thể kiểm thử từ Kotlin trên JVM, nhưng cần cân nhắc:

- Nhóm có kỹ năng và quy ước Kotlin không?
- Build có hỗ trợ source set test Kotlin không?
- Test có dễ bảo trì khi người sở hữu code chủ yếu viết Java không?
- Việc chuyển đổi kiểu, nullability và API Java có làm test khó đọc không?

Kotest không nhất thiết là lựa chọn đầu tiên cho dự án Java thuần nếu nhóm không muốn thêm Kotlin vào test source.

### ScalaCheck

ScalaCheck là framework PBT phổ biến trong hệ sinh thái Scala. Nó có thể kiểm thử thư viện hoặc dịch vụ chạy trên JVM, nhưng API và generator mang phong cách Scala. Cân nhắc khi dự án có thành phần Scala hoặc nhóm đã có năng lực Scala; nếu chỉ viết Java, cần đánh giá chi phí ngôn ngữ và tích hợp.

### Jazzer và JQF: fuzzing bổ trợ

Jazzer và JQF thuộc nhóm fuzzing cho JVM, có thể hữu ích khi cần khám phá đầu vào làm parser, decoder, protocol handler hoặc thư viện xử lý dữ liệu gặp lỗi. Một số cách tiếp cận dùng coverage để hướng dẫn việc tạo đầu vào.

Fuzzing và PBT có điểm giao nhau nhưng không đồng nhất:

- PBT thường bắt đầu từ thuộc tính hoặc oracle được mô tả rõ và generator theo miền.
- Coverage-guided fuzzing thường tìm đầu vào mới dựa trên đường đi hoặc tín hiệu lỗi của chương trình.
- PBT thuận lợi khi cần chứng minh quy tắc nghiệp vụ và quan hệ giữa đầu vào/đầu ra.
- Fuzzing đặc biệt hữu ích để tìm lỗi parser, crash, lỗi bộ nhớ hoặc đầu vào bất thường khó dự đoán.

Có thể kết hợp: PBT kiểm tra các bất biến đã biết, còn fuzzing khám phá những đầu vào bất thường và đường đi chưa được dự đoán. Khi fuzzing tìm ra lỗi, chuyển phản ví dụ thành test hồi quy cố định hoặc thuộc tính mới.

### Instancio và công cụ sinh object

Instancio có thể tạo object và object graph cho test Java. Công cụ kiểu này hữu ích khi domain model có nhiều trường, quan hệ và dữ liệu nền. Tuy nhiên, sinh object không tự định nghĩa thuộc tính, không tự quyết định oracle và không thay thế framework PBT.

Có thể dùng Instancio cùng jqwik hoặc một framework PBT khác nếu generator của framework cần tạo object phức tạp. Hãy đảm bảo các giá trị sinh ra hợp lệ theo quy tắc domain; object ngẫu nhiên có thể chứa trạng thái mâu thuẫn nếu không cấu hình rõ.

## 8. Các thư viện thường dùng cùng PBT nhưng không thay thế PBT

| Công cụ | Vai trò | Cách kết hợp |
|---|---|---|
| JUnit 5/Jupiter | Test lifecycle, assertion và tổ chức test ví dụ | Chạy test ví dụ và các test thường cùng PBT engine tương thích |
| AssertJ | Assertion dễ đọc và thông điệp lỗi rõ | Kiểm tra kết quả sinh ra, trạng thái và collection |
| Hamcrest | Matcher cho assertion | Mô tả điều kiện đầu ra hoặc cấu trúc |
| Mockito | Mock/stub phụ thuộc | Kiểm soát cổng thanh toán, dịch vụ ngoài hoặc clock trong property test |
| Instancio | Sinh object graph | Tạo object domain cho generator hoặc fixture |
| Jazzer/JQF | Fuzzing JVM | Khám phá đầu vào bất thường bổ sung cho thuộc tính đã định nghĩa |

Không nên mock mọi thứ trong PBT. Nếu thuộc tính cần kiểm tra tính nhất quán giữa nhiều thành phần, mock quá nhiều có thể làm test chỉ xác minh mock được cấu hình đúng. Chỉ thay thế phụ thuộc ngoài khi cần cô lập hoặc kiểm soát tình huống; với test tích hợp, cần kiểm tra một số trường hợp trên thành phần thật hoặc môi trường sandbox.

## 9. Chọn công cụ theo loại bài toán

| Nhu cầu thiết kế | Lựa chọn nên thử đầu tiên | Lý do và điều cần xác nhận |
|---|---|---|
| Java mới, JUnit Platform/Jupiter | jqwik | Tích hợp tự nhiên với JUnit Platform; thử engine, generator và shrinking |
| Java, thích DSL generator trực tiếp | QuickTheories | API kiểm tra thuộc tính rõ; thử cách tích hợp runner và báo cáo |
| Codebase JUnit 4 cần duy trì | junit-quickcheck | Giữ cách tổ chức JUnit 4; đánh giá lộ trình runner và bảo trì |
| Kotlin/JVM là ngôn ngữ chính | Kotest property | DSL và hệ sinh thái Kotlin; cân nhắc khi test gọi code Java |
| Scala/JVM là ngôn ngữ chính | ScalaCheck | Tự nhiên với Scala; xem xét chi phí nếu domain chủ yếu Java |
| Parser/decoder/protocol cần khám phá đầu vào bất thường | Jazzer hoặc JQF | Fuzzing bổ trợ; cần oracle hoặc kiểm tra lỗi runtime |
| Object graph lớn, nhiều quan hệ | Instancio cùng framework PBT | Sinh object thuận tiện; vẫn phải xác định thuộc tính và miền hợp lệ |

Đây là danh sách ứng viên để đánh giá, không phải quyết định bắt buộc. Tình trạng dự án, phiên bản và tương thích có thể thay đổi; cần kiểm tra tài liệu và kho phát hành chính thức trước khi thêm dependency.

## 10. Tiêu chí đánh giá framework PBT

Không nên chỉ so sánh cú pháp. Hãy đánh giá framework theo những khả năng ảnh hưởng trực tiếp đến chất lượng test và chi phí bảo trì.

### Tích hợp với dự án

- Có tương thích phiên bản Java đang dùng không?
- Có chạy được trong Maven/Gradle, IDE và CI không?
- Có tương thích JUnit/TestNG hoặc runner hiện có không?
- Có tạo báo cáo và exit code phù hợp pipeline không?
- Có hỗ trợ chạy chọn lọc, song song và phân nhóm test không?

### Generator và mô hình dữ liệu

- Có generator cho kiểu nguyên thủy, enum, string, collection và thời gian không?
- Có dễ xây generator cho kiểu domain và object graph không?
- Có biểu diễn được ràng buộc giữa nhiều trường không?
- Có kiểm soát được kích thước collection và độ sâu object graph không?
- Có sinh được trạng thái hợp lệ theo quy tắc nghiệp vụ không?
- Có hỗ trợ dữ liệu biên và phân phối giá trị có chủ đích không?

### Shrinking và khả năng chẩn đoán

- Có thu nhỏ phản ví dụ không?
- Có thu nhỏ được kiểu dữ liệu domain tùy chỉnh không?
- Kết quả thu nhỏ có còn hợp lệ theo ràng buộc nghiệp vụ không?
- Báo cáo có hiển thị seed, lần thử, dữ liệu gây lỗi và stack trace không?
- Có cách chạy lại chính xác phản ví dụ trong CI và trên máy cá nhân không?

### Hiệu năng và độ ổn định

- Có kiểm soát số lần thử và kích thước dữ liệu không?
- Có generator nào tốn thời gian hoặc loại bỏ quá nhiều dữ liệu không?
- Test có phụ thuộc đồng hồ thật, mạng hoặc trạng thái dùng chung không?
- Kết quả có ổn định khi chạy song song không?
- Có thể phân biệt lỗi sản phẩm với lỗi generator hoặc môi trường không?

### Quản trị phụ thuộc

- Giấy phép có phù hợp chính sách tổ chức không?
- Dự án có được duy trì và có tài liệu rõ không?
- Có lỗ hổng hoặc cảnh báo chuỗi cung ứng cần xử lý không?
- Có thể khóa phiên bản và nâng cấp có kiểm soát không?
- Có rủi ro kéo theo nhiều dependency hoặc xung đột JUnit không?

## 11. Chọn theo khả năng generator và tính hợp lệ của dữ liệu

Generator là một phần cốt lõi của PBT. Một framework tốt vẫn có thể tạo test kém nếu generator không phản ánh miền dữ liệu.

### Sinh theo miền hợp lệ

Ví dụ, một `Money` có thể cần:

- Số tiền không âm.
- Mã tiền tệ nằm trong tập hỗ trợ.
- Scale phù hợp với quy tắc của loại tiền.
- Giá trị nằm trong giới hạn giao dịch.

Thay vì sinh mọi trường độc lập rồi lọc bỏ object sai, hãy xây generator bảo đảm các ràng buộc quan trọng ngay từ đầu. Điều này giúp giảm mẫu bị loại và tạo nhiều test có ích.

### Sinh dữ liệu không hợp lệ có chủ đích

Không phải mọi generator đều phải tạo dữ liệu hợp lệ. Nếu mục tiêu là kiểm tra xác thực, hãy tạo các lớp không hợp lệ riêng:

- Thiếu trường bắt buộc.
- Giá trị nằm ngoài miền.
- Enum không hỗ trợ.
- Chuỗi sai định dạng.
- Quan hệ giữa trường mâu thuẫn.
- Trạng thái không thể chuyển đổi.

Đặt tên generator theo ý nghĩa như `validMoney`, `negativeAmounts`, `unsupportedCurrency` để người đọc hiểu ngay miền dữ liệu đang được kiểm tra.

### Tránh lọc quá nhiều

Nếu generator sinh mọi số nguyên rồi chỉ giữ giá trị từ 1 đến 100, phần lớn dữ liệu có thể bị loại. Điều này làm giảm số mẫu hữu ích và có thể khiến test chậm hoặc không đủ số lần thử. Ưu tiên generator sinh trực tiếp trong khoảng, rồi tạo generator riêng cho các trường hợp ngoài khoảng.

### Phân phối dữ liệu

Generator có thể thiên về giá trị nhỏ hoặc giá trị phổ biến. Với quy tắc có biên, cần bảo đảm các giá trị sát biên xuất hiện đủ thường xuyên hoặc viết test riêng cho chúng. Đừng giả định ngẫu nhiên sẽ tự động tạo ra mọi giá trị quan trọng.

## 12. Shrinking: giá trị của phản ví dụ nhỏ nhất

Khi một thuộc tính thất bại với dữ liệu phức tạp, shrinking cố gắng tìm dữ liệu nhỏ hơn vẫn làm thuộc tính thất bại.

Ví dụ, một danh sách 200 phần tử làm thuật toán gây lỗi. Shrinker có thể rút gọn xuống còn 3 phần tử hoặc một giá trị nhỏ hơn, giúp xác định điều kiện kích hoạt lỗi.

### Vì sao shrinking quan trọng?

- Giảm thời gian phân tích phản ví dụ.
- Làm rõ giá trị biên hoặc tương tác gây lỗi.
- Giúp tạo test hồi quy nhỏ, dễ đọc.
- Giảm dữ liệu cần đính kèm trong báo cáo lỗi.

### Shrinking phải bảo toàn ý nghĩa miền

Với kiểu domain tùy chỉnh, dữ liệu nhỏ hơn về mặt cấu trúc chưa chắc còn hợp lệ. Ví dụ, thu nhỏ một đơn hàng bằng cách xóa dòng hàng có thể tạo đơn rỗng không được phép. Shrinker hoặc generator cần giữ các ràng buộc thiết yếu, hoặc test phải phân biệt lỗi trong miền hợp lệ với lỗi do dữ liệu ngoài miền.

### Không phải phản ví dụ nhỏ nhất luôn là nguyên nhân gốc

Shrinking tìm một phản ví dụ đơn giản hơn theo chiến lược của framework, không chứng minh đó là nguyên nhân duy nhất. Hãy đọc dữ liệu đã thu nhỏ, điều kiện tiền đề, seed và đường đi thực tế trước khi kết luận.

## 13. Seed, tái hiện và ổn định trong CI

PBT thường dùng sinh dữ liệu ngẫu nhiên có kiểm soát. Khi một test thất bại, nhóm cần tái hiện đúng trường hợp để chẩn đoán và xác nhận bản sửa.

### Thông tin cần lưu khi thất bại

- Tên thuộc tính và lớp test.
- Phiên bản mã nguồn và cấu hình.
- Seed hoặc thông tin replay do framework cung cấp.
- Số lần thử và dữ liệu phản ví dụ đã thu nhỏ.
- Phiên bản framework và generator tùy chỉnh.
- Môi trường Java, hệ điều hành và cấu hình liên quan.
- Log, stack trace và trạng thái tiền điều kiện.

### Chuyển phản ví dụ thành test hồi quy

Khi tìm thấy lỗi:

1. Lưu phản ví dụ nhỏ nhất có thể tái hiện.
2. Tạo test ví dụ cố định nếu lỗi có một điều kiện cụ thể cần bảo vệ.
3. Giữ thuộc tính tổng quát để tiếp tục khám phá dữ liệu khác.
4. Ghi liên kết tới lỗi hoặc yêu cầu đã sửa.
5. Xác nhận test hồi quy chạy ổn định mà không phụ thuộc seed ngẫu nhiên.

Test ví dụ cố định và property test bổ sung cho nhau. Test cố định bảo vệ một lỗi đã biết; PBT tiếp tục tìm những trường hợp tương tự chưa được nghĩ tới.

### Kiểm soát tính không xác định

Không nên để property test phụ thuộc vào thời gian hệ thống, thứ tự thread, mạng thật hoặc dữ liệu dùng chung không được cô lập. Nếu cần kiểm tra concurrency hoặc timeout, hãy dùng clock, scheduler và môi trường được kiểm soát khi có thể. Nếu lỗi chỉ xuất hiện trong một cấu hình CI, lưu đầy đủ cấu hình để tái hiện.

## 14. Chọn công cụ theo loại thuộc tính

| Loại thuộc tính | Ví dụ | Yêu cầu đối với công cụ |
|---|---|---|
| Bất biến toán học | Tổng không âm, phép biến đổi giữ tính chất | Sinh số có kiểm soát, xử lý overflow và shrinking số |
| Thuộc tính collection | Sắp xếp giữ phần tử, lọc không tạo phần tử mới | Sinh danh sách rỗng, một phần tử, phần tử trùng và danh sách lớn |
| Round-trip | Encode rồi decode trả lại giá trị tương đương | Sinh dữ liệu có cấu trúc và thu nhỏ object/byte sequence |
| Idempotency | Gửi lại cùng lệnh không tạo tác động thứ hai | Sinh ID, trạng thái ban đầu và chuỗi lệnh lặp |
| Model/stateful | Chuỗi thao tác hợp lệ trên tài khoản hoặc đơn hàng | Sinh lệnh phụ thuộc trạng thái và so sánh với mô hình tham chiếu |
| API contract | Dữ liệu hợp lệ/không hợp lệ theo schema | Generator theo schema, kiểm soát payload và phản hồi |
| Parser/security | Đầu vào bất thường, malformed hoặc cực lớn | PBT kết hợp fuzzing, giới hạn kích thước và oracle an toàn |

Nếu chủ yếu kiểm tra hàm thuần, jqwik hoặc QuickTheories có thể đủ. Nếu cần fuzz parser và decoder, bổ sung công cụ fuzzing. Nếu cần kiểm tra chuỗi lệnh trạng thái, thử nghiệm phải đánh giá generator cho sequence và khả năng giữ trạng thái mô hình; đừng chọn chỉ dựa vào khả năng sinh số và chuỗi.

## 15. Kiểm thử trạng thái và chuỗi lệnh trong Java

Một số lỗi chỉ xuất hiện sau chuỗi hành động, chẳng hạn nạp tiền, thanh toán, hoàn tiền rồi gửi lại cùng sự kiện. Khi đó, đầu vào của thuộc tính không còn là một giá trị đơn lẻ mà là một danh sách lệnh.

Có thể mô hình hóa:

```java
sealed interface Command permits Deposit, Withdraw, Transfer {}

record Deposit(long amount) implements Command {}
record Withdraw(long amount) implements Command {}
record Transfer(long amount) implements Command {}

record ModelAccount(long balance) {}
```

Generator tạo chuỗi `List<Command>`. Test chạy từng lệnh trên:

- Mô hình đơn giản dùng để dự đoán trạng thái.
- Hệ thống thật hoặc đối tượng được kiểm thử.

Sau mỗi lệnh, so sánh trạng thái quan sát được và kiểm tra bất biến như số dư không âm, tổng ghi sổ cân bằng hoặc không xử lý giao dịch trùng. Cần xác định cách xử lý lệnh không hợp lệ trong mô hình: từ chối, không thay đổi trạng thái hay tạo trạng thái lỗi theo hợp đồng.

### Giữ chuỗi lệnh có thể tái hiện

- Mỗi lệnh có dữ liệu nhỏ và định danh rõ.
- Chuỗi có độ dài giới hạn để tránh thời gian chạy không kiểm soát.
- Generator tạo cả chuỗi rỗng, một lệnh và nhiều lệnh.
- Shrinking rút ngắn chuỗi và dữ liệu từng lệnh nhưng vẫn giữ phản ví dụ.
- Khi lỗi xuất hiện, lưu toàn bộ chuỗi và trạng thái ban đầu.

Không phải mọi framework Java đều cung cấp cùng mức hỗ trợ stateful testing. Có thể xây mô hình lệnh bằng generator collection của framework, nhưng cần tự quản lý tính hợp lệ theo trạng thái và chiến lược shrinking của chuỗi nếu API không hỗ trợ trực tiếp.

## 16. Ví dụ: chọn công cụ cho một dịch vụ tính phí

Giả sử một dịch vụ Java tính phí giao hàng theo khu vực, khối lượng, tốc độ giao và hạng khách hàng. Nhóm muốn kiểm tra:

- Phí không âm.
- Cùng dữ liệu và cùng phiên bản bảng phí luôn cho cùng kết quả.
- Đơn hàng nằm trong khu vực không hỗ trợ phải bị từ chối.
- Thay đổi hạng thành viên chỉ ảnh hưởng giảm giá theo quy tắc.
- Phí ở ngay dưới, tại và trên ngưỡng khối lượng phải đúng.

### Yêu cầu đối với công cụ

1. Sinh được object `DeliveryQuoteRequest` hoặc các yếu tố đầu vào.
2. Tạo generator hợp lệ và không hợp lệ riêng.
3. Sinh giá trị sát ngưỡng và giới hạn.
4. Shrink được request khi kết quả sai.
5. Chạy được cùng test suite hiện có.
6. Báo cáo seed, dữ liệu và stack trace để tái hiện.

### Thử nghiệm ứng viên

Tạo một pilot nhỏ với một thuộc tính cho mỗi framework đang cân nhắc:

- jqwik: property có `@ForAll`, provider cho request và shrinking.
- QuickTheories: generator tương đương và DSL `check`.
- junit-quickcheck: nếu dự án dùng JUnit 4, kiểm tra annotation, runner và generator tùy chỉnh.

Đo thời gian viết, khả năng đọc, thời gian chạy, chất lượng phản ví dụ, độ dễ tái hiện và mức độ tích hợp. Không cần chuyển toàn bộ test suite để đánh giá; chỉ cần một lát cắt đại diện đủ khó.

### Quyết định mẫu

Nếu dự án Java đã dùng JUnit Platform, jqwik là ứng viên đầu tiên hợp lý để thử vì tích hợp engine và cách viết property rõ ràng. Nếu nhóm ưu tiên DSL trực tiếp và có cách tổ chức test phù hợp, QuickTheories cũng đáng thử. Nếu dự án vẫn dựa vào JUnit 4 và có nhiều test PBT hiện hữu, junit-quickcheck có thể giảm chi phí chuyển đổi. Quyết định cuối cùng cần dựa trên pilot, phiên bản hỗ trợ và quy định phụ thuộc của tổ chức.

## 17. Quy trình đánh giá công cụ bằng pilot

Không nên chọn framework sau khi chỉ chạy một thuộc tính đơn giản. Hãy dùng một pilot có đại diện cho các khó khăn thật của dự án.

1. **Chọn một quy tắc có giá trị.** Ví dụ tính phí, chuẩn hóa, sắp xếp hoặc idempotency.
2. **Chọn một kiểu dữ liệu domain.** Ưu tiên object có ràng buộc hoặc collection thay vì chỉ dùng `int`.
3. **Viết thuộc tính độc lập.** Không sao chép nguyên logic triển khai vào oracle.
4. **Tạo generator hợp lệ và không hợp lệ.** Xác minh dữ liệu sinh đúng miền và có phân phối hữu ích.
5. **Cố tình đưa lỗi vào bản thử nghiệm hoặc dùng ví dụ lỗi đã biết.** Quan sát công cụ có tìm được và thu nhỏ phản ví dụ không.
6. **Tái hiện lỗi.** Dùng seed/replay hoặc dữ liệu cố định để chạy lại.
7. **Chạy trong IDE và CI.** Kiểm tra báo cáo, exit code, thời gian và tính ổn định.
8. **Thử một tình huống trạng thái hoặc chuỗi lệnh.** Đánh giá generator và shrinking cho sequence nếu sản phẩm có logic stateful.
9. **Đánh giá quản trị.** Kiểm tra giấy phép, phiên bản, bảo trì, bảo mật và dependency tree.
10. **Ghi quyết định.** Nêu lý do chọn, giới hạn, cấu hình và hướng nâng cấp.

### Mẫu bảng đánh giá pilot

| Tiêu chí | Trọng số hoặc mức ưu tiên | jqwik | QuickTheories | junit-quickcheck |
|---|---|---|---|---|
| Tương thích Java/JUnit | Cao/Trung bình/Thấp | Ghi kết quả | Ghi kết quả | Ghi kết quả |
| Dễ viết generator domain | Cao/Trung bình/Thấp | Ghi kết quả | Ghi kết quả | Ghi kết quả |
| Shrinking phản ví dụ | Cao/Trung bình/Thấp | Ghi kết quả | Ghi kết quả | Ghi kết quả |
| Tái hiện seed/lỗi | Cao/Trung bình/Thấp | Ghi kết quả | Ghi kết quả | Ghi kết quả |
| Đọc và bảo trì test | Cao/Trung bình/Thấp | Ghi kết quả | Ghi kết quả | Ghi kết quả |
| Tích hợp CI/IDE | Cao/Trung bình/Thấp | Ghi kết quả | Ghi kết quả | Ghi kết quả |
| Hiệu năng test | Cao/Trung bình/Thấp | Ghi kết quả | Ghi kết quả | Ghi kết quả |
| Tình trạng bảo trì/giấy phép | Điều kiện bắt buộc | Xác minh | Xác minh | Xác minh |

Không nên cộng điểm máy móc nếu một tiêu chí là điều kiện bắt buộc. Ví dụ, một thư viện không tương thích với nền tảng test hoặc không đáp ứng chính sách giấy phép có thể bị loại dù điểm trung bình cao.

## 18. Tích hợp vào Maven, Gradle và CI

Framework PBT cần được cấu hình như dependency kiểm thử và phải được runner phát hiện đúng. Cấu hình cụ thể phụ thuộc phiên bản Java, Maven/Gradle, JUnit và framework đã chọn.

### Những điểm cần xác minh trong Maven

- Dependency nằm ở scope test.
- Plugin Surefire/Failsafe hoặc JUnit Platform provider tương thích.
- Engine PBT được phát hiện trong test phase.
- Test được chạy khi gọi lệnh build chuẩn của dự án.
- Báo cáo XML/HTML và exit code phản ánh đúng test thất bại.
- Seed hoặc replay information được lưu trong log CI.

### Những điểm cần xác minh trong Gradle

- Test source set có dependency và engine phù hợp.
- `useJUnitPlatform()` được cấu hình nếu framework cần JUnit Platform.
- Test task có nhận cấu hình số lần thử và seed theo chính sách.
- Báo cáo test và log được lưu khi job thất bại.
- Chạy song song không làm thay đổi kết quả do dữ liệu dùng chung.

### Chính sách chạy tại CI

Có thể chia test thành các nhóm:

- Thuộc tính nhanh, chạy ở mọi pull request.
- Thuộc tính có nhiều lần thử hoặc dữ liệu lớn, chạy theo lịch hoặc trước phát hành.
- Fuzzing dài, chạy ở pipeline riêng với ngân sách thời gian và tài nguyên.
- Test hồi quy cố định từ phản ví dụ, chạy ở mọi lần build liên quan.

Không nên đặt số lần thử cực lớn cho mọi test trong mọi pull request. Hãy cân bằng thời gian phản hồi với mức khám phá và bổ sung pipeline chuyên sâu cho những khu vực rủi ro cao.

## 19. Quản lý độ ổn định và hiệu năng

Property test có thể chạy hàng trăm hoặc hàng nghìn trường hợp cho một thuộc tính. Nếu mỗi trường hợp gọi mạng thật, tạo database mới hoặc khởi động container, thời gian chạy sẽ tăng đáng kể.

Thực hành hữu ích:

- Ưu tiên kiểm tra hàm thuần và logic domain ở mức nhanh.
- Dùng fixture hoặc database test có thể tái sử dụng khi an toàn.
- Mock phụ thuộc ngoài khi mục tiêu là quy tắc cục bộ; giữ một số test tích hợp riêng để xác minh hợp đồng thật.
- Giới hạn kích thước collection và độ sâu object graph theo mục tiêu.
- Tránh tạo dữ liệu quá lớn nếu không kiểm tra tải hoặc giới hạn tài nguyên.
- Tách test khám phá dài khỏi pipeline phản hồi nhanh.
- Theo dõi thời gian chạy, số mẫu bị loại và số phản ví dụ.
- Không dùng random seed không được ghi nhận cho test có tác động ngoài hệ thống.

### Tránh flaky test

Một thuộc tính phải cho kết quả ổn định với cùng đầu vào và trạng thái. Nếu test phụ thuộc thời gian, mạng, thứ tự thread hoặc trạng thái dùng chung, hãy kiểm soát các yếu tố đó hoặc chuyển sang test tích hợp có môi trường xác định.

Nếu một lỗi chỉ xảy ra ngẫu nhiên trên CI, đừng chỉ chạy lại cho đến khi đạt. Hãy lưu seed, dữ liệu, cấu hình, phiên bản và log để tìm nguyên nhân. Một test flaky làm giảm niềm tin vào cả bộ kiểm thử.

## 20. Sai lầm thường gặp khi chọn công cụ

- **Chọn theo độ phổ biến mà không thử trên domain thật.** Framework có thể không đáp ứng generator hoặc shrinking cần thiết.
- **Nhầm JUnit với PBT.** Runner không tự sinh dữ liệu và không tự tạo oracle.
- **Nhầm thư viện sinh object với framework PBT.** Có object ngẫu nhiên nhưng không có thuộc tính thì chưa phải kiểm thử dựa thuộc tính.
- **Chọn framework cũ chỉ vì dự án đang dùng JUnit cũ.** Cần cân nhắc chi phí duy trì và lộ trình nền tảng test.
- **Chỉ so sánh cú pháp.** Khả năng shrinking, replay, generator domain và CI thường quan trọng hơn số dòng code.
- **Sinh dữ liệu quá rộng hoặc quá hẹp.** Có thể tạo nhiều dữ liệu vô ích hoặc bỏ sót biên.
- **Dùng filter thay cho generator đúng miền.** Phần lớn mẫu có thể bị loại.
- **Không kiểm tra chất lượng shrinking.** Phản ví dụ lớn và khó hiểu làm giảm giá trị PBT.
- **Không cố định seed hoặc lưu phản ví dụ.** Lỗi khó tái hiện.
- **Dùng mock quá mức.** Test có thể chỉ xác nhận mock thay vì kiểm tra hành vi hệ thống.
- **Coi fuzzing và PBT là một.** Hai kỹ thuật có mục tiêu và oracle khác nhau.
- **Không kiểm tra giấy phép, bảo trì và dependency tree.** Tạo rủi ro dài hạn cho dự án.
- **Chạy quá nhiều mẫu trong mọi pipeline.** Làm chậm phản hồi và khiến nhóm tìm cách bỏ qua test.
- **Không chuyển phản ví dụ thành hồi quy.** Lỗi đã tìm được có thể quay lại mà không có test bảo vệ.

## 21. Quy trình chọn công cụ trong hệ sinh thái Java

1. **Xác định mục tiêu thuộc tính.** Nêu quy tắc, miền dữ liệu, trạng thái và oracle cần kiểm tra.
2. **Xác định nền tảng dự án.** Ghi phiên bản Java, JUnit/TestNG, Maven/Gradle, IDE và CI.
3. **Phân loại nhu cầu.** PBT, sinh object, fuzzing, stateful sequence hay kết hợp nhiều loại.
4. **Chọn danh sách ứng viên.** jqwik, QuickTheories, junit-quickcheck hoặc công cụ phù hợp với Kotlin/Scala/JVM.
5. **Kiểm tra tương thích và quản trị.** Phiên bản, giấy phép, bảo trì, bảo mật và dependency.
6. **Tạo pilot đại diện.** Dùng kiểu domain thật, generator hợp lệ/không hợp lệ và thuộc tính độc lập.
7. **Đánh giá shrinking và replay.** Cố tình kiểm tra phản ví dụ và tái hiện lỗi.
8. **Đánh giá tích hợp.** Chạy trong IDE, build và CI; kiểm tra báo cáo và exit code.
9. **Đánh giá hiệu năng.** Đo số lần thử, kích thước dữ liệu và chi phí mỗi test.
10. **Chốt tiêu chí sử dụng.** Quy định khi nào dùng PBT, khi nào dùng ví dụ cố định và khi nào bổ sung fuzzing.
11. **Chuẩn hóa generator và oracle.** Tạo thư viện test support có tên miền rõ ràng và tránh dùng chung logic với SUT.
12. **Duy trì.** Lưu seed, phản ví dụ, phiên bản mô hình và rà soát dependency định kỳ.

### Mẫu quyết định công cụ

| Trường | Nội dung cần ghi |
|---|---|
| Bài toán | Thuộc tính hoặc rủi ro cần kiểm tra |
| Ngôn ngữ/nền tảng | Java/Kotlin/Scala, phiên bản Java, JUnit/TestNG |
| Ứng viên | Framework PBT và công cụ bổ trợ |
| Generator | Kiểu dữ liệu, ràng buộc và phân phối |
| Shrinking | Hành vi với phản ví dụ domain |
| Replay | Seed, dữ liệu và cách tái hiện |
| Tích hợp | IDE, Maven/Gradle, CI và báo cáo |
| Quản trị | Giấy phép, bảo trì, bảo mật và dependency |
| Pilot result | Thời gian viết, chạy, chẩn đoán và bảo trì |
| Quyết định | Công cụ được chọn, phạm vi dùng và lý do |
| Giới hạn | Trường hợp cần test ví dụ hoặc fuzzing bổ sung |

## 22. Tự rà soát trước khi đưa framework vào dự án

Trước khi chuẩn hóa một công cụ PBT, hãy xác nhận:

- Mục tiêu kiểm thử và thuộc tính cần chứng minh đã rõ.
- Công cụ tương thích với phiên bản Java và nền tảng test hiện có.
- Generator tạo được dữ liệu hợp lệ theo domain và dữ liệu không hợp lệ có chủ đích.
- Có thể tạo giá trị biên và phân phối dữ liệu phù hợp.
- Shrinking tạo phản ví dụ nhỏ, dễ hiểu và không phá hỏng các ràng buộc cần giữ.
- Seed hoặc dữ liệu phản ví dụ có thể được lưu và tái hiện.
- Oracle độc lập với logic triển khai và có liên kết tới yêu cầu.
- Test chạy ổn định trong IDE, build và CI.
- Thời gian chạy, số lần thử và kích thước dữ liệu nằm trong ngân sách.
- Các phụ thuộc, giấy phép, bảo trì và yêu cầu bảo mật đã được đánh giá.
- Có quy trình chuyển phản ví dụ thành test hồi quy.
- Nhóm biết khi nào cần PBT, test ví dụ cố định, kiểm thử mô hình hoặc fuzzing.

Không có một framework Java phù hợp cho mọi bài toán. jqwik thường là ứng viên nên thử đầu tiên trong dự án Java dùng JUnit Platform; QuickTheories phù hợp khi nhóm thích DSL generator trực tiếp; junit-quickcheck có thể hữu ích khi duy trì codebase JUnit 4. Với parser và đầu vào bất thường, fuzzing có thể bổ sung; với object graph lớn, thư viện sinh object có thể giảm công chuẩn bị dữ liệu. Quyết định tốt đến từ pilot trên quy tắc thật, đánh giá generator và shrinking, khả năng tái hiện lỗi, tích hợp CI và chi phí bảo trì dài hạn.
