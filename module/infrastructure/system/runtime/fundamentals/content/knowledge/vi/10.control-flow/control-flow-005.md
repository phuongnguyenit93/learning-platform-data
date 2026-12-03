# Chuỗi lời gọi và cách hình thành ngăn xếp thực thi

## 1. Vì sao một chương trình cần ngăn xếp thực thi?

Một chương trình thường không thực hiện toàn bộ công việc trong một khối lệnh duy nhất. Một thao tác xử lý đơn hàng có thể gọi hàm kiểm tra dữ liệu, hàm tính giá, hàm áp dụng khuyến mãi, rồi gọi hàm ghi kết quả. Mỗi lời gọi có thể tiếp tục gọi những hàm khác. Khi một hàm kết thúc, chương trình phải biết **quay lại đâu**, tiếp tục từ bước nào và khôi phục những dữ liệu nào của lời gọi trước.

Runtime cần một cơ chế ghi nhớ trạng thái của các lời gọi đang hoạt động. Một mô hình phổ biến là **ngăn xếp thực thi (execution stack hoặc call stack)**. Mỗi lần một thủ tục/hàm được gọi, hệ thống tạo một vùng thông tin mô tả lần gọi đó; khi hàm trả về, vùng thông tin tương ứng được kết thúc và quyền điều khiển trở lại nơi gọi.

Bài học thuộc chương **Điều khiển thực thi** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Trong phạm vi này, runtime là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Ngăn xếp thực thi có thể được hiện thực bởi CPU và quy ước gọi hàm, bởi máy ảo/bộ thông dịch, hoặc bởi một mô hình thực thi khác.

**Ý chính:** chuỗi lời gọi mô tả đường đi của quyền điều khiển giữa các hàm; call stack lưu trạng thái của những lời gọi chưa hoàn tất để hệ thống có thể tiếp tục đúng vị trí sau mỗi lần trả về.

## 2. Chuỗi lời gọi là gì?

**Chuỗi lời gọi (call chain)** là chuỗi quan hệ gọi lồng nhau đang dẫn tới vị trí thực thi hiện tại. Nếu hàm A gọi B, B gọi C và C đang chạy, call chain hiện tại là:

```text
A() → B() → C()
                  ^
                  đang thực thi
```

Khi C trả về, quyền điều khiển trở lại B tại vị trí sau lời gọi C. Khi B trả về, quyền điều khiển trở lại A. Chuỗi lời gọi thay đổi theo thời gian khi chương trình đi sâu hơn hoặc quay lên các lời gọi trước.

### Ví dụ nghiệp vụ

```text
handle_order(order)
    └─ validate_order(order)
         └─ validate_address(order.address)
    └─ calculate_total(order)
         └─ apply_discount(order)
              └─ lookup_discount_rule(order.customer)
```

Đây là sơ đồ cấu trúc lời gọi có thể có. Tại một thời điểm cụ thể, chương trình chỉ đang ở một nhánh thực thi của luồng điều khiển đó; các hàm đã gọi nhưng chưa kết thúc vẫn là những lời gọi đang hoạt động.

Call chain thường được dùng để trả lời:

- Hàm nào đã dẫn tới vị trí hiện tại?
- Vì sao một hàm được gọi?
- Khi hàm hiện tại trả về, chương trình sẽ tiếp tục ở đâu?
- Lỗi hoặc ngoại lệ đã đi qua những hàm nào?

## 3. Call stack là cấu trúc lưu trạng thái lời gọi

**Call stack (ngăn xếp lời gọi)** là cấu trúc dữ liệu theo nguyên tắc **vào sau, ra trước (LIFO — Last In, First Out)**. Lời gọi mới nhất thường nằm ở đỉnh ngăn xếp; khi lời gọi đó kết thúc, trạng thái của nó được loại bỏ trước, rồi hệ thống tiếp tục với lời gọi đã gọi nó.

Giả sử A gọi B, B gọi C:

```text
Đáy stack
┌─────────────────────┐
│ Frame của A         │  ← lời gọi cũ hơn
├─────────────────────┤
│ Frame của B         │
├─────────────────────┤
│ Frame của C         │  ← đỉnh stack, lời gọi mới nhất
└─────────────────────┘
Đỉnh stack
```

