# Explicit opt-in cho hành vi nguy hiểm

Một hệ thống chia sẻ tệp vừa ra mắt. Theo thiết kế, tài liệu nội bộ chỉ người trong tổ chức mới được xem. Nhưng khi tạo tài liệu mới, ứng dụng lại mặc định bật tùy chọn “Ai có liên kết đều xem được”. Người tạo thường không đọc kỹ từng lựa chọn, nên một thao tác bình thường có thể vô tình công khai dữ liệu.

Đó là ví dụ điển hình về **mặc định không an toàn**: hệ thống yêu cầu người dùng phải chủ động *tắt* rủi ro. Nguyên tắc **explicit opt-in** đảo lại cách thiết kế: những hành vi mở rộng quyền, tiết lộ dữ liệu hoặc giảm lớp bảo vệ chỉ được kích hoạt sau **một quyết định bật rõ ràng từ đúng chủ thể có thẩm quyền**, với phạm vi và hậu quả được giải thích đủ để hiểu.

Trong chương *Secure defaults* của học phần *Secure Design Principles*, explicit opt-in là cách hiện thực hóa **secure by default**, đồng thời kết hợp với **đặc quyền tối thiểu, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, nhận diện ranh giới tin cậy** và **giảm bề mặt tấn công**. Mục tiêu là ngăn một lựa chọn nguy hiểm xuất hiện chỉ vì người dùng không chú ý, cấu hình bị thiếu, cài đặt được sao chép hoặc tính năng mới được triển khai.

## 1. Explicit opt-in là gì?

**Opt-in** là hành động một chủ thể đủ quyền **chủ động chọn bật** một tính năng hoặc hành vi vốn đang tắt. **Explicit** nghĩa là ý định bật được thể hiện bằng tín hiệu riêng biệt, dễ nhận biết và có thể kiểm chứng; nó không được suy đoán từ im lặng, việc bỏ qua một hộp thoại hay sự tồn tại của tài khoản.

Ví dụ:

- **Riêng tư theo mặc định:** tệp mới có quyền `private`. Chủ sở hữu có đủ quyền phải chọn “Tạo liên kết chia sẻ” và xác nhận phạm vi truy cập.
- **Quyền tích hợp theo mặc định tối thiểu:** ứng dụng bên thứ ba chỉ được đọc danh bạ khi người dùng có quyền cấp phép và chấp thuận đúng phạm vi.
- **Chức năng vận hành nhạy cảm:** cho phép chẩn đoán chi tiết chỉ khi quản trị viên được ủy quyền bật có chủ đích, trong thời gian và môi trường cho phép.
- **Kết nối ra ngoài:** dịch vụ mới không tự có quyền gọi bất kỳ máy chủ nào; một ngoại lệ egress phải được xét duyệt và cấu hình cụ thể.

**Opt-in không đồng nghĩa với phân quyền.** Một người bấm “Tôi đồng ý” không tự động có quyền làm mọi việc. Hệ thống vẫn phải kiểm tra danh tính, quyền, chính sách tổ chức và điều kiện kỹ thuật. Một chức năng bị cấm về mặt chính sách thì không thể hợp thức hóa chỉ bằng hộp kiểm xác nhận.

| Khái niệm | Hành vi mặc định | Ai phải hành động? | Hệ quả thường gặp |
| --- | --- | --- | --- |
| **Opt-out** | Hành vi đã bật; người dùng phải tắt | Người muốn tránh hành vi | Rủi ro xảy ra trước khi người dùng kịp nhận ra |
| **Opt-in chung chung** | Tính năng tắt; có tín hiệu bật | Chủ thể thực hiện thao tác | Tốt hơn opt-out nhưng có thể thiếu mô tả phạm vi và quyền |
| **Explicit opt-in an toàn** | Tính năng tắt; cần chọn bật rõ ràng, đúng quyền và đúng phạm vi | Chủ thể được ủy quyền; đôi khi cần thêm phê duyệt | Dễ xác định ý định và giới hạn tác động |
| **Cấm bằng chính sách** | Không thể kích hoạt trong phạm vi bị cấm | Không ai được vượt qua chính sách bằng xác nhận UI | Bảo vệ bất biến quan trọng của hệ thống |

Ví dụ, nút “Tắt xác minh chứng chỉ TLS” có thể tồn tại trong một môi trường thử nghiệm cô lập nếu được kiểm soát chặt, nhưng **không nên có cơ chế opt-in cho phép vô hiệu hóa TLS trong sản phẩm vận hành thật** nếu chính sách hệ thống không cho phép. Tốt hơn là sửa chứng chỉ hoặc môi trường thử nghiệm, thay vì tạo đường bỏ qua dễ bị lạm dụng.

