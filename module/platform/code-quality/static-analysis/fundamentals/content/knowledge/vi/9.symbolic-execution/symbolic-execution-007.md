# Bùng nổ số đường đi khi có nhiều nhánh hoặc vòng lặp

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta tìm hiểu cách công cụ phân tích tĩnh mã nguồn và bytecode Java suy luận về **luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng** và những quy tắc phát hiện lỗi hoặc rủi ro bảo mật. **Thực thi ký hiệu** (*symbolic execution*) là một kỹ thuật quan trọng: thay vì chạy chương trình chỉ với một đầu vào cụ thể, công cụ thực hiện phép tính trên **biểu thức ký hiệu** đại diện cho nhiều đầu vào và ghi lại điều kiện cần để đi theo từng nhánh.

Kỹ thuật này có thể tìm những đầu vào làm xảy ra phép chia cho 0, truy cập mảng ngoài phạm vi, lỗi `null` hoặc đi tới một điểm nguy hiểm. Tuy nhiên, chương trình thực có nhiều nhánh, vòng lặp, lời gọi phương thức và ngoại lệ. Nếu cứ tách trạng thái cho mọi lựa chọn, **số đường đi có thể tăng theo cấp số nhân**, làm cạn thời gian hoặc bộ nhớ trước khi công cụ phân tích xong.

Bài học thuộc chương **Thực thi ký hiệu** này giải thích cơ chế **bùng nổ số đường đi (*path explosion*)**, cách ước lượng và nhận diện nó trong Java, vì sao một số đường không khả thi, và cách giới hạn hoặc gộp đường đi mà vẫn hiểu rõ tác động đến độ chính xác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **trạng thái ký hiệu**, **điều kiện đường đi** (*path condition*, PC), **rẽ nhánh** và vai trò của bộ giải ràng buộc SMT.
2. Tính số chuỗi lựa chọn tiềm năng qua nhiều nhánh độc lập; phân biệt số đường trên CFG với số đường **khả thi**.
3. Phân tích vì sao vòng lặp, nhánh trong vòng lặp, đệ quy, ngoại lệ và lời gọi liên thủ tục làm không gian tìm kiếm tăng mạnh.
4. Dựng và kiểm tra một ví dụ Java có các đường đi khả thi, bất khả thi và đường dẫn tới lỗi.
5. So sánh **giới hạn độ sâu, giới hạn lần lặp, gộp trạng thái, tóm tắt phương thức, cắt tỉa bằng solver và diễn giải trừu tượng**.
6. Đọc kết quả phân tích với nhận thức rằng **không tìm thấy lỗi trong ngân sách đã cấp** khác với **đã chứng minh an toàn cho mọi đường đi**.

## 2. Thực thi ký hiệu theo dõi những gì?

Xét phương thức Java:

```java
static int normalize(int x) {
    if (x > 10) {
        return x - 10;
    }
    return x + 1;
}
```

Nếu chạy cụ thể với `x = 12`, kết quả là `2`; với `x = 3`, kết quả là `4`. Khi **thực thi ký hiệu**, ta coi tham số đầu vào là một biến ký hiệu `X`, chưa biết giá trị chính xác:

```text
Entry:
  symbolic input: x = X
  path condition: true

Nhánh 1 (x > 10):
  path condition: X > 10
  return value: X - 10

Nhánh 2 (x <= 10):
  path condition: X <= 10
  return value: X + 1
```

Một trạng thái ký hiệu thường chứa:

| Thành phần | Ý nghĩa |
| --- | --- |
| **Program counter / vị trí thực thi** | Lệnh hoặc basic block kế tiếp trong CFG |
| **Symbolic store** | Ánh xạ biến sang biểu thức ký hiệu, ví dụ `total = X + 5` |
| **Path condition (PC)** | Công thức logic mà đầu vào phải thỏa để tới trạng thái |
| **Heap / alias state** | Đối tượng, trường, mảng, quan hệ tham chiếu khi phân tích Java có heap |
| **Call stack / context** | Ngữ cảnh lời gọi, tham số, giá trị trả về và ngoại lệ |
| **Thông tin phân tích bổ sung** | Giới hạn độ sâu, trace, tình trạng solver, cảnh báo đã tìm được |

Khi gặp điều kiện `c`, công cụ có thể tạo hai trạng thái:

```text
PC_true  = PC ∧ c
PC_false = PC ∧ ¬c
```

Với mỗi trạng thái, bộ giải ràng buộc có thể kiểm tra `PC` có **thỏa được** (*satisfiable*, SAT) hay không. Nếu `UNSAT`, không tồn tại đầu vào phù hợp với công thức được mô hình hóa nên đường đó có thể loại bỏ. Nếu `SAT`, bộ giải có thể cho một **mô hình đầu vào** làm chứng. Nếu `UNKNOWN` hoặc hết thời gian, không được tự động coi đường đó là bất khả thi.

