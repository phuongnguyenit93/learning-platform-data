# Quorum hoặc replication theo mô hình hệ thống đang dùng

Trong hệ thống phân tán, dữ liệu thường được lưu trên nhiều node hoặc nhiều vùng để tăng khả năng chịu lỗi và duy trì dịch vụ khi một thành phần ngừng hoạt động. Replication tạo và duy trì các bản sao dữ liệu; quorum quy định cần bao nhiêu thành viên hoặc bản sao tham gia để một quyết định được chấp nhận. Hai cơ chế có liên quan nhưng không đồng nghĩa: replication mô tả cách dữ liệu được truyền và lưu ở nhiều nơi, còn quorum mô tả điều kiện để đọc, ghi, bầu leader hoặc tiếp tục một hoạt động an toàn.

Không có một cấu hình quorum hoặc replication phù hợp cho mọi hệ thống. Một database leader-based, một hệ thống consensus, một datastore dùng quorum đọc-ghi và một hệ thống multi-leader có thể đưa ra các bảo đảm khác nhau. Kiểm thử độ tin cậy cần bắt đầu từ mô hình thực tế đang dùng, xác định dữ liệu nào được xác nhận là bền vững, node nào có quyền ghi, điều gì xảy ra khi mất quorum và cách replica bắt kịp sau sự cố.

Bài học này hướng dẫn cách đọc mô hình quorum và replication, xác định các bất biến nhất quán, xây dựng kịch bản mất node hoặc network partition, đo replication lag và kiểm chứng failover, stale read, split-brain, recovery cùng bằng chứng RPO/RTO.

## 1. Replication và quorum giải quyết hai phần khác nhau

### 1.1. Replication là gì?

Replication là quá trình duy trì nhiều bản sao của dữ liệu hoặc trạng thái trên các node, tiến trình hoặc failure domain khác nhau. Mục tiêu có thể gồm:

- Duy trì dữ liệu khi một node hoặc vùng bị lỗi.
- Tăng khả năng đọc bằng cách phân phối read traffic.
- Giảm thời gian phục hồi sau khi node hỏng.
- Phục vụ người dùng ở nhiều khu vực địa lý.
- Hỗ trợ khả năng mở rộng hoặc tính sẵn sàng.

Replication không tự động bảo đảm các bản sao luôn giống nhau. Tùy kiến trúc, một replica có thể chậm hơn nguồn, nhận event theo thứ tự khác hoặc tạm thời không thể cập nhật khi mất mạng.

### 1.2. Quorum là gì?

Quorum là số thành viên hoặc số xác nhận tối thiểu cần thiết để một hoạt động được chấp nhận. Quorum có thể được dùng cho:

- Bầu leader hoặc xác nhận một thay đổi trong nhóm consensus.
- Quyết định một bản ghi đã được commit.
- Xác định số replica phải xác nhận một lần ghi.
- Xác định số replica cần tham gia một lần đọc.
- Ngăn hai phân vùng mạng cùng tự nhận quyền điều phối.

Quorum giúp các thành viên đạt được quyết định theo một quy tắc chung. Nó không tự bảo đảm dữ liệu đã được ghi bền vững nếu giao thức commit, storage hoặc acknowledgment không có bảo đảm đó.

### 1.3. Quan hệ giữa hai cơ chế

Replication tạo nhiều bản sao; quorum có thể quyết định khi nào một thao tác được coi là đủ xác nhận giữa các bản sao. Trong một số hệ thống, quorum còn quyết định thành phần nào được phép làm leader hoặc tiếp tục ghi.

Ví dụ, một nhóm có ba replica. Hệ thống có thể yêu cầu hai thành viên xác nhận một quyết định. Nếu một node mất, hai node còn lại vẫn có thể tạo quorum. Nhưng điều đó chỉ đúng nếu cả hai node còn lại thuộc cùng nhóm cấu hình hợp lệ, có kết nối cần thiết và giao thức của hệ thống cho phép tiếp tục.

Không nên kết luận chỉ từ số node đang online. Một node có thể online nhưng bị partition khỏi quorum, ở phiên bản dữ liệu cũ hoặc không có quyền tham gia quyết định hiện tại.

## 2. Các mô hình replication thường gặp

### 2.1. Leader-follower

Một node giữ vai trò leader hoặc primary nhận ghi. Các follower hoặc replica nhận dữ liệu từ leader theo cơ chế đồng bộ hay bất đồng bộ. Read có thể được phục vụ từ leader hoặc follower tùy mức nhất quán.

Luồng khái quát:

1. Client gửi ghi đến leader.
2. Leader ghi log hoặc dữ liệu cục bộ.
3. Thay đổi được gửi đến follower.
4. Theo chính sách commit, leader xác nhận cho client.
5. Follower áp dụng thay đổi và cập nhật vị trí đã theo kịp.

Các điểm cần kiểm chứng:

- Chỉ leader hợp lệ nhận ghi.
- Follower không nhận ghi ngoài thiết kế.
- Client acknowledgment chỉ được trả khi đạt điều kiện durability đã cam kết.
- Replica lag được đo bằng log position, sequence hoặc timestamp phù hợp.
- Khi leader lỗi, leader mới được bầu hoặc promote theo quy tắc.
- Leader cũ bị ngăn tiếp tục ghi sau khi mất quyền.

### 2.2. Multi-leader

Nhiều node hoặc vùng có thể nhận ghi. Các thay đổi được replicate giữa các leader và có thể xảy ra conflict nếu hai nơi cập nhật cùng dữ liệu.

Kiểm thử cần xác định:

- Conflict được phát hiện và giải quyết theo quy tắc nào.
- Hai thao tác đồng thời có thể ghi đè nhau không.
- Timestamp, version hoặc logical clock được dùng ra sao.
- Network partition có cho phép cả hai phía tiếp tục ghi không.
- Khi kết nối phục hồi, dữ liệu có hội tụ và giữ được bất biến nghiệp vụ không.

Multi-leader có thể tăng khả năng ghi tại nhiều vùng, nhưng đòi hỏi chính sách conflict rõ. Không giả định last-write-wins là an toàn cho mọi dữ liệu. Với số dư, tồn kho hoặc trạng thái thanh toán, một lần ghi đè có thể làm mất tác dụng nghiệp vụ.

### 2.3. Leaderless hoặc quorum-based replication

Một số datastore phân phối dữ liệu trên nhiều replica mà không yêu cầu một leader duy nhất cho mọi key. Client hoặc coordinator gửi thao tác đến một tập replica; số xác nhận đọc/ghi được điều chỉnh bằng các tham số quorum.

Với một số hệ thống, các tham số thường được mô tả là:

- N: số replica được cấu hình cho một dữ liệu hoặc partition.
- W: số replica cần xác nhận để ghi được chấp nhận.
- R: số replica được hỏi hoặc cần phản hồi cho một lần đọc.

Một quy tắc giao nhau thường được nhắc đến là R + W > N. Khi áp dụng đúng mô hình và cùng replica set, điều này có thể làm tập replica đọc giao với tập replica đã xác nhận ghi. Tuy nhiên, công thức này không tự bảo đảm strong consistency trong mọi hệ thống. Còn phụ thuộc version reconciliation, read repair, hinted handoff, concurrent writes, quorum thực tế, membership thay đổi và cách xử lý conflict.

Phải đọc tài liệu của datastore đang dùng để hiểu R, W, N có ý nghĩa chính xác ra sao. Không áp dụng công thức này cho một giao thức leader-based hoặc consensus như thể chúng có cùng semantics.

## 3. Các kiểu replication và ý nghĩa của acknowledgment

### 3.1. Synchronous replication

Với replication đồng bộ, thao tác ghi thường chờ một hoặc nhiều replica xác nhận trước khi trả thành công. Mục tiêu là giảm nguy cơ mất dữ liệu đã được xác nhận khi một node lỗi.

Ưu điểm:

- Có thể bảo vệ tốt hơn các ghi đã xác nhận trước một số dạng failover.
- Dễ xác định durability boundary nếu commit protocol rõ ràng.
- Có thể hỗ trợ đọc nhất quán mạnh theo thiết kế.

Chi phí và rủi ro:

- Latency ghi tăng theo độ trễ của replica cần xác nhận.
- Mất kết nối đến replica có thể làm ghi chậm hoặc không thể tiếp tục.
- Nếu chính sách yêu cầu đủ replica, hệ thống có thể từ chối ghi khi không đạt quorum.
- Một replica chậm có thể trở thành điểm nghẽn.

Kiểm thử cần xác minh client chỉ nhận acknowledgment sau điều kiện commit đã định; khi replica cần thiết không phản hồi, hệ thống xử lý theo chính sách thay vì trả thành công sớm.

### 3.2. Asynchronous replication

Với replication bất đồng bộ, leader hoặc node nhận ghi có thể trả thành công trước khi mọi replica nhận và áp dụng thay đổi. Cách này giảm latency và có thể duy trì ghi khi replica chậm, nhưng tạo khoảng thời gian mà một số bản sao chưa có dữ liệu mới nhất.

