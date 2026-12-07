# Memoization để tái sử dụng kết quả và điều kiện áp dụng

Trong một thuật toán đệ quy, cùng một **bài toán con** có thể được giải đi giải lại. Nếu kết quả của bài toán con luôn giống nhau khi đầu vào giống nhau, ta có thể **lưu kết quả đã tính** và **tái sử dụng** ở lần gọi sau. Kỹ thuật này gọi là **memoization** (*ghi nhớ kết quả tính toán*).

Ví dụ quen thuộc là dãy Fibonacci:

\[
F(0)=0,\qquad F(1)=1,\qquad F(n)=F(n-1)+F(n-2),\quad n\ge2.
\]

Định nghĩa đệ quy ngắn gọn:

~~~java
static long fibonacciSlow(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be nonnegative");
    }
    if (n < 2) {
        return n;
    }
    return Math.addExact(
        fibonacciSlow(n - 1),
        fibonacciSlow(n - 2)
    );
}
~~~

Tính `F(5)` cần `F(4)` và `F(3)`. Nhưng khi tính `F(4)`, thuật toán đã tính `F(3)` một lần nữa. Càng tăng `n`, số lượng phép tính lặp lại càng lớn. Một cache được đặt **đúng phạm vi**, có **khóa đầy đủ** và **giá trị ổn định** sẽ giúp tránh phần lớn công việc lặp lại này.

**Cảnh báo quan trọng:** cache không làm một hàm sai trở thành đúng. Việc tái sử dụng kết quả chỉ an toàn khi **cùng khóa cache thật sự đại diện cho cùng bài toán với cùng kết quả theo hợp đồng**. Với hàm đọc thời gian, database, quyền truy cập hoặc trạng thái mutable, quy tắc này không tự được thỏa mãn.

Bài thuộc chương **Đệ quy** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu của module là hiểu pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation và suy luận về side effect, Functor/Monad cùng các đánh đổi thiết kế. Memoization kết nối trực tiếp với những ý tưởng ấy: **đầu vào/đầu ra rõ ràng và không có tác dụng phụ quan sát được** giúp cache an toàn, nhưng implementation vẫn có thể dùng **mutation cục bộ có đóng gói** để lưu kết quả.

Các ví dụ dùng **Java 17** và thư viện chuẩn. Các đoạn riêng minh họa từng kỹ thuật; một chương trình tự chứa ở mục thực hành trình bày cách chạy và kiểm tra đầu ra.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

- Giải thích memoization theo mô hình **bài toán con → khóa → kết quả đã ghi nhớ**.
- Phân biệt **đệ quy**, **memoization**, **dynamic programming**, **lập bảng bottom-up** và **cache hạ tầng**.
- Nhận diện hai điều kiện hiệu quả: **bài toán con chồng lặp** và **kết quả của bài toán con tái sử dụng được**.
- Thiết kế cache key chứa đủ mọi input ảnh hưởng kết quả, với equality/hash ổn định.
- Chỉ ra lý do một hàm phụ thuộc thời gian, I/O hay mutable state không tự an toàn để memoize.
- Viết phiên bản Fibonacci không cache, memoized top-down và bottom-up, rồi so sánh độ phức tạp.
- Lựa chọn giữa mảng, map, record key và local cache theo miền bài toán.
- Hiểu khác biệt giữa **bộ đệm nội bộ cục bộ** và **cache chia sẻ lâu dài**.
- Bảo vệ output khỏi mutation/aliasing và mô tả chính sách null, lỗi, timeout, thiếu dữ liệu.
- Phân tích race condition, duplicate computation, reentrancy, cycle và giới hạn call stack.
- Thiết kế vòng đời cache: giới hạn bộ nhớ, eviction, TTL, version và invalidation.
- Giải một bài toán quy hoạch động hai chiều bằng memoization với test đúng đắn.
- Đo hiệu quả dựa trên hit rate, tốc độ, allocation và chi phí bộ nhớ thay vì dự đoán.
- Biết **khi nào không nên memoize**, ngay cả khi code đệ quy đẹp.

**Kết quả cần đạt:** triển khai một hàm Fibonacci có cache riêng theo mỗi lời gọi và một bộ đếm đường đi trên lưới có vật cản; giải thích tại sao các key đại diện đúng trạng thái, giới hạn miền số và cách kết thúc đệ quy.

## 2. Memoization là gì?

Giả sử một phép tính thuần:

\[
f: X\rightarrow Y.
\]

Một bộ nhớ đệm có thể được nhìn như ánh xạ:

\[
C:X\rightharpoonup Y.
\]

Ký hiệu mũi tên không toàn phần cho biết **không phải mọi input đều đã có trong cache**.

Khi cần `f(x)`:

1. Tạo khóa `k` biểu diễn đúng input `x`.
2. **Tra cache**: nếu đã có giá trị hợp lệ cho `k`, trả lại giá trị ấy.
3. Nếu chưa có, **tính `f(x)`** theo định nghĩa.
4. Ghi kết quả vào cache, rồi trả cho caller.

~~~text
                yêu cầu f(x)
                      |
                      v
               tạo khóa cache k
                      |
                      v
                cache có k?
                 /       \
               có       chưa có
               |            |
               v            v
           trả C[k]        tính f(x)
                            |
                            v
                        lưu C[k]
                            |
                            v
                         trả kết quả
~~~

**Cache là chi tiết thực thi**. Nó không nên thay đổi ý nghĩa của `f` đối với người gọi nếu hợp đồng yêu cầu hàm thuần.

### Từ quan trọng

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Cache hit** | Khóa đã có kết quả dùng được |
| **Cache miss** | Khóa chưa có kết quả dùng được |
| **Cache key** | Định danh đầy đủ của bài toán con |
| **Cache entry** | Cặp khóa/kết quả và có thể thêm metadata |
| **Memoized function** | Hàm dùng lại kết quả đã tính cho input tương đương |
| **Invalidation** | Đánh dấu một entry không còn được dùng |
| **Eviction** | Loại entry để giới hạn tài nguyên, không nhất thiết vì dữ liệu sai |

Trong thuật toán đệ quy, **nơi đặt cache** quan trọng: mỗi lời gọi đệ quy con cần **chia sẻ cùng bảng cache của phép tính cấp cao**. Nếu tạo `new HashMap<>()` ở mỗi mức đệ quy, những lời gọi cùng trạng thái sẽ không nhìn thấy kết quả của nhau.

## 3. Nhìn thấy công việc trùng lặp trong cây lời gọi

Tính `F(5)` theo đệ quy ngây thơ:

~~~text
F(5)
├── F(4)
│   ├── F(3)
│   │   ├── F(2)
│   │   │   ├── F(1)
│   │   │   └── F(0)
│   │   └── F(1)
│   └── F(2)
│       ├── F(1)
│       └── F(0)
└── F(3)
    ├── F(2)
    │   ├── F(1)
    │   └── F(0)
    └── F(1)
~~~

Trong cây này, `F(3)` được gọi hai lần, `F(2)` ba lần và `F(1)` nhiều lần. Nhưng số **bài toán con phân biệt** chỉ là sáu giá trị:

\[
\{F(0),F(1),F(2),F(3),F(4),F(5)\}.
\]

Đây là ví dụ rõ về **overlapping subproblems** — những bài toán con lặp lại.

### Bản chất của lợi ích

Nếu một trạng thái đã được tính:

~~~text
cache[3] = 2
~~~

thì lần gọi `F(3)` sau không cần tiếp tục tính `F(2)` và `F(1)`. Cache chuyển một **cây các lần gọi có nhánh bị lặp** thành một quá trình tính **mỗi trạng thái phân biệt nhiều nhất một lần**, nếu mỗi entry được quản lý đúng trong một lời gọi tuần tự.

**Không phải mọi hàm đệ quy đều có sự chồng lặp này.** Một hàm duyệt danh sách liên kết bình thường chỉ đi qua mỗi tail một lần; thêm map cache vào có thể tăng chi phí mà không tránh được phép tính nào.

## 4. Hai điều kiện cốt lõi: lặp trạng thái và giá trị ổn định

Memoization hiệu quả và đúng khi ta có:

**Điều kiện về lợi ích — overlapping subproblems.** Có nhiều đường trong phép tính dẫn tới **cùng một trạng thái**, nên việc ghi nhớ có cơ hội tránh công việc đáng kể.

**Điều kiện về tính đúng — referential transparency theo miền.** Với **cùng khóa đầy đủ** và cùng các phụ thuộc được coi là cố định, kết quả phải **tương đương** qua những lần gọi.

~~~text
                    Có cùng trạng thái lặp lại?
                           /        \
                         không       có
                           |          |
                        Ít lợi ích     v
                                  Kết quả ổn định?
                                     /        \
                                   không      có
                                     |         |
                              Không cache     v
                              mù quáng   Đánh giá chi phí
                                          và tài nguyên
~~~

Ngoài hai điều kiện trên, vẫn phải xét:

- Chi phí tính gốc so với chi phí tra và duy trì cache.
- Số trạng thái phân biệt và khả năng giới hạn bộ nhớ.
- Giá trị có mutable reference hoặc tài nguyên cần đóng không.
- Chính sách lỗi, invalidation và concurrency nếu cache sống lâu.
- Có giải pháp đơn giản hơn bằng vòng lặp hoặc công thức đóng không.

**Lặp trạng thái là điều kiện để có lợi rõ; tính ổn định là điều kiện để có thể tái sử dụng kết quả an toàn.** Chúng không thay thế cho đánh giá tài nguyên.

## 5. Fibonacci không memo: một đặc tả đệ quy nhưng nhiều phép tính

~~~java
static long fibNaive(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n < 2) {
        return n;
    }
    return Math.addExact(
        fibNaive(n - 1),
        fibNaive(n - 2)
    );
}
~~~

Đây là một bản dịch trực tiếp của hệ thức Fibonacci. Nó có điểm mạnh **rõ quan hệ toán học**, nhưng việc tính `fibNaive(35)` có rất nhiều lời gọi trùng lặp.

Gọi `T(n)` là số bước, gần đúng:

\[
T(n)=T(n-1)+T(n-2)+O(1).
\]

Số lời gọi tăng theo hàm mũ, thường mô tả:

\[
T(n)=\Theta(\varphi^n), \quad
\varphi=\frac{1+\sqrt5}{2}.
\]

Call stack có độ sâu khoảng `O(n)` trong nhánh dài nhất.

### Miền số `long`

Theo quy ước `F(0)=0,F(1)=1`:

- `F(92)` còn nằm trong `long` có dấu.
- `F(93)` vượt `Long.MAX_VALUE`.

Không nên coi `Math.addExact` là cách “mở rộng vô hạn” miền số; nó chỉ **phát hiện overflow**. Bản memo dưới đây giới hạn `n∈[0,92]` để có hợp đồng rõ. Với `n` lớn hơn cần `BigInteger` hoặc biểu diễn khác, và vẫn phải đánh giá call stack.

## 6. Memoization top-down bằng mảng cục bộ

Với Fibonacci, trạng thái chỉ là một số nguyên `n` trong miền nhỏ, liên tục và biết trước giới hạn. Một `long[]` thích hợp hơn việc tự tạo map cho từng khóa:

~~~java
import java.util.Arrays;

static long fibMemo(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException(
            "supported n: 0..92"
        );
    }

    long[] memo = new long[n + 1];
    Arrays.fill(memo, -1L);
    return fibMemoRec(n, memo);
}

private static long fibMemoRec(int n, long[] memo) {
    if (memo[n] != -1L) {
        return memo[n];
    }

    long result;
    if (n < 2) {
        result = n;
    } else {
        result = Math.addExact(
            fibMemoRec(n - 1, memo),
            fibMemoRec(n - 2, memo)
        );
    }

    memo[n] = result;
    return result;
}
~~~

Điểm cần hiểu:

- `memo` được tạo **một lần** ở hàm bao ngoài.
- Mọi lời gọi con trong quá trình tính cùng nhận **chính mảng ấy**.
- `-1L` là sentinel **chưa tính**, không trùng với kết quả Fibonacci hợp lệ (không âm).
- Mỗi trạng thái `n` được tính nhiều nhất một lần trong lần gọi tuần tự này rồi lưu kết quả.
- `fibMemo` không trả hoặc nhận tham chiếu mảng cache; caller chỉ thấy một số `long`.

### Có mutation, hàm vẫn có thể thuần từ góc nhìn caller

`memo[n] = result` là phép gán vào một mảng mutable, nhưng mảng được **đóng gói trong lời gọi**, không chia sẻ với người ngoài và không ảnh hưởng hành vi khác. Do vậy `fibMemo(n)` có thể vẫn được xem như một **hàm thuần** theo đầu vào/đầu ra trong miền hỗ trợ.

