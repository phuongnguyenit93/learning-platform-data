# Độ mới dữ liệu, chi phí phối hợp và lựa chọn bảo đảm phù hợp

Trong hệ thống phân tán, một dữ liệu có thể được lưu ở nhiều máy, cache hoặc vùng địa lý. Khi một bản sao được cập nhật, các bản sao khác có thể chưa nhận được thay đổi ngay. Người dùng vì thế có thể đọc thấy giá trị cũ trong một khoảng thời gian, hoặc phải chờ hệ thống phối hợp để xác nhận rằng dữ liệu mới đã có hiệu lực.

Không phải mọi chức năng đều cần cùng một mức bảo đảm. Số dư tài khoản, trạng thái đơn hàng và quyền truy cập thường cần các quy tắc chặt chẽ hơn số lượt xem, bảng xếp hạng tạm thời hoặc dữ liệu đo lường. Bảo đảm mạnh hơn thường đòi hỏi thêm trao đổi giữa các nút, ghi qua một nút điều phối, chờ xác nhận hoặc xử lý khi mạng bị phân vùng. Những bước đó làm tăng độ trễ, giảm khả năng phục vụ trong một số tình huống và tăng độ phức tạp vận hành.

Thiết kế tốt bắt đầu bằng cách xác định dữ liệu cũ đến mức nào là chấp nhận được, hành vi nào phải luôn đúng và chi phí phối hợp mà hệ thống có thể chịu. Từ đó, ta chọn mô hình nhất quán, cơ chế lưu trữ và cách đọc ghi phù hợp với yêu cầu nghiệp vụ.

## 1. Độ mới dữ liệu và tính nhất quán là hai khía cạnh liên quan

**Độ mới dữ liệu (data freshness)** mô tả mức độ gần với trạng thái mới nhất mà một bản đọc đang quan sát. **Độ cũ dữ liệu (staleness)** mô tả mức chậm hoặc độ lệch của bản dữ liệu so với trạng thái tham chiếu mới hơn.

Tính nhất quán (consistency) mô tả những quy tắc mà các thao tác đọc và ghi phải tuân thủ. Một hệ thống có thể cung cấp nhiều mức nhất quán khác nhau tùy loại dữ liệu, phạm vi truy cập và thao tác.

Hai khái niệm này không đồng nhất:

- Một bản đọc có thể trả về giá trị mới nhất tại thời điểm đọc nhưng các thao tác đồng thời vẫn không tuân theo thứ tự mà ứng dụng mong muốn.
- Một mô hình nhất quán có thể bảo đảm thứ tự quan sát giữa các thao tác nhưng không cam kết mọi bản sao đều được cập nhật tức thời theo một đồng hồ vật lý.
- Một bản sao có thể đang trễ nhưng vẫn hợp lệ theo mô hình eventual consistency.
- Một hệ thống có thể bảo đảm read-your-writes trong cùng phiên nhưng một người dùng khác vẫn đọc thấy giá trị cũ.

Ví dụ, người dùng vừa đổi ảnh đại diện. Ứng dụng có thể bảo đảm chính người dùng đó nhìn thấy ảnh mới ngay trong phiên hiện tại, trong khi các trang công khai khác cập nhật sau vài giây. Đây là một chính sách độ mới theo ngữ cảnh, không phải mọi bản đọc đều có cùng bảo đảm.

### 1.1. Cách mô tả độ cũ

Có nhiều cách đo độ cũ, tùy dữ liệu và kiến trúc:

- **Độ trễ sao chép (replication lag):** khoảng chậm giữa việc một thay đổi được chấp nhận ở nguồn và được áp dụng tại bản sao.
- **Độ trễ áp dụng (apply lag):** thời gian bản sao nhận được thay đổi nhưng chưa áp dụng xong vào trạng thái có thể đọc.
- **Tuổi của bản dữ liệu:** thời gian từ lần cập nhật hoặc xác thực gần nhất của dữ liệu mà ứng dụng đang dùng.
- **Độ lệch phiên bản:** chênh lệch giữa phiên bản mà bản đọc quan sát và phiên bản mới nhất đã được xác nhận.
- **Độ trễ quan sát:** thời gian từ lúc thay đổi xảy ra đến lúc một client cụ thể nhìn thấy thay đổi.

Các đại lượng này có thể khác nhau. Một replica có thể đã nhận log nhưng chưa apply; một cache có thể giữ giá trị cũ dù cơ sở dữ liệu replica đã mới; một client có thể tiếp tục dùng dữ liệu cũ trong bộ nhớ.

Không phải lúc nào cũng có một timestamp đáng tin cậy để tính tuổi dữ liệu. Nếu đồng hồ giữa các máy lệch nhau, phép trừ timestamp có thể cho kết quả sai. Khi có thể, dùng số phiên bản, offset log, commit index hoặc watermark do hệ thống xác định để đo tiến độ sao chép.

### 1.2. Độ mới theo mục tiêu dịch vụ

Độ mới nên được diễn đạt thành một yêu cầu có thể kiểm chứng, ví dụ:

- Thay đổi quyền truy cập phải có hiệu lực trước khi yêu cầu tiếp theo được xử lý.
- Sau khi người dùng cập nhật hồ sơ, các lần đọc trong cùng phiên phải thấy giá trị mới.
- Bảng điều khiển số liệu có thể chậm tối đa 30 giây.
- Bản tin mới có thể xuất hiện dần trong feed, nhưng không được hiển thị hai lần.
- Trạng thái tồn kho phải đủ mới để không bán vượt số lượng cho phép.

