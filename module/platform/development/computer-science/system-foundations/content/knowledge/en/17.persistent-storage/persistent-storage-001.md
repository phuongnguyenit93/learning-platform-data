# HDD, SSD và khác biệt về độ trễ, truy cập ngẫu nhiên, tuổi thọ

Khi mở một ứng dụng, khởi động hệ điều hành hoặc truy vấn một cơ sở dữ liệu, CPU không phải lúc nào cũng là thành phần quyết định tốc độ. Chương trình thường phải chờ dữ liệu được đọc từ thiết bị lưu trữ. Nếu dữ liệu nằm rải rác ở nhiều vị trí, thời gian định vị và lấy dữ liệu có thể quan trọng hơn tốc độ truyền tối đa ghi trên hộp sản phẩm.

Hai loại thiết bị lưu trữ phổ biến là **HDD (Hard Disk Drive)** và **SSD (Solid State Drive)**. HDD lưu dữ liệu trên các đĩa từ đang quay và dùng đầu đọc/ghi cơ học. SSD lưu dữ liệu trong bộ nhớ flash NAND, không có đĩa quay hay đầu đọc cơ học. Sự khác biệt về cấu tạo dẫn đến khác biệt lớn về độ trễ, hiệu năng truy cập ngẫu nhiên, cách ghi dữ liệu và đặc tính hao mòn.

Bài học đặt hai thiết bị trong bối cảnh hệ thống máy tính: dữ liệu được lưu bền vững trên thiết bị, hệ điều hành và hệ thống tệp tổ chức việc truy cập, còn CPU/RAM/cache quyết định phần nào dữ liệu cần đọc và khi nào phải chờ I/O. Hiểu đúng các chỉ số sẽ giúp chọn thiết bị theo workload và chẩn đoán vấn đề hiệu năng, độ tin cậy.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cấu tạo và cách đọc/ghi dữ liệu cơ bản của HDD và SSD.
- Phân biệt độ trễ, IOPS, thông lượng và thời gian phản hồi ở cấp ứng dụng.
- Giải thích vì sao truy cập ngẫu nhiên thường bất lợi cho HDD và vì sao SSD xử lý kiểu truy cập này tốt hơn.
- Mô tả cơ chế NAND, FTL, garbage collection, TRIM và write amplification ở SSD.
- Hiểu tuổi thọ thiết bị, TBW, DWPD và các yếu tố ảnh hưởng đến độ bền.
- Phân biệt SATA, NVMe, PCIe và M.2 để tránh nhầm giao tiếp với hình dạng thiết bị.
- Đề xuất cách đo, lựa chọn và vận hành HDD/SSD phù hợp với một workload cụ thể.

## 1. Lưu trữ bền vững nằm ở đâu trong hệ thống?

**Bộ nhớ lưu trữ bền vững** giữ dữ liệu qua các lần khởi động và khi mất nguồn trong điều kiện vận hành bình thường. HDD và SSD là thiết bị lưu trữ thứ cấp thường dùng để chứa hệ điều hành, ứng dụng, tài liệu, ảnh, video, cơ sở dữ liệu và bản sao lưu.

Có thể phân biệt ba lớp thường gặp:

| Lớp | Vai trò | Đặc điểm |
| --- | --- | --- |
| **Thanh ghi và cache CPU** | Giữ toán hạng, lệnh và dữ liệu CPU đang cần | Rất nhanh, dung lượng nhỏ, không phải nơi lưu tệp lâu dài |
| **RAM** | Giữ mã và dữ liệu tiến trình đang hoạt động | Truy cập nhanh hơn thiết bị lưu trữ, thường mất nội dung khi mất điện |
| **HDD/SSD** | Lưu dữ liệu và tệp lâu dài | Dung lượng lớn, dữ liệu tồn tại qua khởi động; truy cập thường chậm hơn RAM |

Một thao tác đọc tệp thường đi qua nhiều lớp: ứng dụng gọi API đọc, hệ điều hành kiểm tra cache trang (*page cache*), và nếu dữ liệu chưa có sẵn thì yêu cầu được chuyển xuống driver và thiết bị lưu trữ. Vì thế, không phải mỗi lần ứng dụng đọc tệp đều tạo một lần truy cập vật lý tới HDD/SSD.

```text
Ứng dụng
   │  read()/I/O API
   ▼
Hệ điều hành và hệ thống tệp
   │
   ├── Dữ liệu có trong page cache? ── Có ──> Trả dữ liệu từ RAM
   │
   └── Chưa có
          │
          ▼
       Driver / bộ điều khiển
          │
          ▼
       HDD hoặc SSD
          │
          ▼
       Dữ liệu được đưa vào RAM
          │
          ▼
       Ứng dụng tiếp tục
```

Đây là luồng khái quát. DMA, hàng đợi I/O, cache của thiết bị và các cơ chế bất đồng bộ có thể làm đường đi thực tế phức tạp hơn. Điểm quan trọng là **thời gian ứng dụng quan sát được không nhất thiết bằng thời gian thiết bị thực hiện một lệnh đọc**.

## 2. HDD hoạt động như thế nào?

### 2.1. Cấu tạo cơ học

HDD lưu dữ liệu bằng cách thay đổi trạng thái từ tính trên bề mặt các đĩa (*platters*). Các đĩa quay quanh một trục với tốc độ xác định, thường được biểu diễn bằng vòng/phút (RPM). Đầu đọc/ghi gắn trên cụm cần di chuyển đến vùng chứa dữ liệu.

Các thành phần chính:

- **Platter:** đĩa cứng có lớp vật liệu từ tính, nơi dữ liệu được ghi.
- **Spindle motor:** động cơ làm các đĩa quay.
- **Read/write head:** đầu đọc/ghi dữ liệu trên bề mặt đĩa.
- **Actuator arm:** cánh tay di chuyển đầu đọc đến vị trí cần truy cập.
- **Controller và cache:** điều khiển thiết bị, lập lịch lệnh và có thể đệm dữ liệu.

Dữ liệu được tổ chức thành các vùng từ tính, thường được hệ thống và firmware quản lý theo sector và địa chỉ khối logic (LBA). Ứng dụng thường không cần biết vị trí vật lý của sector; nó yêu cầu đọc/ghi một dải khối logic và bộ điều khiển HDD xử lý việc định vị bên trong.

### 2.2. Vì sao HDD có độ trễ truy cập ngẫu nhiên cao?

Để đọc một khối dữ liệu, HDD thường cần thực hiện các bước:

1. Di chuyển đầu đọc đến track/vùng chứa dữ liệu.
2. Chờ đĩa quay để sector cần đọc đi đến dưới đầu đọc.
3. Đọc dữ liệu khi đầu đọc đi qua vùng đó.
4. Truyền dữ liệu qua giao tiếp đến hệ thống.

Hai thành phần thời gian đáng chú ý:

- **Seek time:** thời gian di chuyển đầu đọc đến track mong muốn.
- **Rotational latency:** thời gian chờ sector cần đọc quay đến đúng vị trí dưới đầu đọc.

Nếu đĩa quay với tốc độ \(R\) vòng/phút, thời gian cho một vòng quay là \(60/R\) giây. Với giả định yêu cầu phân bố đều theo vị trí góc, thời gian chờ quay trung bình xấp xỉ nửa vòng:

\[
T_{\text{rotation, avg}} \approx \frac{60}{2R}\ \text{giây}
\]

Ví dụ với HDD 7.200 RPM:

\[
T_{\text{rotation, avg}} \approx \frac{60}{2 \times 7200}
= 0{,}00417\ \text{giây}
= 4{,}17\ \text{ms}
\]

Con số này chỉ là **thời gian chờ quay trung bình**, chưa tính seek, truyền dữ liệu, xếp hàng lệnh, firmware và thời gian xử lý ở hệ điều hành. Seek time thay đổi theo khoảng cách đầu đọc phải di chuyển và thiết kế thiết bị. Vì vậy, một yêu cầu đọc ngẫu nhiên nhỏ có thể tốn nhiều mili giây dù chỉ cần lấy vài kilobyte.

### 2.3. Truy cập tuần tự và ngẫu nhiên

- **Truy cập tuần tự (sequential):** các khối được đọc/ghi liên tiếp hoặc gần nhau. Khi đầu đọc đã đến đúng vùng, thiết bị có thể đọc nhiều dữ liệu liên tục mà không phải seek lại cho từng khối.
- **Truy cập ngẫu nhiên (random):** các yêu cầu nằm ở nhiều vị trí không liền kề. Đầu đọc phải di chuyển và chờ quay nhiều lần.

```text
Dữ liệu trên một vùng đĩa (minh họa theo thứ tự khối):

Tuần tự:    [01][02][03][04][05][06][07][08]
               └────── đọc tiếp liên tục ──────>

Ngẫu nhiên: [01][02][03][04][05][06][07][08]
              ↑           ↑     ↑        ↑
            yêu cầu 1   yêu cầu 2 ... yêu cầu 4
            (nhiều lần định vị cơ học)
```

Ví dụ:

- Phát một video dung lượng lớn thường đọc các vùng dữ liệu theo thứ tự, nên HDD có thể đạt thông lượng tuần tự tốt.
- Khởi động hệ điều hành hoặc mở nhiều ứng dụng có thể tạo nhiều yêu cầu đọc nhỏ ở các tệp khác nhau; HDD phải định vị liên tục và độ trễ tích lũy trở nên rõ rệt.
- Cơ sở dữ liệu có chỉ mục và truy vấn truy cập các trang nằm rải rác có thể tạo workload ngẫu nhiên, đặc biệt khi tập dữ liệu không nằm trong RAM.

HDD có cache, firmware có thể sắp xếp lại một số yêu cầu để giảm di chuyển đầu đọc, và workload thực tế có thể có tính cục bộ. Tuy nhiên, cơ chế cơ học vẫn tạo giới hạn đáng kể đối với truy cập ngẫu nhiên.

## 3. SSD hoạt động như thế nào?

### 3.1. Bộ nhớ flash NAND

SSD dùng các chip nhớ flash NAND để lưu bit trong các cell bán dẫn. Không có đĩa quay hoặc đầu đọc phải di chuyển, nên SSD tránh được seek time và rotational latency của HDD.

NAND thường được tổ chức theo các đơn vị:

- **Cell:** phần tử lưu trữ bit.
- **Page:** đơn vị thường dùng để đọc hoặc lập trình (ghi) dữ liệu.
- **Erase block:** nhóm nhiều page, là đơn vị xóa.
- **Die, plane, channel:** các cấu phần bên trong giúp bộ điều khiển truy cập nhiều vùng nhớ song song.

Kích thước page và erase block tùy thế hệ NAND và nhà sản xuất. Một đặc tính quan trọng là **NAND không ghi đè tùy ý lên page đã chứa dữ liệu như RAM**. Việc lập trình page và xóa block có quy tắc riêng; xóa thường phải thực hiện ở đơn vị block gồm nhiều page.

### 3.2. Vì sao cần FTL?

Ứng dụng và hệ điều hành thường yêu cầu đọc/ghi theo địa chỉ khối logic (LBA), như thể thiết bị là một dải khối có thể ghi đè. Nhưng NAND có đặc tính ghi/xóa khác. SSD cần một lớp chuyển đổi gọi là **Flash Translation Layer (FTL)** để ánh xạ địa chỉ logic sang vị trí vật lý trên NAND.

FTL và bộ điều khiển SSD thực hiện nhiều công việc:

- Theo dõi bảng ánh xạ giữa LBA và page vật lý.
- Ghi dữ liệu mới vào các page trống.
- Đánh dấu bản dữ liệu cũ là không còn hợp lệ khi LBA được cập nhật.
- Thu gom dữ liệu còn hợp lệ và xóa block để tái sử dụng.
- Phân phối hoạt động ghi/xóa giữa các block nhằm giảm hao mòn cục bộ (*wear leveling*).
- Quản lý lỗi cell, dự phòng và sửa lỗi bằng ECC.

Một lần cập nhật dữ liệu logic có thể khiến SSD ghi dữ liệu vào page khác rồi cập nhật bảng ánh xạ. Page cũ trở thành dữ liệu không hợp lệ nhưng chưa thể xóa riêng lẻ; nó chỉ được giải phóng khi block chứa nó được xử lý theo chu trình xóa.

### 3.3. Garbage collection và TRIM

**Garbage collection (GC)** là quá trình SSD thu gom các block có cả page hợp lệ và page không còn cần thiết. Bộ điều khiển có thể:

1. Chọn block có dữ liệu không hợp lệ.
2. Chép các page còn hợp lệ sang block khác.
3. Xóa block cũ để có thêm page trống cho các lần ghi sau.

GC cần tài nguyên nội bộ và có thể làm tăng độ trễ ghi trong một số thời điểm, nhất là khi thiết bị gần đầy hoặc phải xử lý nhiều dữ liệu còn hợp lệ.