Ngược lại, nếu cache là một map static bị code khác sửa hoặc helper in log bên trong, phải đánh giá lại tính thuần quan sát được, ownership và concurrency.

## 7. Bản memo dùng Map khi miền khóa thưa

Nếu trạng thái là một bộ tọa độ, chuỗi hoặc key phức tạp, `HashMap` thường linh hoạt hơn array:

~~~java
import java.util.HashMap;
import java.util.Map;

static long fibWithMap(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("n out of range");
    }
    return fibWithMapRec(n, new HashMap<>());
}

private static long fibWithMapRec(
    int n,
    Map<Integer, Long> memo
) {
    Long cached = memo.get(n);
    if (cached != null) {
        return cached;
    }

    long result = n < 2
        ? n
        : Math.addExact(
            fibWithMapRec(n - 1, memo),
            fibWithMapRec(n - 2, memo)
        );

    memo.put(n, result);
    return result;
}
~~~

Đoạn này dùng `null` làm tín hiệu miss vì `memo` chỉ lưu kết quả `Long` không-null. Nếu **null là một kết quả hợp lệ**, quy tắc `memo.get(key)==null` **không đủ** để phân biệt miss và cached null; cần `containsKey` hoặc một wrapper kết quả có kiểu.

### Không bắt buộc dùng Map chỉ vì “functional”

Với Fibonacci `n≤92`, array có key liên tục, ít overhead hơn map chứa wrapper `Integer/Long`. Với state thưa hoặc record key có nhiều trường, map có thể đơn giản hơn rất nhiều.

**Chọn cấu trúc cache theo hình dạng của miền trạng thái**, không theo độ đẹp của generic abstraction.

## 8. Độ phức tạp: từ cây lời gọi sang số trạng thái

Với `fibMemo(n)`:

- Có `n+1` trạng thái có thể cần: `0,1,...,n`.
- Mỗi trạng thái sau khi tính được lưu, không cần mở rộng đệ quy lần thứ hai trong cùng lượt chạy.
- Mỗi trạng thái tốn `O(1)` thao tác cộng/truy cập khi giá trị là `long`.

Vì vậy:

\[
T(n)=O(n),\qquad M(n)=O(n).
\]

`M(n)` gồm mảng memo `O(n)` và call stack đệ quy có chiều sâu tối đa `O(n)`. Khi n được giới hạn ở 92, giới hạn đó nhỏ trong thực tế; nhưng bản chất thuật toán vẫn có chi phí tỉ lệ với n.

| Cách tính Fibonacci | Thời gian theo n | Bộ nhớ bổ sung | Lưu ý |
| --- | --- | --- | --- |
| Đệ quy ngây thơ | `Θ(φⁿ)` | `O(n)` stack | Tính lặp trạng thái |
| Đệ quy + memo | `O(n)` | `O(n)` cache + stack | Ít công việc lặp |
| Bottom-up table | `O(n)` | `O(n)` bảng | Không cần call stack đệ quy |
| Vòng lặp giữ 2 số | `O(n)` | `O(1)` | Phù hợp nếu chỉ cần `F(n)` |

Các độ phức tạp này giả sử phép toán `long` có chi phí cố định và bỏ qua overhead cấp phát ở mức mô hình; với số nguyên độ dài tùy ý, chi phí cộng BigInteger phụ thuộc số chữ số.

## 9. Bottom-up dynamic programming: cùng hệ thức, thứ tự tính khác

Memoization top-down **chỉ tính trạng thái được lời gọi cần tới**. Dynamic programming bottom-up chọn một **thứ tự tính trước các trạng thái phụ thuộc**:

~~~java
static long fibBottomUp(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("n out of range");
    }
    if (n < 2) {
        return n;
    }

    long[] dp = new long[n + 1];
    dp[0] = 0L;
    dp[1] = 1L;

    for (int i = 2; i <= n; i++) {
        dp[i] = Math.addExact(dp[i - 1], dp[i - 2]);
    }

    return dp[n];
}
~~~

Một bản chỉ giữ hai trạng thái liền trước:

~~~java
static long fibConstantSpace(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("n out of range");
    }
    if (n < 2) {
        return n;
    }

    long previous = 0L;
    long current = 1L;
    for (int i = 2; i <= n; i++) {
        long next = Math.addExact(previous, current);
        previous = current;
        current = next;
    }
    return current;
}
~~~

### Mối quan hệ

**Memoization** là kỹ thuật nhớ lại kết quả đã tính; **top-down dynamic programming** thường triển khai hệ thức đệ quy với memoization; **bottom-up dynamic programming** tính bảng theo thứ tự phụ thuộc mà không cần hàm đệ quy.

Không phải mọi bài toán có thể chuyển bottom-up dễ dàng. Nếu không gian trạng thái thưa, nhiều nhánh không cần thăm hoặc thứ tự phụ thuộc phức tạp, top-down có thể tự nhiên hơn.

### Không nhầm tên gọi với định luật

Người ta đôi khi gọi mọi giải pháp dùng bảng nhớ là “memoization” trong ngôn ngữ đời thường. Về thiết kế, hữu ích hơn là chỉ rõ **có cache trong truy vấn đệ quy hay đang xây một bảng theo thứ tự**, vì độ sâu stack, lượng trạng thái duyệt và khả năng kiểm soát bộ nhớ khác nhau.

## 10. Khi nào memoization thực sự giảm công việc?

So sánh ba trường hợp:

| Thuật toán | Có bài toán con chồng lặp? | Hiệu quả thường thấy khi memoize |
| --- | --- | --- |
| Fibonacci đệ quy ngây thơ | Có, rất nhiều `F(k)` lặp | Từ tăng trưởng hàm mũ xuống số trạng thái tuyến tính |
| Duyệt danh sách `Cons(head,tail)` một lần | Thông thường không | Ít hoặc không có hit; tăng chi phí tra/lưu |
| Duyệt DAG với nhánh chia sẻ | Có thể có nút con được đi từ nhiều cha | Tái sử dụng phép tính trên cùng nút nếu semantics cho phép |

Ví dụ đếm độ dài danh sách liên kết:

~~~java
static long length(IntList xs) {
    if (xs instanceof IntList.Empty) {
        return 0L;
    }
    IntList.Cons node = (IntList.Cons) xs;
    return Math.addExact(1L, length(node.tail()));
}
~~~

`IntList` ở đây là kiểu `Empty | Cons(head,tail)` của chương Đệ quy. Với một list hữu hạn không có chu trình, `tail` được đi qua một lần trong một phép tính `length`. Lưu cache cho từng tail không làm tránh được việc tính trùng nào **trong chính một lượt duyệt**.

### Giai thừa không có nhánh chồng lặp

~~~java
static long factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n == 0) {
        return 1L;
    }
    return Math.multiplyExact(n, factorial(n - 1));
}
~~~

Trong một lời gọi `factorial(n)`, mỗi `factorial(k)` xuất hiện một lần theo chuỗi `n → n-1 → ... → 0`. Một bảng memo cục bộ không giảm số lời gọi này. Nếu **nhiều request ngoài** hỏi cùng `factorial(k)` và phép tính đủ đắt, shared cache có thể hữu ích, nhưng lúc ấy cần đánh giá **vòng đời và tải giữa các request** chứ không chỉ cây đệ quy.

**Quy tắc:** trước khi thêm cache, hãy vẽ call graph hoặc đếm trạng thái trùng. “Có đệ quy” không đồng nghĩa “cần memoization”.

## 11. Tính thuần và tính ổn định của kết quả

Một phép tính an toàn để memoize thường có ý nghĩa:

\[
x_1=x_2\Longrightarrow f(x_1)=f(x_2)
\]

trong toàn bộ thời gian cache entry được xem là hợp lệ và dưới **mọi phụ thuộc được giữ cố định**.

Hãy so:

~~~java
static long square(int x) {
    return Math.multiplyExact((long) x, x);
}
~~~

với:

~~~java
static long secondsUntilDeadline(
    java.time.Instant deadline
) {
    return java.time.Duration.between(
        java.time.Instant.now(), deadline
    ).getSeconds();
}
~~~

`square(7)` luôn có kết quả `49` khi input như nhau. Nhưng `secondsUntilDeadline(deadline)` **thay đổi theo thời điểm gọi** dù `deadline` không đổi. Cache theo deadline mà không xét thời gian hoặc thời hạn hợp lệ sẽ trả số giây cũ.

### Những phụ thuộc ẩn thường gặp

- `System.currentTimeMillis()`, `Instant.now()` hoặc clock khác.
- `Random`/UUID sinh mới.
- Mức giá, thuế hoặc policy lấy từ một singleton có thể đổi.
- Dữ liệu tải từ database hoặc HTTP.
- Ngôn ngữ/locale/time zone mặc định của tiến trình.
- Trạng thái người dùng, tenant, permissions hoặc feature flags.
- File hoặc environment variables có thể thay đổi.

Hãy hỏi: **cùng input tường minh có đủ xác định output không?**

### Tác dụng phụ cũng là một phần của hành vi

~~~java
static int calculateAndAudit(int x) {
    auditRepository.append("CALCULATED", x);
    return x * x;
}
~~~

`auditRepository` là dependency minh họa. Nếu memoize kết quả và không gọi hàm lần thứ hai, bản ghi audit sẽ **không được tạo lần thứ hai**. Dù số trả về giống, **hành vi quan sát được không tương đương**.

Không nên gọi đây là memoization an toàn của toàn bộ lời gọi. Hãy tách:

~~~text
Audit ở imperative shell (cần hợp đồng số lần)
            |
            v
Pure calculation có thể memoize
            |
            v
Output được shell sử dụng
~~~

**Memoization của kết quả không tự tái diễn các side effect đã bị bỏ qua.**

## 12. Khóa phải đại diện đầy đủ cho trạng thái đầu vào

Giả sử tính giá:

\[
price(sku,quantity,policyVersion).
\]

Nếu cache chỉ theo `sku`:

~~~java
Map<String, Long> wrongCache = new HashMap<>();

long amount = wrongCache.computeIfAbsent(
    sku,
    ignored -> calculate(sku, quantity, policy)
);
~~~

thì hai dòng cùng SKU nhưng số lượng khác nhau có thể nhận cùng số tiền. `policy` hoặc `policyVersion` đổi cũng có thể khiến entry cũ sai.

Một key có cấu trúc:

~~~java
record PriceKey(
    String sku,
    int quantity,
    long unitPriceCents,
    int policyVersion
) {
    public PriceKey {
        java.util.Objects.requireNonNull(sku, "sku");
    }
}
~~~

Hợp đồng của key:

- Chứa đủ **những biến có thể làm output thay đổi**.
- Dùng value semantics đúng (đặc biệt với tiền, đơn vị, locale, version).
- Có equality/hashCode **ổn định trong thời gian lưu**.
- Không gộp các input khác nghĩa vào một key chỉ để giảm bộ nhớ.

### Hai nguồn kết quả bằng nhau không nhất thiết là cùng trạng thái

Nếu hai request tình cờ có cùng tiền cuối nhưng một request dùng chính sách ưu đãi khác, việc cache cả `PriceBreakdown` theo số tiền cuối là **không đủ**: breakdown/giải thích/currency có thể khác.

**Khóa phải xác định toàn bộ output mà caller có quyền quan sát**, không chỉ một trường nhìn có vẻ quan trọng.

## 13. Key có tên và bất biến: dùng `record` trong Java 17

Một bài toán đường đi trên lưới có trạng thái tọa độ `(row,column)`. Java:

~~~java
record Cell(int row, int column) {
    public Cell {
        if (row < 0 || column < 0) {
            throw new IllegalArgumentException(
                "negative coordinate"
            );
        }
    }
}

Map<Cell, Long> memo = new HashMap<>();
memo.put(new Cell(2, 3), 15L);

System.out.println(memo.get(new Cell(2, 3))); // 15
~~~

`record` sinh `equals`/`hashCode` theo component; hai `Cell(2,3)` bằng nhau về **giá trị** nên dùng cùng một entry.

### Khi state có nhiều tham số

Ví dụ đếm đường đi khi có giới hạn năng lượng:

~~~java
record PathState(int row, int column, int remainingEnergy) {}
~~~

Memo theo `Cell` **không đủ** nếu hai đường tới cùng tọa độ nhưng năng lượng còn lại khác nhau có số lối đi tiếp khác nhau. Khi đó state phải bao gồm `remainingEnergy`.

### Key normalize: quyết định dựa trên semantics

Hai chuỗi `" SKU-A "` và `"SKU-A"` chỉ nên được gom thành một key sau khi chính sách miền xác nhận chúng là **cùng SKU**. Việc tự `trim()`, uppercase hay bỏ dấu ở một utility cache có thể gộp hai định danh khác nhau.

