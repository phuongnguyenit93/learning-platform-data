# SSD: flash, FTL, thu gom rác và khuếch đại ghi

Trong module **Computer Science System Foundations**, lưu trữ bền vững giúp người học hiểu cách dữ liệu tiếp tục tồn tại sau khi máy tính tắt hoặc khởi động lại. SSD (*Solid-State Drive*) dùng bộ nhớ flash NAND để lưu dữ liệu mà không cần bộ phận cơ khí chuyển động. Tuy nhiên, NAND flash có cách ghi và xóa khác với cách hệ điều hành nhìn thấy một thiết bị lưu trữ dạng khối. Bộ điều khiển SSD phải chuyển các yêu cầu đọc/ghi logic thành thao tác trên các ô nhớ vật lý.

Ba cơ chế quan trọng giúp SSD thực hiện việc đó là **FTL** (*Flash Translation Layer*), **garbage collection** (thu gom rác) và **wear leveling** (cân bằng hao mòn). Các cơ chế này cũng tạo ra **write amplification** (khuếch đại ghi): lượng dữ liệu thực tế được ghi vào NAND có thể lớn hơn lượng dữ liệu mà máy chủ gửi đến SSD. Hiểu mối liên hệ giữa chúng giúp giải thích hiệu năng, tuổi thọ và hành vi của SSD khi dung lượng gần đầy hoặc workload ghi thay đổi.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả cách NAND flash tổ chức dữ liệu theo cell, page và block.
- Giải thích vì sao NAND đọc/ghi theo page nhưng phải xóa theo block.
- Trình bày vai trò của bộ điều khiển SSD và Flash Translation Layer.
- Mô tả cập nhật out-of-place và cách FTL ánh xạ địa chỉ logic sang vị trí NAND vật lý.
- Giải thích garbage collection, wear leveling và over-provisioning.
- Tính write amplification từ lượng dữ liệu host ghi và lượng dữ liệu NAND thực ghi.
- Phân tích tác động của write amplification đến độ trễ, thông lượng và độ bền NAND.
- Giải thích vai trò của TRIM/discard và cách chuẩn bị workload để SSD hoạt động ổn định.

## 1. SSD và bộ nhớ NAND flash

**SSD** là thiết bị lưu trữ dùng bộ nhớ bán dẫn để giữ dữ liệu. Phần lớn SSD phổ biến hiện nay dùng NAND flash. NAND là bộ nhớ không mất dữ liệu khi mất nguồn (*non-volatile*), vì vậy dữ liệu có thể được giữ lại khi máy tính tắt.

Một SSD thường có các thành phần chính:

- **Bộ điều khiển SSD** (*SSD controller*): xử lý lệnh từ máy chủ, quản lý NAND, sửa lỗi, ánh xạ địa chỉ và lập lịch thao tác.
- **NAND flash packages**: chứa các chip nhớ NAND, bên trong có die, plane, block và page.
- **DRAM hoặc SRAM**: có thể được dùng làm cache dữ liệu hoặc cache bảng ánh xạ; một số SSD dùng kiến trúc không DRAM và dựa vào bộ nhớ host hoặc SRAM nội bộ.
- **Firmware**: thực hiện FTL, garbage collection, wear leveling, quản lý lỗi và các thuật toán điều khiển khác.
- **Giao diện host**: kết nối với máy tính qua SATA, PCIe/NVMe hoặc giao diện khác.

Sơ đồ chức năng đơn giản:

```mermaid
flowchart LR
    HOST[Hệ điều hành / Host] <-->|SATA hoặc PCIe/NVMe| CTRL[Bộ điều khiển SSD và firmware]
    CTRL <--> MAP[Bảng ánh xạ FTL / cache]
    CTRL <--> BUF[DRAM hoặc SRAM nếu có]
    CTRL <--> NAND[NAND flash: nhiều channel, die, plane, block, page]
```

Một bộ điều khiển có thể truy cập nhiều channel và nhiều die NAND song song. Khả năng song song này giúp tăng thông lượng, nhưng bộ điều khiển vẫn phải điều phối các thao tác có thời gian và yêu cầu khác nhau.

### Cell và số bit lưu trong mỗi cell

Một **cell** NAND lưu trạng thái điện tích hoặc mức điện áp tương ứng với dữ liệu. Tùy công nghệ, một cell có thể biểu diễn một hoặc nhiều bit:

| Loại NAND | Số bit mỗi cell | Đặc điểm khái quát |
|---|---:|---|
| SLC (*Single-Level Cell*) | 1 | Ít mức trạng thái, thường có độ bền và độ trễ tốt hơn, chi phí trên mỗi bit cao |
| MLC (*Multi-Level Cell*, thường chỉ loại 2 bit trong cách gọi thương mại) | 2 | Tăng mật độ lưu trữ so với SLC |
| TLC (*Triple-Level Cell*) | 3 | Mật độ cao hơn, cần phân biệt nhiều mức điện áp hơn |
| QLC (*Quad-Level Cell*) | 4 | Mật độ cao, thường có độ bền ghi và hiệu năng ghi trực tiếp thấp hơn TLC/SLC |

Khi số bit mỗi cell tăng, số mức trạng thái cần phân biệt cũng tăng. Biên độ sai số điện áp, nhiễu, hao mòn và lưu giữ điện tích trở nên quan trọng hơn. Bộ điều khiển phải dùng ECC mạnh hơn, thuật toán đọc thích nghi và các chiến lược ghi phù hợp. Một số SSD dùng vùng SLC cache để hấp thụ các đợt ghi ngắn trước khi dữ liệu được chuyển sang vùng TLC hoặc QLC.

Không nên kết luận rằng mọi SSD TLC đều chậm hoặc mọi SSD QLC đều không phù hợp. Hiệu năng thực tế còn phụ thuộc bộ điều khiển, số die, dung lượng cache, firmware, mức đầy ổ và loại workload.

## 2. NAND tổ chức dữ liệu theo page và block

NAND flash có cấu trúc ghi/xóa không đối xứng:

- **Page** là đơn vị cơ bản thường dùng để đọc và lập trình (*program*) dữ liệu.
- **Block** gồm nhiều page và là đơn vị xóa (*erase*) nhỏ nhất.

Một block có thể chứa hàng chục, hàng trăm hoặc nhiều page tùy thế hệ NAND. Kích thước cụ thể phụ thuộc loại chip; điều quan trọng là page nhỏ hơn block và không thể xóa riêng một page theo cách thông thường.

```text
Một NAND block
+---------------------------------------+
| Page 0 | Page 1 | Page 2 | Page 3 | ...|
+---------------------------------------+
       Đọc / program theo page
       Erase toàn bộ block
```

NAND thường cho phép lập trình page trống theo các quy tắc của chip. Khi một page đã được lập trình, muốn thay nội dung một cách an toàn, bộ điều khiển thường ghi dữ liệu mới vào page khác rồi đánh dấu page cũ không còn hợp lệ. Để tái sử dụng page cũ, toàn bộ block chứa nó phải được xóa.

Đây là lý do SSD không thể đơn giản ghi đè tại chỗ như cách một ứng dụng hình dung khi cập nhật sector trên đĩa. Bộ điều khiển phải theo dõi vị trí vật lý của dữ liệu và thu hồi block có page đã lỗi thời.

### Đọc, program và erase

Ba thao tác cơ bản có đặc tính khác nhau:

| Thao tác | Đơn vị thường gặp | Ý nghĩa |
|---|---|---|
| Read | Page hoặc một phần page qua giao diện chip | Đọc trạng thái cell để khôi phục dữ liệu |
| Program | Page | Ghi dữ liệu mới vào page chưa được sử dụng theo quy tắc chip |
| Erase | Block | Đưa các cell trong toàn block về trạng thái có thể ghi lại |

Thời gian program và erase thường lớn hơn nhiều so với thao tác CPU thông thường, và erase block có thể gây gián đoạn nếu cần thực hiện ngay trên đường ghi. SSD cố gắng che giấu độ trễ này bằng cách dùng các block dự phòng, ghi out-of-place và chạy garbage collection nền.

## 3. Vì sao cần Flash Translation Layer?

Hệ điều hành thường nhìn SSD như một thiết bị lưu trữ dạng khối, có các địa chỉ logic gọi là **LBA** (*Logical Block Address*). Hệ điều hành gửi lệnh đọc hoặc ghi vào một dải LBA. Nhưng NAND được tổ chức theo page và block vật lý, đồng thời dữ liệu có thể di chuyển trong quá trình garbage collection và wear leveling.

