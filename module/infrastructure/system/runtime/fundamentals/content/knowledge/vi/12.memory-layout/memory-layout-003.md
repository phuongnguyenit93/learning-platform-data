# Địa chỉ, phạm vi hợp lệ và quyền truy cập vùng nhớ

Khi một chương trình đọc hoặc ghi dữ liệu, nó cần xác định **địa chỉ** của vùng nhớ cần truy cập. Nhưng có một địa chỉ không đồng nghĩa với việc chương trình được phép sử dụng nó. Vùng nhớ có thể chưa được ánh xạ, nằm ngoài phạm vi đối tượng, đã hết vòng đời, chỉ cho phép đọc, hoặc thuộc vùng mà tiến trình hiện tại không có quyền truy cập.

Hiểu cách bố trí bộ nhớ và các giới hạn truy cập giúp giải thích những lỗi như truy cập địa chỉ không hợp lệ, đọc/ghi vượt phạm vi, ghi vào vùng chỉ đọc, thực thi dữ liệu như mã lệnh hoặc truy cập bộ nhớ của tiến trình khác.

Bài học thuộc chương **Bố trí bộ nhớ** của module **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Các ví dụ tập trung vào hệ thống có địa chỉ ảo và hệ điều hành đa dụng; cuối bài có đề cập môi trường nhúng hoặc hệ thống không có MMU.

## 1. Địa chỉ bộ nhớ là gì?

**Địa chỉ (memory address)** là giá trị dùng để xác định một vị trí trong không gian địa chỉ mà bộ xử lý hoặc môi trường thực thi có thể tham chiếu. Một thao tác đọc/ghi thường cần địa chỉ bắt đầu và kích thước dữ liệu cần truy cập.

Ví dụ khái niệm:

~~~text
Đọc 4 byte bắt đầu tại địa chỉ A
Ghi 8 byte bắt đầu tại địa chỉ B
~~~

Địa chỉ là cách xác định vị trí, không tự mô tả:

- Vị trí đó có đang được ánh xạ vào bộ nhớ hay không.
- Vùng đó có thuộc tiến trình hiện tại hay không.
- Vùng đó có còn tồn tại trong vòng đời của dữ liệu hay không.
- Thao tác đang định làm là đọc, ghi hay thực thi.
- Kích thước truy cập có nằm trọn trong phạm vi hợp lệ hay không.

Vì vậy, cần phân biệt **địa chỉ có thể biểu diễn được** với **địa chỉ được phép truy cập trong ngữ cảnh cụ thể**.

## 2. Địa chỉ ảo và địa chỉ vật lý

Trên nhiều hệ thống hiện đại, chương trình thông thường làm việc với **địa chỉ ảo (virtual address)**. Phần cứng quản lý bộ nhớ, thường thông qua MMU và bảng trang do hệ điều hành thiết lập, chuyển địa chỉ ảo thành địa chỉ vật lý hoặc xác định rằng truy cập không hợp lệ.

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Virtual address** | Địa chỉ trong không gian địa chỉ mà tiến trình hoặc ngữ cảnh thực thi nhìn thấy. |
| **Physical address** | Địa chỉ vị trí trong bộ nhớ vật lý hoặc thiết bị được hệ thống ánh xạ. |
| **Address space** | Tập địa chỉ và các vùng ánh xạ mà một tiến trình/ngữ cảnh có thể tham chiếu. |
| **Address translation** | Quá trình ánh xạ địa chỉ ảo sang địa chỉ vật lý hoặc xác định truy cập không hợp lệ. |

Hai tiến trình có thể cùng sử dụng một giá trị địa chỉ ảo nhưng ánh xạ tới các vùng vật lý khác nhau. Điều này giúp mỗi tiến trình có không gian địa chỉ riêng và hạn chế việc một tiến trình vô tình truy cập dữ liệu của tiến trình khác.

~~~mermaid
flowchart LR
    A["Tiến trình A<br/>địa chỉ ảo 0x1000"] --> TA["Bảng trang / MMU"]
    B["Tiến trình B<br/>địa chỉ ảo 0x1000"] --> TB["Bảng trang / MMU"]
    TA --> PA["Khung trang vật lý X"]
    TB --> PB["Khung trang vật lý Y"]
~~~

Sơ đồ minh họa cùng một giá trị địa chỉ ảo có thể ánh xạ khác nhau theo không gian địa chỉ. Thực tế, ánh xạ có thể thay đổi theo thời gian và một số trang có thể được chia sẻ có chủ đích.

### 2.1. Vì sao cần địa chỉ ảo?

Địa chỉ ảo giúp hệ thống:

- **Cách ly tiến trình:** mỗi tiến trình có thể có không gian địa chỉ riêng.
- **Đơn giản hóa bố trí:** chương trình không cần tự chọn vị trí vật lý của mọi vùng dữ liệu.
- **Quản lý bộ nhớ linh hoạt:** hệ điều hành có thể ánh xạ, bỏ ánh xạ hoặc chuyển trang theo nhu cầu.
- **Chia sẻ có kiểm soát:** nhiều tiến trình có thể cùng ánh xạ một vùng thư viện hoặc vùng chia sẻ.
- **Bảo vệ truy cập:** quyền đọc, ghi, thực thi và mức đặc quyền có thể được kiểm tra khi truy cập.

