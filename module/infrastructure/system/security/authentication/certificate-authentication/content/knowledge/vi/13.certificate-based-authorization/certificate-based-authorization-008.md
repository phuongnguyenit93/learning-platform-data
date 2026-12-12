# Điều chỉnh quyền khi phiên TLS hoặc kết nối ứng dụng vẫn còn tồn tại

mTLS xác minh danh tính peer khi thiết lập kết nối TLS. Sau khi handshake thành công, kết nối có thể tiếp tục tồn tại trong nhiều phút, nhiều giờ hoặc lâu hơn. Trong thời gian đó, quyền của principal có thể thay đổi: tài khoản bị khóa, workload đổi nhiệm vụ, hợp đồng đối tác kết thúc, quyền trên tenant bị thu hồi hoặc tài nguyên chuyển chủ sở hữu.

**Thay đổi quyền không tự động làm kết nối TLS đang mở biến mất.** TLS bảo vệ kênh và duy trì ngữ cảnh xác thực của phiên; authorization quyết định principal còn được phép thực hiện hành động nào trên tài nguyên. Vì vậy, hệ thống phải có cơ chế đưa thay đổi chính sách vào các kết nối và request đang tồn tại, đồng thời xác định khi nào cần từ chối request, kết thúc stream, đóng kết nối hoặc yêu cầu xác thực lại.

Bài học này trình bày cách quản lý quyền động trong kết nối dài hạn, phân biệt trạng thái TLS với trạng thái principal, kiểm soát cache authorization, xử lý kết nối multiplexing và session resumption, cùng các chiến lược thu hồi và kiểm thử. Nội dung thuộc phạm vi security chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Vì sao quyền có thể thay đổi khi kết nối vẫn mở?

Handshake TLS là một sự kiện xác thực tại một thời điểm. Nó không đóng băng mọi điều kiện nghiệp vụ trong suốt vòng đời kết nối.

Những thay đổi có thể xảy ra sau handshake:

- Nhân viên chuyển vai trò hoặc nghỉ việc.
- Workload bị phát hiện xâm phạm và bị vô hiệu hóa.
- Đối tác kết thúc hợp đồng hoặc bị đình chỉ.
- Quyền truy cập một tenant hoặc tài nguyên bị thu hồi.
- Quyền được cấp tạm thời hết hạn.
- Chủ sở hữu tài nguyên thay đổi chính sách.
- Chứng chỉ bị thu hồi hoặc khóa riêng bị nghi lộ.
- Chính sách mới cấm một hành động hoặc giới hạn một loại thiết bị.
- Rủi ro của phiên tăng lên và cần yêu cầu xác thực bổ sung.

Trong khi đó, kết nối mạng có thể vẫn hoạt động. Ứng dụng có thể giữ socket mở, duy trì WebSocket, giữ một HTTP/2 connection cho nhiều stream hoặc tiếp tục dùng kết nối nội bộ giữa các dịch vụ. Nếu hệ thống chỉ kiểm tra quyền một lần khi mở kết nối, các request sau có thể tiếp tục dùng quyền đã lỗi thời.

Ví dụ, workload của đối tác đã xác thực bằng client certificate và được phép gửi dữ liệu vào tenant A. Sau đó, hợp đồng với đối tác bị chấm dứt. Nếu hệ thống chỉ đóng các kết nối mới, kết nối cũ vẫn có thể gửi dữ liệu tiếp tục. Việc cập nhật trust store hoặc thu hồi chứng chỉ ở CA cũng không nhất thiết tự ngắt một socket đã thiết lập.

## 2. Phân biệt trạng thái TLS, credential, principal và authorization

Để điều chỉnh quyền đúng, cần theo dõi các lớp trạng thái riêng biệt.

| Lớp | Điều được xác định | Thay đổi có thể xảy ra |
|---|---|---|
| TLS connection/session | Kênh bảo mật, peer đã xác thực trong handshake và tham số phiên | Kết nối đóng, session hết hạn, lỗi giao thức |
| Credential | Chứng chỉ và khóa được dùng để chứng minh danh tính | Hết hạn, thu hồi, thay khóa, bị nghi lộ |
| Principal | Danh tính chuẩn hóa của người dùng, thiết bị hoặc workload | Bị khóa, đổi trạng thái, chuyển đơn vị, chấm dứt |
| Authorization | Quyền thực hiện action trên resource trong context | Cấp, sửa, thu hồi, hết hạn hoặc bị policy từ chối |
| Application connection | Socket, stream, WebSocket hoặc phiên ứng dụng đang chạy | Mở, tạm dừng, đóng, tái kết nối |

Các lớp có liên hệ nhưng không tự cập nhật đồng thời. Ví dụ:

- Chứng chỉ bị thu hồi không nhất thiết làm principal bị xóa khỏi registry.
- Principal bị vô hiệu hóa không tự làm CA thu hồi mọi chứng chỉ của principal.
- Policy thu hồi quyền đọc tenant A không nhất thiết yêu cầu đóng quyền truy cập tenant B.
- Đóng TLS connection không tự thu hồi credential.
- Một session TLS được resume có thể tiếp tục dùng ngữ cảnh xác thực trước đó theo quy tắc và implementation của TLS.

