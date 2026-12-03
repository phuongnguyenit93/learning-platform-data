# Phân biệt API, ABI, giao thức và định dạng dữ liệu

Hai thành phần phần mềm có thể cùng “nói chuyện” với nhau theo nhiều cách. Một thư viện cung cấp hàm để chương trình gọi; một module nhị phân cần thống nhất cách truyền tham số và trả kết quả; hai dịch vụ cần thống nhất cách gửi thông điệp; còn dữ liệu được trao đổi cần có cách biểu diễn mà cả hai bên hiểu. Những hợp đồng này liên quan với nhau nhưng nằm ở các tầng khác nhau: **API**, **ABI**, **protocol** và **data format**.

Bài thuộc chương **ABI và tương tác** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Bài tập trung vào ranh giới tương tác giữa các thành phần: từ mã nguồn và module nhị phân trong cùng process tới thông điệp giữa process hoặc hệ thống; giải thích điều gì phải tương thích, điều gì có thể thay đổi và cách kiểm thử khi nâng cấp.

Sau bài học, bạn có thể:

- Phân biệt API, ABI, protocol và data format theo tầng hợp đồng.
- Giải thích vì sao hai chương trình dùng cùng API vẫn có thể không tương thích nhị phân.
- Nhận diện các thành phần ABI như calling convention, symbol, type layout và ownership.
- Phân biệt protocol với transport và data format.
- Hiểu cách FFI, dynamic linking và plugin boundary phụ thuộc ABI.
- Phân tích source compatibility, binary compatibility và wire compatibility.
- Thiết kế versioning và nâng cấp an toàn giữa các thành phần.
- Chọn đúng loại kiểm thử cho API, ABI, protocol và format.

## 1. Bốn lớp hợp đồng tương tác

Khi một thành phần sử dụng thành phần khác, hai bên cần thống nhất cách gọi, cách truyền dữ liệu hoặc cách diễn giải thông điệp. Có thể chia các hợp đồng thành bốn lớp:

| Lớp | Câu hỏi chính | Ví dụ |
|---|---|---|
| **API (Application Programming Interface)** | Người viết chương trình gọi hoặc sử dụng thành phần bằng những thao tác nào? | Hàm, method, type công khai, interface, thư viện client |
| **ABI (Application Binary Interface)** | Mã máy đã biên dịch gọi nhau và trao đổi dữ liệu nhị phân theo quy tắc nào? | Calling convention, symbol, register/stack, struct layout, object format |
| **Protocol (giao thức)** | Hai endpoint trao đổi thông điệp và điều khiển phiên giao tiếp ra sao? | HTTP, DNS, TLS, giao thức RPC, giao thức IPC |
| **Data format (định dạng dữ liệu)** | Byte hoặc cấu trúc dữ liệu được mã hóa và diễn giải như thế nào? | JSON, CBOR, Protocol Buffers, XML, CSV, định dạng file nhị phân |

~~~mermaid
flowchart TD
    A["Thành phần A muốn dùng thành phần B"] --> B["API: thao tác và kiểu được công bố"]
    B --> C["ABI: cách gọi và biểu diễn ở mức nhị phân"]
    C --> D["Protocol: quy tắc trao đổi thông điệp"]
    D --> E["Data format: biểu diễn dữ liệu"]
    E --> F["Byte / giá trị được bên nhận diễn giải"]
~~~

Sơ đồ mô tả các câu hỏi cần giải quyết, không có nghĩa mọi tương tác đều đi qua đủ bốn lớp theo đúng thứ tự. Một lời gọi hàm trong cùng process thường cần API và ABI nhưng không cần protocol mạng. Hai dịch vụ có thể dùng protocol và data format mà không chia sẻ ABI.

### 1.1. Một ví dụ để thấy sự khác nhau

Giả sử ứng dụng cần lưu một bản ghi:

- API quy định có thao tác `save_record(record)` và kiểu `Record`.
- ABI quy định lời gọi hàm truyền con trỏ/tham số ở đâu, kiểu trả về ra sao, struct được căn chỉnh thế nào và ai giải phóng bộ nhớ.
- Protocol quy định client gửi request tới server bằng message nào, xác thực ra sao, timeout và lỗi được biểu diễn thế nào.
- Data format quy định các trường của `Record` được mã hóa thành JSON, protobuf hay byte layout riêng.

Cùng một API có thể được triển khai bằng ABI khác nhau. Cùng một protocol có thể mang nhiều data format. Cùng một data format có thể được gửi qua nhiều protocol hoặc lưu trong tệp.

## 2. API: hợp đồng ở mức sử dụng

**API** mô tả những gì một thành phần cho phép bên khác sử dụng và cách bên gọi yêu cầu chức năng đó. API có thể là:

- Hàm và method công khai.
- Type, interface, constant và enum.
- Quy tắc tham số, giá trị trả về và lỗi.
- Điều kiện trước/sau, side effect và vòng đời tài nguyên.
- API của thư viện, hệ điều hành, dịch vụ hoặc thiết bị.

API là khái niệm rộng. Trong bài này, khi so sánh với ABI, từ API chủ yếu nói tới hợp đồng mà người viết mã nguồn nhìn thấy: tên thao tác, kiểu dữ liệu và semantics sử dụng.

### 2.1. API không chỉ là chữ ký hàm

