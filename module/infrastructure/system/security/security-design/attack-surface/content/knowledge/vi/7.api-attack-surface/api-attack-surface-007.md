# Undocumented endpoint

Undocumented endpoint là endpoint API đang tồn tại hoặc có thể được gọi trong một môi trường nhưng không được mô tả đầy đủ trong tài liệu, catalog hoặc quy trình quản lý giao diện của tổ chức. Endpoint có thể được triển khai hợp lệ nhưng tài liệu chưa cập nhật, chỉ được dùng bởi một ứng dụng nội bộ, được tạo cho mục đích thử nghiệm, còn sót lại sau migration hoặc được một nhóm khác vận hành mà nhóm bảo mật chưa biết.

Trong quản lý API attack surface, endpoint không được tài liệu hóa tạo ra khoảng trống về khả năng quan sát và trách nhiệm. Nhóm có thể không biết endpoint nhận loại dữ liệu nào, ai được gọi, quyền gì được áp dụng, backend nào được tác động hoặc endpoint còn cần thiết hay không. Vì vậy, một endpoint không có trong OpenAPI hoặc API catalog không tự động là lỗ hổng, nhưng là một phát hiện cần xác minh và quản lý.

Mục tiêu của việc tìm undocumented endpoint là phát hiện giao diện API ngoài inventory, xác định chủ sở hữu và mục đích, kiểm tra exposure cùng kiểm soát, cập nhật tài liệu và xử lý endpoint dư thừa hoặc phơi lộ sai. Hoạt động này cần kết hợp dữ liệu từ mã nguồn, gateway, runtime, log, client, cloud và nhóm vận hành; đồng thời giữ phạm vi kiểm tra rõ ràng để tránh tác động đến dịch vụ không thuộc quyền quản lý.

## 1. Undocumented endpoint là gì?

Endpoint API là một điểm mà client hoặc một hệ thống khác có thể gửi request để đọc dữ liệu, thay đổi trạng thái hoặc kích hoạt một hành động. Endpoint thường được mô tả bằng host, path, HTTP method, giao thức, schema, cơ chế xác thực và hành vi xử lý.

Một endpoint được xem là undocumented khi thông tin mô tả không tồn tại, không đầy đủ, không còn đúng với runtime hoặc không được lưu ở nơi mà các nhóm chịu trách nhiệm có thể tìm thấy. Tình trạng này có nhiều dạng:

- **Undocumented endpoint:** route hoạt động nhưng không có trong OpenAPI, API catalog hoặc tài liệu thiết kế.
- **Shadow API:** API được một nhóm, sản phẩm hoặc nhà cung cấp tạo và sử dụng ngoài quy trình quản lý API chính thức.
- **Zombie endpoint:** endpoint cũ vẫn được triển khai hoặc nhận request dù ứng dụng đã chuyển sang phiên bản mới.
- **Orphan endpoint:** endpoint còn tồn tại nhưng không xác định được owner hoặc đơn vị chịu trách nhiệm.
- **Debug/test endpoint:** route phục vụ debug, kiểm thử, migration hoặc vận hành bị đưa vào môi trường không phù hợp hoặc không được gỡ bỏ.
- **Undocumented version:** phiên bản API cũ hoặc biến thể nội bộ còn hoạt động nhưng không được ghi trong danh mục hiện tại.

Các khái niệm này có thể chồng lấn. Một route cũ có thể vừa là zombie endpoint vừa là orphan endpoint. Khi ghi nhận, nên mô tả trạng thái thực tế và nguyên nhân đã xác minh thay vì chỉ gắn một nhãn chung.

### Vì sao endpoint không có tài liệu?

Một số nguyên nhân thường gặp:

- Nhóm phát triển thêm route nhưng quên cập nhật OpenAPI hoặc service catalog.
- Gateway hoặc reverse proxy giữ route sau khi backend đã thay đổi.
- Mobile app, desktop client hoặc đối tác sử dụng API riêng chưa được đăng ký.
- Endpoint được tạo để hỗ trợ migration, vận hành hoặc khắc phục sự cố rồi bị bỏ lại.
- Một nhóm sản phẩm tự triển khai dịch vụ hoặc SaaS integration ngoài quy trình quản lý chung.
- API version cũ vẫn được client cũ sử dụng nên chưa được tắt.
- Tài liệu tồn tại nhưng nằm trong repository, workspace hoặc hệ thống khác mà nhóm kiểm kê chưa thu thập.

## 2. Vì sao undocumented endpoint làm tăng attack surface?

Một endpoint không được ghi nhận có thể không được đưa vào threat model, kiểm thử bảo mật, rà soát quyền hoặc quy trình thay đổi. Điều này làm giảm khả năng phát hiện sai cấu hình và khiến việc xử lý sự cố khó hơn.

Các rủi ro có thể xuất hiện:

- **Exposure không được phê duyệt:** endpoint nội bộ hoặc debug có thể được công khai qua gateway, load balancer hoặc route rewrite.
- **Authentication không nhất quán:** route cũ có thể bỏ qua middleware xác thực đang được áp dụng cho API mới.
- **Broken authorization:** endpoint có thể truy cập object hoặc tenant mà caller không sở hữu.
- **Dữ liệu vượt nhu cầu:** response có thể trả thêm trường nhạy cảm hoặc dữ liệu nội bộ.
- **Chức năng đặc quyền:** route có thể tạo user, thay đổi role, export dữ liệu, chạy tác vụ hoặc thay đổi cấu hình.
- **Phiên bản lỗi thời:** endpoint cũ có thể dùng thư viện, cơ chế token hoặc logic bảo mật đã bị thay thế.
- **Thiếu giám sát:** log, alert và owner chưa được cấu hình nên request bất thường không được xử lý kịp thời.
- **Phụ thuộc mồ côi:** endpoint có thể tiếp tục gọi database, queue, cloud API hoặc dịch vụ bên thứ ba dù không còn nhu cầu nghiệp vụ.

Không phải mọi endpoint không có tài liệu đều nguy hiểm. Một route có thể được kiểm soát tốt và chỉ thiếu trang mô tả. Mức rủi ro cần được đánh giá theo khả năng tiếp cận, chức năng, dữ liệu, danh tính, quyền và hậu quả nếu bị lạm dụng.

## 3. Phân biệt thiếu tài liệu với endpoint trái phép

Khi phát hiện một route không có trong catalog, không nên kết luận ngay rằng route đó được tạo trái phép hoặc cần xóa. Trước tiên cần xác minh liệu endpoint có thuộc hệ thống được quản lý, có owner, có caller hợp lệ và có phê duyệt tương ứng hay không.

| Tình huống | Dấu hiệu | Hướng xác minh |
|---|---|---|
| Tài liệu bị thiếu | Route có trong source code và deployment, owner xác nhận chức năng hợp lệ | Bổ sung tài liệu, schema, owner và kiểm soát |
| API shadow | Một nhóm hoặc sản phẩm triển khai ngoài catalog chung | Xác định đơn vị sở hữu, dữ liệu và quy trình đưa vào quản lý |
| Endpoint zombie | Route cũ vẫn được gateway hoặc backend phục vụ | Kiểm tra client còn sử dụng, dependency và kế hoạch decommission |
| Endpoint orphan | Không xác định được owner hoặc mục đích | Đối chiếu lịch sử triển khai, IaC, log và đơn vị nghiệp vụ |
| Endpoint trái phép | Không có phê duyệt, owner từ chối hoặc cấu hình vi phạm policy | Chuyển quy trình xử lý sự cố/vi phạm thay đổi theo chính sách |
| Endpoint được tài liệu ở nguồn khác | Có tài liệu nhưng chưa đồng bộ vào catalog chính | Liên kết nguồn có thẩm quyền và cập nhật chỉ mục |

Một endpoint chỉ nên bị ngừng khi đã đánh giá caller và phụ thuộc, có owner hoặc người có thẩm quyền xác nhận, và có kế hoạch thay đổi phù hợp. Nếu endpoint tạo ra rủi ro nghiêm trọng, cần áp dụng quy trình ứng phó hoặc giảm exposure khẩn cấp theo thẩm quyền tổ chức.

## 4. Nguồn phát hiện undocumented endpoint

Không có nguồn đơn lẻ nào cho thấy đầy đủ API đang tồn tại. Cần đối chiếu các nguồn khai báo, cấu hình và runtime.

| Nguồn | Có thể phát hiện | Điểm cần lưu ý |
|---|---|---|
| API gateway và ingress | Host, route, method, backend mapping, auth policy | Có thể không thấy route truy cập trực tiếp vào backend |
| Reverse proxy/load balancer | Listener, path rule, rewrite, upstream | Cấu hình frontend có thể khác route backend |
| Router/controller trong source code | Route, method, handler, middleware | Có route chưa được deploy hoặc feature flag chưa bật |
| OpenAPI/Swagger và API catalog | Endpoint đã được công bố, schema, owner | Tài liệu có thể cũ, thiếu route nội bộ hoặc chỉ mô tả một phiên bản |
| Access log/WAF log | Request thực tế, host, path, method, status, source | Chỉ phản ánh lưu lượng đi qua nguồn log trong thời gian quan sát |
| APM/tracing | Service, route template, caller, downstream dependency | Có thể chuẩn hóa path hoặc bỏ qua request không được instrument |
| Mobile/desktop client và SDK | API mà client thực tế gọi, version và host | Cần kiểm tra hợp lệ trong ứng dụng và môi trường thử nghiệm |
| IaC/deployment manifest | Ingress, gateway, service route, hostname và policy | Cấu hình mong muốn có thể khác runtime |
| DNS/certificate inventory | Hostname và endpoint liên quan | DNS không chứng minh API route đang hoạt động |
| Service mesh/service registry | Service-to-service route, identity và policy | Có thể bỏ sót traffic ngoài mesh |
| Ticket/change record | Endpoint được thêm cho migration, support hoặc sự cố | Thông tin có thể nằm trong quy trình riêng hoặc đã quá hạn |
| Nhóm vận hành/đối tác | API vận hành hoặc tích hợp được dùng thực tế | Cần xác nhận bằng nguồn kỹ thuật và owner |

