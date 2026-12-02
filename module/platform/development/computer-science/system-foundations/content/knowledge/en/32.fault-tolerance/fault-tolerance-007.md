# Chuyển đổi dự phòng, khôi phục nút và xử lý split-brain

Trong một hệ thống phân tán, một máy chủ có thể ngừng hoạt động, mất kết nối mạng hoặc bị cô lập khỏi phần còn lại của cụm. Để dịch vụ tiếp tục phục vụ, hệ thống có thể chuyển vai trò chính sang một nút dự phòng. Quá trình đó gọi là **failover**. Khi nút cũ hoạt động trở lại, nó cần được kiểm tra và đồng bộ trước khi tham gia cụm; đây là **node recovery** hoặc node rejoin.

Một rủi ro nghiêm trọng xuất hiện khi hai nút cùng tin rằng mình là nút chính và cùng chấp nhận ghi dữ liệu. Trạng thái này gọi là **split-brain**. Nếu hai phía tạo ra các lịch sử ghi khác nhau, việc ghép dữ liệu trở lại có thể rất khó hoặc không thể tự động. Vì vậy, failover an toàn cần phối hợp phát hiện lỗi, bầu chọn, quorum, fencing, kiểm soát quyền ghi và quy trình đưa nút cũ trở lại.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối chịu lỗi với hệ phân tán, replication, đồng bộ, lưu trữ bền vững và độ tin cậy. Ta sẽ phân biệt lỗi máy với lỗi mạng, hiểu active-passive và active-active, đánh giá RPO/RTO, dùng quorum và fencing để ngăn hai primary, xử lý split-brain, phục hồi nút cũ và diễn tập failover có kiểm soát.

## 1. Failover, node recovery và split-brain

Ba khái niệm này mô tả ba giai đoạn khác nhau:

- **Failover:** chuyển lưu lượng hoặc vai trò phục vụ từ nút gặp sự cố sang nút còn khả năng hoạt động.
- **Node recovery/rejoin:** sửa chữa, khởi động và đồng bộ nút đã lỗi để nó có thể tham gia lại cụm với vai trò an toàn.
- **Split-brain:** hai hoặc nhiều phân vùng của một hệ thống cùng hoạt động như primary độc lập, chấp nhận các thao tác ghi mà không có cơ chế thống nhất lịch sử.

Ví dụ cụm database có primary A và standby B. A mất điện; bộ điều phối xác định B đủ điều kiện và promote B. Sau đó A khởi động lại. A không được tự động tiếp tục nhận ghi chỉ vì tiến trình database chạy được. Nó phải được giữ khỏi đường ghi, kiểm tra lịch sử dữ liệu và đồng bộ với primary hiện tại.

Nếu A thực ra chỉ mất kết nối đến bộ điều phối nhưng vẫn nhận request từ một số client, A và B có thể cùng ghi. Khi đó, cụm đã rơi vào split-brain.

## 2. Vì sao failover cần nhiều hơn một health check?

Một health check thất bại không chứng minh máy chủ đã chết. Nút có thể:

- Bị mất điện hoặc kernel panic.
- Tiến trình database bị crash trong khi máy vẫn chạy.
- Bị nghẽn CPU, I/O hoặc garbage collection nên phản hồi chậm.
- Mất đường mạng đến một nhóm client nhưng vẫn liên lạc được với nhóm khác.
- Bị firewall, route hoặc switch cô lập khỏi control plane.
- Vẫn chạy nhưng không thể ghi vào storage.
- Bị treo một phần: heartbeat còn nhưng xử lý request không tiến triển.

Đây là khác biệt giữa **liveness** (hệ thống có tiến triển hay không) và **reachability** (có thể liên lạc được hay không). Trong hệ phân tán, một nút im lặng có thể đã hỏng hoặc chỉ đang bị chia cắt mạng. Một failure detector thường đưa ra mức nghi ngờ dựa trên timeout và heartbeat; nó không có bằng chứng tuyệt đối rằng tiến trình đã chết.

Vì vậy, quyết định failover cần kết hợp nhiều tín hiệu và một giao thức phân quyền. Nếu chỉ promote standby sau vài heartbeat bị mất, primary cũ có thể vẫn đang ghi.

## 3. Failure detection: heartbeat, timeout và suspicion

Các nút thường gửi heartbeat định kỳ đến thành viên khác hoặc một dịch vụ điều phối. Nếu heartbeat không đến trong một khoảng thời gian, nút được đánh dấu suspected/unreachable.

| Tham số | Ý nghĩa | Đánh đổi |
|---|---|---|
| Heartbeat interval | Khoảng cách giữa hai lần gửi heartbeat | Quá ngắn làm tăng traffic và tải; quá dài làm phát hiện chậm |
| Timeout | Thời gian chờ trước khi nghi ngờ nút lỗi | Quá ngắn dễ false positive; quá dài làm tăng RTO |
| Retry/threshold | Số lần thất bại trước khi đổi trạng thái | Giảm phản ứng với nhiễu ngắn nhưng kéo dài phát hiện |
| Health probe | Kiểm tra tiến trình hoặc khả năng phục vụ | Probe nông có thể bỏ sót lỗi; probe sâu có thể tạo tải |

Nên tách các mức kiểm tra:

