# Khám phá thành viên cụm cùng truyền thông nội bộ

Hai instance cùng chạy sau một load balancer chưa chắc đã tạo thành một cụm hoạt động đúng. Mỗi instance cần tìm được những thành viên phù hợp, mở được kết nối nội bộ tới họ và tham gia cùng mô hình phối hợp trạng thái mà phiên bản Keycloak hỗ trợ.

**Discovery** trả lời “có thể tìm những thành viên nào, ở đâu”. **Transport** trả lời “các thành viên trao đổi với nhau bằng đường nào và có tin nhau không”. Một cơ chế discovery thành công không chứng minh kết nối transport đã hoạt động.

Bài học thuộc chương **HA và hiệu năng**, tập trung vào quá trình hình thành cụm, địa chỉ nội bộ, ranh giới tin cậy và chẩn đoán thành viên vào/ra bất thường. Nội dung gắn với vận hành Keycloak như một nền tảng danh tính chung, không phụ thuộc ngôn ngữ hoặc framework của ứng dụng sử dụng token.

## 1. Các luồng mạng cần phân biệt

| Luồng | Mục đích | Nguồn/đích điển hình |
|---|---|---|
| HTTP/HTTPS phục vụ giao thức | Login, token, discovery OIDC, JWKS, logout | Client/proxy tới application listener |
| Cluster discovery | Tìm địa chỉ ứng viên thành viên | Node tới nguồn discovery phù hợp |
| Cluster transport | Trao đổi thông tin giữa thành viên | Node tới node theo cơ chế được hỗ trợ |
| Database | Lưu trữ/truy vấn dữ liệu và có thể hỗ trợ discovery | Node tới database |
| Management/monitoring | Health, readiness, metrics | Orchestrator/monitoring tới interface được bảo vệ |

OIDC discovery document không phải cơ chế cluster discovery. Endpoint `.well-known/openid-configuration` giúp ứng dụng tìm endpoint của identity provider; nó không giúp các node hình thành cụm.

Tương tự, việc token endpoint truy cập được từ public load balancer không chứng minh các node liên lạc nội bộ được với nhau.

## 2. Hình dung quá trình một node tham gia cụm

Một trình tự khái quát:

```mermaid
sequenceDiagram
    participant N as Node mới
    participant D as Nguồn discovery
    participant A as Thành viên hiện có
    participant C as Cụm
    N->>D: Tra cứu/đăng ký thông tin discovery theo cơ chế hỗ trợ
    D-->>N: Địa chỉ ứng viên
    N->>A: Kết nối transport tới địa chỉ thành viên
    Note over N,A: Kiểm tra tương thích và bảo vệ kết nối
    A-->>N: Trao đổi thông tin membership
    N->>C: Tham gia view và phối hợp trạng thái cần thiết
    Note over N,C: Sẵn sàng phục vụ còn phụ thuộc database, cache và startup
```

Đây là mô hình giải thích, không phải mô tả từng packet của mọi discovery stack.

Các giai đoạn có thể thất bại độc lập:

- Tra cứu không thấy ai nên node hoạt động như một cụm riêng ngoài ý định.
- Tìm thấy địa chỉ nhưng không kết nối được vì firewall hoặc địa chỉ sai.
- Mở kết nối được nhưng không thiết lập được quan hệ tin cậy/tương thích.
- Thấy thành viên nhưng chưa hoàn tất việc chuẩn bị trạng thái cần thiết.
- Tham gia rồi liên tục bị đánh giá là mất liên lạc.

Vì vậy, “log có tên node khác” chưa đủ để kết luận cụm khỏe.

## 3. Discovery và dữ liệu không phải cùng chức năng

Một nguồn discovery có thể lưu địa chỉ thành viên nhưng không lưu toàn bộ trạng thái phiên/cache. Ví dụ, discovery qua database không có nghĩa mọi trao đổi node-to-node được chuyển qua database đó.

Ngược lại, dùng chung database cũng không tự bảo đảm cache giữa các instance hoạt động theo mô hình cluster mong muốn.

Cần xác định riêng:

1. Dữ liệu nào được lưu bền ở database.
2. Cache/trạng thái nào cần trao đổi hoặc invalidation giữa node.
3. Thành viên tìm nhau qua đâu.
4. Thành viên giao tiếp trực tiếp bằng đường nào.
5. Khi một thành viên mất, loại trạng thái nào có thể tiếp tục hoặc cần được dựng lại.

Cách lưu session, cache và topology có thể thay đổi theo phiên bản/cấu hình. Không gán một đặc tính của một cache cho mọi dữ liệu trong Keycloak.

## 4. Chọn cơ chế discovery được phiên bản hỗ trợ

Keycloak sử dụng cơ chế cache/cluster tương ứng với cấu hình server; trong các mô hình embedded cache, những thành phần như Infinispan và transport bên dưới tham gia phối hợp. Người vận hành cần hiểu giao diện cấu hình được hỗ trợ mà không phải tự thay toàn bộ cơ chế nội bộ.

Các hướng discovery có thể gặp:

| Hướng | Nguồn thông tin | Điều kiện cần kiểm chứng |
|---|---|---|
| Qua database | Bản ghi/đối tượng discovery trong database | Quyền, schema, kết nối, phạm vi cụm và dữ liệu cũ |
| Qua DNS hoặc dịch vụ nền tảng | Tên/record trả về địa chỉ ứng viên | Record, thời gian cập nhật, địa chỉ/port và reachability |
| Qua cấu hình tĩnh | Danh sách địa chỉ đã định | Vòng đời node, cập nhật danh sách và topology |
| Cơ chế khác do stack hỗ trợ | Nguồn tương ứng | Khả năng hỗ trợ của phiên bản/nền tảng |

Không phải mọi hướng đều có sẵn hoặc được khuyến nghị trong mọi phiên bản. Mặc định có thể thay đổi, nên kiểm tra cấu hình hiệu lực sau nâng cấp.

### Ví dụ ý định cấu hình

Trong một phiên bản có hỗ trợ stack tương ứng, cấu hình có thể chọn cache phân tán và discovery qua database, chẳng hạn:

```text
KC_CACHE=ispn
KC_CACHE_STACK=jdbc-ping
```

Ví dụ chỉ thể hiện lựa chọn cache/stack ở phạm vi được hỗ trợ; nó không phải cấu hình cluster hoàn chỉnh. Phải xác nhận stack có trong phiên bản/image, các quyền database, địa chỉ transport, cơ chế bảo vệ và đường mạng.

Không dùng lại một stack name từ hướng dẫn cũ mà bỏ qua trạng thái hỗ trợ hoặc thay đổi mặc định. Nếu cần cấu hình tùy chỉnh, hãy quản lý nó như một artifact có phiên bản và kiểm thử đầy đủ.

## 5. Discovery qua database: cần hiểu đúng phạm vi

Một cơ chế discovery qua database có thể thuận tiện khi các node đã có quyền truy cập cùng nguồn dữ liệu. Tuy nhiên, cần kiểm tra thêm:

- Bản ghi discovery nằm ở schema/namespace nào.
- Danh tính nào tạo, đọc, ghi và dọn bản ghi.
- Những quyền startup/migration cần thiết có trong quy trình không.
- Địa chỉ được ghi có thực sự truy cập được từ node khác không.
- Thông tin của node đã chết được xử lý ra sao.
- Phạm vi discovery có vô tình dùng chung giữa hai môi trường không.

Một lỗi quyền trên đối tượng discovery không nên được sửa bằng cách cấp superuser cho mọi node. Xác định chính xác quyền và quy trình được stack yêu cầu.

### Bản ghi tồn tại không đồng nghĩa thành viên còn sống

Một địa chỉ cũ có thể còn được tra cứu nhưng process đã dừng. Discovery cung cấp ứng viên; membership/failure detection phải xác định trạng thái hoạt động theo cơ chế riêng.

Không dùng số dòng trong một bảng discovery làm thước đo duy nhất cho số thành viên khỏe. Cũng không xóa hàng loạt bản ghi để “làm mới cụm” khi chưa hiểu node đang hoạt động và cách stack quản lý chúng.

### Database lỗi ảnh hưởng nhiều hơn discovery

