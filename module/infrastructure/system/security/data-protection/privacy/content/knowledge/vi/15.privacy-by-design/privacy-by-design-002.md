# Privacy by Default là gì

> **Chương:** Privacy by Design  
> **Phạm vi bài học:** Hiểu nguyên tắc mặc định bảo vệ quyền riêng tư và cách chuyển thành thiết kế sản phẩm, quy trình nghiệp vụ, cấu hình hệ thống và kiểm soát dữ liệu xuyên suốt vòng đời: xác định mục đích, giảm thu thập, xử lý, hiển thị, chia sẻ, lưu giữ, xóa, quyền của chủ thể và đánh giá tác động.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa **Privacy by Default** và phân biệt với **Privacy by Design**, bảo mật mặc định, cơ chế đồng ý và lựa chọn của người dùng.
2. Giải thích vì sao **người dùng không thao tác gì** thì hệ thống vẫn phải giữ phạm vi xử lý dữ liệu ở mức cần thiết và phù hợp.
3. Thiết kế giá trị mặc định cho **thu thập, xử lý, sử dụng, hiển thị, quyền truy cập, chia sẻ, thời hạn lưu và công nghệ theo dõi** theo từng mục đích.
4. Áp dụng chính sách **data minimization, purpose limitation, least privilege, private visibility và retention-by-default** trong API và ứng dụng Java/Spring Boot.
5. Thiết kế onboarding, privacy settings, cookie/SDK, thông báo nhiều lớp và consent flow tránh mặc định bật hoặc tạo lựa chọn hình thức.
6. Kiểm tra các **default nguy hiểm**: tự động đưa dữ liệu vào analytics, xuất entity đầy đủ, cấu hình public, giữ vô thời hạn, phân quyền quá rộng hoặc tự bật tính năng mới sau deploy.
7. Tổ chức release gate, audit evidence, kiểm thử và PIA/DPIA để bảo đảm mặc định riêng tư **thật sự được thực thi**, không chỉ tồn tại trên giao diện.

## 1. Ý tưởng cốt lõi: quyền riêng tư không đòi người dùng phải tự sửa cấu hình

Giả sử người dùng lần đầu mở một ứng dụng đăng ký sự kiện. Trước khi họ thay đổi cài đặt nào, ứng dụng có thể chọn một trong hai cách vận hành:

**Thiết kế A — phải tự bảo vệ mình:**

- Tự động đăng ký nhận quảng cáo qua email.
- Tự bật SDK theo dõi hành vi cho mục đích tùy chọn.
- Hiển thị hồ sơ đăng ký cho người khác theo mặc định.
- Ghi lại mọi trường dữ liệu gửi đến API dù màn hình không cần.
- Lưu bản ghi và log “cho đến khi có người yêu cầu xóa”.
- Yêu cầu người dùng đi qua nhiều màn hình để tắt từng chức năng.

**Thiết kế B — riêng tư ngay từ đầu:**

- Chỉ yêu cầu thông tin cần cho việc đăng ký và gửi vé.
- Tính năng tiếp thị hoặc theo dõi tùy chọn **chưa được bật** trước khi đủ điều kiện xử lý.
- Thông tin đăng ký mặc định chỉ hiện cho người có quyền.
- Response và log chỉ chứa những trường cần thiết.
- Mỗi nhóm dữ liệu có chính sách lưu giữ và xử lý cuối vòng đời được xác định.
- Các lựa chọn bổ sung được giải thích rõ ràng và có thể thay đổi theo điều kiện áp dụng.

Cách B thể hiện **Privacy by Default**: khi người dùng chưa làm gì để mở rộng việc xử lý, hệ thống tự vận hành với mức thu thập, sử dụng, chia sẻ, hiển thị, truy cập và thời gian lưu dữ liệu cá nhân **giới hạn ở mức cần cho mục đích đã được xác định và có điều kiện xử lý phù hợp**.

**Định nghĩa ngắn gọn:** *Privacy by Default là nguyên tắc thiết kế để cấu hình mặc định của sản phẩm và hệ thống bảo vệ quyền riêng tư, không buộc cá nhân phải chủ động tắt các luồng xử lý không cần thiết.*

Điều này không có nghĩa “mọi việc xử lý đều phải tắt”. Nếu người dùng yêu cầu mua vé, việc dùng email để giao vé có thể là cần thiết theo căn cứ được đánh giá. Privacy by Default yêu cầu **không tự động mở rộng sang mục đích khác** khi điều đó không cần hoặc chưa đáp ứng điều kiện.

## 2. Phân biệt Privacy by Design và Privacy by Default

| Tiêu chí | Privacy by Design | Privacy by Default |
| --- | --- | --- |
| **Trọng tâm** | Tích hợp quyền riêng tư từ lúc xác định yêu cầu, thiết kế kiến trúc, triển khai, vận hành đến ngừng hệ thống | Các cấu hình và hành vi **ban đầu** giới hạn xử lý dữ liệu cá nhân ở mức phù hợp |
| **Câu hỏi chính** | Sản phẩm được xây như thế nào để bảo vệ dữ liệu trong toàn bộ vòng đời? | Khi người dùng không tùy chỉnh gì, hệ thống làm gì với dữ liệu? |
| **Phạm vi** | Thiết kế dữ liệu, API, security, quyền, lưu giữ, quy trình, bên nhận, kiểm thử và quản trị | Mặc định thu ít, quyền truy cập hạn chế, chia sẻ phù hợp, không bật mục đích tùy chọn, retention có giới hạn |
| **Ví dụ** | Xây data catalog, workflow quyền xóa, threat/privacy modeling, DPIA | Hồ sơ mặc định riêng tư, newsletter không chọn sẵn, API chỉ trả DTO tối thiểu |
| **Quan hệ** | Nguyên tắc rộng | Một biểu hiện quan trọng của nguyên tắc rộng |

**Privacy by Design** hỏi hệ thống được **thiết kế ra sao**, còn **Privacy by Default** hỏi trạng thái **vận hành ngay từ lần đầu** đã bảo vệ riêng tư hay chưa. Một hệ thống có privacy center đẹp nhưng mặc định thu mọi dữ liệu hoặc chia sẻ công khai vẫn chưa thực hiện tốt Privacy by Default.

### 2.1. Góc nhìn pháp lý cần phân biệt

Trong GDPR của Liên minh châu Âu, Điều 25 đề cập **data protection by design and by default**; Điều 25(2) nhấn mạnh áp dụng biện pháp để theo mặc định chỉ xử lý dữ liệu cá nhân cần thiết cho từng mục đích cụ thể, xét đến số lượng dữ liệu, phạm vi xử lý, thời gian lưu giữ và khả năng tiếp cận. Đây là **ví dụ khung pháp lý** giúp hiểu nguyên tắc, **không phải khẳng định GDPR mặc nhiên áp dụng cho mọi dự án tại Việt Nam**.

Các hệ thống thực tế phải xác định pháp luật áp dụng theo **quốc gia, thời điểm, ngành, vai trò bên xử lý, nhóm dữ liệu và hoạt động cụ thể**. Một số công nghệ hoặc mục đích có quy tắc riêng về đồng ý, dữ liệu trẻ em, cookie, dữ liệu nhạy cảm hoặc chuyển dữ liệu; cần đánh giá với Legal/Privacy khi áp dụng.

### 2.2. Mặc định riêng tư không chỉ là “private profile”

Một hồ sơ có trạng thái `PRIVATE` trên giao diện nhưng backend lại gửi toàn bộ dữ liệu cho hàng chục đối tác là chưa đủ. Ngược lại, API không có trường công khai nhưng lưu mọi ảnh giấy tờ vô thời hạn cũng chưa phù hợp.

Privacy by Default phải đi qua **dữ liệu từ đầu đến cuối**, không chỉ màu sắc nút hoặc ô kiểm trong UI.

## 3. Bốn chiều quan trọng của mặc định bảo vệ dữ liệu

Có thể tiếp cận theo bốn trục hữu ích:

| Trục | Câu hỏi khi người dùng không cấu hình gì | Ví dụ default phù hợp |
| --- | --- | --- |
| **Số lượng dữ liệu (amount)** | Hệ thống thu, tạo hoặc trả bao nhiêu trường? | Chỉ email để gửi vé khi không cần số điện thoại |
| **Phạm vi xử lý (extent)** | Dữ liệu được dùng cho những thao tác/mục đích nào? | Dữ liệu giao dịch không mặc định chuyển sang tiếp thị |
| **Thời gian lưu (storage period)** | Giữ trong bao lâu và khi nào dọn? | Có retention/disposition theo dữ liệu và mục đích, không để vô hạn theo thói quen |
| **Khả năng tiếp cận (accessibility)** | Ai được nhìn, tải, tìm kiếm hoặc chia sẻ dữ liệu? | Chỉ chủ thể và người được phân quyền xem; không công khai hồ sơ mặc định |

Bốn chiều này tương tác với nhau. Giảm trường dữ liệu nhưng xuất chúng công khai cho mọi người vẫn tạo rủi ro. Chỉ cấp quyền cho vài người nhưng giữ bản sao hàng chục năm ngoài mục đích cũng không tương xứng.

### 3.1. Default không được trộn với tính cần thiết