Yêu cầu “dữ liệu phải real-time” thường quá mơ hồ. Cần xác định độ trễ tối đa, percentile cần đạt, phạm vi người dùng và hành vi được phép khi hệ thống không thể đáp ứng.

## 2. Vì sao các bản sao không đồng bộ tức thời?

Sao chép dữ liệu giúp tăng khả năng đọc, khả năng chịu lỗi và phân bố dữ liệu gần người dùng. Tuy nhiên, một thay đổi cần đi qua mạng, được nhận, kiểm tra, ghi bền vững và áp dụng ở các bản sao.

Một luồng sao chép điển hình:

~~~mermaid
flowchart LR
    A["Client ghi"] --> B["Nút nhận ghi / leader"]
    B --> C["Log thay đổi"]
    C --> D["Mạng truyền log"]
    D --> E["Replica nhận"]
    E --> F["Áp dụng thay đổi"]
    F --> G["Bản đọc mới"]
~~~

Độ trễ phát sinh từ nhiều thành phần:

1. **Truyền mạng:** khoảng cách địa lý, độ trễ liên kết, mất gói và hàng đợi.
2. **Xếp hàng:** replica có thể nhận nhiều thay đổi hơn tốc độ xử lý.
3. **Ghi bền vững:** dữ liệu có thể phải được flush xuống lưu trữ.
4. **Áp dụng:** replica cần chạy log, cập nhật index hoặc materialized view.
5. **Tải hệ thống:** CPU, bộ nhớ, I/O và tranh chấp tài nguyên làm chậm quá trình.
6. **Điều phối:** hệ thống có thể phải chờ đủ xác nhận hoặc đạt một điều kiện an toàn trước khi báo thành công.

Trong hệ thống bất đồng bộ, leader có thể xác nhận ghi trước khi mọi replica nhận được thay đổi. Cách này giảm độ trễ ghi nhưng tạo khoảng thời gian các bản đọc từ replica có thể trả về dữ liệu cũ.

Trong hệ thống đồng bộ, leader chờ một tập replica xác nhận trước khi hoàn tất. Điều này có thể tăng độ bền hoặc mức nhất quán, nhưng làm thời gian ghi phụ thuộc vào độ trễ của các replica cần thiết. Nếu một nút hoặc liên kết không phản hồi, thao tác có thể chậm hoặc thất bại.

## 3. Các mô hình nhất quán thường gặp

Mô hình nhất quán là hợp đồng giữa hệ thống lưu trữ và ứng dụng. Nó quy định những gì client có thể quan sát khi có nhiều thao tác đọc ghi, nhiều bản sao và lỗi mạng.

### 3.1. Eventual consistency

Eventual consistency bảo đảm rằng nếu không có ghi mới và hệ thống có đủ thời gian để trao đổi, các bản sao cuối cùng sẽ hội tụ về cùng một trạng thái. Trong khoảng hội tụ, các bản đọc có thể quan sát giá trị khác nhau.

Mô hình này phù hợp với dữ liệu có thể chấp nhận trễ và có cơ chế xử lý xung đột, ví dụ:

- Số lượt xem hoặc số lượt thích.
- Feed và nội dung được phân phối qua nhiều vùng.
- Cache dữ liệu công khai.
- Một số chỉ số phân tích và telemetry.
- Dữ liệu hồ sơ có thể cập nhật chậm giữa các dịch vụ.

Eventual consistency không có nghĩa là “đọc lúc nào cũng sẽ mới sau một thời gian cố định”. Nếu mạng bị gián đoạn, replica ngừng hoạt động hoặc hàng đợi liên tục tăng, thời gian hội tụ có thể không có giới hạn thực tế.

Cũng cần xác định cách giải quyết xung đột. Hai replica có thể cùng nhận các cập nhật khác nhau cho một đối tượng. Hệ thống cần quy tắc như last-write-wins, merge theo trường, version vector hoặc logic nghiệp vụ. Nếu chỉ dựa vào timestamp mà không tính sai lệch đồng hồ, một cập nhật có thể bị ghi đè sai thứ tự.

### 3.2. Read-your-writes

Read-your-writes bảo đảm client nhìn thấy các thay đổi do chính client đó thực hiện trong những lần đọc tiếp theo thuộc phạm vi phiên hoặc session được xác định.

Ví dụ, sau khi người dùng đổi tên, màn hình tài khoản của họ phải hiển thị tên mới. Nếu lần đọc kế tiếp được chuyển sang một replica chưa cập nhật, ứng dụng có thể vô tình hiển thị tên cũ. Để bảo đảm read-your-writes, hệ thống có thể:

- Đọc từ leader sau khi ghi.
- Gắn phiên bản hoặc token của lần ghi và yêu cầu replica đọc đạt ít nhất phiên bản đó.
- Duy trì session affinity trong một khoảng thời gian.
- Trả lại giá trị vừa ghi từ trạng thái client hoặc cache phiên có kiểm soát.

Read-your-writes chỉ bảo đảm quan hệ giữa các thao tác của cùng client hoặc session. Nó không nhất thiết bảo đảm mọi client khác nhìn thấy thay đổi đó.

### 3.3. Monotonic reads