**Flash Translation Layer (FTL)** là lớp firmware trong bộ điều khiển SSD, chịu trách nhiệm ánh xạ địa chỉ logic mà host sử dụng sang vị trí vật lý trong NAND. FTL giúp thiết bị trình bày một không gian địa chỉ khối ổn định dù dữ liệu vật lý thường xuyên được ghi sang nơi khác.

Các nhiệm vụ chính của FTL gồm:

- Ánh xạ LBA hoặc nhóm LBA sang page NAND vật lý.
- Cập nhật ánh xạ khi host ghi dữ liệu mới.
- Theo dõi page hợp lệ, page không còn hợp lệ và block trống.
- Phối hợp garbage collection để tạo block có thể ghi.
- Phân phối thao tác ghi để cân bằng hao mòn giữa các block.
- Quản lý metadata, bad block, ECC và khôi phục trạng thái sau khi mất nguồn.

### Ánh xạ logic và vật lý

Giả sử host ghi dữ liệu vào LBA 100. FTL có thể ánh xạ LBA 100 đến page vật lý P7 trong block B2. Sau đó host cập nhật LBA 100 lần nữa. Vì NAND không ghi đè trực tiếp page đã program, FTL ghi dữ liệu mới vào một page trống, chẳng hạn P3 trong block B8, rồi cập nhật bảng ánh xạ:

```text
Trước cập nhật:
LBA 100  --------------------> Block B2 / Page P7 (valid)

Host ghi LBA 100 lần nữa:
1. Program dữ liệu mới vào Block B8 / Page P3
2. Cập nhật ánh xạ LBA 100 sang P3
3. Đánh dấu P7 là invalid

Sau cập nhật:
LBA 100  --------------------> Block B8 / Page P3 (valid)
Block B2 / Page P7          -> invalid, chờ block được thu gom
```

Đây là cập nhật **out-of-place**: dữ liệu mới được ghi ở vị trí khác, rồi metadata ánh xạ được cập nhật. Page cũ trở thành dữ liệu không còn hiệu lực và chỉ có thể được thu hồi khi block của nó được erase.

FTL có thể dùng ánh xạ theo page, theo block hoặc kết hợp nhiều mức. Ánh xạ page-level linh hoạt với ghi ngẫu nhiên nhưng bảng ánh xạ có thể lớn. Ánh xạ block-level tiết kiệm metadata hơn nhưng có thể cần thêm thao tác khi cập nhật các phần nhỏ. Các thiết kế hiện đại thường dùng cấu trúc lai và cache metadata để cân bằng dung lượng, hiệu năng và độ phức tạp.

## 4. Cập nhật dữ liệu và trạng thái page

Với cập nhật out-of-place, một page có thể ở các trạng thái khái quát:

- **Free:** chưa chứa dữ liệu hợp lệ và sẵn sàng được program theo quy tắc chip.
- **Valid:** đang chứa phiên bản dữ liệu mà FTL ánh xạ tới.
- **Invalid:** từng chứa dữ liệu nhưng LBA tương ứng đã được ghi ở vị trí mới hoặc đã được host thông báo không còn sử dụng.

Một block có thể đồng thời chứa page valid và invalid. Vì NAND chỉ xóa theo block, muốn thu hồi các page invalid thì SSD phải xử lý các page valid còn lại trước.

```text
Block B4 trước garbage collection
+-----------------------------------------------+
| Valid | Invalid | Valid | Invalid | Invalid | Valid | ... |
+-----------------------------------------------+

Sau khi chuyển các page Valid sang nơi khác
+-----------------------------------------------+
|     Erase toàn bộ block B4 để tạo block trống     |
+-----------------------------------------------+
```

Metadata FTL phải được cập nhật nhất quán để sau khi di chuyển dữ liệu, host vẫn đọc được đúng phiên bản. Firmware còn phải xử lý mất điện đột ngột giữa lúc ghi page mới, cập nhật mapping và xóa block cũ. Cách thực hiện có thể dùng journal, metadata có phiên bản, checkpoint, vùng dự phòng hoặc cơ chế khôi phục riêng của nhà sản xuất.

## 5. Garbage collection: thu gom rác trong SSD

**Garbage collection (GC)** trong SSD là quá trình thu hồi các block có page invalid để tạo không gian trống có thể ghi lại. Tên gọi giống garbage collection trong runtime ngôn ngữ lập trình, nhưng đối tượng và cách hoạt động khác nhau: SSD phải di chuyển các page còn hợp lệ trước khi xóa cả block.

