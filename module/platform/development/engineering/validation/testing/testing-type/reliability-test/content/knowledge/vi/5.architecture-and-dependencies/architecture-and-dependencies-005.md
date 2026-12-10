# Quan hệ nối tiếp, song song và dự phòng trong luồng xử lý

## Mục tiêu

Một hành trình nghiệp vụ thường đi qua nhiều thành phần: gateway, dịch vụ ứng dụng, cơ sở dữ liệu, cache, message broker, worker và nhà cung cấp bên ngoài. Cách các thành phần phụ thuộc lẫn nhau quyết định một lỗi cục bộ có làm gián đoạn toàn bộ hành trình hay không.

Ba kiểu quan hệ kiến trúc thường gặp là:

- **Nối tiếp (serial):** bước sau cần kết quả của bước trước. Một thành phần trọng yếu không hoạt động có thể làm toàn bộ luồng dừng.
- **Song song (parallel):** nhiều nhánh được thực hiện đồng thời. Kết quả cuối phụ thuộc vào việc cần tất cả nhánh, một số nhánh hay chỉ một nhánh.
- **Dự phòng (redundancy):** có nhiều thành phần hoặc đường đi có thể thay thế nhau khi một thành phần gặp lỗi. Hiệu quả dự phòng phụ thuộc vào khả năng phát hiện, chuyển đổi, đồng bộ dữ liệu và tránh lỗi chung.

Bài học thuộc chương **Kiến trúc và dependency** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Mục tiêu là đọc được cấu trúc phụ thuộc trong một luồng xử lý, xác định thành phần nằm trên đường găng, hiểu cách lỗi lan truyền và thiết kế kiểm thử cho các nhánh nối tiếp, song song và dự phòng. Nội dung cũng liên hệ cấu trúc kiến trúc với SLI/SLO, fault injection, failover và bằng chứng phục hồi.

## 1. Mô hình hóa luồng xử lý trước khi kiểm thử

Trước khi chọn kịch bản fault injection, hãy mô tả hành trình nghiệp vụ từ điểm bắt đầu đến kết quả cuối. Một sơ đồ thành phần chỉ liệt kê service name chưa đủ; cần thể hiện thứ tự gọi, dữ liệu đi qua, điều kiện phụ thuộc và hành vi khi một bước không hoàn tất.

Ví dụ luồng đặt hàng:

~~~text
Người mua
   |
   v
API Gateway
   |
   v
Order Service
   |
   +----> Inventory Service
   |
   +----> Payment Service
   |
   v
Order Database
   |
   v
Confirmation Event -> Message Broker -> Notification Worker
~~~

Sơ đồ trên chỉ thể hiện các thành phần chính, chưa nói rõ inventory và payment chạy tuần tự hay song song, việc ghi đơn xảy ra trước hay sau thanh toán, hoặc thông báo có phải điều kiện để đơn được xác nhận hay không. Các chi tiết đó quyết định ý nghĩa của lỗi.

Với mỗi bước, ghi lại:

- **Đầu vào:** request, event, bản ghi hoặc kết quả từ bước trước.
- **Đầu ra:** dữ liệu hoặc trạng thái mà bước sau cần.
- **Kiểu gọi:** đồng bộ, bất đồng bộ, event-driven, polling hoặc batch.
- **Điều kiện hoàn tất:** response thành công, commit dữ liệu, ACK message hay trạng thái nghiệp vụ cuối.
- **Deadline:** thời gian tối đa bước được phép tiêu tốn.
- **Chính sách lỗi:** retry, fallback, từ chối, chờ, bù trừ hoặc failover.
- **Tác động nghiệp vụ:** điều gì xảy ra nếu bước không hoàn tất hoặc kết quả không đáng tin cậy.

Một dependency map tốt cũng ghi rõ chiều phụ thuộc. Nếu Order Service gọi Payment Service, Order Service phụ thuộc vào khả năng đáp ứng của Payment Service. Nếu Payment Service lại gọi một dịch vụ xác thực bên ngoài, sự cố có thể lan qua nhiều lớp.

### Phân biệt dependency trực tiếp và gián tiếp

- **Trực tiếp:** thành phần được gọi hoặc truy cập ngay trong bước hiện tại, chẳng hạn API gọi database.
- **Gián tiếp:** thành phần nằm phía sau một dependency khác, chẳng hạn API gọi Order Service, rồi Order Service gọi Payment Service.
- **Hạ tầng dùng chung:** DNS, mạng, identity provider, secrets service, storage hoặc nền tảng container có thể ảnh hưởng nhiều nhánh cùng lúc.

Không nên chỉ liệt kê các dịch vụ trong cùng một repository. Dependency có thể nằm ngoài ranh giới tổ chức hoặc ngoài quyền kiểm soát của nhóm, nhưng vẫn tác động đến SLI của hành trình.

## 2. Quan hệ nối tiếp: một bước trọng yếu chặn cả luồng

### Đặc điểm

Trong quan hệ nối tiếp, bước sau chỉ có thể tiếp tục khi bước trước trả về kết quả cần thiết. Ví dụ:

~~~text
Request
   |
   v
Authenticate
   |
   v
Validate input
   |
   v
Read account
   |
   v
Authorize transaction
   |
   v
