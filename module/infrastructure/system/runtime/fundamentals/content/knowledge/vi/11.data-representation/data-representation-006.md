# Con trỏ, tham chiếu, định danh và giá trị rỗng

## 1. Vì sao cần phân biệt những khái niệm này?

Khi một chương trình xử lý dữ liệu, nó thường không sao chép toàn bộ đối tượng mỗi khi cần dùng. Thay vào đó, nó giữ một cách để tìm đến dữ liệu: một địa chỉ, một tham chiếu, một handle hoặc một định danh. Những cách biểu diễn này giúp nhiều phần của chương trình cùng truy cập một đối tượng, truyền dữ liệu giữa các thành phần và quản lý vòng đời tài nguyên.

Nhưng chúng cũng tạo ra các câu hỏi quan trọng:

- Hai biến có cùng giá trị có phải đang trỏ tới cùng một đối tượng không?
- Một tham chiếu có giống một con trỏ ở mọi hệ thống không?
- Một định danh có thể được dùng như địa chỉ bộ nhớ không?
- Giá trị rỗng có đồng nghĩa với dữ liệu chưa được khởi tạo hoặc tài nguyên đã hết hạn không?
- Vì sao một địa chỉ từng hợp lệ lại có thể trở nên nguy hiểm sau khi vùng nhớ được giải phóng?

Bài học thuộc chương **Biểu diễn dữ liệu** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Các khái niệm được trình bày ở mức mô hình dữ liệu và môi trường thực thi; từng nền tảng có thể hiện thực chúng bằng cách khác nhau.

**Ý chính:** con trỏ, tham chiếu, handle và định danh đều có thể giúp tìm hoặc nhận biết dữ liệu, nhưng chúng không cùng một khái niệm. Giá trị rỗng biểu thị sự vắng mặt theo một hợp đồng cụ thể; nó không tự giải thích vì sao dữ liệu vắng mặt hay tài nguyên có còn hợp lệ hay không.

## 2. Bốn câu hỏi cần tách biệt

Khi nhìn một biến hoặc một trường dữ liệu, hãy tách bốn câu hỏi:

1. **Giá trị là gì?** Biến đang chứa số, chuỗi, cấu trúc, địa chỉ, token hay một giá trị vắng mặt?
2. **Dữ liệu nằm ở đâu?** Nếu có dữ liệu, nó đang được lưu ở vùng nhớ hay tài nguyên nào?
3. **Đó là đối tượng nào?** Có cách nhận biết một thực thể cụ thể qua thời gian hoặc giữa các thành phần không?
4. **Dữ liệu còn hợp lệ không?** Vùng nhớ, đối tượng hoặc tài nguyên có còn tồn tại và được phép truy cập không?

Một số khái niệm trả lời nhiều hơn một câu hỏi, nhưng không nên suy ra câu trả lời cho câu hỏi này chỉ từ thông tin của câu hỏi khác.

| Khái niệm | Trọng tâm | Ví dụ |
| --- | --- | --- |
| **Giá trị (value)** | Nội dung được biểu diễn | Số 42, chuỗi "hello", tọa độ |
| **Địa chỉ (address)** | Vị trí trong không gian địa chỉ | Địa chỉ ảo của một vùng nhớ |
| **Con trỏ (pointer)** | Giá trị có ý nghĩa định vị/tham chiếu tới dữ liệu hoặc vị trí | Con trỏ tới một cấu trúc trong bộ nhớ |
| **Tham chiếu (reference)** | Quan hệ cho phép truy cập một đối tượng/dữ liệu | Tham chiếu tới một đối tượng đang sống |
| **Handle** | Token gián tiếp dùng để yêu cầu hoặc truy cập tài nguyên | Handle tệp, socket, đối tượng đồ họa |
| **Định danh (identifier/ID)** | Giá trị dùng để phân biệt hoặc tra cứu một thực thể | Mã khách hàng, ID phiên, object ID |
| **Giá trị rỗng (null/none/absent)** | Biểu diễn một trường hợp không có giá trị theo hợp đồng | Không có đối tượng được gán cho trường tham chiếu |

## 3. Giá trị, vùng nhớ và địa chỉ

Một giá trị được chương trình thao tác phải có một dạng biểu diễn trong môi trường thực thi. Với một số giá trị đơn giản, dữ liệu có thể được giữ trực tiếp trong thanh ghi hoặc vùng nhớ. Với cấu trúc lớn hoặc đối tượng có vòng đời riêng, biến có thể giữ một giá trị định vị để truy cập phần dữ liệu nằm ở nơi khác.

**Địa chỉ** xác định một vị trí trong một không gian địa chỉ. Trên hệ thống có bộ nhớ ảo, địa chỉ mà chương trình thường quan sát là **địa chỉ ảo**, không nhất thiết là địa chỉ vật lý trong RAM. Phần cứng quản lý bộ nhớ và hệ điều hành phối hợp ánh xạ địa chỉ ảo tới trang vật lý hoặc cơ chế lưu trữ tương ứng.

```text
Biến trong ngữ cảnh thực thi
┌─────────────────────────────┐
│ Giá trị địa chỉ ảo: 0x...   │
└──────────────┬──────────────┘
               │ định vị
               v
Không gian địa chỉ của tiến trình
┌─────────────────────────────┐
│ Vùng nhớ chứa dữ liệu       │
│ field A = 10                │
│ field B = "sample"          │
└─────────────────────────────┘
               │
               v
      Cơ chế ánh xạ bộ nhớ
               │
               v
          RAM / backing store
```

