# ABI là hợp đồng nhị phân giữa các thành phần thực thi

Một chương trình thường được ghép từ nhiều thành phần: executable, thư viện dùng chung, plugin, module mở rộng, runtime, driver hoặc thành phần do một nhóm khác phát triển. Các thành phần có thể được biên dịch riêng, dùng công cụ khác nhau hoặc được cập nhật ở những thời điểm khác nhau. Để chúng gọi lẫn nhau và trao đổi dữ liệu đúng, chúng phải thống nhất cách biểu diễn lời gọi và dữ liệu ở cấp nhị phân. Hợp đồng đó được gọi là **Application Binary Interface (ABI)**.

ABI quy định những chi tiết mà mã đã biên dịch cần thống nhất khi tương tác: cách truyền tham số, trả kết quả, bố trí dữ liệu trong bộ nhớ, tên symbol, cách tìm và liên kết hàm, quy tắc quản lý tài nguyên và một số quy ước về lỗi hoặc unwind. Nếu hai thành phần không tuân thủ cùng ABI, chúng có thể biên dịch thành công riêng rẽ nhưng vẫn gọi sai hàm, đọc sai dữ liệu, hỏng stack hoặc không tải được module.

Trong module **RUNTIME_FUNDAMENTALS**, ABI được xem là hợp đồng nhị phân của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. C ABI, C++ ABI, system-call ABI hoặc ABI của một nền tảng là các ví dụ cụ thể; chúng minh họa những lựa chọn khác nhau của hợp đồng, không giới hạn khái niệm ABI vào một ngôn ngữ.

## 1. ABI là gì?

### 1.1. Hợp đồng ở ranh giới nhị phân

**ABI** mô tả cách các thành phần đã được biên dịch tương tác khi chạy. Nó trả lời các câu hỏi như:

- Hàm được gọi bằng cách nào?
- Tham số được đặt trong register, stack hay vùng nhớ nào?
- Kết quả được trả về ở đâu và theo định dạng nào?
- Kiểu dữ liệu có kích thước, alignment và layout ra sao?
- Tên hàm được biểu diễn thành symbol nào trong binary?
- Thành phần khác tìm và liên kết đến symbol đó như thế nào?
- Ai sở hữu vùng nhớ hoặc handle được truyền qua ranh giới?
- Lỗi, exception hoặc trạng thái unwind được truyền qua ranh giới ra sao?

~~~text
Component A đã biên dịch
        │
        │ lời gọi + dữ liệu nhị phân
        ▼
================ ABI boundary ================
        │
        ▼
Component B đã biên dịch

Cả hai phải hiểu cùng quy ước tại ranh giới.
~~~

ABI không chỉ là danh sách tên hàm. Nó còn bao gồm biểu diễn và quy tắc mà caller và callee phải cùng hiểu để một lời gọi có ý nghĩa.

### 1.2. ABI xuất hiện ở nhiều ranh giới

ABI có thể được dùng giữa:

- Executable và thư viện dùng chung.
- Hai thư viện được biên dịch độc lập.
- Ứng dụng và plugin.
- Runtime và module native.
- Tiến trình người dùng và kernel qua system-call interface.
- Hai thành phần trong một hệ thống nhúng.
- Hai module được tải động trong cùng một tiến trình.

Không phải mọi ranh giới phần mềm đều là ABI. Giao tiếp qua HTTP hoặc message broker thường là giao thức ở mức thông điệp; nó có thể dùng định dạng dữ liệu ổn định nhưng không nhất thiết chia sẻ calling convention hay layout bộ nhớ trực tiếp.

### 1.3. ABI là điều kiện để binary tương tác được

Giả sử thư viện cung cấp hàm nhận hai tham số và trả một cấu trúc. Nếu caller nghĩ tham số thứ nhất nằm trong register A, nhưng callee chờ nó ở stack, callee sẽ đọc nhầm dữ liệu. Nếu caller nghĩ cấu trúc trả về được ghi vào buffer do caller cấp nhưng callee lại trả qua register, hai bên sẽ diễn giải sai kết quả.

Hai thành phần có thể cùng có tên hàm và cùng ý định nghiệp vụ, nhưng vẫn không tương thích nếu quy ước nhị phân khác nhau.

## 2. Phân biệt ABI, API, protocol và ISA

### 2.1. API: hợp đồng ở mức sử dụng

**API (Application Programming Interface)** mô tả cách một thành phần được sử dụng ở mức lập trình: tên thao tác, tham số, kiểu dữ liệu nhìn thấy, điều kiện đầu vào, kết quả và lỗi.

API thường là điều mà người viết mã nguồn nhìn thấy. Một API có thể được giữ nguyên trong khi ABI thay đổi do compiler, platform hoặc cấu hình build.

### 2.2. ABI: hợp đồng ở mức nhị phân

ABI mô tả cách lời gọi và dữ liệu được biểu diễn trong binary. Nó bao gồm những chi tiết mà caller/callee đã biên dịch cần thống nhất, kể cả khi mã nguồn không trực tiếp thể hiện các chi tiết đó.

~~~text
Source code
   │ dùng
   ▼
API contract
   │ compiler/runtime biến đổi thành
   ▼
Binary call + data layout
   │ tuân theo
   ▼
ABI contract
~~~

### 2.3. Protocol: hợp đồng trao đổi thông điệp

**Protocol** quy định cách các bên trao đổi thông điệp, framing, encoding, thứ tự, xác nhận, timeout và lỗi. Protocol thường dùng ở ranh giới tiến trình, máy hoặc dịch vụ.

Protocol có thể tồn tại độc lập với ABI của từng tiến trình. Client trên kiến trúc này và server trên kiến trúc khác vẫn có thể giao tiếp nếu cùng hiểu protocol, dù ABI nội bộ của chúng khác nhau.

### 2.4. ISA: tập lệnh của bộ xử lý

**Instruction Set Architecture (ISA)** quy định tập lệnh, register kiến trúc và các hành vi máy mà phần mềm được phép dựa vào khi chạy trên bộ xử lý. ABI thường dựa trên ISA nhưng không đồng nghĩa với ISA.

