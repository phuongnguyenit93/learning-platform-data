# Ảo hóa CPU, lệnh đặc quyền và hỗ trợ từ phần cứng

Máy ảo (virtual machine, VM) cho phép một máy tính vật lý chạy nhiều hệ điều hành khách. Mỗi hệ điều hành khách cần có cảm giác rằng nó đang điều khiển CPU của riêng mình: có thể chạy mã ứng dụng, thực thi mã kernel, xử lý ngắt và quản lý trạng thái bộ xử lý. Tuy nhiên, CPU vật lý chỉ có một tập tài nguyên hữu hạn và hypervisor phải giữ quyền kiểm soát để các máy ảo không can thiệp tùy ý vào nhau hoặc vào máy chủ.

**Ảo hóa CPU** là kỹ thuật tạo ra một môi trường thực thi giống CPU thật cho máy ảo, đồng thời kiểm soát những thao tác cần quyền đặc biệt. Các khái niệm quan trọng gồm privilege level, lệnh đặc quyền, trap-and-emulate, chuyển vào/ra máy ảo (VM entry/exit), lập lịch vCPU và các phần mở rộng phần cứng như Intel VT-x, AMD-V hoặc ARM virtualization extensions.

## 1. Vì sao cần ảo hóa CPU?

Một máy tính vật lý có thể chạy nhiều ứng dụng cùng lúc nhờ hệ điều hành lập lịch tiến trình và luồng lên CPU. Nhưng nếu muốn chạy nhiều hệ điều hành độc lập trên cùng máy, mỗi hệ điều hành khách cần một môi trường riêng để thực thi mã kernel và quản lý tài nguyên.

Hypervisor (còn gọi là virtual machine monitor, VMM) tạo và quản lý các môi trường đó. Nó cung cấp cho mỗi VM một tập CPU ảo, bộ nhớ ảo và thiết bị ảo; đồng thời điều phối cách các tài nguyên vật lý được chia sẻ.

Ví dụ, một máy chủ có 16 lõi CPU vật lý có thể chạy nhiều VM. Mỗi VM được cấu hình 2 hoặc 4 vCPU. Tổng số vCPU được cấp có thể lớn hơn số CPU logic mà máy chủ có thể chạy đồng thời, nhưng hypervisor phải lập lịch để các vCPU lần lượt sử dụng CPU thật. Khi nhiều vCPU cùng cần chạy, chúng cạnh tranh thời gian CPU.

```mermaid
flowchart TD
    H[Phần cứng máy chủ<br/>CPU vật lý và bộ nhớ]
    H --> V[Hypervisor]
    V --> VM1[VM 1]
    V --> VM2[VM 2]
    V --> VM3[VM 3]
    VM1 --> G1[Guest OS 1<br/>vCPU 0, vCPU 1]
    VM2 --> G2[Guest OS 2<br/>vCPU 0, vCPU 1]
    VM3 --> G3[Guest OS 3<br/>vCPU 0, vCPU 1]
```

Mỗi hệ điều hành khách nhìn thấy CPU ảo và trạng thái CPU mà hypervisor trình bày. Nó không trực tiếp sở hữu CPU vật lý; hypervisor quyết định vCPU nào được chạy, trong bao lâu và những thao tác nào cần được xử lý bên ngoài VM.

## 2. Privilege level: vì sao không phải mã nào cũng được làm mọi việc?

CPU cung cấp các mức đặc quyền để giới hạn những thao tác có ảnh hưởng lớn tới toàn hệ thống. Trên kiến trúc x86, mô hình bảo vệ truyền thống có bốn mức đặc quyền, thường gọi là **ring 0** đến **ring 3**:

- **Ring 0:** mức đặc quyền cao nhất trong mô hình này, thường dành cho kernel.
- **Ring 1 và ring 2:** các mức trung gian được kiến trúc định nghĩa, nhưng hệ điều hành phổ biến thường không dùng chúng cho thành phần kernel thông thường.
- **Ring 3:** mức ít đặc quyền nhất, thường dành cho ứng dụng người dùng.

Ứng dụng ở ring 3 không được tùy ý thay đổi bảng trang, cấu hình ngắt hoặc điều khiển thiết bị. Khi cần dịch vụ của hệ điều hành, ứng dụng thực hiện system call hoặc cơ chế chuyển quyền tương ứng. CPU chuyển sang mã kernel theo quy tắc đã thiết lập.

