# Sao chép dữ liệu, bản sao dẫn đầu và bản sao theo sau

## 1. Sao chép dữ liệu trong hệ phân tán

Một dịch vụ dữ liệu thường cần tiếp tục hoạt động khi máy chủ hỏng, bảo trì hoặc một vùng mạng gặp sự cố. Dịch vụ cũng có thể cần phục vụ nhiều truy vấn đọc hơn khả năng một máy chủ đơn lẻ đáp ứng. **Sao chép dữ liệu (data replication)** là kỹ thuật duy trì nhiều bản sao của cùng một tập dữ liệu trên các node khác nhau để cải thiện tính sẵn sàng, khả năng phục hồi và năng lực phục vụ.

Trong mô hình **leader–follower** (còn gọi là primary–replica hoặc primary–standby):

- **Leader/primary:** node nhận và điều phối các thao tác ghi theo giao thức của hệ thống.
- **Follower/replica:** node nhận luồng thay đổi từ leader, lưu hoặc áp dụng các thay đổi đó để duy trì bản sao.
- **Replication log:** luồng bản ghi mô tả những thay đổi cần được chuyển tới follower.
- **Replication position:** vị trí trong log cho biết follower đã nhận, lưu bền vững hoặc áp dụng tới đâu.

Leader thường là điểm quyết định thứ tự commit của các thao tác ghi. Follower có thể phục vụ truy vấn đọc nếu ứng dụng chấp nhận độ trễ sao chép, hoặc được chọn làm leader mới khi node hiện tại gặp sự cố và quy trình failover cho phép.

Sao chép giúp duy trì nhiều bản sao, nhưng bản thân việc có nhiều bản sao không tự động bảo đảm không mất dữ liệu, không có split-brain hoặc mọi lần đọc đều thấy dữ liệu mới nhất. Các bảo đảm đó phụ thuộc vào chế độ đồng bộ, cách xác nhận ghi, giao thức bầu chọn leader và chính sách phục hồi.

## 2. Mô hình leader–follower

### 2.1. Đường đi của thao tác ghi

Trong mô hình single-leader, client gửi thao tác ghi tới leader. Leader kiểm tra và thực hiện transaction, ghi thông tin thay đổi vào log, rồi truyền log tới follower.

    Client
       |
       | INSERT / UPDATE / DELETE
       v
    Leader / Primary
       |
       | append commit record to log
       v
    Replication stream
       |
       +----------------------+
       |                      |
       v                      v
    Follower A             Follower B
    receive/apply          receive/apply

Leader là nguồn điều phối ghi trong mô hình này. Follower không tự ý nhận một ghi độc lập vào cùng dữ liệu chính nếu không có giao thức multi-leader được thiết kế riêng.

### 2.2. Đường đi của thao tác đọc

Ứng dụng có thể gửi truy vấn đọc tới leader hoặc follower:

- Đọc từ leader thường cho góc nhìn mới nhất theo trạng thái mà leader đã commit.
- Đọc từ follower có thể giảm tải leader và tận dụng tài nguyên của replica.
- Đọc từ follower có thể trả về dữ liệu cũ hơn vì log chưa được nhận hoặc chưa áp dụng xong.

Việc chọn node đọc là một quyết định về consistency và latency. Không nên tự động chuyển mọi truy vấn đọc sang follower nếu nghiệp vụ yêu cầu read-your-writes hoặc dữ liệu mới nhất.

### 2.3. Các vai trò không đồng nghĩa với máy chủ vật lý

Leader và follower là vai trò logic trong một topology. Chúng có thể chạy trên máy vật lý, VM, container hoặc node cloud khác nhau. Một máy chủ có thể chứa nhiều tiến trình database, nhưng các bản sao cần được bố trí ở failure domain khác nhau nếu mục tiêu là chịu lỗi máy, rack hoặc vùng.

Nếu tất cả replica cùng nằm trên một máy hoặc cùng một storage failure domain, một sự cố tại đó có thể làm mất mọi bản sao cùng lúc.

## 3. Luồng sao chép và replication log

### 3.1. Vì sao cần log?

Thay vì gửi toàn bộ database sau mỗi cập nhật, leader thường ghi lại thay đổi theo một luồng log tuần tự. Follower đọc log theo thứ tự và tái tạo trạng thái tương ứng.

Các thuật ngữ thường gặp:

- **WAL (Write-Ahead Log):** log ghi trước, mô tả thay đổi cần được ghi bền vững hoặc phục hồi.
- **Transaction log:** bản ghi về thao tác và ranh giới transaction.
- **LSN/Log Sequence Number:** vị trí hoặc số thứ tự trong log.
- **Commit record:** bản ghi xác nhận transaction đã commit theo quy tắc của engine.
- **Replay/apply:** follower thực thi hoặc áp dụng các thay đổi từ log vào bản sao.

WAL là thuật ngữ phổ biến trong nhiều hệ quản trị, nhưng định dạng, thứ tự ghi và semantics xác nhận phụ thuộc engine. Không phải mọi hệ thống đều dùng cùng một loại log.

### 3.2. Nhận log khác với áp dụng log

