# Điều kiện rolling update và khi cần cửa sổ bảo trì

Một cụm Keycloak có nhiều node có thể tiếp tục phục vụ khi một node dừng. Điều đó chưa chứng minh cụm có thể chạy đồng thời hai phiên bản khác nhau. Rolling update chỉ phù hợp khi phiên bản cũ và mới được phép cùng tồn tại trong giai đoạn chuyển tiếp, dữ liệu vẫn tương thích và những node còn lại đủ sức phục vụ.

Bài học này giúp bạn quyết định một thay đổi Keycloak có thể triển khai lần lượt hay cần cửa sổ bảo trì. Trọng tâm là khả năng tương thích, dữ liệu và hành vi xác thực thực tế của hệ thống OIDC/SAML, MFA và các nguồn danh tính liên kết; không phụ thuộc framework của ứng dụng sử dụng Keycloak.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt rolling restart, rolling upgrade và thay đổi cấu hình trong một cụm.
- Kiểm tra điều kiện để hai thế hệ node cùng hoạt động trong thời gian triển khai.
- Đánh giá tác động của schema database, cache, session, provider và giao thức tích hợp.
- Thiết kế các bước rút node khỏi lưu lượng, thêm node mới, quan sát và quyết định tiếp tục.
- Xác định khi nào cần bảo trì có kế hoạch và chuẩn bị đường quay lui phù hợp với dữ liệu.

## 2. Phân biệt những thao tác thường bị gọi chung là rolling update

### 2.1 Rolling restart

Rolling restart là lần lượt khởi động lại các node với cùng phiên bản phần mềm và tập cấu hình tương thích. Ví dụ, thay một máy chủ hỏng hoặc luân phiên khởi động lại các pod sau thay đổi vận hành đã được đánh giá.

Không có khác biệt phiên bản không có nghĩa là không có rủi ro. Restart vẫn có thể làm mất trạng thái chỉ tồn tại trong bộ nhớ, gây rebalance cache, tạo làn sóng kết nối database hoặc làm giảm năng lực cụm trong lúc node khởi động.

### 2.2 Rolling upgrade

Rolling upgrade đưa phiên bản mới vào khi phiên bản cũ vẫn đang phục vụ. Trong một khoảng thời gian, hai thế hệ có thể:

- Đọc và ghi cùng database.
- Tham gia cùng cơ chế cluster hoặc truy cập cùng hạ tầng cache.
- Xử lý các bước khác nhau của một luồng đăng nhập.
- Tiếp nhận token hoặc session được tạo bởi thế hệ còn lại.
- Tạo và đọc những cấu trúc dữ liệu có cùng định danh nhưng khác cách biểu diễn.

Đây là lý do phải xác minh đường nâng cấp được hỗ trợ. “Container khởi động được” không chứng minh những tương tác trên đều hợp lệ.

### 2.3 Thay đổi cấu hình hoặc artifact

Có những lần triển khai giữ nguyên phiên bản Keycloak nhưng thay image nền, theme, provider, tham số khởi động hoặc cấu hình mạng. Khả năng rolling của chúng cũng cần đánh giá riêng.

Ví dụ, hai node dùng cùng Keycloak nhưng hai phiên bản provider có cách diễn giải credential khác nhau vẫn có thể không tương thích. Ngược lại, một thay đổi tài nguyên giao diện đơn giản có thể triển khai lần lượt nếu theme, cấu hình tham chiếu và tài nguyên tĩnh vẫn tương thích.

| Thao tác | Có chạy trộn phiên bản Keycloak không? | Điều phải đánh giá |
|---|---|---|
| Restart cùng image digest | Không | Session, cache, graceful shutdown, năng lực còn lại |
| Thay image nền, giữ runtime và cấu hình | Có thể không đổi runtime | TLS, thư viện hệ thống, artifact, thời gian khởi động và hành vi kết nối |
| Nâng Keycloak lên phiên bản khác | Có trong giai đoạn chuyển tiếp | Đường nâng cấp, database, cache, session, provider, hành vi giao thức |
| Thay provider hoặc cấu hình xác thực | Có thể giữ nguyên runtime | Tính tương thích dữ liệu và luồng khi hai thế hệ cùng phục vụ |
| Đổi hostname hoặc topology cluster | Không nhất thiết | Issuer, endpoint, proxy, trust, cluster membership và kết nối của ứng dụng |

## 3. Nguyên tắc quyết định: hỗ trợ phải có bằng chứng

Không suy luận khả năng rolling chỉ từ cách đánh số phiên bản. Một bản vá không tự động được coi là an toàn để chạy trộn; một thay đổi schema cũng không tự động đồng nghĩa chắc chắn phải dừng toàn bộ nếu đường nâng cấp được hỗ trợ đã có cơ chế tương thích phù hợp.

Với cặp phiên bản cụ thể, cần xác minh:

1. Tài liệu nâng cấp và release note có cho phép đường nâng cấp này không.
2. Khả năng chạy đồng thời phiên bản cũ và mới có được hỗ trợ, trong topology đang dùng, với điều kiện gì.
3. Có tính năng hoặc công cụ kiểm tra tương thích do phiên bản đó cung cấp hay không; nếu có, kết quả có đáp ứng các điều kiện của nhà cung cấp không.
4. Có hạn chế với feature, cache, session, database, provider hoặc cách đóng gói image đang dùng không.
5. Có yêu cầu dừng các node cũ trước một bước migration hay không.
6. Đường quay lui được phép đến đâu sau khi node mới khởi động và sau khi có ghi dữ liệu mới.

