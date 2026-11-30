# Hypervisor loại 1, loại 2 và hệ điều hành khách

## Vì sao cần hypervisor?

Một máy tính vật lý có CPU, RAM, thiết bị lưu trữ và giao diện mạng. Theo cách sử dụng truyền thống, một hệ điều hành quản lý các tài nguyên đó và chạy các chương trình của người dùng. Nhưng trong nhiều tình huống, một máy vật lý cần chạy đồng thời nhiều môi trường hệ điều hành độc lập: máy chủ có thể chia thành nhiều máy chủ ảo, nhà phát triển cần thử phần mềm trên nhiều hệ điều hành, hoặc trung tâm dữ liệu cần di chuyển workload giữa các máy vật lý.

**Ảo hóa phần cứng** cho phép tạo ra các máy tính ảo (*virtual machines – VM*) trên cùng một máy vật lý. Mỗi VM được cấp một tập tài nguyên ảo như CPU, bộ nhớ, đĩa và card mạng. Hệ điều hành chạy bên trong VM được gọi là **hệ điều hành khách** (*guest operating system*). Phần mềm quản lý việc tạo và vận hành các VM được gọi là **hypervisor** hoặc **virtual machine monitor (VMM)**.

Hypervisor điều phối quyền truy cập vào phần cứng vật lý, phân chia tài nguyên giữa các VM và duy trì ranh giới cách ly giữa chúng. Một VM có thể chạy hệ điều hành khách riêng, cài ứng dụng và cấu hình mạng như một máy tính độc lập. Các VM vẫn chia sẻ phần cứng vật lý bên dưới, vì vậy hiệu năng, mức cách ly và khả năng sẵn sàng phụ thuộc vào hypervisor, cấu hình tài nguyên và hệ thống lưu trữ/mạng.

Chủ đề này thuộc kiến thức nền tảng về hệ thống máy tính vì nó kết nối CPU, bộ nhớ, thiết bị vào/ra, hệ điều hành, lưu trữ, mạng và độ tin cậy. Hiểu hypervisor giúp giải thích vì sao nhiều hệ điều hành có thể cùng chạy trên một máy, cách tài nguyên được phân bổ và những giới hạn cần tính đến khi vận hành môi trường ảo hóa.

## Các khái niệm host, guest và hypervisor

Ba thuật ngữ thường xuất hiện khi học ảo hóa:

- **Host (máy chủ vật lý hoặc môi trường chủ):** hệ thống cung cấp phần cứng và môi trường để hypervisor hoạt động. Trong mô hình hosted, host thường là máy tính đang chạy một hệ điều hành chủ.
- **Guest (máy khách):** máy ảo và hệ điều hành chạy bên trong máy ảo. Guest có CPU, RAM, đĩa và thiết bị mạng được trình bày dưới dạng phần cứng ảo.
- **Hypervisor/VMM:** lớp quản lý VM, tạo phần cứng ảo, lập lịch CPU ảo, quản lý bộ nhớ và điều phối I/O.

Từ host có thể chỉ máy vật lý hoặc hệ điều hành chủ, tùy mô hình triển khai. Trong kiến trúc Type 1, hypervisor chạy trực tiếp trên phần cứng hoặc là lớp ảo hóa ở mức hệ thống; vẫn có thể tồn tại một phân vùng/miền quản trị có hệ điều hành để điều khiển máy chủ. Vì vậy, “bare metal” không có nghĩa là máy chủ tuyệt đối không có thành phần hệ điều hành nào.

~~~mermaid
flowchart TB
    subgraph HOST["Máy vật lý (host hardware)"]
        CPU["CPU và RAM"]
        DEV["Lưu trữ và thiết bị mạng"]
        HYP["Hypervisor / VMM"]
        subgraph VMS["Các máy ảo"]
            VM1["VM 1<br/>Guest OS A<br/>Ứng dụng"]
            VM2["VM 2<br/>Guest OS B<br/>Ứng dụng"]
            VM3["VM 3<br/>Guest OS C<br/>Ứng dụng"]
        end
        CPU --> HYP
        DEV --> HYP
        HYP --> VM1
        HYP --> VM2
        HYP --> VM3
    end
~~~

Sơ đồ biểu diễn quan hệ logic. Trên hệ thống thực tế, một số thành phần quản trị hoặc trình điều khiển thiết bị có thể chạy trong phân vùng đặc quyền hay tiến trình ở không gian người dùng; hypervisor phối hợp với chúng để phục vụ VM.

## Hypervisor loại 1 (Type 1): chạy trực tiếp trên phần cứng

**Hypervisor Type 1**, còn gọi là *bare-metal hypervisor*, hoạt động trực tiếp trên máy vật lý ở lớp nền tảng. Nó kiểm soát các tài nguyên phần cứng cần thiết để tạo và vận hành VM. Các hệ điều hành khách chạy trên phần cứng ảo do hypervisor cung cấp.

~~~mermaid
flowchart TB
    HW["Phần cứng vật lý<br/>CPU · RAM · Thiết bị"]
    HV["Hypervisor Type 1"]
    G1["VM 1<br/>Guest OS + ứng dụng"]
    G2["VM 2<br/>Guest OS + ứng dụng"]
    G3["VM 3<br/>Guest OS + ứng dụng"]
    HW --> HV
    HV --> G1
    HV --> G2
    HV --> G3
~~~

Trong mô hình này, hypervisor là lớp điều khiển trực tiếp việc ảo hóa phần cứng. Một số nền tảng có hệ điều hành quản trị hoặc phân vùng đặc quyền chạy bên cạnh hypervisor để cung cấp giao diện quản lý, trình điều khiển và dịch vụ I/O. Ví dụ:

- **VMware ESXi:** nền tảng hypervisor dành cho máy chủ, quản lý VM trên máy vật lý.
- **Microsoft Hyper-V:** kiến trúc hypervisor của Microsoft; hypervisor chạy dưới các partition, trong đó root/parent partition có quyền quản trị và cung cấp một số dịch vụ.
- **Xen:** hypervisor Type 1; miền quản trị đặc quyền thường được gọi là Dom0 và chịu trách nhiệm quản lý hệ thống cùng thiết bị theo cấu hình.
- **KVM (Kernel-based Virtual Machine):** chức năng ảo hóa được tích hợp vào nhân Linux và dùng các phần mở rộng ảo hóa của CPU. KVM thường được xếp vào Type 1 vì phần hypervisor nằm trong kernel, dù hệ thống còn có Linux host và tiến trình không gian người dùng như QEMU để quản lý thiết bị ảo.

