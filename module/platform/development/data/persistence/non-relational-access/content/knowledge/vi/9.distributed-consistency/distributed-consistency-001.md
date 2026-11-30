# Nhất quán mạnh, nhất quán cuối cùng và những bảo đảm cần đọc rõ

## 1. Vì sao cần hiểu chính xác từ “nhất quán”?

Ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j có thể đọc cùng một dữ liệu ở nhiều thời điểm hoặc trên nhiều bản sao. Khi mạng chậm, một node vừa lỗi, replica chưa bắt kịp, hoặc thông điệp cập nhật giữa các kho chưa được xử lý, hai lời gọi đọc hợp lệ có thể trả **hai giá trị khác nhau**.

Ví dụ, sản phẩm `P-101` có giá 100.000 VND. Người quản trị đổi giá thành 120.000 VND và nhận phản hồi “đã lưu”, nhưng một khách hàng khác vẫn nhìn thấy giá cũ từ cache Redis hoặc một replica chưa cập nhật. Câu hỏi kỹ thuật là:

> Phản hồi ghi thành công đã bảo đảm điều gì? Lần đọc kế tiếp phải nhìn thấy giá trị mới trong phạm vi nào, qua endpoint nào, và dưới những điều kiện lỗi nào?

Trong chương **Nhất quán phân tán** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, ta học cách đọc đúng những lời cam kết như *strong consistency*, *linearizability*, *eventual consistency*, *read-your-writes*, *quorum* và *transaction*. Mục tiêu là thiết kế truy cập NoSQL trong Java với yêu cầu rõ ràng về chỉ mục, giao dịch, phản hồi lỗi, mở rộng và độ trễ; không suy ra ngữ nghĩa chỉ từ nhãn “NoSQL”.

Sau bài này, người học có thể:

1. Phân biệt **tính nhất quán quan sát được**, **tính nguyên tử**, **độ bền**, **khả dụng** và **độ mới của dữ liệu**.
2. So sánh linearizability, serializability, causal/session consistency và eventual consistency.
3. Đọc đúng các tùy chọn MongoDB read/write concern, Redis replication, Cassandra consistency level và Neo4j transaction/bookmark.
4. Giải thích vì sao không thể dùng một cấu hình của từng driver để bảo đảm nhất quán xuyên nhiều kho.
5. Thiết kế hợp đồng đọc/ghi và thử nghiệm các trường hợp replica lag, timeout, failover, ghi trùng hoặc sự kiện đến sai thứ tự.

## 2. Phân biệt tính nhất quán với các thuộc tính khác

Trong một hệ phân tán, những từ sau liên quan nhưng không đồng nghĩa:

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Consistency / tính nhất quán đọc-ghi** | Một lần đọc được phép nhìn thấy phiên bản nào so với các lần ghi? | Sau khi A nhận ghi thành công, B có bắt buộc thấy dữ liệu mới? |
| **Atomicity / tính nguyên tử** | Những thay đổi nào cùng được áp dụng hoặc cùng không được áp dụng? | Ghi giá và log thay đổi trong một transaction MongoDB |
| **Isolation / cô lập giao dịch** | Các giao dịch đồng thời được phép quan sát ảnh hưởng của nhau ra sao? | Hai lần cập nhật số lượng có bị mất cập nhật không? |
| **Durability / độ bền** | Khi hệ thống báo ghi thành công, dữ liệu chịu được những dạng lỗi nào? | Ghi đã được journal, replicate hay còn ở bộ nhớ? |
| **Availability / khả dụng** | Khi một thành phần lỗi, hệ thống còn có thể đáp ứng yêu cầu không? | Có cho đọc từ replica khi primary không khả dụng? |
| **Latency / độ trễ** | Để đáp ứng điều kiện trên, người dùng phải chờ bao lâu? | Đợi thêm replica xác nhận có thể tăng thời gian ghi |
| **Staleness / độ cũ** | Giá trị đọc chậm hơn nguồn bao nhiêu phiên bản/thời gian? | Cache trả version 7 khi nguồn đã ở version 9 |

Một lệnh ghi **nguyên tử** không mặc nhiên được **đọc nhất quán mới nhất** trên mọi replica. Một phản hồi ghi theo mức acknowledgment cụ thể cũng không đồng nghĩa dữ liệu có **độ bền tuyệt đối** trong mọi tình huống hỏng đĩa, lỗi phần mềm hay vận hành.

### 2.1. Giao dịch ACID không đồng nghĩa “luôn đọc giá trị mới nhất”

ACID gồm atomicity, consistency (theo nghĩa ràng buộc bất biến dữ liệu), isolation và durability. Chữ **C trong ACID** nói về việc giao dịch bảo toàn các ràng buộc/điều kiện hợp lệ của hệ, không phải tự động có cùng ý nghĩa với **consistency model giữa các replica**.

Một database hỗ trợ transaction ACID vẫn có thể phục vụ truy vấn từ replica chậm cập nhật, tùy cấu hình đọc, topology và cam kết của hệ thống.

### 2.2. Phạm vi của bảo đảm là phần bắt buộc

Khi đọc tài liệu sản phẩm hoặc đánh giá driver, hãy luôn hỏi:

- Bảo đảm áp dụng cho **một khóa**, **một tài liệu**, **một partition**, **một transaction**, **một phiên client**, **một database**, hay **nhiều hệ dữ liệu**?
- Áp dụng khi đọc từ **primary/leader** hay cả **secondary/follower**?
- Yêu cầu **mức ghi xác nhận** và **mức đọc** nào?
- Điều gì xảy ra khi mất mạng, chuyển leader hoặc client timeout?
- Bảo đảm áp dụng cho **lệnh hoàn tất thành công** hay bao gồm cả lệnh đang chạy dở?
- Có phụ thuộc session, bookmark, token phiên bản hay một middleware đặc biệt không?

Một cụm từ như “đọc nhất quán mạnh” mà không trả lời các câu hỏi trên là chưa đủ để xây API đúng.

## 3. Nhất quán mạnh: linearizability và thứ tự thời gian thực

### 3.1. Linearizability là gì?

**Linearizability** là mô hình trong đó mỗi thao tác đơn lẻ có thể được hình dung như xảy ra tại **một thời điểm** giữa lúc bắt đầu và lúc hoàn tất, đồng thời giữ **thứ tự thời gian thực** của các thao tác không chồng lấn.

Giả sử thao tác ghi `x = 2` đã được xác nhận hoàn tất. Một lần đọc `x` bắt đầu **sau** thời điểm xác nhận đó, trên cùng đối tượng được bảo vệ bởi hợp đồng linearizable, phải nhìn thấy `2` hoặc giá trị của một lần ghi mới hơn; không thể trả một phiên bản cũ chỉ do replica chưa cập nhật.

```mermaid
sequenceDiagram
    participant A as Client A
    participant DB as Consistent store
    participant B as Client B
    A->>DB: write(x = 2)
    DB-->>A: success
    Note over A,B: write hoàn tất trước khi read bắt đầu
    B->>DB: read(x)
    DB-->>B: x = 2 hoặc phiên bản mới hơn
```

