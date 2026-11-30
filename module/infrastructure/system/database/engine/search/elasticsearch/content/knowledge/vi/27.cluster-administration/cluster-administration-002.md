# Quorum, voting configuration và an toàn khi thay đổi master node

Elasticsearch cần một master node được bầu để điều phối trạng thái chung của cluster. Master quản lý các thay đổi như tạo index, cập nhật mapping và settings, phân bổ shard, ghi nhận node tham gia hoặc rời cluster. Nếu các node master-eligible không thống nhất được ai có quyền làm master, cluster có thể mất khả năng bầu master mới hoặc công bố cluster state mới.

Elasticsearch giải quyết vấn đề này bằng cơ chế quorum và voting configuration. Khi vận hành, quản trị viên cần hiểu node nào có quyền bỏ phiếu, số phiếu tối thiểu để duy trì quorum, cách cluster thay đổi tập node bỏ phiếu và quy trình loại bỏ hoặc thay thế master-eligible node an toàn. Đây là các bước quan trọng khi bảo trì, mở rộng, thu hẹp hoặc xử lý sự cố cluster.

## 1. Master node và master-eligible node

Elasticsearch phân biệt node đang giữ vai trò master với node có khả năng được bầu làm master:

- **Master node:** master-eligible node hiện được bầu làm master. Nó điều phối cluster state và các hoạt động quản trị toàn cluster.
- **Master-eligible node:** node có role `master`, có thể tham gia bầu cử và có thể trở thành master nếu được bầu.
- **Voting-only node:** node tham gia bỏ phiếu trong cluster coordination nhưng không được bầu làm master. Role này phải đi cùng role `master`.
- **Data node:** node lưu shard và xử lý truy vấn/ghi dữ liệu. Data node không tự động có quyền bỏ phiếu nếu không có role master.

Trong một cluster lớn, thường nên dùng các master-eligible node chuyên dụng, tách trách nhiệm điều phối khỏi tải tìm kiếm và ingest. Điều này giúp master ít bị ảnh hưởng bởi truy vấn nặng, indexing hoặc garbage collection do tải dữ liệu.

Ví dụ cấu hình một master-eligible node chuyên dụng:

```yaml
cluster.name: production-search
node.name: es-master-01
node.roles: [ master ]
network.host: 10.0.1.11
discovery.seed_hosts:
  - 10.0.1.11:9300
  - 10.0.2.11:9300
  - 10.0.3.11:9300
```

Một voting-only node có thể được cấu hình như sau:

```yaml
cluster.name: production-search
node.name: es-voter-01
node.roles: [ master, voting_only ]
network.host: 10.0.4.11
discovery.seed_hosts:
  - 10.0.1.11:9300
  - 10.0.2.11:9300
  - 10.0.3.11:9300
```

Voting-only node có thể giúp bổ sung phiếu bầu mà không nhận vai trò master hoặc lưu dữ liệu. Nó vẫn cần kết nối ổn định, tài nguyên phù hợp và được đặt trong fault domain hợp lý. Không nên thêm voting-only node chỉ để tăng số lượng node mà không có kế hoạch về quorum và topology.

Có thể kiểm tra tên node, địa chỉ, role và node đang là master bằng:

```http
GET _cat/nodes?v&h=name,ip,node.role,master
```

Role `master` trong kết quả cho biết node có khả năng làm master; cột `master` đánh dấu node hiện tại đang giữ vai trò master. Không nhầm hai thông tin này với nhau.

## 2. Quorum bảo vệ cluster khỏi split brain

Các master-eligible node duy trì một voting configuration (cấu hình bỏ phiếu). Cấu hình này chứa danh tính các node có quyền bỏ phiếu cho những quyết định cluster coordination. Khi bầu master hoặc công bố cluster state mới, cluster cần đủ phiếu chấp thuận theo quorum.

Với voting configuration có (N) phiếu, quorum là đa số:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Ví dụ:

| Số phiếu trong voting configuration | Quorum cần có | Số phiếu có thể mất mà vẫn còn quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

Với ba phiếu, cluster cần ít nhất hai phiếu để đạt quorum. Nếu một node mất kết nối, hai node còn lại vẫn có thể thống nhất và duy trì cluster. Nếu chỉ còn một phiếu, cluster không có đa số để bầu master mới hoặc chấp thuận cluster state mới.