Hai hàm có cùng tên và tham số vẫn có thể có API semantics khác nhau. Ví dụ:

- Hàm có thể trả kết quả ngay hoặc chỉ xác nhận request đã được xếp hàng.
- Hàm có thể nhận ownership của buffer hoặc chỉ mượn buffer trong thời gian gọi.
- Hàm có thể ném lỗi, trả error code hoặc dùng callback.
- Hàm có thể thread-safe hoặc chỉ được gọi từ một thread cụ thể.
- Hàm có thể retry an toàn hoặc tạo side effect không thể lặp.

Một API tốt cần mô tả cả hành vi và giới hạn, không chỉ danh sách hàm.

### 2.2. API source-level

API source-level thường được công bố qua header, interface declaration, package/module, tài liệu hoặc schema. Người phát triển dùng nó để viết và biên dịch mã gọi.

Ví dụ khái niệm:

~~~text
open_document(path) -> DocumentHandle
read_document(handle, buffer, capacity) -> ReadResult
close_document(handle) -> Result
~~~

Chữ ký này cho biết tên và dạng thao tác, nhưng tài liệu vẫn cần nói rõ:

- `path` dùng encoding nào và được phân giải trong namespace nào?
- `buffer` do caller hay thư viện sở hữu?
- `ReadResult` có thể biểu diễn partial read và EOF không?
- Handle có dùng được đồng thời từ nhiều thread không?
- `close_document` có thể thất bại hoặc gọi nhiều lần không?

### 2.3. API service

API của dịch vụ có thể công bố endpoint, operation, request/response schema và error model. Khi được gọi qua process hoặc mạng, API service thường được hiện thực bằng một protocol cụ thể.

Ví dụ, một API có thao tác `CreateOrder` có thể được gọi qua HTTP, message broker hoặc IPC. API mô tả chức năng nghiệp vụ; protocol quy định cách truyền request và response.

## 3. ABI: hợp đồng ở mức nhị phân

**ABI (Application Binary Interface)** quy định cách các thành phần đã biên dịch tương tác ở mức mà CPU, linker, loader và runtime có thể thực thi. ABI quan trọng khi một executable gọi shared library, plugin, module native, runtime system library hoặc mã được biên dịch bằng toolchain khác.

ABI thường bao gồm một hoặc nhiều phần:

- Calling convention và quy tắc truyền tham số/giá trị trả về.
- Register nào được caller hoặc callee bảo toàn.
- Quy tắc stack frame, stack alignment và cleanup.
- Kích thước, alignment, padding và layout của kiểu dữ liệu.
- Symbol naming, mangling, visibility và symbol versioning.
- Cách biểu diễn enum, boolean, floating-point, pointer và aggregate.
- Quy tắc exception/unwind, RTTI hoặc object model nếu có.
- Ownership và allocator boundary đối với vùng nhớ/tài nguyên.
- Thread-local storage, callback và quy tắc gọi qua thread.
- Binary object format và dynamic linking conventions.

ABI phụ thuộc vào kiến trúc CPU, hệ điều hành, định dạng binary, compiler/toolchain và runtime liên quan. Một thư viện không thể chỉ tuyên bố “ABI giống nhau” mà không xác định phạm vi nền tảng và phiên bản được hỗ trợ.

### 3.1. Calling convention

Calling convention quy định hai bên thực hiện một lời gọi hàm ở mức máy như thế nào. Nó có thể xác định:

- Tham số nào được đặt trong register.
- Tham số nào được đặt trên stack.
- Giá trị trả về nằm trong register, vùng nhớ hay qua con trỏ ẩn.
- Register nào phải được bảo toàn.
- Stack được căn chỉnh ra sao.
- Bên gọi hay bên được gọi chịu trách nhiệm điều chỉnh stack.
- Cách truyền tham số biến thiên (variadic arguments).

Nếu caller và callee dùng calling convention không tương thích, callee có thể đọc sai tham số, trả kết quả sai hoặc làm hỏng trạng thái register/stack.

### 3.2. Data layout trong ABI

ABI quy định cách một kiểu dữ liệu được đặt trong bộ nhớ. Các thuộc tính có thể gồm:

- Kích thước của từng kiểu scalar.
- Alignment của kiểu.
- Offset của từng field trong struct/record.
- Padding giữa các field hoặc cuối struct.
- Cách biểu diễn enum và bit field.
- Quy tắc layout của union, array và aggregate.

Ví dụ, hai compiler có thể hiểu cùng một khai báo struct ở mức source nhưng tạo layout khác nếu ABI, packing option hoặc target khác nhau. Nếu một bên ghi field tại offset 8 còn bên kia đọc offset 4, dữ liệu bị diễn giải sai.

### 3.3. Symbol và linking

Khi một binary tham chiếu tới hàm trong thư viện, linker/loader cần tìm symbol phù hợp. ABI liên quan tới:

- Tên symbol sau khi compiler tạo ra.
- Symbol có được export hay không.
- Symbol version nào được yêu cầu.
- Shared library nào cung cấp symbol.
- Quy tắc relocation và load address.

Một thay đổi tên symbol hoặc bỏ export có thể làm binary cũ không load/link được, ngay cả khi chức năng tương đương vẫn tồn tại dưới tên mới.

### 3.4. ABI không chỉ là calling convention

