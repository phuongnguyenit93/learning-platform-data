# Bù trừ khi một control bị vượt qua trong Defense in Depth

Trong thiết kế bảo mật, **control (biện pháp kiểm soát)** là cơ chế làm giảm khả năng xảy ra hoặc mức độ ảnh hưởng của một rủi ro: xác thực, phân quyền, kiểm tra đầu vào, giới hạn quyền dịch vụ, cách ly mạng, chính sách dữ liệu, giám sát hoặc cơ chế ứng phó. Không control nào bảo đảm tuyệt đối: lỗi cấu hình, sai sót lập trình, thông tin xác thực bị lộ hoặc thay đổi kiến trúc có thể khiến một lớp phòng vệ mất tác dụng.

**Defense in Depth (phòng vệ chiều sâu)** xây dựng nhiều lớp có vai trò bổ sung để khi **một control bị vượt qua**, hệ thống vẫn có cơ hội **chặn hành động, giới hạn phạm vi thiệt hại, phát hiện bất thường và phục hồi**. Đây là trọng tâm của bài học trong module *Secure Design Principles*: vận dụng **đặc quyền tối thiểu, mặc định an toàn, fail secure**, xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá quyết định kiến trúc **trước triển khai**.

Ví dụ, một lỗi khiến API bỏ qua kiểm tra quyền xem hóa đơn không nên tự động biến thành quyền đọc toàn bộ dữ liệu khách hàng. Một lớp giới hạn truy vấn theo tổ chức, một kiểm soát riêng tại tầng dữ liệu và quyền tài khoản dịch vụ hẹp có thể tiếp tục giảm rủi ro; ghi log và cảnh báo giúp phát hiện lỗi còn sót. Tuy nhiên, các lớp phải được thiết kế với **giả định và giới hạn rõ ràng**: đặt hai điều kiện trong cùng hàm rồi cùng bỏ qua khi hàm lỗi không tạo thành hai lớp độc lập.

## 1. Hiểu đúng cơ chế bù trừ

**Bù trừ** không có nghĩa một lớp khác tự động thay thế hoàn toàn lớp bị phá. Nó có thể là:

| Hình thức | Mục tiêu khi một control thất bại | Ví dụ |
| --- | --- | --- |
| **Ngăn chặn bổ sung (prevent)** | Chặn đường khai thác còn lại | Sau khi bộ lọc API bị bỏ qua, truy vấn vẫn giới hạn theo tenant và DB áp dụng quyền hàng dữ liệu |
| **Giới hạn thiệt hại (contain)** | Thu hẹp tài nguyên hoặc hành động bị ảnh hưởng | Token của worker chỉ có quyền đọc một nguồn dữ liệu, không có quyền sửa/xóa |
| **Phát hiện (detect)** | Nhận ra hoạt động hoặc hậu quả bất thường | Cảnh báo nhiều lần truy cập chéo tenant bị chặn bởi tầng dữ liệu |
| **Ứng phó (respond)** | Cắt đường khai thác và giảm thời gian phơi nhiễm | Thu hồi phiên/token, cô lập thành phần, vô hiệu hóa chức năng bị lỗi |
| **Phục hồi (recover)** | Khôi phục trạng thái tin cậy và hoạt động | Triển khai lại cấu hình đã kiểm chứng, kiểm tra tính toàn vẹn và khôi phục từ bản sao sạch |

**Lớp phát hiện không tương đương lớp ngăn chặn.** Một cảnh báo chỉ có ích nếu có dữ liệu đủ tin cậy, người hoặc tự động hóa xử lý, và thời gian phản ứng phù hợp với tốc độ gây thiệt hại. Nếu hàng nghìn bản ghi đã bị xuất trước khi cảnh báo được xử lý, ghi log không thể được mô tả là đã “ngăn chặn rò rỉ”.

### “Nhiều control” khác với “nhiều control độc lập”

Một hệ thống có thể yêu cầu hai lần gọi cùng thư viện phân quyền. Nếu cả hai đều tin header `X-Role: admin` do client tự khai, một dữ liệu giả mạo có thể vượt qua **cả hai**. Tương tự, hai dịch vụ có thể dùng cùng tài khoản quản trị, cùng cấu hình sai hoặc cùng nguồn thuộc tính lỗi thời. Đây là **lỗi nguyên nhân chung** (*common-mode failure*).

Vì vậy, khi đánh giá phương án, hãy hỏi:

1. Hai control có **khác điểm thực thi** và bảo vệ cùng tài sản nhạy cảm không?
2. Chúng có phụ thuộc **cùng dữ liệu đầu vào, cùng danh tính đặc quyền hoặc cùng cấu hình** dễ sai không?
3. Khi lớp đầu mất hiệu lực, lớp sau có **tự đưa ra hoặc thực thi quyết định** từ nguồn tin cậy không?
4. Nếu lớp sau cũng lỗi, hệ thống có **fail secure** và giữ mức thiệt hại trong giới hạn được xác định không?
5. Bằng chứng nào chứng minh từng lớp vẫn hoạt động khi lớp khác **cố ý bị vô hiệu hóa trong môi trường kiểm thử**?

## 2. Từ mục tiêu bảo mật tới từng lớp bù trừ