Commit transaction
   |
   v
Return result
~~~

Nếu một bước bắt buộc thất bại, toàn bộ request có thể thất bại. Nếu mỗi bước đều có thời gian xử lý, tổng latency của luồng thường là tổng thời gian các bước cộng với overhead điều phối:

\[
T_{\text{flow}} = \sum_{i=1}^{n} T_i + T_{\text{overhead}}
\]

Trong đó \(T_i\) là thời gian của từng bước nối tiếp. Deadline của toàn luồng phải đủ lớn cho các bước cần thiết nhưng vẫn nằm trong giới hạn người dùng chấp nhận.

### Độ tin cậy của chuỗi nối tiếp

Nếu mọi bước đều bắt buộc và các sự kiện lỗi độc lập, xác suất thành công của chuỗi có thể ước lượng bằng tích xác suất thành công từng bước:

\[
R_{\text{series}} = \prod_{i=1}^{n} R_i
\]

Ví dụ minh họa: một hành trình có ba dependency bắt buộc, mỗi dependency có xác suất đáp ứng là 99,9% trong cùng cửa sổ và theo cùng định nghĩa. Nếu giả định độc lập, độ tin cậy của chuỗi là:

\[
0,999 \times 0,999 \times 0,999 \approx 99,7003\%
\]

Điều này cho thấy nhiều dependency bắt buộc có thể làm độ tin cậy tổng thể thấp hơn từng thành phần. Tuy nhiên, phép nhân chỉ là mô hình gần đúng khi giả định độc lập và các tỷ lệ được đo tương thích. Nếu các thành phần cùng phụ thuộc một mạng, một vùng hoặc một identity provider, lỗi có tương quan và phép tính đơn giản có thể đánh giá quá lạc quan.

### Nhận diện đường găng

Đường găng (critical path) là chuỗi bước quyết định thời gian sớm nhất để hoàn tất luồng. Trong một workflow có cả nối tiếp và song song, đường găng gồm các bước nối tiếp cộng với nhánh song song chậm nhất tại điểm cần chờ.

Một dependency có thể không chiếm nhiều CPU nhưng vẫn nằm trên đường găng nếu mọi giao dịch đều phải chờ nó. Ví dụ, dịch vụ xác thực ngoài chỉ mất 100 ms trong điều kiện bình thường, nhưng khi nó chậm 5 giây thì mọi thao tác thanh toán đều bị kéo dài.

Để xác định đường găng:

1. Ghi lại các bước và quan hệ phụ thuộc.
2. Đo duration từng bước bằng trace hoặc timestamp có độ tin cậy.
3. Xác định điểm nào phải chờ kết quả của điểm nào.
4. Tính deadline còn lại khi request chuyển qua từng bước.
5. Thử làm chậm hoặc dừng từng dependency và quan sát tác động lên latency tổng.
6. Xác minh có bước nào được thực hiện ngoài đường găng nhưng vẫn làm cạn tài nguyên của đường găng hay không.

### Rủi ro của quan hệ nối tiếp

- Một dependency bắt buộc không khả dụng làm toàn bộ luồng thất bại.
- Timeout của từng bước cộng dồn vượt deadline tổng.
- Retry ở nhiều lớp làm số lần gọi tăng theo cấp số nhân.
- Một dependency chậm giữ connection hoặc thread, khiến bước khác cũng bị ảnh hưởng.
- Kết quả một bước đã commit nhưng bước tiếp theo thất bại, tạo trạng thái nghiệp vụ dở dang.
- Không có cách truy vấn kết quả khi response bị mất sau commit.

### Biện pháp thiết kế và kiểm thử

- Truyền deadline hoặc thời gian còn lại qua các lớp.
- Đặt timeout theo đặc tính của từng dependency.
- Giới hạn retry và dùng backoff có jitter.
- Bảo đảm idempotency cho thao tác có tác dụng phụ.
- Xác định trạng thái trung gian và cơ chế bù trừ nếu workflow nhiều bước.
- Tạo SLI cho từng dependency và cho toàn hành trình.
- Dùng trace để xác định bước chậm, không chỉ nhìn latency tổng.

Ví dụ, nếu một giao dịch có deadline 2 giây và đã dùng 1,4 giây ở gateway, xác thực và đọc tài khoản, bước ghi giao dịch chỉ còn 600 ms. Không nên để bước ghi tự chờ thêm 2 giây vì caller đã hết deadline; cần truyền deadline còn lại hoặc một ngân sách thời gian rõ ràng.

## 3. Quan hệ song song: nhiều nhánh cùng tham gia một kết quả

### Đặc điểm

Trong luồng song song, nhiều nhánh được kích hoạt đồng thời. Cách hệ thống tổng hợp kết quả xác định điều kiện hoàn tất.

~~~text
                  +--> Check inventory --+
Request -> Order -+                       +--> Aggregate -> Result
                  +--> Calculate shipping+
                  |                       |
                  +--> Validate promotion+
~~~

Nếu hệ thống cần kết quả của tất cả nhánh, thời gian hoàn tất thường do nhánh chậm nhất quyết định:

\[
T_{\text{parallel-all}} \approx \max(T_1, T_2, \ldots, T_n) + T_{\text{overhead}}
\]

