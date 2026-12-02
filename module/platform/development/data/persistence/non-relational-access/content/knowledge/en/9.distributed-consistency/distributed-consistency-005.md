# Quorum đọc, quorum ghi và giới hạn suy luận từ công thức số bản sao

## 1. Bài toán: đã có nhiều bản sao, đọc thế nào để tin được dữ liệu?

Giả sử ứng dụng Java ghi trạng thái đơn hàng <code>PAID</code> vào một cụm lưu trữ có ba bản sao. Lệnh ghi nhận thành công từ hai bản sao; sau đó một request khác đọc dữ liệu và cũng nhận trả lời từ hai bản sao. Có thể khẳng định request đọc sẽ luôn thấy <code>PAID</code> không?

Câu trả lời phụ thuộc vào **mô hình quorum, tập bản sao thực tế, thời điểm các thao tác, cơ chế hòa giải phiên bản và ngữ nghĩa xác nhận**. Phép tính <code>2 + 2 &gt; 3</code> là một phần quan trọng của lập luận, nhưng chưa đủ để kết luận hệ thống có tính nhất quán tuyến tính (linearizability) trong mọi trường hợp.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập các mô hình NoSQL document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j. Chủ đề thuộc chương **Nhất quán phân tán** tập trung vào:

1. Ý nghĩa của **replication factor**, **read quorum**, **write quorum** và điều kiện giao tập quorum.
2. Cách chứng minh và dùng công thức <code>R + W &gt; N</code>.
3. Những điều công thức **không tự đảm bảo**: đọc phiên bản mới nhất, linearizability, giao dịch, độ bền sau crash, nhất quán xuyên vùng và xử lý ghi đồng thời.
4. Cách chọn và cấu hình consistency level cho Cassandra trong Java, đồng thời so sánh các cơ chế khác của MongoDB, Redis và Neo4j.
5. Cách kiểm thử, quan sát và xử lý timeout khi kết quả ghi chưa chắc chắn.

**Mục tiêu học tập:** người học giải thích được chính xác một câu như “quorum ghi thành công” đang nói về điều gì và biết cần thêm bằng chứng nào trước khi hứa “mọi lần đọc sau đó đều thấy giá trị mới nhất”.

## 2. Định nghĩa N, R, W và phạm vi của một tập bản sao

Trong một mô hình replication đơn giản, xét **một khóa dữ liệu**, **một nhóm bản sao cố định** và một khoảng thời gian mà membership không thay đổi:

- <code>N</code> là số bản sao thuộc nhóm chịu trách nhiệm lưu khóa đó.
- <code>W</code> là số bản sao tối thiểu phải xác nhận một thao tác ghi để phía ghi coi là hoàn tất theo chính sách đã chọn.
- <code>R</code> là số bản sao tối thiểu cần tham gia một thao tác đọc để phía đọc tạo ra câu trả lời.
- <code>A</code> là tập bản sao xác nhận ghi thành công; kích thước tối thiểu là <code>W</code>.
- <code>B</code> là tập bản sao mà một lần đọc thu thập thông tin; kích thước tối thiểu là <code>R</code>.

Với <code>N = 3</code>, cụm có ba bản sao <code>A</code>, <code>B</code>, <code>C</code>. Nếu <code>W = 2</code>, mỗi lệnh ghi thành công cần ít nhất hai xác nhận theo ngữ nghĩa hệ thống. Nếu <code>R = 2</code>, mỗi lệnh đọc thu thập thông tin từ ít nhất hai bản sao.

~~~text
Các bản sao của cùng một khóa:
  A       B       C

Ghi W=2: A ----- B             (A và B xác nhận)
Đọc R=2:         B ----- C     (B và C tham gia)

Điểm chung: B
~~~

Nhờ có một bản sao chung, lần đọc **có cơ hội quan sát thông tin từ lần ghi được xác nhận trước đó**, với điều kiện giao thức đọc thực sự sử dụng và hòa giải thông tin ở điểm chung theo ngữ nghĩa đã thiết kế.

Cần tránh ba nhầm lẫn:

1. <code>N</code> thường là replication factor của **khóa/partition**, không phải toàn bộ số node trong cluster.
2. <code>W</code> nói về **xác nhận mà client chờ**; mức độ dữ liệu đã bền vững trên đĩa hay đã được mọi vùng nhận có thể cần cấu hình riêng.
3. <code>R</code> là phần của **giao thức đọc**, không nhất thiết đồng nghĩa số kết nối TCP hoặc số row mà Java driver nhận.

## 3. Chứng minh công thức R + W > N

Cho hai tập <code>A</code> và <code>B</code> thuộc cùng một nhóm <code>N</code> bản sao, với <code>|A| ≥ W</code> và <code>|B| ≥ R</code>. Theo nguyên lý bao hàm–loại trừ:

\[
|A \cap B| = |A| + |B| - |A \cup B|
\]

Do <code>|A ∪ B| ≤ N</code>, suy ra:

\[
|A \cap B| \ge R + W - N
\]

Vì thế, nếu:

\[
\boxed{R + W > N}
\]

thì <code>|A ∩ B| ≥ 1</code>: **mọi tập xác nhận ghi đủ W và mọi tập tham gia đọc đủ R trong cùng N bản sao bắt buộc giao nhau ít nhất một bản sao**.

### 3.1. Minh họa với N = 3

~~~mermaid
flowchart LR
    subgraph Replicas["Nhóm bản sao N = 3"]
      A["Replica A"]
      B["Replica B"]
      C["Replica C"]
    end
    W["Ghi W = 2"] --> A
    W --> B
    R["Đọc R = 2"] --> B
    R --> C
~~~

Trong ví dụ, <code>B</code> nằm trong cả hai tập. Nhưng bản sao giao nhau **không tự động buộc** giao thức đọc trả về đúng phiên bản mong muốn; cần biết dữ liệu tại replica đó ra sao, giao thức chọn version nào và các thao tác có đồng thời không.

### 3.2. Khi R + W = N thì sao?

Với <code>N = 3</code>, <code>W = 2</code> và <code>R = 1</code>:

~~~text
Ghi: A, B
Đọc: C

R + W = 3 = N
Không có replica chung.
~~~

Điều kiện <code>R + W ≤ N</code> **không nói rằng mọi lần đọc đều cũ**. Nó nói rằng phép đếm **không bắt buộc hai tập phải giao nhau**; có thể chọn một read set tách rời write set. Trong tình huống mạng và đồng bộ cụ thể, dữ liệu vẫn có thể mới nhờ replica C đã nhận thông tin, nhưng không thể chứng minh chỉ từ công thức.

### 3.3. Bảng các cấu hình minh họa

