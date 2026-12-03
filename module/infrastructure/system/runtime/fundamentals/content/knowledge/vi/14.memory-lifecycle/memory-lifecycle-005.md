# Đếm tham chiếu và thời điểm thu hồi dữ liệu

Một đối tượng trong bộ nhớ có thể được nhiều thành phần của chương trình sử dụng. Khi một thành phần không còn cần đối tượng đó, hệ thống phải biết liệu vẫn còn thành phần nào khác đang phụ thuộc vào nó hay không. Nếu thu hồi quá sớm, phần mềm có thể truy cập vùng nhớ đã hết vòng đời; nếu giữ quá lâu, bộ nhớ và tài nguyên không cần thiết tiếp tục bị chiếm dụng.

**Reference counting (đếm tham chiếu)** là một kỹ thuật theo dõi số tham chiếu đang giữ quyền sử dụng một đối tượng. Khi một tham chiếu sở hữu được tạo hoặc được sao chép theo hợp đồng, bộ đếm tăng; khi tham chiếu được giải phóng hoặc hết hiệu lực, bộ đếm giảm. Khi số tham chiếu mạnh còn lại về 0, hệ thống có thể kết luận không còn chủ sở hữu mạnh nào giữ đối tượng và bắt đầu quá trình thu hồi.

Bài học thuộc chương **Vòng đời bộ nhớ** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Reference counting có thể được triển khai trong runtime, thư viện, hệ thống quản lý đối tượng hoặc một giao thức ownership ở cấp ứng dụng. Cách biểu diễn handle, bộ đếm, destructor và cơ chế thu hồi cụ thể tùy nền tảng.

## 1. Vì sao cần biết khi nào dữ liệu không còn được sử dụng?

Khi một vùng nhớ được cấp phát, chương trình cần biết lúc nào có thể tái sử dụng hoặc trả vùng đó về allocator. Việc xác định thời điểm này là bài toán **lifetime management (quản lý vòng đời)**.

Có hai sai lệch thường gặp:

- **Thu hồi quá sớm:** một thành phần vẫn giữ tham chiếu nhưng vùng nhớ đã được giải phóng. Lần truy cập sau có thể gây lỗi hoặc làm hỏng dữ liệu khác.
- **Thu hồi quá muộn:** không còn thành phần nào cần đối tượng nhưng chương trình vẫn giữ nó trong một cấu trúc hoặc không giải phóng tham chiếu. Bộ nhớ bị giữ lâu hơn cần thiết, có thể tạo memory leak.

Ví dụ, một đối tượng **Document** được giao cho cửa sổ đang hiển thị, bộ lập chỉ mục và tác vụ lưu nền. Đóng cửa sổ không có nghĩa đối tượng có thể bị thu hồi ngay: bộ lập chỉ mục hoặc tác vụ lưu vẫn có thể đang sử dụng nó.

Reference counting cung cấp một cách biểu diễn thông tin sở hữu: **còn bao nhiêu tham chiếu mạnh đang giữ đối tượng?** Kỹ thuật này giúp xác định thời điểm không còn chủ sở hữu mạnh, nhưng chỉ đúng khi mọi thao tác tạo, sao chép, chuyển giao và giải phóng tham chiếu đều tuân theo hợp đồng.

## 2. Reference counting là gì?

Mỗi đối tượng được quản lý bằng reference counting thường có một bộ đếm gắn với nó hoặc với một cấu trúc quản lý riêng. Bộ đếm phản ánh số lượng **strong references** đang giữ quyền duy trì lifetime của đối tượng.

Các thao tác khái quát:

| Thao tác | Thay đổi bộ đếm | Ý nghĩa |
| --- | ---: | --- |
| Tạo đối tượng và tham chiếu sở hữu đầu tiên | Tăng từ trạng thái ban đầu lên 1 | Đã có một chủ sở hữu mạnh. |
| Sao chép một strong reference | +1 | Thêm một chủ sở hữu/tham chiếu mạnh theo hợp đồng. |
| Chuyển ownership | Thường không đổi tổng số | Quyền sở hữu chuyển từ bên gửi sang bên nhận, không tạo thêm chủ sở hữu. |
| Giải phóng một strong reference | -1 | Một chủ sở hữu mạnh không còn giữ đối tượng. |
| Bộ đếm mạnh về 0 | 0 | Không còn strong reference; bắt đầu kết thúc lifetime logic của đối tượng. |

Điểm quan trọng là bộ đếm theo dõi **tham chiếu sở hữu được quản lý**, không phải đếm mọi giá trị địa chỉ hoặc mọi bản sao con trỏ thô xuất hiện trong bộ nhớ. Một con trỏ không được đăng ký với cơ chế reference counting không tự làm bộ đếm tăng.

