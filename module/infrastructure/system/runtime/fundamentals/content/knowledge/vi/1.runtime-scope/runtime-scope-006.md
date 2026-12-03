# Ranh giới giữa runtime, hệ điều hành, phần cứng và ứng dụng

## 1. Vì sao cần phân biệt các ranh giới?

Khi một chương trình đang chạy, nhiều thành phần cùng tham gia tạo ra kết quả: mã ứng dụng quyết định phải làm gì, các cơ chế runtime giúp thực thi mã, hệ điều hành quản lý tài nguyên chung, còn phần cứng thực hiện các thao tác vật lý. Một yêu cầu tưởng chừng đơn giản như “đọc tệp cấu hình” có thể đi qua cả bốn phạm vi này.

Trong module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, từ *runtime* được xét theo nghĩa **các cơ chế và môi trường phục vụ việc thực thi chương trình hoặc phần mềm nói chung**. Đây không phải tên của runtime thuộc một ngôn ngữ cụ thể.

Điểm dễ nhầm là các phạm vi trên **không nhất thiết tạo thành bốn tầng tách biệt trong mọi hệ thống**. Một ứng dụng có thể gọi trực tiếp dịch vụ hệ điều hành; một runtime có thể nằm trong chính tiến trình ứng dụng; một thiết bị nhúng có thể chạy chương trình mà không có hệ điều hành đầy đủ. Vì vậy, nên xác định ranh giới bằng **trách nhiệm và cơ chế thực hiện** thay vì chỉ dựa vào tên thư viện, tên tiến trình hoặc sơ đồ tầng.

Sau bài này, người học có thể:

- Phân biệt vai trò của ứng dụng, runtime, hệ điều hành và phần cứng.
- Theo dõi đường đi của một yêu cầu từ logic ứng dụng đến tài nguyên máy.
- Giải thích vì sao một chức năng như quản lý bộ nhớ hoặc lập lịch có thể xuất hiện ở nhiều phạm vi.
- Nhận diện các biến thể: chương trình native, môi trường thực thi có máy ảo, trình duyệt, container và hệ thống không có hệ điều hành.
- Phân tích lỗi và vấn đề hiệu năng mà không tự động quy mọi hiện tượng phát sinh khi chạy về runtime.

## 2. Bốn phạm vi: ai chịu trách nhiệm cho điều gì?

| Phạm vi | Trách nhiệm điển hình | Ví dụ cụ thể |
| --- | --- | --- |
| **Ứng dụng (application)** | Thực hiện mục tiêu nghiệp vụ, xử lý dữ liệu, quyết định luồng công việc và cách phản hồi người dùng. | Kiểm tra đơn hàng, tính tổng tiền, chọn nội dung cần ghi log. |
| **Runtime** | Cung cấp cơ chế giúp mã thực thi trong một mô hình chạy cụ thể: khởi tạo môi trường, nạp mã hoặc thành phần, quản lý đối tượng/bộ nhớ, điều phối tác vụ, xử lý lỗi, cung cấp thư viện thực thi… tùy kiến trúc. | Bộ thực thi mã trung gian, vòng lặp sự kiện, thư viện cấp phát bộ nhớ, bộ thu gom rác nếu có. |
| **Hệ điều hành (operating system)** | Quản lý và phân phối tài nguyên máy; cung cấp tiến trình, luồng, bộ nhớ ảo, hệ thống tệp, mạng, cơ chế bảo vệ và giao diện truy cập thiết bị. | Kernel lập lịch luồng, kiểm tra quyền mở tệp, quản lý socket, điều khiển thiết bị qua driver. |
| **Phần cứng (hardware)** | Thực thi lệnh máy và cung cấp tài nguyên vật lý để lưu trữ, tính toán, truyền dữ liệu. | CPU, RAM, bộ điều khiển lưu trữ, GPU, thiết bị mạng. |

