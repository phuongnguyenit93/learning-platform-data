# Kích thước, căn chỉnh, siêu dữ liệu và chi phí mỗi lần cấp phát

Khi chương trình yêu cầu bộ nhớ, nó thường chỉ nói cần bao nhiêu byte và đôi khi cần căn chỉnh như thế nào. Bộ cấp phát (*allocator*) phải tìm một vùng phù hợp, ghi nhận vùng đó đang được sử dụng, bảo đảm địa chỉ đáp ứng yêu cầu và quản lý việc thu hồi sau này. Vì vậy, **số byte chương trình yêu cầu không nhất thiết bằng số byte allocator phải dành riêng**.

Mỗi lần cấp phát có thể kéo theo chi phí cho metadata, căn chỉnh, làm tròn kích thước, cập nhật cấu trúc quản lý, đồng bộ giữa các luồng và sử dụng cache. Với hàng triệu đối tượng nhỏ, những chi phí tưởng như rất nhỏ trên từng lần cấp phát có thể trở thành phần đáng kể của tổng bộ nhớ và thời gian thực thi.

Trong module **RUNTIME_FUNDAMENTALS**, nội dung này giải thích runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Các ví dụ dùng allocator và vùng nhớ ở mức khái niệm; tên API hay quy tắc cụ thể có thể khác theo hệ điều hành, runtime, kiến trúc và bộ cấp phát.

## 1. Một yêu cầu cấp phát thực sự yêu cầu điều gì?

### 1.1. Kích thước yêu cầu và kích thước thực tế

Khi một thành phần yêu cầu cấp phát, thông tin cơ bản thường gồm:

- **Requested size:** số byte dữ liệu mà bên gọi muốn sử dụng.
- **Alignment requirement:** yêu cầu căn chỉnh địa chỉ bắt đầu của vùng dữ liệu, nếu có.
- **Lifetime expectation:** vùng nhớ cần tồn tại trong bao lâu hoặc được thu hồi ở thời điểm nào, theo quy ước quản lý của ứng dụng.
- **Allocation properties:** một số thuộc tính khác như vùng nhớ có thể chia sẻ, có thể DMA, có cần zero-initialize hoặc thuộc loại bộ nhớ đặc biệt hay không.

Bộ cấp phát phải tìm một khối phù hợp với các điều kiện đó. Khối được quản lý có thể lớn hơn kích thước yêu cầu do metadata, căn chỉnh và quy tắc phân lớp kích thước.

### 1.2. Bốn đại lượng cần phân biệt

| Đại lượng | Ý nghĩa |
|---|---|
| **Requested bytes** | Số byte mà chương trình yêu cầu và dự định sử dụng. |
| **Usable payload / usable size** | Dung lượng payload mà allocator thực tế cho phép bên gọi sử dụng trong khối đã cấp. Có thể lớn hơn requested size do làm tròn. |
| **Allocated block size** | Kích thước khối mà allocator quản lý, có thể bao gồm header, padding, footer hoặc metadata nằm kèm. |
| **Reserved / committed / resident memory** | Các mức bộ nhớ mà allocator hoặc hệ điều hành giữ trước, đã cấp backing/commit hoặc hiện đang cư trú trong RAM. Các đại lượng này không đồng nghĩa nhau. |

Ví dụ, chương trình yêu cầu 13 byte. Allocator có thể dành một block 48 byte, trong đó có phần metadata và padding; hoặc nó có thể lấy một slot 16 byte từ một page lớn đã được dành trước. Hệ điều hành có thể đã cấp cho allocator cả page đó từ trước, nên lần cấp phát 13 byte không nhất thiết tạo thêm một lần yêu cầu bộ nhớ lên hệ điều hành.

### 1.3. Sơ đồ một block có metadata kèm theo

Một thiết kế minh họa có thể đặt metadata ngay trước payload:

~~~text
Block allocator quản lý
┌────────────────┬──────────────────────┬──────────────┐
│ Header         │ Payload              │ Padding /    │
│ size, flags,   │ byte mà bên gọi      │ metadata phụ │
│ trạng thái...  │ được phép sử dụng    │ nếu có       │
└────────────────┴──────────────────────┴──────────────┘
                  ▲
                  Địa chỉ trả về cho bên gọi
~~~

Đây không phải bố cục bắt buộc. Metadata có thể nằm ở cuối block, trong bảng phụ, bitmap, cấu trúc quản lý riêng của page hoặc kết hợp nhiều cách. Điều quan trọng là allocator phải có đủ thông tin để biết block thuộc về đâu, kích thước nào, đang dùng hay rảnh và có thể thu hồi bằng cách nào.

## 2. Căn chỉnh bộ nhớ (alignment)

### 2.1. Căn chỉnh là gì?

**Alignment** là yêu cầu địa chỉ của một vùng dữ liệu phải nằm trên ranh giới chia hết cho một giá trị nhất định. Nếu alignment là 8 byte, địa chỉ bắt đầu có thể là 0x1000, 0x1008, 0x1010... nhưng không phải 0x1003.

Yêu cầu căn chỉnh xuất phát từ nhiều lý do:

- Một số lệnh CPU hoặc kiểu dữ liệu được truy cập hiệu quả hơn khi địa chỉ thẳng hàng.
- Một số kiến trúc yêu cầu căn chỉnh cho một số loại truy cập; truy cập lệch có thể bị từ chối hoặc cần nhiều thao tác.
- SIMD/vector instructions có thể có yêu cầu căn chỉnh cụ thể hoặc đạt hiệu năng tốt hơn khi dữ liệu được căn chỉnh.
- DMA và thiết bị ngoại vi có thể yêu cầu địa chỉ hoặc kích thước theo bội số nhất định.
- Cấu trúc dữ liệu dùng chung giữa các thành phần phải tuân thủ ABI hoặc định dạng nhị phân quy định alignment.

Không phải mọi truy cập lệch đều gây lỗi. Khả năng xử lý phụ thuộc CPU, loại lệnh, vùng nhớ và giao diện thiết bị.

### 2.2. Địa chỉ bắt đầu và kích thước vùng là hai vấn đề riêng

Một vùng nhớ có địa chỉ bắt đầu được căn chỉnh không có nghĩa mọi phần tử bên trong đều tự động có alignment phù hợp. Ngược lại, nếu mỗi phần tử có kích thước không phải bội số alignment, phần tử tiếp theo có thể cần padding.

Ví dụ, một cấu trúc chứa:

~~~text
byte       : 1 byte
integer64  : 8 byte, alignment 8
byte       : 1 byte
~~~

Nếu đặt các trường liên tiếp mà không chèn padding, trường integer64 có thể bắt đầu ở địa chỉ không chia hết cho 8. Runtime hoặc ABI có thể yêu cầu trình biên dịch đặt padding giữa các trường để giữ alignment.

### 2.3. Công thức làm tròn lên theo alignment

Với alignment \(A\) là số dương và giả sử kích thước được làm tròn theo bội số của \(A\), ta có:

\[
\operatorname{align\_up}(n,A)
= \left\lceil \frac{n}{A} \right\rceil \times A
\]

Nếu \(A\) là lũy thừa của hai, một cách tính thường gặp trên số nguyên không dấu là:

~~~text
align_up(n, A) = (n + A - 1) & ~(A - 1)
~~~

Công thức bit trên chỉ đúng khi A là lũy thừa của hai và phép cộng không bị tràn. Khi xử lý kích thước đến từ dữ liệu đầu vào, phải kiểm tra overflow trước khi cộng phần làm tròn.

Ví dụ với alignment 16:

| Kích thước đầu vào | Kích thước sau làm tròn |
|---:|---:|
| 1 byte | 16 byte |
| 13 byte | 16 byte |
| 16 byte | 16 byte |
| 17 byte | 32 byte |
| 31 byte | 32 byte |
| 32 byte | 32 byte |

Phần chênh lệch giữa kích thước được dành và kích thước payload yêu cầu có thể trở thành **internal fragmentation**.

### 2.4. Alignment của payload có thể ảnh hưởng header

Nếu block bắt đầu ở địa chỉ căn chỉnh A nhưng header dài 12 byte, payload nằm ngay sau header có thể không còn căn chỉnh A. Allocator có thể:

- Làm header có kích thước phù hợp.
- Chèn padding giữa header và payload.
- Lưu metadata ở vị trí khác.
- Trả một địa chỉ đã căn chỉnh và lưu offset để tìm metadata khi giải phóng.

Vì vậy, không thể chỉ làm tròn payload size mà bỏ qua vị trí header. Allocator phải bảo đảm **địa chỉ trả về** đáp ứng alignment mà bên gọi yêu cầu.

### 2.5. Căn chỉnh quá mức (over-alignment)

Một số dữ liệu cần alignment lớn hơn mức thông thường, ví dụ vùng vector, buffer cho DMA hoặc cấu trúc chia sẻ với thiết bị. Khi đó allocator có thể phải tìm một vị trí phù hợp trong block lớn hơn và lưu thêm thông tin để thu hồi đúng block gốc.

Over-alignment có thể tăng padding và phân mảnh. Chỉ nên yêu cầu alignment lớn khi có lý do kỹ thuật rõ ràng; căn chỉnh quá mức cho mọi đối tượng nhỏ có thể làm tăng đáng kể lượng bộ nhớ lãng phí.

## 3. Siêu dữ liệu cho mỗi lần cấp phát (allocation metadata)

### 3.1. Vì sao allocator cần metadata?

Bộ cấp phát cần phân biệt các vùng nhớ và quản lý vòng đời của chúng. Metadata có thể ghi nhận:

- Kích thước block hoặc size class.
- Trạng thái đang cấp phát hay đang rảnh.
- Loại allocator, arena hoặc pool sở hữu block.
- Liên kết đến block trước/sau hoặc danh sách block rảnh.
- Alignment hoặc offset cần thiết để tìm block gốc.
- Cờ bảo vệ, checksum, canary hoặc thông tin chẩn đoán.
- Thông tin thống kê, số lần cấp phát hoặc nguồn gọi trong chế độ debug.

Nếu không có metadata hoặc một cơ chế tương đương, allocator khó xác định vùng nào có thể thu hồi, gộp block, tái sử dụng hoặc kiểm tra việc giải phóng sai.

### 3.2. Metadata inline và side metadata

Có hai nhóm cách tổ chức phổ biến:

| Cách tổ chức | Mô tả | Đánh đổi |
|---|---|---|
| **Inline metadata** | Metadata nằm trong hoặc sát block được cấp phát, chẳng hạn header ngay trước payload | Dễ tìm thông tin của block từ địa chỉ payload; làm tăng kích thước block và có thể bị hỏng nếu ghi vượt payload |
| **Side metadata** | Metadata nằm trong cấu trúc riêng, chẳng hạn bitmap hoặc bảng mô tả page/slot | Có thể giảm overhead trên từng block nhỏ; cần phép tra cứu từ địa chỉ về metadata và quản lý cấu trúc phụ |

