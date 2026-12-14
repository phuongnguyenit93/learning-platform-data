# Theo dõi dữ liệu qua ví dụ gán, rẽ nhánh và vòng lặp

Cùng một biến Java có thể được gán nhiều lần, mỗi nhánh `if` có thể đưa tới một giá trị khác, còn vòng `while` có thể đi qua một phép gán không lần nào, một lần hoặc nhiều lần. Khi lập trình viên hỏi “giá trị nào có thể đến được dòng này?”, công cụ phân tích tĩnh phải xem xét **toàn bộ những đường điều khiển có thể dẫn tới điểm dùng** và cách các câu lệnh thay đổi trạng thái trên từng đường.

Bài học thuộc chương **Luồng dữ liệu** trong mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Qua các ví dụ Java cụ thể, chúng ta sẽ theo dõi **phép định nghĩa biến đến nơi sử dụng** (*reaching definitions*), **trạng thái nullness**, và quá trình **gộp trạng thái tại nhánh, lặp đến điểm cố định ở vòng lặp**. Kỹ năng này là nền tảng để giải thích cảnh báo lỗi, nguy cơ bảo mật và false positive của công cụ phân tích Java trong IDE, build và CI.

## 1. Theo dõi dữ liệu là theo dõi thông tin gì?

Trong một phương thức, phân tích luồng dữ liệu thường tính các **fact** ở trước và sau mỗi câu lệnh hoặc khối cơ bản. “Fact” có thể là một tập các phép gán, trạng thái có/không thể `null`, tập biến còn được sử dụng trong tương lai, hoặc dấu vết dữ liệu chưa tin cậy.

Hai câu hỏi khác nhau có thể dùng **cùng một CFG**:

- **Reaching definitions:** những phép gán nào có thể cung cấp giá trị cho biến tại điểm đang xét?
- **Nullness:** biến chắc chắn khác `null`, chắc chắn `null` hay có thể là cả hai?

Chẳng hạn:

~~~java
String name = input;      // D0: định nghĩa name
name = "guest";           // D1: định nghĩa lại name
System.out.println(name); // U: điểm sử dụng
~~~

Ở `U`, phép gán `D1` đã thay thế (*kill*) `D0`, nên **chỉ `D1` tới được U** theo luồng bình thường. Phân tích nullness cũng suy ra `name` chắc chắn khác `null` vì chuỗi literal `"guest"` là tham chiếu không null.

Nếu chỉ biết tên biến xuất hiện ở những dòng nào mà không tính thứ tự thực thi và các nhánh, ta có thể kết luận sai rằng `D0` vẫn là nguồn giá trị hiện tại.

### Cấu trúc tính toán

~~~mermaid
flowchart TD
    A["Mã Java / bytecode"] --> B["CFG: nút và cạnh"]
    B --> C["Trạng thái IN trước mỗi nút"]
    C --> D["Hàm truyền của câu lệnh"]
    D --> E["Trạng thái OUT sau mỗi nút"]
    E --> F{"Có nhiều đường đi hoặc cạnh quay lại?"}
    F -->|Có| G["Gộp trạng thái và xét lại nút"]
    G --> C
    F -->|Không / đã ổn định| H["Facts tại điểm dùng"]
    H --> I["Luật kiểm tra và finding"]
~~~

Sơ đồ là khái niệm; vòng quay lại biểu thị quá trình phân tích lại **khi trạng thái thay đổi**, không phải chương trình thật cứ thực thi mã nguồn theo đồ thị này.

Với phân tích tiến (*forward analysis*):

~~~text
IN[B]  = MERGE(OUT[P] với các predecessor P của B)
OUT[B] = TRANSFER_B(IN[B])
~~~

- `IN[B]`: thông tin đúng hoặc có thể đúng trước khối `B`.
- `OUT[B]`: thông tin sau khi xử lý khối `B`.
- `TRANSFER_B`: quy tắc mô tả lệnh trong khối biến đổi fact ra sao.
- `MERGE`: toán tử kết hợp fact khi nhiều cạnh đi vào cùng nút.

Tại Entry, công cụ cần trạng thái ban đầu riêng; cách khởi tạo các nút khác phụ thuộc miền fact và thuật toán. Các công thức trên mô tả **khung**, chưa quy định mọi phân tích phải dùng cùng một phép gộp.

## 2. Ví dụ gán: khi nào phép gán cũ hết hiệu lực?

Xét:

~~~java
static int shippingCost(boolean express) {
    int fee = 10;     // D0
    fee = fee + 5;    // D1
    return fee;       // U
}
~~~

Theo thứ tự:

1. Sau `D0`, `fee` đến từ `D0` và có giá trị `10`.
2. Ở vế phải `fee + 5` của `D1`, giá trị được **đọc** vẫn đến từ `D0`.
3. Sau khi `D1` hoàn tất, `fee` được định nghĩa lại bởi `D1` và có giá trị `15`.
4. Ở `return fee`, tập reaching definitions của `fee` là `{D1}`.

Chú ý: tham số `express` không ảnh hưởng kết quả trong đoạn mã này; điều đó không thay đổi cách phân tích các định nghĩa của `fee`.

| Điểm chương trình | Reaching definitions của `fee` | Giá trị cụ thể nếu tính hằng |
| --- | --- | --- |
| Trước `D0` | Chưa có định nghĩa cục bộ phù hợp | Chưa có |
| Sau `D0` | `{D0}` | `10` |
| Đọc vế phải `fee + 5` trong `D1` | `{D0}` | `10` |
| Sau `D1` | `{D1}` | `15` |
| Tại `U` | `{D1}` | `15` |

**Reaching definitions** và **constant propagation** là hai phép phân tích khác nhau: `{D1}` cho biết **địa điểm định nghĩa**, còn `15` là **giá trị** được suy ra. Biết địa điểm phép gán không có nghĩa luôn biết giá trị.

### GEN và KILL của phép gán

Một mô hình reaching definitions thường dùng công thức:

~~~text
OUT[B] = GEN[B] ∪ (IN[B] \ KILL[B])
~~~

Giả sử `B` là khối chỉ chứa `fee = fee + 5`:

- `GEN[B] = {D1}`: khối tạo ra định nghĩa mới `D1`.
- `KILL[B]`: các định nghĩa cũ khác của cùng biến `fee` bị ghi đè.
- Kết quả sau `B` là `{D1}`, dù trước đó `fee` có thể đến từ `D0`.

Với khối gồm nhiều câu lệnh, `GEN` chứa những định nghĩa được sinh ra **và còn tới được cuối khối**, không đơn giản là mọi phép gán xuất hiện trong khối.

## 3. Ví dụ rẽ nhánh: cùng điểm dùng, nhiều nguồn giá trị

Xét một phương thức có hai nhánh đều gán `fee`:

~~~java
static int shippingCost(boolean express) {
    int fee = 10;    // D0
    if (express) {
        fee = 25;    // D1
    } else {
        fee = 5;     // D2
    }
    return fee;      // U
}
~~~

~~~mermaid
flowchart TD
    E([Entry]) --> B0["D0: fee = 10"]
    B0 --> Q{"express?"}
    Q -->|true| B1["D1: fee = 25"]
    Q -->|false| B2["D2: fee = 5"]
    B1 --> J["J: nhập hai nhánh"]
    B2 --> J
    J --> U["U: return fee"]
    U --> X([Exit])
~~~

Theo dõi đến điểm `U`:

| Đường đi | Định nghĩa trước `U` | Giá trị `fee` |
| --- | --- | --- |
| `express == true` | `D1` | `25` |
| `express == false` | `D2` | `5` |
| Gộp hai đường | `{D1, D2}` | `5` hoặc `25` |

`D0` **không** tới `U` vì bất kể nhánh nào được chọn cũng có phép gán `fee` mới. Đây là kết quả quan trọng: **phép gán có trong mã nguồn không đồng nghĩa định nghĩa đó còn tới được điểm sử dụng**.

### Thử bỏ nhánh else

~~~java
static int shippingCost(boolean express) {
    int fee = 10;   // D0
    if (express) {
        fee = 25;   // D1
    }
    return fee;     // U
}
~~~

Lúc này nhánh `express == false` đi thẳng từ `D0` tới `U`, nên `IN[U] = {D0, D1}`. Một thay đổi nhỏ ở CFG đã làm tập reaching definitions khác hẳn.

### Phép gộp của phân tích may

Reaching definitions là ví dụ kinh điển của **may analysis**: phép gán xuất hiện trong tập kết quả nếu nó có thể đến điểm sử dụng trên **ít nhất một đường đi**. Vì thế, tại nút nhập nhánh, ta thường dùng **hợp tập hợp**:

~~~text
IN[J] = OUT[nhánh_true] ∪ OUT[nhánh_false]
~~~