## 2. Khi nào một hành vi cần explicit opt-in?

Không phải mọi công tắc đều nhạy cảm. Để xác định hành vi nguy hiểm, hãy xem nó có làm tăng **khả năng truy cập, mức độ công khai, quyền thực thi hoặc hậu quả khi lỗi xảy ra** hay không.

| Nhóm hành vi | Mặc định an toàn nên chọn | Điều kiện khi có nhu cầu bật |
| --- | --- | --- |
| Công khai dữ liệu, tạo liên kết chia sẻ | Riêng tư, chỉ các chủ thể được phép truy cập | Xác nhận tài nguyên, đối tượng xem, thời hạn, chính sách tổ chức |
| Cấp vai trò quản trị hoặc quyền ghi/xóa | Quyền tối thiểu, chỉ các tác vụ cần thiết | Kiểm tra quyền người cấp, phạm vi, thời hạn; phê duyệt bổ sung nếu cần |
| Bật API quản trị hoặc chế độ debug | Tắt ngoài môi trường kiểm soát | Giới hạn môi trường, danh tính, mạng, thời gian, nội dung log |
| Gửi dữ liệu nhạy cảm đến bên thứ ba | Không truyền ngoài phạm vi đã được phép | Xác định mục đích, loại dữ liệu, bên nhận, quyền và chính sách |
| Mở cổng mạng hoặc kết nối egress | Đóng cổng và chặn đích không cần thiết | Định danh dịch vụ, host/port, mục đích, chủ sở hữu ngoại lệ |
| Cho phép plugin, script hoặc tác vụ có đặc quyền | Không cấp khả năng thực thi tùy ý | Thẩm định nguồn, sandbox, giới hạn quyền, phê duyệt triển khai |
| Ghi đè hoặc xóa hàng loạt | Không tự thực thi theo thao tác mơ hồ | Hiển thị rõ phạm vi, kiểm tra thẩm quyền, xác nhận hành động và biện pháp khôi phục |
| Tắt hoặc nới lỏng một biện pháp bảo mật | Giữ bảo vệ đang có hiệu lực | Ưu tiên biện pháp thay thế; chỉ cho ngoại lệ nếu chính sách cho phép và có kiểm soát phù hợp |

**Phân biệt nguy cơ theo bối cảnh.** Chia sẻ công khai một bộ ảnh quảng bá có thể là chức năng hợp lệ. Nhưng chia sẻ công khai báo cáo tài chính hoặc dữ liệu khách hàng thường đòi hỏi kiểm soát chặt hơn, hoặc không được phép. Thiết kế phải dựa trên **tài sản, đối tượng, mục đích, ranh giới tin cậy và tác động**, không chỉ dựa trên tên của công tắc.

## 3. Năm điều kiện của một opt-in có ý nghĩa

Một lựa chọn bật nguy hiểm cần trả lời được năm câu hỏi sau:

1. **Ai?** Chủ thể nào yêu cầu bật? Hệ thống đã xác thực danh tính và kiểm tra đúng quyền của chủ thể đó chưa?
2. **Bật cái gì?** Hành vi, tài nguyên, loại dữ liệu và quyền mới là gì? Ý định có thể hiện bằng thao tác riêng biệt hay được suy diễn từ cài đặt khác?
3. **Cho ai và trong bao lâu?** Đối tượng nhận quyền, phạm vi tenant, môi trường và thời hạn có đủ hẹp không?
4. **Nếu thiếu thông tin hoặc gặp lỗi thì sao?** Hệ thống có giữ trạng thái an toàn khi không xác nhận được quyền, chính sách hoặc cấu hình không?
5. **Kiểm chứng và thu hồi thế nào?** Có ghi nhận được ai bật, lúc nào, cho mục đích gì, trạng thái hiện tại ra sao và cách tắt/thu hồi không?

Thiết kế chỉ có một checkbox “Tôi chấp nhận rủi ro” nhưng không kiểm soát quyền, phạm vi và thực thi phía máy chủ thường chưa đáp ứng yêu cầu.

### Quy tắc ba tầng

Một thao tác nhạy cảm phải vượt qua cả ba điều kiện độc lập:

```text
Ý định bật tường minh
        AND
Quyền của chủ thể đối với tài nguyên/hành động
        AND
Chính sách và ràng buộc kỹ thuật cho phép
        =
Có thể thực hiện hành vi đã xác định
```

Nếu một điều kiện **sai, không có hoặc không xác minh được**, hệ thống không thực hiện hành vi nguy hiểm. Cách đánh giá ba tầng này giúp tránh lỗi coi một thao tác trên giao diện là bằng chứng đầy đủ cho phân quyền.

