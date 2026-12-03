# Tệp đối tượng, tệp thực thi và thư viện chia sẻ

Khi xây dựng một chương trình, mã nguồn thường không chuyển thẳng thành một tiến trình đang chạy. Giữa lúc viết mã và lúc hệ điều hành thực thi có thể tồn tại nhiều **tạo tác** (*artifacts*): tệp đối tượng chứa mã máy chưa liên kết hoàn chỉnh, tệp thực thi đã được chuẩn bị để khởi chạy, thư viện cung cấp mã dùng chung và các tệp phụ trợ. Hiểu mục đích của từng tạo tác giúp trả lời những câu hỏi rất thực tế: Vì sao biên dịch một tệp thành công nhưng chưa thể chạy? Vì sao tệp thực thi tồn tại mà hệ thống vẫn báo thiếu thư viện? Vì sao thay một thư viện khiến ứng dụng ngừng hoạt động?

Bài thuộc chương **Mã và tạo tác** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Theo phạm vi module, *runtime* là các cơ chế giúp **chương trình và phần mềm nói chung** thực thi, không chỉ runtime của một ngôn ngữ cụ thể. Các ví dụ bên dưới chủ yếu dùng đường đi của chương trình **native** vì ba loại tạo tác này thể hiện rõ ở đó. Khi cần, bài cũng phân biệt với chương trình dùng bytecode, trình thông dịch và máy ảo ứng dụng, để không nhầm một quy trình phổ biến thành quy tắc cho mọi phần mềm.

Sau bài học, bạn có thể:

- Phân biệt **tệp đối tượng**, **tệp thực thi** và **thư viện chia sẻ** theo nội dung, mục đích và thời điểm sử dụng.
- Giải thích công việc của **trình biên dịch**, **trình liên kết** (*linker*) và **bộ nạp** (*loader*).
- Nhận diện **ký hiệu** (*symbol*), **tham chiếu chưa giải quyết**, **tái định vị** (*relocation*) và **phụ thuộc động** (*dynamic dependency*).
- Hiểu vì sao phần mềm cần phù hợp **kiến trúc CPU, định dạng tệp, ABI, hệ điều hành và phiên bản thư viện**.
- Phân loại những lỗi thường gặp ở giai đoạn xây dựng, nạp chương trình và thực thi.

## 1. Bức tranh tổng thể: từ mã nguồn đến chương trình đang chạy

Một đường đi thường gặp khi tạo phần mềm native:

```mermaid
flowchart TD
    S["Mã nguồn và cấu hình build"] --> C["Biên dịch / hợp dịch"]
    C --> O1["Tệp đối tượng A"]
    C --> O2["Tệp đối tượng B"]
    O1 --> L["Liên kết (linker)"]
    O2 --> L
    ST["Thư viện tĩnh hoặc thông tin thư viện"] --> L
    L --> E["Tệp thực thi"]
    L --> SH["Thư viện chia sẻ do dự án tạo"]
    E --> OS["Bộ nạp và môi trường hệ điều hành"]
    DEP["Thư viện chia sẻ cần lúc chạy"] --> OS
    OS --> P["Tiến trình đang thực thi"]
```

Đây là **sơ đồ khái niệm**, không bắt buộc mọi dự án đi qua đúng các bước. Một chương trình có thể được dịch trực tiếp trong bộ nhớ, thực thi bằng trình thông dịch, sử dụng mã trung gian hoặc tải thêm mã khi đang chạy. Ngay cả trong hệ thống native, linker có thể nhận nhiều đối tượng đã biên dịch từ trước; thư viện chia sẻ cũng thường được tạo bằng một lần liên kết riêng.

Điểm quan trọng là ba việc khác nhau:

1. **Tạo mã:** chuyển hoặc biểu diễn các thao tác của chương trình thành dạng có thể được một bộ máy thực thi hiểu.
2. **Kết nối các phần:** giải quyết quan hệ giữa các đơn vị mã, dữ liệu và thư viện để tạo một tạo tác thích hợp cho việc nạp hoặc thực thi.
3. **Khởi chạy:** hệ điều hành và các thành phần runtime chuẩn bị tiến trình, bộ nhớ, các thư viện phụ thuộc rồi chuyển quyền điều khiển đến mã cần chạy.

### 1.1. Bảng phân biệt nhanh

| Tạo tác | Vai trò chủ yếu | Thường chứa gì? | Có thể tự chạy như một chương trình? |
|---|---|---|---|
| **Tệp đối tượng** (*object file*) | Đơn vị đầu ra trung gian của quá trình biên dịch/hợp dịch, phục vụ liên kết | Mã máy, dữ liệu, ký hiệu và thông tin tái định vị | **Thông thường không**; chưa có cấu trúc và phụ thuộc đầy đủ để khởi chạy độc lập |
| **Tệp thực thi** (*executable*) | Đầu vào cho cơ chế khởi chạy chương trình | Mã, dữ liệu, điểm bắt đầu, metadata nạp và thông tin phụ thuộc nếu cần | **Có**, khi tương thích với môi trường và đủ điều kiện khởi chạy |
| **Thư viện chia sẻ** (*shared library*) | Cung cấp chức năng cho một hay nhiều chương trình, được liên kết/nạp theo cơ chế động | Mã, dữ liệu, ký hiệu được xuất, metadata nạp và phụ thuộc của thư viện | **Không phải chương trình độc lập trong trường hợp thông thường**; có ngoại lệ về khả năng chạy trực tiếp của một số định dạng |

**Đuôi tên tệp không quyết định bản chất.** Trên các hệ thống và công cụ khác nhau, tệp đối tượng thường có đuôi `.o` hoặc `.obj`; thư viện chia sẻ có thể có đuôi `.so`, `.dll` hoặc `.dylib`; tệp thực thi có thể có đuôi `.exe` hoặc không có phần mở rộng. Muốn xác định chắc chắn, cần xem **định dạng bên trong**, loại tạo tác và mục đích mà hệ điều hành hoặc công cụ xử lý nó.

## 2. Tệp đối tượng: mã đã được tạo nhưng chưa hoàn tất liên kết

### 2.1. Vì sao cần tệp đối tượng?

Một dự án có thể có nhiều đơn vị mã:

```text
chinh      → định nghĩa chương trình chính; gọi xu_ly_du_lieu()
xu_ly      → định nghĩa xu_ly_du_lieu(); gọi ghi_nhat_ky()
nhat_ky    → định nghĩa ghi_nhat_ky()
```

Trình biên dịch có thể xử lý từng đơn vị riêng biệt, tạo ra các tệp đối tượng:

```text
chinh.obj       ─┐
xu_ly.obj       ─┼─→ liên kết → chuong_trinh_thuc_thi
nhat_ky.obj     ─┘
```

