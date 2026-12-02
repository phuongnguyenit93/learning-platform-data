# Phân biệt chế độ phát triển với cấu hình sản xuất

Keycloak có chế độ giúp khởi động nhanh để học và phát triển, nhưng một lần đăng nhập thành công trong chế độ đó chưa chứng minh hệ thống đã sẵn sàng phục vụ thực tế. Môi trường sản xuất cần địa chỉ công bố ổn định, dữ liệu bền vững, bảo vệ kết nối, quản trị có kiểm soát và khả năng phục hồi khi thành phần gặp lỗi.

Bài học phân biệt lệnh chạy ở chế độ phát triển với một cấu hình sản xuất hoàn chỉnh. Người học sẽ biết thành phần nào được đơn giản hóa trong lab, vì sao không nên giữ nguyên các lựa chọn đó khi đưa hệ thống lên mạng dùng chung và cách chuyển từng bước sang môi trường kiểm chứng gần thực tế.

## 1. Chế độ chạy và môi trường triển khai là hai khái niệm

**Chế độ chạy** là cách Keycloak khởi động với một tập hành vi và yêu cầu cấu hình. **Môi trường triển khai** là toàn bộ hệ thống xung quanh: proxy, database, secret, mạng, giám sát và quy trình vận hành.

Một số hệ quả quan trọng:

- Môi trường có tên `production` vẫn có thể chạy nhầm bằng `start-dev`.
- Môi trường staging có thể và nên chạy theo cách đủ gần cấu hình sản xuất để kiểm tra những thuộc tính cần thiết.
- Chạy bằng `start` chưa tự tạo database dự phòng, sao lưu hoặc phân quyền đúng cho client.
- Bổ sung HTTPS vào một lab chạy chế độ phát triển không tự hoàn tất mọi yêu cầu sản xuất.

```mermaid
flowchart LR
    Dev[Lab: ưu tiên hiểu và thử nhanh]
    Stage[Staging: cấu hình gần sản xuất]
    Prod[Sản xuất: phục vụ và vận hành có cam kết]
    Dev -->|Cố định địa chỉ, dữ liệu và cấu hình| Stage
    Stage -->|Kiểm chứng tải, lỗi và phục hồi| Prod
```

Mục đích của lab là quan sát được một cơ chế. Mục đích của staging là kiểm chứng mô hình triển khai. Mục đích của sản xuất còn bao gồm duy trì dịch vụ và kiểm soát thay đổi trong thời gian dài.

## 2. `start-dev` thuận tiện ở điểm nào?

Keycloak cung cấp lệnh `start-dev` cho phát triển. Chế độ này đơn giản hóa việc khởi động, thường với các mặc định phù hợp cho một node, HTTP và lưu trữ phát triển theo phiên bản đang dùng.

Ví dụ với bản phân phối dạng archive trên Windows:

```powershell
.\bin\kc.bat start-dev --http-host=127.0.0.1 --http-port=8080
```

Trên hệ thống dùng shell kiểu Unix:

```bash
./bin/kc.sh start-dev --http-host=127.0.0.1 --http-port=8080
```

Các lệnh chỉ minh họa việc chạy một tiến trình lab trên loopback. Cần thực hiện trong đúng thư mục phân phối đã chuẩn bị và không chạy đè lên một instance đang dùng cùng tài nguyên.

Giới hạn ở `127.0.0.1` giúp dịch vụ lab không vô tình lắng nghe trên mọi giao diện mạng của máy cá nhân. Nếu cần truy cập từ một máy khác, phải thiết kế phạm vi mạng và bảo vệ kết nối có chủ đích, thay vì chỉ mở cổng cho toàn bộ mạng.

### 2.1. Những đơn giản hóa phải được nhận diện

Tùy phiên bản, chế độ phát triển có thể ưu tiên:

- Cho phép HTTP để bắt đầu nhanh.
- Kiểm tra hoặc xác định hostname linh hoạt hơn cấu hình sản xuất.
- Dùng database phát triển đi kèm khi chưa cấu hình database ngoài.
- Dùng cách quản lý cache thuận tiện cho một node.
- Tối ưu trải nghiệm sửa giao diện hoặc thử cấu hình thay vì tạo một bản triển khai cố định.

Không nên dùng bài học như bảng cam kết mặc định cho mọi phiên bản. Khi thực hành, cần đọc cấu hình hiệu lực và thông báo khởi động của chính phiên bản đã chọn.

