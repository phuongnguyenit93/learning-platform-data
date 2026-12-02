# Thiết lập khoảng phiên bản được phép cùng tồn tại

## 1. Vì sao cần xác định khoảng phiên bản được phép cùng tồn tại?

Trong quá trình triển khai, các phiên bản cũ và mới thường không được thay thế cùng một thời điểm. Rolling deployment cập nhật từng nhóm replica; worker có thể được triển khai sau API; client di động có thể tiếp tục dùng phiên bản cũ trong nhiều tuần; message đã nằm trong queue có thể được tạo bởi producer trước đó. Vì vậy, một hệ thống thực tế thường phải hỗ trợ nhiều phiên bản cùng tồn tại trong một khoảng thời gian.

Khoảng phiên bản được phép cùng tồn tại (compatibility window) xác định tập phiên bản có thể giao tiếp, đọc/ghi dữ liệu hoặc cùng tham gia một quy trình mà vẫn bảo đảm hợp đồng kỹ thuật và nghiệp vụ. Khoảng này có thể áp dụng cho API, ứng dụng, database schema, message/event, client, worker, agent, runtime và giao thức giữa các dịch vụ.

Ví dụ, dịch vụ orders-api đang chạy phiên bản 4.6 và chuẩn bị triển khai 4.7. Trong thời gian rolling update, cả 4.6 và 4.7 có thể nhận request. Nếu 4.7 ghi một định dạng dữ liệu mà 4.6 không đọc được, request tiếp theo được định tuyến về 4.6 có thể thất bại. Tương tự, nếu producer 4.7 phát event mới mà consumer 4.6 không hiểu, queue có thể chứa message không xử lý được dù API rollout đã hoàn tất.

Việc thiết lập compatibility window giúp nhóm xác định trước:

- Những phiên bản nào được phép cùng chạy trong giai đoạn rollout.
- Phiên bản nào có thể giao tiếp qua API hoặc protocol.
- Phiên bản nào có thể đọc và ghi cùng schema hoặc định dạng dữ liệu.
- Producer và consumer nào có thể trao đổi message trong thời gian chuyển tiếp.
- Mức phiên bản tối thiểu mà client, agent hoặc worker cần đạt.
- Khoảng thời gian có thể rollback mà không làm mất khả năng đọc dữ liệu.
- Khi nào có thể ngừng hỗ trợ phiên bản cũ và loại bỏ contract cũ.

Compatibility window không chỉ là một quy tắc đặt tên phiên bản. Nó là chính sách vận hành được kiểm chứng bằng contract, dữ liệu, hành vi và khả năng phục hồi. Một phiên bản có số lớn hơn không tự động tương thích với phiên bản trước; cần xác định rõ những cặp phiên bản nào đã được kiểm thử và được phép cùng tồn tại.

## 2. Phân biệt version range, compatibility và support policy

Ba khái niệm thường bị nhầm lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Version range | Khoảng số phiên bản được biểu diễn bằng quy tắc so sánh | >=4.6.0 và <5.0.0 |
| Compatibility | Khả năng hai thành phần hoạt động cùng nhau theo một hợp đồng cụ thể | API 4.7 vẫn chấp nhận request từ client 4.6 |
| Support policy | Cam kết vận hành về các phiên bản được kiểm thử, vá lỗi và hỗ trợ | Hỗ trợ bản hiện tại và một bản minor trước đó |

Một version range có thể được dùng để mô tả chính sách, nhưng không chứng minh tương thích. Ví dụ, >=4.6 <5.0 chỉ mô tả tập version theo cú pháp; nó không chứng minh mọi bản 4.x đều hiểu cùng schema, event hoặc cấu hình.

Cũng cần phân biệt **được phép tồn tại đồng thời** với **được hỗ trợ chính thức**. Một phiên bản cũ có thể vẫn hoạt động trong giai đoạn chuyển tiếp nhưng đã hết thời gian nhận bản vá. Ngược lại, một client cũ có thể được hỗ trợ lâu dài dù không còn chạy đồng thời với server cũ, vì server mới vẫn giữ API contract tương thích.

Một chính sách rõ ràng thường quy định:

- **Current version:** phiên bản mới nhất được phát hành.
- **Previous supported version:** phiên bản trước đó vẫn được kiểm thử hoặc nhận hỗ trợ.
- **Minimum supported version:** phiên bản thấp nhất được phép kết nối hoặc nâng cấp trực tiếp.
- **Maximum compatible version:** giới hạn trên mà một consumer đã được xác minh có thể hiểu.
- **Concurrent deployment window:** tập phiên bản được phép cùng phục vụ trong một lần rollout.
- **Rollback window:** khoảng thời gian có thể quay lại phiên bản trước mà không cần chuyển đổi dữ liệu bổ sung.
- **Deprecation window:** thời gian thông báo trước khi ngừng chấp nhận phiên bản hoặc contract cũ.

Các giá trị này có thể khác nhau theo thành phần. Một API có thể hỗ trợ client trong nhiều năm; một internal worker chỉ cần hỗ trợ phiên bản hiện tại và N-1; schema database có thể cần giữ tương thích với hai thế hệ ứng dụng trong một khoảng ngắn.

## 3. Các chiều tương thích cần được đánh giá

Một hệ thống phân tán có nhiều contract độc lập. Chỉ kiểm tra số phiên bản của ứng dụng là chưa đủ.