Linearizability cho một khóa **không tự suy ra** một transaction gồm nhiều khóa cũng nguyên tử hoặc cô lập ở mức mong muốn.

### 3.2. “Strong consistency” thường là nhãn chưa đủ cụ thể

Tài liệu sản phẩm có thể dùng chữ *strong* cho những bảo đảm khác nhau: đọc từ leader, đọc quorum, serializable transaction hay linearizable operation. Khi thiết kế một use case, nên thay câu mơ hồ “phải strong” bằng phát biểu kiểm chứng được:

> “Khi API đổi trạng thái đơn hàng trả thành công, mọi lần đọc trạng thái mới bắt đầu sau đó qua endpoint chính thức phải quan sát trạng thái đó hoặc mới hơn, trong điều kiện vận hành mà hợp đồng công bố.”

Sau đó xác minh database thực sự cung cấp bảo đảm cần thiết trong topology/configuration đang dùng.

### 3.3. Serializability không giống linearizability

**Serializability** là mức cô lập giao dịch: kết quả của các giao dịch đồng thời phải tương đương **một thứ tự chạy tuần tự nào đó**. Thứ tự tuần tự đó không nhất thiết giữ thời gian thực giữa các giao dịch không chồng lấn. **Strict serializability** mạnh hơn ở chỗ kết hợp tính tuần tự của giao dịch với ràng buộc thời gian thực.

| Bảo đảm | Trọng tâm | Điều không nên suy ra |
| --- | --- | --- |
| Linearizability | Thứ tự thời gian thực của thao tác trên đối tượng | Có transaction nhiều khóa |
| Serializability | Kết quả các transaction như chạy tuần tự | Thứ tự đó phải giữ real-time |
| Strict serializability | Transaction tuần tự và giữ real-time | Có sẵn chỉ vì hệ nói “ACID” |
| Snapshot isolation | Transaction đọc snapshot nhất quán theo cơ chế hệ thống | Luôn ngăn được mọi kiểu *write skew* |
| Read committed | Không đọc một số trạng thái chưa commit theo mô hình kho | Không gặp non-repeatable read/phantom |

Không đặt dấu bằng giữa `readConcern: "majority"`, consistency level `QUORUM`, transaction ACID và strict serializability.

## 4. Eventual consistency: hội tụ khi các cập nhật dừng

**Eventual consistency (nhất quán cuối cùng)** diễn đạt rằng nếu **không tiếp tục có cập nhật** và hệ thống có thể trao đổi/đồng bộ trở lại trong các điều kiện giả định của mô hình, các bản sao cuối cùng sẽ hội tụ về trạng thái phù hợp.

Điều nó **không hứa** khi không có cơ chế bổ sung:

- Không bắt buộc lần đọc ngay sau ghi phải thấy bản mới.
- Không mặc định chặn được việc một client thấy dữ liệu mới rồi lần sau thấy dữ liệu cũ.
- Không có một thời hạn cố định như “luôn cập nhật trong 2 giây”.
- Không tự quy định cách giải quyết nhiều ghi đồng thời/xung đột.
- Không mặc định bảo đảm phiên bản cuối cùng là ý định nghiệp vụ đúng nếu quy tắc hòa giải xung đột sai.

Ví dụ hai replica của cùng một bản ghi:

```text
T0: Replica A = v1 ; Replica B = v1
T1: A nhận ghi v2 và trả ACK theo mức cho phép
T2: B chưa nhận v2, một lượt đọc B trả v1
T3: Sau đồng bộ/repair, B nhận v2
T4: A và B cùng trả v2 (nếu không có ghi/xung đột mới)
```

Trong hệ có **truy vấn qua cache** hoặc **projection bất đồng bộ**, eventual consistency có thể đến từ **kiến trúc ứng dụng**, ngay cả khi kho nguồn có bảo đảm mạnh trong phạm vi của nó. Ví dụ MongoDB là nguồn dữ liệu mới nhất của sản phẩm nhưng Redis/Neo4j vẫn hiển thị phiên bản cũ cho đến khi consumer xử lý sự kiện.

### 4.1. Eventual không đồng nghĩa bounded staleness

**Bounded staleness** có thêm ràng buộc: mức dữ liệu cũ không vượt một giới hạn cụ thể về phiên bản hoặc thời gian trong điều kiện được định nghĩa.

Một SLO kiểu “99% thay đổi được phản ánh trên trang gợi ý trong 5 giây” là **mục tiêu đo lường của hệ thống**, không tự động biến mô hình eventual consistency của các component thành bảo đảm chặt với mọi trường hợp lỗi.

Nếu nghiệp vụ đòi giới hạn cứng, phải xem chính xác hệ thống có hỗ trợ, kiểm chứng và duy trì được nó khi phân hoạch mạng hay khi consumer ngừng nhiều phút hay không.

## 5. Các bảo đảm trung gian: đọc trong phiên và quan hệ nhân quả

Không phải use case nào cũng cần linearizability toàn cục. Một số trải nghiệm quan trọng chỉ cần **bảo đảm theo client/session** hoặc **thứ tự nhân quả**.

| Bảo đảm | Ý nghĩa thực tế | Ví dụ |
| --- | --- | --- |
| **Read-your-writes** | Client đọc lại sẽ thấy kết quả các ghi trước đó của chính nó, trong điều kiện phiên/đọc đã xác định | Người sửa hồ sơ thấy tên mới khi quay lại trang |
| **Monotonic reads** | Một client không nhìn thấy phiên bản cũ hơn phiên bản đã đọc trước đó | Trang A vừa thấy trạng thái 8, trang B không quay về 6 |
| **Monotonic writes** | Các ghi từ một client được áp dụng theo thứ tự mong đợi | Ghi trạng thái “đã duyệt” rồi “đã giao” không bị đảo ngược |
| **Writes-follow-reads** | Ghi sau khi đã đọc một phiên bản phụ thuộc vào phiên bản đó theo trật tự nhân quả | Bình luận phản hồi bài viết vừa đọc |
| **Causal consistency** | Nếu sự kiện B phụ thuộc nhân quả vào A, người quan sát được B cũng phải quan sát A trước hoặc cùng lúc theo hợp đồng | Nhận thông báo trả lời phải thấy bình luận gốc |

Causal consistency bảo vệ **quan hệ “xảy ra trước”** giữa các thao tác, còn những thao tác độc lập không nhất thiết có một thứ tự toàn cục. Bảo đảm theo session có thể cần token, bookmark hoặc cùng một context; khi sang thiết bị mới hoặc tạo session mới mà không chuyển thông tin, không mặc định bảo đảm vẫn còn.

### 5.1. Hai lời gọi đọc cùng endpoint không nhất thiết là cùng phiên

Giả sử người dùng POST cập nhật rồi GET qua load balancer đến node/replica khác. Nếu không có cơ chế bảo đảm read-your-writes, GET có thể thấy bản cũ. Một thiết kế có thể:

1. Đọc từ nguồn có bảo đảm cần thiết thay vì replica/cache tùy ý.
2. Dùng session causally consistent hoặc bookmark/token khi công nghệ hỗ trợ.
3. Trả `version` sau ghi; lần đọc sau yêu cầu bản có `version >= expectedVersion` hoặc chờ trong giới hạn.
4. Hiển thị trạng thái “đang đồng bộ” cho projection không ảnh hưởng quyết định nghiệp vụ.

**Token phiên bản không tự làm replica cập nhật nhanh hơn**; nó giúp phát hiện bản cũ, chờ/fallback hay trả lỗi có nghĩa.

## 6. Các bất thường đọc/ghi cần biết

| Hiện tượng | Mô tả | Rủi ro nghiệp vụ |
| --- | --- | --- |
| **Stale read** | Đọc giá trị cũ hơn một ghi đã được xác nhận ở nơi khác | Hiển thị thông tin đã thay đổi không chính xác |
| **Non-repeatable read** | Cùng một giao dịch/luồng đọc một giá trị hai lần thấy khác nhau | Logic tính toán dựa trên giả định dữ liệu không đổi |
| **Lost update** | Hai cập nhật đồng thời làm mất thay đổi của một bên | Số lượng tồn kho hoặc cấu hình bị ghi đè |
| **Write skew** | Hai transaction cùng dựa trên một snapshot và sửa các bản ghi khác nhau làm sai bất biến chung | Hai quản trị viên cùng hủy ca trực cuối cùng |
| **Fractured read** | Đọc một tập dữ liệu phản ánh các phiên bản không cùng điểm nhất quán | Thấy tổng tiền mới nhưng chi tiết đơn hàng cũ |
| **Read going backward** | Một client đọc v8 rồi đọc v7 | Giao diện trạng thái quay ngược |
| **Concurrent write conflict** | Hai ghi không có thứ tự nhân quả rõ và cần giải quyết | Một bản cập nhật bị hòa giải mất |

Ví dụ *lost update*:

```text
T0: stock = 10
A: read stock = 10
B: read stock = 10
A: write stock = 9
B: write stock = 9
Kết quả: 9 (đúng lẽ là 8 nếu A và B đều bán một đơn vị)
```

Không chỉ tăng “mức đọc” là giải quyết được. Nghiệp vụ cần một lệnh cập nhật nguyên tử có điều kiện, version/CAS, transaction phù hợp hoặc mô hình xử lý khác. Độ mới của dữ liệu và tính đúng đắn của cập nhật đồng thời là hai bài toán liên quan nhưng riêng biệt.

## 7. CAP: nói đúng về sự đánh đổi

Định lý CAP xét tình huống **phân hoạch mạng** trong một mô hình hệ phân tán nhất định: không thể đồng thời bảo đảm đầy đủ **linearizable consistency** và **availability** cho mọi yêu cầu khi một số node không thể liên lạc.

- **C:** thường được hiểu là mô hình tương đương single-copy linearizability trong phát biểu CAP, không phải mọi loại “consistency”.
- **A:** mỗi yêu cầu đến một node vẫn đang hoạt động phải nhận phản hồi có nghĩa theo mô hình, không phải một tỉ lệ uptime SLA trong kinh doanh.
- **P:** có phân hoạch mạng khiến các nhóm node không trao đổi được thông điệp.

Khi không có partition, vẫn có trade-off về latency/chi phí đồng bộ, nhưng khẩu hiệu “chọn hai trong ba” không diễn đạt đầy đủ thiết kế thực tế. Hầu hết hệ thống không thể ngăn phân hoạch mạng bằng cách chọn cấu hình, nên phải quyết định **hành vi trong thời gian partition** và những đặc tính cần giữ trước khi phục hồi.

Một dịch vụ có thể **từ chối ghi quan trọng** để bảo vệ tính đúng đắn, đồng thời **cho phép đọc cache cũ** của tính năng không quan trọng. Vì vậy nhãn “cả hệ này CP/AP” không mô tả hết hành vi từng thao tác.

### 7.1. Nên hỏi gì thay cho “DB này thuộc CP hay AP?”

- Khi leader không thể đạt quorum, thao tác ghi có **bị từ chối** hay được chấp nhận cục bộ?
- Đọc có được phục vụ từ replica không đủ mới không?
- Phản hồi timeout nói về lỗi đọc, lỗi mạng hay không xác định kết quả ghi?
- Khi mạng phục hồi, các ghi cạnh tranh được hòa giải bằng quy tắc nào?
- Có bước repair/replay và metric kiểm soát dữ liệu cũ không?

Đây là những câu hỏi có thể kiểm chứng bằng tài liệu phiên bản sản phẩm và bằng thử nghiệm lỗi.

## 8. Quorum và vì sao công thức đơn giản chưa đủ

Giả sử một bản ghi được sao chép trên `N = 3` replica. Cấu hình ví dụ yêu cầu **`W = 2` replica xác nhận ghi** và **`R = 2` replica đáp ứng đọc**. Ta có:

\[
R + W = 4 > N = 3
\]

Trong mô hình quorum đơn giản, tập đọc và tập ghi phải **giao nhau ít nhất tại một replica**. Điều này có thể giúp giảm nguy cơ đọc bản cũ, nhưng **không đủ để tự khẳng định linearizability** trong một triển khai thực tế.

Vì sao?

1. Ghi đồng thời có thể xung đột; cần quy tắc thứ tự và chọn phiên bản đúng.
2. Replica có thể dùng timestamp do client/server cấp; lệch đồng hồ hoặc cơ chế last-write-wins ảnh hưởng kết quả.
3. Đọc/quorum có thể khác theo datacenter, topology, node sống và chính sách route.
4. Repair, hint, tombstone, failover và các thao tác điều kiện có ngữ nghĩa riêng.
5. Quorum cho từng khóa không tạo snapshot nhất quán nhiều khóa hay transaction xuyên kho.
6. Khi request timeout, client có thể không biết bao nhiêu replica thực sự đã áp dụng lệnh.

**Quorum là một cơ chế đồng thuận/xác nhận theo một phạm vi, không phải từ đồng nghĩa phổ quát của “nhất quán mạnh”.**

## 9. MongoDB: read concern, write concern và read preference là ba nút khác nhau

MongoDB là document database, nhưng có các tùy chọn kiểm soát **đọc dữ liệu nào**, **xác nhận ghi thế nào** và **đọc từ node nào**.

### 9.1. Phân biệt chính xác ba loại cấu hình

| Cấu hình | Câu hỏi nó trả lời | Một số lựa chọn thường gặp |
| --- | --- | --- |
| **Read concern** | Đọc phải nhìn thấy tập dữ liệu có mức cam kết gì? | `local`, `majority`, `snapshot`, `linearizable` theo điều kiện hỗ trợ |
| **Write concern** | Ghi cần mức acknowledgment/durability nào? | `w:1`, `w:"majority"`, journal/tùy chọn timeout |
| **Read preference** | Lệnh đọc được route tới thành viên nào? | `primary`, `secondary`, các lựa chọn ưu tiên khác |