Hình này minh họa một đường truy cập khái quát. Không phải mọi giá trị địa chỉ đều được phép đọc/ghi; quyền trang, vòng đời vùng nhớ và trạng thái tiến trình đều ảnh hưởng đến khả năng truy cập.

**Địa chỉ không phải bản thân dữ liệu.** Một con trỏ có thể chứa thông tin định vị; muốn đọc nội dung tại đó, runtime/CPU còn phải thực hiện truy cập hợp lệ theo quy tắc của nền tảng.

## 4. Con trỏ (pointer)

**Con trỏ** là một giá trị được diễn giải như thông tin định vị để truy cập một vùng nhớ, đối tượng hoặc phần tử dữ liệu. Trong mô hình đơn giản, con trỏ chứa một địa chỉ. Trên một số kiến trúc hoặc môi trường bảo vệ, biểu diễn con trỏ còn có thể mang metadata, giới hạn, quyền hoặc thông tin xác thực.

Ví dụ pseudocode:

```text
record = allocate_record()
record_pointer = address_of(record)

record_pointer.field = 42
```

Đây là mô hình minh họa, không phải cú pháp của một ngôn ngữ cụ thể. `record_pointer` giữ cách định vị vùng dữ liệu; thao tác truy cập field cần vùng đó còn hợp lệ và quyền truy cập cho phép.

### 4.1. Con trỏ có thể trỏ tới đâu?

Tùy mô hình, con trỏ có thể định vị:

- Một giá trị hoặc đối tượng.
- Phần tử đầu tiên của một dãy dữ liệu.
- Một vùng nhớ được cấp phát động.
- Một vùng nhớ do hệ thống hoặc thiết bị ánh xạ.
- Một hàm hoặc điểm mã trong môi trường hỗ trợ con trỏ hàm.
- Không có vị trí hợp lệ, nếu biểu diễn đang là giá trị null hoặc trạng thái đặc biệt.

Không phải mọi hệ thống đều cho phép mọi dạng con trỏ. Có môi trường giới hạn phép toán trên con trỏ; có môi trường dùng con trỏ an toàn hoặc capability; có môi trường không cho mã ứng dụng thao tác địa chỉ thô.

### 4.2. Con trỏ không bảo đảm đối tượng còn sống

Một giá trị con trỏ có thể vẫn còn giữ cùng mẫu bit sau khi vùng nhớ đã được giải phóng. Khi đó, nó có thể trở thành **con trỏ treo (dangling pointer)**. Việc giá trị địa chỉ vẫn tồn tại không có nghĩa vùng nhớ cũ vẫn thuộc về đối tượng ban đầu.

### 4.3. Con trỏ null

Một **null pointer** là giá trị con trỏ đặc biệt được quy ước là không định vị một đối tượng/vùng nhớ có thể truy cập theo hợp đồng con trỏ đó. Kiểm tra null trước khi truy cập là cách phát hiện trường hợp không có đích tham chiếu.

Null không đồng nghĩa với địa chỉ 0 trong mọi kiến trúc hoặc mọi biểu diễn. Một số hệ thống dùng mẫu biểu diễn đặc biệt; không nên tự tạo hoặc so sánh địa chỉ thô bằng giả định rằng null luôn là số 0.

## 5. Tham chiếu (reference)

**Tham chiếu** là một cách biểu diễn hoặc quan hệ cho phép một phần chương trình truy cập tới một đối tượng/dữ liệu khác. Đây là thuật ngữ có nhiều cách dùng theo nền tảng:

- Trong một số mô hình, reference là **bí danh (alias)** cho một đối tượng đã tồn tại; nó không được xem như một biến độc lập có thể tùy ý trỏ sang đối tượng khác.
- Trong một số runtime quản lý bộ nhớ, reference là giá trị dùng để truy cập đối tượng; runtime có thể cập nhật cách định vị khi đối tượng được di chuyển.
- Trong tài liệu hệ thống, từ reference đôi khi được dùng theo nghĩa rộng để chỉ một liên kết tới tài nguyên.

Vì vậy, không thể khẳng định **reference luôn là pointer**, hoặc **reference luôn không thể rỗng**. Cần đọc hợp đồng của mô hình đang dùng.

### 5.1. Tham chiếu có thể trừu tượng hóa vị trí

Trong runtime có garbage collector di chuyển đối tượng, tham chiếu có thể được quản lý để khi đối tượng chuyển vị trí, mã ứng dụng vẫn truy cập đúng đối tượng. Giá trị tham chiếu mà ứng dụng nhìn thấy không nhất thiết là địa chỉ vật lý cố định.

Một số hệ thống dùng handle, bảng đối tượng hoặc indirection để đạt mục tiêu tương tự. Mục đích là tách **danh tính/quan hệ tham chiếu** khỏi vị trí vật lý hiện thời.

### 5.2. Tham chiếu và con trỏ: điểm chung, điểm khác