Follower có thể trải qua nhiều mốc:

1. Nhận dữ liệu log từ leader qua mạng.
2. Ghi log vào bộ đệm hoặc file cục bộ.
3. Flush log xuống storage bền vững.
4. Replay/apply thay đổi vào các cấu trúc dữ liệu có thể truy vấn.

Một hệ thống có thể gửi acknowledgement ở một mốc cụ thể. Vì thế, câu “replica đã nhận thay đổi” chưa đủ để kết luận thay đổi đã được lưu bền vững hoặc đã nhìn thấy trong truy vấn đọc.

Khi đánh giá bảo đảm dữ liệu, cần hỏi acknowledgement được gửi sau bước nào: nhận qua mạng, ghi vào bộ đệm, flush log hay apply transaction.

| Mốc xác nhận | Điều đã xảy ra | Điều chưa chắc chắn |
|---|---|---|
| Receive | Replica đã nhận byte/log record | Dữ liệu có thể vẫn chỉ ở bộ nhớ volatile |
| Write to local buffer/file | Replica đã chuyển log vào vùng ghi cục bộ | Chưa chắc đã flush qua cache tới storage bền vững |
| Flush/fsync | Log đã được yêu cầu ghi bền vững theo semantics của storage/OS | Thay đổi có thể chưa được apply để truy vấn đọc nhìn thấy |
| Apply/replay | Replica đã áp dụng thay đổi vào trạng thái có thể đọc theo engine | Độ bền sau mất điện vẫn phụ thuộc log/data flush policy |

Các mốc này là mô hình khái niệm. Một hệ quản trị có thể gộp hoặc định nghĩa khác một số bước; cần đọc chính xác semantics của acknowledgement mà sản phẩm cung cấp.

### 3.3. Sao chép vật lý và sao chép logic

Hai cách triển khai thường gặp:

- **Physical replication:** truyền thay đổi ở mức page, block hoặc log nội bộ để follower tái tạo trạng thái storage tương thích. Cách này thường gắn chặt với phiên bản, định dạng lưu trữ và engine.
- **Logical replication:** truyền thay đổi ở mức bảng, hàng, sự kiện hoặc thao tác logic. Follower áp dụng thay đổi thông qua một lớp diễn giải.

| Tiêu chí | Physical replication | Logical replication |
|---|---|---|
| Đơn vị thay đổi | Log/page/block theo định dạng engine | Row change, table change hoặc event |
| Phụ thuộc engine | Thường cao | Có thể linh hoạt hơn |
| Chọn lọc dữ liệu | Thường sao chép phạm vi storage rộng | Có thể chọn bảng hoặc tập dữ liệu |
| Dùng cho | Standby, HA, bản sao gần giống node nguồn | Tích hợp, phân phối dữ liệu, nâng cấp hoặc đồng bộ chọn lọc |
| Rủi ro | Phụ thuộc tương thích định dạng và phiên bản | Cần xử lý schema, thứ tự, khóa và xung đột logic |

Không thể coi logical replication là một bản sao byte-for-byte. Một số thay đổi như sequence, DDL, large object hoặc metadata có thể cần xử lý riêng tùy hệ quản trị.

### 3.4. Khởi tạo replica và bắt kịp log

Replica mới thường cần một bản sao nền (base snapshot/backup) nhất quán. Sau khi khôi phục snapshot, replica tiếp tục nhận log từ vị trí tương ứng để bắt kịp leader.

Quy trình khái niệm:

    Base snapshot at position P
                |
                v
       Restore data on follower
                |
                v
       Stream log after position P
                |
                v
       Replay changes in order
                |
                v
       Follower catches up

Nếu log cần thiết đã bị xóa trước khi follower bắt kịp, replica có thể phải lấy snapshot mới và khởi tạo lại. Vì vậy, retention của log phải đủ cho thời gian gián đoạn dự kiến và tốc độ truyền/áp dụng của replica.

## 4. Đồng bộ và không đồng bộ

### 4.1. Asynchronous replication

Với **sao chép không đồng bộ (asynchronous replication)**, leader có thể xác nhận commit cho client trước khi follower nhận hoặc lưu log tương ứng.

Ưu điểm:

- Độ trễ ghi thấp hơn vì client không phải chờ replica.
- Leader vẫn có thể tiếp tục ghi khi follower chậm hoặc tạm mất kết nối.
- Phù hợp khi ưu tiên throughput và chấp nhận một cửa sổ mất dữ liệu khi failover.

Đánh đổi: nếu leader hỏng ngay sau khi xác nhận ghi nhưng trước khi follower nhận và lưu log, bản ghi đã được client thấy là thành công có thể không tồn tại trên replica được promote.

### 4.2. Synchronous replication

Với **sao chép đồng bộ (synchronous replication)**, leader chờ acknowledgement từ một hoặc nhiều follower trước khi xác nhận commit cho client, theo chính sách đã cấu hình.

Điều này có thể giảm hoặc loại bỏ mất dữ liệu đã xác nhận trong một số mô hình failover, nhưng cần hiểu rõ acknowledgement được gửi ở mốc nào. Chờ follower chỉ nhận log trong RAM không giống chờ follower flush log xuống storage bền vững; chờ apply cũng khác với chờ flush.

