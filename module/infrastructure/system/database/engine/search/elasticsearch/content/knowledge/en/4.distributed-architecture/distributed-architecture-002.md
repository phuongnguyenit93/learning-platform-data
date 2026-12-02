# Cluster state, lựa chọn master và điều kiện hình thành cluster trong Elasticsearch

## 1. Bối cảnh: vì sao Elasticsearch cần cơ chế điều phối?

Trong chương **Kiến trúc phân tán** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, chúng ta tìm hiểu cách nhiều tiến trình Elasticsearch phối hợp thành một cluster thống nhất. Module hướng đến việc lập chỉ mục và tìm kiếm toàn văn trên document, xây dựng mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, cũng như quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Những chức năng này đều cần một cluster có trạng thái điều phối nhất quán.

Giả sử hệ thống tìm kiếm sản phẩm có ba node. Khi quản trị viên tạo index, một node mới gia nhập hoặc một data node bị mất kết nối, tất cả node còn hoạt động cần thống nhất về những câu hỏi như:

- Index nào đang tồn tại, mapping của index là gì?
- Node nào thuộc cluster?
- Primary shard và replica shard được phân bổ ở đâu?
- Node nào đang chịu trách nhiệm cập nhật thông tin điều phối chung?
- Khi mạng chia cắt, nhóm node nào có quyền quyết định thay đổi cấu trúc cluster?

Elasticsearch giải quyết thông qua **cluster state**, một **elected master node** và quy tắc biểu quyết dựa trên **quorum**. Việc khám phá node (*discovery*) và khởi tạo một cluster mới (*bootstrapping*) giúp quá trình này bắt đầu an toàn.

Sau bài học, bạn có thể phân biệt cluster state với dữ liệu document; giải thích master election, voting-only node và quorum; cấu hình discovery và bootstrap đúng vòng đời; phân tích các tình huống mất node/chia mạng; sử dụng REST API để kiểm tra master và trạng thái cluster.

## 2. Cluster state là gì?

**Cluster state** là cấu trúc dữ liệu điều phối được các node sử dụng để thống nhất cách cluster vận hành. Trong một cluster đã hình thành, node master được bầu duy trì trạng thái có thẩm quyền và công bố các thay đổi cho những node còn lại.

Một cách hình dung:

| Nhóm thông tin | Nội dung tiêu biểu | Tại sao cần? |
|---|---|---|
| Nhận dạng cluster | Tên cluster, cluster UUID, phiên bản trạng thái | Phân biệt cluster và tiến trình cập nhật |
| Thành viên | Danh sách node, ID, vai trò, địa chỉ | Biết node nào có thể tham gia xử lý hoặc biểu quyết |
| Index metadata | Tên index, mapping, index settings | Các node hiểu cấu trúc dữ liệu và cách vận hành index |
| Routing table | Trạng thái/vị trí primary và replica shard | Quyết định shard nào được dùng hoặc cần phục hồi |
| Cluster settings | Một số cấu hình áp dụng phạm vi cluster | Phối hợp cách phân bổ và quản lý tài nguyên |
| Coordination metadata | Voting configuration và thông tin phục vụ điều phối | Hỗ trợ bầu master và cam kết thay đổi an toàn |

### 2.1. Cluster state không phải nội dung của tất cả document

Cluster state chứa **metadata và thông tin routing**, chứ không phải tập hợp toàn bộ document hay các posting list của Lucene. Document thực tế nằm trong những shard trên data node. Nếu index có hàng triệu sản phẩm, cluster state không cần chứa nội dung đầy đủ của hàng triệu sản phẩm để biết shard của index nằm ở đâu.

Khi gửi một truy vấn tìm kiếm đến một node, node điều phối sử dụng trạng thái cluster để xác định những shard liên quan. Công việc tìm kiếm dữ liệu và tính relevance score diễn ra trên bản shard phù hợp; **master không phải điểm trung chuyển bắt buộc của mọi lượt tìm kiếm hoặc ghi document**.

### 2.2. Ai tạo và phổ biến cluster state?

Các thao tác như tạo index, thay mapping, đổi một số settings, node gia nhập/rời cluster hoặc phân bổ lại shard có thể dẫn đến cập nhật cluster state.

Luồng khái quát:

```mermaid
sequenceDiagram
    participant A as Ứng dụng quản trị
    participant M as Elected master
    participant V as Master-eligible voters
    participant D as Các node còn lại
    A->>M: Yêu cầu thay đổi metadata
    M->>M: Tính cluster state mới
    M->>V: Công bố state mới
    M->>D: Công bố state mới
    V-->>M: Xác nhận nhận state
    Note over M,V: Đủ quorum để commit
    M->>V: Thông báo state đã commit
    M->>D: Thông báo state đã commit
    V-->>M: Áp dụng và xác nhận
    D-->>M: Áp dụng và xác nhận
```

