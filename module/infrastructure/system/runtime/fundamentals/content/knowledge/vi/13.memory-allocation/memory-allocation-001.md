# Cấp phát tĩnh, theo khung gọi và cấp phát động

Trong khi chương trình chạy, dữ liệu cần có một nơi lưu trữ, một cách truy cập và một thời điểm bắt đầu/kết thúc tồn tại. Một số vùng dữ liệu được bố trí trước khi chương trình bắt đầu xử lý; một số trạng thái được tạo khi một hàm hoặc thao tác được gọi rồi thu hồi khi lời gọi kết thúc; một số đối tượng chỉ được cấp phát khi chương trình đang chạy và có thể tồn tại lâu hơn lời gọi đã tạo ra chúng.

Ba mô hình thường dùng để giải thích các trường hợp đó là **cấp phát tĩnh**, **cấp phát theo khung gọi** và **cấp phát động**. Chúng giúp phân tích vòng đời dữ liệu, chi phí bộ nhớ, quyền sở hữu và những lỗi như stack overflow, memory leak hoặc use-after-free.

Bài học thuộc chương **Cấp phát bộ nhớ** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Các khái niệm dưới đây mô tả cách dữ liệu được bố trí và quản lý trong môi trường thực thi; không gắn chúng với cú pháp hoặc quy tắc riêng của một ngôn ngữ.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt cấp phát tĩnh, cấp phát theo khung gọi và cấp phát động theo thời điểm, vòng đời và cách quản lý.
2. Giải thích vùng lưu trữ có thời gian sống toàn chương trình, vùng stack của lời gọi và vùng heap/dynamic storage.
3. Mô tả vai trò của stack frame, heap allocator, alignment và metadata quản lý vùng nhớ.
4. Phân biệt thời gian sống của dữ liệu với phạm vi tên gọi hoặc phạm vi truy cập trong mã.
5. Phân tích ưu/nhược điểm về hiệu năng, tính linh hoạt, fragmentation và khả năng dự đoán.
6. Nhận diện lỗi cấp phát và giải phóng như stack overflow, allocation failure, leak, double free và use-after-free.
7. Chọn mô hình cấp phát phù hợp với vòng đời dữ liệu và ngân sách tài nguyên.
8. Đọc sơ đồ cấp phát để xác định ai sở hữu vùng nhớ và khi nào vùng đó có thể được thu hồi.

## 1. Vì sao chương trình cần các mô hình cấp phát khác nhau?

Một chương trình xử lý một yêu cầu thường cần nhiều loại dữ liệu:

- Cấu hình dùng trong suốt thời gian tiến trình tồn tại.
- Trạng thái tạm thời chỉ cần trong một lần gọi hàm.
- Kết quả được tạo ra trong lúc chạy và cần giữ lại sau khi hàm tạo nó kết thúc.
- Bộ đệm có kích thước chỉ biết sau khi đọc đầu vào.
- Đối tượng dùng chung giữa nhiều thành phần hoặc nhiều luồng.
- Vùng dữ liệu lớn có thể được chia sẻ, ánh xạ từ tệp hoặc thu hồi theo một giai đoạn.

Nếu mọi dữ liệu đều được lưu cố định từ trước, chương trình khó xử lý kích thước thay đổi. Nếu mọi dữ liệu đều cấp phát động, việc quản lý vòng đời và chi phí allocator có thể tăng. Nếu mọi dữ liệu đều gắn với lời gọi, dữ liệu cần tồn tại lâu hơn lời gọi sẽ bị mất quá sớm hoặc phải được chuyển sang nơi lưu trữ khác.

Vì vậy, runtime và hệ thống thường phối hợp nhiều mô hình cấp phát.

### 1.1. Ba mô hình chính

| Mô hình | Thời điểm / cách bố trí | Vòng đời thường gặp | Cơ chế quản lý |
| --- | --- | --- | --- |
| **Cấp phát tĩnh** (*static allocation / static storage*) | Kích thước và vị trí logic thường được xác định trước hoặc tại thời điểm nạp. | Có thể tồn tại trong toàn bộ thời gian chạy của tiến trình hoặc mô-đun. | Bố trí bởi công cụ xây dựng, loader hoặc runtime khởi tạo. |
| **Cấp phát theo khung gọi** (*call-frame / stack allocation*) | Khi một lời gọi bắt đầu, runtime dành chỗ cho trạng thái lời gọi; khi lời gọi kết thúc, vùng tương ứng được thu hồi theo cơ chế stack. | Thường gắn với một lời gọi hoặc luồng thực thi. | Stack pointer, quy ước gọi hàm và runtime/CPU. |
| **Cấp phát động** (*dynamic allocation*) | Khi chương trình đang chạy, yêu cầu một vùng nhớ có kích thước/thời điểm chưa cố định từ trước. | Có thể kéo dài qua nhiều lời gọi; kết thúc theo quy tắc quản lý riêng. | Heap allocator, region/arena, garbage collector hoặc cơ chế quản lý khác. |

Ba mô hình này là cách phân loại hữu ích, không phải ba vùng vật lý bắt buộc của mọi hệ thống. Một runtime có thể dùng stack riêng, heap riêng, pool, arena, vùng nhớ ánh xạ hoặc cơ chế khác; một số môi trường nhúng có bố trí tĩnh gần như toàn bộ bộ nhớ.

### 1.2. Phân biệt "cấp phát tĩnh" với "liên kết tĩnh"

Hai thuật ngữ có chữ "tĩnh" nhưng nói về việc khác nhau:

- **Cấp phát tĩnh** nói về thời gian và cách bố trí vùng lưu trữ cho dữ liệu.
- **Liên kết tĩnh** nói về việc kết hợp mã/thư viện vào tạo tác trong giai đoạn xây dựng.

Một chương trình liên kết động vẫn có thể chứa dữ liệu có thời gian sống tĩnh. Một chương trình liên kết tĩnh vẫn có thể cấp phát nhiều đối tượng động từ heap. Không được suy ra mô hình cấp phát dữ liệu chỉ từ cách liên kết thư viện.

## 2. Vùng lưu trữ tĩnh