Địa chỉ ảo không có nghĩa dữ liệu luôn nằm trong RAM vật lý ngay tại thời điểm chương trình dùng nó. Trang có thể được nạp theo nhu cầu, được ánh xạ tới tệp hoặc thiết bị, hoặc tạm thời không có bản sao vật lý thường trú.

### 2.2. Không nên coi địa chỉ ảo là địa chỉ vật lý

Một chương trình ứng dụng thông thường không được phép tự lấy một địa chỉ ảo rồi xem nó như địa chỉ RAM vật lý. Cơ chế ánh xạ do hệ thống quản lý; truy cập thiết bị hoặc bộ nhớ vật lý cần giao diện, quyền và cơ chế thích hợp.

Trong hệ thống nhúng hoặc môi trường bare-metal, chương trình có thể làm việc với địa chỉ vật lý trực tiếp hơn, nhưng vẫn phải tuân thủ bản đồ bộ nhớ và quyền truy cập của phần cứng.

## 3. Không gian địa chỉ của tiến trình

Trong hệ điều hành đa dụng, mỗi tiến trình thường có một **không gian địa chỉ ảo**. Các vùng bên trong có thể được dùng cho mã, dữ liệu, stack, heap, thư viện và vùng ánh xạ khác.

Một sơ đồ khái niệm:

~~~mermaid
flowchart TB
    H["Địa chỉ ảo cao"]
    K["Vùng kernel / vùng được bảo vệ<br/>không gian người dùng không truy cập trực tiếp"]
    L["Thư viện dùng chung / vùng ánh xạ"]
    S["Stack của các luồng"]
    G["Vùng trống / vùng chưa ánh xạ"]
    M["Heap / cấp phát động"]
    D["Dữ liệu tĩnh và toàn cục"]
    C["Code / text"]
    B["Địa chỉ ảo thấp"]
    H --- K --- L --- S --- G --- M --- D --- C --- B
~~~

Đây là hình minh họa, không phải bố trí cố định. Thứ tự, hướng tăng/giảm, vùng kernel, vị trí thư viện và khoảng trống phụ thuộc hệ điều hành, kiến trúc, ASLR và cách tiến trình được tạo. Một số vùng có thể không tồn tại trong mọi tiến trình.

### 3.1. Vùng code / text

Vùng code thường chứa chỉ thị máy được ánh xạ để CPU thực thi. Vùng này thường được đặt quyền đọc và thực thi; trong thiết kế an toàn, không nên cho phép ghi tùy tiện vào mã đang thực thi.

Một số hệ thống có thể dùng vùng mã dùng chung giữa nhiều tiến trình. Khi đó, quyền và cách ánh xạ được thiết lập để các tiến trình sử dụng mã theo chính sách của hệ điều hành.

### 3.2. Vùng dữ liệu tĩnh và toàn cục

Vùng dữ liệu tĩnh thường chứa những giá trị có vòng đời gắn với chương trình hoặc mô-đun. Có thể có vùng chứa dữ liệu đã khởi tạo và vùng dành cho dữ liệu ban đầu bằng không. Các chi tiết phụ thuộc định dạng thực thi và toolchain.

Nhiều luồng trong cùng tiến trình có thể truy cập dữ liệu toàn cục. Nếu nhiều luồng cùng thay đổi một giá trị, cần đồng bộ hoặc một quy tắc sở hữu dữ liệu phù hợp.

### 3.3. Heap

Heap là vùng thường được dùng cho cấp phát động. Dữ liệu có thể được tạo trong lúc chương trình chạy và tồn tại lâu hơn một lời gọi hàm cụ thể.

Heap không đồng nghĩa với “mọi bộ nhớ động” ở cấp phần cứng; nó là mô hình quản lý vùng nhớ do allocator/runtime hoặc ứng dụng sử dụng. Một ứng dụng có thể có nhiều arena, pool hoặc vùng cấp phát riêng.

Lỗi thường gặp gồm:

- Truy cập đối tượng sau khi đã giải phóng.
- Giải phóng cùng một vùng nhiều lần.
- Không giải phóng dữ liệu không còn dùng, dẫn tới rò rỉ bộ nhớ.
- Ghi vượt ranh giới vùng cấp phát.
- Dùng con trỏ không còn trỏ tới đối tượng hợp lệ.

### 3.4. Stack của luồng

Mỗi luồng thường có stack riêng để giữ các frame lời gọi hàm, địa chỉ quay về và dữ liệu cục bộ theo quy ước thực thi. Stack có giới hạn dung lượng; đệ quy quá sâu hoặc dùng vùng cục bộ quá lớn có thể làm tràn stack.

Một tiến trình đa luồng vì thế thường có nhiều stack, mỗi stack gắn với một luồng. Các stack này thường nằm trong cùng không gian địa chỉ tiến trình, nhưng nội dung và vòng đời riêng.

### 3.5. Vùng ánh xạ và thư viện

Hệ thống có thể ánh xạ thư viện dùng chung, tệp, bộ đệm chia sẻ hoặc tài nguyên khác vào không gian địa chỉ. Một vùng ánh xạ có thể có cách quản lý và quyền riêng, không nhất thiết là heap hoặc stack.

