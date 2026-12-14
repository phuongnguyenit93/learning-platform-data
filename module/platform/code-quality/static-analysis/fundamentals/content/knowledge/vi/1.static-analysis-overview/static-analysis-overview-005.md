# Phân tích tĩnh bổ trợ trình biên dịch, kiểm thử và rà soát mã như thế nào

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt điều mà **trình biên dịch**, **công cụ phân tích tĩnh**, **kiểm thử** và **rà soát mã** có thể kết luận về cùng một đoạn chương trình.
- Giải thích vì sao phân tích luồng điều khiển, luồng dữ liệu và quy tắc bảo mật có thể tìm thấy lỗi dù mã Java biên dịch thành công và các bài kiểm thử hiện tại đều đạt.
- Đọc một cảnh báo, kiểm tra đường đi gây lỗi, đánh giá *false positive* và đưa kết quả phân tích vào IDE, build, CI và quy trình review.

Trong kỹ thuật chất lượng mã nguồn, bốn hoạt động này là những **lớp bằng chứng bổ sung**. Không hoạt động nào tự nó bảo đảm chương trình đúng hoặc an toàn. Phân tích tĩnh đặc biệt hữu ích vì xem xét mã nguồn hoặc bytecode **mà không cần chạy chương trình với đầu vào thực tế**; nhờ đó, nó có thể chỉ ra những đường đi mà bộ kiểm thử chưa từng kích hoạt.

## 1. Mỗi lớp trả lời một câu hỏi khác nhau

| Hoạt động | Câu hỏi chính | Cách tạo bằng chứng | Điểm mạnh | Giới hạn điển hình |
| --- | --- | --- | --- | --- |
| **Biên dịch** (`javac`) | Chương trình có hợp lệ theo cú pháp và quy tắc ngôn ngữ/kiểu dữ liệu không? | Phân tích cú pháp, kiểm tra kiểu, tên, quyền truy cập và một số ràng buộc luồng điều khiển. | Phát hiện lỗi chặn việc tạo bytecode; kết luận rõ ràng với các quy tắc ngôn ngữ. | Mã biên dịch được vẫn có thể ném `NullPointerException`, lộ dữ liệu hoặc sai nghiệp vụ. |
| **Phân tích tĩnh chuyên dụng** (SpotBugs, PMD, SonarJava, FindSecBugs...) | Những mẫu lỗi, dữ liệu nguy hiểm hoặc trạng thái bất thường nào có thể xuất hiện? | Duyệt mã/bytecode; dựng luồng điều khiển, luồng dữ liệu, suy luận trạng thái và so khớp quy tắc. | Khảo sát nhiều đường đi mà không phải chuẩn bị đầu vào và môi trường chạy cho từng đường. | Phụ thuộc mô hình và cấu hình; có thể cảnh báo nhầm hoặc bỏ sót lỗi. |
| **Kiểm thử** (JUnit, integration, end-to-end...) | Với những đầu vào và môi trường cụ thể này, hệ thống có cho kết quả mong đợi không? | Thực thi chương trình và đối chiếu kết quả, trạng thái hoặc tác động với điều kiện kiểm thử. | Xác nhận hành vi thực, tương tác runtime và yêu cầu nghiệp vụ có thể quan sát. | Chỉ bao phủ các tình huống, dữ liệu và môi trường được chạy hoặc sinh ra. |
| **Rà soát mã** (*code review*) | Thay đổi có đúng ý định, dễ bảo trì, hợp kiến trúc, an toàn và phù hợp miền nghiệp vụ không? | Con người đọc thay đổi, ngữ cảnh thiết kế, yêu cầu, các thử nghiệm và cảnh báo đi kèm. | Phát hiện sai yêu cầu, quyết định thiết kế tồi và rủi ro theo bối cảnh. | Tốn sự chú ý; dễ bỏ qua lỗi lặp lại, nhánh hiếm và đường dữ liệu dài. |

Một điểm cần phân biệt: **bản thân trình biên dịch cũng thực hiện một số phân tích tĩnh**. Trong bài này, “phân tích tĩnh” chủ yếu chỉ các công cụ bổ sung ngoài những kiểm tra tối thiểu của `javac`. Đây là sự phân biệt theo **mục đích sử dụng**, không phải hai kỹ thuật hoàn toàn tách biệt.

