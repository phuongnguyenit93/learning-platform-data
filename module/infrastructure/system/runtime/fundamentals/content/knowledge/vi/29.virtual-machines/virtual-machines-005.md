# Siêu dữ liệu, thông tin kiểu và các kiểm tra khi chạy

Một máy ảo hoặc runtime thường cần nhiều thông tin hơn các byte lệnh và dữ liệu mà chương trình trực tiếp xử lý. Nó cần biết một vùng mã thuộc module nào, một đối tượng có kiểu gì, trường dữ liệu nằm ở đâu, phương thức nào có thể được gọi, một tham chiếu có hợp lệ hay không và thao tác hiện tại có vi phạm quy tắc an toàn nào không. Những thông tin mô tả này được gọi chung là **siêu dữ liệu** (*metadata*).

**Thông tin kiểu** (*type information*) là một phần quan trọng của metadata. Nó mô tả loại giá trị hoặc đối tượng, cấu trúc dữ liệu, quan hệ giữa các kiểu và những thao tác được phép. Runtime có thể dùng thông tin này để kiểm tra ép kiểu, truy cập trường, gọi phương thức động, kiểm tra giới hạn mảng, hỗ trợ reflection, quản lý bộ nhớ và chẩn đoán lỗi.

Metadata và runtime checks tạo nên một phần của hợp đồng thực thi. Chúng giúp runtime xác minh một thao tác có hợp lệ theo mô hình của nó hay không, nhưng cũng tiêu tốn bộ nhớ và thời gian. Metadata thiếu, sai phiên bản hoặc bị hỏng có thể làm chương trình chạy sai, từ chối module hợp lệ hoặc tạo lỗ hổng an toàn.

Bài học thuộc chương **Máy ảo** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Trọng tâm là vai trò của metadata và type information trong môi trường thực thi, cách runtime sử dụng chúng và những kiểm tra được thực hiện khi chương trình đang chạy.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích metadata là gì và vì sao runtime cần metadata ngoài mã lệnh.
2. Phân biệt metadata của module, mã thực thi, kiểu dữ liệu, đối tượng và frame đang chạy.
3. Mô tả nội dung thường có trong type descriptor và object metadata.
4. Giải thích runtime type information, reflection và dynamic dispatch.
5. Phân biệt kiểm tra tĩnh, xác minh mã trước khi chạy và runtime checks.
6. Nhận diện các kiểm tra kiểu, ép kiểu, null, bounds, access và arithmetic.
7. Giải thích stack map, source map và metadata phục vụ GC hoặc chẩn đoán.
8. Mô tả vòng đời, caching, unloading và versioning của metadata.
9. Đánh giá chi phí hiệu năng, bộ nhớ và rủi ro bảo mật của runtime checks.
10. Đề xuất cách kiểm thử metadata và các đường kiểm tra khi chạy.

## 1. Metadata trong môi trường thực thi

**Metadata** là dữ liệu mô tả dữ liệu, mã hoặc tài nguyên khác. Nó giúp runtime hiểu cách diễn giải, xác minh, liên kết và quản lý những gì đang được thực thi.

Một chương trình có thể chứa:
- Mã lệnh hoặc bytecode.
- Hằng số và dữ liệu tĩnh.
- Mô tả module và dependency.
- Mô tả kiểu và cấu trúc đối tượng.
- Bảng symbol và thông tin liên kết.
- Thông tin phương thức, trường và quyền truy cập.
- Bản đồ vị trí tham chiếu trong stack.
- Thông tin debug, source location và exception.
- Thông tin phiên bản, capability và chữ ký.

Không phải runtime nào cũng giữ mọi loại metadata. Một số metadata chỉ tồn tại khi build hoặc load; một số được giữ trong suốt thời gian chạy; một số có thể bị loại bỏ sau khi runtime đã hoàn tất việc xác minh hoặc tối ưu.

### 1.1. Metadata khác dữ liệu nghiệp vụ

Ví dụ một đối tượng người dùng có thể chứa dữ liệu nghiệp vụ như mã định danh, tên và trạng thái. Metadata của đối tượng hoặc kiểu có thể mô tả:
- Đối tượng thuộc type descriptor nào.
- Trường tên nằm ở offset nào.
- Trường mã định danh có kiểu biểu diễn gì.
- Phương thức nào có thể được gọi.
- Kiểu có quan hệ kế thừa hoặc triển khai interface nào.
- Đối tượng có thể được runtime di chuyển hoặc thu hồi thế nào.

Metadata không phải nội dung nghiệp vụ của người dùng. Nó mô tả cách runtime hiểu và quản lý dữ liệu đó.

### 1.2. Metadata có thể được lưu ở nhiều nơi

| Vị trí | Ví dụ metadata | Mục đích |
| --- | --- | --- |
| Artifact/module | Module identity, dependency, export, version. | Load và liên kết thành phần. |
| Code section | Stack map, exception table, source location. | Xác minh và thực thi mã. |
| Type table | Type identity, field layout, method signature. | Kiểm tra kiểu và dispatch. |
| Object header | Type reference, lock state hoặc GC state tùy runtime. | Nhận diện và quản lý object. |
| Runtime registry | Loaded module, class/type cache, handle table. | Tra cứu và quản lý vòng đời. |
| Debug data | File, dòng, symbol và inline frame. | Chẩn đoán và profiling. |

Metadata có thể nằm trong file, vùng nhớ riêng, header của object, bảng runtime hoặc được tạo ra trong lúc load. Cách bố trí là chi tiết triển khai; ý nghĩa và độ tin cậy của thông tin mới là điều quan trọng.

### 1.3. Đường đi từ artifact tới runtime

```mermaid
flowchart TD
    A["Artifact / module"] --> B["Đọc metadata"]
    B --> C["Kiểm tra cấu trúc và phiên bản"]
    C --> D["Tạo runtime descriptors"]
    D --> E["Liên kết dependency và mã"]
    E --> F["Thực thi chương trình"]
    F --> G["Runtime checks / dispatch / GC"]
    G --> H["Cập nhật cache và trạng thái runtime"]
```

Metadata thường được đọc hoặc tạo trong quá trình load. Sau đó, runtime có thể giữ descriptor đã chuẩn hóa để không phải phân tích lại dữ liệu gốc mỗi lần thực hiện một thao tác.

## 2. Các nhóm metadata thường gặp

Metadata có nhiều phạm vi. Phân loại theo đối tượng được mô tả giúp xác định ai tạo ra, ai dùng và khi nào có thể giải phóng.