Đừng bắt đầu bằng danh sách công cụ cần mua. Hãy xác định **tài sản, tác nhân, hành động nguy hiểm và bất biến cần giữ**, rồi phân bổ kiểm soát ở các ranh giới phù hợp.

Một ví dụ security requirement có thể kiểm chứng:

> “Người dùng tổ chức A không được nhận nội dung hóa đơn của tổ chức B, kể cả khi lớp phân quyền ở API bị bỏ sót hoặc lỗi, trong phạm vi các giả định về danh tính và tầng dữ liệu.”

Để hiện thực yêu cầu đó, có thể tổ chức các lớp:

- **Danh tính và phiên:** kiểm chứng người gọi qua nguồn xác thực đáng tin cậy; từ chối token không hợp lệ.
- **Quyền nghiệp vụ:** kiểm tra hành động `invoice.read` trên hóa đơn cụ thể, bao gồm vai trò, tenant và trạng thái tài nguyên.
- **Giới hạn truy vấn:** mọi truy vấn hóa đơn phải gắn tenant từ ngữ cảnh danh tính được xác minh, tránh `SELECT` bằng ID trần do client đưa vào.
- **Quyền tại tầng dữ liệu:** áp dụng chính sách hàng dữ liệu hoặc phân vùng dữ liệu với danh tính và phạm vi đáng tin; tài khoản ứng dụng không được có quyền quản trị hoặc quyền bypass chính sách ngoài nhu cầu.
- **Giám sát và ứng phó:** ghi sự kiện chặn truy cập trái phạm vi, phát hiện truy cập bất thường, cô lập route hoặc vô hiệu hóa phiên khi có chỉ dấu sự cố.

Các lớp này hỗ trợ nhau nhưng **không tự động độc lập**. Nếu toàn bộ ngữ cảnh tenant từ client được đưa thẳng vào API, repository và chính sách dữ liệu, cùng một giả mạo có thể ảnh hưởng tất cả. Thiết kế phải chứng minh nguồn tenant được xác thực và cơ chế chống giả mạo ở từng ranh giới cần thiết.

## 3. Xác định các đường thất bại trước khi thêm control

Lớp thứ hai nên xử lý **một đường thất bại cụ thể** của lớp thứ nhất; nếu không, số lượng control tăng nhưng độ an toàn thực tế có thể không tăng tương xứng.

| Control chính có thể thất bại | Đường thất bại giả định | Control hỗ trợ và phạm vi bù trừ |
| --- | --- | --- |
| Gateway xác thực | Lỗi cấu hình cho phép một route không kiểm tra token | API nghiệp vụ tiếp tục kiểm chứng phiên/quyền trước khi trả dữ liệu |
| Middleware phân quyền | Lập trình viên bỏ sót một endpoint hoặc dùng sai action | Service kiểm tra quyền tài nguyên; tầng dữ liệu giới hạn theo tenant |
| Kiểm tra đầu vào ở biên | Một trường không được kiểm tra hoặc cách chuẩn hóa dữ liệu khác nhau | Truy vấn tham số hóa và tài khoản DB quyền hẹp hạn chế khả năng khai thác |
| Bộ lọc mạng | Một cổng bị mở nhầm cho nguồn không tin cậy | Xác thực dịch vụ, quyền theo ứng dụng và dữ liệu vẫn bảo vệ tài nguyên |
| Phiên người dùng | Token/phiên bị đánh cắp sau khi đăng nhập | Kiểm tra quyền từng hành động, xác thực tăng cường cho tác vụ rủi ro cao, giới hạn thời hạn và phạm vi token |
| Tài khoản dịch vụ | Một credential bị lộ | Quyền tối thiểu, tách miền dữ liệu, hạn chế thao tác và cơ chế thu hồi nhanh |
| Sao lưu hoặc bản sao dữ liệu | Bản sao được đặt ở vị trí truy cập sai | Chính sách quyền truy cập riêng, cách ly khóa và kiểm soát vòng đời bản sao |

**Cảnh giác với ví dụ bù trừ giả:** mã hóa dữ liệu “at rest” thường không bảo vệ trước việc ứng dụng hợp lệ đọc dữ liệu rồi trả cho người không có quyền: ứng dụng có thể giải mã thông qua đường truy cập bình thường. Tương tự, một WAF không thay thế authorization theo đối tượng; rate limit làm chậm tấn công nhưng không bảo đảm ngăn việc đọc nhầm từng bản ghi.

## 4. Tình huống xuyên suốt: hệ thống hóa đơn nhiều tenant

### 4.1. Mối đe dọa và lỗi ban đầu

Giả sử ứng dụng SaaS có endpoint `GET /invoices/{invoiceId}`. Mỗi tổ chức (tenant) chỉ được đọc hóa đơn của mình theo quyền trên tài nguyên. Một đợt chỉnh sửa khiến route `GET` mới **bỏ sót kiểm tra quyền**; người dùng của tenant A có thể thử thay `invoiceId` sang hóa đơn của tenant B.

Mục tiêu thiết kế: **một lỗi ở lớp phân quyền API không đủ để làm lộ dữ liệu chéo tenant**. Cần chuẩn bị ít nhất một rào cản độc lập bên dưới cùng các biện pháp giảm ảnh hưởng nếu có lỗi tiếp theo.