**Ứng dụng trả lời “chạy để làm gì?”; runtime trả lời “mã được tổ chức và hỗ trợ thực thi như thế nào?”; hệ điều hành trả lời “tài nguyên hệ thống được cấp phát, bảo vệ và truy cập ra sao?”; phần cứng trả lời “các phép xử lý và I/O diễn ra trên thiết bị nào?”.** Đây là cách phân định trách nhiệm, không phải quy tắc rằng một hành vi chỉ có thể thuộc đúng một phạm vi.

Ví dụ, “quản lý bộ nhớ” có ít nhất ba ý khác nhau: ứng dụng quyết định lưu thông tin gì và giữ tham chiếu nào; runtime hoặc thư viện cấp phát quản lý vùng nhớ cấp cho các đối tượng; hệ điều hành quản lý ánh xạ bộ nhớ ảo và trang nhớ; RAM là nơi chứa nhiều dữ liệu đang hoạt động. Một runtime không nhất thiết phải có bộ thu gom rác, và hệ điều hành không biết toàn bộ ý nghĩa nghiệp vụ của các đối tượng trong ứng dụng.

## 3. Đường đi giữa các phạm vi

Sơ đồ sau mô tả quan hệ **yêu cầu dịch vụ** thường gặp khi có hệ điều hành:

~~~mermaid
flowchart TD
    A["Ứng dụng<br/>Logic nghiệp vụ"]
    R["Runtime / thư viện thực thi<br/>Cơ chế hỗ trợ chạy mã"]
    O["Hệ điều hành<br/>Kernel và dịch vụ hệ thống"]
    H["Phần cứng<br/>CPU, RAM, thiết bị I/O"]
    A -->|"Gọi API hoặc dùng cơ chế thực thi"| R
    A -->|"Có thể gọi dịch vụ hệ thống trực tiếp"| O
    R -->|"Yêu cầu dịch vụ hệ thống khi cần"| O
    O -->|"Điều phối tài nguyên, giao tiếp thiết bị"| H
~~~

Mũi tên thể hiện quan hệ sử dụng dịch vụ, **không** có nghĩa CPU chỉ thực thi mã ứng dụng thông qua runtime rồi qua hệ điều hành. CPU trực tiếp thực thi lệnh máy của ứng dụng, runtime và kernel ở những thời điểm/chế độ phù hợp. Khi cần một thao tác được hệ điều hành bảo vệ, mã trong tiến trình sử dụng giao diện hệ thống để chuyển yêu cầu cho kernel. Những phép tính thuần túy có thể chạy trong không gian người dùng mà không cần gọi kernel mỗi lần.

### Ví dụ: đọc tệp cấu hình

1. **Ứng dụng** quyết định cần đọc tệp nào và sử dụng dữ liệu vào việc gì.
2. **Thư viện hoặc runtime** (nếu ứng dụng dùng nó) cung cấp hàm đọc, quản lý bộ đệm, chuyển đổi dữ liệu hoặc biểu diễn lỗi. Ứng dụng cũng có thể gọi API hệ điều hành trực tiếp.
3. **Hệ điều hành** kiểm tra quyền, xác định tài nguyên tệp, dùng hệ thống tệp và bộ nhớ đệm, rồi thực hiện I/O nếu cần.
4. **Phần cứng** tham gia khi phải truy xuất thiết bị lưu trữ hoặc truyền dữ liệu vật lý; nếu dữ liệu đã nằm trong cache, có thể không phát sinh lần đọc thiết bị mới.
5. Dữ liệu hoặc mã lỗi quay về phía gọi; ứng dụng quyết định tiếp tục, thử lại hay thông báo cho người dùng.

Không nên nói rằng runtime “tự đọc ổ đĩa” chỉ vì ứng dụng gọi một hàm đọc của runtime. Hàm đó có thể chỉ là điểm vào thuận tiện để yêu cầu dịch vụ từ hệ điều hành.

### Đâu là ranh giới đặc quyền?