Một allocator có thể dùng cả hai. Ví dụ, page metadata mô tả size class và trạng thái page, còn bitmap cho biết slot nào đang dùng; một số block lớn lại có header riêng.

### 3.3. Header, footer và boundary tags

Trong allocator quản lý các block kích thước thay đổi, metadata có thể được đặt ở đầu hoặc cuối block:

~~~text
Block A                         Block B
┌──────────┬───────────┬───────┐┌──────────┬───────────┬───────┐
│ Header A │ Payload A │Footer ││ Header B │ Payload B │Footer │
└──────────┴───────────┴───────┘└──────────┴───────────┴───────┘
  size/state                  size/state
~~~

**Boundary tags** là một kỹ thuật lưu thông tin ở ranh giới block để allocator có thể tìm block lân cận và gộp các block rảnh. Khi giải phóng block, allocator có thể kiểm tra block trước/sau có rảnh không rồi hợp nhất chúng để tạo vùng lớn hơn.

Footer không bắt buộc phải có ở mọi block. Một số thiết kế lưu trạng thái block trước trong header kế tiếp hoặc dùng cấu trúc khác để giảm overhead.

### 3.4. Free-list metadata

Khi block được giải phóng, payload của nó không còn thuộc về bên gọi. Allocator có thể dùng một phần vùng đó để lưu con trỏ liên kết trong danh sách block rảnh:

~~~text
Free list
  head
   │
   ▼
┌───────────────┐    ┌───────────────┐    ┌───────────────┐
│ Free block A  │───►│ Free block B  │───►│ Free block C  │
│ next pointer  │    │ next pointer  │    │ next pointer  │
└───────────────┘    └───────────────┘    └───────────────┘
~~~

Đây là một lý do block rảnh có thể có metadata khác block đang được sử dụng. Một số allocator dùng singly linked list, doubly linked list, cây cân bằng, bitmap hoặc các cấu trúc chuyên biệt theo size class.

### 3.5. Metadata phục vụ bảo vệ và chẩn đoán

Allocator có thể bổ sung:

- **Canary/guard value:** giá trị kiểm tra để phát hiện ghi tràn hoặc hỏng metadata.
- **Redzone:** vùng đệm đặt quanh payload để phát hiện truy cập vượt giới hạn.
- **Poison pattern:** ghi mẫu đặc biệt vào vùng đã giải phóng để dễ phát hiện use-after-free.
- **Allocation stack trace:** lưu dấu vết nơi cấp phát trong chế độ debug.
- **Quarantine:** trì hoãn tái sử dụng block đã giải phóng để tăng khả năng phát hiện lỗi truy cập sau giải phóng.

Các tính năng này giúp chẩn đoán hoặc tăng độ an toàn nhưng làm tăng bộ nhớ và thời gian xử lý. Chúng thường được bật theo cấu hình debug, kiểm thử hoặc hardening; không nhất thiết có trong mọi bản chạy production.

## 4. Chi phí thực tế của một lần cấp phát

### 4.1. Công thức khái niệm

Với một allocator dùng metadata inline, kích thước block có thể được hình dung:

\[
B = \operatorname{align\_up}(H + N + F, A)
\]

Trong đó:

- \(N\): requested payload size.
- \(H\): metadata ở đầu block.
- \(F\): metadata ở cuối block hoặc phần bổ sung cần thiết.
- \(A\): alignment của block.
- \(B\): kích thước block allocator phải dành.

Đây chỉ là mô hình đơn giản. Một allocator dùng size class có thể làm tròn payload lên lớp kích thước gần nhất; allocator dạng slab có thể đặt metadata ở page; allocator cho block lớn có thể xin thêm trang từ hệ điều hành. Không có công thức chung duy nhất cho mọi triển khai.

### 4.2. Ví dụ định lượng

Giả sử một allocator minh họa có:

- Payload yêu cầu \(N = 13\) byte.
- Header \(H = 16\) byte.
- Footer \(F = 8\) byte.
- Alignment \(A = 16\) byte.

Khi đó:

\[
B = \operatorname{align\_up}(16 + 13 + 8, 16)
= \operatorname{align\_up}(37,16)
= 48\text{ byte}
\]

Phân bổ 48 byte có thể được hình dung:

| Thành phần | Kích thước |
|---|---:|
| Header | 16 byte |
| Payload bên gọi yêu cầu | 13 byte |
| Footer | 8 byte |
| Padding để đạt block size 48 | 11 byte |
| **Tổng block** | **48 byte** |

Trong ví dụ này, bên gọi yêu cầu 13 byte nhưng allocator quản lý 48 byte. Phần overhead và padding là 35 byte. Tỷ lệ overhead so với payload là \(35/13 \approx 269\%\). Đây là ví dụ có chủ đích để minh họa cách tính, **không phải số liệu của một allocator phổ biến hay một nền tảng cụ thể**.

### 4.3. Chi phí CPU

Một lần cấp phát có thể cần:

- Tìm block hoặc slot phù hợp.
- Tra size class hoặc free list.
- Cập nhật bitmap, header, footer hoặc cấu trúc thống kê.
- Lấy khóa hoặc thực hiện thao tác atomic nếu nhiều luồng cùng dùng allocator.
- Yêu cầu thêm vùng nhớ từ hệ điều hành khi pool hiện tại không đủ.
- Khởi tạo/zero vùng nhớ nếu hợp đồng yêu cầu.

