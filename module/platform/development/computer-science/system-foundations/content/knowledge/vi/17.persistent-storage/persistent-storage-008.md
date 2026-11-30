# Checksum, phát hiện hỏng âm thầm và kiểm tra toàn vẹn định kỳ

Một file có thể vẫn tồn tại, dung lượng không đổi và thao tác đọc vẫn trả về đủ byte nhưng nội dung bên trong đã khác với lúc được ghi. Một bit bị đảo, một block bị ghi nhầm vị trí, dữ liệu cũ xuất hiện thay dữ liệu mới hoặc một bản sao lưu bị hỏng sau nhiều tháng có thể không tạo ra lỗi I/O rõ ràng. Ứng dụng chỉ phát hiện vấn đề khi giải mã thất bại, dữ liệu nghiệp vụ sai hoặc người dùng báo kết quả bất thường. Đây là nhóm sự cố thường được gọi là **hỏng dữ liệu âm thầm (silent data corruption)**.

Checksum và hash giúp phát hiện thay đổi bằng cách tính một giá trị kiểm tra từ dữ liệu rồi đối chiếu khi đọc hoặc sao chép. Filesystem có thể lưu checksum theo block, xác minh khi đọc và chạy scrub để quét dữ liệu định kỳ. Nếu có bản sao hoặc parity còn tốt, một số hệ thống có thể tự sửa block hỏng. Nếu không có nguồn dữ liệu đáng tin cậy khác, checksum chỉ cho biết dữ liệu không khớp; nó không thể tự tái tạo nội dung ban đầu.

Một chiến lược toàn vẹn tốt kết hợp nhiều lớp: kiểm tra ở ứng dụng, checksum trong filesystem hoặc storage engine, khả năng phát hiện/sửa lỗi của thiết bị, bản sao độc lập và kiểm tra backup bằng cách khôi phục thử. **Phát hiện lỗi, sửa lỗi và chứng minh khả năng khôi phục là ba việc khác nhau.** Bài học này giải thích cách phối hợp chúng để dữ liệu không chỉ được lưu mà còn có thể được tin cậy khi đọc lại.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích silent data corruption, bit rot, torn write, misdirected write và các nguồn gây hỏng dữ liệu.
2. Phân biệt checksum, CRC, non-cryptographic hash và cryptographic hash.
3. Giải thích xác suất va chạm và giới hạn của một giá trị checksum hữu hạn.
4. Mô tả cách filesystem gắn checksum với block dữ liệu và metadata.
5. Giải thích checksum tree, Merkle tree và lý do metadata checksum cũng cần được bảo vệ.
6. Phân biệt phát hiện hỏng dữ liệu với sửa chữa dữ liệu.
7. So sánh checksum với ECC RAM, ECC của thiết bị lưu trữ và RAID parity.
8. Mô tả cách ZFS và Btrfs dùng checksum để phát hiện lỗi và sửa từ bản sao hợp lệ khi có thể.
9. Giải thích scrub, kiểm tra SMART, filesystem check và backup verification khác nhau ra sao.
10. Thiết kế kiểm tra checksum ở cấp file, chunk và bản sao lưu.
11. Bảo vệ manifest checksum khỏi bị thay đổi cùng dữ liệu.
12. Thiết kế lịch scrub và quy trình xử lý checksum mismatch.
13. Theo dõi metric để phát hiện xu hướng lỗi trước khi mất khả năng sửa.
14. Xây dựng quy trình migration, backup và restore có kiểm tra toàn vẹn.

## 1. Hỏng dữ liệu âm thầm là gì?

### 1.1. Lỗi đọc rõ ràng và lỗi âm thầm

Lỗi đọc rõ ràng thường được hệ thống báo trực tiếp: thiết bị trả lỗi I/O, filesystem báo block không đọc được hoặc syscall trả lỗi. Ứng dụng có thể biết thao tác thất bại.

Hỏng dữ liệu âm thầm khác ở chỗ thao tác đọc vẫn thành công về mặt giao diện. Kernel hoặc thiết bị trả đủ byte, nhưng một phần nội dung đã sai. Nếu không có checksum, hash, cấu trúc dữ liệu có kiểm tra hoặc invariant nghiệp vụ, ứng dụng có thể sử dụng dữ liệu sai như dữ liệu hợp lệ.

Ví dụ:

- Một ảnh được đọc đủ kích thước nhưng vài pixel đã thay đổi.
- Một block database có bit bị đảo nhưng vẫn có cấu trúc gần giống hợp lệ.
- Một file backup được copy đủ byte nhưng nội dung ở một vùng đã hỏng từ trước.
- Một block dữ liệu được ghi nhầm vào địa chỉ logic khác.
- Một replica trả về phiên bản cũ nhưng không có lỗi đọc.

### 1.2. Các dạng hỏng thường gặp

| Dạng lỗi | Mô tả | Biểu hiện có thể thấy |
| --- | --- | --- |
| Bit flip | Một hoặc nhiều bit thay đổi ngoài ý muốn | Nội dung khác nhưng vẫn đọc đủ byte |
| Bit rot | Cách gọi chung cho suy giảm hoặc biến đổi dữ liệu theo thời gian | Checksum không còn khớp |
| Torn write | Chỉ một phần đơn vị ghi được cập nhật khi mất điện hoặc lỗi | Block chứa hỗn hợp dữ liệu cũ và mới |
| Misdirected write | Dữ liệu được ghi vào vị trí không đúng | Block khác bị thay đổi, block đích giữ dữ liệu cũ |
| Stale data | Đọc lại phiên bản cũ hoặc dữ liệu chưa được cập nhật | Nội dung hợp lệ về cấu trúc nhưng sai phiên bản |
| Silent firmware/controller corruption | Lỗi trong firmware, controller, DMA hoặc đường truyền nội bộ | Thiết bị báo đọc thành công nhưng payload sai |
| Memory corruption | Dữ liệu bị thay đổi trong RAM trước khi ghi hoặc sau khi đọc | File lưu xuống đã chứa nội dung sai |

### 1.3. Nguồn gây hỏng

Hỏng dữ liệu có thể phát sinh ở nhiều tầng:

- Media lưu trữ suy giảm, lỗi cell NAND hoặc sector.
- Firmware thiết bị, controller hoặc cache ghi có lỗi.
- Cáp, backplane, bus hoặc đường truyền dữ liệu bị nhiễu.
- RAM hoặc DMA làm thay đổi dữ liệu trước khi storage ghi.
- Mất điện, reset hoặc lỗi phần mềm giữa một chuỗi cập nhật.
- Lỗi driver, filesystem hoặc storage stack.
- Bug ứng dụng ghi sai offset, ghi nhầm file hoặc tái sử dụng buffer.
- Sao chép, migration hoặc restore bị gián đoạn.
- Replica hoặc backup đã chứa dữ liệu hỏng từ trước.

Không phải mọi lỗi đều là bit rot. Kiểm tra checksum có thể phát hiện dữ liệu khác kỳ vọng, nhưng để tìm nguyên nhân cần đối chiếu log, thiết bị, phần mềm và lịch sử thao tác.

### 1.4. Hỏng dữ liệu khác mất dữ liệu

- **Mất dữ liệu:** nội dung không còn đọc được hoặc không còn bản sao.
- **Hỏng dữ liệu:** nội dung vẫn đọc được nhưng sai.
- **Mất tính nhất quán:** nhiều phần dữ liệu không còn thỏa invariant chung.
- **Mất khả dụng:** dữ liệu có thể còn nguyên nhưng hệ thống không phục vụ được.

Một hệ thống có thể có nhiều replica và vẫn không an toàn nếu mọi replica đã nhận cùng một nội dung sai. Số lượng bản sao không tự chứng minh tính đúng đắn.

## 2. Checksum và hash

### 2.1. Checksum là gì?

**Checksum** là giá trị được tính từ một dãy byte để kiểm tra dữ liệu có thay đổi so với một thời điểm tham chiếu hay không. Khi ghi, hệ thống tính checksum và lưu cùng metadata. Khi đọc, hệ thống tính lại checksum từ byte nhận được rồi so sánh.

Nếu hai giá trị khác nhau, dữ liệu đã thay đổi hoặc có lỗi trong quá trình tính/lưu/đọc checksum. Nếu hai giá trị giống nhau, dữ liệu vượt qua phép kiểm tra đó; điều này không phải chứng minh tuyệt đối rằng mọi byte đều đúng.

Checksum có thể có độ dài ngắn và tính toán nhanh. Ví dụ CRC thường được dùng để phát hiện lỗi truyền hoặc lỗi ngẫu nhiên.

### 2.2. Hash

**Hash function** ánh xạ dữ liệu có độ dài bất kỳ thành một giá trị có độ dài cố định. Một hash có thể dùng để kiểm tra toàn vẹn, định danh nội dung, xây dựng Merkle tree hoặc làm thành phần của giao thức bảo mật.

Không phải hash nào cũng phù hợp cho cùng một mục đích. Một số hash tối ưu tốc độ và phát hiện thay đổi ngẫu nhiên; hash mật mã được thiết kế để chống các kiểu tấn công tìm va chạm hoặc tạo dữ liệu có hash mục tiêu.

### 2.3. CRC

Cyclic Redundancy Check (CRC) dùng phép toán trên đa thức nhị phân để tạo giá trị kiểm tra. CRC rất hữu ích để phát hiện nhiều dạng lỗi ngẫu nhiên, đặc biệt lỗi theo cụm (burst error), với chi phí tính toán thấp.

CRC không phải cơ chế xác thực chống kẻ tấn công. Một người có thể sửa payload rồi tính lại CRC. Vì vậy, CRC phù hợp cho phát hiện lỗi truyền/lưu trữ ngẫu nhiên nhưng không thay thế MAC hoặc chữ ký số khi cần chống giả mạo.

### 2.4. Hash không mật mã

Một số hash không mật mã được tối ưu cho tốc độ, ví dụ xxHash hoặc các hash tương tự. Chúng có thể phù hợp để kiểm tra thay đổi ngẫu nhiên, phân vùng dữ liệu hoặc so sánh nội dung trong môi trường tin cậy.

Chúng không được thiết kế để chống đối thủ chủ động. Nếu dữ liệu đến từ nguồn không tin cậy và cần xác thực, dùng cơ chế mật mã phù hợp.

### 2.5. Cryptographic hash

Các hàm như SHA-256 hoặc SHA-512 được thiết kế để khó tìm hai đầu vào khác nhau có cùng hash và khó tìm dữ liệu khớp một hash cho trước. Chúng phù hợp cho manifest backup, artifact, file tải xuống và kiểm tra toàn vẹn khi manifest được bảo vệ đáng tin cậy.

Cryptographic hash vẫn không tự xác thực nguồn gốc. Nếu kẻ tấn công có thể thay cả file lẫn manifest, họ có thể tính hash mới. Muốn xác thực, cần HMAC với khóa bí mật hoặc chữ ký số với khóa riêng được bảo vệ.

### 2.6. So sánh các lựa chọn

| Cơ chế | Mục tiêu chính | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| Parity bit | Phát hiện một số lỗi bit đơn giản | Rất rẻ | Không phát hiện mọi mẫu lỗi |
| CRC | Phát hiện lỗi ngẫu nhiên/burst | Nhanh, hiệu quả cho frame/block | Không chống sửa đổi có chủ đích |
| Hash không mật mã | So sánh/định danh nhanh | Hiệu năng cao | Không chống va chạm có chủ đích |
| SHA-256 | Hash mật mã | Phù hợp manifest và xác minh nội dung | Tốn CPU hơn CRC, không tự xác thực manifest |
| HMAC | Xác thực bằng khóa bí mật | Phát hiện sửa đổi khi khóa an toàn | Hai bên cần quản lý khóa |
| Chữ ký số | Xác thực nguồn phát hành | Có thể kiểm tra bằng public key | Cần quản lý khóa và quy trình ký |

### 2.7. Va chạm checksum

Vì checksum có số bit hữu hạn, nhiều dữ liệu khác nhau cuối cùng có thể cho cùng một giá trị. Đó là **collision**.

Với một checksum n bit có phân phối gần đều, xác suất một lỗi ngẫu nhiên cụ thể tình cờ tạo cùng giá trị xấp xỉ \(2^{-n}\). Khi so sánh nhiều cặp dữ liệu, hiệu ứng birthday khiến xác suất xuất hiện ít nhất một va chạm tăng nhanh hơn theo số mẫu.