Quy trình khái quát:

1. FTL phát hiện số block trống giảm xuống dưới ngưỡng cần thiết.
2. Bộ điều khiển chọn một block có các page invalid và valid.
3. Các page valid được đọc và program sang block khác còn chỗ.
4. Bảng ánh xạ được cập nhật để trỏ đến vị trí mới.
5. Block nguồn được erase sau khi dữ liệu hợp lệ đã được bảo toàn.
6. Block vừa xóa trở lại danh sách block trống.

```mermaid
flowchart TD
    A[Block có page valid và invalid] --> B[Chọn block nạn nhân]
    B --> C[Đọc các page valid]
    C --> D[Program page valid sang block khác]
    D --> E[Cập nhật mapping FTL]
    E --> F[Erase block nguồn]
    F --> G[Đưa block trống vào free pool]
```

### Ví dụ thu gom một block

Giả sử một block có 8 page, trong đó 4 page valid và 4 page invalid. SSD cần thu hồi block này để có chỗ ghi mới.

1. Bộ điều khiển copy 4 page valid sang 4 page trống ở nơi khác.
2. FTL cập nhật mapping để các LBA trỏ tới vị trí mới.
3. SSD erase block cũ, thu hồi toàn bộ 8 page.

Sau đó SSD có thể dùng 8 page vừa thu hồi cho các lần ghi tiếp theo. Bốn page được di chuyển là công việc nội bộ của SSD; chúng không phải dữ liệu mới mà host yêu cầu ghi.

### Chọn block nạn nhân

Một chiến lược GC đơn giản ưu tiên block có nhiều page invalid, vì cần copy ít page valid hơn trước khi erase. Tuy nhiên, firmware còn phải xét số lần erase của block, độ nóng dữ liệu, vị trí dữ liệu, độ trễ dự kiến và mức độ song song của các die. Chọn block chỉ dựa trên số page invalid có thể làm hao mòn không đều hoặc tạo thêm chi phí về sau.

### Garbage collection nền và foreground

SSD có thể chạy GC nền khi thiết bị đang rảnh hoặc còn đủ block trống. Nếu free pool xuống thấp và host tiếp tục ghi, bộ điều khiển có thể phải thực hiện GC ngay trên đường ghi (*foreground GC*). Khi đó, yêu cầu ghi của host có thể phải chờ dữ liệu hợp lệ được copy và block được erase, khiến latency tăng đột biến.

Vì vậy, SSD có thể hoạt động rất nhanh khi còn nhiều block trống nhưng giảm hiệu năng khi dung lượng gần đầy hoặc workload ghi ngẫu nhiên kéo dài. Việc duy trì khoảng trống và gửi thông tin TRIM phù hợp giúp bộ điều khiển có thêm lựa chọn khi thu gom.

## 6. Write amplification là gì?

**Write amplification (WA)** đo tỷ lệ giữa lượng dữ liệu mà SSD thực sự program vào NAND và lượng dữ liệu ghi mà host gửi đến thiết bị trong cùng phạm vi đo.

\[
WA = \frac{\text{Bytes written to NAND}}{\text{Bytes written by host}}
\]

Ví dụ, hệ điều hành gửi 100 GB dữ liệu ghi đến SSD. Do copy page hợp lệ khi GC, cập nhật metadata và các hoạt động nội bộ, bộ điều khiển thực hiện tổng cộng 180 GB program vào NAND:

\[
WA = \frac{180}{100} = 1{,}8
\]

Nghĩa là trung bình mỗi byte host ghi tạo ra 1,8 byte ghi vật lý vào NAND trong khoảng đo. Phần chênh lệch là chi phí ghi nội bộ. Cách đo thực tế phụ thuộc bộ đếm của thiết bị và có thể bao gồm hoặc loại trừ một số loại metadata.

### Ví dụ tính WA từ garbage collection

Giả sử host muốn ghi 4 page mới. Một block cần thu hồi có 8 page, trong đó 4 page valid và 4 page invalid.

- Host yêu cầu ghi mới: 4 page.
- GC copy dữ liệu valid: 4 page được program sang nơi khác.
- Tổng program NAND liên quan: 4 + 4 = 8 page.

Nếu chỉ xét các thao tác này:

\[
WA = \frac{8\ \text{page NAND program}}{4\ \text{page host write}} = 2
\]

