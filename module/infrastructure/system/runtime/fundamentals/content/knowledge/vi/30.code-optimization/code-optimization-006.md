# Lan truyền hằng, loại bỏ mã không cần thiết và tối ưu vòng lặp

Chương trình thường thực hiện nhiều phép tính hoặc nhánh điều khiển mà kết quả đã có thể suy ra từ thông tin trước đó. Một giá trị được biết chắc có thể được thay trực tiếp vào biểu thức; một nhánh không thể được chọn có thể bị loại bỏ; một phép tính không tạo ra kết quả quan sát được có thể bị xóa. Trong vòng lặp, phép tính không đổi qua các lần lặp có thể được đưa ra ngoài, còn phép toán lặp lại có thể được thay bằng cách cập nhật đơn giản hơn.

Các kỹ thuật này giúp giảm số phép tính, số nhánh và lượng công việc lặp lại. Chúng thường xuất hiện trong compiler, optimizer của runtime, JIT compiler và một số hệ thống phân tích mã. Tuy nhiên, tối ưu chỉ hợp lệ khi giữ nguyên hành vi mà chương trình được phép quan sát: kết quả, side effect, thứ tự cần thiết, lỗi, đồng bộ và các quy tắc của môi trường thực thi.

Bài học thuộc chương **Tối ưu mã** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các ví dụ dùng pseudocode và biểu diễn trung gian để giải thích nguyên lý, áp dụng cho mã được biên dịch trước, được thông dịch hoặc được JIT tối ưu khi chạy.

## 1. Vì sao có thể tối ưu mà vẫn giữ nguyên hành vi?

Một chương trình có thể mô tả cùng một kết quả bằng nhiều cách. Ví dụ:

```text
quantity = 4
unit_price = 25
total = quantity * unit_price
```

Nếu optimizer biết chắc hai giá trị đầu vào của phép nhân là hằng số, nó có thể tính trước `total = 100`. Chương trình không cần thực hiện phép nhân đó ở mỗi lần chạy.

Tương tự:

```text
enabled = false
if enabled:
    send_notification()
else:
    record_status()
```

Nếu `enabled` chắc chắn luôn là false tại điểm này, nhánh gọi `send_notification()` không thể được thực thi và có thể bị loại khỏi mã đã tối ưu.

Điều kiện quan trọng là phép biến đổi phải bảo toàn semantics: mọi kết quả và side effect được phép quan sát trước và sau tối ưu phải tương đương trong các điều kiện mà optimizer được phép giả định.

## 2. Constant folding và constant propagation

Hai kỹ thuật thường đi cùng nhau nhưng giải quyết hai việc khác nhau:

- **Constant folding (gấp hằng):** tính trước một biểu thức khi các toán hạng đã là hằng số.
- **Constant propagation (lan truyền hằng):** đưa giá trị hằng đã biết tới những vị trí sử dụng biến đó.

Ví dụ ban đầu:

```text
base = 6
factor = 7
product = base * factor
result = product + 1
```

Constant propagation thay các lần dùng `base` và `factor` bằng giá trị đã biết. Constant folding tính `6 * 7` thành `42`, sau đó tính `42 + 1` thành `43`.

Mã sau tối ưu có thể chỉ còn:

```text
result = 43
```

Nếu `result` cũng không được sử dụng và phép gán không có side effect, dead code elimination có thể xóa tiếp.

### 2.1. Constant folding không phải lúc nào cũng hợp lệ

Phép tính chỉ được gấp khi optimizer có thể giữ đúng quy tắc số học và lỗi của môi trường:

- Integer overflow có thể được định nghĩa là wrap, trap hoặc undefined behavior tùy mô hình.
- Phép chia cho 0 có thể gây exception hoặc lỗi.
- Floating-point có NaN, infinity, signed zero và quy tắc làm tròn.
- Phép toán có thể có side effect hoặc đọc trạng thái thay đổi.
- Một biểu thức có thể phụ thuộc vào môi trường, chẳng hạn thời gian hiện tại hoặc giá trị ngẫu nhiên.

Optimizer không được tùy tiện thay phép tính runtime bằng kết quả compile-time nếu điều đó thay đổi hành vi được bảo đảm.

## 3. Lan truyền hằng qua nhiều bước

Constant propagation có thể áp dụng lặp lại để một hằng số đi qua nhiều phép gán:

```text
limit = 8
capacity = limit * 4
half_capacity = capacity / 2
message_size = half_capacity + 3
```

Sau khi lan truyền và gấp hằng:

```text
limit = 8
capacity = 32
half_capacity = 16
message_size = 19
```