| Chiều tương thích | Câu hỏi cần trả lời | Ví dụ rủi ro |
|---|---|---|
| API request/response | Client và server có hiểu field, status và semantics của nhau không? | Server bỏ field mà client cũ bắt buộc |
| Database schema | Phiên bản cũ và mới có thể đọc/ghi cùng schema không? | Code cũ không đọc được dữ liệu mới |
| Message/event | Producer và consumer có hiểu schema và ý nghĩa event không? | Consumer cũ lỗi khi nhận enum mới |
| Runtime/protocol | Các thành phần có tương thích giao thức và phiên bản runtime không? | Agent mới không kết nối được control plane cũ |
| Configuration | Các phiên bản có hiểu cùng key, type và default không? | Binary cũ từ chối config field mới |
| Authentication/secret | Credential, token, certificate và thuật toán có tương thích không? | Client cũ không tin CA mới |
| Behavior/feature flag | Các phiên bản có xử lý cùng trạng thái flag và workflow không? | Request được định tuyến đến replica chưa hỗ trợ nhánh mới |
| File/artifact format | Các phiên bản có đọc được file hoặc snapshot do phiên bản kia tạo không? | Bản mới nâng format khiến bản cũ không mở được |
| Operational tooling | Migration, backup, restore và monitoring tool có hiểu trạng thái mới không? | Tool restore cũ không đọc metadata backup mới |

Cần lập danh sách producer, consumer và contract cho từng chiều. Ví dụ một dịch vụ có thể có API server, web client, mobile client, background worker, scheduler, event producer, event consumer và công cụ migration. Mỗi thành phần có chu kỳ nâng cấp riêng và có thể tạo ra một compatibility window khác nhau.

### Tương thích có hướng

Tương thích không phải lúc nào cũng đối xứng. Server mới có thể chấp nhận request của client cũ, nhưng client cũ không thể hiểu response mới. Schema mới có thể đọc dữ liệu cũ nhưng schema cũ không đọc được dữ liệu mới. Producer mới có thể phát event mà consumer cũ không hiểu, trong khi producer cũ vẫn tạo event mà consumer mới xử lý được.

Vì vậy, cần ghi rõ hướng tương thích:

- **Backward compatibility:** phiên bản mới tiếp tục hỗ trợ contract hoặc dữ liệu từ phiên bản cũ.
- **Forward compatibility:** phiên bản cũ có thể bỏ qua hoặc xử lý an toàn dữ liệu/field được tạo bởi phiên bản mới.
- **Read compatibility:** thành phần có thể đọc định dạng dữ liệu của phiên bản khác.
- **Write compatibility:** thành phần có thể ghi dữ liệu mà consumer khác hiểu.
- **Wire compatibility:** các bên trao đổi được qua giao thức và schema.
- **Operational compatibility:** có thể nâng cấp, rollback, backup hoặc restore theo trình tự được hỗ trợ.

Không nên ghi một cặp phiên bản là compatible nếu chưa chỉ rõ chiều và phạm vi. Ví dụ, ứng dụng 4.7 có thể đọc dữ liệu do 4.6 ghi nhưng chưa chắc 4.6 đọc được dữ liệu do 4.7 ghi.

## 4. Thiết lập chính sách N, N-1 và N-2

N/N-1 là cách đơn giản để giới hạn số thế hệ được hỗ trợ. N là phiên bản hiện tại; N-1 là phiên bản liền trước. Một số hệ thống cần hỗ trợ thêm N-2 do client nâng cấp chậm hoặc quy trình bảo trì kéo dài.

Ví dụ chính sách nội bộ:

| Nhóm thành phần | Khoảng được hỗ trợ | Lý do |
|---|---|---|
| Internal API server | Current và N-1 trong rolling update | Bảo đảm hai phiên bản cùng phục vụ |
| Background worker | Current và N-1 trong thời gian chuyển consumer | Tránh lỗi khi job hoặc message được xử lý bởi worker khác phiên bản |
| Web client | Current và một số bản trước theo chính sách cache/release | Người dùng có thể giữ tab hoặc bundle cũ |
| Mobile client | Một dải rộng hơn, theo thời gian nâng cấp thực tế | Người dùng không cập nhật đồng thời |
| Database schema | Tương thích với app current và N-1 trong rollback window | Bảo đảm rollback ứng dụng không làm mất khả năng đọc dữ liệu |
| Deployment agent | Agent hiện tại và một bản trước được control plane chấp nhận | Cho phép nâng cấp agent theo batch |

N/N-1 chỉ là điểm bắt đầu. Nếu client có vòng đời dài, cần hỗ trợ API contract rộng hơn. Nếu một hệ thống nội bộ có thể triển khai toàn bộ trong vài phút và không có client ngoài, có thể giới hạn window ngắn hơn, nhưng vẫn phải xét worker, queue và rollback.

### Quy tắc chọn window

Kích thước window nên dựa trên:

- Thời gian một lần rollout và khả năng phải dừng giữa chừng.
- Thời gian tối đa cần giữ rollback.
- Thời gian sống của request, session, job và message.
- Chu kỳ chạy của batch job hoặc consumer ít hoạt động.
- Tốc độ cập nhật client và agent.
- Thời gian hỗ trợ của vendor/runtime.
- Yêu cầu audit, retention và khả năng khôi phục dữ liệu.
- Chi phí duy trì nhiều nhánh code và nhiều contract.

