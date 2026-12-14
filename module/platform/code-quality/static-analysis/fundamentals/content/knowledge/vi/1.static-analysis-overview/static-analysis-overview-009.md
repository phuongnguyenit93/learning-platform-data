# Lộ trình học từ ví dụ Java nhỏ đến đánh giá kết quả trong dự án

## 1. Đích đến của lộ trình

Phân tích tĩnh (static analysis) là quá trình kiểm tra mã nguồn hoặc bytecode **mà không cần chạy chương trình theo các tình huống đầu vào cụ thể**. Một công cụ phân tích tĩnh có thể phát hiện những mẫu lỗi quen thuộc, lần theo luồng điều khiển và luồng dữ liệu, kiểm tra quy ước viết mã hoặc cảnh báo nguy cơ bảo mật. Tuy nhiên, kết quả của công cụ là **tín hiệu cần được xác minh trong ngữ cảnh**, không phải bản án rằng mọi cảnh báo đều là lỗi thực tế, cũng không phải bằng chứng mã nguồn đã an toàn nếu không có cảnh báo.

Trong phạm vi học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, lộ trình này giúp người học đi từ vài phương thức Java dễ hiểu đến việc đọc kết quả của công cụ, xử lý false positive, đưa phân tích vào IDE/build/CI và đo hiệu quả trên một dự án có nhiều thành viên. Nền tảng cần nắm gồm phân tích mã nguồn và bytecode, luồng điều khiển (control flow), luồng dữ liệu (data flow), diễn giải trừu tượng (abstract interpretation), quy tắc phát hiện lỗi và nguy cơ bảo mật.

Sau khi hoàn thành, bạn cần tự làm được bốn việc:

1. Giải thích **đường đi nào trong mã** khiến một cảnh báo có thể đúng, kèm dữ kiện hoặc cách kiểm chứng.
2. Phân biệt cảnh báo về tính đúng đắn, bảo mật, khả năng bảo trì và quy ước viết mã; hiểu giới hạn của từng công cụ.
3. Sửa một lỗi mẫu, đánh giá một cảnh báo chưa chắc chắn và ghi lại quyết định xử lý có căn cứ.
4. Thiết lập quy trình phân tích lặp lại trên dự án: cùng cấu hình, cùng đầu vào, có người phụ trách, theo dõi cảnh báo mới và xu hướng chất lượng.

## 2. Bản đồ học tập: từ một tệp đến quy trình của nhóm

| Chặng | Việc phải thực hành | Sản phẩm có thể kiểm chứng |
| --- | --- | --- |
| 1. Quan sát bằng mắt và chạy thử | Đọc một lớp Java nhỏ, dự đoán lỗi trên các đầu vào biên | Danh sách đường đi gây lỗi và kết quả chạy thử |
| 2. Đọc kết quả phân tích tĩnh | Chạy một hoặc hai công cụ phù hợp, đối chiếu từng cảnh báo với mã | Bảng cảnh báo có vị trí, quy tắc và lời giải thích |
| 3. Hiểu cơ chế phát hiện | Vẽ nhánh điều khiển, theo dõi trạng thái null/giá trị, nhận diện nguồn dữ liệu không tin cậy | Sơ đồ hoặc lập luận giải thích được một cảnh báo |
| 4. Sửa và đánh giá cảnh báo | Sửa lỗi thật; phân loại false positive, rủi ro chấp nhận và vấn đề chưa xác minh | Bản sửa kèm kiểm thử, quyết định có lý do |
| 5. Mở rộng vào dự án | Chọn bộ quy tắc, thu baseline, phân công xử lý, so sánh các lần quét | Báo cáo baseline và báo cáo thay đổi |
| 6. Tích hợp vòng phản hồi | Chạy trong IDE, build và CI; đặt ngưỡng hợp lý cho mã mới | Quy trình có thể lặp lại và tiêu chí hoàn thành rõ ràng |

