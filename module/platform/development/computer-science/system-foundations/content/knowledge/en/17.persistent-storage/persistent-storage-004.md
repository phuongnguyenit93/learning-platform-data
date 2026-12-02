# RAID, sao chép, parity và các dạng lỗi lưu trữ

## Vì sao hệ thống lưu trữ cần dự phòng?

Dữ liệu lưu trên ổ đĩa có thể bị mất khả năng truy cập khi thiết bị hỏng, bộ điều khiển gặp sự cố, nguồn điện bị gián đoạn hoặc phần mềm ghi dữ liệu sai. Với máy cá nhân, một ổ đĩa hỏng có thể làm mất tệp. Với máy chủ, lỗi lưu trữ có thể khiến cơ sở dữ liệu ngừng phục vụ, máy ảo không khởi động hoặc dịch vụ mất khả năng đáp ứng.

Có hai mục tiêu cần phân biệt:

- **Tính sẵn sàng (availability):** hệ thống vẫn có thể truy cập dữ liệu hoặc tiếp tục phục vụ khi một thành phần gặp lỗi.
- **Độ bền dữ liệu (durability):** dữ liệu đã được xác nhận ghi vẫn tồn tại sau sự cố trong phạm vi bảo vệ đã thiết kế.

Một kỹ thuật dự phòng có thể giúp hệ thống tiếp tục hoạt động khi một ổ đĩa hỏng, nhưng không nhất thiết bảo vệ trước xóa nhầm, mã độc mã hóa dữ liệu, lỗi ứng dụng hoặc thảm họa tại toàn bộ địa điểm. Vì vậy, cần hiểu đúng RAID, sao chép dữ liệu (*replication*), parity và các dạng lỗi lưu trữ trước khi chọn kiến trúc.

**RAID (Redundant Array of Independent Disks)** kết hợp nhiều ổ đĩa thành một nhóm logic để tăng hiệu năng, dung lượng hoặc khả năng chịu lỗi tùy mức RAID. **Replication** tạo nhiều bản sao dữ liệu trên các thiết bị hoặc hệ thống khác nhau. **Parity** là thông tin dư thừa được tính từ dữ liệu, cho phép tái tạo một phần dữ liệu bị mất khi số lỗi nằm trong giới hạn thiết kế.

Trong COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS, chủ đề này kết nối tổ chức lưu trữ với hệ điều hành, hệ thống tệp, bộ nhớ đệm, mạng và hệ phân tán. Hệ điều hành gửi yêu cầu đọc/ghi xuống thiết bị; RAID hoặc hệ thống lưu trữ phân phối yêu cầu lên nhiều ổ; replication có thể truyền dữ liệu qua mạng đến nút khác; còn cơ chế kiểm tra toàn vẹn giúp phát hiện lỗi mà phần cứng không báo rõ.

## Các khái niệm cơ bản: striping, mirroring và parity

RAID có nhiều cách phân phối dữ liệu. Ba ý tưởng nền tảng là chia dải, sao gương và lưu parity.

### Striping — chia dải dữ liệu

**Striping** chia dữ liệu thành các khối (*stripe units* hoặc chunks) rồi ghi các khối lên nhiều ổ đĩa theo thứ tự luân phiên. Ví dụ, với ba ổ, các khối có thể được phân phối như sau:

~~~text
Dữ liệu:  A1  A2  A3  A4  A5  A6

Ổ đĩa 1:  A1      A4
Ổ đĩa 2:      A2      A5
Ổ đĩa 3:          A3      A6
~~~

Một yêu cầu đọc hoặc ghi lớn có thể được chia thành nhiều phần và xử lý song song trên các ổ. Vì vậy, striping có thể tăng thông lượng tuần tự. Tuy nhiên, nếu không có bản sao hoặc parity, striping không cung cấp khả năng chịu lỗi: mất một ổ có thể làm mất các phần dữ liệu rải trên toàn bộ nhóm.

### Mirroring — sao gương

**Mirroring** ghi cùng dữ liệu lên hai hoặc nhiều ổ. Với RAID 1 hai ổ, mỗi lần ghi được lưu trên cả hai bản sao:

~~~text
Dữ liệu:  A1  A2  A3  A4

Ổ đĩa 1:  A1  A2  A3  A4
Ổ đĩa 2:  A1  A2  A3  A4
~~~

Nếu một ổ hỏng, hệ thống vẫn có thể đọc dữ liệu từ ổ còn lại. Bộ điều khiển có thể đọc từ một trong các bản sao để cân bằng tải, nhưng thao tác ghi cần cập nhật các bản sao theo chính sách của hệ thống.

Mirroring dễ hiểu và phục hồi tương đối đơn giản, nhưng cần dung lượng lưu trữ lớn hơn dung lượng dữ liệu hữu ích. Với hai ổ cùng dung lượng S, một cặp mirror có dung lượng hữu ích xấp xỉ S.

### Parity — dữ liệu kiểm tra để phục hồi

**Parity** là thông tin dư thừa được tính từ các khối dữ liệu. Trong RAID 5, parity thường được tính bằng phép XOR. XOR có tính chất:

- \(A \oplus A = 0\)
- \(A \oplus 0 = A\)
- \(A \oplus B = B \oplus A\)

