# Chuyển đổi biểu diễn, sao chép và cố định vị trí dữ liệu

Khi dữ liệu đi qua ranh giới giữa hai thành phần phần mềm, hai bên phải hiểu cùng một biểu diễn và cùng một quy tắc về quyền sở hữu. Một thành phần có thể dùng chuỗi UTF-8, thành phần khác dùng chuỗi UTF-16; một bên có thể lưu số nguyên 64-bit, bên kia chỉ hỗ trợ 32-bit; một thư viện native có thể nhận con trỏ tới vùng nhớ, trong khi runtime quản lý bộ nhớ có thể di chuyển object khi garbage collection chạy. Nếu chỉ truyền địa chỉ hoặc sao chép nguyên byte mà không thống nhất hợp đồng, dữ liệu có thể bị đọc sai, bị cắt cụt, bị ghi đè hoặc trở thành con trỏ treo.

Ba kỹ thuật thường gặp khi tích hợp là:

- **Chuyển đổi biểu diễn (representation conversion/marshalling):** biến dữ liệu từ cách biểu diễn của thành phần này sang định dạng mà thành phần kia hiểu.
- **Sao chép dữ liệu (copying):** tạo một vùng dữ liệu độc lập hoặc chuyển nội dung sang buffer thuộc quyền quản lý khác.
- **Cố định vị trí dữ liệu (pinning):** bảo đảm vùng nhớ hoặc object không bị di chuyển trong một khoảng thời gian để địa chỉ đã cung cấp vẫn hợp lệ.

Các kỹ thuật này có chi phí và hợp đồng khác nhau. Chuyển đổi giúp hai bên thống nhất ý nghĩa; sao chép giúp tách ownership và lifetime; pinning giữ ổn định địa chỉ trong những API yêu cầu con trỏ cố định. Không kỹ thuật nào tự giải quyết mọi vấn đề về đồng bộ, ownership hoặc tính nhất quán.

Bài học thuộc chương **ABI và tương tác** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các nguyên tắc áp dụng khi dữ liệu đi qua ABI, FFI, plugin, thư viện native, hệ điều hành, thiết bị, shared memory hoặc giao thức giữa các tiến trình.

## 1. Vì sao dữ liệu cần một hợp đồng biểu diễn?

Một giá trị trong chương trình không chỉ là một dãy byte. Để diễn giải đúng, bên nhận cần biết:

- Kiểu dữ liệu và miền giá trị.
- Kích thước và signedness của số.
- Byte order (endianness).
- Cách mã hóa ký tự.
- Layout, alignment và padding của cấu trúc.
- Độ dài mảng, stride và cách xác định ranh giới.
- Ý nghĩa của null, enum, boolean và giá trị đặc biệt.
- Địa chỉ/con trỏ thuộc không gian địa chỉ nào.
- Ai sở hữu vùng nhớ và vùng đó còn hợp lệ trong bao lâu.

Ví dụ, cùng bốn byte có thể được hiểu là số nguyên, số thực, mã ký tự hoặc một phần của cấu trúc. Nếu hai bên không thống nhất kiểu, byte order và layout, cùng một dãy byte có thể tạo ra hai giá trị khác nhau.

### 1.1. Ranh giới ABI

**ABI (Application Binary Interface)** quy định cách các thành phần đã biên dịch tương tác ở mức nhị phân. Ngoài quy tắc gọi hàm, ABI có thể quy định:

- Cách truyền tham số và trả kết quả.
- Kích thước, alignment và layout của kiểu dữ liệu.
- Cách biểu diễn con trỏ, enum, boolean và cấu trúc.
- Quy tắc symbol, linkage và xử lý lỗi.
- Quyền sở hữu hoặc quy tắc giải phóng tài nguyên theo API.

Hai thành phần có thể dùng ngôn ngữ hoặc runtime khác nhau nhưng tương tác được nếu tuân thủ cùng ABI. Ngược lại, hai thành phần cùng ngôn ngữ vẫn có thể không tương thích nếu khác kiến trúc, compiler option, packing, calling convention hoặc version ABI.

## 2. Chuyển đổi biểu diễn là gì?

Chuyển đổi biểu diễn là quá trình biến một giá trị từ dạng lưu trữ/trao đổi này sang dạng khác mà vẫn giữ ý nghĩa theo hợp đồng.

Ví dụ:

- Chuyển số nguyên native sang byte order được quy định bởi protocol.
- Chuyển chuỗi UTF-16 sang UTF-8.
- Chuyển cấu trúc nội bộ thành message có field name và version.
- Chuyển enum nội bộ thành mã số ổn định của API.
- Chuyển timestamp nội bộ thành đơn vị và epoch mà hệ thống khác hiểu.

Chuyển đổi không giống reinterpretation. Reinterpretation chỉ đọc cùng dãy bit theo một kiểu khác; nó không bảo đảm giá trị có cùng ý nghĩa.

### 2.1. Ví dụ về byte order