Các kiến trúc khác có mô hình riêng. Ví dụ, ARM A-profile dùng các Exception Level như EL0, EL1 và EL2; EL2 thường là mức dành cho hypervisor. Không nên áp dụng tên ring của x86 cho mọi kiến trúc CPU.

### Lệnh đặc quyền và lệnh nhạy cảm

Hai khái niệm có liên quan nhưng không đồng nhất:

- **Privileged instruction (lệnh đặc quyền):** lệnh chỉ được phép thực hiện ở một mức quyền nhất định. Nếu mã ít đặc quyền thực hiện lệnh đó, CPU có thể phát sinh ngoại lệ.
- **Sensitive instruction (lệnh nhạy cảm):** lệnh có thể đọc hoặc thay đổi trạng thái quan trọng đối với việc kiểm soát tài nguyên, chẳng hạn trạng thái bộ nhớ, ngắt hoặc cấu hình hệ thống.

Một số lệnh nhạy cảm cũng là lệnh đặc quyền. Nhưng để ảo hóa bằng trap-and-emulate một cách đơn giản, lý tưởng là mọi lệnh nhạy cảm khi chạy trong guest đều gây trap để hypervisor có thể can thiệp. Nếu có lệnh nhạy cảm không gây trap ở mức quyền mà guest được chạy, guest có thể quan sát hoặc thay đổi trạng thái mà hypervisor không kiểm soát được qua một trap thông thường.

Trong cách phân loại kinh điển, lệnh nhạy cảm có thể là **control-sensitive** (thay đổi cách tài nguyên được phân bổ hoặc kiểm soát) hoặc **behavior-sensitive** (hành vi/kết quả phụ thuộc trạng thái tài nguyên). Điều kiện thường được nêu trong lý thuyết ảo hóa Popek–Goldberg là tập lệnh nhạy cảm phải nằm trong tập lệnh đặc quyền để có thể xây dựng VMM bằng trap-and-emulate theo mô hình đó. Đây là điều kiện lý thuyết cho một mô hình kiến trúc nhất định; các hypervisor hiện đại còn dựa vào hỗ trợ phần cứng và những kỹ thuật khác.

## 3. Trap-and-emulate: bắt thao tác và mô phỏng kết quả

Một cách tiếp cận cơ bản để ảo hóa CPU là **trap-and-emulate**:

1. Hypervisor chạy guest trong môi trường có quyền bị giới hạn hoặc có các điều kiện kiểm soát được thiết lập.
2. Guest thực hiện một thao tác cần quyền đặc biệt.
3. CPU phát sinh trap hoặc VM exit và chuyển quyền điều khiển về hypervisor.
4. Hypervisor xác định nguyên nhân, kiểm tra yêu cầu và mô phỏng hành vi phù hợp trên trạng thái ảo.
5. Hypervisor cập nhật trạng thái guest rồi cho guest tiếp tục chạy.

Ví dụ, guest muốn thay đổi một thanh ghi điều khiển ảnh hưởng tới quản lý bộ nhớ. Hypervisor cần bảo đảm thao tác đó chỉ thay đổi trạng thái của VM tương ứng, không làm thay đổi cấu hình của máy chủ hoặc VM khác. Nó có thể cập nhật trạng thái CPU ảo và cấu trúc ánh xạ bộ nhớ mà hypervisor quản lý.

```mermaid
sequenceDiagram
    participant G as Guest OS
    participant C as CPU
    participant H as Hypervisor
    G->>C: Thực hiện thao tác nhạy cảm
    C->>H: Trap / VM exit
    H->>H: Kiểm tra nguyên nhân và quyền
    H->>H: Cập nhật trạng thái ảo hoặc mô phỏng kết quả
    H->>C: VM entry / resume
    C->>G: Guest tiếp tục thực thi
```

Không phải mọi lệnh của guest đều cần trap. Phần lớn lệnh tính toán thông thường có thể chạy trực tiếp trên CPU vật lý. Hypervisor chỉ can thiệp vào những thao tác được cấu hình cần kiểm soát, hoặc khi xảy ra sự kiện như ngắt, lỗi truy cập bộ nhớ hay hết thời gian lập lịch.

## 4. Vì sao ảo hóa x86 đời cũ gặp khó khăn?