Monotonic reads bảo đảm rằng một client không quan sát trạng thái lùi về phiên bản cũ hơn trạng thái mà nó đã từng đọc. Nếu lần đọc đầu trả về phiên bản 12, lần đọc sau không được trả về phiên bản 10.

Mô hình này hữu ích khi người dùng di chuyển giữa các trang hoặc replica. Một ứng dụng có thể lưu phiên bản cao nhất đã quan sát và yêu cầu lần đọc tiếp theo không thấp hơn phiên bản đó.

Monotonic reads không đồng nghĩa với đọc mới nhất. Client có thể tiếp tục đọc phiên bản 12 dù hệ thống đã có phiên bản 15, miễn là không lùi về trước phiên bản 12.

### 3.4. Causal consistency

Causal consistency bảo đảm các thao tác có quan hệ nhân quả được quan sát theo cùng thứ tự bởi các client. Nếu thao tác B được thực hiện dựa trên kết quả của A, không nên để một client nhìn thấy B nhưng chưa nhìn thấy A.

Ví dụ, người dùng đăng một bài viết rồi một người khác bình luận dựa trên bài đó. Một client không nên nhìn thấy bình luận nhưng lại không thấy bài viết gốc nếu hệ thống cam kết causal consistency.

Các thao tác độc lập có thể được quan sát theo thứ tự khác nhau. Causal consistency vì vậy yếu hơn một thứ tự toàn cục cho tất cả thao tác, nhưng mạnh hơn eventual consistency đơn thuần.

Hệ thống có thể theo dõi quan hệ nhân quả bằng metadata như vector clock, version context hoặc dependency token. Việc truyền và lưu metadata làm tăng chi phí, nhưng có thể tránh phải phối hợp đồng bộ toàn cục cho mọi thao tác.

### 3.5. Sequential consistency

Sequential consistency yêu cầu kết quả có thể được giải thích như thể tất cả thao tác được thực hiện trong một thứ tự tuần tự chung, đồng thời giữ thứ tự thao tác của từng tiến trình/client.

Mô hình này không nhất thiết yêu cầu thứ tự tuần tự phải trùng với thời gian thực. Một thao tác hoàn tất trước khi thao tác khác bắt đầu có thể vẫn được sắp trong thứ tự toàn cục theo các quy tắc của mô hình, nhưng không có cam kết thời gian thực mạnh như linearizability.

### 3.6. Linearizability

Linearizability yêu cầu mỗi thao tác đọc/ghi có thể được xem như xảy ra tại một thời điểm duy nhất nằm giữa lúc thao tác bắt đầu và lúc hoàn tất. Nếu thao tác A hoàn tất trước khi thao tác B bắt đầu, thứ tự quan sát phải phản ánh A trước B.

Một cách hiểu thực tế là: khi hệ thống báo một lần ghi đã thành công theo hợp đồng linearizable, các lần đọc sau bắt đầu sau thời điểm hoàn tất đó phải quan sát trạng thái bao gồm lần ghi, theo cùng đối tượng và phạm vi bảo đảm.

Linearizability hữu ích với:

- Quyền truy cập và thu hồi quyền.
- Số dư hoặc trạng thái tài chính cần quy tắc thứ tự rõ ràng.
- Cấp phát định danh hoặc khóa duy nhất.
- Cấu hình điều khiển có ảnh hưởng tức thời.
- Điều phối leader hoặc metadata quan trọng.

Để cung cấp linearizability trong hệ phân tán, hệ thống thường cần điều phối, ví dụ thông qua leader và consensus. Chi phí này có thể tăng theo RTT giữa các nút và làm hệ thống không thể tiếp tục một số thao tác khi mất liên lạc với quorum.

### 3.7. Strong consistency là một thuật ngữ cần định nghĩa

Tài liệu sản phẩm thường dùng “strong consistency” để mô tả hành vi đọc thấy ghi mới nhất. Tuy nhiên, thuật ngữ này đôi khi được dùng không thống nhất. Khi thiết kế hoặc đánh giá một dịch vụ, cần hỏi rõ hợp đồng cụ thể: linearizability, sequential consistency, read-after-write, hay một bảo đảm khác.

Không nên chỉ dựa vào nhãn “strong” trong quảng cáo hoặc tài liệu ngắn. Cần xem phạm vi đối tượng, loại thao tác, session, điều kiện lỗi và cách hệ thống xử lý partition.

## 4. So sánh các bảo đảm theo hành vi quan sát

| Bảo đảm | Điều được cam kết | Điều không nhất thiết được cam kết |
|---|---|---|
| Eventual consistency | Các replica có thể hội tụ khi ngừng cập nhật và có đủ thời gian trao đổi | Bản đọc ngay sau ghi thấy giá trị mới |
| Read-your-writes | Client thấy thay đổi do chính mình ghi trong phạm vi session | Client khác thấy ngay thay đổi |
| Monotonic reads | Client không lùi về phiên bản cũ hơn đã quan sát | Mỗi lần đọc đều là phiên bản mới nhất |
| Causal consistency | Các thao tác có quan hệ nhân quả được quan sát đúng thứ tự | Mọi thao tác độc lập có một thứ tự toàn cục |
| Sequential consistency | Có một thứ tự tuần tự chung bảo toàn thứ tự của từng client | Thứ tự đó phải khớp với thời gian thực |
| Linearizability | Mọi thao tác có thể đặt vào thứ tự tuần tự phù hợp với thời gian thực | Không có độ trễ hoặc luôn phục vụ được khi partition |

