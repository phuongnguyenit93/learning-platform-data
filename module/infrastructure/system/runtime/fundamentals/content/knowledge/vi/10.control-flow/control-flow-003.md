# Lời gọi hàm, truyền tham số và nhận giá trị trả về

Khi một chương trình cần thực hiện một công việc đã được tách thành phần riêng, nó có thể **gọi hàm (function call)**. Lời gọi làm thay đổi luồng điều khiển: chương trình tạm rời vị trí hiện tại, chuyển sang thực hiện một khối công việc khác, truyền dữ liệu cần thiết cho khối đó và sau khi hoàn tất thì quay lại điểm tiếp tục với kết quả nếu có.

Để việc chuyển giao này diễn ra đúng, môi trường thực thi phải phối hợp nhiều thành phần: vị trí lệnh cần tiếp tục, tham số đầu vào, trạng thái CPU, vùng nhớ cho lời gọi đang hoạt động, quy ước gọi giữa các thành phần và cách trả kết quả. Những quy tắc ở cấp nhị phân thường được mô tả bởi **calling convention** và **ABI (Application Binary Interface)**.

Bài học thuộc chương **Điều khiển thực thi** của module **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của **chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình. Ví dụ dùng mã giả để diễn giải nguyên lý; cách truyền tham số, tổ chức stack, lưu thanh ghi và trả kết quả cụ thể tùy kiến trúc máy, ABI, compiler và runtime.

## 1. Hàm và lời gọi hàm giải quyết vấn đề gì?

Một chương trình thường gồm nhiều phần công việc. Thay vì đặt tất cả thao tác trong một chuỗi dài, chương trình có thể tổ chức chúng thành các đơn vị có tên và giao diện rõ ràng. Một đơn vị như vậy thường được gọi là **function**, **procedure**, **routine** hoặc một dạng thao tác có thể gọi được.

Một lời gọi hàm thường có các ý nghĩa:

- Chuyển quyền điều khiển từ vị trí gọi sang điểm bắt đầu của hàm.
- Cung cấp các đối số mà hàm cần để thực hiện công việc.
- Thiết lập trạng thái thực thi riêng cho lần gọi nếu cần.
- Thực hiện các lệnh của hàm.
- Trả quyền điều khiển về điểm tiếp tục của bên gọi.
- Trả một hoặc nhiều kết quả thông qua giá trị trả về, tham số đầu ra hoặc trạng thái được chia sẻ theo hợp đồng.

Ví dụ mã giả:

```text
function calculate_total(price, quantity):
    total = price * quantity
    return total

function create_invoice():
    unit_price = 25
    item_count = 4
    amount = calculate_total(unit_price, item_count)
    print(amount)
```

Khi chương trình gọi calculate_total, nó cần truyền hai giá trị unit_price và item_count. Hàm tính toán rồi trả total; sau đó create_invoice tiếp tục ở lệnh print.

**Lời gọi hàm là một chuyển đổi luồng điều khiển có điểm quay về xác định.** Nó khác với việc chỉ sao chép mã hoặc chỉ truyền dữ liệu. Một lời gọi có thể lồng trong lời gọi khác, và mỗi lần gọi cần được phân biệt với các lần gọi đang còn hoạt động.

## 2. Các bước logic của một lời gọi và trả về

Ở mức khái quát, một lần gọi hàm có thể được mô tả như sau:

1. Bên gọi đánh giá biểu thức đối số và chuẩn bị dữ liệu.
2. Bên gọi và cơ chế thực thi tuân theo quy ước truyền tham số.
3. Địa chỉ hoặc trạng thái để tiếp tục sau lời gọi được lưu theo cơ chế của nền tảng.
4. Điều khiển chuyển đến điểm vào của hàm.
5. Hàm thiết lập trạng thái cần thiết, thực hiện công việc và có thể gọi tiếp các hàm khác.
6. Khi hàm trả về, kết quả được đặt theo quy ước; trạng thái cần khôi phục được phục hồi.
7. Điều khiển trở lại vị trí tiếp tục ở bên gọi.

```mermaid
sequenceDiagram
    participant C as Hàm gọi
    participant R as Cơ chế gọi / runtime
    participant F as Hàm được gọi
    C->>C: Tính và chuẩn bị đối số
    C->>R: Thực hiện lời gọi theo calling convention
    R->>R: Lưu trạng thái tiếp tục và thiết lập tham số
    R->>F: Chuyển điều khiển tới điểm vào
    F->>F: Thực hiện công việc
    F-->>R: Trả kết quả / trạng thái
    R->>R: Khôi phục trạng thái cần thiết
    R-->>C: Tiếp tục sau lời gọi
```

Đây là sơ đồ logic. Trong mã máy, nhiều bước được compiler tạo ra trực tiếp thành lệnh; CPU không nhất thiết gọi một dịch vụ runtime riêng cho mỗi lần gọi hàm. Một số tối ưu hóa còn loại bỏ hoặc biến đổi lời gọi như inline, tail-call optimization hay JIT specialization.

## 3. Điểm quay về (return address)

