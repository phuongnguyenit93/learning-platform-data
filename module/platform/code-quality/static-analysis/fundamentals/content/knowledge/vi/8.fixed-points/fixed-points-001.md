# Vì sao vòng lặp buộc kết quả phân tích phải được cập nhật lặp lại

Một phương thức Java có thể chứa vòng `for`, `while` hoặc `do/while`. Người đọc mã biết rằng thân vòng có thể chạy nhiều lần, nhưng một công cụ phân tích tĩnh thường không chạy chương trình với mọi bộ dữ liệu đầu vào. Thay vào đó, công cụ dựng **đồ thị luồng điều khiển (CFG)**, gán các trạng thái phân tích cho nút, rồi truyền thông tin qua những cạnh có thể thực thi.

Ở vòng lặp xuất hiện một đặc điểm quan trọng: **trạng thái ở đầu vòng phụ thuộc vào trạng thái sau thân vòng, còn trạng thái sau thân vòng lại phụ thuộc vào trạng thái ở đầu vòng**. Đó là quan hệ phụ thuộc vòng, khiến một lần duyệt từ đầu đến cuối mã nguồn thường chưa đủ. Bộ phân tích phải cập nhật trạng thái lặp lại cho tới khi đạt **điểm cố định** (*fixed point*) hoặc một kết quả xấp xỉ ổn định theo thuật toán đã chọn.

Bài học thuộc chương **Điểm cố định** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mục tiêu là hiểu trực quan **vì sao** cần lặp, thực hành tính một vài lượt phân tích Java, phân biệt số lượt phân tích với số lượt chạy của chương trình, và thấy mối liên hệ với diễn giải trừu tượng, cảnh báo lỗi, false positive và công cụ Java trong IDE, build, CI.

## 1. Vấn đề bắt đầu từ cạnh quay lại của CFG

Xét phương thức Java sau:

~~~java
static void report(boolean[] flags) {
    int score = 0;                      // D0
    int i = 0;

    while (i < flags.length) {
        if (flags[i]) {
            score = 1;                  // D1
        }
        System.out.println(score);      // U_in
        i++;
    }

    System.out.println(score);          // U_out
}
~~~

`D0` và `D1` là **hai vị trí định nghĩa (phép gán)** của biến `score`. `U_in` là điểm đọc bên trong vòng, còn `U_out` là điểm đọc sau vòng. Giả sử `flags` khác `null` và việc truy cập mảng hoàn thành bình thường; các cạnh ngoại lệ sẽ được bàn riêng sau.

Một CFG giản lược:

~~~mermaid
flowchart TD
    E([Entry]) --> P["P: score = 0; i = 0"]
    P --> H{"H: i < flags.length?"}
    H -->|true| Q{"Q: flags[i]?"}
    Q -->|true| D1["D1: score = 1"]
    Q -->|false| SKIP["Giữ nguyên score"]
    D1 --> UIN["U_in: println(score)"]
    SKIP --> UIN
    UIN --> INC["i++"]
    INC --> H
    H -->|false| UOUT["U_out: println(score)"]
    UOUT --> X([Exit])
~~~

Cạnh **`INC → H`** là cạnh quay lại (*back edge*). Đầu vòng `H` nhận trạng thái từ **hai nơi**:

1. Từ `P`, lúc chưa chạy lượt lặp nào.
2. Từ `INC`, sau khi thân vòng đã được xét và có thể đã gán lại `score`.

Nếu chỉ truyền dữ liệu qua `P → H → Q → INC` một lần mà không đưa thông tin từ `INC` quay về `H`, công cụ có thể bỏ sót ảnh hưởng của `D1` trong những lượt lặp tiếp theo.

## 2. Dùng reaching definitions để nhìn thấy nhu cầu cập nhật

**Reaching definitions** là phân tích trả lời câu hỏi: *những phép gán nào có thể là định nghĩa cuối cùng của một biến khi điều khiển tới điểm sử dụng?*

Trong ví dụ, ta chỉ theo dõi các định nghĩa của `score`:

- `D0`: `score = 0` trước vòng lặp.
- `D1`: `score = 1` bên trong nhánh `if`.
- Tập kết quả là một tập con của `{D0, D1}`.

Với một phép gán cho `score`, bộ phân tích **sinh** định nghĩa mới (*GEN*) và **loại** định nghĩa cũ của chính biến đó (*KILL*).