### 2.1. Module metadata

Module metadata mô tả một đơn vị có thể nạp, liên kết hoặc quản lý độc lập:
- Tên hoặc identity của module.
- Phiên bản và ABI compatibility.
- Dependency và import/export.
- Entry point.
- Quyền hoặc capability yêu cầu.
- Bản mô tả resource.
- Checksum, signature hoặc thông tin nguồn gốc nếu có.

Runtime dùng nó để quyết định module có thể được nạp hay không, dependency nào cần có và symbol nào được cung cấp cho module khác.

### 2.2. Code metadata

Code metadata mô tả cấu trúc và cách diễn giải mã:
- Ranh giới function hoặc method.
- Kích thước và vị trí code block.
- Exception handler table.
- Stack map hoặc safepoint map.
- Source location.
- Thông tin inline hoặc optimization.
- Kiểu đầu vào/đầu ra của một số instruction hoặc function.

Code metadata có thể hỗ trợ verifier, interpreter, JIT compiler, garbage collector, debugger và profiler.

### 2.3. Type metadata

Type metadata mô tả loại giá trị:
- Type identity.
- Kind: primitive, record, array, reference, interface hoặc loại khác.
- Kích thước và alignment nếu có layout cố định.
- Danh sách trường và offset.
- Method signature.
- Quan hệ base type/interface.
- Quy tắc generic hoặc parameterized type nếu runtime giữ thông tin đó.
- Quy tắc truy cập và thuộc tính.

Không phải type nào cũng có kích thước cố định. Một kiểu tham chiếu có thể chỉ biểu diễn một handle; một kiểu động có thể cần descriptor chứa thông tin bổ sung.

### 2.4. Object metadata

Object metadata gắn với một instance cụ thể hoặc vùng dữ liệu:
- Type descriptor reference.
- Trạng thái lock hoặc synchronization nếu runtime dùng object header cho mục đích này.
- GC mark/age/generation bits tùy collector.
- Hash hoặc identity token nếu cần.
- Trạng thái forwarding khi object được di chuyển trong một số collector.

Không nên giả định mọi object đều có cùng một object header hoặc tất cả runtime lưu GC state trong header. Có runtime dùng side table, handle table hoặc metadata tách rời.

### 2.5. Execution metadata

Execution metadata gắn với hoạt động đang diễn ra:
- Stack frame layout.
- Vị trí instruction pointer.
- Register map.
- Local variable location.
- Exception state.
- Continuation hoặc coroutine state.
- Safepoint information.

Runtime dùng nó để chuyển điều khiển, unwind stack, dừng thread an toàn, thu gom bộ nhớ hoặc khôi phục thực thi.

### 2.6. Debug và diagnostic metadata

Thông tin debug có thể ánh xạ địa chỉ mã đã biên dịch về source file, line, symbol hoặc inline frame. Nó giúp:
- Tạo stack trace.
- Đặt breakpoint.
- Hiển thị biến cục bộ nếu còn thông tin.
- Phân tích crash dump.
- Đo thời gian theo function hoặc source location.

Debug metadata có thể bị loại bỏ trong bản build tối ưu hoặc production để giảm kích thước. Điều đó không có nghĩa runtime metadata thiết yếu cho an toàn cũng có thể bị loại bỏ tùy tiện.

## 3. Type descriptor và thông tin kiểu

**Type descriptor** là cấu trúc runtime mô tả một kiểu. Runtime có thể dùng descriptor để xác định cách diễn giải một giá trị, kiểm tra tương thích kiểu và thực hiện thao tác trên object.

### 3.1. Nội dung của type descriptor

Một descriptor khái niệm có thể chứa:

| Trường | Ý nghĩa |
| --- | --- |
| Type ID | Định danh kiểu trong một runtime/module domain. |
| Kind | Loại kiểu: scalar, array, record, reference, interface... |
| Size | Kích thước instance nếu cố định. |
| Alignment | Yêu cầu căn chỉnh dữ liệu. |
| Field table | Tên/ID, type và offset của trường. |
| Method table | Method signature và entry hoặc dispatch slot. |
| Base/interface relation | Quan hệ với kiểu khác. |
| Flags | Abstract, final, value/reference hoặc thuộc tính khác. |
| Version/module owner | Nguồn gốc và phiên bản định nghĩa kiểu. |

Đây là mô hình tổng quát. Runtime cụ thể có thể dùng nhiều bảng liên kết, descriptor nén hoặc mã hóa thông tin thành index thay vì lưu đủ các trường như bảng.

### 3.2. Type identity

Hai kiểu có cùng tên không nhất thiết là cùng một kiểu. Identity có thể phụ thuộc:
- Module hoặc assembly đã định nghĩa kiểu.
- Loader context hoặc namespace.
- Version.
- Type parameters.
- Runtime-generated identity.
- Quy tắc structural hay nominal typing của hệ thống.

Ví dụ hai module độc lập cùng định nghĩa một kiểu tên Record nhưng layout hoặc ý nghĩa khác nhau. So sánh chỉ theo tên có thể dẫn tới chấp nhận sai.

### 3.3. Nominal và structural type ở mức khái niệm

- **Nominal identity:** hai kiểu được xem là tương thích dựa trên identity hoặc quan hệ khai báo.
- **Structural compatibility:** hai kiểu có thể được xem là tương thích nếu cấu trúc và các thao tác cần thiết phù hợp theo quy tắc.

Runtime không nhất thiết tự quyết định toàn bộ compatibility. Một số quy tắc được verifier hoặc compiler kiểm tra trước khi chạy; runtime giữ metadata để thực hiện các phép kiểm tra còn lại.

### 3.4. Layout và offset

Nếu type descriptor mô tả một record có nhiều trường, nó có thể cung cấp offset để runtime hoặc mã đã biên dịch truy cập trường. Offset phải khớp layout thực tế của object.

Nếu metadata nói trường nằm ở offset 16 nhưng object được cấp phát theo layout khác, runtime có thể đọc nhầm dữ liệu hoặc ghi ra ngoài vùng hợp lệ. Do đó layout metadata phải được tạo, kiểm tra và sử dụng nhất quán.

### 3.5. Type metadata không phải object data

Descriptor mô tả kiểu; object chứa giá trị của một instance. Nhiều object có thể cùng tham chiếu một descriptor.