Khi một hàm được gọi, chương trình phải biết **sau khi hàm kết thúc thì tiếp tục ở đâu**. Địa chỉ hoặc thông tin tiếp tục đó được gọi khái quát là return address.

Ví dụ:

```text
step_1()
result = calculate_total(a, b)
step_3(result)
```

Khi calculate_total bắt đầu, luồng điều khiển không còn thực hiện các lệnh tiếp theo trong step_1 tại thời điểm đó. Sau khi hàm trả về, nó phải tiếp tục ở vị trí tương ứng với step_3(result).

Tùy ISA và calling convention, địa chỉ quay về có thể được đặt trong một thanh ghi liên kết, lưu trên stack hoặc được xử lý theo cơ chế khác. Không nên giả định mọi CPU đều lưu return address ở cùng một vị trí.

Một hàm có thể kết thúc theo nhiều đường khác nhau: return ở giữa hàm, đi đến cuối hàm, phát sinh ngoại lệ hoặc bị hủy theo cơ chế của môi trường. Mỗi đường cần tuân thủ quy tắc điều khiển và dọn dẹp thích hợp.

## 4. Stack frame (activation record) là gì?

Mỗi lần gọi hàm có thể cần một vùng trạng thái riêng gọi là **stack frame** hoặc **activation record**. Frame giúp phân biệt các lần gọi đang hoạt động, lưu dữ liệu cục bộ và thông tin cần thiết để quay lại.

Một frame điển hình có thể chứa:

| Thành phần | Mục đích |
| --- | --- |
| **Return address / continuation information** | Xác định vị trí tiếp tục sau khi hàm kết thúc. |
| **Saved registers** | Lưu các thanh ghi mà hàm cần khôi phục theo calling convention. |
| **Tham số (arguments)** | Lưu một phần hoặc toàn bộ tham số nếu quy ước yêu cầu. |
| **Local variables** | Lưu các biến cục bộ cần tồn tại trong lần gọi. |
| **Temporary values** | Giữ giá trị trung gian mà compiler/runtime cần. |
| **Thông tin phục vụ unwind/debug** | Hỗ trợ khôi phục trạng thái, xử lý ngoại lệ hoặc gỡ lỗi theo nền tảng. |

Không phải mọi thành phần đều bắt buộc nằm trên stack. Tham số có thể nằm trong thanh ghi; biến cục bộ có thể được tối ưu thành thanh ghi hoặc loại bỏ; return address có thể nằm trong thanh ghi riêng. Bảng mô tả **vai trò logic**, không phải bố trí bộ nhớ cố định.

### 4.1. Stack của các lời gọi lồng nhau

Giả sử main gọi process, rồi process gọi calculate:

```mermaid
flowchart TB
    subgraph STACK["Các frame đang hoạt động (minh họa)"]
        direction TB
        F3["Frame calculate<br/>biến cục bộ, tham số, trạng thái quay về"]
        F2["Frame process<br/>biến cục bộ, tham số, trạng thái quay về"]
        F1["Frame main<br/>biến cục bộ, tham số, trạng thái quay về"]
    end
    F3 --> F2
    F2 --> F1
    N["Lời gọi sâu nhất đang hoạt động"] --> F3
```

Trong mô hình stack phổ biến, lời gọi mới tạo frame mới; khi hàm trả về, frame của lần gọi đó được thu hồi hoặc đánh dấu không còn hoạt động, rồi luồng tiếp tục ở caller. Stack thường được tổ chức theo nguyên tắc **last in, first out (LIFO)**: frame được tạo sau cùng thường được kết thúc trước.

Khi calculate trả về, frame của nó không còn cần thiết; process tiếp tục tại điểm đã gọi calculate. Sau đó process trả về thì frame của process mới được kết thúc.

### 4.2. Vì sao mỗi lần gọi đệ quy cần trạng thái riêng?

Hàm đệ quy gọi lại chính nó. Mỗi lần gọi cần giữ tham số, biến cục bộ và điểm quay về riêng để khi lời gọi sâu hơn hoàn tất, lời gọi trước có thể tiếp tục đúng trạng thái.

Ví dụ:

```text
function sum_to(n):
    if n <= 0:
        return 0
    partial = sum_to(n - 1)
    return n + partial
```

Với sum_to(3), các lần gọi sum_to(3), sum_to(2), sum_to(1) và sum_to(0) là những lần kích hoạt khác nhau. Mỗi lần giữ giá trị n riêng và chờ kết quả từ lần gọi sâu hơn.

Nếu độ sâu đệ quy quá lớn, stack có thể vượt giới hạn và gây stack overflow hoặc lỗi tương đương. Giới hạn cụ thể tùy hệ thống và cấu hình.

### 4.3. Stack không phải toàn bộ bộ nhớ của hàm

Một hàm có thể cấp phát dữ liệu động trên heap, truy cập dữ liệu toàn cục hoặc dùng bộ đệm bên ngoài frame. Khi hàm trả về, frame của nó có thể kết thúc nhưng dữ liệu được cấp phát ở nơi khác không tự biến mất nếu vòng đời của dữ liệu không gắn với frame.

