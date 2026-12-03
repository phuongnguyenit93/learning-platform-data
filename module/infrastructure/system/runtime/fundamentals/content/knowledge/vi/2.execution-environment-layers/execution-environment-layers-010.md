# Sơ đồ các lớp môi trường để xác định nơi phát sinh một hành vi

## Mục tiêu học tập

Trong chương **Các lớp môi trường** của **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài học này giúp bạn:

1. Vẽ và đọc sơ đồ lớp môi trường thực thi cho một chương trình, từ logic ứng dụng tới thiết bị và các hệ thống bên ngoài.
2. Phân biệt **nơi hành vi được quy định**, **nơi hành vi được thực hiện**, **nơi quan sát thấy kết quả** và **nơi nguyên nhân phát sinh**.
3. Truy vết một thao tác qua ranh giới giữa ứng dụng, thư viện/runtime, hệ điều hành, lớp ảo hóa, phần cứng và dịch vụ bên ngoài.
4. Chọn cách thu thập bằng chứng ở đúng ranh giới để xác định tầng cần điều tra khi xuất hiện lỗi, độ trễ hoặc tiêu thụ tài nguyên bất thường.
5. Hiểu vì sao sơ đồ lớp là **công cụ phân tích**, không phải một cấu trúc bắt buộc có mặt đầy đủ trong mọi hệ thống.

> **Phạm vi:** “runtime” ở đây là môi trường và cơ chế giúp **chương trình/phần mềm nói chung** thực thi, không mặc định là runtime của một ngôn ngữ riêng. Máy ảo, trình thông dịch, JIT, GC, container và hệ điều hành đều là các thành phần **có thể có hoặc không**, tùy hệ thống.

## 1. “Hành vi phát sinh ở đâu?” thực sự hỏi điều gì?

Giả sử ta quan sát được: một thao tác đọc tệp trả về lỗi, một yêu cầu mạng mất 2 giây, một chương trình chiếm thêm bộ nhớ hoặc một tác vụ bị tạm dừng. Chỉ nhìn kết quả từ ứng dụng chưa đủ để biết cơ chế nào tạo ra nó.

Với mỗi hiện tượng, cần tách ít nhất bốn khía cạnh:

| Khía cạnh | Câu hỏi | Ví dụ: đọc tệp thất bại |
| --- | --- | --- |
| **Ý định/quy tắc** | Ai yêu cầu hành vi, điều kiện thành công được định nghĩa ở đâu? | Ứng dụng yêu cầu đọc đường dẫn; thư viện định nghĩa cách báo lỗi. |
| **Cơ chế thực thi** | Thành phần nào thực hiện công việc thực tế? | Thư viện chuyển yêu cầu; hệ điều hành kiểm tra quyền và truy cập hệ thống tệp nếu có. |
| **Điểm quan sát** | Lỗi/trạng thái được nhìn thấy tại giao diện nào? | Hàm đọc tệp trả lỗi lên ứng dụng; log ứng dụng ghi “không đọc được”. |
| **Nguồn nguyên nhân** | Điều kiện đầu tiên nào khiến kết quả thay đổi và nằm ở tầng nào? | Đường dẫn sai từ ứng dụng, quyền truy cập bị từ chối, tệp đã biến mất hoặc lỗi thiết bị. |

**Điểm quan sát không nhất thiết là nơi phát sinh nguyên nhân.** Một thông báo lỗi ở ứng dụng có thể phản ánh quyết định của hệ điều hành. Ngược lại, một lỗi do ứng dụng tự kiểm tra dữ liệu có thể xuất hiện trước khi bất kỳ yêu cầu I/O nào tới hệ điều hành.

Một hiện tượng cũng có thể có **nhiều nguyên nhân kết hợp**. Chẳng hạn thời gian phản hồi cao có thể đến từ tính toán ứng dụng, chờ cấp phát bộ nhớ, bị giới hạn CPU và phản hồi chậm của dịch vụ khác. Mục tiêu của sơ đồ lớp là thu hẹp nơi cần kiểm chứng, không phải ép mọi vấn đề về đúng một lớp.

## 2. Sơ đồ tham chiếu: các lớp môi trường thực thi

Sơ đồ dưới đây mô tả một cấu hình **thường gặp** khi chương trình chạy trên hệ điều hành. Mỗi khối thể hiện một vai trò khái niệm; một số khối có thể vắng mặt hoặc được gộp vào nhau, không nhất thiết là những lớp luôn xếp chồng cứng nhắc.