```mermaid
flowchart TD
    T["Type descriptor: Customer"] --> A["Object instance A"]
    T --> B["Object instance B"]
    T --> C["Object instance C"]
    A --> D["Field values A"]
    B --> E["Field values B"]
    C --> F["Field values C"]
```

Cách tách này giúp tránh lặp lại toàn bộ method table hoặc field metadata trong từng object. Tuy nhiên, object vẫn cần một cách để runtime xác định descriptor tương ứng, trực tiếp hoặc gián tiếp.

## 4. Object layout và object header

Object layout là cách các trường dữ liệu được bố trí trong vùng nhớ của instance. Runtime cần biết layout để truy cập trường, thực hiện type check, quét tham chiếu hoặc di chuyển object.

### 4.1. Một object có thể gồm những phần nào?

Mô hình khái niệm:

```text
+------------------------------+
| Object metadata / type ref   |
+------------------------------+
| Runtime state (optional)     |
+------------------------------+
| Field 1                      |
+------------------------------+
| Field 2                      |
+------------------------------+
| Reference fields             |
+------------------------------+
| Padding / alignment          |
+------------------------------+
```

Bố cục thực tế phụ thuộc runtime, architecture, collector và loại object. Một số hệ thống dùng object header; một số dùng side metadata hoặc handle indirection.

### 4.2. Object header

Object header có thể lưu type pointer, mark bits, lock state, identity hash hoặc thông tin GC. Header giúp runtime nhanh chóng nhận diện object và quản lý các thao tác chung.

Header cũng có chi phí: mỗi object tốn thêm byte, có thể ảnh hưởng cache locality và memory footprint. Một runtime có thể tối ưu header theo kích thước object hoặc dùng side table để cân bằng chi phí.

### 4.3. Array metadata

Array thường cần metadata ngoài payload:
- Element type.
- Length.
- Rank/dimension nếu là array nhiều chiều.
- Stride hoặc layout.
- Flags về mutability hoặc storage representation nếu runtime hỗ trợ.

Bounds check dùng length để xác minh index. GC có thể dùng element type để biết phần tử nào là reference cần quét.

### 4.4. Layout có thể thay đổi theo runtime

Một kiểu dữ liệu có thể được biểu diễn khác nhau giữa:
- 32-bit và 64-bit.
- Runtime debug và optimized.
- Object reference và value representation.
- Managed heap và native memory.
- Phiên bản runtime hoặc ABI.

Không nên serialize object bằng cách ghi nguyên byte layout nội bộ trừ khi định dạng đó được thiết kế như một wire/storage format có version rõ ràng.

## 5. Method metadata và dynamic dispatch

Metadata không chỉ mô tả dữ liệu; nó còn mô tả hành vi có thể gọi. Runtime cần tìm implementation phù hợp khi lời gọi phụ thuộc kiểu thực tế của đối tượng.

### 5.1. Method descriptor

Một method descriptor có thể mô tả:
- Method identity hoặc name.
- Số lượng và kiểu tham số.
- Kiểu trả về.
- Access flags.
- Static/instance semantics.
- Exception hoặc effect metadata nếu hệ thống hỗ trợ.
- Entry point hoặc dispatch slot.
- Owner type.

Runtime có thể dùng descriptor để xác minh lời gọi, reflection hoặc tìm đúng method implementation.

### 5.2. Static dispatch và dynamic dispatch

- **Static dispatch:** implementation được xác định trước hoặc tại thời điểm compile/link dựa trên thông tin đã biết.
- **Dynamic dispatch:** implementation được chọn khi chạy dựa trên kiểu thực tế hoặc descriptor của đối tượng.

Dynamic dispatch thường cần một bảng method hoặc cơ chế tra cứu tương đương.

### 5.3. Vtable và interface table

Một số runtime dùng virtual method table (vtable) hoặc interface table. Đây là cấu trúc tra cứu entry của method theo slot hoặc interface identity.

```mermaid
flowchart TD
    C["Call site: invoke method slot 2"] --> O["Object"]
    O --> T["Type descriptor"]
    T --> V["Method dispatch table"]
    V --> M["Implementation entry"]
    M --> R["Execute method"]
```

Đây là mô hình khái niệm. Runtime có thể dùng inline cache, lookup cache, interface dispatch table hoặc direct call sau khi chứng minh kiểu không đổi.

### 5.4. Dynamic dispatch và cache

Tra cứu method mỗi lần gọi có thể tốn chi phí. Runtime có thể cache kết quả tại call site:
- Monomorphic: call site thường thấy một kiểu.
- Polymorphic: call site thấy một tập nhỏ kiểu.
- Megamorphic: call site thấy nhiều kiểu khác nhau.

Cache cần được vô hiệu hóa hoặc cập nhật khi module/type được nạp, thay thế hoặc unload. Nếu cache giữ entry trỏ tới code đã unload, lời gọi có thể nhảy tới địa chỉ không còn hợp lệ.

### 5.5. Type metadata và interface compatibility

Khi một object được dùng qua interface hoặc protocol, runtime có thể kiểm tra descriptor của object có cung cấp các method cần thiết hay không. Việc kiểm tra có thể diễn ra khi load, verify, cast hoặc dispatch tùy mô hình.

Không phải mọi hệ thống dùng class inheritance. Metadata có thể mô tả interface, trait, protocol, capability hoặc bảng function tương đương.

## 6. Runtime Type Information và Reflection

**Runtime Type Information (RTTI)** là thông tin kiểu còn khả dụng khi chương trình chạy. **Reflection** là khả năng quan sát hoặc thao tác một phần cấu trúc chương trình thông qua metadata runtime.

### 6.1. RTTI dùng để làm gì?

- Kiểm tra kiểu thực tế của object.
- Xác minh phép cast.
- Xác định interface được hỗ trợ.
- Chọn handler theo loại dữ liệu.
- Hỗ trợ serializer/deserializer.
- Hỗ trợ debugger và diagnostic.
- Kiểm tra plugin hoặc module có cung cấp capability cần thiết không.

RTTI có thể đầy đủ hoặc chỉ giữ một phần thông tin. Một số runtime loại bỏ tên trường hoặc method để giảm metadata; vẫn có thể giữ type identity và layout cần cho thực thi.

### 6.2. Reflection

Reflection có thể cho phép chương trình:
- Liệt kê kiểu hoặc method.
- Đọc metadata của field.
- Tạo instance theo type descriptor.
- Gọi method theo tên hoặc descriptor.
- Đọc annotation/attribute.
- Kiểm tra module và dependency.

