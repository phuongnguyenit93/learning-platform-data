# Mô hình active-passive hoặc active-active cần kiểm chứng

Failover là quá trình chuyển dịch vụ sang thành phần dự phòng khi thành phần đang phục vụ gặp sự cố hoặc không còn đáp ứng tiêu chí. Hai mô hình phổ biến là active-passive và active-active. Cả hai đều nhằm duy trì dịch vụ khi có lỗi, nhưng cách phân phối traffic, quản lý trạng thái, đồng bộ dữ liệu và xử lý node cũ khác nhau. Vì vậy, kiểm thử không thể chỉ xác nhận rằng một node dự phòng đã được bật. Cần chứng minh đúng vai trò được chuyển, dữ liệu vẫn hợp lệ, không có hai bên cùng ghi ngoài ý muốn và dịch vụ đạt lại mục tiêu phục hồi.

Trong kiểm thử độ tin cậy, một mô hình failover phải được đánh giá bằng các bằng chứng đo được: điều kiện kích hoạt, thời gian phát hiện, thời gian chuyển traffic, RTO, RPO, SLI/SLO trong sự cố, tính nhất quán dữ liệu và khả năng quay về trạng thái vận hành bình thường. Bài học này trình bày những điểm cần kiểm chứng ở hai mô hình, các lỗi thường gặp và cách xây dựng kịch bản thử nghiệm.

## 1. Hai mô hình failover hoạt động như thế nào?

### 1.1. Active-passive

Trong mô hình active-passive, một thành phần hoặc một nhóm thành phần active xử lý traffic chính. Thành phần passive được duy trì ở trạng thái chờ, đồng bộ dữ liệu hoặc cấu hình ở mức cần thiết, và chỉ nhận vai trò phục vụ khi hệ thống quyết định chuyển đổi.

Luồng cơ bản: Client → Traffic router → Active node → Data store. Passive node nhận dữ liệu replicate hoặc trạng thái standby. Khi active lỗi, router chỉ chuyển traffic sau khi passive được promote và có quyền phục vụ.

Passive node có thể ở một trong ba mức:

- **Hot standby:** tiến trình đã chạy, dữ liệu được cập nhật gần thời gian thực và có thể nhận traffic nhanh.
- **Warm standby:** một phần dịch vụ đã sẵn sàng nhưng cần thêm thời gian để khởi động, nạp cache hoặc bắt kịp dữ liệu.
- **Cold standby:** tài nguyên hoặc tiến trình chỉ được khởi tạo khi có sự cố, thường có thời gian phục hồi dài hơn.

Các biến thể này có chi phí và RTO khác nhau. Hot standby thường rút ngắn thời gian chuyển đổi nhưng cần tài nguyên liên tục và cơ chế đồng bộ đáng tin cậy. Cold standby tiết kiệm tài nguyên hơn nhưng thời gian khởi động và khôi phục có thể dài.

Những điều phải xác minh:

- Tại một thời điểm chỉ có đúng chủ thể được phép ghi hoặc điều phối giao dịch.
- Passive node có dữ liệu và cấu hình đủ mới để nhận vai trò.
- Cơ chế phát hiện lỗi không chuyển đổi chỉ vì một tín hiệu chập chờn.
- Traffic router hoặc cơ chế discovery cập nhật đích đến trong thời gian cho phép.
- Node cũ bị ngăn ghi sau khi mất quyền active.
- Khi failback, dữ liệu và vai trò được đồng bộ trước khi chuyển traffic trở lại.

### 1.2. Active-active

Trong mô hình active-active, nhiều node hoặc vùng cùng xử lý traffic. Router phân phối request giữa các thành phần đang hoạt động; khi một thành phần gặp sự cố, phần còn lại tiếp tục phục vụ và nhận thêm tải.

Luồng cơ bản: Client → Load balancer → Active node A và Active node B → Shared hoặc replicated data. Khi A lỗi, router loại A và phân phối request sang B cùng các node còn khỏe.

Active-active có thể tăng năng lực phục vụ và giảm phụ thuộc vào một node duy nhất, nhưng đòi hỏi giải quyết các vấn đề đồng thời:

- Hai node có thể cập nhật cùng một bản ghi hoặc cùng một đối tượng nghiệp vụ.
- Request retry có thể đến node khác với request ban đầu.
- Dữ liệu được replicate bất đồng bộ có thể tạm thời khác nhau giữa các vùng.
- Một node mất kết nối với phần còn lại có thể vẫn nghĩ mình đang hoạt động.
- Khi một node mất, tải dồn sang node còn lại có thể vượt năng lực dự phòng.

