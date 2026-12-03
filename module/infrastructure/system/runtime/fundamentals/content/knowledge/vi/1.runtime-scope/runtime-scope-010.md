# Cách học runtime độc lập với cú pháp và hệ sinh thái của một ngôn ngữ

> **Chương:** Phạm vi runtime  
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung. Bài học tập trung vào điều gì xảy ra **khi chương trình đang chạy**, bất kể mã nguồn được viết bằng ngôn ngữ nào, được biên dịch thành mã máy, thực thi qua máy ảo hay được diễn dịch.

## 1. Vì sao cần học runtime theo cách độc lập với ngôn ngữ?

Khi đọc mã nguồn, ta thường nhìn thấy các câu lệnh, hàm, đối tượng và thư viện. Nhưng để lý giải một chương trình khởi động chậm, dùng nhiều bộ nhớ, bị treo khi chờ dữ liệu hoặc dừng đột ngột, chỉ hiểu cú pháp là chưa đủ. Ta phải theo dõi **quá trình thực thi**: ai khởi chạy chương trình, tác vụ nào được thực hiện, trạng thái được giữ ở đâu, chương trình tương tác với hệ điều hành và thiết bị thế nào, và điều gì xảy ra khi có lỗi.

Những câu hỏi đó xuất hiện ở nhiều loại phần mềm:

- Một công cụ dòng lệnh được mở, đọc tệp, xử lý dữ liệu rồi kết thúc.
- Một dịch vụ chạy lâu dài, nhận yêu cầu qua mạng và trả kết quả.
- Một ứng dụng giao diện chờ thao tác người dùng trong khi vẫn thực hiện công việc nền.
- Một chương trình chạy trong máy ảo, sandbox, container hoặc môi trường nhúng.

Cú pháp và công cụ của từng hệ sinh thái có thể khác nhau, nhưng người học vẫn có thể sử dụng cùng một bộ câu hỏi về **vòng đời, thực thi, trạng thái, tài nguyên, tương tác bên ngoài, lỗi và quan sát**. Đây là cách học runtime có khả năng chuyển giao giữa các nền tảng.

Sau bài này, bạn cần có khả năng:

1. Phân biệt runtime với mã nguồn, công cụ xây dựng, thư viện, hệ điều hành và môi trường triển khai.
2. Mô tả đường đi từ lúc một chương trình được yêu cầu chạy đến lúc nó kết thúc.
3. Phân tích một hiện tượng thực thi bằng các khái niệm chung như tiến trình, luồng, tác vụ, bộ nhớ, I/O, lập lịch và xử lý lỗi.
4. Thiết kế phép quan sát nhỏ, đối chiếu dự đoán với bằng chứng, rồi áp dụng mô hình giải thích đó cho một nền tảng khác.

## 2. Thống nhất nghĩa của “runtime” trước khi học

Từ *runtime* thường được dùng theo ba nghĩa liên quan nhưng không hoàn toàn trùng nhau:

| Cách dùng | Câu hỏi mà nó trả lời | Ví dụ khái quát |
|---|---|---|
| **Thời điểm thực thi** (*run time*) | Điều gì xảy ra trong khi chương trình chạy, khác với lúc thiết kế hoặc xây dựng? | Một lỗi chỉ xuất hiện khi nhận đầu vào cụ thể |
| **Cơ chế hỗ trợ thực thi** (*runtime system*) | Thành phần nào cung cấp dịch vụ cần thiết để mã chương trình thực hiện công việc? | Quản lý thực thi, quản lý bộ nhớ, xử lý lỗi hoặc điều phối tác vụ |
| **Môi trường thực thi** (*runtime environment*) | Chương trình được chạy trong những điều kiện và tài nguyên nào? | Hệ điều hành, máy ảo, thư viện có mặt, biến môi trường, quyền truy cập và cấu hình |

Trong tài liệu này, **runtime của chương trình/phần mềm** là phạm vi bao quát cả hiện tượng thực thi lẫn các cơ chế và điều kiện hỗ trợ nó. Không giả định mọi chương trình đều có một thành phần duy nhất mang tên “runtime”, hoặc đều dùng bộ thu gom rác, máy ảo hay vòng lặp sự kiện.

### Các ranh giới dễ nhầm