Reflection mạnh nhưng có thể làm tăng metadata cần giữ, giảm khả năng tối ưu và mở rộng bề mặt truy cập. Một hệ thống có thể giới hạn reflection hoặc yêu cầu đăng ký trước các kiểu được phép truy vấn.

### 6.3. Reflection không đồng nghĩa sửa mọi thứ

Có runtime chỉ cho phép đọc metadata; có runtime cho phép tạo object hoặc gọi method động; có hệ thống hỗ trợ thay đổi cấu trúc hoặc nạp module khi chạy. Những quyền này khác nhau.

Việc metadata có thể được đọc không có nghĩa mọi trường có thể sửa an toàn hoặc mọi method có thể gọi mà không cần kiểm tra quyền, trạng thái và lifetime.

### 6.4. Metadata trimming và reflection

Nếu build process loại bỏ metadata được cho là không dùng tới, reflection có thể không tìm thấy kiểu hoặc method mà chương trình chỉ truy cập theo tên động.

Ứng dụng dùng reflection, plugin hoặc serializer cần khai báo dependency metadata hoặc có cơ chế preserve/registration phù hợp. Đây là một đánh đổi giữa kích thước artifact, khả năng tối ưu và tính linh hoạt khi chạy.

## 7. Kiểm tra kiểu khi chạy

Runtime checks xác minh thao tác đang thực hiện có phù hợp với kiểu và trạng thái thực tế không. Chúng bổ sung cho các kiểm tra đã thực hiện trước khi chạy.

### 7.1. Type check

Type check xác minh một giá trị hoặc object có thuộc kiểu mong đợi hoặc tương thích theo quy tắc runtime hay không.

Ví dụ:
- Một handler yêu cầu object triển khai interface cụ thể.
- Một giá trị nhận từ module khác cần được xác minh trước khi dùng.
- Một message được deserialize thành type đã đăng ký.
- Một dynamic call cần xác định method tương ứng.

Nếu type check thất bại, runtime có thể trả lỗi, ném exception, từ chối module hoặc chuyển sang nhánh xử lý khác tùy hợp đồng.

### 7.2. Cast check

Cast chuyển một giá trị từ cách nhìn kiểu này sang kiểu khác. Có cast chỉ thay đổi cách diễn giải mà không cần kiểm tra runtime; có cast yêu cầu xác minh type identity hoặc layout.

**Checked cast** kiểm tra tương thích và báo lỗi nếu không hợp lệ. **Unchecked cast** bỏ qua một phần kiểm tra và đặt trách nhiệm lên caller; dùng sai có thể dẫn tới truy cập dữ liệu không hợp lệ hoặc lỗi muộn hơn.

### 7.3. Null/reference check

Nếu một thao tác yêu cầu reference hợp lệ, runtime có thể kiểm tra reference có null hay không trước khi truy cập. Null check giúp biến lỗi truy cập thành lỗi có thể nhận diện rõ tại điểm thực hiện.

Một số runtime dùng null sentinel; một số dùng handle hoặc tagged representation. Cách kiểm tra phụ thuộc representation, nhưng ý nghĩa là không được dereference một tham chiếu không trỏ tới object hợp lệ.

### 7.4. Bounds check

Bounds check xác minh index nằm trong phạm vi hợp lệ của array hoặc vùng dữ liệu có giới hạn.

Điều kiện cơ bản với array có length N là index phải không âm và nhỏ hơn N. Kiểm tra này ngăn đọc/ghi ngoài vùng dữ liệu theo semantics của runtime.

### 7.5. Access check

Access check xác minh caller có quyền truy cập field, method, module hoặc resource theo visibility/capability policy. Một số quyền được xác minh lúc load hoặc link; một số có thể cần kiểm tra khi chạy vì identity hoặc capability chỉ biết lúc đó.

Access control không nên chỉ dựa vào tên method hoặc metadata do caller tự khai báo. Runtime cần dựa trên nguồn metadata đáng tin cậy và policy thực thi.

### 7.6. Arithmetic và conversion check

Runtime có thể kiểm tra:
- Integer overflow hoặc underflow.
- Chia cho zero.
- Chuyển đổi số mất dữ liệu.
- Chuyển đổi float không hợp lệ.
- Kích thước cấp phát vượt giới hạn.
- Tính toán offset hoặc length bị overflow.

Không phải runtime nào cũng kiểm tra mọi trường hợp. Một số phép toán có semantics wraparound; một số báo lỗi; một số dựa vào caller. Cần hiểu hợp đồng thay vì giả định tất cả arithmetic đều được bảo vệ.

## 8. Bounds, null và type check trong một thao tác

Một thao tác truy cập dữ liệu có thể cần nhiều lớp kiểm tra:
1. Reference có null không?
2. Object có còn hợp lệ và thuộc runtime domain hiện tại không?
3. Type có cho phép truy cập field này không?
4. Offset có nằm trong layout không?
5. Index có nằm trong bounds không?
6. Caller có quyền thực hiện thao tác không?

Không phải mọi thao tác đều cần tất cả các bước; compiler hoặc verifier có thể chứng minh trước một số điều kiện. Runtime có thể loại bỏ check dư thừa nếu có bằng chứng an toàn.

### 8.1. Ví dụ truy cập phần tử

```text
function read_item(array_ref, index):
    if array_ref is null:
        fail_null_reference()

    if index < 0 or index >= array_ref.length:
        fail_bounds()

    return array_ref.data[index]
```

Đây là giả mã mô tả hai kiểm tra phổ biến. Trong runtime thực tế, null check hoặc bounds check có thể được gộp, chuyển vị trí hoặc loại bỏ nếu compiler chứng minh điều kiện đã đúng.

### 8.2. Thứ tự kiểm tra và lỗi quan sát được

Nếu nhiều điều kiện cùng sai, thứ tự check có thể quyết định loại lỗi được báo trước. Một runtime có thể quy định thứ tự cụ thể; một runtime khác cho phép compiler tối ưu miễn là vẫn giữ semantics được cam kết.

Khi debug, cần phân biệt lỗi gốc với nơi check phát hiện lỗi. Một index sai có thể được tạo từ phép tính overflow ở bước trước.

### 8.3. Check elimination

Compiler hoặc JIT có thể loại bỏ check khi chứng minh được:
- Reference không null trong phạm vi.
- Index nằm trong bounds.
- Kiểu đã được xác minh.
- Method target không thay đổi.
- Quyền truy cập đã được xác minh trước đó.

