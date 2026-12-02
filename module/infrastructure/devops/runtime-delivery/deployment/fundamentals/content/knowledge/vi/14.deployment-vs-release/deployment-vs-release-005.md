# Tương tác giữa cờ tính năng với nhiều phiên bản đang chạy

## 1. Vì sao feature flag cần được thiết kế cho nhiều phiên bản?

Cờ tính năng (feature flag hoặc feature toggle) cho phép ứng dụng quyết định bật hay tắt một nhánh chức năng tại thời điểm chạy. Nhờ đó, nhóm có thể triển khai mã nguồn lên môi trường trước, sau đó phát hành chức năng cho người dùng theo nhóm, tỷ lệ hoặc điều kiện cụ thể. Cách làm này tách thời điểm triển khai phần mềm (deployment) khỏi thời điểm đưa thay đổi đến người dùng (release).

Trong rolling deployment, phiên bản cũ và mới thường cùng tồn tại trong một khoảng thời gian. Một request có thể đi đến replica cũ, request tiếp theo đến replica mới; background worker, scheduler và consumer message cũng có thể được cập nhật ở những thời điểm khác nhau. Nếu các phiên bản không hiểu cùng một trạng thái cờ hoặc không tương thích với dữ liệu mà cờ điều khiển, người dùng có thể gặp hành vi không nhất quán.

Ví dụ, phiên bản 3.8 của checkout-service chưa có màn hình thanh toán mới, còn phiên bản 3.9 có mã cho luồng thanh toán mới được bảo vệ bởi cờ checkout_v2. Trong thời gian rollout, một số replica 3.8 và 3.9 cùng phục vụ. Nếu cờ được bật ngay khi replica 3.9 đầu tiên sẵn sàng, request được định tuyến đến replica 3.8 có thể không hiểu trạng thái mới hoặc không trả được contract mà client mong đợi. Cần đợi đủ phiên bản tương thích, xác minh các phụ thuộc và xác định rõ điều kiện bật cờ.

Một thiết kế feature flag tốt trong môi trường nhiều phiên bản cần bảo đảm:

- Mọi phiên bản còn nhận traffic đều xử lý an toàn các trạng thái cờ có thể xuất hiện.
- Cờ có kiểu dữ liệu, giá trị mặc định và ý nghĩa rõ ràng.
- Thay đổi cấu hình được phân phối có kiểm soát và có thể quan sát.
- Nhóm người dùng được nhắm mục tiêu ổn định khi request đi qua nhiều replica.
- Khi hệ thống flag gặp lỗi, ứng dụng có hành vi dự phòng đã định nghĩa.
- Việc bật, tắt và thay đổi cờ có thể kiểm toán, giới hạn quyền và phục hồi.
- Cờ tạm thời được loại bỏ sau khi chức năng đã phát hành ổn định.

Feature flag không tự làm cho hai phiên bản tương thích. Nó chỉ điều khiển nhánh hành vi trong mã đã được triển khai. API, schema database, message format và dữ liệu vẫn cần được thiết kế để các phiên bản cùng tồn tại an toàn.

## 2. Các thành phần của hệ thống feature flag

Một hệ thống feature flag thường có các thành phần sau:

| Thành phần | Vai trò |
|---|---|
| Flag definition | Khai báo key, kiểu, giá trị mặc định, biến thể và mô tả |
| Flag management/control plane | Giao diện hoặc API để tạo, sửa, bật, tắt và nhắm mục tiêu |
| Configuration store | Lưu cấu hình, phiên bản cấu hình và lịch sử thay đổi |
| SDK/evaluator | Đọc cấu hình và đánh giá cờ trong ứng dụng |
| Distribution mechanism | Đẩy hoặc đồng bộ cấu hình tới các instance |
| Targeting context | Thông tin không nhạy cảm dùng để chọn người dùng, tenant hoặc nhóm |
| Audit and observability | Ghi nhận ai thay đổi cờ, cấu hình nào được áp dụng và kết quả vận hành |

Thông thường, control plane quản lý định nghĩa và chính sách; data plane thực hiện đánh giá cờ trong đường xử lý request. SDK có thể nhận cấu hình định kỳ, qua streaming hoặc webhook, rồi đánh giá cờ cục bộ để tránh gọi mạng tới dịch vụ quản lý ở mỗi request.

### Đánh giá cờ ở local hay remote

**Local evaluation** tải cấu hình về tiến trình và tính kết quả ngay trong ứng dụng. Cách này giảm latency và không cần gọi flag service trong từng request. Đổi lại, các replica có thể nhận cấu hình ở thời điểm khác nhau; cần theo dõi độ mới và trạng thái đồng bộ.

**Remote evaluation** gửi context đến dịch vụ flag để lấy kết quả. Cách này tập trung chính sách nhưng tạo thêm network dependency, latency và điểm lỗi trong request path. Cần timeout, cache, fallback và giới hạn dữ liệu gửi ra ngoài.

Một số nền tảng kết hợp hai cách: SDK nhận cấu hình qua stream hoặc polling nhưng vẫn đánh giá local; hoặc dùng remote evaluation cho targeting cần dữ liệu tập trung. Dù chọn cách nào, cần xác định rõ khi nào một thay đổi cờ được xem là đã có hiệu lực trên toàn bộ fleet.