Công cụ kiểm tra tương thích, nếu có trong phiên bản triển khai, là một nguồn bằng chứng. Nó không mặc nhiên kiểm tra được toàn bộ provider tùy chỉnh, cấu hình mạng, IdP ngoài hoặc mọi hành vi ứng dụng.

Không lấy một hướng dẫn của phiên bản khác làm căn cứ cho hệ thống hiện tại. Nếu chưa chứng minh được quyền chạy trộn, chọn kế hoạch bảo trì hoặc tiếp tục làm rõ trước khi triển khai sản xuất. Đây là một quyết định về điều kiện kỹ thuật còn thiếu, không phải vấn đề chỉ tăng thêm replica là giải quyết được.

## 4. Sáu nhóm điều kiện phải cùng thỏa mãn

Một lần nâng cấp có thể triển khai lần lượt khi các nhóm điều kiện dưới đây đều đạt.

```mermaid
flowchart TD
    A[Chốt phiên bản cũ, mới và topology] --> B{Đường rolling được hỗ trợ?}
    B -- Không hoặc chưa rõ --> M[Lập cửa sổ bảo trì]
    B -- Có --> C{Database và trạng thái dùng chung tương thích?}
    C -- Không --> M
    C -- Có --> D{Cấu hình, provider và giao thức tương thích?}
    D -- Không --> M
    D -- Có --> E{Đủ năng lực và có thể rút node an toàn?}
    E -- Không --> P[Bổ sung năng lực hoặc đổi kế hoạch]
    P --> E
    E -- Có --> F{Đã diễn tập và có phương án xử lý thất bại?}
    F -- Không --> T[Diễn tập và hoàn thiện runbook]
    T --> F
    F -- Có --> R[Triển khai lần lượt với điểm kiểm soát]
```

### 4.1 Điều kiện về phiên bản và topology

Phải biết chính xác phiên bản nguồn, phiên bản đích, feature đang bật và mô hình cache/cluster. Image digest là định danh tốt hơn một tag có thể bị thay đổi.

Đường rolling được hỗ trợ trong một topology không tự động áp dụng cho topology khác. Ví dụ, cách triển khai một cụm trong một địa điểm khác với mô hình nhiều địa điểm dùng thành phần dữ liệu ngoài hoặc chính sách failover riêng.

Khoảng thời gian chạy trộn nên là giai đoạn chuyển tiếp có giới hạn. Không coi cấu hình hai phiên bản cùng chạy lâu dài là trạng thái ổn định được hỗ trợ chỉ vì một đợt nâng cấp cho phép chúng tạm thời cùng tồn tại.

### 4.2 Điều kiện về database

Hai thế hệ phải làm việc được với trạng thái database trong khoảng chạy trộn. Cần trả lời cả chiều đọc và chiều ghi:

- Node mới đọc được bản ghi cũ không?
- Node cũ đọc được dữ liệu do node mới ghi không?
- Các trường, constraint và ý nghĩa dữ liệu có còn phù hợp với cả hai thế hệ không?
- Migration có cần quyền độc quyền hoặc khóa dài làm chặn lưu lượng không?
- Migration chạy lúc nào, ai được phép khởi động nó và có thể thực hiện trước khi node mới nhận lưu lượng không?

Một migration thêm cột có thể có vẻ ít rủi ro, nhưng vẫn có thể thay đổi constraint, giá trị mặc định hoặc hành vi ghi. Không dựa riêng vào tên thao tác SQL để kết luận tương thích.

Khóa migration của database, nếu được sử dụng, chỉ giúp điều phối thao tác migration theo cơ chế tương ứng. Nó không biến một đường nâng cấp không tương thích thành tương thích và không cho phép bỏ qua yêu cầu dừng node cũ.

Đặc biệt, node mới có thể tác động schema trong quá trình khởi động, trước khi readiness báo sẵn sàng. Giữ node ngoài load balancer không đồng nghĩa nó chưa thay đổi database.

### 4.3 Điều kiện về cache, session và trạng thái luồng đăng nhập

Ngoài schema, còn phải tương thích cách đọc và ghi trạng thái dùng chung. Dữ liệu phiên, authentication session, thông tin điều phối và các đối tượng cache có thể liên quan trực tiếp đến quá trình chuyển node.

Với mỗi loại trạng thái, xác định:

| Loại trạng thái | Câu hỏi cần trả lời |
|---|---|
| Authentication session | Người đang ở giữa các bước đăng nhập có tiếp tục được sau khi node bị rút không? |
| User session | Node còn lại tìm và xử lý session theo thiết kế nào? |
| Refresh token và offline session | Trạng thái cần kiểm tra còn tồn tại và tương thích không? |
| Cache dữ liệu realm/user | Thông tin thay đổi được truyền và làm mới đúng giữa hai thế hệ không? |
| Trạng thái bảo vệ đăng nhập | Các quyết định liên quan khóa tạm hoặc giới hạn hành vi có còn đúng không? |
| Thành viên cluster | Node mới gia nhập, node cũ rời và rebalance có hoạt động ổn định không? |

Không mặc định mọi session đều nằm trong database, cũng không mặc định mọi session đều chỉ nằm trong cache. Phải theo cách lưu trữ của phiên bản, tính năng và cấu hình đang sử dụng.