Đổi lại, ghi có thể chậm hơn và availability giảm khi follower hoặc đường mạng không phản hồi. Nếu hệ thống yêu cầu đủ replica mới cho commit, sự cố mạng có thể khiến giao dịch ghi bị chờ hoặc thất bại.

### 4.3. Semi-synchronous replication

Một số hệ thống có chế độ **bán đồng bộ (semi-synchronous)**: leader chờ ít nhất một replica xác nhận một mốc nhất định, nhưng không nhất thiết chờ tất cả replica hoặc chờ apply hoàn chỉnh.

Mục tiêu là giảm cửa sổ mất dữ liệu so với asynchronous mà không phải chờ mọi follower. Tuy nhiên, semantics khác nhau theo sản phẩm: acknowledgement có thể đại diện cho việc nhận log, ghi log hoặc một trạng thái khác.

Không nên dựa vào tên semi-synchronous để suy ra chính xác RPO. Phải đọc cấu hình và tài liệu của engine.

### 4.4. Bảng so sánh

| Đặc điểm | Asynchronous | Synchronous | Semi-synchronous |
|---|---|---|---|
| Leader chờ replica trước khi ACK client | Không | Có, theo quorum/replica cấu hình | Có, thường chỉ một số replica |
| Latency ghi | Thường thấp | Thường cao hơn | Nằm giữa tùy cấu hình |
| Khả năng mất ghi khi failover | Có cửa sổ mất dữ liệu | Có thể rất thấp nếu ACK và failover cùng bảo đảm durability | Phụ thuộc mốc ACK và replica được promote |
| Phụ thuộc mạng | Ít ảnh hưởng trực tiếp tới ACK ghi | Ảnh hưởng trực tiếp | Ảnh hưởng theo chính sách ACK |
| Khi replica chậm | Lag tăng | Ghi có thể bị chặn | Có thể chờ hoặc fallback tùy engine |

### 4.5. Không có bảo đảm nếu bỏ qua cấu hình fallback

Một số hệ thống có thể chuyển từ synchronous sang asynchronous khi replica không đáp ứng, hoặc cho phép commit sau timeout. Cấu hình đó cải thiện availability nhưng làm thay đổi bảo đảm mất dữ liệu.

Nếu mục tiêu là không mất các ghi đã xác nhận, phải bảo đảm:

- Ghi chỉ được xác nhận sau khi đủ bản sao đạt durability cần thiết.
- Replica được chọn khi failover có chứa mọi commit đã xác nhận theo chính sách.
- Replica đó được phục hồi đúng và log không bị bỏ qua.
- Không có cơ chế timeout/fallback âm thầm làm suy yếu guarantee.

Synchronous replication không tự động có nghĩa RPO bằng 0 trong mọi kịch bản. Guarantee phải bao gồm cả commit policy, durability của storage, failover selection và fencing.

## 5. Nhất quán khi đọc từ follower

### 5.1. Replication lag tạo dữ liệu cũ

Giả sử client cập nhật địa chỉ giao hàng trên leader. Ngay sau đó, ứng dụng đọc địa chỉ từ follower chưa apply log mới. Ứng dụng có thể nhận địa chỉ cũ dù câu UPDATE đã thành công.

Đây là **stale read**. Nó thường xuất hiện trong asynchronous replication hoặc khi follower đang chậm hơn leader.

### 5.2. Read-your-writes

**Read-your-writes consistency** yêu cầu một client nhìn thấy các cập nhật của chính nó trong những lần đọc tiếp theo.

Một số cách thực hiện:

- Sau khi ghi, định tuyến các lần đọc liên quan tới leader trong một khoảng thời gian.
- Trả về replication position/commit token từ lần ghi và chỉ đọc follower đã apply tới vị trí đó.
- Giữ session affinity tới node có đủ trạng thái mới.
- Dùng một cơ chế consistency token mà hệ thống database hỗ trợ.

Chỉ dùng sticky session không đủ nếu follower vẫn lag hoặc session chuyển sang replica khác. Cần xác minh vị trí apply trước khi phục vụ truy vấn đòi hỏi read-your-writes.

### 5.3. Monotonic reads và causal consistency

- **Monotonic reads:** một client không bị lùi về snapshot cũ hơn so với dữ liệu nó đã quan sát trước đó.
- **Causal consistency:** nếu một thao tác phụ thuộc vào thao tác trước, các client liên quan nhìn thấy thứ tự nhân quả đó.

Một ứng dụng có thể ghi lên leader rồi đọc từ follower A, sau đó chuyển sang follower B đang chậm hơn và thấy dữ liệu cũ hơn. Điều này vi phạm kỳ vọng monotonic reads dù từng follower riêng lẻ vẫn áp dụng log theo thứ tự.

Các chính sách định tuyến theo session, token vị trí hoặc chọn replica có độ trễ phù hợp có thể giảm hiện tượng này.

### 5.4. Đọc mới nhất và đọc gần nhất