Hình minh họa thứ tự logic. Trên nhiều kiến trúc, stack vật lý có thể phát triển theo địa chỉ thấp dần; vì vậy «đỉnh» không đồng nghĩa với địa chỉ cao hơn. Điều quan trọng là thứ tự push/pop theo mô hình ngăn xếp.

### Vì sao LIFO phù hợp với lời gọi lồng nhau?

Nếu A gọi B và B gọi C, C phải hoàn tất trước khi B có thể tiếp tục tại vị trí sau lời gọi C; B phải hoàn tất trước khi A tiếp tục tại vị trí sau lời gọi B. Quan hệ lồng nhau này tự nhiên phù hợp với LIFO.

Call stack thường được tổ chức riêng cho từng **luồng thực thi (thread)**. Mỗi thread có chuỗi lời gọi riêng; nhiều thread trong cùng một process có thể cùng thực thi mã nhưng không mặc nhiên dùng chung call stack. Một số runtime có stack riêng cho coroutine, fiber hoặc tác vụ nhẹ.

## 4. Stack frame / activation record là gì?

Mỗi lần một hàm hoặc thủ tục được kích hoạt, runtime có thể tạo một vùng thông tin gọi là **stack frame** hoặc **activation record (bản ghi kích hoạt)**. Frame lưu những dữ liệu cần để lời gọi hoạt động và kết thúc đúng cách.

Một frame có thể chứa:

| Thành phần | Vai trò |
| --- | --- |
| **Địa chỉ/điểm tiếp tục (return address)** | Xác định vị trí cần tiếp tục trong bên gọi sau khi hàm trả về |
| **Tham số hoặc tham chiếu tới tham số** | Dữ liệu đầu vào của lần gọi |
| **Biến cục bộ** | Trạng thái riêng của lần gọi hiện tại |
| **Thanh ghi được lưu (saved registers)** | Khôi phục trạng thái thanh ghi theo quy ước gọi hàm |
| **Thông tin frame trước (frame/base pointer hoặc liên kết tương đương)** | Hỗ trợ định vị frame trước và truy vết stack nếu cơ chế sử dụng |
| **Giá trị tạm và vùng spill** | Lưu giá trị trung gian hoặc thanh ghi không đủ để chứa mọi dữ liệu cần thiết |
| **Thông tin xử lý ngoại lệ/stack map** | Hỗ trợ unwind, debug, GC hoặc các cơ chế runtime khi cần |

Không phải frame nào cũng có đủ tất cả thành phần này. Một số tham số được truyền qua thanh ghi; một số biến được giữ hoàn toàn trong thanh ghi; trình biên dịch có thể loại bỏ frame riêng hoặc tái sử dụng vùng nhớ. **Stack frame là mô hình logic của một lần kích hoạt**, còn bố cục vật lý phụ thuộc ABI, compiler, CPU và runtime.

### Hình dung một frame khái niệm

```text
┌────────────────────────────────┐
│ Tham số / dữ liệu đầu vào       │
├────────────────────────────────┤
│ Địa chỉ trả về / điểm tiếp tục  │
├────────────────────────────────┤
│ Trạng thái frame trước          │
├────────────────────────────────┤
│ Biến cục bộ                     │
├────────────────────────────────┤
│ Giá trị tạm / vùng spill        │
└────────────────────────────────┘
      Một activation record
```

Đây không phải layout chuẩn cho mọi nền tảng. Một số ABI đặt địa chỉ trả về trong thanh ghi liên kết; một số frame không có frame pointer; tham số có thể nằm trong thanh ghi hoặc vùng stack tùy số lượng và loại dữ liệu.

## 5. Frame hình thành như thế nào khi gọi hàm?

Ở mức khái quát, một lần gọi hàm có thể diễn ra theo các bước:

1. **Chuẩn bị đối số:** bên gọi đánh giá giá trị đầu vào và đặt chúng theo quy ước gọi hàm.
2. **Chuyển điều khiển:** chỉ thị gọi hoặc cơ chế tương đương chuyển quyền thực thi tới hàm được gọi, đồng thời lưu điểm quay về theo cách nền tảng quy định.
3. **Thiết lập frame:** hàm được gọi tạo vùng trạng thái cần thiết, lưu những thanh ghi phải bảo toàn và dành chỗ cho biến cục bộ/giá trị tạm nếu cần.
4. **Thực thi thân hàm:** mã đọc tham số, cập nhật biến, gọi hàm con hoặc thực hiện các thao tác khác.
5. **Chuẩn bị kết quả:** kết quả được đặt theo quy ước trả về; các tài nguyên cục bộ được xử lý theo quy tắc runtime.
6. **Kết thúc frame:** khôi phục trạng thái cần thiết, bỏ frame hiện tại và chuyển điều khiển về điểm tiếp tục của bên gọi.