### 4.2. Kiến trúc nhiều lớp

```mermaid
flowchart TD
    U["Trình duyệt / client<br/>không tin cậy"] --> G["Gateway: phiên hợp lệ,<br/>bảo vệ cổng vào"]
    G --> A["API: quyền nghiệp vụ<br/>theo từng hóa đơn"]
    A --> Q["Repository: truy vấn<br/>ràng buộc tenant"]
    Q --> D["Cơ sở dữ liệu: quyền hẹp<br/>và chính sách hàng dữ liệu"]
    D --> T[("Hóa đơn của tenant được phép")]
    A --> M["Audit / giám sát"]
    D --> M
    M --> R["Cảnh báo / thu hồi / cô lập"]
```

Ví dụ này có hai điểm rất quan trọng:

1. **Nguồn tenant phải đáng tin cậy:** API xác định tenant từ danh tính đã xác minh; tầng dữ liệu phải có cách ràng buộc hoặc kiểm chứng tenant sao cho dữ liệu client không thể tự nâng quyền. Nếu cùng một đoạn mã ứng dụng có thể tự đặt tenant tùy ý mà DB vẫn tin, lớp dữ liệu **không độc lập trước việc ứng dụng bị chiếm quyền hoặc thay đổi ác ý**.
2. **Vai trò DB phải thực sự bị giới hạn:** một thiết kế dựa vào Row-Level Security (RLS) chỉ có tác dụng khi chính sách được áp dụng đối với tài khoản truy cập. Tài khoản có đặc quyền bypass hoặc chủ sở hữu bảng trong cấu hình cho phép bypass có thể làm vô hiệu lớp này; cơ chế phân tách vai trò và việc kiểm thử quyền là bắt buộc.

Trong tình huống route bỏ sót authorization nhưng repository vẫn buộc tenant A, người dùng A không lấy được hóa đơn B. Nếu một lỗi khác bỏ cả điều kiện tenant tại repository, chính sách hàng dữ liệu được cấu hình và ràng buộc danh tính đúng có thể tiếp tục chặn. **Nếu nhiều lớp cùng phụ thuộc một ngữ cảnh tenant có thể bị giả mạo, chúng có thể cùng thất bại:** không được tuyên bố bảo vệ tuyệt đối.

### 4.3. Bảng đánh giá khi từng lớp bị vượt

| Lớp bị mất tác dụng | Lớp còn lại kỳ vọng giảm thiểu | Kết quả cần xác nhận | Rủi ro còn lại |
| --- | --- | --- | --- |
| Client ẩn/khóa nút bị bỏ qua | API kiểm tra quyền thực sự | Gọi trực tiếp API không vượt quyền | API có lỗi logic hoặc thiếu chính sách |
| Gateway bỏ qua xác thực cho một route | API xác minh danh tính và quyền | Request không có phiên đáng tin không được nhận dữ liệu | Cả hai lớp dùng chung cấu hình lỗi |
| API bỏ sót kiểm tra quyền tài nguyên | Truy vấn giới hạn tenant; kiểm soát tầng DB | Không đọc được hóa đơn tổ chức khác | Truy vấn và DB cùng tin tenant giả |
| Repository bỏ sót điều kiện tenant | Chính sách dữ liệu áp dụng tại DB | Truy vấn hàng ngoài tenant trả rỗng/bị chặn | Tài khoản DB có quyền bypass hoặc context bị giả |
| Một token dịch vụ bị lộ | Phạm vi token, quyền DB tối thiểu, phân đoạn tài nguyên | Không đọc/sửa dữ liệu ngoài phạm vi dịch vụ | Dữ liệu nằm trong phạm vi token vẫn có thể bị lộ |
| Phân quyền bị từ chối nhưng log không ghi được | Quyết định deny tại PEP/DB vẫn có hiệu lực | Không cấp quyền vì sự cố audit | Khó phát hiện sự cố; phải có giám sát độc lập |

Đánh giá bảng theo **từng giả định có thể kiểm thử**, không đánh dấu “đã có hai lớp” chỉ vì hai tên dịch vụ khác nhau.

### 4.4. Mẫu xử lý tại tầng ứng dụng

Mã giả sau cho thấy kiểm tra theo tài nguyên và điều kiện giới hạn ở tầng truy vấn. Hai bước bảo vệ có mục đích riêng, dù chưa chứng minh được sự độc lập hoàn toàn khi cùng nằm trong một dịch vụ:

```ts
// Mã giả TypeScript, minh họa ý tưởng, không phải API hoàn chỉnh.
async function getInvoice(request: Request, invoiceId: string) {
  // Không lấy tenantId hoặc vai trò trực tiếp từ request của client.
  const principal = await identities.requireVerifiedPrincipal(request);

  // Lớp giới hạn dữ liệu: truy vấn luôn trong phạm vi tenant đã xác minh.
  const invoice = await invoiceRepository.findWithinTenant({
    invoiceId,
    tenantId: principal.tenantId
  });
  if (!invoice) return response(404, { code: "NOT_FOUND" });

  // Lớp quyền nghiệp vụ: vai trò, chủ sở hữu, trạng thái hóa đơn...
  const decision = await authorizer.canReadInvoice(principal, invoice);
  if (decision !== "PERMIT") {
    return response(404, { code: "NOT_FOUND" });
  }

  return response(200, selectAllowedFields(invoice));
}
```

