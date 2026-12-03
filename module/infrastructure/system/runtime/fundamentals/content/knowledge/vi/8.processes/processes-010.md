# Phân biệt ứng dụng nhiều tiến trình với nhiều bản sao của ứng dụng

## 1. Vì sao cần phân biệt?

Một dịch vụ có thể chạy bốn tiến trình worker để xử lý yêu cầu song song. Một hệ thống khác có thể chạy bốn bản sao của cùng dịch vụ, mỗi bản sao lại có một tiến trình riêng. Cả hai trường hợp đều có thể nhìn thấy bốn PID trong hệ thống, nhưng kiến trúc, cách chia sẻ trạng thái, cách mở rộng và cách xử lý sự cố rất khác nhau.

Nếu chỉ đếm số tiến trình, ta dễ nhầm **một ứng dụng được tổ chức thành nhiều tiến trình** với **nhiều bản sao độc lập của ứng dụng**. Nhầm lẫn này dẫn đến quyết định sai khi thiết kế IPC, cấu hình cổng, lưu trạng thái, phân phối tải, giám sát và khởi động lại.

Bài học thuộc chương **Tiến trình** của module **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Trong phạm vi học phần, runtime là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình cụ thể.

**Ý chính:** tiến trình (*process*) là một đơn vị thực thi do hệ điều hành quản lý; bản sao/instance (*application instance* hoặc *replica*) là một đơn vị triển khai hay phục vụ logic của ứng dụng. Một instance có thể gồm một hoặc nhiều tiến trình. Vì vậy, **số tiến trình không đồng nghĩa với số bản sao ứng dụng**.

## 2. Làm rõ các khái niệm

| Khái niệm | Ý nghĩa | Dấu hiệu thường gặp |
| --- | --- | --- |
| **Ứng dụng (application)** | Phần mềm được nhìn theo chức năng hoặc sản phẩm mà nó cung cấp | Có tên, mục đích, cấu hình, phiên bản và hợp đồng sử dụng |
| **Tiến trình (process)** | Một môi trường thực thi đang được hệ điều hành quản lý, có trạng thái, tài nguyên và không gian địa chỉ theo cơ chế của nền tảng | PID, trạng thái chạy/chờ, bộ nhớ, handle/file descriptor |
| **Luồng (thread)** | Một luồng thực thi bên trong tiến trình; các luồng trong cùng tiến trình thường chia sẻ không gian địa chỉ và nhiều tài nguyên tiến trình | Thread ID, stack và trạng thái lập lịch riêng |
| **Instance ứng dụng (application instance)** | Một lần triển khai/khởi tạo logic của ứng dụng với cấu hình, vòng đời và danh tính vận hành riêng | Instance ID, cấu hình, trạng thái readiness, nhóm tài nguyên |
| **Replica (bản sao phục vụ)** | Một instance khác cung cấp cùng vai trò hoặc cùng hợp đồng dịch vụ để tăng năng lực hoặc tính sẵn sàng | Replica ID, cùng loại dịch vụ, được bộ phân phối tải chọn |
| **Worker process** | Tiến trình đảm nhiệm một phần công việc dưới sự điều phối của ứng dụng hoặc supervisor | Nhận job/yêu cầu từ tiến trình điều phối |
| **Supervisor/master process** | Tiến trình quản lý vòng đời hoặc phân phối công việc cho các tiến trình con | Khởi tạo, giám sát, thu hồi và thay worker |

Các thuật ngữ **instance** và **replica** có thể được dùng hơi khác nhau giữa các nền tảng. Trong bài này, *instance* nhấn mạnh một đơn vị ứng dụng được khởi tạo và vận hành; *replica* nhấn mạnh instance được nhân bản để cung cấp cùng vai trò. Một replica thường là một instance, nhưng không phải mọi instance đều là replica của instance khác.

Ví dụ, một ứng dụng desktop chạy một tiến trình giao diện và hai tiến trình xử lý nền vẫn có thể chỉ là **một instance ứng dụng**. Một dịch vụ web có ba replica, mỗi replica chạy một tiến trình server, là **ba instance phục vụ**. Nếu mỗi replica lại tạo bốn worker process thì toàn hệ thống có thể có mười hai worker process cùng những tiến trình quản lý khác.

## 3. Hai chiều kiến trúc độc lập

Có thể hình dung kiến trúc bằng hai câu hỏi:

1. **Bên trong một instance có bao nhiêu tiến trình và chúng phối hợp ra sao?**
2. **Có bao nhiêu instance cùng cung cấp một vai trò ứng dụng?**

