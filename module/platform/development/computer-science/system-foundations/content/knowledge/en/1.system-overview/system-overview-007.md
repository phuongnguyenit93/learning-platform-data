# Giao diện và hợp đồng giữa các lớp: ISA, ABI, API và giao thức

## 1. Vì sao hệ thống cần các giao diện?

Một chương trình không hoạt động độc lập. Mã nguồn gọi thư viện, thư viện phối hợp với hệ điều hành, hệ điều hành điều khiển CPU và thiết bị, còn chương trình mạng trao đổi dữ liệu với máy khác. Mỗi ranh giới cần một bộ quy tắc để hai phía hiểu nhau.

Bộ quy tắc đó là **giao diện (interface)** và **hợp đồng (contract)**. Giao diện xác định cách một thành phần tương tác với thành phần khác; hợp đồng còn mô tả ý nghĩa, điều kiện, kết quả, lỗi và trách nhiệm của hai phía.

Bốn khái niệm thường xuất hiện ở các lớp khác nhau:

- **ISA (Instruction Set Architecture):** hợp đồng giữa phần mềm cấp thấp và bộ xử lý. ISA quy định lệnh máy, thanh ghi, cách truy cập bộ nhớ, ngoại lệ và trạng thái kiến trúc.
- **ABI (Application Binary Interface):** hợp đồng ở mức mã nhị phân giữa các thành phần đã biên dịch. ABI quy định cách gọi hàm, truyền tham số, trả kết quả, bố trí dữ liệu và liên kết chương trình.
- **API (Application Programming Interface):** giao diện mà một thư viện, hệ điều hành hoặc dịch vụ cung cấp cho chương trình khác. API mô tả thao tác có thể gọi và cách sử dụng chúng.
- **Giao thức (protocol):** bộ quy tắc để các thực thể trao đổi thông điệp, thường qua mạng hoặc một kênh giao tiếp. Giao thức quy định định dạng dữ liệu, thứ tự trao đổi, trạng thái và cách xử lý lỗi.

Các lớp này liên quan nhưng không thể thay thế nhau. Một chương trình có thể gọi đúng API nhưng vẫn không chạy được nếu ABI không tương thích; hai máy có thể cùng dùng một API cấp cao nhưng phải tuân thủ cùng giao thức để trao đổi trên mạng.

Trong môn **Computer Science System Foundations**, việc phân biệt các hợp đồng này giúp kết nối kiến trúc máy tính, biên dịch, hệ điều hành, thư viện, lập trình mạng và khả năng tương thích phần mềm.

## 2. Bốn loại giao diện ở những ranh giới khác nhau

| Khái niệm | Ranh giới chính | Quy định điều gì? | Ví dụ |
|---|---|---|---|
| ISA | Phần mềm cấp thấp ↔ CPU | Lệnh máy và trạng thái kiến trúc | x86-64, AArch64, RISC-V |
| ABI | Các thành phần mã máy ↔ nhau | Calling convention, layout dữ liệu, liên kết | System V AMD64 ABI, Windows x64 ABI |
| API | Mã ứng dụng ↔ thư viện/dịch vụ | Tên thao tác, kiểu dữ liệu, ngữ nghĩa sử dụng | POSIX read(), C++ standard library |
| Protocol | Các peer ↔ nhau qua kênh trao đổi | Message format, thứ tự, trạng thái, lỗi | TCP, HTTP, DNS, TLS |

Có thể hình dung đường đi của một ứng dụng:

~~~mermaid
flowchart TD
    APP["Mã ứng dụng"]
    API["API: thao tác và ngữ nghĩa"]
    ABI["ABI: quy ước mã nhị phân"]
    ISA["ISA: lệnh và trạng thái CPU"]
    CPU["Vi kiến trúc CPU thực thi lệnh"]
    PROTO["Protocol: thông điệp trao đổi với peer"]
    APP --> API --> ABI --> ISA --> CPU
    APP --> PROTO
~~~

Sơ đồ chỉ mô tả các ranh giới khái niệm. Trong chương trình thực tế, API có thể gọi nhiều thư viện; thư viện có thể gọi system call; giao thức được mã hóa thành byte rồi truyền qua nhiều lớp mạng. Một giao diện có thể nằm bên trong giao diện khác.