Đây là mô hình đơn giản hóa: quá trình publication gồm pha phát trạng thái mới, thu thập đủ xác nhận để **commit**, rồi yêu cầu các node **apply** trạng thái đã commit. Những node đã nhận state nhưng chưa được thông báo commit chưa được coi là đã áp dụng state mới. Nếu cluster không thể commit trong giới hạn thời gian công bố, master có thể từ chức và bắt đầu quá trình bầu lại.

Các bản cập nhật kế tiếp thường được truyền dưới dạng **diff** thay vì gửi lại toàn bộ trạng thái. Node bị thiếu lịch sử state, chẳng hạn sau khi gia nhập lại, có thể được gửi bản đầy đủ để đồng bộ. Cluster state có **version** cho các lần cập nhật và cơ chế điều phối sử dụng **term** nhằm xử lý chuyển giao master; không được suy ra rằng một node giữ bản state cũ có quyền tự công bố metadata mới.

### 2.3. Vì sao cluster state ảnh hưởng đến hiệu năng?

Nhiều index, nhiều shard, mapping phình to hoặc cập nhật mapping liên tục có thể làm metadata lớn và tăng chi phí công bố/truyền/áp dụng state. Việc tạo hàng loạt index và thay đổi cấu trúc có thể khiến hàng đợi tác vụ cluster state tích tụ. Độ ổn định của master, tốc độ lưu trữ và độ trễ kết nối giữa các master-eligible node do đó có thể ảnh hưởng đến thao tác quản trị toàn cluster.

**Đừng gọi API lấy toàn bộ cluster state liên tục để monitoring**: phản hồi có thể rất lớn, cấu trúc nội bộ không được bảo đảm ổn định qua phiên bản. Hãy dùng các API chuyên biệt như cluster health, nodes info, CAT master, pending tasks; chỉ lấy phần nhỏ của cluster state khi cần chẩn đoán.

## 3. Master node, master-eligible node và voting-only node

Elasticsearch phân biệt vai trò của một node với việc node đó có đang được bầu làm master hay không:

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Master-eligible node** | Node có role `master`, có thể tham gia quy trình điều phối và biểu quyết. |
| **Elected master node** | Node đã được đa số cần thiết bầu làm master hiện tại; duy trì metadata và quyết định điều phối cluster. |
| **Voting-only master-eligible node** | Node có roles `master` và `voting_only`; tham gia bỏ phiếu nhưng **không thể trở thành elected master**. |
| **Data node** | Node chứa shard và xử lý dữ liệu/tìm kiếm; có thể đồng thời có vai trò master nếu được cấu hình như vậy. |
| **Coordinating node** | Vai trò điều phối request và gom kết quả tìm kiếm; các node đều có khả năng điều phối request, kể cả node không giữ shard. |

Một cluster bình thường chỉ có **một elected master tại một thời điểm**. Không phải mọi master-eligible node đều là master đang được bầu.

Elected master chịu trách nhiệm quản trị những thay đổi chung, như quản lý thành viên, index metadata và phân bổ shard. Primary shard nhận và xử lý ghi dữ liệu trên data node tương ứng; **master của cluster khác với primary shard**.

### 3.1. Cấu hình role bằng `node.roles`

Node chuyên làm master:

```yaml
node.name: master-a
node.roles: [ master ]
```

Node có thể bỏ phiếu nhưng không được bầu làm master:

```yaml
node.name: voter-c
node.roles: [ master, voting_only ]
```

Node chuyên giữ dữ liệu:

```yaml
node.name: data-d
node.roles: [ data ]
```

Trong cấu hình thực tế, một node có thể có nhiều role. Ví dụ trên chỉ minh họa các vai trò riêng lẻ; toàn cluster vẫn phải có data role thích hợp và các role khác cho tính năng đang sử dụng.

Các điểm cần nhớ:

- Chỉ node có `master` mới có thể mang thêm role `voting_only`.
- Voting-only node đóng góp phiếu vào quyết định và vào quá trình publication, nên vẫn cần kết nối mạng và lưu trữ ổn định.
- Muốn chịu được lỗi mất một master-eligible node theo mô hình thông thường, cluster cần ít nhất **ba master-eligible node**, trong đó **ít nhất hai node có khả năng thật sự được bầu làm master**.
- Master-eligible node cũng cần `path.data` bền vững vì metadata cluster được lưu trên đĩa, ngay cả khi node không mang vai trò data.
- Trong cluster lớn, thường nên dành node master riêng để các tác vụ tìm kiếm/ingest nặng không làm gián đoạn điều phối.