**Cấp phát tĩnh** thường dùng cho dữ liệu có kích thước hoặc vị trí logic được xác định trước khi một thao tác cụ thể bắt đầu. Trong mô hình tiến trình thông dụng, dữ liệu loại này có thể nằm trong các vùng dữ liệu của ảnh chương trình sau khi được nạp.

Ví dụ:
- Bảng hằng hoặc cấu hình mặc định.
- Bộ đếm hoặc trạng thái dùng trong toàn tiến trình.
- Dữ liệu khởi tạo của mô-đun.
- Bộ đệm có kích thước cố định.
- Bảng tra cứu được tạo sẵn.

### 2.1. Thời gian sống dài

Dữ liệu tĩnh thường tồn tại từ khi môi trường khởi tạo vùng tương ứng cho đến khi tiến trình hoặc mô-đun kết thúc. Điều này giúp nhiều hàm có thể truy cập cùng trạng thái mà không cần truyền tham chiếu qua mọi tầng gọi.

```mermaid
flowchart LR
    A["Nạp ảnh chương trình"] --> B["Khởi tạo vùng dữ liệu tĩnh"]
    B --> C["Nhiều lời gọi sử dụng"]
    C --> D["Tiến trình / mô-đun kết thúc"]
    D --> E["Vùng lưu trữ được thu hồi theo vòng đời"]
```

Sơ đồ mô tả thời gian sống điển hình. Một số dữ liệu hằng có thể nằm trong vùng chỉ đọc; dữ liệu tĩnh của mô-đun được nạp muộn có thể có vòng đời ngắn hơn toàn tiến trình.

### 2.2. Vùng dữ liệu khởi tạo và chưa khởi tạo

Ảnh chương trình thường phân biệt dữ liệu có giá trị ban đầu với vùng cần được khởi tạo về một trạng thái mặc định theo quy ước.

| Nhóm | Đặc điểm | Ví dụ |
| --- | --- | --- |
| Dữ liệu khởi tạo | Giá trị ban đầu được lưu hoặc mô tả trong tạo tác. | Cờ mặc định bật, hằng số cấu hình. |
| Dữ liệu chưa khởi tạo | Có vùng nhớ được dành nhưng không nhất thiết chứa các byte dữ liệu tương ứng trong tệp. Runtime/loader thiết lập giá trị ban đầu theo hợp đồng. | Bộ đếm ban đầu bằng 0, bảng trạng thái rỗng. |
| Dữ liệu chỉ đọc | Không được sửa trong quá trình chạy theo quyền bộ nhớ. | Hằng số, chuỗi hoặc bảng tra cứu bất biến. |

Tên vùng cụ thể như data, BSS hoặc read-only data là thuật ngữ của một số định dạng và nền tảng. Không phải hệ thống nào cũng dùng đúng tên hoặc bố trí giống nhau.

### 2.3. Ưu điểm của cấp phát tĩnh

- **Dễ dự đoán:** kích thước và nhu cầu bộ nhớ có thể biết trước.
- **Ít thao tác quản lý khi chạy:** không cần yêu cầu allocator cho mỗi lần sử dụng.
- **Thời gian sống ổn định:** phù hợp với cấu hình, bảng hằng và trạng thái cấp tiến trình.
- **Dễ phân tích trên hệ thống giới hạn:** hữu ích khi RAM có dung lượng cố định và yêu cầu thời gian đáp ứng nghiêm ngặt.

### 2.4. Hạn chế và rủi ro

- **Kém linh hoạt:** kích thước cố định có thể không phù hợp dữ liệu thay đổi.
- **Chiếm bộ nhớ trong thời gian dài:** vùng không còn cần thiết vẫn có thể tồn tại tới khi mô-đun hoặc tiến trình kết thúc.
- **Trạng thái dùng chung:** nhiều luồng truy cập dữ liệu mutable cần đồng bộ.
- **Khó tái sử dụng giữa nhiều phiên độc lập:** trạng thái tĩnh có thể vô tình giữ dữ liệu cũ giữa các lần gọi.
- **Dung lượng phải dự trù:** bảng/bộ đệm quá lớn làm tăng mức sử dụng bộ nhớ ngay cả khi ít dùng.

Cấp phát tĩnh phù hợp với dữ liệu có vòng đời dài, kích thước xác định và cần truy cập ổn định. Nó không phải lựa chọn mặc định cho mọi dữ liệu.

## 3. Cấp phát theo khung gọi

Trong nhiều môi trường, mỗi lần gọi hàm hoặc thủ tục tạo ra một **khung gọi** (*call frame* hoặc *stack frame*) để lưu trạng thái cần thiết cho lần gọi đó. Các frame được quản lý theo thứ tự lồng nhau của lời gọi, thường thông qua stack của luồng.

### 3.1. Stack frame chứa gì?

Tùy kiến trúc, ABI, compiler và runtime, một frame có thể chứa hoặc tham chiếu tới:

- Địa chỉ quay về sau khi lời gọi hoàn tất.
- Tham số hoặc vị trí tham chiếu tới tham số.
- Biến cục bộ cần tồn tại qua lời gọi con.
- Thanh ghi cần bảo toàn.
- Vùng dữ liệu tạm và padding căn chỉnh.
- Metadata phục vụ debug, xử lý ngoại lệ hoặc runtime.

Không phải mọi biến cục bộ đều nằm trên stack. Compiler có thể giữ giá trị trong thanh ghi, inline lời gọi, loại bỏ biến hoặc tối ưu cấu trúc frame. Một số runtime dùng frame trên heap hoặc cơ chế quản lý tác vụ khác.

### 3.2. Lời gọi lồng nhau

Giả sử thao tác A gọi B, B gọi C. Khi C đang chạy, A và B chưa hoàn tất nên trạng thái cần thiết của chúng phải còn được bảo toàn.

```mermaid
flowchart TB
    C["Frame C: lời gọi hiện tại"]
    B["Frame B: chờ C trả về"]
    A["Frame A: chờ B trả về"]
    C --> B
    B --> A
    A --> S["Các frame cũ hơn"]
```

Khi C trả về, frame C được thu hồi hoặc tái sử dụng; điều khiển trở lại B. Sau đó B có thể hoàn tất và trả về A. Cơ chế này giúp các lời gọi lồng nhau giữ trạng thái độc lập.

