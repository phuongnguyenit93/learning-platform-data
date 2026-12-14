# Nguyên nhân cảnh báo sai từ hợp nhất nhánh và đường đi không khả thi

Trong chương **Cảnh báo sai và bỏ sót** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, một tình huống thường gặp khi phân tích tĩnh Java là công cụ báo **có thể xảy ra lỗi** tại một dòng mã, nhưng khi kiểm tra luồng điều khiển, ta phát hiện **không có lần thực thi nào thỏa cùng lúc mọi điều kiện cần để tới lỗi đó**.

Hai nguyên nhân trọng tâm là:

- **Hợp nhất nhánh (branch merge/join):** thông tin từ nhiều đường điều khiển được kết hợp thành một trạng thái trừu tượng. Phép kết hợp có thể làm mất **tương quan giữa các biến, điều kiện và giá trị**.
- **Đường đi không khả thi (infeasible path):** công cụ có thể dựng một trace qua các cạnh CFG hoặc data-flow riêng lẻ, nhưng các ràng buộc của toàn trace **mâu thuẫn nhau** nên không thể xảy ra trên một lần chạy thật.

Bài học kết nối chủ đề này với đồ thị luồng điều khiển (CFG), phân tích luồng dữ liệu, diễn giải trừu tượng, điểm cố định, SSA, path sensitivity, symbolic execution, false positive/false negative và cách triage cảnh báo Java trong IDE, build, CI. Ta sẽ dùng các ví dụ nullness, quan hệ số học, SQL injection và heap alias để hiểu chính xác **vì sao mô hình có thể thấy nguy cơ mà chương trình thật không có**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **cảnh báo tiềm tàng**, **false positive**, **lỗi đã xác nhận**, **UNKNOWN** và **bằng chứng an toàn**.
2. Xác định **điểm hợp nhất CFG** và viết phép `join` của các trạng thái trừu tượng.
3. Tính được tập trạng thái thật và tập trạng thái trừu tượng sau hai nhánh `if/else`.
4. Giải thích vì sao **xấp xỉ từng biến riêng rẽ** có thể tạo tổ hợp giá trị không xuất hiện trong thực tế.
5. Phát hiện trace yêu cầu đồng thời `flag` và `!flag` hoặc hai điều kiện số học mâu thuẫn.
6. Đọc cảnh báo `NullPointerException` và taint từ các nhánh phụ thuộc nhau trong Java.
7. Hiểu chức năng và giới hạn của **path sensitivity, SSA phi, relational domains, SMT và CEGAR**.
8. Triage cảnh báo có căn cứ, không vội suppress và không làm mất soundness khi giảm false positives.

## 2. False positive có nghĩa gì?

Đối với một quy tắc và một vị trí lỗi xác định, **false positive (cảnh báo sai)** là trường hợp công cụ phát cảnh báo nhưng **không tồn tại hành vi runtime hợp lệ nào vi phạm tính chất đó trong phạm vi và giả định đang xét**.

Giả sử rule báo `NullPointerException` ở `name.length()`:

- Nếu có một đường thực thi làm `name == null` tại phép gọi, cảnh báo có cơ sở.
- Nếu **mọi đường thực thi đến phép gọi** đều làm `name != null` nhưng analyzer vẫn suy ra `MAYBE_NULL`, finding đó là false positive.
- Nếu chưa rõ return của một thư viện, một field có bị thread khác sửa hay không, hoặc call graph có đầy đủ không, **không được tự gọi cảnh báo là false positive**. Nó vẫn là cảnh báo cần điều tra.

| Trạng thái | Ý nghĩa |
|---|---|
| **Potential warning** | Mô hình chưa loại trừ được khả năng lỗi |
| **Confirmed bug** | Có bằng chứng hoặc phản ví dụ thực thi khả thi |
| **False positive** | Đã xác định cảnh báo không tương ứng vi phạm thật trong phạm vi đã xét |
| **False negative** | Có vi phạm thật nhưng rule không báo như kỳ vọng |
| **No warning** | Không có finding hiển thị theo cấu hình; chưa phải chứng minh |
| **UNKNOWN** | Chưa đủ chứng cứ xác nhận lỗi hoặc chứng minh an toàn |
| **Proven safe for P** | Chứng minh sound cho tính chất P dưới assumptions cụ thể |

Một **đường trừu tượng** trong báo cáo không tự là phản ví dụ runtime. Ngược lại, thử vài input mà không tái hiện được lỗi cũng không đủ chứng minh cảnh báo sai.

### 2.1. Cảnh báo dư có thể là hệ quả của phân tích sound

Phân tích dựa trên **over-approximation** cố bảo đảm rằng mọi trạng thái thật được bao phủ bởi trạng thái trừu tượng. Để không bỏ sót lỗi, nó có thể chấp nhận thêm những trạng thái không thể xảy ra.

Vì vậy, việc một rule báo dư không nhất thiết có nghĩa engine tính toán sai. Nó có thể đang vận hành **đúng theo miền trừu tượng đã chọn**, nhưng miền ấy không đủ chính xác để loại đường giả.

## 3. Điểm hợp nhất nhánh trong CFG

Xem đoạn Java:

~~~java
static int select(boolean flag) {
    int x;
    if (flag) {
        x = 2;
    } else {
        x = 8;
    }
    return x;
}
~~~

Sơ đồ:

~~~mermaid
flowchart TD
    A["Entry"] --> B{"flag?"}
    B -->|true| T["x=2"]
    B -->|false| F["x=8"]
    T --> J["Join"]
    F --> J
    J --> R["return x"]
~~~

Giá trị runtime ở join chỉ có:

\[
V(x)=\{2,8\}
\]

Một phân tích **interval** có thể biểu diễn:

\[
I(x)=[2,8]
\]

Khoảng này còn chứa `3,4,5,6,7` — các giá trị không xuất hiện trong chương trình đã cho. Nếu sau join có:

~~~java
if (x == 5) {
    reportError();
}
~~~

thì interval `[2,8]` **không loại được `5`**, mặc dù theo ngữ nghĩa Java của đoạn code, nhánh lỗi bất khả thi.

### 3.1. Phép join trừu tượng

Nếu trạng thái sau hai nhánh là `A_true` và `A_false`, trạng thái tại join thường được tính:

\[
A_{\mathrm{join}}=A_{\mathrm{true}}\sqcup A_{\mathrm{false}}
\]

Với một **may-analysis**, join phải bảo đảm vẫn chứa **khả năng từ cả hai nhánh**. Nếu chỉ lấy giao và bỏ giá trị ở một nhánh, bộ phân tích có thể thiếu soundness, dẫn đến false negative.

Các miền khác nhau có độ chính xác khác nhau:

| Miền | Biểu diễn kết quả ví dụ | Điều có thể mất |
|---|---|---|
| Interval | `[2,8]` | Các lỗ hổng trong tập giá trị |
| Tập hữu hạn | `{2,8}` | Không mất thông tin đơn biến trong ví dụ |
| Disjunctive/path-sensitive | Giữ hai nhánh cùng điều kiện | Ít mất hơn nhưng tốn trạng thái |
| Relational domain | Giữ các bất biến nhiều biến | Tốn phép tính, không luôn phù hợp mọi property |

**Không phải mọi phép join đều gây false positive**. Join hai trạng thái non-null vẫn có thể là non-null. Cảnh báo dư xuất hiện khi thông tin bị gộp **đúng loại thông tin mà rule cần để loại lỗi**.

## 4. Mất tương quan: từng biến đúng nhưng cặp giá trị sai

Một ví dụ sâu hơn: bộ phân tích có thể giữ **đúng tập giá trị của từng biến**, nhưng vẫn tạo ra lỗi giả vì không giữ quan hệ giữa chúng.

~~~java
static boolean equal(boolean flag) {
    int x;
    int y;

    if (flag) {
        x = 0;
        y = 1;
    } else {
        x = 1;
        y = 0;
    }

    return x == y;
}
~~~

Bảng runtime:

| `flag` | `x` | `y` | `x == y` |
|---|---:|---:|---|
| `true` | 0 | 1 | `false` |
| `false` | 1 | 0 | `false` |

Tập trạng thái thật:

\[
R=\{(0,1),(1,0)\}
\]

Với mọi trạng thái thuộc `R` đều có `x≠y`. Do đó, thêm nhánh sau sẽ không làm `reportError()` chạy:

~~~java
if (x == y) {
    reportError();
}
~~~

### 4.1. Xấp xỉ không quan hệ

Một bộ phân tích **non-relational** có thể giữ:

\[
V(x)=\{0,1\},\qquad V(y)=\{0,1\}
\]

Nhưng khi kết hợp hai tập **độc lập**, nó phải chấp nhận tích Descartes:

\[
\widehat{R}=V(x)\times V(y)
\]

Tức là:

\[
\widehat{R}=\{(0,0),(0,1),(1,0),(1,1)\}
\]

Tập này chứa thêm `(0,0)` và `(1,1)`, hai trạng thái **không thể xuất hiện** ở chương trình thực nhưng thỏa `x==y`. Nếu rule kiểm tra equality trên tập trừu tượng, nó có thể báo nhánh lỗi.

**Điểm cốt lõi:** biết `x∈{0,1}` và `y∈{0,1}` không đồng nghĩa mọi cặp giá trị của chúng đều khả thi. Hai giá trị được **chọn bởi cùng một nhánh**, không được chọn độc lập.

### 4.2. Minh họa trên đồ thị

~~~mermaid
flowchart TD
    E["Entry"] --> C{"flag?"}
    C -->|true| L["x=0; y=1"]
    C -->|false| R["x=1; y=0"]
    L --> J["Join: x∈{0,1}, y∈{0,1}"]
    R --> J
    J --> Q{"x == y?"}
    Q -->|Abstract: possible| W["Potential warning"]
    Q -->|Runtime: impossible| S["No feasible error path"]
~~~

Mô hình trừu tượng **đã quên** điều kiện `x+y=1` hoặc `x!=y`.

## 5. Giải thích bằng tập trạng thái và soundness

Gọi `Reach` là tập trạng thái thật có thể tới một điểm, `A` là trạng thái trừu tượng và `γ(A)` là tập các trạng thái cụ thể mà `A` biểu diễn.

Với một over-approximation sound:

\[
Reach\subseteq\gamma(A)
\]

Gọi `Bad` là tập trạng thái vi phạm tính chất đang xét.

Nếu:

\[
\gamma(A)\cap Bad=\varnothing
\]

thì chắc chắn:

\[
Reach\cap Bad=\varnothing
\]

Tức có thể **chứng minh an toàn cho tính chất cụ thể** trong phạm vi và assumptions đó.

Nhưng nếu:

\[
\gamma(A)\cap Bad\ne\varnothing
\]

ta **không suy ra** `Reach∩Bad≠∅`. Phần giao có thể chỉ gồm những trạng thái dư do join.

Ở ví dụ `x==y`:

~~~text
Reach:
    (0,1), (1,0)

Abstract possibilities:
    (0,0), (0,1), (1,0), (1,1)

Bad:
    x == y

Abstract intersection Bad:
    (0,0), (1,1)       <- trạng thái giả

Reach intersection Bad:
    rỗng
~~~

Kết quả checker báo **may be reachable** chưa phải xác nhận lỗi. Nó là một **sự thất bại trong việc chứng minh nhánh lỗi bất khả thi** bằng miền trừu tượng đang dùng.

## 6. Đường đi không khả thi là gì?

**Đường đi không khả thi** (*infeasible path*) là trace đòi hỏi các điều kiện **không thể đồng thời được thỏa** bởi một execution hợp lệ.