Nhưng với thuộc tính **phải đúng trên mọi đường đi** (*must analysis*), phép gộp có thể là **giao** hoặc một toán tử tương đương theo miền đã chọn. Ví dụ, tính chất “biến chắc chắn đã được gán” đòi xem mọi predecessor, không chỉ một nhánh. Không nên áp dụng máy móc phép hợp của reaching definitions cho mọi bài toán.

## 4. Một ví dụ đầy đủ: gán, điều kiện và vòng lặp cùng xuất hiện

Ta cần chọn tên cuối cùng khác `null` trong danh sách. Nếu danh sách trống hoặc toàn giá trị `null`, trả về tên mặc định. Đoạn mã Java dưới đây cố ý viết `while` tường minh để dễ theo dõi:

~~~java
import java.util.List;
import java.util.Objects;

public final class NameSelector {
    public static String lastValid(List<String> names) {
        Objects.requireNonNull(names, "names");
        String chosen = "unknown";     // D0: khởi tạo chosen
        int index = 0;                 // I0: khởi tạo index

        while (index < names.size()) {
            String candidate = names.get(index);
            if (candidate != null) {
                chosen = candidate;    // D1: định nghĩa lại chosen
            }
            index++;                   // I1: định nghĩa lại index
        }

        return chosen.trim();          // U: dùng chosen
    }
}
~~~

**Giả định để phân tích dễ theo dõi:** xét những đường hoàn thành bình thường, `names` không bị thay đổi đồng thời trong lúc duyệt, `names.get(index)` có thể trả `null` nhưng không phát sinh ngoại lệ trong những lượt truy cập hợp lệ. Ngoại lệ và thay đổi đồng thời cần mô hình riêng nếu muốn phân tích đầy đủ.

### 4.1. Dựng CFG

~~~mermaid
flowchart TD
    E([Entry]) --> PRE["Kiểm tra names khác null"]
    PRE --> D0["D0: chosen = unknown; I0: index = 0"]
    D0 --> H{"H: index < names.size()?"}
    H -->|false| U["U: return chosen.trim()"]
    H -->|true| C["C: candidate = names.get(index)"]
    C --> Q{"Q: candidate != null?"}
    Q -->|true| D1["D1: chosen = candidate"]
    Q -->|false| S["Giữ nguyên chosen"]
    D1 --> INC["I1: index++"]
    S --> INC
    INC --> H
    U --> X([Normal exit])
~~~

Ở đây:

- `D0` và `D1` là hai **vị trí định nghĩa** của `chosen`.
- `H` là **đầu vòng lặp** (*loop header*), nhận luồng từ phép khởi tạo và cạnh quay lại.
- `Q` tạo hai nhánh: nhánh đúng gán lại `chosen`, nhánh sai giữ nguyên.
- `U` nằm **sau vòng lặp**, có thể được đi tới ngay (danh sách trống) hoặc sau nhiều lượt.

Đồ thị thuần điều khiển cho phép nhiều đường. Phân tích dữ liệu trả lời **định nghĩa nào** và **trạng thái nào** còn khả thi tại `U`.

### 4.2. Theo dõi reaching definitions của chosen

Trong ví dụ, ta chỉ theo dõi **biến chosen**; các phép định nghĩa `index` và `candidate` được xét riêng nếu cần.

| Điểm | Định nghĩa `chosen` có thể tới | Giải thích |
| --- | --- | --- |
| Sau `D0`, trước lượt lặp đầu | `{D0}` | Chỉ mới gán `"unknown"` |
| Sau `D1` trên nhánh `candidate != null` | `{D1}` | Phép gán trong nhánh ghi đè nguồn giá trị trước |
| Sau nhánh `candidate == null` | Giữ nguyên tập từ đầu nhánh | Không có phép gán mới cho `chosen` |
| Khi quay lại `H` | Có thể là `{D0, D1}` khi xét tất cả lượt | Vòng có thể chưa bao giờ gán lại hoặc đã gán ít nhất một lần |
| Tại `U` sau vòng | `{D0, D1}` | Không có tên hợp lệ thì giữ `D0`; có tên hợp lệ thì nguồn cuối là một lần thực thi `D1` |

**Một định nghĩa `D1` có thể chạy nhiều lần** nhưng trong reaching definitions, nó vẫn là **một vị trí câu lệnh**. Tập `{D0, D1}` không nói có bao nhiêu phần tử hợp lệ, cũng không cho biết lần lặp nào gán giá trị cuối cùng.

Đọc các trường hợp thực thi:

| Danh sách đầu vào | Chuỗi giá trị chosen sau từng phần tử | Kết quả |
| --- | --- | --- |
| `[]` | Không có lượt lặp; giữ `"unknown"` | `"unknown"` |
| `[null, null]` | `"unknown" → "unknown" → "unknown"` | `"unknown"` |
| `[" Mai ", null]` | `"unknown" → " Mai " → " Mai "` | `"Mai"` |
| `["An", "Binh"]` | `"unknown" → "An" → "Binh"` | `"Binh"` |

Đây là những **vết chạy cụ thể**. Phân tích tĩnh phải tính một kết quả bao phủ các khả năng tương ứng mà không cần chạy chương trình với từng danh sách.

### 4.3. Theo dõi nullness trên cùng CFG

Bây giờ thay fact `{D0, D1}` bằng miền `NULL / NON_NULL / MAYBE_NULL`. Suy luận tại các điểm:

| Điểm chương trình | chosen | candidate | Cơ sở |
| --- | --- | --- | --- |
| Sau `chosen = "unknown"` | `NON_NULL` | Chưa khai báo ở lượt hiện tại | Literal chuỗi là non-null |
| Sau `candidate = names.get(index)` | `NON_NULL` | `MAYBE_NULL` | Phần tử `List<String>` có thể null |
| Nhánh `candidate != null` đúng | `NON_NULL` | `NON_NULL` | Điều kiện nhánh đã tinh chỉnh candidate |
| Sau `chosen = candidate` | `NON_NULL` | `NON_NULL` | Chỉ gán từ candidate đã được kiểm tra |
| Nhánh `candidate != null` sai | `NON_NULL` | `NULL` | chosen không bị thay đổi |
| Sau điểm nhập nhánh, trước `index++` | `NON_NULL` | Tùy đường đi | Cả hai nhánh đều giữ chosen non-null |
| Tại `U: chosen.trim()` | `NON_NULL` | Không dùng nữa | Tính chất non-null được giữ qua mọi lượt |

Do đó, xét luồng bình thường và các giả định đã nêu, `chosen.trim()` **không có nguy cơ dereference null**. Dù reaching definitions cho biết giá trị có thể đến từ hai phép gán, nullness cho biết **cả hai nguồn đều an toàn theo thuộc tính đang kiểm tra**.

Hai phép phân tích trả lời hai câu hỏi khác nhau. Không thể suy ra nullness chỉ từ số phần tử trong tập reaching definitions.

### 4.4. Thay một dòng và thấy tác động

Giả sử đổi nhánh thành:

~~~java
if (candidate == null) {
    chosen = candidate; // D1: gán chính giá trị null
}
~~~

Khi danh sách chứa `null`, `chosen` có thể trở thành `null` và được sử dụng sau vòng lặp. Tại điểm nhập nhánh, thông tin nullness phải gộp:

~~~text
Nhánh gán chosen = candidate:   NULL
Nhánh giữ chosen không đổi:     NON_NULL hoặc MAYBE_NULL
Kết quả gộp cần bao phủ:        MAYBE_NULL
~~~

Khi tới `chosen.trim()`, một luật phát hiện dereference có thể đưa ra cảnh báo **có căn cứ**: đường `candidate == null → chosen = null → thoát vòng → trim()` có thể xảy ra.

Trong các lượt lặp về sau, `chosen` có thể tiếp tục `null` hoặc được gán lại; muốn khẳng định tại `U` phải tính đến mọi lượt lặp và điều kiện thoát. Đây chính là lý do phải tính trạng thái trên **toàn bộ CFG**, kể cả cạnh quay lại.

## 5. Vì sao vòng lặp cần phân tích nhiều lượt?

Ở đầu vòng `H`, có hai nguồn đi vào:

1. **Cạnh từ phép khởi tạo**: `chosen` đang do `D0` định nghĩa.
2. **Cạnh từ cuối thân vòng**: `chosen` có thể do `D0` hoặc `D1` định nghĩa.

Vì đầu vòng phụ thuộc vào trạng thái cuối thân, mà cuối thân lại phụ thuộc vào đầu vòng, ta cần giải hệ phương trình luồng dữ liệu. Một vòng lặp `worklist` lặp tới khi trạng thái không đổi.

Ví dụ tiến trình minh họa của **reaching definitions dành riêng cho chosen**:

| Lượt phân tích | Fact tại đầu H | Fact có thể đi ngược từ thân vòng | Fact mới tại H |
| --- | --- | --- | --- |
| Khởi tạo | `{D0}` từ Entry | Chưa tính | `{D0}` |
| Lần cập nhật 1 | `{D0}` | `{D0, D1}` (nhánh bỏ qua D1 hoặc đi qua D1) | `{D0, D1}` |
| Lần cập nhật 2 | `{D0, D1}` | `{D0, D1}` | `{D0, D1}` (ổn định) |

Tập định nghĩa tại `H` đạt **điểm cố định** (*fixed point*): đi thêm một vòng cập nhật không tạo fact mới. Đây là điểm cố định trong **miền trừu tượng gồm các tập vị trí định nghĩa**, không phải kết luận vòng lặp Java chỉ chạy hai lần.

~~~text
IN[H] = OUT[khởi_tạo] ∪ OUT[thân_vòng]
OUT[D1] = {D1}                 // D1 kill các định nghĩa cũ của chosen
OUT[nhánh_bỏ_qua] = IN[nhánh_bỏ_qua]
~~~

Trong bài toán reaching definitions hữu hạn, số vị trí định nghĩa có hạn và các hàm truyền/merge đơn điệu phù hợp cho phép thuật toán worklist hội tụ. Với các miền có thể tăng vô hạn, như khoảng giá trị số, công cụ có thể cần **widening** để hội tụ.

### Vòng lặp có thể chạy 0 lần

Tại `H`, nếu `names.size() == 0`, nhánh `false` đưa ngay tới `U`; `D1` chưa từng thực thi. Điều này giải thích vì sao `D0` **không thể bị loại** khỏi tập reaching definitions tại `U` chỉ vì trong thân vòng có phép gán `D1`.

Ngay cả khi danh sách không rỗng, nhánh `candidate != null` có thể sai ở mọi lượt. Vì vậy vẫn có đường đi tới `U` với nguồn giá trị `D0`.

### Vòng lặp có thể chạy nhiều lần

Nếu có nhiều tên khác null, `D1` có thể thực thi nhiều lần. Reaching definitions ở mức vị trí gán không đếm số lần và không ghi lại chỉ số cuối cùng. Muốn chứng minh “lần gán cuối cùng lấy phần tử hợp lệ ở chỉ số lớn nhất”, cần thêm thông tin về quan hệ giữa `index`, `candidate`, thứ tự duyệt và các ràng buộc vòng lặp.

Độ chính xác phụ thuộc **miền trạng thái và tính nhạy theo đường đi**, không chỉ phụ thuộc cấu trúc CFG.

## 6. Minh họa phân tích giá trị số qua một vòng while

Ngoài tập định nghĩa, ta có thể theo dõi **khoảng giá trị** (*interval analysis*) của biến số.

~~~java
static int countToThree() {
    int i = 0;
    while (i < 3) {
        i++;
    }
    return i;
}
~~~

Những trạng thái chạy cụ thể tại điểm kiểm tra `i < 3` là `i = 0`, `1`, `2` và `3`. Một bộ phân tích khoảng có thể tính các xấp xỉ:

| Bước cập nhật đầu vòng | Khoảng i tại đầu vòng (bao phủ các lượt đã xét) |
| --- | --- |
| Ban đầu, chỉ từ `i = 0` | `[0, 0]` |
| Sau khi tính một vòng | `[0, 1]` |
| Sau khi tính thêm vòng | `[0, 2]` |
| Khi đã bao phủ các lượt | `[0, 3]` |
| Xét lại dưới điều kiện `i < 3` | `[0, 3]`, ổn định với ví dụ này |

Ở cạnh điều kiện **đúng**, bộ phân tích có thể tinh chỉnh `i ∈ [0, 2]`; sau `i++`, `i ∈ [1, 3]`; gộp với `[0, 0]` từ phép khởi tạo được `[0, 3]`. Trên cạnh điều kiện **sai**, kết hợp `i ≥ 3` với `[0, 3]` cho `i = 3`, tức là giá trị ở `return`.

Ở ví dụ nhỏ này, có thể đạt kết quả chính xác mà không phải dùng widening. Với vòng lặp tăng không có cận rõ hoặc số lần lặp rất lớn, việc mở rộng khoảng có thể không ổn định trong số bước phân tích chấp nhận được; các công cụ sử dụng chiến lược hội tụ phù hợp.