## 3. Vòng đời cơ bản của một đối tượng được đếm tham chiếu

Giả sử một đối tượng bắt đầu với một strong reference:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Alive: Strong count = 1
    Alive --> Alive: Thêm strong reference / count tăng
    Alive --> Alive: Bỏ một strong reference / count giảm nhưng vẫn > 0
    Alive --> Reclaiming: Strong count về 0
    Reclaiming --> Reclaimed: Hủy trạng thái đối tượng và thu hồi theo allocator
    Reclaimed --> [*]
~~~

Sơ đồ thể hiện vòng đời khái quát. Một số hệ thống có thể đưa đối tượng vào hàng đợi hủy, chờ finalizer hoặc trì hoãn trả bộ nhớ về allocator; vì vậy mốc bộ đếm về 0 và mốc bộ nhớ vật lý được tái sử dụng có thể cách nhau.

### 3.1. Ví dụ đếm tham chiếu theo từng bước

Giả sử đối tượng **FileInfo** được tạo và có một tham chiếu:

~~~text
file_info = create_file_info()
strong_count(file_info) = 1

cache_entry = retain(file_info)
strong_count(file_info) = 2

view = retain(file_info)
strong_count(file_info) = 3

release(file_info)
strong_count(file_info) = 2

release(cache_entry)
strong_count(file_info) = 1

release(view)
strong_count(file_info) = 0
begin_reclamation(file_info)
~~~

Ở đây, retain và release là thao tác khái niệm. API thực tế có thể tự tăng/giảm bộ đếm khi sao chép hoặc hủy handle; không phải lúc nào ứng dụng cũng gọi hai hàm này trực tiếp.

Khi strong_count về 0, không còn strong owner nào được phép tiếp tục sử dụng đối tượng. Hệ thống có thể gọi destructor hoặc routine hủy trước khi trả phần lưu trữ về allocator.

## 4. Bộ đếm đang đếm điều gì?

Đây là phần cần hiểu chính xác nhất: **reference count không nhất thiết bằng số con trỏ đang trỏ tới một địa chỉ**.

Một cơ chế reference counting thường chỉ tính những tham chiếu được đăng ký theo quy tắc quản lý. Ví dụ:

- Một strong handle được sao chép: bộ đếm tăng.
- Một strong handle được hủy: bộ đếm giảm.
- Một borrowed reference không sở hữu lifetime: thường không tăng strong count, nhưng chỉ được dùng trong thời hạn được mượn.
- Một raw pointer không được quản lý: không tự tăng bộ đếm.
- Một weak reference: theo dõi đối tượng mà không giữ lifetime mạnh của nó.

Do đó, chương trình có thể có một giá trị địa chỉ vẫn trỏ tới vùng cũ sau khi strong count về 0. Nếu giá trị đó là raw pointer hoặc borrowed reference đã hết hạn, nó không còn quyền sử dụng đối tượng.

### 4.1. Strong reference

**Strong reference** là tham chiếu giữ đối tượng sống. Miễn còn ít nhất một strong reference hợp lệ, đối tượng chưa được thu hồi theo quy tắc reference counting thông thường.

Strong reference thường được dùng khi một thành phần cần bảo đảm đối tượng vẫn tồn tại trong suốt thời gian nó sử dụng. Việc sao chép strong reference thường tăng bộ đếm; việc hủy hoặc release thường giảm bộ đếm.

### 4.2. Weak reference

**Weak reference** tham chiếu tới đối tượng nhưng không giữ đối tượng sống. Khi strong count về 0, đối tượng có thể bị hủy dù weak reference vẫn còn.

Weak reference hữu ích cho:

- Cache không nên giữ mọi đối tượng mãi mãi.
- Quan hệ tham chiếu ngược trong đồ thị đối tượng.
- Listener hoặc observer không nên giữ chủ thể sống ngoài ý muốn.
- Registry lưu khả năng tra cứu nhưng chấp nhận mục tiêu đã hết lifetime.

Khi muốn sử dụng đối tượng qua weak reference, chương trình cần thao tác **upgrade/lock** theo cơ chế an toàn của hệ thống. Nếu đối tượng đã bắt đầu bị thu hồi, thao tác này thất bại thay vì trả một tham chiếu mạnh tới vùng nhớ đã hết lifetime.

### 4.3. Borrowed reference

Một tham chiếu mượn cho phép truy cập đối tượng trong một khoảng thời gian mà không chuyển quyền sở hữu. Bên mượn phải bảo đảm không sử dụng tham chiếu sau khi thời hạn mượn kết thúc.

Borrowing có thể giảm chi phí tăng/giảm bộ đếm cho các thao tác ngắn. Đổi lại, hệ thống phải có quy tắc rõ ràng để bảo đảm chủ sở hữu không giải phóng đối tượng trong lúc vẫn còn borrower.

