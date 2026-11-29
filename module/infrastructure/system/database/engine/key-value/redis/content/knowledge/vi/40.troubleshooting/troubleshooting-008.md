# Replication lag, đồng bộ lại kéo dài và backlog thiếu

Replication Redis thông thường là bất đồng bộ. Primary có thể tiếp tục nhận ghi trong khi replica đang chờ mạng, tải dữ liệu hoặc áp dụng các thay đổi trước đó. Nếu đường sao chép bị gián đoạn, replica cần nối lại từ một vị trí hợp lệ; khi phần lịch sử cần thiết không còn, hệ thống phải thực hiện full resynchronization.

Vì vậy, replica chậm, full resync lâu và backlog thiếu là những vấn đề liên quan nhưng khác nhau. Tăng backlog có thể giữ cửa sổ nối lại dài hơn, nhưng không làm mạng nhanh hơn hoặc replica áp dụng lệnh nhanh hơn. Tăng timeout cũng không sửa một replica luôn xử lý chậm hơn tốc độ primary tạo thay đổi.

Bài học dùng Redis 7.2 làm mốc cho tên trường và khái niệm. Khi chẩn đoán, cần ghi phiên bản, topology, vai trò node, persistence, giới hạn buffer và đặc điểm workload thực tế.

## 1. Phân biệt ba hiện tượng

| Hiện tượng | Ý nghĩa | Câu hỏi chẩn đoán |
|---|---|---|
| Replication lag | Replica chưa theo kịp phần thay đổi của primary | Nghẽn mạng, áp dụng lệnh hay ACK? |
| Full resync kéo dài | Quá trình dựng, truyền, nạp snapshot và bắt kịp cần nhiều thời gian | Đang chậm ở giai đoạn nào? |
| Backlog thiếu | Lịch sử cần cho partial resync không còn đủ hoặc không hợp lệ | Offset và replication ID có còn nối tiếp được không? |

Một liên kết đang up không chứng minh replica đã bắt kịp. Một lần full resync cũng không chứng minh backlog luôn quá nhỏ: replication ID không phù hợp hoặc trạng thái nối lại không còn dùng được cũng có thể dẫn tới full resync.

Cần bắt đầu bằng trạng thái và timeline, không chỉ nhìn một con số lag.

## 2. Đường dữ liệu replication

```text
Lệnh ghi hoặc thay đổi trên primary
    -> dòng replication có thứ tự
    -> buffer và đường mạng tới replica
    -> replica nhận dữ liệu
    -> replica áp dụng thay đổi
    -> ACK tiến độ về primary
```

Mỗi đoạn có thể là nơi gây chậm. Replica còn có thể phải phục vụ đọc, làm persistence hoặc chịu giới hạn CPU/bộ nhớ riêng.

Có ba loại tiến độ nên phân biệt:

- Primary đã tạo dòng replication tới đâu.
- Replica đã nhận tới đâu.
- Replica đã áp dụng và báo lại tới đâu theo các trường được cung cấp.

Một khoảng cách offset có thể gồm dữ liệu đang đi trên mạng, đang chờ xử lý hoặc ACK chưa phản ánh tiến độ mới nhất. Không coi toàn bộ khoảng cách đó là một khoảng thời gian dữ liệu cũ có thể tính chính xác chỉ bằng một phép chia đơn giản.

## 3. Thu thập số liệu từ cả primary và replica

Trên cả hai phía:

```redis
ROLE
INFO replication
INFO stats
INFO memory
INFO persistence
INFO clients
```

Các trường thường cần xem:

| Nhóm | Dữ liệu tiêu biểu |
|---|---|
| Vai trò | Role, upstream và số replica đang kết nối |
| Tiến độ primary | `master_repl_offset`, replication ID |
| Tiến độ replica | Offset nhận/áp dụng theo phiên bản, upstream hiện tại |
| Liên kết | `master_link_status`, thời gian từ I/O hoặc ACK gần nhất |
| Đồng bộ | `master_sync_in_progress` và thông tin giai đoạn liên quan |
| Backlog | Active, size, first byte offset và history length |
| Lịch sử sync | `sync_full`, `sync_partial_ok`, `sync_partial_err` |
| Tài nguyên | CPU, RSS, buffer, disk, persistence và công việc nền |