### 3.3. Vòng đời của dữ liệu trong frame

Dữ liệu gắn với một frame thường chỉ cần tồn tại trong thời gian lời gọi tương ứng còn hoạt động. Khi hàm trả về, vùng stack có thể được tái sử dụng cho lời gọi tiếp theo.

```mermaid
sequenceDiagram
    participant A as Caller
    participant F as Frame của hàm
    A->>F: Gọi hàm / tạo frame
    F->>F: Dùng tham số và biến cục bộ
    F-->>A: Trả kết quả
    Note over F: Frame được thu hồi hoặc tái sử dụng
```

Không nên giữ tham chiếu tới dữ liệu chỉ còn hợp lệ trong frame sau khi lời gọi kết thúc, trừ khi runtime có cơ chế bảo đảm thời gian sống khác. Tham chiếu treo có thể dẫn tới đọc dữ liệu đã bị ghi đè bởi lời gọi sau.

### 3.4. Ưu điểm của cấp phát theo khung gọi

- **Nhanh và đơn giản:** cấp/thu hồi thường chỉ cần điều chỉnh stack pointer hoặc trạng thái tương đương.
- **Vòng đời rõ:** dữ liệu thường kết thúc cùng lời gọi.
- **Tốt cho dữ liệu tạm:** tham số, biến cục bộ và trạng thái tính toán.
- **Tái sử dụng vùng nhớ hiệu quả:** khi lời gọi trả về, vùng stack có thể được dùng lại.

### 3.5. Hạn chế và rủi ro

- **Dung lượng có giới hạn:** stack của luồng thường có ngân sách được cấu hình hoặc giới hạn bởi môi trường.
- **Không phù hợp cho dữ liệu sống lâu hơn lời gọi:** cần chuyển dữ liệu sang vùng lưu trữ có vòng đời dài hơn.
- **Độ sâu lời gọi:** recursion hoặc chuỗi gọi quá sâu có thể làm stack overflow.
- **Frame lớn:** mảng cục bộ lớn hoặc nhiều dữ liệu tạm trong mỗi frame có thể tiêu thụ stack nhanh.
- **Không tự an toàn khi chia sẻ:** tham chiếu tới vùng stack của một luồng có thể gây lỗi nếu luồng khác sử dụng sau khi frame kết thúc.

Stack allocation thường phù hợp với dữ liệu nhỏ, có kích thước kiểm soát được và chỉ cần tồn tại trong một phạm vi gọi.

## 4. Cấp phát động

**Cấp phát động** (*dynamic allocation*) là việc yêu cầu vùng nhớ trong lúc chương trình đang chạy, khi kích thước hoặc thời điểm cần dữ liệu không thể xác định hoàn toàn trước đó.

Ví dụ:
- Danh sách có số phần tử phụ thuộc đầu vào.
- Bộ đệm đọc một tệp có kích thước thay đổi.
- Đối tượng cần tồn tại sau khi hàm tạo nó trả về.
- Cấu trúc cây hoặc đồ thị được xây từ dữ liệu bên ngoài.
- Cache hoặc pool tăng/giảm theo tải.

Vùng cấp phát động thường được lấy từ heap hoặc một vùng quản lý động khác. Nhưng không phải mọi cấp phát động đều nhất thiết dùng một heap toàn cục; runtime có thể dùng arena, pool, region hoặc allocator riêng.

### 4.1. Vòng đời độc lập với frame gọi

Một đối tượng được tạo trong một hàm có thể cần được dùng sau khi hàm đó trả về. Khi đó, vùng lưu trữ của nó phải tồn tại độc lập với frame của hàm tạo ra nó.

```mermaid
flowchart TD
    A["Hàm bắt đầu"] --> B["Yêu cầu cấp phát động"]
    B --> C["Đối tượng nằm trong vùng quản lý động"]
    C --> D["Hàm trả về"]
    D --> E["Đối tượng vẫn có thể được sử dụng"]
    E --> F["Chủ sở hữu kết thúc / runtime thu hồi"]
```

Sơ đồ giả định vùng động có thời gian sống được quản lý riêng. Thời điểm thu hồi phụ thuộc cơ chế: giải phóng tường minh, reference counting, garbage collection, region reset hoặc cơ chế khác.

### 4.2. Heap allocator làm gì?

Một **allocator** quản lý các vùng nhớ có thể cấp phát và thu hồi. Tùy thiết kế, nó có thể:
- Tìm vùng trống phù hợp kích thước và alignment.
- Chia một vùng lớn thành block nhỏ.
- Gộp các block trống liền kề.
- Lưu metadata về kích thước, trạng thái hoặc lớp kích thước.
- Yêu cầu thêm trang/bộ nhớ từ hệ điều hành khi cần.
- Giữ lại vùng đã thu hồi để tái sử dụng thay vì trả ngay cho hệ điều hành.

Một lời gọi cấp phát có thể không tương ứng với một yêu cầu hệ điều hành cho mỗi đối tượng. Allocator thường quản lý các vùng lớn hơn và chia chúng thành nhiều block để giảm chi phí.

### 4.3. Cấp phát và giải phóng

Mô hình quản lý tường minh có thể được mô tả:

```text
buffer = allocate(size, alignment)
if buffer không được cấp:
    xử lý allocation failure

sử dụng(buffer)

khi không còn cần:
    release(buffer)
```

Đây là giả mã trung lập. Một runtime có thể tự động quản lý thời gian sống và không yêu cầu caller gọi release trực tiếp. Dù vậy, vẫn cần hiểu đối tượng được giữ sống bằng cơ chế nào và tài nguyên bên ngoài được đóng khi nào.

### 4.4. Ưu điểm của cấp phát động

- **Linh hoạt:** kích thước có thể phụ thuộc dữ liệu và tải thực tế.
- **Thời gian sống độc lập:** đối tượng có thể vượt qua ranh giới lời gọi.
- **Cấu trúc phức tạp:** thuận tiện xây cây, đồ thị, danh sách, cache hoặc pool.
- **Chia sẻ:** có thể truyền tham chiếu tới nhiều thành phần hoặc luồng.
- **Tối ưu theo tải:** allocator/arena có thể cấp theo nhóm hoặc theo giai đoạn.

### 4.5. Hạn chế và rủi ro

