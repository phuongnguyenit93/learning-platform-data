# Chuẩn bị test case, dữ liệu và điều kiện trước khi thao tác

Thực thi kiểm thử thủ công bắt đầu trước khi người kiểm thử nhấn nút, gửi request hoặc thao tác trên giao diện. Nếu test case chưa rõ kết quả mong đợi, dữ liệu không đúng trạng thái, môi trường đang chạy sai build hoặc tài khoản thiếu quyền, kết quả thu được sẽ khó đánh giá và khó tái lập. Chuẩn bị tốt giúp người kiểm thử tập trung vào hành vi cần xác minh, giảm thời gian xử lý lỗi do môi trường và tạo bằng chứng đủ tin cậy cho báo cáo.

Trong vận hành kiểm thử, bước chuẩn bị cần kết nối test case với yêu cầu, bản build, môi trường, dữ liệu, tài khoản, phụ thuộc và cách thu thập bằng chứng. Mỗi lần chạy cần có một baseline rõ ràng để người khác có thể hiểu đã kiểm thử điều gì, trong điều kiện nào và dựa trên tiêu chí nào để kết luận.

## 1. Mục tiêu của bước chuẩn bị

Trước khi thực hiện một test case, người kiểm thử cần trả lời được các câu hỏi:

- Test case nào sẽ được chạy và phiên bản thiết kế nào đang có hiệu lực?
- Yêu cầu hoặc tiêu chí chấp nhận nào đang được xác minh?
- Build, môi trường và cấu hình nào cần sử dụng?
- Trạng thái ban đầu của hệ thống phải như thế nào?
- Cần tài khoản, vai trò, dữ liệu và dịch vụ phụ thuộc nào?
- Các bước thao tác có thể thực hiện an toàn và lặp lại được không?
- Kết quả mong đợi được quan sát ở đâu và bằng chứng nào cần lưu?
- Nếu test thất bại, tài nguyên nào cần giữ để điều tra và dữ liệu nào cần cleanup?

Chuẩn bị hoàn tất khi các điều kiện cần thiết đã được xác minh, các điểm chưa rõ đã được xử lý hoặc ghi nhận, và người kiểm thử có thể bắt đầu mà không phải tự suy đoán quy tắc nghiệp vụ hay trạng thái dữ liệu.

## 2. Chọn đúng test case và xác nhận baseline

### 2.1. Xác định phạm vi của lần chạy

Trước tiên, xác định mục tiêu lần chạy: kiểm tra một thay đổi cụ thể, xác minh lỗi đã sửa, chạy smoke test sau triển khai, thực hiện hồi quy hay kiểm tra nghiệm thu. Mục tiêu quyết định test case nào cần chọn và mức độ chuẩn bị cần thiết.

Với từng test case, ghi nhận tối thiểu:

- Test case ID và tên mô tả hành vi cần xác minh.
- Phiên bản hoặc revision của test case.
- Requirement ID, user story, defect hoặc tiêu chí chấp nhận liên quan.
- Mức ưu tiên, mức rủi ro và loại kiểm thử.
- Người sở hữu hoặc nhóm có thể giải thích nghiệp vụ.
- Trạng thái hiện tại: active, draft, deprecated hoặc trạng thái tương đương.

Không chạy một test case đã bị thay thế hoặc đang chờ làm rõ mà không ghi nhận quyết định. Nếu test case được sửa sau khi test run bắt đầu, cần biết lần thực thi sử dụng revision nào.

### 2.2. Đọc toàn bộ test case trước khi thao tác

Đọc test case từ đầu đến cuối để hiểu luồng nghiệp vụ, tiền điều kiện, dữ liệu, bước thao tác, kết quả mong đợi và hậu điều kiện. Không chỉ đọc tên test hoặc bước đầu tiên rồi vừa chạy vừa tự bổ sung phần còn thiếu.

Kiểm tra các nội dung sau:

- Tiền điều kiện có thể xác minh trước khi bắt đầu hay không.
- Mỗi bước có hành động rõ ràng, một ý chính và thứ tự hợp lý hay không.
- Dữ liệu đầu vào được chỉ rõ hoặc có quy tắc tạo dữ liệu hay không.
- Kết quả mong đợi có thể quan sát, đo lường hoặc đối chiếu hay không.
- Có chỉ rõ điểm kiểm tra trung gian và trạng thái cuối hay không.
- Có hậu điều kiện, cleanup hoặc yêu cầu khôi phục trạng thái hay không.
- Có liên kết tới tài liệu, API contract, mẫu dữ liệu hoặc ảnh tham chiếu cần thiết hay không.