~~~text
OUT[B] = GEN[B] ∪ (IN[B] \ KILL[B])
IN[B]  = hợp các OUT của những predecessor của B
~~~

Đây là công thức của một dạng **may-reaching-definitions**. Phép hợp `∪` có nghĩa rằng chỉ cần **một đường đi** đưa định nghĩa đến nút là định nghĩa ấy được đưa vào tập kết quả. Với bài toán khác, đặc biệt phân tích `must`, phép gộp có thể khác.

### Lượt đầu: biết định nghĩa trước vòng

Sau `P`, tập định nghĩa của `score` là:

~~~text
OUT[P] = {D0}
~~~

Khi chưa tính ảnh hưởng của cạnh quay lại, ta tạm có:

~~~text
IN[H] = {D0}
~~~

Trên nhánh `flags[i] == true`, lệnh `D1` ghi đè định nghĩa đang có:

~~~text
OUT[D1] = {D1}
~~~

Trên nhánh `flags[i] == false`, không có phép gán cho `score`:

~~~text
OUT[SKIP] = {D0}
~~~

Khi nhập hai nhánh trước `U_in`, ta lấy hợp:

~~~text
IN[U_in] = {D1} ∪ {D0} = {D0, D1}
~~~

Sau `println(score)` và `i++`, không có phép gán mới cho `score`. Vì vậy, trạng thái quay lại từ `INC` là `{D0, D1}`.

**Quan sát:** `H` ban đầu chỉ biết `{D0}` nhưng cạnh quay lại đã đưa đến `{D0, D1}`. Trạng thái vào `H` **phải được tính lại**.

### Lượt tiếp theo: đưa định nghĩa từ thân vòng về đầu vòng

Lần này đầu vòng gộp cả cạnh từ `P` và cạnh từ `INC`:

~~~text
IN[H] = OUT[P] ∪ OUT[INC]
      = {D0} ∪ {D0, D1}
      = {D0, D1}
~~~

Khi tiếp tục truyền trạng thái này qua `Q`:

- Nhánh đúng thực hiện `D1` nên vẫn cho `{D1}`.
- Nhánh sai giữ nguyên tập `{D0, D1}`.
- Nút nhập nhánh cho `{D0, D1}`.
- Cạnh quay lại vẫn đưa tới `{D0, D1}`.

Không có thông tin mới nào được thêm vào. Ta đã đạt **điểm cố định** trong miền reaching definitions này.

| Giai đoạn phân tích | Fact ở đầu vòng `H` | Fact quay lại từ cuối thân | Có cần cập nhật `H`? |
| --- | --- | --- | --- |
| Khởi tạo từ `P` | `{D0}` | Chưa tính | Có |
| Truyền qua thân lần đầu | `{D0}` | `{D0, D1}` | Có: thêm `D1` |
| Truyền lại sau khi cập nhật | `{D0, D1}` | `{D0, D1}` | Không: đã ổn định |

Bảng mô tả **những lượt giải phương trình của công cụ**, không khẳng định chương trình Java thực sự chạy vòng lặp hai lần.

### Fact tại hai điểm sử dụng

Khi đạt điểm cố định, tập định nghĩa tại cả `U_in` lẫn `U_out` có thể là `{D0, D1}`.

| Đầu vào cụ thể | Điều xảy ra khi chạy Java | Định nghĩa có thể cung cấp giá trị ở `U_out` |
| --- | --- | --- |
| `[]` | Không chạy thân vòng | `D0` |
| `[false, false]` | Không lần nào gán `D1` | `D0` |
| `[true]` | `D1` được chạy | `D1` |
| `[false, true]` | `D1` chạy ở lượt sau | `D1` |

Phân tích tĩnh gộp các khả năng này thành `{D0, D1}` mà không phải thực thi mọi mảng `flags` có thể có.

Một điểm tinh tế: `D1` có thể thực thi nhiều lần trong **một lần chạy chương trình**, nhưng trong reaching definitions theo **vị trí phép gán**, nó vẫn là cùng một định nghĩa `D1`. Tập kết quả không lưu số lần lặp hoặc lần lặp nào là lần cuối.

## 3. Vì sao một lượt duyệt thường đủ cho CFG không có chu trình?

Trong CFG **không có chu trình** (*acyclic CFG*), ta có thể xử lý các nút theo **thứ tự topo**: mỗi nút được xử lý sau khi thông tin từ tất cả predecessor của nó đã sẵn sàng. Đối với phân tích tiến với hàm truyền phù hợp, một lượt theo thứ tự đó đủ để truyền thông tin tới các nút sau.