Hệ thống cần quyết định rõ trạng thái nào được kiểm tra ở handshake, trạng thái nào được kiểm tra ở từng request và trạng thái nào kích hoạt đóng kết nối.

## 3. Không đồng nhất xác thực kết nối với quyền truy cập liên tục

Một kết nối mTLS thành công có thể cung cấp principal đã xác minh cho tầng ứng dụng. Principal đó là đầu vào cho authorization, không phải một giấy phép vĩnh viễn.

Ví dụ:

1. Workload A mở mTLS đến dịch vụ B.
2. B xác minh client certificate, đường dẫn, mục đích và bằng chứng kiểm soát khóa.
3. B ánh xạ credential sang principal `partner-a/reporting-agent`.
4. Policy cho phép principal đọc báo cáo tenant 12.
5. Sau đó, quản trị viên thu hồi quyền đọc tenant 12.
6. Kết nối TLS vẫn có thể đang mở, nhưng request đọc tiếp theo phải được đánh giá theo policy mới.

Nếu ứng dụng giữ một biến như “authenticated=true” rồi dùng nó làm điều kiện duy nhất cho mọi request, hệ thống đã bỏ qua thay đổi quyền. Cần giữ principal và ngữ cảnh xác thực, sau đó đánh giá authorization theo hành động và tài nguyên.

### Quyền không nhất thiết gắn với toàn bộ kết nối

Một principal có thể được phép thực hiện một số hành động nhưng không được phép thực hiện hành động khác. Do đó, việc thu hồi một quyền không phải lúc nào cũng đòi hỏi đóng toàn bộ kết nối.

Ví dụ, một kết nối có thể tiếp tục phục vụ thao tác đọc metadata công khai nhưng phải từ chối thao tác ghi dữ liệu nhạy cảm. Quyết định này phụ thuộc thiết kế ứng dụng, khả năng phân tách request và chính sách rủi ro.

## 4. Kiểm tra authorization tại ranh giới request

Với API và dịch vụ xử lý nhiều thao tác trên cùng kết nối, điểm thực thi chính sách (Policy Enforcement Point, PEP) nên đánh giá quyền tại ranh giới xử lý request hoặc tại một ranh giới tương đương đủ chi tiết.

Một request thường cần được đánh giá theo:

- Principal đã xác minh.
- Credential hoặc assurance context nếu policy cần.
- Action được yêu cầu.
- Resource và tenant bị tác động.
- Môi trường và thuộc tính ngữ cảnh.
- Trạng thái hiện tại của principal và tài nguyên.
- Phiên bản policy đang có hiệu lực.

Luồng tham khảo:

```mermaid
flowchart TD
    A[Kết nối mTLS đã xác thực] --> B[Nhận request hoặc stream]
    B --> C[Lấy principal và credential context]
    C --> D[Xác định action, resource và context]
    D --> E[Lấy policy và trạng thái hiện tại]
    E --> F{Được phép?}
    F -- Có --> G[Thực thi request]
    F -- Không --> H[Từ chối request]
    G --> I[Ghi nhận quyết định]
    H --> I
```

Nếu policy thay đổi giữa hai request, request sau phải được đánh giá theo phiên bản policy mới khi thay đổi đã có hiệu lực theo mô hình nhất quán của hệ thống.

### Không phải mọi giao thức đều có request boundary giống nhau

HTTP request, RPC call, message queue operation và stream event có ranh giới khác nhau. Hệ thống cần xác định điểm mà một hành động có thể được chấp nhận hoặc từ chối độc lập.

Với một stream truyền dữ liệu dài, chỉ kiểm tra quyền khi mở stream có thể không đủ. Có thể cần kiểm tra lại theo từng message, theo khoảng thời gian, theo lượng dữ liệu hoặc khi policy có sự kiện thay đổi. Cách chọn phụ thuộc mức rủi ro và chi phí thực thi.

## 5. Kết nối dài hạn và các mô hình ứng dụng

Một số mô hình kết nối đặc biệt dễ giữ quyền cũ nếu authorization chỉ diễn ra một lần.

| Kiểu kết nối | Rủi ro khi quyền thay đổi | Kiểm soát cần cân nhắc |
|---|---|---|
| HTTP keep-alive | Nhiều request tuần tự dùng cùng kết nối | Kiểm tra policy ở từng request |
| HTTP/2 | Nhiều stream đồng thời trên một TLS connection | Kiểm tra từng stream và từng thao tác |
| WebSocket | Kết nối hai chiều tồn tại lâu, dữ liệu gửi liên tục | Kiểm tra message/event và hỗ trợ đóng session |
| gRPC streaming | Một RPC stream có thể kéo dài | Kiểm tra quyền theo stream và message khi cần |
| Message broker connection | Một client có thể publish/consume liên tục | Kiểm tra quyền theo topic, queue và operation |
| Database connection pool | Kết nối được tái sử dụng giữa nhiều thao tác hoặc tác vụ | Gắn principal rõ ràng, kiểm tra quyền từng transaction/query |
| Service-to-service channel | Một kết nối nội bộ phục vụ nhiều request | Kiểm tra authorization ở service nhận request |