Ví dụ, một hàm có thể tạo một đối tượng trong vùng nhớ động rồi trả về handle hoặc tham chiếu tới đối tượng đó. Đối tượng cần tiếp tục tồn tại theo quy tắc sở hữu/quản lý bộ nhớ của môi trường; không nên nhầm nó với biến cục bộ nằm trong stack frame.

## 5. Truyền tham số: dữ liệu đi từ caller sang callee

**Parameter** là biến/giao diện được khai báo ở phía hàm nhận; **argument** là giá trị hoặc biểu thức được cung cấp tại vị trí gọi. Trong thực tế, hai từ đôi khi được dùng thay thế trong giao tiếp, nhưng phân biệt này hữu ích khi phân tích cách dữ liệu đi qua lời gọi.

Ví dụ:

```text
function calculate_total(price, quantity):
    return price * quantity

calculate_total(25, 4)
```

Ở đây price và quantity là tham số của hàm; 25 và 4 là đối số của lần gọi.

### 5.1. Truyền theo giá trị (pass-by-value)

Với truyền theo giá trị, hàm nhận một giá trị độc lập theo ngữ nghĩa của cơ chế truyền. Nếu hàm thay đổi biến tham số cục bộ, điều đó không tự thay đổi biến nguồn của bên gọi.

```text
function add_one(value):
    value = value + 1

number = 10
add_one(number)
print(number)  // vẫn là 10 theo ngữ nghĩa pass-by-value
```

Điều này mô tả ngữ nghĩa dữ liệu, không khẳng định CPU luôn sao chép một khối byte. Giá trị nhỏ có thể truyền trong thanh ghi; giá trị lớn có thể được truyền qua vùng nhớ hoặc bằng một tham chiếu nội bộ theo ABI, miễn là ngữ nghĩa quan sát được phù hợp.

### 5.2. Truyền theo tham chiếu (pass-by-reference)

Với truyền theo tham chiếu, tham số của hàm liên kết tới cùng đối tượng/biến mà bên gọi cung cấp theo ngữ nghĩa của hệ thống. Thay đổi thông qua tham số có thể tác động trực tiếp đến dữ liệu của bên gọi.

```text
function add_one_by_reference(reference value):
    value = value + 1

number = 10
add_one_by_reference(number)
print(number)  // 11 theo ngữ nghĩa minh họa
```

Tên gọi và khả năng truyền tham chiếu thay đổi theo mô hình dữ liệu của môi trường. Ở cấp máy, cơ chế có thể dùng địa chỉ hoặc handle, nhưng **tham chiếu ở cấp ngôn ngữ/ứng dụng là ngữ nghĩa**, không chỉ là tên khác của con trỏ máy.

### 5.3. Truyền con trỏ hoặc địa chỉ (pointer/address)

Một giao diện có thể nhận địa chỉ của dữ liệu. Hàm có thể đọc hoặc ghi dữ liệu tại địa chỉ đó nếu quyền truy cập và hợp đồng cho phép.

```text
function set_value(address destination, new_value):
    store(destination, new_value)

set_value(address_of(number), 42)
```

Truyền con trỏ khác với pass-by-reference về mặt ngữ nghĩa ở một số mô hình: con trỏ thường là một giá trị địa chỉ có thể được sao chép, kiểm tra null, thay đổi hoặc trỏ tới đối tượng khác; tham chiếu có thể có quy tắc ràng buộc khác. Không nên đồng nhất chúng nếu hệ thống có phân biệt.

### 5.4. Truyền bản sao của handle hoặc đối tượng tham chiếu

Một trường hợp dễ nhầm: hàm nhận **bản sao của một handle/con trỏ**. Bản thân handle được truyền theo giá trị, nhưng nó vẫn trỏ tới cùng đối tượng. Vì thế:

- Thay đổi trường dữ liệu của đối tượng thông qua handle có thể được caller nhìn thấy.
- Gán handle cục bộ sang đối tượng khác không tự thay đổi handle ở caller.

Ví dụ:

```text
function update_record(record_handle):
    record_handle.status = "done"       // sửa đối tượng được trỏ tới
    record_handle = create_new_record() // chỉ đổi handle cục bộ

caller_handle = existing_record
update_record(caller_handle)
```

Đây là lý do câu hỏi “truyền theo giá trị hay theo tham chiếu?” cần nêu rõ **đang nói về biến handle hay đối tượng mà handle trỏ tới**.

### 5.5. In, out và in-out

Một số giao diện mô tả vai trò dữ liệu theo hướng:

| Hướng | Ý nghĩa |
| --- | --- |
| **In** | Hàm đọc dữ liệu đầu vào. |
| **Out** | Hàm ghi kết quả để bên gọi nhận. |
| **In-out** | Hàm vừa đọc giá trị ban đầu vừa cập nhật giá trị đó. |

Đây là mô tả hướng dữ liệu, không nhất thiết là một cơ chế truyền tham số cụ thể. Một tham số out có thể được triển khai bằng địa chỉ vùng đích, một đối tượng kết quả hoặc cấu trúc trả về.

### 5.6. Truyền đối tượng lớn và dữ liệu phức tạp