Trong mô hình ảo hóa cổ điển, hypervisor muốn chạy kernel khách ở mức đặc quyền thấp hơn kernel máy chủ. Tuy nhiên, một số phiên bản x86 trước khi có phần mở rộng ảo hóa phần cứng có những lệnh nhạy cảm không nhất thiết gây trap khi guest chạy ở mức quyền thấp hơn.

Điều đó làm cho trap-and-emulate thuần túy không đủ: guest có thể thực thi một lệnh nhạy cảm, nhận kết quả khác với khi chạy trực tiếp ở ring 0, hoặc quan sát trạng thái máy thật mà hypervisor không thể kiểm soát qua một trap thông thường.

Hai kỹ thuật từng được dùng để xử lý vấn đề này:

- **Binary translation (dịch mã nhị phân):** hypervisor phân tích các khối mã guest và thay những đoạn nhạy cảm bằng chuỗi lệnh an toàn hoặc lời gọi tới hypervisor. Các lệnh còn lại có thể chạy trực tiếp.
- **Paravirtualization (ảo hóa bán phần):** hệ điều hành khách được điều chỉnh để biết nó đang chạy trong môi trường ảo và gọi hypervisor qua giao diện được định nghĩa, thay vì thực hiện một số thao tác đặc quyền như trên máy vật lý.

Paravirtualization có thể giảm chi phí xử lý một số thao tác, nhưng đòi hỏi guest OS hoặc driver có hỗ trợ. Binary translation có thể chạy guest không sửa đổi trong một số thiết kế, nhưng cần bộ dịch mã phức tạp.

## 5. Hỗ trợ ảo hóa bằng phần cứng

Các CPU hiện đại cung cấp phần mở rộng để hypervisor chạy guest trong một chế độ thực thi được kiểm soát. Hai họ công nghệ phổ biến trên x86 là:

- **Intel VT-x:** bổ sung các chế độ VMX root và VMX non-root cùng cơ chế VM entry/VM exit.
- **AMD-V (SVM):** cung cấp chế độ guest/host và cấu trúc điều khiển VMCB để quản lý trạng thái, sự kiện và điều kiện thoát khỏi guest.

Trên ARM, các phần mở rộng ảo hóa cung cấp EL2 cho hypervisor cùng cơ chế stage-2 address translation và các điều khiển liên quan.

Các công nghệ này cho phép guest kernel chạy ở mức đặc quyền mà nó mong đợi bên trong chế độ guest, trong khi CPU vẫn phân biệt guest với hypervisor. Trên Intel, VMX root/non-root là hai chế độ hoạt động của CPU khi VMX được bật; chúng không phải hai ring bổ sung trong mô hình ring 0–3. Guest vẫn có các mức CPL riêng bên trong VMX non-root.

### VMX root và VMX non-root

Trong mô hình Intel VT-x:

- **VMX root operation:** hypervisor thực thi và quản lý VM.
- **VMX non-root operation:** guest thực thi trong môi trường được kiểm soát.

Mỗi chế độ vẫn có các mức đặc quyền CPL. Vì vậy, một guest kernel có thể chạy ở CPL 0 trong VMX non-root, còn ứng dụng guest chạy ở CPL 3. Cách nói “hypervisor chạy ở ring -1” thường chỉ là cách diễn đạt không chính thức để mô tả lớp kiểm soát bổ sung; thuật ngữ chính xác của Intel là VMX root/non-root. Đây là hai chế độ hoạt động của CPU khi VMX được bật, không phải hai ring bổ sung.

### VMCS và VMCB

CPU cần một cấu trúc để lưu trạng thái guest, trạng thái host và các điều khiển quyết định khi nào guest được chạy hoặc phải thoát về hypervisor.

- Intel dùng **VMCS (Virtual Machine Control Structure)**. VMCS chứa các trường trạng thái guest/host, điều khiển VM entry, VM exit và điều kiện thực thi.
- AMD dùng **VMCB (Virtual Machine Control Block)** trong kiến trúc SVM. VMCB mô tả trạng thái guest và các điều khiển liên quan đến việc chạy guest.

Khi chuẩn bị chạy một vCPU, hypervisor thiết lập trạng thái cần thiết và yêu cầu CPU vào guest. Khi có VM exit, CPU lưu các thông tin thoát theo cơ chế kiến trúc và chuyển sang trạng thái host để hypervisor xử lý.

## 6. VM entry và VM exit

