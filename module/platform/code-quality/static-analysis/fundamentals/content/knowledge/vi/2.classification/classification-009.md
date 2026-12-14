# Phạm vi bổ trợ của assertion, kiểm thử, fuzzing và kiểm chứng hình thức

Trong chủ đề **phân loại phương pháp bảo đảm chất lượng mã**, phân tích tĩnh (*static analysis*) là cách suy luận về mã nguồn hoặc bytecode mà không cần chạy ứng dụng đích. Nó có thể dùng đồ thị luồng điều khiển (CFG), luồng dữ liệu, diễn giải trừu tượng và các quy tắc phát hiện lỗi hoặc nguy cơ bảo mật. Tuy nhiên, phát hiện của công cụ tĩnh vẫn phụ thuộc vào mô hình chương trình và những giả định của nó: có thể có **false positive** hoặc **false negative**.

Để đánh giá và bổ sung kết quả phân tích tĩnh, nhóm phát triển Java thường dùng thêm **assertion**, **kiểm thử có ca kiểm thử xác định**, **fuzzing** và **kiểm chứng hình thức**. Mỗi phương pháp thu thập một loại bằng chứng khác nhau. Hiểu rõ phạm vi của chúng giúp chọn đúng kỹ thuật cho IDE, build và CI, đồng thời tránh kết luận rằng “test xanh” hay “không có cảnh báo” đồng nghĩa với chương trình không còn lỗi.

## 1. Bức tranh tổng thể: mỗi kỹ thuật chứng minh điều gì?

| Kỹ thuật | Điều kiện để áp dụng | Bằng chứng có thể cung cấp | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Phân tích tĩnh** | Có mã nguồn/bytecode và mô hình, quy tắc phân tích | Một đường đi, mẫu mã hoặc trạng thái khả dĩ có thể vi phạm quy tắc; đôi khi chứng minh được một thuộc tính trong phạm vi mô hình | Có thể xấp xỉ quá rộng hoặc bỏ sót đường đi phức tạp; chất lượng phụ thuộc cấu hình, thư viện và giả định |
| **Assertion trong chương trình** | Lệnh `assert` được bật và lần chạy thực tế tới vị trí đó | Tại một lần chạy cụ thể, điều kiện bất biến đúng hoặc sai | Chỉ quan sát những lần chạy có bật assertion; không bao phủ các nhánh chưa chạy |
| **Kiểm thử** | Có ca thử, dữ liệu, môi trường và kết quả mong đợi (*test oracle*) | Với các đầu vào và điều kiện đã kiểm tra, kết quả đúng/sai theo oracle | Không khái quát tự động cho mọi đầu vào và mọi lịch trình thực thi |
| **Fuzzing** | Có mục tiêu chạy được, cách sinh/biến đổi đầu vào và oracle | Tìm được đầu vào cụ thể gây lỗi, crash hoặc vi phạm thuộc tính; mở rộng tập đầu vào đã thử | Độ bao phủ và hiệu quả phụ thuộc harness, dữ liệu seed, thời gian và oracle |
| **Kiểm chứng hình thức** (*formal verification*) | Có đặc tả chính xác, mô hình và phương pháp chứng minh | Thuộc tính được chứng minh trong phạm vi giả định, hoặc có phản ví dụ nếu bộ kiểm chứng tìm được | Độ đúng đắn phụ thuộc đặc tả, ngữ nghĩa mô hình và phạm vi chứng minh; có thể tốn chi phí lớn |

**Điểm phân biệt:** `assert` và kiểm thử là các cơ chế quan sát hoặc kiểm tra **khi chạy**; fuzzing là một họ kỹ thuật **kiểm thử động tự động**. Kiểm chứng hình thức thường dùng suy luận toán học trên mô hình chương trình mà không cần chạy ứng dụng, vì vậy nó có thể giao thoa với phân tích tĩnh. Tuy nhiên, “phân tích tĩnh” trong công cụ chất lượng mã thường nhấn mạnh **tìm cảnh báo**, còn kiểm chứng hình thức nhấn mạnh **phát biểu và kiểm chứng một thuộc tính được đặc tả rõ ràng**. Ranh giới không tuyệt đối: một bộ phân tích tĩnh dựa trên diễn giải trừu tượng có thể bảo đảm một số thuộc tính trong phạm vi giả định của nó.