## 4. Mô hình trạng thái: từ mặc định an toàn đến kích hoạt có kiểm soát

Các tính năng nguy hiểm nên có **trạng thái rõ ràng**. Khi không tồn tại cấu hình, vừa tạo tài nguyên hoặc mất dữ liệu xác nhận, giá trị phải là trạng thái an toàn.

```mermaid
stateDiagram-v2
    [*] --> Disabled: Tạo mới / thiếu cấu hình
    Disabled --> Requested: Chủ thể yêu cầu bật rõ ràng
    Requested --> Disabled: Hủy / thiếu quyền / lỗi / từ chối chính sách
    Requested --> Enabled: Xác thực ý định + quyền + chính sách
    Enabled --> Disabled: Thu hồi / hết hạn / đổi chính sách
    Enabled --> Disabled: Quản trị viên tắt
```

**Những lưu ý quan trọng của mô hình:**

- `Disabled` phải là giá trị mặc định được định nghĩa ở **backend và nơi lưu trạng thái**; không chỉ là trạng thái hiển thị của công tắc UI.
- Trạng thái `Requested` chưa tạo ra quyền truy cập mới. Quyền chỉ phát sinh khi tất cả điều kiện đã được đánh giá.
- Khi một yêu cầu bật đang chờ, API không được trả dữ liệu hoặc cấp quyền như thể hành vi đã được kích hoạt.
- Đối với quyền tạm thời, hệ thống phải kiểm tra thời hạn tại **thời điểm sử dụng**, thay vì chỉ dựa vào một tác vụ nền dọn dẹp khi hết hạn.
- Khi quản trị viên hoặc tổ chức thay đổi chính sách, quyền đã bật trước đó có thể phải được xét lại và thu hồi. Một xác nhận cũ không có hiệu lực vô điều kiện mãi mãi.

Opt-in cũng cần **phạm vi độc lập**: bật chế độ chia sẻ cho tệp A không đồng nghĩa bật cho tệp B; cấp quyền đọc không suy ra quyền ghi; cho phép tích hợp trong môi trường thử nghiệm không suy ra quyền ở production.

## 5. Ví dụ xuyên suốt: tạo liên kết chia sẻ tài liệu

Giả sử sản phẩm lưu hồ sơ của nhiều doanh nghiệp (multi-tenant). Người dùng được phép chia sẻ một số tệp với đối tác ngoài tổ chức bằng liên kết. Chức năng này có giá trị nghiệp vụ, nhưng nếu mở sai phạm vi sẽ làm lộ tài liệu.

### 5.1. Thiết kế dễ gây tai nạn

```text
Khi tạo tệp:
    public = true

Giao diện:
    [x] Ai có liên kết đều xem được
```

Ngay cả khi ứng dụng cho phép bỏ chọn, một người dùng bỏ qua cài đặt vẫn có thể công khai dữ liệu. Nếu backend cũng nhận mặc định `public: true` khi trường cấu hình không tồn tại, hệ thống càng dễ bị rò rỉ do client cũ hoặc API mới.

Một lựa chọn khác tưởng như đủ là hiển thị hộp thoại xác nhận, nhưng vẫn cho mọi người gọi API thay đổi `public` bằng request thủ công. Đây là **lỗi ranh giới tin cậy**: UI cung cấp hướng dẫn; server mới là nơi phải thực thi quyền và chính sách.

### 5.2. Thiết kế theo explicit opt-in

Các quyết định kiến trúc cần có:

- Tệp mới luôn được tạo ở trạng thái `private` hoặc trong phạm vi tổ chức theo chính sách; cơ sở dữ liệu không có mặc định “công khai”.
- Quyền tạo liên kết công khai là **quyền riêng** (`create_public_link`), chỉ cấp cho vai trò cần thiết và đúng tài nguyên/tenant.
- Người dùng phải chọn rõ “Tạo liên kết ngoài tổ chức”; UI giải thích người có liên kết có thể truy cập gì và trong bao lâu, không tick sẵn lựa chọn.
- Máy chủ kiểm tra danh tính, quyền, chính sách tổ chức và giới hạn thời hạn trước khi tạo liên kết.
- Liên kết là token ngẫu nhiên khó đoán, chỉ cấp quyền đọc tài nguyên được chọn, có thời hạn và khả năng thu hồi.
- Mỗi lần truy cập liên kết phải kiểm tra token, thời hạn, trạng thái thu hồi và các hạn chế liên quan; chỉ cấp đúng dữ liệu được phép.
- Sự kiện bật và thu hồi được ghi audit với actor, resource, thời điểm và phạm vi; không đưa token bí mật vào log.