Một lần giải phóng cũng có chi phí: kiểm tra block, cập nhật trạng thái, đưa vào free list, gộp block hoặc trả page về hệ thống. Vì vậy, tối ưu số lần cấp phát/giải phóng có thể quan trọng ngang với tối ưu số byte.

### 4.4. Chi phí cache và locality

Metadata phân tán và các lần cấp phát rải rác có thể làm tăng số cache line cần truy cập. Ngược lại, cấp phát các đối tượng liên quan gần nhau có thể cải thiện locality: dữ liệu thường được dùng cùng nhau nằm gần nhau trong bộ nhớ.

Tuy nhiên, bố trí quá sát nhau cũng có thể gây false sharing khi nhiều luồng ghi vào các dữ liệu khác nhau nhưng cùng cache line. Một số hệ thống cần padding hoặc căn chỉnh theo cache line cho dữ liệu được cập nhật đồng thời.

### 4.5. Chi phí đồng bộ khi nhiều luồng cấp phát

Allocator dùng cấu trúc chung có thể cần khóa để tránh hai luồng cùng cấp phát một block hoặc cập nhật free list đồng thời. Khi số luồng tăng, tranh chấp khóa có thể làm chi phí cấp phát tăng.

Để giảm tranh chấp, allocator có thể dùng:

- Arena hoặc heap cục bộ theo luồng.
- Cache các block nhỏ trong từng luồng.
- Free list riêng theo size class.
- Cấu trúc lock-free hoặc atomic ở một số đường xử lý.
- Cơ chế chuyển block giữa các luồng hoặc gom lại theo lô.

Những cách này giảm tranh chấp trong một số workload nhưng có thể làm tăng lượng bộ nhớ giữ lại, tạo phân mảnh giữa các arena hoặc khiến việc giải phóng từ luồng khác phức tạp hơn.

## 5. Size class, pool và slab

### 5.1. Size class

Một allocator có thể chia các kích thước thành những lớp (*size classes*), ví dụ 16, 32, 48, 64, 80, 96 byte... Khi bên gọi yêu cầu 37 byte, allocator có thể cấp một slot thuộc lớp 48 byte.

~~~text
Requested size = 37 byte

Size classes:
16 | 32 | 48 | 64 | 80 | 96 ...
              ▲
              └── slot được chọn

Payload capacity = 48 byte (minh họa)
Internal waste   = 11 byte
~~~

Size class giúp allocator tìm slot nhanh và quản lý các block nhỏ hiệu quả. Đổi lại, payload có thể không dùng hết dung lượng slot. Khoảng chênh giữa kích thước yêu cầu và slot được cấp là một dạng internal fragmentation.

Danh sách size class không có chuẩn chung. Có allocator dùng lớp cách đều, có allocator tăng theo cấp số nhân hoặc kết hợp nhiều nhóm kích thước.

### 5.2. Pool allocator

**Pool allocator** quản lý trước một vùng nhớ dành cho các đối tượng cùng kích thước hoặc cùng loại. Cấp phát thường chỉ cần lấy một slot trống; giải phóng trả slot về pool.

Ưu điểm:

- Thao tác cấp phát/giải phóng có thể nhanh và ổn định.
- Metadata có thể được gom vào bitmap hoặc cấu trúc nhỏ.
- Giảm phân mảnh bên ngoài khi các slot cùng kích thước.
- Có thể đặt giới hạn số đối tượng để dự đoán tài nguyên.

Giới hạn:

- Phải chọn kích thước slot phù hợp.
- Slot lớn hơn nhu cầu gây lãng phí nội bộ.
- Pool có thể hết slot dù tổng bộ nhớ rảnh ở pool khác.
- Cần quản lý vòng đời pool và xử lý giải phóng sai.

### 5.3. Slab allocator

**Slab allocator** thường tổ chức một hoặc nhiều page thành các slab chứa nhiều slot cho một loại đối tượng hoặc size class. Metadata có thể được quản lý ở cấp slab, bitmap hoặc cấu trúc tương tự.

~~~text
Một slab (minh họa)
┌────────┬────────┬────────┬────────┬────────┬────────┐
│ Slot 0 │ Slot 1 │ Slot 2 │ Slot 3 │ Slot 4 │ Slot 5 │
│ dùng   │ rảnh   │ dùng   │ dùng   │ rảnh   │ dùng   │
└────────┴────────┴────────┴────────┴────────┴────────┘
      Bitmap / metadata theo dõi slot đang dùng
~~~

Slab giúp tái sử dụng các đối tượng cùng loại và có thể giảm chi phí metadata cho từng đối tượng. Khi tất cả slot của slab đều rảnh, allocator có thể tái sử dụng slab hoặc trả page về tầng quản lý bộ nhớ cao hơn.

### 5.4. Bump allocator và arena

Một **bump allocator** cấp phát bằng cách tăng con trỏ đến vùng tiếp theo còn trống, thường kết hợp căn chỉnh. Nó rất nhanh vì không cần tìm block rảnh. Nhưng việc thu hồi từng đối tượng riêng lẻ có thể không được hỗ trợ; thường thu hồi cả arena hoặc reset một vùng tại ranh giới vòng đời.

~~~text
Arena ban đầu
┌──────────────────────────────────────────┐
│                                          │
└──────────────────────────────────────────┘

