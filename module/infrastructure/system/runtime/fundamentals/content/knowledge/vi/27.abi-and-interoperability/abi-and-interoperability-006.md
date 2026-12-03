# Tương tác với mã bên ngoài qua giao diện hàm ngoại

Một chương trình đôi khi cần gọi chức năng được cung cấp bởi thư viện, module native, hệ điều hành hoặc thành phần được viết bằng công nghệ khác. Runtime phải chuyển lời gọi qua một ranh giới mà hai phía cùng hiểu: tên hàm được tìm thấy thế nào, tham số được đặt ở đâu, dữ liệu có layout ra sao, ai sở hữu bộ nhớ và lỗi được trả về bằng cách nào.

Cơ chế này thường được gọi là **Foreign Function Interface (FFI)** — giao diện hàm ngoại. FFI cho phép một phần mềm gọi hàm hoặc trao đổi dữ liệu với mã được biên dịch theo một môi trường khác. Để lời gọi hoạt động, hai phía cần tuân thủ một **Application Binary Interface (ABI)** tương thích. ABI quy định các chi tiết ở mức nhị phân như calling convention, symbol, layout dữ liệu, alignment, cách truyền kết quả và quy tắc liên kết.

FFI không chỉ là “gọi một hàm ở ngôn ngữ khác”. Đây là một hợp đồng giữa hai thành phần có thể khác về compiler, runtime, cách quản lý bộ nhớ, mô hình lỗi và vòng đời. Một lời gọi sai kiểu hoặc sai ownership có thể làm hỏng bộ nhớ, treo tiến trình hoặc tạo lỗi chỉ xuất hiện trên một kiến trúc cụ thể.

Bài học thuộc chương **ABI và tương tác** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Trọng tâm là hiểu ranh giới FFI, hợp đồng ABI và cách thiết kế giao tiếp an toàn giữa các thành phần.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt API, ABI, FFI và cơ chế liên kết thư viện.
2. Giải thích cách symbol và calling convention cho phép hai phía tìm và gọi đúng hàm.
3. Nhận diện khác biệt về kiểu dữ liệu, kích thước, layout và alignment tại ranh giới ABI.
4. Mô tả marshalling và chuyển đổi dữ liệu giữa hai mô hình biểu diễn.
5. Thiết kế ownership, lifetime và quy tắc cấp phát/giải phóng bộ nhớ xuyên ranh giới.
6. Xử lý lỗi, exception, callback và tương tác đa luồng qua FFI.
7. Đánh giá tương thích nhị phân, versioning và khả năng di động giữa nền tảng.
8. Nhận diện rủi ro bảo mật khi truyền con trỏ, buffer và dữ liệu không tin cậy.
9. Tổ chức wrapper để cô lập khác biệt ABI khỏi logic ứng dụng.
10. Kiểm thử FFI với nhiều kiến trúc, compiler, phiên bản thư viện và đường lỗi.

## 1. API, ABI và FFI

Ba thuật ngữ này liên quan nhưng mô tả các lớp khác nhau.

- **API (Application Programming Interface):** hợp đồng ở mức lập trình mà caller nhìn thấy, gồm tên thao tác, tham số, kiểu dữ liệu và ý nghĩa hành vi.
- **ABI (Application Binary Interface):** hợp đồng ở mức nhị phân giữa các thành phần đã biên dịch, gồm symbol, calling convention, layout dữ liệu, register/stack usage, alignment và quy tắc trả kết quả.
- **FFI (Foreign Function Interface):** cơ chế cho phép một thành phần gọi hoặc trao đổi dữ liệu với mã bên ngoài môi trường lập trình hiện tại, dựa trên ABI mà hai phía hỗ trợ.

### 1.1. Ví dụ về ba lớp hợp đồng

Giả sử một thư viện cung cấp thao tác tính checksum:

| Lớp | Câu hỏi |
| --- | --- |
| API | Hàm nhận vùng byte nào, độ dài bao nhiêu và trả checksum theo ý nghĩa gì? |
| ABI | Địa chỉ hàm được export dưới symbol nào, tham số nằm trong register hay stack, kết quả trả theo quy tắc nào? |
| FFI | Runtime của caller ánh xạ lời gọi và dữ liệu sang ABI của thư viện như thế nào? |

Hai thư viện có thể cung cấp API gần giống nhau nhưng ABI khác nhau. Ngược lại, hai phía có thể dùng ABI tương thích dù ngôn ngữ hoặc compiler khác nhau.

### 1.2. Vì sao API tương tự chưa đủ?

Một hàm có thể được mô tả là nhận một số nguyên và trả một số nguyên. Nhưng nếu một phía hiểu số nguyên là 32 bit còn phía kia hiểu là 64 bit, hoặc hai phía dùng quy tắc truyền tham số khác nhau, lời gọi có thể thất bại.

Tương tự, hai phía có thể cùng gọi một trường là length nhưng khác offset trong struct do padding hoặc alignment. Tên trường giống nhau không bảo đảm layout nhị phân giống nhau.

### 1.3. Ranh giới ABI là hợp đồng cụ thể

Một ranh giới ABI tốt cần quy định rõ:
- Symbol và cách export/import.
- Calling convention.
- Kích thước và signedness của kiểu dữ liệu.
- Layout, alignment và packing của cấu trúc.
- Cách biểu diễn string, array và buffer.
- Ownership và lifetime của con trỏ/handle.
- Cách báo lỗi.
- Quy tắc callback, thread và reentrancy.
- Versioning và tương thích.

Nếu một trong các quy tắc này không rõ, hai phía có thể biên dịch thành công nhưng chạy sai.

## 2. Vòng đời một lời gọi FFI

Một lời gọi FFI thường đi qua các bước:
1. Runtime tìm symbol hoặc dùng function pointer đã được cung cấp.
2. Wrapper chuyển dữ liệu về dạng ABI mà thư viện mong đợi.
3. Caller chuẩn bị tham số theo calling convention.
4. CPU chuyển điều khiển tới mã bên ngoài.
5. Hàm bên ngoài đọc tham số và thực hiện công việc.
6. Kết quả hoặc mã lỗi được trả về.
7. Wrapper chuyển kết quả về kiểu dữ liệu của caller.
8. Ownership và tài nguyên tạm được xử lý theo hợp đồng.

