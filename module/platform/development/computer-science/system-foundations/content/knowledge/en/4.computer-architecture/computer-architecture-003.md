# Bus, liên kết điểm tới điểm và truyền dữ liệu giữa các thành phần

CPU, RAM, bộ điều khiển lưu trữ, card mạng và thiết bị ngoại vi chỉ có thể phối hợp khi chúng trao đổi được dữ liệu và tín hiệu điều khiển. Một phép đọc bộ nhớ, chẳng hạn, không chỉ là “CPU lấy một con số từ RAM”: hệ thống phải xác định địa chỉ, phát yêu cầu, định tuyến yêu cầu đến đúng thiết bị, truyền dữ liệu và báo khi giao dịch hoàn tất.

**Bus** và **liên kết điểm tới điểm (point-to-point link)** là hai cách tổ chức đường truyền giữa các thành phần. Bus chia sẻ một tập đường tín hiệu cho nhiều thiết bị; liên kết điểm tới điểm nối trực tiếp hai đầu, hoặc tạo thành mạng chuyển mạch gồm nhiều liên kết như một fabric. Máy tính hiện đại thường kết hợp nhiều kiểu liên kết, thay vì dùng một bus duy nhất cho mọi giao dịch.

Bài học giải thích cấu trúc bus, cách phân xử quyền sử dụng, các thông số băng thông và độ trễ, cách liên kết điểm tới điểm vận chuyển dữ liệu, cùng những cơ chế như DMA và cache coherence. Qua đó, người học có thể hiểu vì sao một thiết bị nhanh vẫn bị giới hạn bởi đường truyền, vì sao nhiều thiết bị cùng hoạt động có thể tranh chấp băng thông, và cách lần theo đường đi của dữ liệu trong hệ thống máy tính.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả bus và phân biệt đường địa chỉ, đường dữ liệu, đường điều khiển.
2. Giải thích cách bus dùng chung được phân xử và vì sao nhiều thiết bị có thể phải chờ.
3. Phân biệt băng thông, thông lượng, độ trễ, độ rộng bus và tốc độ truyền.
4. Mô tả đặc điểm của liên kết điểm tới điểm và mạng liên kết chuyển mạch.
5. Giải thích cách truyền nối tiếp tốc độ cao, lane, full-duplex, đồng bộ clock và kiểm soát luồng.
6. Lần theo một giao dịch I/O từ CPU đến thiết bị, bao gồm vai trò của DMA và IOMMU.
7. Nhận diện ảnh hưởng của cache coherence, NUMA và topology liên kết đến hiệu năng.
8. Dùng ví dụ PCIe, bộ nhớ, USB và mạng để phân tích giới hạn truyền dữ liệu.

## 1. Vì sao các thành phần cần liên kết?

Một hệ thống máy tính gồm nhiều thành phần có tốc độ và chức năng khác nhau. CPU thực hiện lệnh, RAM lưu dữ liệu đang dùng, SSD giữ dữ liệu lâu dài, card mạng truyền gói tin, GPU xử lý đồ họa và các bộ điều khiển quản lý thiết bị. Các thành phần này cần trao đổi ít nhất ba loại thông tin:

- **Dữ liệu (data):** byte được đọc từ RAM, khối dữ liệu gửi đến thiết bị, pixel, gói tin.
- **Địa chỉ hoặc định danh (address/identifier):** cho biết dữ liệu hoặc thiết bị đích nằm ở đâu.
- **Điều khiển và trạng thái (control/status):** yêu cầu đọc/ghi, xác nhận, báo sẵn sàng, ngắt, lỗi và điều phối giao dịch.

Ví dụ, CPU đọc một giá trị ở địa chỉ bộ nhớ:

1. CPU phát sinh địa chỉ ảo trong quá trình thực thi lệnh.
2. MMU và hệ thống quản lý bộ nhớ chuyển địa chỉ sang vị trí vật lý hoặc phát hiện lỗi trang.
3. Nếu dữ liệu không có trong cache CPU, yêu cầu có thể đi qua giao diện bộ nhớ đến bộ điều khiển RAM.
4. Bộ điều khiển bộ nhớ thực hiện thao tác trên kênh DRAM.
5. Dữ liệu được trả về CPU và có thể được đưa vào cache.

Đường đi thực tế còn phụ thuộc cache, bộ điều khiển, NUMA, kiến trúc SoC và loại giao dịch. Nhưng ví dụ cho thấy **tính toán chỉ là một phần của hoạt động hệ thống; dữ liệu phải đi qua các liên kết có giới hạn vật lý**.

## 2. Bus là gì?

### 2.1. Khái niệm và cấu trúc cơ bản

**Bus** là một tập hợp đường tín hiệu được nhiều thành phần sử dụng theo một quy tắc chung để trao đổi dữ liệu, địa chỉ và tín hiệu điều khiển. Trong mô hình bus hệ thống cổ điển, CPU, bộ nhớ và bộ điều khiển I/O cùng kết nối vào một bus dùng chung.

Một bus khái niệm thường được mô tả bằng ba nhóm đường:

| Nhóm đường | Vai trò | Ví dụ |
| --- | --- | --- |
| **Address bus** | Chỉ ra vị trí hoặc thiết bị đích của giao dịch | Địa chỉ ô nhớ hoặc địa chỉ thanh ghi thiết bị |
| **Data bus** | Mang dữ liệu được đọc hoặc ghi | Giá trị 32 bit được đọc từ bộ nhớ |
| **Control bus** | Điều khiển loại giao dịch và trạng thái | Read/write, request/grant, ready, interrupt |

~~~text
                  BUS DÙNG CHUNG
      Address ───────────────────────────────>
      Data    <──────────────────────────────>
      Control <──────────────────────────────>

       ┌─────────┐       ┌─────────┐       ┌──────────┐
       │   CPU   │       │   RAM   │       │ Bộ điều  │
       │         │       │         │       │ khiển I/O│
       └────┬────┘       └────┬────┘       └────┬─────┘
            │                │                 │
            └────────────────┴─────────────────┘
                    Cùng chia sẻ bus
