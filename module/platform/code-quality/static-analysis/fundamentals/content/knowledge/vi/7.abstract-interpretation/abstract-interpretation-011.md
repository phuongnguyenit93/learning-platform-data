# Kiểm tra ví dụ mà phép trừu tượng hóa làm xuất hiện trạng thái không thực

## Mục tiêu học tập

Phân tích tĩnh cần suy luận về nhiều đầu vào và đường thực thi của chương trình mà không chạy riêng từng trường hợp. **Diễn giải trừu tượng** (*abstract interpretation*) thực hiện việc này bằng cách thay tập trạng thái chương trình cụ thể bằng một biểu diễn đơn giản hơn, chẳng hạn khoảng giá trị của biến hoặc trạng thái có thể `null`.

Đổi lại, biểu diễn trừu tượng có thể bao phủ **những tổ hợp giá trị không hề xuất hiện khi thực thi chương trình**. Chúng được gọi là **trạng thái giả/spurious states** hay, trong ngữ cảnh đang xét, **trạng thái không thực do xấp xỉ**. Hiểu cách chúng xuất hiện giúp người đọc cảnh báo Java phân biệt nguy cơ có đường chạy thật với cảnh báo *false positive* do công cụ mất thông tin.

Bài học thuộc chương **Diễn giải trừu tượng** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Nội dung tập trung vào một ví dụ Java được kiểm tra từng bước, rồi nối với luồng điều khiển, luồng dữ liệu, phép hợp nhất, ngữ nghĩa số nguyên, phân tích nguy cơ và quy trình xử lý cảnh báo trong IDE, build, CI.

Sau bài học, bạn có thể:

1. Viết ra tập trạng thái **cụ thể** tại một điểm chương trình.
2. Tạo trạng thái **trừu tượng bằng miền khoảng** và chỉ ra một trạng thái được mô hình cho phép nhưng thực tế bất khả thi.
3. Theo dõi phép tính trên miền khoảng để giải thích cảnh báo chia cho 0 giả.
4. Phân biệt việc **có trạng thái giả** với việc **đã có false positive**, hoặc với việc chương trình thật sự bị lỗi.
5. So sánh cách khắc phục mất độ chính xác bằng phân tích nhạy đường đi, miền quan hệ, miền rời rạc hoặc tái cấu trúc mã.
6. Kiểm tra ngược từ cảnh báo về điều kiện của các nhánh để đưa ra kết luận có bằng chứng.

## 1. Vì sao mô hình trừu tượng có thể chứa trạng thái không thực?

Trong phân tích tĩnh, **trạng thái cụ thể** có thể được hiểu là giá trị của các biến và các phần trạng thái liên quan tại một điểm thực thi. Chẳng hạn trạng thái `(x=1, y=2)` cho biết đồng thời hai giá trị của `x` và `y`.

Một công cụ không nhất thiết lưu trọn vẹn mọi cặp giá trị. Với **miền khoảng** (*interval domain*), công cụ có thể chỉ lưu:

```text
x ∈ [1, 2]
y ∈ [2, 3]
```

Hai khoảng riêng lẻ cho biết `x` nằm từ 1 đến 2, `y` nằm từ 2 đến 3. Nhưng chúng **không ghi lại mối liên hệ** giữa hai biến: liệu `x=2` có được đi kèm `y=2` hay không?

Khi không có ràng buộc bổ sung, trạng thái trừu tượng được hiểu là bao phủ mọi cặp giá trị thỏa hai khoảng:

```text
{(1,2), (1,3), (2,2), (2,3)}
```

Nếu chương trình chỉ có thể tạo `(1,2)` và `(2,3)`, hai cặp `(1,3)` và `(2,2)` là **trạng thái không thực** xuất hiện do xấp xỉ.

Lưu ý: đây không phải lỗi tính toán của Java. Công cụ biết ít thông tin hơn về chương trình nên phải chấp nhận thêm các khả năng để không loại nhầm đường chạy thật.

## 2. Ví dụ Java cốt lõi: một cảnh báo chia cho 0 có thể là giả

Xét phương thức tự chứa sau:

```java
public final class AbstractStateDemo {
    public static int calculate(boolean first) {
        int x;
        int y;

        if (first) {
            x = 1;
            y = 2;
        } else {
            x = 2;
            y = 3;
        }

        return 100 / (y - x);
    }
}
```