Nếu một bước ghi “kiểm tra hoạt động bình thường” hoặc “xác nhận dữ liệu chính xác”, cần làm rõ điều gì được quan sát và giá trị nào được xem là đúng. Người kiểm thử không nên tự định nghĩa kết quả mong đợi thay cho chủ sở hữu yêu cầu.

### 2.3. Đối chiếu yêu cầu và tiêu chí chấp nhận

Đảm bảo test case thực sự kiểm chứng tiêu chí được giao. Một test có thể chạy qua toàn bộ các bước nhưng vẫn không xác minh đúng yêu cầu nếu thiếu assertion quan trọng.

Ví dụ, yêu cầu “người dùng không được xem đơn hàng của tenant khác” cần có dữ liệu thuộc ít nhất hai tenant và một thao tác truy cập chéo. Chỉ đăng nhập một người dùng và xác nhận danh sách đơn hàng hiển thị không đủ để chứng minh ranh giới tenant.

Nếu yêu cầu, test case và tài liệu thiết kế mâu thuẫn, tạm dừng phần bị ảnh hưởng và yêu cầu người có thẩm quyền xác nhận baseline. Ghi lại câu hỏi, người phụ trách và quyết định để các lần chạy sau dùng cùng một căn cứ.

### 2.4. Xác định mức ưu tiên và thứ tự thực thi

Khi có nhiều test case, sắp xếp theo mục tiêu và rủi ro: luồng thiết yếu, thay đổi mới, lỗi đã sửa, phụ thuộc cần xác nhận và các test có thể làm thay đổi dữ liệu. Kiểm tra các test có tiền điều kiện phụ thuộc nhau để tránh chạy sai thứ tự.

Nếu một test tạo dữ liệu mà test sau cần sử dụng, hãy ghi rõ mối quan hệ và cách xác định dữ liệu được tạo. Tránh phụ thuộc vào việc người kiểm thử nhớ một ID hoặc trạng thái từ lần chạy trước.

## 3. Xác nhận build, môi trường và cấu hình

Kết quả thủ công chỉ có ý nghĩa khi biết chính xác phần mềm và cấu hình đang được kiểm tra.

### 3.1. Xác minh build hoặc phiên bản ứng dụng

Ghi nhận build ID, version, commit SHA hoặc artifact digest nếu hệ thống cung cấp. Đối chiếu với release hoặc test plan. Nếu ứng dụng có trang About, endpoint version hoặc thông tin build trong log, dùng nguồn đó để xác nhận phiên bản thực tế đang chạy.

Không chỉ dựa vào tên môi trường hoặc nhãn pipeline thành công. Môi trường có thể chưa được cập nhật, một số service có thể chạy build cũ hoặc deployment có thể chưa hoàn tất rollout.

Với hệ thống gồm nhiều service, ghi lại phiên bản của những service có ảnh hưởng trực tiếp tới test. Nếu test xác minh tích hợp giữa ứng dụng và dịch vụ ngoài, ghi rõ phiên bản sandbox hoặc hợp đồng API đang sử dụng khi có thể.

### 3.2. Xác nhận đúng môi trường

Chọn profile được phê duyệt như QA, staging hoặc môi trường kiểm thử chuyên biệt. Xác minh base URL, tenant, namespace hoặc định danh môi trường qua nguồn đáng tin cậy.

Trước thao tác có thể tạo, sửa hoặc xóa dữ liệu, xác nhận endpoint thuộc môi trường kiểm thử. Với test phá hủy, cần có cơ chế bảo vệ chống gọi nhầm production, ví dụ allowlist hostname, profile môi trường có kiểm soát hoặc nhãn rõ ràng trong giao diện.

Không suy luận môi trường chỉ từ màu sắc giao diện hoặc tên tab trình duyệt. Hãy đối chiếu hostname, thông tin build và profile đã chọn.

### 3.3. Kiểm tra cấu hình có thể ảnh hưởng kết quả

Xác minh những giá trị liên quan tới test case:

- Feature flag và phạm vi người dùng/tenant được áp dụng.
- Locale, timezone, định dạng ngày giờ và đơn vị tiền tệ.
- Endpoint dịch vụ phụ thuộc, sandbox và mock service.
- Timeout, retry, giới hạn dữ liệu hoặc ngưỡng nghiệp vụ.
- Vai trò, quyền truy cập và chế độ xác thực.
- Browser, hệ điều hành, thiết bị và phiên bản ứng dụng client.
- Cấu hình logging hoặc tracing cần thiết để thu thập bằng chứng.