## 4. Master election hoạt động thế nào?

**Master election** là quá trình các master-eligible node phối hợp lựa chọn một node có quyền điều phối cluster. Quá trình này xảy ra khi cluster hình thành lần đầu hoặc khi elected master trước đó ngừng hoạt động/không còn được coi là hợp lệ.

Elasticsearch dùng cơ chế điều phối dựa trên biểu quyết; một node không thể tự xưng master được cả cluster công nhận nếu thiếu **quorum**.

### 4.1. Quorum là đa số của voting configuration

**Voting configuration** là tập node mà phiếu được tính trong các quyết định như bầu master hoặc commit cluster state. Trong nhiều trường hợp tập này trùng với các master-eligible node hiện tại, nhưng không phải lúc nào cũng hoàn toàn trùng. Elasticsearch có thể tự điều chỉnh voting configuration khi node gia nhập/rời cluster, bao gồm tối ưu tập biểu quyết trong một số cluster có số node chẵn.

Điều kiện quyết định thông thường:

```text
Quorum = floor(số node trong voting configuration / 2) + 1
```

Ví dụ các trường hợp voting configuration đã xác định:

| Số voter trong cấu hình biểu quyết | Số phiếu tối thiểu | Số voter đồng thời có thể mất mà vẫn giữ quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

**Không suy ra quorum chỉ từ tổng số node**: data-only node không đóng góp phiếu cho master election. Khi số master-eligible node và voting configuration khác nhau, hãy dùng **số voter trong cấu hình hiện hành** để lý giải quorum; số lượng data node không thay đổi trực tiếp kết quả.

### 4.2. Tại sao quorum ngăn “split brain”?

Giả sử ba voter `A`, `B`, `C`, cần ít nhất hai phiếu. Mạng bị chia thành:

```text
Nhóm 1                     Nhóm 2
┌───────────────┐           ┌─────────┐
│ A      B      │           │ C       │
│ 2/3: quorum   │           │ 1/3     │
│ có thể bầu    │           │ thiếu   │
│ master        │           │ quorum  │
└───────────────┘           └─────────┘
```

Chỉ nhóm `A+B` có đủ đa số để bầu master và cam kết trạng thái mới. Nhóm `C` không thể đồng thời hình thành một master hợp lệ khác. Hai tập con đều là **đa số** của cùng voting configuration bắt buộc có phần tử giao nhau; đây là nguyên lý giúp tránh hai nhóm cam kết các quyết định mâu thuẫn.

Nếu mạng phân chia thành nhóm không đủ đa số, một số request có thể lỗi hoặc bị gián đoạn; việc tìm kiếm/đọc ở từng shard phụ thuộc thêm vào trạng thái dữ liệu và cách cluster xử lý kết nối. **Không được bảo đảm rằng mọi thao tác đọc vẫn hoạt động chỉ vì một data node còn sống**.

### 4.3. Khi master ngừng hoạt động

1. Các node phát hiện kết nối hay kiểm tra sức khỏe với master thất bại.
2. Chúng bắt đầu lại discovery và quy trình election.
3. Một ứng viên có đủ phiếu hợp lệ được bầu làm elected master mới.
4. Master mới tiếp tục quản lý cluster state và điều phối recovery/phân bổ shard nếu cần.

Trong giai đoạn chưa có master, nhiều thao tác quản trị metadata sẽ không thể hoàn thành. Elasticsearch có thể ghi log kiểu `master not discovered yet` hoặc trả lỗi liên quan đến việc chưa phát hiện master. Một số request dữ liệu cũng có thể gặp lỗi; cần phân biệt lỗi điều phối với lỗi primary shard không sẵn sàng.

**Thêm replica shard không tạo thêm phiếu bầu master.** Replica bảo vệ tính sẵn sàng của dữ liệu trên shard, còn quorum bảo vệ tính nhất quán của quyết định điều phối.

## 5. Điều kiện hình thành một cluster

Cần phân biệt ba tình huống: **khởi tạo cluster mới hoàn toàn**, **node gia nhập cluster đã tồn tại** và **khởi động lại node/cluster đã có metadata**.

### 5.1. Discovery: các node tìm thấy nhau

Khi chưa biết master hiện tại, Elasticsearch dùng quá trình **discovery** để tìm các peer có khả năng điều phối. Một nguồn khởi đầu thường là `discovery.seed_hosts`, chứa những địa chỉ có thể kết nối đến các master-eligible node. Node hỏi những peer đã tìm thấy để mở rộng danh sách node mà chúng biết.

Ví dụ:

```yaml
discovery.seed_hosts:
  - master-a.internal.example:9300
  - master-b.internal.example:9300
  - master-c.internal.example:9300
```