Đây là hai chiều độc lập. Một ứng dụng có thể dùng một tiến trình đơn, nhiều tiến trình trong một instance, một replica hoặc nhiều replica. Không có quy tắc bắt buộc «nhiều tiến trình thì phải có nhiều bản sao» hay «một replica chỉ có một PID».

```mermaid
flowchart TB
    subgraph A["Một instance ứng dụng — kiến trúc nhiều tiến trình"]
        M["Tiến trình điều phối"]
        W1["Worker process 1"]
        W2["Worker process 2"]
        W3["Worker process 3"]
        M <--> W1
        M <--> W2
        M <--> W3
    end
    subgraph B["Nhiều replica — cùng vai trò dịch vụ"]
        LB["Load balancer"]
        R1["Replica A"]
        R2["Replica B"]
        R3["Replica C"]
        LB --> R1
        LB --> R2
        LB --> R3
    end
```

Sơ đồ trái mô tả **nhiều tiến trình hợp thành một instance logic**. Sơ đồ phải mô tả **nhiều instance cùng cung cấp một dịch vụ**. Mỗi replica ở bên phải có thể là một tiến trình đơn hoặc một nhóm tiến trình giống sơ đồ bên trái.

## 4. Ứng dụng nhiều tiến trình là gì?

Một ứng dụng nhiều tiến trình (*multi-process application*) tổ chức các phần chức năng hoặc tải công việc thành nhiều tiến trình hệ điều hành. Các tiến trình thường được tạo và quản lý như những thành phần của cùng một instance ứng dụng.

Một kiến trúc thường gặp:

- **Tiến trình điều phối** nhận đầu vào, quản lý cấu hình và phân công việc.
- **Worker process** thực hiện tác vụ độc lập hoặc xử lý một phần yêu cầu.
- **Tiến trình hỗ trợ** đảm nhiệm logging, cập nhật, chuyển đổi dữ liệu hoặc giao tiếp với thiết bị.
- **Tiến trình giám sát** kiểm tra trạng thái và tạo lại thành phần khi cần.

Các tiến trình có thể giao tiếp bằng pipe, socket, message queue, shared memory, RPC nội bộ hoặc cơ chế IPC khác. Một số thành phần có thể dùng chung tệp hoặc cơ sở dữ liệu, nhưng điều đó không tự động khiến chúng trở thành các replica độc lập.

### Ví dụ: một ứng dụng xử lý ảnh

```text
ImageEditor instance
  ├─ UI process
  ├─ Image-processing worker process
  └─ Thumbnail worker process
```

Ba tiến trình có thể có PID riêng và crash độc lập. Tuy vậy, chúng cùng phục vụ một phiên ứng dụng, chia sẻ cấu hình hoặc trạng thái công việc theo thiết kế, và được quản lý như các thành phần của cùng một lần khởi chạy ứng dụng.

### Vì sao tách thành nhiều tiến trình?

- **Cách ly lỗi:** lỗi nghiêm trọng trong một worker có thể không làm hỏng toàn bộ tiến trình giao diện/điều phối.
- **Cách ly bộ nhớ:** mỗi tiến trình thường có không gian địa chỉ riêng; lỗi ghi bộ nhớ không hợp lệ ít có khả năng trực tiếp ghi đè bộ nhớ riêng của tiến trình khác.
- **Phân quyền:** các thành phần có thể chạy dưới danh tính hoặc sandbox khác nhau nếu nền tảng hỗ trợ.
- **Tận dụng nhiều lõi CPU:** nhiều tiến trình có thể chạy song song trên các lõi khác nhau.
- **Tương thích thành phần:** một số kiến trúc tách công cụ, plugin host hoặc thành phần legacy thành tiến trình riêng.

### Chi phí của kiến trúc nhiều tiến trình

- Phải thiết kế giao tiếp IPC, tuần tự hóa dữ liệu và xử lý lỗi đường truyền.
- Có chi phí tạo tiến trình, chuyển ngữ cảnh, sao chép/ánh xạ dữ liệu và quản lý tài nguyên.
- Trạng thái bị phân tán, cần quy tắc đồng bộ và vòng đời rõ ràng.
- Việc debug có thể khó hơn vì một tác vụ đi qua nhiều PID.
- Nếu supervisor không quản lý đúng, worker chết có thể bị bỏ quên hoặc khởi động lặp vô hạn.

## 5. Nhiều bản sao của ứng dụng là gì?

Nhiều bản sao (*multiple application instances / replicas*) là nhiều đơn vị triển khai độc lập cùng thực hiện một vai trò ứng dụng hoặc cung cấp cùng một hợp đồng dịch vụ.

Ví dụ một dịch vụ API được triển khai thành ba replica:

```text
Order API
  ├─ Replica A
  ├─ Replica B
  └─ Replica C
```