~~~mermaid
flowchart LR
    A["Entry"] --> B{"if?"}
    B --> C["Nhánh true"]
    B --> D["Nhánh false"]
    C --> E["Merge"]
    D --> E
    E --> F["Exit"]
~~~

Với vòng `while`, không có thứ tự topo bao phủ toàn bộ những nút trong chu trình theo cách **mọi predecessor luôn được xử lý trước node**. Tại `H`, predecessor `INC` chỉ được tính sau khi đi qua `H`; chính vì vậy **không thể đồng thời** đặt `H` trước `INC` và `INC` trước `H` trong thứ tự topo.

Tính chất này dẫn tới hệ phương trình phụ thuộc vòng:

~~~text
IN[H] = OUT[P] ∪ OUT[INC]
OUT[INC] = F_body(IN[H])
~~~

Thay vào nhau:

~~~text
IN[H] = OUT[P] ∪ F_body(IN[H])
~~~

Ở đây `F_body` là ảnh hưởng tổng hợp của thân vòng, bao gồm các nhánh và phép gán. Muốn tìm một giá trị `IN[H]` thỏa phương trình, bộ phân tích cần **giải điểm cố định** thay vì chỉ đọc câu lệnh một lần.

Không phải mọi triển khai đều lặp bằng đúng cách mô tả trên; một số thuật toán có thể giải các cấu trúc đặc biệt trực tiếp hoặc dùng tóm tắt. Điểm chung là phải tính đến **mọi ảnh hưởng có thể quay về đầu vòng**, theo đúng mục tiêu phân tích.

## 4. Điểm cố định: “không còn thay đổi” nghĩa là gì?

Gọi `S` là tập trạng thái phân tích của các nút và `F` là phép biến đổi toàn cục tính lại trạng thái từ CFG. Một **điểm cố định** `S*` thỏa:

~~~text
F(S*) = S*
~~~

Điều này nghĩa là nếu chạy thêm bước cập nhật bằng cùng hàm truyền và phép gộp, các fact **không đổi**.

Ví dụ ở trên, khi `IN[H]` đã là `{D0, D1}`, tiếp tục duyệt thân vòng không thể sinh định nghĩa nào khác ngoài `D0` và `D1`. Kết quả ổn định.

### Điểm cố định không phải là trạng thái của một lượt chạy

Có ba khái niệm cần tách biệt:

1. **Lượt chạy thực tế:** một mảng `flags` có thể chứa hàng triệu phần tử, làm chương trình chạy thân vòng hàng triệu lần.
2. **Lượt cập nhật phân tích:** công cụ xử lý lại một nút khi fact đầu vào thay đổi. Ví dụ reaching definitions chỉ cần vài lần cập nhật.
3. **Điểm cố định:** kết quả ổn định trong **miền trừu tượng đã chọn**, bao phủ các khả năng được phân tích theo giả định của thuật toán.

Không thể dựa vào số lượt worklist để suy ra số lượt lặp Java. Cũng không thể kết luận “đã tìm điểm cố định” nghĩa là mọi giá trị cụ thể, mọi alias hoặc mọi đường ngoại lệ đã được phân biệt chính xác.

### Vì sao thường muốn điểm cố định bé nhất?

Trong một khung phân tích may tính tập định nghĩa có thể tới, lời giải tối thiểu theo quan hệ bao hàm tập hợp giúp tránh thêm những định nghĩa không có cơ sở từ chương trình.

Nếu các tập fact được sắp theo `⊆`, bắt đầu bằng tập rỗng ở các điểm chưa có thông tin và lan truyền từ điều kiện biên, quá trình lặp đơn điệu thường hướng tới **điểm cố định bé nhất** (*least fixed point*) của hệ phương trình đã mô hình hóa.

Ví dụ, nếu một định nghĩa `D2` không bao giờ được tạo trong CFG, ta không muốn tự thêm `D2` vào tập reaching definitions chỉ vì nó không gây mâu thuẫn với phương trình. Điểm cố định bé nhất chọn thông tin vừa đủ từ các đường và phép sinh được mô hình hóa.