Khi biên dịch `chinh`, công cụ chưa nhất thiết biết mã máy cuối cùng của `xu_ly_du_lieu` sẽ nằm ở địa chỉ nào. Nó có thể ghi nhận một **tham chiếu đến ký hiệu** `xu_ly_du_lieu` để linker xử lý sau. Nhờ vậy, mỗi đơn vị có thể được xây dựng riêng, sau đó ghép lại. Cơ chế này hỗ trợ chia mô-đun, tái sử dụng mã và xây dựng tăng dần khi chỉ một số đơn vị thay đổi.

Không phải tệp đối tượng nào cũng được tạo từ một tệp nguồn duy nhất: một đơn vị biên dịch có thể gộp nhiều nguồn, hoặc công cụ có thể tạo ra một hay nhiều đối tượng từ đầu vào khác nhau. Ý tưởng cốt lõi là **đơn vị mã dùng làm đầu vào cho liên kết**.

### 2.2. Bên trong thường có gì?

Một tệp đối tượng native dạng *relocatable* thường chứa các phần logic như sau. Tên chính xác của từng phần phụ thuộc định dạng và bộ công cụ:

| Thành phần | Nội dung điển hình | Công dụng |
|---|---|---|
| **Mã lệnh** | Các chỉ lệnh máy của hàm hoặc thủ tục | Được đưa vào những vùng bộ nhớ có thể thực thi ở tạo tác cuối cùng |
| **Dữ liệu đã khởi tạo** | Biến hoặc cấu trúc có giá trị ban đầu | Được bố trí trong các vùng dữ liệu của tạo tác cuối |
| **Dữ liệu chỉ đọc** | Hằng số, bảng dữ liệu, chuỗi cố định | Có thể được ánh xạ với quyền phù hợp |
| **Dữ liệu chưa khởi tạo** | Yêu cầu dành không gian khi nạp/chạy | Thường không cần chứa toàn bộ các byte bằng không ngay trong tệp |
| **Bảng ký hiệu** | Tên hoặc định danh của hàm, biến, đối tượng; trạng thái được định nghĩa hay đang được tham chiếu | Giúp linker tìm nơi cung cấp và nơi sử dụng ký hiệu |
| **Thông tin tái định vị** | Những vị trí trong mã/dữ liệu cần điều chỉnh khi biết bố cục hoặc địa chỉ cuối | Cho phép kết nối các đơn vị mã trong bố cục mới |
| **Thông tin gỡ lỗi** (nếu có) | Liên hệ giữa lệnh máy, vị trí mã nguồn, tên hoặc kiểu dữ liệu | Hỗ trợ trình gỡ lỗi và chẩn đoán; có thể lưu tách riêng |

Đôi khi một định dạng dùng tên nhóm vùng như `.text`, `.data`, `.rodata` và `.bss`. Các tên đó **không phải giao diện chung bắt buộc** của mọi nền tảng. Một tệp đối tượng cũng có thể chứa mã trung gian thay vì chỉ lệnh máy đích cuối cùng, tùy công cụ và quy trình build.

### 2.3. Ký hiệu được định nghĩa và ký hiệu còn thiếu

*Symbol* là một định danh mà công cụ dùng để liên hệ các phần của chương trình. Xét ví dụ khái niệm:

```text
Tệp đối tượng A:
    định nghĩa: bat_dau
    tham chiếu: tinh_tong

Tệp đối tượng B:
    định nghĩa: tinh_tong
    tham chiếu: ghi_nhat_ky

Tệp đối tượng C:
    định nghĩa: ghi_nhat_ky
```

Ở mỗi tệp riêng lẻ, một số tham chiếu vẫn chưa có đích hoàn chỉnh. Khi liên kết, linker tìm định nghĩa phù hợp cho các tham chiếu, kiểm tra những quy tắc về phạm vi hiển thị và tính hợp lệ, sau đó tạo các ánh xạ cần thiết.

Hai kiểu vấn đề thường gặp:

- **Không tìm được ký hiệu:** mã A yêu cầu `tinh_tong` nhưng không có đầu vào nào cung cấp định nghĩa phù hợp. Linker có thể báo lỗi tương đương *undefined symbol/reference*.
- **Có nhiều định nghĩa xung đột:** các đầu vào có những ký hiệu mà theo quy tắc liên kết không được trùng. Linker có thể báo *duplicate symbol/multiple definition*.

Không phải mọi ký hiệu có cùng phạm vi liên kết. Nhiều định dạng và công cụ phân biệt ký hiệu nội bộ, ký hiệu được xuất và ký hiệu có quy tắc ưu tiên khác nhau. Một số tham chiếu cũng được cố ý để **bộ nạp động** giải quyết về sau.

### 2.4. Tái định vị là gì?

Giả sử tại thời điểm biên dịch, công cụ biết cần gọi `tinh_tong` nhưng chưa biết mã của hàm này sẽ được đặt tại địa chỉ nào trong tệp kết quả hoặc bộ nhớ lúc chạy. Nó có thể để lại một vị trí cần điều chỉnh cùng thông tin về ký hiệu và kiểu điều chỉnh.

```mermaid
flowchart LR
    A["Đối tượng A: vị trí gọi hàm chưa xác định hoàn chỉnh"] --> L["Linker: xác định bố cục và ký hiệu"]
    B["Đối tượng B: định nghĩa hàm"] --> L
    L --> C["Tạo tác đã liên kết: tham chiếu được giải quyết hoặc lưu lại cho bộ nạp"]
```

Thao tác sửa tham chiếu hoặc địa chỉ phù hợp với bố cục mới gọi là **relocation** (*tái định vị*). Tái định vị có thể diễn ra **khi liên kết**, **khi nạp**, hoặc theo cơ chế hỗ trợ của nền tảng; không nên giả định tất cả địa chỉ đều được cố định từ lúc build.

**Điểm mấu chốt:** một tệp đối tượng không thiếu giá trị vì chưa chạy trực tiếp được. Nó có giá trị như một **mảnh chương trình có thông tin để ghép nối**.

## 3. Tệp thực thi: tạo tác để khởi chạy chương trình

### 3.1. Điều gì khiến tệp thực thi khác tệp đối tượng?

Sau khi liên kết các đối tượng và những thành phần phụ thuộc theo cách phù hợp, công cụ có thể tạo **tệp thực thi**. Đối với chương trình native, tạo tác thường cung cấp cho bộ nạp các thông tin cần thiết để tạo một không gian thực thi hợp lệ:

- Kiến trúc máy và định dạng tệp.
- Các vùng mã/dữ liệu cần ánh xạ vào bộ nhớ cùng quyền truy cập.
- Điểm bắt đầu ở mức chương trình (*entry point*).
- Thông tin phụ thuộc vào thư viện dùng cơ chế liên kết động, nếu có.
- Metadata hỗ trợ tái định vị, bảo vệ và các hành vi nạp khác theo nền tảng.