**Lưu ý:** Một lời giải SAT chỉ bảo đảm khả thi theo **mô hình** đã đưa vào solver. Reflection, native code, dependency, alias, cấu hình hoặc ngoại lệ chưa được mô hình hóa đầy đủ có thể khiến kết luận không tương ứng với hành vi của toàn ứng dụng.

## 3. Vì sao nhiều nhánh gây tăng cấp số nhân?

Giả sử có `n` quyết định nhị phân độc lập, và mọi tổ hợp lựa chọn đều khả thi. Số chuỗi lựa chọn là:

```text
P(n) = 2^n
```

| Số điều kiện nhị phân độc lập `n` | Số chuỗi lựa chọn `2^n` |
| ---: | ---: |
| 1 | 2 |
| 3 | 8 |
| 5 | 32 |
| 10 | 1.024 |
| 15 | 32.768 |
| 20 | 1.048.576 |
| 30 | 1.073.741.824 |

Chỉ thêm một điều kiện độc lập có thể **nhân đôi** số đường phải xét trong phương pháp tách hoàn toàn. Vì vậy, thời gian không chỉ tỷ lệ với số dòng mã hay số lệnh `if`.

### 3.1. Ví dụ Java có ba nhánh độc lập

```java
static int price(int amount, boolean vip, boolean express, boolean holiday) {
    int result = amount;
    if (vip) {
        result -= 5;
    }
    if (express) {
        result += 10;
    }
    if (holiday) {
        result -= 2;
    }
    return result;
}
```

Với ba tham số `boolean` có thể độc lập nhận true/false, có **8 tổ hợp**:

| `vip` | `express` | `holiday` | Biểu thức trả về |
| --- | --- | --- | --- |
| false | false | false | `amount` |
| false | false | true | `amount - 2` |
| false | true | false | `amount + 10` |
| false | true | true | `amount + 8` |
| true | false | false | `amount - 5` |
| true | false | true | `amount - 7` |
| true | true | false | `amount + 5` |
| true | true | true | `amount + 3` |

Đây là **tám đường điều khiển khả thi** theo ba điều kiện, dù hai tổ hợp khác nhau đôi khi có thể cho cùng kết quả số học ở những chương trình khác. Không được nhầm **số đường đi** với **số giá trị trả về phân biệt**.

### 3.2. Sơ đồ khi có hai nhánh

```mermaid
flowchart TD
    E["Entry"] --> A{"A?"}
    A -->|true| AT["A=true"]
    A -->|false| AF["A=false"]
    AT --> BT{"B?"}
    AF --> BF{"B?"}
    BT -->|true| TT["A=true, B=true"]
    BT -->|false| TF["A=true, B=false"]
    BF -->|true| FT["A=false, B=true"]
    BF -->|false| FF["A=false, B=false"]
```

Hai lệnh `if` liên tiếp có thể xuất hiện trong **CFG** như hai nút điều kiện với điểm hợp trước lệnh thứ hai, nhưng khi giữ **trạng thái riêng cho từng đường**, cây trạng thái bị nhân đôi tại mỗi nhánh. Sơ đồ trên cho thấy **cây trạng thái ký hiệu**, không khẳng định mã nguồn thực tạo ra hai bản sao của cùng lệnh `B`.

## 4. Số đường trên CFG chưa chắc là số đường khả thi

Nhân đôi ở mọi nhánh chỉ là **giới hạn tăng trưởng trong trường hợp mọi lựa chọn khả thi và phải tách riêng**. Các điều kiện có thể phụ thuộc nhau.

```java
static boolean impossible(int x) {
    if (x > 10) {
        if (x < 0) {
            return true;
        }
    }
    return false;
}
```

Đường tới `return true` có điều kiện:

```text
PC = (X > 10) ∧ (X < 0)
```

Công thức này **UNSAT** trên `int` Java; không có `X` vừa lớn hơn 10 vừa nhỏ hơn 0. Một analyzer xét PC có thể cắt tỉa đường này ngay. Nếu chỉ nhìn CFG mà không xét ràng buộc, nó có thể coi đường đó là khả dĩ.

### 4.1. Số nhánh và ràng buộc phụ thuộc nhau

```java
static int classify(int x) {
    int category = 0;
    if (x > 0) {
        category = 1;
    }
    if (x < 0) {
        category = -1;
    }
    return category;
}
```

Hai điều kiện `x > 0` và `x < 0` không thể đồng thời đúng. Trong bốn tổ hợp true/false về mặt cú pháp, tổ hợp **true/true** là bất khả thi; ba tổ hợp còn lại tương ứng giá trị dương, âm và 0.

**Hệ quả:** Công thức `2^n` là cách ước lượng số tổ hợp khi có `n` lựa chọn nhị phân. Nó **không** luôn bằng số đường thực tế có thể thực thi: tính khả thi, cấu trúc nhánh, ngoại lệ và đường thoát sớm làm con số thay đổi.

### 4.2. Cắt tỉa bằng SMT và chi phí của nó