| Khái niệm | Vai trò chính | Điều không nên đồng nhất |
|---|---|---|
| **Mã nguồn** | Biểu diễn ý định và logic chương trình | Mã nguồn không tự mô tả đầy đủ cách tài nguyên được cấp phát hoặc lịch thực thi thực tế |
| **Công cụ xây dựng** (*build tool/compiler*) | Chuẩn bị, kiểm tra hoặc chuyển đổi tạo phẩm trước khi chạy; một số hệ thống cũng biên dịch trong lúc chạy | Thời điểm build và thời điểm chạy không nhất thiết tách tuyệt đối |
| **Hệ điều hành** | Khi có mặt, cung cấp tiến trình, luồng, vùng nhớ, tệp, mạng, cơ chế bảo vệ và lịch CPU | Hệ điều hành không quyết định toàn bộ logic hoặc mọi tác vụ nội bộ ứng dụng |
| **Runtime system** | Cung cấp cơ chế hỗ trợ quá trình chạy, tùy mô hình phần mềm | Không phải runtime nào cũng có VM, JIT, GC hoặc bộ lập lịch tác vụ |
| **Thư viện/framework** | Cung cấp chức năng và quy ước lập trình | Một thư viện có thể tham gia runtime nhưng không mặc nhiên là toàn bộ runtime |
| **Máy ảo/sandbox** | Thực thi theo mô hình hoặc giới hạn nhất định | Có nhiều kiểu máy ảo và sandbox; không thể suy ra cùng cơ chế |
| **Container** | Đóng gói và cách ly môi trường tiến trình bằng các tính năng của nền tảng chủ | Container không tự động đồng nghĩa với máy ảo hay runtime ngôn ngữ |

**Ví dụ:** Một chương trình đọc tệp có thể gọi một hàm thư viện. Lời gọi đó được triển khai qua nhiều lớp: mã ứng dụng → thư viện hoặc runtime system → giao diện của hệ điều hành → hệ thống tệp và thiết bị. Tùy nền tảng, một số lớp có thể gộp lại, bị thay thế hoặc vắng mặt. Hãy học **trách nhiệm của mỗi lớp**, không học thuộc một chuỗi lời gọi cố định.

## 3. Dùng vòng đời chương trình làm bản đồ kiến thức

Một cách tiếp cận hữu ích là bắt đầu từ câu hỏi: **Từ lúc nhận lệnh chạy, chương trình đã trải qua những sự kiện nào?**

~~~mermaid
flowchart TD
    A["Yêu cầu chạy chương trình"] --> B["Môi trường tạo ngữ cảnh thực thi"]
    B --> C["Nạp mã và thiết lập trạng thái ban đầu"]
    C --> D["Khởi tạo những cơ chế cần thiết"]
    D --> E["Thực thi công việc"]
    E --> F{"Còn việc cần xử lý?"}
    F -->|Có| E
    F -->|Không hoặc có điều kiện dừng| G["Thu dọn tài nguyên / kết thúc"]
    E -.-> H["Lỗi, tín hiệu, hủy tác vụ"]
    H --> G
~~~

Sơ đồ trên là **mô hình suy nghĩ**, không phải cam kết mọi chương trình đều trải qua các bước theo cùng thứ tự. Ví dụ, mã có thể được nạp hoặc biên dịch thêm trong khi chạy; một dịch vụ có thể hoạt động cho đến khi nhận tín hiệu dừng; chương trình nhúng có thể không có tiến trình kiểu hệ điều hành thông thường.

Hãy tìm hiểu từng chặng bằng các câu hỏi độc lập với ngôn ngữ:

| Chặng | Câu hỏi cần trả lời | Bằng chứng có thể quan sát |
|---|---|---|
| **Khởi chạy** | Ai yêu cầu chạy? Ngữ cảnh thực thi mới có được tạo không? | Thời điểm bắt đầu, định danh tiến trình nếu có, tham số đầu vào |
| **Nạp và khởi tạo** | Mã và dữ liệu ban đầu được đưa vào đâu? Thành phần nào cần sẵn sàng trước khi nhận việc? | Log khởi động, các tệp/thư viện được nạp, lượng bộ nhớ ban đầu |
| **Thực hiện** | Công việc nào đang sử dụng CPU, công việc nào phải chờ? | Thời lượng CPU, thời gian thực, trạng thái tác vụ, sự kiện I/O |
| **Tương tác** | Chương trình đọc/ghi gì? Thành phần nào cấp quyền hoặc thực hiện thao tác? | Lưu lượng mạng, truy cập tệp, thông báo từ hệ điều hành |
| **Kết thúc** | Vì sao dừng? Có tài nguyên nào phải giải phóng hoặc trạng thái nào phải lưu? | Mã thoát nếu có, thông báo lỗi, kết nối đóng, log kết thúc |