Không cần ghi nhớ một con số xác suất duy nhất cho mọi hệ thống. Cần chọn thuật toán theo kích thước dữ liệu, loại lỗi, threat model và chi phí kiểm tra.

## 3. Checksum được gắn với block dữ liệu như thế nào?

### 3.1. Checksum theo block

Filesystem hoặc storage engine có thể chia dữ liệu thành block, tính checksum cho từng block và lưu checksum trong metadata riêng.

~~~text
Logical file
    │
    ├── Block 0 ──> checksum 0
    ├── Block 1 ──> checksum 1
    ├── Block 2 ──> checksum 2
    └── Block 3 ──> checksum 3

Khi đọc Block 2:
    đọc payload ──> tính checksum mới
                       │
                       ▼
              so sánh checksum 2
                 /           \
             khớp             lệch
              │                │
           trả dữ liệu      báo lỗi / tìm bản sao tốt
~~~

Nếu checksum theo block, hệ thống có thể xác định vùng dữ liệu bị hỏng với độ hạt nhỏ hơn checksum cho toàn file. Kích thước block là một đánh đổi: block nhỏ tăng metadata và số phép kiểm tra; block lớn giảm overhead nhưng một lỗi có thể làm mất khả năng xác định chính xác phần byte bị ảnh hưởng.

### 3.2. Checksum metadata

Filesystem cũng cần bảo vệ metadata như cây thư mục, extent map, inode hoặc cấu trúc phân bổ block. Nếu payload có checksum nhưng metadata chỉ sai mapping, hệ thống có thể đọc nhầm block hoặc không tìm được payload.

Checksum metadata giúp phát hiện một số lỗi trong chính cấu trúc mô tả dữ liệu. Một số filesystem bảo vệ cả metadata và data; mức độ, mặc định và tùy chọn khác nhau.

### 3.3. Bảo vệ checksum của checksum

Nếu checksum được lưu trong cùng một cấu trúc có thể hỏng, bản thân giá trị kiểm tra cũng cần được bảo vệ. Một hệ thống có thể dùng checksum cho metadata, checksum tree hoặc Merkle tree để tạo chuỗi kiểm tra tới một root hash đáng tin cậy.

### 3.4. Merkle tree

Merkle tree là cấu trúc cây mà mỗi nút cha chứa hash được tính từ hash của các nút con. Lá thường đại diện cho block hoặc chunk dữ liệu.

~~~text
                 Root hash
                /         \
           Hash A         Hash B
           /   \           /   \
        H0      H1       H2      H3
        │       │        │       │
      Block0  Block1   Block2  Block3
~~~

Nếu Block2 thay đổi, H2 và các hash cha trên đường lên root sẽ thay đổi. Khi root hash được lưu ở vị trí đáng tin cậy, hệ thống có thể xác minh một phần cây mà không cần đọc lại mọi block để xác minh từng lần.

Merkle tree được dùng trong storage engine, hệ thống phân tán, content-addressed storage và một số giao thức đồng bộ dữ liệu.

### 3.5. Gắn checksum với vị trí và phiên bản

Chỉ hash payload có thể không phát hiện mọi lỗi logic như block cũ được trả về đúng nội dung nhưng sai vị trí. Một thiết kế mạnh hơn có thể đưa thêm logical block address, object ID, generation hoặc version vào dữ liệu được hash:

\[
Checksum = H(object\_id \parallel block\_index \parallel generation \parallel payload)
\]

Khi đó, cùng payload nhưng sai block index hoặc generation sẽ không còn khớp. Cách làm này giúp phát hiện misdirected write hoặc stale block trong một số thiết kế, miễn là metadata nhận dạng cũng được bảo vệ.

## 4. End-to-end data integrity

### 4.1. Vì sao chỉ kiểm tra ở thiết bị chưa đủ?

Một thiết bị có thể dùng ECC nội bộ để phát hiện hoặc sửa một số lỗi trong NAND/sector. Nhưng dữ liệu còn đi qua controller, DMA, RAM, kernel, filesystem, thư viện và ứng dụng. Lỗi có thể phát sinh ở bất kỳ tầng nào sau hoặc trước điểm kiểm tra của thiết bị.

Nguyên tắc end-to-end là kiểm tra dữ liệu tại nơi có đủ thông tin để biết nội dung nào được mong đợi. Ví dụ ứng dụng có thể giữ hash của object đã commit và xác minh payload sau khi đọc.

### 4.2. Các lớp bảo vệ

| Tầng | Cơ chế | Có thể phát hiện/giảm loại lỗi nào? |
| --- | --- | --- |
| RAM | ECC memory | Một số lỗi bit trong bộ nhớ; có thể sửa hoặc báo lỗi theo khả năng phần cứng |
| Bus/DMA | Parity/ECC hoặc bảo vệ nền tảng | Một số lỗi truyền nội bộ |
| Thiết bị lưu trữ | ECC sector/page, firmware checks | Một số lỗi media và truyền nội bộ thiết bị |
| RAID/storage pool | Mirror/parity và checksum nếu có | Hỏng thành viên và một số silent corruption |
| Filesystem | Data/metadata checksum | Thay đổi payload hoặc cấu trúc được bảo vệ |
| Storage engine | Page checksum, WAL checksum, object hash | Hỏng trang, log hoặc object theo thiết kế |
| Ứng dụng | End-to-end hash/MAC và invariant | Nội dung sai so với giá trị ứng dụng mong đợi |
| Backup system | Manifest, catalog verification, restore test | Hỏng trong copy, lưu giữ hoặc quy trình phục hồi |

Không phải hệ thống nào cũng có mọi lớp. Các lớp bổ sung cho nhau, không phải cơ chế nào cũng thay thế được cơ chế khác.

### 4.3. ECC khác checksum

ECC (Error-Correcting Code) thêm thông tin dư thừa để có thể phát hiện và trong một số giới hạn sửa lỗi. Checksum thường chỉ cho biết dữ liệu không khớp; nó không tự sửa được.

Ví dụ, ECC RAM có thể sửa một số lỗi bit đơn và báo lỗi không sửa được theo khả năng module/controller. CRC của block có thể phát hiện block sai nhưng cần bản sao hoặc parity để tái tạo nội dung.

