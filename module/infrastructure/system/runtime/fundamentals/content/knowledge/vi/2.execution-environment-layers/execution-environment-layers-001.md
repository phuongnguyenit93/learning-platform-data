# Chuỗi thực thi từ phần cứng đến hệ điều hành, runtime và ứng dụng

Một chương trình không tự chạy chỉ vì tệp chứa mã của nó tồn tại trên ổ đĩa. Để chương trình làm việc, cần có bộ xử lý thực hiện chỉ thị, bộ nhớ lưu mã và dữ liệu, hệ điều hành quản lý tài nguyên (trong các hệ thống có hệ điều hành), cùng những thành phần hỗ trợ chương trình khi đang chạy. Những thành phần hỗ trợ ấy thường được gọi chung là **runtime** hoặc **môi trường thực thi**.

Bài học này xem runtime như một khái niệm của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình cụ thể. Mục tiêu là hiểu các lớp phối hợp ra sao, yêu cầu nào được lớp nào xử lý, và vì sao một lỗi trong ứng dụng có thể bắt nguồn từ runtime, hệ điều hành hoặc phần cứng.

## 1. Bức tranh tổng thể: bốn lớp và những đường đi giữa chúng

~~~mermaid
flowchart TB
    A["Ứng dụng<br/>Quy tắc nghiệp vụ, xử lý dữ liệu, giao diện"]
    R["Runtime / môi trường hỗ trợ thực thi<br/>Khởi tạo, thư viện, quản lý đối tượng hoặc luồng sự kiện..."]
    O["Hệ điều hành<br/>Tiến trình, bộ nhớ ảo, tệp, mạng, thiết bị, bảo vệ tài nguyên"]
    H["Phần cứng<br/>CPU, RAM, bộ lưu trữ, thiết bị vào/ra"]
    A -->|"Dùng dịch vụ runtime, nếu có"| R
    R -->|"Dùng API hệ điều hành / system call"| O
    A -.->|"Có thể gọi OS trực tiếp"| O
    O -->|"Điều khiển và quản lý thiết bị"| H
~~~

**Đây là sơ đồ trách nhiệm, không phải một đường đi bắt buộc của từng chỉ thị CPU.** CPU thực thi chỉ thị máy của cả ứng dụng, runtime và nhân hệ điều hành. Khi ứng dụng cộng hai số đang có trong thanh ghi, CPU có thể thực hiện trực tiếp ở chế độ người dùng; chương trình không phải gửi phép cộng ấy qua runtime rồi qua hệ điều hành. Chỉ khi cần những dịch vụ như đọc tệp, cấp quyền truy cập thiết bị hoặc truyền dữ liệu qua mạng, đường đi mới có thể chuyển qua API runtime và ranh giới hệ điều hành.

| Lớp | Nhiệm vụ chính | Ví dụ về điều nó cung cấp |
| --- | --- | --- |
| **Phần cứng** | Thực thi chỉ thị máy, lưu bit, trao đổi dữ liệu với thiết bị. | CPU, RAM, bộ nhớ đệm, SSD, card mạng. |
| **Hệ điều hành (OS)** | Phân chia, bảo vệ và điều phối tài nguyên; cung cấp các trừu tượng để nhiều chương trình cùng hoạt động. | Tiến trình, luồng, không gian địa chỉ ảo, hệ thống tệp, socket, quyền truy cập. |
| **Runtime** | Hỗ trợ khởi động và vận hành một loại chương trình hoặc ứng dụng; che giấu một phần chi tiết nền tảng nếu thích hợp. | Thư viện runtime, bộ cấp phát bộ nhớ, bộ lập lịch tác vụ, event loop, trình thông dịch, máy ảo thực thi. |
| **Ứng dụng** | Thực hiện mục đích mà người dùng hoặc hệ thống yêu cầu. | Xử lý đơn hàng, vẽ giao diện, gửi thông báo, tính toán báo cáo. |

Cách phân lớp này giúp suy luận, nhưng các ranh giới **không luôn tương ứng với bốn chương trình độc lập**. Runtime có thể là một phần được biên dịch chung với ứng dụng, một thư viện nạp động, một bộ máy thực thi trong cùng tiến trình hoặc một dịch vụ bên ngoài hỗ trợ vận hành. Có chương trình dùng rất ít runtime; cũng có chương trình phụ thuộc vào runtime lớn. Trong hệ thống nhúng, chương trình có thể chạy trên phần cứng mà không có một hệ điều hành đầy đủ.