Ví dụ, vùng ánh xạ một tệp có thể cho phép chương trình truy cập nội dung tệp như dữ liệu trong bộ nhớ; hệ điều hành chịu trách nhiệm về ánh xạ và xử lý trang theo cơ chế nền tảng.

## 4. Trang bộ nhớ và ánh xạ địa chỉ

### 4.1. Page và page frame

Trong hệ thống bộ nhớ ảo phân trang, không gian địa chỉ thường được chia thành các **page (trang ảo)** có kích thước cố định theo nền tảng. Bộ nhớ vật lý được quản lý thành các **page frame (khung trang)** tương ứng.

Bảng trang (*page table*) mô tả cách các trang ảo được ánh xạ, cùng một số thuộc tính và quyền. Kích thước trang phổ biến có thể là vài kilobyte, nhưng con số cụ thể phụ thuộc kiến trúc và cấu hình; một số hệ thống còn hỗ trợ trang lớn.

### 4.2. MMU và TLB

**MMU (Memory Management Unit)** là phần cứng hỗ trợ dịch địa chỉ và kiểm tra một số thuộc tính truy cập. **TLB (Translation Lookaside Buffer)** là bộ nhớ đệm các kết quả dịch địa chỉ để tránh phải tra bảng trang đầy đủ cho mỗi lần truy cập.

Luồng khái quát:

~~~mermaid
flowchart TD
    A["CPU tạo địa chỉ ảo và thao tác đọc/ghi/thực thi"] --> B["Kiểm tra TLB"]
    B --> C{"Có bản dịch hợp lệ?"}
    C -- "Có" --> D["Kiểm tra quyền và truy cập"]
    C -- "Không" --> E["Tra bảng trang"]
    E --> F{"Trang được ánh xạ và quyền phù hợp?"}
    F -- "Có" --> G["Cập nhật TLB"]
    G --> D
    F -- "Không" --> H["Page fault / exception"]
    D --> I["Truy cập dữ liệu hoặc mã"]
~~~

Sơ đồ giản lược. Tùy kiến trúc, một số kiểm tra quyền có thể được thực hiện cùng lúc với dịch địa chỉ; TLB lưu cả thông tin quyền; page fault có thể được xử lý bởi hệ điều hành hoặc dẫn tới lỗi chương trình.

### 4.3. Trang chưa có trong RAM không nhất thiết là lỗi chương trình

Một trang ảo hợp lệ có thể chưa được nạp vào RAM vật lý. Khi truy cập, CPU có thể phát sinh page fault để hệ điều hành:

- Nạp trang từ tệp hoặc vùng lưu trữ.
- Cấp một khung trang mới và khởi tạo nội dung.
- Xử lý copy-on-write.
- Cập nhật ánh xạ và cho phép lệnh được thực hiện lại.

Vì vậy, **page fault không luôn là lỗi nghiêm trọng**. Nó là cơ chế báo rằng truy cập cần được xử lý thêm. Nếu địa chỉ không hợp lệ hoặc quyền không cho phép, hệ điều hành có thể báo lỗi cho tiến trình.

### 4.4. Độ hạt của bảo vệ

Quyền bộ nhớ ở cấp MMU thường được áp dụng theo trang hoặc vùng ánh xạ, trong khi đối tượng của chương trình có thể nhỏ hơn trang rất nhiều.

Ví dụ, hai đối tượng 16 byte có thể nằm trong cùng một trang được phép đọc/ghi. Nếu chương trình ghi vượt từ đối tượng thứ nhất sang đối tượng thứ hai nhưng vẫn nằm trong trang được phép, phần cứng có thể không phát hiện được lỗi ranh giới đối tượng đó.

Do đó, bảo vệ trang của hệ điều hành **không thay thế kiểm tra phạm vi đối tượng** trong ứng dụng hoặc runtime.

## 5. Phạm vi hợp lệ của một vùng nhớ

Khi nói một địa chỉ hợp lệ, cần hỏi **hợp lệ theo lớp nào**. Ít nhất có các lớp sau:

| Lớp kiểm tra | Câu hỏi |
| --- | --- |
| **Biểu diễn địa chỉ** | Giá trị có phải địa chỉ có thể biểu diễn trong chế độ/kiến trúc hiện tại không? |
| **Ánh xạ** | Địa chỉ có thuộc vùng đang được ánh xạ không? |
| **Quyền trang/vùng** | Thao tác đọc, ghi hoặc thực thi có được phép không? |
| **Phạm vi đối tượng** | Toàn bộ byte cần truy cập có nằm trong đối tượng/vùng mà chương trình được phép dùng không? |
| **Vòng đời** | Đối tượng còn tồn tại và chưa bị giải phóng hoặc thu hồi không? |
| **Căn chỉnh và yêu cầu truy cập** | Địa chỉ có đáp ứng yêu cầu alignment và kích thước của thao tác/kiến trúc không? |
| **Đồng bộ và quyền sở hữu** | Truy cập có vi phạm quy tắc chia sẻ, khóa hoặc quyền sở hữu dữ liệu không? |