`9300` thường là **transport port** để các node Elasticsearch trao đổi với nhau; nó khác **HTTP REST API port** thường là `9200`. Giá trị thực tế có thể thay đổi theo cấu hình. Nếu DNS, network, firewall hoặc TLS transport không cho các node liên lạc, chúng sẽ không thể hoàn tất quá trình khám phá và gia nhập như mong muốn.

`discovery.seed_hosts` chỉ là **đầu mối tìm peer**, không phải danh sách voter bắt buộc của mọi phiên bầu chọn. Các node có thể tìm thêm peer qua discovery và cluster state.

### 5.2. Bootstrapping: khởi tạo cluster lần đầu

Một cluster **mới hoàn toàn**, chưa từng hình thành và chưa có cluster metadata, cần xác lập **cấu hình biểu quyết ban đầu** để tổ chức cuộc bầu master đầu tiên. Với cluster nhiều node tự quản lý, cơ chế này dùng setting:

```yaml
cluster.initial_master_nodes:
  - master-a
  - master-b
  - master-c
```

Đây là **danh sách node.name của những master-eligible node tham gia bootstrap**, không phải danh sách host:port seed. Các tên phải khớp **chính xác** với `node.name`, kể cả việc dùng tên ngắn hay FQDN.

Các quy tắc đặc biệt quan trọng:

1. Chỉ đặt `cluster.initial_master_nodes` khi **bootstrap một cluster mới lần đầu**.
2. Mọi node được cấu hình setting này trong cùng đợt bootstrap phải dùng **chính xác cùng một danh sách**.
3. Không đặt setting này trên node không có vai trò master.
4. **Sau khi cluster hình thành thành công, xóa setting này khỏi cấu hình của tất cả node và không cấu hình lại cho cluster đó**, kể cả khi thêm node hoặc khởi động lại toàn cluster.
5. Đừng nhầm `cluster.initial_master_nodes` với `discovery.seed_hosts`: cái trước chỉ định tập khởi đầu để bầu master lần đầu, cái sau giúp tìm địa chỉ peer.

Giữ `cluster.initial_master_nodes` sau khi cluster đã tồn tại làm tăng nguy cơ cấu hình sai và khởi tạo nhầm **một cluster thứ hai**. Các cluster đã hình thành riêng biệt không thể được hợp nhất an toàn chỉ bằng cách đặt cùng `cluster.name`.

### 5.3. Cluster đã hình thành: node gia nhập hoặc khởi động lại

Sau bootstrap, cluster có metadata và **cluster UUID** riêng. Các node từng gia nhập lưu thông tin cần thiết trên đĩa. Khi chúng khởi động lại, chúng dùng dữ liệu đã lưu để tìm và gia nhập **cluster cũ**. Node mới hoàn toàn có thể học thông tin điều phối từ elected master đang hoạt động thông qua discovery.

Trong trạng thái này:

- Giữ `cluster.name` thống nhất và cấu hình discovery để tìm được các node chủ chốt.
- Bảo đảm phiên bản Elasticsearch tương thích với cluster trong quy trình nâng cấp/triển khai.
- Đảm bảo transport connectivity, TLS/certificate trust nếu bật security, địa chỉ publish có thể kết nối và role hợp lệ.
- Duy trì dữ liệu trên `path.data` đối với node đã có metadata; không xóa dữ liệu chỉ để buộc node gia nhập.
- Không thêm lại `cluster.initial_master_nodes`.

**Cluster UUID** phân biệt hai cluster đã bootstrap riêng biệt dù chúng dùng trùng tên. Khi một node báo xung đột cluster UUID, phải điều tra nguồn metadata/đường dẫn dữ liệu và lịch sử hình thành; không sửa bằng cách đổi tên cluster hoặc xóa dữ liệu một cách tùy tiện.

### 5.4. Sơ đồ quyết định

```mermaid
flowchart TD
    Start["Node Elasticsearch khởi động"] --> Prior{"Node thuộc cluster<br/>đã hình thành?"}
    Prior -->|Có| DiscoverExisting["Tìm peer/master hiện có<br/>bằng discovery và metadata đã lưu"]
    Prior -->|Chưa| New{"Đang bootstrap cluster<br/>mới hoàn toàn?"}
    New -->|Có| Bootstrap["Dùng initial_master_nodes<br/>để xác lập voter ban đầu"]
    New -->|Không| DiscoverExisting
    Bootstrap --> Reach{"Tìm được voter cần thiết,<br/>đủ quorum?"}
    DiscoverExisting --> Reach
    Reach -->|Không| Retry["Tiếp tục discovery;<br/>đọc log, kiểm tra kết nối"]
    Retry --> Reach
    Reach -->|Có| Elect["Bầu hoặc nhận diện elected master"]
    Elect --> Join["Xác thực điều kiện gia nhập<br/>và đồng bộ cluster state"]
    Join --> Ready["Cluster/node hoạt động<br/>theo state đã cam kết"]
```