Không phải mọi truy vấn đều cần dữ liệu mới nhất. Dashboard phân tích hoặc thống kê có thể chấp nhận trễ vài giây; kiểm tra quyền, số dư hoặc trạng thái thanh toán có thể cần đọc từ leader hoặc dùng một cơ chế consistency mạnh hơn.

Hãy phân loại truy vấn theo yêu cầu:

| Loại truy vấn | Chính sách đọc có thể phù hợp |
|---|---|
| Hiển thị lịch sử có thể trễ ngắn | Follower nếu lag nằm trong ngưỡng |
| Đọc sau khi người dùng vừa cập nhật | Leader hoặc follower có token xác nhận apply |
| Kiểm tra tồn kho trước khi bán | Transaction/locking logic trên leader |
| Báo cáo tổng hợp | Follower hoặc kho phân tích có freshness SLA |
| Kiểm tra trạng thái giao dịch vừa commit | Leader hoặc cơ chế read-after-write |

## 6. Replication lag

### 6.1. Độ trễ sao chép là gì?

**Replication lag** là khoảng cách giữa trạng thái log hoặc dữ liệu của leader và follower. Có thể đo bằng thời gian, số byte log, số sequence/LSN hoặc khoảng cách apply.

Một follower có thể:

- Chưa nhận đủ log.
- Đã nhận nhưng chưa flush.
- Đã flush nhưng chưa apply.
- Đang apply nhưng còn tồn backlog.

Vì vậy, một con số lag đơn lẻ có thể không đủ. Cần biết đang đo receive lag, durable/flush lag hay apply/replay lag.

### 6.2. Nguyên nhân thường gặp

- Băng thông mạng giữa leader và follower không đủ.
- Mất packet, retransmission hoặc latency liên vùng cao.
- Leader tạo log nhanh hơn tốc độ follower có thể nhận/apply.
- Follower thiếu CPU, RAM hoặc I/O.
- Truy vấn đọc nặng cạnh tranh tài nguyên với quá trình apply.
- Transaction lớn tạo lượng log lớn hoặc giữ snapshot lâu.
- DDL, index build hoặc thay đổi schema gây backlog.
- Replica tạm dừng, storage đầy hoặc tiến trình replication gặp lỗi.

### 6.3. Hậu quả

Lag có thể gây stale read, tăng thời gian failover, làm replica không đủ mới để promote và tăng nguy cơ mất dữ liệu khi leader hỏng. Nếu log retention không đủ, follower có thể không bắt kịp từ vị trí cũ và phải seed lại.

### 6.4. Xử lý lag

- Theo dõi receive, flush và apply position riêng.
- Kiểm tra CPU, disk I/O, network throughput và backlog.
- Tránh truy vấn nặng trên replica có vai trò HA nếu nó ảnh hưởng apply.
- Tăng năng lực hoặc điều chỉnh cấu hình replica.
- Giới hạn transaction quá lớn khi phù hợp nghiệp vụ.
- Bảo đảm log retention đủ dài.
- Đặt ngưỡng lag cho routing đọc và điều kiện promote.
- Cảnh báo khi lag tăng liên tục thay vì chỉ khi vượt một ngưỡng tức thời.

Không nên chỉ tăng timeout hoặc giảm tần suất cảnh báo. Cần tìm bottleneck nằm ở mạng, ghi log, storage hay apply.

## 7. Failover: chuyển vai trò khi leader gặp sự cố

### 7.1. Failover là gì?

**Failover** là quy trình chuyển dịch vụ ghi từ leader hiện tại sang một follower đủ điều kiện khi leader hỏng hoặc không còn được xem là an toàn.

Các bước khái quát:

1. Phát hiện leader không còn đáp ứng.
2. Xác định node nào có quyền quyết định vai trò leader.
3. Chặn hoặc fence leader cũ để nó không tiếp tục ghi.
4. Chọn follower phù hợp dựa trên vị trí log và chính sách durability.
5. Promote follower thành leader.
6. Cập nhật routing/service discovery để client ghi vào leader mới.
7. Khi node cũ quay lại, đồng bộ lại như follower hoặc khởi tạo lại từ snapshot.

Phát hiện timeout không đồng nghĩa node đã chết. Một node có thể vẫn chạy nhưng bị cô lập mạng hoặc quá tải.

### 7.2. Chọn follower để promote

Với asynchronous replication, các follower có thể ở những vị trí log khác nhau. Nên chọn replica có dữ liệu mới nhất trong tập node đủ tin cậy, nhưng cần cân nhắc durability của log và các commit đã ACK.

Nếu promote một follower chậm hơn, các giao dịch đã được xác nhận trên leader cũ nhưng chưa tới follower đó có thể bị mất. Sau failover, các client có thể đã thấy kết quả thành công nhưng không còn thấy dữ liệu tương ứng.

### 7.3. Thời gian phục hồi và dữ liệu mất

Hai chỉ số thường dùng:

- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ.
- **RPO (Recovery Point Objective):** lượng dữ liệu hoặc khoảng thời gian dữ liệu có thể mất mà nghiệp vụ chấp nhận.