### Định nghĩa cờ cần có hợp đồng

Mỗi cờ nên có tối thiểu:

- Key duy nhất, ổn định và không tái sử dụng cho ý nghĩa khác.
- Kiểu dữ liệu: boolean, string, number hoặc cấu trúc biến thể có schema.
- Giá trị mặc định và hành vi khi không đọc được cấu hình.
- Mô tả chức năng hoặc rủi ro mà cờ điều khiển.
- Owner chịu trách nhiệm và nhóm có quyền thay đổi.
- Môi trường áp dụng, điều kiện targeting và tỷ lệ rollout.
- Phiên bản cấu hình, thời điểm thay đổi và lịch sử audit.
- Ngày xem xét hoặc ngày hết hạn nếu cờ chỉ dùng tạm thời.

Cờ boolean đơn giản phù hợp cho bật/tắt một chức năng. Cờ có nhiều biến thể có thể chọn giao diện, thuật toán hoặc mức cấu hình. Cần kiểm tra kiểu và schema của giá trị để phiên bản cũ không đọc nhầm hoặc bỏ qua một biến thể không hỗ trợ.

## 3. Phân loại cờ và mức độ rủi ro

Không phải mọi cờ đều có cùng mục đích hoặc cách xử lý khi gặp lỗi.

| Loại cờ | Mục đích | Hành vi cần ưu tiên |
|---|---|---|
| Release flag | Phát hành chức năng theo từng nhóm | Mặc định tắt cho tới khi đủ điều kiện |
| Operational kill switch | Tắt nhanh chức năng gây quá tải hoặc lỗi | Có đường tắt an toàn, cập nhật nhanh |
| Experiment flag | Chia nhóm để so sánh trải nghiệm hoặc kết quả | Phân nhóm ổn định và ghi nhận exposure |
| Permission/entitlement flag | Điều khiển quyền hoặc gói dịch vụ | Không dùng thay thế hệ thống authorization |
| Configuration flag | Chọn tham số hoặc chiến lược hoạt động | Kiểm tra kiểu, miền giá trị và tương thích phiên bản |

Release flag thường được bật dần sau khi mã đã được triển khai. Kill switch cần hoạt động đáng tin cậy trong tình huống khẩn cấp, ví dụ tắt một đường xử lý mới đang làm database quá tải. Experiment flag cần giữ người dùng trong cùng nhóm trong thời gian thử nghiệm để tránh kết quả bị nhiễu.

Cờ không phải cơ chế bảo mật. Ẩn nút giao diện bằng flag không ngăn người dùng gọi trực tiếp API. Quyền truy cập dữ liệu và thao tác nhạy cảm vẫn phải được kiểm tra ở backend bằng authentication và authorization. Với entitlement, flag có thể giúp hiển thị hoặc điều phối tính năng nhưng không được trở thành nguồn quyết định quyền duy nhất nếu chính sách truy cập yêu cầu kiểm soát độc lập.

### Đánh giá rủi ro theo loại cờ

Với cờ điều khiển một tính năng không quan trọng, fallback có thể là tắt tính năng. Với cờ điều khiển đường ghi dữ liệu hoặc thanh toán, fallback cần được thiết kế theo tính đúng đắn nghiệp vụ. Không thể mặc định false luôn an toàn: một cờ có thể chọn giữa hai thuật toán mà cả hai đều cần được giữ hoạt động, hoặc true mới là trạng thái an toàn trong một trường hợp cụ thể.

Cần ghi rõ trạng thái mặc định theo từng cờ và kiểm tra khi SDK không kết nối, cấu hình chưa tải, key không tồn tại hoặc giá trị không hợp lệ.

## 4. Tương thích cờ giữa phiên bản cũ và mới

Khi nhiều phiên bản chạy đồng thời, mỗi phiên bản có thể có tập cờ và tập biến thể mà nó hiểu. Cần lập ma trận tương thích trước khi thay đổi trạng thái cờ.

Ví dụ:

| Phiên bản | checkout_v2 = false | checkout_v2 = true | Yêu cầu |
|---|---|---|---|
| 3.8 | Dùng checkout cũ | Không hỗ trợ | Không bật cờ khi 3.8 còn nhận traffic |
| 3.9 | Dùng checkout cũ | Dùng checkout mới | Hỗ trợ cả hai trạng thái |
| 4.0 | Có thể giữ tương thích hoặc chỉ còn luồng mới | Dùng checkout mới | Chỉ bỏ luồng cũ sau khi hết nhu cầu rollback |

Ma trận giúp trả lời: phiên bản nào hiểu cờ, trạng thái nào an toàn, cờ nào có thể bật trong từng giai đoạn và phiên bản nào cần được loại khỏi routing trước khi chuyển trạng thái.

### Nguyên tắc tương thích ngược

Một phiên bản mới thường nên hiểu trạng thái cờ hiện tại và trạng thái mặc định. Trong giai đoạn rolling, phiên bản cũ có thể không biết key mới tồn tại. Vì vậy, không bật cờ mới cho đến khi mọi phiên bản có thể nhận traffic đã hỗ trợ hành vi đó, trừ khi routing hoặc cơ chế version-aware targeting bảo đảm request không đến phiên bản cũ.