## 2. Assertion: kiểm tra bất biến ngay tại điểm thực thi

**Assertion** diễn đạt một điều kiện mà lập trình viên tin rằng luôn đúng tại một điểm cụ thể của chương trình, ví dụ: “sau khi tính toán, chỉ số phải nằm trong khoảng hợp lệ”. Trong Java, từ khóa `assert` có hai dạng:

```java
assert condition;
assert condition : "Thông tin phục vụ chẩn đoán";
```

Nếu assertion **được bật**, điều kiện sai khiến JVM ném `AssertionError`. Mặc định, assertion của Java thường **bị tắt** khi chạy ứng dụng; có thể bật bằng tùy chọn JVM `-ea` (hoặc `-enableassertions`) đối với các lớp phù hợp. Không nên giả định assertion luôn được thực thi ở production.

Ví dụ phương thức sau tính điểm giữa của hai chỉ số không âm:

```java
final class Midpoint {
    static int midpoint(int low, int high) {
        if (low < 0 || low > high) {
            throw new IllegalArgumentException("Require 0 <= low <= high");
        }

        int middle = (low + high) / 2; // Có thể tràn số nguyên int
        assert low <= middle && middle <= high : "midpoint outside range";
        return middle;
    }
}
```

Ở đây, `IllegalArgumentException` **thực thi điều kiện đầu vào** cho mọi lần gọi; `assert` kiểm tra **bất biến nội bộ** mà người viết hàm kỳ vọng thuật toán bảo đảm. Với `low = Integer.MAX_VALUE - 1` và `high = Integer.MAX_VALUE`, tổng `low + high` vượt miền `int` có dấu 32 bit của Java. Phép cộng bị tràn theo ngữ nghĩa số nguyên Java, tạo ra một điểm giữa âm. Nếu `-ea` có hiệu lực và phương thức được gọi bằng cặp giá trị đó, assertion phát hiện bất biến sai. Khi không bật assertion, phương thức có thể trả kết quả sai mà không ném `AssertionError`.

### Dùng assertion đúng chỗ

- Dùng để kiểm tra **giả định nội bộ**, bất biến thuật toán hoặc trạng thái được cho là không thể xảy ra nếu mã đúng.
- **Không dùng `assert` thay cho validation** của đầu vào do người dùng, API hoặc dịch vụ ngoài cung cấp. Với dữ liệu không hợp lệ phải xử lý ở mọi môi trường, dùng kiểm tra tường minh và exception phù hợp.
- Không đặt **tác dụng phụ** thiết yếu vào biểu thức `assert` (như gán trạng thái, ghi dữ liệu, hoặc cập nhật bộ đếm): biểu thức có thể không được đánh giá khi assertion tắt.
- Phân biệt **`assert` của ngôn ngữ Java** với **`assertEquals`/`assertThrows` trong JUnit**. Assertion của JUnit thực thi khi test tương ứng chạy; nó không phụ thuộc tùy chọn `-ea` của ngôn ngữ.

Assertion **không thay thế phân tích tĩnh**: một `assert` chỉ kiểm tra một đường chạy cụ thể. Ngược lại, bộ phân tích tĩnh có thể suy luận rằng một assertion *có khả năng thất bại* ở một số nhánh chưa được test. Công cụ phân tích cũng có thể sử dụng assertion như một giả định, nên cần hiểu cấu hình và ngữ nghĩa mà công cụ dùng.

## 3. Kiểm thử: kiểm tra hành vi với đầu vào được lựa chọn

Kiểm thử chạy chương trình và so sánh kết quả với **oracle**: yêu cầu nghiệp vụ, giá trị mong đợi, exception mong đợi hoặc bất biến. Với Java, JUnit thường được dùng cho unit test; integration test kiểm tra thêm tương tác với framework, cơ sở dữ liệu, cấu hình và dịch vụ.