### 4.4. Raw pointer và địa chỉ không có ownership

Raw pointer thường chỉ là giá trị địa chỉ. Nó có thể trỏ tới đối tượng đang sống, vùng nhớ không hợp lệ hoặc vị trí đã được tái sử dụng. Bản thân pointer không thể cho biết lifetime hay quyền sở hữu nếu không có hợp đồng bổ sung.

Không nên gọi retain hoặc release tùy tiện chỉ dựa trên việc nhìn thấy một địa chỉ. Cần biết handle có thuộc cơ chế reference counting nào và quy tắc ownership tương ứng.

## 5. Strong count về 0: thu hồi diễn ra khi nào?

Khi strong count giảm về 0, hệ thống biết không còn strong owner nào giữ đối tượng. Đây thường là điều kiện bắt đầu kết thúc lifetime của đối tượng, nhưng cần phân biệt một số mốc:

1. **Last strong release:** tham chiếu mạnh cuối cùng được release.
2. **Logical destruction:** trạng thái đối tượng được hủy theo hợp đồng, chẳng hạn gọi destructor hoặc callback hủy.
3. **Storage reclamation:** vùng lưu trữ được trả về allocator, pool hoặc hệ thống quản lý bộ nhớ.
4. **Physical reuse:** allocator hoặc hệ thống có thể tái sử dụng vùng nhớ cho allocation khác.

Các mốc có thể diễn ra gần nhau hoặc bị tách ra. Ví dụ, destructor có thể chạy ngay khi strong count về 0, nhưng vùng nhớ vẫn nằm trong pool; hoặc đối tượng được đưa vào hàng đợi finalization và chỉ được hủy trên một luồng chuyên trách.

~~~mermaid
flowchart TD
    A["Strong reference cuối cùng được release"] --> B["Strong count = 0"]
    B --> C["Đối tượng không còn strong owner"]
    C --> D["Chạy destructor / cleanup theo hợp đồng"]
    D --> E["Thu hồi control block hoặc storage theo cơ chế"]
    E --> F["Allocator có thể tái sử dụng vùng"]
~~~

Sơ đồ thể hiện thứ tự thường gặp. Với weak references, control block có thể còn tồn tại sau khi đối tượng đã bị hủy để các weak handle nhận biết rằng mục tiêu không còn sống.

## 6. Destructor, cleanup và trả bộ nhớ là các việc khác nhau

Khi bộ đếm mạnh về 0, hệ thống có thể cần thực hiện nhiều công việc:

- Hủy trạng thái logic của đối tượng.
- Đóng file, socket hoặc handle mà đối tượng sở hữu.
- Hủy callback hoặc đăng ký sự kiện.
- Giải phóng các strong reference mà đối tượng giữ tới đối tượng khác.
- Trả vùng nhớ chứa đối tượng về allocator.
- Giữ lại control block nếu vẫn còn weak reference.

Không nên đồng nhất **destructor đã chạy** với **mọi byte đã được trả về hệ điều hành**. Allocator có thể giữ block trong heap để tái sử dụng; hệ điều hành có thể tiếp tục giữ trang đã cấp cho tiến trình.

Tương tự, trả vùng nhớ về allocator không nhất thiết làm giảm ngay lượng RAM resident của tiến trình. Nó có thể chỉ chuyển block từ trạng thái đang sử dụng sang trạng thái trống nội bộ.

## 7. Reference counting và đồ thị đối tượng

Một ứng dụng có thể chứa nhiều đối tượng tham chiếu lẫn nhau. Có thể mô hình hóa chúng thành một đồ thị:

- Mỗi đối tượng là một nút.
- Mỗi strong reference là một cạnh sở hữu.
- Một đối tượng có thể giữ nhiều đối tượng khác.
- Nhiều đối tượng có thể cùng giữ một đối tượng.

Ví dụ, một cửa sổ giữ tài liệu, tài liệu giữ danh sách trang, mỗi trang giữ tài nguyên hình ảnh. Khi cửa sổ đóng, các tham chiếu có thể được release theo chuỗi. Nếu không còn strong owner nào giữ một nhánh đối tượng, các đối tượng trong nhánh đó có thể được thu hồi.

### 7.1. Thu hồi dây chuyền

Giả sử A giữ B và B giữ C. Khi strong reference cuối cùng tới A bị release, destructor của A có thể release tham chiếu tới B; nếu B không còn strong owner khác, B được hủy và release tham chiếu tới C; nếu C cũng không còn owner, C tiếp tục được thu hồi.