**Lưu ý về số nguyên Java:** diễn giải khoảng phải tôn trọng kiểu và khả năng tràn số. Đoạn mã trên chỉ đi từ `0` tới `3` nên không có tràn; không được tùy tiện áp dụng suy luận số nguyên toán học cho mọi vòng lặp `int`.

## 7. Nhánh, join và điều kiện đường đi quyết định độ chính xác

Một đường trên CFG có thể kết nối về mặt đồ thị nhưng **không khả thi** do giá trị của biến. Xét:

~~~java
static int lengthIfPresent(String input) {
    boolean present = input != null;
    if (present) {
        return input.length();
    }
    return 0;
}
~~~

Ở nhánh `present == true`, `input` chắc chắn khác `null`. Một bộ phân tích đủ chính xác theo dõi quan hệ `present ↔ (input != null)` sẽ không báo NPE tại `input.length()`.

Nhưng một miền **không lưu quan hệ giữa hai biến** có thể ghi riêng:

~~~text
input   = MAYBE_NULL
present = TRUE_OR_FALSE
~~~

Sau khi chọn nhánh `present == true`, nếu công cụ không nối sự kiện này với `input` thì `input` vẫn được mô hình hóa là `MAYBE_NULL`. Kết quả là một **false positive** khả dĩ.

Ở ví dụ `lastValid`, không cần theo dõi quan hệ phức tạp: phép gán `chosen = candidate` nằm trực tiếp trong nhánh `candidate != null`. Tuy vậy, nếu công cụ gộp trạng thái quá sớm hoặc không tinh chỉnh theo điều kiện, nó cũng có thể báo thừa.

Các mức nhạy thường gặp:

| Cách phân tích | Giữ thông tin gì | Đánh đổi |
| --- | --- | --- |
| Không nhạy theo đường đi | Fact chung tại một nút | Nhanh hơn, có thể báo thừa |
| Nhạy theo nhánh | Tinh chỉnh fact trên cạnh `true`/`false` | Chính xác hơn với kiểm tra điều kiện |
| Nhạy theo đường đi | Giữ một số điều kiện của các đường thực thi | Dễ tăng số trạng thái |
| Nhạy theo ngữ cảnh gọi | Phân biệt một số ngữ cảnh khi cùng phương thức được gọi | Tốn thêm chi phí phân tích liên phương thức |
| Nhạy theo đối tượng/alias | Phân biệt đối tượng hoặc quan hệ tham chiếu | Cần mô hình heap và quan hệ trỏ tới |

Không nhất thiết lúc nào mô hình càng chi tiết càng tốt: công cụ cần cân bằng chi phí, mức bao phủ và độ chính xác trên dự án thực tế.

## 8. Đối chiếu ba loại câu hỏi trên cùng ví dụ

Sử dụng lại `lastValid`:

| Phân tích | Fact tại `return chosen.trim()` | Điều kết luận được |
| --- | --- | --- |
| **Reaching definitions (may)** | `{D0, D1}` | Giá trị `chosen` có thể đến từ khởi tạo hoặc phép gán trong vòng |
| **Nullness** | `NON_NULL` | Receiver `chosen` không null theo các giả định đã nêu |
| **Constant propagation** | `UNKNOWN` hoặc một giá trị trừu tượng tương đương | Không biết chính xác chuỗi trả về chỉ từ chữ ký và dữ liệu đầu vào bất kỳ |
| **Liveness (backward)** | `chosen` live trước lời gọi `trim()` | Giá trị hiện tại của `chosen` còn được đọc tại `U` |
| **Taint analysis**, nếu áp dụng | Phụ thuộc việc dữ liệu `names` được đánh dấu và có nhánh `D1` | Kết quả có thể chịu ảnh hưởng dữ liệu ngoài nếu một phần tử khác null được chọn |

Một phân tích taint cần định nghĩa **nguồn (source)**, **quy tắc lan truyền** và **sink** để nói về rủi ro bảo mật. Việc một chuỗi có thể đến từ `names` không có nghĩa tự động có SQL injection: chỉ khi dữ liệu đi tới một thao tác nhạy cảm theo cách nguy hiểm và luật được cấu hình phù hợp mới có cơ sở cảnh báo.

### Reaching definitions không thay thế kiểm tra tài nguyên

Nếu biến lưu tài nguyên như `InputStream`, biết phép gán nào đến câu `return` không cho biết tài nguyên đã đóng. Cần theo dõi thêm trạng thái `OPEN/CLOSED/MAYBE_OPEN`, đường `throw`, lời gọi `close()`, và có thể cả alias.

