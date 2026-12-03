# Liên kết tĩnh và liên kết động

## 1. Vì sao chương trình cần liên kết?

Một chương trình thường được chia thành nhiều phần: mã xử lý nghiệp vụ, thư viện dùng chung, thành phần giao tiếp hệ điều hành và các module do nhóm khác phát triển. Khi build, các phần này có thể được biên dịch riêng thành những đơn vị mã khác nhau. Để tạo ra một chương trình có thể nạp và thực thi, hệ thống phải xác định **một lời gọi hoặc tham chiếu trong phần mã này tương ứng với định nghĩa nào ở phần mã khác**.

Quá trình kết hợp và giải quyết những tham chiếu đó được gọi là **liên kết (linking)**. Tùy cách tổ chức, mã thư viện có thể được đưa trực tiếp vào tạo tác cuối cùng hoặc được giữ thành thành phần riêng và kết nối khi chương trình được nạp/chạy. Hai phương án phổ biến là **liên kết tĩnh (static linking)** và **liên kết động (dynamic linking)**.

Bài học thuộc chương **Nạp mã và liên kết** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ cụ thể. Các khái niệm liên kết xuất hiện trong chương trình native, máy ảo, thư viện hệ thống, plugin và nhiều hệ thống thực thi khác.

**Ý chính:** liên kết tĩnh thường đưa mã thư viện cần thiết vào tạo tác thực thi ngay trong giai đoạn build/link; liên kết động giữ các thư viện thành thành phần riêng để bộ nạp/liên kết động tìm và kết nối khi chương trình được nạp hoặc khi thành phần được yêu cầu. Hai cách có ảnh hưởng khác nhau đến đóng gói, tương thích, cập nhật, bộ nhớ, thời gian khởi động và vận hành.

## 2. Phân biệt biên dịch, liên kết và nạp

Ba hoạt động thường diễn ra gần nhau nhưng giải quyết ba vấn đề khác nhau:

| Hoạt động | Câu hỏi chính | Công việc điển hình | Kết quả |
| --- | --- | --- | --- |
| **Biên dịch (compilation)** | Mã được chuyển sang biểu diễn nào? | Phân tích, kiểm tra, tối ưu và sinh mã máy hoặc mã trung gian | Object file, bytecode, mã máy hoặc biểu diễn khác |
| **Liên kết (linking)** | Tham chiếu trong các đơn vị mã được nối với định nghĩa nào? | Tìm symbol, kết hợp object/module, xử lý relocation và ghi thông tin phụ thuộc | Executable hoặc thư viện đã liên kết |
| **Nạp (loading)** | Mã và dữ liệu được chuẩn bị trong môi trường thực thi ra sao? | Đọc/ánh xạ tạo tác, thiết lập bộ nhớ, nạp phụ thuộc, hoàn tất một số bước liên kết và chuẩn bị điểm vào | Mã sẵn sàng được thực thi trong tiến trình/host |

Một chương trình có thể được biên dịch thành nhiều object file trước, sau đó linker kết hợp chúng. Khi khởi chạy, loader mới chuẩn bị executable và thư viện trong không gian địa chỉ. Với liên kết động, một phần công việc giải quyết tham chiếu được trì hoãn đến lúc nạp hoặc thậm chí đến lần đầu gọi symbol.

```mermaid
flowchart LR
    SRC["Mã nguồn / module"] --> COMP["Biên dịch"]
    COMP --> OBJ["Object files / mã trung gian"]
    OBJ --> LINK["Liên kết"]
    LINK --> ART["Executable / thư viện"]
    ART --> LOAD["Nạp vào môi trường thực thi"]
    LOAD --> RUN["Thực thi"]
    SHARED["Thư viện dùng chung"] --> LOAD
    SHARED -.->|"Có thể nạp theo nhu cầu"| RUN
```

Sơ đồ đơn giản hóa pipeline. Một số hệ thống dùng máy ảo hoặc trình thông dịch nên không có object file native theo cách truyền thống; việc phân giải module và symbol vẫn có thể tồn tại ở dạng tương đương.

## 3. Symbol, tham chiếu và relocation là gì?

Để hiểu liên kết, cần hiểu ba khái niệm cơ bản:

- **Symbol (ký hiệu):** tên đại diện cho một thực thể mà mã khác có thể tham chiếu, ví dụ hàm, biến toàn cục, dữ liệu hoặc một điểm vào được công bố.
- **Symbol reference (tham chiếu symbol):** chỗ trong mã cần gọi hàm hoặc truy cập dữ liệu được định danh bằng symbol.
- **Relocation (hiệu chỉnh địa chỉ):** điều chỉnh các địa chỉ hoặc trường tham chiếu trong mã/dữ liệu để chúng trỏ đúng vị trí sau khi các phần được bố trí trong executable hoặc bộ nhớ.

Ví dụ giả định có hai đơn vị mã:

```text
module-order:
    gọi calculate_total

module-pricing:
    định nghĩa calculate_total
```

Khi build, linker cần tìm định nghĩa `calculate_total` phù hợp, kiểm tra symbol có được công bố và tương thích hay không, rồi ghi thông tin cần thiết để lời gọi có thể đi tới đúng mã. Nếu định nghĩa không tồn tại hoặc có nhiều định nghĩa xung đột, quá trình liên kết có thể thất bại.

Trong binary native, symbol có thể được biểu diễn bằng tên, chỉ số, bảng symbol hoặc metadata riêng tùy định dạng. Một số thông tin symbol có thể bị loại bỏ khỏi bản phát hành, nhưng mã vẫn có thể thực thi nhờ địa chỉ và relocation đã được xử lý.

**Liên kết không chỉ là ghép nối tệp.** Nó còn giải quyết tham chiếu, kiểm tra quy tắc tương thích và thiết lập mối quan hệ giữa các đơn vị mã.

## 4. Liên kết tĩnh hoạt động như thế nào?

Với **liên kết tĩnh**, mã thư viện cần dùng được kết hợp vào tạo tác cuối cùng trong giai đoạn build/link. Khi linker xử lý một thư viện tĩnh, nó có thể chỉ lấy những object/module cần thiết từ thư viện đó thay vì sao chép toàn bộ nội dung thư viện. Các symbol được giải quyết và relocation phù hợp được xử lý để tạo executable hoặc thư viện đầu ra.

```text
Object của ứng dụng ----+
                        |
Thư viện tĩnh A --------+--> Static linker --> Executable chứa mã đã kết hợp
                        |
Thư viện tĩnh B --------+

Khi chạy:
Executable --> Loader / OS --> Thực thi mã
```

Tạo tác kết quả chứa bản mã đã liên kết từ những thư viện tĩnh được chọn. Nó không cần tìm chính những thư viện tĩnh đó tại máy đích để thực thi phần mã đã được đưa vào.

### Ví dụ cấu trúc

```text
Build inputs:
  application.o
  lib-format-static.a
  lib-compress-static.a

Link output:
  application-executable

Deployment:
  application-executable
  configuration/
  data/
```

Tên phần mở rộng ở đây chỉ minh họa một kiểu quy ước thường gặp; định dạng thư viện và công cụ thực tế tùy nền tảng.

### Ưu điểm thường gặp

- **Giảm phụ thuộc thư viện ở máy đích:** những thư viện đã được liên kết tĩnh không cần tồn tại như file riêng tại thời điểm chạy.
- **Dễ đóng gói một executable:** có thể đơn giản hóa cài đặt và triển khai trong môi trường giới hạn.
- **Kiểm soát phiên bản mã thư viện:** tạo tác mang phiên bản mã đã được chọn khi build, tránh vô tình dùng một bản thư viện chia sẻ khác trên máy đích.
- **Có thể tối ưu xuyên module:** một số linker/compiler có thể áp dụng tối ưu liên đơn vị khi có đủ thông tin mã.

### Chi phí và giới hạn

- **Executable có thể lớn hơn:** nhiều chương trình cùng nhúng một bản mã thư viện sẽ tạo ra nhiều bản sao trong các tạo tác.
- **Cập nhật thư viện thường cần build/phát hành lại ứng dụng:** bản sửa trong thư viện không tự thay đổi mã đã nhúng vào executable cũ.
- **Không loại bỏ mọi phụ thuộc:** executable vẫn cần OS, ABI, loader, CPU tương thích và có thể vẫn liên kết động với thư viện khác.
- **Có thể tăng thời gian build hoặc tạo nhiều biến thể:** mỗi ứng dụng/kiến trúc có thể cần tạo tác riêng.
- **Chia sẻ bộ nhớ mã có thể kém thuận lợi hơn:** các executable độc lập có thể mang bản mã riêng, dù hệ điều hành vẫn có những cơ chế cache/chia sẻ khác.

Liên kết tĩnh thường hữu ích khi cần một gói triển khai gọn về số lượng thành phần, nhưng cần cân nhắc trách nhiệm cập nhật các thư viện đã nhúng.

## 5. Liên kết động hoạt động như thế nào?

Với **liên kết động**, executable giữ các tham chiếu và thông tin cho biết cần những thư viện dùng chung nào. Mã thư viện vẫn tồn tại thành file hoặc module riêng. Khi chương trình được nạp, **dynamic linker/loader** tìm thư viện phù hợp, ánh xạ chúng vào tiến trình, giải quyết các tham chiếu và thực hiện relocation cần thiết.

```text
Executable của ứng dụng ----+
                             |
Thư viện dùng chung A -------+--> Dynamic linker / loader
                             |        |
Thư viện dùng chung B -------+        v
                                Kết nối symbol,
                                ánh xạ mã và dữ liệu
                                        |
                                        v
                                Tiến trình sẵn sàng
```

