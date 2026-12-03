# Bản ghi, đối tượng và siêu dữ liệu kiểu khi mô hình có hỗ trợ

Khi chương trình đang chạy, dữ liệu không chỉ là những byte nằm trong bộ nhớ. Runtime và các thành phần phần mềm có thể cần biết một vùng byte biểu diễn những trường nào, mỗi trường có ý nghĩa gì, đối tượng thuộc kiểu nào, cách truy cập một thuộc tính ra sao và liệu có thể kiểm tra kiểu tại thời điểm chạy hay không. Một số mô hình cung cấp **siêu dữ liệu kiểu** (*type metadata*) để hỗ trợ các công việc đó; mô hình khác chỉ giữ dữ liệu cần thiết cho thực thi và không lưu đầy đủ thông tin kiểu.

Bài học thuộc chương **Biểu diễn dữ liệu** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Ta sẽ phân biệt **bản ghi** (*record*), **đối tượng** (*object*) và **siêu dữ liệu kiểu**, đồng thời xem cách các khái niệm này ảnh hưởng tới bố trí bộ nhớ, kiểm tra dữ liệu, gọi hành vi, gỡ lỗi và trao đổi dữ liệu giữa các thành phần.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích bản ghi và đối tượng dưới góc nhìn biểu diễn dữ liệu tại runtime.
2. Phân biệt cấu trúc trường dữ liệu, danh tính đối tượng, giá trị và tham chiếu.
3. Mô tả vì sao bố trí trường, căn chỉnh, padding và kích thước phụ thuộc mô hình dữ liệu/ABI.
4. Giải thích siêu dữ liệu kiểu là gì, có thể chứa thông tin nào và khi nào runtime cần nó.
5. Phân biệt kiểu tĩnh, kiểu động, mô tả kiểu trong tệp nhị phân và metadata còn tồn tại khi chạy.
6. Nhận diện các mô hình không giữ metadata đầy đủ, chẳng hạn type erasure hoặc dữ liệu dạng byte thô.
7. Phân biệt layout trong bộ nhớ với định dạng serialization hoặc giao thức trao đổi.
8. Phân tích rủi ro khi ép kiểu, diễn giải sai metadata, truy cập trường và chia sẻ đối tượng.

## 1. Bản ghi, đối tượng và kiểu dữ liệu

### 1.1. Bản ghi là gì?

**Bản ghi** (*record*) là một cấu trúc dữ liệu gồm nhiều trường (*field*) được gom lại theo một mô hình. Mỗi trường có vị trí và ý nghĩa riêng; các trường có thể chứa số, ký tự, cờ, tham chiếu hoặc các cấu trúc khác.

Ví dụ một bản ghi mô tả một công việc:

```text
JobRecord
  id          : định danh công việc
  created_at  : thời điểm tạo
  priority    : mức ưu tiên
  state       : trạng thái
  retry_count : số lần thử lại
```

Bản ghi giúp nhóm các giá trị liên quan thành một đơn vị có cấu trúc. Runtime có thể xử lý các trường theo offset hoặc theo một mô tả schema, tùy mô hình. Một bản ghi có thể chỉ là dữ liệu thuần, không có phương thức, header đối tượng hoặc metadata kiểu ở thời điểm chạy.

### 1.2. Đối tượng là gì?

**Đối tượng** (*object*) là một thực thể dữ liệu được nhận diện và sử dụng theo mô hình của môi trường thực thi. Trong một số hệ thống, đối tượng có danh tính riêng, thời gian sống, trạng thái có thể thay đổi và hành vi gắn với nó. Trong các hệ thống khác, từ “object” có thể chỉ một vùng dữ liệu hoặc giá trị có cấu trúc.

Một đối tượng có thể chứa các trường giống bản ghi, nhưng khái niệm đối tượng đôi khi còn bao gồm:

- Danh tính (*identity*): phân biệt thực thể này với thực thể khác, kể cả khi nội dung giống nhau.
- Trạng thái (*state*): các giá trị mà thực thể đang giữ.
- Hành vi (*behavior*): thao tác có thể thực hiện trên hoặc thông qua thực thể.
- Thời gian sống (*lifetime*): thời điểm được tạo, sử dụng và kết thúc.
- Quan hệ (*relationships*): tham chiếu tới đối tượng khác, thành phần cha/con hoặc giao diện.

Không phải mọi mô hình object đều có đủ các đặc điểm này. Một đối tượng bất biến có thể không đổi trạng thái; một record value có thể được so sánh theo giá trị mà không có identity độc lập.

### 1.3. Bản ghi và đối tượng: hai góc nhìn có thể giao nhau

| Góc nhìn | Bản ghi | Đối tượng |
| --- | --- | --- |
| Trọng tâm | Nhóm trường dữ liệu. | Thực thể được quản lý theo mô hình runtime. |
| Thành phần | Các trường và giá trị. | Có thể gồm trường, identity, hành vi và metadata. |
| So sánh | Thường có thể so sánh theo nội dung trường nếu mô hình quy định. | Có thể so sánh theo identity hoặc theo giá trị tùy hợp đồng. |
| Thời gian sống | Phụ thuộc vùng lưu trữ và cách quản lý dữ liệu. | Có thể được runtime quản lý như một thực thể có vòng đời. |
| Hành vi | Không nhất thiết gắn hành vi vào bản ghi. | Có thể có phương thức hoặc thao tác gắn với kiểu đối tượng. |
| Metadata | Có thể được mô tả bằng schema bên ngoài hoặc không có metadata lúc chạy. | Có thể có descriptor, class/type information hoặc header, nhưng không bắt buộc. |

Một đối tượng có thể chứa một bản ghi trạng thái; một bản ghi có thể được lưu bên trong một đối tượng; một cấu trúc dữ liệu có thể được biểu diễn như object trong một runtime nhưng là chuỗi byte trong runtime khác. Vì vậy, **record và object không phải hai loại bộ nhớ đối lập**. Chúng là các khái niệm mô hình hóa có thể chồng lấp.

### 1.4. Ví dụ về identity và value

Giả sử hai đối tượng cùng có nội dung:

```text
Object A: { name = "Lan", score = 90 }
Object B: { name = "Lan", score = 90 }
```