**Luồng tổng thể:**

```mermaid
flowchart TD
    U[Người dùng chọn tạo liên kết ngoài] --> A[API xác minh danh tính]
    A --> I{Xác nhận opt-in tường minh?}
    I -->|Không| D[Từ chối / không thay đổi]
    I -->|Có| P{Đủ quyền trên tệp và tenant?}
    P -->|Không hoặc không xác định| D
    P -->|Có| O{Chính sách tổ chức cho phép?}
    O -->|Không hoặc không xác định| D
    O -->|Có| E{Thời hạn và phạm vi hợp lệ?}
    E -->|Không| D
    E -->|Có| L[Tạo liên kết giới hạn và có thể thu hồi]
    L --> G[Ghi nhận sự kiện và trả kết quả]
```

### 5.3. Mã minh họa: điều kiện bật là bắt buộc ở backend

Ví dụ TypeScript dưới đây là **pseudocode thiết kế API**, với các hàm bảo mật trừu tượng cần được triển khai và kiểm thử bằng thư viện/hạ tầng thật:

```ts
type CreateLinkBody = {
  action?: unknown;
  acknowledgement?: unknown;
  expiresAt?: unknown;
};

async function createPublicLink(req: Request, res: Response) {
  const actor = requireAuthenticatedPrincipal(req); // Xác thực phía máy chủ
  const body = req.body as CreateLinkBody;

  // Không suy diễn opt-in từ field bị thiếu hoặc truthy value.
  if (
    body?.action !== "ENABLE_PUBLIC_LINK" ||
    body?.acknowledgement !== "I_UNDERSTAND_EXTERNAL_ACCESS"
  ) {
    return res.status(400).json({ error: "Explicit opt-in required" });
  }

  // Tìm đúng tenant và tài nguyên; không tin tenantId do client tự khai.
  const file = await fileRepository.findInTenant(
    req.params.fileId,
    actor.tenantId
  );
  if (!file) return res.sendStatus(404);

  // Chưa đủ quyền hoặc không xác minh được quyền đều không được bật.
  const allowed = await authorization.can(
    actor, "create_public_link", file
  );
  if (allowed !== true) return res.sendStatus(403);

  if (await tenantPolicy.allowsPublicLinks(actor.tenantId) !== true) {
    return res.sendStatus(403);
  }

  const expiry = parseAllowedExpiry(body.expiresAt, {
    maxLifetimeHours: 24
  });
  if (!expiry) return res.sendStatus(400);

  // Hàm phải tạo token mật mã mạnh, chỉ dùng cho file này,
  // có thể thu hồi, và lưu/ghi audit theo chính sách đáng tin.
  const result = await publicLinkService.createWithAudit({
    fileId: file.id,
    createdBy: actor.id,
    expiresAt: expiry
  });

  return res.status(201).json({
    url: result.url,
    expiresAt: expiry
  });
}
```

Đoạn code cố tình **không tự đặt cách tạo token, transaction hoặc audit**: đó là trách nhiệm của thành phần `publicLinkService`. Nếu audit bắt buộc là điều kiện bảo mật, hành vi bật phải thất bại khi không thể ghi nhận audit đáng tin. Việc tạo token và trạng thái chia sẻ phải tránh tình huống một bước thành công nhưng bước bảo vệ thiết yếu thất bại. Chính sách phân quyền cần được kiểm tra lại tại **đường sử dụng liên kết**, không chỉ tại đường tạo liên kết.

Liên kết dạng bearer có rủi ro bị chuyển tiếp, lộ qua lịch sử trình duyệt hoặc log. Cần cân nhắc thời hạn ngắn, phạm vi tối thiểu, tùy chọn yêu cầu đăng nhập, tránh ghi token vào log và kiểm soát `Referrer-Policy` tùy ứng dụng. Explicit opt-in **không biến liên kết công khai thành phương thức chia sẻ phù hợp cho mọi loại dữ liệu**.

### 5.4. Mặc định an toàn phải tồn tại ở mọi lớp