Nếu cấu hình thay đổi trong lúc test run diễn ra, ghi nhận thời điểm và phạm vi ảnh hưởng. Không gộp kết quả từ hai cấu hình khác nhau mà không phân biệt.

### 3.4. Kiểm tra trạng thái sẵn sàng của môi trường

Trước khi thao tác, xác nhận:

- Ứng dụng và các service phụ thuộc có health status phù hợp.
- Deployment hoặc rollout đã hoàn tất.
- Database, queue, cache hoặc sandbox cần thiết có thể truy cập.
- Không có sự cố môi trường đang ảnh hưởng khu vực kiểm thử.
- Đồng hồ hệ thống, timezone và dữ liệu thời gian phù hợp nếu test phụ thuộc thời gian.
- Không có bảo trì hoặc job nền làm thay đổi dữ liệu trong thời gian chạy.

Health check thành công không chứng minh mọi luồng nghiệp vụ đã sẵn sàng. Nếu test cần một dịch vụ cụ thể, hãy kiểm tra đúng dependency đó thay vì chỉ kiểm tra trang chủ ứng dụng.

## 4. Chuẩn bị dữ liệu kiểm thử

Dữ liệu quyết định test có thể đi qua đúng nhánh xử lý hay không. Một bộ dữ liệu tốt phải đại diện cho trường hợp cần kiểm tra, có trạng thái ban đầu xác định và không phụ thuộc vào dữ liệu ngẫu nhiên đang tồn tại trong môi trường.

### 4.1. Xác định dữ liệu cần có từ tiền điều kiện

Đọc từng tiền điều kiện và chuyển thành danh sách dữ liệu cụ thể. Ví dụ:

- Tài khoản đang hoạt động, chưa bị khóa.
- Tài khoản có vai trò hoặc quyền cụ thể.
- Đơn hàng đang ở trạng thái chờ thanh toán.
- Sản phẩm còn hàng và được phép bán.
- Giao dịch chưa được xác nhận hoặc đã có kết quả xác định.
- Ngày hiệu lực nằm trong khoảng cần kiểm thử.
- Tenant hoặc tổ chức đã được cấu hình đúng.

Đối với mỗi dữ liệu, xác định nguồn lấy: fixture chuẩn chỉ đọc, dữ liệu tạo mới cho test run, bản sao từ snapshot đã ẩn danh hoặc dữ liệu do người kiểm thử nhập. Không dùng dữ liệu production thật nếu chưa có phê duyệt và biện pháp bảo vệ phù hợp.

### 4.2. Thiết kế dữ liệu theo mục tiêu test

Chọn dữ liệu thể hiện rõ nhánh cần kiểm tra. Một test xác minh giới hạn số lượng nên có giá trị ngay dưới, đúng bằng và ngay trên giới hạn nếu thiết kế yêu cầu. Test quyền truy cập cần tài khoản có vai trò phù hợp và tài khoản không có quyền. Test xử lý dữ liệu trùng cần có hai thao tác sử dụng cùng định danh nghiệp vụ theo điều kiện đã định.

Không tạo quá nhiều dữ liệu không liên quan. Dữ liệu tối thiểu giúp kết quả dễ giải thích và giảm khả năng một yếu tố ngoài mục tiêu ảnh hưởng test.

### 4.3. Dùng dữ liệu duy nhất và có thể truy vết

Khi test tạo record mới, dùng định danh riêng theo run hoặc test case để dễ tìm và cleanup. Ví dụ, mã tham chiếu có thể gồm tiền tố test cùng run ID; email thử nghiệm có thể dùng domain dành cho test; correlation ID có thể được lưu trong test run record.

Không dùng chung một mã đơn hàng, username hoặc địa chỉ email cho nhiều test chạy song song nếu các thao tác có thể thay đổi trạng thái của nhau. Nếu cần dùng account pool, xác nhận tài khoản đã được cấp lease độc quyền và reset trước khi sử dụng.

### 4.4. Kiểm tra trạng thái dữ liệu trước khi chạy

Không chỉ kiểm tra dữ liệu có tồn tại; cần xác minh trạng thái của nó. Ví dụ, tài khoản tồn tại nhưng đã bị khóa thì không đáp ứng tiền điều kiện “tài khoản đang hoạt động”. Đơn hàng tồn tại nhưng đã thanh toán thì không phù hợp với test callback thành công cho giao dịch đang chờ.

