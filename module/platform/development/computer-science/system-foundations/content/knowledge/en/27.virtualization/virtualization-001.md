# Ảo hóa phần cứng và mục đích chia sẻ một máy vật lý

Một máy chủ vật lý có thể sở hữu nhiều lõi CPU, dung lượng RAM lớn, ổ lưu trữ và các giao diện mạng. Nếu mỗi ứng dụng phải có một máy riêng, nhiều tài nguyên có thể bị bỏ phí, chi phí vận hành tăng và việc triển khai hệ thống trở nên cồng kềnh. **Ảo hóa phần cứng** cho phép chia một máy vật lý thành nhiều **máy ảo** (*virtual machine – VM*) để các hệ điều hành và ứng dụng khác nhau cùng sử dụng tài nguyên của máy đó.

Mỗi máy ảo được trình bày như một máy tính có CPU, bộ nhớ, đĩa và thiết bị mạng ảo. Phần mềm **hypervisor** (còn gọi là virtual machine monitor – VMM) quản lý việc tạo máy ảo, phân phối tài nguyên và kiểm soát truy cập tới phần cứng. Nhờ lớp trung gian này, nhiều hệ điều hành khách (*guest operating systems*) có thể hoạt động trên cùng một máy chủ.

Bài này thuộc chương **Ảo hóa** trong lộ trình nền tảng hệ thống máy tính. Trọng tâm là hiểu máy ảo chia sẻ phần cứng như thế nào, vai trò của hypervisor, các cơ chế ảo hóa CPU, bộ nhớ và thiết bị, cũng như lợi ích và giới hạn khi hợp nhất nhiều workload trên một máy vật lý.

## 1. Từ một máy vật lý đến nhiều máy ảo

Máy vật lý, còn gọi là **host** hoặc máy chủ vật lý, có phần cứng thực: bộ xử lý, RAM, bộ điều khiển lưu trữ, ổ đĩa, card mạng và các thiết bị ngoại vi. Hệ điều hành cài trực tiếp trên máy vật lý hoặc hypervisor quản lý phần cứng đó.

**Máy ảo** là một môi trường máy tính được tạo bằng phần mềm và phần cứng hỗ trợ ảo hóa. Hệ điều hành bên trong VM nhìn thấy một tập tài nguyên ảo như CPU ảo, RAM được cấp, đĩa ảo và card mạng ảo. Hệ điều hành đó được gọi là **guest OS** (hệ điều hành khách).

Ví dụ, một máy chủ có 32 lõi CPU logic và 128 GiB RAM có thể chạy nhiều VM:

| Máy ảo | CPU ảo được cấu hình | RAM được cấu hình | Vai trò ví dụ |
|---|---:|---:|---|
| VM A | 4 vCPU | 16 GiB | Ứng dụng web |
| VM B | 8 vCPU | 32 GiB | Cơ sở dữ liệu |
| VM C | 2 vCPU | 8 GiB | Máy chủ kiểm thử |
| VM D | 4 vCPU | 16 GiB | Dịch vụ nội bộ |

Các con số trên là cấu hình minh họa. Chúng không có nghĩa hypervisor đã dành riêng đúng số lõi vật lý tương ứng cho từng VM. Cách lập lịch vCPU, cấp phát RAM, giới hạn tài nguyên và mức độ overcommit phụ thuộc cấu hình hypervisor và tải thực tế.

~~~mermaid
flowchart TB
    subgraph HOST["Một máy chủ vật lý"]
        H["Hypervisor"]
        subgraph VMS["Các máy ảo độc lập"]
            A["VM A<br/>Guest OS + ứng dụng A"]
            B["VM B<br/>Guest OS + ứng dụng B"]
            C["VM C<br/>Guest OS + ứng dụng C"]
        end
        CPU["CPU vật lý"]
        RAM["RAM vật lý"]
        IO["Lưu trữ và thiết bị mạng"]
        H --- CPU
        H --- RAM
        H --- IO
        H --- A
        H --- B
        H --- C
    end
~~~

Sơ đồ thể hiện ý tưởng chia sẻ tài nguyên. Các VM có môi trường hệ điều hành riêng nhưng cùng phụ thuộc vào năng lực và tình trạng của máy chủ vật lý.