Window quá hẹp khiến một consumer chậm nâng cấp bị ngắt kết nối. Window quá rộng làm tăng ma trận kiểm thử, số nhánh tương thích và chi phí bảo trì. Chọn window nhỏ nhất đáp ứng nhu cầu thực tế, nhưng phải có bằng chứng rằng các consumer ngoài phạm vi đã được nâng cấp hoặc có đường chuyển đổi.

## 5. SemVer và cách biểu diễn khoảng phiên bản

Semantic Versioning thường biểu diễn phiên bản theo dạng MAJOR.MINOR.PATCH:

- MAJOR tăng khi có thay đổi không tương thích theo quy ước của dự án.
- MINOR tăng khi bổ sung chức năng tương thích ngược.
- PATCH tăng khi sửa lỗi tương thích ngược.

Ví dụ:

- 4.6.2: bản vá thuộc dòng 4.6.
- 4.7.0: bổ sung chức năng tương thích trong dòng 4.
- 5.0.0: thay đổi major, có thể loại bỏ contract cũ.

SemVer giúp truyền đạt ý định thay đổi nhưng chỉ có ý nghĩa nếu nhóm tuân thủ quy ước. Một thay đổi phá vỡ tương thích được phát hành dưới PATCH vẫn có thể gây lỗi; số version không thay thế kiểm thử contract.

Ví dụ một khoảng version:

~~~text
>=4.6.0 <5.0.0
~~~

Cách biểu diễn này bao gồm các bản từ 4.6.0 trở lên nhưng chưa đến 5.0.0. Nó không đồng nghĩa mọi version trong khoảng đã được kiểm thử. Chính sách có thể cần giới hạn rõ hơn, ví dụ chỉ cho phép 4.6.x và 4.7.x trong một lần rollout.

Với package dependency, các toán tử range như caret hoặc tilde có quy tắc riêng tùy hệ sinh thái. Ví dụ caret range trong một số package manager cho phép cập nhật tương thích theo SemVer trong cùng major; cách diễn giải chi tiết cần theo công cụ cụ thể. Không nên sao chép cú pháp range từ npm, Composer, Cargo, Maven hay Python mà không kiểm tra quy tắc của hệ sinh thái.

### Không dùng version string để suy ra capability nếu không chắc chắn

Hai build có cùng version hiển thị có thể được biên dịch với feature khác nhau, backport hoặc patch nội bộ. Ngược lại, hai version khác nhau có thể hỗ trợ cùng một contract. Khi routing hoặc targeting cần biết khả năng, nên dùng capability metadata có ý nghĩa cụ thể như supports_order_v2 hoặc event_schema_max=3, thay vì chỉ so sánh chuỗi phiên bản.

## 6. Xây dựng compatibility matrix

Compatibility matrix liệt kê các cặp thành phần và trạng thái được phép. Đây là tài liệu quan trọng để nhóm phát triển, vận hành và release cùng dùng một quy tắc.

Ví dụ API server và client:

| Server | Client 4.5 | Client 4.6 | Client 4.7 |
|---|---|---|---|
| Server 4.6 | Supported | Supported | Chưa xác minh |
| Server 4.7 | Supported | Supported | Supported |
| Server 4.8 | Deprecated client 4.5 | Supported | Supported |

Ví dụ ứng dụng và database schema:

| Ứng dụng | Schema 12 | Schema 13 (expanded) | Schema 14 (contracted) |
|---|---|---|---|
| App 4.6 | Supported | Supported nếu field cũ còn nguyên | Không hỗ trợ |
| App 4.7 | Supported | Supported | Không hỗ trợ nếu đã bỏ field cũ |
| App 4.8 | Không cần hỗ trợ trong kế hoạch mới | Supported | Supported |

Ma trận cần ghi rõ trạng thái:

- **Supported:** đã kiểm thử và được phép vận hành.
- **Conditionally supported:** chỉ an toàn khi đáp ứng điều kiện cụ thể.
- **Deprecated:** vẫn hoạt động nhưng có thời hạn kết thúc.
- **Unsupported:** không được phép triển khai hoặc kết nối.
- **Unknown:** chưa có bằng chứng; không được mặc định coi là supported.

### Ma trận phải có phạm vi

Không nên tạo một ma trận duy nhất với từ compatible cho mọi thứ. Có thể tách thành:

- App version ↔ API version.
- App version ↔ schema version.
- Producer version ↔ consumer version.
- Client version ↔ server version.
- Agent version ↔ control plane version.
- Backup format ↔ restore tool version.
- Runtime version ↔ application artifact.

Mỗi ma trận nên có owner, ngày xác minh, môi trường, phiên bản test và giới hạn đã biết. Khi một thay đổi contract xảy ra, cập nhật ma trận và test tương ứng trước khi phát hành.

## 7. Định nghĩa compatibility window theo từng giai đoạn rollout

Khoảng phiên bản được phép cùng tồn tại thay đổi theo giai đoạn. Trước rollout, chỉ phiên bản cũ đang phục vụ. Trong rolling update, phiên bản cũ và mới cùng tồn tại. Sau rollout, có thể còn worker cũ, job đang chạy hoặc message cũ trong queue. Trong rollback window, hệ thống phải tiếp tục hỗ trợ phiên bản có thể được khôi phục.

