# Giữ cơ chế bảo mật đơn giản

## 1. Vì sao cơ chế bảo mật càng rối càng khó bảo vệ?

Một nền tảng học tập có API xem điểm, tải bảng điểm và xuất báo cáo. Ban đầu, mỗi API tự kiểm tra quyền bằng vài câu lệnh. Sau nhiều lần bổ sung tính năng, nhóm phát triển có những quy tắc như:

- API xem điểm kiểm tra `role === "teacher"`.
- API xuất CSV chấp nhận `teacher` hoặc `manager`, trừ một danh sách lớp đặc biệt.
- Endpoint tải tệp dùng `jobId` như bằng chứng truy cập, không kiểm tra lớp.
- Worker nền tin rằng mọi job trong hàng đợi đều đã được phân quyền.
- Khi policy service lỗi, một số endpoint từ chối, số khác dùng quyền cache vô thời hạn.
- Một cờ `skipPermissionCheck` được thêm vào để sửa nhanh sự cố vận hành.

Mỗi ngoại lệ từng có lý do riêng, nhưng **không còn một quy tắc rõ ràng để trả lời “ai được làm gì trên dữ liệu nào?”**. Reviewer phải đọc nhiều nơi, đoán thứ tự các điều kiện và kiểm tra những tổ hợp trạng thái ngày càng phức tạp. Một endpoint mới rất dễ quên một bước kiểm tra.

**Economy of mechanism** (nguyên tắc giữ cơ chế đơn giản) khuyến khích thiết kế cơ chế bảo mật **nhỏ gọn, rõ ràng, nhất quán và dễ phân tích**. Mỗi quy tắc nên có mục đích xác định; hạn chế nhánh đặc biệt, đường đi trùng lặp và cách xử lý khác nhau khi cùng một quyền được đánh giá.

Điều này **không có nghĩa** bỏ xác thực, chỉ giữ một tầng bảo vệ hoặc tự viết thuật toán bảo mật “cho gọn”. Mục tiêu là giảm **độ phức tạp không cần thiết** mà vẫn duy trì các bất biến bảo mật.

Bài học thuộc chương **Economy of mechanism** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Nó liên hệ trực tiếp với việc thiết kế theo **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy** và giảm **bề mặt tấn công** trước khi viết code.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao tính đơn giản giúp nâng cao khả năng kiểm tra và duy trì cơ chế bảo mật.
2. Nhận ra sự phức tạp nguy hiểm trong policy, vai trò, ngoại lệ, fallback, luồng xử lý và vận hành.
3. Thiết kế cơ chế ủy quyền thống nhất về ngữ nghĩa nhưng vẫn thực thi tại các ranh giới cần thiết.
4. So sánh phương án đơn giản với phương án “ít code nhưng bỏ kiểm soát”, kể cả các đánh đổi.
5. Dùng ma trận quyền, ca kiểm thử và bằng chứng cấu hình để chứng minh cơ chế mới không làm mở quyền.

## 2. Định nghĩa và phạm vi của economy of mechanism

Trong thiết kế bảo mật, **cơ chế** là cách hệ thống thực thi một chính sách hoặc điều kiện bảo vệ: xác thực, kiểm tra quyền, quản lý phiên, giới hạn truy cập dữ liệu, bảo vệ khóa, kiểm tra nguồn webhook, xử lý lỗi...

Nguyên tắc economy of mechanism đề nghị **giảm độ phức tạp của các cơ chế đó đến mức cần thiết để đạt mục tiêu**. Một cơ chế đơn giản thường có:

- **Đầu vào rõ ràng:** danh tính đã xác thực, hành động, tài nguyên và bối cảnh đã được xác minh.
- **Ít trạng thái khó hiểu:** không có nhiều cờ tạm, vai trò ngoại lệ hoặc quy tắc ẩn.
- **Kết quả có ý nghĩa rõ:** cho phép, từ chối và không thể xác minh không bị trộn lẫn.
- **Đường thực thi dễ theo dõi:** biết điểm nào ra quyết định và điểm nào thực thi.
- **Hành vi lỗi đã xác định:** timeout, dữ liệu thiếu hoặc cấu hình sai không làm mở quyền.
- **Bằng chứng kiểm chứng được:** mỗi yêu cầu và bất biến có thể biến thành ca kiểm thử.

### Đơn giản không đồng nghĩa với sơ sài

| Cách hiểu | Có phù hợp không? | Vì sao |
| --- | --- | --- |
| Dùng một cách đánh giá quyền nhất quán trên cùng loại tài nguyên | **Có** | Giảm sai khác ngữ nghĩa giữa các endpoint |
| Từ chối theo mặc định khi thiếu quyết định quyền đáng tin | **Có** | Ít ngoại lệ mơ hồ và an toàn khi lỗi |
| Ẩn nút quản trị thay vì kiểm tra quyền tại API | **Không** | Ít code backend hơn nhưng mất ranh giới bảo mật |
| Gộp toàn bộ quyền thành một vai trò `admin` | **Không** | Đơn giản tên gọi nhưng tăng đặc quyền không cần thiết |
| Chỉ kiểm tra một lần lúc đăng nhập rồi cho mọi thao tác | **Không** | Bỏ qua quyền theo tài nguyên và thay đổi quyền sau đăng nhập |
| Tự viết mật mã vì thư viện chuẩn “quá phức tạp” | **Không** | Giảm dòng code phụ thuộc nhưng tăng rủi ro và độ khó kiểm chứng |
| Loại bỏ route debug, cơ chế cũ không còn dùng và quyền thừa | **Có** | Giảm đường tương tác mà không mất chức năng cần thiết |

