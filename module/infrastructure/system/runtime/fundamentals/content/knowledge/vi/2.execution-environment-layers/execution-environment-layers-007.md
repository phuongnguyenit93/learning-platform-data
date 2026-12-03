# Môi trường máy vật lý, máy ảo hệ thống và container

Một chương trình không tự chạy trong khoảng trống. Nó cần CPU để thực thi chỉ lệnh, bộ nhớ để lưu trạng thái, các dịch vụ hệ điều hành để mở tệp hay gửi dữ liệu qua mạng và một môi trường phù hợp để nạp mã, xử lý lỗi, quản lý tiến trình. Trong thực tế, chương trình có thể chạy trực tiếp trên **máy vật lý**, bên trong **máy ảo hệ thống** hoặc bên trong **container**. Ba cách bố trí này ảnh hưởng đến quyền truy cập tài nguyên, mức độ cô lập, cách triển khai, khắc phục sự cố và giới hạn của chương trình.

Đây là bài thuộc chương **Các lớp môi trường** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Từ *runtime* trong module chỉ **cơ chế hỗ trợ chương trình/phần mềm khi đang thực thi nói chung**, không thuộc riêng một ngôn ngữ lập trình. Khi bài đề cập *container runtime* hoặc *runtime của máy ảo*, đó là tên những thành phần hạ tầng riêng, cần phân biệt với **runtime của ứng dụng**.

Sau bài học, bạn có thể:

- Vẽ đường đi từ ứng dụng đến hệ điều hành và phần cứng trong ba môi trường.
- Giải thích máy ảo hệ thống **ảo hóa một máy**, còn container chủ yếu **cô lập các tiến trình trong phạm vi cơ chế của hệ điều hành**.
- Xác định hệ điều hành nào cung cấp kernel, ai quản lý CPU, bộ nhớ, tệp và mạng.
- Phân biệt khả năng đóng gói, tính di động, mức cô lập và chi phí vận hành của các cách triển khai.
- Phân tích lỗi thực tế theo các lớp: ứng dụng → runtime ứng dụng → môi trường thực thi → hệ điều hành → phần cứng.

## 1. Ba khái niệm trước khi so sánh

### 1.1. Máy vật lý, máy ảo hệ thống và container là gì?

**Máy vật lý** (*physical machine*) là thiết bị máy tính thực với CPU, RAM, thiết bị lưu trữ, giao diện mạng và các thành phần khác. Khi nói **chạy trực tiếp trên máy vật lý** trong ngữ cảnh triển khai phần mềm thông thường, ta thường hình dung hệ điều hành được cài trên máy và chương trình chạy như tiến trình của hệ điều hành đó. Trường hợp phần mềm nhúng chạy không có hệ điều hành đầy đủ cũng tồn tại, nhưng không phải mô hình chính của ví dụ ở bài này.

**Máy ảo hệ thống** (*system virtual machine*, gọi tắt là **VM**) là môi trường được cung cấp một tập **phần cứng ảo** đủ để khởi động và chạy một hệ điều hành khách (*guest operating system*). Một thành phần gọi là **hypervisor** quản lý việc tạo và thực thi những máy ảo đó trên phần cứng nền. Mỗi VM thường có kernel, hệ tiến trình, cấu hình và không gian quản trị hệ điều hành của chính nó.

**Container** là một cách chạy một hoặc nhiều tiến trình trong môi trường được **cô lập ở mức hệ điều hành**, với không gian nhìn thấy tiến trình, mạng, hệ thống tệp và các giới hạn tài nguyên được thiết lập theo cơ chế của nền tảng. Với container Linux thông dụng, các tiến trình bên trong **dùng chung kernel Linux của môi trường host đang chạy chúng**; container có thể kèm thư viện, công cụ và hệ thống tệp riêng, nhưng không khởi động một kernel Linux riêng cho từng container.

> Hãy phân biệt **đơn vị được cô lập**: máy ảo thường là một **hệ điều hành khách**, còn container thường là một **nhóm tiến trình**.

### 1.2. Những thuật ngữ dễ bị dùng lẫn

| Thuật ngữ | Ý nghĩa trong bài |
|---|---|
| **Host** | Môi trường chủ cung cấp tài nguyên cho VM hoặc container; tùy ngữ cảnh có thể là máy vật lý, hệ điều hành host hoặc một VM khác. |
| **Guest OS** | Hệ điều hành chạy bên trong một VM, có kernel riêng, thực hiện các chức năng hệ điều hành từ góc nhìn VM. |
| **Hypervisor** | Thành phần ảo hóa và phân phối tài nguyên máy để tạo, chạy, cô lập các VM. |
| **Container image** | Gói mẫu chứa các lớp hệ thống tệp và metadata cần thiết để khởi tạo container; bản thân image chưa phải là một tiến trình đang chạy. |
| **Container engine/runtime** | Thành phần hạ tầng tạo, cấu hình và chạy container, bao gồm các thao tác thiết lập cô lập và vòng đời tiến trình theo nền tảng. |
| **Runtime ứng dụng** | Cơ chế hỗ trợ thực thi mã và hoạt động của chương trình, ví dụ nạp/thực thi mã, cấp phát bộ nhớ, xử lý lỗi hoặc điều phối tác vụ. Nó có thể tồn tại bên trong cả ba môi trường. |
| **Kernel** | Phần lõi hệ điều hành xử lý nhiều tác vụ như tiến trình, bảo vệ bộ nhớ, điều khiển thiết bị và lời gọi hệ thống. |

Nói “ứng dụng chạy trên container runtime” mới xác định được **một phần hạ tầng khởi chạy**. Để hiểu chương trình thực thi ra sao, còn cần biết runtime ứng dụng, kernel, cấu hình giới hạn tài nguyên và tầng máy bên dưới.

## 2. Chạy chương trình trên máy vật lý

Trong cấu hình thông thường, hệ điều hành được cài và khởi động trên máy vật lý; những tiến trình ứng dụng được kernel của hệ điều hành đó quản lý. Một mô hình rút gọn:

```text
┌─────────────────────────────────────────────────┐
│ Ứng dụng + thư viện/runtime ứng dụng             │
├─────────────────────────────────────────────────┤
│ Hệ điều hành trên máy (kernel, driver, dịch vụ)  │
├─────────────────────────────────────────────────┤
│ CPU, RAM, bộ lưu trữ, card mạng và phần cứng     │
└─────────────────────────────────────────────────┘
```

