# Triển khai trên máy vật lý và máy ảo

## 1. Nền tảng thực thi trong triển khai ứng dụng

Nền tảng thực thi (execution platform) là hạ tầng cung cấp tài nguyên và môi trường để ứng dụng khởi chạy, nhận yêu cầu và xử lý công việc. Nền tảng quyết định ứng dụng sử dụng CPU, bộ nhớ, lưu trữ, mạng, hệ điều hành và danh tính thực thi như thế nào. Trong các mô hình triển khai phổ biến, ứng dụng có thể chạy trực tiếp trên **máy chủ vật lý** hoặc trong **máy ảo (virtual machine, VM)**.

Hai mô hình này đều cung cấp một hệ điều hành để cài runtime và chạy ứng dụng. Khác biệt chính nằm ở cách tài nguyên phần cứng được cấp phát và cách cô lập workload. Với máy vật lý, hệ điều hành chạy trực tiếp trên phần cứng. Với máy ảo, một lớp ảo hóa phân chia tài nguyên của máy chủ vật lý thành nhiều máy tính logic độc lập; mỗi VM có hệ điều hành, CPU, bộ nhớ, đĩa và thiết bị mạng ảo của riêng nó.

Ví dụ, một dịch vụ Java có thể được cài trực tiếp trên máy Linux vật lý trong trung tâm dữ liệu. Cũng dịch vụ đó có thể chạy trên một VM Linux được cấp từ cụm ảo hóa hoặc từ nhà cung cấp cloud. Artifact của ứng dụng có thể giống nhau, nhưng cách chuẩn bị hệ điều hành, cấp tài nguyên, cấu hình mạng, bảo mật và vận hành sẽ phụ thuộc vào nền tảng đích.

Khi chọn nền tảng thực thi, nhóm triển khai cần trả lời các câu hỏi:

- Ứng dụng cần bao nhiêu CPU, bộ nhớ, dung lượng đĩa và băng thông mạng?
- Có yêu cầu đặc biệt về phần cứng, độ trễ, thiết bị hoặc giấy phép hệ điều hành không?
- Workload cần mức cô lập nào giữa các ứng dụng và nhóm vận hành?
- Nền tảng có thể mở rộng, thay thế hoặc khôi phục khi máy gặp sự cố ra sao?
- Ai chịu trách nhiệm vá hệ điều hành, hypervisor, firmware và lớp mạng?
- Làm thế nào để tạo lại môi trường nhất quán và truy vết thay đổi?

## 2. Triển khai trực tiếp trên máy chủ vật lý

Máy chủ vật lý (physical server hoặc bare-metal server) là máy tính có CPU, RAM, thiết bị lưu trữ và giao diện mạng thực. Hệ điều hành được cài trực tiếp trên máy, sau đó runtime và ứng dụng được cài hoặc khởi chạy trên hệ điều hành đó.

~~~text
Ứng dụng / dịch vụ
        |
Runtime và thư viện
        |
Hệ điều hành máy chủ
        |
CPU - RAM - Disk - NIC
        |
Máy chủ vật lý
~~~

### Cách triển khai

Một quy trình triển khai trên máy vật lý thường gồm các bước:

1. **Chuẩn bị phần cứng:** chọn máy có kiến trúc CPU, dung lượng RAM, thiết bị lưu trữ và card mạng phù hợp. Kiểm tra nguồn điện, làm mát, firmware và khả năng thay thế linh kiện.
2. **Cài đặt hệ điều hành:** cài hệ điều hành được hỗ trợ, phân vùng đĩa, thiết lập hostname, múi giờ, tài khoản quản trị và cơ chế cập nhật bảo mật.
3. **Cấu hình mạng và danh tính:** đặt địa chỉ IP hoặc cấu hình DHCP, DNS, route, firewall, chứng thư và quyền truy cập quản trị.
4. **Cài runtime và phụ thuộc:** cài JRE, .NET runtime, web server, agent giám sát hoặc thư viện hệ thống cần thiết.
5. **Cung cấp cấu hình và secret:** nạp tham số theo môi trường, cấp quyền đọc secret và kiểm tra cấu hình trước khi chạy.
6. **Triển khai artifact:** tải đúng phiên bản từ artifact repository, kiểm tra checksum hoặc chữ ký nếu có, cài đặt và cấu hình lệnh khởi chạy.
7. **Xác minh vận hành:** kiểm tra tiến trình, cổng lắng nghe, log, health endpoint, kết nối phụ thuộc và khả năng nhận lưu lượng.