Chạy song song có thể giảm latency so với gọi nối tiếp, nhưng mở rộng bề mặt lỗi: mỗi nhánh có thể thất bại hoặc trả kết quả sai. Nếu tất cả nhánh đều bắt buộc và độc lập, xác suất thành công của điểm tổng hợp cũng là tích xác suất thành công của các nhánh.

Nếu chỉ cần một số nhánh hoặc một số lượng kết quả tối thiểu, điều kiện hoàn tất khác đi. Ví dụ, trang tổng quan có thể hiển thị dữ liệu từ 3 trong 4 nguồn và đánh dấu nguồn còn thiếu; một quy trình quorum có thể chỉ cần đủ số replica xác nhận.

### Các chính sách tổng hợp thường gặp

| Chính sách | Điều kiện hoàn tất | Rủi ro cần kiểm tra |
|---|---|---|
| All-of | Tất cả nhánh bắt buộc thành công | Một nhánh lỗi làm cả luồng thất bại |
| Any-of | Chỉ cần một nhánh thành công | Kết quả có thể khác nhau tùy nhánh thắng |
| At-least-k | Cần tối thiểu k nhánh thành công | Thiếu nhánh có thể ảnh hưởng độ mới hoặc độ chính xác |
| Best-effort | Trả kết quả từ nhánh có sẵn, ghi nhận phần thiếu | Người dùng có thể hiểu nhầm kết quả một phần là đầy đủ |
| First-success | Chọn kết quả hợp lệ đầu tiên | Nhánh chậm có thể tiếp tục chạy và tiêu tốn tài nguyên |
| First-response | Chọn phản hồi đầu tiên bất kể chất lượng | Có thể chọn dữ liệu lỗi hoặc cũ nếu không kiểm tra nội dung |

Không nên dùng từ “song song” như thể mọi nhánh đều có vai trò như nhau. Hãy ghi rõ nhánh bắt buộc, nhánh tùy chọn, ngưỡng số lượng và cách xử lý kết quả đến muộn.

### Fan-out và fan-in

**Fan-out** là lúc một yêu cầu được phân tách thành nhiều lời gọi hoặc tác vụ. **Fan-in** là lúc các kết quả được tập hợp để tạo kết quả chung.

Fan-out làm tăng số request nội bộ. Nếu một API nhận 100 request/giây và mỗi request tạo 10 lời gọi tới các dependency, hệ thống có thể phát sinh khoảng 1.000 lời gọi/giây ở tầng sau, chưa tính retry. Tải này cần được tính vào capacity planning và kiểm thử quá tải.

Fan-in cần xác định:

- Thời gian chờ tối đa cho mỗi nhánh.
- Số nhánh tối thiểu để trả kết quả.
- Cách đánh dấu dữ liệu thiếu hoặc không mới.
- Có hủy nhánh còn lại khi đã đủ kết quả không.
- Nhánh bị hủy có thực sự dừng công việc hay vẫn chạy ở server.
- Cách tránh một nhánh chậm chiếm hết tài nguyên tổng hợp.

### Ví dụ: trang thông tin khách hàng

Một trang hiển thị hồ sơ, số dư, lịch sử giao dịch và gợi ý sản phẩm. Hồ sơ và số dư có thể là bắt buộc; gợi ý là tùy chọn. Nếu dịch vụ gợi ý chậm, trang vẫn nên hiển thị thông tin tài chính trọng yếu trong deadline đã đặt, đồng thời ghi nhận phần gợi ý chưa có.

Trong thiết kế kiểm thử, cần phân biệt:

- Nhánh bắt buộc lỗi: hành trình có thể phải thất bại hoặc trả trạng thái có kiểm soát.
- Nhánh tùy chọn lỗi: hành trình có thể thành công ở chế độ suy giảm.
- Nhánh trả dữ liệu cũ: có thể chấp nhận với gợi ý nhưng không chấp nhận với số dư.
- Nhánh trả kết quả muộn: kết quả đến sau khi trang đã hoàn tất có bị bỏ qua an toàn không?

## 4. Quan hệ dự phòng: nhiều thành phần có thể thay thế nhau

### Khái niệm

Dự phòng (redundancy) cung cấp nhiều instance, replica, đường mạng, vùng triển khai hoặc nhà cung cấp để hệ thống tiếp tục hoạt động khi một thành phần gặp lỗi.

Dự phòng có thể ở nhiều lớp:

- Nhiều instance ứng dụng sau load balancer.
- Primary và replica của database.
- Nhiều broker node hoặc replica partition.
- Hai đường mạng hoặc hai zone.
- Nhiều DNS resolver hoặc endpoint.
- Nhà cung cấp chính và nhà cung cấp thay thế.
- Nhiều worker xử lý cùng một loại task.

Có nhiều thành phần không tự động đồng nghĩa có dự phòng hữu ích. Chúng phải có đủ năng lực, dữ liệu và quyền truy cập để thay thế nhau; cơ chế phát hiện và chuyển đổi phải hoạt động; các node không được cùng chịu một lỗi chung có thể làm mất toàn bộ nhóm.

### Mô hình active-passive

Trong active-passive, một thành phần phục vụ chính và thành phần còn lại ở trạng thái chờ hoặc đồng bộ để tiếp quản.