Ngay cả nếu cụm hiện hữu đã biết địa chỉ nhau, Keycloak vẫn có thể cần database cho nhiều thao tác phục vụ. Không suy rằng “đã join xong nên database discovery tạm mất không có ảnh hưởng” cho toàn bộ hệ thống.

Tác động tới node mới, node đang chạy và từng flow phải được kiểm thử theo topology thực tế.

## 6. Discovery qua DNS hoặc cơ chế nền tảng

Khi discovery dựa trên DNS/dịch vụ nền tảng, phải xác minh kết quả trả về là địa chỉ phù hợp cho thành viên, không chỉ là địa chỉ của một load balancer chung.

Một node thường cần nhận diện và liên lạc với những peer cụ thể. Nếu mọi địa chỉ đều bị quy về một endpoint cân bằng tải ngẫu nhiên, một kết nối tới “node B” có thể thực tế tới node C hoặc quay lại node A.

Cần kiểm tra:

- Loại record/cơ chế truy vấn mà stack thực sự sử dụng.
- Cách cung cấp port khi cần.
- Thời gian cập nhật khi pod/máy chủ được tạo hoặc xóa.
- Địa chỉ IPv4/IPv6 và khả năng kết nối tương ứng.
- Chính sách network của nền tảng.
- Phạm vi namespace và việc phân tách môi trường.

Không giả định DNS resolve thành công là transport đã hoạt động. DNS chỉ trả dữ liệu tên/địa chỉ; firewall, bind address và chứng thư còn có thể làm kết nối thất bại.

## 7. Bind address và advertised address

Đây là một trong những nguồn lỗi phổ biến nhất trong container, NAT và nhiều interface.

### Bind address

Là địa chỉ/interface mà process lắng nghe. Một process chỉ bind vào loopback có thể tự kiểm tra thành công nhưng node khác không kết nối được.

### Advertised address

Là địa chỉ mà node công bố để peer dùng khi kết nối. Địa chỉ đó phải có ý nghĩa từ góc nhìn của các thành viên khác.

| Tình huống | Rủi ro |
|---|---|
| Công bố loopback | Mỗi peer kết nối về chính nó thay vì node đích |
| Công bố địa chỉ host không route được từ pod khác | Discovery thấy node nhưng transport thất bại |
| Công bố IP cũ sau khi tái tạo container | Peer thử một endpoint không còn đúng |
| Công bố public load balancer chung | Không giữ được quan hệ node-to-node như thiết kế |
| Chọn nhầm interface quản trị | Kết nối chỉ hoạt động từ một phần mạng |
| IPv6 được công bố nhưng policy chỉ mở IPv4 | Hành vi không nhất quán theo đường kết nối |

Tên option bind/advertise và cách dùng phải đối chiếu phiên bản/stack. Không thêm một biến môi trường tự đặt tên rồi giả định Keycloak sẽ hiểu.

### Ma trận reachability

Với ba node, phải kiểm tra các đường cần thiết theo topology, không chỉ A tới B:

```text
A -> B, A -> C
B -> A, B -> C
C -> A, C -> B
```

Một policy chỉ mở một chiều có thể tạo lỗi khó thấy khi node khởi động theo thứ tự khác. Kiểm tra ở cùng ngữ cảnh mạng mà process thực sự chạy, không chỉ từ máy của quản trị viên.

## 8. Tách cụm đúng môi trường và miền tin cậy

Staging và production không được vô tình tìm thấy và tham gia cùng một cụm. Các realm khác nhau cũng không tự tạo namespace discovery riêng nếu cùng một triển khai.

Những lớp phân tách có thể cần phối hợp:

- Database/schema hoặc phạm vi discovery phù hợp.
- Tên/định danh cụm theo khả năng cấu hình được hỗ trợ.
- Namespace, DNS và service của nền tảng.
- Policy mạng chỉ cho đúng nhóm thành viên liên lạc.
- Danh tính/chứng thư hoặc cơ chế xác thực transport.
- Artifact và cấu hình triển khai riêng cho môi trường.

Không dựa vào một nhãn hiển thị như `environment=prod` nếu stack không dùng nhãn đó để giới hạn membership.

