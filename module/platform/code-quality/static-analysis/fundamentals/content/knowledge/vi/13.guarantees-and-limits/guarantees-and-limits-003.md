# Phân biệt xấp xỉ thừa và xấp xỉ thiếu tập hành vi

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta học cách phân tích tĩnh mã nguồn và bytecode Java, từ đồ thị luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến các quy tắc phát hiện lỗi và nguy cơ bảo mật. Bài toán thực tế là một chương trình có thể có vô số tổ hợp đầu vào, nhánh, vòng lặp, lời gọi động và tác động từ môi trường. Không phải công cụ nào cũng phân tích được chính xác tất cả hành vi đó.

Chương **Bảo đảm và giới hạn** yêu cầu phân biệt hai chiến lược nền tảng:

- **Xấp xỉ thừa (over-approximation):** mô hình chứa **mọi hành vi thực** thuộc phạm vi kiểm tra, nhưng có thể chứa thêm những hành vi không thể xảy ra.
- **Xấp xỉ thiếu (under-approximation):** mô hình chỉ chứa **một phần những hành vi thực** được khám phá hoặc chứng thực; những hành vi khác có thể chưa được xét.

Khác biệt này quyết định ý nghĩa của cảnh báo: **một đường lỗi có thể xảy ra theo mô hình** chưa nhất thiết là lỗi thật; **chưa tìm thấy lỗi trên các đường đã xét** chưa nhất thiết chứng minh chương trình an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa tập hành vi thực `B(P)` và diễn đạt hai phép xấp xỉ bằng quan hệ bao hàm tập hợp.
2. Chứng minh tại sao một xấp xỉ thừa đúng có thể hỗ trợ **chứng minh không có một loại lỗi**, nhưng cảnh báo vẫn có thể giả.
3. Chứng minh tại sao một xấp xỉ thiếu đáng tin có thể **cung cấp nhân chứng lỗi thật**, nhưng không tìm thấy lỗi chưa chứng minh an toàn.
4. Nhận diện **false positive**, **false negative**, trường hợp không đầy đủ và trường hợp mô hình không bảo toàn ngữ nghĩa Java.
5. Phân tích ví dụ Java về mất tương quan giữa các biến, chia cho 0, vòng lặp và taint analysis.
6. Liên hệ over/under-approximation với abstract interpretation, symbolic execution, testing, fuzzing, CFG, call graph và thư viện thiếu implementation.
7. Đánh giá phạm vi bảo đảm của kết quả trong IDE, Maven/Gradle và CI thay vì chỉ dựa vào số warning.

## 2. Tập hành vi thực của một chương trình

Gọi `P` là chương trình Java và `B(P)` là **tập hành vi cụ thể** của chương trình trong phạm vi đang xét:

~~~text
B(P) = {mọi hành vi thực sự khả dĩ của P
        với các đầu vào và môi trường nằm trong giả định}
~~~

Một hành vi có thể là **vết thực thi (execution trace)** gồm đầu vào, các nhánh được chọn, giá trị biến và heap, lời gọi, I/O, ngoại lệ và kết quả. Các vết có thể kết thúc bình thường, kết thúc bất thường hoặc chưa kết thúc.

Xét:

~~~java
static int divide(boolean enabled) {
    int denominator = enabled ? 2 : 0;
    return 12 / denominator;
}
~~~

Trong phạm vi phương thức và hai giá trị `boolean`:

- `enabled = true` tạo đường `denominator = 2`, trả về `6`.
- `enabled = false` tạo đường `denominator = 0`, ném `ArithmeticException` tại phép chia số nguyên.

Nếu chỉ ghi **giá trị trả về bình thường** là `{6}`, ta đã bỏ lỡ đường ném ngoại lệ. Vì vậy, khi nói một mô hình bao phủ hành vi, cần xác định nó đang mô hình **đường đi, trạng thái, kết quả trả về, ngoại lệ hay hiệu ứng bên ngoài**.

### 2.1. Tập hành vi lỗi

Đặt `Bad` là tập các hành vi vi phạm một thuộc tính cụ thể. Ví dụ:

- Thực hiện phép chia nguyên với mẫu số `0`.
- Dereference một tham chiếu `null`.
- Truyền chuỗi SQL ghép từ đầu vào không tin cậy tới `Statement.executeQuery`.
- Rời một phạm vi mà chưa đóng tài nguyên được caller sở hữu.

Ta có:

~~~text
Không có lỗi thuộc tính đó  ⇔  B(P) ∩ Bad = {}
Tồn tại ít nhất một lỗi      ⇔  B(P) ∩ Bad ≠ {}
~~~

`Bad` phải được định nghĩa **theo ngữ nghĩa thực và thuộc tính đang kiểm tra**. Ví dụ một phương thức cố ý ném `IllegalArgumentException` khi đầu vào không hợp lệ không tự động là “bug” nếu hành vi đó đúng hợp đồng.