~~~

Đây là mô hình logic. Trong phần cứng thật, bus có thể dùng đường riêng cho từng nhóm tín hiệu hoặc ghép kênh (multiplex) địa chỉ và dữ liệu theo thời gian. Một số bus có nhiều đường điều khiển hơn, có clock riêng hoặc dùng tín hiệu vi sai.

### 2.2. Một giao dịch bus diễn ra thế nào?

Một giao dịch đọc khái quát có thể gồm các bước:

1. **Yêu cầu:** một thiết bị muốn sử dụng bus.
2. **Phân xử:** logic phân xử chọn thiết bị được quyền phát giao dịch.
3. **Địa chỉ và lệnh:** thiết bị chủ (initiator/master trong cách gọi truyền thống) phát địa chỉ và loại giao dịch.
4. **Chọn thiết bị đích:** thiết bị đích (target/slave trong cách gọi truyền thống) nhận diện địa chỉ thuộc phạm vi của nó.
5. **Trao đổi dữ liệu:** dữ liệu được truyền theo giao thức, có thể qua một hay nhiều chu kỳ.
6. **Hoàn tất:** thiết bị đích hoặc bộ điều khiển báo trạng thái hoàn tất, lỗi hoặc yêu cầu chờ.

Một số kiến trúc cho phép tách pha địa chỉ và pha dữ liệu, có thể có nhiều giao dịch đang chờ hoặc hoàn tất không theo đúng thứ tự gửi ban đầu. Vì vậy, không phải bus nào cũng hoạt động như một lần “đặt địa chỉ rồi lập tức trả dữ liệu” đơn giản.

### 2.3. Đường truyền song song và bus rộng

Một bus dữ liệu rộng 32 bit có thể mang tối đa 32 bit trong một lần truyền dữ liệu theo thiết kế giao diện. Nếu truyền một từ 32 bit mỗi chu kỳ ở tần số 100 MHz, thông lượng dữ liệu lý thuyết là:

\[
32\ \text{bit} \times 100 \times 10^6\ \text{chu kỳ/s}
= 3{,}2 \times 10^9\ \text{bit/s}
\]

Tương đương 400 MB/s theo đơn vị thập phân, nếu mỗi chu kỳ đều truyền đủ một từ và chưa tính overhead.

Tăng độ rộng bus hoặc tần số có thể tăng thông lượng lý thuyết, nhưng cũng làm tăng số đường tín hiệu, yêu cầu định thời và độ phức tạp thiết kế. Khi nhiều đường song song chạy ở tốc độ cao, sai lệch thời gian giữa các đường (skew), nhiễu xuyên âm và chất lượng tín hiệu trở thành thách thức.

## 3. Phân xử bus và tranh chấp tài nguyên

### 3.1. Vì sao cần phân xử?

Vì bus dùng chung chỉ có thể cho phép các giao dịch nhất định diễn ra đồng thời, nhiều thiết bị có thể cùng muốn truyền. Nếu hai thiết bị cùng điều khiển đường dữ liệu hoặc phát tín hiệu trái ngược vào cùng thời điểm, giao dịch có thể bị sai hoặc gây xung đột điện.

**Bus arbitration (phân xử bus)** là cơ chế quyết định thiết bị nào được quyền sử dụng bus tại một thời điểm.

Các vai trò thường gặp:

- **Requester:** thiết bị yêu cầu quyền sử dụng.
- **Arbiter:** logic hoặc bộ điều khiển phân xử yêu cầu.
- **Grant:** tín hiệu/cơ chế cấp quyền.
- **Initiator:** thành phần khởi tạo giao dịch.
- **Target:** thành phần nhận và đáp ứng giao dịch.

### 3.2. Một số chiến lược phân xử

| Chiến lược | Cách hoạt động | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| **Fixed priority** | Thiết bị có mức ưu tiên cao hơn được chọn trước | Đơn giản, phù hợp giao dịch cần ưu tiên | Thiết bị ưu tiên thấp có thể bị đói (starvation) |
| **Round-robin** | Luân phiên quyền giữa các requester | Công bằng hơn khi tải tương đương | Không tối ưu cho mọi mức độ khẩn cấp |
| **Time division** | Mỗi thiết bị được cấp một khe thời gian | Dự đoán được lịch truyền | Có thể lãng phí khe nếu thiết bị không có dữ liệu |
| **Distributed arbitration** | Các thiết bị phối hợp theo giao thức phân xử phân tán | Có thể giảm phụ thuộc vào một arbiter trung tâm | Thiết kế và đồng bộ phức tạp hơn |

Ví dụ round-robin với ba requester A, B, C:

~~~text
Lượt 1: A → B → C → A → B → C → ...
         ↑
       bắt đầu từ A

Nếu A vừa truyền xong, quyền kế tiếp chuyển sang B.
~~~

Một hệ thống thực tế có thể dùng nhiều cấp ưu tiên, hàng đợi và cơ chế preemption tùy yêu cầu. Phân xử ảnh hưởng đến độ trễ chờ trước khi giao dịch bắt đầu, đặc biệt khi bus có tải cao.

### 3.3. Bus master và DMA

Trong kiến trúc truyền thống, CPU thường là bus master chính. Nhưng để tránh CPU phải sao chép từng byte giữa RAM và thiết bị, bộ điều khiển có thể được cấp quyền khởi tạo giao dịch bộ nhớ. Đây là nền tảng của **DMA (Direct Memory Access)**.

Ví dụ thiết bị mạng nhận một gói tin:

1. Driver chuẩn bị buffer trong RAM và thông tin mô tả buffer.
2. Driver cấu hình bộ điều khiển mạng với địa chỉ đích và độ dài.
3. Thiết bị nhận dữ liệu và dùng DMA để ghi vào RAM.
4. Khi hoàn tất hoặc cần xử lý tiếp, thiết bị phát interrupt hoặc cập nhật completion queue.
5. CPU xử lý dữ liệu sau khi nhận thông báo.