**Hai câu hỏi luôn đi cùng nhau:** “Ai chịu trách nhiệm cho việc này?” và “Dấu hiệu nào cho thấy việc đó đã xảy ra?”. Câu thứ nhất tạo mô hình; câu thứ hai giúp kiểm chứng.

## 4. Sáu trục kiến thức nên học ở mọi nền tảng

### 4.1. Đơn vị thực thi và cách công việc được lập lịch

Trước hết, phân biệt các mức thường gặp:

- **Tiến trình (process):** một ngữ cảnh thực thi có tài nguyên và ranh giới bảo vệ do hệ điều hành quản lý, khi môi trường hỗ trợ tiến trình.
- **Luồng (thread):** một dòng thực thi có thể được hệ điều hành lập lịch; nhiều luồng trong cùng tiến trình thường chia sẻ phần lớn không gian địa chỉ.
- **Tác vụ (task/job/coroutine):** một đơn vị công việc do ứng dụng hoặc runtime định nghĩa; nó có thể được thực hiện trên một hay nhiều luồng, tùy cơ chế điều phối.
- **CPU/core và bộ lập lịch:** nguồn lực thực thi chỉ thị và cơ chế phân phối thời gian sử dụng nguồn lực đó.

**Đồng thời** (*concurrency*) nghĩa là nhiều công việc đang tiến triển trong cùng một khoảng thời gian, kể cả khi phải xen kẽ. **Song song** (*parallelism*) nghĩa là có công việc thực sự chạy cùng lúc trên các tài nguyên thực thi khác nhau. Có đồng thời không đồng nghĩa có song song; có nhiều tác vụ cũng không đảm bảo có nhiều luồng hệ điều hành.

Đừng bắt đầu bằng việc ghi nhớ một API tạo luồng hay một từ khóa bất đồng bộ. Hãy bắt đầu bằng câu hỏi: “Khi công việc A phải chờ, công việc B có thể tiến triển không? Ai quyết định điều đó?”

### 4.2. Trạng thái, bộ nhớ và vòng đời dữ liệu

Quan sát dữ liệu theo ba chiều:

1. **Vị trí và phạm vi:** dữ liệu nằm trong không gian địa chỉ nào, vùng nhớ nào, hoặc một hệ thống bên ngoài như tệp/cơ sở dữ liệu?
2. **Chủ sở hữu và quyền truy cập:** ai có thể đọc, sửa hoặc chia sẻ dữ liệu? Dữ liệu có bị truy cập đồng thời không?
3. **Vòng đời:** dữ liệu tồn tại đến khi nào? Ai có trách nhiệm thu hồi tài nguyên liên quan?

Một số mô hình có ngăn xếp lời gọi, vùng cấp phát động, bộ đệm, bộ nhớ dùng chung, bộ quản lý bộ nhớ tự động hoặc thu hồi thủ công. Đây là **các cơ chế khả dĩ**, không phải một cấu trúc bắt buộc có mặt ở mọi chương trình.

Chú ý phân biệt **bộ nhớ ảo**, **bộ nhớ đang hiện diện trong RAM (resident memory)**, **bộ nhớ do bộ cấp phát quản lý** và **dung lượng tệp/ánh xạ**. Các chỉ số này không thể hoán đổi cho nhau. Việc một tiến trình tăng bộ nhớ hiện diện chưa đủ để kết luận chương trình bị rò rỉ bộ nhớ; có thể là bộ đệm, cache, dữ liệu cần dùng hoặc chính sách cấp phát.

### 4.3. I/O và các điểm chờ

Phần mềm tương tác với tệp, màn hình, thiết bị, mạng hoặc dịch vụ khác. Mỗi tương tác đều có thể phát sinh thời gian chờ, lỗi và quy tắc về quyền truy cập.

Hãy đặt năm câu hỏi: **Yêu cầu gì? Ai tiếp nhận? Khi nào có kết quả? Việc chờ ảnh hưởng đến đơn vị thực thi nào? Nếu quá thời hạn hoặc thất bại thì sao?**

Các thuật ngữ *blocking*, *non-blocking*, *synchronous* và *asynchronous* mô tả những khía cạnh khác nhau; không nên dùng thay nhau một cách tùy tiện. Chẳng hạn, một API bất đồng bộ có thể cho phép tác vụ gọi tiếp tục, nhưng bên dưới vẫn có luồng hoặc thiết bị đang chờ. Cách triển khai cụ thể phải được xác minh bằng tài liệu và quan sát.