Các mô hình này không phải một thang đo đơn giản cho mọi hệ thống. Một dịch vụ có thể cung cấp bảo đảm khác nhau cho từng API hoặc từng loại dữ liệu. Một số bảo đảm theo session có thể được xây trên hệ thống lưu trữ cuối cùng vẫn là eventual consistency.

## 5. Chi phí phối hợp trong hệ phân tán

Phối hợp (coordination) là việc các nút trao đổi thông tin và tuân theo quy tắc chung để đưa ra quyết định an toàn. Ví dụ: chờ replica xác nhận, chọn leader, đồng thuận về thứ tự ghi, xác minh lease hoặc cập nhật metadata dùng chung.

Phối hợp giúp tránh các trạng thái không hợp lệ, nhưng phải trả chi phí:

- **Độ trễ:** thao tác có thể cần thêm một hoặc nhiều vòng trao đổi mạng.
- **Thông lượng:** nút điều phối hoặc leader có thể trở thành điểm giới hạn.
- **Khả năng phục vụ khi lỗi:** nếu không đủ nút để đạt điều kiện an toàn, hệ thống có thể từ chối hoặc chờ.
- **Tài nguyên:** cần buffer, log, metadata và xử lý trạng thái.
- **Độ phức tạp:** cần xử lý timeout, retry, leader change, split-brain và các trường hợp thao tác có kết quả chưa rõ.
- **Chi phí vận hành:** nhiều vùng, replica và cơ chế đồng thuận làm tăng công sức quan sát, nâng cấp và khôi phục.

### 5.1. Chi phí vòng trao đổi mạng

Giả sử client gửi yêu cầu đến leader ở vùng A, còn quorum cần một replica ở vùng B. Thời gian hoàn tất có thể phụ thuộc vào thời gian leader gửi log, replica nhận và xác nhận, rồi leader phản hồi client.

Nếu RTT giữa A và B tăng, độ trễ ghi cũng có thể tăng. Nếu hệ thống cần nhiều vòng trao đổi để bầu leader hoặc đạt đồng thuận, tác động có thể lớn hơn.

Không nên cộng các RTT một cách máy móc: một số bước có thể chạy song song, một số bước phụ thuộc tuần tự. Nhưng mỗi lần chờ mạng trên đường tới kết quả đều có thể làm tăng latency.

### 5.2. Leader và nút điều phối

Một leader giúp tạo thứ tự ghi rõ ràng. Client gửi ghi đến leader; leader xác nhận theo quy tắc replication và đồng thuận. Cách này đơn giản hóa một số xung đột nhưng tạo phụ thuộc vào leader.

Khi leader lỗi, hệ thống cần phát hiện, bầu hoặc chọn leader mới. Trong thời gian chuyển đổi, một số thao tác có thể bị chậm hoặc từ chối. Nếu có nhiều vùng địa lý, việc chọn leader gần client có thể giảm RTT cho một số người dùng nhưng làm tăng chi phí phối hợp giữa vùng.

### 5.3. Quorum và xác nhận ghi

Một hệ thống quorum có thể yêu cầu một số replica xác nhận trước khi đọc hoặc ghi được xem là hoàn tất. Trong một mô hình đơn giản với N replica, R xác nhận đọc và W xác nhận ghi, điều kiện R + W > N giúp tập replica đọc và tập replica ghi có ít nhất một phần tử giao nhau.

Ví dụ, N = 3, R = 2 và W = 2. Một lần đọc hỏi hai replica; một lần ghi chờ hai replica xác nhận. Hai tập có ít nhất một replica chung theo mô hình tập hợp đơn giản.

Tuy nhiên, điều kiện R + W > N không tự nó bảo đảm linearizability. Kết quả còn phụ thuộc vào cách phiên bản được gắn, cách giải quyết xung đột, replica nào được đọc, quy tắc commit, failure model và việc có leader hoặc consensus hay không. Quorum là một thành phần của thiết kế, không phải một bảo đảm độc lập đủ dùng cho mọi hệ thống.

## 6. Độ mới và chi phí đọc từ replica hoặc cache

Đọc từ replica gần client hoặc cache thường nhanh hơn đọc từ leader ở xa. Đổi lại, bản sao hoặc cache có thể chưa nhận thay đổi mới nhất.

Các lựa chọn phổ biến:

- **Read from leader:** thường dễ bảo đảm đọc thấy các ghi đã commit theo thứ tự của leader, nhưng có thể tăng latency và tải lên leader.
- **Read from replica gần nhất:** giảm RTT, tăng phân tán tải, nhưng có thể trả về dữ liệu cũ.
- **Read-your-writes routing:** sau khi ghi, điều hướng client đến nơi đã quan sát phiên bản mới hoặc chuyển token phiên.
- **Quorum read:** đọc từ nhiều replica để đáp ứng một quy tắc phiên bản hoặc giao nhau cụ thể; tốn thêm mạng và xử lý.
- **Cache:** giảm truy cập storage gốc, nhưng cần chính sách hết hạn, invalidation và xử lý bản đọc cũ.

Không có lựa chọn nào tốt nhất cho mọi dữ liệu. Một dashboard có thể đọc replica gần nhất; trang quản lý quyền có thể cần đọc từ nguồn có bảo đảm mạnh hơn.