## 3. ISA: hợp đồng giữa phần mềm và CPU

**Instruction Set Architecture (ISA)** là tập quy tắc kiến trúc mà phần mềm có thể dựa vào khi thực thi lệnh trên CPU. ISA xác định mô hình máy nhìn thấy từ phần mềm, không mô tả toàn bộ cách CPU được chế tạo.

Một ISA thường quy định:

- Tập lệnh và mã hóa lệnh.
- Các thanh ghi kiến trúc, độ rộng và vai trò của chúng.
- Các chế độ địa chỉ và cách tính địa chỉ hiệu dụng.
- Cách lệnh load/store truy cập bộ nhớ.
- Quy tắc số học, cờ trạng thái và xử lý tràn.
- Mô hình bộ nhớ, thứ tự quan sát một số thao tác và ngữ nghĩa atomic.
- Cơ chế exception, interrupt và chuyển mức đặc quyền.
- Một số thuộc tính như endianness hoặc khả năng mở rộng được kiến trúc định nghĩa.

Ví dụ, lệnh cộng trên một ISA có thể lấy hai toán hạng từ thanh ghi rồi ghi kết quả vào thanh ghi đích. ISA quy định kết quả và tác động kiến trúc của lệnh; CPU cụ thể có thể thực hiện bằng nhiều bước nội bộ.

### 3.1. Ví dụ về ISA

Ba ISA phổ biến:

- **x86-64:** phần mở rộng 64 bit của họ x86; được dùng trên nhiều máy chủ và máy tính cá nhân.
- **AArch64:** trạng thái thực thi 64 bit của kiến trúc Arm; xuất hiện trên thiết bị di động, máy tính và máy chủ.
- **RISC-V:** ISA mở có cơ sở lệnh nhỏ và các extension tùy chọn.

Một chương trình đã biên dịch thành mã máy x86-64 không thể được CPU AArch64 thực thi trực tiếp chỉ vì cả hai CPU đều có thanh ghi 64 bit. Mã máy phải tuân thủ ISA của CPU đích hoặc được dịch bằng một lớp tương thích/emulation.

### 3.2. ISA và vi kiến trúc (microarchitecture)

ISA là hợp đồng nhìn thấy từ phần mềm. **Vi kiến trúc** là cách một CPU hiện thực hợp đồng đó.

Hai CPU có thể cùng hỗ trợ x86-64 nhưng khác nhau về:

- Số lõi và số luồng phần cứng.
- Pipeline và độ sâu pipeline.
- Kích thước, cấu trúc cache.
- Dự đoán nhánh và thực thi ngoài thứ tự.
- Số đơn vị thực thi và thông lượng lệnh.
- Mức tiêu thụ điện và hiệu năng.

Một chương trình đúng theo ISA có thể chạy trên cả hai CPU, dù thời gian thực thi khác nhau. Phần mềm chỉ được dựa vào hành vi được ISA công bố; không nên giả định một chi tiết pipeline nội bộ là hợp đồng ổn định.

## 4. ABI: hợp đồng giữa các thành phần mã nhị phân

**Application Binary Interface (ABI)** quy định cách các thành phần đã biên dịch phối hợp ở mức máy. ABI giúp một hàm trong thư viện có thể được gọi từ một chương trình được biên dịch riêng, miễn là hai phía tuân thủ cùng quy ước.

ABI thường bao gồm:

- **Calling convention:** tham số được truyền qua thanh ghi hay stack, kết quả trả về ở đâu.
- **Register convention:** thanh ghi nào caller phải tự bảo toàn, thanh ghi nào callee phải khôi phục.
- **Stack convention:** cách bố trí stack frame, căn chỉnh stack và quy tắc lưu địa chỉ trả về.
- **Data layout:** kích thước và căn chỉnh kiểu dữ liệu, padding trong struct, cách biểu diễn một số kiểu đặc biệt.
- **Symbol convention:** quy tắc tên symbol, name mangling và visibility.
- **Object/binary format:** định dạng tệp đối tượng, relocation và quy tắc liên kết.
- **Dynamic linking:** cách tìm và nạp thư viện dùng chung.
- **Runtime conventions:** exception unwinding, thread-local storage hoặc các quy tắc runtime khác.
- **System-call convention:** cách chương trình chuyển yêu cầu từ user mode vào kernel trên một nền tảng cụ thể.

