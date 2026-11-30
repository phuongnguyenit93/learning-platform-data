# Lựa chọn khi mạng bị phân tách và cách hiểu đúng đánh đổi CAP

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java cần truy cập các hệ lưu trữ NoSQL gồm document (MongoDB), key-value (Redis), wide-column (Cassandra) và graph (Neo4j). Khi dữ liệu được nhân bản qua nhiều node hoặc nhiều vùng mạng, một câu lệnh đọc/ghi không chỉ phụ thuộc vào driver và schema: nó còn phụ thuộc vào **node có thể liên lạc với nhau hay không**, **bản sao nào đang trả lời** và **hợp đồng nhất quán mà ứng dụng yêu cầu**.

Một câu hỏi thiết kế điển hình: *Nếu hai nhóm máy chủ không liên lạc được nhưng khách hàng vẫn gửi yêu cầu đặt hàng, hệ thống nên tiếp tục nhận đơn trên cả hai phía hay từ chối một số yêu cầu để không bán vượt kho?* Định lý **CAP** giải thích vì sao trong những điều kiện nhất định ta không thể đồng thời bảo đảm cả hai mục tiêu. Nó **không** nói rằng mọi hệ quản trị cơ sở dữ liệu luôn luôn phải mang một nhãn “CP” hoặc “AP”, cũng không nói một hệ thống đơn giản có thể tùy ý “chọn hai trong ba chữ”.

Bài học giúp bạn hiểu đúng đánh đổi khi có *network partition*, đọc tài liệu nhất quán của từng kho và thiết kế API Java trả kết quả trung thực trong các tình huống ghi thành công, dữ liệu trễ, xung đột hoặc kết quả chưa xác định.

## 1. Một sự cố mạng làm xuất hiện đánh đổi

Giả sử ba node lưu bản sao của một bản ghi tồn kho `available = 1`. Ban đầu cả ba liên lạc bình thường. Mạng xảy ra phân tách (*partition*) thành hai nhóm:

~~~text
                   Trước sự cố

               A ---- B ---- C
                \____________/

                available = 1

                   Sau sự cố

               A ---- B  X  C
               nhóm 2       nhóm 1
               liên lạc     bị cô lập
               được nhau

Khách hàng K1 gửi "mua món cuối" vào nhóm A-B.
Khách hàng K2 gửi "mua món cuối" vào node C.
~~~

Dù A, B, C đều còn chạy, node C không trao đổi thông điệp với A và B được. Không phía nào có thể biết tức thời phía còn lại đã xử lý đơn hàng gì. Nếu **cả hai phía đều chấp nhận yêu cầu mua món cuối** dựa trên bản sao `available = 1`, khi kết nối phục hồi có thể xuất hiện hai đơn đặt hàng cho một món hàng.

Có hai định hướng:

1. **Ưu tiên không cho phép hai phía ra quyết định mâu thuẫn:** chỉ phía có đủ điều kiện phối hợp mới được xác nhận giao dịch; phía còn lại phải từ chối, báo không sẵn sàng hoặc không kết thúc yêu cầu khi thiếu bảo đảm.
2. **Ưu tiên tiếp tục phục vụ trên cả hai phía:** mỗi phía có thể chấp nhận một số yêu cầu ngay; ứng dụng phải chấp nhận khả năng trạng thái khác nhau và có quy tắc phát hiện, hợp nhất hoặc bù trừ sau khi mạng phục hồi.

Không có một lựa chọn duy nhất cho mọi nghiệp vụ. Đọc mô tả sản phẩm có thể chấp nhận chậm cập nhật; **xác nhận bán đơn vị tồn kho cuối cùng** thường không thể dễ dàng dùng cơ chế “hợp nhất sau” mà không có rủi ro nghiệp vụ.

## 2. Ba chữ C, A, P thực sự mang nghĩa gì?

CAP là một phát biểu về **hệ thống dữ liệu phân tán** với khả năng mất liên lạc giữa các node không bị lỗi. Để diễn giải đúng, cần dùng nghĩa kỹ thuật của ba chữ:

| Chữ | Khái niệm | Nghĩa liên quan đến CAP | Không được nhầm với |
| --- | --- | --- | --- |
| **C** | *Consistency* | **Linearizability**: các thao tác trên đối tượng được nhìn như xảy ra nguyên tử tại một thời điểm giữa lúc gọi và lúc trả lời, phù hợp thứ tự thời gian thực. | “Dữ liệu hợp lệ theo schema”, `C` của ACID, hoặc mọi transaction đa bảng đều serializable. |
| **A** | *Availability* | Một yêu cầu gửi tới node đang hoạt động phải **cuối cùng nhận phản hồi hợp lệ**, kể cả khi một số node khác không liên lạc được; định nghĩa CAP không đặt giới hạn độ trễ cố định. | SLA 99,99%, p99 latency thấp, hoặc chỉ cần trả một HTTP response bất kể là lỗi. |
| **P** | *Partition tolerance* | Hệ thống phải xét đến khả năng thông điệp giữa các nhóm node bị mất/chậm vô hạn, dù các node còn hoạt động. | “Có thể bật/tắt sự cố mạng theo ý muốn”, hay “P là một tính năng tùy chọn không cần nếu dùng cloud”. |

### 2.1. C là tính nhất quán tuyến tính

Nếu một thao tác ghi `x = 9` **đã hoàn tất và được xác nhận**, rồi một thao tác đọc `x` **bắt đầu sau đó**, một hệ thống linearizable phải trả kết quả tương thích với việc ghi đã hoàn tất (trừ khi có thao tác ghi mới khác chen vào). Mỗi thao tác phải có thể đặt vào một lịch sử tuần tự tôn trọng thứ tự thời gian thực giữa các thao tác không chồng lấn.

Ví dụ:

~~~text
thời gian ----->

Client A: WRITE x=9  [------ OK]
Client B:                         [READ x ------> 9]

Nếu B đọc 8, và không có ghi khác, lịch sử này không tuyến tính hóa được.
~~~

Định nghĩa này **không tự hứa hẹn** tính nguyên tử của một workflow trên MongoDB, Redis, Cassandra và Neo4j cùng lúc. Linearizability có thể được xét cho **một register/bản ghi/khóa hoặc một tập thao tác được triển khai trong ranh giới phù hợp**. Các thuộc tính như *serializability* của transaction, ràng buộc khóa ngoại, tính hợp lệ của số tiền hay quan hệ giữa nhiều thực thể là những vấn đề khác.

“Đọc thấy dữ liệu mới nhất” cũng phải xác định **mới nhất trong quan hệ thời gian nào**. Nếu hai ghi diễn ra đồng thời, linearizability cho phép một trong những thứ tự phù hợp. Nó không bảo đảm thứ tự nghiệp vụ dựa trên đồng hồ máy khách không đồng bộ.

### 2.2. A không chỉ là trả lời nhanh

Theo CAP, *availability* yêu cầu những request được gửi đến node không hỏng cuối cùng nhận phản hồi theo hợp đồng của phép toán, ngay cả dưới partition. Không có giới hạn số mili giây trong định nghĩa hình thức; vì thế **CAP-availability không đồng nghĩa một SLO độ trễ tốt**.

