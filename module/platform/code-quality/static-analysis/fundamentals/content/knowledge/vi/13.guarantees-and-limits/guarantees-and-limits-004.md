# Vì sao phân tích tổng quát phải chấp nhận xấp xỉ hoặc giới hạn

## 1. Câu hỏi cốt lõi: tại sao không viết một bộ phân tích luôn đúng và luôn đầy đủ?

Trong một dự án Java, ta muốn công cụ phân tích tĩnh trả lời những câu hỏi như: "Có đầu vào nào làm ném `NullPointerException`?", "Mọi chỉ số mảng đều hợp lệ chứ?", "Dữ liệu không tin cậy có đi tới câu SQL động không?", hoặc "Có đường thực thi nào không kết thúc?". Lý tưởng là công cụ **tự động, luôn dừng, không báo sai và không bỏ sót lỗi**. Nhưng với chương trình tổng quát, các yêu cầu ấy không thể đồng thời được bảo đảm cho mọi thuộc tính hành vi không tầm thường.

Do đó, các công cụ thực tế phải đưa ra **đánh đổi có chủ đích**: xấp xỉ tập trạng thái có thể xảy ra, giới hạn số đường và độ sâu phân tích, dùng hợp đồng thư viện, hoặc chỉ cam kết phát hiện một số loại lỗi trong một phạm vi xác định. Bài **Vì sao phân tích tổng quát phải chấp nhận xấp xỉ hoặc giới hạn** thuộc chương **Bảo đảm và giới hạn** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Hiểu đánh đổi giúp đọc đúng cảnh báo từ bộ phân tích mã nguồn và bytecode Java, đánh giá false positive/false negative và sử dụng kết quả khi đưa công cụ vào IDE, build, CI.

**Mục tiêu:** sau bài này, bạn có thể giải thích nguồn gốc của giới hạn lý thuyết và thực tế; phân biệt tính đúng đắn (*soundness*), tính đầy đủ (*completeness*) và độ chính xác (*precision*) theo từng mục tiêu; nhận biết xấp xỉ bao trên/bao dưới, kết quả chưa biết, giới hạn tài nguyên và cách đánh giá mức bảo đảm của một báo cáo.

Một cách nhìn khái quát:

```mermaid
flowchart TD
    A["Chương trình Java và thuộc tính cần kiểm tra"] --> B{"Có thể xét chính xác mọi hành vi?"}
    B -- "Không với trường hợp tổng quát" --> C["Chọn mô hình và phạm vi"]
    C --> D["Xấp xỉ bao trên để ưu tiên không bỏ sót"]
    C --> E["Khám phá hữu hạn để ưu tiên bằng chứng lỗi"]
    C --> F["Phân tích có giới hạn, có kết quả chưa biết"]
    D --> G["Cảnh báo có thể dư"]
    E --> H["Có thể chưa thấy lỗi khác"]
    F --> I["Phải ghi rõ độ bao phủ và giả định"]
```

## 2. Giới hạn lý thuyết: bài toán dừng và thuộc tính hành vi tổng quát

### 2.1. Bài toán dừng (*halting problem*)

Đối với các mô hình lập trình đủ sức biểu đạt tính toán tổng quát, không tồn tại thuật toán có thể **luôn kết thúc và quyết định chính xác** liệu một chương trình bất kỳ với đầu vào bất kỳ có dừng hay không. Đây là kết quả bất khả quyết kinh điển của bài toán dừng.

Hãy tưởng tượng một bộ phân tích có thể, trong hữu hạn thời gian và không bao giờ sai, xác định **một dòng lỗi cụ thể có được thực thi hay không** với mọi chương trình Java tổng quát. Ta có thể xây chương trình chỉ thực thi dòng lỗi đó **sau khi một phép tính tùy ý hoàn thành**. Khi ấy, bộ phân tích sẽ gián tiếp quyết định phép tính tùy ý có dừng hay không — trái với kết quả bất khả quyết. Lập luận áp dụng cho mô hình chương trình có khả năng tính toán không bị chặn theo nghĩa lý thuyết; tài nguyên JVM vật lý hữu hạn hoặc những phân lớp chương trình bị giới hạn có thể làm một số bài toán cụ thể trở nên quyết định được.

Minh họa dạng giả mã Java:

```java
static void target() {
    simulateArbitraryComputation(); // Có thể dừng hoặc chạy mãi
    String text = null;
    System.out.println(text.length()); // Chỉ đến đây nếu phép tính trước kết thúc bình thường
}
```

`simulateArbitraryComputation()` là **hàm giả định đại diện một phép tính bất kỳ**, không phải lời gọi Java có sẵn. Nếu bỏ qua lỗi phụ như hết bộ nhớ/ngoại lệ và xét mô hình chuẩn đã nêu, việc quyết định dòng `text.length()` có tới được hay không sẽ cho biết phép tính trước đó có kết thúc. Bởi vậy, không thể kỳ vọng một quy tắc tổng quát luôn chứng minh chính xác khả năng tới được của mọi dòng code.

### 2.2. Không phải mọi câu hỏi về code đều bất khả quyết

Kết luận trên **không** có nghĩa mọi phân tích đều bất khả thi. Nhiều câu hỏi hữu hạn hoặc được giới hạn có thuật toán chính xác:

- Kiểm tra cú pháp Java, phân giải tên/kiểu theo ngôn ngữ và các quy tắc reachability được Java quy định tại thời điểm biên dịch.
- Kiểm tra đường đi từ entry đến một nút trong một **CFG hữu hạn đã xây dựng**, nếu chỉ hỏi về kết nối cạnh đồ thị, không hỏi điều kiện chạy thực.
- Tính một phân tích bitset hữu hạn như **reaching definitions** trên CFG đã biết bằng thuật toán worklist, theo ngữ nghĩa và phạm vi của bài toán bitset đó.
- Kiểm tra hết một **không gian trạng thái hữu hạn đã chặn rõ**, chẳng hạn vòng lặp mở tối đa `k` lượt, trong một mô hình đủ nhỏ.

Nhưng **"đã duyệt hết CFG" không đồng nghĩa "đã xét hết mọi lần chạy Java"**. CFG biểu diễn cạnh có thể theo điều khiển; điều kiện nhánh, heap, tác dụng phụ, số vòng lặp và những lớp được nạp lúc chạy mới quyết định tính khả thi thực tế.

### 2.3. Cần nói rõ thuộc tính và phạm vi

Câu "công cụ chứng minh code an toàn" quá rộng. Một phát biểu kiểm chứng có ý nghĩa hơn là: **"Trong các điểm vào, lớp, thư viện và các giả định đầu vào đã mô hình hóa, phân tích đã chứng minh không có phép dereference của tham chiếu có thể `null` tại những vị trí thuộc rule R"**.

Không thể lấy một kết quả về **nullness** để suy ra chương trình không có **SQL injection**, không có **data race**, không có **lỗi ở native** hoặc sẽ **không bao giờ treo**. Các thuộc tính khác nhau yêu cầu mô hình và loại chứng minh khác nhau.

## 3. Soundness, completeness và precision phải gắn với câu hỏi đang hỏi

### 3.1. Khi mục tiêu là **không bỏ sót lỗi có thể xảy ra**

Giả sử có tập `B` gồm **mọi lỗi thực sự khả thi** thuộc một loại và phạm vi đã định; công cụ báo tập `R` gồm các vị trí/đường nghi lỗi. Với cách dùng **may-analysis** (phân tích những gì *có thể* xảy ra), ta thường muốn:

```text
Không bỏ sót lỗi trong phạm vi: B ⊆ R    (nếu so sánh theo cùng đơn vị báo lỗi)
Không báo sai:              R ⊆ B
Vừa không bỏ sót vừa không báo sai: R = B
```

Để so sánh thực tế, phải thống nhất **đơn vị**: `B` và `R` đều là vị trí lỗi, cặp vị trí–ngữ cảnh hoặc những sự kiện cùng định nghĩa; không được so sánh trực tiếp một tập *đường chạy* với một tập *thông điệp cảnh báo*. Nếu thuật toán bao trên là sound đối với lỗi đang xét, nó tìm ra mọi khả năng lỗi trong **mô hình**, nhưng có thể báo cả trường hợp không xảy ra: đó là **false positive**.

### 3.2. "Sound" có thể được dùng theo hai hướng