Không phải tài liệu ABI nào cũng gộp tất cả mục trên trong cùng một đặc tả, nhưng chúng đều thuộc phạm vi tương thích nhị phân của một nền tảng.

## 5. Calling convention: truyền tham số và trả kết quả

Xét hàm C:

~~~c
long add(long a, long b) {
    return a + b;
}
~~~

Ở mức mã nguồn, ta thấy hai tham số a, b và một giá trị trả về. Ở mức ABI, compiler phải quyết định:

- Giá trị a được đặt ở đâu khi vào hàm?
- Giá trị b được đặt ở đâu?
- Kết quả được trả về qua thanh ghi hay vùng nhớ?
- Thanh ghi nào hàm được phép thay đổi?
- Stack phải căn chỉnh thế nào?
- Caller và callee phối hợp địa chỉ trả về ra sao?

Ví dụ, theo System V AMD64 ABI thường dùng trên Linux x86-64:

- Sáu đối số nguyên hoặc con trỏ đầu tiên thường được truyền qua RDI, RSI, RDX, RCX, R8, R9.
- Giá trị nguyên trả về phù hợp thường nằm trong RAX.
- Một số thanh ghi như RBX, RBP, R12–R15 là callee-saved.
- Các thanh ghi như RAX, RCX, RDX, RSI, RDI, R8–R11 là caller-saved.
- Stack có yêu cầu căn chỉnh theo ABI tại ranh giới gọi hàm.

Đây là quy ước của một ABI cụ thể, không phải quy tắc chung của mọi CPU x86-64. Windows x64 ABI dùng quy tắc truyền tham số và vùng shadow space khác.

### 5.1. Caller-saved và callee-saved

- **Caller-saved:** nếu caller còn cần giá trị trong thanh ghi sau lời gọi, caller phải lưu giá trị đó trước khi gọi.
- **Callee-saved:** nếu callee sử dụng thanh ghi thuộc nhóm này, callee phải khôi phục giá trị ban đầu trước khi trả về.

Quy ước giúp hai hàm được biên dịch độc lập vẫn phối hợp mà không vô tình làm hỏng trạng thái của nhau. Nếu một phía tuân thủ ABI khác, tham số có thể bị đọc nhầm hoặc thanh ghi cần bảo toàn có thể bị ghi đè.

## 6. ABI còn quy định cách bố trí dữ liệu

ABI không chỉ là quy tắc gọi hàm. Nó còn quyết định cách dữ liệu được biểu diễn trong bộ nhớ.

Ví dụ:

~~~c
#include <stdint.h>

struct Record {
    uint8_t  kind;
    uint32_t length;
    uint16_t flags;
};
~~~

Compiler có thể thêm padding giữa các trường để thỏa mãn yêu cầu căn chỉnh. Vì vậy, tổng kích thước struct Record không nhất thiết bằng tổng kích thước các trường cộng lại.

Hai chương trình cần cùng quy ước layout khi chia sẻ struct qua:

- Thư viện động.
- Bộ nhớ dùng chung.
- Tệp nhị phân có cấu trúc cố định.
- Giao tiếp giữa các thành phần native được biên dịch riêng.

Không nên mặc định sizeof(struct) giống nhau giữa mọi compiler, kiến trúc và ABI. Khi dữ liệu cần ổn định qua nền tảng hoặc qua thời gian, nên định nghĩa định dạng serialization rõ ràng thay vì ghi thẳng layout struct vào tệp hay gửi nguyên byte của struct qua mạng.

### 6.1. C và C++ name mangling

C++ cho phép nhiều hàm cùng tên nhưng khác danh sách tham số (overloading). Compiler thường mã hóa tên hàm cùng thông tin kiểu vào symbol name, gọi là **name mangling**, để linker phân biệt các hàm.

Từ khóa extern "C" yêu cầu dùng linkage theo quy ước C cho khai báo tương ứng, thường giúp symbol có tên phù hợp để liên kết với mã C:

~~~cpp
extern "C" int calculate(int value);
~~~

Tuy nhiên, extern "C" không tự bảo đảm ABI tương thích giữa mọi compiler, hệ điều hành hoặc kiến trúc. Quy tắc kiểu dữ liệu, layout struct, calling convention và runtime vẫn phải tương thích.

## 7. Cùng ISA nhưng khác ABI vẫn có thể không tương thích nhị phân

Một máy x86-64 có thể chạy hệ điều hành Linux hoặc Windows. Cả hai dùng ISA x86-64, nhưng chương trình native thường được xây dựng theo ABI, định dạng executable, thư viện hệ thống và system-call interface của hệ điều hành tương ứng.

Ví dụ:

- Chương trình Linux x86-64 thường dùng ELF và ABI System V AMD64.
- Chương trình Windows x64 thường dùng định dạng PE/COFF và Windows x64 calling convention.
- Các thư viện hệ thống và quy tắc system call cũng khác.

Vì vậy, cùng ISA không đồng nghĩa một binary có thể chạy nguyên trạng trên mọi hệ điều hành. Cần đúng ABI, định dạng tệp, runtime và dịch vụ hệ điều hành; lớp tương thích hoặc máy ảo có thể cung cấp một môi trường thay thế.

## 8. System call ABI: ranh giới giữa user mode và kernel mode

Ứng dụng thường gọi API của thư viện hoặc hệ điều hành. Với một số thao tác, thư viện chuyển yêu cầu xuống kernel thông qua **system call**.

Cần phân biệt ba thứ:

1. **API:** giao diện mà mã ứng dụng gọi, ví dụ read() trong POSIX.
2. **Library wrapper:** hàm thư viện thực hiện kiểm tra/thích nghi và chuẩn bị tham số.
3. **System-call ABI:** quy tắc truyền số hiệu system call, tham số và nhận kết quả khi chuyển vào kernel.

Trên Linux x86-64, lệnh syscall dùng quy ước thanh ghi riêng cho số hiệu system call và các đối số. Đây là system-call ABI của nền tảng đó, không phải calling convention thông thường của hàm C. Các kiến trúc khác có lệnh chuyển kernel và quy tắc thanh ghi riêng.

Không phải mọi API đều tương ứng đúng một system call. Thư viện có thể xử lý một phần trong user space, gọi nhiều system call, dùng cơ chế như vDSO hoặc thực hiện tối ưu theo nền tảng.

## 9. API: giao diện mà chương trình sử dụng

**Application Programming Interface (API)** mô tả những thao tác mà một thành phần cung cấp cho thành phần khác. API có thể là:

- API của thư viện, như hàm trong C standard library.
- API hệ điều hành, như POSIX.
- API của framework, như giao diện runtime.
- API của dịch vụ mạng, như endpoint HTTP.
- API nội bộ giữa các module trong cùng ứng dụng.

Một API tốt không chỉ liệt kê tên hàm và kiểu tham số. Nó cần xác định ngữ nghĩa sử dụng.

Một hợp đồng API thường mô tả:

- Tên thao tác, tham số, kiểu dữ liệu và giá trị trả về.
- Điều kiện đầu vào hợp lệ.
- Tác dụng phụ và trạng thái bị thay đổi.
- Quy tắc lỗi và cách lấy mã lỗi.
- Quyền sở hữu dữ liệu, vòng đời buffer và quy tắc giải phóng.
- Hành vi khi gọi đồng thời hoặc từ nhiều luồng.
- Timeout, retry và giới hạn tài nguyên.
- Tương thích giữa các phiên bản.

Nếu tài liệu chỉ ghi send(data) mà không nói dữ liệu được sao chép hay giữ tham chiếu, caller có thể giải phóng buffer quá sớm hoặc giữ bộ nhớ lâu hơn cần thiết.

## 10. Ví dụ API POSIX: read()

Một API quen thuộc trên hệ Unix-like là read():

~~~c
#include <unistd.h>
#include <errno.h>
#include <stdio.h>

ssize_t n = read(fd, buffer, capacity);