**TRIM** là lệnh/thông tin từ hệ điều hành cho thiết bị biết các khối logic nào đã được giải phóng, chẳng hạn sau khi xóa tệp. SSD có thể dùng thông tin này để biết dữ liệu ở các LBA đó không còn cần giữ, hỗ trợ GC và quản lý không gian trống hiệu quả hơn.

TRIM không đồng nghĩa với việc mọi bit dữ liệu bị xóa tức thời ngay khi người dùng xóa tệp. Hệ thống tệp, bộ điều khiển, firmware và cơ chế bảo mật xóa dữ liệu có quy tắc riêng. Nếu cần xóa an toàn dữ liệu nhạy cảm, phải dùng phương pháp được hỗ trợ và xác minh theo loại thiết bị.

### 3.4. Wear leveling và write amplification

NAND có số chu kỳ lập trình/xóa hữu hạn. Nếu một nhóm block bị ghi/xóa liên tục trong khi các block khác ít dùng, chúng sẽ hao mòn không đồng đều. **Wear leveling** phân phối hoạt động ghi/xóa để tận dụng tuổi thọ tổng thể của NAND tốt hơn.

Một khái niệm khác là **write amplification (WA)** – hệ số khuếch đại ghi. Nó mô tả tỷ lệ dữ liệu thực sự ghi xuống NAND so với lượng dữ liệu host yêu cầu ghi:

\[
WA = \frac{\text{Số byte ghi xuống NAND}}{\text{Số byte host yêu cầu ghi}}
\]

Ví dụ, ứng dụng ghi 10 GB dữ liệu, nhưng do di chuyển các page hợp lệ và GC, SSD phải lập trình tổng cộng 15 GB xuống NAND. Khi đó WA xấp xỉ 1,5. Đây là ví dụ minh họa; WA thay đổi theo mức đầy, loại workload, over-provisioning, firmware và cách đo.

Ghi tuần tự theo lô lớn thường thuận lợi hơn một số kiểu ghi nhỏ, rời rạc và đồng bộ liên tục. Nhưng không thể suy ra WA chỉ từ tên workload; bộ điều khiển và cách ứng dụng ghi cũng ảnh hưởng.

## 4. Độ trễ, IOPS và thông lượng: đọc đúng chỉ số hiệu năng

Một thiết bị lưu trữ không thể được đánh giá chỉ bằng một con số “tốc độ”. Ba chỉ số thường dùng trả lời các câu hỏi khác nhau.

### 4.1. Độ trễ (latency)

**Độ trễ** là thời gian từ lúc một yêu cầu I/O được phát ra đến lúc có phản hồi theo mốc đo đã chọn. Độ trễ thường tính bằng microsecond (µs) hoặc millisecond (ms).

- 1 ms = 1.000 µs.
- 1 giây = 1.000 ms = 1.000.000 µs.

Với workload tương tác, độ trễ ảnh hưởng trực tiếp cảm nhận người dùng. Cần quan sát không chỉ trung bình mà cả các phân vị:

- **p50:** 50% yêu cầu hoàn tất trong khoảng thời gian không vượt quá giá trị này.
- **p95:** 95% yêu cầu hoàn tất không vượt quá giá trị này.
- **p99:** 99% yêu cầu hoàn tất không vượt quá giá trị này.

Nếu p50 thấp nhưng p99 rất cao, đa số yêu cầu nhanh nhưng một phần nhỏ bị chậm đáng kể. GC, hàng đợi, tải nền hoặc lỗi có thể góp phần tạo các đuôi độ trễ cao.

Độ trễ đo tại thiết bị có thể khác độ trễ đo tại ứng dụng. Ứng dụng còn chịu chi phí gọi hệ thống, lập lịch CPU, khóa, page cache, xử lý dữ liệu và chờ các yêu cầu khác.

### 4.2. IOPS

**IOPS (Input/Output Operations Per Second)** là số thao tác đọc/ghi I/O hoàn tất trong một giây. IOPS phụ thuộc vào kích thước khối, tỷ lệ đọc/ghi, mức song song, độ sâu hàng đợi và điều kiện đo.

Ví dụ:

- 100.000 IOPS với khối 4 KiB tương ứng lượng dữ liệu lý thuyết khoảng 390,6 MiB/s nếu mọi thao tác đều chuyển đủ 4 KiB.
- Cùng 100.000 IOPS nhưng với khối 64 KiB sẽ tương ứng lượng dữ liệu lớn hơn nhiều, nếu thiết bị và workload duy trì được tốc độ đó.

Vì vậy, con số IOPS không có ý nghĩa đầy đủ nếu thiếu kích thước khối và loại workload. Một thiết bị có IOPS cao ở thao tác đọc ngẫu nhiên nhỏ không nhất thiết có thông lượng cao nhất khi ghi tuần tự khối lớn.

### 4.3. Thông lượng (throughput)

**Thông lượng** là lượng dữ liệu truyền được trong một đơn vị thời gian, thường dùng MB/s hoặc GB/s. Thông lượng quan trọng với sao chép tệp lớn, dựng video, sao lưu và xử lý luồng dữ liệu.

Khi một yêu cầu gồm nhiều khối liền kề, chi phí định vị được phân bổ trên lượng dữ liệu lớn hơn. Đây là lý do HDD có thể đạt thông lượng tuần tự hàng trăm MB/s dù độ trễ truy cập ngẫu nhiên vẫn ở mức mili giây.

### 4.4. Độ sâu hàng đợi và mức song song

**Queue depth (QD)** là số yêu cầu I/O đang chờ hoặc đang được xử lý trong hệ thống tại một thời điểm theo cách định nghĩa của phép đo. Thiết bị có thể khai thác nhiều yêu cầu đồng thời để tăng thông lượng.

- QD thấp thường gần với hành vi một ứng dụng gửi từng yêu cầu rồi chờ phản hồi.
- QD cao có thể giúp SSD tận dụng nhiều channel/die và hàng đợi điều khiển, nhưng cũng có thể làm tăng độ trễ do phải chờ.
- HDD có thể sắp xếp một số yêu cầu để giảm chuyển động đầu đọc, nhưng yêu cầu ngẫu nhiên vẫn bị giới hạn bởi cơ học.

Một hệ thống có IOPS cao ở QD 32 chưa chắc phản hồi tốt cho ứng dụng chỉ gửi một yêu cầu tại một thời điểm. Luôn đối chiếu phép đo với mức song song thật của ứng dụng.