```mermaid
sequenceDiagram
    participant Caller as Hàm gọi
    participant Stack as Call stack
    participant Callee as Hàm được gọi
    Caller->>Caller: Chuẩn bị đối số
    Caller->>Stack: Lưu điểm tiếp tục / trạng thái cần thiết
    Caller->>Callee: Chuyển điều khiển
    Callee->>Stack: Thiết lập frame của lần gọi
    Callee->>Callee: Thực thi thân hàm
    Callee->>Stack: Kết thúc frame, khôi phục trạng thái
    Callee-->>Caller: Trả kết quả / tiếp tục tại return point
```

Sơ đồ thể hiện ý tưởng, không mô tả chính xác từng chỉ thị máy. Một số bước có thể được gộp, tối ưu hoặc thực hiện bởi máy ảo thay vì CPU trực tiếp.

## 6. Ví dụ theo dõi stack qua các lời gọi

Giả sử chương trình có cấu trúc:

```text
function A():
    x = 10
    B(x)
    continue_A()

function B(value):
    y = value + 5
    C(y)
    continue_B()

function C(value):
    z = value * 2
    return z
```

Đây là pseudocode minh họa, không gắn với ngôn ngữ cụ thể.

### Khi A đang chạy

```text
Top → [Frame A: x = 10]
```

### Khi A gọi B

```text
Top → [Frame B: value = 10, y = 15]
       [Frame A: x = 10, return point sau B()]
```

### Khi B gọi C

```text
Top → [Frame C: value = 15, z = 30]
       [Frame B: value = 10, y = 15, return point sau C()]
       [Frame A: x = 10, return point sau B()]
```

### Khi C trả về

Frame C được kết thúc; kết quả 30 được chuyển cho B. B tiếp tục từ vị trí sau lời gọi C, sau đó có thể trả về A. Khi B kết thúc, frame B được bỏ và A tiếp tục từ vị trí sau lời gọi B.

Điều đáng chú ý là biến `x` của A vẫn cần được giữ trong khi B và C đang chạy. Mỗi lời gọi có trạng thái riêng; frame của hàm con không thay thế trạng thái của hàm cha.

## 7. Quy ước gọi hàm (calling convention)

Để bên gọi và bên được gọi hiểu nhau, nền tảng cần một **quy ước gọi hàm (calling convention)**. Quy ước này xác định cách truyền tham số, trả kết quả và bảo toàn trạng thái máy.

Một calling convention thường quy định:

- Tham số nào truyền qua thanh ghi, tham số nào đặt trên stack.
- Giá trị trả về nằm ở đâu.
- Thanh ghi nào bên gọi phải tự lưu (*caller-saved*) và thanh ghi nào bên được gọi phải bảo toàn (*callee-saved*).
- Cách căn chỉnh stack (stack alignment).
- Ai chịu trách nhiệm thu hồi vùng đối số trên stack, nếu có.
- Cách truyền giá trị đặc biệt như cấu trúc lớn, tham chiếu hoặc dữ liệu vector.

Nếu hai thành phần được biên dịch theo những quy ước không tương thích, lời gọi có thể đọc nhầm tham số, khôi phục sai thanh ghi hoặc diễn giải kết quả sai. Đây là một trong những lý do ABI quan trọng khi liên kết thư viện hoặc gọi mã được tạo bởi công cụ khác nhau.

### Caller-saved và callee-saved

Giả sử hàm A đang giữ một giá trị trong thanh ghi, rồi gọi B. Nếu B có quyền ghi đè thanh ghi đó, A phải lưu giá trị trước lời gọi nếu còn cần dùng sau đó. Đây là ý tưởng **caller-saved**. Với thanh ghi **callee-saved**, B có trách nhiệm giữ nguyên giá trị mà A đã có trước khi B bắt đầu.

Tên và số lượng thanh ghi thuộc từng nhóm phụ thuộc ABI. Không nên giả định một thanh ghi cụ thể luôn thuộc cùng nhóm trên mọi CPU.

## 8. Frame pointer, stack pointer và địa chỉ trả về