Một timeline mẫu:

| Giai đoạn | Phiên bản có thể cùng tồn tại | Điều kiện |
|---|---|---|
| Trước triển khai | N | Baseline và contract hiện tại ổn định |
| Rolling update | N và N+1 | N đọc/ghi dữ liệu mà N+1 hiểu; API/event tương thích |
| Sau rollout | N+1 cùng worker hoặc client N | Contract cũ vẫn được giữ cho consumer còn hoạt động |
| Rollback window | N hoặc N+1, tùy quyết định | Schema, message và config cho phép quay lại |
| Contract cleanup | N+1 và các consumer đã nâng cấp | Không còn consumer phụ thuộc contract N |
| Sau cleanup | N+1 hoặc phiên bản được hỗ trợ tiếp theo | Phiên bản cũ đã bị loại khỏi phạm vi |

### Điều kiện trước khi mở rộng rollout

- Phiên bản mới tương thích với phiên bản cũ đang chạy.
- Mọi schema/config/message thay đổi đã ở trạng thái tương thích.
- Dependency và runtime hỗ trợ cả hai phiên bản.
- Có đủ capacity để giữ hai phiên bản cùng hoạt động.
- Health check và metrics phân biệt được lỗi theo version.
- Rollback plan đã được kiểm tra trong window dự kiến.

### Điều kiện trước khi thu hẹp window

- Không còn instance, worker, job hoặc client bắt buộc dùng version cũ.
- Không còn request hoặc session kéo dài sử dụng contract cũ.
- Queue và dead-letter queue không còn message cần consumer cũ.
- Backup và snapshot cần khôi phục đã có công cụ hỗ trợ.
- Hết thời gian rollback đã xác định.
- Telemetry xác nhận không còn consumer hoạt động trên phiên bản bị loại.
- Owner và người vận hành đã phê duyệt việc ngừng hỗ trợ.

## 8. API compatibility giữa client và server

API là contract phổ biến nhất giữa các phiên bản. Thay đổi tương thích thường là additive: thêm field tùy chọn, thêm endpoint hoặc thêm header mà consumer cũ có thể bỏ qua. Thay đổi phá vỡ có thể gồm xóa field, đổi kiểu, đổi ý nghĩa, đổi status code hoặc thay quy tắc xác thực.

### Thay đổi thường có thể tương thích

- Thêm response field tùy chọn mà client cũ bỏ qua được.
- Thêm endpoint mới mà không thay endpoint cũ.
- Thêm query parameter tùy chọn có default tương thích.
- Thêm enum value nếu mọi consumer có quy tắc xử lý unknown value.
- Mở rộng giới hạn theo cách không làm thay đổi semantics hiện tại.
- Thêm header mới mà client cũ có thể bỏ qua.

### Thay đổi có nguy cơ phá vỡ

- Xóa hoặc đổi tên field đang được client sử dụng.
- Đổi kiểu dữ liệu, ví dụ number thành string.
- Đổi đơn vị hoặc ý nghĩa của field mà không đổi tên/version.
- Thay status code hoặc error schema mà client dựa vào.
- Làm một field tùy chọn trở thành bắt buộc.
- Thay đổi thứ tự hoặc semantics của bước nghiệp vụ.
- Bắt buộc một authentication scope mới mà client cũ chưa có.

### Unknown field và enum

Client nên bỏ qua field không biết khi contract cho phép. Với enum, client cần có nhánh xử lý unknown value thay vì crash hoặc chuyển sang một hành vi mặc định nguy hiểm. Server cần giữ response có thể hiểu được với các client trong compatibility window.

Nếu thêm enum mới mà client cũ không thể xử lý, có thể dùng endpoint/API version mới, capability negotiation hoặc chỉ gửi giá trị mới đến client đã xác nhận hỗ trợ.

### Version negotiation

Có thể dùng URL version (/v1, /v2), media type, header hoặc capability negotiation. Cần tránh tạo quá nhiều version chỉ vì một field mới. API version nên thay đổi khi contract hoặc semantics không còn tương thích, còn thay đổi additive có thể được phát hành trong cùng version nếu chính sách cho phép.

Gateway và service cần thống nhất cách chọn version. Nếu gateway chuyển đổi request/response, cần kiểm thử mapping và lỗi; gateway không tự giải quyết được mọi khác biệt nghiệp vụ.

## 9. Database schema và compatibility window

Database thường là thành phần khó rollback nhất vì nhiều phiên bản ứng dụng có thể cùng đọc/ghi dữ liệu trong thời gian dài. Một thay đổi schema chỉ an toàn khi tất cả phiên bản trong window hiểu trạng thái schema và dữ liệu tương ứng.

Mẫu expand-and-contract giúp chuyển đổi theo từng bước:

1. **Expand:** thêm bảng, cột hoặc index theo cách không phá vỡ code cũ.
2. **Deploy compatible code:** triển khai ứng dụng có thể làm việc với cả schema cũ và mới.
3. **Migrate data:** backfill dữ liệu theo batch, có thể chạy lặp an toàn và theo dõi tiến độ.
4. **Switch reads/writes:** chuyển dần đọc hoặc ghi sang cấu trúc mới, có thể dùng feature flag.
5. **Verify:** xác minh dữ liệu đầy đủ, không có consumer cũ phụ thuộc field cũ.
6. **Contract:** chỉ sau khi hết rollback window mới xóa field, bảng hoặc đường tương thích cũ.