Với kiểu `boolean`, tham số `first` chỉ có hai giá trị `true` và `false`. Phương thức không đọc trạng thái ngoài hay sửa `x`/`y` sau khi gán. Do vậy, ta có thể liệt kê **đầy đủ** trạng thái của hai biến ngay trước câu lệnh `return`:

| `first` | Nhánh thực thi | `x` | `y` | `y - x` | `100 / (y - x)` |
| --- | --- | ---: | ---: | ---: | ---: |
| `true` | Nhánh `if` | 1 | 2 | 1 | 100 |
| `false` | Nhánh `else` | 2 | 3 | 1 | 100 |

**Kết luận về chương trình thực:** tại câu lệnh `return`, mẫu số luôn là 1. Không có đầu vào hợp lệ nào khiến phép chia cho 0 xảy ra trong phương thức này. Các số nhỏ được dùng ở đây không gây tràn `int`, vì vậy kết luận không dựa trên một giả định số học khác ngữ nghĩa Java.

Tập trạng thái cụ thể tại điểm hội tụ:

```text
C = {(x=1, y=2), (x=2, y=3)}
```

### 2.1. Dựng CFG và xác định điểm hợp nhất

```mermaid
flowchart TD
    E([Entry]) --> Q{"first?"}
    Q -- "true" --> T["T: x = 1; y = 2"]
    Q -- "false" --> F["F: x = 2; y = 3"]
    T --> J(("J: join"))
    F --> J
    J --> D["D: 100 / (y - x)"]
    D --> X([Normal exit])
```

Mỗi lần chạy Java chỉ đi qua **một** trong hai nhánh `T` hoặc `F`. Điểm `J` là nơi hai luồng điều khiển hội tụ; công cụ cần kết hợp thông tin thu được từ cả hai nhánh.

| Điểm trên CFG | Trạng thái trên nhánh `true` | Trạng thái trên nhánh `false` |
| --- | --- | --- |
| Sau gán `x` | `x = 1` | `x = 2` |
| Sau gán `y` | `(x=1, y=2)` | `(x=2, y=3)` |
| Trước `return` nếu giữ từng đường | `y-x = 1` | `y-x = 1` |

Nếu analyzer giữ riêng hai trạng thái này đến phép trừ, cả hai đường đều cho mẫu số 1. Nhưng một phân tích **không quan hệ giữa các biến** (*non-relational analysis*) thường lưu mỗi biến bằng một khoảng và hợp nhất từng khoảng khi tới `J`.

### 2.2. Thực hiện phép join trên miền khoảng

Tại nhánh `T`:

```text
x ∈ [1, 1]
y ∈ [2, 2]
```

Tại nhánh `F`:

```text
x ∈ [2, 2]
y ∈ [3, 3]
```

Với miền khoảng, join của hai khoảng không rỗng được tính bằng cận dưới nhỏ nhất và cận trên lớn nhất:

```text
[a, b] ⊔ [c, d] = [min(a, c), max(b, d)]
```

Do đó tại `J`:

```text
x: [1, 1] ⊔ [2, 2] = [1, 2]
y: [2, 2] ⊔ [3, 3] = [2, 3]
```

Nếu mỗi biến được lưu độc lập, tập cặp giá trị mà mô hình **cho phép** là:

| | `x=1` | `x=2` |
| --- | --- | --- |
| `y=2` | **Thực:** `(1,2)` | **Giả:** `(2,2)` |
| `y=3` | **Giả:** `(1,3)` | **Thực:** `(2,3)` |

Đáng chú ý, `(x=2, y=2)` là một tổ hợp **mỗi giá trị riêng lẻ đều xuất hiện trong chương trình**, nhưng cả hai **không bao giờ xuất hiện đồng thời**. Nó chỉ xuất hiện sau khi mất tương quan giữa `x` và `y` tại phép join.

### 2.3. Truyền khoảng qua phép trừ và phép chia

Với hai khoảng số nguyên nhỏ không gây overflow, phép trừ trên miền khoảng:

```text
[a, b] - [c, d] = [a - d, b - c]
```

Vì `y ∈ [2,3]` và `x ∈ [1,2]`:

```text
y - x ∈ [2, 3] - [1, 2]
      ∈ [2 - 2, 3 - 1]
      ∈ [0, 2]
```

Khoảng `[0,2]` có chứa `0`. Một công cụ chỉ dựa vào khoảng này có thể phát cảnh báo tại phép chia:

> Possible division by zero.

**Đây là cách hình thành cảnh báo có khả năng false positive:** công cụ dự đoán trường hợp mẫu số bằng 0, nhưng trường hợp đó đòi hỏi tổ hợp `(x=2,y=2)` **không có đường thực thi nào tạo ra**.