### 4.4. Kiểm tra ở nhiều ranh giới

Một ứng dụng có thể tính hash trước khi gửi dữ liệu sang storage service, storage service tính lại sau khi nhận, filesystem xác minh khi đọc block và backup job kiểm tra hash sau khi copy. Nếu các hash khớp tại từng ranh giới, ta có bằng chứng mạnh hơn rằng payload không thay đổi trong pipeline.

Tuy nhiên, nếu hash đầu vào được tính từ dữ liệu đã hỏng ngay từ đầu, mọi tầng sau vẫn có thể nhất quán với nội dung sai. Cần xác định nguồn nào là authoritative và kiểm tra invariant nghiệp vụ.

## 5. RAID parity không thay thế checksum

### 5.1. RAID bảo vệ khả năng phục hồi thành viên

RAID 1 lưu bản sao trên nhiều thành viên; RAID 5/6 lưu parity để tái tạo dữ liệu khi một hoặc nhiều thành viên hỏng trong giới hạn của cấp RAID. Những cơ chế này giúp tiếp tục truy cập khi có lỗi thiết bị.

Nhưng redundancy không tự xác định bản sao nào đúng nếu hai bản có nội dung khác nhau mà không có checksum hoặc nguồn tham chiếu.

### 5.2. Parity consistency không chứng minh dữ liệu đúng

Parity có thể thỏa phương trình RAID dù nội dung dữ liệu đã sai. Ví dụ, nếu một block dữ liệu bị ghi nhầm và parity được cập nhật tương ứng, parity vẫn nhất quán với dữ liệu sai đó.

Vì vậy, parity check có thể phát hiện một số inconsistency giữa data và parity, nhưng không chứng minh payload là nội dung ứng dụng đã ghi ban đầu.

### 5.3. RAID mirror cũng có thể sao chép lỗi

Nếu dữ liệu sai được gửi tới cả hai thành viên mirror, hai bản sao có thể giống nhau nhưng đều sai. Nếu không có checksum hoặc bản tham chiếu độc lập, hệ thống không biết bản nào đáng tin.

Một hệ thống có checksum theo block có thể xác định replica nào khớp checksum đã lưu. Nếu một bản hợp lệ, nó có thể sửa bản kia.

### 5.4. Write hole và torn write

Trong RAID có parity, mất điện giữa cập nhật data và parity có thể để lại trạng thái không nhất quán, thường được gọi là write hole. Các hệ thống dùng journal, write-intent bitmap, battery-backed cache hoặc cơ chế khác để giảm rủi ro.

Checksum không tự làm một write trở thành atomic. Cần phân biệt:
- Checksum phát hiện payload không khớp.
- Journal hoặc atomic-write mechanism quản lý cập nhật dở dang.
- RAID parity/redundancy hỗ trợ tái tạo khi thành viên hỏng.

## 6. Filesystem checksum: ZFS và Btrfs

### 6.1. ZFS

ZFS thiết kế checksum như một phần của đường dữ liệu. Khi ghi block, ZFS tính checksum và lưu giá trị trong metadata của cây dữ liệu. Khi đọc, checksum được tính lại và so sánh. Metadata cũng được bảo vệ bằng checksum theo cấu trúc của pool.

Khi có mirror hoặc RAID-Z đủ redundancy, ZFS có thể đọc bản sao khác, xác định bản khớp checksum và sửa bản hỏng. Đây thường được gọi là self-healing. Nếu không còn bản hợp lệ, checksum mismatch giúp phát hiện lỗi nhưng dữ liệu có thể không phục hồi được.

### 6.2. Scrub trong ZFS

Scrub đọc các block đã cấp phát trong pool, xác minh checksum và dùng redundancy để sửa lỗi nếu có thể. Scrub không chỉ đọc metadata hoặc một vài file gần đây; nó quét dữ liệu đang được quản lý bởi pool theo cơ chế của ZFS.

~~~sh
zpool scrub tank
zpool status -v tank
~~~

Lệnh đầu khởi động scrub pool tên tank; lệnh sau xem tiến độ, lỗi và trạng thái. Tên pool chỉ là ví dụ. Scrub có thể tạo tải I/O đáng kể, nên cần lên lịch theo năng lực thiết bị và cửa sổ vận hành.

### 6.3. Btrfs

Btrfs lưu checksum cho metadata và mặc định kiểm tra checksum dữ liệu file trong các profile hỗ trợ, trừ các trường hợp được cấu hình như nodatasum hoặc các đường dữ liệu đặc biệt. Khi đọc hoặc scrub, Btrfs so sánh checksum để phát hiện mismatch.

Nếu filesystem có bản sao hợp lệ theo RAID profile và kernel/filesystem có thể xác định bản đúng, scrub có thể sửa dữ liệu hỏng. Khả năng repair phụ thuộc profile, phiên bản và trạng thái các bản sao; một volume đơn không có redundancy không thể tái tạo block chỉ từ checksum.

~~~sh
btrfs scrub start -B /mnt/data
btrfs scrub status /mnt/data
~~~

Lệnh ví dụ chạy scrub đồng bộ trên filesystem được mount tại /mnt/data rồi xem trạng thái. Cần chọn mount point thực tế và có quyền phù hợp.

### 6.4. Filesystem journaling không đồng nghĩa data checksum

Journaling chủ yếu giúp filesystem phục hồi cấu trúc hoặc thứ tự cập nhật sau crash theo chế độ được cấu hình. Điều đó không có nghĩa mọi payload file đều được checksum và xác minh khi đọc.

Một filesystem có thể có metadata checksum nhưng không checksum toàn bộ file data theo mặc định. Cần đọc tài liệu filesystem và tùy chọn mount/feature đang bật thay vì suy ra từ việc filesystem có journal.

### 6.5. Chọn filesystem theo yêu cầu

Khi đánh giá hệ thống lưu trữ, hãy hỏi:

- Data block có checksum không?
- Metadata có checksum không?
- Checksum algorithm nào được dùng?
- Scrub có kiểm tra mọi block đã cấp phát không?
- Có thể tự sửa từ mirror/parity không?
- Khi không thể sửa, lỗi được báo ở đâu?
- Snapshot, send/receive hoặc replication có bảo toàn checksum không?
- Có trường hợp nào bỏ qua checksum không?