~~~mermaid
flowchart LR
    X["Caller"] -->|Strong| A["Đối tượng A"]
    A -->|Strong| B["Đối tượng B"]
    B -->|Strong| C["Đối tượng C"]
    X -. "Release strong cuối cùng" .-> A
    A -. "Hủy A, release B" .-> B
    B -. "Hủy B, release C" .-> C
~~~

Đây là chuỗi thu hồi theo quan hệ sở hữu đơn giản. Nếu B hoặc C còn được thành phần khác giữ strong reference, chúng vẫn sống sau khi A bị hủy.

### 7.2. Vì sao tham chiếu vòng gây memory leak?

Reference counting cơ bản có một giới hạn quan trọng: **chu trình strong references có thể giữ các đối tượng sống dù không còn đường truy cập từ bên ngoài**.

Ví dụ:

~~~text
Object A --strong--> Object B
Object B --strong--> Object A

External owner releases A

strong_count(A) = 1  // còn B giữ
strong_count(B) = 1  // còn A giữ
~~~

Không còn thành phần bên ngoài nào cần A hoặc B, nhưng mỗi đối tượng vẫn giữ một strong reference tới đối tượng còn lại. Bộ đếm không về 0, nên cơ chế cơ bản không tự thu hồi được chu trình này.

Đây là **reference cycle**. Nếu các chu trình như vậy không được phá vỡ hoặc xử lý bằng cơ chế bổ sung, chúng có thể gây memory leak.

## 8. Cách xử lý reference cycle

### 8.1. Dùng weak reference cho cạnh không cần sở hữu

Nếu một quan hệ chỉ cần tra cứu hoặc gọi ngược mà không cần giữ lifetime của đối tượng đích, có thể dùng weak reference thay cho strong reference.

Ví dụ, một đối tượng con giữ weak reference tới đối tượng cha để gửi thông báo. Khi cha không còn được giữ bởi bên ngoài, cha có thể được thu hồi; con không giữ cha sống chỉ vì mối quan hệ ngược.

### 8.2. Thiết kế ownership một chiều

Một cách khác là xác định rõ quan hệ sở hữu theo hướng:

- Container sở hữu các phần tử.
- Phần tử có thể tham chiếu ngược tới container bằng weak reference hoặc handle không sở hữu.
- Observer không giữ chủ thể sống nếu chỉ cần nhận thông báo trong thời gian đăng ký.

Thiết kế ownership rõ ràng giúp tránh chu trình vô tình và làm thời điểm thu hồi dễ dự đoán hơn.

### 8.3. Phá chu trình tường minh

Ứng dụng có thể gọi thao tác detach/clear khi một nhóm đối tượng kết thúc phiên hoạt động, loại bỏ các strong reference tạo chu trình. Cách này đòi hỏi mọi đường kết thúc phải thực hiện đúng và có thể khó duy trì khi cấu trúc thay đổi.

### 8.4. Cycle collector bổ sung

Một hệ thống có thể bổ sung bộ phát hiện chu trình để tìm nhóm đối tượng chỉ còn tham chiếu bên trong nhóm và không thể được truy cập từ bên ngoài. Cơ chế này phức tạp hơn reference counting cơ bản, có thể cần quét hoặc phân tích đồ thị theo chu kỳ.

Không phải runtime reference counting nào cũng có cycle collector. Khi sử dụng một hệ thống cụ thể, cần xác định nó xử lý chu trình bằng weak references, quy tắc ownership, collector bổ sung hay yêu cầu ứng dụng tự phá.

## 9. Reference counting trong môi trường nhiều luồng

Khi nhiều luồng cùng sao chép và release strong references, bộ đếm có thể bị cập nhật đồng thời. Nếu phép tăng/giảm không được bảo vệ, các thao tác có thể ghi đè lẫn nhau.

Ví dụ hai luồng cùng giảm bộ đếm:

~~~text
Initial strong_count = 2

Thread A reads 2
Thread B reads 2
Thread A writes 1
Thread B writes 1

Actual owners released: 2
Stored count: 1  // sai, đối tượng bị giữ lại
~~~

Để tránh tình huống này, hệ thống có thể sử dụng atomic operations, lock hoặc một cơ chế đồng bộ khác cho bộ đếm.

### 9.1. Atomic increment/decrement

Atomic operation bảo đảm thao tác cập nhật bộ đếm không bị quan sát như một chuỗi đọc–sửa–ghi rời rạc theo hợp đồng của primitive. Khi strong count giảm về 0, chỉ một luồng được phép nhận trách nhiệm bắt đầu destruction.

Tuy nhiên, atomic counter không tự làm mọi thao tác trên đối tượng an toàn. Nó chỉ bảo vệ bộ đếm và các bảo đảm ordering liên quan; dữ liệu nội bộ của đối tượng vẫn có thể cần lock hoặc quy tắc truy cập riêng.