Ví dụ, cùng một ISA có thể có nhiều ABI khác nhau về calling convention hoặc quy tắc liên kết. Ngược lại, một protocol có thể kết nối các máy dùng ISA hoàn toàn khác nhau.

### 2.5. Bảng so sánh

| Khái niệm | Câu hỏi chính | Phạm vi điển hình |
|---|---|---|
| API | Mã nguồn sử dụng thành phần bằng cách nào? | Interface lập trình |
| ABI | Binary gọi và trao đổi dữ liệu bằng cách nào? | Ranh giới giữa thành phần đã biên dịch |
| Protocol | Các bên trao đổi message theo quy tắc nào? | Ranh giới giao tiếp, thường qua tiến trình/mạng |
| ISA | CPU hiểu và thực thi những instruction nào? | Phần cứng và mã máy |

Một hệ thống có thể giữ API ổn định nhưng phá ABI; giữ ABI nội bộ nhưng thay đổi protocol; hoặc chạy cùng protocol trên nhiều ISA và ABI khác nhau.

## 3. Những thành phần thường có trong ABI

ABI của một nền tảng hoặc hệ sinh thái có thể định nghĩa nhiều nhóm quy tắc:

1. Calling convention: truyền tham số, kết quả và quy tắc caller/callee.
2. Register và stack usage: register được dùng, bảo toàn hoặc làm thay đổi.
3. Data representation: kích thước, alignment, byte order và layout.
4. Symbol naming: tên symbol, mangling và visibility.
5. Linking/loading: symbol resolution, relocation và module loading.
6. Runtime support: thread-local storage, exception/unwind hoặc metadata cần thiết.
7. Resource ownership: lifetime và quy tắc giải phóng đối tượng qua boundary.
8. Error boundary: mã lỗi, exception hoặc cơ chế báo lỗi được phép truyền.
9. Platform assumptions: kiến trúc, hệ điều hành, object format và phiên bản.

Không phải ABI nào cũng quy định mọi chi tiết ở mức giống nhau. Cần xác định ABI cụ thể đang được dùng và phạm vi cam kết của nó.

## 4. Calling convention

### 4.1. Calling convention là gì?

**Calling convention** là quy tắc xác định caller và callee phối hợp khi gọi hàm. Nó thường quy định:

- Tham số được truyền qua register, stack hoặc vùng nhớ.
- Tham số nào được đặt ở vị trí nào.
- Giá trị trả về được đặt ở đâu.
- Register nào caller phải tự bảo toàn.
- Register nào callee phải giữ nguyên.
- Stack được căn chỉnh như thế nào.
- Ai chịu trách nhiệm dọn phần stack dành cho tham số.
- Cách truyền tham số phức tạp hoặc cấu trúc lớn.

### 4.2. Caller và callee

- **Caller** là thành phần thực hiện lời gọi.
- **Callee** là thành phần được gọi.

Hai bên phải thống nhất cùng calling convention. Nếu caller và callee dùng quy tắc khác nhau, tham số có thể bị đọc sai, register bị phá hoặc stack bị lệch.

~~~text
Caller
  │
  ├─ chuẩn bị tham số theo convention
  ├─ thiết lập stack/register
  └─ chuyển điều khiển
          │
          ▼
       Callee
  ├─ đọc tham số đúng vị trí
  ├─ thực hiện công việc
  ├─ tuân thủ quy tắc bảo toàn register
  └─ đặt kết quả theo convention
          │
          ▼
Caller tiếp tục
~~~

### 4.3. Truyền tham số qua register

Một số tham số có thể được đặt trong register theo thứ tự do ABI quy định. Điều này giảm thao tác truy cập stack và thường hiệu quả cho các lời gọi phổ biến.

Nhưng số lượng và loại register được dùng phụ thuộc ABI, ISA và kiểu tham số. Nếu hết register dành cho tham số, các giá trị còn lại có thể được đặt trên stack hoặc trong vùng nhớ theo quy tắc.

### 4.4. Truyền tham số qua stack

Tham số có thể được đặt trong stack frame hoặc vùng nhớ được caller chuẩn bị. ABI quy định thứ tự, alignment và vị trí mà callee phải đọc.

Stack frame còn có thể chứa:

- Return address hoặc thông tin điều khiển.
- Saved registers.
- Local variables.
- Spill slots.
- Metadata phục vụ debug hoặc unwind.

Chi tiết cụ thể phụ thuộc convention và kiến trúc.

### 4.5. Giá trị trả về

Giá trị trả về có thể được đặt trong một hoặc nhiều register. Cấu trúc lớn có thể được trả qua vùng nhớ do caller cấp, thông qua một hidden parameter hoặc một cơ chế khác.

Vì vậy, kiểu trả về là một phần của ABI. Thay đổi từ scalar sang structure, thay layout của structure hoặc thay cách trả về có thể làm binary caller cũ không còn tương thích.

### 4.6. Caller-saved và callee-saved registers

Một convention thường chia register thành hai nhóm:

- **Caller-saved:** caller phải lưu giá trị nếu cần dùng sau lời gọi; callee có thể thay đổi.
- **Callee-saved:** callee phải khôi phục giá trị trước khi trả về nếu đã thay đổi.

Nếu một bên hiểu sai nhóm register, dữ liệu sống qua lời gọi có thể bị ghi đè. Đây là lỗi có thể rất khó chẩn đoán vì chỉ xuất hiện khi compiler hoặc tối ưu hóa dùng register theo cách khác.

### 4.7. Stack alignment

ABI có thể yêu cầu stack pointer phải được căn chỉnh theo một boundary nhất định tại điểm gọi hoặc tại entry của hàm. Một callee có thể dùng lệnh hoặc thao tác bộ nhớ giả định alignment đó.

Nếu caller vi phạm yêu cầu, lỗi có thể xuất hiện dưới dạng crash, dữ liệu sai hoặc lỗi chỉ xảy ra trên một số CPU/build.

### 4.8. Variadic functions và tham số tùy biến

Một số ABI định nghĩa riêng cách truyền hàm nhận số lượng tham số thay đổi. Caller và callee phải thống nhất quy tắc phân loại tham số, metadata và cách truy cập chúng.