Mỗi replica có thể có:

- Vòng đời riêng: được tạo, đánh dấu sẵn sàng, dừng hoặc thay thế độc lập.
- Danh tính instance riêng để log, metric và điều phối.
- Cấu hình hoặc phân vùng tài nguyên riêng trong giới hạn của cùng ứng dụng.
- Một hoặc nhiều process/thread để thực hiện công việc.
- Kết nối tới các dịch vụ dùng chung hoặc dữ liệu được phân vùng/nhân bản.

Các replica thường được bộ cân bằng tải, service discovery, scheduler hoặc cơ chế điều phối chọn để nhận yêu cầu. Mục đích phổ biến là tăng năng lực phục vụ, phân tán tải và duy trì dịch vụ khi một replica gặp sự cố.

### Ví dụ: ba replica, mỗi replica có hai worker

```text
                 Load balancer
                /      |      \
               v       v       v
          Replica A Replica B Replica C
             |          |         |
           2 workers  2 workers  2 workers
```

Ở ví dụ này có **ba replica** và **sáu worker process** (chưa tính tiến trình quản lý). Nếu chỉ đếm worker PID, ta không thể kết luận hệ thống có sáu replica.

## 6. Bảng so sánh trực tiếp

| Tiêu chí | Một ứng dụng nhiều tiến trình | Nhiều bản sao ứng dụng |
| --- | --- | --- |
| **Đơn vị nhân rộng** | Thành phần/worker bên trong một instance | Instance/replica của vai trò ứng dụng |
| **Mục tiêu thường gặp** | Tách trách nhiệm, cách ly, song song hóa nội bộ | Tăng năng lực phục vụ và tính sẵn sàng |
| **Quản lý vòng đời** | Thường có supervisor hoặc cơ chế quản lý nhóm tiến trình | Thường có bộ điều phối hoặc hệ thống triển khai quản lý từng replica |
| **Giao tiếp** | IPC nội bộ, shared memory, pipe, socket hoặc RPC | Giao tiếp qua giao thức dịch vụ, mạng hoặc broker; có thể cùng host hoặc khác host |
| **Cấu hình** | Có thể chia sẻ cấu hình gốc, truyền tham số cho worker | Mỗi replica cần cấu hình/identity riêng trong một hợp đồng chung |
| **Trạng thái trong bộ nhớ** | Có thể phối hợp để phục vụ cùng một phiên/công việc | Bộ nhớ riêng; không tự chia sẻ trạng thái giữa các replica |
| **Phân phối tải** | Tiến trình điều phối chia việc cho worker | Load balancer/scheduler phân phối yêu cầu giữa replica |
| **Mở rộng** | Thêm/bớt worker trong instance | Thêm/bớt instance phục vụ |
| **Sự cố** | Một worker lỗi có thể ảnh hưởng phần việc được giao; supervisor có thể tạo lại worker | Một replica lỗi có thể bị loại khỏi phục vụ; replica khác tiếp tục nhận tải |
| **Định danh quan sát** | PID/worker ID và instance chứa nó | Replica/instance ID cùng các PID thuộc replica |
| **Tính độc lập triển khai** | Các tiến trình thường được triển khai và nâng cấp như một ứng dụng logic | Replica có thể được thay thế từng cái theo chiến lược rollout |

Đây là các đặc trưng phổ biến chứ không phải quy tắc cứng. Một ứng dụng nhiều tiến trình có thể được triển khai trên nhiều máy; nhiều replica có thể chạy trên cùng máy; một replica cũng có thể gồm các tiến trình ở những container hoặc môi trường thực thi riêng.

## 7. Phân biệt bằng danh tính và vòng đời

**PID** định danh một tiến trình trong phạm vi mà hệ điều hành quản lý. PID thường chỉ có ý nghĩa trong một host hoặc namespace tương ứng, có thể được tái sử dụng sau khi tiến trình kết thúc và không phải danh tính lâu dài của ứng dụng.

**Instance ID/replica ID** là định danh logic của một lần triển khai. Nó có thể được tạo bởi bộ điều phối, hệ thống triển khai hoặc ứng dụng. Một instance có thể có nhiều PID; khi worker được thay thế, PID thay đổi nhưng instance ID có thể giữ nguyên.

Ví dụ:

| Thời điểm | Instance ID | PID của worker | Diễn giải |
| --- | --- | --- | --- |
| Khởi chạy | `orders-a` | 4102 | Worker đầu tiên của instance A |
| Worker crash | `orders-a` | — | Instance vẫn tồn tại nhưng thiếu worker |
| Supervisor tạo lại | `orders-a` | 5278 | Worker mới, PID mới, cùng instance |
| Thay replica khi rollout | `orders-b` | 6104 | Instance mới thay thế instance cũ |