| Khía cạnh | Con trỏ | Tham chiếu |
| --- | --- | --- |
| Ý nghĩa chính | Giá trị định vị hoặc mang thông tin truy cập | Quan hệ/giá trị cho phép truy cập đối tượng |
| Có thể null không? | Thường có dạng null pointer nếu mô hình hỗ trợ | Tùy mô hình; có loại bắt buộc luôn gắn với đối tượng, có loại nullable |
| Có thể đổi đích không? | Tùy quy tắc; con trỏ thường có thể được gán lại | Tùy ngữ nghĩa; một số reference là alias cố định |
| Phép toán địa chỉ | Một số mô hình cho phép phép toán con trỏ | Thường trừu tượng hơn, không nhất thiết cho phép số học địa chỉ |
| Vòng đời | Không tự bảo đảm đối tượng còn sống | Cũng cần quy tắc vòng đời; một số runtime kiểm soát an toàn hơn |
| Biểu diễn vật lý | Có thể là địa chỉ hoặc cấu trúc giàu metadata | Có thể là địa chỉ, handle, slot hoặc dạng nội bộ khác |

Đây là so sánh theo khái niệm chung. Các ngôn ngữ và runtime có thể định nghĩa từ *reference* khác nhau; không nên dùng bảng này để suy ra quy tắc cụ thể của một ABI hoặc ngôn ngữ.

## 6. Handle: định vị gián tiếp một tài nguyên

**Handle** là một giá trị/token mà chương trình dùng để yêu cầu hệ thống hoặc runtime truy cập tài nguyên. Handle thường không bộc lộ địa chỉ nội bộ của tài nguyên.

Ví dụ:

- Handle của tệp đã mở.
- Handle của socket mạng.
- Handle của đối tượng đồ họa hoặc tài nguyên thiết bị.
- ID phiên làm việc trong một dịch vụ.
- Chỉ số trong bảng đối tượng do runtime quản lý.

Một handle có thể được hiện thực bằng số nguyên, cấu trúc nhỏ, token có metadata hoặc một đối tượng wrapper. Chương trình chuyển handle cho API; hệ thống kiểm tra handle có hợp lệ và thuộc ngữ cảnh được phép hay không.

```text
Ứng dụng
   |
   | handle = 73
   v
API của hệ thống / runtime
   |
   v
Bảng quản lý handle
   ├─ 73 → tài nguyên tệp A
   ├─ 74 → socket B
   └─ 75 → đối tượng C
```

Đây là mô hình bảng handle minh họa. Một hệ thống có thể dùng bảng theo tiến trình, token có xác thực hoặc cơ chế khác.

### Vì sao dùng handle thay vì đưa địa chỉ trực tiếp?

- Hệ thống giữ quyền kiểm soát cấu trúc nội bộ của tài nguyên.
- Tài nguyên có thể di chuyển hoặc thay đổi cách hiện thực mà handle vẫn giữ ý nghĩa.
- Có thể kiểm tra quyền và phạm vi sử dụng khi mỗi API nhận handle.
- Có thể đóng, thu hồi hoặc vô hiệu hóa tài nguyên thông qua một điểm quản lý.

Tuy nhiên, handle không tự bảo đảm luôn hợp lệ. Handle có thể đã bị đóng, hết hạn, bị thu hồi hoặc không thuộc tiến trình/phiên hiện tại.

## 7. Định danh (identifier) không phải địa chỉ

**Định danh** là giá trị dùng để phân biệt hoặc tra cứu một thực thể trong một phạm vi. Ví dụ: mã đơn hàng, ID người dùng, số phiên, UUID của một đối tượng nghiệp vụ hoặc mã tài nguyên.

Định danh thường không cho phép đọc trực tiếp dữ liệu tại một địa chỉ bộ nhớ. Thay vào đó, chương trình dùng nó để tra cứu trong bảng, cơ sở dữ liệu, registry hoặc dịch vụ:

```text
customer_id = "C-1042"

customer = customer_registry.lookup(customer_id)
```

ID giúp nhận biết khách hàng theo hợp đồng của hệ thống. Đối tượng khách hàng thực tế có thể nằm trong bộ nhớ, database hoặc dịch vụ khác; vị trí có thể thay đổi trong khi ID vẫn ổn định.

### Các loại định danh

| Loại định danh | Phạm vi thường gặp | Ví dụ |
| --- | --- | --- |
| **Tên trong mã** | Phạm vi module, namespace hoặc chương trình | Tên hàm, tên biến |
| **ID đối tượng runtime** | Một runtime hoặc vòng đời đối tượng | Object ID, slot ID |
| **PID** | Phạm vi hệ điều hành/namespace và thời điểm | Process ID |
| **Handle** | Phạm vi bảng tài nguyên hoặc tiến trình | File handle |
| **ID nghiệp vụ** | Phạm vi ứng dụng hoặc miền dữ liệu | Customer ID, order ID |
| **ID toàn cục** | Phạm vi phân phối rộng hơn theo quy ước | UUID hoặc định danh toàn cục khác |

Một PID không phải địa chỉ bộ nhớ của tiến trình. Một customer ID không phải pointer tới cấu trúc khách hàng. Một handle có thể là một dạng định danh có thể dùng để truy cập, nhưng nó còn có quy tắc vòng đời và quyền.

## 8. Địa chỉ, định danh và identity của đối tượng

**Identity (tính đồng nhất)** trả lời câu hỏi: hai lần quan sát có đang nói về cùng một thực thể hay không? Identity có thể được thể hiện bằng địa chỉ, ID ổn định, handle hoặc quan hệ do runtime quản lý, nhưng các cách này không tương đương.

### 8.1. Địa chỉ có thể thay đổi trong khi identity giữ nguyên