## 2. Lớp phần cứng: nơi chỉ thị thực sự được thực hiện

**CPU** thực hiện các chỉ thị thuộc tập lệnh máy (**ISA – Instruction Set Architecture**) mà nó hỗ trợ. Trong chu trình đơn giản hóa, CPU lấy chỉ thị, giải mã, thực hiện và cập nhật trạng thái. Thanh ghi giữ những giá trị đang xử lý; RAM chứa mã và dữ liệu cần truy cập; bộ nhớ đệm giúp giảm chi phí truy cập RAM. Thiết bị lưu trữ giữ chương trình khi chưa chạy, còn thiết bị vào/ra trao đổi dữ liệu với thế giới bên ngoài.

Một tệp chương trình trên SSD chưa phải là một tiến trình đang chạy. Mã cần được đưa vào không gian địa chỉ có thể truy cập, có trạng thái thực thi và được CPU cấp thời gian xử lý. Trên máy tính phổ biến, hệ điều hành và bộ nạp chương trình đảm nhận phần quan trọng của việc này.

Hai điểm cần phân biệt:

- **Tập lệnh máy khác với ngôn ngữ lập trình.** Dù mã nguồn ban đầu là gì, CPU thông thường vẫn thực hiện chỉ thị máy. Trình thông dịch hay máy ảo cũng chính là phần mềm chạy bằng chỉ thị máy trên CPU.
- **Phần cứng không tự hiểu khái niệm nghiệp vụ.** CPU không biết “đơn hàng” hoặc “tệp JSON” là gì; đó là các cấu trúc và quy tắc do phần mềm quy định. Phần cứng thực thi những thao tác thấp hơn để tạo ra kết quả ở cấp cao.

Với hệ thống có cơ chế bảo vệ, CPU còn hỗ trợ các chế độ đặc quyền và cơ chế quản lý địa chỉ bộ nhớ. Hệ điều hành tận dụng các khả năng này để ngăn một ứng dụng tùy tiện sửa bộ nhớ hoặc điều khiển thiết bị của ứng dụng khác.

## 3. Lớp hệ điều hành: tạo điều kiện cho chương trình cùng tồn tại

Hệ điều hành đứng giữa phần mềm đang hoạt động và các tài nguyên máy tính theo nghĩa **quản trị và bảo vệ**, không theo nghĩa mọi lệnh CPU đều phải đi qua nhân hệ điều hành.

Những trách nhiệm quan trọng gồm:

1. **Quản lý tiến trình và luồng.** Một tiến trình là một thực thể thực thi với không gian địa chỉ và tài nguyên riêng; luồng là luồng điều khiển được hệ thống lập lịch trên CPU. Một tiến trình có thể có nhiều luồng.
2. **Quản lý bộ nhớ.** OS thiết lập không gian địa chỉ ảo, ánh xạ tới bộ nhớ vật lý theo cơ chế nền tảng, cấp phát và thu hồi những vùng bộ nhớ ở mức hệ thống, áp dụng quyền đọc/ghi/thực thi.
3. **Cung cấp đầu vào/đầu ra.** OS tổ chức hệ thống tệp, giao tiếp mạng, truy cập thiết bị thông qua driver và các giao diện phù hợp.
4. **Cô lập và phân quyền.** OS kiểm soát danh tính tiến trình, quyền trên tệp/tài nguyên, cơ chế xử lý lỗi và giới hạn tài nguyên.
5. **Điều phối thời gian CPU.** Bộ lập lịch lựa chọn luồng đủ điều kiện chạy; cơ chế ngắt và chuyển ngữ cảnh giúp máy có thể phục vụ nhiều tác vụ.

Khi ứng dụng cần dịch vụ có đặc quyền của hệ điều hành, nó thường sử dụng **API hệ điều hành** thông qua thư viện và, tại ranh giới với nhân OS, có thể thực hiện **system call (lời gọi hệ thống)**. Ví dụ, thao tác “mở tệp” ở cấp ứng dụng có thể đi qua thư viện rồi tới nhân để kiểm tra quyền và truy cập hệ thống tệp.

Cần phân biệt:

- **API** là giao diện lập trình mà phần mềm khác sử dụng; một API có thể do runtime hoặc thư viện cung cấp và tự gọi nhiều API khác.
- **System call** là cơ chế yêu cầu một dịch vụ từ nhân hệ điều hành, với bước chuyển ranh giới bảo vệ tương ứng.
- **ABI (Application Binary Interface)** là các quy ước ở cấp nhị phân, như cách truyền tham số, tổ chức dữ liệu hoặc liên kết mã máy. ABI ảnh hưởng khả năng chạy và kết hợp các thành phần đã biên dịch.