Tệp thực thi **không nhất thiết phải chứa toàn bộ mã của mọi chức năng**. Một số chức năng có thể đã được ghép trực tiếp vào nó, còn chức năng khác sẽ được cung cấp bởi thư viện chia sẻ khi khởi chạy hoặc trong lúc chương trình chạy.

### 3.2. Điểm bắt đầu không nhất thiết là hàm “main” của mã nguồn

Một chương trình native thường có một điểm bắt đầu do định dạng thực thi và cơ chế nạp xác định. Mã ở điểm đó có thể thuộc **thư viện khởi động/runtime**, chịu trách nhiệm thiết lập ngữ cảnh chạy, chuẩn bị tham số và thực hiện khởi tạo trước khi gọi phần logic chính của ứng dụng.

Vì vậy, cần tách:

1. **Điểm bắt đầu cấp tệp thực thi:** địa chỉ hoặc cơ chế mà bộ nạp dùng để chuyển quyền điều khiển.
2. **Điểm bắt đầu logic ứng dụng:** hàm hoặc tác vụ chính mà người phát triển xem là nơi ứng dụng bắt đầu.

Hai điểm có thể liên hệ trực tiếp nhưng không bắt buộc trùng nhau. Với một chương trình do trình thông dịch hoặc VM ứng dụng quản lý, quy trình khởi chạy có thể chuyển qua chương trình chủ đó trước khi mã của ứng dụng được thực thi.

### 3.3. Tệp tồn tại không có nghĩa chạy được

Một tệp có cấu trúc thực thi hợp lệ vẫn có thể không khởi chạy thành công vì:

- Không phù hợp **kiến trúc CPU** hoặc **định dạng thực thi** mà hệ điều hành hỗ trợ.
- Thiếu quyền thực thi hoặc bị chính sách bảo mật từ chối.
- Thiếu bộ nạp/trình thông dịch được khai báo trong metadata.
- Không tìm được thư viện phụ thuộc, hoặc tìm được thư viện nhưng phiên bản/ký hiệu không tương thích.
- Thiếu cấu hình, tài nguyên, quyền truy cập thiết bị hoặc điều kiện vận hành khác.

Thậm chí tên tệp có đuôi `.exe` cũng không chứng minh nó khởi chạy được trên bất kỳ máy nào. Tương thích phải được kiểm tra **theo định dạng, kiến trúc, hệ điều hành và các phụ thuộc thực tế**.

### 3.4. “Executable” có thể được dùng theo hai nghĩa

Trong bài này, **tệp thực thi native** chủ yếu chỉ một định dạng nhị phân mà hệ điều hành/bộ nạp hiểu. Nhưng trong vận hành hằng ngày, người ta còn gọi **script** hay **gói chương trình chứa bytecode** là thứ “chạy được”.

Ví dụ, một script có thể được khởi chạy nhờ một trình thông dịch; một gói mã trung gian có thể được một máy ảo ứng dụng nạp và thực thi. Khi đó, tệp chứa mã ứng dụng **không nhất thiết là tệp thực thi native** như ở bảng đầu bài. Cần hỏi *ai đọc tệp, ai giải thích hoặc thực thi nội dung, và cơ chế nào tạo tiến trình đầu tiên?*

## 4. Thư viện chia sẻ: mã được nạp và sử dụng bởi chương trình khác

### 4.1. Chức năng và bản chất

Một **thư viện chia sẻ** (*shared library*, đôi khi gọi là *dynamic library*) là tạo tác cung cấp mã và/hoặc dữ liệu để một chương trình hoặc thư viện khác sử dụng thông qua cơ chế nạp/liên kết động của nền tảng.

Ví dụ hai chương trình cần cùng một chức năng xử lý hình ảnh:

```text
Trình xử lý ảnh A ──┐
                   ├──► thư viện xử lý ảnh dùng chung
Trình xử lý ảnh B ──┘
```

Hai chương trình có thể được build để **phụ thuộc** vào thư viện đó thay vì mỗi chương trình phải đưa toàn bộ bản sao mã thư viện vào tệp thực thi của mình. Khi chạy, hệ điều hành hoặc bộ nạp động có thể ánh xạ các trang mã phù hợp theo cơ chế chia sẻ bộ nhớ của nền tảng. Điều đó **có thể giảm việc nhân bản một số trang mã**, nhưng không đồng nghĩa mọi dữ liệu hay mọi trạng thái thư viện đều được dùng chung giữa các tiến trình.

Thư viện chia sẻ thường cung cấp những **ký hiệu được xuất** cho bên sử dụng, như hàm hoặc biến, theo các quy tắc của định dạng và ABI. Nó cũng có thể phụ thuộc vào những thư viện chia sẻ khác.

### 4.2. Khác biệt với thư viện tĩnh

Để hiểu thư viện chia sẻ, cần biết một kiểu tạo tác gần tên nhưng khác cơ chế: **thư viện tĩnh** (*static library*). Thư viện tĩnh thường là một **kho lưu trữ các tệp đối tượng** để linker chọn và ghép những phần cần thiết vào đầu ra.

| Khía cạnh | Thư viện tĩnh | Thư viện chia sẻ |
|---|---|---|
| Thời điểm lấy mã | Thường trong bước liên kết/build | Có thể được nạp khi khởi chạy hoặc chủ động nạp trong lúc chạy |
| Mã nằm ở đâu trong kết quả? | Phần được chọn thường trở thành một phần của tạo tác đã liên kết | Được giữ trong tạo tác thư viện riêng và liên kết/nạp theo cơ chế động |
| Cập nhật thư viện sau build | Thường cần liên kết lại ứng dụng để đưa mã mới vào | Có thể thay thư viện độc lập nếu duy trì tương thích và tuân thủ cách triển khai |
| Phụ thuộc lúc chạy | Không cần chính tệp kho thư viện tĩnh để thực thi; ứng dụng vẫn có thể phụ thuộc động vào thành phần khác | Thư viện cần sẵn có theo cơ chế tìm kiếm/nạp, trừ trường hợp khác do công cụ/nền tảng hỗ trợ |
| Tác động đến kích thước và bộ nhớ | Có thể tăng mã chứa trong đầu ra khi dùng nhiều chương trình | Có cơ hội chia sẻ trang mã và tránh sao chép một số thành phần; cần metadata/chi phí nạp động |
| Rủi ro phiên bản | Mã thư viện đã gắn với lần build | Có thể phát sinh lỗi tìm kiếm thư viện, thay đổi ABI hoặc xung đột phiên bản lúc chạy |

Các nhận định trên là **xu hướng phổ biến**, không phải lời đảm bảo: linker có thể loại bỏ mã không dùng, gộp các phần giống nhau hoặc sử dụng cách đóng gói đặc thù.

Một số hậu tố tệp thường gặp:

| Hệ sinh thái định dạng | Tệp đối tượng | Tệp thực thi | Thư viện tĩnh | Thư viện chia sẻ |
|---|---|---|---|---|
| ELF thường gặp ở Linux và một số Unix-like | `.o` | Có thể không có hậu tố | `.a` | `.so` và tên có số phiên bản |
| PE/COFF thường gặp ở Windows | `.obj` | `.exe` | `.lib` | `.dll` |
| Mach-O thường gặp ở macOS | `.o` | Có thể không có hậu tố | `.a` | `.dylib` |

**Lưu ý với `.lib` trên Windows:** cùng hậu tố này có thể biểu thị **thư viện tĩnh** hoặc **import library** dùng để liên kết tới một thư viện động. Cần xem nội dung và mục đích của tệp; không suy ra cơ chế từ phần mở rộng.

### 4.3. Liên kết động: trước lúc chạy hay trong lúc chạy?

Hai cách sử dụng thư viện chia sẻ phổ biến:

**Phụ thuộc được khai báo lúc liên kết:** khi build, linker ghi các thông tin liên quan vào tạo tác đầu ra; khi chương trình bắt đầu, bộ nạp động xác định và nạp các phụ thuộc theo quy tắc nền tảng. Có môi trường giải quyết một phần ký hiệu ngay khi nạp, có môi trường hỗ trợ trì hoãn một số giải quyết tới khi sử dụng.

**Nạp chủ động khi chương trình đã chạy:** ứng dụng yêu cầu nạp thư viện hoặc plugin theo tên/đường dẫn qua API tương ứng, sau đó tìm những ký hiệu cần dùng. Nếu thư viện chưa hiện diện hoặc không đáp ứng hợp đồng, ứng dụng có thể nhận lỗi lúc này thay vì khi khởi chạy.

```mermaid
flowchart TD
    E["Tệp thực thi"] --> START["Khởi tạo tiến trình / nạp phụ thuộc khai báo"]
    D["Thư viện chia sẻ có sẵn"] --> START
    START --> RUN["Mã ứng dụng đang chạy"]
    RUN --> Q{"Cần plugin tùy chọn?"}
    Q -- "Có" --> LOAD["Yêu cầu nạp thư viện trong lúc chạy"]
    LOAD --> RES{"Nạp và tìm ký hiệu thành công?"}
    RES -- "Có" --> CALL["Gọi chức năng plugin"]
    RES -- "Không" --> ERR["Xử lý lỗi và chọn phương án khác"]
    Q -- "Không" --> CONT["Tiếp tục xử lý"]
```

Sự phân biệt này giúp giải thích vì sao một ứng dụng **khởi động được nhưng đến khi dùng một tính năng cụ thể mới lỗi vì thiếu plugin**.

### 4.4. Thư viện chia sẻ không đồng nghĩa mọi trạng thái được chia sẻ

Tên “chia sẻ” thường nói tới khả năng **sử dụng cùng một tạo tác và có thể chia sẻ các trang mã được ánh xạ**. Trạng thái của biến, heap, tệp đang mở và tài nguyên gắn với mỗi tiến trình vẫn có quy tắc sở hữu riêng. Trong trường hợp thông thường, tiến trình A và B cùng nạp một thư viện không có nghĩa biến nội bộ hoặc heap của hai tiến trình trở thành một bộ nhớ chung tự động.

Nếu ứng dụng cần chia sẻ **dữ liệu giữa các tiến trình**, đó là vấn đề khác: phải thiết kế cơ chế giao tiếp hoặc bộ nhớ chia sẻ phù hợp. Không nên coi dùng chung thư viện là một giải pháp truyền trạng thái.

## 5. Trình liên kết: ghép các mảnh thành tạo tác

**Linker** là công cụ hoặc thành phần kết nối các đối tượng và các thư viện theo hợp đồng của định dạng và môi trường đích. Có nhiều loại linker và nhiều thời điểm liên kết khác nhau, nhưng với quy trình native thông thường, nó giải quyết những việc sau:

1. **Tập hợp đầu vào:** các tệp đối tượng, kho thư viện tĩnh và thông tin để sử dụng thư viện động.
2. **Giải quyết ký hiệu:** xác định nơi cung cấp cho các tham chiếu cần liên kết, áp dụng phạm vi hiển thị, quy tắc ưu tiên và xử lý xung đột theo công cụ.
3. **Sắp xếp nội dung:** xây bố cục mã, dữ liệu và các cấu trúc của tệp kết quả.
4. **Xử lý tái định vị:** điều chỉnh các tham chiếu đã biết hoặc tạo các mục thông tin để bộ nạp động xử lý về sau.
5. **Ghi tạo tác đầu ra:** có thể là tệp thực thi, thư viện chia sẻ hoặc một dạng trung gian đã liên kết.

### 5.1. Ví dụ từ ba tệp đối tượng

Giả sử một chương trình quản lý tài liệu gồm:

```text
app.o:
    định nghĩa: diem_bat_dau
    cần: doc_tai_lieu, ghi_log

document.o:
    định nghĩa: doc_tai_lieu
    cần: giai_ma

logger.o:
    định nghĩa: ghi_log
```

Một thư viện chia sẻ mang tên `libcodec` cung cấp `giai_ma`. Linker có thể ghép `app.o`, `document.o`, `logger.o` rồi ghi thông tin phụ thuộc động đến `libcodec`. Sau khi liên kết, chương trình có thể vẫn cần thư viện này khi chạy.

Điều dễ nhầm là:

- **Build thành công** xác nhận linker đã tạo kết quả hợp lệ theo các đầu vào và quy tắc đang dùng.
- **Khởi chạy thành công** còn cần bộ nạp tìm được thư viện tương thích ở **máy đang chạy**, cùng các điều kiện hệ điều hành và quyền.

Nếu thư viện không tồn tại ở máy đích, ứng dụng có thể không khởi động dù tệp thực thi hoàn toàn không bị thay đổi.

### 5.2. Không phải mọi tham chiếu đều cần giải quyết khi build

Một tạo tác liên kết động có thể lưu lại thông tin ký hiệu/phụ thuộc cho bộ nạp xử lý theo cơ chế hệ thống. Một ứng dụng dùng plugin có thể chỉ biết **giao diện và tên ký hiệu mong đợi**, còn quyết định chọn plugin cụ thể khi chạy. Điều này cho phép cấu hình và mở rộng linh hoạt, đồng thời tạo ra khả năng thất bại **muộn**.

Do đó, cần phân biệt:

- **Lỗi thời điểm liên kết:** thiếu định nghĩa hoặc xung đột ký hiệu mà linker bắt buộc phải giải quyết.
- **Lỗi thời điểm nạp:** không thể tìm/nạp thư viện, không thỏa phụ thuộc hoặc không tương thích theo quy tắc nền tảng.
- **Lỗi thời điểm gọi:** thư viện nạp được nhưng một API/plugin cụ thể không có, hoặc chức năng chạy thất bại.

