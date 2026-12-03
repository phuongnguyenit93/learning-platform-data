# Kiểm tra bộ nhớ, kiểm tra biên và kiểm tra kiểu nếu có hỗ trợ

## Mục tiêu học tập

Trong chương **Bảo mật và cô lập** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Hiểu memory safety và phân biệt lỗi truy cập không hợp lệ theo không gian với lỗi dùng tài nguyên sau khi hết lifetime.
2. Biết vai trò của bounds checking khi truy cập mảng, slice, buffer và vùng nhớ.
3. Phân biệt kiểm tra kiểu ở compile time, runtime và các phép ép kiểu không có xác thực.
4. Nhận biết những nơi cần kiểm tra dữ liệu và handle trước khi sử dụng, đặc biệt ở ranh giới tin cậy.
5. Hiểu giới hạn của guard page, stack canary, sanitizer và cơ chế bảo vệ của hệ điều hành.
6. Tránh lỗi integer overflow, TOCTOU, use-after-free và kiểm tra không nhất quán trong môi trường đồng thời.
7. Thiết kế cách xử lý an toàn khi kiểm tra thất bại.
8. Biết cách kiểm thử và quan sát memory/bounds/type violations trong quá trình phát triển.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Khả năng kiểm tra phụ thuộc compiler, runtime, hệ điều hành, kiến trúc phần cứng và thư viện. Có môi trường tự động kiểm tra một số điều kiện; có môi trường yêu cầu lập trình viên kiểm tra tường minh; cũng có trường hợp chỉ phát hiện được lỗi bằng công cụ chẩn đoán hoặc khi vi phạm xảy ra.

## 1. Vì sao cần kiểm tra bộ nhớ, biên và kiểu?

Chương trình thường nhận dữ liệu từ nhiều nguồn: người dùng, file, mạng, thiết bị, message queue, thư viện hoặc một thành phần khác trong cùng process. Trước khi sử dụng, chương trình cần xác định dữ liệu và vùng nhớ có hợp lệ trong ngữ cảnh hiện tại hay không.

Ba nhóm kiểm tra liên quan:

- **Memory checks:** xác định thao tác có truy cập vùng nhớ hợp lệ và còn lifetime hay không.
- **Bounds checks:** xác định chỉ số, offset và độ dài nằm trong phạm vi được phép.
- **Type checks:** xác định giá trị hoặc object có đúng kiểu/shape mà thao tác yêu cầu hay không.

Các kiểm tra này giúp ngăn hoặc phát hiện lỗi như:

- Đọc/ghi vượt giới hạn buffer.
- Truy cập vùng nhớ chưa được cấp phát hoặc đã được giải phóng.
- Dùng object qua pointer/handle sai kiểu.
- Diễn giải dữ liệu không đúng layout.
- Dùng offset hoặc length bị tính sai.
- Nhận dữ liệu không đúng định dạng rồi chuyển thành thao tác nguy hiểm.

~~~mermaid
flowchart TD
    A["Dữ liệu / handle / vùng nhớ"] --> B["Kiểm tra kiểu và cấu trúc"]
    B --> C["Kiểm tra biên và kích thước"]
    C --> D["Kiểm tra lifetime và quyền truy cập"]
    D --> E["Thực hiện thao tác"]
    B -->|Không hợp lệ| X["Từ chối / báo lỗi"]
    C -->|Không hợp lệ| X
    D -->|Không hợp lệ| X
~~~

Không phải hệ thống nào cũng thực hiện đủ ba lớp kiểm tra tự động. Cần biết lớp nào được compiler/runtime bảo đảm, lớp nào phải do ứng dụng thực hiện và lớp nào chỉ được công cụ chẩn đoán phát hiện.

## 2. Memory safety là gì?

**Memory safety (an toàn bộ nhớ)** là tập hợp các bảo đảm giúp chương trình chỉ truy cập bộ nhớ theo cách hợp lệ đối với vùng nhớ, quyền truy cập và lifetime của đối tượng.

Có thể chia thành hai chiều quan trọng:

### Spatial safety — an toàn theo không gian

Thao tác phải nằm trong vùng nhớ được phép:

- Chỉ số mảng nằm trong phạm vi.
- Offset và length không vượt buffer.
- Pointer arithmetic không tạo địa chỉ ngoài đối tượng hợp lệ.
- Không ghi tràn sang vùng nhớ lân cận.

### Temporal safety — an toàn theo thời gian

Đối tượng phải còn tồn tại và hợp lệ tại thời điểm truy cập:

- Không dùng pointer sau khi free.
- Không dùng handle sau khi close.
- Không truy cập object đã destroy.
- Không dùng buffer sau khi callback hoặc I/O đã kết thúc lifetime được quy định.
- Không truy cập dữ liệu đồng thời với lúc một thread khác giải phóng nó.

Một chương trình có thể kiểm tra index rất tốt nhưng vẫn có use-after-free. Ngược lại, pointer còn trỏ tới vùng nhớ đang được cấp phát nhưng có thể truy cập sai offset. Spatial và temporal safety cần được xem xét riêng.