Giả sử một ứng dụng cần `email` để gửi vé, nhưng có thêm `phone` để gửi SMS tùy chọn.

- `email` có thể là trường cần cho luồng đăng ký nếu mục đích, căn cứ và điều kiện đã được xác minh.
- `phone` không cần được thu trong biểu mẫu cơ bản nếu người dùng chưa bật SMS và nghiệp vụ không có yêu cầu khác.
- `newsletterOptIn` chưa có lựa chọn hợp lệ không thể được diễn giải là `true` nếu hoạt động này thực sự dựa vào đồng ý.

Đây là quyết định **theo mục đích**, không phải công thức “mọi trường luôn optional”.

## 4. Quy trình ra quyết định: cần cho nhiệm vụ chính hay thuộc xử lý bổ sung?

Trước khi thiết kế setting, nhóm sản phẩm nên lập bản đồ các hoạt động xử lý.

```mermaid
flowchart TD
    START[Đề xuất trường dữ liệu hoặc luồng xử lý] --> PURPOSE[Viết mục đích cụ thể]
    PURPOSE --> BASIS[Đánh giá căn cứ và điều kiện áp dụng]
    BASIS --> NEC{Thực sự cần để thực hiện mục đích đã xác định?}
    NEC -->|Không| REMOVE[Không thu / không bật / loại khỏi luồng]
    NEC -->|Có| LESS{Có phương án ít dữ liệu hay ít xâm lấn hơn?}
    LESS -->|Có| REDUCE[Giảm trường, độ chính xác, thời hạn hoặc bên nhận]
    LESS -->|Không| ACCESS[Giới hạn người truy cập và khả năng công khai]
    REDUCE --> ACCESS
    ACCESS --> CHOICE{Có lựa chọn/đồng ý cần được thu?}
    CHOICE -->|Có| GATE[Chỉ mở xử lý sau khi điều kiện được đáp ứng]
    CHOICE -->|Không| PROCESS[Chỉ xử lý trong phạm vi đã duyệt]
    GATE --> PROCESS
    PROCESS --> RETAIN[Áp dụng hạn lưu và workflow quyền]
    RETAIN --> TEST[Kiểm thử trạng thái mặc định và giám sát]
```

Đây là **mô hình thiết kế**, không phải máy kết luận pháp lý. Nhánh “không yêu cầu đồng ý” không có nghĩa không cần minh bạch, bảo mật hoặc đáp ứng quyền. Bất cứ hoạt động nào cũng phải được đánh giá cơ sở và điều kiện của nó theo luật áp dụng.

### 4.1. Quy tắc ba bước trước khi cho phép một default

1. **Biện minh:** Hoạt động này có mục đích, cơ sở và nhu cầu cần thiết cụ thể không?
2. **Giới hạn:** Nếu không bỏ được, có thể giảm trường, tần suất, phạm vi, người nhận hoặc thời hạn không?
3. **Thực thi:** Nếu người dùng chưa lựa chọn hoặc hệ thống mất cấu hình, có cơ chế phía server ngăn mở rộng xử lý không hợp lệ không?

Một toggle được hiển thị ở trạng thái tắt nhưng script bên dưới vẫn chạy thì **chưa thực thi default**.

## 5. Ma trận thiết kế cho ứng dụng đăng ký sự kiện

Giả sử người dùng đăng ký hội thảo. Mục đích chính là ghi nhận đăng ký và gửi vé. Có những chức năng phụ: nhận tin nhắn nhắc lịch, bản tin, chia sẻ danh sách người tham dự và phân tích hành vi tùy chọn.

| Dữ liệu hoặc tính năng | Giá trị/hành vi mặc định nên xem xét | Khi nào mở rộng được? |
| --- | --- | --- |
| Email phục vụ gửi vé | Chỉ thu và dùng cho nhiệm vụ gửi vé trong phạm vi hợp lệ | Khi có căn cứ, mục đích và thông tin minh bạch |
| Số điện thoại cho SMS | Không yêu cầu nếu không cần cho chức năng chính | Khi người dùng chủ động bật chức năng và điều kiện xử lý được đáp ứng |
| Bản tin quảng bá | Không tự đánh dấu đăng ký nhận | Sau lựa chọn hợp lệ nếu hoạt động dựa vào đồng ý |
| Hồ sơ người tham dự | Không hiển thị công khai mặc định | Khi có mục đích, căn cứ và lựa chọn/thẩm quyền phù hợp |
| SDK quảng cáo | Không tự truyền dữ liệu trước khi đủ điều kiện xử lý | Khi cơ chế quản lý lựa chọn/điều kiện hoạt động được đáp ứng |
| API danh sách người tham dự | Chỉ trả trường tối thiểu và đối tượng được phép xem | Khi người gọi có quyền theo mục đích và tài nguyên |
| Địa chỉ giao hàng bản cứng | Không thu nếu vé điện tử là đủ | Khi chọn dịch vụ chuyển phát cần địa chỉ |
| Thống kê lượt đăng ký | Ưu tiên số lượng tổng hợp khi đủ dùng | Không tự cần tên, email từng người |
| Log lỗi | Chỉ ghi mã sự kiện, trạng thái và metadata phù hợp | Không log nguyên email/token/form chỉ vì dễ debug |
| Tệp nháp chưa gửi | Có chính sách hủy/giới hạn lưu | Không giữ vĩnh viễn do thiếu job dọn |
| Bên nhận gửi vé | Chỉ chuyển trường cần cho nhiệm vụ đã duyệt | Không được mặc định dùng danh sách cho tiếp thị riêng |

**Không có một ma trận mặc định áp dụng cho mọi ngành.** Ví dụ một hoạt động xác minh định danh có thể thực sự cần giấy tờ theo yêu cầu pháp luật; điều cần kiểm tra là *tại sao, trong bước nào, trường nào, được ai xem và lưu bao lâu*, chứ không tùy tiện bỏ dữ liệu làm nghiệp vụ không thể hoàn thành.

## 6. Giao diện: người dùng không phải “đi săn” cài đặt riêng tư

### 6.1. Trạng thái đầu tiên của biểu mẫu

Ví dụ HTML minh họa:

```html
<form method="post" action="/events/register">
  <label for="email">Email nhận vé</label>
  <input id="email" name="email" type="email"
         autocomplete="email" required>

  <p>
    Email dùng để gửi vé và thông tin liên quan sự kiện.
    <a href="/privacy/events#registration">Xem cách dữ liệu được dùng</a>
  </p>

  <label for="newsletter">
    <input id="newsletter" name="newsletterOptIn" type="checkbox">
    Tôi muốn nhận bản tin sự kiện khác (tùy chọn).
  </label>

  <button type="submit">Đăng ký</button>
</form>
```

Ô bản tin **không được đánh dấu sẵn**. Tuy nhiên, form này không tự chứng minh mọi điều kiện của sự đồng ý được đáp ứng: phải kiểm tra nội dung giải thích, phạm vi, vai trò người dùng, thời điểm, cách ghi lựa chọn và pháp luật áp dụng.

### 6.2. Dark patterns đối nghịch với Privacy by Default

| Mẫu thiết kế cần tránh | Tác hại | Hướng sửa |
| --- | --- | --- |
| Checkbox tiếp thị được chọn sẵn | Hệ thống suy đồng ý từ trạng thái ban đầu | Để chưa chọn, ghi hành động xác nhận phù hợp |
| Nút “Chấp thuận tất cả” nổi bật, nút từ chối bị giấu | Người dùng khó duy trì trạng thái riêng tư | Lựa chọn dễ hiểu, không đánh lừa; cách trình bày theo yêu cầu áp dụng |
| Muốn tắt theo dõi phải vào sáu màn hình | Mặc định xử lý quá mức và khó rút lựa chọn | Preference center dễ tìm, cài đặt hiệu lực thực |
| Hồ sơ mới tự công khai | Phát tán thông tin trước khi người dùng biết | Mặc định private khi công khai không cần cho chức năng |
| App xin quyền camera/danh bạ lúc vừa mở | Quyền thiết bị không gắn nhu cầu thực tế | Xin theo ngữ cảnh khi kích hoạt chức năng cần quyền |
| Sau cập nhật app tự bật lại tùy chọn đã tắt | Phớt lờ quyết định cũ | Migration giữ trạng thái đúng và review mục đích mới |
| Tắt toggle nhưng không dừng SDK | Giao diện sai với xử lý thực tế | Gate kỹ thuật trước khi tải/gửi event; kiểm thử network |
| Bắt chấp nhận bản tin để dùng dịch vụ không liên quan | Có nguy cơ thiếu tự nguyện | Tách dịch vụ chính khỏi mục đích tùy chọn |

**“Default tắt” không phải vì mọi hoạt động phải xin đồng ý.** Mặc định phù hợp phụ thuộc hoạt động có cần thiết và có căn cứ độc lập hay không. Các công cụ bảo mật hoặc truyền email giao dịch có thể hoạt động trên căn cứ khác được đánh giá; không biến chúng thành phụ thuộc vào ô bản tin.

### 6.3. Permission của hệ điều hành không thay privacy decision

Android/iOS có hộp thoại xin quyền vị trí, camera hoặc danh bạ. Quyền của OS kiểm soát khả năng truy cập thiết bị, nhưng **không tự giải quyết mục đích, căn cứ xử lý, chia sẻ, lưu và quyền chủ thể**.