Trong runtime có garbage collector di chuyển đối tượng, một đối tượng có thể được chuyển từ vùng nhớ này sang vùng khác để giảm phân mảnh hoặc tối ưu quản lý heap. Runtime cập nhật các tham chiếu hợp lệ để chúng tiếp tục truy cập đúng đối tượng. Khi đó:

- Địa chỉ vật lý/ảo có thể thay đổi.
- Identity của đối tượng vẫn là cùng một đối tượng theo mô hình runtime.
- Mã ứng dụng không nên dựa vào địa chỉ cũ nếu runtime không cam kết địa chỉ ổn định.

### 8.2. Địa chỉ giống nhau ở hai thời điểm không bảo đảm cùng identity

Một vùng nhớ được giải phóng có thể được allocator cấp lại cho đối tượng mới. Địa chỉ cũ và địa chỉ mới có thể trùng nhau, nhưng đối tượng mới không phải đối tượng cũ.

Đây là một nguồn gây lỗi **use-after-free** và nhầm lẫn identity khi chỉ so sánh địa chỉ.

### 8.3. ID có thể ổn định hơn địa chỉ, nhưng vẫn cần phạm vi

Một ID nghiệp vụ có thể tồn tại qua nhiều lần khởi động, di chuyển dữ liệu hoặc thay đổi máy chủ. Nhưng nó chỉ có ý nghĩa trong hệ thống/namespace đã định nghĩa. Hai hệ thống khác nhau có thể tạo cùng một ID cục bộ; vì vậy khi trao đổi, cần có namespace hoặc quy tắc định danh toàn cục.

## 9. So sánh giá trị và so sánh identity

Hai biến có thể:

1. Có cùng giá trị nhưng là hai đối tượng khác nhau.
2. Cùng tham chiếu một đối tượng nên thay đổi qua một biến được nhìn thấy qua biến kia.
3. Có ID giống nhau trong hai phạm vi khác nhau nhưng không đại diện cùng thực thể.

Ví dụ:

```text
first = create_record(name = "Lan")
second = create_record(name = "Lan")

value_equal(first, second)      // có thể là true
same_object(first, second)      // có thể là false

alias = reference_to(first)
same_object(first, alias)       // true theo mô hình này
```

Pseudocode phân biệt hai loại so sánh:

- **Value equality:** nội dung hai giá trị có bằng nhau theo quy tắc so sánh không?
- **Identity equality:** hai tham chiếu có đại diện cùng một đối tượng không?

Không phải mọi kiểu dữ liệu đều định nghĩa identity; với kiểu giá trị bất biến hoặc dữ liệu được tối ưu hóa, runtime có thể không cung cấp khái niệm identity có thể quan sát. Hãy dùng đúng phép so sánh theo hợp đồng dữ liệu.

## 10. Aliasing: nhiều đường truy cập tới cùng dữ liệu

**Aliasing** xảy ra khi nhiều biến, tham chiếu hoặc handle có thể truy cập cùng một vùng dữ liệu/tài nguyên.

```text
reference_A ─────┐
                ├────> cùng một đối tượng
reference_B ─────┘
```

Nếu một đường truy cập thay đổi đối tượng, đường còn lại có thể quan sát thay đổi đó. Điều này hữu ích khi chia sẻ dữ liệu, nhưng cũng tạo ra rủi ro:

- Một thành phần sửa dữ liệu khiến thành phần khác bất ngờ nhận trạng thái mới.
- Nhiều luồng ghi đồng thời gây race condition nếu thiếu đồng bộ.
- Khó xác định ai chịu trách nhiệm giải phóng tài nguyên.
- Một tham chiếu được giữ lâu hơn vòng đời đối tượng, dẫn tới dangling reference.
- Cache hoặc bản sao dữ liệu bị lỗi thời khi nguồn chung thay đổi.

### Ví dụ aliasing

```text
record_A = reference_to(shared_record)
record_B = reference_to(shared_record)

record_A.status = "completed"

// record_B.status cũng quan sát "completed"
```

Nếu mục tiêu là tạo hai bản ghi độc lập, cần sao chép theo quy tắc phù hợp thay vì tạo thêm alias. Sao chép nông (*shallow copy*) có thể vẫn giữ tham chiếu tới các đối tượng con; sao chép sâu (*deep copy*) cố gắng sao chép cả cấu trúc lồng nhau nhưng cần cân nhắc chu kỳ, tài nguyên và chi phí.

## 11. Giá trị rỗng (null) biểu thị điều gì?

**Null** là một giá trị hoặc trạng thái đặc biệt biểu thị rằng một trường tham chiếu/đối tượng không hiện có đích hợp lệ theo hợp đồng của nó. Tên biểu diễn có thể là `null`, `nil`, `none`, `nullptr` hoặc một dạng khác tùy hệ thống.

Ví dụ khái niệm:

```text
selected_customer = null

if selected_customer is null:
    show_message("Chưa chọn khách hàng")
else:
    process(selected_customer)
```

Ở đây, null diễn đạt «chưa có khách hàng được chọn». Nó không có nghĩa là khách hàng có ID bằng 0, cũng không phải một khách hàng rỗng với các trường mặc định.

### Null là một phần của hợp đồng dữ liệu

Một trường có thể được thiết kế:

- **Bắt buộc có giá trị:** trạng thái null không hợp lệ.
- **Có thể vắng mặt:** null là một trạng thái hợp lệ được xử lý rõ ràng.
- **Có giá trị mặc định:** khi thiếu dữ liệu, hệ thống thay bằng giá trị mặc định theo quy tắc.
- **Dùng sentinel:** một giá trị đặc biệt được quy ước để báo không có kết quả.