- **Chi phí allocator:** tìm block, cập nhật metadata, đồng bộ và mở rộng vùng nhớ.
- **Fragmentation:** các vùng trống có thể bị chia nhỏ hoặc không phù hợp yêu cầu lớn.
- **Allocation failure:** không phải lúc nào hệ thống cũng có đủ bộ nhớ.
- **Quản lý thời gian sống:** giải phóng quá sớm hoặc quá muộn gây lỗi.
- **Leak:** vùng không còn cần nhưng không được thu hồi.
- **Double free / use-after-free:** giải phóng sai hoặc tiếp tục dùng sau giải phóng.
- **Tranh chấp đa luồng:** allocator hoặc cấu trúc dữ liệu cần đồng bộ.

Cấp phát động phù hợp với dữ liệu có kích thước/thời gian sống linh hoạt, nhưng cần một quy tắc sở hữu và thu hồi rõ.

## 5. So sánh ba mô hình

| Tiêu chí | Cấp phát tĩnh | Theo khung gọi | Cấp phát động |
| --- | --- | --- | --- |
| Thời điểm bố trí | Trước hoặc trong giai đoạn nạp/khởi tạo. | Khi lời gọi bắt đầu. | Khi chương trình yêu cầu lúc chạy. |
| Vòng đời | Thường dài, gắn với tiến trình/mô-đun. | Gắn với lời gọi/luồng. | Theo cơ chế quản lý đối tượng. |
| Kích thước | Thường xác định trước hoặc theo layout đã tạo. | Thường xác định theo frame và quy tắc gọi. | Có thể phụ thuộc dữ liệu runtime. |
| Tốc độ cấp/thu hồi | Ít thao tác cấp phát khi chạy. | Thường rất nhanh. | Có chi phí allocator và quản lý. |
| Linh hoạt | Thấp hơn. | Phù hợp dữ liệu tạm có cấu trúc lời gọi. | Cao hơn. |
| Rủi ro nổi bật | Chiếm chỗ lâu, trạng thái dùng chung. | Stack overflow, tham chiếu vượt thời gian sống. | Leak, fragmentation, use-after-free, allocation failure. |
| Chủ thể quản lý | Loader/runtime/tiến trình. | ABI, CPU, runtime/luồng. | Allocator, runtime hoặc ứng dụng. |
| Trường hợp phù hợp | Bảng hằng, cấu hình, trạng thái toàn tiến trình. | Tham số, biến cục bộ, trạng thái gọi. | Cấu trúc dữ liệu biến đổi, đối tượng sống lâu. |

Không có mô hình nào luôn tốt nhất. Một chương trình thực tế thường kết hợp cả ba.

## 6. Phân biệt thời gian sống với phạm vi truy cập

Một nhầm lẫn phổ biến là cho rằng dữ liệu chỉ tồn tại khi tên biến còn nằm trong phạm vi mã. Thực tế, **phạm vi truy cập** (*scope*) và **thời gian sống** (*lifetime*) là hai khái niệm khác nhau.

- Scope nói về nơi một tên hoặc tham chiếu có thể được sử dụng theo quy tắc của mô hình.
- Lifetime nói về khoảng thời gian dữ liệu/đối tượng còn tồn tại hợp lệ.
- Ownership nói về bên có trách nhiệm quản lý hoặc kết thúc thời gian sống.
- Visibility nói về bên nào có thể quan sát dữ liệu và theo quy tắc đồng bộ nào.

Ví dụ, một hàm có thể trả về một handle tới đối tượng được cấp phát động. Tên biến cục bộ trong hàm hết scope khi hàm trả về, nhưng đối tượng vẫn sống nếu còn chủ sở hữu hoặc tham chiếu hợp lệ.

Ngược lại, một tham chiếu có thể còn nằm trong biến nhưng đối tượng đích đã bị giải phóng; khi đó tham chiếu không còn an toàn để sử dụng.

### 6.1. Bốn câu hỏi khi phân tích dữ liệu

| Câu hỏi | Ý nghĩa |
| --- | --- |
| Dữ liệu nằm ở đâu? | Vùng tĩnh, stack, heap, mapping hay vùng runtime khác? |
| Dữ liệu sống bao lâu? | Tới khi tiến trình kết thúc, lời gọi trả về, owner giải phóng hay runtime thu gom? |
| Ai được truy cập? | Một hàm, một luồng, nhiều luồng hay nhiều tiến trình? |
| Ai chịu trách nhiệm kết thúc? | Loader/runtime, caller, owner, allocator hay host? |

Đây là cách phân tích đáng tin cậy hơn việc chỉ nhìn tên biến hoặc từ khóa khai báo trong một ngôn ngữ.

## 7. Alignment, kích thước và metadata cấp phát

Allocator phải đáp ứng kích thước và alignment theo hợp đồng. Ngoài payload mà chương trình yêu cầu, vùng cấp phát có thể cần metadata và phần đệm.

### 7.1. Alignment

Địa chỉ bắt đầu của một vùng có thể cần thỏa yêu cầu căn chỉnh. Ví dụ, một cấu trúc chứa dữ liệu vector có thể cần alignment lớn hơn một byte đơn lẻ.

Nếu yêu cầu alignment không được đáp ứng:
- Một số thao tác có thể chậm hơn.
- Một số kiến trúc hoặc lệnh có thể phát sinh lỗi.
- ABI hoặc thư viện có thể không chấp nhận vùng nhớ.
- Truy cập nguyên tử có thể không còn đáp ứng điều kiện cần thiết.

### 7.2. Metadata allocator

Một allocator có thể lưu thông tin ngoài payload như kích thước block, trạng thái đang dùng, lớp kích thước hoặc liên kết tới block kế tiếp. Metadata có thể nằm ngay trước block, trong bảng riêng hoặc trong cấu trúc quản lý theo vùng.

```text
Một block cấp phát (mô hình minh họa):

+---------------------------+
| Metadata allocator        |
+---------------------------+
| Padding / alignment       |
+---------------------------+
| Payload dành cho chương trình |
+---------------------------+
```

Không được giả định metadata luôn nằm ngay trước con trỏ trả về hoặc có layout cố định. Đây là chi tiết triển khai của allocator.