Nếu các biến trung gian không còn được dùng, optimizer có thể xóa chúng. Kết quả là ít lệnh hơn và có thể giảm cả register pressure.

### 3.1. Khi biến bị ghi lại

Không thể tiếp tục lan truyền một hằng qua điểm mà biến đã bị gán giá trị khác:

```text
mode = 2
use(mode)       // chắc chắn nhận 2
mode = read_mode()
use(mode)       // không còn biết trước giá trị
```

Giá trị hằng chỉ đúng trong vùng mà optimizer chứng minh được không có phép ghi xen giữa.

### 3.2. Khi các nhánh hợp nhất

Nếu hai nhánh gán cùng một giá trị, biến sau điểm hợp nhất vẫn có thể là hằng:

```text
if condition:
    result = 10
else:
    result = 10

consume(result)
```

Nếu hai nhánh gán khác nhau, optimizer thường không thể xem biến là một hằng duy nhất:

```text
if condition:
    result = 10
else:
    result = 20
```

Ở dạng biểu diễn SSA, điểm hợp nhất có thể dùng một phi node để chọn giá trị từ predecessor tương ứng. Nếu mọi đầu vào của phi node đều là cùng một hằng, nó có thể được thay bằng hằng đó.

## 4. Phân tích luồng dữ liệu để biết giá trị nào là hằng

Optimizer thường xây dựng thông tin về giá trị có thể có tại từng điểm trong chương trình. Một mô hình đơn giản:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Constant(v) | Chứng minh được biến có giá trị hằng v |
| Unknown/Overdefined | Giá trị có thể thay đổi hoặc chưa thể chứng minh là hằng |
| Uninitialized/Undefined in analysis | Chưa có đủ thông tin ở giai đoạn phân tích |

Khi hai luồng điều khiển nhập lại, optimizer kết hợp thông tin từ các nhánh. Chỉ giữ Constant(v) nếu mọi đường đi hợp lệ đều cho cùng giá trị và không có phép ghi/side effect làm thay đổi giả định.

### 4.1. Control-flow graph

Control-flow graph (CFG) biểu diễn các basic block và cạnh có thể chuyển từ block này sang block khác. Constant propagation dùng CFG để biết giá trị có thể đi qua những đường nào.

```mermaid
flowchart TD
    A["Entry: x = 5"] --> B{"condition?"}
    B -->|true| C["y = x + 2"]
    B -->|false| D["y = x + 2"]
    C --> E["Merge"]
    D --> E
    E --> F["use(y)"]
```

Trong ví dụ, cả hai nhánh đều dùng cùng giá trị `x = 5` và gán `y = 7`. Optimizer có thể chứng minh `y` là 7 tại block hợp nhất.

Nếu một nhánh thay đổi `x`, hoặc gọi một hàm có thể sửa trạng thái liên quan qua alias, phân tích phải phản ánh điều đó.

## 5. Propagation có thể làm đơn giản điều kiện và nhánh

Khi điều kiện trở thành hằng, optimizer có thể bỏ nhánh không thể xảy ra:

```text
feature_supported = true

if feature_supported:
    use_fast_path()
else:
    use_compatibility_path()
```

Sau khi biết `feature_supported` luôn true:

```text
use_fast_path()
```

Đây là một dạng **branch simplification** và có thể mở đường cho các tối ưu khác. Nếu nhánh bị bỏ chứa phép tính trung gian không còn cần thiết, dead code elimination có thể xóa chúng.

### 5.1. Điều kiện phụ thuộc cấu hình

Hằng số có thể đến từ:

- Build configuration.
- Feature flag cố định trong một bản triển khai.
- Tham số template/generic đã được specialize.
- Constant argument của một lời gọi đã được inline.
- Guard của JIT dựa trên giả định runtime.

Phải phân biệt hằng số thực sự trong hợp đồng với cấu hình chỉ “thường đúng”. Nếu cấu hình có thể thay đổi mà không rebuild hoặc không có guard, optimizer không được coi nó là hằng vô điều kiện.

## 6. Dead code elimination là gì?

**Dead code elimination (DCE)** loại bỏ lệnh hoặc đoạn mã không thể ảnh hưởng tới kết quả quan sát được của chương trình.

Ví dụ:

```text
temporary = 12 * 5
unused = temporary + 9
answer = 42
return answer
```

Nếu hai phép tính đầu chỉ tạo giá trị không được dùng và không có side effect, optimizer có thể xóa chúng.

### 6.1. Dead value và dead instruction

Một giá trị có thể không được sử dụng nhưng lệnh tạo ra nó chưa chắc xóa được. Ví dụ:

```text
write_to_file(data)
unused_result = 5
return success
```