### 4.5. So sánh định tính HDD và SSD

| Chỉ số/đặc điểm | HDD | SSD |
| --- | --- | --- |
| **Độ trễ ngẫu nhiên** | Thường ở mức mili giây do seek và chờ quay | Thường thấp hơn nhiều, thường ở mức microsecond đến dưới millisecond tùy thiết bị và workload |
| **IOPS ngẫu nhiên** | Thấp hơn, bị giới hạn bởi cơ cấu cơ học | Cao hơn đáng kể nhờ không có chuyển động cơ học và khả năng song song |
| **Thông lượng tuần tự** | Có thể tốt, phù hợp luồng dữ liệu lớn | Thường cao; phụ thuộc NAND, controller, giao tiếp và trạng thái thiết bị |
| **Độ trễ p99** | Có thể tăng khi đầu đọc phải di chuyển nhiều hoặc hàng đợi dài | Có thể tăng do GC, ghi kéo dài, nhiệt, hàng đợi hoặc tải nền |
| **Tiếng ồn/rung** | Có chuyển động cơ học, có thể phát tiếng và rung | Không có đĩa quay, vận hành yên tĩnh hơn |
| **Chịu va đập khi đang hoạt động** | Nhạy với va đập cơ học | Không có cụm đầu đọc/đĩa quay, nhưng vẫn có thể hỏng do sốc điện, nhiệt hoặc lỗi linh kiện |
| **Ghi dữ liệu** | Ghi từ tính, có thể ghi lại vùng theo cơ chế của thiết bị | NAND phải tuân theo quy tắc lập trình page/xóa block; controller quản lý FTL và hao mòn |
| **Dung lượng/chi phí** | Thường có lợi thế chi phí trên mỗi TB ở dung lượng lớn | Thường đắt hơn trên mỗi TB, đổi lại độ trễ và IOPS tốt hơn |
| **Đặc tính hao mòn** | Có bộ phận cơ học và các cơ chế hao mòn/tuổi thọ riêng | NAND có giới hạn chu kỳ ghi/xóa; controller quản lý wear leveling và dự phòng |

Các mô tả trên là xu hướng chung, không phải cam kết cho mọi model. HDD enterprise, HDD dung lượng cao, SSD SATA giá rẻ và SSD NVMe hiệu năng cao có thông số rất khác nhau.

## 5. Vì sao SSD thường nhanh hơn trong truy cập ngẫu nhiên?

Hãy so sánh một yêu cầu đọc 4 KiB ở một vị trí ngẫu nhiên.

**Với HDD:**

1. Đầu đọc có thể phải di chuyển tới track khác.
2. Đĩa có thể phải quay thêm một phần vòng để sector nằm dưới đầu đọc.
3. Sau đó mới đọc khối dữ liệu và truyền về hệ thống.

Thời gian seek và rotational latency có thể lớn hơn nhiều thời gian truyền 4 KiB. Nếu có hàng trăm yêu cầu nhỏ ở các vị trí rải rác, chi phí định vị lặp lại chi phối tổng thời gian.

**Với SSD:**

1. Controller nhận LBA và tra bảng ánh xạ FTL.
2. NAND được truy cập theo page; controller có thể phân phối yêu cầu qua nhiều die/channel.
3. Dữ liệu được đọc và chuyển qua giao tiếp đến hệ thống.

SSD vẫn có độ trễ đọc NAND, xử lý controller, ECC, hàng đợi và truyền dữ liệu; nó không phải RAM. Nhưng không có bước seek cơ học hoặc chờ đĩa quay, nên truy cập ngẫu nhiên thường nhanh hơn rõ rệt.

Điều này đặc biệt hữu ích với:

- Khởi động hệ điều hành và tải thư viện ứng dụng.
- Cơ sở dữ liệu đọc nhiều trang nhỏ theo chỉ mục.
- Máy ảo có nhiều thao tác đọc/ghi ngẫu nhiên.
- Môi trường phát triển có nhiều tệp nhỏ và thao tác metadata.
- Hệ thống có nhiều tiến trình cùng tạo yêu cầu I/O.

Nếu dữ liệu đã nằm trong RAM/page cache, khác biệt giữa HDD và SSD có thể không xuất hiện ở thao tác đọc đó. Vì vậy, nâng cấp SSD có thể cải thiện mạnh thời gian khởi động và mở ứng dụng nhưng không nhất thiết tăng tốc phép tính thuần túy đang nằm hoàn toàn trong CPU/RAM.

## 6. Tuổi thọ và độ bền của HDD/SSD

### 6.1. HDD: hao mòn cơ học và môi trường

HDD có động cơ quay, ổ trục, cụm đầu đọc và các thành phần cơ học chính xác. Các yếu tố ảnh hưởng tuổi thọ gồm:

- Thời gian hoạt động, số lần khởi động/dừng và chu kỳ tải/nhả đầu đọc.
- Rung, va đập, nhiệt độ và điều kiện nguồn điện.
- Lỗi bề mặt từ tính, lỗi cơ khí hoặc điện tử.
- Chất lượng sản xuất, tuổi thiết bị và điều kiện vận hành.

Không có một số giờ hoạt động chung bảo đảm HDD sẽ hỏng. Hai ổ cùng model, cùng thời gian chạy có thể có tình trạng khác nhau. Số giờ chạy, số lần khởi động và các chỉ số SMART là dữ liệu giám sát hữu ích, nhưng không dự đoán chính xác ngày thiết bị hỏng.

### 6.2. SSD: giới hạn ghi/xóa của NAND

Mỗi cell NAND chỉ chịu được một số chu kỳ lập trình/xóa nhất định trước khi khả năng lưu giữ và phân biệt trạng thái điện tích suy giảm. Controller dùng ECC, block dự phòng và wear leveling để duy trì hoạt động trong giới hạn thiết kế.

Một số kiểu NAND thường gặp:

| Loại cell | Số bit lưu mỗi cell | Xu hướng tổng quát |
| --- | ---: | --- |
| **SLC** | 1 | Ít mức điện áp cần phân biệt, thường có độ bền và hiệu năng ghi tốt hơn, chi phí trên bit cao |
| **MLC** | 2 | Mật độ cao hơn SLC, đặc tính tùy thế hệ và sản phẩm |
| **TLC** | 3 | Mật độ cao, phổ biến trong SSD tiêu dùng và doanh nghiệp |
| **QLC** | 4 | Mật độ cao hơn TLC, thường có giới hạn ghi thấp hơn và cần quản lý hiệu năng ghi cẩn thận hơn |