Giả sử hai khối dữ liệu có dạng nhị phân:

\[
D_1 = 1010,\qquad D_2 = 1100
\]

Parity được tính:

\[
P = D_1 \oplus D_2 = 0110
\]

Nếu ổ chứa \(D_2\) bị mất, hệ thống có thể tái tạo khối đó từ parity và \(D_1\):

\[
D_2 = P \oplus D_1 = 0110 \oplus 1010 = 1100
\]

Trong RAID 5, parity được phân phối qua các ổ thay vì luôn đặt trên một ổ chuyên biệt. Điều này tránh một ổ parity cố định trở thành điểm nghẽn ghi. RAID 6 dùng hai dạng parity độc lập, thường được gọi là P và Q; Q có thể được tính bằng mã Reed–Solomon hoặc một phép toán tương đương trên trường hữu hạn. Hai parity cho phép phục hồi khi tối đa hai ổ trong nhóm bị mất, theo giả định của mức RAID.

Parity tiêu thụ dung lượng để lưu thông tin dư thừa. Nó không phải bản sao nguyên vẹn của dữ liệu và cũng không tự bảo vệ trước mọi dạng hỏng logic.

## Các mức RAID phổ biến

Các mức RAID tiêu chuẩn khác nhau về số ổ tối thiểu, dung lượng hữu ích, hiệu năng và số lỗi ổ có thể chịu được. Bảng dưới giả định các ổ có cùng dung lượng S và nhóm RAID được cấu hình đúng.

| Mức RAID | Cách tổ chức | Số ổ tối thiểu | Dung lượng hữu ích gần đúng | Khả năng chịu lỗi ổ |
|---|---|---:|---:|---|
| RAID 0 | Striping, không mirror/parity | 2 | \(N \times S\) | Không chịu được lỗi ổ thành viên |
| RAID 1 | Mirroring | 2 | Khoảng \(S\) cho một cặp hai ổ | Một ổ trong cặp có thể hỏng mà dữ liệu vẫn còn |
| RAID 5 | Striping + một parity phân tán | 3 | \((N-1)\times S\) | Một ổ |
| RAID 6 | Striping + hai parity phân tán | 4 | \((N-2)\times S\) | Hai ổ |
| RAID 10 (1+0) | Stripe trên nhiều cặp mirror | 4, số chẵn | \((N/2)\times S\) | Ít nhất một ổ; có thể nhiều ổ nếu không mất cả hai ổ trong cùng một cặp |

Trong bảng, \(N\) là số ổ thành viên và \(S\) là dung lượng mỗi ổ. Dung lượng thực tế hiển thị cho hệ điều hành thường thấp hơn con số danh nghĩa do cách nhà sản xuất biểu diễn TB/TiB, metadata, vùng dự phòng và định dạng hệ thống tệp.

### RAID 0 — hiệu năng và dung lượng, không có dự phòng

RAID 0 chia dữ liệu trên ít nhất hai ổ. Một thao tác lớn có thể được xử lý song song, giúp tăng thông lượng trong workload phù hợp. Toàn bộ dung lượng các ổ được dùng làm dữ liệu.

Nhược điểm là chỉ cần một ổ thành viên hỏng, nhóm RAID 0 thường mất khả năng tái tạo toàn bộ dữ liệu. RAID 0 phù hợp với dữ liệu tạm có thể tạo lại hoặc workload chấp nhận mất dữ liệu; không nên dùng làm lớp bảo vệ dữ liệu quan trọng.

### RAID 1 — mirror

RAID 1 lưu các bản sao giống nhau. Với hai ổ 4 TB, dung lượng hữu ích xấp xỉ 4 TB, không phải 8 TB. Khi một ổ hỏng, hệ thống có thể tiếp tục đọc từ ổ còn lại và thay ổ lỗi để tái tạo mirror.

Một số hệ thống hỗ trợ mirror ba bản sao hoặc nhiều bản sao hơn; dung lượng hữu ích phụ thuộc số bản sao và chính sách nền tảng. RAID 1 thường dễ hiểu và phù hợp với nhóm ổ nhỏ, nhưng chi phí dung lượng cao.

### RAID 5 — một parity phân tán

RAID 5 cần ít nhất ba ổ và chịu được một ổ thành viên hỏng. Với N ổ cùng dung lượng S, dung lượng hữu ích gần bằng \((N-1)S\).

Ví dụ, bốn ổ 2 TB tạo RAID 5 có dung lượng hữu ích danh nghĩa khoảng 6 TB. Khi một ổ hỏng, dữ liệu bị thiếu có thể được tái tạo từ các khối còn lại và parity.

RAID 5 có chi phí dung lượng thấp hơn mirror nhưng quá trình ghi nhỏ thường cần đọc dữ liệu cũ và parity cũ, tính parity mới rồi ghi lại. Điều này tạo thêm thao tác I/O, gọi là **read-modify-write**, khiến ghi ngẫu nhiên nhỏ có thể chậm hơn. Khi ghi cả một stripe đầy đủ, hệ thống có thể tính parity trực tiếp từ dữ liệu mới để giảm chi phí.

