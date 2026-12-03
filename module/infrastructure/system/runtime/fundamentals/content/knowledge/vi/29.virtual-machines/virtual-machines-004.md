# Vòng thông dịch và ánh xạ thao tác ảo sang tài nguyên thật

## 1. Vì sao máy ảo cần một lớp ánh xạ?

Một chương trình có thể được thiết kế để tin rằng nó đang sử dụng một CPU, vùng nhớ, ổ đĩa, màn hình hoặc mạng theo một mô hình nhất định. Nhưng khi chạy, các thao tác đó cuối cùng vẫn phải được thực hiện bằng tài nguyên thật: bộ xử lý vật lý, RAM, thiết bị, hệ điều hành và các dịch vụ của máy chủ.

**Máy ảo (virtual machine, VM)** tạo ra một môi trường thực thi được mô tả bằng các tài nguyên và quy tắc ảo. Chương trình hoặc hệ điều hành khách phát sinh thao tác trong môi trường đó. Lớp máy ảo tiếp nhận thao tác, xác định ý nghĩa và quyền thực hiện, sau đó diễn giải, chuyển tiếp hoặc ánh xạ thao tác sang tài nguyên thật.

Ví dụ:

- Một thao tác đọc từ đĩa ảo có thể được chuyển thành lần đọc một tệp ảnh đĩa trên máy chủ.
- Một CPU ảo có thể được lập lịch lên một lõi CPU vật lý trong một khoảng thời gian.
- Một địa chỉ bộ nhớ của môi trường khách có thể được ánh xạ qua nhiều bảng trang tới một trang RAM thật.
- Một thao tác gửi gói mạng có thể được chuyển qua card mạng ảo, bộ chuyển mạch ảo rồi tới thiết bị mạng vật lý.

Quá trình này tạo ra ranh giới giữa **tài nguyên ảo mà chương trình nhìn thấy** và **tài nguyên thật mà hệ thống sử dụng**. Ranh giới đó cho phép nhiều môi trường dùng chung máy vật lý, cung cấp khả năng tương thích, cách ly, quản lý tài nguyên và kiểm soát quyền truy cập.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Vì vậy, máy ảo trong bài này bao gồm môi trường thực thi ứng dụng, bộ giả lập và máy ảo hệ thống; không đồng nhất khái niệm VM với máy ảo của một ngôn ngữ cụ thể.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ranh giới guest/host và vai trò của lớp máy ảo.
2. Mô tả vòng thực thi gồm lấy thao tác, giải mã, dispatch, thực hiện và cập nhật trạng thái ảo.
3. Phân biệt thông dịch phần mềm với việc guest chạy trực tiếp trên CPU có hỗ trợ ảo hóa.
4. Giải thích cách CPU, bộ nhớ, thiết bị và I/O ảo được ánh xạ tới tài nguyên thật.
5. Phân biệt system call, hypercall, trap và VM exit.
6. Nhận diện các mô hình emulation, virtualization, paravirtualization và binary translation.
7. Hiểu cách máy ảo lập lịch, giới hạn tài nguyên, cô lập và xử lý lỗi.

## 2. Máy ảo là một môi trường thực thi được trừu tượng hóa

Máy ảo không nhất thiết là một máy tính vật lý được mô phỏng hoàn toàn. Khái niệm chung là một lớp phần mềm hoặc phần cứng tạo ra một giao diện thực thi ảo để workload sử dụng.

Workload có thể là:

- Một ứng dụng chạy trong môi trường runtime riêng.
- Một hệ điều hành khách chạy trên phần cứng ảo.
- Một chương trình cũ cần môi trường tương thích.
- Một thiết bị hoặc hệ thống được mô phỏng để kiểm thử.
- Một workload chạy trong môi trường cô lập có CPU, bộ nhớ và thiết bị được cấp phát.

### 2.1. Guest và host

- **Guest (khách):** chương trình, hệ điều hành hoặc workload đang sử dụng môi trường ảo.
- **Host (máy chủ):** hệ thống thật cung cấp CPU, RAM, thiết bị và dịch vụ nền.
- **Virtual machine monitor/hypervisor:** lớp quản lý máy ảo hệ thống, điều phối việc sử dụng CPU, bộ nhớ và thiết bị ảo.
- **VM runtime/interpreter:** thành phần thực thi các thao tác của một môi trường ảo cấp ứng dụng, nếu mô hình đó dùng instruction hoặc operation ảo.

Tên gọi và ranh giới triển khai thay đổi theo kiến trúc. Một máy ảo ứng dụng có thể chạy trên hệ điều hành host mà không cần hypervisor. Một máy ảo hệ thống thường có hypervisor hoặc cơ chế ảo hóa tương đương.

### 2.2. Môi trường ảo không tạo thêm phần cứng vật lý

Nếu máy có 8 lõi CPU vật lý và tạo 4 máy ảo, mỗi máy ảo được cấp 4 vCPU, tổng cộng có 16 vCPU được cấu hình. Điều đó không có nghĩa máy chủ có 16 lõi vật lý. Các vCPU là tài nguyên logic được lập lịch lên năng lực CPU thật.

Tương tự, có thể cấu hình mỗi VM có 8 GB RAM ảo trong khi tổng RAM vật lý ít hơn tổng dung lượng cấu hình. Hệ thống có thể dùng overcommit, paging hoặc cơ chế quản lý bộ nhớ khác; điều này tạo ra đánh đổi về hiệu năng và độ tin cậy.

### 2.3. Mục tiêu của lớp ảo hóa

- Cung cấp giao diện ổn định cho workload.
- Chia sẻ tài nguyên vật lý giữa nhiều môi trường.
- Cô lập trạng thái và quyền truy cập.
- Điều khiển giới hạn CPU, bộ nhớ và I/O.
- Hỗ trợ snapshot, khôi phục hoặc di chuyển workload.
- Mô phỏng nền tảng khác để tương thích và kiểm thử.

## 3. Các lớp từ thao tác ảo tới tài nguyên thật

Một đường đi tổng quát có thể được hình dung như sau:

~~~text
Workload / chương trình khách
          |
          v
Giao diện và trạng thái ảo
          |
          v
VM runtime / interpreter / hypervisor
          |
          v
Ánh xạ, kiểm tra quyền và điều phối
          |
          v
Host OS / driver / thiết bị
          |
          v
CPU, RAM, storage, network và phần cứng thật
~~~

Không phải mọi thao tác đều đi qua tất cả các lớp theo một đường giống nhau. Một số thao tác được thực hiện hoàn toàn trong phần mềm VM; một số được chuyển thành system call của host; một số chạy trực tiếp trên CPU nhờ hỗ trợ phần cứng và chỉ quay lại hypervisor khi cần can thiệp.

### 3.1. Virtual interface