### Đặc điểm của Type 1

- **Tích hợp ở lớp nền tảng:** hypervisor kiểm soát tài nguyên máy chủ và điều phối các VM.
- **Phù hợp cho nhiều VM và workload dài hạn:** thường được dùng trong trung tâm dữ liệu, hạ tầng đám mây riêng và máy chủ hợp nhất.
- **Quản lý tài nguyên tập trung:** có thể phân bổ vCPU, RAM, lưu trữ, mạng và chính sách ưu tiên cho nhiều VM.
- **Hỗ trợ tính năng quản trị hạ tầng:** tùy sản phẩm, có thể hỗ trợ live migration, cluster, high availability, snapshot và quản lý tập trung.
- **Yêu cầu triển khai chuyên biệt:** cần phần cứng tương thích, cấu hình lưu trữ/mạng và kiến thức vận hành nền tảng.

Type 1 thường có đường đi đến phần cứng ngắn và ít lớp hệ điều hành trung gian hơn mô hình hosted. Tuy nhiên, không thể kết luận mọi Type 1 luôn nhanh hơn mọi Type 2 trong mọi workload. Hiệu năng phụ thuộc thiết kế hypervisor, trình điều khiển, thiết bị ảo, phần cứng, cấu hình và tải thực tế.

## Hypervisor loại 2 (Type 2): chạy trên hệ điều hành chủ

**Hypervisor Type 2**, còn gọi là *hosted hypervisor*, chạy như một ứng dụng hoặc thành phần dịch vụ trên một hệ điều hành chủ thông thường. Hệ điều hành chủ quản lý thiết bị vật lý và cung cấp dịch vụ cho hypervisor. Hypervisor tạo các thiết bị ảo rồi chạy hệ điều hành khách bên trong các VM.

~~~mermaid
flowchart TB
    HW["Phần cứng vật lý<br/>CPU · RAM · Thiết bị"]
    HOSTOS["Hệ điều hành chủ (host OS)"]
    HV["Hypervisor Type 2<br/>Ứng dụng / dịch vụ"]
    G1["VM 1<br/>Guest OS + ứng dụng"]
    G2["VM 2<br/>Guest OS + ứng dụng"]
    HW --> HOSTOS
    HOSTOS --> HV
    HV --> G1
    HV --> G2
~~~

Ví dụ phổ biến:

- **Oracle VirtualBox:** ứng dụng ảo hóa máy tính để bàn, chạy trên nhiều hệ điều hành chủ.
- **VMware Workstation:** nền tảng ảo hóa hosted thường dùng trên máy tính cá nhân và máy trạm.
- **Parallels Desktop:** ứng dụng ảo hóa dành cho máy tính Mac.

### Đặc điểm của Type 2

- **Cài đặt như phần mềm trên host OS:** người dùng có thể tạo và quản lý VM từ giao diện ứng dụng.
- **Thuận tiện cho học tập và phát triển:** dễ tạo môi trường thử nghiệm, kiểm tra tương thích và chạy hệ điều hành khác trên máy cá nhân.
- **Dùng chung tài nguyên với ứng dụng host:** hypervisor phải chia sẻ CPU, RAM, lưu trữ và thiết bị với hệ điều hành chủ cùng các ứng dụng khác.
- **Có thêm lớp phụ thuộc:** lỗi, cập nhật hoặc tải cao của host OS có thể ảnh hưởng đến hypervisor và các VM.
- **Khả năng quản trị hạ tầng tùy sản phẩm:** nhiều tính năng cluster hoặc live migration của nền tảng máy chủ không phải mục tiêu chính của hypervisor desktop.

Type 2 phù hợp khi sự tiện lợi và khả năng thử nghiệm trên máy cá nhân quan trọng hơn việc quản trị một cụm máy chủ ảo hóa chuyên dụng. Người dùng vẫn cần cấp đủ CPU/RAM và dung lượng lưu trữ cho VM để host OS không bị thiếu tài nguyên.

## So sánh Type 1 và Type 2

| Tiêu chí | Type 1 (bare-metal) | Type 2 (hosted) |
|---|---|---|
| Vị trí hoạt động | Ở lớp ảo hóa nền tảng, trực tiếp trên phần cứng | Chạy trên một hệ điều hành chủ |
| Vai trò của host OS | Có thể có partition/miền quản trị riêng; không nhất thiết là OS desktop trung gian | Là nền tảng hệ điều hành cung cấp dịch vụ cho hypervisor |
| Mục tiêu phổ biến | Máy chủ, trung tâm dữ liệu, cloud, hợp nhất workload | Máy tính cá nhân, học tập, phát triển, kiểm thử |
| Quản lý phần cứng | Hypervisor và các thành phần nền tảng quản lý tài nguyên vật lý | Host OS quản lý thiết bị vật lý; hypervisor sử dụng dịch vụ của host |
| Hiệu năng | Thường có đường truy cập nền tảng trực tiếp và khả năng tối ưu cho máy chủ | Có thể có thêm chi phí do lớp host; mức chênh lệch tùy workload và sản phẩm |
| Tính năng quản trị | Thường có khả năng quản lý tập trung, cluster và HA tùy sản phẩm | Thường tập trung vào quản lý VM cục bộ |
| Ví dụ | ESXi, Xen, Hyper-V, KVM | VirtualBox, VMware Workstation, Parallels Desktop |

Cách phân loại Type 1/Type 2 là mô hình khái niệm hữu ích để hiểu vị trí của lớp ảo hóa. Một số sản phẩm có kiến trúc lai hoặc các thành phần quản trị phức tạp, nên không nên chỉ dựa vào tên gọi hoặc việc có giao diện đồ họa để phân loại. Hãy xem thành phần nào kiểm soát CPU, bộ nhớ và thiết bị vật lý, cũng như hypervisor phụ thuộc vào host OS ở mức nào.