Nếu mô hình so sánh theo **giá trị**, A và B có thể được xem là bằng nhau vì các trường giống nhau. Nếu so sánh theo **identity**, A và B vẫn là hai thực thể khác nhau vì được tạo riêng biệt.

Sự khác nhau ảnh hưởng đến:
- Dùng đối tượng làm khóa trong bảng băm.
- Kiểm tra hai tham chiếu có trỏ tới cùng một thực thể không.
- Phát hiện thay đổi trạng thái qua một tham chiếu khác.
- Sao chép đối tượng và chia sẻ tham chiếu.
- Xác định thời gian sống và quyền sở hữu.

Không nên suy ra quy tắc identity chỉ từ việc hai vùng nhớ có cùng nội dung.

## 2. Biểu diễn trường và bố trí bộ nhớ

Một bản ghi hoặc đối tượng cuối cùng phải được biểu diễn theo quy tắc mà runtime, compiler, ABI hoặc định dạng dữ liệu quy định. Với một cấu trúc nằm trong bộ nhớ, các trường có thể được đặt ở các offset khác nhau.

### 2.1. Field layout

Ví dụ minh họa một bản ghi có ba trường:

```text
Record:
  status : 1 byte
  count  : 4 bytes
  total  : 8 bytes
```

Một layout giả định có thể là:

```text
Offset   Nội dung
0        status
1..3     padding
4..7     count
8..15    total
```

Padding có thể được chèn để đáp ứng yêu cầu căn chỉnh (*alignment*) của trường. Vì vậy, tổng kích thước record có thể lớn hơn tổng kích thước các trường.

Đây chỉ là ví dụ. Layout thực tế phụ thuộc quy tắc căn chỉnh, ABI, compiler, tùy chọn đóng gói, kiến trúc và kiểu dữ liệu. Không được lấy offset trong ví dụ để đọc trực tiếp một cấu trúc bất kỳ.

### 2.2. Alignment và padding

**Alignment** là yêu cầu hoặc khuyến nghị về địa chỉ mà một loại dữ liệu nên được đặt vào. Ví dụ, một giá trị 8 byte có thể được yêu cầu đặt tại địa chỉ chia hết cho 8 trên một ABI. Nếu trường trước đó kết thúc ở offset không phù hợp, padding được thêm để đưa trường kế tiếp tới vị trí thích hợp.

Lý do có alignment:
- Phần cứng có thể truy cập dữ liệu căn chỉnh hiệu quả hơn.
- Một số kiến trúc hoặc thao tác yêu cầu căn chỉnh cụ thể.
- ABI cần thống nhất layout giữa các thành phần đã biên dịch độc lập.
- SIMD/vector hoặc thao tác nguyên tử có thể có yêu cầu riêng.

| Yếu tố | Ảnh hưởng tới layout |
| --- | --- |
| Kích thước trường | Xác định số byte dữ liệu chiếm dụng theo biểu diễn. |
| Alignment | Xác định vị trí bắt đầu hợp lệ hoặc tối ưu. |
| Padding giữa trường | Tạo khoảng trống để căn chỉnh trường tiếp theo. |
| Padding cuối record | Có thể giúp mỗi phần tử trong mảng record được căn chỉnh đúng. |
| Packing option | Có thể giảm padding nhưng làm phát sinh truy cập không căn chỉnh hoặc không tương thích ABI. |
| Kiến trúc/ABI | Quy định kích thước, alignment và quy ước gọi/trao đổi dữ liệu. |

Không nên tự thay đổi packing ở một phía của giao diện nhị phân mà không bảo đảm phía còn lại dùng cùng quy ước.

### 2.3. Record lồng nhau và mảng record

Một trường có thể chứa record khác hoặc tham chiếu tới một record khác. Nếu chứa trực tiếp, kích thước và alignment của record con có thể ảnh hưởng layout của record cha. Nếu chỉ chứa tham chiếu, vùng dữ liệu con có thể nằm ở nơi khác trong bộ nhớ.

```text
CustomerRecord
  customer_id
  address:
    street
    city
    postal_code
  orders_reference
```

Trong ví dụ, trường address có thể là record lồng trực tiếp; orders_reference có thể là con trỏ hoặc handle tới tập đơn hàng được lưu ở nơi khác. Cách biểu diễn thật phụ thuộc schema và runtime.

Một mảng record thường đặt các phần tử theo stride, tức khoảng cách byte từ đầu phần tử này tới đầu phần tử tiếp theo. Stride có thể bao gồm padding cuối record. Khi truy cập phần tử thứ i, runtime hoặc mã máy tính địa chỉ dựa trên base, index và stride theo quy tắc đã xác định.

### 2.4. Layout có thể là chi tiết triển khai

Một giao diện công khai có thể cam kết tên trường và ý nghĩa mà không cam kết thứ tự byte hoặc offset. Ngược lại, một ABI nhị phân có thể cam kết layout cụ thể vì các thành phần độc lập cần truy cập cùng cấu trúc.

Cần phân biệt:
- **Logical schema:** trường nào tồn tại và ý nghĩa của chúng.
- **In-memory layout:** byte và trường được bố trí thế nào khi chạy.
- **ABI layout:** bố trí/qui ước nhị phân mà các thành phần phải tuân thủ để tương tác.
- **Wire format:** biểu diễn dùng khi truyền hoặc lưu trữ dữ liệu.

Bốn lớp này có thể liên quan nhưng không tự động giống nhau.

## 3. Tham chiếu, con trỏ và identity của đối tượng

Một trường có thể chứa dữ liệu trực tiếp hoặc một tham chiếu tới dữ liệu khác.

### 3.1. Inline value và reference

```mermaid
flowchart LR
    A["Record A"] --> V["Trường value: số 42"]
    A --> R["Trường reference"]
    R --> O["Object B ở vùng nhớ khác"]
```

Với **inline value**, các byte của giá trị nằm ngay trong vùng record chứa nó. Với **reference**, trường lưu thông tin cho phép tìm tới đối tượng hoặc vùng dữ liệu khác. Tham chiếu có thể là địa chỉ, offset, handle, index hoặc một dạng token khác.