RAID 5 chỉ chịu được một lỗi ổ. Nếu một ổ khác hỏng trong lúc nhóm đang degraded hoặc có lỗi đọc không phục hồi trên ổ còn lại, việc tái tạo dữ liệu có thể thất bại. Cần cân nhắc dung lượng ổ, thời gian rebuild, tải và yêu cầu độ sẵn sàng trước khi chọn.

### RAID 6 — hai parity phân tán

RAID 6 cần ít nhất bốn ổ và chịu được tối đa hai ổ thành viên hỏng đồng thời. Với bốn ổ 2 TB, dung lượng hữu ích danh nghĩa khoảng 4 TB.

RAID 6 có thêm chi phí tính và ghi parity so với RAID 5, đặc biệt trong ghi nhỏ. Đổi lại, nó tăng khả năng sống sót khi một ổ đã hỏng và một ổ khác tiếp tục lỗi trong quá trình rebuild. Đây là lý do RAID 6 thường được cân nhắc cho nhóm lưu trữ dung lượng lớn hoặc thời gian rebuild dài.

### RAID 10 — striping trên các mirror

RAID 10 kết hợp mirror và striping. Các ổ được ghép thành từng cặp mirror; dữ liệu được chia dải qua các cặp đó.

Với bốn ổ 2 TB, hai cặp mirror cung cấp dung lượng hữu ích danh nghĩa khoảng 4 TB. RAID 10 thường có hiệu năng đọc/ghi ngẫu nhiên tốt và quy trình rebuild một ổ đơn giản hơn RAID 5/6 trong nhiều triển khai, vì dữ liệu được sao chép từ ổ còn lại trong cặp.

Khả năng chịu lỗi phụ thuộc vị trí các ổ hỏng. RAID 10 có thể chịu nhiều hơn một ổ nếu các ổ hỏng nằm ở các cặp khác nhau. Nhưng nếu cả hai ổ trong cùng một cặp mirror đều hỏng, nhóm có thể mất dữ liệu. Vì vậy, không nên mô tả RAID 10 là luôn chịu được hai lỗi ổ bất kỳ.

### RAID lồng nhau và biến thể

Một số cấu hình kết hợp các mức RAID:

- **RAID 50:** stripe trên nhiều nhóm RAID 5.
- **RAID 60:** stripe trên nhiều nhóm RAID 6.
- **RAID 0+1:** mirror các nhóm stripe; cấu trúc và khả năng chịu lỗi khác RAID 10.

Các cấu hình lồng nhau có thể tăng khả năng mở rộng hoặc hiệu năng, nhưng cần hiểu chính xác cấu trúc nhóm. Không thể suy khả năng chịu lỗi chỉ từ con số hai mức RAID nếu chưa biết ổ nào thuộc nhóm nào.

## So sánh hiệu năng và dung lượng qua ví dụ

Giả sử có sáu ổ đĩa, mỗi ổ 4 TB. Bỏ qua metadata và chênh lệch đơn vị dung lượng:

| Cấu hình | Dung lượng hữu ích danh nghĩa | Khả năng chịu lỗi | Nhận xét |
|---|---:|---|---|
| RAID 0 | 24 TB | Không | Dung lượng và thông lượng tuần tự cao, không có dự phòng |
| RAID 5 | 20 TB | Một ổ bất kỳ | Hiệu quả dung lượng, nhưng chỉ một parity |
| RAID 6 | 16 TB | Hai ổ bất kỳ | Dự phòng tốt hơn cho nhóm lớn |
| RAID 10 | 12 TB | Một ổ mỗi cặp mirror; phụ thuộc vị trí lỗi | Thường phù hợp I/O ngẫu nhiên và rebuild theo mirror |

Không có mức RAID nào tốt nhất cho mọi workload. Cần xem:

- tỷ lệ đọc/ghi và kích thước I/O;
- truy cập tuần tự hay ngẫu nhiên;
- độ trễ cho phép;
- dung lượng hữu ích cần có;
- số ổ và thời gian thay thế/rebuild;
- mức độ quan trọng của dữ liệu và thời gian ngừng dịch vụ chấp nhận được.

RAID có thể tăng thông lượng nhờ nhiều ổ làm việc song song, nhưng không bảo đảm mọi thao tác sẽ nhanh hơn. Với ghi nhỏ trên RAID 5/6, chi phí parity có thể làm tăng độ trễ. Với mirror, thao tác ghi phải được bảo đảm trên các bản sao theo chính sách của hệ thống. Bộ điều khiển, cache, bus, firmware và tải nền cũng ảnh hưởng hiệu năng.

## Rebuild, hot spare và trạng thái degraded

### Degraded mode

Khi một ổ trong nhóm RAID bị lỗi nhưng nhóm vẫn còn đủ thông tin để phục vụ dữ liệu, hệ thống có thể tiếp tục hoạt động ở **degraded mode**. Ví dụ, RAID 5 có thể tiếp tục đọc dữ liệu khi một ổ thành viên mất, bằng cách tái tạo khối cần đọc từ các ổ còn lại và parity.

Degraded không có nghĩa hệ thống đang ở trạng thái an toàn như ban đầu. Dự phòng đã giảm hoặc hết; một lỗi tiếp theo có thể khiến dữ liệu không thể phục hồi. Hiệu năng cũng có thể giảm do phải tính lại dữ liệu và do rebuild hoặc xử lý lỗi nền.