### 2.2. Phạm vi của phép chứng minh

Một phân tích có thể bảo đảm đúng cho:

- Một phương thức với những tiền điều kiện xác định.
- Một module với classpath và entry point đã biết.
- Một tập rule cụ thể cho nullness, taint hoặc resource leak.

Điều đó **không tự mở rộng** thành bảo đảm mọi lỗi của toàn ứng dụng, mọi thư viện, mọi môi trường hoặc mọi luồng đồng thời đều được mô hình hóa.

## 3. Xấp xỉ thừa: không bỏ mất hành vi thật

Gọi `O(P)` là tập hành vi theo mô hình. Nó là **xấp xỉ thừa đúng** nếu:

~~~text
B(P) ⊆ O(P)
~~~

Tức mọi hành vi thực trong phạm vi đều có trong tập mô hình, dù mô hình có thể thêm những khả năng **giả**.

### 3.1. Kết luận suy ra khi kiểm tra thuộc tính

Nếu bộ phân tích có mô hình bao phủ đúng và phát hiện rằng:

~~~text
O(P) ∩ Bad = {}
~~~

thì vì `B(P) ⊆ O(P)`, chắc chắn:

~~~text
B(P) ∩ Bad = {}
~~~

Đây là nền tảng của kiểu lập luận **chứng minh vắng một lớp lỗi** bằng phân tích bảo thủ: ngay cả tập rộng hơn hành vi thực cũng không chứa đường lỗi.

Ngược lại:

~~~text
O(P) ∩ Bad ≠ {}
~~~

**không đủ để chứng minh có lỗi thật**. Phần giao có thể chỉ gồm đường giả được thêm do trừu tượng hóa.

### 3.2. Một ví dụ chỉ giữ khoảng

Giả sử tại một điểm, biến thực sự chỉ thuộc `{2,8}`, nhưng bộ phân tích khoảng lưu:

~~~text
Giá trị thực:       {2, 8}
Giá trị trừu tượng: [2, 8]
Cụ thể hóa:         {2, 3, 4, 5, 6, 7, 8}
~~~

Miền `[2,8]` bao phủ mọi giá trị thực, nhưng thêm các số từ 3 đến 7. Nó chứng minh `x != 0`, nhưng **không chứng minh `x != 5`**, dù 5 không xảy ra thật.

Xấp xỉ thừa không có nghĩa **kết quả vô dụng**; nó chọn đánh đổi một phần độ chính xác để giữ độ bao phủ và giảm chi phí phân tích.

## 4. Xấp xỉ thiếu: chỉ giữ hành vi đã xác nhận

Gọi `U(P)` là tập hành vi do một phương pháp khám phá được. Nó là **xấp xỉ thiếu đúng** nếu:

~~~text
U(P) ⊆ B(P)
~~~

Mọi vết trong `U(P)` phải **thực sự khả thi** theo ngữ nghĩa và giả định đã công bố. Nó có thể rất nhỏ: vài lần chạy test, một số đường mà fuzzer khám phá được, hoặc một đường symbolic execution đã có nhân chứng phù hợp.

Nếu:

~~~text
U(P) ∩ Bad ≠ {}
~~~

thì tồn tại một lỗi thực:

~~~text
B(P) ∩ Bad ≠ {}
~~~

Nhưng nếu:

~~~text
U(P) ∩ Bad = {}
~~~

**không thể kết luận** `B(P) ∩ Bad = {}`, vì các đường chưa khám phá vẫn có thể chứa lỗi.

### 4.1. Không nhầm “đã khám phá” với “đã chứng thực”

Nếu symbolic executor dựng được một đường chỉ khả thi do **mô hình Java sai**, đường đó có thể không thật. Ví dụ, solver dùng số nguyên toán học vô hạn trong khi Java `int` tràn số 32 bit có thể tạo kết luận SAT/UNSAT không phù hợp.

Một vết chỉ được coi là **nhân chứng lỗi đáng tin** khi đầu vào, đường đi và ngữ nghĩa được kiểm chứng, lý tưởng nhất là tái hiện bằng test hoặc bằng mô hình solver đủ chính xác.

## 5. Bảng so sánh hai hướng xấp xỉ

| Tiêu chí | Xấp xỉ thừa (over) | Xấp xỉ thiếu (under) |
| --- | --- | --- |
| Quan hệ tập hợp | `B(P) ⊆ O(P)` | `U(P) ⊆ B(P)` |
| Có thể chứa đường không thật | **Có** | **Không**, nếu được bảo đảm đúng |
| Có thể bỏ sót đường thật | **Không**, trong phạm vi bảo đảm | **Có** |
| Không thấy lỗi trong tập xét | Có thể chứng minh vắng lỗi đã định nghĩa | **Không** đủ chứng minh vắng lỗi |
| Tìm được đường vi phạm | Có thể là đường giả | Có witness thật nếu được xác nhận |
| Rủi ro nổi bật | **False positive** | **False negative** do bỏ sót đường |
| Kỹ thuật ví dụ | Abstract interpretation với xấp xỉ trên sound | Test, fuzzing, tìm đường symbolic có witness |