Những điều phải xác minh:

- Mọi node đều có thể phục vụ đúng theo hợp đồng nhất quán của hệ thống.
- Quy tắc phân phối traffic và loại bỏ node lỗi hoạt động đúng.
- Concurrent write được giải quyết theo chính sách rõ ràng.
- Retry và request lặp không tạo tác dụng phụ trùng.
- Hệ thống xử lý đúng tình huống network partition hoặc mất liên lạc giữa các node.
- Năng lực còn lại đủ chịu tải sau khi một node hoặc một vùng ngừng phục vụ.

### 1.3. So sánh phạm vi kiểm chứng

| Khía cạnh | Active-passive | Active-active |
|---|---|---|
| Phân phối traffic bình thường | Chủ yếu đến active | Chia giữa nhiều node |
| Vai trò dự phòng | Passive chờ nhận vai trò | Các node còn lại tiếp tục phục vụ |
| Chuyển đổi vai trò | Phát hiện lỗi, cấp quyền active và chuyển traffic | Loại node lỗi, phân phối lại traffic và xử lý trạng thái đang dang dở |
| Đồng bộ dữ liệu | Passive phải bắt kịp mức cần thiết trước khi nhận vai trò | Các node xử lý trạng thái đồng thời và chịu độ trễ replication |
| Rủi ro nổi bật | Active cũ và passive mới cùng ghi; passive không đủ mới | Split-brain, conflict, tải dồn và dữ liệu khác nhau |
| Kiểm tra năng lực | Passive có đủ tài nguyên khi nhận toàn bộ tải không? | Các node còn lại có chịu được tải sau khi mất một phần cụm không? |
| Failback | Đồng bộ node cũ rồi chuyển vai trò có kiểm soát | Đưa node trở lại cụm mà không gây rebalance hoặc conflict ngoài dự kiến |
| Bằng chứng quan trọng | Quyền ghi duy nhất, replication lag, thời gian chuyển vai trò | Nhất quán, conflict resolution, quorum, capacity và phân phối traffic |

Không có mô hình nào tự động bảo đảm độ tin cậy cao hơn trong mọi kiến trúc. Lựa chọn phù hợp phụ thuộc vào yêu cầu latency, tính nhất quán, khả năng chịu tải, địa lý, chi phí và mức phức tạp vận hành. Kiểm thử phải bám theo thiết kế thực tế và cam kết dịch vụ.

## 2. Những thành phần của cơ chế failover cần kiểm chứng

### 2.1. Health check và failure detection

Health check có thể kiểm tra:

- **Liveness:** tiến trình còn sống và có thể tiếp tục chạy không?
- **Readiness:** tiến trình đã sẵn sàng nhận traffic chưa?
- **Dependency health:** các dependency thiết yếu có đáp ứng không?
- **End-to-end health:** một thao tác đại diện có thể hoàn thành từ đầu đến cuối không?

Một tiến trình còn sống chưa chắc phục vụ được request. Ngược lại, một dependency phụ bị lỗi không nhất thiết phải làm toàn bộ instance bị loại khỏi traffic. Cần phân biệt lỗi cục bộ, lỗi phụ thuộc và lỗi khiến dịch vụ thực sự không thể đáp ứng.

Kiểm thử cần xác minh probe có phát hiện đúng tình huống lỗi, timeout và số lần thất bại có phù hợp, một đợt latency ngắn có làm node bị loại quá sớm, probe có tạo tải đáng kể, và node chỉ được đưa lại vào traffic sau khi readiness đạt tiêu chí.

### 2.2. Failure detector, quorum và quyền quyết định

Trong cụm phân tán, một node không nhận được phản hồi từ node khác không thể luôn biết node kia đã chết hay chỉ bị mất kết nối. Failure detector thường dựa trên heartbeat, timeout, ngưỡng và các tín hiệu khác. Timeout quá ngắn có thể tạo failover giả; timeout quá dài làm kéo dài gián đoạn.

Một số kiến trúc dùng quorum hoặc consensus để quyết định vai trò và bảo đảm chỉ một nhóm có quyền ghi. Quorum là điều kiện về số phiếu hoặc thành viên cần thiết để đưa ra quyết định. Điều cần kiểm chứng gồm:

- Cụm vẫn đạt quorum trong các tình huống mất node được hỗ trợ.
- Một phân vùng mạng không đủ quorum không tiếp tục ghi nếu thiết kế yêu cầu dừng ghi để bảo vệ nhất quán.
- Quyết định bầu leader có tính duy nhất theo term/epoch hoặc cơ chế tương đương.
- Thành viên vừa khởi động lại không dùng trạng thái vai trò cũ.
- Khôi phục quorum không làm phát sinh hai leader hoặc replay sai thứ tự.