if (n > 0) {
    // Có n byte được đọc.
} else if (n == 0) {
    // EOF: không còn byte để đọc tại thời điểm này.
} else {
    // Lỗi; errno mô tả nguyên nhân.
    perror("read");
}
~~~

Hợp đồng của read() có một số điểm quan trọng:

- Hàm cố đọc tối đa capacity byte từ file descriptor.
- Giá trị trả về dương cho biết số byte thực tế đã đọc; có thể ít hơn số byte yêu cầu.
- Khi capacity lớn hơn 0, giá trị 0 thường biểu thị EOF đối với file hoặc stream.
- Giá trị -1 biểu thị lỗi; errno cung cấp thông tin lỗi.
- Một số tình huống có thể trả EINTR; chương trình cần xử lý theo yêu cầu của ứng dụng.
- Với socket hoặc pipe, một lần đọc không nhất thiết tương ứng một message của giao thức ứng dụng.

Đây là ví dụ cho thấy hợp đồng API chứa cả hành vi thành công lẫn trường hợp biên. Chỉ biết chữ ký hàm là chưa đủ để sử dụng đúng.

## 11. API và giao thức khác nhau thế nào?

API mô tả thao tác mà người dùng của thành phần muốn thực hiện. Giao thức mô tả cách các peer trao đổi dữ liệu để thực hiện hoặc phối hợp những thao tác đó.

Ví dụ, một API thanh toán có thể cung cấp thao tác:

~~~text
createPayment(account, amount, currency)
~~~

Khi thao tác được thực hiện qua mạng, client và server cần thống nhất giao thức:

- Request được mã hóa thành message nào?
- Trường tài khoản, số tiền và tiền tệ được biểu diễn ra sao?
- Dùng phương thức và đường dẫn nào?
- Server trả status và response body nào?
- Xác thực, timeout, retry và idempotency được xử lý thế nào?

Một API mạng thường được triển khai trên một hoặc nhiều giao thức. API REST có thể dùng HTTP; API RPC có thể dùng gRPC trên HTTP/2; các hệ thống khác có thể dùng giao thức nhị phân riêng.

Ranh giới giữa API và protocol không phải lúc nào cũng tuyệt đối: tài liệu API mạng thường đồng thời mô tả endpoint và một phần định dạng wire. Điều cần phân biệt là góc nhìn của người gọi thao tác với quy tắc trao đổi byte giữa các peer.

## 12. Giao thức quy định message và trạng thái trao đổi

Một giao thức mạng thường cần mô tả:

- **Framing:** cách xác định điểm bắt đầu và kết thúc message.
- **Encoding:** cách biểu diễn số, chuỗi, trường tùy chọn và dữ liệu nhị phân.
- **Message types:** loại request, response, acknowledgment hoặc control message.
- **State machine:** thông điệp nào hợp lệ ở từng trạng thái kết nối.
- **Ordering:** thứ tự message hoặc sequence number cần tuân thủ.
- **Error handling:** mã lỗi, retry, đóng kết nối và phục hồi.
- **Timeout/liveness:** thời gian chờ và cách phát hiện peer không còn hoạt động.
- **Security:** xác thực, toàn vẹn, bí mật và chống replay nếu cần.
- **Versioning:** cách thương lượng hoặc tương thích phiên bản.

TCP cung cấp một byte stream có thứ tự, nhưng không bảo toàn ranh giới message của ứng dụng. Nếu ứng dụng gửi hai message liên tiếp, bên nhận có thể nhận chúng trong một lần đọc hoặc nhiều lần đọc. Giao thức ứng dụng phải định nghĩa framing, chẳng hạn length prefix, delimiter hoặc định dạng frame riêng.

## 13. Ví dụ HTTP: API ở trên, protocol ở dưới

Một client có thể gọi API cấp cao như:

~~~text
client.get("/v1/users/42")
~~~

Thư viện HTTP chuyển yêu cầu thành các byte tuân thủ HTTP. Ở mức khái niệm, HTTP/1.1 request có thể trông như sau:

~~~http
GET /v1/users/42 HTTP/1.1
Host: example.test
Accept: application/json
~~~

Server trả response theo quy tắc HTTP, ví dụ có status code, header và body. Body có thể chứa JSON:

~~~json
{
  "id": 42,
  "name": "Lan"
}
~~~

API client có thể trả về một object User cho mã ứng dụng, trong khi giao thức trên mạng dùng byte, header và body. API abstraction giúp ứng dụng không phải tự ghép từng byte HTTP, nhưng người thiết kế vẫn phải hiểu timeout, status, retry, body size và cách xử lý lỗi.

## 14. Một thao tác đi qua nhiều hợp đồng như thế nào?

Xét chương trình gửi request HTTP đến máy chủ.

1. Mã ứng dụng gọi API của HTTP client, ví dụ client.get(url).
2. API quy định tham số, kiểu response, exception và timeout.
3. Compiler tạo lời gọi hàm tuân thủ ABI của thư viện được liên kết.
4. Thư viện tạo request bytes theo HTTP protocol.
5. Thư viện gọi socket API như send() hoặc API async tương ứng.
6. Library wrapper có thể chuyển thao tác xuống kernel qua system-call ABI.
7. Kernel dùng các cơ chế theo ISA để thực thi lệnh, quản lý bộ nhớ, lập lịch và điều khiển network stack.
8. Network stack đóng gói dữ liệu qua TCP/IP và thiết bị mạng gửi frame.
9. Máy chủ nhận byte, phân tích giao thức và gọi API xử lý tương ứng ở phía server.
10. Response đi ngược lại qua các lớp; client chuyển kết quả giao thức thành kiểu dữ liệu API.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant API as HTTP client API
    participant Lib as Thư viện / ABI
    participant Kernel as Kernel / system call
    participant Net as TCP/IP và NIC
    participant Peer as Máy chủ từ xa

    App->>API: get(url)
    API->>Lib: Gọi hàm theo ABI
    Lib->>Lib: Tạo HTTP request bytes
    Lib->>Kernel: Socket API / system call
    Kernel->>Net: Đưa dữ liệu vào network stack
    Net->>Peer: Gửi dữ liệu theo giao thức mạng
    Peer-->>Net: HTTP response bytes
    Net-->>Kernel: Dữ liệu nhận
    Kernel-->>Lib: Kết quả đọc socket
    Lib-->>API: Parse response
    API-->>App: Object / response / error
~~~

ISA không phải một tầng mạng hay API ứng dụng. Nó là hợp đồng nền tảng để CPU thực thi mã ở các bước cục bộ; protocol là hợp đồng trao đổi giữa hai peer. Ví dụ này cho thấy một thao tác cấp cao có thể đi qua nhiều giao diện khác nhau.

## 15. Hợp đồng không chỉ là định dạng: ngữ nghĩa và vòng đời

Một giao diện có thể có định dạng hoàn toàn hợp lệ nhưng vẫn bị dùng sai nếu hai bên hiểu khác nhau về ngữ nghĩa.

Các câu hỏi cần được trả lời trong hợp đồng:

| Khía cạnh | Câu hỏi cần làm rõ |
|---|---|
| Đầu vào | Giá trị nào hợp lệ? Có giới hạn kích thước không? |
| Đầu ra | Kết quả biểu diễn điều gì? Có thể thiếu một phần không? |
| Lỗi | Lỗi được trả qua mã, exception hay response? Có thể retry không? |
| Quyền sở hữu | Ai cấp phát và ai giải phóng buffer? |
| Thời gian | Timeout được tính từ lúc nào? |
| Đồng thời | Có thể gọi song song không? Thứ tự có được bảo đảm không? |
| Tính lặp | Gửi lại cùng request có tạo tác dụng phụ lần nữa không? |
| Bảo mật | Ai được phép gọi? Dữ liệu có được xác thực và bảo vệ không? |
| Tài nguyên | Có quota, rate limit hoặc giới hạn số kết nối không? |

Ví dụ, một API transfer(amount) có thể nhận đúng kiểu số nhưng hợp đồng vẫn thiếu nếu không quy định đơn vị tiền tệ, làm tròn, giới hạn, tính idempotent và hành vi khi timeout.

## 16. Tương thích nguồn, tương thích nhị phân và tương thích giao thức

“Tương thích” cần được nói rõ đang xét ở lớp nào.