Trong một số cách triển khai, CPU hoặc quy ước gọi hàm dùng các thanh ghi đặc biệt để quản lý stack:

- **Stack pointer (SP):** trỏ tới vị trí đỉnh stack hiện tại hoặc vùng stack đang được sử dụng theo quy ước nền tảng.
- **Frame pointer (FP/BP):** có thể làm mốc ổn định để truy cập tham số/biến trong frame và lần theo frame trước.
- **Return address:** điểm mã mà bên gọi sẽ tiếp tục sau khi hàm được gọi kết thúc.

Compiler có thể bỏ frame pointer để dùng thanh ghi đó cho mục đích khác, thay đổi bố cục frame hoặc tối ưu hóa việc lưu địa chỉ trả về. Debugger vẫn có thể dựng call stack từ thông tin unwind được sinh trong binary, dù không có chuỗi frame pointer đơn giản.

Vì vậy:

- SP và FP là **khái niệm triển khai**, không phải mọi runtime đều có hai thanh ghi theo đúng tên này.
- Địa chỉ trả về có thể nằm trên stack, trong thanh ghi liên kết hoặc được biểu diễn bằng cơ chế khác.
- Stack trace đáng tin cậy phụ thuộc thông tin debug/unwind, ABI, tối ưu hóa và mức độ giữ lại symbol.

## 9. Đệ quy: cùng một hàm có nhiều frame đồng thời

**Đệ quy (recursion)** xảy ra khi một hàm gọi lại chính nó, trực tiếp hoặc thông qua chuỗi hàm khác. Mỗi lần gọi chưa kết thúc cần giữ trạng thái riêng để khi lời gọi sâu nhất trả về, các lần gọi trước có thể tiếp tục.

Ví dụ:

```text
function factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)

factorial(4)
```

Chuỗi lời gọi:

```text
factorial(4)
  └─ factorial(3)
       └─ factorial(2)
            └─ factorial(1)
```

Tại thời điểm sâu nhất, stack logic có thể chứa bốn frame:

```text
Top → factorial(1)  ← điều kiện dừng, trả về 1
       factorial(2)
       factorial(3)
       factorial(4)
```

Khi frame `factorial(1)` trả về 1, frame `factorial(2)` tiếp tục tính `2 × 1`; sau đó frame `factorial(3)` tính `3 × 2`, cuối cùng frame `factorial(4)` tính `4 × 6`. Kết quả là 24.

Mỗi frame có giá trị `n` riêng. Nếu các lần gọi ghi đè một vùng trạng thái chung mà không lưu giá trị trước đó, thuật toán không thể tiếp tục đúng.

### Đệ quy sâu và giới hạn stack

Nếu độ sâu lời gọi tăng quá lớn, stack có thể vượt giới hạn được cấp. Hệ quả có thể là stack overflow, lỗi truy cập bộ nhớ, ngoại lệ hoặc tiến trình bị hệ điều hành kết thúc, tùy runtime và nền tảng.

Đệ quy không mặc nhiên xấu. Nó phù hợp với cấu trúc cây, đồ thị hoặc bài toán chia nhỏ tự nhiên. Nhưng cần xem xét độ sâu tối đa, kích thước frame và khả năng chuyển sang vòng lặp hoặc cấu trúc dữ liệu tường minh khi đầu vào có thể rất sâu.

## 10. Trả về, unwind và xử lý ngoại lệ

### Trả về bình thường

Khi hàm hoàn tất, runtime thực hiện quá trình **return**:

1. Xác định kết quả trả về (nếu có).
2. Thực hiện các bước kết thúc cần thiết, chẳng hạn giải phóng tài nguyên cục bộ theo quy tắc môi trường.
3. Khôi phục thanh ghi/trạng thái mà bên gọi cần.
4. Loại bỏ frame hiện tại.
5. Tiếp tục tại điểm trả về của bên gọi.

Một số hệ thống có nhiều kiểu kết thúc: return thông thường, nhảy tới điểm tiếp tục khác, hoàn tất coroutine hoặc kết thúc toàn bộ tiến trình. Không phải tất cả đều dùng cùng một cơ chế phần cứng.

### Stack unwinding

**Stack unwinding (tháo ngăn xếp)** là quá trình bỏ qua một hoặc nhiều frame khi luồng điều khiển rời khỏi đường gọi hiện tại, chẳng hạn do ngoại lệ không được xử lý tại frame hiện tại hoặc do cơ chế hủy có kiểm soát.