Số nguyên 32-bit có giá trị hexadecimal `0x12345678` có thể được lưu:

```text
Big-endian:     12 34 56 78
Little-endian:  78 56 34 12
```

Nếu bên gửi ghi byte theo little-endian nhưng bên nhận đọc theo big-endian, kết quả sẽ khác. Giao thức trao đổi cần quy định byte order cụ thể, thay vì dựa vào byte order của máy hiện tại.

### 2.2. Độ rộng và signedness

Một số nguyên 64-bit có thể vượt miền biểu diễn của số nguyên 32-bit. Khi chuyển kiểu cần quyết định:

- Từ chối nếu giá trị vượt miền.
- Dùng kiểu rộng hơn ở cả hai phía.
- Clamp theo quy tắc nghiệp vụ nếu điều đó được cho phép.
- Dùng biểu diễn nhiều phần hoặc chuỗi thập phân trong protocol.

Ép kiểu thu hẹp có thể làm mất bit hoặc đổi dấu. Không nên âm thầm chuyển đổi nếu giá trị có ý nghĩa về tiền, kích thước, offset hoặc định danh.

## 3. Chuỗi và encoding

Chuỗi ký tự cần thống nhất encoding, cách xác định độ dài và cách biểu diễn ký tự kết thúc.

Các dạng thường gặp:

- UTF-8: ký tự có độ dài từ 1 đến 4 byte.
- UTF-16: thường dùng đơn vị code unit 16-bit; một số ký tự cần surrogate pair.
- UTF-32: dùng code unit 32-bit.
- Chuỗi kết thúc bằng NUL: cần byte/code unit 0 để báo kết thúc.
- Chuỗi có length prefix: độ dài được truyền riêng.

### 3.1. Độ dài ký tự không bằng độ dài byte

Với UTF-8, số ký tự không nhất thiết bằng số byte. Nếu API nhận buffer length theo byte mà caller truyền số lượng ký tự, có thể gây cắt cụt hoặc truy cập ngoài vùng.

Tương tự, UTF-16 có thể dùng hai code unit cho một Unicode scalar value. Không nên xem mỗi code unit là một ký tự hiển thị hoàn chỉnh.

### 3.2. NUL-terminated và length-delimited

NUL-terminated string dùng ký tự NUL để kết thúc. Cách này không biểu diễn trực tiếp dữ liệu có NUL nằm giữa chuỗi nếu API không có quy tắc escape.

Length-delimited string truyền độ dài rõ ràng, có thể chứa byte NUL trong payload. Tuy nhiên, hai bên phải thống nhất:

- Độ dài tính bằng byte, code unit hay ký tự.
- Encoding nào được sử dụng.
- Có bao gồm terminator trong length không.
- Có cho phép embedded NUL không.
- Giới hạn độ dài tối đa là bao nhiêu.

### 3.3. Kiểm tra encoding lỗi

Khi chuyển encoding, chuỗi có thể chứa byte sequence không hợp lệ hoặc ký tự không biểu diễn được ở encoding đích. Chính sách cần rõ:

- Từ chối toàn bộ giá trị.
- Thay bằng replacement character.
- Escape dữ liệu không biểu diễn được.
- Giữ nguyên byte thô nếu protocol yêu cầu binary data.

Không nên âm thầm thay ký tự trong định danh, đường dẫn hoặc dữ liệu nghiệp vụ quan trọng.

## 4. Layout cấu trúc, alignment và padding

Một cấu trúc trong bộ nhớ thường có field, offset, alignment và có thể có padding giữa các field hoặc ở cuối cấu trúc.

Ví dụ khái niệm:

```text
struct Record:
    uint8  kind
    uint32 length
    uint16 flags
```

Một ABI có thể đặt padding sau `kind` để field `length` được căn chỉnh phù hợp. ABI khác hoặc packing option khác có thể tạo layout khác.

### 4.1. Vì sao không nên serialize raw struct tùy tiện?

Ghi nguyên byte của một struct ra file hoặc gửi qua mạng có thể gặp:

- Padding khác nhau giữa compiler/architecture.
- Byte order khác nhau.
- Kích thước kiểu khác nhau.
- Padding chứa byte chưa khởi tạo.
- Con trỏ trong struct chỉ có ý nghĩa trong process hiện tại.
- Thay đổi field làm ABI cũ không còn tương thích.

Raw struct có thể dùng giữa hai thành phần được build theo cùng ABI và có hợp đồng chặt chẽ, nhưng không phải định dạng trao đổi bền vững hoặc portable mặc định.

### 4.2. Alignment

Một số kiến trúc yêu cầu địa chỉ của kiểu dữ liệu phải căn theo boundary nhất định. Truy cập dữ liệu không aligned có thể:

- Chậm hơn do phần cứng phải xử lý thêm.
- Bị chia thành nhiều thao tác.
- Gây fault trên một số kiến trúc hoặc instruction.