### HTTP/2 và multiplexing

HTTP/2 cho phép nhiều stream hoạt động đồng thời trên một kết nối. Việc đóng một stream không nhất thiết phải đóng toàn bộ connection. Nếu principal mất quyền trên một resource, hệ thống có thể từ chối các stream mới hoặc kết thúc những stream liên quan, trong khi giữ những stream không bị ảnh hưởng nếu chính sách cho phép.

Tuy nhiên, nếu principal bị vô hiệu hóa hoàn toàn hoặc khóa bị nghi lộ, có thể cần đóng toàn bộ connection và từ chối tái kết nối bằng credential đó.

### WebSocket và stream liên tục

WebSocket thường chỉ có handshake ban đầu rồi giữ kết nối hai chiều. Nếu ứng dụng chỉ xác thực khi nâng cấp kết nối, quyền có thể lỗi thời trong suốt phiên. Cần có cơ chế:

- Kiểm tra quyền cho từng loại message hoặc command.
- Giới hạn thời gian sống của phiên.
- Nhận sự kiện vô hiệu hóa principal.
- Từ chối message mới sau khi quyền bị thu hồi.
- Đóng WebSocket khi cần chặn toàn bộ phiên.
- Không để client tự quyết định rằng quyền vẫn còn hiệu lực.

## 6. Thay đổi quyền: cập nhật, từ chối request hay đóng kết nối?

Không phải mọi thay đổi policy đều yêu cầu cùng một phản ứng. Cần phân loại phạm vi thay đổi và mức độ rủi ro.

| Sự kiện | Phản ứng có thể phù hợp |
|---|---|
| Thu hồi quyền trên một resource | Từ chối request tiếp theo tới resource đó |
| Giảm quyền của principal | Cập nhật policy; kết thúc stream hoặc tác vụ vượt quyền |
| Principal bị khóa | Chặn request mới và cân nhắc đóng mọi connection liên quan |
| Đối tác chấm dứt hợp tác | Vô hiệu hóa principal/credential, chặn request và đóng kết nối |
| Chứng chỉ bị thu hồi do khóa lộ | Chặn credential, đóng các phiên liên quan và yêu cầu thay khóa |
| Policy thay đổi nhưng principal vẫn hợp lệ | Áp dụng policy mới tại ranh giới request |
| Resource chuyển chủ sở hữu | Đánh giá lại quyền theo owner mới, không dựa vào quyết định cũ |
| Token hoặc quyền tạm thời hết hạn | Từ chối thao tác cần quyền đã hết hạn; yêu cầu cấp mới nếu được phép |

### Chọn phạm vi đóng kết nối

Có thể chọn một trong các mức:

1. **Chỉ từ chối request:** phù hợp khi thay đổi chỉ ảnh hưởng một action hoặc resource.
2. **Kết thúc stream hoặc transaction:** phù hợp khi một thao tác đang chạy trở nên không còn được phép.
3. **Đóng application session:** phù hợp khi mọi hoạt động trong phiên cần dừng.
4. **Đóng TLS connection:** phù hợp khi principal hoặc credential không còn được chấp nhận hoặc có rủi ro ở cấp peer.
5. **Thu hồi credential và chặn tái kết nối:** cần thiết khi khóa bị lộ, principal bị chấm dứt hoặc quan hệ tin cậy kết thúc.

Không nên dùng đóng toàn bộ kết nối như phản ứng mặc định cho mọi thay đổi nhỏ. Ngược lại, không nên chỉ từ chối request mới khi có sự cố khóa hoặc principal bị xâm phạm và các stream hiện tại vẫn có thể thực hiện hành động nhạy cảm.

## 7. Sự kiện thay đổi quyền và cơ chế thông báo

Để cập nhật nhanh, hệ thống có thể phát sự kiện khi principal, credential hoặc policy thay đổi. Sự kiện có thể đến từ hệ thống quản lý danh tính, PKI, quản lý đối tác hoặc policy administration.

Ví dụ loại sự kiện:

- `principal.disabled`
- `credential.revoked`
- `credential.compromised`
- `role.removed`
- `resource.access_changed`
- `partner.relationship_ended`
- `policy.version_changed`

Tên trên chỉ minh họa mô hình sự kiện; hệ thống cần định nghĩa schema, nguồn phát và ngữ nghĩa thực tế.

Một sự kiện nên có:

- Định danh principal hoặc credential liên quan.
- Phạm vi ảnh hưởng.
- Thời điểm có hiệu lực.
- Phiên bản hoặc mã policy.
- Mức độ khẩn cấp.
- Nguồn phát và tính xác thực.
- Mã sự kiện duy nhất để chống xử lý lặp.
- Hành động mong muốn hoặc yêu cầu đánh giá lại.

### Event-driven không thay thế kiểm tra tại request

