# Giới hạn thời gian, độ sâu và ảnh hưởng đến khả năng phát hiện

## 1. Tại sao bộ thực thi ký hiệu phải có giới hạn?

Trong **thực thi ký hiệu (symbolic execution)**, thay vì chỉ chạy chương trình với một bộ đầu vào cụ thể, công cụ biểu diễn đầu vào bằng **biến ký hiệu** và lần theo nhiều nhánh có thể xảy ra. Ở mỗi nhánh, nó tích lũy **điều kiện đường đi (path condition, PC)**; bộ giải ràng buộc, thường là SAT/SMT, giúp kiểm tra đường đó có thể thỏa mãn hay không. Nhờ vậy, công cụ có thể tìm đầu vào dẫn tới chia cho `0`, truy cập `null`, vượt chỉ số mảng hoặc một luồng dữ liệu nhạy cảm.

Tuy nhiên, số đường có thể tăng rất nhanh. Mỗi `if`, vòng lặp, lời gọi đa hình, ngoại lệ hoặc đầu vào mới đều có thể mở rộng không gian tìm kiếm. Một lời gọi giải ràng buộc cũng có thể mất nhiều thời gian. Vì thế, công cụ thường đặt **giới hạn thời gian, số bước, độ sâu đường đi, độ sâu lời gọi, số trạng thái và tài nguyên bộ giải**. Các giới hạn này giúp phân tích kết thúc trong thời gian phù hợp cho IDE, build hoặc CI, nhưng chúng có tác động trực tiếp tới việc **phát hiện lỗi**.

Bài học này thuộc chương **Thực thi ký hiệu** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Trong phạm vi học cách phân tích tĩnh mã nguồn và bytecode Java, cần nhớ hai điều:

1. **Không tìm thấy lỗi trong một lượt phân tích bị giới hạn không chứng minh chương trình an toàn.** Lỗi có thể nằm ở nhánh hoặc độ sâu chưa được xét.
2. **Không thể đồng nhất mọi kết quả chưa hoàn tất với một lỗi thực sự.** Bộ giải trả `UNKNOWN`, mô hình thư viện thiếu hoặc phân tích kết thúc vì timeout cần được phân biệt với phản ví dụ có thể thực thi.

**Mục tiêu học tập:** nhận biết các loại budget, hiểu tại sao lỗi sâu bị bỏ sót, đọc chính xác trạng thái `SAT`/`UNSAT`/`UNKNOWN`, đánh giá trade-off giữa thời gian và độ bao phủ, và lựa chọn cách điều tra cảnh báo Java trong IDE, build, CI.

## 2. Ôn lại trạng thái thực thi ký hiệu

Xét phương thức Java:

```java
static int classify(int amount) {
    if (amount < 0) {
        return -1;
    }
    if (amount > 100) {
        return 1;
    }
    return 0;
}
```

Thay vì gán ngay `amount = 17`, công cụ có thể ký hiệu đầu vào là `a₀` và khám phá các trạng thái:

| Đường thực thi | Điều kiện đường đi | Có thể thỏa? | Ví dụ đầu vào |
| --- | --- | --- | --- |
| `return -1` | `a₀ < 0` | Có (`SAT`) | `-5` |
| `return 1` | `a₀ >= 0 ∧ a₀ > 100` | Có (`SAT`) | `120` |
| `return 0` | `a₀ >= 0 ∧ a₀ <= 100` | Có (`SAT`) | `17` |

Một **trạng thái ký hiệu** có thể bao gồm:

- **Vị trí chương trình (program counter):** nút CFG hoặc lệnh bytecode đang xét.
- **Môi trường ký hiệu:** ánh xạ biến, trường, phần tử mảng thành biểu thức ký hiệu, ví dụ `result = a₀ + 1`.
- **Điều kiện đường đi `PC`:** hội các ràng buộc trên đường đã chọn.
- **Trạng thái heap / stack:** đối tượng, alias, khung gọi, giá trị có thể `null`.
- **Ngân sách đã sử dụng:** số nhánh, số bước, độ sâu, thời gian hoặc số lần gọi solver.

Sơ đồ khái niệm:

```mermaid
flowchart TD
    A["Entry: amount = a₀, PC = true"] --> B{"a₀ < 0?"}
    B -- "Đúng" --> C["PC: a₀ < 0; return -1"]
    B -- "Sai" --> D{"a₀ > 100?"}
    D -- "Đúng" --> E["PC: a₀ >= 0 ∧ a₀ > 100; return 1"]
    D -- "Sai" --> F["PC: 0 <= a₀ <= 100; return 0"]
```

Việc chọn cạnh đúng/sai tạo ra **đường ứng viên**. Solver kiểm tra PC có thỏa mãn được không; nếu `UNSAT`, công cụ có thể loại đường. Nếu `SAT`, có mô hình giá trị thỏa ràng buộc được biểu diễn. Một giá trị `SAT` **không tự chứng minh** tất cả hành vi runtime đã được mô hình chính xác, nhất là khi có native code, I/O, concurrency hoặc lời gọi thư viện không được mô phỏng đầy đủ.

### 2.1. Ba loại kết quả của một truy vấn solver

| Kết quả | Nghĩa chính xác | Điều được phép kết luận |
| --- | --- | --- |
| **`SAT`** | Công thức trong mô hình có ít nhất một nghiệm. | Có nghiệm cho **mô hình ràng buộc**; cần đối chiếu ngữ nghĩa Java để xác thực lỗi. |
| **`UNSAT`** | Công thức trong mô hình không có nghiệm. | Có thể loại đường **nếu mô hình trung thực và các giả định hợp lệ**. |
| **`UNKNOWN` / timeout** | Bộ giải không xác nhận SAT hay UNSAT trong phạm vi xử lý. | **Không được** xem là UNSAT, cũng không được khẳng định lỗi chắc chắn tồn tại. |

Một số công cụ còn trả trạng thái *canceled*, *resource exhausted* hoặc lỗi bộ giải. Các trạng thái này cần được ghi là **không kết luận được**, không được gộp vào kết quả “an toàn”.

## 3. Vì sao số đường thực thi bùng nổ?

### 3.1. Các nhánh độc lập tạo số tổ hợp tăng theo hàm mũ

Giả sử có `k` nhánh `if` với điều kiện độc lập, mỗi nhánh có hai kết quả khả thi. Khi xét tất cả tổ hợp, số đường qua `k` nhánh có thể lên tới:

\[
P(k) = 2^k.
\]

| Số nhánh độc lập `k` | Số tổ hợp tối đa `2^k` |
| ---: | ---: |
| 5 | 32 |
| 10 | 1.024 |
| 15 | 32.768 |
| 20 | 1.048.576 |