Đây là xu hướng theo số mức trạng thái cần phân biệt, không phải thứ hạng tuyệt đối cho mọi sản phẩm. Controller, loại NAND, quy trình sản xuất, ECC, dung lượng dự phòng và workload ảnh hưởng lớn đến kết quả cuối.

SSD TLC/QLC có thể dùng một phần NAND hoạt động như **SLC cache** để tăng tốc ghi ngắn hạn. Khi ghi liên tục vượt vùng cache hoặc thiết bị cần chuyển dữ liệu về cách lưu trữ mật độ cao, tốc độ ghi có thể giảm. Do đó, tốc độ ghi burst trong quảng cáo không nhất thiết là tốc độ ghi bền vững khi ghi hàng trăm GB.

### 6.3. TBW và DWPD

Nhà sản xuất SSD thường công bố chỉ số liên quan đến lượng dữ liệu ghi được trong thời hạn bảo hành:

- **TBW (Terabytes Written):** tổng lượng dữ liệu host ghi mà thiết bị được đánh giá/bảo hành theo điều kiện công bố.
- **DWPD (Drive Writes Per Day):** số lần ghi tương đương toàn bộ dung lượng ổ mỗi ngày trong thời hạn quy định.

Ví dụ, SSD dung lượng 1 TB có thông số 0,3 DWPD trong 5 năm:

\[
TBW \approx 1\ TB \times 0{,}3 \times 365 \times 5
= 547{,}5\ TB
\]

Đây là phép tính quy đổi minh họa; thông số bảo hành thực tế của nhà sản xuất có thể làm tròn hoặc quy định theo cách riêng. Cần đọc điều khoản và định nghĩa dung lượng TB/TiB của hãng.

Nếu một ổ 1 TB có TBW 600 TB, điều đó không có nghĩa ổ chắc chắn hỏng đúng khi ghi đến 600 TB, hoặc chắc chắn an toàn trước ngưỡng đó trong mọi điều kiện. TBW là **chỉ số định mức/bảo hành theo điều kiện công bố**, không phải đồng hồ đếm chính xác thời điểm hỏng. SSD cũng có thể hỏng controller, firmware hoặc linh kiện khác trước khi đạt mức ghi định mức.

Để ước lượng mức ghi thực tế:

\[
\text{DWPD ước tính} =
\frac{\text{TB host ghi mỗi ngày}}{\text{Dung lượng SSD}}
\]

Ví dụ, ghi 100 GB/ngày lên ổ 1 TB tương đương khoảng 0,1 DWPD theo cách tính thập phân. Nên dùng số liệu host writes từ công cụ giám sát thiết bị nếu có, và so sánh với thông số của đúng model.

### 6.4. Những gì SMART có thể và không thể cho biết

HDD và SSD thường cung cấp thông tin sức khỏe qua **SMART** (Self-Monitoring, Analysis and Reporting Technology) hoặc log quản lý tương ứng. Một số thông tin có thể có:

- Nhiệt độ và thời gian hoạt động.
- Số sector được remap hoặc lỗi không sửa được (tùy thiết bị).
- Số lần bật nguồn và thời gian chạy.
- Với SSD: lượng dữ liệu đã ghi, phần trăm tuổi thọ ước tính đã sử dụng, số lỗi media, số lần tắt nguồn không an toàn.

Tên thuộc tính, đơn vị và cách diễn giải khác nhau theo nhà sản xuất. Không nên so sánh trực tiếp mọi con số SMART giữa các hãng hoặc kết luận thiết bị chắc chắn tốt chỉ vì trạng thái tổng quát báo “OK”. Theo dõi xu hướng và cảnh báo lỗi quan trọng hơn một lần đọc đơn lẻ.

### 6.5. SSD có bền hơn HDD không?

Câu trả lời phụ thuộc cách định nghĩa “bền”:

- SSD không có đầu đọc và đĩa quay nên tránh được một số rủi ro cơ học, đặc biệt trong thiết bị di động.
- SSD có giới hạn hao mòn NAND và các rủi ro từ controller, firmware, nhiệt, nguồn điện.
- HDD không có giới hạn chu kỳ ghi/xóa NAND nhưng có các bộ phận cơ học có thể hao mòn hoặc hỏng.
- Cả hai đều có thể hỏng đột ngột, lỗi dữ liệu hoặc không thể truy cập.

Ngoài ra, khả năng lưu giữ dữ liệu khi không cấp điện trong thời gian dài là vấn đề riêng với độ bền ghi. Đặc tính retention của NAND phụ thuộc loại cell, mức hao mòn, nhiệt độ và điều kiện lưu trữ. Không nên dùng SSD đã cũ như phương tiện duy nhất để cất dữ liệu quan trọng trong thời gian dài mà không kiểm tra và sao lưu.

**Kết luận thực tế:** chọn thiết bị theo workload, điều kiện môi trường và chính sách dự phòng; không xem HDD hoặc SSD là thiết bị không thể hỏng.

## 7. Giao tiếp và hình dạng: SATA, NVMe, PCIe, M.2

Các thuật ngữ này thường bị nhầm lẫn:

| Thuật ngữ | Bản chất | Ví dụ |
| --- | --- | --- |
| **SATA** | Giao tiếp lưu trữ, thường đi cùng giao thức AHCI trong máy tính cá nhân | HDD SATA, SSD SATA 2,5 inch |
| **NVMe** | Giao thức truy cập lưu trữ thiết kế cho bộ nhớ không bay hơi, dùng hàng đợi và cơ chế phù hợp với SSD | SSD NVMe |
| **PCIe** | Liên kết tốc độ cao kết nối thiết bị với hệ thống | SSD NVMe dùng PCIe x4 |
| **M.2** | Chuẩn kích thước/đầu nối và bố trí module | Module M.2 có thể là SATA hoặc PCIe/NVMe tùy thiết kế |

Một SSD M.2 không mặc nhiên là NVMe. Có SSD M.2 dùng SATA; cần xem thông số của mainboard và ổ để biết khe hỗ trợ loại nào. Tương tự, NVMe là giao thức, còn PCIe là liên kết truyền tải phổ biến cho NVMe. Không nên gọi mọi SSD M.2 là “SSD PCIe” nếu chưa kiểm tra model.