### Kết hợp nguồn khai báo và runtime

Source code cho biết route được định nghĩa; gateway cho biết route nào được định tuyến; access log cho biết request nào đã đi qua; APM cho biết handler và dependency được quan sát; API catalog cho biết giao diện được công bố. So sánh các tập dữ liệu này giúp nhận ra:

- Route runtime không có trong tài liệu.
- Route trong tài liệu không còn tồn tại hoặc không thể tiếp cận.
- Route backend có thể được gọi trực tiếp để bỏ qua gateway.
- Endpoint chỉ xuất hiện trong một môi trường hoặc một client version.
- Route cũ vẫn nhận request sau khi đã có phiên bản thay thế.

Log không phải danh sách đầy đủ. Endpoint ít dùng, chỉ hoạt động theo lịch, chỉ được gọi trong quy trình khôi phục hoặc chỉ phục vụ một đối tác có thể không xuất hiện trong khoảng thời gian log được xem xét. Hãy ghi rõ thời gian, môi trường và nguồn log khi kết luận về độ bao phủ.

## 5. Quy trình discovery có kiểm soát

Việc tìm endpoint cần giới hạn theo ứng dụng, domain, môi trường, gateway, account và nguồn dữ liệu mà tổ chức có quyền kiểm tra. Không suy rộng phạm vi từ một hostname sang mọi hạ tầng cùng nhà cung cấp.

Quy trình cơ bản:

1. **Xác định phạm vi:** liệt kê ứng dụng, host, API gateway, môi trường, account và tài sản loại trừ.
2. **Thu thập inventory hiện tại:** lấy OpenAPI, API catalog, router, gateway routes và service registry.
3. **Thu thập runtime evidence:** lấy access log, WAF log, APM trace và telemetry từ khoảng thời gian phù hợp.
4. **Chuẩn hóa route:** chuẩn hóa host, path template, method, version và environment.
5. **Đối chiếu:** tìm route có runtime evidence nhưng thiếu trong tài liệu hoặc catalog.
6. **Xác minh:** kiểm tra route trong source/deployment và xác định owner, caller, auth, dữ liệu cùng dependency.
7. **Phân loại:** thiếu tài liệu, shadow, zombie, orphan, debug/test hoặc trái phép theo bằng chứng.
8. **Đánh giá rủi ro:** xác định exposure, chức năng, quyền, dữ liệu và tác động.
9. **Giao xử lý:** bổ sung tài liệu, gia cố, giới hạn exposure hoặc decommission theo quy trình.
10. **Xác minh lại:** kiểm tra thay đổi và cập nhật inventory, bằng chứng cùng trạng thái.

Ưu tiên phân tích dữ liệu đã có trước khi gửi request chủ động. Nếu cần xác minh endpoint bằng active discovery, chỉ gọi route được phép với số lượng request, tài khoản và dữ liệu thử nghiệm đã xác định. Không dò quét tùy tiện các hệ thống bên thứ ba hoặc thực hiện hành động ghi/xóa chỉ để xác nhận endpoint tồn tại.

## 6. Chuẩn hóa endpoint trước khi so sánh

Các nguồn khác nhau thường biểu diễn cùng endpoint theo cách khác nhau. Ví dụ, gateway log có thể ghi `/api/v1/orders/1001`, APM ghi `/api/v1/orders/{id}` và OpenAPI ghi `/orders/{orderId}` dưới server base path `/api/v1`. Nếu không chuẩn hóa, hệ thống có thể đếm trùng hoặc bỏ sót sai lệch.

Các trường cần chuẩn hóa:

- Host hoặc virtual host, bao gồm scheme và port khi cần.
- Base path và route template.
- HTTP method, content type và API version.
- Path parameter và query parameter quan trọng.
- Backend service, handler hoặc operation.
- Environment, tenant boundary và exposure.
- Route rewrite hoặc prefix được thêm/bỏ tại gateway.
- Trạng thái: active, deprecated, retired, unknown.

Không dùng URL có ID thực tế làm định danh endpoint. Ví dụ `/users/101` và `/users/202` thường thuộc route template `/users/{userId}`. Tuy nhiên, nếu hai host hoặc hai method khác nhau, cần giữ thành các entry riêng vì caller, quyền và exposure có thể khác nhau.

