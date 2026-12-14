# Không có cảnh báo, không tìm thấy lỗi và chứng minh an toàn khác nhau ra sao

Trong chương **Bảo đảm và giới hạn** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, có một phân biệt cực kỳ quan trọng khi sử dụng công cụ phân tích tĩnh Java: **“không có cảnh báo”**, **“không tìm thấy lỗi”** và **“đã chứng minh an toàn”** không phải ba cách nói tương đương.

Một bản build thành công, một lần chạy SpotBugs/PMD không có finding, hay một kết quả quét bảo mật có số lỗi bằng 0 **không tự chứng minh chương trình không có lỗi**. Trái lại, một bộ kiểm chứng có thể cung cấp kết luận an toàn rất mạnh cho **một tính chất được định nghĩa rõ**, **trong một mô hình** và **dưới những giả định nhất định**. Hiểu chính xác phạm vi kết luận giúp tránh tự tin sai, đồng thời giúp đọc cảnh báo, nhận diện *false positive/false negative* và cấu hình phân tích trên mã nguồn, bytecode, IDE, build, CI một cách có trách nhiệm.

Bài học đặt nền từ CFG, luồng dữ liệu, diễn giải trừu tượng và điểm cố định; sau đó dùng ví dụ Java để phân biệt kết quả quan sát được với chứng cứ về tính an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích riêng ý nghĩa của **không phát cảnh báo**, **không tìm thấy phản ví dụ/lỗi**, **đã chứng minh không có lỗi thuộc một loại xác định**.
2. Phân biệt **phân tích tìm lỗi** (*bug finding*) với **kiểm chứng tính chất** (*property verification*) và hiểu khi nào kết quả có thể là **UNKNOWN**.
3. Diễn giải **soundness**, **completeness**, *over-approximation*, *under-approximation* và nguyên nhân false positive/false negative mà không nhầm các quy ước thuật ngữ.
4. Viết một **mệnh đề an toàn cụ thể** và liệt kê những giả định cần có trước khi công bố “đã chứng minh an toàn”.
5. Đọc đúng một cảnh báo Java được tạo từ trạng thái trừu tượng, phân biệt **đường đi có thể xảy ra** với **phản ví dụ khả thi**.
6. Đánh giá những giới hạn do classpath, thư viện, reflection, native code, concurrency, nguồn/đích taint, timeout và cắt ngưỡng phân tích.
7. Xây quy trình báo cáo kết quả trong IDE/build/CI sao cho “PASS” không bị diễn giải thành “an toàn tuyệt đối”.

## 2. Ba câu nói nghe giống nhau nhưng khác bản chất

Hãy bắt đầu bằng bảng sau.

| Cách diễn đạt | Điều thực sự biết được | Chưa được phép suy ra |
|---|---|---|
| **Không có cảnh báo** (*no warnings*) | Với cấu hình, ruleset, đầu vào và phiên chạy đó, công cụ không phát ra finding hiển thị | Không có lỗi trong chương trình, hoặc tất cả tính chất đã được kiểm chứng |
| **Không tìm thấy lỗi** (*no bug found*) | Phương pháp tìm kiếm/kiểm tra đã áp dụng không tìm được chứng cứ vi phạm trong **phạm vi đã khảo sát** | Không tồn tại một đầu vào/đường chạy vi phạm ở ngoài phạm vi đó |
| **Đã chứng minh an toàn đối với tính chất P** (*property P proven safe*) | Có lập luận/thuật toán kiểm chứng bảo đảm mọi hành vi trong mô hình và dưới giả định đều thỏa **P** | Chương trình an toàn về **mọi** tính chất, trong **mọi** môi trường hoặc trước mọi lỗi mô hình hóa |

Ví dụ minh họa:

- Công cụ phân tích Java không báo `NullPointerException` vì **chưa bật quy tắc nullness**. Đây là **không có cảnh báo**, không phải chứng minh.
- Bộ kiểm thử chạy 10.000 bộ tham số mà không xuất hiện `NullPointerException`. Đây là **không tìm thấy lỗi trong các bộ kiểm thử ấy**, không phải chứng minh cho mọi đầu vào.
- Một bộ phân tích sound xây tập trạng thái **bao phủ mọi đường thực thi trong mô hình** và cho thấy **không đường nào có thể dereference `null` tại dòng đang xét**. Khi các giả định được đáp ứng, đó là **chứng minh một tính chất an toàn cụ thể**.

Sự khác biệt nằm ở **mức độ chứng cứ**, **phạm vi định lượng** và **độ tin cậy của mô hình**.

### 2.1. Sơ đồ quyết định ở mức khái niệm

~~~mermaid
flowchart TD
    A["Kết quả một lượt phân tích"] --> B{"Có kết luận kiểm chứng tường minh?"}
    B -->|Không| C["Không có finding hoặc không thấy bug"]
    C --> D["Chỉ khẳng định điều công cụ đã quan sát"]
    B -->|Có| E{"Tính chất P, phạm vi và giả định rõ ràng?"}
    E -->|Không| F["Chưa đủ cơ sở nói đã chứng minh"]
    E -->|Có| G{"Checker có bảo đảm sound cho P và hoàn tất?"}
    G -->|Không| H["UNKNOWN hoặc kết quả có giới hạn"]
    G -->|Có| I["SAFE cho P trong mô hình và giả định"]
~~~

Đây là sơ đồ để **đọc ý nghĩa kết quả**, không phải mô tả giao diện hay thuật toán bắt buộc của một công cụ cụ thể.

## 3. “Không có cảnh báo” là tính chất của báo cáo, không phải chương trình

Một dòng trạng thái như sau:

~~~text
Static analysis completed.
Warnings: 0
Result: PASS
~~~

có thể xuất hiện vì nhiều nguyên nhân khác nhau:

1. Không có hành vi vi phạm quy tắc đang được kiểm tra.
2. Quy tắc liên quan **không được bật** hoặc không nằm trong ruleset.
3. Tệp, package, module hoặc dependencies chứa lỗi **không nằm trong phạm vi quét**.
4. Finding có tồn tại nhưng bị **suppression**, exclude, baseline hoặc bộ lọc mức độ nghiêm trọng loại khỏi báo cáo.
5. Công cụ không đủ khả năng mô hình hóa đường chạy, thư viện hoặc thao tác gây lỗi.
6. Bộ phân tích dùng heuristic không bảo thủ và **bỏ sót** một đường thực tế gây lỗi.
7. Phân tích chỉ chạy một tập giới hạn đường đi/ngữ cảnh hoặc kết thúc một phần do ngân sách tài nguyên.
8. Mã nguồn hoặc bytecode được quét không phải đúng artifact sẽ chạy trong production.

Vì vậy, **`warnings == 0` là nhận định về một kết quả báo cáo đã cấu hình**. Muốn dùng nó làm tín hiệu chất lượng, ít nhất phải biết **công cụ chạy thành công đến đâu**, **đã quét những gì** và **quy tắc nào thực sự được áp dụng**.

### 3.1. Suppression và baseline làm thay đổi cách nhìn

Ví dụ một đội ngũ dùng baseline để chỉ chặn **finding mới**:

~~~text
Existing findings in baseline: 120
New findings: 0
CI quality gate: PASS
~~~

Kết quả trên có thể có nghĩa **không có finding mới so với baseline**, chứ không có nghĩa toàn codebase không còn finding. Nếu thông báo CI chỉ ghi `PASS`, người đọc dễ hiểu quá mức.

Cách mô tả chính xác hơn là: **“Không có cảnh báo mới từ các quy tắc đã bật, trên tập artifact đã phân tích, sau áp dụng baseline/exclusions.”**

### 3.2. Một rule không có finding không nói về rule khác

Một bộ kiểm tra style có thể không báo gì cho:

~~~java
String sql = "SELECT * FROM users WHERE name = '" + input + "'";
statement.executeQuery(sql);
~~~

Nhưng việc source được định dạng đẹp, tuân naming convention hoặc không có import thừa **không chứng minh không có SQL injection**. Mỗi quy tắc có phạm vi và mô hình riêng. Không được tổng hợp nhiều “0 cảnh báo” thành “an toàn tuyệt đối” nếu các loại nguy cơ chưa được bao phủ.

## 4. “Không tìm thấy lỗi” là nhận định về quá trình tìm kiếm

Khi một hệ thống thực thi test, fuzzing, symbolic execution hoặc bounded model checking, nó có thể tìm **đầu vào/đường chạy cụ thể gây lỗi**.

Nếu tìm được phản ví dụ khả thi, ta có bằng chứng mạnh:

~~~text
Input:
    array = new int[0]
    index = 0

Trace:
    access(array, 0) -> ArrayIndexOutOfBoundsException
~~~

Ngược lại, nếu không tìm được phản ví dụ, ta thường chỉ biết:

- Không lỗi nào được kích hoạt bởi những **test inputs** đã chạy;
- Không tìm được lỗi trong độ sâu vòng lặp hoặc số bước **đã giới hạn**;
- Chưa tìm được đường vi phạm trong những đường **solver đã khám phá**;
- Hoặc bộ tìm kiếm dừng vì timeout/tài nguyên.

**Không tìm được chứng cứ tồn tại không tương đương chứng cứ không tồn tại.**

### 4.1. Bounded model checking có hai cách diễn giải khác nhau

Giả sử một công cụ mô hình hóa đủ chính xác chương trình và kiểm tra mọi đường trong **giới hạn k bước**. Nếu solver trả kết quả không có phản ví dụ, có thể nói:

> “Không có vi phạm tính chất P trong các đường chạy được bao phủ bởi giới hạn k và mô hình đã dùng.”

Đây là một **kết luận có tính chứng minh trong phạm vi hữu hạn** nếu encoding và giả định đều đúng, nhưng vẫn không chứng minh P cho mọi độ dài chạy. Để nâng thành kết luận tổng quát, thường cần **lập luận quy nạp**, **bất biến vòng lặp**, một phương pháp chứng minh hoàn chỉnh khác hoặc chứng cứ rằng giới hạn đã bao phủ toàn bộ trạng thái có thể tới.

### 4.2. Kiểm thử và chứng minh không thay thế nhau

Một test có thể chứng minh **một hành vi đã xảy ra** cho đầu vào cụ thể. Nó không có nghĩa những đầu vào khác giống hệt. Ngược lại, một chứng minh dựa trên mô hình trừu tượng có thể bỏ qua những chi tiết không được đưa vào mô hình; kiểm thử hệ thống thật có thể phát hiện thiếu sót của giả định.

Trong thực tế, **test, fuzzing, static analysis và formal verification bổ trợ nhau**, không nên được trình bày như cùng một dạng bảo đảm.

## 5. “Đã chứng minh an toàn” phải có tính chất P cụ thể

Câu “chương trình an toàn” thiếu thông tin: **an toàn trước điều gì?**

Các ví dụ về tính chất cần định nghĩa rõ:

- **P1:** Không dereference `null` tại biểu thức `name.length()`.
- **P2:** Không truy cập mảng ngoài khoảng `0 ≤ index < array.length` tại một điểm.
- **P3:** Không thực hiện phép chia nguyên với mẫu số bằng 0 tại một phép chia.
- **P4:** Mọi đường hoàn tất bình thường của phương thức đều trả số không âm.
- **P5:** Không có đường dữ liệu không tin cậy đến đối số SQL chưa tham số hóa của API JDBC được chỉ định.
- **P6:** Tài nguyên được mở trong một vùng sẽ được đóng theo tất cả các đường rời vùng được xét.
- **P7:** Hai truy cập chia sẻ trạng thái không thể tạo data race dưới mô hình concurrency đã xác định.

**Chứng minh P1 không chứng minh P5**, và chứng minh P6 trong phạm vi một phương thức không mặc nhiên bao phủ resource được chuyển sở hữu sang một phương thức khác.

### 5.1. Tính chất an toàn (*safety property*) là gì?

Về trực giác, một **safety property** diễn tả rằng **“điều xấu không xảy ra”**. Nếu tính chất bị vi phạm, thường tồn tại một **tiền tố hữu hạn** của đường chạy minh chứng cho việc vi phạm, như dereference null hoặc ghi sai chỉ số.

Một mệnh đề kiểu **“mọi request cuối cùng đều được xử lý”** thuộc nhóm tính chất *liveness* — việc kiểm tra không có trạng thái lỗi chưa đủ chứng minh liveness.

Trong bài này, “an toàn” chủ yếu nói đến **không tới được trạng thái Bad của một tính chất safety P**, không phải đánh giá pháp lý hoặc chứng nhận toàn hệ thống.

## 6. Ví dụ Java: chứng minh điều gì từ một guard?

Xét phương thức:

~~~java
public final class SafeArrayAccess {
    public static int readOrDefault(int[] array, int index) {
        if (array == null || index < 0 || index >= array.length) {
            return -1;
        }
        return array[index];
    }
}
~~~

Đối với **hai biểu thức** `array.length` và `array[index]` trong phương thức này, có thể lập luận:

1. Java đánh giá `||` từ trái sang phải và **short-circuit**.
2. Nếu `array == null`, không đánh giá `array.length`; phương thức trả `-1`.
3. Chỉ khi `array != null` mới xét `index < 0` rồi `index >= array.length` theo thứ tự cần thiết.
4. Nếu `index < 0` hoặc `index >= array.length` thì trả `-1`.
5. Để đến `return array[index]`, phải có đồng thời:
   - `array != null`;
   - `index >= 0`;
   - `index < array.length`.
6. `array` và `index` là tham số cục bộ không bị gán lại trong đoạn này; kích thước mảng Java là bất biến sau khi tạo.
7. Vì vậy, trên mọi đường **đến đúng biểu thức này**, `array[index]` không ném `NullPointerException` do `array` null và không ném `ArrayIndexOutOfBoundsException` do chỉ số sai.

Đây là một **lập luận chứng minh cục bộ** về **hai loại ngoại lệ cụ thể tại hai phép truy cập cụ thể**, dựa trên ngữ nghĩa Java và giả định rằng mã thực thi chính là phiên bản đã xét. Nó **không** nói rằng cả hệ thống không thể ném exception, không có logic bug hoặc mọi giá trị trả về đều hợp lệ về nghiệp vụ.