Không thay đổi kiểu của một key đang được sử dụng. Nếu một cờ boolean được đổi thành object hoặc string, SDK cũ có thể từ chối giá trị hoặc diễn giải sai. Tạo key mới, chuyển consumer theo trình tự và ngừng dùng key cũ sau khi mọi phiên bản đã chuyển.

Không tái sử dụng key đã xóa cho một chức năng khác. Cache, log, dashboard hoặc SDK cũ có thể còn giữ giá trị của key cũ; tái sử dụng có thể khiến ứng dụng nhận nhầm cấu hình.

### Unknown flag và unknown variant

Nếu một phiên bản không nhận ra key hoặc variant, cần có hành vi xác định. Có thể dùng default an toàn, từ chối biến thể không hỗ trợ hoặc ghi nhận trạng thái không tương thích. Không nên tự chọn một nhánh tùy tiện dựa trên thứ tự enum hay ép kiểu ngầm.

Với cấu trúc JSON hoặc object, cần schema version và quy tắc bỏ qua field mới một cách an toàn. Nếu field mới làm thay đổi ý nghĩa bắt buộc, phải tạo contract version mới và giữ tương thích trong thời gian chuyển tiếp.

## 5. Trình tự triển khai mã và bật cờ

Một trình tự an toàn thường chia thành các giai đoạn:

1. **Tạo cờ ở trạng thái mặc định an toàn:** định nghĩa key, type, owner, default và targeting; chưa mở chức năng cho người dùng.
2. **Triển khai mã hỗ trợ cả hai nhánh:** phiên bản mới phải xử lý được trạng thái tắt và bật, đồng thời không phá contract của phiên bản cũ.
3. **Rollout phiên bản mới:** triển khai theo batch, xác minh startup, readiness và lỗi ở từng batch.
4. **Xác nhận fleet tương thích:** kiểm tra replica, worker, scheduler và consumer còn chạy có hỗ trợ key và trạng thái dự kiến.
5. **Bật cho nhóm nội bộ hoặc canary:** chỉ một nhóm nhỏ được nhận chức năng; theo dõi metrics và phản hồi.
6. **Mở rộng targeting:** tăng tỷ lệ hoặc nhóm người dùng theo các checkpoint đã định.
7. **Phát hành toàn bộ:** chỉ khi các chỉ số đạt yêu cầu và có phương án dừng.
8. **Loại bỏ nhánh cũ:** sau khi thời gian rollback kết thúc và dữ liệu tương thích, xóa mã cũ, cờ và cấu hình targeting không còn cần thiết.

~~~mermaid
flowchart TD
    A[Tạo flag với default an toàn] --> B[Triển khai mã hỗ trợ on/off]
    B --> C[Rollout theo batch]
    C --> D{Tất cả consumer tương thích?}
    D -->|Chưa| E[Giữ flag ở trạng thái mặc định]
    E --> C
    D -->|Rồi| F[Bật cho nhóm nội bộ hoặc canary]
    F --> G[Theo dõi lỗi, latency và nghiệp vụ]
    G --> H{Đạt tiêu chí?}
    H -->|Không| I[Tắt flag hoặc dừng mở rộng]
    H -->|Có| J[Mở rộng tỷ lệ phát hành]
    J --> K[Hoàn tất release]
    K --> L[Hết thời gian rollback]
    L --> M[Loại bỏ nhánh cũ và flag]
~~~

Điểm quan trọng là trạng thái cờ và phiên bản ứng dụng là hai chiều thay đổi riêng. Có thể triển khai mã mà chưa phát hành chức năng; cũng có thể tắt chức năng bằng cờ mà không cần rollback artifact nếu mã cũ vẫn còn trong bản triển khai hiện tại.

## 6. Điều phối flag khi phiên bản cũ và mới cùng phục vụ

Có ba cách phổ biến để tránh bật cờ đến phiên bản chưa hỗ trợ.

### Chờ toàn bộ consumer tương thích

Cách đơn giản là chỉ bật cờ sau khi tất cả replica, worker và consumer trong phạm vi đã nâng cấp. Cần kiểm tra cả tác vụ chạy theo lịch, tiến trình ít hoạt động, vùng dự phòng và worker không nằm trong deployment chính.

Đây là cách dễ kiểm soát nhất khi cờ ảnh hưởng đến hành vi chung hoặc contract dữ liệu. Cần có bằng chứng từ inventory, deployment status hoặc version metric thay vì chỉ dựa vào việc pipeline rollout đã báo thành công.

### Targeting theo phiên bản ứng dụng

Flag service có thể nhận application version hoặc capability metadata trong evaluation context. Chính sách có thể chỉ bật cờ cho phiên bản từ 3.9 trở lên. Cách này hữu ích khi fleet có nhiều phiên bản và cần phát hành dần.

Tuy nhiên, version targeting cần được thiết kế chính xác. Phải xác định phiên bản của binary, capability thực tế và các worker có cùng khả năng hay không. Một chuỗi version có thể không phản ánh feature capability nếu các bản build khác nhau hoặc có backport. Tốt hơn nên gửi capability identifier rõ ràng, ví dụ supports_checkout_v2=true, thay vì chỉ so sánh chuỗi phiên bản.

### Tách routing theo capability