Một app có permission vị trí `granted` không có nghĩa được tự bật theo dõi nền, gửi vị trí cho quảng cáo hoặc lưu lịch sử vĩnh viễn. Cần thiết kế *trạng thái tính năng* và *quy tắc xử lý dữ liệu* riêng, có thể thu hẹp hơn permission kỹ thuật.

## 7. Default ở API: không trả dữ liệu không cần

Một API có xác thực vẫn có thể vô tình phát tán trường dư:

```java
// Phản ví dụ: trả entity lưu trữ ra API công khai.
@GetMapping("/registrations/{id}")
public RegistrationEntity getRegistration(@PathVariable UUID id) {
    return repository.findById(id).orElseThrow();
}
```

Nếu `RegistrationEntity` sau này thêm `phone`, `birthDate`, `riskNotes` hoặc `internalFlags`, các getter có thể vô tình được serialize. Giải pháp là **DTO allowlist** được thiết kế riêng theo màn hình/mục đích.

```java
import java.util.UUID;

public record RegistrationSummaryResponse(
    UUID registrationId,
    String eventTitle,
    String registrationStatus
) {}
```

Dù chỉ trả ba trường, API vẫn phải kiểm tra **người gọi có quyền xem đăng ký đó**. Privacy by Default không thay authorization: một response tối thiểu của người khác vẫn là tiết lộ trái phạm vi.

### 7.1. Response riêng cho từng người nhận

| Consumer | Trường thường có thể cần | Trường không nên mặc định trả |
| --- | --- | --- |
| Người đăng ký xem vé | Mã đăng ký, tên sự kiện, trạng thái | Ghi chú nội bộ, IP, các lựa chọn mục đích khác |
| Nhân viên check-in được giao | Mã vé, trạng thái check-in | Lịch sử mua, số điện thoại nếu không cần |
| Đối tác gửi email vé | Email, nội dung gửi, mã vé phù hợp | Lịch sử hành vi, đánh giá rủi ro |
| Báo cáo vận hành | Số đăng ký theo sự kiện/ngày | Email và mã định danh từng người nếu chỉ tổng hợp |
| API khách không đăng nhập | Thông tin sự kiện công khai | Danh sách người tham dự và thông tin liên hệ |

Không sử dụng chung `FullProfileDTO` cho mọi consumer. Mỗi API nên có **schema được review và default không phát sinh trường mới** khi entity thay đổi.

## 8. Default tại database: chỉ truy vấn đúng cột và đúng hàng

Mặc định riêng tư cũng áp dụng cho cách đọc từ kho dữ liệu, không chỉ phần JSON cuối cùng.

Giả sử bảng `registration` lưu email, thông tin vận hành và các lựa chọn tùy chọn. Khi chỉ cần kiểm tra trạng thái, nên ưu tiên projection:

```sql
SELECT registration_id, event_id, registration_status
FROM registration
WHERE registration_id = :registration_id
  AND subject_id = :authenticated_subject_id;
```

Ví dụ này giảm cả **số cột** lẫn **phạm vi bản ghi**. `:authenticated_subject_id` phải đến từ danh tính đã xác thực phía server, không tin ID tùy ý do client nhập. Với ứng dụng nhiều tenant, cần kiểm tra tenant và quan hệ quyền cụ thể.

### 8.1. Không đồng nhất có dữ liệu với được phép xử lý

Một bảng có email, số điện thoại và hành vi sử dụng không có nghĩa mọi service được dùng chúng. Có thể thiết kế data contract/metadata:

```yaml
processing_activity_id: event-ticket-delivery
purpose: deliver_registered_ticket
data_fields:
  - email
  - registration_id
  - event_id
allowed_consumers:
  - ticket-delivery-service
recipient_scope: approved-ticket-provider-only
retention_reference: reviewed-ticket-data-policy
lawful_basis_reference: legal-review-required
approval_status: DRAFT
```

Đây là **ví dụ chưa được phê duyệt**. Metadata hữu ích để quản trị nhưng không tự làm cho hoạt động hợp pháp. Phải có người chịu trách nhiệm xác minh nhu cầu, điều kiện xử lý, nơi nhận, thời hạn và quyền.

### 8.2. Tránh mặc định mở toàn bảng để phân tích

Khi đội sản phẩm chỉ cần đếm vé theo ngày:

```sql
-- Truy vấn tổng hợp minh họa, ví dụ PostgreSQL.
SELECT
    event_id,
    DATE_TRUNC('day', created_at) AS registration_day,
    COUNT(*) AS registration_count
FROM registration
GROUP BY event_id, DATE_TRUNC('day', created_at);
```

Không xuất email và số điện thoại nếu mục đích chỉ là số lượng. **Số liệu tổng hợp không tự động vô danh** trong nhóm quá nhỏ hoặc khi có dữ liệu khác để đối chiếu; cần xem khả năng suy luận/tái nhận diện trước công bố.

## 9. Default trong việc thu thập: không thu cho mục đích “biết đâu cần”

Những lý do thường gặp nhưng chưa đủ:

- “Biết đâu sau này team marketing cần.”
- “Trường này database có sẵn nên thêm luôn vào form.”
- “Càng nhiều dữ liệu thì mô hình dự đoán càng tốt.”
- “Thu GPS cho chắc, dù tính năng chỉ tìm cửa hàng theo quận.”
- “Bắt nhập ngày sinh để kiểm tra khách hàng, nhưng không có yêu cầu tuổi.”
- “Lưu đủ request body để debug tiện hơn.”

Privacy by Default đòi tổ chức trả lời **vì sao trường đó cần bây giờ, với mục đích và độ chi tiết nào**.

### 9.1. Phân loại field theo nhu cầu

| Loại | Ý nghĩa | Hành vi nên cân nhắc |
| --- | --- | --- |
| **Bắt buộc cho mục đích chính** | Không thể thực hiện nhiệm vụ đã chọn khi thiếu | Chỉ thu khi có cơ sở và nhu cầu thực tế; giải thích |
| **Điều kiện** | Chỉ cần khi người dùng bật tính năng liên quan | Chỉ hiển thị và thu khi tính năng được chọn |
| **Tùy chọn** | Dịch vụ vẫn hoạt động nếu không cung cấp | Không buộc nhập; không biến từ chối thành lỗi |
| **Không cần** | Không có mục đích và cơ sở rõ trong luồng hiện tại | Loại khỏi form, DTO, analytics và persistence |

Nếu một thủ tục có yêu cầu pháp lý buộc thu một trường nhất định, nó có thể thuộc nhóm bắt buộc. Nhưng điều đó không kéo theo quyền **dùng trường đó cho mục đích thứ hai** không liên quan.

### 9.2. Thu sau khi phát sinh nhu cầu (progressive collection)

Ví dụ khách tham gia sự kiện nhận vé điện tử. Thay vì hỏi địa chỉ nhà từ đầu, hệ thống chỉ hỏi **địa chỉ giao** nếu người dùng thực sự chọn nhận vé hoặc tài liệu qua chuyển phát. Điều này giảm rủi ro ngay từ nguồn.

**Thu theo nhu cầu không đồng nghĩa liên tục đặt popup.** Giao diện cần đủ thông tin tại thời điểm người dùng có thể quyết định, tránh gây phiền hoặc đánh lừa.

## 10. Consent/choice: trạng thái không xác định không phải đồng ý

Nếu một hoạt động thực sự dựa vào sự đồng ý của chủ thể, trạng thái mặc định **chưa có bằng chứng hợp lệ** không được diễn giải là `GRANTED`.

### 10.1. Phân biệt những trạng thái quan trọng

| State | Ý nghĩa | Hành vi đối với mục đích dựa vào consent |
| --- | --- | --- |
| `NOT_ASKED` | Chưa có lựa chọn/bằng chứng | Không xử lý |
| `PENDING_CONFIRMATION` | Quy trình xác nhận chưa hoàn tất khi cần | Không xử lý |
| `GRANTED` | Có sự đồng ý hợp lệ trong phạm vi còn hiệu lực | Có thể xử lý nếu các điều kiện khác cũng đáp ứng |
| `DENIED` | Chủ thể từ chối | Không xử lý |
| `WITHDRAWN` | Chủ thể đã rút lại | Không tiếp tục xử lý tương lai dựa vào đồng ý đó |
| `EXPIRED`/`INVALIDATED` | Không còn hiệu lực hoặc điều kiện/bằng chứng không hợp lệ | Không xử lý |

`NOT_ASKED` có thể được thể hiện bằng **không có bản ghi**, không cần tạo `DENIED` giả. Trạng thái hết hiệu lực chỉ dùng khi có quy tắc phù hợp; không mặc định mọi sự đồng ý có hạn giống nhau.

### 10.2. Default tắt ở frontend chưa đủ

Một checkbox chưa được chọn là dấu hiệu giao diện, **không phải kiểm soát phía server**. Khi server nhận request thủ công có `newsletterOptIn=true`, cần xác minh nó phản ánh lựa chọn hợp lệ, đúng purpose, phiên bản thông báo, chủ thể và điều kiện áp dụng.