Một read concern `majority` cho biết dữ liệu đọc đã được đa số xác nhận theo ngữ nghĩa MongoDB, **không tự hứa đó là phiên bản mới nhất tại thời gian thực**. Nếu đọc từ secondary được cho phép, replica lag vẫn có thể ảnh hưởng độ mới.

### 9.2. Java: cấu hình read/write concern theo kho

Ví dụ MongoDB Java Sync Driver (lược bỏ import, `mongoClient` được quản lý ở lifecycle ứng dụng):

```java
MongoCollection<Document> products = mongoClient
    .getDatabase("shop")
    .getCollection("products")
    .withReadConcern(ReadConcern.MAJORITY)
    .withWriteConcern(WriteConcern.MAJORITY)
    .withReadPreference(ReadPreference.primary());

products.updateOne(
    Filters.eq("_id", productId),
    Updates.set("name", newName)
);

Document current = products.find(
    Filters.eq("_id", productId)
).first();
```

Đoạn mã minh họa cách đặt chính sách; **không chứng minh mọi lần đọc song song của mọi client đều linearizable**. Để đạt một bảo đảm, phải thỏa điều kiện cụ thể của read/write concern, read preference, session và topology. Đặt `ReadPreference.primary()` thường giảm một nguồn stale read từ secondary, nhưng không được coi là bảo đảm đủ cho mọi tình huống failover và thao tác đồng thời.

### 9.3. Causal consistency với `ClientSession`

Một session hỗ trợ causal consistency có thể đem lại các bảo đảm theo thứ tự thao tác, trong đó có read-your-writes, **khi sử dụng các mức concern và trình tự phù hợp**. MongoDB quy định phối hợp với majority read concern và majority write concern cho các bảo đảm causal nhất định; cần kiểm tra điều kiện theo phiên bản và cách dùng session.

```java
ClientSessionOptions sessionOptions =
    ClientSessionOptions.builder()
        .causallyConsistent(true)
        .build();

try (ClientSession session =
        mongoClient.startSession(sessionOptions)) {
    products.updateOne(
        session,
        Filters.eq("_id", productId),
        Updates.set("name", newName)
    );

    Document afterWrite = products.find(
        session, Filters.eq("_id", productId)
    ).first();
}
```

Ở đây `products` được cấu hình với majority concerns như ví dụ trước. Session dành cho **một luồng công việc**, không nên dùng đồng thời bởi nhiều thread. Causal consistency không tự cho phép đọc một snapshot nhiều collection theo cùng phiên transaction; đó là yêu cầu khác.

### 9.4. Khi nào xem xét `linearizable` hoặc `snapshot`?

- `linearizable` read concern dành cho một số thao tác đọc từ primary có điều kiện và chi phí riêng; để bảo vệ ngữ nghĩa mong đợi, MongoDB yêu cầu quan tâm cả write concern majority và giới hạn thời gian thực thi (ví dụ `maxTimeMS`) khi có phân hoạch.
- `snapshot` phục vụ việc đọc tập dữ liệu từ một snapshot phù hợp theo khả năng triển khai, thường xuất hiện trong thiết kế transaction; nó trả lời câu hỏi khác với “đọc giá trị mới nhất của một khóa”.
- Transaction nhiều tài liệu của MongoDB có thể bảo đảm nguyên tử trong hệ MongoDB, nhưng không trở thành transaction chung với Redis/Cassandra/Neo4j.

**Cần đọc chính xác tài liệu MongoDB theo phiên bản và topology** trước khi chọn các concern đặc biệt, vì chi tiết điều kiện và chi phí có thể khác nhau.

## 10. Redis: lệnh nguyên tử trên primary, replication có thể bất đồng bộ

Redis thường truy cập rất nhanh qua key, nhưng cần phân biệt **tính nguyên tử của một lệnh** và **tính nhất quán của những bản sao Redis**.

### 10.1. Lệnh tại một Redis instance

Các lệnh đơn như `SET`, `GET` và `INCR` được Redis thực thi theo ngữ nghĩa nguyên tử của từng lệnh tại instance xử lý. Ví dụ hai client cùng `INCR` trên một khóa không làm mất một lần tăng theo kiểu `GET + SET` cạnh tranh.

```java
RedisCommands<String, String> redis = connection.sync();

redis.set("inventory:sku-7", "10");
Long remaining = redis.decr("inventory:sku-7");
// Một lệnh DECR có ngữ nghĩa nguyên tử tại instance Redis xử lý nó.
```

Tuy nhiên, nếu nghiệp vụ yêu cầu “chỉ trừ khi tồn kho còn ít nhất 1”, `DECR` đơn lẻ không tự bảo vệ bất biến tránh số âm. Có thể cần Lua script, lệnh phù hợp hoặc mô hình dữ liệu khác để kiểm tra và cập nhật nguyên tử **trong phạm vi Redis hỗ trợ**.

### 10.2. Replication, failover và dữ liệu cũ

Redis replication phổ biến là **bất đồng bộ**: primary có thể phản hồi ghi trước khi mọi replica nhận được cập nhật. Nếu primary gặp sự cố và replica chậm được nâng lên, một số ghi đã được primary xác nhận có thể không còn trên primary mới, tùy điều kiện lỗi và cấu hình.

Lệnh `WAIT` có thể giúp chờ một số replica **xác nhận đã nhận** các ghi trước đó từ connection trong giới hạn timeout; nhưng **không tự biến Redis thành hệ đồng bộ mạnh hoặc bảo đảm độ bền tuyệt đối**. Cấu hình persistence như RDB/AOF có các rủi ro/đổi chác riêng và không được thay bằng việc đếm acknowledgment replication.

### 10.3. Cache là một mức nhất quán khác

Ngay cả khi MongoDB có một nguồn ghi với concern phù hợp, Redis cache đọc theo khóa vẫn có thể:

- Chứa giá cũ đến khi TTL hết.
- Chưa nhận event invalidate sau commit nguồn.
- Bị một request đọc cũ ghi lại sau khi request ghi mới đã xóa cache.

Với giá thanh toán, không nên lấy cache như nguồn cuối nếu cần một cam kết chặt về giá. Với danh sách gợi ý, chấp nhận cache cũ trong khoảng kiểm soát được có thể là lựa chọn hợp lý.

### 10.4. Redis Cluster và nhiều khóa

Tính nguyên tử của lệnh/transaction cần được xét theo **phạm vi slot/instance** được hỗ trợ. Nhiều khóa rải trên các slot không tự có transaction xuyên cluster. Chọn key/tag/đường truy cập phải xét yêu cầu này, và không được suy ra “Redis nhanh nên nhiều key là một transaction”.

## 11. Cassandra: tunable consistency là cấu hình theo thao tác

Cassandra là hệ wide-column thường dùng replication và cho phép chọn mức xác nhận đọc/ghi. Vì thế hai thao tác trên cùng bảng có thể chọn các **consistency level** khác nhau.

### 11.1. Các mức cần nhận diện