Calling convention là phần quan trọng nhưng ABI rộng hơn. Một hàm có thể được gọi đúng nhưng vẫn hỏng ở bước sau nếu hai bên không thống nhất:

- Layout của struct.
- Allocator dùng để cấp phát và giải phóng.
- Quy tắc exception/unwind qua module boundary.
- Object/vtable layout.
- Ownership và lifetime của buffer.
- Phiên bản symbol hoặc binary runtime.

## 4. Vì sao cùng API vẫn có thể khác ABI?

Giả sử một thư viện công bố hàm có cùng tên và chữ ký ở hai bản build. Người dùng source code vẫn biên dịch thành công, nhưng binary mới có thể không tương thích với executable đã build trước đó.

Một số thay đổi có thể phá ABI:

- Đổi calling convention.
- Đổi kích thước hoặc alignment của kiểu công khai.
- Thêm field vào struct được caller cấp phát trực tiếp.
- Đổi thứ tự field hoặc kiểu field.
- Đổi cách trả về một aggregate.
- Đổi tên/mangling hoặc visibility của symbol.
- Thay object layout hoặc vtable.
- Đổi allocator/ownership contract qua boundary.

### 4.1. Source compatibility và binary compatibility

| Tình huống | Source compatibility | Binary compatibility |
|---|---|---|
| Thêm hàm mới, giữ nguyên hàm cũ | Thường giữ được | Thường giữ được nếu không đổi symbol/layout hiện có |
| Đổi tên hàm nhưng giữ implementation | Mã nguồn cũ cần sửa | Binary cũ có thể không tìm thấy symbol |
| Thêm field vào struct công khai | Có thể cần sửa source tùy cách dùng | Có thể phá layout và kích thước ABI |
| Đổi implementation nội bộ, giữ API và ABI | Giữ được | Có thể giữ được |
| Đổi calling convention | Source có thể vẫn nhìn tương tự | Phá ABI |

Đây là xu hướng chung; kết quả cụ thể phụ thuộc cách API được thiết kế, cách compile và cơ chế compatibility của nền tảng.

### 4.2. Opaque handle giúp giảm coupling ABI

Thay vì để caller tự cấp phát một struct có layout công khai, thư viện có thể trả về một handle opaque:

~~~text
handle = library_create(config)
library_do_work(handle)
library_destroy(handle)
~~~

Caller không biết layout nội bộ của đối tượng. Thư viện có thể thay đổi cấu trúc bên trong mà không buộc caller hiểu field hoặc kích thước object, miễn là ABI của các hàm và semantics handle được giữ tương thích.

Opaque handle không loại bỏ mọi vấn đề ABI, nhưng giúp che giấu layout và quản lý ownership ở một phía.

## 5. ABI giữa các ngôn ngữ và FFI

**Foreign Function Interface (FFI)** là cơ chế cho phép một thành phần được viết hoặc biên dịch trong môi trường ngôn ngữ/runtime này gọi thành phần ở môi trường khác. Để FFI hoạt động, hai bên phải thống nhất ABI và cách ánh xạ kiểu dữ liệu.

Ví dụ:

- Runtime cấp cao gọi thư viện native.
- Plugin native được host load động.
- Module tính toán được biên dịch riêng và được ứng dụng gọi.
- Một thư viện hệ thống cung cấp API cho nhiều ngôn ngữ.

### 5.1. Các vấn đề FFI cần giải quyết

| Vấn đề | Câu hỏi |
|---|---|
| Calling convention | Hai bên truyền tham số và trả kết quả theo quy tắc nào? |
| Type mapping | Kiểu số, boolean, enum, struct và string tương ứng ra sao? |
| Memory ownership | Ai cấp phát và ai giải phóng? Dùng allocator nào? |
| Lifetime | Buffer/handle phải sống tới thời điểm nào? |
| Error mapping | Exception, error code và panic/failure được chuyển qua boundary thế nào? |
| Callback | Callback chạy trên thread nào và có thể gọi lồng không? |
| Thread safety | Hàm native có được gọi đồng thời không? |
| String encoding | Chuỗi dùng UTF-8, UTF-16 hay encoding khác? |
| Alignment | Vùng nhớ truyền qua có đáp ứng alignment không? |

### 5.2. C ABI thường được dùng làm boundary

Một C ABI có thể được dùng như một boundary tương đối đơn giản giữa các toolchain vì nó thường tránh một số chi tiết object model đặc thù của ngôn ngữ. Tuy nhiên, vẫn phải thống nhất target platform, calling convention, type widths, struct layout, symbol naming và ownership.

Không nên coi mọi compiler hoặc mọi nền tảng có một C ABI duy nhất không thay đổi. Phải xác định ABI cụ thể được hỗ trợ.

### 5.3. Vì sao C++ ABI có thể phức tạp?

Một ABI cho ngôn ngữ có object model phong phú có thể phải quy định thêm:

- Name mangling.
- Class/struct layout và multiple inheritance.
- Vtable và virtual dispatch.
- RTTI.
- Exception propagation và unwind metadata.
- Template instantiation và symbol visibility.

Các toolchain hoặc runtime khác nhau có thể không tương thích ABI ở những phần này. Một boundary C đơn giản hoặc protocol message có thể giảm coupling khi cần tương tác giữa môi trường build khác nhau.

### 5.4. Không để exception tùy tiện vượt qua FFI boundary