### Chọn loại nào cho tình huống nào?

- **Phòng lab trên laptop:** Type 2 thường thuận tiện vì có thể cài phần mềm ảo hóa trên hệ điều hành đang dùng và tạo VM theo nhu cầu.
- **Máy chủ chạy nhiều dịch vụ:** Type 1 thường phù hợp vì nền tảng được thiết kế cho việc quản lý tài nguyên và VM liên tục.
- **Kiểm thử hệ điều hành hoặc phần mềm đa nền tảng:** cả hai loại đều có thể dùng; lựa chọn phụ thuộc khả năng hỗ trợ guest, thiết bị ảo và cấu hình máy.
- **Hạ tầng cần di chuyển VM và tính sẵn sàng cao:** nên chọn nền tảng máy chủ có hỗ trợ cluster, shared storage hoặc cơ chế migration/HA phù hợp.

## Hệ điều hành khách nhìn thấy gì?

Hệ điều hành khách hoạt động như thể nó đang chạy trên một máy tính có CPU, RAM, đĩa, card mạng, bộ điều khiển và firmware riêng. Hypervisor trình bày **phần cứng ảo** (*virtual hardware*) cho guest. Guest OS cài trình điều khiển tương ứng với các thiết bị ảo và quản lý tiến trình, bộ nhớ, hệ thống tệp cùng ứng dụng bên trong VM.

Ví dụ, khi tạo VM, người quản trị có thể cấu hình:

- 2 vCPU;
- 4 GiB RAM;
- một đĩa ảo dung lượng 60 GiB;
- một card mạng ảo nối vào mạng NAT hoặc bridge;
- firmware UEFI hoặc BIOS ảo;
- bộ điều khiển lưu trữ và thiết bị hiển thị ảo.

Các con số trên là cấu hình minh họa. Chúng không có nghĩa hypervisor phải dành sẵn toàn bộ tài nguyên vật lý ngay tại thời điểm tạo VM; cách cấp phát và cam kết tài nguyên tùy nền tảng.

Guest OS có thể không biết rằng nó đang chạy trong VM nếu hypervisor cung cấp môi trường tương thích. Đây là mục tiêu của **ảo hóa toàn phần (full virtualization)**: hệ điều hành khách có thể chạy mà không cần sửa mã nguồn chỉ để biết hypervisor tồn tại. Trong thực tế, guest thường có thể nhận biết môi trường ảo hóa thông qua thông tin CPUID, firmware, thiết bị hoặc driver.

### Guest OS và host OS khác nhau thế nào?

| Khía cạnh | Host OS (trong mô hình Type 2) | Guest OS |
|---|---|---|
| Phạm vi quản lý | Thiết bị vật lý và ứng dụng trên máy chủ | Thiết bị ảo được hypervisor trình bày |
| Bộ nhớ | Dùng RAM vật lý theo quản lý của host OS | Quản lý không gian địa chỉ của guest trong phần RAM được cấp cho VM |
| CPU | Lập lịch các tiến trình host, trong đó có hypervisor | Lập lịch tiến trình và luồng bên trong VM |
| Thiết bị lưu trữ | Truy cập đĩa vật lý hoặc thiết bị lưu trữ của host | Thấy đĩa ảo hoặc thiết bị lưu trữ ảo |
| Mạng | Quản lý giao diện mạng vật lý và mạng của host | Thấy card mạng ảo và cấu hình IP riêng |
| Quyền quản trị | Có quyền quản lý máy chủ vật lý trong mô hình hosted | Có quyền quản trị hệ điều hành khách, nhưng không mặc nhiên kiểm soát host |

Trong Type 1, không nhất thiết có một host OS desktop như trong Type 2. Tuy nhiên, nền tảng có thể có partition/management domain đặc quyền để quản lý hypervisor, driver và I/O. Hệ điều hành khách luôn là môi trường riêng của từng VM.

## CPU virtualization: làm thế nào nhiều guest cùng dùng CPU?

Một CPU vật lý có số lõi và luồng phần cứng hữu hạn. Hypervisor tạo ra các **CPU ảo (vCPU)** và lập lịch để các vCPU sử dụng CPU vật lý. Một VM được cấp 4 vCPU có thể nhìn thấy bốn bộ xử lý logic, nhưng điều đó không tự động có nghĩa máy vật lý dành riêng bốn lõi cho VM.

Khi guest chạy một luồng, hypervisor lên lịch vCPU tương ứng trên một lõi hoặc luồng CPU vật lý. Nhiều vCPU có thể phải luân phiên dùng chung tài nguyên nếu tổng số vCPU được cấp vượt năng lực CPU vật lý. Điều này gọi là **overcommit CPU**. Overcommit có thể tăng mức sử dụng phần cứng khi các VM không hoạt động cùng lúc, nhưng nếu nhiều VM đồng thời cần CPU, chúng sẽ tranh chấp và thời gian chờ tăng.

### Hỗ trợ ảo hóa trong CPU

Các CPU hiện đại cung cấp phần mở rộng hỗ trợ ảo hóa, ví dụ Intel VT-x và AMD-V. Chúng bổ sung chế độ thực thi và cơ chế chuyển quyền điều khiển để hypervisor có thể chạy guest với mức cách ly phù hợp.

Ở mức khái niệm:

1. Hypervisor khởi tạo VM và thiết lập trạng thái CPU ảo.
2. Khi vCPU được lập lịch, CPU vật lý chuyển vào chế độ thực thi guest.
3. Các chỉ thị thông thường của guest chạy trực tiếp trên CPU nếu được phép.
4. Một số thao tác đặc quyền hoặc sự kiện được cấu hình để gây VM exit, chuyển quyền điều khiển về hypervisor.
5. Hypervisor xử lý sự kiện, mô phỏng hoặc điều phối thao tác cần thiết, rồi có thể tiếp tục chạy guest.

Các cơ chế phần cứng giúp giảm nhu cầu mô phỏng từng chỉ thị nhạy cảm bằng phần mềm như một số kỹ thuật ảo hóa đời đầu. Tuy nhiên, VM exit và việc xử lý thiết bị vẫn có chi phí. Thiết kế tốt cố gắng giảm các lần chuyển qua lại không cần thiết.