Nếu API `POST /reservations` không thể giữ bất biến tồn kho và trả `503 Service Unavailable`, phản hồi 503 là hành vi minh bạch, nhưng **phép đặt chỗ không khả dụng theo nghĩa CAP** trong giai đoạn đó. Không thể “đạt A” bằng cách luôn trả `200 OK` dù thực ra chưa biết đơn hàng đã được lưu hay chưa.

Trong vận hành, một hệ thống có thể đạt tỷ lệ uptime cao dù **chủ động từ chối ghi** khi mất quorum; ngược lại hệ “luôn trả lời” có thể trả dữ liệu cũ hoặc phản hồi quá chậm để dùng được. Hai thước đo phải được trình bày riêng.

### 2.3. P là điều kiện phải chịu, không phải lợi ích chọn thêm

Trong mạng thực, đứt đường truyền, quá tải, lỗi routing, sự cố vùng hoặc mất kết nối tạm thời đều có thể làm các nhóm node không trao đổi được. Một hệ phân tán không thể tự chứng minh một node đối diện “đã chết” thay vì “đang chậm/mất kết nối” chỉ từ timeout.

Vì vậy với hệ **đã phân tán qua ranh giới mạng có thể bị chia cắt**, việc xem xét P là yêu cầu thiết kế. Câu “chọn CA và bỏ P” không loại bỏ được nguy cơ partition; thường nó có nghĩa kiến trúc **không đáp ứng yêu cầu khi mạng phân tách**, hoặc đã thu hẹp phạm vi vào một node duy nhất và nhận thêm điểm lỗi đơn.

## 3. Định lý CAP nói gì, và không nói gì?

Nội dung cốt lõi: trong mô hình có partition mạng và các yêu cầu thích hợp, một hệ lưu trữ dữ liệu phân tán **không thể bảo đảm đồng thời linearizability (C) và availability (A) cho tất cả các thao tác liên quan trong mọi tình huống partition**.

Để thấy lý do, xét một giá trị `x = 0` đã được nhân bản ở hai nhóm mạng không liên lạc:

~~~text
Nhóm trái                          Nhóm phải
    L                                  R
  x = 0                              x = 0

1) Client 1 ghi x = 1 vào L.
2) L trả thành công trước khi client 2 bắt đầu đọc.
3) Client 2 đọc x từ R, khi L và R vẫn không trao đổi được.

R không thể biết chắc thao tác ghi tại L đã xảy ra hay chưa.
~~~

Nếu R **buộc phải trả lời** theo điều kiện A, nó không thể luôn bảo đảm đọc đúng `1` trong mọi lịch sử có thể. Nếu R **chờ thông tin từ L hoặc từ chối đọc** để không trả dữ liệu cũ, thao tác đọc tại phía R không còn thỏa A trong thời gian phân tách. Nếu L từ chối xác nhận ghi vì không thể phối hợp, phía L đã hy sinh availability của thao tác ghi để giữ bảo đảm nhất quán.

Từ đây rút ra bốn lưu ý quan trọng:

- **Đánh đổi bắt buộc xuất hiện khi mạng bị partition**, không phải luôn luôn. Khi mạng khỏe, hệ thống có thể vừa trả lời vừa giữ nhất quán mạnh.
- **Chọn theo thao tác và phạm vi dữ liệu.** Cùng một hệ có thể chặn các ghi cần quorum nhưng vẫn phục vụ những phép đọc có thể chịu stale data; một số API có thể chấp nhận kết quả “đang đồng bộ”.
- **Một hệ có nhiều thành phần không có một nhãn CAP duy nhất.** Driver, consistency level, replication mode, transaction, topology, cache và workload cùng quyết định hành vi.
- **CAP không phải một bảng xếp hạng chất lượng.** CP không “tốt hơn” AP về mọi mặt; AP cũng không đồng nghĩa dữ liệu luôn sai. Chúng thể hiện những yêu cầu khác nhau dưới điều kiện lỗi xác định.

### 3.1. Phân biệt fail-stop và network partition

Một node **crash** có thể được thay thế bằng replica khác nếu có quorum hoặc cơ chế failover. Một network partition có thể khiến **cả hai phía đều có node khỏe**, nhưng các phía không thể trao đổi với nhau. Hệ thống phải ngăn *split-brain* khi cần có đúng một nơi quyết định ghi, không chỉ kiểm tra “process còn sống”.

Ví dụ kiểm tra sức khỏe tại từng node trả `200` chưa đủ chứng minh cluster có thể nhận một ghi đòi hỏi quorum. Readiness probe của service cần phản ánh **dependency theo loại thao tác**: trang danh sách cache có thể sẵn sàng, nhưng lệnh thanh toán cần từ chối nếu không có điều kiện commit an toàn.

## 4. Quorum: bảo đảm nào đến từ đa số?

Một cách tổ chức phối hợp là yêu cầu **quorum**: một nhóm replica đủ lớn đồng ý trước khi một thao tác được coi là hoàn tất. Với ba bản sao và chính sách **đa số**, một nhóm cần ít nhất hai bản sao.

~~~text
RF = 3, partition mạng chia 2 + 1

       A -------- B         X         C
           có quorum                   không có quorum

Phía A-B: có thể tiếp tục một số thao tác yêu cầu đa số.
Phía C:  phải từ chối/chờ những thao tác đó.
~~~

Với hệ lưu trữ kiểu quorum đọc/ghi, một điều kiện thường dùng để **suy luận về giao nhau giữa quorum** là:

\[
R + W > N
\]

Trong đó `N` là số bản sao trong phạm vi giả định, `R` là số replica cần cho phép đọc và `W` là số replica cần xác nhận ghi. Với `N = 3`, chọn `R = 2` và `W = 2` tạo giao nhau của các tập hai replica. Nếu mạng chia 2+1, chỉ phía có ít nhất hai replica có thể đáp ứng cả hai loại yêu cầu đó.

**Nhưng giao nhau không tự chứng minh linearizability cho mọi implementation.** Còn phải xét cách phiên bản/giá trị được chọn, thông điệp trễ, ghi đồng thời, xung đột, đồng hồ, read repair, session, thuật toán đồng thuận và ngữ nghĩa transaction. Đặc biệt, **Cassandra `QUORUM` cho đọc/ghi thông thường không nên bị mô tả như một bảo đảm linearizable tổng quát**. Để quyết định có điều kiện, Cassandra có cơ chế lightweight transaction (LWT) với phạm vi và chi phí riêng.

### 4.1. Rủi ro khi chỉ quan sát “đa số node còn sống”

Quorum thực tế thường được tính theo **nhóm voting member, replica của một key, region/datacenter hoặc cấu hình topology**, không đơn giản là số container còn chạy. Ví dụ:

- Một khóa có replica placement khác với khóa khác.
- Một datacenter được chọn cho `LOCAL_QUORUM` có thể bị cô lập khỏi client.
- Một node đã có TCP connection nhưng không tham gia được thuật toán commit.
- Một replica có dữ liệu cũ hoặc đang phục hồi sau mất kết nối.

Phải dùng chính thuật ngữ và công cụ giám sát của **sản phẩm cùng phiên bản** để xác định nhóm nào có khả năng đọc/ghi theo hợp đồng.

### 4.2. Quorum vẫn có giá về độ trễ và khả dụng