Sticky session có thể giảm số lần chuyển node hoặc giảm chi phí truy xuất trạng thái từ xa. Nó không sửa được giao thức cluster hoặc định dạng dữ liệu không tương thích. Khi node đã dừng, luồng gắn với node đó vẫn cần được chuyển hoặc xử lý theo thiết kế có sẵn.

### 4.4 Điều kiện về provider, theme và cấu hình

Provider tùy chỉnh phải tương thích với runtime đích và dữ liệu còn được runtime cũ sử dụng trong giai đoạn chạy trộn. Cần kiểm tra provider tham gia user federation, authentication flow, sự kiện hoặc khóa nếu có.

Theme cũng có thể gây lỗi trong giai đoạn hai thế hệ cùng phục vụ. Ví dụ, trang HTML do node mới trả về tham chiếu một tài nguyên chỉ có ở node mới, nhưng yêu cầu tài nguyên sau đó được cân bằng sang node cũ. Giữ đường dẫn tài nguyên và artifact tương thích trong giai đoạn chuyển tiếp hoặc sử dụng cơ chế phục vụ tài nguyên đã được thiết kế cho tình huống đó.

Các node phải thống nhất những cấu hình cần đồng nhất, như hostname công khai, issuer theo realm, cách hiểu proxy và nguồn dữ liệu. Một rollout đổi hostname giữa các node có thể tạo lỗi issuer hoặc redirect không ổn định tùy node nhận yêu cầu.

Một cách giảm rủi ro là chỉ nâng runtime trước, giữ nguyên các tùy chọn tương thích, rồi thực hiện thay đổi tính năng hoặc cấu hình sau khi toàn bộ cụm đã ổn định trên phiên bản mới. Việc tách bước chỉ hữu ích khi chính đường nâng cấp đó cho phép; nó không thay thế kiểm tra hỗ trợ.

### 4.5 Điều kiện về năng lực và rút node

Cụm phải có đủ năng lực trong trạng thái mất một hoặc nhiều node theo chiến lược rollout đã chọn. Không chỉ đếm replica; phải xét CPU, bộ nhớ, kết nối database, tải xác thực, tốc độ băm mật khẩu, kết nối LDAP/IdP và chi phí làm ấm cache.

Năng lực cần được đo trong điều kiện có tải thực tế, bao gồm khởi động hoặc rebalance. Một cụm đủ sức ở trạng thái ổn định vẫn có thể quá tải khi node mới tạo nhiều kết nối, nạp dữ liệu hoặc khi client cùng thử lại sau lỗi.

Rút node phải có cơ chế điều phối giữa readiness, load balancer và graceful shutdown. Cắt tiến trình ngay khi bắt đầu rollout có thể làm yêu cầu đang xử lý bị gián đoạn dù các node khác vẫn khỏe.

### 4.6 Điều kiện về quan sát và phương án thất bại

Trước rollout, phải có:

- Baseline về độ trễ, tỷ lệ thành công, tải database, cache và kết nối ngoài.
- Kiểm tra chức năng bằng tài khoản/client thử nghiệm phù hợp.
- Điểm dừng rõ ràng sau từng node hoặc từng nhóm nhỏ.
- Người có quyền dừng rollout và người chịu trách nhiệm quyết định phương án tiếp theo.
- Backup hoặc tập phục hồi đã được kiểm thử, tương ứng với mốc trước thay đổi.
- Phân định khi nào có thể đổi lại image cũ và khi nào phải phục hồi dữ liệu hoặc áp dụng phương án khác.

Không có đường rollback bằng image không tự động cấm mọi rolling update, nếu có phương án khắc phục và phục hồi được chấp nhận rõ ràng. Nhưng phải biết giới hạn này trước khi triển khai, vì nó thay đổi mức rủi ro và thời gian xử lý thất bại.

## 5. Năng lực khi thiếu node: một phép tính khởi đầu

Giả sử có bốn node, mỗi node đã được đo có thể phục vụ bền vững 300 yêu cầu xác thực mỗi giây trong điều kiện độ trễ mục tiêu. Tải hiện tại là 600 yêu cầu mỗi giây.

Khi rút một node:

```text
Năng lực danh nghĩa còn lại = 3 × 300 = 900 yêu cầu/giây
Mức sử dụng theo tải       = 600 / 900 ≈ 66,7%
```

Nếu đội vận hành đặt giới hạn tải cho giai đoạn rollout là 75% năng lực đã đo, phép tính ban đầu đạt. Nếu tải tăng lên 780 yêu cầu mỗi giây:

```text
780 / 900 ≈ 86,7%
```

Khi đó không đạt giới hạn đã đặt dù tổng năng lực danh nghĩa vẫn lớn hơn tải. Có thể thêm node trước, chọn thời điểm tải thấp hơn hoặc dùng kế hoạch khác.

Đây chỉ là phép sàng lọc. Một con số yêu cầu/giây trộn đăng nhập mật khẩu, refresh token và tác vụ quản trị không mô tả đầy đủ tải. Cần xét hỗn hợp luồng, dữ liệu, MFA, độ trễ hệ thống ngoài, rebalance và cả database. Thêm một node Keycloak không giúp nếu database đã hết khả năng nhận kết nối.

Với nền tảng điều phối container, tham số giới hạn node không sẵn sàng và số node tăng thêm cần phù hợp phép tính này. Chính sách bảo vệ khi gián đoạn tự nguyện không thay thế toàn bộ chiến lược rollout của controller. Phải kiểm tra riêng cách controller cập nhật và cách nền tảng xử lý drain, eviction, lỗi node.