| Đặc điểm | Inline value | Reference |
| --- | --- | --- |
| Vị trí dữ liệu | Nằm trong vùng chứa. | Nằm ở vùng khác hoặc được quản lý qua handle. |
| Sao chép record | Có thể sao chép trực tiếp các byte trường theo quy tắc. | Có thể chỉ sao chép tham chiếu, khiến hai bản cùng trỏ tới một đối tượng. |
| Identity | Thường gắn với giá trị được lưu. | Có thể giữ identity của đối tượng đích. |
| Vòng đời | Thường theo vòng đời vùng chứa. | Có thể độc lập hoặc dài/ngắn hơn vùng chứa. |
| Rủi ro | Sai layout, padding, biểu diễn. | Tham chiếu treo, use-after-free, aliasing, vòng tham chiếu. |

Không phải mọi reference đều là con trỏ máy. Runtime có thể dùng handle gián tiếp, compressed reference hoặc tham chiếu được quản lý để hỗ trợ di chuyển đối tượng và kiểm tra quyền.

### 3.2. Aliasing

**Aliasing** xảy ra khi nhiều biến hoặc trường tham chiếu tới cùng một vùng dữ liệu/đối tượng. Một luồng hoặc thành phần thay đổi qua tham chiếu này có thể làm bên khác quan sát thấy trạng thái đã đổi.

```mermaid
flowchart TB
    A["Biến p"] --> O["Đối tượng dùng chung"]
    B["Trường owner.current"] --> O
    C["Biến q"] --> O
```

Aliasing có thể hữu ích vì tránh sao chép dữ liệu lớn. Nhưng nó khiến quyền sửa và thời gian sống khó suy luận hơn. Cần biết:
- Có bao nhiêu bên giữ tham chiếu?
- Bên nào được phép thay đổi?
- Có cần đồng bộ khi truy cập đồng thời?
- Ai quyết định khi nào đối tượng được giải phóng?
- Có thể thay thế đối tượng bằng phiên bản mới mà không ảnh hưởng bên giữ tham chiếu không?

### 3.3. Copy semantics và reference semantics

Khi gán hoặc truyền một giá trị, runtime có thể:
- Sao chép nội dung dữ liệu.
- Sao chép một tham chiếu tới cùng đối tượng.
- Chuyển quyền sở hữu.
- Tạo một bản sao nông (*shallow copy*) hoặc bản sao sâu (*deep copy*).
- Dùng cơ chế copy-on-write.

Các lựa chọn này ảnh hưởng cách nhiều thành phần quan sát và sửa dữ liệu. Một bản sao nông có thể tạo record mới nhưng các trường reference bên trong vẫn trỏ tới đối tượng cũ. Một bản sao sâu có thể sao chép cả đồ thị đối tượng, nhưng cần xử lý chu trình và identity.

Không nên giả định phép gán hay truyền tham số luôn sao chép toàn bộ đối tượng. Cần đọc hợp đồng của mô hình runtime hoặc API.

## 4. Siêu dữ liệu kiểu là gì?

**Siêu dữ liệu kiểu** (*type metadata*) là thông tin mô tả kiểu dữ liệu mà công cụ hoặc runtime có thể sử dụng ngoài chính các giá trị dữ liệu. Metadata có thể tồn tại trong tệp nhị phân, trong bộ nhớ khi chạy, trong schema bên ngoài hoặc chỉ trong công cụ phát triển.

Tùy mô hình, metadata có thể mô tả:
- Tên hoặc định danh kiểu.
- Kích thước và alignment.
- Danh sách trường, kiểu trường và offset.
- Kiểu phần tử nếu là mảng hoặc collection.
- Quan hệ kế thừa, interface hoặc protocol.
- Các thao tác/phương thức được hỗ trợ.
- Quy tắc khởi tạo và hủy.
- Thông tin quản lý tham chiếu, garbage collection hoặc tracing.
- Quy tắc serialization/deserialization.
- Phiên bản schema và khả năng tương thích.

Không có yêu cầu mọi runtime phải giữ tất cả thông tin này. Một số hệ thống chỉ giữ metadata tối thiểu để thực thi; một số có reflection đầy đủ; một số loại bỏ tên và thông tin kiểu sau khi biên dịch.

### 4.1. Metadata khác dữ liệu của đối tượng

Giả sử một đối tượng giữ hai trường:

```text
Person:
  age = 30
  active = true
```

Các giá trị 30 và true là **dữ liệu trạng thái**. Thông tin rằng Person có trường age kiểu số nguyên, active kiểu boolean, kích thước bao nhiêu và trường nằm ở offset nào là **metadata mô tả kiểu** nếu runtime lưu hoặc cung cấp nó.

Một descriptor kiểu giả định:

```text
TypeDescriptor:
  type_id: Person
  size: ...
  alignment: ...
  fields:
    - name: age
      type: Integer
      offset: ...
    - name: active
      type: Boolean
      offset: ...
```

Đây là biểu diễn minh họa, không phải định dạng chuẩn. Metadata có thể dùng ID số, bảng tra cứu, thông tin bị rút gọn hoặc cấu trúc riêng của runtime.

### 4.2. Metadata ở đâu?

| Vị trí | Ví dụ | Ai có thể sử dụng? |
| --- | --- | --- |
| Tệp đối tượng/tệp thực thi | Bảng ký hiệu, mô tả kiểu, debug info, metadata nạp. | Linker, loader, debugger, công cụ phân tích. |
| Bộ nhớ runtime | Type descriptor, class metadata, method table, GC map. | Runtime, dispatcher, collector, reflection API. |
| Schema bên ngoài | JSON Schema, schema cơ sở dữ liệu, IDL, mô tả giao thức. | Validator, serializer, client/server, migration tool. |
| Metadata do ứng dụng quản lý | Registry, bảng ánh xạ ID kiểu, cấu hình plugin. | Ứng dụng hoặc host. |
| Không còn metadata | Dữ liệu byte và layout đã biết qua hợp đồng bên ngoài. | Mã truy cập trực tiếp hoặc bộ giải mã theo schema. |

Thông tin debug có thể chứa tên biến và kiểu chi tiết nhưng không nhất thiết được nạp vào runtime. Ngược lại, runtime có thể giữ metadata tối thiểu cho garbage collector hoặc dynamic dispatch dù thông tin debug đã bị loại bỏ.

### 4.3. Metadata không phải lúc nào cũng đầy đủ hoặc đáng tin