| Consistency level | Ý nghĩa khái quát | Điểm cần lưu ý |
| --- | --- | --- |
| `ONE` | Phản hồi theo một replica phù hợp | Độ trễ thấp hơn trong nhiều tình huống, có thể đọc bản cũ |
| `LOCAL_QUORUM` | Quorum trong local datacenter | Cần cấu hình DC/RF và hiểu phạm vi local |
| `QUORUM` | Quorum theo phạm vi replica được driver/hệ xác định | Không giống “linearizable mọi lúc” |
| `ALL` | Cần tất cả replica phù hợp xác nhận | Khả dụng giảm khi replica không sẵn sàng |
| `SERIAL`, `LOCAL_SERIAL` | Các mức riêng cho pha đồng thuận của thao tác điều kiện/LWT | Không thay thế một write consistency thông thường |

Những mức này áp dụng theo thao tác với điều kiện topology, replication factor, routing và loại câu CQL. **`LOCAL_QUORUM` không có nghĩa replication factor bằng 3**; cấu hình thực tế có thể khác.

### 11.2. Java: chọn consistency trên statement

Ví dụ Cassandra Java Driver 4.x với `CqlSession` và schema đã tồn tại:

```java
SimpleStatement write = SimpleStatement.builder(
        "INSERT INTO product_status_by_id " +
        "(product_id, status) VALUES (?, ?)")
    .addPositionalValues(productId, "ACTIVE")
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

session.execute(write);

SimpleStatement read = SimpleStatement.builder(
        "SELECT status FROM product_status_by_id " +
        "WHERE product_id = ?")
    .addPositionalValue(productId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

Row row = session.execute(read).one();
```

Việc dùng `LOCAL_QUORUM` trong code chỉ minh họa cấu hình; phải chọn theo đặc tính nghiệp vụ, số bản sao, datacenter và khả dụng mong muốn. Trong thực tế, nên prepare các statement dùng lại và truyền cấu hình concern theo một chính sách có kiểm soát, tránh tùy tiện thay đổi trong mọi method.

### 11.3. Quorum không chữa mọi xung đột

Cassandra có cơ chế giải quyết phiên bản dựa trên timestamp cho các mutation thông thường. Hai ghi cạnh tranh với timestamp không theo thứ tự nghiệp vụ mong muốn có thể gây *last-write-wins* khác với “lệnh cuối client gửi là đúng”. Ghi ở mức quorum và đọc ở mức quorum **không tự bảo vệ** một bất biến kiểu “chỉ cho phép đổi trạng thái khi version vẫn bằng 7”.

Khi cần compare-and-set trên một partition phù hợp, xem xét **Lightweight Transaction (LWT)** với điều kiện `IF`. Ví dụ:

```sql
UPDATE product_status_by_id
SET status = 'ARCHIVED', version = 8
WHERE product_id = 'P-101'
IF version = 7;
```

LWT dùng cơ chế đồng thuận có chi phí và các thiết lập consistency/serial consistency riêng. Kết quả trả về có cờ `[applied]`; adapter phải đọc cờ này để phân biệt thành công với **điều kiện không thỏa**. Nó không tự cung cấp transaction nguyên tử nhiều partition hoặc xuyên MongoDB.

### 11.4. Repair, tombstone và dữ liệu cuối cùng hội tụ

Khi replica tạm không nhận ghi, cần hiểu cơ chế hint, repair/anti-entropy và tính nhất quán theo khả năng triển khai. TTL và DELETE tạo **tombstone**; cấu hình gc/repair sai có thể gây vấn đề như dữ liệu bị xóa xuất hiện lại trong một số tình huống. Không coi eventual consistency là “cứ để đó hệ tự sửa mọi sai lệch mãi mãi”.

Với dữ liệu quan trọng, thiết kế backup/repair, chính sách timestamp, consistency và giám sát cụ thể theo phiên bản Cassandra và topology đang dùng.

## 12. Neo4j: transaction ACID và bookmark cho quan hệ nhân quả

Neo4j nổi bật với truy vấn đồ thị, nhưng cũng cần phân biệt bảo đảm **trong transaction** và **đọc qua các thành viên cluster**.

### 12.1. Giao dịch trong database

Một thao tác tạo quan hệ và cập nhật thuộc tính có thể được đặt trong cùng transaction Neo4j. Khi transaction được commit thành công, những thay đổi thuộc phạm vi transaction được áp dụng theo ngữ nghĩa ACID của database.

Ví dụ Java Driver:

```java
try (Session session = driver.session()) {
    session.executeWrite(tx -> {
        tx.run(
            "MATCH (u:User {id: $userId}) " +
            "MATCH (p:Product {id: $productId}) " +
            "MERGE (u)-[:FOLLOWS]->(p)",
            Map.of(
                "userId", userId,
                "productId", productId
            )
        ).consume();
        return null;
    });
}
```

`Session` là ngữ cảnh ngắn hạn; `Driver` dùng chung. Managed transaction function có thể được driver chạy lại khi gặp một số lỗi retryable; callback không nên thực hiện tác dụng phụ bên ngoài Neo4j.

### 12.2. Bookmark giữa các session

Trong Neo4j cluster, **bookmark** biểu diễn quan hệ phụ thuộc giao dịch, giúp một session đọc sau biết phải chờ những cập nhật cần thiết đã được áp dụng trước khi tiếp tục, theo cơ chế causal consistency của driver.

Mô hình khái niệm:

```text
Write session:
  executeWrite(...) thành công
  -> lấy bookmark b

Read session khác:
  tạo session với bookmark b
  -> đọc dữ liệu phụ thuộc vào giao dịch trước
```

Trong ứng dụng Java, có thể dùng `SessionConfig` với bookmarks hoặc bookmark manager theo phiên bản Neo4j Java Driver. Bookmark **không tự truyền giữa mọi request/thiết bị**; ứng dụng phải chuyển hoặc quản lý ngữ cảnh phù hợp khi yêu cầu read-your-writes xuyên session.

Không hiểu bookmark là transaction xuyên MongoDB/Redis, cũng không suy ra một truy vấn từ follower bất kỳ không có bookmark luôn thấy ghi vừa hoàn tất.

### 12.3. Graph projection thường có nhất quán cuối cùng so với nguồn

Nếu MongoDB sở hữu sản phẩm còn Neo4j chỉ dựng đồ thị gợi ý từ event, giao dịch ACID của Neo4j chỉ bảo đảm **việc ghi projection trong Neo4j**. Nó không làm Neo4j nhận event nhanh hơn hay bảo đảm graph ngay lập tức phản ánh cập nhật của MongoDB.

## 13. Đặt các hệ lên cùng một bảng quyết định