Một số hệ thống có thể định tuyến request chỉ đến backend hỗ trợ một capability. Ví dụ, endpoint mới chỉ gửi đến pool replica mới; endpoint cũ tiếp tục phục vụ các client chưa chuyển. Cách này đòi hỏi service discovery, gateway và health check hiểu capability, đồng thời tránh việc session hoặc callback đi nhầm pool.

Không nên dựa vào việc “request trước đã đến phiên bản mới” để giả định request tiếp theo cũng đến đó. Load balancer có thể chọn replica khác, trừ khi có sticky session hoặc routing theo capability được cấu hình rõ.

## 7. Phân phối cấu hình và độ nhất quán giữa các replica

Với local evaluation, các replica có thể nhận flag configuration ở những thời điểm khác nhau. Trong vài giây hoặc vài phút chuyển tiếp, một replica có thể đánh giá flag là false trong khi replica khác đã nhận true. Điều này có thể tạo hành vi khác nhau giữa các request.

Cần xác định mức nhất quán chấp nhận được:

- **Eventual consistency:** cấu hình được phân phối dần; phù hợp với release flag không yêu cầu chuyển đổi tức thời.
- **Bounded staleness:** cho phép chậm tối đa một khoảng thời gian đã định; SDK cần expose timestamp hoặc config age.
- **Strong coordination:** chỉ áp dụng khi mọi consumer đã xác nhận cùng revision hoặc một cơ chế điều phối bảo đảm chuyển đổi đồng bộ.

Đa số feature flag không cần strong consistency toàn hệ thống, nhưng một số thao tác như chuyển định dạng ghi dữ liệu hoặc kích hoạt chế độ maintenance có thể yêu cầu phối hợp chặt hơn. Không nên dùng một flag phân phối eventual để điều khiển một thay đổi cần tính nguyên tử nếu hệ thống không bảo đảm điều đó.

### Revision và snapshot cấu hình

Mỗi lần cập nhật nên có configuration revision hoặc version. SDK có thể báo revision hiện đang áp dụng; dashboard cho phép biết replica nào đã nhận cấu hình mới và replica nào đang stale.

Một lần cập nhật nhiều cờ liên quan nên được phát hành như một snapshot nhất quán nếu các cờ phụ thuộc lẫn nhau. Nếu bật từng cờ riêng lẻ, một replica có thể nhận trạng thái trung gian không hợp lệ. Có thể gom các thay đổi vào một revision duy nhất hoặc dùng một flag tổng hợp có schema rõ ràng.

### Push, polling và cache

Cơ chế push/stream giúp cấu hình đến nhanh hơn nhưng cần xử lý reconnect, event bị mất và thứ tự cập nhật. Polling đơn giản hơn nhưng tạo độ trễ và tải định kỳ. Dù dùng cơ chế nào, SDK nên có cách đồng bộ lại đầy đủ sau reconnect và phát hiện revision bị bỏ qua.

Cache cần TTL và chính sách khi cấu hình quá cũ. Với release flag thông thường, có thể tiếp tục dùng last-known-good trong một khoảng giới hạn. Với cờ an toàn hoặc kill switch, cần cơ chế ưu tiên cập nhật và cảnh báo khi replica không nhận được trạng thái mới.

Không nên gọi flag management service trên mỗi request nếu không cần thiết. Một sự cố ở control plane không nên biến thành outage của toàn bộ ứng dụng chỉ vì SDK không thể tải lại cấu hình.

## 8. Sticky targeting và phân nhóm người dùng ổn định

Khi rollout theo tỷ lệ, người dùng cần được phân nhóm ổn định. Nếu mỗi request tạo một số ngẫu nhiên mới, cùng một người có thể thấy chức năng bật ở request này và tắt ở request tiếp theo. Điều đó gây trải nghiệm không nhất quán và làm sai kết quả experiment.

Một cách phổ biến là hash định danh ổn định cùng flag key và salt:

\[
bucket = hash(subject\_id, flag\_key, salt) \bmod 100
\]

Sau đó so sánh bucket với tỷ lệ rollout. Ví dụ, bật cho bucket từ 0 đến 9 tương ứng khoảng 10% đối tượng. Khi tỷ lệ tăng từ 10% lên 20%, nhóm 10% đầu vẫn được giữ trong cohort nếu thuật toán và salt không đổi.

Định danh có thể là account ID, tenant ID hoặc user ID tùy mục tiêu. Cần chọn đúng đơn vị phân nhóm: nếu tính năng ảnh hưởng cả tổ chức, dùng tenant ID để mọi người trong tenant nhận cùng trạng thái. Không dùng dữ liệu cá nhân nhạy cảm làm hash input nếu không cần; cần tuân thủ chính sách quyền riêng tư và giới hạn việc gửi context ra dịch vụ bên ngoài.

### Sticky không đồng nghĩa session affinity

Sticky targeting giữ kết quả flag ổn định cho một subject qua nhiều lần evaluation. Session affinity giữ request của một client trên cùng replica. Hai cơ chế khác nhau. Sticky targeting vẫn hoạt động khi request đi qua nhiều replica nếu các replica dùng cùng cấu hình, thuật toán và context.

Cần bảo đảm salt, hash algorithm và subject key ổn định giữa phiên bản. Nếu một bản phát hành thay thuật toán phân nhóm hoặc đổi key, cohort có thể bị xáo trộn. Với experiment, điều đó làm mất tính liên tục của dữ liệu và gây sai lệch phân tích.

