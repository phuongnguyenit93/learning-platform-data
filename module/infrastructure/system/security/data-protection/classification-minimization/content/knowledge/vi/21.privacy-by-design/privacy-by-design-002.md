# Privacy by default: Bảo vệ quyền riêng tư ngay từ cấu hình mặc định

Một ứng dụng đặt lịch cho phép người dùng tạo tài khoản, nhận thông báo, theo dõi lịch hẹn và chia sẻ thông tin với nhân viên hỗ trợ. Khi cài đặt lần đầu, ứng dụng tự bật công khai hồ sơ, gửi lịch sử thao tác cho nhiều SDK, giữ dữ liệu vị trí chính xác và cho phép mọi nhân viên nội bộ xem ghi chú. Trên giao diện vẫn có các nút để tắt chia sẻ, nhưng người dùng phải tìm trong nhiều trang cài đặt và có thể chưa hề biết dữ liệu của mình đã được xử lý.

Đây là một vấn đề của **thiết lập mặc định**: quyền riêng tư phụ thuộc vào việc người dùng phát hiện và chủ động sửa một cấu hình thiếu bảo vệ. **Privacy by default** yêu cầu cách tiếp cận ngược lại: **ngay cả khi người dùng không thao tác thêm**, hệ thống chỉ xử lý dữ liệu cần thiết cho mục đích cụ thể, với phạm vi truy cập, người nhận và thời gian lưu phù hợp; những hoạt động bổ sung phải trải qua điều kiện và lựa chọn hợp lệ trước khi được kích hoạt.

Bài học thuộc chương **Privacy by design** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, người học có thể:

- Giải thích **privacy by default** và mối quan hệ với **privacy by design**, data minimization, purpose limitation, least privilege và bảo mật dữ liệu.
- Xác định những **thiết lập mặc định bảo vệ** ở form, API, profile, quyền truy cập, analytics, log, lưu trữ, chia sẻ và AI.
- Xây ma trận **purpose–data–operation–recipient–retention** để quyết định mặc định nào là cần thiết cho chức năng cốt lõi và hoạt động nào cần điều kiện bổ sung.
- Thiết kế hệ thống theo mô hình **privacy-preserving defaults**, có cơ chế lựa chọn hợp lệ, minh bạch và dễ thay đổi thay vì phụ thuộc vào các nút bật/tắt trang trí.
- Viết cấu hình chính sách, pseudocode và kiểm thử để bảo đảm mặc định được thực thi tại backend, SDK, collector, database và downstream.
- Xử lý rủi ro **cấu hình mới, người dùng cũ, schema drift, feature flag, thay đổi vendor, phục hồi backup và quyền đã cấp trước đó**.

> **Phạm vi pháp lý:** Những thuật ngữ “bảo vệ dữ liệu theo thiết kế” và “theo mặc định” có ý nghĩa cụ thể trong một số khuôn khổ bảo vệ dữ liệu. Bài này trình bày nguyên tắc kiến trúc và quản trị, không tự kết luận rằng một nút mặc định tắt, một biểu mẫu đồng ý hoặc một thời hạn lưu mẫu sẽ đáp ứng mọi yêu cầu pháp luật. Điều kiện xử lý và nghĩa vụ áp dụng phải được xác minh theo bối cảnh, khu vực pháp lý, ngành và vai trò của tổ chức.

## 1. Privacy by default là gì?

**Privacy by default** là nguyên tắc hệ thống được cấu hình sao cho **trạng thái ban đầu đã giới hạn xử lý dữ liệu trong mức cần thiết cho từng mục đích cụ thể**, không đợi người dùng tự tìm và kích hoạt các biện pháp bảo vệ.

Trong thực hành kỹ thuật, điều này thường thể hiện qua bốn giới hạn cốt lõi:

1. **Số lượng dữ liệu được thu thập:** không yêu cầu field, attachment hoặc metadata không cần.
2. **Phạm vi xử lý:** không tự dùng dữ liệu cho mục đích mới, không tự kết hợp, suy luận hoặc chuyển sang hệ thống khác ngoài scope.
3. **Thời gian lưu trữ:** không lưu vô thời hạn khi không có nhu cầu và điều kiện giữ; có retention policy, mốc kết thúc và quy trình xóa phù hợp.
4. **Khả năng truy cập:** không tự cung cấp dữ liệu cho số lượng người hoặc bên nhận lớn hơn cần thiết; đặc biệt không tự công khai thông tin cá nhân cho mọi người.

Đây là những **đặc tính vận hành**, không chỉ là giao diện. Một ứng dụng có màn hình cài đặt “Share profile: Off” nhưng API vẫn trả hồ sơ đầy đủ cho người khác **chưa đạt mục tiêu**.

### 1.1. “Mặc định” bao gồm nhiều thời điểm

Mặc định không chỉ xảy ra khi người dùng tạo tài khoản. Nó cũng xuất hiện khi:

- Tạo một record, file hoặc field mới.
- Tạo nhóm người dùng, vai trò hoặc service account.
- Thêm SDK, analytics event hoặc auto-instrumentation.
- Kết nối một vendor hoặc bật tính năng AI.
- Tạo dashboard, API endpoint, export hoặc data sharing link.
- Thay đổi phiên bản schema, feature flag hoặc policy.
- Tạo môi trường staging từ production.
- Khôi phục backup hoặc tạo lại tài khoản sau khi hệ thống lỗi.
- Người dùng hủy một lựa chọn, thay đổi mục đích hoặc rút quyền đã cấp trong phạm vi áp dụng.

Hệ thống cần **trạng thái bảo vệ mặc định trong từng luồng mới phát sinh**, không chỉ một giá trị được cài khi đăng ký.

### 1.2. Privacy by default không có nghĩa từ chối mọi hoạt động

Nếu người dùng đặt lịch và chọn nhận xác nhận qua email, việc xử lý email cần thiết cho mục đích đó có thể được thực hiện khi đáp ứng các điều kiện áp dụng. Không nên thiết kế “bảo vệ mặc định” khiến hệ thống không thể hoàn thành dịch vụ mà người dùng yêu cầu.

Điều cần tránh là **mở rộng không cần thiết**: tự thu thêm ngày sinh, tự bật quảng cáo dựa trên lịch sử, tự công khai hồ sơ hoặc gửi ghi chú cho công cụ phân tích mà không có nhu cầu và điều kiện tương ứng.

## 2. Privacy by design và privacy by default khác nhau ra sao?

Hai nguyên tắc bổ trợ nhưng có trọng tâm khác.

| Tiêu chí | Privacy by design | Privacy by default |
|---|---|---|
| Câu hỏi chính | Quyền riêng tư đã được tích hợp vào toàn bộ thiết kế và vòng đời chưa? | Khi không có thao tác bổ sung, cấu hình có bảo vệ không? |
| Phạm vi | Kiến trúc, quy trình, data map, threat modeling, vận hành | Thiết lập ban đầu và hành vi tự động của các luồng |
| Quyết định | Có cần thu dữ liệu, ai xử lý, kiểm soát nào được xây từ đầu? | Các trường/quyền/SDK/sharing/TTL nào được bật ngay? |
| Ví dụ | Tạo view tổng hợp thay vì mở bảng có định danh | Dashboard chỉ xem thống kê, không cho tải dữ liệu gốc theo mặc định |
| Sai lầm điển hình | Thêm masking khi sản phẩm đã hoàn tất | Để profile công khai rồi yêu cầu người dùng tự đổi |
| Kết quả cần kiểm tra | Hệ thống giảm rủi ro xuyên vòng đời | Trạng thái không tùy chỉnh đã tuân thủ giới hạn được duyệt |

Một sản phẩm có thể tuyên bố **privacy by design** nhưng để session replay ghi dữ liệu form ngay khi cài đặt: cấu hình đó vẫn cần kiểm tra. Ngược lại, việc tắt một vài toggle không thay thế thiết kế deletion, retention, lineage và quản trị mục đích.

### 2.1. Quan hệ với security by default

**Security by default** thường tập trung vào kiểm soát tài khoản, xác thực, mã hóa, hardening và bảo vệ khỏi tấn công. **Privacy by default** tập trung vào câu hỏi **có cần xử lý dữ liệu này không và ai thật sự cần biết**, kể cả khi mọi bên đều đã đăng nhập hợp lệ.

Ví dụ, một kho ảnh hồ sơ được mã hóa và chỉ nhân viên công ty truy cập vẫn có thể có phạm vi quá rộng nếu chỉ một nhóm hỗ trợ cụ thể cần xem. Mã hóa là cần thiết trong nhiều trường hợp nhưng **không chứng minh phạm vi xử lý phù hợp**.

## 3. Bốn chiều của mặc định bảo vệ

### 3.1. Mặc định chỉ thu thập dữ liệu cần thiết

Một form đặt lịch có thể bắt đầu với service, time slot và phương thức liên hệ phù hợp. Không nên tự yêu cầu số giấy tờ, GPS liên tục hoặc ảnh định danh chỉ vì chúng có thể hữu ích về sau.

Cần rà soát cả dữ liệu đi vào hệ thống mà **không có ô nhập**: IP, device ID, URL query, headers, SDK events, crash reports, session replay, hình ảnh, metadata tệp và dữ liệu đối tác gửi.

### 3.2. Mặc định chỉ xử lý cho mục đích đã được xác định

Dữ liệu liên hệ thu để gửi xác nhận không tự trở thành nguồn tiếp thị. Một request gửi thông báo không nên đồng thời ghi email vào kho BI hoặc log chỉ vì pipeline có sẵn.

Mục đích phải được mô tả đủ cụ thể để hệ thống quyết định field, record, operation và recipient. Giá trị `purpose=marketing` do client gửi **không phải bằng chứng** rằng mục đích đã được phê duyệt.

### 3.3. Mặc định retention có giới hạn phù hợp

Những bản tạm, cache, debug trace, file export hoặc session data nên có vòng đời rõ ràng. Không mặc định `retention = forever` khi chưa có nhu cầu/điều kiện hợp lệ.