Một endpoint GraphQL có thể chỉ có một URL nhưng nhiều query, mutation và subscription. Với trường hợp đó, inventory cần bổ sung operation và resolver quan trọng; không thể kết luận rằng toàn bộ API chỉ có một hành vi dựa trên path `/graphql`.

## 7. Xác minh endpoint phát hiện được

Sau khi tìm thấy route chưa có trong tài liệu, hãy xác minh bằng nguồn ít tác động trước. Mục tiêu là hiểu route thuộc ứng dụng nào, được triển khai ở đâu, có caller hợp lệ không và thực hiện hành động gì.

Các câu hỏi xác minh:

- Route xuất hiện ở source code, gateway, ingress hoặc deployment nào?
- Host, path, method và version thực tế là gì?
- Endpoint có hoạt động ở production, staging hay chỉ ở môi trường nội bộ?
- Ai gọi endpoint: browser, mobile app, job, workload, đối tác hay admin?
- Cơ chế xác thực và phân quyền được áp dụng ở gateway và backend như thế nào?
- Endpoint nhận dữ liệu gì, trả về gì và tác động đến tài nguyên nào?
- Có downstream dependency như database, queue, cloud API hoặc third-party service không?
- Ai là business owner, technical owner và nhóm vận hành?
- Có change record, yêu cầu nghiệp vụ hoặc tài liệu nằm ở nguồn khác không?
- Có client hoặc quy trình còn phụ thuộc endpoint không?

Ưu tiên đọc cấu hình, source code, tài liệu triển khai và log. Nếu cần gửi request, dùng endpoint health hoặc thao tác đọc an toàn đã được owner chấp thuận, tài khoản thử nghiệm và dữ liệu không nhạy cảm. Không thử khai thác, dò credential hoặc thay đổi trạng thái dữ liệu khi nhiệm vụ chỉ là discovery.

## 8. Phân tích xác thực và phân quyền

Endpoint không được tài liệu hóa có thể không tuân theo policy chung. Cần kiểm tra cả lớp gateway và backend vì một route có thể được truy cập qua đường trực tiếp hoặc qua nhiều listener.

### Authentication

Xác định endpoint có chấp nhận anonymous request hay yêu cầu session, OAuth/OIDC token, API key, mTLS hoặc workload identity. Kiểm tra token được xác minh ở đâu, issuer/audience/scope có phù hợp không và credential có thể bị thu hồi như thế nào.

Đặc biệt chú ý các endpoint:

- Login, password reset, account recovery và MFA management.
- API key/token creation hoặc revoke.
- Callback OAuth/OIDC/SAML.
- Endpoint nội bộ dùng shared secret hoặc header do proxy thêm.
- Route debug hoặc migration vốn được giả định chỉ chạy trong mạng nội bộ.

### Authorization

Đã đăng nhập không có nghĩa là được phép thực hiện mọi hành động. Kiểm tra quyền theo chức năng, đối tượng và tenant ở phía server. Một endpoint đọc `/users/{id}` cần xác minh caller được xem user tương ứng; endpoint export cần kiểm tra phạm vi dữ liệu; endpoint quản trị cần kiểm tra role và ngữ cảnh truy cập.

Không tin user ID, tenant ID, role hoặc trạng thái admin do client gửi. Nếu gateway xác thực token, backend vẫn cần xác minh quyền nghiệp vụ và quyền với tài nguyên cụ thể. Ghi nhận các khác biệt giữa API mới và endpoint cũ để phát hiện policy drift.

## 9. Phân loại dữ liệu và dependency

Để đánh giá tác động, cần hiểu endpoint xử lý dữ liệu gì và có thể kích hoạt những hệ thống nào.

Những loại dữ liệu cần ghi nhận:

- Dữ liệu công khai hoặc nội bộ.
- Dữ liệu cá nhân, khách hàng, nhân viên hoặc đối tác.
- Dữ liệu tài chính, giao dịch, thanh toán hoặc thông tin định danh.
- Token, secret reference, password hash hoặc dữ liệu có thể hỗ trợ truy cập hệ thống khác.
- Cấu hình, log, metadata hạ tầng và thông tin vận hành.

Không chỉ xem response. Một endpoint có thể nhận payload nhỏ nhưng kích hoạt tác vụ ghi nhiều bản ghi, gửi webhook, tạo export hoặc gọi cloud API với quyền cao. Cần lần theo luồng dữ liệu đến database, object storage, queue, cache, search index và dịch vụ bên thứ ba.

Ghi dependency theo dạng quan hệ có loại, chẳng hạn `reads`, `writes`, `publishes`, `invokes`, `exports` hoặc `assumes-role`. Điều này giúp dựng đường tấn công và xác định tác động nếu endpoint bị lạm dụng.

## 10. Đánh giá mức độ ưu tiên