Check elimination giúp hiệu năng nhưng cần giữ invariant và assumptions hợp lệ. Nếu assumption bị invalidated do dynamic loading hoặc deoptimization, runtime cần quay lại đường thực thi an toàn.

## 9. Verifier và runtime checks

Một số kiểm tra được thực hiện trước khi mã chạy; một số cần thực hiện ngay tại thời điểm thao tác.

### 9.1. Verification trước khi thực thi

Verifier có thể kiểm tra:
- Cấu trúc bytecode hoặc instruction hợp lệ.
- Stack depth và loại giá trị trên stack.
- Branch target hợp lệ.
- Kiểu tham số và kết quả nhất quán.
- Quyền truy cập ở mức có thể xác minh.
- Không có đường điều khiển đi vào vùng dữ liệu không hợp lệ.
- Metadata và code section nhất quán.

Verification giúp từ chối artifact sai trước khi thực thi. Nhưng nó không thể biết mọi giá trị động hoặc trạng thái môi trường sẽ xuất hiện về sau.

### 9.2. Runtime checks

Runtime checks xử lý những điều chỉ có thể biết khi chạy:
- Giá trị thực tế có đúng kiểu không.
- Index hiện tại có trong bounds không.
- Reference có null không.
- Handle còn sống không.
- Quyền/capability hiện tại còn hợp lệ không.
- Một thao tác có vượt giới hạn tài nguyên không.

### 9.3. So sánh

| Tiêu chí | Verification trước khi chạy | Runtime check |
| --- | --- | --- |
| Thời điểm | Load, link hoặc verify phase. | Khi thao tác đang thực hiện. |
| Dữ liệu | Cấu trúc mã và metadata tĩnh. | Giá trị, object và trạng thái hiện tại. |
| Mục tiêu | Loại artifact không hợp lệ trước khi chạy. | Bảo vệ thao tác phụ thuộc dữ liệu động. |
| Chi phí | Có thể trả trước khi chạy. | Có thể phát sinh trên đường thực thi. |
| Giới hạn | Không biết mọi giá trị tương lai. | Có thể làm tăng latency và cần xử lý lỗi khi chạy. |

Hai lớp bổ sung nhau. Runtime không nên dựa vào runtime checks để thay thế mọi xác minh cấu trúc mã, cũng không thể giả định verifier đã chứng minh mọi dữ liệu động đều hợp lệ.

## 10. Stack map, safepoint và metadata cho quản lý bộ nhớ

Garbage collector hoặc cơ chế quản lý bộ nhớ cần biết vùng nhớ nào đang chứa reference hợp lệ. Với mã đã biên dịch, thông tin này không phải lúc nào cũng suy ra dễ dàng chỉ từ byte lệnh.

### 10.1. Stack map

Stack map mô tả tại một số điểm thực thi, vị trí nào trong stack/register chứa reference cần được runtime xem xét. Nó có thể được dùng để:
- Tìm object còn sống.
- Di chuyển object trong moving collector.
- Cập nhật reference sau khi object di chuyển.
- Dừng và quét thread tại safepoint.

### 10.2. Safepoint

Safepoint là điểm mà runtime có thể phối hợp để thực hiện một số thao tác toàn cục như GC, deoptimization hoặc profiling. Tại safepoint, runtime có thể biết trạng thái frame và vị trí reference theo metadata.

Không phải mọi runtime đều dùng safepoint theo cùng cách. Một số collector dùng handshake hoặc concurrent scanning; ý tưởng chung là runtime cần trạng thái thực thi đủ chính xác để quản lý object an toàn.

### 10.3. Metadata sai có thể gây lỗi bộ nhớ

Nếu stack map khai báo sai một vị trí là reference hoặc bỏ sót reference:
- GC có thể bỏ thu hồi object còn sống.
- GC có thể diễn giải dữ liệu số như pointer.
- Moving collector có thể không cập nhật reference.
- Object có thể bị thu hồi quá sớm hoặc bị giữ lại lâu hơn.

Do đó stack map và metadata GC phải khớp với code version và layout thực tế.

### 10.4. Metadata cho object graph

Type descriptor có thể giúp collector biết trường nào là reference. Với object có nhiều loại trường, collector cần phân biệt pointer với scalar. Metadata này cho phép quét object graph mà không cần đoán dựa trên giá trị byte.

## 11. Metadata cho exception, stack trace và debug

Runtime cần metadata để giải thích điều gì đã xảy ra khi có lỗi hoặc khi debugger dừng chương trình.

### 11.1. Exception table

Code metadata có thể mô tả vùng instruction được bảo vệ và handler tương ứng. Khi lỗi xảy ra, runtime tìm handler phù hợp theo vị trí thực thi và loại lỗi.

### 11.2. Unwind metadata

Unwind metadata mô tả cách khôi phục frame trước đó hoặc tìm thông tin caller. Nó có thể được dùng cho exception propagation, stack trace, profiler và crash diagnostics.

### 11.3. Source mapping

Mã đã biên dịch hoặc JIT có thể không còn tương ứng trực tiếp từng instruction với dòng source. Source mapping giúp ánh xạ địa chỉ thực thi về file, dòng, function hoặc inline frame.

### 11.4. Local variable metadata

Debugger có thể cần biết biến local nằm ở stack slot, register hay vị trí khác. Tối ưu hóa có thể làm biến bị loại bỏ, gộp hoặc không còn có một vị trí duy nhất. Vì vậy, debug metadata có thể không cung cấp giá trị chính xác cho mọi biến tại mọi thời điểm.

### 11.5. Debug metadata không phải lúc nào cũng có trong production

Bản build production có thể giữ một phần symbol hoặc source mapping bên ngoài artifact để giảm kích thước. Khi cần chẩn đoán crash, phải giữ đúng build identity để ghép symbol với binary tương ứng.

## 12. Metadata lifecycle: tạo, nạp, cache và giải phóng

Metadata có vòng đời riêng. Một type descriptor có thể được tạo khi module load, dùng trong suốt quá trình chạy và chỉ được giải phóng khi không còn object, code hoặc callback phụ thuộc.

### 12.1. Các giai đoạn

```mermaid
flowchart TD
    A["Build metadata"] --> B["Load artifact"]
    B --> C["Parse / validate"]
    C --> D["Create runtime descriptors"]
    D --> E["Register type and symbols"]
    E --> F["Execute / cache lookups"]
    F --> G["Invalidate dependent caches"]
    G --> H["Unload when no longer referenced"]
    H --> I["Release metadata memory"]
```