Tùy hệ thống, dynamic linker và loader có thể là các thành phần logic riêng hoặc được tích hợp. Một số thư viện được nạp ngay khi khởi động; thư viện khác có thể được nạp sau bằng yêu cầu rõ ràng từ chương trình.

### Ví dụ cấu trúc

```text
Deployment:
  application-executable
  shared-libraries/
    lib-format
    lib-compress
  configuration/
  data/

At startup:
  loader finds compatible shared libraries
  dynamic linker resolves required references
  program begins execution
```

Tên file và thư mục chỉ minh họa. Thư viện có thể nằm trong thư mục hệ thống, thư mục ứng dụng hoặc một vị trí được cấu hình trong môi trường.

### Ưu điểm thường gặp

- **Dùng chung thư viện:** nhiều tiến trình có thể dùng cùng một bản thư viện tương thích; hệ điều hành thường có khả năng chia sẻ các trang mã chỉ đọc trong bộ nhớ vật lý.
- **Giảm kích thước executable:** ứng dụng chỉ lưu tham chiếu và mã riêng, không cần nhúng toàn bộ mã thư viện dùng chung.
- **Cập nhật thư viện tập trung:** thay thư viện dùng chung có thể cập nhật hành vi hoặc vá lỗi cho nhiều ứng dụng mà không cần nhúng lại từng bản mã, nếu vẫn tương thích.
- **Linh hoạt khi triển khai:** có thể chọn thư viện phù hợp theo môi trường hoặc nạp thành phần mở rộng khi cần.

### Chi phí và giới hạn

- **Phụ thuộc môi trường đích:** thư viện phải tồn tại ở vị trí tìm kiếm được và tương thích với executable.
- **Lỗi có thể xuất hiện lúc nạp hoặc lần đầu sử dụng:** thiếu symbol, sai ABI hoặc thư viện không tương thích có thể khiến khởi động/chức năng thất bại.
- **Quản lý phiên bản phức tạp:** cập nhật thư viện dùng chung có thể làm ứng dụng cũ không tương thích.
- **Có thêm chi phí nạp và phân giải:** tìm thư viện, ánh xạ, relocation và symbol binding tiêu tốn thời gian/tài nguyên.
- **Rủi ro từ đường dẫn tìm kiếm:** nếu nạp nhầm thư viện cùng tên từ vị trí không đáng tin cậy, chương trình có thể thực thi mã không mong muốn.

Liên kết động giảm trùng lặp và hỗ trợ cập nhật tập trung, nhưng cần quản lý chặt hợp đồng tương thích và nguồn cung cấp thư viện.

## 6. So sánh trực tiếp liên kết tĩnh và liên kết động

| Tiêu chí | Liên kết tĩnh | Liên kết động |
| --- | --- | --- |
| **Thời điểm kết nối chính** | Build/link | Nạp chương trình hoặc lúc sử dụng |
| **Vị trí mã thư viện** | Được kết hợp vào tạo tác đầu ra | Giữ thành thư viện/module riêng |
| **Phụ thuộc file thư viện tại máy đích** | Không cần với phần đã link tĩnh | Cần thư viện tương thích khi được nạp |
| **Kích thước executable** | Thường lớn hơn | Thường nhỏ hơn |
| **Chia sẻ mã giữa tiến trình** | Có thể có bản mã riêng trong từng executable | Có thể chia sẻ trang mã thư viện dùng chung |
| **Cập nhật thư viện** | Thường cần build lại/phát hành lại tạo tác | Có thể cập nhật thư viện dùng chung, phải bảo đảm tương thích |
| **Lỗi thiếu thư viện** | Ít gặp với phần đã link tĩnh | Có thể xảy ra lúc nạp hoặc lúc nạp theo nhu cầu |
| **Linh hoạt thay thư viện** | Thấp hơn sau khi tạo binary | Cao hơn nếu giao diện tương thích |
| **Tính tái lập phiên bản** | Dễ cố định mã thư viện trong binary | Cần khóa/kiểm soát phiên bản thư viện ở môi trường |
| **Bảo trì bảo mật** | Phải phát hành tạo tác chứa bản vá mới | Có thể vá thư viện tập trung nhưng cần kiểm tra ảnh hưởng ứng dụng |

Các từ «thường» và «có thể» rất quan trọng: hiệu quả thực tế phụ thuộc linker, loader, hệ điều hành, định dạng binary, cách đóng gói và workload.

## 7. Liên kết động ở thời điểm nạp và liên kết trì hoãn

Liên kết động không phải lúc nào cũng giải quyết mọi symbol ngay khi khởi động. Có hai chiến lược thường gặp:

### 7.1. Binding khi nạp (load-time binding)

Dynamic linker tìm các thư viện và giải quyết các symbol bắt buộc trước khi chuyển điều khiển đến mã ứng dụng hoặc trước khi module được sử dụng. Nếu thiếu thư viện hoặc symbol cần thiết, quá trình nạp có thể thất bại ngay.