Trong lý thuyết chương trình, **soundness** luôn cần đi kèm **mệnh đề được bảo đảm**:

| Mục tiêu phân tích | Bảo đảm sound có dạng | Rủi ro còn lại |
| --- | --- | --- |
| **Chứng minh an toàn** | Khi bộ phân tích kết luận `SAFE`, thuộc tính an toàn đúng trong phạm vi mô hình. | Nhiều trường hợp an toàn có thể bị trả `UNKNOWN` hoặc báo cảnh báo vì chưa chứng minh được. |
| **Chứng minh có lỗi bằng witness** | Khi bộ phân tích kết luận `BUG` kèm witness đã xác thực, lỗi thực sự có thể xảy ra. | Nhiều lỗi khác có thể chưa được tìm thấy. |
| **May-analysis bao trên** | Mọi trạng thái có thể chạy đều được bao bởi trạng thái trừu tượng. | Có thể sinh cảnh báo giả khi xấp xỉ chứa cả trạng thái không thể xảy ra. |

Trong tài liệu công cụ, các từ *sound* và *complete* đôi khi dùng theo quy ước khác nhau (ví dụ sound bug reports hoặc sound safety proof). Vì vậy, **không nên suy từ tên gọi để kết luận công cụ "không bỏ sót" hay "không báo sai"**. Hãy đọc chính xác mệnh đề mà công cụ bảo đảm.

### 3.3. Ma trận kết quả thực tế

| Kết quả công cụ | Thực tế có lỗi | Thực tế không có lỗi |
| --- | --- | --- |
| **Báo lỗi** | True positive | False positive |
| **Không báo lỗi** | False negative | True negative |

Bảng này chỉ có ý nghĩa khi đã xác định **phạm vi kiểm thử, loại lỗi, cấu hình và tiêu chí coi một kết quả là báo lỗi**. Nhiều bộ phân tích có thêm kết quả **`UNKNOWN`/`INCOMPLETE`**; không nên nhét chúng vào ô "không báo lỗi" rồi tự kết luận true negative.

### 3.4. Precision khác với correctness

**Độ chính xác của xấp xỉ (*precision*)** cho biết bộ phân tích phân biệt được bao nhiêu trạng thái khác nhau. Miền khoảng `[0, 10]` kém chính xác hơn tập `{0, 2, 10}` nếu những giá trị còn lại không thể xảy ra; nhưng vẫn có thể là **xấp xỉ bao trên đúng**. Một thuật toán chọn miền thô không nhất thiết **sai về soundness**; nó chỉ có thể tạo thêm cảnh báo. Ngược lại, một mô hình cực sắc nhưng loại mất đường có thật có thể **không sound** cho mục tiêu chứng minh an toàn.

## 4. Hai chiến lược cốt lõi: xấp xỉ bao trên và bao dưới

### 4.1. Tập trạng thái cụ thể và kết quả phân tích

Gọi `Reach` là tập trạng thái có thể tới trong chương trình được mô hình hóa. Vì việc xác định chính xác `Reach` thường quá khó, công cụ có thể tính một biểu diễn khác:

```text
Over-approximation:  Reach ⊆ ApproxAbove
Under-approximation:  ApproxBelow ⊆ Reach

                         ApproxAbove
                       /             \
                 Reach (thật)          trạng thái giả
                       
                 ApproxBelow ⊆ Reach
```

Đây là quan hệ **trên tập trạng thái**; không phải mọi bộ phân tích giữ tập trạng thái tường minh. Nó có thể dùng interval, nullness, bitset, công thức logic, summary phương thức hoặc các kiểu abstract domain khác.

### 4.2. Xấp xỉ bao trên (*over-approximation*)

Mục tiêu là **không làm mất trạng thái thật** thuộc phạm vi phân tích. Nếu mọi trạng thái thật được bao lại, và vùng xấp xỉ **không giao với điều kiện lỗi**, ta có thể chứng minh không có lỗi ấy trong phạm vi mô hình.

```text
Reach ⊆ ApproxAbove
ApproxAbove ∩ Bad = ∅
-----------------------
Reach ∩ Bad = ∅
```

Nếu `ApproxAbove ∩ Bad` **không rỗng**, chưa chắc lỗi thực sự tồn tại: giao ấy có thể chỉ nằm trong **trạng thái giả** do xấp xỉ. Khi đó cảnh báo nên được hiểu là *potential issue* hoặc *not proved safe* tùy ngôn ngữ công cụ, không phải bằng chứng đã có một lần chạy lỗi.

### 4.3. Xấp xỉ bao dưới (*under-approximation*)

Mục tiêu là tìm **những đường/chứng cứ chắc chắn nằm trong hành vi thật**. Ví dụ một công cụ khám phá được đầu vào `x = 0` để thực thi tới `100 / x`. Nếu đầu vào và đường thực thi được xác nhận trên chương trình, đó là bằng chứng lỗi thật, dù những đường khác chưa được duyệt.

```text
VerifiedWitnesses ⊆ Reach
VerifiedWitnesses ∩ Bad ≠ ∅
--------------------------
Reach ∩ Bad ≠ ∅
```

Nhưng việc **chưa thấy witness** không suy ra `Reach ∩ Bad = ∅`. Khám phá hữu hạn, fuzzing hoặc thực thi ký hiệu có giới hạn có thể để lại lỗi chưa được thăm. Thậm chí nghiệm `SAT` của mô hình symbolic chỉ chứng minh **công thức mô hình thỏa được**; cần xác thực ngữ nghĩa Java và những giả định môi trường trước khi coi nó là witness thật.

### 4.4. Một hệ thống có thể kết hợp cả hai

Các bộ phân tích hiện đại có thể dùng **xấp xỉ bao trên** để nhanh chóng loại đường chắc chắn an toàn, sau đó dùng **symbolic execution, SMT hoặc kiểm thử** để tìm witness và xác minh cảnh báo. Nếu phần xác minh không kết luận, công cụ có thể giữ nhãn `POTENTIAL` hoặc `UNKNOWN`. Đó không phải mâu thuẫn: các kỹ thuật cung cấp **những loại bằng chứng khác nhau**.

| Chiến lược | Hỗ trợ kết luận an toàn? | Hỗ trợ kết luận có lỗi? |
| --- | --- | --- |
| Bao trên sound, không giao `Bad` | Có, trong phạm vi mô hình | Giao `Bad` chỉ là khả năng, chưa đủ chứng minh |
| Bao dưới có witness thật | Không chứng minh vắng mặt mọi lỗi | Có, với đường và lỗi được xác thực |
| Khám phá có giới hạn, còn trạng thái chưa xét | Không thể kết luận an toàn toàn cục | Có thể đã có witness cho một số lỗi |
| Phân tích chính xác trên mô hình hữu hạn, đã duyệt hết | Có thể, cho thuộc tính và mô hình đó | Có thể, nếu tìm được đường lỗi |

## 5. Vì sao xấp xỉ sinh false positive: ví dụ Java có tương quan giữa biến

Xét phương thức:

```java
static int readWhenEnabled(boolean enabled) {
    String text;
    int mode;

    if (enabled) {
        text = "ready";
        mode = 1;
    } else {
        text = null;
        mode = 0;
    }

    if (mode == 1) {
        return text.length();
    }
    return 0;
}
```

Trong mọi lần chạy thực tế, nếu `mode == 1` thì `enabled == true`, và `text` đã được gán chuỗi `"ready"`. Khi `enabled == false`, `text == null` nhưng `mode == 0`, nên dòng `text.length()` **không chạy**.

Một bộ phân tích **không giữ tương quan giữa hai biến** có thể join hai nhánh thành:

```text
text = MaybeNull
mode = [0, 1]
```

Khi lọc theo `mode == 1`, nó thu hẹp được `mode = [1, 1]`, nhưng **không tự suy ra `text != null`**. Tổ hợp `mode == 1 && text == null` nằm trong xấp xỉ nhưng **không thuộc tập trạng thái chạy thật** của phương thức. Vì thế, cảnh báo NPE ở `text.length()` có thể là **false positive**.

```mermaid
flowchart TD
    A["Entry: enabled không biết"] --> B{"enabled?"}
    B -- "true" --> C["text = NonNull; mode = 1"]
    B -- "false" --> D["text = Null; mode = 0"]
    C --> E["Join: text = MaybeNull; mode = [0,1]"]
    D --> E
    E --> F{"mode == 1?"}
    F -- "true, trong mô hình thô" --> G["text.length(): có thể bị cảnh báo"]
    F -- "false" --> H["return 0"]
```