Sau vài lần cấp phát
┌──────────┬──────────┬────────────┬────────┐
│ Object A │ Object B │ Object C   │ trống  │
└──────────┴──────────┴────────────┴────────┘
                                      ▲
                                      bump pointer
~~~

Arena phù hợp khi nhiều đối tượng được tạo trong cùng một giai đoạn và có thể thu hồi đồng loạt. Nếu cần xóa từng đối tượng tùy ý, một allocator khác có thể phù hợp hơn.

## 6. Phân mảnh bộ nhớ

### 6.1. Internal fragmentation

**Phân mảnh nội bộ** là phần dung lượng nằm trong block hoặc đơn vị cấp phát đã dành nhưng không được payload sử dụng. Nguyên nhân có thể là:

- Làm tròn lên size class.
- Padding để đáp ứng alignment.
- Header/footer hoặc redzone nằm trong block.
- Cấp phát theo page hoặc slot có kích thước cố định.

Ví dụ, yêu cầu 33 byte được cấp slot 48 byte sẽ có 15 byte chênh lệch payload capacity nếu toàn bộ 48 byte được dành cho payload slot. Nếu metadata cũng nằm trong slot, dung lượng thực sự dùng được có thể thấp hơn.

### 6.2. External fragmentation

**Phân mảnh bên ngoài** xảy ra khi tổng dung lượng rảnh đủ lớn nhưng bị chia thành nhiều đoạn nhỏ không liền nhau, nên không đáp ứng được một yêu cầu cần block liên tục có kích thước lớn hơn từng đoạn riêng lẻ.

~~~text
Bộ nhớ rảnh và đang dùng xen kẽ
┌──────┬──────┬──────┬──────┬──────┬──────┐
│ rảnh │ dùng │ rảnh │ dùng │ rảnh │ dùng │
└──────┴──────┴──────┴──────┴──────┴──────┘

Tổng vùng rảnh có thể đủ lớn,
nhưng không có một đoạn liên tục đủ kích thước.
~~~

Allocator có thể gộp các block rảnh liền kề, dùng buddy system, di chuyển đối tượng trong runtime có hỗ trợ hoặc chọn size class/pool để giảm phân mảnh. Không phải allocator nào cũng có thể di chuyển payload tùy ý vì bên gọi có thể giữ địa chỉ trực tiếp.

### 6.3. Fragmentation ở cấp page và arena

Một allocator có thể giữ page hoặc arena để phục vụ các lần cấp phát sau. Ngay cả khi nhiều slot bên trong đã rảnh, page có thể chưa được trả lại hệ điều hành nếu còn một slot đang dùng hoặc chính sách giữ lại để tái sử dụng.

Do đó, bộ nhớ mà tiến trình giữ lại có thể cao hơn tổng payload đang sống. Đây không nhất thiết là rò rỉ; nó có thể là cache của allocator nhằm giảm chi phí xin và trả page liên tục.

## 7. Từ một allocation nhỏ đến bộ nhớ hệ điều hành

### 7.1. Không phải mỗi allocation đều gọi hệ điều hành

Allocator thường xin các vùng lớn hơn từ hệ điều hành hoặc firmware, rồi chia nhỏ để phục vụ nhiều yêu cầu:

~~~text
Hệ điều hành cấp vùng lớn / page
              │
              ▼
         Allocator
              │
      ┌───────┼────────┐
      ▼       ▼        ▼
    Slot A  Slot B   Slot C
      │       │        │
      ▼       ▼        ▼
  Đối tượng  Đối tượng  Đối tượng
  của ứng dụng
~~~

Một yêu cầu nhỏ có thể chỉ làm allocator lấy một slot từ vùng đã có. Chỉ khi arena hoặc pool không còn chỗ, allocator mới cần xin thêm vùng từ tầng bên dưới. Cơ chế cụ thể có thể là system call, page allocator của kernel, vùng tĩnh được dành trước hoặc dịch vụ cấp phát từ firmware.

### 7.2. Reserved, committed và resident

Các khái niệm này thường bị nhầm:

- **Reserved address space:** một khoảng địa chỉ được dành hoặc đánh dấu để sử dụng, nhưng chưa chắc đã có RAM vật lý tương ứng.
- **Committed memory:** hệ thống cam kết có backing phù hợp cho vùng nhớ theo mô hình quản lý của OS; cách định nghĩa phụ thuộc nền tảng.
- **Resident memory:** phần nội dung hiện đang hiện diện trong RAM vật lý.

Một vùng có thể được reserve nhưng chưa resident. Demand paging có thể chỉ đưa page vào RAM khi truy cập. Vì vậy, kích thước vùng allocator giữ, dung lượng đã commit và resident set của tiến trình có thể khác nhau.

### 7.3. Cấp phát và thu hồi ở nhiều tầng

~~~text
Ứng dụng yêu cầu 40 byte
          │
          ▼
Allocator chọn slot 48 byte trong arena có sẵn
          │
          ▼
Trả địa chỉ payload cho ứng dụng

Ứng dụng giải phóng
          │
          ▼
Slot trở lại free list / bitmap
          │
          ▼
Page có thể vẫn thuộc allocator để tái sử dụng
          │
          ▼
Khi đủ điều kiện, allocator mới trả page
cho tầng quản lý bộ nhớ bên dưới
~~~

Điều này giải thích vì sao gọi thao tác giải phóng không nhất thiết làm mức RAM mà hệ điều hành báo cáo giảm ngay. Bộ nhớ có thể được giữ lại trong cache allocator hoặc page chưa đủ điều kiện trả về.