~~~mermaid
flowchart TD
    B["B(P): tất cả hành vi thực trong phạm vi"]
    O["O(P): xấp xỉ thừa, B(P) nằm trong O(P)"]
    U["U(P): xấp xỉ thiếu, U(P) nằm trong B(P)"]
    B -->|"được bao phủ bởi"| O
    B -->|"lấy một phần hành vi thật"| U
    O --> X{"O(P) giao Bad rỗng?"}
    X -->|Có| V["Chứng minh vắng lỗi thuộc tính, nếu mô hình sound"]
    X -->|Không| P["Có thể có lỗi hoặc cảnh báo giả"]
    U --> Y{"U(P) giao Bad khác rỗng?"}
    Y -->|Có| W["Có nhân chứng lỗi nếu trace khả thi"]
    Y -->|Không| N["Chưa tìm thấy lỗi; chưa chứng minh an toàn"]
~~~

Sơ đồ thể hiện **quan hệ bao hàm**, không phải trình tự thực thi Java.

### 5.1. Quy tắc ghi nhớ

- **Over + không thấy lỗi:** có thể chứng minh **không có lỗi** trong phạm vi thuộc tính, nếu bảo đảm bao phủ đúng.
- **Over + thấy lỗi:** **có thể có lỗi**, cần xác minh tính khả thi.
- **Under + thấy lỗi:** có thể chứng minh **tồn tại lỗi**, nếu có vết thực.
- **Under + không thấy lỗi:** **chưa kết luận được** toàn bộ chương trình an toàn.

## 6. Ví dụ Java: xấp xỉ thừa tạo false positive

Xét:

~~~java
static int safeDivision(boolean first) {
    int x;
    int y;

    if (first) {
        x = 1;
        y = 0;
    } else {
        x = 0;
        y = 1;
    }

    int denominator = x + y;
    return 100 / denominator;
}
~~~

Trong chương trình thực:

| `first` | `x` | `y` | `x+y` | Kết quả |
| --- | ---: | ---: | ---: | ---: |
| `true` | 1 | 0 | 1 | 100 |
| `false` | 0 | 1 | 1 | 100 |

Không có đường nào có mẫu số bằng 0.

### 6.1. Gộp hai biến độc lập làm mất quan hệ

Một analyzer không giữ tương quan giữa `x` và `y` có thể ghi ở điểm hợp:

~~~text
x ∈ {0, 1}
y ∈ {0, 1}
~~~

Nếu nó kết hợp mọi cặp, kết quả có thể là:

~~~text
x + y ∈ {0, 1, 2}
~~~

`0` là một **khả năng giả**: trạng thái `(x=0,y=0)` chưa từng xảy ra. Thực tế chỉ có:

~~~text
(x, y) ∈ {(1,0), (0,1)}
x + y = 1
~~~

Vì vậy cảnh báo “possible division by zero” có thể là **false positive** do **over-approximation quá rộng**.

### 6.2. Cải thiện độ chính xác

Một phân tích nhạy theo đường đi (*path-sensitive*) hoặc giữ quan hệ giữa biến có thể:

- Lưu hai cặp trạng thái riêng cho hai nhánh.
- Giữ biểu thức có điều kiện tương đương `ite(first, 1, 0)` và `ite(first, 0, 1)`.
- Dùng miền quan hệ để chứng minh `x + y == 1`.

Cần lưu ý **flow-sensitive không tự động path-sensitive**. Một công cụ vẫn có thể phân biệt trạng thái theo vị trí lệnh nhưng làm mất quan hệ giữa các biến tại điểm `join`.

Ví dụ này minh họa **một khả năng**; không phải mọi analyzer theo khoảng đều sẽ báo nhầm nếu nó có thêm tối ưu hóa nhận diện quan hệ.

## 7. Ví dụ Java: xấp xỉ thiếu bỏ sót lỗi thật

~~~java
static int calculate(boolean enabled) {
    int divisor = enabled ? 5 : 0;
    return 50 / divisor;
}
~~~

Một test chỉ dùng:

~~~java
int value = calculate(true); // 10
~~~

không gặp lỗi. Nhưng:

~~~java
calculate(false); // ArithmeticException
~~~

là đường lỗi có thật. Tập các hành vi được test với `true` nằm trong tập hành vi thực, nhưng **không bao phủ** đường `false`.

### 7.1. Giới hạn mở vòng lặp

~~~java
static int readAt(int[] data, int target) {
    int index = 0;
    while (index < target) {
        index++;
    }
    return data[index];
}
~~~