### 9.2. Không thể tạo strong reference mới từ một raw pointer đã hết lifetime

Một lỗi nguy hiểm là luồng A đang release strong reference cuối cùng, trong khi luồng B dùng raw pointer cũ để cố tăng bộ đếm. Nếu đối tượng đã bắt đầu bị hủy hoặc control block đã bị giải phóng, thao tác tăng có thể truy cập vùng nhớ không còn hợp lệ.

Muốn nâng weak reference thành strong reference, phải dùng primitive lock/upgrade được thiết kế để phối hợp nguyên tử với quá trình hủy. Không nên tự đọc bộ đếm rồi tăng bằng một thao tác riêng.

### 9.3. Atomic không giải quyết data race của đối tượng

Giả sử A và B cùng giữ strong reference hợp lệ tới một đối tượng. Bộ đếm được cập nhật an toàn, nhưng nếu cả hai luồng cùng ghi trường status mà không có đồng bộ, dữ liệu vẫn có thể bị race.

Cần phân biệt:

- **An toàn của lifetime:** đối tượng chưa bị thu hồi trong lúc luồng sử dụng.
- **An toàn của dữ liệu:** các thao tác đọc/ghi có tuân thủ quy tắc đồng bộ.

Reference counting chủ yếu giúp quản lý lifetime; nó không thay thế mutex, atomic cho dữ liệu nghiệp vụ hoặc message passing.

## 10. Thời điểm hủy đối tượng có thể ảnh hưởng đến luồng thực thi

Trong cơ chế đếm tham chiếu đồng bộ, thao tác release cuối cùng có thể khiến destructor chạy ngay trên luồng gọi release. Điều này tạo tính xác định tương đối về thời điểm hủy, nhưng cũng có một số hệ quả:

- Destructor có thể thực hiện I/O hoặc cleanup tốn thời gian ngay trong luồng đang release.
- Luồng có thể bất ngờ chạy mã hủy trong lúc đang giữ lock khác.
- Việc hủy đối tượng có thể gọi release tiếp các đối tượng khác, tạo chuỗi destructor lồng nhau.
- Đối tượng có thể cần được hủy trên một luồng hoặc executor cụ thể.

Ví dụ, một đối tượng giao diện đồ họa có thể yêu cầu giải phóng tài nguyên trên UI thread. Nếu strong count về 0 ở một worker thread và destructor chạy ngay tại đó, chương trình có thể vi phạm quy tắc thread affinity.

### 10.1. Deferred destruction

Một hệ thống có thể tách thời điểm bộ đếm về 0 khỏi thời điểm destructor chạy. Khi strong count về 0, đối tượng được đưa vào hàng đợi hủy; một executor hoặc thread chuyên trách xử lý cleanup sau.

Ưu điểm:

- Tránh chạy destructor nặng trên luồng không phù hợp.
- Có thể gom nhiều thao tác cleanup.
- Bảo đảm cleanup chạy trên đúng executor hoặc thread.

Đánh đổi:

- Đối tượng và/hoặc storage có thể tồn tại thêm một khoảng thời gian.
- Cần quản lý hàng đợi, lỗi cleanup và shutdown.
- Bộ nhớ có thể chưa được thu hồi ngay khi strong count đã về 0.

### 10.2. Finalizer và cleanup bất đồng bộ

Một số môi trường có finalizer hoặc callback cleanup chạy theo lịch riêng. Không nên mặc định finalizer chạy ngay khi không còn tham chiếu, chạy trên một thread xác định, hoặc chạy trước khi tiến trình kết thúc.

Nếu tài nguyên ngoài bộ nhớ cần được đóng đúng thời điểm, nên dùng cơ chế quản lý tài nguyên tường minh theo hợp đồng thay vì phụ thuộc vào một finalizer có lịch chạy không xác định.

## 11. Reference counting và tracing garbage collection

Reference counting và tracing garbage collection là hai cách khác nhau để xác định đối tượng có còn được sử dụng hay không.

| Tiêu chí | Reference counting | Tracing garbage collection |
| --- | --- | --- |
| Cơ sở xác định | Bộ đếm strong references | Khả năng truy cập từ các root theo đồ thị tham chiếu |
| Thời điểm thu hồi | Thường bắt đầu khi strong count về 0 | Khi collector chạy và xác định đối tượng không reachable |
| Phản ứng khi release cuối | Có thể thu hồi/đưa vào cleanup ngay | Không nhất thiết thu hồi ngay khi một tham chiếu bị bỏ |
| Chi phí khi sử dụng | Cập nhật bộ đếm khi tạo/bỏ tham chiếu được quản lý | Có thể cần đánh dấu, quét và thu gom theo đợt |
| Chu trình | Cơ chế cơ bản không tự thu hồi chu trình strong references | Có thể thu hồi chu trình nếu toàn bộ chu trình không reachable từ root |
| Tính dự đoán thời điểm | Thường dễ dự đoán hơn nếu cleanup đồng bộ | Thường phụ thuộc lịch chạy collector |
| Chi phí đồng thời | Cần bảo vệ bộ đếm khi chia sẻ qua nhiều luồng | Collector cần phối hợp với mutator theo cơ chế riêng |