### 6.1. CFG giúp thấy đường chứng minh

~~~mermaid
flowchart TD
    E["Entry"] --> A{"array == null?"}
    A -->|Có| R["return -1"]
    A -->|Không| B{"index < 0?"}
    B -->|Có| R
    B -->|Không| C{"index >= array.length?"}
    C -->|Có| R
    C -->|Không| D["return array[index]"]
~~~

Chỉ nhánh `array != null` và chỉ số hợp lệ đến nút `D`. Một phân tích luồng dữ liệu tinh chỉnh trạng thái theo cạnh điều kiện có thể chứng minh tính chất trên nếu miền trừu tượng biểu diễn được các ràng buộc liên quan.

**Điều phải chứng minh là “mọi đường tới nút D đều thỏa guard”**, không phải chỉ “trong file có một câu lệnh kiểm tra null”.

### 6.2. Đổi một dòng có thể phá chứng minh

~~~java
static int unsafe(int[] array, int index) {
    if (array == null || index < 0 || index > array.length) {
        return -1;
    }
    return array[index]; // lỗi khi index == array.length
}
~~~

Dùng `>` thay cho `>=` cho phép đường `index == array.length` lọt qua. Với `array = new int[0]` và `index = 0`, biểu thức lỗi.

Do đó, chứng minh an toàn là một **mệnh đề về đoạn mã và tính chất rất cụ thể**, không phải nhãn tồn tại vĩnh viễn cho phương thức.

## 7. Một chương trình kiểm thử chạy được: hữu ích nhưng không là chứng minh tổng quát

Để phân biệt quan sát với chứng minh, dùng file Java độc lập sau. Nó thử một tập hữu hạn đầu vào gồm `null` và các mảng có độ dài từ 0 đến 4, các chỉ số từ -3 đến 7.

~~~java
public final class SafetyEvidenceDemo {
    static int readOrDefault(int[] array, int index) {
        if (array == null || index < 0 || index >= array.length) {
            return -1;
        }
        return array[index];
    }

    static int unsafe(int[] array, int index) {
        if (array == null || index < 0 || index > array.length) {
            return -1;
        }
        return array[index];
    }

    public static void main(String[] args) {
        int cases = 0;
        boolean unexpectedFailure = false;
        boolean foundCounterexample = false;

        for (int length = -1; length <= 4; length++) {
            int[] array = length < 0 ? null : new int[length];

            for (int index = -3; index <= 7; index++) {
                cases++;

                try {
                    readOrDefault(array, index);
                } catch (NullPointerException
                         | ArrayIndexOutOfBoundsException ex) {
                    unexpectedFailure = true;
                }

                try {
                    unsafe(array, index);
                } catch (ArrayIndexOutOfBoundsException ex) {
                    if (!foundCounterexample) {
                        System.out.println(
                            "Counterexample: length=" + length
                            + ", index=" + index);
                        foundCounterexample = true;
                    }
                }
            }
        }

        System.out.println("Test cases: " + cases);
        System.out.println("Unexpected failure in safe method: "
            + unexpectedFailure);
        System.out.println("Found bug in unsafe method: "
            + foundCounterexample);
        System.out.println("Scope: only enumerated inputs; not a proof.");
    }
}
~~~

Chạy với JDK 11+:

~~~bash
javac SafetyEvidenceDemo.java
java SafetyEvidenceDemo
~~~

Đầu ra dự kiến:

~~~text
Counterexample: length=0, index=0
Test cases: 66
Unexpected failure in safe method: false
Found bug in unsafe method: true
Scope: only enumerated inputs; not a proof.
~~~

**Giải thích:** vòng kiểm thử gồm 6 lựa chọn cho `length` (một lựa chọn đại diện `null` và 5 độ dài 0–4), nhân 11 chỉ số, tổng cộng 66 trường hợp. Việc kiểm thử không gặp lỗi với `readOrDefault` **không phải lý do tổng quát để tuyên bố an toàn**. Lý do mạnh hơn nằm ở **lập luận guard/CFG** tại mục trước.

Ngược lại, một đầu vào cụ thể `array = new int[0]`, `index=0` đủ làm **phản ví dụ** cho phát biểu “`unsafe` không bao giờ truy cập mảng ngoài phạm vi”. Phản ví dụ có thể chạy lại chính xác giúp chuyển từ *nghi ngờ* sang một lỗi có chứng cứ.

## 8. Nền tảng hình thức: reachable states và bad states

Để hiểu khi nào kết quả của **diễn giải trừu tượng** thực sự chứng minh an toàn, cần mô hình hóa hai tập:

- `Reach(P, E)`: tập các trạng thái chương trình **có thể tới được** khi chạy chương trình `P` trong môi trường/giả định `E`.
- `Bad_P`: tập các trạng thái vi phạm tính chất an toàn được chọn.

Mệnh đề muốn chứng minh là:

\[
Reach(P,E) \cap Bad_P = \varnothing
\]

Nhưng bộ phân tích không thể liệt kê mọi trạng thái cụ thể với mọi chương trình Java. Nó tạo **trạng thái trừu tượng `A`** và phép **cụ thể hóa `γ(A)`**, sao cho:

\[
Reach(P,E) \subseteq \gamma(A)
\]

Đây là yêu cầu **over-approximation sound**: mọi trạng thái thật trong phạm vi `E` đều được bao phủ bởi mô hình trừu tượng.

Nếu còn chứng minh được:

\[
\gamma(A) \cap Bad_P = \varnothing
\]

thì suy ra:

\[
Reach(P,E) \cap Bad_P = \varnothing
\]

**Đó là cấu trúc cốt lõi của một chứng minh safety bằng over-approximation.** Tập trừu tượng có thể lớn hơn tập thực, nhưng nếu ngay cả tập lớn ấy không chạm trạng thái xấu thì tập thực cũng không thể chạm.

### 8.1. Cảnh báo từ tập trừu tượng giao Bad chưa chắc là lỗi thật

Ngược lại, nếu:

\[
\gamma(A) \cap Bad_P \neq \varnothing
\]

ta **chưa** suy ra `Reach(P,E)∩Bad_P≠∅`, vì những trạng thái trong phần giao có thể chỉ do **xấp xỉ quá rộng** tạo ra.

Ví dụ:

~~~java
int x;
if (flag) {
    x = 0;
} else {
    x = 2;
}

if (x == 1) {
    reportError();
}
~~~

Tập giá trị thực trước câu lệnh `if (x == 1)` là `{0,2}`, nhưng miền **interval** có thể hợp nhất thành `[0,2]`, bao gồm cả số `1`. Phân tích interval thuần túy có thể **không chứng minh được** nhánh lỗi không tới được; điều đó **không chứng minh** nhánh ấy chạy được.

Một bộ phân tích có miền tập hữu hạn `{0,2}` hoặc giữ hai nhánh có thể loại `1` và chứng minh tính chất mạnh hơn. Cả hai đều có thể là phân tích bảo thủ; độ chính xác khác nhau.