| Hệ | Bảo đảm ở phạm vi tiêu biểu | Cấu hình/cơ chế cần đọc | Nhầm lẫn cần tránh |
| --- | --- | --- | --- |
| **MongoDB** | Atomic theo tài liệu; transaction nhiều tài liệu trong môi trường hỗ trợ; read/write concerns | Read concern, write concern, read preference, session và transaction | `majority` nghĩa là “mọi đọc đều latest” |
| **Redis** | Lệnh tại instance xử lý có ngữ nghĩa nguyên tử; replica thường được cập nhật bất đồng bộ | Replica topology, persistence, `WAIT`, slot, TTL, failover | `SET` thành công nghĩa là mọi replica bền vững |
| **Cassandra** | Consistency level theo thao tác, repair/hội tụ; LWT cho điều kiện | RF/DC, `ONE`/`QUORUM`, `SERIAL`, timestamp, repair | `R + W > N` tự bảo đảm serializable nhiều khóa |
| **Neo4j** | ACID transaction trong database; bookmark hỗ trợ causal ordering xuyên session | Transaction, routing, bookmarks, leader/follower, driver retries | Một transaction Neo4j làm kho MongoDB cũng commit |
| **Projection/cache** | Thường hội tụ bất đồng bộ so với nguồn | Outbox, broker, event version, consumer lag, replay | “Nguồn strong” nghĩa là mọi cache/view cũng strong |

Các sản phẩm thay đổi theo phiên bản và cấu hình, vì vậy bảng là **khung câu hỏi kỹ thuật**, không thay thế tài liệu vendor hoặc thử nghiệm trên topology triển khai.

## 14. Khi cần nhiều kho: tính nhất quán là hợp đồng end-to-end

Một ứng dụng có thể dùng MongoDB làm dữ liệu sản phẩm gốc, Redis để cache, Cassandra để lưu sự kiện xem và Neo4j để dựng quan hệ gợi ý.

```mermaid
flowchart LR
    API["Java API"] --> M[("MongoDB\nsource of truth")]
    API --> R[("Redis\ncache")]
    API --> C[("Cassandra\nview events")]
    API --> G[("Neo4j\ngraph projection")]

    M --> O["Transactional outbox"]
    O --> B["Broker"]
    B --> IR["Cache invalidation"]
    B --> IG["Graph projection"]
    IR --> R
    IG --> G
```

Giả sử MongoDB xác nhận đổi tên sản phẩm thành công. Redis có thể chưa nhận invalidation; Neo4j có thể chưa tiêu thụ event; Cassandra event stream có thể đang tồn đọng. **Không có giao dịch phân tán tự động** chỉ vì tất cả adapter được gọi trong một phương thức Java.

### 14.1. Transactional outbox và giới hạn của nó

Khi cập nhật sản phẩm, ghi **tài liệu nguồn và một outbox event** trong cùng MongoDB transaction (nếu topology hỗ trợ). Publisher sau đó phát event. Cách này giúp tránh trường hợp nguồn đã commit nhưng không có **bản ghi ý định phát sự kiện**.

Nó vẫn không mặc định có bảo đảm exactly-once từ nguồn tới mọi đích:

- Publisher có thể phát xong rồi chết trước khi đánh dấu đã phát, dẫn tới gửi trùng.
- Consumer có thể bị ngắt khi đã commit projection nhưng chưa ACK broker.
- Event có thể đến muộn hoặc sai thứ tự nếu có nhiều partition, retry và nguồn cạnh tranh.
- Một projection có thể đi sau nguồn hàng phút nếu consumer hoặc broker lỗi.

### 14.2. Version và consumer idempotent

Ví dụ nguồn phát:

```json
{
  "eventId": "evt-701",
  "aggregateId": "P-101",
  "aggregateVersion": 12,
  "eventType": "ProductRenamed",
  "name": "Áo navy"
}
```

Consumer cần xử lý khi:

```text
Nhận version 13: name = "Áo đen"
Sau đó mới nhận version 12: name = "Áo navy"
```

Đối với projection lưu **trạng thái đầy đủ**, chỉ áp dụng sự kiện khi `event.version > stored.version` và thực hiện kiểm tra cùng cập nhật trong một bước nguyên tử/transaction phù hợp. Việc đặt điều kiện tại application rồi ghi ở lệnh riêng có thể bị race.

Với event kiểu **delta** (“cộng doanh thu 1 lần”), bỏ qua version cũ không đơn giản như state snapshot: cần event ID, thứ tự, sổ các sự kiện đã áp dụng hoặc phép gộp được thiết kế riêng. Không áp dụng cùng một thuật toán cho mọi projection.

### 14.3. Khi hiển thị khác với khi ra quyết định

- Trang gợi ý có thể dùng Neo4j projection với độ trễ đã được công bố.
- Trang sản phẩm có thể dùng Redis cache nhưng phải chịu stale read theo TTL/invalidation.
- Giá cuối khi thanh toán, trạng thái đơn và quyền truy cập quan trọng cần xác nhận với **nguồn sở hữu** theo transaction/consistency contract tương ứng.
- Dashboard hoạt động có thể chấp nhận Cassandra hoặc view bất đồng bộ trễ nếu có chỉ số freshness.

Một kiến trúc tốt **định nghĩa các mức nhất quán khác nhau cho từng nghiệp vụ**, thay vì yêu cầu mọi đường đọc/ghi có cùng mức.

## 15. Thiết kế hợp đồng ứng dụng Java theo yêu cầu nhất quán

### 15.1. Đặt tên port thể hiện ngữ nghĩa

Không bắt mọi caller dùng một interface `getById` chung nếu các đường đọc có ranh giới khác nhau.

```java
public interface AuthoritativeProductReader {
    // Theo hợp đồng đọc nguồn có thẩm quyền, với phiên bản và
    // concern được chỉ định cho use case quan trọng.
    Optional<VersionedProduct> findCurrent(String productId);
}

public interface CachedProductReader {
    // Best-effort: có thể cũ theo TTL và chính sách invalidation.
    Optional<VersionedProduct> findForBrowse(String productId);
}

public interface RecommendationReader {
    // Projection bất đồng bộ; kết quả có thể đi sau nguồn.
    List<String> relatedProductIds(String productId, int limit);
}

public record VersionedProduct(
    String id, String name, long priceVnd, long version
) {}
```

Đây là các **port do ứng dụng định nghĩa**, không phải API của driver. Chúng giúp service chọn đường đọc phù hợp với hành vi nghiệp vụ. Nếu cần đọc ít nhất version 12, có thể mở rộng contract với `minVersion` và quy định phải **chờ trong deadline, fallback hoặc báo trạng thái chưa sẵn sàng** khi nguồn đọc chưa đạt phiên bản đó.

### 15.2. Dùng optimistic locking cho ghi nhạy cảm

Một cách chống lost update khi sửa sản phẩm:

```java
UpdateResult result = products.updateOne(
    Filters.and(
        Filters.eq("_id", productId),
        Filters.eq("version", expectedVersion)
    ),
    Updates.combine(
        Updates.set("name", newName),
        Updates.inc("version", 1L)
    )
);

if (result.getMatchedCount() == 0L) {
    // Cần phân biệt NOT_FOUND và VERSION_CONFLICT
    // bằng quy tắc đọc/đối soát phù hợp với use case.
}
```