WA bằng 2 nghĩa là lượng ghi vật lý gấp đôi lượng ghi từ host. Trong SSD thật, kết quả còn phụ thuộc metadata, cache, mapping, mức độ gom lô, nén dữ liệu nếu có và cách firmware ghi nhận bộ đếm.

### WA và dung lượng ghi

Khi WA tăng, NAND chịu nhiều thao tác program hơn cho cùng lượng dữ liệu host ghi. Điều này có thể:

- Làm tăng tốc độ hao mòn của cell NAND.
- Làm giảm số byte host có thể ghi trong giới hạn endurance nhất định.
- Tăng hoạt động nội bộ và tiêu thụ năng lượng.
- Tăng độ trễ khi GC phải chạy đồng bộ với yêu cầu host.
- Giảm thông lượng ghi hữu ích khi bộ điều khiển dành nhiều thời gian copy page và erase block.

WA không phải chỉ số chất lượng độc lập. Một workload có ghi tuần tự lớn có thể có WA thấp hơn workload ghi ngẫu nhiên nhỏ, nhưng hiệu quả còn phụ thuộc dung lượng trống, FTL, loại NAND và firmware.

## 7. Những yếu tố làm write amplification tăng hoặc giảm

### Kiểu workload

**Ghi tuần tự theo khối lớn** thường giúp SSD gom dữ liệu hiệu quả và giảm số page phải copy trong GC. **Ghi ngẫu nhiên nhỏ** có thể cập nhật nhiều LBA nằm rải rác ở nhiều block, khiến nhiều block còn một số page valid cần di chuyển trước khi xóa.

Tuy nhiên, workload thực tế có thể được controller cache và gom lô. Một ứng dụng gửi ghi ngẫu nhiên nhỏ không nhất thiết tạo đúng một thao tác NAND cho mỗi lần ghi; FTL có thể hợp nhất hoặc sắp xếp lại dữ liệu.

### Mức độ đầy của SSD

Khi SSD gần đầy, số block trống và không gian dự phòng giảm. GC có ít lựa chọn block nạn nhân hơn và có thể phải copy nhiều page valid để thu hồi đủ không gian. Do đó, WA và tail latency thường có xu hướng tăng khi free space giảm, tùy thiết kế thiết bị và workload.

### Over-provisioning

**Over-provisioning (OP)** là phần dung lượng NAND vật lý được dành cho bộ điều khiển mà không xuất hiện trong dung lượng logic người dùng có thể ghi. Phần dự phòng này cung cấp block trống cho GC, wear leveling và quản lý block lỗi.

Một cách biểu diễn tỷ lệ OP là:

\[
OP = \frac{C_{physical} - C_{user}}{C_{user}} \times 100\%
\]

Trong đó \(C_{physical}\) là dung lượng NAND vật lý được tính theo quy ước của nhà sản xuất và \(C_{user}\) là dung lượng logic hiển thị cho host. Cách công bố tỷ lệ có thể khác nhau giữa nhà sản xuất; cần kiểm tra quy ước trước khi so sánh.

OP lớn hơn thường giúp FTL có nhiều không gian để chọn block, gom ghi và cân bằng hao mòn. Tuy nhiên, người dùng phải đánh đổi một phần dung lượng hiển thị. Một số SSD dành sẵn OP ở cấp thiết bị; một số thiết bị có thể tận dụng dung lượng chưa phân vùng hoặc không được sử dụng làm vùng dự phòng bổ sung, tùy firmware.

### TRIM và discard

Khi hệ điều hành xóa tệp, nó thường chỉ cập nhật metadata của hệ thống tệp để đánh dấu các block logic không còn được sử dụng. SSD không tự biết rằng các LBA đó đã hết giá trị nếu hệ điều hành không thông báo.

**TRIM** (trong một số giao diện được gọi là *discard* hoặc *deallocate*) cho phép hệ điều hành báo cho SSD biết một dải LBA không còn chứa dữ liệu cần giữ. FTL có thể đánh dấu các mapping tương ứng không còn hợp lệ và thu hồi chúng trong các lần GC sau.

TRIM không có nghĩa SSD lập tức erase block chứa dữ liệu. Vì NAND erase theo block và có thể còn page valid khác trong cùng block, việc thu hồi vật lý vẫn phụ thuộc GC. TRIM cũng không phải cam kết xóa an toàn dữ liệu; nếu cần xóa an toàn, phải dùng cơ chế sanitize/secure erase được thiết bị hỗ trợ và tuân thủ hướng dẫn của nhà sản xuất.