Virtual interface là tập thao tác và trạng thái mà guest nhìn thấy. Ví dụ, guest có thể nhìn thấy một ổ đĩa có dung lượng nhất định hoặc một bộ điều khiển mạng ảo.

### 3.2. Mapping layer

Mapping layer xác định thao tác ảo tương ứng với tài nguyên hoặc hành động nào ở host. Nó có thể dịch địa chỉ, chuyển đổi định dạng, kiểm tra quyền, giới hạn kích thước hoặc ánh xạ một thao tác sang API hệ điều hành.

### 3.3. Host resource

Tài nguyên thật được quản lý bởi hệ điều hành host, hypervisor, driver hoặc phần cứng. VM cần tuân thủ hợp đồng của các lớp đó và không được giả định thao tác ảo luôn thành công.

## 4. Trạng thái ảo và ngữ cảnh thực thi

Để thực hiện một thao tác, máy ảo cần lưu trạng thái mà guest đang quan sát. Với một VM có mô hình CPU, trạng thái khái niệm có thể gồm:

- Bộ đếm lệnh hoặc vị trí thực thi ảo.
- Thanh ghi và cờ trạng thái.
- Chế độ thực thi hoặc mức đặc quyền ảo.
- Bản đồ bộ nhớ và quyền truy cập.
- Trạng thái thiết bị ảo.
- Trạng thái ngắt, timer và sự kiện đang chờ.
- Thông tin request hoặc operation đang thực hiện.

Với một VM cấp ứng dụng, trạng thái có thể là instruction pointer, stack ảo, vùng dữ liệu, đối tượng runtime và trạng thái của các tài nguyên do VM quản lý.

### 4.1. Virtual state và host state

Virtual state là trạng thái mà guest nhìn thấy. Host state là trạng thái thực tế của tài nguyên và thành phần quản lý trên máy chủ.

Hai trạng thái có liên quan nhưng không giống nhau. Ví dụ, một vCPU có thể được guest xem là đang chạy, nhưng host scheduler đang tạm dừng vCPU đó để chạy một VM khác.

### 4.2. Context switch

Khi chuyển từ VM A sang VM B, hệ thống cần lưu trạng thái thực thi của A và khôi phục trạng thái của B theo cơ chế tương ứng. Trạng thái có thể được lưu bằng cấu trúc dữ liệu phần mềm, vùng trạng thái do CPU hỗ trợ hoặc kết hợp cả hai.

### 4.3. Không phải mọi trạng thái đều được lưu cùng một nơi

Thanh ghi guest, bảng ánh xạ bộ nhớ, trạng thái thiết bị và queue I/O có thể được quản lý bởi những thành phần khác nhau. Khi snapshot hoặc chuyển VM, hệ thống phải phối hợp các trạng thái đó để tạo một ảnh nhất quán.

## 5. Vòng thông dịch: lấy, giải mã và thực hiện thao tác ảo

Trong một VM được thực thi bằng thông dịch phần mềm, chương trình thường được biểu diễn thành các instruction hoặc operation ảo. Interpreter đọc từng thao tác, xác định loại thao tác rồi gọi phần xử lý tương ứng.

Vòng thực thi khái niệm:

~~~text
while VM is running:
    operation = fetch(virtualProgramCounter)
    decoded = decode(operation)
    validate(decoded, virtualState)
    result = dispatch(decoded)
    updateVirtualState(result)
    advanceVirtualProgramCounter()
~~~

### 5.1. Fetch

Fetch lấy instruction hoặc operation tiếp theo từ vùng chương trình ảo theo vị trí thực thi hiện tại. Vị trí này có thể là program counter, instruction pointer hoặc một cursor trong luồng lệnh.

### 5.2. Decode

Decode xác định loại thao tác, toán hạng, chế độ và các tham số cần thiết. Ví dụ, một instruction có thể biểu diễn phép cộng, truy cập bộ nhớ, nhảy có điều kiện hoặc yêu cầu I/O.

### 5.3. Validate

Trước khi thực hiện, VM có thể kiểm tra instruction hợp lệ, quyền truy cập, phạm vi địa chỉ và trạng thái hiện tại. Kiểm tra này giúp phát hiện thao tác sai hoặc ngăn guest vượt khỏi ranh giới được cấp.

### 5.4. Dispatch

Dispatch chọn routine xử lý tương ứng với loại operation. Một interpreter có thể dùng bảng tra cứu, nhánh điều kiện, function pointer hoặc cơ chế dispatch khác.

### 5.5. Execute và update

Routine thực hiện thao tác trên trạng thái ảo hoặc yêu cầu một dịch vụ host. Sau đó VM cập nhật thanh ghi, cờ, vùng nhớ, program counter hoặc trạng thái lỗi theo ngữ nghĩa của operation.

### 5.6. Branch và exception

Không phải mọi operation đều làm program counter tăng tuần tự. Lệnh nhảy có thể đổi vị trí tiếp theo; thao tác lỗi có thể tạo exception ảo; thao tác I/O có thể chuyển VM sang trạng thái chờ cho tới khi có kết quả.

## 6. Dispatch không đồng nghĩa với ánh xạ một-một

Một thao tác ảo không nhất thiết tương ứng với đúng một lệnh CPU thật hoặc một system call.

Ví dụ:

- Một operation ảo có thể được thực hiện bằng nhiều phép toán CPU.
- Một lệnh guest có thể được kiểm tra rồi thực hiện trực tiếp trên CPU vật lý.
- Một thao tác I/O ảo có thể cần nhiều lần đọc/ghi host, cập nhật metadata và phát completion.
- Một thao tác quản lý bộ nhớ có thể chỉ cập nhật bảng ánh xạ mà chưa truy cập RAM ngay.

### 6.1. Ánh xạ theo ngữ nghĩa

Lớp VM cần giữ ngữ nghĩa mà guest mong đợi, chứ không nhất thiết giữ cùng cách triển khai. Ví dụ, guest yêu cầu ghi một block vào đĩa ảo; host có thể lưu block đó trong một vùng của file ảnh đĩa, cache hoặc backend storage.

### 6.2. Một thao tác có thể bị từ chối

Nếu guest truy cập địa chỉ ngoài vùng được cấp, yêu cầu thiết bị không được cấu hình hoặc vượt quota, VM có thể phát exception ảo, trả lỗi I/O hoặc dừng thao tác theo hợp đồng.

### 6.3. Ánh xạ có thể phụ thuộc trạng thái

Cùng một opcode hoặc thao tác ảo có thể được xử lý khác nhau tùy chế độ, quyền, mapping hiện tại, trạng thái thiết bị hoặc cấu hình VM.

## 7. Vòng thực thi phần mềm và VM hệ thống có phần khác nhau

Khái niệm vòng thông dịch hữu ích để hiểu cách VM nhận và xử lý thao tác. Tuy nhiên, VM hệ thống hiện đại không nhất thiết diễn giải từng instruction của guest bằng một vòng lặp phần mềm.