Nếu không có tùy chọn namespace theo cách dự kiến, dùng phương án phân tách thực sự được hỗ trợ; đừng tự thêm một khóa cấu hình không có hiệu lực.

## 9. Bảo vệ truyền thông nội bộ

Cluster transport có thể mang thông tin cần thiết cho tính nhất quán và vận hành. Một thành viên không được phép hoặc một đường nội bộ bị can thiệp có thể ảnh hưởng toàn cụm.

Cần đánh giá đồng thời:

1. Ai được mở kết nối tới listener transport?
2. Node xác định peer được tin bằng cơ chế nào?
3. Dữ liệu trên đường truyền được bảo vệ ra sao?
4. Credential/chứng thư có vòng đời và rotation thế nào?
5. Chính sách có còn đúng khi mở rộng hoặc failover không?

Các phiên bản có thể cung cấp cơ chế bảo vệ/mã hóa transport tương ứng. Phải xác minh trạng thái hiệu lực thay vì mặc định rằng chữ “internal” hoặc “TLS mặc định” đã giải quyết mọi yêu cầu.

### Mạng và mã hóa bổ sung cho nhau

Network policy giới hạn nguồn có thể tiếp cận. TLS/xác thực peer bảo vệ một quan hệ ở tầng kết nối theo cơ chế đã chọn. Hai lớp bổ sung cho nhau; một workload bị chiếm quyền trong cùng mạng vẫn là tình huống cần tính tới.

Nếu dùng service mesh hoặc một lớp mã hóa khác, kiểm tra nó hỗ trợ đúng giao thức/kiểu kết nối cluster. Không route transport nhị phân qua một cấu hình chỉ hiểu HTTP rồi kỳ vọng hoạt động như application traffic.

### Các loại khóa không được trộn lẫn

| Vật liệu | Mục đích |
|---|---|
| Khóa ký realm | Ký token/assertion theo cấu hình danh tính |
| Chứng thư TLS công khai | Xác thực endpoint HTTPS cho client/proxy |
| Credential/chứng thư transport | Bảo vệ quan hệ node-to-node theo cơ chế cluster |
| Database credential | Xác thực node với hệ database |

Rotation transport không tự thay khóa ký realm. Dùng lại cùng private key cho nhiều mục đích cũng làm mở rộng phạm vi sự cố; nên giữ phân tách theo thiết kế được hỗ trợ.

## 10. Membership view và sự ổn định

Membership view là cách thành viên nhìn tập node đang thuộc cụm theo cơ chế transport. Trong giai đoạn join/leave, các node có thể quan sát thay đổi trong một khoảng thời gian; cần đánh giá hội tụ theo giới hạn vận hành mong đợi.

Các tín hiệu cần theo dõi:

- Số thành viên dự kiến và số thành viên được quan sát.
- Node ID/địa chỉ thay đổi có phù hợp vòng đời triển khai không.
- Tần suất join, leave hoặc nghi ngờ peer mất liên lạc.
- Lỗi kết nối/xác thực transport.
- Thời gian hội tụ sau scale-out, restart hoặc mất node.
- Công việc phục hồi/chuyển trạng thái liên quan theo cache topology.

### Membership churn

Node liên tục vào/ra có thể do:

- Mạng chập chờn, packet loss hoặc policy không nhất quán.
- CPU bị hạn chế, process tạm dừng lâu hoặc tài nguyên cạn.
- Probe/restart quá nhạy.
- Địa chỉ công bố sai hoặc thay đổi không được discovery cập nhật kịp.
- Timeout không phù hợp profile mạng/tài nguyên.
- Chứng thư hoặc cấu hình peer không đồng nhất.

Không tăng timeout vô hạn như cách sửa chung. Tìm nguyên nhân khiến peer không phản hồi và kiểm tra tác động tới thời gian phát hiện lỗi thật.

## 11. Network partition khác với node chết

Khi một node chết rõ ràng, các thành viên còn lại cần loại nó và xử lý trạng thái theo topology. Khi mạng bị chia cắt, mỗi bên có thể vẫn chạy nhưng không liên lạc được với bên kia hoặc với database.

Tác động phụ thuộc chính sách cache, membership, database và cách Keycloak sử dụng trạng thái. Không hứa mọi partition đều tiếp tục phục vụ an toàn ở cả hai phía.