Khi nhận byte buffer từ bên ngoài, không nên ép nó thành con trỏ tới struct nếu chưa bảo đảm alignment và layout. Có thể copy field vào biến aligned hoặc dùng API đọc/giải mã byte an toàn.

### 4.3. Version hóa cấu trúc

ABI ổn định thường cần quy tắc mở rộng:

- Có version hoặc size field.
- Giữ nguyên ý nghĩa field cũ.
- Thêm field mới theo cách tương thích.
- Dành reserved field/flags nếu hợp đồng quy định.
- Không đổi ý nghĩa enum hoặc field đã công bố.
- Xác định cách xử lý field không được hỗ trợ.

Một cấu trúc có thể thêm field ở cuối nhưng vẫn không tương thích nếu caller/callee giả định kích thước cố định mà không có version/size negotiation.

## 5. Mảng, stride và buffer

Khi truyền mảng qua ABI, hai bên cần thống nhất:

- Địa chỉ phần tử đầu tiên.
- Số phần tử.
- Kích thước mỗi phần tử.
- Stride giữa các phần tử.
- Layout của từng phần tử.
- Alignment của buffer.
- Ai sở hữu buffer và ai được phép sửa.

Không phải mọi mảng đều liên tục theo đúng kích thước phần tử. Một số cấu trúc có padding hoặc stride lớn hơn payload; một số tensor/image có row pitch hoặc plane offset riêng.

### 5.1. Length tính theo phần tử hay byte?

API có thể nhận:

```text
pointer + element_count
```

hoặc:

```text
pointer + byte_length
```

Nhầm hai đơn vị có thể làm API đọc vượt buffer. Tên tham số và tài liệu cần nói rõ đơn vị; kiểm tra phép nhân `element_count * element_size` để tránh integer overflow trước khi cấp phát.

### 5.2. Null pointer và empty buffer

Null pointer không nhất thiết đồng nghĩa mảng rỗng. API có thể quy định:

- Null pointer với length 0 là hợp lệ.
- Null pointer luôn không hợp lệ.
- Null pointer có ý nghĩa “không cung cấp giá trị”.
- Buffer rỗng phải có một địa chỉ hợp lệ nhưng length bằng 0.

Caller và callee cần thống nhất các trường hợp này.

## 6. Con trỏ không phải định dạng trao đổi

Con trỏ thường là địa chỉ ảo trong không gian địa chỉ của một process. Giá trị con trỏ của process A không thể được process B dùng trực tiếp như địa chỉ hợp lệ.

Không nên:

- Ghi con trỏ vào file rồi mong process khác dùng lại sau restart.
- Gửi địa chỉ con trỏ qua mạng.
- Lưu con trỏ trong shared memory rồi giả định mọi process map vùng nhớ ở cùng địa chỉ.
- Giữ pointer sau khi owner đã giải phóng hoặc di chuyển object.

Với shared memory, có thể dùng offset tương đối tính từ base address của vùng chia sẻ, handle hoặc index thay cho raw pointer. Mỗi process tính địa chỉ cục bộ từ base address mà nó map.

### 6.1. Opaque handle

Một API có thể trả về opaque handle thay vì để caller thao tác trực tiếp với layout nội bộ. Handle đại diện cho tài nguyên do thành phần sở hữu:

```text
resource = library_create(config)
library_execute(resource, input, output)
library_destroy(resource)
```

Caller không cần biết cấu trúc bên trong resource. Cách này giúp ABI ít phụ thuộc layout nội bộ và cho phép thư viện thay đổi implementation mà không làm caller truy cập sai field.

## 7. Marshalling và unmarshalling

**Marshalling** là đóng gói dữ liệu thành biểu diễn phù hợp để chuyển qua ranh giới. **Unmarshalling** là giải mã biểu diễn đó thành cấu trúc mà bên nhận sử dụng.

Một pipeline thường gồm:

1. Xác định schema và version.
2. Validate kiểu, length và miền giá trị.
3. Chuyển encoding/byte order/layout.
4. Tạo buffer hoặc message.
5. Chuyển dữ liệu qua ABI/IPC/network.
6. Kiểm tra payload ở phía nhận.
7. Giải mã và tạo representation nội bộ.
8. Gắn ownership/lifetime cho dữ liệu sau giải mã.

```mermaid
flowchart LR
    A["Dữ liệu nội bộ A"] --> B["Validate"]
    B --> C["Marshal / convert"]
    C --> D["Buffer hoặc ABI representation"]
    D --> E["Ranh giới thành phần"]
    E --> F["Unmarshal / convert"]
    F --> G["Validate ở bên nhận"]
    G --> H["Dữ liệu nội bộ B"]
```

### 7.1. Validate trước khi cấp phát

Độ dài và số lượng do bên ngoài cung cấp phải được kiểm tra trước khi cấp phát hoặc tính offset. Cần giới hạn:

- Tổng byte tối đa.
- Số phần tử tối đa.
- Độ sâu cấu trúc lồng nhau.
- Số field và độ dài string.
- Phép nhân/cộng offset không overflow.