Quorum không đồng nghĩa với mọi loại dữ liệu đã được replicate bền vững. Cần hiểu chính sách commit và replication của hệ thống dữ liệu riêng.

### 2.3. Fencing và ngăn node cũ tiếp tục ghi

Một rủi ro quan trọng là node cũ bị coi là lỗi bởi cụm điều phối nhưng vẫn có thể truy cập storage hoặc dependency. Nếu node mới đã nhận vai trò active mà node cũ vẫn ghi, hai bên có thể tạo split-brain.

Fencing là cơ chế ngăn một chủ thể đã mất quyền tiếp tục tác động lên tài nguyên dùng chung. Cách triển khai có thể dùng lease, fencing token tăng dần, epoch, khóa phân tán hoặc quyền truy cập được kiểm soát ở storage. Cần xác minh nơi nhận ghi thực sự từ chối token cũ; chỉ cập nhật trạng thái trong control plane là chưa đủ nếu data plane vẫn chấp nhận ghi.

Ví dụ, node A giữ epoch 41. Khi chuyển vai trò, node B nhận epoch 42. Storage hoặc lớp ghi chỉ chấp nhận thao tác với epoch hiện hành; mọi thao tác đến muộn từ A với epoch 41 bị từ chối. Cần kiểm tra cả trường hợp A mất liên lạc, sau đó hoạt động trở lại và cố ghi bằng thông tin quyền cũ.

### 2.4. Replication và độ trễ dữ liệu

Replication có thể đồng bộ hoặc bất đồng bộ. Với replication đồng bộ, thao tác ghi có thể phải chờ nhiều bản sao xác nhận, làm tăng latency nhưng giảm nguy cơ mất dữ liệu đã xác nhận theo chính sách. Với replication bất đồng bộ, thao tác ghi có thể hoàn tất trước khi bản sao nhận dữ liệu; failover quá sớm có thể làm mất các ghi gần nhất.

Các chỉ số cần theo dõi:

- Replication lag theo thời gian và theo số bản ghi/byte.
- Vị trí log đã gửi, đã nhận và đã áp dụng.
- Số transaction đang chờ replicate.
- Tỷ lệ conflict hoặc retry khi đồng bộ.
- Thời gian bắt kịp sau khi node trở lại.
- Điểm dữ liệu mới nhất được xác nhận và có thể khôi phục.

Replication lag bằng 0 tại một thời điểm không chứng minh mọi giao dịch đều an toàn qua mọi sự cố. Cần xác định rõ acknowledgment của client có nghĩa là dữ liệu đã được ghi ở đâu và có bao nhiêu bản sao cần xác nhận.

### 2.5. Routing, service discovery và connection draining

Sau khi phát hiện lỗi, traffic phải được chuyển đến node còn phục vụ được. Cần kiểm tra:

- Load balancer, DNS, service discovery hoặc client-side routing cập nhật endpoint đúng lúc.
- Connection pool cũ được đóng hoặc tái kết nối phù hợp.
- Request đang chạy được hoàn tất, retry hoặc trả lỗi theo chính sách.
- Node mới không nhận traffic trước khi sẵn sàng.
- Cache DNS, keep-alive và connection reuse không giữ traffic trên node đã bị loại.
- Connection draining có giới hạn thời gian và không làm mất dữ liệu đang ghi.

Không chỉ đo thời gian control plane cập nhật. Cần đo từ góc nhìn client: request nào còn đi đến node cũ, request nào thành công ở node mới và thời gian đến khi tỷ lệ lỗi trở lại ngưỡng.

## 3. Những bất biến phải xác định trước khi thử failover

Trước khi tạo sự cố, hãy viết rõ những điều hệ thống phải giữ được. Ví dụ:

- Chỉ một leader hoặc một chủ thể có quyền ghi cho mỗi shard/tài nguyên tại một thời điểm, nếu kiến trúc yêu cầu single-writer.
- Không có request đã được xác nhận thành công bị mất vượt quá RPO.
- Không có giao dịch hoặc tác dụng phụ bị thực hiện trùng do retry hoặc chuyển node.
- Mọi node phục vụ đều tuân thủ cùng quy tắc xác thực, phân quyền và validation.
- Dữ liệu sau failover thỏa các ràng buộc và có thể đối soát.
- Traffic chỉ được gửi đến node đã đạt readiness.
- Sau failback, node trở lại không ghi đè dữ liệu mới hơn hoặc tái phát event cũ sai cách.
- Dịch vụ đạt lại SLI/SLO trong giới hạn phục hồi đã định.