```mermaid
sequenceDiagram
    participant A as Ứng dụng / Runtime
    participant W as FFI wrapper
    participant L as Thư viện bên ngoài
    A->>W: Gọi thao tác cấp cao
    W->>W: Kiểm tra và marshal tham số
    W->>L: Gọi theo ABI
    L->>L: Thực hiện hàm
    L-->>W: Kết quả / mã lỗi
    W->>W: Chuyển đổi và kiểm tra kết quả
    W-->>A: Trả kết quả cấp cao
```

Một FFI có thể được triển khai bằng mã wrapper sinh tự động, khai báo binding, stub native, function pointer hoặc cơ chế runtime. Dù triển khai theo cách nào, hợp đồng ABI vẫn phải chính xác.

## 3. Symbol và liên kết hàm

Để gọi một hàm trong thư viện, caller cần tìm được địa chỉ mã thực thi tương ứng. Quá trình này thường dựa trên symbol.

### 3.1. Symbol là gì?

Symbol là tên hoặc định danh ở cấp object file/shared library đại diện cho hàm, biến hoặc thực thể được export. Linker hoặc dynamic loader dùng symbol để kết nối tham chiếu từ caller tới implementation.

Một symbol có thể:
- Được export công khai.
- Chỉ hiển thị nội bộ trong module.
- Bị đổi tên bởi name mangling.
- Có version hoặc namespace theo quy tắc nền tảng.
- Không tồn tại trong bản build hiện tại.

### 3.2. Static linking và dynamic linking

- **Static linking:** mã thư viện hoặc phần cần thiết được liên kết vào artifact thực thi khi build.
- **Dynamic linking:** chương trình phụ thuộc vào shared library được nạp và liên kết khi chạy hoặc trong quá trình khởi động.

Dynamic loading cho phép tìm thư viện theo đường dẫn hoặc tên, sau đó tra symbol và lấy function pointer. Nó linh hoạt nhưng thêm các lỗi có thể xảy ra: không tìm thấy thư viện, sai kiến trúc, thiếu symbol, version không tương thích hoặc phụ thuộc bị thiếu.

### 3.3. Name mangling

Một số môi trường biên dịch biến đổi tên hàm thành symbol nhị phân chứa thông tin về overload, namespace, kiểu tham số hoặc quy tắc compiler. Cơ chế này gọi là **name mangling**.

Nếu hai compiler dùng quy tắc mangling khác nhau, caller có thể không tìm thấy symbol dù tên hàm ở mã nguồn trông giống nhau. Một ABI ổn định thường cung cấp symbol export với tên được kiểm soát, chẳng hạn một tập hàm C-style hoặc một bảng function pointer có version.

### 3.4. Symbol visibility

Chỉ export các symbol cần thiết giúp:
- Giảm bề mặt ABI công khai.
- Tránh va chạm tên.
- Giữ implementation nội bộ có thể thay đổi.
- Hạn chế phụ thuộc ngoài ý muốn vào symbol private.

Một khi symbol được xem là public ABI, đổi tên hoặc đổi signature có thể phá caller đã biên dịch trước đó.

### 3.5. Dynamic loading và function pointer

Một chương trình có thể nạp thư viện rồi lấy địa chỉ hàm theo symbol. Function pointer chỉ hợp lệ khi:
- Thư viện vẫn còn được nạp.
- Symbol đúng phiên bản.
- Kiểu function pointer khớp ABI.
- Calling convention khớp.
- Không gọi sau khi module đã unload.

Nếu function pointer còn được giữ trong callback hoặc task sau khi thư viện unload, lời gọi có thể nhảy tới vùng mã không còn hợp lệ.

## 4. Calling convention

**Calling convention** quy định cách caller và callee phối hợp ở mức máy:
- Tham số được truyền qua register hay stack.
- Register nào được dùng cho tham số và kết quả.
- Register nào caller/callee phải bảo toàn.
- Stack được căn chỉnh thế nào.
- Ai chịu trách nhiệm dọn phần stack dành cho tham số.
- Cách truyền struct, vector hoặc giá trị lớn.
- Cách trả kết quả.

### 4.1. Vì sao calling convention quan trọng?

Hai phía có thể cùng biết hàm cần ba tham số nhưng không thống nhất vị trí của chúng. Caller đặt tham số theo một quy tắc; callee đọc theo quy tắc khác. Kết quả có thể là giá trị sai, stack corruption hoặc crash.

### 4.2. Register và stack

Kiến trúc CPU và ABI nền tảng quyết định tham số nào được truyền trong register, tham số nào nằm trên stack và cách xử lý khi hết register. Một số kiểu dữ liệu có quy tắc riêng, ví dụ floating-point, vector hoặc struct.

Không nên tự suy luận calling convention chỉ từ kiến trúc CPU. Cùng một CPU có thể có nhiều ABI hoặc calling convention khác nhau.

### 4.3. Stack alignment và register preservation

Callee có thể giả định stack được căn chỉnh theo một boundary cụ thể. Nếu caller không tuân thủ, lệnh máy hoặc mã compiler-generated có thể truy cập sai địa chỉ.

ABI cũng quy định register nào phải giữ nguyên sau lời gọi. Nếu một phía không bảo toàn đúng register, trạng thái của caller có thể bị phá hỏng.

### 4.4. Variadic function

Hàm nhận số lượng tham số thay đổi (variadic) thường cần quy tắc đặc biệt để caller và callee thống nhất cách truyền và diễn giải tham số. Kiểu dữ liệu có thể trải qua default promotion hoặc quy tắc riêng của ABI.

Variadic interface khó kiểm tra kiểu ở compile time và dễ sai khi gọi từ FFI. Khi thiết kế ABI ổn định, thường nên ưu tiên hàm có số lượng tham số và kiểu rõ ràng, hoặc truyền một struct có version/size.

### 4.5. Struct return và aggregate passing

Struct hoặc aggregate có thể được truyền trực tiếp qua register, qua stack hoặc thông qua con trỏ ẩn do caller cấp. Cách xử lý phụ thuộc ABI, kích thước, alignment và loại trường.

Một khai báo FFI sai quy tắc trả struct có thể làm các tham số tiếp theo bị đọc sai dù hàm đơn giản.

## 5. Kiểu dữ liệu ở ranh giới ABI

Không phải mọi kiểu dữ liệu của runtime đều có biểu diễn nhị phân ổn định hoặc tương thích với runtime khác. Nên dùng các kiểu có kích thước và semantics được xác định rõ trong ABI.

### 5.1. Kích thước và signedness

