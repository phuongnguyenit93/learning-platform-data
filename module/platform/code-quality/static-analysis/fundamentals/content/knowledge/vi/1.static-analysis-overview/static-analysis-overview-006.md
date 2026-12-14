# Cảnh báo, vi phạm quy ước và lỗi thực tế khác nhau ra sao?

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **cảnh báo của công cụ phân tích tĩnh**, **vi phạm quy ước lập trình** và **lỗi thực tế**; giải thích vì sao ba khái niệm này có thể giao nhau nhưng không đồng nghĩa.
- Đọc một cảnh báo Java dựa trên quy tắc, vị trí, đường đi thực thi, dữ liệu đầu vào, mức độ ảnh hưởng và độ tin cậy.
- Nhận diện **true positive**, **false positive**, **false negative** và sự khác nhau giữa *nguy cơ có thể xảy ra* với *lỗi đã được xác nhận*.
- Đưa ra cách xử lý phù hợp trong IDE, quá trình build và CI mà không coi mọi cảnh báo là lỗi sản phẩm.

Đây là kiến thức nền của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**: tìm hiểu cách phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến phát hiện lỗi và nguy cơ bảo mật. Phân biệt đúng các loại kết quả là bước đầu để đánh giá công cụ và thiết lập quy tắc kiểm tra có ích.

## 1. Ba khái niệm nằm ở ba tầng khác nhau

**Cảnh báo (*warning*, *finding*, đôi khi gọi là *issue*)** là **kết quả công cụ báo ra** khi một quy tắc hoặc thuật toán nhận thấy dấu hiệu đáng chú ý trong mã. Cảnh báo là một nhận định cần xem xét; bản thân nó chưa chứng minh ứng dụng sẽ chạy sai.

**Vi phạm quy ước (*coding convention violation*)** là **tính chất của mã khi so với một chuẩn đã được chọn**, chẳng hạn cách đặt tên, định dạng, cấu trúc, cách ghi biểu thức hoặc nguyên tắc tổ chức mã. Một vi phạm quy ước có thể xác định rất chắc chắn mà vẫn không gây lỗi chức năng.

**Lỗi thực tế (*actual defect/bug*)** là **sai sót trong cách triển khai khiến hệ thống không đáp ứng hành vi hoặc thuộc tính đã yêu cầu trong một điều kiện có thể xảy ra**. Hệ quả có thể là kết quả sai, ngoại lệ không mong muốn, mất dữ liệu, rò rỉ tài nguyên hay lỗ hổng bảo mật. Lỗi có thể đang tiềm ẩn trong mã dù chưa được quan sát ở môi trường chạy.

| Khía cạnh | Cảnh báo | Vi phạm quy ước | Lỗi thực tế |
|---|---|---|---|
| Bản chất | Thông điệp do công cụ tạo ra | Sự không phù hợp với quy ước được áp dụng | Sự không phù hợp với yêu cầu/hành vi đúng |
| Căn cứ | Quy tắc, mô hình phân tích, giả định của công cụ | Style guide, chuẩn nhóm, chính sách chất lượng | Hợp đồng hàm, yêu cầu nghiệp vụ, thuộc tính an toàn |
| Có cần chạy chương trình để nhận diện? | Không | Thường không | Không nhất thiết; có thể chứng minh bằng phân tích hoặc tái hiện bằng kiểm thử |
| Có nhất thiết gây sai hành vi? | Không | Không | Có, khi điều kiện kích hoạt lỗi xuất hiện |
| Ví dụ | “Có thể truy cập biến bằng `null`” | Dùng `if (ready == true)` thay cho `if (ready)` theo quy ước nhóm | Giải tham chiếu `null` tại một nhánh chạy được |

Điểm quan trọng: **cảnh báo là tín hiệu; vi phạm quy ước hoặc lỗi là điều cần xác định về mã**. Một cảnh báo có thể chỉ ra đúng vi phạm quy ước, đúng lỗi thật, một nguy cơ cần điều tra, hoặc báo sai. Ngược lại, mã có thể chứa lỗi mà công cụ không phát hiện.

### Quy tắc phân tích không phải lúc nào cũng là quy ước viết mã

Các công cụ thường gọi mọi kiểm tra là *rule*, nhưng mục đích của rule rất khác nhau:

- **Style/convention:** đặt tên, khoảng trắng, biểu thức rườm rà, thứ tự thành phần.
- **Maintainability/code smell:** độ phức tạp cao, lặp mã, hàm quá dài; báo hiệu chi phí bảo trì, chưa nhất thiết là lỗi.
- **Correctness/bug pattern:** khả năng `NullPointerException`, vượt giới hạn mảng, bỏ qua kết quả quan trọng, lỗi quản lý tài nguyên.
- **Security:** dữ liệu không tin cậy đi vào câu SQL, lệnh hệ điều hành hoặc điểm xử lý nhạy cảm; cần đánh giá luồng dữ liệu và điều kiện khai thác.

Một quy tắc bảo mật có thể đồng thời là chính sách lập trình của tổ chức, nhưng không nên vì thế mà gọi mọi vi phạm chính sách là lỗ hổng đã được khai thác.

## 2. Ví dụ Java: cùng được báo, bản chất khác nhau

### Trường hợp A — Vi phạm quy ước nhưng hành vi vẫn đúng

```java
boolean ready = true;

if (ready == true) {
    System.out.println("Bắt đầu");
}
```

Giả sử nhóm yêu cầu dùng `if (ready)` cho biến `boolean` nguyên thủy. Công cụ có thể cảnh báo biểu thức `== true` không cần thiết. **Vi phạm quy ước là có thật**, nhưng với `boolean` này, hai cách viết cho cùng kết quả. Sửa mã cải thiện tính nhất quán; không nên báo cáo đây là một sự cố chạy sai.

Lưu ý ngữ cảnh: nếu `ready` là `Boolean` có thể bằng `null` thì việc tự động tháo hộp khi so sánh có thể phát sinh `NullPointerException`. Khi đó phải phân tích cả điều kiện đầu vào, không chỉ áp dụng phép sửa máy móc.

### Trường hợp B — Cảnh báo phản ánh một lỗi có thể chứng minh

```java
static int lengthOrZero(String text) {
    if (text == null) {
        return text.length(); // text chắc chắn null ở nhánh này
    }
    return text.length();
}
```

Nếu gọi `lengthOrZero(null)`, nhánh `text == null` chạy rồi gọi `text.length()`, dẫn đến `NullPointerException`. Nhánh này **khả thi**, nên đây là lỗi thực tế theo ý định thể hiện trong tên hàm. Cảnh báo truy cập `null` ở dòng đó là **true positive**.

Một cách sửa phù hợp với hợp đồng “trả 0 nếu không có chuỗi”:

```java
static int lengthOrZero(String text) {
    return text == null ? 0 : text.length();
}
```

Trong hàm khác, `null` có thể là đầu vào bị cấm. Khi đó cách sửa đúng có thể là `Objects.requireNonNull(text)` với hợp đồng rõ ràng, thay vì âm thầm trả 0. **Xác nhận kỳ vọng của API trước khi sửa**, không chỉ tìm cách làm mất cảnh báo.

### Trường hợp C — Cảnh báo về nguy cơ bảo mật cần kiểm tra luồng dữ liệu

