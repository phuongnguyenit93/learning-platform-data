# Chi phí của số tệp, số luật, đồ thị và miền trạng thái

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta nghiên cứu phân tích tĩnh mã nguồn và bytecode Java, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng và các quy tắc phát hiện lỗi, nguy cơ bảo mật. Khi đưa công cụ vào **IDE, build và CI**, một thách thức thực tế xuất hiện: **làm sao giữ được giá trị phát hiện lỗi khi dự án tăng số tệp, số rule, độ lớn đồ thị và số trạng thái phải phân tích?**

Bài học thuộc chương **Tối ưu phân tích**, với đề mục **“Chi phí của số tệp, số luật, đồ thị và miền trạng thái”**, xây dựng mô hình chi phí theo từng thành phần. Một check naming của Checkstyle có thể chỉ cần AST; một phân tích nullness cần CFG và vòng lặp fixpoint; còn taint analysis liên phương thức có thể cần call graph, alias/heap, summary và các ngữ cảnh.

**Không có công thức `thời gian = số tệp × số luật` luôn đúng.** Một bộ phân tích có thể dùng chung AST và CFG cho hàng chục rule, nhưng thêm một rule symbolic execution lại khiến chi phí tăng mạnh. Tối ưu đúng phải đo **công việc thực hiện** và kiểm tra **độ đầy đủ của kết quả**, không chỉ tìm cách giảm số cảnh báo trên dashboard.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chi phí **đầu vào**, **rule**, **đồ thị**, **fixpoint**, **symbolic state** và **solver**.
2. Giải thích ý nghĩa `F`, `L`, `R`, `V`, `E`, `H`, `I`, `K` và `M` với các giả định cần thiết.
3. Hiểu vì sao một lượt BFS/DFS có thể tốn `O(V+E)` nhưng data-flow analysis phải cập nhật mỗi đỉnh nhiều lần.
4. Phân biệt **số phần tử miền trừu tượng**, **chiều cao chuỗi tăng**, **kích thước một state** và **số state cần giữ**.
5. Nhận diện độ nổ đường đi, chi phí call graph, context sensitivity, points-to và SMT solver.
6. Đề xuất các kỹ thuật tối ưu như **widening, worklist ordering, summary, caching, incremental analysis, song song hóa**.
7. Thiết kế phép đo hiệu năng và kiểm tra độ bao phủ để không biến timeout, bỏ module hay tắt rule thành “kết quả tốt”.
8. Đọc số liệu IDE/build/CI và giải thích đánh đổi giữa tốc độ, precision, false positive và false negative.

## 2. Phạm vi phải rõ trước khi đo chi phí

Một tuyên bố “scanner chạy trong 30 giây” cần đi kèm câu trả lời: **đã quét những gì và bằng những rule nào?**

~~~text
Job A:
  200 Java source files
  10 naming/whitespace/import checks
  main source set
  source AST only

Job B:
  200 Java source files + compiled bytecode
  10 style checks + 15 bug/security rules
  call graph + heap propagation + interprocedural taint
  main + worker + custom source sets
  dependency summaries
~~~

Hai job có cùng số `.java` nhưng **khối lượng và thuộc tính kiểm tra khác nhau**. Job B có thể tốn nhiều hơn do resolution, CFG, solver và state propagation.

Cũng cần tách:

- **Target:** file/class mà scanner áp dụng rule như đối tượng kiểm tra.
- **Classpath/dependency context:** thư viện dùng để giải kiểu hoặc mô hình callee.
- **Deployed artifacts:** mã thực sự được đóng gói, tải và chạy.
- **Report:** kết quả hiển thị sau filter, baseline hoặc suppression.

Một JAR trong classpath **không đồng nghĩa** scanner áp mọi rule lên mọi class của JAR. Một dashboard có ít warning hơn cũng **không chứng minh** engine đã chạy ít hay nhiều hơn nếu filter chỉ ở tầng hiển thị.

## 3. Những đại lượng mô tả chi phí

| Ký hiệu | Đại lượng | Ví dụ |
| --- | --- | --- |
| `F` | Số tệp nguồn/artifact được xử lý | 800 `.java` hoặc những `.class` được chọn |
| `L` | Tổng kích thước đầu vào cần parse | Token/byte/ký tự; LOC là proxy chưa hoàn hảo |
| `R` | Số rule/check được bật | 40 rules |
| `V` | Số đỉnh của đồ thị được xét | CFG instruction hoặc basic block |
| `E` | Số cạnh của đồ thị | CFG/call/def-use/heap edges |
| `K` | Số ngữ cảnh phân tích | Call contexts hoặc object contexts |
| `H` | Chiều cao chuỗi tăng của miền trạng thái | Số mức tăng nghiêm ngặt trong lattice |
| `I` | Số lần xử lý worklist/transfer | Một điểm có thể được xử lý nhiều lần |
| `S` | Số symbolic/path states đang giữ | Phụ thuộc độ nhạy theo đường |
| `M` | Bộ nhớ đỉnh (peak memory) | AST, IR, graph, states, caches, solver |

**Quan trọng:** `V` và `E` phải gắn với **một đồ thị được chỉ rõ**. Đỉnh trong call graph là method/call site; đỉnh trong CFG là basic block hoặc instruction. `K` không bằng số method, còn `H` không bằng số phần tử của miền.

### 3.1. Phân rã thời gian tổng

Một mô hình giải thích:

~~~text
T_total =
    T_setup
  + T_read_parse
  + T_symbol_resolution
  + T_graph_construction
  + T_rule_evaluation
  + T_fixpoint_solver
  + T_reporting
  + T_build_integration
~~~

Đây **không phải** biểu thức độc lập hoàn hảo cho mọi engine. Có công cụ dựng đồ thị khi chạy rule; có công cụ phân tích song song và chia sẻ intermediate representation.

Về bộ nhớ, cần quan tâm những cấu trúc còn sống cùng lúc:

~~~text
Live AST/IR
+ graph indices and edges
+ abstract states per program point
+ interprocedural summaries
+ solver contexts
+ caches and report buffers
+ runtime/GC overhead
~~~

Peak memory phải được **đo**, không lấy tổng lý thuyết mọi cấu trúc rồi khẳng định chúng luôn tồn tại cùng lúc.

## 4. Số tệp và tổng kích thước mã nguồn

Nếu parser duyệt mỗi token số lần hữu hạn, có thể dùng mô hình gần **`O(L)`** theo tổng token `L` cho một lần đọc và dựng cây cú pháp, **dưới giả định phù hợp về parser và cách đo input**.