**Lợi ích:** lỗi phụ thuộc xuất hiện sớm và trạng thái liên kết đã rõ khi chương trình bắt đầu thực thi phần chính.

**Chi phí:** startup phải xử lý nhiều tham chiếu hơn, kể cả những đường mã chưa chắc được gọi trong lần chạy đó.

### 7.2. Binding trì hoãn (lazy binding)

Một số nền tảng cho phép trì hoãn giải quyết một số lời gọi hàm động cho đến lần đầu symbol đó được gọi. Lần gọi đầu có thể đi qua một cơ chế trung gian để tìm địa chỉ hàm, lưu kết quả và các lần sau dùng địa chỉ đã phân giải.

**Lợi ích:** tránh chi phí giải quyết những symbol không bao giờ được dùng trong lần chạy.

**Chi phí:** lần sử dụng đầu tiên có thể chậm hơn; lỗi symbol có thể xuất hiện muộn, trong khi ứng dụng đã chạy một thời gian.

Lazy binding là chi tiết triển khai và không được hỗ trợ/áp dụng giống nhau ở mọi nền tảng hay cấu hình. Một số môi trường chủ động tắt hoặc hạn chế cơ chế này vì lý do bảo mật và khả năng dự đoán.

### 7.3. Nạp thư viện theo nhu cầu

Chương trình có thể yêu cầu loader nạp một module ở thời điểm runtime, chẳng hạn khi người dùng mở tính năng mở rộng. Đây thường được gọi là **dynamic loading**. Module được nạp có thể chứa các symbol cần được phân giải và liên kết với chương trình.

Dynamic loading liên quan đến dynamic linking nhưng **không hoàn toàn đồng nghĩa**:

- Dynamic linking mô tả cách tham chiếu tới thư viện riêng được kết nối với chương trình.
- Dynamic loading nhấn mạnh hành động nạp một thành phần vào môi trường thực thi tại thời điểm được yêu cầu.

Một hệ thống có thể liên kết động một thư viện ngay khi startup mà không có plugin loading theo yêu cầu; hoặc nạp plugin động khi người dùng kích hoạt tính năng.

## 8. Liên kết động và chia sẻ bộ nhớ

Một lợi ích quan trọng của shared library là nhiều tiến trình có thể dùng chung phần mã thư viện trong bộ nhớ vật lý. Trên hệ thống hỗ trợ bộ nhớ ảo, mỗi tiến trình có thể ánh xạ cùng trang mã thư viện vào không gian địa chỉ riêng của nó.

```text
Tiến trình A                 Tiến trình B
Không gian địa chỉ           Không gian địa chỉ
  app A                        app B
  mapping lib-X ------------- mapping lib-X
         \                     /
          \                   /
           Trang mã lib-X dùng chung
                 trong RAM
```

Sơ đồ minh họa việc chia sẻ **trang mã phù hợp**, không có nghĩa mọi dữ liệu của thư viện được chia sẻ. Dữ liệu ghi được thường có trạng thái riêng theo tiến trình, trừ khi được thiết kế dùng chung. Các trang có thể cần relocation hoặc cơ chế ánh xạ phù hợp; hệ thống có thể dùng copy-on-write cho một số vùng.

Vì thế, không nên kết luận «liên kết động luôn giảm bộ nhớ» trong mọi tình huống. Lợi ích phụ thuộc số tiến trình, kích thước thư viện, số trang thực sự được dùng, relocation, dữ liệu riêng và cơ chế cache của hệ điều hành.

## 9. ABI và tương thích phiên bản thư viện

Liên kết động chỉ hoạt động an toàn khi executable và thư viện thống nhất về **giao diện nhị phân (Application Binary Interface — ABI)**. ABI mô tả các quy ước mà mã đã biên dịch phải tuân theo khi tương tác, ví dụ:

- Cách truyền tham số và trả kết quả.
- Cách đặt dữ liệu trong thanh ghi/stack.
- Quy tắc đặt tên và xuất symbol.
- Kích thước, alignment và layout của cấu trúc dữ liệu.
- Quy tắc xử lý ngoại lệ, gọi hàm hoặc quản lý đối tượng theo nền tảng.

Hai thư viện có cùng tên nhưng ABI không tương thích vẫn có thể khiến chương trình không nạp được hoặc gây lỗi khi chạy. Ngược lại, hai phiên bản khác nhau có thể tương thích nếu nhà cung cấp giữ hợp đồng ABI cần thiết.

### Ví dụ về thay đổi gây mất tương thích

Giả sử executable được build theo giao diện:

```text
calculate_fee(amount, currency) -> result
```

Phiên bản thư viện mới đổi quy ước truyền tham số hoặc thay đổi layout của `result` mà không giữ tương thích. Executable cũ vẫn tham chiếu symbol có thể cùng tên, nhưng cách hai bên diễn giải dữ liệu không còn khớp. Kết quả có thể là lỗi nạp, lỗi khi gọi hoặc dữ liệu sai.