So sánh ba lớp thông tin:

| Câu hỏi | Câu trả lời |
| --- | --- |
| Chương trình thực có thể tạo cặp nào? | `(1,2)` hoặc `(2,3)` |
| Miền khoảng sau join biểu diễn cặp nào? | `(1,2)`, `(1,3)`, `(2,2)`, `(2,3)` |
| Mẫu số thực `y-x` có thể bằng gì? | Chỉ bằng `1` |
| Miền khoảng tính mẫu số là gì? | `[0,2]` |
| Phép chia cho 0 có thực sự khả thi? | Không, với mã và phạm vi đầu vào đã nêu |
| Cảnh báo dựa riêng trên `[0,2]` có thể là gì? | **False positive** nếu rule báo nguy cơ chia cho 0 |

**Không phải Java chạy đồng thời hai nhánh.** Tổ hợp giả chỉ nằm trong mô hình phân tích. Phân biệt điều này rất quan trọng khi đọc kết quả của công cụ phân tích tĩnh.

## 3. Mô tả chính xác khái niệm trừu tượng hóa

Gọi `C` là tập trạng thái cụ thể có thể xảy ra tại một điểm, `A` là một trạng thái trừu tượng. Hai phép toán thường được ký hiệu:

- `α` (*abstraction*): chuyển thông tin cụ thể thành biểu diễn trừu tượng.
- `γ` (*concretization*): tập các trạng thái cụ thể được biểu diễn bởi một trạng thái trừu tượng.

Điều kiện bao phủ cần có với một phép trừu tượng hóa **sound** cho thuộc tính đang xét:

```text
C ⊆ γ(α(C))
```

Trong ví dụ:

```text
C = {(1,2), (2,3)}

α(C) = (x ∈ [1,2], y ∈ [2,3])

γ(α(C)) = {(1,2), (1,3), (2,2), (2,3)}
```

Đúng là `C ⊆ γ(α(C))`, nhưng `C ≠ γ(α(C))`. Phần chênh lệch:

```text
γ(α(C)) \ C = {(1,3), (2,2)}
```

chính là các trạng thái được **thêm vào bởi xấp xỉ**. Với miền lớn hơn, có thể không thực tế để liệt kê toàn bộ phần chênh lệch; ở đây tập nhỏ cho phép ta nhìn thấy từng trường hợp.

### 3.1. Soundness không có nghĩa là “mọi cảnh báo đều là lỗi thật”

Mô hình *over-approximation* cố gắng không bỏ sót trạng thái thực, kể cả khi phải chứa trạng thái giả. Vì thế:

- Một **cảnh báo** có thể chỉ ra lỗi thực hoặc đường đi chỉ có trong mô hình xấp xỉ.
- Một **chứng minh an toàn** có thể rất mạnh nếu dựa trên mô hình bao phủ sound: khi phân tích khẳng định không có trạng thái lỗi ngay cả trong tập lớn hơn, thì các trạng thái thực cũng không có lỗi đó, **theo phạm vi và giả định của phân tích**.
- Tính sound phải gắn với ngữ nghĩa Java, thư viện, môi trường, đích lời gọi, mô hình ngoại lệ và thuộc tính đang kiểm tra. Không được mặc định mọi analyzer thương mại đều sound với mọi quy tắc.

Một **trạng thái giả** chưa tự động tạo thành false positive: false positive chỉ xuất hiện khi từ trạng thái giả đó công cụ **phát ra một cảnh báo sai**. Nếu công cụ không báo, đây đơn thuần là phần xấp xỉ thừa.

### 3.2. Đừng nhầm ba hiện tượng

| Hiện tượng | Điều xảy ra | Trong ví dụ |
| --- | --- | --- |
| Trạng thái không thực | Mô hình cho phép kết hợp không có ở runtime | `(x=2,y=2)` |
| Đường đi không khả thi | Chuỗi điều kiện/nhánh không có đầu vào thỏa hết | Lấy `x=2` từ `else` nhưng `y=2` từ `if` trong một lần gọi |
| False positive | Rule phát cảnh báo dựa trên khả năng không thật | Cảnh báo chia cho 0 do khoảng `[0,2]` |

Cả ba có liên quan, nhưng không đồng nghĩa: một đường đi không khả thi có thể xuất phát từ điều kiện mâu thuẫn ngay trong CFG, không nhất thiết cần phép join; một cảnh báo sai có thể còn do mô hình thư viện hoặc call graph không chính xác.