- **Process/liveness check:** tiến trình còn sống và có thể phản hồi.
- **Readiness check:** nút đã sẵn sàng nhận request theo vai trò hiện tại chưa.
- **Replication health:** nút có dữ liệu đủ mới và log replication còn tiến triển không.
- **Quorum/control-plane health:** nút có quyền tham gia quyết định vai trò không.
- **Storage health:** nút có thể đọc/ghi bền vững vào thiết bị hoặc volume không.

Một nút trả lời ping hoặc HTTP health endpoint không có nghĩa nó an toàn để promote. Readiness cho primary cần kiểm tra cả trạng thái replication, quyền ghi và vai trò trong cụm.

## 4. Mô hình triển khai: active-passive và active-active

### Active-passive

Một nút nhận ghi chính; một hoặc nhiều nút dự phòng theo kịp dữ liệu và chờ được promote.

Ưu điểm:

- Quyền ghi thường tập trung ở một primary.
- Quy trình chuyển vai trò tương đối rõ.
- Dễ áp dụng replication một chiều và fencing.

Hạn chế:

- Năng lực standby có thể chưa được tận dụng cho ghi.
- Failover có thể cần thời gian promote, kiểm tra và chuyển route.
- Replication lag có thể làm mất một phần dữ liệu đã xác nhận nếu dùng async replication.

### Active-active

Nhiều nút cùng phục vụ request và có thể nhận ghi. Cách triển khai có thể dùng partitioning, multi-leader replication, consensus hoặc cơ chế phân giải xung đột.

Ưu điểm:

- Có thể phân phối tải trên nhiều nút.
- Một số thao tác vẫn phục vụ được khi một nút lỗi.

Hạn chế:

- Phải định nghĩa quyền sở hữu dữ liệu, thứ tự ghi và xử lý xung đột.
- Network partition có thể tạo hai lịch sử ghi không tương thích.
- Không thể chỉ thêm load balancer để biến nhiều primary độc lập thành một hệ thống nhất quán.

Active-active an toàn cần một mô hình nhất quán rõ ràng. Nếu dữ liệu được partition theo khóa và mỗi partition chỉ có một leader, hệ thống vẫn có thể có nhiều leader tổng thể mà không cho hai leader cùng ghi một partition.

## 5. Failover có kế hoạch và failover ngoài dự kiến

**Planned switchover** là chuyển vai trò khi hệ thống còn khỏe và có thể phối hợp:

1. Chọn standby đủ mới.
2. Giảm hoặc dừng ghi mới vào primary cũ.
3. Chờ các transaction đang chạy kết thúc hoặc xử lý theo chính sách.
4. Đồng bộ log đến một mốc nhất quán.
5. Chuyển quyền primary và cập nhật routing.
6. Xác minh primary mới nhận ghi đúng.
7. Đưa primary cũ thành standby.

**Unplanned failover** xảy ra khi primary mất khả năng phục vụ bất ngờ. Hệ thống phải xác định trạng thái, bảo đảm nút cũ không còn quyền ghi, chọn bản sao đủ điều kiện và chuyển dịch vụ. Vì không thể luôn chờ đồng bộ hoàn tất, unplanned failover có thể có RPO lớn hơn 0.

Switchover thường dễ kiểm soát hơn vì có thể đồng bộ trước khi chuyển vai trò. Failover bất ngờ cần nhiều kiểm tra bảo vệ hơn vì nguyên nhân và trạng thái của primary cũ có thể chưa rõ.

## 6. RPO, RTO và replication lag

Hai chỉ số thường dùng để mô tả mục tiêu phục hồi:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa mong muốn để dịch vụ trở lại trạng thái phục vụ.

RTO của failover có thể gồm:

\[
RTO \approx T_{detect}+T_{decision}+T_{fence}+T_{promote}+T_{route}+T_{verify}
\]

Đây là cách phân rã để lập kế hoạch; các bước có thể chồng lấp trong một số triển khai.

RPO phụ thuộc cách replication xác nhận dữ liệu:

| Kiểu replication | Đặc điểm | Rủi ro khi failover |
|---|---|---|
| Asynchronous | Primary xác nhận trước khi standby nhận đủ log | Standby có thể thiếu các ghi gần nhất |
| Synchronous | Commit chờ một hoặc nhiều standby xác nhận theo cấu hình | Có thể tăng latency hoặc giảm khả năng ghi khi standby không sẵn sàng |
| Quorum/consensus replication | Commit cần được ghi bền vững trên số thành viên đủ theo giao thức | Có thể bảo đảm không mất committed entry nếu promote từ quorum hợp lệ |

Không nên mặc định synchronous replication luôn có RPO=0. Cần biết standby xác nhận khi đã nhận log hay đã flush bền vững; có bao nhiêu replica cần ACK; primary xử lý thế nào khi mất kết nối; và quy trình chọn leader có bảo đảm chọn được lịch sử đã commit không.

Với async replication, độ trễ có thể đo bằng thời gian, byte hoặc LSN/offset. Chỉ số lag trung bình không đủ để quyết định promote: cần biết replica có chứa mọi transaction đã được xác nhận theo durability contract hay không.

## 7. Quorum: cần đủ phiếu để quyết định