Đợi nhiều replica có thể làm tăng latency khi mạng chậm; nếu mất đủ replica, thao tác không thể hoàn tất dù một node vẫn trả lời ping. Đổi lại, có thể ngăn một nhóm thiểu số xác nhận ghi mới trong khi nhóm đa số đang xử lý giao dịch.

Không phải lúc nào “đọc cũng cần quorum”. Một API catalog có thể đọc replica hoặc cache ở mức nhất quán yếu hơn, trong khi ghi đơn hàng hoặc thay đổi quyền truy cập cần chính sách mạnh hơn. Sự lựa chọn phải gắn với **bất biến nghiệp vụ và yêu cầu freshness**, không dựa vào sở thích chung cho một hệ database.

## 5. Nếu chấp nhận tiếp tục ở cả hai phía: xử lý bất đồng ra sao?

Một hướng ưu tiên khả dụng dưới partition là cho phép các nhóm **chấp nhận các thao tác độc lập** trước rồi đồng bộ khi mạng phục hồi. Khi đó cùng một khóa có thể tồn tại nhiều phiên bản hoặc có các thay đổi xung đột.

Ví dụ:

~~~text
Ban đầu: cart = {sku-A}

Partition trái:  ADD sku-B   -> {sku-A, sku-B}
Partition phải: REMOVE sku-A -> {}

Sau hồi phục: cart nên là {sku-B}, {sku-A, sku-B}, hay {}?
~~~

Không thể giải quyết an toàn chỉ bằng quy tắc “lấy bản ghi có timestamp mới hơn” nếu đồng hồ khác nhau hoặc người dùng thực sự thực hiện các thao tác có ý nghĩa khác nhau. Cần định nghĩa **ngữ nghĩa merge**:

| Kiểu dữ liệu/nghiệp vụ | Cơ chế có thể cân nhắc | Lưu ý |
| --- | --- | --- |
| Like/view counter | Counter có ngữ nghĩa hội tụ, CRDT hoặc sự kiện cộng dồn có idempotency | Đếm trùng, quyền cập nhật và yêu cầu chính xác tuyệt đối vẫn phải được xử lý |
| Giỏ hàng | Set/CRDT có quy tắc add/remove hoặc log sự kiện | Phải xác định xử lý thao tác remove đồng thời với add |
| Hồ sơ người dùng | Version/field-level merge hoặc yêu cầu người dùng xử lý xung đột | Last-write-wins có thể làm mất cập nhật |
| Chỉ số tìm kiếm/recommendation | Chấp nhận stale state, tái xây projection từ nguồn chính | Không dùng projection trễ để quyết định thanh toán |
| Tồn kho và số dư | Điều kiện ghi được đồng thuận, phân phối hạn mức trước hoặc từ chối ghi khi thiếu quorum | Merge sau không thể “hoàn tác” mọi hậu quả bên ngoài một cách vô hại |

**CRDT** (conflict-free replicated data type) cho phép một số cấu trúc và phép toán hội tụ khi áp dụng đúng giả định và ngữ nghĩa. Nó **không tự xử lý mọi bất biến liên quan đến nhiều khóa**, cũng không biến thao tác đặt hàng thành transaction phân tán miễn phí.

### 5.1. Last-write-wins không phải “giữ lại dữ liệu đúng”

Chiến lược **last-write-wins (LWW)** thường chọn một phiên bản theo timestamp hoặc quy tắc phân xử. Nó có thể giúp các replica hội tụ, nhưng:

- Đồng hồ các node có thể lệch; timestamp mới hơn không luôn là thao tác có ý nghĩa nghiệp vụ xảy ra sau.
- Hai cập nhật trên những trường độc lập có thể bị ghi đè nếu được hợp nhất như cả một object.
- Ghi đã được trả thành công có thể không còn xuất hiện sau hòa giải nếu chính sách cho phép.
- LWW của một hàng không bảo đảm không bán vượt kho, không chi trùng tiền hoặc không mất thông tin pháp lý cần lưu.

Với dữ liệu có tính cộng dồn hoặc sự kiện kiểm toán, có thể giữ các event riêng, định danh command ổn định và xây projection hội tụ từ event. Tuy nhiên việc **ghi và nhân bản event** vẫn cần một chính sách xác nhận, lưu bền và xử lý trùng phù hợp.

## 6. Áp dụng với MongoDB: replica set, majority và read concern

MongoDB Java Sync Driver truy cập server qua driver và có thể sử dụng replica set/sharded cluster. Trong một replica set, quá trình bầu **primary** và nhân bản dữ liệu tác động trực tiếp đến hành vi khi có partition.

Giả sử ba member có quyền bầu, mạng chia 2+1. Theo điều kiện bầu chọn, một phía có đủ đa số có thể duy trì/bầu primary có khả năng xử lý ghi. Phía thiểu số không thể hợp lệ tự duy trì một primary ghi độc lập sau khi nhận biết mất đa số. Trong thời gian bầu lại, write có thể thất bại hoặc bị gián đoạn. Hành vi chi tiết phụ thuộc topology, voting members, timeout và trạng thái cluster; đừng coi số node vật lý là toàn bộ mô hình quorum.

### 6.1. Write concern và read concern không phải cùng một thứ

| Khái niệm | Tác động chính | Những điều không được suy ra |
| --- | --- | --- |
| `writeConcern: { w: "majority" }` | Mức xác nhận ghi dựa trên đa số thành viên lưu trữ phù hợp | Không tự biến mọi truy vấn đọc sau đó thành linearizable |
| `readPreference: primary` | Định tuyến đọc vào primary | Không tự mô tả đầy đủ lịch sử ghi hay ranh giới transaction |
| `readPreference: secondary` | Có thể giảm tải primary/đọc ở vùng khác tùy topology | Có thể đọc stale data; không nên dùng cho một invariant cần read-after-write mạnh |
| `readConcern: "majority"` | Đọc dữ liệu được xác nhận theo bảo đảm majority của MongoDB | **Không đồng nghĩa** mọi đọc là linearizable theo thời gian thực |
| `readConcern: "linearizable"` | Bảo đảm mạnh hơn cho các đọc phù hợp, khi kết hợp điều kiện topology, read preference và write concern cần thiết | Có điều kiện sử dụng và chi phí; không phải mọi loại query/transaction đều được phép |

Trong MongoDB, các đọc `linearizable` theo tài liệu được hỗ trợ trong ranh giới xác định (đọc tại primary, thường là các thao tác trên một document) và nên **đặt giới hạn thời gian chờ** phù hợp. Để bảo đảm mạnh, còn phải xem các ghi liên quan có `majority` write concern và phiên bản/topology được hỗ trợ hay không. Với giao dịch nhiều document, phải nghiên cứu thêm session, transaction và read concern riêng; không suy từ một tùy chọn có tên “linearizable” rằng mọi workflow nhiều collection đã tuyến tính hóa.

### 6.2. Ví dụ cấu hình đọc/ghi có chủ đích trong Java

~~~java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

// baseOrders đã được lấy từ MongoDatabase, chỉ ví dụ chọn concern.
MongoCollection<Document> ordersForMajorityWrites =
    baseOrders.withWriteConcern(WriteConcern.MAJORITY);

MongoCollection<Document> ordersForMajorityReads =
    baseOrders.withReadPreference(ReadPreference.primary())
              .withReadConcern(ReadConcern.MAJORITY);