Exception hoặc cơ chế lỗi riêng của một runtime không nhất thiết tương thích với runtime khác. Boundary nên định nghĩa rõ cách chuyển lỗi: error code, status object, result structure hoặc một ABI exception mechanism đã được thống nhất.

Tương tự, không nên giải phóng bộ nhớ ở runtime B bằng allocator của runtime A trừ khi ABI quy định rõ điều đó. Một quy tắc an toàn phổ biến là thành phần cấp phát cũng cung cấp thao tác giải phóng tương ứng.

## 6. Protocol: hợp đồng trao đổi thông điệp

**Protocol (giao thức)** quy định các bên giao tiếp trao đổi thông điệp như thế nào và phải tuân thủ trạng thái/luồng tương tác nào.

Protocol có thể xác định:

- Cách bắt đầu và kết thúc phiên.
- Message type và thứ tự hợp lệ.
- Message framing hoặc ranh giới thông điệp.
- Handshake, authentication và negotiation.
- Request/response hoặc publish/subscribe.
- Timeout, retry, acknowledgement và flow control.
- Error response và trạng thái phiên.
- Quy tắc tương thích phiên bản.

Protocol có thể chạy trên TCP, UDP, QUIC, pipe, shared memory hoặc transport khác. Transport cung cấp cách chuyển byte; protocol quy định ý nghĩa và cách tương tác của các byte đó.

### 6.1. Protocol không đồng nghĩa transport

Ví dụ:

- TCP cung cấp luồng byte có thứ tự và cơ chế truyền tin cậy ở tầng transport.
- HTTP định nghĩa semantics request/response ở tầng ứng dụng.
- TLS cung cấp bảo mật kênh và xác thực theo cấu hình.
- Một RPC protocol có thể định nghĩa method, message, status và metadata.

HTTP có thể chạy trên các transport khác nhau tùy phiên bản; protocol và transport là các lớp riêng dù thường được triển khai cùng nhau.

### 6.2. Message framing

Nếu transport là byte stream, hai bên cần biết một message kết thúc ở đâu. Một protocol có thể dùng:

- Length prefix.
- Delimiter.
- Fixed-size header chứa payload length.
- Chunked framing.
- Một cấu trúc frame có header và body.

Không có framing thống nhất, bên nhận có thể ghép hai message hoặc chia một message thành nhiều lần đọc khác nhau.

### 6.3. State machine của protocol

Một protocol có thể yêu cầu thứ tự như:

1. Kết nối.
2. Handshake/version negotiation.
3. Xác thực.
4. Gửi request hợp lệ.
5. Nhận response hoặc acknowledgement.
6. Đóng phiên.

Nếu một bên gửi message ở trạng thái không hợp lệ, peer có thể từ chối, đóng kết nối hoặc trả protocol error.

## 7. Data format: hợp đồng biểu diễn dữ liệu

**Data format** quy định cách dữ liệu được biểu diễn thành byte hoặc cấu trúc có thể lưu trữ/truyền đi và được giải mã trở lại.

Ví dụ:

- JSON và XML: định dạng văn bản có cấu trúc.
- CSV: biểu diễn dữ liệu dạng bảng bằng văn bản.
- CBOR: định dạng nhị phân tổng quát.
- Protocol Buffers: định dạng nhị phân có schema và field number.
- Avro: định dạng serialization có schema.
- Định dạng file riêng: header, chunk, index và payload theo cấu trúc được định nghĩa.

### 7.1. Data format trả lời câu hỏi nào?

- Có những field nào?
- Field có kiểu gì?
- Field có bắt buộc hay tùy chọn?
- Số nguyên và số thực được mã hóa ra sao?
- Chuỗi dùng encoding nào?
- Giá trị null, missing và default khác nhau thế nào?
- Thứ tự byte, alignment hoặc field tag được quy định ra sao?
- Schema được nhận diện/versioning như thế nào?

Data format không tự quy định phải gửi qua TCP hay ghi vào file. Một định dạng có thể được dùng trong nhiều transport và nhiều ứng dụng.

### 7.2. Format không đồng nghĩa schema

Format quy định cách biểu diễn. Schema mô tả cấu trúc và ý nghĩa của một loại dữ liệu cụ thể. JSON là một format; schema có thể quy định object JSON phải có `id`, `created_at` và `status` với kiểu/giới hạn nhất định.

Một format có thể được dùng với nhiều schema. Ngược lại, cùng một schema logic có thể được biểu diễn bằng JSON, protobuf hoặc một format khác.

### 7.3. Encoding và representation

Hai bên cần thống nhất:

- Character encoding, thường là UTF-8 hoặc UTF-16 tùy format.
- Byte order (endianness) nếu có số nhị phân nhiều byte.
- Signed/unsigned và width của số nguyên.
- Cách biểu diễn floating point.
- Đơn vị thời gian, timezone và precision.
- Cách biểu diễn decimal/currency.
- Cách biểu diễn binary payload.

Nếu không thống nhất, hai bên có thể parse được byte nhưng diễn giải giá trị khác nhau.

## 8. Protocol và data format khác nhau thế nào?

Protocol thường mang hoặc tham chiếu tới một data format, nhưng hai khái niệm không thay thế nhau.