Sơ đồ thể hiện **trạng thái analyzer thô**; nó không chứng minh có đường thật tới `text.length()` với `text == null`. Phân tích nhạy đường đi, *trace partitioning* hoặc miền quan hệ có thể giữ ràng buộc `mode == 1 ⇒ text != null`, từ đó loại cảnh báo. Đổi lại, phân tích phải lưu nhiều thông tin hơn.

### 5.1. Không nhầm false positive với dead store

```java
static int overwritten() {
    int x = 1;
    x = 2;
    return x;
}
```

Ở ví dụ này, `x = 1` **được thực thi** nhưng giá trị ghi bị đè trước khi được dùng: đây là *dead store*, không phải đường không khả thi. Phân tích cần xác định đúng **thuộc tính**: liveness khác reachability; một cảnh báo dead store không phải false positive chỉ vì dòng gán vẫn chạy.

### 5.2. Đường CFG tồn tại chưa chắc khả thi

```java
static void unreachableByCondition(int value) {
    if (value > 100) {
        if (value < 0) {
            System.out.println("impossible");
        }
    }
}
```

CFG cơ bản có hai cạnh đúng dẫn đến `println`, nhưng điều kiện đường `value > 100 && value < 0` **không thể thỏa** trên cùng giá trị `int`. Phân tích chỉ duyệt cạnh CFG có thể nói khối tới được theo đồ thị; phân tích có xét giá trị có thể chứng minh đường đó **không khả thi**. Việc hiểu rõ hai mức kết luận giúp giải thích vì sao một công cụ báo "unreachable condition" còn công cụ khác không báo.

## 6. Diễn giải trừu tượng: giới hạn miền giá trị để tính được

Thay vì giữ mọi giá trị cụ thể, **diễn giải trừu tượng (abstract interpretation)** dùng một **miền trừu tượng** cô đọng chúng. Ví dụ, một biến `int` được biểu diễn bằng **khoảng giá trị (interval)**, còn tham chiếu được biểu diễn bằng `Null`, `NonNull` hoặc `MaybeNull`.

### 6.1. Khoảng giá trị mất độ chính xác có kiểm soát

```java
static int choose(boolean flag) {
    int x = flag ? 2 : 8;
    return x;
}
```

Giá trị thực tế của `x` chỉ thuộc `{2, 8}`. Sau khi join, miền khoảng đơn biểu diễn `x ∈ [2, 8]`, **bao cả `5`** dù `5` không phải giá trị có thể trả về. Nếu sau đó có `if (x == 5)`, miền khoảng này không tự chứng minh nhánh không khả thi. Một miền tập giá trị rời rạc `{2, 8}` chính xác hơn nhưng có thể tốn nhiều bộ nhớ và chi phí xử lý trên chương trình lớn.

Các phép toán của miền trừu tượng cần bảo toàn tính bao trên. Ví dụ, trên **số nguyên toán học**:

```text
[1, 3] ⊔ [8, 10] = [1, 10]
[0, 10] ∩ [4, 20] = [4, 10]
```

`⊔` là phép **join** bao hai tập giá trị. Khi lọc theo điều kiện, phép giao có thể **thu hẹp** trạng thái. Dùng một miền càng rẻ thường càng mất nhiều quan hệ giữa biến; dùng miền càng tinh vi không bảo đảm hiệu quả cho mọi loại bug.

### 6.2. Kiểu `int` Java không phải số nguyên toán học vô hạn

```java
static boolean grows(int x) {
    return x + 1 > x;
}
```

Nếu coi `x` là số nguyên toán học, phép so sánh luôn đúng. Nhưng với `x == Integer.MAX_VALUE`, phép cộng `int` Java tràn thành `Integer.MIN_VALUE` và biểu thức trả `false`. Một mô hình **sai về overflow** có thể loại nhầm nhánh `false`, gây **bỏ sót lỗi**, ngay cả khi các phép toán trên miền trừu tượng nhìn có vẻ chính xác.

Vì thế, bảo đảm soundness phải xét **ngữ nghĩa Java/JVM thực**: độ rộng số nguyên, cast, phép toán chia, null, thứ tự đánh giá, ngoại lệ và các đặc tính runtime liên quan. Không thể lấy chứng minh trên số nguyên vô hạn rồi tự động suy ra kết luận cho mọi biểu thức `int` Java.

### 6.3. Từ vòng lặp tới điểm cố định (*fixed point*)