Thử nghiệm tính khả thi bằng solver có thể giảm mạnh số trạng thái. Nhưng mỗi lần truy vấn `SAT/UNSAT` cũng tiêu tốn tài nguyên, nhất là với:

- Số học bit-vector, phép chia, shift và overflow của `int`/`long`.
- Mảng, chuỗi, đối tượng, heap và quan hệ alias.
- Công thức lớn do các nhánh liên tiếp và nhiều lần gọi phương thức.
- Ràng buộc từ thư viện bên ngoài hoặc phương thức chỉ được mô hình gần đúng.

Không có bảo đảm kiểm tra SAT sẽ nhanh trên mọi đường. Một triển khai thường cân nhắc **kiểm tra sớm để cắt tỉa** với **chi phí tích lũy của nhiều truy vấn**.

## 5. Vòng lặp tạo bùng nổ đường đi như thế nào?

Vòng lặp phức tạp hơn chuỗi `if` ở hai điểm: **số lượt lặp có thể thay đổi**, và **bên trong mỗi lượt có thể lại có nhánh**.

### 5.1. Số lượt lặp chưa biết

```java
static int countPositive(int[] values) {
    int count = 0;
    for (int value : values) {
        if (value > 0) {
            count++;
        }
    }
    return count;
}
```

Giả sử mảng có độ dài cố định `k`, mỗi phần tử có thể dương hoặc không dương độc lập. Nếu bộ phân tích **tách mọi nhánh ở mỗi lượt**, sẽ có tối đa `2^k` chuỗi lựa chọn của điều kiện `value > 0` (và mọi tổ hợp đều có thể được tạo bởi giá trị các phần tử).

| `k` phần tử | Số chuỗi true/false có thể có |
| ---: | ---: |
| 0 | 1 (không chạy thân vòng lặp) |
| 1 | 2 |
| 4 | 16 |
| 10 | 1.024 |
| 20 | 1.048.576 |

Trong thực tế, các đường khác nhau có thể cho **cùng `count`**. Với `k=20`, chỉ có 21 kết quả đếm phân biệt `0..20`, dù có hơn một triệu chuỗi true/false. Đây là một động cơ mạnh để **gộp trạng thái** khi mục tiêu kiểm tra cho phép.

Nếu độ dài mảng `k` không bị chặn trước trong mô hình, số chuỗi đường đi khi xét **tất cả `k` khả dĩ** là không có giới hạn hữu hạn chung. Trình phân tích thực tế cần dừng mở rộng bằng ngân sách, invariant, summary hoặc kỹ thuật tương đương.

### 5.2. Vòng lặp không có nhánh bên trong vẫn gây khó

```java
static int repeat(int n) {
    int x = 0;
    while (x < n) {
        x++;
    }
    return x;
}
```

Một đường đi cần xét điều kiện vòng lặp ở mỗi lượt. Với các giá trị `n` khác nhau, chương trình có thể thực hiện số lần qua cạnh quay lại khác nhau. Nếu analyzer **mở vòng lặp** (*loop unrolling*) theo từng lượt, nó tạo nhiều biểu diễn đường đi theo số lượt đã mở, ngay cả khi không có `if` độc lập bên trong thân.

Với `n <= 0`, thân không chạy; với `n = 3`, thân chạy ba lượt. Không thể suy tất cả hành vi từ việc chỉ mở vòng lặp một hoặc hai lượt. Nếu một công cụ dừng ở giới hạn `K` lần lặp, nó cần ghi rõ **các đường vượt `K` chưa được bao phủ** hoặc sử dụng một invariant/summary đủ mạnh.

### 5.3. `break`, `continue` và điều kiện thoát

```java
static int firstLargeIndex(int[] values) {
    for (int i = 0; i < values.length; i++) {
        if (values[i] < 0) {
            continue;
        }
        if (values[i] > 100) {
            return i;
        }
    }
    return -1;
}
```

Tại một phần tử, có ba loại đường đi về ngữ nghĩa: âm dẫn đến `continue`; không âm và lớn hơn 100 dẫn đến `return`; còn lại tiếp tục cuối thân. Điều kiện `values[i] < 0` và `values[i] > 100` **không thể cùng đúng**, nên không phải mọi tổ hợp từ hai `if` đều khả thi. Đường `return` kết thúc phương thức và không đi vào các lượt sau.

Để đánh giá đúng, analyzer cần biểu diễn **đích chuyển điều khiển** của `continue` là bước cập nhật `i++` của `for`, còn `return` là kết thúc phương thức. Mô hình sai CFG tạo ra đường giả hoặc bỏ sót đường thực.

### 5.4. Chu trình trong CFG và số đường không hữu hạn

Đối với một CFG có chu trình có thể lặp tùy ý, tập các **đường đi hữu hạn mang số lượt khác nhau** có thể là vô hạn nếu xét trừu tượng tất cả lượt lặp. Điều đó **không** có nghĩa một lần chạy cụ thể phải vô hạn, cũng không đồng nghĩa công cụ sẽ chạy mãi: công cụ cần dùng chiến lược hội tụ hoặc giới hạn khám phá.