## 2. Hypervisor là gì?

**Hypervisor** là lớp phần mềm quản lý máy ảo. Nó tạo và vận hành VM, trình bày phần cứng ảo cho guest OS, lập lịch CPU ảo, quản lý bộ nhớ và kiểm soát các yêu cầu I/O. Hypervisor cũng thực thi các chính sách giới hạn và cách ly giữa các VM.

Có hai cách triển khai thường gặp:

### Hypervisor loại 1 (bare-metal)

Hypervisor loại 1 chạy trực tiếp trên phần cứng máy chủ. Nó quản lý tài nguyên vật lý và cung cấp môi trường cho các VM. Đây là mô hình phổ biến trong trung tâm dữ liệu và nền tảng máy chủ ảo hóa.

~~~mermaid
flowchart TB
    subgraph TYPE1["Hypervisor loại 1"]
        VM1["VM 1: Guest OS + ứng dụng"]
        VM2["VM 2: Guest OS + ứng dụng"]
        HV["Hypervisor"]
        HW["Phần cứng máy chủ"]
        VM1 --> HV
        VM2 --> HV
        HV --> HW
    end
~~~

Ưu điểm của mô hình này là đường quản lý tài nguyên trực tiếp và ít phụ thuộc vào một hệ điều hành host đa dụng. Tuy vậy, hypervisor vẫn là phần mềm phức tạp cần được cấu hình, cập nhật và bảo vệ.

### Hypervisor loại 2 (hosted)

Hypervisor loại 2 chạy như một ứng dụng trên hệ điều hành host. Nó dùng các dịch vụ và trình điều khiển thiết bị của hệ điều hành đó để truy cập phần cứng.

~~~mermaid
flowchart TB
    subgraph TYPE2["Hypervisor loại 2"]
        VM1["VM 1: Guest OS + ứng dụng"]
        VM2["VM 2: Guest OS + ứng dụng"]
        HV["Ứng dụng hypervisor"]
        HOST["Hệ điều hành host"]
        HW["Phần cứng máy tính"]
        VM1 --> HV
        VM2 --> HV
        HV --> HOST
        HOST --> HW
    end
~~~

Mô hình hosted thuận tiện cho máy cá nhân, học tập, thử nghiệm nhiều hệ điều hành hoặc chạy môi trường kiểm thử. Hiệu năng và khả năng truy cập thiết bị còn phụ thuộc hệ điều hành host.

| Tiêu chí | Loại 1 | Loại 2 |
|---|---|---|
| Vị trí chạy | Trực tiếp trên phần cứng | Trên một hệ điều hành host |
| Môi trường thường gặp | Máy chủ, trung tâm dữ liệu, hạ tầng đám mây | Máy cá nhân, phòng lab, môi trường phát triển |
| Phụ thuộc hệ điều hành host đa dụng | Không cần lớp host đa dụng theo mô hình hosted | Có |
| Quản lý thiết bị | Qua hypervisor và các thành phần quản lý liên quan | Thường đi qua hệ điều hành host |

Ranh giới giữa hai loại có thể khác nhau ở từng sản phẩm; một số nền tảng có kiến trúc quản lý lai hoặc thành phần điều khiển chạy trong một hệ điều hành đặc biệt. Khi đánh giá sản phẩm, cần xem kiến trúc triển khai thực tế thay vì chỉ dựa vào tên gọi.

## 3. CPU ảo: vCPU dùng CPU vật lý như thế nào?

Trong VM, guest OS nhìn thấy một hoặc nhiều **CPU ảo** (*virtual CPU – vCPU*). Hypervisor lập lịch vCPU lên các CPU logic của máy vật lý. Một vCPU không nhất thiết gắn cố định với một lõi vật lý; nó có thể được chạy luân phiên trên các CPU logic khác nhau theo chính sách lập lịch.

Ví dụ, máy chủ có 8 CPU logic nhưng tổng cấu hình của các VM là 16 vCPU. Điều này có thể hoạt động vì các VM thường không sử dụng tất cả vCPU cùng một lúc. Hypervisor phân chia thời gian CPU cho các vCPU. Đây là **overcommit CPU**. Nếu nhiều VM cùng có tải tính toán cao, chúng phải tranh chấp thời gian xử lý và độ trễ có thể tăng.