Ví dụ, `javac` có thể từ chối việc gán `String` cho một biến `int`, nhưng thường không chứng minh mọi phép truy cập đối tượng đều khác `null`. Công cụ phân tích tĩnh chuyên dụng có thể theo dõi trạng thái `null` qua các nhánh. Kiểm thử tái hiện lỗi bằng đầu vào cụ thể, còn reviewer quyết định cách sửa có đúng hành vi nghiệp vụ hay không.

## 2. Công cụ phân tích tĩnh nhìn thấy điều gì?

Với Java, công cụ có thể đọc **mã nguồn** (ví dụ cây cú pháp trừu tượng, AST) hoặc **bytecode** trong các file `.class`. Phân tích bytecode thường diễn ra sau bước biên dịch; phân tích dựa trên nguồn có thể chạy trước hoặc sau biên dịch tùy công cụ.

```mermaid
flowchart TD
    A[Thay đổi mã Java] --> B[Trình biên dịch kiểm tra cú pháp và kiểu]
    A --> C[Phân tích tĩnh trên mã nguồn]
    B --> D[Bytecode .class]
    D --> E[Phân tích tĩnh trên bytecode]
    D --> F[Thực thi unit và integration tests]
    C --> G[Danh sách phát hiện]
    E --> G
    F --> H[Kết quả và độ bao phủ kiểm thử]
    G --> I[Phân loại, sửa và kiểm chứng]
    H --> I
    I --> J[Code review với ngữ cảnh nghiệp vụ]
```

Để đi xa hơn cú pháp, bộ phân tích thường kết hợp các kỹ thuật sau:

1. **Đồ thị luồng điều khiển (CFG):** chia một phương thức thành các khối lệnh và nối các nhánh `if`, vòng lặp, `return`, ngoại lệ. CFG giúp hỏi: “Có đường đi nào tới lệnh này khi điều kiện X đúng không?”.
2. **Phân tích luồng dữ liệu:** truyền thông tin giữa các khối CFG, chẳng hạn “biến này có thể `null`”, “tài nguyên đã đóng chưa”, “giá trị này đến từ đầu vào bên ngoài”. Thông tin thường được gộp khi nhiều nhánh hội tụ.
3. **Diễn giải trừu tượng (*abstract interpretation*):** thay vì tính mọi giá trị thật, công cụ dùng các trạng thái gần đúng như `NULL` / `NON_NULL` / `UNKNOWN`, hay “đầu vào chưa được làm sạch”. Mô hình này làm việc phân tích khả thi nhưng có thể mất độ chính xác.
4. **Quy tắc phát hiện:** đối chiếu trạng thái suy luận với thao tác nguy hiểm, ví dụ gọi phương thức trên đối tượng có thể `null`, dùng dữ liệu không tin cậy để tạo truy vấn SQL, hoặc mở tài nguyên mà không đóng. Một số quy tắc chỉ nhận diện mẫu cú pháp; một số khác cần theo dấu qua nhiều hàm.

Thông tin phân tích có thể bị hạn chế bởi reflection, nạp lớp động, mã native, thư viện thiếu mô hình, cấu hình đặc thù hoặc đường đi quá phức tạp. Do đó, “không có cảnh báo” không có nghĩa “không có lỗi”.

## 3. Ví dụ: biên dịch thành công, kiểm thử xanh, nhưng vẫn có lỗi `null`

Giả sử một dịch vụ kiểm tra header `X-Token` từ request đã được chuyển thành `Map<String, String>`:

```java
import java.util.Map;

final class Auth {
    static boolean hasToken(Map<String, String> headers) {
        String token = headers.get("X-Token");
        if (token == null) {
            return !token.isBlank(); // Lỗi: token chắc chắn null tại đây
        }
        return !token.isBlank();
    }
}
```

**Trình biên dịch:** đoạn mã hợp lệ với Java 11 trở lên. `token` có kiểu `String`, `isBlank()` tồn tại, các nhánh đều trả về `boolean`. Hợp lệ về kiểu không đồng nghĩa an toàn khi chạy.