~~~java
static void run(boolean flag) {
    if (flag) {
        actionA();
    }
    if (!flag) {
        actionB();
    }
}
~~~

Nếu công cụ ghép một trace chứa **cả `actionA()` và `actionB()`** trong cùng lần gọi, trace đó đòi:

\[
flag=true\ \land\ flag=false
\]

Công thức này **UNSAT**. Hai nhánh có thể chạy trong **những lần gọi khác nhau**, nhưng không thể đồng thời chạy trong **một** lần gọi khi `flag` là cùng biến local không bị gán lại.

*Lưu ý:* đây là mảnh code minh họa điều kiện; `actionA` và `actionB` được giả định là các helper có định nghĩa phù hợp.

### 6.1. Data-flow path khác runtime execution path

- **Call graph:** call site có thể gọi method nào.
- **CFG:** câu lệnh nào có thể tới câu lệnh nào và dưới điều kiện nào.
- **Data-flow:** giá trị/taint đi từ biến, tham số, return hoặc field nào tới vị trí khác.
- **Path feasibility:** có một assignment cho input/state thỏa **mọi điều kiện** của trace và ngữ nghĩa những bước chuyển không?

Một trace source-to-sink có thể dùng toàn các cạnh data-flow riêng lẻ hợp lệ mà **không tương ứng bất kỳ execution nào** nếu các guard mâu thuẫn nhau. Đó là nguyên nhân phổ biến của cảnh báo giả khi phân tích **path-insensitive**.

## 7. Ví dụ nullness: join làm quên điều kiện bảo vệ

~~~java
static int safeLength(boolean flag) {
    String text;

    if (flag) {
        text = null;
    } else {
        text = "ready";
    }

    if (!flag) {
        return text.length();
    }
    return 0;
}
~~~

Kiểm tra mọi đường:

| `flag` | `text` sau nhánh đầu | `length()` chạy? | Kết quả |
|---|---|---|---|
| `true` | `null` | Không | 0 |
| `false` | `"ready"` | Có | 5 |

Vậy tại **đúng phép dereference**, `text` luôn khác `null`.

Tuy nhiên, một phân tích nullness chỉ theo dõi từng biến có thể sau join giữ:

~~~text
text.nullness = MAYBE_NULL
flag         = UNKNOWN
~~~

Khi đi qua điều kiện `if (!flag)`, analyzer tinh chỉnh `flag=false`, nhưng nếu **không còn mối liên hệ giữa `flag` và `text`**, nó vẫn giữ `text=MAYBE_NULL` và có thể báo `NullPointerException`.

### 7.1. Khi nào lập luận này không còn đúng?

~~~java
static int unsafeWhenFlagChanges(boolean flag, boolean flip) {
    String text = flag ? null : "ready";
    if (flip) {
        flag = !flag;
    }

    if (!flag) {
        return text.length();
    }
    return 0;
}
~~~

Với `flag=true` ban đầu và `flip=true`, ta nhận `text=null` rồi `flag=false`, khiến dereference **thực sự lỗi**. Không được loại warning chỉ vì “hai lần kiểm tra dùng cùng tên biến”; cần xác minh **giá trị không thay đổi giữa các lần kiểm tra**.

## 8. Ví dụ bảo mật: source ở một nhánh, sink ở nhánh còn lại

Giả sử `userInput` đến từ một nguồn HTTP không tin cậy, còn `executeRawSql` là helper thực thi chuỗi SQL raw.

~~~java
static void route(boolean trustedMode, String userInput) {
    String sql;
    if (trustedMode) {
        sql = "SELECT id FROM users";
    } else {
        sql =
            "SELECT id FROM users WHERE name = '" + userInput + "'";
    }

    if (trustedMode) {
        executeRawSql(sql);
    }
}
~~~

Nhìn từng trường hợp:

| `trustedMode` | `sql` | Sink chạy? | Input đến sink? |
|---|---|---|---|
| `true` | SQL hằng | Có | Không |
| `false` | SQL ghép input | Không | Không có lần gọi sink |

Không có đường **userInput → raw SQL sink** trong một lần chạy của đoạn code này, giả sử `trustedMode` là cùng local không đổi.

Một may-taint analysis thô:

~~~text
After first if:
    sql.taint = MAYBE_TAINTED

At second if:
    trustedMode = true
    sql.taint = MAYBE_TAINTED  // correlation đã mất

Potential SQL injection warning
~~~

Cảnh báo có thể là **false positive do join/path correlation**, không nhất thiết là lỗi của việc đánh dấu `userInput` làm source.

### 8.1. Sink phải được nhận diện đúng API

Trong ứng dụng JDBC, một sink raw SQL tiêu biểu là `java.sql.Statement.executeQuery(String)` khi chuỗi query được ghép từ input. Điều này **khác** với truyền input làm parameter value:

~~~java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement ps = db.prepareStatement(sql)) {
    ps.setString(1, userInput);
    ps.executeQuery();
}
~~~

`userInput` vẫn có nguồn untrusted nhưng đã được **bind dưới dạng giá trị SQL**, không ghép vào cú pháp. Một cảnh báo có thể sai vì **nhầm sink context**, ngay cả khi không có vấn đề join. Khi triage phải xác định nguyên nhân thật, không gộp tất cả thành “infeasible path”.

## 9. Ví dụ Java chạy được: so sánh trạng thái thật và xấp xỉ độc lập

Tệp `BranchMergeDemo.java` sau dùng JDK 11+, không cần thư viện ngoài. Nó mô phỏng việc lấy **tập giá trị riêng của x và y**, rồi xét mọi tổ hợp trừu tượng.