Giả sử `data` khác null, dài 3 và `target = 9`. Sau 9 lượt lặp, `index = 9` và `data[9]` gây `ArrayIndexOutOfBoundsException`.

Một symbolic executor chỉ mở vòng lặp tối đa 8 lần **chưa thể xét hết đường này** nếu không có invariant/summary bổ sung. Kết luận “không tìm thấy out-of-bounds trong 8 lượt” **không được đổi thành** “phương thức không có out-of-bounds”.

Nếu công cụ cắt ngang rồi **tự giả định vòng lặp kết thúc tại lượt thứ tám**, nó còn có thể tạo đường đi không có thật; kết quả đó không nhất thiết là under-approximation đúng. Công cụ cần ghi trạng thái **truncated/partial**, hoặc áp dụng một mô hình trừu tượng có bảo đảm riêng.

### 7.2. Nhân chứng lỗi

Một báo cáo có:

~~~text
input: data.length = 3, target = 9
trace: index = 0 -> 1 -> ... -> 9
failure: ArrayIndexOutOfBoundsException at data[9]
~~~

cùng test tái hiện được là bằng chứng tồn tại lỗi. Dù chưa xét mọi đầu vào khác, **một nhân chứng hợp lệ** đã đủ chứng minh có ít nhất một đường lỗi.

## 8. Soundness, completeness và lượng từ

Hai từ **soundness** và **completeness** đôi khi được dùng theo góc nhìn khác nhau trong tài liệu kiểm chứng và công cụ tìm bug. Cách diễn đạt tránh mơ hồ nhất là nói rõ **tập nào bao phủ tập nào**, **thuộc tính nào được xét** và **kết luận nào được bảo đảm**.

### 8.1. Bảo đảm không bỏ mất đường lỗi

Đối với việc chứng minh **không có hành vi thuộc `Bad`**, một phân tích sound theo hướng xấp xỉ thừa không được loại bỏ một hành vi thật có thể vi phạm thuộc tính. Nếu tập mô hình không chạm `Bad` thì tập thực cũng không.

Công cụ có thể báo cảnh báo dư vì các đường giả; vì vậy “sound để chứng minh an toàn” **không đồng nghĩa mọi finding đều đúng**.

### 8.2. Bảo đảm nhân chứng

Một bộ tìm lỗi có thể chỉ báo khi xây được đầu vào thực dẫn tới lỗi. Mỗi finding có chứng cứ mạnh, nhưng những đường khác **chưa chắc đã được kiểm tra**.

Công cụ như vậy giúp **tìm bug thật** nhưng có thể không bảo đảm phát hiện tất cả bug; không thể suy ngược từ “không có finding” thành “không có bug”.

### 8.3. May-analysis và must-analysis không đồng nghĩa over và under

- **May-analysis** trả lời: “Điều này **có thể** xảy ra không?”, thường hợp tập khả năng khi nối nhánh.
- **Must-analysis** trả lời: “Điều này có đúng trên **mọi** đường không?”, thường dùng giao thông tin khi hợp nhánh trong một số miền.

May/must nói về **lượng từ** của thuộc tính; over/under nói về **quan hệ giữa mô hình và hành vi thực**. Một phép phân tích must dùng phép giao **không tự động** là phương pháp chỉ kiểm tra một phần vết thực thi.

## 9. Abstract interpretation và xấp xỉ thừa

Diễn giải trừu tượng (*abstract interpretation*) dùng một **miền trừu tượng** thay cho tập trạng thái cụ thể, thường với hai phép ánh xạ:

~~~text
α: P(C) -> A        trừu tượng hóa từ tập trạng thái cụ thể
γ: A -> P(C)        cụ thể hóa một giá trị trừu tượng
~~~

Với tập trạng thái `S`, điều kiện bao phủ cơ bản:

~~~text
S ⊆ γ(α(S))
~~~

cho biết phép trừu tượng hóa có thể thêm trạng thái nhưng không loại các trạng thái trong `S`.

### 9.1. Miền khoảng và miền dấu

Với `S={-5,5}`:

~~~text
Interval domain:  α(S) = [-5,5]    (bao gồm cả 0)
Sign domain:      α(S) = {NEG,POS} (loại được 0)
~~~

Miền khoảng biểu diễn độ lớn, còn miền dấu có thể giữ thuộc tính “không bằng 0” cho tập rời rạc này. **Miền phù hợp** tùy câu hỏi kiểm tra, không có một miền luôn chính xác nhất cho mọi thuộc tính.

### 9.2. Tính đúng của hàm truyền

Một phép trừu tượng hóa ban đầu đúng vẫn có thể bị phá hỏng nếu hàm truyền mô hình sai lệnh Java:

~~~java
int x = Integer.MAX_VALUE;
int y = x + 1; // Integer.MIN_VALUE
~~~

Nếu analyzer cho rằng `POS + POS` chắc chắn ra `POS` mà không xét tràn số 32 bit, nó đã loại bỏ dấu âm thật của `y`. Kết quả không còn bao phủ hành vi Java.