Không nên coi mọi trường dữ liệu đều có thể null. Nếu một trường bắt buộc, việc nhận null thường cần được phát hiện ở ranh giới nhập dữ liệu hoặc lúc khởi tạo.

## 12. Null, missing, uninitialized, invalid và expired khác nhau

Những trạng thái này thường bị gọi chung là «không có giá trị», nhưng nguyên nhân và cách xử lý khác nhau:

| Trạng thái | Ý nghĩa | Ví dụ | Cách xử lý thường cần |
| --- | --- | --- | --- |
| **Null** | Có một giá trị null rõ ràng theo hợp đồng | Trường tham chiếu được gán null | Kiểm tra null và xử lý trường hợp không có đích |
| **Missing/absent** | Trường hoặc dữ liệu không được cung cấp | JSON không có khóa `middleName` | Áp dụng quy tắc bắt buộc/tùy chọn/default |
| **Uninitialized** | Vùng lưu trữ chưa được khởi tạo theo yêu cầu | Biến chưa nhận giá trị hợp lệ | Khởi tạo trước khi đọc; phát hiện trạng thái chưa xác định |
| **Invalid** | Có giá trị nhưng không thỏa hợp đồng | Handle sai định dạng hoặc ID không hợp lệ | Từ chối, xác thực hoặc trả lỗi |
| **Expired/revoked** | Tài nguyên từng hợp lệ nhưng đã hết hạn/bị thu hồi | Token hết hạn, handle đã đóng | Làm mới, mở lại hoặc báo tài nguyên không còn khả dụng |
| **Dangling** | Tham chiếu còn giữ nhưng đối tượng/vùng nhớ đã hết vòng đời | Pointer sau khi free | Không truy cập; sửa quản lý vòng đời |
| **Not found** | Đã tra cứu nhưng không tìm thấy thực thể | ID không tồn tại trong registry | Trả trạng thái không tìm thấy, không tự biến thành null nếu hợp đồng khác |

### Ví dụ: trường bị thiếu và trường null

Giả sử API nhận dữ liệu cập nhật hồ sơ:

```json
{
  "displayName": null
}
```

Một hợp đồng API có thể diễn giải:

- Không có khóa `displayName`: không yêu cầu thay đổi tên hiện tại.
- Có khóa và giá trị null: yêu cầu xóa tên hiển thị hoặc đặt về trạng thái chưa có tên.
- Có khóa và chuỗi: cập nhật sang tên mới.

Nếu hệ thống gộp missing và null thành cùng một trạng thái, nó có thể vô tình xóa dữ liệu khi người gọi chỉ muốn giữ nguyên. Ý nghĩa chính xác phải được định nghĩa bởi giao thức/API.

## 13. Giá trị sentinel và kiểu biểu diễn tùy chọn

Một số hệ thống dùng **sentinel value** — một giá trị đặc biệt để biểu thị không có dữ liệu hoặc kết thúc chuỗi. Ví dụ, một mã số đặc biệt, một chỉ số âm hoặc một ký tự kết thúc có thể được dùng theo hợp đồng.

Sentinel có thể hiệu quả, nhưng chỉ an toàn nếu giá trị đó **không thể đồng thời là dữ liệu hợp lệ** trong miền giá trị đang xét.

Ví dụ, nếu số 0 là một kết quả hợp lệ, không nên dùng 0 để biểu thị «không tìm thấy» trừ khi có thêm quy ước phân biệt.

Một cách rõ ràng hơn trong nhiều mô hình là dùng **optional/maybe value**: một cấu trúc có hai trạng thái logic — có giá trị hoặc không có giá trị.

```text
Optional<Record>
  ├─ Some(record)   // có đối tượng
  └─ None           // không có đối tượng
```

Với kết quả thao tác có thể thất bại, có thể cần cấu trúc phân biệt:

```text
Result<Record, Error>
  ├─ Success(record)
  └─ Failure(error)
```

Optional trả lời «có kết quả hay không?». Result trả lời «thao tác thành công hay thất bại?». Một số API cần cả hai chiều, ví dụ thành công nhưng không tìm thấy đối tượng khác với lỗi truy cập database.

## 14. Vòng đời: vì sao tham chiếu có thể trở nên không hợp lệ?

Một tham chiếu chỉ an toàn khi đối tượng mà nó đại diện còn tồn tại và được phép truy cập. Vòng đời có thể được quản lý bằng:

- **Quản lý thủ công:** thành phần tạo tài nguyên chịu trách nhiệm giải phóng đúng lúc.
- **Ownership/borrowing:** quy tắc quyền sở hữu và mượn kiểm soát ai được dùng hoặc thay đổi tài nguyên trong một khoảng thời gian.
- **Reference counting:** theo dõi số tham chiếu và thu hồi khi không còn tham chiếu mạnh.
- **Garbage collection:** runtime xác định đối tượng không còn reachable theo quy tắc của bộ thu gom và thu hồi chúng.
- **Handle registry:** tài nguyên được quản lý qua bảng; handle có thể bị đóng hoặc thu hồi độc lập với giá trị token còn lưu.

Không có một chiến lược duy nhất phù hợp với mọi loại tài nguyên. Tệp, socket, khóa hệ điều hành và vùng nhớ có thể cần thao tác đóng/giải phóng tường minh ngay cả trong runtime có garbage collector.