Metadata có thể:
- Bị loại bỏ để giảm kích thước.
- Chỉ còn ID hoặc offset, không còn tên trường.
- Bị thay đổi giữa các phiên bản.
- Không phản ánh các giá trị động hoặc dữ liệu bên ngoài.
- Không được kiểm chứng nếu đến từ nguồn không tin cậy.
- Chỉ có hiệu lực trong phạm vi một ABI/runtime cụ thể.

Vì vậy, sự tồn tại của metadata không tự chứng minh dữ liệu hợp lệ hoặc an toàn. Cần kiểm tra nguồn, phiên bản, phạm vi và cách metadata được xác thực.

## 5. Kiểu tĩnh, kiểu động và metadata lúc chạy

### 5.1. Kiểu tĩnh

**Kiểu tĩnh** (*static type*) là thông tin kiểu được xác định hoặc kiểm tra trước khi thực thi, thường trong quá trình phân tích hoặc tạo mã. Nó giúp công cụ phát hiện một số sai lệch trước khi chương trình chạy và chọn cách tạo mã phù hợp.

Tuy nhiên, thông tin kiểu tĩnh có thể không còn nguyên vẹn trong runtime. Sau tối ưu hóa hoặc loại bỏ metadata, chương trình có thể chỉ còn các thao tác máy và layout đã được quyết định.

### 5.2. Kiểu động

**Kiểu động** (*dynamic type*) là kiểu thực tế của giá trị hoặc đối tượng tại thời điểm chạy theo mô hình hỗ trợ. Một runtime có thể cho phép kiểm tra kiểu thực tế, dispatch theo kiểu hoặc truy vấn mô tả kiểu.

Ví dụ khái niệm:

```text
value = receive_input()

if runtime_type_of(value) == "Text":
    process_text(value)
else if runtime_type_of(value) == "Number":
    process_number(value)
else:
    reject(value)
```

Đây là giả mã minh họa khả năng introspection; không phải mọi runtime có hàm truy vấn kiểu như vậy. Một hệ thống có thể dùng tag, type ID, descriptor hoặc quy tắc kiểm tra khác.

### 5.3. Runtime type information (RTTI)

**RTTI** là tên thường dùng cho cơ chế cung cấp một phần thông tin kiểu tại thời điểm chạy. Tùy nền tảng, RTTI có thể hỗ trợ:
- Xác định kiểu động của đối tượng.
- Kiểm tra quan hệ kiểu hoặc khả năng chuyển kiểu.
- Tìm phương thức hoặc giao diện phù hợp.
- Hỗ trợ reflection và công cụ debug.
- Xử lý các kiểu dữ liệu được nạp động.

RTTI không đồng nghĩa với reflection đầy đủ. Runtime có thể biết một đối tượng thuộc descriptor nào nhưng không cho phép liệt kê mọi trường hoặc gọi mọi phương thức theo tên.

### 5.4. Type erasure

**Type erasure** là cách triển khai trong đó một phần thông tin kiểu cụ thể không còn được giữ hoặc không còn hiển thị ở runtime. Ví dụ, nhiều kiểu có thể được biểu diễn bằng cùng một dạng tham chiếu hoặc cùng một cấu trúc dữ liệu tổng quát sau khi biên dịch.

Type erasure có thể giảm metadata và đơn giản hóa mô hình thực thi, nhưng hạn chế khả năng truy vấn kiểu gốc. Khi cần kiểm tra dữ liệu, runtime có thể phải dựa vào tag, schema, giao thức hoặc kiểm tra do ứng dụng thực hiện.

### 5.5. So sánh

| Khía cạnh | Kiểu tĩnh | Kiểu động / metadata runtime |
| --- | --- | --- |
| Thời điểm xác định | Trước khi chạy hoặc trong quá trình tạo mã. | Khi giá trị/đối tượng đang tồn tại. |
| Mục tiêu | Kiểm tra, tối ưu và chọn cách tạo mã. | Kiểm tra/dispatch/quan sát theo kiểu thực tế. |
| Có bắt buộc lưu tên kiểu lúc chạy? | Không. | Không; có thể chỉ giữ tag hoặc ID. |
| Có thể bị loại bỏ? | Có, sau khi đã dùng để tạo mã. | Có thể bị rút gọn hoặc không hỗ trợ. |
| Ví dụ công việc | Kiểm tra tương thích trường trước khi tạo executable. | Kiểm tra kiểu đối tượng khi nhận dữ liệu hoặc gọi phương thức động. |

Không nên coi kiểu tĩnh và kiểu động là hai mô hình loại trừ tuyệt đối. Một hệ thống có thể kiểm tra kiểu tĩnh ở giai đoạn xây dựng và vẫn giữ một phần metadata động để phục vụ runtime.

## 6. Header đối tượng, descriptor và bảng phương thức

Một số runtime đặt metadata hoặc một tham chiếu tới metadata gần vùng dữ liệu của đối tượng. Một số khác lưu thông tin ở bảng bên ngoài hoặc suy ra từ handle. Đây là quyết định triển khai.

### 6.1. Object header

Trong một số mô hình đối tượng được quản lý, vùng nhớ có thể bắt đầu bằng **object header** chứa thông tin như:
- Tham chiếu tới descriptor hoặc class metadata.
- Cờ trạng thái, hash hoặc thông tin đồng bộ.
- Thông tin phục vụ garbage collector.
- Kích thước hoặc trạng thái đặc biệt tùy runtime.

Sau header có thể là các trường dữ liệu của đối tượng. Nhưng **không phải mọi đối tượng đều có header giống nhau**. Một record thuần hoặc cấu trúc POD có thể chỉ chứa các trường; một runtime có thể đặt header bên ngoài hoặc dùng handle gián tiếp.

```mermaid
flowchart TB
    O["Vùng biểu diễn đối tượng"]
    O --> H["Header / metadata tham chiếu (nếu có)"]
    O --> F["Các trường dữ liệu"]
    H --> D["Type descriptor hoặc class metadata"]
    D --> M["Thông tin trường, phương thức, GC..."]
```

Sơ đồ minh họa một thiết kế phổ biến, không phải layout bắt buộc.

### 6.2. Type descriptor

Một descriptor có thể chứa mô tả kiểu dùng chung cho nhiều đối tượng cùng kiểu. Thay vì lặp tên trường và mô tả phương thức trong mỗi đối tượng, runtime lưu một descriptor rồi mỗi đối tượng giữ tham chiếu tới nó.