**Quorum** là số phiếu tối thiểu cần có để một quyết định được chấp nhận, thường là đa số trong tập voter. Với \(N\) voter, majority quorum là:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Ví dụ:

| Số voter | Majority quorum | Số voter có thể mất mà vẫn còn quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Với ba voter A, B, C, nếu A mất kết nối với B nhưng vẫn liên lạc được với C, chỉ một phía có thể sở hữu đa số. Phía còn lại không đủ quorum để đưa ra quyết định mới.

Quorum giúp tránh hai nhóm cùng được công nhận là majority trong một cấu hình voter cố định, vì hai majority phải giao nhau ít nhất một voter. Các giao thức consensus như Raft hoặc Paxos dùng nguyên tắc này để bảo vệ thứ tự quyết định.

### Hai nút và witness

Một cụm chỉ có hai voter thường khó chịu được mất kết nối: mỗi phía chỉ có một phiếu, không bên nào có majority. Một **witness** hoặc third voter độc lập có thể tạo cấu hình ba phiếu, nhưng witness phải nằm trong failure domain phù hợp và thực sự tham gia giao thức quyết định.

Witness chỉ lưu phiếu/metadata theo thiết kế; không nhất thiết chứa bản sao dữ liệu. Nó giúp quyết định quorum, không thay thế data replica.

## 8. Quorum không tự động fencing được primary cũ

Quorum trả lời nhóm nào có quyền đưa ra quyết định trong control plane. Nhưng một primary cũ bị cô lập vẫn có thể tiếp tục chạy, nhận kết nối từ client khác hoặc ghi vào volume nếu không có cơ chế chặn.

Do đó, hệ thống cần bảo đảm **chỉ một epoch/leader có quyền ghi được các thành phần dữ liệu chấp nhận**. Một giao thức consensus có thể ngăn leader cũ commit log mới nếu mọi write cần quorum; nhưng storage dùng chung, dịch vụ ngoài hoặc hệ thống không kiểm tra term vẫn có thể bị primary cũ tác động.

Quorum và fencing giải quyết hai phần bổ sung:

- Quorum xác định ai được quyền điều phối hoặc commit.
- Fencing ngăn chủ thể cũ tiếp tục gây tác động ghi sau khi quyền đã chuyển.

Đây là một nguyên tắc cốt lõi để ngăn split-brain.

## 9. Fencing: vô hiệu hóa nút cũ trước khi promote

**Fencing** là cơ chế chặn một nút bị nghi ngờ hoặc đã mất quyền khỏi tiếp tục truy cập tài nguyên có thể gây xung đột. Có nhiều cách:

- **STONITH (Shoot The Other Node In The Head):** bộ điều khiển cluster tắt hoặc reset nút cũ qua BMC/IPMI hoặc API quản lý hạ tầng.
- **Storage fencing:** thu hồi quyền truy cập volume, dùng reservation hoặc cơ chế khóa ở tầng storage.
- **Network fencing:** chặn đường truy cập của nút cũ đến client, storage hoặc các dịch vụ ghi.
- **Process fencing:** dừng tiến trình hoặc container theo một cơ chế quản trị đáng tin cậy.
- **Application-level fencing:** mọi thao tác ghi phải mang token/epoch hiện hành; thành phần nhận ghi từ chối token cũ.

Network fencing đơn lẻ có thể không đủ nếu tồn tại đường mạng khác. Dừng tiến trình cũng không đủ nếu tiến trình tự khởi động lại. Cơ chế fencing cần bao phủ đúng tài nguyên mà primary có thể ghi.

### Fencing token

Một fencing token là số thế hệ tăng đơn điệu, ví dụ 41, 42, 43. Khi leader mới được bầu, nó nhận token mới. Storage hoặc dịch vụ ghi lưu token cao nhất đã chấp nhận và từ chối mọi request mang token thấp hơn.

~~~text
Leader A giữ token 41
Leader B được bầu với token 42
Storage chấp nhận token 42
Request đến muộn từ A với token 41 -> bị từ chối
~~~

Token chỉ có tác dụng nếu thành phần nhận ghi kiểm tra nó một cách nguyên tử và không cho token cũ ghi sau khi token mới đã được chấp nhận. Chỉ tạo số epoch ở control plane mà storage không kiểm tra thì chưa phải fencing hoàn chỉnh.

## 10. Epoch, term và lease

Các giao thức leader election thường dùng **term**, **epoch** hoặc **generation number** để phân biệt các thời kỳ lãnh đạo. Mỗi lần bầu leader mới, term tăng. Node hoặc log record từ term cũ không được xem là quyền ghi hiện hành.

**Lease** là quyền lãnh đạo có thời hạn. Một leader được phép phục vụ trong khoảng lease; khi lease hết hạn mà không gia hạn, nó phải dừng nhận ghi theo hợp đồng giao thức.

Lease có thể đơn giản hóa việc xác định leader, nhưng cần xử lý đồng hồ và độ trễ:

- Đồng hồ các máy có thể lệch.
- Pause dài do scheduler hoặc stop-the-world có thể khiến node thức dậy sau khi lease đã hết.
- Network delay có thể làm thông điệp gia hạn đến muộn.
- Node cũ không được tiếp tục ghi chỉ vì đồng hồ cục bộ của nó cho rằng lease còn hiệu lực.