### 4.4. Lỗi, tín hiệu và kết thúc bất thường

Một thất bại có thể xuất phát từ logic ứng dụng, dữ liệu đầu vào, hết tài nguyên, thiếu quyền, dịch vụ ngoài không phản hồi hoặc môi trường chấm dứt chương trình.

Để phân tích, lần theo ba câu:

- **Lỗi phát sinh ở đâu?** Ví dụ: đọc tệp không thành công.
- **Lỗi được biểu diễn và truyền đi thế nào?** Ví dụ: giá trị lỗi, ngoại lệ, sự kiện, mã trạng thái hoặc tín hiệu.
- **Ai xử lý, thử lại hoặc quyết định dừng?** Có thể là một tác vụ, ứng dụng, runtime hoặc môi trường chủ.

Đừng giả định mọi hệ thống có cơ chế ngoại lệ, mọi lỗi đều làm sập tiến trình, hay luôn có cơ hội thu dọn tài nguyên trước khi bị chấm dứt cưỡng bức.

### 4.5. Ranh giới với môi trường chạy

Một chương trình cần dựa vào các điều kiện bên ngoài: đầu vào, quyền, cấu hình, tệp, cổng mạng, dịch vụ, kiến trúc CPU hoặc các khả năng của môi trường chủ. Cùng một tạo phẩm phần mềm có thể hoạt động khác nhau khi một trong các điều kiện đó thay đổi.

Các phép so sánh nên giữ nguyên **khối lượng công việc** và thay đổi có kiểm soát một điều kiện: quyền truy cập, giới hạn bộ nhớ, độ trễ mạng, số tác vụ đồng thời hoặc kiểu môi trường chạy.

### 4.6. Quan sát và đo lường

Runtime không chỉ được nghiên cứu bằng cách đọc mã: nó được nghiên cứu qua **dấu vết thực thi**.

| Thước đo/dấu vết | Cho biết điều gì | Không tự chứng minh điều gì |
|---|---|---|
| **Thời gian thực (wall-clock elapsed time)** | Bao lâu từ lúc bắt đầu đến lúc kết thúc | Toàn bộ thời gian đó CPU đều bận |
| **Thời gian CPU** | Lượng thời gian CPU đã tiêu thụ theo cách đo của công cụ | Người dùng nhận kết quả nhanh hay chậm |
| **Bộ nhớ hiện diện (RSS/working set, tùy hệ điều hành)** | Ước lượng các trang bộ nhớ của tiến trình đang ở RAM theo định nghĩa công cụ | Dung lượng tất cả đối tượng còn sống hoặc có rò rỉ |
| **Lưu lượng và thời gian I/O** | Hoạt động trao đổi dữ liệu, thời gian chờ hoặc nghẽn ở đường I/O | Mọi độ trễ đều do đĩa/mạng |
| **Log, trace, mã thoát** | Thứ tự sự kiện được ghi, dấu hiệu thành công/thất bại | Toàn bộ sự kiện thực tế đã được ghi lại |

Giá trị đo cần kèm **đơn vị, điểm bắt đầu/kết thúc, môi trường và phương pháp đo**. Khi có khả năng, dùng đồng hồ đo thời lượng đơn điệu (*monotonic clock*) để đo khoảng thời gian; đồng hồ giờ thực có thể bị điều chỉnh trong lúc đo.

## 5. Đọc một tình huống thực thi mà không phụ thuộc cú pháp

Xét một chương trình xử lý báo cáo. Nó nhận tên tệp đầu vào, đọc dữ liệu, tính tổng, ghi tệp kết quả rồi kết thúc. Mô tả thuật toán bằng lời hoặc mã giả:

~~~text
BẮT ĐẦU
  nhận vị trí tệp đầu vào
  yêu cầu đọc tệp
  khi có dữ liệu, tính tổng các bản ghi hợp lệ
  yêu cầu ghi báo cáo đầu ra
  nếu thành công: thông báo hoàn tất
  nếu thất bại: thông báo lỗi tương ứng
KẾT THÚC
~~~

Mã giả trên không quy định nó chạy bằng một luồng, nhiều luồng, máy ảo hay mã máy. Đó là chủ ý: ta sẽ mô tả **hành vi nhìn từ runtime**.