Nên tách:

- **Safety:** không xảy ra split-brain, ghi trùng, mất dữ liệu vượt cam kết hoặc trạng thái không hợp lệ.
- **Liveness:** hệ thống phát hiện lỗi, chuyển traffic, xử lý backlog và phục vụ trở lại trong thời gian cho phép.

Một mô hình có thể ưu tiên safety bằng cách ngừng ghi khi không chắc chắn về quyền sở hữu. Hành vi đó có thể đúng theo thiết kế, nhưng phải được phản ánh trong SLI và RTO. Ngược lại, tiếp tục nhận ghi ở cả hai phía để giữ availability có thể làm tăng rủi ro conflict. Kiểm thử phải đánh giá theo hợp đồng nhất quán đã công bố.

## 4. Kịch bản kiểm thử cho active-passive

### 4.1. Kiểm tra standby sẵn sàng

Trước khi tạo sự cố, xác minh passive node:

- Đã khởi động và đạt trạng thái standby theo thiết kế.
- Có phiên bản ứng dụng, schema, secret và cấu hình tương thích.
- Đã nhận dữ liệu đến vị trí cần thiết; replication lag nằm trong ngưỡng.
- Có đủ CPU, memory, connection và dung lượng để nhận tải dự kiến.
- Không nhận traffic nghiệp vụ nếu thiết kế yêu cầu standby không phục vụ.
- Có health signal độc lập để biết node còn đủ khả năng nhận vai trò.

Một passive node chạy lâu nhưng không được cập nhật hoặc không được kiểm tra có thể trở thành một bản sao lỗi thời. Hãy đưa vào kịch bản kiểm tra readiness định kỳ và xác minh khả năng thực sự tiếp nhận traffic.

### 4.2. Chuyển đổi khi active bị dừng

Kịch bản cơ bản:

1. Tạo tải đại diện và ghi lại request ID cùng trạng thái dữ liệu ban đầu.
2. Xác nhận active đang phục vụ, passive ở trạng thái standby và replication lag đã được ghi nhận.
3. Dừng active theo một kiểu fault đã chọn, ví dụ dừng tiến trình hoặc cô lập mạng.
4. Ghi thời điểm phát hiện lỗi, quyết định failover, cấp quyền active và thời điểm routing đổi.
5. Xác nhận passive đạt readiness và nhận traffic.
6. Theo dõi tỷ lệ thành công, p95/p99, throughput, retry và queue trong toàn bộ quá trình.
7. Đối soát các giao dịch đã xác nhận ngay trước sự cố và các giao dịch đang dang dở.
8. Kiểm tra active cũ không thể tiếp tục ghi khi được khởi động lại hoặc kết nối lại.

Không gộp mọi mốc thành một con số failover duration. Nên ghi riêng thời gian phát hiện, thời gian quyết định, thời gian promote, thời gian cập nhật routing và thời gian dịch vụ đạt lại tiêu chí. Cách phân rã này giúp xác định phần nào đang tiêu tốn RTO.

### 4.3. Kiểm tra failback

Failback là quá trình đưa dịch vụ trở lại topology hoặc node ưu tiên sau khi sự cố đã được xử lý. Failback có thể tạo rủi ro nếu node cũ chưa bắt kịp dữ liệu hoặc vẫn giữ trạng thái quyền cũ.

Trước khi chuyển traffic:

- Đồng bộ dữ liệu từ node đang active sang node chuẩn bị nhận lại vai trò.
- Xác minh replication lag và tính toàn vẹn dữ liệu.
- Khởi động hoặc kiểm tra node cũ ở trạng thái không có quyền ghi.
- Thực hiện chuyển vai trò có kiểm soát và fencing chủ thể cũ.
- Chuyển traffic theo từng bước nếu kiến trúc hỗ trợ.
- Theo dõi SLI, queue và replication trong quá trình chuyển.
- Đối soát dữ liệu sau failback và kiểm tra không có event bị phát lại ngoài ý muốn.

Không nên failback chỉ vì node cũ đã online. Node phải bắt kịp trạng thái, đạt readiness và có quyền hợp lệ theo cơ chế điều phối.

## 5. Kịch bản kiểm thử cho active-active

### 5.1. Phân phối tải và năng lực khi mất node