## 4. Mất thông tin ở đâu và cách kiểm tra từng bước

Thao tác gây mất thông tin **không phải chính phép trừ**. Phép trừ chỉ lan truyền sự thiếu chính xác đã có trước đó. Để tìm nguyên nhân:

1. **Tại mỗi nhánh:** xem `x` và `y` còn được biết chính xác không. Ở `T` và `F`, mỗi cặp giá trị là một trạng thái cụ thể duy nhất.
2. **Tại điểm join:** xem analyzer hợp nhất theo **cặp trạng thái** hay hợp nhất **từng biến độc lập**.
3. **Sau join:** nếu quan hệ `y = x + 1` đã biến mất, analyzer không còn biết rằng `y-x` luôn là 1.
4. **Tại phép trừ:** chuyển trạng thái sau join thành khoảng `[0,2]`, đưa `0` vào tập kết quả trừu tượng.
5. **Tại phép chia:** rule phát hiện mẫu số có thể bằng 0 và tạo cảnh báo.
6. **Kiểm tra đường cụ thể:** để `y-x=0` trong các trạng thái được gán ở mã nguồn, cần `x=y`. Cả hai nhánh đều có `y=x+1`, nên không tìm được đầu vào hợp lệ.

Sơ đồ tiến trình:

```mermaid
flowchart TD
    S["Hai cặp thực: (1,2), (2,3)"] --> J["Join riêng từng biến"]
    J --> A["Khoảng: x=[1,2], y=[2,3]"]
    A --> SP["Có thêm cặp giả (2,2)"]
    SP --> D["Suy ra y-x trong [0,2]"]
    D --> W["Analyzer: mẫu số có thể bằng 0"]
    W --> V["Đối chiếu hai nhánh: y-x luôn là 1"]
    V --> R["Kết luận: cảnh báo chia cho 0 là giả trong ví dụ"]
```

Tại từng bước, cần nói rõ **kết quả thuộc chương trình thật hay thuộc miền phân tích**. Câu “phép trừ có thể bằng 0” là đúng **theo mô hình khoảng** nhưng sai **theo tập trạng thái cụ thể** của phương thức.

## 5. Ví dụ thứ hai: một biến cũng có thể có giá trị giả

Mất thông tin không chỉ xảy ra vì quan hệ giữa nhiều biến. Ngay cả một biến, miền khoảng cũng có thể thêm những giá trị nằm giữa hai nhánh:

```java
static boolean impossibleValue(boolean flag) {
    int value;
    if (flag) {
        value = 0;
    } else {
        value = 10;
    }
    return value == 5;
}
```

Thực tế `value ∈ {0,10}`. Nhưng phép join khoảng cho `[0,0] ⊔ [10,10] = [0,10]`. Khoảng này chứa `5`; analyzer chỉ có khoảng có thể không chứng minh `return value == 5` luôn trả `false`.

Đây là sự mất thông tin về **“lỗ hổng” trong tập giá trị**: tập rời rạc `{0,10}` không phải toàn bộ đoạn `[0,10]`. Còn trong ví dụ `calculate`, ngay cả từng miền biến riêng lẻ đều lưu chính xác các giá trị đầu mút, nhưng phân tích vẫn mất **tương quan giữa hai biến**.

Hai hiện tượng thường xuất hiện cùng nhau ở các chương trình lớn: vừa mất tập giá trị rời rạc, vừa mất quan hệ giữa biến khi hợp nhất.

## 6. Một ví dụ khác với phân tích nullness

Phân tích tĩnh Java không chỉ theo dõi số nguyên. Giả sử:

```java
static int guardedLength(boolean ready) {
    String text;
    boolean canUse;

    if (ready) {
        text = "hello";
        canUse = true;
    } else {
        text = null;
        canUse = false;
    }

    if (canUse) {
        return text.length();
    }
    return 0;
}
```

Các trạng thái thực:

| Nhánh | `canUse` | `text` | Có gọi `length()` không? |
| --- | --- | --- | --- |
| `ready=true` | `true` | Không null | Có, an toàn |
| `ready=false` | `false` | `null` | Không |

Sau join không quan hệ, analyzer có thể lưu `canUse ∈ {true,false}` và `text ∈ {NULL, NON_NULL}`. Mô hình này thêm trạng thái `(canUse=true, text=NULL)`. Nếu analyzer không thể phục hồi quan hệ khi gặp `if (canUse)`, nó có thể báo `Possible NullPointerException` tại `text.length()`.

