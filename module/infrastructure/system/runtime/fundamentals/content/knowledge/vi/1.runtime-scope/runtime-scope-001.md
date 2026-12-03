# Runtime là gì và những thành phần tham gia khi chương trình đang chạy

Một chương trình có thể tồn tại dưới dạng mã nguồn, tệp thực thi, mã trung gian hoặc một tập tài nguyên đã được đóng gói. Nhưng các tệp đó tự chúng chưa phải là một chương trình **đang hoạt động**. Khi chương trình được khởi chạy, hệ thống phải đưa mã và dữ liệu vào môi trường có thể thực thi, cấp tài nguyên, điều phối các công việc, xử lý đầu vào/đầu ra và thu hồi tài nguyên khi kết thúc. Toàn bộ bối cảnh này giúp chúng ta hiểu **runtime**.

Bài học xem xét runtime của **chương trình và phần mềm nói chung**, không lấy runtime của một ngôn ngữ lập trình cụ thể làm định nghĩa. Vì vậy, một số thành phần dưới đây là thiết yếu đối với một kiểu môi trường nhưng có thể không tồn tại trong kiểu môi trường khác.

## 1. Runtime có nghĩa là gì?

Trong kỹ thuật phần mềm, từ *runtime* thường xuất hiện theo hai nghĩa liên quan nhưng cần phân biệt:

1. **Run time (thời gian chạy)**: giai đoạn chương trình thực sự được thực thi. Một thao tác hoặc lỗi xảy ra *at runtime* nghĩa là nó xảy ra khi chương trình đang chạy, khác với lúc viết mã, biên dịch, liên kết hoặc đóng gói.
2. **Runtime / runtime system (hệ thống hỗ trợ chạy)**: tập cơ chế, thư viện, dịch vụ hoặc phần mềm làm cho mã của chương trình có thể thực thi và hoạt động. Tùy mô hình, nó có thể gồm mã khởi tạo chương trình, bộ thông dịch, máy ảo ngôn ngữ, bộ quản lý bộ nhớ, bộ lập lịch tác vụ, cơ chế xử lý lỗi hoặc các thư viện hỗ trợ khác.

Khái niệm rộng hơn là **runtime environment (môi trường thực thi)**: toàn bộ điều kiện và thành phần mà chương trình dựa vào trong lúc chạy, chẳng hạn hệ điều hành hoặc hệ thống nhúng, phần cứng, bộ nhớ, thư viện, cấu hình, quyền truy cập, tài nguyên bên ngoài và runtime system nếu có.

Ba khái niệm có quan hệ nhưng không đồng nhất:

| Thuật ngữ | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| **Run time** | *Khi nào* hoạt động diễn ra? | Chương trình đọc một tệp khi đang chạy. |
| **Runtime system** | *Những cơ chế phần mềm nào* hỗ trợ mã thực thi? | Mã khởi tạo, thư viện hỗ trợ, bộ thông dịch, bộ thu gom rác nếu được sử dụng. |
| **Runtime environment** | *Chương trình chạy trong điều kiện nào?* | CPU, RAM, hệ điều hành, tiến trình, thư viện, biến môi trường, quyền và mạng. |

Không có một bộ thành phần runtime cố định cho mọi phần mềm. Một tệp thực thi native có thể chạy trực tiếp thành chỉ thị máy trên CPU; một chương trình dạng bytecode cần máy ảo hoặc môi trường chủ; một firmware có thể hoạt động mà không có hệ điều hành đa dụng.

## 2. Từ chương trình trên đĩa đến chương trình đang chạy

Hãy hình dung một công cụ nhận tên tệp dữ liệu, đếm số dòng và in kết quả. Trước khi khởi chạy, ta có mã hoặc tệp chương trình. Sau khi khởi chạy, phải có nơi lưu trạng thái, luồng thực hiện lệnh và cách giao tiếp với tệp cùng thiết bị đầu ra.