Điều kiện `version == expectedVersion` được đánh giá **trong cùng thao tác update** thay vì đọc rồi ghi vô điều kiện. Một thao tác khác cũng sửa version sẽ không cùng match version cũ sau khi thao tác này áp dụng.

Nếu client timeout, không kết luận ghi thất bại: server có thể đã thực hiện lệnh. Với thao tác cần retry an toàn, dùng `requestId` hoặc cơ chế idempotency có lưu kết quả nghiệp vụ, đồng thời phân biệt lỗi chưa thực hiện và **kết quả chưa rõ**.

### 15.3. Metadata hữu ích cho kết quả

Đối với API cần minh bạch về freshness, có thể trả metadata (không nhất thiết mọi API):

```json
{
  "id": "P-101",
  "name": "Áo navy",
  "version": 12,
  "source": "canonical",
  "observedAt": "2026-11-29T09:30:00Z"
}
```

`observedAt` là thời điểm **ứng dụng quan sát**, không chứng minh tính linearizable. Version hữu ích khi được cấp từ một **nguồn có thẩm quyền** theo thứ tự cập nhật rõ ràng; timestamp đồng hồ tường của nhiều node không nên dùng làm bằng chứng thứ tự tuyệt đối nếu không có cơ chế phù hợp.

## 16. Timeout, lỗi mạng và trạng thái ghi chưa xác định

Một tình huống nguy hiểm:

```text
Client gửi ghi x=2
Server commit x=2
Response bị mất vì mạng lỗi
Client nhìn thấy timeout
```

Ở phía client, **timeout không chứng minh server chưa ghi**. Điều này đúng với nhiều database và message broker. Trả lỗi “chưa cập nhật” rồi tự động gửi lại thao tác tăng bộ đếm có thể làm tăng hai lần.

| Trạng thái quan sát | Có thể kết luận | Không được kết luận |
| --- | --- | --- |
| Trước khi gửi, validate thất bại | Chưa gửi thao tác | Server đã ghi |
| Server trả xác nhận thành công | Đã đạt mức acknowledgment được công bố | Mọi replica/cache đều cập nhật hoặc dữ liệu không bao giờ mất |
| Server trả conflict/CAS not applied | Điều kiện thao tác không thỏa theo ngữ nghĩa API | Dữ liệu nguồn không bị ai khác sửa |
| Client timeout sau gửi | Kết quả có thể chưa rõ | Chắc chắn chưa commit |
| Query đọc replica thấy bản cũ | Replica/path đang cũ theo dữ liệu quan sát | Nguồn đã rollback, nếu chưa có bằng chứng |
| Consumer projection tạm lỗi | Projection chưa chắc kịp nguồn | Giao dịch nguồn chưa commit |

### 16.1. Retry phải đi kèm idempotency

- **SET giá trị cố định** có thể dễ retry hơn thao tác tăng số đếm, nhưng vẫn cần xét version và concurrent writes.
- **Đặt hàng hoặc trừ tiền** phải có request ID và nguồn xác nhận bền vững cho một ý định nghiệp vụ.
- **Cassandra LWT** và các thao tác MongoDB điều kiện có thể giúp phân biệt cạnh tranh theo khóa, nhưng vẫn phải xử lý timeout và xung đột đúng.
- **Neo4j transaction callback** có thể được driver retry; không phát email hay gọi thanh toán bên ngoài trong callback không idempotent.
- **Redis INCR** bị retry sau timeout có thể tăng hai lần; cần cơ chế riêng nếu nghiệp vụ yêu cầu exactly-once effect.

Giới hạn số lần retry, dùng exponential backoff với jitter và đặt deadline end-to-end. Phân biệt retry của driver, adapter, application service và gateway để tránh nhân tải vô tình.

## 17. Đo và kiểm chứng các bảo đảm trên hệ thật

Không nên chứng minh nhất quán chỉ bằng một test “ghi rồi đọc” trên laptop. Một bài kiểm thử cần **nhiều client/connection**, nhiều node/replica nếu hệ chạy phân tán và có kịch bản lỗi.

### 17.1. Ma trận kiểm tra có ý nghĩa

| Kịch bản | Quan sát cần ghi | Câu hỏi cần trả lời |
| --- | --- | --- |
| Ghi đã ACK rồi đọc từ client khác | Thời điểm ACK, thời điểm read start, version trả về | Có bảo đảm real-time như đã hứa không? |
| Đọc từ secondary/follower | Version và độ trễ replica | Bản cũ được phép tới mức nào? |
| Ghi qua mạng chập chờn | Request ID, kết quả server và client timeout | Có UNKNOWN hay ghi trùng không? |
| Hai client sửa cùng version | Một/both update match, version cuối | Có lost update không? |
| Ngắt outbox consumer 10 phút | Backlog, tuổi event cũ nhất, version projection | Projection hồi phục và catch-up thế nào? |
| Event v13 đến trước v12 | Version sau cùng của projection | Có bị ghi lùi không? |
| Thay leader/primary | Ghi đã được ACK có còn, đọc có stale không? | Mức concern và failover đáp ứng điều gì? |
| Cassandra đọc/ghi CL khác nhau | Số replica phản hồi, lỗi/latency | Đường đọc có dùng mức đã thiết kế không? |
| Redis failover trước replica bắt kịp | Giá trị sau failover | Có nguy cơ mất ghi đã ACK không? |
| Neo4j đọc session mới kèm bookmark | Kết quả quan sát được | Quan hệ nhân quả có được duy trì không? |

Đối với các bài thử consistency, cần tách **mức đảm bảo được chứng minh từ log lịch sử thao tác** với điều chỉ được quan sát trong một lần chạy. Một bài test thành công không thể tự chứng minh tất cả lịch sử tương lai đều an toàn.

### 17.2. Quan sát độ trễ nhất quán

Nên có chỉ số:

- **Replication lag** theo node/replica, khi hệ cung cấp.
- **Projection lag** theo chênh lệch version hoặc tuổi sự kiện chưa áp dụng.
- **Outbox backlog** và tuổi bản ghi outbox cũ nhất.
- **Cache stale rate** qua kiểm tra mẫu theo version nguồn.
- **Conflict/CAS rejection rate** của cập nhật có điều kiện.
- **Unknown-write rate**: timeout có khả năng đã gửi tới server nhưng chưa xác minh được kết quả.
- **P95/P99 latency** của các đường đọc/ghi với từng mức concern.

Ví dụ SLO minh họa:

> “99% cập nhật tên sản phẩm từ nguồn xuất hiện trong graph projection trong vòng 5 giây khi broker và consumer đang hoạt động bình thường.”

SLO cần chỉ rõ **điều kiện**, **điểm bắt đầu/điểm kết thúc phép đo** và **hành vi khi không đạt**. Không biến một mục tiêu độ trễ có phần trăm thành lời hứa mạnh với mọi tình huống partition.

## 18. Bài tập tình huống: thiết kế tính nhất quán cho nền tảng bán hàng

Nền tảng Java có bốn thành phần:

- MongoDB: nguồn sản phẩm, trạng thái đơn và giá tại thời điểm thanh toán.
- Redis: cache trang sản phẩm và session đăng nhập.
- Cassandra: lịch sử lượt xem sản phẩm theo thiết bị/ngày.
- Neo4j: quan hệ sản phẩm tương tự, phục vụ gợi ý.

### Tình huống A: sửa giá ngay trước lúc thanh toán

Người bán đổi giá từ 100.000 thành 120.000 VND; MongoDB đã báo ghi thành công nhưng Redis còn 100.000. Khách mở trang vẫn thấy 100.000 và bấm thanh toán.

**Câu hỏi:** trang hiển thị và bước xác nhận thanh toán có thể dùng cùng một nguồn đọc không? Nếu không, ranh giới nhất quán nằm đâu?

**Hướng trả lời:** trang duyệt có thể dùng cache theo chính sách hiển thị và cảnh báo thay đổi giá. Khi xác nhận thanh toán, dịch vụ phải kiểm tra giá và điều kiện đơn từ nguồn có thẩm quyền bằng cơ chế giao dịch/phiên bản phù hợp; nếu giá đổi, yêu cầu xác nhận lại thay vì tính theo cache cũ. Cache invalidation làm giảm độ trễ hiển thị nhưng không thay thế bước xác nhận này.

### Tình huống B: Cassandra `LOCAL_QUORUM`

Bảng có replication factor 3 trong local DC. Ứng dụng chọn ghi `LOCAL_QUORUM` và đọc `LOCAL_QUORUM`.

**Câu hỏi:** công thức quorum giúp ích gì? Có thể tuyên bố mọi lịch sử đọc/ghi đều linearizable không?

**Hướng trả lời:** trong mô hình đơn giản, hai quorum kích thước 2 trên ba bản sao giao nhau ít nhất một replica. Tuy nhiên còn concurrency, timestamp reconciliation, timeout, topology, repair và loại thao tác; không thể kết luận tất cả lịch sử đều linearizable. Các bất biến cập nhật theo điều kiện cần LWT hoặc thiết kế riêng.

### Tình huống C: Neo4j trả trạng thái cũ

Người dùng theo dõi sản phẩm và được thông báo thành công trên Neo4j. Một request đọc ngay sau đó được route qua session khác.

**Câu hỏi:** làm cách nào duy trì read-your-writes giữa hai session?

**Hướng trả lời:** dùng bookmark của giao dịch thành công và chuyển vào session đọc hoặc bookmark manager phù hợp với driver; cấu hình routing/transaction đúng và không giả định mọi follower tự cập nhật đồng thời.

### Tình huống D: Redis failover

Redis primary xác nhận `SET` rồi lỗi trước khi replica nhận ghi. Hệ chuyển sang replica còn dữ liệu cũ.

**Câu hỏi:** sự kiện này mâu thuẫn gì với giả định “SET thành công = dữ liệu bền trên mọi replica”?

**Hướng trả lời:** Redis replication có thể bất đồng bộ; ACK từ primary cho lệnh không tự chứng minh mọi replica có dữ liệu. Cần đánh giá persistence/replication, yêu cầu khả dụng và nguồn dữ liệu có thẩm quyền. Nếu Redis chỉ là cache, hệ có thể rebuild; nếu là nguồn quan trọng, thiết kế phải cân nhắc rủi ro mất ghi rõ ràng.

### Tình huống E: sự kiện sai thứ tự

Consumer Neo4j nhận `ProductRenamed(version=15)` rồi `ProductRenamed(version=14)`.

**Câu hỏi:** chỉ gọi `SET name` mỗi lần có an toàn không? Hãy thiết kế luật nhận sự kiện.

**Hướng trả lời:** không. Với event lưu full state, consumer cần so sánh version và cập nhật nguyên tử chỉ khi version mới hơn. Với event dạng delta, phải có chính sách thứ tự/idempotency thích hợp. Lưu `eventId` và đo projection lag để đối soát khi mất/gửi trùng sự kiện.

## 19. Những câu hỏi cần đặt ra khi đọc tài liệu NoSQL

Trước khi chọn consistency option của driver, có thể dùng bảng kiểm sau:

1. **Tên chính xác của bảo đảm là gì?** Linearizability, serializability, causal consistency, read-your-writes, eventual hay chỉ “đọc từ leader”?
2. **Phạm vi nào được bảo vệ?** Khóa/tài liệu/partition/transaction/database/cluster hay toàn workflow đa kho?
3. **Điều kiện cần có?** Replica count, concern, mức quorum, session, bookmark, topology và routing?
4. **Điều gì được xác nhận?** Đã nhận request, đã áp dụng, đã replicate hay đã ghi bền; có khả năng rollback/failover không?
5. **Có thể thấy bản cũ khi nào?** Secondary lag, cache TTL, projection backlog, failover hoặc đọc giữa hai thao tác?
6. **Giá phải trả là gì?** Latency, throughput, khả dụng khi lỗi, chi phí retry, transaction và vận hành?
7. **Khi kết quả không rõ thì làm sao?** Idempotency key, optimistic locking, đối soát, retry và khả năng replay?
8. **Kiểm chứng bằng gì?** Test nhiều client, lỗi mạng/replica, log version/operation ID, metric staleness và benchmark?

## 20. Ghi nhớ

- **Linearizability** giữ thứ tự thời gian thực của thao tác trong phạm vi được bảo đảm; **serializability** nói về kết quả các transaction như chạy tuần tự. Hai khái niệm không thay thế cho nhau.
- **Eventual consistency** cho phép đọc phiên bản cũ khi đang đồng bộ và nói về hội tụ nếu cập nhật dừng theo điều kiện mô hình; không mặc định có giới hạn thời gian.
- **Read-your-writes, monotonic reads và causal consistency** cung cấp những bảo đảm hữu ích theo phiên/quan hệ nhân quả, nhưng có thể cần session/bookmark/token được truyền đúng.
- **MongoDB** có read concern, write concern, read preference, session và transaction; `majority` không tự có nghĩa “mọi lần đọc đều là latest”.
- **Redis** có lệnh nguyên tử trong phạm vi instance nhưng replication thường bất đồng bộ; cache và failover có thể làm xuất hiện dữ liệu cũ.
- **Cassandra** cho chọn consistency level theo thao tác; quorum là cơ chế quan trọng nhưng không tự bảo đảm linearizability mọi khóa hoặc transaction nhiều partition. LWT cần khi có điều kiện cạnh tranh phù hợp.
- **Neo4j** có transaction ACID trong database và bookmark giúp duy trì quan hệ nhân quả qua session; projection từ kho khác vẫn có thể cập nhật chậm.
- **Không có transaction chung tự động giữa MongoDB, Redis, Cassandra và Neo4j.** Với nhiều kho, phải mô tả nguồn sự thật, outbox, consumer idempotent, version, replay và SLO freshness.
- **Một timeout không chứng minh thao tác ghi chưa được áp dụng.** Hãy dùng operation ID, idempotency và đối soát theo bằng chứng trước khi retry.