Không nên giả định một hàm variadic có thể nhận mọi kiểu dữ liệu tùy ý mà không có quy ước. Nếu kiểu thực tế và cách callee đọc không khớp, kết quả có thể không hợp lệ.

## 5. Data representation và layout

### 5.1. Kiểu dữ liệu phải có biểu diễn thống nhất

Khi một thành phần truyền dữ liệu qua ABI, hai bên cần thống nhất:

- Kích thước kiểu.
- Alignment.
- Signedness hoặc cách biểu diễn giá trị.
- Byte order.
- Layout của cấu trúc.
- Quy tắc padding.
- Biểu diễn pointer và handle.
- Cách biểu diễn enum, boolean và giá trị đặc biệt.

Tên kiểu giống nhau không đảm bảo biểu diễn giống nhau giữa mọi ABI.

### 5.2. Kích thước kiểu dữ liệu

Kích thước một kiểu có thể phụ thuộc nền tảng hoặc ABI. Ví dụ, một kiểu số nguyên có kích thước theo word của máy ở ABI này nhưng có kích thước cố định ở ABI khác.

Nếu hai thành phần bất đồng về kích thước, chúng có thể đọc thiếu byte, đọc thừa byte hoặc diễn giải nhầm các trường phía sau.

Đối với dữ liệu trao đổi lâu dài hoặc qua mạng, định dạng có kích thước cố định thường dễ kiểm soát hơn việc dùng trực tiếp kiểu phụ thuộc nền tảng.

### 5.3. Alignment

**Alignment** là yêu cầu về vị trí bộ nhớ mà một giá trị hoặc đối tượng cần được đặt vào. Một kiểu có thể yêu cầu địa chỉ chia hết cho một số byte nhất định.

Alignment ảnh hưởng:

- Hiệu năng truy cập.
- Cách compiler bố trí field.
- Cách truyền đối tượng qua register/stack.
- Tính hợp lệ của thao tác load/store trên một số kiến trúc.

Hai thành phần phải thống nhất alignment và không được tự ý giả định mọi địa chỉ đều phù hợp với mọi kiểu.

### 5.4. Padding trong cấu trúc

Compiler có thể chèn byte padding giữa các field hoặc ở cuối cấu trúc để đáp ứng alignment. Vì vậy, tổng kích thước structure không nhất thiết bằng tổng kích thước các field.

~~~text
Ví dụ minh họa một record:

Offset 0       1       2       3       4       5       6       7
       [ field A ][ padding ][       field B       ]

Layout thực tế phụ thuộc kiểu, alignment và ABI.
~~~

Nếu một thành phần giả định field B bắt đầu ở offset 1 nhưng thành phần khác đặt nó ở offset 4, việc đọc/ghi sẽ sai.

### 5.5. Thứ tự byte (endianness)

**Endianness** mô tả thứ tự byte của một giá trị nhiều byte trong bộ nhớ hoặc định dạng biểu diễn. Các ABI và định dạng có thể quy định little-endian, big-endian hoặc một quy tắc cụ thể khác.

Không nên sao chép trực tiếp cấu trúc trong bộ nhớ sang tệp hoặc mạng rồi giả định mọi máy sẽ diễn giải giống nhau. Dữ liệu trao đổi cần định nghĩa byte order rõ ràng.

### 5.6. Enum và boolean

ABI cần quy tắc cho kích thước và biểu diễn enum/boolean. Nếu hai bên chọn kích thước khác nhau, các trường sau có thể lệch offset. Nếu một bên chấp nhận nhiều giá trị boolean hơn hợp đồng bên kia, dữ liệu có thể được diễn giải khác.

Ở boundary ổn định, nên dùng biểu diễn được định nghĩa rõ thay vì dựa vào mặc định của compiler không được công bố.

### 5.7. Pointer và kích thước địa chỉ

Pointer thường mang ý nghĩa trong không gian địa chỉ của một tiến trình. Kích thước và cách biểu diễn phụ thuộc kiến trúc/ABI. Không thể lấy pointer trong tiến trình này rồi dùng như địa chỉ hợp lệ ở tiến trình khác.

Pointer cũng không phải định dạng lưu trữ bền vững. Không ghi pointer thô vào tệp hoặc gửi qua mạng để sử dụng lại ở một lần chạy khác.

### 5.8. Không dùng raw memory layout làm wire format

Một structure trong bộ nhớ có thể chứa padding, pointer, enum phụ thuộc ABI hoặc giá trị nội bộ. Nếu ghi trực tiếp các byte của structure ra mạng/tệp, định dạng sẽ phụ thuộc build và nền tảng.

Wire format cần schema hoặc encoding tường minh: field ID, length, byte order, version, validation và quy tắc tương thích.

## 6. Symbol naming, mangling và visibility

### 6.1. Symbol là gì?

Binary có thể chứa symbol để định danh hàm, biến hoặc đối tượng mà linker/loader cần tìm. Symbol giúp các object file và thư viện tham chiếu đến nhau.

### 6.2. Name mangling

Một số hệ sinh thái biến tên hàm hoặc tên thành phần thành symbol name chứa thêm thông tin như namespace, kiểu tham số hoặc overload. Quá trình này thường được gọi là **name mangling**.

Hai compiler hoặc hai phiên bản ABI có thể tạo symbol name khác nhau cho cùng một ý định ở mức mã nguồn. Khi đó, linker có thể không tìm được symbol hoặc tìm nhầm interface.

### 6.3. C linkage và tên symbol ổn định

Một số ABI cung cấp cách khai báo symbol với quy tắc tên đơn giản hoặc ổn định hơn, thường được dùng làm boundary giữa các hệ sinh thái. C ABI là ví dụ phổ biến, nhưng vẫn phụ thuộc platform, compiler target và calling convention cụ thể.

Không nên kết luận rằng chỉ cần dùng C linkage là mọi kiểu dữ liệu, ownership, exception và version đều tự tương thích. Boundary vẫn phải dùng kiểu và quy tắc được ABI hỗ trợ.

### 6.4. Symbol visibility