Rủi ro:

- Promote replica chưa bắt kịp có thể làm mất các ghi đã được xác nhận theo semantics của hệ thống.
- Read từ replica chậm có thể trả dữ liệu cũ.
- Node quay lại cần catch-up hoặc snapshot/rebuild.
- Network partition kéo dài có thể tạo lag lớn hoặc conflict.

Kiểm thử cần ghi nhận log position và các transaction đã xác nhận ngay trước fault, sau đó xác minh replica được promote có chứa những dữ liệu nào. Không dùng replication lag trung bình để kết luận RPO; cần đối chiếu giao dịch nghiệp vụ.

### 3.3. Semi-synchronous hoặc policy kết hợp

Một số hệ thống chờ ít nhất một replica xác nhận nhưng không chờ tất cả replica. Một số hệ thống thay đổi chính sách theo trạng thái cụm. Cần ghi chính xác điều kiện nào được dùng khi đủ node, khi mất node và khi replica chậm.

Không mô tả hệ thống đơn giản là synchronous hoặc asynchronous nếu thực tế có nhiều chế độ. Kiểm thử phải xác minh hành vi tại từng trạng thái topology.

### 3.4. Acknowledgment không phải lúc nào cũng là durability

Cần hỏi acknowledgment có nghĩa là:

- Request đã được nhận vào bộ nhớ?
- Log đã được ghi vào page cache?
- Log đã được fsync xuống storage?
- Một replica đã xác nhận?
- Đã có quorum xác nhận?
- Dữ liệu đã được áp dụng vào state machine?
- Event đã được commit và có thể replay?

Ý nghĩa phụ thuộc hệ thống. Kiểm thử RPO phải dựa trên hợp đồng acknowledgment cụ thể, không suy ra từ HTTP 200 hoặc log “write success” chung chung.

## 4. Quorum đọc, quorum ghi và quorum consensus

### 4.1. Read/write quorum

Trong mô hình có R và W, read quorum và write quorum quy định số replica tham gia đọc/ghi. Nếu cùng một replica set có N bản sao và tập đọc giao với tập ghi, reader có thể nhận được ít nhất một replica đã thấy phiên bản ghi.

Ví dụ minh họa N = 3, W = 2 và R = 2. Một lần ghi cần hai replica xác nhận; một lần đọc hỏi hai replica. Hai tập có ít nhất một thành viên chung nếu chúng thuộc cùng replica set và membership không thay đổi theo cách phá vỡ giả định.

Điều này chưa tự đảm bảo reader trả phiên bản mới nhất. Hệ thống còn cần so sánh version, timestamp hoặc causal metadata và chọn/merge kết quả theo quy tắc. Nếu replica trả lời khác version, read repair hoặc reconciliation có thể cần thiết.

### 4.2. Consensus quorum

Trong một nhóm consensus, quorum thường là đa số thành viên của cấu hình hiện hành hoặc một quy tắc membership cụ thể. Quorum giúp các node thống nhất leader, log hoặc quyết định commit. Với nhóm có số thành viên lẻ, đa số thường cho phép chịu lỗi một số node mà không có hai đa số giao nhau tách biệt.

Ví dụ nhóm ba thành viên thường cần hai phiếu; nhóm năm thành viên thường cần ba phiếu. Đây là minh họa cho majority quorum. Các hệ thống có joint consensus, dynamic membership hoặc weighted voting có quy tắc chuyển cấu hình riêng.

Consensus quorum khác với read/write quorum của datastore leaderless. Không dùng R + W > N để giải thích bầu leader nếu hệ thống dùng một giao thức consensus.

### 4.3. Quorum không đạt được

Khi không đủ quorum, hành vi an toàn có thể là:

- Dừng ghi để tránh hai phía cùng nhận quyền.
- Vẫn cho phép một số thao tác đọc theo mức consistency được hỗ trợ.
- Từ chối request mới hoặc trả lỗi retryable.
- Chờ khôi phục thành viên hoặc thay đổi membership theo quy trình.

Một số hệ thống có thể cho phép đọc stale hoặc hoạt động hạn chế khi mất quorum. Cần phân biệt rõ chế độ degraded này với việc tiếp tục commit dữ liệu nhất quán.

Kiểm thử cần xác minh cụm không tự ý hạ điều kiện quorum để duy trì availability nếu điều đó vi phạm safety invariant. Nếu hệ thống có chế độ degraded, các giới hạn và semantics phải được tài liệu hóa và đo lường.