## 8. Chi phí khởi tạo và zeroing

### 8.1. Cấp phát không nhất thiết đồng nghĩa dữ liệu đã được xóa

Một allocator có thể cung cấp vùng nhớ chưa được khởi tạo, nghĩa là nội dung cũ hoặc không xác định theo hợp đồng của API. Bên gọi phải ghi dữ liệu trước khi đọc.

Một số yêu cầu cấp phát có bảo đảm zero-initialize. Khi đó runtime hoặc hệ điều hành phải bảo đảm byte được quan sát có giá trị zero trước khi trả về hoặc trước khi cho phép truy cập.

Việc zero có thể cần ghi toàn bộ vùng, tạo chi phí theo kích thước cấp phát. Một số hệ thống tận dụng trang zero đã xóa sẵn hoặc cơ chế lazy-zero để trì hoãn công việc đến khi trang được sử dụng.

### 8.2. Zeroing và bảo mật

Không được trả cho một tiến trình dữ liệu nhạy cảm còn sót từ tiến trình hoặc đối tượng khác. Khi tái sử dụng bộ nhớ, allocator hoặc hệ điều hành có thể phải xóa vùng nhớ theo chính sách bảo mật.

Tuy nhiên, zeroing không thay thế quản lý vòng đời. Nếu chương trình vẫn giữ tham chiếu đến block đã giải phóng, dữ liệu có thể bị đọc hoặc ghi sai ngay cả khi allocator đã xóa nội dung tại một thời điểm.

### 8.3. Chi phí của zeroing

Nếu phải xóa một vùng lớn, thời gian thường tăng theo lượng dữ liệu cần ghi, dù phần cứng có thể tối ưu bằng các lệnh hoặc cơ chế đặc biệt. Cấp phát vùng zeroed có thể nhanh lúc đầu nếu chỉ cấp ánh xạ trang zero dùng chung, nhưng lần ghi đầu tiên có thể gây copy-on-write hoặc cấp page riêng.

Do đó, cần đo cả thời gian cấp phát, thời gian lần đầu chạm vào vùng nhớ và thời gian ghi dữ liệu, thay vì chỉ đo lời gọi allocator.

## 9. An toàn kích thước và căn chỉnh

### 9.1. Tràn số khi tính kích thước

Một lỗi nguy hiểm là tính tổng kích thước bằng phép cộng hoặc nhân bị tràn:

~~~text
total = count * element_size
total = total + header_size
~~~

Nếu phép nhân count * element_size vượt giới hạn kiểu số, kết quả có thể quay vòng thành một số nhỏ hơn dự kiến. Allocator khi đó cấp vùng quá nhỏ nhưng chương trình vẫn ghi theo kích thước ban đầu, dẫn đến ghi vượt biên.

Trước khi cấp phát mảng hoặc block phức hợp, phải kiểm tra:

- count có nằm trong giới hạn không.
- Phép nhân count * element_size có overflow không.
- Phép cộng metadata và padding có overflow không.
- Kích thước cuối có vượt giới hạn allocator hoặc nền tảng không.

### 9.2. Alignment calculation cũng có thể overflow

Công thức làm tròn n + A - 1 có thể tràn trước khi chia hoặc áp dụng mask. Do đó cần kiểm tra n <= MAX - (A - 1) trước khi tính, đồng thời xác nhận A hợp lệ.

### 9.3. Cấp phát thất bại

Allocator có thể không tìm được vùng phù hợp do:

- Hết bộ nhớ hoặc vượt giới hạn tiến trình.
- Không có block liên tục đủ lớn.
- Alignment quá lớn hoặc không được hỗ trợ.
- Hàng đợi/pool cố định đã hết slot.
- Chính sách tài nguyên từ chối cấp thêm.

Bên gọi cần xử lý kết quả thất bại rõ ràng. Không nên giả định yêu cầu cấp phát luôn thành công chỉ vì trước đó một yêu cầu nhỏ hơn đã thành công.

### 9.4. Cấp phát kích thước zero

Yêu cầu cấp phát 0 byte có hành vi phụ thuộc API và nền tảng. Có nơi trả một giá trị đặc biệt, có nơi trả một địa chỉ có thể giải phóng nhưng không được phép truy cập payload, hoặc có quy tắc khác. Không nên tự suy ra rằng một vùng 0 byte có thể chứa dữ liệu.

## 10. Đo lường chi phí cấp phát

### 10.1. Các chỉ số cần đo

| Chỉ số | Ý nghĩa |
|---|---|
| Requested bytes | Tổng payload bên gọi yêu cầu |
| Allocated bytes | Tổng block hoặc slot allocator đã dành |
| Metadata bytes | Dung lượng dùng cho header, footer, bitmap hoặc bảng quản lý |
| Padding / size-class waste | Dung lượng do alignment hoặc làm tròn kích thước |
| Peak live bytes | Lượng payload hoặc block đang sống lớn nhất trong giai đoạn đo |
| Reserved / committed bytes | Dung lượng allocator hoặc OS đã giữ/cam kết |
| Resident bytes | Dung lượng đang có trong RAM vật lý |
| Allocation rate | Số lần cấp phát trong một đơn vị thời gian |
| Allocation latency | Thời gian cho một lần cấp phát |
| Free latency | Thời gian cho một lần giải phóng |
| Fragmentation | Phần dung lượng không sử dụng được theo nhu cầu hiện tại |