Ví dụ JUnit 5 kiểm tra `Midpoint.midpoint`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class MidpointTest {
    @Test
    void computesOrdinaryPair() {
        assertEquals(7, Midpoint.midpoint(4, 10));
    }

    @Test
    void handlesLargestValidIndices() {
        assertEquals(Integer.MAX_VALUE - 1,
                Midpoint.midpoint(Integer.MAX_VALUE - 1, Integer.MAX_VALUE));
    }

    @Test
    void rejectsInvalidBounds() {
        assertThrows(IllegalArgumentException.class,
                () -> Midpoint.midpoint(10, 4));
    }
}
```

Với cách cài đặt đầu tiên, ca thử biên `handlesLargestValidIndices` thất bại ngay cả khi không bật Java `assert`. Nó cung cấp **phản ví dụ cụ thể** cho một lỗi mà phân tích tĩnh có thể cảnh báo, hoặc có thể không phát hiện nếu quy tắc tràn số không được bật hay không đủ mạnh.

Một bộ test tốt nên xét các **lớp tương đương** (đầu vào thông thường, đầu vào bất hợp lệ) và **giá trị biên** (0, giới hạn kiểu dữ liệu, phần tử cuối, mảng rỗng). Khi dữ liệu phức tạp, kiểm thử theo thuộc tính (*property-based testing*) diễn đạt đặc tính chung, rồi sinh nhiều trường hợp để tìm phản ví dụ.

**Độ bao phủ** như line coverage hoặc branch coverage (có thể đo bằng JaCoCo) cho biết mã nào đã chạy, không tự chứng minh kết quả đúng. Ngay cả một nhánh đã được chạy, test vẫn có thể thiếu oracle phù hợp để phát hiện lỗi. Test thành công chỉ hỗ trợ kết luận trong phạm vi dữ liệu, môi trường và điều kiện thực thi mà nó đã bao phủ.

## 4. Fuzzing: chủ động tìm đầu vào phá vỡ giả định

**Fuzzing** tự động tạo hoặc biến đổi nhiều đầu vào, chạy mục tiêu và theo dõi lỗi hoặc vi phạm thuộc tính. Nó đặc biệt hữu ích với parser, bộ xử lý JSON/XML, dữ liệu nhị phân, giao thức, API nhận đầu vào không tin cậy và logic xử lý giá trị biên. Các cách thường dùng:

1. **Generation-based fuzzing:** tạo dữ liệu theo ngữ pháp hoặc mô hình đầu vào, có thể giữ cấu trúc hợp lệ để đi sâu vào ứng dụng.
2. **Mutation-based fuzzing:** bắt đầu từ tập mẫu (*seed corpus*), thay đổi dữ liệu để tìm các hành vi mới.
3. **Coverage-guided fuzzing:** đo thông tin bao phủ khi chạy rồi ưu tiên đầu vào mở thêm nhánh, thay vì chỉ sinh ngẫu nhiên mà không có phản hồi.
4. **Property-based randomized testing:** sinh nhiều bộ tham số và kiểm tra một thuộc tính chung; có giao thoa với fuzzing, nhưng không mặc nhiên là coverage-guided fuzzing.

Một ví dụ đơn giản về kiểm thử theo thuộc tính với dữ liệu ngẫu nhiên, dùng lại phương thức `midpoint`:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.Random;
import org.junit.jupiter.api.Test;

class MidpointPropertyTest {
    @Test
    void resultAlwaysLiesBetweenBounds() {
        Random random = new Random(20261214L); // Seed cố định để tái hiện

        for (int i = 0; i < 100_000; i++) {
            int a = random.nextInt() & Integer.MAX_VALUE;
            int b = random.nextInt() & Integer.MAX_VALUE;
            int low = Math.min(a, b);
            int high = Math.max(a, b);
            int result = Midpoint.midpoint(low, high);

            assertTrue(low <= result && result <= high,
                    "Invalid midpoint for [" + low + ", " + high + "]");
        }
    }
}
```