### Vì sao CPU cần hỗ trợ ảo hóa?

CPU có các mức đặc quyền để bảo vệ hệ thống. Mã ứng dụng thường chạy ở chế độ ít đặc quyền; kernel cần quyền cao hơn để quản lý bộ nhớ, thiết bị và các thao tác hệ thống. Nếu nhiều guest OS cùng chạy, mỗi guest cần cảm giác rằng nó có thể quản lý máy của mình, trong khi hypervisor vẫn phải giữ quyền kiểm soát phần cứng thật.

Các công nghệ hỗ trợ ảo hóa CPU như Intel VT-x và AMD-V cung cấp chế độ thực thi và cơ chế chuyển điều khiển phù hợp cho hypervisor. Tên và chi tiết triển khai phụ thuộc nhà sản xuất CPU.

Khi guest thực hiện một thao tác cần hypervisor kiểm soát, CPU có thể chuyển điều khiển sang hypervisor qua cơ chế thoát VM (*VM exit*). Hypervisor xử lý hoặc mô phỏng kết quả cần thiết rồi cho guest tiếp tục bằng cơ chế vào VM (*VM entry*). Không phải mọi lệnh của guest đều cần thoát VM; phần lớn lệnh thông thường có thể chạy trực tiếp trên CPU trong chế độ được ảo hóa.

~~~mermaid
flowchart TD
    G["Guest OS đang chạy trên vCPU"] --> OP{"Thao tác cần hypervisor xử lý?"}
    OP -->|Không| RUN["CPU thực thi lệnh guest"]
    RUN --> G
    OP -->|Có| EXIT["VM exit: chuyển điều khiển"]
    EXIT --> HV["Hypervisor kiểm tra và xử lý"]
    HV --> ENTRY["VM entry: cho guest chạy tiếp"]
    ENTRY --> G
~~~

Nhờ hỗ trợ phần cứng, hypervisor không cần phải dịch lại mọi lệnh CPU thông thường. Tuy nhiên, việc quản lý ngắt, bộ định thời, trạng thái CPU, thiết bị và các thao tác đặc quyền vẫn cần phối hợp giữa phần cứng và phần mềm ảo hóa.

### Chia sẻ CPU không đồng nghĩa có hiệu năng cố định

Hypervisor thường dùng bộ lập lịch để quyết định vCPU nào được chạy. Một số nền tảng cho phép đặt giới hạn, mức ưu tiên, trọng số hoặc CPU affinity. Những thiết lập này ảnh hưởng tới khả năng cạnh tranh tài nguyên.

Khi một VM có 4 vCPU, điều đó có nghĩa guest OS được trình bày 4 bộ xử lý logic. Nó không bảo đảm VM luôn nhận được năng lực tương đương 4 lõi vật lý chuyên dụng. Nếu yêu cầu độ trễ thấp hoặc tải CPU ổn định, cần đo mức sử dụng, thời gian chờ CPU và mức tranh chấp trên host.

## 4. Bộ nhớ ảo hóa: từ địa chỉ của guest tới RAM máy chủ

Guest OS cũng cần quản lý bộ nhớ như khi chạy trên máy thật. Nó tạo ánh xạ từ **địa chỉ ảo của tiến trình** tới **địa chỉ vật lý của guest**. Nhưng địa chỉ vật lý mà guest nhìn thấy vẫn là một lớp trừu tượng: hypervisor phải ánh xạ tiếp tới RAM vật lý của host.

Có thể phân biệt ba loại địa chỉ:

1. **Địa chỉ ảo của tiến trình (GVA – Guest Virtual Address):** địa chỉ mà chương trình bên trong VM sử dụng.
2. **Địa chỉ vật lý của guest (GPA – Guest Physical Address):** địa chỉ mà guest OS nghĩ là vị trí RAM vật lý của máy ảo.
3. **Địa chỉ vật lý của host (HPA – Host Physical Address):** vị trí thực trong bộ nhớ vật lý của máy chủ.

Luồng dịch khái quát:

~~~mermaid
flowchart LR
    GVA["Địa chỉ ảo của tiến trình (GVA)"]
    GPA["Địa chỉ vật lý của guest (GPA)"]
    HPA["Địa chỉ vật lý của host (HPA)"]
    GVA -->|"Bảng trang của guest"| GPA
    GPA -->|"Ánh xạ của hypervisor"| HPA
    HPA --> RAM["RAM vật lý"]
~~~

CPU hiện đại hỗ trợ dịch địa chỉ hai chiều sâu bằng các cơ chế như Intel EPT (*Extended Page Tables*) hoặc AMD NPT (*Nested Page Tables*). Chúng cho phép phần cứng phối hợp ánh xạ của guest và ánh xạ do hypervisor quản lý. Tên gọi và cấu trúc bảng phụ thuộc nền tảng.

Khi guest truy cập một trang hợp lệ, phần cứng có thể dùng TLB để lưu bản dịch hiệu quả. Nếu ánh xạ không tồn tại hoặc quyền truy cập không phù hợp, có thể phát sinh lỗi trang cho guest hoặc sự kiện cần hypervisor xử lý, tùy tầng ánh xạ gây ra vấn đề.

### Hypervisor cấp RAM cho VM như thế nào?

Khi tạo VM, người quản trị cấu hình một lượng RAM mà guest được nhìn thấy, chẳng hạn 8 GiB. Hypervisor quản lý việc liên kết vùng bộ nhớ guest với RAM vật lý của host. Tùy nền tảng, RAM có thể được cấp phát trước, cấp phát theo nhu cầu, chia sẻ các trang giống nhau hoặc điều chỉnh theo chính sách bộ nhớ.

Nếu tổng RAM cấu hình cho các VM vượt quá RAM vật lý, hệ thống có thể **overcommit bộ nhớ**. Đây là cách tận dụng thực tế rằng không phải mọi VM đều dùng hết phần RAM được cấu hình cùng lúc. Tuy nhiên, khi nhu cầu bộ nhớ tăng cao, host có thể phải thu hồi, nén, hoán đổi hoặc từ chối cấp phát thêm. Việc thiếu RAM nghiêm trọng có thể làm hiệu năng giảm mạnh.

Một số hypervisor cung cấp cơ chế ballooning: một trình điều khiển trong guest nhận yêu cầu thu hồi một phần bộ nhớ từ hypervisor, để host có thể tái phân phối tài nguyên đó. Hiệu quả phụ thuộc vào guest OS, trình điều khiển và chính sách của nền tảng.

## 5. Thiết bị và I/O ảo hóa

Ngoài CPU và RAM, VM cần đĩa, card mạng, bộ điều khiển lưu trữ, thiết bị USB hoặc thiết bị đồ họa. Guest OS nhìn thấy các **thiết bị ảo** mà hypervisor trình bày. Khi guest gửi yêu cầu đọc đĩa hoặc truyền gói mạng, yêu cầu phải được chuyển tới thiết bị vật lý hoặc một dịch vụ lưu trữ/mạng ở host.

Ba cách triển khai thường gặp:

### Mô phỏng thiết bị (device emulation)

Hypervisor trình bày một thiết bị có giao diện giống phần cứng mà guest OS đã biết. Guest dùng trình điều khiển tương ứng; hypervisor chuyển các thao tác tới thiết bị hoặc dịch vụ thực. Cách này có tính tương thích tốt, nhưng mô phỏng có thể làm tăng chi phí xử lý.

### Thiết bị paravirtualized

Guest sử dụng trình điều khiển được thiết kế để phối hợp với hypervisor, ví dụ các giao diện VirtIO trong nhiều môi trường ảo hóa. Vì hai phía hiểu giao thức tối ưu, chúng có thể giảm số lần mô phỏng thao tác phần cứng truyền thống và cải thiện hiệu năng.

### Gán thiết bị trực tiếp (device passthrough)

Một thiết bị vật lý hoặc một chức năng thiết bị có thể được gán trực tiếp cho VM, thường với sự hỗ trợ của IOMMU và công nghệ như SR-IOV đối với một số card mạng. Cách này có thể giảm chi phí đường I/O, nhưng làm phức tạp việc chia sẻ thiết bị, di chuyển VM và quản lý tương thích.