**VM entry** là quá trình chuyển từ hypervisor sang môi trường thực thi guest. **VM exit** là quá trình CPU dừng guest và chuyển quyền điều khiển về hypervisor vì một sự kiện hoặc thao tác cần được xử lý.

Những nguyên nhân VM exit thường gặp:

- Guest thực hiện một lệnh được cấu hình để gây exit, chẳng hạn một số thao tác với thanh ghi điều khiển, MSR hoặc I/O port.
- Guest truy cập bộ nhớ vi phạm quyền ánh xạ ở lớp hypervisor quản lý.
- Một ngắt hoặc sự kiện cần hypervisor điều phối.
- Guest thực hiện lệnh `HLT` và CPU được cấu hình để thoát trong trường hợp đó.
- Bộ đếm thời gian hoặc điều kiện lập lịch khiến hypervisor cần lấy lại CPU.
- Một số thao tác liên quan tới CPUID hoặc trạng thái máy được cấu hình để hypervisor can thiệp.

Khi VM exit xảy ra, hypervisor đọc nguyên nhân thoát, quyết định xử lý và có thể cập nhật trạng thái guest. Sau đó, hypervisor có thể tiếp tục guest bằng VM entry hoặc chuyển sang chạy một vCPU khác.

VM exit có chi phí vì CPU phải chuyển trạng thái và hypervisor cần xử lý sự kiện. Một workload gây nhiều exit, chẳng hạn truy cập I/O theo cách phải trap thường xuyên, có thể có hiệu năng thấp hơn. Thiết kế phần cứng và driver paravirtualized nhằm giảm những lần thoát không cần thiết.

## 7. Lập lịch vCPU lên CPU vật lý

**vCPU (virtual CPU)** là đơn vị CPU mà hypervisor trình bày cho một VM. Một VM có thể có một hoặc nhiều vCPU. Mỗi vCPU có trạng thái kiến trúc riêng như thanh ghi, bộ đếm chương trình và trạng thái điều khiển.

Hypervisor ánh xạ vCPU lên các CPU logic hoặc lõi vật lý có sẵn. vCPU thường được triển khai như một luồng có thể lập lịch trong host hoặc một thực thể tương đương tùy hypervisor.

```mermaid
flowchart TD
    A[Hàng đợi vCPU sẵn sàng] --> S[Hypervisor scheduler]
    S --> P0[CPU vật lý / logical CPU 0]
    S --> P1[CPU vật lý / logical CPU 1]
    S --> P2[CPU vật lý / logical CPU 2]
    P0 --> V1[vCPU VM A]
    P0 --> V2[vCPU VM B ở thời điểm khác]
    P1 --> V3[vCPU VM A]
    P2 --> V4[vCPU VM C]
```

Một vCPU không nhất thiết được gắn cố định với một lõi vật lý. Hypervisor có thể chuyển nó giữa các CPU vật lý theo chính sách lập lịch, affinity, NUMA topology và mức tải. Việc chuyển vCPU có thể ảnh hưởng cache và hiệu năng bộ nhớ, nên hệ thống thường cân nhắc locality.

### Overcommit vCPU

**CPU overcommit** xảy ra khi tổng số vCPU được cấp lớn hơn số CPU vật lý có thể chạy đồng thời. Ví dụ, máy chủ có 8 logical CPU nhưng được cấp tổng cộng 24 vCPU cho nhiều VM.

Overcommit giúp tận dụng tài nguyên nếu nhiều VM không dùng CPU cùng lúc. Nhưng khi nhiều VM đồng thời có tải CPU cao, vCPU phải chờ trong hàng đợi. Thời gian chờ này có thể làm tăng độ trễ, giảm throughput và khiến guest tưởng rằng CPU của nó bị chậm.

Hai chỉ số có liên quan nhưng được đo ở những phía khác nhau:

- **CPU ready time** thường được báo ở phía host/hypervisor: thời gian vCPU đã sẵn sàng chạy nhưng còn phải chờ được lập lịch lên CPU vật lý.
- **CPU steal time** thường được báo bên trong guest: thời gian guest có thể đã chạy nhưng CPU bị hypervisor dành cho công việc khác, theo cách guest/hypervisor hạch toán thời gian.

Giá trị cao của một trong hai chỉ số có thể cho thấy cạnh tranh CPU hoặc chính sách lập lịch chưa phù hợp. Cách định nghĩa và đơn vị đo cụ thể phụ thuộc nền tảng.