### 14.1. Dangling pointer/reference

Một tham chiếu trở thành dangling khi đối tượng đã hết vòng đời nhưng tham chiếu vẫn còn được giữ. Truy cập qua tham chiếu đó có thể dẫn tới hành vi không xác định, lỗi bộ nhớ hoặc đọc/ghi nhầm đối tượng khác.

```text
1. pointer_A → vùng nhớ của object X
2. object X được giải phóng
3. pointer_A vẫn giữ địa chỉ cũ
4. vùng nhớ có thể được cấp cho object Y
5. truy cập pointer_A có thể chạm vào vùng không còn là X
```

### 14.2. Use-after-free

**Use-after-free** là việc sử dụng vùng nhớ sau khi nó đã được giải phóng. Đây không đơn thuần là null dereference: con trỏ có thể **không null** nhưng vẫn không còn hợp lệ.

### 14.3. Handle hết hạn hoặc bị tái sử dụng

Handle có thể bị đóng rồi chỉ số của nó được tái sử dụng cho tài nguyên khác. Nếu chương trình giữ handle cũ và dùng lại, nó có thể vô tình thao tác lên tài nguyên mới. Một số hệ thống dùng generation counter hoặc token khó đoán để phát hiện handle stale; các hệ thống khác dựa vào bảng quản lý và quy tắc vòng đời.

## 15. Ownership và borrowing giúp kiểm soát tham chiếu

Khi nhiều thành phần cùng truy cập dữ liệu, cần xác định **ai chịu trách nhiệm về vòng đời** và **ai được phép thay đổi**.

- **Ownership (quyền sở hữu):** xác định thành phần chịu trách nhiệm tạo, duy trì hoặc giải phóng tài nguyên theo hợp đồng.
- **Borrowing (mượn):** cho phép thành phần khác sử dụng tài nguyên trong giới hạn thời gian/quyền mà không chuyển quyền sở hữu.
- **Immutable/shared access:** nhiều bên có thể đọc chung nếu không có thay đổi xung đột.
- **Exclusive mutable access:** một bên được quyền thay đổi độc quyền trong khoảng thời gian xác định.

Những quy tắc này có thể được kiểm tra lúc biên dịch, lúc runtime hoặc được áp dụng bằng API và quy ước thiết kế.

Ví dụ khái niệm:

```text
owner creates resource R
    |
    +-- lend read-only access to consumer A
    |
    +-- lend read-only access to consumer B
    |
    +-- wait until all borrows end
    |
    +-- release resource R
```

Nếu A hoặc B giữ tham chiếu sau khi owner giải phóng R, chương trình có thể tạo dangling reference. Hợp đồng ownership/borrowing giúp xác định thời điểm an toàn để kết thúc vòng đời.

Trong runtime có garbage collection, trách nhiệm thu hồi bộ nhớ có thể do collector đảm nhiệm; nhưng việc đóng file, kết thúc giao dịch hoặc giải phóng lock vẫn thường cần quy trình riêng.

## 16. Null dereference và các lỗi thường gặp

**Null dereference** xảy ra khi chương trình cố truy cập dữ liệu thông qua một con trỏ/tham chiếu đang là null. Hệ thống có thể phát sinh exception, fault hoặc lỗi tương đương.

Ví dụ:

```text
customer = lookup_customer(customer_id)

// Nếu không tìm thấy, customer có thể là null
print(customer.address.city)
```

Nếu `lookup_customer` không tìm thấy khách hàng và trả null, việc truy cập `address` mà không kiểm tra sẽ gây lỗi.

### Phân biệt các lỗi

| Lỗi | Điều kiện | Ví dụ |
| --- | --- | --- |
| **Null dereference** | Truy cập qua giá trị null | Đọc field của đối tượng chưa được gán |
| **Dangling reference** | Tham chiếu còn nhưng đối tượng đã hết vòng đời | Dùng pointer sau giải phóng |
| **Out-of-bounds** | Chỉ số/địa chỉ nằm ngoài vùng được phép | Truy cập phần tử sau cuối mảng |
| **Invalid handle** | Token không đại diện tài nguyên hợp lệ trong ngữ cảnh hiện tại | Dùng handle đã đóng |
| **Stale ID** | Định danh trỏ tới bản ghi/tài nguyên đã xóa hoặc bị thay thế | ID cache cũ |
| **Type confusion** | Diễn giải vùng dữ liệu theo kiểu không đúng | Đọc object theo layout khác |

Những lỗi này có thể dẫn tới crash, kết quả sai, rò rỉ dữ liệu hoặc lỗ hổng bảo mật. Việc kiểm tra null chỉ xử lý **một** nhóm lỗi.

## 17. Cách thiết kế API an toàn với tham chiếu và giá trị rỗng

Một API rõ ràng nên thể hiện:

1. Tham số nào bắt buộc và tham số nào có thể vắng mặt.
2. Giá trị null có hợp lệ không và mang ý nghĩa gì.
3. Nếu không tìm thấy đối tượng, API trả về trạng thái nào.
4. Nếu có lỗi hệ thống, lỗi được phân biệt ra sao với trường hợp không có dữ liệu.
5. Ai sở hữu tài nguyên và khi nào tham chiếu/handle hết hiệu lực.
6. Kết quả trả về là bản sao, alias, pointer, handle hay ID.

### Một hợp đồng trả kết quả rõ ràng