Đây không phải bảo đảm cho mọi parser Java, vì error recovery, syntax mới, symbol resolution, cách cache và filesystem có thể thêm chi phí.

### 4.1. `F` và `L` không đồng nghĩa

| Tình huống | Số tệp | Tổng token | Nhận xét |
| --- | ---: | ---: | --- |
| A | 1.000 | 100.000 | Nhiều đơn vị parse nhỏ, overhead mở file |
| B | 100 | 500.000 | Ít file nhưng lượng mã lớn |
| C | 200 | 100.000 | Có thể vẫn có CFG/heap rất phức tạp |

Các số chỉ để minh họa. Nếu parser tốn chủ yếu theo token thì B có thể nặng hơn A, dù B ít file hơn. Nhưng A có thể bị ảnh hưởng bởi overhead khởi tạo từng compilation unit và I/O.

### 4.2. Source set và generated code

Một dự án Gradle/Maven Java có thể có:

~~~text
src/main/java
src/test/java
src/integrationTest/java        (nếu được đăng ký)
build/generated/sources/...
target/generated-sources/...
build/classes/java/main
target/classes
~~~

Không phải tất cả đường dẫn được mọi scanner tự động quét. Checkstyle thường phân tích `.java`; bytecode analyzer phân tích `.class` hoặc JAR; taint analyzer còn cần call graph và library summaries.

**Loại generated code khỏi style scan có thể hợp lý**, nhưng loại generated class khỏi context của security analyzer có thể làm đứt đường truyền dữ liệu và gây false negative. Phải tối ưu đúng **tool, target và thuộc tính**.

## 5. Số rule và chi phí cận biên

Nếu `R` rule độc lập, mỗi rule duyệt toàn bộ `L` token một lần với chi phí hằng trên token, mô hình đơn giản:

~~~text
T_rules = O(R × L)
~~~

Mô hình này **không áp dụng mặc định** vì:

1. Parser có thể dựng AST một lần cho tất cả rule.
2. Một tree walker có thể phát sự kiện đến nhiều check trong cùng lượt.
3. Nhiều rule data-flow có thể chia sẻ CFG, points-to hoặc method summaries.
4. Một rule duy nhất có thể cần nhiều lần fixpoint hoặc SMT queries rất đắt.

### 5.1. Rule khác nhau ở bản chất công việc

| Nhóm | Dữ liệu chủ yếu | Chi phí cần quan sát |
| --- | --- | --- |
| Checkstyle naming/import/spacing | Text và AST | Traversal cục bộ |
| Kiểm tra tổ chức lớp/kiến trúc | Symbol/call/dependency graph | Có thể cần cross-file analysis |
| Local nullness | CFG + lattice | Số worklist iterations |
| Interprocedural taint | Call graph, source/sink, heap | Contexts và propagation |
| Resource leak | CFG với exceptional edges | State + ownership |
| Symbolic execution | Path conditions + solver | Số paths và độ khó mỗi query |

Một rule so mọi cặp trong `C` class có thể tốn gần `O(C²)` trong cách triển khai ngây thơ, dù chỉ là **một rule**. Ngược lại, bật thêm một check naming dùng chung AST có thể chỉ làm thời gian tăng rất ít.

### 5.2. Ví dụ về chi phí chia sẻ

Giả sử:

~~~text
Parse + construct shared IR = 80 s
10 simple rules combined   = 10 s
Total                      = 90 s
~~~

Nếu thêm 10 rule tương đương và mỗi rule chỉ làm thêm 1 giây, giữ nguyên phần chung, tổng thành:

~~~text
80 + 20 = 100 s
~~~

Không phải 180 giây. Nhưng thêm một rule taint yêu cầu dựng graph và contexts mới thì **giả định chia sẻ trên không còn đủ**.

## 6. Đồ thị chương trình và chi phí `V/E`

Các đồ thị phổ biến gồm:

- **CFG:** basic blocks/instructions và cạnh điều khiển.
- **Call graph:** methods/call sites và possible callees.
- **Def-use/data-flow graph:** nơi giá trị được định nghĩa và sử dụng.
- **Points-to/heap graph:** tham chiếu và abstract objects.
- **Interprocedural supergraph:** CFG các method nối qua call/return.

Với adjacency list, **một lần BFS hoặc DFS** có chi phí điển hình:

~~~text
Time:   O(V + E)
Memory: O(V + E) for graph representation
~~~

Đây là chi phí **một lượt duyệt**, không phải chi phí toàn bộ analyzer.

### 6.1. Đỉnh/cạnh khác số đường chạy

~~~java
static int score(boolean a, boolean b, boolean c) {
    int result = 0;
    if (a) result += 1;
    if (b) result += 2;
    if (c) result += 4;
    return result;
}
~~~

Ba điều kiện độc lập tạo tối đa `2^3 = 8` tổ hợp. CFG có thể **chia sẻ** các block ở những điểm hợp, không cần chứa tám bản sao của method. Một symbolic executor giữ riêng từng đường lại có thể khám phá từng tổ hợp.

Vì vậy phải đo riêng:

~~~text
Graph vertices and edges
Feasible execution paths
Live symbolic states
Worklist processing count
~~~

### 6.2. Cạnh ngoại lệ cũng là hành vi

~~~java
static int firstByte(java.nio.file.Path file)
        throws java.io.IOException {

    try (java.io.InputStream stream =
                 java.nio.file.Files.newInputStream(file)) {
        return stream.read();
    }
}
~~~

Rule resource leak phải xét normal return, exceptional exit và cleanup. Bỏ các cạnh exception có thể giảm chi phí dựng CFG nhưng **làm mất đường lỗi thật**. Không được xem cách đó là tối ưu giữ nguyên mức bảo đảm.

## 7. Fixpoint: vì sao cùng một đỉnh được xử lý nhiều lần?

Một bài toán forward data-flow thường viết:

~~~text
IN[n]  = JOIN(OUT[p] for p in predecessors(n))
OUT[n] = TRANSFER[n](IN[n])
~~~

Một worklist algorithm dùng ý tưởng:

~~~text
worklist := initial points
while worklist not empty:
    n := pop(worklist)
    in_new := join(states of predecessors)
    out_new := transfer(n, in_new)
    if out_new changed:
        store out_new
        enqueue affected successors
~~~

Pseudocode trên chỉ diễn tả cách hoạt động, không phải implementation đầy đủ. Một loop/cycle có thể làm thông tin mới quay về điểm cũ, khiến node cần được xử lý lại.