Bạn có thể học từng chặng trong một buổi thực hành hoặc gộp nhiều chặng tùy nền tảng Java. Điều quan trọng là **chỉ tăng quy mô sau khi giải thích được kết quả trên ví dụ nhỏ**.

## 3. Chặng 1 — Bắt đầu bằng một lớp Java có lỗi

Tạo tệp `StaticAnalysisLab.java`:

```java
public final class StaticAnalysisLab {
    private StaticAnalysisLab() {}

    static boolean isHighPriority(String level) {
        return level == "HIGH";
    }

    static String normalizeName(String name) {
        if (name == null) {
            return name.trim();
        }
        return name.trim();
    }

    static int average(int[] scores) {
        int total = 0;
        for (int score : scores) {
            total += score;
        }
        return total / scores.length;
    }

    public static void main(String[] args) {
        System.out.println(isHighPriority(new String("HIGH")));
        // Thử riêng từng dòng dưới để quan sát ngoại lệ:
        // System.out.println(normalizeName(null));
        // System.out.println(average(new int[0]));
    }
}
```

Với JDK đã cài, chạy:

```bash
javac StaticAnalysisLab.java
java StaticAnalysisLab
```

Kết quả đầu tiên là `false`: toán tử `==` đang so sánh **danh tính đối tượng** của hai `String`, không so sánh nội dung. Đối tượng tạo bằng `new String("HIGH")` khiến sai sót dễ quan sát. Bỏ chú thích và thử từng lời gọi còn lại: `normalizeName(null)` gây `NullPointerException`; `average(new int[0])` gây `ArithmeticException` vì chia cho 0.

| Vị trí | Đường đi/điều kiện gây vấn đề | Vấn đề cần đánh giá | Công cụ có thể báo gì? |
| --- | --- | --- | --- |
| `level == "HIGH"` | Đối tượng `String` khác nhau nhưng nội dung giống nhau | So sánh tham chiếu thay vì nội dung | Quy tắc so sánh `String` bằng `==` |
| `name.trim()` trong nhánh `name == null` | Nhánh đã khẳng định `name` là `null` | Giải tham chiếu chắc chắn gây NPE nếu đi vào nhánh | Null dereference / nullness |
| `total / scores.length` | `scores.length == 0` | Chia cho 0; chưa xử lý mảng rỗng | Có thể bị cảnh báo tùy khả năng suy luận của công cụ |
| `total += score` | Tổng lớn vượt miền `int` | Tràn số làm sai giá trị trung bình | Có thể không bị phát hiện bởi quy tắc đang bật |

**Bài tập quan trọng:** Trước khi mở công cụ, hãy ghi lại đầu vào kích hoạt từng lỗi, hậu quả, mức ưu tiên dự kiến và lý do. Khi đối chiếu với báo cáo quét, đừng giả định công cụ nào cũng sẽ phát hiện cả bốn trường hợp: mỗi công cụ có quy tắc và mức độ phân tích khác nhau. Trường hợp không được cảnh báo còn giúp bạn nhận ra **false negative** (vấn đề có thật nhưng bị bỏ sót).

## 4. Chặng 2 — Chạy công cụ và biết mình đang đọc loại kết quả nào

Trên hệ sinh thái Java, nên bắt đầu bằng số ít công cụ có vai trò rõ ràng:

| Công cụ | Điểm quan sát chính | Cách dùng phù hợp trong lộ trình |
| --- | --- | --- |
| **Checkstyle** | Quy ước mã, cách đặt tên, cấu trúc, tài liệu và một số quy tắc cú pháp | Giúp nhóm thống nhất kiểu viết; không xem cảnh báo style là bằng chứng lỗi chạy |
| **PMD** | Quy tắc trên mã nguồn, mẫu mã dễ lỗi, độ phức tạp, khả năng bảo trì; khả năng phụ thuộc quy tắc được bật | Thử tìm đoạn mã dư thừa hoặc khó duy trì |
| **SpotBugs** | Phân tích bytecode Java, mẫu lỗi và một số suy luận luồng dữ liệu | Ưu tiên thử trên hai vấn đề `String` và null trong ví dụ |
| **Error Prone** | Kiểm tra lỗi lúc biên dịch Java, tích hợp với `javac` | Hữu ích khi muốn phản hồi sát thời điểm compile |
| **SonarQube/SonarCloud** | Tổng hợp vấn đề theo quy tắc, chỉ số và quality gate của dự án | Dùng khi mở rộng sang quy trình nhóm và theo dõi mã mới |

Chọn công cụ theo câu hỏi cần trả lời. Ví dụ, Checkstyle thường phù hợp với câu hỏi “mã có theo quy ước không?”, còn SpotBugs phù hợp hơn với “bytecode có mẫu lỗi nguy hiểm nào?”. Không so sánh số cảnh báo tuyệt đối giữa hai công cụ để kết luận công cụ nào “tốt hơn”.

Với dự án Maven **đã cấu hình SpotBugs Maven Plugin**, có thể chạy:

```bash
mvn -B -ntp compile
mvn -B -ntp spotbugs:spotbugs
mvn -B -ntp spotbugs:check
```

Lệnh đầu tạo bytecode để phân tích. Mục tiêu `spotbugs` tạo kết quả; mục tiêu `check` có thể làm build thất bại khi phát hiện lỗi theo cấu hình plugin. Nếu plugin chưa có trong dự án, thêm và **chốt phiên bản plugin tương thích với JDK/build của nhóm** trước khi thực hành. Trong IDE, có thể dùng plugin/inspection tương ứng để xem vấn đề ngay tại mã; kết quả IDE và CI chỉ so sánh trực tiếp khi dùng cùng phiên bản, cùng bộ quy tắc và phạm vi phân tích.

Khi đọc một cảnh báo, luôn tìm đủ các trường sau (tên trường có thể khác nhau giữa các công cụ):

- **Vị trí và đường đi:** tệp, lớp, phương thức, dòng và những nhánh liên quan.
- **Quy tắc:** mã định danh/rule ID và nội dung quy tắc; phân biệt thông điệp của công cụ với mô tả lỗi của người phân tích.
- **Mức nghiêm trọng và độ tin cậy:** thông tin giúp sắp thứ tự xem xét; mức xếp hạng phụ thuộc cấu hình, không thay thế đánh giá tác động thực tế.
- **Điều kiện kích hoạt và tác động:** đầu vào nào dẫn đến lỗi, lỗi có lộ ra ngoài hay bị ràng buộc chặn?
- **Cách khắc phục và bằng chứng:** sửa thế nào, có kiểm thử hay đường đi chứng minh hay chưa.

Một dòng cảnh báo minh họa có thể được diễn đạt là: `isHighPriority: so sánh String bằng ==`. Đây chỉ là **ví dụ diễn giải**, không phải bản ghi đầu ra nguyên văn hay cam kết về rule ID của một phiên bản công cụ cụ thể.

## 5. Chặng 3 — Giải thích được tại sao công cụ có thể suy luận lỗi

### 5.1. Luồng điều khiển: nhánh nào có thể được thực thi?

*Control-flow graph* (CFG) biểu diễn các khối lệnh và cạnh chuyển điều khiển. Với `normalizeName`, có hai nhánh sau phép kiểm tra:

```text
          name == null?
           /       \
         Đúng      Sai
          |         |
   name là null   name khác null
          |         |
     name.trim()  name.trim()
       (NPE)      (hợp lệ về null)
```

Việc kiểm tra null **không tự động làm mã an toàn**; quan trọng là trạng thái dữ liệu trên từng nhánh. Trong nhánh đúng, gọi `trim()` là lỗi chắc chắn nếu nhánh được đi tới. Trong nhánh sai, phương thức `trim()` an toàn về mặt null, dù ứng dụng vẫn có thể còn ràng buộc nghiệp vụ khác.