| Tiêu chí | Protocol | Data format |
|---|---|---|
| Trọng tâm | Cách các bên tương tác và trao đổi | Cách dữ liệu được biểu diễn |
| Quy định | Message type, framing, state, handshake, error, flow control | Field, type, encoding, tag, byte layout |
| Có thể dùng độc lập? | Cần một cách biểu diễn message nhưng có thể hỗ trợ nhiều format | Có thể lưu file hoặc truyền qua nhiều protocol |
| Ví dụ | HTTP, DNS, TLS, RPC protocol | JSON, CBOR, protobuf, XML |
| Thay đổi ảnh hưởng | Client/server state machine và interoperability | Khả năng parse/diễn giải payload |

### 8.1. Ví dụ HTTP và JSON

Một HTTP request có thể dùng:

- HTTP làm protocol request/response.
- TCP hoặc QUIC làm transport tùy phiên bản.
- TLS để bảo vệ kênh nếu được cấu hình.
- JSON làm data format cho body.

Thay JSON bằng protobuf có thể giữ một phần protocol HTTP nhưng thay đổi hợp đồng payload và yêu cầu client/server cùng hiểu format mới.

### 8.2. Protocol có thể định nghĩa format riêng

Một protocol có thể quy định trực tiếp cấu trúc binary frame, field tag và encoding. Trong trường hợp đó, protocol và data format được đặc tả cùng nhau, nhưng vẫn là hai khía cạnh khái niệm: cách tương tác và cách biểu diễn.

## 9. API, ABI, protocol và format tại các ranh giới

Không phải ranh giới nào cũng cần cả bốn lớp.

| Ranh giới | Hợp đồng thường cần | Ví dụ |
|---|---|---|
| Hàm trong cùng module | API và quy tắc gọi nội bộ; compiler xử lý ABI theo build | Hàm helper |
| Executable gọi shared library | API công khai và ABI tương thích | Ứng dụng dùng thư viện native |
| Host load plugin | Plugin API, ABI, lifecycle và version contract | Plugin native |
| Hai process trên cùng máy | IPC protocol và data format; có thể dùng ABI nếu chia sẻ memory layout trực tiếp | Pipe, socket, shared memory |
| Hai dịch vụ qua mạng | Service API, protocol, data format và transport/security | RPC hoặc HTTP service |
| Lưu trữ lâu dài | Data format/schema và durability contract | File database, file cấu hình |
| Kernel và user process | System-call API và syscall ABI | Process gọi kernel service |

### 9.1. Shared memory không tự tạo protocol an toàn

Hai process có thể cùng ánh xạ một vùng nhớ, nhưng vẫn phải thống nhất:

- Layout của cấu trúc dữ liệu.
- Kích thước và alignment.
- Offset thay vì pointer process-local.
- Đồng bộ và memory ordering.
- Ownership và lifetime.
- Versioning khi cấu trúc thay đổi.

Pointer ảo của process A không thể mặc định được process B diễn giải cùng địa chỉ. Shared-memory protocol thường dùng offset hoặc handle tương đối và primitive đồng bộ liên process.

### 9.2. Không gửi raw struct qua mạng như một format ổn định

Raw struct trong bộ nhớ có thể chứa padding, pointer, enum representation hoặc alignment phụ thuộc ABI. Gửi nguyên vùng nhớ đó qua mạng hoặc lưu file thường tạo format gắn với compiler/architecture.

Nếu cần format bền vững hoặc cross-platform, nên định nghĩa serialization rõ ràng thay vì coi memory layout nội bộ là wire format.

## 10. Compatibility: bốn loại tương thích cần phân biệt

Từ “backward compatible” hoặc “compatible” cần nói rõ tương thích ở lớp nào.

| Loại | Điều kiện cần giữ | Ví dụ thay đổi có thể phá |
|---|---|---|
| **Source compatibility** | Mã nguồn cũ vẫn biên dịch và dùng API như trước | Đổi tên hàm, xóa type, đổi chữ ký |
| **Binary compatibility** | Binary đã biên dịch có thể tiếp tục link/load/call đúng | Đổi symbol, calling convention, layout |
| **Protocol/wire compatibility** | Peer phiên bản khác vẫn trao đổi được message | Đổi framing, state machine hoặc semantics field |
| **Data/schema compatibility** | Dữ liệu cũ/mới vẫn parse và diễn giải theo quy tắc thống nhất | Đổi field type, tái sử dụng tag, thay meaning |

Một thay đổi có thể giữ source compatibility nhưng phá binary compatibility. Một thay đổi protocol có thể giữ format JSON nhưng đổi state machine khiến client cũ không còn giao tiếp được. Một file có thể parse thành công nhưng ý nghĩa field đã đổi, dẫn tới lỗi ngữ nghĩa.

### 10.1. Backward và forward compatibility

- **Backward compatibility:** phiên bản mới có thể đọc/hiểu dữ liệu hoặc tương tác do phiên bản cũ tạo ra.
- **Forward compatibility:** phiên bản cũ có thể xử lý dữ liệu hoặc tương tác từ phiên bản mới theo một chính sách đã định, thường bằng cách bỏ qua phần chưa biết hoặc giữ nguyên trường mở rộng.

Hai thuật ngữ cần gắn với chiều tương thích cụ thể: binary, protocol hay schema. Không có một định nghĩa chung bảo đảm cả bốn lớp.

### 10.2. Additive change không phải lúc nào cũng an toàn