Khi ứng dụng đọc một tệp, nó dùng API phù hợp. API có thể đi qua một hoặc nhiều thư viện rồi yêu cầu kernel đọc dữ liệu từ hệ thống tệp và thiết bị lưu trữ. Khi cần thêm bộ nhớ, bộ cấp phát ở tầng chương trình và cơ chế quản lý bộ nhớ ảo của hệ điều hành phối hợp với nhau. Hệ điều hành lập lịch luồng chạy trên CPU, quản lý trang nhớ, kiểm soát truy cập thiết bị, phân quyền và thông báo lỗi hệ thống.

### 2.1. Những đặc điểm cần nắm

- **Đường đi hạ tầng tương đối trực tiếp:** thường không có lớp ảo hóa một hệ điều hành khách ở giữa hệ điều hành đang chạy và phần cứng. Tuy vậy, các lớp như driver, firmware, thư viện và bộ quản lý bộ nhớ vẫn tồn tại.
- **Tài nguyên vật lý hữu hạn:** các ứng dụng và dịch vụ trên cùng hệ điều hành phải chia sẻ tài nguyên máy. Một tiến trình dùng quá nhiều CPU, RAM hoặc I/O có thể ảnh hưởng tiến trình khác.
- **Đơn vị quản trị là máy và hệ điều hành:** cập nhật kernel, cấu hình driver, bố trí thiết bị và bảo trì phần cứng thường là công việc của bên quản trị máy.
- **Cô lập cơ bản theo tiến trình/người dùng/quyền:** hệ điều hành có các cơ chế bảo vệ tiến trình, nhưng hai ứng dụng trên cùng host vẫn chia sẻ kernel và các dịch vụ của host.

**Ví dụ:** một dịch vụ xử lý ảnh được cài trực tiếp trên máy có 16 GiB RAM. Nó không mặc nhiên sở hữu toàn bộ 16 GiB vì hệ điều hành và dịch vụ khác vẫn cần bộ nhớ. Nếu ứng dụng yêu cầu cấp phát vượt quá giới hạn khả dụng, thao tác có thể thất bại hoặc bị hệ thống can thiệp theo chính sách nền tảng. Việc chương trình chạy trực tiếp trên máy vật lý không bảo đảm nó luôn nhanh hoặc không gặp tranh chấp tài nguyên.

### 2.2. Khi nào mô hình này có ý nghĩa?

Môi trường vật lý có thể phù hợp khi công việc cần truy cập phần cứng chuyên biệt, yêu cầu kiểm soát hệ điều hành và driver rất chặt chẽ, hoặc muốn hạn chế tầng quản lý bổ sung. Đổi lại, triển khai nhiều ứng dụng độc lập có thể cần thêm cơ chế quản lý phụ thuộc, phân quyền, giới hạn tài nguyên và xử lý xung đột phiên bản. Hạ tầng máy vật lý vẫn có thể chạy **hypervisor** hoặc **container**; “máy vật lý” mô tả tầng phần cứng, không phủ định những tầng được xây phía trên.

## 3. Máy ảo hệ thống: ảo hóa một máy để chạy hệ điều hành khách

Máy ảo hệ thống cung cấp cho hệ điều hành khách một tập phần cứng có vẻ là của riêng nó: CPU ảo (*vCPU*), bộ nhớ ảo, bộ điều khiển đĩa, thiết bị mạng và những thiết bị ảo khác tùy cấu hình. Hệ điều hành khách khởi động, nạp kernel của nó và chạy các tiến trình ứng dụng bên trong VM.

```text
┌───────────────────────────┬───────────────────────────┐
│ VM A                      │ VM B                      │
│ Ứng dụng + runtime        │ Ứng dụng + runtime        │
│ Guest OS + kernel A       │ Guest OS + kernel B       │
│ CPU/RAM/đĩa/mạng ảo       │ CPU/RAM/đĩa/mạng ảo       │
├───────────────────────────┴───────────────────────────┤
│ Hypervisor và các thành phần quản lý ảo hóa           │
├───────────────────────────────────────────────────────┤
│ Máy vật lý: CPU, RAM, bộ lưu trữ, kết nối mạng         │
└───────────────────────────────────────────────────────┘
```

Sơ đồ thể hiện một kiểu triển khai khái niệm. Có hệ thống đặt hypervisor gần trực tiếp trên phần cứng; có hệ thống chạy phần mềm ảo hóa với sự hỗ trợ của hệ điều hành host.

### 3.1. Vai trò của hypervisor

Hypervisor tham gia tạo và quản lý VM, phân phối vCPU, ánh xạ bộ nhớ khách, chuyển đổi thao tác I/O sang tài nguyên thực hoặc tài nguyên ảo được cấp, đồng thời duy trì một ranh giới cô lập giữa các máy ảo.

Có hai cách phân loại thường gặp:

| Loại | Hình dung đơn giản | Điểm cần chú ý |
|---|---|---|
| **Loại 1 (bare-metal)** | Hypervisor chạy trực tiếp trên nền phần cứng với các thành phần quản lý cần thiết | Thường dùng trong hạ tầng máy chủ; chi tiết tích hợp với kernel và dịch vụ quản trị khác nhau tùy sản phẩm |
| **Loại 2 (hosted)** | Phần mềm ảo hóa hoạt động trên một hệ điều hành host | Thường thuận tiện trên máy phát triển; thao tác ảo hóa phụ thuộc thêm hệ điều hành host |

Phân loại này giúp hình dung kiến trúc nhưng không diễn tả mọi hệ thống hiện đại bằng hai sơ đồ tuyệt đối. Điều quyết định ở đây là **VM nhìn thấy phần cứng ảo và có hệ điều hành khách riêng**.

### 3.2. Chạy mã trong một VM

Ví dụ một dịch vụ nhận yêu cầu qua mạng:

1. Hạ tầng tạo VM, cấp vCPU, RAM, ổ đĩa ảo và giao diện mạng ảo.
2. VM khởi động **guest OS** với kernel, dịch vụ hệ thống và cấu hình mạng của nó.
3. Bên trong VM, người quản trị hoặc hệ thống triển khai cài ứng dụng cùng các thư viện/runtime cần dùng.
4. Ứng dụng gọi API của **guest OS**. Kernel khách quản lý tiến trình, tệp, socket và bộ nhớ theo góc nhìn của VM.
5. Những thao tác cần đến tài nguyên thật được thực hiện qua cơ chế ảo hóa, thiết bị ảo, driver và tầng host/hypervisor phù hợp.