Quy trình này có thể được tự động hóa bằng công cụ quản lý cấu hình và triển khai từ xa. Tự động hóa giúp nhiều máy có cùng cấu hình cơ sở, giảm thao tác thủ công và lưu lại lịch sử thay đổi. Tuy nhiên, phần cứng vật lý vẫn cần được quản lý riêng: kiểm kê tài sản, firmware, tình trạng đĩa, nguồn điện, nhiệt độ và quy trình thay thế máy.

### Ưu điểm và giới hạn

Máy vật lý cho phép sử dụng trực tiếp tài nguyên phần cứng và kiểm soát sâu cấu hình máy. Mô hình này hữu ích với workload cần hiệu năng ổn định, I/O lớn, thiết bị chuyên dụng, GPU hoặc yêu cầu đặc biệt về độ trễ. Một số hệ thống cũ cũng được thiết kế gắn chặt với phần cứng hoặc mô hình cài đặt bare metal.

Đổi lại, tài nguyên thường khó chia sẻ linh hoạt giữa nhiều workload. Khi một máy chỉ chạy một ứng dụng nhỏ, phần CPU hoặc RAM còn dư có thể bị lãng phí. Mở rộng công suất thường đòi hỏi mua, lắp đặt, cấp nguồn, đấu nối mạng và cài đặt máy mới. Nếu một máy hỏng, việc thay thế có thể mất thời gian và cần kế hoạch phục hồi rõ ràng.

Máy vật lý cũng không tự động đồng nghĩa với hiệu năng cao hoặc bảo mật tốt. Cấu hình sai, chia sẻ tài khoản quản trị, thiếu vá lỗi, lưu trữ không có dự phòng hoặc mạng không được phân vùng vẫn có thể gây sự cố. Nhóm vận hành cần quản lý cả phần cứng và hệ điều hành.

## 3. Triển khai trên máy ảo

Máy ảo là một máy tính được mô phỏng bằng phần mềm. Hệ thống ảo hóa tạo ra phần cứng logic như CPU ảo, RAM ảo, đĩa ảo và card mạng ảo cho từng VM. Hệ điều hành khách (guest operating system) chạy bên trong VM và thường không cần biết chi tiết máy chủ vật lý bên dưới.

Lớp phần mềm quản lý máy ảo thường được gọi là **hypervisor** hoặc virtual machine monitor. Hypervisor phân bổ tài nguyên, lập lịch CPU, quản lý bộ nhớ, thiết bị ảo và cô lập các VM.

~~~text
VM A                         VM B
Ứng dụng A                   Ứng dụng B
Runtime A                    Runtime B
Guest OS A                   Guest OS B
CPU/RAM/Disk/NIC ảo          CPU/RAM/Disk/NIC ảo
       \                         /
        \                       /
             Hypervisor
                  |
       CPU / RAM / Storage / NIC
                  |
           Máy chủ vật lý
~~~

Máy chủ vật lý chạy hypervisor được gọi là host. Hệ điều hành bên trong VM được gọi là guest. Một host có thể chạy nhiều VM, tùy theo năng lực phần cứng, chính sách phân bổ và mức sử dụng tài nguyên thực tế.

### Hypervisor loại 1 và loại 2

Có hai cách triển khai hypervisor thường được nhắc đến:

| Loại | Cách hoạt động | Trường hợp thường gặp |
|---|---|---|
| Type 1 (bare-metal) | Chạy trực tiếp trên phần cứng hoặc trên một lớp hệ thống tối thiểu được thiết kế cho ảo hóa | Cụm máy chủ trung tâm dữ liệu, nền tảng ảo hóa doanh nghiệp, hạ tầng cloud |
| Type 2 (hosted) | Chạy như một ứng dụng trên hệ điều hành host thông thường | Máy phát triển cá nhân, phòng lab, thử nghiệm hệ điều hành |

Type 1 thường được dùng cho môi trường máy chủ vì có khả năng quản lý tài nguyên và vòng đời VM ở quy mô lớn. Type 2 thuận tiện cho học tập và kiểm thử trên máy cá nhân, nhưng thêm một lớp hệ điều hành host và thường không phải lựa chọn mặc định cho hạ tầng production quy mô lớn.

### Các tài nguyên ảo