Một binary có thể chứa symbol nội bộ và symbol được export. Visibility quyết định symbol nào có thể được module khác tìm thấy khi link hoặc load động.

Export quá nhiều symbol làm tăng nguy cơ xung đột tên và khiến implementation nội bộ trở thành phụ thuộc ngoài ý muốn. Một ABI được quản lý tốt thường chỉ công bố tập symbol cần thiết.

### 6.5. Symbol versioning

Một số hệ thống hỗ trợ gắn version vào symbol hoặc dùng version script/metadata để quản lý nhiều phiên bản interface. Điều này có thể giúp thư viện duy trì tương thích với caller cũ trong khi cung cấp interface mới.

Symbol versioning không tự bảo đảm semantics nghiệp vụ tương thích; nó chỉ là một phần của chiến lược quản lý binary interface.

## 7. Linking, loading và relocation

### 7.1. Linking

**Linking** kết hợp các object file hoặc tham chiếu symbol để tạo executable hoặc thư viện. Linker cần biết symbol được định nghĩa ở đâu và cách xử lý các tham chiếu.

Linking có thể diễn ra:

- **Static linking:** mã hoặc dữ liệu thư viện được đưa vào binary khi build.
- **Dynamic linking:** binary tham chiếu thư viện được nạp và liên kết khi chạy hoặc theo cơ chế loader.

### 7.2. Loading

**Loader** đưa executable hoặc module vào không gian địa chỉ, thiết lập các vùng nhớ và chuẩn bị module để thực thi. Khi dùng thư viện động, loader có thể cần tìm thư viện, kiểm tra định dạng, giải quyết symbol và khởi tạo trạng thái runtime.

### 7.3. Relocation

Binary có thể chứa tham chiếu đến địa chỉ hoặc symbol chưa biết vị trí cuối cùng lúc build. **Relocation** điều chỉnh các tham chiếu đó khi linker hoặc loader biết vị trí phù hợp.

Nếu binary, object format, kiến trúc hoặc quy ước relocation không khớp, module có thể không link hoặc load được.

### 7.4. ABI và object file format

ABI của một nền tảng thường liên quan đến định dạng object/executable, quy ước symbol và cách loader xử lý module. Object file format mô tả cấu trúc file; ABI mô tả cách các thành phần tương tác. Chúng liên quan chặt chẽ nhưng không phải cùng một khái niệm.

### 7.5. Static linking không xóa mọi vấn đề tương thích

Static linking giảm phụ thuộc vào thư viện động ở thời điểm chạy, nhưng binary vẫn phải phù hợp ISA, OS interface, runtime support và các thư viện khác. Một binary đã link tĩnh không tự chạy trên mọi hệ điều hành hoặc kiến trúc.

## 8. Ownership và lifetime qua ABI boundary

### 8.1. Ai cấp phát và ai giải phóng?

Khi một thành phần trả pointer hoặc handle cho thành phần khác, cần xác định:

- Ai cấp phát tài nguyên?
- Ai sở hữu tài nguyên sau lời gọi?
- Ai được phép giải phóng?
- Tài nguyên sống đến khi nào?
- Có được giữ tham chiếu sau khi hàm trả về không?
- Có thể chuyển ownership hay chỉ cho mượn tạm thời?

Nếu caller giải phóng bằng allocator khác với allocator đã cấp phát, hoặc giải phóng hai lần, chương trình có thể crash hoặc hỏng heap.

### 8.2. Không truyền ownership ngầm

Một pointer có thể là:

- Borrowed pointer: chỉ được dùng trong thời hạn được quy định.
- Owned pointer: bên nhận chịu trách nhiệm giải phóng theo hợp đồng.
- Shared reference: nhiều bên cùng giữ nhưng có cơ chế quản lý lifetime.
- Opaque handle: giá trị chỉ được chuyển lại cho API tương ứng, không được diễn giải nội bộ.

ABI cần tài liệu hóa ý nghĩa này. Kiểu dữ liệu ở mức nhị phân thường không đủ để tự nói lên ownership.

### 8.3. Allocator boundary

Hai module có thể dùng allocator khác nhau, heap khác nhau hoặc runtime khác nhau. Việc cấp phát ở module A rồi giải phóng ở module B chỉ an toàn nếu ABI quy định rõ allocator tương thích hoặc có hàm giải phóng do module sở hữu cung cấp.

Một mẫu thường dùng là:

~~~text
Module A:
  object = create_object()
  return opaque_handle

Module B:
  use_handle(handle)
  release_object(handle)   // gọi lại API của A
~~~

Thành phần tạo tài nguyên cung cấp thao tác hủy để bảo đảm giải phóng trong đúng miền quản lý.

### 8.4. String và buffer

Chuỗi truyền qua ABI cần quy định:

- Encoding.
- Có null terminator hay không.
- Độ dài tính theo byte hay ký tự.
- Ai cấp phát và giải phóng.
- Buffer có thể bị thay đổi không.
- Tham chiếu có hợp lệ sau khi hàm trả về không.

Với buffer nhị phân, cần truyền độ dài rõ ràng và kiểm tra giới hạn. Không nên suy ra kích thước từ terminator nếu dữ liệu có thể chứa byte zero.

### 8.5. Callback và lifetime

Nếu module A đăng ký callback do module B cung cấp, ABI cần quy định:

- Callback có thể được gọi trên thread nào.
- Callback có thể chạy đồng bộ trong lúc đăng ký hay chỉ chạy sau.
- Callback có thể được gọi nhiều lần không.
- Ai giữ context pointer.
- Cách hủy đăng ký.
- Điều gì xảy ra nếu module bị unload khi callback còn pending.

Thiếu quy tắc lifetime có thể dẫn đến callback gọi vào code đã unload hoặc context đã giải phóng.

## 9. Exception, error và stack unwinding

### 9.1. Exception không tự tương thích qua mọi ABI

Exception mechanism có thể phụ thuộc compiler, runtime, metadata và quy ước unwind. Hai module dùng runtime hoặc exception ABI khác nhau không nhất thiết có thể ném và bắt exception xuyên qua boundary an toàn.