```mermaid
flowchart TB
    A["Ứng dụng / logic nghiệp vụ<br/>quyết định cần làm gì"]
    B["Thư viện và thành phần runtime nếu có<br/>API, biểu diễn lệnh, quản lý tài nguyên"]
    C["Ngữ cảnh tiến trình hoặc tác vụ<br/>địa chỉ, quyền, luồng, dữ liệu"]
    D["Hệ điều hành và nhân nếu có<br/>lập lịch, hệ thống tệp, mạng, bộ nhớ"]
    E["Thiết bị / phần cứng<br/>CPU, RAM, ổ lưu trữ, giao diện I/O"]
    F["Hệ thống bên ngoài<br/>dịch vụ từ xa, mạng, thiết bị ngoại vi"]

    A --> B
    B --> C
    C --> D
    D --> E
    D <--> F
    A -. "Giao thức / yêu cầu qua các tầng hỗ trợ" .-> F
```

**Đọc sơ đồ từ trên xuống:** ứng dụng biểu đạt mục tiêu, các thành phần hỗ trợ chuyển mục tiêu thành thao tác có thể chạy, nền tảng cung cấp tài nguyên và cuối cùng phần cứng hoặc hệ thống bên ngoài tham gia thực hiện. **Đọc từ dưới lên:** các điều kiện của thiết bị, kernel, thư viện hoặc runtime có thể ảnh hưởng đến thứ ứng dụng quan sát được.

Sơ đồ này chỉ định **các vai trò**. Chẳng hạn, khi mã máy được CPU thực thi trực tiếp, không cần bộ thông dịch đứng giữa ứng dụng và phần cứng. Khi chương trình chạy trên firmware nhúng, có thể không có hệ điều hành. Khi chạy trong một môi trường managed, thư viện/runtime có thể là một tập hợp nhiều thành phần chứ không phải một tiến trình riêng.

### Bảng nhận diện lớp theo trách nhiệm

| Lớp hoặc miền trách nhiệm | Điều thường thuộc về lớp này | Dấu hiệu hoặc bằng chứng cần xem | Điều **không thể** kết luận chỉ từ lớp này |
| --- | --- | --- | --- |
| **Logic ứng dụng** | Điều kiện nghiệp vụ, thuật toán, thứ tự gọi API, lựa chọn đường dẫn, timeout của ứng dụng | Log có ngữ cảnh, đầu vào/đầu ra, dấu mốc thời gian quanh hàm | Mọi độ trễ ở hàm đều do tính toán trong hàm |
| **Thư viện / runtime ứng dụng (nếu dùng)** | Chuyển đổi API, cấp phát bộ nhớ, thực thi bytecode, GC, JIT, bộ đệm, pool kết nối, xử lý ngoại lệ | Trace/runtime metrics, cấu hình thư viện, số kết nối, thống kê GC hoặc JIT nếu có | Mọi chương trình đều cần VM/JIT/GC hoặc mọi lỗi do thư viện |
| **Ngữ cảnh tiến trình / tác vụ** | Không gian địa chỉ, quyền, tài nguyên đang mở, các luồng và trạng thái chạy | Tài nguyên gắn với tiến trình, trạng thái luồng, giới hạn được áp dụng | Tiến trình là một tầng vật lý riêng; tiến trình tồn tại giống nhau trên mọi hệ thống |
| **Hệ điều hành / nhân (nếu có)** | System call, lập lịch, bảo vệ quyền, quản lý trang nhớ, hệ thống tệp, giao thức mạng, driver | Mã lỗi hệ thống, thông số nhân, thống kê I/O, lịch chạy, sự kiện từ kernel | Hệ điều hành đã gây ra nguyên nhân chỉ vì lỗi được trả qua system call |
| **Ảo hóa / cơ chế cô lập (nếu có)** | Định tuyến tài nguyên ảo, giới hạn CPU/bộ nhớ, giả lập thiết bị, phân vùng quyền | Giới hạn cgroup, chỉ số máy ảo, sự kiện hypervisor, thông số guest/host | Container là máy ảo đầy đủ hoặc máy ảo luôn gây thêm độ trễ đáng kể |
| **Phần cứng / firmware** | Thi hành lệnh, truy cập bộ nhớ, xử lý thiết bị, tín hiệu lỗi phần cứng | Chỉ số CPU/thiết bị, lỗi I/O, sự kiện phần cứng, bộ đếm phù hợp | CPU cao tự nó chứng minh ứng dụng có lỗi thuật toán |
| **Mạng và hệ thống bên ngoài** | Định tuyến, độ trễ truyền dẫn, phản hồi dịch vụ khác, DNS hoặc lưu trữ từ xa | Tracing liên dịch vụ, timing từng chặng, metric và log đầu bên kia | Thời gian chờ trong ứng dụng nhất thiết là lỗi mạng |