Đây là **randomized property test minh họa**, chưa phải một công cụ fuzzing có phản hồi từ coverage. Để chuyển thành fuzzing chuyên dụng, nhóm có thể tích hợp **Jazzer** cho Java, xây dựng một *fuzz target* nhận đầu vào được tạo tự động, định nghĩa oracle và lưu lại đầu vào gây lỗi. Tùy ứng dụng, oracle có thể là exception bất ngờ, timeout, lỗi tài nguyên hoặc một điều kiện tính đúng đắn như `low <= midpoint <= high`.

Với lỗi từ dữ liệu fuzz, cần **tái hiện** bằng seed/đầu vào đã lưu, **thu nhỏ** đầu vào lỗi nếu có thể, phân loại nguyên nhân và đưa trường hợp đó vào bộ test hồi quy. Trường hợp fuzz tìm thấy crash không tự nói lên mức độ nghiêm trọng bảo mật; cần phân tích đường đi, quyền truy cập, dữ liệu tác động và khả năng khai thác.

Fuzzing có thể khám phá những trường hợp mà con người chưa nghĩ tới. Dù vậy, nó vẫn là **kiểm thử động có giới hạn**: không chạy được một nhánh không có nghĩa nhánh ấy không thể chạy; thiếu exception không có nghĩa kết quả nghiệp vụ đúng. Cần chăm sóc *harness*, môi trường, timeout và oracle để tránh báo lỗi do chính hệ thống test.

## 5. Kiểm chứng hình thức: kiểm tra thuộc tính được phát biểu chính xác

**Kiểm chứng hình thức** dùng mô hình toán học và quy tắc suy luận để xem một chương trình hoặc hệ thống có thỏa **đặc tả** hay không. Đặc tả có thể là:

- **Tiền điều kiện** (*precondition*): điều phải đúng trước khi gọi một thao tác.
- **Hậu điều kiện** (*postcondition*): điều phải đúng sau khi thao tác kết thúc bình thường.
- **Bất biến** (*invariant*): điều luôn phải đúng tại các trạng thái hoặc điểm nhất định.
- **Thuộc tính an toàn** (*safety*): “không bao giờ truy cập ngoài giới hạn”; hoặc **thuộc tính sống** (*liveness*): “cuối cùng một yêu cầu sẽ được xử lý” theo các giả định về tiến trình.

Với `midpoint`, ta có thể biểu diễn hợp đồng bằng ký pháp gần với ngôn ngữ đặc tả:

```text
requires: 0 <= low && low <= high
ensures:  low <= result && result <= high
```

Đây là **đặc tả minh họa**, không phải cú pháp Java có thể chạy trực tiếp. Nếu bộ chứng minh dùng **số nguyên toán học không giới hạn** cho `(low + high) / 2`, nó có thể không thấy lỗi tràn `int`. Để kết luận về chương trình Java, mô hình phải phản ánh đúng ngữ nghĩa **số nguyên có dấu 32 bit và phép toán tràn** hoặc chứng minh các phép toán không thể tràn.

Một số hướng kiểm chứng khác nhau:

| Hướng | Cách tiếp cận | Cần hiểu đúng về kết quả |
| --- | --- | --- |
| **Deductive verification** | Đưa ra tiền/hậu điều kiện, bất biến vòng lặp; sinh và giải các nghĩa vụ chứng minh, thường dùng SMT solver | Chứng minh được thuộc tính nếu mọi nghĩa vụ cần thiết được giải dưới giả định đã nêu; có thể cần chú giải của lập trình viên |
| **Model checking** | Duyệt hoặc phân tích không gian trạng thái của mô hình để kiểm tra thuộc tính | Có thể chứng minh/đưa phản ví dụ trong mô hình; nguy cơ **bùng nổ trạng thái** với hệ thống lớn |
| **Bounded model checking** | Kiểm tra các đường đi tới một giới hạn bước/trạng thái nhất định | Không tìm thấy phản ví dụ trong giới hạn **không** có nghĩa toàn bộ hệ thống đã được chứng minh |
| **Diễn giải trừu tượng** | Tính xấp xỉ có cấu trúc của trạng thái chương trình | Nếu phép xấp xỉ **bao phủ đầy đủ** và giả định đúng, có thể chứng minh một số lỗi không thể xảy ra; kết quả còn lại có thể là cảnh báo chưa xác định |

