# Hệ thống máy tính là gì: phần cứng, phần mềm và môi trường thực thi

Một máy tính không chỉ là CPU hay một chiếc laptop. Khi một chương trình mở tệp, hiển thị hình ảnh hoặc gửi yêu cầu qua Internet, nhiều thành phần phải phối hợp: mạch điện xử lý các bit, bộ nhớ giữ dữ liệu đang dùng, hệ điều hành phân phối tài nguyên, và các thư viện cung cấp chức năng cho ứng dụng. Hiểu sự phối hợp này là bước đầu để giải thích vì sao chương trình chạy được, chạy chậm, gặp lỗi hoặc cho kết quả khác nhau ở hai môi trường.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả hệ thống máy tính như một tập hợp thành phần xử lý, lưu trữ và trao đổi thông tin, thay vì đồng nhất nó với một thiết bị cụ thể.
2. Phân biệt vai trò của CPU, RAM, bộ nhớ đệm, thiết bị lưu trữ và thiết bị vào/ra.
3. Giải thích các lớp phần mềm: firmware, hệ điều hành, trình điều khiển, thư viện, runtime và ứng dụng.
4. Lần theo các bước cơ bản từ mã nguồn đến một tiến trình đang chạy và đến thao tác đọc tệp.
5. Nhận diện các yếu tố của môi trường thực thi, cũng như sự khác nhau giữa chạy trực tiếp, máy ảo và container.
6. Dùng mô hình phân lớp để đặt giả thuyết ban đầu cho một vấn đề hiệu năng hoặc lỗi hệ thống.

## 1. Một hệ thống máy tính thực sự gồm những gì?

**Hệ thống máy tính** là tập hợp phần cứng, phần mềm, dữ liệu và các điều kiện vận hành phối hợp để **nhận đầu vào, xử lý, lưu trữ và trao đổi thông tin** theo một mục đích nhất định.

Ví dụ, khi bạn gõ một chữ vào trình soạn thảo:

1. Bàn phím hoặc màn hình cảm ứng phát sinh tín hiệu đầu vào.
2. Phần cứng và phần mềm điều khiển thiết bị chuyển tín hiệu thành một sự kiện mà chương trình có thể xử lý.
3. CPU thực hiện các lệnh của trình soạn thảo; RAM lưu trạng thái tài liệu đang mở.
4. Hệ thống đồ họa đưa hình ảnh chữ lên màn hình.
5. Khi bạn chọn **Lưu**, ứng dụng yêu cầu hệ điều hành ghi dữ liệu vào một hệ thống tệp; thiết bị lưu trữ giữ dữ liệu sau khi ứng dụng đóng.

Một chiếc điện thoại, máy chủ, máy tính nhúng trong ô tô hay cụm máy chủ phục vụ một trang web đều là những ví dụ về hệ thống máy tính. Chúng có quy mô và thiết bị khác nhau nhưng vẫn phải giải quyết các vấn đề tương tự: biểu diễn dữ liệu, tính toán, quản lý tài nguyên và giao tiếp.

Có thể nhìn hệ thống qua ba câu hỏi:

| Câu hỏi | Thành phần liên quan | Ví dụ |
| --- | --- | --- |
| **Cái gì thực hiện tính toán?** | CPU, GPU, mạch số, bộ nhớ | CPU thực hiện lệnh cộng hai số |
| **Cái gì quy định việc cần làm?** | Ứng dụng, thư viện, hệ điều hành, firmware | Ứng dụng yêu cầu đọc một tệp |
| **Chương trình chạy trong điều kiện nào?** | Kiến trúc CPU, hệ điều hành, runtime, cấu hình, tài nguyên, quyền truy cập | Chương trình có thư viện cần thiết và quyền đọc tệp |

Ba góc nhìn này gắn với nhau. Cùng một tệp chương trình có thể không chạy trên máy khác nếu khác kiến trúc CPU, thiếu runtime, sai cấu hình hoặc không đủ quyền truy cập.

## 2. Phần cứng: nơi dữ liệu trở thành hoạt động vật lý