### 7.1. VM thông dịch

Interpreter đọc instruction ảo rồi thực hiện routine tương ứng. Cách này linh hoạt và dễ kiểm soát trạng thái, nhưng có thể tốn chi phí fetch/decode/dispatch cho từng thao tác.

### 7.2. VM dùng binary translation hoặc JIT

Một khối instruction có thể được dịch thành mã máy host rồi thực thi. Runtime giữ metadata để ánh xạ địa chỉ và xử lý các tình huống cần quay lại VM. Cách này giảm chi phí thông dịch lặp lại nhưng tăng độ phức tạp quản lý mã dịch và tính nhất quán.

### 7.3. VM hệ thống có hỗ trợ phần cứng

Guest có thể chạy trực tiếp nhiều instruction trên CPU vật lý trong một chế độ ảo hóa. Khi guest thực hiện thao tác cần hypervisor can thiệp hoặc gặp điều kiện trap, CPU tạo VM exit để chuyển quyền điều khiển về lớp quản lý.

### 7.4. Vòng thông dịch là mô hình khái niệm

Trong bài này, vòng thông dịch mô tả chu trình tiếp nhận, hiểu và điều phối thao tác ảo. Nó không khẳng định mọi máy ảo đều diễn giải mọi instruction bằng phần mềm.

## 8. CPU ảo được ánh xạ lên CPU thật

Một VM hệ thống thường được cấp một hoặc nhiều **vCPU**. Guest nhìn thấy vCPU như bộ xử lý có thể thực thi instruction. Host hoặc hypervisor lập lịch vCPU lên các CPU logic/physical có thật.

~~~text
Guest VM A: vCPU 0 ----\
Guest VM A: vCPU 1 -----+----> Host scheduler ----> CPU cores
Guest VM B: vCPU 0 -----+
Guest VM C: vCPU 0 ----/
~~~

### 8.1. vCPU là ngữ cảnh thực thi được lập lịch

vCPU không nhất thiết gắn cố định với một lõi vật lý. Nó có thể được chạy trên các lõi khác nhau theo lịch của host, tùy cấu hình và chính sách affinity.

### 8.2. Time slicing

Host scheduler có thể cấp CPU cho một vCPU trong một khoảng thời gian rồi chuyển sang workload khác. Khi vCPU không được chạy, thời gian wall-clock của guest vẫn trôi qua trong khi instruction của guest không tiến triển.

### 8.3. Overcommit CPU

Tổng số vCPU được cấu hình có thể lớn hơn số CPU vật lý. Điều này tăng tính linh hoạt và mức sử dụng tài nguyên, nhưng nếu nhiều vCPU cùng cần CPU, thời gian chờ lập lịch có thể tăng.

### 8.4. CPU quota và giới hạn

Host có thể giới hạn thời gian CPU hoặc tỷ lệ CPU mà một VM được sử dụng. Khi đạt quota, vCPU có thể bị throttling dù guest vẫn có công việc runnable.

### 8.5. CPU accounting

Hệ thống có thể đo thời gian CPU được cấp, thời gian vCPU chờ chạy, số lần context switch và thời gian VM exit. Các chỉ số này giúp phân biệt guest chạy chậm vì thiếu CPU với việc workload bên trong guest thực sự tốn nhiều CPU.

## 9. Trap, VM exit và quyền thực thi

Guest không được phép tự do thực hiện mọi thao tác đặc quyền trên phần cứng thật. Một số instruction hoặc sự kiện cần được kiểm soát sẽ tạo trap hoặc VM exit để hypervisor xử lý.

### 9.1. Trap

Trap là chuyển điều khiển tới một cơ chế xử lý đặc biệt do instruction hoặc điều kiện thực thi gây ra. Tùy kiến trúc, trap có thể dùng cho exception, system call hoặc thao tác đặc quyền.

### 9.2. VM exit

Trong ảo hóa phần cứng, VM exit là chuyển từ chế độ guest sang hypervisor do một điều kiện được cấu hình để intercept. Hypervisor đọc thông tin exit, xác định nguyên nhân, xử lý hoặc mô phỏng kết quả rồi quyết định cho guest chạy tiếp.

### 9.3. VM entry

Sau khi chuẩn bị trạng thái guest, hypervisor có thể thực hiện VM entry để tiếp tục chạy guest. Entry/exit là một phần của cơ chế chuyển quyền điều khiển giữa guest và hypervisor.

### 9.4. Không phải mọi instruction đều gây VM exit

CPU được thiết kế để guest chạy trực tiếp nhiều instruction an toàn. Nếu mọi instruction đều phải quay về hypervisor, chi phí chuyển đổi sẽ rất lớn. Cơ chế ảo hóa phần cứng nhằm cho phép phần lớn công việc chạy trực tiếp và chỉ can thiệp ở những điểm cần thiết.

## 10. System call, hypercall và thao tác đặc quyền

Ba khái niệm này cần được phân biệt:

- **System call:** yêu cầu dịch vụ từ hệ điều hành mà tiến trình đang chạy sử dụng, ví dụ mở tệp hoặc tạo socket.
- **Hypercall:** yêu cầu rõ ràng từ guest tới hypervisor để thực hiện một dịch vụ quản lý hoặc thao tác ảo hóa.
- **Privileged instruction:** instruction chỉ được thực hiện ở mức đặc quyền phù hợp; nếu guest không có quyền thật, thao tác có thể bị trap/intercept hoặc mô phỏng.

### 10.1. Guest system call

Một tiến trình bên trong guest gọi system call tới kernel guest. Kernel guest có thể xử lý yêu cầu hoàn toàn trong guest hoặc cần thao tác thiết bị ảo mà cuối cùng hypervisor/host phải phục vụ.

### 10.2. Hypercall

Hypercall là giao diện guest dùng để yêu cầu hypervisor thực hiện dịch vụ cụ thể, thường gặp trong mô hình paravirtualization hoặc các giao diện tối ưu hóa.

### 10.3. Host system call

Hypervisor hoặc VM process có thể gọi system call của host để mở file ảnh đĩa, cấp phát bộ nhớ, tạo thread hoặc gửi dữ liệu qua thiết bị mạng. Host system call này không phải guest system call, dù cả hai có thể nằm trên cùng một đường xử lý I/O.

### 10.4. Đường đi ví dụ

~~~text
Guest application
       |
       v
Guest system call: write()
       |
       v
Guest kernel
       |
       v
Virtual disk driver
       |
       v
Hypervisor / VM I/O backend
       |
       v
Host file or storage API
       |
       v
Physical storage
~~~

Đây là một đường đi khái niệm; thiết bị passthrough hoặc backend khác có thể dùng đường đi khác.

## 11. Ánh xạ bộ nhớ ảo