~~~java
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public final class BranchMergeDemo {
    static final class Pair {
        final int x;
        final int y;

        Pair(int x, int y) {
            this.x = x;
            this.y = y;
        }

        @Override
        public String toString() {
            return "(" + x + "," + y + ")";
        }
    }

    static Pair execute(boolean flag) {
        return flag ? new Pair(0, 1) : new Pair(1, 0);
    }

    static int safeLength(boolean flag) {
        String text = flag ? null : "ready";
        if (!flag) {
            return text.length();
        }
        return 0;
    }

    public static void main(String[] args) {
        List<Pair> feasible = Arrays.asList(
            execute(true), execute(false)
        );

        Set<Integer> possibleX = new LinkedHashSet<>();
        Set<Integer> possibleY = new LinkedHashSet<>();
        boolean realEqualityPossible = false;

        for (Pair state : feasible) {
            possibleX.add(state.x);
            possibleY.add(state.y);
            realEqualityPossible |= state.x == state.y;
        }

        boolean abstractEqualityPossible = false;
        for (int x : possibleX) {
            for (int y : possibleY) {
                abstractEqualityPossible |= x == y;
            }
        }

        System.out.println("Real states: " + feasible);
        System.out.println("Real x==y possible: "
            + realEqualityPossible);
        System.out.println("Independent x==y possible: "
            + abstractEqualityPossible);
        System.out.println("safeLength(true): " + safeLength(true));
        System.out.println("safeLength(false): " + safeLength(false));
    }
}
~~~

Biên dịch và chạy:

~~~bash
javac BranchMergeDemo.java
java BranchMergeDemo
~~~

Kết quả dự kiến:

~~~text
Real states: [(0,1), (1,0)]
Real x==y possible: false
Independent x==y possible: true
safeLength(true): 0
safeLength(false): 5
~~~

Đây là **demo mô hình hóa**: nó không đọc AST hoặc bytecode, không tìm lỗi SQL và không là một static analyzer hoàn chỉnh. Điều nó cho thấy là **cùng tập input hợp lệ** có thể cho kết luận khác nhau khi **giữ cặp giá trị** so với khi **chiếu từng biến rồi kết hợp độc lập**.

## 10. Hợp nhất CFG, abstract join và path merge

Những thuật ngữ này có liên hệ nhưng cần phân biệt:

| Thuật ngữ | Câu hỏi | Ví dụ |
|---|---|---|
| **CFG join point** | Những cạnh nào nhập vào cùng một nút? | Hai nhánh `if/else` cùng tới câu lệnh sau |
| **Abstract-state join** | Kết hợp dữ kiện hai nhánh thế nào? | `NULL ⊔ NON_NULL = MAYBE_NULL` |
| **Path merge** | Có giữ riêng từng đường hay gộp vào một trạng thái? | Một summary chung ở call site |
| **Loss of correlation** | Sau gộp còn nhớ quan hệ giữa biến không? | `x+y=1` bị mất |
| **Infeasible path** | Trace có thỏa mọi điều kiện được không? | `flag∧¬flag` |
| **Path refinement** | Tinh chỉnh có loại được đường giả không? | Solver chứng minh UNSAT |

**Không phải mọi false positive đều xuất phát từ join**. Chúng còn có thể đến từ alias giả, call graph quá rộng, library summary quá bảo thủ hoặc source/sink model sai.

## 11. SSA và phi-node không tự bảo toàn mọi quan hệ

**Static Single Assignment (SSA)** biến mỗi lần gán thành một tên riêng. Sau hai nhánh:

~~~java
int x;
if (flag) {
    x = 0;
} else {
    x = 1;
}
consume(x);
~~~

ý tưởng SSA có thể viết:

~~~text
true path:  x1=0
false path: x2=1
join:       x3=phi(x1,x2)
consume(x3)
~~~

`phi` lấy giá trị theo **predecessor thực sự**. Nhưng một analyzer có thể chỉ ghi `x3∈{0,1}`. Nếu có hai phi nodes `x3` và `y3` cùng phụ thuộc predecessor, công cụ **vẫn có thể** mất liên hệ giữa lựa chọn của chúng nếu chỉ giữ hai tập giá trị độc lập.

SSA giúp biểu diễn data-flow, **không tự tương đương path-sensitive analysis**. Muốn chứng minh `x!=y`, cần giữ lựa chọn predecessor cùng nhau hoặc một invariant/quan hệ tương đương.

## 12. Path sensitivity và path conditions

Một phân tích **path-sensitive** lưu hoặc biểu diễn điều kiện đường đi đủ để tránh kết hợp các khả năng không tương thích.

Với ví dụ `x,y`:

~~~text
Path A:
    condition = flag
    x=0; y=1

Path B:
    condition = !flag
    x=1; y=0
~~~

Khi kiểm tra `x==y`:

~~~text
Path A:
    flag AND (0==1) -> UNSAT

Path B:
    !flag AND (1==0) -> UNSAT
~~~

Nếu đã bao phủ mọi đường tới điểm kiểm tra và mô hình đúng, có thể chứng minh nhánh `x==y` bất khả thi.

### 12.1. Vì sao không luôn giữ mọi đường?

Với `n` nhánh độc lập, số đường có thể tăng theo hàm mũ. Vòng lặp, đệ quy, callbacks và luồng đồng thời khiến không thể liệt kê hết các lịch sử thực thi trong trường hợp tổng quát. Bộ phân tích thường phải:

- Giới hạn độ sâu hoặc số đường;
- Dùng symbolic formulas;
- Gộp các đường tương đương theo property;
- Dùng trace partitioning, relational summaries hoặc predicate abstraction;
- Dùng widening ở vòng lặp;
- Trả `UNKNOWN` khi hết time/memory.

**Tăng path sensitivity có thể giảm false positive**, nhưng cần cân bằng hiệu năng và chưa chắc xử lý được unknown library effects hoặc heap model thiếu.

## 13. Relational domains giữ bất biến liên biến

Một hướng khác là giữ **quan hệ** thay vì chỉ tập giá trị từng biến.