Counter trong INFO stats thường là tích lũy. Cần lấy chênh lệch trong cửa sổ xảy ra sự cố, không xem một con số full sync lớn từ nhiều tháng rồi kết luận đang có resync loop.

Ghi đúng primary/replica tại thời điểm quan sát. Sau failover, một endpoint cũ có thể đã đổi vai trò và replication ID đã thay đổi.

## 4. “Lag vài giây” không luôn là độ cũ dữ liệu

Trên primary, thông tin replica có thể chứa trường `lag` liên quan tới thời gian kể từ ACK gần nhất. Nó không phải một phép đo đầu cuối chắc chắn của mọi key trên replica.

Tương tự, `master_last_io_seconds_ago` thấp có thể cho biết vừa có I/O hoặc heartbeat, nhưng không tự chứng minh mọi thay đổi đang chờ đã được áp dụng.

Cần kết hợp:

- Chênh lệch offset trong cùng dòng replication.
- Tốc độ chênh lệch tăng hay giảm.
- Tình trạng liên kết và giai đoạn sync.
- Một marker nghiệp vụ hoặc marker thử có timestamp/sequence được kiểm soát.
- Tài nguyên và tải đọc trên replica.

Nếu muốn đo độ trễ dữ liệu bằng marker, cần xác định khi nào marker được primary nhận, khi nào replica đọc thấy và độ lệch đồng hồ. Trong cùng bộ điều phối test có thể dùng đồng hồ đơn điệu để đo khoảng chờ, thay vì trừ timestamp từ các máy không đồng bộ.

Không lấy một lần replica đọc được marker để suy ra mọi thay đổi sau marker đó cũng đã có.

## 5. Replication backlog là lịch sử theo byte

Backlog giữ một cửa sổ của dòng replication để replica có thể yêu cầu tiếp tục sau khi mất kết nối. Nó không phải bản snapshot của mọi key và không được tính theo số key hoặc số lệnh.

Những trường quan trọng trên primary gồm:

```text
repl_backlog_active
repl_backlog_size
repl_backlog_first_byte_offset
repl_backlog_histlen
```

Có thể xem cấu hình liên quan với quyền phù hợp:

```redis
CONFIG GET repl-backlog-size
CONFIG GET repl-backlog-ttl
```

Backlog có vòng đời theo cấu hình và tình trạng replica. Nếu không còn replica trong một khoảng đủ dài, lịch sử có thể được giải phóng theo chính sách tương ứng. Không chỉ xem kích thước đã cấu hình mà bỏ qua việc backlog có active và có history thực tế không.

Cấu trúc lưu trữ và bộ đệm replication có thể chia sẻ tài nguyên theo implementation. Khi tính bộ nhớ, cần hiểu metric của phiên bản thay vì cộng mọi counter như những vùng hoàn toàn độc lập.

## 6. Điều kiện để partial resync thành công

Replica cần cung cấp vị trí và danh tính dòng replication có thể nối tiếp. Primary phải còn phần lịch sử cần thiết và chấp nhận replication ID/offset đó.

Một ví dụ đơn giản:

```text
Primary còn lịch sử byte từ 750001 tới 1000000
Replica đã áp dụng tới 800000
Replica cần tiếp tục từ phần sau 800000
```

Phần cần bù vẫn nằm trong cửa sổ, nên có thể partial resync nếu các điều kiện danh tính dòng dữ liệu cũng phù hợp.

Nếu replica mới có tới 700000, phần cần bù bắt đầu trước lịch sử còn giữ. Tăng backlog sau khi phần đó đã bị ghi đè không tạo lại được quá khứ đã mất; lần nối lại hiện tại vẫn có thể cần full resync.

Redis có cơ chế replication ID hiện tại và lịch sử thích hợp để hỗ trợ một số tình huống chuyển primary. Không mặc định mọi failover đều bắt buộc full resync, cũng không mặc định chỉ cần offset gần nhau là đủ bất kể replication ID.