Quorum ngăn hai phân vùng mạng cùng tự nhận là cluster hợp lệ và cùng công bố các thay đổi trạng thái xung đột. Chỉ phân vùng có thể đạt đa số trong voting configuration mới có thể tiếp tục cluster coordination. Cơ chế này là nền tảng bảo vệ khỏi split brain.

Điểm cần nhớ là quorum được tính trên **voting configuration**, không phải tổng số node đang hiển thị trong `_cat/nodes`. Node chỉ có role data hoặc ingest không đóng góp phiếu. Voting-only node có phiếu, còn master-eligible node thông thường vừa có phiếu vừa có khả năng trở thành master.

### Vì sao thường dùng ba master-eligible node?

Ba node bỏ phiếu phân bố trên ba máy hoặc ba fault domain cho phép cluster chịu được một node không khả dụng mà vẫn có đa số. Nếu đặt cả ba node trên cùng một máy chủ vật lý, một sự cố máy chủ có thể làm mất toàn bộ phiếu; nếu đặt cả ba trong cùng một vùng lỗi, mất vùng đó cũng có thể khiến cluster mất quorum.

Vì vậy, trong môi trường production, cấu hình phổ biến là ba master-eligible node chuyên dụng, phân bố trên các máy chủ và zone/rack độc lập. Khi dùng năm phiếu, cluster cần ba phiếu và có thể chịu mất hai phiếu, nhưng cần cân nhắc thêm chi phí vận hành và độ phức tạp. Số lượng lớn hơn không mặc nhiên làm cluster tốt hơn.

Nếu một cluster ba node bị thu hẹp còn hai node, cả hai phải hoạt động mới có quorum. Cluster có thể vẫn chạy khi đủ hai node, nhưng không còn khả năng chịu thêm một node lỗi. Vì thế, khi thay master node, nên thêm node thay thế và xác nhận nó đã tham gia voting configuration trước khi loại node cũ.

## 3. Voting configuration được quản lý như thế nào?

Elasticsearch sử dụng cơ chế dynamic voting configuration. Cluster coordination tự điều chỉnh tập node bỏ phiếu khi master-eligible node tham gia hoặc rời cluster theo các quy tắc an toàn. Quản trị viên không cần tự đặt một con số quorum cố định cho mỗi lần thay đổi node.

Cluster state lưu thông tin coordination, bao gồm:

- `last_committed_config`: voting configuration đã được commit.
- `last_accepted_config`: voting configuration mới nhất mà node đã chấp nhận.
- `voting_config_exclusions`: các node được loại trừ khỏi voting configuration trong quá trình bảo trì có chủ đích.

Có thể xem trạng thái này bằng API cluster state:

```http
GET _cluster/state?filter_path=metadata.cluster_coordination
```

Ví dụ rút gọn:

```json
{
  "metadata": {
    "cluster_coordination": {
      "term": 12,
      "last_committed_config": [
        "node-id-master-01",
        "node-id-master-02",
        "node-id-master-03"
      ],
      "last_accepted_config": [
        "node-id-master-01",
        "node-id-master-02",
        "node-id-master-03"
      ],
      "voting_config_exclusions": []
    }
  }
}
```

Các ID trong ví dụ là giả định. Khi xem cấu hình thực tế, so sánh node ID trong voting configuration với node ID từ API Nodes để biết chính xác node nào đang có phiếu. Không suy ra voting configuration chỉ từ số node đang online.

Trong giai đoạn thay đổi cấu hình, Elasticsearch phải bảo đảm các quyết định được commit an toàn qua cấu hình cũ và cấu hình mới. Do đó, không nên dừng nhiều master-eligible node cùng lúc hoặc tính toán quorum chỉ dựa trên một danh sách node đã lỗi thời.

## 4. Phân biệt discovery với voting configuration

Hai cấu hình thường bị nhầm lẫn là `discovery.seed_hosts` và `cluster.initial_master_nodes`.

| Cấu hình | Mục đích | Khi sử dụng |
|---|---|---|
| `discovery.seed_hosts` | Cung cấp địa chỉ node để một node tìm các node khác khi discovery | Dùng trong cấu hình cluster để các node tìm thấy nhau khi khởi động hoặc tham gia |
| `cluster.initial_master_nodes` | Xác định các master-eligible node được dùng để bootstrap một cluster mới lần đầu | Chỉ dùng trong lần hình thành cluster ban đầu |
| Voting configuration | Xác định node ID có quyền bỏ phiếu trong cluster coordination | Được Elasticsearch quản lý động sau khi cluster đã bootstrap |