Lease an toàn cần giới hạn thời gian, giả định clock được nêu rõ, có safety margin và thường kết hợp fencing token/epoch tại nơi nhận ghi. Không nên tự xây dựng distributed lock chỉ bằng timestamp hoặc thời gian hết hạn do client tự tính.

## 11. Split-brain hình thành như thế nào?

Một tình huống điển hình:

1. Primary A và standby B đang đồng bộ.
2. Mạng giữa A và B bị partition.
3. B không nhận heartbeat từ A và nghĩ A đã chết.
4. Bộ điều phối promote B.
5. A vẫn chạy và còn kết nối với một nhóm client.
6. A và B cùng nhận ghi trên hai nhánh dữ liệu.

~~~mermaid
flowchart TD
    A["Trước sự cố: A là primary, B là standby"] --> P["Network partition"]
    P --> L["Nhóm 1 vẫn thấy A"]
    P --> R["Nhóm 2 thấy B, mất liên lạc với A"]
    L --> WA["A tiếp tục nhận ghi"]
    R --> PB["B được promote và nhận ghi"]
    WA --> S["Hai lịch sử ghi độc lập"]
    PB --> S
    S --> X["SPLIT-BRAIN"]
~~~

Nguyên nhân không nhất thiết là hai máy cùng hỏng. Chỉ cần hai phía có quan điểm khác nhau về quyền lãnh đạo và vẫn có đường ghi là đủ.

Các nguyên nhân phổ biến:

- Timeout quá ngắn hoặc failure detector quá nhạy.
- Không có quorum hoặc witness phù hợp.
- Primary cũ không bị fence.
- Load balancer hoặc client giữ route đến primary cũ.
- Shared storage không có reservation/fencing.
- Hai vùng dữ liệu active-active thiếu cơ chế conflict resolution.
- Operator promote thủ công trong lúc primary cũ vẫn còn hoạt động.

## 12. Hậu quả của split-brain

Khi hai primary cùng ghi, dữ liệu có thể phân nhánh:

- Một bản ghi được cập nhật thành hai giá trị khác nhau.
- Hai phía cùng cấp một ID hoặc sequence number.
- Một giao dịch được commit ở nhánh A nhưng không tồn tại ở nhánh B.
- Các ràng buộc duy nhất hoặc số dư bị vi phạm khi hợp nhất.
- Một sự kiện bên ngoài như gửi tiền, gửi email hoặc xuất hàng đã xảy ra hai lần.
- Một nhánh có thể ghi đè trạng thái mới hơn của nhánh kia khi đồng bộ lại.

Không phải mọi split-brain đều gây mất dữ liệu ngay lập tức. Tuy nhiên, khi hai lịch sử đã được client quan sát hoặc tạo side effect bên ngoài, việc chọn một nhánh có thể làm mất thao tác hợp lệ của nhánh còn lại.

Vì vậy, split-brain là vấn đề nhất quán và quyền ghi, không chỉ là vấn đề có hai process cùng chạy.

## 13. CAP và hành vi khi network partition

Trong hệ phân tán, network partition có thể khiến các nhóm nút không trao đổi được thông tin. Một hệ thống cần chọn cách hành xử:

- Chỉ cho phía có quorum tiếp tục ghi, phía thiểu số từ chối hoặc chờ. Cách này ưu tiên một lịch sử nhất quán theo giao thức.
- Cho cả hai phía tiếp tục ghi để tăng khả năng phục vụ, nhưng phải chấp nhận mô hình eventual consistency và giải quyết xung đột theo quy tắc ứng dụng.

CAP không có nghĩa hệ thống luôn phải chọn đúng hai trong ba thuộc tính theo cách đơn giản. Điểm quan trọng là trong thời gian partition, không thể đồng thời bảo đảm mọi request đều được phục vụ và mọi replica trả về một lịch sử tuyến tính nhất quán cho cùng dữ liệu.

Với database primary/standby cần strong consistency, phía không có quorum thường phải dừng ghi. Đây là hành vi có chủ đích để ngăn split-brain.

## 14. Active-active và xử lý xung đột

Trong một số hệ thống, nhiều vùng hoặc node được phép nhận ghi độc lập. Khi đó, không phải mọi trường hợp có nhiều leader đều là lỗi; vấn đề là hệ thống có định nghĩa rõ cách hợp nhất không.

Các chiến lược có thể gồm:

- **Single-writer per key/partition:** mỗi khóa hoặc partition chỉ có một chủ sở hữu ghi tại một thời điểm.
- **Consensus per shard:** các replica của từng shard dùng quorum để thống nhất thứ tự.
- **Conflict-free data type/CRDT:** dùng cấu trúc dữ liệu có phép merge được định nghĩa để hội tụ.
- **Application-level conflict resolution:** dùng version, timestamp có quy tắc hoặc nghiệp vụ để quyết định kết quả.
- **Reject on conflict:** từ chối cập nhật không thể hợp nhất và yêu cầu xử lý thủ công.

Last-write-wins chỉ an toàn khi semantics nghiệp vụ chấp nhận mất một trong các cập nhật và timestamp được xử lý đúng. Đồng hồ vật lý không đồng bộ có thể làm chọn nhầm phiên bản. Với số dư, tồn kho hoặc giao dịch tài chính, merge đơn giản theo timestamp thường không bảo toàn invariant.

