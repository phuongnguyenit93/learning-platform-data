# Ảo hóa I/O, thiết bị mô phỏng, paravirtualization và passthrough

Máy ảo cần sử dụng đĩa, card mạng, bộ điều khiển lưu trữ, GPU và nhiều thiết bị khác như một máy tính vật lý. Hypervisor phải cung cấp cho guest một giao diện thiết bị mà hệ điều hành bên trong có thể điều khiển, đồng thời chuyển các yêu cầu đó đến tài nguyên thật trên host. Cách chuyển tiếp này ảnh hưởng trực tiếp đến hiệu năng, độ trễ, mức chia sẻ, khả năng tương thích, bảo mật và khả năng di chuyển máy ảo.

Có ba cách tổ chức phổ biến. **Device emulation** mô phỏng một thiết bị phần cứng đã biết để guest dùng driver quen thuộc. **Paravirtualization** cung cấp giao diện I/O được thiết kế cho môi trường ảo hóa, thường qua driver như virtio. **Device passthrough** gán trực tiếp một thiết bị hoặc một chức năng phần cứng cho guest, thường nhờ IOMMU để cô lập DMA. Các cách này có thể cùng xuất hiện trong một máy ảo: ví dụ đĩa hệ thống dùng virtio, console dùng thiết bị mô phỏng và GPU được passthrough.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này nối ảo hóa với driver, DMA, ngắt, bus PCIe, kernel, bộ nhớ và mạng. Ta sẽ theo dõi đường đi của một yêu cầu I/O, so sánh các mô hình, tìm hiểu virtio, IOMMU, VFIO và SR-IOV, rồi phân tích các đánh đổi khi vận hành máy ảo.

## 1. Vì sao cần ảo hóa I/O?

CPU và bộ nhớ có thể được ảo hóa bằng cách phân chia thời gian xử lý và ánh xạ không gian địa chỉ. Thiết bị I/O có đặc tính khác: chúng có trạng thái nội bộ, thanh ghi điều khiển, vùng nhớ ánh xạ, hàng đợi, DMA, ngắt và đôi khi phụ thuộc firmware hoặc driver riêng. Nhiều guest cùng cần dùng thiết bị vật lý, trong khi mỗi guest mong thấy một thiết bị độc lập.

Ảo hóa I/O cung cấp một hoặc nhiều giao diện thiết bị cho guest và điều phối yêu cầu đến phần cứng hoặc backend của host. Các mục tiêu chính gồm:

- **Tương thích:** guest có thể dùng driver đã có hoặc driver ảo hóa chuẩn.
- **Chia sẻ:** nhiều máy ảo dùng chung một thiết bị vật lý mà vẫn có giới hạn và cách ly.
- **Cô lập:** guest không được tự do đọc/ghi bộ nhớ hoặc trạng thái của guest khác qua thiết bị.
- **Hiệu năng:** giảm số lần chuyển VM exit, sao chép dữ liệu, context switch và xử lý ngắt không cần thiết.
- **Quản trị:** host có thể cấp phát, giới hạn, giám sát và thu hồi tài nguyên I/O.
- **Tính di động:** có thể lưu, khôi phục hoặc di chuyển trạng thái máy ảo trong giới hạn thiết bị hỗ trợ.

Không có một mô hình duy nhất tối ưu tất cả mục tiêu. Thiết bị mô phỏng thường dễ tương thích; paravirtualization thường cân bằng hiệu năng và khả năng chia sẻ; passthrough có thể đạt hiệu năng gần phần cứng nhưng làm giảm khả năng chia sẻ và linh hoạt.

## 2. Đường đi tổng quát của một yêu cầu I/O

Một ứng dụng trong guest thường gọi API hệ điều hành như `read()`, `write()` hoặc `send()`. Kernel guest chuyển yêu cầu cho driver thiết bị. Driver tương tác với thiết bị mà guest nhìn thấy; hypervisor hoặc backend nhận yêu cầu và chuyển tiếp đến thiết bị thật hoặc dịch vụ lưu trữ/mạng của host.

```mermaid
flowchart TD
    A["Ứng dụng trong guest"] --> B["Kernel guest / I/O subsystem"]
    B --> C["Guest device driver"]
    C --> D["Giao diện thiết bị ảo"]
    D --> E["Hypervisor / VMM / backend"]
    E --> F["Host driver hoặc dịch vụ I/O"]
    F --> G["Thiết bị vật lý / storage / network"]
    G --> F
    F --> E
    E --> D
    D --> C
    C --> B
    B --> A
```

Đây là mô hình khái quát. Với device emulation, VMM xử lý các thao tác điều khiển thiết bị và thường chuyển dữ liệu qua backend. Với virtio, guest driver và backend trao đổi qua hàng đợi dùng chung. Với passthrough, guest driver điều khiển thiết bị được gán trực tiếp; hypervisor vẫn phải thiết lập quyền truy cập và cô lập DMA/interrupt.

### Những thành phần tham gia