## 6. Đệ quy, lời gọi đa hình và ngoại lệ cũng nhân đường đi

Bùng nổ đường đi không chỉ đến từ `if` và `while`:

| Nguồn | Cách làm tăng trạng thái | Điều kiện cần xem xét |
| --- | --- | --- |
| **Đệ quy** | Mỗi mức đệ quy tạo ngữ cảnh và các nhánh mới | Độ sâu, điều kiện dừng, summary |
| **Dynamic dispatch** | Một call site có nhiều triển khai `interface` / override | Classpath, points-to, loại receiver |
| **Reflection / DI** | Đích lời gọi phụ thuộc cấu hình hoặc runtime | Mô hình framework và entry point |
| **Ngoại lệ** | Thao tác có thể tiếp tục bình thường hoặc chuyển tới handler/đường thoát | `try`/`catch`/`finally`, resource cleanup |
| **Tương tác heap** | Aliasing, trường và mảng tạo nhiều khả năng trạng thái | Ràng buộc chỉ số, heap modeling |
| **Đồng thời** | Các thứ tự xen kẽ thao tác có thể tạo nhiều lịch thực thi | Thread interleavings, happens-before |

Ví dụ, một phương thức có hai triển khai interface khả dĩ, mỗi triển khai chứa một nhánh, có thể làm tăng số ngữ cảnh cần xét. Nhưng **không được tính bằng cách nhân số khả năng một cách máy móc** nếu các kiểu, điều kiện và trạng thái có quan hệ loại trừ nhau.

Với Java, các lời gọi như `Method.invoke`, `CompletableFuture` callback, proxy, JNI và code từ thư viện có thể làm call graph và trạng thái heap thiếu chính xác. Bộ giải ràng buộc tốt không thể tự sửa thiếu sót của **mô hình chương trình**.

## 7. Hai kiểu tăng chi phí: số đường và độ khó của điều kiện

Thời gian phân tích không chỉ là:

```text
thời gian ≈ số đường × thời gian cố định
```

Chi phí trên từng đường có thể khác nhau rất nhiều. Một đường có thể bị loại tức thì khi gặp `X > 5 ∧ X < 0`. Đường khác có công thức phức tạp với bit-vector, mảng, chuỗi hoặc nhiều điều kiện liên thủ tục cần thời gian solver lớn.

Có hai nguồn tăng tải thường gặp:

1. **Tăng số trạng thái:** nhiều `if`, nhiều lựa chọn dispatch, độ sâu vòng lặp/đệ quy.
2. **Tăng kích thước và độ khó của ràng buộc:** path condition dài hơn, biểu thức lồng nhau, nhiều ràng buộc bộ nhớ và alias.

Do đó, việc gộp các đường có thể giảm số trạng thái nhưng tạo **công thức lớn hơn** tại điểm hợp; giảm số nhánh không đảm bảo giảm thời gian solver trong mọi trường hợp.

## 8. Các cách kiểm soát bùng nổ đường đi

Không có một kỹ thuật giải quyết hết mọi chương trình. Các cách sau thường được **kết hợp**, tùy câu hỏi phân tích và yêu cầu về độ tin cậy.

### 8.1. Cắt tỉa đường không thỏa điều kiện (constraint pruning)

Sau khi thêm điều kiện `c`, kiểm tra:

```text
SAT(PC ∧ c)?
SAT(PC ∧ ¬c)?
```

Nhánh **UNSAT** có thể bỏ. Khi solver trả **UNKNOWN** hoặc timeout, đường đó chưa được chứng minh bất khả thi; công cụ nên giữ hoặc đánh dấu chưa phân giải theo chính sách an toàn, thay vì loại bỏ âm thầm.

Ví dụ `X > 10 ∧ X < 0` bị loại, giúp tránh lãng phí ở các lệnh phía sau. Cắt tỉa hiệu quả khi nhiều điều kiện có quan hệ logic.

### 8.2. Gộp trạng thái tại điểm hợp (state merging)

Xét:

```java
static int adjustment(boolean vip, int base) {
    int x;
    if (vip) {
        x = base - 5;
    } else {
        x = base + 10;
    }
    return x * 2;
}
```

Nếu giữ hai đường:

```text
Path 1: PC = VIP;  x = BASE - 5
Path 2: PC = ¬VIP; x = BASE + 10
```

Sau điểm hợp, một kỹ thuật gộp có thể biểu diễn:

```text
PC = true
x  = ite(VIP, BASE - 5, BASE + 10)
return = 2 * x
```

`ite(condition, thenValue, elseValue)` là **if-then-else biểu thức trong logic/IR**, không phải lời gọi Java. Việc gộp phải giữ các điều kiện và quan hệ dữ liệu cần thiết; chỉ bỏ điều kiện và ghi `x = UNKNOWN` có thể an toàn theo nghĩa xấp xỉ trên nhưng mất độ chính xác.