### Ảo hóa toàn phần và paravirtualization

Có hai cách tiếp cận thường được nhắc đến:

- **Full virtualization:** hypervisor cung cấp một nền tảng phần cứng ảo đủ tương thích để guest OS có thể chạy mà không cần sửa đổi riêng cho hypervisor. CPU hỗ trợ ảo hóa và các kỹ thuật mô phỏng thiết bị giúp thực hiện mô hình này.
- **Paravirtualization:** guest OS hoặc driver của guest biết mình đang chạy trong môi trường ảo hóa và dùng giao diện đặc biệt để phối hợp với hypervisor. Cách này có thể giảm chi phí mô phỏng một số thao tác.

Nhiều nền tảng hiện đại kết hợp hai cách. Guest OS vẫn chạy gần như nguyên bản, trong khi driver paravirtualized như VirtIO cung cấp đường I/O hiệu quả hơn so với mô phỏng một thiết bị phần cứng cũ. Một driver paravirtualized không có nghĩa toàn bộ guest OS phải được viết lại.

## Ảo hóa bộ nhớ: từ địa chỉ guest đến RAM vật lý

Guest OS có hệ thống quản lý bộ nhớ riêng. Nó tạo địa chỉ ảo cho tiến trình và ánh xạ chúng sang địa chỉ vật lý mà guest nhìn thấy. Nhưng “địa chỉ vật lý” của guest vẫn là địa chỉ trong phạm vi VM, không phải địa chỉ RAM vật lý thực của máy chủ.

Trong ảo hóa bộ nhớ, có thể hình dung hai bước dịch địa chỉ:

1. **Guest virtual address (GVA) → Guest physical address (GPA):** do cơ chế quản lý bộ nhớ của guest OS và bảng trang guest thực hiện.
2. **Guest physical address (GPA) → Host physical address (HPA):** do hypervisor và phần cứng quản lý bộ nhớ ảo hóa thực hiện.

~~~mermaid
flowchart LR
    GVA["Địa chỉ ảo của tiến trình<br/>(GVA)"]
    GPA["Địa chỉ vật lý guest<br/>(GPA)"]
    HPA["Địa chỉ RAM máy chủ<br/>(HPA)"]
    RAM["RAM vật lý"]
    GVA -->|"Bảng trang guest"| GPA
    GPA -->|"EPT / NPT hoặc cơ chế tương đương"| HPA
    HPA --> RAM
~~~

Các công nghệ như Intel Extended Page Tables (EPT) và AMD Nested Page Tables (NPT), còn gọi chung là nested paging, hỗ trợ dịch địa chỉ hai tầng bằng phần cứng. Nếu không có hỗ trợ phù hợp, hypervisor có thể dùng shadow page tables để duy trì ánh xạ mà phần cứng sử dụng. Mỗi phương pháp có chi phí và đặc điểm riêng.

Một lần truy cập bộ nhớ có thể cần thêm bước dịch địa chỉ so với máy vật lý chạy trực tiếp. TLB và các bộ đệm dịch địa chỉ giúp giảm chi phí này. Nếu VM thiếu RAM được cấp, guest có thể dùng swap bên trong VM; host cũng có thể phải thu hồi hoặc hoán đổi trang của VM. Khi cả hai tầng cùng chịu áp lực bộ nhớ, hiệu năng có thể giảm mạnh.

### Cấp phát RAM và overcommit

Hypervisor có thể cấp một lượng RAM cấu hình cho mỗi VM. Tùy nền tảng, bộ nhớ có thể được cấp trước, cấp khi guest thực sự sử dụng hoặc điều chỉnh động trong giới hạn cho phép.

Các kỹ thuật quản lý thường gặp:

- **Memory overcommit:** tổng RAM cấu hình cho các VM lớn hơn RAM vật lý. Điều này tận dụng thực tế nhiều VM không dùng hết phần RAM đã khai báo cùng lúc, nhưng tạo rủi ro khi tải tăng đồng thời.
- **Ballooning:** driver trong guest phối hợp với hypervisor để guest nhả một phần trang bộ nhớ, giúp hypervisor tái phân bổ RAM cho VM khác.
- **Memory sharing/deduplication:** trong một số nền tảng, các trang có nội dung giống nhau có thể được chia sẻ theo cơ chế được kiểm soát.
- **Swap hoặc host paging:** khi áp lực bộ nhớ cao, một số trang có thể được đưa ra thiết bị lưu trữ; độ trễ thường cao hơn RAM nhiều.

Overcommit là công cụ quản trị, không phải cách tạo thêm dung lượng RAM vật lý. Cần theo dõi mức sử dụng thực tế, ballooning, swap, thời gian chờ bộ nhớ và hành vi của workload để tránh cấp phát quá mức.

## Ảo hóa thiết bị vào/ra, lưu trữ và mạng

Ngoài CPU và RAM, VM cần các thiết bị để đọc ghi dữ liệu và giao tiếp với mạng. Hypervisor có thể mô phỏng thiết bị phần cứng, cung cấp driver paravirtualized hoặc cho VM truy cập trực tiếp một thiết bị được gán.

### Thiết bị lưu trữ ảo

Guest OS thường thấy một hoặc nhiều ổ đĩa ảo. Ổ đĩa đó có thể được lưu dưới dạng tệp trên hệ thống tệp của host, nằm trên một volume hoặc được cung cấp từ hệ thống lưu trữ mạng.

Một số định dạng phổ biến:

- **VMDK:** định dạng đĩa ảo thường gặp trong hệ sinh thái VMware.
- **VHD/VHDX:** định dạng đĩa ảo trong hệ sinh thái Microsoft.
- **QCOW2:** định dạng ảnh đĩa của QEMU, hỗ trợ các tính năng như cấp phát động và backing file.
- **RAW:** biểu diễn nội dung đĩa theo dạng thô, ít lớp định dạng hơn.

Một đĩa ảo có thể được cấp phát toàn bộ dung lượng ngay từ đầu (*thick provisioning*) hoặc tăng dung lượng tệp khi dữ liệu được ghi (*thin provisioning*). Thin provisioning tiết kiệm không gian lúc đầu nhưng cần giám sát dung lượng kho lưu trữ: nếu kho vật lý đầy, nhiều VM có thể gặp lỗi ghi dù hệ điều hành khách vẫn thấy đĩa ảo có dung lượng trống.