### Targeting theo môi trường và nhóm nội bộ

Nên tách môi trường development, staging và production. Cờ bật ở staging không có nghĩa tự động bật ở production. Nhóm nội bộ hoặc tài khoản thử nghiệm nên được xác định rõ, có giới hạn và được ghi nhận trong audit. Không nên dùng email hoặc danh sách cá nhân dài trong cấu hình nếu có thể dùng nhóm hoặc thuộc tính đã được quản lý.

## 9. Giá trị mặc định và hành vi khi flag service gặp lỗi

Ứng dụng cần biết cách xử lý khi:

- Flag service không truy cập được.
- SDK chưa tải cấu hình lần đầu.
- Key chưa được tạo hoặc bị xóa.
- Giá trị trả về sai kiểu hoặc không có variant mà ứng dụng hiểu.
- Cấu hình quá cũ.
- Context thiếu thuộc tính cần thiết cho targeting.
- Kết nối bị ngắt trong lúc cập nhật.

Một chính sách fallback cần được định nghĩa theo từng cờ. Ví dụ:

| Tình huống | Release flag | Kill switch | Cờ điều khiển thao tác dữ liệu |
|---|---|---|---|
| Chưa có config lần đầu | Dùng default an toàn, thường giữ chức năng mới tắt | Dùng trạng thái bảo vệ đã định nghĩa | Chặn thao tác nếu không thể xác định trạng thái an toàn |
| Mất kết nối sau khi đã tải config | Last-known-good trong giới hạn tuổi | Ưu tiên cơ chế override hoặc trạng thái local an toàn | Không dùng config stale quá giới hạn |
| Unknown key/variant | Dùng default tương thích | Chọn hành vi giảm rủi ro theo thiết kế | Trả lỗi có kiểm soát hoặc không thực hiện ghi |
| Config sai kiểu | Từ chối giá trị, ghi lỗi và dùng default | Không âm thầm bỏ qua trạng thái an toàn | Dừng bước phụ thuộc vào cấu hình sai |

Không có quy tắc chung rằng luôn fail-open hoặc luôn fail-closed. Với tính năng gợi ý, fail-closed có thể chỉ làm mất gợi ý. Với thao tác thanh toán, trạng thái không rõ ràng có thể yêu cầu từ chối giao dịch. Với kill switch dùng để tắt một tính năng nguy hiểm, việc không tải được config mới có thể khiến instance giữ trạng thái cũ; cần thiết kế đường điều khiển khẩn cấp phù hợp.

Cần phân biệt default của flag với default trong code. Nếu code mặc định false nhưng SDK trả về last-known-good true, ứng dụng vẫn có thể bật chức năng. Hành vi phải được kiểm thử trong các trạng thái mất kết nối, cold start và config stale.

## 10. Kill switch và điều khiển khẩn cấp

Kill switch là cờ cho phép tắt nhanh một chức năng hoặc đường xử lý có rủi ro. Ví dụ: dừng một thuật toán mới làm tăng tải database, tắt một tích hợp ngoài đang lỗi hoặc chuyển hệ thống sang chế độ chỉ đọc.

Kill switch cần có:

- Tên và mục tiêu rõ ràng, không dùng chung với release flag không liên quan.
- Hành vi khi bật và khi không đọc được cấu hình.
- Quyền thay đổi giới hạn cho người hoặc nhóm trực vận hành.
- Audit log, lý do, thời điểm và người thực hiện.
- Phân phối nhanh và tín hiệu xác nhận từng replica đã nhận.
- Dashboard cho biết trạng thái thực tế của fleet.
- Runbook để xác minh tác động và khôi phục.

Không nên cho rằng bấm nút tắt flag đồng nghĩa mọi replica đã dừng tính năng. Với local evaluation, cần biết thời gian propagation và replica nào còn giữ revision cũ. Trong sự cố, có thể cần tạm ngừng traffic, scale về phiên bản an toàn hoặc dùng cơ chế routing bổ sung cho tới khi trạng thái flag đã hội tụ.

Kill switch cũng không thay thế rollback. Nếu phiên bản mới đã ghi dữ liệu theo định dạng mà phiên bản cũ không hiểu, tắt flag không tự khôi phục dữ liệu. Nếu lỗi nằm trong code khởi động trước khi flag được đánh giá, kill switch cũng không thể cứu tiến trình đó.

## 11. Flag và tương thích API, database, message

Flag thường thay đổi hành vi nhưng có thể gián tiếp làm thay đổi contract hoặc dữ liệu. Cần xem xét toàn bộ đường đi.

### API

Nếu chức năng mới thêm field hoặc thay response shape, client và server cũ/mới có thể cùng tồn tại. Nên ưu tiên thay đổi additive: thêm field tùy chọn, giữ field cũ trong thời gian chuyển tiếp và không đổi ý nghĩa của field đang được sử dụng.

Nếu flag bật response mới cho một số người dùng, cần xác định gateway, cache và client có hiểu variation đó không. Cache key có thể phải bao gồm cohort hoặc variant để tránh trả response của nhóm này cho nhóm khác.

### Database schema và ghi dữ liệu

Không dùng flag để giả định schema đã sẵn sàng. Có thể áp dụng expand-and-contract:

1. Thêm schema mới theo cách tương thích với phiên bản cũ.
2. Triển khai mã có thể đọc định dạng cũ và mới, nhưng vẫn ghi định dạng cũ.
3. Bật flag cho một nhóm để bắt đầu ghi hoặc đọc định dạng mới.
4. Theo dõi dữ liệu, lỗi và khả năng đồng bộ.
5. Chuyển toàn bộ consumer và job sang định dạng mới.
6. Chỉ xóa cột hoặc đường tương thích cũ sau khi hết thời gian rollback.

Nếu phiên bản cũ còn chạy mà phiên bản mới bắt đầu ghi dữ liệu không tương thích, request sau đó có thể được định tuyến đến phiên bản cũ và thất bại. Cần kiểm tra cả read path, write path, worker, report và tác vụ khôi phục.

### Message và event

Producer mới có thể phát event với field hoặc semantics mới trong khi consumer cũ vẫn đang chạy. Flag điều khiển phát event mới cần bảo đảm consumer cũ bỏ qua field tùy chọn an toàn hoặc đã được nâng cấp trước. Nếu event có ý nghĩa nghiệp vụ mới, cần version schema hoặc event type riêng và kiểm tra compatibility.

Không bật flag phát event mới chỉ vì API replica mới đã sẵn sàng. Cần xác minh toàn bộ consumer group, retry queue, dead-letter queue và các tác vụ replay có thể gặp event mới.

## 12. Kiểm thử tổ hợp cờ và phiên bản

Khi có nhiều flag, số tổ hợp có thể tăng nhanh. Với n cờ boolean, số trạng thái lý thuyết là:

\[
2^n
\]

Nếu có 8 cờ, đã có 256 tổ hợp. Khi thêm nhiều phiên bản ứng dụng và nhiều nhóm targeting, kiểm thử toàn bộ có thể không thực tế.

Cần ưu tiên các tổ hợp có rủi ro:

- Mỗi flag ở trạng thái mặc định và trạng thái bật.
- Các cờ có phụ thuộc lẫn nhau.
- Phiên bản cũ chạy với cấu hình mới.
- Phiên bản mới chạy với config cũ hoặc stale.
- Unknown key/variant và sai kiểu.
- Flag service mất kết nối khi cold start và khi đang chạy.
- Kill switch bật trong lúc rollout.
- Cấu hình thay đổi giữa hai request của cùng một workflow.
- Producer/consumer cũ và mới cùng đọc/ghi message.
- Cache và sticky targeting qua nhiều replica.

Có thể dùng pairwise testing để bao phủ các cặp trạng thái quan trọng, kết hợp contract test và integration test cho luồng rủi ro cao. Với flag điều khiển dữ liệu hoặc thanh toán, cần kiểm thử các tổ hợp cụ thể theo nghiệp vụ thay vì chỉ dựa vào pairwise.

### Kiểm tra trước khi bật cờ

Trước khi mở rộng tỷ lệ, xác minh:

- Mọi replica và worker nhận traffic đều hỗ trợ flag.
- Config revision đã được phân phối đến tỷ lệ mục tiêu.
- Targeting context có đủ thuộc tính và không bị sai định danh.
- Metrics phân biệt được version, variant và cohort.
- Có thể tắt flag và xác nhận trạng thái đã hội tụ.
- API, database và event contract tương thích.
- Các tác vụ nền và consumer ít hoạt động đã được kiểm tra.

## 13. Quan sát kết quả phát hành theo version và variant

Chỉ nhìn tỷ lệ flag được bật không đủ để biết release có an toàn. Cần liên kết trạng thái flag với phiên bản ứng dụng và kết quả nghiệp vụ.

Các tín hiệu nên thu thập:

- Flag evaluation count theo key, variant, application version và môi trường.
- Configuration revision và config age theo instance.
- Số replica hoặc worker chưa nhận revision mới.
- Request rate, error rate và latency theo version/variant.
- Kết quả nghiệp vụ: checkout success, payment completion, order creation hoặc tác vụ hoàn tất.
- Dependency load: database connection, query latency, cache miss, broker lag và API quota.
- Số lần fallback, unknown flag, type mismatch và SDK error.
- Thời điểm bật/tắt, người thay đổi, lý do và revision.

Không đưa user ID, email, token hoặc dữ liệu cá nhân vào metric label. Cardinality cao có thể làm hệ thống metrics quá tải. Dùng cohort ID, tenant tier hoặc thuộc tính đã được kiểm soát khi cần phân tích.

### Exposure và evaluation

Evaluation là việc SDK tính giá trị cờ. Exposure là việc người dùng hoặc đối tượng thực sự được tiếp xúc với trải nghiệm do cờ quyết định. Với experiment, chỉ ghi evaluation có thể làm sai mẫu số nếu một người được đánh giá cờ nhưng không bao giờ nhìn thấy tính năng. Nên ghi exposure ở điểm thích hợp trong luồng người dùng và giữ định danh cohort ổn định.

### Phân biệt lỗi theo version

Nếu lỗi chỉ xuất hiện ở phiên bản mới, cần biết request đã được đánh giá flag nào và dùng config revision nào. Nếu cùng một variant có tỷ lệ lỗi khác nhau giữa version 3.9 và 4.0, có thể tồn tại lỗi tương thích hoặc khác biệt code path. Dashboard nên cho phép phân tích theo version, variant và dependency mà không cần log giá trị nhạy cảm.