| Sự kiện | Điều cần hỏi ở runtime | Dấu hiệu quan sát |
|---|---|---|
| 1. Chạy chương trình | Ai tạo ngữ cảnh chạy và cung cấp tham số? | Log bắt đầu, thời điểm tạo tiến trình nếu có |
| 2. Yêu cầu đọc | Đường đi qua thư viện/runtime/hệ điều hành là gì? | Hoạt động đọc tệp, thời lượng thao tác |
| 3. Chờ dữ liệu | Đơn vị thực thi đang chờ hay chuyển sang việc khác? | Trạng thái tác vụ, mức CPU, dấu vết lịch thực thi |
| 4. Tính tổng | CPU xử lý bao nhiêu, dữ liệu tạm chiếm bộ nhớ thế nào? | Thời gian CPU, bộ nhớ và thời gian tính toán |
| 5. Ghi đầu ra | Bao giờ kết quả được ghi thành công, có cần đồng bộ dữ liệu không? | Dung lượng đầu ra, mã kết quả thao tác, chính sách ghi |
| 6. Kết thúc | Nếu xảy ra lỗi, ai giải phóng tài nguyên hoặc báo trạng thái? | Thông báo, mã thoát nếu có, trạng thái tệp đầu ra |

Một cách hình dung các ranh giới tương tác:

~~~mermaid
sequenceDiagram
    participant U as Người dùng / bộ gọi
    participant A as Chương trình
    participant R as Thư viện / cơ chế runtime
    participant H as Hệ điều hành / môi trường chủ
    participant F as Tệp / thiết bị
    U->>A: Yêu cầu tạo báo cáo
    A->>R: Yêu cầu đọc dữ liệu
    R->>H: Yêu cầu I/O (nếu cần)
    H->>F: Truy cập nguồn dữ liệu
    F-->>H: Dữ liệu hoặc lỗi
    H-->>R: Kết quả thao tác
    R-->>A: Dữ liệu hoặc thông tin thất bại
    A->>A: Tính toán báo cáo
    A->>R: Yêu cầu ghi kết quả
    R-->>A: Thành công hoặc lỗi
    A-->>U: Trạng thái cuối cùng
~~~

**Sơ đồ chỉ minh họa trách nhiệm**, không khẳng định mọi lời gọi I/O đều có đúng các lớp trung gian hoặc luôn diễn ra tuần tự. Trong môi trường không có hệ điều hành thông thường, “môi trường chủ” có thể là một lớp phần mềm hoặc phần cứng khác.

### Phân biệt hai giả thuyết qua số đo

Giả sử chương trình chạy trong 8 giây. Đó chưa phải kết luận về nguyên nhân chậm.

- **Giả thuyết A:** phần lớn thời gian dùng cho tính toán. Dự đoán: thời gian CPU tương đối cao so với thời gian thực, phần tính toán chiếm nhiều thời lượng trong trace.
- **Giả thuyết B:** phần lớn thời gian chờ I/O. Dự đoán: thời gian thực dài nhưng thời gian CPU của công việc liên quan thấp hơn nhiều; dấu vết đọc/ghi hoặc thời gian chờ chiếm tỷ trọng lớn.

Nếu dấu vết không khớp dự đoán, cần xét giả thuyết khác như tranh chấp khóa, giới hạn tài nguyên, tạm dừng do bộ quản lý bộ nhớ, chi phí khởi tạo hoặc mức tải bên ngoài. **Không chẩn đoán chỉ từ một chỉ số.**

## 6. Quy trình học một hiện tượng runtime có thể tái sử dụng

Thay vì học một danh sách API theo ngôn ngữ, hãy lặp lại sáu bước sau với mỗi hiện tượng.

### Bước 1 — Chọn một câu hỏi có thể quan sát

Ví dụ:

- Vì sao chương trình mở lâu hơn sau khi tải thêm dữ liệu?
- Vì sao tăng số tác vụ không làm công việc kết thúc nhanh hơn?
- Vì sao một chương trình vẫn chiếm bộ nhớ sau khi xử lý xong một đợt yêu cầu?
- Vì sao chương trình chạy được ở máy A nhưng không khởi động ở máy B?

Tránh mục tiêu quá mơ hồ như “học tất cả về runtime”. Nêu rõ **hiện tượng**, **điều kiện** và **đầu ra cần giải thích**.

### Bước 2 — Vẽ ranh giới và sự kiện