Một địa chỉ có thể vượt qua kiểm tra ánh xạ nhưng vẫn sai ở lớp phạm vi đối tượng hoặc vòng đời. Ví dụ, con trỏ trỏ tới một vị trí vẫn nằm trong trang heap đã ánh xạ, nhưng đối tượng ban đầu tại vị trí đó đã được giải phóng.

### 5.1. Vùng địa chỉ thường được mô tả bằng khoảng nửa mở

Một quy ước phổ biến biểu diễn vùng bắt đầu tại địa chỉ base và có độ dài size bằng khoảng:

~~~text
[base, end)

end = base + size
~~~

Ký hiệu này có nghĩa:

- Địa chỉ base được tính vào vùng.
- Địa chỉ end là điểm kết thúc, không thuộc vùng.
- Số byte trong vùng là end trừ base.
- Vùng có độ dài bằng không không chứa byte nào.

Khoảng nửa mở giúp tính độ dài và ghép các vùng liền kề dễ hơn. Ví dụ, vùng A là [1000, 1100), vùng B là [1100, 1200); hai vùng liền kề nhưng không chồng lấn.

Đây là quy ước mô tả phổ biến; API thực tế có thể nhận base + size, base + limit hoặc một dạng handle khác.

### 5.2. Truy cập phải nằm trọn trong phạm vi

Nếu thao tác cần đọc hoặc ghi size byte bắt đầu tại address, không đủ để chỉ kiểm tra byte đầu tiên. **Toàn bộ khoảng truy cập** phải nằm trong vùng được phép.

Với vùng hợp lệ [base, end), điều kiện khái niệm:

~~~text
address >= base
address <= end
access_size <= end - address
~~~

Trong đó cần kiểm tra address không vượt end trước khi tính end trừ address. Nếu tính address cộng access_size trước mà phép cộng bị tràn số nguyên, phép kiểm tra có thể cho kết quả sai.

Một cách kiểm tra phạm vi đối tượng theo offset:

~~~text
if offset > object_size:
    reject

if access_size > object_size - offset:
    reject

otherwise:
    access is within the object range
~~~

Ví dụ, một buffer có 100 byte thì offset 96 với thao tác đọc 4 byte nằm trọn trong phạm vi; offset 98 với thao tác đọc 4 byte vượt giới hạn dù byte đầu tiên vẫn nằm bên trong.

Điều kiện này chỉ kiểm tra giới hạn số học. Chương trình còn phải xác minh đối tượng đang sống, quyền thao tác, alignment và các quy tắc khác.

## 6. Quyền truy cập vùng nhớ

Một vùng nhớ có thể được cấp các quyền khác nhau. Ba quyền thường gặp:

| Quyền | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Read (R)** | Được phép đọc dữ liệu. | Đọc hằng số hoặc dữ liệu đầu vào. |
| **Write (W)** | Được phép ghi/thay đổi dữ liệu. | Cập nhật biến hoặc buffer. |
| **Execute (X)** | Được phép thực thi chỉ thị từ vùng đó. | CPU lấy lệnh từ vùng code. |

Các quyền có thể được kết hợp: R, RW, RX hoặc một số cấu hình khác tùy nền tảng. Một vùng chỉ đọc không nên bị ghi; vùng dữ liệu không nhất thiết được phép thực thi.

### 6.1. Quyền phụ thuộc vào thao tác

Địa chỉ có thể hợp lệ cho đọc nhưng không hợp lệ cho ghi. Ví dụ, một vùng chứa dữ liệu hằng có thể được ánh xạ chỉ đọc. Tương tự, dữ liệu trong heap thường được phép đọc/ghi nhưng không nên được thực thi như mã lệnh.

Vì thế câu hỏi “địa chỉ này có hợp lệ không?” chưa đủ. Cần hỏi:

- Truy cập bao nhiêu byte?
- Là đọc, ghi hay thực thi?
- CPU đang ở mức đặc quyền nào?
- Vùng có thuộc không gian địa chỉ hiện tại không?
- Quyền được thiết lập cho vùng đó là gì?

### 6.2. Quyền user và kernel

Nhiều hệ điều hành phân biệt vùng người dùng (*user space*) và vùng kernel (*kernel space*) hoặc các mức đặc quyền tương ứng. Mã ứng dụng thông thường chạy ở mức quyền thấp hơn và không được truy cập tùy ý vào dữ liệu/kernel code.

Khi ứng dụng cần dịch vụ hệ điều hành, nó sử dụng API và cơ chế system call. Kernel thực hiện thao tác có thẩm quyền sau khi kiểm tra tham số, quyền và trạng thái liên quan.

Không nên coi địa chỉ kernel là một địa chỉ ứng dụng có thể dùng trực tiếp. Cách ánh xạ vùng kernel vào không gian địa chỉ, nếu có, không có nghĩa user mode được phép truy cập.

### 6.3. Quy tắc W^X và NX

Một nguyên tắc bảo vệ thường gặp là **W^X (Write XOR Execute)**: một vùng nhớ không nên đồng thời vừa ghi được vừa thực thi được trong cùng trạng thái quyền, nếu mô hình nền tảng hỗ trợ chính sách này.

**NX (No-eXecute)** hoặc bit tương đương cho phép đánh dấu trang không được thực thi. Điều này giúp ngăn dữ liệu tùy ý trong stack/heap trở thành mã lệnh được CPU thực thi.