Biến `unused_result` là dead value, nhưng lời gọi `write_to_file` có side effect và không thể xóa chỉ vì giá trị trả về không được dùng.

Optimizer cần phân biệt:

- Giá trị kết quả không được sử dụng.
- Lệnh không có side effect và không ảnh hưởng hành vi.
- Lệnh có side effect quan sát được.

### 6.2. Unreachable code

Một đoạn mã không thể được thực thi từ entry point theo control-flow graph có thể bị loại:

```text
return result
cleanup_unreachable()
```

Tuy nhiên, cleanup chỉ thực sự unreachable nếu không có cơ chế khác như finally/defer, destructor, exception cleanup hoặc semantics đặc biệt yêu cầu thực thi nó.

## 7. Dead store elimination

**Dead store elimination (DSE)** loại bỏ phép ghi mà giá trị được ghi chắc chắn bị ghi đè trước khi có bất kỳ lần đọc hoặc quan sát hợp lệ nào.

Ví dụ:

```text
status = PENDING
status = COMPLETED
publish(status)
```

Nếu phép gán đầu không có side effect và không thể được quan sát, nó có thể bị xóa.

Nhưng nếu phép ghi đầu là memory-mapped I/O, volatile access, atomic operation hoặc có semantics đồng bộ, nó có thể quan sát được và không được xóa theo quy tắc thông thường.

### 7.1. DCE và DSE khác nhau

| Kỹ thuật | Loại bỏ gì? | Ví dụ |
| --- | --- | --- |
| DCE | Lệnh/kết quả không ảnh hưởng hành vi | Tính một giá trị không bao giờ được dùng |
| DSE | Phép ghi bị ghi đè trước khi được đọc | Ghi biến rồi ghi giá trị khác trước mọi lần đọc |
| Unreachable-code elimination | Block không thể đi tới | Lệnh sau return không có cleanup semantics |

Các kỹ thuật có thể hỗ trợ lẫn nhau: DCE bỏ một phép tính, khiến một phép ghi trở thành dead; DSE bỏ phép ghi, khiến một giá trị upstream không còn được dùng và có thể tiếp tục bị DCE xóa.

## 8. Side effect và giới hạn của việc xóa mã

Optimizer phải giữ lại những thao tác có thể quan sát được hoặc có thể thay đổi hành vi:

- I/O, ghi file, gửi message hoặc network request.
- Ghi vào vùng nhớ dùng chung.
- Atomic/volatile operation theo memory model.
- Gọi hàm có side effect chưa được chứng minh là không có.
- Có thể ném exception hoặc trap theo semantics.
- Tương tác với thiết bị, timer hoặc trạng thái hệ thống.
- Cleanup được yêu cầu bởi language/runtime contract.

Một hàm trả về giá trị không có nghĩa lời gọi hàm đó có thể bị xóa. Ví dụ, hàm có thể ghi log rồi trả về một số; nếu số không được dùng, phần ghi log vẫn là hành vi quan sát được.

### 8.1. Hàm pure và effect analysis

Một hàm pure theo hợp đồng có thể được đánh giá chỉ từ đầu vào và không tạo side effect quan sát được. Nếu optimizer chứng minh lời gọi pure không ảnh hưởng kết quả nào, nó có thể loại bỏ hoặc tính trước.

Không được tự suy ra hàm pure chỉ vì tên hàm giống getter hoặc vì một lần chạy thử không thấy side effect. Cần annotation, metadata, phân tích thân hàm hoặc hợp đồng đáng tin cậy.

### 8.2. Exception và trap

Một phép chia có thể gây lỗi khi mẫu số bằng 0. Nếu xóa phép chia vì kết quả không được dùng, có thể làm mất exception mà chương trình được phép quan sát.

Tương tự, một phép tính có thể trap do overflow hoặc truy cập bộ nhớ không hợp lệ theo mô hình thực thi. Optimizer phải tuân thủ chính xác quy tắc đó.

## 9. Tối ưu vòng lặp: vì sao đặc biệt quan trọng?

Vòng lặp có thể thực hiện cùng một đoạn công việc hàng nghìn hoặc hàng triệu lần. Một phép tính thừa nhỏ trong mỗi iteration có thể tạo chi phí lớn.

Các mục tiêu thường gặp:

- Đưa phép tính không đổi ra ngoài vòng lặp.
- Giảm số phép nhân/chia trong mỗi iteration.
- Loại bỏ nhánh hoặc kiểm tra lặp lại khi có thể chứng minh an toàn.
- Giảm số lần load/store.
- Tận dụng vectorization hoặc unrolling nếu phù hợp.