| Cách truy cập | Cơ chế | Đặc điểm chính |
|---|---|---|
| Mô phỏng | Guest dùng thiết bị ảo tương thích phần cứng; hypervisor mô phỏng thao tác | Tương thích rộng, có thể tốn chi phí mô phỏng |
| Paravirtualization | Driver guest giao tiếp bằng giao thức tối ưu với hypervisor | Hiệu quả tốt khi có driver phù hợp |
| Passthrough | Gán thiết bị hoặc chức năng thiết bị cho VM | Có thể đạt hiệu năng cao, giảm tính linh hoạt chia sẻ/di chuyển |

Đối với lưu trữ, một đĩa ảo có thể được lưu thành tệp hoặc vùng logic trên hệ thống lưu trữ host. Guest nhìn thấy thiết bị đĩa của riêng mình, trong khi dữ liệu thực được đặt trên SSD, HDD, hệ thống SAN, NAS hoặc dịch vụ lưu trữ mạng.

## 6. Vì sao chia sẻ một máy vật lý?

Ảo hóa phần cứng giải quyết một số nhu cầu vận hành phổ biến.

### Hợp nhất máy chủ và tăng mức sử dụng tài nguyên

Nhiều dịch vụ nhỏ hoặc có tải không liên tục có thể chạy trên các VM cùng một host. Thay vì duy trì một máy vật lý riêng cho từng dịch vụ, tổ chức có thể hợp nhất workload để sử dụng CPU, RAM, lưu trữ và mạng hiệu quả hơn.

Ví dụ, một máy chủ cũ chỉ dùng trung bình 8% CPU có thể đang lãng phí phần lớn năng lực. Chuyển nhiều dịch vụ phù hợp sang các VM trên một cụm máy chủ có thể tăng mức sử dụng tổng thể và giảm số máy phải cấp điện, làm mát và bảo trì. Mức hợp nhất cần được tính dựa trên tải đỉnh, yêu cầu sẵn sàng và dự phòng, không chỉ dựa trên mức trung bình.

### Cách ly môi trường và xung đột phần mềm

Mỗi VM có kernel, tiến trình, thư viện và cấu hình hệ điều hành riêng. Một ứng dụng cần phiên bản hệ điều hành hoặc thư viện khác có thể chạy trong VM riêng mà ít ảnh hưởng tới môi trường của VM khác.

Ảo hóa cũng hữu ích cho kiểm thử: nhóm phát triển có thể tạo môi trường gần với máy chủ triển khai, thử nâng cấp hệ điều hành hoặc tái hiện lỗi trong một VM có thể khôi phục.

### Cấp phát và thu hồi linh hoạt

VM có thể được tạo từ mẫu, sao chép, mở rộng cấu hình hoặc xóa bằng thao tác quản trị. Điều này giúp cung cấp môi trường mới nhanh hơn việc mua và lắp đặt máy vật lý cho từng nhu cầu.

### Khôi phục và di chuyển workload

Một số nền tảng hỗ trợ snapshot, sao lưu và di chuyển VM giữa các host. **Live migration** có thể chuyển một VM đang chạy sang host khác với thời gian gián đoạn nhỏ, nếu CPU, mạng, lưu trữ và cấu hình của hai host đáp ứng điều kiện tương thích.

Snapshot ghi lại trạng thái của VM tại một thời điểm theo cách nền tảng hỗ trợ. Snapshot hữu ích trước khi thử thay đổi, nhưng không nên mặc định coi đó là bản sao lưu độc lập: snapshot có thể phụ thuộc vào đĩa gốc, chuỗi snapshot và cùng hệ thống lưu trữ.

### Hỗ trợ hạ tầng đám mây

Nhiều dịch vụ hạ tầng đám mây cung cấp máy ảo theo cấu hình CPU, RAM, lưu trữ và mạng. Nhà cung cấp vận hành phần cứng và lớp ảo hóa; khách hàng tạo VM theo nhu cầu và quản lý hệ điều hành, ứng dụng trong phạm vi dịch vụ được cung cấp.

## 7. Cách ly giữa các máy ảo và giới hạn bảo mật