Trong hệ Java, các hướng nghiên cứu và công cụ như **JML/OpenJML** và **KeY** hỗ trợ diễn đạt hoặc kiểm tra hợp đồng cho mã Java. Không phải quy tắc linter hay SAST nào cũng có giá trị như một chứng minh hình thức; cần biết rõ công cụ tuyên bố bảo đảm thuộc tính nào, trên miền nào, và khi nào nó trả về kết quả **không xác định**.

Kiểm chứng hình thức không miễn trừ việc kiểm tra **đặc tả có đúng yêu cầu nghiệp vụ không**. Một chứng minh hoàn toàn hợp lệ cho đặc tả sai vẫn có thể cho hệ thống sai mong đợi. Những thành phần môi trường bị trừu tượng hóa (framework, I/O, concurrency, dịch vụ ngoài) cũng phải được xem là giả định của kết quả.

## 6. Một lỗi, bốn loại bằng chứng bổ trợ

Quay lại cách cài đặt `Midpoint.midpoint` sử dụng `(low + high) / 2`:

| Phương pháp | Cách tiếp cận lỗi tràn số | Bằng chứng nhận được |
| --- | --- | --- |
| Assertion | Chạy với `-ea` và cặp đầu vào khiến tổng tràn | `AssertionError` ngay khi bất biến `low <= middle <= high` sai |
| Unit test | Chạy `midpoint(MAX_VALUE - 1, MAX_VALUE)` và so sánh kết quả | Một ca test thất bại có đầu vào và giá trị mong đợi rõ ràng |
| Fuzzing / property-based test | Sinh nhiều cặp `0 <= low <= high`; kiểm tra thuộc tính khoảng giá trị | Một hoặc nhiều đầu vào kích hoạt lỗi; có thể lưu thành test hồi quy |
| Kiểm chứng hình thức | Đặt tiền điều kiện và hậu điều kiện; chứng minh dưới ngữ nghĩa `int` của Java | Nghĩa vụ chứng minh thất bại hoặc phản ví dụ (nếu công cụ tìm được); với phiên bản sửa đúng có thể chứng minh tính đúng trên toàn miền đầu vào hợp lệ |

Một **trình phân tích tĩnh** có phân tích số học đủ mạnh cũng có thể cảnh báo khả năng overflow từ biểu thức `(low + high)`. Khả năng này phụ thuộc miền trừu tượng và quy tắc được bật; không nên mặc định mọi công cụ đều phát hiện.

Sửa lỗi bằng cách thực hiện phép trừ trước:

```java
static int midpoint(int low, int high) {
    if (low < 0 || low > high) {
        throw new IllegalArgumentException("Require 0 <= low <= high");
    }

    int middle = low + (high - low) / 2;
    assert low <= middle && middle <= high : "midpoint outside range";
    return middle;
}
```

Tại sao cách này an toàn với mọi đầu vào thỏa `0 <= low <= high` của kiểu `int`?

1. Vì `high <= Integer.MAX_VALUE` và `low >= 0`, nên `0 <= high - low <= Integer.MAX_VALUE`: phép trừ không tràn.
2. Đặt `delta = (high - low) / 2`; khi đó `0 <= delta <= high - low`.
3. Suy ra `low <= low + delta <= high <= Integer.MAX_VALUE`: phép cộng cuối không tràn, giá trị trả về luôn nằm giữa hai đầu mút.

Ba bước trên là một **lập luận chứng minh bằng tay** cho hợp đồng đã nêu. Bộ kiểm chứng hình thức có thể tự động hóa một phần hoặc toàn bộ lập luận khi được cung cấp đặc tả, ngữ nghĩa và dữ kiện phù hợp. Sau khi sửa, vẫn nên chạy lại test và fuzzing: chúng giúp xác nhận bản build thực sự chứa thay đổi đúng và phát hiện các lỗi tích hợp nằm ngoài mô hình chứng minh.