Nếu không, một payload sai có thể làm cấp phát quá lớn, integer overflow hoặc truy cập ngoài buffer.

### 7.2. Conversion có thể làm mất thông tin

Chuyển đổi representation có thể không reversible:

- Số 64-bit sang 32-bit bị tràn.
- Unicode sang encoding hẹp làm mất ký tự.
- Floating-point sang integer làm mất phần thập phân.
- Timestamp chuyển từ độ phân giải nanosecond sang millisecond làm mất độ chính xác.

API cần quy định rõ việc từ chối, làm tròn, clamp hoặc thay thế.

## 8. Sao chép dữ liệu: value, shallow copy và deep copy

Copy tạo một vùng dữ liệu khác chứa nội dung từ nguồn. Nhưng “copy” có nhiều nghĩa:

- **Value copy:** sao chép giá trị của một scalar hoặc cấu trúc đơn giản.
- **Shallow copy:** sao chép field trực tiếp, nhưng pointer/reference bên trong vẫn trỏ tới object cũ.
- **Deep copy:** sao chép cả những object được tham chiếu theo quy tắc đã định.
- **Copy-in/copy-out:** sao chép dữ liệu vào vùng của callee trước khi gọi và/hoặc sao chép kết quả trở lại sau khi gọi.

### 8.1. Shallow copy có thể vẫn chia sẻ dữ liệu

Ví dụ:

```text
original:
    name_pointer -> "alpha"
    count = 3

copy = shallow_copy(original)
```

Sau shallow copy, hai cấu trúc có thể cùng trỏ tới một vùng string. Nếu một bên sửa hoặc giải phóng string, bên kia có thể thấy dữ liệu thay đổi hoặc giữ pointer không còn hợp lệ.

### 8.2. Deep copy cần quy tắc ownership

Deep copy có thể tạo vùng nhớ độc lập cho string, array và object lồng nhau. Nhưng cần biết:

- Có copy object dùng chung hay giữ alias?
- Có chu kỳ tham chiếu không?
- Ai giải phóng bản sao?
- Có giữ identity của object không?
- Có copy resource không thể sao chép như socket/file handle không?

Không phải mọi tài nguyên đều có thể deep-copy. Handle thường cần retain/duplicate theo API thay vì copy byte của cấu trúc handle.

## 9. Copy-in/copy-out qua ABI

Một số ABI hoặc API dùng buffer riêng để tách vùng nhớ của caller và callee:

1. Caller chuẩn bị dữ liệu.
2. Runtime copy dữ liệu vào buffer phù hợp với callee.
3. Callee xử lý buffer.
4. Kết quả được copy trở lại hoặc chuyển ownership.

Ưu điểm:

- Tách lifetime của buffer nội bộ.
- Tránh callee giữ pointer tới vùng nhớ dễ di chuyển.
- Có thể chuyển đổi encoding/layout tại ranh giới.
- Tạo điểm validate dữ liệu.

Đánh đổi:

- Tăng memory bandwidth và latency.
- Cần cấp phát hoặc tái sử dụng buffer.
- Có thể tạo hai bản dữ liệu lớn cùng tồn tại.
- Cần quy tắc xử lý lỗi nếu copy vào thành công nhưng copy-out thất bại.

Với dữ liệu nhỏ, copy thường đơn giản và an toàn hơn tối ưu zero-copy. Với payload lớn, cần đo chi phí trước khi thay đổi thiết kế.

## 10. Zero-copy và chia sẻ buffer

**Zero-copy** thường có nghĩa tránh một hoặc nhiều lần copy dữ liệu giữa các tầng. Nó không nhất thiết có nghĩa toàn bộ đường đi không có bất kỳ copy nào.

Các cách tiếp cận:

- Truyền slice/view tham chiếu tới buffer có sẵn.
- Dùng shared memory.
- Dùng scatter/gather I/O để nhiều vùng buffer được gửi mà không ghép thành một buffer mới.
- Dùng memory mapping.
- Dùng buffer pool tái sử dụng.
- Dùng API truyền ownership buffer giữa các thành phần.

### 10.1. Điều kiện để zero-copy an toàn

- Buffer có lifetime đủ dài.
- Producer không sửa dữ liệu trong khi consumer đang đọc.
- Consumer biết rõ khi nào được phép release hoặc trả buffer.
- Alignment, layout và encoding phù hợp.
- Hai bên có giao thức đồng bộ ownership.
- Buffer không bị di chuyển nếu API yêu cầu địa chỉ cố định.

Zero-copy giảm copy nhưng tăng độ phức tạp ownership. Nếu producer tái sử dụng buffer quá sớm, consumer có thể đọc dữ liệu của request khác.

### 10.2. Copy có thể nhanh hơn zero-copy

Với payload nhỏ, chi phí quản lý shared ownership, reference count, synchronization và cache contention có thể lớn hơn một lần copy. Copy còn tạo snapshot ổn định để callee xử lý độc lập.