## 14. Quyền kiểm soát và quản trị thay đổi cờ

Thay đổi flag trong production có thể ảnh hưởng đến toàn bộ người dùng dù không triển khai binary mới. Cần kiểm soát như một thay đổi production.

Nên áp dụng:

- RBAC theo môi trường và nhóm sở hữu.
- Tách quyền tạo cờ, sửa targeting và bật cờ diện rộng khi rủi ro cao.
- Approval hoặc xác nhận thứ hai cho kill switch, cờ dữ liệu và cờ ảnh hưởng thanh toán.
- Audit log không thể tùy tiện sửa, có actor, timestamp, old value, new value và reason.
- Giới hạn thay đổi theo tenant, phần trăm và thời gian.
- Quy trình khẩn cấp có người chịu trách nhiệm và hậu kiểm.
- Bảo vệ API key và quyền truy cập flag management service.

Targeting rule có thể chứa thông tin về tenant, khu vực, gói dịch vụ hoặc nhóm người dùng. Cần hạn chế dữ liệu được đưa vào context, phân quyền xem và tránh lưu thông tin cá nhân không cần thiết. Flag không được dùng để thay authorization, kiểm soát dữ liệu hoặc che giấu API nhạy cảm.

## 15. Vòng đời và loại bỏ feature flag

Flag tạm thời thường bị quên sau khi release. Qua thời gian, code có thể tích lũy nhiều nhánh cũ, làm tăng số tổ hợp kiểm thử và khiến người vận hành khó hiểu trạng thái thực tế.

Mỗi flag cần owner, mục đích, ngày tạo và ngày xem xét. Khi chức năng đã phát hành ổn định:

1. Xác nhận không còn cần rollback về nhánh cũ.
2. Chọn hành vi cuối cùng sẽ giữ lại.
3. Cập nhật code để loại bỏ nhánh không còn dùng.
4. Triển khai code đã đơn giản hóa và xác minh.
5. Xóa flag definition, targeting rule, dashboard hoặc alert tạm.
6. Xác minh không còn consumer hoặc job tham chiếu key.
7. Lưu audit và cập nhật tài liệu.

Không xóa flag trước khi mọi phiên bản còn chạy đã ngừng tham chiếu đến nó. SDK hoặc worker cũ có thể vẫn cần key để đánh giá hành vi. Với cờ vận hành dài hạn, cần phân loại rõ là permanent operational control, có owner và quy trình review định kỳ; không để cờ tạm thời vô tình trở thành cấu hình vĩnh viễn.

### Flag debt

Flag debt xuất hiện khi cờ không còn owner, ngày hết hạn hoặc nhánh code đã lỗi thời. Có thể theo dõi bằng inventory định kỳ: flag nào chưa dùng, flag nào luôn bật/tắt, flag nào có targeting trùng lặp và flag nào không còn phiên bản hỗ trợ. CI có thể cảnh báo khi flag hết hạn hoặc key bị xóa nhưng code vẫn tham chiếu.

## 16. Ví dụ: phát hành checkout mới khi hai phiên bản cùng chạy

Một hệ thống checkout có 12 replica phiên bản 3.8.0. Nhóm phát triển phiên bản 3.9.0 với luồng thanh toán mới được bảo vệ bởi flag checkout_v2. Hai phiên bản có thể cùng tồn tại trong rolling deployment.

Trình tự đề xuất:

| Giai đoạn | Phiên bản và flag | Điều kiện chuyển bước |
|---|---|---|
| 1. Chuẩn bị | Tạo checkout_v2=false ở production | Default an toàn, owner và audit đã thiết lập |
| 2. Triển khai mã | 3.8.0 và 3.9.0 cùng chạy, cờ vẫn false | 3.9.0 hỗ trợ cả checkout cũ và mới; 3.8.0 không bị ảnh hưởng |
| 3. Xác minh fleet | Tất cả API replica và worker đã lên 3.9.0 hoặc phiên bản tương thích | Không còn consumer chỉ hỗ trợ checkout cũ |
| 4. Canary | Bật cho nhóm nội bộ hoặc 1% cohort | Config revision đã đến instance mục tiêu, metrics phân tách theo variant |
| 5. Mở rộng | Tăng 5%, 10%, 25%, 50% theo checkpoint | Error rate, payment success, latency và dependency load trong ngưỡng |
| 6. Phát hành rộng | Bật cho toàn bộ đối tượng đủ điều kiện | Kết quả nghiệp vụ ổn định trong observation window |
| 7. Dọn dẹp | Loại nhánh checkout cũ và flag sau thời gian rollback | Không còn consumer cần trạng thái cũ |

Nếu trong canary, payment success giảm hoặc database connection wait tăng, nhóm dừng mở rộng và tắt cờ theo runbook. Sau khi tắt, cần xác nhận các replica đã nhận revision mới; request đang chạy có thể vẫn hoàn tất theo trạng thái đã đọc trước đó. Nếu lỗi nằm ở code khởi động hoặc schema không tương thích, cần rollback hoặc forward-fix phiên bản thay vì chỉ đổi flag.