**Một key đúng phụ thuộc cách mô hình hóa bài toán, không chỉ cách chọn kiểu hash.**

## 14. Mutable key: hash map có thể “mất” entry

Một sai lầm nghiêm trọng là dùng key có trường mutable ảnh hưởng `equals`/`hashCode`:

~~~java
final class MutableKey {
    int row;
    int column;

    MutableKey(int row, int column) {
        this.row = row;
        this.column = column;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey key
            && row == key.row
            && column == key.column;
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(row, column);
    }
}

MutableKey key = new MutableKey(1, 2);
Map<MutableKey, Long> cache = new HashMap<>();
cache.put(key, 12L);
key.column = 99; // Phá bất biến của khóa khi còn trong map.
~~~

Sau mutation, lookup có thể thất bại hoặc hành vi map không còn đúng giả định về bucket. **Không sửa các phần tham gia hash/equality sau khi lưu key**.

### Record chưa đủ nếu component là array

~~~java
record ArrayKey(int[] coordinates) {}
~~~

Component `coordinates` vẫn là mảng mutable. Record mặc định không tự deep-copy; equality của array là **theo tham chiếu**, không theo nội dung phần tử. Để cache theo tọa độ, dùng `Cell(int row,int column)` hoặc kiểu bất biến có equality theo nội dung.

## 15. Giá trị trong cache cũng phải có hợp đồng ổn định

Không chỉ key: **cached result** phải an toàn để tái sử dụng.

Sai nếu trả thẳng một list mutable có thể bị caller sửa:

~~~java
Map<Integer, List<String>> memo = new HashMap<>();

List<String> first = memo.computeIfAbsent(
    5, key -> new ArrayList<>(List.of("A", "B"))
);
first.add("C"); // Caller làm thay đổi cached result.
~~~

Một lần tra sau có thể trả lại list đã bị sửa, không còn là giá trị mà phép tính gốc dự định.

### Phát hành snapshot bất biến

~~~java
Map<Integer, List<String>> memo = new HashMap<>();

List<String> first = memo.computeIfAbsent(
    5,
    key -> List.copyOf(List.of("A", "B"))
);
~~~

`List.copyOf` giúp bảo vệ **cấu trúc list**; nếu element là object mutable, cần xử lý sâu hơn. Với `String` bất biến, trường hợp trên an toàn.

### Bẫy unmodifiable view

~~~java
List<String> working = new ArrayList<>(List.of("A"));
List<String> view = java.util.Collections.unmodifiableList(working);
working.add("B");
~~~

`view` có thể thấy sự thay đổi của `working`. Để cache một **snapshot**, không nên nhầm view không cho sửa **qua chính nó** với một dữ liệu không thể đổi **qua mọi alias khác**.

## 16. Phạm vi cache: một lần gọi hay nhiều lần gọi?

Ba phạm vi chính:

| Phạm vi | Ví dụ | Điểm mạnh | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| **Theo lời gọi** | `new long[n+1]` trong `fibMemo` | Không chia sẻ, tự giải phóng, không stale giữa request | Không tái sử dụng giữa các request |
| **Theo instance/request session** | Field map riêng của một solver | Nhiều lần gọi cùng solver dùng chung | Lifetime và thread confinement phải rõ |
| **Chia sẻ toàn tiến trình** | Singleton cache hoặc ConcurrentHashMap | Có thể có hit giữa nhiều request | Memory, stale data, tenant isolation, concurrency, eviction |

**Mặc định tốt cho bài toán quy hoạch động thuần:** bắt đầu bằng **cache cục bộ theo một phép giải**. Nó giúp giữ kết quả đúng, tránh lệ thuộc trạng thái ngoài và dễ unit test.

Khi nhiều yêu cầu thật sự có chung trạng thái bất biến và phần tính rất đắt, shared cache có thể hợp lý. Khi ấy ta đã bổ sung **một component có state và vòng đời**, cần một hợp đồng cache đầy đủ hơn.

### Tạo lại cache ở mỗi mức là lỗi triển khai

~~~java
static long wrongFib(int n) {
    Map<Integer, Long> newMemo = new HashMap<>();
    // Truyền newMemo vào mỗi lời gọi con mới sẽ không reuse.
    return fibWithMapRec(n, newMemo);
}
~~~

Ví dụ trên **không sai nếu chỉ gọi wrapper đúng một lần rồi helper tái sử dụng map ấy**. Sai là khi chính helper đệ quy tạo **một map mới ở mỗi lời gọi**. Phải phân biệt điểm tạo cache trong wrapper với điểm gọi lại helper.

## 17. Cache miss, giá trị `null` và kết quả thiếu

Với Java `Map.get(key)`, kết quả `null` có thể mang hai nghĩa:

1. Không có entry.
2. Có entry với giá trị được lưu là `null` (nếu Map implementation cho phép).

Nếu `null` là kết quả hợp lệ thì:

~~~java
if (cache.containsKey(key)) {
    return cache.get(key);
}
Value result = calculate(key);
cache.put(key, result);
return result;
~~~

giúp phân biệt rõ trong code **một thread**, dù giá trị được lưu là null. `Value` và `calculate` là kiểu/hàm minh họa. Với cache chia sẻ đồng thời, **check-then-act** này không atomic; cần cơ chế phù hợp.

### Dùng kiểu kết quả có ngữ nghĩa

Nếu truy vấn có thể **không tìm thấy**:

~~~java
Map<String, Optional<UserView>> cache;
~~~

`Optional.empty()` có thể biểu diễn **không có user** theo một snapshot dữ liệu có hợp đồng. Nhưng cần phân biệt:

- **Not found:** thiếu kết quả theo nghiệp vụ.
- **Timeout:** nguồn dữ liệu đang không trả lời.
- **Unauthorized:** không được quyền xem.
- **Invalid input:** câu hỏi không hợp lệ.

Không nên biến mọi lỗi hạ tầng/thẩm quyền thành `Optional.empty()` chỉ để tiện cache; điều đó làm mất khả năng báo lỗi và retry đúng.

## 18. Cache lỗi, exception và thất bại thoáng qua

Một bộ nhớ đệm có thể chọn **không lưu** exception, hoặc lưu một kết quả lỗi có kiểu. Hai chiến lược này làm khác số lần tính lại:

~~~text
Lần 1: key K → lỗi TIMEOUT
Lần 2: key K → ?
  - Nếu không cache lỗi: thử lại.
  - Nếu cache lỗi: có thể trả lại TIMEOUT cũ.
~~~

Với hàm thuần `parseInt("abc")`, lỗi cú pháp **ổn định**; caching lỗi có thể hợp lý nếu nó rất tốn kém và xảy ra lặp nhiều. Nhưng một timeout DB thường **thoáng qua**: lưu lâu có thể ngăn recovery.

### Không tự cache exception như thành công

`HashMap.computeIfAbsent` không lưu mapping nếu hàm mapping ném exception. `ConcurrentHashMap.computeIfAbsent` cũng không cài mapping khi mapping function ném unchecked exception. Nếu muốn **negative caching** một lỗi/absence, cần lưu một **giá trị kết quả có kiểu** (và thường TTL riêng).

Ví dụ:

~~~java
sealed interface LookupResult
    permits LookupResult.Found,
            LookupResult.NotFound {

    record Found(String displayName) implements LookupResult {}
    record NotFound() implements LookupResult {}
}
~~~

Khi lookup có lỗi mạng, nên biểu diễn ở một kênh lỗi khác hoặc có chính sách retry riêng, không đặt nhầm vào `NotFound`.

### Kết quả của hàm có lỗi có thể phụ thuộc thời điểm

Không thể suy “một hàm ném exception xác định trên cùng input lúc này” nghĩa là nó vẫn ném lỗi sau khi database phục hồi. **Thời hạn hợp lệ của cache** phải theo semantics của dependency, không chỉ sự giống nhau của chuỗi input.

## 19. Concurrent cache: correctness khác duplicate work

Giả sử hai thread đồng thời muốn tính cùng key:

~~~text
Thread A: cache miss K
Thread B: cache miss K
Thread A: calculate(K)
Thread B: calculate(K)
Thread A: put(K)
Thread B: put(K)
~~~

Với phép tính thuần và output giống nhau, kết quả cuối có thể vẫn đúng, nhưng công việc đã **bị nhân đôi**. Với `HashMap` không đồng bộ, lại có thêm **data race và rủi ro hỏng cấu trúc/đọc không nhất quán**; không được dùng nó như shared concurrent cache.

Một lựa chọn với JDK:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class SquareCache {
    private final ConcurrentMap<Integer, Long> cache =
        new ConcurrentHashMap<>();

    long square(int x) {
        return cache.computeIfAbsent(
            x,
            k -> Math.multiplyExact((long) k, k)
        );
    }
}
~~~

Với `ConcurrentHashMap.computeIfAbsent`, thao tác được thực hiện atomically cho key theo hợp đồng của implementation; callback mapping được gọi khi key vắng mặt và cần **ngắn, không gây tác dụng phụ nguy hiểm, không sửa đệ quy cùng map**.

### Những điều concurrency primitive không tự giải quyết

- Cache có thể bị `clear`/remove/evict rồi phép tính được thực hiện lại sau này.
- Map không tự giới hạn kích thước hay làm TTL.
- Kết quả có thể stale nếu phụ thuộc bên ngoài thay đổi.
- Một function mapping rất tốn CPU/I/O có thể gây contention cho những cập nhật map khác.
- Việc tính đúng một lần **suốt vòng đời của hệ thống** không được bảo đảm chỉ bằng `computeIfAbsent`.
- Các implementation cache khác có thể có **cam kết duplicate-load khác nhau**.

**Không giấu payment, gửi email hay ghi audit bắt buộc trong loader của một cache** rồi dựa vào cache để bảo đảm exactly-once.

## 20. Reentrancy: hàm mapping không nên tự sửa đệ quy cùng map

Một cách viết Fibonacci dễ gây hiểu lầm:

~~~java
// Không dùng làm implementation đệ quy tổng quát.
static long fibBadComputeIfAbsent(
    int n,
    Map<Integer, Long> memo
) {
    return memo.computeIfAbsent(
        n,
        k -> k < 2
            ? (long) k
            : Math.addExact(
                fibBadComputeIfAbsent(k - 1, memo),
                fibBadComputeIfAbsent(k - 2, memo)
            )
    );
}
~~~

Vấn đề không phải công thức Fibonacci: **mapping function của một lần `computeIfAbsent` đang sửa chính map trong khi lần tính ngoài chưa hoàn tất**. Với `HashMap`, sự thay đổi cấu trúc map trong mapping callback có thể dẫn tới `ConcurrentModificationException`; với `ConcurrentHashMap`, các cập nhật đệ quy có thể bị phát hiện và gây `IllegalStateException` hoặc những hành vi chờ không mong muốn nếu quan hệ phụ thuộc phức tạp.

### Cách an toàn và rõ ràng cho local memo

~~~java
static long fibMemoMapRec(
    int n,
    Map<Integer, Long> memo
) {
    Long found = memo.get(n);
    if (found != null) {
        return found;
    }

    long value = n < 2
        ? n
        : Math.addExact(
            fibMemoMapRec(n - 1, memo),
            fibMemoMapRec(n - 2, memo)
        );

    memo.put(n, value);
    return value;
}
~~~

Hàm tính các lời gọi con **trước khi `put` trạng thái hiện tại**. Với memo cục bộ, thuật toán không có chu trình và đầu vào được giới hạn, đây là mô hình đơn giản.

**Đừng lấy mẫu local `HashMap` này và dùng nguyên vẹn với nhiều thread**. Với shared cache, phải thiết kế synchronization, duplicate work và dependency cycles riêng.

## 21. Memoization không tự xử lý chu trình

Memoization chỉ biết **một trạng thái đã hoàn tất và có kết quả**, không nhất thiết biết **một trạng thái đang được tính dở**.

Giả sử:

~~~text
solve(A) cần solve(B)
solve(B) cần solve(C)
solve(C) cần solve(A)
~~~

Khi bắt đầu `solve(A)`, chưa có kết quả cache cho A. Đi qua B, C rồi quay lại A, vẫn **chưa có kết quả hoàn tất** cho A. Nếu chỉ check “đã có giá trị trong cache chưa?”, thuật toán sẽ tiếp tục vòng vô hạn.

### Phân biệt ba trạng thái

~~~text
UNVISITED → COMPUTING → COMPLETED(value)
                   │
                   └─ gặp lại COMPUTING → CYCLE
~~~