- **vCPU:** số CPU logic được VM nhìn thấy. vCPU được lập lịch trên các lõi CPU vật lý; số vCPU cấp cho VM không có nghĩa mỗi vCPU luôn sở hữu riêng một lõi vật lý.
- **RAM:** bộ nhớ được cấp hoặc giới hạn cho VM. Overcommit bộ nhớ có thể tăng mật độ VM nhưng nếu host thiếu RAM, hệ thống có thể phải thu hồi, nén hoặc swap bộ nhớ, làm giảm hiệu năng.
- **Virtual disk:** đĩa ảo được lưu trên thiết bị lưu trữ vật lý hoặc hệ thống lưu trữ dùng chung. Cần quan tâm dung lượng, IOPS, độ trễ, chính sách snapshot và sao lưu.
- **Virtual NIC:** card mạng ảo kết nối VM với virtual switch, VLAN, mạng overlay hoặc mạng vật lý.
- **Thiết bị ảo khác:** bộ điều khiển lưu trữ, console, đồng hồ hệ thống và thiết bị ngoại vi được hypervisor cung cấp hoặc mô phỏng.

Cấu hình tài nguyên nên dựa trên đo đạc và đặc điểm workload. Cấp quá ít có thể gây nghẽn; cấp quá nhiều có thể làm giảm mật độ VM và tạo áp lực lên cụm host. Đặc biệt, cần theo dõi cả tài nguyên ở bên trong guest lẫn tài nguyên vật lý ở host.

## 4. Vòng đời triển khai một máy ảo

VM thường được tạo từ một image hoặc template đã chuẩn bị. Image là bản cài đặt hệ điều hành và cấu hình cơ sở; template là mẫu được quản lý để tạo các VM mới theo một cấu hình chuẩn. Nhóm vận hành có thể duy trì các image đã cập nhật bản vá, agent cần thiết và thiết lập bảo mật cơ bản.

Một luồng triển khai VM điển hình:

~~~mermaid
flowchart TD
    A[Chọn image hoặc template đã duyệt] --> B[Cấp vCPU, RAM, disk và NIC]
    B --> C[Tạo VM trên host hoặc cụm ảo hóa]
    C --> D[Khởi động guest OS]
    D --> E[Thiết lập danh tính, mạng và bản vá]
    E --> F[Cài runtime hoặc agent cần thiết]
    F --> G[Nạp cấu hình và secrets]
    G --> H[Triển khai artifact ứng dụng]
    H --> I[Kiểm tra tiến trình và health]
    I --> J{Đạt điều kiện phục vụ?}
    J -->|Có| K[Đưa VM vào pool nhận lưu lượng]
    J -->|Không| L[Chẩn đoán, sửa lỗi hoặc thay VM]
~~~

Các bước chính cần được kiểm soát:

1. **Chọn image có nguồn gốc rõ ràng:** xác định hệ điều hành, phiên bản, bản vá, kiến trúc và ngày cập nhật. Không nên tạo VM production từ một image không rõ nguồn.
2. **Khai báo cấu hình VM:** chọn vCPU, RAM, dung lượng và loại đĩa, mạng, vùng triển khai, tên máy và metadata phục vụ quản lý.
3. **Cấp phát VM:** hypervisor hoặc nền tảng cloud chọn host phù hợp và tạo các thiết bị ảo.
4. **Khởi tạo hệ điều hành:** thực hiện thiết lập hostname, tài khoản hoặc service identity, SSH hoặc cơ chế quản trị, DNS, route và thời gian.
5. **Gia cố và cập nhật:** cài bản vá được phê duyệt, tắt dịch vụ không cần thiết, áp dụng firewall và cấu hình kiểm toán.
6. **Cài thành phần runtime:** cài runtime và agent vận hành theo cấu hình đã kiểm thử.
7. **Triển khai ứng dụng:** tải artifact đúng phiên bản, cung cấp cấu hình và secret, khởi chạy service.
8. **Kiểm tra và đưa vào phục vụ:** xác minh tiến trình, readiness, kết nối phụ thuộc và luồng nghiệp vụ trước khi thêm VM vào nhóm nhận lưu lượng.

Việc tạo VM mới từ template đã được kiểm soát thường dễ lặp lại hơn việc cấu hình thủ công từng máy. Dù vậy, template cần được cập nhật và kiểm tra định kỳ; một image cũ có thể mang theo lỗ hổng bảo mật, chứng thư hết hạn, tài khoản mặc định hoặc cấu hình không còn phù hợp.