```java
static int countUp(int limit) {
    int i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

Để phân tích mọi lượt vòng, công cụ thường giải hệ phương trình dữ liệu trên CFG bằng **worklist**: lấy trạng thái đầu vào nút, áp dụng transfer function, join trạng thái từ các tiền nhiệm, đưa nút vào danh sách công việc nếu kết quả thay đổi. Nó dừng khi các phép cập nhật **không còn thay đổi kết quả** trong miền đã chọn.

Trên khoảng số nguyên toán học, chuỗi có thể tăng như `[0,0]`, `[0,1]`, `[0,2]`, ... không có điểm dừng hữu hạn nếu chưa đặt cận. **Widening** nới xấp xỉ để thúc đẩy hội tụ, chẳng hạn theo một quy tắc minh họa:

```text
Trước widening: [0,0]
Sau một bước:   [0,1]
Widening:       [0,+∞]  // cận trên chưa biết trong miền trừu tượng
```

`+∞` là ký hiệu của biểu diễn trừu tượng, **không phải một giá trị `int` của Java**. *Narrowing* có thể giúp thu hẹp một phần xấp xỉ sau widening. Việc sử dụng widening không có nghĩa kết quả là tập trạng thái chính xác nhất; nó ưu tiên đạt kết quả ổn định và không bỏ mất khả năng thật khi được thiết kế đúng.

### 6.4. Hội tụ không đồng nghĩa chứng minh đúng mọi lỗi

Một thuật toán worklist có thể đạt **fixed point** của một miền trừu tượng rất thô. Ví dụ, trạng thái `text = MaybeNull` không thay đổi nữa nhưng vẫn chưa đủ để quyết định liệu một phép dereference ở đường cụ thể có an toàn không. **Đã hội tụ** nghĩa là đã giải ổn định theo **mô hình và miền được dùng**, không phải đã đạt tới sự hiểu biết hoàn chỉnh về hành vi runtime.

## 7. Chi phí thực tế: bùng nổ đường đi và độ khó solver

### 7.1. Số đường có thể tăng theo hàm mũ

```java
static int score(boolean a, boolean b, boolean c) {
    int result = 0;
    if (a) result += 1;
    if (b) result += 2;
    if (c) result += 4;
    return result;
}
```

Ba điều kiện độc lập tạo tám tổ hợp đường nếu giữ riêng mọi lựa chọn. Tổng quát, với `k` điều kiện boolean độc lập mà cả hai cạnh đều khả thi, số tổ hợp có thể đạt **`2^k`**. Hai mươi nhánh tương đương có đến **1.048.576** tổ hợp. Vòng lặp, đệ quy, ngoại lệ, phân giải đa hình và dữ liệu heap còn làm số trạng thái tăng.

Đây là lý do **path sensitivity tuyệt đối** có thể rất đắt. Một công cụ phải chọn giữa việc giữ nhiều trạng thái (giảm cảnh báo giả) và gộp/giới hạn chúng (nhanh hơn nhưng có thể mất thông tin).

### 7.2. SMT không phải phép màu giải được mọi truy vấn trong thời gian cố định

Một bộ giải **SAT/SMT** có thể kiểm tra tính khả thi của điều kiện đường đi. Nhưng công thức trên bit-vector, mảng, chuỗi, phép nhân, heap tượng trưng và các lý thuyết kết hợp có độ khó khác nhau. Một số truy vấn rất nhỏ về số dòng vẫn tốn thời gian; một số truy vấn dài lại rút gọn nhanh. Solver có thể trả `SAT`, `UNSAT` hoặc **`UNKNOWN`/timeout** (tùy solver và lý thuyết).

| Kết quả | Ý nghĩa đúng | Không được suy ra |
| --- | --- | --- |
| `SAT` | Công thức trong mô hình có nghiệm; có thể lấy model/witness ứng viên. | Không tự chứng minh một đường chạy JVM thật nếu mô hình còn thiếu. |
| `UNSAT` | Công thức không có nghiệm trong mô hình. | Không suy ra mọi đường khác đều an toàn. |
| `UNKNOWN` | Chưa phân loại được nghiệm. | Không được xem là `UNSAT` hoặc `SAT` một cách tùy tiện. |
| Hết tổng thời gian | Phần tìm kiếm chưa hoàn tất theo ngân sách. | Không được hiểu là đã duyệt hết hành vi. |

Những công cụ khác nhau có thể xử lý `UNKNOWN` khác nhau: tiếp tục bằng xấp xỉ bảo thủ, bỏ đường, hoặc báo phân tích chưa đầy đủ. Chính **chính sách** ấy quyết định nguy cơ false positive/false negative, chứ không chỉ cái tên symbolic execution.

### 7.3. Cần hiểu đúng các con số coverage

**Statement coverage** cho biết câu lệnh/nút nào đã được thăm trong phạm vi đo; **branch coverage** đo các cạnh/quyết định nhánh; **path coverage** liên quan đến chuỗi lựa chọn, thường chỉ xác định hữu hạn khi có giới hạn đường đi. Một công cụ có thể báo 100% statement coverage mà vẫn chưa xét tổ hợp trạng thái hiếm gây lỗi. Với vòng lặp không có cận trước, không nên mô tả "đã kiểm tra 100% mọi đường" nếu không có một chứng minh/tóm tắt thay thế liệt kê đường.

## 8. Giới hạn tài nguyên: một kết quả hữu hạn không luôn là chứng minh đầy đủ

Các công cụ phải phân bổ thời gian, bộ nhớ và công suất bộ giải. Một **budget** có thể giới hạn những đại lượng khác nhau:

| Giới hạn | Ý nghĩa thường gặp | Loại tình huống có thể bị bỏ sót |
| --- | --- | --- |
| **Wall-clock timeout** | Dừng phân tích sau một khoảng thời gian. | Mọi trạng thái còn chờ ở thời điểm dừng. |
| **Loop unrolling** | Mở thân vòng lặp nhiều nhất `k` lần trên một đường. | Lỗi chỉ xảy ra ở lượt `k+1` hoặc sâu hơn. |
| **Path/step depth** | Dừng mở rộng sau một số nhánh, lệnh hoặc bước CFG. | Lỗi nằm sau chuỗi điều kiện dài. |
| **Call depth** | Giới hạn độ sâu lời gọi, gồm các lời gọi đệ quy. | Lỗi nằm ở phương thức con chưa được duyệt hoặc sâu trong đệ quy. |
| **State count** | Giới hạn số trạng thái riêng biệt được lưu/khám phá. | Các nhánh ít ưu tiên bị bỏ qua. |
| **Solver timeout** | Giới hạn thời gian một truy vấn SAT/SMT. | Đường chưa được quyết định SAT hay UNSAT. |
| **Memory budget** | Giới hạn biểu thức/heap/lịch sử đường đi có thể giữ. | Phải gộp trạng thái hoặc dừng sớm. |
| **Interprocedural budget** | Giới hạn ngữ cảnh gọi, số target hoặc phương thức phân tích. | Luồng dữ liệu qua chuỗi gọi dài hoặc đa hình phức tạp. |

Tên tham số và cách đếm không có một chuẩn chung. `depth=10` có thể là mười bước bytecode, mười cạnh CFG, mười điều kiện nhánh hoặc mười lần mở thân vòng — **tùy công cụ**. Không nên kết luận một giá trị cấu hình có ý nghĩa tương đương giữa các analyzer.

### 8.1. Một lỗi thật chỉ xuất hiện ở lượt lặp thứ chín

```java
static void check(int[] data) {
    if (data == null || data.length < 9) {
        return;
    }

    for (int i = 0; i < data.length; i++) {
        if (i == 8 && data[i] == 0) {
            System.out.println(100 / data[i]);
        }
    }
}
```

Đầu vào `new int[9]` tạo mảng chín phần tử, mặc định đều bằng `0`. Chương trình đi qua các lượt `i = 0,1,...,8`; ở lượt `i = 8`, điều kiện đúng và phép chia ném `ArithmeticException`. Nếu analyzer **chỉ mở tám lượt thân vòng**, từ `i = 0` đến `i = 7`, và không có bất biến/tóm tắt vòng lặp đủ mạnh, nó có thể **không phát hiện lỗi thật**. Việc công cụ không báo lỗi khi ấy không có nghĩa đường lỗi là `UNSAT`.

| Số lượt thân vòng đã duyệt | Những giá trị `i` đã được xét | Đã tới dòng lỗi chưa? |
| ---: | --- | --- |
| 1 | `0` | Chưa |
| 4 | `0..3` | Chưa |
| 8 | `0..7` | Chưa |
| 9 | `0..8` | Có cơ hội kiểm tra lỗi, nếu các giới hạn khác cho phép |

Một analyzer có suy luận bất biến hoặc dùng phân tích khoảng liên kết với symbolic execution **có thể** tìm lỗi mà không mở riêng từng lượt. Vì vậy, budget không phải thước đo đầy đủ cho khả năng của công cụ; cần xem **phương pháp xử lý vòng lặp**.

### 8.2. Điểm khác nhau giữa dừng do hoàn tất và dừng do hết ngân sách

```text
Case A: worklist = empty, mọi ràng buộc trong mô hình đã ổn định
Case B: worklist còn 2.000 trạng thái, global timeout

Case A: đã hội tụ / hoàn tất phép tính theo mô hình và thuật toán
Case B: chưa hoàn tất, không được suy ra các trạng thái còn lại an toàn
```

Ngay cả **Case A** chỉ bảo đảm những thuộc tính mà mô hình và miền đã hỗ trợ; một worklist rỗng với xấp xỉ thô không có nghĩa mọi lỗi bảo mật đều được chứng minh vắng mặt. **Case B** phải có thông tin *partial/unknown/incomplete*; không được tự động đổi thành "passed/no defects" nếu quy trình đang cần bằng chứng đầy đủ.

### 8.3. Chứng minh theo phạm vi hữu hạn vẫn hữu ích

Giả sử một công cụ chứng minh không có lỗi chia cho `0` trong **mọi đường lặp tối đa 10 lượt** của một phương thức. Đó là một kết luận có thể có giá trị với phạm vi **`k <= 10`**, chứ không phải chứng minh cho mọi số lượt tùy ý. Nếu ứng dụng có hợp đồng **độ dài mảng tối đa 10**, và hợp đồng ấy được xác thực đầy đủ trong mô hình, kết luận bị chặn có thể đủ cho bài toán thực tế. Ràng buộc phạm vi là một **tiền điều kiện** phải ghi rõ, không phải điều kiện nên giấu đi.

## 9. Ranh giới mô hình Java/JVM: thiếu thông tin không đồng nghĩa không có hành vi

### 9.1. Reflection, nạp lớp động và code phát hiện lúc chạy

```java
static Object create(String name) throws ReflectiveOperationException {
    return Class.forName(name).getDeclaredConstructor().newInstance();
}
```

Khi `name` chỉ được biết lúc chạy, analyzer không chắc có thể liệt kê đầy đủ tập lớp mục tiêu. **`ClassLoader` tùy chỉnh**, `ServiceLoader`, plugin JAR hoặc cấu hình dependency injection có thể khiến code được thực thi ngoài tập lớp đã được cung cấp cho phân tích.

Với một phân tích **closed-world**, công cụ có thể giả định toàn bộ lớp liên quan đã được biết. Nếu runtime thực có plugin ngoài phạm vi, kết luận an toàn dựa trên giả định đó **không áp dụng cho toàn bộ triển khai**. Mô hình open-world hoặc *unknown target* có thể bảo thủ hơn nhưng cũng tạo nhiều đường ứng viên và cảnh báo hơn.

### 9.2. Java native/JNI và mã ngoài bytecode

```java
class Session {
    String token = "ready";
}

class Bridge {
    static native void update(Session session);