Tính đơn giản phải được đánh giá **trên toàn hệ thống**, không chỉ số dòng code. Một hàm `return true` là ngắn nhất nhưng có thể là cơ chế bảo mật tồi nhất.

## 3. Những loại phức tạp khiến bảo mật dễ sai

### 3.1. Phức tạp do nhiều nơi tự quyết định quyền

Nếu giao diện, API, worker và dịch vụ tải tệp mỗi nơi hiểu quyền khác nhau, hệ thống có thể tạo ra những điểm không nhất quán:

- UI ẩn nút xuất điểm nhưng API vẫn cho phép.
- API tạo job kiểm tra quyền, worker lại tin `tenantId` do client gửi.
- API tải tệp không kiểm tra lại quyền khi người dùng bị thu hồi phân công.

**Hướng xử lý:** thống nhất mô hình quyền và đặt điểm thực thi tại **mọi đường truy cập cần thiết**. Không nhầm “một định nghĩa chính sách” với “chỉ kiểm tra đúng một lần”.

### 3.2. Phức tạp do vai trò và ngoại lệ phát triển tự phát

Khi gặp nhu cầu mới, nhóm tạo thêm `teacherPlus`, `teacherPlusTemp`, `adminReadOnlyExceptA` hoặc thêm danh sách người dùng đặc biệt trong code. Số tổ hợp tăng, các quy tắc chồng nhau và rất khó xác định quyền hiệu lực.

**Hướng xử lý:** đặt tên quyền theo hành động, mô hình hóa quan hệ giữa principal và tài nguyên, phân biệt điều kiện nghiệp vụ với loại vai trò. Chỉ giữ ngoại lệ thật sự được chấp thuận và quy định lúc hết hạn.

### 3.3. Phức tạp do nhiều cờ bật/tắt ẩn

Các cờ như `legacyMode`, `skipAuth`, `allowOnError`, `temporaryAdmin` có thể thay đổi tính chất bảo mật mà không rõ ai được kích hoạt. Một cờ chỉ dành cho thử nghiệm có thể bị đưa lên production.

**Hướng xử lý:** loại bỏ đường bypass không cần thiết; kiểm soát cấu hình ở thời điểm build/triển khai; không để client tự bật cờ ảnh hưởng quyết định quyền.

### 3.4. Phức tạp do đường lỗi khác đường bình thường

Khi phụ thuộc timeout, hệ thống có thể đọc cache quyền cũ, dùng tenant mặc định, chuyển kho lưu trữ hoặc bỏ qua kiểm tra. Nếu mỗi nơi có fallback riêng, reviewer khó biết những bất biến nào còn được giữ.

**Hướng xử lý:** quy định tường minh hành vi `ALLOW`, `DENY` và `UNAVAILABLE`; xác định phần chức năng được phép chạy trong degraded mode và không mở quyền khi thiếu bằng chứng.

### 3.5. Phức tạp do tích hợp và cơ chế tự chế

Một cơ chế token tự thiết kế, trình kiểm tra chữ ký riêng hoặc cơ chế mã hóa không theo chuẩn có thể khó kiểm chứng hơn thư viện đáng tin cậy đã được đánh giá. Nhiều biến thể của cùng một giao thức cũng tăng gánh nặng bảo trì.

**Hướng xử lý:** sử dụng chuẩn và thư viện được duy trì phù hợp với bối cảnh; cấu hình đúng, kiểm thử đúng và chỉ giữ số chế độ cần thiết. Không tự cho rằng thư viện phổ biến tự động an toàn nếu dùng sai.

## 4. Bắt đầu từ bất biến bảo mật, không bắt đầu từ số dòng code

Trước khi đơn giản hóa, cần viết rõ những điều không được thay đổi. Với nền tảng học tập đa tenant:

1. Chỉ chủ thể có quyền hợp lệ mới được xem, xuất hoặc sửa dữ liệu theo **đúng tài nguyên và tenant**.
2. Quyền đọc, xuất, sửa và quản trị là các năng lực khác nhau, không tự bao hàm lẫn nhau.
3. Một ID, URL hoặc job tồn tại không tự chứng minh quyền truy cập.
4. Khi không xác minh được quyền, thao tác nhạy cảm không được mặc định cho phép.
5. Worker và tài khoản dịch vụ chỉ có quyền cần cho tác vụ, không tự nâng quyền.
6. Tệp nhạy cảm không công khai chỉ vì đi qua luồng xử lý khác hoặc fallback.

Nếu một phương án “đơn giản hóa” vi phạm bất kỳ điều nào, đó là **cắt bỏ kiểm soát**, không phải áp dụng economy of mechanism.

### Ma trận yêu cầu bảo vệ

| Principal | Hành động | Resource | Kết quả mong đợi |
| --- | --- | --- | --- |
| Học viên | Xem điểm của mình đã công bố | Bản ghi của chính mình | ALLOW |
| Học viên | Xem toàn bộ bảng điểm lớp | Bất kỳ lớp | DENY |
| Giảng viên A | Xuất bảng điểm lớp X đang phụ trách | Lớp X thuộc tenant A | ALLOW |
| Giảng viên A | Xuất lớp Y không phụ trách | Lớp Y, cùng tenant | DENY |
| Giảng viên A | Xuất bảng điểm tenant B | Lớp của tenant B | DENY |
| Worker xuất báo cáo | Đọc dữ liệu cần cho job đã xác minh | Phạm vi job hợp lệ | ALLOW trong phạm vi |
| Worker xuất báo cáo | Sửa điểm hoặc quản lý IAM | Dữ liệu/người dùng bất kỳ | DENY |