Với các bài toán đòi đồ thị phụ thuộc **không có chu trình**, gặp lại một node `COMPUTING` là tín hiệu lỗi hoặc cần một chính sách cycle riêng. Có thể dùng một `Set<Key> active` cùng `Map<Key,Value> completed`:

~~~java
static long solve(
    Key key,
    Map<Key, Long> completed,
    Set<Key> active
) {
    Long cached = completed.get(key);
    if (cached != null) {
        return cached;
    }
    if (!active.add(key)) {
        throw new IllegalStateException("dependency cycle");
    }

    try {
        long result = computeUsingDependencies(
            key, completed, active
        );
        completed.put(key, result);
        return result;
    } finally {
        active.remove(key);
    }
}
~~~

`Key`, `computeUsingDependencies` và các imports là mô hình khái niệm của một solver phụ thuộc trên DAG, không phải đoạn có thể chạy một mình. `finally` bảo đảm dọn trạng thái `active` cả khi có exception.

**Không có một cách xử lý chu trình duy nhất cho mọi bài toán**. Một số thuật toán đồ thị có thể cần strongly connected components, fixpoint iteration, hoặc chính sách visited theo identity. Chỉ phát hiện cycle là chưa đủ nếu bài toán thực sự cho phép cycle và có một nghiệm điểm cố định.

## 22. Giới hạn call stack vẫn tồn tại

Memoization giảm số trạng thái bị tính lại, nhưng **không làm ngắn đường phụ thuộc dài nhất**.

Ví dụ:

~~~text
f(100000) → f(99999) → ... → f(1) → f(0)
~~~

Dù mỗi `f(k)` chỉ tính một lần, depth vẫn có thể là `100001`. Java 17 không bảo đảm tail-call optimization; lời gọi đệ quy trực tiếp có thể gây `StackOverflowError` trước khi hoàn tất.

### Các chiến lược

1. **Bottom-up DP** để tính theo thứ tự phụ thuộc, tránh stack đệ quy.
2. **Vòng lặp với accumulator** nếu chỉ cần vài kết quả trước.
3. **Ngăn xếp tường minh** với state machine khi bài toán có cây/đồ thị sâu.
4. **Giới hạn input depth** ở boundary nếu nghiệp vụ có thể áp dụng.
5. **Trampoline** hoặc kỹ thuật đánh giá trì hoãn, nếu phức tạp bổ sung thực sự đáng giá.

Một `HashMap` lớn hơn không giải quyết được tràn stack; tăng `-Xss` chỉ đổi giới hạn tài nguyên và không thay thế phân tích độ sâu dữ liệu.

## 23. Cây chia sẻ nhánh và DAG: cache theo node hay theo lần xuất hiện?

Xét một cấu trúc bất biến có chia sẻ cây con:

~~~text
             Root(1)
             /    \
          Shared(10)
           /    \
          ∅      ∅
~~~

Hai cạnh của root trỏ tới **cùng object `Shared`**. Nếu tính tổng **theo vị trí xuất hiện**, công thức:

\[
sum(Node(v,l,r))=v+sum(l)+sum(r)
\]

trả `1 + 10 + 10 = 21`.

Memoization theo **identity của node** có thể tính `sum(Shared)` một lần rồi dùng **giá trị 10 hai lần**, vẫn trả `21`. Nhưng một thuật toán dùng visited set để **bỏ qua lần xuất hiện thứ hai** sẽ trả `11`: đó là một **ngữ nghĩa khác**.

### Hai mục tiêu khác nhau

| Mục tiêu | Cách xử lý nhánh chia sẻ |
| --- | --- |
| Tổng theo mỗi vị trí trong cây triển khai | Memoize kết quả subtree, sử dụng kết quả ở mọi cạnh |
| Đếm số object node phân biệt | Dùng visited set theo identity/ID |
| Tính giá trị theo định danh miền | Dùng khóa value/ID có nghĩa, không tùy tiện identity |

Nếu input là DAG khổng lồ với nhiều nhánh dùng chung một subtree đắt, memoization có thể hữu ích. Nhưng **khóa bằng object identity hay equality theo nội dung** phải được chọn đúng semantics. Cùng nội dung không nhất thiết là cùng node nghiệp vụ, và cùng object có thể không ổn định nếu mutable.

### Độ phức tạp theo số trạng thái phân biệt

Với DAG hữu hạn không có chu trình, mỗi node được tính một lần thì chi phí có thể tỷ lệ với `O(V+E)` cộng chi phí xử lý từng node/edge. Nếu duyệt “theo vị trí xuất hiện” không memo trên DAG chia sẻ nhiều tầng, số lần đi qua subtree có thể tăng rất mạnh.

## 24. Giới hạn bộ nhớ và eviction: nhớ mọi thứ có thể làm chậm hệ thống

Một cache không có giới hạn:

~~~java
private static final Map<Key, Value> cache =
    new ConcurrentHashMap<>();
~~~

chỉ là phác thảo; nếu mọi request có khóa mới, map có thể **tăng mãi** và giữ tham chiếu tới key/value, tăng retained heap và áp lực GC. Hệ thống có thể chậm hoặc hết bộ nhớ dù mỗi phép tra nhanh.

### Các chính sách thường thấy

| Chính sách | Ý nghĩa | Đánh đổi |
| --- | --- | --- |
| Không cache | Tính mỗi lần | Không giữ bộ nhớ |
| Local cache theo lời gọi | Tự hết hạn theo lifetime của lời gọi | Không có hit giữa request |
| Size-bounded/LRU gần đúng | Đuổi entry khi vượt giới hạn | Có thể bỏ entry sắp được dùng lại |
| TTL | Entry không dùng sau một thời hạn | Có thể stale trước TTL hoặc miss ngay sau TTL |
| Weight-based eviction | Ước lượng chi phí bộ nhớ của value | Cần định nghĩa weight phù hợp |
| Weak/soft references | GC có thể thu hồi một phần dữ liệu | Hit rate khó đoán, không phải giải pháp correctness |

Một cache thực tế có thể kết hợp **weight/size/TTL**. Không nên tự viết LRU cho production chỉ dựa vào một ví dụ vài dòng mà bỏ qua concurrency, eviction listener, shutdown hoặc metrics.

### Lợi ích phụ thuộc hit rate

Nếu hệ thống xử lý các trạng thái mới gần như liên tục, cache có thể tạo **miss gần 100%** và tiêu tốn bộ nhớ mà không giảm CPU. Một cache đắt hơn phép tính thuần đơn giản như `x*x` còn có thể làm chậm hơn.

**Tài nguyên cache là một phần của quyết định thiết kế**, không phải hậu quả được xem là miễn phí.

## 25. TTL, version và cache invalidation

Với một hàm thực sự thuần trên input bất biến, kết quả có thể không cần TTL theo thời gian. Nhưng với dữ liệu đọc từ thế giới ngoài:

~~~java
static PriceView loadPrice(String sku) {
    return repository.getCurrentPrice(sku);
}
~~~

`repository` là dependency minh họa. Cùng `sku` vào thời điểm khác nhau có thể có giá khác. Muốn cache, phải định nghĩa **điều kiện giá trị vẫn hợp lệ**.

Ba hướng thường gặp:

1. **Key có version/snapshot ID:** `PriceKey(sku,catalogVersion)`. Dữ liệu cùng version phải được cam kết ổn định.
2. **Invalidation theo sự kiện cập nhật:** khi giá đổi, loại hoặc cập nhật entry liên quan.
3. **TTL có chấp nhận độ trễ:** chấp nhận stale trong khoảng tối đa nào đó theo nhu cầu sản phẩm.

### TTL không phải chứng minh dữ liệu đúng

Một bảng giá có thể đổi **ngay sau khi cache điền**. Nếu hợp đồng yêu cầu luôn thấy giá mới tức thời, TTL 30 giây không đáp ứng. Ngược lại, với catalog public ít đổi, chấp nhận tối đa vài giây stale có thể hợp lý.

### Cache invalidation là vấn đề kiến trúc

Sự kiện cập nhật có thể đến trễ, bị gửi lại hoặc mất; có nhiều instance giữ cache riêng. Nếu correctness phụ thuộc vào việc mọi instance thấy update đồng thời, có thể cần versioned reads, transaction hoặc consistency protocol — không thể giải quyết chỉ bằng `map.remove(key)` tại một process.

## 26. Không trộn tenant, người dùng và quyền truy cập trong shared cache

Giả sử hai người gọi có cùng `documentId` nhưng quyền xem khác nhau:

~~~java
Map<String, DocumentView> sharedByDocumentId;
~~~

Nếu loader phụ thuộc vào **user, tenant, organization, scope hoặc dữ liệu đã được redaction**, key chỉ có documentId có thể gây **rò rỉ dữ liệu giữa người dùng**.

Một key có thể phải có:

~~~java
record DocumentViewKey(
    String tenantId,
    String documentId,
    String authorizationScopeVersion
) {}
~~~

Nhưng việc đưa scope vào key **không thay thế kiểm tra quyền**. Authentication/authorization phải diễn ra đúng boundary; cache không nên cấp quyền truy cập chỉ vì entry đã tồn tại.

### Hai chiến lược an toàn hơn tùy hệ thống

- Cache **dữ liệu gốc không phân quyền** trong vùng server chỉ có code được tin cậy truy cập, rồi **ủy quyền và lọc** riêng cho từng request.
- Cache **view đã phân quyền** với key đủ thông tin về tenant, principal/scope và version, chính sách invalidation rõ.

Không chọn một chiến lược chỉ bằng cú pháp Java. Phải xét threat model, mục tiêu bảo mật, latency và trường hợp quyền bị thu hồi.

**Đây là một lý do quan trọng để không memoize bừa các lời gọi đọc dịch vụ có state bên ngoài.**

## 27. Negative caching: “không tìm thấy” cũng có thời hạn

Một API tìm dữ liệu có thể nhiều lần nhận kết quả `NotFound` cho cùng key. Nếu tiếp tục truy vấn nguồn mỗi lần, hệ thống bị tốn tài nguyên.

**Negative caching** lưu kết quả “vắng mặt”:

~~~text
lookup("X") → NotFound
cache["X"] = NotFound (trong 5 giây)
~~~

Nhưng sau khi một mục mới được thêm, entry cũ phải được loại hoặc hết hạn. Các vấn đề cần xác định:

- TTL của `NotFound` có thể **ngắn hơn** TTL của `Found`.
- `NotFound` khác `Forbidden`, `Timeout` hoặc `InvalidInput`.
- Ai được phép nhìn thấy kết quả cache này?
- Có event/phiên bản để invalidate ngay khi record được tạo?
- Cache miss có thể đồng thời với một thao tác tạo record đang chạy không?

**Giá trị vắng mặt không mặc nhiên bất biến theo thời gian**. Cache một `Optional.empty()` lâu dài có thể làm hệ thống “không nhìn thấy” dữ liệu mới.

## 28. Future và Promise: tránh tải trùng trong xử lý bất đồng bộ

Khi nhiều request cần cùng một phép tải bất đồng bộ, chỉ lưu **giá trị sau khi hoàn tất** có thể không ngăn được nhiều tải bắt đầu cùng lúc:

~~~text
Request A miss → start load(K)
Request B miss → start load(K)
Request C miss → start load(K)
~~~

Một kỹ thuật gọi là *single-flight* hoặc *in-flight deduplication* là chia sẻ **cùng một future đang chờ**:

~~~text
cache[K] = Future đang chạy
Request A, B, C cùng chờ Future ấy
~~~

### Minh họa cấu trúc

~~~java
ConcurrentMap<String, CompletableFuture<PriceView>> inFlight =
    new ConcurrentHashMap<>();

CompletableFuture<PriceView> future = inFlight.computeIfAbsent(
    key,
    ignored -> startAsyncLoad(key)
);
~~~

`PriceView`, `startAsyncLoad` và `key` là dữ liệu/dependency minh họa. Không được coi đây là thiết kế hoàn chỉnh:

- `startAsyncLoad` phải có hợp đồng không gây deadlock và không cập nhật đệ quy cùng cache.
- Một future failed/cancelled có được giữ hay bị loại để cho phép retry?
- Nếu một caller hủy future chung, các caller khác có bị ảnh hưởng không?
- Timeout của từng caller khác gì timeout của loader?
- Loader có được gọi lại sau invalidation và kết quả cũ có được ghi đè version mới không?
- Cần giới hạn số request/queue và tài nguyên I/O.

### Phân biệt cache giá trị với cache công việc

Memoization của **hàm thuần** thường lưu output. In-flight deduplication lưu **công việc bất đồng bộ đang chạy**; đây là một dạng coordination có nhiều semantics riêng về cancellation/retry, không nên đồng nhất máy móc với cache local Fibonacci.

