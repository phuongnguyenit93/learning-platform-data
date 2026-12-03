# Phân biệt biểu diễn trong bộ nhớ với định dạng tuần tự hóa

Một chương trình có thể đang giữ một đối tượng trong RAM, rồi cần gửi dữ liệu đó qua mạng, ghi xuống tệp hoặc chuyển sang một process khác. Dữ liệu về mặt ý nghĩa có thể giống nhau, nhưng cách biểu diễn phù hợp cho từng nơi thường rất khác.

**Biểu diễn trong bộ nhớ (in-memory representation)** được thiết kế để chương trình và runtime thao tác hiệu quả khi đang chạy. Nó có thể chứa địa chỉ, con trỏ, tham chiếu, metadata quản lý bộ nhớ, padding và cấu trúc nội bộ phụ thuộc nền tảng.

**Định dạng tuần tự hóa (serialization format)** mô tả cách chuyển dữ liệu thành một chuỗi byte có thể lưu trữ hoặc truyền đi, rồi giải mã ở nơi nhận. Một định dạng tốt cần quy định cách biểu diễn giá trị, cấu trúc, kiểu dữ liệu, phiên bản và những quy tắc tương thích cần thiết.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các nguyên tắc áp dụng cho ứng dụng native, máy ảo thực thi mã trung gian, dịch vụ mạng, cơ sở dữ liệu, trình duyệt, hệ thống nhúng và những môi trường phần mềm khác.

## 1. Hai cách biểu diễn phục vụ hai mục tiêu

Hãy tưởng tượng một đơn hàng gồm mã đơn, khách hàng, danh sách sản phẩm, số lượng, giá và địa chỉ giao hàng.

Khi đang chạy, chương trình có thể tổ chức đơn hàng thành nhiều đối tượng liên kết với nhau. Một đối tượng có thể chứa con trỏ tới danh sách sản phẩm; danh sách lại chứa tham chiếu tới thông tin sản phẩm dùng chung. Runtime có thể thêm header, thông tin kiểu hoặc metadata để quản lý đối tượng.

Khi gửi đơn hàng sang một dịch vụ khác, chương trình thường cần một chuỗi byte có cấu trúc được hai bên hiểu thống nhất. Chuỗi byte đó không nên phụ thuộc vào địa chỉ RAM hiện tại của process gửi.

~~~mermaid
flowchart LR
    A["Dữ liệu logic: đơn hàng"]
    M["Biểu diễn trong bộ nhớ<br/>object, reference, layout, metadata"]
    S["Quá trình tuần tự hóa<br/>encode"]
    B["Chuỗi byte theo định dạng<br/>serialization format"]
    D["Quá trình giải tuần tự hóa<br/>decode"]
    N["Biểu diễn trong bộ nhớ<br/>ở process nhận"]
    A --> M --> S --> B --> D --> N
~~~

Sơ đồ cho thấy một vòng chuyển đổi phổ biến. Biểu diễn trong bộ nhớ ở process nhận có thể khác hoàn toàn biểu diễn ở process gửi, dù các giá trị logic được giữ nguyên theo hợp đồng dữ liệu.

| Tiêu chí | Biểu diễn trong bộ nhớ | Định dạng tuần tự hóa |
| --- | --- | --- |
| Mục tiêu | Truy cập và xử lý dữ liệu khi chương trình chạy. | Trao đổi, lưu trữ hoặc khôi phục dữ liệu. |
| Đơn vị tổ chức | Object, field, pointer, reference, array, buffer, runtime metadata. | Byte, field/tag, length, type marker, schema, framing. |
| Địa chỉ | Có thể chứa địa chỉ và tham chiếu có ý nghĩa trong process hiện tại. | Thông thường không chứa địa chỉ RAM trực tiếp; dùng định danh hoặc cấu trúc dữ liệu được mã hóa. |
| Phụ thuộc nền tảng | Có thể phụ thuộc CPU, ABI, OS, runtime và cấu hình build. | Có thể được thiết kế độc lập nền tảng nếu đặc tả quy định rõ. |
| Vòng đời | Thường gắn với process, heap, stack hoặc vùng nhớ. | Có thể tồn tại sau khi process kết thúc và được đọc ở môi trường khác. |
| Tính tương thích | Có thể thay đổi khi runtime hoặc chương trình được biên dịch lại. | Được quản lý theo đặc tả định dạng và chính sách phiên bản/schema. |
| Cách kiểm tra | Kiểm tra object, pointer, memory layout, invariant nội bộ. | Kiểm tra cú pháp byte, schema, giới hạn kích thước và quy tắc giải mã. |

**Không có nghĩa mọi định dạng tuần tự hóa đều portable hoặc mọi biểu diễn trong bộ nhớ đều không portable.** Đây là hai mục tiêu thiết kế khác nhau; mức độ tương thích phụ thuộc hợp đồng cụ thể.

## 2. Biểu diễn trong bộ nhớ là gì?