SATA SSD vẫn có thể cải thiện rất nhiều so với HDD trong truy cập ngẫu nhiên. SSD NVMe thường có băng thông và khả năng xử lý nhiều yêu cầu song song cao hơn, nhưng lợi ích thực tế còn tùy workload và giới hạn CPU, phần mềm, nhiệt độ, dung lượng trống.

## 8. Chọn HDD hay SSD theo workload

Không có một lựa chọn tốt nhất cho mọi tình huống. Cần bắt đầu từ loại truy cập và mục tiêu vận hành.

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Hệ điều hành, ứng dụng, môi trường phát triển | SSD | Nhiều lần đọc ngẫu nhiên nhỏ; độ trễ thấp cải thiện phản hồi |
| Cơ sở dữ liệu có nhiều truy vấn ngẫu nhiên | SSD, cân nhắc loại có độ bền và độ trễ phù hợp | IOPS và độ trễ ảnh hưởng thời gian phản hồi; cần kiểm tra write endurance |
| Video, ảnh hoặc dữ liệu lớn đọc tuần tự, dung lượng lớn | HDD hoặc SSD tùy yêu cầu | HDD có thể tiết kiệm chi phí/TB; SSD hữu ích nếu cần thông lượng/độ trễ cao |
| Lưu trữ lạnh hoặc thư viện dữ liệu lớn có truy cập thưa | HDD có thể phù hợp, kết hợp nhiều bản sao | Chi phí/TB thường thấp; cần quản lý môi trường và kiểm tra khả năng đọc |
| Máy tính xách tay thường xuyên di chuyển | SSD | Không có cụm đĩa quay/đầu đọc cơ học |
| Nhật ký ghi liên tục, cơ sở dữ liệu giao dịch | SSD có endurance phù hợp hoặc hệ lưu trữ chuyên dụng | Cần tính lượng ghi, p99 latency, bảo vệ mất điện và bảo hành |
| Máy chủ ảo hóa với nhiều máy ảo cùng truy cập | SSD/NVMe thường có lợi | Nhiều luồng I/O ngẫu nhiên đồng thời; phải xét queue depth, QoS và độ trễ đuôi |

Ví dụ chọn thiết bị cho hai tình huống:

**Tình huống A – máy cá nhân khởi động chậm**

Máy dùng HDD, CPU không quá bận nhưng thời gian mở ứng dụng lâu. Hệ điều hành thường đọc nhiều tệp nhỏ và metadata. Chuyển hệ điều hành và ứng dụng sang SSD có thể giảm thời gian chờ định vị ngẫu nhiên. Nếu RAM thiếu khiến máy phải swap nhiều, nâng cấp SSD có thể giảm mức độ khó chịu so với HDD, nhưng xử lý gốc vẫn có thể là thiếu RAM.

**Tình huống B – máy chủ lưu trữ video**

Máy chủ chủ yếu lưu tệp lớn, dung lượng hàng chục TB, nhiều yêu cầu đọc tuần tự. HDD có thể đạt mục tiêu chi phí và thông lượng tổng thể nếu thiết kế đủ số ổ, mạng và cache phù hợp. SSD có thể dùng cho metadata, index hoặc dữ liệu cần độ trễ thấp. Cần xem số người dùng đồng thời và yêu cầu độ sẵn sàng trước khi quyết định.

## 9. Đo hiệu năng lưu trữ một cách công bằng

Một kết quả benchmark chỉ có ý nghĩa khi mô tả rõ cách đo. Trước khi so sánh, cần ghi lại:

1. **Loại thao tác:** đọc, ghi, hay hỗn hợp; tuần tự hay ngẫu nhiên.
2. **Kích thước khối:** 4 KiB, 16 KiB, 128 KiB hay kích thước khác.
3. **Mức song song:** số luồng và queue depth.
4. **Thời lượng và dung lượng dữ liệu:** test ngắn có thể chỉ đo cache; test dài có thể chạm giới hạn ghi bền vững và GC.
5. **Trạng thái thiết bị:** mức đầy, nhiệt độ, TRIM, cache, tải nền và thời gian nghỉ trước đo.
6. **Mốc thời gian:** đo ở ứng dụng, hệ điều hành hay thiết bị.
7. **Phân phối độ trễ:** báo p50/p95/p99 cùng IOPS và thông lượng khi phù hợp.

### 9.1. Các phép đo nên tách riêng

| Bài đo | Mục tiêu | Chỉ số cần quan sát |
| --- | --- | --- |
| Đọc tuần tự khối lớn | Sao chép tệp lớn, phát luồng dữ liệu | MB/s hoặc GB/s |
| Ghi tuần tự dài | Ghi video, sao lưu, ingest dữ liệu | Tốc độ ổn định theo thời gian, p95/p99, nhiệt |
| Đọc ngẫu nhiên 4 KiB | Tải nhiều trang nhỏ, metadata, một số workload DB | IOPS và latency |
| Ghi ngẫu nhiên 4 KiB | Nhật ký, cập nhật trang dữ liệu | IOPS, latency, độ bền ghi |
| Hỗn hợp đọc/ghi | Workload gần thực tế của máy chủ | Thông lượng, latency theo phân vị, độ ổn định |

Một số SSD có tốc độ ghi rất cao trong thời gian ngắn nhờ cache. Khi cache đầy, tốc độ có thể giảm về mức ghi trực tiếp vào NAND. Vì thế, benchmark kéo dài thường hữu ích hơn nếu workload thật ghi liên tục.

### 9.2. Tránh các kết luận sai từ benchmark

- Không so IOPS đọc 4 KiB ở QD 1 của ổ A với IOPS đọc 4 KiB ở QD 32 của ổ B rồi kết luận ổ nào nhanh hơn cho ứng dụng.
- Không so tốc độ burst của SSD mới với tốc độ ghi bền vững của thiết bị đã đầy và đang chịu GC.
- Không đo khi page cache đang giữ toàn bộ dữ liệu rồi cho rằng đó là tốc độ thiết bị.
- Không chạy benchmark ghi phá hủy trực tiếp trên thiết bị chứa dữ liệu quan trọng.
- Không coi thông lượng tuần tự tối đa là đại diện cho độ trễ truy cập ngẫu nhiên.

Trong Linux, công cụ như `fio` có thể tạo workload I/O có kiểm soát; `iostat` hỗ trợ quan sát hoạt động thiết bị; `smartctl` và công cụ của nhà sản xuất có thể đọc sức khỏe thiết bị. Trên Windows có Performance Monitor và công cụ quản lý/giám sát của hãng. Cần đọc hướng dẫn công cụ và dùng tệp thử nghiệm riêng; tham số benchmark ghi có thể làm thay đổi dữ liệu đích.