~~~text
Traffic -> Load Balancer -> Primary
                            |
                            | replication / state sync
                            v
                         Standby

Khi primary lỗi:
Traffic -> Load Balancer -> Standby (đã được promote)
~~~

Cần kiểm tra:

- Standby có đủ tài nguyên và cấu hình không?
- Dữ liệu được đồng bộ tới đâu?
- Thời gian phát hiện và promote có nằm trong RTO không?
- Có ngăn primary cũ tiếp tục ghi sau khi standby được promote không?
- Client có kết nối lại được và xử lý request đang dở an toàn không?
- Khi primary trở lại, dữ liệu có được đồng bộ và failback có kiểm soát không?

Active-passive thường dễ hiểu hơn nhưng có thể tồn tại standby chưa được kiểm tra dưới tải thật. Nếu standby không được diễn tập định kỳ, lỗi cấu hình hoặc quyền truy cập có thể chỉ lộ ra lúc failover.

### Mô hình active-active

Trong active-active, nhiều thành phần cùng phục vụ traffic. Có thể triển khai trong một vùng hoặc nhiều vùng.

~~~text
                 +--> Instance A
Traffic -> LB ---+
                 +--> Instance B
                 |
                 +--> Instance C
~~~

Cần xác minh:

- Load balancer phân phối traffic đúng và loại node lỗi.
- Mỗi node có thể chịu phần tải tăng thêm khi node khác mất.
- Session, cache và trạng thái chia sẻ được xử lý đúng.
- Dữ liệu ghi đồng thời không gây xung đột hoặc mất cập nhật.
- Một node chậm không kéo dài toàn bộ request nếu có thể chọn node khác.
- Việc loại và đưa node trở lại pool không gây dao động.

Active-active tăng khả năng chịu lỗi instance nhưng không giải quyết tự động các lỗi dữ liệu, dependency dùng chung hoặc vùng lỗi chung.

### Ước lượng độ tin cậy của hệ dự phòng

Nếu hai thành phần có cùng xác suất sẵn sàng \(R\), lỗi độc lập và chỉ cần một thành phần hoạt động, độ tin cậy lý tưởng của cấu hình song song là:

\[
R_{\text{parallel}} = 1 - (1-R_1)(1-R_2)
\]

Nếu \(R_1 = R_2 = 0,99\), mô hình lý tưởng cho:

\[
1 - (0,01 \times 0,01) = 0,9999
\]

Tuy nhiên, con số này chỉ đúng dưới các giả định mạnh: lỗi độc lập, chuyển đổi tức thời và hoàn hảo, không có lỗi chung, không có thiếu năng lực và trạng thái dữ liệu luôn dùng được. Trong thực tế, cần tính đến:

- Lỗi chung do cùng vùng, nguồn điện, mạng, DNS hoặc cấu hình.
- Cả hai replica cùng nhận dữ liệu sai.
- Standby không đủ capacity.
- Failover chậm hoặc không phát hiện được lỗi.
- Split-brain hoặc xung đột quyền ghi.
- Dữ liệu chưa kịp replicate trước khi primary mất.
- Quy trình failback gây lỗi lần thứ hai.

Vì vậy, không nên lấy công thức dự phòng lý tưởng làm bằng chứng rằng hệ thống đạt SLO. Cần diễn tập chuyển đổi và đối soát dữ liệu thực tế.

## 5. Dự phòng dữ liệu, quorum và giới hạn nhất quán

Dự phòng ứng dụng và dự phòng dữ liệu là hai vấn đề khác nhau. Nhiều instance ứng dụng có thể cùng dùng một database duy nhất; khi database lỗi, toàn bộ instance vẫn không phục vụ được chức năng ghi.

### Replica và replication lag

Replica có thể được cập nhật đồng bộ hoặc bất đồng bộ:

- **Synchronous replication:** giao dịch chỉ được xác nhận sau khi điều kiện xác nhận từ replica theo giao thức đã định được đáp ứng. Điều này có thể tăng độ trễ ghi nhưng giảm khoảng dữ liệu có nguy cơ mất.
- **Asynchronous replication:** primary có thể xác nhận trước khi replica nhận đủ dữ liệu. Điều này giảm độ trễ nhưng có thể mất phần ghi gần nhất nếu primary gặp sự cố.

Phải đọc đúng semantics của hệ thống cụ thể. “Có replica” không đồng nghĩa dữ liệu đã được sao chép hoàn toàn tại thời điểm response thành công.

Các phép đo cần quan sát:

- Replication lag theo thời gian.
- Số giao dịch đã xác nhận nhưng chưa có ở replica.
- Thời gian replica bắt kịp sau khi tải tăng hoặc node phục hồi.
- Tính nhất quán của dữ liệu sau promote.
- Hành vi đọc từ replica khi dữ liệu chưa mới.

### Quorum

Một số hệ thống phân tán yêu cầu một số lượng node tối thiểu xác nhận để quyết định ghi hoặc đọc. Nếu có \(N\) replica, hệ thống có thể yêu cầu write quorum \(W\) và read quorum \(Q\). Trong một số thiết kế, điều kiện \(W + Q > N\) giúp các tập node đọc/ghi giao nhau, nhưng tính nhất quán thực tế còn phụ thuộc giao thức, version, cách xử lý conflict và failure model.