Vì vậy, log chỉ ghi PID có thể chưa đủ để theo dõi một replica qua nhiều lần restart. Nên ghi cả application/service name, instance/replica ID, process ID và request/job correlation ID khi phù hợp.

## 8. Cây tiến trình không phải danh sách replica

Hệ điều hành thường biểu diễn quan hệ tạo tiến trình bằng quan hệ cha-con hoặc một dạng quản lý tiến trình tương ứng. Một tiến trình cha có thể tạo nhiều tiến trình con:

```mermaid
flowchart TD
    SUP["Supervisor process — PID 1000"]
    W1["Worker — PID 1001"]
    W2["Worker — PID 1002"]
    W3["Worker — PID 1003"]
    SUP --> W1
    SUP --> W2
    SUP --> W3
```

Cây này cho thấy bốn tiến trình, nhưng chưa nói rằng có bốn instance. Nếu supervisor và worker cùng thuộc một lần khởi chạy dịch vụ, đây có thể là **một instance ứng dụng nhiều tiến trình**.

Ngược lại, ba replica có thể được bộ điều phối khởi tạo độc lập, mỗi replica có một cây tiến trình riêng. Cây tiến trình phản ánh quan hệ tạo/giám sát ở cấp OS; replica phản ánh đơn vị triển khai logic. Hai góc nhìn bổ sung nhau nhưng không thay thế nhau.

## 9. Giao tiếp và chia sẻ trạng thái

### 9.1. Trong một ứng dụng nhiều tiến trình

Các tiến trình thường cần phối hợp để hoàn thành một công việc. Những cơ chế thường dùng:

| Cơ chế | Đặc điểm | Trường hợp phù hợp |
| --- | --- | --- |
| **Pipe** | Luồng byte giữa các tiến trình có quan hệ hoặc được nối với nhau | Truyền đầu ra của tiến trình này sang tiến trình khác |
| **Socket** | Giao tiếp qua endpoint; có thể dùng trên cùng máy hoặc qua mạng | Client/server, tiến trình độc lập, giao thức có cấu trúc |
| **Message queue** | Gửi/nhận thông điệp qua hàng đợi, có thể tách thời điểm gửi và xử lý | Công việc bất đồng bộ, worker pool |
| **Shared memory** | Nhiều tiến trình ánh xạ vùng nhớ dùng chung | Trao đổi dữ liệu lớn với chi phí sao chép thấp, cần đồng bộ cẩn thận |
| **File hoặc database** | Trao đổi qua trạng thái lưu trữ chung | Công việc cần tồn tại qua vòng đời tiến trình |

Việc cùng một ứng dụng có nhiều tiến trình **không tự động chia sẻ heap**. Mỗi tiến trình thường có không gian địa chỉ riêng; nếu cần chia sẻ dữ liệu phải dùng IPC hoặc cơ chế bộ nhớ chia sẻ được thiết lập có chủ đích.

### 9.2. Giữa nhiều replica

Các replica thường được thiết kế để có thể phục vụ yêu cầu mà không phụ thuộc vào dữ liệu chỉ nằm trong bộ nhớ của một replica cụ thể. Trạng thái cần chia sẻ có thể đặt trong database, cache, object storage, message broker hoặc một dịch vụ khác.

Nếu replica A lưu phiên người dùng trong RAM của riêng nó, yêu cầu tiếp theo được gửi tới replica B có thể không tìm thấy phiên đó. Cần chọn một chiến lược:

- **Externalize state:** lưu trạng thái cần chia sẻ ở hệ thống ngoài.
- **Session affinity/sticky routing:** cố gắng đưa cùng phiên về cùng replica; vẫn cần xử lý khi replica mất.
- **Replicate state:** đồng bộ trạng thái giữa các replica bằng giao thức phù hợp, có xét độ trễ và xung đột.
- **Stateless request handling:** mỗi yêu cầu mang đủ thông tin hoặc có thể khôi phục trạng thái từ nguồn chung.

### 9.3. Một dịch vụ dùng chung không biến các replica thành một tiến trình

Nhiều replica cùng kết nối một database vẫn là nhiều tiến trình/instance độc lập. Database là nơi lưu trạng thái chung; nó không hợp nhất không gian địa chỉ, PID hay vòng đời của các replica.

## 10. Cổng mạng, file và tài nguyên dùng chung

Nhân bản ứng dụng cần chú ý các tài nguyên có phạm vi toàn host hoặc phạm vi chia sẻ.

### Cổng lắng nghe

Nếu hai bản sao cùng bind một địa chỉ IP và cổng TCP theo chế độ không cho phép chia sẻ, một bản có thể thành công còn bản kia nhận lỗi «address already in use». Có một số cách tổ chức:

- Đặt reverse proxy/load balancer phía trước và cấp endpoint riêng cho từng replica.
- Cho mỗi replica dùng cổng riêng, rồi đăng ký endpoint với service discovery.
- Dùng cơ chế chia sẻ socket hoặc socket activation nếu nền tảng hỗ trợ và cấu hình phù hợp.
- Đặt mỗi replica trong network namespace/container riêng với quy tắc mạng riêng.

Không nên giả định «mỗi replica có thể dùng cùng một cổng trên cùng host» trong mọi cấu hình.

### File, thư mục và khóa

Hai tiến trình cùng ghi một file có thể ghi đè dữ liệu, tranh chấp khóa hoặc tạo trạng thái không nhất quán. Với nhiều replica, nguy cơ này xuất hiện rõ hơn khi cùng ghi vào một thư mục hoặc cùng chạy tác vụ nền.

Các câu hỏi cần trả lời:

- File là riêng cho mỗi instance hay dùng chung?
- Ai được quyền ghi?
- Có cần file lock hoặc giao dịch nguyên tử không?
- Nếu một replica crash giữa thao tác thì trạng thái có phục hồi được không?
- Tên file tạm có tránh va chạm giữa các replica không?

### Tác vụ singleton

Một tác vụ như migration, xóa dữ liệu cũ hoặc gửi báo cáo định kỳ có thể chỉ nên chạy **một lần trong toàn hệ thống**. Nếu mỗi replica tự chạy cùng tác vụ lúc startup, hệ thống có thể thực hiện trùng lặp.

Giải pháp có thể gồm leader election, distributed lock, scheduler tập trung, idempotency key hoặc tách job thành một loại workload riêng. Cần thiết kế cả trường hợp lease hết hạn, tiến trình chết và tác vụ được chạy lại.

## 11. Mở rộng: thêm worker hay thêm replica?

Hai cách tăng năng lực thường được gọi là **mở rộng bên trong instance** và **mở rộng ngang**:

- **Thêm worker process**: tăng số tiến trình cùng xử lý công việc bên trong một instance. Có thể tận dụng nhiều lõi CPU hoặc tách tác vụ, nhưng giới hạn của instance, host và tài nguyên chung vẫn tồn tại.
- **Thêm replica**: tạo thêm instance cung cấp cùng dịch vụ. Có thể phân tán tải sang nhiều host và tăng khả năng chịu lỗi, nhưng cần quản lý điều phối, state, mạng và rollout.

| Câu hỏi | Thêm worker process | Thêm replica |
| --- | --- | --- |
| Phạm vi thay đổi | Bên trong instance hiện có | Tăng số instance phục vụ |
| Tận dụng lõi CPU trên cùng máy | Có | Có thể, nếu replica cùng host |
| Phân tán sang nhiều host | Không tự động | Thường có thể |
| Chịu lỗi host | Không nếu toàn bộ worker cùng host | Có thể tốt hơn nếu replica phân tán |
| Chia sẻ trạng thái nội bộ | Có thể qua IPC/shared memory | Thường cần cơ chế chia sẻ hoặc đồng bộ qua mạng |
| Chi phí điều phối | Supervisor/process manager | Load balancer, scheduler, service discovery |
| Giới hạn phổ biến | CPU/RAM/IPC/lock trong một instance | Database, network, downstream capacity, consistency |

### Minh họa điểm nghẽn

```mermaid
flowchart LR
    CLIENT["Client traffic"] --> LB["Load balancer"]
    LB --> R1["Replica A"]
    LB --> R2["Replica B"]
    LB --> R3["Replica C"]
    R1 --> DB["Database dùng chung"]
    R2 --> DB
    R3 --> DB
```

Thêm replica giúp tăng năng lực phía ứng dụng nhưng có thể làm database nhận nhiều kết nối và truy vấn hơn. Nếu database là điểm nghẽn, nhân bản server ứng dụng không giải quyết được toàn bộ vấn đề; thậm chí có thể làm tình trạng tệ hơn.

## 12. Cách ly lỗi và vòng đời phục hồi

### Một worker trong instance gặp sự cố

Trong ứng dụng nhiều tiến trình, worker có thể crash trong khi tiến trình điều phối vẫn sống. Supervisor có thể:

1. Phát hiện worker kết thúc hoặc không phản hồi.
2. Xác định công việc đang chạy có thể retry hay cần đánh dấu thất bại.
3. Thu hồi tài nguyên và trạng thái IPC còn lại.
4. Tạo worker mới nếu chính sách cho phép.
5. Cập nhật metric/log và tiếp tục phân phối công việc.