Không nên xếp hạng endpoint chỉ dựa vào việc có tài liệu hay không. Ưu tiên dựa trên khả năng tiếp cận, chức năng, quyền, dữ liệu, độ tin cậy của bằng chứng và hậu quả.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Exposure | Endpoint có public, partner-facing, internal hay admin-only? Có thể gọi trực tiếp backend không? |
| Authentication | Có anonymous access hoặc cơ chế xác thực cũ/yếu không? |
| Authorization | Có thể đọc/sửa dữ liệu ngoài phạm vi hoặc thực hiện hành động vượt quyền không? |
| Function | Endpoint có tạo user, đổi role, export, migration hoặc điều khiển tài nguyên không? |
| Data | Có xử lý dữ liệu nhạy cảm hoặc thông tin xác thực không? |
| Privilege | Backend hoặc service account có quyền rộng nào? |
| Dependency | Request có tác động đến nhiều hệ thống hoặc tenant không? |
| Exploitability | Có lỗ hổng đã biết, cấu hình yếu hoặc đường khai thác khả thi không? |
| Monitoring | Có log, alert và owner tiếp nhận không? |
| Confidence | Phát hiện đã được xác minh qua nhiều nguồn hay chỉ là suy đoán từ log? |

Ví dụ:

- Endpoint debug public, không xác thực và có thể đọc environment/configuration cần xử lý khẩn cấp.
- API cũ public xử lý dữ liệu khách hàng nhưng thiếu kiểm tra quyền cần được ưu tiên cao.
- Route nội bộ có owner rõ ràng, quyền tối thiểu và chỉ thiếu một trang tài liệu có thể được xử lý theo quy trình cập nhật catalog thông thường.
- Route không còn phản hồi nhưng vẫn có cấu hình gateway cần xác minh caller và decommission trước khi loại bỏ bản ghi.

## 11. Hướng xử lý theo loại phát hiện

Biện pháp cần phù hợp với nguyên nhân và mục đích của endpoint.

| Phân loại | Hành động phù hợp |
|---|---|
| Thiếu tài liệu nhưng hợp lệ | Bổ sung OpenAPI/schema, owner, exposure, auth, dữ liệu, dependency và quy trình review |
| Shadow API có nhu cầu thực | Đưa vào service catalog, chỉ định owner, chuẩn hóa xác thực/phân quyền và kiểm soát thay đổi |
| Zombie endpoint | Xác định client còn sử dụng, thông báo deprecation, chuyển caller và ngừng route theo kế hoạch |
| Orphan endpoint | Truy tìm lịch sử triển khai, owner nghiệp vụ, dependency và người có thẩm quyền quyết định |
| Debug/test endpoint ở môi trường sai | Giới hạn hoặc gỡ route, xác minh không còn caller hợp lệ, bổ sung policy deploy |
| Exposure ngoài dự kiến | Hạn chế nguồn, đóng public mapping hoặc áp dụng xác thực theo quy trình khẩn cấp |
| Thiếu authentication/authorization | Bổ sung kiểm soát ở backend, kiểm tra quyền theo object/tenant và xác minh lại |
| Endpoint trái phép | Chuyển quy trình ứng phó hoặc quản lý thay đổi vi phạm theo chính sách tổ chức |

Không nên chỉ thêm route vào tài liệu rồi coi vấn đề đã được giải quyết nếu endpoint vẫn phơi lộ sai hoặc thiếu kiểm soát. Tương tự, không xóa route trước khi xác minh client, job, đối tác và quy trình vận hành còn phụ thuộc.

## 12. Quản lý zombie và deprecated API

API version cũ thường tồn tại lâu hơn dự kiến vì mobile app, đối tác hoặc client nội bộ không thể nâng cấp cùng lúc. Việc tắt endpoint mà không có kế hoạch có thể gây gián đoạn; giữ endpoint cũ vô thời hạn lại làm tăng chi phí bảo trì và bề mặt tấn công.

Quy trình deprecation nên có:

1. Xác định owner, caller, client version và mức sử dụng dựa trên log/tracing.
2. So sánh chức năng, schema, quyền và kiểm soát giữa phiên bản cũ và phiên bản thay thế.
3. Xác định ngày ngừng hỗ trợ và thông báo cho caller/đối tác.
4. Hỗ trợ migration, có thể dùng version header hoặc route mới theo thiết kế API.
5. Theo dõi request còn đến phiên bản cũ và xử lý caller chưa chuyển.
6. Xác minh không còn dependency quan trọng trước khi tắt route.
7. Gỡ route khỏi gateway/backend, thu hồi credential và cập nhật catalog.
8. Kiểm tra lại từ các góc nhìn phù hợp và lưu bằng chứng decommission.

Không dùng việc không thấy request trong vài ngày làm bằng chứng duy nhất rằng endpoint không còn cần thiết. Một API có thể chỉ được gọi vào cuối kỳ, khi khôi phục, khi có sự kiện hiếm hoặc bởi một đối tác ít hoạt động. Chu kỳ quan sát phải phù hợp với nghiệp vụ.