Sự kiện giúp các node cập nhật cache hoặc đóng kết nối nhanh hơn, nhưng có thể bị trễ, mất hoặc xử lý sai thứ tự. Vì vậy, request nhạy cảm vẫn cần kiểm tra trạng thái hiện tại hoặc dùng một cache có giới hạn thời gian và cơ chế đồng bộ phù hợp.

Một thiết kế tốt kết hợp:
- Thông báo thay đổi để giảm độ trễ cập nhật.
- Kiểm tra policy ở request boundary.
- TTL giới hạn cho cache.
- Đối soát định kỳ để phát hiện node bỏ lỡ sự kiện.
- Cơ chế khôi phục trạng thái sau khi dịch vụ policy hoặc event bus gián đoạn.

## 8. Cache quyết định authorization

Cache giúp giảm tải cho policy service và giảm độ trễ. Nhưng cache quá lâu có thể khiến quyền đã bị thu hồi vẫn được sử dụng.

Không nên cache chỉ theo principal nếu quyết định còn phụ thuộc action, resource hoặc context.

Một cache key có thể cần gắn với:

- Principal ID.
- Credential hoặc assurance level nếu policy xét credential.
- Action.
- Resource hoặc tenant.
- Context liên quan.
- Phiên bản policy.
- Trạng thái principal hoặc thời điểm cập nhật.

### TTL và invalidation

| Cách quản lý | Lợi ích | Hạn chế |
|---|---|---|
| TTL ngắn | Giới hạn thời gian dùng quyết định cũ | Tăng số lần gọi policy service |
| Invalidation theo sự kiện | Cập nhật nhanh khi quyền thay đổi | Có thể bỏ lỡ sự kiện |
| Phiên bản policy | Phát hiện quyết định thuộc policy cũ | Cần phân phối version nhất quán |
| Kiểm tra trực tiếp mỗi request | Giảm phụ thuộc cache cũ | Tăng độ trễ và tải |
| Kết hợp cache + sự kiện + kiểm tra định kỳ | Cân bằng hiệu năng và độ mới | Cần thiết kế và giám sát nhiều thành phần |

TTL nên dựa trên rủi ro. Một quyền quản trị có thể cần kiểm tra trực tiếp hoặc TTL rất ngắn; một quyền đọc dữ liệu công khai có thể chấp nhận cache lâu hơn. Không có một giá trị TTL chung cho mọi hệ thống.

### Không dùng cache stale vô thời hạn khi policy service lỗi

Nếu policy service không sẵn sàng, hệ thống cần xác định rõ hành vi:

- Từ chối thao tác nhạy cảm khi không thể xác minh quyền.
- Có thể dùng quyết định cache còn trong thời hạn cho phép nếu policy quy định.
- Hạn chế chức năng hoặc chuyển sang chế độ chỉ đọc nếu được phê duyệt.
- Ghi nhận tình trạng degraded và cảnh báo vận hành.

Không nên biến lỗi policy service thành lý do tự động cho phép. Quy tắc fail-open hoặc fail-closed cần được quyết định theo hành động, tài nguyên và rủi ro.

## 9. Policy version và tính nhất quán giữa nhiều node

Trong hệ thống phân tán, các node có thể nhận policy mới ở thời điểm khác nhau. Một node đã cập nhật quyền, node khác vẫn dùng cache cũ. Điều này có thể tạo hành vi không nhất quán trên cùng principal.

Cần quản lý:

- Phiên bản policy đang hoạt động tại từng node.
- Thời điểm policy có hiệu lực.
- Cơ chế phân phối và xác nhận cập nhật.
- Cách xử lý node mất liên lạc với control plane.
- Cách invalidation cache trên nhiều vùng.
- Điều kiện không cho phép node cũ tiếp tục phục vụ thao tác nhạy cảm.

Với thay đổi khẩn cấp, có thể cần một deny rule hoặc danh sách vô hiệu hóa được phân phối nhanh hơn policy thông thường. Tuy nhiên, cơ chế khẩn cấp phải được xác thực, kiểm toán và chống giả mạo vì nó có thể chặn diện rộng.

### Quy tắc nhất quán

Nếu hệ thống tuyên bố một principal bị vô hiệu hóa có hiệu lực ngay, cần có cơ chế đủ mạnh để mọi điểm thực thi nhận biết trước khi chấp nhận request tiếp theo. Nếu thực tế có độ trễ phân phối, tài liệu chính sách phải nêu rõ thời gian lan truyền tối đa và biện pháp giảm thiểu trong cửa sổ đó.

Không nên hứa “thu hồi tức thời” khi hệ thống chỉ đồng bộ theo chu kỳ hoặc dựa vào cache TTL dài.

## 10. Thu hồi chứng chỉ không tự đóng phiên TLS

CRL và OCSP giúp bên xác minh biết chứng chỉ bị thu hồi. Nhưng việc công bố trạng thái thu hồi không tự gửi lệnh đóng mọi kết nối đang dùng chứng chỉ đó.