## 6. Bộ nạp và runtime: từ tệp trên đĩa thành tiến trình

Tệp thực thi là **dữ liệu được lưu trữ**; tiến trình là **một trường hợp thực thi với trạng thái sống**. Để đi từ tệp sang tiến trình, cần bộ nạp hệ điều hành, các thành phần hỗ trợ thực thi và runtime ứng dụng nếu kiến trúc yêu cầu.

### 6.1. Khởi chạy theo từng bước khái niệm

1. Người dùng hoặc dịch vụ quản lý yêu cầu khởi chạy một tệp.
2. Hệ điều hành kiểm tra quyền, nhận dạng định dạng và kiến trúc phù hợp, rồi chuẩn bị một tiến trình hoặc môi trường thực thi mới.
3. Bộ nạp ánh xạ các vùng mã/dữ liệu vào **không gian địa chỉ ảo**, thiết lập quyền truy cập và thông tin ban đầu. Dữ liệu không nhất thiết được đọc toàn bộ vào RAM ngay lập tức; nhiều hệ thống nạp theo nhu cầu.
4. Nếu tạo tác cần thư viện động, cơ chế nạp xác định phụ thuộc và ánh xạ chúng, thực hiện các công việc liên quan đến ký hiệu và tái định vị theo quy tắc nền tảng.
5. Mã khởi động/runtime cần thiết được thực thi, có thể thiết lập cấu trúc dữ liệu, thông tin luồng, vùng nhớ và các thành phần ứng dụng.
6. Quyền điều khiển chuyển đến logic chính. Trong quá trình chạy, chương trình có thể tiếp tục cấp phát bộ nhớ, tạo luồng hoặc chủ động nạp thêm thư viện.
7. Khi kết thúc bình thường, mã ứng dụng và runtime có thể thực hiện dọn dẹp; hệ điều hành thu hồi những tài nguyên tiến trình được quản lý theo hợp đồng của nó.

```text
Tệp trên hệ thống lưu trữ
        │  yêu cầu chạy
        ▼
Bộ nạp / kernel kiểm tra và thiết lập
        │
        ├─► Ánh xạ mã và dữ liệu
        ├─► Xác định / nạp thư viện phụ thuộc
        ├─► Xử lý các mục tái định vị cần thiết
        └─► Chuẩn bị trạng thái khởi đầu
        ▼
Mã khởi động / runtime ứng dụng
        ▼
Logic chương trình và các lời gọi hệ thống
        ▼
Tiến trình kết thúc / giải phóng tài nguyên
```

Sơ đồ này không áp đặt một trình tự cứng cho tất cả nền tảng. Có bước có thể được thực hiện trước, trễ hơn hoặc đan xen; có chương trình không dùng thư viện chia sẻ, có chương trình dùng trình thông dịch hoặc máy ảo ứng dụng.

### 6.2. Tái định vị lúc nạp và vị trí bộ nhớ

Tệp thực thi/thư viện không cần được ánh xạ vào cùng một địa chỉ bộ nhớ ở mọi lần chạy. Các cơ chế như **mã độc lập vị trí** (*position-independent code*, PIC) và bố trí không gian địa chỉ được ngẫu nhiên hóa (*ASLR*) hỗ trợ hoặc yêu cầu những cách tham chiếu phù hợp. Bộ nạp có thể thực hiện một số tái định vị trong quá trình ánh xạ hoặc hỗ trợ cơ chế gián tiếp để tìm địa chỉ.

Điều cần nhớ ở mức nền tảng là **địa chỉ lưu trong tệp, địa chỉ ảo lúc chạy và vị trí dữ liệu vật lý là những khái niệm khác nhau**. Chi tiết bảng địa chỉ, bảng chuyển tiếp lời gọi và cách tái định vị do định dạng, ABI và bộ công cụ quyết định.

### 6.3. Ai quyết định thư viện được tìm ở đâu?

Quy tắc tìm thư viện động phụ thuộc hệ điều hành, bộ nạp, loại tệp và cấu hình triển khai. Những yếu tố thường liên quan:

- Tên và danh tính thư viện được ghi trong metadata của tệp phụ thuộc.
- Đường dẫn tìm kiếm đã cấu hình lúc build hoặc lúc chạy.
- Thư mục hệ thống, thư mục ứng dụng và cơ chế cài đặt/gói.
- Chính sách bảo mật và quyền truy cập tệp.
- Tên phiên bản, quan hệ tương thích và các phụ thuộc của chính thư viện đó.

Một tên thư viện giống nhau **không bảo đảm cùng nội dung** giữa hai máy. Cũng không nên giả định mọi hệ điều hành dùng cùng thứ tự tìm kiếm. Trong triển khai thật, phải đọc quy tắc của nền tảng và bộ nạp đang sử dụng.

## 7. API, ABI và định dạng nhị phân: vì sao “có hàm” chưa đủ?

Hai thành phần có thể mô tả cùng chức năng nhưng vẫn không tương thích ở mức nhị phân.

### 7.1. API và ABI khác nhau

- **API** (*Application Programming Interface*) là hợp đồng lập trình: tên thao tác, ý nghĩa tham số, đầu ra, hành vi mong đợi và cách ứng dụng gọi chức năng ở cấp nguồn hay cấp giao diện.
- **ABI** (*Application Binary Interface*) là hợp đồng tương tác ở cấp mã đã biên dịch, bao gồm các quy tắc liên quan đến việc các thành phần nhị phân trao đổi với nhau.

ABI có thể quy định hoặc chịu ảnh hưởng của:

| Thành phần ABI | Câu hỏi nó giúp trả lời |
|---|---|
| Kiến trúc và bộ lệnh | CPU nào có thể thực hiện những chỉ lệnh này? |
| Quy ước gọi hàm | Tham số được đặt ở thanh ghi hay vùng nhớ nào, giá trị trả về ở đâu? |
| Cách bố trí dữ liệu | Kích thước, căn lề và cách biểu diễn cấu trúc trong bộ nhớ như thế nào? |
| Tên ký hiệu và cách xuất | Tạo tác cung cấp ký hiệu theo tên và quy tắc nào? |
| Giao diện hệ thống và thư viện | Mã nhị phân tương tác với OS, bộ nạp và các thành phần runtime theo quy ước nào? |
| Quy tắc ngoại lệ hoặc trạng thái đặc thù | Có thể truyền hoặc phục hồi trạng thái qua ranh giới thư viện theo cách nào? |

Hai phiên bản thư viện có thể duy trì **API nhìn từ mã nguồn** nhưng thay đổi một chi tiết ABI khiến chương trình biên dịch từ trước không còn dùng được. Ngược lại, có khi một thư viện giữ được ABI đủ lâu để chương trình cũ tiếp tục chạy mà không cần xây dựng lại.

### 7.2. Phân biệt ba kiểu không tương thích