Các kiểu như int, long, size_t, pointer-sized integer có thể có kích thước khác nhau giữa nền tảng hoặc ABI. Một giá trị 64 bit ở caller không thể tự động truyền vào tham số 32 bit ở callee mà không có quy tắc chuyển đổi.

Nên xác định rõ:
- Số bit.
- Signed hay unsigned.
- Miền giá trị hợp lệ.
- Quy tắc overflow.
- Kiểu biểu diễn độ dài và chỉ số.

Ví dụ minh họa dùng các kiểu fixed-width:

```text
function process_bytes(
    data_pointer,
    byte_count_u64
) -> status_i32
```

Đây là chữ ký khái niệm: pointer tới dữ liệu, độ dài unsigned 64 bit và status code signed 32 bit. Tên kiểu thực tế phải được ánh xạ tới kiểu ABI được nền tảng hỗ trợ.

### 5.2. Boolean

Boolean có thể được biểu diễn bằng một byte, một word hoặc một kiểu integer với quy ước giá trị true/false. Một số ABI yêu cầu giá trị false bằng 0 và true theo một giá trị cụ thể; không nên giả định mọi runtime dùng cùng layout.

Ở ranh giới FFI, có thể dùng integer có kích thước cố định hoặc kiểu ABI boolean được định nghĩa rõ.

### 5.3. Enum

Enum ở một môi trường có thể dùng kích thước nền tảng hoặc phụ thuộc compiler option. Nếu enum đi qua ABI, cần xác định underlying representation và giá trị hợp lệ. Không nên thêm giá trị enum mới mà không xem xét caller cũ có xử lý được giá trị chưa biết không.

### 5.4. Floating-point

ABI quy định cách truyền và trả floating-point, nhưng hai phía vẫn cần thống nhất:
- Format biểu diễn.
- Precision.
- NaN và infinity.
- Rounding behavior ở các phép biến đổi.
- Alignment và register class.

Nếu dữ liệu cần tính chính xác tài chính hoặc định dạng chuẩn hóa, không nên giả định float ở hai phía có semantics giống nhau trong mọi phép toán.

### 5.5. Pointer và integer

Pointer là địa chỉ trong không gian địa chỉ của một process. Không được coi pointer là integer có thể lưu lâu dài, gửi qua mạng hoặc dùng giữa hai process độc lập. Kích thước pointer có thể khác giữa kiến trúc 32-bit và 64-bit; pointer cũng có alignment và lifetime riêng.

Opaque handle thường an toàn hơn việc để caller phụ thuộc vào layout nội bộ của object.

## 6. Layout cấu trúc, alignment và padding

Khi truyền struct qua FFI, hai phía phải thống nhất:
- Thứ tự trường.
- Kích thước từng trường.
- Alignment của từng trường.
- Padding giữa các trường.
- Packing rule.
- Alignment và tổng kích thước struct.
- Quy tắc mở rộng struct trong tương lai.

### 6.1. Padding

Compiler có thể chèn byte padding để căn chỉnh trường theo yêu cầu ABI. Vì vậy, tổng kích thước struct không nhất thiết bằng tổng kích thước các trường.

```text
struct Example:
    field_a: uint8
    field_b: uint32
```

Nếu field_b cần alignment 4 byte, compiler có thể chèn padding sau field_a. Caller và callee phải dùng layout tương thích; không thể tự tính offset chỉ bằng cách cộng kích thước trường.

### 6.2. Packing

Một số compiler hoặc khai báo cho phép thay đổi packing/alignment. Packing khác nhau giữa hai phía có thể làm offset trường không khớp. Packed struct cũng có thể gây truy cập unaligned và ảnh hưởng hiệu năng hoặc yêu cầu phần cứng.

Không nên bật packing tùy tiện chỉ để làm struct nhỏ hơn. Cần thống nhất rõ packing rule trong ABI.

### 6.3. Versioned struct

Một cách mở rộng ABI là thêm trường size/version:
- Caller truyền kích thước struct mà nó biết.
- Callee chỉ đọc các trường nằm trong phần được caller cung cấp.
- Trường mới có giá trị mặc định khi caller cũ không cung cấp.
- Reserved field có quy tắc sử dụng rõ.

```text
struct Options:
    struct_size: uint32
    version: uint32
    flags: uint64
    reserved: uint64
```

Cơ chế này chỉ an toàn khi cả hai phía thống nhất offset, alignment và cách xử lý size/version. Không được đọc vượt vùng nhớ caller đã cấp.

### 6.4. Opaque struct

Nếu caller không cần biết trường bên trong, hãy công khai một handle opaque thay vì struct đầy đủ. Caller chỉ giữ và truyền lại handle qua các hàm API.

Cách này cho phép thư viện thay đổi layout nội bộ mà không phá ABI, miễn là cách tạo, dùng và hủy handle vẫn tương thích.

## 7. String, array và buffer

String và array thường gây lỗi vì hai runtime có thể biểu diễn chúng khác nhau.

### 7.1. String có NUL terminator

Một số ABI dùng chuỗi byte kết thúc bằng byte NUL. Caller cần bảo đảm:
- Buffer có terminator.
- Encoding được thống nhất.
- Không truyền con trỏ tới chuỗi tạm đã hết lifetime.
- Callee không đọc vượt terminator.
- Embedded NUL được xử lý theo hợp đồng.

Chuỗi NUL-terminated không mang độ dài tường minh; nếu dữ liệu không tin cậy hoặc có thể chứa NUL, cặp pointer + length thường rõ ràng hơn.

### 7.2. Pointer và length

Một buffer thường được biểu diễn bằng pointer cùng độ dài. Hợp đồng cần xác định:
- Độ dài tính theo byte, code unit hay phần tử?
- Pointer có thể null khi length bằng 0 không?
- Buffer có được sửa không?
- Callee có giữ pointer sau khi trả về không?
- Có yêu cầu alignment không?
- Ai chịu trách nhiệm cấp phát và giải phóng?

```text
function transform(
    input_pointer,
    input_length,
    output_pointer,
    output_capacity,
    output_length_pointer
) -> status
```

Đây là mẫu giao diện khái niệm. Output buffer do caller cấp giúp quy tắc ownership rõ hơn, nhưng cần quy định hành vi khi capacity không đủ.

### 7.3. Array và slice

Một slice thường là pointer + length, đôi khi có thêm capacity hoặc stride. Không nên truyền trực tiếp một array object cấp cao nếu layout của nó không được ABI bảo đảm.