## 7. Scrub và các loại kiểm tra khác

### 7.1. Scrub là gì?

**Scrub** là quá trình đọc có hệ thống các vùng dữ liệu đã lưu và xác minh checksum hoặc consistency metadata. Mục tiêu là phát hiện lỗi tiềm ẩn trước khi block đó được ứng dụng yêu cầu sau nhiều tháng.

Scrub đặc biệt hữu ích cho dữ liệu ít được đọc. Nếu một block hiếm khi truy cập bị hỏng, lỗi có thể nằm im lâu; khi replica khác hỏng sau đó, hệ thống mất cơ hội sửa. Scrub làm các block được kiểm tra chủ động.

### 7.2. Scrub khác filesystem check

Filesystem check (ví dụ fsck) chủ yếu kiểm tra và/hoặc sửa cấu trúc filesystem theo công cụ cụ thể: inode, allocation bitmap, directory entry, journal consistency. Scrub xác minh dữ liệu/metadata theo checksum và có thể repair từ redundancy nếu filesystem hỗ trợ.

Một số filesystem hoặc công cụ có chức năng giao nhau, nhưng hai khái niệm không đồng nghĩa.

### 7.3. Scrub khác SMART self-test

SMART là tập cơ chế báo cáo trạng thái và một số phép tự kiểm tra do thiết bị lưu trữ cung cấp. SMART long self-test có thể đọc/kiểm tra media theo cách thiết bị hỗ trợ, nhưng không biết checksum ứng dụng mong đợi cho từng object.

Scrub kiểm tra dữ liệu theo checksum filesystem/storage pool. Hai phép kiểm tra bổ sung cho nhau.

### 7.4. Scrub khác backup verification

Scrub kiểm tra dữ liệu đang nằm trên một filesystem/pool. Backup verification kiểm tra bản sao lưu, catalog hoặc khả năng khôi phục. Một pool khỏe mạnh không chứng minh backup ở nơi khác đọc được; backup có checksum đúng cũng không chứng minh quy trình restore hoạt động.

### 7.5. Lập lịch scrub

Tần suất phụ thuộc:

- Mức quan trọng và thời gian lưu giữ dữ liệu.
- Dung lượng pool và thời gian cần để quét.
- Tỷ lệ thay đổi dữ liệu.
- Loại media và lịch sử lỗi.
- Redundancy và khả năng repair.
- I/O budget và SLA của workload.

Không có một lịch duy nhất cho mọi hệ thống. Pool lớn có thể cần nhiều giờ hoặc nhiều ngày để scrub; cần theo dõi tiến độ và tránh để scrub chồng lấn không kiểm soát.

## 8. Quy trình phát hiện và sửa checksum mismatch

### 8.1. Khi checksum không khớp

Một mismatch cho biết payload đọc được không khớp với giá trị kiểm tra đã lưu. Quy trình nên:

1. Ghi nhận object/block, offset, thời điểm và loại checksum.
2. Giữ lại log, counter và trạng thái pool trước khi sửa.
3. Tránh tiếp tục ghi đè lên nguồn dữ liệu duy nhất có thể còn đúng.
4. Yêu cầu filesystem/storage đọc bản sao khác nếu có.
5. Xác minh bản thay thế bằng checksum đã bảo vệ.
6. Sửa block lỗi nếu hệ thống hỗ trợ và có bản hợp lệ.
7. Đọc lại sau sửa và chạy kiểm tra liên quan.
8. Nếu không có bản đúng, đánh dấu dữ liệu unrecoverable và phục hồi từ backup hoặc nguồn authoritative.
9. Tìm nguyên nhân gốc: thiết bị, RAM, controller, cáp, driver, firmware hoặc ứng dụng.
10. Ghi nhận lỗi và theo dõi xem có tái diễn không.

### 8.2. Có redundancy và không có redundancy

| Trạng thái | Kết quả có thể xảy ra |
| --- | --- |
| Checksum lệch, có một replica khớp | Chọn replica hợp lệ và repair bản hỏng |
| Checksum lệch, parity đủ và dữ liệu nguồn xác định được | Tái tạo block theo cơ chế storage |
| Checksum lệch, mọi replica đều lệch | Không biết bản đúng nếu không có nguồn khác |
| Checksum metadata hỏng | Có thể không xác định được vị trí hoặc mapping của dữ liệu |
| Không có checksum | Có thể không phát hiện nội dung sai nếu cấu trúc vẫn đọc được |

Redundancy chỉ có ích khi các bản sao không cùng chịu một lỗi logic và có cơ chế xác định bản đúng.

### 8.3. Không sửa bằng cách chép mù

Nếu hai bản sao khác nhau, không nên chọn bản mới hơn theo timestamp một cách máy móc. Timestamp có thể sai, clock có thể lệch và replica mới hơn có thể đã nhận dữ liệu hỏng.

Hãy đối chiếu checksum authoritative, transaction log, version ID, application invariant hoặc bản backup đã xác minh. Khi chưa xác định được nguồn đúng, giữ nguyên các bản để điều tra.

### 8.4. Repair không xóa nguyên nhân

Self-healing khôi phục block từ bản tốt nhưng không nhất thiết sửa được thiết bị, cáp hoặc controller gây lỗi. Nếu lỗi tiếp tục xuất hiện, scrub sau đó có thể lại phát hiện mismatch.

Sau repair, kiểm tra counter, SMART, kernel log, controller log và xu hướng lỗi theo thời gian. Nhiều lỗi lặp lại có thể là dấu hiệu cần thay thiết bị hoặc điều tra đường dữ liệu.

## 9. Kiểm tra toàn vẹn ở cấp file và backup

### 9.1. Manifest checksum

Một manifest có thể lưu tên file, kích thước, thuật toán hash và giá trị hash:

~~~text
algorithm: SHA-256
path: database-backup-2026-11-29.tar
size_bytes: 734003200
digest: <64 ký tự hex>
created_at: 2026-11-29T02:00:00Z
backup_id: backup-2026-11-29-0200
~~~

Manifest giúp xác minh file sau copy, upload hoặc restore. Cần lưu manifest ở nơi có quyền truy cập và vòng đời phù hợp. Nếu manifest nằm cạnh file và có thể bị thay cùng file, kẻ tấn công hoặc lỗi logic có thể làm cả hai cùng thay đổi.