## 15. Quy trình failover an toàn

Một quy trình failover có thể tổ chức theo các bước:

1. **Detect:** phát hiện primary không đáp ứng probe và thu thập tín hiệu từ nhiều nguồn.
2. **Assess:** xác định đây là process crash, node failure, storage failure hay network partition; kiểm tra quorum và replication state.
3. **Fence:** bảo đảm primary cũ không thể tiếp tục ghi vào tài nguyên liên quan.
4. **Elect:** chọn leader/primary mới theo giao thức quorum, term hoặc chính sách cluster.
5. **Promote:** đưa replica đủ điều kiện lên vai trò nhận ghi, phục hồi log và kiểm tra consistency.
6. **Route:** cập nhật service discovery, load balancer, proxy hoặc endpoint.
7. **Verify:** xác nhận chỉ có một writer hợp lệ, request ghi/đọc hoạt động và replication mới bắt đầu.
8. **Communicate:** ghi nhận sự cố, trạng thái RPO/RTO và thông tin cần cho đội vận hành.

~~~mermaid
flowchart TD
    A["Phát hiện primary không khỏe"] --> B["Đánh giá failure domain, quorum và replication lag"]
    B --> C{"Có quyền quyết định hợp lệ?"}
    C -->|Không| D["Giữ ghi ở trạng thái an toàn, tiếp tục điều tra"]
    C -->|Có| E["Fence primary cũ"]
    E --> F["Bầu chọn và promote replica"]
    F --> G["Cập nhật routing"]
    G --> H["Kiểm tra một writer, dữ liệu và replication"]
    H --> I["Dịch vụ hoạt động trên primary mới"]
~~~

Thứ tự chi tiết phụ thuộc giao thức. Một số consensus system bảo đảm leader mới chỉ commit sau quorum và dùng term để loại leader cũ; hệ thống shared-storage có thể cần fencing thiết bị trước khi mount volume ở node mới. Không được bỏ qua điều kiện an toàn chỉ để rút ngắn RTO.

## 16. Chọn replica nào để promote?

Replica gần nhất về mặt thời gian không nhất thiết là replica có lịch sử hợp lệ nhất. Cần xem:

- Replica có thuộc quorum hoặc có chứa mọi log entry đã commit không?
- LSN/offset đã nhận và đã flush đến đâu?
- Có gap trong WAL/binlog/replication stream không?
- Replica có đang recovery hoặc replay log chưa xong không?
- Có transaction đang được xác nhận nhưng chưa truyền đến replica không?
- Replica có checksum/page corruption hoặc storage error không?
- Có epoch/term mới hơn từ một lần failover trước không?

Trong hệ consensus, giao thức xác định candidate hợp lệ dựa trên term và độ đầy đủ của log. Với async database replication, operator có thể phải cân bằng tính mới của dữ liệu với tính toàn vẹn và quyết định RPO chấp nhận được.

Không nên chọn replica chỉ vì nó có replication lag nhỏ nhất tại một thời điểm nếu nó không đáp ứng điều kiện lịch sử/term của hệ thống.

## 17. Node recovery: đưa nút cũ trở lại cụm

Khi node cũ khởi động lại, quy trình an toàn thường gồm:

1. Giữ node ở trạng thái fenced hoặc không nhận ghi.
2. Thu thập log, crash dump và nguyên nhân sự cố nếu cần điều tra.
3. Kiểm tra storage, filesystem, checksum và trạng thái database.
4. Xác định epoch/term và primary hiện hành.
5. So sánh log position của node cũ với lịch sử authoritative.
6. Chọn cách đồng bộ: replay phần log còn thiếu, incremental resync hoặc full rebuild.
7. Đưa node vào vai trò follower/standby.
8. Theo dõi replication đến khi bắt kịp và vượt qua điều kiện readiness.
9. Chỉ cho phép node tham gia bầu chọn hoặc nhận vai trò theo chính sách cluster.

Node khởi động thành công chỉ chứng minh process chạy được. Nó chưa chứng minh dữ liệu đúng, replication đã bắt kịp hoặc node được phép nhận ghi.

## 18. Rejoin bằng log replay hay rebuild?

### Incremental catch-up

Nếu node cũ có một lịch sử là tiền tố hợp lệ của lịch sử primary hiện tại và còn đủ log để bắt kịp, nó có thể nhận và replay phần log còn thiếu.

Điều kiện:

- Có checkpoint/base state tương thích.
- Log cần thiết còn được giữ lại.
- Không có divergence không thể giải quyết bằng replay.
- Node tuân thủ term/epoch và không phát sinh ghi trong lúc catch-up.

### Full resynchronization

Nếu node bị divergent, thiếu log, data page hỏng hoặc không thể chứng minh trạng thái là tiền tố hợp lệ, cách an toàn có thể là tạo bản sao mới từ snapshot/base backup của primary hiện hành rồi replay log tiếp theo.

Full rebuild tốn băng thông và thời gian, nhưng thường dễ kiểm chứng hơn việc ghép hai lịch sử không tương thích.