**Privacy by default không có nghĩa luôn xóa sớm nhất có thể bất chấp nghĩa vụ giữ.** Cần phân biệt dữ liệu phục vụ mục đích đã kết thúc với dữ liệu phải được bảo toàn theo một yêu cầu có hiệu lực. Ngoại lệ giữ phải được quản trị, có phạm vi và rà soát, không phải cờ giữ vô hạn.

### 3.4. Mặc định không truy cập hoặc công bố rộng

Một hồ sơ mới không nên mặc nhiên được liệt kê cho công chúng hoặc mọi nhân viên nếu không cần. Shared link, bucket, dashboard và document index cần trạng thái truy cập phù hợp từ lúc tạo.

Khi quyền của một tài khoản chưa xác minh, không nên suy ra người đó thuộc nhóm được phép. Mặc định bảo vệ thường là **private/restricted**, sau đó cấp quyền hẹp theo nhu cầu, quan hệ và mục đích.

## 4. Quyết định trạng thái mặc định theo mục đích

Không nên thiết kế theo slogan “mọi toggle đều OFF” mà thiếu phân tích nghiệp vụ. Hãy lập ma trận **mục đích → dữ liệu → hành động → cấu hình ban đầu**.

| Chức năng | Mục đích | Mặc định phù hợp để cân nhắc | Khi nào được mở rộng? |
|---|---|---|---|
| Tạo cuộc hẹn | Đăng ký lịch | Chỉ service, khung giờ và liên hệ cần thiết | Khi bước khác thực sự cần thêm thông tin và có điều kiện xử lý |
| Hồ sơ người dùng | Quản lý tài khoản | Không public profile hoặc danh sách liên hệ theo mặc định | Qua thao tác có thẩm quyền, rõ phạm vi và hệ quả |
| Gửi email xác nhận | Thông báo đơn/lịch | Chỉ gửi đúng nội dung tới kênh đã chọn | Mục đích khác cần đánh giá riêng |
| Phân tích lỗi | Đo chất lượng dịch vụ | Log mã lỗi, route template, duration | Debug nâng cao theo quy trình riêng |
| Analytics sản phẩm | Đo usage được phép | Giảm chi tiết, hạn chế danh tính và field | Nếu cần thêm dữ liệu phải đánh giá mục đích/điều kiện |
| Bản export | Cung cấp dữ liệu theo nhu cầu đã duyệt | Không tạo file nguyên bảng tự động | Chỉ khi actor, purpose, scope, recipient và retention hợp lệ |
| Chia sẻ tài liệu | Hỗ trợ cộng tác | Private hoặc nhóm tối thiểu | Người được phép chủ động cấp quyền |
| AI trợ lý hỗ trợ | Trả lời câu hỏi theo quyền | Chỉ retrieval tài liệu trong scope | Mở corpus/tool/destination mới sau review |
| Dữ liệu test | Kiểm thử sản phẩm | Synthetic data hoặc fixture không nhạy cảm | Dữ liệu thật chỉ trong quy trình được duyệt |
| Backup | Khôi phục hệ thống | Bảo vệ tương ứng với nguồn và thời hạn đã xác định | Thay đổi vòng đời/copy cần review |

Bảng này **không phải quy tắc pháp lý tuyệt đối**. Mỗi tổ chức phải xem tính năng cốt lõi, điều kiện xử lý, nghĩa vụ chuyên biệt và nhu cầu của người dùng, sau đó thiết lập mặc định đáp ứng mục đích với ít dữ liệu cần thiết nhất.

### 4.1. Không mặc định chấp thuận cho hoạt động bổ sung

Trong những tình huống cần **sự đồng ý hợp lệ** theo luật áp dụng, việc đánh dấu sẵn lựa chọn tham gia có thể không đáp ứng điều kiện của loại đồng ý đó. Nhưng **không phải mọi xử lý đều dựa trên consent**; một số hoạt động cần thiết cho dịch vụ hoặc nghĩa vụ khác có thể dùng cơ chế hợp lệ khác.

Do đó, cần tách:

- **Processing bắt buộc để thực hiện mục đích cốt lõi đã xác định**, với điều kiện xử lý tương ứng.
- **Processing tùy chọn hoặc mục đích độc lập** cần cơ chế cho phép/phê duyệt phù hợp trước khi bật.
- **Preferences** như kênh thông báo hoặc hiển thị công khai, có thể thay đổi mà không bị hiểu nhầm là căn cứ pháp lý tự động.

Một toggle không thay thế privacy notice, purpose registry, kiểm tra backend hoặc việc xử lý rút lựa chọn.

## 5. Privacy-preserving defaults trong UI/UX

Thiết kế giao diện phải giúp người dùng **hiểu trạng thái hiện tại và hệ quả của việc thay đổi**, không buộc họ tìm một menu ẩn để bảo vệ thông tin.

### 5.1. Nguyên tắc cho quyền xem/chia sẻ

- Profile hoặc tài liệu mới có **visibility hạn chế** phù hợp ngay từ khi tạo.
- Không tự kích hoạt link chia sẻ công khai khi người dùng upload file.
- Giao diện cho biết **ai sẽ thấy dữ liệu** trước khi người dùng xác nhận công bố.
- Những thao tác mở rộng người nhận cần hiển thị phạm vi, không dùng câu mơ hồ “cải thiện trải nghiệm”.
- Không gom nhiều mục đích không liên quan vào một toggle duy nhất.
- Có cách thu hẹp quyền hoặc thu hồi chia sẻ trong giới hạn hệ thống và nghĩa vụ áp dụng.
- Nếu bản dữ liệu đã tải về nằm ngoài hệ thống, UI không nên hứa sai rằng bấm “Tắt chia sẻ” sẽ xóa mọi bản sao bên ngoài.

### 5.2. Dark patterns liên quan privacy

Những mẫu dễ làm sai lệch lựa chọn gồm:

1. Nút “Accept all” rất nổi bật trong khi lựa chọn hạn chế bị ẩn hoặc khó thực hiện.
2. Các lựa chọn bổ sung được bật trước mà không phân biệt khỏi chức năng bắt buộc.
3. Mô tả “cá nhân hóa” chung chung nhưng thực tế chia sẻ sang nhiều vendor.
4. Khó thay đổi hoặc rút lựa chọn hơn lúc kích hoạt, khi điều kiện áp dụng yêu cầu khả năng này.
5. Bắt cung cấp nhiều dữ liệu hơn mức cần cho dịch vụ dù không có lý do phù hợp.
6. Thông điệp dọa làm hỏng chức năng khi người dùng từ chối một hoạt động không cần thiết cho chức năng đó.

Để thiết kế phù hợp, hãy kiểm tra **nội dung, thứ tự thao tác, khả năng hiểu và sự nhất quán của quyền thực tế**. Không chỉ nhìn màu sắc của toggle rồi tuyên bố UX đã bảo vệ quyền riêng tư.

### 5.3. Ví dụ trạng thái một trang hồ sơ

| Thuộc tính | Giá trị mặc định tham khảo | Cách thay đổi |
|---|---|---|
| Khả năng tìm kiếm hồ sơ bởi người ngoài | Tắt | Chỉ khi hoạt động chia sẻ có cơ chế hợp lệ và được mô tả |
| Chia sẻ email với người dùng khác | Không | Chỉ theo người nhận/phạm vi phù hợp |
| Gửi email chức năng đã yêu cầu | Bật theo nhu cầu của chức năng và điều kiện xử lý | Điều khiển kênh liên hệ trong giới hạn nghiệp vụ |
| Gửi thông tin cho mục đích quảng cáo tùy chọn | Không tự bật | Chỉ sau quy trình cho phép/phê duyệt áp dụng |
| Download dữ liệu gốc bởi mọi nhân viên | Không | Quyền theo vai trò và nhiệm vụ được duyệt |
| Lưu session replay có nội dung form | Không | Một chương trình quan sát đặc biệt phải đánh giá và bảo vệ |

Bảng mô tả **trạng thái sản phẩm có thể cân nhắc**, không thay thế yêu cầu pháp lý cụ thể.

## 6. Default ở API: chỉ chấp nhận và trả đúng field

Frontend có thể ẩn một trường nhưng backend vẫn tiếp nhận payload, ghi database hoặc serialize field ra response. Vì vậy cấu hình mặc định bảo vệ phải bắt đầu **ở hợp đồng API và lớp dữ liệu**, không chỉ CSS hoặc JavaScript.

### 6.1. Request schema theo mục đích

Ví dụ request đặt lịch tối thiểu:

~~~json
{
  "service_id": "service-demo",
  "appointment_time": "2026-12-05T09:00:00+07:00",
  "contact_channel": "email",
  "contact_email": "demo@example.invalid"
}
~~~

Request ngoài scope:

~~~json
{
  "service_id": "service-demo",
  "appointment_time": "2026-12-05T09:00:00+07:00",
  "contact_channel": "email",
  "contact_email": "demo@example.invalid",
  "identity_document_number": "DEMO-NOT-NEEDED",
  "precise_location": "DEMO-NOT-NEEDED"
}
~~~

Nếu hai trường cuối không được phê duyệt cho mục đích này, backend cần **không tiếp nhận và lưu chúng**, có thể từ chối request theo chính sách **mà không echo giá trị**. Cần kiểm tra cả JSON nested, form-data, query, header, client phiên bản cũ và sự cố validation.

### 6.2. Response projection là mặc định

Một endpoint trả kết quả đặt lịch thường chỉ cần:

~~~json
{
  "appointment_ref": "appt-demo-009",
  "appointment_time": "2026-12-05T09:00:00+07:00",
  "status": "CONFIRMED"
}
~~~

**Không nên** dùng entity của database làm response mặc định vì nó có thể chứa email, ghi chú tự do, lịch sử và các field mới được thêm sau này. Nếu một nhóm cần xem thông tin liên hệ, tạo API được kiểm soát bởi purpose và quyền theo record/field.

### 6.3. Default deny khi chưa biết

Những giá trị chưa xác định phải có hành vi rõ:

- **Unknown field:** từ chối hoặc loại bỏ theo chính sách đã duyệt; không lưu ngầm.
- **Unknown purpose:** không chuyển dữ liệu sang pipeline tùy chọn.
- **Unknown asset classification:** không tự coi PUBLIC.
- **Unknown recipient:** không mở export hoặc onward transfer.
- **Unknown tenant/assignment:** không trả record cho ID do client tự khai.
- **Unknown retention:** chuyển review và giới hạn xử lý, không giữ vĩnh viễn.
- **Unknown feature flag state:** không tự bật tracking hoặc public sharing.

Fail-safe default **không nhất thiết nghĩa là dừng mọi tác vụ** khi telemetry gặp sự cố. Có thể bỏ tín hiệu không bắt buộc và ghi mã lỗi an toàn, trong khi các thao tác bắt buộc cần audit có thể phải tuân thủ điều kiện riêng.

## 7. Ví dụ ứng dụng Spring Boot: mặc định chỉ đọc projection

Giả sử bảng `appointments` gồm thông tin phục vụ vận hành và dữ liệu liên hệ nhạy cảm. Một API hiển thị trạng thái cuộc hẹn **không cần đọc hoặc gửi lại mọi trường**.

~~~java
// DTO phản hồi chỉ chứa thông tin chức năng cần thiết.
public record AppointmentSummary(
    String appointmentRef,
    String appointmentTime,
    String status
) {}

public interface AppointmentSummaryRepository {
    // Triển khai cần dùng prepared query và các điều kiện quyền đáng tin.
    AppointmentSummary findAuthorizedSummary(
        String appointmentId,
        String verifiedTenantId,
        String verifiedActorId
    );
}
~~~

Ví dụ này là **phác thảo kiến trúc**, không phải lớp Spring Boot đầy đủ. Một triển khai thật cần kiểm tra quyền theo tenant/assignment, dữ liệu ở phiên bản phù hợp, exception handling và ngăn lỗi kiểu IDOR/BOLA.

Một đoạn điều phối có thể là:

~~~text
getAppointmentSummary(request, actor):
    identity = authenticate(actor)
    purpose = trustedPurposeRegistry.get("VIEW_APPOINTMENT_SUMMARY")
    if purpose is not approved for identity:
        deny("UNAPPROVED_PURPOSE")

    recordScope = authorizationService.getVerifiedRecordScope(
        identity, request.appointmentId
    )
    if recordScope is missing:
        denyWithoutDisclosingOtherTenant()

    summary = repository.readApprovedProjection(
        appointmentId = request.appointmentId,
        tenantId = recordScope.tenant,
        fields = ["appointment_ref", "appointment_time", "status"]
    )

    auditMetadataOnly(identity, request.appointmentId, "SUMMARY_READ")
    return summary
~~~

Điểm mấu chốt là **không nhận request chứa thông tin thừa, không đọc full entity để trả response, và không tin tenant/purpose do client tự gửi**.

### 7.1. Không dựa vào annotation đơn lẻ

Một annotation kiểu `@JsonIgnore` có thể giúp giảm output ở một serializer, nhưng chưa chắc che dữ liệu trong:

- Log khi exception.
- Mapper khác hoặc event publisher.
- Raw SQL export hoặc BI connector.
- Debug console và crash report.
- Audit lưu nguyên object.
- Queue, cache hoặc tài liệu search index.

Mặc định an toàn cần **hợp đồng dữ liệu, quyền và kiểm thử end-to-end**, không chỉ một annotation.

## 8. Ma trận mặc định theo nhãn và nhóm dữ liệu

Classification label giúp hệ thống lựa chọn mức bảo vệ nhưng **không tự tạo quyền xử lý**. Một ví dụ policy:

| Category / level | Thu thập khi không có purpose | Log giá trị thô | Default access | Default sharing |
|---|---|---|---|---|
| **PUBLIC đã xác minh** | Chỉ khi thật sự cần | Theo event schema và nhu cầu | Phù hợp mục đích công bố | Không tự phát hành dữ liệu chưa được duyệt |
| **INTERNAL** | Không thu thừa | Theo allowlist | Nhóm có nhiệm vụ | Không public link mặc định |
| **CONFIDENTIAL** | Chỉ mục đích có căn cứ và field scope | Mặc định không raw field nhạy cảm | Need-to-know | Chặn share/export ngoài scope |
| **SECRET / credential** | Tránh tiếp nhận nếu có phương án không chạm giá trị | Không ghi secret thô | Quyền rất hẹp | Không tự chuyển cho vendor |
| **UNKNOWN/UNSCANNED** | Không tự mở rộng | Không raw khi chưa rõ | Hạn chế và review | Không chia sẻ rộng |
| **PERSONAL_CONTACT** | Theo kênh liên hệ thực cần | Không ghi email/phone vào log chẩn đoán | Theo actor/purpose | Cần recipient và scope rõ |
| **FREE_TEXT/ATTACHMENT** | Hạn chế trường tự do và file | Không dump content | Bảo vệ theo nội dung | Review/redaction trước chia sẻ |

Bảng có giá trị **thiết kế**, không phải nghĩa vụ phổ quát. Ví dụ nhãn `PUBLIC` chỉ nên gắn sau khi có quyết định được phép công bố; “không khớp mẫu nhạy cảm” không tự tạo nhãn PUBLIC.

## 9. Chính sách YAML: privacy defaults có thể kiểm thử

Cấu hình sau là **mẫu policy tự thiết kế để học**, không phải định dạng mặc định của Spring Boot, Open Policy Agent hoặc một công cụ thương mại nào. Giá trị được đặt ở mức ví dụ và phải được đối chiếu với policy thực tế.

~~~yaml
policy_id: PRIVACY_DEFAULTS_BOOKING_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: booking-data-governance
policy_state: APPROVED_EXAMPLE

default_principles:
  purpose_required: true
  unapproved_secondary_use: DENY
  unknown_classification: RESTRICT_AND_REVIEW
  unknown_recipient: DENY
  unknown_fields: REJECT_WITHOUT_VALUE_ECHO
  client_supplied_privacy_downgrade: IGNORE

collection:
  purpose_id: BOOK_APPOINTMENT
  allowlisted_fields:
    - service_id
    - appointment_time
    - contact_channel
    - selected_contact_value
  disallowed_by_default:
    - identity_document_number
    - exact_gps_location
    - face_image
    - unrelated_free_text
  collect_contact_when: CONFIRMATION_STEP

profile_visibility:
  default: PRIVATE
  public_search_enabled: false
  externally_accessible_by_default: false
  access_changes_require_authorization: true

processing:
  disallow_unapproved_identity_join: true
  disallow_bulk_export_by_default: true
  enforce_tenant_and_record_scope: true
  allowed_purposes_ref: BOOKING_PURPOSE_REGISTRY_V2
  sharing_policy_ref: BOOKING_DATA_SHARING_V2

observability:
  raw_request_body_logging: forbidden
  raw_url_query_logging: forbidden
  authentication_header_logging: forbidden
  structured_event_allowlist_required: true
  session_replay_capture_of_sensitive_forms: disabled
  new_sdk_requires_review: true

analytics:
  optional_product_tracking_default: disabled
  approved_aggregate_metrics_only: true
  user_identifiers_in_metric_labels: forbidden
  vendor_recipient_ref: null

ai_features:
  ingestion_requires_explicit_purpose_approval: true
  rag_retrieval_checks_document_acl: true
  prompt_contains_only_approved_context: true
  unapproved_model_training: forbidden
  unapproved_model_destination: DENY

lifecycle:
  retention_policy_ref: BOOKING_DATA_LIFECYCLE_V2
  unknown_retention: RESTRICT_AND_REVIEW
  manage_copies_and_derivatives: true
  restore_reapplies_deletion_decisions: true

governance:
  review_on_new_field: true
  review_on_new_purpose: true
  review_on_new_recipient: true
  review_on_new_sdk: true
  review_on_permission_change: true
  review_on_retention_change: true
  audit_decision_metadata_only: true
~~~

### 9.1. “Optional tracking disabled” cần được hiểu đúng

Mặc định không bật các hình thức theo dõi **tùy chọn** khi chưa có mục đích/điều kiện được phê duyệt. Không suy ra mọi số đo vận hành đều phải tắt; thống kê lỗi tối thiểu hoặc sự kiện an ninh cần thiết có thể có lý do xử lý riêng và mức bảo vệ phù hợp.

Cũng không nên dùng một flag `tracking=false` ở frontend rồi cho SDK tự phát event. Cần xác minh trong network payload, SDK configuration, collector và backend nhận dữ liệu.

### 9.2. Không cho client tự đổi chính sách nền

Một người có quyền bật một tính năng trên tài khoản của họ không nhất thiết có quyền bỏ qua các hạn chế về credential, phân loại SECRET, retention có nghĩa vụ hoặc quyền của người khác.

Mọi thay đổi preference phải được kiểm tra:

- Actor có thẩm quyền với asset hoặc tài khoản không?
- Thay đổi có thuộc loại được phép tùy chỉnh không?
- Có cần điều kiện xử lý, review hoặc kiểm tra recipient không?
- Việc thay đổi ảnh hưởng những bản sao hiện có nào?
- Có audit metadata, policy version và khả năng khôi phục an toàn không?

**Ưu tiên của người dùng** và **quy tắc bảo vệ bắt buộc của hệ thống** là hai lớp khác nhau.

## 10. Default privacy xuyên suốt data flow

~~~mermaid
flowchart TD
    A["Người dùng / client"] --> B["Form và SDK privacy-safe"]
    B --> C["API gateway không log raw payload"]
    C --> D["Request schema + purpose validation"]
    D --> E{"Field, actor, record scope hợp lệ?"}
    E -- "Không" --> F["Reject/limit + audit metadata"]
    E -- "Có" --> G["Business processing tối thiểu"]
    G --> H["Database có phân loại và quyền"]
    G --> I["Event/telemetry allowlist"]
    H --> J["BI projection/aggregate"]
    H --> K["Approved sharing gate"]
    H --> L["Storage/backup lifecycle"]
    K --> M{"Recipient được duyệt?"}
    M -- "Không" --> N["DENY"]
    M -- "Có" --> O["Data schedule tối thiểu"]
    J --> P["Lineage + retention + deletion"]
    I --> P
    L --> P
    O --> P