Lợi ích:
- Giảm trùng lặp metadata.
- Cho phép dispatch hoặc introspection theo kiểu.
- Hỗ trợ kiểm tra chuyển kiểu và quan hệ kiểu.
- Hỗ trợ collector xác định tham chiếu trong đối tượng nếu runtime cần.
- Hỗ trợ serializer hoặc debugger khi có metadata tương ứng.

Descriptor thường được chia sẻ, nên runtime phải quản lý thời gian sống và an toàn truy cập nếu metadata có thể được nạp hoặc gỡ động.

### 6.3. Method table và dynamic dispatch

Một số mô hình hỗ trợ gọi hành vi theo kiểu động. Khi đó runtime có thể tra bảng phương thức, vtable, interface table hoặc registry tương đương để tìm đích gọi phù hợp.

```mermaid
flowchart LR
    C["Lời gọi qua giao diện"] --> R["Cơ chế dispatch"]
    R --> T["Descriptor / method table"]
    T --> A["Hàm triển khai A"]
    T --> B["Hàm triển khai B"]
```

Tên và cấu trúc bảng thay đổi theo runtime. Không phải mọi hàm gọi đều đi qua bảng phương thức; nhiều lời gọi được xác định trực tiếp khi liên kết hoặc tối ưu thành mã gọi trực tiếp.

## 7. Runtime sử dụng metadata kiểu vào việc gì?

### 7.1. Kiểm tra và chuyển kiểu

Runtime có thể dùng metadata để kiểm tra một giá trị có thuộc kiểu mong đợi hoặc có quan hệ tương thích không. Một thao tác cast có thể:
- Kiểm tra descriptor rồi trả tham chiếu nếu hợp lệ.
- Chuyển đổi giá trị sang biểu diễn khác.
- Chỉ thay đổi cách diễn giải mà không chuyển đổi byte.
- Thất bại nếu kiểu không tương thích.

Cần phân biệt **cast kiểm tra kiểu** với **reinterpretation**. Việc đọc cùng byte dưới một kiểu khác không tự biến dữ liệu thành giá trị hợp lệ của kiểu mới.

### 7.2. Reflection và introspection

**Reflection** thường cho phép truy vấn hoặc thao tác trên metadata của kiểu, trường, phương thức hay thuộc tính lúc chạy. **Introspection** là khả năng quan sát cấu trúc/trạng thái của đối tượng hoặc hệ thống; phạm vi có thể hẹp hơn reflection.

Ví dụ công việc:
- Hiển thị trường của đối tượng trong công cụ debug.
- Tạo form từ metadata.
- Ghi log có tên kiểu và thuộc tính.
- Tạo serializer tổng quát.
- Tạo plugin registry hoặc dependency injection.
- Kiểm tra giao diện mà một mô-đun cung cấp.

Reflection có thể bị giới hạn vì bảo mật, hiệu năng, metadata bị loại bỏ hoặc mô hình runtime không hỗ trợ.

### 7.3. Garbage collection và quản lý bộ nhớ

Một garbage collector có thể cần biết vị trí nào trong đối tượng hoặc stack có khả năng chứa tham chiếu. Metadata kiểu hoặc GC map có thể giúp collector phân biệt tham chiếu với dữ liệu số thông thường.

Không phải mọi hệ thống có metadata kiểu đều dùng garbage collection; cũng không phải mọi garbage collector đều cần metadata đầy đủ ở dạng mô tả kiểu công khai. Một số runtime dùng tag, map do compiler sinh, conservative scanning hoặc cơ chế quản lý khác.

### 7.4. Serialization và deserialization

Metadata/schema có thể giúp chuyển đối tượng thành dữ liệu truyền đi hoặc khôi phục từ dữ liệu đã lưu. Serializer cần biết trường nào được xuất, kiểu dữ liệu, tên wire, phiên bản và quy tắc chuyển đổi.

Tuy nhiên, **layout bộ nhớ không phải wire format**. Không nên gửi trực tiếp byte của một object có header, con trỏ, padding hoặc địa chỉ nội bộ qua mạng rồi kỳ vọng hệ thống khác diễn giải được.

### 7.5. Debugging và profiling

Metadata có thể giúp công cụ:
- Ánh xạ địa chỉ mã về tên hàm hoặc dòng nguồn.
- Hiển thị kiểu và trường trong debugger.
- Phân tích object graph.
- Theo dõi allocation theo loại.
- Xác định kích thước và layout.
- Diễn giải stack trace và trạng thái runtime.

Thông tin debug có thể được lưu trong tệp riêng, không nhất thiết được giữ trong ảnh chạy.

## 8. Record/object layout và serialization là hai việc khác nhau

Một lỗi thiết kế thường gặp là coi cấu trúc trong RAM là định dạng truyền dữ liệu. Hai mô hình có mục tiêu khác nhau.

| Tiêu chí | In-memory layout | Serialization / wire format |
| --- | --- | --- |
| Mục đích | Tối ưu truy cập và thực thi trong một runtime/ABI. | Trao đổi, lưu trữ hoặc khôi phục dữ liệu. |
| Địa chỉ | Có thể chứa con trỏ hoặc tham chiếu phụ thuộc tiến trình. | Thường dùng ID, offset hoặc cấu trúc độc lập địa chỉ. |
| Padding | Có thể có do alignment. | Thường được định nghĩa rõ hoặc loại bỏ. |
| Endianness | Phụ thuộc kiến trúc và ABI. | Được quy định bởi format/protocol hoặc mã hóa văn bản. |
| Metadata | Có thể nằm ngoài object hoặc bị loại bỏ. | Schema/version có thể được gửi kèm hoặc quy định riêng. |
| Tương thích | Thường phụ thuộc ABI, compiler, runtime và phiên bản. | Phụ thuộc quy tắc phiên bản và tương thích wire. |
| Thời gian sống | Gắn với tiến trình/runtime. | Có thể tồn tại lâu dài ngoài tiến trình. |

### 8.1. Ví dụ: không gửi nguyên byte của đối tượng

Giả sử một đối tượng trong RAM chứa:
- Header nội bộ.
- Con trỏ tới chuỗi.
- Cờ runtime.
- Một trường số.
- Padding.