### 6.1. TTL không tự động bảo đảm freshness tuyệt đối

Cache TTL giới hạn thời gian một mục được xem là hợp lệ theo chính sách cache. Nhưng TTL không đồng nghĩa mọi người dùng chắc chắn thấy bản cập nhật trong đúng khoảng thời gian đó. Cache có thể không nhận được invalidation, refresh thất bại hoặc dữ liệu gốc đã cũ trước khi được cache.

Nếu yêu cầu freshness có giới hạn, cần xác định rõ điểm bắt đầu tính TTL, cách refresh, cách xử lý lỗi refresh, thời gian propagation và điều kiện phục vụ stale data. Có thể kết hợp TTL với version, invalidation, event notification và kiểm tra lại từ nguồn.

### 6.2. Stale-while-revalidate

Stale-while-revalidate là chính sách cho phép trả dữ liệu cache cũ trong khi nền tảng làm mới dữ liệu. Cách này giảm thời gian chờ và tránh nhiều client cùng gây tải lên nguồn dữ liệu.

Nó phù hợp với nội dung ít nhạy cảm với độ cũ. Với dữ liệu quyền truy cập, số dư hoặc trạng thái giao dịch, trả stale data có thể gây hậu quả lớn. Cần đặt chính sách theo từng loại dữ liệu thay vì áp dụng chung.

## 7. Thời gian, đồng hồ và thứ tự sự kiện

Trong hệ phân tán, timestamp không phải lúc nào cũng cho biết chính xác thứ tự nhân quả. Mỗi máy có đồng hồ riêng, có thể lệch nhau do drift, cấu hình đồng bộ hoặc gián đoạn.

### 7.1. Đồng hồ vật lý

Đồng hồ wall-clock thường dùng để hiển thị thời điểm và lưu timestamp. NTP hoặc PTP giúp đồng bộ đồng hồ giữa các máy, nhưng không bảo đảm tất cả đồng hồ luôn giống nhau tuyệt đối.

Khi đồng hồ máy A nhanh hơn máy B, một sự kiện xảy ra sau ở B có thể mang timestamp nhỏ hơn sự kiện trước ở A. Do đó, last-write-wins dựa đơn thuần vào timestamp có thể chọn sai bản cập nhật nếu không tính đến sai số và quy tắc tie-break.

Đồng hồ đơn điệu (monotonic clock) phù hợp để đo thời lượng trong một tiến trình hoặc một máy vì nó không bị lùi theo điều chỉnh đồng hồ lịch. Nhưng giá trị monotonic từ hai máy khác nhau không thể so sánh trực tiếp như timestamp toàn cục.

### 7.2. Đồng hồ logic và quan hệ nhân quả

Lamport clock gán số logic tăng dần cho sự kiện. Khi một tiến trình gửi thông điệp, nó gửi kèm giá trị đồng hồ; tiến trình nhận cập nhật đồng hồ dựa trên giá trị nhận được. Nếu A xảy ra trước B theo quan hệ nhân quả, Lamport timestamp của A sẽ nhỏ hơn timestamp của B.

Tuy nhiên, chiều ngược lại không đúng: timestamp nhỏ hơn không chứng minh hai sự kiện có quan hệ nhân quả. Hai sự kiện độc lập vẫn có thể có thứ tự Lamport.

Vector clock lưu một vector đếm theo tiến trình hoặc replica. So sánh vector có thể giúp xác định một phiên bản có quan hệ nhân quả trước phiên bản khác hay hai phiên bản là concurrent. Đổi lại, metadata có thể tăng theo số replica hoặc thành viên cần theo dõi.

Hybrid Logical Clock kết hợp thành phần thời gian vật lý và logic, giúp tạo timestamp gần với thời gian thực trong khi vẫn giữ một số tính chất thứ tự hữu ích. Cơ chế này không thay thế việc xác định mô hình nhất quán và không làm cho đồng hồ vật lý trở nên hoàn hảo.

### 7.3. Không dùng timestamp làm thay thế cho giao thức phối hợp

Nếu nghiệp vụ yêu cầu duy nhất một người thắng trong cuộc đua cập nhật, timestamp không đủ để bảo đảm. Hệ thống cần cơ chế nguyên tử như compare-and-swap, transaction, khóa, leader hoặc consensus tùy phạm vi.

Timestamp hữu ích cho quan sát, audit, sắp xếp gần đúng và phát hiện độ trễ. Nhưng khi cần một quyết định nhất quán, hãy dùng cơ chế được thiết kế để điều phối quyết định đó.

## 8. Chọn bảo đảm theo yêu cầu nghiệp vụ

Một hệ thống thường có nhiều loại dữ liệu với mức rủi ro khác nhau. Thay vì chọn một mô hình cho toàn bộ ứng dụng, hãy phân loại theo hậu quả khi dữ liệu cũ hoặc xung đột.