Các con số là **giới hạn tổ hợp theo giả định hai nhánh đều khả thi và được phân biệt**, không phải mọi chương trình có `k` câu `if` đều thật sự tạo `2^k` trạng thái. Điều kiện phụ thuộc nhau có thể khiến nhiều tổ hợp `UNSAT`; **state merging** có thể gộp các trạng thái ở những điểm nhập luồng; một chính sách giới hạn có thể bỏ qua nhiều đường.

Ví dụ nhỏ:

```java
static int flags(boolean a, boolean b, boolean c) {
    int score = 0;
    if (a) score += 1;
    if (b) score += 2;
    if (c) score += 4;
    return score;
}
```

Nếu `a`, `b`, `c` là các biến độc lập, có tám tổ hợp đầu vào. Khi tăng lên 20 biến độc lập, việc duyệt lần lượt từng tổ hợp có thể trở nên đắt dù mỗi câu lệnh đơn lẻ rất đơn giản.

### 3.2. Vòng lặp thêm nhiều khả năng rẽ nhánh

```java
static int countPositive(int[] numbers) {
    int count = 0;
    for (int number : numbers) {
        if (number > 0) {
            count++;
        }
    }
    return count;
}
```

Nếu mảng có `n` phần tử không bị ràng buộc dấu, riêng các lựa chọn `number > 0` có thể tạo đến `2^n` tổ hợp nhánh. Nếu `n` cũng chưa biết, công cụ phải có chiến lược cho số vòng lặp hoặc chiều dài mảng để không mở rộng tìm kiếm vô hạn.

Vòng lặp không nhất thiết là vô hạn: ngay cả vòng có cận lớn vẫn có thể khiến chi phí bùng nổ. Đặc biệt, **đường đi qua một lỗi** có thể đòi hỏi hàng chục hoặc hàng nghìn lượt lặp mới xuất hiện.

### 3.3. Những nguồn tăng chi phí ngoài `if` và vòng lặp

- **Lời gọi đa hình:** một lời gọi qua interface có thể trỏ tới nhiều implementation; call graph càng rộng, số nhánh phân tích càng nhiều.
- **Đệ quy:** mỗi tầng gọi thêm khung stack và có thể mở ra nhánh mới.
- **Ngoại lệ:** một lời gọi có thể trả bình thường hoặc ném những loại ngoại lệ được mô hình hóa; `try/catch/finally` tăng cạnh CFG.
- **Heap, aliasing và mảng:** công cụ phải xét nhiều cấu hình đối tượng, trường và phần tử.
- **Ràng buộc số học phức tạp:** truy vấn nonlinear arithmetic, bit-vector, mảng ký hiệu hoặc chuỗi có thể tốn nhiều thời gian giải.
- **Thư viện và framework:** reflection, dynamic proxy, callback và input từ môi trường làm tập đích và trạng thái khó xác định.

Do vậy, **số nhánh**, **số trạng thái** và **thời gian solver** là các đại lượng khác nhau; không thể dự đoán chi phí chỉ bằng số dòng code.

## 4. Các loại giới hạn thường được cấu hình

| Loại giới hạn | Đơn vị thường gặp | Nó chặn điều gì? | Rủi ro về phát hiện lỗi |
| --- | --- | --- | --- |
| **Tổng thời gian phân tích** | Giây/phút mỗi file, phương thức, job | Dừng hoặc bỏ bớt công việc khi hết thời gian. | Không khám phá các đường còn lại. |
| **Timeout mỗi truy vấn solver** | Mili giây/giây mỗi câu hỏi | Hủy phép kiểm tra PC quá lâu. | Không phân loại được đường `SAT`/`UNSAT`; có thể bị bỏ qua. |
| **Độ sâu đường đi (path depth)** | Số cạnh, nút, bước hoặc nhánh | Ngừng mở rộng khi trạng thái đi quá sâu. | Lỗi nằm sau nhiều bước bị bỏ sót. |
| **Số lượt mở vòng (loop unroll bound)** | Lượt lặp cho mỗi vòng/đường | Không xét những lần lặp vượt ngưỡng. | Lỗi chỉ xuất hiện ở lượt lặp sau ngưỡng. |
| **Độ sâu lời gọi (call depth)** | Số khung gọi lồng nhau | Hạn chế mở rộng chuỗi lời gọi và đệ quy. | Lỗi sâu trong chuỗi helper có thể không được thấy. |
| **Số trạng thái/đường (state/path budget)** | Số trạng thái sinh ra hoặc lưu trữ | Cắt bớt nhánh để tránh bùng nổ bộ nhớ. | Thứ tự duyệt ảnh hưởng mạnh đến đường được xem. |
| **Bộ nhớ / kích thước PC** | MB/GB, số ràng buộc | Hạn chế dữ liệu trạng thái và truy vấn solver. | Phải gộp, xấp xỉ hoặc hủy một phần phân tích. |
| **Giới hạn liên thủ tục** | Số phương thức/ngữ cảnh gọi | Giới hạn mức độ theo vết qua nhiều hàm. | Bỏ sót luồng dữ liệu đến sink hoặc lỗi trong thư viện. |

**Chú ý:** tên và cách đếm **không có chuẩn chung** giữa các công cụ. “Depth = 20” có thể là 20 cạnh CFG, 20 nhánh được rẽ, 20 bước bytecode hoặc 20 tầng mở vòng tùy cách triển khai. Không nên sao chép một ngưỡng từ công cụ này sang công cụ khác mà không đọc chính xác ý nghĩa của cấu hình đó.

### 4.1. Khác nhau giữa timeout toàn cục và timeout solver

**Timeout toàn cục** giới hạn tổng thời gian kiểm tra một đơn vị công việc hoặc toàn job. Nó có thể chấm dứt sau khi đã khám phá một phần các trạng thái. **Timeout solver** áp dụng riêng cho một câu hỏi như `PC ∧ lỗi có thể xảy ra?`. Nếu solver trả `UNKNOWN`, công cụ có thể tiếp tục những đường khác tùy chiến lược, nhưng truy vấn hiện tại **không được kết luận an toàn**.

Ví dụ, một phương thức có 1.000 truy vấn, mỗi truy vấn nhanh, vẫn có thể hết tổng thời gian. Ngược lại, một phương thức rất ngắn có thể tiêu gần hết ngân sách vì **một truy vấn khó**. Do đó, chỉ tăng thời gian phân tích toàn cục không phải lúc nào cũng giải quyết được vấn đề bộ giải.

### 4.2. Timeout cứng và chính sách xử lý sau timeout

Khi hết budget, công cụ có thể:

1. **Dừng và báo kết quả chưa đầy đủ**, giữ các lỗi đã được chứng minh trước đó.
2. **Đánh dấu trạng thái `UNKNOWN`** rồi xếp xử lý lại với budget khác hoặc ưu tiên khác.
3. **Xấp xỉ bảo thủ**, chẳng hạn nâng trạng thái lên `⊤` trong một miền trừu tượng để không bỏ mất khả năng nguy hiểm; điều này có thể tăng false positive.
4. **Bỏ hoặc cắt đường**, giúp chạy nhanh nhưng có thể tăng false negative.

Đây là các **chiến lược có thể có**, không phải lời hứa rằng mọi analyzer đều thực hiện đủ bốn cách. Khi dùng trong dự án, cần kiểm tra log và tài liệu công cụ xem timeout có được ghi lại, ảnh hưởng đến exit code hay chỉ âm thầm kết thúc một phần.

## 5. Giới hạn độ sâu có thể che một lỗi hoàn toàn khả thi

### 5.1. Lỗi xuất hiện sau nhiều bước lặp

```java
static void validate(int[] values) {
    if (values == null || values.length < 9) {
        return;
    }

    for (int i = 0; i < values.length; i++) {
        if (i == 8 && values[i] == 0) {
            int result = 100 / values[i]; // ArithmeticException
            System.out.println(result);
        }
    }
}
```

Đây là lỗi **thực sự khả thi**. Chọn `values = new int[9]` (các phần tử mặc định bằng `0`): trong lần lặp có `i == 8`, điều kiện `values[i] == 0` đúng, và phép chia `100 / 0` ném `ArithmeticException`.

Nếu một công cụ chỉ mở vòng lặp tối đa **8 lượt**, đếm từ `i == 0` đến `i == 7`, thì nó chưa đến lượt thứ **9** có `i == 8`. Việc không phát hiện phép chia cho `0` trong lượt kiểm tra ấy **không chứng minh mã an toàn**. Cũng cần xác nhận ý nghĩa chính xác của giới hạn: có công cụ đếm số lần mở thân vòng, có công cụ đếm số lần trở lại đầu vòng hoặc số bước tượng trưng.

| Ngân sách mở thân vòng (theo quy ước đếm từ lượt đầu) | Trạng thái được xem | Có thể gặp lỗi `i == 8`? |
| --- | --- | --- |
| 1 lượt | `i = 0` | Không |
| 4 lượt | `i = 0, 1, 2, 3` | Không |
| 8 lượt | `i = 0, ..., 7` | Không |
| 9 lượt | `i = 0, ..., 8` | Có, nếu đường với `values[8] == 0` được khám phá và mô hình đủ chính xác |

Mở đến lượt thứ 9 **chỉ tạo cơ hội phát hiện lỗi**; vẫn còn phụ thuộc solver, số trạng thái, thứ tự tìm kiếm và việc đường không bị cắt bởi budget khác.

### 5.2. Độ sâu nhánh khác độ sâu vòng lặp

```java
static int nested(int x, int y, int z) {
    if (x > 0) {
        if (y > 0) {
            if (z == 0) {
                return 100 / z; // Lỗi ở nhánh lồng sâu
            }
        }
    }
    return 0;
}
```

Lỗi tồn tại với đầu vào `x = 1`, `y = 1`, `z = 0`. Nếu bộ phân tích dừng sau hai **quyết định nhánh** từ entry, nó chưa tới được điều kiện thứ ba. Nếu “độ sâu” được đo bằng lệnh bytecode thay vì quyết định nhánh, cùng cấu trúc sẽ bị tính theo ngưỡng khác.

Điều kiện đường đi đến lỗi là:

```text
PC = (x > 0) ∧ (y > 0) ∧ (z == 0)
```

PC này là `SAT`, nên việc bỏ sót lỗi không phải vì **đường không khả thi** mà do **đường chưa được duyệt đủ sâu**. Đây là sự phân biệt trọng tâm khi đánh giá false negative.

### 5.3. Độ sâu lời gọi làm gián đoạn phân tích liên thủ tục

```java
class Pipeline {
    static int begin(int input) {
        return parse(input);
    }

    static int parse(int input) {
        return normalize(input);
    }

    static int normalize(int input) {
        return invert(input);
    }

    static int invert(int input) {
        return 10 / input; // Có thể chia cho 0
    }
}
```

Phân tích từ entry `begin(0)` phải theo vết qua các lời gọi tới `invert(0)` mới thấy lỗi. Nếu **giới hạn độ sâu lời gọi** cắt ở `parse` hoặc `normalize`, và công cụ không có *summary* phù hợp của các phương thức phía sau, lỗi có thể bị bỏ sót. Nhưng nếu công cụ đã phân tích `invert` riêng biệt hoặc có summary “mẫu số bằng `0` gây lỗi”, nó vẫn **có thể** phát hiện mà không mở toàn bộ chuỗi gọi. Độ sâu lời gọi là giới hạn của một **chiến lược khám phá**, không phải phép đếm tuyệt đối mọi khả năng phát hiện.

Đệ quy còn khó hơn:

```java
static int recurse(int n) {
    if (n <= 0) {
        return 1 / n;
    }
    return recurse(n - 1);
}
```

Với `n = 5`, sau đủ lời gọi, chương trình đến `n = 0` và ném `ArithmeticException`. Nếu công cụ chỉ mở hai tầng đệ quy và không có tóm tắt thích hợp, nó có thể không tới base case. Một bộ phân tích khác có thể suy ra quy luật giảm `n` hoặc tóm tắt hàm mà không cần mở sâu. Chỉ dựa vào con số `max_call_depth` để so sánh khả năng của hai công cụ là chưa đủ.

## 6. Chọn đường nào trước: độ sâu, độ rộng và ưu tiên nguy cơ

Khi ngân sách hữu hạn, **thứ tự khám phá** quyết định đường nào được xét trước khi công cụ dừng. Một số chiến lược phổ biến:

| Chiến lược | Nguyên tắc | Lợi ích | Hạn chế |
| --- | --- | --- | --- |
| **Depth-first search (DFS)** | Đi sâu theo một nhánh trước. | Có thể sớm gặp lỗi sâu nếu chọn đúng nhánh. | Có thể tiêu nhiều ngân sách vào một vòng lặp hoặc đường dài. |
| **Breadth-first search (BFS)** | Xét các trạng thái nông trước. | Khám phá phân bố rộng các đường ngắn. | Số trạng thái ở độ sâu lớn có thể bùng nổ bộ nhớ. |
| **Ưu tiên đường mới / coverage-guided** | Ưu tiên trạng thái dẫn tới cạnh hoặc vùng mã chưa khám phá. | Tăng độ đa dạng kiểm tra trong cùng ngân sách. | Coverage không đồng nghĩa phát hiện đủ lỗi; cần heuristic tốt. |
| **Ưu tiên điểm nguy hiểm (target-directed)** | Tập trung vào phép chia, dereference, sink bảo mật... | Có thể tìm bug theo mục tiêu nhanh hơn. | Có nguy cơ bỏ qua nhóm lỗi không được ưu tiên. |
| **Randomized / seeded exploration** | Thay đổi thứ tự chọn đường hoặc đầu vào khởi tạo. | Các lượt chạy có thể bổ sung đường cho nhau. | Khả năng lặp lại phụ thuộc seed và môi trường. |