Nếu ghi nguyên vùng byte ra tệp, địa chỉ con trỏ chỉ có ý nghĩa trong tiến trình cũ; header và padding có thể khác ở runtime khác. Khi đọc lại ở máy khác, những byte đó không tạo ra một đối tượng hợp lệ.

Cách phù hợp là định nghĩa wire format, ví dụ:

```json
{
  "id": "job-42",
  "priority": 3,
  "state": "queued"
}
```

Serializer chuyển trạng thái logic thành định dạng có quy tắc rõ. Deserializer kiểm tra schema, kiểu, trường bắt buộc và phiên bản trước khi tạo đối tượng mới.

### 8.2. Schema versioning

Khi cấu trúc record thay đổi, dữ liệu đã lưu hoặc thông điệp cũ có thể vẫn tồn tại. Cần quy định:
- Trường mới có bắt buộc không?
- Trường cũ bị bỏ thì xử lý ra sao?
- Giá trị mặc định được áp dụng ở đâu?
- Có thể bỏ qua trường không biết không?
- Có cần migration dữ liệu không?
- Phiên bản reader và writer có tương thích không?

Schema versioning là hợp đồng dữ liệu; nó không tự động đồng nhất với phiên bản class hoặc layout bộ nhớ.

## 9. Type metadata trong các mô hình khác nhau

Không phải mọi runtime đều giữ thông tin kiểu như nhau. Bảng sau mô tả các mô hình khái quát.

| Mô hình | Metadata có thể còn khi chạy | Cách truy cập dữ liệu |
| --- | --- | --- |
| Mã máy native tối giản | Có thể rất ít; một số thông tin chỉ còn trong debug file. | Mã máy dùng offset, địa chỉ và quy ước ABI. |
| Runtime có object model quản lý | Có thể có descriptor, class metadata, method table, GC metadata. | Runtime dùng metadata hoặc header để quản lý đối tượng. |
| Máy ảo bytecode | Có thể giữ type table, class/method metadata, module descriptors. | VM kiểm tra, nạp và thực thi theo mô hình bytecode. |
| Runtime có reflection | Có thể giữ tên, trường, phương thức và quan hệ kiểu. | API reflection/introspection truy vấn metadata. |
| Runtime có type erasure | Chỉ giữ một phần tag hoặc không giữ kiểu tổng quát gốc. | Dựa vào biểu diễn chung, kiểm tra tĩnh hoặc metadata phụ. |
| Dữ liệu schema-driven | Metadata có thể nằm ngoài đối tượng, trong schema hoặc registry. | Parser/serializer tra schema để diễn giải record. |
| Bare-metal / firmware | Có thể không có metadata kiểu động. | Mã truy cập theo layout và địa chỉ đã xác định trước. |

### 9.1. Mô hình native không đồng nghĩa không có kiểu

Một chương trình native có thể đã dùng thông tin kiểu rất nhiều trong giai đoạn xây dựng. Compiler có thể dùng kiểu để kiểm tra, tối ưu và tạo offset truy cập. Sau đó metadata kiểu có thể bị loại bỏ khỏi ảnh chạy. Vì vậy, "không có reflection lúc chạy" không có nghĩa chương trình không từng có mô hình kiểu.

Ngược lại, một chương trình native có thể giữ RTTI, descriptor hoặc metadata do runtime cung cấp. Tính năng này tùy ABI, công cụ và runtime, không phải thuộc tính tự động của mọi mã máy.

### 9.2. Metadata động có chi phí

Giữ metadata có thể tăng:
- Kích thước tệp hoặc bộ nhớ runtime.
- Thời gian nạp và khởi tạo.
- Chi phí tra cứu hoặc dispatch.
- Bề mặt tấn công nếu cho phép introspection hoặc nạp kiểu động.
- Độ phức tạp quản lý khi plugin hoặc module được gỡ.

Đổi lại, metadata hỗ trợ reflection, kiểm tra, serialization tổng quát, debugging và quản lý bộ nhớ. Thiết kế cần cân bằng nhu cầu chức năng với chi phí và ranh giới tin cậy.

## 10. Kiểm tra kiểu và an toàn dữ liệu

Metadata kiểu có ích nhưng không thể thay thế xác thực dữ liệu đầu vào.

### 10.1. Kiểu khai báo không bảo đảm giá trị hợp lệ

Một trường được mô tả là số nguyên vẫn có thể chứa giá trị ngoài miền nghiệp vụ, chẳng hạn số lần thử lại âm hoặc ID bằng 0 khi hợp đồng không cho phép. Kiểu chỉ xác định miền biểu diễn hoặc nhóm giá trị ở một mức; validation cần kiểm tra bất biến nghiệp vụ.

Ví dụ:
- Kiểu số nguyên không bảo đảm số lượng không âm.
- Kiểu chuỗi không bảo đảm nội dung là địa chỉ email hợp lệ.
- Kiểu timestamp không bảo đảm thời gian thuộc phạm vi được chấp nhận.
- Kiểu tham chiếu không bảo đảm đối tượng đích còn sống.
- Kiểu enum không bảo đảm giá trị nhận từ dữ liệu ngoài nằm trong tập được hỗ trợ nếu wire format cho phép giá trị lạ.

### 10.2. Type confusion

**Type confusion** là lỗi khi dữ liệu bị diễn giải hoặc xử lý như một kiểu khác với kiểu thực tế theo hợp đồng. Nguyên nhân có thể là cast không an toàn, metadata không khớp, sai phiên bản layout, lỗi kiểm tra tag hoặc dữ liệu bị làm giả.

Hậu quả có thể gồm:
- Đọc sai offset hoặc kích thước.
- Gọi sai phương thức/địa chỉ đích.
- Bỏ qua kiểm tra quyền.
- Diễn giải byte dữ liệu như tham chiếu.
- Làm hỏng trạng thái hoặc gây lỗi bảo mật.

### 10.3. Kiểm tra tag và descriptor

Với một giá trị có thể thuộc nhiều dạng, runtime có thể dùng tag hoặc descriptor để xác định cách diễn giải:

```text
TaggedValue:
  tag: TEXT | NUMBER | RECORD | OBJECT
  payload: dữ liệu tương ứng
```