- **Guest driver:** driver bên trong máy ảo, nhìn thấy thiết bị mô phỏng, virtio hoặc thiết bị vật lý được gán.
- **VMM (Virtual Machine Monitor):** thành phần tạo và quản lý máy ảo, ví dụ QEMU trong nhiều triển khai KVM.
- **Hypervisor:** lớp điều phối CPU, bộ nhớ và thiết bị ảo; KVM cung cấp hạ tầng ảo hóa trong kernel Linux.
- **Host driver:** driver điều khiển thiết bị vật lý ở host, trừ trường hợp thiết bị được gán trực tiếp cho guest qua VFIO.
- **Backend:** thành phần xử lý yêu cầu I/O phía host, có thể là QEMU, vhost, kernel block layer hoặc dịch vụ mạng/storage.
- **IOMMU:** đơn vị phần cứng dịch và giới hạn địa chỉ DMA, giúp ngăn thiết bị truy cập tùy ý vào RAM host.

## 3. Device emulation: mô phỏng thiết bị phần cứng

Device emulation tạo ra một thiết bị ảo có hành vi và giao diện tương tự một loại phần cứng đã biết. Guest có thể dùng driver tiêu chuẩn của hệ điều hành cho thiết bị đó mà không cần biết phía sau là phần cứng ảo.

Ví dụ thường gặp gồm:

- Card mạng ảo mô phỏng một mẫu NIC phổ biến như Intel E1000.
- Bộ điều khiển IDE, SATA/AHCI hoặc SCSI mô phỏng.
- Thiết bị đồ họa VGA cơ bản hoặc bộ điều khiển hiển thị ảo.
- Thiết bị serial, keyboard, mouse và một số bộ điều khiển ngoại vi.

### Trap-and-emulate

Guest thực hiện thao tác với thanh ghi hoặc vùng I/O của thiết bị. Một số thao tác đặc quyền hoặc truy cập được cấu hình để gây VM exit, chuyển điều khiển từ guest sang hypervisor/VMM. VMM đọc trạng thái ảo, mô phỏng tác dụng của thao tác và trả kết quả để guest tiếp tục.

Ví dụ một driver guest ghi lệnh vào thanh ghi điều khiển của card mạng ảo:

1. Guest driver ghi vào vùng MMIO hoặc cổng I/O được ánh xạ cho thiết bị ảo.
2. CPU/hypervisor phát hiện thao tác cần xử lý ở VMM và thực hiện VM exit.
3. VMM cập nhật trạng thái thiết bị mô phỏng và tạo yêu cầu gửi packet ở backend.
4. Backend chuyển packet qua host networking stack hoặc đường xử lý tăng tốc.
5. Khi có kết quả, VMM cập nhật trạng thái thiết bị và thông báo guest qua cơ chế ngắt ảo.

Không phải mọi lần đọc/ghi thanh ghi đều nhất thiết gây VM exit trong mọi kiến trúc và cấu hình. Hypervisor có thể dùng memory mapping, shadowing, batching hoặc fast path để giảm số lần thoát. Tuy nhiên, mô phỏng đầy đủ trạng thái và hành vi của thiết bị phức tạp vẫn có chi phí xử lý.

### Ưu điểm và hạn chế

| Ưu điểm | Hạn chế |
|---|---|
| Guest dùng driver tiêu chuẩn, dễ cài hệ điều hành cũ | Mô phỏng thanh ghi và trạng thái phức tạp tốn CPU |
| Có thể chạy trên nhiều loại phần cứng host | Nhiều VM exit và chuyển dữ liệu có thể làm tăng latency |
| Host kiểm soát backend và dễ chia sẻ thiết bị | Khả năng thiết bị ảo có thể không tương đương phần cứng thật |
| Thường thuận lợi cho snapshot và migration vì trạng thái thiết bị do VMM quản lý | Một số thiết bị mô phỏng cũ có throughput thấp hơn virtio hoặc passthrough |

Device emulation hữu ích cho tương thích và thiết bị cơ bản. Với workload I/O lớn, thiết bị mô phỏng có thể trở thành nút thắt do overhead xử lý từng thao tác hoặc packet.

## 4. Paravirtualization: thiết bị được thiết kế cho môi trường ảo

Paravirtualization (PV) cung cấp giao diện biết rằng guest đang chạy trong môi trường ảo hóa. Thay vì mô phỏng chính xác mọi chi tiết của một thiết bị vật lý cũ, guest dùng driver được thiết kế để giao tiếp hiệu quả với hypervisor hoặc backend.

Driver PV có thể chia sẻ vùng nhớ, ghi mô tả yêu cầu vào hàng đợi và gửi thông báo rằng có công việc mới. Backend đọc các mô tả, thực hiện I/O và cập nhật kết quả. Cách này giảm số lần phải mô phỏng thanh ghi và thường cho phép xử lý theo lô.

Paravirtualization không nhất thiết yêu cầu sửa toàn bộ hệ điều hành guest. Với chuẩn phổ biến như virtio, chỉ cần driver tương thích được cài trong guest; nhiều hệ điều hành hiện đại đã tích hợp sẵn driver.

### Virtio

Virtio là một bộ giao diện thiết bị ảo phổ biến trong hệ sinh thái KVM/QEMU. Các loại thiết bị thường gặp:

- `virtio-blk`: thiết bị block như đĩa ảo.
- `virtio-scsi`: bộ điều khiển SCSI ảo có thể quản lý nhiều thiết bị và tính năng SCSI.
- `virtio-net`: card mạng ảo.
- `virtio-rng`: nguồn entropy ảo.
- `virtio-vsock`: giao tiếp socket giữa guest và host/hypervisor theo mô hình hỗ trợ.
- `virtio-gpu`: giao diện đồ họa ảo trong các cấu hình hỗ trợ.