## 7. Phối hợp trong IDE, build và CI của dự án Java

```mermaid
flowchart TD
    A[Thay đổi mã Java] --> B[IDE và phân tích tĩnh]
    A --> C[Build và kiểm thử JUnit]
    B --> D[Cảnh báo, đường đi, giả định]
    C --> E[Kết quả test và assertion]
    D --> F[Chọn thuộc tính và nhánh rủi ro]
    E --> F
    F --> G[Fuzzing với oracle]
    F --> H[Kiểm chứng hình thức cho thuộc tính trọng yếu]
    G --> I[Phản ví dụ và ca hồi quy]
    H --> I
    I --> J[Sửa mã và đối chiếu lại]
    J --> A
```

Một cách phân bổ công việc thực tế:

1. **Trong IDE:** chạy các kiểm tra tĩnh nhanh để phát hiện nullness, lỗi kiểu, API đáng ngờ, luồng dữ liệu và những quy tắc có phản hồi rõ ràng. Viết các kiểm tra tiền điều kiện luôn hoạt động và assertion cho bất biến nội bộ khi thích hợp.
2. **Trong build và pull request:** chạy biên dịch, unit test, integration test phù hợp và công cụ phân tích tĩnh Java như SpotBugs, PMD hoặc Error Prone theo cấu hình dự án. Các bài test biên phải có **oracle**, không chỉ gọi hàm mà không kiểm tra kết quả.
3. **Trong tác vụ CI chuyên sâu hoặc theo lịch:** chạy fuzzing có giới hạn tài nguyên và lưu đầu vào gây lỗi. Có thể ưu tiên phần xử lý dữ liệu không tin cậy, parser hoặc các đường đi mà SAST cho là đáng ngờ.
4. **Với mã trọng yếu:** đặc tả và kiểm chứng các thuộc tính có giá trị cao, ví dụ: không vượt giới hạn mảng, không tràn số với điều kiện đầu vào xác định, hoặc bảo đảm giao thức không đi vào trạng thái sai.
5. **Khi rà soát:** đối chiếu cảnh báo, ca test, corpus fuzz và nghĩa vụ chứng minh; đưa phản ví dụ về test hồi quy, sửa nguyên nhân và kiểm tra lại kết quả.

Không nhất thiết chạy toàn bộ fuzzing hoặc chứng minh hình thức trên mỗi lần gõ phím. Có thể dùng các kiểm tra tĩnh/test nhanh ở mọi pull request, rồi phân bổ fuzzing và kiểm chứng sâu cho các điểm rủi ro cao. Khi đặt điều kiện chặn merge, nên phân biệt **phát hiện có thể tái hiện**, **cảnh báo chưa được xác minh** và **nghĩa vụ chứng minh chưa hoàn tất**; mỗi loại đòi hỏi hành động khác nhau.

## 8. Đọc các kết quả có vẻ mâu thuẫn

| Tình huống | Cách hiểu hợp lý | Bước tiếp theo |
| --- | --- | --- |
| SAST cảnh báo nhưng test đều xanh | Test có thể chưa chạm đường lỗi; hoặc cảnh báo là false positive | Kiểm tra đường luồng dữ liệu/điều khiển và giả định; bổ sung ca biên hoặc test có mục tiêu |
| Fuzzer tìm được exception nhưng SAST không cảnh báo | Quy tắc hoặc mô hình tĩnh có thể không bao quát lỗi; cũng có thể exception là hành vi mong đợi | Thu nhỏ/tái hiện đầu vào, đối chiếu đặc tả; chỉ phân loại lỗi sau khi hiểu nguyên nhân |
| Assertion không bao giờ thất bại | Có thể bất biến đúng trong các lần chạy, nhưng assertion có thể tắt hoặc đường lỗi chưa được thực thi | Xác nhận tùy chọn JVM, độ bao phủ và test biên; không coi sự im lặng là chứng minh |
| Bounded model checker không tìm thấy phản ví dụ | Không có phản ví dụ **trong giới hạn đã kiểm tra** | Ghi lại giới hạn, giả định; tăng phạm vi hoặc dùng kỹ thuật chứng minh khác nếu cần |
| Một bộ chứng minh khẳng định thuộc tính đúng nhưng thực tế có lỗi | Đặc tả/mô hình có thể thiếu điều kiện thực hoặc kiểm tra sai bản build | Kiểm tra ngữ nghĩa kiểu số, I/O, ngoại lệ, concurrency, phiên bản mã và giả định của chứng minh |