Sơ đồ chỉ nhằm phân biệt các giai đoạn. Một node **không có role master** không tự tham gia bầu chọn; nó tiếp tục khám phá cho đến khi thấy elected master đủ điều kiện để gia nhập.

## 6. Ví dụ cấu hình ba node tự quản lý

Đây là cấu hình minh họa cho **một cluster lab mới** gồm ba node vừa có thể được bầu master, vừa lưu trữ data. Địa chỉ dùng dải IP tài liệu `192.0.2.0/24` nên **phải được thay bằng địa chỉ thực tế**; ví dụ chưa bao gồm cấu hình TLS transport, chứng chỉ và các kiểm tra hệ điều hành cần cho triển khai nhiều node.

| Node | `node.name` | `network.host` | Role trong ví dụ |
|---|---|---|---|
| A | `master-a` | `192.0.2.11` | `master, data, ingest` |
| B | `master-b` | `192.0.2.12` | `master, data, ingest` |
| C | `master-c` | `192.0.2.13` | `master, data, ingest` |

Ví dụ `elasticsearch.yml` của **node A, chỉ trong lần bootstrap đầu tiên**:

```yaml
cluster.name: search-lab
node.name: master-a
node.roles: [ master, data, ingest ]
network.host: 192.0.2.11

discovery.seed_hosts:
  - 192.0.2.11:9300
  - 192.0.2.12:9300
  - 192.0.2.13:9300

# CHỈ cho lần đầu khởi tạo cluster mới.
cluster.initial_master_nodes:
  - master-a
  - master-b
  - master-c
```

Trên node B và C, thay `node.name`/`network.host` theo bảng; giữ nguyên `cluster.name`, `discovery.seed_hosts` và **chính xác cùng** `cluster.initial_master_nodes` trong giai đoạn bootstrap. Mọi node phải thực sự kết nối được trên transport port và có cấu hình bảo mật tương thích.

**Ngay sau khi cluster hình thành và có elected master**, phần cấu hình trên phải được sửa để **bỏ hoàn toàn**:

```yaml
cluster.initial_master_nodes:
  - master-a
  - master-b
  - master-c
```

Các phần còn lại của cấu hình discovery được giữ phù hợp để node có thể tìm peer khi cần. Đây là thay đổi trong **file cấu hình** của hệ thống lab, không phải REST API đổi cluster state.

Khi thêm node data D vào cluster **đã tồn tại**, ví dụ cấu hình:

```yaml
cluster.name: search-lab
node.name: data-d
node.roles: [ data ]
network.host: 192.0.2.14
discovery.seed_hosts:
  - 192.0.2.11:9300
  - 192.0.2.12:9300
  - 192.0.2.13:9300
```

Không khai báo `cluster.initial_master_nodes` trên node D. Nếu hệ thống được quản lý bởi Elastic Cloud, ECK hoặc dịch vụ điều phối, hãy dùng cơ chế cấu hình triển khai tương ứng; các ví dụ `elasticsearch.yml` ở đây nhắm đến **self-managed Elasticsearch**.

## 7. Thí nghiệm tư duy về quorum và mất node

### Tình huống A: ba master-eligible node, một node mất kết nối

Cluster có voter `A, B, C`, quorum = 2. `C` không còn kết nối, `A+B` vẫn hoạt động. Nếu master cũ là `C`, `A+B` có thể bầu master khác và tiếp tục cam kết cluster state mới. Sau khi `C` trở lại, nó đồng bộ state có thẩm quyền thay vì tự áp trạng thái đã cũ lên cluster.

### Tình huống B: chỉ hai master-eligible node

Quorum = 2, nên khi một node ngừng hoạt động thì node còn lại thiếu đa số. Dù còn nhiều data node không có role master, chúng **không bù được phiếu bầu**. Vì vậy hai master-eligible node riêng lẻ không tạo được thiết kế điều phối chịu lỗi một node.

### Tình huống C: hai node có thể làm master, một voting-only node

```text
A = master
B = master
C = master + voting_only
```

Cả ba có thể nằm trong voting configuration, quorum = 2. `C` không thể trở thành elected master, nhưng có thể làm phiếu phân định khi `A` hoặc `B` mất kết nối. Đây là một cách tăng khả năng chịu lỗi điều phối với **ít nhất hai ứng viên master thực sự**. Node C vẫn quan trọng với quá trình commit cluster state.