Nếu worker giữ trạng thái quan trọng chỉ trong RAM, việc tạo worker mới không tự khôi phục trạng thái đó. Cần checkpoint, lưu trạng thái ngoài hoặc có cơ chế chạy lại an toàn.

### Một replica gặp sự cố

Trong hệ thống nhiều replica, load balancer hoặc bộ điều phối có thể ngừng gửi yêu cầu tới replica lỗi, sau đó tạo replica thay thế. Các replica còn lại tiếp tục phục vụ nếu đủ capacity.

Nhưng điều này chỉ hiệu quả nếu:

- Yêu cầu đang xử lý có timeout và retry hợp lý.
- Thao tác nghiệp vụ có idempotency hoặc cơ chế tránh thực hiện trùng.
- Trạng thái quan trọng không chỉ tồn tại trong bộ nhớ của replica đã mất.
- Các phụ thuộc dùng chung còn hoạt động.
- Hệ thống có đủ năng lực khi mất một hoặc nhiều replica.

### Không phải mọi lỗi đều được cách ly

Một lỗi trong worker có thể lan tới instance nếu worker giữ lock không được giải phóng, làm cạn file descriptor hoặc gửi thông điệp lỗi liên tục. Một replica lỗi có thể ảnh hưởng toàn cụm nếu nó ghi dữ liệu sai vào database dùng chung hoặc kích hoạt tải retry quá lớn. **Ranh giới tiến trình/replica giảm một số loại lan truyền lỗi, nhưng không thay thế thiết kế an toàn cho trạng thái và phụ thuộc chung.**

## 13. Cấu hình, identity và triển khai

### Cấu hình trong multi-process application

Các worker thường nhận một phần cấu hình từ tiến trình điều phối hoặc đọc chung nguồn cấu hình. Cần xác định:

- Worker có dùng cùng cấu hình hay có tham số riêng?
- Thay đổi cấu hình có áp dụng ngay hay cần tạo worker mới?
- Worker có cùng danh tính/quyền hay chạy với quyền thấp hơn?
- Tài nguyên riêng của worker được giới hạn ra sao?

### Cấu hình giữa các replicas

Các replica cùng vai trò thường dùng một cấu hình logic chung nhưng cần những giá trị định danh riêng, ví dụ instance ID, hostname, zone, port hoặc giới hạn tài nguyên. Không nên gán cùng một định danh duy nhất cho tất cả replica nếu hệ thống dùng nó để quản lý lease, log hay trạng thái.

| Thuộc tính | Một instance nhiều tiến trình | Nhiều replica |
| --- | --- | --- |
| Cấu hình chức năng | Có thể được chia sẻ trong instance | Thường cùng hợp đồng cấu hình, có thể khác theo môi trường/zone |
| Process ID | Mỗi process riêng | Mỗi process riêng trong từng replica |
| Instance ID | Dùng chung cho các process thuộc instance | Riêng cho từng replica/instance |
| Identity/quyền | Có thể phân quyền riêng giữa supervisor và worker | Có thể dùng identity riêng từng replica hoặc cùng service identity theo chính sách |
| Vòng đời | Supervisor có thể quản lý worker | Bộ điều phối quản lý từng replica |

### Triển khai và nâng cấp

Một ứng dụng nhiều tiến trình có thể được nâng cấp như một đơn vị: dừng instance, thay binary, tạo lại các worker. Một hệ thống nhiều replica có thể nâng cấp lần lượt từng replica (*rolling update*) để duy trì khả năng phục vụ.

Tuy nhiên, nâng cấp nhiều replica cần quan tâm **tương thích giữa các phiên bản chạy đồng thời**. Trong thời gian rollout, replica cũ và mới có thể cùng truy cập một schema hoặc message format. Thay đổi phá vỡ tương thích phải có chiến lược chuyển đổi theo giai đoạn.

## 14. Quan sát và giám sát đúng cấp

Để hiểu hệ thống, cần thu thập dữ liệu ở cả cấp process và cấp instance.

| Cấp quan sát | Chỉ số/log hữu ích | Câu hỏi trả lời |
| --- | --- | --- |
| **Process** | PID, CPU, RSS, thread count, file descriptor, exit code | Tiến trình nào tốn tài nguyên hoặc kết thúc? |
| **Worker** | Số job đang chạy, queue depth, thời gian xử lý, lỗi theo worker | Worker pool có phân phối đều không? |
| **Instance/replica** | Instance ID, readiness, request rate, error rate, latency | Replica nào đang phục vụ tốt hoặc bị lỗi? |
| **Toàn ứng dụng/dịch vụ** | Tổng throughput, tỷ lệ lỗi, saturation, số replica sẵn sàng | Hệ thống có đáp ứng mục tiêu dịch vụ không? |
| **Phụ thuộc dùng chung** | DB connections, queue lag, cache hit rate, downstream latency | Điểm nghẽn nằm ở ứng dụng hay dịch vụ ngoài? |