Từ góc nhìn của ứng dụng, nhiều thao tác giống như trên máy vật lý: mở tệp, tạo luồng, cấp phát bộ nhớ, gửi gói mạng. Tuy nhiên, **một lớp cấp phát và quản lý tài nguyên khác** nằm phía dưới guest OS. Nếu guest OS thấy 4 vCPU và 4 GiB RAM, đó là cấu hình tài nguyên được trình bày cho VM, không phải toàn bộ phần cứng máy chủ.

### 3.3. Sự độc lập và giới hạn của VM

VM có thể tạo ranh giới cô lập mạnh hơn so với các nhóm tiến trình chỉ chia sẻ một kernel, bởi mỗi VM có kernel và môi trường hệ điều hành riêng. Điều này hỗ trợ thử nghiệm, chạy nhiều phiên bản hệ điều hành, tách công việc và thiết lập chính sách quản trị khác nhau.

Nhưng sự độc lập này **không tuyệt đối**:

- Các VM vẫn dùng tài nguyên phần cứng vật lý chung và phụ thuộc hypervisor hoặc tầng máy chủ.
- Nếu host hết CPU, RAM, I/O hoặc gặp sự cố, nhiều VM có thể bị ảnh hưởng cùng lúc.
- Cấu hình mạng, lưu trữ chia sẻ và thiết lập bảo mật có thể tạo ra những điểm phụ thuộc chung.
- VM không bảo đảm chạy được mọi kiến trúc CPU hay mọi hệ điều hành; mức hỗ trợ phụ thuộc hypervisor, kiến trúc máy và khả năng mô phỏng nếu có.

### 3.4. Ổ đĩa ảo, snapshot và vòng đời

VM thường có một hay nhiều ổ đĩa ảo, được lưu dưới dạng tệp ảnh hoặc một cơ chế lưu trữ khối do hạ tầng cung cấp. Tùy cấu hình, dữ liệu trong ổ ảo có thể tồn tại sau khi tắt và khởi động lại VM. Cần phân biệt **đĩa ảo được giữ lại** với **đĩa tạm bị hủy cùng phiên VM**.

Một số nền tảng hỗ trợ snapshot hay sao chép trạng thái VM. Snapshot có thể hữu ích cho kiểm thử và khôi phục, nhưng **không mặc nhiên thay thế sao lưu dữ liệu**: trạng thái bộ nhớ, ghi tệp đang dở và tính nhất quán của ứng dụng/giao dịch phải được tính riêng. Khả năng di chuyển VM giữa máy chủ cũng phụ thuộc thiết bị, mạng, storage, tương thích CPU và tính năng hạ tầng.

## 4. Container: cô lập tiến trình trên nền kernel được chia sẻ

Một container thông thường là nhóm tiến trình được khởi chạy trong các phạm vi cô lập, với hệ thống tệp và cấu hình chạy đã chuẩn bị. Container **không cần khởi động một guest OS đầy đủ riêng cho mỗi bản chạy**. Với Linux containers, các tiến trình bên trong cùng sử dụng kernel Linux của host nơi chúng thực sự chạy.

```text
┌──────────────────────────┬──────────────────────────┐
│ Container A              │ Container B              │
│ Tiến trình ứng dụng      │ Tiến trình ứng dụng      │
│ Runtime ứng dụng         │ Runtime ứng dụng         │
│ Thư viện + hệ thống tệp  │ Thư viện + hệ thống tệp  │
│ Cấu hình cô lập A        │ Cấu hình cô lập B        │
├──────────────────────────┴──────────────────────────┤
│ Kernel của hệ điều hành host (được dùng chung)      │
├─────────────────────────────────────────────────────┤
│ Máy vật lý hoặc máy ảo đóng vai trò host            │
└─────────────────────────────────────────────────────┘
```

Sơ đồ bỏ qua container engine và những dịch vụ quản lý bên cạnh để nhấn mạnh **đường thực thi của tiến trình**: chương trình trong container vẫn tương tác với kernel của môi trường host. Engine/runtime của container tham gia chuẩn bị, khởi chạy và quản lý vòng đời, nhưng không nhất thiết xử lý từng lời gọi hệ thống của ứng dụng.

### 4.1. Container được cô lập bằng cách nào?

Trong môi trường Linux, có ba nhóm cơ chế quan trọng:

| Cơ chế | Chức năng khái quát | Ví dụ quan sát |
|---|---|---|
| **Namespaces** | Tạo các góc nhìn riêng đối với một số tài nguyên hệ điều hành | Tiến trình trong container nhìn thấy cây PID, giao diện mạng hoặc hệ thống tệp theo phạm vi được cấu hình |
| **Control groups (cgroups)** | Theo dõi, phân phối hoặc đặt giới hạn tài nguyên cho nhóm tiến trình | Giới hạn CPU, bộ nhớ, I/O và số tiến trình trong những cấu hình hỗ trợ |
| **Quyền và chính sách bảo mật** | Thu hẹp quyền sử dụng khả năng của kernel và tài nguyên host | Giới hạn Linux capabilities, bộ lọc system call, chính sách kiểm soát truy cập, ánh xạ định danh người dùng |

Không phải cứ tạo container là tất cả cơ chế bảo mật đều đã được cấu hình tối ưu. Mức cô lập thực tế phụ thuộc cấu hình, kernel, engine, quyền chạy và các cơ chế bảo vệ được bật. Một container được chạy với đặc quyền cao, chia sẻ namespace host hoặc gắn các tài nguyên nhạy cảm có thể có ranh giới cô lập yếu hơn.

**Ví dụ về PID:** tiến trình chính trong container có thể được nhìn nhận là PID 1 **trong PID namespace của nó**, dù nó có PID khác khi quan sát từ host. Vì thế, các thao tác về tín hiệu, tiến trình con và dọn dẹp tiến trình cần được hiểu theo môi trường của container.

**Ví dụ về mạng:** một container có thể có giao diện và bảng định tuyến trong network namespace riêng. Muốn dịch vụ được truy cập từ bên ngoài, thường cần cấu hình kết nối mạng, chuyển tiếp cổng, proxy hoặc cơ chế phù hợp. Không nên hiểu “ứng dụng đang lắng nghe trên một cổng trong container” là “mọi máy bên ngoài đều truy cập được cổng đó”.

### 4.2. Image và container đang chạy

Một **container image** thường đóng gói cây hệ thống tệp và thông tin cấu hình: tệp chương trình, thư viện cần thiết, lệnh khởi động, biến môi trường mặc định và metadata khác. Nhiều định dạng image lưu nội dung thành các lớp có thể tái sử dụng.