Ma trận này giúp giới hạn số trường hợp policy phải mô tả và làm rõ ca kiểm thử cần tồn tại. Không cần một ngoại lệ mới mỗi khi có người dùng; có thể sử dụng **quan hệ người dùng–lớp** và một hành động đã được định nghĩa rõ.

## 5. Thiết kế một chính sách dễ hiểu và một đường thực thi nhất quán

### 5.1. Phân biệt nơi ra quyết định với nơi chặn yêu cầu

Có hai trách nhiệm:

- **Policy Decision Point (PDP):** đánh giá danh tính, hành động, tài nguyên và bối cảnh để trả quyết định.
- **Policy Enforcement Point (PEP):** chặn hoặc cho phép thao tác theo quyết định đó tại điểm truy cập thực tế.

Một chính sách tập trung về **ngữ nghĩa** có thể được thực thi tại nhiều điểm: API xem điểm, API tạo job, API tải báo cáo, worker và lớp dữ liệu. Như vậy không phải mỗi nơi sáng tạo một phiên bản quyền riêng.

```mermaid
flowchart LR
    UI["Client"] --> A["API: enforcement"]
    A --> P["Policy decision: actor + action + resource + context"]
    A --> Q[("Queue job có phạm vi")]
    Q --> W["Worker: enforcement của job"]
    W --> P
    W --> D[("Dữ liệu giới hạn theo tenant")]
    UI --> T["API tải: enforcement"]
    T --> P
    T --> O[("Kho báo cáo private")]
```

Không nên hiểu sơ đồ này là luôn phải gọi một dịch vụ chính sách qua mạng cho mọi request. Một hệ thống nhỏ có thể dùng thư viện chính sách trong ứng dụng; hệ thống lớn có thể chọn thành phần riêng. **Tiêu chí là nhất quán, có thể kiểm thử, xử lý lỗi an toàn và phù hợp yêu cầu sẵn sàng**.

### 5.2. Một hợp đồng quyết định rõ ràng

Ví dụ hợp đồng:

```text
Input:
  subject: danh tính đã xác thực
  action: tên hành động thuộc danh mục được định nghĩa
  resource: đối tượng tìm từ nguồn tin cậy
  context: tenant, phân công, trạng thái nghiệp vụ, thời gian

Output:
  ALLOW: có đủ bằng chứng và đúng chính sách
  DENY: chính sách từ chối
  UNAVAILABLE: không xác minh được quyết định

Enforcement:
  Chỉ ALLOW mới thực hiện thao tác nhạy cảm.
```

Cách này loại bỏ việc dùng `null`, `undefined` hoặc một exception mơ hồ như một cách khác để nói “được phép”. Phân biệt `DENY` với `UNAVAILABLE` cũng giúp vận hành xử lý nguyên nhân đúng mà không đổi ranh giới bảo mật.

## 6. Ví dụ TypeScript: trước và sau khi đơn giản hóa

### 6.1. Đường kiểm tra quyền dễ gây sai

```ts
// PHẢN VÍ DỤ: các trường và quyền chưa được xác minh đúng.
async function unsafeCanExport(req: Request): Promise<boolean> {
  if (req.user?.role === "admin") return true;
  if (req.query.override === "yes") return true;
  if (req.user?.role === "teacher") {
    return req.body.tenantId === req.user.tenantId;
  }
  try {
    return await legacyPolicy.check(req.user, req.params.courseId);
  } catch {
    return true; // timeout biến thành quyền
  }
}
```

Đoạn phản ví dụ có nhiều lỗi độc lập: dùng vai trò toàn cục để bỏ qua quyền theo tài nguyên, tin cờ do client gửi, tin `tenantId` trong body, và coi lỗi kiểm tra quyền là cho phép. Nó ngắn nhưng **khó lập luận đúng** vì các nhánh không theo một bất biến chung.

### 6.2. Luồng kiểm tra rõ nguồn dữ liệu và trạng thái quyết định

```ts
// Pseudocode: chưa phải ứng dụng hoàn chỉnh.
type Decision = "ALLOW" | "DENY" | "UNAVAILABLE";

async function exportGrades(req: Request, res: Response) {
  const actor = requireAuthenticatedPrincipal(req);
  if (!actor) return res.sendStatus(401);

  // Tài nguyên được tra cứu trong tenant đã xác thực.
  const course = await courses.findInTenant(
    actor.tenantId,
    req.params.courseId
  );
  if (!course) return res.sendStatus(404);

  const decision: Decision = await policy.evaluate({
    subjectId: actor.id,
    tenantId: actor.tenantId,
    action: "grades.export",
    resourceType: "course",
    resourceId: course.id
  });

  if (decision === "DENY") return res.sendStatus(403);
  if (decision !== "ALLOW") return res.sendStatus(503);

  const job = await jobs.create({
    requestedBy: actor.id,
    tenantId: actor.tenantId,
    courseId: course.id
  });
  return res.status(202).json({ jobId: job.id });
}
```

Trong hệ thống thật, cần xử lý lỗi tra cứu tài nguyên và ngoại lệ của `policy.evaluate` thành trạng thái không cấp quyền, không để exception dẫn tới một đường tiếp tục thao tác. Ví dụ trên giả định thành phần chính sách đã chuẩn hóa lỗi thành `UNAVAILABLE`. Cần kiểm chứng thêm việc ghi job và đưa vào hàng đợi, kiểm soát job trùng, giới hạn quyền worker và kiểm tra lại tại đường tải.