Chỉ nên tối ưu zero-copy khi đo được copy là bottleneck và có thể chứng minh lifetime/ownership.

## 11. Ownership và lifetime qua ranh giới

Mọi API nhận pointer/buffer cần nói rõ caller và callee có quyền gì:

- **Borrow:** callee chỉ mượn dữ liệu trong thời gian lời gọi hoặc một phạm vi được chỉ định.
- **Retain/share:** callee giữ tham chiếu sau khi hàm trả về; cần cơ chế reference count/retain-release hoặc ownership handle.
- **Transfer:** caller chuyển quyền sở hữu; caller không được dùng hoặc giải phóng sau khi chuyển.
- **Copy:** callee tạo bản sao độc lập; caller có thể giải phóng nguồn theo hợp đồng.

Ví dụ hợp đồng:

```text
library_process_borrowed(data, length)
    // callee chỉ dùng data trước khi hàm trả về

library_submit_owned(buffer)
    // ownership chuyển cho library khi submit thành công

library_get_copy(out_buffer)
    // caller nhận bản sao và phải giải phóng theo API
```

Tên hàm minh họa, không đại diện cho một API cụ thể. Hợp đồng phải nêu rõ điều gì xảy ra nếu submit thất bại: ownership có chuyển hay vẫn thuộc caller?

### 11.1. Allocator phải khớp với deallocator

Không nên giả định caller có thể dùng allocator của mình để giải phóng vùng do thư viện khác cấp phát. Hai thành phần có thể dùng allocator, heap hoặc runtime khác nhau.

Các mẫu an toàn:

- Thành phần cấp phát cung cấp hàm destroy/free tương ứng.
- Caller cấp buffer và truyền capacity; callee chỉ ghi trong giới hạn.
- Dùng opaque handle có hàm release.
- Dùng allocator callback được thống nhất trong ABI.

Giải phóng bộ nhớ bằng allocator không tương thích có thể làm hỏng heap hoặc gây lỗi khó tái hiện.

## 12. Pinning: giữ địa chỉ ổn định

Trong runtime có garbage collector di chuyển object, địa chỉ object có thể thay đổi khi collector compact heap. Một thư viện native nhận pointer cần địa chỉ ổn định trong suốt thời gian nó truy cập.

**Pinning** là cơ chế giữ object/vùng nhớ ở vị trí không bị di chuyển trong một khoảng thời gian hoặc phạm vi đã xác định.

Ví dụ:

```text
object = allocate_managed_buffer()

pin_handle = pin(object)
try:
    native_library_use(pointer_of(object), length)
finally:
    unpin(pin_handle)
```

Sau khi unpin, runtime có thể di chuyển object theo chính sách quản lý bộ nhớ. Không được giữ pointer native sau khi pin scope kết thúc.

### 12.1. Vì sao native code cần pin?

Một API native có thể:

- Giữ pointer trong lúc thao tác đồng bộ.
- Dùng pointer cho I/O bất đồng bộ.
- Đưa địa chỉ cho thiết bị hoặc DMA subsystem.
- Đăng ký buffer với kernel hoặc driver.

Nếu object bị di chuyển trong lúc native code vẫn giữ địa chỉ cũ, pointer có thể trở thành stale và trỏ tới vùng không còn chứa object ban đầu.

### 12.2. Pinning không phải copy

| Kỹ thuật | Điều thay đổi | Ưu điểm | Chi phí/rủi ro |
| --- | --- | --- | --- |
| Copy | Tạo vùng dữ liệu mới | Ownership và lifetime có thể độc lập | CPU, memory bandwidth và allocation |
| Share/borrow | Dùng chung vùng dữ liệu | Tránh copy | Cần quản lý lifetime, mutation và đồng bộ |
| Pin | Giữ địa chỉ vùng hiện tại ổn định | Native code có thể giữ pointer trong pin scope | Giảm khả năng di chuyển/compact, tăng áp lực GC hoặc bộ nhớ |

Pinning không tạo snapshot và không ngăn bên khác sửa nội dung. Nó chỉ giải quyết yêu cầu ổn định vị trí theo hợp đồng.

## 13. Chi phí và giới hạn của pinning

Pinning kéo dài có thể làm giảm hiệu quả của collector di chuyển:

- Vùng pinned tạo lỗ trong heap compact.
- Object di chuyển được có thể khó gom lại thành vùng liên tục.
- Allocation lớn hoặc lâu dài có thể làm phân mảnh.
- Collector có thể phải xử lý thêm metadata hoặc vùng pinned.
- Pinning quá nhiều có thể làm tăng pause hoặc giảm throughput tùy runtime.

### 13.1. Pin trong thời gian ngắn

Nên:

- Pin ngay trước khi gọi API cần pointer.
- Giữ pin trong thời gian ngắn nhất có thể.
- Unpin ngay khi operation không còn dùng địa chỉ.
- Tránh chờ network hoặc user input trong pin scope.
- Tránh giữ pinned object qua nhiều tầng không cần thiết.