### Cách lựa chọn theo mục tiêu

- Muốn **phát hiện sớm trên nhiều đường đi mã**: ưu tiên phân tích tĩnh và triage cảnh báo theo mức độ tác động.
- Muốn **bắt lỗi ngay khi một bất biến nội bộ bị vi phạm trong quá trình chạy**: dùng assertion, đồng thời có validation tường minh khi cần bảo đảm ở production.
- Muốn **chứng minh đầu ra đúng với các trường hợp điển hình và biên đã biết**: viết unit/integration test có oracle tốt.
- Muốn **tìm trường hợp bất thường khó dự đoán**: mở rộng bằng property-based testing hoặc fuzzing, có seed, cơ chế tái hiện và kiểm soát tài nguyên.
- Muốn **bảo đảm một thuộc tính trên một miền trạng thái được xác định rõ**: xây dựng đặc tả và áp dụng kiểm chứng hình thức thích hợp với phạm vi, độ phức tạp và ngân sách.

## 9. Tự luyện tập

**Câu 1.** Một dự án thêm `assert balance >= 0` trong hàm cập nhật số dư, rồi chạy production với thiết lập JVM mặc định. Có thể dùng assertion đó như hàng rào duy nhất chống số dư âm không? Vì sao?

**Câu 2.** Bộ test có 100% line coverage, nhưng phép cộng hai số `int` vẫn có thể tràn. Kết quả coverage chứng minh được điều gì và còn thiếu gì?

**Câu 3.** Một fuzzer tìm được file đầu vào khiến parser ném `ArrayIndexOutOfBoundsException`, còn SAST không cảnh báo. Bạn cần lưu những bằng chứng và làm bước nào trước khi tuyên bố đây là lỗ hổng bảo mật?

**Câu 4.** Bộ kiểm chứng chứng minh rằng `midpoint` luôn trả giá trị hợp lệ khi dùng số nguyên toán học vô hạn. Điều gì phải kiểm tra trước khi áp dụng kết luận này cho mã Java dùng `int`?

**Gợi ý đáp án:**

1. **Không.** Java `assert` thường tắt mặc định; nếu ràng buộc nghiệp vụ phải luôn được thực thi, cần kiểm tra tường minh và xử lý lỗi ở mọi môi trường.
2. Coverage chỉ cho biết các dòng được chạy ít nhất một lần; chưa chứng minh mọi giá trị và phép toán đều đúng. Cần test biên, oracle phù hợp, phân tích tĩnh hoặc chứng minh thuộc tính nếu cần bảo đảm mạnh hơn.
3. Lưu bản build, môi trường, dữ liệu gây lỗi, trace/stack trace và các bước tái hiện; thu nhỏ đầu vào, xác định hành vi mong đợi và đánh giá reachability, tác động, khả năng khai thác trước khi kết luận về bảo mật.
4. Phải kiểm tra ngữ nghĩa phép toán nguyên có dấu 32 bit, khả năng tràn số và các giả định về tiền điều kiện. Chứng minh trên mô hình sai không bảo đảm hành vi chương trình thực tế.

**Ghi nhớ:** Assertion và kiểm thử/fuzzing giúp nhận ra **lỗi trên các lần chạy cụ thể**; kiểm chứng hình thức có thể cung cấp **bảo đảm theo đặc tả và giả định**; phân tích tĩnh giúp **khám phá và suy luận trên mã** mà chưa cần chạy ứng dụng. Chúng củng cố lẫn nhau khi nhóm biết rõ mỗi kết quả đã kiểm tra điều gì, chưa kiểm tra điều gì và cần phản ví dụ hoặc chứng minh nào để đi tiếp.