Ở ví dụ:

~~~text
true:  x=0, y=1
false: x=1, y=0
~~~

trên cả hai đường đều đúng:

\[
x+y=1,\qquad 0\le x\le1,\quad 0\le y\le1
\]

Với số nguyên, nếu `x==y` thì:

\[
2x=1
\]

không thể thỏa. Một miền relational đủ mạnh có thể chứng minh nhánh lỗi không tới được **mà không cần duy trì hai đường riêng**.

| Miền/phương pháp | Dữ kiện có thể giữ | Chi phí/giới hạn |
|---|---|---|
| Intervals | Cận `[min,max]` từng biến | Mất quan hệ liên biến |
| Finite value sets | Một số giá trị rời rạc | Mất cặp tương quan nếu biểu diễn độc lập |
| Octagons | Ràng buộc dạng `±x±y≤c` | Đắt hơn interval |
| Polyhedra | Quan hệ tuyến tính nhiều biến | Chi phí lớn hơn |
| Disjunction of states | Từng trạng thái/đường khả dĩ | Nổ số nhánh |
| Symbolic formulas | Điều kiện logic và quan hệ | Solver cost |
| Predicate abstraction | Những predicate đã chọn | Phụ thuộc predicate/refinement |

Không có miền nào luôn tốt nhất. Nullness, strings, arrays, heap alias và dynamic dispatch có thể cần những abstraction khác.

## 14. Symbolic execution và SMT kiểm tra feasibility

**Symbolic execution** dùng biến ký hiệu cho input và thu thập **path constraints**.

~~~java
static void check(int count) {
    if (count > 10) {
        if (count < 5) {
            reportError();
        }
    }
}
~~~

Đường tới `reportError()` đòi:

\[
count>10\ \land\ count<5
\]

Một solver có thể trả **UNSAT**. Điều đó chứng minh **trace này bất khả thi trong mô hình đúng**, không tự chứng minh mọi trace đến những sink khác đều bất khả thi.

### 14.1. Các kết quả solver cần phân biệt

- **SAT:** có nghiệm của công thức; cần kiểm tra encoding có phản ánh execution thực hay chỉ là over-approximation.
- **UNSAT:** không có nghiệm theo encoding; có thể loại trace nếu encoding sound với hành vi đang xét.
- **UNKNOWN/TIMEOUT:** solver chưa kết luận; **không được** coi là UNSAT hay an toàn.

### 14.2. Ngữ nghĩa Java cần được mô hình chính xác

~~~java
int x = Integer.MAX_VALUE;
int y = x + 1;  // Integer.MIN_VALUE
~~~

Java `int` có overflow 32-bit. Một solver giả định `int` là số nguyên toán học không giới hạn có thể đưa ra kết quả khác Java. Tương tự, cần xét short-circuit, exceptions, casts, alias, field writes, dynamic calls và library summaries.

**Một kết luận UNSAT chỉ có giá trị nếu công thức path conditions và transfer semantics đúng với chương trình thực**, trong phạm vi và assumptions được công bố.

## 15. CEGAR: dùng đường giả để tinh chỉnh mô hình

**Counterexample-Guided Abstraction Refinement (CEGAR)** bắt đầu từ mô hình đủ rẻ, sau đó tăng độ chính xác khi cần.

~~~mermaid
flowchart TD
    A["Over-approximate model"] --> B{"Abstract path to Bad?"}
    B -->|No| S["SAFE for P if sound"]
    B -->|Yes| C["Check path feasibility"]
    C --> D{"Feasible?"}
    D -->|Yes| U["Confirmed counterexample if validated"]
    D -->|UNSAT| R["Refine abstraction"]
    R --> A
    D -->|UNKNOWN| N["Inconclusive / timeout"]
~~~

Với `x==y`, refinement có thể thêm predicate `x!=y` hoặc giữ điều kiện `flag` để ngăn các tổ hợp giả.

CEGAR **không bảo đảm giải mọi chương trình** trong thời gian hữu hạn. Nếu quá phức tạp, kết quả đúng có thể là `UNKNOWN`.

## 16. Hợp nhất trong vòng lặp và widening

Các trạng thái còn được join ở **đầu vòng lặp**, nơi có cạnh từ entry và cạnh quay lại (*back edge*):

~~~java
int i = 0;
while (i < 100) {
    i++;
}
if (i > 100) {
    reportError();
}
~~~

Trong chương trình này, `i` bằng `100` tại lối thoát. Nhưng một interval analyzer dùng widening thô có thể giữ `[0,+∞]` ở đầu vòng và `[100,+∞]` sau nhánh thoát; nó chưa loại được `i>100`.

**Narrowing**, widening thresholds hoặc guard refinement có thể phục hồi cận trên trong trường hợp phù hợp.

Tuy nhiên, **narrowing không tự tạo quan hệ mà miền không thể biểu diễn**. Nếu vấn đề là mất `x+y=1` giữa nhiều biến, lặp thêm narrowing trên một miền non-relational có thể vẫn không chứng minh được `x!=y`.

## 17. Không phải hai điều kiện trông trái nhau đều mâu thuẫn

Triage yêu cầu kiểm tra liệu hai lần quan sát có dùng **cùng trạng thái** không.

### 17.1. Biến local không đổi

~~~java
boolean active = inputActive;
if (active) {
    actionA();
}
if (!active) {
    actionB();
}
~~~

Hai nhánh không thể cùng chạy trong một lần gọi nếu `active` không bị gán lại.

### 17.2. Field shared có thể đổi

~~~java
class Gate {
    volatile boolean enabled;

    void run() {
        if (enabled) {
            actionA();
        }
        if (!enabled) {
            actionB();
        }
    }
}
~~~