### Khởi tạo tự động bằng cloud-init

Trên nhiều nền tảng Linux, cloud-init có thể thực hiện các bước khởi tạo VM ở lần boot đầu tiên. Ví dụ minh họa dưới đây tạo một user quản trị và cài một gói hệ thống:

~~~yaml
#cloud-config
users:
  - name: deploy
    groups: [sudo]
    shell: /bin/bash
    sudo: ["ALL=(ALL) NOPASSWD:ALL"]
packages:
  - curl
  - jq
package_update: true
~~~

Đây chỉ là ví dụ cấu trúc user-data. Trong production, quyền sudo, phương thức xác thực, nguồn package và chính sách cập nhật cần được giới hạn theo chuẩn bảo mật của tổ chức. Không đưa mật khẩu hoặc private key dùng thật trực tiếp vào user-data có thể bị lưu lại trong metadata hay log.

## 5. Mạng và lưu trữ của máy ảo

Máy ảo sử dụng mạng và lưu trữ do hypervisor hoặc nền tảng cloud cung cấp. Các tài nguyên này là một phần của môi trường triển khai và ảnh hưởng trực tiếp đến khả năng kết nối, độ trễ và độ bền dữ liệu.

### Mạng ảo

Virtual NIC của VM có thể kết nối đến virtual switch, VLAN hoặc mạng ảo do nền tảng quản lý. Từ đó, VM có thể giao tiếp với các VM khác, máy chủ vật lý, load balancer, database hoặc mạng Internet theo chính sách được cấp.

Những điểm cần xác minh khi triển khai:

- IP, subnet, gateway và DNS được cấp đúng.
- Security group, firewall hoặc network policy chỉ mở các luồng cần thiết.
- Route đến database, registry, dịch vụ giám sát và hệ thống quản trị hoạt động.
- Tên máy và bản ghi DNS được quản lý nhất quán khi VM được thay thế.
- Địa chỉ IP, danh tính máy và chứng thư được xử lý đúng khi clone hoặc khôi phục VM.

Không nên giả định hai VM cùng một host luôn có thể giao tiếp với nhau. Chính sách mạng có thể cô lập chúng theo subnet, security group, VLAN hoặc quy tắc firewall. Ngược lại, việc đặt nhiều VM ở cùng mạng phẳng mà không có phân vùng có thể làm tăng phạm vi ảnh hưởng khi một VM bị xâm nhập.

### Lưu trữ ảo

Đĩa ảo có thể là file trên datastore, volume trên hệ thống SAN/NAS hoặc block volume do cloud cung cấp. Các lựa chọn có thể khác nhau về độ trễ, IOPS, khả năng mở rộng và độ bền.

Khi thiết kế lưu trữ, cần phân biệt:

- **Dung lượng:** tổng không gian VM được phép sử dụng.
- **Hiệu năng:** IOPS, throughput và latency của workload.
- **Tính bền vững:** dữ liệu có được nhân bản hoặc bảo vệ khi thiết bị lỗi không.
- **Snapshot:** trạng thái đĩa tại một thời điểm, hữu ích cho một số thao tác khôi phục ngắn hạn.
- **Backup:** bản sao được quản lý theo chính sách lưu giữ và phục hồi, thường cần độc lập với vòng đời VM.

Snapshot không nên được xem là bản sao lưu duy nhất. Snapshot có thể phụ thuộc vào datastore gốc và tăng chi phí hoặc ảnh hưởng hiệu năng nếu giữ quá lâu. Với database hoặc ứng dụng ghi dữ liệu liên tục, cần cơ chế backup nhất quán ở mức ứng dụng hoặc dữ liệu, cùng quy trình kiểm tra khả năng restore.

## 6. Quản lý image, template và cấu hình máy

Chất lượng của image nền ảnh hưởng đến mọi VM được tạo từ nó. Một quy trình quản lý image tốt thường có các bước:

1. Chọn image nguồn chính thức và kiểm tra chữ ký hoặc checksum nếu nền tảng hỗ trợ.
2. Cài bản cập nhật hệ điều hành và các agent được phê duyệt.
3. Áp dụng baseline bảo mật, loại bỏ package và dịch vụ không cần thiết.
4. Không lưu secret, khóa riêng, token hoặc dữ liệu cá nhân vào image dùng chung.
5. Xóa machine identity và dữ liệu định danh riêng trước khi capture template, theo hướng dẫn của hệ điều hành.
6. Kiểm tra khả năng boot, kết nối mạng, cập nhật, giám sát và triển khai artifact.
7. Gắn phiên bản, ngày tạo, nguồn image, người phê duyệt và thời hạn xem xét.
8. Thu hồi hoặc ngừng sử dụng image cũ khi hết hỗ trợ hoặc không còn đạt chuẩn.