```text
lookup_customer(id) -> Result<Optional<Customer>, LookupError>

Success(Some(customer))  // tìm thấy
Success(None)            // không có bản ghi tương ứng
Failure(error)           // không thể hoàn tất thao tác tra cứu
```

Đây là mô hình kiểu kết quả, không phải cú pháp của một ngôn ngữ cụ thể. Nó phân biệt ba trường hợp: tìm thấy, không tìm thấy và thao tác thất bại. Nếu API chỉ trả null cho cả ba, bên gọi sẽ khó quyết định có nên thử lại, báo người dùng hay xử lý như một trường hợp nghiệp vụ bình thường.

### Tránh sentinel mơ hồ

Nếu một hàm trả số nguyên và dùng -1 để báo lỗi, phải bảo đảm -1 không phải kết quả hợp lệ. Nếu miền giá trị có thể chứa mọi số nguyên, nên dùng kiểu kết quả có trạng thái hoặc một trường phân biệt.

### Tài liệu hóa vòng đời

Với API trả handle hoặc tham chiếu tới tài nguyên, cần nêu:

- Thời điểm tài nguyên được tạo và ai sở hữu.
- Thao tác nào đóng/giải phóng.
- Handle có thể dùng lại sau khi đóng không.
- Tham chiếu có còn hợp lệ sau khi container/owner bị hủy không.
- Có cần đồng bộ khi nhiều luồng truy cập không.

## 18. Dữ liệu rỗng ở ranh giới hệ thống và giao thức

Khi dữ liệu đi qua JSON, RPC, database, file hoặc message broker, trạng thái vắng mặt có thể được biểu diễn theo nhiều cách:

- Không có trường.
- Trường có giá trị null.
- Chuỗi rỗng.
- Mảng rỗng.
- Giá trị sentinel.
- Trạng thái lỗi/không tìm thấy được đặt trong envelope riêng.

Những cách này không đồng nghĩa.

| Biểu diễn | Ý nghĩa thường gặp | Cần tránh nhầm với |
| --- | --- | --- |
| Trường bị thiếu | Không được cung cấp hoặc không áp dụng | Yêu cầu xóa giá trị |
| Null | Có trường nhưng không có giá trị theo hợp đồng | Chuỗi rỗng hoặc giá trị mặc định |
| Chuỗi rỗng `""` | Có chuỗi với độ dài bằng 0 | Không có trường |
| Mảng rỗng `[]` | Có danh sách nhưng hiện không có phần tử | Không có danh sách |
| ID đặc biệt | Sentinel theo quy ước | ID hợp lệ có cùng giá trị |
| Error response | Thao tác không hoàn tất | Thành công nhưng không có kết quả |

Ví dụ, một danh sách người nhận rỗng có thể mang nghĩa «gửi cho không ai», trong khi trường người nhận bị thiếu có thể mang nghĩa «chưa chỉ định». API cần quy định rõ để bên gửi và bên nhận không hiểu khác nhau.

## 19. Chẩn đoán lỗi tham chiếu và identity

Khi một chương trình truy cập nhầm hoặc mất dữ liệu, hãy kiểm tra theo thứ tự:

1. **Giá trị hiện tại:** trường là null, missing, sentinel hay một giá trị có vẻ hợp lệ?
2. **Loại biểu diễn:** đó là pointer, reference, handle hay ID?
3. **Phạm vi:** địa chỉ thuộc không gian địa chỉ nào? Handle/ID thuộc process, session, namespace hay hệ thống nào?
4. **Vòng đời:** đối tượng đã được tạo chưa, còn sống không, đã đóng/thu hồi chưa?
5. **Quyền truy cập:** thành phần hiện tại có quyền đọc/ghi tài nguyên không?
6. **Aliasing:** có thành phần khác sửa hoặc giải phóng dữ liệu cùng lúc không?
7. **Identity:** đang so sánh nội dung hay cùng một thực thể?
8. **Nguồn dữ liệu:** nếu dùng ID để tra cứu, registry/database có trả đúng bản ghi và phiên bản không?

### Bằng chứng hữu ích

| Bằng chứng | Giúp xác định |
| --- | --- |
| Stack trace và điểm lỗi | Đường truy cập nào gây lỗi |
| Log tạo/đóng tài nguyên | Vòng đời và thứ tự thao tác |
| ID/handle cùng namespace | Tài nguyên nào đang được tham chiếu |
| Generation/version của handle | Token có cũ hoặc đã bị tái sử dụng không |
| Memory sanitizer hoặc runtime diagnostics | Use-after-free, out-of-bounds hoặc lỗi bộ nhớ |
| Request/correlation ID | Trạng thái nào được truyền qua các thành phần |
| Schema và payload thực tế | Missing, null và giá trị rỗng có bị diễn giải sai không |

Không nên log địa chỉ bộ nhớ hoặc token nhạy cảm một cách tùy tiện. Khi cần quan sát, dùng ID chẩn đoán đã được kiểm soát và tránh để log trở thành nguồn rò rỉ thông tin.