## 8. Wear leveling: cân bằng hao mòn

Mỗi block NAND chỉ chịu được một số chu kỳ program/erase (*P/E cycles*) hữu hạn trước khi độ tin cậy suy giảm. Nếu một nhóm block bị ghi và xóa thường xuyên hơn các block khác, nhóm đó có thể đạt giới hạn endurance sớm trong khi phần NAND còn lại vẫn ít được sử dụng.

**Wear leveling** là nhóm kỹ thuật phân phối thao tác erase/program để mức hao mòn giữa các block đồng đều hơn. Hai dạng thường được mô tả là:

- **Dynamic wear leveling:** chọn các block có số lần erase thấp hơn cho dữ liệu mới hoặc dữ liệu thay đổi thường xuyên. Nó phân phối hao mòn của các lần ghi mới.
- **Static wear leveling:** có thể di chuyển cả dữ liệu ít thay đổi (*cold data*) khỏi block ít hao mòn sang block đã hao mòn nhiều hơn, để giải phóng block ít hao mòn cho dữ liệu mới. Việc di chuyển dữ liệu tĩnh tạo thêm ghi nội bộ nhưng giúp cân bằng tổng thể.

Ví dụ, một block chứa dữ liệu hệ điều hành gần như không thay đổi có thể vẫn giữ số lần erase rất thấp. Nếu chỉ dùng dynamic wear leveling, các lần ghi mới có thể tập trung vào nhóm block trống còn lại. Static wear leveling đôi khi di chuyển dữ liệu lạnh để các block ít hao mòn cũng được đưa vào vòng sử dụng.

Wear leveling và garbage collection liên quan nhưng khác mục tiêu:

| Cơ chế | Mục tiêu chính | Tác động điển hình |
|---|---|---|
| Garbage collection | Tạo block trống bằng cách copy page valid và erase block chứa page invalid | Tạo thêm NAND write do di chuyển dữ liệu |
| Wear leveling | Phân phối chu kỳ erase/program để tránh một số block hao mòn quá sớm | Có thể di chuyển dữ liệu, kể cả dữ liệu ít thay đổi |

Firmware phải cân bằng hiệu năng, WA và tuổi thọ. Di chuyển dữ liệu quá thường xuyên làm tăng WA; di chuyển quá ít có thể khiến một số block hao mòn sớm.

## 9. ECC, bad block và độ tin cậy của NAND

Các cell NAND có thể xuất hiện lỗi bit do hao mòn, lưu giữ điện tích suy giảm, nhiễu hoặc tương tác giữa các lần đọc/ghi. SSD dùng **Error-Correcting Code (ECC)** để phát hiện và sửa một số lỗi bit trong dữ liệu đọc được. Công nghệ NAND mật độ cao thường cần cơ chế ECC mạnh hơn và thuật toán đọc thích nghi.

Một số block có thể bị đánh dấu lỗi từ nhà máy hoặc trở nên không đáng tin cậy trong quá trình sử dụng. Bộ điều khiển duy trì danh sách bad block và thay thế bằng block dự phòng khi cần. Khi số lỗi vượt khả năng sửa, SSD có thể báo lỗi đọc hoặc chuyển sang trạng thái bảo vệ dữ liệu tùy thiết kế.

Các yếu tố liên quan đến độ tin cậy gồm:

- **P/E cycle:** số chu kỳ program/erase mà block đã trải qua.
- **Data retention:** khả năng giữ dữ liệu theo thời gian, có thể suy giảm khi cell hao mòn hoặc nhiệt độ cao.
- **Read disturb:** đọc lặp lại một vùng có thể ảnh hưởng đến trạng thái cell lân cận, cần cơ chế quản lý và làm mới dữ liệu.
- **ECC margin:** mức lỗi còn lại sau khi giải mã; firmware có thể dùng chỉ số này để quyết định di chuyển hoặc làm mới dữ liệu.
- **Bad block replacement:** thay block không còn đáng tin bằng block dự phòng.

Các cơ chế này hoạt động cùng FTL, GC và wear leveling. Chúng cho thấy SSD không chỉ ghi dữ liệu vào NAND mà còn liên tục theo dõi và bảo trì trạng thái vật lý của bộ nhớ.