Trong ví dụ này, việc triển khai 3.9.0 không đồng nghĩa đã phát hành checkout mới. Release chỉ bắt đầu khi cờ được bật cho nhóm mục tiêu. Việc mở rộng cờ là một chuỗi quyết định có quan sát, độc lập với quá trình thay binary.

## 17. Lỗi thường gặp và cách phòng tránh

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Bật flag khi phiên bản cũ còn nhận traffic | Replica cũ không hiểu nhánh mới | Chờ fleet tương thích hoặc dùng routing/capability targeting |
| Giả định mọi replica nhận config cùng lúc | Hành vi khác nhau giữa request | Theo dõi config revision và config age |
| Không đặt default | Cold start hoặc SDK lỗi gây hành vi không xác định | Định nghĩa default theo rủi ro từng flag |
| Đổi type hoặc ý nghĩa của key đang dùng | SDK cũ đọc sai hoặc từ chối config | Tạo key mới và chuyển đổi theo phiên bản |
| Dùng flag làm authorization | API có thể bị gọi trực tiếp dù giao diện ẩn | Kiểm tra quyền ở backend |
| Random targeting mỗi request | Người dùng liên tục đổi trải nghiệm | Dùng sticky bucket theo subject ổn định |
| Chỉ đo evaluation, không đo exposure | Kết quả experiment sai mẫu số | Ghi exposure tại điểm người dùng thực sự thấy tính năng |
| Bật flag nhưng schema chưa tương thích | Phiên bản cũ đọc/ghi dữ liệu lỗi | Dùng expand-and-contract và kiểm thử mọi consumer |
| Kill switch không có xác nhận propagation | Một số replica vẫn chạy chức năng nguy hiểm | Theo dõi revision và xác nhận trạng thái fleet |
| Không dọn cờ sau release | Tăng nhánh code và tổ hợp kiểm thử | Owner, expiry và quy trình retirement |
| Thay targeting nhưng không audit | Khó truy nguyên thay đổi production | Ghi actor, reason, old/new value và timestamp |

## 18. Checklist vận hành feature flag trong môi trường nhiều phiên bản

**Trước khi triển khai mã:**

- [ ] Mỗi flag có key duy nhất, type, default, owner và mục đích rõ ràng.
- [ ] Xác định loại cờ: release, kill switch, experiment, entitlement hay configuration.
- [ ] Kiểm tra mọi phiên bản có thể cùng chạy và trạng thái cờ mà chúng hỗ trợ.
- [ ] Xác định API, schema database, event và worker contract liên quan.
- [ ] Thiết kế hành vi khi flag service lỗi, config stale hoặc unknown variant.
- [ ] Chọn subject key, targeting và sticky behavior phù hợp.
- [ ] Xác định metrics, dashboard, ngưỡng dừng và runbook.

**Trong rollout và release:**

- [ ] Triển khai mã với chức năng mới ở trạng thái mặc định an toàn.
- [ ] Chờ mọi replica, worker và consumer liên quan đạt phiên bản tương thích.
- [ ] Xác minh config revision và độ mới trên fleet.
- [ ] Bật cho nhóm nội bộ/canary trước khi mở rộng.
- [ ] Theo dõi lỗi, latency, kết quả nghiệp vụ và tải dependency theo version/variant.
- [ ] Tăng tỷ lệ theo checkpoint, có người chịu trách nhiệm và điều kiện dừng.
- [ ] Khi tắt cờ, xác nhận propagation và xử lý request/job đang chạy.

**Sau khi phát hành:**

- [ ] Xác minh chức năng ổn định trong observation window.
- [ ] Kết thúc experiment và lưu kết quả exposure nếu có.
- [ ] Đánh giá thời điểm hết nhu cầu rollback về nhánh cũ.
- [ ] Xóa nhánh code, flag definition và targeting không còn dùng.
- [ ] Xác nhận không còn worker, job hoặc phiên bản cũ tham chiếu flag.
- [ ] Cập nhật inventory và lịch review cho cờ vận hành dài hạn.

## 19. Kết nối feature flag với chiến lược deployment và release

Deployment đưa artifact và mã hỗ trợ chức năng đến môi trường. Release quyết định nhóm người dùng nào được nhận chức năng và vào thời điểm nào. Feature flag là một công cụ để điều khiển ranh giới đó, nhưng nó cần phối hợp với phiên bản ứng dụng, cấu hình, schema dữ liệu, routing và consumer nền.

Trong giai đoạn nhiều phiên bản cùng chạy, cần giữ cờ ở trạng thái tương thích cho tới khi mọi consumer liên quan đã sẵn sàng. Sau đó, bật theo nhóm nhỏ, theo dõi kết quả và mở rộng có kiểm soát. Nếu có sự cố, tắt cờ có thể ngừng nhánh chức năng nhanh chóng khi mã vẫn hoạt động; nếu vấn đề nằm ở binary, contract hoặc dữ liệu, cần xử lý bằng rollback hoặc forward-fix tương ứng.

Khi mỗi flag có hợp đồng, owner, default, chính sách phân phối, ma trận tương thích và vòng đời rõ ràng, nhóm có thể phát hành chức năng độc lập với deployment mà không tạo ra hành vi bất nhất giữa các replica. Điều đó giúp giảm rủi ro trong rolling update, hỗ trợ canary và experiment, đồng thời giữ khả năng kiểm soát khi cần tắt nhanh một chức năng đang gặp sự cố.