### 7.3. Kích thước yêu cầu và dung lượng thực tế

Một yêu cầu cấp phát 100 byte có thể tiêu thụ nhiều hơn 100 byte do:
- Metadata.
- Padding/alignment.
- Làm tròn lên lớp kích thước.
- Phân mảnh nội bộ (*internal fragmentation*).
- Phần dung lượng dự trữ của allocator.

Do đó, tổng payload mà ứng dụng yêu cầu không nhất thiết bằng lượng bộ nhớ hệ thống phải dành.

## 8. Fragmentation và tái sử dụng vùng nhớ

**Fragmentation** (phân mảnh) là hiện tượng bộ nhớ trống không được sử dụng hiệu quả do cách các vùng được cấp và thu hồi.

### 8.1. Phân mảnh nội bộ

Phân mảnh nội bộ xảy ra khi block được cấp lớn hơn payload cần thiết. Ví dụ allocator làm tròn yêu cầu 33 byte lên block 48 byte; phần chênh lệch không được dùng cho payload khác trong block đó.

### 8.2. Phân mảnh bên ngoài

Phân mảnh bên ngoài xảy ra khi tổng dung lượng trống đủ lớn nhưng bị chia thành nhiều khoảng rời rạc, không có khoảng liên tục đủ lớn cho một yêu cầu cụ thể trong allocator không thể ghép chúng.

```mermaid
flowchart TB
    A["Bộ nhớ ban đầu: một vùng trống lớn"] --> B["Cấp phát A, B, C"]
    B --> C["Giải phóng A và C"]
    C --> D["Có nhiều khoảng trống nhỏ xen giữa block đang dùng"]
    D --> E["Yêu cầu lớn có thể không tìm được vùng phù hợp"]
```

Mô hình phân mảnh phụ thuộc allocator và loại vùng nhớ. Hệ thống dùng trang ảo có thể ánh xạ nhiều trang vật lý rời rạc vào vùng địa chỉ ảo liên tục, nhưng allocator bên trong vẫn có thể gặp phân mảnh theo block.

### 8.3. Cách giảm phân mảnh

- Dùng pool cho các đối tượng cùng kích thước hoặc cùng lớp kích thước.
- Dùng arena/region cho các đối tượng có vòng đời giống nhau.
- Tránh tạo và hủy quá nhiều đối tượng nhỏ có thời gian sống xen kẽ.
- Tái sử dụng bộ đệm khi phù hợp.
- Chọn cấu trúc dữ liệu có layout phù hợp với mẫu truy cập.
- Theo dõi kích thước yêu cầu và phân bố thời gian sống thực tế.

Không có kỹ thuật nào loại bỏ mọi loại phân mảnh. Pool có thể gây lãng phí nội bộ nếu phần tử ít dùng; arena có thể giữ cả vùng lớn cho tới khi reset.

## 9. Arena, pool và region allocation

Ngoài cấp phát từng đối tượng từ heap chung, runtime có thể dùng các mô hình cấp phát theo nhóm để đơn giản hóa vòng đời.

### 9.1. Arena allocation

**Arena** là vùng nhớ được quản lý như một đơn vị. Nhiều đối tượng được cấp phát từ arena; khi giai đoạn công việc kết thúc, toàn bộ arena có thể được reset hoặc thu hồi.

Phù hợp khi nhiều đối tượng có cùng thời gian sống, ví dụ:
- Một request xử lý dữ liệu.
- Một lượt parse tài liệu.
- Một lần biên dịch hoặc phân tích.
- Một batch công việc.

Ưu điểm là giảm chi phí giải phóng từng đối tượng và làm rõ mốc kết thúc. Đổi lại, đối tượng không thể sống lâu hơn arena nếu không được chuyển/copy sang vùng khác.

### 9.2. Pool allocation

**Pool** giữ một tập block có kích thước hoặc loại tương tự để cấp phát và tái sử dụng nhanh. Nó phù hợp với đối tượng nhỏ, số lượng lớn và có vòng đời lặp lại.

Ưu điểm:
- Giảm chi phí tìm kiếm block tổng quát.
- Dự đoán dung lượng và độ trễ tốt hơn.
- Hạn chế một số dạng phân mảnh bên ngoài trong pool đồng kích thước.

Hạn chế:
- Pool có dung lượng giới hạn.
- Block không dùng vẫn chiếm chỗ.
- Cần xử lý đồng bộ khi nhiều luồng cùng cấp phát.
- Pool hết chỗ phải có chính sách rõ: từ chối, chờ hoặc mở rộng.

### 9.3. Region allocation

**Region** quản lý một nhóm đối tượng theo phạm vi hoặc phase. Các đối tượng được thu hồi cùng lúc khi region hết thời gian sống. Đây là cách phù hợp khi có ranh giới rõ giữa các giai đoạn xử lý.

### 9.4. So sánh

| Mô hình | Đơn vị cấp phát | Đơn vị thu hồi | Phù hợp |
| --- | --- | --- | --- |
| General heap | Đối tượng/block riêng. | Từng block hoặc qua GC. | Thời gian sống đa dạng. |
| Arena | Đối tượng nhỏ trong một vùng. | Toàn arena hoặc checkpoint. | Đối tượng cùng phase/request. |
| Pool | Block từ một tập có sẵn. | Trả block về pool. | Đối tượng cùng lớp kích thước, tái sử dụng nhiều. |
| Region | Đối tượng trong một phạm vi. | Toàn region. | Nhóm dữ liệu có vòng đời chung. |

Arena, pool và region không phải "heap khác tên" trong mọi hệ thống; chúng là các chính sách quản lý vùng nhớ với đặc điểm vòng đời và cấp phát riêng.

## 10. Ai quản lý việc thu hồi bộ nhớ?

Cấp phát và thu hồi có thể do nhiều chủ thể đảm nhận.

### 10.1. Quản lý tường minh

Ứng dụng hoặc thành phần sở hữu yêu cầu cấp phát và phải gọi thao tác giải phóng khi không còn dùng. Cơ chế này cho phép kiểm soát rõ thời điểm thu hồi nhưng dễ sai nếu có nhiều đường thoát hoặc nhiều bên cùng giữ tham chiếu.