### Rebuild

**Rebuild** là quá trình tái tạo dữ liệu của ổ bị mất lên ổ thay thế. Tùy mức RAID:

- RAID 1/10 sao chép các khối từ bản mirror còn hoạt động;
- RAID 5 tính lại khối dữ liệu hoặc parity bị thiếu từ các thành viên còn lại;
- RAID 6 dùng hai parity để phục hồi trong giới hạn tối đa hai ổ lỗi.

Rebuild có thể đọc một lượng lớn dữ liệu từ các ổ còn lại, kéo dài từ nhiều giờ đến nhiều ngày tùy dung lượng, tốc độ, tải I/O và chính sách giới hạn rebuild. Trong thời gian đó, workload ứng dụng có thể chậm và các ổ còn lại phải chịu tải đọc cao hơn.

Với RAID 5, nhóm không còn khả năng chịu thêm một lỗi ổ trong thời gian degraded. Với RAID 6, nếu một ổ đã mất thì nhóm chỉ còn chịu được thêm một lỗi ổ nữa. Nếu có lỗi đọc không phục hồi trên một sector cần thiết trong quá trình rebuild, dữ liệu tương ứng có thể không tái tạo được. Xác suất và mức độ rủi ro phụ thuộc thiết bị, dung lượng, tình trạng ổ và cách triển khai; không nên dùng một con số chung để dự đoán cho mọi hệ thống.

### Hot spare

**Hot spare** là ổ dự phòng đã được gắn hoặc khai báo sẵn nhưng chưa tham gia lưu dữ liệu của nhóm. Khi một ổ thành viên hỏng, bộ điều khiển có thể tự động dùng hot spare làm ổ thay thế và bắt đầu rebuild.

Hot spare giúp rút ngắn thời gian chờ con người thay ổ, đặc biệt ở hệ thống từ xa. Tuy nhiên, nó không tự tạo thêm một lớp parity và không làm nhóm RAID chịu được nhiều lỗi hơn trong lúc chưa rebuild xong. Hot spare cũng có thể không giúp ích nếu chính bộ điều khiển, nguồn điện hoặc toàn bộ chassis gặp sự cố.

### Write hole — parity không nhất quán sau khi mất điện

Với RAID có parity, một thao tác ghi nhỏ có thể phải cập nhật cả khối dữ liệu và khối parity tương ứng. Nếu nguồn điện bị mất sau khi dữ liệu mới đã được ghi nhưng parity chưa được cập nhật (hoặc ngược lại), hai phần có thể không còn nhất quán. Tình huống này thường được gọi là **RAID write hole**. Khi hệ thống khởi động lại, parity cũ có thể không còn khớp với dữ liệu hiện tại; nếu sau đó một ổ khác hỏng, việc tái tạo dữ liệu có thể tạo ra nội dung sai.

Một số cách giảm rủi ro:

- dùng write cache có pin hoặc flash bảo vệ để giữ các ghi chưa hoàn tất qua sự cố nguồn;
- dùng journal hoặc write-intent bitmap để ghi nhận vùng đang được cập nhật và xử lý lại sau khi khởi động;
- dùng cơ chế copy-on-write hoặc thiết kế cập nhật nguyên tử nếu nền tảng hỗ trợ;
- bật UPS và bảo đảm hệ thống gửi lệnh flush đúng cách, đồng thời kiểm tra trạng thái cache bảo vệ;
- chạy kiểm tra parity/scrub theo lịch và theo dõi cảnh báo của controller.

Các biện pháp này có cơ chế và mức bảo vệ khác nhau. UPS giảm nguy cơ mất điện đột ngột nhưng không thay thế cache được bảo vệ hoặc giao thức ghi bền vững; parity check cũng không phải lúc nào xác định được dữ liệu đúng nếu không có checksum đầu-cuối.

## Sao chép dữ liệu (replication)

RAID bảo vệ dữ liệu trong một nhóm lưu trữ bằng striping, mirror hoặc parity. **Replication** tạo bản sao dữ liệu ở một thiết bị, máy chủ, cụm hoặc địa điểm khác. Replication thường được dùng để tăng khả năng sẵn sàng, hỗ trợ chuyển đổi khi lỗi hoặc phục vụ truy cập gần người dùng.

Replication có thể hoạt động ở nhiều tầng:

- **Block-level replication:** sao chép các thay đổi ở mức khối lưu trữ.
- **File-level replication:** sao chép tệp và thư mục.
- **Object replication:** sao chép đối tượng giữa các bucket hoặc vùng lưu trữ.
- **Database replication:** truyền thay đổi dữ liệu hoặc log giao dịch sang máy chủ khác.

Các tầng khác nhau có ngữ nghĩa nhất quán, độ trễ và cách xử lý xung đột khác nhau. Ví dụ, sao chép block có thể truyền cả thay đổi của hệ thống tệp; database replication có thể hiểu giao dịch và áp dụng log theo thứ tự.

### Synchronous replication — sao chép đồng bộ