**Lưu ý:** cách khởi tạo `bottom/top` và ý nghĩa “bé nhất” phụ thuộc thứ tự được định nghĩa cho miền fact. Phân tích `must` có thể dùng giao tập hợp và hướng thứ tự khác. Không nên áp dụng máy móc “khởi đầu mọi nơi bằng tập rỗng, gộp bằng hợp” cho mọi bài toán.

## 5. Thuật toán worklist: chỉ xét lại nơi bị ảnh hưởng

Một công cụ không cần duyệt lại toàn bộ CFG vô điều kiện sau mỗi thay đổi. **Worklist algorithm** giữ danh sách các nút cần xử lý; khi `OUT` của nút thay đổi, các successor chịu ảnh hưởng được đưa vào danh sách.

Pseudocode minh họa cho phân tích tiến:

~~~text
Khởi tạo IN/OUT theo miền dữ liệu và điều kiện biên
Đưa các nút cần xét vào worklist (bắt đầu từ Entry)

while worklist chưa rỗng:
    B = lấy một nút hoặc basic block ra khỏi worklist

    nếu B là Entry:
        newIN = điều_kiện_biên_Entry
    ngược lại:
        newIN = MERGE(OUT[P] cho các predecessor P của B)

    newOUT = TRANSFER(B, newIN)

    nếu newIN hoặc newOUT khác trạng thái đã lưu:
        cập nhật trạng thái của B
        đưa các successor có thể bị ảnh hưởng vào worklist

Trả về IN/OUT đã ổn định
~~~

Đây là **khung khái niệm**, cần được điều chỉnh cho phân tích lùi, tính khả đạt, bất biến của miền, nút ngoại lệ và cách khởi tạo cụ thể. Công cụ có thể chỉ đưa successor vào hàng đợi nếu `OUT` thay đổi, hoặc sử dụng chiến lược cập nhật khác có cùng tác dụng.

Một diễn biến điển hình:

~~~mermaid
flowchart TD
    A["Lấy nút B từ worklist"] --> B["Tính IN[B] từ các predecessor"]
    B --> C["Tính OUT[B] qua transfer"]
    C --> D{"Fact thay đổi?"}
    D -->|Có| E["Lưu fact; xếp lại các successor"]
    D -->|Không| F["Không cần truyền cập nhật"]
    E --> G{"Worklist còn nút?"}
    F --> G
    G -->|Có| A
    G -->|Không| H([Dừng: trạng thái ổn định])
~~~

### Thứ tự xử lý có ảnh hưởng gì?

Thứ tự lấy nút từ worklist ảnh hưởng **số lần cập nhật và hiệu năng**, dù trong một khung đơn điệu, hội tụ tốt và giải cùng hệ phương trình, kết quả điểm cố định mong muốn không phụ thuộc thứ tự hợp lệ.

Một số chiến lược thông dụng:

- Ưu tiên theo **thứ tự ngược hậu duyệt** (*reverse postorder*) cho nhiều phân tích tiến.
- Xét các thành phần liên thông mạnh (*strongly connected components*, SCC) hoặc các vùng vòng lặp để tập trung tính toán trong chu trình.
- Xếp lại nút chỉ khi fact thay đổi nhằm tránh công việc thừa.

Tối ưu thứ tự không thay thế việc gộp và lặp tới ổn định. Với CFG nhiều vòng lặp lồng nhau, việc chọn thứ tự xử lý tốt có thể giảm đáng kể số phép truyền.

## 6. Ví dụ thứ hai: khoảng giá trị tăng dần qua các lượt

Reaching definitions có **tập vị trí gán hữu hạn**, nên thường hội tụ nhanh. Phân tích giá trị số làm rõ vì sao một lần duyệt còn thiếu thông tin.

~~~java
static int countToThree() {
    int i = 0;
    while (i < 3) {
        i++;
    }
    return i;
}
~~~

Ta dùng **interval analysis** để theo dõi khoảng giá trị `i` tại đầu vòng `H`. Phạm vi minh họa xét luồng bình thường; vì `i` chỉ chạy từ `0` đến `3` nên không phát sinh tràn số Java.

| Lượt cập nhật tại `H` | Khoảng giá trị của `i` được biết tại đầu vòng | Thông tin mới từ cạnh quay lại |
| --- | --- | --- |
| Từ Entry | `[0,0]` | Chưa có |
| Sau vòng phân tích thứ nhất | `[0,1]` | `i = 1` |
| Sau vòng phân tích thứ hai | `[0,2]` | `i = 2` |
| Sau vòng phân tích thứ ba | `[0,3]` | `i = 3` |
| Xét tiếp | `[0,3]` | Không làm thay đổi khoảng |