Một ABI có thể định nghĩa cách unwind stack, nhưng không có nghĩa mọi exception type đều tương thích giữa mọi compiler.

### 9.2. Stack unwinding

Khi một lỗi dạng exception được truyền ngược qua stack, runtime có thể cần:

- Xác định frame hiện tại.
- Tìm metadata unwind.
- Khôi phục register và stack state.
- Chạy cleanup/destructor theo quy tắc.
- Tìm handler phù hợp.

Nếu metadata hoặc calling convention không khớp, quá trình unwind có thể thất bại hoặc gây hỏng trạng thái.

### 9.3. Error code là boundary đơn giản hơn trong nhiều trường hợp

Một ABI ổn định có thể dùng mã lỗi, status value hoặc result structure có layout được quy định. Cách này tránh phụ thuộc vào việc exception có thể đi qua boundary hay không.

Ví dụ khái niệm:

~~~text
status = perform_operation(input, output)

if status == SUCCESS:
    consume(output)
else:
    handle_status(status)
~~~

Nếu dùng result structure, cần quy định version, kích thước, ownership của output và cách biểu diễn lỗi.

### 9.4. Không để exception vượt qua boundary không được hỗ trợ

Nếu contract không cho phép exception đi qua ABI boundary, thành phần cần bắt lỗi ở phía mình và chuyển thành error code hoặc error object theo giao thức đã định nghĩa.

Điều này đặc biệt quan trọng khi tương tác giữa runtime, compiler hoặc ngôn ngữ khác nhau.

## 10. Runtime support và trạng thái ẩn

### 10.1. ABI có thể cần runtime metadata

Một số tính năng cần dữ liệu phụ trợ khi chạy:

- Exception/unwind metadata.
- Thread-local storage (TLS).
- Type information hoặc runtime type metadata.
- Vtable hoặc dispatch table.
- Initialization/finalization hooks.
- Stack protector hoặc security metadata.
- Module registration.

Nếu thành phần được build với giả định runtime support khác, việc load hoặc gọi có thể thất bại dù symbol chính tồn tại.

### 10.2. Thread-local storage

TLS cho phép mỗi thread có một bản trạng thái riêng. ABI và loader/runtime cần phối hợp để cấp phát, khởi tạo và thu hồi vùng TLS của module.

Nếu module được load động sau khi thread đã tồn tại, runtime cần hỗ trợ cách cập nhật TLS theo hợp đồng. Không nên giả định mọi loader đều hỗ trợ mọi kiểu TLS động.

### 10.3. Global initialization và finalization

Một module có thể cần chạy hàm khởi tạo trước khi dùng và hàm kết thúc khi unload hoặc process exit. Thứ tự giữa nhiều module có thể phụ thuộc loader/runtime và cần được quy định.

Nếu module sử dụng một global object trước khi nó được khởi tạo, hoặc unload khi thành phần khác vẫn tham chiếu, có thể xảy ra lỗi lifetime.

### 10.4. Vtable và runtime type metadata

Trong một số hệ sinh thái, đối tượng đa hình có dispatch table hoặc metadata do compiler/runtime tạo. Layout và quy tắc của các cấu trúc này có thể phụ thuộc ABI.

Không nên tự giả định vtable layout là giao diện ổn định giữa compiler hoặc phiên bản khác nhau nếu ABI không cam kết.

## 11. FFI và tương tác giữa các hệ sinh thái

### 11.1. FFI là gì?

**Foreign Function Interface (FFI)** là cơ chế cho phép một thành phần gọi hàm hoặc truy cập dữ liệu được cung cấp bởi hệ sinh thái khác. FFI thường dựa trên một ABI chung hoặc một lớp adapter chuyển đổi giữa hai quy ước.

Ví dụ:

- Runtime cấp cao gọi thư viện native.
- Module native gọi callback do ứng dụng cung cấp.
- Plugin được viết bằng công cụ khác nhưng export một tập hàm theo ABI đã định.
- Ứng dụng gọi system library qua binding.

### 11.2. C ABI thường được dùng làm boundary

C ABI được dùng rộng rãi vì nhiều compiler và runtime có thể cung cấp tương tác với một tập kiểu và quy tắc tương đối đơn giản. Nhưng “dùng C ABI” vẫn cần xác định:

- Platform và architecture.
- Calling convention cụ thể.
- Kiểu số nguyên và kích thước.
- Layout structure.
- Quy tắc symbol/export.
- Ownership và error handling.
- Version của thư viện.

Không nên truyền trực tiếp các kiểu phức tạp phụ thuộc implementation qua boundary chỉ vì hàm được export theo C linkage.

### 11.3. Opaque handle

Một cách thiết kế FFI phổ biến là dùng opaque handle: bên ngoài chỉ giữ một giá trị định danh, không nhìn thấy layout nội bộ.

~~~text
Public ABI:
  create() -> Handle
  operate(Handle, Input) -> Status
  destroy(Handle) -> Status

Private implementation:
  cấu trúc nội bộ có thể thay đổi
~~~

Opaque handle giúp nhà cung cấp thay đổi cấu trúc nội bộ mà không buộc caller biết layout. Caller chỉ được dùng handle qua các hàm đã công bố.

### 11.4. Adapter và marshalling

Khi hai bên dùng biểu diễn khác nhau, một lớp adapter có thể chuyển đổi:

- Kiểu dữ liệu.
- Encoding.
- Error representation.
- Ownership.
- Calling convention.
- Thread/executor context.

Quá trình đóng gói và chuyển đổi dữ liệu thường được gọi là marshalling/unmarshalling. Adapter giúp tách ABI nội bộ khỏi interface công khai nhưng cũng cần kiểm tra kích thước, lifetime và lỗi chuyển đổi.

### 11.5. Boundary càng nhỏ càng dễ ổn định

Một ABI công khai nên hạn chế số kiểu và thao tác cần hỗ trợ. Một tập hàm nhỏ, opaque handle, kiểu có kích thước xác định và error code thường dễ duy trì hơn việc export toàn bộ cấu trúc nội bộ.

## 12. ABI compatibility và versioning