**Đơn giản về ngữ nghĩa** nằm ở chỗ:

1. Quyền được hỏi dưới dạng cùng một bộ `actor–action–resource–context`.
2. Không có cờ bypass do client điều khiển.
3. Tenant lấy từ ngữ cảnh đáng tin; không tự chọn tenant dự phòng.
4. Chỉ quyết định `ALLOW` mới mở đường tạo báo cáo.
5. Các điều kiện của lớp và quan hệ giảng dạy thuộc một chính sách có thể kiểm thử, không nhân bản thành nhiều `if`.

### 6.3. Tránh biến “chính sách thống nhất” thành một điểm mù

Nếu API chỉ gọi `policy.evaluate` nhưng quên truyền trạng thái phân công hoặc resource ID, chính sách vẫn có thể đánh giá sai. Nếu API tải không gọi kiểm tra quyền, chính sách đúng cũng không giúp được. Vì vậy phải có hợp đồng đầu vào, kiểm thử tích hợp và đánh giá các đường truy cập.

Một dịch vụ chính sách tập trung còn có thể là **điểm lỗi chung**. Cần thiết kế độ sẵn sàng, timeout, giám sát, cấu hình dự phòng có bằng chứng và trạng thái fail-secure; không giải quyết bằng `catch { return true; }`.

## 7. Làm đơn giản quyền mà không làm quyền rộng hơn

### 7.1. Không tạo một vai trò cho mọi ngoại lệ

Giả sử tổ chức có 100 lớp và 60 giảng viên. Nếu tạo vai trò riêng cho mọi tổ hợp người–lớp, số chính sách sẽ khó quản lý. Có thể dùng:

```text
role = TEACHER
AND action = grades.export
AND teacher đang được phân công resource.courseId
AND principal.tenantId = resource.tenantId
```

Đây là một quy tắc dễ giải thích. Quan hệ được lưu ở nguồn có thẩm quyền, và khi phân công thay đổi thì quyền cũng được cập nhật theo chính sách. Không phải cứ ít role hơn là tốt; quan trọng là **không tạo các vai trò quá rộng hoặc ngoại lệ khó hiểu**.

### 7.2. Tách quyền theo hành động

Thay vì `grades.all`, có thể dùng `grades.viewOwn`, `grades.viewClass`, `grades.export`, `grades.edit`, `grades.approve`. Mỗi hành động có một ngữ nghĩa duy nhất và giới hạn tài nguyên rõ ràng.

Tuy nhiên, cũng không nên tạo hàng nghìn quyền gần giống nhau mà không có giá trị nghiệp vụ. Hãy chọn mức chi tiết có thể giải thích, vận hành và kiểm thử.

### 7.3. Quyền tạm thời phải có đường hết hạn đơn giản

Một quyền cấp để hỗ trợ sự cố nên có chủ sở hữu, thời hạn và cơ chế thu hồi. Tránh cờ đặc biệt “bật tạm” nhưng không ai biết còn dùng hay không. Nếu cần break-glass, thiết kế riêng cơ chế có xác thực mạnh, giới hạn phạm vi và kiểm toán; không trộn nó với quyền thường ngày.

## 8. Tính đơn giản và phòng vệ chiều sâu có mâu thuẫn không?

**Không nhất thiết.** Economy of mechanism tránh độ phức tạp thừa; defense in depth đặt nhiều lớp bảo vệ có giá trị độc lập. Hai nguyên tắc có thể bổ sung cho nhau.

Ví dụ với dữ liệu bảng điểm:

| Lớp bảo vệ | Vai trò | Vì sao không phải trùng lặp vô ích |
| --- | --- | --- |
| API kiểm tra quyền trên lớp | Ngăn người dùng yêu cầu tài nguyên ngoài phạm vi | Thực thi chính sách nghiệp vụ tại điểm vào |
| Truy vấn luôn ràng buộc tenant | Giảm tác động khi một đường API kiểm tra sai | Giới hạn dữ liệu tại ranh giới lưu trữ |
| Worker dùng tài khoản chỉ đọc | Ngăn worker sửa dữ liệu hoặc cấp quyền | Giảm blast radius khi thành phần nền bị chiếm |
| Kho tệp riêng tư | Ngăn truy cập trực tiếp qua URL công khai | Bảo vệ đường truy cập nằm ngoài API tạo job |
| Theo dõi yêu cầu xuất bất thường | Phát hiện lạm dụng còn lọt qua các lớp phòng ngừa | Hỗ trợ ứng cứu, không thay thế kiểm tra quyền |

Cần tránh hai bộ lọc chỉ sao chép cùng một giả định sai, chẳng hạn đều lấy `tenantId` từ client mà không xác minh. Lớp bổ sung chỉ có giá trị khi nó **giảm được một kịch bản lỗi hoặc lạm dụng cụ thể**.

**Nguyên tắc thực hành:** giảm số **cách hiểu chính sách**, không nhất thiết giảm số **điểm áp dụng kiểm soát**.

## 9. Giữ đơn giản cả khi lỗi và khi vận hành

Một cơ chế bảo mật được xem là dễ kiểm chứng khi trạng thái lỗi của nó rõ ràng:

| Tình huống | Phản ứng cần thiết | Điều nên tránh |
| --- | --- | --- |
| Không xác thực được người gọi | Không tạo danh tính có quyền | Giả định đã đăng nhập vì header hiện diện |
| Không tìm được tài nguyên trong tenant | Không trả dữ liệu | Tìm toàn cục để “thử lại” |
| Policy service timeout | Không thực thi hành động nhạy cảm | Coi timeout là `ALLOW` |
| Thiếu cấu hình role/action | Mặc định từ chối, ghi nhận lỗi cấu hình | Gán `admin` hoặc role rộng làm mặc định |
| Cache quyền hết hạn | Đánh giá theo chính sách độ mới và thu hồi | Kéo dài `ALLOW` vô hạn |
| Job thiếu phạm vi tài nguyên | Từ chối/cách ly job trước khi đọc dữ liệu | Worker dùng quyền toàn cục và đoán tenant |
| Kho tệp private bị lỗi | Không thay bằng đường tải public | “Mở tạm” bucket để phục vụ người dùng |

Về vận hành, một chính sách đơn giản cũng cần **chủ sở hữu, cách thay đổi và kiểm soát phiên bản**. Nếu nhóm phải sửa quyền trực tiếp trên production bằng tay, có nhiều quy tắc không ghi lại, thì kiến trúc vẫn phức tạp dù code ngắn.

### Tránh quá tải cơ chế khi xảy ra sự cố

Một policy service tập trung có thể cần nhiều instance, giám sát và phương án phục hồi. Thêm dự phòng là hợp lý nếu giảm rủi ro không khả dụng; nhưng mỗi đường fallback phải giữ đúng bất biến và có kiểm thử riêng. Không có lợi ích bảo mật khi thêm nhiều nhánh xử lý không ai hiểu hoặc không thể mô phỏng lỗi.

## 10. Case study: đơn giản hóa luồng xuất báo cáo đa tenant

### 10.1. Thiết kế ban đầu

Nền tảng học tập triển khai:

- `POST /courses/:id/exports` dùng role chung để kiểm tra.
- `GET /exports/:id/download` tin rằng người có `jobId` được tải.
- Worker đọc `tenantId` từ payload và kết nối CSDL bằng tài khoản mạnh.
- Có ba bảng ngoại lệ để giải quyết các yêu cầu “quản trị đặc biệt”.
- Khi policy service lỗi, API dùng cache không giới hạn thời gian.

Nhóm gặp một lỗi: giảng viên không còn phụ trách lớp vẫn có thể tải một báo cáo đã tạo. Cách sửa tạm là thêm điều kiện vào endpoint tải; nhưng điều kiện mới lại khác với quy tắc ở API tạo job.

### 10.2. Thiết kế đề xuất

1. Xác định **một tập quyền nghiệp vụ rõ ràng**: `grades.export`, `grades.download`, `grades.view`, `grades.edit`.
2. Dùng một mô hình chính sách `principal–action–resource–tenant–relation`, trong đó phân công lớp lấy từ nguồn có thẩm quyền.
3. Tất cả API đọc hoặc tạo quyền trên báo cáo phải áp dụng chính sách theo đúng tài nguyên.
4. Job lưu `requestedBy`, `courseId`, `tenantId` do máy chủ xác định; worker xác minh job và giới hạn truy vấn theo phạm vi đã cấp.
5. Worker có danh tính riêng, quyền DB/kho tệp nhỏ nhất cần thiết; không được sửa điểm hoặc công bố bucket.
6. Xóa cờ bypass và cơ chế cache `ALLOW` vô thời hạn; nếu cần cache, thiết kế TTL, phạm vi và chính sách thu hồi rõ ràng.
7. Các ngoại lệ quản trị thực sự cần thiết được mô hình hóa như quyền riêng có thời hạn, kiểm toán và chủ sở hữu.

```mermaid
sequenceDiagram
    participant U as Giảng viên
    participant A as API tạo job
    participant P as Chính sách quyền
    participant W as Worker
    participant T as API tải
    U->>A: Yêu cầu xuất lớp X
    A->>P: export(actor, X, tenant)
    P-->>A: ALLOW / DENY / UNAVAILABLE
    A-->>U: Chỉ ALLOW mới trả jobId
    A->>W: Job có phạm vi được xác minh
    W->>P: Kiểm tra yêu cầu nếu chính sách đòi tái xác minh
    Note over W: Chỉ đọc trong phạm vi, ghi tệp private
    U->>T: Tải jobId
    T->>P: download(actor, job, dữ liệu gốc)
    P-->>T: Quyết định hiện hành
    T-->>U: Tệp hoặc từ chối
```

Đây là **sơ đồ ý định thiết kế**. API tải, worker và chính sách cần được triển khai với cơ chế xác minh và lỗi phù hợp; tên job không tự là giấy phép tải. Cách tái xác minh trước khi worker tạo báo cáo phải dựa trên chính sách thu hồi quyền và yêu cầu độ nhất quán của nghiệp vụ.

### 10.3. Những gì được đơn giản hóa

| Trước | Sau | Điều được cải thiện |
| --- | --- | --- |
| Nhiều nơi tự suy diễn role và tenant | Một hợp đồng quyết định theo tài nguyên/tenant | Ít quy tắc mâu thuẫn |
| `jobId` thay cho quyền tải | Đường tải đánh giá quyền trên job/dữ liệu gốc | Dễ chỉ rõ bất biến |
| Worker tin payload tự do | Job được ràng buộc phạm vi; quyền worker hẹp | Giảm trạng thái và tác động khi lỗi |
| Nhiều cờ và bảng ngoại lệ không hạn | Ngoại lệ có owner, thời hạn và điều kiện cụ thể | Dễ review và thu hồi |
| Timeout dẫn đến dùng `ALLOW` cũ vô hạn | `UNAVAILABLE` có hành vi xác định | Tránh mở quyền vì lỗi |