| Lớp | Mặc định/kiểm soát cần có | Điều dễ bị bỏ sót |
| --- | --- | --- |
| Giao diện | Không tick sẵn “Tạo liên kết”; diễn đạt rõ đối tượng truy cập và thời hạn | UI chỉ hướng dẫn; request thủ công vẫn đến API được |
| API | Yêu cầu action xác nhận tường minh, xác thực và phân quyền | Client cũ không gửi trường mới nhưng backend vẫn mặc định cho phép |
| Service nghiệp vụ | Kiểm tra tenant policy, scope và thời hạn | Tác vụ nền hoặc API khác bỏ qua service |
| Kho dữ liệu | Tài nguyên mặc định private; token/link có trạng thái thu hồi và hạn dùng | Giá trị null/thiếu field bị diễn giải thành public |
| Phân phối tệp | Không đặt bucket public tùy tiện; đường tải kiểm tra quyền hoặc token | Đường CDN/storage bypass điều kiện tại ứng dụng |
| Vận hành | Audit và khả năng thu hồi | Không biết liên kết nào còn hoạt động hoặc ai đã bật |

Phòng vệ chiều sâu nghĩa là các lớp hỗ trợ nhau, đặc biệt khi một thành phần bị sai cấu hình hoặc bị chiếm quyền.

## 6. Thiết kế cờ cấu hình: không để chuỗi “false” trở thành “true”

Một tình huống phổ biến ở hệ thống backend là viết code như sau:

```ts
// SAI: chuỗi "false" vẫn là truthy trong JavaScript.
const allowUnsafeDiagnostics = Boolean(
  process.env.ALLOW_UNSAFE_DIAGNOSTICS
);
```

Nếu biến môi trường được đặt thành chuỗi `"false"`, biến boolean ở trên vẫn là `true`. Chỉ một chi tiết lập trình có thể bật chế độ không mong muốn.

Thiết kế rõ ràng hơn:

```ts
// Chỉ chấp nhận giá trị bật chính xác; thiếu hoặc khác "true" => false.
const requestedUnsafeDiagnostics =
  process.env.ALLOW_UNSAFE_DIAGNOSTICS === "true";

const nonProduction =
  process.env.RUNTIME_ENV === "development";

if (requestedUnsafeDiagnostics && !nonProduction) {
  throw new Error(
    "Unsafe diagnostics are prohibited outside development"
  );
}

const unsafeDiagnosticsEnabled =
  requestedUnsafeDiagnostics && nonProduction;
```

Đây chỉ là ví dụ về **kiểm tra cấu hình**, chưa phải cơ chế phân quyền đầy đủ. Trong hệ thống thật, môi trường phải được xác định qua nguồn tin cậy; việc bật chế độ chẩn đoán cũng cần giới hạn ai truy cập, dữ liệu nào được hiển thị, mạng nào được phép và thời gian hiệu lực. Trường hợp kiểm tra cấu hình quan trọng thất bại nên **dừng khởi động hoặc giữ chế độ an toàn**, không tự động bật để “dịch vụ hoạt động được”.

Có hai chiến lược cần phân biệt:

- **Mặc định tắt khi thiếu cấu hình:** áp dụng cho tính năng tùy chọn có thể hoạt động an toàn ở trạng thái tắt.
- **Dừng khởi động khi thiếu cấu hình bảo vệ bắt buộc:** ví dụ thiếu nguồn xác minh token hoặc thiếu chính sách truy cập cần thiết. Không được thay thế bằng cấu hình mở hoàn toàn.

Một cờ `allowInsecure: true` không phải thiết kế tốt nếu hệ thống thực tế không được phép hoạt động bất an. Với các bất biến cốt lõi, tốt nhất là **không cung cấp cờ bỏ qua** trong môi trường production.

## 7. Thiết kế giao diện xác nhận mà người dùng hiểu đúng

Explicit opt-in cần một hành động cụ thể, nhưng giao diện không nên khiến người dùng chỉ bấm cho qua.

**Một luồng xác nhận tốt** cho việc cấp quyền truy cập ngoài tổ chức nên có:

1. **Tên hành động rõ:** “Tạo liên kết để người ngoài tổ chức xem tài liệu”, thay vì “Bật tính năng nâng cao”.
2. **Phạm vi cụ thể:** tên tài liệu, đối tượng được xem, loại quyền (đọc/tải/sửa), thời hạn; mặc định chọn quyền ít nhất.
3. **Tác động dễ hiểu:** “Bất kỳ ai có liên kết đều có thể xem nội dung cho đến khi bạn thu hồi hoặc liên kết hết hạn.”
4. **Lựa chọn chủ động:** nút xác nhận có nhãn theo hành động; công tắc chưa bật và checkbox chưa được đánh dấu sẵn.
5. **Đường hủy rõ ràng:** từ chối hoặc đóng hộp thoại không phát sinh liên kết, không ghi quyền mới.
6. **Khả năng quản lý sau khi bật:** xem liên kết đang hoạt động, thời hạn và thao tác thu hồi.