Một mục tiêu quan trọng của hypervisor là ngăn VM này truy cập trái phép bộ nhớ, trạng thái CPU hoặc thiết bị của VM khác. Việc cách ly dựa trên nhiều lớp:

- **CPU:** hypervisor kiểm soát chế độ đặc quyền và lập lịch vCPU.
- **Bộ nhớ:** ánh xạ địa chỉ và quyền truy cập ngăn guest sử dụng vùng RAM của VM khác.
- **Thiết bị:** truy cập I/O đi qua mô hình thiết bị ảo, bộ điều khiển và cơ chế gán thiết bị.
- **Quản trị:** quyền tạo, sửa, kết nối console, gắn đĩa và di chuyển VM cần được kiểm soát.
- **Mạng:** switch ảo, VLAN, firewall và chính sách mạng giúp kiểm soát luồng giữa VM và mạng bên ngoài.

~~~mermaid
flowchart TB
    VM_A["VM A"]
    VM_B["VM B"]
    VM_C["VM C"]
    HV["Hypervisor và cơ chế cách ly"]
    CPU["Lập lịch CPU"]
    MEM["Ánh xạ và bảo vệ bộ nhớ"]
    DEV["Kiểm soát thiết bị I/O"]
    NET["Mạng ảo và chính sách mạng"]
    VM_A --> HV
    VM_B --> HV
    VM_C --> HV
    HV --> CPU
    HV --> MEM
    HV --> DEV
    HV --> NET
~~~

Ảo hóa tạo ranh giới cách ly hữu ích, nhưng không phải bảo đảm tuyệt đối. Lỗ hổng trong hypervisor, trình điều khiển, firmware hoặc cấu hình quản trị có thể làm suy yếu ranh giới đó. Vì vậy, cần cập nhật bản vá, giới hạn quyền quản trị, tách mạng quản lý, bảo vệ thông tin xác thực và giám sát hoạt động bất thường.

Một số rủi ro còn liên quan tới phần cứng dùng chung. Ví dụ, các VM cùng chia sẻ cache CPU hoặc tài nguyên I/O có thể ảnh hưởng hiệu năng của nhau; một số kiểu tấn công kênh kề (*side-channel*) khai thác khác biệt về thời gian hoặc hành vi tài nguyên dùng chung. Việc đánh giá rủi ro cần xét mô hình đe dọa và biện pháp giảm thiểu của nền tảng.

## 8. Overcommit và tranh chấp tài nguyên

Ảo hóa cho phép tổng tài nguyên ảo được cấu hình lớn hơn tài nguyên vật lý ở một số chiều. Cách làm này được gọi là **overcommit**. Ví dụ, host có 16 CPU logic nhưng tổng cấu hình VM là 24 vCPU. Điều đó có thể hợp lý nếu các VM không cùng bận ở mức cao.

Overcommit là quyết định đánh đổi giữa mức sử dụng và rủi ro tranh chấp. Nó không tạo thêm năng lực vật lý.

| Tài nguyên | Overcommit có thể có nghĩa gì? | Khi quá tải |
|---|---|---|
| CPU | Tổng vCPU lớn hơn số CPU logic host | vCPU phải chờ được lập lịch; độ trễ tăng |
| RAM | Tổng RAM VM được cấu hình lớn hơn RAM host có thể cung cấp | Ballooning, nén/hoán đổi hoặc thiếu bộ nhớ; hiệu năng giảm |
| Lưu trữ | Nhiều đĩa ảo cùng dùng dung lượng backend hoặc cấp phát mỏng | Hết dung lượng vật lý, tăng độ trễ I/O |
| Mạng | Nhiều VM chia sẻ băng thông cổng mạng vật lý | Nghẽn hàng đợi, mất gói hoặc tăng độ trễ |

Quản trị viên cần theo dõi mức sử dụng, thời gian chờ CPU, áp lực bộ nhớ, độ trễ lưu trữ và băng thông mạng. Khi thiết kế dung lượng, phải tính cả tải đỉnh, dự phòng cho lỗi host và khả năng tăng trưởng.

## 9. Máy ảo khác container như thế nào?

Máy ảo và container đều hỗ trợ đóng gói workload và tách môi trường, nhưng chúng ảo hóa ở các lớp khác nhau.