## 5. Safety, liveness và tính nhất quán

### 5.1. Safety

Safety mô tả điều không được phép xảy ra:

- Hai leader cùng có quyền ghi cho cùng một phạm vi nếu kiến trúc yêu cầu single-leader.
- Ghi đã được xác nhận bị mất ngoài RPO.
- Version cũ ghi đè version mới.
- Một giao dịch hoặc event bị áp dụng trùng ngoài quy tắc.
- Hai replica hội tụ về trạng thái vi phạm invariant nghiệp vụ.
- Một node đã mất quyền vẫn có thể ghi vào storage dùng chung.

### 5.2. Liveness

Liveness mô tả hệ thống có thể tiếp tục tiến triển:

- Đạt quorum sau khi node hoặc đường mạng được khôi phục.
- Bầu leader mới trong giới hạn thời gian.
- Replica bắt kịp log hoặc dữ liệu.
- Read/write trở lại theo chính sách.
- Queue và backlog được xử lý.
- Node lỗi có thể rejoin mà không phá trạng thái hiện tại.

Một hệ thống có thể bảo vệ safety bằng cách từ chối ghi khi mất quorum. Điều đó có thể làm availability giảm trong thời gian partition nhưng vẫn đúng thiết kế. Kiểm thử phải đánh giá theo hợp đồng consistency và SLO, không coi mọi lần từ chối là lỗi logic.

### 5.3. Các mức consistency

Các mức thường gặp gồm:

- **Strong/linearizable read:** thao tác đọc quan sát được một thứ tự nhất quán với thời gian thực theo hợp đồng.
- **Sequential consistency:** các thao tác có thể được sắp theo một thứ tự toàn cục phù hợp với thứ tự của từng process, nhưng không nhất thiết tuân thủ thời gian thực.
- **Causal consistency:** các thao tác có quan hệ nhân quả được quan sát theo thứ tự tương ứng.
- **Eventual consistency:** nếu không có cập nhật mới và quá trình truyền dữ liệu tiếp tục, các replica cuối cùng hội tụ.
- **Read-your-writes:** client nhìn thấy thay đổi do chính mình vừa ghi trong phạm vi được đảm bảo.

Tên gọi và semantics cụ thể có thể khác giữa các sản phẩm. Cần ghi mức consistency thực tế của thao tác, không chỉ tên chế độ cấu hình.

## 6. Replication lag và khả năng hội tụ

### 6.1. Đo lag

Replication lag có thể được đo theo:

- Thời gian từ khi nguồn commit đến khi replica áp dụng.
- Chênh lệch log sequence number hoặc offset.
- Số transaction/event chưa được gửi, nhận hoặc áp dụng.
- Số byte hoặc record còn trong backlog replication.
- Thời gian catch-up sau khi node trở lại.

Một số hệ thống chỉ báo lag theo thời gian, một số báo theo vị trí log. Cần hiểu metric có đo dữ liệu đã nhận hay đã áp dụng. Replica có thể nhận log nhưng chưa apply, nên hai mốc không tương đương.

### 6.2. Lag và RPO

Replication lag là một tín hiệu quan trọng nhưng không tự động bằng RPO. RPO cần trả lời dữ liệu đã được xác nhận trước sự cố có còn tồn tại sau recovery hay không.

Để kiểm chứng:

1. Tạo các transaction có ID duy nhất và timestamp/sequence có thể đối chiếu.
2. Ghi lại transaction nào client đã nhận xác nhận.
3. Ghi nhận log position và replica lag trước fault.
4. Tạo lỗi hoặc partition tại thời điểm đã chọn.
5. Promote hoặc khôi phục theo runbook.
6. Đối chiếu tập transaction đã xác nhận với dữ liệu sau recovery.
7. Phân loại transaction thiếu, chưa xác định, trùng hoặc được replay.

Không dùng một dashboard lag trung bình làm bằng chứng duy nhất. Một transaction đã được xác nhận có thể nằm ở phần đuôi log bị mất dù lag trung bình nhỏ.

### 6.3. Catch-up và convergence

Khi replica quay lại, nó có thể cần:

- Replay log còn thiếu.
- Nhận snapshot mới.
- Rebuild index hoặc derived state.
- Resolve conflict.
- Chạy read repair hoặc anti-entropy.
- Cập nhật membership và trạng thái health.

Node không nên nhận traffic hoặc quyền ghi trước khi đạt điều kiện rejoin. Một node có dữ liệu cũ nhưng vẫn được đánh dấu healthy có thể phục vụ stale read hoặc làm mất cập nhật mới hơn.