Database phát triển cũng không đồng nghĩa với “mọi thứ chỉ nằm trong RAM”. Một chế độ lưu file có thể giữ dữ liệu qua restart nếu file còn tồn tại, nhưng điều đó không khiến nó trở thành thiết kế database sản xuất phù hợp.

## 3. `start` có ý nghĩa gì?

Lệnh `start` dùng để khởi động theo chế độ sản xuất. Nó cần được kết hợp với các cấu hình cần thiết của triển khai: database, hostname, HTTPS hoặc mô hình TLS tại proxy và những thiết lập vận hành khác.

Ví dụ về hình thức lệnh:

```text
kc start <các tùy chọn đã được cấu hình và kiểm chứng>
```

Đây là mô tả dạng lệnh, không phải một cấu hình có thể sao chép rồi coi là hoàn chỉnh.

Trong một môi trường thiếu hostname hoặc cấu hình HTTPS phù hợp, server có thể từ chối khởi động hoặc yêu cầu bổ sung cấu hình theo phiên bản. Khi đó, cần đọc đúng nguyên nhân và cấu hình thành phần còn thiếu. Đổi lại thành `start-dev` chỉ để vượt qua kiểm tra không giải quyết yêu cầu của triển khai thực tế.

### 3.1. `start --optimized` không phải một cấp độ bảo mật

Một quy trình triển khai có thể chuẩn bị trước bản build hoặc image với các tùy chọn ở thời điểm build, rồi khởi động bằng `start --optimized` theo cách được phiên bản hỗ trợ.

Ý nghĩa chính là sử dụng bản đã chuẩn bị và tránh thực hiện lại một số công việc build trong lúc khởi động. Cờ này không tự:

- Mã hóa kết nối.
- Giới hạn quyền quản trị.
- Tạo bản sao database.
- Bảo vệ client secret.
- Kiểm tra đúng audience trong API.

Tính an toàn và khả năng vận hành đến từ toàn bộ cấu hình, không phải tên một cờ khởi động.

## 4. So sánh theo từng thành phần

| Thành phần | Lab phát triển thường đơn giản hóa | Cấu hình sản xuất cần xác định |
| --- | --- | --- |
| Địa chỉ công bố | Đổi giữa localhost, IP và hostname để thử | Hostname và issuer ổn định, nhất quán với client và API |
| HTTPS | Có thể dùng HTTP trên phạm vi lab phù hợp | Kết nối được bảo vệ theo topology và ranh giới tin cậy |
| Database | Database phát triển hoặc dữ liệu dễ tạo lại | Database được hỗ trợ, dung lượng và khả năng phục hồi phù hợp |
| Cache và cụm | Một node, ít yêu cầu phối hợp | Topology, khám phá node, kết nối cụm và hành vi mất node |
| Secret | Credential tạm cho máy cá nhân | Kho secret, quyền truy cập, luân chuyển và truy vết |
| Quản trị | Có thể dùng cùng địa chỉ lab | Phạm vi tiếp cận quản trị được kiểm soát |
| Tài khoản | User giả, mật khẩu lab | Quy trình vòng đời danh tính, MFA và khôi phục |
| Quan sát | Xem log bằng tay | Chỉ số, cảnh báo, sự kiện và quy trình điều tra |
| Triển khai | Chạy trực tiếp hoặc dựng lại tùy lúc | Phiên bản cố định, cấu hình lặp lại được, kiểm soát thay đổi |
| Phục hồi | Có thể tạo lại realm để học | Backup, restore và mục tiêu phục hồi đã kiểm chứng |

Các cột không có nghĩa lab phải bỏ qua mọi biện pháp bảo vệ. Có thể bổ sung từng thuộc tính sản xuất vào lab để học đúng một vấn đề, chẳng hạn TLS hoặc database failover.

## 5. Hostname và issuer phải chuyển từ tùy tiện sang ổn định

Trong lab, người học có thể mở Keycloak bằng `localhost`, IP hoặc một tên `.test`. Nhưng client OIDC và resource server dựa vào issuer như một định danh tin cậy.

Ví dụ:

```text
Lab:
https://id.auth-lab.test:8443/realms/learning-lab

Sản xuất:
https://identity.example.com/realms/workforce
```

Hai issuer là hai giá trị khác nhau. Chuyển môi trường cần cập nhật hợp đồng của ứng dụng theo kế hoạch, không chỉ đổi địa chỉ proxy phía trước.

Cần kiểm tra:

- Metadata discovery công bố đúng issuer.
- Authorization endpoint và token endpoint dùng địa chỉ bên ngoài đúng.
- Redirect URI được đăng ký chính xác cho từng môi trường.
- API chỉ tin những issuer dự kiến và đúng audience của mình.
- Không có địa chỉ container hoặc cổng nội bộ xuất hiện ngoài thiết kế.

Không sửa API thành chấp nhận mọi issuer có cùng tên miền gốc để tránh cập nhật cấu hình. Với hệ thống nhiều realm, mỗi issuer được phép phải có một quyết định tin cậy rõ ràng.

## 6. HTTPS trong sản xuất phụ thuộc topology

Có hai mô hình phổ biến:

### 6.1. Keycloak trực tiếp phục vụ HTTPS

Keycloak sử dụng chứng chỉ và khóa riêng trên listener HTTPS. Triển khai phải quản lý cách cung cấp secret, gia hạn chứng chỉ và quyền đọc khóa riêng.

### 6.2. Reverse proxy kết thúc TLS

Client kết nối HTTPS tới reverse proxy. Proxy chuyển tiếp tới Keycloak qua một chặng mạng được bảo vệ theo thiết kế; chặng đó có thể dùng TLS lại hoặc một cơ chế phù hợp với ranh giới tin cậy của tổ chức.

Trong trường hợp cho phép HTTP giữa proxy và backend, cần cấu hình có chủ đích và hạn chế nguồn kết nối. Điều này khác với việc mở Keycloak HTTP trực tiếp ra Internet.

Các yêu cầu chung:

- Keycloak hiểu đúng hostname và scheme công khai.
- Chỉ tin header chuyển tiếp từ proxy được phép.
- Proxy xử lý các header do người gọi bên ngoài cung cấp theo chính sách an toàn.
- Không có đường gọi thẳng backend để bỏ qua kiểm soát biên.
- Chứng chỉ và tên đích được xác minh ở những chặng sử dụng TLS.

Một lệnh `start` kết hợp với cấu hình proxy sai vẫn có thể tạo redirect sai, cookie không đúng hoặc lỗi issuer. Phải kiểm tra hành vi bên ngoài, không chỉ trạng thái tiến trình đã chạy.

## 7. Dữ liệu bền vững cần một thiết kế riêng

Lab có thể chấp nhận tạo lại user và client. Sản xuất thường không thể chấp nhận mất dữ liệu đó sau khi thay container hoặc ổ đĩa gặp lỗi.

### 7.1. Chọn database được hỗ trợ

Sử dụng một loại database và phiên bản được Keycloak hỗ trợ cho bản triển khai đã chọn. Những yếu tố cần tính gồm:

- Độ trễ đọc và ghi.
- Dung lượng dữ liệu và tốc độ tăng trưởng.
- Tổng connection pool của mọi node.
- Khả năng failover và thời gian gián đoạn chấp nhận được.
- Tính tương thích khi nâng cấp schema.

Chuyển từ database phát triển sang database ngoài là một công việc quản lý dữ liệu. Không giả định đổi một biến cấu hình sẽ tự chuyển toàn bộ realm, user và credential đúng cách.

### 7.2. Volume không thay thế backup

Một volume bền vững có thể giúp dữ liệu sống qua lần thay tiến trình, nhưng vẫn có thể bị hỏng, xóa nhầm hoặc mã hóa bởi sự cố. Backup cần độc lập với trạng thái chạy hiện tại và phải được kiểm tra phục hồi.

Kế hoạch phục hồi còn cần xét:

- Cấu hình triển khai.
- Secret kết nối và credential hệ thống.
- Kho khóa bên ngoài nếu được sử dụng.
- Phiên bản phần mềm tương thích với dữ liệu.
- Những phụ thuộc như LDAP hoặc identity provider bên ngoài.

Bản export realm có thể phục vụ một mục đích cấu hình nhất định, nhưng không mặc nhiên là bản sao lưu đầy đủ của database và mọi trạng thái cần phục hồi.

## 8. Một node chạy được chưa chứng minh cụm chịu lỗi

Trong lab một node, trạng thái có thể chỉ cần được xử lý trong một tiến trình. Khi có nhiều node, cần thiết kế việc dùng chung database, khám phá thành viên và giao tiếp cache/cluster.

Các node không được dùng database độc lập rồi kỳ vọng load balancer sẽ hợp nhất danh tính của chúng. Cụm cũng cần tài nguyên dự phòng để các node còn lại tiếp nhận tải khi một node mất.