W^X/NX là lớp giảm rủi ro, không phải bảo đảm chương trình không có lỗi bảo mật. Một ứng dụng vẫn có thể bị khai thác thông qua mã hợp lệ đã có, lỗi logic hoặc những cơ chế thực thi được cấp quyền hợp pháp.

## 7. MMU, page table và quyền theo trang

Một mục bảng trang có thể lưu thông tin về:

- Trang ảo có đang được ánh xạ hay không.
- Khung trang vật lý tương ứng.
- Quyền đọc/ghi/thực thi theo kiến trúc.
- Mức đặc quyền được phép truy cập.
- Trạng thái hiện diện, dirty/accessed hoặc thuộc tính khác.

Chi tiết bit và cách diễn giải phụ thuộc ISA/MMU. Hệ điều hành thiết lập bảng trang và thay đổi quyền khi cần, ví dụ khi nạp thư viện, cấp phát vùng nhớ hoặc thiết lập trang chỉ đọc.

Khi một thao tác vi phạm quyền hoặc không có ánh xạ phù hợp, CPU có thể tạo **page fault** hoặc exception tương đương. Kernel xác định có thể xử lý bằng cách thay đổi ánh xạ hay phải báo lỗi cho tiến trình.

### 7.1. Page fault có thể được xử lý hoặc trở thành lỗi

| Tình huống | Hành vi có thể xảy ra |
| --- | --- |
| Trang hợp lệ nhưng chưa resident | Hệ điều hành nạp/cấp trang rồi cho phép lệnh thử lại. |
| Trang copy-on-write | Hệ điều hành tạo bản sao riêng khi có thao tác ghi, rồi cập nhật ánh xạ. |
| Địa chỉ chưa được ánh xạ | Truy cập thường bị từ chối và có thể dẫn tới lỗi tiến trình. |
| Ghi vào trang chỉ đọc | Có thể tạo fault; nếu không có cơ chế hợp lệ để xử lý, tiến trình nhận lỗi. |
| Thực thi trang NX | Thường bị từ chối và tạo exception/fault. |
| Truy cập vượt ranh giới đối tượng nhưng vẫn trong trang RW | Có thể không tạo page fault; cần kiểm tra phạm vi ở lớp chương trình/runtime. |

Tên lỗi và cách hệ điều hành xử lý khác nhau. Một page fault là sự kiện phần cứng/hệ thống cần xử lý, không phải tự thân một chẩn đoán đầy đủ về nguyên nhân nghiệp vụ.

## 8. Căn chỉnh và kích thước truy cập

Một số kiến trúc hoặc lệnh yêu cầu địa chỉ phải căn chỉnh theo kích thước dữ liệu. Ví dụ, truy cập một giá trị nhiều byte có thể yêu cầu địa chỉ chia hết cho 4 hoặc 8 tùy kiểu và lệnh.

Nếu địa chỉ không đáp ứng yêu cầu:

- Một số CPU cho phép truy cập không căn chỉnh nhưng có thể chậm hơn.
- Một số lệnh hoặc kiến trúc có thể tạo exception.
- Một số môi trường/compiler có quy tắc nghiêm ngặt hơn ở cấp kiểu dữ liệu.

Không nên dựa vào việc một CPU cụ thể chấp nhận truy cập không căn chỉnh để kết luận chương trình portable. Dữ liệu trao đổi giữa các thành phần nên tuân thủ ABI và định dạng dữ liệu quy định rõ alignment.

Ngoài ra, một địa chỉ có thể được ánh xạ và có quyền RW nhưng thao tác vẫn không hợp lệ vì alignment, kiểu truy cập, kích thước hoặc quy tắc đồng bộ.

## 9. Quyền truy cập và vòng đời của đối tượng

Quyền ở cấp trang không bảo đảm đối tượng mà chương trình muốn sử dụng còn sống. Ví dụ:

1. Chương trình cấp phát một buffer 64 byte.
2. Buffer nằm trong trang heap có quyền đọc/ghi.
3. Chương trình giải phóng buffer.
4. Allocator có thể giữ trang heap vẫn được ánh xạ và có quyền RW để tái sử dụng.
5. Con trỏ cũ vẫn chứa một giá trị địa chỉ, nhưng đối tượng ban đầu không còn tồn tại theo hợp đồng của allocator/runtime.

Nếu chương trình tiếp tục dùng con trỏ cũ, đó là **use-after-free**. Truy cập có thể không tạo page fault ngay vì trang vẫn hợp lệ ở cấp MMU; tuy nhiên hành vi chương trình đã vi phạm vòng đời đối tượng và có thể làm hỏng dữ liệu mới được cấp phát tại cùng vị trí.

Các lỗi liên quan:

- **Out-of-bounds access:** truy cập ngoài phạm vi đối tượng hoặc buffer.
- **Use-after-free:** sử dụng đối tượng sau khi vòng đời kết thúc.
- **Double free:** giải phóng cùng vùng nhiều lần.
- **Dangling pointer/reference:** giữ tham chiếu tới đối tượng không còn hợp lệ.
- **Uninitialized read:** đọc dữ liệu chưa được khởi tạo theo yêu cầu.
- **Data race:** truy cập dữ liệu đồng thời thiếu đồng bộ cần thiết.