| Tiêu chí | Máy ảo (VM) | Container |
|---|---|---|
| Lớp ảo hóa | Phần cứng máy tính | Môi trường thực thi ở mức hệ điều hành |
| Kernel | Mỗi VM thường chạy guest kernel riêng | Các container trên cùng host thường dùng chung kernel host |
| Môi trường hệ điều hành | Có thể chạy guest OS khác với host nếu kiến trúc hỗ trợ | Phụ thuộc kernel của host và khả năng tương thích |
| Chi phí tài nguyên | Thường lớn hơn do có guest OS và thiết bị ảo | Thường nhẹ hơn, khởi động nhanh |
| Cách ly | Ranh giới hypervisor và phần cứng ảo | Namespace, cgroup và các cơ chế bảo vệ kernel |
| Trường hợp dùng | Nhiều hệ điều hành, cách ly kernel, workload cần môi trường máy riêng | Đóng gói ứng dụng, triển khai dịch vụ linh hoạt |

Container không phải một máy ảo nhỏ theo nghĩa có kernel riêng. Một nền tảng container có thể chạy bên trong VM: VM cung cấp ranh giới máy ảo, còn container tổ chức nhiều ứng dụng trên hệ điều hành guest.

~~~mermaid
flowchart TB
    subgraph VM_MODEL["Mô hình máy ảo"]
        H1["Phần cứng"]
        HV["Hypervisor"]
        G1["Guest OS 1"]
        G2["Guest OS 2"]
        A1["Ứng dụng A"]
        A2["Ứng dụng B"]
        H1 --> HV
        HV --> G1
        HV --> G2
        G1 --> A1
        G2 --> A2
    end
    subgraph CONTAINER_MODEL["Mô hình container trên một host"]
        H2["Phần cứng"]
        OS["Kernel hệ điều hành host"]
        C1["Container A"]
        C2["Container B"]
        H2 --> OS
        OS --> C1
        OS --> C2
    end
~~~

Lựa chọn VM hay container phụ thuộc yêu cầu về kernel, mức cách ly, khả năng tương thích, mật độ triển khai, thời gian khởi động và cách vận hành. Hai công nghệ thường được kết hợp thay vì loại trừ nhau.

## 10. Ví dụ quy trình triển khai một máy ảo

Giả sử nhóm vận hành cần một máy chủ Linux để chạy dịch vụ thử nghiệm. Quy trình khái quát:

1. **Chọn host và kiểm tra năng lực:** xác nhận CPU có hỗ trợ ảo hóa, RAM còn đủ, dung lượng lưu trữ và mạng đáp ứng nhu cầu.
2. **Tạo VM:** đặt số vCPU, RAM, đĩa ảo, card mạng và firmware ảo phù hợp.
3. **Gắn bộ cài:** chọn ảnh cài đặt hệ điều hành (*ISO image*) hoặc mẫu VM có sẵn.
4. **Cài guest OS:** khởi động VM, cài hệ điều hành và cập nhật bản vá.
5. **Cài công cụ guest:** cài driver paravirtualized hoặc công cụ tích hợp nếu nền tảng yêu cầu.
6. **Cấu hình mạng và bảo mật:** đặt địa chỉ, firewall, tài khoản, quyền truy cập và chính sách cập nhật.
7. **Triển khai ứng dụng:** cài dịch vụ, cấu hình dữ liệu và kiểm tra khả năng kết nối.
8. **Theo dõi và sao lưu:** giám sát CPU, RAM, I/O, dung lượng đĩa và lập lịch sao lưu phù hợp.

Ví dụ cấu hình ban đầu cho môi trường kiểm thử:

| Thành phần | Cấu hình minh họa |
|---|---|
| vCPU | 2 |
| RAM | 4 GiB |
| Đĩa ảo | 40 GiB, cấp phát mỏng nếu backend hỗ trợ |
| Mạng | Một card mạng ảo nối vào mạng thử nghiệm |
| Hệ điều hành | Bản phân phối Linux phù hợp với ứng dụng |

Đây không phải cấu hình tối ưu cho mọi ứng dụng. Cần đo tải thực tế và điều chỉnh theo yêu cầu của dịch vụ.