Trong replication đồng bộ, thao tác ghi chỉ được xác nhận thành công sau khi dữ liệu đã được ghi bền vững theo chính sách trên các bản sao hoặc quorum được yêu cầu.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary
    participant R as Replica
    C->>P: Gửi yêu cầu ghi
    P->>R: Truyền thay đổi
    R-->>P: Xác nhận đã lưu bền vững
    P-->>C: Xác nhận ghi
~~~

Ưu điểm là giảm nguy cơ mất các ghi đã được xác nhận khi một nút gặp lỗi, nếu các giả định về quorum, flush và failure domain được đáp ứng. Nhược điểm là độ trễ ghi phụ thuộc đường truyền và thời gian xác nhận từ replica. Nếu replica hoặc mạng không sẵn sàng, hệ thống có thể phải chờ hoặc từ chối ghi để giữ cam kết đồng bộ.

Một số hệ thống xác nhận sau khi quorum đã lưu dữ liệu thay vì đợi mọi replica. Khi đó cần hiểu chính xác quorum nào được yêu cầu và điều kiện nào cho phép commit.

### Asynchronous replication — sao chép bất đồng bộ

Trong replication bất đồng bộ, primary có thể xác nhận ghi cho ứng dụng trước khi replica nhận đủ thay đổi. Dữ liệu được truyền sau đó theo hàng đợi hoặc log.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary
    participant R as Replica
    C->>P: Gửi yêu cầu ghi
    P-->>C: Xác nhận ghi tại primary
    P->>R: Truyền thay đổi sau
    R-->>P: Xác nhận đã áp dụng
~~~

Ưu điểm là giảm độ trễ ghi và giảm phụ thuộc vào đường truyền replica. Nhược điểm là nếu primary hỏng trước khi thay đổi được sao chép, replica có thể thiếu các ghi đã được ứng dụng nhìn thấy. Khoảng dữ liệu có nguy cơ mất được liên hệ với **Recovery Point Objective (RPO)**.

Ví dụ, nếu replica thường chậm 5 giây, sự cố primary có thể làm mất một phần thay đổi chưa được truyền trong khoảng đó. Độ trễ thực tế không cố định; nó phụ thuộc tải, mạng và tốc độ áp dụng log.

### Quorum và replication phân tán

Trong hệ thống có nhiều bản sao, một **quorum** là số lượng bản sao cần tham gia để một thao tác được chấp nhận hoặc một trạng thái được xem là có đủ xác nhận. Một thiết kế quorum thường cố gắng bảo đảm các tập quorum đọc/ghi giao nhau để tránh hai phía độc lập cùng xác nhận các trạng thái xung đột.

Với ba nút, một chính sách majority có thể yêu cầu ít nhất hai nút xác nhận một ghi. Nhưng con số quorum và bảo đảm nhất quán phụ thuộc giao thức cụ thể; không phải cứ có ba bản sao là tự động có nhất quán mạnh. Khi mạng bị chia cắt, hệ thống phải có quy tắc xác định phía nào tiếp tục phục vụ và phía nào từ chối ghi để tránh split-brain.

**Split-brain** xảy ra khi hai phía của hệ thống cùng tin mình là primary và nhận các ghi độc lập. Cần dùng quorum, fencing, lease hoặc cơ chế điều phối phù hợp để ngăn hai primary hoạt động đồng thời.

### Replication không phải backup

Replication có thể truyền cả thao tác xóa nhầm, dữ liệu bị mã hóa bởi ransomware hoặc lỗi logic của ứng dụng sang bản sao. Nếu bản sao luôn phản ánh trạng thái mới nhất, dữ liệu sai có thể nhanh chóng xuất hiện ở mọi replica.

Backup cần có lịch sử phiên bản hoặc bản sao độc lập, quyền xóa được kiểm soát, vị trí lưu trữ phù hợp và quy trình khôi phục đã kiểm thử. Một bản backup offline hoặc immutable giúp chống lại một số kịch bản xóa/sửa trái phép tốt hơn bản sao trực tuyến có cùng thông tin xác thực.

## Các dạng lỗi lưu trữ

Lỗi lưu trữ không chỉ là ổ đĩa ngừng quay. Một hệ thống có nhiều lớp phần cứng và phần mềm; lỗi có thể xuất hiện ở từng lớp.

### 1. Lỗi thiết bị vật lý

- **Lỗi cơ học HDD:** motor, đầu đọc/ghi hoặc cơ cấu cơ khí bị hỏng.
- **Lỗi bề mặt/sector:** một vùng trên đĩa không thể đọc hoặc ghi ổn định.
- **Hỏng NAND/SSD:** cell flash suy giảm, bộ điều khiển SSD lỗi hoặc thiết bị chạm ngưỡng dự phòng.
- **Lỗi điện tử:** bo mạch, nguồn, bộ điều khiển hoặc cổng kết nối gặp sự cố.
- **Cáp và backplane:** tiếp xúc kém, lỗi tín hiệu hoặc lỗi đường truyền có thể gây timeout và lỗi I/O.

Thiết bị có thể hỏng đột ngột hoặc phát ra dấu hiệu cảnh báo trước. SMART và telemetry của SSD có thể giúp phát hiện một số chỉ số bất thường, nhưng không dự đoán được mọi lỗi. Một ổ có SMART bình thường vẫn có thể hỏng bất ngờ.