Đối với thao tác đặc biệt nhạy cảm, có thể yêu cầu **xác thực lại, phê duyệt của người thứ hai hoặc quy trình thay đổi cấu hình** theo chính sách của tổ chức. Các cơ chế này tăng mức bảo đảm, nhưng không nhất thiết cần cho mọi tùy chọn chia sẻ thông thường.

Tránh những cách làm gây nhầm lẫn: checkbox tick sẵn, lựa chọn “Đồng ý” nổi bật trong khi “Hủy” bị che khuất, gom nhiều quyền khác nhau vào một xác nhận mơ hồ, hoặc mặc định cấp quyền rộng hơn khi người dùng không chọn.

## 8. Phối hợp với các nguyên tắc secure design

**Secure by default (mặc định an toàn).** Khi chưa có ý định và quyết định cho phép, hệ thống không mở rộng quyền. Điều này áp dụng cả với dữ liệu mới, phiên bản nâng cấp, API mới và bản cài đặt mới.

**Least privilege (đặc quyền tối thiểu).** Dù đã opt-in, chỉ bật hành vi cần thiết trên đúng tài nguyên, đúng thao tác, đúng đối tượng và trong khoảng thời gian hợp lý. Opt-in không phải giấy phép “toàn quyền”.

**Defense in depth (phòng vệ chiều sâu).** Bên cạnh xác nhận UI, backend cần kiểm tra quyền, chính sách tenant và ranh giới dữ liệu. Hạ tầng tiếp tục giới hạn mạng, quyền storage và mức độ lộ dữ liệu nếu một lớp bảo vệ bị vượt qua.

**Fail securely (xử lý lỗi theo hướng an toàn).** Thiếu trường xác nhận, giá trị cấu hình lạ, dịch vụ phân quyền không phản hồi hoặc trạng thái chưa đồng bộ đều không được suy ra `allow`. Khi không thể bảo đảm điều kiện, giữ/tìm về trạng thái an toàn và báo lỗi có thể xử lý.

**Minimize attack surface (giảm bề mặt tấn công).** Không cung cấp tùy chọn bật chức năng nguy hiểm nếu nghiệp vụ không cần. Với ngoại lệ cần thiết, giảm số người, số endpoint, tài nguyên, thời gian và môi trường được phép sử dụng.

**Trust boundaries (ranh giới tin cậy).** Phải phân biệt ý định của client, chính sách do server sở hữu và quyền trên tài nguyên. Không tin một cờ `isAdmin`, `tenantId` hay `allowPublic` do client tự khai. Yêu cầu opt-in từ UI là một đầu vào cần được xác minh, không phải quyết định bảo mật cuối cùng.

## 9. Các sai lầm thiết kế thường gặp

### 9.1. Mặc định từ chối chỉ có ở giao diện

Nút bật bị vô hiệu hóa cho người dùng thường, nhưng endpoint vẫn cho gọi trực tiếp. Cách sửa: đưa kiểm soát vào backend và áp dụng trên mọi đường đi tới thao tác có đặc quyền.

### 9.2. “Thiếu cài đặt” được hiểu thành “cho phép”

Ví dụ `isPublic ?? true`, `isEnabled || true` hoặc cấu hình migration tự mở quyền để tương thích bản cũ. Cách sửa: định nghĩa rõ giá trị mặc định từ chối và chính sách di chuyển dữ liệu; rà soát hành vi với bản ghi cũ, cache và client cũ.

### 9.3. Một xác nhận dùng cho mọi tài nguyên hoặc mãi mãi

Người dùng đồng ý chia sẻ một tài liệu nhưng ứng dụng tự bật chia sẻ cho mọi tệp mới. Cách sửa: opt-in có scope, gắn tài nguyên, quyền và thời hạn; không mở rộng phạm vi bằng suy diễn.

### 9.4. Bật tính năng nguy hiểm vì lỗi dịch vụ bảo vệ

Một hệ thống lấy policy từ dịch vụ ngoài, khi timeout lại chuyển sang cho phép để tránh gián đoạn. Cách sửa: từ chối hành vi được bảo vệ khi không thể xác minh quyền; thiết kế đường xử lý lỗi rõ ràng và khả năng sẵn sàng phù hợp cho policy service.

### 9.5. Có đường “bypass” mà không ai quản lý

Handler chính dùng opt-in nhưng script xuất dữ liệu, job nền hoặc quyền truy cập DB vẫn mở toàn bộ. Cách sửa: lập sơ đồ đường dữ liệu, giới hạn quyền nền tảng, áp dụng bất biến ở điểm dùng chung và kiểm thử các đường ngoài API giao diện.

### 9.6. Phê duyệt quá rộng hoặc không thể thu hồi