### 5.2. Luồng dữ liệu: giá trị thay đổi ra sao?

*Data-flow analysis* theo dõi thông tin về biến qua các phép gán, điều kiện và lời gọi hàm. Một phép phân tích null đơn giản có thể dùng miền trừu tượng:

```text
NULL         : chắc chắn null
NON_NULL     : chắc chắn khác null
MAYBE_NULL   : có thể null hoặc khác null
```

Ở đầu `normalizeName`, nếu chưa biết hợp đồng của tham số, `name` có thể mang trạng thái `MAYBE_NULL`. Sau `if (name == null)`, nhánh đúng thu hẹp thành `NULL`, còn nhánh sai thành `NON_NULL`. Đây là một ví dụ của **diễn giải trừu tượng**: công cụ dùng mô hình trạng thái rút gọn, thay vì thử mọi giá trị `String` có thể có.

Với `average`, thông tin `scores.length` có thể bằng 0 tạo rủi ro tại phép chia. Một số bộ phân tích không đủ ngữ cảnh để xác định điều kiện này, trong khi con người hoặc kiểm thử biên dễ tái hiện. Kết quả còn phụ thuộc khả năng phân tích liên thủ tục (interprocedural analysis), mô hình thư viện, độ sâu phân tích và cấu hình.

### 5.3. Từ dữ liệu không tin cậy đến nguy cơ bảo mật

Phân tích luồng dữ liệu trong bảo mật thường quan tâm đến **source → propagation → sink**:

```text
Input bên ngoài (source)
           |
    Ghép/chuyển đổi dữ liệu
           |
 Lời gọi nhạy cảm (sink)
```

Ví dụ, nối trực tiếp dữ liệu người dùng vào chuỗi SQL rồi thực thi là một mẫu có nguy cơ SQL injection. Cần kiểm tra thực tế dữ liệu đi đến câu lệnh SQL như thế nào, có dùng truy vấn tham số hay không và nguồn dữ liệu có đáng tin hay không. Sửa đúng hướng là dùng `PreparedStatement` với tham số được ràng buộc, thay vì chỉ lọc một vài ký tự đầu vào. Cảnh báo “có luồng dữ liệu không tin cậy” vẫn cần được xác minh; đồng thời việc công cụ không cảnh báo **không chứng minh** mọi đường đi đều an toàn.

Những trường hợp đi qua reflection, mã sinh tự động, lời gọi đa hình, thư viện chưa được mô hình hóa hoặc ràng buộc nghiệp vụ bên ngoài thường khó suy luận hơn. Đó là lý do có **false positive** (cảnh báo nhưng ngữ cảnh thực tế không có lỗi) và **false negative**.

## 6. Chặng 4 — Sửa lỗi, kiểm chứng và xử lý false positive

Sau khi giải thích được lỗi mẫu, có thể sửa lớp Java như sau:

```java
import java.util.Objects;

public final class StaticAnalysisLab {
    private StaticAnalysisLab() {}

    static boolean isHighPriority(String level) {
        return "HIGH".equals(level);
    }

    static String normalizeName(String name) {
        return Objects.requireNonNull(name, "name").trim();
    }

    static int average(int[] scores) {
        Objects.requireNonNull(scores, "scores");
        if (scores.length == 0) {
            throw new IllegalArgumentException("scores must not be empty");
        }

        long total = 0L;
        for (int score : scores) {
            total += score;
        }
        return (int) (total / scores.length);
    }
}
```

Điểm cần hiểu ở bản sửa:

- `"HIGH".equals(level)` so sánh nội dung, đồng thời trả về `false` nếu `level == null`.
- `Objects.requireNonNull` làm **hợp đồng đầu vào rõ ràng**: nhận `null` sẽ bị từ chối ngay. Nếu nghiệp vụ muốn chấp nhận null, phải chọn hành vi khác (ví dụ giá trị mặc định), không máy móc dùng `requireNonNull`.
- Mảng rỗng được từ chối bằng ngoại lệ có ý nghĩa thay vì để phép chia gây lỗi tình cờ. Dùng `long` cho tổng để tránh tràn `int` khi cộng nhiều điểm số; kết quả trung bình của các số `int` vẫn nằm trong miền `int`.
- Mỗi sửa đổi cần kiểm thử theo **hợp đồng thực tế**, kể cả `null`, rỗng, giá trị lớn và đường đi bình thường.

Để đánh giá từng cảnh báo, dùng quy trình sau:

1. **Tái hiện hoặc chứng minh đường đi:** tạo một đầu vào thử, đọc điều kiện, xem caller và hợp đồng API. Có thể chưa chạy được, nhưng phải có lập luận cụ thể.
2. **Đánh giá tác động:** sai kết quả, crash, rò rỉ dữ liệu, nguy cơ tấn công hay chỉ là quy ước? Có reachable từ đầu vào thực tế không?
3. **Chọn kết luận:** `true positive`, `false positive`, `accepted risk` (rủi ro thật được chấp thuận theo quy trình) hoặc `needs investigation`. Không gộp “chưa hiểu” vào false positive.
4. **Ghi bằng chứng:** đường đi, đầu vào, test, pull request sửa lỗi hoặc lý do loại trừ cụ thể. Nếu suppress một rule, giới hạn phạm vi và ghi người sở hữu/lý do.
5. **Quét lại cùng cấu hình:** bảo đảm cảnh báo đã xử lý đúng và không tạo thêm lỗi liên quan.

Ví dụ về **false positive có thể xảy ra**: dự án có hàm `validateName(name)` do nhóm tự viết, bảo đảm trả về bình thường chỉ khi `name != null`; một công cụ không phân tích xuyên qua hàm này có thể tiếp tục báo `name.length()` nguy cơ NPE. Muốn kết luận false positive phải **đọc thật phần triển khai và các nhánh thoát** của `validateName`; tên hàm “validate” tự nó không đủ làm bằng chứng.

Một mẫu ghi nhận ngắn:

| Trường | Ví dụ điền |
| --- | --- |
| ID/vị trí | `SA-014` — `OrderService.java:87` |
| Quy tắc | Possible null dereference |
| Tình trạng | Needs investigation |
| Bằng chứng hiện có | Giá trị được kiểm tra trong một helper; chưa xác minh mọi nhánh của helper |
| Hành động tiếp theo | Đọc helper và thêm test với null; người phụ trách: chủ sở hữu module |

ID và vị trí ở bảng là dữ liệu minh họa, không phải cảnh báo thực từ dự án nào.

## 7. Chặng 5 — Mở rộng từ ví dụ sang dự án Java thực tế

Khi chuyển sang dự án, hãy tránh bật mọi rule rồi buộc nhóm xử lý hàng trăm cảnh báo ngay lập tức. Cần có **baseline**, cách phân loại, phạm vi ưu tiên và phép so sánh có ý nghĩa.

### Bước 1. Chốt phạm vi và điều kiện phân tích

Ghi lại commit được quét, JDK, bản công cụ, bản rule set, các module, mã test và mã sinh tự động có nằm trong phạm vi hay không, cùng lệnh chạy. Với phân tích bytecode như SpotBugs, build phải tạo được class tương ứng trước khi quét. Nếu thay rule set hoặc phạm vi giữa hai lần đo, phải ghi rõ vì số lượng cảnh báo có thể tăng/giảm **chỉ do đổi cấu hình**.

### Bước 2. Tạo baseline và chọn nhóm cảnh báo đầu tiên