// Hai cấu hình trên KHÔNG tạo ra một transaction nhiều document
// và không tự khẳng định một đọc linearizable.
~~~

Với yêu cầu thật sự cần đọc linearizable, sử dụng `ReadConcern.LINEARIZABLE` **chỉ trên loại thao tác hỗ trợ** theo tài liệu MongoDB của phiên bản đang chạy, cấu hình timeout phù hợp và kiểm thử failover. Nếu không cần bảo đảm này, dùng mức đọc/ghi nhẹ hơn có thể giảm độ trễ hoặc tăng khả năng phục vụ theo hợp đồng.

### 6.3. Timeout, failover và ghi chưa xác định

Ví dụ client gửi lệnh ghi, primary xử lý được nhưng **phản hồi bị mất**. Driver hoặc service nhận timeout, nhưng không thể kết luận ghi thất bại. Nếu client lập tức tạo một đơn mới với UUID khác và retry, có thể dẫn đến đơn trùng.

Giải pháp thường gồm **idempotency key** ổn định, unique constraint/định danh nghiệp vụ phù hợp, retryable writes khi được hỗ trợ và kiểm tra trạng thái theo command ID. Retryable writes **không thay thế** idempotency của cả một workflow nghiệp vụ gồm ghi database, phát sự kiện và gọi thanh toán bên ngoài.

Nếu ghi chỉ được xác nhận ở một member trước failover mà không có mức bền vững phù hợp, có thể bị rollback sau election. Vì vậy không dùng “driver trả OK” làm câu trả lời duy nhất khi thiết kế bất biến hoặc xác nhận kết quả quan trọng: phải xác định **mức write concern** theo mong đợi của API.

## 7. Áp dụng với Redis: replication không tự tạo strong consistency

Redis cung cấp key-value và nhiều cấu trúc dữ liệu phù hợp cache, session, counter, queue. Trong các cách triển khai primary–replica phổ biến, **replication diễn ra bất đồng bộ**. Một lệnh `SET` thành công tại primary không mặc nhiên bảo đảm mọi replica đã nhận được thay đổi trước khi primary mất kết nối hoặc failover.

### 7.1. Cache và nguồn dữ liệu có thẩm quyền

Với Redis làm cache:

~~~text
GET product:42 -> dữ liệu có thể cũ
                   |
                   v
       Nếu miss/expired -> đọc nguồn chính
~~~

Ứng dụng có thể chấp nhận cache trễ trong một khoảng thời gian, đặt TTL và invalidation, sau đó tái xây cache. Ở đây **khả dụng đọc dữ liệu mô tả** có thể được ưu tiên hơn tính mới nhất tuyệt đối.

Ngược lại, Redis lưu **tồn kho/số dư có thẩm quyền** cần thiết kế ranh giới ghi, persistence, failover và hậu quả mất ghi chặt chẽ. Thao tác `DECRBY` là nguyên tử tại một instance Redis đối với một lệnh, nhưng điều đó **không tương đương** một transaction linearizable/bền vững giữa các replica khi có partition hoặc failover.

### 7.2. Redis Cluster khi chia mạng

Redis Cluster phân phối key vào các hash slot và có cơ chế failover theo cấu hình majority của primary nodes. Trong các tình huống partition, một phía không có điều kiện tham gia failover có thể **ngừng phục vụ một số thao tác** sau khi phát hiện trạng thái cluster; phía còn lại chỉ có thể phục vụ những slot/nhiệm vụ đáp ứng điều kiện của cluster. Chi tiết phụ thuộc cluster state, slot coverage, cấu hình và việc lỗi đã được phát hiện đến đâu.

Do đó gắn nhãn “Redis = AP, nên hai phía luôn ghi được” là **không đúng**. Redis Cluster cũng không tự biến thành hệ có linearizability toàn cục; replication bất đồng bộ có thể dẫn đến **mất một số ghi đã được ACK** khi failover theo những điều kiện nhất định.

### 7.3. `WAIT`/`WAITAOF` có ích nhưng không phải đồng thuận

Redis có các lệnh như `WAIT` (chờ một số replica xác nhận đã nhận đến offset replication) và `WAITAOF` ở những phiên bản hỗ trợ (liên quan tới xác nhận ghi xuống AOF). Chúng có thể cải thiện một số bảo đảm vận hành, nhưng **không biến kiến trúc replication thành một hệ consensus không thể mất ghi** trong mọi sự cố mạng/failover. Phải kiểm tra cả persistence mode và tài liệu của Redis server được triển khai.

Một cách sử dụng thận trọng: lấy dữ liệu mô tả sản phẩm qua Redis, nhưng **xác nhận đơn hàng và kiểm tra tồn kho** qua nguồn transaction/consistency phù hợp. Redis có thể giữ token trạng thái tạm thời hoặc hạn mức được cấp trước, nếu quy tắc cấp phát hạn mức và hòa giải được thiết kế riêng.

## 8. Áp dụng với Cassandra: consistency level có thể điều chỉnh

Cassandra phân phối partition lên các replica; Java Driver cho phép chỉ định **consistency level** cho từng statement. Đây là ví dụ rõ ràng của việc lựa chọn **theo thao tác**, nhưng không có nghĩa có thể đổi sang một mức và tự có mọi thuộc tính CAP mong muốn.

Giả sử replication factor `RF = 3` trong phạm vi đang xét:

| Consistency level | Ý nghĩa giản lược | Tác động trong split 2+1 |
| --- | --- | --- |
| `ONE` | Một replica đáp ứng mức xác nhận thường của thao tác | Có thể tiếp tục ở nhiều tình huống không có quorum; nhưng nguy cơ stale read/xung đột cần xét |
| `QUORUM` | Phải đáp ứng số replica là đa số trong phạm vi nhất quán | Nhóm chỉ có một replica không đáp ứng được yêu cầu majority; phía có hai replica có thể tiếp tục nếu điều kiện khác thỏa |
| `LOCAL_QUORUM` | Quorum trong datacenter cục bộ theo cấu hình | Không đồng nhất với quorum toàn bộ đa DC; phải biết local DC và replica placement |
| `ALL` | Cần các replica liên quan đáp ứng theo ngữ nghĩa thao tác | Khó giữ khả dụng khi thiếu/mất liên lạc với bất kỳ replica bắt buộc nào |

Lưu ý bảng trên mô tả **điều kiện xác nhận/đọc thường**, không chứng minh linearizability. Việc đọc `ONE` thấy dữ liệu cũ phụ thuộc replica được chọn và trạng thái đồng bộ; read/write timeout không xác định hoàn toàn ghi đã áp dụng ở bao nhiêu replica.

### 8.1. CQL và Java Driver: chọn consistency tường minh

~~~sql
CREATE TABLE inventory_by_sku (
    sku        text PRIMARY KEY,
    available  bigint
);
~~~

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

// session: CqlSession đã cấu hình keyspace, DC và lifecycle.
PreparedStatement readInventory = session.prepare(
    "SELECT available FROM inventory_by_sku WHERE sku = ?"
);

BoundStatement read = readInventory.bind("sku-42")
    .setConsistencyLevel(DefaultConsistencyLevel.QUORUM);