**Đánh đổi:** giảm số trạng thái, nhưng biểu thức `ite` có thể lồng nhiều tầng và khiến công thức solver khó xử lý. Gộp bừa các trạng thái có heap hoặc tác dụng phụ khác nhau còn có thể tạo tổ hợp không thể xảy ra và dẫn đến false positive.

### 8.3. Giới hạn số lượt mở vòng lặp và độ sâu (bounding)

Một cấu hình minh họa:

```text
maxLoopUnroll = 8
maxCallDepth  = 12
maxStates     = 10000
solverTimeout = 5s/query
```

Đây chỉ là **giá trị ví dụ**, không phải tham số của một công cụ Java cụ thể.

Bounding giúp kiểm soát ngân sách, nhưng không tự chứng minh chương trình an toàn ngoài giới hạn. Nếu analyzer chỉ mở vòng lặp tối đa 8 lượt rồi dừng, một lỗi chỉ xuất hiện ở lượt thứ 9 có thể bị bỏ sót.

Điều quan trọng là báo cáo phải phân biệt:

- **Đường đã khám phá và không có lỗi:** kết luận trong phần đã bao phủ.
- **Đường bị cắt do giới hạn:** tình trạng **chưa phân tích đầy đủ**.
- **Đường đã chứng minh bất khả thi:** có bằng chứng `UNSAT` trong mô hình.

### 8.4. Tóm tắt phương thức và vòng lặp (summaries/invariants)

Thay vì mở mọi lượt và mọi call site, analyzer có thể tính một **tóm tắt**:

```text
Method summary:
  Preconditions: n >= 0
  Postconditions: result >= 0
```

hoặc **bất biến vòng lặp** (*loop invariant*) như:

```text
0 <= i && i <= values.length
```

Nếu summary/invariant được chứng minh hoặc là xấp xỉ an toàn theo mô hình, công cụ có thể suy luận về nhiều lượt lặp **mà không liệt kê từng đường**. Sự đánh đổi là phải xây dựng và kiểm tra summary, và invariant quá yếu có thể gây cảnh báo dư.

Không được tự coi một giả định do người dùng khai báo là **đã được chứng minh** nếu công cụ không có cơ chế kiểm tra hợp đồng đó.

### 8.5. Diễn giải trừu tượng và miền trừu tượng

Thay vì giữ một trạng thái ký hiệu riêng cho mọi đường, **abstract interpretation** có thể hợp các trạng thái vào một miền như:

- **Sign:** âm / không / dương.
- **Interval:** khoảng `[min, max]`.
- **Nullness:** `NULL`, `NONNULL`, `MAYBE_NULL`.
- **Value set:** tập nhỏ các giá trị có thể xảy ra.
- **Taint:** dữ liệu có thể đến từ nguồn không tin cậy.

Ví dụ vòng lặp đếm số phần tử dương có thể được phân tích bằng một bất biến `0 <= count <= k` (khi `k` là độ dài mảng đã biết), thay vì tách `2^k` chuỗi lựa chọn. Miền và hàm truyền phải được thiết kế đúng ngữ nghĩa `int` Java; việc cộng có thể tràn số không được bỏ qua nếu điều đó làm kết luận mất an toàn.

**Phân tích trừu tượng không tự thay thế hoàn toàn thực thi ký hiệu:** nó thường rẻ hơn ở những lớp bài toán nhưng có thể mất các quan hệ giữa biến hoặc điều kiện đường đi, gây false positive. Nhiều công cụ kết hợp cả hai.

### 8.6. Ưu tiên đường đi và tìm kiếm theo ngân sách

Các chiến lược như DFS, BFS, coverage-guided search hoặc ưu tiên đường tới API nguy hiểm giúp **tìm lỗi sớm hơn** trong ngân sách hữu hạn. Ví dụ, ưu tiên đường có phép chia chưa kiểm tra hoặc truy vấn SQL nhận dữ liệu không tin cậy.

Thay đổi thứ tự duyệt **không tạo ra bảo đảm đã khám phá đầy đủ**. Nếu hết ngân sách giữa chừng, những đường chưa xét vẫn chưa được xác minh.

### 8.7. Gộp trạng thái tương đương hoặc bị bao phủ (subsumption)

Nếu một trạng thái đã phân tích **bao phủ** các khả năng của trạng thái mới tại cùng vị trí và cùng ngữ cảnh cần thiết, có thể bỏ trạng thái mới để tránh lặp việc. Nhưng việc quyết định “bao phủ” cần xét cả PC, heap, alias và các thuộc tính đang kiểm tra; chỉ trùng số dòng nguồn không có nghĩa hai trạng thái tương đương.

## 9. So sánh các chiến lược