### 7.1. Chi phí không chỉ là `O(V+E)`

Một biểu thức gần đúng:

~~~text
T_dataflow ≈ number of worklist processings
             × average cost of join/transfer
~~~

Kể cả khi `V/E` giữ nguyên, số lần state thay đổi có thể tăng nếu miền trừu tượng tinh hơn, nhiều loop hơn hoặc thứ tự xử lý không thuận lợi.

### 7.2. Lattice height và giới hạn cập nhật

Giả sử miền có chuỗi tăng nghiêm ngặt hữu hạn, transfer/join đơn điệu, thuật toán chỉ cập nhật theo chiều tăng và worklist được xử lý công bằng. Nếu `H` là số phần tử của chuỗi tăng dài nhất, một state tại một program point **không thể tăng nghiêm ngặt hơn `H-1` lần** theo mô hình đó.

Tuy nhiên, số lần **đưa nút ra worklist** có thể lớn hơn vì có lượt không thay đổi, nhiều predecessor/cạnh hoặc chi phí tính toán phụ trợ. Không dùng `H` như độ phức tạp đầy đủ của mọi solver.

### 7.3. Nhiều phần tử không đồng nghĩa nhiều mức tăng

Một miền constant propagation khái niệm:

~~~text
          TOP (unknown)
         /  |  \
    CONST 0 ... CONST n
         \  |  /
          BOTTOM
~~~

Dù có rất nhiều hằng có thể biểu diễn, chuỗi tăng tại một point có dạng:

~~~text
BOTTOM -> CONST(k) -> TOP
~~~

Do đó, **số phần tử miền** và **chiều cao chuỗi tăng** là hai đại lượng khác nhau. Số lần hội tụ không phải lúc nào cũng tỷ lệ số giá trị có thể tồn tại.

## 8. Miền trạng thái: độ chính xác đổi lấy chi phí

Phân tích tĩnh không nhất thiết lưu mọi giá trị runtime. Nó sử dụng **miền trừu tượng (abstract domain)** để mô tả những thông tin liên quan thuộc tính cần kiểm tra.

| Miền | Trạng thái ví dụ | Phù hợp với | Chi phí và giới hạn |
| --- | --- | --- | --- |
| **Nullness** | `NULL`, `NONNULL`, `MAYBE_NULL` | Nguy cơ NPE | Không lưu trị số |
| **Sign** | Negative, zero, positive | Dấu số nguyên | Không biết giá trị chính xác |
| **Constant** | `CONST(5)` hoặc `TOP` | Lan truyền hằng | Sau join khác hằng mất thông tin |
| **Interval** | `[-2,10]` | Bounds, chia cho 0 | Có thể mất tương quan biến |
| **Congruence** | Chẵn, lẻ hoặc lớp đồng dư | Một số tính chất số học | Không thay thế mọi bất biến |
| **Relational** | `x-y<=3`, `x==y` | Quan hệ nhiều biến | Chi phí biểu diễn/phép toán cao hơn |
| **Path-sensitive** | Nhiều state cho nhiều path | Điều kiện nhánh | Nguy cơ bùng nổ trạng thái |
| **Symbolic constraints** | `x>0 AND y==x+1` | Chứng minh đường đi | Solver có thể tốn nhiều tài nguyên |

Một nullness checker có thể đủ dùng miền nhỏ. Một array-bounds checker có thể cần khoảng số. Một checker phụ thuộc quan hệ giữa hai biến có thể cần miền relational.

### 8.1. Ví dụ mất tương quan ở điểm hợp

~~~java
static int divide(boolean flag) {
    int x;
    int y;

    if (flag) {
        x = 1;
        y = 0;
    } else {
        x = 0;
        y = 1;
    }

    return 100 / (x + y);
}
~~~

Hai đường thật:

| `flag` | `x` | `y` | `x+y` |
| --- | ---: | ---: | ---: |
| true | 1 | 0 | 1 |
| false | 0 | 1 | 1 |

Một interval analyzer không giữ quan hệ có thể hợp:

~~~text
x ∈ [0,1]
y ∈ [0,1]
x+y ∈ [0,2]
~~~

Nó có thể cảnh báo mẫu số bằng 0 vì tạo tổ hợp giả `(x=0,y=0)`. Một miền relational hoặc giữ riêng hai path có thể biết `x+y==1`, giảm false positive; đổi lại, số trạng thái hoặc chi phí phép join/transfer tăng.

### 8.2. Số tổ hợp và cách biểu diễn không giống nhau

Giả sử `n` biến, mỗi biến có `d` khả năng. Nếu liệt kê mọi tổ hợp độc lập:

~~~text
number of combinations = d^n
~~~

Với 10 cờ boolean:

~~~text
2^10 = 1.024
~~~

Nhưng một state vector hoặc một công thức logic có thể **mô tả nhiều tổ hợp trong một object**. Analyzer không nhất thiết khởi tạo 1.024 state objects.

Cần phân biệt:

1. Số trạng thái runtime có thể xảy ra.
2. Số phần tử của miền trừu tượng.
3. Số **state objects** được lưu tại một program point.
4. Kích thước mỗi object và độ phức tạp phép toán trên nó.

Một relational state có thể chiếm nhiều RAM/CPU hơn mười interval states nhỏ, hoặc ngược lại tùy representation. Không nên đồng nhất “ít states” với “nhẹ hơn”.

## 9. Miền vô hạn, widening và narrowing

Một miền interval trên số nguyên toán học có thể có chuỗi tăng vô hạn:

~~~text
[0,0] -> [0,1] -> [0,2] -> [0,3] -> ...
~~~

Nếu phân tích tại loop header cứ mở rộng khoảng, phép lặp fixpoint thông thường có thể không kết thúc sau số bước hữu hạn.

**Widening** gia tốc hội tụ bằng cách mở rộng trạng thái trừu tượng, ví dụ đưa một cận trên tới `+infinity`.