Không nên suy ra rằng mọi cấu hình quorum đều cung cấp strong consistency chỉ từ phép cộng số lượng. Cần hiểu semantics cụ thể của datastore hoặc consensus protocol.

Kịch bản kiểm thử nên bao gồm:

- Mất một node nhưng vẫn đủ quorum.
- Mất nhiều node làm mất quorum.
- Mạng phân vùng khiến các nhóm node không liên lạc được.
- Replica chậm hoặc trả dữ liệu cũ.
- Node cũ quay lại với dữ liệu và epoch cũ.
- Hai phía cố gắng tiếp tục ghi trong điều kiện split-brain.

Tiêu chí đạt phải mô tả hệ thống chọn tiếp tục, từ chối hoặc chuyển sang read-only như thế nào; dữ liệu được bảo toàn ra sao; và hành vi nào được xem là chấp nhận được đối với người dùng.

## 6. Lỗi chung và vùng lỗi độc lập

Dự phòng chỉ có tác dụng khi các thành phần không cùng bị ảnh hưởng bởi một nguyên nhân duy nhất. Nếu hai instance nằm trên cùng host, cùng rack, cùng zone hoặc cùng cấu hình lỗi, mức độc lập thấp hơn giả định.

### Failure domain

Failure domain là phạm vi tài nguyên hoặc hạ tầng có thể cùng bị ảnh hưởng bởi một sự cố. Ví dụ:

- Process hoặc container.
- Host hoặc máy ảo.
- Rack hoặc cụm mạng.
- Availability zone.
- Region.
- Nhà cung cấp cloud hoặc dịch vụ ngoài.
- Control plane hoặc hệ thống cấu hình dùng chung.

Phân bố instance qua nhiều failure domain có thể giảm lỗi chung, nhưng tạo thêm độ phức tạp về mạng, đồng bộ dữ liệu và vận hành. Phải cân nhắc chi phí và yêu cầu nghiệp vụ.

### Common-mode failure

Một lỗi chung có thể làm tất cả bản sao ngừng hoạt động hoặc cùng trả dữ liệu sai. Ví dụ:

- Một cấu hình sai được triển khai đồng thời lên mọi instance.
- DNS hoặc identity provider dùng chung không khả dụng.
- Một migration làm hỏng schema trên toàn bộ replica.
- Một credential hết hạn khiến mọi vùng không thể truy cập dependency.
- Một event sai được replicate sang tất cả node.
- Một lỗi phần mềm trong cùng phiên bản làm mọi instance crash.

Để giảm common-mode failure, có thể dùng failure domain độc lập, triển khai theo đợt, kiểm tra cấu hình, canary, backup tách biệt, quyền truy cập độc lập và quy trình phục hồi đã diễn tập. Tuy nhiên, các biện pháp này cần được kiểm chứng theo kiến trúc thật.

### Kiểm thử lỗi chung

Không chỉ dừng một instance. Hãy xem xét fault ở lớp dùng chung như DNS, network policy, secret, identity, storage hoặc control plane trong môi trường kiểm thử được kiểm soát. Xác định trước giới hạn tác động và cách phục hồi.

Nếu không thể thử lỗi ở một failure domain thật, ghi rõ phần được mô phỏng và giới hạn kết luận. Mô phỏng mất kết nối giữa hai subnet không tự chứng minh khả năng chịu mất cả region.

## 7. Fallback và degraded mode trong quan hệ dependency

Fallback là hành vi thay thế khi dependency chính không đáp ứng. Degraded mode là trạng thái hệ thống tiếp tục cung cấp một phần chức năng với chất lượng hoặc dữ liệu bị giới hạn có chủ đích.

Ví dụ:

- Dịch vụ gợi ý không khả dụng, trang sản phẩm vẫn hiển thị thông tin chính.
- Cache lỗi, ứng dụng đọc từ database nhưng giới hạn concurrency để không quá tải.
- Nhà cung cấp thông báo lỗi, message được giữ trong queue để gửi lại sau.
- Một vùng không khả dụng, traffic chuyển sang vùng còn lại với giới hạn năng lực.
- Một nguồn dữ liệu phân tích chậm, dashboard hiển thị dấu thời gian và trạng thái dữ liệu cũ.

Fallback cần được thiết kế theo nghiệp vụ. Không nên trả giá trị mặc định cho một thông tin quan trọng như số dư, trạng thái thanh toán hoặc tồn kho nếu giá trị đó có thể khiến người dùng thực hiện hành động sai.

### Các câu hỏi cần trả lời

1. Dependency nào là bắt buộc và dependency nào có thể suy giảm?
2. Dữ liệu fallback đến từ đâu, mới đến mức nào?
3. Hành vi thay thế có bảo toàn bất biến nghiệp vụ không?
4. Người dùng có biết kết quả đang thiếu hoặc cũ không?
5. Khi dependency chính phục hồi, dữ liệu và backlog được đồng bộ ra sao?
6. Có tránh được việc chuyển qua lại liên tục giữa primary và fallback không?

### Kiểm thử fallback