Cần xác định:

- Phía nào được phép tiếp tục phục vụ theo kiến trúc hỗ trợ.
- Readiness phản ứng thế nào khi thiếu điều kiện cần.
- Client gặp lỗi hay phải làm lại bước nào.
- Khi mạng phục hồi, các node hội tụ ra sao.
- Có cần can thiệp hay restart theo quy trình đã chọn không.

Load balancer chỉ giúp khi nó quan sát được trạng thái phù hợp. Một TCP health check còn thành công không chứng minh node trong vùng bị chia cắt có thể hoàn tất login/token flow.

Không tắt kiểm tra an ninh để duy trì phản hồi thành công trong một partition.

## 12. Quy trình kiểm chứng cụm trước khi nhận tải

### Bước 1: Kiểm tra đầu vào

So sánh image digest, phiên bản, cấu hình cache/stack, database/discovery namespace, bind/advertise và cơ chế bảo vệ giữa các node.

Không in toàn bộ cấu hình chứa secret ra log. Bản kê cần giá trị không nhạy cảm và tham chiếu credential phù hợp.

### Bước 2: Khởi động theo kịch bản có chủ đích

Thử node đầu tiên, sau đó thêm node mới; cũng thử nhiều node khởi động gần nhau trong phạm vi được phép. Quan sát membership và trạng thái sẵn sàng, không chỉ process còn sống.

### Bước 3: Kiểm tra đường node-to-node

Xác nhận địa chỉ được công bố khớp địa chỉ có thể đi tới. Kiểm tra kết nối theo các chiều cần thiết và xác thực peer theo cơ chế đang dùng.

### Bước 4: Kiểm tra phối hợp chức năng

Thực hiện một tập thao tác đại diện khi request được đưa tới các node khác nhau: login nhiều bước, thay cấu hình được phép và những flow/session liên quan. Kiểm tra cập nhật không bị giữ ở cache cũ ngoài giới hạn thiết kế.

Không suy rằng một phép thử tự chuyển request là đủ chứng minh mọi loại dữ liệu đã sao chép. Chọn phép thử theo mô hình state của phiên bản.

### Bước 5: Kiểm tra leave/failure

Drain và dừng node có kiểm soát, rồi kiểm thử mất node đột ngột trong môi trường phù hợp. Quan sát thời gian phát hiện, hội tụ, tác động flow và khả năng node mới tham gia thay thế.

### Bước 6: Kiểm tra mở rộng/khôi phục

Tạo lại node với địa chỉ mới, xác nhận discovery không giữ nó ở trạng thái sai và nó không vô tình hình thành cụm khác. Bao phủ vùng hoặc miền lỗi mà hệ thống đã cam kết hỗ trợ.

## 13. Bảng chẩn đoán

| Triệu chứng | Hướng điều tra |
|---|---|
| Mỗi node chỉ thấy chính mình | Discovery không hoạt động, khác phạm vi cụm hoặc node không thể liên lạc |
| Discovery trả peer nhưng không join được | Advertised address, port, firewall, TLS/xác thực hoặc tương thích |
| Chỉ một số node thấy nhau | Policy theo nguồn, route, IPv4/IPv6, DNS hoặc cấu hình không đồng nhất |
| Join được rồi rời liên tục | Tài nguyên, mạng, probe, timeout và chứng thư/identity |
| Restart xong node mới không được nhìn thấy | Bản ghi/DNS cũ, địa chỉ thay đổi hoặc quyền cập nhật discovery |
| Thấy thành viên ngoài môi trường | Phân tách namespace/network/identity không đúng |
| Membership đúng nhưng flow vẫn lỗi | Database, cache topology, cấu hình ứng dụng hoặc phụ thuộc ngoài |
| Chỉ lỗi sau nâng cấp | Stack/default/artifact/configuration thay đổi, phiên bản hỗn hợp ngoài hỗ trợ |
| TCP đi được nhưng transport thất bại | Không đủ chứng minh giao thức và xác thực; kiểm tra log handshake phù hợp |