Nếu đối số là một cấu trúc lớn, môi trường có thể:

- Sao chép toàn bộ dữ liệu theo ngữ nghĩa yêu cầu.
- Đặt dữ liệu trong vùng nhớ tạm và truyền địa chỉ.
- Truyền một handle hoặc tham chiếu.
- Chia một phần giá trị vào thanh ghi và phần còn lại qua stack/vùng nhớ.
- Tối ưu bỏ bản sao nếu có thể chứng minh không làm thay đổi hành vi.

Không thể suy ra cách truyền ở cấp máy chỉ từ tên kiểu dữ liệu hoặc cú pháp gọi. Cần xem ABI, compiler, kiến trúc và tối ưu thực tế.

## 6. Calling convention: hai bên thống nhất cách gọi nhau

**Calling convention (quy ước gọi hàm)** xác định cách caller và callee trao đổi dữ liệu và trạng thái ở cấp thực thi/nhị phân. Nó thường quy định:

- Tham số nào được truyền qua thanh ghi, tham số nào qua stack hoặc vùng nhớ khác.
- Thứ tự và cách phân loại tham số.
- Cách trả kết quả.
- Thanh ghi nào caller phải bảo toàn, thanh ghi nào callee phải khôi phục.
- Yêu cầu căn chỉnh stack.
- Cách xử lý giá trị trả về phức tạp, hàm biến số lượng tham số hoặc một số trạng thái đặc biệt.
- Trách nhiệm điều chỉnh stack trước/sau lời gọi.

Caller và callee phải tuân theo **cùng một quy ước tương thích**. Nếu hai bên hiểu khác nhau về vị trí tham số hoặc thanh ghi cần bảo toàn, dữ liệu có thể bị đọc sai hoặc trạng thái thực thi bị hỏng.

### 6.1. Truyền tham số qua thanh ghi

Với nhiều kiến trúc, một số tham số đầu tiên có thể được truyền qua các thanh ghi được chỉ định. Điều này thường giảm thao tác bộ nhớ và thuận tiện cho lời gọi phổ biến.

Khi số lượng hoặc loại tham số vượt khả năng truyền qua thanh ghi, các giá trị còn lại có thể được đặt trên stack hoặc trong vùng nhớ theo ABI.

Không có một quy tắc chung như “luôn truyền bốn tham số đầu qua thanh ghi”. Số lượng, thanh ghi, phân loại kiểu và quy tắc phụ thuộc nền tảng.

### 6.2. Caller-saved và callee-saved registers

Một quy ước gọi thường phân chia trách nhiệm bảo toàn thanh ghi:

- **Caller-saved (volatile) registers:** nếu caller cần giữ giá trị qua một lời gọi, caller phải tự lưu trước khi gọi, vì callee có thể sử dụng và thay đổi chúng.
- **Callee-saved (non-volatile) registers:** nếu callee sử dụng các thanh ghi này, callee phải khôi phục giá trị theo hợp đồng trước khi trả về.

Phân chia này cho phép compiler và mã được biên dịch độc lập phối hợp mà không cần lưu tất cả thanh ghi trong mọi lời gọi.

Ví dụ khái niệm:

```text
caller:
    giữ lại giá trị cần dùng sau lời gọi
    đặt đối số theo calling convention
    call callee
    đọc kết quả theo calling convention

callee:
    lưu các thanh ghi mà mình có trách nhiệm bảo toàn
    thực hiện công việc
    khôi phục các thanh ghi đó
    return
```

Danh sách thanh ghi cụ thể thay đổi theo ISA, ABI và loại lời gọi. Một số thanh ghi có vai trò đặc biệt, ví dụ stack pointer hoặc frame pointer.

### 6.3. Stack alignment và bố trí tham số

ABI có thể yêu cầu stack pointer được căn chỉnh theo một ranh giới nhất định tại điểm gọi. Căn chỉnh phù hợp giúp lệnh truy cập dữ liệu và quy ước nhị phân hoạt động đúng, đồng thời hỗ trợ tối ưu phần cứng.

Một số nền tảng còn quy định vùng nhớ dành riêng cho caller hoặc cách đặt tham số tràn khỏi thanh ghi. Những chi tiết này là lý do không nên tự viết mã máy hoặc FFI dựa trên giả định về stack mà không xem ABI.

## 7. Trả về giá trị (return value)

Sau khi hàm hoàn tất, kết quả cần được truyền về caller. Cách trả về phụ thuộc loại kết quả và calling convention.

Các cách phổ biến:

- Một giá trị đơn giản được đặt trong thanh ghi kết quả.
- Nhiều giá trị được đặt trong một hoặc nhiều thanh ghi theo ABI.
- Một cấu trúc lớn được ghi vào vùng nhớ do caller cung cấp, có thể qua một tham số ẩn.
- Kết quả được trả qua handle, đối tượng hoặc tham số out.
- Trạng thái thành công/thất bại được trả riêng với dữ liệu.

Ví dụ:

```text
function divide(a, b):
    if b == 0:
        return error(DIVIDE_BY_ZERO)
    return success(a / b)

result = divide(20, 4)
if result is success:
    print(result.value)
```