## 7. Network partition và split-brain

### 7.1. Partition không đồng nghĩa node chết

Network partition xảy ra khi các thành viên không thể liên lạc qua một hoặc nhiều đường mạng. Mỗi node có thể vẫn chạy, giữ RAM và storage, và tiếp tục nhận request từ client riêng. Một phía có thể không biết phía kia vẫn hoạt động.

Các tình huống cần phân biệt:

- Một node bị cô lập khỏi phần còn lại.
- Hai nhóm node không thể liên lạc với nhau.
- Request đi được một chiều nhưng response không quay lại.
- Node liên lạc được với quorum nhưng mất kết nối với client.
- Client truy cập được một replica cũ nhưng không truy cập được leader.
- Một vùng mất đường đến identity hoặc storage nhưng vẫn có network nội bộ.

### 7.2. Split-brain

Split-brain xảy ra khi hai phía cùng hành xử như thể mình có quyền điều phối hoặc ghi cho cùng một phạm vi dữ liệu. Hậu quả có thể là hai lịch sử ghi không tương thích, dữ liệu phân nhánh hoặc tác dụng phụ nghiệp vụ bị thực hiện hai lần.

Các cơ chế giảm rủi ro:

- Quorum/consensus để chỉ một phía có quyền quyết định.
- Leader term, epoch hoặc fencing token tăng dần.
- Lease có thời hạn và kiểm tra quyền ở nơi nhận ghi.
- Storage từ chối thao tác từ leader đã mất quyền.
- Membership và reconfiguration có quy trình rõ.

Fencing phải được thực thi ở nơi có thể ngăn tác động thật. Chỉ đánh dấu node cũ là unhealthy trong control plane chưa đủ nếu node đó vẫn có thể ghi vào storage.

### 7.3. Kiểm tra fencing

Ví dụ node A đang giữ epoch 12. Sau failover, node B nhận epoch 13. Storage chỉ chấp nhận thao tác với epoch hiện hành. Khi A kết nối lại và thử ghi bằng epoch 12, thao tác phải bị từ chối.

Kiểm thử cần chứng minh:

- Epoch hoặc token mới được cấp theo quy trình.
- Node cũ không thể lấy lại quyền chỉ bằng cách reconnect.
- Storage hoặc lớp ghi từ chối token cũ.
- Node cũ phải đồng bộ và rejoin theo đúng membership trước khi được phép tham gia.
- Không có dữ liệu cũ ghi đè dữ liệu đã commit bởi leader mới.

## 8. Kịch bản kiểm thử quorum và replication

### 8.1. Baseline

Trước fault injection, ghi:

- Số node, replica factor và membership hiện hành.
- Vai trò leader/follower hoặc topology multi-leader.
- Chính sách sync/async và điều kiện acknowledgment.
- Quorum đọc/ghi hoặc consensus quorum theo đúng implementation.
- Replication lag, log position, throughput và error rate.
- Read/write consistency được yêu cầu.
- SLI/SLO và RTO/RPO liên quan.

Tạo dữ liệu có ID duy nhất, đọc/ghi từ các client hoặc vùng khác nhau và ghi lại kết quả. Kiểm tra baseline không có lag hoặc lỗi bất thường trước khi thử.

### 8.2. Mất một replica

Dừng một node hoặc cô lập nó khỏi cụm trong môi trường thử nghiệm. Kiểm tra:

- Quorum có còn đạt không?
- Read/write có tiếp tục theo thiết kế không?
- Acknowledgment có tuân thủ durability policy không?
- Replica lag và tải trên các node còn lại thay đổi thế nào?
- Có node nào tự nhận vai trò leader trái phép không?
- SLI có nằm trong giới hạn hoặc phục hồi theo mục tiêu không?

Sau khi node trở lại, xác minh catch-up, rejoin và dữ liệu hội tụ.

### 8.3. Mất quorum

Tạo partition khiến một phía không đủ thành viên để đạt quorum. Kết quả mong đợi phụ thuộc kiến trúc:

- Phía có quorum có thể tiếp tục các thao tác được phép.
- Phía không có quorum phải từ chối hoặc giới hạn thao tác theo consistency policy.
- Không có hai leader hợp lệ cho cùng phạm vi.
- Client nhận lỗi rõ ràng và không retry vô hạn.
- Khi mạng phục hồi, membership và log được hòa giải theo giao thức.

Ghi cả thao tác được chấp nhận và bị từ chối. Một hệ thống từ chối ghi đúng lúc mất quorum có thể đang bảo vệ safety.

### 8.4. Replica lag cao