```java
void printUserIds(Connection connection, String email) throws SQLException {
    String sql = "SELECT id FROM users WHERE email = '" + email + "'";
    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

Nếu `email` đến từ đầu vào người dùng, dữ liệu đó đang được **nối trực tiếp vào cú pháp SQL**. Công cụ phân tích luồng dữ liệu có thể cảnh báo nguy cơ *SQL injection*. Đường truyền dữ liệu vào câu truy vấn là có thật; khả năng khai thác và mức độ tác động còn phụ thuộc nguồn đầu vào, các ràng buộc và môi trường.

Cách khắc phục chuẩn là tham số hóa truy vấn:

```java
void printUserIds(Connection connection, String email) throws SQLException {
    String sql = "SELECT id FROM users WHERE email = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, email);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Đây là vấn đề **an toàn**, không đơn thuần là “không đúng style”. Tuy nhiên, khi ghi nhận phát hiện cần tách điều chắc chắn đã quan sát được (nối chuỗi SQL) khỏi điều chưa được chứng minh (đã có kẻ tấn công khai thác).

### Trường hợp D — Công cụ cảnh báo nhưng thực tế đường đi đã an toàn

```java
static String normalized(String input) {
    String checked = Objects.requireNonNull(input, "input is required");
    return checked.strip();
}
```

Giả sử một công cụ chưa hiểu ý nghĩa của `Objects.requireNonNull` và báo “`checked` có thể bằng `null`” tại `checked.strip()`. Theo ngữ nghĩa Java, nếu phương thức `requireNonNull` trả về thì giá trị trả về không thể là `null`. Vì vậy, cảnh báo **tại lời gọi `strip()`** là *false positive*. Đầu vào `null` vẫn khiến phương thức ném ngoại lệ có chủ đích ở bước kiểm tra; nó không chứng minh cảnh báo trên `strip()` là đúng.

Không phải công cụ nào cũng đưa ra cảnh báo này: nhiều bộ phân tích đã mô hình hóa `requireNonNull`. Ví dụ chỉ minh họa cách thiếu mô hình thư viện có thể làm xuất hiện cảnh báo sai.

## 3. Tại sao phân tích tĩnh chỉ ra được dấu hiệu, nhưng không biết hết thực tế?

Phân tích tĩnh kiểm tra chương trình **mà không cần chạy những luồng thực thi cụ thể**. Với Java, công cụ có thể làm việc trên **mã nguồn**, **bytecode**, hoặc kết hợp thông tin từ cả hai:

1. **Phân tích cú pháp/quy tắc:** phát hiện cấu trúc như `== true`, đặt tên sai hoặc cách sử dụng API đáng ngờ.
2. **Luồng điều khiển (*control-flow graph – CFG*):** xác định các nhánh `if`, vòng lặp, ngoại lệ và đường đi có thể tới câu lệnh.
3. **Luồng dữ liệu (*data flow*):** theo dõi giá trị được gán, biến có thể bằng `null`, dữ liệu không tin cậy đi từ nguồn (*source*) đến điểm nhạy cảm (*sink*).
4. **Diễn giải trừu tượng (*abstract interpretation*):** dùng trạng thái xấp xỉ thay cho mọi giá trị cụ thể; chẳng hạn một biến được mô tả là `NULL`, `NON_NULL` hoặc `MAYBE_NULL`.
5. **So khớp quy tắc/phát sinh cảnh báo:** nếu mô hình cho thấy một đường đi có nguy cơ vi phạm quy tắc thì công cụ báo vị trí và lý do.

Ví dụ, sau điều kiện `if (text == null)`, trạng thái `text` trong nhánh đúng là `NULL`. Do đó một phép gọi `text.length()` tại nhánh này là bằng chứng rất mạnh. Với chuỗi lời gọi xuyên nhiều phương thức, reflection, dữ liệu từ framework hoặc điều kiện nghiệp vụ nằm ngoài phạm vi phân tích, trạng thái có thể chỉ còn `MAYBE_NULL`. Công cụ phải chọn giữa việc báo để tránh bỏ sót và việc im lặng để giảm cảnh báo sai.

**Phân tích từ bytecode** có thể nhận diện các thao tác thực tế sau biên dịch và các thư viện đã biên dịch, nhưng đôi khi thiếu ngữ cảnh tên biến, chú thích nguồn, cấu hình framework hoặc ý định nghiệp vụ. **Phân tích từ mã nguồn** thường cung cấp vị trí và cú pháp rõ hơn, song cũng không tự biết mọi điều kiện chạy thực tế. Không hình thức nào chứng minh toàn bộ chương trình không có lỗi.

## 4. True positive, false positive và false negative

Với **một quy tắc và hợp đồng cần kiểm tra đã xác định**, có thể diễn giải kết quả như sau:

| Thực tế theo hợp đồng/quy tắc | Công cụ báo cảnh báo | Công cụ không báo |
|---|---|---|
| Có vấn đề thuộc phạm vi quy tắc | **True positive (TP)**: phát hiện đúng | **False negative (FN)**: bỏ sót |
| Không có vấn đề thuộc phạm vi quy tắc | **False positive (FP)**: báo sai | **True negative (TN)**: không báo, phù hợp |

Ví dụ:

- **TP:** cảnh báo giải tham chiếu `null` ở nhánh `text == null` trong ví dụ B.
- **FP:** cảnh báo `checked.strip()` có thể truy cập `null` khi `checked` vừa nhận kết quả từ `requireNonNull` trong ví dụ D.
- **FN:** có đường dữ liệu nguy hiểm đi qua reflection, mã sinh động hoặc API mà công cụ chưa mô hình hóa nên không xuất hiện cảnh báo.

Không nên dùng “false positive” chỉ vì **chưa tái hiện được lỗi**. Một lỗi có thể chỉ xảy ra với dữ liệu hiếm, trạng thái đồng thời hoặc cấu hình triển khai khác. Ngược lại, nếu quy tắc là quy ước `== true`, một cảnh báo về vi phạm style vẫn là **TP đối với quy tắc style**, dù không hề có lỗi chức năng. Câu hỏi “đúng hay sai” phải luôn gắn với **quy tắc đang khẳng định điều gì**.

Hai khái niệm hay dùng để đánh giá bộ phân tích:

- **Precision** = `TP / (TP + FP)`: trong các cảnh báo đã báo, tỷ lệ đúng là bao nhiêu.
- **Recall** = `TP / (TP + FN)`: trong các vấn đề thực sự thuộc phạm vi kiểm tra, công cụ bắt được bao nhiêu.

Các tỷ lệ này chỉ tính đáng tin khi có tập đối chiếu được gán nhãn đủ tốt. **Số lượng cảnh báo không phải số lượng bug**; “0 cảnh báo” cũng không đồng nghĩa “0 lỗi” vì vẫn có thể có FN hoặc các loại lỗi nằm ngoài bộ quy tắc.

## 5. Đọc một cảnh báo theo bằng chứng, không theo nhãn

Một công cụ có thể trình bày kết quả minh họa như sau (tên quy tắc và mức độ bên dưới chỉ là ví dụ, không phải định dạng bắt buộc của một công cụ cụ thể):

```text
File:     src/main/java/example/AccountService.java
Line:     42
Rule:     POSSIBLE_NULL_DEREFERENCE
Message:  Value "account" may be null before getId()
Severity: High
```

Khi đọc kết quả này, hãy tự trả lời:

| Câu hỏi | Cách tìm bằng chứng |
|---|---|
| **Công cụ đang khẳng định điều gì?** | Đọc tên rule, nội dung cảnh báo và ví dụ trong mô tả rule. |
| **Đường đi nào kích hoạt?** | Lần theo các nhánh điều kiện, trường hợp ngoại lệ và lời gọi có thể tới dòng 42. |
| **Giá trị đến từ đâu?** | Kiểm tra tham số, nguồn dữ liệu, biến được gán, giá trị trả về hoặc framework khởi tạo. |
| **Hợp đồng hàm cho phép gì?** | Đối chiếu yêu cầu nghiệp vụ, `@Nullable`/`@NonNull`, kiểm tra đầu vào và precondition thực sự được đảm bảo. |
| **Hệ quả nếu điều kiện xảy ra?** | Phân biệt vấn đề hình thức, kết quả sai, ngoại lệ, mất tài nguyên và lỗ hổng bảo mật. |
| **Điều gì đã được xác nhận?** | Phân biệt đường đi đã chứng minh, giả định còn thiếu và trường hợp kiểm thử đã tái hiện. |

**Severity (mức độ nghiêm trọng)** mô tả độ lớn ảnh hưởng hoặc mức ưu tiên do công cụ/đội ngũ gán; **confidence (độ tin cậy)** mô tả mức chắc chắn của phát hiện. Một cảnh báo có tác động tiềm tàng cao vẫn có thể có confidence thấp. Ngược lại, vi phạm định dạng có thể được nhận diện với confidence rất cao nhưng ảnh hưởng đến người dùng thấp.

Nhiều công cụ phân loại kết quả theo nhóm như reliability, security hoặc maintainability; tên nhóm và cách tính mức độ có thể khác nhau theo công cụ hoặc phiên bản. **Không lấy tên loại, điểm severity hay màu biểu tượng làm chứng cứ duy nhất về lỗi thực tế**.

## 6. Quy trình phân loại và xử lý cảnh báo

Áp dụng quy trình ngắn sau cho từng cảnh báo quan trọng:

1. **Xác định điều được kiểm tra.** Đọc rule, mã liên quan và chính sách áp dụng: quy ước, khả năng đúng đắn, bảo mật hay bảo trì.
2. **Khôi phục ngữ cảnh.** Tìm hợp đồng, nguồn dữ liệu, khả năng `null`, tiền điều kiện, luồng điều khiển và luồng dữ liệu; với bytecode cần đối chiếu mã nguồn và thư viện phù hợp.
3. **Kiểm chứng đường đi.** Tìm đường đi khả thi để gây tác động; nếu có thể, viết kiểm thử cho đầu vào biên hoặc tái hiện bằng một tình huống tối thiểu.
4. **Ghi nhận mức chắc chắn.** Phân biệt “vi phạm quy ước được xác nhận”, “lỗi được xác nhận”, “nguy cơ cần xác minh” và “cảnh báo sai có bằng chứng”. Đừng gán nhãn FP chỉ vì chưa biết cách tái hiện.
5. **Chọn hành động.** Sửa hành vi theo hợp đồng, chỉnh style, giảm nguy cơ bằng API an toàn, bổ sung kiểm thử, hoặc đánh dấu ngoại lệ có giải thích và phạm vi hẹp.
6. **Kiểm tra lại.** Chạy phân tích và kiểm thử phù hợp, bảo đảm cảnh báo liên quan được xử lý mà yêu cầu nghiệp vụ vẫn đúng.

| Kết luận sau kiểm tra | Hành động hợp lý | Điều cần tránh |
|---|---|---|
| Vi phạm quy ước rõ ràng, không đổi hành vi | Sửa theo chuẩn nhóm, có thể dùng formatter hoặc quick fix | Thổi phồng thành sự cố production |
| Lỗi thực tế đã xác nhận | Sửa nguyên nhân, thêm kiểm thử hồi quy nếu có giá trị | Chỉ suppress cảnh báo mà không sửa lỗi |
| Nguy cơ có đường đi hợp lý nhưng chưa đủ bằng chứng | Ưu tiên theo tác động và điều kiện khai thác; kiểm tra thêm | Mặc định coi là FP |
| False positive được chứng minh | Ghi lý do và suppress ở vị trí nhỏ nhất, hoặc tinh chỉnh cấu hình/rule | Vô hiệu hóa toàn bộ quy tắc vì một trường hợp |
| Cảnh báo xuất phát từ hợp đồng không rõ | Làm rõ API, tài liệu, annotation hoặc kiểm tra đầu vào rồi đánh giá lại | Đổi hành vi tùy tiện chỉ để đạt “0 cảnh báo” |

Khi ghi chú một cảnh báo đã xử lý, một mẫu ngắn hữu ích là:

```text
Rule và vị trí:
Loại vấn đề:
Đường đi / đầu vào liên quan:
Bằng chứng hoặc giả định còn thiếu:
Hệ quả theo hợp đồng:
Kết luận: confirmed / potential / false positive / convention
Hành động và kiểm chứng:
```

Ghi chép như vậy giúp người review hiểu *vì sao* quyết định được đưa ra và giảm việc điều tra lại cùng cảnh báo ở các lần chạy tiếp theo.

## 7. Liên hệ với IDE, build và CI trong dự án Java

Các công cụ phục vụ mục đích khác nhau. Chẳng hạn **Checkstyle** thiên về kiểm tra quy ước; **PMD** có các quy tắc liên quan style, thiết kế và mẫu mã đáng ngờ; **SpotBugs** phân tích bytecode để tìm mẫu lỗi; các bộ phân tích khác có thể kết hợp độ phức tạp, luồng dữ liệu và bảo mật. Phạm vi, khả năng chứng minh và tỷ lệ báo sai phụ thuộc từng rule, cấu hình và phiên bản; không nên xem các kết quả là tương đương chỉ vì cùng gọi là “warning”.

Trong một quy trình phát triển hợp lý:

- **IDE:** hiển thị cảnh báo gần vị trí sửa mã; nhà phát triển xem ngữ cảnh và dùng quick fix sau khi hiểu tác động.
- **Build:** chạy bộ kiểm tra ổn định, có cấu hình thống nhất; một số vi phạm quy ước có thể được coi là lỗi build nếu nhóm đã thống nhất.
- **CI/pull request:** ưu tiên chặn các vấn đề mới có tác động cao hoặc các quy tắc bắt buộc; dùng tập quy tắc và ngưỡng phù hợp dự án. Với mã cũ, có thể sử dụng baseline và theo dõi vấn đề mới để tăng chất lượng dần.
- **Review:** lưu kết luận và bằng chứng cho các cảnh báo khó, đặc biệt các trường hợp bảo mật và cảnh báo bị suppress.

**Compiler error** (ví dụ không thể xác định symbol) thường chặn biên dịch vì mã không hợp lệ theo ngôn ngữ; **static-analysis warning** có thể xuất hiện ngay cả khi biên dịch và kiểm thử đều thành công. **Runtime exception** chứng tỏ một đường chạy đã gặp lỗi/ngoại lệ, nhưng cần đối chiếu hợp đồng để biết đó là lỗi không mong muốn hay cơ chế kiểm tra đầu vào có chủ đích. Ba loại tín hiệu này cần được xem trong đúng ngữ cảnh.

Mục tiêu của CI là kiểm soát rủi ro và chất lượng thực sự. Một quality gate chỉ đếm tổng cảnh báo có thể khuyến khích xóa hoặc suppress cảnh báo hàng loạt; gate tốt phải xem xét **loại quy tắc, mức độ ảnh hưởng, độ tin cậy, phạm vi mã mới và chính sách ngoại lệ**.

## 8. Bài tập phân loại

Xét các tình huống độc lập và dự đoán loại kết luận phù hợp:

**Tình huống 1.**

```java
boolean active = true;
if (active == true) {
    notifySubscribers();
}
```

Nhóm yêu cầu dùng `if (active)` và công cụ báo vi phạm.

**Tình huống 2.**

```java
static int first(int[] values) {
    return values[values.length];
}
```

Công cụ báo truy cập chỉ số ngoài giới hạn mảng. Giả sử `values` là mảng khác `null` và hàm được gọi.

**Tình huống 3.**

```java
static String upper(String value) {
    String present = Objects.requireNonNull(value);
    return present.toUpperCase(Locale.ROOT);
}
```

Một bộ phân tích không mô hình hóa `requireNonNull` và báo `present` có thể bằng `null` tại `toUpperCase`.

**Tình huống 4.** Một quy tắc phát hiện SQL injection không báo gì trong mã sử dụng lời gọi động qua reflection. Sau đó kiểm thử chứng minh đầu vào chưa tin cậy có thể thay đổi cú pháp truy vấn.

**Đáp án và lập luận:**

| Tình huống | Kết luận | Lý do |
|---|---|---|
| 1 | TP đối với **quy ước**; chưa có lỗi chức năng từ riêng biểu thức đó | `boolean` nguyên thủy cho cùng kết quả với `if (active)`. |
| 2 | TP đối với **lỗi thực tế** | Chỉ số lớn nhất hợp lệ của mảng có độ dài `n` là `n - 1`; truy cập `values[n]` luôn ngoài phạm vi. |
| 3 | FP **đối với cảnh báo tại `toUpperCase`** | Nếu `requireNonNull` trả về, `present` chắc chắn khác `null`. |
| 4 | FN đối với **quy tắc SQL injection** | Lỗ hổng tồn tại theo kiểm thử nhưng bị bộ phân tích bỏ sót. |

## 9. Những điều cần nhớ khi review

- **“Có cảnh báo” không đồng nghĩa “có bug”.** Trước hết phải hiểu rule đang đo điều gì và hợp đồng chương trình cho phép điều gì.
- **“Vi phạm quy ước” không đồng nghĩa “vô hại trong mọi trường hợp”.** Có những quy tắc liên quan cả cách viết lẫn rủi ro; phải xét tác động thực.
- **“Không tái hiện được” không đủ để kết luận FP.** Cần bằng chứng rằng đường đi hoặc điều kiện mà cảnh báo mô tả là không thể xảy ra, hoặc rule đang áp dụng sai.
- **“Không có cảnh báo” không đảm bảo chương trình đúng hoặc an toàn.** Công cụ có giới hạn về rule, đường đi, mô hình thư viện và ngữ cảnh runtime.
- **Sửa theo hợp đồng và bằng chứng.** Một bản sửa tốt giải quyết vấn đề thực, giữ hành vi mong muốn và để lại cơ sở kiểm chứng cho người review.

Khi nắm chắc sự phân biệt này, bạn sẽ đọc kết quả phân tích tĩnh Java với thái độ phù hợp: coi cảnh báo là điểm bắt đầu điều tra, dùng luồng điều khiển và luồng dữ liệu để tìm bằng chứng, rồi quyết định cách sửa, chấp nhận rủi ro hay xử lý false positive một cách có cơ sở.