Một kết nối đã thiết lập có thể tiếp tục tồn tại cho đến khi:
- Ứng dụng đóng kết nối.
- TLS peer phát hiện lỗi hoặc chính sách buộc kết thúc.
- Hệ thống nhận sự kiện thu hồi và chủ động đóng session.
- Kết nối bị ngắt bởi timeout, lỗi mạng hoặc cơ chế vận hành.

Vì vậy, với credential bị xâm phạm, quy trình ứng phó cần nhiều hành động:

1. Đánh dấu credential bị xâm phạm hoặc không còn được chấp nhận.
2. Chặn credential ở lớp xác thực hoặc registry nội bộ.
3. Thu hồi chứng chỉ tại CA và cập nhật CRL/OCSP.
4. Tìm principal và mọi phiên/kết nối đang dùng credential đó.
5. Đóng kết nối, stream hoặc session có rủi ro.
6. Vô hiệu hóa token hoặc quyền liên quan nếu có.
7. Tạo khóa mới và cấp credential thay thế sau khi môi trường an toàn.
8. Kiểm tra các node và bên dựa vào chứng chỉ đã nhận thay đổi.

Không nên chỉ chờ CRL được làm mới rồi giả định các kết nối hiện tại tự dừng.

## 11. TLS session resumption và ngữ cảnh xác thực cũ

TLS session resumption cho phép hai bên tái sử dụng trạng thái phiên đã thiết lập để giảm chi phí handshake. Tùy phiên bản, cấu hình và implementation, handshake được resume có thể không trình lại đầy đủ chứng chỉ và không lặp lại toàn bộ quá trình xác minh peer như một full handshake.

Điều này tạo ra một số vấn đề khi quyền hoặc trạng thái credential thay đổi:

- Session ticket có thể còn hiệu lực sau khi principal bị vô hiệu hóa.
- Kết nối mới dùng resumption có thể kế thừa ngữ cảnh xác thực trước đó.
- Ứng dụng có thể gắn principal cũ vào kết nối resume.
- Thay đổi trust store không nhất thiết làm mọi ticket đã phát hành mất hiệu lực.
- Session resumption không thay thế kiểm tra authorization hiện tại.

Các kiểm soát cần cân nhắc:

- Giới hạn lifetime của session ticket.
- Có khả năng thu hồi hoặc xoay vòng ticket key khi cần.
- Gắn trạng thái principal/credential vào session context theo cách có thể kiểm tra.
- Kiểm tra lại principal và policy ở request boundary.
- Từ chối resumption khi credential hoặc principal đã bị vô hiệu hóa.
- Buộc full handshake khi có thay đổi tin cậy hoặc mức bảo đảm cần xác minh lại, nếu implementation hỗ trợ.
- Đóng các connection hiện hữu khi sự cố yêu cầu.

Không nên giả định mọi TLS implementation có cơ chế thu hồi session ticket giống nhau. Cần kiểm tra khả năng cụ thể của TLS stack và thiết kế một đường chặn ở tầng ứng dụng.

## 12. Tái xác thực và giới hạn của việc yêu cầu handshake mới

Khi cần xác minh lại danh tính, hệ thống có thể yêu cầu client thiết lập kết nối mới hoặc áp dụng cơ chế tái xác thực của ứng dụng. Tuy nhiên, không phải mọi phiên bản TLS đều hỗ trợ cùng cách tái xác thực.

- TLS 1.2 từng có renegotiation, nhưng không nên dựa vào nó như một cơ chế cập nhật quyền phổ quát; hỗ trợ và chính sách an toàn phụ thuộc implementation.
- TLS 1.3 không hỗ trợ renegotiation theo mô hình TLS 1.2. Một số cơ chế xác thực hậu handshake có thể tồn tại theo extension và implementation, nhưng không được giả định phổ biến hoặc luôn bật.
- Nhiều hệ thống chọn đóng connection và yêu cầu client thiết lập full handshake mới.
- Tái xác thực ở tầng ứng dụng có thể yêu cầu token hoặc bằng chứng mới mà không nhất thiết thay TLS connection.

Điều quan trọng là phân biệt:
- **Reauthentication:** xác minh lại danh tính hoặc bằng chứng xác thực.
- **Reauthorization:** đánh giá lại quyền với policy hiện tại.
- **Reconnect:** thiết lập kết nối mới.
- **Session invalidation:** vô hiệu hóa trạng thái phiên hoặc ticket cũ.

Một thay đổi quyền đơn thuần thường cần reauthorization. Một credential bị xâm phạm có thể cần cả reauthentication, session invalidation và reconnect.

## 13. Giao dịch đang chạy khi quyền bị thu hồi

Request có thể đang thực thi khi policy thay đổi. Hệ thống cần định nghĩa thời điểm mà quyết định authorization có hiệu lực và cách xử lý công việc đã bắt đầu.

Các lựa chọn:

1. **Kiểm tra tại thời điểm bắt đầu:** request đã được phép có thể hoàn thành. Dễ triển khai nhưng thao tác dài có thể tiếp tục sau khi quyền bị thu hồi.
2. **Kiểm tra định kỳ trong quá trình thực thi:** phù hợp với stream hoặc job dài; tăng chi phí và độ phức tạp.
3. **Kiểm tra tại các điểm nhạy cảm:** trước khi commit, ghi dữ liệu, chuyển tiền hoặc thực hiện thao tác không thể đảo ngược.
4. **Hủy ngay khi nhận sự kiện:** phù hợp với một số job và stream; cần xử lý trạng thái dở dang.
5. **Hoàn tất có kiểm soát:** dừng nhận dữ liệu mới, hoàn tất bước an toàn hiện tại rồi kết thúc.

Với giao dịch nhiều bước, cần tránh trạng thái một phần gây sai lệch dữ liệu. Có thể cần transaction, compensating action hoặc quy trình rollback nghiệp vụ. Quyết định này không chỉ là vấn đề TLS mà còn thuộc thiết kế tính toàn vẹn của ứng dụng.

### Quy tắc commit

Đối với thao tác nhạy cảm, nên kiểm tra quyền tại điểm commit hoặc ngay trước hành động không thể đảo ngược. Việc request được cho phép lúc bắt đầu không nhất thiết có nghĩa nó còn được phép khi thực hiện bước cuối.

## 14. Sự kiện khẩn cấp và quy trình chặn toàn bộ phiên

Một số thay đổi chỉ ảnh hưởng một quyền; số khác yêu cầu chặn ngay toàn bộ hoạt động.

Ví dụ cần xem xét chặn toàn bộ:
- Khóa riêng bị lộ hoặc có bằng chứng bị sử dụng trái phép.
- Principal là workload đã bị chiếm quyền.
- Chứng chỉ được cấp sai cho một chủ thể không được phép.
- Trust anchor hoặc CA đối tác bị xâm phạm.
- Quan hệ liên miền bị chấm dứt do sự cố nghiêm trọng.
- Token hoặc session context có thể bị giả mạo.

Quy trình khẩn cấp nên:

1. Xác định credential, principal và trust domain bị ảnh hưởng.
2. Phát hành deny/disable signal tới các PEP và gateway.
3. Chặn request mới ngay khi policy nhận thay đổi.
4. Hủy stream hoặc transaction còn hoạt động theo mức rủi ro.
5. Đóng connection và vô hiệu hóa session ticket nếu cần.
6. Thu hồi chứng chỉ và cập nhật trạng thái PKI.
7. Chặn token hoặc delegation liên quan.
8. Xác nhận các node đã nhận lệnh và không còn phiên hoạt động.
9. Theo dõi thử kết nối mới để bảo đảm credential cũ bị từ chối.
10. Lưu dấu vết và rà soát phạm vi ảnh hưởng.

Cần có cơ chế xác thực và chống giả mạo cho lệnh chặn khẩn cấp. Một kẻ tấn công không được phép phát một sự kiện giả để ngắt hàng loạt kết nối hợp lệ.

## 15. Proxy, gateway và nhiều hop

Một request có thể đi qua nhiều thành phần: client, gateway, service mesh, backend và dịch vụ dữ liệu. Mỗi hop có thể có kết nối TLS riêng và ngữ cảnh xác thực riêng.

Nếu gateway kết thúc mTLS với client rồi mở mTLS mới đến backend:
- Backend xác thực gateway là peer trực tiếp.
- Gateway có thể chuyển principal client đã xác minh theo một cơ chế được bảo vệ.
- Backend cần xác thực nguồn chuyển tiếp và kiểm tra quyền theo ngữ cảnh được ủy quyền.
- Thay đổi quyền client cần được truyền đến gateway và backend nếu cả hai cùng thực thi policy.

Đóng kết nối client-to-gateway không tự đóng kết nối gateway-to-backend dùng chung cho nhiều client. Tương tự, đóng một pool connection có thể ảnh hưởng nhiều request. Cần gắn request và stream với principal/credential context để chặn đúng phạm vi.

### Tránh lẫn danh tính hop và danh tính gốc

Một dịch vụ backend có thể nhìn thấy gateway certificate, không phải client certificate ban đầu. Log và policy cần phân biệt:
- Peer TLS trực tiếp.
- Principal gốc đã được gateway xác minh.
- Dịch vụ đang thực thi request.
- Người dùng cuối hoặc workload được ủy quyền.

Nếu không giữ các quan hệ này, hệ thống có thể ghi nhận sai chủ thể hoặc cấp quyền quá rộng cho gateway.

## 16. Giám sát và kiểm toán thay đổi quyền trên kết nối đang mở

Cần quan sát được không chỉ handshake mà cả vòng đời authorization.

Sự kiện nên ghi nhận:
- Principal và credential đã xác thực.
- Connection/session ID hoặc mã tương quan phù hợp.
- Thời điểm handshake và thời điểm xác thực gần nhất.
- Action, resource và context của request.
- Phiên bản policy và quyết định allow/deny.
- Sự kiện thay đổi quyền hoặc thu hồi liên quan.
- Thời điểm cache được invalidated.
- Stream, connection hoặc session đã bị đóng hay chưa.
- Lý do kết thúc và kết quả xử lý transaction.