Ví dụ A gọi B, B gọi C; C phát sinh lỗi. Nếu C không xử lý được, runtime có thể tìm handler ở B. Nếu B cũng không xử lý, việc tháo stack tiếp tục tới A hoặc ra ngoài vùng xử lý.

```mermaid
flowchart TD
    C["C phát sinh ngoại lệ"] --> HC{"C có handler phù hợp?"}
    HC -->|"Có"| CATCHC["Xử lý tại C"]
    HC -->|"Không"| UB["Unwind frame C"]
    UB --> HB{"B có handler phù hợp?"}
    HB -->|"Có"| CATCHB["Xử lý tại B"]
    HB -->|"Không"| UA["Unwind frame B"]
    UA --> HA{"A có handler phù hợp?"}
    HA -->|"Có"| CATCHA["Xử lý tại A"]
    HA -->|"Không"| UNHANDLED["Ngoại lệ không được xử lý"]
```

Trong quá trình unwind, runtime có thể phải chạy các thao tác dọn dẹp như đóng tài nguyên, giải phóng lock hoặc gọi cleanup handler theo quy tắc môi trường. Nếu cleanup không an toàn hoặc phát sinh lỗi thứ hai, việc xử lý có thể phức tạp hơn.

**Unwinding không đơn giản là xóa frame khỏi bộ nhớ.** Hệ thống phải bảo đảm các hành động dọn dẹp và quy tắc chuyển điều khiển được thực hiện đúng.

## 11. Call stack và stack trace

**Stack trace (dấu vết ngăn xếp)** là bản mô tả chuỗi frame/lời gọi tại một thời điểm, thường dùng khi debug hoặc ghi nhận lỗi.

Ví dụ:

```text
process_payment
  <- validate_payment
  <- handle_checkout
  <- dispatch_request
  <- server_main
```

Stack trace cho biết `process_payment` được gọi từ `validate_payment`, rồi từ `handle_checkout`, v.v. Đây là bằng chứng hữu ích để xác định đường đi dẫn tới vị trí lỗi.

Tuy nhiên, stack trace không phải lúc nào cũng hiển thị đầy đủ:

- Compiler có thể inline hàm, nên một lời gọi không còn frame vật lý riêng.
- Tối ưu hóa có thể loại bỏ frame, thay đổi thứ tự hoặc tái sử dụng vùng stack.
- Symbol/debug information có thể bị thiếu, khiến địa chỉ chỉ hiển thị dạng số.
- Luồng bất đồng bộ có thể tiếp tục sau một callback/event ở thời điểm khác, nên call stack hiện tại không chứa toàn bộ lịch sử logic.
- Một số runtime dựng **logical stack trace** bằng metadata để bổ sung các frame đã inline hoặc ranh giới async.

Vì vậy, khi đọc stack trace, cần biết nó là stack vật lý, stack logic hay một dạng kết hợp.

## 12. Ngăn xếp thực thi không chỉ có một dạng vật lý

Call stack là mô hình logic, nhưng runtime có thể tổ chức trạng thái lời gọi theo nhiều cách:

| Môi trường | Cách quản lý lời gọi có thể gặp |
| --- | --- |
| **Mã native** | Quy ước gọi hàm và stack của thread; CPU thực thi lệnh gọi/return và các thao tác cập nhật stack |
| **Máy ảo** | Stack frame của từng phương thức trong bộ máy ảo; frame có thể chứa local variables, operand stack và metadata |
| **Bộ thông dịch** | Cấu trúc frame hoặc đối tượng activation do interpreter quản lý; có thể nằm trong heap hoặc vùng dữ liệu runtime |
| **Coroutine/fiber** | Mỗi coroutine/fiber có stack hoặc trạng thái tiếp tục riêng; scheduler chuyển giữa các ngữ cảnh |
| **Tác vụ bất đồng bộ** | Trạng thái tiếp tục có thể được lưu thành đối tượng/callback/state machine thay vì giữ nguyên frame trên thread stack trong suốt thời gian chờ |

Không nên kết luận rằng mọi lời gọi đều tương ứng với một vùng stack native giống nhau. Ví dụ, interpreter có thể giữ call frame dưới dạng cấu trúc dữ liệu; máy ảo có stack logic riêng; compiler có thể inline hàm và loại bỏ frame vật lý.