| Loại tương thích | Ý nghĩa | Ví dụ thay đổi có thể phá vỡ |
|---|---|---|
| Source compatibility | Mã nguồn cũ vẫn biên dịch với API mới | Xóa hàm, đổi tên, đổi kiểu tham số |
| Semantic/API compatibility | Mã cũ vẫn có hành vi mà hợp đồng hứa hẹn | Thay đổi ý nghĩa mặc định hoặc cách báo lỗi |
| ABI compatibility | Binary cũ vẫn gọi được thư viện mới đúng quy ước | Đổi calling convention hoặc layout struct công khai |
| Protocol compatibility | Peer phiên bản cũ và mới vẫn trao đổi được | Đổi framing hoặc diễn giải trường theo cách không tương thích |

Một thay đổi có thể giữ source compatibility nhưng phá ABI. Ví dụ, header vẫn giữ tên hàm nhưng thay layout của struct được truyền qua ranh giới thư viện. Chương trình có thể biên dịch nhưng binary cũ vẫn đọc sai dữ liệu.

Tương tự, server có thể giữ endpoint nhưng thay ý nghĩa một trường JSON; client cũ vẫn gửi request được nhưng nhận hành vi khác. Vì vậy, kiểm tra tương thích phải xem cả cú pháp và ngữ nghĩa.

## 17. Phiên bản hóa và tiến hóa hợp đồng

Phần mềm thường phát triển trong khi nhiều thành phần không được nâng cấp cùng lúc. Hợp đồng cần có chiến lược tiến hóa.

Một số cách thường dùng:

- Thêm trường tùy chọn với giá trị mặc định được quy định rõ.
- Giữ nguyên ý nghĩa của trường cũ.
- Không tái sử dụng số hiệu hoặc tên trường đã dành riêng.
- Quy định cách xử lý trường không nhận diện được.
- Có version hoặc capability negotiation khi cần.
- Duy trì thời gian chuyển tiếp và chính sách ngừng hỗ trợ.
- Kiểm thử client cũ với server mới và ngược lại.

Không phải giao thức nào cũng nên bỏ qua trường lạ. Một số định dạng cho phép bỏ qua extension không quan trọng; trường điều khiển hoặc trường ảnh hưởng đến bảo mật có thể phải bị từ chối nếu không hiểu. Hành vi cần được quy định trong protocol.

Semantic versioning có thể giúp diễn đạt mức thay đổi của API thư viện, nhưng không tự bảo đảm ABI hay protocol tương thích. Phải có chính sách tương thích cụ thể cho từng lớp.

## 18. Các lỗi thường gặp tại ranh giới giao diện

- **Nhầm ISA với ABI:** CPU hỗ trợ cùng ISA nhưng binary vẫn có thể không tương thích do ABI và hệ điều hành khác nhau.
- **Nhầm API với ABI:** API mô tả cách sử dụng ở mức lập trình; ABI mô tả cách các binary phối hợp.
- **Nhầm API mạng với protocol:** một API client có thể che giấu chi tiết wire, nhưng hai peer vẫn phải tuân thủ protocol.
- **Giả định struct có layout giống nhau:** padding, alignment, kích thước kiểu và endianness có thể khác.
- **Giả định một lần read() nhận đủ message:** TCP là byte stream; cần framing và vòng lặp đọc.
- **Bỏ qua giá trị trả về và lỗi:** thao tác có thể hoàn tất một phần hoặc thất bại.
- **Thay đổi ý nghĩa mà không đổi version:** peer cũ có thể hiểu sai message dù parse thành công.
- **Giữ buffer quá ngắn hoặc giải phóng quá sớm:** thành phần khác có thể còn tham chiếu dữ liệu.
- **Dựa vào chi tiết vi kiến trúc:** tối ưu dựa trên giả định không được ISA bảo đảm có thể hỏng trên CPU khác.
- **Cho rằng giao diện hợp lệ đồng nghĩa thao tác được phép:** xác thực và kiểm tra quyền vẫn phải được thực hiện.

## 19. Kiểm tra và quan sát các hợp đồng

Có thể dùng các công cụ khác nhau để xem từng lớp trên Linux:

| Công cụ | Dùng để quan sát |
|---|---|
| objdump -d program | Lệnh máy và cách compiler tạo mã |
| readelf -h -l -s program | ELF header, segment và symbol |
| nm -D library.so | Symbol được export từ thư viện động |
| ldd program | Các thư viện động mà executable phụ thuộc (chỉ dùng với binary tin cậy) |
| strace -f ./program | System call và kết quả trả về |
| curl -v URL | Request/response ở mức HTTP |
| tcpdump hoặc Wireshark | Gói tin và luồng giao thức trên mạng |

Các công cụ này trả lời những câu hỏi khác nhau:

- Nếu chương trình không khởi động do symbol thiếu, hãy kiểm tra định dạng binary, dynamic linker và ABI.
- Nếu hàm nhận sai tham số, hãy kiểm tra calling convention và kiểu dữ liệu qua ranh giới ABI.
- Nếu API trả lỗi, hãy xem hợp đồng API và mã lỗi.
- Nếu hai dịch vụ không giao tiếp được, hãy kiểm tra DNS, kết nối, framing, version và protocol state.
- Nếu message hợp lệ nhưng bị từ chối, hãy kiểm tra xác thực, quyền và quy tắc nghiệp vụ.

Không nên suy luận lỗi ở một lớp chỉ từ triệu chứng ở lớp khác. Ví dụ, HTTP 500 không chứng minh TCP bị lỗi; một lỗi undefined symbol thường liên quan liên kết binary chứ không phải ISA của CPU.

## 20. Quy trình thiết kế một giao diện bền vững

Khi thiết kế một thư viện, module hoặc dịch vụ, có thể đi theo quy trình:

1. Xác định hai thành phần và ranh giới mà chúng cần giao tiếp.
2. Xác định lớp hợp đồng: ISA, ABI, API hay protocol.
3. Mô tả dữ liệu, kiểu, encoding, giới hạn và thứ tự.
4. Mô tả hành vi thành công, lỗi, timeout và trạng thái biên.
5. Quy định quyền sở hữu tài nguyên, vòng đời buffer và tính an toàn khi gọi đồng thời.
6. Xác định yêu cầu bảo mật và kiểm tra đầu vào.
7. Định nghĩa chính sách versioning và tương thích.
8. Cung cấp tài liệu, ví dụ và mã kiểm thử hợp đồng.
9. Kiểm thử giữa các phiên bản, compiler, hệ điều hành hoặc peer liên quan.
10. Theo dõi lỗi tại đúng ranh giới bằng log, trace và công cụ quan sát phù hợp.

Với ABI công khai, cần đặc biệt thận trọng khi thay đổi layout hoặc calling convention vì các binary đã phát hành có thể tiếp tục tồn tại lâu dài. Với protocol mạng, cần tính đến việc client và server được triển khai theo nhịp khác nhau.

## 21. Ghi nhớ

- ISA quy định lệnh máy và trạng thái kiến trúc mà phần mềm dùng để điều khiển CPU.
- Vi kiến trúc là cách CPU hiện thực ISA; nhiều CPU khác nhau có thể cùng thực hiện một ISA.
- ABI quy định cách các binary phối hợp: calling convention, thanh ghi, stack, data layout, symbol và liên kết.
- Cùng ISA không bảo đảm binary tương thích nếu ABI, định dạng executable hoặc môi trường hệ điều hành khác nhau.
- API mô tả thao tác mà thư viện, hệ điều hành hoặc dịch vụ cung cấp, cùng ngữ nghĩa và cách xử lý lỗi.
- Protocol quy định cách các peer trao đổi message, framing, encoding, state, ordering và lỗi.
- Một thao tác cấp cao có thể đi qua API, ABI, system-call ABI, ISA và nhiều protocol ở các lớp khác nhau.
- Hợp đồng phải mô tả cả dữ liệu, ngữ nghĩa, quyền sở hữu, timeout, đồng thời và bảo mật.
- Tương thích nguồn, ABI và protocol là các khái niệm riêng; thay đổi an toàn ở một lớp vẫn có thể phá vỡ lớp khác.
- Thiết kế giao diện bền vững cần versioning, kiểm thử hợp đồng và quan sát đúng ranh giới.