Liệt kê: ai kích hoạt, tác vụ nào chạy, tài nguyên nào được dùng, có tương tác bên ngoài nào và khi nào kết thúc. Dùng sơ đồ, bảng sự kiện hoặc dòng thời gian; chưa cần viết mã.

### Bước 3 — Đưa ra ít nhất hai dự đoán có thể phân biệt

Ví dụ: chương trình chậm vì CPU hay vì đọc tệp? Với mỗi giả thuyết, xác định chỉ số sẽ thay đổi và chỉ số nào dự kiến không thay đổi đáng kể. Dự đoán rõ ràng giúp tránh giải thích theo kết quả sau khi đo.

### Bước 4 — Tạo thí nghiệm nhỏ, thay đổi từng điều kiện

Giữ đầu vào và môi trường ổn định trong khả năng có thể; đo một đường cơ sở, rồi chỉ thay một yếu tố. Lặp phép đo để phát hiện biến động. Nếu kết quả không ổn định, ghi nhận thay vì bỏ qua các lần đo không thuận ý.

### Bước 5 — Đối chiếu nhiều lớp quan sát

Kết hợp bằng chứng ở mức ứng dụng (log/sự kiện), mức cơ chế hỗ trợ thực thi (trace/profiler nếu có) và mức môi trường chủ (CPU, bộ nhớ, tiến trình, I/O). Mỗi công cụ có phạm vi và sai số riêng; thiếu dữ liệu ở một lớp không tự động xác nhận một giả thuyết ở lớp khác.

### Bước 6 — Giải thích bằng cơ chế rồi thử chuyển nền tảng

Viết lời giải thích theo mẫu:

> Khi [điều kiện], [cơ chế] khiến [trạng thái hoặc lịch thực thi] thay đổi; do đó [hiện tượng]. Bằng chứng là [quan sát]; giới hạn của kết luận là [điều chưa đo hoặc giả định].

Sau đó chọn một nền tảng hay mô hình thực thi khác. Cố gắng trả lời **cùng câu hỏi** bằng khái niệm tương đương, dù tên API, lệnh và công cụ đã thay đổi. Phần giải thích còn đúng sau phép chuyển này là kiến thức runtime có tính khái quát.

## 7. Ba bài thực hành không gắn với ngôn ngữ cụ thể

Các bài dưới đây có thể được thực hiện với một chương trình mẫu, công cụ sẵn có trên máy hoặc một mô phỏng có thể quan sát. Nếu chưa có phần mềm để thực nghiệm, hãy lập dự đoán và bảng sự kiện trước; mục tiêu là **phương pháp tìm hiểu**, không phải cú pháp của công cụ.

### Thực hành A — Phân tách thời gian CPU và thời gian chờ

**Bối cảnh:** So sánh hai công việc có thời gian thực gần bằng nhau: một công việc tính toán trên dữ liệu đã có, một công việc phải chờ dữ liệu từ tệp hoặc mạng.

**Cách làm:**

1. Ghi thời gian bắt đầu/kết thúc và lượng công việc hoàn thành của từng trường hợp.
2. Nếu môi trường cung cấp, ghi thời gian CPU của tiến trình/tác vụ và dấu vết I/O.
3. Nêu giả thuyết về nguyên nhân chênh lệch giữa thời gian CPU và thời gian thực.
4. Kiểm tra lại với đầu vào khác và ghi những gì chưa thể kết luận.

**Kết quả cần nộp:** Bảng so sánh thời gian thực, thời gian CPU, lượng dữ liệu và giải thích về điểm chờ. Không suy luận rằng CPU thấp luôn là lỗi hoặc CPU cao luôn có nghĩa ứng dụng hoạt động hiệu quả.

### Thực hành B — Quan sát vòng đời và trạng thái tài nguyên

**Bối cảnh:** Một chương trình khởi động, tạo bộ đệm xử lý, hoàn tất công việc rồi thoát; một chương trình khác tiếp tục chạy để phục vụ lượt yêu cầu sau.

**Cách làm:**

1. Ghi các mốc khởi động, sẵn sàng, nhận việc, hoàn tất một lượt, dừng.
2. Quan sát bộ nhớ và số tài nguyên mở nếu công cụ hỗ trợ.
3. So sánh điều gì được giải phóng sau một lượt xử lý và điều gì chỉ giải phóng khi kết thúc chương trình.
4. Phân biệt bộ nhớ còn được giữ để tái sử dụng với dữ liệu không còn cần thiết nhưng chưa được thu hồi.