Tối ưu vòng lặp cần thận trọng vì thay đổi thứ tự phép tính có thể ảnh hưởng kết quả, đặc biệt với floating-point, overflow, aliasing, exception và đồng bộ.

## 10. Loop-invariant code motion

**Loop-invariant code motion (LICM)** đưa phép tính không thay đổi giữa các iteration ra ngoài vòng lặp, nếu việc di chuyển không làm thay đổi semantics.

Ví dụ ban đầu:

```text
for i from 0 to count - 1:
    scale = width * height
    output[i] = input[i] * scale
```

Nếu `width` và `height` không thay đổi trong vòng lặp, phép nhân có thể đưa ra trước:

```text
scale = width * height
for i from 0 to count - 1:
    output[i] = input[i] * scale
```

Phép nhân chỉ thực hiện một lần thay vì mỗi iteration.

### 10.1. Điều kiện để hoist an toàn

Optimizer cần chứng minh:

- Toán hạng không bị thay đổi trong vòng lặp.
- Không có alias hoặc callback làm thay đổi dữ liệu liên quan.
- Phép tính không có side effect.
- Việc thực hiện sớm không tạo exception/trap ở trường hợp trước đây chưa chạy tới phép tính.
- Kết quả có cùng semantics về overflow, floating-point và thứ tự cần thiết.

Ví dụ, đưa một phép truy cập có thể fault ra trước vòng lặp có thể làm chương trình lỗi ngay cả khi vòng lặp vốn không chạy iteration nào. Optimizer phải bảo toàn điều kiện thực thi hoặc dùng guard thích hợp.

### 10.2. Hoist có thể giảm nhưng cũng có thể tăng chi phí

Nếu vòng lặp chạy 0 lần, tính biểu thức trước vòng lặp có thể tạo công việc mới. Nếu biểu thức có chi phí register/memory đáng kể, giữ nó trong một nhánh hiếm có thể tốt hơn. Optimizer có thể cân nhắc profile và khả năng thực thi thực tế.

## 11. Induction variable và strength reduction

**Induction variable** là biến thay đổi theo quy luật lặp, thường tăng hoặc giảm một lượng cố định mỗi iteration.

Ví dụ:

```text
for i from 0 to count - 1:
    address = base + i * element_size
    process(address)
```

Biểu thức `i * element_size` thay đổi tuyến tính. Optimizer có thể duy trì địa chỉ bằng cách cộng thêm stride mỗi vòng:

```text
address = base
for i from 0 to count - 1:
    process(address)
    address = address + element_size
```

Đây là một dạng **strength reduction**: thay phép toán có chi phí cao hơn bằng phép toán đơn giản hơn, nếu chi phí thực tế trên kiến trúc mục tiêu phù hợp.

### 11.1. Induction variable phụ

Nếu vòng lặp dùng cả `i` và `2*i`, optimizer có thể tạo một biến phụ tăng 2 mỗi iteration:

```text
double_i = 0
for i from 0 to count - 1:
    use(double_i)
    double_i = double_i + 2
```

Điều này có thể tránh phép nhân trong thân vòng lặp. Nhưng compiler hiện đại có thể đã tối ưu phép nhân thành addressing mode hoặc instruction hiệu quả, nên cần đo trên kiến trúc thực tế.

### 11.2. Tràn số và điều kiện kết thúc

Biến induction có thể tràn. Nếu phép cộng bị wrap, trap hoặc có semantics đặc biệt, thay đổi biểu diễn có thể làm điều kiện kết thúc khác đi. Ví dụ thay phép so sánh bằng phép đếm ngược chỉ hợp lệ khi miền giá trị và overflow behavior được bảo toàn.

## 12. Loop unrolling và vectorization

Hai kỹ thuật liên quan có thể giảm overhead của vòng lặp:

- **Loop unrolling:** nhân bản thân vòng lặp để xử lý nhiều phần tử trong mỗi iteration.
- **Vectorization:** thực hiện cùng phép toán trên nhiều phần tử bằng vector/SIMD instruction hoặc cơ chế tương đương.

Ví dụ unrolling khái niệm:

```text
for i from 0 to n - 1:
    sum += values[i]
```

Có thể chuyển thành nhóm bốn phần tử mỗi iteration, sau đó xử lý phần dư. Việc này giảm số lần kiểm tra điều kiện và cập nhật index, nhưng tăng kích thước mã.

### 12.1. Vectorization cần điều kiện

Optimizer cần xác định các iteration có thể thực hiện song song mà không tạo dependency sai:

- Không có phụ thuộc read-after-write giữa phần tử.
- Không có alias gây ghi đè dữ liệu iteration khác.
- Alignment và tail handling được xử lý đúng.
- Thứ tự phép tính có thể thay đổi mà vẫn hợp lệ.
- Side effect và exception giữ đúng semantics.