Với array nhiều chiều hoặc dữ liệu không liên tục, cần quy định:
- Row-major hay column-major.
- Stride theo byte hay phần tử.
- Alignment.
- Kích thước mỗi chiều.
- Có cho phép vùng nhớ không liên tục không.

### 7.4. Encoding

Hai phía cần thống nhất encoding và cách xử lý lỗi:
- UTF-8.
- UTF-16.
- UTF-32.
- Encoding byte riêng của protocol.
- Chuỗi chỉ chứa ASCII hoặc tập ký tự giới hạn.

Không nên giả định char luôn là Unicode character hoặc một code point. Độ dài chuỗi theo byte khác với số code point hoặc grapheme.

### 7.5. Endianness và serialized data

Trong cùng một process trên cùng kiến trúc, ABI thường quy định cách biểu diễn scalar theo nền tảng. Nhưng nếu buffer được lưu, gửi qua mạng hoặc trao đổi giữa kiến trúc khác nhau, cần định dạng serialization có endianness và version rõ ràng.

ABI của lời gọi hàm không thay thế protocol serialization.

## 8. Marshalling và chuyển đổi dữ liệu

**Marshalling** là quá trình chuyển dữ liệu từ mô hình biểu diễn của caller sang dạng callee mong đợi; **unmarshalling** là chuyển kết quả ngược lại.

### 8.1. Khi nào cần marshalling?

- String cấp cao cần chuyển thành byte buffer và length.
- Object cần chuyển thành opaque handle.
- Array cần chuyển thành pointer + count.
- Boolean/enum cần chuẩn hóa representation.
- Struct cần layout ABI.
- Dữ liệu cần chuyển encoding.
- Callback cần chuyển thành function pointer và context pointer.

### 8.2. Copy hay borrow?

Wrapper có thể:
- Copy dữ liệu sang buffer ABI riêng.
- Borrow buffer hiện có trong thời gian lời gọi.
- Pin hoặc giữ buffer để tránh di chuyển/thu hồi.
- Chuyển ownership cho thư viện.
- Trả về handle tới dữ liệu do thư viện sở hữu.

Mỗi cách có chi phí và hợp đồng lifetime khác nhau. Copy đơn giản nhưng tốn thời gian/bộ nhớ; borrow nhanh hơn nhưng cần bảo đảm buffer ổn định; ownership transfer yêu cầu quy tắc giải phóng rõ.

### 8.3. Chi phí của FFI boundary

Một lời gọi FFI có thể tốn:
- Chuyển kiểu và kiểm tra dữ liệu.
- Copy/marshal payload.
- Pin hoặc giữ object.
- Chuyển đổi string encoding.
- Tạo wrapper/handle.
- Lock hoặc đồng bộ giữa hai runtime.
- Chuyển thread hoặc scheduler context.

Với hàm nhỏ gọi rất thường xuyên, overhead ranh giới có thể lớn hơn công việc bên trong. Có thể giảm bằng cách gom nhiều phần tử vào một lần gọi, nhưng cần cân nhắc latency và error granularity.

### 8.4. Batch qua FFI

Thay vì gọi hàm ngoại cho từng phần tử, wrapper có thể gửi một mảng hoặc batch:
- Giảm số lần crossing boundary.
- Giảm overhead chuyển kiểu lặp lại.
- Tăng cơ hội xử lý vectorized ở phía callee.

Đổi lại, batch cần quy định partial failure, thứ tự, kích thước tối đa và cách xác định phần tử nào thất bại.

## 9. Ownership và lifetime xuyên ranh giới

Quy tắc ownership là một trong những phần quan trọng nhất của FFI. Hai runtime có thể dùng allocator, garbage collector hoặc cơ chế quản lý tài nguyên khác nhau. Một phía không nên giải phóng tài nguyên do phía kia cấp phát nếu ABI không quy định allocator tương thích.

### 9.1. Các mô hình ownership phổ biến

- **Caller-owned:** caller cấp phát và giữ quyền sở hữu; callee chỉ mượn trong thời gian gọi.
- **Callee-owned:** callee tạo dữ liệu; caller dùng theo API và phải gọi hàm release tương ứng.
- **Ownership transfer:** caller chuyển quyền sở hữu cho callee hoặc ngược lại.
- **Shared/borrowed:** nhiều bên có quyền truy cập trong lifetime được kiểm soát, có thể cần reference count hoặc handle.
- **Opaque handle:** caller không quản lý layout mà chỉ giữ token/handle và dùng API để thao tác.

### 9.2. Allocator boundary

Không nên cấp phát ở một runtime rồi giải phóng bằng allocator của runtime khác nếu không có hợp đồng tương thích. Hai allocator có thể khác metadata, heap, alignment hoặc cách quản lý block.

Một mẫu an toàn là thư viện cung cấp hàm tạo và hàm hủy tương ứng:

```text
handle = library_create(options)

if handle is valid:
    library_use(handle)
    library_destroy(handle)
```

Nếu thư viện trả buffer do nó cấp phát, nên cung cấp hàm release tương ứng hoặc để caller cấp output buffer.

### 9.3. Lifetime của pointer

Pointer chỉ hợp lệ trong khoảng thời gian mà vùng nhớ còn được cấp phát và không bị di chuyển/thu hồi. Cần quy định:
- Chỉ dùng trong lúc hàm đang chạy.
- Được giữ tới khi callback hoàn tất.
- Được giữ tới khi release handle.
- Không được giữ sau khi close/destroy.
- Có thể bị thay đổi bởi callee hay không.

Không được trả pointer tới biến stack hoặc buffer tạm rồi để caller dùng sau khi hàm trả về.

### 9.4. Garbage-collected runtime

Nếu caller dùng garbage collector, việc đưa raw pointer tới thư viện native có thể làm object bị di chuyển hoặc thu hồi nếu runtime không biết object đang được mượn. Cần cơ chế pin, native allocation, handle ổn định hoặc vùng nhớ được giữ reference theo hợp đồng.

Ngược lại, thư viện native không nên giữ pointer tới object do GC quản lý sau khi pin/borrow scope kết thúc.

### 9.5. Reference counting và handle

Reference counting có thể giúp chia sẻ lifetime, nhưng cần tránh:
- Double release.
- Reference leak.
- Cycle không được thu hồi.
- Release trong lúc callback còn chạy.
- Gọi hàm trên handle đã destroy.