Từ image, engine có thể tạo nhiều **container instance** độc lập. Mỗi instance là trạng thái chạy của một nhóm tiến trình với cấu hình và lớp ghi riêng tùy nền tảng.

```mermaid
flowchart LR
    I["Image: mã, thư viện, cấu hình"] --> C1["Container A: tiến trình + trạng thái riêng"]
    I --> C2["Container B: tiến trình + trạng thái riêng"]
    C1 --> K["Kernel của môi trường host"]
    C2 --> K
```

Image có thể chứa hệ thống tệp giống một bản phân phối Linux, nhưng **không mang theo kernel Linux riêng được khởi động cho mỗi container**. Câu nói “container không có hệ điều hành” cũng dễ gây hiểu sai: container không có một **guest kernel riêng**, trong khi nó vẫn dùng các API hệ điều hành và có thể mang thư viện, tiện ích ở tầng người dùng.

### 4.3. Bộ nhớ, CPU, lưu trữ và mạng trong container

- **CPU và bộ nhớ:** tiến trình trong container vẫn được kernel host lập lịch và quản lý. Giới hạn container, nếu được áp dụng, có thể thấp hơn tổng tài nguyên host. Vượt giới hạn bộ nhớ có thể dẫn đến cấp phát thất bại hoặc tiến trình bị kết thúc theo chính sách môi trường.
- **Hệ thống tệp:** image tạo nội dung ban đầu. Lớp ghi của container thường gắn với vòng đời instance và không nên coi là nơi lưu dữ liệu bền vững nếu hệ thống triển khai có thể xóa/tạo lại instance. Dữ liệu cần giữ phải được đưa vào volume, cơ sở dữ liệu hoặc hệ thống lưu trữ có hợp đồng rõ ràng.
- **Mạng:** network namespace và driver mạng quyết định địa chỉ, đường định tuyến và khả năng nhìn thấy nhau giữa các tiến trình/container; cổng công bố ra host là một cấu hình riêng.
- **Tiến trình và tín hiệu:** chương trình có thể nhận tín hiệu dừng và cần thoát đúng quy trình; nếu bị cưỡng chế kết thúc, mã dọn dẹp không được bảo đảm chạy.

Cần lưu ý rằng giới hạn container và việc hiển thị số CPU/RAM cho ứng dụng có thể khác nhau tùy nền tảng. Ứng dụng nên dựa trên những giới hạn được cung cấp có hiệu lực đối với nó, thay vì giả định mọi thông số đọc từ máy đều tương ứng tài nguyên nó có thể tiêu thụ.

### 4.4. Container có thật sự “chạy trên mọi hệ điều hành”?

Không. Image và chương trình phải tương thích với **kiến trúc CPU**, **giao diện hệ thống** và môi trường thực thi liên quan. Một tiến trình Linux thường cần kernel cung cấp các cơ chế và system call tương thích với Linux. Một máy chạy hệ điều hành khác có thể cung cấp Linux container bằng cách vận hành một **VM Linux** bên dưới công cụ quản lý container; khi đó, tiến trình container chia sẻ **kernel của VM Linux**, không trực tiếp dùng kernel của hệ điều hành desktop khác.

Tương tự, một môi trường container Windows sử dụng những cơ chế cô lập và tương thích của Windows; không thể giả định image được xây cho Linux hoạt động như một tiến trình Windows native chỉ nhờ gắn nhãn “container”.

**Tính di động của container** là khả năng mang cấu hình và các phụ thuộc được đóng gói sang **một môi trường tương thích**, không phải xóa bỏ mọi khác biệt về kernel, CPU, mạng, lưu trữ, quyền hay thiết bị.

### 4.5. Phân biệt container runtime với runtime ứng dụng

Giả sử một container chạy dịch vụ xử lý tệp:

1. **Container engine/runtime** nhận cấu hình và image, chuẩn bị hệ thống tệp, phạm vi cô lập, tài nguyên rồi khởi chạy tiến trình.
2. **Runtime ứng dụng**, nếu chương trình cần, nạp mã, quản lý vùng nhớ hoặc hỗ trợ hoạt động của chính chương trình.
3. **Kernel host** thực hiện các chức năng hệ điều hành như lập lịch tiến trình, quản lý bộ nhớ ảo, tệp và socket.
4. **Ứng dụng** quyết định thuật toán xử lý tệp, xử lý lỗi nghiệp vụ và quản lý trạng thái.

Cả hai từ “runtime” cùng xuất hiện nhưng trả lời hai câu hỏi khác nhau: **ai khởi tạo/duy trì môi trường cô lập?** và **cơ chế nào hỗ trợ mã chương trình thực thi?** Một container có thể chạy ứng dụng native chỉ cần runtime mỏng, hoặc chương trình cần môi trường thực thi phức tạp hơn.

## 5. So sánh bằng một bản đồ các lớp

Ba đường đi dưới đây lấy một chương trình có thư viện hoặc runtime ứng dụng làm ví dụ:

```mermaid
flowchart TB
    subgraph P["Chạy trực tiếp trên máy vật lý"]
        direction TB
        PA["Ứng dụng + runtime ứng dụng"] --> PO["Host OS + kernel"]
        PO --> PH["Phần cứng"]
    end
    subgraph V["Chạy trong VM hệ thống"]
        direction TB
        VA["Ứng dụng + runtime ứng dụng"] --> VO["Guest OS + kernel riêng"]
        VO --> VH["Hypervisor / ảo hóa"]
        VH --> VP["Phần cứng"]
    end
    subgraph C["Chạy trong container"]
        direction TB
        CA["Ứng dụng + runtime ứng dụng<br/>thư viện trong container"] --> CO["Kernel host được chia sẻ"]
        CO --> CH["Phần cứng hoặc VM host"]
    end
```

*Sơ đồ có tính khái niệm; trong một số cấu hình, môi trường container còn nằm bên trong VM hoặc có thêm lớp quản lý riêng.*

