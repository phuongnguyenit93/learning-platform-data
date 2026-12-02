# Bộ nhớ đệm phân tán và tính nhất quán dữ liệu

Một cụm Keycloak có nhiều instance cùng phục vụ đăng nhập, cấp token và quản trị danh tính. Cache giúp giảm truy cập database và giữ trạng thái cần thiết cho các luồng nhiều bước. Tuy nhiên, nhiều bản sao dữ liệu cũng đặt ra câu hỏi: khi một node thay đổi người dùng, quyền hoặc phiên, các node khác biết sự thay đổi bằng cách nào và khi nào?

Trong chương **HA và hiệu năng**, bài này giải thích các loại cache của Keycloak, cơ chế invalidation, phân phối dữ liệu và những giới hạn cần hiểu khi đánh giá tính nhất quán. Trọng tâm là vận hành nền tảng danh tính tập trung nói chung, không đi vào lập trình Java hay Spring.

## 1. Mục tiêu học tập và phạm vi

Sau bài học, người học có thể:

- Phân biệt dữ liệu bền vững, dữ liệu cache và trạng thái luồng tạm thời.
- Giải thích local, replicated và distributed cache trong cụm Keycloak.
- Mô tả cách các node loại dữ liệu cũ sau một cập nhật.
- Phân biệt cache hit, eviction, expiration và invalidation.
- Đánh giá ảnh hưởng của owner, topology, mất node và network partition.
- Kiểm chứng sự nhất quán bằng các luồng danh tính thực tế.

Bài dùng mô hình single-cluster với embedded Infinispan làm ví dụ chính. Persistent sessions, stateless deployment, external cache và multi-cluster có thể làm thay đổi vị trí lưu trạng thái. Cần xác nhận phiên bản, feature và kiến trúc thực tế trước khi áp dụng nhận định về một cache cụ thể.

Không nên dùng sơ đồ cache của một phiên bản cũ để kết luận mọi session hiện nay chỉ tồn tại trong RAM. Các chế độ và mặc định đã thay đổi qua nhiều dòng phiên bản.

## 2. Nguồn dữ liệu và cache có vai trò khác nhau

Xét ba nhóm:

| Nhóm | Ví dụ | Câu hỏi quan trọng |
|---|---|---|
| Dữ liệu bền vững | Realm, client, user, role và dữ liệu được lưu vào database | Có thể phục hồi từ database theo trạng thái đã lưu không? |
| Bản cache của dữ liệu bền vững | Entity hoặc session được giữ trong bộ nhớ để đọc nhanh | Khi mất bản cache có thể nạp lại từ nguồn không? |
| Trạng thái luồng tạm thời | Authentication session trong mô hình embedded tương ứng | Nếu mất mọi bản sao, người dùng có phải bắt đầu lại luồng không? |

Một cache của dữ liệu bền vững bị mất thường gây cache miss và tải lại. Một vùng lưu trạng thái tạm không có nguồn dự phòng tương đương có thể gây mất tiến trình đang thực hiện. Cùng nằm trong bộ nhớ không có nghĩa cùng mức ảnh hưởng khi bị xóa.

```text
Database dùng chung
    ├─ dữ liệu bền vững của realm / user / client / quyền
    └─ session khi chế độ persistent tương ứng được dùng

Cụm Keycloak
    ├─ local entity caches trên từng node
    ├─ kênh thông báo invalidation
    └─ distributed caches cho dữ liệu theo chế độ cấu hình
```

Cache không thay cho backup database. Số bản sao trong RAM cũng không tự tạo lịch sử phục hồi khi dữ liệu bị xóa nhầm hoặc ghi sai hợp lệ trên toàn hệ thống.

## 3. Local, replicated và distributed cache