Một hệ thống có thể yêu cầu xác nhận email hai bước cho một mục đích trong một số tình huống, nhưng **double opt-in không phải yêu cầu pháp lý phổ quát cho mọi đồng ý**. Chỉ đặt `GRANTED` khi quy trình được thiết kế đủ điều kiện trong bối cảnh thực tế.

### 10.3. Rút lại là thay đổi hành vi, không chỉ đổi UI

Nếu người dùng rút đồng ý bản tin lúc 10:00, một chiến dịch lên lịch lúc 09:00 không được cứ thế gửi lúc 10:05 dựa trên snapshot cũ. Sender cần kiểm tra trạng thái hiệu lực đủ mới, đồng bộ tới bên nhận và xử lý hàng đợi phù hợp.

**Privacy by Default sau lỗi** là đặc biệt quan trọng: khi preference service mất kết nối, không tự bật mục đích dựa vào consent chỉ vì hệ thống không đọc được lựa chọn.

## 11. Java 17/Spring Boot: DTO đầu vào và default an toàn

Ví dụ sau minh họa một API đăng ký sự kiện: gửi vé theo mục đích chính và **không tự bật bản tin** khi client bỏ qua trường tùy chọn.

### 11.1. Request DTO tách dữ liệu cần và lựa chọn phụ

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public record EventRegistrationRequest(
    @NotBlank String eventId,
    @NotBlank @Email String email,
    Boolean newsletterOptIn
) {}
```

Dùng `Boolean` thay vì `boolean` cho request có thể giúp phân biệt **không gửi trường** với **gửi false**, nhưng điều kiện nghiệp vụ phải được định nghĩa rõ. Trong ví dụ, không có lựa chọn được coi là **chưa cấp đồng ý**, chứ không tự tuyên bố người dùng đã chủ động từ chối.

### 11.2. Service không coi true là đủ bằng chứng

```java
import java.util.UUID;

public record RegistrationResult(
    UUID registrationId,
    String registrationStatus
) {}

public interface ConsentEvidenceService {
    void recordVerifiedGrant(
        UUID subjectId,
        String purposeId,
        String noticePresentationReference
    );
}
```

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EventRegistrationService {
    private final RegistrationRepository registrations;
    private final ConsentEvidenceService consents;
    private final NoticePresentationVerifier noticeVerifier;

    public EventRegistrationService(
            RegistrationRepository registrations,
            ConsentEvidenceService consents,
            NoticePresentationVerifier noticeVerifier) {
        this.registrations = registrations;
        this.consents = consents;
        this.noticeVerifier = noticeVerifier;
    }

    @Transactional
    public RegistrationResult register(
            UUID authenticatedSubjectId,
            EventRegistrationRequest request,
            String serverIssuedNoticePresentationRef) {

        var saved = registrations.create(
                authenticatedSubjectId, request.eventId(), request.email());

        // Chỉ xử lý lựa chọn phụ khi client thực sự chọn true
        // VÀ bằng chứng đã được hệ thống xác minh.
        if (Boolean.TRUE.equals(request.newsletterOptIn())) {
            noticeVerifier.requireValidPresentation(
                authenticatedSubjectId,
                "optional_event_newsletter",
                serverIssuedNoticePresentationRef);

            consents.recordVerifiedGrant(
                authenticatedSubjectId,
                "optional_event_newsletter",
                serverIssuedNoticePresentationRef);
        }

        return new RegistrationResult(saved.id(), "REGISTERED");
    }
}
```

Đây là **mẫu học tập, không phải code production độc lập**. `RegistrationRepository`, `NoticePresentationVerifier` và các kiểu liên quan cần được định nghĩa trong ứng dụng. Việc xác minh tham chiếu hiển thị thông báo cũng chưa tự chứng minh người dùng **tự nguyện, được thông tin, thao tác chủ động** hoặc đáp ứng mọi điều kiện pháp lý. Cần kiểm tra các yêu cầu đó theo cơ chế thu đồng ý thực tế; không thể biến một trường `true` do client tự khai thành bằng chứng chắc chắn.

Ngoài ra:

- `authenticatedSubjectId` phải từ danh tính được xác thực hoặc cơ chế xác minh phù hợp; không tin vào ID người gửi tùy ý.
- Nếu request không có `newsletterOptIn`, **không tạo event `GRANTED`** và không thêm email vào danh sách bản tin.
- Phải xử lý lỗi và rollback để không có trạng thái đăng ký/đồng ý bất nhất; với hệ thống khác database, cân nhắc transactional outbox và idempotency.
- Dữ liệu phục vụ **gửi vé** phải được đánh giá căn cứ riêng; không phụ thuộc vào lựa chọn nhận bản tin.
- Với người dùng không có tài khoản, cần thiết kế chủ thể/định danh theo ngữ cảnh phù hợp mà không tạo hồ sơ nhận diện quá mức.

### 11.3. Default không được bật lại từ một giá trị database thiếu

Một hàm kiểm tra consent nên **fail closed** cho hoạt động yêu cầu consent:

```java
import java.util.UUID;

public final class NewsletterGate {
    private final ConsentQuery consentQuery;

    public NewsletterGate(ConsentQuery consentQuery) {
        this.consentQuery = consentQuery;
    }

    public boolean canSend(UUID subjectId) {
        return consentQuery.findCurrent(
                    subjectId, "optional_event_newsletter")
            .filter(c -> c.isValidGrantedForCurrentPurpose())
            .isPresent();
    }
}
```

`ConsentQuery` và kiểu record là giả định. Kiểm tra thực tế còn cần scope, phiên bản, thời hạn, quyền, độ mới của trạng thái và việc rút lại. Khi nguồn trạng thái không truy cập được, không nên tự lấy `true` để bảo đảm “chiến dịch không bị gián đoạn”.

## 12. Setting và cấu hình: khai báo default có kiểm soát

Một ứng dụng có thể có bảng privacy settings:

```yaml
privacy_settings_schema_version: 1
defaults:
  public_profile_visibility: private
  optional_newsletter: not_granted
  optional_analytics: disabled_until_allowed
  optional_ad_tracking: disabled_until_allowed
  location_background_collection: disabled
  user_directory_listing: disabled
  export_personal_data_public_link: disabled
  debug_log_full_body: disabled
  cache_sensitive_response: no_store
retention:
  registration_drafts: reviewed_draft_lifecycle
  ticket_records: reviewed_ticket_retention
  security_logs: reviewed_security_log_retention
```

Đây là ví dụ thiết kế, **không phải file cấu hình framework có sẵn**; các ID `reviewed_...` phải được ánh xạ tới chính sách thật. Một giá trị `no_store` chỉ có hiệu lực nếu HTTP response/cache được cấu hình và kiểm thử tương ứng.

### 12.1. Mặc định cấu hình không phải sự đồng ý pháp lý

Khi tài khoản được tạo, `optional_newsletter: not_granted` thể hiện **chưa đủ căn cứ để bật luồng dựa vào consent**; nó không nhất thiết là người dùng đã chủ động từ chối. Nếu người dùng có lựa chọn từ chối thật, nên giữ sự kiện `DENIED` khác với chưa lựa chọn khi điều đó cần cho hệ thống.

Với hoạt động có căn cứ xử lý độc lập, không nên gán bừa `consent=true` để vượt qua gate; các hoạt động đó cần cơ chế kiểm soát mục đích và quyền riêng.

### 12.2. Thay đổi cấu hình qua phiên bản

Nếu bản phát hành mới thêm tính năng `publicProfile`:

- Người dùng cũ **không tự chuyển sang public**.
- Người dùng mới mặc định private trừ khi công khai là thành phần cần, có cơ sở và phạm vi phù hợp của chức năng đã chọn.
- Migration phải giữ lựa chọn được ghi nhận hợp lệ và không đoán từ `NULL`.
- Bất kỳ luồng dữ liệu mới nào cũng phải qua review trước khi bật.
- Không dùng `featureFlag=true` toàn hệ thống để kích hoạt SDK theo dõi cho những người chưa đủ điều kiện.

## 13. Least privilege: mặc định không được ai cũng xem

Privacy by Default yêu cầu xét **khả năng tiếp cận dữ liệu**, không chỉ tài khoản người dùng có bật chế độ private không.

### 13.1. Quyền theo vai trò, đối tượng và mục đích

Một mô hình có thể cần:

- Người dùng chỉ đọc hồ sơ của chính họ.
- Nhân viên hỗ trợ chỉ đọc các ticket được phân công.
- Đơn vị vận chuyển chỉ xem dữ liệu của những đơn đang được phân công và trường cần giao hàng.
- Nhóm vận hành chỉ xem chỉ số tổng hợp, không mặc định xem đầy đủ PII.
- Người quản trị hạ tầng không tự có quyền đọc dữ liệu nội dung nếu nhiệm vụ không yêu cầu.
- API key của tích hợp mới chỉ được cấp những scope tối thiểu.