**Kiểm thử hiện có:** bài kiểm thử chỉ dùng `Map.of("X-Token", "abc")` sẽ đạt. Nó không cung cấp bằng chứng cho trường hợp thiếu header. Độ bao phủ cao ở những dòng khác cũng không tự bảo đảm nhánh nguy hiểm được kiểm tra.

**Phân tích tĩnh:** trên nhánh `if (token == null)`, trạng thái trừu tượng của `token` là `NULL`; lời gọi `token.isBlank()` yêu cầu một đối tượng. Quy tắc phát hiện dereference có thể báo `NullPointerException` trên đúng nhánh này. Đây là một đường đi cụ thể để người sửa mã kiểm chứng.

**Reviewer:** ngoài việc xác nhận nguy cơ NPE, reviewer cần hỏi: “Thiếu token thì phải trả về `false`, ném lỗi xác thực, hay dùng một chính sách khác?”. Công cụ không tự biết hợp đồng nghiệp vụ của `Auth`.

Nếu đặc tả nói “thiếu token hoặc token toàn khoảng trắng là không hợp lệ”, sửa như sau:

```java
static boolean hasToken(Map<String, String> headers) {
    String token = headers.get("X-Token");
    return token != null && !token.isBlank();
}
```

Sau đó thêm kiểm thử hồi quy bằng JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import org.junit.jupiter.api.Test;

class AuthTest {
    @Test
    void missingTokenIsRejected() {
        assertFalse(Auth.hasToken(Map.of()));
    }

    @Test
    void blankTokenIsRejected() {
        assertFalse(Auth.hasToken(Map.of("X-Token", "   ")));
    }