Thêm field tùy chọn có thể an toàn với một format có quy tắc unknown-field rõ ràng. Nhưng thêm field vào struct ABI công khai có thể đổi kích thước/layout và phá binary compatibility.

Tương tự, thêm một message type vào protocol có thể an toàn nếu peer cũ biết trả lỗi/ignore; nhưng có thể phá nếu protocol yêu cầu mọi peer hiểu mọi message.

## 11. Versioning và nâng cấp an toàn

Versioning cần xác định lớp nào được version và cách hai bên thương lượng hoặc phát hiện phiên bản.

### 11.1. ABI versioning

Các kỹ thuật có thể gồm:

- Giữ symbol cũ và thêm symbol mới.
- Symbol versioning theo nền tảng.
- Export một ABI entry point ổn định.
- Opaque handle và function table có size/version.
- Plugin manifest khai báo ABI version.
- Tách major ABI khi thay đổi không tương thích.

Không nên giả định tăng version package là đủ để bảo vệ ABI. Loader và binary consumer cần một cách nhận diện ABI thực tế.

### 11.2. Protocol version negotiation

Hai peer có thể thương lượng version hoặc capability khi kết nối. Cần xác định:

- Version nào được hỗ trợ?
- Nếu không có giao nhau thì phản hồi gì?
- Có thể bật capability riêng lẻ không?
- Thay đổi nào được phép trong cùng version?
- Thời gian hỗ trợ phiên bản cũ là bao lâu?

### 11.3. Schema evolution

Với format có schema, quy tắc phổ biến là:

- Thêm field mới theo cách reader cũ có thể bỏ qua.
- Đặt default rõ cho reader mới khi đọc dữ liệu cũ.
- Không tái sử dụng field ID/tag đã bị xóa trong format dùng tag số.
- Không đổi kiểu field theo cách làm byte representation không tương thích.
- Xác định cách xử lý enum value chưa biết.
- Phân biệt field absent với explicit null nếu format hỗ trợ.

Các quy tắc này phụ thuộc format và schema registry; không thể áp dụng giống nhau cho mọi JSON, binary format hoặc file format.

### 11.4. Rolling deployment

Trong hệ thống có nhiều instance, client và server có thể được nâng cấp ở thời điểm khác nhau. Một trình tự thường dùng:

1. Triển khai server có thể hiểu cả format/protocol cũ và mới.
2. Nâng cấp client để dùng capability mới.
3. Quan sát tỷ lệ phiên bản và lỗi tương thích.
4. Ngừng phát sinh định dạng cũ.
5. Chỉ bỏ hỗ trợ cũ sau khi không còn consumer cần nó.

Đây là mô hình expand-and-contract. Với ABI plugin, cần quy tắc tương tự cho host/plugin và thời điểm bỏ ABI cũ.

## 12. Error semantics là một phần của hợp đồng

Hai bên có thể thống nhất cách gọi và parse dữ liệu nhưng vẫn không tương thích nếu diễn giải lỗi khác nhau.

### 12.1. API error contract

API nên mô tả:

- Error type/code.
- Điều kiện phát sinh.
- Lỗi có thể retry không.
- Side effect có thể đã xảy ra chưa.
- Tài nguyên nào cần đóng.
- Caller có thể gọi lại an toàn không.

### 12.2. Protocol error contract

Protocol cần xác định:

- Message lỗi có cấu trúc ra sao.
- Lỗi có làm đóng phiên không.
- Request ID nào được phản chiếu trong response.
- Có acknowledgement hay không.
- Retry có thể tạo duplicate không.
- Error code nào là transient/permanent.

### 12.3. Data format parse errors

Format cần quy định cách xử lý:

- Field bắt buộc bị thiếu.
- Field có kiểu sai.
- Field không được nhận diện.
- Encoding không hợp lệ.
- Số vượt giới hạn.
- Payload bị cắt cụt hoặc dư byte.

Không nên coi “parse thành công” là dữ liệu hợp lệ về nghiệp vụ. Validation schema và business validation là các lớp riêng.

## 13. Ownership, lifetime và memory boundary

ABI/FFI boundary thường dễ lỗi khi hai bên không thống nhất ai sở hữu tài nguyên.

### 13.1. Các mô hình ownership

- **Caller-owned:** caller cấp phát và chịu trách nhiệm giải phóng.
- **Callee-owned:** thư viện giữ và quản lý tài nguyên nội bộ.
- **Transfer ownership:** một bên chuyển quyền sở hữu cho bên kia.
- **Borrowed/view:** bên nhận chỉ được dùng trong một khoảng thời gian, không được giải phóng.
- **Shared ownership:** nhiều bên cùng giữ tham chiếu theo một cơ chế quản lý vòng đời.

Hợp đồng phải nói rõ mô hình nào áp dụng cho từng tham số và kết quả.

### 13.2. Allocator boundary

Nếu module A cấp phát bộ nhớ nhưng module B giải phóng bằng allocator khác, có thể xảy ra heap corruption hoặc lỗi runtime. Một cách thiết kế là cung cấp hàm create/destroy trong cùng thư viện hoặc quy định allocator dùng chung.

### 13.3. Handle thay vì pointer nội bộ

Handle opaque giúp thư viện kiểm soát layout và lifetime. Với shared memory hoặc IPC, dùng offset/ID có thể an toàn hơn pointer process-local. Với protocol mạng, nên gửi ID hoặc dữ liệu serialize thay vì pointer.