Giải thích từng bước:

1. Ban đầu `i = 0` nên tại `H` ta có `[0,0]`.
2. Trên cạnh `i < 3` **đúng**, lần chạy thân đầu tăng `i` thành `1`; gộp với đầu vào `0` được `[0,1]`.
3. Xét lại `H`, nhánh đúng cho phép `i` tới `2`; khoảng nới thành `[0,2]`.
4. Xét tiếp cho phép `i` tới `3`; khoảng là `[0,3]`.
5. Trong trạng thái `[0,3]`, cạnh điều kiện đúng tinh chỉnh `i` thành `[0,2]`; sau `i++` lại thành `[1,3]`; gộp với `[0,0]` vẫn cho `[0,3]`, tức là đã ổn định.

Trên **cạnh điều kiện sai** (thoát vòng), `i >= 3`. Giao với khoảng `[0,3]` cho `i = 3`. Vì thế bộ phân tích khoảng đủ chính xác cho ví dụ này có thể suy ra `return i` trả `3`.

Trong đồ thị không có cạnh quay lại, việc giữ `[0,0]` từ bước đầu sẽ bỏ qua trạng thái `1`, `2` và `3` xuất hiện sau những lượt vòng lặp.

### Khi vòng có nhiều giá trị hơn

Nếu điều kiện là `i < limit` với `limit` chưa biết, miền khoảng có thể phải biểu diễn nhiều giá trị, kể cả những khả năng liên quan đến tràn số nguyên của Java nếu không có ràng buộc an toàn. Phân tích càng chính xác càng có chi phí; vì vậy các công cụ thường chọn miền và chiến lược hội tụ phù hợp với quy mô dự án.

## 7. Điều kiện để phép lặp hội tụ và vai trò của widening

Một phép phân tích dạng điểm cố định thường có:

- **Miền trừu tượng**: tập các fact, khoảng giá trị, trạng thái nullness, tập nguồn taint, v.v.
- **Quan hệ thứ tự**: trạng thái nào biểu diễn ít hoặc nhiều khả năng hơn.
- **Hàm truyền và merge**: cách câu lệnh và cạnh CFG biến đổi/kết hợp trạng thái.
- **Điều kiện biên**: thông tin đầu vào của phương thức hoặc các nút thoát.
- **Tiêu chuẩn hội tụ**: khi việc tính lại không đổi trạng thái, hoặc sau bước xấp xỉ được phép.

### Trường hợp miền hữu hạn

Với reaching definitions trên một phương thức hữu hạn, mọi tập fact đều là tập con của một số hữu hạn các vị trí định nghĩa. Nếu cập nhật theo cách đơn điệu (ví dụ mở rộng tập may bằng phép hợp), số lần thêm một fact mới là hữu hạn. Dưới các giả định chuẩn về hàm truyền đơn điệu, thuật toán lặp đạt điểm cố định.

### Trường hợp miền có chuỗi tăng dài hoặc vô hạn

Miền khoảng số nguyên trong toán học có thể chứa chuỗi:

~~~text
[0,0] -> [0,1] -> [0,2] -> [0,3] -> ...
~~~

Với vòng lặp có cận lớn hoặc không có cận được suy ra, việc tăng dần từng đơn vị có thể không thực tế. Với miền số toán học không chặn, chuỗi tăng thậm chí không có độ dài hữu hạn cố định.

**Widening** là phép mở rộng có chủ đích để thúc đẩy hội tụ, ví dụ trừu tượng hóa một cận trên tiếp tục tăng thành `+∞`:

~~~text
[0,0] -> [0,1] -> [0,+∞]
~~~

Đây là **minh họa trực giác** của widening, không phải đầu ra bắt buộc của một thuật toán cụ thể. Với Java `int`, tính toán thực tế phải xem cả ngữ nghĩa số nguyên hữu hạn và tràn số; khoảng có cận `+∞` ở mức toán học có thể dùng làm xấp xỉ bảo thủ nhưng cần miền và phép truyền được thiết kế phù hợp với `int`.

Sau widening, công cụ có thể dùng **narrowing** để giảm bớt độ thô ở những trường hợp thích hợp. Điểm cốt lõi là: widening thường giúp phân tích kết thúc nhanh hơn, nhưng có thể làm mất độ chính xác và tạo thêm cảnh báo cần xem xét.