## 3. Không phải mọi lỗi bộ nhớ đều gây crash ngay

Một thao tác truy cập sai có thể:

- Làm process bị access violation hoặc segmentation fault.
- Ghi đè dữ liệu khác trong cùng address space.
- Làm hỏng metadata của allocator.
- Thay đổi control data hoặc trạng thái bảo mật.
- Chỉ gây lỗi ở một request sau đó.
- Không biểu hiện rõ trong lần chạy thử nhưng xuất hiện dưới tải hoặc trên kiến trúc khác.

Hệ điều hành thường bảo vệ ranh giới giữa các process bằng virtual address space và quyền trang nhớ. Điều đó không có nghĩa mọi object bên trong một process đều được cách ly với nhau. Một buffer overflow có thể ghi vào vùng nhớ khác mà process hiện tại được phép truy cập.

Vì vậy, “không crash” không phải bằng chứng rằng thao tác truy cập bộ nhớ là hợp lệ.

## 4. Kiểm tra biên (bounds checking)

**Bounds checking** xác minh chỉ số hoặc vùng truy cập nằm trong giới hạn được phép.

Với mảng có length phần tử, chỉ số hợp lệ thường là:

\[
0 \leq index < length
\]

Ví dụ:

~~~text
if index < 0 or index >= length:
    return OUT_OF_RANGE

value = array[index]
~~~

Với buffer có capacity byte, một thao tác đọc count byte bắt đầu tại offset cần bảo đảm:

\[
0 \leq offset \leq capacity
\]

\[
0 \leq count \leq capacity - offset
\]

Kiểm tra theo dạng count không vượt capacity trừ offset, sau khi xác nhận offset không vượt capacity, giúp tránh phép cộng offset cộng count bị integer overflow trước khi so sánh.

### Index hợp lệ không đồng nghĩa dữ liệu hợp lệ

Bounds check chỉ xác minh vị trí nằm trong vùng đã khai báo. Nó không xác minh:

- Nội dung tại vị trí đó có đúng định dạng không.
- Giá trị có nằm trong miền nghiệp vụ không.
- Dữ liệu có còn thuộc object đúng không.
- Buffer có còn lifetime hay đã bị thay đổi đồng thời không.

Cần kết hợp kiểm tra cấu trúc, kiểu và lifetime khi phù hợp.

## 5. Bounds check cho string và buffer

Chuỗi và buffer có nhiều biểu diễn khác nhau:

- Chuỗi kết thúc bằng ký tự NUL.
- Chuỗi có length lưu riêng.
- Slice chứa pointer và length.
- Buffer có capacity và số byte hiện đang sử dụng.
- Packet có header mô tả payload length.

Không được giả định mọi chuỗi đều có NUL terminator hoặc mọi buffer đều có length đáng tin cậy.

### NUL-terminated string

Với chuỗi kết thúc bằng NUL, thao tác tìm ký tự kết thúc phải nằm trong vùng nhớ hợp lệ. Nếu không có NUL trong vùng được phép, một hàm quét chuỗi có thể tiếp tục đọc ra ngoài buffer.

### Length-prefixed buffer

Nếu header nói payload dài 1.000 byte nhưng packet thực nhận chỉ có 100 byte, chương trình cần từ chối hoặc xử lý packet thiếu theo giao thức. Không dùng length từ input làm căn cứ truy cập trước khi xác minh nó phù hợp với số byte thực có.

### Capacity và length

Phân biệt:

- **Capacity:** số byte tối đa vùng buffer có thể chứa.
- **Length:** số byte hiện có ý nghĩa hoặc đã được ghi.

Đọc dữ liệu thường phải nằm trong length; ghi dữ liệu phải nằm trong capacity và cập nhật length theo hợp đồng.

## 6. Tránh integer overflow trong phép tính biên

Kiểm tra biên có thể sai nếu chính phép tính dùng để kiểm tra bị tràn số.

Ví dụ không an toàn:

~~~text
end = offset + count
if end <= capacity:
    access(buffer[offset : end])
~~~

Nếu offset cộng count overflow, end có thể nhỏ hơn giá trị thực mong muốn và điều kiện vẫn đúng.

Một cách kiểm tra an toàn hơn:

~~~text
if offset > capacity:
    reject

if count > capacity - offset:
    reject

access(buffer[offset : offset + count])
~~~

Với số nguyên có dấu, cần kiểm tra cả giá trị âm. Với số nguyên không dấu, giá trị âm có thể bị chuyển thành số rất lớn khi ép kiểu. Không dùng cast để biến một giá trị không hợp lệ thành một giá trị trông có vẻ hợp lệ.

### Kiểm tra trước khi cấp phát

Nếu kích thước được tính từ input, ví dụ element_count nhân element_size, cần kiểm tra phép nhân không overflow trước khi cấp phát. Nếu không, chương trình có thể cấp phát ít byte hơn dự kiến rồi ghi theo số phần tử ban đầu.

## 7. Kiểm tra kiểu (type checking)

**Type checking** xác minh một giá trị hoặc object phù hợp với kiểu mà thao tác yêu cầu.