\`\`\`mermaid
flowchart TD
    A["Mã nguồn / mã trung gian / tệp thực thi"] --> B["Cơ chế khởi chạy thích hợp"]
    B --> C["Nạp mã, thiết lập trạng thái và tài nguyên"]
    C --> D["Bắt đầu thực thi"]
    D --> E{"Còn việc phải làm?"}
    E -- "Có" --> F["Tính toán, cập nhật dữ liệu, thực hiện I/O"]
    F --> E
    E -- "Không / dừng" --> G["Hoàn tất hoặc xử lý lỗi, giải phóng tài nguyên"]
\`\`\`

Đây là **vòng đời khái quát**, không phải quy trình bắt buộc giống hệt trên mọi hệ thống. Ví dụ, chương trình được tải bằng hệ điều hành khác với một mô-đun được chạy bên trong trình duyệt hoặc firmware khởi động trực tiếp trên vi điều khiển.

Ở một hệ điều hành đa dụng, quá trình khởi chạy thường diễn ra theo những bước sau:

1. **Nhận yêu cầu chạy:** người dùng, một dịch vụ hoặc chương trình khác yêu cầu khởi chạy tệp thực thi, bộ thông dịch hay môi trường chủ.
2. **Thiết lập ngữ cảnh thực thi:** hệ điều hành hoặc môi trường chủ tạo tiến trình, tác vụ hay ngữ cảnh tương ứng; gán thông tin bảo vệ, tham số, cấu hình và tài nguyên ban đầu.
3. **Nạp mã và dữ liệu:** bộ nạp (*loader*) ánh xạ hoặc đưa các phần cần thiết vào bộ nhớ, xác định điểm bắt đầu. Các thư viện dùng chung có thể được nạp và liên kết tại lúc chạy nếu mô hình sử dụng chúng.
4. **Khởi tạo phần hỗ trợ:** mã khởi động, runtime system hoặc môi trường chủ chuẩn bị cấu trúc dữ liệu, thư viện, bộ quản lý bộ nhớ, luồng và các thành phần cần thiết.
5. **Thực thi công việc:** CPU thực hiện chỉ thị máy; các lớp thông dịch hoặc máy ảo, nếu có, điều khiển cách mã chương trình được diễn giải hoặc chuyển thành chỉ thị máy. Chương trình truy cập dữ liệu, gọi thư viện và yêu cầu I/O.
6. **Kết thúc hoặc bị dừng:** chương trình trả kết quả, kết thúc bình thường hoặc bị ngắt do lỗi/sự kiện bên ngoài; các tài nguyên được đóng hoặc thu hồi theo cơ chế của môi trường.

Một số bước có thể được thực hiện sớm hơn, trễ hơn hoặc gộp lại. Chẳng hạn thư viện có thể được liên kết tĩnh từ lúc xây dựng chương trình; một hệ thống dùng bộ thông dịch có thể đọc mã nguồn dần trong lúc chạy.

## 3. Các thành phần tham gia khi chương trình hoạt động

Để tránh nhầm lẫn, cần tách **thành phần thực hiện tính toán**, **cơ chế cung cấp môi trường** và **dịch vụ hỗ trợ chương trình**. Chúng phối hợp nhưng không nhất thiết đều được gọi là một phần của *runtime system*.

| Thành phần | Vai trò khi chương trình chạy | Có bắt buộc trong mọi môi trường? |
| --- | --- | --- |
| **Mã chương trình và dữ liệu** | Định nghĩa công việc, các giá trị và trạng thái đang được xử lý. | Có, theo hình thức phù hợp với mô hình chạy. |
| **CPU / bộ xử lý** | Thực thi chỉ thị máy, thực hiện phép toán, rẽ nhánh và truy cập bộ nhớ. | Cần tài nguyên tính toán; có thể là CPU vật lý hoặc bộ xử lý được mô phỏng. |
| **Bộ nhớ** | Chứa mã và trạng thái cần truy cập khi thực thi. | Có dưới một hình thức nào đó. |
| **Bộ nạp và cơ chế khởi chạy** | Đưa chương trình vào trạng thái có thể chạy, xác định điểm bắt đầu. | Cơ chế luôn cần, nhưng không nhất thiết là một loader riêng. |
| **Hệ điều hành / kernel** | Cung cấp cách ly, lập lịch luồng, quản lý tài nguyên, tệp, mạng và thiết bị. | Không: hệ thống bare-metal có thể không dùng hệ điều hành đa dụng. |
| **Tiến trình, luồng hoặc tác vụ** | Đại diện cho ngữ cảnh thực thi và các dòng công việc. | Phụ thuộc mô hình: không phải mọi chương trình đều có tiến trình OS riêng. |
| **Thư viện** | Cung cấp chức năng dùng lại như xử lý chuỗi, tệp, mạng và tính toán. | Loại và cách liên kết thay đổi theo chương trình. |
| **Runtime system / môi trường chủ** | Khởi tạo và hỗ trợ mã chạy; có thể thông dịch mã, quản lý bộ nhớ hay điều phối tác vụ. | Có thể rất mỏng, rất lớn hoặc được tích hợp vào chương trình. |
| **Thiết bị và tài nguyên bên ngoài** | Cung cấp đầu vào/đầu ra: ổ lưu trữ, màn hình, cổng mạng, dịch vụ khác. | Chỉ cần những thứ chương trình thực sự sử dụng. |
| **Cấu hình, quyền, biến môi trường** | Ảnh hưởng hành vi, đường dẫn, kết nối và những thao tác được phép. | Cơ chế khác nhau giữa các môi trường. |

### 3.1. CPU thực hiện lệnh; runtime giúp tổ chức quá trình đó

CPU cuối cùng thực hiện các chỉ thị của kiến trúc máy, không trực tiếp “hiểu” mọi ngôn ngữ lập trình. Với chương trình native, chỉ thị máy của chương trình chạy trên CPU. Với chương trình được thông dịch, CPU thực thi mã của **bộ thông dịch**, còn bộ thông dịch xử lý lệnh của chương trình. Với hệ thống JIT (*just-in-time compilation*), một phần mã có thể được biên dịch thành chỉ thị máy trong lúc chạy.

Điểm quan trọng: **runtime không phải một bộ xử lý thay thế CPU**. Nó là tên gọi các cơ chế hỗ trợ thực thi; mức độ tham gia khác nhau giữa các kiểu chương trình.

### 3.2. Bộ nhớ lưu mã và trạng thái

Khi một chương trình chạy, nó cần nơi lưu chỉ thị, giá trị đầu vào, kết quả trung gian và trạng thái. Trong một tiến trình có không gian địa chỉ truyền thống, thường gặp các vùng khái niệm sau:

| Vùng hoặc loại bộ nhớ | Công dụng điển hình |
| --- | --- |
| **Code / text** | Chứa chỉ thị máy được nạp hoặc ánh xạ để thực thi. |
| **Dữ liệu tĩnh / toàn cục** | Chứa các giá trị có vòng đời gắn với chương trình hoặc mô-đun. |
| **Stack (ngăn xếp)** | Thường lưu ngữ cảnh lời gọi hàm, biến cục bộ và địa chỉ quay lại; có thể có nhiều stack theo luồng. |
| **Heap (vùng cấp phát động)** | Thường chứa dữ liệu được cấp phát với vòng đời linh hoạt. |
| **Buffer và vùng ánh xạ khác** | Chứa bộ đệm I/O, thư viện, dữ liệu ánh xạ từ tệp hoặc vùng do runtime quản lý. |

Đây là mô hình giải thích phổ biến, **không phải sơ đồ bộ nhớ áp dụng nguyên xi cho mọi nền tảng**. Cách tổ chức stack, heap, vùng nhớ và quyền truy cập phụ thuộc vào kiến trúc, hệ điều hành, bộ biên dịch và runtime system. Trong hệ điều hành có bộ nhớ ảo, địa chỉ mà chương trình nhìn thấy thường là địa chỉ ảo được hệ thống ánh xạ tới bộ nhớ vật lý hoặc tài nguyên tương ứng.

Việc thu hồi dữ liệu cấp phát cũng khác nhau: có chương trình giải phóng tường minh; có runtime dùng bộ thu gom rác (*garbage collector*); có hệ thống dùng đếm tham chiếu, quản lý theo vùng hoặc cơ chế khác. **Garbage collector không phải thành phần bắt buộc của runtime**.

### 3.3. Hệ điều hành cung cấp dịch vụ và ranh giới bảo vệ

Trong hệ điều hành đa dụng, chương trình thường chạy với quyền hạn giới hạn trong không gian người dùng (*user space*). Khi cần mở tệp, nhận dữ liệu mạng hay tạo luồng, nó sử dụng API/thư viện, cuối cùng có thể dẫn đến một yêu cầu với kernel qua **system call** hoặc cơ chế tương đương.

Kernel quyết định thao tác nào hợp lệ, quản lý các tài nguyên chung và phối hợp với trình điều khiển thiết bị. Vì thế, một hàm đọc tệp trông rất đơn giản trong mã chương trình có thể cần nhiều thành phần phối hợp:

\`\`\`mermaid
sequenceDiagram
    participant P as Chương trình
    participant L as Thư viện / runtime
    participant K as Kernel
    participant S as Hệ thống lưu trữ
    P->>L: Yêu cầu đọc tệp
    L->>K: Gọi dịch vụ I/O thích hợp
    K->>S: Đọc dữ liệu khi cần
    S-->>K: Dữ liệu / trạng thái
    K-->>L: Kết quả hoặc lỗi
    L-->>P: Dữ liệu hoặc thông báo lỗi
\`\`\`

Sơ đồ minh họa **đường đi logic**. Hệ điều hành có thể trả dữ liệu từ bộ đệm mà không đọc thiết bị ở mỗi lần gọi; API có thể được gọi trực tiếp, không nhất thiết qua một thư viện runtime riêng. Trong môi trường không có kernel, chương trình có thể làm việc với phần cứng qua cơ chế khác.

### 3.4. Thư viện và dịch vụ runtime hỗ trợ các công việc phổ biến

Ứng dụng hiếm khi tự viết lại mọi cơ chế. Nó có thể dựa vào thư viện để xử lý văn bản, chuyển đổi dữ liệu, cấp phát bộ nhớ, ghi log, mã hóa, giao tiếp mạng hoặc quản lý tài nguyên. Thư viện có thể được **liên kết tĩnh** vào mã chạy, **nạp động** hoặc có sẵn trong môi trường chủ.

Tùy công nghệ, một runtime system còn có thể cung cấp:

- **Bộ thông dịch hoặc máy ảo ngôn ngữ:** thực hiện mã nguồn hay mã trung gian.
- **JIT:** biên dịch một phần mã khi đang chạy để tạo chỉ thị máy.
- **Bộ quản lý bộ nhớ:** cấp phát, kiểm tra hoặc tự thu hồi đối tượng.
- **Bộ lập lịch tác vụ và event loop:** phân phối công việc của ứng dụng và xử lý sự kiện I/O.
- **Cơ chế lỗi/ngoại lệ:** chuyển lỗi đến nơi xử lý theo quy ước của môi trường.
- **Quản lý mô-đun và khởi tạo:** nạp thành phần, giải quyết phụ thuộc và chuẩn bị trạng thái.

Đây là **các khả năng có thể có**, không phải danh sách yêu cầu mà một runtime phải đáp ứng đủ. Cũng cần phân biệt bộ lập lịch tác vụ của ứng dụng/runtime với bộ lập lịch luồng của hệ điều hành.

## 4. Tiến trình, luồng và tác vụ: ai thực sự đang chạy?

Trong một hệ điều hành thông dụng, ba khái niệm sau thường đi cùng nhau nhưng giải quyết các vấn đề khác nhau:

- **Process (tiến trình):** ngữ cảnh tài nguyên và cách ly của một chương trình đang hoạt động, thường gồm không gian địa chỉ, quyền truy cập, các tài nguyên mở và ít nhất một luồng thực thi.
- **Thread (luồng):** một dòng thực thi có ngữ cảnh riêng như bộ đếm lệnh và stack, có thể chia sẻ không gian địa chỉ với luồng khác cùng tiến trình. Kernel thường lập lịch các luồng của hệ điều hành trên CPU.
- **Task / coroutine / công việc bất đồng bộ:** đơn vị công việc do ứng dụng hoặc runtime tổ chức. Một task có thể tạm dừng để đợi I/O rồi tiếp tục; nó không nhất thiết tương ứng với một luồng hệ điều hành riêng.

Ví dụ một máy chủ phục vụ nhiều kết nối có thể dùng nhiều luồng, nhiều tiến trình, một event loop với tác vụ bất đồng bộ hoặc phối hợp nhiều cách. Có **nhiều việc đồng thời cần theo dõi** (*concurrency*) không đồng nghĩa chúng **thực sự chạy song song cùng một thời điểm** (*parallelism*). Khả năng chạy song song phụ thuộc tài nguyên xử lý và cách lập lịch.

Khi luồng đợi I/O, kernel hoặc runtime có thể cho công việc khác tiến lên. Khi tác vụ đang tính toán nặng, CPU vẫn phải thực hiện các chỉ thị tương ứng. Nhận diện ai lập lịch cái gì giúp giải thích vì sao chương trình có thể chậm dù CPU chưa bận hết, hoặc vì sao thêm task không tự động tăng số lõi CPU.

## 5. Các mô hình thực thi thường gặp

Không phải mọi chương trình đi qua cùng một bộ runtime. So sánh các mô hình giúp thấy đâu là bản chất chung và đâu chỉ là chi tiết triển khai.

| Mô hình | Cách công việc được thực thi | Điều cần ghi nhớ |
| --- | --- | --- |
| **Native executable** | Mã đã được chuyển thành chỉ thị máy cho nền tảng đích; CPU thực hiện trực tiếp. | Vẫn cần môi trường chạy và có thể cần thư viện/mã khởi tạo runtime. |
| **Interpreted execution** | Một chương trình khác đọc và thực hiện các lệnh của mã nguồn hoặc dạng trung gian. | CPU thực thi bộ thông dịch và các mã máy liên quan. |
| **Virtual machine / bytecode** | Máy ảo hoặc môi trường chủ thực thi mã trung gian, có thể diễn giải hoặc JIT. | Bộ máy ảo có thể cung cấp bộ nhớ, lập lịch, kiểm tra và dịch vụ hỗ trợ. |
| **Hosted/sandboxed module** | Mô-đun chạy trong tiến trình chủ như trình duyệt hay một host khác. | Mô-đun không nhất thiết có tiến trình OS riêng; API và quyền do host giới hạn. |
| **Bare-metal / firmware** | Mã chạy trực tiếp trên phần cứng hoặc trên runtime rất nhỏ. | Không cần mặc định có process, hệ thống tệp, bộ nhớ ảo hay kernel đa dụng. |

Ví dụ, cụm từ “máy ảo” đôi khi chỉ **máy ảo của ngôn ngữ** thực thi mã trung gian, đôi khi chỉ **máy ảo hệ thống** chạy cả hệ điều hành khách. Đây là hai lớp trừu tượng khác nhau. Tương tự, *container runtime* thường chỉ phần mềm quản lý vòng đời container; nó không đồng nghĩa với runtime system của mã bên trong container.

Sự khác nhau về mô hình không làm thay đổi ý chính: chương trình cần cơ chế khởi chạy, tài nguyên lưu trạng thái, năng lực tính toán và phương thức tương tác với thế giới bên ngoài tùy nhu cầu.

## 6. Ví dụ xuyên suốt: công cụ đếm dòng từ một tệp

Xét thuật toán giả trung lập với ngôn ngữ:

\`\`\`text
function main(arguments):
    file_path = first_argument_or_default(arguments, "data.txt")
    content = read_text_file(file_path)
    number_of_lines = count_lines(content)
    print("Số dòng:", number_of_lines)
    return success
\`\`\`

Đây chỉ là **pseudocode** để mô tả hành vi; hàm và cú pháp không thuộc một ngôn ngữ cụ thể. Hãy nối từng hành động với các thành phần runtime:

| Thời điểm | Điều diễn ra | Những thành phần có thể tham gia |
| --- | --- | --- |
| Khởi chạy công cụ | Hệ thống xác định chương trình và chuẩn bị ngữ cảnh thực thi. | Shell/trình gọi, loader, hệ điều hành hoặc môi trường chủ. |
| Bắt đầu \`main\` | Chương trình có tham số, trạng thái ban đầu và nơi thực hiện lệnh. | Mã khởi tạo, runtime hỗ trợ, bộ nhớ, CPU. |
| Gọi \`read_text_file\` | Chương trình đề nghị lấy dữ liệu từ đường dẫn đã chọn. | Thư viện I/O, kernel, cache, hệ thống tệp, thiết bị lưu trữ nếu cần. |
| Đếm dòng | Các ký tự được xử lý trong bộ nhớ theo thuật toán. | CPU, bộ nhớ, mã chương trình; có thể có thư viện xử lý chuỗi. |
| In kết quả | Dữ liệu được gửi tới đầu ra chuẩn hoặc nơi nhận tương ứng. | Thư viện I/O, hệ điều hành, terminal hoặc chương trình nhận dữ liệu. |
| Kết thúc | Báo trạng thái, đóng hoặc thu hồi tài nguyên. | Mã dọn dẹp, runtime nếu có, hệ điều hành/môi trường chủ. |

Nếu tệp không tồn tại, chương trình có thể nhận lỗi từ thao tác I/O. Đây là **lỗi lúc chạy** vì đường dẫn và trạng thái hệ thống thực tế chỉ được kiểm tra khi thao tác diễn ra. Cách chương trình phản ứng — báo lỗi, thử lại hoặc dừng — thuộc về logic ứng dụng và cơ chế xử lý lỗi mà nó đang sử dụng.

Nếu tệp quá lớn, việc đọc toàn bộ nội dung vào bộ nhớ có thể tạo áp lực bộ nhớ. Sử dụng cách đọc từng phần có thể giảm mức tiêu thụ, nhưng hành vi thực tế vẫn phụ thuộc bộ đệm, thư viện và môi trường. Cùng một thuật toán, khác môi trường runtime có thể cho đặc điểm hiệu năng hoặc lỗi khác nhau.

## 7. Ví dụ khác: một dịch vụ hoạt động lâu dài

Khác công cụ đếm dòng kết thúc sau một công việc, máy chủ thường:

1. Khởi tạo cấu hình, bộ nhớ và các tài nguyên cần dùng.
2. Mở cổng hoặc tài nguyên nhận yêu cầu thông qua API được cấp quyền.
3. Chờ kết nối/sự kiện; khi có yêu cầu, xử lý và gửi phản hồi.
4. Tiếp tục phục vụ cho đến khi nhận yêu cầu dừng hoặc gặp sự cố.
5. Đóng tài nguyên, hoàn thành các thao tác đang xử lý nếu thiết kế cho phép.

Điểm đáng chú ý là phần lớn thời gian một dịch vụ có thể **đang sống nhưng đang đợi**: tiến trình tồn tại, socket được mở, nhưng CPU không nhất thiết bận tính toán liên tục. Hệ điều hành hoặc runtime có thể đánh thức công việc khi I/O sẵn sàng. Một dịch vụ chạy liên tục cũng cần theo dõi tài nguyên tích lũy, chẳng hạn kết nối không đóng, bộ nhớ giữ lại hoặc hàng đợi yêu cầu tăng.

## 8. Runtime ảnh hưởng đến tính đúng đắn, hiệu năng và an toàn như thế nào?

Runtime environment quyết định nhiều điều mà chỉ nhìn mã nguồn chưa thấy hết:

| Hiện tượng quan sát được | Thành phần cần xem xét | Câu hỏi chẩn đoán |
| --- | --- | --- |
| Chương trình không khởi động | Loader, định dạng tệp, kiến trúc CPU, thư viện/môi trường chủ | Tệp có phù hợp nền tảng và có đủ phụ thuộc lúc chạy không? |
| Không đọc được tệp hoặc gọi mạng | Quyền, đường dẫn, cấu hình, hệ điều hành, dịch vụ ngoài | Tài nguyên có tồn tại, có truy cập được và chương trình có quyền không? |
| CPU sử dụng cao | Thuật toán, luồng, bộ lập lịch, bộ thông dịch/JIT nếu có | Chương trình đang tính toán việc gì; có vòng lặp hoặc công việc lặp lại bất thường không? |
| Chạy chậm nhưng CPU thấp | I/O, khóa, hàng đợi, đồng bộ, phụ thuộc mạng | Công việc đang đợi dữ liệu hoặc đợi thành phần nào? |
| Bộ nhớ tăng liên tục | Cấu trúc dữ liệu, bộ cấp phát, cache, bộ thu hồi bộ nhớ nếu có | Dữ liệu nào vẫn được giữ tham chiếu hoặc chưa được giải phóng? |
| Hành vi khác giữa hai máy | Phiên bản thư viện/runtime, hệ điều hành, kiến trúc, cấu hình | Hai môi trường thực thi khác nhau ở điểm nào? |

Ở môi trường có cách ly, quyền truy cập và giới hạn tài nguyên là một phần của bối cảnh thực thi. Chương trình không mặc nhiên được mở mọi tệp, sử dụng mọi cổng mạng hoặc chiếm toàn bộ bộ nhớ của máy. Việc chạy trong container, sandbox hay máy ảo hệ thống có thể thêm những giới hạn và lớp quản lý riêng.

## 9. Những nhầm lẫn thường gặp

**“Runtime chỉ là lúc chương trình chạy.”** Cách hiểu này đúng khi nói về *run time* như một giai đoạn, nhưng chưa đủ khi tài liệu nói tới *runtime system*, thư viện runtime hay *runtime environment*.

**“Mọi chương trình đều cần một máy ảo hoặc bộ thông dịch.”** Không đúng. Chương trình native có thể chạy dưới dạng mã máy. Ngược lại, chạy trực tiếp mã máy không có nghĩa chương trình hoạt động độc lập với mọi thư viện, hệ điều hành và tài nguyên.

**“Runtime là hệ điều hành.”** Hệ điều hành có thể là thành phần quan trọng của môi trường thực thi, nhưng runtime system của ứng dụng là một khái niệm khác. Một chương trình có thể có runtime riêng trên hệ điều hành; một firmware có thể chạy mà không có hệ điều hành đa dụng.

**“Mỗi chương trình đều có một process.”** Khái niệm process phù hợp với hệ điều hành có tiến trình; mô-đun chạy trong trình duyệt hoặc tác vụ nằm trong tiến trình chủ có thể không có process riêng. Môi trường bare-metal lại có mô hình khác.

**“Runtime luôn gồm garbage collector, JIT hoặc event loop.”** Đây là những khả năng tùy chọn, phụ thuộc kiến trúc runtime và nhu cầu chương trình.

**“Biên dịch thành công nghĩa là chương trình chạy đúng.”** Biên dịch và kiểm tra tĩnh chỉ xử lý những điều có thể xác định ở giai đoạn đó. Dữ liệu đầu vào, tài nguyên thiếu, quyền không đủ, tranh chấp và lỗi logic có thể chỉ bộc lộ khi chương trình thực thi.

## 10. Cách tư duy khi phân tích một runtime bất kỳ

Khi gặp một công nghệ mới, thay vì hỏi ngay “runtime này dùng ngôn ngữ gì?”, hãy lần lượt xác định:

1. **Thứ gì được chạy?** Mã máy, mã nguồn, bytecode, mô-đun hay một tác vụ nằm trong host?
2. **Ai khởi chạy và nạp nó?** Hệ điều hành, bootloader, bộ thông dịch, máy ảo hay môi trường chủ?
3. **Chỉ thị cuối cùng được thực thi ở đâu?** CPU nào, hoặc lớp mô phỏng nào thực hiện tính toán?
4. **Trạng thái được giữ ở đâu?** Bộ nhớ, bộ đệm, stack, heap, vùng quản lý riêng hoặc tài nguyên ngoài?
5. **Ai lập lịch công việc?** Kernel, runtime, event loop, phần cứng hay sự phối hợp của nhiều lớp?
6. **Đầu vào/đầu ra đi qua đâu?** Thư viện, system call, host API, driver hoặc truy cập phần cứng trực tiếp?
7. **Ai kiểm soát lỗi, quyền và vòng đời tài nguyên?** Ứng dụng, runtime system, host, hệ điều hành hoặc nhiều bên cùng chịu trách nhiệm?

Trả lời được bảy câu hỏi này là có thể phác họa môi trường thực thi của phần lớn chương trình, bất kể chúng được viết bằng ngôn ngữ nào.

## Tổng kết

**Runtime** có thể chỉ **giai đoạn chương trình đang thực thi**, hoặc **các cơ chế phần mềm hỗ trợ quá trình thực thi**. Khi nói về **runtime environment**, ta xét thêm toàn bộ các điều kiện cần để chương trình hoạt động: tài nguyên tính toán, bộ nhớ, nền tảng thực thi, thư viện, cấu hình, quyền và phương thức I/O.

Điểm chung xuyên suốt các mô hình là: **mã phải có cách được khởi chạy, trạng thái phải có nơi lưu, công việc phải được thực thi và tài nguyên phải được quản lý**. Những bộ phận cụ thể đảm nhận các trách nhiệm này thay đổi giữa chương trình native, thông dịch, máy ảo, môi trường chủ và phần mềm bare-metal. Nhìn runtime theo **trách nhiệm và sự phối hợp giữa các lớp** giúp hiểu chương trình chạy ra sao, vì sao lỗi xuất hiện lúc chạy và phải tìm nguyên nhân tại đâu.