Có thể dùng giao diện quản trị, API đọc, query được phê duyệt hoặc fixture setup để xác minh. Ghi lại ID dữ liệu và trạng thái cần thiết. Nếu phải sửa dữ liệu, thực hiện qua cơ chế được phép và lưu dấu thay đổi.

### 4.5. Chuẩn bị dữ liệu biên và dữ liệu lỗi

Với test boundary/negative, xác định rõ giá trị hợp lệ, không hợp lệ và giá trị biên. Ví dụ:

| Loại dữ liệu | Trường hợp cần cân nhắc |
|---|---|
| Chuỗi | Rỗng, chỉ có khoảng trắng, độ dài tối thiểu/tối đa, ký tự Unicode hoặc ký tự không được hỗ trợ. |
| Số | Âm, 0, giới hạn dưới/trên, số thập phân và giá trị vượt miền. |
| Ngày giờ | Ngày nhuận, ranh giới ngày, timezone, thời điểm hết hạn và chuyển giờ mùa hè nếu áp dụng. |
| Email/định danh | Định dạng sai, trùng lặp, chữ hoa/thường và khoảng trắng. |
| Trạng thái | Chuyển trạng thái hợp lệ, chuyển trạng thái bị cấm và thao tác lặp. |
| Tệp | Định dạng hỗ trợ/không hỗ trợ, kích thước biên, tên tệp và nội dung rỗng. |

Chỉ dùng các trường hợp có liên quan tới yêu cầu và thiết kế. Không tự thêm quy tắc nghiệp vụ chưa được xác nhận.

### 4.6. Xác định cách reset và hậu điều kiện dữ liệu

Trước khi chạy, biết dữ liệu nào được tạo, sửa hoặc xóa và cách đưa môi trường về trạng thái mong muốn. Với test thủ công, hậu điều kiện có thể là xóa record do run tạo, trả account lease, khôi phục fixture hoặc đánh dấu tài nguyên cần giữ để điều tra.

Không xóa dữ liệu chỉ dựa trên tên chung hoặc thời điểm tạo. Xác minh ownership bằng run ID, test case ID, tenant hoặc định danh tài nguyên. Nếu không chắc dữ liệu thuộc ai, không tự động xóa.

## 5. Chuẩn bị tài khoản, vai trò và quyền truy cập

Một test có thể yêu cầu nhiều vai trò khác nhau. Dùng sai tài khoản có thể làm test thất bại trước khi đi tới hành vi cần kiểm chứng hoặc tạo kết quả dương tính giả.

### 5.1. Lập danh sách tài khoản theo vai trò

Ví dụ cho một luồng mua hàng:

| Alias tài khoản | Vai trò | Mục đích sử dụng |
|---|---|---|
| `qa-buyer-01` | Buyer | Tạo giỏ hàng và đặt đơn. |
| `qa-support-01` | Support | Tra cứu đơn hàng theo quyền hỗ trợ. |
| `qa-admin-01` | Admin | Kiểm tra thao tác quản trị nếu test yêu cầu. |
| `qa-unauthorized-01` | No access | Xác minh truy cập bị từ chối. |

Alias chỉ là định danh ví dụ, không phải credential. Password, token và mã xác thực phải được cấp qua cơ chế bảo mật của tổ chức, không ghi vào test case hoặc báo cáo.

### 5.2. Kiểm tra trạng thái và quyền trước khi chạy

Xác nhận tài khoản:

- Đang hoạt động, chưa bị khóa hoặc hết hạn.
- Có đúng role, group và tenant.
- Có thể đăng nhập bằng phương thức được yêu cầu.
- Không bị yêu cầu đổi mật khẩu hoặc xác thực bổ sung ngoài dự kiến.
- Không đang được một test run khác sử dụng nếu trạng thái có thể thay đổi.
- Có quyền tối thiểu cần thiết cho test case.

Với test phân quyền, cần chuẩn bị cả tài khoản được phép và không được phép. Không dùng admin cho tất cả trường hợp vì sẽ che giấu lỗi kiểm soát truy cập.

### 5.3. Kiểm tra session và thiết bị xác thực

Nếu test cần browser, mobile device, MFA hoặc client certificate, xác nhận thiết bị và phương thức xác thực đã sẵn sàng. Mỗi worker nên có browser context/profile riêng để tránh chia sẻ cookie và session. Nếu test cần MFA, xác định cách nhận mã thử nghiệm được phê duyệt; không ghi mã dùng một lần hoặc secret vào evidence.

## 6. Kiểm tra phụ thuộc và điều kiện bên ngoài