**Kết quả cần nộp:** Sơ đồ vòng đời và ít nhất hai giả thuyết lý giải đồ thị sử dụng bộ nhớ. Việc giải phóng tài nguyên không nhất thiết khiến chỉ số bộ nhớ tiến trình giảm ngay.

### Thực hành C — Đồng thời, song song và giới hạn tài nguyên

**Bối cảnh:** Có 10 công việc độc lập. Mỗi công việc cần một phần tính toán và một phần chờ phản hồi bên ngoài.

**Cách làm:**

1. Dự đoán thời gian khi xử lý lần lượt, khi cho phép một số công việc cùng tiến triển và khi có thêm năng lực xử lý song song.
2. Xác định thành phần dùng chung có thể nghẽn: CPU, băng thông, đĩa, kết nối hoặc khóa.
3. Quan sát thông lượng (công việc hoàn tất/đơn vị thời gian), độ trễ từng công việc và mức sử dụng tài nguyên.
4. Giải thích vì sao tăng mức đồng thời đôi khi không cải thiện thông lượng, thậm chí làm tăng độ trễ.

**Kết quả cần nộp:** Đồ thị hoặc bảng thông lượng/độ trễ theo mức đồng thời, kèm giả thuyết về giới hạn nổi bật nhất. Không mặc định “10 tác vụ” đồng nghĩa “10 luồng” hay “10 lõi CPU”.

### Mẫu nhật ký thí nghiệm

| Trường | Nội dung cần ghi |
|---|---|
| Câu hỏi | Hiện tượng cụ thể cần giải thích |
| Môi trường | Loại hệ điều hành/môi trường chủ nếu có, cấu hình và giới hạn quan trọng |
| Đầu vào | Dung lượng dữ liệu, số lượt, mức đồng thời |
| Giả thuyết | Tối thiểu hai khả năng và dự đoán phân biệt |
| Phương pháp | Công cụ, đơn vị đo, mốc thời gian, số lần lặp |
| Quan sát | Dữ liệu đo và biến động |
| Giải thích | Cơ chế phù hợp nhất với bằng chứng |
| Giới hạn | Các yếu tố chưa kiểm soát hoặc chưa đo |

## 8. Lộ trình học theo câu hỏi, không theo bộ công cụ

Một lộ trình bốn chặng giúp xây kiến thức có hệ thống:

| Chặng | Trọng tâm | Sản phẩm học tập |
|---|---|---|
| **1. Vòng đời** | Khởi động, nạp, khởi tạo, chạy, kết thúc | Sơ đồ vòng đời một công cụ chạy ngắn và một dịch vụ chạy lâu |
| **2. Thực thi và trạng thái** | Tiến trình, luồng, tác vụ, lập lịch, bộ nhớ | Bảng phân biệt đơn vị thực thi và nơi lưu trạng thái |
| **3. Tương tác và lỗi** | I/O, điểm chờ, timeout, quyền, lỗi, hủy, thu dọn | Sơ đồ sự kiện của một yêu cầu thành công và một yêu cầu thất bại |
| **4. Đo lường và chuyển giao** | CPU so với thời gian thực, bộ nhớ, I/O, trace, giới hạn tài nguyên | Một báo cáo thí nghiệm và phép so sánh hai môi trường chạy |

Trong mỗi chặng, nên học theo thứ tự:

**Đặt câu hỏi → vẽ mô hình → dự đoán → quan sát → sửa mô hình → diễn đạt lại không dùng tên API.**

Chỉ tra cứu tài liệu riêng của hệ sinh thái khi cần kiểm chứng cách nền tảng đó hiện thực một khái niệm chung. Chẳng hạn, sau khi hiểu “ai lập lịch tác vụ?”, bạn mới tìm hiểu một công cụ cụ thể thực hiện việc này bằng luồng hệ điều hành, bộ lập lịch nội bộ hay vòng lặp sự kiện.

## 9. Những ngộ nhận thường khiến việc học bị lệch hướng

