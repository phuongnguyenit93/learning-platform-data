# Phân biệt bảo đảm của một luật với bảo đảm cho toàn hệ thống

Một công cụ phân tích tĩnh Java có thể thông báo **“Không tìm thấy lỗi chia cho 0”**, **“Không có cảnh báo nullability”** hoặc **“Quality gate: PASSED”**. Những thông báo đó rất có ích, nhưng **không đồng nghĩa “ứng dụng không có lỗi” hoặc “hệ thống an toàn”**. Mỗi luật phân tích chỉ đánh giá một **loại thuộc tính**, trên **một phạm vi mã** và dưới **những giả định nhất định** về chương trình, thư viện, dữ liệu đầu vào và môi trường thực thi.

Ví dụ, nếu một luật chứng minh rằng tham chiếu tại `name.length()` khác `null` trên mọi đường điều khiển được mô hình hóa, nó mới chứng minh một khía cạnh: **không có `NullPointerException` do receiver `name` bằng `null` tại điểm gọi đó**. Nó không chứng minh lời gọi sẽ luôn thành công về mặt nghiệp vụ, không có ngoại lệ khác, không rò rỉ dữ liệu, không có race condition, hoặc cả ứng dụng không thể gặp NPE ở những vị trí khác.

Bài học thuộc chương **Bảo đảm và giới hạn** của module phân tích tĩnh mã nguồn và bytecode Java. Trọng tâm là tư duy về **phạm vi của bằng chứng** (*scope of assurance*): phân biệt chứng minh một thuộc tính ở một luật, chất lượng của một lượt quét, và mục tiêu an toàn/đúng đắn của hệ thống đang triển khai.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả **bảo đảm ở cấp luật**, **phạm vi của lượt phân tích** và **bảo đảm ở cấp hệ thống** bằng các phát biểu có điều kiện, không nói quá.
2. Phân biệt **soundness**, **completeness**, **precision**, **false positive**, **false negative** và **coverage** đối với một thuộc tính đã xác định.
3. Đọc một kết quả `PASS` hoặc `0 issues` và tìm đúng tập luật, phiên bản mã, các giả định và phần chưa được phân tích.
4. Giải thích bằng ví dụ Java vì sao chứng minh không null, không SQL injection, hay không leak tài nguyên **không suy ra** mọi yêu cầu an toàn khác.
5. Hiểu những điều kiện cần khi tổng hợp nhiều kết quả cấp luật thành một **lập luận bảo đảm** ở mức dự án hoặc hệ thống.
6. Đưa kết quả static analysis vào IDE, build và CI với chính sách quality gate đúng phạm vi.

## 2. Ba tầng kết luận không được đánh đồng

Một kết luận cần cho biết **đối tượng**, **thuộc tính** và **điều kiện áp dụng**. Hãy phân biệt ba tầng:

| Tầng | Phát biểu có thể có | Điều **không** được suy ra chỉ từ phát biểu ấy |
| --- | --- | --- |
| **Luật / điểm mã** | “Theo mô hình và dữ liệu đã phân tích, receiver tại lời gọi `L` chắc chắn không null.” | “Mọi thao tác trong phương thức đều an toàn.” |
| **Lượt quét / bản build** | “Bản commit `C` vượt qua các luật `R` với cấu hình `K` trên phạm vi `M`.” | “Mọi lỗi, mọi điểm mã và mọi đường chạy đều đã được kiểm tra.” |
| **Hệ thống khi vận hành** | “Dưới các điều kiện triển khai và vận hành đã xác minh, hệ thống đáp ứng mục tiêu `G`.” | Không thể đạt kết luận này chỉ bằng `PASS` của một scanner. |

**Bảo đảm cấp luật** (*rule-level guarantee*) trả lời một câu hỏi hẹp như “có đường chia cho 0 tại biểu thức này không?”. **Bảo đảm cấp hệ thống** (*system-level assurance*) đòi hỏi bao quát các mục tiêu cần bảo vệ, kiến trúc, cấu hình, tương tác dịch vụ, dữ liệu thực, quyền truy cập, môi trường và quy trình vận hành.

Một sơ đồ suy luận:

```mermaid
flowchart TD
    A["Luật R: thuộc tính P ở phạm vi S"] --> B["Kết quả phân tích + giả định A"]
    B --> C["Kết luận có điều kiện về P"]
    C --> D["Tổng hợp nhiều thuộc tính, nhiều thành phần"]
    E["Kiểm thử, review, đặc tả, vận hành và cấu hình"] --> D
    F["Các yêu cầu hệ thống và threat model"] --> D
    D --> G["Lập luận bảo đảm hệ thống có giới hạn rõ"]
```

Không có mũi tên trực tiếp hợp lệ từ “một luật không báo cảnh báo” tới “hệ thống an toàn” nếu chưa có những bước chứng minh và giả định bổ sung.

## 3. Một bảo đảm phải gắn với thuộc tính và phạm vi cụ thể

### 3.1. Thuộc tính cần kiểm tra (*property*)

Một luật không kiểm tra “đúng đắn” nói chung. Nó nhắm đến một loại thuộc tính:

- **Safety property:** không bao giờ tới một trạng thái xấu đã xác định, ví dụ chia `int` cho 0 hoặc dereference một receiver null.
- **Protocol/resource property:** một tài nguyên đã mở được đóng đúng theo giao thức đã định, kể cả các đường ngoại lệ thuộc phạm vi.
- **Security property:** dữ liệu không tin cậy không tới một sink nhạy cảm theo một đường nguy hiểm đã mô hình hóa.
- **Style/maintainability property:** có tuân một quy ước hoặc heuristic về cấu trúc mã hay không.

Một *rule* cảnh báo `if` quá sâu không có nghĩa đã chứng minh chương trình sai hay không an toàn. Ngược lại, một luật phát hiện đường dẫn SQL injection có thể phát hiện rủi ro nghiêm trọng mà mã vẫn biên dịch và chạy bình thường.

### 3.2. Phạm vi tính chất

Ví dụ:

```java
static int safeLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Nếu công cụ mô hình hóa đúng điều kiện `input == null` và câu lệnh `return`, nó có thể chứng minh receiver của `input.length()` khác null trên **mọi đường tới điểm gọi này**.

Nhưng câu:

> “Hàm này đã được chứng minh an toàn.”

là **quá rộng**. Một mô tả chính xác hơn:

> “Với ngữ nghĩa Java tuần tự được mô hình hóa, điểm gọi `input.length()` không gây `NullPointerException` vì `input` bằng null.”

Ngay cả ở đây, không được suy ra toàn hệ thống không có NPE. Các phương thức khác vẫn có thể dereference null; môi trường có thể gây lỗi khác; yêu cầu nghiệp vụ có thể không cho phép null nhưng hàm âm thầm trả 0.

### 3.3. Cần ghi rõ loại kết luận

| Kết quả | Cách diễn đạt phù hợp |
| --- | --- |
| **Đã chứng minh thuộc tính `P` trong mô hình sound và đầy đủ phạm vi** | “`P` đúng với các đường thuộc phạm vi phân tích và giả định đã nêu.” |
| **Scanner không phát hiện mẫu `P`** | “Không phát hiện vi phạm `P` trong phạm vi/cấu hình quét.” |
| **Solver trả `SAT` cho đường lỗi** | “Có nhân chứng trong mô hình; cần xác minh với tiền điều kiện/môi trường thật.” |
| **Solver trả `UNSAT` cho một đường lỗi** | “Đường được mã hóa là bất khả thi trong mô hình; chưa kết luận mọi đường khác.” |
| **Solver trả `UNKNOWN`, timeout hoặc bị cắt đường** | “Chưa đủ bằng chứng cho đường/thuộc tính đang xét.” |
| **Luật dựa trên heuristic/pattern** | “Luật không nhận diện được mẫu rủi ro này”, không phải chứng minh tuyệt đối. |

## 4. Một mô hình logic giúp tránh suy luận quá mức

Giả sử `T(S, E)` là tập vết thực thi của chương trình `S` dưới môi trường/giả định `E`. Một mục tiêu an toàn `P` có thể viết:

\[
\forall \tau \in T(S,E),\quad P(\tau).
\]

Đây là phát biểu **về tất cả vết thực thi trong phạm vi và mô hình đã nêu**, không phải mọi hoàn cảnh trong thế giới thực.

Một luật `R` thường chỉ xem xét một phần của mục tiêu hoặc một tập vị trí:

\[
\forall \tau \in T(S,E),\quad P_R(\tau, L_R),
\]

trong đó `L_R` là những điểm mã/loại thao tác luật `R` bao phủ. Nếu `P_R` chỉ nói “không chia cho 0 ở những phép chia số nguyên được luật phân tích”, thì nó **không kéo theo** mục tiêu tổng quát `P_{\text{system}}` là “mọi yêu cầu bảo mật và chức năng đều được đáp ứng”.

### 4.1. Vì sao không thể tự suy ra toàn hệ thống từ từng luật

Giả sử các luật `R_1, R_2, \ldots, R_n` kiểm tra các thuộc tính `P_1, P_2, \ldots, P_n`. Nếu tất cả đều được chứng minh đúng, ta mới có:

\[
\bigwedge_{i=1}^{n}P_i.
\]

Muốn kết luận mục tiêu hệ thống `G`, phải còn chứng minh:

\[
\left(\bigwedge_{i=1}^{n}P_i\right)\land A
\implies G,
\]

với `A` bao gồm những giả định hợp lệ về môi trường, tích hợp, phiên bản, triển khai và các yêu cầu khác. Đây là **nghĩa vụ chứng minh bổ sung**. Nếu `G` bao gồm phân quyền mà không có `P_i` nào nói về phân quyền, phép kéo theo này không đúng.

**Điểm then chốt:** Một bộ nhiều luật không bao giờ tự trở thành đặc tả đầy đủ của hệ thống chỉ vì có nhiều dòng kiểm tra.

### 4.2. Bảo đảm phụ thuộc phiên bản và điều kiện

Ngay cả kết quả đúng cũng gắn với:

```text
Code revision + dependencies + build flags + analyzer version
+ rule set/config + program model + input assumptions
+ runtime/environment assumptions
```

Đổi dependency, cấu hình framework, compiler option, native code, dữ liệu triển khai hoặc luồng gọi thực tế có thể làm **bằng chứng cũ không còn áp dụng nguyên vẹn**.

## 5. Soundness, completeness và precision: ba khái niệm khác nhau

Một nguồn hiểu lầm lớn là cho rằng “không báo lỗi” luôn là bằng chứng. Trước hết cần biết **công cụ có cam kết tìm được mọi vi phạm thuộc lớp đang xét hay không**.

### 5.1. Soundness đối với một bài toán

Trong cách trình bày bảo đảm bằng phân tích trừu tượng (*sound over-approximation*), nếu công cụ mô tả **tất cả hành vi thật thuộc mô hình**, việc chứng minh “không có trạng thái lỗi trong xấp xỉ” đủ để suy ra **không có trạng thái lỗi thật trong phạm vi**.

Ngược lại, một công cụ thực dụng có thể dùng heuristics, cắt đường, skip library hoặc bỏ qua ngoại lệ; lúc đó **không cảnh báo** không tạo ra bảo đảm kiểu trên nếu không có lời cam kết về tính đầy đủ bảo thủ tương ứng.

Từ `soundness` được dùng theo các quy ước khác nhau ở một số tài liệu về bug detectors và abstract interpretation. Khi đọc tài liệu công cụ, hãy tìm lời mô tả **điều kiện chính xác của lời bảo đảm**, thay vì chỉ dựa vào nhãn “sound”.

### 5.2. Completeness và false positive

Một phân tích bảo thủ có thể **báo dư** vì nó giữ những đường giả. Ví dụ, sau khi hợp nhánh, miền khoảng có thể cho phép một cặp giá trị không bao giờ xuất hiện đồng thời.

Trong khuôn khổ câu hỏi “có lỗi ở điểm này không?”:

| Tình huống | Ý nghĩa |
| --- | --- |
| **True positive** | Cảnh báo có một đường lỗi thực theo hợp đồng và mô hình đã xác minh. |
| **False positive** | Cảnh báo nhưng không có đường lỗi thực thuộc phạm vi đó. |
| **False negative** | Có lỗi thật nhưng luật không cảnh báo. |
| **True negative** | Không có lỗi thật và công cụ không cảnh báo. |

Đừng đồng nhất **độ ít false positive** với **độ bao phủ lỗi**. Một rule không bao giờ cảnh báo sẽ có không ít false positive, nhưng cũng chẳng giúp phát hiện lỗi.

### 5.3. Một luật có thể chỉ là heuristic

Ví dụ luật kiểu “tên phương thức chứa `encrypt` mà không dùng API `Cipher`” có thể gợi ý review về mật mã, nhưng không có cơ sở để kết luận mọi phương thức `encrypt` không gọi `Cipher` đều không an toàn hoặc mọi phương thức dùng `Cipher` đều an toàn. Đó là **phép kiểm tra dấu hiệu**, không phải chứng minh yêu cầu bảo mật tổng thể.

## 6. Ví dụ Java thứ nhất: bảo đảm NPE chỉ áp dụng tại đúng điểm mã

Xét:

```java
static int countChars(String text, boolean reset) {
    if (text == null) {
        return 0;
    }
    if (reset) {
        text = null;
    }
    return text.length();
}
```

Đặt tham số đầu vào ký hiệu là `T` và `R`. Để tới lời gọi `length()`, điều kiện kiểm tra đầu tiên phải sai: `T != null`. Nhưng sau đó có nhánh:

```text
Path 1:
    T != null AND R == false
    text != null at length()        -> không NPE do receiver null