Tránh bắt packet hoặc bật debug toàn diện trước khi đánh giá dữ liệu có thể xuất hiện. Nếu cần chẩn đoán sâu, dùng phạm vi/thời gian giới hạn và bảo vệ output như dữ liệu vận hành nhạy cảm.

## 14. Những cách khắc phục cần tránh

### Xóa toàn bộ dữ liệu discovery hoặc cache theo thói quen

Có thể làm các node đang chạy mất điều kiện phối hợp hoặc che nguyên nhân ban đầu. Thực hiện theo quy trình phù hợp với trạng thái và stack, không dùng một câu SQL xóa hàng loạt như biện pháp mặc định.

### Mở mọi cổng giữa mọi workload

Điều này có thể làm lỗi join biến mất nhưng mở rộng mạnh bề mặt tấn công. Xác định đúng nguồn, đích, port và protocol cần thiết.

### Dùng public load balancer làm advertised address chung

Nó có thể làm mất ý nghĩa định danh peer và đưa traffic nội bộ qua đường không phù hợp. Discovery và transport cần topology đúng, không chỉ một URL truy cập được.

### Chỉ bật affinity để che cluster lỗi

Affinity có thể giữ request trên một node nên lỗi phối hợp chưa lộ trong hoạt động bình thường. Khi node mất, hệ thống vẫn có thể thất bại. Phải kiểm chứng chuyển node và xử lý state.

### Tắt bảo vệ transport để xử lý lỗi chứng thư

Sửa identity, trust, thời gian và quyền truy cập liên quan. Không biến một lỗi cấu hình thành đường cho peer không được tin cậy tham gia.

### Kéo dài cluster qua WAN mà chưa đánh giá

Độ trễ và partition khác với mạng nội vùng. Multi-site cần topology được hỗ trợ và kế hoạch dữ liệu/cache riêng, không chỉ thêm địa chỉ peer xa vào cấu hình.

## 15. Ví dụ cho ba instance trong nền tảng học tập

Một cụm có ba node A, B và C. Chúng dùng cùng artifact, cùng dữ liệu và một cơ chế discovery qua database được phiên bản hỗ trợ.

Khi B khởi động, nó đọc được địa chỉ A và C nhưng không tham gia ổn định. Kiểm tra cho thấy B công bố địa chỉ host mà các container khác không route được tới. Public login qua B vẫn có thể mở trang, nên phép thử HTTP ban đầu không phát hiện lỗi transport.

Nhóm sửa cấu hình địa chỉ theo cơ chế hỗ trợ, xác minh các chiều kết nối và kiểm thử lại join/leave. Sau đó, nhóm kiểm tra login nhiều bước khi request chuyển node và mất một node trong phạm vi thử nghiệm.

Ở một lần thay policy mạng, C liên tục rời rồi tham gia lại. Nguyên nhân là chỉ một chiều lưu lượng transport được phép. Tăng timeout không sửa được topology; sửa policy đúng mới làm membership ổn định.

Các bài học chính là tách bằng chứng HTTP khỏi bằng chứng cluster, và tách việc tìm thấy địa chỉ khỏi việc liên lạc đúng với peer.

## 16. Tiêu chí hoàn thành

Một cấu hình discovery/truyền thông nội bộ sẵn sàng nhận tải cần có bằng chứng rằng:

- Đã chọn cơ chế được phiên bản và nền tảng hỗ trợ.
- Mỗi node tìm đúng tập thành viên, không lẫn môi trường.
- Bind/advertise và port cho phép peer đi tới đúng node.
- Transport có giới hạn nguồn và quan hệ tin cậy phù hợp.
- Membership ổn định, có giới hạn hội tụ sau join/leave được đo.
- Flow đại diện hoạt động khi chuyển node và khi node lỗi theo mục tiêu.
- Partition, tài nguyên thiếu và lỗi phụ thuộc không bị che bởi health check quá yếu.
- Nâng cấp, rotation và khôi phục không làm thay đổi topology ngoài ý muốn.

Một cụm khỏe cần cả danh sách thành viên đúng và đường trao đổi nội bộ đúng. Discovery, transport, trạng thái và kiểm soát an ninh phải được kiểm chứng như những phần riêng nhưng liên kết của cùng kiến trúc.