Kiểm tra kiểu có thể bao gồm:

- Giá trị có phải số nguyên, chuỗi, boolean hoặc object không.
- Object có đúng class/interface hoặc runtime type không.
- Dữ liệu có đủ field và đúng kiểu field không.
- Pointer/handle có đại diện cho loại object mà API mong đợi không.
- Giá trị enum có thuộc tập trạng thái được hỗ trợ không.

Kiểm tra kiểu giúp ngăn việc diễn giải dữ liệu theo cấu trúc sai. Tuy nhiên, đúng kiểu không bảo đảm giá trị hợp lệ về nghiệp vụ hoặc an toàn về lifetime.

Ví dụ, một giá trị có kiểu integer vẫn có thể âm, quá lớn hoặc nằm ngoài giới hạn mà API cho phép.

## 8. Kiểm tra kiểu ở compile time và runtime

| Loại kiểm tra | Thời điểm | Ví dụ khái quát | Giới hạn |
| --- | --- | --- | --- |
| **Static/compile-time type check** | Trước khi chương trình chạy | Compiler kiểm tra kiểu tham số và kiểu trả về | Không xác minh mọi dữ liệu bên ngoài hoặc mọi lỗi runtime |
| **Runtime type check** | Khi chương trình đang chạy | Kiểm tra object thuộc type/interface phù hợp | Có chi phí và phụ thuộc metadata/runtime |
| **Schema/shape validation** | Khi nhận dữ liệu | Kiểm tra field, kiểu field và cấu trúc message | Cần kiểm tra miền giá trị và giới hạn kích thước riêng |
| **Explicit handle validation** | Trước khi dùng resource | Kiểm tra handle/state/generation | Không thay thế đồng bộ lifetime với thread khác |

Ngôn ngữ có hệ kiểu tĩnh vẫn cần kiểm tra dữ liệu từ file, mạng, FFI hoặc vùng nhớ không đáng tin cậy. Ngôn ngữ có runtime type checking vẫn có thể gặp pointer sai, object đã hết lifetime hoặc dữ liệu đúng kiểu nhưng sai miền giá trị.

## 9. Ép kiểu không phải là xác minh kiểu

Một phép cast có thể chỉ thay đổi cách compiler diễn giải bit hoặc cách một giá trị được xem trong biểu thức. Nó không nhất thiết kiểm tra object thực tế có đúng kiểu hay không.

Ví dụ khái niệm:

~~~text
raw_pointer = receive_external_pointer()
typed_pointer = cast_to_expected_type(raw_pointer)
use(typed_pointer)
~~~

Nếu raw pointer không trỏ tới object có layout và lifetime phù hợp, cast không làm nó trở nên hợp lệ.

### Downcast và runtime type metadata

Một số runtime hỗ trợ kiểm tra kiểu khi chuyển từ kiểu tổng quát sang kiểu cụ thể (downcast). Nếu runtime xác minh object thực sự thuộc kiểu đích, phép chuyển có thể thất bại an toàn theo semantics của nền tảng.

Một số ngôn ngữ hoặc ABI không cung cấp kiểm tra như vậy cho mọi loại pointer. Khi đó cần tag, discriminator, type descriptor hoặc hợp đồng rõ ràng giữa hai bên.

Không tự diễn giải byte tùy ý thành object chỉ vì kích thước của chúng bằng nhau.

## 10. Type confusion và diễn giải dữ liệu sai

**Type confusion** xảy ra khi dữ liệu hoặc object bị sử dụng như một kiểu khác với kiểu thực tế hoặc kiểu mà hợp đồng cho phép.

Ví dụ:

- Đọc một vùng byte theo struct có layout khác.
- Dùng handle của file như handle của socket.
- Nhầm object của phiên bản API này với object của phiên bản khác.
- Tin một tag/type field do input cung cấp mà không xác minh payload tương ứng.
- Trộn object được tạo bởi hai runtime/allocator không tương thích.

Hậu quả có thể là đọc sai field, truy cập offset sai, gọi function pointer không phù hợp hoặc bỏ qua kiểm tra bảo mật.

### Tagged data

Với dữ liệu có nhiều biến thể, cần một discriminator/tag và payload tương ứng:

~~~text
message:
    type = "TEXT"
    payload = ...
~~~

Trước khi diễn giải payload:

1. Xác thực tag thuộc tập được hỗ trợ.
2. Kiểm tra độ dài tối thiểu/tối đa.
3. Kiểm tra layout và phiên bản schema.
4. Kiểm tra field bắt buộc.
5. Chỉ sau đó mới truy cập field theo kiểu đã xác nhận.

Không chỉ tin tag mà không xác minh payload; cả hai phải nhất quán.

## 11. Kiểm tra ở ranh giới tin cậy

Ranh giới tin cậy là nơi dữ liệu hoặc handle đi từ thành phần có mức tin cậy này sang thành phần khác.

Ví dụ:

- Network packet đi vào process.
- File do người dùng cung cấp.
- Message từ queue hoặc webhook.
- IPC giữa hai process.
- Plugin hoặc thư viện bên thứ ba.
- Dữ liệu trả về từ thiết bị.
- FFI giữa các runtime hoặc ngôn ngữ.
- Shared memory do process khác ghi.

Ở ranh giới này, cần kiểm tra:

- Tổng kích thước input.
- Length và offset.
- Encoding và định dạng.
- Kiểu/tag/version.
- Số lượng phần tử và độ sâu cấu trúc lồng nhau.
- Quyền truy cập và trạng thái handle.
- Giá trị có nằm trong miền nghiệp vụ không.

### Validate một lần ở biên, nhưng vẫn bảo vệ invariant nội bộ

Không cần lặp lại mọi phép kiểm tra tốn kém ở mọi hàm nếu dữ liệu đã được chuyển thành kiểu/structure hợp lệ và bất biến được bảo đảm. Nhưng mỗi API vẫn cần giữ invariant của chính nó, đặc biệt khi nhận raw pointer, handle, index hoặc state có thể thay đổi đồng thời.

Một pattern hữu ích là parse input không tin cậy thành cấu trúc đã xác thực, sau đó các tầng bên trong chỉ nhận cấu trúc có invariant rõ ràng.

## 12. Memory-safe runtime và kiểm tra tường minh

Một số ngôn ngữ/runtime cung cấp tự động:

- Bounds checking cho array/slice.
- Kiểm tra kiểu động.
- Quản lý lifetime hoặc ownership.
- Garbage collection.
- Kiểm tra null hoặc trạng thái object.
- Kiểm tra cast ở runtime.

Các cơ chế này có thể ngăn một số lỗi phổ biến, nhưng không đồng nghĩa toàn bộ chương trình an toàn tuyệt đối.

Giới hạn có thể còn lại:

- Native code hoặc unsafe block vượt qua cơ chế bảo vệ.
- FFI truyền pointer và length không khớp.
- Logic nghiệp vụ dùng index sai dù index vẫn nằm trong buffer.
- Race condition làm resource bị đóng giữa lúc kiểm tra và sử dụng.
- Dữ liệu hợp lệ về kiểu nhưng vượt quota hoặc gây cạn memory.
- Runtime bug, native extension hoặc device driver có lỗi riêng.

Với môi trường không tự bounds-check, lập trình viên phải xác minh trước khi truy cập. Với môi trường có checks tự động, cần hiểu phạm vi mà runtime thực sự bảo đảm.

## 13. Pointer lifetime và use-after-free

Bounds checking không tự chứng minh pointer còn hợp lệ. Một pointer có thể nằm trong địa chỉ từng thuộc object, nhưng object đã bị giải phóng hoặc vùng nhớ đã được tái sử dụng.

~~~text
pointer = allocate(size)
release(pointer)

// Không còn hợp lệ:
read(pointer)
~~~

Các cách giảm rủi ro:

- Quản lý ownership rõ.
- Dùng reference/handle có lifetime được theo dõi.
- Không giữ borrowed pointer quá thời hạn.
- Đồng bộ release với thread và callback đang dùng.
- Invalidate handle sau khi release.
- Dùng sanitizer hoặc memory checker trong quá trình phát triển.

### Double free

Nếu cùng một vùng nhớ được release hai lần, allocator có thể phát hiện và dừng process, hoặc metadata quản lý heap bị hỏng. Không giả định gọi free lần hai sẽ an toàn.

Một owner rõ ràng và một đường release duy nhất giúp tránh lỗi này. Với shared ownership, dùng cơ chế reference/lifetime phù hợp thay vì để nhiều nơi tự free cùng pointer.

## 14. Guard page và bảo vệ ở mức hệ thống

Hệ điều hành quản lý quyền truy cập theo trang nhớ (memory page). Một trang có thể được đặt quyền không đọc/ghi/thực thi. Truy cập vi phạm có thể tạo fault và được hệ thống báo cho process.

**Guard page** là trang nhớ được đặt quyền bảo vệ để phát hiện một số truy cập vượt vùng hoặc chạm tới ranh giới được bảo vệ.

Ứng dụng và runtime có thể dùng guard page để:

- Phát hiện stack overflow trong một số cấu hình.
- Đặt vùng bảo vệ cạnh allocation hoặc mapping.
- Tạo vùng không truy cập giữa các vùng nhớ.
- Phát hiện truy cập vượt qua một ranh giới trang.

### Guard page có giới hạn

Guard page không tự kiểm tra mọi chỉ số. Nếu truy cập sai vẫn nằm trong một trang được map và có quyền, phần cứng có thể không tạo fault. Lỗi vượt biên nhỏ cũng có thể chưa chạm tới guard page.

Vì vậy guard page là lớp phát hiện bổ sung, không thay thế bounds check ở cấp object/buffer.

## 15. Stack canary và các cơ chế phát hiện ghi tràn

**Stack canary** là giá trị kiểm tra được đặt trong stack frame hoặc vùng liên quan để phát hiện một số kiểu ghi tràn làm thay đổi dữ liệu bảo vệ trước khi hàm kết thúc.