Mã giả minh họa một kết quả có cả trạng thái và giá trị. Ở một hệ thống khác, cùng ý nghĩa có thể được biểu diễn bằng mã trạng thái, exception, cặp giá trị hoặc một cấu trúc dữ liệu.

### 7.1. Return value khác với side effect

Hàm có thể trả về một giá trị, đồng thời thay đổi dữ liệu bên ngoài thông qua tham chiếu, con trỏ, đối tượng chia sẻ, tệp hoặc dịch vụ. Thay đổi bên ngoài đó là **side effect (tác dụng phụ)**, không phải chính giá trị trả về.

Ví dụ:

```text
function append_item(shared_list, item):
    shared_list.add(item)
    return shared_list.count
```

Hàm vừa thay đổi danh sách được chia sẻ, vừa trả về số phần tử sau khi thêm. Caller cần hiểu cả hai kết quả theo hợp đồng.

### 7.2. Hàm không trả giá trị tường minh

Một routine có thể chỉ thực hiện tác vụ, không cung cấp kết quả dữ liệu. Tuy nhiên, khi kết thúc, nó vẫn phải chuyển quyền điều khiển về caller hoặc báo trạng thái theo cơ chế của môi trường.

“Không có return value” không đồng nghĩa “không có return address” hay “không cần quy tắc gọi”. Lời gọi vẫn cần cách tiếp tục luồng điều khiển.

### 7.3. Giá trị trả về phức tạp

Với một kết quả lớn hoặc nhiều thành phần, ABI có thể dùng vùng nhớ do caller cấp và truyền địa chỉ vùng đó vào callee dưới dạng tham số ẩn. Callee ghi kết quả vào vùng nhớ, rồi trả quyền điều khiển.

Đây là một ví dụ cho thấy **giao diện ở mức mã nguồn** và **cách truyền ở cấp nhị phân** có thể khác nhau. Caller nhìn thấy một lời gọi trả về cấu trúc; ở cấp máy có thể tồn tại thêm một đối số ẩn.

## 8. Hàm lồng nhau, đệ quy và thứ tự trả về

Một hàm có thể gọi hàm khác nhiều lần:

```text
function main():
    first = load_data()
    cleaned = normalize(first)
    report = build_report(cleaned)
    save_report(report)
```

Mỗi lời gọi hoàn tất sẽ trả quyền điều khiển về caller tương ứng. Thứ tự quay về ngược với thứ tự đi vào trong mô hình call stack thông thường.

Với lời gọi lồng:

```mermaid
sequenceDiagram
    participant M as main
    participant N as normalize
    participant V as validate
    M->>N: Gọi normalize(data)
    N->>V: Gọi validate(data)
    V-->>N: Trả kết quả kiểm tra
    N-->>M: Trả dữ liệu đã chuẩn hóa
    Note over M: Tiếp tục lệnh sau lời gọi normalize
```

Nếu validate gọi thêm check_field, quá trình tiếp tục lồng sâu hơn. Mỗi lần gọi cần giữ trạng thái riêng để các caller tiếp tục chính xác khi callee trả về.

## 9. Tail call và tối ưu lời gọi

Một số lời gọi nằm ở vị trí mà kết quả của hàm được gọi được trả về ngay, không cần caller thực hiện thêm công việc sau đó. Trường hợp này có thể tạo điều kiện cho **tail-call optimization (TCO)**.

Ví dụ:

```text
function process_next(item):
    return process_item(item)
```

Nếu runtime/compiler và ABI hỗ trợ tối ưu phù hợp, frame của caller có thể được tái sử dụng thay vì tạo thêm một frame mới. Điều này có thể giảm tăng trưởng stack ở chuỗi lời gọi đuôi.

Tuy nhiên:

- Không phải mọi lời gọi ở vị trí cuối đều được tối ưu trong mọi môi trường.
- Một số yêu cầu debug, unwind, instrumentation hoặc ABI có thể ảnh hưởng khả năng tối ưu.
- Nếu caller còn phải cộng thêm kết quả, ghi log hoặc thực hiện cleanup sau lời gọi, đó có thể không còn là tail call theo nghĩa cần thiết.

Tối ưu hóa **inline** còn khác: compiler có thể thay lời gọi bằng phần thân hàm ngay tại vị trí gọi, loại bỏ chuyển điều khiển và một số chi phí frame. Nhưng inline có thể làm tăng kích thước mã, ảnh hưởng cache và gỡ lỗi. Không nên mặc định mọi hàm đều tạo một frame vật lý riêng trong mã máy cuối cùng.

## 10. Lời gọi gián tiếp và gọi hàm qua giao diện

Không phải lúc nào caller cũng biết trước địa chỉ hàm cần gọi. Một chương trình có thể gọi thông qua:

- Function pointer hoặc callback.
- Bảng phương thức hoặc giao diện đối tượng.
- Plugin API.
- Bảng dispatch theo loại dữ liệu.
- Bộ xử lý sự kiện đăng ký trước đó.

Ví dụ:

```text
handler = handler_registry.lookup(message.type)
result = handler(message)
```