### 9.2. Tạo và kiểm tra SHA-256 bằng công cụ hệ thống

~~~sh
sha256sum database-backup.tar > database-backup.tar.sha256
sha256sum -c database-backup.tar.sha256
~~~

Lệnh đầu tính hash rồi ghi manifest dạng đơn giản; lệnh thứ hai đọc lại file và so sánh. Cần bảo vệ file manifest khỏi sửa đổi ngoài ý muốn và xác minh đúng file/phiên bản backup.

Trên hệ điều hành khác có thể dùng công cụ tương đương, ví dụ shasum hoặc PowerShell Get-FileHash.

### 9.3. Tính hash theo luồng

Với file lớn, không cần đọc toàn bộ file vào RAM. Có thể đọc theo chunk và cập nhật hash tăng dần:

~~~python
import hashlib

def sha256_file(path):
    digest = hashlib.sha256()

    with open(path, "rb") as source:
        while True:
            chunk = source.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)

    return digest.hexdigest()

print(sha256_file("database-backup.tar"))
~~~

Bộ nhớ sử dụng gần với kích thước chunk, không tăng theo kích thước file. Nếu file có thể bị sửa trong lúc hash, cần snapshot hoặc cơ chế khóa/version để tránh đọc một hỗn hợp nhiều phiên bản.

### 9.4. Xác minh sau copy hoặc migration

Một quy trình cơ bản:

1. Xác định source version và tính checksum.
2. Copy dữ liệu tới destination.
3. Flush/close theo yêu cầu của storage path.
4. Đọc lại destination và tính checksum.
5. So sánh với checksum source đã lưu độc lập.
6. Chỉ đánh dấu migration hoàn tất khi mọi object cần thiết đều khớp.
7. Lưu log, manifest và kết quả kiểm tra.

Nếu dữ liệu thay đổi đồng thời trong lúc copy, checksum source trước và sau có thể khác nhau. Dùng snapshot nhất quán, version ID hoặc quiesce writer để xác định rõ phiên bản đang chuyển.

### 9.5. Hash theo chunk cho file rất lớn

Với object nhiều terabyte, một hash toàn file chỉ cho biết toàn bộ file có khớp hay không. Hash theo chunk giúp xác định vùng lỗi và chỉ truyền lại phần sai.

Ví dụ chia file thành chunk 4 MiB, lưu hash mỗi chunk. Khi một chunk mismatch, hệ thống có thể đọc/copy lại đúng vùng đó. Kích thước chunk là đánh đổi giữa metadata, số request, khả năng định vị lỗi và chi phí tính hash.

### 9.6. Bảo vệ manifest

Có thể bảo vệ manifest bằng:

- Quyền ghi hạn chế và lưu tách biệt với dữ liệu.
- HMAC nếu các bên chia sẻ khóa bí mật.
- Chữ ký số nếu cần xác minh nguồn phát hành.
- Lưu manifest trong hệ thống quản lý phiên bản hoặc catalog có audit.
- Ghi backup ID, version, timestamp, algorithm và kích thước.

Hash không mật mã không đủ để xác thực nguồn. Nếu attacker sửa được cả dữ liệu và manifest, phép so sánh vẫn có thể thành công.

## 10. Backup integrity và restore testing

### 10.1. Backup thành công không đồng nghĩa backup dùng được

Một job báo exit code 0 có thể chỉ nói dữ liệu đã được ghi theo API của công cụ. File backup vẫn có thể bị hỏng về sau, thiếu object, thiếu catalog hoặc không thể khôi phục vì thiếu encryption key.

Cần kiểm tra ít nhất:

- Backup object tồn tại và có kích thước hợp lý.
- Checksum/manifest khớp.
- Catalog và metadata backup đọc được.
- Encryption key và credential còn khả dụng.
- Restore thử có thể dựng lại dữ liệu.
- Ứng dụng sau restore thỏa invariant nghiệp vụ.

### 10.2. Verify theo nhiều cấp

| Cấp kiểm tra | Câu hỏi |
| --- | --- |
| File hash | File backup có đúng byte đã tạo không? |
| Chunk hash | Chunk nào bị hỏng hoặc thiếu? |
| Archive/catalog listing | Có đủ object và metadata không? |
| Restore test | Có thể giải nén/khôi phục thực tế không? |
| Application validation | Dữ liệu sau restore có thỏa invariant không? |
| Recovery exercise | Đội vận hành có thể hoàn tất trong RTO/RPO không? |

### 10.3. Quy tắc 3-2-1 và tính độc lập

Nhiều bản sao chỉ tăng độ tin cậy nếu chúng không cùng chịu một lỗi. Ví dụ ba bản copy trên cùng một pool không bảo vệ khỏi lỗi pool hoặc thao tác xóa nhầm. Một backup immutable/offline hoặc ở failure domain khác có thể giảm rủi ro.

Checksum giúp phát hiện một bản sao sai; bản sao độc lập giúp có nguồn phục hồi. Restore test chứng minh quy trình thực sự hoạt động.

### 10.4. Kiểm tra định kỳ và lấy mẫu

Có thể xác minh mọi file theo lịch hoặc dùng sampling tùy quy mô và yêu cầu. Sampling giảm chi phí nhưng có xác suất bỏ sót lỗi ở vùng không được chọn. Với dữ liệu quan trọng hoặc thời gian lưu giữ dài, cần chiến lược quét đầy đủ định kỳ và kiểm tra restore đại diện.

## 11. Giám sát toàn vẹn dữ liệu

### 11.1. Metric nên theo dõi

- Số checksum mismatch theo pool/filesystem.
- Số block tự sửa thành công.
- Số lỗi không thể sửa.
- Tiến độ và thời gian scrub.
- Số lần scrub bị hủy hoặc lỗi.
- SMART media errors, pending sectors hoặc chỉ số tương đương theo thiết bị.
- Kernel I/O errors và controller reset.
- Tốc độ lỗi mới theo thời gian.
- Backup verification failure.
- Restore test success rate và thời gian khôi phục.

Tên metric và counter phụ thuộc filesystem, kernel, controller và thiết bị.

### 11.2. ZFS observability