Opaque handle với API retain/release rõ ràng thường dễ kiểm soát hơn việc chia sẻ object nội bộ giữa hai runtime.

## 10. Error handling qua FFI

Lỗi cần được biểu diễn bằng quy tắc mà cả hai phía hiểu. Không nên giả định exception hoặc cơ chế unwind của runtime này có thể đi xuyên qua runtime khác.

### 10.1. Status code

Một ABI có thể trả status code và ghi kết quả qua output parameter. Caller kiểm tra status trước khi dùng output.

```text
status = library_operation(input, output)

if status == STATUS_OK:
    consume(output)
else:
    translate_status_to_runtime_error(status)
```

Cần quy định rõ:
- Giá trị success.
- Nhóm lỗi.
- Lỗi có retry được không.
- Output có hợp lệ khi thất bại không.
- Lỗi chi tiết được lấy ở đâu.
- Có error object hoặc message buffer không.

### 10.2. Error code và thread-local error state

Một số API trả mã lỗi trực tiếp; một số API lưu mã lỗi trong trạng thái thread-local hoặc context. Nếu caller gọi thêm hàm khác trước khi đọc error state, thông tin lỗi có thể bị thay đổi.

Wrapper nên đọc và chuyển lỗi ngay theo hợp đồng API, không trì hoãn qua nhiều thao tác không liên quan.

### 10.3. Exception không nên vượt ABI boundary tùy tiện

Exception, stack unwinding và destructor semantics có thể phụ thuộc runtime/compiler. Cho exception đi qua một ABI không quy định có thể làm hỏng stack hoặc cleanup không nhất quán.

Một ranh giới ổn định thường bắt lỗi ở phía phát sinh rồi chuyển thành status code, error handle hoặc callback error theo hợp đồng.

### 10.4. Lỗi khi callback

Nếu callback do caller cung cấp được gọi từ thư viện, cần quy định callback có thể báo lỗi bằng cách nào. Không nên để exception từ callback tự động unwind qua mã thư viện nếu ABI không hỗ trợ. Wrapper có thể bắt lỗi ở callback boundary, lưu trạng thái và trả mã lỗi theo giao thức.

### 10.5. Partial success

Một hàm batch có thể xử lý được một phần rồi thất bại. ABI cần quy định:
- Có trả số phần tử đã xử lý không?
- Có kết quả riêng cho từng phần tử không?
- Phần đã xử lý có rollback không?
- Có thể retry phần còn lại không?
- Thứ tự side effect được bảo đảm ra sao?

Không được giả định status failure nghĩa là không có side effect nào xảy ra.

## 11. Callback, thread và reentrancy

FFI không chỉ có lời gọi từ caller sang thư viện. Thư viện có thể gọi ngược callback do ứng dụng đăng ký.

### 11.1. Callback function pointer

Một callback thường gồm:
- Function pointer.
- Context/user-data pointer.
- Quy tắc gọi và calling convention.
- Quy tắc lifetime của callback.
- Quy tắc thread thực thi.
- Quy tắc hủy đăng ký.
- Cách báo lỗi và hủy callback.

Context pointer cho phép nhiều registration dùng cùng một callback code nhưng giữ trạng thái riêng.

### 11.2. Callback có thể chạy trên thread khác

Thư viện có thể gọi callback:
- Đồng bộ ngay trong lời gọi đăng ký hoặc thao tác hiện tại.
- Trên worker thread nội bộ.
- Trên event loop của thư viện.
- Trên thread được caller chỉ định.
- Sau khi thao tác bất đồng bộ hoàn tất.

Caller cần biết callback chạy ở đâu. Nếu runtime yêu cầu thread affinity, callback có thể cần được chuyển tiếp về thread/event loop phù hợp trước khi truy cập object của runtime đó.

### 11.3. Reentrancy

Callback có thể gọi ngược vào thư viện trong lúc thư viện vẫn đang thực hiện thao tác. Đây là **reentrancy**. Nếu thư viện giữ lock hoặc đang ở trạng thái trung gian, lời gọi lồng nhau có thể gây deadlock hoặc phá invariant.

Hợp đồng cần xác định:
- Callback có được gọi đồng bộ không?
- Có được gọi lại API của cùng thư viện không?
- Callback có thể lồng nhau không?
- Callback có chạy song song không?
- Có lock nào được giữ trong lúc gọi callback không?

### 11.4. Callback lifetime và unregister

Unregister callback không nhất thiết có nghĩa callback đang chạy đã kết thúc. Nếu caller giải phóng context ngay sau unregister trong khi callback đang chạy, thư viện có thể truy cập vùng nhớ đã hết lifetime.

Một giao thức an toàn có thể:
1. Ngăn tạo callback mới.
2. Unregister.
3. Chờ callback đang chạy hoàn tất hoặc nhận xác nhận drain.
4. Giải phóng context và function pointer wrapper.

### 11.5. Callback và cancellation

Nếu callback đại diện completion của I/O hoặc job, cancellation có thể cạnh tranh với callback. Cần xác định callback có thể vẫn tới sau cancel không và trạng thái nào được xem là terminal. Request ID/generation giúp bỏ callback stale.

## 12. Thread safety và đồng bộ hai runtime

Khi hai thành phần cùng truy cập state hoặc gọi vào nhau từ nhiều thread, cần xác định thread safety của ABI.

### 12.1. Thread-safe không có nghĩa mọi thứ đều an toàn

Một thư viện có thể cho phép nhiều thread gọi các hàm độc lập nhưng không cho phép:
- Dùng cùng handle đồng thời.
- Gọi destroy trong lúc operation đang chạy.
- Gọi callback lồng nhau.
- Thay đổi cấu hình trong lúc có request.
- Dùng cùng buffer từ nhiều thread.

Tài liệu ABI/API cần nêu rõ mức đồng thời được hỗ trợ.

### 12.2. Thread affinity

Một số runtime object chỉ được thao tác trên thread hoặc event loop tạo ra chúng. Nếu thư viện gọi callback trên thread nội bộ, wrapper cần marshal callback về thread sở hữu object trước khi thao tác.

### 12.3. Lock boundary

Nếu caller giữ lock rồi gọi hàm ngoại, và thư viện gọi callback quay lại caller, callback có thể cố lấy cùng lock. Điều này tạo deadlock hoặc reentrancy bug.

Nên xác định lock ordering và tránh gọi callback khi đang giữ lock nội bộ nếu có thể. Nếu không, phải ghi rõ quy tắc callback.