| N | R | W | R + W > N? | Giao tập đọc–ghi bắt buộc? | Nhận xét |
|---:|---:|---:|---|---|---|
| 3 | 1 | 1 | Không | Không | Ưu tiên chờ ít xác nhận, nhưng có nguy cơ đọc bản sao trễ |
| 3 | 1 | 2 | Không | Không | Ghi từ hai replica và đọc một replica có thể lệch tập |
| 3 | 2 | 2 | Có | Có | Lựa chọn quorum phổ biến cho nhóm ba replica |
| 3 | 3 | 1 | Có | Có | Đọc phải chờ cả ba; thấp tính sẵn sàng khi một replica lỗi |
| 3 | 1 | 3 | Có | Có | Ghi phải chờ cả ba; dễ thất bại khi một replica không sẵn sàng |
| 5 | 3 | 3 | Có | Có | Có ít nhất một replica giao nhau |
| 5 | 2 | 3 | Không | Không | Có thể chọn hai tập không giao nhau |
| 5 | 2 | 4 | Có | Có | Đọc hai và ghi bốn luôn có ít nhất một replica chung |
| 6 | 3 | 4 | Có | Có | Không cần cả hai phía đều là majority để đạt giao đọc–ghi |

Bảng chỉ đánh giá **đại số giao tập**. Từ cột cuối không suy ra ngay “linearizable”, “không mất dữ liệu” hoặc “chịu được chính xác k node lỗi”.

## 4. Hai điều kiện giao tập khác: đọc–đọc và ghi–ghi

Công thức <code>R + W &gt; N</code> chứng minh **giao của một tập đọc và một tập ghi**.

Nếu giao thức yêu cầu **mọi hai quorum ghi phải giao nhau**, điều kiện là:

\[
2W > N
\]

Nếu yêu cầu **mọi hai quorum đọc giao nhau**, điều kiện tương ứng:

\[
2R > N
\]

Các điều kiện này hữu ích trong việc phân tích thuật toán quorum, nhưng **giao nhau không tự tạo ra cơ chế khóa, so phiên bản hay phát hiện xung đột**. Hai writer đồng thời có thể cùng gửi lệnh; nếu datastore áp dụng quy tắc last-write-wins hoặc hòa giải khác, việc quorum ghi giao nhau vẫn chưa đủ để khẳng định hệ thống từ chối một thao tác bị xung đột.

Các thuật toán có thể dùng cấu trúc quorum khác nhau (majority, weighted quorum, flexible quorum). Trong một số thuật toán đồng thuận, điều kiện giao giữa các loại quorum còn phải xét **vai trò của pha chuẩn bị và pha chấp nhận**, không thể thay bằng ba số <code>R, W, N</code> chung cho mọi trường hợp.

## 5. Công thức chứng minh điều gì, và cần những giả định nào?

Có thể dùng <code>R + W &gt; N</code> như một **bước trong chứng minh khả năng nhìn thấy thông tin của ghi đã xác nhận** khi thỏa các giả định:

1. **Cùng tập bản sao:** cả hai quorum đều chọn từ đúng một nhóm <code>N</code> replica chịu trách nhiệm cho khóa hoặc partition đang xét.
2. **Membership ổn định hoặc được quản lý đúng:** khi nhóm bản sao chuyển topology, thuật toán có cơ chế bảo đảm các quorum hợp lệ giữa phiên bản membership vẫn giao nhau.
3. **Ghi đã thực sự được chấp nhận theo ngữ nghĩa của hệ thống:** các xác nhận thuộc lần ghi đang xét, có định danh và version phù hợp.
4. **Đọc sử dụng các câu trả lời cần thiết:** nó không trả ngay một bản sao cũ rồi bỏ qua thông tin từ bản sao giao nhau khi chính sách yêu cầu hòa giải.
5. **Hòa giải theo version đúng:** dữ liệu cũ/mới được phân biệt và chọn dựa trên quy tắc có ý nghĩa (version, causal order hoặc giao thức đồng thuận) chứ không chỉ so timestamp không đáng tin.
6. **Thứ tự thời gian thao tác được xác định:** nếu yêu cầu “đọc sau ghi”, thao tác ghi phải hoàn tất trước khi lần đọc bắt đầu. Với ghi và đọc chồng lấn, kết quả có thể tuân các quy tắc khác.
7. **Lỗi và phục hồi theo hợp đồng:** crash, dữ liệu chưa flush, hinted handoff, tombstone, xóa và sửa chữa bản sao đều phải được xét trong cách triển khai.

Nếu một trong các giả định không đúng, phép đếm vẫn đúng về **tập hợp trừu tượng**, nhưng không còn đủ để suy luận mạnh về dữ liệu trả về.

### 5.1. Giao tập không đồng nghĩa “đọc luôn thấy mới nhất”

Hình dung write <code>W1</code> ghi giá trị <code>PAID</code> và được xác nhận. Sau đó có một write <code>W2</code> đồng thời hoặc được gửi từ client khác. Nếu hai ghi được đánh thứ tự bằng đồng hồ nguồn có sai lệch, datastore dùng timestamp hoặc cơ chế hòa giải đặc thù, một replica có thể trả một phiên bản không phù hợp với mong đợi “ghi sau trên đồng hồ người dùng luôn thắng”.

Để hứa linearizability, hệ thống cần bảo đảm một **thứ tự duy nhất tương thích với thứ tự thực của những thao tác không chồng lấn**. Một phép đếm replica không thực hiện việc sắp thứ tự này.

### 5.2. Chọn quorum để đọc và đọc theo cùng N

Một trường hợp dễ nhầm là đọc ở datacenter A, ghi ở datacenter B. Nếu hai nơi có các tập replica địa phương **khác nhau**, việc hai phía cùng gọi chính sách <code>LOCAL_QUORUM</code> không có nghĩa hai tập này giao nhau. Phải áp dụng phép tính trong **cùng phạm vi replication**.

### 5.3. Một bản sao giao nhau có thể không còn giá trị cũ

Một replica ở giao tập có thể đã nhận write mới hơn, một tombstone, hoặc được sửa chữa sau sự cố. Giao thức đọc cần quyết định version nào hợp lệ. Do đó, “đọc lấy được ít nhất một replica đã từng xác nhận W1” là phát biểu yếu hơn “đọc trả về đúng W1”, càng yếu hơn “đọc trả về giá trị phù hợp với một lịch sử tuyến tính của tất cả thao tác”.

## 6. Quorum không đồng nghĩa linearizability, serializability hay durability

Ba khái niệm thường bị trộn:

| Khái niệm | Câu hỏi nó trả lời | Quorum có tự cung cấp không? |
|---|---|---|
| **Quorum intersection** | Hai tập replica có chung thành viên không? | Có thể suy từ đếm tập hợp |
| **Read-your-writes** | Client đọc sau khi tự ghi có thấy thay đổi của mình không? | Cần xem đường đọc, session, cache và chính sách thực tế |
| **Monotonic reads** | Một client có tránh đọc phiên bản cũ hơn phiên bản vừa thấy không? | Cần cơ chế session/version |
| **Linearizability** | Mỗi thao tác có thể coi như xảy ra nguyên tử theo thứ tự thời gian thực không? | Không chỉ từ công thức |
| **Serializability** | Nhiều transaction đồng thời có thể quy về một thứ tự tuần tự tương đương không? | Không; là bảo đảm về transaction |
| **Durability** | Ghi đã xác nhận có sống sót sau crash/mất điện theo tiêu chí nào? | Không; phụ thuộc write path, persistence và replication |
| **Eventual consistency** | Nếu ngừng ghi, các bản sao có hội tụ về dữ liệu chung không? | Phụ thuộc cơ chế đồng bộ/hòa giải |
| **Atomic conditional write / CAS** | Hai writer cùng điều kiện có thể cùng thành công không? | Cần giao thức điều kiện/đồng thuận, không chỉ R+W>N |