~~~sh
zpool status -v tank
zpool list
~~~

zpool status cho biết trạng thái pool, lỗi read/write/checksum, tiến độ scrub và lỗi được phát hiện theo pool. Cần lưu kết quả theo thời gian để phân biệt lỗi mới với counter lịch sử.

### 11.3. Btrfs observability

~~~sh
btrfs scrub status /mnt/data
btrfs device stats /mnt/data
~~~

Các lệnh cho trạng thái scrub và counter lỗi theo device/filesystem. Kết quả cần được đọc cùng profile, phiên bản và log kernel.

### 11.4. SMART và kernel log

~~~sh
smartctl -a /dev/sda
dmesg -T
~~~

SMART attribute và ý nghĩa cụ thể có thể khác giữa hãng, firmware và loại thiết bị. Không nên chỉ dựa vào một con số tổng hợp. Đối chiếu self-test, media error, kernel log, controller log và xu hướng thay đổi.

### 11.5. Cảnh báo theo xu hướng

Một lỗi checksum được tự sửa vẫn là tín hiệu cần điều tra. Nếu lỗi tăng dần, thiết bị hoặc đường dữ liệu có thể đang suy giảm. Cảnh báo nên phân biệt:

- Có lỗi nhưng đã sửa.
- Có lỗi chưa sửa.
- Scrub chưa chạy đúng lịch.
- Backup verify thất bại.
- Restore test không đạt.
- Nguồn dữ liệu authoritative không còn.

## 12. Quy trình vận hành định kỳ

Một lịch vận hành có thể gồm:

1. Theo dõi checksum/I/O error liên tục.
2. Chạy scrub định kỳ theo dung lượng, mức quan trọng và I/O budget.
3. Kiểm tra SMART hoặc self-test theo hướng dẫn thiết bị.
4. Xác minh manifest sau mỗi backup/copy quan trọng.
5. Chạy restore test định kỳ trên môi trường cô lập.
6. Lưu báo cáo checksum và scrub qua nhiều kỳ để nhận biết xu hướng.
7. Kiểm tra nguồn điện, controller, firmware, cáp và RAM khi có lỗi lặp.
8. Thay thiết bị có dấu hiệu suy giảm theo quy trình bảo trì.
9. Xác nhận bản backup độc lập vẫn truy cập được.
10. Diễn tập quy trình phục hồi và ghi nhận RTO/RPO thực tế.

Scrub và backup verification đều tiêu tốn I/O. Hãy đặt lịch để không gây ảnh hưởng quá mức tới workload, nhưng cũng không trì hoãn đến khi nhiều bản sao có thể cùng hỏng.

## 13. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| Checksum khớp chứng minh dữ liệu chắc chắn đúng | Nó chỉ cho thấy dữ liệu khớp giá trị checksum đang được tin cậy |
| Checksum mismatch tự sửa được dữ liệu | Cần bản sao/parity hoặc nguồn authoritative để phục hồi |
| RAID mirror bảo đảm dữ liệu không hỏng | Các replica có thể cùng nhận nội dung sai |
| RAID parity check chứng minh payload đúng | Parity có thể nhất quán với payload đã bị ghi sai |
| SMART báo khỏe nghĩa dữ liệu không thể hỏng | SMART không kiểm tra mọi nội dung theo checksum ứng dụng |
| Filesystem journal bảo vệ mọi file data | Journal chủ yếu bảo vệ consistency theo semantics filesystem |
| Scrub giống fsck | Scrub xác minh checksum; fsck kiểm tra cấu trúc filesystem |
| Scrub thay thế backup | Scrub không bảo vệ khỏi xóa nhầm, lỗi logic hoặc mất cả pool |
| Hash SHA-256 tự xác thực nguồn | Cần bảo vệ manifest hoặc dùng HMAC/chữ ký |
| Hash một lần là đủ mãi mãi | Dữ liệu cần được xác minh định kỳ và sau copy/restore |
| ECC và checksum giống nhau | ECC có thể sửa lỗi trong giới hạn; checksum thường phát hiện mismatch |
| Hai bản sao giống nhau chắc chắn đúng | Cả hai có thể cùng bị hỏng hoặc chứa lỗi từ ứng dụng |
| File copy trả thành công nghĩa nội dung đúng | Cần xác minh destination bằng checksum độc lập |
| Restore chưa từng thử vẫn đáng tin | Cần restore test và kiểm tra ứng dụng thực tế |

## 14. Quy trình thiết kế data integrity

1. **Xác định object cần bảo vệ:** file, block, page database, snapshot, archive hay backup.
2. **Xác định threat model:** lỗi ngẫu nhiên, media failure, bug, misdirected write hay attacker sửa dữ liệu.
3. **Chọn thuật toán:** CRC/hash nhanh cho lỗi ngẫu nhiên; hash mật mã và MAC/chữ ký khi cần chống giả mạo.
4. **Chọn granularity:** checksum toàn file, theo chunk hay theo block.
5. **Bảo vệ metadata:** checksum table, tree, version và mapping phải có cơ chế kiểm tra.
6. **Bảo vệ giá trị tham chiếu:** lưu root hash/manifest ở nơi đáng tin cậy.
7. **Thiết kế redundancy:** mirror/parity/replica ở failure domain phù hợp.
8. **Xác định repair policy:** nguồn nào được coi là authoritative và khi nào tự sửa.
9. **Lập lịch scrub:** chọn tần suất, cửa sổ I/O và cách xử lý lỗi.
10. **Xác minh backup:** hash sau copy, catalog check và restore test.
11. **Giám sát:** mismatch, repaired/unrepaired, SMART, kernel I/O error và backup failure.
12. **Diễn tập phục hồi:** chứng minh dữ liệu có thể được khôi phục trong RTO/RPO.

## 15. Bài tập tự kiểm tra

### Bài 1: Nhận diện silent corruption

Một file đọc đủ byte, không có lỗi I/O nhưng một giá trị số trong file khác với bản đã lưu trước đó. Vì sao đây có thể là silent data corruption?

**Gợi ý:** Giao diện đọc thành công không chứng minh payload đúng. Cần checksum hoặc invariant để phát hiện nội dung đã thay đổi.

### Bài 2: CRC hay SHA-256?