### 12.4. Blocking behavior

Một hàm ngoại có thể block lâu dù caller gọi nó từ API trông có vẻ đơn giản. Wrapper cần xác định:
- Hàm có blocking không?
- Có timeout/cancellation không?
- Có thể gọi từ event loop thread không?
- Có cần worker pool không?
- Hàm có giữ lock hoặc tài nguyên trong lúc chờ không?

## 13. Tương thích ABI và versioning

ABI có thể được dùng bởi binary đã build trước đó. Vì vậy, thay đổi nhỏ trong implementation đôi khi có thể phá compatibility mà không làm thay đổi API ở mức nguồn.

### 13.1. Những thay đổi dễ phá ABI

- Đổi symbol hoặc name mangling.
- Đổi calling convention.
- Đổi kiểu tham số hoặc kiểu trả về.
- Đổi kích thước/alignment của struct.
- Thêm/xóa trường làm thay đổi layout.
- Đổi enum representation.
- Đổi ownership hoặc lifetime.
- Đổi semantics của callback/thread.
- Đổi error code hoặc cách trả lỗi.
- Thay đổi cách cấp phát/giải phóng.

### 13.2. Semantic compatibility

Binary có thể vẫn load và gọi được nhưng hành vi đã đổi. Ví dụ một hàm trước đây caller có thể giữ pointer tới khi release, nay thư viện chỉ cho phép dùng trong lúc gọi. Đây là breaking change ở hợp đồng dù symbol và signature không đổi.

### 13.3. Versioning strategy

Một ABI có thể dùng:
- Version của shared library.
- Version field trong struct/options.
- Symbol versioning.
- Capability query.
- Function table có size/version.
- API mới với symbol mới thay vì đổi signature cũ.
- Reserved fields cho mở rộng có kiểm soát.

Không nên dùng version number như giải pháp duy nhất; cần định nghĩa hành vi khi caller và callee không cùng phiên bản.

### 13.4. Capability negotiation

Caller có thể hỏi thư viện hỗ trợ tính năng nào thay vì suy ra từ version string. Ví dụ:
- Có hỗ trợ async operation không?
- Có hỗ trợ callback trên thread caller không?
- Có hỗ trợ format dữ liệu mới không?
- Có giới hạn batch size nào?

Capability query giúp mở rộng dần mà không yêu cầu mọi phía nâng cấp đồng thời.

### 13.5. ABI stability và implementation flexibility

ABI công khai càng lớn thì thư viện càng khó thay đổi. Giữ struct opaque, công khai ít symbol, dùng handle và versioned options giúp implementation có không gian thay đổi mà vẫn giữ hợp đồng nhị phân.

## 14. Wrapper và kiến trúc FFI an toàn

Không nên để toàn bộ ứng dụng phụ thuộc trực tiếp vào chi tiết ABI của thư viện ngoại. Một wrapper tạo ranh giới rõ:
- Xác minh dữ liệu đầu vào.
- Chuyển đổi kiểu.
- Quản lý ownership.
- Chuẩn hóa lỗi.
- Chuyển callback về đúng execution context.
- Quản lý version/capability.
- Theo dõi resource và cleanup.

### 14.1. Thin wrapper và safe wrapper

**Thin wrapper** ánh xạ gần như trực tiếp tới hàm ABI. Nó hữu ích khi cần ít overhead nhưng caller phải hiểu rõ mọi quy tắc.

**Safe wrapper** cung cấp API cấp cao hơn, che pointer, handle và lifetime. Nó có thể copy dữ liệu, giữ reference, pin buffer hoặc dùng cơ chế cleanup tự động để bảo vệ caller.

Safe wrapper có thể thêm overhead; mục tiêu là giảm rủi ro và gom kiểm tra tại một chỗ.

### 14.2. Tách ABI types khỏi domain types

Không nên dùng trực tiếp struct nội bộ của thư viện làm kiểu dữ liệu xuyên toàn ứng dụng. Hãy chuyển sang domain object của runtime sau khi nhận dữ liệu.

Điều này giúp:
- ABI thay đổi không lan khắp ứng dụng.
- Validate dữ liệu ngay tại boundary.
- Chuẩn hóa lỗi và enum chưa biết.
- Kiểm soát ownership.
- Test wrapper độc lập với thư viện thật.

### 14.3. Handle-based interface

Một API dùng opaque handle có thể có dạng khái niệm:

```text
status = engine_create(options, &engine_handle)
status = engine_execute(engine_handle, request, &result)
engine_destroy(engine_handle)
```

Caller không biết layout của engine. Thư viện quản lý state nội bộ và xác thực handle trong từng thao tác.

### 14.4. Giới hạn số lần crossing

Nếu một thao tác logic gồm hàng nghìn lời gọi FFI nhỏ, overhead boundary có thể đáng kể. Có thể:
- Tạo API batch.
- Truyền mảng/segment.
- Giữ handle lâu hơn thay vì tạo/hủy liên tục.
- Thực hiện nhiều bước ở phía thư viện.
- Dùng async operation khi thời gian chờ lớn.

Tuy nhiên, batch lớn cần có partial result, cancellation và giới hạn memory rõ ràng.

## 15. Bảo mật tại FFI boundary

FFI thường nối mã có mức tin cậy hoặc mô hình quản lý khác nhau. Ranh giới này cần được xem như một boundary nhận dữ liệu và lời gọi có thể lỗi.

### 15.1. Validate mọi tham số

Kiểm tra:
- Pointer null và alignment.
- Length/capacity và overflow khi tính kích thước.
- Enum/flag ngoài miền.
- Handle đã bị destroy hoặc không thuộc thư viện.
- Buffer có đủ dung lượng.
- String encoding và terminator.
- Version/size của struct.
- Callback/context có còn hợp lệ không.
- Quyền của caller đối với tài nguyên được yêu cầu.

Không tin dữ liệu chỉ vì nó đến từ một thành phần “nội bộ”; lỗi memory corruption hoặc plugin không đáng tin có thể tạo input sai.

### 15.2. Tránh integer overflow

Khi tính count nhân element_size, phép nhân có thể overflow trước khi kiểm tra capacity. Cần kiểm tra giới hạn trước phép nhân hoặc dùng phép toán checked.

### 15.3. Pointer không thể được kiểm tra hoàn toàn