Ở mức thấp, máy tính dùng các mạch điện để biểu diễn và biến đổi thông tin. Một **bit** có hai giá trị logic, \`0\` hoặc \`1\`; tám bit tạo thành một **byte**. Các bit có thể mã hóa số, ký tự, màu sắc, địa chỉ bộ nhớ, chỉ thị máy và nhiều loại dữ liệu khác. Mạch logic số được cấu thành từ các cổng logic như AND, OR, NOT; từ đó xây dựng bộ cộng, thanh ghi, khối điều khiển và các bộ phận phức tạp hơn.

Điều quan trọng là **cách diễn giải bit phụ thuộc vào ngữ cảnh**. Dãy bit \`01000001\` có thể biểu diễn số nguyên 65 hoặc ký tự \`A\` trong mã ASCII. Phần cứng thao tác với các bit theo lệnh; phần mềm quyết định chúng mang ý nghĩa gì trong một bài toán.

### 2.1. Các bộ phận chính

| Thành phần | Chức năng chính | Điều cần nhớ |
| --- | --- | --- |
| **CPU (bộ xử lý trung tâm)** | Lấy, giải mã và thực hiện lệnh máy; điều khiển dòng thực thi | Có thể có nhiều lõi; tốc độ chương trình không chỉ phụ thuộc xung nhịp |
| **Thanh ghi (register)** | Giữ toán hạng, địa chỉ và trạng thái mà CPU đang sử dụng | Rất nhanh, dung lượng rất nhỏ |
| **Cache CPU (L1/L2/L3)** | Giữ bản sao dữ liệu hoặc lệnh thường dùng để giảm truy cập xuống bộ nhớ chậm hơn | Trúng cache hay trượt cache có thể ảnh hưởng mạnh đến thời gian chạy |
| **RAM** | Giữ mã lệnh và dữ liệu đang được hệ thống sử dụng | Bộ nhớ làm việc, thường mất nội dung khi mất điện |
| **SSD/HDD** | Lưu tệp, ứng dụng và dữ liệu lâu dài | Dữ liệu thường tồn tại sau khi tắt máy, nhưng truy cập chậm hơn RAM |
| **Thiết bị vào/ra (I/O)** | Nhận hoặc xuất thông tin: bàn phím, màn hình, USB, cảm biến... | Cần giao tiếp qua bộ điều khiển và phần mềm thích hợp |
| **Giao tiếp mạng (NIC/Wi-Fi)** | Gửi, nhận dữ liệu qua mạng | Mạng có độ trễ, băng thông và khả năng xảy ra lỗi riêng |
| **Bus/liên kết phần cứng** | Truyền dữ liệu và tín hiệu giữa các thành phần | Băng thông và độ trễ truyền cũng giới hạn hiệu năng |
| **GPU (nếu có)** | Xử lý khối lượng lớn phép tính có tính song song, đặc biệt cho đồ họa | Phù hợp với một số loại công việc, không thay thế mọi nhiệm vụ của CPU |

### 2.2. CPU, RAM và ổ đĩa phối hợp ra sao?

Khi bạn khởi động một ứng dụng, hệ điều hành thiết lập tiến trình và ánh xạ mã lệnh, dữ liệu cần thiết vào không gian địa chỉ của tiến trình. Các trang dữ liệu được đưa vào RAM khi cần; CPU đọc lệnh, thao tác trên thanh ghi và đọc/ghi dữ liệu qua hệ thống phân cấp bộ nhớ.

Sơ đồ đơn giản sau mô tả các loại lưu trữ theo khoảng cách logic đến CPU:

\`\`\`text
                 CPU thực thi lệnh
                  │
              Thanh ghi
                  │
             Cache L1/L2/L3
                  │
                 RAM
                  │
          SSD/HDD (lưu tệp)
\`\`\`

Đây là mô hình để hiểu các mức truy cập, **không có nghĩa mọi byte đều đi tuần tự qua tất cả các tầng** trong mọi thao tác. CPU có thể dùng cache, thiết bị I/O có thể truyền dữ liệu qua DMA, và hệ điều hành có thể dùng bộ nhớ đệm tệp. Nhìn chung, lớp ở gần CPU nhanh và nhỏ hơn; lớp ở xa hơn có dung lượng lớn hơn nhưng thường tốn thời gian truy cập hơn.

Ví dụ, cùng một thuật toán cộng các phần tử trong mảng có thể chạy nhanh khi dữ liệu vừa cache và chậm hơn nhiều khi liên tục phải chờ đọc dữ liệu từ RAM. Vì vậy, *cách chương trình truy cập bộ nhớ* cũng ảnh hưởng đến hiệu năng, bên cạnh số phép tính.

**Phân biệt quan trọng:**

- **RAM không phải SSD:** RAM chứa trạng thái làm việc; SSD lưu tệp bền vững. Khi lưu tài liệu, dữ liệu có thể còn nằm trong bộ nhớ đệm trước khi được ghi xuống thiết bị.
- **Dung lượng không đồng nghĩa tốc độ:** 32 GB RAM không tự động làm CPU xử lý phép tính nhanh gấp đôi 16 GB RAM. Nó có ích nếu ứng dụng trước đó thiếu bộ nhớ hoặc phải liên tục trao đổi dữ liệu với thiết bị lưu trữ.
- **Nhiều lõi không tự động tăng tốc một tác vụ:** Chương trình cần có các phần công việc có thể chạy đồng thời và phải chịu thêm chi phí phối hợp.

## 3. Phần mềm: các lớp biến phần cứng thành công cụ hữu ích

Phần cứng hiểu các lệnh máy và tín hiệu điện. Người phát triển ứng dụng thường làm việc ở các lớp trừu tượng cao hơn: tệp, cửa sổ, socket, tiến trình, chuỗi ký tự và đối tượng.

| Lớp phần mềm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Firmware** | Mã gần phần cứng; khởi tạo, cấu hình hoặc điều khiển một số thiết bị | UEFI, firmware của ổ SSD |
| **Hệ điều hành (OS)** | Quản lý tài nguyên và cung cấp giao diện dùng phần cứng một cách có kiểm soát | Linux, Windows, macOS |
| **Kernel (nhân hệ điều hành)** | Thành phần đặc quyền quản lý CPU, bộ nhớ, tiến trình, thiết bị, hệ thống tệp và mạng | Linux kernel, Windows NT kernel |
| **Driver (trình điều khiển)** | Cho phép hệ điều hành giao tiếp với thiết bị cụ thể | Driver card mạng hoặc bộ điều khiển lưu trữ |
| **Thư viện** | Cung cấp hàm và cấu trúc dùng lại cho chương trình | Thư viện C, thư viện xử lý JSON |
| **Runtime** | Hỗ trợ chương trình tại thời điểm chạy, tùy ngôn ngữ/nền tảng | JVM, .NET runtime, Python interpreter |
| **Ứng dụng** | Thực hiện tác vụ người dùng hoặc nghiệp vụ | Trình duyệt, trình biên tập, web server |

Một cách hình dung đường đi thường gặp của yêu cầu I/O:

\`\`\`mermaid
flowchart TB
    A["Ứng dụng: muốn đọc tệp"]
    B["Thư viện hoặc runtime"]
    C["API hệ điều hành / system call"]
    D["Kernel: kiểm tra quyền, hệ thống tệp, cache"]
    E["Driver và bộ điều khiển lưu trữ"]
    F["Thiết bị lưu trữ"]
    A --> B --> C --> D --> E --> F
\`\`\`

Sơ đồ thể hiện một đường đi điển hình, không phải quy tắc mọi lệnh đều qua tất cả các lớp. **CPU thực thi trực tiếp các lệnh máy của chương trình ở chế độ người dùng**; chương trình chuyển sang kernel khi cần những dịch vụ được bảo vệ, chẳng hạn I/O hoặc quản lý tiến trình. Thư viện và runtime có thể là các lớp tùy chọn, và một phần dữ liệu đọc có thể đã nằm trong cache nên không cần truy cập thiết bị vật lý.

### Vì sao cần hệ điều hành?

Giả sử hai ứng dụng cùng muốn sử dụng CPU, RAM, ổ đĩa và card mạng. Nếu mỗi ứng dụng toàn quyền thao tác phần cứng, chúng rất dễ tranh chấp hoặc làm hỏng dữ liệu của nhau. Hệ điều hành tạo ra các cơ chế:

- **Lập lịch CPU:** quyết định luồng nào được chạy vào lúc nào trên từng lõi.
- **Bộ nhớ ảo và bảo vệ bộ nhớ:** tạo không gian địa chỉ riêng cho tiến trình, quản lý ánh xạ từ địa chỉ ảo sang bộ nhớ vật lý.
- **Tiến trình và luồng:** tổ chức đơn vị chạy, trạng thái và tài nguyên.
- **Hệ thống tệp:** cung cấp tên tệp, thư mục, quyền và các thao tác đọc/ghi thống nhất.
- **I/O và mạng:** điều phối thiết bị, bộ đệm, socket và việc trao đổi dữ liệu.
- **Bảo vệ và phân quyền:** hạn chế một chương trình truy cập tùy tiện vào dữ liệu hoặc thiết bị của chương trình khác.

Hệ điều hành không thể loại bỏ mọi lỗi: ứng dụng vẫn có thể treo, dữ liệu có thể bị hỏng khi lưu trữ gặp sự cố và mạng có thể mất kết nối. Nhưng các cơ chế này tạo nền tảng để hệ thống có thể chia sẻ tài nguyên, cô lập lỗi và vận hành tương đối ổn định.

## 4. Môi trường thực thi: tại sao cùng mã nguồn có thể chạy khác nhau?

**Môi trường thực thi** (execution environment) là toàn bộ điều kiện cần thiết và có ảnh hưởng khi một chương trình hoạt động: phần cứng hoặc kiến trúc CPU, hệ điều hành và giao diện của nó, trình nạp chương trình, thư viện/runtime, tài nguyên, quyền, cấu hình và những dịch vụ phụ thuộc.

Hãy xét một chương trình được biên dịch trên máy A và chuyển sang máy B. Có ít nhất sáu yếu tố cần kiểm tra:

| Yếu tố | Câu hỏi thực tế | Hiện tượng có thể gặp |
| --- | --- | --- |
| **Kiến trúc CPU / ISA** | Bản thực thi dành cho x86-64 hay ARM64? | Không chạy được lệnh máy của kiến trúc khác nếu không có lớp tương thích/phỏng dịch phù hợp |
| **Hệ điều hành và ABI** | Chương trình dùng định dạng thực thi, quy ước gọi hàm và giao diện hệ thống nào? | File thực thi cho Linux không mặc nhiên chạy trực tiếp trên Windows |
| **Thư viện và runtime** | Có đúng phiên bản thư viện, JVM, Python hoặc .NET cần dùng? | Lỗi thiếu thư viện hoặc phiên bản không tương thích |
| **Quyền và tài nguyên** | Có quyền đọc tệp, ghi thư mục, mở cổng mạng? Có đủ RAM/CPU/đĩa? | \`Permission denied\`, hết bộ nhớ, không bind được cổng |
| **Cấu hình** | Biến môi trường, đường dẫn làm việc, tệp cấu hình, múi giờ có đúng? | Không tìm thấy tệp, kết nối sai máy chủ, sai giá trị thời gian |
| **Dịch vụ bên ngoài** | DNS, mạng, cơ sở dữ liệu, API có sẵn và đang hoạt động? | Timeout, từ chối kết nối, lỗi xác thực |

Hai khái niệm dễ nhầm:

- **ISA (Instruction Set Architecture)** mô tả tập lệnh và các quy tắc mà phần mềm máy cần tuân theo để CPU thực hiện. Ví dụ: x86-64, ARM64.
- **ABI (Application Binary Interface)** mô tả những quy ước ở mức nhị phân để các thành phần kết hợp được, như quy ước gọi hàm, bố trí dữ liệu và cách liên kết. Khả năng chạy một chương trình phụ thuộc vào nhiều điều kiện, không chỉ tên CPU.

Đôi khi người ta nói “chạy được trên máy tôi” vì mã nguồn giống nhau nhưng **môi trường thực thi không giống nhau**. Ví dụ, ứng dụng gọi một API qua biến môi trường \`API_URL\`. Ở máy phát triển, biến này chỉ đúng máy chủ; trên máy triển khai, nó có thể đang thiếu hoặc trỏ nhầm địa chỉ. Lỗi khi đó thuộc cấu hình, dù thuật toán xử lý dữ liệu vẫn đúng.

## 5. Từ mã nguồn đến một chương trình đang chạy

Để hiểu mối quan hệ giữa các lớp, hãy đi theo một chương trình nhỏ. Ví dụ bên dưới dùng **C trên môi trường kiểu Unix** (Linux hoặc macOS với trình biên dịch C) để thấy rõ khâu biên dịch và thao tác tệp.

Tạo tệp \`main.c\`:

\`\`\`c
#include <stdio.h>

int main(void) {
    FILE *file = fopen("thong-bao.txt", "r");
    if (file == NULL) {
        perror("Khong mo duoc tep");
        return 1;
    }

    char line[128];
    if (fgets(line, sizeof(line), file) != NULL) {
        printf("%s", line);
    }

    fclose(file);
    return 0;
}
\`\`\`

Trong một terminal kiểu Unix, tại cùng thư mục:

\`\`\`sh
printf 'Xin chao tu he thong!\n' > thong-bao.txt
cc -std=c11 -Wall -Wextra main.c -o demo
./demo
\`\`\`

Kết quả mong đợi:

\`\`\`text
Xin chao tu he thong!
\`\`\`

Phân tích từng giai đoạn:

1. **Mã nguồn:** \`main.c\` chứa các câu lệnh C mà con người đọc được. Tên \`fopen\`, \`fgets\`, \`printf\` là giao diện hàm thư viện.
2. **Biên dịch và liên kết:** trình biên dịch dịch mã C thành mã máy cho kiến trúc đích; bộ liên kết kết hợp các phần cần thiết và tạo tệp thực thi \`demo\`. Chương trình có thể tiếp tục phụ thuộc vào thư viện chia sẻ lúc chạy.
3. **Nạp và tạo tiến trình:** khi bạn gọi \`./demo\`, shell yêu cầu hệ điều hành thực thi tệp; bộ nạp thiết lập không gian địa chỉ, ánh xạ các phần mã/dữ liệu và chuẩn bị những thư viện cần thiết.
4. **Thực thi:** CPU chạy các lệnh của tiến trình. Dữ liệu và các địa chỉ được sử dụng thông qua thanh ghi, cache và RAM; hệ điều hành lập lịch tiến trình cùng những tiến trình khác.
5. **Đọc tệp:** \`fopen\` và \`fgets\` dùng thư viện C, cuối cùng nhờ các dịch vụ hệ điều hành để truy cập tệp. Kernel kiểm tra quyền và cung cấp dữ liệu từ cache hoặc thiết bị lưu trữ khi cần.
6. **In kết quả và kết thúc:** \`printf\` ghi ra luồng đầu ra chuẩn, ở ví dụ này gắn với terminal. Chương trình đóng tệp, trả mã thoát \`0\`, và hệ điều hành thu hồi tài nguyên của tiến trình.

### Biên dịch khác thông dịch ở điểm nào?

Ví dụ C trên tạo một **tệp thực thi mã máy** cho một nền tảng cụ thể. Với Python, câu lệnh như:

\`\`\`python
print("Xin chào từ Python")
\`\`\`

thường được chạy thông qua **Python interpreter** và runtime tương ứng. Python interpreter tự nó là một chương trình đã được xây dựng cho hệ điều hành và kiến trúc CPU đang dùng. Một số môi trường sử dụng bytecode hoặc cơ chế biên dịch khi chạy; vì vậy “thông dịch” không có nghĩa là CPU hiểu trực tiếp mã Python. **Cuối cùng CPU vẫn thực hiện lệnh máy** của chương trình hoặc runtime thích hợp.

Tóm lại, **mã nguồn → cách dịch/chạy → mã máy được CPU thực thi** là mối liên hệ cốt lõi, dù chi tiết thay đổi theo ngôn ngữ.

## 6. Tiến trình, luồng và bộ nhớ trong lúc chương trình hoạt động

### 6.1. Tiến trình là gì?

**Chương trình** có thể là một tệp chứa mã và dữ liệu. **Tiến trình (process)** là một lần thực thi chương trình, với trạng thái và tài nguyên do hệ điều hành quản lý: không gian địa chỉ ảo, các luồng, tệp đang mở và các thông tin quyền hạn liên quan.

Bạn có thể mở hai cửa sổ của cùng một ứng dụng nhưng chúng không nhất thiết chia sẻ toàn bộ bộ nhớ hay cùng một tiến trình; cách tổ chức phụ thuộc thiết kế ứng dụng. Ngược lại, một ứng dụng có thể tạo nhiều tiến trình cùng làm việc.

Trong một tiến trình thường có:

- **Vùng mã (text/code):** các lệnh cần thực hiện.
- **Vùng dữ liệu tĩnh:** biến toàn cục, dữ liệu có vòng đời dài.
- **Heap:** vùng cấp phát động theo nhu cầu.
- **Stack của từng luồng:** các khung lời gọi hàm và biến cục bộ phù hợp với cách biên dịch.

Đây là mô hình khái quát; cách bố trí thực tế phụ thuộc hệ điều hành, kiến trúc và runtime. Địa chỉ mà chương trình sử dụng thường là **địa chỉ ảo**; hệ điều hành cùng phần cứng quản lý bộ nhớ ánh xạ chúng tới các trang vật lý khi cần. Nhờ đó, hai tiến trình có thể dùng cùng một giá trị địa chỉ ảo mà không mặc nhiên trỏ tới cùng dữ liệu vật lý.

### 6.2. Luồng, đồng thời và song song

**Luồng (thread)** là dòng thực thi được lập lịch; nhiều luồng trong cùng một tiến trình thường chia sẻ không gian địa chỉ nhưng có ngăn xếp và trạng thái thực thi riêng.

- **Đồng thời (concurrency):** nhiều công việc có tiến triển trong cùng một khoảng thời gian; một lõi CPU vẫn có thể luân phiên chạy các luồng.
- **Song song (parallelism):** các công việc thực sự được thực thi cùng lúc, chẳng hạn trên nhiều lõi CPU.

Ví dụ, trình duyệt có thể xử lý thao tác nhập liệu trong khi chờ dữ liệu mạng. Chờ mạng là hoạt động I/O; CPU không cần liên tục thực hiện lệnh chỉ để “đợi” gói tin đến. Hệ điều hành có thể chuyển CPU sang làm công việc khác.

Chia sẻ bộ nhớ giúp trao đổi dữ liệu thuận tiện, nhưng nếu hai luồng cùng cập nhật một biến mà không đồng bộ phù hợp, kết quả có thể phụ thuộc thứ tự chạy (*race condition*). Đây là lý do nền tảng hệ thống dẫn tiếp đến các chủ đề khóa, đồng bộ và an toàn luồng.

## 7. Một yêu cầu web đi qua hệ thống như thế nào?

Xét tình huống bạn mở một trang web bằng trình duyệt. Trong trường hợp cần lấy nội dung từ máy chủ qua HTTPS, luồng sự kiện có thể như sau:

\`\`\`mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt
    participant O as Hệ điều hành
    participant N as Mạng
    participant S as Máy chủ
    U->>B: Nhập địa chỉ trang
    B->>O: Yêu cầu kết nối mạng
    O->>N: Gửi dữ liệu qua thiết bị mạng
    N->>S: Chuyển yêu cầu
    S-->>N: Trả phản hồi
    N-->>O: Chuyển dữ liệu về máy
    O-->>B: Cung cấp dữ liệu cho ứng dụng
    B-->>U: Hiển thị nội dung
\`\`\`

Một lần mở trang thực tế có thể bao gồm tra cứu DNS, thiết lập kết nối, thương lượng TLS, tải thêm hình ảnh/script, dùng dữ liệu cache, hoặc nhiều yêu cầu tới các máy chủ khác nhau. Sơ đồ chỉ tóm lược đường đi chính.

Hãy đặt các thành phần nền tảng vào câu chuyện:

1. **CPU và RAM trên máy khách:** trình duyệt xử lý giao diện, dựng trang và lưu trạng thái đang dùng.
2. **Hệ điều hành và card mạng:** cung cấp socket, thực hiện phần việc của ngăn xếp mạng và gửi/nhận dữ liệu qua thiết bị mạng.
3. **Mạng:** vận chuyển thông tin giữa các điểm; độ trễ, mất gói hoặc đứt kết nối có thể tác động đến thời gian phản hồi.
4. **Máy chủ:** cũng có CPU, RAM, lưu trữ, hệ điều hành và tiến trình phục vụ yêu cầu.
5. **Dịch vụ dữ liệu:** máy chủ có thể đọc cache hoặc truy vấn cơ sở dữ liệu. Nếu các dịch vụ này nằm trên nhiều máy, bài toán chuyển thành phối hợp giữa các hệ thống phân tán.

Nếu trang tải chậm, nguyên nhân có thể nằm ở máy khách, đường truyền, máy chủ, cơ sở dữ liệu hoặc nội dung trang. Chỉ nhìn CPU trên máy khách không đủ để kết luận.

## 8. Chạy trực tiếp, trong máy ảo và trong container

Chương trình cần một môi trường thực thi, nhưng môi trường đó không nhất thiết là một máy tính vật lý dành riêng cho chương trình.

| Mô hình | Cách tổ chức | Điểm mạnh và giới hạn cần hiểu |
| --- | --- | --- |
| **Chạy trực tiếp trên hệ điều hành** | Chương trình là tiến trình của hệ điều hành máy đang dùng | Ít lớp trung gian; vẫn phụ thuộc hệ điều hành, thư viện và cấu hình |
| **Máy ảo (virtual machine, VM)** | Hypervisor tạo phần cứng ảo cho hệ điều hành khách; chương trình chạy trong hệ điều hành khách | Có thể chạy môi trường OS riêng, đổi lại cần thêm tài nguyên và quản lý lớp ảo hóa |
| **Container** | Một nhóm tiến trình được cô lập ở mức hệ điều hành bằng các cơ chế như namespace và giới hạn tài nguyên; thường được đóng gói kèm thư viện/phụ thuộc | Nhẹ hơn mô hình mỗi môi trường có kernel riêng; vẫn dùng kernel của hệ điều hành host |

Mô hình khái niệm:

\`\`\`text
Chạy trực tiếp          Máy ảo (VM)             Container
┌──────────────┐        ┌──────────────┐         ┌──────────────┐
│ Ứng dụng     │        │ Ứng dụng     │         │ Ứng dụng     │
├──────────────┤        ├──────────────┤         │ + phụ thuộc  │
│ OS của máy   │        │ OS khách     │         ├──────────────┤
├──────────────┤        ├──────────────┤         │ Runtime      │
│ Phần cứng    │        │ Phần cứng ảo │         │ container    │
└──────────────┘        ├──────────────┤         ├──────────────┤
                        │ Hypervisor   │         │ Kernel host  │
                        ├──────────────┤         ├──────────────┤
                        │ Phần cứng    │         │ Phần cứng    │
                        └──────────────┘         └──────────────┘
\`\`\`

Sơ đồ bỏ qua một số chi tiết như hệ điều hành host của hypervisor và cách triển khai container khác nhau. Ý chính là **VM có hệ điều hành khách với kernel của nó**, còn **container thông thường chia sẻ kernel của host**. Chẳng hạn, một container Linux thường cần kernel Linux; trên máy dùng hệ điều hành khác, công cụ container có thể chạy thêm một máy ảo Linux ở bên dưới.

Đóng gói container giúp lặp lại thư viện và cấu hình dễ hơn nhưng không bảo đảm ứng dụng tương thích với mọi kiến trúc CPU, mọi kernel hoặc mọi dịch vụ ngoài container. Đây cũng là lý do cần hiểu môi trường thực thi trước khi triển khai lên cloud.

## 9. Dùng kiến thức nền tảng để giải thích lỗi và hiệu năng

Thay vì quy mọi sự cố về “máy yếu”, hãy xác định thao tác nào bị ảnh hưởng và thành phần nào thực hiện thao tác đó.

| Hiện tượng | Giả thuyết cần kiểm tra | Dấu hiệu hoặc câu hỏi hữu ích |
| --- | --- | --- |
| Tính toán lâu, CPU liên tục bận | Thuật toán tốn phép tính, ít tận dụng đa lõi, tranh chấp CPU | CPU của tiến trình dùng bao nhiêu? Công việc có thể chia nhỏ không? |
| Chương trình chậm khi xử lý dữ liệu lớn | Truy cập bộ nhớ kém hiệu quả, thiếu RAM, nhiều lần đọc/ghi đĩa | Dung lượng RAM, mức sử dụng swap, tần suất I/O thay đổi ra sao? |
| Mở tệp thất bại | Sai đường dẫn, sai thư mục hiện hành, thiếu quyền, tệp không tồn tại | Tệp có ở đúng nơi chương trình đang tìm? Tài khoản chạy là ai? |
| Chạy được ở máy phát triển nhưng không chạy khi triển khai | Sai kiến trúc/OS, thiếu thư viện, runtime hoặc cấu hình | Phiên bản runtime, biến môi trường, quyền và kiến trúc có khớp? |
| Gọi API bị timeout | DNS, đường truyền, dịch vụ đích, nghẽn tải, timeout cấu hình | Lỗi xảy ra ở giai đoạn kết nối hay chờ phản hồi? Máy chủ có log? |
| Chương trình nhiều luồng cho kết quả bất thường | Tranh chấp dữ liệu, thiếu đồng bộ, phụ thuộc thứ tự chạy | Các luồng có cùng ghi dữ liệu hay chia sẻ trạng thái không? |

Một quy trình điều tra ban đầu:

1. **Xác định triệu chứng cụ thể:** lỗi thao tác nào, thời điểm nào, xảy ra mọi lần hay thỉnh thoảng?
2. **Xác định ranh giới:** vấn đề thuộc đầu vào, mã ứng dụng, runtime, hệ điều hành, phần cứng hay dịch vụ bên ngoài?
3. **Thu thập bằng chứng:** thông báo lỗi, log, trạng thái CPU/RAM, I/O, quyền, cấu hình, thời gian phản hồi và phiên bản môi trường.
4. **Thử từng giả thuyết:** thay đổi một yếu tố có kiểm soát rồi so sánh kết quả.

Ví dụ, nhận thông báo \`Permission denied\` khi đọc tệp là lý do để kiểm tra **quyền truy cập và đường dẫn** trước khi tối ưu CPU. Nếu hai tiến trình đua nhau cập nhật dữ liệu, bổ sung RAM cũng không tự chữa được lỗi đồng bộ. Việc phân lớp giúp tránh sửa nhầm chỗ.

## 10. Bài tập vận dụng

### Tình huống A: “Em đã lưu rồi mà sao tắt máy mở lại mất?”

Một ứng dụng chỉ cập nhật dữ liệu trong biến nằm trong RAM; giao diện hiển thị “Đã lưu” nhưng chưa thực hiện ghi tệp hoặc ghi cơ sở dữ liệu.

**Câu hỏi:** Vì sao dữ liệu mất? Cần bổ sung hành động ở lớp nào?

**Gợi ý trả lời:** RAM chứa trạng thái làm việc và thường mất khi ngắt điện. Ứng dụng cần thực hiện thao tác lưu bền vững thông qua hệ điều hành đến thiết bị lưu trữ hoặc dịch vụ dữ liệu, đồng thời xử lý lỗi ghi. Ngay cả khi gọi lệnh ghi, cần hiểu cơ chế bộ đệm/đồng bộ dữ liệu nếu yêu cầu bảo đảm dữ liệu đã bền vững sau sự cố.

### Tình huống B: “Tệp \`demo\` chạy ở máy Linux x86-64 nhưng không chạy trực tiếp trên máy ARM64.”

**Câu hỏi:** Tệp mã nguồn C có nhất thiết sai không? Nên kiểm tra gì?

**Gợi ý trả lời:** Chưa đủ căn cứ kết luận mã nguồn sai. Tệp \`demo\` có thể chứa lệnh máy dành cho x86-64. Cần kiểm tra kiến trúc đích, hệ điều hành, ABI và thư viện; thường phải biên dịch cho môi trường đích hoặc sử dụng lớp tương thích phù hợp.

### Tình huống C: “Hai luồng mỗi luồng tăng biến đếm chung 10.000 lần nhưng kết quả nhỏ hơn 20.000.”

**Câu hỏi:** Vì sao một phép cộng đơn giản có thể cho kết quả sai?

**Gợi ý trả lời:** Thao tác đọc giá trị, cộng và ghi lại có thể không diễn ra nguyên tử. Hai luồng có thể đọc cùng giá trị cũ và ghi đè cập nhật của nhau. Cần cơ chế đồng bộ hoặc phép toán nguyên tử phù hợp, chứ không thể chỉ trông đợi CPU chạy nhanh hơn.

### Tình huống D: “Trang web chậm nhưng CPU của laptop chỉ dùng 15%.”

**Câu hỏi:** Có thể kết luận laptop không liên quan hoặc server chắc chắn đang quá tải không?

**Gợi ý trả lời:** Không. CPU tổng thể thấp không chỉ ra thời gian chờ mạng, chờ I/O, giới hạn trên một lõi, tác vụ bị khóa hoặc sự cố ở máy chủ. Cần đo thời gian từng bước và xem log/bằng chứng trước khi kết luận.

## 11. Thuật ngữ cốt lõi cần nhớ

| Thuật ngữ | Ý nghĩa ngắn gọn |
| --- | --- |
| **Bit / byte** | Đơn vị biểu diễn thông tin nhị phân; một byte thường gồm tám bit |
| **CPU / ISA** | Bộ xử lý thực hiện lệnh máy / đặc tả các lệnh và quy tắc kiến trúc |
| **RAM / cache / SSD** | Bộ nhớ làm việc / bộ nhớ đệm truy cập nhanh / thiết bị lưu trữ lâu dài |
| **Kernel / system call** | Nhân hệ điều hành / giao diện chuyển yêu cầu từ chương trình tới dịch vụ kernel |
| **Process / thread** | Lần thực thi có tài nguyên được quản lý / dòng thực thi trong tiến trình |
| **Runtime / library** | Thành phần hỗ trợ chương trình lúc chạy / mã chức năng được sử dụng lại |
| **Execution environment** | Tập hợp điều kiện, phụ thuộc, cấu hình và tài nguyên khi chương trình chạy |
| **VM / container** | Môi trường có hệ điều hành khách / nhóm tiến trình được cô lập và chia sẻ kernel host trong mô hình container thông thường |

Hãy thử diễn giải lại một thao tác quen thuộc, chẳng hạn mở ảnh từ ổ đĩa rồi gửi ảnh qua mạng, bằng các từ khóa **tệp → kernel → thiết bị lưu trữ → RAM → CPU → ứng dụng → socket → card mạng**. Nếu giải thích được thành phần nào chịu trách nhiệm ở mỗi đoạn và loại lỗi nào có thể phát sinh, bạn đã có mô hình ban đầu để học sâu hơn về logic số, CPU, biên dịch, hệ điều hành, lưu trữ, mạng, ảo hóa và hệ phân tán.