### Tình huống D: một data node mất, master vẫn khỏe

Nếu node bị mất chỉ có role data và **không thuộc voting configuration**, số phiếu điều phối không tự giảm. Master có thể cập nhật routing table, đánh dấu shard thiếu và phân bổ bản sao khi có đủ tài nguyên. Sức khỏe cluster có thể `yellow` hoặc `red` tùy primary/replica còn hoạt động, nhưng **cluster health khác với việc có đủ quorum bầu master**.

### Tình huống E: tắt nhiều master-eligible node để bảo trì

Không nên dừng đồng thời từ **một nửa voting configuration trở lên**. Sau khi thêm hoặc gỡ node master-eligible, voting configuration có thể thay đổi tự động nhưng cần thời gian để cập nhật/commit; phải xác nhận điều phối đã ổn định trước khi tiếp tục gỡ thêm. Trường hợp gỡ nhiều node cùng lúc cần kế hoạch thay đổi voting configuration phù hợp, không coi việc tăng `number_of_replicas` là giải pháp thay thế.

## 8. Thực hành quan sát qua REST API

Bạn cần quyền giám sát cluster thích hợp và endpoint Elasticsearch đang chạy. Các request sau dùng cú pháp **Kibana Dev Tools Console**; đều là request đọc, không thay đổi cấu hình hoặc dữ liệu.

### 8.1. Nhận dạng cluster và master hiện tại

```http
GET /
GET /_cat/master?v
GET /_cat/nodes?v&h=name,ip,node.role,master
```

`GET /` thường trả `cluster_name`, `cluster_uuid` và thông tin version. `_cat/master` cho biết node đang được bầu làm master; `_cat/nodes` cho phép quan sát các node và cột `master` (thường dấu `*` ở master hiện tại). Nếu tên node dễ nhầm, hãy đối chiếu **node ID** và địa chỉ thực tế.

Với hai node kết nối tới cùng một cluster, trường `cluster_uuid` của `GET /` phải trùng nhau sau khi cluster đã hình thành. Hai endpoint có cùng `cluster_name` nhưng **khác `cluster_uuid`** là dấu hiệu bạn đang gọi hai cluster riêng biệt.

### 8.2. Xem trạng thái sức khỏe và thành viên

```http
GET /_cluster/health?pretty
GET /_nodes?filter_path=nodes.*.name,nodes.*.roles
```

`_cluster/health` thể hiện `number_of_nodes`, `number_of_data_nodes`, `active_primary_shards`, `unassigned_shards` và `status`; đây là chỉ số về tình trạng phân bổ shard, **không trực tiếp phản ánh số phiếu quorum**. API `_nodes` cho biết role đang được node khai báo, nhờ đó phân biệt master-eligible node, voting-only node và data-only node.

### 8.3. Xem một phần nhỏ cluster state

```http
GET /_cluster/state/version,master_node?filter_path=cluster_uuid,version,master_node
```

Phản hồi cho biết phiên bản state và ID của elected master trong phiên quan sát. Khi thao tác quản trị metadata thành công, version có thể thay đổi; không nên dựa vào việc version tăng đơn lẻ để kết luận một request cụ thể đã hoàn tất trên mọi node.

Khi cần kiểm tra **voting configuration** phục vụ điều tra:

```http
GET /_cluster/state/metadata?filter_path=metadata.cluster_coordination.last_committed_config
```

Giá trị trả về là các **node ID** trong cấu hình biểu quyết đã commit; đối chiếu với thông tin node để hiểu ai đang có phiếu. Tên field nội bộ có thể thay đổi giữa các phiên bản, vì vậy chỉ dùng cho chẩn đoán có chủ đích. Trong vận hành thường xuyên, tránh thu thập toàn bộ `/_cluster/state`.

### 8.4. Quan sát hàng đợi tác vụ và phân bổ shard

```http
GET /_cluster/pending_tasks
GET /_cat/shards?v&h=index,shard,prirep,state,node
```

`_cluster/pending_tasks` hữu ích khi thao tác tạo index, cập nhật mapping hoặc phân bổ shard chậm vì các tác vụ cluster state đang chờ xử lý. `_cat/shards` giúp xác định primary/replica đang nằm ở đâu, nhưng bản thân nó không giải thích trực tiếp việc bầu master.

Ví dụ mẫu khi kiểm tra:

| Dấu hiệu | Điều có thể suy luận | Bước tiếp theo |
|---|---|---|
| Có một elected master và quorum đủ | Cluster có đầu mối điều phối hợp lệ | Xem cluster health, shard và các thao tác đang đợi |
| Không tìm thấy master | Discovery, election hoặc quorum có vấn đề | Đọc log các master-eligible node, kiểm tra voting config và mạng transport |
| Có master nhưng cluster `yellow` | Primary đang có mặt, một số replica chưa gán | Xem allocation và điều kiện phân bổ replica |
| Cluster `red` | Ít nhất một primary shard chưa được gán | Kiểm tra shard, allocation và dữ liệu khả dụng |
| Nhiều pending tasks | Các cập nhật cluster state đang chờ xử lý | Xác định loại task, kích thước metadata và tải master |

## 9. Chẩn đoán cluster không hình thành hoặc node không thể join

Khi một node mới không thấy cluster, không nên vội chỉnh các giá trị liên quan quorum. Hãy phân loại sự cố theo từng điều kiện:

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh |
|---|---|---|
| `master not discovered yet` | Không tìm đủ peer/voter, cấu hình bootstrap thiếu hoặc mạng bị chia cắt | Kiểm tra `discovery.seed_hosts`, số voter đang sống và log election |
| Không kết nối được `host:9300` | Sai DNS, sai transport port, firewall/NAT, publish address không tới được | Kiểm tra kết nối trực tiếp và cấu hình network/transport của node |
| Tên node không khớp khi bootstrap | `cluster.initial_master_nodes` khác `node.name`, ví dụ dùng FQDN lẫn tên ngắn | So sánh chính xác tên trong YAML và log khởi tạo |
| Kết nối transport bị từ chối | Cấu hình TLS/certificate/ủy quyền giữa các node không tương thích | Kiểm tra log handshake, CA, SAN, chứng chỉ và thiết lập bảo mật |
| Cùng `cluster.name` nhưng không join | Có thể là hai cluster với `cluster_uuid` khác nhau hoặc khác điều kiện gia nhập | So sánh `GET /` trên từng endpoint và metadata lưu trên node |
| Node chưa từng vào cluster nhưng đang cấu hình theo kiểu restart | Thiếu cấu hình bootstrap hợp lệ cho cluster mới hoàn toàn | Phân biệt rõ lần khởi tạo đầu tiên và việc join cluster đã tồn tại |
| Mất master sau thay đổi nhiều node | Không còn quorum hoặc voting configuration chưa cập nhật xong | Kiểm tra danh sách voter trước/sau thao tác, khôi phục đủ node để có quorum |
| Cluster vẫn có master nhưng tạo index rất chậm | Master quá tải, cluster state lớn hoặc backlog | Xem `/_cluster/pending_tasks`, tài nguyên master và tốc độ publication |

### Quy trình điều tra ngắn

1. Đọc log startup/election của **từng master-eligible node**, ghi rõ thời điểm và tên node.
2. Kiểm tra `cluster.name`, `node.name`, roles và tính tương thích phiên bản.
3. Kiểm tra `discovery.seed_hosts` trỏ tới **transport endpoint** đúng và có thể kết nối hai chiều; không nhầm với HTTP port `9200`.
4. Xác định cluster đang **bootstrap lần đầu** hay **khởi động lại/gia nhập**; chỉ trường hợp đầu mới có `cluster.initial_master_nodes`.
5. Nếu là cluster đã có dữ liệu, kiểm tra **cluster UUID** và trạng thái metadata trên đĩa; giữ nguyên dữ liệu khi chưa xác định được nguyên nhân.
6. Xác định voting configuration và số voter thực sự còn có thể giao tiếp; kiểm tra có quorum hay chưa.
7. Khi đã có master, dùng cluster health, shard allocation và pending tasks để xử lý các vấn đề dữ liệu/metadata còn lại.

Các thông báo lỗi điều phối liên quan đến cấu hình và giao tiếp trên **transport layer**, còn lỗi gửi Query DSL qua HTTP có thể do quyền, mapping hoặc shard. Cần chẩn đoán đúng tầng trước khi sửa.

## 10. Những nhầm lẫn cần tránh

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Node được đặt role `master` là master hiện tại.” | Role `master` chỉ có nghĩa **master-eligible**; cluster bầu **một elected master**. |
| “Cluster có 10 node nên quorum là 6.” | Quorum tính từ **voting configuration**, không phải mọi data/ingest node. |
| “Voting-only node không tham gia cluster state.” | Nó không được bầu làm master nhưng vẫn bỏ phiếu và tham gia các bước publication cần quorum. |
| “Có replica là đủ để bầu master.” | Replica của shard liên quan dữ liệu, không phải phiếu điều phối. |
| “`discovery.seed_hosts` là danh sách master được bầu ban đầu.” | Đó là danh sách **địa chỉ peer để discovery**; bootstrap lần đầu dùng `cluster.initial_master_nodes`. |
| “`cluster.initial_master_nodes` phải giữ mãi để restart.” | Phải **gỡ sau lần bootstrap đầu tiên** và không dùng lại cho cluster đã hình thành. |
| “Cùng `cluster.name` thì hai cluster tự gộp.” | Mỗi cluster đã hình thành có **cluster UUID** riêng, không thể hợp nhất an toàn chỉ bằng đổi cấu hình tên. |
| “Mọi truy vấn search đều phải qua elected master.” | Tìm kiếm thường được điều phối trực tiếp giữa node nhận request và các shard; master lo metadata toàn cục. |
| “`green` chứng minh master không thể bị mất.” | `green` nói về shard allocation tại thời điểm đo; độ bền của quorum và tính sẵn sàng còn phụ thuộc kiến trúc node. |