| Vai trò | Default truy cập | Điều kiện mở rộng |
| --- | --- | --- |
| Khách chưa đăng nhập | Chỉ nội dung công khai thực sự được duyệt | Xác thực và quyền riêng khi cần |
| Chủ thể đã đăng nhập | Dữ liệu tài khoản của mình theo mục đích | Không cho đọc hồ sơ người khác |
| Nhân viên hỗ trợ | Không có quyền toàn bộ hồ sơ | Được phân công ticket, truy cập đúng trường |
| Đơn vị giao nhận | Không có quyền toàn bộ đơn | Được giao đơn đang xử lý và chỉ trường cần |
| Chuyên viên phân tích | Chỉ thống kê theo phạm vi đã duyệt | Truy cập chi tiết cần đánh giá mục đích và quyền |
| Tích hợp mới | Scope rỗng hoặc tối thiểu cần thiết để đăng ký | Chỉ cấp sau review và phê duyệt |

**Role-based access control không đủ nếu quyền còn phụ thuộc đơn hàng, tenant, mục đích hoặc trường dữ liệu.** Cần kiểm soát theo đối tượng (BOLA/IDOR), có thể theo thuộc tính (ABAC) và theo điều kiện thời gian.

### 13.2. Không đặt “public” để sửa lỗi quyền

Một lỗi phát sinh do service nội bộ bị `403` không nên được sửa bằng cách đặt bucket dữ liệu cá nhân thành `public-read` hoặc cấp quyền xem mọi hồ sơ cho service account. Phải xác định quyền thực sự cần và cấp đúng scope.

Cấu hình IAM, storage, database hoặc search index nên có cơ chế **deny by default** cho các luồng không được cấp. Nhưng đây là **lớp bảo mật**; vẫn cần xét liệu dữ liệu được thu và sử dụng có cần thiết về quyền riêng tư hay không.

## 14. Data sharing: không tự phát tán đến tất cả bên nhận

Privacy by Default không đồng nghĩa ngăn mọi chia sẻ. Một đơn hàng có thể cần chuyển địa chỉ đến nhà vận chuyển được phân công. Điều quan trọng là **không mở rộng đối tượng và trường dữ liệu chỉ vì thuận tiện**.

### 14.1. Mô hình luồng được giới hạn từ đầu

```mermaid
flowchart TD
    USER[Người dùng] --> UI[Form chỉ có dữ liệu cần]
    UI --> API[API validate + kiểm tra purpose]
    API --> DB[(Lưu theo retention policy)]
    API --> DTO[Response DTO tối thiểu]
    DTO --> USER
    API --> DELIVERY{Có nhiệm vụ chia sẻ được duyệt?}
    DELIVERY -->|Có| ALLOW[Giới hạn recipient/field/scope]
    DELIVERY -->|Không| BLOCK[Không truyền dữ liệu]
    ALLOW --> PARTNER[Bên nhận đúng chức năng]
    API --> OPTIONAL{Có hoạt động tùy chọn cần consent?}
    OPTIONAL -->|Đủ điều kiện| EXTRA[Luồng tùy chọn theo scope]
    OPTIONAL -->|Chưa đủ| OFF[Không bật SDK / gửi event]
    DB --> RETENTION[Disposition theo lịch]
```

Khi thêm nhà cung cấp hoặc mục đích mới, phải đánh giá **vai trò bên nhận, căn cứ, điều kiện thông báo, quyền chủ thể, vùng xử lý, retention và onward transfer**. Không coi việc API trả `200 OK` là bằng chứng đã chia sẻ phù hợp.

### 14.2. Thiết kế cho nhà cung cấp

Một data contract nên xác định:

- Người/bên nhận, mục đích cụ thể và vai trò.
- Trường được gửi, điều kiện phân quyền, giới hạn truy vấn hàng loạt.
- Quyền dùng tiếp, việc chuyển cho nhà thầu phụ và phạm vi được duyệt.
- Bên chịu trách nhiệm xóa/trả dữ liệu khi hoàn tất.
- Cơ chế yêu cầu quyền, sự cố, audit và review.
- Thông báo quyền riêng tư liên quan, nếu có.

**Không dùng “bên nhận đáng tin cậy” làm thay cho giới hạn kỹ thuật và hợp đồng.**

## 15. Retention by Default: dữ liệu có một kết thúc được thiết kế

Một anti-pattern phổ biến là `retention = FOREVER` chỉ vì chưa có ai quyết định thời hạn. Privacy by Default yêu cầu tổ chức **xác định lịch lưu phù hợp theo mục đích và nghĩa vụ**, thay vì giữ mọi bản ghi mãi.

### 15.1. Định nghĩa retention theo tập dữ liệu

| Nhóm dữ liệu | Mục đích | Mặc định hợp lý cần thiết kế |
| --- | --- | --- |
| Hồ sơ nháp chưa gửi | Hỗ trợ người dùng hoàn tất form | Hạn và cơ chế xóa riêng khi không còn cần |
| Vé/sự kiện đã đăng ký | Thực hiện đăng ký và nghĩa vụ liên quan | Chính sách theo nhiệm vụ/điều kiện đã xác minh |
| Danh sách bản tin | Gửi nội dung khi còn điều kiện hợp lệ | Ngừng khi rút lựa chọn và xử lý dữ liệu theo quyền/nghĩa vụ |
| Log hệ thống | Vận hành, bảo mật và điều tra | Trường tối thiểu, quyền xem giới hạn và lịch xóa |
| Dữ liệu analytics | Đo hiệu quả chức năng | Ưu tiên tổng hợp, giảm ID và hạn lưu |
| Hồ sơ có nghĩa vụ lưu pháp lý | Lưu chứng từ theo quy định đã xác minh | Chỉ giữ trường/tập chứng từ cần cho thời hạn áp dụng |
| Dữ liệu dưới legal hold | Bảo toàn chứng cứ vụ việc cụ thể | Khoanh vùng, hạn chế truy cập, rà soát và giải phóng hold |
| Backup | Phục hồi hệ thống | Vòng đời riêng, tránh phục hồi rồi dùng lại dữ liệu đã xóa hợp lệ |

Không có một thời hạn ngày/tháng chung cho tất cả các trường. **Không tự bịa số ngày** hoặc tuyên bố luật bắt buộc giữ một khoảng cụ thể khi chưa xác minh.

### 15.2. Default khi restore backup

Nếu người dùng đã được xóa dữ liệu hợp lệ mà hệ thống phục hồi backup cũ, cần cơ chế **tái áp dụng quyết định xóa/hạn chế và lựa chọn đã rút** trước khi cho dữ liệu quay lại luồng xử lý.

Không được coi backup là kho dữ liệu “ngoài phạm vi quyền” chỉ vì khó xóa từng bản ghi. Cần xem điều kiện áp dụng, vòng đời bản sao, hạn chế truy cập và phương án phục hồi an toàn.

## 16. Default logging, telemetry và caching

Một API đã trả response tối thiểu vẫn có thể làm lộ dữ liệu ở **log, tracing, APM, crash report, cache hoặc analytics SDK**.

### 16.1. Log tối thiểu

```java
// Không nên: vô tình ghi nguyên body chứa email, phone, token.
log.info("registration request={}", request);

// Nên cân nhắc log kết quả và metadata đã được duyệt:
log.info("registration outcome={} requestId={}",
         "SUCCESS", safeRequestReference);
```

`safeRequestReference` là mã tương quan minh họa; nó vẫn có thể liên kết về cá nhân nên cần quyền truy cập và retention. **Không log toàn bộ DTO** chỉ vì debugger thuận tiện. Với điều tra sự cố cần dữ liệu bổ sung, thiết kế cơ chế kích hoạt tạm thời có giới hạn, phê duyệt, kiểm soát quyền và tự kết thúc, không để full-body logging bật mặc định.

### 16.2. HTTP cache

Response có dữ liệu nhạy cảm có thể cần:

```http
Cache-Control: no-store
```

Việc chọn chỉ thị phụ thuộc dữ liệu và mục đích. `private` và `no-store` không đồng nghĩa; phải kiểm tra behavior của browser, CDN, proxy và client. Chỉ thị cache **không khiến bên nhận đã tải dữ liệu không thể sao chép**.

### 16.3. Telemetry và SDK

Trong những hoạt động analytics/advertising cần đồng ý hoặc điều kiện riêng, SDK phải **không gửi thông tin trước khi điều kiện được đáp ứng**. Chỉ ẩn nút trên UI hoặc gửi flag `consent=false` sau khi SDK đã phát tán dữ liệu là quá muộn.

Kiểm tra network request lúc:
1. Mới mở ứng dụng, chưa lựa chọn.
2. Chủ thể từ chối.
3. Chủ thể cấp lựa chọn hợp lệ.
4. Chủ thể rút lại.
5. Không truy cập được consent service.
6. Nâng cấp ứng dụng hoặc restore cấu hình cũ.

Chức năng telemetry phục vụ bảo mật hoặc vận hành thiết yếu có thể có đánh giá căn cứ riêng, nhưng vẫn phải giới hạn trường và hạn lưu; đừng suy rằng “technical event” luôn vô danh.

## 17. Default khi thiết kế tìm kiếm, export và công khai

Một điểm rủi ro là tính năng cho phép người khác **tìm, tải hoặc xem hàng loạt** thông tin của cá nhân.