Một quy tắc hữu ích:
- Thành phần tạo đối tượng xác định owner.
- Quyền sở hữu có thể được chuyển giao theo hợp đồng.
- Người mượn đối tượng không tự giải phóng nếu không được ủy quyền.
- Khi hủy, phải chắc chắn không còn người dùng hợp lệ.

### 10.2. Reference counting

**Reference counting** theo dõi số tham chiếu đang giữ một đối tượng. Khi số đếm về 0, đối tượng có thể được giải phóng.

Ưu điểm là thời điểm thu hồi thường gần với lúc tham chiếu cuối cùng biến mất. Hạn chế gồm:
- Chi phí cập nhật bộ đếm.
- Tranh chấp khi nhiều luồng cùng thay đổi tham chiếu.
- Chu kỳ tham chiếu có thể khiến đối tượng không bao giờ về 0 nếu không có cơ chế xử lý chu kỳ.
- Tham chiếu yếu hoặc cấu trúc đặc biệt có thể cần quy tắc riêng.

### 10.3. Garbage collection

**Garbage collection (GC)** tự động xác định một số đối tượng không còn reachable từ các gốc được runtime xem xét và thu hồi chúng. GC giảm gánh nặng giải phóng tường minh, nhưng không đồng nghĩa mọi tài nguyên đều tự đóng đúng lúc.

GC có thể thu hồi bộ nhớ đối tượng, nhưng tệp, socket, khóa, giao dịch hoặc tài nguyên hệ thống thường vẫn cần đóng theo giao thức rõ ràng. Thời điểm GC chạy cũng có thể không xác định chính xác.

### 10.4. So sánh quản lý vòng đời

| Cơ chế | Ai quyết định thu hồi? | Điểm mạnh | Rủi ro/đánh đổi |
| --- | --- | --- | --- |
| Explicit release | Ứng dụng/owner. | Kiểm soát thời điểm. | Leak, double free, use-after-free. |
| Reference counting | Bộ quản lý tham chiếu khi count về 0. | Thu hồi tương đối kịp thời. | Chu kỳ, contention, chi phí cập nhật. |
| Garbage collection | Runtime theo khả năng reachable và chính sách. | Giảm lỗi giải phóng tường minh. | Pause/CPU/memory overhead; không quản lý mọi tài nguyên ngoài heap. |
| Arena/region reset | Chủ sở hữu phase hoặc region. | Thu hồi hàng loạt, đơn giản. | Không thể giữ riêng một đối tượng sau khi reset nếu chưa chuyển vùng. |
| Pool return | Thành phần trả block về pool. | Tái sử dụng nhanh. | Quên trả, trả nhầm hoặc dùng sau khi trả. |

## 11. Lỗi vòng đời bộ nhớ thường gặp

### 11.1. Memory leak

**Memory leak** xảy ra khi bộ nhớ không còn cần thiết nhưng vẫn bị giữ hoặc không có đường thu hồi. Ví dụ một cache tăng không giới hạn, hoặc mỗi request cấp phát một đối tượng rồi quên giải phóng.

Dấu hiệu có thể là mức dùng bộ nhớ tăng theo thời gian hoặc theo số request. Nhưng tăng bộ nhớ không tự chứng minh leak; allocator có thể giữ vùng trống để tái sử dụng, cache có thể tăng có chủ đích hoặc GC chưa chạy.

### 11.2. Use-after-free

**Use-after-free** là tiếp tục truy cập vùng nhớ sau khi nó đã được giải phóng hoặc trả về allocator. Vùng đó có thể đã được tái sử dụng cho đối tượng khác, khiến lỗi khó tái hiện và có nguy cơ bảo mật.

### 11.3. Double free

**Double free** xảy ra khi cùng một vùng bị giải phóng nhiều lần theo API yêu cầu một lần giải phóng duy nhất. Điều này có thể làm hỏng metadata allocator hoặc tạo trạng thái quản lý không nhất quán.

### 11.4. Dangling reference

**Dangling reference** là tham chiếu còn tồn tại nhưng đối tượng đích đã hết thời gian sống. Nó có thể xảy ra khi trả về tham chiếu tới frame đã kết thúc, giữ con trỏ tới object đã giải phóng hoặc truy cập vùng nhớ đã bị unmap.

### 11.5. Stack overflow

Stack overflow có thể do:
- Đệ quy quá sâu hoặc không kết thúc.
- Chuỗi lời gọi quá dài.
- Frame lớn.
- Stack mỗi luồng quá nhỏ so với nhu cầu.
- Nhiều lớp gọi thư viện/runtime cộng dồn.

Tăng stack limit có thể giúp một trường hợp có độ sâu hợp lệ đã biết, nhưng không sửa được đệ quy vô hạn hoặc thiết kế dùng stack không kiểm soát.

### 11.6. Allocation failure

Yêu cầu cấp phát động có thể thất bại vì:
- Hạn mức bộ nhớ.
- Không đủ vùng phù hợp.
- Phân mảnh hoặc giới hạn address space.
- Quota của container/host.
- Chính sách hệ thống hoặc lỗi allocator.

Ứng dụng cần xác định hành vi khi cấp phát thất bại: từ chối công việc, giảm kích thước, giải phóng cache, thử lại có giới hạn hoặc kết thúc có kiểm soát. Không nên tiếp tục dùng một con trỏ/handle không hợp lệ sau lỗi cấp phát.

## 12. Chọn mô hình cấp phát theo vòng đời

Đặt câu hỏi về dữ liệu trước khi chọn vùng nhớ:

1. Kích thước có biết trước không?
2. Dữ liệu cần sống bao lâu?
3. Có bao nhiêu thành phần/luồng truy cập?
4. Ai chịu trách nhiệm thu hồi?
5. Nếu cấp phát thất bại thì xử lý ra sao?
6. Có cần chia sẻ qua ranh giới tiến trình hoặc máy không?
7. Có giới hạn thời gian đáp ứng hoặc ngân sách bộ nhớ không?

### 12.1. Bảng gợi ý lựa chọn