“Ngữ cảnh tiến trình” là một cách nhìn về trạng thái chương trình; nó được hệ điều hành hoặc môi trường tương đương hiện thực, nên có thể **chồng lấn** với lớp kernel. “Thư viện” cũng có thể thực hiện hoàn toàn trong mã ứng dụng. Không cần ép hai khối thành ranh giới bảo vệ độc lập.

## 3. Sơ đồ khác nhau khi nền tảng khác nhau

Không có sơ đồ một kích thước dùng cho mọi runtime. Trước khi truy vết, hãy xác định những lớp **thực sự tồn tại**.

| Mô hình | Đường đi thực thi ở mức khái niệm | Điểm cần chú ý |
| --- | --- | --- |
| **Firmware/bare metal** | Logic chương trình → mã lệnh/đoạn hỗ trợ → CPU, RAM, thiết bị | Có thể không có kernel, tiến trình hay hệ thống tệp; lỗi có thể gắn với ngắt, firmware, phần cứng. |
| **Ứng dụng native trên OS** | Ứng dụng → thư viện/ABI → tiến trình và kernel → thiết bị | Kernel quản lý tài nguyên và ranh giới đặc quyền; thư viện có thể tự xử lý nhiều thao tác trước khi cần system call. |
| **Ứng dụng qua VM/engine** | Ứng dụng/bytecode → engine → API hệ điều hành hoặc host → thiết bị | Engine có thể thông dịch, AOT, JIT và/hoặc GC; phải xét cả ngữ nghĩa engine lẫn dịch vụ nền tảng. |
| **Ứng dụng trong container** | Ứng dụng → thư viện/runtime → **kernel dùng chung của host** → thiết bị | Container thường cô lập qua namespace và giới hạn tài nguyên; không mặc nhiên có kernel riêng. |
| **Ứng dụng trong máy ảo hệ thống** | Ứng dụng → OS khách → thiết bị ảo → hypervisor / OS host (tùy thiết kế) → phần cứng | Guest nhìn thấy máy ảo; giới hạn, lập lịch, lưu trữ và mạng có thể chịu thêm ảnh hưởng của host. |

Sơ đồ so sánh hai kiểu cô lập thường dễ nhầm:

```mermaid
flowchart TB
    subgraph CT["Container (mô hình thường gặp)"]
        C1["Ứng dụng trong container"] --> C2["Thư viện / runtime"]
        C2 --> C3["Kernel host dùng chung<br/>namespace, giới hạn tài nguyên"]
        C3 --> C4["Phần cứng"]
    end
    subgraph VM["Máy ảo hệ thống (mô hình thường gặp)"]
        V1["Ứng dụng trong guest"] --> V2["Kernel của guest"]
        V2 --> V3["Thiết bị ảo / hypervisor<br/>và lớp host tùy thiết kế"]
        V3 --> V4["Phần cứng"]
    end
```

Trong hạ tầng thực tế, **container vẫn có thể nằm bên trong máy ảo**. Vì vậy, hãy bổ sung cả hai loại ranh giới nếu chúng cùng tồn tại. “Máy ảo” trong bảng là **máy ảo hệ thống**; đừng nhầm với máy ảo ứng dụng chạy bytecode.

## 4. Ranh giới giao tiếp là nơi nên đặt phép đo

Một lời gọi đi qua các lớp thường trải qua chuỗi biến đổi:

1. Ứng dụng đưa ra yêu cầu và tham số.
2. Thư viện hoặc runtime (nếu có) kiểm tra, biến đổi, lưu đệm hoặc điều phối yêu cầu.
3. Yêu cầu có thể đi qua ranh giới tiến trình/nhân, giao diện host, hypervisor hoặc mạng.
4. Thành phần ở tầng dưới thực hiện thao tác và trả kết quả, trạng thái hay lỗi.
5. Các tầng phía trên có thể **dịch mã lỗi**, thử lại, đặt timeout, đóng gói ngoại lệ hoặc thay đổi nội dung thông báo.

Do vậy, ở mỗi ranh giới, nên hỏi:

- **Đầu vào** nhận được là gì? Tên tệp, kích thước dữ liệu, host, thời hạn chờ, quyền truy cập?
- **Đầu ra** là gì? Thành công, mã lỗi, số byte, dữ liệu, hay chỉ một lời hứa bất đồng bộ?
- **Thời gian** tốn ở đâu? Trước khi gọi, trong khi đợi, hay sau khi được trả về?
- **Tầng đó có tự thực hiện, đệm, thử lại hoặc ủy quyền** sang tầng tiếp theo không?

Một phép đo ở ranh giới chỉ chứng minh thời gian hoặc trạng thái **quan sát tại ranh giới ấy**; nó không chứng minh ngay tầng bên dưới là nguyên nhân. Ví dụ, đo thời gian chờ trong lời gọi thư viện có thể bao gồm khóa nội bộ, bộ đệm, chờ kết nối và thời gian kernel.

## 5. Ví dụ truy vết 1: ghi tệp “thành công” nhưng dữ liệu chưa bền vững

Giả sử ứng dụng gọi thao tác tương đương `ghi_tệp(dữ_liệu)` và thấy trả về “thành công”. Có thể tồn tại nhiều điểm hoàn tất khác nhau:

```mermaid
flowchart LR
    A["Ứng dụng<br/>gọi ghi dữ liệu"] --> B["Thư viện / runtime<br/>có thể có bộ đệm"]
    B --> C["Kernel / hệ thống tệp<br/>có thể có page cache"]
    C --> D["Driver / thiết bị lưu trữ<br/>có thể có cache"]
    D --> E["Phương tiện lưu trữ"]
    B -. "Trả kết quả ở mức thư viện" .-> A
    C -. "Trả kết quả ở mức kernel" .-> B
```

Một hàm ghi có thể chỉ xác nhận đã nhận dữ liệu vào **bộ đệm thư viện**; một lời gọi xuống kernel có thể xác nhận dữ liệu đã được tiếp nhận vào **bộ đệm của hệ điều hành**, nhưng chưa bảo đảm nó đã được lưu bền vững trên thiết bị. Muốn có bảo đảm về độ bền dữ liệu phải xét đúng API đồng bộ/flush, thứ tự ghi, hệ thống tệp và đặc tính thiết bị.

| Hiện tượng | Những tầng cần xét | Bằng chứng phân biệt |
| --- | --- | --- |
| API báo thành công nhưng tiến trình khác chưa thấy dữ liệu ngay | Bộ đệm thư viện, cách ứng dụng đóng/mở/flush, đặc tính chia sẻ dữ liệu | Kiểm tra dữ liệu đã qua ranh giới thư viện chưa; kiểm tra điều kiện đồng bộ. |
| API trả lỗi “không có quyền” | Tham số ứng dụng; quyền tiến trình; chính sách kernel, file system | Đường dẫn thực tế, danh tính/đặc quyền, mã lỗi gốc, chính sách liên quan. |
| Ghi chậm bất thường | Khóa ứng dụng, bộ đệm, kernel, thiết bị, lớp lưu trữ ảo hoặc từ xa | Đo từng chặng, độ sâu hàng đợi, tình trạng thiết bị, các lần thử lại. |
| Mất dữ liệu sau khi mất điện | Ngữ nghĩa flush, kernel/file system, cache thiết bị và tính bền vững của môi trường | Kiểm tra bảo đảm do API và hệ thống lưu trữ công bố, thử nghiệm lỗi có kiểm soát. |

**Kết luận từ ví dụ:** “đã trả về thành công” là **mốc quan sát tại một giao diện**, không đồng nghĩa dữ liệu đã tới tầng vật lý cuối cùng. Nơi lỗi xuất hiện và nơi cần sửa tùy thuộc hợp đồng của API và hành trình thực tế.

## 6. Ví dụ truy vết 2: yêu cầu mạng mất 2 giây

Giả sử log tại ứng dụng ghi:

```text
12:00:00.000  bắt đầu gọi dịch vụ B
12:00:02.000  nhận phản hồi / timeout
                 tổng thời gian quan sát: 2000 ms
```

**Không đủ bằng chứng để kết luận “mạng chậm”.** Khoảng 2 giây có thể bao gồm chọn kết nối từ pool, phân giải tên, thiết lập kết nối, TLS, truyền dữ liệu, chờ xử lý ở B, thử lại, chờ CPU của tiến trình A và xử lý phản hồi.

Một cách phân rã thực tế:

```text
Ứng dụng A
  |-- chờ tài nguyên nội bộ / pool kết nối
  |-- DNS, kết nối, TLS (nếu dùng)
  |-- gửi yêu cầu qua OS và mạng
  |       |-- mạng / proxy / cân bằng tải (nếu có)
  |       `-- dịch vụ B: xếp hàng + xử lý + truy cập phụ thuộc
  |-- nhận phản hồi / thử lại / giải mã
  `-- trả kết quả cho logic nghiệp vụ
```

Để tìm nơi phát sinh độ trễ, cần có **dấu mốc thời gian cùng định danh yêu cầu** ở những ranh giới phù hợp, chẳng hạn trước/sau khi lấy kết nối, trước/sau khi gửi, thời gian server B nhận và xử lý, thời gian truyền phản hồi. Nếu đồng hồ giữa máy khác nhau, không được lấy trực tiếp hai timestamp khác máy để tính độ trễ một chiều khi chưa xử lý sai lệch đồng hồ; ưu tiên duration đo trên cùng máy hoặc trace có cơ chế hiệu chỉnh phù hợp.

| Kết quả đo | Giả thuyết mạnh hơn | Kiểm tra kế tiếp |
| --- | --- | --- |
| Chờ pool kết nối chiếm phần lớn | Giới hạn kết nối, tranh chấp tài nguyên ở thư viện/ứng dụng | Số kết nối đang dùng, hàng đợi, giới hạn pool. |
| Phần lớn thời gian từ lúc B nhận đến lúc B gửi | Dịch vụ B hoặc phụ thuộc của B xử lý chậm | Trace bên B, truy vấn dữ liệu, hàng đợi, tài nguyên B. |
| B xử lý nhanh, thời gian giữa A và B lớn | Đường truyền, proxy, kết nối, truyền dữ liệu hoặc phép đo chưa đầy đủ | Timing của proxy, RTT, handshake, kích thước payload. |
| Phản hồi đến nhưng A xử lý chậm | Lịch chạy tiến trình A, giải mã, khóa, GC nếu có | CPU, trạng thái luồng, lịch chạy, trace trong A. |

Sự cố có thể dịch chuyển theo tải: lúc tải nhẹ nút thắt nằm ở dịch vụ B, lúc cao điểm lại nằm ở pool kết nối của A. Sơ đồ lớp nên được dùng cùng **bằng chứng theo thời điểm**, không coi nguyên nhân là cố định.

## 7. Ví dụ truy vết 3: bộ nhớ tăng liên tục

Một đồ thị “memory used” không tự cho biết loại bộ nhớ và ai quản lý nó. Cần xác định chỉ số được đo là **heap do runtime quản lý**, bộ nhớ cấp phát native, bộ nhớ ánh xạ, tổng bộ nhớ cư trú của tiến trình, cache của kernel hay bộ nhớ tính phí cho container.

| Dấu hiệu | Nơi cần xem trước | Các khả năng khác phải phân biệt |
| --- | --- | --- |
| Số đối tượng còn truy cập được tăng | Logic ứng dụng, cấu trúc dữ liệu, bộ nhớ do runtime quản lý | Cache chủ ý tăng, tham chiếu giữ lâu, hàng đợi chưa được tiêu thụ. |
| Heap được cấp phát lớn nhưng đối tượng sống ổn định | Chính sách cấp phát và chiến lược GC nếu có | Runtime có thể giữ vùng nhớ đã cấp phát để tái sử dụng; chưa đủ chứng minh rò rỉ. |
| Bộ nhớ tiến trình tăng nhưng heap managed không tăng tương ứng | Thư viện native, buffer, mapping, allocator | Memory pool, fragment, vùng nhớ native, stack của nhiều luồng. |
| Container bị dừng vì chạm giới hạn bộ nhớ | Lớp giới hạn tài nguyên và cấu hình container | Ứng dụng vẫn có thể là nguồn cấp phát; cơ chế giới hạn là nơi cưỡng chế. |

Nếu GC tồn tại, nó chỉ là **một cơ chế** quản lý bộ nhớ theo thiết kế cụ thể. Không phải chương trình nào cũng có GC; và việc có GC không bảo đảm tài nguyên ngoài bộ nhớ được thu hồi kịp thời. Nếu không có GC, vẫn phải phân tích thời gian sống dữ liệu, chủ sở hữu vùng nhớ và con đường giải phóng.

## 8. Lịch chạy, CPU và thời gian: hành vi thường đi qua nhiều tầng

**Tác vụ không được chạy ngay** không nhất thiết do thuật toán trong tác vụ chậm. Có thể tác vụ đang đợi một khóa, đợi I/O, chưa được scheduler chọn, bị hệ thống hạn chế mức CPU, hoặc phần cứng đang phục vụ tác vụ khác. Cần phân biệt:

- **Running:** đang thực sự được cấp CPU để thực hiện lệnh.
- **Runnable nhưng chưa running:** có thể chạy nhưng đang chờ được cấp CPU.
- **Blocked/waiting:** chờ điều kiện, khóa, timer hoặc I/O; cấp thêm CPU thường không giải quyết được nguyên nhân chờ.

Các tên trạng thái cụ thể khác nhau theo hệ điều hành/runtime; đây là phân loại khái niệm. Với ứng dụng bất đồng bộ, việc một coroutine hay task *chờ* còn chịu cơ chế điều phối trong thư viện hoặc runtime; không thể suy ngay sang scheduler của kernel.

Trong container, giới hạn CPU có thể khiến luồng **sẵn sàng chạy nhưng bị trì hoãn** vì quota. Trong máy ảo, việc guest nhìn thấy CPU có thể còn phụ thuộc scheduler của hypervisor hoặc host. Trên hệ thống bare metal không có OS, phần cứng vẫn có ngắt, vùng tới hạn, vòng lặp chờ và các ràng buộc thời gian riêng.

**Đo thời gian cũng có lớp:** thời gian tường (*wall-clock*) có thể bị điều chỉnh; đồng hồ đơn điệu (*monotonic*) phù hợp hơn để đo khoảng thời gian trên cùng hệ thống. Số đo “CPU time” và “elapsed time” trả lời các câu hỏi khác nhau: CPU time gần với lượng thời gian thực sự tính toán trên CPU; elapsed time bao gồm cả thời gian đợi.

## 9. Sơ đồ quyết định để định vị nguyên nhân

Khi đã có triệu chứng, hãy đi từ **bằng chứng chắc chắn nhất** đến ranh giới cần kiểm tra tiếp.

```mermaid
flowchart TD
    A["Mô tả hiện tượng quan sát được<br/>đầu vào, đầu ra, thời điểm, phạm vi"]
    B{"Có thể tái hiện hoặc đo lặp lại?"}
    C["Gắn định danh, timestamp,<br/>ghi lại ngữ cảnh và metric"]
    D["Vẽ đường đi thực tế qua các lớp"]
    E{"Ranh giới nào đầu tiên<br/>có sai khác đo được?"}
    F["Ứng dụng / thư viện / runtime"]
    G["OS / cô lập / phần cứng / external"]
    H["Kiểm tra giả thuyết bằng phép đo<br/>hoặc thay đổi có kiểm soát"]
    I{"Bằng chứng giải thích<br/>được hiện tượng?"}
    J["Khoanh vùng nguyên nhân<br/>và sửa tại nơi kiểm soát được"]

    A --> B
    B -- "Chưa" --> C
    B -- "Có" --> D
    C --> D
    D --> E
    E -- "Trong tiến trình" --> F
    E -- "Qua ranh giới nền tảng" --> G
    F --> H
    G --> H
    H --> I
    I -- "Chưa" --> D
    I -- "Rồi" --> J
```

Sơ đồ trên không dùng được như một bộ phân loại máy móc: một lỗi quan sát ở thư viện vẫn có thể do tầng thấp hơn và một lỗi tại system call vẫn có thể do đầu vào sai của ứng dụng. **“Ranh giới đầu tiên có sai khác” giúp giới hạn vùng điều tra**; việc xác định nguyên nhân vẫn cần phân biệt ai tạo điều kiện lỗi và ai chỉ báo lại nó.

### Quy trình sáu bước

1. **Mô tả chính xác triệu chứng.** Ghi đầu vào, điều kiện, kết quả thực tế, kết quả mong đợi và mốc thời gian; tránh các kết luận sớm như “kernel lỗi”.
2. **Vẽ đường đi cụ thể.** Bỏ những lớp không tồn tại; thêm thư viện, proxy, container, hypervisor hoặc dịch vụ bên ngoài thật sự có trên đường đi.
3. **Đánh dấu ranh giới.** Chỗ nào có API, system call, hàng đợi, socket, thiết bị, chuyển ngữ cảnh, trao đổi liên tiến trình? Chỗ nào có thể đệm, retry hoặc timeout?
4. **Đo từng đoạn.** Đặt điểm quan sát trước và sau ranh giới, lưu mã lỗi gốc, thời lượng, quy mô dữ liệu và định danh yêu cầu. Phân biệt *thời gian xử lý* với *thời gian chờ*.
5. **Kiểm tra giả thuyết.** Thay đổi một yếu tố có kiểm soát: đầu vào, tải, giới hạn CPU, kích thước dữ liệu, vị trí chạy, bộ đệm hoặc phụ thuộc. So sánh tín hiệu trước/sau.
6. **Gán nguyên nhân và hành động sửa.** Nêu rõ tầng nào tạo điều kiện lỗi, tầng nào phát hiện, nơi sửa khả thi và bằng chứng để xác nhận vấn đề đã hết.