Đây là ví dụ khái niệm; tên hàm không đủ để xác định ABI. Cần dựa vào hợp đồng nhị phân thực tế và công cụ kiểm tra của nền tảng.

### Cách quản lý phiên bản

- Dùng versioning cho giao diện thư viện và công bố thay đổi phá vỡ tương thích.
- Giữ ABI ổn định khi cần hỗ trợ executable cũ.
- Đóng gói hoặc cố định phiên bản thư viện trong môi trường triển khai khi cần tái lập.
- Kiểm thử ứng dụng với các phiên bản thư viện được hỗ trợ.
- Có lộ trình nâng cấp và rollback nếu cập nhật thư viện gây lỗi.

## 10. Đường tìm kiếm thư viện và rủi ro bảo mật

Khi executable yêu cầu thư viện động, loader phải tìm file tương ứng. Vị trí tìm kiếm có thể phụ thuộc vào metadata trong executable, thư mục ứng dụng, thư mục hệ thống, cấu hình hệ điều hành, biến môi trường hoặc chính sách runtime.

Nếu quy tắc tìm kiếm không được kiểm soát, chương trình có thể nạp nhầm thư viện cùng tên từ vị trí mà người khác có thể ghi. Đây là một dạng **library hijacking / binary planting**: kẻ tấn công đặt thư viện giả vào đường dẫn ưu tiên để mã độc được nạp cùng tiến trình.

### Nguyên tắc giảm rủi ro

1. Chỉ tìm thư viện trong các thư mục đáng tin cậy, có quyền ghi được kiểm soát.
2. Hạn chế dùng đường dẫn tìm kiếm tương đối hoặc thư mục làm việc không tin cậy.
3. Không đưa đường dẫn thư viện từ đầu vào người dùng vào loader mà không kiểm tra.
4. Kiểm tra chữ ký, nguồn gốc và tính toàn vẹn của gói/thư viện theo chính sách hệ thống.
5. Theo dõi phụ thuộc và phiên bản để phát hiện thư viện cũ hoặc không còn được hỗ trợ.
6. Chạy ứng dụng với quyền tối thiểu phù hợp; nếu nạp nhầm thư viện, giới hạn quyền giúp giảm phạm vi tác động.

Liên kết tĩnh cũng có rủi ro chuỗi cung ứng: mã thư viện độc hại hoặc lỗi thời có thể được nhúng vào executable và khó nhận ra nếu không có kiểm kê thành phần. Vì vậy, cả hai cách liên kết đều cần quản lý nguồn gốc, bản vá và danh sách phụ thuộc.

## 11. Cập nhật thư viện: lợi ích và trách nhiệm

### Khi dùng liên kết tĩnh

Nếu thư viện có lỗ hổng, nhóm phát triển thường cần cập nhật mã nguồn/phụ thuộc, build lại executable, kiểm thử và phát hành phiên bản mới. Người vận hành cần triển khai tạo tác mới tới các môi trường liên quan.

Ưu điểm là mỗi tạo tác giữ phiên bản mã đã được chọn. Hạn chế là nhiều ứng dụng có thể mang các bản sao cũ khác nhau; nếu không có quy trình quét phụ thuộc và rebuild, bản vá dễ bị bỏ sót.

### Khi dùng liên kết động

Nhà vận hành có thể cập nhật thư viện dùng chung và nhiều ứng dụng sẽ dùng bản mới ở lần nạp tiếp theo hoặc sau khi tiến trình khởi động lại. Điều này giúp vá tập trung, nhưng một thư viện mới có thể thay đổi hành vi hoặc ABI và làm ứng dụng cũ hỏng.

Không nên thay thư viện đang được nhiều ứng dụng sử dụng mà không biết hợp đồng tương thích. Một số tiến trình đã nạp thư viện cũ có thể tiếp tục giữ mapping cũ cho đến khi khởi động lại; file trên đĩa đã được thay không nhất thiết thay đổi mã đang nằm trong bộ nhớ.

### Ma trận trách nhiệm

| Công việc | Liên kết tĩnh | Liên kết động |
| --- | --- | --- |
| Theo dõi phiên bản thư viện | Nhóm build cần ghi nhận phiên bản đã nhúng | Nhóm build và vận hành cần theo dõi phiên bản triển khai |
| Áp dụng bản vá | Thường build và phát hành lại executable | Cập nhật shared library, xác minh tương thích và kế hoạch restart nếu cần |
| Kiểm thử | Kiểm thử tạo tác mới với môi trường mục tiêu | Kiểm thử ứng dụng với từng phiên bản thư viện được hỗ trợ |
| Rollback | Triển khai lại executable cũ | Khôi phục thư viện tương thích và xem xét tiến trình đã nạp bản nào |

## 12. Có thể kết hợp liên kết tĩnh và động trong cùng một chương trình không?