    static int length(Session session) {
        if (session == null || session.token == null) {
            return 0;
        }
        update(session);
        return session.token.length();
    }
}
```

Nếu native implementation có thể gán `session.token = null` qua JNI, phép gọi `length()` cuối có thể ném NPE. Mô hình coi `update` là **no-op** sẽ bỏ sót đường lỗi. Ngược lại, mô hình bảo thủ giả định native có thể sửa nhiều trường sẽ giữ khả năng NPE ngay cả khi implementation thực tế không sửa `token`, dẫn đến cảnh báo có thể sai.

**Không được suy từ chữ ký `native` rằng hàm không có tác dụng phụ.** Với JNI, native có thể tương tác đối tượng Java, gọi ngược Java, làm I/O hoặc sửa trạng thái ngoài JVM. Phân tích bytecode Java không tự có thân C/C++ của lời gọi. Một **method summary** đáng tin có thể giúp, nhưng phải gắn với phiên bản thư viện và phạm vi mà summary mô tả.

### 9.3. Lời gọi đa hình và thiếu classpath

```java
interface Source {
    String read();
}

static int measure(Source source) {
    return source.read().length();
}
```

Nếu `source == null`, dereference tại `source.read()` gây NPE. Nếu `source` khác `null`, tính an toàn của lời gọi `length()` còn phụ thuộc implementation `read()` có thể trả `null` hay không. Một call graph chỉ chứa một implementation trả `NonNull` có thể **bỏ sót** implementation khác trả `null`, nếu implementation thứ hai có ở runtime.

Ngược lại, nếu công cụ giữ mọi implementation khả dĩ trên classpath trong khi triển khai thực chỉ cho phép một đích duy nhất, nó có thể cảnh báo thừa. **Phân tích liên phương thức** phải cân bằng tính bảo thủ của call graph với bằng chứng về receiver, điểm vào và cấu hình deploy.

### 9.4. Mô hình thư viện, ngoại lệ và tác dụng phụ

```java
static int safeAfterCheck(String input) {
    String checked = java.util.Objects.requireNonNull(input);
    return checked.length();
}
```

Trên đường tiếp tục bình thường sau `Objects.requireNonNull`, `checked` khác `null`; nếu `input == null`, lời gọi đã ném ngoại lệ. Analyzer có mô hình thư viện đúng có thể loại NPE tại `checked.length()`. Analyzer không hiểu hợp đồng `requireNonNull` có thể báo sai.

Nhưng không nên tổng quát hóa rằng mọi lời gọi cùng kiểu đều trả không `null`. Với thư viện tùy ý, code framework hay code native, thông tin về **nullness, heap mutation, ngoại lệ và callback** có thể là nguồn thiếu chính xác nghiêm trọng.

## 10. Đa luồng và môi trường: hành vi thực tế nhiều hơn một CFG tuần tự

Một phân tích chỉ xét **một luồng tuần tự** có thể dùng các bất biến không đúng khi trạng thái được chia sẻ. Ví dụ:

```java
class SharedState {
    volatile String current = "ready";

    int length() {
        if (current != null) {
            return current.length();
        }
        return 0;
    }

    void clear() {
        current = null;
    }
}
```

Trong mã này, hai lần đọc `current` là hai lần đọc **trường `volatile`**, và một luồng khác có thể gọi `clear()` **giữa hai lần đọc**. Khi đó, lần đọc đầu thấy `"ready"`, điều kiện đúng; lần đọc thứ hai thấy `null` và `current.length()` ném NPE. `volatile` cung cấp những bảo đảm về hiển thị/thứ tự bộ nhớ, nhưng **không biến chuỗi kiểm tra-rồi-sử-dụng thành một thao tác nguyên tử**.

Một cách giảm khoảng đua trong ví dụ là đọc một **snapshot** vào biến local:

```java
int length() {
    String snapshot = current;
    return snapshot == null ? 0 : snapshot.length();
}
```

Với biến local `snapshot`, luồng khác có thể đổi trường `current` nhưng không đổi giá trị tham chiếu đã được gán vào local. Vì đối tượng `String` là immutable, phép đọc độ dài trên snapshot khác `null` là an toàn về NPE trong ví dụ này. Cách sửa **không tự giải quyết mọi vấn đề đồng thời** liên quan đến các trường mutable khác hoặc bất biến gồm nhiều biến.

Các mô hình chỉ dùng CFG nội thủ tục, không xét lịch xen kẽ giữa các thread, có thể bỏ sót race hoặc tạo kết luận nullness quá mạnh. Ngược lại, phân tích đồng thời thật chi tiết phải xét nhiều interleaving và thứ tự bộ nhớ, tạo thêm **bùng nổ trạng thái**. Muốn bảo đảm về concurrency, phải chỉ rõ những giả định như thread model, đồng bộ hóa và tương tác bên ngoài.

## 11. Phân tích bảo mật: giới hạn của mô hình source–sink

Xét truy vấn SQL nhận dữ liệu đầu vào:

```java
import java.sql.SQLException;
import java.sql.Statement;

static void unsafeFind(Statement statement, String userInput)
        throws SQLException {
    statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + userInput + "'");
}
```

Nếu `userInput` đến từ một **nguồn không đáng tin cậy**, việc nối trực tiếp giá trị vào SQL có thể gây nguy cơ **SQL injection**. Một công cụ taint analysis cần biết điều gì là source, dữ liệu được truyền/gán như thế nào, đâu là sink và liệu đường đến sink **có khả thi** hay không.

### 11.1. False negative do thiếu source, sink hoặc cạnh lời gọi

Một công cụ có thể không báo nếu:

- Không biết `userInput` lấy từ mạng, file hoặc API được tin cậy ít hơn là một **source**.
- Không mô hình hóa `Statement.executeQuery` như sink hoặc không theo được phép nối chuỗi.
- Có một đoạn **reflection, callback, native hoặc lời gọi đa hình** làm call graph thiếu cạnh.
- Đã cắt đường vì giới hạn depth/time và không báo phần chưa kiểm tra.

Khi đó `0 security findings` không chứng minh đường đến sink không tồn tại; nó có thể cho thấy **quy tắc hoặc mô hình quá hẹp**.

### 11.2. False positive do đường dữ liệu không khả thi

```java
static void guardedFind(Statement statement, String userInput, int role)
        throws SQLException {
    if (role <= 0) {
        return;
    }
    if (role < 0) {
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + userInput + "'");
    }
}
```

Đường tới `executeQuery` có điều kiện `role > 0 && role < 0`, nên **không khả thi**. Một bộ dò dựa trên sự có mặt của source và sink mà không xét điều kiện đường đi có thể báo thừa. Tuy nhiên, không nên giữ mẫu SQL nối chuỗi như một biện pháp an toàn: nếu điều kiện nhánh thay đổi trong tương lai, code có thể trở thành điểm khai thác. Bảo đảm của phân tích luôn gắn với **phiên bản mã hiện tại và mô hình hiện tại**.

### 11.3. Khắc phục tại nguồn gây nguy cơ

Với JDBC, giá trị cần so sánh nên được truyền vào **truy vấn tham số hóa**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

static void safeFind(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement query = connection.prepareStatement(sql)) {
        query.setString(1, userInput);
        try (ResultSet rows = query.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Mẫu này phân tách cấu trúc SQL và **giá trị dữ liệu**. Dù vậy, một công cụ phân tích bảo mật vẫn cần mô hình API phù hợp để hiểu `PreparedStatement`. **Không có NPE, độ dài đầu vào hợp lệ hoặc input đã kiểm tra `null` không tự bảo đảm không có SQL injection**.

## 12. Nên diễn giải kết quả `SAFE`, `BUG` và `UNKNOWN` thế nào?

Không phải mọi analyzer đều sử dụng đúng ba từ này, nhưng một quy tắc suy luận thận trọng là **phân biệt bằng chứng an toàn, bằng chứng lỗi và trường hợp chưa kết luận**:

| Dạng kết quả | Bằng chứng cần có | Phát biểu hợp lý | Phát biểu không hợp lý |
| --- | --- | --- | --- |
| **Đã chứng minh an toàn trong phạm vi mô hình** | Một phân tích có bảo đảm và đã hoàn tất, với mọi trạng thái bao trên loại trừ điều kiện lỗi; hoặc một chứng minh tương đương | "Không có lỗi thuộc loại X trong phạm vi và giả định Y." | "Ứng dụng không có mọi loại lỗi." |
| **Đã xác nhận lỗi** | Có đường và đầu vào/điều kiện làm lỗi xảy ra, đã xác minh trên đúng mô hình hoặc môi trường chạy | "Lỗi X khả thi ở đường P." | "Mọi đầu vào đều gây lỗi X." |
| **Có khả năng lỗi** | Xấp xỉ bao trên cho phép giao với điều kiện lỗi, nhưng chưa có witness xác thực | "Không loại trừ được lỗi X; cần điều tra." | "Chắc chắn đã có lần chạy lỗi." |
| **Chưa biết / không hoàn tất** | Timeout, đường bị cắt, solver `UNKNOWN`, dependency thiếu hoặc unsupported semantics | "Chưa thể kết luận trong vùng Z." | "Không có lỗi vì công cụ không cảnh báo." |

### 12.1. Phân biệt "đã chứng minh không có lỗi" với "chưa tìm thấy lỗi"

Ví dụ, nếu analyzer chỉ **thử 100 đầu vào**, không đầu vào nào ném NPE, nó mới có bằng chứng rằng **100 lần chạy cụ thể** không ném NPE. Nếu analyzer chứng minh `ref = NonNull` ở **mọi đường khả thi tới điểm dereference** trong một mô hình được bao trên đúng, đó là loại bằng chứng mạnh hơn.

Tuy nhiên, ngay cả kết luận sau vẫn cần ghi rõ **điểm vào được xét, phạm vi classpath, hành vi của thư viện chưa có thân, quy tắc concurrency và mô hình heap**. Nếu giả định không đúng với bản triển khai, phạm vi chứng minh có thể không bao phủ hành vi xảy ra trong sản xuất.

### 12.2. Một báo cáo quét tốt nên thể hiện các phần chưa kiểm chứng

Mẫu kết quả **minh họa tự đặt**, không phải output thật của một công cụ cụ thể:

```text
Target: BillingService.processOrder
Rule: NULL_DEREFERENCE
Status: INCOMPLETE

