# Phân biệt mã nguồn, hành vi có thể xảy ra và hành vi đã quan sát

## Mục tiêu học tập

Khi đọc một đoạn Java, ta thường chuyển rất nhanh từ nhận xét “trong mã có phép chia” sang “chương trình sẽ chia cho 0” hoặc “chương trình đã chạy thử ổn nên không có lỗi”. Cả hai kết luận đều thiếu thông tin. Trong phân tích tĩnh, cần tách ba lớp:

1. **Mã nguồn (source code)**: chương trình được mô tả như thế nào, bao gồm câu lệnh, biểu thức, nhánh điều kiện, kiểu dữ liệu, lời gọi hàm và hợp đồng được viết ra.
2. **Hành vi có thể xảy ra (possible behaviors)**: những kết quả và chuỗi sự kiện mà chương trình *có thể* tạo ra khi thực thi với các đầu vào, trạng thái và môi trường thuộc phạm vi đang xét.
3. **Hành vi đã quan sát (observed behaviors)**: những điều đã thực sự được ghi nhận trong một tập lần chạy cụ thể, chẳng hạn qua kiểm thử, debugger, log, trace và giám sát hệ thống.

Sau bài này, người học có thể giải thích vì sao một cảnh báo phân tích tĩnh không đồng nghĩa lỗi chắc chắn xảy ra, vì sao kiểm thử chạy thành công không chứng minh mọi trường hợp đều an toàn, và cách đối chiếu cảnh báo với đường thực thi cùng bằng chứng runtime.

## 1. Ba lớp thông tin khác nhau

| Góc nhìn | Câu hỏi cần trả lời | Bằng chứng điển hình | Giới hạn |
| --- | --- | --- | --- |
| **Mã nguồn** | Chương trình *được viết* như thế nào? | File `.java`, cấu trúc AST, điều kiện `if`, lời gọi API, annotation | Bản thân văn bản mã không cho biết đầu vào nào đã xuất hiện khi chạy. |
| **Hành vi có thể xảy ra** | Với đầu vào, cấu hình và môi trường hợp lệ, chương trình *có thể làm gì*? | Phân tích luồng điều khiển, luồng dữ liệu, các ràng buộc đường đi, mô hình thư viện | Không gian trạng thái rất lớn; công cụ thường phải xấp xỉ và đặt giả định. |
| **Hành vi đã quan sát** | Trong những lần chạy đã đo, *điều gì thực sự xảy ra*? | Kết quả test, log, stack trace, metrics, profiler, distributed trace | Chỉ phản ánh những lần chạy đã thực hiện và những gì hệ thống ghi nhận được. |

Một file Java có thể chứa nhánh gây lỗi nhưng nhánh đó chưa từng được đi qua trong test. Ngược lại, một dòng Java trông đơn giản có thể dẫn đến nhiều kết quả vì dữ liệu thực tế, ngoại lệ từ thư viện, I/O hoặc lịch chạy giữa các luồng thay đổi.

**Điểm phân biệt quan trọng:** “Có dòng mã” chưa đủ để khẳng định “đường đi đến dòng mã khả thi”; “đường đi khả thi” chưa đủ để khẳng định “lỗi đã xảy ra”; và “chưa quan sát thấy lỗi” chưa đủ để khẳng định “lỗi không thể xảy ra”.

## 2. Ví dụ Java: cùng mã nguồn, nhiều khả năng, ít quan sát

Giả sử một hàm tính chỉ số theo số người dùng đang hoạt động:

```java
public final class RateCalculator {
    public static int calculateRate(int activeUsers, boolean trial) {
        if (activeUsers < 0) {
            throw new IllegalArgumentException("activeUsers must be >= 0");
        }

        int denominator = trial ? activeUsers - 1 : activeUsers;
        return 100 / denominator;
    }
}
```

### 2.1. Điều đọc được trực tiếp từ mã

- `activeUsers < 0` dẫn đến một `IllegalArgumentException`.
- Biến `denominator` phụ thuộc đồng thời vào `activeUsers` và `trial`.
- Phép chia số nguyên `100 / denominator` có thể phát sinh `ArithmeticException` khi mẫu số bằng 0.
- Hàm chưa có điều kiện kiểm tra riêng `denominator == 0`.

Các ý trên mô tả cấu trúc và ngữ nghĩa Java. Để xác định điều kiện gây lỗi, cần suy luận thêm qua các nhánh.

### 2.2. Những hành vi có thể xảy ra

Với lời gọi đến được hàm này và không có ràng buộc đầu vào bổ sung, các trường hợp sau đều khả thi:

| Lời gọi | Giá trị mẫu số | Hành vi có thể xảy ra |
| --- | ---: | --- |
| `calculateRate(10, false)` | `10` | Trả về `10`. |
| `calculateRate(1, true)` | `0` | Ném `ArithmeticException: / by zero`. |
| `calculateRate(0, false)` | `0` | Ném `ArithmeticException: / by zero`. |
| `calculateRate(0, true)` | `-1` | Trả về `-100`, có thể trái quy tắc nghiệp vụ dù không có ngoại lệ. |
| `calculateRate(-1, false)` | Không được tính | Ném `IllegalArgumentException` tại nhánh đầu. |

Từ hai nhánh tính mẫu số, ta xác định chính xác điều kiện chia cho 0 trong phạm vi hàm:

```text
trial == true  và activeUsers == 1
hoặc
trial == false và activeUsers == 0
```

Đây là **điều kiện có thể gây lỗi**, không phải bằng chứng đã có người dùng gặp lỗi. Nếu tầng gọi luôn bảo đảm `activeUsers >= 2`, cả hai đường chia cho 0 có thể bị loại khỏi phạm vi vận hành đó; nhưng phải xác minh ràng buộc thật sự được thực thi ở mọi entry point.

### 2.3. Điều đã quan sát được

Giả sử bộ kiểm thử chỉ có:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class RateCalculatorTest {
    @Test
    void normalRate() {
        assertEquals(10, RateCalculator.calculateRate(10, false));
    }
}
```

Lần chạy này chứng minh rằng **trong môi trường chạy test đó**, với `(10, false)`, hàm trả về `10`. Nó không thử nhánh `trial == true`, không thử `activeUsers == 0`, và không phủ định các khả năng ở bảng trên.

Tương tự, nếu log production chỉ ghi nhận các lần gọi với `activeUsers >= 10`, ta mới biết những sự kiện **được log ghi nhận** có dạng như vậy. Cần xét cả mức độ bao phủ của log, sampling, thời gian quan sát và các lời gọi không được ghi nhận trước khi suy ra điều gì về toàn hệ thống.

## 3. Từ cú pháp đến đường thực thi

Phân tích tĩnh không chạy lần lượt mọi bộ dữ liệu. Công cụ xây dựng mô hình từ mã nguồn hoặc bytecode, rồi suy luận về các giá trị và đường đi.

```mermaid
flowchart TD
    S["Mã nguồn / bytecode"] --> CFG["Luồng điều khiển: nhánh, vòng lặp, ngoại lệ"]
    S --> DFG["Luồng dữ liệu: giá trị đi từ đâu đến đâu"]
    CFG --> A["Mô hình phân tích tĩnh"]
    DFG --> A
    A --> W["Kết luận / cảnh báo về hành vi có thể xảy ra"]
    S --> R["Chương trình được thực thi với dữ liệu và môi trường cụ thể"]
    R --> O["Test, log, trace: hành vi đã quan sát"]
    W -. "Đối chiếu, tái hiện và xác minh" .-> O