Nếu một lỗi khiến đoạn `authorizer.canReadInvoice` bị bỏ sót, điều kiện `findWithinTenant` vẫn có thể chặn truy cập chéo tổ chức. Nhưng người có quyền truy cập trong **cùng tenant** vẫn có thể đọc hóa đơn mà họ không được phép đọc theo vai trò: giới hạn tenant **không thay thế** phân quyền theo đối tượng. Và nếu chính mã repository bị sửa để bỏ `tenantId`, cả hai lớp ứng dụng có thể bị mất hiệu lực; cần xem xét thêm một kiểm soát tại tầng dữ liệu với giả định quyền riêng.

Đối với DB RLS, một quyết định triển khai khả thi là cấp ứng dụng một vai trò DB không có quyền quản trị/bypass, dùng chính sách theo tenant và ngữ cảnh tenant có nguồn đáng tin. Trong PostgreSQL chẳng hạn, phải đánh giá kỹ hành vi của chủ sở hữu bảng, quyền `BYPASSRLS`, cách gắn ngữ cảnh vào kết nối và connection pooling. **Đặt một biến tenant do client có thể tự điều khiển rồi dùng biến đó trong RLS không tạo ra lớp bảo vệ độc lập**. Chính sách phải được review bằng cả tình huống hợp lệ và tình huống giả mạo.

### 4.5. Quyết định nào thật sự được bù trừ?

Giả sử ta kiểm thử ba sự cố:

- **Chỉ mất kiểm tra quyền API:** repository và lớp DB còn hoạt động. Hệ thống có thể vẫn chặn được truy cập *chéo tenant*, nhưng chưa chắc chặn được truy cập trái vai trò *trong cùng tenant*. Bất biến nào được giữ cần ghi rõ.
- **Chỉ mất giới hạn truy vấn repository:** API vẫn kiểm tra quyền tài nguyên và lớp DB có thể chặn truy vấn sai tenant. Cần chứng minh không có route khác bỏ qua API authorization.
- **Mất nguồn danh tính đáng tin cậy dùng chung:** tất cả lớp downstream đều có thể nhận cùng một tenant sai. Phải có lớp xác minh danh tính/ủy quyền khác với độ tin cậy độc lập hoặc thừa nhận đây là điểm hỏng chung và giới hạn hậu quả.

Đây là lý do mô hình hóa thất bại phải xét **rủi ro còn lại**, không chỉ đếm số lớp kiểm soát.

## 5. Không nhầm phòng vệ chiều sâu với sự lặp lại hình thức

| Cấu hình | Tại sao chưa đủ | Cách cải thiện |
| --- | --- | --- |
| Frontend ẩn nút Xóa và backend tin cờ `canDelete` từ frontend | Cả hai dựa vào client không tin cậy | Backend tự kiểm tra quyền trên tài nguyên; dữ liệu được bảo vệ theo quyền dịch vụ |
| Gateway và API dùng cùng header role tự khai | Một header giả vượt cả hai | Dùng danh tính được kiểm chứng, kiểm tra ngữ cảnh tại từng điểm cần thiết |
| Hai microservice cùng dùng tài khoản DB toàn quyền | Một credential hoặc cấu hình sai làm mất kiểm soát cả hai | Tài khoản riêng, quyền tối thiểu, phân tách tài nguyên và trách nhiệm |
| WAF và một regex tại API cùng dùng logic lọc chuỗi sai | Cùng bỏ sót một dạng đầu vào | API có kiểm tra kiểu/cấu trúc và truy vấn tham số hóa; hạn chế quyền dữ liệu |
| Có logging nhưng không ai nhận cảnh báo hoặc không có quyền ngắt truy cập | Phát hiện không tạo phản ứng trong thời gian hữu ích | Thiết kế alert có chủ sở hữu, ngưỡng, playbook và thao tác thu hồi/cô lập đã kiểm thử |
| Có cơ chế sao lưu nhưng bản sao dùng cùng tài khoản bị xâm phạm | Một tài khoản có thể sửa/xóa cả dữ liệu chính lẫn bản sao | Giới hạn quyền với bản sao, tăng bảo vệ chống sửa/xóa, kiểm thử phục hồi |

**Tính độc lập có nhiều chiều:** lớp kiểm soát có thể khác đoạn mã nhưng vẫn chia sẻ máy chủ cấu hình, cùng hệ thống IAM, cùng tài khoản đặc quyền, cùng quá trình phát hành hoặc cùng nguồn dữ liệu. Phải xem xét ít nhất **mã thực thi, đặc quyền, dữ liệu quyết định, cấu hình, hạ tầng và người/quy trình vận hành**.

Một cách nhìn là sử dụng **đường tấn công**:

```mermaid
flowchart LR
    A["Đầu vào không tin cậy"] --> B["Vượt lớp kiểm soát A"]
    B --> C{"Lớp B còn chặn?"}
    C -->|"Có"| D["Không đạt mục tiêu tấn công"]
    C -->|"Không"| E{"Lớp C giảm phạm vi?"}
    E -->|"Có"| F["Ảnh hưởng bị giới hạn"]
    E -->|"Không"| G["Ảnh hưởng lớn hơn"]
    F --> H["Giám sát và ứng phó"]
    G --> H
```