Explored abstract states: 15,420
States pruned by proved UNSAT constraints: 1,080
Paths cut by loop bound: 76
Calls with missing bodies or summaries: 3
SMT queries returning UNKNOWN: 4
Confirmed bugs with witnesses: 1
Potential warnings: 2
```

Thông tin này cho biết phân tích **đã tìm được ít nhất một lỗi được xác nhận** nhưng **chưa kiểm tra hết** do có đường bị cắt hoặc lời gọi chưa mô hình hóa. `INCOMPLETE` không phủ nhận những chứng cứ lỗi đã được xác nhận; nó chỉ giới hạn ý nghĩa của việc không thấy lỗi ở những đường khác.

### 12.3. Chú ý với thuật ngữ "proof" trong công cụ

Một chứng minh có thể dựa trên **tiền điều kiện** như `0 <= index < array.length`, hợp đồng `@NonNull`, bất biến vòng lặp hoặc mô hình chỉ có một luồng. Cần kiểm tra **tiền điều kiện đã được chứng minh từ code hay chỉ được người dùng giả định**. Ví dụ, nếu một annotation `@NonNull` ở API không thực sự được runtime bảo đảm, analyzer tin annotation có thể loại đường `null` mà chương trình vẫn có thể nhận.

Vì vậy, **bảo đảm có điều kiện** phải được diễn đạt bằng chính điều kiện ấy. Không có mệnh đề “sound cho tất cả Java” chỉ vì báo cáo có từ *proof*.

## 13. Chọn mức đánh đổi phù hợp với IDE, build và CI

### 13.1. Mục tiêu vận hành khác nhau

| Môi trường | Ưu tiên thực tế | Đánh đổi có thể chấp nhận nếu được công bố |
| --- | --- | --- |
| **IDE** | Phản hồi nhanh, cảnh báo có ích tại dòng đang sửa | Budget ngắn, phân tích tăng dần, chưa kiểm tra hết dự án. |
| **Build cục bộ** | Phát hiện lỗi trước khi tạo artifact | Chạy nhiều rule hơn IDE, nhưng vẫn giới hạn thời gian. |
| **CI của pull request** | Chặn một tập vấn đề có rủi ro cao, giữ thời gian phản hồi dự đoán được | Cấu hình rule/budget rõ, có thể dùng baseline và phạm vi thay đổi. |
| **Quét chuyên sâu định kỳ** | Tìm lỗi sâu và đánh giá nhiều đường/điểm vào hơn | Tốn CPU/bộ nhớ, có thể chạy thêm phân tích liên thủ tục hoặc xác minh witness. |

Đây là **đề xuất quy trình**, không phải khả năng mặc định của mọi sản phẩm. Một số analyzer chỉ hỗ trợ phân tích toàn dự án, một số thiếu đường taint liên phương thức, và một số không xuất được thống kê số trạng thái đã duyệt. Hãy chọn công cụ theo **rule cần kiểm tra và tuyên bố bảo đảm có thể kiểm chứng**.

### 13.2. Đừng biến kết quả chưa biết thành kết quả thành công

Trong CI, có thể có ít nhất ba trạng thái logic:

```text
PROVED_PASS     : một thuộc tính đã được chứng minh trong phạm vi đặt ra
CONFIRMED_FAIL  : có lỗi đúng với tiêu chí chặn pipeline
INCOMPLETE      : chưa thể quyết định hoặc phân tích chưa hoàn tất
```

Cách ánh xạ sang exit code hoặc trạng thái job tùy công cụ và chính sách đội ngũ. Điều quan trọng là **ghi nhận `INCOMPLETE` riêng**, không tự gộp nó vào `PROVED_PASS`. Nếu vì yêu cầu năng suất phải cho pipeline tiếp tục khi một rule timeout, nên ghi rõ rằng kết quả đó **không cấp bằng chứng an toàn** đối với phần chưa kiểm tra.

### 13.3. Thay đổi cấu hình theo nguyên nhân thực tế

Khi một lần quét chậm hoặc báo quá nhiều vấn đề, hãy tìm nguyên nhân trước khi sửa cấu hình:

1. **Nhiều false positive sau join:** xem miền có mất tương quan không; tăng path sensitivity cho vùng liên quan hoặc bổ sung hợp đồng đáng tin.
2. **Nhiều trạng thái bị cắt do loop bound:** dùng bất biến, summary hoặc tăng giới hạn vòng lặp có mục đích.
3. **SMT timeout:** kiểm tra mức độ phức tạp công thức và mô hình phép toán, không tự động chỉ tăng loop depth.
4. **Thiếu đích gọi:** sửa classpath/module path, provider, framework model hoặc native summary trước khi tăng thời gian quét.
5. **Nhiều cảnh báo từ unknown call:** xác minh tác dụng phụ; bổ sung summary chính xác thay vì khai báo giả "no side effects".
6. **Cảnh báo an ninh không đủ chứng cứ:** xác định source/sink, điều kiện đường đi và khả năng tái hiện; không suppress cả rule chỉ để báo cáo trở nên sạch.

Thay đổi **một nhóm biến cấu hình tại một thời điểm** giúp so sánh hiệu quả: số lỗi xác nhận, số kết quả tiềm ẩn, timeout, số trạng thái bị cắt, thời gian và bộ nhớ. Tăng tất cả các giới hạn cùng lúc có thể khiến phân tích mắc lại lâu ở một đường khó mà không tăng bao phủ vùng cần kiểm tra.

### 13.4. Ghi lại điều kiện tái lập kết quả

Để so sánh hai lượt phân tích, nên giữ lại **commit/source version**, phiên bản JDK, classpath/module path, phiên bản analyzer và rule, entry points, loại build, budget/timeout, annotation/hợp đồng, cấu hình framework, phiên bản native library và những giả định môi trường phù hợp. Hai lượt cùng code nhưng khác dependency hoặc JDK có thể có **call graph và kết quả khác nhau**.

## 14. Case study: hai analyzer đưa ra kết quả không giống nhau

Giả sử cùng kiểm tra đoạn Java:

```java
static int evaluate(boolean accepted) {
    String message;
    int state;

    if (accepted) {
        message = "ok";
        state = 1;
    } else {
        message = null;
        state = 0;
    }

    if (state == 1) {
        return message.length();
    }
    return 0;
}
```

**Analyzer A** chỉ giữ từng biến độc lập ở chỗ nhập hai nhánh: `message = MaybeNull`, `state ∈ [0,1]`. Nó báo *possible null dereference* tại `message.length()`. **Analyzer B** giữ mối liên hệ `state == 1 ⇒ message = "ok"`, nên không báo.

### 14.1. Lập luận bằng đường cụ thể trước khi chấm điểm công cụ

| Đường | `accepted` | `message` | `state` | Vào `message.length()`? |
| --- | --- | --- | --- | --- |
| A1 | `true` | `"ok"` | `1` | Có, receiver khác `null`. |
| A2 | `false` | `null` | `0` | Không, vì `state != 1`. |

Không có đường trong mã này mang điều kiện `state == 1 && message == null`. Nếu không có lời gọi/tác dụng ngoài và các biến chỉ được gán như trên, cảnh báo của A là **false positive**. B đã đủ precision để loại đường giả ở vị trí ấy.

Nhưng từ một ví dụ **không thể kết luận B không bao giờ bỏ sót lỗi**. B có thể giới hạn độ sâu, thiếu mô hình native, không chạy một số rule hoặc có bug trong triển khai. Tương tự, A báo thừa trong ví dụ này **không chứng minh** A không hữu ích: một phân tích bao trên đơn giản đôi khi xử lý nhanh hơn và phát hiện được những nguy cơ mà phân tích khác bỏ qua vì hạn chế phạm vi.

### 14.2. Thử thay đổi mã để phân biệt đánh đổi

Thêm phép gán sau hai nhánh:

```java
if (state == 1) {
    message = null;
    return message.length(); // NPE thật sự khi accepted == true
}
```

Trong biến thể mới, đường `accepted == true` đặt `state == 1`, sau đó **tự gán `message = null`** ngay trước khi gọi `length()`. Một analyzer dù path-sensitive hay không cũng cần **cập nhật trạng thái sau phép gán** để không bỏ sót NPE. Nếu B vẫn giữ kết luận cũ "message luôn NonNull khi state==1" và không cập nhật transfer, đó là **lỗi mô hình/triển khai**, không phải lợi ích của path sensitivity.

### 14.3. Nếu Analyzer C báo `UNKNOWN` thì sao?

Giả sử C dùng symbolic execution nhưng đã đạt **path budget** trước khi xử lý nhánh `accepted == true`. C báo `UNKNOWN` hoặc `INCOMPLETE`. Kết quả này không tương đương với A (cảnh báo khả năng lỗi) hay B (không tìm thấy lỗi), và **không đủ cơ sở kết luận B đúng hay sai** trên những đường C chưa xét. Đánh giá nghiêm túc cần nhìn vào loại bằng chứng và phạm vi, thay vì chỉ so đếm số cảnh báo.

## 15. Bảng kiểm trước khi tin một kết luận phân tích tĩnh

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Thuộc tính cụ thể được chứng minh hoặc cảnh báo là gì? | Không đánh đồng NPE với bảo mật, concurrency hoặc tính dừng. |
| Có giả định closed-world, single-thread hay đầu vào hợp lệ không? | Kết quả chỉ áp dụng khi các giả định tương ứng đúng. |
| Công cụ dùng over-approximation, under-approximation hay kết hợp? | Quyết định có thể suy ra an toàn hoặc có lỗi từ kết quả nào. |
| `SAFE` là chứng minh hay chỉ không có finding? | Hai cách diễn đạt có độ mạnh khác nhau. |
| Có witness thật cho `BUG` không? | Phân biệt lỗi có thể tái hiện với cảnh báo do trạng thái giả. |
| Có `UNKNOWN`, timeout, depth/state limit hay đường bị cắt không? | Những vùng chưa xét không thể tự động xem là an toàn. |
| Có đủ dependency, dynamic classes và native summaries không? | Call graph thiếu có thể bỏ sót đường lỗi. |
| Phép toán Java, overflow và ngoại lệ có được mô hình đúng không? | Một suy luận sai có thể loại nhầm đường khả thi. |
| Có đường dữ liệu/điều kiện nhánh nào bị mất khi join không? | Nguồn false positive phổ biến trong phân tích bao trên. |
| Đã xác minh kết quả trên đúng phiên bản build/deploy chưa? | Đảm bảo kết luận áp dụng cho chương trình thực tế. |

## 16. Thí nghiệm nhỏ: lỗi thật và trạng thái xấp xỉ giả

Đoạn chương trình dưới đây có hai trường hợp: một phép đọc hoàn toàn an toàn trong mọi đường của hàm, và một lỗi thực sự tái hiện được. Có thể tự biên dịch để quan sát sự khác nhau giữa **suy luận đường đi** và **một lần chạy cụ thể**.

```java
public class ApproximationDemo {
    static int correlated(boolean enabled) {
        String text;
        int status;

        if (enabled) {
            text = "ok";
            status = 1;
        } else {
            text = null;
            status = 0;
        }

        if (status == 1) {
            return text.length();
        }
        return 0;
    }