Không phải lời gọi API nào cũng tạo system call. Một thư viện có thể xử lý hoàn toàn trong bộ nhớ của tiến trình; thậm chí lời gọi đọc dữ liệu có thể được phục vụ từ bộ đệm ở lớp trên mà không truy cập thiết bị vào thời điểm đó.

## 4. Runtime là gì, và runtime nằm ở đâu?

Từ “runtime” thường được dùng theo ba nghĩa có liên quan nhưng cần tách bạch:

| Cách dùng | Ý nghĩa | Ví dụ ngắn |
| --- | --- | --- |
| **Thời điểm chạy (run time)** | Giai đoạn chương trình đang thực thi, đối lập với lúc viết mã, biên dịch hoặc đóng gói. | “Lỗi chỉ xuất hiện tại runtime.” |
| **Phần mềm runtime** | Mã hoặc bộ máy hỗ trợ khởi động và duy trì hoạt động của chương trình. | Bộ cấp phát, bộ thu gom bộ nhớ, máy ảo, bộ điều phối tác vụ. |
| **Môi trường thực thi (runtime environment)** | Tập điều kiện và thành phần mà chương trình cần khi chạy. | OS, thư viện phụ thuộc, quyền truy cập, biến môi trường, cấu hình, cơ chế sandbox. |

Trong chủ đề **các lớp môi trường**, runtime chủ yếu chỉ **lớp hỗ trợ và điều kiện cần thiết để một ứng dụng thực thi**. Tùy kiến trúc, nó có thể đảm nhiệm một hoặc nhiều việc sau:

- **Khởi tạo:** chuẩn bị cấu trúc dữ liệu, thư viện, bộ nhớ, điểm bắt đầu, trạng thái dùng chung.
- **Dịch vụ nền:** quản lý vùng nhớ, đối tượng, xử lý lỗi, đồng bộ, lịch tác vụ, I/O bất đồng bộ.
- **Thực thi mã:** thông dịch, chuyển mã trung gian sang mã máy, hoặc quản lý các đơn vị thực thi do nền tảng định nghĩa.
- **Tích hợp nền tảng:** cung cấp API thuận tiện, tương thích hệ điều hành, giao tiếp với thư viện và thiết bị thông qua OS.
- **Vòng đời:** hỗ trợ khởi động, xử lý sự kiện, hủy tài nguyên, kết thúc.

Không có một “runtime chung” duy nhất buộc mọi chương trình phải cài đặt. Nhiều runtime nằm **trong chính tiến trình ứng dụng**, kể cả khi được cung cấp dưới dạng thư viện dùng chung. Một runtime nhỏ có thể được liên kết tĩnh vào tệp thực thi; runtime khác là một tiến trình chủ, bộ máy trong trình duyệt hoặc nền tảng quản lý nhiều tiến trình. Từ “runtime” vì vậy phải được hiểu trong ngữ cảnh.

Đặc biệt, **runtime không đồng nghĩa với hệ điều hành**. OS quản lý những tài nguyên và ranh giới bảo vệ ở cấp hệ thống; runtime thường dùng những tài nguyên đó để đáp ứng nhu cầu của chương trình. Chúng có thể có chức năng na ná nhau ở các cấp khác nhau: OS lập lịch luồng; runtime có thể điều phối tác vụ nhẹ bên trên các luồng ấy.

## 5. Chuỗi từ tệp chương trình đến lúc ứng dụng hoạt động

Để phân biệt các vai trò, hãy xét một ứng dụng thông thường chạy trên hệ điều hành đa nhiệm. Diễn biến thực tế thay đổi theo OS và kiểu đóng gói, nhưng có thể mô tả như sau:

~~~mermaid
flowchart TD
    P["Tệp thực thi / gói chương trình<br/>đang nằm trên bộ lưu trữ"]
    L["Yêu cầu khởi chạy<br/>shell, giao diện, dịch vụ hoặc bộ điều phối"]
    C["OS tạo ngữ cảnh tiến trình<br/>không gian địa chỉ, quyền, tài nguyên"]
    B["Bộ nạp chuẩn bị mã và phụ thuộc<br/>ánh xạ tệp, liên kết thành phần cần thiết"]
    R["Khởi tạo runtime nếu có<br/>thư viện, bộ nhớ, event loop, VM..."]
    A["Khởi tạo ứng dụng<br/>đọc cấu hình, tạo thành phần, nhận công việc"]
    X["Chạy: CPU thực thi chỉ thị; I/O dùng OS khi cần"]
    Z["Kết thúc: dọn dẹp, OS thu hồi tài nguyên"]
    P --> L --> C --> B --> R --> A --> X --> Z