Điều cần chứng minh để đánh giá cảnh báo là:

```text
canUse == true  ⇒  text != null
```

Không có lần chạy nào vi phạm quan hệ trên trong mã minh họa. Khi một công cụ báo ở vị trí đó, hãy xem ràng buộc có còn đúng qua **mọi** lệnh sửa biến, lời gọi có side effect và đường thực thi thực tế của phiên bản đang quét hay không. Trong hệ thống thật, chỉ dựa vào ý định “cờ này luôn đúng khi chuỗi có giá trị” sẽ chưa đủ.

## 7. Các phương pháp giảm trạng thái giả

Không phải mọi công cụ đều chọn cách xấp xỉ giống nhau. Cùng một chương trình, các miền và kỹ thuật sau có thể cho độ chính xác khác nhau:

| Cách phân tích | Thông tin giữ được trong ví dụ `calculate` | Kết quả ở phép chia | Đánh đổi |
| --- | --- | --- | --- |
| Khoảng độc lập (*non-relational intervals*) | `x∈[1,2], y∈[2,3]` | `y-x∈[0,2]`, có thể cảnh báo | Nhanh, gọn, mất tương quan |
| Giữ từng nhánh (*path-sensitive/disjunctive states*) | `(1,2)` hoặc `(2,3)` | Cả hai nhánh đều cho `1` | Nhiều trạng thái, dễ bùng nổ đường đi |
| Miền quan hệ (*relational abstract domain*) | Có thể giữ bất biến `y-x=1` | Chứng minh mẫu số không bằng 0 | Chi phí phân tích/biểu diễn lớn hơn |
| Phân tích ký hiệu và kiểm tra ràng buộc (*symbolic reasoning/SMT*) | Giữ điều kiện của các nhánh | Truy vấn `y-x=0` có thể được chứng minh vô nghiệm | Phụ thuộc mô hình và giới hạn tài nguyên |
| Suy luận ngược từ điểm báo (*backward refinement*) | Dùng điều kiện gây lỗi để truy ngược đến đầu vào | Loại đường gây lỗi nếu các ràng buộc mâu thuẫn | Tốn thêm công; không luôn thực hiện được |

### 7.1. Phân tích nhạy đường đi

Giữ riêng hai cặp:

```text
T: (x=1, y=2) -> y-x=1
F: (x=2, y=3) -> y-x=1
```

Sau khi tính hiệu trên từng nhánh, analyzer có thể hợp nhất thành một miền hằng số `diff = 1`. Trong ví dụ này, điều đó đủ để chứng minh phép chia không có mẫu số 0.

### 7.2. Miền quan hệ

Ngay cả khi không giữ các cặp cụ thể, một miền đủ khả năng biểu diễn quan hệ tuyến tính có thể lưu:

```text
y = x + 1
1 <= x <= 2
```

Suy ra `y-x=1` trực tiếp. Các miền quan hệ như *difference constraints*, *octagons* hoặc *polyhedra* có khả năng biểu diễn một số quan hệ giữa các biến, nhưng năng lực cụ thể khác nhau theo miền và cách triển khai. Không nên mặc định mọi bộ phân tích dùng miền quan hệ đều giải được mọi biểu thức Java phức tạp.

### 7.3. Làm rõ bất biến bằng cách tính trước khi hợp nhất

Có thể viết lại phương thức để thông tin cần cho phép chia được tạo **trên từng nhánh**, trước khi hợp nhất:

```java
public static int calculateClearer(boolean first) {
    int gap;
    if (first) {
        int x = 1;
        int y = 2;
        gap = y - x; // 1
    } else {
        int x = 2;
        int y = 3;
        gap = y - x; // 1
    }
    return 100 / gap;
}
```

Một analyzer dùng miền hằng số hoặc khoảng có thể suy ra `gap ∈ [1,1]` trên cả hai nhánh rồi join vẫn cho `[1,1]`. Cách viết này **không bảo đảm mọi công cụ sẽ im lặng**, nhưng thể hiện trực tiếp bất biến cần thiết và thường giúp cả người review lẫn công cụ.

Đây là phép biến đổi hợp lệ cho ví dụ thuần túy trên. Với mã thật, trước khi refactor cần kiểm tra thứ tự tính toán, ngoại lệ, side effect, overflow và mọi thay đổi hợp đồng; không nên thay đổi chương trình chỉ để che cảnh báo.

### 7.4. Giới hạn của việc “thêm guard”