Biểu diễn trong bộ nhớ là cách chương trình tổ chức các giá trị và quan hệ giữa chúng trong không gian địa chỉ của process. Runtime và phần cứng cùng tham gia vào việc lưu, đọc, cập nhật và quản lý các vùng nhớ đó.

Một biểu diễn có thể gồm:

- **Giá trị trực tiếp:** số nguyên, số thực, cờ hoặc một số dữ liệu nhỏ được lưu ngay trong vùng nhớ của cấu trúc.
- **Tham chiếu hoặc con trỏ:** địa chỉ tới object, buffer, node hoặc vùng dữ liệu khác.
- **Mảng và vùng liên tục:** các phần tử được đặt liên tiếp để truy cập theo chỉ số.
- **Cấu trúc object:** nhiều field được bố trí theo layout do compiler/runtime quy định.
- **Metadata:** thông tin kiểu, kích thước, trạng thái quản lý bộ nhớ, vtable hoặc header tùy thiết kế.
- **Padding và alignment:** khoảng đệm giúp đáp ứng yêu cầu căn chỉnh hoặc bố trí dữ liệu.
- **Trạng thái đồng bộ:** khóa, atomic, cờ, bộ đếm hoặc dữ liệu chỉ có ý nghĩa trong lúc thực thi.

### 2.1. Ví dụ object có tham chiếu

Một object logic có thể được tổ chức khái niệm như sau:

~~~text
Order object
+---------------------------+
| object header / metadata  |
+---------------------------+
| order_id                  |
+---------------------------+
| customer_ref ------------+----> Customer object
+---------------------------+
| items_ref ---------------+----> Item collection
+---------------------------+
| total_amount              |
+---------------------------+
~~~

Các địa chỉ minh họa không phải định dạng chuẩn. Reference có thể là con trỏ máy, handle gián tiếp, offset trong vùng heap hoặc một dạng tham chiếu được runtime quản lý.

Một process khác không thể mặc nhiên sử dụng các địa chỉ này. Địa chỉ chỉ có ý nghĩa trong không gian địa chỉ và thời gian sống tương ứng. Khi gửi dữ liệu qua mạng, cần biểu diễn quan hệ theo cách có thể tái tạo ở nơi nhận.

## 3. Layout của object không phải hợp đồng trao đổi dữ liệu

Layout mô tả vị trí và kích thước field trong bộ nhớ. Layout có thể chịu ảnh hưởng của:

- Kiến trúc CPU và yêu cầu alignment.
- ABI và quy tắc gọi hàm.
- Compiler, tùy chọn build và tối ưu hóa.
- Runtime, garbage collector và mô hình object.
- Kiểu dữ liệu và cách biểu diễn giá trị.
- Phiên bản cấu trúc hoặc thư viện.
- Cờ đóng gói, packing hoặc layout do người phát triển chỉ định.

Ví dụ, một cấu trúc logic có ba field:

~~~text
Record:
    flag       : 1 byte
    count      : 4 bytes
    amount     : 8 bytes
~~~

Tổng kích thước các field là 13 byte, nhưng kích thước cấu trúc trong RAM có thể lớn hơn do padding. Nếu amount cần căn chỉnh theo ranh giới 8 byte, compiler có thể đặt khoảng đệm giữa flag và count hoặc trước amount, tùy ABI và quy tắc layout.

~~~text
Ví dụ layout minh họa, không phải quy tắc phổ quát:

offset 0       flag       1 byte
offset 1..3    padding    3 bytes
offset 4..7    count      4 bytes
offset 8..15   amount     8 bytes

total size: 16 bytes
~~~

Không nên suy ra layout thật chỉ bằng cách cộng kích thước field. Phải xem quy tắc của compiler, runtime, ABI hoặc đặc tả layout được sử dụng.

### 3.1. Padding không phải dữ liệu nghiệp vụ

Padding tồn tại để đáp ứng yêu cầu bố trí bộ nhớ. Nó không đại diện cho một field có ý nghĩa. Giá trị byte trong vùng padding có thể không được khởi tạo hoặc có thể khác giữa các lần chạy.

Nếu ghi nguyên vùng nhớ của cấu trúc xuống tệp, padding có thể làm:

- Kết quả phụ thuộc compiler hoặc build.
- Tạo byte không xác định hoặc rò rỉ dữ liệu cũ trong bộ nhớ.
- Khiến checksum hoặc so sánh nhị phân không ổn định.
- Làm định dạng không tương thích giữa kiến trúc.

Định dạng tuần tự hóa nên mã hóa field theo hợp đồng rõ ràng và bỏ qua padding nội bộ, trừ khi định dạng được thiết kế có chủ đích để biểu diễn chính xác layout nhị phân.

## 4. Pointer, reference và object graph

Một chương trình thường biểu diễn dữ liệu dưới dạng **đồ thị đối tượng (object graph)** thay vì một khối dữ liệu phẳng. Các object tham chiếu lẫn nhau, có thể dùng chung một object hoặc tạo chu trình.

~~~mermaid
flowchart TD
    O["Order"]
    C["Customer"]
    I1["Item A"]
    I2["Item B"]
    P["Product"]
    O --> C
    O --> I1
    O --> I2
    I1 --> P
    I2 --> P