Trong hệ thống có cơ chế cách ly tiến trình thông thường, phần lớn mã ứng dụng và runtime chạy trong **user space**; kernel chạy ở **kernel space** với đặc quyền khác. Runtime không mặc nhiên có khả năng vượt qua quyền truy cập mà hệ điều hành áp đặt. Ví dụ, runtime có thể chuyển lỗi “không đủ quyền đọc tệp” thành một exception, nhưng quyết định cấp quyền tệp thường thuộc cơ chế bảo vệ của hệ điều hành.

Một môi trường thực thi có thể bổ sung giới hạn của chính nó, chẳng hạn hạn chế ứng dụng truy cập API nguy hiểm. Khi đó có **hai lớp kiểm soát**: chính sách của môi trường thực thi và cơ chế bảo vệ của hệ điều hành bên dưới. Cơ chế cụ thể phụ thuộc cách triển khai.

## 4. Những trách nhiệm dễ bị gán nhầm

| Vấn đề | Runtime hoặc thư viện thực thi có thể làm gì? | Hệ điều hành/phần cứng làm gì? |
| --- | --- | --- |
| **Khởi động chương trình** | Khởi tạo thư viện, tạo trạng thái thực thi, nạp mô-đun hoặc mã theo mô hình của mình. | Hệ điều hành tạo tiến trình và không gian địa chỉ, nạp chương trình theo định dạng được hỗ trợ; CPU bắt đầu thực thi lệnh. |
| **Bộ nhớ** | Phân bổ đối tượng, quản lý heap, giải phóng hoặc thu gom đối tượng tùy mô hình. | Kernel quản lý bộ nhớ ảo, trang nhớ, bảo vệ truy cập và tài nguyên vật lý; RAM lưu dữ liệu. |
| **Đồng thời** | Dùng hàng đợi tác vụ, vòng lặp sự kiện, coroutine hoặc bộ lập lịch ở mức người dùng nếu có. | Kernel lập lịch luồng/tiến trình lên CPU; các lõi CPU thực hiện lệnh song song khi đủ điều kiện. |
| **I/O** | Cung cấp API, chuẩn hóa kết quả, đệm hoặc chuyển đổi dữ liệu. | Kernel cung cấp giao diện I/O, mạng, hệ thống tệp và driver; thiết bị xử lý tín hiệu, lưu trữ hoặc truyền tải. |
| **Xử lý lỗi** | Phát hiện vi phạm quy tắc thực thi, tạo lỗi/exception, dọn dẹp tài nguyên theo cơ chế sẵn có. | Kernel báo lỗi hệ thống, bảo vệ tiến trình hoặc kết thúc thao tác/tiến trình; phần cứng có thể phát hiện lỗi vật lý. |
| **Bảo vệ** | Kiểm tra kiểu, giới hạn API, sandbox hoặc kiểm tra bytecode nếu môi trường hỗ trợ. | Kernel thực thi quyền và cách ly ở mức hệ thống; phần cứng hỗ trợ đặc quyền CPU và bảo vệ bộ nhớ khi có. |

Đặc biệt, **lập lịch tác vụ của runtime không đồng nghĩa với lập lịch CPU của hệ điều hành**. Một runtime có thể chọn tác vụ nào tiếp tục trong một luồng; kernel vẫn quyết định khi nào luồng đó được chạy trên CPU. Tương tự, runtime có thể quản lý đối tượng trong heap, còn kernel vẫn quản lý các trang bộ nhớ chứa heap ấy.

## 5. Ranh giới thay đổi theo mô hình triển khai

### 5.1. Chương trình native chạy trên hệ điều hành

Một chương trình đã được biên dịch thành mã máy có thể chạy trực tiếp trên CPU sau khi được hệ điều hành nạp. Nó có thể dùng một thư viện runtime để chuẩn bị môi trường khởi động, cấp phát bộ nhớ hoặc cung cấp hàm tiện ích, nhưng **không bắt buộc phải có máy ảo, bộ thông dịch hay bộ thu gom rác**.