Một lỗi thường gặp là clone VM đã cấu hình đầy đủ nhưng không làm mới danh tính máy. Các bản sao có thể dùng trùng machine ID, SSH host key, chứng thư, hostname hoặc agent identity. Điều này gây xung đột trong DNS, quản lý cấu hình, giám sát và kiểm soát truy cập. Image chuẩn cần được tổng quát hóa (generalize) theo đúng cơ chế của hệ điều hành trước khi tạo template.

Cũng cần phân biệt **image hệ điều hành** với **artifact ứng dụng**. Image hệ điều hành/template tạo nền tảng VM; artifact ứng dụng là phiên bản phần mềm được triển khai lên VM. Hai loại này có vòng đời và chủ sở hữu khác nhau. Cập nhật ứng dụng không nhất thiết phải tạo lại template, còn cập nhật bản vá hệ điều hành có thể yêu cầu xây dựng và kiểm thử image nền mới.

## 7. Mở rộng và tính sẵn sàng

Máy vật lý và máy ảo có cách mở rộng khác nhau. Với máy vật lý, mở rộng thường cần thêm máy hoặc nâng cấp phần cứng. Với VM, có thể tăng tài nguyên của VM hiện tại (vertical scaling) hoặc tạo thêm VM để chia tải (horizontal scaling), nếu ứng dụng hỗ trợ.

| Cách mở rộng | Cách thực hiện | Điểm cần cân nhắc |
|---|---|---|
| Vertical scaling | Tăng vCPU, RAM hoặc dung lượng/hiệu năng đĩa của VM | Có giới hạn host, có thể cần reboot và vẫn có điểm lỗi đơn |
| Horizontal scaling | Tạo thêm VM và phân phối yêu cầu qua load balancer | Ứng dụng cần hỗ trợ nhiều bản sao, cấu hình và dữ liệu phải nhất quán |
| Thêm máy vật lý | Bổ sung server và triển khai workload lên máy mới | Thời gian mua sắm, lắp đặt, cấp mạng và bảo trì |

VM có thể hỗ trợ một số cơ chế tăng tính sẵn sàng như restart trên host khác, live migration hoặc phân phối VM qua nhiều host. Các khả năng này phụ thuộc vào nền tảng, cấu hình lưu trữ/mạng và chính sách vận hành; không nên mặc định rằng VM tự động có tính sẵn sàng cao.

Để tránh một host trở thành điểm lỗi chung, các VM quan trọng cần được phân bố qua nhiều host hoặc miền lỗi phù hợp. Nếu tất cả bản sao ứng dụng cùng nằm trên một host, một sự cố phần cứng có thể làm mất toàn bộ bản sao. Tương tự, nhiều VM ở các host khác nhau nhưng cùng phụ thuộc vào một datastore hoặc một switch đơn vẫn có thể chịu chung một sự cố.

Live migration di chuyển một VM đang chạy từ host này sang host khác với thời gian gián đoạn được giảm thiểu. Nó hữu ích cho bảo trì host hoặc cân bằng tải, nhưng không thay thế backup và không bảo vệ khỏi mọi loại lỗi. Việc migration cần tương thích CPU, mạng, lưu trữ và phiên bản hypervisor theo yêu cầu nền tảng.

## 8. Bảo mật và trách nhiệm vận hành

Máy vật lý và VM có ranh giới trách nhiệm khác nhau. Với bare metal do tổ chức tự quản lý, nhóm hạ tầng thường chịu trách nhiệm phần cứng, firmware, hệ điều hành và ứng dụng. Với VM trên nền tảng cloud, nhà cung cấp thường quản lý trung tâm dữ liệu, máy chủ vật lý và một phần lớp ảo hóa; khách hàng vẫn chịu trách nhiệm với guest OS, cấu hình mạng, danh tính, dữ liệu và ứng dụng theo mô hình dịch vụ đã chọn.

Các biện pháp quan trọng gồm:

- **Quản trị truy cập:** dùng tài khoản cá nhân hoặc danh tính dịch vụ, MFA cho truy cập quản trị và quyền tối thiểu.
- **Cập nhật:** vá guest OS, runtime, agent và hypervisor theo trách nhiệm của từng bên.
- **Phân vùng mạng:** giới hạn luồng quản trị, luồng ứng dụng và luồng dữ liệu.
- **Bảo vệ dữ liệu:** mã hóa khi lưu trữ và truyền tải khi phù hợp; quản lý khóa và backup độc lập.
- **Giám sát:** thu thập log hệ điều hành, sự kiện hypervisor, metrics tài nguyên và hoạt động quản trị.
- **Kiểm kê:** theo dõi chủ sở hữu, mục đích, môi trường, phiên bản, vị trí và ngày hết hạn của mỗi máy.
- **Hủy an toàn:** thu hồi quyền, xóa hoặc hủy dữ liệu theo chính sách khi VM hoặc máy vật lý ngừng sử dụng.

Ảo hóa tạo ranh giới cô lập hữu ích giữa các VM, nhưng không loại bỏ mọi rủi ro. Một cấu hình hypervisor sai, tài khoản quản trị bị chiếm quyền hoặc lỗ hổng ở lớp ảo hóa có thể ảnh hưởng nhiều VM trên cùng host. Vì vậy, hypervisor, management plane và hệ thống quản trị cần được bảo vệ như các thành phần hạ tầng trọng yếu.

## 9. So sánh máy vật lý và máy ảo

| Tiêu chí | Máy vật lý | Máy ảo |
|---|---|---|
| Cấp phát tài nguyên | Gắn trực tiếp với phần cứng của máy | Tài nguyên logic được hypervisor phân bổ từ host |
| Cô lập | Phụ thuộc vào hệ điều hành và cấu hình máy | Có ranh giới VM riêng, do hypervisor quản lý |
| Mật độ workload | Thường ít linh hoạt khi chia sẻ máy | Có thể chạy nhiều VM trên một host |
| Mở rộng | Thường cần thêm hoặc nâng cấp phần cứng | Có thể thay đổi cấu hình hoặc tạo VM mới nhanh hơn |
| Hiệu năng | Tránh được một phần overhead ảo hóa | Có overhead và tranh chấp tài nguyên tùy workload/nền tảng |
| Di chuyển workload | Cần quy trình chuyển ứng dụng và dữ liệu | Có thể hỗ trợ migration hoặc tạo lại VM từ template |
| Quản lý vòng đời | Bao gồm phần cứng, firmware và OS | Bao gồm VM, guest OS và lớp ảo hóa theo trách nhiệm |
| Trường hợp phù hợp | I/O hoặc thiết bị đặc thù, workload cần kiểm soát phần cứng | Hạ tầng chia sẻ, môi trường cần cấp phát nhanh và chuẩn hóa |

Không có mô hình nào luôn tốt hơn. Máy vật lý phù hợp khi yêu cầu phần cứng, hiệu năng hoặc chính sách khiến ảo hóa không phù hợp. VM phù hợp khi cần chia sẻ tài nguyên, tạo môi trường nhanh, chuẩn hóa và quản lý workload độc lập. Nhiều tổ chức kết hợp cả hai: VM cho phần lớn dịch vụ thông thường, bare metal cho một số workload đặc thù.

## 10. Ví dụ: triển khai dịch vụ API trên VM

Một nhóm vận hành cần chạy dịch vụ inventory-api trên môi trường production. Họ chọn một image Linux đã được vá và kiểm tra, tạo hai VM trên hai host khác nhau, mỗi VM có 4 vCPU, 8 GB RAM và một volume dữ liệu phù hợp với ứng dụng. Hai VM được gắn vào subnet ứng dụng, chỉ cho phép nhận HTTP từ load balancer và kết nối đến database qua cổng được phê duyệt.

Pipeline triển khai thực hiện các bước:

1. Xác minh image VM và template được duyệt, kiểm tra cấu hình CPU/RAM/disk/network.
2. Tạo VM, gán hostname và danh tính riêng, áp dụng bản vá và baseline bảo mật.
3. Cài runtime, agent log/metrics và cấu hình service manager.
4. Tải cùng artifact inventory-api đã được kiểm thử; xác minh digest.
5. Lấy cấu hình production và secret từ hệ thống quản lý tương ứng.
6. Khởi chạy service trên từng VM, kiểm tra readiness và kết nối database.
7. Chỉ đưa VM đạt kiểm tra vào backend pool của load balancer.
8. Theo dõi tỷ lệ lỗi, độ trễ, CPU, RAM và dung lượng đĩa sau khi chuyển lưu lượng.