## 9. Soundness là gì, và “sound” theo hướng nào?

**Soundness** luôn gắn với **phát biểu mà một phương pháp được thiết kế để bảo đảm**. Trong kiểm chứng safety dựa trên over-approximation, cách hiểu thường gặp là:

> Nếu checker kết luận **SAFE** cho tính chất P, kết luận ấy đúng đối với mọi hành vi trong mô hình/giả định công bố.

Một bộ phân tích sound kiểu này có thể **báo dư** (*false positive*): nó thấy một đường trừu tượng tới trạng thái xấu, trong khi không có đường thực nào.

Trong các lĩnh vực khác, từ “sound” đôi khi được dùng theo hướng **khẳng định lỗi**: chỉ phát bug khi có phản ví dụ thật, tức không báo lỗi giả. Đó là tiêu chuẩn khác, thường áp dụng cho checker có chứng cứ đường chạy khả thi.

Vì vậy, khi đọc tài liệu công cụ:

- Hỏi **sound đối với kết luận nào?** `SAFE`, `BUG` hay cả hai?
- Hỏi **sound trong phạm vi nào?** Một phương thức, toàn chương trình, một tập exception, một mô hình thư viện?
- Hỏi **điều kiện giả định nào?** Đúng classpath, không có native side effect chưa mô hình hóa, nguồn input nào được phép?
- Hỏi **trạng thái UNKNOWN** được xử lý ra sao?

Không nên trích câu quảng bá “sound analysis” và tự hiểu rằng **mọi finding đều là lỗi thật** hoặc **một lần quét 0 finding đã chứng minh tất cả**.

### 9.1. Completeness cũng cần quy ước

*Completeness* có thể được phát biểu theo những cách khác nhau tùy mục tiêu:

- Một bộ **tìm lỗi** complete theo một lớp lỗi/mô hình nếu khi có lỗi thuộc lớp đó nó sẽ tìm ra.
- Một bộ **kiểm chứng** complete trong một miền/hệ logic xác định nếu mọi tính chất thực sự đúng trong phạm vi ấy đều có thể được nó chứng minh (với điều kiện thuật toán hoàn thành).

**Soundness và completeness không phải những nhãn tuyệt đối**; cần nêu rõ lớp chương trình, loại tính chất và ngữ nghĩa được giả định.

Trong những bài toán đủ tổng quát với chương trình Turing-complete, không có thuật toán tự động vừa quyết định đúng vừa luôn kết thúc cho **mọi** tính chất ngữ nghĩa phi tầm thường. Đây là một lý do phải dùng xấp xỉ, giới hạn phạm vi hoặc cho phép kết quả `UNKNOWN`.

## 10. False positive và false negative: đừng nhầm với báo động mạnh/yếu

Đối với một tính chất lỗi xác định (ví dụ `NullPointerException` tại dòng L), ta có bảng:

| Thực tế theo mô hình | Công cụ báo “có thể lỗi” | Công cụ không báo lỗi |
|---|---|---|
| Có đường chạy thật vi phạm P | **True positive**, nếu finding đúng loại lỗi | **False negative** nếu quy tắc đáng lẽ cần phát hiện |
| Không có đường chạy thật vi phạm P | **False positive** nếu vẫn cảnh báo | **True negative** trong phạm vi P |

Các khái niệm trên phụ thuộc vào việc **biết sự thật gốc**; với hệ thống lớn, sự thật ấy có thể rất khó xác định. Một cảnh báo chưa tái hiện được **chưa tự động** là false positive. Một trường hợp không cảnh báo **chưa tự động** là true negative.

### 10.1. Vì sao phân tích bảo thủ dễ có false positive?

Ví dụ:

~~~java
static void handle(boolean enabled) {
    if (enabled && !enabled) {
        dangerous();
    }
}
~~~

Nếu bộ phân tích bỏ qua tương quan giữa hai vế, có thể giữ nhánh gọi `dangerous()` trong CFG trừu tượng. Thực tế với cùng giá trị local `enabled`, điều kiện không thể đồng thời đúng và sai.

Một bộ phân tích **over-approximate** có thể đưa ra cảnh báo dù nhánh không khả thi. Khi mở rộng miền, thêm path sensitivity hoặc sử dụng SMT solver, công cụ có thể chứng minh loại bỏ nhánh đó.

### 10.2. Vì sao false negative đặc biệt nguy hiểm?

Ví dụ một rule resource leak bỏ qua **cạnh ngoại lệ**:

~~~java
InputStream stream = open();
consume(stream);  // có thể ném IOException
stream.close();
~~~

Nếu `consume` ném ngoại lệ và không có `finally`/`try-with-resources`, lời gọi `close()` có thể bị bỏ qua. Nếu công cụ chỉ xét luồng bình thường và kết luận “luôn đóng”, nó có thể bỏ sót một đường gây leak.

Để tránh false negative, một phân tích safety cần mô hình hóa đầy đủ các cạnh có liên quan (bao gồm exceptional control flow) và không **giả định** một lời gọi thư viện là vô hại khi chưa có bằng chứng.

### 10.3. Không phải “nhiều cảnh báo” luôn tốt hay “ít cảnh báo” luôn tốt

Một phân tích rất bảo thủ có thể phát nhiều cảnh báo nhưng tốn công review; một phân tích thiếu soundness có thể im lặng dù có lỗi thật. Cần đánh giá **precision, recall/coverage, tốc độ, tính giải thích và loại tính chất** thay vì nhìn duy nhất số lượng finding.

## 11. Ba trạng thái kết quả: SAFE, UNSAFE và UNKNOWN

Một hệ thống kiểm chứng rõ ràng thường có thể biểu diễn:

| Trạng thái | Ý nghĩa thích hợp |
|---|---|
| **SAFE / PROVEN** | Không có trạng thái vi phạm P trong mô hình/giả định, dựa vào chứng minh sound |
| **UNSAFE / COUNTEREXAMPLE** | Đã tìm được đường chạy khả thi vi phạm P, nếu công cụ xác thực phản ví dụ |
| **UNKNOWN / INCONCLUSIVE** | Chưa chứng minh được P, cũng chưa tìm được phản ví dụ đáng tin trong phạm vi kiểm chứng |

Ví dụ đầu ra lý tưởng hóa:

~~~text
Property: No ArrayIndexOutOfBoundsException at SafeArrayAccess:line L
Scope: method readOrDefault; Java int[] semantics
Assumptions: local parameters unchanged; complete CFG
Result: SAFE
Evidence: null guard and index constraints dominate dereference
~~~

Hoặc:

~~~text
Property: no SQL injection in repository package
Scope: analyzed source/bytecode; selected framework models
Result: UNKNOWN
Reason: reflective call target unresolved
~~~

Cần nhấn mạnh: **Không phải công cụ nào cũng cung cấp đúng ba nhãn này**. Nhiều linter chỉ xuất findings, không vận hành như checker chứng minh P. Nếu một linter in “0 warnings”, không được **tự chuyển đổi** kết quả thành `SAFE`.

### 11.1. Một cảnh báo có thể chỉ là “P chưa chứng minh được”