Làm chậm replication hoặc giảm bandwidth trên đường truyền giữa replica. Quan sát:

- Lag tăng theo thời gian.
- Read từ replica có trả dữ liệu cũ không?
- Ghi có chờ replica hoặc vẫn được xác nhận theo policy?
- Khi lag vượt ngưỡng, hệ thống có loại replica khỏi read pool không?
- Khi mạng phục hồi, replica catch-up có làm tăng tải hoặc latency không?

Thử cả trường hợp replica nhận log nhưng apply chậm nếu hệ thống có thể quan sát riêng hai giai đoạn.

### 8.5. Failover trong lúc có ghi

Gửi liên tục transaction có ID duy nhất, sau đó dừng leader hoặc tạo partition. Sau failover:

- Xác định transaction nào client đã nhận xác nhận.
- Đối chiếu transaction có mặt trên leader mới.
- Kiểm tra transaction chưa xác nhận có thể đã commit hay chưa.
- Gửi lại request với cùng idempotency key nếu hợp đồng hỗ trợ.
- Kiểm tra version và ordering.
- Xác minh leader cũ bị fencing.

### 8.6. Rejoin, rebuild và rebalance

Khôi phục node đã bị cô lập. Kiểm tra:

- Node có nhận đúng snapshot/log còn thiếu không?
- Node có được đánh dấu ready trước khi catch-up xong không?
- Rebalance có tạo tải lớn lên node còn lại không?
- Replica có bị đưa vào read/write pool quá sớm không?
- Có conflict hoặc duplicate event khi replay không?
- Thời gian phục hồi replica có nằm trong mục tiêu vận hành không?

## 9. Ma trận fault và kết quả mong đợi

| Fault | Quan sát chính | Bất biến cần giữ |
|---|---|---|
| Một replica dừng | Quorum, leader, lag và throughput | Không mất ghi đã xác nhận ngoài RPO |
| Mất majority | Khả năng commit và bầu leader | Không có hai phía cùng commit trái phép |
| Partition bất đối xứng | Request/response và membership | Quyền ghi không bị cấp trùng |
| Replication delay | Lag, stale read và read routing | Read consistency theo hợp đồng |
| Replication packet loss | Retransmission, backlog và timeout | Dữ liệu cuối cùng hội tụ, không bỏ sót |
| Leader crash sau commit | Log durability và election | Ghi đã xác nhận vẫn tồn tại theo cam kết |
| Leader crash trước commit | Transaction chưa xác định | Không báo thành công khi chưa đủ điều kiện |
| Replica rejoin | Catch-up, snapshot và reconfiguration | Dữ liệu cũ không ghi đè dữ liệu mới |
| Membership change | Quorum transition | Không có khoảng cấu hình tạo hai quorum tách biệt |
| Concurrent writes | Conflict và version | Bất biến nghiệp vụ được giữ |

Mỗi fault nên có giả thuyết, phạm vi, thời lượng, dữ liệu thử, tiêu chí dừng và bằng chứng cần thu thập. Không kết hợp nhiều fault trong lượt đầu nếu chưa hiểu hành vi riêng của từng loại.

## 10. Đọc và kiểm tra dữ liệu sau failover

### 10.1. Phân biệt stale read với lost write

Stale read xảy ra khi một replica trả dữ liệu cũ hơn phiên bản đã được ghi ở nơi khác. Lost write xảy ra khi một thay đổi đã được xác nhận theo hợp đồng nhưng không còn trong trạng thái phục hồi.

Một lần đọc cũ chưa chứng minh dữ liệu đã mất; replica có thể chưa catch-up. Ngược lại, read từ leader mới thành công không chứng minh mọi ghi trước sự cố đều còn.

Để phân biệt:

- Ghi ID và version cho mỗi transaction.
- Ghi acknowledgment và commit point.
- Đọc từ từng replica hoặc read path có thể quan sát.
- Ghi replica log position và apply position.
- Chờ convergence theo thời hạn quy định.
- Đối chiếu với nguồn có thẩm quyền.

### 10.2. Kiểm tra read-your-writes

Sau khi client ghi thành công, thực hiện read theo đường mà client thực tế sử dụng. Nếu hệ thống cam kết read-your-writes, dữ liệu mới phải nhìn thấy theo hợp đồng.

Nếu read được định tuyến đến replica bất đồng bộ, có thể cần session consistency, version token hoặc đọc từ primary trong một khoảng thời gian. Kiểm thử cần xác minh hành vi được tài liệu hóa, không giả định mọi replica đọc đều có dữ liệu mới ngay lập tức.