Tương tự, phải mô hình phù hợp:

- Ngoại lệ tại phép chia, truy cập mảng và dereference.
- Cạnh `break`, `continue`, `return`, `throw` và `finally` trên CFG.
- Ghi/đọc heap qua alias, mảng và field.
- Gọi liên phương thức, dispatch động, thư viện thiếu bytecode hoặc JNI.
- Đồng thời, nếu thuộc tính phụ thuộc lịch thực thi giữa nhiều thread.

### 9.3. Join và widening

Tại điểm hợp CFG, một **may-analysis** thường dùng `join` để giữ thông tin từ mọi đường khả thi. Với vòng lặp, thuật toán tính điểm cố định và có thể dùng **widening** để tăng tốc hội tụ.

Widening thường **mở rộng** khoảng giá trị và có thể thêm những trạng thái không xảy ra, gây false positive. Nhưng khi được thiết kế đúng, việc mở rộng vẫn giữ được **bao phủ an toàn**.

**Hội tụ không đồng nghĩa an toàn:** solver có thể ổn định ở một kết quả quá rộng hoặc sai ngữ nghĩa. Muốn chứng minh một thuộc tính, cần cả **mô hình đúng** lẫn **quy tắc kết luận đúng**.

## 10. Testing, fuzzing và symbolic execution như tìm kiếm hành vi

Kiểm thử chạy thật chọn một tập đầu vào và quan sát những vết đã chạy. Fuzzing liên tục tạo thêm đầu vào để khám phá nhánh mới. Concolic execution kết hợp chạy cụ thể với ràng buộc ký hiệu.

Nếu mọi vết được lưu đều hợp lệ, tập đã khám phá có thể tăng:

~~~text
U0 ⊆ U1 ⊆ U2 ⊆ ... ⊆ B(P)
~~~

Nhưng không có bảo đảm rằng trong ngân sách hữu hạn, `U(P)` sẽ bằng `B(P)`.

### 10.1. Độ bao phủ không phải chứng minh vắng lỗi

Ngay cả **100% line coverage** cũng không chứng minh đã xét:

- Mọi tổ hợp nhánh trên cùng đường thực thi.
- Mọi giá trị biên, overflow và đầu vào đặc biệt.
- Mọi số lượt lặp, kích thước dữ liệu và trạng thái heap.
- Mọi lời gọi động, ngoại lệ hoặc lịch xen kẽ thread.
- Mọi khác biệt giữa cấu hình test và production.

Chỉ số coverage cho biết **phần nào được quan sát theo một thước đo**, không phải kiểm chứng đầy đủ tập hành vi.

### 10.2. SAT, UNSAT và UNKNOWN

Trong symbolic execution, điều kiện đường đi `PC` ràng buộc đầu vào cần có để tới điểm đang xét:

~~~text
SAT(PC)     : có mô hình đầu vào thỏa công thức
UNSAT(PC)   : không có đầu vào thỏa công thức đã mô hình
UNKNOWN     : solver chưa kết luận được theo điều kiện/ngân sách
~~~

`UNSAT` có thể dùng để **cắt tỉa đường không khả thi** nếu công thức đúng. `UNKNOWN` hoặc timeout **không được coi là UNSAT**; làm vậy có thể loại nhầm đường lỗi.

## 11. Một mô hình có thể không thuộc cả hai loại

Không phải công cụ nào cũng có bảo đảm `B(P) ⊆ A(P)` hoặc `A(P) ⊆ B(P)`.

Ví dụ:

~~~text
Hành vi thực:       B = {trace-1, trace-2}
Hành vi được mô hình: A = {trace-1, trace-fake}
~~~

`A` **thêm** một đường giả nhưng cũng **bỏ sót** một đường thật. Nó không phải xấp xỉ thừa hay thiếu đúng theo toàn bộ tập hành vi.

Tình huống đó có thể xảy ra khi công cụ:

- Gộp các trạng thái khác nhau và tạo tổ hợp giả.
- Đồng thời bỏ qua một implementation của interface.
- Không xét một cạnh ngoại lệ trong Java.
- Không mô hình đúng tác dụng phụ của thư viện opaque.
- Dùng một giả định số học không phù hợp Java.

**Đừng gán nhãn một kết quả là “sound” chỉ vì analyzer dùng CFG, lattice, SMT hoặc chạy đến điểm cố định.** Bảo đảm đòi hỏi quan hệ với **ngữ nghĩa thực** được thiết lập bằng chứng và giả định rõ ràng.

## 12. Phân tích Java qua thư viện và call graph

Xét:

~~~java
interface ExternalFormatter {
    String normalize(String input);
}

static void run(
        java.sql.Statement statement,
        ExternalFormatter formatter,
        String userName) throws java.sql.SQLException {

    String normalized = formatter.normalize(userName);
    String sql = "SELECT id FROM users WHERE name = '" + normalized + "'";

    try (java.sql.ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            // Đọc kết quả.
        }
    }
}
~~~