DMA giảm công việc sao chép trực tiếp của CPU, nhưng không có nghĩa truyền dữ liệu “miễn phí”. DMA vẫn tiêu thụ băng thông bộ nhớ và liên kết I/O; thiết bị cần tuân thủ quy tắc đồng bộ cache và quyền truy cập bộ nhớ.

## 4. Băng thông, thông lượng và độ trễ

Ba chỉ số này mô tả các khía cạnh khác nhau của liên kết.

### 4.1. Băng thông (bandwidth)

**Băng thông** là khả năng truyền tối đa của một liên kết trong điều kiện được xác định, thường tính bit/s hoặc byte/s. Ví dụ một liên kết có tốc độ danh nghĩa 10 Gbit/s có giới hạn thô khoảng 1,25 GB/s trước khi trừ overhead mã hóa và giao thức.

Băng thông có thể được tính từ số bit truyền mỗi chu kỳ và số chu kỳ mỗi giây:

\[
BW_{\text{raw}} =
\text{Số bit mỗi lần truyền} \times
\text{Số lần truyền mỗi giây}
\]

Với liên kết nối tiếp, cần tính tốc độ truyền trên mỗi lane, số lane và hiệu suất mã hóa/giao thức.

### 4.2. Thông lượng (throughput)

**Thông lượng** là lượng dữ liệu hữu ích thực sự được truyền thành công trong một đơn vị thời gian. Nó thường thấp hơn băng thông danh nghĩa vì phải dành tài nguyên cho:

- Header, framing và metadata.
- Mã hóa đường truyền và ký hiệu điều khiển.
- Acknowledgement, retry và sửa lỗi.
- Khoảng nghỉ, flow control và thời gian thiết bị không có dữ liệu.
- Tranh chấp hoặc giới hạn của đầu gửi/đầu nhận.

Một liên kết 10 Gbit/s không đồng nghĩa ứng dụng luôn nhận được 10 Gbit/s payload.

### 4.3. Độ trễ (latency)

**Độ trễ** là thời gian từ khi một yêu cầu hoặc bit dữ liệu bắt đầu đi qua hệ thống đến khi sự kiện đích được quan sát theo mốc đo đã chọn. Một mô hình phân rã đơn giản:

\[
T_{\text{total}} =
T_{\text{propagation}} +
T_{\text{serialization}} +
T_{\text{processing}} +
T_{\text{queueing}}
\]

Trong đó:

- **Propagation delay:** thời gian tín hiệu lan truyền qua môi trường.
- **Serialization delay:** thời gian đẩy toàn bộ số bit của gói lên đường truyền.
- **Processing delay:** thời gian thiết bị kiểm tra header, định tuyến hoặc xử lý.
- **Queueing delay:** thời gian chờ trong buffer/hàng đợi trước khi được truyền.

Ví dụ, một gói 1.500 byte trên liên kết 1 Gbit/s cần thời gian serialization tối thiểu:

\[
\frac{1500 \times 8\ \text{bit}}{10^9\ \text{bit/s}}
= 12\ \mu s
\]

Đây chưa tính preamble, framing, propagation, queueing hoặc xử lý. Trên liên kết nhanh hơn, serialization giảm nhưng các thành phần khác vẫn tồn tại.

### 4.4. Vì sao băng thông cao không bảo đảm độ trễ thấp?

Một liên kết có băng thông cao có thể truyền khối dữ liệu lớn nhanh, nhưng một yêu cầu nhỏ vẫn phải chờ:

- Đầu truyền rảnh hoặc có khe thời gian.
- Hàng đợi được phục vụ.
- Giao dịch được phân xử.
- Thiết bị đích xử lý và phản hồi.
- Các bước xác nhận hoặc retry hoàn tất.

Một bus có thông lượng trung bình cao vẫn có thể có p99 latency lớn nếu có đợt tải đột biến hoặc thiết bị ưu tiên thấp phải chờ. Vì vậy, ứng dụng tương tác và hệ thống thời gian thực cần quan tâm phân phối độ trễ, không chỉ thông số băng thông tối đa.

## 5. Bus dùng chung và liên kết điểm tới điểm

### 5.1. Điểm khác nhau về topology

**Bus dùng chung** kết nối nhiều thành phần vào cùng một môi trường truyền. Một giao dịch được quan sát bởi các thiết bị trên bus; chỉ thiết bị đích phù hợp xử lý. Các bên phải tuân theo quy tắc phân xử và chia sẻ băng thông.

**Liên kết điểm tới điểm** tạo một đường truyền riêng giữa hai đầu. Nếu nhiều thiết bị cần giao tiếp, hệ thống có thể dùng nhiều liên kết hoặc các switch để tạo mạng liên kết (interconnect fabric).

~~~text
BUS DÙNG CHUNG

 CPU ───────┐
 RAM ───────┼──────── BUS ─────────
 GPU ───────┤
 NIC ───────┘
     Các thiết bị cùng chia sẻ môi trường truyền


LIÊN KẾT ĐIỂM TỚI ĐIỂM QUA SWITCH

 CPU ─────┐
          │
 SSD ─── [Switch / Fabric] ─── GPU
          │
 NIC ─────┘
     Mỗi nhánh là một liên kết riêng
~~~

Liên kết riêng có thể giảm tranh chấp giữa các thiết bị trên cùng đường truyền và hỗ trợ nhiều giao dịch đồng thời trên các nhánh khác nhau. Tuy nhiên, switch/fabric vẫn có thể trở thành điểm nghẽn nếu nhiều luồng cùng đi qua một cổng hoặc một đường lên có băng thông giới hạn.

### 5.2. Ưu và nhược điểm

| Tiêu chí | Bus dùng chung | Point-to-point / fabric |
| --- | --- | --- |
| Kết nối | Nhiều thiết bị chia sẻ đường truyền | Mỗi link nối hai đầu; switch nối nhiều link |
| Tranh chấp | Nhiều requester phải phân xử cùng bus | Tranh chấp cục bộ tại link/cổng/switch |
| Khả năng song song | Bị giới hạn bởi bus dùng chung | Nhiều cặp link có thể hoạt động đồng thời |
| Mở rộng | Thêm thiết bị có thể làm tăng tải và tải điện | Có thể mở rộng qua switch/fabric, nhưng cần quản lý topology |
| Độ phức tạp | Giao thức bus và phân xử | Routing, switching, flow control, link training |
| Ví dụ | Bus hệ thống cổ điển, một số bus ngoại vi | PCIe, SATA, nhiều interconnect trong SoC và mạng chuyển mạch |