### 10.3. Đối soát bất biến nghiệp vụ

Chọn các bất biến phù hợp:

- Không có business key bị tạo trùng ngoài quy tắc.
- Số dư hoặc tổng debit/credit được bảo toàn.
- Tồn kho không âm nếu nghiệp vụ cấm.
- Version không lùi.
- Event đã áp dụng không bị áp dụng lặp.
- Quan hệ tham chiếu vẫn hợp lệ.
- Các giao dịch đã xác nhận có mặt sau failover.
- Các conflict được giải quyết theo policy và có audit.

Không chỉ so tổng số record. Dùng ID, version, sequence và checksum theo partition/range để tìm bản ghi thiếu, trùng hoặc khác nội dung.

## 11. Đo lường và bằng chứng

### 11.1. Metric cụm và quorum

Theo dõi:

- Số node thành viên và node healthy.
- Leader identity, term/epoch hoặc generation.
- Quorum availability và số phiếu hợp lệ.
- Election count và election duration.
- Commit latency và write rejection.
- Số request bị từ chối do không đủ quorum.
- Membership change và reconfiguration events.

### 11.2. Metric replication

Theo dõi:

- Replication lag theo thời gian và log position.
- Log sent/received/applied position.
- Số transaction/event pending.
- Snapshot/rebuild duration.
- Catch-up throughput.
- Conflict và read repair count.
- Replica bị loại khỏi read pool hoặc write quorum.

### 11.3. Metric dịch vụ

Đồng thời thu thập:

- Request success rate và error rate.
- p50/p95/p99 latency.
- Throughput và in-flight requests.
- Timeout, retry và circuit breaker state.
- Queue depth và backlog age.
- SLI/SLO trong lúc partition và sau recovery.
- Thời gian từ fault đến service recovery.

Gắn experiment ID, node ID, region, transaction ID và timestamp để liên kết fault với metric. Không đưa transaction ID hoặc request ID có cardinality cao vào nhãn metric; dùng log hoặc trace.

### 11.4. RTO và RPO

RTO cần đo đến khi dịch vụ đạt tiêu chí phục vụ đã định, không chỉ đến khi leader mới được bầu. RPO cần đối chiếu các transaction đã được xác nhận trước sự cố với dữ liệu sau recovery.

Ghi riêng:

- Thời điểm fault bắt đầu.
- Thời điểm phát hiện.
- Thời điểm mất/khôi phục quorum.
- Thời điểm leader mới sẵn sàng.
- Thời điểm routing/read-write path hoạt động.
- Thời điểm SLI đạt ngưỡng.
- Transaction cuối cùng đã xác nhận còn tồn tại.
- Transaction đã xác nhận nhưng không còn sau recovery.
- Thời gian replica catch-up và reconciliation.

## 12. Ví dụ: cụm ba replica

Giả sử một datastore có ba replica A, B và C. Thiết kế yêu cầu hai thành viên xác nhận quyết định ghi. A đang là leader; B và C là follower.

Trong điều kiện bình thường:

- Client gửi ghi đến A.
- A replicate log đến B và C.
- Theo commit policy, ghi được xác nhận sau khi đạt điều kiện quorum.
- Client đọc từ primary hoặc replica theo consistency policy.

Khi C bị dừng:

- A và B vẫn có thể tạo majority trong nhóm ba thành viên nếu membership và consensus state hợp lệ.
- Ghi có thể tiếp tục theo commit policy.
- Cần đo lag và xác minh C không được xem là ready khi quay lại.

Khi mạng chia A khỏi B và C:

- A chỉ có một thành viên trong phía của mình nên không đạt majority hai.
- B và C có thể đạt majority và bầu leader mới nếu giao thức cho phép.
- A phải bị ngăn commit ghi mới.
- Khi A kết nối lại, A phải theo leader hiện tại và đồng bộ log trước khi tham gia.

Giả sử một transaction được client xác nhận trước partition. Sau recovery, transaction đó phải còn theo durability contract. Một transaction timeout ngay lúc partition có thể ở trạng thái chưa xác định; cần tra cứu theo transaction ID thay vì mặc định nó đã thất bại.

Ví dụ này minh họa majority consensus trong nhóm ba thành viên. Một datastore dùng read/write quorum hoặc multi-leader có thể phản ứng khác; cần thay kịch bản bằng quy tắc cụ thể của hệ thống đang kiểm thử.

## 13. Các lỗi kiểm thử thường gặp