Ví dụ một hệ thống có <code>R=2</code>, <code>W=2</code>, <code>N=3</code> nhưng không dùng compare-and-set. Hai thread đọc cùng <code>version=7</code> rồi ghi đè theo last-write-wins; điều kiện giao tập không ngăn lost update ở tầng nghiệp vụ.

Nếu bất biến là “không thanh toán hai lần”, cần thêm idempotency key, unique constraint hoặc giao dịch/compare-and-set theo khả năng datastore. Thay đổi consistency level đơn thuần chưa giải quyết được bất biến này.

## 7. Cassandra: nơi công thức R, W, N gần với cấu hình Java nhất

Apache Cassandra là một ví dụ thực tế về consistency level có thể chọn **cho từng thao tác**. Cassandra tổ chức dữ liệu theo partition và replication factor, còn driver Java lựa chọn consistency level khi đọc/ghi.

### 7.1. Ví dụ keyspace có replication factor ba trong một datacenter

~~~sql
CREATE KEYSPACE IF NOT EXISTS shop
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};

CREATE TABLE IF NOT EXISTS shop.order_state (
  order_id text PRIMARY KEY,
  status text,
  version bigint
);
~~~

Ở đây <code>N=3</code> cho một partition trong datacenter <code>dc1</code>, **nếu** topology và replication strategy thực sự có ba bản sao khả dụng theo thiết kế. Với keyspace có nhiều datacenter, không suy tất cả replica thuộc cùng một nhóm có thể được hai quorum địa phương chọn từ đó.

### 7.2. Các consistency level thường gặp

| Consistency level | Cách hiểu theo phạm vi | Điều cần chú ý |
|---|---|---|
| <code>ONE</code> | Chờ một replica đáp ứng | Nhanh và dễ sẵn sàng hơn trong nhiều tình huống, nhưng có thể đọc dữ liệu cũ |
| <code>TWO</code>, <code>THREE</code> | Chờ số lượng replica tương ứng | Phải đối chiếu số replica thực tế và topology |
| <code>QUORUM</code> | Quorum theo replication factor của keyspace trên các DC liên quan | Có thể đòi phản hồi xuyên vùng và tăng latency |
| <code>LOCAL_QUORUM</code> | Quorum trong datacenter địa phương của coordinator | Phù hợp nhiều workload nội vùng; không tự đảm bảo đọc mới khi truy cập DC khác |
| <code>ALL</code> | Chờ tất cả replica theo chính sách | Write/read availability có thể giảm mạnh khi replica lỗi |
| <code>EACH_QUORUM</code> | Quorum ở từng datacenter (áp dụng phù hợp chủ yếu cho ghi) | Đắt hơn khi liên vùng; không xem là một default cho mọi truy vấn |
| <code>SERIAL</code>, <code>LOCAL_SERIAL</code> | Consistency dùng cho pha serial/Paxos của lightweight transaction | Là cơ chế khác với regular read/write consistency level |

Với replication factor <code>N</code> trong một phạm vi quorum phù hợp, số xác nhận cho quorum cơ bản là:

\[
Q = \lfloor N/2 \rfloor + 1
\]

Nếu <code>N=3</code>, <code>Q=2</code>. Nếu <code>N=5</code>, <code>Q=3</code>. Khi cả đọc và ghi dùng quorum tương ứng trong cùng nhóm, <code>R + W &gt; N</code> đúng về giao tập.

### 7.3. Ghi và đọc với LOCAL_QUORUM bằng Java Driver 4.x

Ví dụ dùng <code>Apache Cassandra Java Driver</code> với <code>CqlSession</code> được quản lý ở tầng ứng dụng. Giả sử session đã cấu hình đúng local datacenter <code>dc1</code> và keyspace <code>shop</code>.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

final class CassandraOrderState {
    private final CqlSession session;
    private final PreparedStatement write;
    private final PreparedStatement read;

    CassandraOrderState(CqlSession session) {
        this.session = session;
        this.write = session.prepare(
            "INSERT INTO order_state (order_id, status, version) " +
            "VALUES (?, ?, ?)");
        this.read = session.prepare(
            "SELECT status, version FROM order_state WHERE order_id = ?");
    }

    void save(String orderId, String status, long version) {
        BoundStatement statement = write
                .bind(orderId, status, version)
                .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM);

        session.execute(statement);
    }

    String loadStatus(String orderId) {
        BoundStatement statement = read
                .bind(orderId)
                .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM);

        Row row = session.execute(statement).one();
        return row == null ? null : row.getString("status");
    }
}
~~~

Code trên cho thấy cách **yêu cầu consistency level** ở mỗi thao tác. Nó chưa chứng minh không mất cập nhật khi nhiều writer cạnh tranh: <code>INSERT</code> với cùng khóa có thể ghi đè theo quy tắc xung đột của Cassandra. Trường <code>version</code> chỉ là dữ liệu nếu không được kiểm tra bằng điều kiện nguyên tử.

Cũng cần xác định câu lệnh thành công đang chờ bao nhiêu replica theo topology và kiểm tra timeout/unavailable. Bỏ qua exception hoặc retry không có chiến lược có thể khiến ứng dụng suy sai về trạng thái dữ liệu.

### 7.4. Local quorum khác quorum toàn cụm

Giả sử keyspace sao chép ở hai datacenter:

~~~sql
CREATE KEYSPACE IF NOT EXISTS shop_multi_dc
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc_east': 3,
  'dc_west': 3
};
~~~

Một write <code>LOCAL_QUORUM</code> ở <code>dc_east</code> có thể được xác nhận bởi hai trong ba replica phía đông. Một read <code>LOCAL_QUORUM</code> ở <code>dc_west</code> có thể nhận phản hồi từ hai replica phía tây. **Hai tập này không có thành viên chung**, mặc dù mỗi tập đều là quorum nội vùng.

~~~text
dc_east: E1 E2 E3          dc_west: W1 W2 W3

Write LOCAL_QUORUM: E1 E2
Read  LOCAL_QUORUM:                    W1 W2

Không có giao tập trực tiếp.
Việc nhìn thấy bản ghi còn tùy cơ chế nhân bản liên vùng và trạng thái đồng bộ.
~~~

Do vậy không được lấy <code>R=2</code>, <code>W=2</code>, <code>N=3</code> rồi hứa read-your-writes khi client viết ở một DC và ngay lập tức đọc ở DC khác. Hợp đồng phải nói rõ đọc/ghi trong vùng nào, khả năng chuyển vùng và độ trễ chấp nhận được.