| Cách tiếp cận | Giảm tải theo cách nào? | Đổi lại điều gì? |
| --- | --- | --- |
| **SMT pruning** | Loại đường đã chứng minh `UNSAT` | Tốn truy vấn solver; `UNKNOWN` cần xử lý cẩn thận |
| **State merging / `ite`** | Giảm số trạng thái tại điểm hợp | Biểu thức lớn hơn, có thể tăng chi phí solver |
| **Giới hạn unroll/depth** | Chặn số đường và thời gian | Có thể bỏ sót lỗi ngoài giới hạn |
| **Summary / invariant** | Đại diện nhiều lần gọi/lượt lặp bằng một kết luận | Cần xây dựng, kiểm tra và chấp nhận độ chính xác của tóm tắt |
| **Abstract interpretation** | Hợp nhiều giá trị/đường vào miền hữu hạn hoặc có hội tụ | Xấp xỉ rộng có thể tạo cảnh báo dư |
| **Ưu tiên tìm kiếm** | Dồn ngân sách vào đường có ích trước | Không chứng minh bao phủ mọi đường |
| **Subsumption** | Bỏ trạng thái đã được trạng thái khác bao phủ | Kiểm tra bao phủ có thể tốn chi phí hoặc quá bảo thủ |

Chọn giải pháp theo mục tiêu: **tìm nhanh một lỗi có đầu vào chứng minh** khác với **chứng minh không có một lớp lỗi trong phạm vi đã mô hình hóa**.

## 10. Ví dụ tổng hợp: đường dẫn đến lỗi ở lượt lặp muộn

```java
static int lookup(int[] values, int position) {
    int index = 0;

    while (index < position) {
        index++;
    }

    return values[index];
}
```

Giả sử `values != null` và `position >= 0`. Vòng lặp kết thúc khi `index == position` nếu không xảy ra tràn số trên đường đang xét; với `position` là `int` không âm và khởi đầu 0, trường hợp này không đòi tăng vượt `Integer.MAX_VALUE`. Dù vậy, **truy cập mảng vẫn có thể ngoài biên** nếu `position >= values.length`.

### 10.1. Đường đến lỗi

Một đường có `position = 9`, `values.length = 4` sẽ đi qua thân vòng lặp 9 lượt rồi tới `values[9]`, gây `ArrayIndexOutOfBoundsException`.

Nếu analyzer giới hạn unroll ở 8 lượt mà **không có summary/invariant**, nó có thể không khám phá được đường này. Kết quả “không tìm thấy out-of-bounds” trong giới hạn 8 **không** chứng minh an toàn.

### 10.2. Một invariant ngăn mở từng lượt

Từ khởi tạo `index = 0` và mỗi vòng tăng một, công cụ có thể tìm hoặc dùng invariant thích hợp:

```text
0 <= index
index <= position
```

Trên đường thoát bình thường từ điều kiện `index < position`, kết hợp `index <= position` với `index >= position` có thể suy ra `index == position`. Khi đó, phân tích truy cập mảng rút về câu hỏi:

```text
0 <= position < values.length ?
```

Nếu không có hợp đồng đảm bảo `position < values.length`, vẫn tồn tại nguy cơ ngoài biên. Invariant này giúp kiểm tra **mọi lượt lặp** mà không cần liệt kê từng lượt, miễn là được chứng minh và triển khai đúng.

### 10.3. Bản sửa ở mức hợp đồng đầu vào

```java
static int lookupChecked(int[] values, int position) {
    if (values == null) {
        throw new IllegalArgumentException("values must not be null");
    }
    if (position < 0 || position >= values.length) {
        throw new IndexOutOfBoundsException("position: " + position);
    }
    return values[position];
}
```

Trong ví dụ này, vòng lặp không thực hiện công việc ngoài việc tăng chỉ số; việc truy cập trực tiếp sau kiểm tra giúp diễn đạt rõ hợp đồng. Đây là tình huống minh họa, **không phải quy tắc chung** rằng mọi vòng lặp đều có thể thay bằng chỉ số hoặc rằng một analyzer luôn tìm được invariant cần thiết.

## 11. Các bẫy của Java trong symbolic execution

### 11.1. Số học bit-vector và overflow

```java
static boolean overflow(int x) {
    return x > 0 && x + 1 < 0;
}
```

Đường này **khả thi** khi `x = Integer.MAX_VALUE`: `x + 1` tràn thành `Integer.MIN_VALUE`, là số âm. Nếu solver mô hình `int` như số nguyên toán học vô hạn, nó có thể kết luận sai rằng điều kiện là `UNSAT`.

Vì vậy, khi cần kiểm chứng kiểu `int`/`long` Java, analyzer phải mô hình **số học 32/64 bit**, hoặc thêm giả định chứng minh các phép toán không tràn. Điều tương tự cần chú ý ở phép chia, shift, cast và so sánh.

### 11.2. Null, heap và mảng

```java
static int sumFirst(int[] values) {
    return values[0] + 1;
}
```