## 10. Vận hành và bảo vệ dữ liệu

Hiệu năng cao không thay thế được độ tin cậy. Một hệ thống lưu trữ tốt cần kết hợp thiết bị phù hợp, giám sát, sao lưu và quy trình phục hồi.

### 10.1. Để lại không gian trống và theo dõi tải ghi

SSD gần đầy có thể ít page trống để ghi mới, khiến GC phải di chuyển nhiều dữ liệu hợp lệ hơn. Một phần dung lượng dự phòng (*over-provisioning*) giúp controller có không gian quản lý, nhưng mức tối ưu tùy workload và sản phẩm. Không có một tỷ lệ trống đúng cho mọi SSD; hãy theo khuyến nghị của nhà sản xuất và theo dõi hiệu năng khi thiết bị đầy.

Nếu workload ghi rất lớn, nên ước lượng lượng dữ liệu host ghi mỗi ngày, so sánh DWPD/TBW và chọn ổ có endurance phù hợp. Không nên tối ưu bằng cách bỏ qua nhu cầu bảo vệ dữ liệu hoặc dùng ổ tiêu dùng cho tải ghi vượt xa thiết kế mà không đánh giá.

### 10.2. Nhiệt độ, nguồn điện và mất điện

SSD NVMe hiệu năng cao có thể giảm tốc khi nóng (*thermal throttling*). HDD cũng cần hoạt động trong dải nhiệt độ phù hợp. Hệ thống cần thông gió và nguồn điện ổn định.

Với thiết bị/ứng dụng yêu cầu bảo vệ dữ liệu khi mất điện, cần xem thiết bị có **power-loss protection (PLP)** hay không và hệ thống có thực hiện flush đúng cách không. Một SSD có cache ghi volatile mà không có bảo vệ phù hợp có thể mất dữ liệu đang chờ ghi khi nguồn bị cắt. PLP, firmware, controller và thiết kế hệ thống cùng quyết định khả năng bảo vệ.

### 10.3. Flush, fsync và tính bền vững của thao tác ghi

Ứng dụng có thể gọi `write` nhưng dữ liệu vẫn đang ở cache của hệ điều hành hoặc thiết bị. Nếu nghiệp vụ cần dữ liệu đã được đẩy xuống tầng lưu trữ bền vững, ứng dụng/hệ thống tệp cần dùng cơ chế đồng bộ phù hợp như `fsync` trên nền tảng Unix hoặc API tương ứng, đồng thời thiết bị phải thực hiện đúng cam kết flush.

Điều này đặc biệt quan trọng với cơ sở dữ liệu và nhật ký giao dịch. “Hàm ghi trả về thành công” không phải lúc nào cũng đồng nghĩa dữ liệu đã tồn tại an toàn trên vật liệu lưu trữ sau một sự cố nguồn điện. Cần hiểu semantics của API, cache thiết bị, bộ điều khiển và cấu hình hệ thống.

### 10.4. RAID không thay thế backup

RAID có thể tăng khả năng chịu lỗi ổ đĩa hoặc cải thiện thông lượng tùy cấu hình, nhưng không bảo vệ khỏi mọi tình huống như xóa nhầm, mã độc mã hóa dữ liệu, lỗi ứng dụng, cháy nổ hoặc mất toàn bộ máy chủ. **Backup** cần có bản sao độc lập và quy trình kiểm tra khôi phục.

Một nguyên tắc thường dùng là 3-2-1: giữ ít nhất ba bản sao dữ liệu, trên hai loại phương tiện hoặc hệ thống khác nhau, trong đó có một bản sao ở địa điểm khác. Cách triển khai phải phù hợp mức quan trọng và chi phí của dữ liệu. Backup chỉ có giá trị khi kiểm tra được rằng có thể khôi phục.

## 11. Tình huống phân tích

### Tình huống 1: SSD có tốc độ đọc quảng cáo cao nhưng ứng dụng vẫn chậm

**Quan sát:** benchmark tuần tự cho thấy hàng GB/s, nhưng mở ứng dụng vẫn mất nhiều giây.

**Phân tích:**

- Ứng dụng có thể đọc hàng nghìn tệp nhỏ thay vì một tệp lớn.
- Độ trễ từng thao tác, số lần truy cập, cache hit/miss và khởi chạy tiến trình có thể quan trọng hơn thông lượng tối đa.
- CPU có thể mất thời gian giải nén, kiểm tra chữ ký, biên dịch hoặc nạp thư viện.
- Ổ có thể đang nóng, đầy hoặc có tải nền.

**Cách kiểm tra:** đo thời gian I/O thực tế, quan sát IOPS/latency và CPU; phân biệt thời gian đọc thiết bị với thời gian xử lý sau khi đọc.

### Tình huống 2: HDD có thông lượng tốt nhưng truy vấn cơ sở dữ liệu chậm

**Quan sát:** đọc tệp lớn đạt tốc độ cao, nhưng truy vấn theo khóa vẫn chậm.

**Phân tích:** truy vấn có thể đọc các trang nhỏ ở vị trí rải rác. Seek và rotational latency lặp lại làm thời gian chờ lớn. Đọc tuần tự hàng trăm MB/s không loại bỏ được chi phí định vị cho nhiều lần đọc nhỏ.

**Cách kiểm tra:** xem kích thước và kiểu I/O, mức cache hit, số lần truy cập ngẫu nhiên, p95/p99 latency; cân nhắc SSD cho dữ liệu/index hoạt động thường xuyên.

### Tình huống 3: SSD ghi nhanh lúc đầu rồi giảm mạnh

**Quan sát:** sao chép tệp lớn bắt đầu nhanh, sau một khoảng thời gian tốc độ giảm.

**Phân tích có thể có:** SLC cache đã dùng hết; GC phải giải phóng block; thiết bị nóng và throttling; ổ gần đầy hoặc workload có write amplification cao.

**Cách kiểm tra:** theo dõi tốc độ theo thời gian, nhiệt độ, dung lượng trống và trạng thái thiết bị; kiểm tra đặc tính ghi sustained của đúng model. Không kết luận ổ hỏng chỉ từ hiện tượng giảm tốc.

### Tình huống 4: SSD vẫn báo khỏe nhưng dữ liệu không đọc được

**Quan sát:** công cụ tổng quát báo trạng thái tốt nhưng một số tệp lỗi.