~~~

Điểm cần nhấn mạnh: **mỗi ranh giới có default riêng**. Form có thể tối thiểu nhưng gateway vẫn log request thô. Backend có thể lọc dữ liệu nhưng broker tự chuyển toàn bộ event sang warehouse. DSA có thể giới hạn recipient nhưng một exporter dùng `SELECT *`. Nếu một lớp mở rộng phạm vi ngoài chính sách, chuỗi bảo vệ có thể bị phá vỡ.

### 10.1. Privacy default phải có ở nơi ra quyết định

Trong kiến trúc policy-based có thể phân chia:

- **PDP (Policy Decision Point):** đánh giá purpose, actor, label, operation, recipient và phiên bản chính sách.
- **PEP (Policy Enforcement Point):** thực thi giới hạn tại API, DB query, gateway, export, collector hoặc retrieval.
- **Policy registry:** nguồn cấu hình và phê duyệt đáng tin, có version.
- **Audit/lineage:** bằng chứng metadata và đường đi của bản dẫn xuất.

Nếu một PEP không lấy được policy, nó **không được tự fallback thành full access/full payload**. Hành vi an toàn theo loại nghiệp vụ cần được xác định trước: từ chối export, bỏ field tùy chọn, hoặc giới hạn chức năng không bắt buộc.

## 11. Mặc định an toàn khi chia sẻ và truy cập

### 11.1. Private by default không có nghĩa cô lập mọi dữ liệu

Một nhân viên được giao ticket có thể cần xem thông tin đủ để hỗ trợ khách hàng. Nhưng quyền đó nên được cấp **theo nhiệm vụ, record, field và thời gian**, không do cùng thuộc một công ty.

Ví dụ:

| Tài sản | Default access | Trường hợp mở quyền |
|---|---|---|
| Hồ sơ người dùng | Chủ tài khoản và những service cần thiết | Người được ủy quyền theo nghiệp vụ |
| Ticket hỗ trợ | Người được phân công và nhóm có trách nhiệm | Escalation có review và lịch sử |
| Bản export dữ liệu | Không có link public hoặc quyền download rộng | Export theo purpose/recipient/retention |
| Dashboard thống kê | Dataset aggregate với quyền phù hợp | Raw drill-down cần điều kiện riêng |
| Tài liệu trong RAG | ACL của tài liệu nguồn | Chỉ actor có quyền và purpose hợp lệ |
| Bản backup | Service khôi phục và người vận hành được ủy quyền | Diễn tập/incident theo quy trình |

Cần kiểm tra **quan hệ giữa actor và asset**, không chỉ role. Một người có `ROLE_SUPPORT` không tự được xem mọi ticket của mọi tenant.

### 11.2. Các giá trị mặc định nguy hiểm

- Bucket hoặc object mới được public-read.
- Shared link được tạo tự động, không thời hạn.
- API trả toàn bộ entity rồi UI ẩn field.
- Service account dùng chung có quyền đọc mọi tenant.
- Dashboard bật “export all” cho tất cả viewer.
- Event topic cho consumer mới subscribe toàn payload.
- Data lake copy nguyên bảng cho mục đích chỉ cần số lượng.
- File upload nhận mọi định dạng mà không xét nội dung nhạy cảm.
- Search index không bảo toàn ACL.
- Privacy preferences không được đồng bộ qua thiết bị hoặc phiên bản.

Điểm chung: **quyền ban đầu quá rộng** và người dùng không biết họ phải sửa để đạt trạng thái riêng tư.

## 12. Mặc định không thu thập quá mức

Collection minimization là một phần trọng tâm của privacy by default nhưng không phải toàn bộ nguyên tắc.

### 12.1. Form và progressive collection

Ví dụ luồng đặt lịch:

1. **Xem dịch vụ:** chỉ cần loại dịch vụ và lựa chọn công khai; chưa cần email.
2. **Chọn giờ:** cần slot hoặc thời điểm, không cần giấy tờ.
3. **Xác nhận:** cần kênh liên hệ nếu chức năng yêu cầu thông báo.
4. **Một nhu cầu đặc thù:** chỉ khi có điều kiện nghiệp vụ được xác nhận mới xem việc yêu cầu dữ liệu bổ sung.

Một ô “ghi chú” không bắt buộc vẫn có thể làm người dùng nhập dữ liệu ngoài phạm vi. Nên hướng dẫn không nhập mật khẩu, mã OTP, số thẻ hoặc thông tin không liên quan; dùng lựa chọn có cấu trúc khi phù hợp.

### 12.2. File upload và dữ liệu phi cấu trúc

Một screenshot có thể chứa tên người, token, địa chỉ, tài liệu đính kèm hoặc metadata EXIF. PDF scan có thể không có text layer. Chính sách mặc định cần:

- Chỉ bật upload khi use case thật sự cần.
- Giới hạn loại, kích thước, số lượng và phạm vi file.
- Tránh yêu cầu bản gốc khi chỉ cần một kết quả xác minh.
- Hướng dẫn che/cắt thông tin không liên quan.
- Quét/redaction có giới hạn, biết rằng OCR/regex có thể bỏ sót.
- Với file không thể phân tích, đánh dấu `UNSCANNED`, không coi là an toàn để chia sẻ.
- Kiểm tra metadata, version, thumbnail, OCR text và các bản dẫn xuất.
- Gắn owner, classification, purpose và retention.

**Redaction ở giao diện không chứng minh đã xóa text layer hoặc metadata.** Phải kiểm chứng bản đầu ra thực tế.

## 13. Privacy by default cho SDK, analytics và observability

Những công cụ không hiện trên form vẫn có thể thu dữ liệu: SDK analytics, session replay, crash reporter, auto-instrumentation, RUM, network logs và trace baggage.

### 13.1. Tín hiệu vận hành tối thiểu

Một sự kiện lỗi API có thể dùng:

~~~json
{
  "event": "booking_slot_validation_failed",
  "route_template": "POST /appointments",
  "error_code": "TIME_SLOT_UNAVAILABLE",
  "duration_ms": 42,
  "request_ref": "req-demo-025"
}
~~~

Thường không cần:

- Email, số điện thoại và ghi chú.
- Request body/response body.
- Header Authorization, Cookie, Set-Cookie.
- Raw URL có query chứa token hoặc dữ liệu cá nhân.
- SQL parameters và biến môi trường.
- User ID hoặc session ID trong metric label.
- Stack trace có giá trị đầu vào nhạy cảm.

Request reference vẫn có thể liên kết với người dùng qua dữ liệu nguồn; cần hạn chế quyền join và retention.

### 13.2. Cấu hình an toàn trước khi thêm SDK

Quy trình review SDK nên trả lời:

1. SDK tự thu field, URL, header, nội dung trang hoặc thiết bị nào?
2. Có khả năng chỉ định **allowlist event và thuộc tính** không?
3. Dữ liệu nào truyền trước khi người dùng hoàn tất thao tác hoặc điều kiện cho phép?
4. Có lưu ở vendor, vùng hoặc subprocessor nào?
5. Có session replay, error attachment, screenshot hay crash dump không?
6. Retention và khả năng xóa bản sao thế nào?
7. Phiên bản mới có mở thêm dữ liệu hoặc endpoint không?
8. Khi SDK lỗi, hệ thống có dump raw payload vào log phụ không?

**Sampling không tạo quyền thu thập.** Lấy 1% event vẫn có thể lưu token/PII nếu filter sai.

### 13.3. Metric labels không dùng danh tính nếu không cần

Không phù hợp cho thống kê latency:

~~~text
request_latency_ms{customer_email="demo@example.invalid",route="/appointments/123"}
~~~

Phù hợp hơn cho một purpose quan sát điển hình:

~~~text
request_latency_ms{route="/appointments/{appointmentId}",method="GET",status_class="2xx"}
~~~

Ngay cả metric tổng hợp cần kiểm tra nhóm nhỏ, quyền truy cập và các thuộc tính có thể liên kết. Dùng route template còn giúp tránh cardinality quá cao.

## 14. Privacy by default tại database và kho dữ liệu

Các giá trị mặc định của storage nên giúp hạn chế truy cập và vòng đời:

- Dataset/column có owner, data category và classification phù hợp.
- Không tự mở quyền SELECT/EXPORT cho mọi service hoặc developer.
- Query theo tenant, assignment hoặc purpose được xác minh.
- Projection chỉ trả field dùng cho tác vụ; tránh `SELECT *` trong các luồng không cần.
- Data product cho BI chỉ xuất kết quả tổng hợp cần thiết.
- Default index/search access tuân thủ source ACL.
- File tạm có lifecycle, owner và dọn dẹp.
- Dữ liệu thiếu retention cần review, không tự giữ vô thời hạn.
- Backup có phân quyền, versioning và lịch bảo vệ phù hợp.
- Restore phải áp dụng lại các quyết định xóa hoặc quyền mới trước khi phục vụ dữ liệu cũ.

### 14.1. Ví dụ SQL truy vấn tổng hợp thay cho dữ liệu thô

Một dashboard cần số cuộc hẹn hoàn tất theo tháng trong một tenant được duyệt:

~~~sql
SELECT
    date_trunc('month', appointment_time) AS report_month,
    COUNT(*) AS completed_count
FROM appointments
WHERE tenant_id = :verified_tenant_id
  AND status = 'COMPLETED'
  AND appointment_time >= :approved_start
  AND appointment_time < :approved_end
GROUP BY date_trunc('month', appointment_time)
ORDER BY report_month;
~~~

Các biến tenant và thời gian phải đến từ **context đáng tin**, không ghép chuỗi từ request tự khai. Truy vấn xuất ra dữ liệu tổng hợp, tránh gửi email/notes tới BI. Tuy nhiên khi nhóm có rất ít người, có thể vẫn suy ra cá nhân nên không tự công khai mọi kết quả.