Một guard như `if (gap == 0) throw ...;` có thể làm công cụ thấy đường nguy hiểm được kiểm soát. Nhưng guard không chứng minh mô hình ban đầu đúng hay sai: nó làm **thay đổi đường xử lý nếu mẫu số 0 xuất hiện**. Trong bài này, ta đã có thể chứng minh mẫu số luôn là 1; cách điều tra tốt trước hết là chứng minh bất biến và kiểm tra phạm vi áp dụng của nó.

Đặc biệt, `assert gap != 0;` không phải thay thế tự động cho validation runtime, vì **Java assertions có thể bị tắt** khi ứng dụng chạy. Đừng dựa vào assertion để bảo vệ dữ liệu không đáng tin cậy nếu hợp đồng đòi hỏi kiểm tra luôn hoạt động.

## 8. Join, widening và những nguồn gây xấp xỉ khác

Trạng thái giả trong ví dụ được tạo bởi **join trong miền khoảng độc lập**. Nhưng đây không phải nguồn duy nhất gây mất độ chính xác:

- **Join** gộp thông tin từ nhiều predecessor của CFG. Nếu miền không biểu diễn được hợp chính xác, kết quả chứa trạng thái thừa.
- **Widening** ở vòng lặp có thể nới rộng miền hơn join để đạt hội tụ. Nó cũng có thể thêm giá trị không thực.
- **Trộn ngữ cảnh gọi hàm** (*context-insensitive analysis*) có thể gộp kết quả của nhiều caller rồi gán những quan hệ sai cho từng điểm gọi.
- **Mô hình heap/alias thô** có thể xem hai tham chiếu là cùng đối tượng dù thực tế chúng khác nhau.
- **Ước lượng call graph** có thể chứa các đích gọi không bao giờ xuất hiện ở runtime, hoặc thiếu đích khi mô hình không đủ.
- **Mô hình thư viện** có thể dùng giả định rộng về giá trị trả về, khả năng null, ngoại lệ hoặc dữ liệu không tin cậy.

Đừng kết luận “lỗi là do join” khi chưa xác định **đầu tiên** thông tin nào bị mất. Với một cảnh báo liên phương thức, nguyên nhân có thể xuất hiện ở mô hình lời gọi trước khi đi tới điểm hợp nhất.

Trong phân tích dựa trên miền khoảng, `join` thường cho cận trên bé nhất bao phủ hai khoảng; `widening` có thể chủ động đẩy cận tới giá trị vô hạn hoặc đến ngưỡng có sẵn. Hai toán tử có mục đích khác nhau, dù đều có khả năng làm giảm độ chính xác.

## 9. Phân biệt false positive và lỗi thật

Hãy thay đổi ví dụ chỉ một chút:

```java
static int hasRealRisk(boolean first) {
    int x;
    int y;
    if (first) {
        x = 1;
        y = 1; // Mẫu số bằng 0 thật sự
    } else {
        x = 2;
        y = 3;
    }
    return 100 / (y - x);
}
```

Khi `first=true`, `y-x=0` và Java ném `ArithmeticException`. Đây là **đường đi khả thi**; cảnh báo chia cho 0 là *true positive* nếu rule mô tả đúng nguy cơ. Việc analyzer vẫn phải join hay mở rộng khoảng **không làm mất sự thật** rằng một đầu vào cụ thể gây lỗi.

| Câu hỏi kiểm tra | `calculate` ban đầu | `hasRealRisk` |
| --- | --- | --- |
| Có trạng thái thật với `y-x=0`? | Không | Có, khi `first=true` |
| Có đầu vào tái hiện `ArithmeticException`? | Không | Có |
| Analyzer chỉ thấy khoảng chứa 0 thì đã đủ kết luận lỗi thật? | Chưa | Chưa; cần kiểm tra đường cụ thể |
| Sau khi kiểm tra đường nhánh, đánh giá cảnh báo chia cho 0 | False positive | True positive |

**Không thấy lỗi khi chạy một vài test** cũng không chứng minh cảnh báo sai. Trong ví dụ `calculate`, ta chứng minh được tính an toàn bằng cách xét hết hai khả năng của tham số boolean và toàn bộ câu lệnh; đối với hệ thống có đầu vào lớn, trạng thái đối tượng, luồng song song hoặc thư viện, chứng minh này khó hơn nhiều.

## 10. Thực hành kiểm chứng ví dụ Java