Khi `sync_partial_err` tăng, cần xem log và ID/offset để phân biệt thiếu lịch sử với không tương thích dòng replication.

## 7. Ước lượng backlog theo tốc độ ghi thực tế

Một công thức khởi đầu:

```text
backlog cần thiết
    ≈ tốc độ tạo replication stream trong cửa sổ tải cao
       × thời gian gián đoạn cần bao phủ
       × hệ số dự phòng theo biến động
```

Ví dụ minh họa:

```text
Tốc độ replication quan sát: 4 MiB/giây
Cửa sổ mất kết nối muốn bao phủ: 90 giây
Dự phòng minh họa: 1,5
Ước lượng: 4 × 90 × 1,5 = 540 MiB
```

Đây chưa phải quyết định cấu hình cuối cùng. Cần kiểm tra bộ nhớ thực, tốc độ đỉnh, thời gian phát hiện/reconnect và khả năng replica bắt kịp.

Có thể ước lượng tốc độ từ chênh lệch `master_repl_offset` theo thời gian khi đang quan sát cùng dòng replication. Không tính qua một lần restart hoặc đổi ID mà không xử lý ranh giới đó.

QPS không đủ để tính backlog: một SET payload lớn có thể tạo nhiều byte hơn rất nhiều lệnh cập nhật nhỏ. Dòng replication còn có chi phí giao thức và những thay đổi khác; kích thước payload ứng dụng không phải lúc nào cũng bằng chính xác số byte replication.

Trung bình cả ngày có thể che một chiến dịch ghi mạnh trong vài phút. Dùng cửa sổ tải mà hệ thống thực sự cần chịu được.

## 8. Backlog lớn hơn không sửa được replica chậm liên tục

Gọi:

```text
G = tốc độ primary tạo thêm thay đổi
C = năng lực hữu ích mà replica nhận và áp dụng được
```

Nếu `C < G` trong thời gian dài, khoảng cách sẽ tăng. Backlog lớn chỉ kéo dài thời gian trước khi lịch sử bị vượt qua hoặc tài nguyên khác chạm giới hạn.

Nếu sau gián đoạn replica có thể đạt `C > G`, thời gian bắt kịp có thể ước lượng:

```text
thời gian bắt kịp ≈ lượng còn thiếu / (C - G)
```

Các đại lượng phải có cùng đơn vị và được đo trong giai đoạn phù hợp. Việc áp dụng lệnh còn phụ thuộc độ phức tạp dữ liệu, nên cùng số byte có thể có chi phí CPU khác nhau.

Ví dụ, một lệnh xóa cấu trúc rất lớn có thể không tạo nhiều byte trên mạng nhưng lại cần công việc đáng kể phía replica. Vì thế, backlog theo byte không thay thế phân tích thời gian áp dụng lệnh.

## 9. Full resync gồm nhiều giai đoạn

Một mô hình khái niệm:

```mermaid
flowchart LR
    H[Handshake và quyết định sync] --> S[Chuẩn bị snapshot]
    S --> T[Truyền snapshot]
    T --> L[Replica nạp dữ liệu]
    L --> C[Áp dụng thay đổi phát sinh và bắt kịp]
    C --> O[Replication hoạt động ổn định]
```

Tùy disk-backed hoặc diskless sync và cấu hình load, một số hoạt động có thể chồng lấn hoặc khác cách thực hiện. Không cộng mọi thời gian một cách máy móc mà không xem log của đường đang chạy.

Full resync lâu có thể do:

- Chờ hoặc tạo snapshot chậm.
- Băng thông truyền snapshot thấp.
- Replica ghi/đọc/nạp snapshot chậm.
- Tải CPU/bộ nhớ làm quá trình load kéo dài.
- Lượng thay đổi mới phát sinh nhiều trong lúc sync.
- Quá trình bị ngắt và bắt đầu lại nhiều lần.

Diskless sync có thể giảm một số phụ thuộc đĩa ở phía gửi theo cấu hình, nhưng không tự xóa mọi chi phí lưu trữ hoặc load phía replica. Cũng không tạo thêm băng thông mạng.