Bộ nhớ trong VM có thể có nhiều lớp địa chỉ:

- **Guest virtual address:** địa chỉ mà tiến trình bên trong guest sử dụng.
- **Guest physical address:** địa chỉ vật lý mà hệ điều hành guest nhìn thấy.
- **Host physical address:** địa chỉ RAM vật lý thật do host quản lý.

Một truy cập bộ nhớ có thể cần dịch từ guest virtual sang guest physical, rồi từ guest physical sang host physical.

~~~text
Guest virtual address
          |
          v
Guest page tables
          |
          v
Guest physical address
          |
          v
Second-level translation
          |
          v
Host physical address
          |
          v
Physical RAM
~~~

### 11.1. Guest page table

Hệ điều hành guest quản lý bảng trang của chính nó và ánh xạ địa chỉ ảo của process sang guest physical memory. Guest tin rằng nó quản lý RAM được cấp cho máy ảo.

### 11.2. Second-level address translation

Hypervisor hoặc CPU hỗ trợ ánh xạ guest physical address sang host physical address. Trên một số kiến trúc, phần cứng hỗ trợ bảng dịch tầng hai để giảm công việc phần mềm.

### 11.3. Page fault

Nếu địa chỉ không có mapping hợp lệ hoặc quyền truy cập không phù hợp, CPU có thể phát page fault. Guest có thể xử lý nếu đó là lỗi trang trong không gian của nó; nếu vấn đề nằm ở mapping tầng hai, hypervisor có thể cần can thiệp.

### 11.4. Memory overcommit

Host có thể cấu hình tổng bộ nhớ ảo cấp cho VM vượt RAM vật lý. Hệ thống cần cơ chế reclaim, paging, ballooning hoặc chính sách khác. Khi áp lực bộ nhớ cao, guest có thể thấy độ trễ lớn hoặc allocation failure.

### 11.5. Copy-on-write và chia sẻ trang

Một số hệ thống có thể chia sẻ trang giống nhau hoặc dùng copy-on-write để giảm sử dụng RAM. Khi một bên ghi vào trang dùng chung, hệ thống tạo bản riêng theo quy tắc để giữ cách ly.

## 12. Ánh xạ I/O và thiết bị ảo

Guest thường nhìn thấy thiết bị có giao diện xác định, chẳng hạn bộ điều khiển đĩa, card mạng, console hoặc thiết bị ngoại vi. Khi guest gửi yêu cầu I/O, lớp VM phải đưa yêu cầu tới backend thực.

### 12.1. Thiết bị giả lập (emulated device)

Hypervisor hoặc VM process mô phỏng hành vi của một thiết bị. Guest dùng driver tương ứng với thiết bị ảo; backend chuyển thao tác tới file, socket hoặc thiết bị thật.

Ưu điểm là tương thích với hệ điều hành guest đã có driver. Nhược điểm là mô phỏng có thể tốn CPU và có thêm chi phí chuyển đổi.

### 12.2. Thiết bị paravirtualized

Paravirtualized device cung cấp giao diện được thiết kế cho môi trường ảo hóa, giúp guest driver giao tiếp hiệu quả hơn với hypervisor/backend. Guest cần driver hỗ trợ giao diện đó.

### 12.3. Device passthrough

Passthrough cho phép VM sử dụng trực tiếp một thiết bị vật lý hoặc một chức năng thiết bị được gán riêng. Cách này có thể giảm chi phí mô phỏng nhưng làm phức tạp việc chia sẻ, migration, reset và cô lập thiết bị.

### 12.4. IOMMU và DMA

Thiết bị có thể dùng DMA để truy cập bộ nhớ mà không cần CPU sao chép từng byte. IOMMU giúp giới hạn và ánh xạ vùng nhớ mà thiết bị được phép truy cập. Trong môi trường ảo hóa, cấu hình IOMMU và quyền DMA là một phần quan trọng của cách ly.

### 12.5. I/O completion

Một thao tác I/O ảo có thể được xếp vào queue, xử lý bởi backend rồi trả completion cho guest. Guest cần kiểm tra trạng thái và byte count; thao tác không nhất thiết hoàn tất toàn bộ hoặc thành công.

## 13. Ánh xạ thao tác ảo sang host operation

Một mapping layer có thể thực hiện các bước:

1. Nhận operation từ guest.
2. Xác định thiết bị hoặc tài nguyên ảo liên quan.
3. Kiểm tra trạng thái, quyền và giới hạn.
4. Dịch địa chỉ, offset, kích thước hoặc định dạng.
5. Chọn backend tương ứng.
6. Thực hiện đồng bộ hoặc submit I/O bất đồng bộ.
7. Chuyển kết quả host thành trạng thái mà guest hiểu.
8. Cập nhật trạng thái ảo và phát notification/completion.

### 13.1. Ví dụ: ghi block vào đĩa ảo

Giả sử guest yêu cầu ghi block số 12:

~~~text
Guest write request:
    virtualDisk = disk0
    block = 12
    length = 4096
          |
          v
Validate virtual disk and guest permissions
          |
          v
Map block 12 to backend offset
          |
          v
Check quota and backend state
          |
          v
Write to image file or storage backend
          |
          v
Translate result to guest completion
~~~

Block 12 trong đĩa ảo không nhất thiết là block 12 của thiết bị vật lý. Nó có thể là offset trong file ảnh đĩa, một extent trong storage pool hoặc một block được ánh xạ qua nhiều lớp.

### 13.2. Ví dụ: gửi packet qua card mạng ảo

Guest driver đặt packet vào queue gửi. Backend có thể:

- Kiểm tra kích thước và trạng thái queue.
- Gắn metadata cần thiết.
- Chuyển packet tới virtual switch.
- Áp dụng routing, filtering hoặc NAT.
- Gửi qua card mạng vật lý.
- Trả trạng thái gửi hoặc lỗi cho guest.

### 13.3. Một thao tác ảo có thể bị chia nhỏ hoặc gộp

Backend có thể chia một yêu cầu lớn thành nhiều I/O nhỏ, hoặc gộp nhiều yêu cầu nhỏ để tăng hiệu quả. Guest chỉ nên dựa vào hợp đồng thiết bị ảo, không dựa vào giả định về số lần truy cập thiết bị vật lý.

## 14. Emulation, virtualization và paravirtualization

Các thuật ngữ này mô tả cách thực hiện môi trường ảo khác nhau:

| Mô hình | Cách hoạt động | Đặc điểm |
| --- | --- | --- |
| **Emulation** | Phần mềm mô phỏng hành vi hoặc kiến trúc của hệ thống khác | Có thể chạy workload cho kiến trúc khác; thường tốn chi phí dịch instruction/thiết bị |
| **Hardware-assisted virtualization** | Guest chạy trên CPU thật trong chế độ ảo hóa; hypervisor kiểm soát điểm cần can thiệp | Hiệu năng tốt khi guest và host có kiến trúc tương thích, cần hỗ trợ phần cứng |
| **Paravirtualization** | Guest biết mình đang chạy trong môi trường ảo và dùng giao diện/hypercall chuyên dụng | Có thể giảm chi phí một số thao tác; cần driver hoặc guest hỗ trợ |
| **Binary translation** | Dịch khối mã guest sang mã máy host hoặc dạng trung gian | Có thể hỗ trợ khác biệt instruction set; cần cache và quản lý mã dịch |

### 14.1. Emulation

Emulator mô phỏng một kiến trúc hoặc thiết bị bằng phần mềm. Nó có thể chạy trên host có kiến trúc khác guest. Ví dụ, emulator có thể mô phỏng CPU, bộ nhớ và thiết bị của một máy cũ để chạy phần mềm được viết cho nền tảng đó.

### 14.2. Hardware-assisted virtualization

CPU cung cấp chế độ thực thi hỗ trợ guest và hypervisor. Guest có thể chạy nhiều instruction trực tiếp; các sự kiện cần kiểm soát được chuyển về hypervisor. Cách này thường hiệu quả hơn diễn giải mọi instruction bằng phần mềm.

### 14.3. Paravirtualization

Guest được thiết kế hoặc cấu hình để nhận biết môi trường ảo. Thay vì giả vờ mọi thao tác giống phần cứng thật, guest có thể gọi hypercall hoặc dùng driver ảo chuyên dụng.

### 14.4. Binary translation

Một khối instruction được dịch sang dạng có thể thực thi trên host. Hệ thống có thể cache kết quả dịch và tái sử dụng. Khi trạng thái mapping hoặc mã nguồn thay đổi, cache cần được vô hiệu hóa hoặc đồng bộ theo quy tắc.

### 14.5. Các mô hình có thể kết hợp

Một VM có thể dùng hardware-assisted CPU virtualization, second-level memory translation và paravirtualized I/O cùng lúc. Vì vậy, không nên xem bốn mô hình là những lựa chọn luôn loại trừ nhau.

## 15. System VM và process/application VM

Hai phạm vi VM thường gặp:

- **System VM:** cung cấp một máy tính ảo với CPU, RAM, firmware và thiết bị để chạy một hệ điều hành khách.
- **Process/application VM:** cung cấp môi trường thực thi cho một tiến trình hoặc workload, thường có instruction set, object model hoặc API riêng.

### 15.1. System VM

System VM mô phỏng hoặc ảo hóa một hệ thống máy tính. Guest OS quản lý process, file system và driver bên trong môi trường khách; hypervisor quản lý việc sử dụng tài nguyên vật lý của host.

### 15.2. Process/application VM

Application VM tạo một môi trường cho chương trình chạy mà không cần cung cấp toàn bộ máy tính ảo. Nó có thể có stack, heap, instruction pointer, module loader và các dịch vụ runtime riêng.

### 15.3. Không gắn application VM với một ngôn ngữ cụ thể

Một application VM có thể thực thi bytecode, instruction trung gian, graph thao tác hoặc một định dạng chương trình riêng. Bản chất chung là VM quản lý trạng thái thực thi và ánh xạ thao tác sang dịch vụ của host; không phải mọi VM đều là runtime của một ngôn ngữ lập trình.

## 16. Scheduling và chia sẻ tài nguyên

VM cần chia sẻ CPU, bộ nhớ và I/O với các workload khác. Host scheduler hoặc hypervisor điều phối các tài nguyên đó.

### 16.1. vCPU scheduling

Mỗi vCPU có thể ở trạng thái runnable, running hoặc waiting. Scheduler chọn vCPU được chạy dựa trên priority, quota, affinity, fairness và chính sách hệ thống.

### 16.2. CPU overcommit

Overcommit cho phép cấu hình nhiều vCPU hơn số CPU vật lý. Nó hữu ích khi workload không đồng thời dùng hết CPU, nhưng nếu nhiều VM cùng tải cao thì thời gian chờ tăng và hiệu năng khó dự đoán.

### 16.3. Memory limit và ballooning

Hypervisor có thể cấp giới hạn bộ nhớ hoặc dùng balloon driver để yêu cầu guest trả lại một phần RAM cho host. Nếu host thiếu bộ nhớ, paging hoặc reclaim có thể làm tăng latency đáng kể.

### 16.4. I/O scheduling

Backend có thể giới hạn băng thông, IOPS, queue depth hoặc mức ưu tiên của từng VM. Điều này giúp một VM không chiếm toàn bộ storage hoặc network.

### 16.5. Fairness và noisy neighbor

Một VM tải nặng có thể làm VM khác chậm nếu tài nguyên dùng chung không được giới hạn phù hợp. Quota, weight, reservation và isolation policy giúp cân bằng hiệu năng.

## 17. Interrupt, timer và thời gian ảo

Guest cần cảm nhận interrupt, timer và sự kiện thiết bị như thể chúng thuộc môi trường của nó. Hypervisor hoặc VM runtime phải chuyển những sự kiện này theo ngữ nghĩa ảo.

### 17.1. Virtual interrupt

Thiết bị ảo có thể phát interrupt tới guest khi có dữ liệu hoặc completion. Hệ thống cần chuyển sự kiện tới vCPU phù hợp và tôn trọng trạng thái mask/priority của guest.

### 17.2. Virtual timer

Guest có thể đặt timer dựa trên clock ảo. Hypervisor phải duy trì quan hệ giữa thời gian guest nhìn thấy và thời gian host, đồng thời xử lý khi vCPU bị deschedule.

### 17.3. Clock virtualization

Nếu guest bị tạm dừng hoặc di chuyển, clock ảo cần có chính sách để tránh nhảy lùi ngoài hợp đồng hoặc làm sai deadline. Một số hệ thống điều chỉnh offset hoặc cung cấp clock paravirtualized.

### 17.4. Timer đến hạn khi VM không chạy

Timer có thể đến hạn trong lúc vCPU không được cấp CPU. Khi VM chạy lại, guest có thể nhận interrupt trễ hoặc thấy thời gian đã trôi qua. Ứng dụng trong guest cần xử lý lateness như với scheduler thông thường.

## 18. Isolation và ranh giới bảo vệ

Một mục tiêu quan trọng của VM là ngăn guest truy cập trực tiếp tài nguyên không được cấp.

### 18.1. CPU privilege

Guest chạy trong chế độ được kiểm soát. Các thao tác đặc quyền hoặc truy cập cấu hình CPU nhạy cảm có thể bị intercept và xử lý bởi hypervisor.

### 18.2. Memory isolation

Mapping tầng hai và quyền trang giúp giới hạn vùng RAM mà guest có thể truy cập. Guest không được tự ánh xạ tùy ý sang RAM của VM khác hoặc vùng nhớ hypervisor.