## 13. Thiết kế bản ghi undocumented endpoint

Phát hiện cần được lưu trước khi phân loại cuối cùng để không mất dấu nguồn và bằng chứng. Có thể dùng schema sau:

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Finding ID, endpoint ID, application ID | Liên kết phát hiện với tài sản |
| Endpoint | Host, path template, method, version, protocol | Xác định giao diện |
| Discovery | Source, observed_at, log/trace ID, scan vantage point | Truy vết nguồn phát hiện |
| Runtime | Gateway, backend, handler, environment | Xác định nơi triển khai |
| Caller | Client, workload, partner, source zone | Hiểu ai sử dụng endpoint |
| Security | Authentication, authorization, exposure, controls | Đánh giá bảo vệ |
| Data | Input/output classification, downstream resources | Đánh giá tác động |
| Ownership | Business owner, technical owner, operations | Giao xác minh và khắc phục |
| Classification | Undocumented, shadow, zombie, orphan, unauthorized, unknown | Phân loại có căn cứ |
| Confidence | High, medium, low; limitations | Thể hiện độ tin cậy |
| Risk | Severity, impact, exploitability, priority | Ưu tiên xử lý |
| Resolution | Action, ticket, due date, status, verification | Theo dõi kết quả |

Ví dụ:

```yaml
finding_id: api-undocumented-2026-0042
endpoint:
  host: api.example.test
  route: /internal/v1/export
  method: POST
  environment: production
discovery:
  source: api-gateway-access-log
  observed_at: 2026-11-28T09:00:00Z
runtime:
  gateway: commerce-public-gateway
  backend: reporting-service
caller:
  type: unknown
  source_zone: internet
security:
  authentication: bearer_token
  authorization: pending_verification
  exposure: internet
classification: undocumented
confidence: medium
risk:
  priority: high_pending_owner_review
ownership:
  technical_owner: unknown
resolution:
  status: investigation
```

Các giá trị chỉ minh họa. Không lưu token, request body nhạy cảm hoặc dữ liệu khách hàng nguyên vẹn. Dùng log reference hoặc evidence ID để truy xuất bằng chứng trong hệ thống có kiểm soát quyền.

## 14. Tích hợp discovery vào quy trình phát triển

Để giảm endpoint không được quản lý, cần đưa yêu cầu inventory vào quy trình thiết kế, phát triển và triển khai API.

Các biện pháp thực hành:

- Mỗi API mới phải có owner, mục đích, exposure, authentication, authorization và data classification.
- Cập nhật OpenAPI hoặc schema tương ứng trong cùng thay đổi với route/controller.
- Pull request kiểm tra route mới, method, middleware và policy gateway.
- Pipeline so sánh API specification với route được build hoặc deploy để phát hiện drift.
- Deployment yêu cầu service catalog ID hoặc metadata owner cho service mới.
- API gateway và service mesh phát sự kiện khi route hoặc backend mapping thay đổi.
- Endpoint debug/test bị chặn trong production bằng policy phù hợp.
- API version có ngày review, trạng thái deprecation và owner.
- Thay đổi quyền hoặc exposure cần change record và bằng chứng phê duyệt.

Không nên dựa hoàn toàn vào việc developer tự nhớ cập nhật tài liệu. Có thể tự động tạo bản nháp từ route declaration hoặc API schema, nhưng owner vẫn cần xác nhận mục đích, dữ liệu và quyền nghiệp vụ mà công cụ không thể suy ra chắc chắn.

## 15. Giám sát drift và phát hiện định kỳ

Undocumented endpoint có thể xuất hiện sau mỗi lần triển khai hoặc thay đổi gateway. Vì vậy, cần so sánh inventory với runtime theo lịch hoặc theo sự kiện.

Các sự kiện đáng theo dõi:

- Route, method, host hoặc API version mới được thêm.
- Gateway route trỏ đến backend chưa có trong service catalog.
- Request xuất hiện đến path không có trong OpenAPI hoặc route registry.
- Backend được truy cập trực tiếp ngoài đường gateway dự kiến.
- Endpoint debug, health hoặc admin thay đổi exposure.
- API version deprecated tiếp tục nhận request.
- Owner hoặc dependency của endpoint biến mất khỏi inventory.
- Endpoint mới nhận dữ liệu nhạy cảm hoặc có quyền gọi service đặc quyền.

Một pipeline đối soát có thể thực hiện:

```mermaid
flowchart TD
    A[OpenAPI / API catalog] --> C[Normalize host, route, method, version]
    B[Gateway / ingress config] --> C
    D[Access log / APM / runtime routes] --> C
    E[Source code / deployment manifest] --> C
    C --> F[Compare expected vs observed]
    F --> G{Known and documented?}
    G -->|Yes| H[Refresh evidence and last observed]
    G -->|No| I[Create undocumented endpoint finding]
    I --> J[Verify owner, caller, auth, data, dependency]
    J --> K[Prioritize and assign action]
    K --> L[Document, harden or decommission]
    L --> M[Reconcile and verify]
```

Không tự động mở hoặc đóng endpoint chỉ dựa trên sai lệch dữ liệu. Hệ thống có thể tạo finding và giao owner xác minh; hành động thay đổi exposure hoặc decommission cần đi theo quy trình quản lý thay đổi và thẩm quyền tương ứng.

## 16. Kiểm thử có phạm vi

Việc xác minh undocumented endpoint cần giới hạn mục tiêu và tác động. Kế hoạch nên ghi rõ:

- Ứng dụng, host, gateway, environment và route nằm trong phạm vi.
- Nguồn dữ liệu và thời gian log được sử dụng.
- Tài khoản thử nghiệm, tenant, role và dữ liệu giả lập.
- Request hoặc thao tác đọc được phép.
- Số request, tốc độ, timeout và cửa sổ kiểm tra.
- Endpoint, đối tác và hành động bị loại trừ.
- Người liên hệ và điều kiện dừng.
- Bằng chứng cần lưu và cách bảo vệ dữ liệu.

Các bước xác minh an toàn:

1. Kiểm tra route trong source code, gateway và deployment metadata.
2. Xác định route có thực sự được deploy ở môi trường đang xét không.
3. Dùng health endpoint hoặc request đọc an toàn đã được owner duyệt để xác minh phản hồi.
4. Dùng tài khoản thử nghiệm để xác minh yêu cầu authentication và phạm vi quyền.
5. Kiểm tra log/tracing cho biết caller và downstream dependency.
6. Xác minh dữ liệu thử nghiệm không bị trả về ngoài tenant hoặc phạm vi.
7. Ghi nhận kết quả và mức tin cậy; không tiếp tục khai thác nếu phát hiện vượt quyền.
8. Sau khắc phục, xác minh lại đúng route và góc nhìn đã kiểm tra.

Không thực hiện brute force, fuzzing rộng, khai thác lỗ hổng hoặc thao tác ghi/xóa khi phạm vi chỉ cho phép discovery. Nếu phát hiện dữ liệu thật hoặc quyền vượt mức, dừng ở mức bằng chứng tối thiểu cần thiết và báo owner theo quy trình.

## 17. Ví dụ thực hành: phát hiện API export không có trong catalog

Một nhóm bảo mật đối chiếu OpenAPI với access log của API gateway trong môi trường production. Nhóm phát hiện `POST /internal/v1/export` nhận request đều đặn từ một client có tên service account. Endpoint không xuất hiện trong API catalog và chưa có owner được gán.

Nhóm kiểm tra router và deployment manifest, xác định route thuộc reporting service. Log cho thấy endpoint gọi chức năng tạo export và ghi file vào object storage. Nhóm trao đổi với nhóm vận hành và phát hiện đây là tích hợp cũ được tạo cho một báo cáo nội bộ. Endpoint vẫn được gọi bởi một job định kỳ, nhưng tài liệu và quyền của service account chưa được rà soát sau khi hệ thống chuyển gateway.

| Quan sát | Ý nghĩa | Hành động |
|---|---|---|
| Route không có trong catalog | Thiếu thông tin owner và kiểm soát | Tạo finding và liên kết với reporting service |
| Client là service account | Có caller máy-máy thực tế | Xác định owner, scope và vòng đời credential |
| Endpoint tạo export | Có thể truy cập dữ liệu nhiều bản ghi | Xác minh data classification, phạm vi export và quyền caller |
| File được ghi vào object storage | Có downstream dependency và bản sao dữ liệu | Rà soát bucket, retention và quyền download |
| Job định kỳ còn sử dụng | Không thể tắt ngay nếu chưa chuyển caller | Đánh giá nhu cầu, tài liệu hóa và lập kế hoạch migration |

Owner xác nhận endpoint vẫn cần thiết trong ngắn hạn. Nhóm bổ sung OpenAPI, owner và data flow; giới hạn service account theo đúng chức năng export; kiểm tra quyền của object storage; thêm audit event và ngày review. Sau khi job chuyển sang API mới, endpoint cũ được decommission theo change record và kiểm tra lại từ gateway lẫn backend.

Ví dụ này cho thấy endpoint không được tài liệu hóa có thể là một tích hợp hợp lệ nhưng thiếu quản trị. Xác minh caller và dependency trước khi thay đổi giúp giảm rủi ro mà không gây gián đoạn nghiệp vụ.

## 18. Chỉ số quản lý undocumented endpoint

Các chỉ số hữu ích cần phản ánh cả độ bao phủ inventory và hiệu quả xử lý.