Test thủ công có thể phụ thuộc dịch vụ ngoài, mock server, dữ liệu được đồng bộ hoặc tác vụ nền. Nếu không kiểm tra trước, người kiểm thử có thể nhầm lỗi phụ thuộc với defect của sản phẩm.

### 6.1. Lập danh sách phụ thuộc

Ghi nhận các hệ thống cần cho test:

- API hoặc microservice liên quan.
- Database, cache, message broker và object storage.
- Email/SMS sandbox, cổng thanh toán sandbox hoặc webhook receiver.
- Mock/stub service và phiên bản contract.
- Device farm, browser grid hoặc thiết bị vật lý.
- Dịch vụ đồng bộ dữ liệu, scheduler hoặc background worker.

Với mỗi phụ thuộc, ghi endpoint/profile, cách xác nhận readiness, người sở hữu và hành động cần làm khi không sẵn sàng.

### 6.2. Kiểm tra trạng thái đồng bộ và tác vụ nền

Một thao tác có thể được xử lý bất đồng bộ. Ví dụ, sau khi tạo đơn hàng, hệ thống cần một worker xử lý message rồi mới cập nhật trạng thái. Test cần chỉ rõ điều kiện chờ và timeout hợp lý.

Không dùng một khoảng sleep cố định làm bằng chứng rằng tác vụ đã hoàn tất. Hãy chờ điều kiện quan sát được như trạng thái record, callback, event hoặc kết quả API. Nếu quá timeout, ghi nhận trạng thái thực tế và log liên quan.

### 6.3. Kiểm tra mạng và khả năng truy cập

Xác nhận runner hoặc máy kiểm thử truy cập được endpoint cần thiết, DNS phân giải đúng, proxy và TLS certificate hợp lệ. Với test có thao tác ghi/xóa, kiểm tra endpoint thuộc allowlist môi trường kiểm thử.

Nếu phụ thuộc không sẵn sàng, không thay bằng một dịch vụ khác một cách âm thầm. Việc đổi sandbox, mock hoặc endpoint có thể thay đổi hành vi và làm mất ý nghĩa của kết quả.

## 7. Chuẩn bị công cụ và phương tiện quan sát

Người kiểm thử cần có công cụ để thao tác, quan sát kết quả và thu thập bằng chứng.

### 7.1. Công cụ thao tác

Tùy test case, chuẩn bị:

- Trình duyệt và phiên bản được hỗ trợ.
- Ứng dụng mobile, thiết bị và phiên bản OS.
- API client hoặc công cụ gửi request đã được tổ chức cho phép.
- Công cụ truy vấn dữ liệu chỉ đọc hoặc giao diện quản trị.
- Quyền truy cập log, dashboard, tracing hoặc hệ thống theo dõi defect.
- Tài liệu API contract, schema, mẫu file và hướng dẫn nghiệp vụ.

Kiểm tra phiên bản và cấu hình của công cụ. Không cài hoặc thay đổi extension, proxy hay certificate giữa test run mà không ghi nhận.

### 7.2. Công cụ thu thập bằng chứng

Xác định trước nơi lưu:

- Screenshot hoặc video cho lỗi giao diện.
- Request/response đã loại bỏ credential cho lỗi API.
- Log và trace gắn correlation ID.
- Record ID, trạng thái trước/sau và timestamp.
- Browser console, network log hoặc mobile log khi cần.
- Test run ID, test case ID và defect ID.

Kiểm tra quyền ghi vào vùng lưu trữ và quy tắc đặt tên file. Ví dụ:

```text
evidence/
  run-1842/
    TC-PAY-021/
      step-03-payment-request.json
      step-03-result.png
      application-log.txt
```

Không lưu password, token, cookie, private key hoặc dữ liệu cá nhân không cần thiết trong bằng chứng. Nếu screenshot hoặc trace có dữ liệu nhạy cảm, che hoặc loại bỏ trước khi chia sẻ.

### 7.3. Đồng bộ thời gian và correlation

Nếu phải đối chiếu nhiều nguồn log, kiểm tra timezone và thời gian hệ thống. Dùng correlation ID hoặc transaction ID để nối sự kiện ở UI, API và backend. Ghi timestamp có timezone thay vì chỉ ghi giờ địa phương không rõ múi giờ.

## 8. Xác minh tiền điều kiện và trạng thái ban đầu

Tiền điều kiện cần được kiểm tra ngay trước khi thao tác, không chỉ được đánh dấu trong tài liệu. Một số trạng thái có thể thay đổi giữa lúc chuẩn bị và lúc chạy.