### Stack của thread và stack của coroutine

Trong mô hình thread truyền thống, mỗi thread thường có stack riêng. Với coroutine/fiber, runtime có thể cấp stack riêng cho từng đơn vị nhẹ hoặc dùng mô hình stackless, trong đó trạng thái tiếp tục được lưu ở một cấu trúc khác.

Một coroutine đang chờ I/O có thể nhường quyền điều khiển mà không giữ một thread hệ điều hành riêng. Khi được tiếp tục, runtime khôi phục trạng thái coroutine và chạy tiếp. Điều này thay đổi cách lưu continuation nhưng vẫn giữ ý tưởng cần nhớ **đang dở ở đâu và dữ liệu nào phải tồn tại**.

## 13. Tail call và tối ưu hóa stack

Một lời gọi ở vị trí cuối cùng của hàm, khi bên gọi không còn công việc nào cần làm sau khi hàm con trả về, có thể đủ điều kiện cho **tail call optimization (TCO)**. Nếu runtime/compiler hỗ trợ và áp dụng, frame của hàm gọi có thể được tái sử dụng thay vì thêm frame mới.

Ví dụ:

```text
function forward(value):
    return process(value)
```

Nếu lời gọi `process` thực sự là tail position và các điều kiện của ABI/runtime cho phép, hệ thống có thể chuyển điều khiển mà không giữ frame `forward` theo cách thông thường.

Lợi ích có thể gồm:

- Giảm tăng trưởng call stack trong chuỗi lời gọi đuôi dài.
- Hỗ trợ một số dạng đệ quy đuôi với mức sử dụng stack ổn định.
- Giảm chi phí tạo/thu hồi frame trong trường hợp phù hợp.

Không phải runtime nào cũng bảo đảm TCO; không phải mọi lời gọi nằm ở cuối câu lệnh đều đủ điều kiện. Ngoài ra, tối ưu này có thể làm stack trace khó thể hiện đầy đủ chuỗi lời gọi ban đầu.

### Các tối ưu hóa khác

- **Inlining:** thay thân hàm được gọi vào vị trí gọi, có thể loại bỏ frame riêng.
- **Register allocation:** giữ biến/giá trị tạm trong thanh ghi thay vì stack.
- **Frame elimination:** bỏ frame khi không cần lưu trạng thái riêng.
- **Tail-call reuse:** tái sử dụng frame hoặc chuyển tiếp điều khiển.

Những tối ưu này không thay đổi hành vi quan sát được mà chương trình được phép dựa vào, nhưng có thể làm cách debugger tái dựng stack khác với mã nguồn nhìn thấy.

## 14. Stack, heap và vòng đời dữ liệu

**Stack** và **heap** thường là hai vùng lưu trữ được nhắc đến khi nói về runtime, nhưng chúng phục vụ mục đích khác nhau:

| Tiêu chí | Stack | Heap |
| --- | --- | --- |
| Mục đích điển hình | Trạng thái lời gọi đang hoạt động, biến cục bộ và dữ liệu tạm theo frame | Đối tượng/dữ liệu có vòng đời linh hoạt, có thể tồn tại sau khi hàm tạo ra kết thúc |
| Cách quản lý phổ biến | Theo thứ tự lời gọi và trả về (LIFO) | Cấp phát/thu hồi theo allocator, garbage collector hoặc cơ chế quản lý khác |
| Truy cập | Thường hiệu quả cho dữ liệu gắn với frame | Linh hoạt hơn cho cấu trúc dữ liệu có vòng đời độc lập |
| Giới hạn | Kích thước stack thường có giới hạn; đệ quy sâu có thể gây tràn | Phụ thuộc giới hạn bộ nhớ và chính sách quản lý heap |
| Quan hệ với hàm | Frame thường gắn với lời gọi đang hoạt động | Đối tượng heap có thể được nhiều frame tham chiếu |

Không nên diễn đạt rằng **mọi biến cục bộ luôn nằm trên stack** hoặc **mọi đối tượng đều nằm trên heap**. Compiler có thể đặt giá trị ở thanh ghi, loại bỏ biến, hoặc escape analysis có thể thay đổi nơi lưu trữ. Đây là mô hình khái niệm để hiểu vòng đời dữ liệu, không phải quy tắc vị trí vật lý tuyệt đối.