Virtio định nghĩa giao thức giữa frontend trong guest và backend phía host. Hai phía có thể triển khai khác nhau nhưng phải tuân theo cùng quy ước.

## 5. Virtqueue: hàng đợi trao đổi yêu cầu và kết quả

Virtio thường dùng một hoặc nhiều **virtqueue** để trao đổi mô tả buffer giữa guest và backend. Một virtqueue có thể gồm các cấu trúc descriptor, available ring và used ring.

- **Descriptor table:** mô tả vùng nhớ chứa dữ liệu, độ dài và cờ như hướng đọc/ghi hoặc liên kết descriptor kế tiếp.
- **Available ring:** guest đưa các descriptor đã chuẩn bị vào đây để backend xử lý.
- **Used ring:** backend ghi lại descriptor đã hoàn thành và số byte được xử lý theo giao thức.
- **Notification/kick:** guest báo cho backend có yêu cầu mới; backend có thể thông báo ngược khi hoàn tất.

```mermaid
flowchart LR
    G["Guest driver"] --> D["Descriptor table"]
    D --> A["Available ring"]
    A -->|"kick / notify"| H["Host backend"]
    H --> I["Xử lý I/O"]
    I --> U["Used ring"]
    U -->|"interrupt / notify"| G
```

Luồng khái quát:

1. Guest driver chuẩn bị buffer và descriptor trỏ đến buffer đó.
2. Driver thêm descriptor vào available ring.
3. Guest thông báo backend bằng kick/notification, trừ khi có thể gộp hoặc bỏ qua thông báo theo trạng thái queue.
4. Backend đọc descriptor, kiểm tra hợp lệ và thực hiện thao tác I/O.
5. Backend ghi kết quả vào used ring.
6. Backend phát notification hoặc interrupt để guest biết yêu cầu đã hoàn thành.
7. Guest driver thu hồi descriptor và đánh thức tiến trình đang chờ nếu cần.

Các ring có thể nằm trong vùng nhớ được chia sẻ giữa guest và host theo quy tắc của virtio. Việc chia sẻ bộ nhớ không đồng nghĩa backend được quyền truy cập tùy ý: VMM phải thiết lập mapping và kiểm soát phạm vi vùng nhớ mà backend có thể dùng.

### Giảm overhead bằng batching và interrupt moderation

Nếu mỗi yêu cầu đều tạo một lần kick và một interrupt, chi phí thông báo có thể lớn. Virtio hỗ trợ các cơ chế như batching, suppression/event index và notification khi cần. Nhiều yêu cầu được đưa vào queue trước khi thông báo; backend xử lý theo lô rồi phát một thông báo hoàn tất cho nhiều yêu cầu.

Batching thường tăng throughput và giảm số lần chuyển ngữ cảnh, nhưng có thể làm một yêu cầu phải đợi lâu hơn trước khi được gửi hoặc thông báo hoàn tất. Vì vậy, cấu hình tối ưu cho throughput cao có thể khác cấu hình tối ưu cho latency thấp.

## 6. Các đường tăng tốc cho virtio

Virtio là giao thức; backend có thể chạy trong user space hoặc dùng đường xử lý tăng tốc ở kernel.

### QEMU backend

Trong cấu hình đơn giản, QEMU xử lý backend thiết bị ảo. Cách này linh hoạt và dễ tích hợp nhưng có thể phát sinh context switch, copy dữ liệu và chi phí xử lý trong user space.

### vhost

Với một số thiết bị, vhost chuyển một phần xử lý backend vào kernel để giảm số lần chuyển qua QEMU. Ví dụ `vhost-net` tăng tốc đường dữ liệu mạng virtio-net; `vhost-scsi` và các backend vhost khác hỗ trợ những loại I/O tương ứng trong môi trường phù hợp.

```text
Guest virtio driver
        |
        v
Virtqueue dùng chung
        |
        +---- QEMU backend (đường xử lý user space)
        |
        +---- vhost backend (đường xử lý tăng tốc trong kernel)
```

vhost không biến thiết bị thành passthrough. Guest vẫn giao tiếp qua giao thức virtio; backend chỉ được triển khai ở đường xử lý hiệu quả hơn.

### vhost-user

Một số triển khai dùng vhost-user để backend user space như một tiến trình dataplane chuyên biệt trao đổi với QEMU qua giao thức vhost-user và vùng nhớ chia sẻ. Mô hình này hữu ích khi cần dataplane hiệu năng cao hoặc tích hợp với framework mạng user space. Nó tăng yêu cầu cấu hình, quản lý bộ nhớ và bảo mật IPC giữa các tiến trình.

## 7. Device passthrough: gán thiết bị vật lý cho guest

Passthrough gán một thiết bị vật lý hoặc một function của thiết bị cho máy ảo để guest driver điều khiển trực tiếp. Ví dụ, một card mạng PCIe, GPU hoặc bộ điều khiển NVMe có thể được gán cho guest nếu phần cứng, firmware, hypervisor và driver hỗ trợ.