- Tạo lỗi ở dependency chính và xác nhận fallback được kích hoạt đúng điều kiện.
- Xác minh nhánh bắt buộc vẫn tuân thủ tiêu chí; nhánh tùy chọn được đánh dấu thiếu.
- Kiểm tra dữ liệu fallback có đúng phạm vi và freshness không.
- Đảm bảo fallback không tạo tác dụng phụ trùng.
- Phục hồi dependency chính và kiểm tra chuyển về chế độ bình thường.
- Đo thời gian phục hồi, backlog và sai lệch dữ liệu còn lại.

Fallback không phải lúc nào cũng làm SLI thành công. Nếu SLI yêu cầu dữ liệu chính xác và đầy đủ, trả dữ liệu cũ có thể vẫn là một sự kiện xấu dù API phản hồi nhanh. Có thể định nghĩa SLI riêng cho degraded mode nếu nghiệp vụ chấp nhận nó.

## 8. Deadline, timeout và ngân sách thời gian trong luồng nhiều dependency

Khi một hành trình đi qua nhiều bước, mỗi dependency tiêu thụ một phần ngân sách thời gian. Nếu không quản lý deadline xuyên suốt, từng bước có thể tự chờ hết timeout riêng và làm tổng latency vượt xa điều người dùng chấp nhận.

Ví dụ, một hành trình có deadline 3 giây:

| Bước | Ngân sách mục tiêu |
|---|---:|
| Gateway và xác thực | 200 ms |
| Đọc giỏ hàng | 300 ms |
| Kiểm tra tồn kho | 500 ms |
| Thanh toán | 1.200 ms |
| Ghi đơn và xác nhận | 500 ms |
| Phần dự phòng điều phối | 300 ms |
| Tổng | 3.000 ms |

Đây là ví dụ phân bổ, không phải giá trị mặc định. Cần dùng dữ liệu latency thực tế và ưu tiên nghiệp vụ để đặt ngân sách.

Một nhánh song song có thể chạy đồng thời với nhánh khác, nhưng điểm tổng hợp vẫn phải chờ theo chính sách. Nếu tất cả nhánh bắt buộc, deadline cần đủ cho nhánh chậm nhất cộng overhead. Nếu chỉ cần một số nhánh, hệ thống có thể trả sớm khi đủ điều kiện và hủy hoặc bỏ qua phần còn lại.

### Quy tắc thực hành

- Truyền deadline còn lại qua các service.
- Đặt timeout thấp hơn hoặc bằng ngân sách còn lại.
- Không bắt đầu retry nếu không còn đủ thời gian cho một attempt có ý nghĩa.
- Giới hạn concurrency và queue wait.
- Hủy công việc không còn cần thiết khi giao thức hỗ trợ cancellation.
- Kiểm tra cancellation có được truyền đến server và dependency hay không.
- Đo cả thời gian caller chờ và thời gian server tiếp tục xử lý sau khi caller timeout.

Một timeout phía client không tự động dừng xử lý phía server. Nếu server tiếp tục thực hiện giao dịch sau khi caller đã retry, có thể phát sinh hai tác dụng. Vì vậy, cancellation và idempotency cần được xem xét cùng nhau.

## 9. Thiết kế ma trận kiểm thử theo topology

Một ma trận kiểm thử giúp bao phủ quan hệ nối tiếp, song song và dự phòng mà không chỉ thử từng thành phần riêng lẻ.

| Topology hoặc tình huống | Fault được tạo | Hành vi cần xác minh | Bằng chứng |
|---|---|---|---|
| Chuỗi nối tiếp có dependency bắt buộc | Dừng một dependency | Luồng dừng có kiểm soát, timeout đúng deadline | Request result, trace, error ratio |
| Chuỗi nối tiếp có dependency chậm | Tăng latency ở một bước | Deadline và retry không làm tràn ngân sách | p95/p99, timeout, retry count |
| Nhánh song song all-of | Một nhánh lỗi | Tổng hợp trả trạng thái đúng, không báo thành công giả | Branch result, aggregate status |
| Nhánh song song best-effort | Một nhánh tùy chọn timeout | Trả phần dữ liệu hợp lệ và biểu thị phần thiếu | Response contract, freshness, trace |
| Fan-out tải cao | Tăng số nhánh hoặc concurrency | Không khuếch đại tải vượt giới hạn | Downstream QPS, pool saturation |
| Active-passive | Dừng primary | Promote standby, bảo toàn dữ liệu trong RPO | Failover timeline, data reconciliation |
| Active-active | Dừng hoặc làm chậm một node | Traffic phân phối lại và capacity còn lại đủ | Load distribution, success ratio |
| Replica lag | Làm chậm replication | Đọc/ghi tuân thủ consistency policy | Replication lag, version, read result |
| Common-mode failure | Làm lỗi dependency dùng chung | Phát hiện phạm vi ảnh hưởng và hành vi degraded | Dependency map, alerts, journey SLI |
| Fallback | Làm lỗi nguồn chính | Fallback đúng điều kiện và an toàn | Fallback event, data source, business invariant |

Không cần chạy mọi tổ hợp fault trong một lần. Bắt đầu bằng lỗi đơn lẻ để hiểu phản ứng; sau đó chọn tổ hợp dựa trên rủi ro và khả năng xảy ra. Ví dụ, kết hợp dependency chậm với retry storm có thể quan trọng hơn kết hợp hai lỗi hiếm không có quan hệ.