| Chỉ số | Ý nghĩa |
|---|---|
| Số endpoint runtime không có trong API catalog | Đo khoảng trống giữa quan sát và tài liệu |
| Tỷ lệ finding có owner xác nhận | Đo khả năng gán trách nhiệm |
| Tỷ lệ endpoint đã xác minh authentication/authorization | Đo độ đầy đủ của kiểm soát |
| Số endpoint public chưa được phê duyệt | Theo dõi exposure ngoài dự kiến |
| Số zombie/deprecated endpoint còn nhận request | Theo dõi API cũ chưa được xử lý |
| Số endpoint không rõ downstream dependency | Đo mức độ thiếu hiểu biết về tác động |
| Thời gian từ phát hiện đến khi owner xác nhận | Đo tốc độ điều phối |
| Thời gian xử lý endpoint rủi ro cao | Đo hiệu quả khắc phục |
| Tỷ lệ route mới được tài liệu hóa trong cùng release | Đo mức tích hợp governance vào SDLC |
| Tỷ lệ decommission có bằng chứng xác minh | Đo chất lượng đóng endpoint |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không đặt mục tiêu đưa số endpoint không tài liệu về zero bằng cách xóa route chưa xác minh. Mục tiêu là mọi endpoint đang hoạt động có owner, mục đích, exposure, quyền và trạng thái vòng đời rõ ràng.

## 19. Sai lầm thường gặp

- **Coi mọi endpoint không có trong OpenAPI là trái phép:** tài liệu có thể nằm ở nguồn khác hoặc route nội bộ chưa đồng bộ.
- **Chỉ tìm bằng access log:** bỏ sót route ít dùng, job định kỳ hoặc endpoint chưa phát sinh request trong kỳ.
- **Chỉ quét gateway:** bỏ sót backend có thể được truy cập trực tiếp hoặc route trong service mesh.
- **Không chuẩn hóa path và method:** tạo bản ghi trùng hoặc không nhận ra route version cũ.
- **Tắt endpoint ngay khi phát hiện:** có thể làm hỏng client, job hoặc tích hợp hợp lệ.
- **Chỉ bổ sung tài liệu:** bỏ qua exposure, quyền, dữ liệu và dependency đang có rủi ro.
- **Không xác định owner:** finding tồn tại nhưng không ai chịu trách nhiệm.
- **Tin rằng gateway auth đủ bảo vệ backend:** bỏ qua authorization ở handler và quyền theo object/tenant.
- **Không ghi thời gian và nguồn phát hiện:** khó tái hiện và đánh giá độ tin cậy.
- **Lưu request/response thô:** có thể làm lộ token, secret hoặc dữ liệu nhạy cảm.
- **Không xác minh sau decommission:** route có thể vẫn tồn tại ở proxy, gateway hoặc backend khác.

## 20. Checklist quản lý undocumented endpoint

- [ ] Phạm vi ứng dụng, host, gateway, môi trường và tài sản loại trừ đã được xác định.
- [ ] Đã đối chiếu API catalog/OpenAPI với source code, gateway, ingress và runtime evidence.
- [ ] Đã xem xét access log, APM, mobile/desktop client và service-to-service traffic phù hợp.
- [ ] Route, method, host, version và environment đã được chuẩn hóa.
- [ ] Endpoint phát hiện được có nguồn, thời điểm và bằng chứng truy vết.
- [ ] Đã xác minh endpoint có được deploy và có caller thực tế hay không.
- [ ] Đã xác định business owner, technical owner và nhóm vận hành.
- [ ] Đã phân loại thiếu tài liệu, shadow, zombie, orphan, debug/test hoặc trái phép theo bằng chứng.
- [ ] Authentication và authorization ở gateway/backend đã được rà soát.
- [ ] Dữ liệu, mức phân loại và downstream dependency đã được xác định.
- [ ] Exposure và khả năng truy cập trực tiếp backend đã được kiểm tra.
- [ ] Rủi ro được ưu tiên theo exposure, quyền, dữ liệu, tác động và độ tin cậy.
- [ ] Hướng xử lý được chọn: tài liệu hóa, gia cố, giới hạn exposure hoặc decommission.
- [ ] Endpoint cũ được kiểm tra caller và dependency trước khi ngừng.
- [ ] Thay đổi route và gateway được giám sát để phát hiện drift.
- [ ] Kết quả sau khắc phục hoặc decommission được xác minh và lưu bằng chứng.

Undocumented endpoint là dấu hiệu cho thấy inventory và thực tế triển khai chưa đồng bộ. Khi phát hiện được đối chiếu với source, gateway, runtime và caller; được gắn owner, quyền, dữ liệu cùng dependency; và được xử lý theo vòng đời có xác minh, tổ chức có thể giảm API attack surface mà vẫn duy trì những tích hợp nghiệp vụ cần thiết.