Trong trạng thái bình thường, ghi lại tỷ lệ request và tài nguyên trên từng node. Tạo tải đại diện, bao gồm các route hoặc loại request có chi phí khác nhau. Sau đó loại một node khỏi traffic và xác minh:

- Load balancer không tiếp tục gửi request mới đến node lỗi.
- Các node còn lại nhận traffic theo chính sách phân phối.
- Không có node nào vượt ngưỡng tài nguyên hoặc gây cascade failure.
- p95/p99 và error rate vẫn nằm trong mục tiêu hoặc được phục hồi trong giới hạn.
- Khi node trở lại, rebalance không tạo spike quá mức.

Không chỉ kiểm tra node còn lại có nhận traffic. Hãy tính capacity dự phòng. Nếu mỗi node hoạt động ở 70% CPU khi cả hai cùng phục vụ, một node còn lại có thể không đủ năng lực khi nhận toàn bộ tải. Kiểm thử nên chạy ở tải bình thường, đỉnh và mức dự kiến sau mất một thành phần.

### 5.2. Concurrent write và conflict

Active-active thường cho phép nhiều node xử lý ghi. Cần xác định quy tắc khi hai node cùng cập nhật một thực thể:

- Single-writer theo key hoặc shard.
- Optimistic concurrency bằng version/ETag.
- Pessimistic lock hoặc transaction ở storage.
- Conflict-free data type hoặc quy tắc merge có định nghĩa.
- Last-write-wins dựa trên timestamp, nếu nghiệp vụ chấp nhận và đồng hồ được kiểm soát.

Không có một chiến lược conflict phù hợp với mọi dữ liệu. Last-write-wins có thể chấp nhận cho một số trạng thái hiển thị, nhưng có thể làm mất một khoản cộng/trừ nếu áp dụng trực tiếp lên số dư. Với nghiệp vụ tài chính hoặc tồn kho, cần mô hình hóa phép cập nhật bằng transaction, event hoặc thao tác có tính cộng dồn và kiểm tra bất biến.

Kịch bản cần tạo cập nhật đồng thời cho cùng một business key từ nhiều node, sau đó kiểm tra version, thứ tự, số lần áp dụng và kết quả cuối. Cần có cả trường hợp một request retry ở node khác sau timeout.

### 5.3. Network partition và split-brain

Network partition là tình huống các node hoặc vùng không thể liên lạc với nhau, dù mỗi phía có thể vẫn chạy. Một phía có thể coi phía kia đã chết; nếu cả hai tiếp tục nhận ghi mà không có cơ chế phân quyền, dữ liệu có thể phân nhánh.

Kịch bản cần xác minh:

- Phía có quorum tiếp tục theo đúng thiết kế.
- Phía không có quyền ghi bị ngăn tạo thay đổi không thể hợp nhất.
- Fencing token hoặc epoch ngăn node cũ ghi sau khi quyền đã chuyển.
- Khi mạng phục hồi, dữ liệu được reconcile theo quy tắc đã định.
- Không có event hoặc tác dụng phụ bị áp dụng hai lần trong quá trình hợp nhất.

Nếu kiến trúc chấp nhận ghi ở cả hai phía khi partition, phải có quy tắc conflict resolution được định nghĩa rõ và kiểm thử bằng dữ liệu nghiệp vụ đại diện. Không thể chỉ kiểm tra rằng hai node cuối cùng đều online.

### 5.4. Rolling restart và node quay trở lại

Kiểm tra từng node rời cụm và quay lại trong khi các node khác vẫn phục vụ. Xác minh readiness, phiên bản schema, replication catch-up, rebalance, cache warm-up và connection pool. Một node cũ không nên nhận traffic hoặc ghi dữ liệu trước khi bắt kịp và đạt điều kiện tham gia cụm.

## 6. Kiểm chứng dữ liệu và replication

### 6.1. Phân biệt RPO với replication lag

RPO là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn thành khoảng thời gian. Replication lag là độ trễ của bản sao so với nguồn. Hai đại lượng có liên quan nhưng không đồng nhất.

Một hệ thống có replication lag 3 giây không nhất thiết mất đúng 3 giây dữ liệu khi failover; kết quả còn phụ thuộc acknowledgment, commit point, vị trí log, transaction đang mở và cách promote. Ngược lại, replication lag bằng 0 tại một lần đo không chứng minh không có ghi bị mất trong một tình huống partition khác.

Để kiểm chứng RPO:

1. Tạo các giao dịch có ID và timestamp duy nhất.
2. Ghi nhận giao dịch nào đã được client nhận xác nhận thành công.
3. Tạo sự cố tại thời điểm có kiểm soát.
4. Promote hoặc chuyển sang node còn lại theo quy trình thực tế.
5. Truy vấn nguồn dữ liệu có thẩm quyền sau recovery.
6. So sánh các giao dịch đã xác nhận với các giao dịch còn tồn tại.
7. Ghi nhận khoảng dữ liệu bị mất, giao dịch chưa xác định và cách xử lý.

Không suy ra RPO chỉ từ dashboard replication. Cần đối soát business transaction.

### 6.2. Kiểm tra tính nhất quán

Chọn các bất biến phù hợp với domain:

- Không có bản ghi tham chiếu đến đối tượng không tồn tại.
- Tổng số lượng hoặc số dư được bảo toàn theo quy tắc nghiệp vụ.
- Một business key không tạo nhiều thực thể ngoài ý muốn.
- Version không lùi hoặc bị ghi đè bởi dữ liệu cũ.
- Event đã áp dụng không bị áp dụng lần hai.
- Read-after-write đáp ứng mức nhất quán đã cam kết.
- Dữ liệu cuối cùng hội tụ trong khoảng thời gian cho phép nếu hệ thống dùng eventual consistency.

Với eventual consistency, không yêu cầu mọi replica giống nhau ngay lập tức. Cần định nghĩa thời gian hội tụ tối đa, cách đọc dữ liệu trong thời gian chưa hội tụ và hành vi khi có ghi mới. Kiểm thử phải xác nhận hệ thống hội tụ đúng và không làm mất cập nhật hợp lệ.

### 6.3. Kiểm tra dữ liệu đang dang dở

Khi failover xảy ra, một số request có thể đã được nhận nhưng chưa trả kết quả. Phân loại request chưa bắt đầu ghi, request đang trong transaction, request đã commit nhưng response chưa đến client, request đã trả thành công và message đã publish nhưng consumer chưa xác nhận.

Mỗi nhóm cần quy tắc retry/replay khác nhau. Dùng request ID, idempotency key, transaction ID và event ID để đối soát. Một lần retry không được tạo tác dụng phụ thứ hai nếu thao tác ban đầu đã commit.

## 7. Đo RTO, SLI và SLO trong quá trình failover

### 7.1. Phân rã RTO thành các mốc

RTO là mục tiêu thời gian khôi phục dịch vụ sau gián đoạn. Để đo có ý nghĩa, cần xác định rõ mốc bắt đầu và mốc kết thúc:

| Mốc | Ý nghĩa |
|---|---|
| t0 | Sự cố bắt đầu theo định nghĩa của kịch bản |
| t1 | Hệ thống phát hiện hoặc health check báo lỗi |
| t2 | Bộ điều phối quyết định chuyển đổi |
| t3 | Node/region mới được cấp vai trò hoặc sẵn sàng |
| t4 | Routing bắt đầu gửi traffic đến đích mới |
| t5 | Dịch vụ đạt lại tiêu chí phục vụ đã định |

Thời gian phát hiện là t1 - t0; thời gian quyết định là t2 - t1; thời gian promote là t3 - t2; thời gian cập nhật routing là t4 - t3; thời gian ổn định dịch vụ là t5 - t4. RTO nên được đo đến t5, không chỉ đến lúc tiến trình mới khởi động hoặc endpoint bắt đầu trả HTTP 200.

Tiêu chí t5 có thể yêu cầu tỷ lệ request thành công, latency, throughput, queue và kiểm tra dữ liệu đạt ngưỡng trong một cửa sổ ổn định. Cần xác định cửa sổ đó trước khi thử.

### 7.2. SLI/SLO trong lúc chuyển đổi

Theo dõi tỷ lệ request thành công theo thời gian, p50/p95/p99 latency, throughput, số request đang xử lý, timeout, retry, lỗi theo loại, queue depth, thời gian backlog được xử lý hết, replication lag, trạng thái dữ liệu, số node sẵn sàng và mức sử dụng tài nguyên.

Một kết quả failover có thể đạt RTO nhưng vẫn làm SLO bị ảnh hưởng đáng kể nếu tỷ lệ lỗi cao trong lúc chuyển. Cần báo cáo cả thời gian phục hồi và tổng tác động đến SLI/error budget trong cửa sổ đo.

### 7.3. Đo RPO bằng dữ liệu đã xác nhận

RPO cần dựa trên các giao dịch được xác nhận trước sự cố và trạng thái dữ liệu sau khi phục hồi. Ghi rõ thời điểm của giao dịch được xác nhận gần nhất còn tồn tại; giao dịch đã xác nhận nhưng không còn; giao dịch chưa được xác nhận nhưng có thể đã commit; giao dịch được replay hoặc xử lý lại; và kết quả reconciliation.