- **Đồng nhất replica online với replica nhất quán:** node có thể chạy nhưng dữ liệu vẫn cũ.
- **Dùng một công thức quorum cho mọi kiến trúc:** read/write quorum và consensus quorum có semantics khác nhau.
- **Chỉ đo replication lag trung bình:** transaction đã xác nhận ở đuôi log có thể bị mất.
- **Coi acknowledgment là durability:** chưa biết commit point hoặc số replica xác nhận.
- **Không thử mất quorum:** chưa phát hiện split-brain hoặc hành vi fail-open.
- **Không kiểm tra node cũ:** node quay lại có thể ghi bằng quyền hoặc epoch cũ.
- **Đưa replica vào read pool quá sớm:** client nhận stale data ngoài hợp đồng.
- **Không thử membership change:** cấu hình quorum chuyển đổi có thể tạo khoảng nguy hiểm.
- **Chỉ kiểm tra node crash:** bỏ qua network partition bất đối xứng.
- **Không kiểm tra concurrent write:** conflict có thể làm mất cập nhật nghiệp vụ.
- **Không đối soát transaction:** dashboard xanh nhưng ghi đã xác nhận bị thiếu.
- **Không kiểm tra catch-up:** replica có thể mãi không theo kịp hoặc gây tải quá mức khi rejoin.

## 14. Checklist cho báo cáo kiểm thử

| Nhóm | Câu hỏi xác minh |
|---|---|
| Topology | Leader-follower, multi-leader hay leaderless; replica factor và failure domain là gì? |
| Quorum | Quorum dùng cho consensus, commit hay read/write; điều kiện chính xác là gì? |
| Replication | Sync, async hay semi-sync; acknowledgment có nghĩa gì? |
| Consistency | Read/write consistency và read-your-writes được cam kết ra sao? |
| Baseline | Membership, leader, lag, log position, SLI và latency đã được ghi chưa? |
| Fault | Đã thử node loss, partition, delay, loss, quorum loss và failover chưa? |
| Safety | Có split-brain, lost acknowledged write, duplicate hoặc stale overwrite không? |
| Liveness | Quorum, leader, read/write và catch-up phục hồi trong giới hạn không? |
| Data | Transaction ID, version, sequence và invariant đã được đối soát chưa? |
| RTO/RPO | Đo theo service recovery và giao dịch đã xác nhận chưa? |
| Observability | Election, quorum, lag, commit, retry và fault experiment có liên kết được không? |
| Rejoin | Replica có catch-up trước khi nhận traffic hoặc quyền ghi không? |

## 15. Mẫu kết luận

**Mô hình:** [leader-follower, multi-leader, leaderless hoặc consensus; replica factor và failure domain].

**Quorum:** [ý nghĩa quorum, số thành viên cần thiết, điều kiện read/write/commit và hành vi khi mất quorum].

**Replication:** [sync/async/semi-sync, acknowledgment semantics, lag và catch-up].

**Fault:** [node loss, partition, latency, packet loss, replica delay hoặc membership change].

**Safety:** [leader uniqueness, fencing, acknowledged writes, conflict, duplicate và stale read].

**Liveness:** [quorum recovery, election, read/write availability, replica rejoin và backlog].

**RTO/RPO:** [mốc đo, kết quả thực tế, transaction đã xác nhận và dữ liệu còn thiếu].

**Bằng chứng:** [metric, log, trace, node/region ID, transaction ID, log position và đối soát].

**Giới hạn và kết luận:** [điều đã chứng minh, trường hợp chưa thử, giả định và hành động tiếp theo].

## 16. Ghi nhớ

Replication tạo và duy trì bản sao; quorum xác định điều kiện để một quyết định hoặc thao tác được chấp nhận. Cần hiểu hệ thống đang dùng leader-follower, multi-leader, leaderless hay consensus trước khi chọn công thức hoặc tiêu chí kiểm thử. Synchronous và asynchronous replication có semantics acknowledgment, latency và RPO khác nhau.

Kiểm thử phải tạo lỗi node và network partition, xác minh quorum, leader, fencing, replication lag, stale read, failover và rejoin. Bằng chứng cần kết hợp metric cụm, log position, request/transaction đã xác nhận và đối soát dữ liệu nghiệp vụ. Một replica online hoặc dashboard xanh không chứng minh dữ liệu đã hội tụ; một quorum đạt được cũng không tự bảo đảm mọi ghi đều bền vững nếu commit policy chưa được xác minh. Chỉ khi safety, liveness, consistency và RTO/RPO đều được kiểm chứng theo mô hình thực tế, kết quả mới phản ánh độ tin cậy của hệ thống phân tán.