Giả sử `userName` là dữ liệu không đáng tin đến từ HTTP request. Nếu không có implementation của `normalize`, một analyzer muốn **không bỏ sót đường taint** thường phải giữ khả năng giá trị trả về vẫn phụ thuộc vào đầu vào.

Tự coi một hàm có tên `normalize` là **sanitizer an toàn cho SQL** mà không có bằng chứng sẽ có nguy cơ tạo **false negative**. Ngược lại, nếu thư viện thực sự trả một chuỗi hằng an toàn, mô hình bảo thủ “output may be tainted” có thể gây **false positive**.

### 12.1. Chữ ký không đủ để biết hành vi

Một phương thức Java trả `String` vẫn có thể:

- Trả `null`.
- Ném ngoại lệ.
- Đọc hoặc ghi heap, thay đổi trạng thái static.
- Gọi callback hoặc I/O.
- Trả chuỗi có phụ thuộc dữ liệu đầu vào.

Thiếu file `.java` không có nghĩa thư viện thiếu khả năng phân tích: JAR `.class` vẫn có bytecode. Nhưng reflection, JNI, proxy, dependency injection hoặc dịch vụ từ xa có thể khiến bộ phân tích thiếu phần hành vi thật.

Một mô hình bảo thủ phải giữ những hiệu ứng liên quan đến **thuộc tính đang kiểm tra**, không chỉ đánh dấu return là `UNKNOWN` rồi ngầm bỏ qua heap và ngoại lệ.

### 12.2. Sửa đường SQL theo hợp đồng thích hợp

~~~java
static void runSafely(
        java.sql.Connection connection,
        ExternalFormatter formatter,
        String userName) throws java.sql.SQLException {

    String normalized = formatter.normalize(userName);
    String sql = "SELECT id FROM users WHERE name = ?";

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, normalized);

        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                // Đọc kết quả.
            }
        }
    }
}
~~~

`PreparedStatement` tham số hóa **giá trị** và không nối `normalized` trực tiếp vào cú pháp SQL. Điều này giải quyết điểm nguy hiểm được minh họa nhưng không tự chứng minh toàn bộ ứng dụng an toàn về phân quyền hoặc dữ liệu nhạy cảm.

## 13. False positive và false negative: nguyên nhân và cách kiểm tra

| Tình huống | Hiện tượng | Cách kiểm tra |
| --- | --- | --- |
| Mất quan hệ giữa `x` và `y` tại điểm hợp | **False positive** có thể xuất hiện từ đường giả | Kiểm tra nhánh, điều kiện đường đi, giá trị liên quan |
| Interval/widening cho khoảng quá rộng | **False positive** do thêm giá trị | Đối chiếu guard, invariant và cận thực |
| Giới hạn unroll/call depth | **False negative** có thể xuất hiện nếu đường lỗi bị bỏ qua | Xem trạng thái truncated, mở rộng hoặc dùng invariant |
| Không resolve một call target | Có thể bỏ sót dữ liệu/ngoại lệ thật | Kiểm tra classpath, reflection, implementation |
| Tự đánh dấu hàm opaque là sanitizer | Có thể che đường taint thực | Kiểm tra contract và đúng ngữ cảnh sink |
| Mô hình sai tràn số Java | Có thể tạo cả đường giả và bỏ đường thật | Đối chiếu bit-vector 32/64 bit và test biên |
| Job bị skip/timeout hoặc cảnh báo bị lọc | “0 finding” không phản ánh việc quét đầy đủ | Kiểm tra logs, rule profile, baseline và status |

### 13.1. Một cảnh báo có thật cần điều gì?

Một finding kiểu “possible null dereference” có thể hợp lệ như **nguy cơ cần review** ngay cả khi chưa có nhân chứng. Để khẳng định **lỗi cụ thể**, cần thêm bằng chứng đường đi khả thi, hợp đồng dữ liệu, hoặc test tái hiện.

Không được dùng nguyên tắc “chưa tìm ra test gây lỗi thì cảnh báo chắc chắn sai”; ngược lại, cũng không được xem cảnh báo may-analysis là chứng cứ mọi đầu vào đều hỏng.

### 13.2. Một lần chạy không có finding cần điều gì?

Để phát biểu mức bảo đảm cao, cần xác định:

1. Rule nào được bật và thuộc tính `Bad` được định nghĩa ra sao.
2. Mô hình có bao phủ mọi đường có liên quan không.
3. Source/bytecode, dependency và classpath có đầy đủ không.
4. Có timeout, suppression, baseline hoặc đường chưa khám phá không.
5. Các giả định về Java, runtime và concurrency có phù hợp hệ thống không.