### 13.4. Callback lifetime

Nếu thư viện giữ callback sau khi hàm đăng ký trả về, cần xác định:

- Callback object/context phải sống tới khi nào?
- Ai unregister?
- Callback có thể chạy đồng thời với unregister không?
- Callback có được gọi trong lúc shutdown không?
- Callback chạy trên thread nào?

Đây là một phần API contract và có thể ảnh hưởng ABI/FFI.

## 14. Security tại ranh giới tương tác

Một interface tương thích không có nghĩa an toàn. Ranh giới giữa module, process hoặc service là nơi cần xác thực dữ liệu và kiểm soát quyền.

### 14.1. Validate mọi dữ liệu từ boundary

Không tin cậy:

- Length và offset từ message.
- Enum hoặc tag chưa biết.
- Pointer/handle do caller cung cấp.
- File path và resource identifier.
- Schema version.
- Integer có thể overflow khi tính kích thước buffer.

### 14.2. ABI boundary

Kiểm tra pointer hợp lệ theo khả năng của process, alignment, size, ownership và lifetime. Một pointer sai có thể gây memory corruption thay vì trả lỗi gọn.

### 14.3. Protocol/data format boundary

Giới hạn payload size, nesting depth, số field, compression ratio và thời gian parse. Chống message replay, authentication bypass, deserialization gadget hoặc resource exhaustion theo threat model.

### 14.4. Không dùng compatibility làm lý do giữ hành vi nguy hiểm

Nếu một phiên bản cũ có lỗ hổng, cần chính sách deprecate, giới hạn hoặc chặn version. Tương thích phải cân bằng với bảo mật và khả năng vận hành.

## 15. Kiểm thử từng lớp tương thích

Không có một bài test duy nhất chứng minh API, ABI, protocol và data format đều tương thích.

| Lớp | Kiểm thử phù hợp | Điều cần xác nhận |
|---|---|---|
| API | Compile-time tests, API contract tests, behavior tests | Source cũ có tiếp tục biên dịch và hành vi còn đúng? |
| ABI | ABI diff, link/load test, old binary with new library, cross-toolchain tests | Symbol, layout, calling convention và ownership có tương thích? |
| Protocol | Contract tests, interoperability tests, mixed-version integration tests | Peer cũ/mới có trao đổi đúng state và message? |
| Data format | Golden files/vectors, schema compatibility checks, round-trip tests | Byte representation và semantics có được giữ? |

### 15.1. ABI test với binary cũ

Một kiểm thử quan trọng là giữ executable hoặc plugin đã biên dịch từ phiên bản trước, rồi chạy nó với shared library mới. Chỉ biên dịch lại toàn bộ ứng dụng bằng header mới có thể che giấu ABI break.

### 15.2. Protocol test theo ma trận phiên bản

Kiểm tra client cũ với server mới và client mới với server cũ trong các tổ hợp được hỗ trợ. Test cần kiểm tra cả message hợp lệ, message lỗi, timeout, retry và unknown field/capability.

### 15.3. Golden data và round-trip

Giữ một tập byte mẫu đã được xác nhận. Phiên bản mới cần đọc được dữ liệu cũ; nếu yêu cầu format ổn định, dữ liệu được serialize lại cũng cần đáp ứng quy tắc tương thích đã định nghĩa.

Round-trip thành công không tự chứng minh tương thích: writer và reader cùng mắc một lỗi có thể vẫn đọc được dữ liệu do chính nó tạo. Golden vectors từ phiên bản/implementation độc lập giúp phát hiện vấn đề đó.

## 16. Ví dụ tổng hợp: host và plugin

Một ứng dụng host cho phép nạp plugin do bên thứ ba xây dựng. Host và plugin chạy trong cùng process.

### 16.1. Các hợp đồng cần thống nhất

- **API:** plugin phải cung cấp thao tác khởi tạo, xử lý và shutdown nào?
- **ABI:** entry point có calling convention gì, function table có layout ra sao, symbol nào được export?
- **Data format:** cấu hình hoặc message nội bộ được biểu diễn theo schema nào?
- **Protocol:** nếu plugin giao tiếp với helper process, hai bên dùng message framing, handshake và error contract nào?

### 16.2. Ví dụ function table có version

~~~text
PluginDescriptor:
    abi_version
    descriptor_size
    initialize
    process
    shutdown
~~~

Host có thể kiểm tra `abi_version` và `descriptor_size` trước khi gọi function pointer. Thiết kế thực tế cần quy định calling convention, alignment, symbol entry point, ownership, callback lifetime và cách xử lý field chưa biết.

### 16.3. Khi plugin được tách thành process

Nếu plugin chuyển sang process riêng:

- Host không còn gọi trực tiếp function pointer qua ABI trong cùng address space.
- Hai bên cần IPC protocol.
- Dữ liệu cần serialize theo format đã định nghĩa.
- Pointer và object nội bộ phải được thay bằng ID, handle được chuyển giao hợp lệ hoặc dữ liệu serialize.
- Failure isolation và restart trở thành một phần lifecycle contract.

Chức năng nghiệp vụ có thể giữ nguyên, nhưng ranh giới tương tác đã thay đổi từ ABI sang protocol/data format.

## 17. Chọn boundary phù hợp