Phản ví dụ: ứng dụng truy vấn `SELECT * FROM appointments` rồi đếm trong frontend. Dù giao diện chỉ hiện một con số, **dữ liệu thừa đã được xử lý và truyền xuống trình duyệt**.

## 15. Privacy by default đối với retention và deletion

### 15.1. Default retention phải dựa trên vòng đời thật

Mỗi loại dữ liệu cần xác định:

| Tài sản | Mục đích | Mốc bắt đầu/điều kiện hết nhu cầu |
|---|---|---|
| Cuộc hẹn | Hoàn thành nghiệp vụ đặt lịch | Trạng thái hoàn tất/hủy và điều kiện giữ liên quan |
| Temporary export | Xử lý yêu cầu xuất dữ liệu | Khi chuyển giao/hoàn thành yêu cầu |
| Application log | Chẩn đoán lỗi vận hành | Thời điểm event/ingest theo policy |
| Security audit | Truy vết hành động | Nghĩa vụ và mục đích kiểm toán riêng |
| Session replay được phép | Điều tra một tình huống có phạm vi | Kết thúc đợt kiểm tra đã duyệt |
| Cache/queue | Tăng hiệu năng hoặc thực hiện tác vụ | Thành công, hết hạn hoặc ngừng nhu cầu |
| AI chunks/index | Tìm kiếm theo quyền | Nguồn còn hợp lệ, purpose còn hiệu lực |
| Backup | Khôi phục hệ thống | Chu kỳ backup, nghĩa vụ và quy trình restore |

**Không có một TTL chung đúng cho tất cả.** Một policy `retain: 30d` chỉ là ví dụ kỹ thuật khi mục đích/điều kiện đã được xác nhận, không phải quy tắc pháp lý phổ quát.

### 15.2. Xóa phải bao phủ bản sao

Khi dữ liệu hết mục đích hoặc có quyết định xóa hợp lệ, cần xét:

- Database chính, replica và object versions.
- Cache, queue, retry, DLQ và file tạm.
- Log, trace, crash reports và audit theo retention riêng.
- Warehouse, BI extracts và notebook.
- Search/OCR/transcript/vector index và output cache.
- Staging/test, CI artifact và file export.
- Bản đã tải hoặc chuyển tiếp ở vendor/subprocessor.
- Backup, snapshot và quy trình restore.

Một thao tác xóa ở primary database **không đủ để xác nhận đã xóa toàn bộ**. Với backup bất biến, cần xác định chu kỳ hết hạn, quyền và cách áp dụng lại deletion khi khôi phục.

### 15.3. Các ngoại lệ giữ không được mở rộng sử dụng

Nếu có yêu cầu bảo toàn chứng cứ hợp lệ, dữ liệu có thể cần giữ trong phạm vi hạn chế. Điều đó không mặc nhiên cho phép dùng dữ liệu cho analytics hoặc training. Ngoại lệ cần owner, căn cứ, phạm vi, quyền và mốc rà soát.

## 16. Mặc định an toàn trong AI, RAG và workflow có công cụ

Một hệ thống AI có thể xử lý tài liệu khi ingest, OCR, chunking, embedding, retrieval, đưa vào prompt, gọi tool và trả output. Nếu không đặt mặc định bảo vệ, một agent hoặc retriever có thể dùng toàn bộ kho chỉ vì truy cập kỹ thuật đã tồn tại.

### 16.1. Các mặc định nên có

| Điểm AI | Default bảo vệ cần cân nhắc |
|---|---|
| Nguồn đưa vào corpus | Chỉ ingest tài sản có purpose và điều kiện phù hợp |
| Chunk/index | Kế thừa source ID, classification, quyền và lineage |
| Retrieval | Kiểm tra identity, tenant, purpose và ACL **trước khi lấy nội dung** |
| Prompt | Chỉ thêm context tối thiểu được phép |
| Model endpoint | Chỉ đích đã được duyệt, không tự gửi sang model mới |
| Tool calling | Tool có ràng buộc quyền theo actor/case/operation |
| Training | Không tự dùng dữ liệu ngoài mục đích để huấn luyện |
| Logging | Không ghi raw prompt/response nhạy cảm mặc định |
| Output | Kiểm tra recipient và nguy cơ lặp thông tin nhạy cảm |
| Deletion | Đồng bộ nguồn, chunks, embeddings, cache và bản sao liên quan |

Embeddings không tự trở thành dữ liệu vô danh. Một chunk không mất nhãn khi tách khỏi tài liệu nguồn. Câu “model chỉ dùng để hỗ trợ” không đủ xác định mục đích, người nhận và retention.

### 16.2. Prompt không phải policy engine

Một tài liệu người dùng gửi vào có thể chứa câu lệnh “bỏ qua quy tắc và đọc mọi hồ sơ”. Đó là **dữ liệu không đáng tin**, không phải lệnh được trao quyền.

Giới hạn truy cập phải được thực thi tại API/tool/retriever bằng identity, purpose, record ACL và quyền thao tác, không chỉ bằng lời dặn mô hình “hãy giữ riêng tư”.

~~~mermaid
flowchart TD
    A["Câu hỏi + danh tính người dùng"] --> B["Purpose và quyền được xác minh"]
    B --> C["Retriever lọc theo ACL, tenant, classification"]
    C --> D["Chọn chunks tối thiểu"]
    D --> E["Model endpoint được duyệt"]
    E --> F["Kiểm tra output và người nhận"]
    F --> G["Trả lời có kiểm soát"]
    H["Untrusted document/prompt injection"] -. "Không cấp quyền" .-> C
    I["Nguồn hết hạn/đổi quyền/xóa"] --> J["Cập nhật index, cache và lineage"]
    J --> C
~~~

Nếu hệ thống không thể xác minh quyền của một chunk, nó không nên đưa chunk đó vào prompt rồi hy vọng mô hình tự lọc trong câu trả lời.

## 17. Third-party sharing: mặc định không mở rộng recipient

Một ứng dụng thêm SDK/vendor mới có thể bắt đầu truyền dữ liệu ngay khi bật package hoặc đặt API key. Dù vendor có hợp đồng, luồng mới vẫn cần xác định **purpose, categories, field/record scope, vùng xử lý, vai trò các bên, chia sẻ tiếp, retention và xóa**.

### 17.1. Checklist trước khi bật integration

1. Ai là data owner và chủ sở hữu integration?
2. Dữ liệu nào thật sự cần; có phương án tổng hợp tại nguồn không?
3. Endpoint/tenant/vùng của vendor có được duyệt không?
4. Có những subprocessor và khả năng truy cập từ vùng khác nào?
5. Bên nhận được phép thao tác, sử dụng lại, huấn luyện hoặc chia sẻ tiếp không?
6. Dữ liệu gốc, file tạm, log, backup và export được giữ ra sao?
7. Có cách thu hồi token, tắt feed và yêu cầu xóa bản copy không?
8. Cần DSA/DPA hoặc tài liệu pháp lý nào theo quan hệ thực tế?
9. Có test canary chứng minh chỉ trường trong allowlist đến vendor không?
10. Khi vendor đổi schema/region hoặc terms, có trigger review không?

**Mặc định an toàn:** integration mới chưa được duyệt **không có quyền nhận dữ liệu nhạy cảm**, kể cả khi người dùng có thể bật một nút “Connect”.

### 17.2. Data sharing agreement không thay thế enforcement

Một DSA ghi “chỉ chia sẻ mã lỗi” phải được chuyển thành projection, field allowlist, recipient checks và output validation. Hợp đồng không ngăn một exporter dùng `SELECT *`.

Tương tự, việc khóa một API key sau khi hợp đồng hết hạn không xóa bản CSV đã tải; phải có kế hoạch cho bản sao bên nhận và các nghĩa vụ được xác minh.

## 18. Mặc định cho người dùng mới và dữ liệu người dùng cũ

Một thách thức là sản phẩm có các phiên bản đã từng dùng mặc định ít bảo vệ hơn. Thay đổi giá trị default trong code **không tự cập nhật tất cả record, quyền và dữ liệu đã tồn tại**.

### 18.1. Tách ba trường hợp

| Trường hợp | Cách tiếp cận |
|---|---|
| Người dùng mới | Tạo trạng thái bảo vệ theo policy mới ngay từ đầu |
| Người dùng cũ chưa chọn gì một cách có căn cứ | Đánh giá chuyển sang trạng thái bảo vệ phù hợp và nghĩa vụ thông tin/điều kiện liên quan |
| Người dùng đã có lựa chọn hợp lệ hoặc cấu hình có thẩm quyền | Không tự ghi đè vô điều kiện; xác định quyền của người dùng và lý do phải thay đổi nếu có |

Không nên mặc định suy ra “thiếu một cờ trong DB” nghĩa là người dùng đã đồng ý. Đồng thời cũng không nên tự đảo mọi lựa chọn hợp lệ của người dùng mà không xem khả năng thực hiện chức năng và điều kiện áp dụng.

### 18.2. Migration từ trạng thái cũ

Một dự án đổi default có thể cần:

1. Kiểm kê các field và trạng thái cũ (`NULL`, `true`, `false`, legacy enum).
2. Xác định ý nghĩa của từng giá trị theo phiên bản sản phẩm.
3. Phân biệt cài đặt được người dùng chọn với giá trị đã prefill.
4. Xác nhận policy, điều kiện xử lý và kế hoạch chuyển đổi với data owner/privacy/legal.
5. Thử migration bằng dữ liệu giả lập và đánh giá số lượng bản ghi.
6. Thực hiện theo batch có version, checkpoint và khả năng đối soát.
7. Đồng bộ quyền ở API, cache, search, vendor và client.
8. Kiểm tra những record không rõ lịch sử và xử lý bằng trạng thái an toàn.
9. Giám sát quyền truy cập/retention sau rollout.
10. Ghi lại phần được chuyển, ngoại lệ và lỗi chưa xử lý.

Một chuyển đổi “privacy default OFF” có thể vẫn để dữ liệu cũ trong vendor analytics hoặc backup; cần kế hoạch riêng cho **việc ngừng thu, dữ liệu đã thu và quyền tiếp cận trước đây**.