Đây là lý do phải xem **ánh xạ trang, quyền vùng nhớ, phạm vi đối tượng và vòng đời dữ liệu** như các lớp kiểm tra riêng.

## 10. Phân biệt bảo vệ của hệ điều hành với kiểm tra ở cấp chương trình

| Lớp bảo vệ | Có thể phát hiện/ngăn điều gì? | Không bảo đảm điều gì? |
| --- | --- | --- |
| **MMU / page permissions** | Truy cập trang chưa ánh xạ, ghi trang chỉ đọc, thực thi trang NX hoặc vi phạm đặc quyền. | Không luôn phát hiện truy cập vượt ranh giới object nếu vẫn trong trang hợp lệ. |
| **Allocator / memory manager** | Quản lý cấp phát, giải phóng và một số lỗi vùng nhớ tùy cơ chế. | Không tự ngăn mọi truy cập qua con trỏ cũ hoặc mọi ghi vượt object. |
| **Runtime / bounds checking** | Có thể kiểm tra chỉ số, phạm vi hoặc vòng đời theo mô hình dữ liệu. | Không tự bảo vệ mọi vùng native/ngoài phạm vi runtime nếu không có cơ chế tương ứng. |
| **Compiler instrumentation** | Có thể phát hiện một số truy cập ngoài phạm vi, use-after-free hoặc lỗi bộ nhớ khi chạy. | Không phát hiện mọi lỗi trong mọi đường thực thi; cần cấu hình và hỗ trợ phù hợp. |
| **Logic ứng dụng** | Kiểm tra quyền nghiệp vụ, ownership và tính hợp lệ của thao tác. | Không thay thế cơ chế bảo vệ phần cứng/hệ điều hành. |

Các lớp bổ sung cho nhau. Một chương trình an toàn thường kết hợp kiểm tra ở cấp ứng dụng/runtime, thiết kế ownership rõ ràng, công cụ phát hiện lỗi và bảo vệ bộ nhớ của hệ thống.

## 11. ASLR và vị trí vùng nhớ thay đổi

**Address Space Layout Randomization (ASLR)** là kỹ thuật làm thay đổi vị trí một số vùng trong không gian địa chỉ giữa các lần chạy hoặc theo chính sách hệ thống. Các vùng có thể được bố trí ngẫu nhiên gồm executable, thư viện, stack, heap hoặc vùng ánh xạ.

ASLR làm cho việc dự đoán trước địa chỉ cụ thể khó hơn, từ đó tăng độ khó của một số kiểu khai thác lỗi bộ nhớ.

Điều cần nhớ:

- Chương trình không nên giả định một biến hoặc thư viện luôn nằm ở cùng một địa chỉ tuyệt đối.
- Mã phải dùng cơ chế liên kết/relocation và địa chỉ được môi trường cung cấp.
- ASLR không sửa lỗi out-of-bounds, use-after-free hay lỗi quyền truy cập.
- Mức độ ngẫu nhiên và vùng được áp dụng tùy hệ điều hành, kiến trúc và cấu hình.

Với mã ứng dụng thông thường, hãy dùng con trỏ/handle do runtime và API cấp; không hard-code địa chỉ bộ nhớ của một lần chạy.

## 12. Ánh xạ tệp và vùng nhớ chia sẻ

Một tệp có thể được ánh xạ vào không gian địa chỉ để chương trình đọc hoặc ghi dữ liệu thông qua thao tác bộ nhớ. Cơ chế này thường gọi là **memory-mapped file**.

Vùng ánh xạ có thể:

- Chỉ đọc để truy cập nội dung tệp.
- Đọc/ghi với thay đổi được phản ánh theo cơ chế của hệ thống.
- Được nhiều tiến trình ánh xạ chung để trao đổi dữ liệu.

Việc ánh xạ không đồng nghĩa mọi thay đổi lập tức được ghi bền vững xuống thiết bị. Thời điểm flush, đồng bộ và bảo đảm khi mất điện phụ thuộc API, hệ thống tệp và cấu hình.

Với bộ nhớ chia sẻ, các tiến trình/luồng cần đồng bộ để tránh đọc dữ liệu đang được ghi dở hoặc quan sát trạng thái không nhất quán. Quyền truy cập vùng nhớ chỉ trả lời ai có thể đọc/ghi ở mức hệ thống; nó không tự định nghĩa giao thức đồng bộ.

## 13. Hệ thống không có MMU hoặc môi trường nhúng

Không phải nền tảng nào cũng có bộ nhớ ảo và page table như máy tính đa dụng. Trong hệ nhúng nhỏ hoặc bare-metal:

- CPU có thể truy cập địa chỉ vật lý hoặc vùng thiết bị theo bản đồ bộ nhớ.
- Firmware phải biết vùng RAM, ROM/Flash, thanh ghi thiết bị và vùng dành riêng.
- **MPU (Memory Protection Unit)** nếu có có thể bảo vệ các vùng theo thuộc tính, nhưng thường không thực hiện dịch địa chỉ như MMU.
- Một số thiết bị không có cơ chế bảo vệ bộ nhớ phần cứng; lỗi con trỏ có thể ghi đè vùng dữ liệu hoặc thanh ghi thiết bị.