### 2. Lỗi bộ điều khiển, firmware và đường truyền

RAID controller, HBA, firmware ổ đĩa, driver và bus lưu trữ đều có thể gây lỗi. Bộ điều khiển hỏng có thể khiến nhiều ổ cùng mất khả năng truy cập dù bản thân ổ vẫn còn dữ liệu. Firmware lỗi hoặc tương thích không tốt có thể gây timeout, reset thiết bị hoặc ghi dữ liệu sai.

Nguồn điện không ổn định hoặc mất điện đột ngột có thể làm gián đoạn ghi. Cache ghi volatile chưa được flush xuống thiết bị có thể làm mất các thay đổi đã được ứng dụng xác nhận nếu thiết kế không bảo vệ cache. Bộ điều khiển có pin/flash-backed write cache, ổ có power-loss protection và quy trình flush đúng giúp giảm rủi ro này.

### 3. Lỗi dữ liệu âm thầm (silent data corruption)

**Silent data corruption** xảy ra khi dữ liệu bị thay đổi hoặc trả về sai mà hệ thống không nhận được lỗi đọc/ghi rõ ràng. Nguyên nhân có thể nằm ở RAM, bus, controller, firmware, thiết bị hoặc phần mềm.

**Bit rot** thường chỉ sự suy giảm hoặc thay đổi bit theo thời gian trong dữ liệu lưu trữ. Nếu hệ thống chỉ đọc lại dữ liệu mà không có checksum đáng tin cậy, có thể không biết dữ liệu đã thay đổi.

Checksum hoặc hash giúp phát hiện nội dung khác với giá trị mong đợi. Tuy nhiên, checksum đơn thuần chỉ phát hiện sai khác; muốn tự sửa cần có bản sao đúng, parity còn đủ hoặc nguồn dữ liệu có thể tái tạo.

### 4. Lỗi logic và phần mềm

Một yêu cầu ghi sai, bug trong ứng dụng, lỗi hệ thống tệp, lỗi driver hoặc thao tác quản trị có thể làm hỏng dữ liệu dù ổ đĩa vẫn hoạt động bình thường.

Ví dụ:

- ứng dụng ghi nhầm dữ liệu vào bản ghi khác;
- lỗi cập nhật làm cơ sở dữ liệu ở trạng thái không nhất quán;
- hệ thống tệp bị lỗi sau khi tắt nguồn đột ngột;
- firmware hoặc driver xử lý sai lệnh flush;
- người quản trị format nhầm volume hoặc xóa thư mục.

RAID không thể biết dữ liệu nào là đúng về mặt nghiệp vụ. Nếu ứng dụng ghi dữ liệu sai nhưng các ổ vẫn ghi thành công, RAID sẽ lưu dữ liệu sai đó theo đúng cơ chế của nó.

### 5. Xóa nhầm, mã độc và tấn công

Người dùng có thể xóa nhầm tệp; script tự động có thể ghi đè dữ liệu; ransomware có thể mã hóa cả volume. Nếu dữ liệu được mirror hoặc replicate, thay đổi xấu có thể được truyền sang các bản sao.

Biện pháp cần thiết gồm backup có phiên bản, snapshot được bảo vệ, quyền xóa giới hạn, xác thực mạnh, kiểm soát thay đổi và bản sao offline/immutable. Snapshot cùng pool có thể hữu ích để quay lại thời điểm trước, nhưng không thay thế bản sao lưu ở miền lỗi khác.

### 6. Lỗi tương quan và lỗi toàn miền

Nhiều ổ không phải lúc nào cũng có lỗi độc lập. Chúng có thể cùng chịu một nguồn điện, nhiệt độ, rung động, firmware, lô sản xuất hoặc lỗi thao tác. Một sự cố chassis, backplane, controller, rack, phòng máy hoặc địa điểm có thể làm nhiều ổ cùng mất khả năng truy cập.

Đây là **correlated failure** hoặc lỗi theo miền (*failure domain*). Việc đặt các bản sao trên cùng một chassis không bảo vệ trước lỗi chassis. Đặt bản sao ở hai rack cùng nguồn điện cũng chưa chắc bảo vệ trước sự cố nguồn chung. Thiết kế dự phòng cần xác định rõ các miền lỗi muốn chịu được.

## Kiểm tra toàn vẹn, scrubbing và sửa lỗi

### Parity check và rebuild

Một hệ thống RAID có thể kiểm tra tính nhất quán của parity bằng cách đọc dữ liệu và tính lại parity để so sánh. Nếu parity không khớp, hệ thống biết có bất nhất nhưng trong một số cấu hình truyền thống không thể xác định chắc khối dữ liệu nào sai nếu không có checksum riêng.

Rebuild tái tạo khối bị thiếu do ổ lỗi. Nó khác với scrub: rebuild thay thế dữ liệu của một thành viên bị mất; scrub quét dữ liệu hiện có để phát hiện lỗi tiềm ẩn.

### Scrubbing