### 13.2. Pinned buffer pool

Với workload I/O lặp lại, runtime có thể cung cấp pool buffer đã pin sẵn. Worker mượn buffer, sử dụng cho một operation rồi trả lại pool.

Pool giúp giảm số lần pin/unpin và allocation, nhưng cần giới hạn dung lượng, xử lý backpressure và bảo đảm buffer không được cấp cho hai operation cùng lúc.

### 13.3. Pinning không bảo đảm thread safety

Một object được pin vẫn có thể bị nhiều thread sửa đồng thời. Địa chỉ ổn định không đồng nghĩa nội dung bất biến, không có data race hoặc có memory visibility. Vẫn cần mutex, atomic, ownership transfer hoặc giao thức đồng bộ phù hợp.

## 14. Pinning object và pinning trang nhớ là hai việc khác nhau

Thuật ngữ pinning còn được dùng ở tầng hệ điều hành và thiết bị:

- **Object pinning:** runtime không di chuyển object trong managed heap.
- **Page pinning/registration:** hệ điều hành hoặc driver giữ các trang nhớ ở trạng thái phù hợp để I/O hoặc thiết bị truy cập, chẳng hạn DMA hay registered memory.

Hai việc có thể cùng xuất hiện nhưng không thay thế nhau. Một object không di chuyển vẫn có thể nằm trên các trang mà thiết bị chưa được phép truy cập. Ngược lại, pin trang ở tầng kernel không tự bảo đảm object managed không bị runtime di chuyển hoặc buffer không bị giải phóng.

Khi tích hợp thiết bị, cần tuân theo cả hợp đồng runtime và hợp đồng driver/OS về địa chỉ, page registration, alignment, cache coherency và thời điểm deregister.

## 15. I/O bất đồng bộ và lifetime của buffer

Với I/O bất đồng bộ, hàm submit có thể trả về trước khi kernel, thiết bị hoặc worker hoàn tất thao tác. Nếu API giữ pointer, buffer phải còn hợp lệ cho tới completion cuối cùng hoặc tới khi cancellation được xác nhận theo hợp đồng.

Quy trình khái niệm:

1. Cấp phát hoặc lấy buffer từ pool.
2. Pin hoặc đăng ký buffer nếu API yêu cầu.
3. Submit operation.
4. Chuyển ownership/lifetime sang operation context.
5. Nhận completion hoặc xác nhận cancellation.
6. Đọc kết quả và xử lý số byte thực tế.
7. Deregister/unpin nếu cần.
8. Trả buffer về pool hoặc giải phóng.

Không được unpin chỉ vì hàm submit đã trả về. Cũng không được giải phóng buffer chỉ vì caller timeout nếu operation vẫn có thể truy cập nó.

### 15.1. Lỗi submit và lỗi completion

Nếu submit thất bại ngay, ownership có thể vẫn thuộc caller theo hợp đồng API và caller phải cleanup. Nếu submit thành công nhưng completion báo lỗi, operation owner cần xử lý completion rồi mới release buffer.

Hai đường lỗi cần được thiết kế rõ để tránh leak hoặc double-free.

## 16. Chọn copy, share hay pin?

Không có lựa chọn tối ưu cho mọi trường hợp:

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Payload nhỏ, gọi native đồng bộ | Copy hoặc borrow ngắn hạn | Đơn giản, dễ kiểm soát lifetime |
| Callee chỉ đọc trong thời gian gọi | Borrow | Tránh copy nếu pointer/layout tương thích |
| Callee giữ dữ liệu sau khi hàm trả về | Copy hoặc retain/transfer rõ ràng | Không để pointer trỏ vào vùng đã hết lifetime |
| Runtime có GC di chuyển, native giữ pointer | Pin trong thời gian cần thiết hoặc copy sang native buffer | Bảo đảm địa chỉ ổn định |
| I/O async giữ buffer tới completion | Buffer có ownership rõ, pin/register nếu cần | Lifetime kéo dài sau submit |
| Payload lớn, throughput cao | Buffer pool, shared memory hoặc zero-copy có đo lường | Giảm copy và allocation |
| Giao tiếp qua process/máy | Serialize hoặc shared-memory protocol | Raw pointer không dùng chung giữa address spaces |
| Dữ liệu cần snapshot bất biến | Copy hoặc immutable buffer | Tách thay đổi của producer khỏi consumer |

Một nguyên tắc thực dụng: bắt đầu bằng hợp đồng copy/ownership rõ ràng; chỉ chuyển sang share, zero-copy hoặc pinning khi có lý do đo lường được và có thể chứng minh lifetime.

## 17. Ví dụ xuyên suốt: runtime quản lý gọi thư viện native

Giả sử một ứng dụng nhận dữ liệu ảnh vào managed buffer rồi gọi thư viện native để nén.