- **Search:** không bật autocomplete email hoặc số điện thoại của tất cả khách hàng theo mặc định.
- **User directory:** không tự công khai danh sách tài khoản.
- **Export:** không để chức năng xuất toàn bộ hồ sơ mặc định cho mọi role.
- **Share link:** không tạo link công khai “ai có link cũng xem” nếu không cần.
- **Bulk API:** không tự mở endpoint lấy hàng triệu bản ghi khi chỉ cần tra cứu từng tài nguyên.
- **GraphQL:** không cho phép truy vấn field nhạy cảm chỉ vì có trong schema, phải kiểm tra quyền từng field/tài nguyên.
- **File storage:** không cấu hình public read đối với bản scan giấy tờ hoặc hồ sơ.
- **Access grant:** có scope và thời hạn, có thể thu hồi khi nhiệm vụ kết thúc.

Số lượng bản ghi và phạm vi người nhận cũng là thành phần của Privacy by Default. Một endpoint chỉ xuất đúng bốn trường nhưng trả **toàn bộ khách hàng** cho một người không có quyền vẫn không bảo vệ quyền riêng tư.

## 18. Cấu hình an toàn khi thiếu giá trị hoặc gặp lỗi

Một default tốt phải được xác định trong cả **đường lỗi**, không chỉ luồng lý tưởng.

### 18.1. Các trường hợp NULL và fallback nguy hiểm

```java
// Sai nếu null/no record bị hiểu thành đồng ý.
boolean allowed = storedConsent == null || storedConsent.isGranted();

// Đúng hơn cho hoạt động thực sự dựa trên consent:
boolean allowed = storedConsent != null
        && storedConsent.isValidGrantedForPurpose();
```

Ví dụ thể hiện nguyên tắc: **không có bằng chứng không được suy là được phép**. Đối với những hoạt động có căn cứ khác, không dùng gate đồng ý này như công thức áp dụng tất cả.

### 18.2. Lỗi cấu hình và fail-safe

| Tình huống lỗi | Hành vi cần thiết kế |
| --- | --- |
| Consent service timeout | Không tự bật xử lý tùy chọn cần consent |
| Privacy policy registry không có rule | Không mở luồng mới chưa được duyệt; cảnh báo owner |
| API projection lỗi | Không fallback trả nguyên entity cho “đỡ lỗi” |
| Không tìm thấy thời hạn lưu | Không tự chuyển thành giữ vô hạn; có quy trình review, không xóa bừa khi có nghĩa vụ |
| Quyền theo tài nguyên không xác định | Từ chối truy cập theo chính sách an toàn, không mở toàn bộ |
| Config UI tải không được | Không giả định người dùng đã chọn public/tracking |
| Queue đồng bộ rút consent bị lỗi | Có retry/alert, kiểm tra trước lúc dùng và đối soát |
| Bản dịch privacy notice chưa có | Không dùng bản cũ mô tả sai mục đích để hợp thức hóa luồng mới |

**Fail closed** cần được áp dụng đúng cho hoạt động tương ứng. Nếu toàn bộ dịch vụ y tế thiết yếu bị tắt do một endpoint preference marketing lỗi, đó là **thiết kế phụ thuộc sai**, không phải thành công của Privacy by Default. Cần tách hoạt động bắt buộc có căn cứ riêng khỏi các mục đích tùy chọn.

## 19. Versioning: bản phát hành mới không được tự mở dữ liệu cũ

Một sản phẩm có thể tăng rủi ro khi:

- Thêm field mới vào entity.
- Thêm SDK/nhà cung cấp mới.
- Đổi chế độ hồ sơ từ private sang searchable.
- Mở rộng mục đích của dữ liệu cũ.
- Tăng retention mặc định.
- Cấp quyền cho role mới.
- Thay đổi tên hoặc phạm vi một preference trước đây.
- Khôi phục database/cấu hình trước khi chủ thể rút lại một lựa chọn.

### 19.1. Migration matrix

| Tình huống | Quy tắc kiểm tra |
| --- | --- |
| Tính năng chỉ áp dụng người mới | Không tự mở cho người cũ nếu không có quyết định phù hợp |
| Giá trị cũ `NULL` | Không tự đổi thành `GRANTED` hoặc `PUBLIC` |
| Thêm purpose độc lập | Đánh giá cơ sở mới, thông báo và lựa chọn khi cần |
| Đổi nhà cung cấp trong cùng mục đích | Review vai trò, dữ liệu, địa bàn, hợp đồng, notice và rủi ro |
| Dữ liệu cũ có retention chưa rõ | Data inventory, owner, quyết định giữ/xóa hợp lệ; không mặc định giữ vô hạn |
| Thay cách phân quyền | Kiểm thử quyền theo đối tượng/tenant/field trước phát hành |
| Thay schema response | Exact-field test bảo vệ không xuất dữ liệu mới |
| Thay trạng thái consent | Không dùng migration chép `true` cho toàn bộ user |

Nếu thay đổi là đáng kể, có thể cần **PIA/DPIA, thông báo hoặc lựa chọn mới** theo khung áp dụng. Không dùng câu “người dùng vẫn có thể tắt trong Settings” để thay thế đánh giá cần thiết.

## 20. Kiểm thử Privacy by Default

Kiểm thử cần bắt đầu bằng **một tài khoản mới không chỉnh cài đặt** và xem hệ thống thực sự xử lý gì.

### 20.1. Ma trận kiểm thử chức năng

| Kịch bản | Kỳ vọng |
| --- | --- |
| Tài khoản mới | Chỉ cấu hình/xử lý cần cho chức năng đã chọn; không tự bật mục đích phụ |
| Form đăng ký bỏ qua trường bản tin | Không tạo consent `GRANTED`, không thêm vào danh sách gửi |
| Chọn từ chối và tải lại trang | Luồng tùy chọn vẫn tắt; không có SDK/request trái phạm vi |
| Người dùng rút lại đồng ý | Worker gửi không dùng snapshot cũ; có đồng bộ phù hợp |
| Hồ sơ mới | Không tự xuất hiện công khai nếu công khai không cần cho mục đích |
| API thêm trường vào entity | Response không tự xuất trường mới |
| Truy vấn tài khoản khác | Không nhận PII của người khác, dù biết ID |
| Nhân viên không được phân công | Không đọc được hồ sơ/tài liệu của người ngoài nhiệm vụ |
| SDK/analytics mới | Không chạy với dữ liệu tùy chọn khi chưa đáp ứng điều kiện |
| Consent service bị lỗi | Không tự bật hoạt động cần consent |
| Dữ liệu nháp hết nhu cầu | Workflow retention/disposition hoạt động theo chính sách |
| Khôi phục backup cũ | Không làm sống lại mục đích đã rút hoặc dữ liệu đã xóa hợp lệ |
| Hệ thống nhiều tenant | Không nhìn thấy dữ liệu hoặc settings tenant khác |
| Export và GraphQL | Server giới hạn schema/fields, scope và khối lượng |
| Người dùng yêu cầu xóa | Xử lý đúng mục đích/kho/bên nhận; ngoại lệ được đánh giá, không giữ vô hạn |

### 20.2. Unit test Java: request thiếu lựa chọn không được tự bật

Có thể tách phép diễn giải một flag tùy chọn thành hàm dễ kiểm tra:

```java
public final class OptionalChoice {
    public static boolean explicitlySelected(Boolean value) {
        return Boolean.TRUE.equals(value);
    }

    private OptionalChoice() {}
}
```

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OptionalChoiceTest {
    @Test
    void absentMeansNotSelected() {
        assertFalse(OptionalChoice.explicitlySelected(null));
    }

    @Test
    void falseMeansNotSelected() {
        assertFalse(OptionalChoice.explicitlySelected(false));
    }

    @Test
    void trueRequiresSeparateEvidenceValidation() {
        assertTrue(OptionalChoice.explicitlySelected(true));
    }
}
```

**Giới hạn:** Unit test này chỉ chứng minh `null` và `false` không thành `true`. Nó không đủ để chứng minh consent hợp lệ khi request gửi `true`; vẫn phải kiểm tra bằng chứng, phạm vi, auth, version, notice, rút lại và các điều kiện pháp luật áp dụng.

### 20.3. Kiểm thử chính xác field response

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class RegistrationSummaryResponseTest {
    @Test
    void publicDtoContainsOnlyApprovedFields() throws Exception {
        var response = new RegistrationSummaryResponse(
            UUID.fromString("11111111-1111-4111-8111-111111111111"),
            "Workshop A",
            "CONFIRMED");

        var json = new ObjectMapper()
            .readTree(new ObjectMapper().writeValueAsString(response));

        Set<String> fields = new HashSet<>();
        json.fieldNames().forEachRemaining(fields::add);

        assertEquals(
            Set.of("registrationId", "eventTitle", "registrationStatus"),
            fields);
    }
}
```

Kiểm thử DTO không thay authorization và không chứng minh các field vẫn cần theo mục đích đã duyệt; phải có test tích hợp với **request thật, người gọi, dữ liệu có quan hệ lồng nhau và các endpoint khác**.

### 20.4. Kiểm tra network và hạ tầng

- Trình duyệt vừa tải trang có gửi dữ liệu sang tracker quảng cáo không?
- API gateway có log request/response body chứa token/email không?
- Bucket lưu tài liệu có đang public-read không?
- Search index có công khai dữ liệu người dùng mới không?
- Khi người dùng chưa chọn, mobile SDK có tự gửi `deviceId`/GPS không?
- Database có job dọn phù hợp theo retention đã được duyệt không?
- Feature flag thay đổi có mở luồng cho người không đủ điều kiện không?
- Test restore có tái áp dụng xóa, hạn chế và trạng thái consent mới nhất không?