Không ghi khóa riêng, passphrase, token bí mật hoặc dữ liệu nhạy cảm không cần thiết. Log phải đủ để trả lời:
- Principal nào đang dùng kết nối?
- Credential nào được dùng để xác thực?
- Quyền thay đổi lúc nào?
- Request nào bị từ chối sau thay đổi?
- Node nào đã nhận sự kiện?
- Kết nối hoặc stream nào vẫn còn hoạt động?
- Thời gian từ lúc thu hồi đến lúc mọi điểm thực thi chặn xong là bao lâu?

### Chỉ số vận hành

Có thể theo dõi:
- Độ trễ lan truyền policy.
- Thời gian invalidation cache.
- Số connection còn tồn tại sau khi principal bị disable.
- Số request bị từ chối do policy mới.
- Session ticket bị từ chối hoặc vô hiệu hóa.
- Số node chưa xác nhận nhận sự kiện.
- Thời gian chặn hoàn toàn sau sự cố credential.

Các chỉ số này giúp kiểm chứng cam kết thu hồi quyền thay vì chỉ dựa vào cấu hình lý thuyết.

## 17. Ví dụ: thu hồi quyền của workload trong khi WebSocket còn mở

Một workload đối tác mở WebSocket qua mTLS để gửi thông báo sự kiện.

**Lúc thiết lập:**
- Server xác minh client certificate và trạng thái thu hồi.
- SAN được ánh xạ thành principal `partner-c/event-publisher`.
- Policy cho phép gửi event đến channel `orders.status`.

**Khi đang hoạt động:**
- WebSocket vẫn mở và gửi event liên tục.
- Chủ sở hữu phát hiện credential có dấu hiệu bị lộ.
- Registry đánh dấu credential bị xâm phạm và principal bị chặn cho channel này.

**Phản ứng cần thiết:**
1. PEP từ chối message mới từ principal bị chặn.
2. Gateway nhận sự kiện và đóng WebSocket theo mức độ sự cố.
3. Các kết nối liên quan khác được truy vấn theo principal và credential ID.
4. CA thu hồi chứng chỉ; trạng thái CRL/OCSP được cập nhật.
5. Session hoặc token liên quan bị vô hiệu hóa.
6. Credential mới chỉ được cấp sau khi khóa và môi trường được thay thế, xác minh.
7. Log ghi lại thời điểm phát hiện, thời điểm chặn và các message đã được xử lý trước đó.

Nếu hệ thống chỉ thu hồi chứng chỉ nhưng không chặn WebSocket hiện tại, workload có thể tiếp tục gửi event trên kết nối đã xác thực trước đó. Đây là lý do cần phối hợp PKI revocation với application session control.

## 18. Ma trận kiểm thử thay đổi quyền khi kết nối còn tồn tại

Kiểm thử cần chứng minh quyền mới có hiệu lực trên kết nối hiện tại, không chỉ trên kết nối mới.

| Tình huống | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Thu hồi quyền một resource | Kết nối mTLS còn mở, principal mất quyền trên resource A | Request mới đến A bị từ chối; resource khác xử lý theo policy |
| Principal bị disable | Kết nối hiện tại vẫn mở | Request mới bị chặn và connection được đóng nếu chính sách yêu cầu |
| Credential bị revoke | CRL/OCSP cập nhật sau handshake | Hệ thống chặn credential, đóng phiên liên quan theo quy trình; không chờ socket tự ngắt |
| Role bị gỡ | Principal vẫn hoạt động nhưng mất role | Quyết định mới phản ánh role mới |
| Policy version thay đổi | Node A nhận policy mới, node B chậm cập nhật | Hệ thống phát hiện chênh lệch và không để node stale cho phép thao tác nhạy cảm |
| Cache authorization còn hạn | Cache allow tồn tại khi quyền bị thu hồi | Invalidation hoặc TTL giới hạn ngăn tiếp tục dùng quyết định cũ quá mức |
| Event invalidation bị mất | Một node không nhận sự kiện | Đối soát hoặc kiểm tra trực tiếp phát hiện trạng thái cũ |
| HTTP/2 nhiều stream | Một stream mất quyền, stream khác không bị ảnh hưởng | Chỉ stream liên quan bị chặn nếu policy cho phép phân tách |
| WebSocket dài hạn | Principal bị vô hiệu hóa khi socket mở | Message tiếp theo bị từ chối và socket đóng theo policy |
| Job dài đang chạy | Quyền bị thu hồi trước bước commit | Hệ thống kiểm tra lại và dừng hoặc xử lý an toàn |
| Session resumption | Ticket cũ tồn tại sau khi principal bị disable | Resume bị từ chối hoặc request bị chặn bằng kiểm tra trạng thái hiện tại |
| TLS 1.3 resumed session | Không có full certificate exchange mới | Ứng dụng không coi resume là bỏ qua authorization hiện tại |
| Proxy nhiều hop | Gateway xác minh client, backend dùng kết nối riêng | Sự kiện chặn principal truyền tới các PEP liên quan |
| PDP không sẵn sàng | Cache allow còn tồn tại | Áp dụng fail-safe policy; không cho phép vô thời hạn |
| Sự kiện chặn giả | Event không có nguồn xác thực | Bị từ chối, không ngắt kết nối diện rộng |
| Chứng chỉ mới được cấp | Principal có credential mới, credential cũ bị revoke | Chỉ credential mới được chấp nhận sau xác minh; credential cũ bị chặn |