Log nên có trường nhận diện phù hợp:

```text
service=orders-api
instance_id=orders-replica-b
process_role=worker
pid=5278
request_id=req-8f2
event=job_completed
```

Đây là ví dụ log khái niệm. Không nên dùng PID làm khóa duy nhất lâu dài; PID có thể tái sử dụng. Khi truy vết qua restart hoặc rollout, instance ID và request/job ID giúp nối các sự kiện tốt hơn.

## 15. Các tình huống dễ nhầm

### Tình huống A — một ứng dụng có tám PID

Một ứng dụng server tạo một supervisor và bảy worker. Cả tám PID cùng thuộc một instance được triển khai và quản lý như một đơn vị. Đây là **một ứng dụng nhiều tiến trình**, không phải tám replica.

### Tình huống B — bốn replica, mỗi replica một PID

Một API được deploy thành bốn instance, mỗi instance có một process server. Đây là **bốn replica**. Chúng có thể chạy trên bốn host hoặc cùng một host, tùy cấu hình.

### Tình huống C — ba replica, mỗi replica có supervisor và worker

Có ba instance logic. Mỗi instance tạo một supervisor và ba worker, tổng cộng mười hai process. Đây đồng thời là **nhiều replica** và **kiến trúc nhiều tiến trình bên trong mỗi replica**.

### Tình huống D — trình duyệt có nhiều process

Một ứng dụng trình duyệt có thể tách giao diện, nội dung trang, GPU hoặc tiện ích thành nhiều process để cách ly và bảo mật. Các process đó không nhất thiết là nhiều bản sao độc lập của ứng dụng trình duyệt; chúng có thể là thành phần của cùng một instance trình duyệt.

### Tình huống E — chạy cùng executable hai lần

Khởi chạy cùng một executable hai lần tạo ra hai tiến trình. Nhưng để gọi là hai replica của một dịch vụ, cần biết chúng có cùng vai trò phục vụ, vòng đời và hợp đồng triển khai hay chỉ là hai lần chạy riêng cho hai tác vụ khác nhau.

**Tên executable giống nhau hoặc cùng một binary không đủ để kết luận là replica.** Phải xét mục đích và cách vận hành.

## 16. Câu hỏi chẩn đoán khi thiết kế hoặc vận hành

Khi thấy nhiều PID, hãy lần lượt hỏi:

1. **Các PID thuộc instance nào?** Có instance ID, process group, container hoặc supervisor nào quản lý chúng không?
2. **Vai trò của mỗi process là gì?** Worker, điều phối, plugin host, tác vụ nền hay một server độc lập?
3. **Chúng phối hợp với nhau bằng gì?** IPC, shared memory, queue, socket hay database?
4. **Có bao nhiêu instance cùng vai trò?** Load balancer/service discovery có quản lý chúng không?
5. **Trạng thái nằm ở đâu?** Trong RAM từng process, bộ nhớ chia sẻ, file cục bộ hay dịch vụ dữ liệu chung?
6. **Nếu một PID chết thì điều gì xảy ra?** Supervisor tạo lại worker, instance bị restart hay replica bị loại khỏi phục vụ?
7. **Nếu một host chết thì còn bao nhiêu replica?** Các replica có phân tán failure domain không?
8. **Tài nguyên dùng chung có va chạm không?** Cổng, file, lock, job định kỳ, database connection và quota đã được thiết kế chưa?

### Chẩn đoán một ví dụ

Một host hiển thị mười hai PID có cùng tên executable. Người vận hành nghĩ rằng đang có mười hai replica. Kiểm tra thêm cho thấy ba nhóm PID, mỗi nhóm có một supervisor và ba worker. Mỗi nhóm có một instance ID và một endpoint được load balancer đăng ký.

Kết luận đúng là **ba replica, mỗi replica gồm bốn tiến trình**. Số mười hai là tổng process count; số ba mới là replica count. Hai con số trả lời hai câu hỏi vận hành khác nhau.