**Data scrubbing** là quá trình đọc có hệ thống dữ liệu và metadata để tìm lỗi đọc, checksum hoặc parity không nhất quán. Nếu hệ thống có đủ bản sao hoặc parity và biết bản nào đúng, nó có thể sửa dữ liệu lỗi trước khi lỗi nhỏ biến thành mất dữ liệu không thể phục hồi.

Ví dụ, một hệ thống tệp có checksum cho từng khối có thể đọc hai bản sao, phát hiện một bản không khớp checksum và lấy bản còn đúng để sửa. Với hệ thống chỉ có parity mà không có checksum đầu-cuối, việc phát hiện parity mismatch không phải lúc nào cũng chỉ ra chính xác dữ liệu nào bị hỏng.

Scrubbing cần chạy định kỳ với tần suất phù hợp. Quét quá thường xuyên có thể cạnh tranh I/O với ứng dụng; quét quá thưa làm lỗi tiềm ẩn tồn tại lâu. Cần giám sát lỗi đọc, checksum mismatch, tốc độ scrub và kết quả sửa chữa.

### Checksum đầu-cuối

Checksum được tính tại lớp dữ liệu và kiểm tra khi đọc giúp phát hiện lỗi xuyên suốt đường truyền từ ứng dụng đến thiết bị. Một checksum chỉ ở một tầng có thể không phát hiện được lỗi phát sinh sau khi checksum đã được tính hoặc trước khi dữ liệu được xác minh ở tầng khác.

Một số hệ thống lưu trữ như ZFS kết hợp checksum và các bản sao/parity để phát hiện và tự sửa một số dạng corruption. Tính năng cụ thể phụ thuộc cấu hình redundancy; nếu chỉ có một bản dữ liệu hỏng, checksum có thể báo lỗi nhưng không có nguồn đúng để sửa.

## RAID, replication và backup khác nhau thế nào?

| Cơ chế | Mục tiêu chính | Chịu lỗi ổ đĩa | Chịu lỗi máy/địa điểm | Chống xóa nhầm hoặc ransomware |
|---|---|---|---|---|
| RAID 1/5/6/10 | Tiếp tục truy cập khi một số ổ thành viên hỏng | Có, trong giới hạn mức RAID | Thường không nếu cùng chassis/host | Không |
| Replication | Có bản sao trên thiết bị/nút/địa điểm khác | Có thể | Có thể, nếu tách failure domain | Không tự động; thay đổi xấu có thể được sao chép |
| Backup có phiên bản | Khôi phục dữ liệu ở thời điểm trước | Có, nếu bản backup độc lập | Có, nếu lưu ở miền lỗi khác | Có thể, nếu bản backup được bảo vệ và còn phiên bản sạch |
| Snapshot | Quay lại trạng thái tại một thời điểm | Tùy nơi lưu snapshot | Thường không nếu cùng pool/host | Có thể hỗ trợ, nhưng quyền xóa và miền lỗi rất quan trọng |

RAID chủ yếu tăng khả năng chịu lỗi của nhóm ổ. Replication tăng số bản sao và có thể hỗ trợ chuyển đổi khi nút/địa điểm gặp sự cố. Backup giữ bản dữ liệu có thể khôi phục sau khi dữ liệu nguồn bị xóa, ghi sai hoặc bị mã hóa. Một hệ thống quan trọng thường kết hợp cả ba theo yêu cầu RPO/RTO và ngân sách.

## Thiết kế lưu trữ có khả năng chịu lỗi

Trước khi chọn RAID hoặc replication, cần xác định:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất tính theo thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để khôi phục dịch vụ.
- **Failure domain:** thành phần hoặc phạm vi lỗi mà hệ thống cần chịu được.
- **Workload:** tỷ lệ đọc/ghi, kích thước I/O, độ trễ, thông lượng và mức tăng dữ liệu.
- **Khả năng phục hồi:** backup có thể khôi phục đến đâu và đã được kiểm thử chưa.

Một số nguyên tắc thiết kế:

1. Chọn mức RAID theo số ổ, dung lượng, workload và số lỗi ổ cần chịu được.
2. Đặt hot spare hoặc quy trình thay ổ phù hợp để giảm thời gian degraded.
3. Giám sát tình trạng ổ, controller, nhiệt độ, lỗi đọc/ghi, rebuild và dung lượng trống.
4. Dùng UPS và thiết bị có cơ chế bảo vệ cache/nguồn khi yêu cầu durability cao.
5. Chạy scrub hoặc kiểm tra toàn vẹn định kỳ và theo dõi kết quả.
6. Replicate qua failure domain độc lập nếu cần chịu lỗi host, rack hoặc địa điểm.
7. Giữ backup có phiên bản, bản offline/immutable khi phù hợp và kiểm thử khôi phục định kỳ.
8. Ghi lại quy trình thay ổ, rebuild, failover và restore; người vận hành cần biết khi nào hệ thống đang degraded.

### Ví dụ lựa chọn cho máy chủ tệp

Một máy chủ tệp có sáu ổ 4 TB cần dung lượng hữu ích lớn và muốn tiếp tục hoạt động khi tối đa hai ổ hỏng trong nhóm. RAID 6 có dung lượng danh nghĩa khoảng 16 TB và chịu được hai lỗi ổ bất kỳ. Nếu workload có nhiều ghi ngẫu nhiên và cần độ trễ thấp, RAID 10 có thể được cân nhắc, nhưng dung lượng danh nghĩa chỉ khoảng 12 TB và khả năng chịu lỗi phụ thuộc cặp mirror.