Một địa chỉ khác null không chứng minh vùng nhớ đó hợp lệ, đủ lớn hoặc còn lifetime. Cần dựa vào ownership contract, OS protection và wrapper kiểm soát nguồn buffer. Không thể biến một raw pointer tùy ý thành an toàn chỉ bằng kiểm tra null.

### 15.4. ABI boundary không phải sandbox

Gọi thư viện native trong cùng process thường không tạo sandbox. Mã ngoại có thể truy cập address space và làm crash toàn process. Nếu cần cô lập mã không tin cậy hoặc plugin rủi ro cao, process boundary hoặc sandbox phù hợp hơn FFI trực tiếp.

### 15.5. Validate symbol và thư viện được nạp

Dynamic loading cần xác thực nguồn thư viện, đường dẫn, chữ ký hoặc hash theo threat model. Tránh nạp thư viện từ thư mục có thể bị attacker thay thế hoặc dựa vào search path không kiểm soát.

## 16. Kiểm thử và chẩn đoán FFI

Một FFI có thể hoạt động trên máy phát triển nhưng hỏng trên kiến trúc, compiler hoặc phiên bản thư viện khác. Cần kiểm thử ở cả compile/link time và runtime.

### 16.1. Kiểm thử ABI layout

- Xác nhận sizeof/alignment của struct.
- Xác nhận offset của từng trường.
- Kiểm tra enum và integer width.
- Kiểm tra calling convention và kiểu trả kết quả.
- Kiểm tra symbol export/import.
- Kiểm tra version/capability negotiation.

Có thể dùng static assertion ở phía native và test đối chiếu layout từ phía wrapper.

### 16.2. Kiểm thử ownership

- Caller-owned buffer không bị giữ sau khi hàm trả về.
- Callee-owned buffer được release bằng đúng API.
- Double destroy được xử lý an toàn theo hợp đồng.
- Callback context chỉ giải phóng sau khi callback drain.
- Buffer async chỉ reuse sau completion.
- Handle stale hoặc invalid được từ chối.

### 16.3. Kiểm thử lỗi và callback

- Hàm ngoại trả từng mã lỗi.
- Exception không vượt boundary.
- Callback phát sinh lỗi.
- Callback chạy trên thread khác.
- Callback reentrant.
- Unregister trong lúc callback đang chạy.
- Cancellation cạnh tranh completion.
- Partial batch failure.
- Thư viện unload khi function pointer còn tồn tại.

### 16.4. Kiểm thử ma trận nền tảng

Nên kiểm thử trên các tổ hợp được hỗ trợ:
- 32-bit và 64-bit nếu có.
- Các kiến trúc CPU mục tiêu.
- Hệ điều hành và ABI khác nhau.
- Compiler/toolchain được hỗ trợ.
- Debug và optimized build.
- Các phiên bản thư viện tương thích.

### 16.5. Công cụ chẩn đoán

Có thể dùng:
- Symbol inspection tool.
- Linker diagnostics.
- ABI comparison tool.
- Memory sanitizer hoặc address checker.
- Crash dump và stack trace.
- Logging có handle/request ID.
- Test harness native tối thiểu để tách lỗi wrapper khỏi lỗi ứng dụng.

Khi crash tại FFI boundary, stack trace có thể chỉ ra nơi lỗi được phát hiện chứ không phải nơi contract bị vi phạm. Cần kiểm tra cả hai phía và dữ liệu truyền qua boundary.

## 17. Ví dụ tổng hợp: wrapper gọi thư viện xử lý ảnh

Giả sử ứng dụng cần gọi một thư viện native để biến đổi ảnh. Thư viện nhận buffer pixel, kích thước và options rồi trả status.

### 17.1. Hợp đồng ABI khái niệm

```text
status transform_image(
    const byte* input_pixels,
    uint64 input_length,
    uint32 width,
    uint32 height,
    uint32 pixel_format,
    byte* output_pixels,
    uint64 output_capacity,
    uint64* output_length
)
```

Hợp đồng cần quy định:
- Pixel format là enum với giá trị cố định.
- Input pointer chỉ được đọc trong thời gian gọi hay được giữ lại?
- Output buffer do caller cấp hay thư viện tự cấp?
- output_length hợp lệ trong trường hợp nào?
- Có cho phép input/output overlap không?
- Alignment yêu cầu ra sao?
- Status code nào biểu thị buffer không đủ?
- Có thể trả partial output không?

### 17.2. Wrapper cấp cao

```text
function transform(image):
    validate_dimensions(image)
    input_bytes = encode_pixels(image)
    output_buffer = allocate_expected_capacity(image)

    status, output_length = native_transform(
        input_bytes.pointer,
        input_bytes.length,
        image.width,
        image.height,
        image.format,
        output_buffer.pointer,
        output_buffer.capacity
    )

    if status != STATUS_OK:
        release(output_buffer)
        raise translated_error(status)

    result = decode_pixels(output_buffer[0 : output_length])
    release(output_buffer)
    return result
```

Đây là giả mã minh họa. Wrapper kiểm tra kích thước, chuẩn hóa format, quản lý buffer và chuyển status thành lỗi của runtime. Trong triển khai thực, cần xử lý overflow khi tính capacity, alignment, pinning và cleanup trên mọi đường thoát.

### 17.3. Vì sao wrapper hữu ích?