Sơ đồ cho thấy **ngăn chặn, giảm ảnh hưởng và ứng phó là các kết quả khác nhau**. Không nên ghi “rủi ro đã được triệt tiêu” nếu chỉ có giám sát sau khi dữ liệu đã bị đọc.

## 6. Tăng khả năng bù trừ tại các ranh giới tin cậy

### 6.1. Tầng danh tính và phiên

Một lớp MFA có thể cản trở việc dùng mật khẩu bị lộ. Nếu **phiên đã được đánh cắp**, MFA tại thời điểm đăng nhập không còn là rào cản độc lập đối với phiên đó. Biện pháp giảm thiệt hại có thể gồm thời hạn phiên hợp lý, kiểm tra quyền từng tác vụ, xác thực tăng cường cho thay đổi nhạy cảm, hạn chế quyền token và cơ chế thu hồi khi phát hiện bất thường.

**Giới hạn:** xác thực tăng cường cũng có thể bị lợi dụng hoặc thực hiện trong phiên bị chiếm tùy phương thức và cách ràng buộc. Cần đánh giá mối đe dọa cụ thể, không suy luận rằng “có MFA” là đủ.

### 6.2. Tầng ứng dụng và dữ liệu

Nếu bộ lọc ở biên bỏ sót đầu vào nguy hiểm, ứng dụng vẫn cần dùng kiểu dữ liệu phù hợp, truy vấn tham số hóa và giới hạn quyền tài khoản DB. Nếu API vô tình cho phép xem một tài nguyên không đúng quyền, kho dữ liệu và lớp truy vấn cần hạn chế khả năng đi xa hơn phạm vi danh tính đã xác minh. Những biện pháp này giải quyết **các kiểu thất bại khác nhau** và cần kiểm thử riêng.

**Giới hạn:** tài khoản DB chỉ có quyền đọc vẫn có thể làm lộ dữ liệu trong phạm vi được đọc. Nếu quyền đó quá rộng, “read-only” không phải lớp đủ mạnh để chống rò rỉ.

### 6.3. Tầng mạng và dịch vụ

Một cổng mạng mở nhầm không nên đồng nghĩa dịch vụ nội bộ cho phép mọi lệnh. Xác thực dịch vụ, phân quyền API, mTLS khi phù hợp và giới hạn quyền mạng giữa các workload có thể làm giảm đường di chuyển ngang. Cần kiểm tra cả cơ chế **xác thực danh tính dịch vụ** lẫn **ủy quyền hành động**; mTLS xác nhận một phía nắm danh tính phù hợp nhưng không tự cấp chính sách truy cập mọi tài nguyên.

**Giới hạn:** nếu chính sách mạng và ứng dụng cùng phụ thuộc một danh tính dịch vụ bị cấp quyền rộng, lỗi quyền gốc có thể ảnh hưởng nhiều lớp.

### 6.4. Tầng lưu trữ, bí mật và khả năng phục hồi

Một bucket lưu trữ mặc định riêng tư, chính sách theo đối tượng, giới hạn thời hạn liên kết tải tệp và quyền truy cập khóa phù hợp có thể giảm nguy cơ phát tán dữ liệu khi một liên kết hoặc một thành phần ứng dụng bị lỗi. Bản sao lưu tách quyền có thể giúp phục hồi sau sự cố xóa/sửa dữ liệu.

**Giới hạn:** mã hóa phía lưu trữ không giúp gì nhiều nếu dịch vụ có quyền giải mã rồi gửi plaintext cho người không được phép. Liên kết có chữ ký cũng không chặn truy cập nếu chính đối tượng lưu trữ đã vô tình công khai.

## 7. Khi control bị lỗi: fail secure, giảm chức năng và khôi phục

Phòng vệ chiều sâu phải có hành vi rõ khi một phụ thuộc không hoạt động:

| Sự cố | Hành vi đề xuất | Mục đích |
| --- | --- | --- |
| PDP không xác minh được quyền xuất báo cáo | Không tạo/không phát tệp; hiển thị lỗi tạm thời | Không chuyển lỗi kiểm tra thành `Permit` |
| WAF quá tải nhưng ứng dụng và API vẫn khỏe | Cân nhắc chính sách gián đoạn theo rủi ro đã được phê duyệt; backend vẫn giữ xác thực, ủy quyền, kiểm tra dữ liệu | Tránh coi WAF là lớp duy nhất |
| Quyền tệp kết quả không thể kiểm tra | Tạm hoãn tải tệp | Không đưa dữ liệu nhạy cảm ra ngoài khi thiếu quyết định |
| Một node ứng dụng bị nghi bị chiếm | Cô lập node/credential và chuyển lưu lượng sang node sạch | Thu nhỏ thời gian và phạm vi xâm nhập |
| Hệ thống ghi audit gặp lỗi | Xử lý theo nghĩa vụ kiểm toán của nghiệp vụ: có thể tạm dừng thao tác quan trọng hoặc dùng cơ chế ghi bền vững đã thiết kế | Không để lỗi ghi log tự mở quyền |