### 12.2. Metadata cache

Runtime có thể cache:
- Type lookup.
- Method dispatch.
- Symbol resolution.
- Reflection result.
- Layout/field offset.
- Permission/capability check.
- Parsed metadata.

Cache giúp giảm tra cứu lặp nhưng cần invalidation khi module hoặc type thay đổi. Cache stale có thể trỏ tới method đã unload hoặc trả quyền truy cập không còn hợp lệ.

### 12.3. Module unloading

Nếu runtime hỗ trợ unload module, cần xác định không còn:
- Object có type thuộc module đó.
- Method đang chạy trong code module.
- Callback/function pointer trỏ vào module.
- Stack frame hoặc continuation phụ thuộc code.
- Descriptor đang được cache hoặc reflection handle tham chiếu.
- Native resource được module quản lý.

Unloading chỉ an toàn khi mọi dependency và borrower đã được drain hoặc vô hiệu hóa.

### 12.4. Metadata lifetime và object lifetime

Type descriptor có thể phải sống lâu hơn một object instance. Nếu object còn tồn tại mà descriptor đã bị giải phóng, runtime không thể xác định layout hoặc method phù hợp. Ngược lại, descriptor có thể tồn tại lâu hơn object do cache hoặc module registry giữ reference.

Cần ownership hoặc reference tracking rõ giữa module, descriptor, object và cache.

## 13. Metadata versioning và tương thích

Metadata được tạo bởi compiler, build tool hoặc module khác có thể được đọc bởi runtime phiên bản khác. Hai phía cần thống nhất schema và semantics.

### 13.1. Schema version

Metadata format cần version để runtime biết:
- Cách đọc field.
- Field nào bắt buộc.
- Giá trị mặc định của field mới.
- Cách bỏ qua field không biết.
- Các feature nào được hỗ trợ.
- Cấu trúc nào đã bị deprecated.

### 13.2. Compatibility

Có thể phân biệt:
- **Backward compatibility:** runtime mới đọc được metadata cũ.
- **Forward compatibility:** runtime cũ xử lý được metadata mới trong phạm vi quy định.
- **Semantic compatibility:** cùng field nhưng ý nghĩa không bị đổi theo cách phá hành vi.

Không nên cho rằng chỉ cần bỏ qua field lạ là forward compatible. Field mới có thể thay đổi semantics hoặc là bắt buộc để bảo đảm an toàn.

### 13.3. Type identity qua phiên bản

Một kiểu được định nghĩa lại có thể giữ tên nhưng đổi field layout, method contract hoặc semantics. Runtime cần xác định identity và compatibility theo version/module context, không chỉ so tên.

### 13.4. Cache và version

Cache key nên bao gồm đủ identity/version/generation để không tái sử dụng kết quả tra cứu của module cũ cho module mới. Khi reload hoặc hot swap, invalidation cần diễn ra trước khi code/metadata cũ bị giải phóng.

## 14. Runtime checks và chi phí hiệu năng

Runtime checks tăng độ an toàn và khả năng chẩn đoán nhưng có thể thêm instruction, branch, memory lookup hoặc synchronization.

### 14.1. Các nguồn chi phí

- Null check trước khi dereference.
- Bounds check trước khi truy cập array.
- Type lookup hoặc cast validation.
- Access control check.
- Dynamic dispatch qua bảng method.
- Handle validation.
- Metadata lookup và cache miss.
- Synchronization khi metadata được nạp hoặc cập nhật.
- Exception construction khi check thất bại.

### 14.2. Check elimination và hoisting

Compiler/JIT có thể:
- Loại bỏ check đã được chứng minh.
- Đưa check ra ngoài loop nếu điều kiện không đổi.
- Gộp nhiều bounds check.
- Dùng inline cache cho dynamic dispatch.
- Specialize code theo type đã quan sát.
- Deoptimize nếu assumption không còn đúng.

Tối ưu chỉ hợp lệ khi vẫn giữ semantics được runtime cam kết. Khi module mới được nạp hoặc type hierarchy thay đổi, một số assumption có thể phải invalidated.

### 14.3. Metadata footprint

Giữ nhiều metadata làm tăng:
- Kích thước artifact.
- Thời gian load/parse.
- RAM của runtime.
- Số cache entry.
- Chi phí unload và invalidation.
- Bề mặt reflection và diagnostic.

Metadata trimming có thể giảm footprint nhưng phải giữ lại thông tin mà reflection, plugin, serializer, GC hoặc debugger thực sự cần.

### 14.4. Đo lường thay vì đoán

Khi runtime check trở thành nghi vấn hiệu năng, hãy đo:
- Số lần check trên đường nóng.
- Metadata cache hit/miss.
- Dynamic dispatch distribution.
- Time spent in lookup.
- Branch behavior.
- Load time và metadata memory.
- Tỷ lệ check thất bại.
- Chi phí exception/error path.

Không nên bỏ kiểm tra an toàn chỉ vì một microbenchmark nhỏ cho thấy có overhead. Cần xác định check nào thực sự nằm trên bottleneck và có thể được chứng minh an toàn để tối ưu.

## 15. Bảo mật và độ tin cậy của metadata

Metadata có thể đến từ artifact, plugin hoặc module bên ngoài. Nếu runtime tin metadata sai, hậu quả có thể nghiêm trọng như đọc/ghi sai offset, gọi nhầm code hoặc vượt qua access policy.

### 15.1. Validate metadata khi load

Runtime nên kiểm tra:
- Header và schema version.
- Offset/length nằm trong vùng hợp lệ.
- Số lượng entry không vượt giới hạn.
- Reference giữa các descriptor hợp lệ.
- Field layout không vượt kích thước object.
- Method entry trỏ tới code hợp lệ.
- Dependency và symbol tồn tại.
- Signature hoặc nguồn gốc nếu threat model yêu cầu.

### 15.2. Integer overflow trong offset/size

Khi tính offset cộng length hoặc count nhân element size, phép toán có thể overflow. Cần checked arithmetic và kiểm tra giới hạn trước khi cấp phát hoặc đọc dữ liệu.

### 15.3. Metadata giả mạo

Một plugin có thể khai báo type identity, capability hoặc access flag không đáng tin. Runtime cần xác minh quyền dựa trên nguồn tin cậy, policy và trạng thái thực tế; không xem metadata do module tự khai là bằng chứng cấp quyền.

### 15.4. Type confusion