Floating-point reduction có thể cho kết quả hơi khác khi thứ tự cộng thay đổi do rounding. Một số môi trường chỉ cho phép vectorize khi bật chế độ toán học nới lỏng hoặc khi chứng minh được tính tương đương theo hợp đồng.

### 12.2. Unrolling có trade-off

Unrolling có thể:

- Giảm branch/loop-control overhead.
- Tăng instruction-level parallelism.
- Tăng kích thước mã.
- Tăng register pressure.
- Làm instruction cache kém hiệu quả.

Unroll factor lớn hơn không đồng nghĩa nhanh hơn.

## 13. Bounds-check elimination và kiểm tra lặp lại

Một vòng lặp truy cập mảng có thể thực hiện kiểm tra giới hạn ở mỗi iteration:

```text
for i from 0 to count - 1:
    output[i] = input[i] + offset
```

Nếu optimizer chứng minh:

- `count` không vượt capacity của cả hai buffer.
- Index bắt đầu và tăng đúng.
- Không có thay đổi length/capacity trong vòng lặp.
- Không có overflow khi tính offset.

nó có thể loại bỏ hoặc gộp một số bounds check lặp lại.

Đây là tối ưu quan trọng trong runtime có kiểm tra an toàn bộ nhớ. Tuy nhiên, kiểm tra chỉ được bỏ khi chứng minh được mọi truy cập vẫn trong phạm vi hợp lệ; không được đánh đổi memory safety để lấy tốc độ.

## 14. Dead code elimination bên trong vòng lặp

Constant propagation có thể làm một nhánh trong vòng lặp trở thành bất khả thi:

```text
for i from 0 to count - 1:
    debug_enabled = false
    if debug_enabled:
        format_large_debug_message(i)
    process_item(i)
```

Optimizer có thể bỏ nhánh debug và các phép tính chỉ phục vụ nhánh đó. Điều này giảm công việc mỗi iteration.

Một phép tính không được dùng trong vòng lặp cũng có thể bị xóa. Tuy nhiên, I/O, atomic operation, volatile access hoặc lời gọi có side effect không được xóa chỉ vì giá trị trả về không được dùng.

## 15. Các tối ưu tương tác và lặp tới điểm cố định

Constant propagation, constant folding, branch simplification và DCE thường mở đường cho nhau:

1. Lan truyền hằng làm điều kiện trở thành true/false.
2. Loại bỏ nhánh không thể chạy.
3. DCE xóa các giá trị chỉ phục vụ nhánh bị loại.
4. Một số phép tính còn lại trở thành hằng.
5. Constant folding đơn giản hóa tiếp.
6. Vòng lặp có thể được phân tích lại với state nhỏ hơn.

Optimizer thường chạy nhiều pass hoặc lặp phân tích tới khi không còn thay đổi đáng kể (fixed point), trong giới hạn chi phí và thời gian biên dịch.

```mermaid
flowchart TD
    A["Phân tích control/data flow"] --> B["Constant propagation"]
    B --> C["Constant folding"]
    C --> D["Simplify branches"]
    D --> E["Dead code / dead store elimination"]
    E --> F["Loop optimizations"]
    F --> G{"Còn cơ hội tối ưu?"}
    G -->|Có| A
    G -->|Không| H["Sinh mã hoặc thực thi mã đã tối ưu"]
```

Không phải compiler nào cũng dùng đúng thứ tự hoặc tên pass như sơ đồ. Đây là mô hình khái niệm về sự tương tác giữa các phép biến đổi.

## 16. Alias analysis và dữ liệu có thể bị thay đổi gián tiếp

Optimizer chỉ có thể lan truyền hằng hoặc hoist phép tính nếu biết dữ liệu không bị thay đổi qua đường khác.

Ví dụ:

```text
settings.limit = 100
call_unknown_function(settings)
use(settings.limit)
```

Nếu hàm được gọi có thể nhận pointer/reference tới `settings` và sửa field `limit`, optimizer không thể mặc định giá trị sau lời gọi vẫn là 100.

**Alias analysis** giúp xác định hai pointer/reference có thể trỏ tới cùng vùng nhớ hay không. Khi không chứng minh được chúng độc lập, optimizer phải bảo thủ.

Các nguồn làm thay đổi gián tiếp:

- Pointer/reference alias.
- Callback hoặc plugin.
- Shared memory.
- Thread khác.
- Signal handler.
- Native library hoặc device.
- I/O memory-mapped.

## 17. Concurrency, volatile và atomic