Trước khi đọc payload, thành phần tiêu thụ phải xác nhận tag phù hợp và kiểm tra kích thước/phạm vi. Nếu dữ liệu đến từ bên ngoài, không được tin tag chỉ vì nó có trong thông điệp; cần xác thực cấu trúc và giá trị.

### 10.4. Cast, reinterpret và validation

| Thao tác | Ý nghĩa | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Checked cast | Kiểm tra đối tượng có tương thích kiểu đích không. | Xử lý trường hợp thất bại và kiểu con/kiểu cha đúng. |
| Numeric conversion | Chuyển đổi giá trị giữa dạng số. | Tràn, mất độ chính xác, làm tròn, miền giá trị. |
| Reinterpretation | Diễn giải cùng byte theo cấu trúc khác. | Alignment, aliasing, endianness, kích thước và tính hợp lệ. |
| Deserialization | Tạo cấu trúc từ dữ liệu ngoài. | Schema, kích thước, tag, version và validation. |
| Reflection-based access | Truy cập trường/phương thức dựa metadata. | Quyền truy cập, tên không tồn tại, metadata không tin cậy. |

## 11. Ví dụ tổng hợp: một bản ghi công việc trong runtime

Giả sử một hệ thống xử lý hàng đợi công việc. Mỗi công việc có ID, thời điểm tạo, mức ưu tiên và payload. Runtime có thể biểu diễn công việc như một record hoặc object; cách chọn phụ thuộc nhu cầu identity, vòng đời và quản lý tài nguyên.

### 11.1. Mô hình logic

```text
Job:
  id          : identifier
  created_at  : timestamp
  priority    : integer
  status      : state
  payload     : reference to payload data
```

Các trường mô tả logic. Payload được tham chiếu riêng để tránh sao chép dữ liệu lớn vào mọi bản ghi công việc.

### 11.2. Metadata giả định

```text
TypeDescriptor: Job
  field_count: 5
  fields:
    id         -> Identifier
    created_at -> Timestamp
    priority   -> Integer
    status     -> JobState
    payload    -> Reference<Payload>
```

Descriptor có thể được dùng để tạo form, kiểm tra schema, serialize hoặc hiển thị đối tượng trong debugger. Một runtime tối giản có thể không giữ descriptor này; ứng dụng vẫn có thể truy cập trường theo layout đã biên dịch.

### 11.3. Luồng xử lý

```mermaid
flowchart TD
    A["Nhận dữ liệu công việc"] --> B["Giải mã theo schema"]
    B --> C{"Cấu trúc và kiểu hợp lệ?"}
    C -->|Không| X["Từ chối dữ liệu"]
    C -->|Có| D["Tạo record/object Job"]
    D --> E["Gắn payload và trạng thái ban đầu"]
    E --> F["Đưa vào queue"]
    F --> G["Worker đọc và cập nhật trạng thái"]
    G --> H["Serialize kết quả hoặc sự kiện"]
```

Trong luồng này, schema có thể được dùng trước khi tạo object; metadata runtime có thể hỗ trợ introspection hoặc serializer sau khi object đã tồn tại. Hai vai trò không nhất thiết dùng cùng một cấu trúc metadata.

### 11.4. Các điểm cần xác định

- Job được so sánh theo ID hay theo identity của object?
- Payload được sao chép hay chia sẻ qua reference?
- Ai sở hữu payload và khi nào được giải phóng?
- Có thể cập nhật status đồng thời từ nhiều worker không?
- Serializer có xuất tất cả trường hay chỉ trường công khai?
- Schema version cũ được đọc như thế nào?
- Runtime có metadata đủ để debugger hiển thị trường hay không?
- Dữ liệu bên ngoài được validation ra sao trước khi tạo object?

## 12. Tương thích ABI và ranh giới giữa các thành phần

Khi hai thành phần được xây dựng độc lập nhưng trao đổi record hoặc object trực tiếp qua bộ nhớ, chúng cần thống nhất **ABI** (*application binary interface*) hoặc một hợp đồng tương đương.

ABI có thể quy định:
- Kích thước và alignment của kiểu dữ liệu.
- Offset và thứ tự trường trong cấu trúc công khai.
- Cách truyền giá trị và tham chiếu.
- Cách trả kết quả và xử lý lỗi.
- Quy tắc gọi hàm và bảo toàn thanh ghi.
- Quy ước tên ký hiệu và liên kết.
- Quy tắc tương thích giữa phiên bản.

Nếu hai phía dùng layout khác nhau, một bên có thể đọc sai trường dù cả hai cùng tin rằng đang truy cập một record có cùng tên.

### 12.1. Không truyền object nội bộ qua ranh giới không tương thích

Đối tượng có thể chứa:
- Con trỏ chỉ hợp lệ trong tiến trình hiện tại.
- Header riêng của runtime.
- Vtable hoặc descriptor chỉ có ý nghĩa trong ảnh đang chạy.
- Tham chiếu tới heap hoặc GC-managed object.
- Padding và trạng thái đồng bộ nội bộ.

Do đó, không nên chia sẻ trực tiếp byte của object giữa tiến trình khác, máy khác hoặc phiên bản runtime khác trừ khi có hợp đồng ABI/IPC được thiết kế rõ. Thường nên chuyển thành wire format hoặc dùng API IPC có schema.

### 12.2. Thay đổi record và tương thích nhị phân

Thêm trường, đổi kiểu, thay alignment hoặc sắp xếp lại trường có thể phá vỡ ABI. Nếu một thành phần cũ truy cập offset cố định trong khi thành phần mới đã đổi layout, nó có thể đọc sai dữ liệu hoặc ghi đè trường khác.

Các cách giảm rủi ro:
- Dùng API opaque handle thay vì công khai layout nội bộ.
- Phiên bản hóa cấu trúc hoặc giao diện.
- Dùng trường kích thước/version trong cấu trúc nếu hợp đồng yêu cầu.
- Giữ wire schema ổn định và chuyển đổi tại ranh giới.
- Kiểm thử tương thích giữa các bản dựng độc lập.
- Chỉ thay đổi layout khi tất cả bên tiêu thụ được cập nhật theo kế hoạch.