**Đánh đổi:** chính sách thống nhất có thể đòi hỏi thay đổi nhiều endpoint và đầu tư vào kiểm thử/quan sát; policy service tập trung cần thiết kế khả dụng. Đó là chi phí hợp lý nếu hệ thống giảm được rủi ro cấp quyền không nhất quán, nhưng phải được ghi trong quyết định kiến trúc.

## 11. Đơn giản hóa an toàn theo từng bước

Không nên thay toàn bộ logic quyền trong một lần mà không có bằng chứng tương đương. Một quá trình chuyển đổi có thể gồm:

1. **Kiểm kê hành vi hiện có:** endpoint, worker, role, nhánh bypass, cache, fallback và đường tải. Ghi rõ đường nào thực sự được sử dụng.
2. **Xác định hành vi mong muốn:** dựa trên ma trận nghiệp vụ và bất biến bảo mật, không tự coi toàn bộ hành vi cũ là đúng.
3. **Tạo mô hình policy thống nhất:** đặt tên action, resource, tenant, quan hệ và kết quả lỗi.
4. **Viết kiểm thử song song:** ca cho phép, ca từ chối, chéo tenant, thu hồi quyền và lỗi phụ thuộc.
5. **Chuyển từng đường thực thi:** endpoint tạo job, worker, API tải, batch/export và công cụ quản trị.
6. **Đối chiếu quyết định cũ/mới trong môi trường kiểm soát:** phát hiện bất đồng; điều tra trước khi thay đổi đường thực thi thật.
7. **Loại bỏ đường cũ và cờ bypass:** tránh để hai cơ chế tồn tại vô hạn vì “đề phòng”.
8. **Kiểm chứng quyền hiệu lực sau triển khai:** bao gồm IAM, cơ sở dữ liệu, kho tệp, token/cache và cấu hình môi trường.

### Đừng dùng shadow mode để mở quyền

Có thể ghi lại kết quả từ cơ chế policy mới trong môi trường thử hoặc ở chế độ quan sát để so sánh với đường cũ. Nhưng phải xử lý dữ liệu nhạy cảm an toàn và **không cho phép cơ chế yếu hơn quyết định truy cập chỉ vì đang chuyển đổi**. Những bất đồng cần có người phụ trách giải thích.

### Tách lỗi logic khỏi thay đổi hợp lệ

Nếu cơ chế cũ cho phép giảng viên xuất lớp không phụ trách và cơ chế mới từ chối, đó có thể là **sửa lỗ hổng**, không phải hồi quy tính năng. Ngược lại, nếu cơ chế mới từ chối tất cả giảng viên hợp lệ, nhóm cần xem lại ma trận quyền. Cần đánh giá từng khác biệt theo yêu cầu nghiệp vụ đã được phê duyệt.

## 12. Kiểm chứng: cơ chế có thực sự đơn giản và đúng không?

### 12.1. Kiểm thử bất biến trên từng đường truy cập

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Giảng viên xuất lớp đang phụ trách | ALLOW; job gắn đúng tenant/lớp |
| Giảng viên thay `courseId` sang lớp khác cùng tenant | DENY; không tạo job |
| Giảng viên tenant A dùng ID lớp tenant B | Không đọc/xuất dữ liệu tenant B |
| Học viên gọi API xuất báo cáo | DENY, kể cả khi giao diện không có nút |
| Người dùng biết `jobId` của người khác | Không tải tệp hoặc xem dữ liệu |
| Người dùng mất quyền sau khi job tạo | Hành vi tải phù hợp chính sách thu hồi hiện hành |
| Worker cố sửa điểm hoặc cấp quyền | Bị từ chối ở DB/IAM thực tế |
| Dịch vụ quyền timeout hoặc trả dữ liệu lạ | Không tạo job hay trả dữ liệu nhạy cảm |
| Tài nguyên không có rule hoặc role không biết | Mặc định từ chối |
| Endpoint cũ, batch hoặc công cụ nội bộ | Không được vượt qua chính sách trên cùng tài nguyên |

**Quan trọng:** mỗi ca từ chối phải kiểm tra **tác dụng phụ**, không chỉ HTTP status. API trả `403` nhưng đã tạo báo cáo hoặc phát sự kiện chứa dữ liệu là thất bại.

### 12.2. Kiểm thử quyết định dạng bảng

```ts
// Pseudocode kiểm thử policy; fixture thể hiện quan hệ thật.
const cases = [
  { actor: "teacherA", action: "grades.export", course: "A-X", expected: "ALLOW" },
  { actor: "teacherA", action: "grades.export", course: "A-Y", expected: "DENY" },
  { actor: "teacherA", action: "grades.export", course: "B-Z", expected: "DENY" },
  { actor: "studentA", action: "grades.export", course: "A-X", expected: "DENY" },
  { actor: "teacherA", action: "grades.edit", course: "A-X", expected: "DENY" }
];

for (const c of cases) {
  it("đánh giá đúng policy với mỗi tổ hợp đã định nghĩa", async () => {
    const actual = await evaluateScenario(c.actor, c.action, c.course);
    expect(actual).toBe(c.expected);
  });
}
```