Trong chương trình đồng thời, một biến có thể được thread khác cập nhật. Nếu memory model cho phép thread hiện tại quan sát cập nhật đó, optimizer không được coi giá trị là hằng qua các lần đọc mà không có đồng bộ hợp lệ.

### 17.1. Volatile

Một số mô hình dùng volatile để quy định cách compiler phải giữ lại các lần truy cập tới một vùng nhớ đặc biệt. Volatile không phải cơ chế đồng bộ đầy đủ cho mọi thread và không thay thế atomic/mutex.

### 17.2. Atomic

Atomic operation có semantics về tính nguyên tử và ordering. Optimizer phải giữ các bảo đảm này; không được xóa, gộp hoặc đổi thứ tự atomic operation trái với memory model.

### 17.3. Data race

Nếu chương trình có data race theo mô hình thực thi, hành vi có thể không được bảo đảm. Optimizer có thể dựa trên giả định rằng chương trình tuân thủ memory model. Cách sửa là đồng bộ dữ liệu đúng, không phải tắt tùy tiện tối ưu.

## 18. JIT optimization và runtime specialization

JIT compiler có thể quan sát kiểu dữ liệu, nhánh thường chạy hoặc hình dạng object trong lúc chương trình thực thi rồi tạo mã chuyên biệt.

Ví dụ:

- Một lời gọi thường xuyên nhận cùng loại dữ liệu.
- Một nhánh gần như luôn được chọn.
- Một hàm được gọi với một số giá trị hằng.
- Một object layout ổn định trong một vùng thực thi.

JIT có thể inline hàm, propagate giá trị, loại nhánh hoặc tối ưu vòng lặp dựa trên giả định đó.

### 18.1. Guard và deoptimization

Giả định runtime có thể thay đổi. JIT thường đặt guard để kiểm tra điều kiện còn đúng không. Nếu guard thất bại, runtime có thể chuyển sang mã tổng quát hơn hoặc deoptimize về trạng thái thực thi có thể tiếp tục.

Không nên nhầm profile “thường đúng” với hằng số bất biến. Tối ưu dựa trên profile cần guard hoặc cơ chế invalidation phù hợp.

### 18.2. Warm-up và hiệu năng quan sát được

Trong JIT runtime, thời gian đầu có thể bao gồm interpreter, profiling và compilation. Benchmark quá ngắn có thể đo chủ yếu warm-up thay vì hiệu năng ổn định. Cần đo cả startup và steady-state nếu cả hai đều quan trọng với workload.

## 19. Chi phí của tối ưu và khi nào không nên áp dụng

Tối ưu có thể giảm số lệnh nhưng cũng tạo trade-off:

- Unrolling làm tăng code size.
- Hoist có thể tính biểu thức ngay cả khi vòng lặp không chạy.
- Vectorization có thể thay đổi thứ tự floating-point.
- Specialization tăng số phiên bản mã và chi phí compile.
- Inline quá mức làm tăng instruction cache pressure.
- Phân tích alias phức tạp làm tăng compile time.

Không nên tối ưu chỉ dựa trên cảm giác. Hãy đo workload đại diện và xác định bottleneck trước.

## 20. Ví dụ xuyên suốt: tối ưu vòng lặp xử lý bản ghi

Mã ban đầu:

```text
function process_records(records, count, width, height):
    total = 0
    for i from 0 to count - 1:
        scale = width * height
        mode = 1
        if mode == 1:
            value = records[i] * scale
        else:
            value = fallback_transform(records[i])
        total = total + value
    return total
```

Optimizer có thể suy ra:

- `width * height` không đổi trong vòng lặp nếu các giá trị không bị sửa qua alias.
- `mode == 1` luôn true.
- Nhánh fallback không thể chạy.
- `mode` và `scale` không cần được tính lại mỗi iteration.

Dạng đơn giản hóa:

```text
function process_records(records, count, width, height):
    scale = width * height
    total = 0
    for i from 0 to count - 1:
        value = records[i] * scale
        total = total + value
    return total
```

Optimizer tiếp theo có thể xem xét strength reduction, bounds-check elimination hoặc vectorization nếu semantics, aliasing, alignment và target architecture cho phép.

Không thể tự động bỏ kiểm tra giới hạn hay thay đổi thứ tự cộng nếu điều đó làm thay đổi hành vi được bảo đảm. Ví dụ, floating-point accumulation có thể cho kết quả khác nếu vectorize và cộng theo nhóm.

## 21. Kiểm chứng tính đúng đắn và hiệu năng

Sau khi thay đổi thuật toán hoặc bật/tắt một pass tối ưu, cần kiểm tra hai mặt:

### 21.1. Correctness