### 6.1. Minh họa thứ tự tìm kiếm tác động tới lỗi được thấy

```mermaid
flowchart TD
    A["Entry"] --> B{"Điều kiện A?"}
    B -- "Đúng" --> C["Nhánh dài: vòng lặp nhiều trạng thái"]
    C --> D["Nhiều quyết định nhánh tiếp theo"]
    B -- "Sai" --> E{"Điều kiện B?"}
    E -- "Đúng" --> F["Phép chia cho 0 có điều kiện"]
    E -- "Sai" --> G["Return an toàn"]
```

Nếu DFS luôn chọn nhánh `A == true` trước, nó có thể tiêu hết ngân sách ở nhánh dài mà **chưa hề xem** nhánh `A == false, B == true` có lỗi. Một chiến lược khác có thể phát hiện lỗi nông sớm hơn. Không có chiến lược nào tối ưu cho mọi chương trình: khi lỗi nằm sâu trong nhánh dài, ưu tiên BFS có thể lại trì hoãn đường quan trọng.

### 6.2. Phân biệt coverage với việc chứng minh an toàn

Một báo cáo có thể ghi “đã tới 95% khối lệnh” nhưng vẫn chưa khám phá điều kiện hiếm gây lỗi ở 5% còn lại. Thậm chí ngay tại một dòng đã được tới, chỉ một số **trạng thái đầu vào** được xét. Vì vậy:

- **Statement coverage:** tỷ lệ câu lệnh/nút đã được tới theo định nghĩa của công cụ.
- **Branch coverage:** tỷ lệ cạnh hoặc kết quả nhánh đã được khám phá.
- **Path coverage:** tỷ lệ đường đi đã được khám phá trong một **phạm vi đường được giới hạn và xác định**; với vòng lặp không chặn, tập đường đầy đủ có thể vô hạn.
- **Bug reachability:** có chứng cứ về một đường khả thi tới điều kiện lỗi hay không.

Các đại lượng trên **không thay thế cho nhau**. “100% statement coverage” vẫn có thể bỏ sót lỗi phụ thuộc một tổ hợp điều kiện, dữ liệu heap hoặc trạng thái chỉ xuất hiện sau nhiều vòng lặp.

### 6.3. Phân nhánh có điều kiện UNSAT giúp tiết kiệm tài nguyên

```java
static void impossible(int n) {
    if (n > 100) {
        if (n < 0) {
            System.out.println("Không thể chạy");
        }
    }
}
```

PC ở nhánh in là `n > 100 ∧ n < 0`, không thể thỏa. Nếu bộ giải chứng minh `UNSAT`, công cụ có thể bỏ nhánh và phân bổ budget cho những đường khác. **Cắt nhánh dựa trên chứng minh UNSAT** khác với **bỏ nhánh vì hết thời gian**: trường hợp thứ nhất có lý do ngữ nghĩa, trường hợp thứ hai là giới hạn khám phá.

## 7. Timeout của solver và bài toán `UNKNOWN`

Thực thi ký hiệu thường dùng solver cho nhiều mục đích: xác định một nhánh khả thi, chứng minh một lỗi có thể xảy ra, tìm giá trị mẫu hoặc loại đường mâu thuẫn. Một truy vấn có thể có biểu thức số học, mảng và bit-vector phức tạp.

```java
static boolean check(int a, int b, int c) {
    long expression = (long) a * b + c;
    return expression == 123456789L;
}
```

Biểu thức có phép nhân và các kiểu số khác nhau. Tùy mô hình, solver cần xử lý phép nhân bit-vector và chuyển kiểu có dấu. Không nên suy ra truy vấn luôn khó chỉ vì có phép nhân; chi phí thực tế phụ thuộc cấu trúc công thức, ràng buộc bổ sung và chiến lược solver. Nhưng đây là ví dụ cho thấy **độ khó của ràng buộc** không chỉ tỷ lệ với số dòng mã.

### 7.1. Kết quả điều tra với các trạng thái kết thúc khác nhau

| Trạng thái | Có thể báo gì? | Điều không được suy ra |
| --- | --- | --- |
| `SAT` và có witness đã xác nhận | Có đường ứng viên; có thể tái hiện lỗi nếu mô hình trung thực. | Không mặc nhiên suy ra mọi lỗi tương tự đã tìm hết. |
| `UNSAT` của PC kết hợp điều kiện lỗi | Đường/điều kiện lỗi được chứng minh không thể xảy ra **theo mô hình**. | Không áp dụng cho đường khác chưa được xét. |
| `UNKNOWN` | Bộ giải chưa kết luận. | Không được coi là “không có lỗi”. |
| Solver timeout | Truy vấn vượt ngưỡng thời gian hoặc tài nguyên. | Không được coi là `UNSAT`. |
| Global timeout | Còn trạng thái chưa xử lý khi phân tích dừng. | Không được coi là kiểm tra đầy đủ. |

**Quy tắc đọc báo cáo:** một trường `0 bugs` chỉ đếm số lỗi được **báo**; nó không tự mô tả số đường chưa xét hoặc số truy vấn không giải được. Để đánh giá đầy đủ, cần các thông tin như số trạng thái đã khám phá, số trạng thái bị cắt, lý do kết thúc và solver status nếu công cụ có cung cấp.

### 7.2. Tại sao đơn giản hóa công thức giúp tiết kiệm budget?

Giả sử tại một vị trí có điều kiện `x == 0` và tiếp theo xét nhánh `x > 5`. Với PC đã biết, điều kiện mới thành `x == 0 ∧ x > 5` và rất dễ nhận ra không thể thỏa. Nhiều analyzer kết hợp các kỹ thuật **constant propagation, interval analysis, nullness analysis, simplification** với symbolic execution để cắt nhánh rõ ràng trước khi gọi SMT solver đắt tiền.

Kết hợp kỹ thuật có thể giúp chạy nhanh hơn, nhưng kết quả chỉ chính xác nếu các phép đơn giản hóa tôn trọng **ngữ nghĩa Java**, ví dụ overflow của `int`, unboxing, ngoại lệ, `&&` ngắn mạch và những lời gọi có tác dụng phụ.

### 7.3. Đừng dùng kết luận đại số sai để cắt nhánh Java

```java
static boolean alwaysIncreases(int x) {
    return x + 1 > x;
}
```