## 29. Đo hiệu quả: số trạng thái, hit rate và tài nguyên

Đối với một solver đệ quy, số liệu có ích:

- **Số lần lời gọi helper** so với **số trạng thái thật sự tính mới**.
- **Cache hit/miss** trong một lượt chạy.
- Thời gian thực thi (sau warm-up và cùng input).
- Allocation rate, retained heap, GC activity.
- Độ sâu call stack lớn nhất.
- Chi phí tra map/hash và duy trì eviction/TTL khi có shared cache.

### Công thức hit rate

\[
\text{hit rate}=
\frac{\text{cache hits}}{\text{cache hits}+\text{cache misses}}.
\]

Hit rate cao **không tự bảo đảm hiệu năng cao** nếu hit rất đắt, value quá lớn, lock contention hoặc cache làm tăng GC.

### Phân tích chi phí sơ bộ

Nếu một phép tính mới mất `T_c`, hit mất `T_h`, với xác suất hit `p`, chi phí kỳ vọng rất đơn giản có thể xấp xỉ:

\[
E[T]\approx pT_h+(1-p)(T_c+T_{\text{store}}).
\]

Đây chỉ là **mô hình minh họa**. Nó chưa bao gồm GC, eviction, concurrency, network, tail latency và dependency vào kích thước key/value.

### Cách benchmark hợp lý

1. Dùng cùng input và cùng output expected cho bản có/không memo.
2. Tách **cold cache**, **warm cache** và tỷ lệ key mới khi đo.
3. Với Java, cân nhắc JMH để giảm sai lệch do JIT/warm-up/dead code elimination.
4. Đo load test của service thật khi có nhiều thread và I/O.
5. Không công bố con số chung kiểu “memoization nhanh hơn 100×” từ một `fibNaive(40)` duy nhất.

**Memoization là một tối ưu có điều kiện.** Tính đúng trước, kích thước trạng thái và chi phí sau, đo trên workload thực tế rồi mới lựa chọn.

## 30. Case study: đếm đường đi trên lưới có vật cản

Giả sử robot bắt đầu ở góc trái trên của một lưới và muốn tới góc phải dưới, mỗi bước chỉ được:

- Đi **sang phải** một ô.
- Đi **xuống dưới** một ô.
- Không được đi qua ô có vật cản `#`.

Một lưới:

~~~text
S . .
. # .
. . G
~~~

`S` là điểm bắt đầu `(0,0)`, `G` là đích `(2,2)`, còn dấu `.` là ô đi được. Vì không được đi lên hoặc sang trái, đồ thị phụ thuộc các trạng thái **không có chu trình**: tổng `row + column` luôn tăng sau mỗi bước.

Ta cần đếm số **đường đi khác nhau** từ một ô tới đích. Từ ô `(r,c)`, số đường:

\[
ways(r,c)=ways(r+1,c)+ways(r,c+1).
\]

Các base cases:

\[
ways(\text{ngoài lưới})=0,\quad
ways(\text{vật cản})=0,\quad
ways(\text{đích hợp lệ})=1.
\]

### Hai đường có thể dẫn tới cùng trạng thái

Nếu từ `(0,0)` đi phải rồi xuống hoặc xuống rồi phải, có thể cùng tới `(1,1)` trong lưới không có vật cản. Những phần đường đi **từ ô ấy tới đích** sẽ được tính lại nếu mỗi nhánh gọi đệ quy ngây thơ.

Trạng thái `(r,c)` có tính chất **optimal substructure/overlapping subproblems** theo nghĩa việc giải bài toán lớn dựa trên những bài toán con có cùng đáp án tại một ô. Trong bài toán đếm đường, không phải một lựa chọn tối ưu mà là **cộng số cách**.

### Kiểm tra bằng tay

Với lưới 3×3 không có vật cản, cần hai bước phải và hai bước xuống; có:

\[
\binom{4}{2}=6
\]

đường. Vật cản ở giữa `(1,1)` loại những đường đi qua ô đó; còn lại **2 đường** (đi dọc hàng trên rồi xuống, hoặc đi dọc cột trái rồi sang phải).

Đây là **oracle độc lập** cho bài thử, thay vì chỉ so phiên bản memo và bottom-up.

## 31. Mô hình lưới bất biến để memoization đúng

Một grid có thể được biểu diễn bằng `List<String>`, mỗi chuỗi là một hàng:

~~~java
import java.util.List;
import java.util.Objects;

record Grid(List<String> rows) {
    public Grid {
        rows = List.copyOf(rows);
        if (rows.isEmpty() || rows.get(0).isEmpty()) {
            throw new IllegalArgumentException("empty grid");
        }

        int width = rows.get(0).length();
        for (String row : rows) {
            Objects.requireNonNull(row, "row");
            if (row.length() != width) {
                throw new IllegalArgumentException(
                    "ragged grid"
                );
            }
            for (int i = 0; i < row.length(); i++) {
                char cell = row.charAt(i);
                if (cell != '.' && cell != '#') {
                    throw new IllegalArgumentException(
                        "unsupported cell"
                    );
                }
            }
        }
    }

    int height() {
        return rows.size();
    }

    int width() {
        return rows.get(0).length();
    }

    boolean blocked(int row, int column) {
        return rows.get(row).charAt(column) == '#';
    }
}
~~~

Ở đây lưới chỉ cho `'.'` và `'#'`. Ký hiệu `S`/`G` trong sơ đồ là **chú thích vị trí**, không phải ký tự lưu trong `Grid`. Bản mã thực tế sẽ dùng:

~~~java
Grid grid = new Grid(List.of(
    "...",
    ".#.",
    "..."
));
~~~

### Vì sao chọn immutable input?

`rows` được snapshot bằng `List.copyOf` và các phần tử `String` là bất biến. Vì vậy trong một phép tính:

\[
ways(r,c)
\]

luôn dựa trên **cùng bố cục vật cản**. Nếu dùng `boolean[][]` mutable và một thread khác bật/tắt vật cản giữa chừng, memo theo `(r,c)` có thể kết hợp những kết quả thuộc **hai lưới khác nhau**.

Nếu buộc dùng mutable grid, phải có snapshot, version hoặc owner rõ; không được chỉ giả định input ổn định khi cache dựa vào nó.

## 32. Đếm đường đi bằng memoization top-down

Với lưới bất biến trong một lần gọi, ta dùng `long[][]`: mỗi ô lưu kết quả số đường đi từ ô đó tới đích.

~~~java
import java.util.Arrays;

static long countPathsMemo(Grid grid) {
    Objects.requireNonNull(grid, "grid");

    long[][] memo = new long[grid.height()][grid.width()];
    for (long[] row : memo) {
        Arrays.fill(row, -1L);
    }

    return pathsFrom(grid, 0, 0, memo);
}

private static long pathsFrom(
    Grid grid,
    int row,
    int column,
    long[][] memo
) {
    if (row >= grid.height() || column >= grid.width()) {
        return 0L;
    }
    if (grid.blocked(row, column)) {
        return 0L;
    }
    if (row == grid.height() - 1 &&
        column == grid.width() - 1) {
        return 1L;
    }
    if (memo[row][column] != -1L) {
        return memo[row][column];
    }

    long result = Math.addExact(
        pathsFrom(grid, row + 1, column, memo),
        pathsFrom(grid, row, column + 1, memo)
    );

    memo[row][column] = result;
    return result;
}
~~~

### Giải thích

- **Key:** tọa độ `row,column`; vì cache cục bộ của một grid bất biến, không phải đưa chính grid vào key.
- **Base 1:** ra ngoài lưới thì không có đường.
- **Base 2:** ô bị chặn thì không có đường.
- **Base 3:** đã tới đích hợp lệ thì có đúng một “đường đi rỗng” từ đích tới chính nó.
- **Recursive case:** cộng số đường đi của ô dưới và ô bên phải.
- **Sentinel:** `-1` không thể là số đường hợp lệ vì số đường không âm.
- **Overflow:** `Math.addExact` từ chối kết quả vượt `long`.

Kết quả:

~~~java
Grid sample = new Grid(List.of("...", ".#.", "..."));
System.out.println(countPathsMemo(sample)); // 2
~~~

### Chứng minh kết thúc

Với những ô nằm trong lưới, có thể dùng:

\[
\mu(r,c)=(H-1-r)+(W-1-c).
\]

Mỗi lời gọi đi xuống hoặc sang phải làm `\mu` giảm một; khi vượt biên hoặc gặp đích, gặp base case. Vì chỉ đi theo hai hướng tăng tọa độ, không thể quay lại một trạng thái đang tính.

### Độ phức tạp

Tối đa có `H×W` trạng thái trong lưới; mỗi trạng thái có tối đa hai phụ thuộc và được tính không quá một lần:

\[
T=O(HW),\quad M=O(HW)+O(H+W)\text{ stack}.
\]

Độ sâu lời gọi theo một đường đi không vượt khoảng `H+W` trước khi gặp base case. Vẫn cần đánh giá stack khi kích thước lưới rất lớn.

## 33. Cùng bài toán bằng bottom-up

Ta có thể tính từ **đích lên gốc** thay vì dùng call stack:

~~~java
static long countPathsBottomUp(Grid grid) {
    Objects.requireNonNull(grid, "grid");

    int h = grid.height();
    int w = grid.width();
    long[][] dp = new long[h + 1][w + 1];

    for (int row = h - 1; row >= 0; row--) {
        for (int column = w - 1; column >= 0; column--) {
            if (grid.blocked(row, column)) {
                continue;
            }

            if (row == h - 1 && column == w - 1) {
                dp[row][column] = 1L;
            } else {
                dp[row][column] = Math.addExact(
                    dp[row + 1][column],
                    dp[row][column + 1]
                );
            }
        }
    }

    return dp[0][0];
}
~~~

`dp[h][*]` và `dp[*][w]` mặc định bằng 0, đại diện các vị trí ngoài biên dưới/phải. Với đích bị chặn, phép gán `1` bị bỏ qua nên số đường là 0.

| Tiêu chí | Top-down memo | Bottom-up |
| --- | --- | --- |
| Diễn đạt hệ thức | Trực tiếp qua lời gọi đệ quy | Qua thứ tự vòng lặp |
| Số trạng thái tính | Chỉ các trạng thái reachable từ start, trong thiết kế này | Duyệt các ô trong lưới |
| Stack đệ quy | Có, tối đa `O(H+W)` | Không cần call stack đệ quy |
| Bộ nhớ bảng | `O(HW)` | `O(HW)` |
| Dễ tối ưu dùng một hàng | Cần thiết kế lại | Thường thuận lợi hơn |
| Giải thích base cases | Gắn với điều kiện dừng | Gắn với khởi tạo/boundaries |

**Hai phiên bản phải đồng ý trên mọi grid hợp lệ** trong miền không overflow. Nhưng chỉ so hai bản với nhau chưa đủ: hãy có những expected tính tay, như lưới 3×3 có vật cản giữa trả 2 đường.

## 34. Case study thứ hai: khoảng cách chỉnh sửa hai chuỗi

Một bài toán khác có trạng thái **hai chỉ số** là *Levenshtein edit distance*. Cho hai chuỗi `a` và `b`, ta muốn tìm ít nhất bao nhiêu phép **thêm, xóa hoặc thay thế một ký tự** để chuyển `a` thành `b`.

Đặt:

\[
d(i,j)=\text{edit distance giữa hậu tố }a[i..],b[j..].
\]

Base cases:

\[
d(|a|,j)=|b|-j,\qquad d(i,|b|)=|a|-i.
\]

Với hai ký tự đầu tương ứng bằng nhau:

\[
d(i,j)=d(i+1,j+1).
\]

Nếu khác nhau:

\[
d(i,j)=1+\min\big(
d(i+1,j),\ d(i,j+1),\ d(i+1,j+1)
\big).
\]

Trạng thái `(i,j)` có thể được đến từ nhiều đường chọn thao tác nên memoization giúp tránh tính lặp. Với độ dài hai chuỗi `m,n`, có khoảng `(m+1)(n+1)` trạng thái phân biệt.

### Một implementation top-down minh họa

~~~java
static int editDistance(String a, String b) {
    Objects.requireNonNull(a, "a");
    Objects.requireNonNull(b, "b");

    int[][] memo = new int[a.length() + 1][b.length() + 1];
    for (int[] row : memo) {
        java.util.Arrays.fill(row, -1);
    }
    return distanceFrom(a, b, 0, 0, memo);
}