| Ngộ nhận | Cách nghĩ chính xác hơn |
|---|---|
| “Runtime là tên của một nền tảng hoặc trình thông dịch cụ thể.” | Runtime có thể nói về toàn bộ hoạt động lúc chạy, cơ chế hỗ trợ hoặc môi trường thực thi; phải xác định nghĩa theo ngữ cảnh. |
| “Một lệnh trong mã nguồn tương ứng đúng một thao tác máy.” | Quá trình biên dịch, tối ưu, gọi thư viện, thực thi và tương tác môi trường có thể tạo ra nhiều bước khác nhau. |
| “Mọi chương trình có heap, stack, GC và event loop giống nhau.” | Cơ chế và cách bố trí tùy mô hình phần mềm, môi trường và triển khai. |
| “Bất đồng bộ nghĩa là chạy trên luồng khác.” | Bất đồng bộ mô tả cách nhận kết quả theo thời gian; việc sử dụng luồng khác là một khả năng triển khai. |
| “Có nhiều công việc cùng lúc nghĩa là CPU xử lý chúng song song.” | Đồng thời và song song là hai tính chất khác nhau. |
| “Chương trình chạy lâu nghĩa là CPU chậm.” | Thời gian thực còn gồm chờ I/O, tranh chấp, khởi tạo và các độ trễ khác. |
| “Bộ nhớ tiến trình không giảm sau một thao tác nghĩa là rò rỉ.” | Bộ nhớ có thể được giữ trong bộ đệm hoặc bộ cấp phát; cần quan sát vòng đời và xu hướng qua nhiều lượt. |
| “Chạy được trên máy này thì cùng tạo phẩm sẽ chạy ở mọi nơi.” | Kiến trúc, quyền, hệ điều hành, thư viện, cấu hình và tài nguyên là những điều kiện thực thi quan trọng. |

## 10. Tự kiểm tra mức hiểu

Thử trả lời **mà không viện dẫn tên một ngôn ngữ, framework hay thư viện cụ thể**:

1. Một chương trình mất 12 giây để hoàn thành nhưng thời gian CPU đo được chỉ khoảng 1 giây. Bạn cần thêm dữ liệu gì trước khi kết luận nguyên nhân?
2. Hai tác vụ cùng truy cập một vùng trạng thái dùng chung. Những vấn đề nào có thể phát sinh, kể cả khi mỗi tác vụ đều chạy đúng khi kiểm tra riêng lẻ?
3. Một ứng dụng xử lý xong yêu cầu nhưng bộ nhớ hiện diện không giảm. Hãy nêu ít nhất ba lời giải thích có thể có và cách phân biệt chúng.
4. Một chương trình hoạt động bình thường ở máy phát triển nhưng không khởi động ở môi trường triển khai. Bạn sẽ kiểm tra những ranh giới nào, theo thứ tự nào?
5. Khi một thao tác mạng bị timeout, việc hủy tác vụ gọi có chắc chắn hủy mọi công việc phía xa không? Vì sao cần xem xét ranh giới hệ thống?
6. Hãy vẽ vòng đời của một chương trình chạy một lần và một dịch vụ xử lý nhiều yêu cầu. Điểm chung và khác nhau quan trọng nhất là gì?

**Gợi ý đánh giá:** Một câu trả lời tốt phải nêu được **cơ chế khả dĩ, bằng chứng cần quan sát và giới hạn kết luận**. Ví dụ, với câu 1, chênh lệch giữa thời gian thực và CPU gợi ý có thời gian không dùng CPU, nhưng vẫn cần log, trace I/O, lịch thực thi, dấu vết tranh chấp và phương pháp đo để phân biệt nguyên nhân.

## 11. Bộ câu hỏi mang theo khi gặp một runtime mới

Trước khi đọc cú pháp hoặc tài liệu công cụ của nền tảng, hãy tự hỏi:

1. **Ai khởi chạy và lưu giữ ngữ cảnh thực thi?**
2. **Mã được nạp, chuẩn bị và bắt đầu chạy như thế nào?**
3. **Đơn vị thực thi là gì, ai lập lịch và khi nào xảy ra chờ?**
4. **Trạng thái và tài nguyên sống ở đâu, ai sở hữu và thu hồi?**
5. **Chương trình tương tác với hệ điều hành, thiết bị và hệ thống ngoài qua ranh giới nào?**
6. **Lỗi được phát hiện, truyền, xử lý và báo cáo như thế nào?**
7. **Có thể đo điều gì để xác nhận hoặc bác bỏ mô hình giải thích?**

Nếu trả lời được bảy câu này bằng một sơ đồ và một vài quan sát có thể kiểm chứng, bạn đã có **nền tảng tư duy về runtime của phần mềm**. Kiến thức về một ngôn ngữ hay hệ sinh thái cụ thể sau đó trở thành ví dụ triển khai cho các khái niệm đã hiểu, thay vì là giới hạn của hiểu biết.