Bus không hoàn toàn biến mất khỏi máy tính hiện đại. Một hệ thống có thể dùng bus nội bộ trong một khối, liên kết điểm tới điểm giữa các khối, rồi dùng fabric chuyển mạch ở cấp hệ thống.

## 6. Liên kết nối tiếp tốc độ cao

### 6.1. Serial và parallel

**Truyền song song (parallel)** dùng nhiều đường dữ liệu để truyền nhiều bit trong một nhịp hoặc một lần truyền. **Truyền nối tiếp (serial)** gửi bit theo chuỗi trên một hoặc một vài cặp đường tốc độ cao.

| Đặc điểm | Parallel | Serial tốc độ cao |
| --- | --- | --- |
| Số đường dữ liệu | Nhiều đường song song | Ít đường hơn cho mỗi lane |
| Đồng bộ | Cần kiểm soát skew giữa các đường | Thường khôi phục clock hoặc dùng clock nhúng |
| Ở tốc độ cao | Khó giữ đồng bộ và toàn vẹn tín hiệu trên nhiều đường | Có thể đạt tốc độ cao nhờ SerDes và thiết kế kênh phù hợp |
| Ví dụ | Một số bus bộ nhớ, giao tiếp song song cũ | PCIe, SATA, USB, Ethernet |

Không nên kết luận serial luôn tốt hơn parallel trong mọi hoàn cảnh. DDR memory vẫn dùng nhiều đường dữ liệu song song vì cần băng thông lớn với độ trễ thấp trong một kênh bộ nhớ được thiết kế chuyên biệt. Serial thường thuận lợi cho liên kết tốc độ cao giữa các thành phần khi việc đồng bộ nhiều đường song song trở nên khó khăn.

### 6.2. SerDes và lane

**SerDes (Serializer/Deserializer)** chuyển dữ liệu song song nội bộ thành luồng nối tiếp để truyền qua đường tín hiệu, rồi chuyển lại thành dữ liệu song song ở đầu nhận.

Một **lane** trong liên kết nối tiếp tốc độ cao thường gồm cặp tín hiệu vi sai cho chiều gửi và cặp khác cho chiều nhận, cho phép truyền hai chiều đồng thời (full-duplex). Giao thức có thể ghép nhiều lane để tăng tổng băng thông.

Ví dụ một liên kết PCIe x4 có bốn lane. Nếu mỗi lane truyền độc lập theo tốc độ quy định, băng thông tổng lý thuyết tăng theo số lane, sau khi tính encoding và overhead giao thức.

### 6.3. Full-duplex và half-duplex

- **Full-duplex:** có thể truyền và nhận đồng thời trên các đường riêng hoặc kênh song công.
- **Half-duplex:** hai chiều dùng chung môi trường theo lượt; tại một thời điểm chỉ truyền theo một chiều.
- **Simplex:** chỉ truyền theo một chiều.

Không nên nhầm full-duplex với “gấp đôi tốc độ của một chiều” trong mọi phép đo. Nếu thông số link ghi tốc độ theo từng chiều, chiều gửi có thể đạt tốc độ danh nghĩa trong khi chiều nhận cũng đạt tốc độ đó đồng thời. Tổng hai chiều chỉ có ý nghĩa nếu phép đo ứng dụng thực sự cộng lưu lượng cả hai chiều.

## 7. Clocking và toàn vẹn tín hiệu

### 7.1. Đồng bộ clock

Trong truyền dữ liệu đồng bộ, các bên dùng một quan hệ thời gian xác định để biết khi nào tín hiệu hợp lệ. Một bên có thể phát clock riêng; hoặc clock được mã hóa trong tín hiệu dữ liệu và bên nhận khôi phục lại.

Trong truyền bất đồng bộ, các bên không dựa vào một clock chung liên tục cho từng bit theo cách tương tự; giao thức cần cơ chế nhận diện thời điểm bắt đầu/kết thúc, handshaking hoặc điều khiển luồng.

Một số thuật ngữ:

- **Clock skew:** sai lệch thời điểm clock đến các thành phần.
- **Jitter:** dao động thời điểm cạnh clock/tín hiệu quanh vị trí dự kiến.
- **Setup time:** thời gian dữ liệu cần ổn định trước cạnh lấy mẫu.
- **Hold time:** thời gian dữ liệu cần tiếp tục ổn định sau cạnh lấy mẫu.
- **Clock domain crossing (CDC):** chuyển tín hiệu giữa các miền clock khác nhau, cần đồng bộ để tránh metastability lan truyền.

Nếu dữ liệu thay đổi quá gần thời điểm lấy mẫu, flip-flop có thể rơi vào trạng thái metastable trong một khoảng thời gian. Thiết kế đồng bộ thường dùng synchronizer, handshake hoặc FIFO bất đồng bộ để giảm rủi ro khi đi qua miền clock khác.

### 7.2. Tín hiệu vi sai và nhiễu

Các liên kết tốc độ cao thường dùng tín hiệu vi sai: thông tin được biểu diễn bằng hiệu điện áp giữa hai dây của một cặp. Cách này giúp chống nhiễu chung tốt hơn trong nhiều điều kiện và giảm phát xạ so với một số cách truyền single-ended.

Nhưng chất lượng tín hiệu vẫn bị ảnh hưởng bởi:

- Suy hao và méo theo chiều dài đường truyền.
- Phản xạ do trở kháng không phù hợp.
- Crosstalk giữa các đường gần nhau.
- Jitter, nhiễu nguồn và nhiễu điện từ.
- Chất lượng connector, cáp, PCB và termination.