- Ứng dụng: thuật toán và quy tắc nghiệp vụ.
- Runtime/thư viện nếu có: mã khởi tạo và các dịch vụ thực thi được liên kết tĩnh hoặc động.
- Hệ điều hành: tạo tiến trình, cung cấp giao diện truy cập tài nguyên và bảo vệ.
- Phần cứng: thực thi tập lệnh máy phù hợp với kiến trúc CPU.

**Điểm cần nhớ:** mã máy chạy trực tiếp không có nghĩa chương trình bỏ qua hệ điều hành khi cần tệp, mạng hoặc quyền truy cập tài nguyên.

### 5.2. Chương trình chạy trong một môi trường thực thi có máy ảo

Ở mô hình này, hệ điều hành thường chạy một tiến trình chứa bộ thực thi. Bộ thực thi tải mã ứng dụng và có thể thông dịch, biên dịch trong lúc chạy, quản lý đối tượng, kiểm tra quy tắc thực thi hay cung cấp một bộ API thống nhất.

Môi trường thực thi chịu trách nhiệm cách mã ứng dụng được biểu diễn và chạy; hệ điều hành vẫn cung cấp tiến trình, quyền truy cập, bộ nhớ ảo và các thao tác I/O cơ bản. Nếu môi trường thực thi có thu gom rác, đó là cơ chế quản lý vòng đời đối tượng **bên trong** bộ nhớ được hệ thống cấp, không thay thế quản lý bộ nhớ của kernel.

### 5.3. Ứng dụng chạy trong trình duyệt

Một trình duyệt vừa là **ứng dụng của hệ điều hành**, vừa có thể đóng vai trò **môi trường thực thi cho mã của trang**. Nó cung cấp bộ thực thi mã, vòng lặp xử lý sự kiện và các API truy cập tài nguyên được kiểm soát. Các lệnh yêu cầu mạng, hiển thị hoặc lưu trữ có thể đi qua thành phần của trình duyệt rồi đến dịch vụ hệ điều hành và phần cứng.

Vì vậy, cùng một phần mềm có thể đóng vai trò “ứng dụng” khi nhìn từ hệ điều hành, nhưng là “runtime/host” khi nhìn từ đoạn mã được nó thực thi. Ranh giới được xác định theo **đối tượng đang phân tích**.

### 5.4. Thiết bị nhúng hoặc hệ thống bare-metal

Một chương trình có thể chạy trên vi điều khiển mà không cần hệ điều hành đầy đủ. Mã khởi động thiết lập stack, bộ nhớ và trạng thái thiết bị; ứng dụng hoặc các thư viện đi kèm có thể trực tiếp truy cập thanh ghi thiết bị, xử lý ngắt và tự điều phối tác vụ.

Trường hợp này cho thấy **hệ điều hành không phải điều kiện bắt buộc để có chương trình đang chạy hoặc có thành phần runtime**. Những trách nhiệm ở máy chủ thường thuộc kernel có thể được ứng dụng, thư viện hoặc firmware đảm nhận. Việc thiếu hệ điều hành không làm biến mất giới hạn của CPU, RAM hay thiết bị.

### 5.5. Container và nền tảng thực thi được quản lý

Container đóng gói ứng dụng cùng những thư viện, tệp và phụ thuộc cần thiết; công cụ container thiết lập cách ly và giới hạn tài nguyên, thường dựa trên cơ chế của **kernel hệ điều hành máy chủ**. Container thông thường không tự mang một kernel độc lập. Bên trong container, ứng dụng vẫn có thể cần runtime của riêng nó.

Các thuật ngữ như *container runtime* chỉ phần mềm phục vụ tạo và quản lý vòng đời container; chúng **khác trách nhiệm** với runtime hỗ trợ thực thi mã ứng dụng. Trên nền tảng chạy hàm hoặc dịch vụ được quản lý, nhà cung cấp còn có thể chuẩn bị tiến trình và cơ chế gọi hàm. Trong mọi trường hợp, cần hỏi rõ “runtime của cái gì?” trước khi so sánh.

## 6. Nhìn theo vòng đời thực thi

Các bước dưới đây mô tả **mô hình tổng quát**, không phải chuỗi bắt buộc cho mọi chương trình:

1. **Chuẩn bị:** mã ứng dụng và phụ thuộc được cung cấp dưới dạng thích hợp (mã máy, mã trung gian, script, firmware…). Công cụ biên dịch/đóng gói trước khi chạy không tự động được gọi là runtime.
2. **Bắt đầu:** hệ điều hành, firmware hoặc môi trường chủ khởi tạo bối cảnh thực thi; các thành phần runtime cần thiết thiết lập trạng thái ban đầu.
3. **Đang chạy:** CPU thực thi mã; ứng dụng dùng những cơ chế runtime và dịch vụ hệ thống cần cho tính toán, đồng thời hoặc I/O.
4. **Kết thúc:** ứng dụng có thể dọn dẹp; runtime có thể chạy các thủ tục kết thúc; hệ điều hành thu hồi tài nguyên do nó quản lý. Khi tiến trình bị dừng bất thường, không thể giả định mọi thủ tục dọn dẹp cấp ứng dụng đều đã chạy.

Một thành phần có thể tham gia cả lúc khởi động lẫn đang chạy. Ngược lại, trình biên dịch thường hoạt động trước khi chương trình bắt đầu, nhưng **biên dịch động trong lúc chạy** có thể là một cơ chế của runtime. Cách phân biệt đúng là xét *khi nào và nhằm mục đích gì* thành phần ấy hoạt động.

## 7. Tìm nguyên nhân sự cố theo ranh giới

Giả sử ứng dụng báo lỗi khi ghi một tệp. Thông báo có thể xuất hiện dưới dạng exception do runtime phát ra, nhưng nguyên nhân thực sự không nhất thiết nằm trong runtime:

| Dấu hiệu | Nên kiểm tra trước | Lý do |
| --- | --- | --- |
| Dữ liệu ghi sai định dạng hoặc sai đường dẫn theo nghiệp vụ | Logic và cấu hình ứng dụng | Ứng dụng quyết định *dữ liệu nào* và *đích nào* cần sử dụng. |
| API báo cách dùng không hợp lệ hoặc lỗi quản lý đối tượng | Hợp đồng API, trạng thái ứng dụng và cơ chế runtime | Runtime có thể phát hiện thao tác không hợp lệ trước khi gọi hệ thống. |
| Không đủ quyền truy cập tệp | Quyền của tiến trình, chính sách bảo vệ và đường dẫn trên hệ điều hành | Lỗi có thể được runtime chuyển thành exception dù quyết định từ OS. |
| Tài nguyên hoặc bộ nhớ bị giới hạn | Mức sử dụng của ứng dụng/runtime **và** giới hạn OS/container | Nguyên nhân có thể là giữ quá nhiều đối tượng, chính sách giới hạn hoặc thiếu tài nguyên máy. |
| I/O chậm hoặc gián đoạn | Bộ đệm, hàng đợi, kernel, hệ thống tệp, driver, thiết bị | Thời gian chờ có thể phát sinh ở nhiều phạm vi; cần số đo để xác nhận. |

Tương tự với hiệu năng: một độ trễ có thể do thuật toán ứng dụng, cơ chế thu gom bộ nhớ của một runtime có GC, tranh chấp lịch CPU, hoạt động mạng hay tốc độ lưu trữ. **Triệu chứng xuất hiện khi chương trình đang chạy chưa đủ để kết luận đó là “lỗi runtime”.** Cần quan sát thời gian CPU, trạng thái luồng/tác vụ, bộ nhớ, lời gọi hệ thống và I/O tùy trường hợp.

## 8. Những cách gọi “runtime” dễ gây hiểu lầm