Một lần cấp quyền kéo dài vô thời hạn, không có trang quản lý, audit hoặc người chịu trách nhiệm. Cách sửa: quyền có scope và thời hạn, khả năng thu hồi, audit, rà soát định kỳ; ngoại lệ nhạy cảm cần chủ sở hữu.

### 9.7. Lạm dụng opt-in để né việc sửa thiết kế nguy hiểm

Hiển thị cảnh báo “Bạn có chắc muốn tắt xác thực cho API này?” không biến một hành vi không được phép thành an toàn. Cách sửa: loại bỏ đường tắt không cần thiết; dùng giải pháp kỹ thuật đáp ứng nhu cầu thật mà vẫn giữ bất biến bảo mật.

## 10. Kiểm thử explicit opt-in như một bất biến

Kiểm thử nên tập trung vào **những tình huống hệ thống có thể vô tình bật hoặc giữ quyền nguy hiểm**.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Tạo tài nguyên mới, không truyền trường chia sẻ | Tài nguyên ở trạng thái riêng tư theo chính sách |
| Trường `action` thiếu, sai giá trị hoặc là chuỗi gần giống | Không kích hoạt; không phát sinh liên kết/quyền |
| Người dùng chọn xác nhận nhưng thiếu quyền trên tài nguyên | Từ chối, không đổi trạng thái |
| Người dùng có quyền nhưng tổ chức cấm chia sẻ công khai | Từ chối theo chính sách tổ chức |
| Yêu cầu trỏ đến tài nguyên tenant khác | Không lộ dữ liệu hoặc thay đổi quyền trên tài nguyên ấy |
| Thời hạn vượt giới hạn, không hợp lệ hoặc không được cung cấp khi bắt buộc | Từ chối hoặc dùng giá trị an toàn theo đặc tả |
| Dịch vụ quyền trả lỗi hoặc timeout | Không tự cho phép; báo lỗi phù hợp |
| Quyền đã bật bị thu hồi/hết hạn | Đường sử dụng quyền phải từ chối truy cập sau thời điểm hiệu lực |
| Client cũ, job nền, API phụ bỏ qua màn hình xác nhận | Không được vượt qua kiểm tra phía server |
| Giá trị biến môi trường là `"false"`, rỗng hoặc không tồn tại | Không bật tính năng tùy chọn nguy hiểm |
| Cấu hình bắt buộc bị thiếu tại thời điểm khởi động | Dừng an toàn hoặc từ chối thao tác liên quan |
| Bật thành công nhưng ghi audit cần thiết thất bại | Không cấp quyền mới nếu audit là điều kiện bắt buộc |

### Mẫu tiêu chí chấp nhận

```gherkin
Scenario: Không công khai khi người dùng không chủ động chọn
  Given một người dùng tạo tài liệu mới
  When request không chứa lựa chọn chia sẻ ngoài tổ chức
  Then tài liệu không thể được truy cập bằng liên kết công khai

Scenario: Opt-in không thay thế kiểm tra quyền
  Given người dùng A không có quyền tạo liên kết cho tài liệu B
  When A gửi đủ các trường xác nhận opt-in
  Then API từ chối
  And không tạo quyền hoặc liên kết mới cho tài liệu B

Scenario: Thiếu chính sách không làm mở quyền
  Given dịch vụ chính sách không thể xác minh quyền chia sẻ
  When một yêu cầu bật chia sẻ công khai được gửi
  Then hệ thống không tạo liên kết
  And trạng thái tài liệu vẫn được bảo vệ

Scenario: Quyền tạm thời hết hạn
  Given một liên kết xem tài liệu có thời điểm hết hạn T
  When một người dùng truy cập liên kết sau T
  Then đường truy cập từ chối, kể cả khi tác vụ dọn dẹp chưa chạy
```

Đối với test tích hợp, cần xác minh cả **không có tác dụng phụ**: không có liên kết được lưu, không có policy bị sửa, dữ liệu không bị xuất ra và không có bản sao công khai tại CDN/storage. Chỉ kiểm tra mã HTTP `403` trong khi quyền đã được tạo trước khi trả lỗi là chưa đủ.

## 11. Checklist đánh giá kiến trúc trước triển khai

Trước khi cho phép một thay đổi tăng quyền, tăng công khai hoặc nới biện pháp bảo vệ, nhóm thực hiện nên trả lời:

1. Tài sản và quyền mới được mở là gì? Rủi ro đối với tính bí mật, toàn vẹn và tính sẵn sàng ra sao?
2. Khi thiếu cấu hình, dữ liệu rỗng, hủy thao tác hoặc nâng cấp bản cũ, **mặc định an toàn** là gì?
3. Ai được quyền opt-in? Quyền có được kiểm tra trên đúng tài nguyên, tenant và hành động không?
4. Ý định bật được gửi dưới dạng gì? Server có yêu cầu và xác minh rõ ràng hay chỉ tin trạng thái UI?
5. Chức năng có thể bị giới hạn theo đối tượng, phạm vi, thời hạn và môi trường không?
6. Nếu nguồn chính sách, xác thực, audit hoặc lưu trữ thất bại, hành vi có được từ chối an toàn không?
7. Những đường phụ như batch, API cũ, tác vụ nền, cache, CDN hoặc storage có thể bỏ qua cơ chế không?
8. Người quản trị có thể xem ai bật, bật lúc nào, đang còn hiệu lực không và thu hồi như thế nào?
9. Có test cho tình huống thiếu opt-in, sai quyền, sai tenant, lỗi phụ thuộc, hết hạn và thu hồi không?
10. Tính năng nguy hiểm có thật sự cần tồn tại, hay có thiết kế thay thế giảm bề mặt tấn công?

Nếu chưa thể trả lời được, đừng mở mặc định để chờ “bổ sung bảo mật về sau”. Cần làm rõ hợp đồng bảo mật của tính năng ngay trong thiết kế.

## 12. Tình huống tự luyện

**Tình huống A — Cấu hình mạng.** Một sản phẩm có cờ `ALLOW_ALL_EGRESS` để gỡ lỗi. Nhóm vận hành đề xuất mặc định bật cờ ở môi trường staging và sao chép cấu hình sang production.

*Hướng phân tích:* cấu hình thử nghiệm không nên tạo quyền mở rộng ở production. Cần danh sách đích theo nhu cầu, nguồn cấu hình tin cậy, kiểm tra chính sách khi triển khai và từ chối cấu hình ngoài phạm vi cho phép. Một checkbox xác nhận không thay thế kiểm soát mạng.

**Tình huống B — Vai trò quản trị.** Khi người dùng tạo nhóm mới, ứng dụng mặc định cấp cho mọi thành viên quyền sửa và xóa tất cả tài nguyên.

*Hướng phân tích:* mặc định quyền ít nhất. Chỉ chủ thể có thẩm quyền mới được cấp thêm quyền cụ thể; xác nhận phải nêu rõ quyền nào, cho ai và trên phạm vi nào. Không tự áp dụng cho mọi nhóm mới khi chưa có chủ đích.

**Tình huống C — Log chẩn đoán.** Developer muốn bật ghi toàn bộ body request trong production để xử lý lỗi ngắt quãng.

*Hướng phân tích:* nguy cơ lộ token, dữ liệu cá nhân và bí mật. Ưu tiên log theo field được cho phép, masking, mã tương quan và chẩn đoán giới hạn. Nếu chính sách không cho ghi toàn bộ body, không tạo nút opt-in để vượt qua.

**Tình huống D — Chia sẻ công khai.** UI đã bỏ tick mặc định nhưng API vẫn hiểu `sharePublicly` thiếu thành `true` để tương thích ứng dụng di động cũ.

*Hướng phân tích:* secure default chưa đạt vì quyết định cuối cùng ở backend. Cần sửa contract API/migration, xử lý client cũ theo hướng an toàn, kiểm thử request thiếu trường và theo dõi quyền đã được mở trước đó.

## Ghi nhớ

- **Explicit opt-in** yêu cầu ý định bật riêng biệt, có phạm vi, từ đúng chủ thể; nó **không thay thế** xác thực, phân quyền và chính sách.
- **Không có quyết định cho phép rõ ràng thì không mở quyền.** Thiếu cấu hình, lỗi phụ thuộc hoặc hành động hủy phải dẫn đến trạng thái an toàn.
- Một lựa chọn nguy hiểm cần được giới hạn theo **tài nguyên, hành động, đối tượng, môi trường, thời hạn** và có thể thu hồi khi phù hợp.
- Backend, service, database và hạ tầng đều phải tôn trọng bất biến; kiểm soát ở UI một mình không đủ.
- Trước khi thiết kế công tắc “Bật nguy hiểm”, hãy cân nhắc **loại bỏ chức năng hoặc thiết kế đường thay thế an toàn hơn**.

Câu hỏi nên đặt ra khi review: **“Nếu không ai chủ động yêu cầu mở quyền, hoặc hệ thống không thể kiểm chứng yêu cầu ấy, có đường nào khiến quyền vẫn được cấp không?”** Nếu có, đó là điểm cần sửa trước khi triển khai.