Liên kết tốc độ cao có thể cần **equalization**, training và retry để duy trì truyền dữ liệu tin cậy. Đây là một lý do tốc độ danh nghĩa chỉ đạt được khi cáp, bo mạch và thiết bị ở hai đầu đáp ứng yêu cầu điện.

## 8. Giao thức truyền dữ liệu: packet, frame và flow control

### 8.1. Từ byte đến đơn vị giao thức

Một liên kết vật lý chỉ cung cấp khả năng truyền tín hiệu. Hai đầu cần một **giao thức** để biết dữ liệu bắt đầu ở đâu, thuộc loại giao dịch nào, đích là ai và xử lý lỗi ra sao.

Tùy công nghệ, đơn vị truyền có thể gọi là:

- **Bit:** đơn vị thông tin nhị phân.
- **Symbol:** ký hiệu được mã hóa trên đường truyền, có thể biểu diễn một hoặc nhiều bit.
- **Flit (flow-control digit):** đơn vị dữ liệu nhỏ trong một số kiến trúc interconnect.
- **Packet:** đơn vị dữ liệu có header và payload theo giao thức.
- **Frame:** đơn vị dữ liệu ở một lớp liên kết, thường có ranh giới và thông tin kiểm tra lỗi.

Không phải mọi giao thức đều dùng đủ các khái niệm này hoặc có cấu trúc giống nhau. Ví dụ, PCIe dùng packet ở tầng giao dịch/liên kết, Ethernet dùng frame ở tầng liên kết dữ liệu.

### 8.2. Header và payload

Một packet thường chứa:

- **Header:** địa chỉ/định danh, loại yêu cầu, độ dài, thông tin điều khiển.
- **Payload:** dữ liệu hữu ích nếu loại packet có payload.
- **Trailer hoặc trường kiểm tra:** CRC hoặc thông tin kiểm tra lỗi tùy giao thức.

~~~text
Một đơn vị truyền khái quát
┌───────────────┬─────────────────────────┬───────────────┐
│ Header        │ Payload                 │ Check / Trailer│
│ đích, loại,   │ dữ liệu hữu ích         │ kiểm tra lỗi  │
│ độ dài, flags │                         │               │
└───────────────┴─────────────────────────┴───────────────┘
~~~

Header và trường điều khiển tạo overhead. Nếu payload quá nhỏ so với header, tỷ lệ dữ liệu hữu ích trên tổng dữ liệu truyền giảm. Một số giao thức hỗ trợ gom nhiều thao tác hoặc payload lớn để tận dụng link tốt hơn.

### 8.3. Flow control và backpressure

**Flow control (kiểm soát luồng)** ngăn bên gửi truyền dữ liệu nhanh hơn khả năng tiếp nhận của bên nhận hoặc buffer trung gian. Nếu buffer đầy mà bên gửi vẫn tiếp tục, dữ liệu có thể bị mất hoặc phải retry.

Các cách thường gặp:

- **Credit-based flow control:** bên gửi chỉ được truyền khi có đủ credit biểu thị chỗ trống ở phía nhận.
- **Ready/valid handshake:** giao dịch chỉ được chấp nhận khi bên gửi có dữ liệu hợp lệ và bên nhận sẵn sàng.
- **Pause/backpressure:** bên nhận hoặc thiết bị trung gian yêu cầu bên gửi tạm dừng hoặc giảm tốc.
- **Congestion control:** điều chỉnh tốc độ gửi khi mạng có dấu hiệu tắc nghẽn, thường ở tầng giao thức cao hơn.

Flow control và congestion control liên quan nhưng khác phạm vi. Flow control bảo vệ khả năng tiếp nhận của bên nhận hoặc một hop; congestion control điều chỉnh tải trên đường mạng có thể gồm nhiều hop.

## 9. Ví dụ thực tế về bus và liên kết điểm tới điểm

### 9.1. PCI Express (PCIe)

**PCI Express (PCIe)** là một interconnect nối tiếp tốc độ cao, dạng point-to-point, thường dùng để kết nối CPU/chipset với GPU, SSD NVMe, card mạng và thiết bị mở rộng.

Các khái niệm:

- **Root Complex:** phần logic kết nối CPU/bộ nhớ với hệ thống PCIe.
- **Endpoint:** thiết bị PCIe như GPU, NIC hoặc SSD.
- **Switch:** kết nối nhiều nhánh PCIe trong một topology.
- **Lane:** đơn vị truyền song công gồm đường truyền và nhận.
- **Link width:** số lane được ghép, ví dụ x1, x4, x8 hoặc x16.
- **Generation:** thế hệ quy định tốc độ truyền và các đặc tính giao thức/điện.

~~~text
                CPU / Root Complex
                 /       |       \
             PCIe x16  PCIe x4   PCIe x4
                /         |         \
              GPU       NVMe SSD    Switch
                                      /  \
                                  NIC    NVMe
~~~

Mỗi nhánh link có thể truyền độc lập, nhưng lưu lượng từ nhiều thiết bị vẫn có thể chia sẻ tài nguyên phía trên như uplink switch, root complex, bộ nhớ hoặc giới hạn CPU. Một SSD NVMe có link x4 không bảo đảm ứng dụng luôn đạt thông lượng tối đa nếu workload, filesystem, CPU hoặc thiết bị khác là nút thắt.

Băng thông PCIe phụ thuộc thế hệ, số lane, encoding và overhead. Công thức ước lượng payload tối đa trước overhead giao thức:

\[
BW \approx \frac{\text{GT/s mỗi lane} \times
\text{số lane} \times \text{hiệu suất encoding}}{8}
\]

Công thức cho kết quả byte/s theo đơn vị thập phân nếu tốc độ tính bằng gigatransfers/s và chia cho 8 bit/byte. Ví dụ PCIe 3.0 dùng 8 GT/s mỗi lane và mã hóa 128b/130b; link x4 có giới hạn thô sau encoding:

\[
\frac{8 \times 4 \times 128/130}{8}
\approx 3{,}94\ \text{GB/s mỗi chiều}
\]

Con số này chưa trừ overhead packet, flow control và các giới hạn thiết bị. Các thế hệ PCIe khác có tốc độ và cơ chế encoding khác nhau.