Failover nhanh không đồng nghĩa không mất dữ liệu. Một replica có thể được promote rất nhanh nhưng còn thiếu log. Ngược lại, chờ replica đồng bộ đủ dữ liệu có thể giảm RPO nhưng làm tăng RTO.

### 7.4. Manual và automatic failover

- **Manual failover:** người vận hành xác minh trạng thái, chọn replica và thực hiện promote. Chậm hơn nhưng có thể phù hợp với hệ thống có rủi ro split-brain cao hoặc cần quyết định nghiệp vụ.
- **Automatic failover:** hệ thống điều phối phát hiện lỗi và tự promote. RTO thấp hơn, nhưng đòi hỏi health check, quorum/lease, fencing và routing được thiết kế chắc chắn.

Tự động hóa không loại bỏ nhu cầu kiểm soát. Một thuật toán phát hiện lỗi sai có thể tạo ra hai leader cùng hoạt động.

## 8. Split-brain và fencing

### 8.1. Split-brain là gì?

Split-brain xảy ra khi hai node cùng tin rằng mình là leader và cùng chấp nhận ghi cho một tập dữ liệu logic. Ví dụ, mạng bị chia đôi: leader cũ không liên lạc được với control plane nhưng vẫn phục vụ một số client; một follower ở phía mạng còn lại được promote.

Hai nhánh có thể tạo ra các lịch sử ghi khác nhau. Khi mạng phục hồi, hệ thống không thể luôn tự động hợp nhất các thay đổi mà không có xung đột hoặc mất dữ liệu.

### 8.2. Vì sao timeout không đủ?

Timeout chỉ là bằng chứng rằng node không phản hồi trong khoảng thời gian quan sát. Nó không chứng minh node đã tắt hoặc không thể ghi.

Một node chậm, bị pause bởi hypervisor hoặc bị cô lập mạng có thể tiếp tục chạy sau khi node khác đã được promote. Nếu leader cũ vẫn có quyền ghi storage hoặc trả lời client, split-brain có thể xảy ra.

### 8.3. Fencing

**Fencing** ngăn leader cũ tiếp tục thực hiện ghi sau khi quyền leader đã chuyển đi. Một số cơ chế:

- Tắt hoặc cách ly node cũ qua hạ tầng quản trị (STONITH/power fencing).
- Thu hồi quyền truy cập storage hoặc network của node cũ.
- Dùng lease có thời hạn và kiểm tra quyền sở hữu trước khi ghi.
- Dùng epoch/term/fencing token tăng đơn điệu; storage hoặc service chỉ chấp nhận ghi từ token hiện hành.

Ví dụ logic:

    Leader A holds term 12
             |
       A becomes unreachable
             |
    Coordinator grants term 13 to B
             |
    Storage accepts writes from term 13
             |
    A returns with stale term 12
             |
    Storage rejects A's writes

Fencing token chỉ hữu ích nếu thành phần thực sự bảo vệ dữ liệu kiểm tra token. Chỉ tăng số term trong bộ nhớ của coordinator mà storage không kiểm tra thì chưa ngăn được leader cũ ghi.

### 8.4. Quorum và leader election

Nhiều hệ thống dùng quorum hoặc giao thức consensus như Raft/Paxos để quyết định leader và thứ tự log. Trong cấu hình majority-based, một nhóm node chỉ có thể commit khi đạt quorum theo quy tắc giao thức.

Quorum giúp tránh hai phía của một partition cùng có đủ quyền quyết định, nhưng không phải mọi hệ thống leader–follower đều dùng cùng một thuật toán. Có hệ thống dựa trên control plane, lease hoặc orchestrator riêng. Phải hiểu quorum của hệ thống áp dụng cho việc bầu leader, commit log hay cả hai.

## 9. Topology sao chép

### 9.1. Một leader, nhiều follower

Mô hình phổ biến có một leader và nhiều follower:

    Clients
       |
       v
    Leader
      |  \
      |   \
      v    v
    Follower A   Follower B
      |
      v
    Follower C (optional downstream)

Ưu điểm là luồng ghi có một thứ tự chính và dễ giải thích conflict. Nhược điểm là leader có thể trở thành bottleneck cho ghi và một điểm cần failover. Các follower có thể phân bố theo vùng để phục vụ đọc gần client hoặc tăng khả năng phục hồi.

### 9.2. Cascading replication

Một follower có thể chuyển tiếp log tới follower khác thay vì tất cả cùng kết nối trực tiếp leader. Cách này giảm số kết nối hoặc băng thông outbound của leader, nhưng tạo thêm tầng lag và dependency. Nếu node trung gian hỏng, các replica downstream có thể mất nguồn log cho tới khi được cấu hình lại.

### 9.3. Cross-region replication

Sao chép giữa các vùng địa lý giúp phục hồi khi một vùng gặp sự cố và có thể phục vụ đọc gần người dùng. Đổi lại, latency mạng liên vùng thường cao hơn. Nếu yêu cầu commit đồng bộ qua vùng xa, thời gian ghi có thể tăng đáng kể.