Do đó, khái niệm địa chỉ hợp lệ vẫn quan trọng, nhưng cơ chế thực thi và bảo vệ khác. Chương trình cần tuân thủ memory map, quyền truy cập thiết bị và giới hạn phần cứng cụ thể.

## 14. Ví dụ: kiểm tra buffer trước khi đọc

Giả sử một chương trình nhận buffer có kích thước 128 byte và cần đọc một trường bắt đầu tại offset do dữ liệu đầu vào cung cấp.

~~~text
function read_field(buffer, buffer_size, offset, field_size):
    if offset > buffer_size:
        return INVALID_RANGE

    if field_size > buffer_size - offset:
        return INVALID_RANGE

    return read_bytes(buffer, offset, field_size)
~~~

Điều kiện thứ hai dùng phép trừ sau khi đã xác minh offset không vượt buffer_size. Cách này tránh phép cộng offset + field_size có thể tràn số nguyên trong một số kiểu số học.

Ví dụ:

| Buffer size | Offset | Field size | Kết quả |
| ---: | ---: | ---: | --- |
| 128 | 0 | 16 | Hợp lệ về phạm vi |
| 128 | 112 | 16 | Hợp lệ về phạm vi |
| 128 | 120 | 16 | Vượt phạm vi |
| 128 | 129 | 1 | Offset ngoài buffer |
| 128 | 128 | 0 | Khoảng rỗng ở điểm cuối; không đọc byte nào |

Kiểm tra này chưa xác minh buffer còn sống, có quyền đọc, được căn chỉnh phù hợp hoặc không bị luồng khác thay đổi đồng thời. Nó chỉ xác minh **khoảng byte yêu cầu nằm trong giới hạn số học đã khai báo**.

## 15. Ví dụ: một địa chỉ được ánh xạ nhưng vẫn không hợp lệ

Giả sử allocator cấp một đối tượng 24 byte trong một trang heap có quyền RW:

~~~text
Trang bộ nhớ:
  được ánh xạ
  quyền đọc/ghi

Đối tượng:
  bắt đầu tại địa chỉ A
  kích thước 24 byte
  phạm vi hợp lệ [A, A + 24)
~~~

Nếu chương trình đọc 4 byte tại A + 20, toàn bộ thao tác nằm trong phạm vi đối tượng. Nếu đọc 8 byte tại A + 20, thao tác vượt qua điểm kết thúc đối tượng.

Trong cả hai trường hợp, địa chỉ có thể vẫn nằm trong cùng một trang RW. Vì vậy phần cứng có thể cho phép truy cập thứ hai dù chương trình đã vi phạm ranh giới đối tượng. Một cơ chế bounds checking hoặc sanitizer phù hợp có thể phát hiện lỗi này.

Ví dụ này cho thấy:

**Trang được phép truy cập không đồng nghĩa mọi đối tượng nằm trong trang đều có thể được truy cập tùy ý.**

## 16. Quy trình chẩn đoán lỗi truy cập bộ nhớ

Khi chương trình báo lỗi truy cập hoặc crash tại một địa chỉ, có thể kiểm tra theo thứ tự:

1. **Xác định thao tác:** lỗi xảy ra khi đọc, ghi hay thực thi?
2. **Xác định địa chỉ và kích thước:** thao tác bắt đầu ở đâu và cần bao nhiêu byte?
3. **Kiểm tra ánh xạ:** vùng đó có thuộc không gian địa chỉ hiện tại và đang được ánh xạ không?
4. **Kiểm tra quyền:** vùng có cho phép thao tác và mức đặc quyền hiện tại không?
5. **Kiểm tra ranh giới đối tượng:** toàn bộ truy cập có nằm trong object/buffer không?
6. **Kiểm tra vòng đời:** đối tượng đã được cấp phát, còn sống và chưa bị giải phóng chưa?
7. **Kiểm tra alignment/kiểu truy cập:** địa chỉ và kích thước có phù hợp với lệnh/ABI không?
8. **Kiểm tra đồng thời:** luồng khác có đang giải phóng hoặc thay đổi vùng đó không?
9. **Kiểm tra nguồn gốc địa chỉ:** địa chỉ có bị cắt cụt, chuyển kiểu sai hoặc dùng sau khi thay đổi ánh xạ không?

| Triệu chứng | Khả năng cần xem xét |
| --- | --- |
| Fault tại địa chỉ gần 0 | Con trỏ null hoặc phép tính địa chỉ sai. |
| Lỗi khi ghi vào vùng chỉ đọc | Quyền mapping không cho phép ghi hoặc vùng được bảo vệ. |
| Lỗi khi thực thi dữ liệu | Trang NX hoặc địa chỉ không phải mã thực thi hợp lệ. |
| Lỗi chỉ xảy ra khi tải lớn | Out-of-bounds, stack overflow, hết bộ nhớ hoặc race condition. |
| Crash sau khi giải phóng đối tượng | Use-after-free hoặc truy cập qua tham chiếu cũ. |
| Dữ liệu hỏng dù không có page fault | Có thể ghi vượt object nhưng vẫn trong trang hợp lệ. |
| Lỗi chỉ xuất hiện ở một kiến trúc | Alignment, kích thước kiểu, memory ordering hoặc giả định địa chỉ không portable. |