~~~

Trong ví dụ, hai item tham chiếu cùng một Product. Nếu tuần tự hóa thành cấu trúc cây đơn giản, bộ mã hóa có thể ghi Product hai lần. Điều đó có thể làm mất thông tin về việc hai item ban đầu dùng chung một object.

Một object graph còn có thể có chu trình:

~~~mermaid
flowchart LR
    A["Node A"] --> B["Node B"]
    B --> C["Node C"]
    C --> A
~~~

Nếu bộ tuần tự hóa không hỗ trợ reference identity hoặc cycle, quá trình duyệt đệ quy có thể lặp vô hạn hoặc báo lỗi. Một số định dạng/serializer có cơ chế object ID và reference; một số khác yêu cầu chuyển object graph thành cây hoặc mô hình quan hệ trước khi encode.

### 4.1. Địa chỉ khác định danh

Địa chỉ RAM chỉ ra vị trí hiện tại trong một process. Định danh logic chỉ ra một thực thể theo hợp đồng ứng dụng, ví dụ customer ID hoặc product key.

| Giá trị | Ý nghĩa | Có thể dùng qua process/restart? |
| --- | --- | --- |
| Con trỏ tới object | Địa chỉ trong không gian bộ nhớ hiện tại. | Thường không. |
| Handle runtime | Token do runtime quản lý để truy cập object. | Chỉ nếu runtime định nghĩa khả năng lưu/khôi phục handle đó. |
| ID nghiệp vụ | Định danh ổn định của thực thể trong hệ thống. | Có thể, nếu namespace và vòng đời được quản lý. |
| Offset trong shared memory | Vị trí tương đối trong một vùng nhớ dùng chung. | Có thể trong thiết kế shared-memory chuyên biệt, nếu vùng được ánh xạ và version tương thích. |

Khi serialize object graph, thường cần quyết định quan hệ nào được giữ bằng ID, quan hệ nào được lồng trực tiếp, và quan hệ nào được tải lại từ kho dữ liệu khi decode.

## 5. Định dạng tuần tự hóa là gì?

Định dạng tuần tự hóa quy định cách biểu diễn dữ liệu thành byte để một thành phần khác có thể giải mã. Đặc tả có thể xác định:

- Cách biểu diễn các kiểu giá trị: boolean, integer, float, string, bytes, null.
- Cách biểu diễn cấu trúc: object, record, array, map, union hoặc message.
- Cách mã hóa tên field, tag, type marker và length.
- Quy tắc thứ tự byte, độ dài, framing và encoding văn bản.
- Cách biểu diễn giá trị đặc biệt, giá trị thiếu hoặc giá trị mặc định.
- Quy tắc kiểm tra lỗi, giới hạn và phiên bản.
- Chính sách schema evolution và tương thích.

Một chuỗi byte có thể là text-based như JSON hoặc XML, hoặc binary như CBOR, MessagePack, Protocol Buffers hay một định dạng riêng. Tên định dạng không tự bảo đảm tính portable; cần tuân thủ đặc tả và các quy ước bổ sung.

### 5.1. Serialization không chỉ là ghi byte

Quá trình tuần tự hóa thường có các bước:

1. Chọn phần dữ liệu cần trao đổi.
2. Chuyển object graph thành mô hình dữ liệu được hỗ trợ.
3. Áp dụng quy tắc kiểu và schema.
4. Encode thành chuỗi byte.
5. Thêm framing, length, header hoặc metadata nếu giao thức yêu cầu.
6. Truyền hoặc lưu chuỗi byte.

Quá trình giải tuần tự hóa đi theo chiều ngược lại, nhưng không nhất thiết tái tạo cùng layout bộ nhớ. Nó tạo một biểu diễn mới tương thích với runtime và ứng dụng nhận.