Không nên kết luận một kỹ thuật luôn nhanh hơn hoặc tốt hơn. Reference counting có thể phù hợp khi cần biết sớm lúc không còn strong owner và muốn thu hồi theo từng đối tượng; tracing GC có thể quản lý đồ thị đối tượng phức tạp và chu trình thuận tiện hơn. Một hệ thống cũng có thể kết hợp hai kỹ thuật.

## 12. Chi phí và giới hạn của reference counting

### 12.1. Chi phí cập nhật bộ đếm

Mỗi lần sao chép hoặc release strong reference có thể phát sinh thao tác cập nhật bộ đếm. Nếu đối tượng được truyền qua nhiều tầng hoặc chia sẻ giữa nhiều lõi CPU, cập nhật atomic có thể tạo contention trên cache line chứa bộ đếm.

### 12.2. Bộ nhớ cho metadata

Mỗi đối tượng hoặc nhóm đối tượng có thể cần lưu bộ đếm, control block và thông tin quản lý weak references. Metadata làm tăng bộ nhớ ngoài payload thực tế.

### 12.3. Chuỗi destruction lồng nhau

Khi một đối tượng bị hủy, nó có thể release nhiều đối tượng khác; những đối tượng đó lại tiếp tục hủy các đối tượng khác. Chuỗi sâu có thể tạo độ trễ hoặc dùng stack đáng kể nếu destructor lồng nhau đồng bộ.

### 12.4. Reference cycle

Strong cycle có thể giữ đối tượng sống mãi dù không còn root bên ngoài. Cần weak references, ownership một chiều, phá chu trình tường minh hoặc cycle collector.

### 12.5. Không phải mọi tham chiếu đều được quản lý

Raw pointer, borrowed reference hoặc handle ngoài cơ chế có thể không được tính. Nếu lifetime của chúng không được phối hợp, vẫn có thể xảy ra use-after-free.

### 12.6. Bộ đếm có giới hạn biểu diễn

Bộ đếm thường có kiểu số nguyên hữu hạn. Nếu số strong references vượt giới hạn, phép tăng có thể tràn hoặc API phải từ chối/abort theo chính sách. Hệ thống thực tế thường chọn kiểu đủ lớn và có bảo vệ, nhưng ứng dụng không nên tạo vòng lặp retain vô hạn.

## 13. Các chiến lược giảm chi phí và làm rõ ownership

Một số thiết kế có thể giảm cập nhật bộ đếm hoặc làm lifetime dễ kiểm soát:

- **Borrowing:** dùng tham chiếu mượn trong phạm vi ngắn thay vì tạo strong reference mới cho mọi lời gọi.
- **Ownership transfer:** chuyển một strong reference giữa các thành phần thay vì retain rồi release không cần thiết.
- **Move semantics / consume:** chuyển quyền sở hữu mà không tạo thêm chủ sở hữu đồng thời.
- **Weak references:** dùng cho quan hệ không cần giữ đối tượng sống và tránh một số chu trình.
- **Object pooling:** tái sử dụng đối tượng có vòng đời rõ, nếu hợp đồng cho phép.
- **Batching:** gom thao tác để giảm số lần chuyển ownership hoặc cập nhật bộ đếm.
- **Thread-local ownership:** giữ đối tượng trong một phạm vi luồng khi không cần chia sẻ; khi chuyển sang luồng khác, dùng giao thức transfer an toàn.

Những kỹ thuật này không phải lúc nào cũng áp dụng được. Ví dụ, borrowing cần bảo đảm chủ sở hữu không release trong thời gian mượn; pooling yêu cầu đối tượng được reset đúng cách trước khi tái sử dụng.

## 14. Ví dụ: cache dùng weak reference

Giả sử một ứng dụng có cache để tra cứu **ImageResource**. Cache muốn trả tài nguyên nếu nó vẫn đang được thành phần khác sử dụng, nhưng không muốn cache tự giữ tất cả tài nguyên sống mãi.

~~~text
cache[key] = weak_reference(image_resource)

function get_image(key):
    weak = cache.lookup(key)
    if weak is missing:
        return NOT_FOUND

    strong = weak.try_upgrade()
    if strong succeeds:
        return strong
    else:
        cache.remove(key)
        return NOT_FOUND