var row = session.execute(read).one();
if (row == null) {
    // Không có hàng trong kết quả hợp lệ.
} else {
    long quantity = row.getLong("available");
    // Kết quả này không tự chứng minh quyết định trừ kho
    // là linearizable với các lệnh ghi đồng thời.
}
~~~

Chỉ nâng mức `SELECT` lên `QUORUM` **không đủ** nếu ứng dụng vẫn thực hiện quy trình:

~~~text
Client A: đọc available = 1
Client B: đọc available = 1
Client A: ghi available = 0
Client B: ghi available = 0
=> hai đơn được xác nhận, dù giá trị lưu cuối cùng là 0.
~~~

Đó là lỗi *read–modify–write race*. Cần dùng một cơ chế **ghi có điều kiện** hoặc phân phối quyền tiêu thụ tài nguyên được thiết kế phù hợp.

### 8.2. Lightweight transaction (LWT) có phạm vi rõ ràng

Cassandra hỗ trợ thao tác điều kiện `IF`/`IF NOT EXISTS` sử dụng cơ chế lightweight transaction, phục vụ compare-and-set trong ranh giới mà tính năng cho phép:

~~~sql
UPDATE inventory_by_sku
SET available = 0
WHERE sku = 'sku-42'
IF available = 1;
~~~

Hai người mua đồng thời cùng cố đổi `1 -> 0`: chỉ một lệnh điều kiện có thể được áp dụng theo thứ tự phù hợp, nếu hệ đáp ứng được yêu cầu consensus của LWT. Người còn lại nhận kết quả “không áp dụng”, cần đọc lại trạng thái hoặc trả hết hàng. Nếu partition khiến không thể đạt yêu cầu đồng thuận, thao tác phải **không được xác nhận như thành công**.

Trong Java Driver dòng 4.x, kết quả LWT có thể được kiểm tra qua cột `[applied]`; cấu hình normal consistency và serial consistency (`SERIAL`/`LOCAL_SERIAL`) phải phù hợp với topology và phạm vi yêu cầu. **LWT không biến nhiều partition, nhiều bảng và kho Redis/MongoDB/Neo4j thành một transaction duy nhất**, đồng thời có thêm latency, contention và khả năng không khả dụng khi thiếu consensus.

Tính toán số tồn kho và retry phải xử lý idempotency. Nếu client mất phản hồi sau LWT, kết quả vẫn có thể **chưa xác định với client**; không được phát hành thêm một đơn khác chỉ vì gọi lại nhận xung đột. Sử dụng operation ID bất biến và bản ghi quyết định nghiệp vụ để biết một đặt chỗ đã được xác nhận hay chưa.

### 8.3. Timestamp, hội tụ và stale reads

Các ghi Cassandra thông thường sử dụng thông tin timestamp và cơ chế giải quyết xung đột của storage engine; việc dữ liệu **hội tụ sau đồng bộ** không tự bảo đảm các thao tác ghi đồng thời có thứ tự tuyến tính. Clock skew và các bản cập nhật ngoài thứ tự có thể tạo hành vi khó hiểu nếu hệ dựa vào timestamp sai.

Điều kiện kiểu `R + W > RF` là công cụ suy luận **quorum overlap**, không phải giấy phép tuyên bố rằng `QUORUM` của Cassandra luôn thỏa mọi invariant, mọi yêu cầu read-your-writes và mọi transaction đa khóa. Cần thiết kế dựa trên yêu cầu cụ thể, consistency level của cả đọc/ghi, cơ chế LWT và thử nghiệm dưới partition.

## 9. Áp dụng với Neo4j: commit theo consensus và đọc nhân quả

Neo4j tổ chức dữ liệu theo graph; các triển khai clustered hỗ trợ nhiều bản sao và điều phối giao dịch tùy phiên bản/edition. Với kiến trúc cluster có **leader và consensus giữa các thành viên primary/voting** cho việc commit, khi mạng phân tách phía không có điều kiện quorum sẽ **không thể tiếp tục xác nhận một số ghi** như thể có leader hợp lệ độc lập.

Nhóm còn quorum có thể tiếp tục khi đáp ứng các điều kiện của cluster; phía thiểu số có thể vẫn trả lời một số phép đọc từ dữ liệu đang có nhưng không bảo đảm nó mới nhất. Khi leader thay đổi, driver có thể cần rediscover/reroute và retry transaction theo chính sách.

### 9.1. Bookmarks cho quan hệ nhân quả

Một yêu cầu của sản phẩm thường là: sau khi ứng dụng tạo một node `Order`, bước đọc tiếp theo phải **thấy kết quả từ lần ghi của chính người dùng**. Đây là nhu cầu *causal consistency/read-your-writes*, không đồng nhất với “mọi phép đọc toàn hệ linearizable”.

Neo4j Java Driver hỗ trợ **bookmarks** để chuyển ngữ cảnh nhân quả giữa các session/transaction theo API phiên bản đang dùng. Khi sử dụng routing `neo4j://`, driver có thể gửi truy vấn tới máy chủ thích hợp; bookmark giúp reader yêu cầu quan sát ít nhất tiến độ giao dịch liên quan, nhưng cũng có thể phải chờ hoặc gặp lỗi khi các replica cần thiết chưa theo kịp hoặc mạng bị phân tách.

Ví dụ trình bày ranh giới:

~~~text
Tạo Order (write transaction)
       |
       v
Lấy bookmark / causal context
       |
       v
Đọc Order ở session khác, truyền causal context
       |
       v
Nếu replica chưa bắt kịp: chờ / retry có giới hạn / báo lỗi
không được âm thầm trả "không có Order" như kết luận vĩnh viễn.
~~~

Không dựa vào `ORDER BY` hay index graph để sửa lỗi replica chưa nhận transaction. Chỉ mục cải thiện **đường tìm kiếm**, còn bookmark/transaction/routing liên quan đến **bảo đảm quan sát cập nhật**.

### 9.2. Không kết luận “Neo4j luôn CP ở mọi API”

Hành vi thực tế phụ thuộc standalone hay cluster, role của node, routing, transaction type, read mode, bookmark và phiên bản Neo4j. Một node đọc trễ phục vụ truy vấn recommendation có thể đáp ứng mục tiêu sản phẩm, trong khi nghiệp vụ cần ghi đơn hàng phải tuân theo consensus. Vì vậy hãy ghi **bảo đảm của đường thao tác** thay vì dùng một nhãn sản phẩm cho tất cả.

## 10. So sánh các lựa chọn từ góc nhìn ứng dụng Java

| Vấn đề | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Cơ chế nhân bản chủ đạo cần xem | Replica set/sharding, primary election, write/read concerns | Primary–replica async, Sentinel/Cluster và slot failover | Replicas theo partition; consistency level; LWT | Cluster transaction/leader/quorum, routing, causal bookmarks |
| Đọc có thể cũ khi nào? | Secondary/read concern/routing cho phép lag | Cache/replica trễ, TTL và invalidation | Replica chưa đồng bộ, CL và topology | Follower/secondary hoặc graph projection chưa theo kịp |
| Ghi khi nhóm client thiếu điều kiện phối hợp | Có thể lỗi khi không có writable primary hoặc không đáp ứng majority write concern | Tùy topology; Cluster có thể từ chối thao tác, replica async có nguy cơ mất ghi | CL quorum/ALL hoặc LWT có thể không đạt; ONE có đánh đổi khác | Ghi cần leader/consensus có thể bị từ chối hoặc chờ |
| Bảo đảm mạnh hơn cần xem xét | Majority write concern, readConcern thích hợp, transaction trên phạm vi hỗ trợ | Thiết kế source of truth khác, cấp quyền/hạn mức hoặc cơ chế đồng thuận ngoài Redis | Quorum cho một số mục tiêu, LWT cho conditional update theo phạm vi hỗ trợ | Transaction clustered và bookmarks cho read-your-writes |
| Không nên suy ra | “Majority read = linearizable cho tất cả query” | “ACK của primary = mọi replica đã bền vững” | “QUORUM luôn linearizable mọi hàng và transaction” | “Bookmark là global linearizability cho mọi thao tác” |