Guest nhìn thấy thiết bị gần như phần cứng thật và dùng driver tương ứng. Đường dữ liệu có thể tránh một phần mô phỏng thiết bị trong VMM, nhờ đó đạt throughput cao và latency thấp hơn. Tuy nhiên, hypervisor vẫn phải thiết lập quyền truy cập, ánh xạ vùng MMIO/BAR, xử lý interrupt và cô lập DMA.

### IOMMU và DMA isolation

Thiết bị có khả năng DMA có thể đọc hoặc ghi RAM mà không cần CPU sao chép từng byte. Nếu không có kiểm soát, thiết bị được gán cho guest có thể truy cập vùng nhớ ngoài phạm vi của guest, gây hỏng dữ liệu hoặc đọc dữ liệu của host/guest khác.

IOMMU nằm trên đường DMA và dịch địa chỉ DMA do thiết bị phát ra sang địa chỉ vật lý được phép. Hypervisor cấu hình bảng ánh xạ để thiết bị chỉ truy cập các trang RAM được cấp cho guest. Khi guest thay đổi mapping hoặc thiết bị được gán/thu hồi, lớp quản lý phải cập nhật mapping và đảm bảo không còn DMA đang bay đến vùng nhớ đã thu hồi.

```mermaid
flowchart TD
    G["Guest driver"] --> D["PCIe device được passthrough"]
    D -->|"DMA address"| I["IOMMU"]
    I -->|"Ánh xạ được phép"| M["RAM của guest"]
    I -->|"Địa chỉ không hợp lệ"| X["Chặn DMA / fault"]
    H["Hypervisor / VFIO"] --> I
    H --> D
```

IOMMU là thành phần quan trọng để bảo vệ bộ nhớ khi gán thiết bị trực tiếp. Nó không thay thế mọi lớp bảo mật: hypervisor vẫn cần kiểm soát quyền cấu hình thiết bị, reset thiết bị, interrupt và vòng đời mapping.

### VFIO và PCI device assignment trên Linux

VFIO là framework của Linux để cung cấp quyền truy cập thiết bị an toàn cho user space, thường được dùng cùng QEMU/KVM cho PCI passthrough. Một thiết bị được gán cho guest thường được quản lý qua VFIO thay vì driver host thông thường.

Một số khái niệm liên quan:

- **IOMMU group:** đơn vị cô lập DMA mà kernel có thể bảo đảm theo topology và khả năng phần cứng. Những function trong cùng group có thể không thể tách biệt an toàn.
- **VFIO device access:** cho phép VMM quản lý vùng cấu hình, BAR, interrupt và DMA mapping của thiết bị được gán.
- **Device reset:** thiết bị cần được reset an toàn khi gán, thu hồi hoặc chuyển trạng thái; khả năng reset tùy thiết bị và bus.
- **Interrupt remapping:** giúp định tuyến và kiểm soát interrupt từ thiết bị được gán trong môi trường ảo hóa.

Không nên giả định mỗi PCI function luôn là một đơn vị cô lập độc lập. IOMMU group có thể chứa nhiều function hoặc thiết bị do giới hạn topology, bridge và hỗ trợ ACS của phần cứng.

## 8. SR-IOV và mediated device

Passthrough truyền thống thường gán toàn bộ một thiết bị hoặc một function cho một guest. Một số thiết bị hỗ trợ chia phần cứng thành nhiều function để nhiều guest cùng sử dụng.

### SR-IOV

Single Root I/O Virtualization (SR-IOV) là khả năng PCIe cho phép một thiết bị vật lý hỗ trợ nhiều **Virtual Function (VF)** bên cạnh **Physical Function (PF)**.

- **PF:** function đầy đủ để quản trị và cấu hình thiết bị, thường do host quản lý.
- **VF:** function nhẹ hơn được thiết bị tạo ra và có thể gán cho VM hoặc container theo chính sách host.
- Mỗi VF có cấu hình và tài nguyên riêng theo khả năng phần cứng, nhưng vẫn chia sẻ một phần tài nguyên vật lý của PF.

Ví dụ, NIC SR-IOV có thể tạo nhiều VF để gán cho các VM. Guest dùng driver cho VF và xử lý dữ liệu trực tiếp hơn so với đường virtio-net thuần. Tuy vậy, băng thông tổng, bộ đệm, hàng đợi và khả năng điều khiển vẫn phụ thuộc NIC và chính sách PF.

SR-IOV không đồng nghĩa mỗi VF có toàn bộ tài nguyên vật lý riêng. Nó là phân vùng chức năng được thiết bị hỗ trợ, có giới hạn về số VF, tính năng và khả năng di chuyển.

### Mediated device

Mediated device chia sẻ một thiết bị vật lý thông qua lớp trung gian của host. Một GPU có thể được chia thành các phiên bản ảo hoặc profile vGPU nếu nhà cung cấp và nền tảng hỗ trợ. Mỗi guest thấy một thiết bị ảo được quản lý qua mediated device framework hoặc cơ chế tương đương.

Mô hình này nằm giữa emulation và passthrough toàn phần: guest có thể dùng một giao diện thiết bị chuyên biệt, nhưng host hoặc driver vendor vẫn tham gia phân chia và quản lý tài nguyên vật lý. Khả năng chia sẻ, hiệu năng, isolation và migration phụ thuộc mạnh vào phần cứng và driver.