~~~java
static int countUntil(int limit) {
    int i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
~~~

Một interval analyzer có thể dùng widening sau một số lượt tại loop header. Điều này giảm số lần cập nhật nhưng có thể mất bất biến như cận trên phụ thuộc `limit`.

### 9.1. Các lựa chọn điển hình

| Cách làm | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Widening sớm | Hội tụ nhanh | Có thể tăng false positive |
| Widening trễ | Giữ thông tin chính xác lâu hơn | Nhiều lần lặp hơn |
| Widening với threshold | Giữ vài ngưỡng quan trọng | Phụ thuộc tập threshold |
| Narrowing sau widening | Có thể phục hồi một phần precision | Tốn thêm lượt |
| Relational invariant | Giữ quan hệ mạnh hơn | Representation và toán tử đắt hơn |

**Widening sound** không được loại trạng thái thật khỏi xấp xỉ. Nó có thể thêm những trường hợp giả, không phải tùy tiện bỏ đường lỗi để chạy nhanh.

### 9.2. Ngữ nghĩa Java và miền trừu tượng

Runtime `int` Java có 32 bit, số lượng giá trị hữu hạn và overflow theo quy tắc JVM. Nhưng công cụ có thể chọn miền interval với `-infinity/+infinity` để suy luận ở mức trừu tượng. Đó là một **quyết định về abstract domain**, không phải khẳng định tập runtime `int` là vô hạn.

Một phép tối ưu dùng số nguyên toán học mà bỏ qua Java overflow phải được xem xét nếu thuộc tính cần kiểm tra phụ thuộc tràn số.

## 10. Độ nổ đường đi: số trạng thái có thể tăng theo cấp số nhân

Giả sử chương trình có `b` nhánh nhị phân độc lập, và symbolic executor giữ riêng từng tổ hợp:

~~~text
maximum path combinations = 2^b
~~~

Ví dụ:

~~~java
static int score(boolean a, boolean b, boolean c, boolean d) {
    int result = 0;
    if (a) result += 1;
    if (b) result += 2;
    if (c) result += 4;
    if (d) result += 8;
    return result;
}
~~~

Bốn nhánh độc lập tạo tối đa `2^4=16` tổ hợp.

**Điều kiện của mô hình:** mỗi nhánh thật sự khả thi và engine không gộp paths. Một analyzer khác có thể giữ chung trạng thái, loại đường UNSAT hoặc chia sẻ ràng buộc để giảm chi phí.

### 10.1. Vòng lặp và dữ liệu mảng

~~~java
static int countTrue(boolean[] flags) {
    int count = 0;
    for (boolean flag : flags) {
        if (flag) {
            count++;
        }
    }
    return count;
}
~~~

Với mảng `n` phần tử boolean có giá trị tùy ý, có tối đa `2^n` tổ hợp true/false. Một phân tích interval có thể mô tả `count∈[0,n]` mà **không liệt kê từng tổ hợp**, nhưng nó không giữ thứ tự cờ hay mọi quan hệ giữa chúng.

### 10.2. Giới hạn unrolling và false negative

~~~java
static int readAt(int[] values, int repetitions) {
    int index = 0;
    for (int i = 0; i < repetitions; i++) {
        index++;
    }
    return values[index];
}
~~~

Với `values.length=3` và `repetitions=9`, câu lệnh cuối đọc `values[9]` và ném `ArrayIndexOutOfBoundsException`. Nếu công cụ chỉ unroll 5 lượt và không có invariant/summary, lỗi có thể không xuất hiện.

Không được diễn giải:

~~~text
Bound reached / path truncated / timeout
~~~

thành:

~~~text
All paths safe
~~~

Một kết quả thiếu bao phủ phải được báo đúng trạng thái, không biến thành `0 warnings` đáng tin.

## 11. Chi phí solver: số query không phải toàn bộ câu chuyện

Symbolic executor có thể giữ path condition:

~~~text
PC = (x > 0) AND (y == x + 1) AND (y < 10)
~~~

Sau đó nó hỏi SMT solver:

~~~text
SAT? UNSAT? UNKNOWN?
~~~

- **SAT:** ràng buộc thỏa theo mô hình được dùng; có thể có witness.
- **UNSAT:** đường không khả thi theo ràng buộc mô hình.
- **UNKNOWN:** solver chưa giải quyết được trong ngân sách.

Chi phí phụ thuộc:

- Số biến, độ dài biểu thức và dạng constraint.
- Bit-vector, array theory, string constraints, heap/reference model.
- Phép toán phi tuyến hoặc các loại logic khó.
- Khả năng reuse một phần formula.
- Solver timeout, cache và khả năng song song.

**Một query khó có thể chiếm phần lớn thời gian**, dù scanner chỉ gọi vài query. Không lấy số lượng query làm đại diện duy nhất cho solver cost.

### 11.1. Incremental solver state

Một số engine dùng push/pop và reuse tiền tố path condition thay vì giải lại từ đầu mọi nhánh. Đây là một hướng tối ưu hợp lý nếu giữ đúng semantics, nhưng vẫn cần đo cache hit và solver time thực.

### 11.2. Java overflow là ví dụ ngữ nghĩa không được bỏ qua

~~~java
static boolean wraps(int x) {
    return x > 0 && x + 1 < 0;
}
~~~

Với `x=Integer.MAX_VALUE`, phép cộng `x+1` tràn thành `Integer.MIN_VALUE` theo Java `int`, nên điều kiện có thể true. Một solver sử dụng số nguyên toán học vô hạn nhưng không mô hình overflow có thể kết luận nhánh bất khả thi **sai với JVM**.

Tăng tốc bằng mô hình không phản ánh hành vi Java không phải lựa chọn an toàn cho rule phụ thuộc tràn số.

## 12. Phân tích liên phương thức: call graph và ngữ cảnh

Một đường taint có thể đi qua:

~~~text
HTTP Controller
  -> Application Service
  -> Vendor Formatter
  -> Repository
  -> JDBC Statement.executeQuery
~~~

Công cụ cần biết những đích gọi có thể có từ interface, virtual dispatch, dependency injection, reflection hoặc proxy. Các yếu tố này làm call graph lớn hơn hoặc khó resolve hơn.

### 12.1. Context-sensitive khác context-insensitive

~~~java
static String identity(String value) {
    return value;
}

static void use(String requestValue) {
    String fixed = identity("constant");
    String external = identity(requestValue);
    process(fixed);
    process(external);
}
~~~

Ở đây `process` là method minh họa nằm ngoài đoạn code. Với phân tích quá thô, dữ liệu từ `requestValue` có thể bị gộp vào trạng thái của lời gọi `identity("constant")` và tạo false positive. Giữ **context** hoặc summary relational kiểu “return phụ thuộc arg0” có thể cải thiện.

Một context-sensitive analysis thường giữ thêm `K` context facts/states. Tuy vậy **không có công thức duy nhất** cho `K` vì nó phụ thuộc call graph, sensitivity strategy, recursion và caching.

### 12.2. Method summary tiết kiệm phân tích lặp

~~~text
Summary identity(arg0):
  return depends on arg0
  heap mutation: none, if verified
  exceptions: under verified model
~~~

Summary cho phép dùng lại khi có nhiều caller mà không mở thân method liên tục. Nhưng summary `return=CLEAN` hoặc `return=NONNULL` thiếu bằng chứng có thể bỏ sót lỗi thật.

**Tối ưu tốt là tái dùng quan hệ đúng**, không gán nhãn “safe” chỉ để xóa warning.

## 13. Heap, alias và chi phí của object sensitivity

~~~java
final class Holder {
    String value;
}

static void store(Holder holder, String input) {
    holder.value = input;
}

static String load(Holder holder) {
    return holder.value;
}
~~~

Nếu caller dùng cùng object cho `store` và `load`, dữ liệu chảy qua field `value`. Nếu dùng hai object riêng biệt và không có alias, đường đó không tồn tại.

Điều chỉnh độ nhạy ảnh hưởng cả chi phí lẫn precision:

| Mức phân biệt | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Field-insensitive | Ít heap facts hơn | Hợp các field khác nhau |
| Field-sensitive | Giữ đường dữ liệu từng field | Thêm edges/states |
| Object-insensitive | Ít receiver contexts | Dễ gộp nhiều object |
| Object-sensitive | Phân biệt instances tốt hơn | Tăng context/heap state |

Không nên bật độ nhạy cao nhất cho mọi rule; một naming check không cần points-to analysis, nhưng taint qua collection có thể rất cần.

### 13.1. Phương thức `void` vẫn có side effects

~~~java
static void addItem(java.util.List<String> items) {
    items.add("new");
}
~~~

Bỏ qua side effects chỉ vì callee trả `void` có thể làm analyzer bỏ một luồng dữ liệu hoặc dự đoán sai kích thước collection. Đó là **mất ngữ nghĩa**, không phải tối ưu an toàn.

## 14. Thư viện, JAR và external models

Trong Java, một thư viện có thể có bytecode nhưng không có source. Scanner có thể:

1. Phân tích bytecode của callee.
2. Chỉ resolve chữ ký và annotation.
3. Dùng method summary được tạo hoặc khai báo.
4. Dùng `UNKNOWN`/havoc bảo thủ.
5. Báo thiếu call target hoặc unsupported code.

Các lựa chọn này có chi phí khác nhau. Một JAR trong classpath **không đồng nghĩa toàn bộ code bên trong được quét như target**.

Một model khái niệm:

~~~text
Target: vendor.Directory.lookup(String)
Return: may be null according to verified API contract
Taint: return may depend on parameter 0
Heap effects: unknown unless evidence supplied
Artifact version: documented and verified
~~~

Mô hình có bằng chứng có thể giúp engine tránh phân tích lại dependency đắt. Nhưng model quá hẹp, ví dụ ghi nonnull hoặc sanitized không đúng, có thể dẫn tới false negative.

## 15. Ví dụ định lượng: tìm đúng nút thắt

Giả sử profiler của một scan Java trả về dữ liệu **hoàn toàn minh họa**:

~~~text
F = 800 files
R = 40 enabled rules
V = 60,000 CFG/IR nodes
E = 85,000 graph edges

Setup + parsing                 12 s
Symbol resolution               10 s
Graph construction              15 s
Syntax/style rules               6 s
Data-flow/fixpoint/solver       52 s
Reporting                        5 s
------------------------------------
Total                          100 s
~~~

Nếu giảm một nửa parse time từ 12 xuống 6 giây, giữ phần khác:

~~~text
New total = 94 s
Improvement = 6%
~~~

Nếu giảm 20 giây của data-flow/solver **nhưng giữ độ đầy đủ và mức bảo đảm**, tổng còn 80 giây, giảm 20%.

**Profile trước khi tối ưu.** Một khoản dễ sửa chưa chắc là khoản chi phối.

### 15.1. Khi so benchmark, giữ điều kiện tương đương

- Commit/revision, source set và modules.
- JDK/compiler flags, dependency/classpath versions.
- Scanner, rule profile và external models.
- Cấu hình timeout/solver/path bound.
- Cold cache hoặc warm cache.
- CPU/RAM, tải hệ thống và số worker tương đương.
- Số target được phân tích và trạng thái hoàn tất.

Một lần scan “nhanh hơn” vì module worker bị loại **không phải tối ưu trên cùng công việc**.

## 16. Metric nên thu thập

| Loại | Metric | Giải thích |
| --- | --- | --- |
| Input | File/class count, tokens, JARs, source sets | Có quét đúng phạm vi không |
| Graph | CFG nodes/edges, call targets, SCC count | Cấu trúc lớn thế nào |
| State | Abstract states, contexts, worklist pops/updates | Vòng lặp và precision |
| Solver | Queries, SAT/UNSAT/UNKNOWN, timeout count | Nút thắt symbolic |
| CPU | CPU time, utilization, threads | Tính toán hay chờ |
| Memory | Peak heap/RSS, GC pauses | OOM và contention |
| Cache | Hit/miss, invalidated summaries | Incremental hiệu quả không |
| Report | Raw/visible findings, serialization time | Phân biệt phát hiện và hiển thị |
| Completeness | Unresolved, skipped, truncated, timed out | Có giữ mức bảo đảm không |
| Triage | Confirmed TP/FP, unresolved findings | Tốc độ có đi cùng hữu ích không |

Một scan ít warning hơn vì solver bị timeout **không tương đương scan chính xác hơn**. Đo cả completeness và positive controls.

### 16.1. Wall time và CPU time khác nhau

Một job dùng 4 threads trong 30 giây wall-clock có thể tiêu thụ hơn 30 giây CPU tổng. Tăng song song có thể giảm latency nhưng tăng peak memory và GC.

Không suy hiệu suất tuyến tính chỉ từ số worker.

## 17. Caching và incremental analysis

Với một dự án Java có nhiều commit nhỏ, phân tích lại toàn bộ AST, CFG và method summaries sau mỗi thay đổi có thể rất tốn kém. **Incremental analysis** cố gắng giữ kết quả của những phần không bị ảnh hưởng và chỉ tính lại phần cần thiết.

~~~mermaid
flowchart TD
    A["Source, dependency hoặc rule change"] --> B["Tìm file, symbol và summary phụ thuộc"]
    B --> C["Tra cache AST/CFG/call summary"]
    C --> D{"Cache còn hợp lệ với JDK, classpath, model và config?"}
    D -->|Có| E["Dùng lại những facts hợp lệ"]
    D -->|Không| F["Invalidate rồi phân tích lại vùng ảnh hưởng"]
    E --> G["Ghép finding và metadata phạm vi"]
    F --> G
    G --> H["Kiểm tra completeness và CI gate"]
~~~

Sơ đồ là cách tư duy khái niệm. Cơ chế cache thực sự phụ thuộc từng engine.

### 17.1. Những thứ có thể cache

- Tokenization và AST của source file.
- Symbol index và type resolution.
- CFG/IR của method.
- Call/points-to graph substructures.
- Method summaries của data-flow.
- Kết quả rule theo symbol.
- Solver results trong những ngữ cảnh tương thích.

Cache key cần xét những yếu tố **ảnh hưởng tới kết quả**: source content, compiler flags, JDK target, dependency versions, external models, rule profile, tool version và các giả định môi trường liên quan.

### 17.2. Một thay đổi có thể ảnh hưởng nhiều caller

~~~java
static String normalize(String value) {
    return value.trim();
}
~~~

Nếu PR thay logic hoặc hợp đồng của `normalize`, những caller ở module khác có thể có luồng dữ liệu khác. Một scanner chỉ xem file mới sửa mà **không cập nhật summary của callers** có thể bỏ đường lỗi thật.

**Incremental đúng không đơn thuần là “chỉ scan changed lines”.** Nó cần theo dõi dependency/call graph và làm mới những phần chịu ảnh hưởng.

### 17.3. Cache sai có thể tạo false negative

Nếu SDK version 1 bảo đảm trả nonnull, nhưng version 2 cho phép null, summary `NONNULL` từ version cũ phải được vô hiệu hóa. Dùng lại cache sai có thể làm scanner không báo dereference null.

## 18. Worklist ordering, SCC và propagation thưa

Một data-flow solver có thể xử lý nút theo nhiều thứ tự:

- Reverse postorder (RPO) thường hữu ích cho một số phân tích forward.
- Strongly connected components (SCC) giúp tổ chức xử lý chu trình.
- Priority worklist ưu tiên những nút có ảnh hưởng downstream.
- Delta propagation chỉ lan truyền khi abstract state thật sự đổi.
- Sparse representation tránh xử lý điểm không liên quan tới thuộc tính.

~~~java
static int sumTo(int limit) {
    int sum = 0;
    for (int i = 0; i < limit; i++) {
        sum += i;
    }
    return sum;
}
~~~

Với vòng lặp, chọn thứ tự truyền thông tin hợp lý có thể giảm số lần quay lại loop header.

**Không có thứ tự luôn tối ưu** cho mọi CFG và transfer function; cần đo worklist iterations trên workload thực.

### 18.1. Đổi thứ tự khác cắt ngắn hội tụ

Nếu hai worklist schedules đều hội tụ tới fixpoint mong muốn với cùng các giả định, đổi thứ tự có thể giảm thời gian mà không thay kết quả.

Nhưng đặt giới hạn “dừng sau 100 lần xử lý” khi states còn thay đổi thì phân tích **chưa hội tụ**. Phải báo incomplete hoặc có cơ chế sound thay thế được chứng minh.

## 19. Độ nhạy phân tích là tham số hiệu năng

| Chiều sensitivity | Giảm độ nhạy có thể giúp | Nhưng có thể mất |
| --- | --- | --- |
| **Flow sensitivity** | Giảm states theo program points | Phân biệt trước/sau phép gán |
| **Path sensitivity** | Hợp nhiều nhánh | Tương quan điều kiện |
| **Context sensitivity** | Gộp caller contexts | Khác biệt giữa call sites |
| **Object sensitivity** | Gộp receiver objects | Alias precision |
| **Field sensitivity** | Gộp fields | Truyền dữ liệu qua đúng field |
| **Interprocedural depth** | Giới hạn callee cần mở | Những đường đi sâu |
| **Loop bound** | Giảm state exploration | Lỗi sau nhiều iterations |
| **Numeric precision** | Dùng sign/interval đơn giản | Những invariant quan hệ |
| **Solver budget** | Đặt trần query time | Tăng UNKNOWN |

Phải phân biệt:

1. **Over-approximation bảo thủ:** có thể giữ mọi hành vi thật và thêm trạng thái giả, tăng FP.
2. **Cắt bỏ những đường chưa xét:** có thể bỏ hành vi thật, gây FN.

Không được quảng bá hai loại thay đổi bằng cùng câu “giảm precision để nhanh” nếu ý nghĩa bảo đảm khác nhau.

## 20. Phân tầng rule theo IDE, build và CI

Để cân bằng thời gian phản hồi và phân tích sâu, có thể dùng các tầng:

| Giai đoạn | Kiểm tra thường phù hợp | Mục tiêu |
| --- | --- | --- |
| **IDE/on-save** | Checkstyle hoặc rule cú pháp nhanh | Phản hồi tương tác |
| **Local build** | Style + bug checks nhanh | Tìm lỗi sớm |
| **Pull request CI** | Security/correctness rules cần thiết, đủ scope | Chặn vi phạm mới theo policy |
| **Nightly/full scan** | Interprocedural/solver-intensive checks | Khảo sát toàn hệ thống |
| **Release gate** | Những rule và phạm vi bắt buộc cho phát hành | Quyết định rủi ro có bằng chứng |

Một rule bảo mật có tác động cao nhưng chi phí hợp lý có thể cần chạy ngay trên PR, **không nên mặc định chờ nightly**.

### 20.1. Giảm chi phí thật hay chỉ giảm số warning?

- **Disable rule:** có thể tiết kiệm computation, nhưng mất khả năng phát hiện loại vấn đề đó.
- **Exclude source:** giảm target, có thể mất module hoặc data-flow path.
- **Filter report:** chỉ giảm finding được hiển thị nếu lọc hậu xử lý; phần solver đã chạy vẫn tốn thời gian.
- **Localized suppression:** thay đổi xử lý một rule/finding theo phạm vi, không sửa runtime bug.

Cần ghi rõ cơ chế đang áp dụng; một dashboard sạch không đồng nghĩa engine chạy nhanh hơn hoặc code an toàn hơn.

## 21. Song song hóa: CPU và RAM là hai ngân sách

Khi những file hoặc module độc lập, có thể xử lý đồng thời trên nhiều worker. Với global call graph và shared fixpoint, song song hóa khó hơn do đồng bộ, cạnh liên module và state sharing.

Tác động:

- Wall-clock latency có thể giảm.
- Tổng CPU time có thể tăng vì overhead.
- Peak memory có thể tăng do nhiều state/AST tồn tại cùng lúc.
- GC, lock contention và I/O có thể thành nút thắt.
- OOM có thể khiến scanner bị kill trước khi hoàn tất.

### 21.1. Công thức Amdahl và giả định

Nếu tỉ lệ công việc có thể song song lý tưởng là `p` và có `n` workers:

~~~text
Speedup(n) = 1 / ((1 - p) + p/n)
~~~

Giả sử `p=0,75` và `n=4`:

~~~text
Speedup = 1 / (0,25 + 0,75/4)
        ≈ 2,29 lần
~~~

Công thức bỏ qua overhead và áp cho workload cố định. Thực tế có thể chậm hơn khi RAM thiếu hoặc worker tranh tài nguyên.

## 22. Giới hạn ngân sách và tính đầy đủ của scan

Scanner có thể giới hạn:

- Thời gian toàn job hoặc từng method.
- Solver timeout.
- Loop unrolling và recursion depth.
- Số path states hoặc contexts.
- Memory/heap.
- Số finding được ghi hoặc hiển thị.

**Không phải giới hạn nào cũng giống nhau.**

| Giới hạn | Điều thực sự thay đổi | Điều phải công bố |
| --- | --- | --- |
| Show 100 finding đầu | Có thể chỉ cắt hiển thị | Có finding ẩn |
| Stop scan sau 100 finding | Có thể bỏ phân tích phần còn lại | Incomplete |
| Loop unroll 5 | Đường sâu hơn chưa khám phá | Bounded coverage |
| Solver timeout | Query có thể UNKNOWN | Chưa chứng minh SAT/UNSAT |
| OOM hoặc worker killed | Kết quả bị thiếu | Scanner failure |
| Thiếu classpath | Mất possible callees | Unresolved models |
| Exclude production worker | Giảm scope và có thể mất sink | Giới hạn kết luận |

Một gate CI nên kiểm tra riêng:

~~~text
Completeness gate:
  all required modules/source sets/artifacts scanned?
  scanner and selected rules completed?
  no unacceptable unresolved targets or path truncation?

Risk gate:
  any new unwaived findings above risk threshold?
~~~

**0 warnings khi job bị skip không phải 0 bugs.**

## 23. Quy trình tìm nút thắt và tối ưu có kiểm chứng

### Bước 1 — Cố định dữ liệu đầu vào

Ghi commit, modules, source sets, JDK, compiled outputs, dependencies, external models, rule profile, timeout và phần hardware dùng để đo.

### Bước 2 — Thu số đo baseline

Thu wall/CPU time, peak RAM, `F/L/R/V/E/K` khi có, số worklist iterations, solver queries, cache hits, số finding và completeness state.

### Bước 3 — Khoanh phần chi phối

Đặt câu hỏi:

- Parse có chậm vì tệp quá lớn hoặc generated code không?
- Graph build có nhiều call targets từ interface/reflection?
- Worklist có lặp nhiều tại SCC/loop?
- Solver có vài query đặc biệt khó?
- GC/OOM có trở thành nút thắt khi tăng workers?
- Cache miss có tăng sau một thay đổi nhỏ không?

### Bước 4 — Nêu giả thuyết đo được

~~~text
Observation:
  repeated analysis of same library method dominates time.

Proposed optimization:
  cache verified method summary by matching dependency/model version.

Expected:
  fewer repeated transfer computations; same required data flows.

Guardrails:
  invalidate upon dependency or rule changes;
  positive controls still trigger;
  scope remains unchanged.
~~~

### Bước 5 — Thử một thay đổi mỗi lần

Không đồng thời bật cache, giảm loop bound và tắt rule security rồi gán toàn bộ cải thiện cho cache. Khi thay một biến, khả năng giải thích finding diffs tốt hơn.

### Bước 6 — Đo lại

So cùng commit/toolchain/scope, ghi cả timing, RAM, warning counts, timeout, UNKNOWN và các positive/negative control tests.

### Bước 7 — Giữ hoặc hoàn tác

Chỉ chấp nhận nếu lợi ích có ý nghĩa, không mất tính đầy đủ yêu cầu và những thay đổi precision/false positive được hiểu, ghi rõ.

## 24. Bảng tối ưu và bẫy tương ứng

| Kỹ thuật | Giảm chi phí | Bẫy |
| --- | --- | --- |
| Share AST cho các checks | Parse/traversal | AST dùng sai source version |
| Cache CFG, IR, summaries | Phân tích lặp lại | Invalidating callers không đủ |
| Incremental theo dependency graph | Mã không ảnh hưởng | Chỉ quét changed lines |
| Sparse def-use propagation | Facts/edges không cần | Bỏ một edge thật |
| SCC/worklist ordering | Visits dư | Ngừng trước fixpoint |
| Sound widening | Số iterations | False positive tăng |
| Solver push/pop | Rebuilding constraints | Cache dùng sai assumptions |
| Path pruning theo UNSAT | States bất khả thi | Coi UNKNOWN là UNSAT |
| Rule profile theo giai đoạn | Chi phí không cần ngay | Bỏ rule security trọng yếu |
| Parallel processing | Wall-clock | Peak memory/OOM tăng |
| External library summaries | Phân tích thư viện | Model quá hẹp gây FN |
| Exclude đúng source ngoài target | Parse và diagnostics | Mất production flow |
| Tăng timeout hợp lý | Tránh dừng sớm | Có thể tăng thời gian CI |

Một tối ưu giữ lời hứa soundness phải **không loại những hành vi runtime thật** thuộc thuộc tính và phạm vi được xét.

## 25. Bài tập thực hành có đáp án

### Bài A — Tệp và token

Dự án A có 1.000 file, tổng 100.000 token. Dự án B có 100 file, tổng 500.000 token.

**Câu hỏi:** Với mô hình parse tuyến tính theo token, dự án nào có phần parse nhiều hơn?

**Đáp án:** B, dưới giả định đã nêu. Chi phí theo file/I/O vẫn có thể thay đổi thứ tự thời gian thực.

### Bài B — Thêm rule

Parser/IR chung tốn 80 giây; 10 rule đơn giản tốn 10 giây. Thêm 10 rule tương tự, mỗi rule tốn 1 giây và không ảnh hưởng phần chung.

**Đáp án:** Tổng từ 90 lên **100 giây**, không phải 180 giây.

### Bài C — Một lượt duyệt graph

CFG có 5.000 nodes, 8.000 edges.

**Đáp án:** Một lượt BFS/DFS với adjacency list có chi phí `O(V+E)`. Fixpoint toàn cục có thể xử lý nút nhiều lần.

### Bài D — Constant domain

Miền constant có vô số/hoặc rất nhiều giá trị `CONST(k)` nhưng chuỗi tăng chỉ `BOTTOM -> CONST(k) -> TOP`.

**Đáp án:** Không phải duyệt mọi hằng để hội tụ; giới hạn cập nhật nghiêm ngặt phụ thuộc chiều cao chuỗi tăng.

### Bài E — 12 nhánh nhị phân

Nếu mọi tổ hợp có thể và executor giữ riêng từng đường:

**Đáp án:** `2^12 = 4.096` tổ hợp tối đa.

### Bài F — Mất tương quan

Interval analyzer báo chia cho 0 ở `100/(x+y)` khi `x,y∈[0,1]`, nhưng code thật chỉ có cặp `(1,0)` và `(0,1)`.

**Đáp án:** Có thể là FP do mất tương quan. Domain relational hoặc path-sensitive có thể loại tổ hợp `(0,0)` giả, nhưng tăng chi phí.

### Bài G — Widening sớm

**Đáp án:** Ít iterations hơn nhưng khoảng trừu tượng rộng hơn và có thể tạo FP. Widening sound vẫn phải giữ mọi hành vi thật.

### Bài H — Cache dependency không đúng version

SDK version 2 cho phép null, scanner giữ cached summary `NONNULL` từ version 1.

**Đáp án:** Có thể gây FN ở null dereference. Cache key/invalidation phải xét version và contract.

### Bài I — CI nhanh do bỏ module

Trước scan `api, domain, worker` mất 180 giây; sau chỉ scan `api` mất 50 giây.

**Đáp án:** Không chứng minh tối ưu cùng công việc. Scope giảm, có thể bỏ các sink và data flows ở worker.

### Bài J — UNKNOWN tăng sau giảm timeout

Sau giảm solver timeout, job nhanh hơn 40% nhưng có 300 `UNKNOWN` mới.

**Đáp án:** Chưa thể nói mức bảo đảm không đổi. Phải ghi incomplete và điều tra ảnh hưởng tới finding, positive controls.

### Bài K — Amdahl

75% workload có thể song song, 4 workers, bỏ qua overhead.

**Đáp án:** `1/(0,25+0,75/4) ≈ 2,29` lần.

### Bài L — Đúng nút thắt

Một scan 100 giây: parse 12 giây, data-flow/solver 52 giây. Chọn X giảm một nửa parse hoặc Y giảm 20 giây data-flow mà giữ scope.

**Đáp án:** X giảm 6 giây → tổng 94 giây. Y giảm 20 giây → tổng 80 giây. Y có lợi hơn theo giả định các hạng khác không đổi.

### Bài M — Thiết kế benchmark

**Yêu cầu:** Muốn đo chi phí khi bật nhóm taint rule mới, cần cố định gì và đo gì?

**Gợi ý đáp án:**

~~~text
Fix:
  commit, modules/source sets, dependency/classpath,
  JDK, scanner version, CPU/RAM and cache mode.

Change:
  exactly one rule group.

Measure:
  wall/CPU time, peak memory, graph/context/solver metrics,
  findings, timeouts, UNKNOWN and scan coverage.

Accept:
  scope unchanged, positive controls retained,
  observed performance change and finding diffs explained.
~~~

### Bài N — Chi phí developer triage

Rule A chạy nhanh nhưng sinh 3.000 FP; rule B chạy thêm 2 phút nhưng phát nhiều TP hữu ích.

**Đáp án:** Cần xem **tổng chi phí quy trình**, gồm CI latency, công sức triage, khả năng phát hiện vấn đề thật và mức rủi ro bỏ sót. CPU time không phải chỉ số duy nhất.

## 26. Checklist tối ưu không làm mất bảo đảm

1. **Đúng commit, JDK, classpath và compiled artifact?**
2. **Những module, source set và generated code cần thiết vẫn được quét?**
3. **Rule profile không vô tình mất rule quan trọng?**
4. **CFG có giữ các cạnh exception/call hợp lệ?**
5. **Abstract domain đủ biểu diễn thuộc tính cần kiểm tra?**
6. **Worklist đã hội tụ, hay dừng do budget?**
7. **Widening có sound với ngữ nghĩa miền?**
8. **Cache đã invalidate theo source, dependency, model, config?**
9. **Có UNKNOWN, path truncation hoặc missing callee không?**
10. **Có đo wall time, peak RAM và các phase chi phối không?**
11. **Positive/negative regression controls còn đúng không?**
12. **CI completeness gate có tách khỏi số warning và risk gate không?**

## 27. Ghi nhớ

- **Số tệp `F`, source size `L`, rule count `R`, graph size `V/E` và chi phí miền trạng thái là các chiều khác nhau.** Không có công thức tuyến tính duy nhất cho mọi scanner.
- **Một lượt đồ thị** có thể `O(V+E)`, nhưng **data-flow fixpoint** cần nhiều lần xử lý; chi phí phụ thuộc chiều cao lattice, worklist và phép join/transfer.
- **Miền lớn không đồng nghĩa liệt kê mọi giá trị**; chiều cao chuỗi tăng khác số trạng thái, còn path-sensitive analysis có thể gặp `2^b` tổ hợp.
- **Widening, summaries, caching, incremental analysis và worklist ordering** có thể giảm chi phí, nhưng phải giữ ngữ nghĩa và invalidate đúng. Cắt bỏ đường chưa khám phá là một đánh đổi khác.
- **Call graph, heap alias, context sensitivity và SMT solver** thường là nút thắt mà số dòng mã không phản ánh.
- **Song song hóa** có thể giảm wall-clock nhưng tăng RAM/GC; profiling thực tế quan trọng hơn giả định thêm CPU luôn nhanh.
- **Phải đo cùng phạm vi, rule, toolchain và trạng thái hoàn tất**. Scan nhanh hơn do thiếu module hoặc timeout không phải một cải thiện tương đương.
- Trong **IDE, build và CI**, tối ưu cần đi kèm **completeness gate**, regression controls và giải thích rõ những giới hạn còn lại; **0 warning không đồng nghĩa không có lỗi**.