**Không có bảng này nào thay thế compatibility matrix và tài liệu phiên bản thực tế.** Một Java service có thể dùng MongoDB như nguồn có thẩm quyền, Redis làm cache, Cassandra để đọc lịch sử và Neo4j cho quan hệ. Khi đó **toàn bộ pipeline liên kho** thường có độ trễ đồng bộ; không thể suy từ một transaction đã commit ở MongoDB rằng kết quả ngay lập tức hiện ra trên mọi projection.

### 10.1. CAP theo thao tác: chọn bằng bất biến nghiệp vụ

| Nhu cầu | Hành vi hợp lý khi partition | Rủi ro được chấp nhận hoặc tránh |
| --- | --- | --- |
| Xem mô tả sản phẩm | Đọc cache/replica đã có, gắn freshness policy | Chấp nhận stale data trong khoảng xác định |
| Gợi ý sản phẩm | Trả kết quả projection gần nhất hoặc fallback | Có thể thiếu sự kiện mới, không ảnh hưởng tiền |
| Xem lịch sử đơn hàng | Có thể trả dữ liệu trễ với thông báo rõ; hoặc đọc nguồn chính nếu yêu cầu | Không khẳng định “không có đơn” khi projection chưa cập nhật |
| Chốt đơn món cuối | Yêu cầu quyết định có điều kiện tại nguồn có thẩm quyền, từ chối/chờ khi không đủ bảo đảm | Tránh oversell/split-brain |
| Chuyển tiền/số dư | Không xác nhận nếu không thể duy trì invariant và định danh giao dịch | Tránh chi hai lần và trạng thái không thể bù trừ |
| Thu thập telemetry | Có thể đệm hoặc tiếp nhận cục bộ rồi hợp nhất sau | Chấp nhận độ trễ/duplicate nếu pipeline hỗ trợ |

Điểm mấu chốt là **“khả dụng của một trang đọc” không đồng nghĩa “khả dụng của mọi thao tác ghi có invariant”**. API có thể thiết kế chế độ *degraded read-only* trong lúc mất kết nối, nhưng phải công bố rõ khi kết quả có thể cũ.

## 11. Thiết kế mã Java khi kết quả chưa xác định

Một lỗi phổ biến là catch mọi exception rồi trả `false` hoặc `Optional.empty()`. Trong hệ phân tán, **timeout của một lệnh ghi không chứng minh lệnh chưa commit**: có thể chỉ thông điệp phản hồi bị mất. Nếu retry bằng một command mới, tác dụng phụ có thể xảy ra hai lần.

### 11.1. Tách trạng thái nghiệp vụ khỏi lỗi hạ tầng

Một hợp đồng thao tác đặt chỗ có thể được viết rõ:

~~~java
import java.util.UUID;

record ReserveCommand(
    UUID operationId,  // Idempotency key bất biến qua các lần retry.
    String sku,
    long quantity
) {}

sealed interface ReserveOutcome
    permits ReserveOutcome.Committed,
            ReserveOutcome.Rejected,
            ReserveOutcome.Indeterminate {

    record Committed(UUID operationId) implements ReserveOutcome {}

    record Rejected(String reason) implements ReserveOutcome {}

    // Client chưa thể xác nhận thao tác đã commit hay chưa.
    record Indeterminate(UUID operationId) implements ReserveOutcome {}
}

interface InventoryGateway {
    // Implementation tự chịu trách nhiệm consistency boundary và dedup.
    ReserveOutcome reserve(ReserveCommand command);
    ReserveOutcome lookupDecision(UUID operationId);
}
~~~

`Indeterminate` không phải thành công cũng không phải từ chối vì hết hàng. Nó báo rằng client **không biết kết quả chắc chắn**. Service có thể dùng `operationId` tra lại quyết định tại nguồn có thẩm quyền hoặc yêu cầu khách thử lại **cùng operation ID**, nếu backend bảo đảm idempotency theo command.

Lưu ý: chỉ đưa UUID vào request **chưa tạo ra idempotency**. Kho ghi phải có cách lưu **operation ID và tác động nghiệp vụ trong cùng ranh giới nhất quán/atomic phù hợp**, hoặc một workflow có khả năng phục hồi và chống lặp rõ ràng. Nếu ghi trạng thái tồn kho và lưu operation ID tách biệt mà không có cơ chế phối hợp, vẫn có thể xuất hiện “đã trừ kho nhưng không thấy command ID”.

### 11.2. Không tự động retry mọi loại lỗi

| Kết quả/lỗi | Có thể retry? | Điều kiện |
| --- | --- | --- |
| Read timeout của truy vấn chỉ đọc | Có thể, với deadline/backoff | Không mở rộng tải quá mức và chấp nhận consistency của lần đọc khác |
| Write timeout | Chỉ khi idempotency được bảo đảm hoặc có cơ chế tra cứu quyết định | Lệnh có thể đã được áp dụng |
| Conflict do ghi điều kiện thất bại | Thường đọc lại và xử lý nghiệp vụ | Không phải lỗi hạ tầng để retry vô hạn |
| Không đủ quorum / không có leader | Chờ hoặc từ chối theo SLO | Retry liên tục không làm node thiểu số tự có quorum |
| Unauthorized / schema error | Không retry tự động | Cần sửa quyền, cấu hình hoặc dữ liệu |
| Projection trả dữ liệu cũ | Chuyển sang nguồn chính hoặc hiển thị stale theo hợp đồng | Không báo “đã hủy”/“không tồn tại” nếu chỉ vì lag |

Đặt **timeout, overall deadline, circuit breaker và giới hạn retry** phù hợp. Retry ở cả driver và service có thể nhân số lần gửi thực tế; phải biết tầng nào chịu trách nhiệm. Một request thất bại có thể vẫn đang chạy phía server khi client đã hết deadline.

### 11.3. Fencing token và lease không tự bảo đảm độc quyền

Trong một số thiết kế, Java service dùng Redis lock/lease để chỉ một worker xử lý việc quan trọng. Nếu worker A giữ lease nhưng bị dừng lâu, lease hết hạn và worker B nhận lease mới, A có thể hoạt động lại và **ghi muộn**. Vì vậy:

~~~text
Worker A lấy lease #7 ---> bị pause
Lease #7 hết hạn
Worker B lấy lease #8 ---> ghi trạng thái mới
Worker A tiếp tục ------> ghi trạng thái cũ nếu kho đích không kiểm tra token
~~~