Có ít nhất hai loại đường lỗi phụ thuộc đầu vào: `values == null` gây `NullPointerException`; `values.length == 0` gây `ArrayIndexOutOfBoundsException`. Cần biểu diễn tham chiếu và ràng buộc độ dài mảng, không chỉ công thức số nguyên.

### 11.3. Ngoại lệ và cleanup

`try`/`catch`/`finally` có thể mở thêm đường đi bình thường và bất thường. `break`, `continue`, `return` vẫn có thể phải đi qua `finally` tương ứng. Nếu symbolic executor không mô hình đúng các cạnh này, nó có thể vừa **bỏ sót lỗi giải phóng tài nguyên** vừa tạo đường đi không tồn tại.

### 11.4. Thư viện, native code, reflection và framework

Một phương thức được gọi qua interface có thể có nhiều implementation. Reflection, dependency injection và proxy có thể tạo đích gọi chỉ xác định được từ cấu hình runtime. Nếu analyzer không có classpath hoặc model thư viện, hai nguy cơ xuất hiện:

- **Under-approximation:** một số hành vi thật bị bỏ qua → có thể sinh **false negative**.
- **Over-approximation:** thêm các hành vi giả để bao phủ điều chưa biết → có thể sinh **false positive**.

Không nên suy rằng “solver trả SAT/UNSAT” là bằng chứng đầy đủ khi bản thân **đồ thị lời gọi hoặc ngữ nghĩa phương thức** còn thiếu.

## 12. Từ path explosion đến việc đọc cảnh báo

Giả sử một báo cáo minh họa:

```text
Rule: possible-array-index-error
Method: lookup
Path condition: position >= values.length && position >= 0
Witness: position=9, values.length=4
Exploration status: 5000 states visited
Loop unroll limit: 12
Some paths: truncated by budget
```

Người review nên hỏi:

1. **Path condition có thỏa được không?** Witness có phù hợp ngữ nghĩa Java, nullness, array length và các tiền điều kiện không?
2. **Đường dẫn từ đầu vào tới lỗi có đầy đủ không?** Kiểm tra CFG, các nhánh, lời gọi và đường ngoại lệ liên quan.
3. **Đã loại những đường nào, vì lý do gì?** `UNSAT` có bằng chứng khác với cắt do `maxStates`, timeout hoặc giới hạn unroll.
4. **Báo cáo mô tả đủ phạm vi không?** Đúng commit, module, classpath, bytecode, profile quy tắc và trạng thái job?
5. **Nếu tìm thấy witness:** tái hiện bằng test với đầu vào phù hợp và sửa điều kiện kiểm tra hoặc xử lý.
6. **Nếu không có finding:** xem có giới hạn, suppression, baseline, hoặc phần phân tích chưa hoàn tất trước khi nói đoạn mã an toàn.

Một báo cáo có witness đáng tin có thể hỗ trợ sửa lỗi ngay cả khi chưa duyệt hết mọi đường. Ngược lại, một báo cáo “0 cảnh báo” trong quá trình khám phá bị cắt ngắn không đủ chứng minh rằng các đường chưa xét đều an toàn.

### 12.1. Phân biệt bốn kết luận

| Tình trạng | Kết luận hợp lý |
| --- | --- |
| **Tìm được đường lỗi SAT và tái hiện được** | Có bằng chứng cụ thể về một hành vi lỗi trong phạm vi đầu vào |
| **Đường bị loại vì UNSAT** | Đường không khả thi theo công thức/mô hình đã giải |
| **Không tìm lỗi, khám phá bị giới hạn** | Chưa thấy lỗi trong phần đã xét; **chưa bao phủ hết** |
| **Hoàn tất kiểm tra cho thuộc tính với mô hình và giả định xác định** | Có thể đưa ra kết luận trong phạm vi thuộc tính và giả định đó, không phải bảo đảm mọi lỗi hệ thống |

## 13. Thực hành: đếm đường đi và viết path condition

### Bài A — Ba nhánh độc lập

```java
static int choose(boolean a, boolean b, boolean c) {
    int score = 0;
    if (a) score += 1;
    if (b) score += 2;
    if (c) score += 4;
    return score;
}
```

**Câu hỏi:** Có bao nhiêu đường điều khiển khả thi qua các nhánh? Có bao nhiêu giá trị trả về phân biệt? Liệt kê các giá trị.

**Đáp án:** Có `2^3 = 8` đường nếu ba tham số độc lập. Các trọng số `1, 2, 4` tạo tám giá trị khác nhau `0..7`. Trường hợp này số đường và số kết quả phân biệt đều là 8, nhưng điều đó **không đúng với mọi chương trình**.

### Bài B — Nhánh bất khả thi

```java
static boolean contradictory(int x) {
    if (x >= 5) {
        if (x <= 2) {
            return true;
        }
    }
    return false;
}
```

**Câu hỏi:** Viết PC của đường `return true`. Nó `SAT` hay `UNSAT`?