    static int reallyUnsafe(boolean enabled) {
        String text = "ok";
        if (enabled) {
            text = null;
        }
        return text.length();
    }

    public static void main(String[] args) {
        System.out.println(correlated(true));  // 2
        System.out.println(correlated(false)); // 0

        try {
            System.out.println(reallyUnsafe(true));
        } catch (NullPointerException ex) {
            System.out.println("Caught NullPointerException");
        }
    }
}
```

Lưu đoạn mã thành `ApproximationDemo.java` và chạy trong một thư mục thử nghiệm riêng:

```bash
javac ApproximationDemo.java
java ApproximationDemo
```

Kết quả dự kiến:

```text
2
0
Caught NullPointerException
```

**Giải thích:** `correlated` có hai đường, nhưng không có đường nào kết hợp `status == 1` với `text == null` tại phép dereference; một cảnh báo NPE do join độc lập sẽ là false positive. `reallyUnsafe(true)` gán `text = null` rồi gọi `text.length()`, nên có witness cụ thể chứng minh lỗi.

Thử chạy vài đầu vào **không chứng minh an toàn tổng quát** đối với phương thức có vô số trạng thái đầu vào. Ở ví dụ `correlated` chỉ có tham số `boolean` và không phụ thuộc dữ liệu ngoài nên có thể phân tích trọn hai trường hợp dễ dàng; đó là tính chất của ví dụ hữu hạn này, không phải bảo đảm có thể lặp lại cho mọi chương trình Java lớn.

## 17. Bài tập kiểm tra hiểu biết

Hãy tự trả lời dựa vào thuộc tính, phạm vi và kiểu bằng chứng. Không đánh đồng câu "có thể lỗi" với câu "đã có lỗi".

### Bài 1 — Giới hạn bất khả quyết có nghĩa là gì?

Một người cho rằng: "Vì bài toán dừng bất khả quyết, công cụ không thể kiểm tra chính xác bất kỳ code Java nào." Kết luận này đúng hay sai? Nêu ít nhất hai bài toán con có thể giải chính xác trong phạm vi xác định.

### Bài 2 — Over-approximation và false positive

Giả sử tập giá trị thật của `x` là `{1, 5}` nhưng miền khoảng mô tả `x ∈ [1, 5]`. Nhánh `if (x == 3)` có thực sự khả thi không? Tại sao một analyzer dùng khoảng đơn sau join có thể chưa loại được nhánh ấy?

### Bài 3 — Một kết quả an toàn từ miền bao trên

Giả sử tất cả trạng thái chạy thật đều được bao bởi trạng thái trừu tượng `x ∈ [1, 10]`, phép tính được mô hình đúng và điều kiện lỗi là `x == 0`. Có thể suy ra không xảy ra lỗi đó không? Kết luận áp dụng tới đâu?

### Bài 4 — Khám phá hữu hạn và chứng minh có lỗi

Một bộ thực thi ký hiệu tìm được đầu vào thực tế `denominator = 0`, xác nhận `return 100 / denominator` ném `ArithmeticException`. Nó chưa xét 80% đường còn lại. Có thể khẳng định điều gì? Có thể khẳng định điều gì về những đường chưa kiểm tra?

### Bài 5 — Tràn `int` và tính đúng của mô hình

```java
static boolean test(int value) {
    return value + 1 > value;
}
```

Nếu solver dùng số nguyên toán học và kết luận `test` không bao giờ trả `false`, kết luận có đúng trên Java không? Cho một giá trị làm phản ví dụ.

### Bài 6 — Bỏ sót do mở vòng hữu hạn

```java
static void scan(int[] a) {
    if (a == null || a.length < 9) return;
    for (int i = 0; i < a.length; i++) {
        if (i == 8 && a[i] == 0) {
            System.out.println(1 / a[i]);
        }
    }
}
```

Với giả định analyzer chỉ mở tám lượt thân vòng, không có invariant thay thế và không bị các hạn chế khác, nó có bắt buộc thấy lỗi không? Nêu một đầu vào gây lỗi thật.

### Bài 7 — `UNKNOWN` khác với `UNSAT`

Solver trả `UNSAT` cho `x > 10 && x < 0`, nhưng trả `UNKNOWN` vì timeout cho một đường khác chứa ràng buộc về mảng. Có được loại cả hai đường và kết luận an toàn không? Vì sao?

### Bài 8 — Native có thể phá kết luận nullness

```java
class Record {
    String value = "ok";
}