Type confusion xảy ra khi runtime hoặc code diễn giải dữ liệu theo một kiểu khác với kiểu thực tế. Nguyên nhân có thể là:
- Type check bị bỏ qua.
- Descriptor sai hoặc stale.
- Cast không hợp lệ.
- Layout giữa hai phiên bản không khớp.
- Handle bị tái sử dụng.
- Cache dispatch không được invalidated.

Type confusion có thể dẫn tới đọc/ghi sai vùng nhớ hoặc gọi nhầm method. Kiểm tra type identity và lifetime là một phần quan trọng của an toàn runtime.

### 15.5. Reflection và access control

Reflection có thể mở rộng khả năng khám phá cấu trúc nội bộ. Runtime cần xác định metadata nào có thể xem, method nào có thể gọi và capability nào được phép. Ẩn tên field không thay thế kiểm soát truy cập thực sự.

## 16. Ví dụ tổng hợp: nạp module và kiểm tra kiểu

Giả sử runtime nạp một module cung cấp plugin xử lý tài liệu. Module khai báo type, method và capability mà nó cần.

### 16.1. Load và tạo descriptor

1. Runtime đọc module identity và schema version.
2. Kiểm tra dependency và symbol.
3. Parse type descriptor và method metadata.
4. Xác minh layout, access flag và method entry.
5. Đăng ký type vào runtime registry.
6. Tạo hoặc cập nhật cache lookup.

### 16.2. Tạo object và dispatch

Khi plugin tạo một object, runtime gắn hoặc liên kết object với type descriptor tương ứng. Khi ứng dụng gọi một method qua interface, runtime kiểm tra compatibility hoặc tra dispatch entry theo metadata.

```mermaid
flowchart TD
    A["Load plugin module"] --> B["Validate metadata"]
    B --> C["Register type descriptors"]
    C --> D["Create plugin object"]
    D --> E["Check interface compatibility"]
    E --> F["Resolve method dispatch"]
    F --> G["Execute plugin method"]
    G --> H["Runtime checks and resource tracking"]
```

### 16.3. Unload plugin

Khi muốn unload:
- Ngừng tạo request mới cho plugin.
- Hủy callback và subscription của plugin.
- Chờ method đang chạy hoàn tất.
- Giải phóng object thuộc plugin.
- Invalidate dispatch/reflection cache.
- Xác nhận không còn function pointer hoặc frame tham chiếu code plugin.
- Giải phóng descriptor và unload module.

Nếu bỏ qua một bước, runtime có thể còn tham chiếu tới metadata hoặc code đã bị giải phóng.

## 17. Kiểm thử metadata và runtime checks

Kiểm thử metadata cần xác minh cả tính hợp lệ của dữ liệu mô tả lẫn cách runtime sử dụng dữ liệu đó. Một file metadata parse thành công chưa chứng minh layout, type relation hoặc method entry đúng với code thực tế.

### 17.1. Kiểm thử cấu trúc metadata

- Kiểm tra schema version và các field bắt buộc.
- Kiểm tra offset, length, count và phép tính kích thước không overflow.
- Kiểm tra mọi reference giữa type descriptor, module và method đều trỏ tới entry hợp lệ.
- Kiểm tra field layout nằm trong kích thước object và đáp ứng alignment.
- Kiểm tra symbol và method entry thuộc vùng code hợp lệ.
- Kiểm tra metadata bị cắt cụt, trùng ID hoặc chứa enum/flag không được hỗ trợ.

### 17.2. Kiểm thử type và runtime checks

- Cast thành công và thất bại giữa các type relation hợp lệ/không hợp lệ.
- Null reference, invalid handle và stale object.
- Index biên: âm, bằng length, lớn hơn length và giá trị cực lớn.
- Access check với caller có và không có capability.
- Arithmetic overflow trong length, offset và allocation size.
- Dynamic dispatch qua nhiều type và sau khi cache được invalidated.

### 17.3. Kiểm thử metadata lifecycle

- Nạp và unload module khi không có borrower.
- Từ chối unload khi còn frame, object, callback hoặc function entry đang được dùng.
- Reload module với version mới và xác nhận cache cũ không còn được dùng.
- Xác minh descriptor chỉ được giải phóng sau object cuối cùng tham chiếu đã kết thúc.
- Kiểm tra reflection khi metadata bị trimming hoặc chỉ được preserve theo đăng ký.

### 17.4. Kiểm thử GC và execution metadata

- Xác minh stack map khớp với code version và register/frame layout.
- Kiểm tra reference được cập nhật khi collector di chuyển object.
- Kiểm tra object còn sống không bị thu hồi do thiếu metadata reference.
- Kiểm tra exception unwind và source mapping trên optimized build nếu runtime hỗ trợ.

### 17.5. Fuzzing và fault injection

Metadata parser là một ranh giới nhận dữ liệu. Có thể dùng fuzzing để tạo artifact có offset sai, count lớn, reference vòng, field thiếu, version lạ hoặc section chồng lấn. Runtime cần từ chối dữ liệu không hợp lệ mà không đọc ngoài vùng nhớ, cấp phát vô hạn hoặc để lại trạng thái registry dở dang.

Fault injection cũng hữu ích khi load thất bại giữa chừng: kiểm tra module registry, symbol table, descriptor cache và tài nguyên tạm được rollback hoặc cleanup nhất quán.

### 17.6. Kiểm thử hiệu năng

Đo thời gian load/verify, metadata memory, type lookup, cast, dynamic dispatch, cache hit/miss và runtime check trên đường nóng. So sánh debug/optimized build và workload thực tế. Khi tối ưu check, giữ test chứng minh semantics và invariant không đổi.