**Không tương thích kiến trúc:** tệp chứa chỉ lệnh dành cho CPU hoặc chế độ chạy khác với môi trường đích.

**Không tương thích định dạng/nền tảng:** hệ điều hành không nhận dạng, không hỗ trợ hoặc không cung cấp bộ nạp phù hợp cho loại tạo tác. Ví dụ, không thể suy ra tệp Mach-O, ELF và PE/COFF chạy thay thế trực tiếp cho nhau chỉ vì đều chứa mã máy.

**Không tương thích ABI/thư viện:** CPU và định dạng có thể phù hợp, nhưng hợp đồng gọi hàm, tên ký hiệu, bố cục dữ liệu hoặc phiên bản phụ thuộc không khớp.

Tương thích ở một tầng không chứng minh tương thích ở tầng còn lại. Một tệp chia sẻ đúng tên và đúng kiến trúc vẫn có thể thiếu ký hiệu, có giao diện sai hoặc yêu cầu thư viện nền khác.

### 7.3. Những định dạng thường gặp

| Định dạng | Thường thấy trên | Vai trò đối với bài học |
|---|---|---|
| **ELF** (*Executable and Linkable Format*) | Linux và nhiều hệ Unix-like | Có thể biểu diễn object file, executable hoặc shared object; dùng metadata để linker/loader hiểu các phần và vùng nạp |
| **PE/COFF** (*Portable Executable / Common Object File Format*) | Windows | COFF thường xuất hiện ở object file; PE ở executable và DLL |
| **Mach-O** | macOS và các hệ thống thuộc hệ sinh thái Apple | Định dạng cho object file, executable và thư viện động, với cấu trúc nạp riêng |

Các định dạng này đều có cơ chế biểu diễn mã, dữ liệu và metadata cho công cụ, nhưng **không dùng chung một sơ đồ byte hay bộ quy tắc nạp**. Việc một hệ điều hành có công cụ đọc định dạng khác không đồng nghĩa kernel của nó có thể trực tiếp thực thi định dạng đó.

## 8. Các quan hệ phụ thuộc giữa tệp đối tượng, executable và thư viện

Xét chương trình giả định `bao_cao` cần chức năng xử lý tệp và xuất báo cáo:

```text
Mã nguồn:
  main        xử lý vòng đời ứng dụng
  transform   biến đổi dữ liệu
  output      tạo tệp kết quả

Tạo tác sau biên dịch:
  main.o
  transform.o
  output.o

Đầu ra sau liên kết:
  bao_cao              (tệp thực thi native)
      ├── phần mã từ main.o, transform.o, output.o
      └── phụ thuộc động vào libcompress

Khi chạy:
  bộ nạp xác định libcompress tương thích
  ứng dụng khởi động, đọc đầu vào, xử lý, gọi thư viện, ghi kết quả
```

Ba tình huống cho thấy các giai đoạn có lỗi khác nhau:

**Tình huống A — Thiếu đối tượng khi liên kết:** mã `main.o` gọi `bien_doi`, nhưng linker không được cung cấp `transform.o` hay thư viện nào định nghĩa hàm tương ứng. Build có thể dừng trước khi tạo tệp thực thi.

**Tình huống B — Thiếu thư viện chia sẻ lúc khởi chạy:** build tại máy phát triển thành công vì `libcompress` có sẵn. Chuyển riêng `bao_cao` sang máy đích mà không kèm thư viện tương thích, bộ nạp có thể báo thiếu thư viện và tiến trình chưa đi đến logic chính.

**Tình huống C — Sai phiên bản thư viện:** máy đích có `libcompress` đúng tên nhưng không có ký hiệu được tệp thực thi yêu cầu, hoặc thay đổi ABI. Chương trình có thể lỗi khi nạp, khi giải quyết ký hiệu hoặc khi gọi chức năng, tùy cơ chế.

Từ ví dụ này, có thể ghi nhớ:

```text
Thiếu đối tượng/định nghĩa cần thiết   → thường là vấn đề LINK
Thiếu thư viện cần thiết lúc khởi chạy → thường là vấn đề LOAD
Sai giao diện/ABI hoặc thao tác lỗi     → có thể là vấn đề LOAD/RUN
```

## 9. Góc nhìn vận hành: đóng gói, triển khai và cập nhật

### 9.1. Không thể chỉ sao chép tệp thực thi trong mọi trường hợp

Để đưa ứng dụng lên một máy khác, cần biết:

1. Tệp thực thi được xây cho **OS/CPU/ABI** nào?
2. Các **thư viện chia sẻ** và phiên bản nào cần có lúc khởi chạy?
3. Chúng được tìm qua **tên/đường dẫn** nào?
4. Những **tệp cấu hình, dữ liệu, quyền, thiết bị và dịch vụ** nào cần thiết?
5. Ứng dụng có **nạp plugin hoặc thư viện bổ sung khi đang chạy** không?

Một gói triển khai có thể chứa executable, thư viện riêng, cấu hình và tài nguyên tĩnh. Một cách khác là dùng trình quản lý gói của hệ điều hành; hoặc đóng gói môi trường người dùng trong container image. Mỗi cách đều cần xác định rõ các phụ thuộc **nằm trong gói** và **do môi trường cung cấp**.

### 9.2. Container và VM không xóa bỏ yêu cầu tương thích

Trong VM, ứng dụng sử dụng **guest OS** cùng những thư viện/runtime được cài bên trong guest. Đưa executable vào VM không làm nó tự tương thích với mọi CPU hay guest OS.

Trong container, image có thể kèm executable và thư viện tầng người dùng, nhưng tiến trình vẫn dựa vào **kernel của môi trường host chạy container**. Image không tự bổ sung một kernel mới cho mỗi container theo mô hình thông thường. Vì thế, một chương trình có đúng thư viện chia sẻ nhưng dùng system call không được kernel thực tế hỗ trợ vẫn có thể thất bại.

**Liên kết tĩnh cũng không bảo đảm chạy ở mọi nơi.** Nó có thể loại bỏ một số phụ thuộc thư viện động, nhưng chương trình vẫn phụ thuộc kiến trúc CPU, hợp đồng với OS/kernel, quyền truy cập, cấu hình và những tính năng hệ thống cần dùng.

### 9.3. Cập nhật thư viện chia sẻ và tương thích ngược

Một thư viện chia sẻ có thể được cập nhật mà không xây lại mọi chương trình dùng nó **nếu** các hợp đồng cần thiết vẫn tương thích và quy trình triển khai đúng. Rủi ro thường xuất hiện khi:

- Bỏ hoặc đổi tên một ký hiệu từng được xuất.
- Đổi quy ước gọi hoặc bố cục cấu trúc mà chương trình cũ sử dụng.
- Thay đổi hành vi mà chương trình phụ thuộc.
- Đổi thư viện nền, đường dẫn, danh tính hoặc quy tắc chọn phiên bản.