### 12.1. Binary compatibility là gì?

Hai phiên bản thành phần có **binary compatibility** khi binary đã được build theo một phiên bản contract có thể tiếp tục liên kết và chạy đúng với phiên bản còn lại trong phạm vi được hỗ trợ.

Binary compatibility khác source compatibility. Mã nguồn có thể vẫn biên dịch sau khi thay đổi API, nhưng binary cũ có thể không còn gọi đúng interface mới.

### 12.2. Những thay đổi có thể phá ABI

Ví dụ:

- Đổi calling convention.
- Đổi thứ tự hoặc kiểu tham số.
- Đổi kiểu trả về hoặc cách trả về.
- Thay đổi kích thước/layout/alignment của public structure.
- Thay đổi enum representation.
- Đổi tên symbol hoặc visibility.
- Xóa symbol đang được caller dùng.
- Thay đổi ownership hoặc lifetime contract.
- Thay đổi exception/unwind behavior.
- Thay đổi yêu cầu runtime support.

Một số thay đổi có thể không phá ABI nếu interface được thiết kế để che giấu chi tiết nội bộ; nhưng cần kiểm tra theo contract thực tế.

### 12.3. Thay đổi có thể tương thích

Một số chiến lược giúp giữ ABI ổn định:

- Giữ opaque handle thay vì public structure.
- Thêm hàm mới mà không đổi hàm cũ.
- Dùng structure có trường size/version.
- Thêm field theo quy tắc reserved/extension đã định nghĩa.
- Giữ symbol cũ như wrapper tương thích.
- Cung cấp hàm query capability/version.

Không phải mọi kiểu thêm field đều tương thích. Nếu caller và callee bất đồng kích thước hoặc alignment của structure truyền by-value, thay đổi có thể phá ABI.

### 12.4. Versioning rõ ràng

ABI có thể được quản lý bằng:

- Major ABI version.
- Versioned symbol.
- Version field trong handshake hoặc structure.
- Capability negotiation.
- Minimum/maximum supported version.
- SONAME hoặc metadata tương đương tùy nền tảng.

Version chỉ hữu ích khi định nghĩa rõ các thay đổi được phép và chính sách tương thích ngược.

### 12.5. Compatibility matrix

Thư viện hoặc plugin có thể công bố ma trận:

| Caller build | Provider ABI | Kết quả mong đợi |
|---|---|---|
| Build theo ABI v1 | Provider hỗ trợ v1 | Tương thích theo contract |
| Build theo ABI v1 | Provider chỉ hỗ trợ v2 không tương thích | Không load hoặc cần adapter |
| Build theo ABI v2 | Provider hỗ trợ v1 và v2 | Dùng v2 nếu negotiation thành công |
| Build theo ABI v2 | Provider hỗ trợ v1 | Từ chối hoặc fallback theo chính sách |

Không nên để loader đoán tương thích chỉ từ tên file hoặc việc symbol có tồn tại.

## 13. Plugin và dynamic module

### 13.1. Plugin cần ABI ổn định

Ứng dụng thường tải plugin sau khi khởi động. Plugin có thể được build riêng và cập nhật độc lập, vì vậy cần một ABI công khai:

- Entry point để truy vấn version/capability.
- Quy tắc tạo và hủy plugin instance.
- Bảng hàm hoặc symbol được export.
- Quy tắc ownership cho object/handle.
- Error representation.
- Threading và callback rules.
- Shutdown/unload contract.

### 13.2. Version handshake

Trước khi sử dụng plugin, host có thể truy vấn:

1. ABI version.
2. Capability được hỗ trợ.
3. Kích thước và version của interface table.
4. Các feature bắt buộc/tùy chọn.
5. Quy tắc hủy và shutdown.

Nếu không tương thích, host nên từ chối load hoặc dùng adapter tương thích. Không gọi hàm chỉ vì tìm được symbol cùng tên.

### 13.3. Unload an toàn

Không nên unload module khi:

- Thread vẫn đang chạy code của module.
- Callback của module còn nằm trong queue.
- Object do module tạo vẫn được dùng.
- TLS hoặc destructor của module còn cần chạy.
- Function pointer vào module còn được lưu ở nơi khác.

Một giao thức unload an toàn thường ngừng nhận việc mới, drain callback/task, hủy object, giải phóng resource và chỉ sau đó mới unload binary.

### 13.4. ABI không phải sandbox

ABI chỉ định cách các thành phần tương tác nhị phân; nó không cô lập quyền của plugin. Plugin chạy trong cùng tiến trình thường có thể truy cập bộ nhớ và tài nguyên theo quyền của process. Nếu plugin không đáng tin cậy, cần process isolation, sandbox hoặc một IPC protocol có kiểm soát.

## 14. ABI giữa user space và kernel

### 14.1. System-call ABI

Ứng dụng thường yêu cầu kernel thực hiện thao tác như đọc/ghi, tạo process hoặc quản lý bộ nhớ thông qua system call. Ranh giới này có ABI riêng:

- Số hiệu system call.
- Cách truyền tham số.
- Register hoặc vùng nhớ dùng để trao đổi.
- Cách trả kết quả và báo lỗi.
- Quy tắc tương thích theo kiến trúc và hệ điều hành.

### 14.2. Wrapper không thay đổi bản chất boundary

Thư viện hệ thống có thể cung cấp wrapper dễ dùng hơn cho ứng dụng, nhưng cuối cùng vẫn cần tuân thủ system-call ABI khi chuyển yêu cầu xuống kernel.

### 14.3. Kernel ABI và user-space ABI có phạm vi khác nhau

Một số nền tảng có chính sách ổn định cho một phần user-space ABI, trong khi các interface nội bộ khác có thể không được bảo đảm tương tự. Không nên coi mọi symbol hoặc cấu trúc kernel nội bộ là ABI công khai.

### 14.4. Driver và module hệ thống

Driver hoặc kernel module có thể cần khớp phiên bản kernel, cấu trúc dữ liệu và calling convention. Một module build cho kernel khác có thể không load được hoặc gây lỗi nếu interface nội bộ thay đổi.

## 15. ABI và protocol qua process/network boundary