| Loại dữ liệu / chức năng | Hậu quả khi dữ liệu cũ | Bảo đảm có thể cân nhắc |
|---|---|---|
| Số dư, chuyển tiền | Có thể chi tiêu vượt số dư hoặc ghi nhận sai giao dịch | Transaction và thứ tự ghi mạnh; thường cần linearizable hoặc cơ chế tương đương theo nghiệp vụ |
| Quyền truy cập, thu hồi quyền | Người dùng tiếp tục được phép sau khi quyền đã bị thu hồi | Đọc có bảo đảm mạnh hoặc chính sách cache/invalidation có giới hạn rất rõ |
| Tồn kho và đặt chỗ | Có thể bán vượt số lượng hoặc đặt trùng | Atomic update, transaction, reservation hoặc điều phối theo khóa tài nguyên |
| Cấu hình hệ thống | Client có thể chạy với cấu hình cũ | Versioned config, read-your-writes; mức mạnh hơn cho cấu hình an toàn quan trọng |
| Hồ sơ người dùng | Có thể hiển thị thông tin cũ trong thời gian ngắn | Read-your-writes và eventual propagation có thể đủ |
| Feed, lượt thích | Có thể chậm cập nhật hoặc thứ tự hiển thị khác nhau | Eventual hoặc causal consistency tùy yêu cầu |
| Dashboard phân tích | Số liệu có thể trễ so với sự kiện | Bounded staleness hoặc freshness SLO |
| Telemetry | Một số mẫu có thể đến trễ hoặc sai thứ tự | Eventual ingestion, sequence number và xử lý trùng |

Các bảo đảm cần được mô tả cụ thể trong API và tài liệu vận hành. Ví dụ: “sau khi cập nhật cấu hình thành công, client ghi nhận version 42; mọi lần đọc trong session này phải trả version ít nhất 42” là một hợp đồng rõ hơn “cấu hình luôn mới”.

## 9. CAP và lựa chọn khi mạng bị phân vùng

Định lý CAP mô tả một giới hạn trong hệ phân tán: khi xảy ra network partition, một hệ thống không thể đồng thời bảo đảm mọi yêu cầu đều được phục vụ (availability theo định nghĩa CAP) và bảo đảm consistency mạnh theo nghĩa mọi thao tác đọc/ghi quan sát một thứ tự nhất quán phù hợp.

Điều này không có nghĩa trong mọi tình huống bình thường hệ thống chỉ được chọn hai trong ba thuộc tính. Partition là tình huống mạng bị chia cắt; khi nó xảy ra, thiết kế phải quyết định có tiếp tục phục vụ một số yêu cầu hay từ chối/chờ để giữ bảo đảm nhất quán.

- Hệ thống ưu tiên consistency mạnh có thể từ chối hoặc chờ thao tác nếu không liên lạc được với quorum hoặc leader.
- Hệ thống ưu tiên availability trong partition có thể tiếp tục nhận thao tác ở nhiều phía, nhưng phải xử lý xung đột và hội tụ sau đó.
- Một hệ thống có thể chọn chính sách khác nhau theo API hoặc loại dữ liệu.

Trong điều kiện không có partition, vẫn tồn tại trade-off giữa latency và consistency. Một lần đọc từ replica gần có thể nhanh hơn nhưng cũ hơn; một lần ghi chờ xác nhận liên vùng có thể an toàn hơn nhưng chậm hơn. Vì vậy, khi đánh giá hệ thống đa vùng, cần xem cả chi phí khi hoạt động bình thường lẫn hành vi khi có lỗi.

## 10. Các kỹ thuật giảm chi phí phối hợp

Có thể giảm số lần phối hợp hoặc giới hạn phạm vi phối hợp, nhưng mỗi kỹ thuật cần nêu rõ bảo đảm nào bị thay đổi.

### 10.1. Batch và group commit

Gom nhiều thao tác ghi vào một lần flush hoặc một lần trao đổi có thể chia sẻ chi phí I/O và mạng. Điều này tăng thông lượng, nhưng thao tác đầu tiên trong batch phải chờ các thao tác sau hoặc timeout gom nhóm.

Batching phù hợp với log, telemetry và ingest dữ liệu. Với thao tác tương tác, cần giới hạn thời gian chờ và tách các giao dịch cần phản hồi nhanh.

### 10.2. Đọc cục bộ và cache

Đọc từ cache hoặc replica gần client giảm RTT và tải nguồn. Cần chấp nhận stale data hoặc trả chi phí invalidation/validation để bảo đảm độ mới.

Có thể dùng cache cho dữ liệu công khai, còn dữ liệu nhạy cảm đọc qua đường có bảo đảm mạnh hơn. Phân chia này giúp tránh chi phí phối hợp mạnh trên toàn bộ workload.

### 10.3. Partitioning và sharding

Chia dữ liệu thành các partition giúp nhiều nhóm thao tác độc lập tiến hành song song. Nếu mỗi giao dịch chỉ tác động một partition, hệ thống có thể tránh phối hợp giữa nhiều shard.

Tuy nhiên, giao dịch chạm nhiều partition cần cơ chế phối hợp bổ sung, ví dụ distributed transaction hoặc saga. Chọn khóa phân vùng tốt giúp giảm hot partition và hạn chế các thao tác xuyên vùng.

### 10.4. Optimistic concurrency control

Thay vì khóa trước khi cập nhật, ứng dụng đọc một version rồi ghi với điều kiện version chưa thay đổi. Ví dụ, cập nhật chỉ thành công nếu version hiện tại vẫn là 17. Nếu một client khác đã cập nhật, thao tác thất bại và client phải đọc lại, hợp nhất hoặc thử lại.

Cách này giảm thời gian giữ khóa khi xung đột hiếm, nhưng có thể gây nhiều lần retry khi tải cạnh tranh cao. Cần đặt giới hạn retry và xử lý xung đột ở tầng nghiệp vụ.