Path 2:
    T != null AND R == true
    text = null at length()         -> NPE
```

Một luật chỉ kiểm tra “đã có `if (text == null)` phía trước” có thể bỏ sót lỗi: nó không theo dõi phép gán lại. Một luật nhạy luồng và nhánh có thể đưa ra nhân chứng:

```java
countChars("hi", true); // Ném NullPointerException.
```

**Điều công cụ đã tìm:** tồn tại một đường điều khiển có thể tới `text.length()` với receiver null. Nó không chứng minh mọi lời gọi `countChars` đều lỗi, và cũng không chứng minh các lời gọi khác của chương trình an toàn.

### 6.1. Phiên bản sửa và giới hạn của kết luận

```java
static int countCharsSafely(String text, boolean reset) {
    if (reset || text == null) {
        return 0;
    }
    return text.length();
}
```

Với cách đánh giá ngắn mạch của `||`, mọi đường đến `text.length()` đều có `reset == false` và `text != null`. Vì vậy có thể chứng minh **không dereference null tại điểm ấy**.

Nhưng nếu hợp đồng nghiệp vụ yêu cầu `reset == true` phải **ghi lịch sử thay đổi**, code vẫn có thể sai nghiệp vụ dù an toàn về null. Nếu ứng dụng gọi `countCharsSafely` mà không kiểm tra quyền người dùng, điều đó cũng nằm ngoài phạm vi luật NPE.

### 6.2. Một annotation không tự tạo bảo đảm toàn cục

```java
static int size(@NonNull String value) {
    return value.length();
}
```

`@NonNull` là một **hợp đồng được một hệ thống annotation cụ thể diễn giải**, không phải phép kiểm tra runtime mặc định của Java. Muốn dùng nó làm bằng chứng, cần biết annotation được analyzer nhận diện không, có được kiểm tra tại caller không, thư viện có tuân thủ không và điều gì xảy ra khi caller vi phạm hợp đồng.

Nếu một engine **giả định** `value != null` chỉ vì annotation mà không xác minh caller, kết luận “callee không báo NPE” không chứng minh rằng caller thực tế sẽ không truyền null.

## 7. Ví dụ Java thứ hai: không SQL injection không đồng nghĩa có phân quyền

Một ví dụ quen thuộc cho sự khác biệt cấp luật và cấp hệ thống là truy vấn SQL sử dụng `PreparedStatement`. Với **tham số giá trị** trong SQL, placeholder giúp tách dữ liệu người dùng khỏi cú pháp câu lệnh.

### 7.1. Một truy vấn có thể an toàn trước injection nhưng sai quyền truy cập

Giả sử một API lấy hóa đơn theo `invoiceId` từ request:

```java
static Invoice loadInvoice(Connection connection, long invoiceId)
        throws SQLException {
    String sql = "SELECT id, owner_id, total FROM invoices WHERE id = ?";

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setLong(1, invoiceId);
        try (ResultSet rows = ps.executeQuery()) {
            if (!rows.next()) {
                return null;
            }
            return new Invoice(
                    rows.getLong("id"),
                    rows.getLong("owner_id"),
                    rows.getBigDecimal("total"));
        }
    }
}
```

Với câu SQL cố định này, `invoiceId` được truyền qua **bind parameter**, không phải nối trực tiếp thành cú pháp SQL. Một luật SQL injection nhắm vào việc ghép dữ liệu không tin cậy vào câu lệnh có thể **không cảnh báo**, và kết quả đó phù hợp với cơ chế bảo vệ ở vị trí giá trị này.

Tuy nhiên, nếu một người dùng có quyền đăng nhập truyền `invoiceId` của **người dùng khác**, phương thức trên không kiểm tra quan hệ sở hữu hoặc tenant. Nếu tầng gọi không thực hiện phân quyền, hệ thống có thể gặp **Broken Object Level Authorization (BOLA/IDOR)** dù không có SQL injection.

**Hai thuộc tính khác nhau:**

```text
Thuộc tính 1: invoiceId không thay đổi cú pháp SQL
Thuộc tính 2: caller chỉ đọc hóa đơn mà danh tính được phép truy cập