~~~

Cache chỉ giữ weak reference. Khi một màn hình hoặc tác vụ khác còn strong reference, đối tượng vẫn sống và thao tác try_upgrade có thể thành công. Khi strong count đã về 0, weak reference không làm đối tượng sống lại; thao tác upgrade thất bại và cache có thể xóa mục đã hết hạn.

Ví dụ này mô tả semantics. Một API cụ thể có thể dùng tên lock, acquire, promote hoặc cơ chế tương đương.

## 15. Ví dụ: quan hệ cha–con và tham chiếu vòng

Giả sử một đối tượng Parent sở hữu danh sách Child, và mỗi Child cần truy cập Parent để gửi thông báo.

Thiết kế có thể gây chu trình:

~~~text
Parent --strong--> Child
Child  --strong--> Parent
~~~

Khi thành phần bên ngoài release Parent, mỗi đối tượng vẫn còn một strong reference từ đối tượng kia. Cả hai không về 0.

Một thiết kế khác:

~~~text
Parent --strong--> Child
Child  --weak----> Parent
~~~

Khi Parent hết strong owner bên ngoài, Parent có thể bị hủy và Child không giữ nó sống. Khi Child cần gửi thông báo, nó thử upgrade weak reference; nếu Parent đã hết lifetime, thao tác không thành công và Child xử lý trường hợp chủ thể không còn tồn tại.

## 16. Chẩn đoán lỗi liên quan đến reference counting

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Đối tượng không được thu hồi | Strong reference bị giữ ngoài ý muốn hoặc reference cycle | Tìm nơi retain/copy không có release tương ứng; dựng đồ thị ownership. |
| Crash sau khi đối tượng đã hủy | Dùng raw pointer/borrowed reference hết hạn | Kiểm tra lifetime và mọi nơi lưu tham chiếu. |
| Bộ đếm sai hoặc hủy hai lần | Thiếu đồng bộ, release thừa hoặc ownership không rõ | Kiểm tra mọi đường tạo/copy/transfer/release. |
| Crash khi nhiều luồng cùng release | Bộ đếm không atomic hoặc quản lý control block sai | Kiểm tra primitive đồng bộ và upgrade weak-to-strong. |
| Destructor chạy trên luồng không mong muốn | Release cuối xảy ra ở thread khác | Xác định thread affinity và chính sách deferred destruction. |
| Độ trễ tăng đột ngột khi release | Chuỗi destructor hoặc cleanup đồng bộ quá nặng | Profile destruction cascade và chuyển cleanup sang executor nếu phù hợp. |
| Cache giữ đối tượng quá lâu | Cache dùng strong reference trong khi chỉ cần tra cứu | Cân nhắc weak reference hoặc chính sách eviction. |
| Memory leak dù không còn root bên ngoài | Chu trình strong references | Phá chu trình, đổi cạnh không sở hữu sang weak hoặc dùng cycle collector. |

Khi debug, cần theo dõi không chỉ giá trị bộ đếm mà còn **nguồn tạo tham chiếu, chủ sở hữu, thời điểm chuyển giao, nơi release và đồ thị quan hệ**. Một bộ đếm bằng 2 không tự nói được thành phần nào đang giữ hai strong references.

## 17. Quy trình thiết kế ownership và thời điểm thu hồi

Khi thiết kế một đối tượng được quản lý bằng reference counting, hãy trả lời:

1. **Ai tạo đối tượng và strong reference đầu tiên thuộc về ai?**
2. **Thành phần nào cần giữ đối tượng sống?** Mỗi strong reference cần có lý do và điểm kết thúc.
3. **Quan hệ nào chỉ cần quan sát hoặc truy cập tạm thời?** Dùng weak hoặc borrowed reference nếu hợp đồng cho phép.
4. **Có chu trình ownership không?** Xác định cạnh nào nên là weak hoặc được phá tường minh.
5. **Đối tượng được chia sẻ giữa các luồng không?** Nếu có, bộ đếm và dữ liệu đối tượng được đồng bộ thế nào?
6. **Destructor phải chạy ở đâu?** Có thread affinity, deadline hoặc yêu cầu tránh cleanup trên luồng nhạy cảm không?
7. **Khi nào storage thực sự được trả về allocator?** Có hàng đợi cleanup, weak control block hoặc pool giữ lại không?
8. **Nếu cleanup thất bại thì xử lý ra sao?** Không nên để lỗi destructor làm mất trạng thái quản lý hoặc gây giải phóng lặp.

Một hợp đồng ownership rõ ràng thường quan trọng hơn việc chỉ thêm bộ đếm vào một con trỏ. Bộ đếm chỉ hữu ích khi quy tắc sở hữu và lifetime được tuân thủ xuyên suốt các thành phần.