### 17.1. Chuyển đổi representation

Ứng dụng và thư viện cần thống nhất:

- Pixel format.
- Width/height.
- Row stride.
- Số byte mỗi pixel.
- Byte order nếu format có nhiều byte cho một channel.
- Alignment của buffer.
- Cách báo lỗi và kích thước output.

Không nên chỉ truyền pointer và hai con số width/height mà bỏ qua stride, format và capacity.

### 17.2. Chọn cách truyền buffer

Nếu thư viện chỉ dùng buffer trong lời gọi đồng bộ, có thể borrow hoặc copy tùy layout và lifetime. Nếu runtime có thể di chuyển object, cần pin trong phạm vi lời gọi hoặc copy sang native buffer.

Nếu thư viện submit nén bất đồng bộ và giữ pointer, buffer phải được pin/retain hoặc chuyển ownership cho operation context tới khi completion.

### 17.3. Xử lý kết quả

Caller kiểm tra số byte output thực tế, lỗi và capacity. Nếu thư viện cấp phát output, caller phải giải phóng bằng hàm do thư viện cung cấp theo ABI; không tự dùng allocator khác.

```mermaid
sequenceDiagram
    participant R as Managed runtime
    participant A as ABI adapter
    participant N as Native library
    R->>A: Buffer + format + dimensions
    A->>A: Validate layout / length / alignment
    A->>R: Pin hoặc tạo native copy
    A->>N: Gọi hàm native với pointer hợp lệ
    N-->>A: Output length / status
    A->>A: Validate result và ownership
    A->>R: Unpin hoặc release buffer đúng thời điểm
    A-->>R: Kết quả đã chuẩn hóa
```

## 18. Đo lường và chẩn đoán

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Bytes converted | Số byte phải chuyển representation |
| Conversion latency | Thời gian marshal/unmarshal |
| Copy bytes/count | Lượng dữ liệu và số lần copy |
| Allocation count/bytes | Số lần và dung lượng allocation tại boundary |
| Zero-copy ratio | Tỷ lệ payload tránh được một hoặc nhiều lần copy cụ thể |
| Pinned bytes/count | Dung lượng và số object/vùng đang pin |
| Pin duration | Thời gian giữ pin |
| GC pause/compaction metrics | Ảnh hưởng pinning tới collector |
| Buffer pool utilization | Mức sử dụng buffer pool |
| ABI validation failures | Số lỗi layout, version, length hoặc alignment |
| Ownership/lifetime violations | Use-after-free, double-free hoặc retain leak |
| Boundary latency | Thời gian tổng ở ranh giới ABI/FFI |

### 18.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Số nhận được sai ở máy khác | Endianness, width hoặc signedness không thống nhất | Kiểm tra schema và byte order |
| String bị cắt hoặc lỗi ký tự | Encoding/length/NUL contract sai | Kiểm tra byte length và encoding |
| Native code đọc sai field | Struct layout, packing hoặc alignment khác | Kiểm tra ABI, offset và size |
| Crash sau khi gọi native | Pointer hết lifetime hoặc object đã di chuyển | Kiểm tra ownership và pin scope |
| Dữ liệu thay đổi bất ngờ | Shallow copy hoặc shared buffer bị mutate | Kiểm tra aliasing và synchronization |
| Heap corruption khi giải phóng | Allocator/deallocator không cùng hợp đồng | Dùng API release của thành phần cấp phát |
| GC pause hoặc throughput xấu | Pinned object quá nhiều/quá lâu | Đo pinned bytes và pin duration |
| Async I/O ghi sai dữ liệu | Buffer bị unpin/reuse trước completion | Kiểm tra operation lifetime |
| Zero-copy chậm hơn copy | Synchronization/reference management/cache contention | Đo từng boundary và thử buffer pool |

### 18.2. Quy trình điều tra

1. Xác định ranh giới ABI và thành phần sở hữu mỗi vùng dữ liệu.
2. Ghi rõ kiểu, width, signedness, encoding, endianness, size và alignment.
3. Kiểm tra length, capacity, stride và phép tính offset.
4. Xác định dữ liệu được copy, borrow, retain hay transfer.
5. Kiểm tra allocator nào cấp phát và API nào giải phóng.
6. Nếu pin, ghi nhận thời điểm pin/unpin và operation giữ pointer.
7. Với async I/O, đối chiếu buffer lifetime với completion/cancellation cuối.
8. Đo conversion/copy/pin cost trước khi tối ưu.
9. Kiểm thử trên đúng architecture, ABI version và runtime triển khai.

## 19. Các nguyên tắc thiết kế an toàn