### Read/write compatibility

| Trạng thái schema | Ứng dụng cũ | Ứng dụng mới |
|---|---|---|
| Schema cũ | Đọc/ghi theo contract cũ | Chỉ an toàn nếu code mới hỗ trợ schema cũ |
| Schema expanded | Vẫn đọc/ghi field cũ | Có thể đọc cả cũ và mới, ghi theo giai đoạn |
| Schema migrated | Phải còn đường tương thích nếu app cũ tồn tại | Đọc/ghi dữ liệu mới theo chính sách |
| Schema contracted | Không còn hỗ trợ nếu app cũ cần field đã xóa | Phiên bản mới được hỗ trợ |

Không nên chạy contract migration khi một phiên bản cũ còn có thể quay lại. Việc xóa column có thể làm rollback ứng dụng thất bại dù binary cũ vẫn còn trong registry.

### Migration cần có compatibility contract

Migration nên ghi rõ:

- Schema version trước và sau.
- Phiên bản app đọc/ghi được schema đó.
- Có khóa hoặc lock nào ảnh hưởng request không.
- Backfill có idempotent và resumable không.
- Có thể dừng hoặc tiếp tục ở checkpoint nào.
- Thời gian và tải dự kiến trên database.
- Điều kiện trước khi xóa cấu trúc cũ.
- Phương án khôi phục dữ liệu nếu migration lỗi.

## 10. Message, event và queue compatibility

Message có thể tồn tại lâu hơn một lần deploy. Producer mới có thể gửi event vào queue, sau đó consumer cũ được khởi động lại và nhận message mới. Vì vậy, compatibility window cần bao phủ cả message đang chờ, retry queue, dead-letter queue và dữ liệu có thể replay.

Các nguyên tắc:

- Thêm field tùy chọn với default hoặc semantics rõ ràng.
- Consumer bỏ qua field không biết khi an toàn.
- Không đổi ý nghĩa của field đang dùng mà không đổi schema/version.
- Thêm enum value chỉ khi consumer cũ có thể xử lý unknown value.
- Dùng schema registry hoặc contract test nếu nền tảng hỗ trợ.
- Version event khi semantics thay đổi không tương thích.
- Giữ consumer mới đọc được event cũ trong thời gian chuyển tiếp.
- Xác định retention và replay window để biết bao lâu cần giữ decoder cũ.

### Ma trận producer-consumer

| Producer | Consumer cũ | Consumer mới |
|---|---|---|
| Producer cũ | Supported | Supported nếu consumer mới đọc schema cũ |
| Producer mới | Chỉ supported nếu event tương thích ngược | Supported |
| Replay event cũ | Phải có decoder còn hỗ trợ | Consumer mới cần xử lý event lịch sử |

Nếu producer mới phát event version 2 mà consumer cũ chỉ hiểu version 1, không được chuyển producer trước khi consumer tương thích được triển khai hoặc có routing/schema translation phù hợp. Ngược lại, có thể triển khai consumer mới trước vì nó thường có thể hỗ trợ cả event cũ và mới.

### Event tồn đọng và deprecation

Trước khi loại bỏ schema cũ, cần xác minh queue, retry, dead-letter và archive không còn event cũ cần đọc. Nếu retention dài 30 ngày, việc chờ một ngày không đủ chứng minh schema cũ có thể bị xóa. Có thể cần giữ decoder cũ lâu hơn hoặc thực hiện migration dữ liệu event có kiểm soát.

## 11. Configuration, feature flag và secret compatibility

Binary mới có thể thêm config key, đổi type hoặc yêu cầu secret mới. Trong rolling update, tiến trình cũ có thể đọc cùng nguồn cấu hình với tiến trình mới.

Cần:

- Thêm config key mới với default tương thích trước khi binary mới phụ thuộc vào nó.
- Không đổi type hoặc ý nghĩa key đang sử dụng.
- Giữ key cũ trong thời gian phiên bản cũ còn chạy hoặc rollback còn được phép.
- Kiểm tra config schema và validation theo từng version.
- Dùng revision để biết replica nào đã nhận cấu hình.
- Xác định fallback khi config service hoặc secret manager không truy cập được.
- Luân chuyển credential theo overlap nếu cả hai phiên bản cùng cần xác thực.
- Không bật feature flag làm thay đổi dữ liệu trước khi mọi consumer tương thích.

Secret rotation cũng cần compatibility window. Ví dụ, credential cũ và mới có thể cùng hợp lệ trong một thời gian; phiên bản mới chuyển sang credential mới, các consumer cũ được thay thế hoặc cập nhật, sau đó mới revoke credential cũ. Thu hồi quá sớm có thể làm phiên bản còn chạy mất kết nối.

## 12. Runtime, protocol và agent compatibility

Các thành phần triển khai thường phụ thuộc vào runtime hoặc control plane có vòng đời riêng. Ví dụ application runtime, container runtime, orchestrator API, deployment agent, node agent, service mesh sidecar và monitoring agent.

Cần xác định:

- Phiên bản runtime tối thiểu và tối đa được artifact hỗ trợ.
- Protocol/API version giữa agent và control plane.
- Khả năng agent cũ đọc cấu hình hoặc metadata mới.
- Khả năng control plane mới tiếp tục quản lý agent cũ.
- Phiên bản OS, kernel, architecture và thư viện hệ thống.
- Tương thích giữa sidecar/proxy và application protocol.
- Khả năng backup/restore giữa các phiên bản công cụ.
- Thứ tự nâng cấp được vendor hoặc dự án hỗ trợ.

Một số hệ thống yêu cầu nâng cấp control plane trước worker/node agent; hệ thống khác yêu cầu agent nâng cấp theo từng bước. Không nên suy luận thứ tự chỉ từ số version. Cần tham chiếu compatibility matrix của nền tảng và thử nghiệm trên staging.

### Agent và control plane

Nếu agent gửi heartbeat hoặc report schema mới, control plane cũ có thể không hiểu. Nếu control plane mới gửi command mới, agent cũ có thể bỏ qua hoặc thực hiện sai. Cần giữ protocol version, capability negotiation và đường tương thích trong quá trình nâng cấp. Khi agent quá cũ, control plane có thể từ chối kết nối có thông báo và hướng dẫn nâng cấp, thay vì để lỗi khó chẩn đoán.

## 13. Rollback window và khả năng đọc dữ liệu sau rollback

Rollback ứng dụng chỉ an toàn khi phiên bản được khôi phục vẫn có thể làm việc với trạng thái dữ liệu, cấu hình và dependency hiện tại. Không phải mọi thay đổi đều có thể đảo ngược bằng cách đổi image.

Cần xác định rollback window dựa trên:

- Thời gian quan sát sau phát hành.
- Thời gian phát hiện lỗi có độ trễ.
- Thời gian cần khôi phục phiên bản trước.
- Thời gian request/job/message cũ còn tồn tại.
- Thời gian giữ schema tương thích.
- Thời gian credential cũ còn hợp lệ nếu cần chuyển lại.
- Khả năng phục hồi backup và thời gian restore.

Ví dụ, nếu database schema đã được expand nhưng chưa contract, rollback app thường có thể an toàn hơn vì field cũ vẫn tồn tại. Nếu schema đã contract và xóa field cũ, phiên bản trước có thể không khởi động hoặc không truy vấn được. Vì vậy, contract migration thường phải chờ hết rollback window.

### Rollback và forward-fix

- **Rollback:** quay lại phiên bản trước khi contract và dữ liệu vẫn tương thích.
- **Forward-fix:** triển khai bản mới sửa lỗi khi dữ liệu đã chuyển sang định dạng mà bản cũ không hỗ trợ.
- **Compensation:** thực hiện hành động bù cho tác động nghiệp vụ không thể đảo ngược trực tiếp.

Compatibility policy cần ghi rõ khi nào rollback được phép và khi nào chỉ có thể forward-fix. Không nên hứa rollback vô điều kiện nếu migration đã thay đổi semantics hoặc dữ liệu.

## 14. Deprecation và thu hẹp khoảng phiên bản

Một compatibility window cần có điểm kết thúc. Nếu tiếp tục hỗ trợ mọi version mãi mãi, chi phí kiểm thử và bảo trì sẽ tăng, đồng thời khó loại bỏ contract lỗi thời.

Quy trình deprecation nên có:

1. Xác định version hoặc contract sẽ ngừng hỗ trợ.
2. Kiểm tra usage thực tế theo client, tenant, agent và consumer.
3. Công bố ngày deprecation và ngày ngừng chấp nhận.
4. Cung cấp hướng dẫn nâng cấp, endpoint hoặc contract thay thế.
5. Có metric và cảnh báo cho consumer còn dùng version cũ.
6. Hỗ trợ chuyển đổi theo nhóm và xác minh sau chuyển.
7. Ngừng chấp nhận version cũ sau khi đáp ứng điều kiện.
8. Xóa code tương thích, schema hoặc config cũ sau khi hết rollback/retention window.

### Không dùng ngày lịch làm điều kiện duy nhất

Ngày kết thúc là mốc quản trị, nhưng việc loại bỏ cần dựa trên bằng chứng. Nếu vẫn có client quan trọng sử dụng version cũ, nhóm cần biết chủ sở hữu, tác động và ngoại lệ. Có thể đặt ngày cuối cùng nhưng vẫn có quy trình gia hạn có kiểm soát. Không nên xóa contract chỉ vì ngày đã đến nếu chưa xác minh dữ liệu, queue và consumer.

### Telemetry để biết ai còn dùng phiên bản cũ

Thu thập version/capability ở mức phù hợp:

- Client version và API version.
- App build hoặc deployment revision.
- Agent/control plane version.
- Producer/consumer schema version.
- Config revision và schema version.
- Last-seen timestamp và môi trường.
- Số request, lỗi và tenant đang sử dụng contract cũ.

Không đưa định danh cá nhân hoặc dữ liệu nhạy cảm vào metric label. Dùng nhóm, tenant identifier đã được kiểm soát hoặc số liệu tổng hợp. Telemetry cần có freshness; một client không xuất hiện trong vài giờ chưa chắc đã ngừng hoạt động nếu nó chỉ kết nối định kỳ.

## 15. Kiểm thử compatibility window

Kiểm thử một phiên bản đơn lẻ không chứng minh rằng nhiều phiên bản có thể cùng tồn tại. Cần kiểm tra các cặp và chuỗi nâng cấp/rollback nằm trong window.