### 15.1. Không truyền pointer trực tiếp qua process

Hai tiến trình có không gian địa chỉ riêng. Pointer trong tiến trình A không phải địa chỉ hợp lệ trong tiến trình B. Khi giao tiếp IPC, cần gửi dữ liệu được serialize hoặc dùng cơ chế chia sẻ bộ nhớ có quy ước offset/handle và đồng bộ.

### 15.2. Shared memory vẫn cần ABI-like layout

Nếu hai tiến trình cùng truy cập một vùng shared memory, chúng phải thống nhất:

- Layout của record.
- Kích thước và alignment.
- Byte order.
- Offset thay vì pointer tuyệt đối nếu địa chỉ mapping có thể khác.
- Version của cấu trúc.
- Atomic operation và memory ordering.
- Ownership và lifetime của vùng nhớ.

Đây là một dạng binary contract giữa các tiến trình, dù không phải calling convention thông thường.

### 15.3. Network protocol cần wire format

Khi dữ liệu đi qua mạng, hai bên thường dùng wire format tường minh thay vì copy layout native. Wire format cần quy định encoding, field length, version, optional field, error và framing.

Protocol có thể tồn tại qua nhiều kiến trúc, OS và ABI vì mỗi bên chuyển đổi từ biểu diễn nội bộ sang wire format.

### 15.4. Không nhầm ABI với serialization

ABI mô tả tương tác nhị phân giữa thành phần trong một môi trường thực thi tương thích. Serialization mô tả cách mã hóa dữ liệu thành biểu diễn có thể lưu hoặc truyền. Chúng có thể chia sẻ một số ý tưởng về layout, nhưng mục tiêu và phạm vi khác nhau.

## 16. Chẩn đoán lỗi ABI

### 16.1. Lỗi link-time

Triệu chứng:

- Undefined symbol.
- Symbol không được export.
- Symbol version không phù hợp.
- Object format hoặc architecture không khớp.
- Thư viện không được tìm thấy.

Hướng kiểm tra:

- Tên symbol sau mangling.
- Visibility/export table.
- Library search path.
- Architecture và object format.
- ABI version và dependency metadata.

### 16.2. Lỗi load-time

Triệu chứng:

- Loader từ chối module.
- Không resolve được dependency.
- Relocation thất bại.
- Thiếu runtime support hoặc symbol version.
- Module khởi tạo thất bại.

Hướng kiểm tra:

- Runtime/OS version.
- Dependency tree.
- Binary metadata.
- Symbol table và relocation.
- Entry point và initialization contract.

### 16.3. Lỗi runtime do mismatch

Triệu chứng có thể gồm:

- Tham số bị đọc sai.
- Giá trị trả về bất thường.
- Stack corruption.
- Crash khi return hoặc unwind.
- Heap corruption khi giải phóng.
- Field trong structure bị lệch.
- Callback gọi vào module đã unload.

Những lỗi này không nhất thiết xuất hiện ngay tại lời gọi sai. Một mismatch có thể làm hỏng trạng thái và chỉ bộc lộ ở thao tác sau.

### 16.4. Không kết luận ABI mismatch chỉ từ crash

Crash có thể đến từ lỗi logic, dữ liệu hỏng, race, use-after-free, resource exhaustion hoặc bug trong runtime. ABI mismatch là một giả thuyết cần bằng chứng:

- Caller và callee được build với ABI target nào?
- Symbol và calling convention có khớp?
- Layout public data có giống?
- Ownership có đúng?
- Compiler/runtime version có tương thích?
- Crash có thay đổi khi thay module hoặc build flags không?

### 16.5. Công cụ hỗ trợ

Tùy nền tảng, có thể dùng:

- Symbol inspection để xem symbol name và visibility.
- Binary/object inspection để xem architecture, sections và metadata.
- Dependency inspection để xem thư viện được nạp.
- ABI diff tool để so sánh symbol và public type layout.
- Debugger và crash dump để xem stack/register.
- Build metadata để xác định compiler, target và flags.

Các công cụ chỉ cung cấp bằng chứng. Kết luận vẫn cần đối chiếu với ABI contract và binary thực tế.

## 17. Ví dụ tổng hợp: host tải plugin

Một ứng dụng host cần tải plugin do bên thứ ba build. Hai thành phần được biên dịch độc lập nhưng phải tương tác trong cùng tiến trình.

### 17.1. Interface công khai

~~~text
Plugin ABI:
  query_interface(requested_version) -> InterfaceInfo
  create(context) -> Handle
  execute(handle, input_buffer, output_buffer) -> Status
  destroy(handle) -> Status
~~~

Interface dùng opaque handle, buffer có length rõ ràng và status code. Host không đọc cấu trúc nội bộ của plugin.

### 17.2. Bắt tay version

Host tải module và tìm entry point. Trước khi gọi các thao tác khác, host hỏi plugin hỗ trợ ABI version và capability nào. Nếu version không phù hợp, host từ chối load hoặc chọn adapter.

### 17.3. Trao đổi dữ liệu

Host cấp buffer và truyền pointer cùng length theo ABI. Plugin chỉ được truy cập trong giới hạn length và thời hạn được quy định. Nếu plugin cần giữ dữ liệu sau khi hàm trả về, nó phải sao chép hoặc có cơ chế ownership được định nghĩa.

### 17.4. Trả lỗi

Plugin trả status code và có thể điền error detail vào output structure có size/version. Exception nội bộ của plugin không vượt qua boundary nếu ABI không hỗ trợ.

### 17.5. Unload

Host ngừng gửi công việc mới, chờ task đang chạy, hủy callback, gọi destroy cho mọi handle, rồi mới unload module. Nếu còn function pointer hoặc callback trỏ vào module, unload có thể gây lỗi khi chúng được gọi sau đó.

Ví dụ cho thấy ABI ổn định không chỉ là chọn một calling convention. Nó còn cần versioning, ownership, error handling và quy trình lifecycle.

## 18. Nguyên tắc thiết kế ABI ổn định