## 21. Vận hành và trách nhiệm: default không tự bảo vệ mình mãi mãi

Các default có thể bị thay đổi do chiến dịch, tích hợp, migration hoặc áp lực cải thiện KPI. Cần một cơ chế quản trị liên tục.

| Vai trò | Trách nhiệm |
| --- | --- |
| **Product Owner** | Xác định chức năng chính/phụ, mục đích và sự cần thiết của từng trường |
| **Privacy/Legal** | Đánh giá điều kiện pháp lý, quyền, notice, consent và tác động |
| **Security** | Kiểm soát quyền, dữ liệu truyền, bí mật, logging và cấu hình an toàn |
| **Engineering** | Triển khai default trong server, DB, UI, SDK, API, retention và kiểm thử |
| **Data Steward** | Duy trì data inventory, purpose-to-field, bản sao và lineage |
| **SRE/Operations** | Quan sát tính đúng của cấu hình, job xóa, backup/restore, incident |
| **Vendor Management** | Kiểm soát sharing contract, bên nhận, nhà thầu phụ, hạn lưu |
| **QA/Accessibility** | Test user journey, ngôn ngữ, trạng thái mặc định và khả năng sử dụng |
| **Approver được phân quyền** | Phê duyệt ngoại lệ/điều chỉnh và yêu cầu biện pháp bù đắp |

### 21.1. Tiêu chí phát hành tính năng mới

1. Có mô tả **purpose** và **căn cứ/điều kiện xử lý đã review**.
2. Có ma trận trường thu/được tạo, nơi lưu, nơi nhận và mức tối thiểu.
3. Cấu hình tài khoản mới, tài khoản cũ và khi mất kết nối đều được xác định.
4. Có phân quyền theo người và tài nguyên, không chỉ theo role chung.
5. UI giải thích rõ luồng mới, không biến một tùy chọn thành bắt buộc vô lý.
6. Consent/preference mới không mặc định bật khi chưa có lựa chọn hợp lệ.
7. Có retention schedule và quy trình xóa/hạn chế khi hết mục đích.
8. SDK/queue, đối tác, cache, log và backup đã được kiểm tra.
9. Có integration tests cho **không chọn**, **từ chối**, **rút lại**, **feature migration** và quyền.
10. Có quyết định PIA/DPIA khi luật hoặc mức rủi ro đòi hỏi.

Một checklist đã được đánh dấu không tự chứng minh sản phẩm tuân thủ; phải có bằng chứng từ dữ liệu, hệ thống và hành vi thực tế.

## 22. Trường hợp dữ liệu nhạy cảm, trẻ em và nhóm dễ bị tổn thương

Mặc định riêng tư đặc biệt quan trọng khi một người **khó hiểu hoặc khó kiểm soát** tác động của việc xử lý.

Ví dụ:

- Ứng dụng học tập không nên mặc định công khai tên và tiến độ của học sinh cho mọi tài khoản.
- Ứng dụng sức khỏe không nên mặc định chia sẻ kết quả xét nghiệm với cộng đồng hoặc công cụ quảng cáo.
- Ứng dụng định vị không nên mặc định theo dõi vị trí nền khi người dùng chỉ muốn tìm điểm dịch vụ gần nhất.
- Hệ thống hỗ trợ xã hội không nên tự hiển thị danh sách người nhận trợ giúp có thông tin nhạy cảm.
- Hệ thống phân tích rủi ro không nên lấy mọi dữ liệu có thể ghép nối chỉ vì mô hình “có thể cải thiện độ chính xác”.

Có thể có nghĩa vụ xử lý bắt buộc trong y tế, giáo dục hoặc dịch vụ công; vấn đề là **giới hạn và bảo vệ trong phạm vi nhiệm vụ**, không phải tắt dữ liệu thiết yếu tùy ý. Loại dữ liệu đặc biệt có thể cần điều kiện riêng ngoài cơ sở xử lý thông thường theo luật áp dụng.

## 23. Privacy by Default trong PIA/DPIA

Khi thực hiện **Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** theo nghĩa vụ/rủi ro áp dụng, nhóm nên đặt câu hỏi không chỉ “có mã hóa chưa?” mà còn:

1. Người dùng chưa thao tác gì thì **những dữ liệu nào đã được thu và truyền**?
2. Bất kỳ SDK hoặc service nào có truy cập dữ liệu ngoài tính năng chính hay không?
3. Có thể giảm trường, độ chính xác hoặc tần suất mà chức năng vẫn chạy không?
4. Dữ liệu có hiển thị cho người khác theo mặc định không? Ai được phép truy vấn hàng loạt?
5. Những mục đích nào đang được gộp vào một nút chung hoặc một trạng thái `consent` chung?
6. Retention có mốc và quyền được phân biệt theo tập dữ liệu không?
7. Có nhóm dễ bị tổn thương, dữ liệu sức khỏe/sinh trắc, quyết định tự động hoặc theo dõi ở quy mô lớn không?
8. Những bản sao do log, cache, analytics, vendor và backup tạo ra có được kiểm kê?
9. Khi nâng cấp tính năng, trạng thái người dùng cũ có được bảo toàn theo phạm vi phù hợp?
10. Nếu hệ thống lỗi, cấu hình fallback có **mở dữ liệu ngoài ý muốn** không?
11. Tác động còn lại tới cá nhân là gì, có phương án ít xâm lấn hơn không?
12. Ai quyết định và chịu trách nhiệm nếu muốn bật một lựa chọn rộng hơn mặc định?

**PIA/DPIA không chỉ là một file cuối dự án.** Nếu đánh giá phát hiện widget tiện lợi đang tự thu GPS hoặc đăng nhập mặc định công khai, nhóm nên thay đổi thiết kế trước khi đưa dữ liệu vào luồng thực tế.

## 24. Những sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| “Có trang privacy settings là đủ” | Người dùng phải tự bảo vệ, luồng nền vẫn có thể chạy | Default tại server, SDK và backend |
| “Privacy by Default = từ chối mọi xử lý” | Chức năng chính có thể có dữ liệu cần thiết và cơ sở riêng | Phân biệt cần thiết với tùy chọn, giới hạn mục đích |
| Chọn sẵn newsletter rồi cho phép bỏ chọn | Đã mở hoạt động phụ trước lựa chọn hợp lệ | Không mặc định cấp đồng ý |
| Có checkbox tắt nhưng vẫn gửi analytics | UI không phản ánh xử lý | Chặn network/SDK và kiểm thử |
| Cho xem profile công khai ngay khi tạo | Tiết lộ ngoài nhu cầu khi chưa quyết định | Mặc định private nếu công khai không cần |
| API trả entity JPA đầy đủ | Field mới tự lộ trong JSON | DTO/projection allowlist |
| Vai trò nhân viên xem toàn bộ hồ sơ | Truy cập quá mức so với nhiệm vụ | Kiểm soát theo đối tượng/field/purpose |
| Mọi dữ liệu giữ vô hạn cho tiện | Mất kiểm soát lưu giữ | Retention theo mục đích và chứng từ, có disposal |
| Debug log nguyên body | Tạo bản sao PII ở hệ thống quan sát | Log theo trường được phép, hạn lưu và quyền |
| Bucket public-read để tránh 403 | Bỏ kiểm soát truy cập, dễ phát tán | Cấp đúng quyền IAM/scope |
| Tự bật tính năng mới sau migration | Bỏ qua lựa chọn và thông báo cũ | Review, migration tests, giữ trạng thái |
| Default true nếu service timeout | Mở xử lý khi thiếu điều kiện | Fail closed cho hoạt động cần consent |
| Dùng trạng thái consent cho cả dịch vụ thiết yếu | Tạo phụ thuộc gây gián đoạn hoặc kết luận sai căn cứ | Separate purposes/bases/gates |
| Chỉ kiểm thử UI | Backend, API, SDK, log có thể vẫn xử lý | Integration và network tests |
| Gọi pseudonymous ID là anonymous | Có thể vẫn liên kết cá nhân | Đánh giá rủi ro tái nhận diện |
| Dựa vào thông báo để hợp thức hóa thu thừa | Minh bạch không thay tính cần thiết | Loại bỏ/giảm dữ liệu từ đầu |
| Coi mã hóa là đủ | Mã hóa không giảm số người nhận hoặc thời hạn | Kết hợp minimization, access, retention |
| Không rà soát vendor và data sharing | Dữ liệu đi sang bên khác ngoài mặc định UI | Sharing register và contract review |

## 25. Bài tập thực hành

### Bài tập 1 — Thiết kế tài khoản mới

**Bối cảnh:** Một mạng học tập mới tạo hồ sơ với các setting: `publicProfile=true`, `shareLearningProgress=true`, `emailMarketing=true`, `keepDataForever=true`.

**Yêu cầu:** Đề xuất các default khác phù hợp, nêu điều kiện khi một tính năng có thể bật, và phân biệt điều gì là tùy chọn với hoạt động cần cho dịch vụ chính.