Đường đi một thao tác ghi có thể gồm ứng dụng guest, hệ thống tệp guest, driver đĩa ảo, hypervisor hoặc tiến trình I/O, cache của host và thiết bị lưu trữ vật lý. Các lớp cache và chính sách flush ảnh hưởng đến hiệu năng cũng như độ bền dữ liệu khi mất điện. Vì vậy, cấu hình lưu trữ ảo phải phù hợp yêu cầu durability của ứng dụng.

### Thiết bị mạng ảo

Một VM thường có một hoặc nhiều **card mạng ảo (vNIC)**. Hypervisor kết nối vNIC với một switch ảo hoặc một cơ chế mạng ảo. Switch ảo có thể nối VM với nhau, nối ra giao diện mạng vật lý hoặc áp dụng chính sách mạng.

Các chế độ mạng thường gặp ở nền tảng desktop:

| Chế độ | Cách hoạt động | Tình huống sử dụng |
|---|---|---|
| NAT | VM dùng địa chỉ mạng riêng; host hoặc dịch vụ NAT chuyển lưu lượng ra ngoài | VM cần truy cập Internet nhưng không cần được máy khác chủ động kết nối trực tiếp |
| Bridged | vNIC được nối vào mạng vật lý như một máy riêng trên mạng đó | Muốn VM nhận địa chỉ từ mạng LAN và được các máy khác truy cập |
| Host-only | VM giao tiếp với host và các VM trong mạng riêng, thường không có đường ra LAN/Internet mặc định | Phòng lab cô lập hoặc thử nghiệm dịch vụ |
| Internal/private virtual network | Chỉ các VM thuộc mạng ảo đó giao tiếp với nhau, theo chính sách nền tảng | Mô phỏng nhiều máy trong một mạng kín |

Tên gọi và hành vi cụ thể có thể khác nhau giữa VirtualBox, VMware, Hyper-V và các nền tảng khác. Trên hạ tầng máy chủ, mạng ảo còn có thể dùng VLAN, overlay network, virtual switch phân tán, firewall và chính sách QoS.

### Mô phỏng thiết bị, paravirtualized driver và passthrough

Hypervisor có thể cung cấp thiết bị theo nhiều cách:

- **Emulation (mô phỏng):** guest thấy một thiết bị phần cứng quen thuộc; hypervisor mô phỏng hành vi của thiết bị đó. Cách này có độ tương thích tốt nhưng có thể tốn CPU.
- **Paravirtualized I/O:** guest dùng driver được thiết kế cho môi trường ảo hóa, ví dụ VirtIO. Driver trao đổi với backend ảo hóa qua giao diện tối ưu hơn, thường giảm chi phí mô phỏng.
- **Device passthrough:** một thiết bị vật lý được gán cho VM, thường thông qua IOMMU và cơ chế như PCI passthrough. VM có thể truy cập thiết bị gần trực tiếp hơn, nhưng thiết bị đó bị ràng buộc với VM và việc chia sẻ/di chuyển VM có thể khó hơn.
- **SR-IOV:** một thiết bị PCIe hỗ trợ tạo nhiều virtual function để nhiều VM hoặc workload dùng các chức năng I/O riêng, tùy phần cứng và cấu hình.

Passthrough có thể cải thiện hiệu năng cho workload cần GPU, NIC tốc độ cao hoặc thiết bị chuyên dụng. Đổi lại, nó tăng yêu cầu cấu hình, giảm tính linh hoạt khi migration và cần xem xét kỹ ranh giới bảo mật DMA. IOMMU giúp giới hạn vùng bộ nhớ mà thiết bị có thể truy cập, nhưng không thay thế việc cấu hình quyền và driver an toàn.

## Vòng đời của một máy ảo

Một VM thường trải qua các giai đoạn từ tạo cấu hình đến chạy, sao lưu, di chuyển và dừng. Tên thao tác có thể khác nhau theo nền tảng, nhưng quy trình khái niệm tương tự.

~~~mermaid
flowchart TD
    A["Tạo VM và chọn guest OS"] --> B["Cấp vCPU, RAM, đĩa và vNIC"]
    B --> C["Cấu hình firmware và thiết bị ảo"]
    C --> D["Khởi động VM"]
    D --> E["Boot guest OS và chạy ứng dụng"]
    E --> F{"Thao tác quản trị"}
    F -->|"Snapshot / backup"| G["Lưu trạng thái hoặc dữ liệu"]
    G --> E
    F -->|"Live migration"| H["Chuyển VM sang host khác"]
    H --> E
    F -->|"Shutdown"| I["Dừng guest và giải phóng tài nguyên"]
~~~

### 1. Tạo VM và khai báo tài nguyên

Người quản trị chọn loại guest OS, firmware, số vCPU, dung lượng RAM, bộ điều khiển đĩa, đĩa ảo và card mạng. Cấu hình này mô tả phần cứng mà guest sẽ nhìn thấy.

Khi chọn tài nguyên, cần cân nhắc workload thực tế. Cấp quá ít CPU hoặc RAM làm guest chậm; cấp quá nhiều vCPU có thể làm tăng thời gian lập lịch nếu host quá tải. Dung lượng đĩa ảo cũng cần gắn với dung lượng kho lưu trữ thực tế và chính sách thin/thick provisioning.

### 2. Cài đặt và khởi động guest OS

VM có thể boot từ ảnh ISO, đĩa ảo đã cài hệ điều hành hoặc mạng theo cấu hình. Firmware ảo thực hiện quy trình khởi động và chuyển quyền điều khiển cho bootloader của guest. Guest OS phát hiện thiết bị ảo, nạp driver và khởi tạo dịch vụ.

Để guest sử dụng thiết bị hiệu quả, người quản trị thường cài guest tools hoặc driver paravirtualized do nền tảng hỗ trợ. Các công cụ này có thể cải thiện I/O, đồng bộ thời gian, shutdown có kiểm soát, hiển thị và trao đổi thông tin giữa guest với host.

### 3. Chạy, tạm dừng và tắt VM