**Có.** Một executable có thể liên kết tĩnh thư viện định dạng dữ liệu, liên kết động với thư viện hệ thống và nạp plugin tùy chọn khi người dùng kích hoạt chức năng.

```mermaid
flowchart TD
    APP["Executable ứng dụng"]
    ST["Mã thư viện đã link tĩnh"]
    DY["Thư viện dùng chung được link động"]
    PL["Plugin được nạp theo nhu cầu"]
    OS["Dịch vụ hệ điều hành"]
    APP --> ST
    APP --> DY
    APP --> OS
    APP -.->|"Khi bật chức năng"| PL
```

Khi phân tích một sản phẩm, nên lập **bản đồ phụ thuộc theo từng thành phần** thay vì dán một nhãn duy nhất «static» hoặc «dynamic» cho toàn bộ ứng dụng.

Ví dụ:

| Thành phần | Cách kết nối | Thời điểm |
| --- | --- | --- |
| Bộ phân tích dữ liệu nhỏ | Link tĩnh | Build |
| Thư viện hệ thống | Link động | Nạp chương trình |
| Plugin xuất báo cáo | Dynamic loading | Khi người dùng gọi chức năng |
| Cơ sở dữ liệu từ xa | Kết nối dịch vụ, không phải linking mã | Khi khởi tạo hoặc khi cần truy cập |

Phân biệt rõ giúp tránh gọi một dịch vụ mạng là «thư viện liên kết động» hoặc coi mọi module được nạp muộn đều là shared library theo cùng một cơ chế.

## 13. Tình huống thực tế: vì sao ứng dụng chạy trên máy build nhưng lỗi ở máy đích?

Một executable được tạo thành công trong môi trường build. Trên máy phát triển, ứng dụng chạy bình thường; khi triển khai sang máy sạch, loader báo không tìm thấy thư viện `lib-format`.

Phân tích:

1. Mã ứng dụng đã được biên dịch và linker tạo được executable.
2. Executable có tham chiếu tới `lib-format` dưới dạng phụ thuộc động.
3. Máy phát triển đã có thư viện đó nên loader tìm được và ứng dụng chạy.
4. Máy đích không có thư viện hoặc đường dẫn tìm kiếm không bao gồm nơi chứa nó.
5. Lỗi xuất hiện ở **giai đoạn nạp/liên kết động**, trước khi phần nghiệp vụ tương ứng được thực thi.

Các cách khắc phục có thể gồm:

- Cài đúng phiên bản thư viện dùng chung trên máy đích.
- Đóng gói thư viện cùng ứng dụng và cấu hình đường dẫn nạp an toàn.
- Chuyển phần phụ thuộc phù hợp sang liên kết tĩnh rồi build lại.
- Dùng một gói triển khai có kiểm soát runtime/thư viện rõ ràng.

Không nên chỉ sao chép ngẫu nhiên một file cùng tên vào thư mục hệ thống. Cần xác minh nguồn gốc, phiên bản, ABI, kiến trúc và quyền truy cập.

## 14. Chẩn đoán lỗi theo giai đoạn

| Triệu chứng | Giai đoạn có thể liên quan | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| Linker báo không tìm thấy symbol | Build/link | Thư viện có định nghĩa symbol không? Có chọn đúng phiên bản/kiến trúc không? |
| Linker báo nhiều định nghĩa trùng | Build/link | Có nhiều object/library cùng xuất symbol không? Quy tắc ưu tiên nào áp dụng? |
| Executable không tìm thấy shared library | Nạp | Thư viện có được cài/đóng gói? Loader tìm ở những đường dẫn nào? |
| Thư viện tồn tại nhưng không nạp được | Nạp | Sai kiến trúc, ABI, định dạng, phụ thuộc bắc cầu hoặc quyền? |
| Không tìm được symbol khi khởi động | Dynamic linking | Symbol có được export? Phiên bản thư viện có tương thích? |
| Lỗi chỉ xuất hiện khi gọi chức năng hiếm dùng | Lazy binding hoặc dynamic loading | Symbol/plugin được giải quyết lúc nào? Có module bị thiếu? |
| Chương trình chạy nhưng hành vi sai sau khi cập nhật thư viện | Runtime/ABI | Có thay đổi ABI, hành vi hoặc dữ liệu không tương thích? |
| Ứng dụng nạp thư viện không mong muốn | Loader/security | Đường dẫn tìm kiếm, quyền thư mục và nguồn thư viện có đáng tin cậy? |

**Đừng suy luận giai đoạn chỉ từ thông báo «library error».** Hãy xác định lỗi phát sinh khi build, lúc loader chuẩn bị tiến trình, lúc binding symbol hay trong lần gọi hàm thực tế.

## 15. Chọn cách liên kết theo yêu cầu vận hành

Không có một lựa chọn tốt nhất cho mọi chương trình. Một số câu hỏi hữu ích:

1. **Máy đích có được quản lý tập trung không?** Nếu có, cài và cập nhật thư viện dùng chung có thể thuận lợi; nếu môi trường không đồng nhất, bundle hoặc static link có thể giảm yêu cầu chuẩn bị.
2. **Ứng dụng cần dùng chung thư viện với nhiều tiến trình không?** Shared library có thể giảm trùng lặp mã và hỗ trợ cập nhật tập trung.
3. **Tần suất vá bảo mật và trách nhiệm phát hành ra sao?** Static link thường yêu cầu rebuild; dynamic link cần kiểm soát tương thích và phiên bản tại máy đích.
4. **Có cần nạp plugin hoặc tính năng tùy chọn không?** Dynamic loading có thể giúp mở rộng sau startup, nhưng cần kiểm tra nguồn gốc và hợp đồng module.
5. **Mục tiêu startup là gì?** Nạp và binding nhiều thư viện có thể tăng thời gian khởi động; lazy binding có thể chuyển chi phí sang lần gọi đầu.
6. **Tạo tác cần tái lập đến mức nào?** Cần khóa phiên bản, lưu metadata và kiểm thử chính xác các thư viện được sử dụng.
7. **Nền tảng hỗ trợ gì?** Định dạng binary, loader, ABI, chính sách bảo mật và công cụ build có thể giới hạn lựa chọn.

### Gợi ý theo bối cảnh

| Bối cảnh | Hướng thường được cân nhắc | Điều cần xác minh |
| --- | --- | --- |
| Công cụ nhỏ triển khai trên nhiều máy không được quản lý đồng nhất | Link tĩnh các thư viện phù hợp | Kích thước, giấy phép, phụ thuộc OS còn lại và cập nhật bảo mật |
| Nhiều ứng dụng trong một nền tảng có runtime/thư viện chuẩn được quản lý | Link động | Tương thích ABI, phiên bản và quy trình cập nhật chung |
| Ứng dụng có plugin tùy chọn | Dynamic loading cho plugin | Chữ ký/nguồn tin cậy, API module, lỗi nạp muộn |
| Thiết bị nhúng có bộ nhớ hạn chế và cấu hình cố định | Link tĩnh có thể phù hợp | Dung lượng binary, khả năng vá và tái tạo firmware |
| Dịch vụ server có image triển khai bất biến | Có thể bundle shared libraries trong image | Image được cập nhật và phát hành lại khi thư viện có bản vá |

Đây là định hướng để đặt câu hỏi, không phải công thức thay thế đo đạc hoặc yêu cầu của nền tảng cụ thể.

## 16. Checklist kiểm tra phụ thuộc liên kết

- [ ] Liệt kê các module/object và thư viện mà ứng dụng sử dụng.
- [ ] Phân loại từng phụ thuộc: link tĩnh, link động, dynamic loading hay dịch vụ ngoài.
- [ ] Ghi nhận phiên bản, kiến trúc, ABI và nguồn cung cấp của từng thư viện.
- [ ] Xác định symbol bắt buộc được giải quyết ở build, load hay lần gọi đầu.
- [ ] Kiểm tra đường dẫn tìm kiếm thư viện và quyền ghi các thư mục đó.
- [ ] Thử chạy trên môi trường sạch tương đương máy đích.
- [ ] Kiểm tra cả tính năng hiếm dùng có nạp module theo nhu cầu.
- [ ] Xác minh cập nhật thư viện không phá vỡ ứng dụng đang triển khai.
- [ ] Có quy trình rebuild hoặc cập nhật shared library khi có bản vá.
- [ ] Kiểm kê thành phần để phát hiện mã/thư viện cũ hoặc không rõ nguồn gốc.

Checklist này áp dụng cho quy trình build và vận hành. Có thể bổ sung kiểm tra riêng cho định dạng binary, công cụ linker/loader hoặc chính sách của hệ điều hành mục tiêu.

## 17. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Liên kết là một phần khác của biên dịch nên không cần quan tâm riêng.» | Liên kết giải quyết tham chiếu giữa các đơn vị mã và có thể thất bại dù từng đơn vị đã biên dịch thành công. |
| «Liên kết tĩnh nghĩa là không cần loader.» | Executable vẫn cần được nạp vào môi trường thực thi; chỉ những thư viện đã link tĩnh không cần được tìm như file riêng. |
| «Liên kết động luôn diễn ra hoàn toàn lúc build.» | Build ghi metadata/phụ thuộc; loader/dynamic linker còn phải tìm thư viện và giải quyết tham chiếu lúc nạp hoặc muộn hơn. |
| «Có shared library thì mọi tiến trình dùng chung toàn bộ dữ liệu của nó.» | Chủ yếu các trang mã phù hợp có thể được chia sẻ; dữ liệu ghi được thường có trạng thái riêng. |
| «Link tĩnh đảm bảo executable chạy trên mọi OS và CPU.» | Vẫn phụ thuộc kiến trúc, định dạng executable, ABI và giao diện hệ thống. |
| «Chỉ cần thay shared library là mọi ứng dụng tự động an toàn.» | Bản mới phải tương thích; tiến trình đang chạy có thể vẫn giữ bản đã nạp trước đó. |
| «Dynamic loading và dynamic linking là cùng một thao tác.» | Một khái niệm nhấn mạnh cách kết nối thư viện; khái niệm kia nhấn mạnh việc nạp thành phần tại thời điểm runtime. |
| «Lỗi thiếu symbol chỉ có thể xuất hiện lúc startup.» | Với binding trì hoãn hoặc module nạp muộn, lỗi có thể chỉ xuất hiện khi chức năng được gọi. |
| «Static linking không có rủi ro bảo mật chuỗi cung ứng.» | Mã thư viện lỗi thời hoặc độc hại vẫn có thể được nhúng vào binary. |