~~~

Sơ đồ là **trình tự khái niệm**. Từng hệ điều hành có thể sắp xếp hoặc gộp bước tạo tiến trình và nạp mã khác nhau. Bộ nạp chương trình có phần thuộc OS và có thể có thành phần nạp động ở không gian người dùng. Nếu runtime đã liên kết sẵn trong chương trình, không có bước “mở ứng dụng runtime” tách biệt.

### 5.1. Trước khi nhấn chạy: máy đã phải có nền tảng hoạt động

Khi bật máy, firmware khởi tạo những phần cần thiết và chuyển quyền điều khiển cho phần mềm khởi động phù hợp; trong hệ thống máy tính thông dụng, hệ điều hành sau đó khởi tạo nhân, driver và dịch vụ. Quá trình **boot** của máy khác với **khởi chạy một ứng dụng** sau khi OS đã hoạt động.

Nguồn chương trình có thể là mã đã biên dịch thành tệp thực thi, mã trung gian, tập lệnh, gói dành cho môi trường chủ hoặc nội dung mà trình duyệt tải về. Các bước xây dựng và đóng gói diễn ra *trước khi chạy*; chúng quyết định thành phần nào cần có tại runtime.

### 5.2. Yêu cầu chạy và tạo ngữ cảnh

Người dùng bấm biểu tượng, dòng lệnh gọi tệp thực thi, OS kích hoạt một dịch vụ, hoặc bộ điều phối triển khai khởi động ứng dụng. OS xác định cơ chế nạp phù hợp, tạo/thiết lập ngữ cảnh tiến trình, không gian địa chỉ, các handle và quyền truy cập cần thiết.

Tiến trình **khác** tệp chương trình: cùng một tệp có thể sinh nhiều tiến trình riêng, với dữ liệu, luồng và quyền truy cập riêng. Chưa thể kết luận ứng dụng đã sẵn sàng chỉ vì tiến trình đã tồn tại.

### 5.3. Nạp mã và phụ thuộc

Bộ nạp đưa hoặc ánh xạ mã và dữ liệu vào không gian địa chỉ; bộ nạp liên kết động giải quyết những thư viện cần ở thời điểm nạp, tùy nền tảng. Một số thành phần khác được nạp muộn khi chương trình yêu cầu.

Việc nạp có thể thất bại nếu tệp không tương thích kiến trúc CPU, định dạng không được OS hỗ trợ, thư viện phụ thuộc thiếu, phiên bản hoặc ABI không khớp, hay quyền truy cập không đủ.

### 5.4. Khởi tạo runtime và ứng dụng

Nếu chương trình sử dụng runtime hỗ trợ, mã khởi tạo chuẩn bị những dịch vụ cần thiết: ví dụ tạo vùng nhớ, cấu hình hệ thống xử lý lỗi, khởi tạo bộ máy thực thi, thiết lập event loop hoặc kết nối đến các API nền tảng. Sau đó, logic khởi động của ứng dụng có thể đọc cấu hình, thiết lập kết nối và đăng ký công việc cần xử lý.

Trình tự và trách nhiệm chính xác phụ thuộc cách ứng dụng được xây dựng. Có runtime khởi động trước mã ứng dụng; có dịch vụ được khởi tạo lười khi gọi lần đầu. Có chương trình bắt đầu chạy gần như trực tiếp từ điểm vào mã máy.

### 5.5. Chạy ổn định, xử lý I/O và kết thúc

Trong khi chạy, CPU thực hiện chỉ thị của luồng đang được OS lập lịch. Runtime có thể xử lý đối tượng, tác vụ hoặc callback; ứng dụng quyết định nghiệp vụ. Khi cần tệp, mạng, thời gian, hoặc tài nguyên được OS quản lý, phần mềm gọi những giao diện tương ứng. OS thực thi kiểm tra và phối hợp thiết bị khi cần.