### 7.5. Ghi có điều kiện: lightweight transaction

Nếu yêu cầu “chỉ chuyển CREATED → PAID khi version còn bằng 7”, cần cơ chế compare-and-set. Cassandra hỗ trợ **lightweight transaction (LWT)** qua câu lệnh có điều kiện <code>IF</code> và giao thức Paxos.

~~~sql
UPDATE shop.order_state
SET status = 'PAID', version = 8
WHERE order_id = 'ord-17'
IF status = 'CREATED' AND version = 7;
~~~

Trong Java:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

PreparedStatement cas = session.prepare(
    "UPDATE order_state SET status = ?, version = ? " +
    "WHERE order_id = ? IF status = ? AND version = ?");

ResultSet result = session.execute(
    cas.bind("PAID", 8L, "ord-17", "CREATED", 7L)
       .setConsistencyLevel(
           DefaultConsistencyLevel.LOCAL_QUORUM)
       .setSerialConsistencyLevel(
           DefaultConsistencyLevel.LOCAL_SERIAL));

boolean applied = result.wasApplied();
if (!applied) {
    // Điều kiện đã không thỏa. Không coi đó là thành công.
}
~~~

Hai phần cần phân biệt:

- <code>LOCAL_SERIAL</code> (hoặc <code>SERIAL</code> với phạm vi tương ứng) quy định phạm vi serial consistency cho phần LWT.
- <code>LOCAL_QUORUM</code> quy định regular consistency cho phần dữ liệu của thao tác.

Đánh giá phạm vi consistency khi dùng nhiều datacenter; không mặc định <code>LOCAL_SERIAL</code> bảo đảm một bất biến toàn cầu trên các DC. LWT tốn thêm bước trao đổi so với ghi thường và phù hợp với trường hợp thật sự cần CAS, không thay thế mọi lệnh ghi.

**Chú ý:** serial consistency của LWT là bảo đảm theo phạm vi thích hợp, không biến mọi thao tác trên toàn keyspace thành một transaction nhiều partition. Với read-after-CAS đặc biệt nhạy cảm, cần xem xét loại đọc và mức serial consistency được dùng, không suy từ một lần regular read bất kỳ.

## 8. Cassandra quorum và các giới hạn thực thi

### 8.1. Timestamp, last-write-wins và ghi đồng thời

Cassandra có cơ chế hòa giải các phiên bản theo timestamp và quy tắc xung đột tương ứng. Khi hai writer gửi giá trị cho cùng cột, kết quả cuối có thể phụ thuộc timestamp mà không phản ánh “request nào tới máy chủ cuối cùng” theo mong đợi của người dùng.

Ngay cả khi cả hai writer dùng <code>LOCAL_QUORUM</code>, giao giữa tập replica không có nghĩa phép ghi sau là một CAS. Nếu không thể cho phép lost update, sử dụng điều kiện version qua LWT hoặc thay đổi mô hình nghiệp vụ.

### 8.2. Tombstone, TTL và sửa chữa bản sao

Cassandra dùng tombstone cho xóa/TTL. Khi replica vắng mặt, thao tác sửa chữa dữ liệu, read repair theo phiên bản/cấu hình và tiến trình compaction ảnh hưởng đến khả năng hội tụ. Chỉ cấu hình quorum không cho phép bỏ qua repair/anti-entropy, tombstone retention, topology changes hoặc lưu lượng ghi trong thời gian replica lỗi.

Một bản ghi đã bị xóa không được coi là “chưa từng tồn tại” chỉ vì một replica chưa biết tombstone. Thiết kế phải kiểm thử cả đường xóa, retry và phục hồi node lâu ngày.

### 8.3. Quorum timeout không đồng nghĩa ghi không xảy ra

Ví dụ ghi <code>LOCAL_QUORUM</code> chờ hai xác nhận nhưng client chỉ thấy một trước deadline. Một số replica có thể vẫn ghi; một xác nhận khác có thể đến muộn hoặc bị mất trên mạng. Lỗi timeout ở Java không phải bằng chứng rằng dữ liệu chưa thay đổi.

Không retry thao tác không idempotent một cách vô điều kiện. Dùng operation ID, điều kiện ghi, reconciliation và chính sách retry đúng với semantics của thao tác.

### 8.4. Hinted handoff không biến mất phí trả nợ nhất quán

Khi một replica tạm vắng, Cassandra có thể giữ hint theo cấu hình để hỗ trợ đồng bộ về sau. Điều này không đảm bảo mọi dữ liệu cũ được tự sửa dưới bất kỳ lịch sử lỗi nào hoặc thay thế việc duy trì repair. Không thể lấy <code>R+W>N</code> làm lý do bỏ qua giới hạn thời gian vắng mặt và vòng đời tombstone.

## 9. MongoDB: majority write/read concern không đồng nhất với R+W>N

MongoDB là document database có cơ chế replica set, primary và secondary; MongoDB driver không cung cấp một bộ số <code>R</code>, <code>W</code> để mỗi câu query tham gia tùy ý vào quorum theo mô hình Cassandra.

### 9.1. Majority write concern

Khi đặt <code>w: "majority"</code>, ứng dụng yêu cầu mức xác nhận ghi gắn với majority của các thành viên có quyền biểu quyết dữ liệu theo quy tắc replica set và cấu hình liên quan. Cần phân biệt mức xác nhận với cấu hình journal, durability và quá trình thay đổi primary.

Ví dụ với MongoDB Java Driver:

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

MongoCollection<Document> orders = database
        .getCollection("orders")
        .withWriteConcern(WriteConcern.MAJORITY);

orders.updateOne(
        Filters.eq("_id", "ord-17"),
        Updates.set("status", "PAID"));
~~~

Ví dụ chỉ thể hiện **mức xác nhận ghi**. Không có điều kiện version, nên vẫn có thể ghi đè khi hai writer đồng thời. Cũng cần xác định <code>database</code>, <code>MongoClient</code> và topology ở ứng dụng; không tạo client mới cho từng request.

### 9.2. Read concern majority và linearizable

MongoDB có các mức read concern như <code>local</code>, <code>majority</code>, <code>snapshot</code> và <code>linearizable</code>, với điều kiện dùng và bảo đảm khác nhau.

Đặc biệt:

- <code>readConcern: "majority"</code> hướng tới dữ liệu được majority thừa nhận ở phạm vi tài liệu/snapshot theo cơ chế MongoDB; **không tự hứa rằng lần đọc luôn phản ánh ghi có thời điểm thực mới nhất**.
- <code>readConcern: "linearizable"</code> được thiết kế cho đọc đơn tài liệu qua primary dưới các điều kiện hỗ trợ, thường kết hợp với majority writes để đạt bảo đảm tuyến tính theo tài liệu. Cần timeout rõ ràng vì nó có thể phải chờ trong điều kiện mất quorum.
- Nếu ứng dụng đọc secondary hoặc sử dụng cache bên ngoài, lời hứa quan sát sau ghi cần xét thêm read preference, phiên session và topology.

Có thể cấu hình read concern majority qua driver:

~~~java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