Ở đây, hàm được gọi được xác định khi tra cứu registry. Cơ chế vẫn cần tuân theo hợp đồng tham số và trả kết quả tương thích. Nếu callback có chữ ký hoặc ABI không phù hợp, lời gọi có thể dẫn đến lỗi dữ liệu hoặc lỗi thực thi.

Lời gọi gián tiếp tạo tính linh hoạt cho plugin và kiến trúc mở rộng, nhưng có thể làm việc truy vết luồng điều khiển khó hơn. Khi debug, cần xác định **địa chỉ/hàm đích thực tế** chứ không chỉ tên biến callback.

## 11. Ngoại lệ và quá trình unwind

Không phải mọi lần rời khỏi hàm đều đi qua một câu lệnh return thông thường. Một số môi trường có cơ chế exception hoặc lỗi không đồng bộ để chuyển điều khiển sang nơi xử lý lỗi.

Khi một ngoại lệ lan qua nhiều frame, môi trường có thể cần **stack unwinding**:

1. Tìm frame có bộ xử lý phù hợp.
2. Rời các frame trung gian theo quy tắc của runtime.
3. Chạy các thủ tục cleanup/destructor/finalizer được yêu cầu trong quá trình unwind, nếu hợp đồng đảm bảo.
4. Khôi phục trạng thái cần thiết và chuyển tới nơi xử lý ngoại lệ.

Đường unwind khác với đường return bình thường. Caller có thể không nhận được giá trị trả về dự kiến; thay vào đó, luồng điều khiển chuyển sang handler hoặc cơ chế báo lỗi.

Không phải mọi môi trường đều dùng exception. Một số hệ thống dùng mã trạng thái, error object, callback lỗi hoặc cơ chế xử lý sự cố riêng. Ngoài ra, một lỗi nghiêm trọng hoặc chấm dứt cưỡng bức có thể không cho runtime cơ hội unwind an toàn.

## 12. Lời gọi hàm đồng bộ và lời gọi bất đồng bộ

Trong lời gọi **đồng bộ (synchronous call)** thông thường, caller chuyển điều khiển cho callee và tiếp tục sau khi callee trả về. Caller thường chờ kết quả của lời gọi đó trước khi thực hiện lệnh tiếp theo trong cùng luồng điều khiển.

Với công việc **bất đồng bộ (asynchronous)**, lời gọi có thể khởi tạo công việc rồi trả về một handle, future, promise hoặc mã định danh; kết quả thực tế đến sau qua callback, event hoặc thao tác chờ.

```text
function start_download(url):
    operation = begin_async_download(url)
    return operation

operation = start_download(address)
continue_other_work()
result = wait_for_completion(operation)
```

Trong ví dụ, start_download có thể trả về nhanh sau khi khởi tạo tác vụ; nó không nhất thiết chờ dữ liệu tải xong. Việc hoàn tất có thể xảy ra trên luồng khác, event loop hoặc cơ chế I/O của môi trường.

Vì vậy, **lời gọi hàm trả về không luôn có nghĩa công việc mà nó khởi tạo đã hoàn tất**. Cần phân biệt vòng đời của lần gọi hàm với vòng đời của tác vụ bất đồng bộ được tạo ra.

Coroutine có thể tạm dừng và tiếp tục từ trạng thái đã lưu; khi đó runtime có thể lưu continuation thay vì giữ một call stack truyền thống liên tục trong suốt thời gian chờ. Cách triển khai khác nhau theo môi trường.

## 13. Ranh giới giữa ngữ nghĩa hàm và ABI

Một hàm có hai lớp cần phân biệt:

**Ngữ nghĩa ở cấp chương trình:** tham số biểu thị dữ liệu gì, thay đổi nào được phép, kết quả có ý nghĩa gì, lỗi được báo ra sao.

**Quy ước ở cấp nhị phân:** đối số nằm trong thanh ghi hay stack, địa chỉ quay về được lưu thế nào, thanh ghi nào cần bảo toàn, stack căn chỉnh ra sao và kết quả đặt ở đâu.

Ví dụ, một giao diện ở cấp ứng dụng có thể mô tả “nhận hai số và trả về tổng”. ABI quyết định chính xác cách hai số được truyền đến mã máy và cách kết quả quay lại. Nếu hai thành phần được build bằng toolchain khác nhau, chúng vẫn có thể tương tác nếu **ABI tương thích**.

Ngược lại, hai thành phần có thể cùng hiểu ý nghĩa nghiệp vụ nhưng không thể gọi trực tiếp an toàn nếu khác calling convention, cách bố trí dữ liệu hoặc quy tắc quản lý bộ nhớ. Khi đó cần adapter, wrapper hoặc một giao diện giao tiếp khác.

## 14. Ví dụ xuyên suốt: lời gọi qua nhiều tầng

Xét một chương trình nhận yêu cầu thanh toán và tính số tiền:

```text
function handle_request(request):
    order = parse_order(request)
    validation = validate_order(order)

    if validation.failed:
        return error(validation.reason)

    amount = calculate_total(order.items)
    return create_response(amount)
```

Chuỗi lời gọi:

```mermaid
flowchart TD
    A["handle_request(request)"]
    A --> B["parse_order(request)"]
    B --> C["validate_order(order)"]
    C --> D{"Hợp lệ?"}
    D -- "Không" --> E["Trả lỗi về handle_request"]
    D -- "Có" --> F["calculate_total(items)"]
    F --> G["create_response(amount)"]
    G --> H["Trả response về caller bên ngoài"]
```

Trong quá trình này:

- request được truyền vào handle_request.
- Kết quả parse_order được dùng làm đối số cho validate_order.
- Nếu kiểm tra thất bại, luồng điều khiển đi theo nhánh trả lỗi.
- Nếu hợp lệ, calculate_total nhận danh sách mục hàng và trả số tiền.
- create_response nhận kết quả để tạo phản hồi cuối cùng.
- Khi handle_request trả về, bên gọi ban đầu nhận response hoặc lỗi.

Mỗi lời gọi đang hoạt động cần duy trì trạng thái riêng theo cơ chế thực thi. Nếu một tầng phát sinh lỗi, đường quay về có thể là return lỗi hoặc unwind exception, tùy hợp đồng.

## 15. Hiệu năng của lời gọi hàm

Một lời gọi hàm có thể có chi phí như:

- Chuẩn bị và truyền đối số.
- Lưu địa chỉ quay về và thanh ghi cần bảo toàn.
- Thiết lập hoặc điều chỉnh stack frame.
- Chuyển điều khiển tới hàm.
- Khôi phục trạng thái khi trả về.
- Đọc/ghi bộ nhớ nếu dữ liệu không nằm trong thanh ghi hoặc cache phù hợp.

Trong nhiều chương trình, chi phí này rất nhỏ so với công việc bên trong hàm. Nhưng khi gọi một hàm cực nhỏ hàng triệu lần, hoặc có chuỗi gọi sâu, chi phí có thể đáng kể.

Các tối ưu phổ biến:

| Kỹ thuật | Tác dụng có thể có | Đánh đổi |
| --- | --- | --- |
| **Inlining** | Bỏ một số chi phí gọi/return và mở cơ hội tối ưu liên tục. | Mã có thể lớn hơn, ảnh hưởng cache và debug. |
| **Tail-call optimization** | Tái sử dụng frame trong trường hợp phù hợp. | Phụ thuộc điều kiện và hỗ trợ của compiler/runtime/ABI. |
| **Truyền tham số qua register** | Giảm thao tác bộ nhớ cho tham số phổ biến. | Số lượng và loại tham số bị giới hạn bởi ABI. |
| **Giảm copy dữ liệu lớn** | Giảm chi phí sao chép và áp lực bộ nhớ. | Cần quản lý ownership/aliasing rõ ràng. |
| **Gộp công việc (batching)** | Giảm số lần gọi qua ranh giới tốn kém. | Có thể tăng bộ nhớ, latency chờ đủ batch hoặc độ phức tạp. |

Không nên tối ưu dựa trên giả định mọi lời gọi đều đắt. Hãy đo profile để xác định lời gọi nào thực sự nằm trên đường nóng và phân biệt chi phí call/return với chi phí công việc trong hàm.

## 16. Gỡ lỗi lời gọi hàm và giá trị trả về

Khi chương trình trả kết quả sai hoặc crash sau một lời gọi, có thể kiểm tra:

1. **Đối số tại điểm gọi:** giá trị thực tế đã truyền có đúng không?
2. **Quy tắc truyền:** bên gọi và bên nhận có hiểu cùng ngữ nghĩa value/reference/pointer không?
3. **Calling convention/ABI:** hai thành phần có cùng quy ước thanh ghi, stack, kiểu dữ liệu và return value không?
4. **Stack frame:** có ghi đè bộ nhớ, stack overflow hoặc dùng biến cục bộ sau khi frame kết thúc không?
5. **Return path:** mọi nhánh có trả về đúng kiểu/trạng thái và khôi phục trạng thái cần thiết không?
6. **Side effects:** hàm có sửa dữ liệu chia sẻ hoặc tài nguyên ngoài dự kiến không?
7. **Exception/unwind:** lỗi có rời hàm qua đường không bình thường và bỏ qua giả định của caller không?
8. **Indirect call:** hàm đích thực tế có đúng giao diện và còn hợp lệ không?

| Triệu chứng | Khả năng cần kiểm tra |
| --- | --- |
| Hàm nhận giá trị sai | Thứ tự đối số, parsing, calling convention hoặc ABI không khớp. |
| Caller thấy dữ liệu bị đổi ngoài ý muốn | Truyền tham chiếu/con trỏ, aliasing hoặc side effect. |
| Kết quả trả về bị sai | Quy ước return, kiểu dữ liệu, thanh ghi kết quả hoặc vùng nhớ kết quả. |
| Crash khi hàm trả về | Return address, stack corruption, thanh ghi hoặc ABI không tương thích. |
| Lỗi chỉ xuất hiện ở lời gọi sâu | Stack exhaustion, recursion hoặc dữ liệu cục bộ lớn. |
| Lỗi sau callback | Hàm đích không còn hợp lệ, chữ ký không tương thích hoặc lifetime sai. |
| Cleanup không chạy khi lỗi | Đường exception/unwind hoặc chấm dứt cưỡng bức khác giả định. |