| Nhu cầu | Mô hình thường phù hợp | Lý do |
| --- | --- | --- |
| Bảng hằng dùng suốt tiến trình | Vùng tĩnh/readonly | Kích thước và vòng đời ổn định. |
| Tham số và dữ liệu tạm của lời gọi | Stack/call frame | Vòng đời trùng với lời gọi. |
| Đối tượng cần tồn tại sau khi hàm trả về | Dynamic storage | Không phụ thuộc frame tạo ra. |
| Nhiều đối tượng cùng kết thúc sau một request | Arena/region | Thu hồi theo phase. |
| Nhiều block nhỏ cùng kích thước, tái sử dụng liên tục | Pool | Cấp phát/thu hồi nhanh và dự đoán hơn. |
| Dữ liệu cần chia sẻ giữa các luồng | Heap/region hoặc shared object có đồng bộ | Vòng đời vượt một frame; cần ownership và synchronization. |
| Dữ liệu cần chia sẻ giữa tiến trình | Shared memory hoặc IPC | Cần cơ chế liên tiến trình, không chỉ con trỏ nội bộ. |
| Đối tượng có nhiều đường tham chiếu và runtime hỗ trợ GC | GC-managed storage | Runtime theo dõi reachability. |

Đây là gợi ý, không phải quy tắc tuyệt đối. Một đối tượng có thể được cấp phát trong arena nhưng được tham chiếu từ nhiều luồng; khi đó vẫn cần đồng bộ và không được reset arena trước khi mọi luồng ngừng sử dụng.

### 12.2. Ví dụ: xử lý một yêu cầu

Một dịch vụ nhận request và tạo báo cáo:
- Cấu hình chung có thể ở vùng tĩnh hoặc đối tượng sống suốt tiến trình.
- Trạng thái tạm trong một hàm kiểm tra có thể nằm trong call frame.
- Cây parse và các nút trung gian có thể nằm trong arena riêng của request.
- Báo cáo cần trả về hoặc lưu sau khi request kết thúc phải được chuyển sang vùng có vòng đời dài hơn.
- Socket và file handle cần đóng theo giao thức tài nguyên, không chỉ chờ GC thu hồi bộ nhớ.

### 12.3. Sơ đồ vòng đời kết hợp

```mermaid
flowchart TD
    A["Tiến trình khởi tạo"] --> S["Vùng tĩnh: cấu hình / bảng hằng"]
    S --> B["Nhận một request"]
    B --> C["Frame của lời gọi: tham số / biến tạm"]
    B --> D["Arena hoặc heap: dữ liệu request"]
    D --> E["Xử lý và tạo kết quả"]
    E --> F["Chuyển kết quả sang vùng có vòng đời phù hợp"]
    F --> G["Kết thúc request"]
    G --> H["Thu hồi frame và reset/release dữ liệu tạm"]
    H --> B
    S --> Z["Tiến trình kết thúc"]
    Z --> X["Thu hồi vùng gắn với tiến trình"]
```

Sơ đồ cho thấy một tiến trình có thể dùng đồng thời cả ba mô hình. Vùng tĩnh tồn tại qua nhiều request; frame được tạo/thu hồi theo lời gọi; vùng request được thu hồi khi phase kết thúc; kết quả được giữ lại theo chính sách lưu trữ.

## 13. Đo lường và quan sát bộ nhớ

Muốn đánh giá mô hình cấp phát, cần phân biệt các số liệu:

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Virtual address space / virtual size | Tổng vùng địa chỉ ảo được ánh xạ hoặc dành chỗ theo cách đo của công cụ. | Không đồng nghĩa lượng RAM vật lý đang dùng. |
| RSS / resident memory | Các trang đang cư trú trong RAM theo cách đo của hệ điều hành. | Có thể gồm trang chia sẻ; cách tính khác nhau giữa công cụ. |
| Private bytes / private memory | Vùng được tính là riêng cho tiến trình theo định nghĩa nền tảng. | Không đồng nhất với mọi số liệu heap. |
| Heap committed/allocated | Dung lượng allocator hoặc runtime đã cam kết/đang quản lý. | Có thể lớn hơn payload còn sống. |
| Live objects / live bytes | Đối tượng được runtime xem là còn sống. | Chỉ có ý nghĩa theo cơ chế quản lý cụ thể. |
| Stack reservation/usage | Dung lượng stack được dành hoặc đã dùng. | Có thể có số liệu khác nhau cho từng luồng. |
| Allocation rate | Tốc độ cấp phát trong một đơn vị thời gian. | Tốc độ cao không tự chứng minh leak. |
| Fragmentation | Phần dung lượng bị lãng phí do layout/block không phù hợp. | Cần công cụ hoặc ước lượng phù hợp allocator. |

### 13.1. Phân biệt tăng bộ nhớ với leak

Một tiến trình có thể tăng mức dùng bộ nhớ vì:
- Cache đang được làm nóng.
- Allocator giữ block trống để tái sử dụng.
- GC chưa thu gom hoặc chu kỳ thu gom chưa tới.
- Tải công việc tăng và số đối tượng sống thực sự tăng.
- Có leak do mất tham chiếu thu hồi.

Cách kiểm tra:
1. Đo ở tải và chu kỳ lặp tương đương.
2. Theo dõi live objects/bytes nếu runtime hỗ trợ.
3. Quan sát số lượng đối tượng sau khi công việc hoàn tất và sau giai đoạn cleanup/GC thích hợp.
4. Kiểm tra số handle, socket, thread và vùng ánh xạ, không chỉ heap.
5. So sánh xu hướng theo thời gian thay vì một ảnh chụp đơn lẻ.

### 13.2. Kiểm thử biên

- Đầu vào rỗng và đầu vào tối thiểu.
- Đầu vào lớn nhất được hỗ trợ.
- Nhiều request đồng thời.
- Cấp phát thất bại hoặc gần giới hạn.
- Hủy request trong khi còn vùng động.
- Shutdown khi còn đối tượng/handle đang dùng.
- Tạo và thu hồi lặp nhiều lần để phát hiện xu hướng tăng bất thường.