| Tiêu chí | Chạy trực tiếp trên máy vật lý | VM hệ thống | Container |
|---|---|---|---|
| **Đơn vị chạy chính** | Tiến trình trên OS host | Hệ điều hành khách và các tiến trình của nó | Nhóm tiến trình được cô lập |
| **Kernel của ứng dụng** | Kernel OS trên máy | Kernel guest OS riêng cho VM | Kernel của host đang chạy container |
| **Nền phần cứng nhìn thấy** | Thiết bị thực được OS trình bày | Thiết bị ảo do hạ tầng trình bày | Tài nguyên OS/kernels được phân phạm vi; không cần một bộ phần cứng ảo đầy đủ |
| **Khởi tạo** | Khởi động OS và ứng dụng | Cần khởi động guest OS (trừ khi đã chạy sẵn) rồi ứng dụng | Chuẩn bị cô lập và khởi động tiến trình; thường không phải boot guest OS |
| **Bộ nhớ** | Chia sẻ tài nguyên host theo quản lý OS | Được phân bổ/cấu hình cho VM, sau đó guest OS quản lý tiếp | Kernel host quản lý; có thể có hạn mức cho nhóm tiến trình |
| **Hệ thống tệp** | Dùng FS của host theo quyền và mount | Dùng FS của guest trên storage ảo/được gắn | Dùng FS theo mount/image/volume được cấu hình |
| **Mạng** | Theo mạng của host | Theo thiết bị mạng ảo và mạng của guest | Theo network namespace và thiết lập mạng/container |
| **Cô lập** | Chủ yếu ở mức tiến trình, người dùng và OS | Ranh giới hệ thống ảo và kernel khách | Ranh giới tiến trình/tài nguyên do kernel hỗ trợ, phụ thuộc cấu hình |
| **Chi phí bổ sung** | Không cần guest OS hay container layer riêng | Có thêm quản lý VM, guest OS và thiết bị ảo | Có thêm các cơ chế cô lập/FS/network, thường không cần kernel guest riêng |
| **Tương thích** | Phụ thuộc CPU/OS và thư viện host | Phụ thuộc hỗ trợ kiến trúc/guest của hypervisor | Phụ thuộc kernel, CPU, ABI, thư viện và cấu hình môi trường phù hợp |
| **Vòng đời dữ liệu** | Theo thiết lập lưu trữ máy/ứng dụng | Theo ổ đĩa và chính sách lifecycle của VM | Phải phân biệt writable layer của instance và volume/lưu trữ ngoài |

Một số VM được tối ưu tốt và có hiệu năng gần với môi trường native cho công việc nhất định. Một số container lại có chi phí mạng, hệ thống tệp hoặc giới hạn tài nguyên đáng kể trong cấu hình cụ thể. Vì thế, **“container luôn nhanh nhất” hay “VM luôn chậm” đều là kết luận thiếu căn cứ** nếu chưa đo trên khối lượng công việc thực.

## 6. Một ứng dụng được triển khai theo ba cách

Giả sử có dịch vụ **chuyển đổi tài liệu**, nhận tệp qua mạng, đọc dữ liệu, biến đổi rồi ghi đầu ra. Dịch vụ cần CPU, RAM, thư viện xử lý tệp, quyền ghi đĩa và một cổng mạng.

### 6.1. Cài trực tiếp trên host vật lý

Người vận hành cài thư viện/runtime ứng dụng vào hệ điều hành của máy chủ, triển khai tệp chương trình, đăng ký dịch vụ và cấu hình quyền đọc/ghi. Kernel host tạo tiến trình và xử lý các thao tác I/O. Nếu nhiều dịch vụ cùng sử dụng thư viện hoặc thư mục hệ thống, việc cấu hình phụ thuộc và quyền cần tránh ảnh hưởng lẫn nhau.

### 6.2. Cài trong một VM

Người vận hành tạo VM với vCPU, RAM, dung lượng đĩa và mạng ảo, cài guest OS rồi cài dịch vụ trong đó. Dịch vụ dùng API của guest OS. Tệp đầu ra có thể được lưu ở ổ đĩa ảo hoặc một hệ thống lưu trữ ngoài. VM có thể được khởi động lại riêng; nhưng nếu ổ đĩa ảo hoặc host vật lý gặp sự cố, dữ liệu và khả năng phục vụ vẫn có thể bị ảnh hưởng.

### 6.3. Chạy trong container

Người vận hành xây image chứa mã và các phụ thuộc ở tầng người dùng, cấu hình tiến trình khởi động, cổng mạng, giới hạn tài nguyên và volume lưu đầu ra. Khi container được tạo, tiến trình ứng dụng sử dụng kernel host của môi trường container. Nếu instance bị thay mới, dữ liệu lưu bên trong lớp ghi tạm có thể không được giữ, nên tệp đầu ra cần đặt ở volume hoặc hệ thống lưu trữ phù hợp.

### 6.4. Một yêu cầu HTTP diễn ra thế nào?

Ở cả ba cách, logic nghiệp vụ có thể giống nhau:

```text
Yêu cầu từ client
    ↓
Cấu hình mạng của môi trường triển khai
    ↓
Socket của tiến trình ứng dụng
    ↓
Runtime ứng dụng / mã xử lý yêu cầu
    ↓
Đọc dữ liệu → cấp phát bộ đệm → chuyển đổi → ghi kết quả
    ↓
Kernel quản lý I/O, bộ nhớ và thực thi
    ↓
Trả phản hồi hoặc báo lỗi
```

Khác biệt chủ yếu nằm ở **kernel nào xử lý yêu cầu**, **tài nguyên được cấp phát/giới hạn ở tầng nào** và **dữ liệu/mạng được ánh xạ ra sao**:

- **Máy vật lý:** kernel của hệ điều hành cài trên máy xử lý lời gọi hệ thống.
- **VM:** kernel guest xử lý góc nhìn ứng dụng; thao tác tài nguyên đi tiếp qua tầng ảo hóa khi cần.
- **Container:** tiến trình sử dụng kernel của host thực thi container; các giới hạn và góc nhìn được áp dụng theo cấu hình cô lập.

## 7. CPU, bộ nhớ, tài nguyên và lỗi: cùng hoạt động, khác nơi giới hạn

Phạm vi runtime của chương trình liên quan chặt với bốn vấn đề: **thực thi mã, bộ nhớ, tài nguyên và lỗi**. Từng vấn đề vẫn tồn tại ở mọi môi trường, nhưng ranh giới quan sát và kiểm soát thay đổi.

### 7.1. CPU và lịch chạy

Trong máy vật lý, kernel lập lịch các luồng ứng dụng trên CPU thực. Trong VM, guest OS lập lịch luồng trên **vCPU**, còn hypervisor/host quyết định khi nào vCPU được chạy trên CPU vật lý. Trong container, các luồng vẫn được kernel host lập lịch, nhưng có thể bị phân chia hoặc hạn chế CPU theo nhóm tiến trình.