Các loại kiểm thử:

- **Contract tests:** xác minh request/response, schema và semantics giữa producer/consumer.
- **Consumer-driven contract tests:** consumer công bố contract mà provider phải tiếp tục đáp ứng.
- **Schema compatibility tests:** kiểm tra backward/forward compatibility của API, database hoặc event schema.
- **Version skew tests:** chạy phiên bản cũ và mới cùng lúc.
- **Upgrade tests:** nâng cấp theo đúng thứ tự production.
- **Downgrade/rollback tests:** quay lại phiên bản trước khi dữ liệu đã ở trạng thái chuyển tiếp.
- **Replay tests:** đọc event/message cũ bằng consumer mới và kiểm tra consumer cũ với event mới nếu chính sách cho phép.
- **Config skew tests:** binary mới với config cũ và binary cũ với config mới.
- **Runtime matrix tests:** kiểm tra các phiên bản runtime, agent hoặc protocol được hỗ trợ.

### Ưu tiên tổ hợp rủi ro

Nếu có nhiều thành phần và nhiều version, số tổ hợp có thể tăng rất nhanh. Không nhất thiết kiểm thử mọi tổ hợp lý thuyết, nhưng phải kiểm thử các tổ hợp có thể xuất hiện trong rollout và rollback:

- N với N+1 trong cùng service pool.
- Producer N+1 với consumer N.
- Producer N với consumer N+1.
- App N với schema expanded.
- App N+1 với schema expanded.
- App N với config revision mới.
- Agent cũ với control plane mới và ngược lại nếu được hỗ trợ.
- Rollback app sau khi migration đã chạy.
- Restore backup bằng tool version được hỗ trợ.

Mỗi test cần ghi version, contract/schema revision, môi trường, kết quả và giới hạn. Một ma trận chưa được kiểm thử phải ở trạng thái Unknown hoặc Conditionally supported, không tự động nâng thành Supported.

## 16. Ví dụ: thiết lập compatibility window cho orders-service

Một hệ thống orders-service hiện chạy phiên bản 4.6.2. Nhóm chuẩn bị phát hành 4.7.0, bổ sung field delivery_window và thay đổi event OrderUpdated. Hệ thống có API replicas, background workers và consumer từ hệ thống kho.

Chính sách đề xuất:

- Trong rolling update, app 4.6.2 và 4.7.0 được phép cùng chạy.
- Schema database được expand trước, giữ các field cũ.
- App 4.7.0 có thể đọc dữ liệu cũ và mới; ban đầu vẫn ghi theo contract tương thích.
- API response thêm delivery_window dạng optional; client cũ bỏ qua field này.
- Event OrderUpdated v2 chỉ được phát sau khi mọi consumer cần xử lý đã hỗ trợ schema v2.
- Worker 4.6.2 và 4.7.0 cùng đọc queue trong thời gian chuyển tiếp; worker mới phải đọc được event v1.
- Rollback về 4.6.2 chỉ được phép trước khi contract schema cũ bị loại bỏ.
- Sau thời gian rollback, nhóm chuyển toàn bộ producer/consumer sang contract mới và lên lịch loại bỏ field cũ.

| Thành phần | Phiên bản hoặc schema | Trạng thái cùng tồn tại |
|---|---|---|
| API app | 4.6.2 + 4.7.0 | Supported trong rolling window |
| Database | Schema 21 + expanded 22 | Supported cho cả hai app |
| API client | Client 4.5 đến 4.7 | Supported nếu chỉ dùng contract đã công bố |
| Event producer | v1 và v2 | Chỉ bật v2 sau khi consumer tương thích |
| Worker | 4.6.2 + 4.7.0 | Supported nếu worker mới đọc được event v1 |
| Rollback | 4.7.0 về 4.6.2 | Supported trước contract migration |
| Schema cleanup | Loại field cũ | Chỉ sau khi hết rollback và không còn consumer cũ |

Trong canary, nhóm theo dõi lỗi API, tỷ lệ xử lý OrderUpdated, consumer lag, lỗi deserialize và số request của client cũ. Nếu worker mới không đọc được event v1, dừng rollout worker và giữ producer ở v1. Nếu API mới gây lỗi nhưng schema vẫn expanded, có thể rollback app về 4.6.2 mà không cần đảo migration.

Ví dụ này cho thấy compatibility window được định nghĩa riêng cho API, database, event và worker. Không nên coi toàn bộ hệ thống có một version duy nhất.

## 17. Xử lý khi phát hiện phiên bản nằm ngoài window

Một client hoặc agent có thể kết nối với version không còn được hỗ trợ. Hệ thống cần phản hồi có thể chẩn đoán và không gây lỗi dây chuyền.

Có thể áp dụng:

- Trả lỗi rõ ràng kèm minimum supported version và hướng dẫn nâng cấp.
- Từ chối command hoặc thao tác không tương thích trước khi tạo side effect.
- Giữ endpoint nâng cấp hoặc health/status endpoint cần thiết để client có thể phục hồi.
- Ghi metric theo version bị từ chối và cảnh báo owner.
- Không âm thầm diễn giải sai field hoặc enum không biết.
- Có quy trình ngoại lệ tạm thời, owner và thời hạn rõ ràng.
- Không tự động xóa dữ liệu hoặc session của client chỉ vì version cũ.