## 10. Ví dụ thực hành: đánh giá kiến trúc đặt hàng

Giả sử luồng đặt hàng có cấu trúc:

~~~text
                     +--> Inventory (required) --+
Client -> Order API -+                            +--> Commit order
                     +--> Payment (required) ----+
                     |
                     +--> Recommendation (optional)

Commit order -> Event Broker -> Notification Worker
~~~

Nhóm xác định:

- Inventory và Payment là nhánh bắt buộc để xác nhận đơn.
- Recommendation là nhánh tùy chọn; lỗi không được chặn đặt hàng.
- Notification là tác vụ bất đồng bộ sau khi đơn đã commit.
- Event broker phải bảo đảm event đã được lưu bền vững theo cam kết của hệ thống.
- Một giao dịch có idempotency key để tránh tạo đơn hoặc thanh toán trùng khi retry.

### Giả thuyết kiểm thử

**Giả thuyết 1:** Khi Recommendation timeout, hành trình đặt hàng vẫn hoàn tất và response biểu thị phần gợi ý không có.

**Giả thuyết 2:** Khi Payment fail-slow, deadline tổng được bảo toàn; retry có giới hạn và không tạo khoản thu trùng.

**Giả thuyết 3:** Khi Order API instance dừng sau khi commit nhưng trước khi trả response, client có thể truy vấn trạng thái bằng idempotency key và không tạo đơn thứ hai.

**Giả thuyết 4:** Khi một broker node mất khả năng phục vụ, event đã xác nhận lưu không bị mất vượt giới hạn đã thống nhất; notification task có thể được xử lý lại an toàn.

**Giả thuyết 5:** Khi Inventory replica chậm, hệ thống không dùng dữ liệu cũ vượt chính sách để xác nhận đơn.

### Chỉ số và bằng chứng

| Chỉ số | Mục đích |
|---|---|
| Order journey success ratio | Đo kết quả cuối của người mua |
| p95/p99 order latency | Đo thời gian hoàn tất hành trình |
| Payment timeout và retry rate | Phát hiện phụ thuộc chậm và retry amplification |
| Inventory freshness/replication lag | Kiểm tra dữ liệu tồn kho đủ mới |
| Duplicate order/payment count | Kiểm tra idempotency |
| Event publish/consume lag | Đánh giá đường đi bất đồng bộ |
| Failover duration | Đo thời gian chuyển đổi |
| Backlog age sau phục hồi | Xác minh khả năng bắt kịp sau sự cố |

Kết quả cần được đối chiếu với đơn hàng, tham chiếu thanh toán, bản ghi tồn kho và event đã phát. Chỉ nhìn response API hoặc số pod đang chạy không đủ để xác nhận toàn bộ hành trình đáng tin cậy.

## 11. Liên hệ với SLI/SLO, RTO và RPO

**SLI (Service Level Indicator)** đo một thuộc tính của dịch vụ. **SLO (Service Level Objective)** đặt mục tiêu cho SLI trong phạm vi và cửa sổ đo cụ thể.

Topology ảnh hưởng đến cách định nghĩa SLI:

- Với chuỗi nối tiếp, có thể đo tỷ lệ thành công từng dependency và tỷ lệ hoàn tất toàn hành trình.
- Với nhánh song song, đo tỷ lệ từng nhánh, tỷ lệ đáp ứng điều kiện tổng hợp và tỷ lệ kết quả một phần.
- Với dự phòng, đo thời gian phát hiện lỗi, thời gian chuyển đổi, tỷ lệ request thành công trong lúc chuyển đổi và mức độ nhất quán dữ liệu sau chuyển đổi.

Không được cộng hoặc nhân các SLI một cách máy móc nếu mẫu số, cửa sổ đo và quan hệ lỗi khác nhau. Công thức reliability ở mức kiến trúc chỉ là mô hình phân tích; kết luận thực tế cần dựa trên dữ liệu đo và kiểm thử.

**RTO (Recovery Time Objective)** là thời gian mục tiêu để khôi phục chức năng đã xác định sau sự cố. **RPO (Recovery Point Objective)** là lượng dữ liệu tối đa có thể mất, thường biểu diễn thành khoảng thời gian dữ liệu.

Với kiến trúc dự phòng:

- RTO bao gồm phát hiện, quyết định, promote/chuyển hướng, kết nối lại và xác minh hành trình.
- RPO phụ thuộc cách replicate, thời điểm xác nhận ghi và phạm vi dữ liệu được bảo vệ.
- Failover nhanh không đồng nghĩa RPO đạt; standby có thể hoạt động nhưng thiếu dữ liệu mới nhất.
- Replica đầy đủ không đồng nghĩa RTO đạt; quá trình phát hiện hoặc chuyển đổi có thể quá chậm.

Để kiểm chứng, ghi timeline có timestamp, định danh giao dịch trước sự cố, sự kiện chuyển vai trò, kết quả request sau chuyển đổi và dữ liệu đối soát. Mốc kết thúc RTO nên là lúc chức năng nghiệp vụ tối thiểu thực hiện thành công, không chỉ là lúc node mới báo healthy.

## 12. Bằng chứng và tiêu chí đạt/rớt

Mỗi phép thử topology nên lưu:

- Sơ đồ luồng và dependency version được thử.
- Danh sách thành phần bắt buộc, tùy chọn và dự phòng.
- Cấu hình timeout, deadline, retry, circuit breaker và quorum.
- Tải, dữ liệu, concurrency và thời gian chạy.
- Fault, phạm vi, thời điểm bắt đầu và kết thúc.
- Metric trước, trong và sau fault.
- Log/trace theo request, task và journey ID.
- Kết quả đối soát dữ liệu, version và tác dụng nghiệp vụ.
- Timeline failover, phục hồi và backlog drain.
- Giới hạn thử nghiệm và rủi ro chưa được xác minh.

Một kịch bản chỉ đạt khi:

1. Luồng phản ứng đúng chính sách nối tiếp, song song hoặc dự phòng đã định nghĩa.
2. Deadline và SLI đáp ứng ngưỡng trong phạm vi thử.
3. Nhánh tùy chọn được suy giảm có kiểm soát; nhánh bắt buộc không tạo thành công giả.
4. Retry, redelivery và chuyển đổi không tạo tác dụng nghiệp vụ trùng.
5. Dữ liệu được bảo toàn theo bất biến và RPO đã xác định.
6. Hệ thống phục hồi và xử lý backlog trong thời gian chấp nhận.
7. Bằng chứng đủ để người khác truy nguyên và lặp lại phép thử.

Nếu một nhánh chưa được quan sát hoặc dữ liệu sau failover chưa được đối soát, không nên ghi toàn bộ bài thử là đạt chỉ vì endpoint phản hồi thành công.

## 13. Những sai lầm thường gặp

**Chỉ liệt kê service mà không mô tả quan hệ phụ thuộc.** Cần biết bước nào chờ bước nào, nhánh nào bắt buộc và điều kiện nào cho phép hoàn tất.

**Giả định mọi nhánh song song đều độc lập.** Chúng có thể dùng chung DNS, database, network hoặc identity provider. Lỗi chung có thể làm mọi nhánh thất bại cùng lúc.

**Cho rằng nhiều replica tự động tạo độ tin cậy cao.** Replica có thể cùng lỗi, thiếu capacity, lag hoặc không thể promote. Cần diễn tập failover và đối soát dữ liệu.

**Chỉ đo latency từng service.** Người dùng trải nghiệm tổng thời gian của hành trình. Cần đo critical path và thời gian fan-in chờ nhánh chậm nhất.

**Không giới hạn fan-out.** Một request tạo nhiều lời gọi nội bộ có thể khuếch đại tải và làm hệ thống quá tải. Cần kiểm tra concurrency, admission control và downstream capacity.

**Fallback trả dữ liệu mặc định không an toàn.** Fallback phải giữ bất biến nghiệp vụ và biểu thị rõ dữ liệu thiếu hoặc cũ.

**Không kiểm tra failback.** Chuyển sang standby thành công chưa chứng minh quay về primary an toàn. Phải có phép thử riêng hoặc ghi rõ giới hạn.

**Chỉ xác minh node healthy sau failover.** Cần thực hiện giao dịch nghiệp vụ, kiểm tra quyền ghi, dữ liệu, queue và backlog.

**Dùng công thức xác suất như cam kết thực tế.** Công thức series/parallel dựa trên giả định về độc lập và chuyển đổi hoàn hảo. Cần công khai giả định và kiểm chứng bằng thực nghiệm.

## 14. Checklist thiết kế kiểm thử quan hệ dependency

- [ ] Luồng nghiệp vụ và dependency map thể hiện thứ tự gọi, nhánh song song và đường dự phòng.
- [ ] Dependency trực tiếp, gián tiếp và hạ tầng dùng chung đã được nhận diện.
- [ ] Thành phần bắt buộc, tùy chọn và có thể thay thế được phân loại.
- [ ] Critical path và deadline tổng đã được xác định.
- [ ] Fan-out, fan-in và điều kiện tổng hợp kết quả được mô tả.
- [ ] Timeout, retry, idempotency, cancellation và circuit breaker được xem xét.
- [ ] Mô hình active-passive hoặc active-active có tiêu chí chuyển đổi và failback.
- [ ] Failure domain và common-mode failure đã được đánh giá.
- [ ] Replication lag, quorum, consistency policy và quyền ghi được xác định khi có liên quan.
- [ ] Fallback và degraded mode không vi phạm bất biến nghiệp vụ.
- [ ] Có kịch bản lỗi đơn lẻ và tổ hợp lỗi dựa trên rủi ro.
- [ ] SLI/SLO, RTO/RPO và tiêu chí đạt/rớt được gắn với hành trình.
- [ ] Bằng chứng gồm metric, log, trace, timeline và đối soát dữ liệu.
- [ ] Các giới hạn và rủi ro chưa được kiểm chứng được ghi lại.

Hiểu quan hệ nối tiếp, song song và dự phòng giúp nhóm xác định nơi lỗi có thể lan truyền, nhánh nào quyết định kết quả và cơ chế nào thực sự duy trì dịch vụ. Khi topology được nối với deadline, SLI/SLO, fault injection và đối soát dữ liệu, kiểm thử độ tin cậy có thể đánh giá hành vi của cả luồng nghiệp vụ thay vì chỉ xác nhận từng thành phần đang chạy.