## 11. Bài tập tự kiểm tra

**Bài 1.** Cluster có ba node master-eligible `A`, `B`, `C`, đang cùng nằm trong voting configuration. Khi `A` bị ngắt kết nối, `B` và `C` có thể bầu master mới không?

**Gợi ý đáp án:** Có. Quorum là 2/3; `B+C` đủ đa số. Cần giả sử B/C có quyền ứng cử (không phải cả hai đều voting-only) và có thể giao tiếp với nhau.

**Bài 2.** Cluster có một master-eligible node và năm data-only node. Nếu master-eligible node bị dừng, năm data node có thể tự bầu master không?

**Gợi ý đáp án:** Không. Data-only node không tham gia voting configuration; cluster phải có master-eligible node đáp ứng điều kiện điều phối.

**Bài 3.** So sánh hai cấu hình:

```yaml
discovery.seed_hosts: ["master-a:9300", "master-b:9300", "master-c:9300"]
cluster.initial_master_nodes: ["master-a", "master-b", "master-c"]
```

**Gợi ý đáp án:** Dòng thứ nhất là danh sách **địa chỉ tìm peer**; dòng thứ hai là **tên node xác định biểu quyết bootstrap lần đầu**. Sau khi cluster đã thành công, giữ discovery nhưng gỡ initial master nodes.

**Bài 4.** Trong một cluster đã hình thành, `GET /` từ hai endpoint trả cùng `cluster_name` nhưng `cluster_uuid` khác nhau. Đây có phải hai node của cùng một cluster?

**Gợi ý đáp án:** Không. Đó là dấu hiệu của **hai cluster riêng**, cần kiểm tra cách bootstrap và kết nối; không ép gộp bằng cách xóa metadata.

**Bài 5.** Tình huống `_cluster/health` báo `yellow` nhưng `_cat/master` vẫn có master. Đây là lỗi election hay phân bổ shard?

**Gợi ý đáp án:** Trước hết là vấn đề **replica shard chưa được gán**. Cluster vẫn có elected master, nên cần kiểm tra phân bổ shard và node chứa dữ liệu.

**Bài 6.** Vì sao nhiều cập nhật mapping trên hàng nghìn index có thể làm thời gian tạo index và cập nhật cluster settings tăng?

**Gợi ý đáp án:** Các thao tác đó thay đổi metadata trong cluster state, cần master xử lý và công bố tới node khác. State lớn và hàng đợi cập nhật dài làm tăng độ trễ phối hợp.

## 12. Tài liệu tham khảo

- [Elastic Docs — Discovery and cluster formation](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation): tổng quan discovery, quorum, election và cluster state.
- [Elastic Docs — Cluster state](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/cluster-state-overview): nội dung cluster state và quá trình publication/commit.
- [Elastic Docs — Voting configurations](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-voting): quorum và cấu hình node tham gia bỏ phiếu.
- [Elastic Docs — Bootstrapping a cluster](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-bootstrap-cluster): nguyên tắc `cluster.initial_master_nodes` chỉ dùng lần đầu.
- [Elastic Docs — Node roles](https://www.elastic.co/docs/deploy-manage/distributed-architecture/clusters-nodes-shards/node-roles): master-eligible, dedicated master và voting-only.
- [Elastic Docs — Discovery and cluster formation settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/discovery-cluster-formation-settings): tham số discovery và bootstrap.
- [Elastic API — Get the cluster state](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-state): API đọc state và các giới hạn khi sử dụng cho monitoring.

Hiểu **cluster state** giúp giải thích vì sao thay mapping, tạo index hay phân bổ shard cần sự đồng thuận. Hiểu **master election và quorum** giúp thiết kế cluster chịu lỗi mà không rơi vào quyết định mâu thuẫn. Nắm rõ sự khác nhau giữa **discovery**, **bootstrap lần đầu** và **rejoin cluster** là cơ sở để triển khai, mở rộng và khôi phục Elasticsearch an toàn.