### “Hội tụ” không đồng nghĩa “không có false positive”

Một phép phân tích đã hội tụ có thể vẫn báo `MAYBE_NULL` tại một điểm mà giá trị thực sự luôn non-null, vì miền đã gộp mất quan hệ giữa biến. Hội tụ chỉ nói rằng **các phương trình của mô hình đã ổn định**; độ chính xác còn phụ thuộc miền, CFG, điều kiện nhánh, alias, mô hình thư viện và giả định khác.

## 8. Phân tích lùi cũng gặp chu trình

Những ví dụ trước là **phân tích tiến**: trạng thái chảy theo cạnh từ Entry đến các nút sau. Với **phân tích lùi** như *liveness* (biến còn được dùng về sau hay không), sự phụ thuộc có hướng ngược:

~~~text
OUT[B] = MERGE(IN[S] với các successor S của B)
IN[B]  = TRANSFER_BACKWARD(B, OUT[B])
~~~

Xét:

~~~java
static void printAccumulated(int n) {
    int sum = 0;
    int k = 0;
    while (k < n) {
        sum += k;
        k++;
    }
    System.out.println(sum);
}
~~~

Tại `println(sum)`, giá trị `sum` cần được đọc. Fact “`sum` có thể còn được sử dụng” truyền **ngược** tới điều kiện vòng lặp và thân vòng. Vì có cạnh quay lại trong CFG, thông tin live tại một điểm trong vòng có thể phụ thuộc vào các lần sử dụng ở **lượt lặp sau**, không chỉ vào những dòng nằm phía sau theo thứ tự văn bản.

Công cụ giải hệ phương trình lùi theo một chiến lược worklist phù hợp. Về mặt bản chất, việc lặp đến trạng thái ổn định vẫn là cần thiết khi các fact phụ thuộc vòng.

## 9. Vòng lặp thực tế còn nhiều đường điều khiển

Khi dựng CFG cho Java, cần xét các cấu trúc thay đổi tập đường đi:

| Cấu trúc | Tác động tới CFG và trạng thái cần cập nhật |
| --- | --- |
| `while` / `for` / `do-while` | Cạnh quay lại; điểm kiểm tra điều kiện ở vị trí khác nhau |
| `break` | Cạnh thoát khỏi vòng được nhắm tới, không quay lại đầu vòng |
| `continue` | Sang bước kiểm tra/cập nhật của vòng được nhắm tới |
| Vòng lặp lồng nhau | Nhiều chu trình có thể phụ thuộc nhau, khiến fact phải cập nhật qua các đầu vòng |
| `return` trong vòng | Kết thúc phương thức trên một đường; không góp fact vào lần lặp tiếp theo qua đường đó |
| `throw` và lời gọi có thể ném ngoại lệ | Có thể có cạnh tới handler hoặc exceptional exit |
| `try/finally` / `try-with-resources` | Các đường thoát có thể đi qua dọn dẹp hoặc đóng tài nguyên; có thể phát sinh ngoại lệ mới |

Ví dụ:

~~~java
static int firstPositive(int[] values) {
    for (int value : values) {
        if (value < 0) {
            continue;
        }
        if (value > 0) {
            return value;
        }
    }
    return 0;
}
~~~

`continue` đưa điều khiển tới lượt lặp kế tiếp; `return value` kết thúc phương thức, nên **không** đưa trạng thái của đường này quay về đầu vòng. Nếu công cụ nối sai cạnh, tập fact ở đầu vòng hoặc nút thoát có thể sai.

Đối với phân tích tài nguyên, những đường có thể ném ngoại lệ trong thân vòng đặc biệt quan trọng. Ví dụ, nếu tài nguyên được mở mỗi lượt nhưng đóng thiếu trên một nhánh, kết quả cần bao phủ cả đường thoát bình thường và bất thường. CFG thiếu cạnh tương ứng có thể khiến bộ phân tích bỏ sót nguy cơ.

## 10. Điểm cố định giúp phát hiện lỗi, nhưng cần miền phù hợp

### 10.1. Một biến có thể null sau nhiều lượt

~~~java
static String select(String[] names) {
    String chosen = "guest";
    for (String name : names) {
        if (name != null) {
            chosen = name;
        }
    }
    return chosen.trim();
}
~~~