**Đáp án:** `PC = (X >= 5) ∧ (X <= 2)` là `UNSAT`. Không có số nguyên `X` thỏa cả hai, nên đường trả `true` là bất khả thi theo mô hình `int` Java.

### Bài C — Nhánh trong vòng lặp

```java
static int positives(int[] a) {
    int result = 0;
    for (int i = 0; i < a.length; i++) {
        if (a[i] > 0) result++;
    }
    return result;
}
```

**Câu hỏi:** Với mảng độ dài đúng `5`, có bao nhiêu chuỗi lựa chọn tại `if` và bao nhiêu giá trị `result` phân biệt? Giả sử mảng không `null` và mỗi phần tử độc lập có thể âm/0/dương.

**Đáp án:** `2^5 = 32` chuỗi true/false khả thi, nhưng `result` chỉ có thể thuộc `{0,1,2,3,4,5}` — sáu giá trị. Một phép hợp trạng thái phù hợp có thể giảm nhiều đường thành thông tin ngắn gọn.

### Bài D — Lỗi ở lượt lặp sau giới hạn

```java
static int dangerous(int[] a, int n) {
    int i = 0;
    while (i < n) {
        i++;
    }
    return a[i];
}
```

**Câu hỏi:** Nếu `a.length = 3` và `n = 9`, lỗi xuất hiện ở đâu? Một symbolic executor chỉ mở tối đa 8 lượt có thể kết luận an toàn không?

**Đáp án:** Sau chín lượt, `i = 9`, truy cập `a[9]` gây `ArrayIndexOutOfBoundsException`. Nếu không có invariant/summary đủ mạnh, chỉ mở tám lượt **không đủ** để xác minh đường này; không được kết luận an toàn.

### Bài E — Tính khả thi với overflow

```java
static boolean check(int x) {
    return x > 0 && x + 1 < 0;
}
```

**Câu hỏi:** Điều kiện có khả thi với Java `int` không? Vì sao solver dùng số nguyên vô hạn có thể trả lời sai?

**Đáp án:** Có. Với `x = Integer.MAX_VALUE`, `x + 1` tràn thành `Integer.MIN_VALUE`. Số nguyên toán học vô hạn không tràn, nên công thức tương ứng sẽ `UNSAT`; phải mô hình đúng ngữ nghĩa `int` 32 bit khi kiểm tra Java.

### Bài F — Chọn chiến lược

Một công cụ chạy trên phương thức Java có nhánh trong vòng lặp, cảnh báo tiềm năng ở sau vòng lặp, nhưng solver đã duyệt nhiều nghìn trạng thái và gần hết thời gian. Bạn cần kiểm tra nguy cơ chỉ số mảng vượt `length`.

**Gợi ý giải:** Ưu tiên tìm **invariant** giữa chỉ số và độ dài, gộp trạng thái nếu bảo toàn các ràng buộc cần thiết, và dùng phân tích khoảng/quan hệ để đánh giá các điều kiện biên. Có thể dùng bounding hoặc ưu tiên đường lỗi để tìm witness sớm, nhưng phải đánh dấu **phần chưa bao phủ** nếu dừng do ngân sách. Việc giảm thời gian bằng cách bỏ qua kết quả `UNKNOWN` là `UNSAT` sẽ tạo nguy cơ **false negative**.

## 14. Kiểm tra kiến thức và ghi nhớ

- Với `n` nhánh nhị phân độc lập và mọi tổ hợp khả thi, số chuỗi lựa chọn là **`2^n`**; điều kiện phụ thuộc, đường thoát sớm và ràng buộc solver có thể làm số đường khả thi nhỏ hơn.
- Vòng lặp làm phát sinh nhiều số lượt và nhiều chuỗi lựa chọn bên trong; nếu số lượt chưa có cận, không có giới hạn hữu hạn chung cho số đường cần liệt kê.
- **Path condition** là công thức mô tả đầu vào của một đường; `SAT` có thể cho witness, `UNSAT` giúp cắt tỉa, còn `UNKNOWN` **không phải** chứng minh đường bất khả thi.
- **State merging, SMT pruning, invariant/summary, abstract interpretation và search heuristic** giảm tải theo những cách khác nhau; **unroll/depth bounding** kiểm soát ngân sách nhưng có thể bỏ sót đường muộn.
- Việc gộp đường đi có thể giảm số trạng thái nhưng làm công thức lớn hơn; số đường ít hơn **không nhất thiết** có thời gian solver ngắn hơn.
- Kết luận phân tích Java phải xét đúng **bit-vector overflow, heap, mảng, ngoại lệ, lời gọi động và phạm vi thư viện**.
- **Không thấy cảnh báo trong phần đã khám phá** khác với **chứng minh an toàn toàn bộ thuộc tính trong phạm vi mô hình**. Khi đọc kết quả trong **IDE, build và CI**, luôn kiểm tra trạng thái hoàn tất, giới hạn khám phá, cấu hình rule và giả định mô hình.