Nhiều nền tảng có cơ chế đặt tên phiên bản hoặc versioning cho thư viện để hỗ trợ quản lý quan hệ phụ thuộc. Nhưng **tên phiên bản không thay thế kiểm tra tương thích ABI và hành vi thực tế**.

Một quy trình triển khai an toàn nên kiểm thử chương trình với phiên bản thư viện dự kiến, xác minh các phụ thuộc động và hỗ trợ phương án phục hồi khi bản cập nhật gây lỗi.

## 10. Phân loại lỗi theo từng giai đoạn

| Giai đoạn | Triệu chứng thường gặp | Điều cần kiểm tra |
|---|---|---|
| **Biên dịch/hợp dịch** | Lỗi cú pháp, kiểu, cấu hình công cụ; không tạo được object | Đầu vào, cấu hình biên dịch, thư viện khai báo và phiên bản công cụ |
| **Liên kết** | Không tìm thấy ký hiệu, định nghĩa trùng, thiếu object/thư viện, định dạng object không hợp lệ | Danh sách đối tượng, thứ tự/quy tắc liên kết nếu có, ký hiệu được xuất, kiến trúc và định dạng |
| **Nạp executable** | Tệp tồn tại nhưng không chạy; báo sai định dạng/kiến trúc, thiếu loader hoặc quyền | Kiểu file, CPU, quyền, interpreter/loader, cấu hình hệ điều hành |
| **Nạp thư viện động** | Thiếu thư viện, thiếu ký hiệu, xung đột phiên bản hoặc không nạp được một phụ thuộc gián tiếp | Đường tìm kiếm, danh sách phụ thuộc, ABI, phiên bản, quyền của từng thư viện |
| **Thực thi** | Treo, crash, sai kết quả, lỗi bộ nhớ, lỗi I/O hoặc plugin dùng mới thất bại | Runtime ứng dụng, luồng gọi, tài nguyên, dữ liệu, giới hạn OS và API nạp động |
| **Kết thúc** | Dữ liệu chưa ghi xong, tài nguyên chưa giải phóng, trạng thái không nhất quán | Quy trình đóng/flush, xử lý lỗi, giao dịch và chính sách lưu trữ |

Điểm tinh tế: thông báo “không tìm thấy tệp” không phải lúc nào cũng có nghĩa **tệp executable chính** không tồn tại. Trong một số hệ thống, nguyên nhân có thể là thiếu trình thông dịch/bộ nạp được khai báo hoặc một phụ thuộc bắt buộc. Vì vậy, cần xem **toàn bộ đường nạp**.

### 10.1. Quy trình kiểm tra một lỗi “không chạy được”

Khi nhận một binary từ môi trường khác, có thể lần lượt hỏi:

1. **Tệp này thuộc loại gì?** Object, executable, thư viện chia sẻ, script hay một gói dữ liệu?
2. **Định dạng và kiến trúc nào?** ELF/PE/Mach-O hay dạng khác; CPU và chế độ thực thi có phù hợp?
3. **Có đủ quyền và môi trường khởi chạy?** Quyền thực thi, đường dẫn, loader, interpreter và chính sách OS?
4. **Tệp yêu cầu những thư viện gì?** Thư viện trực tiếp và gián tiếp có hiện diện, đúng định dạng và phiên bản/ABI không?
5. **Đang thất bại lúc nào?** Lúc link, lúc load, khi lần đầu gọi một API/plugin hay sau khi xử lý dữ liệu?
6. **Nhật ký và thông tin gỡ lỗi cho thấy gì?** Mã lỗi, ký hiệu, call stack nếu có, biến môi trường, đường dẫn thư viện được chọn?

Các công cụ kiểm tra header, symbol table, dependency hoặc thông tin gỡ lỗi là **khác nhau theo nền tảng**. Việc tìm hiểu loại file và danh sách phụ thuộc thường hữu ích hơn chạy lại một ứng dụng liên tục mà chưa biết nó thất bại ở bước nào.

### 10.2. Dùng bảng ký hiệu và metadata để đặt câu hỏi đúng

Khi có thông tin từ công cụ phân tích tệp đối tượng/thực thi, hãy tìm:

- **Ký hiệu được định nghĩa:** tạo tác cung cấp gì?
- **Ký hiệu chưa được định nghĩa:** tạo tác đang trông đợi mã nào từ đầu vào khác hoặc bộ nạp động?
- **Phụ thuộc thư viện:** tệp đòi những thư viện nào khi chạy?
- **Kiến trúc và định dạng:** đầu vào có được tạo cho cùng môi trường đích không?
- **Thông tin gỡ lỗi:** có đủ để quy lỗi tới đơn vị mã hay địa chỉ liên quan không?

Không phải mọi tạo tác đều giữ đầy đủ tên ký hiệu phục vụ gỡ lỗi. Quá trình *stripping* có thể loại bỏ nhiều metadata không cần để chạy; việc không nhìn thấy tên hàm trong một công cụ không có nghĩa chương trình không có mã máy tương ứng.

## 11. An toàn khi nạp mã và thư viện

Tải một thư viện không rõ nguồn gốc có thể khiến chương trình thực thi **mã của thư viện đó với quyền mà tiến trình được cấp**. Rủi ro không chỉ là lỗi tương thích, mà còn là việc tải sai tệp, dùng tệp bị thay thế hoặc nhận một bản build không đáng tin cậy.

Một số nguyên tắc vận hành:

- Xác định **nguồn gốc tạo tác** và cơ chế kiểm tra tính toàn vẹn/chữ ký khi môi trường cung cấp.
- Kiểm soát **đường tìm thư viện** để tránh vô tình ưu tiên một tệp cùng tên từ vị trí không đáng tin cậy.
- Quản lý phiên bản và các phụ thuộc **trực tiếp lẫn gián tiếp**; tên một thư viện không nói hết toàn bộ chuỗi mã sẽ được nạp.
- Chỉ cấp **quyền cần thiết** cho tiến trình ứng dụng. Thư viện được nạp không mặc nhiên có miền quyền độc lập với ứng dụng.
- Thử nghiệm cập nhật thư viện và plugin trong môi trường đại diện trước khi đưa vào vận hành.

Không nên nhầm “thư viện được tải động” với “mã chạy trong sandbox”. Ranh giới bảo mật phụ thuộc tiến trình, hệ điều hành, cơ chế cô lập và cấu hình quyền thực tế; **dynamic linking tự nó không tạo một ranh giới bảo mật riêng**.