## 6. Trình tự rút một node an toàn

Một chuỗi xử lý thường cần có:

```mermaid
sequenceDiagram
    participant O as Bộ điều phối
    participant L as Load balancer
    participant K as Node Keycloak cũ
    participant C as Cụm còn lại
    O->>K: Bắt đầu rút node
    K-->>L: Không nhận lưu lượng mới theo cơ chế readiness/drain
    L->>C: Chuyển yêu cầu mới sang node còn lại
    K->>K: Hoàn tất yêu cầu đang xử lý trong thời gian cho phép
    K->>C: Rời cụm theo cơ chế được hỗ trợ
    O->>K: Dừng tiến trình sau giai đoạn chờ
    O->>C: Kiểm tra dịch vụ trước bước tiếp theo
```

Trình tự thực tế phụ thuộc nền tảng. Cần kiểm tra thời gian để trạng thái readiness lan truyền đến load balancer, các kết nối đang mở và thời gian graceful shutdown. Nếu thời gian kết thúc cưỡng bức của container ngắn hơn thời gian ứng dụng cần hoàn tất, cấu hình graceful shutdown không đạt mục đích.

Không dùng liveness như một phép kiểm tra đăng nhập toàn phần có thể thất bại do IdP ngoài chậm rồi gây restart hàng loạt. Readiness, liveness và synthetic test phục vụ các mục đích khác nhau. Synthetic test giúp đánh giá dịch vụ theo luồng thật; nó không cần trực tiếp điều khiển vòng restart của mọi node.

Sau khi node rời, theo dõi rebalance và lỗi cluster trước khi tiếp tục rút node kế tiếp. “Đã có đủ số pod Running” không đồng nghĩa cụm đã trở lại trạng thái đủ năng lực.

## 7. Runbook rolling upgrade có điểm kiểm soát

Runbook dưới đây chỉ dùng sau khi đường rolling của cặp phiên bản và topology đã được xác nhận. Nó không cấp quyền chạy trộn cho một đường nâng cấp chưa được hỗ trợ.

### 7.1 Chuẩn bị trước khi thay node đầu tiên

1. Chốt phiên bản nguồn, đích, image digest, provider, theme và cấu hình.
2. Lưu bằng chứng về khả năng tương thích và những điều kiện phải giữ trong giai đoạn chạy trộn.
3. Diễn tập với bản sao dữ liệu đại diện trong môi trường được cô lập phù hợp.
4. Xác nhận tập phục hồi trước nâng cấp, quyền lấy backup, quyền giải mã và thời gian phục hồi đã đo.
5. Kiểm tra năng lực còn lại khi mất node; chuẩn bị node tăng thêm nếu cần và kiểm tra giới hạn database.
6. Tạm hoãn những thay đổi không liên quan, như chỉnh luồng xác thực, xoay khóa hoặc đổi mapper, để tránh nhiều nguyên nhân thay đổi cùng lúc.
7. Thiết lập synthetic test cho các luồng quan trọng và ghi baseline.
8. Chốt tiêu chí tiếp tục, tạm dừng và khắc phục; thống nhất người ra quyết định.

Một node mới dùng database sản xuất có thể gây tác động trước khi nhận lưu lượng người dùng. Không khởi động nó như một phép “canary vô hại” khi chưa đánh giá migration, cluster membership và trạng thái dùng chung.

### 7.2 Cập nhật node đầu tiên

Thực hiện cách đưa node mới vào và rút node cũ phù hợp hướng dẫn của đường nâng cấp đang dùng. Một số nền tảng thêm node mới rồi rút node cũ; kế hoạch khác có thể cần rút trước. Thứ tự phải tính đến năng lực, giới hạn tài nguyên, migration và cơ chế cluster.

Sau node đầu tiên, kiểm tra:

- Node mới khởi động hoàn tất, cấu hình đúng và không có lỗi migration hoặc provider.
- Thành viên cụm ổn định; không có chuỗi gia nhập/rời bất thường.
- Không có lỗi đọc/ghi cache, timeout database hoặc cạn kết nối.
- Luồng đăng nhập và refresh hoạt động qua cả thế hệ cũ và mới trong phạm vi được hỗ trợ.
- Không phát sinh lỗi issuer, redirect, chữ ký hoặc tài nguyên theme theo từng node.
- Độ trễ và tỷ lệ lỗi vẫn nằm trong ngưỡng đã thống nhất.

Không tiếp tục chỉ vì tiến trình còn sống hoặc health endpoint trả thành công.

### 7.3 Cập nhật các node còn lại

Tiếp tục theo nhóm nhỏ đã định. Sau mỗi bước:

1. Chờ cụm ổn định và đủ năng lực.
2. Chạy kiểm tra chức năng phù hợp.
3. So sánh telemetry với baseline.
4. Ghi nhận kết quả và quyết định tiếp tục.

Không cần giữ thời gian chờ cố định quá dài nếu các điều kiện ổn định đã được đo đáng tin cậy; cũng không rút ngắn chỉ vì hết một bộ đếm thời gian khi cache hoặc database chưa ổn định.

### 7.4 Kết thúc giai đoạn chạy trộn

Xác nhận mọi node đang chạy đúng phiên bản đích và không còn workload cũ ẩn ngoài bộ điều phối chính. Kiểm tra cả job, node ở địa điểm khác hoặc quy trình tự phục hồi có thể vô tình dựng lại image cũ.