Ví dụ cấu hình bootstrap ban đầu:

```yaml
cluster.name: production-search
node.name: es-master-01
node.roles: [ master ]
discovery.seed_hosts:
  - es-master-01.internal:9300
  - es-master-02.internal:9300
  - es-master-03.internal:9300
cluster.initial_master_nodes:
  - es-master-01
  - es-master-02
  - es-master-03
```

Các node được liệt kê trong `cluster.initial_master_nodes` phải là tên node chính xác và danh sách phải nhất quán trên các node tham gia bootstrap. Khi cluster đã hình thành, bỏ setting này khỏi cấu hình triển khai. Không đặt lại `cluster.initial_master_nodes` khi restart cluster hiện có hoặc khi thêm node mới vào cluster hiện tại.

Một node mới gia nhập cluster đã tồn tại cần dùng đúng `cluster.name`, cấu hình mạng/discovery phù hợp và kết nối transport bảo mật; nó không cần bootstrap cluster mới. Nếu đặt sai `cluster.initial_master_nodes` khi khởi động với data path cũ hoặc trong môi trường đã có cluster, có thể dẫn đến nỗ lực hình thành cluster khác và làm phức tạp quá trình khôi phục.

Từ Elasticsearch 7 trở đi, không cấu hình `discovery.zen.minimum_master_nodes` theo hướng dẫn cũ. Cơ chế voting configuration và quorum động đã thay thế cách quản trị số node tối thiểu kiểu cũ. Hãy dùng tài liệu đúng phiên bản đang chạy khi nâng cấp cấu hình discovery hoặc cluster coordination.

## 5. Loại bỏ master-eligible node an toàn bằng voting exclusions

Khi cần tắt hoặc gỡ một master-eligible node, không nên dừng node ngay lập tức rồi hy vọng cluster tự điều chỉnh voting configuration. Hãy dùng Voting Configuration Exclusions API để yêu cầu cluster loại node đó khỏi cấu hình bỏ phiếu trước khi tắt.

Quy trình này áp dụng cho master-eligible node thông thường và voting-only node. Nó giúp cluster cập nhật voting configuration theo một trình tự có kiểm soát.

### Bước 1: Kiểm tra trạng thái cluster

Kiểm tra health, các node, role và voting configuration hiện tại:

```http
GET _cluster/health?pretty
GET _cat/nodes?v&h=name,ip,node.role,master
GET _cluster/state?filter_path=metadata.cluster_coordination
```

Nên thực hiện khi cluster ổn định, không có master election đang diễn ra và các shard ở trạng thái mong muốn. Nếu cluster đang mất quorum hoặc có master instability, dừng kế hoạch bảo trì và xử lý tình trạng coordination trước.

Xác định đúng tên node hoặc node ID cần loại bỏ. Tên node phải khớp với giá trị Elasticsearch đang báo; nếu có tên trùng hoặc tên dễ thay đổi, dùng node ID để tránh nhầm lẫn.

### Bước 2: Tạo voting configuration exclusion

Ví dụ loại node `es-master-03` khỏi voting configuration:

```http
POST _cluster/voting_config_exclusions?node_names=es-master-03&timeout=1m
```

API sẽ yêu cầu cluster cập nhật voting configuration để không còn tính phiếu của node bị loại trừ. Chờ request hoàn tất và kiểm tra lại cluster state:

```http
GET _cluster/state?filter_path=metadata.cluster_coordination
```

Chỉ tiếp tục khi cấu hình đã được cập nhật và node cần loại bỏ không còn trong `last_committed_config`. Nếu request timeout hoặc trả lỗi, không dừng node theo kế hoạch; trước hết kiểm tra trạng thái coordination và xác định việc loại trừ đã được commit hay chưa.

### Bước 3: Dừng node

Sau khi voting configuration đã được cập nhật an toàn, dừng Elasticsearch trên node được loại bỏ bằng quy trình quản lý dịch vụ hoặc orchestration của môi trường. Không xóa data path của node trong bước này nếu chưa có kế hoạch tái sử dụng hoặc loại bỏ dữ liệu riêng.

Theo dõi cluster:

```http
GET _cluster/health?wait_for_status=yellow&timeout=5m
GET _cat/nodes?v&h=name,ip,node.role,master
```