MongoCollection<Document> majorityReads = database
        .getCollection("orders")
        .withReadConcern(ReadConcern.MAJORITY)
        .withReadPreference(ReadPreference.primary());
~~~

Không dùng công thức <code>R+W>N</code> để suy ra <code>majorityReads</code> mặc nhiên linearizable. Đây là hai hệ thống và giao thức khác nhau.

### 9.3. Causal consistency theo session

Nếu use case cần “tôi vừa ghi đơn, sau đó đọc lại trong luồng xử lý của tôi”, MongoDB sessions với causal consistency và read/write concerns phù hợp có thể hỗ trợ các bảo đảm như read-your-writes theo hợp đồng. Cần truyền session đúng qua các operation liên quan, và không coi mọi request độc lập ở các service khác nhau là tự chia sẻ cùng một causal history.

Nếu cần nguyên tử nhiều tài liệu, đánh giá transaction tương ứng; đa replica không làm cho hai lệnh cập nhật độc lập trở thành một transaction.

## 10. Redis: WAIT không phải “W quorum” của Cassandra

Redis thường cung cấp replication bất đồng bộ từ primary tới replica. Một số lệnh hỗ trợ chờ replica xác nhận việc nhận các ghi trước đó trên kết nối, ví dụ <code>WAIT</code>. Tuy nhiên, **acknowledgment của replication không tự tạo ra strong consistency hay bảo đảm tồn tại sau failover**.

Ví dụ ở Redis CLI:

~~~text
SET order:ord-17:status PAID
WAIT 1 1000
~~~

<code>WAIT 1 1000</code> yêu cầu đợi tối đa một khoảng thời gian (mili giây) để một replica xác nhận lượng dữ liệu replication tương ứng; kết quả là số replica đã xác nhận theo ngữ nghĩa lệnh. Việc trả về ít hơn số yêu cầu cần được ứng dụng xử lý.

Những điều **không** thể suy ra chỉ từ <code>WAIT</code>:

- Replica đã fsync dữ liệu vào đĩa với mức durability mong muốn.
- Một failover bất kỳ sẽ luôn chọn replica chứa write đó.
- Một client đọc từ replica khác sẽ ngay lập tức thấy giá trị.
- Hai client ghi đồng thời đã được giải quyết bằng transaction nhiều node.
- Có một tập <code>N</code> cố định với <code>R+W>N</code> như mô hình quorum đọc/ghi.

Redis có cơ chế persistence riêng (RDB, AOF, cấu hình fsync) và ở một số môi trường có lệnh/cấu hình chờ AOF; bảo đảm phải dựa trên phiên bản Redis, topology, cách failover và nhu cầu thực tế.

Nếu Redis được dùng làm cache phía trước MongoDB, **nguồn sự thật** thường là MongoDB. Cache hit có thể stale, Redis WAIT không làm hai datastore có một transaction chung.

### 10.1. Tránh nhầm quorum khóa phân tán

Dùng nhiều Redis node để giữ lock theo một thuật toán cụ thể là một vấn đề khác với “R bản sao đọc và W bản sao ghi”. Khi thiết kế khóa phân tán, cần xét TTL khóa, clock drift, network partition, token fencing và tính đúng đắn của tài nguyên được bảo vệ. Không lấy bất đẳng thức <code>R+W>N</code> làm chứng minh thay thế cho giao thức khóa.

## 11. Neo4j: quorum phục vụ đồng thuận của cluster, đọc có bookmark

Neo4j cluster có cơ chế quản lý leadership, replication và commit theo chế độ triển khai/phiên bản. Khả năng tiếp nhận ghi có thể phụ thuộc quorum thành viên tham gia đồng thuận. Nhưng Java driver Neo4j không cho caller đặt tùy ý <code>R=2, W=2, N=3</code> theo từng truy vấn giống mô hình Cassandra.

### 11.1. Transaction, routing và causal consistency

Neo4j Java Driver có thể sử dụng managed transaction và routing để gửi write/read tới server phù hợp. Trong các luồng có nhiều session/đọc từ follower/replica, **bookmark** giúp mang thông tin về commit đã hoàn tất để một session sau chỉ tiếp tục khi trạng thái dữ liệu đủ mới theo causal ordering.

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Bookmark;

import java.util.Collection;
import java.util.Map;

final class Neo4jOrderFlow {
    private final Driver driver;

    Neo4jOrderFlow(Driver driver) {
        this.driver = driver;
    }

    boolean writeThenRead(String orderId) {
        Collection<Bookmark> bookmarks;

        try (Session writeSession = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            writeSession.executeWrite(tx -> {
                tx.run(
                    "MERGE (o:Order {id: $id}) " +
                    "SET o.status = 'PAID'",
                    Map.of("id", orderId)).consume();
                return null;
            });
            bookmarks = writeSession.lastBookmarks();
        }

        try (Session readSession = driver.session(
                SessionConfig.builder()
                    .withDatabase("neo4j")
                    .withBookmarks(bookmarks)
                    .build())) {
            return readSession.executeRead(tx -> {
                var result = tx.run(
                    "MATCH (o:Order {id: $id, status: 'PAID'}) " +
                    "RETURN count(o) AS n",
                    Map.of("id", orderId));
                return result.single().get("n").asLong() > 0;
            });
        }
    }
}
~~~

Mã minh họa ý tưởng truyền bookmark giữa session ở Neo4j Java Driver 5.x; API cụ thể và phạm vi của bookmark cần đối chiếu với phiên bản đang dùng. Trong môi trường thực, giữ một bookmark manager thích hợp nếu các luồng có liên quan nhân quả qua nhiều session.

Bookmark cung cấp **causal ordering**, không thay cho mọi yêu cầu linearizability hoặc transaction xuyên nhiều database. Khi cần bảo đảm bất biến một giao dịch graph, dùng transaction và constraint phù hợp. Giao tập quorum của cluster không thể thay thế việc kiểm tra tính đúng đắn của Cypher và xung đột ghi.

## 12. Bảng so sánh: cùng từ “quorum”, khác ngữ nghĩa

| Khía cạnh | Cassandra | MongoDB | Redis | Neo4j |
|---|---|---|---|---|
| Cách tổ chức bản sao cơ bản | Replica theo partition/keyspace | Primary-secondary replica set | Primary/replica với replication bất đồng bộ trong nhiều chế độ | Cluster với leadership/commit theo topology |
| Caller Java chọn R/W? | Có thể chọn consistency level từng request | Read/write concern, không phải hai số R/W trực tiếp | WAIT/persistence khác với quorum đọc/ghi | Driver routing, transaction, bookmark |
| Dùng <code>R+W>N</code> trực tiếp? | Hữu ích trong phạm vi replica và CL phù hợp | Không phải chứng minh mặc định cho read/write concern | Không | Không |
| Cơ chế ghi có điều kiện | LWT, IF, serial consistency | Conditional filter/update, transaction, unique index | NX, Lua script/transaction trong phạm vi hỗ trợ | Cypher, constraint, transaction |
| Đọc ngay sau ghi | Phụ thuộc CL, DC và trạng thái concurrent writes | Phụ thuộc read/write concern, session và read preference | Replica/cache có thể lag | Bookmark và routing hỗ trợ causal reads |
| Độ bền | Phụ thuộc commit log, replica, cấu hình và lỗi | Write concern/journaling/topology | Persistence/replication/failover | Commit semantics của cluster và storage |
| Vấn đề thường gặp | Local quorum xuyên DC, LWW, timeout/repair | Majority khác linearizable, secondary stale | WAIT bị hiểu là durable quorum | Bookmark/transaction bị nhầm với tùy chọn R/W |