Chỉ sau đó mới thực hiện những thay đổi đã được hoãn vì yêu cầu tương thích giữa hai thế hệ, nếu kế hoạch nâng cấp cho phép. Tiếp tục theo dõi trong khoảng ổn định đã định rồi mới đóng thay đổi và cập nhật baseline.

## 8. Quan sát đúng thứ quyết định khả năng phục vụ

### 8.1 Kiểm thử chức năng

Chọn kiểm thử theo chức năng đang sử dụng:

| Luồng | Nội dung kiểm tra |
|---|---|
| OIDC authorization code | Chuyển hướng đúng, đăng nhập, đổi code thành token, kiểm tra issuer và chữ ký |
| Refresh token | Làm mới token theo policy; thử chuyển node trong phạm vi thiết kế |
| Client credentials | Client bí mật lấy token và có role/scope đúng |
| SAML | Redirect hoặc POST đúng, assertion và quan hệ tin cậy phù hợp |
| MFA | Hoàn tất bước thứ hai, thử cả người có và chưa có credential theo chính sách |
| User federation | Đăng nhập qua directory và ánh xạ dữ liệu đúng |
| Identity brokering | Chuyển sang IdP ngoài, quay về và liên kết tài khoản đúng |
| Phân quyền | Tài khoản được phép vẫn truy cập được; tài khoản thiếu quyền vẫn bị từ chối |
| Phiên và logout | Hành vi tiếp tục hoặc kết thúc phiên đúng với thiết kế đã công bố |

Kiểm tra token phải gồm nội dung bảo mật liên quan, không chỉ chữ ký. Token có chữ ký đúng nhưng role mapping sai vẫn là một lỗi nghiêm trọng.

Trong hệ thống nhiều tenant, một realm thử nghiệm không đại diện mọi realm. Chọn mẫu bao phủ các nhóm cấu hình khác nhau: realm dùng local user, realm dùng LDAP, realm dùng SAML hoặc luồng MFA riêng. Với những tenant có yêu cầu đặc biệt, cần tiêu chí kiểm tra riêng.

### 8.2 Telemetry

Theo dõi tối thiểu các nhóm sau:

- Tỷ lệ yêu cầu thành công và lỗi ở endpoint đăng nhập, token và các luồng quan trọng.
- Độ trễ theo percentile, không chỉ độ trễ trung bình.
- Lỗi theo node và theo phiên bản để phát hiện lỗi chỉ xuất hiện ở thế hệ mới.
- Kết nối database, thời gian truy vấn, khóa và timeout.
- Tình trạng cluster, rebalance, lỗi truy cập cache và tỷ lệ cache miss phù hợp.
- CPU, bộ nhớ, hàng đợi, restart và thời gian node mới thực sự sẵn sàng.
- Lỗi và độ trễ khi gọi LDAP, IdP, SMTP hoặc dịch vụ khóa.

Không coi mọi đăng nhập thất bại là lỗi nâng cấp. Sai mật khẩu, client gửi sai thông tin hoặc bị chính sách từ chối là các tình huống khác với lỗi máy chủ. Phân loại lỗi giúp không bỏ sót sự cố và cũng tránh dừng rollout chỉ vì lưu lượng thử mật khẩu tăng.

### 8.3 Ngưỡng dừng

Ngưỡng phải dựa trên baseline, mức quan trọng của hệ thống và dung lượng mẫu. Có thể đặt các nhóm điều kiện:

- **Dừng ngay:** dữ liệu bị ghi sai, quyền bị cấp sai, lỗi schema, cluster không tương thích hoặc có dấu hiệu mất credential.
- **Dừng để đánh giá:** synthetic test thất bại lặp lại, lỗi máy chủ tăng vượt ngưỡng hoặc độ trễ vượt mục tiêu.
- **Theo dõi:** dao động ngắn đã nằm trong mức cho phép và tự hồi phục sau rebalance.

Dừng rollout nghĩa là ngừng thay thêm node và đánh giá trạng thái hiện tại. Nó không mặc định có nghĩa là lập tức quay lại image cũ. Nếu node mới đã thay đổi dữ liệu không tương thích, hành động quay lại thiếu kiểm tra có thể làm tình hình xấu hơn.

## 9. Khi nào cần cửa sổ bảo trì?

Cửa sổ bảo trì phù hợp khi không thể giữ dịch vụ đúng trong giai đoạn hai thế hệ cùng hoạt động, hoặc khi năng lực và phương án vận hành không cho phép triển khai lần lượt một cách kiểm soát.