Theo số nguyên toán học, `x + 1 > x` luôn đúng. Trong Java, với `x == Integer.MAX_VALUE`, phép cộng `int` tràn và biểu thức trả `false`. Nếu một analyzer cắt nhánh `false` dựa trên đại số số nguyên không chặn, nó đã **loại nhầm một đường khả thi**, gây nguy cơ false negative. Bộ giải bit-vector hoặc quy tắc chuyển thích hợp phải phản ánh chính xác phép toán của kiểu được sử dụng.

## 8. Hệ quả của giới hạn đối với false negative và false positive

Hai loại sai lệch thường được nhắc đến:

- **False negative (bỏ sót lỗi):** có lỗi thực sự trong phạm vi mong đợi nhưng công cụ không cảnh báo. Ví dụ: lỗi chỉ xảy ra sau lượt lặp thứ 9, trong khi công cụ chỉ mở 8 lượt và không có cách chứng minh bổ sung.
- **False positive (cảnh báo sai):** công cụ cảnh báo một lỗi không thể xảy ra theo chương trình và các giả định thực tế. Ví dụ: sau khi gộp trạng thái, nó tưởng tượng tổ hợp giá trị không có đường chạy nào tạo ra.

Giới hạn tài nguyên có thể tác động cả hai chiều, tùy chính sách của analyzer:

| Chính sách khi gặp giới hạn | Tác động có thể xảy ra |
| --- | --- |
| Bỏ đường vượt giới hạn | Giảm chi phí nhưng có thể **bỏ sót lỗi** trên đường ấy. |
| Thay kết quả chưa biết bằng `⊤` trong mô hình bao trên | Giữ khả năng nguy hiểm nhưng có thể tăng **false positive**. |
| Dừng và xuất báo cáo chưa hoàn tất | Phân biệt rõ phát hiện đã có và vùng chưa kiểm chứng; cần hành động tiếp theo. |
| Tăng budget mà không đổi thứ tự tìm kiếm | Có thể mở thêm đường, nhưng không bảo đảm phát hiện hết lỗi hoặc đạt hiệu quả tốt nhất. |
| Ưu tiên một loại sink/nguy cơ | Tăng khả năng phát hiện nhóm lỗi ưu tiên, có thể giảm bao phủ nhóm khác. |

**Phạm vi là điều kiện thiết yếu:** nếu công cụ chỉ có mục tiêu báo các lỗi thuộc một tập rule cụ thể, không thể gọi những lỗi ngoài tập đó là false negative của các rule không tồn tại. Khi đánh giá chất lượng, cần xác định **loại lỗi, đường bắt đầu phân tích, môi trường đầu vào, budget và cam kết của công cụ**.

## 9. Tình huống bảo mật: đường tới SQL injection bị ẩn bởi giới hạn

Xét mã Java minh họa đường kiểm tra dữ liệu người dùng qua nhiều bước:

```java
import java.sql.SQLException;
import java.sql.Statement;

class SearchService {
    static void entry(Statement statement, String userInput, int role)
            throws SQLException {
        if (role > 0) {
            validate(statement, userInput);
        }
    }

    static void validate(Statement statement, String userInput)
            throws SQLException {
        if (statement != null && userInput != null) {
            query(statement, userInput);
        }
    }

    static void query(Statement statement, String userInput)
            throws SQLException {
        // Mẫu không an toàn: ghép input vào câu SQL.
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + userInput + "'");
    }
}
```

Giả sử `userInput` nhận dữ liệu không đáng tin cậy từ bên ngoài. Đường có thể tới phép gọi nhạy cảm là:

```text
entry
  -> role > 0
  -> validate
  -> statement != null && userInput != null
  -> query
  -> Statement.executeQuery(SQL ghép chuỗi)
```

Điều kiện **`role > 0` không loại bỏ** dữ liệu nguy hiểm trong `userInput`, và `userInput != null` chỉ chứng minh giá trị không rỗng về mặt tham chiếu, không làm nó trở thành chuỗi SQL an toàn. Nếu analyzer cắt phân tích sau `validate()` vì `max_call_depth` thấp và không có summary liên thủ tục, nó có thể bỏ qua sink ở `query()` dù đường thực thi có thật.

Một phân tích taint kết hợp symbolic execution có thể cần:

1. Xác định **source**: `userInput` là chuỗi không đáng tin cậy theo hợp đồng đầu vào.
2. Theo dõi giá trị qua lời gọi `entry` → `validate` → `query`.
3. Chứng minh PC của các điều kiện `role > 0`, `statement != null`, `userInput != null` có thể thỏa.
4. Nhận diện **sink**: lời gọi `java.sql.Statement.executeQuery` nhận SQL chứa giá trị ghép trực tiếp.
5. Phân biệt đây là nguy cơ từ **ghép SQL động**, không phải mọi lời gọi `executeQuery` đều sai; với JDBC, **tham số hóa** là cách phòng chống phù hợp khi truyền giá trị.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void safeQuery(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

**Điểm cần học:** một đường taint có thể bị bỏ sót vì **ngân sách độ sâu** hoặc **thiếu mô hình lời gọi**; tăng `max_call_depth` chỉ giúp trong trường hợp đầu tiên và chưa chắc khắc phục trường hợp thứ hai. Hơn nữa, symbolic execution không tự động gán nhãn mọi input là tainted; nhiều công cụ cần định nghĩa source/sink hoặc rule bảo mật tương ứng.

## 10. Kiểm tra giới hạn bằng một phản ví dụ chạy được

Để phân biệt giả thuyết “lỗi bị ẩn vì depth limit” với “đường không khả thi”, có thể tạo **witness** trực tiếp từ chính điều kiện đường đi. Ví dụ thu gọn lỗi sau 9 lượt:

```java
public class DeepBugDemo {
    static void check(int[] values) {
        if (values == null || values.length < 9) {
            return;
        }
        for (int i = 0; i < values.length; i++) {
            if (i == 8 && values[i] == 0) {
                System.out.println(100 / values[i]);
            }
        }
    }

    public static void main(String[] args) {
        check(new int[9]);
    }
}
```

Chạy bằng JDK trong một dự án thử nghiệm riêng:

```bash
javac DeepBugDemo.java
java DeepBugDemo
```

Với đầu vào `new int[9]`, ví dụ này đi đến lỗi chia cho `0`; `ArithmeticException` được ném trên đường `i == 8`. Đây là **chứng cứ tồn tại một đường lỗi** cho phiên bản code nêu trên. Nếu analyzer không báo, có thể điều tra budget, hỗ trợ mảng, điều kiện lặp, entry point và cấu hình rule; không thể quy lỗi ngay cho độ sâu nếu chưa đọc log.

### 10.1. Phản ví dụ thực tế và mô hình solver

Một solver có thể trả nghiệm cho các biến ký hiệu của **mô hình**. Để chứng minh lỗi tái hiện trong Java thực, cần ánh xạ nghiệm ấy thành dữ liệu đầu vào, thiết lập trạng thái heap và môi trường tương ứng rồi **xác thực đường chạy**. Điều này đặc biệt quan trọng nếu mô hình bỏ qua:

- Tràn số hoặc ép kiểu `int`/`long`/`char`.
- `null`, autounboxing hoặc aliasing giữa tham chiếu.
- Ngoại lệ trước vị trí sink.
- Tác dụng phụ của lời gọi, dữ liệu I/O hoặc trạng thái của framework.
- Điều kiện đồng thời và race condition.

Ngược lại, **không tìm được một witness trong thời gian cho phép** không phải chứng minh rằng mọi công thức đều `UNSAT`. Chỉ một kết luận `UNSAT` hợp lệ hoặc một bất biến/chứng minh tương đương mới loại trừ được đường trong phạm vi mô hình được chứng minh.

## 11. Điều chỉnh ngân sách trong IDE, build và CI

### 11.1. Mục tiêu của từng môi trường khác nhau

| Môi trường | Nhu cầu chủ yếu | Chính sách budget nên cân nhắc |
| --- | --- | --- |
| **IDE** | Phản hồi nhanh khi lập trình viên chỉnh sửa mã. | Budget ngắn, ưu tiên phương thức/tệp đang sửa, hiển thị rõ kết quả chưa hoàn tất. |
| **Build cục bộ** | Bắt lỗi đáng chú ý trước khi commit hoặc tạo artifact. | Phân tích phù hợp thời gian xây dựng, tái sử dụng kết quả có thể cache. |
| **Pull request CI** | Chặn lỗi liên quan thay đổi và giữ thời gian phản hồi ổn định. | Phân tích tăng dần và baseline rõ, ngân sách có giới hạn, cảnh báo timeout tách riêng. |
| **Quét chuyên sâu định kỳ** | Tìm lỗi sâu hoặc đường hiếm trên phạm vi rộng hơn. | Budget lớn hơn, ưu tiên coverage, lưu log và đối chiếu với những lượt trước. |

Đây là **định hướng thiết kế quy trình**, không phải bộ tùy chọn được mọi công cụ hỗ trợ. Một công cụ có thể không cung cấp ngân sách theo phương thức, không có incremental analysis hoặc không xuất độ bao phủ symbolic paths. Trước khi cấu hình, cần đọc đúng tùy chọn và giới hạn của phiên bản analyzer đang sử dụng.

### 11.2. Tăng giới hạn thế nào cho có mục đích?

Giả sử một quét có kết quả: không phát hiện lỗi nhưng **20% trạng thái bị cắt bởi loop bound**, trong khi thời gian solver còn ít. Khi ấy, có cơ sở thử **tăng loop bound** ở những phương thức liên quan. Nếu phần lớn thời gian tiêu vào **SMT timeout**, tăng loop bound có thể khiến kết quả tệ hơn; nên xem đơn giản hóa biểu thức, cấu hình solver hoặc mô hình thư viện trước.

Một quy trình cải tiến có thể làm theo thứ tự:

1. **Xác định mục tiêu:** muốn tìm lỗi thuộc nhóm nào, ở vùng code nào, trên đầu vào/đường gọi nào?
2. **Đọc kết quả kết thúc:** quét kết thúc bình thường, timeout, memory limit hay user cancel?
3. **Xem nguyên nhân cắt đường:** path depth, loop bound, call depth, state count hoặc solver unknown?
4. **Thay một tham số trọng yếu:** tăng budget tương ứng, giữ nguyên môi trường và quy tắc khác để so sánh.
5. **Đo kết quả thay đổi:** số trạng thái mới, lỗi mới có witness, thời gian, bộ nhớ và tỷ lệ timeout.
6. **Lưu cấu hình tái lập:** JDK, classpath, phiên bản analyzer, rule set, seed (nếu có), budget và entry point.
7. **Thiết lập chính sách cho CI:** phân biệt job *failed do lỗi đã xác nhận* với *incomplete do hết ngân sách*, thay vì vô tình coi cả hai như “không có lỗi”.

Không nên tăng mọi giới hạn lên giá trị cực lớn cùng lúc: số đường có thể tăng theo hàm mũ; độ sâu lớn hơn đôi khi làm tổng coverage **giảm** do tiêu hết thời gian ở một vùng của chương trình.

### 11.3. Một báo cáo phân tích nên chứa gì?

Ví dụ **minh họa tự đặt**, không phải output của một sản phẩm cụ thể:

```text
Analysis target: OrderService.validate
Termination: INCOMPLETE (global time budget reached)
Explored states: 12,480
Pruned unsatisfiable states: 4,210
Cut by depth limit: 310
Unresolved solver queries: 8
Confirmed findings: 1
```

Báo cáo như vậy tốt hơn việc chỉ nói `1 finding`, vì cho biết có **vùng chưa kiểm chứng**. Cần phân biệt rõ:

- **Pruned UNSAT:** đường đã được loại vì ràng buộc mâu thuẫn, với giả định mô hình đúng.
- **Cut by depth limit:** đường chưa được khám phá hết do chính sách ngân sách.
- **Unresolved solver query:** không có kết luận SAT/UNSAT.
- **Confirmed finding:** công cụ hoặc quy trình đã có đủ bằng chứng theo tiêu chí đã định; mức độ “confirmed” phụ thuộc cách công cụ xác thực witness.

### 11.4. Độ bao phủ tăng không đồng nghĩa mọi rủi ro giảm

Một lượt quét tăng từ 70% lên 90% branch coverage có thể giúp khám phá thêm vùng mã, nhưng đường chứa lỗi vẫn có thể nằm trong số chưa kiểm tra. Nếu số đường sau nhánh tăng theo hàm mũ, coverage theo dòng có thể gần hoàn chỉnh trong khi coverage theo **tổ hợp trạng thái** còn rất thấp. Do đó, khi đánh giá bảo mật, hãy ưu tiên các **source–sink paths** đáng chú ý và các điều kiện lỗi cụ thể, thay vì chỉ tối ưu phần trăm chung.

## 12. Những cách giảm chi phí mà vẫn giữ thông tin quan trọng

### 12.1. Cắt đường có chứng minh thay vì cắt tùy ý

Nếu PC được chứng minh `UNSAT`, loại đường sẽ không làm mất hành vi thực theo mô hình. Ví dụ `x > 0 ∧ x < 0` là vô nghiệm trên mọi giá trị `int`. Ngược lại, bỏ đường chỉ vì nó đứng thứ 1.001 trong queue là **cắt do ngân sách** và phải được ghi như một phần chưa kiểm tra.

### 12.2. Kết hợp abstract interpretation với symbolic execution

Một phân tích **khoảng giá trị** có thể nhanh chóng suy ra `index ∈ [0, 5]`; **nullness** có thể cho thấy receiver chắc chắn khác `null`; lan truyền hằng có thể đơn giản hóa điều kiện. Nhờ đó, công cụ giảm số truy vấn solver hoặc ràng buộc cần giải. Tuy nhiên, nếu các phép xấp xỉ gộp mất quan hệ giữa biến, chúng có thể giữ trạng thái giả và tạo false positive.

**Cảnh báo về tính đúng:** khi mục tiêu là không bỏ sót lỗi, các phép xấp xỉ sử dụng để cắt nhánh phải có tính chất đủ mạnh để bảo đảm đường bị cắt thật sự không thể xảy ra. Không được lấy một mô hình quá thô rồi tự suy ra `UNSAT` trái với ngữ nghĩa Java.

### 12.3. Gộp trạng thái (*state merging*)

```java
static int select(boolean enabled, int x) {
    int result;
    if (enabled) {
        result = x + 1;
    } else {
        result = x - 1;
    }
    return result;
}
```

Hai đường có thể được gộp ở điểm `return`, chẳng hạn biểu diễn kết quả là biểu thức điều kiện `enabled ? x + 1 : x - 1`. Việc gộp giúp giảm số trạng thái nhưng có thể khiến **PC và biểu thức phức tạp hơn**, làm solver khó xử lý hoặc mất tương quan nếu dùng xấp xỉ thô. Vì vậy state merging là **trade-off**, không phải một phép tối ưu luôn có lợi.

### 12.4. Tóm tắt lời gọi, bất biến và kiểm tra theo mục tiêu

Thay vì mở toàn bộ thân phương thức nhiều lần, một analyzer có thể dùng **method summary** như “đầu vào `null` thì ném ngoại lệ; đường trả về bình thường cho kết quả `NonNull`”. Với vòng lặp, **loop invariant** có thể mô tả những trạng thái được bảo toàn, giảm nhu cầu mở mọi lượt. Với kiểm tra bảo mật, **target-directed search** tập trung vào đường tới sink.

Mỗi kỹ thuật dựa vào những giả định cụ thể: summary có thể thiếu tác dụng phụ, bất biến có thể quá yếu, và ưu tiên mục tiêu có thể bỏ nhóm lỗi khác. Vì thế, **cách quản lý thông tin và phạm vi phân tích** quan trọng không kém con số budget.

## 13. Thực hành suy luận về ngân sách và khả năng phát hiện

Các bài dưới đây chỉ yêu cầu lập luận trên giấy. Hãy xác định **đường nào có lỗi**, **giới hạn nào có thể chặn đường**, và **được phép kết luận gì** khi phân tích chưa hoàn tất.

### Bài 1 — Đếm số đường độc lập

Một phương thức có 6 câu `if` liên tiếp. Mỗi điều kiện là một boolean đầu vào độc lập và cả hai nhánh đều có thể chạy. Nếu phân tích lưu riêng mọi tổ hợp nhánh, số đường qua cả 6 điều kiện tối đa là bao nhiêu? Nếu gộp trạng thái sau mỗi `if`, con số trạng thái thực tế nhất thiết còn bằng vậy không?

### Bài 2 — Lỗi sau lượt lặp thứ sáu

```java
static void risky(int[] data) {
    if (data == null || data.length < 6) return;

    for (int i = 0; i < data.length; i++) {
        if (i == 5 && data[i] == 0) {
            System.out.println(1 / data[i]);
        }
    }
}
```

Một công cụ chỉ mở **5 lượt thân vòng**, bắt đầu từ `i = 0`. Nó có thể thấy lỗi qua phương pháp mở vòng thuần túy không? Cho một đầu vào làm lỗi xảy ra. Muốn phân tích đến nhánh chứa lỗi cần ít nhất mấy lượt?

### Bài 3 — Depth limit và đường thực sự khả thi

```java
static int nested(int a, int b) {
    if (a > 0) {
        if (b == 0) {
            return 10 / b;
        }
    }
    return 0;
}
```

PC đến phép chia là gì? Nếu công cụ dừng sau **một quyết định nhánh**, không báo lỗi thì có đủ bằng chứng nói phép chia an toàn không?

### Bài 4 — Phân biệt `UNSAT` với `UNKNOWN`

Một solver trả `UNSAT` cho PC `x > 10 ∧ x < 0`, nhưng trả `UNKNOWN` vì timeout cho một PC khác chứa phép toán trên mảng ký hiệu. Có được loại cả hai đường không? Hãy giải thích.

### Bài 5 — Thay đổi chiến lược tìm kiếm

Một CFG có nhánh trái chứa vòng lặp rất dài và nhánh phải chứa lỗi chia cho `0` sau hai quyết định. Nếu DFS luôn chọn trái và budget ngắn, lỗi có thể không được thấy. Đổi sang BFS có thể cải thiện điều gì? Vì sao vẫn không bảo đảm mọi lỗi sẽ xuất hiện?

### Bài 6 — Lỗi do tràn số bị loại nhầm

```java
static boolean validate(int value) {
    return value + 1 > value;
}
```

Một công cụ sử dụng phép cộng số nguyên toán học và kết luận nhánh trả `false` là `UNSAT`. Kết luận đó có đúng cho `int` Java không? Nêu witness.

### Bài 7 — Khác nhau giữa quét hoàn tất và quét timeout

Hai lượt quét cùng báo `0 findings`. Lượt **A** đã xét hết trạng thái trong phạm vi được đặt và không còn truy vấn chưa giải; lượt **B** kết thúc do global timeout với 200 trạng thái chưa xử lý. Có thể đưa ra cùng một khẳng định an toàn cho cả hai không? Lượt A có chứng minh ứng dụng không có bất kỳ lỗi bảo mật nào không?

### Bài 8 — Điều chỉnh đúng budget

Trong log quét symbolic execution, hầu hết các đường đã được mở đủ sâu nhưng có nhiều truy vấn SMT kết thúc `UNKNOWN` do timeout. Nên tăng `loop_unroll_bound` ngay hay điều tra thời gian và độ khó của solver? Hãy nêu tối thiểu hai số liệu cần ghi để so sánh lượt quét trước và sau điều chỉnh.

### Bài 9 — Taint flow liên thủ tục

```java
import java.sql.Statement;
import java.sql.SQLException;

static void dispatch(Statement s, String input) throws SQLException {
    next(s, input);
}

static void next(Statement s, String input) throws SQLException {
    s.executeQuery("SELECT * FROM users WHERE id = '" + input + "'");
}
```

Giả sử `input` không đáng tin cậy và `s != null`. Nếu analyzer chỉ phân tích nội thủ tục tại `dispatch` và không có summary của `next`, vì sao cảnh báo SQL injection có thể bị bỏ sót? Đó có tự động là lỗi của timeout không?

<details>
<summary>Đáp án và giải thích</summary>

1. Có tối đa `2^6 = 64` tổ hợp nhánh nếu mọi điều kiện độc lập và mọi đường được giữ riêng. State merging có thể giảm số trạng thái lưu trữ; không bắt buộc tồn tại 64 trạng thái sau khi gộp.
2. Với budget 5 lượt, chỉ xét `i = 0,1,2,3,4`, nên chưa tới `i = 5` bằng mở vòng thuần túy. Đầu vào `new int[6]` có mọi phần tử bằng `0` sẽ gặp `ArithmeticException` ở `i = 5`. Cần mở ít nhất **6 lượt thân vòng**, nếu các ngân sách khác không chặn đường và mô hình nhận ra phép chia cho `0`.
3. PC là `a > 0 ∧ b == 0`, thỏa với `a = 1`, `b = 0`. Dừng trước điều kiện thứ hai có thể bỏ sót lỗi; không cảnh báo không chứng minh an toàn.
4. Có thể loại đường thứ nhất nếu PC và mô hình đúng, vì `UNSAT` chứng minh không có nghiệm. Với `UNKNOWN`, chưa biết có nghiệm hay không, nên **không được coi là `UNSAT`**; phải ghi nhận phần chưa kiểm chứng hoặc xử lý theo chính sách bảo thủ.
5. BFS có thể tiếp cận nhánh nông bên phải sớm hơn trong ví dụ này. Nhưng nếu số trạng thái rộng quá lớn hoặc lỗi nằm sâu trong một nhánh, BFS cũng có thể hết budget trước khi phát hiện; thứ tự tìm kiếm không thay cho chứng minh an toàn.
6. Không đúng. Với `value = Integer.MAX_VALUE`, phép cộng `int` wrap-around thành `Integer.MIN_VALUE`, nên kết quả là `false`. Kết luận `UNSAT` do bỏ qua overflow là sai đối với Java.
7. Không thể nói giống nhau. Lượt B rõ ràng còn trạng thái chưa xử lý; lượt A chỉ hoàn tất **trong phạm vi phân tích và mô hình đã chọn**, không chứng minh mọi lỗi bảo mật đều vắng mặt. Những rule không có, môi trường ngoài hoặc mô hình thiếu vẫn có thể gây bỏ sót.
8. Nên điều tra solver timeout và độ phức tạp công thức trước; tăng loop bound có thể làm tải tăng thêm. Có thể ghi **số truy vấn `UNKNOWN`**, **tỷ lệ timeout**, **thời gian solver tổng/cực đại**, **số trạng thái hoàn tất**, **số lỗi mới có witness** và **bộ nhớ đỉnh** để so sánh.
9. Vì đích nhạy cảm `Statement.executeQuery` nằm trong `next`, phân tích không đi vào và không có summary có thể không thấy source đi tới sink. Nguyên nhân là **phạm vi/mô hình liên thủ tục**, không nhất thiết là timeout; tăng thời gian không tự khắc phục nếu call graph và summary thiếu.

</details>

## 14. Bộ câu hỏi khi đọc một báo cáo phân tích tĩnh Java

Trước khi kết luận một cảnh báo đúng/sai hoặc tin rằng một vùng mã an toàn, hãy tự hỏi:

| Câu hỏi kiểm tra | Tại sao cần hỏi? |
| --- | --- |
| **Đường bắt đầu phân tích nằm ở đâu?** | Lỗi có thể chỉ xuất hiện khi gọi từ entry point không được chọn. |
| **Công cụ áp dụng những giới hạn nào?** | Mỗi budget có thể cắt loại đường khác nhau. |
| **Nó đo depth bằng gì?** | Số nhánh, lệnh, bước CFG, lượt loop và tầng gọi không đồng nhất. |
| **Quét kết thúc bình thường hay vì timeout?** | Kết quả chưa hoàn tất không được trình bày như kiểm tra đầy đủ. |
| **Có solver status `UNKNOWN` không?** | Không thể coi truy vấn chưa giải là đã chứng minh an toàn. |
| **Có đích gọi hoặc thư viện chưa mô hình hóa?** | Giới hạn độ sâu khác với thiếu call graph và summary. |
| **Cảnh báo có PC và witness khả thi không?** | Phân biệt lỗi có chứng cứ với đường chỉ còn là khả năng bảo thủ. |
| **Java overflow, null, exception có được xét không?** | Một mô hình ngữ nghĩa sai có thể cắt nhầm đường khả thi. |
| **Chỉ số coverage thuộc loại nào?** | Statement/branch/path coverage cho biết những khía cạnh khác nhau. |
| **Cấu hình IDE/build/CI có nhất quán không?** | Phiên bản JDK, classpath, rule và budget khác dẫn tới báo cáo khác. |

Một cách ghi chú điều tra rõ ràng cho lỗi nghiêm trọng là: **“Đường X có PC Y; bộ giải trả trạng thái Z; witness W đã/ chưa được xác thực; những đường A/B bị cắt do giới hạn K.”** Cách diễn đạt này tốt hơn nhãn chung “scanner clean” khi chưa biết phần nào đã được kiểm tra.

## 15. Kết luận

**Thời gian**, **độ sâu đường đi**, **số lượt mở vòng**, **độ sâu lời gọi**, **số trạng thái** và **timeout solver** là những giới hạn khác nhau. Chúng giúp symbolic execution trở nên khả thi về chi phí, nhưng cũng làm cho **không phát hiện được lỗi** khác xa với **đã chứng minh không có lỗi**. Đường bị cắt vì hết ngân sách không đồng nghĩa đường `UNSAT`; truy vấn `UNKNOWN` cũng không phải kết quả an toàn.

Khi cần tăng khả năng phát hiện, trước tiên hãy xác định **lỗi mục tiêu và nguyên nhân bỏ sót**, rồi xem thứ tự tìm kiếm, giới hạn vòng lặp/lời gọi, mô hình thư viện, độ khó của solver và các cơ hội đơn giản hóa trạng thái. Kết hợp thực thi ký hiệu với CFG, luồng dữ liệu và diễn giải trừu tượng có thể giúp dùng ngân sách hiệu quả hơn, nhưng luôn phải tôn trọng ngữ nghĩa Java. Việc công khai trạng thái phân tích chưa hoàn tất và kiểm chứng witness giúp đánh giá đúng cảnh báo, tránh cả false positive lẫn false negative khi dùng công cụ trong IDE, build và CI.