Stack trace thường cho biết chuỗi hàm đang hoạt động tại thời điểm lỗi. Nhưng stack trace có thể bị thay đổi bởi inlining, tối ưu hóa, tail call hoặc mã không có thông tin unwind đầy đủ.

## 17. Những ngộ nhận thường gặp

**“Mỗi lần gọi hàm luôn tạo một stack frame vật lý.”** Không nhất thiết. Compiler có thể inline hàm, tối ưu trạng thái vào thanh ghi hoặc áp dụng tail-call optimization.

**“Mọi tham số đều được đẩy lên stack.”** Không. Nhiều ABI truyền một số tham số qua thanh ghi; tham số còn lại hoặc dữ liệu phức tạp có thể dùng stack/vùng nhớ.

**“Pass-by-value nghĩa là luôn sao chép toàn bộ đối tượng.”** Không. Đó là ngữ nghĩa truyền giá trị; cách triển khai có thể dùng thanh ghi, handle hoặc tối ưu loại bỏ bản sao nếu vẫn giữ hành vi.

**“Truyền con trỏ nghĩa là pass-by-reference.”** Không hoàn toàn. Một con trỏ có thể được truyền theo giá trị trong khi trỏ tới đối tượng chung; việc sửa đối tượng và việc đổi biến con trỏ là hai hành vi khác nhau.

**“Hàm trả về là công việc đã hoàn tất.”** Với lời gọi đồng bộ thông thường, hàm đã kết thúc; nhưng hàm có thể chỉ khởi tạo tác vụ bất đồng bộ rồi trả handle. Công việc nền có thể còn tiếp tục.

**“Không trả giá trị nghĩa là không có cơ chế return.”** Không. Hàm vẫn phải chuyển quyền điều khiển về caller theo hợp đồng.

**“Hai hàm cùng tên có thể gọi nhau an toàn.”** Tên giống nhau không bảo đảm cùng chữ ký nhị phân, ABI, cách quản lý bộ nhớ hay phiên bản giao diện.

## 18. Câu hỏi tự kiểm tra

**Tình huống 1.** Hàm A gọi hàm B, B gọi hàm C. Khi C trả về, chương trình tiếp tục ở đâu?

Thông thường, điều khiển trở lại vị trí tiếp tục trong B, tức điểm ngay sau lời gọi C. B hoàn tất rồi mới trả về điểm tiếp tục trong A.

**Tình huống 2.** Một hàm nhận bản sao của handle trỏ tới đối tượng dùng chung. Hàm sửa một trường của đối tượng rồi gán handle sang đối tượng mới. Caller có quan sát thấy cả hai thay đổi không?

Caller có thể thấy **trường của đối tượng ban đầu đã bị sửa**, vì cả hai handle từng trỏ tới cùng đối tượng. Nhưng việc gán lại handle cục bộ không tự đổi handle của caller.

**Tình huống 3.** Hai module được biên dịch độc lập cần thống nhất calling convention vì sao?

Vì caller và callee phải thống nhất nơi đặt tham số, thanh ghi cần bảo toàn, stack alignment và cách trả kết quả. Nếu không, dữ liệu hoặc trạng thái điều khiển có thể bị hiểu sai.

**Tình huống 4.** Một hàm khởi tạo thao tác tải dữ liệu bất đồng bộ rồi trả về ngay. Khi hàm trả về, dữ liệu đã tải xong chưa?

Không thể kết luận như vậy. Hàm có thể chỉ trả về handle/future của thao tác; kết quả hoàn tất sau đó qua callback, event hoặc thao tác chờ.

**Tình huống 5.** Vì sao đệ quy sâu có thể làm chương trình lỗi dù mỗi lần gọi chỉ dùng một ít dữ liệu?

Mỗi lần gọi có thể cần lưu trạng thái và thông tin quay về. Khi độ sâu lớn, tổng nhu cầu stack vượt giới hạn của môi trường.

## Tổng kết

Lời gọi hàm là một chuyển đổi luồng điều khiển có dữ liệu đầu vào và điểm quay về. Mỗi lần gọi có thể cần stack frame để giữ tham số, biến cục bộ, thanh ghi cần bảo toàn và thông tin tiếp tục. **Calling convention/ABI** quy định cách caller và callee trao đổi tham số, trạng thái và giá trị trả về ở cấp nhị phân.

Truyền theo giá trị, tham chiếu hoặc con trỏ có ngữ nghĩa khác nhau; giá trị trả về cũng khác với tác dụng phụ và kết quả của tác vụ bất đồng bộ. Các lời gọi lồng nhau, đệ quy, callback, exception và tối ưu hóa như inline/tail call làm luồng điều khiển phong phú hơn. Hiểu rõ **ai truyền dữ liệu gì, trạng thái nào được giữ, điều khiển quay về đâu và hợp đồng nhị phân nào đang được dùng** là nền tảng để phân tích hoạt động và lỗi của chương trình ở mọi ngôn ngữ.