## 8. Ảo hóa bộ nhớ phối hợp với ảo hóa CPU

CPU virtualization không chỉ xử lý lệnh đặc quyền. Hypervisor còn phải cô lập bộ nhớ của các VM. Guest OS có hệ thống phân trang riêng và tin rằng nó quản lý địa chỉ vật lý của mình, nhưng các địa chỉ đó thực chất là **guest physical address (GPA)**.

Với nested paging, quá trình dịch địa chỉ thường gồm hai bước:

1. Bảng trang của guest dịch địa chỉ ảo (GVA) thành địa chỉ vật lý của guest (GPA).
2. Bảng trang do hypervisor quản lý dịch GPA thành địa chỉ vật lý máy chủ (HPA).

```mermaid
flowchart LR
    A[Guest Virtual Address<br/>GVA] -->|Guest page tables| B[Guest Physical Address<br/>GPA]
    B -->|EPT / NPT| C[Host Physical Address<br/>HPA]
    D[Guest OS quản lý bước 1] -.-> B
    E[Hypervisor quản lý bước 2] -.-> C
```

Intel gọi cơ chế dịch lớp hai là **EPT (Extended Page Tables)**; AMD gọi là **NPT (Nested Page Tables)** hoặc nested paging. Cơ chế này giúp guest quản lý page table của chính nó trong khi hypervisor kiểm soát trang vật lý máy chủ nào được VM truy cập.

Nếu guest truy cập GPA không được ánh xạ hoặc vi phạm quyền trong EPT/NPT, CPU có thể tạo VM exit để hypervisor xử lý. TLB có thể lưu kết quả dịch kết hợp để giảm chi phí dịch địa chỉ qua hai lớp.

Nested paging giúp đơn giản hóa việc chạy nhiều guest so với một số kỹ thuật shadow page table trước đây, nhưng vẫn có chi phí cho page walk, TLB miss và xử lý lỗi ánh xạ.

## 9. Ảo hóa ngắt, timer và thiết bị

Guest OS cần nhận ngắt từ timer, bộ điều khiển thiết bị và các vCPU khác. Nếu mọi ngắt đều phải chuyển qua hypervisor theo cách tốn kém, hiệu năng có thể giảm.

CPU và chipset hiện đại cung cấp các cơ chế hỗ trợ như:

- **Virtual APIC hoặc interrupt virtualization:** hỗ trợ phân phối và quản lý ngắt cho từng VM/vCPU với ít can thiệp hơn từ hypervisor.
- **Virtual timer:** cho phép guest sử dụng bộ đếm thời gian ảo và nhận ngắt timer theo thời gian mà hypervisor quản lý.
- **Posted interrupts hoặc cơ chế tương đương:** trong một số nền tảng, ngắt có thể được chuyển tới vCPU đích hiệu quả hơn, giảm số lần VM exit.
- **IOMMU:** kiểm soát việc thiết bị DMA truy cập vùng nhớ vật lý nào, hỗ trợ cô lập thiết bị được gán cho VM.

Các cơ chế cụ thể phụ thuộc thế hệ CPU, chipset, firmware và hypervisor. Không phải mọi máy có VT-x hoặc AMD-V đều bật hay hỗ trợ đầy đủ mọi tính năng tăng tốc I/O và ngắt.

## 10. Paravirtualization và hypercall

Trong ảo hóa phần cứng, guest có thể chạy mã kernel gần như không sửa đổi và các thao tác nhạy cảm được CPU/hypervisor kiểm soát. Tuy vậy, một số thao tác có thể hiệu quả hơn nếu guest biết nó đang chạy trong VM và sử dụng giao diện dành riêng.

**Hypercall** là lời gọi từ guest tới hypervisor, tương tự ý tưởng system call từ ứng dụng tới kernel. Guest yêu cầu một dịch vụ mà hypervisor cung cấp, chẳng hạn cập nhật trạng thái ảo hoặc phối hợp một thao tác không thể thực hiện trực tiếp.

**Paravirtualized driver** dùng giao thức tối ưu cho môi trường ảo để trao đổi dữ liệu với backend do hypervisor hoặc host cung cấp. Ví dụ, Virtio là một họ giao diện I/O paravirtualized phổ biến trong hệ sinh thái Linux và QEMU/KVM. Guest và host trao đổi qua các hàng đợi dùng chung cùng cơ chế thông báo, giảm nhu cầu mô phỏng từng thao tác thiết bị vật lý.