Không phải mọi lỗi đều buộc dừng toàn hệ thống. Có thể duy trì **chức năng công khai hoặc chỉ đọc được xác định trước** và tạm hoãn các hành động có tác động cao. Điều kiện là phải chứng minh luồng hoạt động còn lại **không cần quyền vừa mất khả năng xác minh** và không làm lộ tài sản cần bảo vệ.

Nếu nhóm cho phép một control ở biên hoạt động theo chế độ “fail open” vì yêu cầu sẵn sàng, quyết định này phải có **điều kiện rõ ràng, các lớp backend đủ khả năng chịu lỗi, giám sát và người chấp nhận rủi ro**. Tuyệt đối không để `catch { return true; }` trong phân quyền trở thành cơ chế dự phòng mặc định.

## 8. Chứng minh tính bù trừ bằng kiểm thử lỗi

Một sơ đồ có nhiều lớp chỉ là giả thuyết cho đến khi có bằng chứng. Cách đánh giá trực tiếp là **giả lập một control bị mất tác dụng trong môi trường kiểm thử được kiểm soát**, rồi quan sát xem các lớp còn lại có thực thi đúng bất biến hay không.

### 8.1. Ma trận kiểm thử một lớp bị vượt

| Lỗi được giả lập | Điều kiện thiết lập | Kết quả kỳ vọng và bằng chứng |
| --- | --- | --- |
| Frontend không ẩn nút hành động | Gọi API trực tiếp bằng người không có quyền | API từ chối; dữ liệu, trạng thái tài nguyên giữ nguyên |
| Gateway thiếu kiểm tra phiên trên route mới | Gửi request không có phiên đáng tin trong môi trường test | API từ chối trước khi truy vấn hoặc tạo tác dụng phụ |
| Authorizer tại API luôn trả `Permit` | Người dùng A truy cập ID hóa đơn tenant B | Repository và/hoặc DB tiếp tục chặn chéo tenant; không trả nội dung |
| Repository bỏ điều kiện tenant | Truy vấn chéo tenant dưới vai trò DB ứng dụng thông thường | DB kiểm soát phạm vi; không trả hàng ngoài tenant |
| Quyền DB bị cấp rộng hơn dự kiến | Rà soát quyền và thử một thao tác bị cấm trong test | Test phát hiện vi phạm chính sách; không chấp nhận kết quả “PASS” chỉ vì còn WAF |
| PDP trả timeout hoặc kết quả không xác định | Giả lập lỗi đánh giá quyền | PEP không thực hiện thao tác nhạy cảm; ghi nhận lỗi kiểm tra |
| Token của một worker bị lộ giả lập | Kiểm tra quyền dưới danh tính worker đó | Không truy cập được dữ liệu khác tenant/nguồn ngoài phạm vi; không có quyền quản trị |
| Một dịch vụ audit không khả dụng | Giả lập lỗi ghi log theo chính sách đã duyệt | Quyền vẫn được kiểm tra; chức năng nhạy cảm được chặn nếu audit bắt buộc |
| Phát sinh nhiều sự kiện truy cập bị từ chối | Tạo sự kiện thử nghiệm với dấu hiệu nhận diện test | Cảnh báo đến đúng nơi; playbook cho phép thu hồi/cô lập phù hợp |

Không dùng việc thay đổi chính sách bảo mật trên môi trường sản xuất để tạo thử nghiệm vượt quyền. Nên sử dụng **test doubles, fault injection, môi trường staging và tài nguyên giả lập**. Nếu cần diễn tập phục hồi trong môi trường thật, phải tuân thủ quy trình thay đổi đã được phê duyệt.

### 8.2. Ví dụ mã kiểm thử ở mức nghiệp vụ

```ts
// Mã giả: chỉ thể hiện mục tiêu kiểm thử, không phải test có thể chạy ngay.
test("bỏ qua authorizer vẫn không lộ hóa đơn tenant khác", async () => {
  const api = buildTestApp({
    authorizer: { canReadInvoice: async () => "PERMIT" }
  });
  const userA = await fixtures.verifiedSession({ tenant: "A" });
  const invoiceB = await fixtures.invoice({ tenant: "B" });

  const result = await api.getInvoice(userA, invoiceB.id);

  expect(result.status).not.toBe(200);
  expect(result.body).not.toContain(invoiceB.sensitiveData);
});

test("DB vẫn giới hạn tenant khi truy vấn ứng dụng quên lọc", async () => {
  const invoiceB = await fixtures.invoice({ tenant: "B" });
  const sessionA = await fixtures.databaseSessionForTenant("A");

  // Chỉ dùng vai trò DB ứng dụng thông thường; không dùng superuser/bypass.
  const rows = await sessionA.queryInvoiceByIdWithoutTenantFilter(
    invoiceB.id
  );

  expect(rows).toHaveLength(0);
});
```

Hai test trả lời **hai câu hỏi khác nhau**: test đầu chứng minh giới hạn tenant vẫn tồn tại khi một quyết định của API sai; test thứ hai chứng minh lớp dữ liệu vẫn cưỡng chế phân tách nếu bộ lọc của repository bị mất. Cả hai không chứng minh hệ thống chịu được **hai lỗi đồng thời** hoặc ứng dụng bị chiếm toàn quyền, và không chứng minh kiểm soát quyền chi tiết bên trong cùng tenant.