Nếu dữ liệu chưa đủ, kết quả hợp lệ là **“chưa xác định” kèm phép đo kế tiếp**. Một nhãn lớp không thay thế được bằng chứng.

## 10. Mẫu phiếu truy vết cho một hành vi

Có thể dùng mẫu dưới đây khi xem lỗi thực tế:

```text
Hiện tượng:  ___________________________________________
Điều kiện/tần suất: _____________________________________
Đầu vào và kết quả mong đợi: ____________________________
Đầu ra quan sát: ________________________________________

Đường đi đã xác nhận:
  Ứng dụng -> [Thư viện/Runtime?] -> [OS/Host?]
  -> [Cô lập/Ảo hóa?] -> [Thiết bị/Mạng/Dịch vụ ngoài?]

Điểm quan sát A: __________  Thời gian: ____  Kết quả: ____
Điểm quan sát B: __________  Thời gian: ____  Kết quả: ____
Mã lỗi/trạng thái gốc (nếu có): __________________________
Tầng bắt đầu có sai khác: ________________________________
Giả thuyết và bằng chứng ủng hộ: _________________________
Điều chưa biết / phép đo tiếp theo: ______________________
Tầng tạo nguyên nhân (khi đã chứng minh): _________________
Nơi có thể thay đổi để khắc phục: ________________________
```

**Ví dụ điền ngắn:**

```text
Hiện tượng: Gọi dịch vụ B vượt ngưỡng 800 ms.
Điều kiện: Tăng mạnh khi có nhiều yêu cầu đồng thời.
Đường đi: A -> pool kết nối -> OS/mạng -> B.
Đo tại A: chờ pool 650 ms, truyền + xử lý B 80 ms.
Tầng bắt đầu có sai khác: pool kết nối trong A.
Giả thuyết: số kết nối sẵn có không đủ dưới tải này.
Đo tiếp: số kết nối đang dùng, số lượt chờ và thời gian giữ kết nối.
Kết luận hiện tại: nghi vấn mạnh; chưa quy lỗi cho mạng.
```

Trong ví dụ, thời gian còn thiếu so với tổng có thể đến từ những bước khác; số đo cần dùng **cùng một đơn vị**, có khoảng thời gian bao phủ rõ ràng và không đếm chồng những đoạn lồng nhau.

## 11. Dấu hiệu để phân biệt một số tình huống dễ nhầm

| Câu nói dễ nghe | Vấn đề trong cách kết luận | Câu hỏi đúng hơn |
| --- | --- | --- |
| “Log của ứng dụng báo lỗi nên ứng dụng là nguyên nhân.” | Log là nơi quan sát; mã lỗi có thể truyền từ tầng dưới. | Mã lỗi/trạng thái đầu tiên được tạo ở giao diện nào? |
| “Thư viện gọi system call thất bại nên kernel có lỗi.” | Kernel có thể làm đúng quy tắc từ chối đầu vào sai hoặc thiếu quyền. | Kernel trả gì, đầu vào/quyền và trạng thái tài nguyên lúc đó ra sao? |
| “Hàm ghi thành công nên dữ liệu đã được lưu bền vững.” | Thành công ở giao diện có thể chỉ nghĩa là dữ liệu đã vào bộ đệm. | Hợp đồng API cam kết gì về ghi, flush và độ bền dữ liệu? |
| “Container bị hết CPU nên cần tối ưu thuật toán.” | Có thể bị quota hoặc tranh chấp tài nguyên dù mã không đổi. | CPU time, thời gian chờ, giới hạn và chỉ số throttle là bao nhiêu? |
| “Heap không tăng nên không có vấn đề bộ nhớ.” | Vẫn có native allocation, stack, mapping và cache ngoài heap managed. | Đang đo loại bộ nhớ nào, của tiến trình hay container? |
| “Có VM nên luôn có thêm JIT và GC.” | VM/JIT/GC là ba lựa chọn kiến trúc khác nhau. | Engine này thực sự có các cơ chế nào? |
| “Yêu cầu HTTP chậm là do mạng.” | Có thể chờ pool, lock, server xử lý, retry hoặc scheduler. | Thời gian của từng chặng giao tiếp là bao nhiêu? |
| “Một lớp luôn ánh xạ với một tiến trình.” | Nhiều lớp tồn tại trong cùng một tiến trình; một lớp có thể trải qua nhiều tiến trình/máy. | Ranh giới thực sự là API, quyền, tiến trình, kernel hay máy khác? |