Nếu đây là cluster ba node và bạn chỉ loại bỏ một node mà chưa bổ sung node thay thế, hai phiếu còn lại sẽ cần cả hai để duy trì quorum. Cluster lúc này không còn khả năng chịu thêm một node voting bị mất.

### Bước 4: Xóa voting exclusion

Khi node đã rời cluster và việc loại bỏ hoàn tất, xóa exclusion:

```http
DELETE _cluster/voting_config_exclusions?wait_for_removal=true&timeout=1m
```

`wait_for_removal=true` yêu cầu API chờ node được loại bỏ rời cluster trước khi xóa danh sách exclusion. Kiểm tra lại cluster state để xác nhận danh sách exclusions rỗng và voting configuration phản ánh đúng tập node hiện tại.

Không để lại exclusions cũ sau khi hoàn thành bảo trì. Exclusion còn tồn tại có thể ảnh hưởng đến các lần điều chỉnh voting configuration tiếp theo.

## 6. Thay thế master node mà vẫn duy trì quorum

Thay node theo kiểu add-before-remove giúp giữ đủ số phiếu và giảm thời gian cluster mất khả năng chịu lỗi. Ví dụ cluster có ba master-eligible node `es-master-01`, `es-master-02`, `es-master-03` và cần thay `es-master-03`.

Quy trình khuyến nghị:

1. **Chuẩn bị node mới:** cấp máy chủ và storage phù hợp, cấu hình cùng `cluster.name`, role `master`, discovery seed hosts, TLS và xác thực transport. Không cấu hình `cluster.initial_master_nodes` trên node gia nhập cluster hiện tại.
2. **Cho node mới gia nhập:** khởi động node và kiểm tra `_cat/nodes`. Xác nhận node xuất hiện với role master-eligible, không có lỗi join hoặc cluster UUID mismatch.
3. **Chờ voting configuration cập nhật:** xem `last_committed_config` và xác nhận node mới đã được đưa vào voting configuration. Chỉ thấy node trong `_cat/nodes` chưa đủ để kết luận node đã có phiếu.
4. **Loại node cũ bằng voting exclusion:** gọi `POST _cluster/voting_config_exclusions` cho node cũ, chờ cấu hình commit rồi mới dừng node cũ.
5. **Xóa exclusion và xác minh:** sau khi node cũ rời cluster, gọi DELETE API và kiểm tra lại quorum, health, master hiện tại cùng voting configuration.

Trong quá trình thay thế, không dừng thêm master-eligible node khác. Nếu node mới chưa tham gia voting configuration, hãy giữ node cũ hoạt động và xử lý lỗi join trước.

## 7. Rolling restart và thay đổi role

Một rolling restart là việc khởi động lại lần lượt từng node để áp dụng bản vá hệ điều hành, cấu hình hoặc phiên bản Elasticsearch. Với master-eligible node, thứ tự và số node dừng đồng thời có ý nghĩa trực tiếp đối với quorum.

Nguyên tắc vận hành:

- Kiểm tra cluster health và voting configuration trước mỗi lượt.
- Chỉ restart một master-eligible node tại một thời điểm, chờ node quay lại, join cluster và cluster coordination ổn định rồi mới tiếp tục.
- Không restart đồng thời đa số node trong voting configuration.
- Với ba phiếu, chỉ một node có thể unavailable mà vẫn còn quorum; trong lúc node đó đang restart, không tiếp tục restart một master-eligible node thứ hai.
- Nếu thay đổi `node.roles`, coi đây là thay đổi cấu hình cần restart. Lập kế hoạch để cluster vẫn duy trì đủ quorum trong suốt quá trình chuyển role.

Nếu cần chuyển một node từ data role sang master role hoặc ngược lại, cần đánh giá cả shard allocation, storage và tải. Thay đổi role không làm node lập tức xuất hiện trong voting configuration; hãy xác nhận trạng thái sau khi node khởi động lại và gia nhập cluster.

## 8. Mất quorum và các dấu hiệu thường gặp

Khi cluster không còn đa số phiếu của voting configuration, nó không thể bầu master mới hoặc commit cluster state. Tình trạng này thường đi kèm lỗi discovery/coordination, master election lặp lại hoặc request quản trị thất bại.

Một số dấu hiệu:

- Log có thông báo không tìm được master đủ điều kiện hoặc không đạt quorum.
- API trả về lỗi như `master_not_discovered_exception`.
- Node liên tục tham gia election nhưng không có master ổn định.
- Các thao tác cần cập nhật cluster state như tạo index, cập nhật settings hoặc thay đổi allocation không thể hoàn tất.