~~~mermaid
flowchart TD
    A["Object / data trong RAM"]
    B["Chọn field và chuyển mô hình"]
    C["Áp dụng schema và quy tắc kiểu"]
    D["Encode thành byte"]
    E["Framing / compression / encryption nếu cần"]
    F["Lưu trữ hoặc truyền"]
    G["Kiểm tra và giải mã"]
    H["Tạo object/data mới"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

Nén và mã hóa có thể là các bước bổ sung trong pipeline, không phải bản chất bắt buộc của serialization. Một định dạng tuần tự hóa cũng không mặc nhiên cung cấp bảo mật, xác thực nguồn gửi hoặc tính toàn vẹn.

## 6. Text format và binary format

| Đặc điểm | Text-based format | Binary format |
| --- | --- | --- |
| Khả năng đọc bằng mắt | Thường dễ đọc và debug. | Thường cần tool hoặc decoder. |
| Kích thước | Có thể lớn hơn do tên field, dấu phân cách và biểu diễn text. | Có thể gọn hơn nhờ tag, varint hoặc encoding chuyên biệt. |
| Kiểu dữ liệu | Cần quy tắc rõ để phân biệt string, number, boolean, null và cấu trúc. | Có thể có type marker hoặc schema định nghĩa kiểu. |
| Tốc độ | Phụ thuộc parser, kích thước và implementation. | Có thể giảm parsing text nhưng không phải lúc nào cũng nhanh hơn. |
| Tương thích | Dễ quan sát và có thể mở rộng bằng field mới nếu thiết kế tốt. | Cần tuân thủ tag, wire type, schema và version. |
| Debug | Dễ xem payload trong log, nhưng cần tránh log dữ liệu nhạy cảm. | Cần decoder, inspector hoặc công cụ chuyên dụng. |

Không nên kết luận binary luôn nhanh và nhỏ hơn text trong mọi workload. Compression, parser, schema, cache, kích thước dữ liệu và implementation đều ảnh hưởng kết quả.

### 6.1. Ví dụ cùng dữ liệu ở dạng text

~~~text
{
  "order_id": "ORD-2048",
  "quantity": 3,
  "unit_price": 125.50,
  "paid": false
}
~~~

Một binary format có thể encode field bằng tag số, độ dài và payload. Nó không cần lưu tên field dạng text trong từng message nếu schema hoặc tag đã xác định cách diễn giải.

Cả hai cách đều có thể biểu diễn cùng dữ liệu logic. Nhưng byte sequence khác nhau, và một decoder JSON không thể tự động giải mã một message thuộc định dạng binary khác.

## 7. Serialization không phải raw memory dump

Một sai lầm phổ biến là ghi nguyên vùng RAM của object xuống file rồi đọc lại bằng cách nạp byte vào cùng kiểu cấu trúc. Cách này chỉ an toàn trong những điều kiện rất hạn chế và có chủ đích.

Raw memory dump có thể chứa:

- Pointer hoặc handle chỉ hợp lệ trong process cũ.
- Padding và byte chưa khởi tạo.
- Metadata nội bộ của runtime.
- Vtable/function pointer hoặc địa chỉ mã.
- Mutex, lock, thread state hoặc object header.
- Layout phụ thuộc ABI/compiler/architecture.
- Dữ liệu nhạy cảm còn sót trong vùng nhớ.

Khi process mới đọc lại, các địa chỉ và metadata có thể vô nghĩa hoặc nguy hiểm. Ngay cả khi chạy trên cùng máy, phiên bản build khác cũng có thể thay đổi layout.

**Serialization có chủ đích** chuyển dữ liệu theo schema/contract, thay vì sao chép tùy tiện byte trong RAM.

### 7.1. Khi nào raw layout có thể được sử dụng?

Có những trường hợp cần định dạng binary khớp layout, chẳng hạn:

- Memory-mapped file có cấu trúc được quy định rõ.
- Shared memory giữa các process cùng nền tảng.
- Giao tiếp với thiết bị hoặc phần cứng theo protocol nhị phân.
- ABI hoặc wire protocol chuyên biệt.
- Định dạng lưu trữ hiệu năng cao với layout được version và kiểm tra.

Những trường hợp này phải quy định rõ alignment, kích thước, endianness, version, ownership, atomicity và cách xử lý khi cấu trúc thay đổi. Chúng không phải lý do để coi layout object bất kỳ là định dạng lưu trữ ổn định.

## 8. Endianness, alignment và kích thước số

### 8.1. Endianness

Endianness quy định thứ tự byte khi biểu diễn một giá trị nhiều byte trong bộ nhớ hoặc định dạng nhị phân.

Ví dụ giá trị 32-bit có dạng hex 0x12345678:

~~~text
Big-endian:    12 34 56 78
Little-endian: 78 56 34 12
~~~

Một định dạng tuần tự hóa portable phải quy định thứ tự byte hoặc cách mã hóa không phụ thuộc endianness của máy gửi. Không nên ghi một integer trực tiếp từ RAM rồi giả định máy nhận có cùng thứ tự byte.

Một số định dạng dùng varint hoặc byte encoding riêng, không đơn giản là copy representation của integer trong CPU.

### 8.2. Alignment

Alignment là yêu cầu địa chỉ của giá trị phải thỏa một ranh giới nhất định. Trong RAM, compiler có thể thêm padding để đáp ứng alignment. Trong định dạng tuần tự hóa, byte sequence thường được đóng gói theo quy tắc format và decoder đọc theo offset/length, không nhất thiết giữ alignment của object trong RAM.

Khi decode, runtime có thể phải copy dữ liệu từ buffer chưa căn chỉnh sang vùng nhớ có alignment phù hợp, hoặc dùng thao tác đọc an toàn theo nền tảng.

### 8.3. Kích thước và miền giá trị

Một kiểu integer trong RAM có thể có kích thước cụ thể theo ABI hoặc định nghĩa runtime. Định dạng tuần tự hóa cần quy định miền giá trị và cách encode rõ ràng.

Cần phân biệt:

- Integer signed và unsigned.
- Độ rộng 8/16/32/64-bit hoặc integer có độ dài biến đổi.
- Giá trị vượt miền biểu diễn.
- Số nguyên lớn hơn 64-bit nếu format hỗ trợ.
- Float IEEE-754, NaN, infinity và negative zero.
- Decimal chính xác cho tiền tệ và số thập phân nghiệp vụ.

Không nên chuyển tiền tệ qua float chỉ vì thuận tiện. Hợp đồng dữ liệu nên quy định đơn vị nhỏ nhất, decimal scale hoặc biểu diễn chuỗi/decimal phù hợp để tránh sai số làm tròn.

## 9. String, text encoding và dữ liệu nhị phân

Trong bộ nhớ, string có thể được lưu bằng nhiều cách:

- Chuỗi byte có encoding xác định.
- Chuỗi code unit 8-bit, 16-bit hoặc 32-bit.
- Chuỗi có độ dài lưu riêng.
- Chuỗi kết thúc bằng ký tự NUL.
- String object có header, length, capacity và tham chiếu tới buffer.
- Chuỗi bất biến hoặc buffer có thể sửa đổi.

Định dạng tuần tự hóa cần quy định **encoding văn bản**. UTF-8 là lựa chọn phổ biến trong nhiều định dạng trao đổi; một số format hoặc protocol có quy tắc khác.

Không được nhầm số byte với số ký tự hiển thị. Một ký tự Unicode có thể chiếm nhiều byte trong UTF-8; một grapheme hiển thị có thể gồm nhiều code point. Khi cắt chuỗi theo byte, cần tránh cắt giữa một chuỗi byte không hợp lệ.

**Binary data không phải text.** Một buffer ảnh, âm thanh hoặc payload mã hóa nên được biểu diễn bằng kiểu bytes hoặc cơ chế truyền binary phù hợp, không tự động coi nó là chuỗi ký tự.

## 10. Giá trị thiếu, null và giá trị mặc định

Một vấn đề quan trọng trong serialization là phân biệt:

- Field không xuất hiện.
- Field xuất hiện với giá trị null.
- Field xuất hiện với giá trị mặc định như 0, false hoặc chuỗi rỗng.
- Field không được hỗ trợ bởi phiên bản schema hiện tại.
- Field có nhưng không hợp lệ.

Những trạng thái này có thể mang ý nghĩa khác nhau.

Ví dụ, một message cập nhật hồ sơ:

~~~text
{
  "display_name": null
}
~~~

Có thể có nghĩa “xóa display name”. Nếu field không xuất hiện, có thể có nghĩa “không thay đổi display name”. Nhưng quy tắc đó phải được schema/API định nghĩa; không được suy luận tự động.

Trong bộ nhớ, một object có thể biểu diễn các trạng thái bằng nullable reference, optional value, presence bit hoặc sentinel. Khi serialize, cần giữ đúng sự phân biệt mà hợp đồng yêu cầu.

## 11. Schema: hợp đồng dữ liệu giữa bên gửi và bên nhận

**Schema** mô tả cấu trúc và quy tắc dữ liệu mà các bên thống nhất. Nó có thể xác định tên field, tag, kiểu, required/optional, default, giới hạn, enum và quan hệ.

Một schema giúp:

- Bên gửi biết field nào được encode.
- Bên nhận biết cách decode byte sequence.
- Công cụ kiểm tra dữ liệu hợp lệ.
- Quản lý thay đổi theo phiên bản.
- Sinh code hoặc cấu trúc dữ liệu cho runtime.
- Hỗ trợ tài liệu và kiểm thử tương thích.

Schema không nhất thiết mô tả chính xác layout object trong RAM. Hai runtime có thể dùng hai kiểu object khác nhau nhưng cùng tuân thủ một schema trao đổi.

### 11.1. Schema và in-memory type

| Schema dữ liệu | Kiểu/đối tượng trong bộ nhớ |
| --- | --- |
| Quy định field và ý nghĩa dữ liệu được trao đổi. | Quy định hoặc được runtime/compiler triển khai thành layout nội bộ. |
| Có thể ổn định qua nhiều phiên bản nếu giữ compatibility. | Có thể thay đổi theo compiler, runtime hoặc build. |
| Không cần lưu pointer máy của bên gửi. | Có thể chứa pointer/reference. |
| Có thể dùng tag và wire type. | Có thể dùng offset field, header và metadata nội bộ. |
| Có thể được nhiều ngôn ngữ/runtime cùng đọc. | Thường gắn với cách triển khai cụ thể. |

Một schema được dùng để sinh struct/class ở mỗi môi trường. Những kiểu đó là **mapping** từ schema vào representation riêng của từng runtime.

## 12. Schema evolution và tương thích phiên bản

Dữ liệu thường sống lâu hơn process tạo ra nó. Một file được ghi hôm nay có thể được đọc sau khi phần mềm đã nâng cấp. Một message có thể đi qua những service chạy phiên bản khác nhau. Vì vậy, định dạng tuần tự hóa cần có chính sách evolution.

Các thay đổi thường gặp:

- Thêm field mới.
- Bỏ field cũ.
- Đổi tên field.
- Đổi kiểu hoặc miền giá trị.
- Thay đổi ý nghĩa của field.
- Đổi default.
- Thay cấu trúc lồng nhau.
- Thêm giá trị enum hoặc trạng thái mới.

Không phải mọi thay đổi đều tương thích. Ví dụ, thêm field optional có thể tương thích nếu reader cũ bỏ qua field chưa biết và reader mới có default phù hợp. Đổi kiểu integer sang string có thể phá reader cũ nếu không có quy tắc chuyển đổi.

### 12.1. Forward và backward compatibility

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Backward compatibility** | Reader mới có thể đọc dữ liệu được tạo bởi writer cũ. |
| **Forward compatibility** | Reader cũ có thể xử lý dữ liệu mới theo quy tắc an toàn, thường bằng cách bỏ qua field chưa biết hoặc dùng fallback. |
| **Full compatibility** | Hệ thống hỗ trợ cả hai hướng theo phạm vi được định nghĩa. |
| **Breaking change** | Thay đổi khiến reader/writer cũ không còn hiểu đúng dữ liệu mới hoặc ngược lại. |

Các thuật ngữ có thể được định nghĩa hơi khác giữa công cụ schema. Khi thiết kế API hoặc message bus, cần nêu rõ hướng tương thích và phiên bản nào phải giao tiếp với nhau.

### 12.2. Field tag và reserved identifier

Một số binary format dùng số tag thay cho tên field trong mỗi message. Khi xóa field, không nên tùy tiện tái sử dụng tag cũ nếu dữ liệu cũ còn tồn tại; tag đó có thể được hiểu nhầm thành field mới. Cần giữ quy tắc reserved ID/name theo đặc tả của format.

## 13. Serialization và marshalling, encoding, persistence

Các thuật ngữ gần nhau nhưng không hoàn toàn đồng nghĩa:

| Thuật ngữ | Ý nghĩa thường dùng |
| --- | --- |
| **Serialization** | Chuyển dữ liệu hoặc object thành dạng byte/representation có thể lưu hoặc truyền. |
| **Deserialization** | Đọc representation đã tuần tự hóa và tái tạo dữ liệu/object. |
| **Marshalling** | Chuẩn bị và đóng gói dữ liệu/đối số qua ranh giới gọi hoặc process; có thể bao gồm chuyển kiểu và serialization. |
| **Encoding** | Ánh xạ dữ liệu sang một representation cụ thể, như UTF-8, Base64 hoặc wire encoding. |
| **Decoding** | Chuyển representation được mã hóa trở lại dữ liệu tương ứng. |
| **Persistence** | Lưu dữ liệu qua thời gian, thường để tồn tại sau khi process kết thúc. |
| **Transport framing** | Đóng khung message trong stream/protocol, xác định ranh giới và độ dài message. |

Serialization có thể là một phần của marshalling; encoding là khái niệm rộng hơn; persistence là mục tiêu lưu bền vững. Một file có thể dùng serialization format nhưng vẫn cần metadata về version, checksum, encryption và atomic write.

## 14. Vì sao không thể serialize mọi object một cách tự động?

Một object đang chạy có thể chứa trạng thái không thể hoặc không nên chuyển thành dữ liệu bền vững:

- Pointer tới vùng nhớ khác.
- Handle file/socket thuộc process hiện tại.
- Mutex hoặc lock đang được giữ.
- Thread hoặc continuation gắn với runtime nội bộ.
- Function pointer, callback hoặc mã thực thi.
- Tài nguyên thiết bị.
- Kết nối database hoặc transaction đang mở.
- Reference tới object có vòng đời do GC quản lý.
- Trạng thái bảo mật hoặc token không được phép lưu.

Muốn serialize, cần quyết định:

1. Field nào là dữ liệu có ý nghĩa và được phép lưu?
2. Field nào có thể tái tạo khi khôi phục?
3. Field nào phải loại bỏ?
4. Quan hệ object nào cần giữ identity?
5. Tài nguyên ngoài process sẽ được mở lại thế nào?
6. Side effect đã thực hiện được đối soát ra sao?

Một serializer có thể hỗ trợ hook tùy chỉnh để chuyển object thành DTO hoặc record. Đây là một cách tách **mô hình domain/runtime** khỏi **mô hình truyền tải/lưu trữ**.

## 15. Validation và bảo mật khi giải tuần tự hóa

Dữ liệu serialize có thể đến từ nguồn không tin cậy. Decoder không nên giả định byte sequence hợp lệ chỉ vì nó có header hoặc schema đúng tên.

Cần kiểm tra:

- Kích thước tổng message và kích thước từng field.
- Độ sâu nesting và số lượng phần tử.
- Length prefix có vượt giới hạn hoặc gây tràn số không.
- Tag/type có hợp lệ không.
- String có encoding hợp lệ không.
- Giá trị số có nằm trong miền cho phép không.
- Enum và trạng thái có được hỗ trợ không.
- Reference ID có tồn tại và không tạo chu trình nguy hiểm không.
- Có duplicate key hoặc field ambiguity không.
- Payload có gây cấp phát bộ nhớ quá lớn hoặc tiêu thụ CPU bất thường không.

Một số serializer cũ hỗ trợ khôi phục trực tiếp object/class và có thể kích hoạt constructor, hook hoặc hành vi tùy chỉnh. Nếu nhận dữ liệu không tin cậy, kiểu cơ chế này có thể tạo rủi ro thực thi mã hoặc truy cập tài nguyên. Nên ưu tiên format dữ liệu có schema rõ và mapping sang kiểu dữ liệu được phép; tránh deserialize object tùy ý từ nguồn không tin cậy.

**Serialization không phải encryption.** Nếu dữ liệu nhạy cảm, cần bảo vệ kênh truyền hoặc mã hóa khi lưu, quản lý khóa đúng cách và tránh log payload bí mật. Checksum phát hiện lỗi ngẫu nhiên không thay thế chữ ký hoặc MAC để xác thực nguồn gửi.

## 16. Zero-copy và memory-mapped data: khi nào hai representation gần nhau?

Một số hệ thống muốn tránh copy dữ liệu giữa buffer và object để tăng hiệu năng. Các kỹ thuật như zero-copy, memory-mapped file, shared memory hoặc view trên binary buffer có thể cho phép chương trình đọc trực tiếp một vùng byte.

Tuy nhiên, **zero-copy không có nghĩa raw object layout tự động trở thành portable**. Thường cần một wire layout được thiết kế có chủ đích:

- Field có offset và length xác định.
- Byte order được quy định.
- Alignment và padding có quy tắc.
- Version và magic/header được kiểm tra.
- Không chứa pointer tùy ý tới process khác.
- Truy cập dữ liệu được kiểm tra bounds.
- Lifetime của buffer được bảo đảm trong suốt thời gian view còn sử dụng.

### 16.1. So sánh ba cách tiếp cận

| Cách | Mô tả | Phù hợp |
| --- | --- | --- |
| Copy và decode thành object | Tạo representation native mới từ byte sequence. | Hệ thống cần object thuận tiện và lifetime độc lập với buffer. |
| View trực tiếp trên buffer | Truy cập field thông qua offset hoặc accessor mà không copy toàn bộ. | Payload lớn, đọc nhiều, schema layout ổn định. |
| Raw memory mapping | Ánh xạ file/vùng nhớ vào address space. | Storage hoặc IPC được thiết kế với layout, alignment và version cụ thể. |

View zero-copy có thể giảm allocation nhưng tăng ràng buộc lifetime: nếu buffer bị giải phóng hoặc thay đổi trong khi view còn tồn tại, dữ liệu trở nên không hợp lệ. Cần xác định ai sở hữu buffer và ai được phép sửa.

## 17. Ví dụ đầy đủ: gửi dữ liệu giữa hai service

Giả sử service A và service B đều xử lý đơn hàng nhưng được triển khai bằng runtime khác nhau.

Trong service A, đơn hàng có thể là object graph:

- Order object chứa customer reference.
- Item collection chứa các item object.
- Product object được chia sẻ giữa nhiều item.
- Runtime thêm metadata cho object và quản lý heap.

Khi gửi sang service B, A chuyển object thành một message theo schema:

~~~text
OrderMessage:
    order_id: string
    customer_id: string
    items:
        - product_id: string
          quantity: integer
          unit_price_minor: integer
    currency: string
    schema_version: integer
~~~

B nhận byte sequence, kiểm tra framing và schema, decode thành kiểu dữ liệu phù hợp với runtime của B. B có thể dùng một object layout hoàn toàn khác, hoặc giữ dữ liệu trong buffer nếu có thiết kế zero-copy.

~~~mermaid
sequenceDiagram
    participant A as Service A / runtime A
    participant W as Serialization format
    participant N as Network
    participant B as Service B / runtime B

    A->>A: Đọc object graph trong RAM
    A->>W: Map field theo schema và encode
    W->>N: Gửi byte sequence
    N->>W: Nhận byte sequence
    W->>B: Validate và decode
    B->>B: Tạo representation riêng trong RAM
    B->>B: Thực hiện nghiệp vụ
~~~

Điều được bảo toàn là **ý nghĩa dữ liệu theo schema**, không phải địa chỉ, layout, header hoặc danh tính object nội bộ của A.

### 17.1. Điều gì xảy ra nếu schema thay đổi?

Giả sử phiên bản mới thêm trường delivery_note. Service B cũ có thể bỏ qua field mới nếu format và reader hỗ trợ unknown field; service B mới có thể đọc dữ liệu cũ và dùng default nếu field vắng mặt. Nhưng nếu thay quantity từ integer sang một cấu trúc không tương thích, cần migration hoặc versioning rõ.

Đừng để việc thay đổi class/struct nội bộ vô tình thay đổi wire format. Hãy dùng schema và mapping có chủ đích.

## 18. Ví dụ lưu trạng thái để khôi phục sau restart

Một job đang xử lý hàng triệu bản ghi. Runtime giữ trong RAM:

- Buffer đang đọc.
- Iterator/cursor nội bộ.
- Con trỏ tới bộ tích lũy.
- Thread/task state.
- Một số cache tạm.

Không nên ghi toàn bộ những thứ đó xuống file như một raw memory dump rồi mong process mới sử dụng được. Thay vào đó, ứng dụng có thể lưu checkpoint logic:

~~~text
job_id: JOB-501
input_source: dataset-2026-12
input_version: 9
next_record: 250000
processed_count: 249999
aggregate_total: 7350012
checkpoint_schema: 2
status: RUNNING
~~~

Sau restart, process mới đọc checkpoint, xác minh input version, tạo lại buffer/cursor/allocator object và tiếp tục từ next_record. Nếu nguồn dữ liệu thay đổi, nó cần từ chối resume hoặc áp dụng chính sách reconciliation.

Đây là ví dụ cho thấy **serialization phục vụ khôi phục trạng thái logic**, trong khi runtime representation được tạo lại theo process và phiên bản hiện tại.

## 19. Checklist khi thiết kế một định dạng tuần tự hóa

- [ ] Đã xác định mục tiêu: network, persistence, IPC, cache hay snapshot?
- [ ] Có schema/contract rõ về field, kiểu và ý nghĩa?
- [ ] Có quy tắc cho byte order, length, string encoding và numeric range?
- [ ] Đã phân biệt absent, null và default?
- [ ] Có chính sách unknown field và schema evolution?
- [ ] Có versioning và migration cho dữ liệu tồn tại lâu?
- [ ] Object graph có sharing hoặc cycle cần bảo toàn không?
- [ ] Pointer, handle, lock, thread và tài nguyên process-local đã được loại bỏ hoặc chuyển thành định danh logic?
- [ ] Decoder có giới hạn kích thước, độ sâu, số phần tử và cấp phát?
- [ ] Có kiểm tra tính toàn vẹn và xác thực nguồn khi cần?
- [ ] Có test tương thích giữa writer/reader phiên bản khác nhau?
- [ ] Có cân nhắc zero-copy và lifetime của buffer?
- [ ] Có tránh serialize raw memory hoặc object nội bộ tùy tiện?
- [ ] Có chính sách bảo vệ dữ liệu nhạy cảm trong storage, transport và log?

## 20. Những nhầm lẫn cần tránh

**“Object trong RAM và JSON là cùng một dữ liệu.”** Chúng có thể biểu diễn cùng ý nghĩa, nhưng cấu trúc, metadata và byte representation khác nhau.

**“Ghi nguyên struct xuống file là serialization.”** Chỉ khi layout nhị phân được quy định rõ và kiểm soát tương thích; nếu không, đó chỉ là raw memory dump dễ hỏng.

**“Định dạng binary luôn portable.”** Không. Nó chỉ portable nếu đặc tả quy định byte order, kiểu, length, version và những chi tiết liên quan.

**“Serialization giữ nguyên pointer và object identity.”** Không mặc định. Cần cơ chế ID/reference riêng nếu muốn bảo toàn quan hệ và identity.

**“Decode thành công nghĩa dữ liệu hợp lệ.”** Không. Cần validation theo schema và quy tắc nghiệp vụ; một message đúng cú pháp vẫn có thể chứa giá trị không được phép.

**“Serialization là encryption.”** Không. Encode/decode không che giấu dữ liệu; bảo mật cần cơ chế mã hóa và xác thực riêng.

**“Thay class/struct nội bộ có thể tự động thay wire format.”** Không nên. Representation nội bộ có thể thay đổi độc lập với hợp đồng trao đổi dữ liệu.

**“Zero-copy nghĩa là không cần quản lý lifetime.”** Ngược lại, view trên buffer đòi hỏi lifetime và ownership chặt chẽ.

## 21. Ghi nhớ

**Biểu diễn trong bộ nhớ** phục vụ việc chương trình truy cập và quản lý dữ liệu khi thực thi. Nó có thể chứa pointer, reference, object header, metadata, alignment, padding và trạng thái chỉ có ý nghĩa trong process/runtime hiện tại.

**Định dạng tuần tự hóa** là hợp đồng chuyển dữ liệu thành byte để lưu hoặc trao đổi. Nó cần quy định cấu trúc, kiểu, encoding, version, validation và tương thích. Khi giải mã, runtime tạo một representation phù hợp với môi trường nhận; không cần tái tạo layout RAM của bên gửi.

Ba nguyên tắc cốt lõi:

1. **Tách dữ liệu logic khỏi layout nội bộ:** không để pointer, padding hay metadata runtime vô tình trở thành wire contract.
2. **Thiết kế schema và version có chủ đích:** quy định kiểu, giá trị thiếu/null, byte order, encoding, giới hạn và cách tiến hóa.
3. **Khôi phục theo ý nghĩa, không theo địa chỉ cũ:** lưu định danh và trạng thái cần thiết; tái tạo object, handle và tài nguyên trong process mới.

Phân biệt hai representation giúp chương trình giao tiếp giữa runtime, process, máy và phiên bản khác nhau mà vẫn giữ đúng ý nghĩa dữ liệu, đồng thời tránh lỗi tương thích, rò rỉ bộ nhớ và rủi ro bảo mật.