Với mã Java, điều này đặc biệt quan trọng ở `try-with-resources`, vòng lặp có `break`/`continue` hoặc lời gọi có thể ném ngoại lệ.

## 9. Từ nguồn Java sang bytecode: điều gì ảnh hưởng kết quả?

Một công cụ kiểm tra `.java` có thể dựng AST rồi CFG. Một công cụ phân tích `.class` dựng CFG từ các lệnh JVM, nhánh nhảy và thông tin exception handler. Hai công cụ có thể áp dụng những miền fact tương tự nhưng khác nhau ở:

- **Đơn vị định nghĩa:** một phép gán nguồn có thể được hạ thành nhiều thao tác bytecode; biến cục bộ có thể tương ứng slot hoặc giá trị IR/SSA.
- **Thông tin kiểu và lời gọi:** bytecode giữ kiểu JVM và tham chiếu phương thức; generic, debug metadata và các chi tiết nguồn có thể được giữ ở thuộc tính bổ sung hoặc bị lược.
- **Ngoại lệ:** truy cập danh sách và lời gọi thư viện có thể có cạnh thoát bất thường; phân tích chỉ đường bình thường có phạm vi kết luận hẹp hơn.
- **Thông tin thư viện:** thiếu model cho `List.get`, annotation nullness hoặc phương thức framework có thể khiến suy luận kém chính xác.
- **Ánh xạ cảnh báo:** thông tin dòng/cột của nguồn giúp IDE hiển thị đúng điểm dùng; bytecode có thể thiếu vị trí nguồn chi tiết nếu không có metadata phù hợp.

Ở ví dụ `lastValid`, kết luận “`chosen` non-null khi gọi `trim()`” là về một đường thực thi bình thường của phương thức đã nêu. Nó không đồng nghĩa mọi cách gọi hoặc mọi trạng thái cạnh tranh của `List` đều đã được phân tích.

## 10. Cách tự kiểm tra một cảnh báo luồng dữ liệu trong IDE hoặc CI

Giả sử IDE cảnh báo tại một dòng sử dụng biến. Quy trình đọc kết quả:

1. **Xác định điểm dùng (use)**: câu lệnh nào đọc biến hoặc đưa dữ liệu đến sink?
2. **Xác định những vị trí định nghĩa (definitions)**: mọi phép gán có thể tới điểm dùng, kể cả trước vòng lặp và trong nhánh `else`.
3. **Vẽ hoặc lần theo CFG**: tìm điểm nhập nhánh, đầu vòng, cạnh quay lại, `break`, `continue`, `return`, cạnh ngoại lệ nếu có.
4. **Ghi fact IN/OUT**: sau mỗi phép gán, giá trị/trạng thái đã đổi thế nào? Tại điểm nhập nhánh, cách gộp có giữ mọi khả năng không?
5. **Xem vòng lặp đã được xử lý tới ổn định chưa**: phép gán trong vòng có thể chạy 0 lần hoặc lặp nhiều lần; đừng coi lượt đầu là toàn bộ hành vi.
6. **Kiểm tra khả thi đường lỗi**: trạng thái đáng nghi có thể tới điểm dùng trên cùng một đường điều khiển hay chỉ là giả định do gộp quá thô?
7. **Sửa và xác minh**: thay đổi logic để loại nguy cơ, chạy lại phân tích và kiểm thử; nếu là false positive, ghi rõ bằng chứng trước khi suppress có chọn lọc.

Khi kết quả IDE khác CI, kiểm tra classpath, phiên bản JDK, artifact source/bytecode, phiên bản công cụ, bộ luật và mô hình thư viện. **Không có finding** cũng không chứng minh chương trình chắc chắn đúng: độ bao phủ phụ thuộc các giả định, đường đi và quy tắc phân tích.

## 11. Lỗi suy luận phổ biến cần tránh