Hai lần đọc `enabled` có thể quan sát giá trị khác nhau khi thread khác ghi ở giữa. `volatile` hỗ trợ visibility/ordering, nhưng **không đóng băng giá trị thành một snapshot**. Vì vậy, việc cho rằng hai nhánh tuyệt đối không thể cùng chạy là không đúng trong mô hình concurrency phù hợp.

### 17.3. Lời gọi method có thể đổi kết quả

~~~java
if (service.isReady()) {
    actionA();
}
if (!service.isReady()) {
    actionB();
}
~~~

Nếu `isReady()` đọc state mutable hoặc có side effects, hai lần gọi có thể trả khác nhau.

### 17.4. Local snapshot loại một kiểu bất định

~~~java
boolean ready = service.isReady();
if (ready) {
    actionA();
}
if (!ready) {
    actionB();
}
~~~

Hai nhánh dùng cùng `ready` local không đổi, nên chúng không cùng chạy trong một lần gọi. Tuy vậy, snapshot không tự đảm bảo mọi field khác của `service` nhất quán.

**Nguyên tắc:** chỉ loại một đường như “`flag∧¬flag` bất khả thi” khi đã chứng minh `flag` trong hai điều kiện thực sự đại diện cùng một giá trị.

## 18. Context sensitivity, call graph và heap alias

Không phải mọi đường giả đều bắt đầu từ `if/else`.

### 18.1. Hai call sites bị gộp

~~~java
String a = identity("fixed");
String b = identity(requestInput);
~~~

Nếu engine dùng một trạng thái return chung cho `identity`, taint từ `requestInput` có thể lan giả sang `a`. Một summary quan hệ `return.taint = input.taint` áp dụng riêng cho call site có thể chính xác hơn.

### 18.2. Alias giả

~~~java
Box a = new Box();
Box b = new Box();
a.value = requestInput;
String clean = b.value;
~~~

Nếu `a` và `b` được chứng minh là hai đối tượng khác nhau nhưng bộ phân tích heap gộp quá rộng, taint từ `a.value` có thể xuất hiện giả ở `b.value`. Đây là **mất precision của points-to/heap abstraction**, không phải chỉ do branch join.

### 18.3. Dynamic dispatch quá rộng

Một interface có thể có nhiều implementations. Nếu receiver thực của call site chỉ có thể thuộc implementation sạch nhưng call graph thêm implementation khác, analyzer có thể dựng trace taint/exception giả.

Cần kiểm tra **receiver points-to, classpath, object sensitivity, dependency injection, plugin/open-world assumptions**. Không được xóa một callee chỉ vì không thấy được gọi trực tiếp trong tệp hiện tại.

### 18.4. Unknown library summary

Một JAR không có body/contract có thể bị gắn return `MAYBE_NULL` hoặc heap effect unknown. Một cảnh báo có thể dư, nhưng **chưa đủ căn cứ gọi false positive** nếu không biết behavior đúng phiên bản của thư viện.

## 19. Tại sao sửa false positive có thể tạo false negative?

Các cách giảm finding không an toàn gồm:

- Bỏ nhánh CFG mà chưa chứng minh nó bất khả thi.
- Coi field mutable là hằng giữa hai lần đọc.
- Mặc định unknown library call không có side effect.
- Chỉ giữ một implementation “phổ biến” trong call graph.
- Coi một phép `trim()` là sanitizer SQL/HTML phổ quát.
- Áp summary non-null cho thư viện có thể trả `null`.
- Dùng strong update trên abstract heap có nhiều runtime objects.
- Tắt rule hoặc suppress nguyên module chỉ vì có một false positive.

Những cách đó làm **mất trạng thái runtime thực** khỏi mô hình, có thể khiến tool bỏ sót lỗi thật.

Một cải thiện đáng tin nên:

1. Giữ nguyên tắc over-approximation cần thiết.
2. Bổ sung **predicate hoặc invariant đã chứng minh**.
3. Tinh chỉnh heap/call context hay library summary bằng chứng cứ.
4. Kiểm tra lại test cases có lỗi thật (**positive tests**) và an toàn (**negative tests**).
5. Báo UNKNOWN khi thiếu chứng cứ, không tự kết luận SAFE.

## 20. Quy trình triage cảnh báo nghi do merge/path infeasibility

Ví dụ một finding:

~~~text
Rule: POSSIBLE_NULL_DEREFERENCE
Location: Example.safeLength at text.length()
State at location: MAYBE_NULL
Trace:
    if(flag) text=null
    else text="ready"
    join
    if(!flag) text.length()
Path conditions: not checked
~~~

Các bước review:

1. **Xác định tính chất:** có thể dereference `null` tại đúng expression đang báo không?
2. **Tìm điểm join:** những nhánh nào tạo ra `NULL` và `NON_NULL`?
3. **Ghi quan hệ theo nhánh:** `flag=true⇒text=null` và `flag=false⇒text="ready"`.
4. **Kiểm tra guard trước sink:** sink chạy chỉ khi `flag=false`.
5. **Kiểm tra biến có thay đổi không:** local reassignment, field, alias, callee side effects, concurrency.
6. **Kiểm tra trace feasibility:** nhánh có `text=null` và sink đòi `flag=true∧flag=false`, không thể thỏa.
7. **Xem còn trace khác không:** chứng minh **một** trace không khả thi chưa chứng minh mọi đường tới sink không khả thi.
8. **Kiểm tra assumptions:** Java semantics, exact JDK, classpath, method implementation và control-flow exceptions.
9. **Đánh dấu kết luận đúng mức:** false positive có chứng cứ, potential, confirmed hoặc unknown.
10. **Đề xuất cải thiện:** path-aware analysis, predicate refinement, relational domain hoặc suppression hẹp có lý do.
11. **Ghi regression:** giữ một test không lỗi ở code hiện tại và một test với sửa đổi làm lỗi thật.
12. **Sau refactor:** kiểm tra lại, vì thêm một phép gán `flag` có thể làm lập luận cũ vô hiệu.