| Tình huống | Vì sao rolling không đáp ứng trong điều kiện hiện tại | Hướng xử lý |
|---|---|---|
| Đường nâng cấp yêu cầu dừng node cũ | Không được phép chạy hai thế hệ đồng thời | Lập bảo trì và làm theo thứ tự nâng cấp được hỗ trợ |
| Migration không tương thích với phiên bản cũ | Node cũ có thể đọc hoặc ghi sai sau migration | Dừng mọi writer cũ trước bước làm mất tương thích |
| Định dạng cache hoặc giao thức cluster không tương thích | Cụm có thể lỗi khi trao đổi trạng thái | Dùng quy trình chuyển đổi được hỗ trợ, có thể cần dừng toàn bộ |
| Provider tùy chỉnh đổi hợp đồng dữ liệu không tương thích | Hai thế hệ không diễn giải cùng dữ liệu đúng | Thiết kế lại thay đổi theo giai đoạn hoặc dùng bảo trì |
| Cụm chỉ có một node và không thể thêm node phù hợp | Không còn điểm phục vụ khi node dừng | Thông báo gián đoạn có kế hoạch |
| Không đủ năng lực lúc thiếu node | Các node còn lại có thể quá tải | Bổ sung năng lực, giảm tải có kế hoạch hoặc chọn bảo trì |
| Thay đổi topology yêu cầu ngắt trạng thái dùng chung | Không thể duy trì tính nhất quán trong quá trình chuyển | Diễn tập và thực hiện cửa sổ chuyển đổi |
| Yêu cầu ứng phó lộ khóa hoặc xâm nhập | Cần ngăn thế hệ hoặc vật liệu bị ảnh hưởng tiếp tục phục vụ | Kết hợp khống chế sự cố, thay khóa và phục hồi theo kế hoạch |
| Chưa có bằng chứng về khả năng chạy trộn | Chưa biết điều kiện an toàn có tồn tại hay không | Làm rõ hoặc chọn phương án bảo trì đã được kiểm chứng |

Cửa sổ bảo trì không làm mọi rủi ro tự biến mất. Nó giúp loại bỏ việc hai thế hệ cùng ghi và tạo khoảng thời gian kiểm soát migration, nhưng vẫn cần backup hợp lệ, kiểm thử, kế hoạch quay lui và khả năng truy cập khẩn cấp.

Một thay đổi có thể được tách theo giai đoạn để giảm nhu cầu bảo trì, chẳng hạn chuẩn bị provider tương thích cả dữ liệu cũ và mới trước khi chuyển định dạng. Tuy nhiên, chỉ dùng thiết kế đó sau khi đã kiểm chứng hợp đồng đọc/ghi hai chiều và cơ chế chuyển đổi. Không tự sửa schema nội bộ của Keycloak như một cách né yêu cầu nâng cấp.

## 10. Tổ chức cửa sổ bảo trì

### 10.1 Công bố đúng phạm vi ảnh hưởng

Khi Keycloak ngừng phục vụ, đăng nhập mới, refresh token và những thao tác cần gọi Keycloak có thể bị gián đoạn. Một ứng dụng xác minh access token tại chỗ có thể tiếp tục xử lý yêu cầu với token chưa hết hạn theo chính sách của nó. Vì vậy, tác động không nhất thiết giống nhau giữa mọi ứng dụng.

Cần xác định trước:

- Những hệ thống cần đăng nhập hoặc refresh liên tục.
- Service account và tác vụ nền nào sẽ gặp lỗi lấy token.
- Ứng dụng nào có retry/backoff phù hợp, ứng dụng nào dễ tạo làn sóng thử lại.
- Những phiên nào dự kiến tiếp tục và những phiên nào có thể phải đăng nhập lại.
- Cách hiển thị thông báo và thời điểm mở lại dịch vụ.

Không tắt xác minh token, bỏ kiểm tra quyền hoặc kéo dài thời hạn token tùy tiện để che gián đoạn. Mọi thay đổi policy phải được đánh giá và quản lý như một thay đổi bảo mật riêng.

### 10.2 Chuẩn bị trước giờ bắt đầu

Tải sẵn artifact, kiểm tra digest, chuẩn bị cấu hình và xác minh quyền cần thiết. Có thể thực hiện các hoạt động backup trước cửa sổ theo cơ chế được hỗ trợ, nhưng mốc dữ liệu dùng quay lui cần được chốt rõ so với lúc dừng ghi.

Chuẩn bị môi trường không có nghĩa là khởi động trước phiên bản mới trỏ vào database sản xuất khi chưa đến bước được phép. Phải tách bước kéo image và kiểm tra artifact khỏi bước chạy tiến trình có thể migration.

### 10.3 Dừng ghi và chốt mốc phục hồi

Trong kế hoạch có dừng toàn bộ:

1. Ngăn yêu cầu mới theo cơ chế đã định và xử lý các yêu cầu đang chạy.
2. Dừng các node Keycloak cũ và những writer liên quan theo phạm vi thay đổi.
3. Xác nhận không còn node cũ tự khởi động lại bởi cơ chế tự phục hồi hoặc lịch chạy khác.
4. Chốt backup hoặc mốc phục hồi nhất quán theo cơ chế database.
5. Ghi mốc thời gian, phiên bản và các artifact liên quan.

Chặn lưu lượng ở load balancer chưa đủ để bảo đảm không còn ghi. Tiến trình cũ, tác vụ nền hoặc người quản trị vẫn có thể tạo thay đổi tùy hệ thống. Ngược lại, không cần dừng database chỉ để dừng writer nếu quy trình backup và nâng cấp không yêu cầu điều đó.

### 10.4 Migration và khởi động phiên bản đích

Thực hiện migration theo quy trình chính thức áp dụng cho đường nâng cấp cụ thể. Kiểm soát tiến trình nào được chạy migration và cách theo dõi hoàn tất. Không khởi chạy nhiều quy trình không được điều phối rồi trông chờ chúng tự giải quyết mọi trường hợp.

Khởi động các node đích với artifact và cấu hình đã chốt. Giữ lưu lượng người dùng ngoài hệ thống cho đến khi kiểm tra kỹ thuật và chức năng đạt. Đọc log để phát hiện provider thiếu, tham số không còn phù hợp, lỗi schema, truststore hoặc kết nối ngoài.