Quét nhánh chính tại một commit cố định, lưu báo cáo và tổng hợp theo **mức độ, quy tắc, module, trạng thái đã xác minh**. Bắt đầu với lỗi có tác động rõ như null dereference có đường đi thực tế, so sánh sai, sử dụng tài nguyên không an toàn hoặc luồng dữ liệu nguy hiểm. Với bảo mật, ưu tiên xác minh nguồn đầu vào, khả năng chạm tới sink và các biện pháp phòng vệ hiện có; không xếp hạng chỉ dựa trên tên rule.

### Bước 3. Phân công và xử lý theo thay đổi

Mỗi cảnh báo ưu tiên cần một người phụ trách và quyết định rõ ràng. Khi sửa một phần mã, nhóm cũng xem các cảnh báo liên quan trên phần mã đó. Các cảnh báo cũ còn tồn tại được theo dõi thành backlog có thứ tự. Quy trình này tránh tình trạng cảnh báo lịch sử làm nhóm mất khả năng nhận biết vấn đề vừa xuất hiện.

### Bước 4. Đo kết quả bằng nhiều chỉ số

| Chỉ số | Đọc như thế nào | Lưu ý |
| --- | --- | --- |
| Cảnh báo tồn tại | Số cảnh báo chưa đóng tại cùng phạm vi và rule set | Không đồng nghĩa số lỗi thật |
| Cảnh báo mới | Cảnh báo xuất hiện so với baseline/commit tham chiếu | Nên là trọng tâm của quality gate |
| Cảnh báo đã xử lý | Số cảnh báo biến mất do sửa hoặc có quyết định xác minh | Tách riêng sửa lỗi và suppress |
| Tỷ lệ true positive đã xác minh | Số true positive / (true positive + false positive) trong **tập đã phân loại** | Không ngoại suy máy móc cho toàn dự án; loại `needs investigation` khỏi mẫu số |
| Thời gian xử lý | Từ lúc phát hiện đến khi có kết luận hoặc bản sửa | Giúp tìm điểm nghẽn trong quy trình |
| Lỗi lọt qua | Lỗi phát hiện bởi test, review hoặc sự cố mà phân tích tĩnh đã bỏ sót | Dùng để cải thiện rule set và cách kết hợp công cụ |

Ví dụ **giả định**, sau một đợt quét cùng cấu hình có 100 cảnh báo đang mở. Nhóm sửa hoặc xử lý hợp lệ 18 cảnh báo cũ, đồng thời có 3 cảnh báo mới, nên còn `100 - 18 + 3 = 85` cảnh báo đang mở. Riêng trong 20 cảnh báo đã được điều tra, có 13 true positive, 5 false positive và 2 cần làm rõ: tỷ lệ true positive **trên 18 trường hợp đã kết luận** là `13 / (13 + 5) ≈ 72,2%`. Đây là số đo của **mẫu được xem xét**, không phải độ chính xác tuyệt đối của công cụ.

### Bước 5. Kết hợp công cụ với các nguồn kiểm chứng khác

Code review giúp hiểu hợp đồng nghiệp vụ; unit/integration test quan sát hành vi khi chạy; phân tích tĩnh giúp kiểm tra nhiều đường đi và mẫu lỗi một cách nhất quán. Với thư viện có lỗ hổng đã công bố, cần thêm kiểm tra phụ thuộc (Software Composition Analysis, SCA); kiểm tra phụ thuộc và quét lỗ hổng của mã ứng dụng là hai phạm vi khác nhau. Không coi một lần quét “0 cảnh báo” là chứng nhận ứng dụng không có lỗi.

## 8. Chặng 6 — Đưa kết quả vào IDE, build và CI

Một vòng phản hồi hiệu quả có ba điểm chạm:

| Điểm chạm | Mục đích | Phản hồi mong muốn |
| --- | --- | --- |
| **IDE** | Phát hiện sớm khi đang sửa phương thức | Vị trí dễ mở, gợi ý sửa, quy tắc phù hợp |
| **Build cục bộ** | Xác minh trước khi gửi thay đổi | Lệnh chuẩn hóa, có thể tái chạy như CI |
| **CI / pull request** | Bảo vệ nhánh chung, cung cấp dấu vết kiểm tra | Báo cáo lưu được, lỗi đủ nghiêm trọng trên mã mới khiến pipeline thất bại |

Ví dụ, trong dự án Maven có plugin được chốt phiên bản, có thể cấu hình mục tiêu `spotbugs` và `check` ở pha `verify`:

```xml
<plugin>
    <groupId>com.github.spotbugs</groupId>
    <artifactId>spotbugs-maven-plugin</artifactId>
    <!-- Khai báo thuộc tính này trong pom.xml bằng phiên bản nhóm đã chọn. -->
    <version>${spotbugs.plugin.version}</version>
    <executions>
        <execution>
            <phase>verify</phase>
            <goals>
                <goal>spotbugs</goal>
                <goal>check</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Đoạn XML này đặt **trong `<build><plugins>` của `pom.xml`**, đồng thời phải khai báo thuộc tính `spotbugs.plugin.version` bằng một phiên bản thực tế tương thích. Đây là ví dụ cấu trúc tích hợp, không phải cấu hình độc lập có thể chạy khi chưa điền thuộc tính. Khi plugin đã được cấu hình, lệnh chung cho môi trường build/CI là:

```bash
mvn -B -ntp clean verify
```

Pha `verify` chạy các mục tiêu đã gắn vào lifecycle. Nếu muốn chặn **chỉ cảnh báo mới** thay vì toàn bộ cảnh báo cũ, nhóm phải bổ sung cơ chế baseline/differential analysis hoặc quality gate từ nền tảng đang dùng; riêng việc thêm `spotbugs:check` **không mặc định có nghĩa** nó chỉ kiểm tra mã mới. Cũng cần xác định cách pipeline lưu báo cáo, hiển thị vị trí trên pull request và xử lý khi hệ thống quét lỗi kỹ thuật.

Một quy trình nâng dần chất lượng có thể đi theo thứ tự:

1. **Giai đoạn quan sát:** quét tự động, hiển thị và lưu báo cáo; chưa chặn merge, đo số lượng và chất lượng cảnh báo.
2. **Giai đoạn kiểm soát mã mới:** chặn những cảnh báo mới thuộc nhóm đã được đồng thuận về tác động và độ tin cậy; có cách xin ngoại lệ được ghi nhận.
3. **Giai đoạn giảm nợ cũ:** giao mục tiêu giảm baseline theo module, ưu tiên lỗi đã xác minh; kiểm tra lại sau thay đổi rule/version.

Đối với cảnh báo có khả năng khai thác bảo mật cao hoặc lỗi nghiêm trọng đã chứng minh, nhóm có thể đặt chính sách chặn sớm hơn. Chính sách phải nêu rõ **điều kiện chặn, quyền ngoại lệ, cách xem bằng chứng và người chịu trách nhiệm**. Số lượng cảnh báo không nên trở thành mục tiêu duy nhất khiến mọi người tìm cách suppress cho đủ chỉ tiêu.

## 9. Bài thực hành tổng hợp và tiêu chí hoàn thành

Hãy thực hiện một mini-project gồm lớp Java ở chặng 1, bản sửa ở chặng 4 và một module Java nhỏ đang có test. Nộp **một báo cáo ngắn** có các phần:

1. **Dự đoán trước khi quét:** ít nhất ba vấn đề từ ví dụ, đầu vào gây lỗi và tác động.
2. **Kết quả công cụ:** tên/phiên bản công cụ, JDK, lệnh chạy, rule set, commit hoặc phiên bản mã được quét, ảnh chụp hoặc bản xuất các cảnh báo liên quan.
3. **Giải thích cơ chế:** ít nhất một nhánh CFG và một trạng thái luồng dữ liệu (chẳng hạn `NULL` trong nhánh `name == null`).
4. **Xử lý:** một sửa lỗi có test hoặc bước tái hiện trước/sau; một cảnh báo được phân loại kèm bằng chứng. Nếu không gặp false positive, chọn cảnh báo cần điều tra thay vì tự bịa một false positive.
5. **Mở rộng vào dự án:** một baseline được lưu, phân nhóm theo mức độ, bảng so sánh hai lần quét cùng cấu hình, đề xuất quality gate và chủ sở hữu.

Tự đánh giá bằng bảng sau:

| Tiêu chí | Đạt khi |
| --- | --- |
| Hiểu hành vi Java | Nêu đúng `==` với `String`, nhánh gây NPE và điều kiện chia cho 0 |
| Hiểu giới hạn công cụ | Phân biệt được kết quả quét với lỗi thực đã xác minh; nêu được một nguy cơ false negative |
| Phân tích cảnh báo | Có đường đi, điều kiện kích hoạt và tác động; không dựa duy nhất vào severity |
| Sửa lỗi có kiểm chứng | Test hoặc thí nghiệm chứng minh hành vi trước/sau phù hợp hợp đồng |
| Đánh giá dự án | Có baseline, cấu hình tái lập, cách theo dõi cảnh báo mới và chính sách xử lý rõ ràng |

## 10. Những sai lầm nên tránh khi học và triển khai

- **Tin vào số lượng:** 20 cảnh báo style không nhất thiết đáng ưu tiên hơn một luồng dữ liệu có nguy cơ lộ thông tin nhạy cảm.
- **Xem cảnh báo là lỗi chắc chắn:** cần kiểm tra reachable path, hợp đồng phương thức, đầu vào và giả định của công cụ.
- **Bỏ qua cảnh báo vì chưa tái hiện:** thiếu test chạy thành công không chứng minh đường đi được cảnh báo là bất khả thi.
- **Suppress trên diện rộng:** làm mất tín hiệu của những lần quét sau; nếu cần ngoại lệ, ghi lý do và giới hạn phạm vi.
- **So sánh hai báo cáo khác cấu hình:** đổi phiên bản công cụ, rule set hoặc phạm vi quét có thể làm chỉ số biến động dù mã không đổi.
- **Chỉ bật công cụ trong CI:** phản hồi đến quá muộn; nên hỗ trợ cả IDE hoặc lệnh build cục bộ.
- **Quên test và review:** phân tích tĩnh bổ trợ, không thay thế kiểm thử hành vi và đánh giá ngữ cảnh nghiệp vụ.

## 11. Câu hỏi tự kiểm tra

1. Nếu `name == null` là điều kiện vào nhánh, tại sao gọi `name.trim()` trong nhánh đó là vấn đề có thể chứng minh bằng luồng điều khiển?
2. Vì sao `"HIGH".equals(level)` phù hợp hơn `level == "HIGH"` khi kiểm tra nội dung chuỗi?
3. Trong phân tích null, trạng thái `MAYBE_NULL` khác `NULL` như thế nào? Việc hợp nhất hai nhánh có thể thay đổi trạng thái ra sao?
4. Một cảnh báo “possible SQL injection” cần những thông tin nào về source, propagation, sink và cách truy vấn được tham số hóa trước khi kết luận?
5. Nếu đột nhiên số cảnh báo tăng sau khi nâng cấp plugin, bạn cần kiểm tra những yếu tố nào trước khi cho rằng chất lượng mã giảm?
6. Vì sao `spotbugs:check` trên toàn dự án và quality gate chỉ chặn cảnh báo **mới** là hai chính sách khác nhau?

Khi tự trả lời được các câu hỏi đó bằng bằng chứng từ mã nguồn, báo cáo phân tích và test, bạn đã có nền tảng để tham gia đánh giá kết quả phân tích tĩnh trên một dự án Java thực tế.