## 10. Tìm giai đoạn đang chậm

### Snapshot phía primary

Xem persistence state, log tiến trình nền, disk latency, thời gian fork và copy-on-write. Tốc độ ghi cao trong lúc snapshot có thể làm tăng bộ nhớ và cạnh tranh tài nguyên.

Một khoảng chờ được cấu hình để gom replica vào cùng đợt diskless sync có thể là hành vi chủ đích. Cần phân biệt nó với server treo hoặc không tiến triển.

### Truyền snapshot

So byte đã truyền/nhận theo thời gian với lưu lượng NIC và các workload khác. Nhiều replica full sync cùng lúc có thể cạnh tranh chung đường nguồn.

### Nạp dữ liệu phía replica

Xem CPU, disk, memory, log load và tình trạng ứng dụng đọc replica. Snapshot nhận xong chưa có nghĩa replica đã áp dụng xong mọi dữ liệu mới.

### Bắt kịp sau snapshot

Theo dõi offset gap tăng hay giảm. Nếu vẫn tăng sau khi load, phải xử lý năng lực áp dụng hoặc tốc độ tạo thay đổi, không chỉ chờ thêm vô hạn.

Một phần trăm sync đứng yên cần được diễn giải theo giai đoạn và trường metric thật sự hỗ trợ, không mặc định mọi khoảng đứng yên đều là lỗi mạng.

## 11. Vòng lặp full resync và buffer bị vượt

Một vòng lặp có thể là:

```text
replica mất kết nối
    -> partial resync không được chấp nhận
    -> full resync
    -> tải mới/buffer tăng trong lúc truyền hoặc load
    -> connection bị ngắt hoặc replica lại lỗi
    -> full resync tiếp theo
```

Nguyên nhân có thể gồm output buffer limit, mất mạng, timeout, OOM kill, credential/TLS sai trên đường mới hoặc quá trình load không đủ tài nguyên.

Cần xem log ở cả hai phía. Nếu primary chủ động ngắt connection vì buffer của replica vượt giới hạn, chỉ tăng backlog không sửa đúng điểm đó.

Tăng buffer limit cũng không phải giải pháp vô điều kiện: nó giữ thêm bộ nhớ và có thể chuyển lỗi từ disconnect có kiểm soát thành áp lực RAM. Phải xem vì sao dữ liệu không thoát khỏi buffer và giới hạn tổng cần có.

Các cấu hình liên quan như `client-output-buffer-limit`, `repl-timeout` và thông số replication cần được đánh giá cùng nhau theo phiên bản. Một timeout dài hơn chỉ phù hợp khi hệ thống còn có khả năng tiến triển trong ngân sách được chấp nhận.

## 12. Phân biệt mạng chậm với áp dụng chậm

| Dấu hiệu | Hướng điều tra |
|---|---|
| Ít byte nhận, NIC hoặc đường WAN nghẽn | Băng thông, packet loss, proxy và route |
| Replica nhận nhưng tiến độ áp dụng chậm | CPU, command cost, memory và I/O phía replica |
| ACK lâu dù dữ liệu có tiến triển | Đường phản hồi, lịch ACK và tạm dừng xử lý |
| Lag tăng khi tải đọc replica tăng | Cạnh tranh tài nguyên giữa phục vụ đọc và áp dụng replication |
| Disconnect theo chu kỳ | Timeout hạ tầng, buffer limit hoặc vấn đề tài nguyên |
| Chỉ lỗi sau failover | Endpoint, replication ID, credential/TLS và topology |

Tải đọc cũng tiêu thụ CPU, mạng và bộ đệm trên replica. Thêm truy vấn nặng vào replica để “giảm tải primary” có thể làm replica theo không kịp.

Một GET lớn không trực tiếp tạo replication stream, nhưng có thể cạnh tranh mạng và tài nguyên với replication. Cần xem workload tổng, không chỉ tốc độ ghi.

## 13. Quyền, TLS và endpoint cũng có thể làm resync thất bại

Replica dùng danh tính và credential phù hợp để kết nối upstream. Chúng không mặc nhiên giống tài khoản ứng dụng Java.