### 8.1. Chuyển tiền điều kiện thành bước kiểm tra

Ví dụ, tiền điều kiện “đơn hàng ở trạng thái chờ thanh toán” cần được chuyển thành hành động xác minh cụ thể:

1. Tra cứu đơn hàng theo ID đã chuẩn bị.
2. Xác nhận đơn hàng thuộc đúng tenant và tài khoản.
3. Xác nhận trạng thái hiện tại là `PENDING_PAYMENT`.
4. Xác nhận chưa có giao dịch thành công liên kết.
5. Ghi lại ID đơn hàng và thời điểm xác minh.

Không tiếp tục test nếu trạng thái không đúng. Nếu tự sửa trạng thái để làm cho tiền điều kiện đạt, phải được phép theo test design và ghi nhận thao tác chuẩn bị đó.

### 8.2. Xác minh độc lập khi có thể

Đối với test quan trọng, dùng nguồn kiểm tra phù hợp với lớp cần xác minh. Ví dụ, giao diện hiển thị trạng thái đơn hàng có thể được đối chiếu với API hoặc dữ liệu backend qua công cụ được phê duyệt. Không dùng cùng một nguồn có thể chứa cùng lỗi hiển thị để vừa tạo vừa kết luận kết quả nếu test yêu cầu xác minh dữ liệu thực.

Tuy nhiên, không truy cập trực tiếp database nếu kế hoạch hoặc quyền không cho phép. Dùng nguồn quan sát được phê duyệt và ghi rõ nguồn được dùng để kết luận.

### 8.3. Xác định điều kiện dừng trước khi bắt đầu

Tạm dừng test case nếu:

- Build hoặc môi trường không khớp baseline.
- Tiền điều kiện không đạt hoặc dữ liệu không đúng trạng thái.
- Tài khoản thiếu quyền hoặc đang được run khác sử dụng.
- Phụ thuộc quan trọng không sẵn sàng.
- Kết quả mong đợi mơ hồ hoặc mâu thuẫn với yêu cầu.
- Có nguy cơ thao tác lên production hoặc dữ liệu ngoài phạm vi.
- Công cụ hoặc quyền thu thập bằng chứng chưa sẵn sàng đối với test cần evidence bắt buộc.

Ghi nhận lý do blocked và người phụ trách. Không đánh dấu test là fail nếu chưa thực hiện được hành vi cần kiểm chứng do điều kiện chuẩn bị không đạt; dùng trạng thái blocked/not run theo quy ước dự án.

## 9. Chuẩn bị cách thực hiện và tiêu chí đánh giá

### 9.1. Chia bước thành hành động và điểm quan sát

Mỗi bước nên nêu rõ hành động và điểm cần quan sát. Ví dụ:

| Bước | Hành động | Điểm quan sát |
|---|---|---|
| 1 | Đăng nhập bằng tài khoản buyer đã chuẩn bị. | Người dùng vào đúng tenant và thấy đúng vai trò. |
| 2 | Mở sản phẩm có tồn kho đã xác minh. | Giá, trạng thái và số lượng khớp dữ liệu chuẩn bị. |
| 3 | Thêm sản phẩm vào giỏ. | Giỏ hiển thị đúng SKU và số lượng. |
| 4 | Tạo đơn hàng. | Hệ thống trả order ID và trạng thái ban đầu mong đợi. |
| 5 | Thực hiện hành động thanh toán theo test case. | Trạng thái giao dịch và đơn hàng thay đổi theo tiêu chí chấp nhận. |

Không gộp nhiều hành động vào một bước nếu mỗi hành động có kết quả cần xác minh riêng. Điều này giúp xác định chính xác bước đầu tiên có sai lệch khi test thất bại.

### 9.2. Định nghĩa kết quả mong đợi có thể quan sát

Kết quả mong đợi nên mô tả giá trị, trạng thái, thông báo, sự kiện hoặc hành vi cụ thể. Ví dụ:

- “HTTP response trả mã `201` và body chứa `orderId` không rỗng.”
- “Đơn hàng chuyển từ `PENDING_PAYMENT` sang `PAID`.”
- “Người dùng không có quyền nhận thông báo truy cập bị từ chối và không xem được dữ liệu tenant khác.”
- “Khi gửi lại cùng callback, hệ thống không tạo giao dịch hoặc đơn hàng trùng.”

Tránh các câu chỉ mô tả cảm nhận như “nhanh”, “đẹp”, “hoạt động tốt” nếu không có tiêu chí hoặc thang đánh giá đã thống nhất.