Một **fencing token tăng đơn điệu**, được kho có thẩm quyền **kiểm tra khi ghi**, có thể ngăn worker giữ lease cũ ghi đè dữ liệu mới. Chỉ kiểm tra token tại Redis mà không buộc backend đích từ chối token cũ là chưa đủ. Phải thiết kế cách cấp token an toàn trong các tình huống partition và failover.

## 12. Khi ứng dụng kết hợp nhiều NoSQL: CAP của một kho không đủ

Giả sử quy trình:

~~~text
Java Order Service
    |
    +--> MongoDB: tạo đơn (nguồn có thẩm quyền)
    |
    +--> Redis: cache OrderView
    |
    +--> Cassandra: orders_by_customer (read model)
    |
    +--> Neo4j: (:Customer)-[:PLACED]->(:Order)
~~~

Một transaction ở MongoDB **không tự commit đồng thời** trên Redis, Cassandra và Neo4j. Dù mỗi thành phần có bảo đảm cục bộ mạnh, trạng thái đọc xuyên các kho vẫn có thể khác nhau. Network partition hoặc backlog trong pipeline sự kiện làm tăng độ trễ này.

Thiết kế thường dùng là **một nguồn quyết định**, phát sự kiện theo cơ chế đáng tin cậy (ví dụ transactional outbox tại nơi phù hợp), các consumer cập nhật projection **có idempotency**, và hệ thống có thể phát lại hoặc xây lại projection từ dữ liệu gốc.

### 12.1. Quy tắc cho trạng thái người dùng nhìn thấy

- Sau `POST /orders` thành công, trả `orderId` và quyết định commit từ nguồn có thẩm quyền; không đòi Cassandra/Neo4j đã đồng bộ nếu workflow không hứa điều đó.
- Nếu trang lịch sử đọc từ Cassandra chưa thấy đơn mới, có thể hiển thị “đang đồng bộ”, đọc trực tiếp nguồn chính hoặc cung cấp trạng thái freshness cụ thể.
- Nếu Redis cache mất kết nối, không tự suy rằng MongoDB cũng mất dữ liệu; có thể fallback theo khả năng chịu tải và SLO.
- Nếu phát sự kiện thất bại, không giả vờ projection đã cập nhật; cần outbox/retry/dead-letter và monitoring theo thiết kế.
- Nếu workflow có tác động bên ngoài (thanh toán, vận chuyển), phải có saga/compensation khi thích hợp và cơ chế idempotency; **bù trừ** không luôn có thể đảo ngược hoàn toàn tác động đã xảy ra.

Trong hệ này, “chọn CP hay AP” nên được thay bằng câu hỏi thực tế hơn: **“Bước nào có quyền xác nhận quyết định không thể vi phạm invariant, bước nào có thể chấp nhận projection trễ, và bước nào phải trả Unknown khi mất liên lạc?”**

## 13. PACELC: lựa chọn còn tồn tại khi mạng khỏe

CAP tập trung vào điều gì không thể cùng bảo đảm **khi mạng bị phân tách**. Trong nhiều hệ, kể cả khi mạng khỏe, có thêm đánh đổi giữa **độ trễ** và **mức nhất quán**. Cách ghi nhớ **PACELC** nói:

~~~text
If Partition (P):
    tradeoff Availability (A) vs Consistency (C)
Else (E):
    tradeoff Latency (L) vs Consistency (C)
~~~

Ví dụ đọc từ replica gần người dùng có thể giảm RTT nhưng không nhất thiết thấy ghi mới nhất; đợi quorum hoặc đọc primary có thể tăng latency nhưng cải thiện một số bảo đảm. Tùy cấu hình và workload, **đường đọc mạnh hơn không nhất thiết lúc nào cũng chậm hơn một cách tuyệt đối**, và read-local không luôn bảo đảm availability trong mọi sự cố.

PACELC là **khung tư duy bổ sung**, không phải cách gắn nhãn chính xác tuyệt đối lên từng sản phẩm hay chứng minh formal về tất cả giao thức. Hãy đọc service-level contract, thử nghiệm latency và failure mode trong topology cụ thể.

## 14. Kiểm thử tình huống phân tách mạng có kiểm soát

Chạy unit test khi tất cả node cùng mạng là chưa đủ. Để đánh giá quyết định nhất quán, cần fault injection trong môi trường thử nghiệm an toàn với **topology phù hợp**: MongoDB replica set, Redis Cluster/Sentinel, Cassandra nhiều replica hoặc Neo4j cluster nếu workload dùng các khả năng đó.

Một ma trận thử nghiệm:

| Kịch bản | Cần kiểm tra | Dấu hiệu thiết kế lỗi |
| --- | --- | --- |
| Mạng khỏe, ghi rồi đọc ngay | Mức read-your-writes theo hợp đồng và latency baseline | Trả stale dù API hứa đọc sau ghi |
| Tách cluster 3 node thành 2+1 | Bên nào có quyền ghi; bên nào phải từ chối; thời gian phát hiện | Hai phía cùng xác nhận một ghi đòi hỏi độc quyền |
| Client đang kết nối phía thiểu số | Lỗi nào trả về; deadline, retry và failover | Trả `200` hoặc `NotFound` thay vì trạng thái không sẵn sàng |
| Mất response sau commit | Request lặp với cùng `operationId` | Ghi/thu tiền hai lần |
| Ghi đồng thời cùng một số tồn kho | LWT/conditional write/transaction có chặn oversell không | Hai client cùng nhận “đã giữ hàng cuối” |
| Replica đọc trễ | MongoDB readConcern, Cassandra CL, Neo4j bookmark hoặc Redis cache policy | Không phân biệt stale với trạng thái không tồn tại |
| Mạng được nối lại | Replica hội tụ, conflict resolution, repair/backfill | Dữ liệu bị mất âm thầm hoặc projection vĩnh viễn lệch |
| Node chậm thay vì mất hoàn toàn | P99 latency, retry storm, circuit breaker | Hệ tự tạo quá tải vì chờ/retry dây chuyền |
| Đổi leader/primary sau partition | Có split-brain, rollback, lag hoặc lỗi routing không | Ứng dụng tiếp tục gửi ghi tới node cũ |
| Cache và kho chính phân tách | Fallback, stale threshold, negative cache | Coi Redis miss là đơn hàng bị xóa |

Có thể dùng công cụ mô phỏng mạng như **Toxiproxy**, quy tắc firewall hoặc network fault injection của môi trường thử nghiệm. Không thực hiện thí nghiệm cắt mạng hoặc gây mất quorum trên production khi chưa có runbook/ủy quyền phù hợp. Một test chỉ kill process chưa mô phỏng được đầy đủ việc node **vẫn sống nhưng không thể liên lạc**.

### 14.1. Cần ghi nhận gì trong test?

Theo từng yêu cầu, lưu:

~~~text
operationId / correlationId
tenant / loại nghiệp vụ (không lộ dữ liệu nhạy cảm)
node hoặc region được định tuyến
consistency/readConcern/writeConcern áp dụng
startedAt, deadline, completedAt, latency
kết quả: Found / Committed / Rejected / Indeterminate / Error
retry count, exception category
cluster state và thời điểm bắt đầu/kết thúc partition
~~~