**Ví dụ:** một VM được cấu hình hai vCPU có thể thấy CPU bận 100% ở phía guest dù máy vật lý còn CPU rảnh, do ứng dụng đã sử dụng hết phần năng lực được cấp theo cấu hình hoặc do lịch cấp phát. Một container có giới hạn CPU cũng có thể gặp độ trễ do bị hạn chế thời gian chạy dù host nhìn tổng thể chưa đạt 100% CPU. Cần quan sát đúng tầng trước khi kết luận CPU vật lý đang quá tải.

### 7.2. Bộ nhớ

Một chương trình xin cấp phát bộ nhớ thông qua cơ chế runtime/thư viện của nó; kernel quản lý ánh xạ bộ nhớ ảo. Trên VM, guest OS quản lý bộ nhớ theo vùng được hạ tầng VM cung cấp và hypervisor/host còn quản lý bộ nhớ ở tầng thấp hơn. Trong container, kernel host quản lý tiến trình nhưng giới hạn cgroup hoặc cơ chế tương đương có thể giới hạn lượng bộ nhớ nhóm tiến trình được phép dùng.

**Ví dụ:** host có 32 GiB RAM, nhưng một container chỉ được cấp giới hạn 512 MiB. Dịch vụ cố giữ dữ liệu 800 MiB có thể bị thất bại hoặc bị chấm dứt theo chính sách của môi trường; việc host vẫn còn RAM vật lý không có nghĩa container được phép dùng thêm. Mặt khác, một VM cấu hình 2 GiB RAM cần được chẩn đoán theo cả guest OS và nền host/hypervisor.

### 7.3. Tệp, mạng và thiết bị

Đường dẫn giống nhau không đồng nghĩa cùng vùng lưu trữ. Tệp `/data/output.bin` có thể là:

- Tệp trên filesystem của máy vật lý.
- Tệp trong filesystem guest OS đặt trên ổ ảo của VM.
- Tệp thuộc lớp ghi hoặc volume được gắn vào container.

Tương tự, `localhost` luôn được hiểu trong **ngữ cảnh mạng của tiến trình đang thực hiện thao tác**. Trong một VM, đó thường là máy khách; trong container có network namespace riêng, đó là không gian mạng của container. Nó không tự động là `localhost` của host vật lý hay của một container khác.

Việc truy cập GPU, thiết bị lưu trữ hay thiết bị chuyên dụng cũng phụ thuộc vào khả năng expose/gán thiết bị của hệ thống tương ứng. Không thể suy ra rằng ứng dụng nhìn thấy mọi thiết bị chỉ vì phần cứng đó hiện diện trên host.

### 7.4. Lỗi và khả năng phục hồi

| Sự cố | Máy vật lý | VM | Container |
|---|---|---|---|
| Ứng dụng bị lỗi và thoát | Tiến trình dừng; dịch vụ giám sát có thể khởi động lại | Tiến trình trong guest dừng; guest OS có thể vẫn chạy | Tiến trình chính có thể làm instance kết thúc; cơ chế quản lý có thể tạo lại |
| Kernel đang phục vụ ứng dụng bị lỗi nghiêm trọng | Có thể ảnh hưởng toàn bộ OS host | Kernel guest lỗi thường ảnh hưởng VM đó; sự cố ở host/hypervisor có thể ảnh hưởng nhiều VM | Vì chia sẻ kernel host, lỗi kernel có thể ảnh hưởng nhiều container |
| Hết tài nguyên được cấp | Theo giới hạn OS/máy và tiến trình | Theo giới hạn VM/guest và tài nguyên host | Theo giới hạn container/cgroup và tài nguyên host |
| Host vật lý mất điện | Các tiến trình bị gián đoạn | Những VM phụ thuộc host cũng bị gián đoạn nếu không có cơ chế dự phòng | Những container phụ thuộc host cũng bị gián đoạn nếu không có cơ chế dự phòng |
| Dữ liệu đang ghi bị gián đoạn | Cần kiểm tra ứng dụng và bộ lưu trữ | Cần kiểm tra thêm storage của guest/VM | Cần kiểm tra writable layer/volume và lớp lưu trữ thực |

Không có mô hình nào tự bảo đảm **không mất dữ liệu, không downtime hoặc tự sửa logic ứng dụng**. Cần cơ chế dự phòng, sao lưu, kiểm soát giao dịch, theo dõi lỗi và phục hồi phù hợp, bất kể nơi triển khai.

## 8. Kết hợp nhiều lớp: container có thể nằm trong VM

Trong môi trường thực tế, ba khái niệm **không loại trừ nhau**. Một máy vật lý có thể chạy hypervisor; hypervisor tạo nhiều VM; trong mỗi VM lại có một hệ điều hành hỗ trợ container; trong các container chạy nhiều ứng dụng với runtime riêng.

```mermaid
flowchart TB
    H["Máy vật lý: CPU, RAM, storage, mạng"] --> HV["Hypervisor / tầng ảo hóa"]
    HV --> V1["VM A: guest OS + kernel A"]
    HV --> V2["VM B: guest OS + kernel B"]
    V1 --> CA1["Container A1: ứng dụng + runtime ứng dụng"]
    V1 --> CA2["Container A2: ứng dụng + runtime ứng dụng"]
    V2 --> CB1["Container B1: ứng dụng + runtime ứng dụng"]
```

Trong sơ đồ, container A1 và A2 chia sẻ **kernel A** vì cùng nằm trên VM A. Container B1 dùng **kernel B**. Kernel A và B là hai kernel khách khác nhau, dù cả hai có thể cùng dùng phần cứng vật lý thông qua hypervisor.

Một số điểm hệ quả:

1. **Cô lập theo nhiều tầng:** VM tách môi trường kernel giữa các nhóm; container phân phạm vi tiến trình và tài nguyên trong từng guest OS.
2. **Quản lý tài nguyên theo nhiều tầng:** CPU/RAM cấp cho VM giới hạn tổng năng lực có thể phân phối cho container bên trong. Đặt giới hạn container cao hơn ngân sách thực tế của VM không tạo thêm RAM vật lý.
3. **Chẩn đoán theo nhiều tầng:** ứng dụng chậm có thể do code, bộ lập lịch runtime, giới hạn container, áp lực của guest OS, hypervisor hoặc host.
4. **Lỗi lan truyền phụ thuộc tầng:** ứng dụng chết có thể chỉ ảnh hưởng một container; guest OS lỗi ảnh hưởng các container trong VM đó; host lỗi có thể ảnh hưởng nhiều VM và container.