private static int distanceFrom(
    String a,
    String b,
    int i,
    int j,
    int[][] memo
) {
    if (i == a.length()) {
        return b.length() - j;
    }
    if (j == b.length()) {
        return a.length() - i;
    }
    if (memo[i][j] >= 0) {
        return memo[i][j];
    }

    int result;
    if (a.charAt(i) == b.charAt(j)) {
        result = distanceFrom(a, b, i + 1, j + 1, memo);
    } else {
        int delete = distanceFrom(a, b, i + 1, j, memo);
        int insert = distanceFrom(a, b, i, j + 1, memo);
        int replace = distanceFrom(a, b, i + 1, j + 1, memo);
        result = Math.addExact(
            1, Math.min(delete, Math.min(insert, replace))
        );
    }

    memo[i][j] = result;
    return result;
}
~~~

~~~java
System.out.println(editDistance("cat", "cut")); // 1
System.out.println(editDistance("", "abc"));    // 3
~~~

### Giới hạn của ví dụ

- `String.charAt` xử lý **UTF-16 code units**, không phải Unicode grapheme clusters. Với emoji hoặc ký tự kết hợp, “một ký tự người dùng nhìn thấy” có thể gồm nhiều đơn vị UTF-16.
- Với chuỗi rất dài, bảng `O(mn)` có thể tốn bộ nhớ và recursion depth `O(m+n)` có thể tràn stack.
- Đó là edit distance với ba phép cùng chi phí 1; bài toán so khớp gần đúng có trọng số hoặc quy tắc đặc biệt cần recurrence khác.

**Memoization phụ thuộc trạng thái và định nghĩa bài toán**, không phải một công thức cache duy nhất dùng được cho mọi chuỗi.

## 35. Thiết kế API: tách phép tính thuần và chính sách cache

Một API học thuật dễ đọc:

~~~java
long fibonacci(int n);
long countPaths(Grid grid);
int editDistance(String a, String b);
~~~

Người gọi **không cần** biết implementation dùng đệ quy, mảng memo, bảng bottom-up hay vòng lặp, miễn:

- Input/output cùng nghĩa.
- Quy tắc overflow và lỗi input nhất quán.
- Không có mutation quan sát được ngoài hợp đồng.
- Giới hạn bộ nhớ/độ sâu chấp nhận được.

Một cấu trúc helper thuận lợi:

~~~text
Public function: validate input
        |
        v
Create local cache + optional counters
        |
        v
Private recursive solver(state, cache)
        |
        v
Return immutable result / value
~~~

### Vì sao không truyền cache vào mọi API công khai?

Nếu caller có thể thay đổi map cache từ bên ngoài, họ có thể chèn một kết quả sai:

~~~java
Map<Integer, Long> external = new HashMap<>();
external.put(10, -999L);

// Nếu API trả thẳng external[10], kết quả fib(10) sai.
~~~

Giữ cache **private/local** giúp lập luận rằng tất cả giá trị trong đó đã được tính bởi **cùng một recurrence, cùng một dữ liệu và policy**.

### Cache dùng chung là một service riêng

Khi có nhu cầu chia sẻ cache qua nhiều request, hãy mô hình hóa nó như một component có state được quản lý, không lén thêm map static vào một hàm từng được hiểu là thuần:

~~~text
Imperative shell:
  - chọn version/tenant/snapshot
  - cache lookup, TTL, eviction, metrics
  - quyết định retry/timeout/auth

Functional core:
  - f(input, immutablePolicy)
  - tính một kết quả xác định
  - dễ test độc lập
~~~

Ngay cả khi phần lõi đệ quy có mutable array cục bộ để memoize, vẫn có thể giữ **API bên ngoài không biểu lộ tác dụng phụ**. Đây là ví dụ thực tế cho sự khác nhau giữa **mutation nội bộ** và **side effect quan sát được**.

## 36. Chương trình Java 17 tự chứa: Fibonacci và đường đi trên lưới

Lưu đoạn sau thành `MemoizationLab.java`. Không yêu cầu thư viện ngoài hoặc preview features. Mã có:

1. Fibonacci đệ quy ngây thơ, memoized top-down và bottom-up.
2. Thống kê trạng thái được tính mới và số lần cache hit theo lời gọi.
3. Lưới bất biến có validation và snapshot đầu vào.
4. Đếm đường đi bằng memo top-down và bottom-up.
5. Assertion trên kết quả tính tay và những tình huống lỗi.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public final class MemoizationLab {
    private MemoizationLab() {}

    record FibReport(
        long value,
        long computedStates,
        long cacheHits
    ) {}

    private static final class Counters {
        long computedStates;
        long cacheHits;
    }

    static long fibNaive(int n) {
        validateFibInput(n);
        return fibNaiveRec(n);
    }

    private static long fibNaiveRec(int n) {
        if (n < 2) {
            return n;
        }
        return Math.addExact(
            fibNaiveRec(n - 1),
            fibNaiveRec(n - 2)
        );
    }

    private static void validateFibInput(int n) {
        if (n < 0 || n > 92) {
            throw new IllegalArgumentException(
                "supported n: 0..92"
            );
        }
    }

    static FibReport fibMemo(int n) {
        validateFibInput(n);
        long[] memo = new long[n + 1];
        Arrays.fill(memo, -1L);
        Counters counters = new Counters();

        long value = fibMemoRec(n, memo, counters);
        return new FibReport(
            value, counters.computedStates, counters.cacheHits
        );
    }

    private static long fibMemoRec(
        int n,
        long[] memo,
        Counters counters
    ) {
        if (memo[n] != -1L) {
            counters.cacheHits++;
            return memo[n];
        }

        long result = n < 2
            ? n
            : Math.addExact(
                fibMemoRec(n - 1, memo, counters),
                fibMemoRec(n - 2, memo, counters)
            );

        memo[n] = result;
        counters.computedStates++;
        return result;
    }

    static long fibBottomUp(int n) {
        validateFibInput(n);
        if (n < 2) {
            return n;
        }
        long previous = 0L;
        long current = 1L;
        for (int i = 2; i <= n; i++) {
            long next = Math.addExact(previous, current);
            previous = current;
            current = next;
        }
        return current;
    }

    record Grid(List<String> rows) {
        Grid {
            rows = List.copyOf(rows);
            if (rows.isEmpty() || rows.get(0).isEmpty()) {
                throw new IllegalArgumentException("empty grid");
            }

            int width = rows.get(0).length();
            for (String row : rows) {
                Objects.requireNonNull(row, "row");
                if (row.length() != width) {
                    throw new IllegalArgumentException(
                        "grid must be rectangular"
                    );
                }
                for (int i = 0; i < width; i++) {
                    char cell = row.charAt(i);
                    if (cell != '.' && cell != '#') {
                        throw new IllegalArgumentException(
                            "unsupported grid cell"
                        );
                    }
                }
            }
        }

        int height() {
            return rows.size();
        }

        int width() {
            return rows.get(0).length();
        }

        boolean blocked(int row, int col) {
            return rows.get(row).charAt(col) == '#';
        }
    }

    static long countPathsMemo(Grid grid) {
        Objects.requireNonNull(grid, "grid");

        long[][] memo = new long[grid.height()][grid.width()];
        for (long[] row : memo) {
            Arrays.fill(row, -1L);
        }
        return pathsFrom(grid, 0, 0, memo);
    }

    private static long pathsFrom(
        Grid grid,
        int row,
        int col,
        long[][] memo
    ) {
        if (row >= grid.height() || col >= grid.width()) {
            return 0L;
        }
        if (grid.blocked(row, col)) {
            return 0L;
        }
        if (row == grid.height() - 1 &&
            col == grid.width() - 1) {
            return 1L;
        }
        if (memo[row][col] != -1L) {
            return memo[row][col];
        }

        long result = Math.addExact(
            pathsFrom(grid, row + 1, col, memo),
            pathsFrom(grid, row, col + 1, memo)
        );
        memo[row][col] = result;
        return result;
    }

    static long countPathsBottomUp(Grid grid) {
        Objects.requireNonNull(grid, "grid");

        int h = grid.height();
        int w = grid.width();
        long[][] dp = new long[h + 1][w + 1];

        for (int row = h - 1; row >= 0; row--) {
            for (int col = w - 1; col >= 0; col--) {
                if (grid.blocked(row, col)) {
                    continue;
                }
                if (row == h - 1 && col == w - 1) {
                    dp[row][col] = 1L;
                } else {
                    dp[row][col] = Math.addExact(
                        dp[row + 1][col],
                        dp[row][col + 1]
                    );
                }
            }
        }
        return dp[0][0];
    }

    private static void check(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        check(fibNaive(10) == 55L, "naive Fibonacci");
        check(fibBottomUp(10) == 55L, "bottom-up Fibonacci");

        FibReport memo = fibMemo(10);
        check(memo.value() == 55L, "memoized Fibonacci");
        check(memo.computedStates() == 11L, "unique states");
        check(memo.cacheHits() == 8L, "cache reuse");

        check(fibMemo(0).value() == 0L, "fib zero");
        check(fibMemo(1).value() == 1L, "fib one");
        check(
            fibMemo(92).value() == 7_540_113_804_746_346_429L,
            "fib 92"
        );

        boolean rejectedInvalidFib = false;
        try {
            fibMemo(93);
        } catch (IllegalArgumentException expected) {
            rejectedInvalidFib = true;
        }
        check(rejectedInvalidFib, "reject fib overflow domain");

        List<String> input = new ArrayList<>(
            List.of("...", ".#.", "...")
        );
        Grid sample = new Grid(input);
        input.set(1, "..."); // Không sửa snapshot sample.

        check(sample.rows().get(1).equals(".#."), "grid snapshot");
        check(countPathsMemo(sample) == 2L, "memoized grid");
        check(countPathsBottomUp(sample) == 2L, "bottom-up grid");

        Grid noPath = new Grid(List.of("#"));
        check(countPathsMemo(noPath) == 0L, "blocked origin");

        Grid singleCell = new Grid(List.of("."));
        check(countPathsMemo(singleCell) == 1L, "start is goal");
        check(
            countPathsBottomUp(singleCell) == 1L,
            "bottom-up single cell"
        );

        Grid open = new Grid(List.of("...", "...", "..."));
        check(countPathsMemo(open) == 6L, "3x3 open paths");
        check(
            countPathsBottomUp(open) == 6L,
            "3x3 bottom-up paths"
        );

        System.out.println("fibonacci10 = " + memo.value());
        System.out.println(
            "computedStates = " + memo.computedStates()
        );
        System.out.println("cacheHits = " + memo.cacheHits());
        System.out.println("gridPaths = " + countPathsMemo(sample));
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Biên dịch/chạy với **JDK 17**:

~~~bash
javac --release 17 MemoizationLab.java
java MemoizationLab
~~~

Kết quả dự kiến:

~~~text
fibonacci10 = 55
computedStates = 11
cacheHits = 8
gridPaths = 2
ALL CHECKS PASSED
~~~

### Tại sao số cache hit Fibonacci bằng 8?

Với `fibMemo(10)`, mỗi `F(k)` từ `0` đến `10` được tính mới một lần: có **11 trạng thái**. Tổng số lời gọi helper của mẫu duyệt nhánh trái trước rồi nhánh phải là `19`, nên có `19−11=8` cache hit.

Số hit này là **kết quả của cách cài đặt và thứ tự lời gọi cụ thể**, không phải một hằng số chung cho mọi implementation Fibonacci memoized. Nếu đánh dấu base cases khác đi hoặc thay đổi thứ tự tính, hit count có thể khác nhưng `F(10)=55` vẫn đúng.

### Tại sao cache tọa độ không cần chứa Grid?

Cache lưới chỉ có key `(row,col)` **vì cùng một lời gọi luôn gắn với đúng một Grid snapshot**. Nếu nâng cache đó lên singleton dùng cho nhiều grid khác nhau, phải đưa **identity/version của grid hoặc nội dung bố cục** vào key, hoặc tách cache theo từng snapshot.

Chương trình là ví dụ tự chứa để người học chạy; chưa thay thế benchmark, review concurrency hoặc kiểm thử production.

## 37. Kiểm thử memoization: không chỉ kiểm đúng con số cuối

Một bộ kiểm thử nên có **bốn lớp**.

### A. Đúng kết quả theo oracle độc lập

~~~text
F(0)  = 0
F(1)  = 1
F(5)  = 5
F(10) = 55

Grid "."                  → 1 đường
Grid "#"                  → 0 đường
Grid 3x3 mở              → 6 đường
Grid 3x3 giữa bị chặn    → 2 đường
~~~

Các expected này được tính từ định nghĩa hoặc phép đếm tay, **không chỉ copy output của implementation khác**.

### B. Đúng điều kiện cache hit

Với `fibMemo(10)` trong chương trình:

- Kết quả bằng 55.
- Có 11 trạng thái thực sự được tính mới.
- Có 8 hit theo thứ tự truy vấn cụ thể, chứng minh các subproblems đã được tái sử dụng.

**Số hit tuyệt đối** phụ thuộc implementation; test không nên khóa vào một con số nếu đã chủ động cho phép đổi thứ tự hoặc cách đánh dấu base cases.

### C. Đúng về bất biến và ownership

Tạo `Grid` từ một `ArrayList<String>` rồi sửa list nguồn. Kết quả của `countPathsMemo(grid)` phải phản ánh snapshot ban đầu.

Nếu cached value là collection, thử sửa qua caller và xác minh không thể làm thay đổi kết quả lần sau. Nếu có nested mutable value, test **tính bất biến sâu**.

### D. Đúng với lỗi và biên

- `fibMemo(-1)` và `fibMemo(93)` bị từ chối theo hợp đồng.
- Grid rỗng hoặc hàng dài ngắn khác nhau bị từ chối khi dựng.
- Ký tự không thuộc `'.'`/`'#'` bị từ chối.
- Với số đường vượt `long`, phải có lỗi overflow thay vì số âm/wrap.
- Một cache có TTL/invalidation cần test stale, version conflict và recovery.
- Với shared cache, test đồng thời cùng key và different keys; một lần pass không chứng minh hết mọi lịch xen kẽ.

### Property tests quan trọng

\[
fibMemo(n)=fibBottomUp(n),\quad 0\le n\le92.
\]

\[
countPathsMemo(g)=countPathsBottomUp(g)
\]

với grid hợp lệ và số đường không overflow.

Với lưới bất biến chỉ đi phải/xuống, **chặn thêm một ô không thể làm tăng số đường đi**:

\[
ways(g_{\text{thêm vật cản}})\le ways(g).
\]

Phải xác định cách tạo grid mới không sửa nguồn, chỉ áp dụng với ô hợp lệ và trong miền phép đếm không overflow.

**Không chỉ đo thời gian để tuyên bố memoization đúng**. Một cache sai khóa có thể chạy rất nhanh nhưng trả kết quả của bài toán khác.

## 38. Ma trận quyết định: có nên memoize không?

| Câu hỏi | Tín hiệu nên memoize | Tín hiệu nên tránh/chọn cách khác |
| --- | --- | --- |
| Bài toán con có lặp? | Nhiều nhánh tới cùng trạng thái | Duyệt một chiều, mỗi trạng thái chỉ gặp một lần |
| Kết quả ổn định? | Hàm thuần trên input bất biến | Đọc clock, random, DB hoặc mutable global |
| Khóa xác định được? | State nhỏ, đủ mọi dependency | Thiếu version, tenant, policy hoặc input ẩn |
| Chi phí tính toán lớn? | Cache hit tránh việc CPU đáng kể | Hàm quá rẻ so với hash/lookup |
| Không gian trạng thái | Hữu hạn/giới hạn hợp lý | Key tăng vô hạn, phần lớn không lặp |
| Lời gọi có thể lặp lại? | Nhiều request cùng state/version | Mỗi request có dữ liệu mới |
| Kết quả có thể chia sẻ? | Immutable value/snapshot an toàn | Mutable return object, stream dùng một lần |
| Có cycles? | DAG hoặc recurrence có thứ tự kết thúc | Cyclic dependency chưa định nghĩa nghiệm |
| Độ sâu nhỏ? | Top-down rõ ràng, stack chấp nhận | Chuỗi rất sâu, dùng bottom-up/worklist |
| Có lỗi thoáng qua? | Cache success; error policy riêng | Cache timeout lâu như kết quả đúng |
| Nhiều thread? | Cache có atomic coordination phù hợp | HashMap dùng chung không đồng bộ |
| Quyền truy cập? | Key và boundary đã kiểm auth/tenant | Khóa gộp dữ liệu người dùng khác nhau |
| Có cách đơn giản hơn? | Trạng thái thưa, đệ quy tự nhiên | Vòng lặp O(1) memory hoặc công thức đóng |

### Thứ tự quyết định nên đi theo

1. **Đặc tả phép tính**: input/output/lỗi và recurrence.
2. **Xác định trạng thái**: những gì ảnh hưởng kết quả bài toán con?
3. **Kiểm tra overlapping subproblems**: có đủ nhiều phép tính trùng?
4. **Chứng minh termination và tính ổn định** trên miền hợp lệ.
5. **Định nghĩa key và value bất biến** hoặc ownership rõ.
6. **Chọn cache local trước** nếu chỉ cần trong một lượt tính.
7. **So với bottom-up/vòng lặp** nếu depth hoặc bộ nhớ đáng quan tâm.
8. **Chỉ nâng lên shared cache** khi chứng minh được lợi ích xuyên request và có chính sách consistency.
9. **Kiểm thử và đo** trên workload đại diện.

Memoization có thể là một cải tiến thuật toán rất lớn khi áp dụng đúng, và là **một nguồn bug dữ liệu/stale/concurrency** khi áp dụng chỉ vì thấy có recursion.

## 39. Những ngộ nhận và lỗi triển khai thường gặp

| Ngộ nhận hoặc lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Mọi đệ quy đều nên memoize.” | Cache không có hit, tăng overhead | Tìm overlapping subproblems trước |
| “Memoization là viết thuật toán mới.” | Không phân biệt recurrence và cache | Giữ recurrence, thêm reuse |
| “Có cache thì không bao giờ tính lặp.” | Sai khi cache bị evict/clear hoặc nhiều threads | Nêu phạm vi và guarantee |
| “Đầu vào như nhau thì DB cũng trả như nhau.” | Dữ liệu ngoài thay đổi | Snapshot/version hoặc TTL hợp lệ |
| “Kết quả số như nhau nghĩa là toàn bộ output như nhau.” | Breakdown và metadata có thể khác | Key bao phủ output quan sát được |
| “Key chỉ cần một trường dễ lấy.” | Collide về nghĩa giữa trạng thái khác | Định nghĩa đầy đủ state |
| “HashMap có key mutable vẫn tra được.” | Hash/equality đổi làm lookup sai | Immutable record key |
| “Record chứa array là immutable key.” | Array mutable và equality theo identity | Bọc/đổi representation |
| “Không cần kiểm null vì cache đã có get.” | Nhầm miss và cached null | containsKey hoặc Result wrapper |
| “Optional.empty nghĩa là timeout.” | Che lỗi mạng thành not found | Phân loại error/absence |
| “Mọi exception đều nên cache mãi.” | Timeout cũ ngăn retry/recovery | Error-specific TTL/invalidation |
| “Tạo map mới ở mỗi helper vẫn memoize.” | Không có reuse giữa lời gọi con | Cấp phát một lần ở wrapper |
| “Dùng computeIfAbsent đệ quy trên cùng map luôn ổn.” | Reentrancy/cơ chế map có thể lỗi | Tính lời gọi con rồi put ngoài callback |
| “ConcurrentHashMap giải quyết mọi thứ.” | Không có eviction, invalidation, security | Cache component có lifecycle |
| “computeIfAbsent bảo đảm business exactly-once.” | Eviction/retry khiến loader chạy lại | Không đưa effect bắt buộc vào loader |
| “Memoization giải được đồ thị có chu trình.” | Trạng thái đang tính chưa hoàn tất | Detect cycle/fixpoint policy |
| “Cache sẽ làm call stack nhỏ.” | Depth phụ thuộc đường đệ quy dài nhất | Bottom-up/worklist |
| “Có visited set sẽ thay memo theo đúng ngữ nghĩa.” | Bỏ đóng góp của subtree chia sẻ | Distinguish occurrences vs identities |
| “Cached List.copyOf đã deep-copy mọi element.” | Mutable element vẫn thay đổi | Immutable elements/deep freeze |
| “Unmodifiable view luôn là immutable snapshot.” | Alias nguồn vẫn sửa được | Defensive copy |
| “Cache global không bao giờ đầy.” | Retained memory/GC tăng vô hạn | Bound, eviction, TTL |
| “TTL một phút đảm bảo dữ liệu mới nhất.” | Dữ liệu có thể stale ngay sau write | Contract về staleness/version |
| “NotFound không bao giờ đổi.” | Dữ liệu mới bị ẩn vì negative cache | TTL/invalidation |
| “Cache view theo documentId là đủ.” | Rò dữ liệu giữa tenant/user | Kiểm auth, key có scope/version |
| “Future chung hủy một lần không ảnh hưởng ai khác.” | Cancellation có thể ảnh hưởng mọi waiter | Thiết kế ownership/cancellation |
| “Hit rate 99% luôn nhanh.” | Hit có thể đắt, contention cao | Benchmark latency/throughput |
| “Thử một lần n=40 chứng minh cải tiến.” | Benchmark thiếu warm-up, state bias | So cold/warm, JMH/load |
| “Memoized recursion là đệ quy đuôi được tối ưu.” | Không liên quan TCO của JVM | Xét stack riêng |
| “Hai bản thuật toán cho cùng output là chắc đúng.” | Hai bản có thể cùng lỗi | Oracle độc lập/property tests |

**Kiểm tra cache theo hợp đồng dữ liệu và tài nguyên**: một optimization không nên thay đổi kết quả, bảo mật, số lần effect bắt buộc hoặc chính sách lỗi mà caller có quyền mong đợi.

## 40. Bài tập thực hành

Các bài tập dùng **Java 17**. Với mỗi bài, hãy trình bày **định nghĩa trạng thái, recurrence, base cases, key, điều kiện dừng, độ phức tạp, kiểm thử**. Nếu muốn đưa cache từ local lên shared, phải giải thích thêm lifetime, consistency, bảo mật và concurrency. Không cần tạo framework cache tổng quát cho một bài tập nhỏ.

### Bài 1 — Nhận diện overlapping subproblems

Vẽ cây lời gọi `F(5)` và khoanh tất cả lần xuất hiện của `F(3)`, `F(2)` và `F(1)`. Liệt kê số trạng thái **phân biệt**. Vì sao số lần gọi hàm nhiều hơn số trạng thái?

### Bài 2 — Viết Fibonacci đệ quy ngây thơ

Viết `fibNaive(n)` với `F(0)=0`, `F(1)=1` và `Math.addExact`. Test `0,1,5,10`. Đếm số lời gọi helper bằng counter chỉ dùng trong **test minh họa**, không giữ counter static dùng chung giữa mọi request. Giải thích recurrence thời gian.

### Bài 3 — Memoization bằng mảng

Viết `fibMemo(n)` cấp phát `long[n+1]` một lần, khởi tạo sentinel `-1L` rồi truyền mảng cho helper. Với `n=10`, kết quả bằng `55`. Vì sao sentinel phải khác mọi kết quả hợp lệ?

### Bài 4 — Đếm hit và miss

Thêm counter `computedStates` và `cacheHits` trong cùng một lời gọi Fibonacci memo. Với thứ tự duyệt nhánh `n-1` trước `n-2` và cache cả base cases như demo, kiểm tra `n=10` có 11 trạng thái mới và 8 hit. Nếu đổi cách cache base cases, số hit có cần giữ y nguyên không?

### Bài 5 — Memoization bằng HashMap

Viết lại Fibonacci với `Map<Integer,Long>`, không tạo map ở mỗi mức recursion. Nêu cách xử lý khi cache thực sự có thể chứa `null`, và vì sao `memo.get(n)==null` chỉ an toàn trong contract đã biết không lưu null.

### Bài 6 — So độ phức tạp

Phân tích `fibNaive`, `fibMemo`, `fibBottomUp` và vòng lặp giữ hai số gần nhất. Lập bảng thời gian, cache memory, call stack. Tại sao memoization không luôn là giải pháp tiết kiệm bộ nhớ nhất?

### Bài 7 — Chọn bài toán **không** cần cache

Xét `factorial(n)`, `length(linkedList)` và `sum(binaryTree)` với cây không chia sẻ nhánh. Trong một lần gọi, mỗi bài toán con có bị tính lại không? Viết giải thích tại sao map cache có thể chỉ tăng overhead.

### Bài 8 — Tách helper và cache cục bộ

Thiết kế public method `solve(input)` tạo một cache, rồi gọi private `solveRec(input,cache)`. Không trả map ra ngoài. Giải thích bằng ownership tại sao việc sửa cache cục bộ không nhất thiết làm mất purity của hàm bao ngoài.

### Bài 9 — Tạo key hai chiều

Viết `record Cell(int row,int column)` dùng làm key của `HashMap`. Lưu kết quả với `new Cell(2,3)`, lấy bằng một instance `new Cell(2,3)` khác; kiểm tra equality/hashCode theo value.

### Bài 10 — Thiếu key dimension

Một solver tính `ways(row,column,remainingEnergy)` nhưng cache chỉ theo `row,column`. Hãy dựng hai trạng thái cùng tọa độ nhưng năng lượng khác nhau dẫn tới số đường còn lại khác nhau. Sửa key và viết test bắt lỗi cũ.

### Bài 11 — Mutable key

Dùng một class key có field mutable trong `HashMap`, sửa field sau `put`. Quan sát rủi ro lookup; sau đó dùng record chứa primitive/immutable fields. Vì sao một record chứa array chưa đủ để tạo value key?

### Bài 12 — Giá trị cache bị caller sửa

Một function trả `List<String>` từ cache. Caller gọi `add` trên kết quả. Hãy làm rõ bug khi cache giữ mutable list và sửa bằng `List.copyOf` hoặc immutable value object. Tạo thêm `List<MutableItem>` để thấy copy ngoài không giải quyết mọi alias.

### Bài 13 — Phụ thuộc thời gian

Viết `secondsUntilDeadline(deadline)` đọc `Instant.now()`. Vì sao memo theo deadline suốt một giờ trả kết quả sai? Thiết kế hàm thuần nhận `(deadline, checkedAt)` rồi nêu nơi cache có thể áp dụng mà không gây stale.

### Bài 14 — Versioned pricing

Giá cuối phụ thuộc `sku,quantity,unitPrice,discountPolicyVersion`. Thiết kế `PriceKey` và thử hai policy version có ngưỡng giảm khác nhau. Đề xuất invalidation khi policy được nâng phiên bản.

### Bài 15 — Không cache side effect

Một hàm vừa tính tổng vừa gọi `auditRepository.append`. Nếu memo hóa toàn lời gọi, audit có bị bỏ ở lần thứ hai không? Refactor thành phép tính thuần có thể memoize và imperative shell có trách nhiệm ghi audit theo hợp đồng nghiệp vụ.

### Bài 16 — Reentrancy của computeIfAbsent

Giải thích vì sao không nên viết Fibonacci bằng `memo.computeIfAbsent(n,k -> recursiveCallsOnSameMemo(...))` với một `HashMap` đang bị sửa trong callback. Sửa thành `get → compute child calls → put` với map cục bộ, và nêu vì sao bản sửa này chưa an toàn để chia sẻ nhiều thread.

### Bài 17 — Phát hiện cycle

Cho dependencies `A→B→C→A`. Thiết kế ba trạng thái `UNVISITED/COMPUTING/COMPLETED` và một `activeSet`. Test phát hiện chu trình thay vì gọi đệ quy mãi. Khi nào một bài toán cho phép cycle và cần thuật toán fixpoint khác?

### Bài 18 — DAG và subtree sharing

Cho `root = Node(1, shared, shared)` với `shared = Node(10,Empty,Empty)`. So:

1. Đệ quy không cache theo vị trí xuất hiện.
2. Memo theo identity, nhưng dùng result ở cả hai nhánh.
3. Duyệt với visited set bỏ node đã thấy.

Kết quả tổng lần lượt là `21`, `21` và `11`. Giải thích vì sao trường hợp 3 có **ngữ nghĩa khác**.

### Bài 19 — Lưới có vật cản

Định nghĩa grid 3×3 với hàng `"..."`, `".#."`, `"..."`. Viết recurrence `ways(r,c)=ways(r+1,c)+ways(r,c+1)` cùng base cases. Vẽ hai đường hợp lệ và xác nhận số đường là `2`.

### Bài 20 — Memo hóa hai chiều

Triển khai `countPathsMemo(Grid)` với `long[][]` và sentinel `-1`. Vì sao key chỉ cần `row,column` nếu cache sống trong một lời gọi cho một grid immutable, nhưng không đủ nếu dùng chung cho hai grid khác nhau?

### Bài 21 — Bottom-up trên lưới

Triển khai `countPathsBottomUp` với bảng `dp[H+1][W+1]`, duyệt từ dưới lên và phải sang trái. Kiểm tra lưới một ô `"."` cho `1`; một ô `"#"` cho `0`; lưới 3×3 mở cho `6`. So với memo phiên bản tương ứng.

### Bài 22 — Property khi thêm vật cản

Sinh các grid nhỏ có `'.'`/`'#'`, tạo snapshot mới bằng cách chuyển một ô mở thành vật cản. Kiểm tra số đường đi **không tăng**. Các ca có quá nhiều đường khiến `long` overflow cần được loại khỏi generator hoặc kiểm theo chính sách lỗi rõ.

### Bài 23 — Edit distance

Viết `editDistance(a,b)` có state `(i,j)` và cache hai chiều. Test `("", "abc")→3`, `("cat","cut")→1`, `("kitten","sitting")→3`. Nêu giới hạn khi dùng `charAt` trên văn bản Unicode và khi chuỗi cực dài.

### Bài 24 — Negative caching

Một API trả `NotFound` cho SKU chưa có và được gọi lại rất nhiều lần. Thiết kế negative cache TTL ngắn và invalidation khi sản phẩm được thêm. Vì sao một timeout không được đặt vào cùng loại `NotFound`?

### Bài 25 — ConcurrentMap và duplicate work

Thiết kế cache bình phương số nguyên bằng `ConcurrentHashMap.computeIfAbsent`. Chạy nhiều thread cùng key và khác key, kiểm tra output. Nêu giới hạn: không bảo đảm gọi loader đúng một lần **vĩnh viễn**, không tự TTL, và không áp dụng cho effect thanh toán.

### Bài 26 — Future đang chờ

Một dịch vụ cần hợp nhất các tải giống nhau qua `CompletableFuture`. Thiết kế `Map<Key,CompletableFuture<Value>>` ở mức khái niệm rồi trả lời: ai sở hữu cancellation, lỗi có được cache không, khi nào remove future, có thể bị ABA/version race không?

### Bài 27 — Hit rate, bộ nhớ và thời gian

Xây một thử nghiệm có 90% key lặp và một thử nghiệm với gần như mọi key mới. So latency, số phép tính thực và retained heap của bản không cache/có cache. Dùng workload và benchmark có warm-up; không kết luận từ một lần `System.nanoTime()`.

### Bài 28 — Bản thiết kế memoization

Chọn một bài toán thật: thuật toán lịch trình, parse biểu thức, tính đường đi, gợi ý theo dữ liệu snapshot hoặc phân tích cú pháp. Viết một **decision record** ngắn:

1. Recurrence và base cases là gì?
2. Bài toán con nào xuất hiện lặp lại?
3. Key có chứa đủ mọi input, policy, tenant/version không?
4. Kết quả có ổn định và an toàn để chia sẻ không?
5. Cache local hay shared? Vì sao?
6. Có cycle hoặc chiều sâu có thể tràn stack không?
7. Chi phí thời gian, memory và eviction/TTL cần dự đoán hoặc đo ra sao?
8. Khi nào một entry bị invalidate?
9. Cách biểu diễn error, absence và cancellation là gì?
10. Test nào chứng minh correctness độc lập với hiệu năng?

**Một lời giải tốt không nhất thiết phải thêm cache.** Nếu bài toán chỉ cần duyệt một lần, kết quả thay đổi theo thời gian hoặc vòng lặp O(1) bộ nhớ đã đủ, việc **không memoize** có thể là quyết định tốt nhất.

## 41. Checklist khi triển khai memoization

1. **Bài toán con có thật sự xuất hiện lặp lại không?** Đã vẽ call graph hoặc đếm trạng thái chưa?
2. **Đã định nghĩa recurrence và base cases trước khi thêm cache chưa?**
3. **Có thước đo tiến triển bảo đảm recursion kết thúc trên input hợp lệ không?**
4. **Đồ thị phụ thuộc có chu trình không?** Nếu có, visited/active/fixpoint policy là gì?
5. **Đã phân biệt memoization với visited set theo node identity chưa?**
6. **Có xác định đúng ý nghĩa của trạng thái và khóa cache không?**
7. **Key có chứa mọi input làm thay đổi output không?**
8. **Key có cần policy version, snapshot ID, locale hoặc currency không?**
9. **Với shared cache, key có cần tenant/user/authorization scope không?**
10. **Nếu normalize key, hai input có thật cùng ý nghĩa nghiệp vụ không?**
11. **Key có immutable/equality/hashCode ổn định trong suốt lifetime không?**
12. **Có vô tình dùng array/mutable component trong key không?**
13. **Kết quả có ổn định với cùng key không?** Có phụ thuộc thời gian/I/O/random?
14. **Có side effect nào bị bỏ qua khi hit cache không?**
15. **Cached value có immutable hoặc defensive-copy phù hợp không?**
16. **Nếu cached output là list, các element lồng bên trong có mutable không?**
17. **Có phân biệt cache miss và một kết quả `null` hợp lệ không?**
18. **`NotFound` có khác `Timeout`, `Forbidden` và `InvalidInput` không?**
19. **Lỗi có được cache không, và thời hạn của từng loại là bao nhiêu?**
20. **Cache có được cấp phát một lần tại đúng scope của phép giải không?**
21. **Helper đệ quy có vô tình tạo map mới ở mỗi mức không?**
22. **Có gọi đệ quy/sửa chính map từ mapping callback `computeIfAbsent` không?**
23. **Cache local có bị chia sẻ giữa threads mà không có bảo vệ không?**
24. **Cache shared có contract atomicity/duplicate computation rõ không?**
25. **Có nhầm `ConcurrentHashMap` với cơ chế exactly-once nghiệp vụ không?**
26. **Có giới hạn kích thước, TTL/eviction và cách quan sát memory không?**
27. **Khi dữ liệu bên ngoài đổi, entry cũ được invalidate thế nào?**
28. **Có thử quyền bị thu hồi, thay tenant và version mới trên cache chung không?**
29. **Nếu lưu Future, đã xác định cancellation, timeout, retry và failed completion chưa?**
30. **Chiều sâu đệ quy có thể gây `StackOverflowError` dù cache hit cao không?**
31. **Có cách bottom-up hoặc vòng lặp ít bộ nhớ hơn không?**
32. **Độ phức tạp có được phân tích theo số trạng thái và transitions không?**
33. **Cache có chi phí tính/gỡ/lookup cao hơn phần việc tránh được không?**
34. **Benchmark đã tách cold/warm cache và dùng workload đại diện chưa?**
35. **Có kiểm tra hit/miss rate, retained heap, GC và tail latency khi phù hợp không?**
36. **Các ca base case, biên miền, overflow và input bất biến đã có test chưa?**
37. **Có oracle độc lập ngoài việc so hai implementation không?**
38. **Các property tests đã công bố rõ tiền đề về số học và dữ liệu chưa?**
39. **Một optimization có làm thay đổi lỗi, hiệu ứng hoặc dữ liệu caller quan sát không?**
40. **Người bảo trì có hiểu được tại sao cache an toàn và khi nào nó hết hợp lệ không?**

## 42. Ghi nhớ

**Memoization là ghi nhớ kết quả của một bài toán con để không phải tính lại cùng trạng thái.** Đối với Fibonacci đệ quy ngây thơ, kỹ thuật này có thể giảm công việc từ số lời gọi tăng theo hàm mũ xuống khoảng **một lần tính cho mỗi giá trị `n`**. Đối với duyệt danh sách chỉ qua mỗi tail một lần, memoization cục bộ có thể không giúp ích.

**Điều kiện đúng quan trọng hơn tốc độ:** một cache key phải đại diện đủ mọi phụ thuộc ảnh hưởng output; kết quả phải ổn định trong thời gian được dùng lại; key và value không bị mutation làm thay đổi nghĩa. Một mảng memo hoặc map cục bộ có thể là chi tiết của hàm thuần; ngược lại, shared cache với TTL, permissions, I/O, lỗi và concurrency là một thành phần có state cần thiết kế riêng.

**Memoization không tự giải quyết termination, cycles, stack overflow, resource exhaustion hay exactly-once side effects.** Khi recursion quá sâu, cân nhắc bottom-up hoặc vòng lặp; khi có chu trình, cần chính sách trạng thái đang tính; khi data bị thay đổi, cần version/invalidation; khi dùng cùng một cache cho nhiều người dùng, phải bảo vệ quyền và phân tách dữ liệu.

Trong **FUNCTIONAL_PROGRAMMING**, memoization là ví dụ rất rõ của việc tận dụng **referential transparency, dữ liệu bất biến và định nghĩa đệ quy** để tối ưu một phép tính mà không đổi ý nghĩa. Hãy bắt đầu bằng **bài toán con, base case, trạng thái và hợp đồng**, sau đó mới chọn cách lưu cache, giới hạn tài nguyên và đo lợi ích thật. Một giải pháp đúng, rõ ràng và dễ kiểm chứng luôn quan trọng hơn một cache nhanh nhưng có thể trả sai dữ liệu.