Nếu thư viện thay đổi ABI, chỉ wrapper cần được cập nhật. Logic ứng dụng vẫn làm việc với kiểu ảnh và lỗi cấp cao, không phụ thuộc trực tiếp vào pointer, integer width hoặc status code native.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "API giống nhau nghĩa là ABI tương thích." | ABI còn quy định symbol, calling convention, layout, alignment và ownership. |
| "FFI chỉ cần biết tên hàm." | Cần biết chính xác kiểu tham số, kiểu trả về, calling convention và lifetime. |
| "Cùng kiến trúc CPU thì ABI luôn giống nhau." | Một kiến trúc có thể có nhiều ABI/calling convention và toolchain khác nhau. |
| "Struct cùng tên và cùng trường là cùng layout." | Padding, alignment, packing và underlying type có thể khác. |
| "Pointer khác null là hợp lệ." | Pointer có thể trỏ tới vùng nhớ sai, quá ngắn, đã giải phóng hoặc không được phép truy cập. |
| "Có thể giải phóng bộ nhớ bằng allocator bất kỳ." | Cấp phát và giải phóng phải theo cùng ownership/allocator contract. |
| "GC sẽ tự giữ object khi native code giữ raw pointer." | Runtime có thể không biết pointer native; cần pin, handle hoặc lifetime mechanism. |
| "Exception có thể đi xuyên mọi FFI boundary." | Unwinding phụ thuộc ABI/runtime; nên chuyển lỗi thành status hoặc error object theo hợp đồng. |
| "Cancel callback nghĩa callback sẽ không chạy nữa." | Callback đã enqueue hoặc đang chạy có thể vẫn tồn tại; cần unregister/drain. |
| "Thread-safe nghĩa cùng handle có thể gọi đồng thời." | Thread safety cần được định nghĩa theo từng handle, operation và callback. |
| "Dynamic library đã unload thì function pointer vẫn dùng được." | Function pointer vào module đã unload không còn hợp lệ. |
| "FFI trực tiếp tạo sandbox cho plugin." | Native code cùng process thường có thể làm hỏng toàn process; cần process/sandbox boundary nếu cần cô lập. |
| "Binary load thành công nghĩa tương thích đầy đủ." | Semantic contract về ownership, error, callback và behavior cũng phải tương thích. |
| "Batch qua FFI luôn nhanh hơn." | Batch giảm crossing nhưng có thể tăng latency, memory và độ phức tạp partial failure. |

## 19. Bài tập tự kiểm tra

### Bài 1. API và ABI

Hai thư viện cung cấp hàm calculate(value) với cùng ý nghĩa ở tài liệu API nhưng một thư viện dùng calling convention khác.

- Vì sao caller không thể chỉ dựa vào tên và ý nghĩa hàm?
- Cần kiểm tra những thành phần ABI nào?
- Wrapper giải quyết phần nào?

**Gợi ý:** Kiểm tra symbol, calling convention, kiểu và layout tham số/kết quả, register/stack, alignment. Wrapper ánh xạ lời gọi theo ABI đúng và chuẩn hóa dữ liệu.

### Bài 2. Struct layout

Một struct gồm byte flag, integer 32 bit và pointer.

- Vì sao tổng kích thước không nhất thiết bằng tổng kích thước trường?
- Điều gì xảy ra nếu caller và callee dùng packing khác nhau?
- Opaque handle có thể giúp gì?

**Gợi ý:** Padding và alignment có thể được chèn. Offset sai làm callee đọc nhầm trường. Opaque handle tránh công khai layout nội bộ.

### Bài 3. Ownership của buffer

Thư viện trả về pointer tới buffer do nó cấp phát.

- Caller nên giải phóng bằng allocator nào?
- Nếu caller giữ pointer sau khi gọi destroy thì sao?
- Thiết kế API nào giúp ownership rõ hơn?

**Gợi ý:** Dùng hàm release của thư viện hoặc output buffer do caller cấp. Pointer sau destroy có thể dangling; quy định owner và lifetime rõ.

### Bài 4. GC và native pointer

Runtime quản lý object bằng GC, nhưng thư viện native giữ raw pointer sau khi lời gọi trả về.

- GC có biết thư viện đang giữ pointer không?
- Cần pin hoặc handle khi nào?
- Khi nào thư viện phải ngừng truy cập?

**Gợi ý:** GC có thể không biết raw pointer. Cần pin/handle hoặc native buffer ổn định cho toàn lifetime; release khi operation/callback hoàn tất.

### Bài 5. Exception qua boundary

Hàm ngoại gọi callback của ứng dụng. Callback phát sinh exception.

- Vì sao không nên để exception unwind qua thư viện tùy tiện?
- Wrapper nên xử lý ra sao?
- Làm thế nào báo lỗi về phía thư viện?

**Gợi ý:** ABI/runtime có thể không tương thích unwind. Bắt lỗi ở callback boundary, lưu error state và trả status/callback result theo hợp đồng.

### Bài 6. Callback và shutdown

Ứng dụng unregister callback rồi giải phóng context ngay lập tức. Một callback đã được enqueue vẫn đang chờ chạy.

- Race nào xảy ra?
- Unregister cần semantics gì?
- Khi nào được giải phóng context?

**Gợi ý:** Callback có thể truy cập context đã giải phóng. Cần ngăn callback mới, drain/wait callback đang chạy và chỉ giải phóng sau khi không còn borrower.

### Bài 7. Versioned struct

Thư viện mới thêm một trường vào options struct.

- Caller cũ có thể gặp lỗi gì nếu callee đọc toàn bộ struct mới?
- Size/version field giúp thế nào?
- Vì sao cần quy tắc mặc định cho trường thiếu?

**Gợi ý:** Callee có thể đọc vượt buffer caller. Size/version cho biết vùng caller cung cấp; trường mới cần default và reserved policy.

### Bài 8. Dynamic loading

Một plugin load thành công nhưng thiếu symbol optional; sau đó plugin bị unload trong lúc callback vẫn đăng ký.

- Cần xử lý symbol thiếu ra sao?
- Vì sao function pointer sau unload nguy hiểm?
- Trình tự unload an toàn gồm những bước nào?

**Gợi ý:** Query capability hoặc fallback rõ. Ngăn callback mới, unregister và drain callback, giải phóng function pointer/handle rồi mới unload module.

## Ghi nhớ

- API mô tả hợp đồng lập trình; ABI mô tả hợp đồng nhị phân; FFI cho phép gọi và trao đổi dữ liệu qua ranh giới đó.
- Lời gọi FFI cần symbol, calling convention, kiểu dữ liệu, layout và quy tắc liên kết tương thích.
- Kích thước, signedness, enum representation, alignment và padding phải được xác định rõ.
- String, array và buffer cần encoding, length, capacity, alignment và lifetime rõ ràng.
- Marshalling chuyển dữ liệu giữa hai mô hình; batch có thể giảm số lần crossing nhưng cần xử lý partial failure.
- Ownership phải chỉ rõ ai cấp phát, ai giải phóng, khi nào pointer hết hạn và allocator nào được dùng.
- GC không tự động bảo vệ raw pointer do native code giữ; cần pin, handle hoặc buffer ổn định.
- Exception, callback, cancellation và thread affinity cần semantics rõ tại boundary.
- Versioning nên giới hạn ABI công khai, dùng opaque handle, size/version và capability negotiation khi phù hợp.
- FFI cùng process không phải sandbox; mã native có thể làm hỏng toàn bộ process.
- Kiểm thử cần bao phủ layout, symbol, ownership, callback, error path, compiler, kiến trúc và version thư viện.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