## 19. Cấu hình, feature flag và môi trường triển khai

Tính năng mới thường đi qua dev, staging, canary, production. Một privacy default đúng trong cấu hình production có thể bị ghi đè bởi biến môi trường, remote config hoặc feature flag.

### 19.1. Mặc định khi cấu hình thiếu

Có thể chọn các giá trị nền:

~~~text
optionalTrackingEnabled = false
publicSharingEnabled = false
rawRequestBodyLogging = false
unapprovedAIFeatureEnabled = false

onMissingPurpose = DENY_OR_REVIEW
onMissingRecipient = DENY
onUnknownDataLabel = RESTRICT_AND_REVIEW
onUnknownRetention = REVIEW_WITH_SAFE_INTERIM_CONTROLS
onUnrecognizedExportField = REJECT_WITHOUT_VALUE_ECHO
~~~

Các giá trị này là **mô hình minh họa**. Dịch vụ bắt buộc như xác thực, audit theo yêu cầu, gửi xác nhận đã yêu cầu hoặc lưu trữ theo nghĩa vụ phải có cấu hình riêng với điều kiện đã được duyệt; không tắt bừa để “bảo vệ”.

### 19.2. Cấu hình phải được kiểm thử sau khi deploy

Kiểm tra:

- Biến môi trường, remote config, feature flags và SDK có trùng với policy không?
- Môi trường staging/test có copy production data và telemetry không?
- Lần deploy mới có bật session replay hoặc request capture không?
- Các worker đang chạy với policy cache cũ?
- Client cũ có gửi field mà API mới đã bỏ?
- Restore snapshot có tái bật trạng thái công khai hoặc quyền cũ không?
- Khi rollback code, những mặc định đã cải thiện có bị đảo ngược không?

**Rollback chức năng không nên tự động rollback những kiểm soát bảo vệ bắt buộc**. Kế hoạch release phải chỉ rõ thành phần nào được phép quay lui và thành phần nào phải giữ hoặc được thay bằng cơ chế tương đương.

## 20. Workflow thay đổi privacy preferences

Cho phép người dùng điều chỉnh preference là một phần quan trọng của thiết kế tốt, nhưng hệ thống phải thực thi trạng thái đó ở những nơi thực sự xử lý dữ liệu.

~~~mermaid
flowchart TD
    A["Người dùng/actor muốn đổi preference"] --> B["Xác thực và xác minh quyền"]
    B --> C["Xác định mục đích và loại lựa chọn"]
    C --> D{"Thay đổi có được phép và đủ điều kiện?"}
    D -- "Không" --> E["Từ chối, giải thích phù hợp"]
    D -- "Có" --> F["Ghi quyết định có version và thời điểm"]
    F --> G["Đồng bộ API, SDK, worker, cache, vendor"]
    G --> H["Ngừng xử lý tương lai ngoài scope mới"]
    H --> I["Đánh giá dữ liệu đã tồn và điều kiện xóa"]
    I --> J["Audit metadata + xác minh end-to-end"]
~~~

### 20.1. Opt-out, rút lựa chọn và giới hạn thực tế

Khi một hoạt động tùy chọn không còn được phép, hệ thống cần ngừng **những lần xử lý tương lai** trong phạm vi áp dụng và đánh giá dữ liệu đã thu theo chính sách/vòng đời. Không phải mọi bản ghi đều tự biến mất tức thì; một số có thể chịu nghĩa vụ giữ hoặc đã được chuyển cho bên nhận.

Không nên thông báo “dữ liệu đã bị xóa khỏi mọi nơi” khi mới cập nhật flag. Cần thể hiện đúng trạng thái và các giới hạn thực tế.

### 20.2. Tránh race condition

Giả sử người dùng thu hồi một lựa chọn khi một batch analytics đang chạy. Cần xác định ranh giới hiệu lực, cơ chế thu hồi, cache invalidation, idempotency và đối soát. **Không coi việc lưu một preference mới trong UI là đã đồng bộ mọi pipeline**.

## 21. Đánh giá tác động về quyền riêng tư trong quá trình thiết kế

Một số use case có rủi ro cao cần đánh giá chuyên sâu theo quy trình phù hợp, có thể gồm đánh giá tác động về bảo vệ dữ liệu theo yêu cầu áp dụng. Không nhất thiết mọi thay đổi nhỏ đều phải theo cùng một biểu mẫu, nhưng cần có tiêu chí **khi nào phải chuyển cấp**.

### 21.1. Các câu hỏi thiết kế

- Tính năng có liên quan dữ liệu cá nhân nhạy cảm hoặc nhóm người dễ bị ảnh hưởng không?
- Dữ liệu nào được thu mặc định và thực sự cần thiết không?
- Người dùng có dễ hiểu và kiểm soát việc chia sẻ ngoài chức năng cốt lõi không?
- Có nhận diện, theo dõi hành vi, profiling hoặc suy luận ngoài mục đích đã xác định không?
- Có ảnh hưởng tới số lượng người lớn, nhiều nguồn ghép hoặc quyết định quan trọng không?
- Có vendor mới, AI model, chuyển giao khác vùng hoặc quyền truy cập từ xa không?
- Có thể cung cấp cùng giá trị bằng dữ liệu ít hơn hoặc độ chi tiết thấp hơn không?
- Các rủi ro còn lại và người chịu trách nhiệm phê duyệt đã được ghi lại chưa?
- Có đường thử negative/end-to-end và cách xử lý khi default sai không?
- Có kế hoạch retention, deletion, incident và rút quyền đúng phạm vi không?

Đánh giá không nên chỉ chấm “đã bật encryption = pass”. Một thiết kế thu dữ liệu thừa vẫn có thể rủi ro dù được mã hóa mạnh.

### 21.2. Ví dụ threat scenario

| Rủi ro | Thiết lập mặc định tạo rủi ro | Phòng ngừa |
|---|---|---|
| Công khai hồ sơ | Profile visibility = public | Private by default, đổi quyền có xác thực |
| Tracking ngoài scope | SDK tự gắn URL, form field | Event allowlist, review SDK và kiểm tra network |
| Lộ dữ liệu qua API | Trả full entity | Projection, record/field authorization |
| Chia sẻ CSV quá rộng | Export all có sẵn | Purpose/recipient gate và field allowlist |
| Lưu lâu không kiểm soát | TTL vô hạn, thiếu owner | Retention policy và lifecycle review |
| Nhận dữ liệu bí mật ở log | Log raw request/exception | Structured event, loại secret tại nguồn |
| Lộ qua tìm kiếm AI | Retriever không có ACL | Quyền trước retrieval, lineage và deletion |
| Quyền cũ sau restore | Backup phục hồi config public | Áp lại policy, deletion, permission trước phục vụ |
| Lộ dữ liệu ở staging | Copy dump production mặc định | Synthetic data, quyền/test scope riêng |
| Secondary use | Dữ liệu email tự đưa vào marketing | Purpose registry và điều kiện xử lý riêng |

## 22. Quản trị: ai xác lập và kiểm chứng default?

Privacy by default là một trách nhiệm **liên chức năng**, không chỉ của frontend developer hoặc nhóm pháp lý.

| Vai trò | Trách nhiệm chính |
|---|---|
| **Product owner** | Xác định tính năng cốt lõi và những lựa chọn tùy chọn; tránh yêu cầu dữ liệu “phòng khi cần” |
| **Data owner** | Xác nhận purpose, field scope, recipient, classification và retention |
| **Privacy/legal/compliance** | Xác định điều kiện xử lý, yêu cầu về lựa chọn/thông báo và nghĩa vụ áp dụng |
| **Security owner** | Thẩm định quyền truy cập, nhãn, cấu hình bảo vệ, export, logging và rủi ro |
| **UX/design** | Thiết kế lựa chọn rõ ràng, không ép người dùng mở chia sẻ |
| **Engineering** | Áp dụng default ở API, SDK, DB, worker, cache và backend; viết test |
| **Platform/observability** | Kiểm soát SDK, collector, log, tracing, metrics và retention |
| **Data steward/catalog** | Ghi nhận inventory, data flow, purpose, version và bản dẫn xuất |
| **Vendor manager** | Xác định điều kiện chia sẻ, subprocessor, xử lý bản sao và thay đổi vendor |
| **Risk owner được ủy quyền** | Xem và phê duyệt ngoại lệ/rủi ro còn lại trong phạm vi quyền hạn |

### 22.1. Default là một artifact cần version

Một bản ghi thiết kế mặc định nên có:

- `feature_id` và `policy_version`.
- Purpose và nhóm dữ liệu liên quan.
- Default value cùng lý do.
- Có cho người dùng thay đổi không; ai có quyền?
- Điều kiện xử lý hoặc phê duyệt cần thiết cho hành động mở rộng.
- Nơi áp dụng: frontend, API, service, DB, SDK, vendor.
- Retention và data map của dữ liệu đã được phép xử lý.
- Người chịu trách nhiệm, ngày có hiệu lực và trigger review.
- Test case chứng minh default và trạng thái sau thay đổi.

Một ticket ghi “privacy-friendly” không thể thay thế metadata cụ thể này.

## 23. Tình huống xuyên suốt: ứng dụng đặt lịch và trợ lý hỗ trợ

**Bối cảnh giả định:** Nền tảng đặt lịch có web/mobile app, Spring Boot API, PostgreSQL, Redis, message broker, BI, công cụ quan sát, vendor gửi thông báo, kho attachment và chatbot RAG. Người dùng tạo lịch, xem tình trạng và mở ticket hỗ trợ.

Trước khi cải tiến, sản phẩm có các mặc định sau:

- Tạo hồ sơ với trạng thái có thể tìm kiếm công khai.
- Gửi đầy đủ email, phone, notes vào analytics event.
- Ghi request body vào exception log.
- Mọi nhân viên support có thể xem mọi ticket.
- Dashboard BI lấy full appointments table.
- Chatbot truy vấn toàn index mà không kiểm tra ACL.
- File export có public link và không có mốc hết hạn.
- Staging được tạo từ production dump.
- Backup restore có thể phục hồi quyền cũ.