Ở đầu vòng, `chosen` là `NON_NULL`. Trên nhánh gán, `name != null` nên `chosen` vẫn `NON_NULL`; nhánh còn lại giữ nguyên. Khi truyền qua cạnh quay lại và gộp, fact vẫn là `NON_NULL`. Phân tích đạt điểm cố định và cho thấy `trim()` không dereference `null` trên những đường hoàn thành bình thường, với giả định `names` thích hợp để duyệt.

Nếu thay điều kiện bằng `if (name == null) { chosen = name; }`, một lượt vòng có thể tạo `chosen = NULL`. Thông tin này phải lan qua cạnh quay lại và tới câu `return` khi vòng kết thúc. Bộ phân tích không cập nhật lại trạng thái có thể bỏ sót đường lỗi.

### 10.2. Luật bảo mật theo dõi dữ liệu qua vòng

~~~java
String latest = "safe";
for (String item : requestValues) {
    if (item != null) {
        latest = item;
    }
}
sink(latest);
~~~

Nếu `requestValues` được nhận diện là nguồn dữ liệu **không tin cậy**, phân tích taint có thể phải gộp:

- Đường không có phần tử hợp lệ: `latest` vẫn từ literal `"safe"`.
- Đường có phần tử hợp lệ: `latest` có thể chứa dữ liệu từ nguồn ngoài.
- Sau vòng: trạng thái may-tainted có thể được truyền tới `sink`.

Để kết luận có nguy cơ bảo mật, công cụ còn phải biết `sink` có thực sự là thao tác nhạy cảm hay không, cách dữ liệu được sử dụng, và có biện pháp bảo vệ/sanitizer phù hợp không. **Điểm cố định giúp bao phủ các lượt vòng**, nhưng **mô hình source–propagation–sink** mới quyết định nội dung cảnh báo.

### 10.3. False positive do trạng thái bị gộp

~~~java
static int safeLength(String input) {
    boolean present = input != null;
    if (present) {
        return input.length();
    }
    return 0;
}
~~~

Một miền chỉ theo dõi riêng `present = MAYBE_TRUE_OR_FALSE` và `input = MAYBE_NULL` có thể không giữ được mối quan hệ `present ⇔ (input != null)`. Dù đã đạt điểm cố định, công cụ vẫn có thể cảnh báo `input.length()` là NPE. Đây là ví dụ **false positive do thiếu quan hệ dữ liệu**, không phải do thiếu lượt phân tích.

Ngược lại, nếu công cụ bỏ qua một cạnh ngoại lệ hoặc thiếu mô hình thư viện, nó có thể **bỏ sót** lỗi. Một phân tích bảo thủ và *sound* với giả định/thuộc tính/phạm vi xác định có thể báo thừa nhưng vẫn bao phủ trường hợp cần phát hiện trong phạm vi ấy; không thể suy từ hai chữ “điểm cố định” rằng công cụ bảo đảm phát hiện mọi lỗi Java.

## 11. Nhận biết khi phân tích chưa đạt điểm cố định

Trong một bản cài đặt phân tích hoặc khi học cách kiểm tra bảng IN/OUT, có thể sử dụng danh sách câu hỏi:

1. **Fact ở đầu vòng có nhận từ cạnh quay lại không?** Nếu không, có thể mới phân tích trường hợp vòng chạy 0 hoặc 1 lượt.
2. **Sau khi thân vòng sinh fact mới, predecessor/successor liên quan được xét lại chưa?** Thông tin từ phép gán trong thân phải quay về đúng đầu vòng.
3. **Mọi nút đã thỏa phương trình IN/OUT chưa?** Duyệt thêm có tạo thêm tập định nghĩa, thay đổi khoảng giá trị hoặc trạng thái khác không?
4. **Cách khởi tạo và phép gộp đúng loại may/must chưa?** Một lỗi thiết kế lattice có thể tạo kết quả ổn định nhưng sai.
5. **Miền có bảo đảm hội tụ không?** Nếu có chuỗi tăng quá dài hoặc vô hạn, cần giới hạn hoặc widening hợp lý.
6. **Đã xử lý cạnh bất thường chưa?** `break`, `continue`, `return`, `throw` và ngoại lệ cần tới đúng đích.

Các công cụ thường không hiển thị từng lượt worklist cho lập trình viên; IDE và CI chủ yếu trình bày finding cuối. Hiểu nguyên lý điểm cố định giúp hỏi đúng khi một cảnh báo phụ thuộc vòng lặp hoặc khi cần điều tra sai lệch giữa các công cụ.