Cần kiểm tra:

- Upstream đúng và truy cập được từ replica.
- Credential replication đúng và có quyền cần thiết.
- TLS replication, CA, certificate và hostname đúng mô hình.
- Sau failover, primary mới có cấu hình tương thích.
- Proxy hoặc firewall không ngắt connection theo một giới hạn idle ngoài dự tính.

Không cấp mọi quyền quản trị chỉ để bỏ qua lỗi replication chưa được phân loại. Cũng không tắt TLS verification để làm handshake qua được mà chưa xác định nguyên nhân tin cậy.

Thông báo authentication hoặc handshake trong log cần được giải quyết trước khi coi mọi lần reconnect là backlog thiếu.

## 14. Một ví dụ phân tích backlog thiếu

Giả sử quan sát được:

```text
Backlog: 128 MiB
Tốc độ replication trong cửa sổ tải cao: 8 MiB/giây
Replica mất kết nối khoảng 45 giây
sync_partial_err và sync_full tăng sau reconnect
```

Cửa sổ lịch sử theo ước lượng đơn giản chỉ khoảng:

```text
128 / 8 = 16 giây
```

Gián đoạn 45 giây có thể tạo khoảng 360 MiB thay đổi, vượt xa lịch sử đang giữ. Nếu log và replication ID/offset xác nhận thiếu lịch sử, đây là bằng chứng hợp lý cho partial resync thất bại.

Một hướng cải thiện là thiết kế backlog đủ cho cửa sổ cần bao phủ với dự phòng và ngân sách RAM phù hợp. Nhưng cần kiểm tra thêm:

- Có đỉnh ghi lớn hơn 8 MiB/giây không?
- Vì sao mất kết nối 45 giây và có thể giảm thời gian đó không?
- Sau reconnect replica có năng lực bắt kịp không?
- Full sync hiện tại có bị ngắt vì buffer hoặc OOM không?

Nếu lịch sử đã mất, tăng cấu hình không tạo lại phần byte cũ. Cần hoàn tất một baseline hợp lệ trước khi đánh giá lợi ích ở lần gián đoạn tiếp theo.

## 15. Chọn biện pháp theo nguyên nhân

| Nguyên nhân đã có bằng chứng | Hướng xử lý |
|---|---|
| Backlog không phủ cửa sổ gián đoạn | Tính lại retention theo byte và bộ nhớ, giảm thời gian mất kết nối |
| Mạng thiếu năng lực | Cải thiện đường truyền hoặc giảm byte thay đổi theo mô hình dữ liệu |
| Replica thiếu CPU/disk/memory | Tăng năng lực hoặc giảm tải cạnh tranh phù hợp |
| Lệnh áp dụng quá nặng | Giới hạn payload, big key và hình dạng thao tác |
| Quá nhiều full sync đồng thời | Điều phối đợt sync và bảo vệ tài nguyên nguồn |
| Buffer replica tăng tới giới hạn | Sửa tốc độ tiêu thụ, đánh giá limit trong ngân sách RAM |
| Timeout không khớp khoảng tiến triển hợp lệ | Điều chỉnh có bằng chứng, giữ khả năng phát hiện lỗi |
| Credential/TLS/endpoint sai | Sửa cấu hình và xác minh đường kết nối thực tế |

Giảm byte ghi có thể là không gửi lại một JSON lớn khi chỉ một field nhỏ đổi, nếu mô hình dữ liệu và tính nhất quán cho phép. Tuy nhiên, thay đổi đó cần giữ hợp đồng reader/writer và không làm thao tác nghiệp vụ bị tách sai.

Thêm replica làm tăng số bản sao và có thể phục vụ đọc/failover, nhưng cũng thêm tải replication ở phía nguồn. Nó không tự sửa primary đang thiếu băng thông để nuôi các replica hiện có.

## 16. Tác động tới tính nhất quán ứng dụng Java

Nếu ứng dụng đọc replica, lag có thể gây:

- Không thấy dữ liệu vừa ghi trên primary.
- Đọc trạng thái cũ rồi đưa ra quyết định sai.
- Nạp cache bằng dữ liệu cũ.
- Đối soát nhầm rằng một operation chưa tồn tại.