- So sánh kết quả trước và sau trên dữ liệu đại diện.
- Kiểm tra biên: rỗng, một phần tử, giá trị cực đại/cực tiểu.
- Kiểm tra overflow, NaN, infinity và signed zero nếu có.
- Kiểm tra exception/trap và side effect.
- Kiểm tra concurrency, atomic và volatile contract.
- Kiểm tra alias, callback và plugin.
- Kiểm tra đường chạy 0 iteration và nhánh hiếm.

### 21.2. Performance

- Đo workload thực tế, không chỉ microbenchmark đơn lẻ.
- Tách compile time, warm-up và steady-state khi dùng JIT.
- Đo CPU cycles/time, throughput, latency và allocation.
- Theo dõi code size, cache miss và register pressure khi liên quan.
- Chạy nhiều lần và kiểm soát noise của hệ thống.
- So sánh cùng compiler/runtime version và cấu hình.

Một tối ưu hợp lệ nhưng không cải thiện workload thực tế có thể không đáng giữ nếu nó làm mã hoặc build pipeline phức tạp hơn.

## 22. Đo lường và chẩn đoán

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Instructions/operations per iteration | Số thao tác trong mỗi vòng lặp |
| Branch count/misprediction | Số nhánh và nhánh dự đoán sai |
| Loop trip count | Số iteration thực tế |
| CPU time/cycles | Chi phí thực thi |
| Memory loads/stores | Lượng truy cập bộ nhớ |
| Allocation count/bytes | Chi phí cấp phát liên quan |
| Code size | Kích thước mã sau tối ưu |
| Vectorization report | Vòng lặp nào được vectorize hoặc vì sao không |
| JIT compilation/deoptimization count | Chi phí chuyên biệt hóa runtime |
| Compile time | Chi phí phân tích và tối ưu |
| Cache miss/register pressure | Tác động tới kiến trúc thực thi |

### 22.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Mã có nhiều phép tính lặp lại | Hằng chưa được propagate hoặc loop invariant chưa được nhận diện | Xem IR/optimization report |
| Nhánh không cần vẫn còn | Điều kiện không chứng minh được là hằng | Kiểm tra alias, input và control flow |
| Kết quả sai sau tối ưu | Overflow, floating-point hoặc side effect semantics bị thay đổi | Kiểm tra phép biến đổi và memory model |
| Vòng lặp nhanh hơn nhưng binary lớn | Unrolling hoặc inlining quá mức | Đo code size và instruction cache |
| JIT nhanh sau một lúc nhưng startup chậm | Profiling/compilation warm-up | Đo startup và steady-state riêng |
| Loop không vectorize | Dependency, alias, alignment hoặc tail condition | Xem vectorization diagnostics |
| DCE bỏ nhầm hành vi | Effect analysis hoặc annotation pure sai | Audit side effects và call contracts |
| Kết quả không ổn định giữa build | Profile/configuration hoặc optimization flags khác | So sánh compiler/runtime version và flags |

### 22.2. Quy trình điều tra

1. Đo và xác định vòng lặp hoặc biểu thức thực sự tốn thời gian.
2. Kiểm tra mã trung gian hoặc optimization report nếu công cụ hỗ trợ.
3. Xác định hằng số, phép ghi và alias tại điểm cần tối ưu.
4. Kiểm tra side effect, exception, volatile và atomic semantics.
5. So sánh mã trước/sau tối ưu.
6. Kiểm thử biên và các nhánh hiếm.
7. Benchmark trên workload và kiến trúc triển khai.
8. Giữ tối ưu khi correctness được bảo toàn và lợi ích đo được có ý nghĩa.

## 23. Các nguyên tắc thiết kế an toàn

- **Tách folding và propagation:** một kỹ thuật tính trước biểu thức, kỹ thuật kia đưa giá trị hằng tới nơi sử dụng.
- **Chỉ propagate khi chứng minh được:** xem xét mọi nhánh, phép ghi và alias.
- **Giữ side effect:** không xóa I/O, atomic, volatile hoặc lời gọi chưa chứng minh pure.
- **Bảo toàn lỗi:** xét exception, trap, overflow và điều kiện thực thi khi hoist.
- **Tối ưu vòng lặp theo dependency:** kiểm tra read/write giữa các iteration.
- **Không giả định profile là hằng:** dùng guard/invalidation khi JIT specialize.
- **Tôn trọng memory model:** không thay đổi đồng bộ hoặc thứ tự atomic trái hợp đồng.
- **Đo trước và sau:** tránh tối ưu không cải thiện workload.
- **Kiểm thử đường biên:** gồm zero iteration, dữ liệu rỗng và giá trị cực trị.
- **Cân nhắc code size:** unrolling và inlining có thể làm cache kém hiệu quả.