Trong lúc chạy, hypervisor lập lịch vCPU, quản lý ánh xạ RAM và điều phối I/O. Người quản trị có thể:

- **Pause/suspend:** tạm dừng việc thực thi VM; trạng thái bộ nhớ và trạng thái thiết bị được giữ theo cơ chế của nền tảng.
- **Resume:** tiếp tục VM từ trạng thái đã tạm dừng.
- **Guest shutdown:** yêu cầu guest OS tự tắt theo quy trình bình thường để đóng ứng dụng và flush dữ liệu.
- **Power off:** ngắt VM như mất nguồn. Thao tác này có thể làm mất dữ liệu chưa ghi và khiến hệ thống tệp cần kiểm tra khi khởi động lại.

Nên ưu tiên shutdown có kiểm soát khi có thể. Power off chỉ phù hợp khi cần mô phỏng sự cố hoặc guest không còn phản hồi.

### 4. Snapshot và backup

**Snapshot** ghi nhận trạng thái của VM tại một thời điểm theo cơ chế của nền tảng. Snapshot có thể lưu trạng thái đĩa và, nếu được yêu cầu, cả trạng thái RAM/thiết bị. Nhiều nền tảng tạo chuỗi đĩa chênh lệch để lưu thay đổi sau snapshot.

Snapshot hữu ích trước khi nâng cấp hoặc thay đổi cấu hình vì có thể quay lại trạng thái trước đó. Tuy nhiên:

- snapshot không mặc nhiên là bản sao lưu độc lập;
- snapshot thường phụ thuộc vào đĩa gốc và chuỗi snapshot;
- giữ snapshot lâu có thể làm chuỗi đĩa tăng, gây tốn dung lượng và ảnh hưởng hiệu năng;
- snapshot không bảo đảm dữ liệu ứng dụng nhất quán nếu guest hoặc ứng dụng chưa được quiesce;
- snapshot trên cùng host hoặc cùng kho lưu trữ không bảo vệ đầy đủ trước lỗi của chính host/kho lưu trữ đó.

**Backup** cần có bản sao dữ liệu có thể khôi phục, được lưu ở vị trí và miền lỗi phù hợp, đồng thời phải kiểm tra khả năng phục hồi. Snapshot có thể là một thành phần của quy trình bảo vệ dữ liệu, nhưng không nên được xem là phương án backup duy nhất.

### 5. Di chuyển VM

**Cold migration** dừng VM rồi chuyển các tệp/cấu hình sang host khác trước khi khởi động lại. Cách này đơn giản hơn nhưng gây gián đoạn dịch vụ.

**Live migration** chuyển một VM đang chạy sang host khác với thời gian gián đoạn ngắn. Một quy trình phổ biến là pre-copy:

1. Kiểm tra host đích có CPU, RAM, thiết bị và mạng tương thích.
2. Chuyển phần lớn các trang RAM đang dùng sang host đích trong khi VM tiếp tục chạy ở host nguồn.
3. Theo dõi và chuyển lại các trang bị thay đổi trong lúc sao chép.
4. Tạm dừng VM trong một khoảng ngắn, chuyển phần trạng thái CPU/thiết bị và các trang còn lại.
5. Khôi phục VM trên host đích, cập nhật đường mạng và giải phóng trạng thái ở host nguồn.

Hiệu quả live migration phụ thuộc tốc độ mạng, lượng RAM đang thay đổi, CPU tương thích, thiết bị passthrough, cách lưu đĩa và cấu hình nền tảng. Một số hệ thống cần shared storage để cả hai host truy cập cùng đĩa; hệ thống khác có thể hỗ trợ chuyển cả dữ liệu đĩa. Không phải VM nào cũng có thể live migrate trong mọi cấu hình.

## Quản lý và lập lịch tài nguyên

Ảo hóa giúp hợp nhất nhiều workload nhưng không loại bỏ giới hạn vật lý. Hypervisor phải quyết định VM nào được dùng CPU, RAM, I/O và băng thông mạng tại từng thời điểm.

### vCPU và CPU scheduling

vCPU là CPU logic được trình bày cho guest. Hypervisor ánh xạ vCPU vào các CPU vật lý và lập lịch chúng. Nếu có nhiều vCPU sẵn sàng hơn số CPU vật lý có thể chạy đồng thời, một số vCPU phải chờ.

Các cấu hình như CPU limit, reservation, shares hoặc pinning có thể điều chỉnh mức ưu tiên và phạm vi CPU tùy nền tảng:

- **Reservation:** bảo đảm một mức tài nguyên tối thiểu nếu nền tảng hỗ trợ và tài nguyên khả dụng.
- **Limit:** đặt trần sử dụng CPU.
- **Shares/priority:** xác định mức ưu tiên tương đối khi nhiều VM tranh chấp.
- **CPU pinning/affinity:** ràng buộc vCPU vào một tập CPU vật lý, có thể hữu ích cho workload nhạy về độ trễ nhưng làm giảm tự do lập lịch.

Số vCPU càng lớn không nhất thiết làm ứng dụng nhanh hơn. Một VM có nhiều vCPU nhưng workload ít song song có thể không dùng hết; khi host bận, việc chờ đủ tài nguyên cho một VM nhiều vCPU có thể làm tăng độ trễ lập lịch.

### Bộ nhớ và NUMA

Máy chủ nhiều socket thường có kiến trúc NUMA (*Non-Uniform Memory Access*): mỗi socket có bộ điều khiển và vùng RAM cục bộ, truy cập RAM ở socket khác có độ trễ/băng thông khác. Hypervisor có thể cố gắng đặt vCPU và RAM của VM gần cùng node NUMA để giảm truy cập từ xa.

Khi VM được cấp quá nhiều RAM hoặc di chuyển giữa các node không phù hợp, truy cập bộ nhớ có thể kém hiệu quả. Với workload nhạy về bộ nhớ, cần xem xét cấu hình vNUMA, số vCPU, lượng RAM và vị trí đặt VM trên host.

### Lưu trữ và mạng

Nhiều VM cùng đọc/ghi trên một kho lưu trữ có thể gây tranh chấp IOPS, băng thông và độ trễ. Tương tự, các VM có thể chia sẻ uplink mạng vật lý và gây nghẽn khi truyền dữ liệu lớn.