Nếu giá trị canary bị thay đổi, chương trình có thể phát hiện stack corruption và dừng thay vì tiếp tục với trạng thái không đáng tin cậy.

Các cơ chế liên quan:

- Stack protector/canary.
- Guard page quanh stack.
- Address space layout randomization (ASLR).
- Non-executable memory hoặc DEP/NX.
- Control-flow protection theo nền tảng.

Các cơ chế này làm khó hoặc phát hiện một số lớp lỗi khai thác, nhưng không chứng minh mọi truy cập bộ nhớ đều hợp lệ. Ví dụ, canary không phát hiện mọi out-of-bounds read hoặc mọi ghi tràn trên heap.

## 16. Sanitizer và công cụ kiểm tra bộ nhớ

Trong quá trình phát triển, có thể bật instrumentation để phát hiện lỗi khi chương trình chạy.

Một số nhóm công cụ:

| Công cụ/cơ chế | Lỗi thường nhắm tới | Giới hạn |
| --- | --- | --- |
| **Address sanitizer** | Một số out-of-bounds, use-after-free và lỗi truy cập memory | Cần build/runtime hỗ trợ; overhead; không phát hiện mọi lỗi |
| **Memory sanitizer** | Một số lần dùng giá trị chưa khởi tạo | Cần instrument phù hợp và có thể bị giới hạn ở thư viện chưa instrument |
| **Undefined-behavior sanitizer** | Một số hành vi không xác định như signed overflow hoặc alignment sai | Chỉ phát hiện nhóm lỗi được instrument |
| **Thread sanitizer** | Data race giữa các thread | Có overhead và giới hạn tương thích |
| **Valgrind-like memory tools** | Một số invalid access, leak và uninitialized use | Có thể chậm đáng kể và phụ thuộc nền tảng |
| **Static analyzer** | Đường code có khả năng sai trước khi chạy | Phụ thuộc mô hình và khả năng phân tích; có false positive/negative |

Sanitizer thường phục vụ kiểm thử và chẩn đoán. Không nên giả định một binary production không có instrumentation vẫn có cùng khả năng phát hiện lỗi. Cũng không nên coi việc một lần chạy không báo lỗi là chứng minh chương trình không có lỗi.

## 17. Alignment và layout

Một số kiểu dữ liệu yêu cầu địa chỉ phải được căn chỉnh theo alignment nhất định. Truy cập object qua địa chỉ không được căn chỉnh có thể:

- Fault trên một số kiến trúc.
- Chạy chậm hoặc cần nhiều thao tác hơn.
- Vi phạm quy tắc của compiler/ABI.
- Gây hành vi không xác định trong một số môi trường.

Khi đọc dữ liệu nhị phân từ file hoặc network, không nên mặc định byte buffer đã được căn chỉnh để reinterpret thành struct bất kỳ.

Các cách xử lý:

- Dùng parser đọc field theo offset và endian được định nghĩa.
- Copy dữ liệu vào object có alignment phù hợp.
- Dùng API load/store an toàn theo nền tảng.
- Xác minh layout và alignment khi ABI yêu cầu.

### Padding và struct layout

Compiler có thể thêm padding giữa các field. Hai phía dùng compiler, ABI hoặc packing option khác nhau có thể hiểu layout struct khác nhau.

Không serialize raw struct trực tiếp qua network hoặc file lâu dài trừ khi định dạng và layout đã được chuẩn hóa rõ ràng.

## 18. Null, invalid handle và trạng thái object

Null check chỉ kiểm tra một giá trị pointer có bằng null hay không. Nó không chứng minh pointer khác null là hợp lệ.

Một handle cũng có thể:

- Chưa được khởi tạo.
- Đã đóng.
- Được tạo cho một loại resource khác.
- Hết quyền hoặc hết lease.
- Thuộc context đã destroy.
- Bị tái sử dụng cho resource mới.

Nên dùng state machine hoặc wrapper có type/generation để quản lý handle phức tạp:

~~~text
EMPTY -> OPEN -> CLOSING -> CLOSED
             \-> FAILED
~~~

API phải xác định operation nào được phép ở từng state. Một phép kiểm tra null không thể thay thế kiểm tra trạng thái và lifetime.

## 19. TOCTOU: trạng thái có thể đổi sau khi kiểm tra

**TOCTOU (time-of-check to time-of-use)** là lỗi xảy ra khi điều kiện được kiểm tra tại một thời điểm nhưng thay đổi trước lúc sử dụng.

Ví dụ:

1. Thread A kiểm tra handle đang OPEN.
2. Thread B đóng handle.
3. Thread A dùng handle.

Kiểm tra ở bước 1 không bảo đảm handle vẫn OPEN ở bước 3.

Một ví dụ khác là kiểm tra quyền hoặc trạng thái file rồi mở file theo đường dẫn; file có thể bị thay thế giữa lúc kiểm tra và lúc mở.

### Cách giảm TOCTOU