Phân biệt dữ liệu đã được client xác nhận với dữ liệu chỉ mới được ứng dụng gửi xuống storage. Đây là điểm quan trọng để đánh giá cam kết durability.

## 8. Failover không kết thúc khi traffic đã chuyển

Sau chuyển đổi, hệ thống còn có thể phải xử lý backlog, retry, đồng bộ replica, làm nóng cache và khôi phục các tác vụ nền. Một node mới nhận traffic nhưng chưa có đủ dữ liệu hoặc connection có thể phục vụ chậm và tạo lỗi tiếp theo.

Các kiểm tra sau failover:

- Queue và backlog có giảm về mức bình thường không?
- Retry có dừng tăng và không tạo retry storm không?
- Replica có bắt kịp và dữ liệu có hội tụ không?
- Cache được làm nóng có gây stampede hoặc tải đột biến không?
- Tác vụ nền có tiếp tục từ checkpoint đúng không?
- Node lỗi khi quay lại có được đồng bộ trước khi tham gia không?
- Cảnh báo và dashboard có phản ánh đúng topology mới không?
- Failback có được thực hiện theo quy trình riêng và có thể rollback không?

Nên phân biệt **service recovery** với **system stabilization**. Service recovery là khi dịch vụ đạt tiêu chí phục vụ; stabilization là khi backlog, replication, tài nguyên và các tác vụ liên quan cũng trở về phạm vi vận hành dự kiến. Tùy SLO và kiến trúc, hai mốc có thể khác nhau và đều cần được báo cáo.

## 9. Ví dụ: dịch vụ đơn hàng có hai vùng hoạt động

Giả sử một hệ thống đơn hàng triển khai hai vùng. Ở mô hình active-passive, vùng A nhận traffic, vùng B giữ bản sao dữ liệu và chờ promote. Ở mô hình active-active, cả A và B cùng nhận traffic, dữ liệu được replicate theo chính sách bất đồng bộ và request có thể được định tuyến đến cả hai vùng.

Kịch bản kiểm thử chung:

1. Tạo tải đọc/ghi đại diện, gắn ID duy nhất cho mỗi đơn hàng và thanh toán.
2. Ghi baseline SLI, throughput, tài nguyên, replication lag và trạng thái node.
3. Tạo lỗi mất kết nối giữa một vùng với các thành phần còn lại.
4. Theo dõi health check, quorum, fencing và routing.
5. Xác nhận request mới được xử lý theo mô hình đã thiết kế.
6. Gửi lại các request có timeout bằng cùng idempotency key.
7. Khôi phục kết nối, kiểm tra replication catch-up và reconciliation.
8. Đối soát đơn hàng, thanh toán, event và trạng thái consumer.

Với active-passive, kiểm tra vùng B chỉ được promote khi có quyền hợp lệ và vùng A không thể tiếp tục ghi. Đo replication lag tại thời điểm promote, số giao dịch đã xác nhận còn tồn tại và thời gian đến khi dịch vụ đạt SLI mục tiêu. Khi A quay lại, A phải bắt kịp B trước khi có thể nhận vai trò hoặc traffic.

Với active-active, kiểm tra mỗi vùng có thể phục vụ tải khi vùng kia mất. Nếu cả hai cùng ghi một đơn hàng hoặc cùng cập nhật tồn kho, xác minh quy tắc conflict và bất biến nghiệp vụ. Trong partition, phía không có quyền ghi phải tuân thủ chính sách consistency; nếu hệ thống cho phép ghi ở cả hai phía, phải kiểm tra merge/reconciliation và tác dụng phụ.

Giả sử mục tiêu RTO là 120 giây và RPO là 30 giây. Nếu traffic chuyển sau 70 giây nhưng p99 và tỷ lệ thành công chỉ trở lại ngưỡng sau 150 giây, RTO không đạt theo tiêu chí phục vụ. Nếu hệ thống đạt SLI sau 90 giây nhưng một giao dịch đã được xác nhận bị mất, RTO đạt còn RPO hoặc safety invariant không đạt. Hai kết quả phải được báo cáo riêng.

## 10. Các lỗi thiết kế và kiểm thử thường gặp