### 20.1. Bảng mức độ chứng cứ

| Quan sát | Có thể kết luận |
|---|---|
| Abstract state giao tập Bad | Có khả năng theo mô hình; chưa chắc lỗi thật |
| Một trace UNSAT | Trace đó không khả thi trong encoding phù hợp |
| Mọi trace đến Bad đã được chứng minh UNSAT | Có thể kết luận property safe nếu cách kiểm tra sound/đủ phạm vi |
| Solver SAT với concrete witness hợp lệ | Lỗi được xác nhận trong phạm vi |
| Một số test không tái hiện | Chưa đủ kết luận |
| Timeout/missing library | UNKNOWN hoặc kết quả có giới hạn |
| CI có 0 findings | Không có finding theo ruleset/scope; không phải proof |

## 21. Đánh đổi độ chính xác và hiệu năng

| Kỹ thuật | Giúp giảm loại cảnh báo nào? | Giới hạn |
|---|---|---|
| **Guard refinement** | Nullness/interval sau `if` | Không giữ quan hệ xuyên nhiều join nếu miền thô |
| **Path sensitivity** | Trace điều kiện mâu thuẫn | Path explosion |
| **Trace partitioning** | Giữ riêng các đường quan trọng | Tăng số partitions |
| **Relational domains** | Mất quan hệ `x+y=1` | Tăng chi phí tính toán |
| **SMT feasibility check** | Đường có constraints UNSAT | Solver cost và timeout |
| **CEGAR** | Loại đường giả theo yêu cầu | Nhiều vòng, có thể UNKNOWN |
| **Context-sensitive summary** | Trộn call sites/receivers | Nhiều contexts |
| **Precise points-to** | Alias giả, callee giả | Heap/call-graph cost |
| **Narrowing/thresholds** | Widening thô ở vòng lặp | Không tự khôi phục quan hệ ngoài miền |
| **Library/API model** | Giả định sai về return/sanitizer | Phải chính xác với version |

IDE thường cần phản hồi nhanh, build có thể làm phân tích rộng hơn, CI có thể chọn check sâu cho những finding nguy hiểm. Không nên bật mọi chế độ nhạy tối đa một cách mù quáng; cần đo **giảm false positives, giữ coverage và chi phí**.

## 22. Tích hợp Java static analysis vào IDE, build, CI

Quy trình thực hành:

1. Xác định rule: null dereference, taint SQL, bounds, resource ownership hoặc API misuse.
2. Chuẩn bị **đúng JDK, source level, dependencies, bytecode, classpath và library summaries**.
3. Tạo các mẫu có nhãn: branch merge sinh đường giả, path khả thi có lỗi thật, alias giả, call-site mixup.
4. Kiểm tra analyzer có **path sensitivity, trace feasibility, SSA, symbolic reasoning** đến mức nào; không mặc định mọi rule đều có.
5. Trong IDE, phân biệt phản hồi **partial/incremental** với kết quả đã phân tích đủ.
6. Trong build, tái lập tool/ruleset/version và lưu trace/cấu hình.
7. Trong CI, ghi **finding mới/cũ, baseline, suppression, excluded modules, timeout/UNKNOWN** riêng biệt.
8. Khi review, yêu cầu giải thích **nhánh nào nhập vào join, điều kiện nào mâu thuẫn, giá trị nào còn thay đổi**.
9. Sau khi giảm false positives, chạy lại positive/negative regression tests để phát hiện false negatives mới.
10. Không công bố chương trình “an toàn tuyệt đối” chỉ dựa vào 0 warnings hoặc một đường được chứng minh bất khả thi.

Các công cụ Java như Checkstyle, PMD, Error Prone, SpotBugs và security analyzers khác có **mức phân tích và tập rules khác nhau**. Không nên tự cho rằng chúng đều có SMT-based path verification; cần xem khả năng của **phiên bản và rule thực dùng**.

### 22.1. Mẫu ghi kết quả triage

~~~text
Finding:
  Rule: POSSIBLE_NULL_DEREFERENCE
  Location: safeLength -> text.length()
  Review status: FALSE_POSITIVE_WITH_EVIDENCE

Branch constraints:
  flag=true  => text=null
  flag=false => text="ready"
  sink guard => flag=false
  null branch + sink => flag AND !flag => UNSAT

Assumptions:
  flag and text are local, not reassigned between checks
  CFG and Java boolean semantics modeled correctly

Action:
  Add path-sensitive regression test
  Document precise reason before narrow suppression
~~~

Đây là **mẫu minh họa**, không phải kết quả của một tool thật. Một ticket sản xuất cần ghi file/commit, rule ID và bằng chứng đúng bản mã đang xét.

## 23. Bài tập tự kiểm tra

### Bài 1 — Khoảng sau join

~~~java
int x = flag ? 3 : 9;
if (x == 6) reportError();
~~~

Tập runtime `x` là gì? Interval join cho khoảng nào? Vì sao có thể báo dư?

### Bài 2 — Mất quan hệ

~~~java
int a, b;
if (flag) { a=2; b=3; }
else      { a=3; b=2; }
if (a == b) reportError();
~~~

Tính tập giá trị từng biến, các cặp thực và cặp giả do tích Descartes.

### Bài 3 — Guard null

~~~java
String s = ready ? "ok" : null;
if (ready) System.out.println(s.length());
~~~

Giải thích vì sao an toàn; analyzer có thể mất thông tin gì?

### Bài 4 — Reassignment

~~~java
String s = ready ? "ok" : null;
ready = !ready;
if (ready) System.out.println(s.length());
~~~

Có lỗi thực không? Cho input.

### Bài 5 — Taint

~~~java
String sql = safeMode ? "SELECT 1" : "SELECT " + request;
if (safeMode) rawSqlExecute(sql);
~~~