## 14. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Cấp phát tĩnh nghĩa là địa chỉ vật lý cố định." | Nó nói về cách bố trí/thời gian sống; địa chỉ ảo vẫn có thể được loader ánh xạ hoặc tái định vị. |
| "Liên kết tĩnh đồng nghĩa cấp phát tĩnh." | Liên kết tĩnh là cách kết hợp mã; cấp phát tĩnh là mô hình lưu trữ dữ liệu. |
| "Mọi biến cục bộ đều nằm trên stack." | Compiler có thể dùng thanh ghi, tối ưu hoặc đặt dữ liệu theo cơ chế khác. |
| "Dữ liệu trong stack luôn nhỏ." | Frame có thể lớn; dữ liệu cục bộ lớn và chuỗi gọi sâu có thể làm cạn stack. |
| "Heap là bộ nhớ vô hạn." | Heap bị giới hạn bởi address space, RAM, quota và chính sách hệ thống. |
| "Cấp phát động luôn chậm." | Chi phí phụ thuộc allocator, mẫu cấp phát và cache; một số pool/arena rất hiệu quả. |
| "Giải phóng đối tượng đồng nghĩa trả RAM ngay cho OS." | Allocator có thể giữ vùng trống để tái sử dụng; trang có thể chỉ được trả theo chính sách khác. |
| "GC nghĩa là không cần quản lý tài nguyên." | GC quản lý đối tượng bộ nhớ; file, socket, khóa và giao dịch vẫn cần cleanup theo hợp đồng. |
| "Tăng stack limit giải quyết mọi lỗi đệ quy." | Đệ quy vô hạn hoặc độ sâu không giới hạn vẫn có thể vượt giới hạn mới. |
| "Scope kết thúc thì mọi đối tượng được tham chiếu cũng mất." | Scope, lifetime và ownership là các khái niệm khác nhau. |
| "Arena luôn tiết kiệm bộ nhớ hơn heap." | Arena hiệu quả khi thời gian sống đồng nhất; giữ một đối tượng lâu có thể khiến cả vùng không được thu hồi. |
| "Tổng payload bằng bộ nhớ tiến trình dùng." | Metadata, alignment, padding, allocator reserve và shared pages làm số liệu khác nhau. |

## 15. Bài tập tự kiểm tra

### Bài 1. Chọn mô hình cấp phát

Một chương trình có:
- Bảng mã trạng thái không thay đổi trong toàn tiến trình.
- Biến tạm chỉ dùng trong một lời gọi.
- Danh sách kết quả cần trả về sau khi lời gọi kết thúc.

Hãy chọn mô hình lưu trữ cho từng nhóm và giải thích theo vòng đời.

**Gợi ý:** Bảng mã phù hợp vùng tĩnh/readonly; biến tạm phù hợp call frame; danh sách kết quả cần vùng có thời gian sống vượt lời gọi, thường là dynamic storage hoặc cơ chế trả quyền sở hữu khác.

### Bài 2. Frame và tham chiếu treo

Một hàm tạo một cấu trúc tạm trong frame rồi trả về tham chiếu tới nó. Vì sao việc dùng tham chiếu sau khi hàm kết thúc có thể sai?

**Gợi ý:** Frame có thể được thu hồi/tái sử dụng. Tham chiếu còn tồn tại nhưng vùng nhớ không còn thuộc đối tượng ban đầu; đây là dangling reference/use-after-return.

### Bài 3. Stack hay heap?

Một cấu trúc có kích thước phụ thuộc tệp đầu vào và cần được nhiều hàm sử dụng qua nhiều giai đoạn. Nêu các yếu tố quyết định việc dùng stack, heap hoặc arena.

**Gợi ý:** Xét kích thước tối đa, độ sâu gọi, thời gian sống, số nơi giữ tham chiếu, ngân sách stack, chi phí cấp phát và khả năng thu hồi theo phase.

### Bài 4. Phân mảnh

Allocator có tổng dung lượng trống 1 MB nhưng không cấp được một block liên tục 600 KB. Giải thích tình huống có thể xảy ra và cách giảm rủi ro.

**Gợi ý:** Vùng trống có thể bị phân mảnh bên ngoài. Có thể dùng pool/arena, giảm mẫu cấp phát xen kẽ, gộp block hoặc dùng cơ chế ánh xạ trang phù hợp nếu allocator hỗ trợ.

### Bài 5. GC và tài nguyên ngoài bộ nhớ

Một đối tượng giữ socket nhưng không còn tham chiếu từ ứng dụng. Vì sao không nên chỉ chờ GC để đóng socket đúng thời điểm?

**Gợi ý:** Thời điểm GC không xác định và GC thường quản lý bộ nhớ đối tượng chứ không đảm bảo đóng tài nguyên hệ thống theo thời hạn. Cần giao thức close/dispose hoặc owner quản lý rõ.

### Bài 6. Arena theo request

Một dịch vụ cấp phát hàng nghìn đối tượng tạm cho mỗi request, tất cả không còn cần sau khi trả response. Arena có thể giúp gì và cần tránh lỗi nào?

**Gợi ý:** Có thể cấp phát nhanh và thu hồi cả nhóm sau request. Không được để response hoặc tác vụ nền giữ tham chiếu tới đối tượng trong arena sau khi reset; phải chuyển/copy dữ liệu cần sống lâu hơn.

## Ghi nhớ

- **Cấp phát tĩnh** phù hợp dữ liệu có kích thước và vòng đời dài, thường gắn với tiến trình hoặc mô-đun.
- **Cấp phát theo khung gọi** phù hợp trạng thái tạm của lời gọi; frame thường được thu hồi khi lời gọi kết thúc.
- **Cấp phát động** cho phép kích thước và thời gian sống linh hoạt, nhưng cần allocator và quy tắc thu hồi.
- Stack, heap, vùng tĩnh, arena và pool là các mô hình quản lý; không phải mọi runtime đều có bố trí vật lý giống nhau.
- Scope, lifetime, ownership và visibility là các khái niệm khác nhau; không suy ra vòng đời đối tượng chỉ từ phạm vi tên.
- Alignment, padding và metadata allocator khiến dung lượng thực tế có thể lớn hơn payload được yêu cầu.
- Fragmentation, allocation failure, leak, double free, dangling reference và stack overflow là những rủi ro cần dự trù.
- Reference counting, garbage collection, explicit release, arena reset và pool return có hợp đồng thu hồi khác nhau.
- Chọn mô hình cấp phát theo kích thước, vòng đời, số bên truy cập, ngân sách bộ nhớ và cách xử lý lỗi.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