Sticky session có thể giảm một số chi phí truy cập trạng thái qua mạng, nhưng không thay thế việc bảo toàn và truy cập trạng thái đúng topology.

Khả năng sống sót của phiên phụ thuộc từng loại phiên và chế độ lưu trữ:

- Phiên được lưu bền vững có thể có khả năng khôi phục theo thiết kế.
- Trạng thái chỉ tồn tại trong bộ nhớ có thể mất khi không còn bản sao.
- Authentication session đang diễn ra và user session đã hoàn tất có thể có hành vi khác nhau.

Không dùng một lần restart lab để kết luận mọi phiên trong sản xuất sẽ luôn tồn tại hoặc luôn bị xóa. Cần kiểm tra đúng phiên bản và cấu hình sẽ triển khai.

## 9. Credential và danh tính phải tách theo môi trường

Không chuyển nguyên các giá trị lab sang sản xuất:

```text
Mật khẩu quản trị thử nghiệm
Client secret đã xuất hiện trong ví dụ hoặc lịch sử terminal
Khóa ký của một môi trường chia sẻ không được kiểm soát
Tài khoản người dùng giả
Token hoặc cookie được lưu để debug
```

Credential khởi tạo quản trị chỉ giải quyết bước bắt đầu vận hành. Sau đó cần quản lý người sở hữu, quyền hạn, MFA, khả năng khôi phục và thu hồi quyền theo quy trình của tổ chức.

Đối với tự động hóa, mỗi công cụ nên có danh tính và quyền phù hợp. Một service account tạo user không mặc nhiên cần toàn quyền quản trị nền tảng.

Trong cấu hình và pipeline:

- Lấy secret từ cơ chế được phép.
- Hạn chế người và workload có quyền đọc.
- Tránh ghi secret vào log, image hoặc kho mã nguồn.
- Có cách luân chuyển mà không phải thay đổi thủ công không kiểm soát trên mọi node.

## 10. Quyền của client và user cũng phải được kiểm chứng

Chế độ sản xuất không tự sửa một client có wildcard redirect quá rộng hoặc một API bỏ qua kiểm tra audience.

Trước khi triển khai, xem lại các đối tượng danh tính:

| Đối tượng | Câu hỏi kiểm tra |
| --- | --- |
| Client trình duyệt | Có dùng Authorization Code và PKCE phù hợp không? |
| Client giữ secret | Secret có nằm ở backend được kiểm soát không? |
| Client máy gọi máy | Có danh tính và quyền đúng chức năng không? |
| Redirect URI | Có giới hạn ở địa chỉ thực sự thuộc ứng dụng không? |
| Web Origins | Có đúng origin cần thiết thay vì mở rộng để hết lỗi không? |
| User và group | Ai được cấp quyền, bằng quy trình nào và thu hồi thế nào? |
| API | Có kiểm tra issuer, audience, thời hạn và quyền tài nguyên không? |
| Admin | Có giới hạn phạm vi mạng, quyền và yêu cầu xác thực phù hợp không? |

Các thiết lập này cần được kiểm tra ở từng môi trường. Client dùng cho lab không nên trở thành client tích hợp mọi ứng dụng của tổ chức chỉ vì đã đăng nhập thành công một lần.

## 11. Tạo một môi trường staging có giá trị

Staging nên tương đồng với sản xuất ở những thuộc tính cần kiểm chứng. Không nhất thiết có cùng số người dùng hay cùng công suất, nhưng phải đủ đại diện cho các ràng buộc quan trọng.

Một kế hoạch chuyển từ lab có thể theo thứ tự:

1. **Cố định phiên bản.** Chọn bản Keycloak và image cụ thể đã kiểm tra, tránh phụ thuộc một nhãn thay đổi tùy thời điểm.
2. **Chuẩn hóa cấu hình.** Tách giá trị thay đổi theo môi trường khỏi mã và ghi nhận cách cung cấp secret.
3. **Thiết lập database.** Dùng loại database, kết nối và quy trình schema tương ứng với kế hoạch triển khai.
4. **Cố định URL công khai.** Hoàn thiện hostname, HTTPS, proxy và metadata discovery.
5. **Tách quản trị.** Kiểm tra mọi đường vào Admin Console, Admin REST API và backend.
6. **Thiết lập cụm nếu cần.** Kiểm tra topology và mất node với tải đại diện.
7. **Bổ sung quan sát.** Có log, metric và cảnh báo giúp phân biệt lỗi ứng dụng, database và nguồn danh tính bên ngoài.
8. **Diễn tập phục hồi.** Khôi phục dữ liệu vào môi trường phù hợp và xác nhận đăng nhập cùng các phụ thuộc.