## 18. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Metadata chỉ phục vụ debugger." | Metadata còn hỗ trợ load/link, type check, dispatch, GC, exception và runtime management. |
| "Type descriptor chính là object." | Descriptor mô tả kiểu; object chứa giá trị của một instance. |
| "Hai kiểu cùng tên là cùng một kiểu." | Identity có thể phụ thuộc module, loader context, version và type parameters. |
| "Mọi runtime đều lưu type pointer trong object header." | Một số dùng side table, handle hoặc metadata tách rời. |
| "Reflection cho phép sửa mọi field và gọi mọi method." | Quyền reflection phụ thuộc runtime, access policy và API được hỗ trợ. |
| "Verifier đã chạy thì không cần runtime checks." | Giá trị và trạng thái động vẫn có thể cần kiểm tra khi thực thi. |
| "Runtime check nào cũng phải chạy mỗi lần." | Compiler/JIT có thể loại bỏ hoặc gộp check khi chứng minh được điều kiện. |
| "Bounds check chỉ là chi phí thừa." | Nó ngăn truy cập ngoài vùng; chỉ được loại bỏ khi có bằng chứng an toàn. |
| "Metadata cache không cần invalidation." | Module reload/unload có thể làm entry cũ trỏ tới code hoặc descriptor không còn hợp lệ. |
| "Unload module là chỉ giải phóng file hoặc memory map." | Cần drain object, frame, callback, handle và cache còn tham chiếu module. |
| "Metadata mới luôn tương thích metadata cũ." | Schema và semantics cần versioning cùng quy tắc compatibility rõ. |
| "Metadata do plugin khai báo có thể dùng làm quyền truy cập." | Capability và access policy phải được xác minh bởi runtime hoặc nguồn tin cậy. |
| "Pointer khác null nghĩa là object hợp lệ." | Cần type identity, lifetime và handle state hợp lệ; null check chỉ là một lớp kiểm tra. |
| "Type confusion chỉ là lỗi compiler." | Metadata stale, cache sai, cast không hợp lệ hoặc layout mismatch cũng có thể gây type confusion. |

## 19. Bài tập tự kiểm tra

### Bài 1. Phân biệt metadata và object data

Một object lưu mã khách hàng và trạng thái đơn hàng. Runtime cũng cần biết type của object và offset các trường.

- Thành phần nào là dữ liệu nghiệp vụ?
- Thành phần nào là metadata?
- Vì sao không nên sao chép object memory trực tiếp thành wire format?

**Gợi ý:** Mã khách hàng và trạng thái là object data; type identity và field layout là metadata. Layout phụ thuộc runtime/architecture/version nên serialization cần schema riêng.

### Bài 2. Type identity

Hai plugin cùng khai báo type tên Document nhưng một plugin có field layout khác.

- Vì sao so sánh tên không đủ?
- Metadata identity nên bao gồm những thông tin nào?
- Runtime cần làm gì trước khi cast hoặc dispatch?

**Gợi ý:** Xem module/loader identity, version và type relationship; kiểm tra descriptor compatibility trước khi sử dụng.

### Bài 3. Bounds check

Một phép tính index bị overflow trước khi truy cập array.

- Vì sao bounds check vẫn cần kiểm tra index cuối cùng?
- Có thể loại bỏ check chỉ vì index được tính từ dữ liệu đầu vào hợp lệ không?
- Cần kiểm tra thêm điều gì ở phép tính kích thước?

**Gợi ý:** Dữ liệu đầu vào hợp lệ không bảo đảm phép tính trung gian không overflow. Dùng checked arithmetic và xác minh index sau phép tính.

### Bài 4. Runtime metadata và GC

Một moving collector di chuyển object nhưng một reference trong register không được cập nhật.

- Metadata nào có thể giúp collector tìm reference?
- Hậu quả của stack map sai là gì?
- Vì sao metadata phải khớp với code version?

**Gợi ý:** Stack map/safepoint map mô tả vị trí reference. Reference cũ có thể trỏ tới vùng nhớ không còn là object; map phải tương ứng code và layout thực tế.

### Bài 5. Dynamic dispatch cache

Runtime cache method entry của plugin. Plugin sau đó được unload và một module mới được nạp.

- Cache cũ có nguy cơ gì?
- Khi nào phải invalidate?
- Cần giữ reference nào trong lúc method đang chạy?

**Gợi ý:** Cache có thể trỏ tới code đã unload hoặc module mới không tương thích. Drain frame/callback, invalidate cache và chỉ unload khi không còn borrower.

### Bài 6. Verifier và runtime check

Một module vượt qua verification nhưng nhận index từ network trong lúc chạy.

- Verifier đã chứng minh điều gì?
- Điều gì vẫn chưa biết khi load?
- Runtime check nào cần thiết khi truy cập array?

**Gợi ý:** Verifier xác minh cấu trúc và tính nhất quán của mã; không biết giá trị index tương lai. Cần kiểm tra null/lifetime nếu áp dụng và bounds tại thao tác truy cập.

### Bài 7. Metadata versioning

Runtime mới thêm một trường bắt buộc vào type metadata. Module cũ không có trường đó.

- Runtime nên xử lý ra sao?
- Khi nào có thể dùng default?
- Khi nào phải từ chối module?

**Gợi ý:** Dựa trên schema version và semantics. Nếu default bảo toàn hợp đồng có thể chấp nhận; nếu thiếu field làm mất bảo đảm an toàn hoặc thay đổi layout không tương thích thì từ chối.

### Bài 8. Reflection và trimming

Một ứng dụng tìm plugin type theo tên lúc chạy. Build process đã loại bỏ metadata của type không được tham chiếu tĩnh.

- Vì sao reflection có thể thất bại?
- Cần khai báo hoặc giữ metadata thế nào?
- Đánh đổi với kích thước artifact là gì?

**Gợi ý:** Dependency động không được build tool nhận diện. Cần preserve/registration metadata cho plugin; artifact có thể lớn hơn nhưng reflection hoạt động.

## Ghi nhớ

- Metadata mô tả module, code, type, object và trạng thái thực thi; nó hỗ trợ load, link, dispatch, GC và diagnostics.
- Type descriptor mô tả identity, kind, layout, field, method và quan hệ kiểu; object chứa giá trị của instance.
- Object header là một cách triển khai, không phải quy tắc bắt buộc của mọi runtime.
- RTTI và reflection cho phép kiểm tra hoặc khám phá cấu trúc khi chạy; khả năng và quyền truy cập tùy runtime.
- Runtime checks có thể bao gồm type, cast, null, bounds, access, arithmetic, handle và resource limit.
- Verification trước khi chạy kiểm tra cấu trúc mã; runtime checks kiểm tra giá trị và trạng thái động.
- Stack map và safepoint metadata giúp runtime xác định reference trong frame/register khi quản lý bộ nhớ.
- Metadata cache tăng tốc tra cứu nhưng cần invalidation khi type/module thay đổi hoặc unload.
- Metadata versioning phải bảo đảm cả tương thích cấu trúc lẫn semantics.
- Metadata không đáng tin cần được validate; lỗi layout, type identity hoặc cache stale có thể dẫn tới type confusion.
- Runtime checks có chi phí, nhưng chỉ nên loại bỏ khi compiler/runtime chứng minh điều kiện an toàn.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