### 18.3. Device isolation

Thiết bị ảo và IOMMU giúp giới hạn thao tác I/O và DMA. Passthrough cần cấu hình đúng để thiết bị không truy cập vùng nhớ ngoài phạm vi.

### 18.4. Control plane và data plane

Control plane quản lý cấu hình, tạo/hủy VM, quota và quyền. Data plane xử lý instruction, memory access và I/O trong lúc VM chạy. Tách hai mặt phẳng giúp thu hẹp quyền của thành phần xử lý dữ liệu và giảm rủi ro quản trị.

### 18.5. Isolation không tự động tuyệt đối

VM vẫn dùng chung CPU, RAM, cache, thiết bị và hypervisor. Lỗi hypervisor, side channel, cấu hình passthrough sai hoặc chia sẻ tài nguyên không an toàn có thể ảnh hưởng ranh giới. Cần cập nhật, giới hạn quyền và theo dõi bề mặt tấn công.

## 19. Vòng đời của một VM

Một VM hệ thống thường có vòng đời khái niệm:

~~~text
DEFINED
   |
   v
CONFIGURED
   |
   v
STARTING
   |
   v
RUNNING
   |
   +----> PAUSED / SUSPENDED
   |              |
   |              v
   +---------- RESUMING
   |
   v
STOPPING
   |
   v
STOPPED
   |
   v
RELEASED
~~~

### 19.1. Create và configure

VM được tạo với cấu hình CPU, RAM, firmware, thiết bị, disk image, network và chính sách bảo mật. Cấu hình không hợp lệ có thể làm VM không khởi động được.

### 19.2. Start

Hypervisor chuẩn bị vùng nhớ, vCPU, thiết bị ảo và trạng thái khởi động rồi chuyển điều khiển cho guest.

### 19.3. Pause và suspend

Pause có thể dừng vCPU trong khi vẫn giữ trạng thái RAM và thiết bị. Suspend có thể lưu trạng thái ra storage rồi giải phóng một phần tài nguyên runtime. Ngữ nghĩa cụ thể tùy nền tảng.

### 19.4. Stop và release

Stop kết thúc guest hoặc VM. Release giải phóng các tài nguyên mà VM đang giữ như RAM, vCPU context, thiết bị ảo và backend handle. Cần xử lý disk flush và I/O đang chờ theo chính sách.

## 20. Snapshot, restore và live migration

VM có thể lưu trạng thái để khôi phục hoặc di chuyển.

### 20.1. Snapshot

Snapshot ghi lại trạng thái VM tại một mốc, có thể gồm RAM, CPU state, thiết bị và metadata disk. Snapshot chỉ nhất quán khi các thành phần liên quan được phối hợp đúng.

### 20.2. Restore

Restore tạo lại VM từ snapshot. Cần kiểm tra phiên bản hypervisor, thiết bị ảo, cấu hình và backend tương thích. Không phải snapshot nào cũng có thể phục hồi trên mọi host.

### 20.3. Live migration

Live migration chuyển VM đang chạy từ host này sang host khác với thời gian gián đoạn được giới hạn. Hệ thống có thể sao chép RAM trong khi guest tiếp tục chạy, theo dõi các trang bị sửa rồi đồng bộ phần còn lại trước khi chuyển vCPU.

### 20.4. Tài nguyên bên ngoài VM

Một VM có thể phụ thuộc vào storage, network hoặc thiết bị passthrough không thể di chuyển tự do. Migration cần bảo đảm backend tương thích hoặc chuyển các tài nguyên đó theo cơ chế riêng.

## 21. Nested virtualization

Nested virtualization là chạy một hypervisor bên trong một VM, để guest cấp một tiếp tục tạo VM con.

~~~text
Physical hardware
       |
       v
L0 hypervisor
       |
       v
L1 virtual machine
       |
       v
L1 hypervisor
       |
       v
L2 virtual machine
~~~

### 21.1. Vì sao cần nested VM?

- Kiểm thử hypervisor hoặc hệ điều hành.
- Phát triển nền tảng ảo hóa.
- Chạy môi trường lab cô lập.
- Mô phỏng hạ tầng nhiều tầng.

### 21.2. Chi phí và giới hạn

Nested virtualization làm phức tạp CPU virtualization, memory translation, interrupt và I/O. Hiệu năng có thể giảm và không phải mọi tính năng phần cứng đều được chuyển tiếp đầy đủ qua các tầng.

## 22. Lỗi và phục hồi trong quá trình ánh xạ

Ánh xạ thao tác ảo sang tài nguyên thật có thể thất bại ở nhiều lớp:

| Lớp | Ví dụ lỗi | Phản ứng có thể phù hợp |
| --- | --- | --- |
| Guest operation | Opcode hoặc request không hợp lệ | Exception hoặc lỗi ảo |
| Virtual mapping | Địa chỉ không có mapping hoặc vượt quyền | Fault, từ chối truy cập |
| VM resource | vCPU, RAM hoặc queue không đủ | Throttle, allocation failure hoặc từ chối |
| Host resource | Host hết bộ nhớ hoặc descriptor | Báo lỗi backend, giảm tải hoặc dừng thao tác |
| Device backend | Storage/network lỗi | Completion error, retry có giới hạn nếu an toàn |
| Hypervisor | Lỗi nội bộ hoặc trạng thái không nhất quán | Cô lập VM, ghi chẩn đoán, phục hồi hoặc dừng |

### 22.1. Không biến mọi lỗi host thành lỗi guest giống nhau

Guest cần nhận lỗi theo ngữ nghĩa thiết bị hoặc giao diện ảo. Ví dụ, backend storage hết dung lượng có thể được chuyển thành lỗi ghi đĩa phù hợp; nhưng thông tin vận hành chi tiết vẫn cần được lưu ở host để điều tra.

### 22.2. Partial I/O

Một thao tác I/O ảo có thể hoàn tất một phần. Backend và guest driver cần theo dõi byte count, offset và trạng thái để không bỏ dữ liệu hoặc ghi trùng.

### 22.3. Host mất tài nguyên

Nếu host bị áp lực CPU hoặc bộ nhớ, VM có thể chạy chậm hoặc bị dừng theo chính sách. Hypervisor cần tránh để một VM lỗi làm hỏng trạng thái của VM khác.

### 22.4. Crash của guest và crash của host

Guest crash thường chỉ ảnh hưởng VM đó nếu isolation hoạt động đúng. Host hoặc hypervisor crash có phạm vi rộng hơn vì nhiều VM phụ thuộc cùng lớp quản lý.

## 23. Hiệu năng và chi phí ánh xạ

Ảo hóa tạo ra chi phí bổ sung ở một số đường thực thi:

- Fetch/decode/dispatch trong interpreter.
- Chuyển ngữ cảnh giữa guest và hypervisor.
- VM exit/entry.
- Dịch địa chỉ bộ nhớ nhiều tầng.
- Mô phỏng thiết bị và chuyển đổi buffer.
- Queueing và scheduling giữa vCPU với CPU thật.
- I/O qua nhiều lớp backend.

### 23.1. Chi phí không đồng đều

Một phép toán số học có thể chạy gần trực tiếp trên CPU, trong khi một thao tác thiết bị cần nhiều bước chuyển qua hypervisor. Vì vậy, không thể mô tả mọi VM là chậm hơn cùng một tỷ lệ.

### 23.2. Giảm VM exits

Hardware-assisted virtualization, paravirtualized driver, batching và shared-memory queue có thể giảm số lần chuyển điều khiển. Tuy nhiên, tối ưu cần giữ đúng semantics, isolation và fairness.

### 23.3. Batching

Gộp nhiều thao tác nhỏ thành một batch có thể giảm chi phí dispatch và context switch. Đổi lại, batch lớn có thể tăng latency của thao tác đầu và làm giảm fairness cho VM khác.

### 23.4. Cache và locality

CPU cache, TLB, memory locality và cache của backend ảnh hưởng hiệu năng. Chuyển vCPU giữa các lõi hoặc di chuyển VM có thể làm mất một phần locality và tăng chi phí khởi động lại cache.

## 24. Quan sát và chẩn đoán VM

Để xác định workload chậm do guest, host hay lớp mapping, cần đo cả hai phía.

| Chỉ số | Ý nghĩa |
| --- | --- |
| **vCPU utilization** | vCPU có đang bận thực thi guest không? |
| **CPU ready/wait time** | vCPU chờ host scheduler bao lâu? |
| **CPU steal/throttling** | Guest mất bao nhiêu thời gian do host cấp CPU hoặc quota? |
| **VM exits** | Bao nhiêu lần guest chuyển điều khiển về hypervisor? |
| **Memory pressure** | Host/guest có thiếu RAM hoặc reclaim không? |
| **Page fault rate** | Có nhiều fault do mapping hoặc working set không? |
| **I/O latency** | Backend storage/network phản hồi chậm tới đâu? |
| **Queue depth** | Có hàng đợi nào tăng kéo dài không? |
| **Device emulation cost** | Mô phỏng thiết bị tiêu thụ bao nhiêu CPU? |
| **Timer/interrupt delay** | Sự kiện ảo được chuyển tới guest trễ bao lâu? |
| **Snapshot/migration duration** | Lưu hoặc di chuyển VM mất bao lâu? |
| **Resource allocation errors** | Có lần cấp phát hoặc mapping nào thất bại không? |

### 24.1. Guest CPU cao và CPU ready cao khác nhau

Guest CPU cao cho thấy workload đang thực thi nhiều instruction. CPU ready cao cho thấy vCPU có việc nhưng chờ host cấp CPU. Hai tình huống cần cách xử lý khác nhau.

### 24.2. Guest thấy I/O chậm

Nguyên nhân có thể nằm ở guest driver, queue ảo, hypervisor backend, host filesystem, storage pool hoặc thiết bị vật lý. Cần trace theo từng lớp để tìm nơi latency tăng.

### 24.3. Correlation ID và VM identity

Log và trace nên gắn VM ID, vCPU ID, device ID, operation ID và timestamp phù hợp. Không nên chỉ dựa vào tên VM vì tên có thể đổi hoặc tái sử dụng.

## 25. Ví dụ tổng hợp: guest ghi dữ liệu vào đĩa ảo

Giả sử một ứng dụng trong guest ghi dữ liệu vào tệp. Đường đi khái niệm:

~~~text
Guest application
       |
       v
Guest OS file system
       |
       v
Guest virtual block driver
       |
       v
Virtual device queue
       |
       v
Hypervisor I/O backend
       |
       v
Host storage API
       |
       v
Physical storage
       |
       v
Completion to guest
~~~

### 25.1. Những gì VM phải quản lý

- Xác định thiết bị ảo và queue đúng.
- Kiểm tra quyền, kích thước và offset.
- Ánh xạ vùng buffer guest sang vùng host được phép truy cập.
- Gửi yêu cầu tới backend.
- Theo dõi trạng thái I/O và cancellation.
- Chuyển byte count/lỗi về guest.
- Giải phóng mapping và buffer sau khi thao tác kết thúc.

### 25.2. Nếu host storage lỗi

Guest cần nhận một trạng thái lỗi phù hợp với giao diện block device. Hypervisor lưu nguyên nhân backend chi tiết, tránh làm lộ đường dẫn host hoặc thông tin nội bộ cho guest.

### 25.3. Nếu VM bị dừng giữa I/O

Hypervisor phải xử lý các thao tác đang chờ theo hợp đồng backend. Khi snapshot hoặc stop, không được giải phóng buffer mà backend còn truy cập; cần drain, cancel hoặc lưu trạng thái theo đúng trình tự.

## 26. Ví dụ tổng hợp: interpreter xử lý một operation ảo

Một VM cấp ứng dụng có instruction set riêng. Operation ảo yêu cầu đọc dữ liệu từ một resource:

~~~text
executeNext():
    op = fetch(programCounter)
    decoded = decode(op)

    if decoded.kind == READ_RESOURCE:
        resource = resolveVirtualHandle(decoded.handle)
        checkPermission(resource, READ)
        result = hostBackend.read(resource.mapping, decoded.offset, decoded.length)
        updateVirtualResultRegister(result.status, result.bytes)
        advanceProgramCounter()

    else:
        executeVirtualOperation(decoded)
~~~

### 26.1. Virtual handle

Guest hoặc chương trình ảo có thể dùng handle ảo. Handle này không nhất thiết bằng file descriptor thật của host. VM duy trì bảng ánh xạ từ handle ảo sang đối tượng backend và kiểm tra quyền trước khi sử dụng.

### 26.2. Host operation có thể bất đồng bộ

Nếu backend read cần thời gian, interpreter có thể lưu context và chuyển VM sang trạng thái waiting. Khi completion đến, runtime tìm lại operation bằng ID, cập nhật thanh ghi ảo và cho VM tiếp tục.

### 26.3. Xử lý lỗi

Nếu handle không tồn tại, quyền bị từ chối hoặc backend lỗi, VM chuyển lỗi host thành trạng thái ảo theo contract. Không được cập nhật program counter hoặc result register theo cách khiến guest tin rằng dữ liệu đã đọc thành công.

## 27. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Máy ảo luôn là một máy tính được mô phỏng hoàn toàn bằng phần mềm.”**  
VM hệ thống hiện đại có thể chạy nhiều instruction trực tiếp trên CPU thật nhờ hỗ trợ phần cứng.