| Nhu cầu | Boundary thường phù hợp | Lý do |
|---|---|---|
| Gọi hàm nhanh trong cùng process | API + ABI | Tránh chi phí serialize/IPC khi hai bên cùng address space |
| Plugin native cần hiệu năng cao | ABI ổn định, entry point hẹp, opaque handles | Gọi trực tiếp nhưng cần quản lý tương thích nhị phân |
| Thành phần khác toolchain hoặc ngôn ngữ | FFI qua ABI đã xác định hoặc IPC | Chọn theo yêu cầu hiệu năng, cô lập và deployment |
| Hai process trên cùng máy cần cô lập lỗi | IPC protocol + data format | Không chia sẻ pointer hoặc runtime memory |
| Hai dịch vụ triển khai độc lập | Service API + protocol + data format | Cho phép nâng cấp và triển khai riêng |
| Dữ liệu cần lưu lâu dài | Data format/schema có version | Dữ liệu phải đọc được sau khi chương trình thay đổi |
| Boundary không tin cậy | Protocol có xác thực/giới hạn và format được validate | Có thể kiểm tra input và cô lập lỗi |

Không có lựa chọn nào tốt nhất trong mọi trường hợp. ABI có thể giảm overhead nhưng tăng coupling tới platform/toolchain. Protocol tăng khả năng cô lập và triển khai độc lập nhưng thêm serialization, network/IPC latency và failure modes.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “API và ABI là một.” | API là hợp đồng sử dụng; ABI là quy tắc tương tác ở mức nhị phân. |
| “Cùng header nghĩa là ABI tương thích.” | Header giống nhau không bảo đảm calling convention, layout, symbol và runtime tương thích. |
| “Biên dịch thành công chứng minh binary cũ chạy được.” | Rebuild dùng header mới có thể che giấu ABI break; cần test binary cũ. |
| “ABI chỉ là cách truyền tham số.” | ABI còn gồm layout, symbol, linking, unwind, ownership và các quy tắc khác. |
| “Mọi C ABI đều giống nhau trên mọi nền tảng.” | ABI phụ thuộc kiến trúc, OS, toolchain và target. |
| “Protocol chính là data format.” | Protocol quy định tương tác; format quy định biểu diễn payload. |
| “TCP quy định cấu trúc message ứng dụng.” | TCP cung cấp byte stream; ứng dụng/protocol phải định nghĩa framing và semantics. |
| “JSON tự định nghĩa API.” | JSON là format; API/schema cần quy định field và semantics. |
| “Có cùng data format thì hai dịch vụ tự giao tiếp được.” | Vẫn cần protocol, endpoint, authentication, state và error contract. |
| “Raw struct là wire format tốt.” | Padding, pointer, alignment và ABI phụ thuộc platform làm raw memory layout dễ vỡ. |
| “Thêm field luôn backward compatible.” | Tùy format/schema; thêm field vào struct ABI công khai có thể phá binary compatibility. |
| “Opaque handle giải quyết mọi vấn đề ABI.” | Nó giảm phụ thuộc layout nhưng vẫn cần calling convention, symbol, ownership và versioning. |
| “Tăng major version là đủ.” | Cần cơ chế nhận diện, negotiation, symbol/version policy và thời gian hỗ trợ. |

## 19. Ghi nhớ và áp dụng

Khi thiết kế một ranh giới tương tác, hãy trả lời:

1. **Caller nhìn thấy gì?** API công bố thao tác, kiểu, semantics và error contract nào?
2. **Binary gọi nhau thế nào?** ABI xác định calling convention, layout, symbol, ownership và runtime requirement ra sao?
3. **Các endpoint trao đổi thế nào?** Protocol quy định framing, handshake, state, timeout, retry và error response nào?
4. **Dữ liệu được biểu diễn ra sao?** Format/schema quy định encoding, field, type, version và unknown-field behavior thế nào?
5. **Tương thích ở lớp nào?** Source, binary, protocol/wire hay data/schema compatibility?
6. **Ai sở hữu bộ nhớ và tài nguyên?** Buffer, pointer, handle, callback và lifetime được quy định rõ chưa?
7. **Nâng cấp theo thứ tự nào?** Có mixed-version deployment, negotiation, deprecation và rollback path không?
8. **Kiểm thử bằng chứng gì?** Compile tests, old-binary tests, mixed-version contract tests và golden data đã có chưa?

**API** cho biết thành phần được sử dụng ra sao. **ABI** cho biết binary tương tác ra sao. **Protocol** cho biết các bên trao đổi thông điệp và điều khiển phiên giao tiếp thế nào. **Data format** cho biết dữ liệu được biểu diễn và diễn giải ra sao. Một hệ thống có thể dùng cả bốn lớp, nhưng mỗi lớp cần một hợp đồng và chiến lược tương thích riêng.

Trong **RUNTIME_FUNDAMENTALS**, khả năng tương tác của runtime không chỉ phụ thuộc vào việc hai thành phần có cùng chức năng. Chúng còn phải thống nhất cách gọi, cách bố trí dữ liệu, cách truyền thông điệp và cách hiểu byte. Phân định rõ API, ABI, protocol và format giúp chọn boundary phù hợp, tránh lỗi tương thích khi nâng cấp và kết nối các thành phần được xây dựng độc lập — không phụ thuộc vào một ngôn ngữ lập trình cụ thể.