- **Chỉ kiểm tra process còn sống:** tiến trình có thể sống nhưng không nhận traffic hoặc không truy cập được dữ liệu.
- **Chỉ kiểm tra routing đổi đích:** không xác minh node mới có dữ liệu và quyền ghi hợp lệ.
- **Không thử node cũ quay lại:** node cũ có thể ghi bằng state hoặc lease cũ.
- **Không thử network partition:** kiểm thử dừng process không phát hiện split-brain.
- **Không đo tải sau mất node:** hệ thống có thể failover đúng nhưng node còn lại quá tải.
- **Chỉ nhìn replication lag trung bình:** mất dữ liệu ở thời điểm sự cố có thể bị che bởi số đo tổng hợp.
- **Không retry request đang dang dở:** giao dịch đã commit nhưng response mất có thể tạo tác dụng phụ trùng.
- **Không kiểm tra failback:** chuyển về topology ban đầu có thể ghi đè dữ liệu mới hoặc gây gián đoạn lần hai.
- **Không phân biệt RTO với thời gian khởi động:** endpoint trả lời chưa đồng nghĩa dịch vụ phục vụ ổn định.
- **Không đối soát nghiệp vụ:** node khỏe và dashboard xanh không chứng minh đơn hàng, số dư hoặc message đúng.

## 11. Checklist cho báo cáo failover

| Nhóm | Nội dung cần xác minh |
|---|---|
| Mô hình | Active-passive hay active-active; hot/warm/cold standby; topology và vùng |
| Failure detection | Health check, heartbeat, timeout, ngưỡng và quyết định chuyển đổi |
| Quyền ghi | Leader/epoch/lease, quorum, fencing và hành vi node cũ |
| Replication | Chế độ sync/async, lag, commit acknowledgment và catch-up |
| Routing | Load balancer, service discovery, DNS, connection draining và readiness |
| Capacity | Tải bình thường, tải đỉnh và tải khi mất node/vùng |
| Data correctness | Giao dịch mất/trùng, conflict, version, event, checkpoint và reconciliation |
| SLI/SLO | Error rate, latency, throughput, queue và tác động error budget |
| RTO | Mốc t0 đến thời điểm dịch vụ đạt tiêu chí ổn định đã định |
| RPO | Giao dịch đã xác nhận còn tồn tại và khoảng dữ liệu bị mất |
| Failback | Đồng bộ, fencing, chuyển vai trò, routing và kiểm tra sau chuyển |
| Bằng chứng | Timestamp, request ID, event ID, node/region ID, log, metric và trace |

## 12. Mẫu kết luận

**Mô hình và phạm vi:** [active-passive/active-active, topology, phiên bản, tải và dependency].

**Sự cố đã tạo:** [loại fault, thành phần bị ảnh hưởng, thời điểm bắt đầu và bằng chứng xác nhận].

**Chuyển đổi:** [phát hiện, quyết định, promote/loại node, routing và readiness].

**Dữ liệu:** [replication lag, giao dịch đã xác nhận, giao dịch mất/trùng, conflict và reconciliation].

**Kết quả dịch vụ:** [SLI/SLO, error rate, p95/p99, throughput, queue và capacity sau failover].

**RTO/RPO:** [cách xác định mốc đo, kết quả thực tế và mục tiêu].

**Failback và ổn định:** [node cũ bắt kịp, quyền ghi, backlog, cache và trạng thái sau chuyển].

**Kết luận:** [bất biến đạt/không đạt, giới hạn của kịch bản và kiểm thử tiếp theo].

Kết luận phải gắn với tình huống đã tạo. “Active-active hoạt động” không có nghĩa mọi network partition đều an toàn; “passive đã promote” không chứng minh dữ liệu mới nhất đã được giữ; “traffic đã chuyển” không chứng minh SLO và RTO đã đạt.

## 13. Ghi nhớ

Active-passive cần chứng minh standby sẵn sàng, quyền active duy nhất, replication đủ mới, routing chuyển đúng và node cũ bị fencing. Active-active cần chứng minh các node cùng phục vụ đúng, xử lý concurrent write và conflict theo chính sách, duy trì quorum hoặc quy tắc phân vùng, đồng thời đủ capacity khi mất một phần cụm.

Với cả hai mô hình, cần kiểm thử failure detection, routing, replication, dữ liệu đang dang dở, retry/idempotency, failback và trạng thái sau phục hồi. RTO phải được đo đến khi dịch vụ đạt tiêu chí phục vụ đã định; RPO phải được đối soát bằng giao dịch đã xác nhận. Chỉ khi safety, liveness, SLI/SLO và dữ liệu đều được kiểm chứng trong kịch bản cụ thể, kết quả mới là bằng chứng có giá trị về khả năng failover.