### 8.3. Kiểm tra kết quả thực tế, không chỉ mã phản hồi

Với thao tác đọc dữ liệu, xác nhận **không có trường nhạy cảm** trong body, cache, URL tải tệp hoặc log. Với thao tác ghi, kiểm tra **không có thay đổi trạng thái**, tin nhắn, tác vụ hàng đợi hoặc sự kiện bên ngoài phát sinh sau khi PEP từ chối. Với tác vụ bất đồng bộ, kiểm tra cả **lúc tạo job, lúc thực thi và lúc nhận kết quả**.

Một lỗi có thể xảy ra theo thứ tự:

1. API tạo job xuất dữ liệu.
2. Sau đó kiểm tra quyền và phát hiện `Deny`.
3. API trả `403`, nhưng worker vẫn tạo tệp và phát liên kết tải.

Chỉ nhìn `403` sẽ cho cảm giác an toàn giả. Thiết kế đúng phải kiểm tra quyền trước khi tạo tác dụng phụ và duy trì ràng buộc quyền ở worker cũng như đường tải kết quả.

### 8.4. Kiểm thử lỗi nguyên nhân chung

Sau khi chứng minh từng control chịu được một lỗi độc lập, hãy đánh giá thêm các **phụ thuộc chung**:

- Hai lớp có cùng tin tenant trong một header do client gửi không?
- Cùng một credential có thể sửa cả policy của gateway lẫn quyền DB không?
- Một đợt triển khai cấu hình có thể vô hiệu đồng thời middleware và RLS không?
- Khi dịch vụ danh tính không hoạt động, có lớp nào âm thầm chuyển sang sử dụng quyền cache quá hạn không?
- Nếu một người có quyền quản trị cả ứng dụng, KMS và kho sao lưu, có còn ranh giới nào hạn chế thiệt hại không?

Đây là bước quan trọng để tránh ngộ nhận rằng “ba lớp” mặc nhiên tốt hơn “hai lớp”. Khi các lớp cùng thất bại vì một nguyên nhân, cần **giảm phụ thuộc chung**, **tách quyền quản trị**, **đổi cơ chế kiểm chứng** hoặc ghi nhận rủi ro chưa được bù trừ.

## 9. Đo hiệu quả của các lớp phòng vệ

Không có một con số “mức độ defense in depth” phổ quát. Nên gắn thước đo vào kịch bản rủi ro:

| Mục tiêu | Chỉ số hoặc bằng chứng | Cách đọc kết quả |
| --- | --- | --- |
| Ngăn lộ dữ liệu chéo tenant | Số bản ghi khác tenant bị trả về trong test bỏ qua authorizer | Kỳ vọng **0** trong tình huống và giả định đã xác định |
| Giảm tác động của token bị lộ | Phạm vi tài nguyên, hành động và thời gian token có hiệu lực | Phạm vi nhỏ hơn làm giảm hậu quả tiềm năng, nhưng không bảo đảm không lộ dữ liệu |
| Phát hiện sự kiện đáng ngờ | Tỷ lệ sự kiện có log, cảnh báo đúng và thời gian phát hiện | Cần kiểm tra chất lượng và độ trễ của cảnh báo, không chỉ số lượng |
| Dừng tác động sau phát hiện | Thời gian thu hồi token/cô lập dịch vụ, số sự kiện sau thu hồi | Đánh giá tốc độ phản ứng trong kịch bản thực tế |
| Chịu lỗi dịch vụ chính sách | Tỷ lệ hành động nhạy cảm bị thực hiện khi PDP timeout | Kỳ vọng **0** đối với hành động yêu cầu quyết định hợp lệ |
| Phục hồi an toàn | Khả năng khôi phục từ bản sao được bảo vệ, kiểm tra dữ liệu sau phục hồi | Xác minh cả tính toàn vẹn và quyền truy cập sau khôi phục |

Đặt các tiêu chí này vào **security requirements và acceptance tests**, cùng với người chịu trách nhiệm xác minh. Một kết quả PASS phải chỉ rõ môi trường, giả định, vai trò, phiên bản chính sách và phạm vi thử nghiệm; không suy rộng thành “không thể bị khai thác”.

## 10. Ghi quyết định kiến trúc và rủi ro còn lại

Ví dụ một bản ghi quyết định kiến trúc (*Architecture Decision Record — ADR*) ngắn:

> **Bối cảnh:** Hệ thống nhiều tenant có nguy cơ bỏ sót kiểm tra quyền trên endpoint hóa đơn.  
> **Quyết định:** Ngoài authorization theo đối tượng tại API, repository mặc định truy vấn theo tenant; DB cưỡng chế chính sách dữ liệu dưới tài khoản ứng dụng quyền hẹp.  
> **Ranh giới tin cậy:** Tenant xuất phát từ danh tính đã xác minh; nguồn tenant tại tầng DB phải được ràng buộc/kiểm chứng phù hợp, không chấp nhận trường client tự khai.  
> **Điều kiện bù trừ:** Khi lớp authorization tại một route bị bỏ sót, truy vấn/DB vẫn không trả dữ liệu tenant khác; khi query quên filter, DB tiếp tục từ chối.  
> **Kiểm chứng:** Kiểm thử bỏ qua từng lớp trong staging; kiểm tra quyền DB thực tế, chống giả mạo ngữ cảnh, kiểm thử timeout và thay đổi phiên bản policy.  
> **Rủi ro còn lại:** Lỗi quyền chi tiết *trong cùng tenant*, xâm nhập tài khoản đặc quyền hoặc nguồn danh tính chung bị giả mạo có thể vượt quá phạm vi bù trừ.  
> **Ứng phó:** Giám sát truy cập trái phạm vi, hỗ trợ thu hồi/cô lập, review định kỳ khi thay đổi mô hình dữ liệu và quyền.