Không dùng dữ liệu sản xuất chưa được phép hoặc chưa xử lý phù hợp chỉ để staging “giống thật”. Dữ liệu giả vẫn có thể mô phỏng nhiều dạng tải và luồng nghiệp vụ cần kiểm chứng.

## 12. Bài tập quan sát sự khác nhau

Thực hiện trên một môi trường lab riêng, có thể tạo lại và không dùng chung database với hệ thống đang phục vụ.

### Phần A: ghi nhận lab phát triển

Khởi động một instance bằng `start-dev` theo phạm vi kết nối đã chọn. Ghi lại:

- Lệnh và cấu hình khởi động.
- Địa chỉ và cổng đang lắng nghe.
- Loại lưu trữ đang dùng.
- URL được trả về trong discovery.
- Cảnh báo khởi động liên quan đến mục đích phát triển.

Không ghi password hoặc token vào báo cáo.

### Phần B: lập cấu hình sản xuất cho cùng mục tiêu đăng nhập

Dừng instance lab trước khi thay đổi cách chạy. Chuẩn bị một bộ cấu hình riêng cho chế độ sản xuất và chỉ dùng dữ liệu dành cho thử nghiệm.

Đối chiếu những gì cần thêm: database, hostname, TLS hoặc proxy, secret, health/readiness và cách lưu cấu hình. Nếu tiến trình không khởi động, dùng lỗi để xác định yêu cầu còn thiếu thay vì tắt dần mọi kiểm tra.

### Phần C: quan sát từ phía client

Khi môi trường mới đã hoạt động:

1. Gọi discovery bằng HTTP client có xác minh chứng chỉ.
2. Kiểm tra issuer và các endpoint.
3. Đăng nhập bằng user thử nghiệm qua client đã đăng ký.
4. Kiểm tra redirect và token response.
5. Kiểm tra API từ chối token sai issuer hoặc audience theo hợp đồng.
6. Kiểm tra nguồn mạng không được phép không truy cập được quản trị hoặc backend.

Bài tập không kết thúc ở trạng thái “container đang chạy”. Kết quả cần là một luồng đã kiểm chứng từ địa chỉ công khai đến xử lý danh tính đúng cấu hình.

## 13. Dấu hiệu của một cấu hình chưa sẵn sàng sản xuất

Những dấu hiệu cần xử lý gồm:

- Lệnh triển khai vẫn dùng `start-dev`.
- Địa chỉ công bố thay đổi theo cách người gọi truy cập.
- Database phát triển được giữ chỉ vì chưa có thời gian thiết kế lưu trữ.
- Backend, metrics hoặc giao tiếp cụm mở cho phạm vi rộng ngoài nhu cầu.
- Credential mặc định hoặc credential lab còn được sử dụng.
- Không biết tổng số kết nối database khi tăng replica.
- Chưa từng thử phục hồi từ backup.
- Không biết phiên và token đã cấp sẽ ra sao khi mất node hoặc database failover.
- API chấp nhận token chỉ sau khi giải mã JSON mà không xác minh đầy đủ.
- Tắt kiểm tra chứng chỉ, issuer hoặc redirect để giải quyết lỗi tích hợp.

Mỗi dấu hiệu tương ứng với một thiếu sót cụ thể cần giải quyết. Việc thêm CPU hoặc chuyển tên môi trường thành `prod` không thay đổi các thuộc tính đó.

## 14. Tiêu chí nhận biết sự chuyển đổi đã đúng hướng

Người học cần giải thích được:

- Vì sao `start-dev` phù hợp với một số mục tiêu lab.
- Lệnh chạy chế độ sản xuất đang nhận cấu hình từ đâu.
- Hostname, issuer và ranh giới TLS nào đã được thống nhất.
- Dữ liệu và secret được lưu, sao lưu, phục hồi thế nào.
- Cụm phản ứng ra sao khi một node mất.
- Ai có quyền quản trị và ai có thể tiếp cận endpoint quản trị.
- Bằng chứng nào xác nhận đăng nhập, cấp token và xác minh API đúng.

Sự khác biệt quan trọng nằm ở những giả định đã được thay bằng cấu hình và bằng chứng vận hành. Lab giúp hiểu cơ chế; cấu hình sản xuất cần làm cho cơ chế đó hoạt động ổn định, có thể phục hồi và được kiểm soát trong điều kiện thực tế.