Ví dụ, hàm tạo một đối tượng rồi trả tham chiếu cho bên gọi. Frame của hàm tạo có thể kết thúc nhưng đối tượng vẫn tồn tại vì còn được tham chiếu từ nơi khác. Điều này cho thấy vòng đời dữ liệu không luôn trùng với vòng đời frame.

## 15. Stack overflow và lỗi liên quan

**Stack overflow** xảy ra khi nhu cầu sử dụng stack vượt giới hạn có thể cấp cho luồng hoặc runtime. Một số nguyên nhân:

- Đệ quy không có điều kiện dừng hoặc có độ sâu quá lớn.
- Mỗi frame chứa vùng dữ liệu cục bộ quá lớn.
- Chuỗi gọi lồng nhau quá sâu do dữ liệu đầu vào.
- Callback hoặc xử lý sự kiện gọi lồng đồng bộ ngoài dự kiến.
- Stack của thread/coroutine được cấu hình quá nhỏ so với workload.

Ví dụ lỗi:

```text
function repeat_forever():
    repeat_forever()

repeat_forever()
```

Hàm gọi lại chính nó mà không có điều kiện kết thúc. Mỗi lần gọi có thể cần một frame mới; cuối cùng stack đạt giới hạn và runtime/hệ điều hành phát hiện truy cập vượt vùng cho phép.

### Hướng khắc phục

1. Xác định đường gọi gây tăng độ sâu qua stack trace.
2. Kiểm tra điều kiện dừng và dữ liệu đầu vào của đệ quy.
3. Chuyển sang vòng lặp hoặc stack tường minh nếu độ sâu có thể rất lớn.
4. Giảm kích thước biến cục bộ lớn; cân nhắc vùng lưu trữ phù hợp với vòng đời dữ liệu.
5. Cấu hình stack phù hợp nếu nền tảng cho phép và có lý do đo đạc rõ ràng.
6. Tránh chỉ tăng stack limit để che một chuỗi gọi vô hạn hoặc lỗi thiết kế.

Tăng giới hạn stack có thể là lựa chọn hợp lý cho workload có độ sâu đã biết, nhưng không thay thế việc kiểm soát độ sâu và vòng đời lời gọi.

## 16. Tình huống vận dụng: lần theo một lỗi sâu trong call chain

Một yêu cầu thanh toán đi qua các hàm:

```text
receive_request
  -> dispatch
      -> handle_checkout
          -> validate_payment
              -> load_payment_rule
                  -> parse_rule
```

Lỗi xuất hiện trong `parse_rule`. Một stack trace có thể cho thấy đường gọi từ `parse_rule` ngược lên `receive_request`. Từ đó, người điều tra có thể:

1. Xác định đầu vào nào làm bộ phân tích quy tắc thất bại.
2. Kiểm tra frame và tham số của `parse_rule` nếu debug information cho phép.
3. Xem `load_payment_rule` lấy dữ liệu từ nguồn nào.
4. Kiểm tra các điểm gọi ở phía trên có truyền đúng trạng thái hay không.
5. Xác định lỗi được xử lý tại frame nào, hay unwind tới một handler cấp cao hơn.

Nếu `parse_rule` được inline hoặc thực thi qua máy ảo, stack trace có thể thể hiện frame logic thay vì frame vật lý. Khi đó cần kết hợp symbol/debug information, metadata runtime và log theo request ID.

## 17. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Mỗi hàm trong mã nguồn luôn có một stack frame vật lý.» | Inlining, tối ưu hóa và mô hình máy ảo có thể loại bỏ hoặc thay đổi frame vật lý. |
| «Call stack lưu toàn bộ lịch sử những hàm từng được gọi.» | Nó chủ yếu mô tả các lời gọi đang hoạt động; lời gọi đã trả về thường không còn frame. |
| «Stack luôn phát triển về địa chỉ cao hơn.» | Hướng phát triển vật lý phụ thuộc kiến trúc và quy ước nền tảng. |
| «Mọi biến cục bộ đều nằm trên stack.» | Một số ở thanh ghi, bị tối ưu bỏ hoặc được lưu ở vị trí khác. |
| «Mỗi process chỉ có một call stack.» | Mỗi thread thường có stack riêng; process nhiều thread có nhiều stack. |
| «Một coroutine luôn cần một thread hệ điều hành riêng.» | Coroutine có thể được lập lịch trên một nhóm thread; trạng thái tiếp tục được runtime quản lý. |
| «Stack trace luôn phản ánh chính xác mã nguồn từng dòng.» | Tối ưu hóa, inline, thiếu symbol và ranh giới async có thể làm stack trace khác cấu trúc mã nguồn. |
| «Stack overflow chỉ do đệ quy.» | Frame lớn, gọi lồng sâu và cấu hình stack nhỏ cũng có thể gây tràn. |
| «Tăng stack size luôn là cách sửa đúng.» | Cần tìm nguyên nhân tăng trưởng stack và kiểm tra giới hạn thực tế. |
| «Khi ngoại lệ xảy ra, runtime chỉ xóa các frame.» | Unwinding có thể phải chạy cleanup và tuân thủ quy tắc xử lý tài nguyên. |