Một thiết kế thường dùng ghi đồng bộ trong vùng chính và sao chép bất đồng bộ sang vùng dự phòng. Cách này cải thiện latency nhưng có thể có RPO lớn hơn 0 khi mất toàn bộ vùng chính. Đây là quyết định đánh đổi cần được chấp thuận theo yêu cầu nghiệp vụ.

### 9.4. Single-leader khác multi-leader

Trong single-leader, một leader điều phối ghi cho dữ liệu được sao chép. Trong multi-leader, nhiều node có thể nhận ghi độc lập và hệ thống phải xử lý xung đột giữa các nhánh.

Multi-leader có thể hữu ích khi nhiều vùng cần nhận ghi cục bộ, nhưng phức tạp hơn về conflict resolution, thứ tự và consistency. Không nên thêm multi-leader chỉ để giảm latency nếu nghiệp vụ chưa có quy tắc hợp nhất xung đột rõ ràng.

## 10. Sao chép, tính sẵn sàng và backup

Replication và backup giải quyết các vấn đề khác nhau.

| Cơ chế | Mục tiêu | Có thể chống xóa nhầm đã được replicate? |
|---|---|---|
| Replication | Có bản sao cập nhật để phục vụ/khôi phục node | Thường không; lệnh xóa cũng được sao chép |
| Backup | Lưu bản chụp có thể phục hồi | Có, nếu còn bản backup trước sự cố |
| Point-in-time recovery | Khôi phục về thời điểm trước một lỗi | Có, nếu có backup và log cần thiết |
| Archive/immutable backup | Giữ bản sao khó sửa/xóa | Có thể giúp chống ransomware hoặc phá hoại |

Nếu người dùng chạy lệnh xóa toàn bộ bảng trên leader, follower thường cũng áp dụng lệnh xóa. Replication có thể làm lỗi lan nhanh hơn tới các bản sao.

Một chiến lược bảo vệ dữ liệu cần có backup độc lập, kiểm tra restore định kỳ, retention phù hợp và quyền xóa tách biệt. Không nên coi follower là bản backup duy nhất.

## 11. Transaction và thứ tự thay đổi

### 11.1. Giữ ranh giới transaction

Replication log thường bảo toàn thứ tự thay đổi và ranh giới commit theo semantics của engine. Follower không nên để một transaction chỉ hiển thị một phần nếu engine yêu cầu tính nguyên tử ở cấp transaction.

Một follower có thể nhận các record trước khi transaction commit nhưng chỉ công bố thay đổi sau khi commit record và điều kiện visibility phù hợp đã được đáp ứng.

### 11.2. DDL và schema change

Thay đổi schema cần được phối hợp với replication. Trong logical replication, publisher và subscriber có thể cần schema tương thích; DDL không phải lúc nào cũng được tự động replicate. Trong physical replication, thay đổi storage/metadata thường đi theo log nội bộ, nhưng vẫn có yêu cầu tương thích phiên bản.

Khi triển khai migration:

1. Xác định DDL có được replicate tự động hay không.
2. Kiểm tra tương thích giữa phiên bản leader và follower.
3. Dùng chiến lược expand-and-contract khi cần rolling upgrade.
4. Theo dõi lag trong lúc migration.
5. Tránh thay đổi phá vỡ reader cũ trước khi ứng dụng đã chuyển phiên bản.

### 11.3. External side effects

Replication của database không tự sao chép email đã gửi, thanh toán qua cổng ngoài hoặc message đã publish tới broker. Nếu transaction database và side effect bên ngoài không được phối hợp, retry/failover có thể tạo thao tác lặp hoặc thiếu.

Có thể dùng transactional outbox: ghi event cần phát trong cùng transaction database, rồi worker publish event với idempotency key. Replication giữ bản ghi outbox cùng dữ liệu; hệ thống gửi event phải xử lý retry và deduplication.

## 12. Định tuyến truy vấn và cân bằng tải

### 12.1. Tách read/write

Ứng dụng hoặc proxy có thể định tuyến:

- INSERT/UPDATE/DELETE tới leader.
- Truy vấn cần dữ liệu mới nhất tới leader.
- Truy vấn đọc chấp nhận lag tới follower đủ khỏe.
- Truy vấn phân tích nặng tới replica chuyên dụng hoặc warehouse.

Không nên chỉ phân loại theo từ khóa SQL. Một stored procedure hoặc truy vấn có side effect có thể trông giống câu SELECT; ứng dụng cần hiểu semantics và quyền truy cập thực tế.

### 12.2. Replica không phải lúc nào cũng tăng throughput tuyến tính

Thêm follower có thể tăng năng lực đọc nếu workload phù hợp. Nhưng nó cũng tiêu thụ network, storage và CPU để nhận/apply log. Một số truy vấn đọc nặng có thể làm replica apply chậm, khiến lag tăng.

Cần tách nhóm replica theo vai trò nếu cần: replica ưu tiên HA, replica phục vụ đọc tương tác, replica cho báo cáo. Không phải mọi hệ thống đều cần topology phức tạp; đo bottleneck trước khi mở rộng.

### 12.3. Health check và routing

Một follower chỉ nên nhận truy vấn nếu:

- Nó đang ở trạng thái healthy.
- Replication stream không bị lỗi.
- Lag nằm trong ngưỡng của loại truy vấn.
- Nó không đang được promote hoặc re-seed.
- Nó có schema/permission tương thích.

Nếu follower vượt ngưỡng lag, router có thể ngừng gửi truy vấn freshness-sensitive tới node đó và chuyển sang leader hoặc replica khác.

## 13. Bảo mật cho kênh replication

Replication stream mang dữ liệu nhạy cảm và metadata transaction. Cần bảo vệ:

- Mã hóa kết nối bằng TLS khi đi qua mạng không tin cậy.
- Xác thực node và giới hạn quyền của replication account.
- Chỉ cho phép follower hợp lệ kết nối tới leader.
- Quản lý certificate/secret và rotation.
- Giới hạn network path/firewall theo topology.
- Bảo vệ log, snapshot và storage của follower tương đương dữ liệu chính.
- Theo dõi thay đổi cấu hình replication và quyền promote.
- Tránh để endpoint quản trị failover công khai hoặc dùng credential dùng chung không kiểm soát.

Replica thường chứa gần như toàn bộ dữ liệu của leader. Quyền truy cập replica phải được bảo vệ như quyền truy cập dữ liệu chính, kể cả khi replica chỉ phục vụ đọc.

## 14. Quan sát và vận hành replication

### 14.1. Chỉ số cần theo dõi

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Log generation | Log bytes/second, commit rate | Leader tạo log nhanh đến đâu |
| Transport | Send/receive position, network throughput | Log có tới follower kịp không |
| Durability | Flush position, durable lag | Log đã được lưu bền vững tới đâu |
| Apply | Replay/apply position, apply lag | Dữ liệu đã sẵn sàng cho truy vấn tới đâu |
| Freshness | Lag theo thời gian và vị trí | Follower có đủ mới cho workload không |
| Availability | Replica health, reconnect count | Kênh sao chép có ổn định không |
| Failover | Promotion time, election/lease state | Chuyển vai trò mất bao lâu |
| Storage | Log retention, disk free, version/segment growth | Có nguy cơ hết đĩa hoặc mất log cần thiết không |

Đo lag theo thời gian có thể bị ảnh hưởng bởi clock skew nếu lấy timestamp từ hai máy. Vị trí log hoặc sequence thường hữu ích hơn để xác định chính xác khoảng cách; timestamp vẫn có ích khi được đồng bộ và diễn giải đúng.

### 14.2. Cảnh báo hữu ích

- Follower lag tăng liên tục.
- Replica không nhận log hoặc mất kết nối.
- Log retention sắp không đủ cho follower chậm.
- Disk gần đầy ở leader hoặc follower.
- Replica không thể apply do lỗi schema hoặc dữ liệu.
- Synchronous replica không đáp ứng ACK policy.
- Có transaction đã commit trên leader nhưng chưa đạt durability mục tiêu ở replica.
- Có nhiều node cùng báo trạng thái leader.
- Thời gian failover vượt RTO.

Cảnh báo nên gắn với hành động cụ thể, ví dụ ngừng routing đọc từ follower quá lag hoặc mở rộng dung lượng log trước khi replica cần seed lại.

### 14.3. Diễn tập failover và restore

Không thể đánh giá HA chỉ từ trạng thái dashboard xanh. Cần kiểm thử định kỳ:

1. Ngắt một follower và đo khả năng reconnect/catch-up.
2. Dừng leader theo kịch bản có kiểm soát.
3. Kiểm tra fencing trước khi promote.
4. Xác minh node mới chứa các commit được xác nhận theo chính sách.
5. Kiểm tra client reconnect và retry.
6. Đưa node cũ trở lại làm follower.
7. Kiểm tra backup restore độc lập.

Ghi lại RTO, RPO quan sát được và các thao tác thủ công cần thiết. Diễn tập phải có kế hoạch rollback và giới hạn phạm vi ảnh hưởng.

## 15. Tình huống thực tế: phục vụ đọc từ replica

Giả sử một ứng dụng thương mại điện tử có một leader và hai follower. Người dùng cập nhật địa chỉ nhận hàng, sau đó mở trang chi tiết đơn hàng.

Nếu lần đọc thứ hai được gửi tới follower chưa apply thay đổi, người dùng thấy địa chỉ cũ. Có thể xử lý bằng một trong các chính sách:

- Sau khi cập nhật, đọc trang chi tiết từ leader.
- Lấy commit position từ lần ghi và chờ follower đạt vị trí đó.
- Dùng session consistency token để router chọn replica đủ mới.
- Chấp nhận stale read nếu trang chỉ là dữ liệu tham khảo và hiển thị freshness phù hợp.

Một hệ thống tốt không cần mọi truy vấn đều đọc từ leader. Nó cần biết truy vấn nào đòi hỏi freshness và truy vấn nào có thể đánh đổi freshness lấy latency hoặc throughput.

Ví dụ minh họa cách ứng dụng tách đường ghi và đường đọc:

~~~sql
-- Gửi transaction ghi tới leader.
BEGIN;

UPDATE customer_order
SET delivery_address = '12 Example Street'
WHERE order_id = 501;