### 9.3. Xác định cách xử lý kết quả không như mong đợi

Trước khi chạy, biết cách ghi nhận:

- Pass: tất cả kết quả quan trọng khớp tiêu chí.
- Fail: đã thực hiện được bước kiểm tra nhưng kết quả thực tế sai.
- Blocked: không thể thực hiện do môi trường, quyền, dữ liệu hoặc phụ thuộc.
- Not run: test chưa được thực hiện trong lần chạy.
- Inconclusive: có kết quả nhưng bằng chứng hoặc điều kiện chưa đủ để kết luận.

Tên trạng thái có thể khác theo công cụ quản lý test. Điều quan trọng là phân biệt lỗi sản phẩm với điều kiện không cho phép kiểm thử.

## 10. Ví dụ chuẩn bị một test case thanh toán

Giả sử test case cần xác minh callback thanh toán thành công cập nhật đúng một đơn hàng. Trước khi thao tác, người kiểm thử chuẩn bị như sau.

**Test case và baseline**

- Test case ID: `TC-PAY-021`.
- Requirement: `REQ-PAY-014`.
- Mục tiêu: callback thành công cập nhật trạng thái giao dịch và đơn hàng, không tạo bản ghi trùng.
- Build: lấy Build ID và commit SHA từ release record đã phê duyệt.
- Environment: QA, endpoint ứng dụng và payment sandbox thuộc profile QA.

**Dữ liệu và tài khoản**

- Account alias `qa-buyer-01`, role buyer, đang hoạt động và thuộc tenant thử nghiệm.
- Một sản phẩm SKU `SKU-TEST-01` còn hàng và có giá đã xác nhận.
- Một đơn hàng mới hoặc fixture riêng của run, trạng thái `PENDING_PAYMENT`.
- Chưa có giao dịch thành công liên kết với đơn hàng.
- Mã giao dịch và idempotency key duy nhất cho test run.

**Điều kiện và phụ thuộc**

- Payment sandbox hoạt động và callback URL trỏ đúng QA.
- Feature flag xử lý callback phiên bản mới có trạng thái đúng theo test plan.
- Worker xử lý callback và queue liên quan đang sẵn sàng.
- Người kiểm thử có quyền xem log theo correlation ID.
- Có nơi lưu request/response đã redact và screenshot cần thiết.

**Tiền kiểm tra**

1. Xác nhận build ID trên ứng dụng khớp baseline.
2. Xác nhận hostname thuộc QA và payment provider là sandbox.
3. Đăng nhập bằng account alias và xác nhận tenant/role.
4. Tra cứu đơn hàng, xác nhận `PENDING_PAYMENT` và chưa có giao dịch thành công.
5. Ghi order ID, thời điểm và run ID vào test execution record.

**Kết quả cần đánh giá**

- Callback được chấp nhận theo hợp đồng tích hợp.
- Giao dịch chuyển sang trạng thái thành công.
- Đơn hàng chuyển sang trạng thái đã thanh toán.
- Chỉ có một giao dịch/đơn hàng tương ứng với cùng định danh xử lý.
- Log và bằng chứng liên kết được bằng correlation ID.

Nếu bất kỳ tiền điều kiện nào không đạt, không tiếp tục gửi callback. Ghi test ở trạng thái blocked và nêu rõ điều kiện chưa sẵn sàng. Nếu test thất bại sau khi thao tác, giữ ID và evidence cần thiết trước khi cleanup dữ liệu thuộc run.

## 11. Phiếu chuẩn bị manual test run

Có thể dùng mẫu dưới đây để chuẩn bị một lần chạy thủ công. Các giá trị trong dấu ngoặc cần được thay bằng dữ liệu thực tế từ hệ thống quản lý test và release.

```yaml
test_run:
  id: "<test-run-id>"
  objective: "<mục tiêu lần chạy>"
  tester: "<người thực hiện hoặc nhóm>"
  planned_at: "<timestamp-with-timezone>"

baseline:
  test_case_id: "<test-case-id>"
  test_case_revision: "<revision>"
  requirement_ids:
    - "<requirement-id>"
  build_id: "<build-id>"
  commit_sha: "<commit-sha>"
  environment: "<qa/staging/...>"
  config_revision: "<config-revision>"

preconditions:
  - "<trạng thái ban đầu cần xác minh>"

accounts:
  - alias: "<account-alias>"
    role: "<role>"
    tenant: "<tenant-id-or-alias>"

test_data:
  - id: "<data-id>"
    state: "<expected-initial-state>"
    owner_run_id: "<test-run-id>"

dependencies:
  - name: "<service-or-sandbox>"
    readiness: "<cách xác minh>"

tools:
  browser_or_client: "<tool-and-version>"
  evidence_location: "<approved-evidence-location>"
  defect_tracker: "<approved-tracker>"

execution:
  steps_revision: "<test-case-revision>"
  expected_results_confirmed: false
  cleanup_plan: "<cleanup-or-retention-reference>"

readiness:
  build_verified: false
  environment_verified: false
  data_verified: false
  accounts_verified: false
  dependencies_verified: false
  evidence_ready: false
  decision: "<READY/BLOCKED>"
  blocker: "<none-or-description>"
```