Các công cụ có thể định nghĩa chỉ số hơi khác nhau. Khi so sánh, phải xác định rõ chúng đo payload, block, page, vùng ảo hay RAM resident.

### 10.2. Microbenchmark dễ gây hiểu lầm

Đo một vòng lặp chỉ cấp phát rồi giải phóng các block cùng kích thước có thể khiến allocator tái sử dụng cùng một số slot. Kết quả có thể không đại diện cho ứng dụng có nhiều kích thước, vòng đời và luồng truy cập khác nhau.

Một benchmark hữu ích nên mô phỏng:

- Phân bố kích thước thực tế.
- Tỷ lệ cấp phát/giải phóng.
- Thời gian sống của đối tượng.
- Mức độ đồng thời giữa các luồng.
- Mẫu truy cập dữ liệu sau khi cấp phát.
- Áp lực bộ nhớ và điều kiện khi allocator phải xin thêm page.

Nên đo cả throughput, độ trễ trung bình và phân vị cao (p95/p99) nếu ứng dụng nhạy với độ trễ. Chỉ nhìn trung bình có thể bỏ qua những lần cấp phát chậm khi allocator mở rộng arena hoặc xử lý tranh chấp.

## 11. Cách giảm chi phí cấp phát

### 11.1. Giảm số lần cấp phát nhỏ lẻ

Nếu nhiều đối tượng có cùng vòng đời, có thể cấp một vùng lớn rồi chia thành các phần nhỏ hoặc dùng arena/pool. Điều này giảm số lần đi qua allocator chung.

Ví dụ, thay vì cấp phát riêng cho 1000 bản ghi tạm, chương trình có thể dùng một arena cho toàn bộ đợt xử lý rồi reset arena khi hoàn tất. Cách này phù hợp nếu các bản ghi có thể được thu hồi cùng lúc.

### 11.2. Chọn size class hoặc pool phù hợp

Đối tượng có kích thước cố định hoặc gần nhau có thể được quản lý bằng pool/slab. Cần cân đối kích thước slot để không lãng phí quá nhiều payload và không tạo nhiều pool nhỏ khó sử dụng chéo.

### 11.3. Gom dữ liệu liên quan

Một số cấu trúc có thể lưu nhiều phần dữ liệu trong cùng một block hoặc vùng liên tục. Việc gom có thể giảm metadata và cải thiện locality, nhưng phải giữ ranh giới ownership và lifetime rõ ràng.

### 11.4. Tái sử dụng buffer

Nếu một buffer có thể dùng lại an toàn qua nhiều công việc, tái sử dụng giúp giảm áp lực cấp phát/giải phóng. Cần xóa hoặc ghi đè dữ liệu cũ phù hợp, tránh giữ tham chiếu sau khi buffer được giao cho công việc khác và tránh chia sẻ đồng thời không có đồng bộ.

### 11.5. Tránh over-alignment và giữ tài nguyên quá lâu

Chỉ yêu cầu alignment lớn khi có nhu cầu; đồng thời thu hồi vùng nhớ khi vòng đời kết thúc. Giữ nhiều block rảnh trong một arena có thể giúp tái sử dụng nhanh nhưng cũng làm tăng resident memory. Cần chọn chính sách dựa trên tải thực tế và giới hạn bộ nhớ.

### 11.6. Không tối ưu chỉ dựa trên số byte

Một allocator có metadata nhiều hơn nhưng giảm tranh chấp và cải thiện locality có thể nhanh hơn trong workload nhiều luồng. Ngược lại, một allocator có overhead thấp nhưng phải tìm block lâu hoặc gây phân mảnh có thể kém hiệu quả tổng thể.

Hãy cân nhắc đồng thời:

- Dung lượng payload và overhead.
- Độ trễ cấp phát/giải phóng.
- Throughput dưới tải đồng thời.
- Locality và cache behavior.
- Khả năng dự đoán giới hạn tài nguyên.
- Độ an toàn và khả năng chẩn đoán lỗi.

## 12. Ví dụ tổng hợp: nhiều đối tượng nhỏ trong một dịch vụ

Giả sử một dịch vụ xử lý mỗi yêu cầu bằng cách tạo:

- 1 đối tượng mô tả yêu cầu, 40 byte.
- 8 đối tượng kết quả trung gian, mỗi đối tượng 24 byte.
- 1 buffer dữ liệu, 700 byte.

Tổng payload yêu cầu cho một lần xử lý:

\[
40 + 8 \times 24 + 700 = 932\text{ byte}
\]

Nếu mỗi allocation phải có header và làm tròn theo size class, tổng block allocator dành có thể cao hơn đáng kể. Với 10.000 yêu cầu đang sống đồng thời, chỉ riêng payload đã là:

\[
932 \times 10\,000 = 9\,320\,000\text{ byte}
\]

Con số này chưa gồm metadata, padding, page chưa dùng hết, buffer được giữ lại và các vùng runtime khác.

### 12.1. Cấp phát riêng từng đối tượng

~~~text
Mỗi yêu cầu:
  allocate request object
  allocate 8 result objects
  allocate data buffer
  ...
  free các đối tượng khi hoàn tất
~~~

Ưu điểm là lifetime từng đối tượng linh hoạt. Chi phí là nhiều lần allocator call, nhiều metadata và có thể phân mảnh nếu các đối tượng được giải phóng theo thứ tự khác nhau.

### 12.2. Dùng arena theo yêu cầu