Đây cũng là lý do có thể có **máy vật lý**, **VM** và **container** trong cùng một sơ đồ hệ thống. Chúng mô tả những tầng khác nhau của quá trình cấp môi trường thực thi.

## 9. Cô lập và bảo mật: khác ranh giới, không có môi trường nào miễn nhiễm

Hãy tách ba câu hỏi:

1. **Cái gì được cô lập?** Tiến trình, người dùng, hệ điều hành khách hay thiết bị?
2. **Cái gì được chia sẻ?** Kernel, hypervisor, phần cứng, mạng, storage, kho bí mật, tài khoản?
3. **Ai có quyền thay đổi ranh giới đó?** Quản trị host, người quản trị VM, cấu hình container, dịch vụ hạ tầng?

Trong mô hình OS chung, một số lỗi ở kernel hoặc cấu hình quyền có thể tác động tới nhiều tiến trình. Với VM, một lỗ hổng trong guest OS thường thuộc miền VM đó, nhưng vẫn tồn tại rủi ro ở hypervisor, thiết bị ảo và các dịch vụ quản lý chung. Với container, bảo vệ dựa nhiều vào kernel được chia sẻ và cấu hình namespaces, quyền, mount, system call và chính sách truy cập.

Điều quan trọng không phải là gắn nhãn “VM an toàn” hay “container kém an toàn” một cách tuyệt đối, mà là xác định **ranh giới tin cậy**, bề mặt tấn công và quyền thực tế được cấp cho ứng dụng. Một VM cấu hình quá rộng quyền hoặc có thông tin truy cập nhạy cảm vẫn có thể gây sự cố nghiêm trọng; một container chạy với đặc quyền cao có thể làm suy yếu ranh giới cô lập mong muốn.

## 10. Chọn môi trường triển khai theo yêu cầu

Không có lựa chọn tốt nhất cho mọi ứng dụng. Việc chọn máy vật lý, VM hay container liên quan đến hiệu năng, loại phần mềm, yêu cầu hệ điều hành, quyền truy cập thiết bị, độ linh hoạt vận hành và mức cô lập cần đạt.

| Yêu cầu thực tế | Hướng cần cân nhắc | Vì sao |
|---|---|---|
| Cần kiểm soát trực tiếp thiết bị chuyên dụng hoặc driver | Máy vật lý hoặc giải pháp ảo hóa có hỗ trợ gán thiết bị | Việc expose thiết bị qua các lớp có thể bị giới hạn |
| Cần chạy các hệ điều hành khách riêng biệt | VM hệ thống | Mỗi VM có môi trường kernel và quản trị OS riêng |
| Muốn tái tạo môi trường chạy ứng dụng từ image, mở rộng theo instance | Container trên host hoặc VM tương thích | Đóng gói phụ thuộc tầng người dùng, tự động tạo/hủy instance thuận tiện |
| Cần cô lập hệ điều hành giữa các miền quản trị | Cân nhắc VM hoặc mô hình có ranh giới tương đương đáp ứng yêu cầu | Khác biệt kernel là một yếu tố của ranh giới cô lập |
| Có nhiều dịch vụ chia sẻ cùng nền kernel tương thích | Container có thể thuận tiện | Không cần một guest OS đầy đủ cho từng dịch vụ |
| Muốn kết hợp tách miền vận hành và triển khai linh hoạt | VM chạy container | VM cung cấp môi trường kernel riêng, container đóng gói từng dịch vụ |
| Ứng dụng đòi hỏi kernel/CPU/thiết bị đặc thù | Kiểm tra khả năng tương thích của host, hypervisor và engine trước | Image hoặc gói cài đặt không thể bù mọi khác biệt kiến trúc |

Đừng đưa ra lựa chọn chỉ theo một chỉ số như thời gian khởi động. Cần đo trên khối lượng công việc thực, kiểm tra tính tương thích và cân nhắc cách vận hành sau triển khai, đặc biệt là quan sát lỗi, sao lưu và nâng cấp.

## 11. Quy trình phân tích khi ứng dụng chạy khác nhau giữa các môi trường

Một ứng dụng chạy tốt trên máy phát triển nhưng lỗi khi chuyển sang VM hoặc container. Thay vì kết luận ngay “runtime có vấn đề”, hãy đi qua các câu hỏi theo thứ tự:

1. **Đang chạy ở đâu?** Máy vật lý, VM, container trên máy vật lý hay container trong VM? Kernel nào thực sự phục vụ tiến trình?
2. **Mã và phụ thuộc có tương thích?** Kiến trúc CPU, định dạng tệp thực thi, thư viện cần thiết, khả năng của OS/kernel và phiên bản runtime ứng dụng có đáp ứng không?
3. **Đường dẫn và quyền có đúng góc nhìn?** Tệp xuất hiện ở filesystem nào; đã mount volume chưa; danh tính tiến trình có quyền đọc/ghi không?
4. **Mạng được cấu hình ra sao?** Tiến trình lắng nghe trên địa chỉ nào; `localhost` thuộc namespace nào; cổng có được công bố; đường định tuyến/firewall cho phép không?
5. **Tài nguyên nào đang giới hạn?** Bộ nhớ, CPU, số tiến trình, số handle, dung lượng đĩa; giới hạn nằm ở application, container, guest OS hay host?
6. **Lỗi xảy ra ở tầng nào?** Lỗi thuật toán, lỗi thư viện/runtime ứng dụng, lỗi cấp phát, kernel/guest OS, engine, hypervisor hay storage?
7. **Dữ liệu có bền vững sau khởi động lại?** Output và trạng thái đang nằm ở lớp ghi tạm, ổ đĩa ảo bền vững hay hệ thống lưu trữ ngoài?

### Tình huống A: chạy được trên VM, container báo thiếu tệp

Trong VM, dịch vụ đọc `/data/config.yml` và file tồn tại trên ổ đĩa của guest OS. Khi đưa ứng dụng vào container, đường dẫn đó chỉ tồn tại nếu image có tệp tương ứng hoặc đã gắn mount/volume phù hợp. Container có **góc nhìn hệ thống tệp riêng**, nên việc host có tệp không đủ để ứng dụng trong container nhìn thấy.

Hướng xử lý: xác định tệp phải được đóng gói vào image hay được cung cấp từ bên ngoài, cấu hình mount/secret phù hợp và kiểm tra quyền truy cập.