## 12. Bài tập áp dụng

### Bài tập 1 — Xác định tầng và bằng chứng

Ứng dụng đọc tệp cấu hình khi khởi động. Một máy chạy được, máy còn lại báo “không có quyền truy cập”. Hãy nêu ít nhất **ba lớp hoặc miền trách nhiệm** cần kiểm tra và một bằng chứng tương ứng với mỗi nơi.

**Gợi ý:** Kiểm tra đường dẫn và cách ứng dụng yêu cầu tệp; danh tính/quyền của tiến trình; chính sách quyền tại hệ thống tệp hoặc cơ chế cô lập. Nếu có container/VM, kiểm tra cách gắn dữ liệu và quyền của môi trường đó. Thông báo của ứng dụng chỉ là điểm bắt đầu điều tra.

### Bài tập 2 — Xác định đường đi không cần OS

Một bộ điều khiển nhúng đọc cảm biến trực tiếp qua vùng nhớ ánh xạ thiết bị và cập nhật thanh ghi điều khiển. Hãy vẽ đường đi thực thi **mà không thêm một kernel hoặc VM tưởng tượng**.

**Một lời giải:** Logic điều khiển → mã máy/firmware → CPU và bộ nhớ → thanh ghi/thiết bị. Có thể bổ sung ngắt, bộ điều khiển bus hoặc thư viện firmware nếu chúng thực sự tồn tại.

### Bài tập 3 — Điểm quan sát khác nguyên nhân

Một hệ thống ghi log: “kết nối thất bại”. Hệ thống nằm trong máy ảo, chạy chương trình thông qua runtime ứng dụng, bên ngoài có proxy và dịch vụ từ xa. Hãy liệt kê những **điểm có thể báo lỗi** và những **nguyên nhân có thể xảy ra** mà không khẳng định sớm lớp nào chịu trách nhiệm.

**Gợi ý:** Ứng dụng/runtime có thể báo lỗi sau timeout hoặc hết pool; kernel khách có thể báo kết nối thất bại; cấu hình mạng của hypervisor/host, proxy hoặc dịch vụ ngoài có thể làm kết nối không thành. Cần đo từ điểm gọi đến điểm mạng/đích và giữ mã lỗi gốc.

### Bài tập 4 — Hai chỉ số thời gian

Một tác vụ có **elapsed time 1000 ms** nhưng **CPU time 80 ms**. Có thể kết luận phần chênh lệch 920 ms là do mạng không?

**Đáp án:** Không. Chênh lệch cho thấy tác vụ không dùng CPU liên tục trong khoảng quan sát; nó có thể chờ I/O, khóa, timer, lịch chạy hoặc tài nguyên khác. Cần quan sát trạng thái chờ và các ranh giới có khả năng gây đợi.

### Bài tập 5 — Thiết kế phép đo

Một chương trình có bộ nhớ cư trú tăng dần trong khi bộ đếm heap managed ổn định. Hãy chọn một chỉ số khác và một giả thuyết cần kiểm chứng.

**Một lời giải:** Đo bộ nhớ native/allocator hoặc vùng memory mapping; kiểm tra liệu thư viện I/O giữ buffer/arena tăng lên hay không. Chưa thể gọi đó là rò rỉ nếu không xem dữ liệu còn sống, cache và chính sách tái sử dụng.

## 13. Ghi nhớ

Sơ đồ lớp môi trường giúp trả lời câu hỏi **“hành vi này được tạo, thực hiện, quan sát và quyết định bởi thành phần nào?”**. Một runtime có thể trải từ mã ứng dụng, thư viện, engine thực thi qua hệ điều hành và thiết bị, đồng thời phụ thuộc hệ thống ngoài; không nhất thiết có đầy đủ mọi tầng trong sơ đồ tham chiếu. Để xác định **nơi phát sinh nguyên nhân**, cần vẽ đúng đường đi thực tế, đặt phép đo tại ranh giới, giữ thông tin lỗi gốc và kiểm tra giả thuyết. **Nơi hiển thị một triệu chứng không tự động là nơi đã gây ra triệu chứng ấy.**