Nếu chưa biết những điều đó, câu diễn đạt phù hợp là **“không phát hiện vấn đề theo phạm vi và cấu hình lần phân tích này”**, không phải **“đã chứng minh không còn lỗi”**.

## 14. Đọc báo cáo IDE, build và CI

Hai báo cáo minh họa:

~~~text
Report A:
Rule: possible-division-by-zero
Method: safeDivision
Abstract denominator: {0,1,2}
Path feasibility: not established
Status: completed
~~~

~~~text
Report B:
Rule: array-index-out-of-bounds
Witness: data.length = 3, target = 9
Trace: index = 0 -> ... -> 9 -> data[9]
Other paths: truncated by budget
Status: partial
~~~

**Report A** là cảnh báo dựa trên tập giá trị **có thể** trong mô hình. Đường có mẫu số 0 có thể là giả; cần xét tương quan giữa biến và tính khả thi của đường.

**Report B** có thể cung cấp một lỗi thật nếu witness tái hiện được, dù nhiều đường khác **chưa được phân tích**. Một số đường chưa xét không làm mất giá trị của **nhân chứng đã xác nhận**, nhưng cấm kết luận **đã bao phủ tất cả lỗi**.

### 14.1. Trạng thái phân tích phải được diễn đạt đúng

| Trạng thái | Cách diễn đạt phù hợp |
| --- | --- |
| Hoàn tất, sound với rule và phạm vi xác định, không tìm thấy `Bad` | Không có vi phạm **thuộc tính đó** theo giả định được bảo đảm |
| Hoàn tất nhưng rule chỉ nhận diện một tập mẫu/đường | Không phát hiện lỗi trong khả năng và cấu hình rule |
| Partial/truncated/timeout | Chưa hoàn tất; không thể suy vắng lỗi |
| Có nhân chứng đã tái hiện | Có ít nhất một lỗi thực trong điều kiện đã tái hiện |
| Có đường vi phạm trong over-approximation | Có nguy cơ; cần xác minh đường đó khả thi |
| Dependency/call target không có mô hình phù hợp | Bảo đảm có thể không bao phủ hành vi ngoài mô hình |

Trong Maven/Gradle/CI, một job `PASS` chỉ là trạng thái **đạt điều kiện gating đã cấu hình**. Nếu scanner bị bỏ qua hoặc chỉ quét một phần mã, `PASS` không biến báo cáo thành chứng minh hình thức.

## 15. Ví dụ kết hợp: guard mảng và kết luận đúng phạm vi

~~~java
static int readChecked(int[] values, int index) {
    if (values == null) {
        throw new IllegalArgumentException("values");
    }
    if (index < 0 || index >= values.length) {
        return -1;
    }
    return values[index];
}
~~~

Thuộc tính muốn chứng minh: **không có dereference null hoặc truy cập ngoài biên tại biểu thức `values[index]`**, với điều khiển đã tới biểu thức đó.

Phân tích CFG có lọc điều kiện có thể suy:

~~~text
values != null
0 <= index < values.length
~~~

Nếu ngữ nghĩa được mô hình đúng, đây là **bằng chứng an toàn tại đúng lệnh** đối với hai lỗi đang kiểm tra.

Các test như `readChecked(new int[]{4,5}, 1)` chỉ xác nhận **một đường**. Chúng không tự chứng minh mọi đầu vào an toàn.

Thử `readChecked(null, 0)` sẽ ném `IllegalArgumentException` **theo thiết kế**; không phải dereference null tại biểu thức cần kiểm tra. Thử `readChecked(new int[]{4,5}, 9)` trả `-1`; một trace mà analyzer cho rằng đã truy cập `values[9]` là đường giả nếu bỏ qua điều kiện guard.

Ví dụ này nhấn mạnh: **hãy xác định lỗi tại vị trí và thuộc tính cụ thể**, không đánh đồng mọi exception hoặc mọi cảnh báo với cùng một vấn đề.

## 16. Bài tập thực hành

### Bài A — Kiểm tra bao hàm

Cho:

~~~text
B = {a, b}
O = {a, b, c}
U = {a}
~~~

**Câu hỏi:** Tập nào là over, tập nào là under? Nếu `Bad={c}`, suy ra điều gì? Nếu `Bad={b}`, under có thấy lỗi không?

**Đáp án:** `B⊆O` nên `O` là over; `U⊆B` nên `U` là under. Với `Bad={c}`, `O` có cảnh báo nhưng `B` không có hành vi lỗi: đây là false positive. Với `Bad={b}`, hành vi lỗi thật bị `U` bỏ sót, vì vậy `U∩Bad={}` dù `B∩Bad≠{}`.

### Bài B — Kết luận nào hợp lệ?

Một bộ phân tích có bảo đảm `B(P)⊆O(P)` cho lỗi chia nguyên cho 0, và `O(P)∩Bad={}`.