Không nên diễn dịch “majority” xuất hiện trong tài liệu nhiều sản phẩm thành cùng một bảo đảm. Tên gọi giống nhau không đồng nghĩa giao thức hoặc ranh giới lỗi giống nhau.

## 13. Quorum và tính sẵn sàng dưới sự cố

Với một nhóm <code>N</code> replica và một thao tác cần <code>K</code> xác nhận, tối thiểu <code>K</code> replica phải reachable và đáp ứng đúng yêu cầu trong thời gian chờ. Nếu <code>f</code> replica không sẵn sàng và <code>N-f &lt; K</code>, thao tác không thể thỏa quorum trong phạm vi mô hình đơn giản.

Ví dụ <code>N=5</code>:

| R / W | Quorum giao nhau? | Mất 2 replica có thể đọc? | Mất 2 replica có thể ghi? |
|---|---|---|---|
| R=3, W=3 | Có | Có, nếu ba replica còn lại hoạt động đúng | Có, nếu ba replica còn lại hoạt động đúng |
| R=1, W=5 | Có | Có | Không |
| R=5, W=1 | Có | Không | Có |
| R=2, W=4 | Có | Có | Không |

Bảng minh họa **đủ số replica**; trong production còn có network partition, placement, coordinator, timeout, disk failure và hoạt động cluster. Không thể xem số replica còn sống là bảo đảm mọi câu query sẽ thành công.

### 13.1. Majority quorum và phân vùng mạng

Với <code>N=5</code> và majority <code>3</code>, một phân vùng 3–2 có thể để phía ba replica duy trì khả năng đáp ứng các yêu cầu quorum phù hợp, còn phía hai replica không đủ quorum. Điều này hỗ trợ tránh hai tập majority tách rời cùng được công nhận; nhưng cơ chế leadership, term/epoch và cách xử lý yêu cầu vẫn cần được giao thức bảo đảm.

Nếu hệ thống dùng quorum linh hoạt hoặc hinted/sloppy quorum trên node thay thế, tập xác nhận có thể **không còn** là tập con của đúng N replica danh nghĩa. Khi ấy công thức đơn giản cần được đánh giá lại với thuật toán thực tế.

### 13.2. Quorum và tail latency

Chờ nhiều replica thường có chi phí: operation cần đợi đủ số xác nhận theo chính sách. Nếu một replica chậm hoặc một datacenter có RTT lớn, latency p95/p99 có thể tăng. <code>ALL</code> đặc biệt nhạy cảm khi một replica lỗi; <code>ONE</code> thường có độ trễ và khả năng sẵn sàng thuận lợi hơn nhưng đánh đổi bảo đảm quan sát.

Không chọn consistency level chỉ dựa vào p50. Cần đo p95/p99, timeout, unavailable, repair backlog và trạng thái trong các kịch bản node restart, failover, mất mạng hoặc vùng bị phân tách.

## 14. Phân tích các tình huống kiểm chứng công thức

### 14.1. Sau một ghi đã được xác nhận

~~~text
T0: A, B, C có status=CREATED
T1: Java ghi PAID với W=2
T2: A, B xác nhận PAID -> client nhận success
T3: Client đọc với R=2; B, C phản hồi
~~~

Nếu B có phiên bản PAID, C còn CREATED và giao thức đọc có cơ chế chọn phiên bản hợp lệ, lần đọc có cơ sở trả PAID. Nhưng muốn nói chắc về kết quả phải biết thuật toán chọn version, lỗi replica, đọc chồng lấn và chính sách consistency cụ thể.

### 14.2. Đọc trước khi ghi hoàn tất

~~~text
T0: Java bắt đầu ghi PAID
T1: A nhận PAID
T2: Java khác bắt đầu đọc
T3: Đọc thu thập từ B, C (cả hai còn CREATED)
T4: B nhận PAID; ghi được xác nhận thành công
~~~

Phép đọc ở T2 **chồng lấn** với ghi, nên không thể áp dụng lập luận “đọc sau ghi thành công” cho trường hợp này. Một lịch sử linearizable cũng có thể cho phép đọc giá trị cũ khi hai thao tác chồng lấn theo thứ tự hợp lệ.

### 14.3. Ghi bị timeout nhưng có tác dụng

~~~text
T0: Java ghi PAID, yêu cầu W=2
T1: A và B áp dụng ghi
T2: Phản hồi B bị mất trên mạng
T3: Java báo WriteTimeout
T4: Client retry vô điều kiện một nghiệp vụ không idempotent
~~~

Ở T3 chưa thể suy rằng không có bản ghi. Nếu lệnh là “tăng số lần thanh toán” thay vì “gán trạng thái với ID ổn định”, retry có thể gây hiệu ứng trùng.

Hướng xử lý là đánh dấu kết quả chưa xác định, đối soát theo operation ID/idempotency key hoặc dùng ghi có điều kiện. Bảo đảm đúng đắn của ứng dụng đến từ cả **giao thức truy cập và mô hình nghiệp vụ**, không chỉ từ W.

### 14.4. Đọc sau ghi ở một datacenter khác

~~~text
T0: dc_east có 3 replica, dc_west có 3 replica
T1: Ghi LOCAL_QUORUM ở dc_east, nhận hai ack phía đông
T2: Lập tức đọc LOCAL_QUORUM ở dc_west
~~~

Không có giao tập trực tiếp; không được suy rằng read ở phía tây đã thấy write, dù mỗi bên đều có quorum địa phương. Phải xem tốc độ/đảm bảo replication xuyên vùng và chính sách của hệ thống.

### 14.5. Ghi đồng thời làm mất cập nhật nghiệp vụ

~~~text
T0: order.version = 7
T1: Worker A đọc version 7
T2: Worker B đọc version 7
T3: A ghi status=PAID, version=8 với quorum
T4: B ghi status=CANCELLED, version=8 với quorum
~~~

Cả hai ghi có thể được chấp nhận nếu chỉ là upsert thường. Quorum không kiểm tra <code>expectedVersion</code>. Cần CAS/LWT hoặc cơ chế giao dịch/điều kiện ghi phù hợp để chỉ một chuyển trạng thái thắng.

## 15. Chọn consistency theo yêu cầu thay vì theo tên cấu hình

Một quy trình thiết kế:

1. **Xác định bất biến:** ghi lặp có chấp nhận không? Đọc stale trong bao lâu? Một khách có bắt buộc thấy chính trạng thái vừa lưu không?
2. **Chọn vùng truy cập:** client ghi/đọc tại cùng DC hay di chuyển vùng? Có multi-primary, read replica hoặc cache không?
3. **Liệt kê loại thao tác:** lookup, update đơn giản, tăng bộ đếm, CAS, transaction nhiều bản ghi, projection bất đồng bộ.
4. **Đánh giá cơ chế thật của datastore:** Cassandra CL/LWT, MongoDB concerns/session, Redis replication/persistence, Neo4j transaction/bookmark.
5. **Đặt mục tiêu lỗi:** chấp nhận bao nhiêu replica không sẵn sàng, latency và khả năng ghi/đọc còn lại?
6. **Viết hợp đồng quan sát được:** sau API success, người dùng được hứa gì? Nếu timeout, trạng thái trả về là gì?
7. **Kiểm thử và đo:** replica lag, failover, concurrent writes, packet loss, timeouts, p95/p99 và data reconciliation.
8. **Ghi tài liệu quyết định:** vì sao chọn chính sách, những điều không được hứa và cách thay đổi về sau.

### 15.1. Ví dụ ba nhóm dữ liệu

| Nhóm dữ liệu | Yêu cầu | Chính sách cần đánh giá |
|---|---|---|
| Trạng thái thanh toán | Không double-charge; sau success phải có bằng chứng | Idempotency/CAS/transaction và xác nhận ghi phù hợp; quorum không đủ |
| Dòng hoạt động | Có thể hiển thị trễ vài giây; ưu tiên ghi throughput | CL/replication và read model theo partition, reconciliation |
| Cache trang sản phẩm | Có thể stale ngắn; cache mất có thể phục hồi | Redis TTL/invalidation, nguồn dữ liệu chính, hạn chế bão fallback |

Trong cả ba, không có một cấu hình <code>R/W</code> tối ưu chung. Thay đổi một trạng thái thanh toán liên quan điều kiện giao dịch; cache chấp nhận stale có thể ưu tiên độ trễ và tính sẵn sàng.

## 16. Kiểm thử quorum và nhất quán bằng datastore thật

### 16.1. Kiểm thử tính giao tập ở cấp toán học

Đầu tiên kiểm chứng phép đếm độc lập với driver:

| Case | N | R | W | Kết quả mong đợi |
|---|---:|---:|---:|---|
| Hai quorum majorities | 3 | 2 | 2 | Mọi R-set và W-set giao nhau |
| Không vượt N | 3 | 1 | 2 | Tồn tại cặp tập không giao nhau |
| Quorum bất đối xứng | 5 | 2 | 4 | Mọi cặp giao nhau ít nhất một |
| Hai địa phương khác vùng | 3+3 | 2 phía Tây | 2 phía Đông | Không được dùng N=3 để chứng minh giao |

Có thể sinh tổ hợp các tập con để xác minh định lý giao tập trong unit test. Kiểm thử toán học **không** chứng minh thực thi phân tán của driver.

### 16.2. Integration test với Cassandra

Dùng môi trường Cassandra có đủ replica (ví dụ cluster test ba node), tạo keyspace với RF thích hợp rồi:

1. Ghi một khóa bằng <code>ONE</code>, đọc bằng <code>ONE</code>; quan sát khả năng lệch bản sao trong điều kiện replica lag được mô phỏng.
2. Ghi <code>LOCAL_QUORUM</code>, đọc <code>LOCAL_QUORUM</code> trong cùng DC sau khi ghi thành công; so sánh với kỳ vọng và kiểm tra tình huống lỗi.
3. Tắt một replica, xác minh quorum còn khả dụng nếu đủ node/đường mạng. Tắt thêm node và quan sát timeout/unavailable.
4. Tạo hai writer thay đổi một trường dựa trên cùng version; chứng minh regular upsert không tự ngăn lost update.
5. Chạy LWT với <code>IF version = ?</code> từ hai writer; kiểm tra đúng một thao tác được <code>[applied]=true</code> khi điều kiện cùng phiên bản.
6. Gây timeout phản hồi sau khi ghi để kiểm tra phương án đối soát; không giả định lỗi timeout = rollback.
7. Nếu có multi-DC test, kiểm tra write/read <code>LOCAL_QUORUM</code> ở hai vùng khác nhau trong điều kiện replication lag.

Không dùng mock repository để kết luận Cassandra đạt consistency level nào. Mock chỉ xác minh ứng dụng phân loại exception, retry và kết quả trả về.

### 16.3. Kiểm thử với MongoDB, Redis, Neo4j

- **MongoDB:** thử majority write/read và truy cập secondary khi có lag; kiểm tra session causal consistency khi use case yêu cầu. Tạo hai update có điều kiện để chứng minh OCC, tránh gọi majority là CAS.
- **Redis:** thử write + WAIT rồi thực hiện failover trong test; kiểm tra kết quả theo topology/persistence thực tế. Quan sát khả năng replica read stale và không đồng nhất cache với nguồn chính.
- **Neo4j:** viết trong một session, chuyển bookmark sang session đọc; xác minh causal read khi routing tới máy chủ khác. Kiểm tra transaction/constraint khi hai writer tranh chấp.

Các test phải ghi lại phiên bản server/driver, RF, topology, consistency level, lỗi mạng, dữ liệu ban đầu, thời gian thực hiện và expected outcome. Việc một test luôn trả giá trị mới trong điều kiện không tải không chứng minh không bao giờ có stale read khi lỗi thật.

### 16.4. Tiêu chí đánh giá công bằng

Một phép kiểm thử tốt tạo ra **sai khác có chủ đích** giữa các trạng thái (ví dụ một replica có phiên bản cũ), sau đó xác minh giao thức xử lý đúng kỳ vọng. Nếu cả ba replica đều đã đồng bộ trước khi đọc, đọc <code>ONE</code> và <code>QUORUM</code> có thể cho cùng kết quả, khiến test không phân biệt được bảo đảm nào mạnh hơn.

Tránh viết test dựa vào sleep cố định rồi giả định thời điểm replica cập nhật. Dùng điều kiện quan sát, fault injection, metric replication hoặc cơ chế test được kiểm soát khi khả thi.

## 17. Quan sát và runbook khi nghi ngờ đọc dữ liệu cũ

### 17.1. Các metric cần có

| Thành phần | Cần quan sát | Mục đích |
|---|---|---|
| Java service | Operation, consistency level, timeout, unavailable, retry, độ trễ p95/p99 | Biết caller thực sự yêu cầu bảo đảm nào |
| Cassandra | Read/write latency, replica failures, hints/repair, tombstones, per-DC health | Xác định mất cân bằng, bản sao trễ và lỗi quorum |
| MongoDB | Read/write concern, replication lag, primary changes, majority commit status | Xác định vì sao majority/secondary reads khác kỳ vọng |
| Redis | Replica offset/lag, persistence state, failover, cache hit/miss và eviction | Tránh nhầm replica nhận dữ liệu với durability |
| Neo4j | Transaction commit, leader/follower state, routing, bookmark waits, query errors | Biết causal read bị chậm hay lỗi ở đâu |
| Ứng dụng nghiệp vụ | requestId/idempotency key, orderVersion, event position | Đối chiếu hiệu ứng thật mà không dựa riêng timestamp |