### 10.5 Mở dịch vụ và theo dõi

Trước khi mở lại:

- Xác nhận hostname, issuer, metadata và khóa đúng.
- Thử đăng nhập, refresh, MFA, federation và quyền bằng các mẫu đã chọn.
- Kiểm tra theme, redirect và các luồng khôi phục tài khoản phù hợp.
- Kiểm tra session theo chính sách mong đợi.
- Xác nhận cluster ổn định và không có node cũ.

Mở lưu lượng theo cách có thể quan sát, sau đó theo dõi tải thử lại của client và việc làm ấm cache. Dịch vụ có thể quá tải ngay sau bảo trì dù đã chạy tốt trong kiểm tra ít tải.

## 11. Rollback phải xét cả dữ liệu

### 11.1 Ba mức quay lui

| Mức | Khi nào có thể phù hợp | Điều phải xác minh |
|---|---|---|
| Quay lại artifact/cấu hình cũ | Trạng thái dữ liệu và cluster vẫn được phiên bản cũ hỗ trợ | Không có thay đổi dữ liệu hoặc feature làm mất tương thích |
| Khắc phục trên phiên bản mới | Lỗi có thể sửa nhanh trong giới hạn rủi ro đã chấp nhận | Bản sửa, phạm vi ảnh hưởng và khả năng kiểm tra |
| Phục hồi tập dữ liệu trước nâng cấp | Không thể dùng dữ liệu hiện tại với phiên bản cần quay lại | Dừng mọi writer, khôi phục dữ liệu và artifact khớp nhau, xử lý dữ liệu mất |

Rollback deployment trong nền tảng điều phối thường chỉ thay image hoặc cấu hình. Nó không tự hoàn tác migration database. Không dùng nút rollback của nền tảng như bằng chứng rằng Keycloak đã hỗ trợ downgrade.

### 11.2 Mốc không thể quay lại chỉ bằng image

Phải xác định những mốc như:

- Node mới bắt đầu migration.
- Dữ liệu được ghi theo định dạng mà node cũ không hiểu.
- Feature mới được bật và tạo trạng thái bền vững.
- Provider thay đổi credential hoặc dữ liệu người dùng.
- Khóa hoặc secret được xoay đồng thời với đợt nâng cấp.

Sau các mốc đó, quay lại có thể cần phục hồi dữ liệu hoặc một kế hoạch chuyển đổi riêng. Backup trước nâng cấp là điều kiện hỗ trợ phương án phục hồi, nhưng không làm mất đi chi phí dừng dịch vụ và mất dữ liệu phát sinh sau mốc backup.

### 11.3 Dữ liệu phát sinh sau nâng cấp

Nếu đã mở dịch vụ phiên bản mới rồi mới phát hiện lỗi, có thể đã có người dùng mới, mật khẩu đổi, quyền bị thu hồi hoặc tài khoản bị khóa. Phục hồi backup cũ có thể làm mất các thay đổi này và làm sống lại quyền đã bị thu hồi.

Vì vậy, runbook phải có cách nhận diện, đối chiếu và áp dụng lại các thay đổi bảo mật quan trọng theo khả năng của hệ thống. Không hứa hợp nhất mọi bản ghi từ hai database chỉ bằng một thao tác import chung. Credential, session, liên kết người dùng và khóa có quan hệ cần xử lý đúng ngữ nghĩa.

Nếu phiên bản cũ hoặc khóa cũ liên quan đến lỗ hổng đang bị khai thác, quay lui về chúng có thể không được chấp nhận. Khi đó phải ưu tiên phương án khắc phục, cô lập hoặc phục hồi an toàn đã được đội ứng phó quyết định.

## 12. Blue-green có thay thế được cửa sổ bảo trì không?

Blue-green có thể giúp chuẩn bị môi trường đích và chuyển lưu lượng nhanh, nhưng không tự giải quyết tính tương thích dữ liệu.

### 12.1 Hai cụm dùng chung database

Nếu cụm xanh chạy phiên bản cũ và cụm mới chạy phiên bản đích cùng truy cập một database, hệ thống vẫn có hai thế hệ đọc và ghi chung dữ liệu. Tách load balancer hoặc tên deployment không loại bỏ nguy cơ migration và định dạng dữ liệu không tương thích.

Cụm mới có thể tác động database ngay khi khởi động dù chưa được nhận lưu lượng. Vì vậy, blue-green dùng chung database vẫn phải tuân thủ điều kiện của đường nâng cấp.

### 12.2 Hai cụm dùng hai database

Sao chép database rồi chạy hai cụm riêng tạo ra câu hỏi về dữ liệu phát sinh sau lúc sao chép:

- Ai là writer chính?
- Làm sao giữ mật khẩu, quyền, phiên và tài khoản mới nhất quán?
- Chuyển lưu lượng trong lúc người dùng ở giữa luồng đăng nhập như thế nào?
- Khi quay lại, dữ liệu được ghi ở cụm mới có mất không?
- Issuer, khóa ký và metadata được quản lý thế nào để ứng dụng xác minh đúng?

Nếu không có cơ chế chuyển dữ liệu được hỗ trợ và đã kiểm chứng, thường cần một giai đoạn dừng ghi để chốt dữ liệu và chuyển đổi. Không tự áp dụng dual write vào hai database Keycloak như một giải pháp chung.