Khi ứng dụng kết thúc bình thường, nó có thể giải phóng tài nguyên và ghi dữ liệu còn đệm; OS thu hồi tài nguyên tiến trình. Nếu tiến trình bị dừng đột ngột, mã dọn dẹp ở cấp ứng dụng/runtime **có thể không chạy**, dù OS vẫn thường thu hồi bộ nhớ và handle thuộc tiến trình. Vì vậy dữ liệu quan trọng phải được lưu theo cơ chế đáng tin cậy, không chỉ dựa vào bước kết thúc.

## 6. Một yêu cầu thực tế đi qua các lớp thế nào?

Giả sử một dịch vụ nhận yêu cầu qua mạng, tính kết quả từ dữ liệu và gửi phản hồi. Đường đi có thể được đơn giản hóa như sau:

~~~mermaid
sequenceDiagram
    participant N as Thiết bị mạng
    participant O as OS / ngăn xếp mạng
    participant R as Runtime / thư viện I/O
    participant A as Ứng dụng
    N->>O: Khung / gói dữ liệu đến
    O->>R: Dữ liệu sẵn sàng qua socket và API
    R->>A: Giao yêu cầu hoặc phát sự kiện
    A->>A: Kiểm tra dữ liệu, tính kết quả
    A->>R: Yêu cầu gửi phản hồi
    R->>O: Gọi API ghi / gửi dữ liệu
    O->>N: Truyền dữ liệu ra thiết bị
~~~

Trong ví dụ này:

- **Thiết bị mạng** nhận và phát tín hiệu vật lý; bộ xử lý và bộ nhớ thực hiện thao tác cần thiết.
- **OS** dùng driver, ngăn xếp giao thức mạng, socket và cơ chế lập lịch để cung cấp dữ liệu cho tiến trình.
- **Runtime hoặc thư viện I/O** có thể chờ sự kiện, quản lý bộ đệm và chuyển dữ liệu thành đối tượng/yêu cầu thuận tiện cho ứng dụng.
- **Ứng dụng** quyết định ý nghĩa của dữ liệu và nội dung phản hồi.

Đây là **một khả năng triển khai**, không phải giao thức bắt buộc. Một ứng dụng native có thể gọi trực tiếp API socket của OS; runtime khác có thể dùng mô hình đa luồng hoặc xử lý đồng bộ; nhiều lớp có thể được gộp trong cùng tiến trình. Dù vậy, cách phân trách nhiệm vẫn giúp xác định chỗ cần quan sát khi yêu cầu bị chậm hoặc thất bại.

## 7. Cùng một mục đích, nhiều hình thức runtime

Một thuật toán hoặc dịch vụ có thể được tổ chức theo nhiều con đường thực thi:

| Kiểu chương trình | Cách mã được chạy | Runtime / phụ thuộc điển hình |
| --- | --- | --- |
| **Native, liên kết tĩnh** | Tệp chứa mã máy cho kiến trúc đích; OS nạp và CPU thực thi. | Mã hỗ trợ cần thiết có thể đã nằm trong tệp. Vẫn cần môi trường hệ thống phù hợp nếu chương trình dùng dịch vụ OS. |
| **Native, liên kết động** | Mã máy thực thi trên CPU, phụ thuộc vào thư viện được liên kết/nạp động. | Bộ nạp động, thư viện dùng chung, thư viện hỗ trợ chạy. |
| **Chạy qua trình thông dịch** | Một chương trình khác đọc mã/tập lệnh rồi thực hiện các thao tác theo ý nghĩa của nó. | Trình thông dịch và những thư viện nó cung cấp. |
| **Chạy trên máy ảo thực thi hoặc máy thực thi mã trung gian** | Bộ máy nhận một định dạng mã hoặc chỉ thị trừu tượng; có thể thông dịch hoặc biên dịch thành mã máy khi chạy. | VM, bộ quản lý bộ nhớ, thư viện và dịch vụ quản lý vòng đời. |
| **Ứng dụng trong trình duyệt** | Trình duyệt cung cấp bộ máy thực thi và API môi trường; phần xử lý giao diện được trình duyệt phối hợp. | Bộ máy thực thi, DOM/API trình duyệt, cơ chế sandbox; bên dưới vẫn sử dụng dịch vụ OS. |
| **Ứng dụng đóng gói trong container** | Tiến trình ứng dụng chạy với các cơ chế cô lập và phân bổ tài nguyên của nền tảng container. | Runtime của **ứng dụng** có thể nằm trong image; **container runtime** là thành phần khác dùng để thiết lập/chạy container. Các container thông thường dùng chung kernel host. |