Các đoạn kiểm thử JUnit 5 sau minh họa hai lần chạy của phương thức an toàn và một lần chạy gây lỗi của biến thể:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class AbstractStateDemoTest {
    @Test
    void bothBranchesOfSafeExampleReturnOneHundred() {
        assertEquals(100, AbstractStateDemo.calculate(true));
        assertEquals(100, AbstractStateDemo.calculate(false));
    }

    @Test
    void changedExampleReallyCanDivideByZero() {
        assertThrows(ArithmeticException.class,
                () -> hasRealRisk(true));
    }

    private static int hasRealRisk(boolean first) {
        int x, y;
        if (first) {
            x = 1;
            y = 1;
        } else {
            x = 2;
            y = 3;
        }
        return 100 / (y - x);
    }
}
```

Hai giá trị `true`/`false` bao phủ toàn bộ miền đầu vào của **phương thức minh họa `calculate`**, nhưng giá trị của việc kiểm thử vẫn phụ thuộc vào bản build đang chạy và những gì phép kiểm thử quan sát. Để đánh giá một cảnh báo trong code production, cần kiểm tra cả đường dữ liệu, môi trường, các entry point và hợp đồng API; không suy rộng kết quả từ ví dụ đơn giản.

Nếu một analyzer phát cảnh báo tại `return 100 / (y - x);`, hãy ghi:

```text
Rule: possible division by zero
Sink: phép chia 100 / (y - x)
Trạng thái từng nhánh: (1,2) hoặc (2,3)
Trạng thái phân tích sau join: x∈[1,2], y∈[2,3]
Nguồn trạng thái giả: mất quan hệ y=x+1 tại join
Phản chứng: ở cả hai nhánh, y-x=1
Quyết định cho ví dụ này: false positive
```

Một hồ sơ điều tra cụ thể như vậy tốt hơn việc chỉ ghi “công cụ báo sai”, vì người khác có thể kiểm tra lại sau khi mã hoặc cấu hình phân tích thay đổi.

## 11. Quy trình đọc cảnh báo xuất phát từ trạng thái giả

Trong IDE, khi build và trong CI, hãy tiến hành có thứ tự:

1. **Đọc rule và điểm báo lỗi.** Xác định thao tác nhạy cảm (*sink*), ví dụ phép chia, dereference, truy vấn SQL, kiểm tra kích thước hoặc đường sử dụng dữ liệu đã bị taint.
2. **Tìm mọi đường đi đến sink.** Dựa trên CFG, đối chiếu nhánh, vòng lặp, ngoại lệ và phương thức được gọi. Đừng suy ra đường khả thi chỉ từ hình dạng CFG.
3. **Ghi từng trạng thái trước điểm hội tụ.** Trong ví dụ: `(1,2)` và `(2,3)`. Với code thật, ghi thêm điều kiện đường đi, ràng buộc tham số và bất biến liên quan.
4. **Xác định mô hình trừu tượng.** Công cụ đang dùng khoảng, nullness, taint, constant propagation hay miền quan hệ? Có tính *path-sensitive* hoặc *context-sensitive* không?
5. **Kiểm tra join và phép tính tiếp theo.** Tìm chính xác thông tin mất: tập giá trị rời rạc, tương quan giữa biến, nguồn của dữ liệu, alias hoặc điều kiện giữ an toàn.
6. **Tìm phản ví dụ thực tế.** Nếu tool cho đường lỗi, thử thỏa đồng thời các điều kiện đó. Với ví dụ, yêu cầu `x=y` mâu thuẫn với gán trên mọi nhánh.
7. **Xét ngữ nghĩa Java đầy đủ.** Kiểm tra overflow của `int`/`long`, ép kiểu, chia nguyên, ngoại lệ, thay đổi trên heap và thư viện nếu chúng có liên quan. Trong ví dụ số nhỏ này không có overflow.
8. **Phân loại có căn cứ.** Có đường thực gây lỗi thì sửa; nếu chứng minh bất khả thi, cân nhắc cải thiện mô hình, viết lại mã để bộc lộ invariant hoặc suppress có phạm vi hẹp và lời giải thích.
9. **Đối chiếu artifact.** Với công cụ đọc bytecode, bảo đảm class file đang quét khớp source và dependency. Lưu rule ID, phiên bản analyzer, commit và đường luồng dữ liệu nếu công cụ cung cấp.
10. **Ngăn tái diễn.** Thêm ca kiểm thử biên cần thiết và lưu bằng chứng trong review. Khi đổi logic nhánh hoặc hợp đồng đầu vào, kiểm tra lại kết luận false positive cũ.

Ví dụ trường hợp tương tự trong bảo mật: một phân tích taint gộp luồng từ input không tin cậy với dữ liệu đã được kiểm tra có thể xem dữ liệu đi tới sink vẫn có nguy cơ. Có những đường nguy hiểm thật và cũng có đường chỉ tồn tại trong mô hình xấp xỉ; muốn đánh giá phải lần theo **source → các nhánh/biến đổi → sink** cùng điều kiện đường đi, không chỉ nhìn nhãn “tainted”.

## 12. Tự kiểm tra

**Câu 1.** Tại sao `(x=2,y=2)` là trạng thái giả trong phương thức `calculate`?

**Đáp án:** `x=2` chỉ xảy ra ở nhánh `else`, nơi `y=3`; `y=2` chỉ xảy ra ở nhánh `if`, nơi `x=1`. Một lần chạy không thể lấy giá trị của hai nhánh khác nhau.

**Câu 2.** Sau khi join hai khoảng của từng biến, mẫu số được analyzer ước lượng bằng khoảng nào?

**Đáp án:** `y-x ∈ [2,3]-[1,2]=[0,2]`. Số 0 là khả năng do xấp xỉ, không phải giá trị mẫu số thật.

**Câu 3.** Nếu analyzer lưu đầy đủ tập cặp `{(1,2),(2,3)}` thì còn cảnh báo chia cho 0 trong ví dụ không?

**Đáp án:** Không cần cảnh báo từ hai trạng thái này, vì `y-x=1` trên cả hai cặp. Kết quả cụ thể của một công cụ còn tùy rule và các giả định của nó.

**Câu 4.** Có thể kết luận một cảnh báo là false positive ngay khi thấy miền khoảng chứa trạng thái giả không?

**Đáp án:** Chưa. Phải xác định cảnh báo dựa vào trạng thái nào và có tồn tại **đường thực khác** gây vấn đề hay không. Một miền trừu tượng có thể đồng thời chứa trạng thái giả và trạng thái lỗi thật.

**Câu 5.** Trạng thái giả khác gì với runtime bug?

**Đáp án:** Trạng thái giả được công cụ biểu diễn nhưng không thể xuất hiện trong bất kỳ lần thực thi hợp lệ nào của phạm vi đã xét; runtime bug có đường thực thi cụ thể gây vi phạm. Một trạng thái giả có thể khiến công cụ báo sai, nhưng không tự gây lỗi runtime.

**Câu 6.** Làm thế nào giữ được bất biến `y-x=1` khi hợp nhất?

**Đáp án:** Có thể giữ hai trạng thái theo đường đi, dùng miền trừu tượng quan hệ đủ diễn đạt `y-x=1`, suy luận ký hiệu hoặc tính hiệu trong từng nhánh trước khi join.

**Câu 7.** Tại sao “kết quả phân tích sound” vẫn có thể báo sai?

**Đáp án:** Sound over-approximation bao phủ mọi trạng thái thật và có thể chứa thêm trạng thái giả. Cảnh báo dựa trên trạng thái giả là false positive, dù mô hình vẫn bao phủ an toàn tập hành vi thật.

**Câu 8.** Trong `hasRealRisk`, giá trị nào chứng minh nguy cơ chia cho 0 là thật?

**Đáp án:** `first=true` tạo `x=1, y=1`, nên mẫu số bằng 0 và Java ném `ArithmeticException`.

## Ghi nhớ

- **Trừu tượng hóa có thể tạo trạng thái không thực** khi miền được chọn không giữ đủ thông tin của tập trạng thái cụ thể.
- **Join các khoảng độc lập có thể mất tương quan:** trong ví dụ, trạng thái thật chỉ là `(1,2)` hoặc `(2,3)`, nhưng mô hình thêm `(2,2)` và suy ra mẫu số có thể bằng 0.
- **Có trạng thái giả không tự đồng nghĩa có cảnh báo sai**; false positive xảy ra khi rule kết luận có nguy cơ từ một đường không khả thi.
- **Phân tích sound over-approximation bảo toàn khả năng thực**, có thể đánh đổi bằng cảnh báo thừa. Phân tích theo đường đi/quan hệ giúp giữ độ chính xác hơn, nhưng thường tốn tài nguyên.
- **Điều tra cảnh báo bằng trạng thái của từng nhánh và invariant**, đối chiếu với ngữ nghĩa Java, rule, artifact và điều kiện thực thi trước khi sửa hoặc suppress.