**Đáp án:** Có thể kết luận không có đường chia nguyên cho 0 **trong phạm vi và giả định đã kiểm chứng**. Không suy ra ứng dụng không có SQL injection, deadlock hoặc mọi loại lỗi khác.

### Bài C — Mất tương quan

~~~java
static int result(boolean flag) {
    int a = flag ? 2 : 0;
    int b = flag ? 0 : 2;
    return 10 / (a + b);
}
~~~

**Câu hỏi:** Mẫu số thật bằng bao nhiêu? Một analyzer lưu riêng `a,b∈{0,2}` có thể báo điều gì?

**Đáp án:** `a+b=2` trên mọi đường, nên trả `5`. Tích Descartes của hai tập độc lập tạo tổng `{0,2,4}`, gồm `0` giả, có thể phát cảnh báo chia cho 0 sai.

### Bài D — Kết quả test và đường chưa khảo sát

~~~java
static int risky(boolean enabled) {
    return 10 / (enabled ? 2 : 0);
}
~~~

**Câu hỏi:** Test `risky(true)` pass có chứng minh phương thức an toàn không?

**Đáp án:** Không. `risky(false)` ném `ArithmeticException`. Một đường được test là tập con hành vi thực; không phát hiện lỗi ở đường đó không loại được đường khác.

### Bài E — Bẫy số nguyên Java

~~~java
static boolean unexpected(int x) {
    return x > 0 && x + 1 < 0;
}
~~~

**Câu hỏi:** Có giá trị `x` khiến phương thức trả `true` không? Mô hình số nguyên vô hạn ảnh hưởng ra sao?

**Đáp án:** `x = Integer.MAX_VALUE` làm `x+1` tràn thành `Integer.MIN_VALUE`, nên trả `true`. Mô hình toán học vô hạn sẽ loại đường này, tạo **xấp xỉ thiếu hành vi thực** nếu được dùng để suy luận dấu của `int` Java.

### Bài F — Báo cáo chưa hoàn tất

~~~text
Warnings displayed: 0
Files analyzed: 73/100
4 methods: solver timeout
External plugin methods: unresolved
~~~

**Câu hỏi:** Có thể công bố toàn bộ ứng dụng được chứng minh an toàn không?

**Đáp án:** Không. Cần nêu rõ kết quả **chưa đầy đủ**, kiểm tra 27 file chưa quét, các method timeout và mô hình plugin; sau đó phân tích lại. Dù hoàn tất, kết luận vẫn phải gắn với rule và phạm vi xác định.

### Bài G — Witness đáng tin

Một symbolic executor tìm được đầu vào khiến phép chia nguyên ném `ArithmeticException`, và test Java tái hiện đúng tại cùng lệnh. Công cụ chưa duyệt hết các đường khác.

**Câu hỏi:** Có thể tuyên bố đã tìm thấy lỗi không? Có thể tuyên bố đã tìm thấy mọi lỗi không?

**Đáp án:** Có thể nói **tồn tại lỗi** trên đầu vào đã xác minh. Không thể nói đã tìm hết lỗi; những đường chưa xét còn có thể chứa vấn đề khác.

### Bài H — Chọn chiến lược cho CI

Mục tiêu là vừa sàng lọc nguy cơ nullness trên nhiều module, vừa có bằng chứng cụ thể để developer sửa lỗi.

**Gợi ý:** Dùng phân tích nullness bảo thủ để bao phủ đường có thể gây null dereference, rồi dùng path feasibility, test hoặc symbolic execution để xác minh các finding quan trọng. Khi không tìm được witness, **không tự đánh dấu cảnh báo là sai**; khi hết ngân sách, ghi rõ phần chưa khám phá.

## 17. Ghi nhớ

- **Xấp xỉ thừa:** `B(P)⊆O(P)`, có thể thêm hành vi giả nhưng không bỏ hành vi thật trong phạm vi bảo đảm; `O∩Bad={}` có thể chứng minh không có lỗi thuộc tính đó.
- **Xấp xỉ thiếu:** `U(P)⊆B(P)`, chứa những hành vi thật đã xác nhận; `U∩Bad≠{}` có thể chứng minh có lỗi, nhưng `U∩Bad={}` không chứng minh không lỗi.
- **False positive** thường phát sinh khi tập mô hình quá rộng; **false negative** thường phát sinh khi bỏ sót đường thật, rule không bao phủ hoặc mô hình sai.
- Không phải mọi kết quả phân tích đều là over/under **sound**: một mô hình có thể vừa thêm đường giả vừa bỏ đường thật.
- **Soundness phụ thuộc thuộc tính và giả định**, bao gồm ngữ nghĩa `int` Java, CFG, call graph, alias/heap, ngoại lệ, thư viện, môi trường và đồng thời.
- Khi đọc báo cáo **IDE, build và CI**, phân biệt nguy cơ với nhân chứng, kết quả hoàn tất với timeout và “0 cảnh báo” với một chứng minh có phạm vi rõ ràng.