Paravirtualization không đồng nghĩa guest phải được sửa toàn bộ kernel. Có thể chỉ một phần giao diện hoặc driver dùng cơ chế paravirtualized, trong khi phần còn lại vẫn chạy bằng ảo hóa phần cứng.

## 11. Các loại hypervisor và vị trí của CPU virtualization

Hypervisor thường được phân thành hai nhóm theo cách triển khai:

| Loại | Đặc điểm | Ví dụ điển hình |
| --- | --- | --- |
| Type 1 (bare-metal) | Chạy trực tiếp trên phần cứng hoặc ở lớp nền tảng rất gần phần cứng; quản lý VM và tài nguyên máy chủ. | VMware ESXi, Microsoft Hyper-V, Xen. |
| Type 2 (hosted) | Chạy như một ứng dụng trên hệ điều hành host; dùng dịch vụ của host để quản lý VM. | Oracle VirtualBox, VMware Workstation. |

Phân loại này mô tả vị trí và cách triển khai hypervisor, không thay thế cho khái niệm privilege level hoặc VMX root/non-root. Cả hai loại đều cần cơ chế kiểm soát CPU, bộ nhớ và thiết bị để chạy guest an toàn.

## 12. Phần cứng hỗ trợ ảo hóa không tự động bảo đảm mọi thứ

VT-x, AMD-V hoặc ARM virtualization extensions là nền tảng quan trọng, nhưng để VM hoạt động cần nhiều điều kiện phối hợp:

- CPU phải hỗ trợ extension phù hợp.
- Firmware có thể cần bật tính năng ảo hóa trong cấu hình BIOS/UEFI.
- Hypervisor và kernel host phải được xây dựng với hỗ trợ tương ứng.
- Hệ điều hành khách phải tương thích với kiến trúc CPU ảo được trình bày.
- Một số tính năng như nested virtualization, IOMMU, interrupt remapping hoặc thiết bị passthrough cần hỗ trợ riêng ở CPU, chipset, firmware và hypervisor.

Hardware-assisted virtualization giảm độ phức tạp của trap-and-emulate và cải thiện hiệu năng, nhưng VM exit, page fault, TLB miss, lập lịch vCPU và truy cập I/O vẫn có chi phí. Hiệu năng còn phụ thuộc cấu hình VM, mức overcommit, NUMA, loại workload và driver.

Ảo hóa cũng không loại bỏ mọi rủi ro bảo mật. Hypervisor phải được cập nhật và cấu hình đúng; lỗ hổng ở hypervisor, firmware, thiết bị hoặc CPU có thể ảnh hưởng ranh giới giữa các VM. Một số lỗ hổng vi kiến trúc còn cho phép rò rỉ thông tin qua side channel dù quyền truy cập kiến trúc được cô lập.

## 13. Phân biệt VM với container

Máy ảo ảo hóa phần cứng và thường chạy một hệ điều hành khách có kernel riêng. Container chủ yếu cô lập tiến trình bằng các cơ chế của kernel host như namespaces và cgroups; container không tự có một kernel độc lập.

| Khía cạnh | Máy ảo | Container |
| --- | --- | --- |
| Lớp ảo hóa | Phần cứng và môi trường CPU/bộ nhớ/thiết bị ảo | Môi trường tiến trình do kernel host cô lập |
| Kernel | Mỗi VM thường có kernel guest riêng | Chia sẻ kernel của host |
| CPU | vCPU được hypervisor lập lịch lên CPU vật lý | Tiến trình/luồng container được kernel host lập lịch |
| Cách ly | Ranh giới hypervisor và phần cứng ảo | Ranh giới tiến trình, namespace, cgroup và cơ chế bảo mật kernel |
| Hệ điều hành | Có thể chạy guest OS tương thích với phần cứng ảo | Phải dùng kernel tương thích với host |

Một máy chủ có thể chạy container bên trong VM. Khi đó, hypervisor lập lịch vCPU của VM, còn kernel guest lập lịch các tiến trình và luồng container bên trong VM. Hai lớp lập lịch phối hợp nhưng giải quyết hai ranh giới tài nguyên khác nhau.

## 14. Ví dụ một lệnh nhạy cảm trong guest