### 9.2. SATA

SATA là giao tiếp lưu trữ point-to-point phổ biến giữa host controller và thiết bị như HDD hoặc SSD SATA. Mỗi cổng SATA thường nối với một thiết bị qua một link riêng. SATA dùng truyền nối tiếp vi sai và giao thức AHCI thường gặp ở máy tính cá nhân.

Một SSD SATA có thể nhanh hơn HDD rất nhiều về truy cập ngẫu nhiên, nhưng thông lượng tuần tự bị giới hạn bởi giao tiếp SATA và overhead giao thức. SSD NVMe qua PCIe dùng một giao thức khác và có thể khai thác nhiều hàng đợi song song hơn.

### 9.3. USB và hub

USB thường dùng topology host-centric: host controller quản lý việc truyền, hub mở rộng số cổng và thiết bị được kết nối theo nhánh. Các thiết bị không đơn giản tự chiếm bus tùy ý; host điều phối các giao dịch theo phiên bản và loại truyền.

USB có nhiều loại transfer như control, bulk, interrupt và isochronous. Mỗi loại phục vụ mục đích khác nhau:

- Control: cấu hình và điều khiển thiết bị.
- Bulk: truyền lượng dữ liệu lớn, có kiểm soát lỗi nhưng không bảo đảm độ trễ cố định.
- Interrupt: dữ liệu nhỏ cần được host thăm dò theo lịch.
- Isochronous: ưu tiên thời gian và băng thông định trước cho luồng như âm thanh/video; thường không retry theo cách bulk vì dữ liệu trễ có thể mất giá trị.

Một hub hoặc cổng host có băng thông chia sẻ; cắm nhiều thiết bị tốc độ cao vào cùng nhánh có thể làm giảm thông lượng mỗi thiết bị.

### 9.4. Ethernet và switch mạng

Ethernet hiện đại thường dùng các liên kết điểm tới điểm giữa NIC và switch. Switch chuyển frame đến cổng phù hợp theo địa chỉ MAC. Nhiều cổng có thể hoạt động đồng thời, nhưng các thiết bị vẫn chia sẻ uplink, fabric nội bộ, buffer và băng thông đường ra.

Điều này giống nguyên lý point-to-point trong máy tính: liên kết riêng giảm tranh chấp trên từng nhánh, nhưng không loại bỏ nghẽn ở các tài nguyên dùng chung phía sau switch.

## 10. DMA, IOMMU và đường đi của dữ liệu I/O

### 10.1. DMA giảm công việc CPU

Nếu CPU tự đọc dữ liệu từ thiết bị theo từng byte hoặc từng từ, nó phải dành nhiều lệnh cho việc sao chép. Với DMA, thiết bị hoặc bộ điều khiển DMA có thể truyền khối dữ liệu trực tiếp giữa thiết bị và RAM theo descriptor đã được chuẩn bị.

~~~mermaid
sequenceDiagram
    participant CPU
    participant RAM
    participant DMA as DMA / Controller
    participant DEV as Thiết bị I/O
    CPU->>RAM: Chuẩn bị buffer và descriptor
    CPU->>DMA: Cấu hình địa chỉ, độ dài, hướng
    DMA->>DEV: Nhận dữ liệu / yêu cầu truyền
    DEV->>DMA: Dữ liệu
    DMA->>RAM: Ghi/đọc buffer bằng DMA
    DMA-->>CPU: Interrupt hoặc completion
    CPU->>RAM: Xử lý kết quả
~~~

Trong luồng gửi dữ liệu, hướng truyền có thể là RAM đến thiết bị; sơ đồ minh họa một chiều nhận dữ liệu để dễ theo dõi. DMA thường giảm số lần CPU phải sao chép, nhưng CPU vẫn thiết lập giao dịch, xử lý completion và quản lý buffer.

### 10.2. IOMMU

Thiết bị DMA cần địa chỉ để truy cập RAM. Nếu thiết bị có thể phát DMA đến bất kỳ địa chỉ vật lý nào, một thiết bị lỗi hoặc bị xâm nhập có thể ghi đè vùng nhớ nhạy cảm.

**IOMMU (Input-Output Memory Management Unit)** cung cấp cơ chế dịch và kiểm soát địa chỉ DMA. Hệ điều hành cấu hình miền truy cập để thiết bị chỉ được truy cập các vùng được phép. Cơ chế này tương tự vai trò MMU đối với CPU, nhưng áp dụng cho truy cập I/O từ thiết bị.

IOMMU hữu ích cho bảo vệ bộ nhớ, ảo hóa thiết bị và phân tách quyền DMA. Hiệu năng có thể chịu ảnh hưởng bởi bảng dịch, cache IOTLB và cách mapping buffer; hệ điều hành và driver cần phối hợp đúng.

### 10.3. Cache coherence và đồng bộ DMA

Trên hệ thống có cache CPU, dữ liệu trong RAM và bản sao trong cache có thể không tự động đồng nhất theo mọi kiến trúc. Nếu thiết bị DMA ghi vào RAM trong khi CPU còn giữ cache line cũ, CPU có thể đọc dữ liệu cũ nếu nền tảng/driver không thực hiện đồng bộ phù hợp.

Các hệ thống có thể dùng cache coherent DMA, cơ chế snoop hoặc yêu cầu driver thực hiện thao tác đồng bộ cache theo API của nền tảng. Không nên tự ý bỏ qua các API DMA mapping/sync của hệ điều hành.

Ví dụ khái quát:

- Trước khi thiết bị đọc buffer do CPU tạo, dữ liệu CPU ghi phải được nhìn thấy ở nơi thiết bị DMA truy cập.
- Sau khi thiết bị ghi vào buffer, CPU phải đảm bảo đọc được dữ liệu mới thay vì bản cache cũ.
- Buffer và descriptor cần tuân thủ yêu cầu căn chỉnh, địa chỉ DMA và vòng đời của driver.

## 11. Interconnect trong bộ xử lý đa lõi và SoC