- **Định nghĩa representation rõ ràng:** kiểu, width, signedness, encoding, byte order, layout và version.
- **Không serialize raw pointer:** dùng offset, handle hoặc schema có thể trao đổi.
- **Validate trước khi cấp phát/đọc:** kiểm tra length, capacity, stride, alignment và overflow.
- **Nêu rõ ownership:** borrow, copy, retain hay transfer; ai release và khi nào.
- **Khớp allocator:** giải phóng qua đúng API/allocator đã cấp phát.
- **Pin đúng phạm vi:** chỉ pin khi cần địa chỉ ổn định và unpin sau khi operation không còn dùng pointer.
- **Giữ buffer tới completion:** submit async không kết thúc lifetime của buffer.
- **Không nhầm pin với lock:** pin không ngăn mutation hoặc data race.
- **Không mặc định zero-copy tốt hơn:** đo chi phí và độ phức tạp ownership.
- **Version hóa ABI:** giữ tương thích field, size và semantics đã công bố.
- **Kiểm thử nhiều nền tảng:** kiến trúc, compiler, runtime và filesystem/device có thể khác nhau.

## 20. Những nhầm lẫn thường gặp

**“Cùng một dãy byte luôn có cùng ý nghĩa.”** Không đúng. Cần biết kiểu, encoding, byte order và layout.

**“Có thể ghi nguyên struct ra file để trao đổi lâu dài.”** Không an toàn nếu ABI, padding, pointer hoặc byte order thay đổi.

**“Con trỏ là định danh dữ liệu dùng được ở mọi process.”** Không đúng. Pointer thường chỉ có ý nghĩa trong address space của process sở hữu.

**“Shallow copy tạo dữ liệu hoàn toàn độc lập.”** Không đúng. Pointer/reference bên trong có thể vẫn được chia sẻ.

**“Zero-copy có nghĩa không có copy ở bất kỳ đâu.”** Không nhất thiết. Nó thường chỉ tránh một hoặc một số lần copy cụ thể.

**“Pinning là copy dữ liệu sang vùng cố định.”** Không đúng. Pinning giữ địa chỉ/vị trí ổn định; copy tạo một vùng dữ liệu khác.

**“Object đã pin thì không ai sửa được.”** Không đúng. Pinning không cung cấp mutual exclusion hoặc immutability.

**“Unpin ngay sau khi submit async là an toàn.”** Không đúng nếu kernel/thiết bị/native library vẫn giữ pointer tới buffer.

**“Có thể giải phóng memory bằng allocator bất kỳ.”** Không đúng. Allocator và deallocator phải tuân thủ cùng hợp đồng.

## 21. Tự kiểm tra

**Câu 1.** Vì sao hai thành phần có thể đọc cùng dãy byte thành hai số khác nhau?

**Trả lời:** Chúng có thể dùng byte order, width, signedness hoặc kiểu dữ liệu khác nhau.

**Câu 2.** Vì sao raw struct không phải định dạng trao đổi portable?

**Trả lời:** Layout, padding, alignment, kích thước field và pointer có thể phụ thuộc ABI/compiler/architecture.

**Câu 3.** Shallow copy khác deep copy thế nào?

**Trả lời:** Shallow copy sao chép field trực tiếp nhưng có thể giữ pointer/reference chung; deep copy tạo bản sao cho dữ liệu được tham chiếu theo quy tắc xác định.

**Câu 4.** Khi nào pinning hữu ích?

**Trả lời:** Khi thành phần native hoặc thiết bị cần địa chỉ ổn định trong lúc runtime có thể di chuyển object, chẳng hạn managed heap có compacting GC.

**Câu 5.** Pinning có bảo vệ dữ liệu khỏi bị thread khác sửa không?

**Trả lời:** Không. Nó chỉ giữ vị trí ổn định; vẫn cần ownership, immutability hoặc cơ chế đồng bộ.

**Câu 6.** Vì sao buffer dùng cho async I/O phải sống tới completion?

**Trả lời:** Vì kernel, thiết bị hoặc thư viện có thể tiếp tục truy cập buffer sau khi hàm submit trả về.

**Câu 7.** Vì sao zero-copy có thể chậm hơn copy?

**Trả lời:** Chi phí quản lý ownership, synchronization, reference counting và cache contention có thể lớn hơn chi phí copy, nhất là với payload nhỏ.

**Câu 8.** Ai nên giải phóng bộ nhớ do thư viện native cấp phát?

**Trả lời:** Theo hợp đồng ABI, thường là chính thư viện qua hàm release/destroy tương ứng hoặc allocator callback đã thống nhất.

**Ghi nhớ:** Dữ liệu qua ranh giới ABI cần hợp đồng rõ về representation, layout, encoding, alignment, length và ownership. Marshalling chuyển dữ liệu sang biểu diễn mà bên nhận hiểu; copy tạo vùng độc lập; share/zero-copy giảm copy nhưng đòi hỏi lifetime và đồng bộ chặt; pinning giữ địa chỉ ổn định khi native code hoặc thiết bị cần pointer lâu hơn một lời gọi. Pinning không thay thế lock, không ngăn mutation và phải được giữ tới completion cuối của operation. Chọn cách truyền dữ liệu dựa trên ABI, ownership và số liệu đo, trong runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