- Dùng thao tác nguyên tử kết hợp kiểm tra và sử dụng nếu API hỗ trợ.
- Giữ lock hoặc lease trong toàn bộ khoảng cần bảo đảm.
- Dùng handle đã mở thay vì kiểm tra đường dẫn rồi mở lại.
- Kiểm tra generation/version khi state có thể thay đổi.
- Thiết kế owner duy nhất điều phối close hoặc mutation.
- Không tách một invariant thành hai thao tác không được đồng bộ.

Không phải mọi TOCTOU đều giải quyết bằng mutex trong process; với file, database hoặc dịch vụ từ xa có thể cần primitive nguyên tử của hệ thống đó.

## 20. Kiểm tra dữ liệu và kiểm tra quyền là hai việc khác nhau

Một dữ liệu có thể:

- Đúng kiểu.
- Nằm trong bounds.
- Có encoding hợp lệ.

Nhưng người gửi vẫn có thể không có quyền yêu cầu thao tác đó.

Ngược lại, một người dùng có quyền hợp lệ vẫn có thể gửi dữ liệu sai định dạng.

Do đó, cần phân biệt:

- **Input validation:** dữ liệu có đúng cấu trúc và miền giá trị không?
- **Memory/bounds safety:** truy cập có nằm trong vùng hợp lệ và lifetime còn hiệu lực không?
- **Authorization:** caller có quyền thực hiện thao tác không?
- **Business validation:** trạng thái nghiệp vụ có cho phép thao tác không?

Không dùng một lớp kiểm tra thay thế các lớp còn lại.

## 21. Fail-safe khi kiểm tra thất bại

Khi bounds, memory hoặc type check thất bại, chương trình cần dừng thao tác không hợp lệ và giữ trạng thái nhất quán.

Các nguyên tắc:

- Không tiếp tục dùng dữ liệu chưa xác thực.
- Không truy cập thêm buffer để “thử xem có dữ liệu không”.
- Trả lỗi có kiểu hoặc mã rõ ràng.
- Không để output một phần bị coi là kết quả hoàn chỉnh.
- Cleanup tài nguyên đã acquire trước đó.
- Ghi nhận thông tin chẩn đoán cần thiết nhưng không log dữ liệu nhạy cảm.
- Không tiếp tục với giá trị mặc định tùy tiện nếu điều đó có thể làm thay đổi ý nghĩa bảo mật.

Ví dụ:

~~~text
if payload_length > MAX_PAYLOAD:
    return INPUT_TOO_LARGE

if payload_length > available_bytes:
    return TRUNCATED_INPUT

if message_type not in supported_types:
    return UNSUPPORTED_TYPE

parse_and_process(payload)
~~~

Việc từ chối input sai phải được thực hiện trước khi parser truy cập payload theo length không đáng tin cậy.

## 22. FFI và ranh giới native code

FFI (foreign function interface) cho phép một runtime gọi code được viết hoặc biên dịch theo môi trường khác. Đây là nơi nhiều bảo đảm của một runtime có thể không còn tự động áp dụng.

Ví dụ:

- Runtime managed truyền pointer tới native library.
- Native library nhận buffer và length.
- Driver trả về handle hoặc pointer.
- Plugin dùng ABI khác với host.
- Shared memory được một process khác cập nhật.

Trước khi gọi qua FFI, cần xác định:

- Pointer có thể null không?
- Length được tính theo byte hay phần tử?
- Ai sở hữu buffer?
- Lifetime kéo dài tới khi hàm trả về hay tới completion callback?
- Kiểu dữ liệu và alignment có tương thích không?
- Có thể có concurrent mutation không?
- Error/exception có được phép đi qua ranh giới không?

Không giả định runtime managed sẽ tự bounds-check một vùng nhớ native mà nó không quản lý.

## 23. Memory isolation giữa process và trong cùng process

Hệ điều hành thường dùng virtual memory và page permissions để cô lập address space giữa process. Một process thường không thể tùy ý đọc/ghi bộ nhớ private của process khác nếu không có quyền và API đặc biệt.

Nhưng bên trong một process:

- Các thread thường chia sẻ cùng address space.
- Các module có thể truy cập vùng nhớ mà process được phép.
- Một lỗi pointer có thể ảnh hưởng dữ liệu của module khác.
- Plugin không tự có address space riêng chỉ vì nó là thư viện động.

Nếu cần ranh giới tin cậy mạnh giữa các thành phần, có thể cần process isolation, sandbox, capability hoặc cơ chế bảo vệ phần cứng/hệ điều hành. Bounds checking trong một process không thay thế isolation giữa các thành phần có mức tin cậy khác nhau.

## 24. Kiểm tra trong debug, test và production

Mức kiểm tra phù hợp có thể khác nhau theo môi trường:

| Môi trường | Cách kiểm tra thường dùng |
| --- | --- |
| Development | Assertions, sanitizers, static analysis, debug metadata, bounds/type checks |
| Test/CI | Fuzzing, property-based tests, sanitizer builds, malformed input, concurrency tests |
| Staging | Instrumentation gần production, workload đại diện, kiểm tra resource limits |
| Production | Runtime checks theo hợp đồng, input validation, crash/telemetry, memory protection của OS và giám sát lỗi |