## 17. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Một PID là một bản sao ứng dụng.» | PID định danh process; một instance có thể có nhiều PID. |
| «Nhiều PID cùng tên nghĩa là nhiều replica.» | Chúng có thể là worker hoặc thành phần của một instance. |
| «Một replica chỉ được có một process.» | Một replica có thể chứa supervisor, worker và process hỗ trợ. |
| «Nhiều process tự động chia sẻ dữ liệu.» | Mỗi process thường có không gian địa chỉ riêng; chia sẻ cần IPC hoặc cơ chế được thiết lập. |
| «Nhiều replica tự động chia sẻ session.» | Bộ nhớ của replica riêng biệt; cần external state, affinity hoặc cơ chế đồng bộ. |
| «Thêm worker luôn tương đương thêm replica.» | Worker tăng năng lực bên trong instance; replica tăng số instance phục vụ. |
| «Một worker chết thì toàn ứng dụng chắc chắn chết.» | Supervisor và kiến trúc có thể cách ly, tạo lại worker; còn tùy trạng thái và lỗi chung. |
| «Một replica chết thì dịch vụ chắc chắn vẫn hoạt động.» | Cần replica còn lại, capacity, load balancing và phụ thuộc chung còn tốt. |
| «Hai lần chạy cùng binary luôn là hai replica.» | Chúng có thể là hai tác vụ độc lập; phải xét vai trò và hợp đồng triển khai. |
| «Cùng dùng một database nghĩa là cùng một instance.» | Nhiều instance độc lập có thể cùng dùng một dịch vụ dữ liệu. |

## 18. Tự kiểm tra

**Câu 1.** Một ứng dụng tạo một tiến trình quản lý và sáu worker process. Có bao nhiêu process? Có thể kết luận có bao nhiêu replica không?

**Câu 2.** Một dịch vụ có ba replica; mỗi replica chạy một supervisor và hai worker. Tổng số process là bao nhiêu, chưa tính tiến trình hạ tầng khác?

**Câu 3.** Hai process có cùng PID trên hai host khác nhau. Có thể kết luận chúng là cùng một process không?

**Câu 4.** Một ứng dụng nhiều tiến trình cần worker đọc cùng dữ liệu. Việc chúng cùng thuộc một instance có tự động làm chúng chia sẻ heap không?

**Câu 5.** Một dịch vụ có nhiều replica nhưng lưu session chỉ trong RAM mỗi replica. Khi request tiếp theo được chuyển sang replica khác, vấn đề gì có thể xảy ra?

**Câu 6.** Một host có đủ CPU để tăng worker nhưng database đã quá tải. Thêm worker hoặc replica có chắc cải thiện throughput không?

**Câu 7.** Một ứng dụng trình duyệt có nhiều process cho nội dung trang và GPU. Có thể gọi mỗi process là một replica của trình duyệt không?

### Gợi ý đáp án

1. Có **7 process**. Chưa đủ dữ kiện để kết luận số replica; nếu cả nhóm thuộc một instance ứng dụng thì có thể chỉ là **1 instance**.
2. Mỗi replica có 3 process; ba replica có **9 process**.
3. **Không.** PID có phạm vi quản lý của host/namespace; cần thêm định danh host/namespace và thời điểm.
4. **Không.** Các process thường có không gian địa chỉ riêng; cần IPC, shared memory hoặc một nguồn dữ liệu chung.
5. Replica khác có thể không tìm thấy session trong RAM của nó; cần externalize, đồng bộ hoặc định tuyến phiên có kiểm soát.
6. **Không chắc.** Database là điểm nghẽn dùng chung; thêm worker/replica có thể tăng cạnh tranh và làm throughput giảm.
7. **Không nhất thiết.** Các process đó thường là thành phần của cùng một instance trình duyệt, không phải các bản sao độc lập cùng cung cấp dịch vụ.

## 19. Ghi nhớ

Hãy phân biệt theo đúng đơn vị:

- **Process** trả lời: «Hệ điều hành đang quản lý đơn vị thực thi nào?»
- **Instance/replica** trả lời: «Có bao nhiêu lần triển khai logic đang cung cấp vai trò ứng dụng này?»
- **Worker** trả lời: «Thành phần nào đang xử lý một phần công việc?»
- **Thread** trả lời: «Có những luồng thực thi nào bên trong một process?»

Một ứng dụng nhiều tiến trình dùng nhiều process để chia trách nhiệm và phối hợp bên trong một instance. Nhiều bản sao ứng dụng tạo nhiều instance cùng vai trò để phân phối tải, mở rộng và tăng khả năng sẵn sàng. Một replica có thể lại gồm nhiều process; do đó, muốn hiểu kiến trúc phải xem **cả cấu trúc bên trong instance lẫn số instance đang hoạt động**.

Trong phạm vi **runtime của chương trình và phần mềm nói chung**, phân biệt này giúp đếm đúng đơn vị mở rộng, đặt đúng ranh giới trạng thái, cấu hình giao tiếp và xử lý sự cố. Nó cũng giúp tránh suy luận từ số PID hoặc tên executable khi thiết kế, triển khai và giám sát hệ thống.