Giả sử guest kernel cần thay đổi trạng thái điều khiển bộ nhớ. Nếu chạy trực tiếp trên máy vật lý, kernel có quyền thực hiện thao tác theo kiến trúc CPU. Trong VM, guest vẫn có thể chạy ở CPL 0 bên trong VMX non-root, nhưng CPU áp dụng các điều khiển VMX do hypervisor thiết lập.

Nếu thao tác được cấu hình gây VM exit, CPU lưu trạng thái guest và chuyển sang hypervisor. Hypervisor kiểm tra yêu cầu, xác định phạm vi ảnh hưởng và cập nhật trạng thái ảo tương ứng. Sau đó nó nạp lại guest state và tiếp tục thực thi guest. Nếu thao tác có thể chạy an toàn trực tiếp trong guest theo chính sách đã thiết lập, CPU có thể cho phép thực thi mà không cần exit.

Điểm cốt lõi là guest có thể vận hành như một kernel có đặc quyền trong thế giới ảo, nhưng quyền đó bị giới hạn trong tài nguyên của VM. Hypervisor vẫn kiểm soát cách VM tiếp cận CPU và phần cứng thật.

## 15. Những hiểu nhầm thường gặp

**“Hypervisor luôn chạy ở ring -1.”** Đây là cách nói rút gọn không chính thức trên x86. Intel định nghĩa VMX root và VMX non-root; mỗi chế độ còn có các mức CPL riêng. Không nên coi ring -1 là một ring thứ năm được thêm vào mô hình ring 0–3.

**“Guest kernel không thể chạy ở ring 0.”** Với VT-x, guest có thể chạy ở CPL 0 trong VMX non-root. CPU phân biệt guest với hypervisor bằng chế độ VMX, không đơn giản bằng cách hạ guest kernel xuống ring 3.

**“Mọi lệnh đặc quyền đều gây VM exit.”** Việc gây exit phụ thuộc kiến trúc và các trường điều khiển. Một số thao tác được thực hiện trực tiếp trong guest, một số bị chặn bởi kiểm tra quyền, một số tạo VM exit để hypervisor xử lý.

**“Có VT-x là mọi thao tác đều nhanh như máy thật.”** Lệnh tính toán thông thường có thể chạy gần native, nhưng VM exit, nested page walk, I/O ảo, lập lịch vCPU và tranh chấp tài nguyên vẫn tạo overhead.

**“Cấp 4 vCPU nghĩa là VM có 4 lõi vật lý riêng.”** vCPU là CPU ảo. Hypervisor có thể lập lịch chúng lên các lõi vật lý dùng chung với VM khác; cấu hình vCPU không tự tạo thêm lõi vật lý.

**“Ảo hóa CPU chỉ là mô phỏng lệnh.”** Ảo hóa CPU còn bao gồm trạng thái CPU, ngắt, timer, đặc quyền, lập lịch vCPU và phối hợp với ảo hóa bộ nhớ cùng thiết bị.

## Ghi nhớ

- Ảo hóa CPU tạo môi trường thực thi CPU ảo cho guest OS, trong khi hypervisor giữ quyền kiểm soát tài nguyên vật lý.
- Privileged instruction bị giới hạn theo mức quyền; sensitive instruction có thể đọc hoặc thay đổi trạng thái quan trọng cho việc kiểm soát tài nguyên.
- Trap-and-emulate cho phép hypervisor bắt thao tác cần kiểm soát, mô phỏng kết quả rồi cho guest tiếp tục.
- VT-x, AMD-V và ARM virtualization extensions bổ sung chế độ và điều khiển phần cứng cho guest; trên Intel cần phân biệt VMX root/non-root với CPL/ring.
- VM entry chuyển vào guest; VM exit chuyển về hypervisor. Exit quá thường xuyên có thể làm giảm hiệu năng.
- Hypervisor lập lịch vCPU lên CPU vật lý; overcommit giúp tăng mức sử dụng nhưng có thể gây CPU ready/steal time cao.
- EPT/NPT hỗ trợ dịch địa chỉ GPA sang HPA để hypervisor cô lập bộ nhớ của các VM.
- IOMMU, interrupt virtualization và paravirtualized driver hỗ trợ kiểm soát DMA, ngắt và giảm chi phí I/O.
- Hardware-assisted virtualization không loại bỏ overhead, yêu cầu cấu hình phù hợp hay các rủi ro bảo mật vi kiến trúc.