Các biện pháp quản lý thường gồm:

- phân tầng kho lưu trữ theo yêu cầu độ trễ và dung lượng;
- đặt giới hạn hoặc mức ưu tiên I/O theo VM;
- giám sát độ trễ đĩa, hàng đợi, IOPS và thông lượng;
- phân đoạn mạng ảo, dùng QoS hoặc giới hạn băng thông;
- phân bố VM qua nhiều host để tránh tập trung tải vào một máy.

## Cách ly và bảo mật trong môi trường ảo hóa

Một mục tiêu quan trọng của hypervisor là **cách ly**: VM này không được tùy ý đọc hoặc ghi bộ nhớ của VM khác, chiếm quyền điều khiển hypervisor hay truy cập thiết bị ngoài phạm vi được cấp.

Cách ly được hỗ trợ bởi nhiều lớp:

- chế độ đặc quyền và hỗ trợ ảo hóa của CPU;
- bảng trang và cơ chế dịch địa chỉ bộ nhớ;
- IOMMU để giới hạn truy cập DMA của thiết bị;
- thiết bị ảo và bộ mô phỏng chạy với quyền hạn được kiểm soát;
- mạng ảo, firewall và chính sách phân đoạn;
- quyền quản trị, xác thực và nhật ký hoạt động.

Dù vậy, hypervisor vẫn là thành phần có quyền cao và có bề mặt tấn công đáng kể. Lỗ hổng trong hypervisor, driver, mô phỏng thiết bị hoặc công cụ quản trị có thể tạo điều kiện cho tấn công vượt ranh giới VM (*VM escape*) hoặc chiếm quyền trên host.

Các nguyên tắc vận hành quan trọng:

1. Cập nhật hypervisor, firmware, driver và công cụ quản trị theo quy trình kiểm soát thay đổi.
2. Hạn chế quyền quản trị, bật xác thực mạnh và tách mạng quản trị khỏi mạng người dùng khi phù hợp.
3. Chỉ bật thiết bị ảo và tính năng cần thiết; hạn chế chia sẻ clipboard, thư mục hoặc thiết bị host nếu không cần.
4. Dùng firewall và phân đoạn mạng để giới hạn giao tiếp giữa VM.
5. Bảo vệ ảnh đĩa, snapshot, backup và thông tin xác thực; các tệp này có thể chứa dữ liệu nhạy cảm.
6. Theo dõi log, cảnh báo và hành vi bất thường của host lẫn guest.
7. Kiểm tra khả năng khôi phục backup và quy trình ứng phó sự cố.

Ảo hóa tạo ranh giới cách ly hữu ích nhưng không thay thế các biện pháp bảo mật ở cấp hệ điều hành và ứng dụng. Một guest bị xâm nhập vẫn có thể bị dùng để tấn công các dịch vụ khác trong cùng mạng ảo nếu chính sách mạng cho phép.

## Phân biệt máy ảo với container

VM và container đều giúp cô lập workload, nhưng chúng ảo hóa ở các lớp khác nhau.

| Tiêu chí | Máy ảo (VM) | Container |
|---|---|---|
| Lớp ảo hóa/cách ly | Mô phỏng hoặc trình bày phần cứng ảo; guest có kernel riêng | Cô lập tiến trình ở mức hệ điều hành; chia sẻ kernel host |
| Hệ điều hành | Mỗi VM có thể chạy guest OS riêng, kể cả khác họ với host nếu nền tảng hỗ trợ | Container thường cần tương thích với kernel của host |
| Tài nguyên | vCPU, RAM và thiết bị ảo được hypervisor quản lý | Tiến trình dùng kernel host; namespace/cgroup hoặc cơ chế tương đương giới hạn và cô lập |
| Thời gian khởi động | Thường cần boot guest OS | Thường nhanh hơn vì không boot một kernel riêng |
| Mức cô lập | Ranh giới hypervisor và guest OS | Ranh giới kernel và runtime/container engine |
| Trường hợp dùng | Nhiều hệ điều hành, workload cần kernel riêng, cô lập ở mức VM | Đóng gói ứng dụng, triển khai dịch vụ đồng nhất và mở rộng nhanh |

Một máy ảo có thể chạy một hệ điều hành khách hoàn chỉnh; container thường chỉ đóng gói tiến trình và các phụ thuộc của ứng dụng trong khi dùng chung kernel host. Container không đơn giản là “VM nhẹ hơn”. Chúng có mô hình bảo mật, tài nguyên và tương thích khác nhau. Một nền tảng có thể chạy container bên trong VM để kết hợp hai mức cách ly.

## Ví dụ thực hành: tạo VM Linux trên máy cá nhân

Một bài thực hành Type 2 giúp quan sát rõ mối quan hệ host/guest. Các bước dưới đây mô tả quy trình tổng quát; giao diện và tên tùy chọn có thể khác giữa VirtualBox và VMware Workstation.

### Chuẩn bị

- Máy tính host có CPU hỗ trợ ảo hóa phần cứng và tính năng này được bật trong firmware.
- Một hypervisor desktop Type 2 đã cài trên host.
- Ảnh ISO cài đặt Linux phù hợp.
- Dung lượng trống đủ cho RAM và đĩa ảo của VM.
- Quyền cài đặt phần mềm và thay đổi cấu hình mạng nếu cần.

### Tạo và khởi động VM

1. Tạo máy ảo mới và chọn loại hệ điều hành khách phù hợp với ảnh ISO.
2. Cấp số vCPU vừa phải, ví dụ 2 vCPU, và RAM phù hợp với tổng RAM của host.
3. Tạo đĩa ảo, ví dụ 30–40 GiB, rồi chọn kiểu cấp phát theo nhu cầu lưu trữ.
4. Gắn ảnh ISO vào ổ quang ảo và chọn firmware tương thích với hệ điều hành.
5. Chọn NAT nếu VM chỉ cần truy cập mạng bên ngoài; chọn bridged nếu muốn VM xuất hiện như một máy riêng trong LAN và mạng cho phép.
6. Khởi động VM, làm theo trình cài đặt guest OS và khởi động lại từ đĩa ảo sau khi cài xong.
7. Cài guest tools hoặc driver phù hợp để cải thiện hiển thị, đồng bộ thời gian và I/O.
8. Tắt VM theo quy trình guest shutdown, tạo snapshot trước khi thử nghiệm thay đổi lớn nếu nền tảng hỗ trợ.