Không đưa password, token, cookie hoặc secret vào phiếu. Dùng account alias và secret reference theo chính sách. Các trường `false` cần được cập nhật sau khi xác minh thực tế, không đánh dấu sẵn sàng chỉ vì thông tin đã được điền.

## 12. Checklist trước khi bắt đầu thao tác

### Test case và baseline

- [ ] Đã xác định mục tiêu, phạm vi và test case ID.
- [ ] Đã đọc test case đầy đủ và xác nhận revision có hiệu lực.
- [ ] Đã liên kết requirement/acceptance criteria.
- [ ] Các bước và kết quả mong đợi rõ ràng, có thể quan sát.
- [ ] Các điểm mơ hồ hoặc mâu thuẫn đã được xác nhận.

### Build, môi trường và cấu hình

- [ ] Build ID/commit hoặc version thực tế khớp baseline.
- [ ] Đã chọn đúng môi trường và xác nhận endpoint.
- [ ] Feature flag, locale, timezone và cấu hình liên quan đúng.
- [ ] Ứng dụng và các phụ thuộc cần thiết sẵn sàng.
- [ ] Không có sự cố môi trường hoặc bảo trì ảnh hưởng test.

### Dữ liệu và tài khoản

- [ ] Dữ liệu có đúng trạng thái ban đầu và định danh truy vết.
- [ ] Dữ liệu biên/negative phù hợp với mục tiêu test đã được chuẩn bị.
- [ ] Không sử dụng dữ liệu production hoặc dữ liệu cá nhân ngoài chính sách.
- [ ] Tài khoản hoạt động, đúng role/tenant và không bị run khác chiếm dụng.
- [ ] Session, browser context hoặc thiết bị xác thực sẵn sàng.
- [ ] Có kế hoạch cleanup/reset và xác định dữ liệu cần giữ nếu thất bại.

### Công cụ, phụ thuộc và bằng chứng

- [ ] Browser/client/thiết bị đúng phiên bản và cấu hình.
- [ ] Dịch vụ ngoài, mock/sandbox và tác vụ nền đã sẵn sàng.
- [ ] Có quyền truy cập log, dashboard và công cụ kiểm tra cần thiết.
- [ ] Evidence location có thể ghi và có quyền truy cập phù hợp.
- [ ] Correlation ID, timestamp và quy tắc đặt tên evidence đã rõ.
- [ ] Đã biết cách báo defect và phân biệt fail với blocked/not run.

Chỉ bắt đầu khi các mục bắt buộc của test case và kế hoạch kiểm thử đều đạt. Nếu có ngoại lệ được phê duyệt, ghi rõ phạm vi, người xác nhận và ảnh hưởng tới kết luận.

## 13. Bàn giao từ chuẩn bị sang thực thi

Sau bước chuẩn bị, người kiểm thử cần có một bản ghi ngắn gọn để bắt đầu thao tác và người khác có thể tiếp tục nếu cần. Bản ghi nên nêu test case/revision, run ID, build, môi trường, dữ liệu và account alias, tiền điều kiện đã xác minh, phụ thuộc, evidence location và cleanup plan.

Trong lúc thực thi, cập nhật kết quả từng bước ngay khi quan sát được, ghi giá trị thực tế và liên kết evidence. Không đợi tới cuối phiên mới nhớ lại toàn bộ thao tác. Nếu môi trường hoặc dữ liệu thay đổi giữa chừng, ghi thời điểm và đánh giá các bước đã chạy có cần thực hiện lại không.

Chuẩn bị có hệ thống giúp manual test trở thành một hoạt động có thể kiểm soát và truy vết. Khi test case rõ, dữ liệu đúng trạng thái, môi trường được xác nhận và cách thu thập bằng chứng đã sẵn sàng, kết quả kiểm thử sẽ có cơ sở để phân tích, báo defect và đưa ra quyết định tiếp theo.