COMMIT;

-- Truy vấn sau commit có thể được định tuyến tới leader,
-- hoặc tới follower sau khi follower đạt commit position cần thiết.
SELECT delivery_address
FROM customer_order
WHERE order_id = 501;
~~~

Đoạn SQL không tự bảo đảm read-your-writes. Bộ định tuyến hoặc ứng dụng phải biết câu SELECT đang chạy trên node nào và có kiểm tra freshness/replication position nếu dùng follower.

## 16. Checklist thiết kế leader–follower

Trước khi triển khai, hãy trả lời:

1. Node nào là nguồn điều phối ghi?
2. Log được sao chép ở mức physical hay logical?
3. Acknowledgement được gửi sau receive, flush hay apply?
4. Có bao nhiêu replica cần ACK cho một commit?
5. Điều gì xảy ra nếu replica không phản hồi hoặc timeout?
6. Độ trễ đọc tối đa mà từng loại truy vấn chấp nhận là bao nhiêu?
7. Cách bảo đảm read-your-writes và monotonic reads là gì?
8. Replica nào đủ điều kiện được promote?
9. Cơ chế fencing nào ngăn leader cũ tiếp tục ghi?
10. Ai hoặc giao thức nào có quyền bầu leader?
11. RPO và RTO mục tiêu là bao nhiêu?
12. Log retention có đủ cho thời gian replica gián đoạn không?
13. Backup và point-in-time recovery được kiểm thử thế nào?
14. DDL, schema migration và external side effect được phối hợp ra sao?
15. Metrics, alert và failover drill nào chứng minh hệ thống hoạt động đúng?

Các câu trả lời phải nhất quán. Ví dụ, không thể vừa yêu cầu RPO bằng 0 cho mọi commit vừa cho phép leader ACK trước khi bất kỳ replica bền vững nào nhận log, rồi promote một follower bất kỳ khi failover.

## 17. Những nhầm lẫn thường gặp

**“Có ba replica thì dữ liệu chắc chắn an toàn.”** Không. Các replica có thể cùng failure domain, cùng nhận một lệnh xóa nhầm hoặc chưa lưu bền vững commit mới nhất.

**“Follower luôn có dữ liệu mới nhất.”** Không. Follower có thể đang nhận hoặc apply log và bị lag.

**“Synchronous replication luôn có RPO bằng 0.”** Chỉ khi ACK, durability, lựa chọn replica và failover policy cùng bảo đảm không bỏ mất commit đã xác nhận.

**“Asynchronous replication chỉ ảnh hưởng truy vấn đọc.”** Không. Lag còn ảnh hưởng failover, khả năng phục hồi và dữ liệu có thể mất khi promote follower.

**“Timeout chứng minh leader đã chết.”** Không. Node có thể bị partition hoặc pause nhưng vẫn hoạt động. Cần fencing/quorum/lease để tránh split-brain.

**“Failover chỉ là đổi DNS.”** Không. Cần xác định replica hợp lệ, fence leader cũ, promote, cập nhật routing và xử lý node cũ khi nó quay lại.

**“Replica là backup.”** Không. Lệnh xóa hoặc dữ liệu hỏng logic có thể được replicate. Cần backup độc lập và kiểm tra restore.

**“Thêm follower sẽ tăng throughput ghi.”** Không. Trong single-leader, leader vẫn điều phối ghi; follower chủ yếu mở rộng đọc và khả năng phục hồi.

**“Mọi replica có thể phục vụ mọi truy vấn đọc.”** Không. Cần xét lag, trạng thái health, schema, consistency và tải apply.

**“Replication tự đồng bộ email hoặc thanh toán ngoài database.”** Không. Side effect bên ngoài cần giao thức riêng như transactional outbox, idempotency và retry.

## 18. Kết nối với nền tảng hệ thống máy tính

Sao chép dữ liệu kết nối nhiều lớp của hệ thống:

- **Lưu trữ:** WAL, transaction log, flush và durability quyết định thời điểm một thay đổi được bảo vệ.
- **Mạng:** bandwidth, latency, packet loss và partition ảnh hưởng tốc độ truyền log và khả năng đồng bộ.
- **Hệ điều hành:** process health, scheduler, disk I/O và filesystem ảnh hưởng nhận/apply log.
- **Đồng thời:** transaction order, commit record, snapshot và locking xác định dữ liệu nào được quan sát.
- **Hệ phân tán:** leader election, quorum, lease, fencing và failure detector điều phối vai trò trong môi trường có lỗi.
- **Độ tin cậy:** RPO, RTO, backup, restore và failover drill đo khả năng phục hồi thực tế.
- **Bảo mật:** TLS, authentication, authorization và quản lý secret bảo vệ luồng dữ liệu giữa các node.

Khi đánh giá một hệ thống leader–follower, hãy theo dõi thay đổi từ lúc leader commit, qua các mốc receive/flush/apply của follower, tới thời điểm client đọc được dữ liệu và thời điểm một replica đủ điều kiện được promote. Chuỗi mốc này cho biết hệ thống đang đánh đổi latency, consistency, availability và durability như thế nào.