Một hệ thống cần phát hiện lỗi truyền ngẫu nhiên trên frame tốc độ cao. Một hệ thống khác cần xác minh backup trước nguy cơ sửa đổi có chủ đích. Nên cân nhắc cơ chế nào?

**Gợi ý:** CRC phù hợp phát hiện lỗi ngẫu nhiên; SHA-256 giúp kiểm tra nội dung nhưng manifest cần được bảo vệ bằng chữ ký/HMAC nếu có attacker.

### Bài 3: Checksum không sửa được

Filesystem phát hiện block checksum mismatch nhưng chỉ có một bản dữ liệu. Hệ thống có thể tự khôi phục nội dung ban đầu không?

**Gợi ý:** Không. Checksum cho biết mismatch; cần redundancy hoặc backup có nội dung đúng.

### Bài 4: RAID parity

Một block dữ liệu bị thay đổi và parity được cập nhật đồng thời cho khớp. Parity consistency check có thể chứng minh nội dung ứng dụng đúng không?

**Gợi ý:** Không. Parity có thể nhất quán với dữ liệu sai; cần checksum hoặc nguồn tham chiếu độc lập.

### Bài 5: ECC và checksum

ECC RAM có thể sửa một số lỗi bit. Checksum block trên filesystem có vai trò gì khác?

**Gợi ý:** ECC phát hiện/sửa lỗi trong giới hạn phần cứng; checksum xác minh payload ở ranh giới filesystem/storage và thường cần bản sao để sửa.

### Bài 6: Scrub và backup

Một ZFS pool scrub thành công. Có thể kết luận backup ở object storage cũng khôi phục được không?

**Gợi ý:** Không. Scrub kiểm tra pool hiện tại; backup cần manifest verification và restore test riêng.

### Bài 7: Bảo vệ manifest

File backup và file SHA-256 manifest cùng nằm trong thư mục mà một tài khoản không tin cậy có quyền sửa. Điều gì có thể xảy ra?

**Gợi ý:** Tài khoản có thể thay cả file lẫn hash. Cần bảo vệ manifest độc lập, HMAC hoặc chữ ký số.

### Bài 8: Hash theo chunk

Một archive 10 TiB có một chunk hỏng. Lợi ích của hash theo chunk so với hash toàn file là gì?

**Gợi ý:** Có thể xác định vùng sai và truyền lại/khôi phục chunk đó thay vì phải xử lý lại toàn bộ archive.

### Bài 9: Misdirected write

Một block có payload hợp lệ nhưng được ghi nhầm vào logical block khác. Vì sao hash chỉ trên payload có thể chưa đủ?

**Gợi ý:** Nếu payload và checksum cùng đi theo block, nội dung có thể vẫn khớp. Gắn logical address/version vào dữ liệu được hash giúp phát hiện sai vị trí hoặc phiên bản.

### Bài 10: Restore test

Backup manifest và hash đều khớp nhưng ứng dụng không khởi động sau restore. Hệ thống còn thiếu kiểm tra nào?

**Gợi ý:** Cần kiểm tra catalog, dependency, encryption key, schema/version và invariant nghiệp vụ bằng restore test thực tế.

## 16. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Data integrity** | Tính toàn vẹn: dữ liệu giữ đúng nội dung theo giá trị tham chiếu |
| **Silent data corruption** | Dữ liệu bị thay đổi nhưng thao tác đọc vẫn có thể báo thành công |
| **Bit rot** | Cách gọi chung cho hỏng dữ liệu tích lũy theo thời gian |
| **Checksum** | Giá trị kiểm tra được tính từ dữ liệu để phát hiện thay đổi |
| **CRC** | Cyclic Redundancy Check, mã phát hiện lỗi theo đa thức |
| **Hash function** | Hàm ánh xạ dữ liệu bất kỳ thành giá trị có độ dài cố định |
| **Cryptographic hash** | Hash được thiết kế chống va chạm và tấn công tiền ảnh theo mục tiêu mật mã |
| **Collision** | Hai đầu vào khác nhau cho cùng giá trị hash/checksum |
| **HMAC** | Mã xác thực thông điệp dùng hash và khóa bí mật |
| **Digital signature** | Chữ ký số xác thực nội dung bằng khóa mật mã |
| **ECC** | Error-Correcting Code, mã có khả năng phát hiện và trong giới hạn có thể sửa lỗi |
| **Torn write** | Ghi chỉ hoàn tất một phần đơn vị dữ liệu khi có sự cố |
| **Misdirected write** | Dữ liệu được ghi vào vị trí logic không đúng |
| **Metadata checksum** | Checksum bảo vệ cấu trúc mô tả dữ liệu |
| **Merkle tree** | Cây hash mà mỗi nút cha được tính từ hash của các nút con |
| **Scrub** | Quét dữ liệu đã lưu và xác minh checksum/consistency |
| **Self-healing** | Tự sửa block lỗi từ bản sao hoặc parity hợp lệ |
| **RAID parity** | Dữ liệu dư thừa dùng để tái tạo thành viên theo cấp RAID |
| **Replica** | Bản sao dữ liệu trên một node hoặc thiết bị khác |
| **Manifest** | Danh sách object, metadata và checksum để xác minh |
| **End-to-end integrity** | Kiểm tra dữ liệu từ điểm tạo tới điểm sử dụng cuối |
| **Backup verification** | Xác minh nội dung và cấu trúc bản sao lưu |
| **Restore test** | Thử khôi phục thực tế để xác nhận backup sử dụng được |
| **RTO** | Recovery Time Objective, thời gian mục tiêu để khôi phục dịch vụ |
| **RPO** | Recovery Point Objective, mức dữ liệu tối đa có thể chấp nhận mất |

Checksum giúp hệ thống nhận biết dữ liệu đã khác với giá trị tham chiếu; redundancy cung cấp khả năng phục hồi; scrub tìm lỗi tiềm ẩn trước khi cần đọc; manifest và restore test xác minh bản sao lưu thực sự dùng được. **Hãy bảo vệ cả payload lẫn metadata checksum, giữ giá trị tham chiếu ở nơi đáng tin cậy, và kiểm tra định kỳ mọi bản sao quan trọng**; một hệ thống lưu trữ đáng tin cậy cần chứng minh được cả khả năng phát hiện lẫn khả năng khôi phục.