Log cần có trace ID và operation name, nhưng tránh ghi thẳng token, dữ liệu thanh toán, customer ID làm label metric cardinality cao.

### 17.2. Runbook khi API trả trạng thái cũ

1. Xác định đường đọc thực tế: datastore, cụm, DC/region, cache, read preference, consistency level và session.
2. Kiểm tra write đã được xác nhận theo chính sách nào và thời điểm hoàn tất ở client.
3. So sánh version/idempotency key của dữ liệu đang đọc với bản ghi nguồn; không dựa duy nhất vào wall-clock timestamp.
4. Kiểm tra replication lag, trạng thái node, read repair/hint/repair backlog nếu phù hợp datastore.
5. Xác định đọc có xảy ra trước khi ghi hoàn tất, từ DC khác hay qua cache stale không.
6. Với timeout ghi, đối soát trước khi retry nghiệp vụ không idempotent.
7. Sau khi xử lý, thử lại điều kiện lỗi và xác nhận behavior/metrics theo SLO đã công bố.

Không tự động nâng mọi thao tác lên <code>ALL</code> chỉ vì thấy stale read: điều đó có thể làm giảm availability đáng kể và vẫn chưa giải quyết xung đột ứng dụng, cache hay giao dịch xuyên datastore.

## 18. Bài tập tổng hợp: đọc trạng thái đơn ở hai vùng

**Bối cảnh:** một hệ thống Java lưu trạng thái đơn hàng. Phần hoạt động khách hàng dùng Cassandra, thông tin đơn chính lưu MongoDB, Redis làm cache, Neo4j lưu đồ thị quan hệ. Ứng dụng cần hiển thị trạng thái đơn và ngăn đổi trạng thái sai khi hai request cùng xử lý.

### Phần A — Chứng minh toán học

Với <code>N=5</code>, tính những cặp <code>R, W</code> nguyên dương nào thỏa <code>R+W&gt;5</code>. Chọn hai cấu hình bất đối xứng, xác định số replica có thể không sẵn sàng trước khi mỗi loại thao tác mất quorum. Viết rõ giả định cùng một tập bản sao.

### Phần B — Thực hiện Cassandra

1. Tạo <code>NetworkTopologyStrategy</code> với RF=3 ở một DC thực hành.
2. Dùng Java Driver thiết lập <code>LOCAL_QUORUM</code> cho read và write; ghi rõ kỳ vọng giao tập.
3. Triển khai update thông thường theo <code>version</code> và kiểm chứng nó **không** là OCC.
4. Chuyển sang LWT <code>IF version = ?</code>, kiểm tra <code>wasApplied()</code> trong hai request cạnh tranh.
5. Mô phỏng node lỗi để quan sát availability và timeout; ghi lại latency p95/p99.
6. Nếu có hai DC, thử đọc ở DC khác sau ghi local quorum, kiểm tra giới hạn suy luận theo vùng.

### Phần C — Đối chiếu ba datastore còn lại

- Với MongoDB, dùng majority write concern và xác định read concern/session cần cho hợp đồng đã chọn. Nêu vì sao nó khác công thức Cassandra.
- Với Redis, thử <code>WAIT</code> và giải thích vì sao không thể hứa durable quorum/linearizability từ phản hồi của lệnh.
- Với Neo4j, truyền bookmark khi đọc ở session mới; phân biệt causal read với transaction/CAS của nghiệp vụ.

### Phần D — Báo cáo quyết định

| Mục | Nội dung cần nộp |
|---|---|
| Hợp đồng | “Sau API success, caller được hứa điều gì?” |
| Toán học | N, R, W, phạm vi replica, kiểm chứng giao tập |
| Vận hành | Khi replica lỗi, read/write nào còn khả dụng; latency thay đổi |
| Tính đúng | Test lost update, CAS, timeout chưa rõ kết quả |
| Liên vùng | Khác biệt local/global; có cache/secondary không |
| Khả năng phục hồi | Repair, đối soát, idempotency, backup/persistence |
| Giới hạn | Những bảo đảm không thể kết luận chỉ từ R+W>N |

**Tiêu chí đạt:** người học chứng minh được quorum intersection nhưng không suy diễn quá mức; chỉ ra được tính sẵn sàng và tail latency; dùng driver Java thiết lập consistency level chính xác; kiểm chứng ghi đồng thời và nêu khác biệt thực chất giữa Cassandra, MongoDB, Redis, Neo4j.

## 19. Câu hỏi tự đánh giá

1. <code>N</code> trong công thức R+W>N thường áp dụng cho toàn cluster hay cho nhóm replica của khóa/partition?
2. Tại sao R+W=N không bảo đảm hai tập giao nhau?
3. Với N=5, R=2, W=4, ít nhất có bao nhiêu bản sao nằm trong giao tập?
4. Điều kiện <code>2W>N</code> nói về loại giao tập nào?
5. Vì sao một bản sao giao nhau chưa đủ chứng minh linearizability?
6. Khi read bắt đầu trong lúc write chưa hoàn tất, có thể áp dụng nguyên vẹn lập luận read-after-write không?
7. Cassandra LOCAL_QUORUM ở hai datacenter có bảo đảm giao tập với nhau không?
8. Vì sao trường <code>version</code> trong Cassandra bình thường không tự ngăn lost update?
9. Khi nào cần dùng LWT và phân biệt <code>LOCAL_SERIAL</code> với <code>LOCAL_QUORUM</code> ra sao?
10. Majority read concern trong MongoDB có mặc nhiên là linearizable read không?
11. Redis WAIT xác nhận điều gì và không bảo đảm điều gì về persistence/failover?
12. Bookmark trong Neo4j hỗ trợ causal ordering như thế nào?
13. Quorum có thể làm availability giảm khi tăng R hoặc W không? Hãy minh họa với N=5.
14. Tại sao write timeout không có nghĩa dữ liệu chưa được áp dụng?
15. Làm sao thiết kế test phân biệt một lần đọc ONE trả giá trị mới tình cờ với bảo đảm quorum mạnh hơn?
16. Khi hệ thống dùng MongoDB làm nguồn chính, Redis làm cache và Neo4j làm projection, công thức R+W>N có bảo đảm nhất quán giữa ba nơi không?

**Kết quả mong đợi:** người học hiểu rằng <code>R+W>N</code> là **định lý giao tập quorum trong một nhóm replica xác định**. Nó giúp giải thích các lựa chọn consistency level nhưng phải được đặt cạnh version/reconciliation, topology, thứ tự thao tác, durability, transaction và cơ chế riêng của từng datastore. Thiết kế ứng dụng Java đúng đắn cần bảo đảm điều đã hứa ở tầng nghiệp vụ bằng cấu hình thực tế, thao tác có điều kiện, kiểm thử lỗi và đối soát, thay vì chỉ dựa vào một bất đẳng thức.