Thuộc tính 1 đúng KHÔNG suy ra thuộc tính 2 đúng.
```

### 7.2. Cách thiết kế có thêm ràng buộc quyền sở hữu

Giả sử `ownerId` được lấy từ ngữ cảnh xác thực đáng tin, không lấy từ một query parameter mà client tự chọn:

```java
static Invoice loadOwnedInvoice(
        Connection connection, long invoiceId, long ownerId)
        throws SQLException {
    String sql = """
            SELECT id, owner_id, total
            FROM invoices
            WHERE id = ? AND owner_id = ?
            """;

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setLong(1, invoiceId);
        ps.setLong(2, ownerId);
        try (ResultSet rows = ps.executeQuery()) {
            if (!rows.next()) {
                return null;
            }
            return new Invoice(
                    rows.getLong("id"),
                    rows.getLong("owner_id"),
                    rows.getBigDecimal("total"));
        }
    }
}
```

Ở đây có thêm bộ lọc `owner_id = ?`, hỗ trợ quy tắc “chỉ trả hóa đơn thuộc owner đang xác thực”. Nhưng **vẫn không thể gọi toàn hệ thống đã an toàn**: cần xác minh `ownerId` thực sự được lấy từ session/token tin cậy, cách phân quyền khi người dùng có vai trò đặc biệt, đường truy cập khác, cache, logging và lỗi cấu hình tenant.

> Ví dụ sử dụng cú pháp text block `"""` của Java 15+. Nếu dùng Java cũ hơn, viết SQL bằng một chuỗi literal thông thường. Ví dụ giả định đã có lớp `Invoice` phù hợp và các import JDBC cần thiết; trọng tâm là hợp đồng bảo mật, không phải mô tả một ứng dụng hoàn chỉnh.

### 7.3. Bảng các thuộc tính độc lập

| Thuộc tính | Có thể được kiểm tra bằng | Không được suy ra chỉ từ SQL bind |
| --- | --- | --- |
| Không ghép tham số vào cú pháp SQL ở truy vấn này | Rule taint + phân tích `PreparedStatement` | — |
| Quyền đọc hóa đơn | Kiểm tra authorization, test truy cập chéo owner/tenant | **Không** |
| Không lộ dữ liệu qua log | Rule log/secret flow, kiểm thử cấu hình | **Không** |
| Giới hạn tốc độ request | Kiểm thử gateway/rate limiting | **Không** |
| Đúng dữ liệu sau khi cập nhật đồng thời | Transaction/isolation design và kiểm thử | **Không** |
| Toàn bộ hệ thống không có SQL injection | Phân tích mọi đường tạo SQL, kể cả các API khác | **Không**, một truy vấn đúng chưa đủ |

## 8. Ví dụ thứ ba: bảo đảm về tài nguyên cũng có ranh giới

Java có `try-with-resources` để tự gọi `close()` khi rời khỏi khối theo ngữ nghĩa ngôn ngữ. Đây là phương tiện mạnh để giảm rò rỉ tài nguyên, nhưng kết luận cần chính xác.

```java
static String readFirstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

Trong phạm vi chuẩn của `try-with-resources`, nếu `reader` được khởi tạo thành công, cơ chế ngôn ngữ sẽ **cố gọi `close()` khi rời khối**, kể cả khi việc đọc hoặc biểu thức `return` ném ngoại lệ. Cần phân biệt:

1. **Đã gọi/cố gọi `close()`** — thuộc tính của cơ chế cleanup.
2. **`close()` hoàn thành thành công** — không luôn đúng; bản thân `close()` có thể ném ngoại lệ.
3. **Không có mọi dạng rò rỉ tài nguyên trong hệ thống** — không thể suy ra vì còn những tài nguyên, phương thức và thao tác khác.

Một luật báo `reader` không được đóng trong mẫu mã khác có thể hữu ích, nhưng **không có cảnh báo leak** không chứng minh toàn ứng dụng không rò rỉ kết nối, socket, transaction hoặc tài nguyên từ native code.

## 9. Phạm vi phân tích thực tế: mã nào và đường nào đã được xem?

Trước khi diễn giải `0 violations`, cần hỏi:

| Chiều phạm vi | Câu hỏi phải kiểm tra | Ví dụ về phần có thể chưa được xem |
| --- | --- | --- |
| **Tập mã** | Mô-đun, source set, file sinh mã, test source, dependency nào được đưa vào? | Mô-đun không có trong pipeline |
| **Ngôn ngữ/kiểu** | Java source, bytecode JVM hay cả Kotlin/Scala đã được hỗ trợ? | Native/JNI hoặc code runtime khác |
| **Call graph** | Có đủ đích gọi ảo, callback, reflection, dynamic class loading không? | Đích gọi do framework tạo |
| **Luồng điều khiển** | Có xét ngoại lệ, `finally`, short-circuit, nhánh đặc biệt? | Đường resource leak khi `IOException` |
| **Heap/alias** | Có theo dõi ghi trường qua alias hoặc đối tượng escape? | Lời gọi helper sửa object |
| **Concurrency** | Có mô hình interleaving, dữ liệu shared và Java Memory Model? | Data race giữa các thread |
| **Môi trường** | Có mô hình config, dependency, database, network, permissions? | Secret/cấu hình runtime sai |
| **Giới hạn thuật toán** | Có timeout, cắt đường, widening hoặc summary chưa hoàn chỉnh? | Lỗi nằm ngoài độ sâu khám phá |

**Trường hợp không phân tích không phải kết quả an toàn.** Nếu một scanner không phân giải được lời gọi dynamic dispatch do thiếu classpath, nó phải áp mô hình dự phòng phù hợp hoặc nêu giới hạn; người đọc kết quả cần biết điều đó.

### 9.1. Một bộ phân tích sound trong mô hình vẫn có giới hạn ngoài mô hình

Ví dụ, một phân tích dữ liệu có thể sound với **mô hình tuần tự của mã Java đã nạp**, nhưng không phát biểu gì về thread khác thay đổi bộ nhớ chia sẻ nếu concurrency bị loại khỏi ngữ nghĩa đang phân tích. Câu “sound” phải đọc cùng **phạm vi mô hình**, không phải như lời cam kết về mọi sự kiện vận hành.

### 9.2. Sự khác biệt giữa source và bytecode

Phân tích source có thể nhìn thấy annotation và cấu trúc mã trước biên dịch; phân tích bytecode có thể thấy các đường điều khiển đã được compiler tạo và những class được đóng gói. Cả hai cần thông tin kiểu, thư viện và mô hình lời gọi phù hợp. Một scanner dựa trên bytecode nhưng không bao gồm một số artifact được nạp runtime có thể bỏ sót hành vi thực.

**Không nên suy ra “đã quét 100% dòng nguồn” = “đã kiểm tra mọi hành vi runtime”.** Dòng mã, phương thức, đường đi và thuộc tính là các đơn vị coverage rất khác nhau.

## 10. Từ kết quả của nhiều luật tới lập luận bảo đảm hệ thống

Một dự án có thể vượt qua hàng nghìn luật nhưng vẫn có lỗi nghiêm trọng. Vấn đề không nhất thiết là scanner kém: có thể **tập luật không bao trùm mục tiêu hệ thống**.

Giả sử một dịch vụ Java cần thỏa các mục tiêu:

| ID mục tiêu | Mục tiêu hệ thống | Loại bằng chứng có thể dùng |
| --- | --- | --- |
| `G1` | Không dereference null ở những điểm nhạy cảm | Phân tích nullability, test nhánh đặc biệt |
| `G2` | Không SQL injection trong các đường truy vấn | Taint analysis, API review, test injection |
| `G3` | Người dùng chỉ đọc dữ liệu được phép | Thiết kế ủy quyền, test chéo tenant, review policy |
| `G4` | Tài nguyên không bị bỏ quên trên đường ngoại lệ | Resource analysis, try-with-resources, kiểm thử lỗi |
| `G5` | Không lộ bí mật qua log hoặc response | Secret-flow review, test, config audit |
| `G6` | Service sẵn sàng trong mục tiêu tải | Load test, timeout/retry strategy, monitoring |

Một bộ rule nullability và SQL injection **không bao phủ** `G3`, `G5`, `G6` chỉ vì cả hai đã `PASS`. Cần có **traceability** từ yêu cầu hệ thống đến bằng chứng thực tế.

### 10.1. Khi nào có thể hợp thành một bảo đảm mạnh hơn?

Trong kiểm chứng thành phần (*compositional verification*) hoặc lập luận *assume–guarantee*, từng thành phần có thể có hợp đồng:

```text
Component A:
    ASSUME: input đáp ứng tiền điều kiện PA
    GUARANTEE: output đáp ứng QA

Component B:
    ASSUME: input đáp ứng tiền điều kiện PB
    GUARANTEE: output đáp ứng QB
```

Để kết hợp cần chứng minh rằng **đầu ra của A và môi trường đáp ứng tiền điều kiện của B**, các tác dụng phụ không phá vỡ giả định và các thành phần thực tế đúng phiên bản đã phân tích.

Ví dụ:

```java
static String normalize(String input) {
    return input == null ? "" : input.trim();
}

static int reportLength(String raw) {
    String normalized = normalize(raw);
    return normalized.length();
}
```

Nếu summary của `normalize` bảo đảm `return != null` và `reportLength` thực sự dùng kết quả này mà không thay đổi nó, ta có thể chứng minh **không NPE do receiver null ở `normalized.length()`**.

Đây là kết hợp **hai chứng cứ cùng hướng tới một thuộc tính hẹp**, không phải bảo đảm về toàn bộ chương trình. Nếu hệ thống có nhiều phương thức khác, kết luận không tự mở rộng sang chúng.

### 10.2. Cần điều kiện bảo vệ mọi điểm nối

Để một lập luận hợp thành có giá trị:

1. **Tiền điều kiện** của từng thành phần được thỏa ở các điểm gọi thực.
2. **Hậu điều kiện** và side effects của nó được mô hình hóa đúng.
3. **Call graph** và các triển khai có thể được gọi đủ theo phạm vi.
4. **Các môi trường** được đưa vào lập luận, kể cả trạng thái chia sẻ và ngoại lệ.
5. **Các mục tiêu quan trọng** đã có bằng chứng tương ứng; không bỏ lại mục tiêu chỉ vì chưa có rule.
6. **Bản build/triển khai** phù hợp với những gì bằng chứng đã kiểm tra.

Không có bước nào ở trên được thay thế chỉ bằng việc tăng số lượng quy tắc.

## 11. Tín hiệu từ công cụ: “pass”, “no issue”, “suppressed” và “unknown”

Các công cụ Java có thể dùng cùng màu xanh hoặc chữ `PASS` cho những ý nghĩa rất khác:

| Trạng thái báo cáo | Cách hiểu đúng | Cần hỏi thêm |
| --- | --- | --- |
| `PASS` ở quality gate | Các điều kiện trong chính sách gate được thỏa | Gate đang kiểm tra luật/metric nào? |
| `0 issues` | Không có issue được ghi nhận theo rule set và cấu hình đó | Luật bị tắt? Phạm vi quét nào? |
| `Suppressed / accepted` | Cảnh báo được ẩn/chấp nhận theo quy trình | Đã xác minh false positive hay chấp nhận rủi ro? |
| `Not analyzed / skipped` | Phần mã hoặc đường không được kiểm tra | Vì sao bị skip? Có cần quét lại không? |
| `Timeout / unknown` | Công cụ không kết luận được | Có cơ chế fallback bảo thủ hoặc báo chưa chắc chắn? |
| `Proven safe for P` | Một checker có cơ sở chứng minh `P` theo mô hình | Bằng chứng, phạm vi, giả định và phiên bản là gì? |

Một **quality gate** là cơ chế **thi hành chính sách chất lượng**. Chẳng hạn “không còn issue mức blocker mới trong các file thay đổi” là chính sách hợp lý để kiểm soát pull request, nhưng nó **không phải** định lý rằng toàn bộ hệ thống không có lỗ hổng.

### 11.1. “No findings” có ít nhất ba cách giải thích

Không có cảnh báo có thể vì:

1. Đối tượng được phân tích **thật sự không vi phạm thuộc tính** và công cụ có đủ năng lực xác nhận điều đó.
2. Luật **không đủ nhạy/chính xác** hoặc có giới hạn mô hình nên bỏ sót vi phạm.
3. Phần mã/đường đi/loại lỗi **không nằm trong phạm vi**, bị bỏ qua, bị suppress hoặc bị timeout.

Để phân biệt, cần báo cáo coverage, cấu hình và bằng chứng; chỉ con số `0` không đủ.

## 12. False positive và false negative không có nghĩa giống nhau ở mọi luật

### 12.1. Ví dụ false positive từ gộp đường đi

```java
static int safeIfEnabled(boolean enabled) {
    String text = null;
    if (enabled) {
        text = "ready";
    }
    if (enabled) {
        return text.length();
    }
    return 0;
}
```

Đoạn mã này không NPE tại `length()` do `text` null vì `enabled` không đổi giữa hai điều kiện. Một analyzer hợp trạng thái quá sớm có thể giữ `text=MAYBE_NULL` ở nhánh thứ hai và báo dư. **False positive trong một luật không có nghĩa mọi cảnh báo của scanner đều vô ích.**

### 12.2. Ví dụ false negative do thiếu mô hình effect

```java
static int callUnknown(Box box, Plugin plugin) {
    Objects.requireNonNull(box);
    plugin.clear(box);          // Có thể đặt box.label = null.
    return box.label.length();
}
```

Nếu engine giả định `plugin.clear(box)` **không có tác dụng phụ**, nó có thể nghĩ `box.label` vẫn khác null và bỏ qua một đường NPE thật. Muốn suy luận, phải xét cả **trạng thái ban đầu của `label`**, các phép gán trong plugin, alias và đường ngoại lệ. Thiếu hợp đồng/bytecode của plugin phải được xử lý thận trọng.

Điều này giải thích vì sao giảm false positive bằng cách **tự ý bỏ qua tác dụng phụ** có thể khiến kết quả trông sạch hơn nhưng không đáng tin hơn.

### 12.3. Phân loại cảnh báo có căn cứ

| Phán đoán | Bằng chứng tối thiểu hữu ích |
| --- | --- |
| **Lỗi thật** | Đường đi/đầu vào có thể xảy ra và điều kiện lỗi cụ thể; test tái hiện nếu khả thi |
| **False positive** | Bất biến hoặc hợp đồng chứng minh đường bị báo không thể xảy ra |
| **Chấp nhận rủi ro** | Lỗi/rủi ro có thể có nhưng được chấp nhận theo thẩm quyền và thời hạn rõ |
| **Chưa xác minh** | Thiếu mô hình, thiếu dữ liệu hoặc chưa thể chứng minh |

**Không nên gọi cảnh báo là false positive chỉ vì không tái hiện được ngay**. Một lỗi phụ thuộc race, dữ liệu hiếm, quyền truy cập hoặc trình tự request có thể khó tái hiện mà vẫn thật.

## 13. Đọc báo cáo trên IDE, build, CI mà không nói quá

### 13.1. Trong IDE

IDE thường ưu tiên phản hồi nhanh: luật cục bộ, một phần call graph, các summary thư viện hoặc phân tích tăng dần. Một cảnh báo biến mất khi sửa mã là tín hiệu tốt **đối với thuộc tính đang được kiểm tra**, không phải chứng nhận hệ thống sẵn sàng phát hành.

Người review nên kiểm tra xem dòng bị báo có đủ thông tin về **nhánh, phép gán, receiver, dữ liệu đầu vào** và **đường gọi** hay không.

### 13.2. Trong build

Một bước như `mvn verify` hoặc `gradlew check` **không tự bật tất cả các phân tích tĩnh**. Chỉ những plugin/task được cấu hình mới chạy, với phiên bản và classpath tương ứng. Nếu một module bị exclude, các luật sẽ không chứng minh thuộc tính cho module đó.

Tốt hơn nên ghi:

```text
Build revision: <commit-id>
Analyzer + version: <tool/version>
Rule set: <rule-pack/version>
Analyzed targets: <modules/classes/source sets>
Result: PASS according to gate <gate-id>
Skipped / timeouts: <count/details>
```

Thay vì:

```text
Static analysis: PASS -> application is secure
```

### 13.3. Trong CI

Quality gate thường kiểm soát **rủi ro thay đổi**: ví dụ chặn cảnh báo blocker mới, theo dõi mức nợ kỹ thuật hoặc bắt buộc review khi có cảnh báo security. Đây là một **quy tắc quy trình**, không phải chứng minh về an ninh tuyệt đối.

Một gate trên “mã thay đổi” không phản ánh đầy đủ **vấn đề tồn đọng ở mã cũ**, cấu hình runtime hoặc dependency lộ ra sau deploy. Ngược lại, lỗi mới cũng có thể sinh ra khi tương tác với mã cũ dù các file cũ không bị chỉnh sửa.

### 13.4. Chỉ số coverage phải ghi đúng đơn vị

| Chỉ số | Đo điều gì | Không chứng minh |
| --- | --- | --- |
| % dòng được quét | Lượng text/bytecode được công cụ đọc hoặc phân tích | Mọi đường/thuộc tính đều được chứng minh |
| % rule bật | Tỉ lệ rule được cấu hình | Mức bao phủ các mục tiêu hệ thống |
| Số issue | Issue đã ghi nhận | Số lỗi thật tuyệt đối |
| Unit-test line coverage | Dòng chạy trong test | Tính đúng logic hay an toàn bảo mật |
| Branch coverage | Nhánh điều khiển được đi qua trong test | Mọi tổ hợp dữ liệu/path đã được kiểm tra |
| Số đường symbolic đã khám phá | Số đường trong phạm vi engine/solver | Những đường chưa khám phá là an toàn |

**Đơn vị đo khác nhau không thể cộng hoặc thay thế cho nhau.** Một hệ thống có 100% branch coverage vẫn có thể sai quyền truy cập, và một analyzer quét 100% phương thức vẫn có thể bỏ sót tính chất mà nó không kiểm tra.

## 14. Các khoảng trống thường nằm ngoài một luật phân tích Java

Một hệ thống đang chạy chịu tác động của nhiều lớp mà một rule mã nguồn thường không bao quát:

- **Xác thực và phân quyền:** ai được phép gọi thao tác nào với đối tượng nào; BOLA/IDOR và tenant isolation.
- **Cấu hình triển khai:** quyền của tài khoản dịch vụ, firewall, secret, TLS, biến môi trường, feature flag.
- **Dependency và supply chain:** phiên bản thư viện, image/container, artifact, SBOM và thông báo lỗ hổng.
- **Tương tác nhiều dịch vụ:** retry, timeout, transaction phân tán, message queue, trạng thái không nhất quán.
- **Dữ liệu thực và migration:** ràng buộc schema, chất lượng dữ liệu, hồi phục lỗi, quyền truy cập database.
- **Đồng thời và trạng thái chia sẻ:** data race, deadlock, atomicity, Java Memory Model.
- **Tài nguyên và hiệu năng:** exhaustion, load spike, leak theo thời gian, độ trễ dưới tải.
- **Thay đổi môi trường:** runtime JDK, cấu hình logging, proxy, chứng chỉ, native code và plugin.
- **Yêu cầu nghiệp vụ:** tính đúng của quy tắc tính phí, duyệt đơn, hoàn tiền, phân tách nhiệm vụ.

Một hệ thống có thể **không có lỗi null trong phần mã đã phân tích** mà vẫn để lộ hóa đơn qua IDOR, hoặc cấu hình log ghi lộ khóa. Không có mâu thuẫn: đây là **những thuộc tính khác nhau**.

## 15. Xây một lập luận bảo đảm có thể kiểm toán

Thay câu “scanner xanh nên hệ thống tốt”, hãy xây bằng chứng theo cấu trúc:

```text
CLAIM        : Thuộc tính cần bảo đảm là gì?
SCOPE        : Thành phần, version, đường đi, dữ liệu nào?
ASSUMPTIONS  : Mô hình, caller contract, môi trường nào?
EVIDENCE     : Kết quả analyzer, test, review, cấu hình, trace...
GAPS         : Đường chưa phân tích, rule chưa có, timeout...
DECISION     : Có đủ để chấp nhận rủi ro mục tiêu không?
```

### 15.1. Ví dụ một kết luận có điều kiện đúng phạm vi

```text
Claim:
    Ở các lời gọi PreparedStatement thuộc luồng loadOwnedInvoice,
    invoiceId và ownerId không được nội suy thành cú pháp SQL.

Scope:
    Bản build được kiểm tra, những lời gọi JDBC đã phân tích.

Assumptions:
    Chuỗi SQL cố định; các giá trị đi qua bind parameter;
    mô hình API JDBC phù hợp.

Evidence:
    Code review + dataflow rule + test tương ứng.

Not established:
    OwnerId lấy từ nguồn tin cậy?
    Mọi endpoint khác đều có phân quyền?
    Không lộ thông tin qua log?
    Toàn bộ hệ thống không có lỗ hổng?
```

Một kết luận như vậy **mạnh hơn về mặt thực hành** so với “ứng dụng an toàn” vì nó nói chính xác điều đã được kiểm tra và phần còn thiếu.

### 15.2. Ma trận mục tiêu và bằng chứng

| Mục tiêu | Luật static analysis | Bằng chứng khác | Trạng thái kết luận |
| --- | --- | --- | --- |
| Không NPE tại `normalized.length()` | Nullability/dataflow | Test đầu vào null, review caller | Có thể chứng minh với điều kiện nêu rõ |
| Không SQL injection tại một prepared query | Taint/JDBC rule | Review bind parameters | Có bằng chứng cho truy vấn ấy |
| Chỉ đọc dữ liệu cùng tenant | Có thể cần rule chuyên biệt | Authorization test, policy review | Chưa được chứng minh bởi hai luật trên |
| Không lộ secret trong log runtime | Secret-flow rule nếu có | Cấu hình logging, test | Cần kiểm tra bổ sung |
| Tính sẵn sàng đáp ứng SLA | Không phải mục tiêu của nullability rule | Load test, monitoring, incident review | Chưa được chứng minh bởi static analysis |

Đây là **cách tổ chức bằng chứng**, không phải tuyên bố các kết quả kiểm tra thực tế đã được chạy.

### 15.3. Cách xử lý khoảng trống

Nếu một mục tiêu hệ thống chưa có luật phù hợp:

1. Viết rõ **mục tiêu và hành vi phải ngăn chặn**.
2. Tìm bằng chứng khác: test quyền, kiểm thử tích hợp, fuzzing, review bảo mật, cấu hình, monitor.
3. Nếu phát triển thêm rule, xác định **nguồn dữ liệu, sink, mô hình thư viện và điều kiện không vi phạm**.
4. Ghi **giả định**, kết quả chưa chắc chắn và chủ sở hữu rủi ro.
5. Gắn bằng chứng với bản build và cập nhật khi dependency/config/luồng gọi thay đổi.

Đừng giảm tiêu chuẩn bằng cách biến một rule không liên quan thành đại diện cho mục tiêu đó.

## 16. Bài tập tình huống có lời giải

### Bài 1. Phân biệt cấp luật và cấp hệ thống

Một báo cáo ghi: “Không phát hiện lỗi chia cho 0 ở các lệnh `idiv`/`ldiv` trong những class đã phân tích.”

**Câu hỏi:** Có thể suy ra hệ thống không bao giờ ném ngoại lệ và mọi phép tính đều đúng không?

**Lời giải:** Không. Kết luận chỉ liên quan **mẫu số bằng 0 của các phép chia số nguyên cụ thể** trong phạm vi class và mô hình đã dùng. Vẫn có thể có NPE, I/O failure, lỗi nghiệp vụ, kết quả số học sai, hoặc đường chưa phân tích. Cần biết checker có bảo đảm bao phủ đường không trước khi dùng kết quả âm tính như chứng minh.

### Bài 2. Quyền truy cập và SQL injection

Một endpoint lấy `invoiceId` người dùng gửi, dùng `PreparedStatement` để truy vấn `WHERE id = ?`, không có kiểm tra owner trong endpoint hay tầng gọi.

**Câu hỏi:** Kết quả “No SQL injection findings” có chứng minh endpoint an toàn không?

**Lời giải:** Không. Bind parameter giảm nguy cơ injection khi giá trị được truyền vào SQL, nhưng không ngăn người dùng đoán ID hóa đơn của người khác. Cần kiểm tra authorization dựa trên danh tính/tenant từ ngữ cảnh đáng tin và kiểm thử truy cập chéo người dùng.

### Bài 3. Báo cáo `PASS` sau timeout

Một scanner chỉ phân tích 70% những phương thức dự kiến vì giới hạn thời gian, nhưng quality gate dựa vào số issue nghiêm trọng đã ghi nhận trả `PASS`.

**Câu hỏi:** Nên viết kết luận thế nào?

**Lời giải:** “Gate theo chính sách đã PASS trên kết quả phân tích hiện có, nhưng 30% phương thức dự kiến chưa được phân tích do timeout; không thể coi đó là chứng minh an toàn.” Phải báo rõ phạm vi chưa hoàn tất và quyết định có cần chạy quét bổ sung.

### Bài 4. Một lời chứng minh nullability

```java
static int length(String text) {
    if (text == null) return 0;
    return text.length();
}
```

**Câu hỏi:** Thuộc tính cụ thể có thể chứng minh là gì?

**Lời giải:** Không có dereference receiver null tại `text.length()` trong mô hình Java tuần tự của đoạn mã. Không suy ra toàn bộ hệ thống không có NPE hay `length` luôn thỏa mọi kỳ vọng nghiệp vụ.

### Bài 5. Nhiều luật cùng `PASS`

Ứng dụng vượt các luật NPE, SQL injection, và resource leak. Mục tiêu hệ thống là “chỉ nhân viên có quyền mới được xuất dữ liệu khách hàng”.

**Câu hỏi:** Ba luật đã đủ chứng minh mục tiêu chưa?

**Lời giải:** Chưa. Mục tiêu là **authorization**, cần đặc tả quyền, cơ chế kiểm tra, test các vai trò và trường hợp truy cập trái phép. Các luật đã PASS xử lý những vấn đề khác, không tự suy ra chính sách phân quyền.

### Bài 6. Phân tích sound nhưng báo dư

Một analyzer dùng miền khoảng suy ra `x ∈ [0,1]`, `y ∈ [1,2]` ở điểm hợp nhánh, báo rằng `y <= x` có thể đúng. Thực tế chỉ có hai trạng thái `(0,1)` và `(1,2)`.

**Câu hỏi:** Đây là vấn đề gì? Có nên bỏ cảnh báo mà không kiểm tra thêm?

**Lời giải:** Miền khoảng cho phép trạng thái giả `(1,1)` nên có thể là **false positive do mất tương quan**. Có thể chứng minh `y=x+1` bằng cách xét nhánh hoặc miền quan hệ, rồi xác nhận cảnh báo dư. Không nên bỏ cảnh báo chỉ vì “chắc ít khi xảy ra”.

### Bài 7. Annotation và hợp đồng caller

Một thư viện dùng `@NonNull` trên tham số, nhưng caller có thể truyền null và không có runtime check.

**Câu hỏi:** Việc analyzer giả định tham số không null trong callee có bảo đảm caller không gây NPE không?

**Lời giải:** Không. Kết luận của callee có điều kiện rằng caller tuân hợp đồng. Cần chứng minh tại các call site hoặc có cơ chế runtime bảo vệ. Annotation một mình không bắt JVM chặn đầu vào null.

### Bài 8. Tài nguyên trong `try-with-resources`

```java
try (InputStream in = open()) {
    use(in);
}
```

**Câu hỏi:** Nếu `open()` tạo tài nguyên và trả về bình thường, có thể kết luận “`close()` đã được cố gọi khi rời khối” không? Có thể kết luận “mọi tài nguyên hệ thống đều đóng thành công” không?

**Lời giải:** Theo ngữ nghĩa Java của `try-with-resources`, lời gọi `close()` sẽ được thực hiện khi rời khối đối với tài nguyên đã khởi tạo thành công, kể cả khi có ngoại lệ trong thân. Nhưng `close()` có thể ném ngoại lệ và các tài nguyên khác ở nơi khác chưa được kiểm tra. Không suy ra mọi tài nguyên hệ thống đóng thành công.

### Bài 9. Chất lượng gate và quy trình phát hành

CI chặn lỗi mới ở mức blocker, nhưng cho phép issue cũ và mọi cảnh báo medium đi qua. Một người viết: “Build xanh nghĩa là đã sạch lỗi bảo mật.”

**Câu hỏi:** Viết lại kết luận cho chính xác.

**Lời giải:** “Bản build hiện tại đã đáp ứng quality gate: không phát sinh cảnh báo blocker mới theo rule set đang bật và phạm vi đã quét. Các issue cũ, mức severity khác và những nguy cơ ngoài rule set cần được theo dõi riêng.” Không được diễn giải màu xanh thành chứng nhận an toàn tổng thể.

## 17. Checklist khi đưa kết quả phân tích vào quyết định

Trước khi chấp nhận một phát biểu kiểu “đã an toàn”, hãy kiểm tra:

1. **Claim:** đang nói về lỗi/thuộc tính nào, tại vị trí/phương thức/thành phần nào?
2. **Rule:** luật có **chứng minh** thuộc tính hay chỉ **phát hiện một số mẫu** nghi ngờ?
3. **Model:** giả định về số nguyên, ngoại lệ, heap, alias, lời gọi thư viện, concurrency có đúng không?
4. **Coverage:** code, method, path, language, dependency nào đã và chưa được xem?
5. **Result:** `PASS`, `0 issues`, `UNSAT`, `UNKNOWN`, suppress hoặc timeout có ý nghĩa riêng gì?
6. **Composition:** tiền điều kiện/hậu điều kiện của caller–callee và cấu hình triển khai có khớp nhau không?
7. **System goal:** tập thuộc tính đã được kiểm tra có đủ bao phủ yêu cầu nghiệp vụ/bảo mật không?
8. **Evidence:** có mã nguồn/bytecode phiên bản cụ thể, cấu hình quét, log, test và review đối chiếu không?
9. **Residual risk:** còn khoảng trống nào, ai chịu trách nhiệm xác minh và chấp nhận?

Một câu kết luận tốt thường có dạng:

> “Đối với bản build `B` và phạm vi `S`, các luật `R` đã chạy theo cấu hình `K`, chưa phát hiện vi phạm `P`; các giới hạn `L` được ghi rõ. Đây là bằng chứng hỗ trợ mục tiêu `G`, **không phải bảo đảm tổng thể** nếu còn những thuộc tính, đường đi hoặc môi trường chưa được xác minh.”

## 18. Tổng kết

1. **Bảo đảm của một luật** chỉ nói về một thuộc tính và phạm vi cụ thể, dưới các giả định ngữ nghĩa và thuật toán đã nêu.
2. **Bảo đảm của toàn hệ thống** yêu cầu lập luận bao quát nhiều thành phần, đường tích hợp, môi trường, chính sách và mục tiêu nghiệp vụ/bảo mật.
3. `No findings`, `PASS` và `0 issues` **không tự chứng minh** không có lỗi: phải hiểu rule set, coverage, soundness, suppression và timeout.
4. Một kết luận chứng minh bằng phân tích tĩnh có thể rất mạnh **cho đúng câu hỏi mà nó trả lời**, nhưng không được mở rộng sang câu hỏi khác mà không có bước chứng minh bổ sung.
5. **SQL injection** và **authorization**, **nullability** và **đúng nghiệp vụ**, **cố gọi close** và **đóng thành công** là những cặp thuộc tính không đồng nghĩa.
6. Muốn tổng hợp nhiều luật, cần **hợp đồng caller–callee, điều kiện môi trường và phép suy luận từ tập thuộc tính đến mục tiêu hệ thống**.
7. Bằng chứng đáng tin luôn đi kèm **claim, scope, assumptions, evidence, gaps và residual risk**, cũng như phiên bản build/cấu hình cụ thể.

**Kết luận:** Phân tích tĩnh Java không có nhiệm vụ biến một dấu kiểm màu xanh thành lời hứa “mọi thứ đều an toàn”. Giá trị của nó là cung cấp **bằng chứng có giới hạn nhưng rõ ràng** về những thuộc tính quan trọng của mã nguồn và bytecode. Khi phân biệt được bảo đảm **của từng luật** với lập luận bảo đảm **của toàn hệ thống**, người phát triển có thể đọc cảnh báo đúng nghĩa, xác minh false positive thận trọng và dùng IDE, build, CI để ra quyết định chất lượng có căn cứ.