Không nên loại bỏ một kiểm tra bảo mật chỉ vì nó có chi phí mà chưa đo. Nếu cần tối ưu, hãy xác định kiểm tra nào trùng lặp, invariant nào đã được bảo đảm và liệu có thể thay bằng cơ chế an toàn hiệu quả hơn.

Assertions nội bộ có thể bị tắt trong release build tùy compiler/configuration. Không dùng assertion làm cơ chế duy nhất để xác thực input không tin cậy hoặc kiểm tra quyền.

## 25. Kiểm thử bounds và type checks

Các trường hợp nên kiểm tra:

- Index âm.
- Index bằng length.
- Index lớn hơn length.
- Buffer rỗng.
- Offset bằng capacity với count bằng 0.
- Offset lớn hơn capacity.
- Count vượt phần còn lại.
- Integer overflow khi tính offset, length hoặc allocation size.
- String không có terminator trong vùng được phép.
- Payload khai báo dài hơn số byte thực nhận.
- Type tag không được hỗ trợ.
- Field thiếu hoặc có kiểu sai.
- Cast/downcast thất bại.
- Handle null, stale, closed hoặc sai loại.
- Object bị giải phóng đồng thời với operation.
- Callback tới muộn sau khi context hết lifetime.

### Fuzzing

Fuzzing cung cấp nhiều input khác nhau, bao gồm input méo hoặc biên, để tìm parser crash, out-of-bounds, integer overflow và state inconsistency.

Fuzz target nên:

- Có giới hạn memory và thời gian.
- Không thực hiện side effect ngoài kiểm soát.
- Khởi tạo và cleanup state ổn định giữa các lần chạy.
- Ghi lại seed/input tái hiện lỗi.
- Được chạy cùng sanitizer khi nền tảng hỗ trợ.

Fuzzing không thay thế kiểm thử logic và authorization; nó chủ yếu giúp khám phá input khiến chương trình đi vào đường xử lý bất thường.

## 26. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| “Pointer khác null là pointer hợp lệ.” | Pointer có thể dangling, stale, sai alignment hoặc trỏ tới object sai lifetime |
| “Mảng có khai báo size nên mọi truy cập đều an toàn.” | Index và phép tính offset vẫn cần nằm trong bounds |
| “Ép kiểu thành công nghĩa là object đúng kiểu.” | Cast có thể chỉ thay cách diễn giải; cần runtime validation hoặc hợp đồng |
| “Ngôn ngữ có type system thì không cần validate input.” | Dữ liệu ngoài vẫn cần parse, kiểm tra schema, length và miền giá trị |
| “Guard page bắt mọi buffer overflow.” | Chỉ phát hiện một số truy cập chạm vùng được bảo vệ |
| “Stack canary bảo vệ mọi loại memory.” | Nó nhắm tới một số kiểu stack corruption |
| “Sanitizer không báo lỗi nghĩa là không có lỗi.” | Công cụ chỉ phát hiện một tập lỗi trong đường chạy được quan sát |
| “Bounds check xong thì không có race.” | State hoặc lifetime có thể đổi sau khi kiểm tra |
| “OS cô lập process nên các module trong process cũng cô lập.” | Thread và module thường chia sẻ address space |
| “Kiểm tra input là đủ bảo mật.” | Còn authorization, lifetime, concurrency và business invariants |

## 27. Ví dụ thực tế

### Ví dụ A — Packet có length không hợp lệ

Một packet khai báo payload dài 4 KB nhưng dữ liệu thực nhận chỉ có 80 byte. Parser phải xác minh length không vượt số byte có thật trước khi đọc field. Nếu không, nó có thể đọc ra ngoài packet buffer.

### Ví dụ B — Index tính từ input

Một request cung cấp offset và count. Chương trình kiểm tra offset cộng count không vượt capacity nhưng phép cộng có thể overflow. Cần kiểm tra offset trước, rồi xác minh count không vượt capacity trừ offset.

### Ví dụ C — Pointer đã hết lifetime

Một callback giữ pointer tới request context. Request kết thúc và context được giải phóng, nhưng callback vẫn chạy. Bounds check có thể thấy offset nằm trong kích thước cũ, nhưng pointer vẫn không còn hợp lệ. Cần quản lý lifetime và chờ callback completion.

### Ví dụ D — Cast handle sai loại

Một API nhận generic handle. Caller truyền handle của file vào hàm yêu cầu socket. Nếu chỉ cast kiểu mà không xác minh loại handle, code có thể gọi thao tác sai trên resource. Dùng typed wrapper, tag hoặc handle table có type/generation.

### Ví dụ E — TOCTOU khi đóng tài nguyên

Thread A kiểm tra socket còn mở. Thread B đóng socket trước khi A gửi dữ liệu. Kiểm tra ban đầu không còn đủ; hai thao tác cần được đồng bộ hoặc chuyển quyền quản lý socket cho một owner duy nhất.

### Ví dụ F — Native extension

Một runtime tự quản lý kiểm tra bounds cho array của nó, nhưng native extension nhận raw pointer và length. Extension phải tự xác minh length, alignment, lifetime và ownership theo ABI; runtime không thể tự bảo vệ mọi truy cập native.