## 18. Những ngộ nhận thường gặp

**“Reference count đếm mọi con trỏ trỏ tới đối tượng.”** Không. Nó thường đếm các strong references được quản lý theo hợp đồng; raw pointer và borrowed reference có thể không được tính.

**“Bộ đếm về 0 nghĩa là mọi byte lập tức được trả về hệ điều hành.”** Không. Destructor, allocator và hệ điều hành có các tầng thu hồi khác nhau; block có thể được giữ lại để tái sử dụng.

**“Weak reference giữ đối tượng sống.”** Không. Weak reference cho phép thử truy cập nếu đối tượng còn sống, nhưng không giữ strong lifetime.

**“Reference counting cơ bản tự xử lý được mọi chu trình.”** Không. Strong cycle có thể giữ các bộ đếm lớn hơn 0 dù không còn root bên ngoài.

**“Atomic reference count làm đối tượng thread-safe.”** Không. Atomic bảo vệ bộ đếm theo hợp đồng; dữ liệu nội bộ vẫn cần đồng bộ riêng.

**“Có raw pointer là có thể retain đối tượng an toàn.”** Không. Nếu lifetime đã kết thúc hoặc control block không còn hợp lệ, thao tác tăng bộ đếm cũng có thể truy cập bộ nhớ đã hết hiệu lực. Cần weak-to-strong upgrade có đồng bộ.

**“Destructor luôn chạy trên luồng đã tạo đối tượng.”** Không. Trong nhiều thiết kế, nó chạy trên luồng thực hiện release cuối cùng, trừ khi cleanup được điều phối sang executor riêng.

**“Đóng cửa sổ hoặc xóa một mục khỏi giao diện sẽ thu hồi đối tượng.”** Không. Các thành phần khác như cache, task hoặc observer có thể vẫn giữ strong reference.

## 19. Câu hỏi tự kiểm tra

**Tình huống 1.** Một đối tượng có strong count bằng 3. Một thành phần release tham chiếu của nó. Đối tượng có bị hủy ngay không?

Không. Bộ đếm giảm còn 2; vẫn còn strong references giữ lifetime.

**Tình huống 2.** Strong count đã về 0 nhưng weak references vẫn tồn tại. Điều gì có thể còn được giữ?

Đối tượng logic có thể đã bị hủy, nhưng control block hoặc metadata cần thiết để weak references nhận biết trạng thái có thể còn tồn tại cho đến khi weak references cũng được giải phóng.

**Tình huống 3.** Hai đối tượng A và B giữ strong reference lẫn nhau, không còn ai bên ngoài truy cập. Vì sao chúng không tự được thu hồi?

Mỗi đối tượng vẫn có một strong reference từ đối tượng còn lại, nên cả hai bộ đếm không về 0. Cần phá chu trình, dùng weak reference hoặc cơ chế cycle collection.

**Tình huống 4.** Bộ đếm được cập nhật bằng atomic. Hai luồng cùng sửa trường dữ liệu của đối tượng. Có chắc dữ liệu an toàn không?

Không. Atomic counter bảo vệ cập nhật lifetime, không tự đồng bộ các trường dữ liệu. Cần mutex, atomic phù hợp hoặc cơ chế ownership/message passing.

**Tình huống 5.** Strong count về 0 trên worker thread nhưng destructor phải chạy trên UI thread. Cần cơ chế gì?

Cần deferred destruction hoặc executor dispatch: đưa yêu cầu hủy vào hàng đợi của UI thread, bảo đảm đối tượng không còn được truy cập và storage chỉ được thu hồi theo đúng trình tự.

## Tổng kết

Reference counting theo dõi số **strong references được quản lý** đang giữ lifetime của một đối tượng. Khi tham chiếu mạnh cuối cùng được release và bộ đếm về 0, hệ thống có thể bắt đầu hủy đối tượng. Weak references cho phép quan sát hoặc thử nâng cấp mà không giữ đối tượng sống; borrowed references cho phép truy cập tạm thời theo một lifetime được bảo đảm.

Để thu hồi đúng thời điểm, cần phân biệt bộ đếm về 0, destructor/cleanup, trả storage về allocator và tái sử dụng bộ nhớ. Reference counting cơ bản không tự xử lý strong cycles; khi chia sẻ qua nhiều luồng, bộ đếm cần cơ chế cập nhật an toàn nhưng dữ liệu đối tượng vẫn cần đồng bộ riêng. **Quy tắc ownership, lifetime, chu trình tham chiếu và ngữ cảnh chạy cleanup** quyết định hệ thống có thu hồi đúng, đúng lúc và an toàn hay không.