Không nên tự động replay log của nhánh cũ lên nhánh mới nếu hai phía đã nhận ghi độc lập. Log replay chỉ giải quyết lịch sử có quan hệ hợp lệ; nó không tự giải quyết xung đột nghiệp vụ giữa hai nhánh.

## 19. Failback: chuyển dịch vụ trở lại nút ban đầu

**Failback** là chuyển vai trò primary về node hoặc site ban đầu sau khi nó đã được phục hồi. Failback nên là một planned switchover:

1. Xác nhận node cũ đã rejoin như standby và bắt kịp.
2. Đánh giá tải, storage, network và failure domain.
3. Thông báo hoặc chuẩn bị client cho thời điểm chuyển.
4. Giảm/dừng ghi mới trong khoảng chuyển vai trò theo giao thức.
5. Đồng bộ đến mốc nhất quán.
6. Fence primary hiện tại nếu quy trình yêu cầu.
7. Promote node đích và cập nhật routing.
8. Xác minh chỉ có một writer.
9. Thiết lập lại replication theo hướng mới.

Không nên failback chỉ vì node ban đầu đã online. Nếu primary mới đang ổn định, việc chuyển qua lại nhiều lần có thể tạo thêm rủi ro và downtime mà không đem lại lợi ích vận hành.

## 20. Nếu split-brain đã xảy ra thì làm gì?

Khi phát hiện hai primary đã cùng nhận ghi, ưu tiên đầu tiên là ngăn lịch sử tiếp tục phân nhánh:

1. **Dừng hoặc giới hạn ghi:** ngăn cả hai phía tạo thêm thay đổi; nếu cần, chuyển ứng dụng sang read-only.
2. **Cô lập và fence:** xác định các node/volume/endpoint đang có quyền ghi và chặn nhánh không được chọn.
3. **Bảo toàn bằng chứng:** giữ log, snapshot, WAL/binlog, audit record và thời gian sự kiện của từng nhánh.
4. **Xác định authoritative history:** dùng quorum, term/epoch, commit index, transaction log và quy tắc nghiệp vụ để chọn lịch sử chuẩn.
5. **Phân loại thay đổi phân kỳ:** thay đổi chỉ có ở nhánh A, chỉ có ở nhánh B, xung đột cùng đối tượng và side effect bên ngoài.
6. **Quyết định merge hoặc loại bỏ:** áp dụng quy tắc nghiệp vụ, không gộp tự động nếu có thể vi phạm invariant.
7. **Tái tạo replica:** rebuild hoặc resync nhánh thua từ lịch sử chuẩn.
8. **Xác minh:** kiểm tra invariant, checksum, số lượng bản ghi, sequence và side effect trước khi mở ghi.
9. **Phân tích nguyên nhân:** sửa failure detector, quorum, fencing hoặc routing đã cho phép split-brain.

Không xóa log hoặc khởi động đồng bộ hai chiều một cách vội vàng. Việc đó có thể phá bằng chứng cần thiết để khôi phục và khiến xung đột khó điều tra hơn.

## 21. Xung đột dữ liệu không chỉ là chọn bản ghi mới hơn

Giả sử hai phía cùng cập nhật số lượng tồn kho:

- Nhánh A trừ 2 sản phẩm sau khi xác nhận đơn hàng.
- Nhánh B trừ 3 sản phẩm sau khi xác nhận đơn khác.
- Cả hai phía đều bắt đầu từ tồn kho 5.

Chọn giá trị cuối theo timestamp có thể giữ một nhánh và làm mất đơn hàng ở nhánh kia. Cộng hai thay đổi thành tồn kho 0 có thể đúng trong ví dụ này, nhưng không phải mọi thao tác đều có phép cộng hợp lệ. Với chuyển tiền, cấp phát ID, đặt chỗ hoặc thanh toán, việc hợp nhất cần kiểm tra nghiệp vụ và side effect.

Nên lưu audit/event log có định danh idempotent để xác định thao tác nào đã thực hiện. Nếu một side effect bên ngoài không thể hoàn tác, hệ thống có thể cần compensation workflow thay vì rollback dữ liệu đơn giản.

## 22. Client retry và ambiguous outcome

Trong failover, kết nối có thể bị ngắt sau khi server đã commit nhưng trước khi client nhận response. Client không biết thao tác thành công hay chưa.

Nếu client retry một request không idempotent, thao tác có thể xảy ra hai lần. Ví dụ: trừ tiền hai lần, tạo hai đơn hàng hoặc gửi cùng một lệnh xuất kho hai lần.

Các biện pháp:

- Dùng idempotency key duy nhất cho một ý định nghiệp vụ.
- Ghi nhận request ID cùng kết quả trong cùng transaction.
- Khi retry, truy vấn trạng thái theo key trước khi thực hiện lại.
- Phân biệt lỗi trước commit, lỗi sau commit và timeout không rõ kết quả.
- Dùng transactional outbox hoặc cơ chế tương tự cho side effect phát ra sau commit.

Failover an toàn cần phối hợp cả server và client. Việc chuyển endpoint không tự giải quyết request đang bay hoặc kết quả commit không rõ.

## 23. Routing, DNS và connection pool

Sau khi primary thay đổi, client phải tìm được endpoint mới. Các cơ chế thường gặp:

- Virtual IP hoặc floating IP chuyển sang node mới.
- Load balancer cập nhật backend khỏe.
- Proxy/database router xác định leader hiện tại.
- Service discovery cập nhật endpoint.
- DNS đổi record, nhưng client và resolver có thể cache theo TTL.

Một số client giữ connection pool lâu dài và tiếp tục dùng kết nối cũ. Cần có cách đóng hoặc làm mất hiệu lực kết nối đến primary cũ, đồng thời client phải reconnect và xác định lại vai trò.

Readiness check cho endpoint ghi cần xác minh vai trò primary và epoch hiện hành. Nếu load balancer chỉ kiểm tra TCP port mở, nó có thể tiếp tục gửi write đến node cũ.

## 24. Witness, control plane và failure domain

Quorum chỉ đáng tin khi voter và witness không cùng phụ thuộc vào một failure domain dễ mất đồng thời.

Ví dụ, nếu ba voter đều đặt trong cùng một rack và switch, một sự cố rack có thể làm mất cả ba. Nếu witness nằm cùng máy với primary, primary hỏng có thể làm mất cả hai phiếu.

Khi thiết kế:

- Phân bố voter qua các rack/zone độc lập khi có thể.
- Đánh giá latency và khả năng liên lạc giữa các zone.
- Bảo vệ control plane khỏi việc bị partition cùng một đường với data plane.
- Đảm bảo witness không trở thành điểm lỗi đơn.
- Kiểm thử tình huống mất một zone và mất đường mạng liên vùng.

Không nên đặt quorum ở các vị trí chỉ khác hostname nhưng cùng nguồn điện, switch hoặc storage.

## 25. Theo dõi và cảnh báo

| Nhóm | Chỉ số |
|---|---|
| Failure detection | Heartbeat delay, timeout, false suspicion, node flapping |
| Quorum | Voter reachable, quorum availability, election count, term/epoch |
| Replication | LSN/offset lag, bytes pending, replay delay, apply errors |
| Fencing | Thời gian fence, kết quả fence, token/epoch bị từ chối |
| Failover | Thời gian detect/promote/route, số lần failover, lỗi promotion |
| Client | Connection reset, retry, timeout, ambiguous commit và duplicate request |
| Data integrity | Checksum error, divergence, conflict count, invariant violations |
| Capacity | WAL/archive growth, storage latency, disk free space |

Alert nên phân biệt node down, node suspected, mất quorum, replication lag cao, fencing thất bại và có hơn một endpoint tự nhận primary. Các cảnh báo này có mức độ và hành động khác nhau.

Một cluster có hai node cùng báo primary là tín hiệu nghiêm trọng; cần chặn ghi và điều tra trước khi tiếp tục tự động hóa.

## 26. Runbook failover mẫu

Runbook phải được điều chỉnh theo database/cluster cụ thể, nhưng có thể dùng khung sau:

### Trước khi promote

- Xác định primary hiện tại và endpoint client đang dùng.
- Xác minh quorum, witness và term/epoch.
- Kiểm tra replication position và trạng thái commit.
- Xác định primary cũ còn truy cập storage hoặc client không.
- Thực hiện fencing theo cơ chế đã kiểm thử.
- Ghi nhận RPO dự kiến và người có quyền quyết định nếu dữ liệu có thể mất.

### Trong khi promote

- Promote đúng một replica đủ điều kiện.
- Xác minh database hoàn tất recovery/replay.
- Xác minh node mới có quyền ghi theo epoch hiện tại.
- Cập nhật routing và làm mới connection pool.
- Chạy kiểm tra đọc/ghi nhỏ, có kiểm soát và idempotent.

### Sau khi promote

- Xác minh không còn primary cũ nhận ghi.
- Thiết lập replication từ primary mới.
- Theo dõi lag, error rate, latency và dung lượng log.
- Ghi lại timeline, RPO thực tế, RTO thực tế và quyết định vận hành.
- Lập kế hoạch node recovery và failback riêng.

Nếu quorum hoặc fencing không thể xác minh, dừng promotion tự động và chuyển sang quy trình sự cố có kiểm soát. Một dịch vụ tạm ngừng ghi có thể phục hồi; hai lịch sử ghi phân kỳ có thể gây mất dữ liệu khó đảo ngược.

## 27. Thực hành: mô phỏng network partition

Xét cụm ba voter A, B, C:

- A là leader, B và C là follower.
- A và B bị mất kết nối với nhau.
- B vẫn liên lạc với C.
- A vẫn có kết nối đến một số client cũ.

Hãy phân tích:

1. Nhóm nào có majority quorum?
2. B và C có thể bầu leader mới theo giao thức majority không?
3. Điều gì ngăn A tiếp tục ghi vào storage?
4. Nếu A vẫn có kết nối đến client nhưng không còn quorum, write phải được xử lý thế nào?
5. Khi mạng phục hồi, A cần làm gì trước khi tham gia lại?

Gợi ý:

- Nhóm B+C có hai trong ba phiếu, nên có thể đạt majority nếu giao thức và log cho phép.
- A chỉ có một phiếu và không được commit quyết định mới theo quorum.
- Fencing token/term hoặc cơ chế storage fencing phải ngăn A ghi bằng quyền cũ.
- A cần hạ vai trò, nhận term mới và catch up từ lịch sử authoritative trước khi readiness.