## 11. Những khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Điểm cần phân biệt |
|---|---|---|
| Host | Máy vật lý hoặc hệ điều hành host trong mô hình hosted | Cần xác định đang nói tới phần cứng hay OS host |
| Guest | Hệ điều hành chạy bên trong VM | Không phải hypervisor |
| Hypervisor | Lớp quản lý và trình bày phần cứng ảo | Không phải guest OS |
| VM | Máy tính ảo với tài nguyên và trạng thái riêng | Không nhất thiết có lõi CPU vật lý dành riêng |
| vCPU | Bộ xử lý logic được trình bày cho guest | Được lập lịch trên CPU vật lý |
| Snapshot | Điểm trạng thái của VM theo cơ chế nền tảng | Không mặc nhiên thay thế bản sao lưu |
| Live migration | Di chuyển VM đang chạy giữa các host | Cần điều kiện tương thích và hạ tầng phù hợp |
| Overcommit | Cấu hình tổng tài nguyên ảo vượt tài nguyên vật lý ở một chiều | Không làm tăng tài nguyên thật |

## 12. Giới hạn và chi phí của ảo hóa

Ảo hóa đem lại tính linh hoạt nhưng cũng có chi phí:

- **Chi phí xử lý:** chuyển đổi ngữ cảnh, xử lý VM exit, dịch địa chỉ và đường I/O ảo có thể tạo thêm độ trễ.
- **Tranh chấp tài nguyên:** nhiều VM dùng chung CPU, RAM, cache, lưu trữ và mạng. Tải của một VM có thể ảnh hưởng VM khác.
- **Quản trị phức tạp:** cần quản lý hypervisor, firmware, driver, mẫu VM, mạng ảo, kho đĩa và quyền quản trị.
- **Điểm lỗi tập trung:** nếu một host vật lý gặp sự cố, nhiều VM trên host đó có thể cùng bị ảnh hưởng. Cụm HA và dự phòng giúp giảm rủi ro nhưng cần thiết kế và kiểm thử.
- **Giới hạn thiết bị:** một số thiết bị đặc thù khó ảo hóa, chia sẻ hoặc di chuyển giữa host.
- **Chi phí cấp phép và lưu trữ:** nền tảng ảo hóa, hệ điều hành guest, backup và lưu trữ có thể phát sinh chi phí đáng kể.

Trong một số workload yêu cầu độ trễ cực thấp hoặc truy cập thiết bị chuyên dụng, chạy trực tiếp trên phần cứng hoặc dùng passthrough có thể phù hợp hơn. Quyết định cần dựa trên phép đo và yêu cầu vận hành.

## 13. Cách đánh giá một thiết kế ảo hóa

Khi quyết định đặt nhiều dịch vụ trên cùng một host, hãy lần lượt trả lời:

1. **Workload cần gì?** Ước lượng CPU, RAM, dung lượng, IOPS, băng thông và độ trễ ở cả mức trung bình lẫn đỉnh.
2. **Ranh giới cách ly ra sao?** Xác định guest OS, quyền quản trị, vùng mạng và mức độ tin cậy giữa các workload.
3. **Có thể chia sẻ tài nguyên nào?** Chọn cấu hình vCPU, RAM, đĩa và thiết bị ảo; quyết định có overcommit hay không.
4. **Khi host lỗi thì điều gì xảy ra?** Xác định backup, khôi phục, HA, live migration và năng lực host dự phòng.
5. **Đo và điều chỉnh thế nào?** Theo dõi CPU ready/wait, áp lực RAM, độ trễ I/O, băng thông và các chỉ số ứng dụng.

**Ghi nhớ:** Ảo hóa phần cứng dùng hypervisor để trình bày một máy vật lý thành nhiều máy ảo. Mỗi VM có hệ điều hành khách và tài nguyên ảo riêng; hypervisor lập lịch CPU, ánh xạ bộ nhớ và điều phối I/O để các VM chia sẻ phần cứng. Cách làm này giúp hợp nhất máy chủ, cách ly môi trường, cấp phát linh hoạt và hỗ trợ vận hành đám mây. Hiệu quả phụ thuộc vào cách phân bổ tài nguyên, tải thực tế, chất lượng cách ly và năng lực quản trị host.