```

Trong ví dụ `calculateRate`:

- **Luồng điều khiển (control flow)** giúp biết các đường qua `if`, phép chọn `trial ? ... : ...` và câu lệnh `return`. Nhánh ném ngoại lệ kết thúc đường đi đó.
- **Luồng dữ liệu (data flow)** cho biết `denominator` nhận giá trị từ `activeUsers` hoặc `activeUsers - 1` rồi đi vào toán tử `/`.
- **Phân tích khoảng giá trị (interval analysis)** có thể suy ra sau nhánh kiểm tra rằng `activeUsers >= 0`, nhưng thông tin này **chưa** bảo đảm mẫu số khác 0.
- **Diễn giải trừu tượng (abstract interpretation)** mô phỏng tác động của câu lệnh trên các miền giá trị xấp xỉ (ví dụ khoảng số, khả năng null, trạng thái tài nguyên) thay vì liệt kê mọi giá trị cụ thể.
- **Phân tích nhạy với đường đi (path-sensitive analysis)** giữ quan hệ giữa điều kiện `trial`, `activeUsers` và `denominator`, nhờ đó xác định đường gây lỗi cụ thể hơn. Phân tích không nhạy với đường đi có thể gộp các trạng thái, tạo thêm cảnh báo không khả thi.

Một nhánh xuất hiện trong mã chưa chắc khả thi. Chẳng hạn `if (x > 10 && x < 0)` có hai điều kiện không thể cùng đúng với cùng một giá trị `int x`. Kiểm tra tính khả thi của đường đi giúp tách nhánh **có trong cú pháp** khỏi nhánh **có thể được thực hiện**.

## 4. Mối quan hệ giữa khả năng và quan sát

Đặt:

- `B`: tập hành vi thực sự *có thể* xảy ra theo ngữ nghĩa chương trình và phạm vi đầu vào/môi trường đã xác định.
- `O`: tập hành vi đã được ghi nhận trong những lần chạy thuộc phạm vi đó.
- `A`: tập hành vi mà một bộ phân tích tĩnh cho là có thể, nếu công cụ biểu diễn hành vi theo cách cho phép so sánh tập hợp.

Khi quan sát trung thực và công cụ **xấp xỉ bao phủ (over-approximation) một cách sound** đối với thuộc tính đang xét, quan hệ kỳ vọng là:

```text
O ⊆ B ⊆ A
```

Điều này có hai hệ quả:

1. Nếu hành vi không có trong `O`, nó vẫn có thể nằm trong `B`: chưa quan sát không có nghĩa là không thể.
2. Nếu hành vi có trong `A` nhưng không nằm trong `B`, cảnh báo có thể là **false positive**: công cụ mô hình hóa một khả năng thực tế không đến được.

Quan hệ `B ⊆ A` **không phải cam kết của mọi sản phẩm phân tích tĩnh**. Công cụ thực tế có thể bỏ qua thư viện, dùng heuristic, giới hạn độ sâu, đặt giả định sai hoặc chủ động đánh đổi để giảm cảnh báo. Khi ấy có thể xảy ra **false negative**: lỗi có thể xảy ra nhưng không được báo. Tính *sound* luôn phải nói rõ đối với loại thuộc tính, ngữ nghĩa và giả định nào.

Ngược lại, có những kỹ thuật tìm một tập nhỏ các hành vi có thể xảy ra (under-approximation), ví dụ khám phá được một đường đi có đầu vào cụ thể. Chúng có thể cung cấp bằng chứng mạnh cho một lỗi tái hiện được, nhưng không bao phủ mọi hành vi còn lại.

**Lưu ý về `O`:** log và telemetry thường chỉ ghi lại *một phần* dấu vết thực thi. Sự kiện không xuất hiện trong log có thể do thiếu instrumentation hoặc bị lấy mẫu, chứ không chứng minh sự kiện không xảy ra. Khi dùng `O` để suy luận, hãy nói rõ ta đang xét “hành vi đã quan sát qua kênh nào”.

## 5. Vì sao ba lớp có thể khác nhau?

### Đầu vào và ràng buộc nghiệp vụ

Cùng một hàm có thể nhận dữ liệu từ REST API, batch job và lời gọi nội bộ. Một API có validation không chứng minh tất cả entry point đều có validation. Hợp đồng như “`activeUsers` luôn dương” chỉ có ích nếu được thực thi, kiểm chứng hoặc mô hình hóa phù hợp.

### Trạng thái và môi trường

Kết quả có thể thay đổi theo cấu hình, feature flag, phiên bản phụ thuộc, dữ liệu trong database, quyền truy cập, hệ điều hành, thời gian, mạng và ngoại lệ I/O. Phân tích bỏ qua các yếu tố này có thể xem nhẹ hành vi thực hoặc dự đoán thêm hành vi không xảy ra ở cấu hình cụ thể.

### Tính đồng thời và mã động

Thread scheduling, race condition, reflection, dynamic class loading, native method và dependency injection có thể khiến mô hình gọi hàm hoặc trạng thái phức tạp. Một test chạy qua 1.000 lần vẫn không bảo đảm đã gặp mọi interleaving. Static analyzer cũng có thể không mô hình hóa đầy đủ các thao tác động.

### Khác biệt giữa source và bytecode

Java source là đầu vào cho compiler; JVM thực thi bytecode và các thư viện đã được nạp. Compiler có thể tạo mã hỗ trợ cho lambda, `try-with-resources`, thao tác với `switch`, hoặc dùng bytecode được sinh bởi công cụ khác. Vì vậy:

- **Phân tích source** tận dụng cấu trúc câu lệnh, kiểu và vị trí viết mã; có thể phát hiện vấn đề sớm trong IDE hoặc lúc biên dịch.
- **Phân tích bytecode** nhìn thấy các class đã biên dịch, kể cả nhiều đường xử lý do compiler tạo ra; kết quả phụ thuộc vào artifact và dependency thực sự được đưa vào phân tích.
- **Quan sát runtime** ghi nhận hành vi từ bản build, cấu hình, dữ liệu và JVM đang chạy tại thời điểm đó.

Chẳng hạn, Error Prone làm việc trong quá trình biên dịch Java, còn SpotBugs phân tích bytecode. Dù đứng ở lớp khác nhau, cả hai vẫn suy luận tĩnh; việc phân tích `.class` không tự biến kết quả thành “hành vi đã quan sát”.

## 6. Hiểu đúng cảnh báo, false positive và false negative

Giả sử công cụ báo ở dòng `return 100 / denominator;`:

> Possible division by zero.

Diễn giải đúng là: **theo dữ liệu, quy tắc và giả định của công cụ, tồn tại khả năng mẫu số bằng 0**. Không nên tự động đổi thành “production đã gặp lỗi” hoặc “100% người dùng sẽ gặp lỗi”.

Ba trường hợp cần phân biệt:

| Kết quả | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **True positive** | Có đầu vào hợp lệ `(1, true)` dẫn đến chia cho 0; analyzer cảnh báo đúng. | Sửa điều kiện, hợp đồng hoặc xử lý lỗi; bổ sung test tái hiện. |
| **False positive** | Analyzer cảnh báo tại một lời gọi, nhưng ràng buộc được thực thi trên *mọi* đường đến lời gọi bảo đảm mẫu số luôn khác 0. | Chứng minh invariant/đường đi, cải thiện annotation hoặc mô hình; chỉ suppress có lý do và phạm vi rõ. |
| **False negative** | Có đường lỗi khả thi nhưng analyzer không cảnh báo vì không nhận diện luồng dữ liệu qua reflection/thư viện hoặc vì giới hạn phân tích. | Tăng kiểm thử, review và cấu hình quy tắc; không xem báo cáo sạch là bằng chứng tuyệt đối. |

Đôi khi chính tiêu chuẩn “đầu vào hợp lệ” đang được tranh luận. Nếu API công khai có thể nhận `activeUsers = 0`, lỗi là đường đi khả thi; nếu thiết kế quy định số người dùng luôn lớn hơn 1 thì cần xem quy định được bảo đảm tại những điểm gọi nào. Việc đánh giá cảnh báo phải gắn với **phạm vi** và **bằng chứng**, không chỉ với ý định của tác giả.

Mã sửa có thể kiểm tra rõ điều kiện trước khi chia:

```java
public static int calculateRate(int activeUsers, boolean trial) {
    if (activeUsers <= 0) {
        throw new IllegalArgumentException("activeUsers must be positive");
    }
    int denominator = trial ? activeUsers - 1 : activeUsers;
    if (denominator == 0) {
        throw new IllegalArgumentException("denominator must not be zero");
    }
    return 100 / denominator;
}
```

Đây là một **lựa chọn hợp đồng API**: các trường hợp không hợp lệ giờ nhận thông báo chủ động thay vì `ArithmeticException`. Trong hệ thống thật, cần thống nhất với nghiệp vụ xem nên từ chối, trả giá trị mặc định hay dùng công thức khác; không phải cứ chặn exception là đã đúng yêu cầu sản phẩm.

## 7. Ví dụ bảo mật: luồng dữ liệu chưa được quan sát không có nghĩa là an toàn

Xét đoạn JDBC đơn giản:

```java
static void printMatchingUserIds(
        java.sql.Connection connection, String name
) throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + name + "'";
    try (java.sql.Statement statement = connection.createStatement();
         java.sql.ResultSet rs = statement.executeQuery(sql)) {
        while (rs.next()) {
            System.out.println(rs.getLong("id"));
        }
    }
}
```

**Ở lớp mã nguồn:** dữ liệu `name` được nối thẳng vào chuỗi SQL. **Ở lớp hành vi có thể:** nếu `name` nhận dữ liệu không đáng tin cậy và đường gọi được thực thi, nội dung nhập có thể thay đổi cấu trúc câu truy vấn, dẫn đến nguy cơ SQL injection tùy hệ quản trị và ngữ cảnh. **Ở lớp đã quan sát:** test chỉ dùng tên `"Lan"` và trả kết quả chính xác không chứng minh các giá trị khác an toàn.

Một phép **taint analysis** điển hình theo dấu từ *source* (đầu vào không tin cậy) qua các phép biến đổi tới *sink* (`executeQuery`). Công cụ có thể phát cảnh báo trước khi có sự cố thực tế. Một cách khắc phục phổ biến là dùng truy vấn tham số hóa bằng `PreparedStatement`:

```java
try (java.sql.PreparedStatement statement = connection.prepareStatement(
        "SELECT id FROM users WHERE name = ?")) {
    statement.setString(1, name);
    try (java.sql.ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("id"));
        }
    }
}
```

Ví dụ này cho thấy phân tích tĩnh hướng tới **nguy cơ theo luồng và điều kiện**; telemetry, test bảo mật và xác minh môi trường giúp đánh giá độ khả thi và mức độ ảnh hưởng.

## 8. Quy trình thực hành khi gặp một cảnh báo Java

1. **Đọc quy tắc và vị trí báo lỗi.** Xác định loại vấn đề: chia cho 0, null dereference, resource leak, dead code hay luồng dữ liệu nguy hiểm; kiểm tra nguồn là phân tích source hay bytecode.
2. **Truy ngược giá trị.** Với một sink như `/` hoặc `executeQuery`, tìm các giá trị đi đến đó qua phép gán, lời gọi hàm và tham số.
3. **Dựng đường đi.** Xem điều kiện rẽ nhánh, ngoại lệ, vòng lặp, method dispatch, entry point và các bất biến. Hỏi có bộ đầu vào/môi trường *khả thi* nào tạo ra tình trạng được báo không.
4. **Tách giả định của công cụ với bảo đảm của hệ thống.** Một annotation, comment, validation phía UI hay test fixture không nhất thiết bảo đảm ở mọi lời gọi.
5. **Đối chiếu bằng chứng runtime.** Dùng unit/integration test, log và trace để tìm ví dụ cụ thể. Kiểm tra độ bao phủ, cấu hình và phiên bản bản build của bằng chứng quan sát.
6. **Quyết định và ghi lại lý do.** Sửa nếu có nguy cơ khả thi; nếu xác nhận false positive, ghi đường đi và invariant chứng minh được trước khi suppress có chọn lọc.
7. **Ngăn tái diễn.** Thêm test biên, chạy analyzer trong IDE/build/CI, theo dõi cảnh báo mới và rà soát lại khi điều kiện đầu vào hoặc dependency thay đổi.

Phân tích tĩnh, kiểm thử động và quan sát production trả lời **những câu hỏi bổ sung cho nhau**. Một cảnh báo là giả thuyết có căn cứ cần xét tính khả thi; một test thành công là bằng chứng cho kịch bản đã chạy; và một log lỗi là bằng chứng mạnh rằng ít nhất một lần thực thi đã phát sinh vấn đề được ghi nhận.

## 9. Tự kiểm tra mức độ hiểu

**Câu 1.** Bộ test đạt 100% line coverage cho `calculateRate`. Điều đó có chứng minh không thể chia cho 0?

**Trả lời:** Không. Line coverage đo xem các dòng đã được thực thi hay chưa, không đảm bảo mọi tổ hợp giá trị hoặc điều kiện trên mỗi đường đi đã được thử. Cần xét ca `(1, true)` và `(0, false)`.

**Câu 2.** Static analyzer báo `Possible NullPointerException` nhưng dashboard chưa từng ghi nhận exception tương ứng. Có thể kết luận false positive chưa?

**Trả lời:** Chưa. Dashboard có thể thiếu dữ liệu hoặc đường đi hiếm chưa xuất hiện. Cần kiểm tra điều kiện khiến giá trị null đến điểm truy cập, ràng buộc tại mọi entry point và độ tin cậy của telemetry.

**Câu 3.** Phân tích bytecode có phải là một dạng kiểm thử động vì bytecode là thứ JVM chạy?

**Trả lời:** Không. Đọc và suy luận trên bytecode mà không thực thi những kịch bản cụ thể vẫn là **phân tích tĩnh**. Chỉ khi chạy chương trình và đo các sự kiện mới thu được hành vi đã quan sát.

### Ghi nhớ

- **Mã nguồn** cho biết chương trình được biểu diễn ra sao; cần ngữ nghĩa và điều kiện thực thi để suy luận sâu hơn.
- **Hành vi có thể xảy ra** phụ thuộc đầu vào, trạng thái, môi trường và tính khả thi của đường đi; analyzer thường chỉ đưa ra một mô hình xấp xỉ.
- **Hành vi đã quan sát** là bằng chứng về các lần chạy được đo, không phải danh sách đầy đủ mọi khả năng.
- **Cảnh báo phân tích tĩnh là thông tin để điều tra và phòng ngừa**: xác minh đường đi, đối chiếu runtime và sửa dựa trên hợp đồng thực của hệ thống.