## 20. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Con trỏ chính là dữ liệu mà nó trỏ tới.» | Con trỏ là thông tin định vị; dữ liệu nằm ở nơi được định vị. |
| «Mọi tham chiếu đều là địa chỉ thô.» | Runtime có thể dùng handle, bảng đối tượng hoặc biểu diễn có metadata. |
| «Reference luôn không thể null.» | Điều này tùy hợp đồng của mô hình tham chiếu; có loại nullable và có loại không. |
| «Con trỏ khác null thì chắc chắn hợp lệ.» | Nó vẫn có thể dangling, out-of-bounds, stale hoặc không có quyền truy cập. |
| «Địa chỉ giống nhau nghĩa là cùng một đối tượng.» | Vùng nhớ có thể được tái sử dụng; identity không được suy ra chỉ từ địa chỉ. |
| «ID là địa chỉ của đối tượng.» | ID thường là khóa tra cứu hoặc định danh logic, không phải địa chỉ bộ nhớ. |
| «Hai đối tượng có giá trị bằng nhau là cùng một object.» | Value equality và identity equality là hai phép so sánh khác nhau. |
| «Null, missing và uninitialized đều giống nhau.» | Chúng mô tả các trạng thái khác nhau và cần cách xử lý riêng. |
| «Kiểm tra null là đủ để tránh lỗi bộ nhớ.» | Còn dangling, out-of-bounds, use-after-free, invalid handle và race condition. |
| «Garbage collector làm mọi tài nguyên tự đóng an toàn.» | GC quản lý bộ nhớ theo reachability; file, socket và lock thường cần vòng đời tường minh. |
| «Handle còn là số thì tài nguyên vẫn còn mở.» | Handle có thể đã đóng, bị thu hồi hoặc được tái sử dụng. |

## 21. Tự kiểm tra

**Câu 1.** Một biến chứa địa chỉ ảo của một đối tượng. Có thể kết luận giá trị đó chính là nội dung đối tượng không?

**Câu 2.** Hai biến có cùng nội dung dữ liệu nhưng được tạo thành hai đối tượng riêng. Value equality và identity equality có thể cho kết quả khác nhau như thế nào?

**Câu 3.** Một pointer khác null nhưng vùng nhớ đã được giải phóng. Trạng thái này được gọi là gì và vì sao kiểm tra null không phát hiện?

**Câu 4.** Một API nhận ID khách hàng và tra cứu trong database. ID có phải pointer tới cấu trúc khách hàng trong RAM không?

**Câu 5.** Một handle tệp vẫn được lưu trong biến sau khi tệp đã đóng. Có thể tiếp tục dùng handle đó không?

**Câu 6.** Trong một API cập nhật, trường bị thiếu có nghĩa «giữ nguyên», còn null có nghĩa «xóa». Vì sao cần phân biệt hai trạng thái?

**Câu 7.** Một đối tượng được garbage collector di chuyển sang vùng nhớ khác. Vì sao tham chiếu hợp lệ vẫn có thể truy cập đúng đối tượng?

**Câu 8.** Một hàm trả null khi không tìm thấy bản ghi và cũng trả null khi database gặp lỗi. Thiết kế này có nhược điểm gì?

### Gợi ý đáp án

1. **Không.** Địa chỉ định vị vùng dữ liệu; muốn đọc nội dung phải truy cập vùng nhớ hợp lệ theo quyền và vòng đời.
2. Value equality có thể là **true** vì nội dung bằng nhau; identity equality có thể là **false** vì hai đối tượng khác nhau.
3. **Dangling pointer/reference.** Giá trị không null nhưng đối tượng đã hết vòng đời; kiểm tra null chỉ phát hiện trường hợp không có đích theo quy ước null.
4. **Không.** ID là định danh logic dùng để tra cứu; đối tượng có thể nằm trong database, cache hoặc vùng nhớ khác.
5. Không nên. Handle đã đóng có thể không còn hợp lệ hoặc đã được tái sử dụng; cần tuân theo hợp đồng API và xử lý lỗi.
6. Vì hai trạng thái có ý nghĩa nghiệp vụ khác nhau; gộp chúng có thể vô tình xóa dữ liệu khi bên gọi chỉ muốn giữ nguyên.
7. Runtime quản lý tham chiếu và cập nhật/gián tiếp hóa cách định vị đối tượng; identity giữ nguyên dù vị trí thay đổi.
8. Bên gọi không phân biệt được **không tìm thấy** với **lỗi thao tác**; nó có thể bỏ qua lỗi hoặc retry không đúng. Nên dùng kết quả có trạng thái rõ ràng.

## 22. Ghi nhớ

Khi gặp một giá trị dùng để truy cập hoặc nhận biết dữ liệu, hãy hỏi:

1. Nó là **địa chỉ/con trỏ**, **tham chiếu**, **handle** hay **định danh**?
2. Nó chỉ vị trí hiện tại hay nhận biết identity ổn định của một thực thể?
3. Đối tượng/tài nguyên còn sống và còn quyền truy cập không?
4. Nhiều biến có thể cùng truy cập dữ liệu đó không, và ai chịu trách nhiệm vòng đời?
5. Giá trị rỗng có nghĩa gì trong hợp đồng: chưa chỉ định, không tìm thấy, đã xóa hay thao tác thất bại?

Con trỏ và tham chiếu cung cấp cách truy cập dữ liệu; handle cung cấp cách truy cập tài nguyên qua một lớp quản lý; định danh giúp phân biệt hoặc tra cứu thực thể. Null chỉ là một trạng thái vắng mặt theo hợp đồng, không chứng minh rằng một tham chiếu khác null đang hợp lệ. Phân biệt các khái niệm này giúp thiết kế API rõ ràng, quản lý vòng đời, tránh lỗi bộ nhớ và hiểu cách **runtime của chương trình/phần mềm nói chung** biểu diễn cũng như truy cập dữ liệu.