~~~text
Khi bắt đầu yêu cầu:
  tạo hoặc lấy arena

Trong lúc xử lý:
  bump allocate request data
  bump allocate result data
  bump allocate temporary buffer

Khi yêu cầu hoàn tất:
  reset hoặc trả arena về pool
~~~

Arena có thể giảm số thao tác quản lý riêng lẻ và làm vòng đời rõ ràng nếu mọi đối tượng kết thúc cùng yêu cầu. Nhưng nếu một đối tượng cần sống lâu hơn request, không thể giữ nó trong arena sẽ bị reset; phải chuyển quyền sở hữu hoặc cấp phát ở vùng có lifetime dài hơn.

### 12.3. Đo trước khi quyết định

Để chọn cách tổ chức, đo:

- Số allocation/free trên mỗi request.
- Requested bytes so với allocated bytes.
- Thời gian xử lý allocator và thời gian xử lý nghiệp vụ.
- Peak memory khi có nhiều request đồng thời.
- Số page/arena được giữ lại sau khi tải giảm.
- Tác động đến p95/p99 latency.

Nếu allocator chỉ chiếm phần rất nhỏ thời gian và bộ nhớ, thay đổi cấu trúc có thể làm tăng độ phức tạp mà không đem lại lợi ích đáng kể. Nếu allocation rate cao và metadata/padding lớn, pool hoặc arena có thể là hướng cải thiện phù hợp.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Requested size có luôn bằng allocated block size không?

**Trả lời:** Không. Block có thể chứa metadata, padding và phần dung lượng được làm tròn theo alignment hoặc size class.

**Câu 2.** Vì sao cần alignment?

**Trả lời:** Để đáp ứng quy tắc truy cập của CPU, ABI, SIMD, DMA hoặc thiết bị. Alignment có thể ảnh hưởng cả địa chỉ payload và bố cục các trường bên trong cấu trúc.

**Câu 3.** Metadata của allocator dùng để làm gì?

**Trả lời:** Ghi nhận kích thước, trạng thái, liên kết block, owner/arena và thông tin cần để tìm, thu hồi, tái sử dụng hoặc kiểm tra block.

**Câu 4.** Inline metadata và side metadata khác nhau thế nào?

**Trả lời:** Inline metadata nằm trong hoặc sát block; side metadata nằm trong cấu trúc quản lý riêng như bitmap hoặc bảng mô tả page. Mỗi cách có đánh đổi về overhead và chi phí tra cứu.

**Câu 5.** Internal fragmentation khác external fragmentation ra sao?

**Trả lời:** Internal fragmentation là dung lượng đã cấp trong block nhưng payload không dùng; external fragmentation là tổng vùng rảnh bị chia nhỏ, không có đoạn phù hợp với yêu cầu cần block liên tục.

**Câu 6.** Một lần cấp phát 32 byte có luôn gọi hệ điều hành không?

**Trả lời:** Không. Allocator thường lấy slot từ arena hoặc page đã được cấp trước; chỉ khi thiếu vùng phù hợp mới cần xin thêm từ tầng bên dưới.

**Câu 7.** Vì sao giải phóng block không nhất thiết làm RAM resident giảm ngay?

**Trả lời:** Block có thể được đưa về free list để tái sử dụng; page/arena vẫn được allocator giữ lại và chưa trả về hệ điều hành.

**Câu 8.** Công thức làm tròn alignment có thể gặp lỗi gì?

**Trả lời:** Phép cộng phần bù có thể overflow; phải xác nhận alignment hợp lệ và kiểm tra giới hạn trước khi tính.

**Câu 9.** Khi nào arena phù hợp?

**Trả lời:** Khi nhiều đối tượng có vòng đời gần như giống nhau và có thể thu hồi đồng loạt. Nếu một đối tượng cần sống lâu hơn arena, phải tách lifetime hoặc chuyển quyền sở hữu.

**Câu 10.** Vì sao nên đo cả lần chạm bộ nhớ đầu tiên sau cấp phát?

**Trả lời:** Vì zeroing, demand paging, copy-on-write hoặc cấp frame có thể bị trì hoãn đến lần truy cập đầu. Chỉ đo lời gọi cấp phát có thể bỏ sót phần chi phí đó.

## 14. Tóm lược tư duy

Kích thước bên gọi yêu cầu chỉ là điểm bắt đầu. Allocator còn phải đáp ứng **alignment**, quản lý **metadata**, làm tròn theo **size class** hoặc đơn vị cấp phát, cập nhật cấu trúc quản lý và có thể xin thêm vùng nhớ từ hệ điều hành. Vì thế requested bytes, usable payload, allocated block, reserved memory và resident memory là các đại lượng khác nhau.

Metadata giúp allocator tìm và thu hồi block; alignment và padding giúp đáp ứng yêu cầu phần cứng/ABI nhưng có thể tạo internal fragmentation; size class, pool, slab và arena đổi cách quản lý để cân bằng tốc độ, dung lượng và vòng đời. Khi nhiều luồng cùng cấp phát, đồng bộ và locality cũng ảnh hưởng chi phí.

Không có một con số overhead cố định cho mọi lần cấp phát. Muốn đánh giá đúng, cần đo theo workload thực tế, phân biệt payload với block và bộ nhớ hệ thống giữ, đồng thời xem cả thời gian cấp phát, giải phóng và lần đầu sử dụng vùng nhớ. Đây là cách hiểu tổng quát về chi phí cấp phát trong runtime của chương trình và phần mềm nói chung.