| Nhận định dễ sai | Cách kiểm tra đúng |
| --- | --- |
| “Có phép gán cho biến trong `if` nên biến chắc chắn nhận giá trị đó.” | Kiểm tra nhánh `false` có thể bỏ qua phép gán hay không. |
| “Biến được gán trong vòng lặp nên giá trị ban đầu không thể tới cuối hàm.” | Vòng lặp có thể chạy 0 lần hoặc nhánh gán không được chọn. |
| “Tập định nghĩa có hai phần tử nghĩa là biến có đúng hai giá trị.” | Tập định nghĩa chỉ ghi **vị trí gán**, mỗi vị trí có thể tạo nhiều giá trị. |
| “Có cạnh trong CFG là đường đó thực thi được.” | Điều kiện dữ liệu có thể làm một chuỗi cạnh không khả thi. |
| “Join luôn là phép hợp.” | Phép gộp tùy miền và loại *may/must*; nullness có toán tử riêng. |
| “Worklist chạy hai lượt tức vòng lặp Java chạy hai lượt.” | Lượt tính fact của **bộ phân tích** khác lượt thực thi của **chương trình**. |
| “Phân tích nullness đã biết non-null thì đã biết toàn bộ giá trị.” | Thuộc tính non-null chỉ trả lời một câu hỏi hẹp. |
| “Thiếu cảnh báo là không có lỗi.” | Công cụ có thể thiếu đường, model hoặc luật tương ứng. |

## 12. Bài tập tự kiểm tra kèm đáp án

### Bài 1: phép gán sau nhánh

~~~java
int x = 1;        // D0
if (flag) {
    x = 2;        // D1
}
x = 3;            // D2
print(x);         // U
~~~

**Hỏi:** Reaching definitions của `x` tại `U` là gì?

**Đáp án:** `{D2}`. Cả `D0` và `D1` đều bị `D2` ghi đè trên mọi đường tới `U`. Giá trị cụ thể tại `U` là `3`.

### Bài 2: đường gán trong hai nhánh

~~~java
String s = null;  // D0
if (flag) {
    s = "A";      // D1
} else {
    s = "B";      // D2
}
s.length();
~~~

**Hỏi:** Có nguy cơ dereference null ở cuối không?

**Đáp án:** Theo luồng bình thường, không. Dù `s` khởi đầu `null`, cả hai nhánh đều gán literal non-null. Tại điểm dùng, reaching definitions là `{D1, D2}` và nullness là `NON_NULL`.

### Bài 3: vòng lặp có thể không chạy

~~~java
int result = 7;   // D0
while (n > 0) {
    result = 9;    // D1
    n--;
}
print(result);
~~~

**Hỏi:** `D0` có thể tới `print` không? Vì sao?

**Đáp án:** Có. Nếu `n <= 0` ngay từ đầu, vòng lặp không chạy và `result` vẫn là `7`. Nếu `n > 0`, `D1` có thể tới `print`. Tập reaching definitions tại điểm dùng là `{D0, D1}` với những giả định đầu vào thông thường.

### Bài 4: gán trong một nhánh của vòng

~~~java
String last = "none";   // D0
for (String item : items) {
    if (item != null) {
        last = item;    // D1
    }
}
return last.trim();
~~~

**Hỏi:** Hai kết luận độc lập tại `return` là gì?

**Đáp án:** Reaching definitions có thể là `{D0, D1}` vì vòng có thể không gán giá trị mới. Nullness của `last` vẫn `NON_NULL` vì `D0` là literal chuỗi và `D1` chỉ chạy khi `item != null`. Giả định xét luồng hoàn thành bình thường và `items` thích hợp để duyệt.

### Bài 5: phân tích cần lặp đến bao giờ?

**Hỏi:** Nếu tập fact tại đầu vòng là `{D0, D1}` và một lượt tính lại vẫn cho `{D0, D1}`, bộ phân tích đã biết vòng Java thực thi bao nhiêu lần chưa?

**Đáp án:** Chưa. Nó chỉ đạt **điểm cố định** trong miền tập định nghĩa đang dùng. Kết luận là phép phân tích không có thêm fact mới cần lan truyền, không phải biết số lần lặp thực tế.

## 13. Ghi nhớ

**Phép gán** tạo định nghĩa mới và có thể loại định nghĩa cũ. **Rẽ nhánh** khiến nhiều tập định nghĩa hoặc trạng thái gặp nhau ở điểm nhập nhánh. **Vòng lặp** đưa fact qua cạnh quay lại, buộc phân tích tính lại cho tới điểm cố định hoặc sử dụng cơ chế hội tụ phù hợp.

Bằng cách theo dõi cả **nguồn định nghĩa** và **tính chất của giá trị** trên CFG, ta có thể giải thích vì sao một phép gán còn hoặc không còn ảnh hưởng tới điểm sử dụng, vì sao một dereference có thể an toàn và vì sao công cụ có thể phát cảnh báo thừa. Đây là bước thực hành cốt lõi để đọc kết quả phân tích tĩnh Java và kiểm chứng các luật phát hiện lỗi, rủi ro bảo mật trong IDE, build và CI.