### 11.1. Từ bus chia sẻ đến network-on-chip

Trong chip nhiều lõi, nếu mọi lõi, cache và bộ điều khiển cùng dùng một bus trung tâm, bus có thể trở thành điểm nghẽn khi số lõi tăng. Nhiều kiến trúc dùng mạng liên kết trên chip (**Network-on-Chip – NoC**) với topology như ring, mesh hoặc crossbar.

| Topology | Cách kết nối | Đặc điểm |
| --- | --- | --- |
| **Bus** | Nhiều nút dùng chung đường truyền | Đơn giản với số nút ít, dễ tranh chấp khi mở rộng |
| **Ring** | Mỗi nút nối với một hoặc hai nút lân cận thành vòng | Có thể mở rộng theo vòng, độ trễ phụ thuộc số hop và tải |
| **Mesh** | Nút nối với các nút lân cận theo lưới | Có đường định tuyến đa dạng, phù hợp nhiều lõi |
| **Crossbar** | Các đầu vào/đầu ra có thể kết nối qua ma trận chuyển mạch | Nhiều cặp giao tiếp đồng thời, nhưng chi phí phần cứng tăng nhanh theo số cổng |
| **Tree / hierarchical fabric** | Nút được tổ chức theo tầng | Dễ mở rộng theo cấu trúc, nhưng các nhánh trên có thể là điểm nghẽn |

Một mesh 2D khái quát:

~~~text
[Core 0] ── [Core 1] ── [Core 2]
   │           │           │
[Core 3] ── [Core 4] ── [Core 5]
   │           │           │
[Core 6] ── [Core 7] ── [Core 8]
~~~

Dữ liệu có thể phải đi qua nhiều hop. Router nội bộ chọn đường, buffer tạm và flow control bảo đảm dữ liệu đi qua fabric. Topology ảnh hưởng độ trễ, băng thông hai phân vùng, mức tiêu thụ năng lượng và khả năng mở rộng.

### 11.2. Cache coherence

Trong CPU đa lõi, mỗi lõi có thể giữ bản sao cache của cùng một cache line. Nếu lõi A ghi vào line đó, lõi B không được tiếp tục dùng một bản sao cũ như thể nó vẫn hợp lệ. **Cache coherence protocol** phối hợp các cache để duy trì quy tắc nhất quán ở cấp cache line.

Một giao thức như MESI mô tả trạng thái cache line (Modified, Exclusive, Shared, Invalid) và các chuyển trạng thái khi lõi đọc/ghi. Các thông điệp coherence được truyền qua interconnect; trong hệ thống bus cũ có thể dùng snooping, còn hệ thống lớn hơn có thể dùng directory-based protocol.

Cần phân biệt:

- **Cache coherence:** quy tắc nhất quán của một địa chỉ/cache line giữa các cache.
- **Memory consistency model:** quy tắc thứ tự mà các luồng/CPU được phép quan sát các thao tác đọc/ghi bộ nhớ.
- **Interconnect:** đường truyền mang dữ liệu và thông điệp phục vụ các cơ chế trên.

Coherence không có nghĩa mọi thao tác ghi đều lập tức được tất cả lõi nhìn thấy theo cùng một thứ tự tùy ý. Lập trình đa luồng vẫn cần atomic, memory barrier và đồng bộ theo mô hình bộ nhớ của nền tảng.

### 11.3. NUMA và liên kết giữa socket

Trong hệ thống nhiều socket, mỗi CPU có thể có bộ điều khiển bộ nhớ và vùng RAM gắn gần nó. Đây là kiến trúc **NUMA (Non-Uniform Memory Access)**: thời gian truy cập RAM phụ thuộc vị trí bộ nhớ so với CPU.

Một CPU truy cập RAM local thường có độ trễ thấp hơn truy cập RAM remote qua interconnect giữa socket. Nếu luồng chạy trên socket A nhưng liên tục truy cập dữ liệu nằm ở RAM gắn với socket B, hiệu năng có thể giảm.

Hệ điều hành và runtime có thể dùng NUMA placement, affinity và first-touch policy để đặt luồng và dữ liệu gần nhau. Khi phân tích hiệu năng, cần xem cả topology CPU, vị trí RAM và lưu lượng liên kết giữa socket, không chỉ tổng dung lượng RAM.

## 12. Phân tích nút thắt trên đường truyền

Một ứng dụng có thể chậm dù CPU còn rảnh. Hãy xem xét đường đi của dữ liệu và xác định tài nguyên nào đang giới hạn.

| Hiện tượng | Nguyên nhân có thể | Bằng chứng nên kiểm tra |
| --- | --- | --- |
| GPU không đạt thông lượng mong đợi | Link PCIe, copy host-device, batch quá nhỏ hoặc CPU chuẩn bị dữ liệu chậm | PCIe link width/speed, thời gian copy, mức sử dụng GPU |
| SSD NVMe không đạt tốc độ quảng cáo | Link bị hạ lane/thế hệ, nhiệt, queue depth thấp, workload ngẫu nhiên hoặc CPU/FS giới hạn | Link status, nhiệt độ, IOPS, latency, workload benchmark |
| Nhiều thiết bị USB chậm cùng lúc | Chia sẻ hub/cổng host hoặc băng thông upstream | Topology hub, loại USB, lưu lượng từng thiết bị |
| Mạng có throughput thấp | Uplink switch nghẽn, packet loss, MTU hoặc CPU/NIC giới hạn | Counter NIC, switch port, retransmission, queue/drop |
| Độ trễ I/O tăng mạnh khi tải cao | Queueing, arbitration, contention hoặc buffer đầy | Queue depth, p95/p99 latency, thời gian chờ |
| CPU đa socket giảm hiệu năng | Truy cập RAM remote hoặc lưu lượng interconnect lớn | NUMA placement, memory locality, socket traffic |

Một quy trình phân tích:

1. Xác định thao tác dữ liệu cụ thể và đường đi qua những thành phần nào.
2. Đo thông lượng hữu ích và độ trễ tại nhiều điểm, tránh chỉ nhìn thông số danh nghĩa.
3. Kiểm tra link width, link speed, topology, hàng đợi và trạng thái thiết bị.
4. Phân biệt compute-bound với bandwidth-bound và latency-bound.
5. Thay đổi một yếu tố có kiểm soát, đo lại trên cùng workload.

## 13. Bài tập tự kiểm tra

### Bài 1: tính băng thông bus

Một bus dữ liệu rộng 64 bit truyền một từ mỗi chu kỳ ở 50 MHz. Bỏ qua overhead, thông lượng dữ liệu lý thuyết là bao nhiêu MB/s?

**Gợi ý:**

\[
64 \times 50 \times 10^6
= 3{,}2 \times 10^9\ \text{bit/s}
\]

Chia 8 được 400 MB/s theo đơn vị thập phân.

### Bài 2: phân biệt bandwidth và latency

Một liên kết có băng thông cao nhưng một yêu cầu đọc 8 byte vẫn phải chờ lâu. Có thể do những yếu tố nào?

**Gợi ý:** Queueing, arbitration, propagation, processing, round trip và độ trễ cố định của thiết bị. Băng thông mô tả lượng dữ liệu tối đa mỗi giây; latency mô tả thời gian chờ cho một giao dịch.

### Bài 3: chọn topology

Một hệ thống có 8 thiết bị I/O cần hoạt động đồng thời. Vì sao nhiều liên kết point-to-point qua switch có thể phù hợp hơn một bus dùng chung?

**Gợi ý:** Nhiều nhánh link có thể truyền đồng thời, giảm tranh chấp trên cùng một môi trường. Tuy nhiên, uplink hoặc fabric của switch vẫn có thể nghẽn nếu nhiều luồng cùng đi qua.

### Bài 4: PCIe x4

Một link PCIe 3.0 x4 có 8 GT/s mỗi lane và encoding 128b/130b. Ước lượng băng thông sau encoding nhưng trước overhead giao thức.

**Gợi ý:**

\[
\frac{8 \times 4 \times 128/130}{8}
\approx 3{,}94\ \text{GB/s mỗi chiều}
\]

Không cộng hai chiều nếu đang báo băng thông theo từng chiều.

### Bài 5: DMA và cache

Thiết bị DMA vừa ghi dữ liệu mới vào RAM nhưng CPU đọc thấy dữ liệu cũ. Có thể thiếu bước nào?

**Gợi ý:** Có thể thiếu đồng bộ cache theo yêu cầu nền tảng/driver. Với DMA non-coherent, CPU phải invalidate/sync cache phù hợp trước khi đọc; với thiết bị đọc dữ liệu do CPU tạo, cần flush/sync trước khi giao buffer. Dùng API DMA của hệ điều hành.

### Bài 6: bus arbitration

Ba thiết bị A, B, C cùng yêu cầu bus. Nếu dùng fixed priority với A cao nhất và A liên tục có yêu cầu, chuyện gì có thể xảy ra với C?

**Gợi ý:** C có thể bị starvation vì luôn bị A và các thiết bị ưu tiên cao hơn chiếm quyền. Round-robin hoặc cơ chế aging có thể cải thiện tính công bằng.

### Bài 7: NUMA

Một luồng chạy trên socket 0 nhưng dữ liệu chủ yếu nằm ở RAM local của socket 1. Vì sao hiệu năng có thể thấp hơn?

**Gợi ý:** Truy cập remote phải đi qua interconnect giữa socket, có thể có độ trễ cao hơn và tiêu thụ băng thông liên kết. Cân nhắc đặt luồng và dữ liệu gần nhau.

## 14. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Bus** | Tập đường tín hiệu được nhiều thành phần dùng chung theo giao thức |
| **Address/Data/Control bus** | Đường địa chỉ / dữ liệu / điều khiển |
| **Arbitration** | Phân xử quyền sử dụng đường truyền dùng chung |
| **Initiator / Target** | Thành phần khởi tạo / nhận giao dịch |
| **Bus master** | Thành phần có quyền khởi tạo giao dịch trên bus theo kiến trúc |
| **DMA** | Truyền dữ liệu giữa thiết bị và bộ nhớ mà CPU không phải tự sao chép từng byte |
| **Bandwidth** | Khả năng truyền tối đa theo thời gian |
| **Throughput** | Lượng dữ liệu hữu ích thực tế truyền thành công |
| **Latency** | Thời gian phản hồi của một giao dịch |
| **Point-to-point link** | Liên kết giữa hai đầu |
| **Interconnect fabric** | Mạng liên kết/chuyển mạch kết nối nhiều thành phần |
| **Serial / parallel** | Truyền nối tiếp / truyền nhiều bit trên nhiều đường |
| **SerDes / lane** | Bộ chuyển đổi nối tiếp-song song / đơn vị lane của liên kết |
| **Full-duplex** | Truyền và nhận đồng thời |
| **Flow control** | Kiểm soát tốc độ gửi theo khả năng tiếp nhận |
| **Packet / frame / flit** | Các đơn vị dữ liệu theo những lớp giao thức khác nhau |
| **IOMMU** | Đơn vị dịch và kiểm soát địa chỉ truy cập bộ nhớ từ thiết bị I/O |
| **Cache coherence** | Cơ chế duy trì nhất quán dữ liệu giữa các cache |
| **NUMA** | Kiến trúc truy cập bộ nhớ không đồng nhất theo vị trí CPU |

Khi tìm hiểu một đường truyền trong máy tính, hãy đặt bốn câu hỏi: **ai gửi, ai nhận, hai bên chia sẻ đường truyền hay có link riêng, và giao thức xử lý tranh chấp/lỗi/điều khiển luồng ra sao?** Bus dùng chung giúp nhiều thành phần kết nối qua một môi trường chung nhưng phải phân xử; liên kết điểm tới điểm tạo đường riêng và có thể mở rộng thành fabric. Dù dùng topology nào, hiệu năng cuối cùng vẫn phụ thuộc băng thông, độ trễ, giao thức, bộ đệm, bộ điều khiển và cách phần mềm tạo ra yêu cầu I/O.