## 13. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Record và object là hai khái niệm loại trừ nhau." | Object có thể chứa record; record có thể là phần trạng thái của object. |
| "Mọi object đều có header và vtable." | Đó là một số cách triển khai; nhiều record/object không có header như vậy. |
| "Tên kiểu luôn tồn tại trong runtime." | Metadata có thể bị loại bỏ hoặc chỉ còn ID/offset. |
| "Có type metadata thì dữ liệu chắc chắn hợp lệ." | Metadata mô tả cấu trúc; validation vẫn phải kiểm tra giá trị và bất biến nghiệp vụ. |
| "Cùng nội dung nghĩa là cùng một object." | Equality theo value khác identity. |
| "Sao chép object luôn sao chép mọi dữ liệu con." | Có thể là copy nông, copy sâu, copy-on-write hoặc chỉ sao chép reference. |
| "Layout trong RAM có thể dùng trực tiếp làm định dạng mạng." | Pointer, padding, header, endianness và ABI khiến layout nội bộ không phải wire format ổn định. |
| "Reflection luôn có trong mọi runtime." | Reflection là tính năng tùy mô hình; metadata có thể bị loại bỏ hoặc không được cung cấp. |
| "Type erasure làm mất mọi khả năng kiểm tra." | Một số tag hoặc metadata phụ vẫn có thể còn; mức thông tin phụ thuộc triển khai. |
| "Một hàm cast chỉ đổi nhãn kiểu." | Cast có thể kiểm tra, chuyển đổi hoặc chỉ diễn giải lại byte; cần biết chính xác loại thao tác. |
| "ABI chỉ quan tâm tên hàm." | ABI còn quy định layout, calling convention, alignment, tham số, kết quả và nhiều chi tiết nhị phân khác. |

## 14. Bài tập tự kiểm tra

### Bài 1. Record hay object?

Một cấu trúc chứa ID, trạng thái và thời gian tạo được lưu trong mảng. Không có phương thức hoặc identity riêng ngoài ID nghiệp vụ.

- Có thể mô tả nó như record không?
- Điều gì cần biết trước khi gọi nó là object?
- Identity của thực thể được xác định bởi ID nghiệp vụ hay địa chỉ vùng nhớ?

**Gợi ý:** Có thể mô tả như record vì trọng tâm là các trường. Nếu runtime quản lý nó như object, cần biết mô hình identity và vòng đời. ID nghiệp vụ không tự đồng nhất với địa chỉ hay identity runtime.

### Bài 2. Padding và ABI

Một record có trường 1 byte rồi tới trường 8 byte. Vì sao tổng kích thước có thể lớn hơn 9 byte?

- Alignment có thể tạo ra khoảng trống nào?
- Vì sao không nên hard-code offset khi ABI chưa được xác định?

**Gợi ý:** Trường 8 byte có thể cần bắt đầu tại offset chia hết cho alignment, nên có padding giữa trường và có thể padding cuối. Offset phụ thuộc ABI và tùy chọn layout.

### Bài 3. Identity và value

Hai đối tượng có mọi trường giống nhau nhưng được tạo riêng.

- Chúng có thể bằng nhau theo value không?
- Chúng có nhất thiết cùng identity không?
- Sao chép tham chiếu khác sao chép sâu thế nào?

**Gợi ý:** Có thể bằng nhau theo value nhưng khác identity. Sao chép tham chiếu tạo alias tới cùng object; deep copy có thể tạo thực thể mới và sao chép đồ thị dữ liệu theo quy tắc.

### Bài 4. Metadata bị loại bỏ

Một chương trình native không thể truy vấn tên trường tại runtime nhưng vẫn đọc được dữ liệu.

- Điều đó có chứng minh chương trình không có kiểu trong quá trình xây dựng không?
- Runtime còn có thể giữ thông tin nào tối thiểu?

**Gợi ý:** Không. Compiler có thể đã dùng kiểu để tạo mã rồi loại metadata. Runtime vẫn có thể biết offset/size qua mã đã tạo, hoặc giữ tag/descriptor tối thiểu nếu cần.

### Bài 5. Serialization

Một object có trường reference tới chuỗi trong heap. Vì sao ghi nguyên byte object ra file rồi đọc ở tiến trình khác là không an toàn?

- Reference phụ thuộc điều gì?
- Wire format nên biểu diễn chuỗi thế nào?
- Schema version có ích gì?

**Gợi ý:** Địa chỉ heap chỉ có nghĩa trong không gian địa chỉ cũ. Wire format nên mã hóa nội dung hoặc định danh độc lập địa chỉ, có schema và quy tắc phiên bản.

### Bài 6. Type confusion

Một thông điệp ngoài hệ thống khai báo tag là RECORD nhưng payload ngắn hơn kích thước tối thiểu của record.

- Có nên tin tag và đọc trường ngay không?
- Cần kiểm tra gì trước khi truy cập?
- Metadata schema giúp được phần nào?

**Gợi ý:** Không. Cần kiểm tra độ dài, phiên bản, trường bắt buộc, offset/phạm vi và tính hợp lệ giá trị. Schema mô tả cấu trúc nhưng bản thân schema cũng phải được tin cậy và áp dụng đúng.

## Ghi nhớ

- **Bản ghi** tập trung vào nhóm trường dữ liệu; **đối tượng** có thể còn mang identity, trạng thái, hành vi và vòng đời theo mô hình runtime.
- Record/object có thể chồng lấp; không phải mọi object đều có header, vtable hoặc metadata kiểu động.
- Layout trong bộ nhớ phụ thuộc kích thước trường, alignment, padding, ABI và quy tắc runtime.
- Tham chiếu có thể tạo alias tới cùng đối tượng; cần quy định quyền sửa, quyền sở hữu và thời gian sống.
- **Type metadata** có thể mô tả định danh kiểu, trường, offset, phương thức, quan hệ kiểu, GC hoặc serialization; mức hỗ trợ thay đổi theo runtime.
- Kiểu tĩnh có thể được dùng khi tạo mã rồi loại bỏ; kiểu động/RTTI chỉ tồn tại ở mức mà môi trường hỗ trợ.
- Reflection, type erasure, object header và descriptor là những lựa chọn mô hình/triển khai, không phải tính năng phổ quát.
- Layout nội bộ không tự trở thành wire format; cần schema, serialization và versioning ở ranh giới lưu trữ/giao tiếp.
- Metadata không thay thế validation: dữ liệu ngoài, cast, tham chiếu và phiên bản vẫn cần được kiểm tra.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