- **Runtime như thời điểm:** “runtime error” đôi khi chỉ có nghĩa lỗi phát sinh *trong khi chạy*, chứ chưa xác định thành phần runtime nào gây lỗi.
- **Runtime như bộ phận phần mềm:** máy ảo, bộ thông dịch, thư viện thực thi hoặc môi trường host cung cấp cơ chế cho chương trình chạy. Đây là nghĩa chính khi so sánh với ứng dụng và hệ điều hành trong bài.
- **Runtime environment (môi trường chạy):** có thể được dùng rộng để chỉ tổ hợp runtime, thư viện, biến môi trường, cấu hình, tài nguyên và dịch vụ phụ thuộc. Thuật ngữ này rộng hơn một thành phần runtime đơn lẻ.
- **Container runtime / cloud runtime:** thường nhấn mạnh cơ chế quản lý vòng đời container hoặc cung cấp môi trường chạy trên nền tảng. Không nên tự động đồng nhất chúng với runtime của mã ứng dụng.
- **Runtime khác SDK và bộ công cụ build:** SDK thường phục vụ phát triển/đóng gói, còn runtime tham gia khi phần mềm hoạt động. Một bộ sản phẩm có thể phân phối cả hai; tên gói không quyết định chức năng ở từng thời điểm.

## 9. Tự kiểm tra qua tình huống

**Tình huống A — Tính toán thuần túy.** Một ứng dụng thực hiện hàng triệu phép cộng trong bộ nhớ, không gọi tệp hay mạng. Có phải mỗi phép cộng đều đi qua kernel? **Không.** CPU có thể thực thi trực tiếp lệnh của chương trình trong user space; runtime có thể tham gia cách biểu diễn hoặc tối ưu mã, nhưng kernel không cần xử lý từng phép cộng.

**Tình huống B — Hai cấp lập lịch.** Một môi trường thực thi chạy hàng nghìn tác vụ logic trên một số ít luồng hệ điều hành. Ai quyết định tác vụ nào tiếp tục và ai chọn luồng nào chiếm CPU? **Bộ lập lịch ở mức runtime** có thể quyết định tác vụ logic; **kernel** quyết định lập lịch các luồng hệ điều hành trên CPU. Hai lựa chọn có thể tương tác và cùng ảnh hưởng độ trễ.

**Tình huống C — Chạy trong container.** Một chương trình được chuyển vào container nhưng vẫn phụ thuộc vào API hệ điều hành và một bộ thực thi mã. Có phải container đã thay thế cả OS lẫn bộ thực thi của chương trình? **Không.** Container thường chia sẻ kernel của máy chủ và chỉ đóng gói/cấu hình môi trường; bộ thực thi ứng dụng, nếu cần, vẫn phải có sẵn.

**Tình huống D — Lỗi ghi tệp.** Runtime trả về ngoại lệ “permission denied”. Có thể kết luận phần quản lý exception của runtime bị hỏng? **Không.** Trước tiên phải kiểm tra quyền truy cập do OS hoặc sandbox áp dụng, cùng đường dẫn và danh tính tiến trình. Exception là hình thức chuyển lỗi đến ứng dụng, không mặc nhiên là nguồn gốc của lỗi.

## 10. Ghi nhớ khi phân tích một hệ thống

Để xác định một hành vi thuộc phạm vi nào, hãy lần lượt hỏi: **(1)** ứng dụng đang muốn đạt kết quả nghiệp vụ gì; **(2)** cơ chế runtime nào đang giúp thực thi yêu cầu đó, nếu có; **(3)** thao tác nào cần dịch vụ hoặc đặc quyền hệ điều hành; **(4)** tài nguyên phần cứng nào thực sự tham gia. Sau đó kiểm tra xem hệ thống có bỏ qua một lớp, gộp nhiều vai trò vào cùng tiến trình, hoặc không có hệ điều hành hay không.

Ranh giới cốt lõi là **trách nhiệm**: runtime hỗ trợ mô hình thực thi, OS quản lý và bảo vệ tài nguyên hệ thống, phần cứng cung cấp năng lực vật lý, còn ứng dụng quyết định mục đích sử dụng. Phân định như vậy giúp hiểu đường đi của một yêu cầu, thiết kế phụ thuộc triển khai và xác định nguyên nhân lỗi mà không phụ thuộc vào bất kỳ ngôn ngữ lập trình nào.