## 18. Tự kiểm tra

**Câu 1.** Hai object file đã biên dịch thành công, nhưng linker báo tham chiếu tới `calculate_total` không được giải quyết. Lỗi nằm ở hoạt động nào và cần kiểm tra điều gì?

**Câu 2.** Một executable được link tĩnh thư viện xử lý dữ liệu, nhưng máy đích vẫn báo sai kiến trúc. Vì sao liên kết tĩnh không giải quyết được lỗi này?

**Câu 3.** Một chương trình dùng shared library. Máy A chạy được, máy B không chạy vì thiếu thư viện. Thành phần nào có trách nhiệm tìm và nạp thư viện khi khởi chạy?

**Câu 4.** Một ứng dụng khởi động thành công nhưng lỗi ở lần đầu người dùng mở chức năng xuất báo cáo. Những cơ chế nào có thể khiến phụ thuộc chỉ được phát hiện lúc đó?

**Câu 5.** Hai tiến trình dùng cùng shared library. Có thể nói mọi vùng nhớ của thư viện được chia sẻ giữa hai tiến trình không?

**Câu 6.** Nhóm vận hành cập nhật shared library trên máy chủ. Vì sao cần kiểm thử các ứng dụng đang phụ thuộc thư viện đó?

**Câu 7.** Một ứng dụng link tĩnh thư viện A và link động thư viện B. Có thể phân loại toàn bộ ứng dụng là «chỉ static» không?

### Gợi ý đáp án

1. Đây là lỗi **liên kết ở build/link**. Cần xác minh có module định nghĩa symbol, symbol có được export, thư viện đúng đã được đưa vào lệnh link và phiên bản/kiến trúc có phù hợp.
2. Link tĩnh kết hợp mã thư viện nhưng không biến chỉ thị của kiến trúc này thành chỉ thị của kiến trúc khác; executable vẫn cần CPU và hệ điều hành tương thích.
3. **Loader/dynamic linker** của nền tảng tìm và chuẩn bị shared library, dựa trên metadata và chính sách tìm kiếm.
4. **Lazy binding**, **dynamic loading** hoặc nạp plugin theo nhu cầu có thể trì hoãn việc tìm thư viện/symbol đến lần đầu sử dụng.
5. **Không.** Các trang mã phù hợp có thể được chia sẻ; vùng dữ liệu ghi được và trạng thái tiến trình thường riêng biệt.
6. Bản mới có thể thay đổi ABI, symbol hoặc hành vi; ứng dụng cũ có thể không tương thích dù thư viện cùng tên.
7. **Không.** Cần mô tả theo từng phụ thuộc; ứng dụng đang kết hợp cả liên kết tĩnh và động.

## 19. Ghi nhớ

Khi theo dõi vòng đời của một tạo tác, hãy tách rõ:

- **Biên dịch** tạo ra biểu diễn mã từ mã nguồn hoặc đầu vào khác.
- **Liên kết** kết nối các tham chiếu tới định nghĩa và xử lý các địa chỉ liên quan.
- **Nạp** đưa mã/thư viện vào môi trường thực thi và hoàn tất những bước cần thiết để có thể gọi mã.

**Liên kết tĩnh** đưa mã thư viện được chọn vào tạo tác trong giai đoạn build/link. **Liên kết động** giữ thư viện thành thành phần riêng và giải quyết kết nối tại thời điểm nạp hoặc theo nhu cầu. Mỗi cách có đánh đổi về kích thước, chia sẻ bộ nhớ, thời gian khởi động, tương thích, cập nhật và bảo mật; một chương trình có thể kết hợp cả hai.

Đối với **runtime của chương trình và phần mềm nói chung**, hiểu liên kết giúp giải thích vì sao một binary đã build vẫn có thể thiếu thư viện khi khởi chạy, vì sao bản cập nhật shared library có thể ảnh hưởng nhiều ứng dụng, và vì sao lỗi phụ thuộc đôi khi chỉ xuất hiện khi một tính năng được gọi. Đây là nền tảng để phân tích các bước nạp mã, khởi tạo module và thực thi trong nhiều loại phần mềm khác nhau.