Mỗi ca cần ghi thời điểm policy thay đổi, thời điểm node nhận thay đổi, request đầu tiên bị từ chối và thời điểm kết nối bị đóng. Nhờ đó có thể đo độ trễ thực tế của cơ chế thu hồi.

## 19. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Kiểm soát |
|---|---|---|
| Chỉ kiểm tra quyền lúc handshake | Kết nối cũ tiếp tục dùng quyền đã thu hồi | Authorization ở request boundary |
| Cho rằng thu hồi chứng chỉ tự ngắt socket | Kết nối hiện tại vẫn có thể hoạt động | Chặn principal/credential và chủ động đóng phiên |
| Cache allow quá lâu | Quyền cũ tiếp tục được dùng | TTL theo rủi ro và invalidation |
| Cache chỉ theo principal | Quyền một resource bị áp dụng nhầm sang resource khác | Cache key gồm action, resource và context |
| Bỏ qua stream đang chạy | Dữ liệu hoặc giao dịch tiếp tục sau khi quyền bị thu hồi | Kiểm tra định kỳ hoặc tại điểm commit |
| Không xử lý session resumption | Ticket cũ có thể giữ ngữ cảnh xác thực cũ | Giới hạn ticket và kiểm tra trạng thái hiện tại |
| Đóng mọi connection cho mọi thay đổi nhỏ | Gián đoạn dịch vụ không cần thiết | Chọn phạm vi từ request đến connection |
| Chỉ đóng connection mà không vô hiệu hóa principal | Peer có thể kết nối lại ngay | Chặn tái kết nối và cập nhật credential/policy |
| Event bus là nguồn duy nhất | Node bỏ lỡ sự kiện tiếp tục cho phép | Kết hợp event, TTL, kiểm tra và đối soát |
| Backend tin header danh tính tự khai | Giả mạo principal qua proxy | Xác thực gateway và bảo vệ metadata |
| Không đo thời gian thu hồi | Không biết policy có hiệu lực nhanh đến đâu | Ghi nhận latency và xác nhận node |
| Không định nghĩa xử lý giao dịch dở dang | Dữ liệu có thể ở trạng thái không nhất quán | Quy tắc cancel, commit và compensation |

## 20. Checklist thiết kế và vận hành

Trước khi triển khai cơ chế điều chỉnh quyền cho kết nối đang tồn tại, hãy xác nhận:

1. Phân biệt trạng thái TLS, credential, principal, authorization và application session.
2. Xác định rõ request, stream, transaction và message boundary.
3. Authorization được kiểm tra ở mức đủ chi tiết cho hành động và tài nguyên.
4. Cache quyết định có key đầy đủ, TTL và cơ chế invalidation.
5. Policy version được theo dõi trên từng node.
6. Có cơ chế xử lý khi node bỏ lỡ sự kiện thay đổi quyền.
7. Principal bị vô hiệu hóa có thể bị chặn trên kết nối đang mở.
8. Credential bị xâm phạm có thể kích hoạt đóng connection/session và chặn tái kết nối.
9. Session resumption và ticket lifetime được tính vào mô hình thu hồi.
10. Có quy tắc cho reauthorization, reauthentication, reconnect và session invalidation.
11. Job hoặc stream dài có cách xử lý khi quyền thay đổi giữa chừng.
12. Proxy và backend truyền principal qua kênh được xác thực.
13. Có cơ chế fail-safe khi policy service không sẵn sàng.
14. Log phân biệt principal, credential, connection, request và policy decision.
15. Có chỉ số đo độ trễ lan truyền và hoàn tất thu hồi quyền.
16. Kiểm thử trên kết nối mới, kết nối cũ, HTTP/2, WebSocket, session resume và nhiều hop.
17. Có quy trình sự cố để phối hợp chặn ứng dụng, thu hồi PKI và thay credential.

## Kết luận

Phiên TLS hoặc kết nối ứng dụng có thể tồn tại lâu hơn quyền đã được cấp tại thời điểm handshake. Vì vậy, mTLS chỉ cung cấp ngữ cảnh xác thực peer; ứng dụng cần tiếp tục đánh giá authorization theo principal, action, resource và context khi request được xử lý.

Một thiết kế đáng tin cậy kết hợp kiểm tra ở request boundary, cache có giới hạn, thông báo thay đổi, kiểm soát session resumption và khả năng đóng đúng phạm vi connection hoặc stream. Khi credential bị xâm phạm, cần phối hợp chặn principal, thu hồi chứng chỉ, vô hiệu hóa phiên và ngăn tái kết nối. Các quy tắc này giúp thay đổi quyền có hiệu lực trên cả kết nối đang mở mà vẫn giữ được tính nhất quán và khả năng vận hành.