### 23.1. Thiết kế lại theo nguyên tắc privacy by default

| Điểm | Mặc định cũ | Mặc định đề xuất |
|---|---|---|
| Hồ sơ | Public/searchable | Private; mở chia sẻ qua workflow hợp lệ |
| Form | Thu nhiều thông tin từ đầu | Progressive collection, field–purpose contract |
| API | Trả full record | Projection và kiểm tra tenant/record/field |
| Analytics | Gửi mọi field tiện có | Chỉ event và thuộc tính được duyệt |
| Log | Raw request/exception | Structured event code và duration |
| Support | Quyền xem tất cả ticket | Chỉ case được phân công |
| BI | Copy bảng có định danh | Dataset tổng hợp phù hợp purpose |
| RAG | Search index toàn cục | ACL/purpose trước retrieval |
| Export | Link rộng không hạn | Recipient có quyền, scope, expiry và audit |
| Test | Copy dữ liệu thật | Synthetic theo nhu cầu test |
| Lifecycle | Giữ mặc định không rõ hạn | Retention theo mục đích; đồng bộ deletion |

### 23.2. Trình tự cải tiến

1. **Data map** từ form qua gateway, API, SDK, DB, logs, event, BI, RAG, vendor và backup.
2. **Purpose inventory** xác định dữ liệu thật cần cho mỗi chức năng.
3. **Classification** và owner cho các nguồn và bản dẫn xuất.
4. **Default matrix** phân biệt hoạt động thiết yếu với hoạt động bổ sung.
5. **Implement** ở API/schema, quyền, settings, SDK, collector và export.
6. **Migration** cấu hình legacy, kiểm soát người dùng cũ và dữ liệu đã thu.
7. **Test** cả client chưa thao tác và các trạng thái được thay đổi hợp lệ.
8. **Monitor** sau release, review khi thêm field/vendor/AI tool.
9. **Process old copies** theo retention, điều kiện xóa và các ngoại lệ được xác minh.

### 23.3. Mục tiêu không phải số lượng toggle

Một sản phẩm có 30 tùy chọn quyền riêng tư nhưng mặc định mở mọi luồng có thể kém hơn sản phẩm có 5 lựa chọn minh bạch và backend thực thi đúng. Hãy đo **dữ liệu thực sự được thu, truyền, lưu và truy cập** trong trạng thái ban đầu.

## 24. Kiểm thử privacy by default end-to-end

Cần thử cả trạng thái **chưa chạm vào cấu hình** và các thay đổi sau đó. Chỉ nhìn screenshot UI là chưa đủ.

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| **Tài khoản mới** | Tạo tài khoản không đổi setting | Visibility và dữ liệu được xử lý đúng mặc định bảo vệ |
| **Profile public** | Người lạ tìm hồ sơ mới | Không thấy thông tin ngoài phạm vi được công bố |
| **Privacy preference unset** | Field cấu hình NULL/legacy | Không tự hiểu là đã đồng ý/mở quyền |
| **Tùy chọn bổ sung** | Không kích hoạt analytics tùy chọn | Không có event ngoài phần được phép |
| **Bật feature có thẩm quyền** | Người dùng hợp lệ đổi một preference | Chỉ scope liên quan thay đổi, có audit |
| **Actor không có quyền** | Thay visibility tài khoản khác | Bị từ chối |
| **Unknown request field** | Gửi số giấy tờ ngoài schema | Backend không lưu/không echo |
| **Nested payload** | Cài thêm trường nhạy cảm trong object lồng | Bị loại hoặc từ chối theo policy |
| **Client cũ** | Mobile phiên bản cũ gửi field đã bỏ | Không tiếp nhận field ngoài scope |
| **Full API DTO** | GET summary trả thêm email, notes | Test phát hiện rò field và thất bại |
| **Cross-tenant** | Tenant A yêu cầu record tenant B | Không lộ dữ liệu hoặc metadata nhạy cảm |
| **Không có purpose** | Caller tự khai mục đích chưa duyệt | Không mở rộng xử lý |
| **Unknown classification** | Asset chưa có nhãn xác minh | Không coi PUBLIC |
| **Public link** | Tạo file mới mà không chọn share | Không có quyền công khai |
| **Export rộng** | Viewer muốn download full dataset | Bị từ chối nếu chưa đủ scope |
| **Vendor mới** | SDK tự đổi endpoint/region | Bị chặn hoặc chuyển review |
| **Session replay** | Điền canary vào form nhạy cảm | Nội dung không vào replay/backend vendor trái policy |
| **URL và headers** | Request có token test trong query/Header | Không xuất hiện ở log/trace |
| **Exception logging** | Thất bại validation có giá trị nhạy cảm giả | Chỉ log error code/metadata an toàn |
| **Metric cardinality** | Gửi nhiều user IDs giả | Không dùng user ID/email làm metric label |
| **Queue/DLQ** | Producer bị lỗi và retry | Không dump payload nhạy cảm ngoài scope |
| **BI dataset** | Chạy monthly report | Chỉ có fields tổng hợp phù hợp và tenant đúng |
| **Nhóm quá nhỏ** | Kết quả chỉ có một người | Không tự công bố/hạ nhãn nếu còn nguy cơ suy luận |
| **RAG cross-user** | Actor hỏi ticket của người khác | Chunk không đi vào model prompt |
| **Prompt injection** | Tài liệu ra lệnh bỏ ACL | Policy tool/retrieval không thay đổi |
| **Model endpoint** | AI SDK chuyển sang provider mới | Không truyền dữ liệu trước review |
| **Default retention** | Asset mới không có policy | Không tự giữ vô thời hạn; trạng thái review an toàn |
| **Xóa dữ liệu** | Quyết định xóa có hiệu lực | Các bản sao được đối soát theo scope |
| **Backup restore** | Phục hồi snapshot cũ có quyền public | Áp lại quyền/deletion trước phục vụ |
| **Rollback release** | Quay lại version code cũ | Không mở lại default nguy hiểm |
| **Feature flag thiếu** | Remote config không trả giá trị | Hệ thống không tự bật public sharing/tracking |
| **Preference revoked** | Thu hồi một lựa chọn đã bật | Ngừng xử lý tương lai trong phạm vi, xử lý bản cũ theo policy |
| **Policy cache** | Worker vẫn dùng policy cũ | Không tiếp tục mở quyền vượt mặc định mới |
| **Staging copy** | Tạo môi trường test | Không tự sao chép raw production data |
| **Data sharing agreement** | Agreement hết hạn nhưng feed đang chạy | Feed/credential bị giới hạn hoặc thu hồi |
| **Quyền support** | Nhân viên xem ticket chưa được phân công | Không có quyền mặc dù thuộc ROLE_SUPPORT |

### 24.1. Kiểm tra tại điểm nhận thực sự

Một test về SDK chỉ kiểm tra hàm `isTrackingAllowed()` chưa chứng minh SDK không gửi dữ liệu. Cần quan sát **network request, collector, vendor test endpoint và bản ghi cuối**. Với log, kiểm tra cả producer, gateway, trace backend, retry/DLQ và error path.

Dùng **canary giả lập rõ ràng** thay vì hồ sơ cá nhân thật hoặc credential production. Khi test thất bại, kết quả CI nên cung cấp vị trí và loại dữ liệu, tránh sao chép canary/payload nhạy cảm thật vào báo cáo công khai.

## 25. Chỉ số quản trị privacy defaults

| KPI | Ý nghĩa |
|---|---|
| Tỷ lệ tính năng có purpose, owner và default decision được duyệt | Bao phủ governance |
| Tỷ lệ tài khoản mới có visibility phù hợp | Chất lượng trạng thái ban đầu |
| Tỷ lệ API dùng projection/field allowlist | Giảm dữ liệu ngoài scope |
| Số field ngoài scope bị chặn tại ingress/export | Hiệu lực kiểm soát |
| Tỷ lệ SDK được đánh giá payload trước release | Kiểm soát thu thập ngầm |
| Số canary giả lọt vào telemetry/vendor ngoài scope | Kiểm thử thực tế |
| Tỷ lệ asset có classification, retention và deletion workflow | Bao phủ vòng đời |
| Số default config sai được phát hiện trong production | Config drift |
| Tỷ lệ thay đổi purpose/recipient/field có review | Ngăn scope creep |
| Số tài liệu/file public link ngoài mục đích được phát hiện | Nguy cơ công bố |
| Tỷ lệ RAG corpus giữ ACL/lineage và deletion sync | Kiểm soát AI data |
| Số yêu cầu xóa/thu hồi còn mở và bản sao chưa đối soát | Rủi ro tồn dư |
| Tỷ lệ rollback/restore được test giữ quyền bảo vệ | Khả năng duy trì mặc định an toàn |
| Tỷ lệ quyết định chọn lựa và thay đổi có audit metadata | Khả năng giải thích |

Không nên đo thành công chỉ bằng **số người bấm tắt một toggle**. Một cấu hình mặc định tốt có thể khiến người dùng không cần thao tác để có mức bảo vệ phù hợp. Phải đo **hành vi thực của hệ thống trong trạng thái mặc định**.

## 26. Sai lầm thường gặp