    @Test
    void presentTokenIsAccepted() {
        assertTrue(Auth.hasToken(Map.of("X-Token", "abc")));
    }
}
```

Đây là sự phối hợp quan trọng: **phân tích tĩnh gợi ra nhánh nguy hiểm → con người xác nhận yêu cầu → chỉnh sửa mã → kiểm thử chứng minh hành vi mong muốn → phân tích lại để xem cảnh báo đã hết**. Chỉ tắt cảnh báo mà không thêm kiểm thử sẽ bỏ lỡ cơ hội ngăn lỗi quay lại.

## 4. Ví dụ bảo mật: phân tích tĩnh theo dấu dữ liệu qua nhiều bước

Một lỗi khác xảy ra khi dữ liệu không đáng tin cậy được ghép vào câu SQL:

```java
// email bắt nguồn từ tham số HTTP do người dùng nhập.
String sql = "SELECT id FROM users WHERE email = '" + email + "'";
try (Statement statement = connection.createStatement();
     ResultSet rows = statement.executeQuery(sql)) {
    // Đọc kết quả...
}
```

Mã có thể **biên dịch**, các bài kiểm thử với email thông thường có thể **đạt**, và cả reviewer cũng có thể lướt qua phép nối chuỗi. Một bộ phân tích bảo mật có khả năng theo dấu *taint* sẽ tìm quan hệ:

| Thành phần | Trong ví dụ | Ý nghĩa đối với bộ phân tích |
| --- | --- | --- |
| **Nguồn** (*source*) | Tham số HTTP `email` | Dữ liệu do bên ngoài kiểm soát, chưa được tin cậy. |
| **Đường truyền** (*propagation*) | Biến `email` được nối vào `sql` | Tính “không tin cậy” tiếp tục truyền sang chuỗi truy vấn. |
| **Điểm đích** (*sink*) | `statement.executeQuery(sql)` | Truy vấn được thực thi; cấu trúc SQL có thể chịu ảnh hưởng của dữ liệu đầu vào. |
| **Biện pháp ngăn chặn** (*mitigation*) | Tham số hóa truy vấn | Tách cấu trúc SQL khỏi giá trị người dùng cung cấp. |

Sửa bằng `PreparedStatement` với placeholder:

```java
String sql = "SELECT id FROM users WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);
    try (ResultSet rows = statement.executeQuery()) {
        // Đọc kết quả...
    }
}
```

Chỉ chuyển chuỗi SQL đã ghép sẵn sang `prepareStatement(sql)` **không** xử lý vấn đề; giá trị đầu vào phải được truyền riêng qua `setString` hoặc phương thức gán tham số tương ứng. Tương tự, việc một công cụ bảo mật có phát hiện luồng dữ liệu này hay không còn phụ thuộc vào mô hình thư viện, phạm vi phân tích và việc nó có thấy được nguồn HTTP lẫn điểm thực thi SQL hay không.

Kiểm thử sau sửa nên kiểm tra hành vi truy vấn với dữ liệu đặc biệt và quyền truy cập dữ liệu theo yêu cầu nghiệp vụ. Phân tích tĩnh đưa ra manh mối về đường đi nguy hiểm; kiểm thử tích hợp xác nhận chức năng với driver và cơ sở dữ liệu thực hoặc môi trường thử tương đương.

## 5. Phân tích tĩnh giúp code review tập trung vào điều gì?

Khi quy tắc máy có thể kiểm tra nhất quán việc dereference `null`, dùng API dễ lỗi, tài nguyên không đóng hoặc mẫu dữ liệu nhạy cảm, reviewer đỡ phải dựa vào trí nhớ để phát hiện từng trường hợp lặp lại. Thời gian review có thể dành cho những câu hỏi máy khó trả lời:

- Thay đổi có đáp ứng đúng hợp đồng API, quyền hạn của người dùng và logic nghiệp vụ không?
- Cách xử lý lỗi, dữ liệu rỗng và trạng thái cạnh tranh có phù hợp hành vi hệ thống không?
- Ranh giới tin cậy giữa thành phần web, service, database có rõ ràng không?
- Cảnh báo mới có chỉ ra một lỗi thật, hay đang bị giới hạn bởi mô hình phân tích?

Một cảnh báo có thể đi kèm **quy tắc**, **vị trí**, **mức nghiêm trọng**, **độ tin cậy**, **đường đi dữ liệu** và **khuyến nghị sửa**. Tên/định nghĩa các trường thay đổi theo công cụ; đặc biệt, mức nghiêm trọng không phải xác suất lỗi chắc chắn xảy ra.

Hãy xử lý cảnh báo theo trình tự:

1. **Đọc quy tắc và vị trí cụ thể.** Hiểu điều kiện mà công cụ coi là nguy hiểm, không chỉ nhìn nhãn `High` hay `Critical`.
2. **Tái dựng đường đi.** Với cảnh báo luồng dữ liệu, tìm nguồn, từng phép biến đổi, điều kiện rẽ nhánh, và điểm đích. Với cảnh báo NPE, kiểm tra cách giá trị có thể trở thành `null`.
3. **Đối chiếu hợp đồng và môi trường chạy.** Có kiểm tra đầu vào trước đó không? Có annotation, invariant, sanitizer, quyền truy cập hoặc nhánh bất khả thi mà công cụ không biết không?
4. **Phân loại có căn cứ.** Lỗi xác nhận được thì sửa; chưa đủ dữ kiện thì bổ sung test hoặc quan sát; nếu *false positive* thì ghi rõ lý do và bằng chứng.
5. **Sửa tại nguyên nhân và kiểm chứng.** Bổ sung test hồi quy khi thích hợp, chạy lại công cụ, và xem tác động đến chức năng khác.

**False positive** là khi công cụ cảnh báo nhưng đường đi hoặc trạng thái gây lỗi thực ra không khả thi trong điều kiện hợp lệ. Ví dụ, một bộ phân tích không biết `validateAndNormalize()` luôn từ chối giá trị không hợp lệ, nên vẫn đánh dấu dữ liệu đi vào `executeQuery` là nguy hiểm. Đừng suy đoán đây là false positive chỉ vì “hệ thống vẫn chạy bình thường”: hãy chỉ ra invariant hoặc kiểm thử chứng minh điều đó, đồng thời xem biện pháp kiểm soát có thực sự an toàn không.

**False negative** là lỗi tồn tại nhưng bộ phân tích không phát hiện. Có thể vì quy tắc chưa bao phủ mẫu lỗi, thư viện chưa được mô hình hóa, có reflection, hoặc công cụ giới hạn độ sâu phân tích. **Cảnh báo bị bỏ qua** cũng khác với false negative: công cụ đã chỉ ra rủi ro nhưng quy trình không xử lý. Vì vậy, không dùng số lượng cảnh báo bằng 0 như chứng chỉ bảo mật.

Khi buộc phải suppress một cảnh báo đã xác minh là sai, chỉ suppress ở phạm vi nhỏ nhất (một dòng, phương thức hoặc định danh cảnh báo), ghi lý do cụ thể và định kỳ xem lại. Suppress toàn cục một loại lỗi chỉ để CI xanh có thể che mất phát hiện thật trong tương lai.

## 6. Đặt phân tích tĩnh ở đâu trong vòng đời Java?

Một nhóm có thể đưa các lớp kiểm tra vào chuỗi phản hồi từ nhanh đến chậm:

| Thời điểm | Hoạt động | Mục tiêu phản hồi |
| --- | --- | --- |
| **Khi gõ mã trong IDE** | Kiểm tra kiểu của IDE và quy tắc nguồn có thể chạy tức thời | Chỉ ra lỗi tại chỗ, giúp sửa trước khi commit. |
| **Trước commit / trong pull request** | Biên dịch, unit test, công cụ phân tích nguồn hoặc bytecode trên phần thay đổi | Phát hiện sớm vấn đề mới, cung cấp vị trí và hướng sửa cho người viết. |
| **Build/CI** | Chạy kiểm thử tự động và các analyzer được cấu hình trong Maven/Gradle | Kết quả nhất quán giữa máy cá nhân và CI; có ngưỡng chất lượng rõ ràng. |
| **Review và merge** | Người review xem diff cùng báo cáo phân tích và kết quả test | Đánh giá tính đúng đắn, ảnh hưởng hệ thống và việc xử lý cảnh báo. |
| **Theo chu kỳ** | Nâng cấp bộ quy tắc, xem lại baseline và cảnh báo cũ | Tránh nợ cảnh báo tích tụ hoặc bỏ qua quy tắc mới. |

Trong hệ sinh thái Java, một số ví dụ có vai trò khác nhau:

- **Checkstyle:** chủ yếu hỗ trợ quy tắc phong cách và cấu trúc mã nguồn; không nên xem kết quả style là bằng chứng bảo mật.
- **PMD / SonarJava:** cung cấp nhiều quy tắc chất lượng và phát hiện mẫu lỗi trên mã nguồn; khả năng phân tích luồng dữ liệu tùy quy tắc, phiên bản và cách cấu hình.
- **SpotBugs:** phân tích bytecode Java để tìm các bug pattern; cần biên dịch lớp trước khi phân tích.
- **FindSecBugs:** mở rộng quy tắc bảo mật cho SpotBugs; muốn dùng phải thêm plugin tương ứng và kiểm tra khả năng hỗ trợ framework.

Ví dụ với dự án Maven: cấu hình plugin phân tích vào `pom.xml` và gắn goal phù hợp vào vòng đời build. Khi đó CI có thể gọi:

```bash
mvn -B clean verify
```

Lệnh này **không tự động bật mọi công cụ phân tích tĩnh**: chỉ những plugin và goal đã được khai báo/ràng buộc trong `pom.xml` mới được chạy theo lifecycle. Với công cụ đọc bytecode như SpotBugs, bảo đảm bước `compile` đã hoàn tất trước bước phân tích. Dự án Gradle áp dụng nguyên tắc tương tự khi cấu hình task và quan hệ phụ thuộc; IDE nên dùng cùng bộ quy tắc cốt lõi với CI để giảm chênh lệch kết quả.

Một chính sách CI thực dụng có thể gồm:

1. **Chặn lỗi mới có mức rủi ro đã thống nhất**, đặc biệt lỗi chắc chắn gây crash hoặc vấn đề bảo mật nghiêm trọng đã xác nhận.
2. **Tách cảnh báo mới khỏi nợ cũ** bằng baseline có chủ sở hữu và kế hoạch giảm dần; không biến baseline thành danh sách bỏ qua vĩnh viễn.
3. **Giữ kết quả dễ truy vết** bằng đường dẫn file, dòng, rule ID và đường đi phát hiện; reviewer cần xem được vì sao CI thất bại.
4. **Có quy trình ngoại lệ được ghi nhận:** cảnh báo đã kiểm chứng là false positive có thể suppress có lý do và phạm vi hẹp.
5. **Đo hiệu quả thật:** chất lượng sửa lỗi, số lỗi tái diễn, độ hữu ích của rule và thời gian phản hồi; không chạy theo số lượng cảnh báo thấp bằng mọi giá.

Nếu dùng nhiều analyzer, các quy tắc có thể báo trùng. Nhóm nên chuẩn hóa mức ưu tiên và loại bỏ trùng lặp khi tổng hợp, tránh khiến một lỗi được tính thành nhiều vấn đề khác nhau.

## 7. Tình huống luyện tập: dùng đúng lớp kiểm tra

Hãy ghép từng tình huống với lớp phát hiện hoặc xác minh **phù hợp nhất**, sau đó xem phần giải thích:

| Tình huống | Lớp nên ưu tiên | Vì sao? |
| --- | --- | --- |
| Gán `String` vào biến `int`. | **Trình biên dịch** | Đây là lỗi kiểu dữ liệu được ngôn ngữ quy định; `javac` phải từ chối. |
| Phương thức dereference biến có thể `null` trong một nhánh ít gặp. | **Phân tích tĩnh**, rồi **kiểm thử hồi quy** | Phân tích luồng chỉ ra nhánh nguy hiểm; test với đầu vào phù hợp xác nhận hành vi sau sửa. |
| Hệ thống tính phí giao hàng sai so với chính sách mới. | **Code review với yêu cầu nghiệp vụ** và **kiểm thử** | Máy chỉ biết kết quả “đúng” nếu yêu cầu đã được mã hóa thành rule/test; reviewer đối chiếu chính sách. |
| Dữ liệu HTTP đi vào câu SQL bằng nối chuỗi. | **Phân tích tĩnh bảo mật**, rồi **kiểm thử tích hợp** | Phân tích taint truy nguồn và sink; kiểm thử xác nhận logic truy vấn sau khi tham số hóa. |
| Tính năng chỉ hỏng khi hai request cập nhật dữ liệu cùng lúc. | **Kiểm thử đồng thời/tích hợp**, kết hợp review và quy tắc liên quan | Lịch xen kẽ thực tế có thể cần được tái hiện; phân tích tĩnh có thể hỗ trợ nhưng không mặc nhiên thấy mọi race condition. |

### Câu hỏi tự kiểm tra

1. Vì sao “`mvn test` thành công” không chứng minh mã không có lỗ hổng SQL injection?
2. Khi một cảnh báo dereference xuất hiện, cần kiểm tra điều kiện rẽ nhánh nào trước khi suppress?
3. Vì sao quy tắc phân tích bytecode không thể chạy trên lớp Java chưa biên dịch?

**Gợi ý trả lời:** (1) Bộ test chỉ chạy những đường đi và dữ liệu đã thiết kế; có thể thiếu đầu vào tấn công. (2) Xác định biến có thật sự `null` ở điểm dereference không, đồng thời kiểm tra invariant và các guard ở trước đó. (3) Công cụ bytecode cần file `.class` làm đầu vào, nên bước biên dịch là điều kiện tiên quyết.

## Ghi nhớ khi áp dụng

Phân tích tĩnh phát hiện **nguy cơ tiềm ẩn từ cấu trúc và luồng chương trình**; biên dịch xác nhận tính hợp lệ của ngôn ngữ; kiểm thử xác nhận **hành vi với các ca thực thi**; review dùng **ngữ cảnh con người** để quyết định thiết kế và yêu cầu đúng. Quy trình hiệu quả nối bốn kết quả này thành một vòng: **phát hiện → hiểu đường đi → sửa nguyên nhân → thêm bằng chứng kiểm thử → đánh giá trong review → kiểm tra lại ở CI**. Chính sự kết hợp đó giúp giảm lỗi và rủi ro bảo mật tốt hơn việc chỉ dựa vào một công cụ.