**Lưu ý về chữ “máy ảo”:** máy ảo *thực thi chương trình* (ví dụ một bộ máy chạy mã trung gian) khác với máy ảo *hệ thống* do hypervisor quản lý. Máy ảo hệ thống có thể sở hữu hệ điều hành khách riêng; còn bộ máy thực thi chương trình thường hoạt động trên một OS có sẵn. Cả hai đều tạo thêm lớp trừu tượng, nhưng ở phạm vi khác nhau.

**Lưu ý về container:** container không phải một hệ điều hành khách đầy đủ theo mô hình thông thường. Công cụ được gọi là “container runtime” tạo và quản lý môi trường tiến trình bị cô lập; nó không nhất thiết là runtime chịu trách nhiệm thực thi logic ứng dụng. Việc cả hai dùng từ “runtime” không có nghĩa chúng là một.

## 8. Ranh giới thực tế: CPU, bộ nhớ, luồng và API

Một số ranh giới dễ bị nhầm:

| Câu hỏi | Ai thường chịu trách nhiệm? | Điều cần nhớ |
| --- | --- | --- |
| Ai thực hiện phép cộng chỉ thị máy? | **CPU**, theo luồng đang chạy. | OS không xử lý thay từng phép toán ứng dụng. |
| Ai chọn luồng hệ thống nào được chạy? | **Bộ lập lịch OS**, có hỗ trợ của phần cứng. | Runtime có thể lập lịch *tác vụ* của mình trên các luồng được OS quản lý. |
| Ai ngăn tiến trình này truy cập bộ nhớ tiến trình khác? | **OS và cơ chế bảo vệ phần cứng**. | Runtime có thể bổ sung kiểm tra an toàn trong phạm vi tiến trình. |
| Ai tạo một đối tượng nghiệp vụ trong bộ nhớ? | **Ứng dụng**, qua runtime/thư viện hoặc mã trực tiếp. | Runtime có thể quản lý cấp phát hay thu gom; OS quản lý bộ nhớ ở mức thấp hơn. |
| Ai quyết định một tiến trình được mở tệp không? | **OS**, theo quyền và chính sách hệ thống. | Runtime thường chỉ cung cấp API thuận tiện để yêu cầu mở tệp. |
| Ai biết yêu cầu “tính tổng hóa đơn” có nghĩa gì? | **Ứng dụng**. | Các lớp bên dưới chỉ cung cấp phương tiện thực hiện. |

### 8.1. Không gian địa chỉ và vùng nhớ

Một tiến trình thông thường nhìn thấy **không gian địa chỉ ảo** của riêng nó. Trong không gian đó có thể có vùng mã lệnh, dữ liệu tĩnh, stack, heap, thư viện được ánh xạ và các vùng bộ nhớ khác. OS quản lý ánh xạ/bảo vệ ở cấp hệ thống; runtime hoặc thư viện có thể quản lý những vùng cấp phát nhỏ bên trong không gian mà OS cấp hoặc ánh xạ.

Vì thế, hai thông báo “hết bộ nhớ” có thể chỉ đến hai vấn đề khác nhau: runtime không cấp được đối tượng theo giới hạn của nó, hoặc OS không thể đáp ứng yêu cầu tài nguyên do áp lực hệ thống hay chính sách giới hạn. Một địa chỉ ảo cũng **không đồng nghĩa** với một ô RAM vật lý cố định.

### 8.2. Luồng OS và tác vụ runtime

OS thường lập lịch **luồng**. Runtime có thể cung cấp tác vụ, coroutine, fiber hoặc event loop: những đơn vị công việc đó được chuyển thành hoạt động của một hay nhiều luồng OS tùy thiết kế. Một tác vụ đang chờ I/O không nhất thiết chiếm một luồng riêng đang chạy CPU; ngược lại một thao tác chặn trong runtime có thể khiến một luồng OS không tiếp tục xử lý công việc khác.

Hiểu ranh giới này giúp giải thích vì sao cấu hình số luồng, giới hạn kết nối, hàng đợi tác vụ và mức sử dụng CPU không nhất thiết tăng cùng nhau.

### 8.3. Quyền và khả năng truy cập

Runtime có thể cung cấp sandbox hoặc cơ chế phân quyền bổ sung, nhưng quyền truy cập cuối cùng tới tệp, socket hoặc thiết bị vẫn chịu tác động của OS và môi trường triển khai. Một API runtime có tồn tại không bảo đảm chương trình có quyền gọi thành công. Ngược lại, OS cho phép một thao tác cũng không bảo đảm chính sách của runtime hoặc ứng dụng chấp nhận nó.