## 24. Những nhầm lẫn thường gặp

**“Constant folding và constant propagation là một.”** Không đúng. Folding tính trước biểu thức hằng; propagation đưa giá trị hằng tới các điểm sử dụng.

**“Biến không được đọc ở cuối hàm thì mọi phép gán tới nó đều xóa được.”** Không đúng. Phép ghi có thể có side effect hoặc được quan sát qua alias/shared memory.

**“Hàm trả về giá trị không dùng thì có thể xóa lời gọi.”** Không đúng nếu lời gọi có I/O, ghi log, exception, đồng bộ hoặc side effect khác.

**“Đưa mọi phép tính ra ngoài vòng lặp luôn nhanh hơn.”** Không đúng nếu phép tính vốn chỉ chạy khi loop có iteration, có thể trap hoặc làm tăng register pressure.

**“Strength reduction luôn nhanh hơn phép nhân.”** Không nhất thiết. Kiến trúc có thể có instruction nhân hoặc addressing mode rất hiệu quả.

**“Unroll nhiều hơn luôn tăng tốc.”** Không đúng. Code size và register pressure có thể làm hiệu năng giảm.

**“Vectorization luôn giữ kết quả số học giống hệt.”** Không phải lúc nào cũng vậy, đặc biệt với floating-point reduction và quy tắc rounding.

**“Volatile thay thế atomic.”** Không đúng. Volatile và atomic có semantics khác nhau.

**“JIT đã tối ưu thì không cần guard.”** Không đúng nếu tối ưu dựa trên giả định runtime có thể thay đổi.

## 25. Tự kiểm tra

**Câu 1.** Constant folding khác constant propagation thế nào?

**Trả lời:** Folding tính trước biểu thức khi toán hạng đã là hằng; propagation thay biến bằng giá trị hằng đã biết tại các điểm sử dụng.

**Câu 2.** Vì sao một nhánh có thể được loại sau constant propagation?

**Trả lời:** Khi điều kiện được chứng minh luôn true hoặc false, một nhánh không thể được chọn và có thể trở thành unreachable.

**Câu 3.** Dead code elimination có được xóa lời gọi ghi file nếu giá trị trả về không dùng không?

**Trả lời:** Không, vì ghi file là side effect có thể quan sát được.

**Câu 4.** Dead store elimination loại bỏ trường hợp nào?

**Trả lời:** Phép ghi mà giá trị bị ghi đè trước mọi lần đọc/quan sát hợp lệ và bản thân phép ghi không có side effect cần giữ.

**Câu 5.** Loop-invariant code motion làm gì?

**Trả lời:** Đưa phép tính không thay đổi qua các iteration ra ngoài vòng lặp khi việc di chuyển bảo toàn semantics.

**Câu 6.** Strength reduction có thể thay đổi biểu thức nào?

**Trả lời:** Có thể thay phép tính lặp như `base + i * stride` bằng địa chỉ bắt đầu và cập nhật cộng stride mỗi iteration, nếu overflow và semantics được bảo toàn.

**Câu 7.** Vì sao optimizer phải phân tích alias?

**Trả lời:** Một lời gọi hoặc pointer khác có thể thay đổi dữ liệu mà optimizer tưởng là không đổi; alias analysis giúp xác định khi nào giả định đó an toàn.

**Câu 8.** Vì sao JIT cần guard khi chuyên biệt hóa?

**Trả lời:** Vì giả định dựa trên profile/type/runtime state có thể thay đổi. Guard phát hiện khi giả định không còn đúng để runtime chuyển sang đường thực thi an toàn.

**Câu 9.** Vì sao vectorization có thể làm kết quả floating-point khác?

**Trả lời:** Vectorization có thể thay đổi thứ tự hoặc cách nhóm phép cộng, trong khi floating-point có rounding và không có tính kết hợp tuyệt đối.

**Ghi nhớ:** Constant propagation đưa giá trị đã biết tới nơi sử dụng; constant folding tính trước biểu thức; branch simplification và dead code elimination loại phần công việc không thể ảnh hưởng hành vi. Trong vòng lặp, loop-invariant code motion, induction-variable optimization và strength reduction giảm công việc lặp lại; unrolling và vectorization có thể tăng throughput khi dependency cho phép. Mọi biến đổi phải giữ side effect, exception, overflow, aliasing và memory-model semantics. Với JIT, giả định dựa trên runtime state cần guard và đường deoptimization. Hãy đo workload thực tế và kiểm chứng kết quả trước khi kết luận một tối ưu có ích trong runtime của chương trình và phần mềm nói chung.