## 9. So sánh ba mô hình chính

| Tiêu chí | Device emulation | Paravirtualization (virtio) | Passthrough |
|---|---|---|---|
| Giao diện guest | Thiết bị phần cứng mô phỏng | Giao thức thiết bị ảo PV | Thiết bị/function vật lý |
| Driver guest | Driver thiết bị tiêu chuẩn | Driver virtio/PV | Driver phần cứng tương ứng |
| Chi phí mô phỏng | Thường cao hơn | Thường thấp hơn emulation | Thấp trên đường dữ liệu, nhưng vẫn có chi phí quản lý ảo hóa |
| Chia sẻ thiết bị | Dễ qua backend host | Dễ qua backend và queue | Thường gán độc quyền theo function; SR-IOV/mdev cho phép chia phần cứng |
| Tương thích guest | Tốt, kể cả hệ điều hành cũ nếu có driver mô phỏng | Cần driver hỗ trợ | Cần driver và hỗ trợ thiết bị phù hợp |
| Hiệu năng | Phụ thuộc mô hình; có thể thấp hơn | Thường tốt và cân bằng | Có thể gần native |
| Live migration | Thường thuận lợi hơn vì trạng thái do VMM quản lý | Thường thuận lợi nếu backend hỗ trợ và trạng thái được chuyển | Khó hơn; cần hỗ trợ migration của thiết bị |
| Cô lập | Dựa vào VMM/backend và sandbox | Dựa vào VMM, mapping và backend | Phụ thuộc IOMMU, reset, interrupt remapping và thiết kế thiết bị |
| Quản trị | Linh hoạt, dễ snapshot | Linh hoạt, dễ cấp phát queue | Ràng buộc với phần cứng và topology host |

Các nhận xét về hiệu năng là xu hướng phổ biến, không phải bảo đảm. Một backend virtio tối ưu có thể nhanh hơn một thiết bị passthrough có driver kém hoặc cấu hình NUMA không phù hợp. Ngược lại, một workload cần latency cực thấp có thể hưởng lợi từ passthrough nếu thiết bị và nền tảng hỗ trợ tốt.

## 10. DMA, interrupt và memory mapping trong ảo hóa I/O

Ba cơ chế phần cứng thường quyết định hiệu năng và độ an toàn của đường I/O:

### DMA

DMA cho phép thiết bị truyền dữ liệu trực tiếp giữa thiết bị và RAM mà không yêu cầu CPU sao chép từng byte. Trong mô hình ảo hóa, hypervisor/backend phải bảo đảm thiết bị chỉ DMA vào buffer đã được pin/map và có quyền truy cập phù hợp. Với passthrough, IOMMU giới hạn phạm vi địa chỉ thiết bị có thể truy cập.

### Interrupt

Thiết bị báo hoàn tất bằng interrupt hoặc cơ chế polling. PCIe thường dùng MSI/MSI-X cho interrupt theo thông điệp. Hypervisor cần định tuyến interrupt đến guest đúng cách; với passthrough, interrupt remapping và cấu hình của nền tảng giúp bảo đảm thiết bị không gửi interrupt tùy ý đến CPU hoặc VM khác.

### MMIO và PCI BAR

Thiết bị PCIe công bố vùng thanh ghi hoặc bộ nhớ thông qua Base Address Register (BAR). VMM có thể mô phỏng hoặc ánh xạ vùng này cho guest. Với passthrough, guest có thể truy cập vùng BAR được gán theo cấu hình hypervisor; quyền truy cập phải được giới hạn và phối hợp với IOMMU/interrupt management.

### Vì sao các cơ chế này quan trọng?

- DMA giảm công việc copy của CPU nhưng cần mapping và isolation chính xác.
- Interrupt giúp thiết bị thông báo hoàn tất nhưng quá nhiều interrupt có thể tăng overhead.
- Polling có thể giảm latency trong tải cao nhưng tiêu thụ CPU liên tục.
- MMIO cho phép driver điều khiển thiết bị hiệu quả nhưng truy cập sai có thể làm hỏng trạng thái thiết bị.

## 11. Hiệu năng: những nơi có thể tạo overhead

Một thao tác I/O có thể chịu chi phí ở nhiều lớp:

1. System call và xử lý trong kernel guest.
2. Driver guest chuẩn bị buffer và descriptor.
3. VM exit hoặc notification sang VMM/backend.
4. Copy dữ liệu giữa guest buffer, shared buffer và host buffer.
5. Context switch giữa QEMU, vhost, worker và các tiến trình liên quan.
6. Host network/block stack và host driver.
7. Queueing tại thiết bị hoặc backend storage/network.
8. Interrupt hoặc polling để báo hoàn tất.

Các kỹ thuật tối ưu thường gồm:

- **Batching:** gom nhiều request hoặc packet để giảm số lần thông báo.
- **Multi-queue:** chia nhiều hàng đợi để tận dụng nhiều CPU và giảm contention.
- **Zero-copy hoặc giảm copy:** chia sẻ buffer khi an toàn và phù hợp với API.
- **vhost/fast path:** chuyển backend đến đường xử lý ít overhead hơn.
- **Interrupt moderation:** gom thông báo hoàn tất trong một khoảng thời gian hoặc số lượng nhất định.
- **CPU pinning và NUMA placement:** đặt vCPU, backend thread, memory và NIC gần nhau để giảm remote access.
- **Huge pages:** có thể giảm chi phí quản lý mapping trong một số cấu hình, nhưng cần cân nhắc memory fragmentation và tính linh hoạt.