## 28. Thực hành: kiểm thử node recovery

Một bài diễn tập an toàn có thể thực hiện trong môi trường lab:

1. Dựng cụm primary/standby với dữ liệu thử nghiệm và replication.
2. Ghi nhận LSN/offset, transaction ID và trạng thái quorum ban đầu.
3. Dừng đột ngột primary hoặc cắt một đường mạng đã chọn.
4. Quan sát failure detector, election và fencing.
5. Xác nhận standby được promote theo điều kiện đã thiết kế.
6. Gửi request có idempotency key và kiểm tra kết quả sau failover.
7. Khởi động lại node cũ trong trạng thái không nhận ghi.
8. Quan sát node cũ rejoin, replay log hoặc full resync.
9. Xác minh chỉ có một primary và dữ liệu hội tụ.
10. Thử planned failback và ghi lại RPO/RTO đo được.

Không thử tạo split-brain trên hệ thống production đang giữ dữ liệu thật. Fault injection cần giới hạn phạm vi, có kế hoạch dừng, snapshot/backup và tiêu chí rollback rõ ràng.

## 29. Các hiểu nhầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Không nhận heartbeat nghĩa là node đã chết | Có thể chỉ là network partition hoặc node bị chậm |
| Promote standby là đủ để failover an toàn | Cần kiểm tra quorum, replication state, fencing và routing |
| Quorum tự động tắt primary cũ | Quorum quyết định quyền trong control plane; cần giao thức/token/fencing để chặn tác động ghi cũ |
| Synchronous replication luôn bảo đảm RPO=0 | Còn phụ thuộc điều kiện ACK, flush bền vững và cách chọn replica khi failover |
| Node cũ khởi động được là có thể nhận ghi | Nó phải rejoin đúng epoch và đồng bộ với lịch sử authoritative |
| Checkpoint hoặc restart sẽ tự giải quyết split-brain | Hai lịch sử phân kỳ cần chọn nguồn chuẩn và xử lý xung đột |
| Last-write-wins luôn hợp nhất được dữ liệu | Có thể làm mất giao dịch hoặc vi phạm invariant nghiệp vụ |
| Failback nên diễn ra ngay khi primary cũ online | Cần catch up và planned switchover |
| Load balancer kiểm tra port là đủ | Endpoint ghi phải xác minh role/readiness và loại bỏ kết nối đến primary cũ |
| Retry request sau failover luôn an toàn | Kết quả commit có thể không rõ; cần idempotency và truy vấn trạng thái |

## 30. Checklist thiết kế hệ thống chịu lỗi

- [ ] Failure detector có phân biệt process health, readiness, replication và quorum không?
- [ ] Timeout có được kiểm thử với latency, pause và network jitter thực tế không?
- [ ] Có quorum/witness phù hợp với số voter và failure domain không?
- [ ] Giao thức có term/epoch hoặc fencing token đơn điệu không?
- [ ] Storage và dịch vụ nhận ghi có thực sự kiểm tra quyền/epoch hiện hành không?
- [ ] Có cách fence primary cũ khi network partition không?
- [ ] Điều kiện chọn replica promote có dựa trên committed history và replication state không?
- [ ] RPO/RTO có được định nghĩa và đo trong diễn tập không?
- [ ] Node cũ có mặc định rejoin ở vai trò follower không?
- [ ] Có quy trình incremental catch-up và full rebuild khi divergence không?
- [ ] Failback có được thực hiện như planned switchover không?
- [ ] Client có retry idempotent và xử lý ambiguous commit outcome không?
- [ ] Routing/readiness có loại bỏ primary cũ và connection pool stale không?
- [ ] Có runbook xử lý split-brain, bảo toàn log và reconciliation không?
- [ ] Có backup, audit log và kế hoạch kiểm tra data integrity sau sự cố không?
- [ ] Fault injection đã kiểm tra mất node, partition một chiều, mất witness và fencing failure chưa?

## 31. Kết nối với hệ phân tán và độ tin cậy

Failover là một quyết định về quyền phục vụ và quyền ghi trong điều kiện thông tin không hoàn hảo. Heartbeat giúp phát hiện nghi ngờ; quorum và consensus thống nhất quyết định; term/epoch phân biệt các thế hệ leader; fencing ngăn node cũ tiếp tục tác động; replication giữ bản sao dữ liệu; recovery đưa node lỗi trở lại lịch sử hiện hành.

Split-brain xảy ra khi các phía cùng hành động như primary mà không có một cơ chế duy nhất quyết định thứ tự ghi. Khi đã có hai lịch sử, recovery cần bảo toàn bằng chứng, chọn lịch sử authoritative và giải quyết các thay đổi phân kỳ theo nghiệp vụ. Việc khởi động lại process hoặc nối mạng trở lại không tự hợp nhất được các lịch sử đó.

Một hệ thống chịu lỗi tốt phải xác định rõ **ai có quyền ghi, quyền đó được chứng minh bằng gì, node cũ bị vô hiệu hóa ra sao, replica nào đủ điều kiện promote và dữ liệu được xác minh thế nào khi rejoin**. Khi các quy tắc này được triển khai và diễn tập, failover có thể phục hồi dịch vụ mà không tạo ra hai nguồn sự thật.