**Phân tích:** SMART là nguồn giám sát, không phải chứng nhận mọi byte đều có thể đọc. Lỗi có thể nằm ở filesystem, cáp/giao tiếp, nguồn, firmware, controller hoặc vùng dữ liệu. Thiết bị có thể gặp lỗi đột ngột.

**Cách xử lý:** ngừng các thao tác ghi không cần thiết, giữ nguyên hiện trạng khi cần phục hồi, thu thập log và dùng bản sao lưu đã kiểm tra. Không dựa vào trạng thái SMART đơn lẻ để bỏ qua backup.

## 12. Bài tập tự kiểm tra

### Bài 1: tính độ trễ quay trung bình

Một HDD quay ở 5.400 RPM. Giả sử yêu cầu đến ngẫu nhiên theo vị trí góc, hãy ước lượng thời gian chờ quay trung bình.

**Gợi ý:** dùng nửa thời gian một vòng quay:

\[
T_{\text{avg}} = \frac{60}{2 \times 5400}\ \text{giây}
\approx 5{,}56\ \text{ms}
\]

Đây chưa phải tổng độ trễ đọc vì còn seek, truyền dữ liệu và hàng đợi.

### Bài 2: phân biệt IOPS và thông lượng

Một thiết bị thực hiện 50.000 IOPS với khối 8 KiB. Thông lượng dữ liệu lý thuyết xấp xỉ bao nhiêu MiB/s nếu mọi I/O chuyển đủ một khối?

**Gợi ý:**

\[
50.000 \times 8.192\ \text{byte}
= 409.600.000\ \text{byte/s}
\approx 390{,}6\ \text{MiB/s}
\]

Đây là quy đổi từ IOPS và block size, chưa xét overhead và giới hạn thực tế.

### Bài 3: workload nào cần SSD?

Một máy tính có hai tác vụ: (a) phát một tệp video lớn theo thứ tự; (b) khởi động nhiều ứng dụng cùng lúc, mỗi ứng dụng đọc hàng trăm tệp nhỏ. Tác vụ nào thường thể hiện lợi thế SSD rõ hơn và vì sao?

**Gợi ý:** (b) thường hưởng lợi rõ vì nhiều thao tác đọc ngẫu nhiên nhỏ chịu chi phí seek và rotational latency trên HDD. (a) là đọc tuần tự nên HDD có thể đáp ứng nếu thông lượng đủ.

### Bài 4: tính DWPD

Một SSD 2 TB có định mức 1 DWPD. Theo cách tính đơn giản, tổng dung lượng host ghi tương đương trong 5 năm là bao nhiêu TB?

**Gợi ý:**

\[
2\ TB \times 1 \times 365 \times 5 = 3.650\ TB
\]

Đây là phép quy đổi định mức, không phải lời hứa rằng ổ chỉ hỏng sau đúng lượng ghi này.

### Bài 5: vì sao TRIM hữu ích?

Một người dùng xóa 200 GB dữ liệu trên SSD. Vì sao TRIM có thể giúp hiệu năng ghi về sau?

**Gợi ý:** TRIM cho SSD biết những LBA tương ứng không còn dữ liệu cần giữ. Controller có thể thu hồi các page liên quan trong quá trình GC, tạo thêm block/page trống. TRIM không nhất thiết xóa vật lý ngay tức thời.

### Bài 6: chọn ổ cho máy chủ log

Máy chủ ghi liên tục 500 GB/ngày vào nhật ký, cần độ trễ ổn định và dữ liệu phải tồn tại sau mất điện. Những tiêu chí nào cần xem ngoài tốc độ tuần tự tối đa?

**Gợi ý:** tính DWPD/TBW theo dung lượng và thời hạn, xem sustained write và p99 latency, PLP, cơ chế flush, nhiệt, bảo hành, khả năng chịu lỗi, backup và cách ứng dụng ghi đồng bộ.

## 13. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **HDD** | Thiết bị lưu trữ từ tính có đĩa quay và đầu đọc/ghi cơ học |
| **SSD** | Thiết bị lưu trữ thể rắn, thường dùng NAND flash |
| **Seek time** | Thời gian di chuyển đầu đọc HDD đến vùng cần truy cập |
| **Rotational latency** | Thời gian chờ sector quay đến vị trí đầu đọc |
| **Sequential / random I/O** | Truy cập các khối liên tiếp / truy cập các vị trí không liền kề |
| **Latency** | Thời gian phản hồi một yêu cầu theo mốc đo xác định |
| **IOPS** | Số thao tác I/O hoàn tất mỗi giây |
| **Throughput** | Lượng dữ liệu truyền trong một đơn vị thời gian |
| **Queue depth** | Số yêu cầu I/O đang chờ/được xử lý đồng thời |
| **NAND page / erase block** | Đơn vị thường đọc/ghi / đơn vị xóa trong flash NAND |
| **FTL** | Lớp chuyển đổi địa chỉ logic sang vị trí NAND vật lý |
| **Garbage collection** | Thu gom page hợp lệ và xóa block để tái sử dụng |
| **TRIM** | Thông tin hệ điều hành báo các khối logic không còn được sử dụng |
| **Wear leveling** | Phân phối hoạt động ghi/xóa để tránh hao mòn tập trung |
| **Write amplification** | Tỷ lệ byte ghi xuống NAND so với byte host yêu cầu ghi |
| **TBW / DWPD** | Định mức tổng lượng ghi / số lần ghi tương đương dung lượng ổ mỗi ngày |
| **SATA / NVMe / PCIe / M.2** | Giao tiếp / giao thức / liên kết / chuẩn kích thước và đầu nối module |
| **PLP** | Cơ chế bảo vệ dữ liệu đang ghi khi nguồn điện bị mất |

Khi đánh giá một thiết bị lưu trữ, hãy bắt đầu từ câu hỏi **workload thực sự làm gì**: đọc hay ghi, tuần tự hay ngẫu nhiên, khối lớn hay nhỏ, ít hay nhiều yêu cầu đồng thời, và dữ liệu có cần được xác nhận bền vững ngay lập tức không. HDD có lợi thế về chi phí trên mỗi TB và có thể phục vụ tốt dữ liệu dung lượng lớn, truy cập tuần tự. SSD thường nổi bật ở độ trễ và IOPS, đặc biệt với truy cập ngẫu nhiên; đổi lại cần quan tâm đến endurance, GC, nhiệt và điều kiện ghi. Lựa chọn đúng phải đi cùng đo lường thực tế, giám sát sức khỏe và backup có kiểm chứng.