Không nên bật mọi tính năng tăng tốc cùng lúc mà không đo. Batching có thể làm tăng latency; polling tiêu tốn CPU; pinning sai có thể làm nghẽn một NUMA node; zero-copy làm tăng yêu cầu quản lý vòng đời buffer.

## 12. Bảo mật và ranh giới tin cậy

I/O là một bề mặt tấn công quan trọng vì thiết bị có thể truy cập bộ nhớ, phát interrupt và xử lý dữ liệu do guest kiểm soát.

### Rủi ro trong device emulation

VMM phải phân tích các thao tác thanh ghi, descriptor và trạng thái do guest gửi. Một lỗi trong device model có thể cho phép guest gây lỗi hoặc thực thi mã trong tiến trình QEMU/VMM. Vì vậy cần:

- Giữ VMM và device model được cập nhật.
- Chạy QEMU với quyền tối thiểu và sandbox phù hợp.
- Giới hạn thiết bị ảo được bật cho từng VM.
- Kiểm tra chiều dài, offset, trạng thái và trình tự thao tác của descriptor.

### Rủi ro trong virtio

Backend phải xem descriptor và địa chỉ buffer do guest cung cấp là dữ liệu không tin cậy. Cần kiểm tra phạm vi, quyền đọc/ghi, độ dài và chuỗi descriptor. Vùng nhớ dùng chung cần mapping có giới hạn; không để guest tùy ý truy cập dữ liệu của host.

### Rủi ro trong passthrough

Thiết bị được gán trực tiếp có thể DMA và phát interrupt. Nếu IOMMU không bật hoặc mapping sai, guest có thể làm hỏng bộ nhớ host hoặc VM khác. Ngoài ra, lỗi firmware/driver và khả năng reset không đầy đủ có thể để trạng thái thiết bị rò rỉ giữa các lần gán.

Các biện pháp cần thiết:

- Bật và cấu hình IOMMU đúng cách.
- Chỉ gán thiết bị thuộc IOMMU group có thể cô lập an toàn.
- Dùng interrupt remapping khi nền tảng hỗ trợ và yêu cầu.
- Xác minh reset path và firmware thiết bị.
- Không cấp thiết bị có DMA cho guest không đáng tin cậy nếu chưa đánh giá isolation.
- Giới hạn quyền host process quản lý VFIO và thiết bị.

IOMMU là lớp bảo vệ quan trọng nhưng không loại bỏ lỗi trong firmware, thiết bị, driver hoặc hypervisor.

## 13. Live migration và snapshot

Live migration chuyển một máy ảo đang chạy từ host này sang host khác với thời gian gián đoạn nhỏ. Hypervisor cần chuyển trạng thái CPU, RAM, thiết bị ảo, queue, interrupt và trạng thái backend liên quan.

### Emulation và virtio

Với thiết bị mô phỏng và virtio, trạng thái thiết bị thường được quản lý bởi VMM/backend và có định dạng lưu/khôi phục. Nếu hai host hỗ trợ cùng loại thiết bị và phiên bản tương thích, việc chuyển trạng thái thường khả thi hơn. Tuy nhiên, backend storage/network vẫn cần được kết nối hoặc đồng bộ ở cả hai host; không phải mọi thiết bị ảo hay phiên bản đều tương thích migration.

### Passthrough

Thiết bị vật lý thường giữ trạng thái nội bộ mà hypervisor không thể đọc/ghi đầy đủ. Trạng thái có thể gồm firmware queue, DMA in-flight, bộ đệm phần cứng, liên kết PCIe và trạng thái driver. Vì vậy, migration passthrough truyền thống thường khó hoặc không hỗ trợ.

Một số thiết bị và nền tảng hiện đại hỗ trợ **device migration** bằng cách đóng băng I/O, lưu trạng thái thiết bị và khôi phục trên thiết bị tương thích ở host đích. Khả năng này phụ thuộc vendor, model, firmware, driver và hypervisor; không thể suy ra chỉ từ việc thiết bị hỗ trợ SR-IOV hoặc VFIO.

Snapshot cũng cần xử lý nhất quán dữ liệu. Lưu trạng thái RAM mà không phối hợp với backend storage có thể tạo snapshot không nhất quán ở cấp ứng dụng. Cần cơ chế freeze/quiesce, flush hoặc snapshot phối hợp theo yêu cầu của workload.

## 14. Chọn mô hình theo loại workload