## 28. Nguyên tắc thực hành

1. **Kiểm tra ở ranh giới tin cậy:** xác minh length, offset, type, schema và miền giá trị trước khi sử dụng.
2. **Phân biệt spatial và temporal safety:** bounds đúng không chứng minh object còn lifetime.
3. **Kiểm tra phép tính trước khi truy cập:** tránh overflow trong offset, count và allocation size.
4. **Không coi cast là validation:** dùng type metadata, tag hoặc API xác minh phù hợp.
5. **Phân biệt length và capacity:** chỉ đọc dữ liệu hiện có, chỉ ghi trong vùng có thể chứa.
6. **Giữ invariant qua concurrency:** kiểm tra và sử dụng phải được đồng bộ nếu state có thể đổi.
7. **Quản lý pointer/handle lifetime:** không dùng sau free, close, destroy hoặc hết lease.
8. **Dùng cơ chế runtime/OS như lớp bổ sung:** bounds check, guard page, canary và memory protection có phạm vi khác nhau.
9. **Bật sanitizer và static analysis trong phát triển:** kiểm tra nhiều đường chạy và input biên.
10. **Xử lý lỗi fail-safe:** từ chối thao tác sai và cleanup phần tài nguyên đã acquire.
11. **Xem xét FFI như ranh giới riêng:** xác định ABI, layout, alignment, ownership và lifetime.
12. **Không dựa vào stack/process isolation sai chỗ:** module trong cùng process thường chia sẻ address space.
13. **Kiểm thử malformed input và race:** fuzzing, boundary tests và concurrency tests.
14. **Đo trước khi giảm checks:** tối ưu không được phá invariant an toàn đã công bố.

## 29. Bài tập tự kiểm tra

**Câu 1.** Spatial safety và temporal safety khác nhau thế nào?

**Gợi ý trả lời:** Spatial safety bảo đảm truy cập nằm trong vùng hợp lệ; temporal safety bảo đảm object còn tồn tại và hợp lệ tại thời điểm truy cập.

**Câu 2.** Vì sao kiểm tra offset cộng count không vượt capacity có thể không an toàn?

**Gợi ý trả lời:** Phép cộng có thể integer overflow trước khi so sánh; kiểm tra offset trước rồi so count với capacity trừ offset.

**Câu 3.** Bounds check có xác minh dữ liệu đúng kiểu không?

**Gợi ý trả lời:** Không. Nó kiểm tra phạm vi truy cập; type/schema validation là lớp riêng.

**Câu 4.** Vì sao cast một pointer không làm pointer trở nên hợp lệ?

**Gợi ý trả lời:** Cast có thể chỉ thay cách diễn giải; nó không chứng minh pointer trỏ tới object đúng kiểu, alignment hoặc lifetime.

**Câu 5.** Guard page có phát hiện mọi out-of-bounds access không?

**Gợi ý trả lời:** Không. Truy cập sai vẫn có thể nằm trong trang đã map và có quyền.

**Câu 6.** Vì sao sanitizer không chứng minh chương trình hoàn toàn không có lỗi khi không báo gì?

**Gợi ý trả lời:** Nó chỉ instrument và phát hiện một số nhóm lỗi trong những đường chạy được kiểm tra.

**Câu 7.** TOCTOU có thể xảy ra thế nào với handle?

**Gợi ý trả lời:** Handle hợp lệ lúc kiểm tra nhưng thread khác đóng hoặc thay đổi nó trước khi thao tác sử dụng diễn ra.

**Câu 8.** Vì sao FFI cần kiểm tra ownership và lifetime riêng?

**Gợi ý trả lời:** Native code có thể nằm ngoài cơ chế quản lý memory của runtime gọi; hai phía phải thống nhất pointer, length, layout và thời gian sử dụng.

**Câu 9.** Kiểm tra kiểu có thay thế kiểm tra quyền truy cập không?

**Gợi ý trả lời:** Không. Dữ liệu đúng kiểu vẫn có thể đến từ caller không có quyền; authorization là một lớp riêng.

## 30. Ghi nhớ

Kiểm tra bộ nhớ, biên và kiểu giúp chương trình xác minh vùng truy cập, kích thước và cách diễn giải dữ liệu trước khi sử dụng. **Bounds checking bảo vệ spatial safety; quản lý ownership và lifetime bảo vệ temporal safety; type checking xác minh cấu trúc/loại giá trị.** Ba lớp có liên quan nhưng không thay thế nhau.

Kiểm tra cần đặc biệt chặt ở ranh giới mạng, file, IPC, plugin và FFI. Hãy kiểm tra phép tính offset/length trước khi truy cập, tránh integer overflow và TOCTOU, đồng thời giữ tài nguyên sống trong suốt thao tác. Guard page, stack canary, OS memory protection và sanitizer là các lớp hỗ trợ với phạm vi riêng, không phải bảo đảm tuyệt đối. Khi kiểm tra thất bại, từ chối thao tác, giữ trạng thái nhất quán và cleanup an toàn.