**Nhầm lẫn 2 — “Vòng thông dịch nghĩa là mọi instruction đều được giải mã bằng phần mềm.”**  
Vòng thông dịch là mô hình khái niệm; hardware virtualization có thể chỉ quay về hypervisor ở những điểm cần can thiệp.

**Nhầm lẫn 3 — “vCPU là một lõi CPU vật lý riêng.”**  
vCPU là ngữ cảnh thực thi được host scheduler lập lịch lên CPU thật.

**Nhầm lẫn 4 — “Địa chỉ guest physical chính là địa chỉ RAM thật.”**  
Địa chỉ guest physical còn có thể cần dịch qua second-level mapping tới host physical address.

**Nhầm lẫn 5 — “Một thao tác ảo ánh xạ một-một sang một thao tác host.”**  
Một operation có thể thành nhiều host operations, bị chia nhỏ, gộp hoặc xử lý hoàn toàn trong phần mềm.

**Nhầm lẫn 6 — “System call của guest chính là system call của host.”**  
Guest system call trước hết được xử lý bởi kernel guest; chỉ một số đường I/O hoặc quản lý mới đi tiếp tới host/hypervisor.

**Nhầm lẫn 7 — “Hypercall và system call là cùng một thứ.”**  
System call yêu cầu dịch vụ kernel; hypercall yêu cầu dịch vụ hypervisor.

**Nhầm lẫn 8 — “Passthrough luôn tốt hơn emulation.”**  
Passthrough có thể tăng hiệu năng nhưng làm phức tạp chia sẻ, isolation, reset và migration.

**Nhầm lẫn 9 — “Tổng RAM/vCPU cấu hình là tài nguyên vật lý chắc chắn có.”**  
Overcommit và quota khiến tài nguyên ảo không đồng nghĩa với tài nguyên vật lý được dành riêng.

**Nhầm lẫn 10 — “Guest crash luôn làm host crash.”**  
Isolation tốt giới hạn lỗi guest; lỗi hypervisor hoặc host mới có thể ảnh hưởng nhiều VM.

**Nhầm lẫn 11 — “VM snapshot chỉ cần lưu RAM.”**  
Cần phối hợp CPU state, thiết bị, I/O và trạng thái storage để tạo snapshot nhất quán.

**Nhầm lẫn 12 — “Nested VM có chi phí giống VM một tầng.”**  
Nhiều tầng virtualization làm phức tạp CPU, memory translation, interrupt và I/O.

## 28. Tự kiểm tra kiến thức

### Tình huống A: vCPU không được chạy

Guest báo một tiến trình runnable nhưng ứng dụng phản hồi chậm. Chỉ số CPU ready của VM cao. Có thể suy ra điều gì?

**Gợi ý:** vCPU có việc nhưng đang chờ host scheduler cấp CPU; đây khác với guest dùng CPU cao vì workload tính toán nặng.

### Tình huống B: địa chỉ bộ nhớ

Một tiến trình guest dùng guest virtual address. Vì sao host không thể xem trực tiếp giá trị đó là địa chỉ RAM vật lý?

**Gợi ý:** guest virtual address được dịch qua guest page table thành guest physical address, rồi qua mapping tầng hai thành host physical address.

### Tình huống C: ghi đĩa ảo

Guest ghi block số 20 vào đĩa ảo. Có chắc thao tác này ghi block vật lý số 20 trên ổ đĩa host không?

**Gợi ý:** không. Block ảo có thể ánh xạ tới offset trong file ảnh đĩa, storage pool hoặc backend khác.

### Tình huống D: hypercall

Guest gọi một giao diện chuyên dụng để yêu cầu hypervisor cung cấp dịch vụ ảo hóa. Đây là system call hay hypercall?

**Gợi ý:** hypercall. System call là yêu cầu dịch vụ của kernel guest hoặc host theo ngữ cảnh tương ứng.

### Tình huống E: VM exit

Một guest instruction cần thao tác đặc quyền đã được cấu hình intercept. Điều gì có thể xảy ra?

**Gợi ý:** CPU tạo VM exit; hypervisor xử lý hoặc mô phỏng kết quả rồi có thể VM entry để guest tiếp tục.

### Tình huống F: passthrough

Một VM được gán riêng thiết bị vật lý. Vì sao việc migration có thể khó hơn?

**Gợi ý:** thiết bị có trạng thái và quyền sở hữu vật lý; host đích cần thiết bị tương thích và cơ chế chuyển hoặc tái tạo trạng thái đó.

### Tình huống G: I/O completion đến muộn

VM bắt đầu shutdown khi backend vẫn đang ghi dữ liệu. Có nên giải phóng buffer ngay không?

**Gợi ý:** không nếu backend còn truy cập buffer. Cần drain, cancel hoặc chờ trạng thái cuối theo hợp đồng I/O.

### Tình huống H: nested virtualization

Một hypervisor chạy trong VM và tạo VM con. Vì sao memory translation phức tạp hơn?

**Gợi ý:** các lớp guest/host lồng nhau cần nhiều tầng ánh xạ địa chỉ và phối hợp quyền truy cập bộ nhớ.

## 29. Ghi nhớ cốt lõi

**Máy ảo cung cấp một giao diện tài nguyên và trạng thái ảo; lớp VM diễn giải hoặc điều phối thao tác rồi ánh xạ chúng tới CPU, bộ nhớ, thiết bị và dịch vụ thật.**

- Guest nhìn thấy tài nguyên ảo; host/hypervisor quản lý tài nguyên vật lý.
- Vòng thông dịch khái niệm gồm fetch, decode, validate, dispatch, execute và cập nhật trạng thái ảo.
- Không phải mọi VM đều thông dịch từng instruction; hardware virtualization cho phép guest chạy trực tiếp nhiều instruction và chỉ VM exit khi cần can thiệp.
- vCPU là ngữ cảnh được lập lịch lên CPU thật; overcommit, quota và CPU ready ảnh hưởng hiệu năng.
- Bộ nhớ có thể cần dịch qua guest virtual, guest physical và host physical address.
- I/O ảo được chuyển qua thiết bị giả lập, paravirtualized driver hoặc passthrough tới backend thật.
- System call, hypercall, trap và VM exit có vai trò khác nhau.
- Emulation, virtualization, paravirtualization và binary translation có thể kết hợp trong một hệ thống.
- Isolation phụ thuộc CPU privilege, memory mapping, device control và chính sách tài nguyên.
- Snapshot, migration và shutdown cần phối hợp CPU state, RAM, thiết bị và I/O đang chờ.
- Đo cả guest lẫn host để phân biệt workload bận với vCPU chờ được lập lịch hoặc I/O backend bị nghẽn.

Hiểu vòng thực thi và lớp ánh xạ giúp giải thích vì sao một thao tác trong môi trường ảo có thể được thực hiện bằng nhiều bước trên máy thật, đồng thời làm rõ ranh giới hiệu năng, quyền và phục hồi. Đây là kiến thức của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