1. **Giữ boundary nhỏ.** Chỉ export thao tác thật sự cần thiết.
2. **Dùng kiểu đơn giản và xác định.** Ưu tiên kiểu có kích thước/biểu diễn rõ.
3. **Ẩn cấu trúc nội bộ.** Dùng opaque handle khi có thể.
4. **Quy định ownership.** Ai cấp phát, ai giải phóng và lifetime đến đâu?
5. **Quy định lỗi.** Error code/result structure thường dễ kiểm soát hơn exception xuyên runtime.
6. **Định nghĩa string/buffer.** Encoding, length, mutability và ownership phải rõ.
7. **Có version và capability negotiation.** Không đoán tương thích từ tên symbol.
8. **Giữ symbol ổn định.** Quản lý export và versioning có chủ đích.
9. **Định nghĩa threading.** Callback chạy ở đâu, có thread-safe không, có thể reenter không?
10. **Có shutdown/unload protocol.** Không unload khi code hoặc dữ liệu còn được sử dụng.
11. **Kiểm thử binary compatibility.** Test caller cũ với provider mới trong ma trận hỗ trợ.
12. **Công bố target.** Ghi rõ OS, architecture, ABI version và toolchain support.

## 19. Checklist khi tích hợp hai binary

Trước khi tích hợp, kiểm tra:

- Cùng architecture và object format được hỗ trợ?
- Cùng ABI target hoặc có adapter tương thích?
- Calling convention của entry point có khớp?
- Kiểu tham số và kết quả có cùng representation?
- Public structure có cùng size, alignment và field layout?
- Symbol có được export đúng tên và version?
- Dynamic dependency có được tìm thấy?
- Ownership và allocator có rõ?
- String, buffer và pointer có lifetime hợp lệ?
- Error/exception có tuân thủ boundary?
- Callback và threading contract có rõ?
- Module có runtime metadata hoặc TLS cần hỗ trợ?
- Shutdown/unload có chờ mọi reference và task?
- Có kiểm thử với đúng binary build trong ma trận hỗ trợ?

## 20. Câu hỏi tự kiểm tra

**Câu 1.** ABI là gì?

**Trả lời:** ABI là hợp đồng nhị phân quy định cách các thành phần đã biên dịch gọi nhau và trao đổi dữ liệu khi chạy.

**Câu 2.** ABI khác API thế nào?

**Trả lời:** API mô tả interface ở mức lập trình/mã nguồn; ABI mô tả quy tắc biểu diễn và tương tác ở mức binary.

**Câu 3.** ABI khác protocol thế nào?

**Trả lời:** ABI thường điều phối lời gọi và dữ liệu nhị phân giữa thành phần trong một môi trường tương thích; protocol định nghĩa message và cách trao đổi giữa các bên, thường qua process hoặc mạng.

**Câu 4.** Calling convention quy định những gì?

**Trả lời:** Cách truyền tham số, trả kết quả, dùng và bảo toàn register, bố trí stack và trách nhiệm caller/callee.

**Câu 5.** Vì sao padding có thể làm ABI mismatch?

**Trả lời:** Nếu hai bên đặt field ở offset khác nhau hoặc bất đồng kích thước structure, một bên sẽ đọc sai dữ liệu do bên kia ghi.

**Câu 6.** Vì sao không nên truyền pointer thô qua mạng hoặc giữa hai process?

**Trả lời:** Pointer chỉ có ý nghĩa trong không gian địa chỉ của tiến trình hiện tại và không phải định dạng dữ liệu bền vững hoặc portable.

**Câu 7.** Name mangling ảnh hưởng linking thế nào?

**Trả lời:** Compiler có thể tạo symbol name khác nhau cho cùng ý định ở mã nguồn; linker cần symbol thực tế khớp với tham chiếu.

**Câu 8.** Vì sao allocator boundary quan trọng?

**Trả lời:** Cấp phát ở một runtime/heap rồi giải phóng bằng allocator không tương thích có thể gây heap corruption hoặc lỗi giải phóng.

**Câu 9.** Vì sao không nên để exception đi qua mọi ABI boundary?

**Trả lời:** Exception và stack unwinding phụ thuộc runtime/compiler metadata và ABI cụ thể; hai bên có thể không tương thích.

**Câu 10.** Opaque handle giúp ổn định ABI ra sao?

**Trả lời:** Caller chỉ giữ handle và thao tác qua hàm công khai, không phụ thuộc layout cấu trúc nội bộ của provider.

**Câu 11.** ABI compatibility khác source compatibility thế nào?

**Trả lời:** Source compatibility nghĩa mã nguồn có thể tiếp tục biên dịch; binary compatibility nghĩa binary đã build có thể tiếp tục liên kết và chạy đúng theo phạm vi hỗ trợ.

**Câu 12.** Vì sao plugin cần shutdown protocol trước khi unload?

**Trả lời:** Thread, callback, object hoặc function pointer có thể vẫn tham chiếu đến code/data trong module. Unload quá sớm khiến tham chiếu trỏ vào vùng đã giải phóng.

## 21. Tóm lược tư duy

ABI là hợp đồng nhị phân giữa các thành phần thực thi. Nó định nghĩa cách gọi hàm, truyền tham số, trả kết quả, bố trí dữ liệu, tìm symbol, liên kết module và quản lý một số trạng thái runtime. ABI khác API, protocol và ISA: mỗi khái niệm giải quyết một ranh giới khác nhau.

Một binary có thể biên dịch và link riêng nhưng vẫn không tương thích nếu calling convention, data layout, symbol, ownership hoặc runtime support khác nhau. Lỗi ABI có thể biểu hiện từ link/load failure đến crash, stack corruption, heap corruption hoặc dữ liệu sai xuất hiện muộn.

Để duy trì tương thích, cần boundary nhỏ, kiểu dữ liệu có biểu diễn rõ, opaque handle, ownership/lifetime tường minh, error contract, versioning và kiểm thử caller/provider theo ma trận hỗ trợ. Với plugin hoặc module động, phải quản lý task, callback và resource trước khi unload. Đây là nền tảng để hiểu ABI là hợp đồng nhị phân giữa các thành phần thực thi trong runtime của chương trình và phần mềm nói chung.