Nếu `safeMode` là cùng local không đổi, có đường request→sink không?

### Bài 6 — SSA phi

Hai phi-nodes `x3=phi(x1,x2)` và `y3=phi(y1,y2)` cùng chọn theo predecessor. Chỉ dùng SSA có đủ chứng minh quan hệ `x3!=y3` không?

### Bài 7 — Relational invariant

Biết `x+y=1`, với `x,y∈{0,1}`. Chứng minh `x!=y` và giải thích tại sao interval đơn biến có thể không chứng minh được.

### Bài 8 — SMT

Một trace yêu cầu `count>20` và `count<10`. Feasibility SAT hay UNSAT? Có chứng minh toàn phương thức an toàn không?

### Bài 9 — Field đồng thời

~~~java
volatile boolean flag;
if (flag) actionA();
if (!flag) actionB();
~~~

Có được coi hai nhánh cùng chạy là bất khả thi trong mọi execution không?

### Bài 10 — Return trộn ở call site

~~~java
String a = identity("fixed");
String b = identity(requestInput);
~~~

Vì sao một summary return chung có thể đánh dấu `a` tainted giả? Summary nào thích hợp hơn?

### Bài 11 — Một trace UNSAT

Một warning có hai trace tới cùng sink. Trace đầu UNSAT, trace thứ hai chưa được kiểm tra. Đã đủ chứng minh false positive chưa?

### Bài 12 — Vòng lặp

~~~java
int i=0;
while (i < 100) i++;
if (i > 100) reportError();
~~~

Widening thô có thể sinh cảnh báo dư thế nào? Narrowing giúp trong trường hợp nào?

### Bài 13 — Bảo toàn soundness

Tối ưu path pruning giảm 80% cảnh báo. Cần kiểm tra gì để không vô tình tạo false negatives?

### Bài 14 — Cùng tên điều kiện

Một report chứa `if (service.isReady())` và về sau `if (!service.isReady())`. Có thể kết luận trace gồm cả hai nhánh là UNSAT không? Vì sao?

### Bài 15 — Unknown library

Tool báo `MAYBE_NULL` vì callee trong JAR không có summary. Có được tự kết luận lỗi do branch join không? Cần tìm bằng chứng nào?

## 24. Gợi ý đáp án

1. Thật `{3,9}`; interval `[3,9]` chứa `6` giả.
2. `V(a)=V(b)={2,3}`; cặp thật `(2,3),(3,2)`; giả `(2,2),(3,3)`.
3. Khi `ready=true` thì `s="ok"`; dereference chỉ xảy ra ở nhánh đó. Join có thể làm mất mối liên hệ giữa `ready` và `s`.
4. Có. `ready=false` lúc đầu làm `s=null`, sau đảo `ready=true` nên dereference ném `NullPointerException`.
5. Không, nếu `safeMode` không thay đổi: sink chạy với SQL hằng; branch có input không gọi sink.
6. Không. SSA cung cấp phi và nguồn gán, nhưng solver vẫn cần giữ lựa chọn cùng predecessor hoặc quan hệ tương đương.
7. Nếu `x=y` thì `2x=1` không có nghiệm nguyên. Interval `[0,1]` cho cả hai không giữ quan hệ này.
8. UNSAT; chỉ chứng minh trace đó bất khả thi, chưa phải mọi trace tới lỗi.
9. Không. Hai lần đọc volatile field có thể thấy hai giá trị khác nhau nếu thread khác ghi giữa chúng.
10. Taint từ `requestInput` có thể lan giả sang `a`. Summary quan hệ `return.taint = argument.taint` áp dụng riêng call site giúp giữ thông tin.
11. Chưa. Trace còn lại có thể khả thi; cần kiểm tra toàn bộ khả năng hoặc proof tổng quát.
12. Widening có thể giữ `i∈[100,+∞]` ở exit. Narrowing/threshold có thể phục hồi cận nếu sound, nhưng không tự giải được mọi quan hệ ngoài khả năng biểu diễn của miền.
13. Dùng regression tests gồm lỗi thật và safe cases; xác minh các điều kiện pruning và semantics, kiểm tra concrete witnesses hoặc proof obligations, trả UNKNOWN nếu thiếu mô hình.
14. Không tự kết luận: `isReady()` có thể trả khác nhau giữa hai lần gọi do mutable state/side effects.
15. Không. Cảnh báo có thể do return unknown; cần body/bytecode, contract hoặc summary đúng phiên bản và xem caller guard.

## 25. Tổng kết

- **Join** là thao tác cần thiết trong nhiều phân tích luồng dữ liệu, nhưng có thể thêm giá trị hoặc **tổ hợp giá trị không thật**.
- **Mất tương quan** có thể xảy ra dù mỗi biến riêng lẻ được xấp xỉ chính xác.
- **Đường không khả thi** yêu cầu các branch/call/heap constraints mâu thuẫn trong cùng một execution.
- **Potential warning** từ over-approximation chưa phải bug thật; phải chứng minh đường vi phạm khả thi hoặc có bằng chứng loại mọi đường trước khi kết luận.
- **SSA** không tự thay thế path sensitivity; relational domains, SMT và CEGAR có thể giảm cảnh báo dư.
- **Widening, call context, heap alias và library summary** cũng ảnh hưởng độ chính xác nhưng là các nguyên nhân cần triage riêng.
- **Không giảm false positive bằng cách loại khả năng runtime không có chứng cứ**, vì có thể biến thành false negative.
- Trong **IDE/build/CI**, ghi rõ phạm vi, assumptions, trạng thái hoàn tất và bằng chứng trước khi suppress một finding.

**Câu hỏi then chốt:** “Những giá trị và điều kiện mà công cụ đã hợp nhất có thật sự cùng xuất hiện được trong một lần thực thi, hay phép join đã làm mất tương quan khiến trace cảnh báo trở thành đường đi không khả thi?”