Với request ghi dữ liệu, nếu không chắc contract tương thích, nên từ chối trước khi thực hiện side effect. Với read-only endpoint, có thể cung cấp response tương thích cũ nếu chính sách cho phép. Quyết định phụ thuộc tính đúng đắn và rủi ro nghiệp vụ.

### Hành vi khi không xác định được version

Nếu client không gửi version hoặc capability metadata, server cần có quy tắc mặc định rõ ràng. Có thể coi client là phiên bản legacy và chỉ trả contract ổn định; hoặc yêu cầu client gửi version cho endpoint mới. Không nên mặc định mọi client không khai báo version đều hỗ trợ contract mới.

## 18. Quản trị và ownership của compatibility policy

Compatibility window ảnh hưởng đến nhiều nhóm: phát triển ứng dụng, database, platform, security, API consumer và vận hành. Cần xác định ai sở hữu từng contract và ai phê duyệt việc mở rộng hoặc thu hẹp window.

Một policy tốt cần có:

- Owner của service và từng contract.
- Version hiện tại, minimum/maximum supported và thời hạn hỗ trợ.
- Ma trận tương thích theo chiều.
- Release notes và migration guide.
- Test evidence và ngày xác minh gần nhất.
- Ngưỡng deprecation và retirement.
- Rollback window và điều kiện đóng.
- Ngoại lệ có người phê duyệt, lý do và expiry.
- Dashboard/alert cho consumer ngoài window.

Có thể lưu policy dưới dạng tài liệu hoặc metadata có cấu trúc trong hệ thống quản lý release. Nếu dùng file cấu hình máy đọc được, cần schema validation, review và version control. Không nên để version range được định nghĩa khác nhau ở gateway, SDK, worker và tài liệu mà không có nguồn sự thật thống nhất.

## 19. Checklist thiết lập và duy trì compatibility window

**Xác định phạm vi:**

- [ ] Liệt kê app, API, client, worker, producer, consumer, agent và runtime.
- [ ] Xác định contract và chiều tương thích cho từng cặp.
- [ ] Phân biệt version range, compatibility và support policy.
- [ ] Chọn N/N-1 hoặc window phù hợp với vòng đời consumer.
- [ ] Ghi minimum/maximum supported, rollback window và deprecation window.

**Trước khi rollout:**

- [ ] Lập compatibility matrix cho phiên bản cũ và mới.
- [ ] Xác minh API, database schema, event, config, secret và runtime.
- [ ] Kiểm tra khả năng đọc/ghi dữ liệu theo cả hai chiều cần thiết.
- [ ] Mở rộng schema hoặc contract trước khi triển khai consumer mới.
- [ ] Xác minh worker, job định kỳ, queue và client còn hoạt động.
- [ ] Chạy contract, version skew, upgrade và rollback tests.
- [ ] Đặt điều kiện dừng nếu có consumer không tương thích.

**Trong rollout và rollback window:**

- [ ] Theo dõi version/capability thực tế của mọi consumer.
- [ ] Phân biệt supported, conditional, deprecated, unsupported và unknown.
- [ ] Chỉ bật producer/schema mới sau khi consumer tương thích.
- [ ] Giữ cấu trúc dữ liệu và config cũ trong thời gian rollback.
- [ ] Theo dõi request, event, queue và session còn dùng contract cũ.
- [ ] Ghi nhận mọi ngoại lệ và thời hạn xử lý.

**Trước khi thu hẹp window:**

- [ ] Không còn consumer đang hoạt động cần version cũ.
- [ ] Không còn message, job hoặc session cần decoder/contract cũ.
- [ ] Backup và restore tool hỗ trợ schema/format hiện tại.
- [ ] Hết rollback window và owner xác nhận.
- [ ] Đã công bố deprecation và hướng dẫn nâng cấp.
- [ ] Có telemetry đủ mới chứng minh mức sử dụng version cũ đã về ngưỡng chấp nhận.
- [ ] Chỉ contract cũ được loại bỏ sau khi mọi phụ thuộc đã được chuyển.

## 20. Kết nối compatibility window với độ tin cậy triển khai

Thiết lập khoảng phiên bản được phép cùng tồn tại giúp biến giả định “phiên bản mới tương thích với phiên bản cũ” thành một chính sách có thể kiểm tra. Chính sách phải bao phủ API, dữ liệu, event, cấu hình, secret, runtime và các consumer có chu kỳ nâng cấp khác nhau. Compatibility matrix cho biết cặp nào được phép; version range mô tả phạm vi; contract test và telemetry cung cấp bằng chứng.

Trong rollout, giữ phiên bản cũ và mới cùng hoạt động chỉ an toàn khi mọi contract liên quan hỗ trợ trạng thái chuyển tiếp. Trong rollback window, schema, message và cấu hình phải còn đủ tương thích để phiên bản trước tiếp tục hoạt động. Chỉ thu hẹp window sau khi consumer cũ đã được chuyển, dữ liệu đã xác minh và không còn tác vụ cần contract cũ.

Khi mỗi thành phần có owner, khoảng hỗ trợ, điều kiện tương thích, bằng chứng kiểm thử và ngày deprecation rõ ràng, nhóm có thể triển khai theo từng bước, xử lý version skew có kiểm soát và giảm nguy cơ một phiên bản mới làm gián đoạn các consumer vẫn đang hoạt động.