*Gợi ý:* Profile riêng tư, tiến độ chỉ cho người có quyền, tiếp thị chưa bật nếu dựa vào consent, retention theo mục đích; chức năng học vẫn phải dùng dữ liệu cần thiết trên cơ sở đã được đánh giá.

### Bài tập 2 — Form thu thừa trường

**Bối cảnh:** Để nhận vé điện tử, biểu mẫu yêu cầu email, số điện thoại, nơi ở, ngày sinh, ảnh giấy tờ và GPS liên tục.

**Yêu cầu:** Phân loại trường cần/điều kiện/tùy chọn/không cần. Nêu những câu hỏi phải xác minh trước khi bỏ hoặc giữ từng trường.

*Gợi ý:* Gửi vé thường cần email hoặc kênh liên hệ phù hợp; những trường còn lại cần lý do nghiệp vụ/luật riêng. Nếu chỉ xác minh tuổi, cân nhắc liệu có cần ngày sinh đầy đủ hay chỉ chứng nhận đạt điều kiện; không mặc định dữ liệu nhạy cảm là cần.

### Bài tập 3 — Mất kết nối preference service

**Bối cảnh:** Worker gửi email tiếp thị đọc consent service bị timeout. Để giữ doanh thu, đội dev định default `allowed=true`.

**Yêu cầu:** Giải thích rủi ro và thiết kế lại luồng xử lý. Làm gì với các thư giao dịch có căn cứ độc lập?

*Gợi ý:* Không suy consent từ timeout; chặn/đợi xử lý tùy chọn, retry và alert; tách thư giao dịch khỏi consent tiếp thị để không gián đoạn sai mục đích.

### Bài tập 4 — API thêm trường mới

**Bối cảnh:** Entity `Customer` được thêm `healthFlag` để hỗ trợ chức năng khác. Một API danh sách khách hàng trả trực tiếp entity và bắt đầu lộ trường mới.

**Yêu cầu:** Nêu lỗi thiết kế, cách sửa và ba kiểm thử ngăn tái diễn.

*Gợi ý:* DTO allowlist, quyền theo tài nguyên/field, test exact JSON field set, integration test với người dùng khác, kiểm tra log/export/GraphQL.

### Bài tập 5 — Thời hạn lưu giữ

**Bối cảnh:** Hệ thống có log đăng nhập, tài khoản, hồ sơ giao dịch, bản nháp và dữ liệu thống kê. Tất cả dùng cùng tùy chọn `retain_forever=true`.

**Yêu cầu:** Lập retention matrix phân biệt mục đích, lý do giữ, người chịu trách nhiệm, thời hạn/tiêu chí và xóa khi nào; lưu ý chứng từ có nghĩa vụ pháp lý.

*Gợi ý:* Không bịa thời hạn luật; mỗi tập dữ liệu có căn cứ và disposal riêng; backup/hold cần chính sách phù hợp và không được giữ dữ liệu không liên quan.

### Bài tập 6 — Mobile SDK thu dữ liệu quá sớm

**Bối cảnh:** Ứng dụng khởi tạo SDK phân tích quảng cáo khi splash screen mở, sau đó mới hiện popup hỏi người dùng có cho theo dõi không.

**Yêu cầu:** Vẽ lại luồng khởi tạo phù hợp và kế hoạch kiểm thử network trong bốn trạng thái: chưa chọn, từ chối, đồng ý hợp lệ và rút lại.

*Gợi ý:* Đánh giá điều kiện áp dụng; với hoạt động đòi lựa chọn, không gửi dữ liệu trước khi đủ điều kiện, xử lý sau khi rút và không tự bật trong bản nâng cấp.

### Bài tập 7 — Đối tác giao nhận cần thêm dữ liệu

**Bối cảnh:** Provider giao hàng muốn nhận toàn bộ hồ sơ khách vì “sau này cần hỗ trợ”. Thực tế họ chỉ cần địa chỉ giao của những đơn được phân công và phương thức liên hệ phù hợp.

**Yêu cầu:** Thiết kế data contract, DTO, phân quyền theo đơn và cách giới hạn lưu giữ/sử dụng tiếp.

*Gợi ý:* Chỉ trường cần, chỉ đơn đúng assignment, recipient đã duyệt, có hạn và hỗ trợ quyền/xóa; thông báo chia sẻ phải khớp thực tế.

### Bài tập 8 — Migration thay đổi default

**Bối cảnh:** Phiên bản mới có tính năng “hiển thị công khai bài học đã hoàn thành”. Chức năng được mặc định bật cho mọi tài khoản cũ với giá trị `NULL`.

**Yêu cầu:** Đề xuất plan thay đổi schema, migration, giao diện và kiểm thử tránh công khai không có phạm vi và điều kiện phù hợp.

*Gợi ý:* Không diễn giải `NULL` là public; phân biệt tài khoản cũ/mới, đánh giá mục đích và lựa chọn, versioned default, test trước/sau deploy và kiểm tra dữ liệu công khai thực tế.

## 26. Checklist kiểm tra Privacy by Default

- [ ] Có mục đích cụ thể và điều kiện xử lý được đánh giá cho từng hoạt động.
- [ ] Chỉ yêu cầu trường thật sự cần; trường điều kiện chỉ xuất hiện khi phát sinh chức năng liên quan.
- [ ] Mục đích tùy chọn không tự bật khi chưa đủ điều kiện hoặc thiếu bằng chứng.
- [ ] Quyết định của chủ thể được tôn trọng trên web, mobile, backend, worker, SDK và bên nhận.
- [ ] Lớp UI giải thích và cơ chế lựa chọn không sử dụng dark patterns.
- [ ] API trả DTO/projection tối thiểu, không trả entity nội bộ trực tiếp.
- [ ] Quyền truy cập theo role **và** tài nguyên/tenant/mục đích/thuộc tính khi cần.
- [ ] Hồ sơ, danh sách, link chia sẻ và storage không tự công khai nếu không cần thiết.
- [ ] Search, bulk export, GraphQL và API đối tác giới hạn field, số bản ghi và người nhận.
- [ ] Retention được quản lý theo mục đích/tập dữ liệu; không mặc định giữ vô thời hạn.
- [ ] Log/trace/cache/analytics không tự sao chép PII ngoài phạm vi.
- [ ] SDK tùy chọn không gửi dữ liệu trước khi các điều kiện tương ứng được đáp ứng.
- [ ] Khi nguồn cấu hình thiếu hoặc lỗi, hệ thống không tự bật mục đích chưa được duyệt.
- [ ] Dịch vụ có căn cứ độc lập không bị buộc phụ thuộc vào consent của hoạt động khác.
- [ ] Có cơ chế rút lại, ngừng xử lý, sửa/xóa và đồng bộ với bên nhận theo quyền áp dụng.
- [ ] Backup/restore không làm sống lại lựa chọn cũ hoặc dữ liệu đã xóa hợp lệ trong hệ thống đang hoạt động.
- [ ] Feature flags, cấu hình mới và migration được review cho tài khoản mới và cũ.
- [ ] Có evidence từ test API, network, permissions, retention, restore và bản đồ dữ liệu thật.
- [ ] Data inventory và sharing register phản ánh hệ thống/đối tác thực tế.
- [ ] Các hoạt động rủi ro cao có PIA/DPIA hoặc đánh giá tương ứng khi cần.
- [ ] Có owner và cơ chế theo dõi default sau phát hành, không chỉ tại lần thiết kế đầu.

## 27. Tổng kết

1. **Privacy by Default bảo vệ quyền riêng tư ngay từ trạng thái ban đầu**, không buộc người dùng tắt những xử lý không cần thiết hoặc không đủ điều kiện.
2. Nguyên tắc tác động ít nhất đến **số lượng dữ liệu, phạm vi xử lý, thời gian lưu giữ và khả năng tiếp cận**.
3. **Privacy by Design là định hướng tổng thể; Privacy by Default là yêu cầu rất cụ thể về cách hệ thống vận hành khi chưa có cấu hình mở rộng hợp lệ.**
4. **Không đồng nghĩa “tất cả đều tắt”**: xử lý thật sự cần cho dịch vụ, có căn cứ và điều kiện phù hợp vẫn có thể được thực hiện. Mục đích phụ không tự hưởng quyền đó.
5. **Default phải được thi hành phía hệ thống**, gồm DTO, authorization, consent gate, SDK, log, sharing, retention, restore và migration.
6. **Mặc định riêng tư phải bền vững qua thay đổi**: thêm trường, nhà cung cấp, tính năng, đối tượng nhận hoặc thời hạn là lý do để rà soát và kiểm thử lại.
7. **Minh bạch và quyền chủ thể đi cùng default**: người dùng cần biết điều gì xảy ra, quản lý lựa chọn và thực hiện quyền theo quy định áp dụng.

> **Câu hỏi code review quan trọng nhất:** “Nếu một người dùng mới không bấm vào bất kỳ cài đặt quyền riêng tư nào, và nếu một dịch vụ phụ gặp lỗi, thì chính xác những dữ liệu nào vẫn được thu, xử lý, gửi đi, hiển thị, lưu giữ và ai có quyền xem — từng hoạt động có thật sự cần thiết, có cơ sở phù hợp và được giới hạn đúng mục đích không?”