### 10.5. CRDT và hợp nhất có tính giao hoán

Conflict-free Replicated Data Types (CRDT) được thiết kế để các cập nhật có thể hợp nhất theo quy tắc toán học bảo đảm hội tụ khi các replica nhận đủ cập nhật, dưới các giả định của kiểu dữ liệu.

CRDT phù hợp với một số bộ đếm, tập hợp hoặc trạng thái cộng tác. Nhưng không phải mọi quy tắc nghiệp vụ đều biểu diễn được thành CRDT. Ví dụ, chuyển tiền giữa hai tài khoản cần bảo đảm tổng tiền và tính nguyên tử; không thể chỉ cộng độc lập ở hai replica rồi hợp nhất tùy ý mà giữ mọi bất biến.

### 10.6. Asynchronous workflow và saga

Một quy trình nghiệp vụ dài có thể được tách thành nhiều bước bất đồng bộ. Saga mô hình hóa chuỗi hành động và hành động bù trừ khi một bước thất bại. Cách này tránh giữ một transaction phân tán mở trong thời gian dài.

Saga không tạo ra một transaction ACID toàn cục. Trong khoảng giữa các bước, trạng thái trung gian có thể được nhìn thấy. API cần mô tả trạng thái như pending, confirmed, failed hoặc compensating và tránh hứa rằng mọi thay đổi có hiệu lực đồng thời.

## 11. Tình huống minh họa

### 11.1. Cập nhật hồ sơ người dùng

Người dùng đổi tên thành “An”. Dịch vụ ghi vào leader và trả thành công. Trang hồ sơ ngay sau đó đọc từ replica gần nhất nhưng replica chưa áp dụng thay đổi, nên hiển thị tên cũ.

Nếu sản phẩm yêu cầu người dùng luôn thấy thay đổi của chính mình, có thể dùng read-your-writes: trả lại giá trị vừa ghi, đọc từ leader hoặc dùng version token để chờ replica đạt phiên bản yêu cầu. Các trang công khai có thể cập nhật dần theo eventual consistency.

### 11.2. Đặt chỗ cuối cùng

Hai khách hàng cùng đặt chỗ cuối cùng tại hai vùng khác nhau. Nếu cả hai replica nhận ghi độc lập rồi hội tụ bằng last-write-wins, hệ thống có thể chỉ giữ một bản ghi nhưng đã xác nhận hai đơn đặt chỗ.

Nghiệp vụ này cần kiểm soát bất biến “không cấp quá một chỗ”. Có thể dùng một leader hoặc transaction nguyên tử cho tài nguyên đó, reservation có thời hạn, hoặc một cơ chế điều phối khác. Đổi lại, khi mất liên lạc với nút điều phối, một số yêu cầu có thể phải chờ hoặc thất bại.

### 11.3. Dashboard theo dõi hệ thống

Dashboard hiển thị CPU, số request và hàng đợi. Dữ liệu chậm 10–30 giây vẫn có ích vì người vận hành quan tâm xu hướng và cảnh báo hơn là thứ tự tuyệt đối từng mẫu. Pipeline có thể ingest bất đồng bộ, gom batch và đọc từ replica hoặc cache.

Nếu dashboard dùng dữ liệu trễ, giao diện nên hiển thị thời điểm cập nhật gần nhất hoặc trạng thái freshness. Khi số liệu quá cũ, nên đánh dấu stale thay vì hiển thị như thể đó là trạng thái hiện tại.

## 12. Quan sát và kiểm thử độ mới

Không thể quản lý freshness nếu hệ thống không đo được nó. Một số chỉ số cần theo dõi:

- Replication lag theo thời gian và theo replica.
- Apply lag hoặc khoảng cách giữa log nhận và log đã áp dụng.
- Tuổi dữ liệu cache và tỷ lệ cache hit.
- Thời gian từ lúc commit đến lúc client quan sát được phiên bản mới.
- Số lần đọc bị chuyển sang leader hoặc phải chờ replica.
- Tỷ lệ retry, timeout và xung đột cập nhật.
- Tỷ lệ lỗi khi không đủ quorum hoặc leader thay đổi.
- p50, p95 và p99 latency cho từng loại thao tác.

Nên đo ở nhiều điểm. Timestamp do client gửi có thể lệch với server; version hoặc offset log thường phù hợp hơn để đo tiến độ giữa các replica. Nếu cần đo end-to-end latency qua nhiều máy, phải tính đến đồng bộ đồng hồ và sai số đo.

### 12.1. Kiểm thử hành vi nhất quán

Các bài kiểm thử cần mô phỏng:

- Ghi thành công rồi đọc ngay từ replica khác.
- Hai client cập nhật cùng một đối tượng.
- Mạng bị phân vùng giữa các replica.
- Leader lỗi trong lúc ghi hoặc sau khi commit nhưng trước khi phản hồi client.
- Replica chậm apply hoặc khởi động lại từ log.
- Cache giữ dữ liệu cũ sau khi nguồn đã cập nhật.
- Retry sau timeout khi kết quả thao tác đầu tiên chưa rõ.
- Đồng hồ các máy lệch nhau hoặc bị điều chỉnh.