## 9. Những môi trường làm sơ đồ bốn lớp thay đổi

Sơ đồ phần cứng → OS → runtime → ứng dụng hữu ích cho máy tính phổ biến, nhưng cần điều chỉnh theo bối cảnh:

- **Firmware / bare metal:** phần mềm có thể khởi chạy trực tiếp sau firmware/bootloader và giao tiếp phần cứng; không có OS đa nhiệm hoàn chỉnh. Các thư viện hỗ trợ hoặc vòng lặp chính vẫn có thể đóng vai trò runtime.
- **RTOS (hệ điều hành thời gian thực):** OS vẫn cung cấp lập lịch, đồng bộ, quản lý thiết bị, nhưng ưu tiên các ràng buộc về thời gian đáp ứng và tính dự đoán được.
- **Máy ảo hệ thống:** hypervisor cung cấp tài nguyên phần cứng ảo cho OS khách; bên trong OS khách, chuỗi runtime/ứng dụng vẫn tồn tại.
- **Container:** thêm tầng quản lý và cô lập ở phía triển khai; ứng dụng bên trong vẫn là tiến trình dùng kernel host (trong mô hình container thông thường).
- **Nền tảng được quản lý hoặc serverless:** nhà cung cấp quản lý nhiều chi tiết khởi chạy, cách ly, giới hạn và vòng đời; ứng dụng vẫn cần một môi trường thực thi tương thích.

Do đó, từ “lớp” là cách mô hình hóa **trách nhiệm và giao diện**. Nó không khẳng định mọi hệ thống đều có đúng bốn thành phần hoặc đúng một lớp cho mỗi trách nhiệm.

## 10. Chẩn đoán lỗi theo từng lớp

Giả sử một dịch vụ báo “không mở được tệp cấu hình”. Thông báo ở ứng dụng là điểm quan sát, chưa xác định nguyên nhân. Có thể khảo sát theo thứ tự:

| Lớp | Khả năng gây lỗi | Cách kiểm tra phù hợp |
| --- | --- | --- |
| **Ứng dụng** | Sai đường dẫn, sai tên tệp, chọn nhầm cấu hình theo môi trường. | Kiểm tra giá trị đường dẫn thực tế, cấu hình hiệu lực và logic xử lý lỗi. |
| **Runtime / thư viện** | Quy tắc xử lý đường dẫn, thư mục làm việc hoặc cách đóng gói tài nguyên không như mong đợi. | Xem log ngoại lệ, API được gọi, phiên bản và cách runtime giải quyết tài nguyên. |
| **Hệ điều hành / môi trường triển khai** | Tệp không tồn tại trong không gian tệp của tiến trình, thiếu quyền, giới hạn truy cập hoặc mount sai. | Kiểm tra quyền tiến trình, vị trí tệp, mount, thông báo lỗi từ OS. |
| **Phần cứng / lưu trữ** | Thiết bị lưu trữ hoặc đường truyền I/O lỗi, gây lỗi đọc thực sự. | Kiểm tra log thiết bị/hệ thống, tình trạng lưu trữ và lỗi I/O. |

Đây không phải một phép ánh xạ “một triệu chứng = một lớp”. Một lỗi có thể lan qua nhiều lớp: thiết bị mạng mất gói làm OS báo timeout, runtime chuyển nó thành lỗi I/O, ứng dụng hiển thị “yêu cầu thất bại”.

Khi điều tra, nên thu thập **thông báo gốc**, thời điểm xảy ra, quyền và cấu hình thực tế, mức dùng CPU/RAM, tình trạng I/O và phiên bản phụ thuộc. Việc đo ở nhiều lớp giúp tránh quy mọi lỗi cho ứng dụng chỉ vì ứng dụng là nơi phát hiện cuối cùng.

## 11. Phân biệt một số khái niệm thường gặp

**“Chạy chương trình” và “xây dựng chương trình” khác nhau thế nào?** Xây dựng/biên dịch/đóng gói tạo ra đầu vào cho việc thực thi. Runtime là các thành phần và điều kiện khi chương trình thực sự hoạt động. Một số hệ thống vẫn có thể tạo mã máy hoặc tải mã bổ sung ngay trong khi chạy.

**Ứng dụng có luôn phải “đi qua” runtime mới tới OS?** Không. Một số ứng dụng gọi dịch vụ runtime; một số gọi trực tiếp API OS; nhiều ứng dụng làm cả hai. Nếu runtime được liên kết trong ứng dụng, chúng còn chia sẻ cùng mã máy và không gian địa chỉ.