## 12. Các hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “Biên dịch thành công một file nghĩa là có chương trình hoàn chỉnh.” | Có thể mới tạo object chứa tham chiếu cần liên kết; còn nhiều bước trước khi khởi chạy. |
| “Tệp đối tượng là tệp thực thi chưa đổi đuôi.” | Object thường mang metadata và tham chiếu cho linker, chưa có hợp đồng khởi chạy độc lập. |
| “Linker và loader là một.” | Linker ghép và giải quyết quan hệ giữa các tạo tác; loader chuẩn bị mã và phụ thuộc để thực thi trong môi trường chạy. |
| “Thư viện chia sẻ nghĩa là mọi tiến trình dùng chung một heap.” | Có thể chia sẻ trang mã/tạo tác; dữ liệu và heap vẫn thường thuộc không gian tiến trình riêng. |
| “Có thư viện chia sẻ trên đĩa là đủ.” | Còn phải đúng kiến trúc, định dạng, đường tìm kiếm, phiên bản, ABI và chuỗi phụ thuộc. |
| “Thư viện tĩnh luôn làm tệp lớn và thư viện động luôn tiết kiệm bộ nhớ.” | Kích thước và hiệu quả phụ thuộc linker, lượng mã dùng, cách ánh xạ bộ nhớ và hành vi thực tế. |
| “Đổi tên `.o` thành `.exe` sẽ chạy được.” | Hệ điều hành dựa trên cấu trúc, định dạng và hợp đồng khởi chạy, không đơn thuần phần mở rộng. |
| “Tạo được executable thì chạy được trên mọi hệ điều hành.” | Phải tương thích OS, định dạng, CPU, ABI, quyền và các phụ thuộc runtime. |
| “Liên kết tĩnh có nghĩa không cần runtime.” | Chương trình vẫn có cơ chế thực thi, quản lý bộ nhớ, tương tác kernel và xử lý lỗi; chỉ khác hình thức phụ thuộc thư viện. |
| “Cập nhật DLL/`.so` không bao giờ cần build lại ứng dụng.” | Điều đó chỉ có thể đúng khi duy trì các hợp đồng tương thích theo cơ chế nền tảng. |

## 13. Bài tập tình huống có lời giải

### Tình huống 1: object có định nghĩa nhưng linker vẫn báo thiếu

Một dự án tạo `main.o` và `math.o`. Trong `math.o` có hàm mà `main.o` cần, nhưng bước liên kết chỉ nhận `main.o`.

**Câu hỏi:** lỗi thuộc giai đoạn nào, cần sửa gì?

**Trả lời:** đây là lỗi **liên kết**. Cần kiểm tra danh sách đầu vào của linker và thêm đúng object hoặc thư viện cung cấp ký hiệu, sau đó xác minh định dạng/kiến trúc và quy tắc xuất ký hiệu phù hợp.

### Tình huống 2: chạy trên máy phát triển, lỗi trên máy triển khai

Một executable phụ thuộc động vào thư viện chuyển đổi dữ liệu. Máy phát triển có phiên bản phù hợp; máy triển khai không có tệp thư viện trong vị trí bộ nạp tìm kiếm.

**Câu hỏi:** biên dịch lại tất cả mã ứng dụng có tự giải quyết vấn đề không?

**Trả lời:** chưa chắc và thường **không đúng trọng tâm**. Trước tiên cần bảo đảm thư viện tương thích được triển khai và tìm thấy theo cơ chế của nền tảng, hoặc điều chỉnh chiến lược đóng gói/liên kết phù hợp.

### Tình huống 3: nạp plugin thành công nhưng gọi hàm lỗi

Một ứng dụng chủ động nạp plugin. Tên tệp và kiến trúc đúng, nhưng phiên bản plugin không xuất ký hiệu mà ứng dụng yêu cầu.

**Câu hỏi:** thiếu tệp, sai API hay sai ABI?

**Trả lời:** tệp đã được tìm và nạp; vấn đề trước mắt nằm ở **hợp đồng ký hiệu/giao diện của plugin**. Cần đối chiếu giao diện và phiên bản được hỗ trợ; kiểm tra chi tiết ABI nếu ký hiệu tồn tại mà lời gọi vẫn không tương thích.

### Tình huống 4: hai tiến trình cùng tải thư viện

Hai chương trình trên một máy nạp cùng một thư viện động, mỗi chương trình có biến đếm riêng được cập nhật khi gọi hàm thư viện.

**Câu hỏi:** số đếm trong chương trình A có tự xuất hiện trong chương trình B không?

**Trả lời:** **thông thường không**. Dù có thể chia sẻ một số trang mã, hai tiến trình có không gian địa chỉ và trạng thái riêng. Muốn chia sẻ dữ liệu phải dùng cơ chế truyền thông hoặc bộ nhớ chia sẻ được thiết kế riêng.

### Tình huống 5: image container có đủ thư viện nhưng executable không chạy

Image cung cấp mọi thư viện người dùng mà ứng dụng cần, nhưng executable được xây cho một kiến trúc CPU khác với nền tảng container đang chạy.

**Câu hỏi:** chỉ bổ sung một thư viện chia sẻ có giúp chạy được không?

**Trả lời:** không giải quyết **khác biệt kiến trúc CPU**. Cần tạo build phù hợp với nền tảng đích hoặc dùng một cơ chế mô phỏng/chuyển dịch được hỗ trợ, đồng thời kiểm tra khả năng tương thích với hệ điều hành/kernel và ABI.

## 14. Tổng kết

Ba tạo tác chủ chốt trả lời ba câu hỏi khác nhau:

- **Tệp đối tượng:** *Đơn vị mã/dữ liệu nào đã được tạo để đưa vào bước liên kết, và còn những tham chiếu gì cần giải quyết?*
- **Tệp thực thi:** *Tạo tác nào cung cấp cấu trúc và điểm bắt đầu để môi trường có thể khởi chạy một chương trình?*
- **Thư viện chia sẻ:** *Chức năng nào được giữ ở tạo tác riêng, để được nạp và sử dụng theo cơ chế động khi chương trình cần?*

Ba thành phần hạ tầng cũng có trách nhiệm riêng: **trình biên dịch** tạo mã/đối tượng, **linker** kết nối các phần thành tạo tác phù hợp, còn **bộ nạp và cơ chế runtime** biến những tạo tác đó thành hoạt động thực tế trong một môi trường chạy. Khi ứng dụng gặp sự cố, cách chẩn đoán chính xác là xác định lỗi ở **biên dịch**, **liên kết**, **nạp** hay **thực thi**; sau đó kiểm tra định dạng, kiến trúc CPU, ABI, thư viện phụ thuộc và cấu hình hệ điều hành tương ứng.

Điều cốt lõi của **RUNTIME_FUNDAMENTALS** là hiểu rằng mã lưu trên đĩa, tạo tác do quá trình build sinh ra và tiến trình sống trong bộ nhớ **không phải cùng một thứ**. Chúng liên hệ qua những hợp đồng cụ thể của công cụ xây dựng, hệ điều hành, loader và runtime ứng dụng, bất kể chương trình được phát triển bằng ngôn ngữ nào.