Dù chọn RAID 6 hay RAID 10, máy chủ vẫn cần backup độc lập. Nếu người dùng xóa nhầm thư mục, RAID sẽ phản ánh thao tác xóa trên toàn nhóm; backup có phiên bản mới giúp phục hồi dữ liệu. Nếu yêu cầu tiếp tục phục vụ khi cả máy chủ hoặc rack hỏng, cần thêm replication sang một failure domain khác và kiểm thử quy trình failover.

### Ví dụ phân tích một sự cố

Giả sử một nhóm RAID 5 có bốn ổ. Một ổ báo lỗi và nhóm chuyển sang degraded mode. Quản trị viên thay ổ và bắt đầu rebuild. Trong lúc rebuild, một sector trên ổ còn lại không đọc được:

1. RAID 5 đã dùng toàn bộ parity để tái tạo dữ liệu của ổ đầu tiên bị mất.
2. Sector lỗi trên ổ còn lại tạo thêm một phần dữ liệu không thể đọc.
3. Nếu không có bản sao hoặc thông tin toàn vẹn khác đủ để khôi phục sector đó, dữ liệu tương ứng có thể mất.
4. Nếu có backup độc lập, phần dữ liệu không tái tạo được có thể được phục hồi từ backup; nếu không, cần đánh giá phạm vi hỏng và khả năng phục hồi còn lại.

RAID 6 có thêm parity để chịu được hai lỗi ổ thành viên, nhưng cũng không thay thế backup khi dữ liệu bị xóa, mã hóa hoặc lỗi logic. Mỗi cơ chế chỉ bảo vệ trước những dạng lỗi nằm trong giả định thiết kế của nó.

## Những hiểu lầm thường gặp

- **“RAID là backup.”** RAID giúp nhóm lưu trữ tiếp tục hoạt động khi một số ổ hỏng; nó không giữ lịch sử dữ liệu và không bảo vệ khỏi xóa nhầm hoặc ransomware.
- **“RAID 0 là một mức RAID có dự phòng.”** RAID 0 chỉ striping, không có mirror hoặc parity.
- **“RAID 5 chịu được hai ổ hỏng.”** RAID 5 chỉ chịu được một ổ thành viên hỏng; RAID 6 được thiết kế để chịu tối đa hai.
- **“RAID 10 luôn chịu được hai ổ hỏng bất kỳ.”** Khả năng chịu nhiều lỗi phụ thuộc các ổ hỏng có cùng nằm trong một cặp mirror hay không.
- **“Parity là một bản sao đầy đủ.”** Parity là thông tin dư thừa được tính từ dữ liệu; nó cần các khối còn lại để tái tạo khối bị mất.
- **“Replication đồng bộ luôn không có mất dữ liệu.”** Bảo đảm phụ thuộc quorum, điều kiện xác nhận bền vững, failure domain và giao thức cụ thể.
- **“Replication thay thế backup.”** Xóa nhầm hoặc dữ liệu bị mã hóa có thể được sao chép sang replica.
- **“SMART báo tốt nghĩa là ổ chắc chắn không hỏng.”** SMART cung cấp chỉ số và cảnh báo hữu ích nhưng không dự đoán được mọi lỗi.
- **“Rebuild chỉ là thao tác nền không ảnh hưởng hệ thống.”** Rebuild tiêu thụ I/O và làm tăng tải lên các ổ còn lại; trong thời gian đó nhóm có thể dễ tổn thương hơn.
- **“Có parity thì mọi lỗi dữ liệu đều tự sửa được.”** Muốn sửa cần xác định được dữ liệu đúng và còn đủ thông tin dư thừa; parity mismatch đơn lẻ có thể không chỉ ra block nào sai.

## Ghi nhớ

RAID kết hợp nhiều ổ để tăng hiệu năng, dung lượng hoặc khả năng chịu lỗi. Striping phân phối dữ liệu, mirroring lưu nhiều bản sao và parity lưu thông tin dư thừa để tái tạo dữ liệu bị mất trong giới hạn thiết kế. RAID 0 không có dự phòng; RAID 1 dùng mirror; RAID 5 chịu một lỗi ổ; RAID 6 chịu hai lỗi ổ; RAID 10 stripe trên các cặp mirror và chịu lỗi tùy vị trí các ổ hỏng.

Replication tạo bản sao ở thiết bị hoặc failure domain khác; sao chép đồng bộ chờ xác nhận theo chính sách trước khi trả lời ghi, còn sao chép bất đồng bộ có thể có độ trễ và nguy cơ mất các thay đổi chưa truyền. RAID và replication không thay thế backup có phiên bản. Lỗi lưu trữ có thể đến từ thiết bị, controller, firmware, nguồn điện, corruption âm thầm, lỗi logic, thao tác người dùng hoặc sự cố toàn miền. Thiết kế đáng tin cậy cần kết hợp dự phòng phù hợp, checksum/scrubbing, giám sát, quy trình rebuild, backup độc lập và kiểm thử khôi phục.