**Runtime có làm thay công việc của CPU?** Không. Trình thông dịch, bộ máy ảo hay bộ quản lý bộ nhớ là phần mềm; mã của chúng cũng chạy trên CPU. Runtime quyết định *cách diễn giải, điều phối hoặc hỗ trợ* việc thực thi, còn CPU thực hiện chỉ thị máy.

**Tiến trình đã chạy có nghĩa là ứng dụng đã sẵn sàng phục vụ?** Không. Tiến trình có thể đang nạp thư viện, khởi tạo runtime, kết nối dữ liệu hoặc chờ điều kiện khởi động. Kiểm tra “process tồn tại” và “service sẵn sàng” đo hai trạng thái khác nhau.

**Môi trường thực thi có phải dev / test / production không?** Chúng là những **môi trường triển khai** thường có cấu hình và quyền khác nhau. Mỗi môi trường triển khai lại chứa những thành phần thực thi như OS, thư viện/runtime và tài nguyên của chính nó. Hai cách dùng từ “môi trường” liên quan nhưng không đồng nghĩa.

**Tại sao cùng một ứng dụng chạy được ở máy này nhưng lỗi ở máy khác?** Sự tương thích phụ thuộc nhiều điều kiện: kiến trúc CPU, OS, ABI, runtime/thư viện, chính sách bảo mật, cấu hình và tài nguyên. Chỉ sao chép tệp chương trình chưa đủ bảo đảm các điều kiện ấy giống nhau.

## 12. Tự kiểm tra bằng một kịch bản

Một ứng dụng nhận dữ liệu, tạo báo cáo và lưu tệp kết quả:

1. **Trước khi chạy**, chương trình/gói mã đã có trên bộ lưu trữ cùng thông tin về các phụ thuộc cần thiết.
2. **Lúc khởi động**, OS tạo ngữ cảnh tiến trình và phối hợp nạp mã; runtime, nếu được sử dụng, chuẩn bị các dịch vụ hỗ trợ.
3. **Khi tính toán**, CPU thực thi các chỉ thị của ứng dụng và mã thư viện/runtime cần thiết; OS cấp thời gian CPU và giữ ranh giới bảo vệ.
4. **Khi ghi báo cáo**, ứng dụng yêu cầu ghi dữ liệu qua API phù hợp; runtime/thư viện có thể xử lý dữ liệu đệm; OS kiểm tra quyền, quản lý hệ thống tệp và phối hợp thiết bị lưu trữ.
5. **Khi kết thúc**, ứng dụng có thể hoàn tất ghi và đóng tài nguyên; OS thu hồi các tài nguyên tiến trình.

Hãy thử thay đổi lần lượt ba điều kiện: chương trình thiếu một thư viện phụ thuộc, tài khoản tiến trình mất quyền ghi vào thư mục, hoặc ổ đĩa hết dung lượng. Cả ba đều có thể khiến người dùng thấy “không tạo được báo cáo”, nhưng chúng phát sinh ở những cơ chế khác nhau và cần cách xử lý khác nhau.

## 13. Ghi nhớ

Chuỗi **phần cứng → hệ điều hành → runtime → ứng dụng** là bản đồ để hiểu trách nhiệm: phần cứng thực thi chỉ thị; OS quản trị và bảo vệ tài nguyên; runtime hỗ trợ cách chương trình được khởi động, vận hành và tương tác với nền tảng; ứng dụng thực hiện mục đích nghiệp vụ.

Khi áp dụng bản đồ này, luôn nhớ ba nguyên tắc:

1. **Các lớp là khái niệm, không phải đường đi tuần tự của mọi phép tính.** CPU thực thi mã ứng dụng trong chế độ người dùng; OS tham gia rõ rệt ở lập lịch, quản lý tài nguyên và ranh giới đặc quyền.
2. **Runtime thay đổi theo kiến trúc chương trình.** Nó có thể nhỏ, lớn, đóng gói cùng ứng dụng, dùng chung dưới dạng thư viện, hoặc nằm trong môi trường chủ; không bị giới hạn ở một ngôn ngữ lập trình.
3. **Thực thi là sự phối hợp xuyên lớp.** Muốn giải thích hiệu năng, khả năng tương thích hay sự cố, cần xem cả mã ứng dụng, dịch vụ runtime, cơ chế OS và giới hạn phần cứng.