Cần xác định những đường nào chấp nhận stale read và những đường nào phải đọc theo cơ chế mạnh hơn phù hợp. Chuyển mọi GET sang replica chỉ để giảm tải có thể vi phạm read-after-write của một số workflow.

`WAIT` có thể hỗ trợ chờ xác nhận replication cho các ghi trước trên cùng connection theo hợp đồng của lệnh. Nó không tự tạo transaction bền vững/nhất quán mạnh và không bảo đảm mọi replica được chọn cho lần đọc sau đều có dữ liệu mong đợi.

Các cấu hình yêu cầu replica phù hợp trước khi chấp nhận ghi có thể giảm một số rủi ro nhưng đánh đổi khả dụng. Cần kiểm tra cả hành vi từ chối ghi, retry và deadline của ứng dụng thay vì chỉ bật cấu hình rồi coi dữ liệu không thể mất.

Khi failover xảy ra trong lúc lag, một số ghi gần nhất có thể không còn trên primary mới. Dữ liệu nguồn bền vững, operation ID và idempotency ở tác dụng phụ nghiệp vụ vẫn quan trọng.

## 17. Runbook từ phát hiện tới xác minh

1. Xác định replica, primary và cửa sổ xảy ra lag/resync.
2. Thu INFO replication/stats cùng log ở cả hai phía.
3. Phân biệt link down, full sync đang chạy và link up nhưng không bắt kịp.
4. Đối chiếu replication ID, offset và cửa sổ backlog khi partial sync thất bại.
5. Khoanh giai đoạn snapshot, truyền, load hoặc catch-up đang chậm.
6. Kiểm tra CPU, mạng, disk, memory, buffer và tải đọc cạnh tranh.
7. Chọn một thay đổi gắn với nguyên nhân đã có bằng chứng.
8. Đánh giá ngân sách bộ nhớ và độ trễ phát hiện lỗi trước khi tăng limit/timeout.
9. Chờ baseline ổn định rồi xác minh qua một cửa sổ tải và reconnect phù hợp.

Không reparent hoặc promote một replica theo phỏng đoán chỉ để thoát trạng thái sync. Thay đổi topology có thể làm mất dấu dòng dữ liệu đang cần phục hồi và phải thuộc quy trình đã xác định.

Sau can thiệp, cần thấy offset gap có xu hướng được kiểm soát, full sync không lặp ngoài dự tính, tải server nằm trong ngân sách và ứng dụng đạt yêu cầu độ cũ dữ liệu.

## 18. Kiểm chứng bằng tình huống có giới hạn

Trong môi trường thử riêng có thể dựng:

- Mất kết nối ngắn trong cửa sổ backlog và xác minh partial resync.
- Gián đoạn vượt cửa sổ hoặc ID không hợp lệ và xác minh full resync theo kỳ vọng.
- Tăng tốc độ ghi có giới hạn để đo byte replication và thời gian catch-up.
- Tải đọc replica cạnh tranh để xem ảnh hưởng tới tiến độ áp dụng.
- Giai đoạn snapshot/load với dữ liệu có kích thước gần nhu cầu.
- Failover rồi node cũ quay lại theo vai trò mới.

Mỗi ca cần deadline, giới hạn tải và cleanup. Dùng điều kiện quan sát thay vì sleep cố định rồi kết luận replica đã bắt kịp.

Khi đối chiếu dữ liệu, có thể ngừng một workload thử ở ranh giới rõ hoặc dùng marker/sequence để có mốc kiểm tra. So sánh hai tập dữ liệu đang thay đổi liên tục mà không có ranh giới không tự tạo một phép đối soát nhất quán.

Replication ổn định đòi hỏi đủ lịch sử để nối lại, đủ tài nguyên để truyền và áp dụng, cùng chính sách ứng dụng chấp nhận đúng mức độ bất đồng bộ. Khi tách ba vấn đề đó, backlog và timeout trở thành những thông số có mục đích rõ ràng thay vì hai nút được tăng lên mỗi khi replica chậm.