Kiểm thử bảng giúp policy dễ đọc và ít trùng lặp, nhưng không thay thế kiểm thử tích hợp ở API/worker hoặc việc kiểm tra quyền thực tế trong hạ tầng. Với kết quả quyền phức tạp, có thể mở rộng test theo trạng thái phân công, phiên hết hạn và điều kiện dữ liệu.

### 12.3. Kiểm thử trạng thái lỗi và đường dự phòng

Thử `timeout`, `500`, `null`, cấu hình thiếu, cache hết hạn, job cũ và quyền bị thu hồi. Khi có một đường dự phòng được phê duyệt, xác minh nó vẫn giới hạn đúng phạm vi/TTL; không lấy kết quả cache vô hạn làm bằng chứng quyền hợp lệ.

### 12.4. Kiểm tra tại ranh giới tin cậy

Test chức năng chính sách không phát hiện được toàn bộ lỗi cấu hình ở bucket, IAM hoặc cơ sở dữ liệu. Cần kiểm tra quyền hiệu lực bằng danh tính workload phù hợp trong môi trường thử nghiệm và kiểm tra điểm vào production theo quy trình cho phép.

## 13. Đo độ phức tạp để phục vụ quyết định, không chạy theo số đẹp

Một số chỉ báo giúp nhóm phát hiện cơ chế đang khó quản lý:

| Chỉ báo | Dấu hiệu cần xem lại | Giới hạn của chỉ báo |
| --- | --- | --- |
| Số nơi tự triển khai logic quyền | Mỗi endpoint tự định nghĩa quy tắc khác nhau | Nhiều PEP có thể đúng nếu cùng dùng ngữ nghĩa policy |
| Số cờ bypass và ngoại lệ | Có nhánh `skipAuth`, `allowOnError`, danh sách quyền đặc biệt | Một ngoại lệ cần thiết vẫn có thể hợp lệ nếu được quản lý |
| Số vai trò và chính sách chồng nhau | Khó lý giải quyền thực tế của một tài khoản | Nhiều vai trò có thể hợp lý trong nghiệp vụ phức tạp |
| Số đường fallback liên quan tới quyền | Quyền thay đổi theo timeout, cache và nguồn dữ liệu phụ | Dự phòng cần thiết vẫn phải được thiết kế và thử nghiệm |
| Thời gian trả lời “vì sao được phép?” | Không truy vết được từ quyền tới tài nguyên | Thời gian phụ thuộc công cụ và hiểu biết nhóm |
| Phạm vi test đối với bất biến | Thiếu ca chéo tenant, thu hồi hoặc đường tải | Tỷ lệ test cao chưa chứng minh đúng nếu test hời hợt |
| Quyền thừa của workload | Service có `*` hoặc tài khoản dùng chung quá mạnh | Chỉ đọc policy chưa chắc phản ánh quyền hiệu lực |

Một thiết kế tốt là thiết kế mà reviewer có thể trả lời: **vì sao được phép, vì sao bị từ chối, điều gì xảy ra khi lỗi và kiểm chứng ở đâu?** Nếu để trả lời phải lần theo nhiều nhánh và ngoại lệ không có owner, đó là dấu hiệu cần đơn giản hóa.

## 14. Những sai lầm thường gặp

**“Cơ chế đơn giản tức là chỉ cần xác thực.”** Đăng nhập thành công chưa chứng minh người gọi có quyền với tài nguyên. Bỏ phân quyền để giảm code làm tăng rủi ro.

**“Gom hết vào một vai trò admin là dễ quản lý.”** Điều này làm mất đặc quyền tối thiểu, mở rộng tác động nếu tài khoản bị lộ và che giấu nhu cầu thực tế.

**“Chỉ cần kiểm tra quyền một lần ở gateway.”** Gateway có thể xác thực và áp dụng kiểm soát chung, nhưng không luôn biết quan hệ sở hữu lớp, trạng thái bài nộp hoặc quyền trên từng bản ghi; API nghiệp vụ vẫn phải thực thi phù hợp.

**“Có một policy service là đủ.”** Nếu worker, tải tệp hay API cũ có thể bỏ qua PEP, chính sách đúng vẫn không ngăn truy cập sai.

**“Nhiều lớp bảo vệ là phức tạp thừa.”** Các lớp khác nhau có thể giảm những rủi ro độc lập. Cần bỏ trùng lặp vô ích, không bỏ phòng vệ chiều sâu có giá trị.

**“Dùng một thư viện chuẩn là tự an toàn.”** Thư viện cần được cấu hình đúng, cập nhật, giới hạn phạm vi và kiểm thử. Đơn giản hóa tích hợp không miễn trừ việc hiểu hợp đồng bảo mật.

**“Cho phép khi policy lỗi giúp hệ thống ổn định hơn.”** Đây là fail-open có thể làm mất kiểm soát. Nên xử lý độ sẵn sàng của thành phần quyền mà không tự cấp quyền sai.

**“Xóa mọi ngoại lệ là tốt.”** Có ngoại lệ hợp lệ như hỗ trợ khẩn cấp hoặc yêu cầu pháp lý. Cần mô hình hóa minh bạch, giới hạn và kiểm toán thay vì giấu trong các cờ không được quản lý.

## 15. Bài tập thực hành: đánh giá một cơ chế phân quyền nhiều ngoại lệ

**Bối cảnh:** Một nền tảng có API tải bài nộp, API xuất điểm và webhook chấm bài. Nhóm đề xuất:

```text
Nếu role == admin: cho phép tất cả.
Nếu role == teacher và courseId cùng tenantId trong request: cho phép.
Nếu request có header X-Internal: bỏ qua kiểm tra quyền.
Nếu policy service lỗi: dùng ALLOW mới nhất trong cache, không giới hạn thời gian.
Nếu là worker: tin toàn bộ courseId và tenantId của job.
Nếu dùng đường /download-legacy: chỉ cần jobId.
```

**Yêu cầu:**

1. Tìm ít nhất năm giả định hoặc ngoại lệ khiến cơ chế khó kiểm chứng.
2. Viết lại bất biến quyền cho hai hành động `grades.export` và `submission.download`.
3. Đề xuất một hợp đồng chính sách chung và xác định những điểm bắt buộc thực thi.
4. Chỉ ra các lớp phòng vệ chiều sâu phải giữ lại, dù cần đơn giản hóa.
5. Viết sáu ca kiểm thử, gồm tình huống chéo tenant, quyền bị thu hồi và lỗi phụ thuộc.

### Hướng giải tham khảo

**Những điểm cần loại bỏ hoặc sửa:** role admin toàn cục không có giới hạn rõ, `tenantId` tin từ client, header `X-Internal` có thể giả mạo, cache `ALLOW` vô hạn, worker tin payload chưa xác minh và đường legacy bỏ qua quyền tải. Tất cả tạo ra nhiều ý nghĩa “được phép” không nhất quán.

**Bất biến:** chỉ được xuất dữ liệu lớp khi có quyền `grades.export` trên lớp thuộc đúng tenant và quan hệ phân công hợp lệ; chỉ được tải bài nộp khi quyền `submission.download` trên tài nguyên cụ thể còn hiệu lực. Quyền admin hoặc hỗ trợ đặc biệt phải có scope và điều kiện riêng.

**Hợp đồng chung:** đánh giá `subject–action–resource–context` từ nguồn tin cậy; trả `ALLOW/DENY/UNAVAILABLE`; chỉ `ALLOW` cho thao tác nhạy cảm. Điểm thực thi gồm API xuất, API tải, API cũ còn tồn tại, worker và quyền kho tệp/dữ liệu.

**Giữ các lớp có ích:** truy vấn giới hạn tenant, bucket riêng tư, worker quyền hẹp, xác minh nguồn webhook và giám sát truy cập bất thường. Đây là những lớp có chức năng bổ sung chứ không phải các bản sao tùy ý của một `if`.

**Kiểm thử:** giảng viên xuất lớp mình; giảng viên xuất lớp khác cùng tenant bị từ chối; người tenant A không tải được tài nguyên tenant B; yêu cầu tự thêm header `X-Internal` không nâng quyền; quyền bị thu hồi dẫn đến từ chối theo chính sách; timeout policy không tạo/tải dữ liệu. Bổ sung kiểm thử đường legacy và worker sửa điểm bị từ chối.

## 16. Checklist review cơ chế bảo mật

- [ ] Cơ chế có mục tiêu bảo vệ và bất biến rõ ràng, không chỉ “ít code”?
- [ ] Input để ra quyết định lấy từ nguồn đáng tin, không từ trường tự khai của client?
- [ ] Các action, resource, tenant, quan hệ và trạng thái được biểu diễn nhất quán?
- [ ] Có một cách giải thích chính sách chung cho mọi đường tới cùng loại tài sản?
- [ ] Mỗi đường API, worker, tải tệp và tích hợp đều có điểm thực thi kiểm soát phù hợp?
- [ ] Quyền được giới hạn theo hành động, tài nguyên, thời gian và môi trường?
- [ ] Quyết định `ALLOW`, `DENY` và `UNAVAILABLE` có ngữ nghĩa riêng, xử lý lỗi an toàn?
- [ ] Có các cờ bypass, role ngoại lệ hoặc cache vô thời hạn cần loại bỏ hay quản lý rõ?
- [ ] Đã cân nhắc dùng chuẩn/thư viện được duy trì thay vì tự tạo cơ chế nhạy cảm?
- [ ] Các lớp phòng vệ còn lại có tác dụng độc lập, không chỉ lặp cùng giả định sai?
- [ ] Có test cho phép và từ chối, chéo tenant, thu hồi, phụ thuộc lỗi và tác dụng phụ?
- [ ] Quyền thực tế tại DB/IAM/kho tệp và cấu hình triển khai có được kiểm chứng?
- [ ] Mỗi ngoại lệ hợp lệ có owner, lý do, thời hạn và trigger xem xét lại?
- [ ] Quyết định đơn giản hóa có ghi đánh đổi, rủi ro còn lại và kế hoạch chuyển đổi?

## 17. Điểm cần ghi nhớ

**Giữ cơ chế bảo mật đơn giản** nghĩa là giảm sự phân nhánh, trùng lặp và ngoại lệ không cần thiết để hệ thống dễ **hiểu, thực thi, kiểm thử và duy trì**. Đơn giản phải bắt đầu từ những bất biến không được vi phạm, rồi dùng chính sách nhất quán, nguồn dữ liệu đáng tin, trạng thái lỗi rõ ràng và quyền tối thiểu ở đúng ranh giới. Không hy sinh phân quyền hoặc phòng vệ chiều sâu để rút ngắn code. Một thiết kế tốt cho phép nhóm trả lời chính xác **ai được làm gì, trên tài nguyên nào, vì sao được phép, khi lỗi thì sao và bằng chứng kiểm chứng nằm ở đâu** trước khi đưa hệ thống vào production.