Cần kiểm tra cả trường hợp client không biết thao tác đã thành công hay chưa. Ví dụ, server commit giao dịch nhưng phản hồi bị mất; client retry có thể tạo giao dịch trùng nếu API không có idempotency key hoặc cơ chế xác định kết quả.

### 12.2. Xây dựng freshness SLO

Một freshness SLO nên định nghĩa:

- Đối tượng hoặc loại dữ liệu được đo.
- Điểm bắt đầu: commit, event accepted hay thời điểm nguồn tạo dữ liệu.
- Điểm kết thúc: replica apply, API trả dữ liệu mới hay người dùng nhìn thấy thay đổi.
- Ngưỡng tuổi dữ liệu cho phép.
- Percentile và khoảng thời gian đánh giá.
- Hành vi khi vượt ngưỡng: cảnh báo, trả stale marker, chuyển sang nguồn khác hay từ chối yêu cầu.

Ví dụ: “99% thay đổi trạng thái hồ sơ được phản ánh trong các lần đọc công khai trong vòng 5 giây” là một SLO có thể đo. Nó khác với bảo đảm read-your-writes vốn có thể yêu cầu mỗi lần đọc trong session nhìn thấy phiên bản vừa ghi.

## 13. Những nhầm lẫn thường gặp

- **Eventual consistency có nghĩa dữ liệu sẽ mới sau một thời gian cố định:** không đúng nếu không có giới hạn hội tụ được cam kết.
- **Read-your-writes nghĩa là mọi người đều thấy ghi mới:** nó thường chỉ áp dụng cho client hoặc session thực hiện ghi.
- **Monotonic reads luôn trả dữ liệu mới nhất:** nó chỉ ngăn client lùi về phiên bản cũ hơn đã quan sát.
- **Causal consistency tạo một thứ tự toàn cục cho mọi thao tác:** các thao tác độc lập vẫn có thể được quan sát theo thứ tự khác nhau.
- **Linearizability không có độ trễ:** nó quy định thứ tự quan sát, còn độ trễ vẫn phụ thuộc mạng, lưu trữ và phối hợp.
- **Quorum R + W > N tự bảo đảm linearizability:** còn phụ thuộc giao thức, phiên bản, commit và xử lý lỗi.
- **TTL bảo đảm cache luôn mới:** TTL chỉ là một phần của chính sách cache; invalidation, refresh và nguồn dữ liệu cũng quan trọng.
- **Timestamp lớn hơn nghĩa là sự kiện xảy ra sau:** đồng hồ vật lý có thể lệch và không biểu diễn đầy đủ quan hệ nhân quả.
- **CAP là chọn hai trong ba trong mọi tình huống:** giới hạn CAP tập trung vào hành vi khi có network partition.
- **CRDT giải quyết mọi xung đột nghiệp vụ:** chỉ một số loại trạng thái và phép cập nhật phù hợp với mô hình CRDT.

## 14. Checklist lựa chọn bảo đảm

Trước khi chọn kiến trúc lưu trữ hoặc mô hình nhất quán, hãy trả lời:

- [ ] Dữ liệu có thể cũ tối đa bao lâu trước khi gây hậu quả?
- [ ] Yêu cầu freshness tính từ lúc tạo, nhận, commit hay áp dụng dữ liệu?
- [ ] Client có cần read-your-writes hoặc monotonic reads không?
- [ ] Các thao tác có quan hệ nhân quả cần được quan sát theo thứ tự nào?
- [ ] Có bất biến nào không được vi phạm, ví dụ số dư không âm hoặc không đặt trùng?
- [ ] Có thể chấp nhận từ chối hoặc chờ khi mất liên lạc với quorum không?
- [ ] Đọc từ replica gần hoặc cache có làm thay đổi quyết định nghiệp vụ không?
- [ ] Có thể partition dữ liệu để giảm phối hợp xuyên shard không?
- [ ] Có thể dùng cập nhật bất đồng bộ, batching hoặc CRDT cho phần dữ liệu phù hợp không?
- [ ] Hệ thống có đo replication lag, cache age, conflict, retry và latency percentile không?
- [ ] API có mô tả rõ phiên bản, trạng thái pending và kết quả retry không?
- [ ] Đã kiểm thử partition, timeout, leader failover và phản hồi bị mất chưa?

## 15. Kết luận

Độ mới dữ liệu mô tả mức gần với trạng thái hiện tại mà client quan sát; tính nhất quán mô tả những quy tắc về thứ tự và kết quả đọc ghi mà hệ thống cam kết. Sao chép, cache và phân tán theo vùng giúp tăng khả năng mở rộng, nhưng tạo độ trễ và khả năng các client nhìn thấy phiên bản khác nhau.

Bảo đảm mạnh như linearizability thường cần phối hợp nhiều hơn và có thể làm tăng latency hoặc hạn chế phục vụ khi mạng bị phân vùng. Bảo đảm yếu hơn như eventual consistency, read-your-writes hoặc causal consistency có thể giảm chi phí cho những workload phù hợp, nhưng đòi hỏi ứng dụng hiểu và xử lý dữ liệu cũ hoặc xung đột.

Lựa chọn đúng không phải là luôn dùng mức mạnh nhất hay yếu nhất. Hãy bắt đầu từ bất biến nghiệp vụ, mức độ cũ có thể chấp nhận, phạm vi người dùng và hành vi khi lỗi; sau đó chọn mô hình nhất quán, cơ chế cache/replication và SLO có thể đo được.