## 18. Tự kiểm tra

**Câu 1.** Hàm A gọi B, B gọi C. Khi C đang chạy, frame nào nằm gần đỉnh call stack theo mô hình lời gọi lồng nhau?

**Câu 2.** Vì sao A vẫn cần giữ trạng thái của nó khi B và C đang chạy?

**Câu 3.** Một hàm đệ quy gọi chính nó năm lần trước khi chạm điều kiện dừng. Vì sao runtime cần giữ trạng thái riêng cho các lần gọi chưa hoàn tất?

**Câu 4.** Hai thread trong cùng một process gọi cùng một hàm tại cùng thời điểm. Chúng có nhất thiết dùng chung một call stack không?

**Câu 5.** Một hàm được inline hoàn toàn vào bên gọi. Stack trace có bắt buộc phải có một frame vật lý riêng cho hàm đó không?

**Câu 6.** Một ngoại lệ được phát sinh ở hàm C, không được xử lý ở C và B nhưng được xử lý ở A. Những frame nào có thể được unwind trước khi handler ở A tiếp tục?

**Câu 7.** Một chương trình tràn stack do duyệt cây đầu vào có thể sâu hàng triệu mức. Ngoài tăng stack size, có hướng thiết kế nào khác?

### Gợi ý đáp án

1. **Frame của C**, vì C là lời gọi mới nhất và đang hoạt động.
2. Khi B kết thúc, A phải tiếp tục đúng vị trí sau lời gọi B và cần những giá trị của lần gọi A còn sống.
3. Mỗi lần gọi có tham số, biến cục bộ và điểm tiếp tục riêng; khi lời gọi sâu hơn trả về, các frame trước phải tiếp tục tính toán.
4. **Không.** Trong mô hình thông thường, mỗi thread có call stack riêng dù cùng gọi một hàm và cùng nằm trong một process.
5. **Không.** Inlining có thể loại bỏ frame vật lý; debugger có thể dựng frame logic từ metadata nếu có.
6. Frame C và B có thể được unwind để chuyển điều khiển tới handler ở A; cleanup cần thiết của từng frame được thực hiện theo quy tắc runtime.
7. Dùng **vòng lặp với stack tường minh** hoặc cấu trúc dữ liệu hàng đợi phù hợp; có thể chia nhỏ công việc hoặc giới hạn độ sâu đầu vào.

## 19. Ghi nhớ

Hãy theo dõi một lời gọi bằng bốn câu hỏi:

1. **Ai gọi hàm hiện tại?** Đây là quan hệ trong call chain.
2. **Trạng thái của lần gọi hiện tại nằm ở đâu?** Đây là vai trò của activation record/stack frame.
3. **Khi hàm kết thúc sẽ tiếp tục ở đâu?** Đây là điểm trả về và quy ước khôi phục trạng thái.
4. **Nếu có lỗi hoặc lời gọi sâu hơn thì chuyện gì xảy ra?** Đây là vai trò của stack unwinding, handler và giới hạn stack.

Call chain mô tả đường đi của quyền điều khiển; call stack lưu trạng thái của những lần gọi chưa hoàn tất. Mỗi frame đại diện cho một lần kích hoạt theo mô hình runtime, nhưng không nhất thiết tương ứng một vùng stack vật lý cố định trong mọi môi trường. Nắm được mối quan hệ giữa lời gọi, frame, return, unwind và tối ưu hóa giúp đọc stack trace, hiểu đệ quy, chẩn đoán stack overflow và phân tích luồng điều khiển của **chương trình/phần mềm nói chung**.