## 12. Bài tập tự kiểm tra kèm đáp án

### Bài 1: định nghĩa trước và trong vòng

~~~java
int x = 0;       // D0
while (flag()) {
    x = 1;       // D1
}
print(x);        // U
~~~

**Hỏi:** Với phân tích may-reaching-definitions, tập định nghĩa ở `U` là gì?

**Đáp án:** `{D0, D1}`. Vòng có thể không chạy nên `D0` tới `U`; nếu chạy ít nhất một lần và thoát, `D1` cũng có thể tới `U`. Không thể loại `D0` chỉ vì có phép gán trong thân vòng.

### Bài 2: tại sao phải tính lại đầu vòng?

~~~java
int x = 0;           // D0
while (ready()) {
    if (change()) {
        x = 2;       // D1
    }
    use(x);
}
~~~

**Hỏi:** Đầu vòng ban đầu nhận `{D0}`. Nếu thân vòng đưa về `{D0,D1}` thì cần làm gì?

**Đáp án:** Gộp `{D0}` và `{D0,D1}` tại đầu vòng, được `{D0,D1}`, rồi tính lại các nút phụ thuộc. Dừng khi không còn cập nhật fact. Nếu không làm, các lượt lặp về sau có thể bị phân tích như thể chưa từng chạy `D1`.

### Bài 3: khoảng giá trị ổn định

~~~java
int i = 0;
while (i < 2) {
    i++;
}
return i;
~~~

**Hỏi:** Khoảng tại đầu vòng đạt điểm cố định nào với phân tích khoảng có tinh chỉnh điều kiện?

**Đáp án:** `[0,2]`. Trên cạnh đúng `i < 2`, khoảng tinh chỉnh thành `[0,1]`; sau tăng thành `[1,2]`; gộp với `[0,0]` từ Entry vẫn cho `[0,2]`. Ở nhánh thoát, `i = 2`.

### Bài 4: phân biệt hai loại vòng

**Hỏi:** Worklist xét một nút ba lần. Có thể kết luận vòng `while` trong Java chạy ba lần không?

**Đáp án:** Không. Số lượt phân tích phụ thuộc thứ tự xử lý, miền fact và cách truyền cập nhật; số lần chạy Java phụ thuộc dữ liệu đầu vào và điều kiện thực thi. Một vòng chạy hàng triệu lần vẫn có thể được mô hình hóa qua ít lượt worklist.

### Bài 5: widening giúp gì?

**Hỏi:** Một phân tích khoảng liên tục nhận `[0,0]`, `[0,1]`, `[0,2]`, ...` tại đầu vòng. Vì sao cần widening?

**Đáp án:** Chuỗi tăng có thể quá dài hoặc không có giới hạn hữu hạn trong miền số toán học. Widening tạo một xấp xỉ bảo thủ đủ rộng để thúc đẩy hội tụ, đổi lại có thể làm mất độ chính xác.

### Bài 6: nhận định nào sai?

**Phát biểu:** “Nếu phân tích đã đạt điểm cố định, cảnh báo nhận được chắc chắn không có false positive.”

**Đáp án:** Sai. Điểm cố định chứng minh trạng thái ổn định **theo mô hình**, không chứng minh mô hình đã giữ mọi tương quan dữ liệu và mọi đường thực thi. Một miền quá thô vẫn có thể báo thừa.

## 13. Ghi nhớ

**Vòng lặp tạo cạnh quay lại trong CFG**, khiến trạng thái đầu vòng phụ thuộc vào trạng thái do chính thân vòng sinh ra. Bởi vậy, phân tích luồng dữ liệu phải **truyền, gộp và cập nhật lại** các fact tới khi phương trình ổn định; đó là ý nghĩa của **điểm cố định**. Worklist giúp chỉ xét lại nút bị ảnh hưởng; miền hữu hạn thường hội tụ bằng tính đơn điệu, còn miền có chuỗi tăng dài có thể cần widening.

Khi đọc một cảnh báo Java liên quan đến vòng lặp, hãy kiểm tra **phép gán nào có thể tới điểm dùng, trạng thái nào đi qua cạnh quay lại, liệu các nhánh/ngoại lệ đã được tính, và mô hình có đủ chính xác hay không**. Những câu hỏi ấy giúp phân biệt lỗi thực, cảnh báo do xấp xỉ và giới hạn của công cụ phân tích tĩnh trong IDE, build và CI.