Một địa chỉ trong thông báo lỗi thường là manh mối, không phải kết luận. Cần kết hợp stack trace, thông tin vùng nhớ, quyền mapping, dữ liệu đầu vào và thời điểm vòng đời đối tượng.

## 17. Những ngộ nhận thường gặp

**“Địa chỉ có giá trị số hợp lệ thì truy cập được.”** Không. Nó có thể chưa được ánh xạ, không có quyền phù hợp hoặc không thuộc phạm vi đối tượng đang sống.

**“Địa chỉ ảo chính là vị trí RAM vật lý.”** Không trên hệ thống có bộ nhớ ảo. MMU và hệ điều hành quản lý việc ánh xạ.

**“Hai tiến trình có cùng địa chỉ ảo thì đang dùng chung dữ liệu.”** Không nhất thiết. Mỗi tiến trình có thể ánh xạ địa chỉ đó tới vùng vật lý khác nhau.

**“Nếu không có page fault thì truy cập chắc chắn hợp lệ.”** Không. Truy cập vượt ranh giới object nhưng vẫn trong trang RW có thể không bị phần cứng phát hiện.

**“Trang RW nghĩa là có thể thực thi mã tại đó.”** Không. Quyền ghi và quyền thực thi là các thuộc tính khác nhau; trang có thể bị NX.

**“Giải phóng heap làm trang lập tức không được ánh xạ.”** Không. Allocator có thể giữ trang để tái sử dụng. Con trỏ cũ vẫn không còn hợp lệ dù trang vẫn được ánh xạ.

**“Page fault luôn là crash.”** Không. Hệ điều hành có thể xử lý fault hợp lệ như nạp trang hoặc copy-on-write rồi tiếp tục lệnh.

**“MMU bảo vệ mọi ranh giới đối tượng.”** Không. Quyền phần cứng thường áp dụng theo trang/vùng; ranh giới đối tượng cần cơ chế bổ sung.

## 18. Câu hỏi tự kiểm tra

**Tình huống 1.** Hai tiến trình cùng đọc địa chỉ ảo 0x1000. Có thể kết luận chúng đọc cùng một byte vật lý không?

Không. Bảng trang của mỗi tiến trình có thể ánh xạ địa chỉ đó tới các khung trang vật lý khác nhau. Chỉ khi hệ thống thiết lập chia sẻ ánh xạ phù hợp mới có thể cùng truy cập vùng vật lý chung.

**Tình huống 2.** Một vùng nhớ được ánh xạ RW. Chương trình có thể thực thi mã từ vùng đó không?

Không thể kết luận. Quyền ghi không tự bao gồm quyền thực thi. Nếu vùng có NX hoặc không có quyền X, thao tác thực thi sẽ bị từ chối.

**Tình huống 3.** Một buffer 32 byte nằm trong trang heap RW. Chương trình ghi 40 byte bắt đầu từ đầu buffer. Vì sao có thể không xuất hiện page fault?

Vì 8 byte vượt buffer có thể vẫn nằm trong cùng trang được ánh xạ và có quyền ghi. Đây là lỗi phạm vi đối tượng mà bảo vệ trang không nhất thiết phát hiện.

**Tình huống 4.** Sau khi giải phóng một đối tượng, trang chứa nó vẫn còn ánh xạ. Con trỏ cũ có còn hợp lệ không?

Không theo vòng đời đối tượng. Allocator có thể giữ trang để tái sử dụng, nhưng đối tượng ban đầu đã hết hạn; truy cập qua con trỏ cũ là use-after-free.

**Tình huống 5.** Một page fault xảy ra khi lần đầu đọc một trang của tệp đã ánh xạ. Có phải chương trình truy cập sai không?

Không nhất thiết. Hệ điều hành có thể nạp trang từ tệp vào RAM rồi cho phép lệnh tiếp tục. Cần xem kết quả xử lý fault và trạng thái ánh xạ.

## Tổng kết

Địa chỉ xác định vị trí mà chương trình muốn truy cập, nhưng khả năng sử dụng địa chỉ phụ thuộc nhiều lớp: **ánh xạ trong không gian địa chỉ, quyền đọc/ghi/thực thi, phạm vi đối tượng, vòng đời dữ liệu, alignment và quy tắc đồng bộ**. Trên hệ thống có bộ nhớ ảo, địa chỉ mà ứng dụng sử dụng thường là địa chỉ ảo được MMU và hệ điều hành ánh xạ; nó không đồng nhất với địa chỉ vật lý.

Quyền bảo vệ theo trang giúp cách ly và kiểm soát truy cập ở cấp hệ thống, nhưng không phát hiện mọi lỗi ở cấp đối tượng. Một vùng có thể được ánh xạ và có quyền RW trong khi con trỏ vẫn vượt buffer hoặc trỏ tới đối tượng đã giải phóng. Muốn phân tích đúng lỗi bộ nhớ, cần kiểm tra **địa chỉ, kích thước truy cập, quyền, ranh giới và vòng đời** thay vì chỉ nhìn một giá trị con trỏ.