Keycloak sử dụng Infinispan cho cơ chế cache phân tán trong mô hình embedded. Các nhóm thường gặp gồm local cache cho realm/user/authorization, replicated cache `work` để truyền invalidation và distributed cache cho các trạng thái tương ứng. [Keycloak — Configuring distributed caches](https://www.keycloak.org/server/caching).

| Loại | Cách hiểu | Đánh đổi chính |
|---|---|---|
| Local | Mỗi node giữ tập entry của riêng nó | Đọc cục bộ nhanh; cần cách nhận biết dữ liệu nguồn đã đổi |
| Replicated | Entry của vùng đó được đưa tới các thành viên theo cơ chế cache | Nhiều node có dữ liệu; chi phí truyền phụ thuộc số node và write |
| Distributed | Entry được phân công cho một tập owner trong cluster | Chia bộ nhớ; có thể cần truy cập node khác |

Tên “distributed cache” không có nghĩa mọi node đều giữ toàn bộ entry. Tên “local cache” cũng không có nghĩa dữ liệu local được phép cũ mãi: Keycloak cần cơ chế invalidation để các node không tiếp tục tin bản cũ sau cập nhật.

### Nhóm cache cần nhận diện

| Nhóm | Vai trò khái quát |
|---|---|
| `realms`, `users`, `authorization` | Giảm đọc lại dữ liệu entity và quan hệ liên quan |
| `keys` và các cache xác minh liên quan | Giữ dữ liệu như public key bên ngoài theo chính sách tương ứng |
| `work` | Truyền thông báo invalidation ngắn hạn giữa node |
| `authenticationSessions` | Trạng thái xác thực đang tiến hành trong mô hình dùng cache này |
| `sessions`, `clientSessions`, các cache offline session | Cache hoặc nơi giữ session theo feature và phiên bản |
| `actionTokens`, dữ liệu login failure | Vai trò và nơi lưu cần đối chiếu chế độ/phiên bản |

Không coi danh sách này là hợp đồng cố định của mọi deployment. Một số dữ liệu được chuyển sang database trong các chế độ hoặc phiên bản mới; cần kiểm kê cache thực tế đang được tạo và nguồn phục hồi của từng nhóm.

## 4. Local cache nhất quán nhờ invalidation

Giả sử A và B cùng cache cấu hình một client. Khi cập nhật qua đường quản trị được hỗ trợ, Keycloak cần thông báo cho các node liên quan để loại dữ liệu không còn đúng.

Luồng logic minh họa:

```text
1. Node A xử lý thay đổi cấu hình client.
2. Thay đổi được lưu qua cơ chế transaction của Keycloak/database.
3. Cơ chế invalidation báo cho các node dữ liệu liên quan đã đổi.
4. Node B loại bản cache không còn hợp lệ.
5. Lần đọc tiếp theo nạp dữ liệu phù hợp từ nguồn.
```

Đây là mô tả logic, không phải cam kết rằng năm bước là một thao tác nguyên tử trên mọi lớp. Trong single-cluster, Keycloak mô tả `work` là replicated cache truyền invalidation message; nó không phải nơi lưu lâu dài toàn bộ dữ liệu client hoặc user. [Keycloak — Invalidation of local caches](https://www.keycloak.org/server/caching#_invalidation_of_local_caches).

### Invalidation khác replication dữ liệu entity

Một thông báo “entry này đã đổi” cho phép node loại bản cũ rồi đọc lại khi cần. Nó không nhất thiết chuyển toàn bộ entity mới vào local cache của tất cả node ngay lập tức.

Sau khi invalidation hoạt động đúng, lần request tiếp theo trên B có thể chậm hơn vì cache miss. Đây có thể là hành vi bình thường, không phải bằng chứng B không cùng cluster.

### Không sửa trực tiếp database như đường cập nhật thường xuyên

Một câu lệnh SQL đổi dữ liệu có thể bỏ qua validation, sự kiện và invalidation của Keycloak. Node khác có thể tiếp tục giữ entity cũ, làm hệ thống biểu hiện khác nhau theo node.

Thay đổi realm, client, user hoặc quyền nên dùng API/công cụ được hỗ trợ. Các thao tác database phục vụ migration hoặc phục hồi phải theo runbook chuyên biệt, có kiểm soát trạng thái các node và cache.

## 5. “Nhất quán” cần được mô tả theo dữ liệu và thao tác

Không nên chỉ nói toàn cụm “strongly consistent” hoặc “eventually consistent” mà không xác định lớp dữ liệu, đường đọc/ghi và điều kiện lỗi.

Các câu hỏi cụ thể hữu ích hơn:

- Sau khi đổi một role, node khác phát token mới dựa trên trạng thái nào?
- Sau logout, một refresh request trên node khác có hành vi gì?
- Khi mất owner của authentication session, bước xác thực tiếp theo có tiếp tục được không?
- Khi database không dùng được nhưng một số cache còn dữ liệu, thao tác nào bị từ chối?
- Khi invalidation bị chậm, hệ thống phát hiện và khôi phục thế nào?

### Một database không thay thế được giao tiếp cache

Hai node cùng kết nối một database nhưng không trao đổi invalidation đúng vẫn có thể đọc các bản cache khác nhau. Ngược lại, cluster view có đủ node không chứng minh mọi truy vấn database đang dùng nguồn dữ liệu có tính nhất quán phù hợp.

Nếu hạ tầng database có cơ chế replica hoặc failover, bảo đảm đọc/ghi của database cũng là một phần thiết kế. Không tự thêm đường đọc replica bất đồng bộ cho dữ liệu danh tính chỉ vì cache đã phân tán.

### Một thao tác thành công không kiểm chứng toàn bộ đường truyền

Admin API trả thành công trên A chứng minh thao tác đó đạt điều kiện của API ở thời điểm tương ứng. Muốn đánh giá trên toàn cụm, cần kiểm thử các đường đọc hoặc hành vi liên quan trên B/C và những trạng thái lỗi được thiết kế.

Không mặc định có một TTL chung để mọi dữ liệu “sẽ đúng sau vài giây”. Invalidation, expiration và persistence của từng cache có cơ chế riêng.

## 6. Persistent sessions và trạng thái đăng nhập đang tiến hành

Trong chế độ persistent sessions, user session và client session tương ứng được lưu trong database; các cache session có thể giữ dữ liệu để giảm lượt đọc. Mất entry cache có thể dẫn đến nạp lại thay vì tự động mất phiên. Tài liệu hiện hành cũng có chế độ không cache persistent sessions, với đánh đổi về bộ nhớ, mạng và tải database. [Keycloak — User session caching](https://www.keycloak.org/server/caching#_user_session_caching).

Điều này khác authentication session của một luồng đăng nhập chưa hoàn tất trong mô hình embedded. Người dùng đã có SSO session và người dùng đang ở giữa bước nhập OTP không nhất thiết chịu cùng tác động khi các node bị restart.

| Tình huống | Cần xác định |
|---|---|
| Mất một session cache entry | Có thể nạp lại từ persistent store không? |
| Mất node giữ authentication session | Còn owner/bản sao hợp lệ không? |
| Restart toàn bộ cluster | Dữ liệu nào nằm trong database và dữ liệu nào chỉ ở cache? |
| Đổi chế độ session/feature | Có migration hoặc thay đổi hành vi cần kiểm thử không? |

Các chế độ volatile session cũ có thể giữ session chỉ trong cache và có hành vi khác khi toàn cluster dừng. Không dùng nhận định của chế độ đó để kết luận về persistent sessions, hoặc ngược lại.

Với các chế độ stateless/multi-cluster mới, nhiều trạng thái có thể chuyển sang database. Cần đọc hướng dẫn kiến trúc và migration thay vì giả định thêm một cờ sẽ giữ nguyên mọi đặc tính tải và failover. [Keycloak — Upgrading and session storage changes](https://www.keycloak.org/docs/latest/upgrading/).

## 7. Owner, bản sao và failure domain

Một distributed cache phân công entry cho một hoặc nhiều owner. Owner tham gia giữ/phục vụ entry theo cơ chế cache; request đến một node không có entry cục bộ có thể cần trao đổi qua mạng.

Ví dụ khái niệm với một cache được thiết kế có hai owner:

```text
Entry A → node 1 và node 3
Entry B → node 2 và node 4
Entry C → node 1 và node 4
```

Hai owner ở đây chỉ để minh họa, không phải giá trị mặc định của mọi cache Keycloak. Đặc biệt, cache của dữ liệu đã bền vững có thể dùng cách phân phối khác cache giữ trạng thái tạm.

### Bản sao phải tách miền lỗi có ý nghĩa

Hai owner trên hai Pod cùng một máy chủ có thể cùng mất khi node vật lý lỗi. Để tăng khả năng chịu lỗi cần xét machine, rack, availability zone hoặc site theo mô hình được hỗ trợ.

Keycloak có hỗ trợ thông tin topology để giúp phân phối dữ liệu phù hợp với failure domain; scheduling như anti-affinity/topology spread cũng cần được tổ chức theo kiến trúc thực tế. [Keycloak — Topology-aware distribution](https://www.keycloak.org/server/caching#_topology_aware_data_distribution).

Tăng owner thường tăng chi phí bộ nhớ và cập nhật bản sao. Giảm owner có thể giảm chi phí nhưng thay đổi khả năng chịu mất bản sao của dữ liệu chỉ tồn tại trong cache. Không chỉnh owner theo một ví dụ cũ mà chưa xem cache đó có source bền vững hay không và cấu hình sửa đổi có được hỗ trợ hay không.

### Rebalance khi thay thành viên

Khi node vào hoặc rời cluster, dữ liệu có thể được chuyển sang owner mới. Quá trình đó tiêu thụ mạng, CPU và bộ nhớ; độ trễ có thể tăng tạm thời dù lưu lượng người dùng không đổi.

Scale liên tục hoặc restart nhiều node đồng thời có thể khiến cluster dành nhiều công sức cho membership và state transfer. Cần để cụm ổn định và đo được hành vi này trong kế hoạch rollout.

## 8. Sticky session tối ưu đường truy cập

Session affinity giúp đưa các request liên quan về node thuận lợi cho việc xử lý trạng thái, giảm truy cập remote owner và traffic giữa các node. Nó có thể hữu ích đặc biệt cho authentication session nhiều bước. [Keycloak — Sticky sessions](https://www.keycloak.org/server/reverseproxy#_enable_sticky_sessions).

Sticky session không phải cơ chế lưu bền và không thay replication. Khi node được chọn mất, load balancer phải chuyển request theo tình trạng backend; khả năng tiếp tục phụ thuộc dữ liệu còn tồn tại ở đâu.

Cũng không dùng affinity để che cluster đang tách thành nhiều nhóm không đồng bộ. Trong tình huống đó, một người dùng có thể thấy mọi thứ ổn chỉ vì liên tục đến A, trong khi B vẫn giữ dữ liệu khác.

Khi kiểm chứng tính nhất quán, cần chủ động đi qua nhiều node bằng cơ chế thử có kiểm soát. Không kết luận toàn cụm nhất quán từ một phiên luôn bị ghim vào cùng instance.

## 9. Discovery, transport và cluster identity

Discovery giúp node tìm thành viên. Transport giúp các thành viên thực sự trao đổi dữ liệu. Tìm thấy tên node không chứng minh mọi đường kết nối hai chiều đã hoạt động.

Trong phiên bản hiện hành, Keycloak mô tả stack mặc định `jdbc-ping` dùng database cho discovery và TCP cho giao tiếp. Có thể bật mô hình distributed cache bằng `cache=ispn`; `cache=local` dùng cho phát triển/thử nghiệm không thay thế cụm production. [Keycloak — Enabling distributed caching](https://www.keycloak.org/server/caching#_enable_distributed_caching).

Mảnh cấu hình minh họa cho phiên bản hỗ trợ các tùy chọn này:

```properties
cache=ispn
cache-stack=jdbc-ping
```

Đây chưa phải cấu hình cluster đầy đủ. Cần bảo đảm database, địa chỉ bind/advertise, DNS/routing, các cổng transport và failure detection phù hợp.

### Cùng deployment và deployment độc lập

Các node thuộc cùng một cụm cần cấu hình cluster nhất quán. Nếu hai deployment đáng lẽ tách biệt lại phát hiện nhau, dữ liệu và membership có thể đi vào phạm vi ngoài thiết kế.

Ngược lại, chỉ đặt cluster name khác nhau trong khi dùng chung database không tự tạo một kiến trúc hai cluster an toàn. Cần có cơ chế invalidation giữa cluster được hỗ trợ; tài liệu Keycloak hiện hành có các điều kiện riêng cho mô hình stateless và multi-cluster.

Không mở rộng single-cluster qua WAN hoặc nhiều site tùy ý. Độ trễ, partition, database replication và failover phải nằm trong kiến trúc HA đã được đánh giá. [Keycloak — HA architectures](https://www.keycloak.org/high-availability/introduction).

## 10. Mất node, network partition và phục hồi

| Sự cố | Ảnh hưởng cần đánh giá |
|---|---|
| Một node dừng có graceful shutdown | Rút traffic, chuyển owner và dữ liệu theo cơ chế cluster |
| Một node bị kill đột ngột | Failure detection, bản sao còn lại và request đang xử lý |
| Mất mọi owner của dữ liệu tạm | Luồng liên quan có thể phải bắt đầu lại |
| Mất cache của dữ liệu bền vững | Nạp lại từ database, tăng tải và độ trễ |
| Chia cắt mạng giữa node | Membership, timeout, khả năng truy cập dữ liệu và nhận invalidation |
| Database lỗi | Những thao tác cần dữ liệu/ghi bền có thể thất bại dù cache còn entry |
| Khôi phục sau partition | Xác nhận trạng thái cluster, dữ liệu nguồn và khả năng phục vụ nhất quán |

Không coi cache hit là cách vận hành vô thời hạn khi database mất. Đăng nhập, refresh hoặc quản trị có thể cần transaction, kiểm tra trạng thái hoặc ghi dữ liệu; chỉ còn một số bản sao trong RAM chưa đủ chứng minh toàn bộ luồng an toàn.

### Partition không có một lời giải chung cho mọi cache

Phản ứng khi partition phụ thuộc cấu hình cache, kiểu dữ liệu, source bền vững và phiên bản. Không tự giả định hai phía đều được phép tiếp tục mọi thao tác, rồi dữ liệu sẽ tự hợp nhất đúng cho phân quyền hoặc token dùng một lần.

Thiết kế cần xác định phía nào còn phục vụ, khi nào readiness thay đổi, load balancer rút traffic như thế nào và cách kiểm tra phục hồi. Không chỉnh partition handling theo hướng cho phép nhiều thao tác hơn chỉ để làm health xanh mà chưa đánh giá tính đúng.

Với mô hình multi-cluster, ngoài cache còn có yêu cầu riêng về database, đồng bộ thời gian và phát hiện site lỗi. Hướng dẫn v2 mô tả cơ chế invalidation và membership phụ thuộc thời gian; đây không phải cùng đường truyền với một single-cluster đơn giản. [Keycloak — Multi-cluster v2](https://www.keycloak.org/high-availability/multi-cluster-v2/introduction).

## 11. Eviction, expiration và invalidation

| Cơ chế | Lý do entry rời cache | Có nghĩa dữ liệu nguồn bị xóa không? |
|---|---|---|
| Eviction | Giới hạn dung lượng hoặc chính sách thay thế | Thường không với dữ liệu có source bền vững |
| Expiration | Đến hạn theo thời gian của entry/cache | Tùy loại dữ liệu và ý nghĩa thời hạn |
| Invalidation | Biết dữ liệu cache không còn được tin cậy | Không nhất thiết; lần đọc sau có thể nạp dữ liệu mới |
| Xóa nghiệp vụ | Người dùng/quản trị thực sự xóa hoặc thu hồi | Cần lan truyền theo cơ chế của tài nguyên |

Với persistent session cache, eviction không tự đồng nghĩa logout nếu session vẫn hợp lệ trong database. Ngược lại, không được tùy tiện thêm eviction vào vùng giữ trạng thái tạm chỉ để giảm memory; mất state có thể làm lỗi luồng hoặc thay đổi hành vi bảo mật.

TTL cache cũng không phải thời hạn SSO session, access token hoặc refresh token. Một entry còn trong RAM không làm token đã hết hạn hợp lệ; một entry bị loại khỏi RAM không nhất thiết làm token hoặc session hết hiệu lực.

### Kích thước entry không bằng số người dùng

Một người có thể có nhiều session; một session có nhiều client session. Kích thước entry phụ thuộc các trường và trạng thái liên quan. Vì vậy không lấy số user trong database làm trực tiếp số entry cần giữ trong mọi cache.

Một ước lượng bộ nhớ thô cho một cache phân tán đồng đều là:

```text
Tổng byte dữ liệu bản sao ≈ entry được giữ × kích thước trung bình × số bản sao

Byte trung bình mỗi node ≈ tổng byte bản sao / số node
```

Ví dụ giả định 100.000 entry, trung bình 1 KB và hai bản sao thì dữ liệu thô khoảng 200 MB trước overhead. Con số đó chưa tính object/index, metadata, transport, rebalance, bộ nhớ tiến trình và các cache khác; cũng không phải mặc định session cache của Keycloak.

Với cache có giới hạn dung lượng, tăng cache có thể giảm đọc database nhưng tăng RAM. Giảm cache làm tăng miss và tải database. Cần kiểm thử tải đại diện thay vì chỉ tối đa hóa hit ratio.

## 12. Nhất quán cache khác với thu hồi token ở ứng dụng

Giả sử quản trị viên gỡ role của người dùng. Có ít nhất ba lớp cần phân biệt:

```text
Thay đổi dữ liệu role trong Keycloak
    → cache entity và phiên/luồng liên quan được xử lý
    → token mới được phát theo trạng thái phù hợp

Access token đã phát trước thay đổi
    → vẫn là một JWT có nội dung cũ
    → API xử lý theo thời hạn và chính sách xác minh/thu hồi của nó
```

Invalidate user cache không viết lại token mà API đã nhận. Nếu API xác minh JWT cục bộ, nó không tự biết mọi thay đổi role hoặc logout tại Keycloak ngay lập tức chỉ vì cluster cache hoạt động tốt.

Muốn đánh giá thu hồi quyền, cần kiểm tra riêng token mới, refresh, session và token cũ tại API. Tương tự, cache public key trong ứng dụng là một lớp khác với cache Infinispan bên trong Keycloak.

Nhầm hai lớp này dễ dẫn đến chẩn đoán sai: thấy token cũ còn quyền rồi cho rằng invalidation giữa node hỏng, hoặc thấy token mới đúng rồi kết luận mọi token trước đó đã bị vô hiệu hóa.

## 13. Bảo vệ và quan sát cache như thành phần của hệ thống danh tính

Traffic cluster có thể mang dữ liệu danh tính và trạng thái phiên. Giới hạn truy cập đến đúng node, cổng và deployment. Không mở transport cache ra Internet hoặc cho workload không liên quan tham gia cluster.

Các stack TCP hiện hành có hỗ trợ bảo vệ transport bằng TLS trong cấu hình mặc định tương ứng. Khi dùng service mesh hoặc certificate riêng, phải kiểm tra mô hình xác thực peer và tránh xung đột khiến node không thể kết nối. [Keycloak — Securing transport stacks](https://www.keycloak.org/server/caching#_securing_transport_stacks).

Những tín hiệu cần quan sát gồm:

| Tín hiệu | Điều cần hiểu |
|---|---|
| Cluster membership/view | Có đủ node mong đợi, có thay đổi liên tục không? |
| Remote operation latency/error | Giao tiếp owner hoặc invalidation có gặp vấn đề không? |
| Rebalance/state transfer | Cụm đang ổn định hay liên tục phân phối lại dữ liệu? |
| Entry count, hit/miss, eviction | Dung lượng có phù hợp workload không? |
| Database activity | Cache miss hoặc restart có làm tăng đọc/ghi và pool wait không? |
| Lỗi luồng theo node | Có dấu hiệu cấu hình hoặc dữ liệu khác nhau giữa instance không? |
| Memory và network | Có áp lực tài nguyên tương quan với cache không? |

Tên metric và khả năng bật cần đối chiếu phiên bản. Không log token, credential hoặc toàn bộ cache entry để chứng minh đồng bộ; dùng định danh thử và trạng thái không nhạy cảm.

Không xóa toàn bộ cache như phản xạ đầu tiên khi có lỗi. Điều đó có thể tạo đợt đọc database, làm mất trạng thái tạm hoặc che dấu nguyên nhân network. Nếu cần thao tác cache, xác định đúng loại, phạm vi, tác động và cách phục hồi.

## 14. Kiểm chứng tính nhất quán bằng nhiều node

Dùng realm và user tổng hợp trong môi trường thử nghiệm. Bảo đảm các request thử có thể được định tuyến có kiểm soát đến từng node mà vẫn giữ hostname và ngữ cảnh TLS đúng.

Một ma trận kiểm thử nên gồm:

| Tình huống | Bằng chứng cần thu |
|---|---|
| Đọc client/user trên A và B để làm nóng cache | Xác nhận cả hai node có tham gia phép thử |
| Cập nhật thuộc tính hoặc role qua đường quản trị được hỗ trợ | Trạng thái đọc lại và token mới trên các node phù hợp mong đợi |
| Gỡ quyền và kiểm tra token mới/cũ riêng | Phân biệt invalidation với vòng đời JWT ngoài Keycloak |
| Đăng nhập nhiều bước rồi đổi node | Authentication state tiếp tục theo khả năng kiến trúc |
| Kill một node đang có state | Failover, lỗi tạm và giới hạn mất state được đo |
| Restart tất cả node với persistent sessions | Xác nhận phiên đã lưu có hành vi phục hồi như thiết kế |
| Làm chậm/chặn transport trong lab | Quan sát membership, timeout, readiness và điều kiện rút traffic |
| Giảm cache hoặc tạo cache miss có kiểm soát | Database còn đủ dung lượng và hệ thống phục hồi được |
| Thêm/bớt node | Rebalance hoàn tất, không có churn hoặc lỗi kéo dài |

Không chạy thử partition bằng cách chặn mạng production khi chưa có kế hoạch vận hành. Trong lab, phải giữ đường quản trị và khả năng khôi phục để không biến phép thử thành trạng thái mất kiểm soát.

Kết quả nên có thời điểm, node, thao tác, trạng thái mong đợi/thực tế, độ trễ và log/metric liên quan. Kiểm tra một lần trên một node với sticky session không đủ chứng minh nhất quán toàn cụm.

## 15. Những quyết định cần lưu trong thiết kế

Trước khi chốt cấu hình cache, ghi rõ:

- Phiên bản, feature, mô hình session và kiến trúc HA đang dùng.
- Dữ liệu nào nằm trong database, cache hay cả hai.
- Cách invalidation đi trong cluster và giữa cluster nếu có.
- Cache nào có owner/bản sao, source phục hồi và failure domain tương ứng.
- Discovery, transport, địa chỉ/cổng, TLS và quyền mạng.
- Giới hạn entry/memory được hỗ trợ cùng đánh đổi database.
- Vai trò sticky session và hành vi khi node mất.
- Phản ứng với partition, restart toàn cụm, database failover và rollout.
- Kết quả kiểm thử và ngưỡng cảnh báo cần thiết.

Tài liệu Keycloak hiện hành ưu tiên những tùy chọn cache được hỗ trợ và có giới hạn đối với việc tùy biến XML cache. Không sửa sâu cấu hình mặc định chỉ vì một hướng dẫn cũ từng dùng được; cần xác nhận phạm vi hỗ trợ của phiên bản đang chạy. [Keycloak — Cache configuration defaults](https://www.keycloak.org/server/caching#_modifying_cache_configuration_defaults).

Cache phân tán giúp Keycloak phục vụ nhanh và chia sẻ trạng thái, còn tính đúng phụ thuộc sự phối hợp giữa database, invalidation, ownership và mạng. Hiểu nguồn dữ liệu của từng cache và kiểm chứng hành vi qua nhiều node giúp đội vận hành đánh giá đúng cả hiệu năng lẫn khả năng chịu lỗi của nền tảng danh tính.