### Tình huống B: container chậm dù host còn CPU

Host có nhiều lõi nhưng container bị giới hạn ngân sách CPU. Trong thời điểm tải cao, các luồng của dịch vụ có thể bị hạn chế thời gian thực thi. Chỉ nhìn tổng CPU vật lý có thể khiến người điều tra bỏ sót giới hạn cgroup.

Hướng xử lý: so sánh mức dùng CPU của ứng dụng với cấu hình giới hạn và thống kê bị hạn chế (*throttling*) nếu nền tảng hỗ trợ; sau đó kiểm tra cả thuật toán và khả năng tranh chấp trên host.

### Tình huống C: VM còn chạy nhưng ứng dụng mất kết nối

VM có thể đang hoạt động bình thường, trong khi network virtual interface, route, DNS, firewall, dịch vụ đích hoặc ứng dụng gặp vấn đề. “VM đang bật” chỉ xác nhận một phần tình trạng môi trường; không chứng minh đường truyền ứng dụng thông suốt.

Hướng xử lý: kiểm tra tuần tự ứng dụng đang lắng nghe, ngăn xếp mạng của guest OS, thiết bị mạng ảo, mạng của host/hạ tầng và hệ thống đích.

### Tình huống D: tạo lại container thì dữ liệu biến mất

Ứng dụng ghi đầu ra vào writable layer của instance và hệ thống triển khai xóa rồi tạo lại container mới từ image. Instance mới không mặc nhiên nhận dữ liệu chỉ nằm trong lớp ghi của instance trước.

Hướng xử lý: phân biệt dữ liệu tạm với dữ liệu cần giữ, dùng storage bền vững và kiểm tra chính sách backup/khôi phục trước khi vận hành.

## 12. Những ngộ nhận thường gặp

| Nhận định sai hoặc thiếu | Cách hiểu chính xác |
|---|---|
| “Máy vật lý nghĩa là không thể có container hay VM.” | Máy vật lý là tầng phần cứng, phía trên có thể có OS trực tiếp, hypervisor, VM và container. |
| “VM chỉ là một tiến trình ứng dụng được đổi tên.” | VM hệ thống mô phỏng/ảo hóa một máy đủ để chạy guest OS, với kernel riêng. |
| “Container là VM thu nhỏ.” | Container Linux thông thường là nhóm tiến trình cô lập bằng cơ chế OS, chia sẻ kernel host đang chạy container. |
| “Image container chứa cả một hệ điều hành khách đang khởi động.” | Image chủ yếu chứa filesystem và cấu hình; không cần boot kernel guest riêng cho mỗi container. |
| “Container có tất cả phụ thuộc nên chạy được trên mọi máy.” | Vẫn phải tương thích CPU, kernel/API và cấu hình tài nguyên, thiết bị, mạng và storage. |
| “Docker/container engine chính là runtime của ngôn ngữ.” | Container runtime quản lý môi trường container; runtime ứng dụng hỗ trợ mã thực thi. |
| “Bên trong container có toàn quyền với host.” | Quyền thực tế tùy cấu hình; mặc định kỳ vọng cô lập, nhưng cấp đặc quyền hay mount nhạy cảm có thể mở rộng quyền đáng kể. |
| “VM và container không thể dùng cùng nhau.” | Container có thể chạy bên trong VM; đây là cách bố trí phổ biến. |
| “Host còn RAM thì ứng dụng trong container/VM chắc chắn còn RAM.” | VM hoặc container có thể có giới hạn tài nguyên riêng, nhỏ hơn tổng tài nguyên host. |
| “Chuyển sang VM/container tự động bảo toàn dữ liệu.” | Cần thiết kế vòng đời lưu trữ, volume/đĩa, backup và tính nhất quán dữ liệu cho từng môi trường. |

## 13. Tự kiểm tra cách hiểu qua một hệ thống nhiều lớp

Cho hệ thống:

```text
Máy chủ vật lý 64 GiB RAM
  └── Hypervisor
        ├── VM A: guest OS Linux, cấu hình 16 GiB RAM
        │     ├── Container A1: API, giới hạn bộ nhớ 2 GiB
        │     └── Container A2: worker, giới hạn bộ nhớ 4 GiB
        └── VM B: guest OS khác, cấu hình 8 GiB RAM
              └── Ứng dụng chạy trực tiếp trong guest OS
```

Hãy tự trả lời bốn câu hỏi rồi đối chiếu:

1. **Container A1 dùng kernel nào?** Dùng kernel Linux của **VM A**; không có kernel riêng cho A1 và không mặc nhiên dùng kernel của VM B.
2. **A1 có thể dùng toàn bộ 16 GiB RAM của VM A không?** Không thể mặc định như vậy vì A1 đã được đặt giới hạn 2 GiB; mức sử dụng thực còn phụ thuộc cách giới hạn được áp dụng.
3. **VM A và VM B có cùng kernel không?** Không. Chúng là hai guest OS độc lập ở tầng VM, dù cùng dùng phần cứng bên dưới hypervisor.
4. **Nếu máy chủ vật lý tắt đột ngột, chỉ A1 chịu ảnh hưởng?** Không. Các VM và ứng dụng phụ thuộc máy đó đều có thể bị gián đoạn nếu không có cơ chế dự phòng bên ngoài.

## 14. Tổng kết

Hãy nhớ ba đường đi cơ bản:

- **Máy vật lý:** ứng dụng và runtime của nó hoạt động trong hệ điều hành được cài trên phần cứng thực.
- **Máy ảo hệ thống:** ứng dụng hoạt động trong guest OS với kernel riêng; hypervisor hỗ trợ ảo hóa tài nguyên từ nền phần cứng.
- **Container:** ứng dụng chạy như tiến trình trong một phạm vi cô lập của hệ điều hành; trong mô hình Linux thông dụng, container chia sẻ kernel của host thực sự chạy container.

Ứng dụng vẫn cần cơ chế hỗ trợ thực thi mã, quản lý bộ nhớ, truy cập tài nguyên và xử lý lỗi ở bất kỳ môi trường nào. Điểm cần làm rõ khi thiết kế hay xử lý sự cố là **kernel nào đang phục vụ tiến trình, tầng nào đang cấp/giới hạn tài nguyên, dữ liệu tồn tại ở đâu và sự cố có thể lan tới những phần nào**. Khi xác định được bốn điều này, việc đọc sơ đồ hạ tầng và so sánh các lựa chọn triển khai trở nên chính xác hơn.