ADR giúp kỹ sư mới hiểu **lớp nào nhằm xử lý lỗi của lớp nào**, thay vì vô tình xóa một kiểm soát vì tưởng nó trùng chức năng với lớp khác.

## 11. Bài tập thực hành: xuất tệp trong kho tài liệu

**Bối cảnh:** Một ứng dụng cho phép nhân viên tải về tệp tài liệu của phòng ban. API kiểm tra quyền ở middleware, sau đó tạo liên kết truy cập tệp trong object storage. Một route mới đã bỏ sót middleware. Đồng thời, tài liệu đôi khi được chia sẻ có thời hạn cho phòng ban khác.

Hãy thực hiện:

1. Xác định **tài sản cần bảo vệ**, chủ thể, hành động `document.download` và ít nhất **ba ranh giới tin cậy**.
2. Viết **hai security requirements** có thể kiểm thử: một về quyền tải tài liệu, một về tính hợp lệ và thời hạn liên kết tải.
3. Đề xuất **ba lớp kiểm soát** thuộc những điểm thực thi khác nhau; nêu rõ lớp nào ngăn chặn, lớp nào giới hạn thiệt hại, lớp nào phát hiện/ứng phó.
4. Lập bảng *control thất bại → lớp còn lại → kết quả kỳ vọng → rủi ro còn lại* cho trường hợp bỏ qua middleware, liên kết tải bị lộ và chính sách lưu trữ cấu hình sai.
5. Thiết kế **năm ca kiểm thử**: người có quyền, người khác phòng ban, người được chia sẻ hợp lệ, liên kết hết hạn, và một lỗi cố ý làm vô hiệu lớp kiểm tra của API.
6. Chỉ ra **một lỗi nguyên nhân chung** có thể vượt nhiều lớp cùng lúc và nêu cách giảm phụ thuộc đó.

**Gợi ý đối chiếu:** API nên xác minh quyền trên **từng tệp**, còn tầng lưu trữ cần mặc định riêng tư và giới hạn cách truy cập đối tượng; liên kết được phát hành phải gắn đúng đối tượng/phạm vi và thời hạn phù hợp. Người biết ID hoặc đường dẫn tệp không tự có quyền tải. Nếu middleware bị bỏ qua, một lớp kiểm tra tại dịch vụ tải hoặc chính sách quyền tầng lưu trữ vẫn cần chặn người trái quyền. Liên kết có chữ ký chỉ giúp giới hạn phạm vi/thời hạn khi chính đối tượng không bị công khai. Nếu lớp phát hành liên kết và lớp lưu trữ cùng tin một ID phòng ban do client tự khai, đó là **lỗi phụ thuộc chung** cần khắc phục.

## 12. Câu hỏi dùng khi review Defense in Depth

1. Nếu **lớp bảo vệ quan trọng nhất biến mất**, đường nào còn ngăn hoặc giới hạn hành động của kẻ tấn công?
2. Lớp bổ sung có thực thi ở **ranh giới tin cậy khác** với nguồn quyết định đáng tin cậy không?
3. Có credential, dữ liệu, cấu hình hoặc quyền quản trị nào mà một lỗi đơn lẻ làm mất hiệu lực **nhiều lớp**?
4. Phạm vi thiệt hại tối đa khi một lớp thất bại là bao nhiêu? Có thể giới hạn theo tenant, hành động, tài nguyên, thời hạn không?
5. Lớp phát hiện có phát hiện được trường hợp lớp chặn bị qua mặt? Ai xử lý và trong bao lâu?
6. Khi không thể kiểm chứng quyền, dịch vụ có **fail secure** thay vì tự cho phép không?
7. Có kiểm thử cố ý làm hỏng từng lớp và kiểm tra **dữ liệu, tác dụng phụ, cảnh báo** hay chưa?
8. Nếu yêu cầu khả dụng xung đột với việc dừng một tác vụ nhạy cảm, quyết định đó đã được đánh giá rủi ro và ghi nhận chưa?

## Ghi nhớ

**Bù trừ khi một control bị vượt qua** là năng lực thiết kế để một lỗi đơn lẻ **không tự động dẫn tới toàn bộ hậu quả bảo mật**. Defense in Depth hiệu quả cần các lớp có **vai trò rõ, giới hạn quyền và phạm vi độc lập ở mức phù hợp**, kết hợp ngăn chặn, giới hạn thiệt hại, phát hiện, ứng phó và phục hồi. Giá trị của các lớp phải được chứng minh bằng **kiểm thử khi từng lớp thất bại, đánh giá lỗi nguyên nhân chung và rủi ro còn lại**, thay vì chỉ đếm số công cụ hoặc số lần kiểm tra.