Blue-green là một kỹ thuật triển khai. Điều kiện nhất quán dữ liệu, quan hệ tin cậy và phương án quay lui vẫn phải được giải quyết riêng.

## 13. Ước lượng thời gian bảo trì

Một ước lượng có ích nên tách các giai đoạn:

```text
Thời gian cửa sổ dự kiến
    = thời gian rút lưu lượng và dừng writer
    + thời gian chốt mốc phục hồi
    + thời gian migration
    + thời gian khởi động và ổn định
    + thời gian kiểm tra trước mở dịch vụ
    + khoảng dự phòng theo kết quả diễn tập
```

Ngoài tổng thời gian, cần có hạn chót ra quyết định. Nếu đến mốc đó kiểm tra chưa đạt, chuyển sang phương án đã định thay vì tiếp tục thử không giới hạn.

Ví dụ minh họa sau chỉ là số đo giả định từ một lần diễn tập:

| Công đoạn | Thời gian đo được |
|---|---:|
| Rút lưu lượng, hoàn tất yêu cầu và dừng node | 4 phút |
| Chốt và xác minh mốc phục hồi | 6 phút |
| Migration | 8 phút |
| Khởi động và ổn định cụm | 7 phút |
| Kiểm tra chức năng | 10 phút |
| Tổng thao tác chính | 35 phút |

Không thể từ bảng này kết luận cửa sổ 35 phút là đủ. Còn cần dự phòng biến động và thời gian thực hiện phương án thất bại. Nếu restore dữ liệu mất 40 phút, quyết định quay lui ở phút 34 trong cửa sổ 45 phút đã không còn phù hợp với cam kết ban đầu.

Đo với khối lượng dữ liệu và artifact đại diện, bao gồm lấy backup, truy xuất secret và quyền vận hành. Một lần thử trên database rất nhỏ thường đánh giá thấp thời gian migration và restore.

## 14. Hai tình huống ra quyết định

### 14.1 Có đủ điều kiện rolling

Một cụm có bốn node, đường nâng cấp chính xác đã được xác nhận hỗ trợ chạy trộn trong topology đang dùng. Kiểm tra cho thấy schema, cache, provider và cấu hình đáp ứng các điều kiện. Tải lúc triển khai nằm trong giới hạn khi thiếu một node. Diễn tập đã thử đăng nhập OIDC, SAML, MFA và refresh khi luồng chuyển node.

Đội vận hành có thể triển khai lần lượt, bắt đầu từ một node, quan sát rồi tiếp tục. Họ giữ những feature mới chưa cần thiết ở trạng thái chưa bật cho đến khi mọi node đã nâng cấp, theo điều kiện của đường nâng cấp. Backup và phương án thất bại vẫn phải sẵn sàng.

### 14.2 Runtime hỗ trợ nhưng provider chưa tương thích

Một cụm ba node có đường nâng cấp runtime phù hợp, nhưng provider tùy chỉnh sẽ chuyển dữ liệu credential sang định dạng mà provider cũ không đọc được. Trong thử nghiệm, người dùng được node mới xử lý có thể lỗi khi yêu cầu tiếp theo tới node cũ.

Việc tăng replica hoặc bật sticky session không giải quyết đầy đủ vấn đề. Có hai hướng:

1. Thiết kế một chuỗi phiên bản provider tương thích cả định dạng cũ và mới, kiểm thử chuyển đổi và chỉ bỏ hỗ trợ cũ sau khi kết thúc giai đoạn chuyển tiếp.
2. Nếu chưa có chuỗi tương thích đó, dùng cửa sổ bảo trì, dừng mọi writer cũ, chuyển đổi và khởi động toàn bộ với provider mới, đồng thời chuẩn bị phương án dữ liệu khi thất bại.

Kết luận phải dựa trên toàn bộ tập triển khai. Khả năng rolling của lõi Keycloak là một điều kiện cần trong trường hợp này, chưa phải điều kiện đủ.

## 15. Bài tập áp dụng

Bạn có một cụm Keycloak phục vụ ba nhóm tenant: người dùng cục bộ có MFA, nhân viên đăng nhập qua LDAP và đối tác dùng SAML. Cụm có bốn node, theme riêng và một provider tùy chỉnh. Hãy chuẩn bị quyết định nâng cấp gồm:

1. Danh sách bằng chứng cần có để xác nhận đường rolling giữa hai phiên bản cụ thể.
2. Bảng tương thích của database, cache, session, provider, theme và cấu hình.
3. Phép tính năng lực khi thiếu node và những phép đo còn cần thực hiện.
4. Kịch bản đăng nhập đang dở, refresh token và quyền bị từ chối khi yêu cầu chuyển giữa hai thế hệ.
5. Runbook có điểm dừng sau node đầu tiên, các ngưỡng lỗi và người được quyền quyết định.
6. Phương án bảo trì nếu provider không tương thích, bao gồm mốc dừng ghi, backup và kiểm tra trước mở dịch vụ.
7. Phương án xử lý nếu node mới đã migration database nhưng kiểm thử chức năng thất bại.

Một thiết kế đạt yêu cầu phải nêu rõ khi nào được chạy trộn, trạng thái nào cần giữ tương thích, khi nào phải dừng và dữ liệu nào có thể mất khi quay lui. Đó là cơ sở để chọn rolling update hoặc cửa sổ bảo trì cho từng thay đổi cụ thể.