| Workload | Lựa chọn thường cân nhắc | Lý do và giới hạn |
|---|---|---|
| Guest hệ điều hành cũ, cần tương thích rộng | Device emulation | Có thể dùng driver tiêu chuẩn; hiệu năng có thể thấp hơn |
| Server web hoặc ứng dụng thông thường | Virtio-net và virtio-blk/virtio-scsi | Cân bằng hiệu năng, chia sẻ và khả năng quản trị |
| Storage/network throughput cao | Virtio multi-queue, vhost hoặc backend tăng tốc | Tận dụng nhiều CPU; cần tune queue, NUMA và batching |
| GPU compute hoặc workload đồ họa chuyên dụng | Passthrough hoặc vGPU/mediated device | Cần hiệu năng và tính năng GPU; phụ thuộc hỗ trợ migration và chia sẻ |
| NIC cần latency thấp hoặc SR-IOV | VF passthrough | Đường dữ liệu trực tiếp hơn; giảm tính linh hoạt và phụ thuộc NIC |
| Thiết bị chỉ cần cho một VM chuyên dụng | PCI passthrough | Gần native; thiết bị thường không còn dùng chung ở host |
| Dịch vụ cần migration thường xuyên | Virtio hoặc thiết bị mô phỏng | Trạng thái thiết bị ảo thường dễ chuyển hơn thiết bị vật lý gán trực tiếp |

Đây là gợi ý thiết kế, không phải quy tắc cứng. Hãy đo workload thực, xem yêu cầu latency/throughput, tính năng thiết bị, mức tin cậy của guest và yêu cầu migration trước khi chọn.

## 15. Cấu hình minh họa trong KVM/QEMU/libvirt

### Thiết bị mạng virtio

Một đoạn domain XML có thể khai báo giao diện mạng virtio như sau:

```xml
<interface type='network'>
  <source network='default'/>
  <model type='virtio'/>
</interface>
```

Guest cần driver virtio-net. Backend mạng của libvirt có thể dùng bridge, NAT hoặc cấu hình khác tùy nguồn mạng và chính sách host.

### Đĩa virtio

```xml
<disk type='file' device='disk'>
  <driver name='qemu' type='qcow2'/>
  <source file='/var/lib/libvirt/images/guest-data.qcow2'/>
  <target dev='vda' bus='virtio'/>
</disk>
```

Guest thường thấy đĩa là `/dev/vda` thay vì tên thiết bị SATA/SCSI truyền thống. `qcow2` là định dạng image; bus `virtio` là giao diện thiết bị mà guest driver sử dụng.

### PCI passthrough

Một đoạn XML minh họa gán PCI device:

```xml
<hostdev mode='subsystem' type='pci' managed='yes'>
  <source>
    <address domain='0x0000' bus='0x65' slot='0x00' function='0x0'/>
  </source>
</hostdev>
```

Địa chỉ PCI trên chỉ là ví dụ. Cấu hình thực tế phải dùng địa chỉ thiết bị trên host, kiểm tra IOMMU group, driver binding, reset support và khả năng tương thích của guest. `managed='yes'` yêu cầu libvirt quản lý một số bước detach/reattach driver host theo hỗ trợ của nền tảng; nó không tự bảo đảm thiết bị an toàn hoặc có thể migration.

Không áp dụng đoạn XML này trên host đang chạy dịch vụ quan trọng khi chưa xác định rõ thiết bị được gán, vì thiết bị có thể bị tháo khỏi host driver và không còn phục vụ host.

## 16. Quan sát thiết bị và IOMMU trên Linux

Các lệnh sau giúp xem thiết bị PCI, driver đang gắn và nhóm IOMMU. Kết quả phụ thuộc kernel, firmware và quyền truy cập.

```bash
lspci -nnk
```

Hiển thị thiết bị PCI, vendor/device ID và driver kernel đang sử dụng. Với một thiết bị cụ thể, dùng `lspci -nnk -s 65:00.0` sau khi thay bằng địa chỉ PCI thực tế.

Kiểm tra log IOMMU:

```bash
dmesg | grep -Ei 'DMAR|IOMMU|AMD-Vi'
```

Liệt kê IOMMU group:

```bash
find /sys/kernel/iommu_groups/ -type l
```

Xem thiết bị nằm trong một group cụ thể:

```bash
for g in /sys/kernel/iommu_groups/*; do
  echo "IOMMU group ${g##*/}"
  for d in "$g"/devices/*; do
    [ -e "$d" ] && lspci -nn -s "${d##*/}"
  done
done
```

Kiểm tra cấu hình máy ảo với libvirt:

```bash
virsh dumpxml vm-name
virsh domiflist vm-name
virsh domblklist vm-name
```

`dumpxml` hiển thị cấu hình domain; `domiflist` liệt kê giao diện mạng; `domblklist` liệt kê thiết bị block được gắn. Thay `vm-name` bằng tên domain thực tế.

Để quan sát hiệu năng, có thể dùng `top`, `pidstat`, `iostat`, `ethtool`, `virsh domstats` và bộ đếm phù hợp của NIC/storage. Hãy phân biệt CPU time trong guest, CPU backend trên host, queue depth và độ trễ thiết bị. Một guest CPU thấp vẫn có thể chờ backend hoặc storage.

## 17. Quy trình chẩn đoán I/O chậm trong máy ảo

Khi guest có throughput thấp hoặc latency cao, nên kiểm tra từng lớp:

1. **Xác định thiết bị guest:** emulated, virtio hay passthrough; driver guest có đúng loại không?
2. **Đo trong guest:** throughput, latency, queue depth, CPU utilization, interrupt và số lần lỗi/retry.
3. **Đo backend host:** QEMU thread, vhost thread, host block/network stack, CPU và memory pressure.
4. **Kiểm tra thiết bị vật lý:** mức bận, queue, firmware, link speed, lỗi và giới hạn băng thông.
5. **Kiểm tra mapping và NUMA:** vCPU, backend thread, memory buffer và thiết bị có ở cùng NUMA node khi cần không?
6. **Kiểm tra số queue:** multi-queue có được bật ở cả guest và host không; số queue có phù hợp số vCPU không?
7. **Kiểm tra thông báo:** interrupt rate, batching, polling và notification suppression có phù hợp latency mục tiêu không?
8. **So sánh mô hình:** benchmark cùng workload trên virtio, emulation hoặc passthrough nếu phần cứng và môi trường cho phép.
9. **Kiểm tra giới hạn:** cgroup, quota, QoS, bandwidth cap, storage throttling hoặc giới hạn của backend.
10. **Kiểm tra an toàn:** xác nhận IOMMU, group, driver binding và firmware trước khi thay đổi cấu hình passthrough.

Không thay đổi nhiều biến cùng lúc. Giữ workload, kích thước block, queue depth, số luồng, cache mode và trạng thái host tương đương để so sánh có ý nghĩa.

## 18. Các lỗi hiểu nhầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Virtio là passthrough | Virtio là giao thức thiết bị ảo PV; backend vẫn xử lý và chia sẻ tài nguyên phía host |
| vhost là một loại passthrough | vhost tăng tốc backend virtio; guest vẫn dùng giao diện virtio |
| Passthrough loại bỏ hypervisor khỏi đường I/O | Guest điều khiển thiết bị trực tiếp hơn, nhưng hypervisor vẫn quản lý mapping, interrupt và vòng đời thiết bị |
| IOMMU chỉ tăng hiệu năng | Vai trò cốt lõi của IOMMU là cô lập và dịch địa chỉ DMA; nó cũng có thể tạo overhead mapping |
| Mỗi PCI function là một IOMMU group riêng | Group phụ thuộc topology và khả năng cô lập phần cứng |
| SR-IOV tạo ra nhiều thiết bị vật lý độc lập hoàn toàn | VF là function do cùng thiết bị vật lý cung cấp và vẫn chia sẻ tài nguyên phần cứng |
| Passthrough luôn nhanh nhất | Kết quả phụ thuộc driver, NUMA, queue, thiết bị và backend; cần benchmark |
| Thiết bị passthrough luôn live-migrate được | Chỉ thiết bị và nền tảng có hỗ trợ device migration phù hợp mới có thể chuyển trạng thái an toàn |
| Device emulation luôn chậm | Mức overhead phụ thuộc đường xử lý; một số thao tác có fast path và workload nhỏ có thể không bị giới hạn đáng kể |

## 19. Checklist chọn mô hình I/O virtualization

- [ ] Guest có driver tương thích với thiết bị mô phỏng hoặc PV không?
- [ ] Workload ưu tiên throughput, latency, tính năng phần cứng hay khả năng migration?
- [ ] Thiết bị có cần được chia sẻ giữa nhiều VM không?
- [ ] Virtio multi-queue hoặc vhost có đáp ứng được tải không?
- [ ] Passthrough có yêu cầu IOMMU, interrupt remapping và reset support nào?
- [ ] IOMMU group có cô lập được thiết bị dự định gán không?
- [ ] Guest có đáng tin cậy để được cấp quyền điều khiển thiết bị không?
- [ ] Có thể live-migrate hoặc snapshot VM với thiết bị đã chọn không?
- [ ] Có giới hạn quota, queue, bandwidth và NUMA placement phù hợp không?
- [ ] Có metric ở cả guest, host backend và thiết bị vật lý không?
- [ ] Kế hoạch thu hồi thiết bị và phục hồi host driver đã rõ chưa?

## 20. Kết nối với ảo hóa CPU, bộ nhớ và hệ thống mạng

Ảo hóa I/O bổ sung cho ảo hóa CPU và bộ nhớ để tạo nên một máy tính ảo hoàn chỉnh. CPU virtualization cho guest thực thi lệnh; memory virtualization ánh xạ địa chỉ guest sang bộ nhớ host; I/O virtualization cung cấp thiết bị, queue, DMA và interrupt để guest trao đổi với thế giới bên ngoài.

Device emulation ưu tiên tương thích và khả năng kiểm soát của VMM. Paravirtualization như virtio giảm chi phí mô phỏng bằng giao thức và hàng đợi dành cho môi trường ảo. Passthrough đưa thiết bị vật lý đến gần guest hơn, nhưng yêu cầu IOMMU, interrupt isolation, reset support và thường làm phức tạp migration. SR-IOV và mediated device mở rộng khả năng chia sẻ phần cứng theo cách thiết bị hỗ trợ.

Khi thiết kế máy ảo, hãy chọn mô hình theo yêu cầu thực tế về **hiệu năng, chia sẻ, cô lập, tương thích và di chuyển**. Đường I/O nhanh nhất trên một benchmark có thể không phải lựa chọn tốt nhất nếu hệ thống cần live migration, chia sẻ thiết bị hoặc cách ly nhiều tenant. Việc hiểu rõ đường đi của request, buffer, DMA và interrupt giúp giải thích cả hiệu năng lẫn ranh giới bảo mật của môi trường ảo hóa.