### Quan sát host và guest

Sau khi VM hoạt động, kiểm tra các điểm sau:

- Host OS vẫn quản lý CPU, RAM và thiết bị vật lý; tiến trình hypervisor sử dụng tài nguyên host.
- Guest OS nhìn thấy số CPU, RAM và dung lượng đĩa ảo đã cấp.
- Địa chỉ IP của guest phụ thuộc chế độ mạng NAT, bridged hoặc host-only.
- Tải CPU trong guest có thể khác với tải CPU vật lý do lập lịch và chia sẻ tài nguyên.
- Một tệp trên đĩa ảo được lưu qua nhiều lớp từ hệ thống tệp guest đến kho lưu trữ vật lý của host.

Khi thay đổi số vCPU hoặc RAM, hãy tắt hoặc điều chỉnh VM theo yêu cầu của hypervisor. Không nên cấp toàn bộ tài nguyên host cho một VM vì host OS cũng cần tài nguyên để vận hành hypervisor và các ứng dụng khác.

## Những lỗi thường gặp khi vận hành VM

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| VM không khởi động hoặc báo không có hỗ trợ ảo hóa | VT-x/AMD-V bị tắt trong firmware, hypervisor khác đang chiếm quyền hoặc cấu hình host không tương thích | Kiểm tra firmware, tính năng hệ điều hành và yêu cầu của nền tảng |
| Guest OS không tìm thấy đĩa | Sai bộ điều khiển đĩa ảo, driver guest chưa có hoặc ảnh cài đặt không tương thích | Kiểm tra loại controller, driver và cấu hình boot |
| VM khởi động rất chậm | Thiếu RAM/CPU, host đang quá tải, swap hoặc I/O chậm | Kiểm tra CPU ready/wait, RAM, swap và độ trễ lưu trữ |
| Guest không truy cập được mạng | Chọn sai NAT/bridge/host-only, vNIC chưa kết nối hoặc firewall chặn | Kiểm tra trạng thái vNIC, địa chỉ IP, route, DNS và firewall |
| Đĩa ảo hết dung lượng trên host | Thin-provisioned disk tăng đến giới hạn kho lưu trữ hoặc snapshot tích tụ | Kiểm tra dung lượng datastore, chuỗi snapshot và dung lượng thực |
| Snapshot không thể hợp nhất | Thiếu dung lượng, có tiến trình đang giữ tệp hoặc chuỗi snapshot có vấn đề | Kiểm tra trạng thái VM, dung lượng và công cụ quản trị |
| Live migration thất bại | CPU/thiết bị không tương thích, mạng migration hoặc storage chưa sẵn sàng | Kiểm tra tương thích host, đường mạng, shared storage và passthrough |
| VM mất hiệu năng khi nhiều máy cùng chạy | Overcommit CPU/RAM, tranh chấp I/O hoặc uplink mạng | Đo tài nguyên host và từng VM; điều chỉnh giới hạn, reservation hoặc phân bố workload |

Khi chẩn đoán, cần tách vấn đề của guest khỏi vấn đề của host và hypervisor. Guest có thể báo lỗi đĩa do kho lưu trữ vật lý của host đầy; guest có thể mất mạng do switch ảo hoặc firewall host; một ứng dụng chậm có thể do CPU scheduling chứ không phải do thuật toán của ứng dụng.

## Những hiểu lầm thường gặp

- **“Type 1 không có bất kỳ hệ điều hành quản trị nào.”** Hypervisor Type 1 nằm ở lớp nền tảng, nhưng có thể có partition hoặc domain quản trị chạy hệ điều hành để cung cấp dịch vụ và driver.
- **“Type 2 luôn chậm hơn Type 1 trong mọi trường hợp.”** Type 2 có thêm lớp host OS, nhưng mức ảnh hưởng phụ thuộc workload, driver, phần cứng và thiết kế sản phẩm.
- **“Cấp 8 vCPU nghĩa là VM có tám lõi vật lý riêng.”** vCPU là tài nguyên logic; hypervisor lập lịch chúng trên CPU vật lý và có thể phải chia sẻ.
- **“Guest OS luôn biết rõ nó đang chạy trong VM.”** Guest có thể nhận biết dấu hiệu ảo hóa, nhưng full virtualization cho phép nhiều hệ điều hành chạy mà không cần sửa riêng cho hypervisor.
- **“Snapshot thay thế được backup.”** Snapshot thường phụ thuộc vào đĩa gốc và cùng miền lỗi. Cần backup độc lập và kiểm tra khôi phục.
- **“VM có RAM ảo lớn hơn RAM host nghĩa là đã có thêm RAM.”** Overcommit chỉ phân bổ theo chính sách; khi các VM cùng cần RAM, host có thể thiếu bộ nhớ và hiệu năng suy giảm.
- **“VM và container giống nhau.”** VM có guest OS/kernel riêng; container thường chia sẻ kernel host và cô lập tiến trình ở mức hệ điều hành.

## Ghi nhớ

Hypervisor quản lý việc tạo, chạy và cách ly các máy ảo. **Type 1** hoạt động ở lớp ảo hóa nền tảng trực tiếp trên phần cứng; **Type 2** chạy trên một hệ điều hành chủ như một ứng dụng hoặc dịch vụ. Guest OS chạy trong VM và nhìn thấy CPU, RAM, đĩa cùng card mạng ảo do hypervisor cung cấp.

Để vận hành VM, hypervisor phải ảo hóa CPU, dịch địa chỉ bộ nhớ, điều phối I/O và lập lịch tài nguyên. Snapshot hỗ trợ quay lại trạng thái trước đó nhưng không thay thế backup; live migration có thể chuyển VM đang chạy nếu các điều kiện tương thích được đáp ứng. Ảo hóa tạo khả năng hợp nhất workload và chạy nhiều hệ điều hành trên cùng phần cứng, đồng thời đòi hỏi quản lý tài nguyên, bảo mật và lưu trữ cẩn thận.