Trong phân tích over-approximation, cảnh báo “may be null” có thể có nghĩa:

> “Bộ phân tích chưa loại bỏ được khả năng null ở vị trí này.”

Nó **không nhất thiết** là kết luận:

> “Chúng tôi đã tìm ra một đầu vào cụ thể khiến dòng này ném `NullPointerException`.”

Sự khác biệt này quyết định cách triage: tìm **đường chứng cứ**, kiểm tra khả thi, xem có điểm hợp nhất nào làm mất thông tin hay không.

## 12. Kết quả UNKNOWN không phải thất bại vô nghĩa

Một checker có thể trả `UNKNOWN` vì:

- Hết thời gian hoặc bộ nhớ;
- Giới hạn độ sâu vòng lặp/đệ quy;
- Không mô hình hóa reflection, JNI/native method, proxy hoặc callback;
- Thiếu classpath hoặc bytecode của một callee;
- Tập points-to quá rộng khiến không chứng minh được đường tới sink là bất khả thi;
- Miền interval không giữ được tương quan giữa nhiều biến;
- Widening tạo cận quá rộng mà narrowing không khôi phục đủ;
- SMT solver trả “unknown” đối với một công thức/hệ lý thuyết;
- Phân tích cố tình bỏ qua một tính chất để ưu tiên tốc độ trong IDE.

**UNKNOWN là thông tin hữu ích về giới hạn chứng cứ.** Nó nên dẫn đến hành động phù hợp: bổ sung mô hình, tăng ngân sách khi cần, bổ sung test, code review hoặc thay đổi rule, chứ không phải mặc định pass.

### 12.1. Phạm vi được chứng minh an toàn có thể nhỏ hơn toàn chương trình

Một checker có thể chứng minh:

~~~text
SAFE:
- không có null dereference trong method A theo precondition X
UNKNOWN:
- nguy cơ resource leak trong method B vì native callee
UNSCANNED:
- module C bị exclude
~~~

Khi tổng hợp, **không thể** ghi “toàn chương trình SAFE”. Cần giữ rõ **tính chất, điều kiện, đơn vị phân tích và vùng chưa bao phủ**.

## 13. Tác động của CFG, data flow và diễn giải trừu tượng

Một phép phân tích safety thường kết hợp nhiều thành phần:

1. **CFG:** chỉ ra các đường điều khiển khả dĩ và những đường kết thúc sớm bằng `return`, `throw`.
2. **Data flow:** lan truyền thông tin của biến, field, heap, ngoại lệ theo đường điều khiển.
3. **Abstract domain:** chọn thuộc tính được theo dõi, như `NULL/NON_NULL/MAYBE_NULL`, khoảng số hoặc taint.
4. **Join/meet:** kết hợp thông tin từ nhiều đường và tinh chỉnh theo guard.
5. **Fixed-point iteration:** giải các phụ thuộc do vòng lặp/đệ quy.
6. **Interprocedural analysis:** theo actual/formal, return, heap effects và call graph.
7. **Property checker:** kiểm tra liệu trạng thái trừu tượng ở một sink/dereference có giao với tập vi phạm P không.

Sơ đồ:

~~~mermaid
flowchart TD
    S["Java source / bytecode"] --> C["CFG + call graph"]
    C --> D["Abstract data flow / fixed point"]
    D --> A["Over-approximation A"]
    A --> Q{"A giao Bad_P?"}
    Q -->|Không| V["SAFE cho P nếu mô hình sound"]
    Q -->|Có| W["Có đường trừu tượng đáng ngờ"]
    W --> R{"Đã xác nhận phản ví dụ khả thi?"}
    R -->|Có| U["BUG / UNSAFE"]
    R -->|Không| N["WARNING hoặc UNKNOWN"]
~~~

Một checker có thể phát cảnh báo ngay tại `W`, không cần xác nhận khả thi ở `R`. Kết quả đó có thể mang *false positive*, nhưng vẫn là lựa chọn hợp lý để không bỏ sót một lỗi nguy hiểm.

### 13.1. Widening và narrowing có thể thay đổi khả năng chứng minh

~~~java
int i = 0;
while (i < 100) {
    i++;
}
if (i > 100) {
    reportError();
}
~~~

Một phân tích interval dùng widening thô có thể có trạng thái `[0,+∞]` ở đầu vòng, rồi `[100,+∞]` tại nhánh thoát. Nó **chưa chứng minh** điều kiện `i > 100` là bất khả thi.

Nếu narrowing đủ chính xác phục hồi `[0,100]` ở đầu vòng, nhánh thoát có thể được tinh chỉnh thành `[100,100]`, và nhánh `i > 100` bị loại.

Nhưng **thất bại trong việc chứng minh do miền trừu tượng quá rộng không đồng nghĩa chương trình có lỗi**. Ngược lại, muốn tuyên bố SAFE còn phải bảo đảm phép narrowing không loại trạng thái thực.

## 14. Kiểm chứng mã Java chịu những giả định nào?

Một kết quả proof có thể rất mạnh, nhưng chỉ trong một **mô hình thực thi**. Cần kiểm tra ít nhất:

| Thành phần | Câu hỏi thiết yếu | Rủi ro khi không mô hình đúng |
|---|---|---|
| **Source/bytecode** | Có kiểm chứng đúng bản build được triển khai? | Chứng minh nhầm phiên bản |
| **JDK và chuẩn Java** | Ngữ nghĩa overflow, short-circuit, exceptions đúng chưa? | Kết luận sai về phạm vi hoặc đường đi |
| **Classpath/module path** | Đủ thư viện và đúng version không? | Chọn sai callee hoặc thiếu hành vi |
| **Dynamic dispatch** | Override và interface targets được bao phủ chưa? | Bỏ sót phương thức gây lỗi |
| **Reflection/proxy/DI** | Các đích gọi động được xử lý thế nào? | Call graph thiếu cạnh hoặc quá rộng |
| **Native/JNI** | Tác dụng phụ trên heap, I/O và exception ra sao? | Coi lời gọi là vô hại sai |
| **Aliasing/heap** | Các tham chiếu chia sẻ đối tượng nào? | Strong update sai, bỏ sót taint |
| **Concurrency** | Thread, happens-before, synchronization được xét chưa? | Tuyên bố sai về state chia sẻ |
| **External input** | Precondition về dữ liệu vào có được đảm bảo? | Chứng minh dưới giả định không đúng thực tế |
| **Framework/lifecycle** | Entry points và callbacks được bao phủ chưa? | Bỏ qua đường kích hoạt lỗi |
| **Suppression/exclusion** | Phần nào bị loại khỏi báo cáo? | Nhầm “không quét” với “an toàn” |
| **Resource limits** | Timeout, depth, memory và cắt ngưỡng được báo rõ chưa? | Nhầm partial result với kết luận cuối |

### 14.1. Chứng minh theo precondition chỉ có giá trị khi precondition đúng

Ví dụ:

~~~java
static int firstCharacterLength(String value) {
    return value.length();
}
~~~

Nếu bộ kiểm chứng dùng giả định `value != null`, nó có thể chứng minh không có null dereference **dưới giả định đó**. Nhưng từ bên gọi:

~~~java
firstCharacterLength(null);
~~~

nếu precondition không được áp dụng/enforce, chương trình thực vẫn lỗi. Một hệ thống kiểm chứng mô-đun cần **kiểm tra caller thỏa hợp đồng callee**, hoặc phải giới hạn kết luận đúng theo caller đã thỏa precondition.

Không được bỏ dòng “Assumption: input non-null” khi trình bày kết quả “PROVEN SAFE”.

## 15. Ví dụ bảo mật: SQL injection và giới hạn của chứng minh

Xét chương trình:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

class RawRepository {
    void findByName(Connection db, String untrustedName)
            throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + untrustedName + "'";

        try (Statement st = db.createStatement()) {
            try (var rows = st.executeQuery(sql)) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
~~~

Một bộ taint analyzer chỉ nhìn method có thể thấy **tham số** đi vào chuỗi SQL, nhưng chưa biết tham số ấy **thực sự** đến từ request không tin cậy. Một bộ phân tích liên phương thức có thể truy dữ liệu từ controller/web framework tới `RawRepository.findByName` và xác định source.

Để báo nguy cơ đáng tin, công cụ cần:

- Mô hình **source** (input người dùng, request parameter, file hoặc dữ liệu bên ngoài);
- Luồng dữ liệu qua argument, local, field, return và string concatenation;
- Mô hình **sink** `java.sql.Statement.executeQuery(String)`;
- Call graph đủ bao phủ các đường gọi tới sink;
- Nhận diện sanitizer/biện pháp bảo vệ đúng **ngữ cảnh SQL**;
- Khả năng kiểm tra đường có thể tới được, nếu quy tắc yêu cầu.

### 15.1. Không finding SQL injection có thể mang ba ý nghĩa rất khác

1. **Rule không chạy** hoặc framework/source chưa được mô hình hóa → báo cáo im lặng nhưng không có bảo đảm.
2. **Đã chạy rule và không tìm được đường source-to-sink** trong phạm vi xét → chưa tìm thấy lỗi; vẫn có thể thiếu đường do reflection, taint transfer hoặc input model.
3. **Đã kiểm chứng sound một tính chất dữ liệu cụ thể** trên toàn phạm vi được định nghĩa, bao gồm thư viện và các đường gọi → có thể kết luận tính chất ấy được thỏa dưới giả định, nhưng không suy ra toàn ứng dụng không có lỗ hổng khác.

### 15.2. PreparedStatement cải thiện điều gì?

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

class ParameterizedRepository {
    void findByName(Connection db, String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, name);

            try (var rows = ps.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
~~~

Trong phương thức này, `name` được **bind như một giá trị dữ liệu**, không nối trực tiếp vào cú pháp SQL. Đây là biện pháp quan trọng đối với nguy cơ SQL injection từ **giá trị tham số đó**.

Tuy vậy, một kết luận “không có SQL injection trong toàn ứng dụng” còn đòi hỏi kiểm tra những câu SQL khác, SQL động ở tên bảng/cột, API khác, truy vấn được xây trước call site, và các nguồn input chưa được mô hình. **Một cách sửa đúng ở một hàm không chứng minh tính an toàn toàn hệ thống.**

## 16. Phân biệt kết quả tĩnh và chứng cứ động

Có hai loại bằng chứng cần biết cách đọc:

**Phản ví dụ cụ thể:**

~~~text
array.length = 0
index = 0
exception = ArrayIndexOutOfBoundsException
reproducible = yes
~~~

Nếu đường chạy khả thi và tái hiện được, đó là bằng chứng vi phạm tính chất đã nêu. Không cần chứng minh “mọi đầu vào đều lỗi”; chỉ **một** phản ví dụ là đủ bác bỏ mệnh đề “không bao giờ lỗi”.

**Đường trừu tượng có thể lỗi:**

~~~text
abstract index = [0, +infinity)
abstract array length = [0, 10]
possible index >= array length
concrete witness = not established
~~~

Trạng thái trên cho thấy phân tích chưa loại được nguy cơ, nhưng **chưa có đầu vào cụ thể**. Để chuyển thành bug được xác nhận, cần khả năng kiểm tra tính khả thi hoặc chứng cứ bổ sung.

### 16.1. Counterexample-guided abstraction refinement (CEGAR)

Một quy trình phổ biến ở mức khái niệm là:

1. Dùng mô hình trừu tượng thô để kiểm tra P.
2. Nếu **không có trạng thái lỗi** trong mô hình, kết luận SAFE trong phạm vi sound.
3. Nếu có đường trừu tượng dẫn đến Bad, kiểm tra đường đó có **khả thi** không.
4. Nếu khả thi, báo phản ví dụ thật.
5. Nếu không khả thi, **tinh chỉnh mô hình** để loại đường giả và kiểm tra lại.
6. Nếu hết tài nguyên trước khi kết luận, trả UNKNOWN thay vì tự khẳng định SAFE.

~~~mermaid
flowchart TD
    A["Mô hình trừu tượng"] --> B{"Reach Bad trong mô hình?"}
    B -->|Không| S["SAFE nếu over-approximation sound"]
    B -->|Có| C{"Đường tới Bad khả thi?"}
    C -->|Có| U["UNSAFE với phản ví dụ"]
    C -->|Không| R["Refine abstraction"]
    R --> A
    C -->|Chưa xác định| N["UNKNOWN"]
~~~

**CEGAR không đảm bảo luôn kết thúc hoặc giải được mọi chương trình tổng quát.** Nó cung cấp cách giảm *false positive* có nguyên nhân từ abstraction quá rộng.

## 17. Một số giới hạn nền tảng không thể bỏ qua

### 17.1. Bài toán tổng quát không luôn quyết định được

Với chương trình đủ mạnh để mô phỏng tính toán tổng quát, nhiều bài toán xác định chính xác tất cả hành vi runtime là **không quyết định được** (*undecidable*) nói chung. Đó là lý do các công cụ thực tế phải chọn:

- Giới hạn lớp chương trình/tính chất;
- Dùng over-approximation sound nhưng có thể báo dư;
- Dùng under-approximation để tìm bug thật nhưng có thể bỏ sót;
- Dùng timeout và trạng thái `UNKNOWN`;
- Kết hợp các cách trên.

Đừng kỳ vọng một công cụ phân tích tĩnh tổng quát vừa luôn kết thúc, vừa chứng minh được mọi chương trình an toàn, vừa tìm chính xác mọi lỗi không có false positive.

### 17.2. Tính chất được bảo đảm không đồng nghĩa toàn bộ yêu cầu nghiệp vụ

Một phương thức có thể không ném exception nhưng trả số tiền sai, tính sai thuế, vi phạm quyền truy cập hoặc gây mất dữ liệu. Nếu tính chất “đúng kết quả nghiệp vụ” không được đặc tả, không có gì để chứng minh về mặt đó.

### 17.3. Tính đúng đắn của tool và mô hình cũng là giả định

Một bằng chứng kiểm chứng được hệ thống tạo ra phụ thuộc tính đúng đắn của **phân tích, implementation, thư viện, mô hình JVM và các giả định về môi trường**. Một số hệ thống xuất certificate/proof artifact để checker độc lập kiểm tra; điều này có thể giảm **cơ sở phải tin cậy** (*trusted computing base*) nhưng không tự loại mọi lỗi môi trường hoặc specification.

## 18. Xây “hợp đồng kết quả” cho một lượt phân tích

Thay vì chỉ báo “PASS”, nên lưu metadata đủ để người đọc biết chứng cứ mạnh đến đâu.

Mẫu minh họa:

~~~yaml
analysis_result:
  tool: ExampleAnalyzer
  version: "<actual version>"
  artifact: "build/classes/java/main"
  language: Java
  jdk: "<actual JDK>"
  rules_enabled:
    - nullness
    - array-bounds
  scope:
    packages:
      - "com.example.service"
    exclusions: []
  result:
    finding_count: 0
    proof_status: "NOT_CLAIMED"
    analysis_complete: true
  assumptions:
    - "Library models are accurate for analyzed calls"
  limitations:
    - "Reflection targets not fully modeled"
~~~

Đây là **định dạng minh họa do bài học đề xuất**, không phải schema chính thức của một công cụ. Trong báo cáo thật, thay các placeholder bằng dữ liệu đo được; chỉ đặt `analysis_complete: true` nếu công cụ thực sự xác nhận đã hoàn tất phần việc được cấu hình.

Nếu có proof, nên thêm:

~~~yaml
verification:
  property: "no null dereference at SafeArrayAccess.readOrDefault"
  result: "SAFE"
  scope: "specified method and call assumptions"
  method: "sound over-approximate data-flow reasoning"
  evidence: "guards exclude null and invalid indexes"
  assumptions_checked: true
~~~

Không nên tự động điền `SAFE` chỉ vì file báo cáo không có finding.

### 18.1. Thông tin tối thiểu khi review một cảnh báo

Một ticket phân tích tĩnh lý tưởng sẽ trả lời:

- Rule nào, version nào, tính chất nào?
- Vị trí source và artifact bytecode tương ứng?
- Nguồn dữ liệu, call path, trạng thái trừu tượng hoặc witness?
- Mức khẳng định: **confirmed bug**, **potential bug** hay **unproven safety**?
- Các giả định classpath, framework, sanitizer, entry point, thread và heap?
- Đã xác nhận đường đi thật hay chỉ tồn tại trên CFG trừu tượng?
- Hướng xử lý: sửa mã, tinh chỉnh model, thêm test hay suppression có lý do?

## 19. IDE, build và CI: diễn giải kết quả đúng cấp độ

Trong thực tế, ba môi trường có mục tiêu và khả năng khác nhau.

| Môi trường | Ưu tiên thường gặp | Giới hạn cần nêu | Cách viết kết quả phù hợp |
|---|---|---|---|
| **IDE** | Phản hồi nhanh khi lập trình | Mã chưa hoàn thiện, dependencies hoặc mô hình tạm thời thiếu | “Chưa thấy cảnh báo trong phân tích hiện tại” |
| **Build** | Phân tích artifact với classpath rõ hơn | Chỉ các rule/phạm vi được cấu hình; có thể thiếu runtime behavior | “0 findings theo ruleset trên build này” |
| **CI** | Tính tái lập, baseline, quality gate | Timeout, exclusions, gate cho findings mới, độ phủ thay đổi | “Gate PASS: không có finding mới ở mức đã chặn” |
| **Formal verifier** | Chứng minh tính chất định nghĩa | Mô hình, assumptions, solver, timeout, coverage | “SAFE/UNSAFE/UNKNOWN cho P theo giả định E” |

Các công cụ như Checkstyle, PMD, Error Prone, SpotBugs và bộ phân tích bảo mật chuyên dụng có **mức mô hình và tập quy tắc khác nhau**; không nên tự coi chúng đều cung cấp chứng minh sound với mọi tính chất Java.

### 19.1. Thiết kế quality gate không đánh đồng với chứng minh

Một chính sách CI có thể hữu ích:

1. Bắt buộc công cụ trả trạng thái **thành công** và artifact cần quét tồn tại.
2. Xác nhận **ruleset, exclusions, baseline, JDK/dependencies**.
3. Phân biệt **finding mới**, **finding cũ** và **finding bị suppress**.
4. Chặn merge khi có lỗi chất lượng theo ngưỡng đã quy định.
5. Ghi riêng trường **analysis incomplete/timeout/UNKNOWN**, không coi là “0 bug”.
6. Chỉ gắn nhãn **PROVEN** cho một property khi có checker hỗ trợ và đã kiểm chứng các giả định.

Quality gate là **chính sách chấp nhận rủi ro** và tiêu chuẩn vận hành; nó không phải một định lý về tính an toàn của ứng dụng.

### 19.2. Ví dụ ba thông điệp khác nhau cho cùng một module

~~~text
1. LINTER PASS:
   0 displayed findings for configured rules.
   Not a proof of absence of defects.

2. BUG SEARCH COMPLETED:
   0 feasible counterexamples found within configured bounds.
   Behaviors outside bounds not established.

3. PROPERTY VERIFIED:
   No NullPointerException at method M, expression E.
   Over-approximation sound under assumptions A.
   Result: SAFE for this property and scope.
~~~

Việc viết rõ như vậy giúp kỹ sư, reviewer và người quản lý rủi ro **không diễn giải quá mức** một con số 0.

## 20. Checklist đánh giá một tuyên bố “an toàn”

Trước khi chấp nhận phát biểu “module này an toàn”, hỏi:

1. **An toàn với tính chất gì?** Nullness, bounds, tài nguyên, SQL injection, quyền truy cập hay correctness nghiệp vụ?
2. **Phạm vi nào?** Một dòng, phương thức, module, repo, tất cả entry points hay toàn hệ thống?
3. **Đầu vào và môi trường nào?** Có precondition, classpath, JDK, assumptions về native/reflection/concurrency?
4. **Phương pháp nào?** Test, fuzzing, bounded search, linter, over-approximate static analysis hay formal verifier?
5. **Có bảo đảm sound không?** Sound đối với kết luận SAFE hay chỉ đối với bug witness?
6. **Có giới hạn không?** Depth, thời gian, bộ nhớ, path cap, model, unknown targets?
7. **Kết quả có hoàn tất không?** Thành công, partial, timeout hay `UNKNOWN`?
8. **Chứng cứ là gì?** Trace tái hiện, invariants, proof artifact, summary hoặc báo cáo finding?
9. **Có suppressed/baselined/excluded gì?** Những phần đó không được tính là đã chứng minh.
10. **Phần nào chưa biết?** Cần test bổ sung, review thủ công hay thay đổi giả định?

Nếu một câu trả lời quan trọng còn thiếu, hãy **hạ mức khẳng định** thay vì mặc định “SAFE”.

## 21. Bài tập tự kiểm tra

### Bài 1 — Zero finding trong CI

Pipeline ghi:

~~~text
SpotBugs: 0 new warnings
Existing baseline: 45 warnings
Modules excluded: legacy-adapter
Build: SUCCESS
~~~

**Hỏi:** Có thể tuyên bố toàn bộ repository không có bug không? Hãy viết lại một câu kết quả chính xác hơn.

### Bài 2 — Test có phải chứng minh không?

Một phương thức nhận mọi giá trị `int`; bạn kiểm thử 100.000 số, không có lỗi chia cho 0.

**Hỏi:** Có được nói “không thể chia cho 0” không? Thông tin gì cần có để đưa ra chứng minh tổng quát?

### Bài 3 — Guard và array bounds

~~~java
static int get(int[] a, int i) {
    if (a == null || i < 0 || i >= a.length) {
        return 0;
    }
    return a[i];
}
~~~

**Hỏi:** Có thể lập luận gì về `a[i]` trên đường tới lệnh `return` thứ hai? Tuyên bố ấy có bao hàm mọi loại exception khác trong ứng dụng không?

### Bài 4 — Abstract warning là phản ví dụ?

Một công cụ suy ra `x∈[0,2]` và báo “`x==1` có thể xảy ra”, trong khi mã nguồn chỉ gán `x=0` hoặc `x=2`.

**Hỏi:** Đã tìm được bug thật chưa? Một miền trừu tượng khác có thể chứng minh điều gì?

### Bài 5 — Bounded search

Solver kiểm tra mọi đường có độ dài không quá 25 bước trong mô hình và không tìm thấy vi phạm.

**Hỏi:** Kết luận mạnh nhất có thể là gì? Muốn chứng minh cho mọi độ dài, cần thêm gì?

### Bài 6 — SAFE dưới precondition

Checker chứng minh phương thức `use(s)` không dereference null với điều kiện `s != null`.

**Hỏi:** Nếu caller truyền `null`, phát biểu “use an toàn” có còn đúng không? Ai phải kiểm tra precondition?

### Bài 7 — SQL injection

Công cụ bảo mật trả 0 finding trong package repository, nhưng chưa cấu hình source cho một HTTP framework mới và có lời gọi reflection chưa giải được.

**Hỏi:** Đây là “không có cảnh báo”, “không tìm thấy bug” hay “chứng minh an toàn”? Cần cải thiện gì để tăng giá trị chứng cứ?

### Bài 8 — Unknown và CI

Một static verifier bị timeout khi kiểm tra rò rỉ tài nguyên nhưng CI vẫn in `PASS` vì không có finding.

**Hỏi:** Sai sót trong cách diễn giải kết quả là gì? Nên biểu diễn trạng thái nào?

### Bài 9 — True positive hay false positive?

Công cụ báo `NullPointerException` tại `name.length()`. Reviewer kiểm tra được rằng mọi đường tới đó đều qua guard `if (name == null) return;`, và biến local `name` không bị gán lại.

**Hỏi:** Vì sao finding có thể là false positive? Cần kiểm tra những giả định nào trước khi suppress?

### Bài 10 — Scope của một chứng minh

Checker chứng minh không có `ArrayIndexOutOfBoundsException` trong một phương thức xử lý byte array.

**Hỏi:** Điều gì **không** được suy ra về SQL injection, deadlock, rò rỉ tài nguyên hoặc tính đúng đắn dữ liệu?

### Gợi ý đáp án

1. **Không.** Câu đúng là: “Build thành công; không có cảnh báo SpotBugs **mới** theo baseline/ruleset trên các module đã quét; còn 45 finding trong baseline và `legacy-adapter` không được xét.” 
2. **Không.** Test chỉ cho thấy không có lỗi trên những input đã chạy. Để chứng minh tổng quát cần đặc tả phép chia, tiền điều kiện, luồng điều khiển và lập luận/kiểm chứng bao phủ tất cả input hợp lệ.
3. Trên đường tới `a[i]`, `a != null`, `0≤i<a.length`; nên tại biểu thức đó không xảy ra `NullPointerException` do `a` null hoặc `ArrayIndexOutOfBoundsException` do chỉ số. Không suy ra toàn ứng dụng không có lỗi khác.
4. **Chưa.** Interval `[0,2]` bao gồm giá trị 1 do xấp xỉ. Miền tập giá trị `{0,2}` có thể loại điều kiện `x==1` và chứng minh nhánh bất khả thi.
5. Có thể nói “không vi phạm trong phạm vi 25 bước đã mô hình đầy đủ”. Muốn vượt giới hạn cần invariant/induction, chứng minh bao phủ trạng thái hoặc kiểm chứng tổng quát khác.
6. Kết luận chỉ đúng **dưới precondition `s!=null`**. Caller hoặc hệ hợp đồng phải chứng minh precondition được đáp ứng tại mỗi call site (hoặc callee phải có guard phù hợp).
7. Đây trước hết là **không có finding** theo mô hình thiếu, không phải chứng minh. Cần mô hình source của framework, call graph reflection, taint transfer, sink và kiểm tra hoàn tất.
8. Timeout là **UNKNOWN / INCOMPLETE**, không được coi là “không tìm thấy lỗi” theo nghĩa đã hoàn tất, càng không phải SAFE. CI cần báo riêng trạng thái này và quyết định chính sách fail/warn rõ ràng.
9. Một guard loại nhánh `null` trước dereference khiến đường null không tới được; công cụ có thể đã gộp trạng thái hoặc bỏ qua return sớm. Kiểm tra đúng CFG, biến có bị thay đổi không, call/alias, source/bytecode đang quét và môi trường. Với local không bị gán lại, chứng cứ có thể mạnh.
10. Chứng minh về array bounds của **phương thức và mô hình được xét** không bao phủ những tính chất khác. Phải đặc tả và kiểm chứng riêng cho SQL injection, deadlock, resource ownership và correctness nghiệp vụ.

## 22. Tổng kết

**Ba cách nói cần phân biệt:**

- **Không có cảnh báo:** một **sự kiện về đầu ra công cụ** sau cấu hình/bộ lọc; bản thân nó không chứng minh không có lỗi.
- **Không tìm thấy lỗi:** một **kết quả tìm kiếm âm tính** trong phạm vi đã kiểm tra; không tự mở rộng thành mọi input/đường chạy.
- **Chứng minh an toàn:** một **kết luận logic cho tính chất P**, dựa trên phương pháp sound và các giả định được xác định; không chứng minh mọi tính chất khác.

Trong phân tích tĩnh dựa trên **over-approximation**, điều kiện quan trọng là: **tập trạng thái thật nằm trong tập trừu tượng và tập trừu tượng không giao trạng thái xấu**. Nếu có giao, đó có thể chỉ là đường giả của abstraction; nếu timeout hoặc mô hình thiếu, cần trả **UNKNOWN** hoặc giới hạn kết luận.

Khi đọc một báo cáo Java hoặc thiết kế quality gate, hãy luôn đặt câu hỏi:

> **“Công cụ đã không báo gì, đã không tìm thấy phản ví dụ trong phạm vi nào, hay thật sự đã chứng minh tính chất nào — dưới những giả định nào?”**

Một câu trả lời rõ ràng cho câu hỏi ấy quan trọng hơn một con số “0 warnings” đứng một mình.