## 10. SLC cache và hiệu năng ghi

Nhiều SSD dùng NAND TLC hoặc QLC nhưng dành một vùng hoạt động ở chế độ SLC để hấp thụ các đợt ghi. Vùng này thường được gọi là **SLC cache**. Khi host ghi dữ liệu, SSD có thể program nhanh vào vùng cache; sau đó firmware chuyển dữ liệu sang vùng TLC/QLC khi thiết bị rảnh hoặc khi cần thu hồi cache.

SLC cache có thể là vùng tĩnh được dành riêng hoặc vùng động tận dụng một phần NAND còn trống. Khi SSD còn nhiều dung lượng trống, cache động có thể lớn; khi ổ gần đầy, vùng cache khả dụng có thể thu hẹp.

Hệ quả là benchmark ghi ngắn có thể cho tốc độ rất cao vì dữ liệu vừa trong cache. Khi ghi liên tục vượt dung lượng cache, tốc độ có thể giảm về mức ghi trực tiếp của NAND hoặc mức firmware duy trì sau khi cache được xử lý. Vì vậy, cần phân biệt:

- **Burst write performance:** hiệu năng ghi trong đợt ngắn, thường được cache hỗ trợ.
- **Sustained write performance:** hiệu năng ghi duy trì sau khi cache đầy hoặc khi GC phải hoạt động liên tục.

Đánh giá SSD cho workload dài hạn cần benchmark đủ lâu và đủ lượng dữ liệu để quan sát hành vi sau cache, đồng thời theo dõi nhiệt độ và trạng thái ổ.

## 11. Ảnh hưởng của WA đến tuổi thọ SSD

Endurance NAND thường được mô tả bằng số chu kỳ P/E hoặc các chỉ số cấp thiết bị như **TBW** (*Terabytes Written*) và **DWPD** (*Drive Writes Per Day*). TBW thường biểu diễn tổng lượng dữ liệu host được phép ghi theo điều kiện bảo hành hoặc thông số nhà sản xuất; DWPD biểu diễn số lần ghi toàn bộ dung lượng người dùng mỗi ngày trong thời hạn quy định.

Nếu host ghi \(H\) byte và WA bằng \(w\), lượng program NAND xấp xỉ:

\[
N = w \times H
\]

Với cùng lượng host write, WA cao hơn khiến NAND phải chịu nhiều program hơn. Tuy nhiên, không thể dùng một công thức đơn giản để suy ra chính xác số năm sử dụng từ WA, vì endurance còn phụ thuộc loại NAND, nhiệt độ, thời gian lưu dữ liệu, mức hao mòn từng block, ECC, firmware, dung lượng dự phòng và workload.

TBW/DWPD của nhà sản xuất thường đã được xác định theo quy trình thử nghiệm cụ thể và có thể phản ánh các giả định về workload. Người dùng nên đối chiếu chỉ số thiết bị và điều kiện bảo hành thay vì áp dụng trực tiếp P/E cycle danh nghĩa của chip NAND cho ổ SSD hoàn chỉnh.

## 12. Vì sao SSD gần đầy có thể chậm hơn?

Khi dung lượng người dùng còn nhiều vùng chưa ghi, FTL có thể ghi dữ liệu mới vào block trống mà không cần thu gom ngay. Khi SSD gần đầy:

1. Free block pool giảm.
2. FTL cần tìm block chứa đủ page invalid để thu hồi.
3. Nếu block được chọn còn nhiều page valid, firmware phải copy chúng sang vị trí khác.
4. Copy tạo thêm NAND program và tăng WA.
5. Nếu GC chạy đồng bộ với host write, latency của yêu cầu có thể tăng.

Vì vậy, giữ lại một phần dung lượng trống có thể giúp SSD duy trì hiệu năng và giảm áp lực GC. Mức trống phù hợp tùy thiết bị, firmware và workload; không có một tỷ lệ bắt buộc đúng cho mọi SSD.

## 13. Quan sát SSD và đánh giá workload

Người dùng thường không nhìn trực tiếp được bảng ánh xạ FTL hoặc trạng thái từng page NAND. Tuy vậy, có thể quan sát một số chỉ số cấp thiết bị qua công cụ SMART/NVMe hoặc phần mềm của nhà sản xuất, chẳng hạn:

- Tổng số byte host đã ghi (*host writes*).
- Tổng số dữ liệu NAND đã ghi nếu thiết bị công bố bộ đếm này.
- Phần trăm tuổi thọ ước tính hoặc chỉ số wear level.
- Số lỗi media/data integrity.
- Nhiệt độ, số lần tắt nguồn không an toàn và trạng thái thiết bị.
- Dung lượng dự phòng hoặc chỉ số spare còn lại, tùy giao diện thiết bị.

Tên trường, đơn vị và độ chính xác phụ thuộc chuẩn và nhà sản xuất. Không phải SSD nào cũng công bố bộ đếm NAND writes, nên không phải lúc nào cũng tính được WA chính xác từ SMART.

Nếu thiết bị có bộ đếm host write và NAND write tương thích, có thể ước lượng WA trong một khoảng đo bằng hiệu số giữa hai lần đọc bộ đếm:

\[
WA_{window} = \frac{\Delta NAND\ Writes}{\Delta Host\ Writes}
\]

Nên dùng hiệu số trong cùng cửa sổ thời gian thay vì chia hai bộ đếm tích lũy từ các mốc không đồng nhất. Cũng cần tránh kết luận từ một khoảng quá ngắn vì GC có thể chạy theo đợt.

### Một số thực hành giúp SSD hoạt động ổn định

- Dùng hệ điều hành và driver hỗ trợ TRIM/discard đúng cách.
- Giữ khoảng trống phù hợp với workload và khuyến nghị của nhà sản xuất.
- Tránh ghi đè dữ liệu thử nghiệm không cần thiết trong benchmark kéo dài.
- Đánh giá cả burst và sustained write performance.
- Theo dõi nhiệt độ để phát hiện thermal throttling.
- Sao lưu dữ liệu quan trọng; wear leveling và ECC không thay thế backup.
- Dùng cơ chế flush hoặc power-loss protection phù hợp nếu ứng dụng cần bảo đảm dữ liệu đã được lưu bền vững.

## 14. Quy trình phân tích một SSD khi ghi chậm

Khi SSD có tốc độ ghi giảm hoặc latency tăng, có thể phân tích theo trình tự:

1. **Xác định workload:** ghi tuần tự hay ngẫu nhiên, kích thước I/O, queue depth, tỷ lệ đọc/ghi và thời gian chạy.
2. **Kiểm tra mức sử dụng dung lượng:** SSD còn bao nhiêu không gian trống và có được gửi TRIM/discard không.
3. **Phân biệt cache với NAND bền vững:** benchmark có vượt SLC cache hay không; tốc độ sau cache là bao nhiêu.
4. **Quan sát trạng thái thiết bị:** nhiệt độ, media errors, wear indicator, spare capacity và host writes.
5. **Đánh giá GC và WA:** nếu có bộ đếm phù hợp, tính WA theo cùng cửa sổ; xem xét việc GC phải copy nhiều page valid.
6. **Kiểm tra đường I/O:** giao diện SATA/PCIe, driver, queue depth và giới hạn của hệ thống.
7. **So sánh phép đo lặp lại:** dùng cùng dữ liệu, cùng dung lượng trống và cùng điều kiện nhiệt để tránh kết luận sai.

Một SSD ghi chậm không nhất thiết đã hỏng. Nguyên nhân có thể là SLC cache đầy, GC đang hoạt động, dung lượng gần đầy, nhiệt độ cao, workload ngẫu nhiên hoặc giới hạn của host. Cần kết hợp nhiều chỉ số trước khi kết luận.

## Ghi nhớ

NAND flash đọc và program theo page nhưng erase theo block. FTL ánh xạ LBA của host sang page vật lý và thường cập nhật dữ liệu theo kiểu out-of-place. Garbage collection copy page còn valid rồi erase block có page invalid để tạo không gian ghi mới. Wear leveling phân phối chu kỳ P/E nhằm tránh một số block hao mòn quá sớm. Over-provisioning và TRIM giúp FTL có thêm thông tin và block trống để quản lý NAND. Write amplification là tỷ lệ NAND write trên host write; WA cao làm tăng hao mòn và có thể làm giảm hiệu năng. Hiểu các cơ chế này giúp giải thích vì sao SSD gần đầy, ghi ngẫu nhiên hoặc vượt SLC cache có thể chậm hơn và chịu nhiều ghi nội bộ hơn.