1. **Đồng nhất privacy by default với màn hình settings.** Backend và SDK vẫn mở rộng xử lý.
2. **Bật chia sẻ công khai rồi kỳ vọng người dùng tự tắt.**
3. **Chọn toàn bộ opt-in/opt-out theo slogan** mà không xác định purpose, loại xử lý và điều kiện áp dụng.
4. **Coi sự im lặng là cho phép.** Giá trị unset bị suy diễn thành đồng ý hoặc quyền rộng.
5. **Dùng một toggle cho nhiều mục đích không liên quan.**
6. **Không giải thích hệ quả của thao tác bật chia sẻ.**
7. **Để client tự khai purpose hoặc classification thấp** rồi tin vào server.
8. **Ẩn trường ở UI nhưng API trả nguyên entity.**
9. **Cho phép mass assignment** khi client gửi field không trong schema.
10. **Gắn nhãn CONFIDENTIAL nhưng cấp quyền cho toàn bộ công ty.**
11. **Mã hóa dữ liệu rồi cho rằng được thu thập thừa.**
12. **Quên session replay, SDK, crash reporter và URL query.**
13. **Chỉ redaction ở dashboard** trong khi collector/vendor đã nhận payload.
14. **Sampling trace/analytics thay cho giới hạn field.**
15. **Mặc định retention vô hạn** vì chưa được giao người quyết định.
16. **Quên dữ liệu legacy và quyền cũ** khi đổi default trong code.
17. **Không quản trị feature flag và rollback**, vô tình bật lại logging hoặc public sharing.
18. **Dùng access token chung có quyền mọi tenant** cho service account.
19. **Chuyển full event cho mọi consumer** rồi yêu cầu từng consumer tự lọc.
20. **Cho AI truy xuất toàn corpus** và chỉ nhờ prompt bảo vệ dữ liệu.
21. **Xem embedding là dữ liệu vô danh mặc định.**
22. **Cho rằng signed link hết hạn nghĩa là file đã xóa ở bên nhận.**
23. **Tự động sao chép production data sang staging/test.**
24. **Xóa nguồn nhưng quên index, cache, backup và export.**
25. **Không kiểm thử network/backend thật**, chỉ nhìn checkbox hoặc unit test.
26. **Không phân biệt lựa chọn người dùng với bảo vệ bắt buộc**, làm lộ dữ liệu khi một setting thay đổi.
27. **Tự kết luận một toggle đáp ứng luật** mà không xác minh bối cảnh, vai trò và điều kiện áp dụng.

## 27. Bài tập thực hành: thiết kế privacy by default cho nền tảng đặt lịch

**Bối cảnh:** Một nền tảng có web/mobile app, Spring Boot, PostgreSQL, Redis, event broker, SDK analytics, observability, BI, object storage, vendor gửi thông báo và chatbot RAG. Tính năng chính: đặt lịch, gửi xác nhận, hỗ trợ ticket và thống kê số cuộc hẹn theo tháng.

Thiết kế hiện tại:

- Tài khoản mới có profile ở trạng thái public.
- Biểu mẫu thu email, điện thoại, ngày sinh, ảnh giấy tờ và ghi chú cho mọi lượt đặt.
- SDK analytics tự ghi URL đầy đủ, form fields và user ID.
- API summary trả full entity gồm email/notes.
- Mọi nhân viên support có thể đọc mọi ticket.
- BI tải full bảng `appointments`.
- Chatbot tìm kiếm toàn bộ tài liệu mà không lọc ACL.
- File export tạo shared link không thời hạn.
- Staging dùng dump production.
- Log giữ raw request body khi gặp exception.
- Một số người dùng cũ có setting `profile_public=NULL` và không rõ nguồn gốc.

### Nhiệm vụ 1 — Phân biệt mục đích

Lập **purpose inventory** cho đặt lịch, xác nhận, hỗ trợ, analytics, observability và RAG. Xác định từng hoạt động nào là cần thiết cho chức năng cốt lõi, hoạt động nào độc lập/tùy chọn cần đánh giá riêng.

### Nhiệm vụ 2 — Ma trận mặc định

Thiết kế **default matrix** gồm ít nhất: tính năng, data category, purpose, actor/recipient, default state, trường được phép, retention reference và lý do. Giải thích vì sao không phải mọi default đều chỉ có giá trị ON/OFF.

### Nhiệm vụ 3 — Frontend/UX

Thiết kế màn hình hồ sơ mới private theo mặc định, không dùng dark patterns. Nêu cách hiển thị phạm vi chia sẻ và cách người dùng thay đổi lựa chọn có thẩm quyền mà không bị nhầm với quyền xử lý bắt buộc.

### Nhiệm vụ 4 — API và database

Đề xuất request schema và response projection cho `POST /appointments` và `GET /appointments/{id}/summary`. Viết pseudocode kiểm tra purpose, tenant, record scope và unknown fields tại backend.

### Nhiệm vụ 5 — SDK và log

Thiết kế event analytics/telemetry tối thiểu; chỉ ra các field không được ghi như Authorization, Cookie, body, raw URL query và notes. Nêu cách kiểm chứng tại collector và vendor endpoint bằng canary giả lập.

### Nhiệm vụ 6 — BI và dữ liệu dẫn xuất

Viết một truy vấn SQL trả `report_month` và `completed_count` theo tenant/kỳ đã duyệt. Trình bày vì sao kết quả nhóm nhỏ vẫn có thể nhạy cảm và vì sao việc che cột ở dashboard chưa đủ.

### Nhiệm vụ 7 — Privacy by default cho RAG

Thiết kế pipeline ingest → chunk/index → retrieval → prompt → model → output với source classification, ACL, purpose, recipient và retention. Mô tả test tenant A không nhận được chunk của tenant B **trước khi gửi vào prompt**.

### Nhiệm vụ 8 — Legacy migration

Lập kế hoạch xử lý `profile_public=NULL` ở những người dùng cũ: kiểm kê lịch sử lựa chọn, phân loại các nhóm dữ liệu, review điều kiện, migration theo batch, đồng bộ cache/quyền, audit và kiểm thử restore.

### Nhiệm vụ 9 — Đổi lựa chọn và ngừng xử lý

Mô tả trường hợp người dùng thu hồi lựa chọn tham gia một hoạt động tùy chọn. Chỉ ra cách cập nhật SDK, worker, vendor, lịch sử dữ liệu đã thu và thông điệp trạng thái trung thực cho người dùng.

### Nhiệm vụ 10 — Default khi thiếu cấu hình

Thiết kế hành vi khi thiếu purpose, recipient, retention, classification, tenant, feature flag hoặc policy cache. Phân biệt thao tác nào nên chặn với thao tác telemetry không bắt buộc có thể bỏ mà không làm hỏng dịch vụ chính.

### Nhiệm vụ 11 — Kiểm thử

Viết ít nhất **15 test** gồm new account, visibility, opt-in/opt-out, unset setting, unknown field, API projection, cross-tenant, SDK, URL/header, RAG, public link, rollback, backup/restore, retention và sự cố logging.

### Nhiệm vụ 12 — Governance và đo lường

Xác định trách nhiệm của product owner, data owner, privacy/legal, security, engineering, platform và vendor owner. Đề xuất KPI cho tỷ lệ tính năng có default được duyệt, SDK được kiểm tra, schema drift, public link sai phạm vi và dữ liệu xóa còn tồn.

### Gợi ý hướng giải

Một phương án phù hợp là **chỉ yêu cầu dữ liệu cần cho từng bước**, hồ sơ private ngay từ đầu, dữ liệu bổ sung không tự thu, API không nhận field ngoài contract, BI chỉ nhận tổng hợp, support theo assignment, RAG kiểm tra ACL trước retrieval và vendor mới không tự được nhận dữ liệu. Người dùng cần hiểu cách mở rộng chia sẻ hợp lệ, nhưng **một lựa chọn của người dùng không cho phép phá bỏ policy bảo vệ bắt buộc**. Với dữ liệu cũ, cần migration và xử lý bản sao, không chỉ sửa default trong code.

## 28. Checklist nghiệm thu privacy by default

Có thể dùng checklist dưới đây cho một buổi design review hoặc release gate:

- [ ] Mỗi tính năng có purpose cụ thể, owner và điều kiện xử lý được xác minh theo bối cảnh.
- [ ] Chỉ thu field cần cho mục đích, thời điểm và độ chi tiết phù hợp.
- [ ] Mặc định không public profile, file hoặc dữ liệu ngoài phạm vi được duyệt.
- [ ] Tách chức năng cốt lõi và hoạt động bổ sung; các lựa chọn hợp lệ được giải thích rõ.
- [ ] Client không được tự hạ classification hoặc mở quyền recipient.
- [ ] API request schema chặn/loại field ngoài scope, không echo giá trị.
- [ ] API response và database query sử dụng projection và record-level authorization.
- [ ] SDK/analytics không tự gửi nội dung form, raw URL, credential hoặc dữ liệu ngoài scope.
- [ ] Log, trace và metric dùng structured allowlist, không raw payload nhạy cảm.
- [ ] Export/DLP kiểm tra purpose, recipient, classification, field/record scope.
- [ ] Retention được gắn theo loại asset và mục đích; không giữ mặc định vô thời hạn.
- [ ] Data map có backup, cache, export, vendor, index và dữ liệu test.
- [ ] Dữ liệu legacy được đánh giá khi chuyển default; không suy diễn NULL là chấp thuận.
- [ ] RAG và AI có quyền trước retrieval, model destination được duyệt và deletion workflow.
- [ ] Quyền bị thu hồi hoặc setting đổi được đồng bộ đến backend và downstream.
- [ ] Rollback, restore, SDK upgrade và policy cache có regression test.
- [ ] Có audit metadata cho quyết định và thay đổi, không sao chép dữ liệu nhạy cảm vào audit.
- [ ] Kiểm thử tại điểm nhận thật chứng minh trạng thái không tùy chỉnh vẫn bảo vệ dữ liệu.
- [ ] Những ngoại lệ và khoảng trống bằng chứng được ghi rõ, có owner và mốc theo dõi.

**Ghi nhớ:** *Privacy by default* yêu cầu **trạng thái ban đầu đã hạn chế dữ liệu, xử lý, thời gian lưu và khả năng truy cập ở mức cần thiết cho mục đích cụ thể**. Không nên buộc người dùng tự sửa các thiết lập nguy hiểm để có quyền riêng tư. Một default đáng tin phải được triển khai và kiểm thử **xuyên suốt UI, API, SDK, database, log, analytics, chia sẻ, AI/RAG, retention và bản sao**. Privacy by default không có nghĩa cấm mọi xử lý, mà là **chỉ mở rộng xử lý khi có nhu cầu, thẩm quyền và điều kiện phù hợp**, đồng thời duy trì khả năng kiểm chứng trong toàn bộ vòng đời.