static native void modify(Record r);

static int size(Record r) {
    if (r == null || r.value == null) return 0;
    modify(r);
    return r.value.length();
}
```

Một analyzer coi `modify` như no-op và kết luận lời gọi cuối an toàn. Giả định nào cần được kiểm chứng? Nếu native có thể sửa trường, kết luận có thể sai thế nào?

### Bài 9 — Đa luồng và phép đọc trường hai lần

```java
class Shared {
    volatile String name = "ok";

    int length() {
        if (name != null) return name.length();
        return 0;
    }
}
```

Một luồng khác có thể gán `name = null` giữa hai lần đọc. `volatile` có làm phép kiểm tra-rồi-đọc trở thành nguyên tử không? Cách sửa đơn giản giúp bảo đảm không có NPE từ tham chiếu bị thay đổi là gì?

### Bài 10 — CI báo "0 findings" nhưng có timeout

Một lượt CI báo không tìm thấy lỗi và đồng thời ghi `INCOMPLETE: 58 paths truncated, 6 SMT UNKNOWN`. Có được phát biểu "đã chứng minh code không có lỗi" không? Hãy đề xuất cách diễn đạt trạng thái chính xác hơn.

### Bài 11 — Hai cảnh báo khác nhau có thể đều hữu ích

Analyzer A báo NPE ở `readWhenEnabled` (phần 5) vì mất tương quan. Analyzer B không báo nhờ phân tích path-sensitive, nhưng B chỉ theo dõi tối đa 20 nhánh rồi dừng. Tại sao không thể kết luận B tốt hơn A trên **mọi** phương thức dựa trên ví dụ duy nhất này?

### Bài 12 — Một quy tắc bảo mật có đủ bằng chứng chưa?

Truy vấn được tạo bằng `"SELECT ... '" + userInput + "'"`, và công cụ báo nguy cơ SQL injection. Biết được điều đó đã đủ chứng minh có khai thác thực tế chưa? Cần xem xét thêm những yếu tố nào? Nếu đã xác nhận `userInput` không đáng tin cậy và truy vấn có thể chạy, cách xử lý đúng tại JDBC là gì?

<details>
<summary>Đáp án và giải thích</summary>

1. **Sai.** Bất khả quyết áp dụng cho bài toán hành vi tổng quát trong mô hình tính toán đủ mạnh. Kiểm tra cú pháp/kiểu Java, duyệt reachability cấu trúc trên CFG hữu hạn hoặc tính reaching definitions trong miền tập bit hữu hạn là những bài toán được quyết định chính xác theo phạm vi tương ứng.
2. Nhánh **không khả thi** nếu `x` thật sự chỉ bằng `1` hoặc `5`. Khoảng `[1, 5]` còn chứa `3`, nên phân tích khoảng đơn không đủ thông tin để chứng minh điều kiện vô nghiệm.
3. **Có.** Nếu `Reach ⊆ [1,10]` và ngữ nghĩa mô hình đúng, không trạng thái thật nào có `x == 0`; đây là chứng minh **theo thuộc tính và phạm vi được mô hình hóa**, không chứng minh toàn chương trình không có lỗi khác.
4. Có thể khẳng định **tồn tại ít nhất một đầu vào gây phép chia cho `0`** tại vị trí đã xác thực. Không thể khẳng định đã phát hiện mọi lỗi, và cũng không thể kết luận những đường chưa xem là an toàn.
5. **Sai đối với `int` Java.** Với `value = Integer.MAX_VALUE`, `value + 1` tràn thành `Integer.MIN_VALUE`, nên biểu thức trả `false`.
6. Không bắt buộc thấy lỗi: tám lượt từ `i=0` tới `i=7` chưa đến `i=8`. Đầu vào `new int[9]` gây lỗi ở lượt thứ chín vì tất cả phần tử mặc định bằng `0`.
7. Không. `UNSAT` cho phép loại đường tương ứng nếu mô hình đúng. `UNKNOWN` nghĩa là **chưa quyết định được**, không phải bằng chứng không có nghiệm; đường thứ hai phải được ghi nhận chưa kết luận.
8. Cần chứng minh native **không thay đổi `r.value` và những alias ảnh hưởng đến trường ấy** trên đường thực thi liên quan. Nếu native gán `r.value = null`, phép dereference cuối có thể ném NPE; giả định no-op là sai.
9. **Không.** `volatile` không làm hai phép đọc thành một thao tác nguyên tử. Lấy `String snapshot = name;` rồi kiểm tra và dùng chính `snapshot` giúp tránh NPE do luồng khác thay đổi trường ở giữa; lời giải này phù hợp với đối tượng `String` immutable trong ví dụ.
10. Không. Nên ghi **"Không có finding được báo trong phần đã phân tích; job chưa hoàn tất do 58 đường bị cắt và 6 truy vấn solver chưa giải được"**. Có thể điều tra và quét lại với cấu hình phù hợp.
11. B ít cảnh báo giả hơn ở **ví dụ cụ thể**, nhưng có thể bỏ sót lỗi ở đường sâu do giới hạn. A có thể bao trên rộng hơn, phát hiện nguy cơ cần xem xét nhưng phát thêm false positive. Cần đo theo **loại lỗi, phạm vi và bằng chứng**, không chỉ số cảnh báo.
12. Chưa chắc. Cần xác định input có thực sự không đáng tin cậy, nó có đến sink trên một đường khả thi hay không, có validation/sanitization thích hợp hay không, và API SQL được gọi. Khi nối giá trị chưa tin cậy vào truy vấn có thể thực thi, nên dùng **`PreparedStatement` với placeholder và `setString`** (hoặc setter phù hợp) để tham số hóa giá trị, thay vì ghép trực tiếp.

</details>

## 18. Tổng kết: kết quả đáng tin là kết quả có phạm vi và bằng chứng rõ ràng

**Không có một thuật toán tổng quát vừa luôn dừng, vừa phân loại chính xác mọi thuộc tính hành vi không tầm thường của mọi chương trình.** Trong thực tế, ngay cả các phân tích thuộc tập bài toán quyết định được vẫn có thể quá đắt về thời gian hoặc bộ nhớ trên hệ thống lớn. Vì thế, xấp xỉ và giới hạn tài nguyên là lựa chọn thiết kế nền tảng, không phải bằng chứng mọi công cụ đều kém chất lượng.

**Xấp xỉ bao trên** cố giữ mọi trạng thái có thể xảy ra để giúp chứng minh an toàn, nhưng có thể sinh false positive khi giữ cả trạng thái giả. **Xấp xỉ bao dưới** giúp tìm đường lỗi với witness có thể xác thực, nhưng không tự chứng minh các đường chưa thăm an toàn. **Fixed point** là trạng thái tính toán ổn định trong miền đã chọn; **timeout, `UNKNOWN` và đường bị cắt** là những dấu hiệu phân tích chưa kết luận trong phạm vi tương ứng.

Với Java, mọi bảo đảm còn phụ thuộc ngữ nghĩa số nguyên, nullness, exception, heap, đa hình, reflection, native, đồng thời và môi trường thực thi. Khi đọc một cảnh báo hoặc kết quả quét trong **IDE, build và CI**, hãy luôn hỏi: **thuộc tính nào, mô hình nào, những giả định nào, có witness/chứng minh nào và những phần nào chưa được kiểm tra?** Trả lời được các câu hỏi ấy chính là nền tảng để quyết định sửa lỗi thật, điều tra false positive hoặc tăng phạm vi phân tích một cách có căn cứ.