Khi gặp tình trạng này:

1. Kiểm tra mạng transport giữa các master-eligible node, DNS, firewall, TLS và độ trễ mạng.
2. Xác định node nào đang chạy, node nào mất kết nối và voting configuration đã commit gần nhất.
3. Kiểm tra log của các master-eligible node để tìm nguyên nhân election thất bại, node restart hoặc lỗi disk/resource.
4. Khôi phục kết nối hoặc khởi động lại đúng các node cần thiết để lấy lại đa số phiếu của voting configuration hiện tại.
5. Không tự ý xóa data path, thay cluster UUID, bootstrap cluster mới hoặc chỉnh `cluster.initial_master_nodes` để ép bầu master trong cluster đã tồn tại.

Nếu nhiều node mất đồng thời và không thể khôi phục quorum, cần làm theo quy trình disaster recovery chính thức cho đúng phiên bản Elasticsearch và giữ nguyên data path/cluster metadata để chuyên gia có thể đánh giá. Không dùng thao tác bootstrap cluster mới như một cách sửa lỗi thông thường vì có thể tạo cluster khác và làm mất liên kết với dữ liệu hiện tại.

## 9. Các lỗi cấu hình và thao tác thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Dừng nhiều master-eligible node cùng lúc | Voting configuration có thể mất đa số | Thực hiện tuần tự, chờ cluster ổn định sau mỗi node |
| Đếm mọi node trong `_cat/nodes` như một phiếu | Đánh giá sai quorum | Chỉ xét node ID trong voting configuration; kiểm tra role và voting-only |
| Dùng `cluster.initial_master_nodes` khi restart cluster cũ | Có thể khởi tạo nhầm một cluster mới hoặc gây rối quá trình recovery | Chỉ dùng lúc bootstrap lần đầu, sau đó bỏ khỏi cấu hình |
| Dùng `discovery.seed_hosts` như danh sách quorum | Nhầm địa chỉ khám phá với danh sách node có quyền bỏ phiếu | Theo dõi voting configuration trong cluster state |
| Tắt node master-eligible trước khi tạo exclusion | Cluster phải tự điều chỉnh trong lúc node rời đi, có thể làm giảm khả năng đạt quorum | Tạo voting exclusion, chờ commit rồi mới dừng node |
| Để exclusion tồn tại sau bảo trì | Cấu hình bỏ phiếu có thể bị giới hạn ngoài dự kiến | Xóa exclusions và xác minh danh sách rỗng |
| Thêm node mới nhưng chưa kiểm tra voting configuration | Tưởng đã có thêm phiếu dù node chưa được commit vào cấu hình | Kiểm tra `last_committed_config` trước khi loại node cũ |
| Cấu hình `minimum_master_nodes` theo hướng dẫn cũ | Dùng setting không còn phù hợp với cơ chế hiện đại | Dùng dynamic voting configuration của Elasticsearch 7+ |

## 10. Checklist thay đổi master node trong production

- [ ] Xác định node cần thay đổi và node ID/role chính xác.
- [ ] Kiểm tra cluster health, master hiện tại và `last_committed_config`.
- [ ] Tính quorum theo voting configuration thực tế, không theo tổng số node.
- [ ] Xác nhận không có bảo trì master-eligible node khác đang diễn ra.
- [ ] Nếu thay thế, đưa node mới vào cluster trước và xác nhận node đã có phiếu trong committed configuration.
- [ ] Tạo voting exclusion cho node cũ và chờ cấu hình mới được commit.
- [ ] Chỉ dừng node cũ sau khi xác nhận nó đã rời `last_committed_config`.
- [ ] Xóa voting exclusions sau khi node đã rời cluster.
- [ ] Kiểm tra lại cluster health, master hiện tại, voting configuration và khả năng chịu lỗi còn lại.
- [ ] Ghi nhận số phiếu, fault domain và kế hoạch phục hồi để phục vụ lần bảo trì tiếp theo.

Quorum và voting configuration quyết định cluster có thể tiếp tục điều phối khi node gặp sự cố hay không. Hãy luôn dựa vào voting configuration đã commit, dùng voting exclusions khi chủ động loại bỏ master-eligible node và ưu tiên thêm node thay thế trước khi gỡ node cũ. Quy trình này giúp cluster duy trì được đa số phiếu và tránh các thao tác bootstrap hoặc recovery sai trong lúc bảo trì.