Khi cần nâng cấp, nhóm có thể tạo VM mới từ template cập nhật, triển khai phiên bản ứng dụng, kiểm tra rồi lần lượt thay VM cũ khỏi backend pool. Cách làm này giảm phụ thuộc vào việc sửa trực tiếp một máy đang phục vụ và giúp dễ quay lại VM cũ trong thời gian chuyển tiếp. Nếu ứng dụng lưu trạng thái cục bộ trên đĩa VM, nhóm phải xử lý việc đồng bộ hoặc di chuyển dữ liệu trước khi thay máy; thiết kế stateless hoặc lưu trạng thái ở dịch vụ dữ liệu dùng chung thường giúp thay thế VM đơn giản hơn.

## 11. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| VM không khởi động | Image lỗi, cấu hình firmware/boot sai, thiếu tài nguyên host | Kiểm tra console, boot mode, sự kiện hypervisor và trạng thái datastore |
| VM khởi động nhưng không truy cập được mạng | NIC ảo, VLAN, route, IP, DNS hoặc firewall sai | Kiểm tra cấu hình guest, virtual switch, security group và luồng mạng |
| Ứng dụng chậm dù CPU guest thấp | Host tranh chấp CPU, storage latency hoặc giới hạn I/O | Đối chiếu metrics guest với host, datastore và network |
| VM hết dung lượng | Đĩa ảo đầy, log tăng nhanh hoặc filesystem chưa mở rộng | Kiểm tra filesystem, dung lượng volume, log rotation và snapshot |
| Các VM clone có danh tính trùng | Template chưa được generalize hoặc quy trình khởi tạo thiếu bước | Kiểm tra machine ID, hostname, SSH host key, chứng thư và agent identity |
| VM mới chạy nhưng không nhận traffic | Readiness fail, backend pool hoặc health check sai | Kiểm tra health endpoint, cấu hình load balancer và log ứng dụng |
| Khôi phục snapshot gây lỗi dữ liệu | Snapshot không nhất quán hoặc phụ thuộc vào trạng thái hệ thống khác | Xác minh quy trình snapshot, backup ứng dụng và khả năng restore |

Chẩn đoán nên kiểm tra từ dưới lên: trạng thái host và hypervisor, tài nguyên VM, guest OS, mạng và lưu trữ, runtime, cấu hình, tiến trình ứng dụng rồi đến health check và luồng lưu lượng. Cách tiếp cận theo lớp giúp xác định lỗi nằm ở hạ tầng hay ứng dụng.

## 12. Checklist trước khi đưa máy vào phục vụ

- [ ] Máy vật lý hoặc host ảo hóa đáp ứng yêu cầu phần cứng và có giám sát tình trạng.
- [ ] Image/template có nguồn gốc, phiên bản và trạng thái bản vá rõ ràng.
- [ ] vCPU, RAM, disk và NIC được cấp phù hợp với tải dự kiến.
- [ ] Guest OS có hostname, machine identity và tài khoản riêng cho máy.
- [ ] Quyền quản trị, firewall, DNS, route và phân vùng mạng được xác minh.
- [ ] Runtime, agent giám sát và cấu hình dịch vụ được cài theo chuẩn.
- [ ] Artifact ứng dụng đúng phiên bản, có thể truy xuất và kiểm tra tính toàn vẹn.
- [ ] Secret được lấy từ nguồn quản lý phù hợp và không lưu trong image.
- [ ] Backup, snapshot và quy trình restore được phân biệt, kiểm tra theo mục đích.
- [ ] Health check, log, metrics, cảnh báo và quy trình thay thế máy đã sẵn sàng.

Nền tảng thực thi là lớp nối giữa artifact phần mềm và hạ tầng thật. Hiểu rõ máy vật lý, máy ảo, hypervisor, tài nguyên ảo, image và vòng đời VM giúp nhóm triển khai chọn đúng nơi chạy, chuẩn hóa cách cấp phát và chẩn đoán sự cố theo từng lớp. Những nguyên tắc này cũng là nền tảng để tìm hiểu các mô hình thực thi khác như container, nền tảng điều phối và dịch vụ cloud được quản lý.