Không đặt UUID đơn hàng hay tenant ID có cardinality cao làm **metric label** vô giới hạn; lưu chúng trong trace/log có chính sách bảo mật và retention phù hợp. Các metric quan trọng gồm **failed quorum requests**, election/failover duration, stale read rate, unknown commit outcomes, replica lag, latency p95/p99, retry rate, conflict rate và projection backlog.

Đặc biệt phải đo **độ trễ phát hiện sự cố**: trước khi các node nhận biết phân tách, một số client có thể vẫn nhận các kiểu phản hồi khác nhau. Kết luận hành vi không nên chỉ dựa vào một giây sau khi cưỡng ép firewall.

## 15. Những hiểu lầm thường gặp về CAP

**“CAP nghĩa là chọn đúng hai trong ba thuộc tính.”** Với một hệ thực sự phải chịu partition, không thể chọn bỏ tác động của partition bằng cấu hình. Đánh đổi C/A xuất hiện trong những khoảng xảy ra sự cố, theo thao tác và bảo đảm cụ thể.

**“C trong CAP là C của ACID.”** C của CAP nói về linearizability trong mô hình liên quan. C của ACID nói về việc transaction giữ các ràng buộc nhất quán của database; đó không phải cùng một định nghĩa. Một hệ có transaction ACID trong một node không vì thế có bảo đảm linearizable cho toàn bộ hệ phân tán.

**“Availability trong CAP có nghĩa luôn trả HTTP 200 trong 50 ms.”** CAP không định nghĩa latency bound theo cách đó; trả 200 cho một ghi chưa xác định cũng là sai hợp đồng. Phải tách khả dụng của phép toán, độ trễ vận hành và tính trung thực của kết quả.

**“NoSQL đều AP, SQL đều CP.”** Không đúng. Mỗi sản phẩm có mô hình triển khai, lựa chọn nhất quán, giới hạn transaction và failure behavior riêng. MongoDB, Redis, Cassandra, Neo4j đều có các quyết định khác nhau theo topology và thao tác.

**“Cassandra QUORUM tạo linearizability mặc định.”** Quorum overlap là một yếu tố, không thay thế CAS/LWT và các giả định về cách giải quyết ghi đồng thời.

**“Redis có replica nên ACK của SET không thể mất.”** Replication bất đồng bộ và failover có thể dẫn tới mất ghi trong những trường hợp nhất định. `WAIT` hay persistence option phải được hiểu đúng giới hạn.

**“Sau khi partition hồi phục, cứ lấy timestamp mới nhất là xong.”** LWW có thể ghi đè thao tác hợp lệ, làm mất dữ liệu hoặc vi phạm bất biến. Conflict resolution phải theo kiểu dữ liệu/nghiệp vụ và cả cơ chế khôi phục projection.

**“Client timeout nghĩa là ghi thất bại.”** Phản hồi có thể mất sau khi server đã commit. Không retry non-idempotent operation bằng ID mới mà chưa xác định kết quả.

**“Có thể đạt tính nhất quán mạnh chỉ bằng đặt cache TTL ngắn.”** TTL hạn chế thời gian lưu cache trong điều kiện bình thường nhưng không thiết lập ranh giới commit/consensus với nguồn chính. Không dùng cache cho quyết định bất biến nếu không có cơ chế phối hợp đúng.

## 16. Bài tập vận dụng và câu hỏi tự kiểm tra

Một hệ thống thương mại có:

- **MongoDB** lưu đơn hàng chính và kết quả đặt hàng đã commit.
- **Redis** cache tình trạng hiển thị sản phẩm và giỏ hàng.
- **Cassandra** lưu sự kiện/đơn hàng phục vụ truy vấn lịch sử theo khách.
- **Neo4j** lưu quan hệ gợi ý sản phẩm và khách hàng.

Khi có hai datacenter mất kết nối với nhau trong 90 giây, các mục tiêu là: người dùng vẫn xem được mô tả sản phẩm, không xác nhận bán vượt kho, người đã tạo đơn không bị trả nhầm 404 nếu projection chưa cập nhật, và sau phục hồi hệ thống có thể đối soát mọi thao tác.

**Yêu cầu thực hiện:**

1. Xác định **nguồn có thẩm quyền** cho tồn kho và quyết định đơn hàng; kho nào chỉ là cache hoặc projection. Giải thích tại sao không thể xác nhận độc lập hai đơn mua món cuối trên hai phía.
2. Vẽ lịch sử ghi/đọc phân tách mạng để chỉ ra một trường hợp vi phạm linearizability nếu hai phía đều tiếp tục trả thành công.
3. Với cluster RF=3, so sánh trường hợp `R=1, W=1` và `R=2, W=2` ở mức điều kiện khả dụng; nêu vì sao đây **chưa phải chứng minh linearizability** cho Cassandra thường.
4. Chọn chính sách cho từng API: `GET /products/{id}`, `POST /reservations`, `GET /orders/{id}`, `GET /recommendations`. Nêu khi nào trả stale, khi nào chờ, khi nào từ chối.
5. Viết hợp đồng Java có `operationId`, kết quả `Committed`/`Rejected`/`Indeterminate` và quy trình truy vấn lại khi ghi timeout. Xác định nơi lưu idempotency key cùng với quyết định nghiệp vụ.
6. Mô tả một thí nghiệm partition 2+1; đo khả năng ghi từng phía, thời gian failover, số ghi có kết quả chưa xác định, dữ liệu trùng và độ trễ đồng bộ projection sau khôi phục.
7. Nêu cách xử lý khi Redis đã cache `stock=1` nhưng nguồn chính đã trừ về `0`; giải thích tại sao chỉ dùng Redis cache để xác nhận đơn là sai trong kiến trúc đã chọn.

Một lời giải tốt không nhất thiết chọn “mọi request phải khả dụng” hoặc “mọi request phải nhất quán mạnh”. Nó phải **chỉ ra ranh giới chịu trách nhiệm quyết định**, hành vi chấp nhận được khi mạng phân tách, và cách khôi phục sau khi sự cố chấm dứt.

## 17. Nguyên tắc cần ghi nhớ

**CAP không phải nhãn sản phẩm; đó là giới hạn bảo đảm khi các node không thể trao đổi thông tin.** Với dữ liệu nhân bản, ta cần xác định rõ thao tác nào đòi hỏi linearizability/consensus, thao tác nào chấp nhận stale state, và kết quả nào chỉ có thể trả là “chưa xác định” khi mạng lỗi.

Khi dùng **MongoDB**, cần hiểu election, majority write concern, read concern và rollback; với **Redis**, cần hiểu replication bất đồng bộ, cache, Cluster và giới hạn xác nhận replica; với **Cassandra**, cần tách consistency level thường với LWT; với **Neo4j**, cần hiểu consensus cho commit cùng bookmarks cho đọc nhân quả. Cuối cùng, ứng dụng **Java** phải giữ rạch ròi `Committed`, `Rejected`, `NotFound`, `Stale` và `Indeterminate`, quản lý idempotency và thử nghiệm network partition có kiểm soát.

Thiết kế đúng không cố loại bỏ sự cố mạng bằng lời hứa “luôn nhất quán và luôn sẵn sàng”. Nó công bố được **bất biến nào không được vi phạm, dịch vụ nào có thể suy giảm và cách kiểm chứng hoặc hòa giải dữ liệu sau khi kết nối phục hồi**.
