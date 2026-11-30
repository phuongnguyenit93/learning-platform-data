# Nguyên tắc xây dựng hệ thống tôn trọng quyền riêng tư

> **Chương:** Định hướng quyền riêng tư  
> **Phạm vi:** Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, thực thi quyền của chủ thể dữ liệu, thiết kế bảo vệ quyền riêng tư ngay từ đầu (Privacy by Design), quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao quyền riêng tư phải được xem là yêu cầu thiết kế của sản phẩm và hệ thống, thay vì chỉ là một thông báo chính sách.
2. Áp dụng các nguyên tắc **giới hạn mục đích, tối thiểu hóa dữ liệu, minh bạch, quyền kiểm soát, giới hạn lưu giữ và trách nhiệm giải trình** vào quyết định kỹ thuật.
3. Nhận diện dữ liệu cá nhân và đường đi của dữ liệu qua các thành phần hệ thống, kể cả nhật ký, bản sao lưu và nhà cung cấp bên ngoài.
4. Thiết kế quy trình thu thập, chia sẻ, truy cập, chỉnh sửa và xóa dữ liệu có thể kiểm chứng được.
5. Biết khi nào nên thực hiện đánh giá tác động quyền riêng tư và cách chuyển rủi ro thành yêu cầu kỹ thuật cụ thể.

## 1. Hệ thống tôn trọng quyền riêng tư là gì?

Một hệ thống tôn trọng quyền riêng tư cho phép tổ chức thực hiện một **mục đích rõ ràng, phù hợp** mà vẫn hạn chế việc thu thập, sử dụng, tiết lộ và lưu giữ thông tin về con người. Người dùng có thể hiểu dữ liệu của họ được xử lý thế nào và thực hiện các quyền tương ứng; đội ngũ vận hành có thể giải thích, chứng minh và điều chỉnh cách xử lý đó.

**Dữ liệu cá nhân** không chỉ là họ tên, số điện thoại, địa chỉ hay số giấy tờ. Tùy ngữ cảnh, nó còn bao gồm mã tài khoản, định danh thiết bị, địa chỉ IP, vị trí, lịch sử hành vi và các suy luận hoặc tổ hợp thông tin có thể xác định hay liên hệ đến một người. Dữ liệu đã được mã hóa hoặc thay bằng mã định danh vẫn có thể là dữ liệu cá nhân nếu còn khả năng liên kết ngược tới chủ thể.

Quyền riêng tư và an toàn thông tin có liên hệ mật thiết nhưng không đồng nhất:

| Câu hỏi | An toàn thông tin | Quyền riêng tư |
| --- | --- | --- |
| Trọng tâm | Ngăn truy cập, thay đổi, phá hủy hay tiết lộ trái phép | Bảo đảm dữ liệu cá nhân được xử lý đúng mục đích, cần thiết, công bằng và có thể giải trình |
| Ví dụ vấn đề | Người lạ đánh cắp cơ sở dữ liệu | Doanh nghiệp tự thu thập ngày sinh dù chức năng không cần, rồi dùng để quảng cáo ngoài mục đích đã thông báo |
| Biện pháp đặc trưng | Phân quyền, mã hóa, sao lưu, giám sát | Giảm trường dữ liệu, giới hạn mục đích, lựa chọn phù hợp, thời hạn lưu giữ, cơ chế thực thi quyền |

Một hệ thống mã hóa rất tốt nhưng bí mật thu thập quá nhiều dữ liệu vẫn có thể xâm phạm quyền riêng tư. Ngược lại, một thiết kế tối thiểu hóa dữ liệu mà không bảo vệ truy cập cũng chưa đáp ứng yêu cầu.

**Tình huống mở đầu:** Ứng dụng đăng ký nhận vé tham dự hội thảo chỉ cần địa chỉ email để gửi vé. Nếu biểu mẫu mặc định yêu cầu ngày sinh, số điện thoại, địa chỉ nhà và bật nhận quảng cáo, nhóm phát triển phải chứng minh sự cần thiết của từng trường. Thu thập được dữ liệu không có nghĩa là nên thu thập.

## 2. Những nguyên tắc cốt lõi

Các nguyên tắc dưới đây là khung quyết định cho sản phẩm, kiến trúc, giao diện và vận hành. Yêu cầu pháp lý cụ thể có thể khác nhau theo quốc gia, ngành, vai trò của tổ chức và loại dữ liệu.

| Nguyên tắc | Câu hỏi cần trả lời | Quyết định thiết kế điển hình |
| --- | --- | --- |
| **Mục đích cụ thể, hợp lệ** | Vì sao cần xử lý dữ liệu này? Có cơ sở xử lý phù hợp không? | Ghi rõ mục đích cho từng nhóm trường dữ liệu; không âm thầm sử dụng cho mục đích mới |
| **Cần thiết và tương xứng** | Có thể đạt mục tiêu với ít dữ liệu hơn hoặc cách ít xâm lấn hơn không? | Chỉ hỏi email để gửi vé, không bắt buộc nhập ngày sinh |
| **Giới hạn sử dụng** | Dữ liệu được dùng vào những hoạt động nào? | Tách dữ liệu phục vụ giao dịch khỏi dữ liệu phục vụ tiếp thị |
| **Minh bạch, dễ hiểu** | Người dùng biết điều gì xảy ra với dữ liệu của họ không? | Thông báo ngắn ngay tại điểm thu thập, kèm chính sách chi tiết |
| **Bảo vệ mặc định** | Nếu người dùng không thao tác gì, hệ thống có hạn chế xử lý không cần thiết không? | Tắt mặc định việc chia sẻ công khai hoặc tiếp thị tùy chọn |
| **Chất lượng và chính xác** | Dữ liệu sai có gây hậu quả cho chủ thể không? | Cho phép cập nhật thông tin và sửa sai trong hệ thống phụ thuộc |
| **Giới hạn lưu giữ** | Khi nào dữ liệu hết cần thiết và được xóa hoặc xử lý tiếp ra sao? | Thiết lập thời hạn theo mục đích và tác vụ xóa định kỳ |
| **Bảo mật, bảo toàn** | Ai được tiếp cận dữ liệu, bằng cách nào? | Phân quyền tối thiểu, mã hóa khi truyền/lưu, không ghi dữ liệu nhạy cảm vào log |
| **Quyền và khả năng kiểm soát** | Chủ thể có thể yêu cầu truy cập, sửa, xóa, phản đối hoặc rút đồng ý khi áp dụng không? | Có luồng tiếp nhận, xác minh, thực hiện và phản hồi yêu cầu |
| **Trách nhiệm giải trình** | Có bằng chứng hệ thống vận hành đúng cam kết không? | Sổ mục đích xử lý, nhật ký thao tác phù hợp, kết quả kiểm tra và hồ sơ đánh giá rủi ro |

### 2.1. Xác định mục đích trước khi thu thập

Đừng bắt đầu từ danh sách trường mà cơ sở dữ liệu *có thể* lưu. Hãy đi theo chuỗi:

**Nhu cầu của người dùng → mục đích xử lý → dữ liệu tối thiểu → cách sử dụng → bên được tiếp cận → thời điểm kết thúc → cách xóa.**

Ví dụ, để gửi xác nhận đăng ký hội thảo, email là dữ liệu có thể cần thiết. Việc gửi bản tin quảng cáo là mục đích khác, cần được mô tả và xử lý riêng theo cơ sở phù hợp. Không suy ra rằng người dùng đã đồng ý nhận quảng cáo chỉ vì họ đăng ký hội thảo.

Một mục đích được viết như “cải thiện trải nghiệm” thường quá mơ hồ để ra quyết định. Hãy cụ thể hóa thành “đo tỷ lệ lỗi của bước thanh toán theo loại thiết bị, bằng dữ liệu tổng hợp không chứa định danh tài khoản”. Khi mục đích thay đổi, phải đánh giá lại căn cứ xử lý, thông báo, phạm vi dữ liệu và các kiểm soát liên quan trước khi triển khai.

### 2.2. Giảm thu thập và giảm khả năng liên kết

Tối thiểu hóa không chỉ là bớt vài ô nhập liệu. Nó còn bao gồm:

- **Giảm thuộc tính:** lưu nhóm tuổi khi chỉ cần thống kê phân bố độ tuổi, thay vì lưu ngày sinh đầy đủ.
- **Giảm độ chính xác:** lưu thành phố thay vì tọa độ GPS nếu chỉ cần chọn khu vực phục vụ.
- **Giảm số lần và thời gian:** không theo dõi vị trí liên tục khi tính năng chỉ cần vị trí tại thời điểm người dùng chủ động tìm kiếm.
- **Giảm số bản sao:** không đẩy nguyên nội dung biểu mẫu vào hệ thống phân tích, công cụ theo dõi lỗi hoặc log.
- **Giảm khả năng ghép nối:** dùng định danh theo từng mục đích hoặc từng đối tác nếu định danh chung không thực sự cần thiết.

Trước khi thêm một trường dữ liệu, hãy hỏi: “Nếu trường này không tồn tại, chức năng cốt lõi có còn hoạt động không? Có giải pháp ít dữ liệu hơn không? Ai chịu trách nhiệm xóa nó sau này?”

### 2.3. Minh bạch và lựa chọn có ý nghĩa

Thông báo hiệu quả trả lời ít nhất: **thu thập gì, để làm gì, ai nhận, giữ bao lâu hoặc theo tiêu chí nào, người dùng có thể làm gì, liên hệ ai**. Cung cấp thông tin quan trọng ngay nơi phát sinh xử lý; chính sách dài hơn có thể được liên kết để giải thích chi tiết.

Không gộp tùy chọn tiếp thị vào nút xác nhận giao dịch; không sử dụng ô chọn đã tích sẵn cho việc đồng ý tùy chọn; không thiết kế giao diện gây khó khăn bất hợp lý khi từ chối hoặc rút lại lựa chọn. **Đồng ý (consent) là một cơ sở xử lý có thể áp dụng trong một số trường hợp, không phải câu trả lời mặc định cho mọi hoạt động.** Khi dựa vào đồng ý, phải quản lý phạm vi, bằng chứng và việc rút lại tương ứng; khi dựa vào cơ sở khác, vẫn cần bảo đảm minh bạch và các quyền có liên quan.

## 3. Privacy by Design và Privacy by Default

**Privacy by Design** là cách tích hợp quyền riêng tư vào yêu cầu và kiến trúc từ lúc hình thành tính năng, xuyên suốt phát triển, triển khai và ngừng sử dụng. **Privacy by Default** là trạng thái thiết lập ban đầu hạn chế xử lý dữ liệu vượt quá mức cần thiết cho chức năng người dùng chọn.

Hãy áp dụng chúng ở các lớp sau:

| Lớp | Thực hành cụ thể | Tiêu chí kiểm tra |
| --- | --- | --- |
| Sản phẩm | Liệt kê mục đích và trường bắt buộc/tùy chọn; cho phép từ chối tính năng phụ | Người dùng vẫn hoàn thành chức năng chính khi từ chối tiếp thị |
| UX | Thông báo đúng thời điểm; lựa chọn rõ ràng; quyền riêng tư không bị ẩn sâu | Người thử nghiệm hiểu dữ liệu sẽ được dùng ra sao |
| API | Chấp nhận danh sách trường được khai báo, từ chối đầu vào bất thường; giới hạn dữ liệu trong phản hồi | API không trả số điện thoại khi màn hình chỉ cần tên hiển thị |
| Dữ liệu | Tách mục đích, giới hạn bản sao, phân quyền theo nhu cầu | Mỗi loại dữ liệu có chủ sở hữu, mục đích và chính sách lưu giữ |
| Vận hành | Ẩn thông tin cá nhân trong log; cấp quyền có thời hạn; giám sát truy cập | Nhân viên hỗ trợ không thể tra cứu toàn bộ khách hàng tùy ý |
| Tích hợp | Giới hạn trường chia sẻ, đối tác, mục đích và thời hạn | Có thể nêu chính xác đối tác nhận dữ liệu nào và để làm gì |
| Kết thúc vòng đời | Lịch xóa, quy trình xử lý bản sao lưu và hệ thống phụ trợ | Có bằng chứng công việc xóa đã chạy và xử lý lỗi phát sinh |

Không cần đợi hệ thống hoàn chỉnh mới làm điều này. Trong mỗi yêu cầu tính năng hoặc pull request, thêm một phần ngắn: “Dữ liệu cá nhân mới? Mục đích? Bên nhận? Thời hạn? Ảnh hưởng quyền của người dùng?” Nếu câu trả lời thay đổi, phải đánh giá tác động trước khi phát hành.

## 4. Thiết kế theo toàn bộ vòng đời dữ liệu cá nhân

Quyền riêng tư có thể bị ảnh hưởng ở bất kỳ bước nào, kể cả khi dữ liệu đã rời khỏi cơ sở dữ liệu chính.

| Giai đoạn | Rủi ro thường gặp | Kiểm soát cần thiết |
| --- | --- | --- |
| **Lập kế hoạch** | Không rõ mục đích; gom dữ liệu “để dùng sau” | Bản đồ dữ liệu, mục đích, cơ sở xử lý, chủ sở hữu và đánh giá cần thiết |
| **Thu thập** | Biểu mẫu hỏi quá nhiều; SDK tự thu thập định danh | Trường tối thiểu, thông báo tại điểm thu thập, cấu hình SDK, lựa chọn mặc định phù hợp |
| **Truyền và lưu** | Kết nối không an toàn; dữ liệu nhân bản không kiểm soát | TLS, mã hóa lưu trữ phù hợp, phân quyền, phân tách môi trường, kiểm soát sao chép |
| **Sử dụng và phân tích** | Sử dụng ngoài mục đích; nhân viên xem vượt quyền | Quyền theo vai trò và thuộc tính, truy vấn tổng hợp, kiểm tra truy cập, giới hạn mục đích |
| **Chia sẻ** | Gửi toàn bộ hồ sơ cho nhà cung cấp chỉ cần một trường | Hợp đồng và kiểm soát bên nhận, sơ đồ luồng dữ liệu, danh sách trường tối thiểu |
| **Lưu giữ** | Dữ liệu tồn tại vô hạn trong DB, log, cache, kho phân tích | Chính sách lưu giữ theo loại dữ liệu, tự động hóa và theo dõi ngoại lệ |
| **Xóa/ngừng xử lý** | Xóa bản ghi chính nhưng còn bản sao hoặc đối tác | Xóa theo phạm vi, xử lý hệ thống phụ trợ, quản lý sao lưu, chứng từ thao tác |
| **Kiểm tra liên tục** | Kiểm soát chỉ đúng tại thời điểm ra mắt | Rà soát định kỳ, kiểm thử quyền, kiểm tra cấu hình và giám sát sự cố |

Để quản lý được vòng đời, nhóm nên duy trì **bản đồ dữ liệu (data inventory/data flow map)** với các thuộc tính tối thiểu: loại dữ liệu, nguồn, mục đích, cơ sở xử lý, hệ thống lưu, nhóm được truy cập, bên nhận, quốc gia/khu vực chuyển dữ liệu khi liên quan, thời hạn, thao tác xóa và người chịu trách nhiệm.

Ví dụ, nếu `email` được đưa vào cơ sở dữ liệu giao dịch, hàng đợi gửi thư, nhà cung cấp gửi thư, kho phân tích và hệ thống hỗ trợ khách hàng, chính sách xóa phải giải thích điều gì xảy ra tại **từng điểm**. Sơ đồ kiến trúc luôn cần bao gồm log, cache, bản sao lưu và dịch vụ bên ngoài khi chúng thực sự chứa hoặc xử lý dữ liệu cá nhân.

## 5. Ví dụ: thiết kế hệ thống đăng ký hội thảo

**Bối cảnh:** Người dùng đăng ký một sự kiện, nhận vé qua email và có thể chọn nhận bản tin. Hệ thống cần kiểm tra vé, xử lý yêu cầu hỗ trợ, rồi xóa dữ liệu không còn cần thiết.

### 5.1. Tách mục đích và dữ liệu

| Chức năng | Dữ liệu cần cân nhắc | Nguyên tắc áp dụng |
| --- | --- | --- |
| Gửi vé | Mã sự kiện, email, mã đăng ký | Chỉ dùng để xác nhận, gửi và kiểm tra vé |
| Nhận bản tin **tùy chọn** | Email, trạng thái và bằng chứng đồng ý khi cơ sở sử dụng là đồng ý | Tách khỏi xử lý vé; mặc định không đăng ký |
| Xem báo cáo số lượng tham dự | Tổng số đăng ký, số vé được sử dụng theo sự kiện | Ưu tiên số liệu tổng hợp thay vì xuất danh sách cá nhân |
| Chăm sóc người đăng ký | Mã đăng ký và thông tin liên hệ cần thiết cho từng yêu cầu | Chỉ người phụ trách được truy cập trong thời gian xử lý |
| Đối soát hoặc nghĩa vụ lưu trữ hợp lệ | Những dữ liệu thực sự phải lưu cho mục đích riêng | Tách phạm vi, quyền truy cập và thời hạn khỏi dữ liệu vận hành sự kiện |

**Thời hạn minh họa:** Giả sử nhóm xác định dữ liệu đăng ký có thể xóa sau **90 ngày kể từ khi sự kiện kết thúc**, vì đó là khoảng thời gian đủ để xử lý yêu cầu hỗ trợ trong tình huống này. Con số 90 ngày chỉ là giả định của ví dụ, **không phải thời hạn do pháp luật quy định**. Thời hạn thực tế cần căn cứ mục đích, yêu cầu nghiệp vụ, pháp lý và các nghĩa vụ lưu trữ tương ứng.

### 5.2. Luồng dữ liệu được giới hạn theo mục đích

```mermaid
flowchart LR
    U[Người đăng ký] -->|Email và mã sự kiện| API[API đăng ký]
    API --> DB[(Kho đăng ký và vé)]
    DB -->|Email và vé tối thiểu| MAIL[Đơn vị gửi thư]
    DB -->|Số liệu tổng hợp| STAT[Thống kê sự kiện]
    U -->|Chọn nhận bản tin riêng| OPT[Quản lý lựa chọn tiếp thị]
    OPT -->|Chỉ khi phù hợp| MKT[Dịch vụ bản tin]
    SCHED[Bộ xử lý hạn lưu giữ] --> DB
    REQUEST[Yêu cầu của chủ thể] --> RIGHTS[Quy trình thực thi quyền]
    RIGHTS --> DB
    RIGHTS --> OPT
    RIGHTS --> MAIL
```

Sơ đồ mô tả luồng logic; một triển khai thực tế cần ghi thêm luồng vào log, cache, backup và hệ thống hỗ trợ nếu có. Việc gửi email đến đơn vị cung cấp dịch vụ là một hoạt động chia sẻ/xử lý bởi bên ngoài, phải được kiểm soát về mục đích, dữ liệu, thời hạn và trách nhiệm.

### 5.3. Chỉ chấp nhận trường cần thiết ở API

Ví dụ TypeScript minh họa cách *allowlist* trường được phép xử lý. Mã rút gọn, chưa bao gồm xác thực, kiểm tra định dạng, phòng chống lạm dụng và xử lý lỗi đầy đủ:

```ts
type RegistrationInput = {
  eventId: string;
  email: string;
  newsletterOptIn?: boolean;
};

async function register(input: RegistrationInput) {
  // Chỉ chọn trường phục vụ mục đích đăng ký; không spread toàn bộ input.
  const ticket = await ticketRepository.create({
    eventId: input.eventId,
    email: normalizeEmail(input.email),
  });

  // Bản tin là luồng độc lập; lưu bằng chứng phù hợp khi dựa vào đồng ý.
  if (input.newsletterOptIn === true) {
    await newsletterService.recordChoice({
      email: normalizeEmail(input.email),
      source: "event_registration",
      choice: "opt_in",
    });
  }

  // Log mã giao dịch; tránh ghi email hoặc toàn bộ request body.
  logger.info("registration_created", {
    eventId: input.eventId,
    registrationId: ticket.id,
  });

  return { registrationId: ticket.id };
}
```

`newsletterOptIn` không nên được tích sẵn trong giao diện. Trong môi trường thật, việc ghi nhận lựa chọn phải kèm thông tin về phiên bản nội dung thông báo, thời điểm và dữ liệu bằng chứng cần thiết; phải hỗ trợ thay đổi hoặc rút lại theo cơ sở xử lý đang áp dụng. Mã đăng ký trong log cũng cần được bảo vệ vì có thể liên kết tới cá nhân qua hệ thống khác.

### 5.4. Xóa theo chính sách, có ngoại lệ được quản lý

Một cách triển khai là tính `retention_until` cho bản ghi ngay lúc tạo hoặc khi sự kiện kết thúc. Tác vụ chạy định kỳ chọn các bản ghi đã hết hạn và không còn nghĩa vụ giữ lại:

```sql
-- Ví dụ PostgreSQL; retention_until là thời điểm đã tính theo chính sách.
DELETE FROM event_registration
WHERE retention_until <= NOW()
  AND legal_hold IS FALSE;
```

Trong hệ thống thực tế, thao tác cần giao dịch/batch, kiểm soát lỗi, thử lại an toàn, theo dõi số lượng, đồng bộ với dữ liệu liên quan và tránh xóa các hồ sơ đang có nghĩa vụ lưu giữ. **Xóa khỏi bảng chính không đồng nghĩa đã xóa khỏi mọi nơi**: phải xử lý kho phân tích, chỉ mục tìm kiếm, cache, bản sao xuất, đối tác và vòng đời bản sao lưu. Với sao lưu không thể sửa trực tiếp an toàn, phải có thời hạn hết hạn hợp lý và quy trình bảo đảm dữ liệu bị xóa sẽ không bị phục hồi vào hệ thống đang hoạt động mà không áp dụng lại yêu cầu xóa.

## 6. Tổ chức các quyền của chủ thể dữ liệu

Tùy quy định áp dụng và cơ sở xử lý, chủ thể dữ liệu có thể có quyền được thông tin, truy cập, nhận bản sao, chỉnh sửa, yêu cầu xóa, phản đối hoặc hạn chế xử lý và rút đồng ý. Không phải mọi quyền đều tuyệt đối trong mọi hoàn cảnh; hệ thống phải biết xác định phạm vi, trường hợp ngoại lệ hợp lệ và thời hạn xử lý theo quy định liên quan.

Một quy trình thực thi quyền có thể gồm sáu bước:

1. **Tiếp nhận:** biểu mẫu trong tài khoản hoặc kênh hỗ trợ dễ tìm; có mã yêu cầu để theo dõi.
2. **Xác minh phù hợp:** xác nhận người yêu cầu có quyền đối với dữ liệu, không mặc định yêu cầu giấy tờ định danh nhạy cảm nếu xác minh qua tài khoản đủ tin cậy.
3. **Xác định phạm vi:** tìm các bản ghi liên quan, mục đích xử lý, hệ thống phụ thuộc và các nghĩa vụ lưu trữ hợp lệ.
4. **Thực hiện:** sửa, cung cấp, hạn chế, xóa hoặc điều chỉnh lựa chọn theo kết quả xem xét; chuyển yêu cầu đến bên xử lý phù hợp khi cần.
5. **Phản hồi:** thông tin cho người yêu cầu về kết quả, phần chưa thực hiện và lý do hợp lệ, trong thời hạn áp dụng.
6. **Lưu bằng chứng tối thiểu:** giữ mã yêu cầu, hành động, thời điểm và trạng thái đủ để giải trình; tránh lưu thừa nội dung cá nhân trong hệ thống theo dõi.

Đặc biệt, **rút đồng ý nhận bản tin** nên ngăn các lần gửi tiếp theo cho mục đích đó; không nhất thiết làm mất dữ liệu giao dịch vẫn cần để cung cấp vé hoặc đáp ứng nghĩa vụ khác. **Yêu cầu xóa** cần được đánh giá cho từng mục đích và mỗi kho dữ liệu. Nếu vẫn có căn cứ buộc phải giữ một phần dữ liệu, phải giới hạn mục đích, quyền truy cập, thời hạn và giải thích phù hợp.

### Những điều cần kiểm thử

- Người dùng sửa email: thông tin nào phải cập nhật tại hệ thống gửi vé, và thông tin cũ nào phải xóa?
- Người dùng rút lựa chọn bản tin: lần gửi tiếp theo, job đang chờ và đối tác gửi thư xử lý trạng thái mới thế nào?
- Người dùng yêu cầu xóa: hệ thống có bỏ sót cache, hàng đợi, chỉ mục tìm kiếm, file xuất và bảng liên kết không?
- Người dùng yêu cầu dữ liệu: phản hồi có vô tình chứa thông tin của người khác trong cùng đơn hàng, nhóm hoặc sự kiện không?

## 7. Quản lý chia sẻ và nhà cung cấp bên ngoài

Chia sẻ dữ liệu là một quyết định thiết kế, không chỉ là lệnh gọi API. Trước khi kết nối dịch vụ phân tích, chăm sóc khách hàng, gửi email hoặc lưu trữ, cần trả lời:

- **Ai** là bên nhận và họ quyết định mục đích xử lý hay thực hiện theo chỉ dẫn? Trách nhiệm của các bên là gì?
- **Dữ liệu nào** thực sự cần truyền? Có thể truyền mã tham chiếu, thống kê hoặc giá trị đã giảm chi tiết thay thế không?
- **Dùng để làm gì**, có được phép dùng để huấn luyện, quảng cáo, ghép hồ sơ hoặc chia sẻ tiếp không?
- **Dữ liệu được lưu ở đâu, bao lâu**, có nhà thầu phụ hay luồng chuyển xuyên biên giới nào và nghĩa vụ pháp lý tương ứng ra sao?
- **Làm sao kiểm soát** quyền truy cập, sự cố, kiểm toán, chấm dứt hợp đồng và xóa/trả lại dữ liệu?

Hợp đồng, cấu hình kỹ thuật và khả năng kiểm chứng phải thống nhất với nhau. Chẳng hạn, hợp đồng giới hạn mục đích sẽ không đủ nếu SDK vẫn tự thu thập định danh quảng cáo ngoài phạm vi được phê duyệt. Cần rà soát quyền của SDK, trường gửi đi trên mạng và thay đổi chính sách của nhà cung cấp.

## 8. Các kỹ thuật bảo vệ dữ liệu hỗ trợ quyền riêng tư

**Kiểm soát truy cập tối thiểu:** quyền đọc hồ sơ được cấp theo công việc, phạm vi dữ liệu và thời hạn cần thiết; phân tách vai trò vận hành, hỗ trợ, phân tích và quản trị. Truy cập đặc biệt nên được phê duyệt, giới hạn thời gian và lưu dấu vết phù hợp.

**Mã hóa:** dùng kênh truyền an toàn và mã hóa lưu trữ thích hợp; quản lý khóa riêng biệt và xoay vòng theo mức rủi ro. Mã hóa giảm nguy cơ tiết lộ nhưng không hợp pháp hóa việc thu thập thừa hay sử dụng sai mục đích.

**Giảm dữ liệu trong log và telemetry:** tránh ghi request body, token, email, số điện thoại, dữ liệu nhạy cảm; giới hạn trường sự kiện; có thời hạn lưu và phân quyền tra cứu. Không nên coi việc băm email thông thường là đã ẩn danh vì giá trị đó vẫn có thể bị liên kết hoặc dò ra.

**Bí danh hóa và ẩn danh hóa:**

- *Bí danh hóa (pseudonymization)* thay thông tin nhận diện trực tiếp bằng mã, token hoặc ánh xạ được bảo vệ; rủi ro giảm nhưng thông tin vẫn có thể là dữ liệu cá nhân.
- *Ẩn danh hóa (anonymization)* nhằm loại bỏ khả năng nhận diện một người bằng các phương tiện có thể được sử dụng một cách hợp lý, xét cả việc kết hợp với nguồn khác. Đây là yêu cầu mạnh, cần đánh giá rủi ro tái nhận diện theo ngữ cảnh; chỉ xóa tên là chưa đủ.
- *Tổng hợp thống kê* thường là lựa chọn phù hợp hơn khi câu hỏi nghiệp vụ chỉ cần số đếm, tỷ lệ hoặc xu hướng. Với tập nhỏ, vẫn cần cân nhắc khả năng suy ra cá nhân từ số liệu hiển thị.

**Tách môi trường:** không sao chép cơ sở dữ liệu thật sang máy cá nhân hoặc môi trường thử nghiệm chỉ vì thuận tiện. Dùng dữ liệu giả lập hoặc tập dữ liệu được xử lý phù hợp; áp dụng phân quyền và thời hạn cho dữ liệu kiểm thử.

## 9. Đánh giá tác động quyền riêng tư (PIA/DPIA)

Đánh giá tác động quyền riêng tư giúp nhận diện và giảm rủi ro **trước khi** hệ thống gây ảnh hưởng tới con người. Tùy khung pháp lý, một số hoạt động có thể phải thực hiện đánh giá với hình thức, nội dung hoặc thời điểm cụ thể. Ngay cả khi chưa xác định nghĩa vụ bắt buộc, nhóm vẫn nên đánh giá khi có dữ liệu nhạy cảm, quy mô lớn, theo dõi liên tục, lập hồ sơ/tự động ra quyết định có ảnh hưởng đáng kể, kết hợp nhiều nguồn dữ liệu hoặc chia sẻ mới có rủi ro cao.

Quy trình thực hành:

1. **Mô tả hoạt động:** mục đích, người bị ảnh hưởng, dữ liệu, nguồn, thời hạn, hệ thống, các bên và sơ đồ luồng dữ liệu.
2. **Kiểm tra cần thiết và tương xứng:** căn cứ xử lý, lựa chọn ít xâm lấn hơn, khả năng đáp ứng quyền và thông báo.
3. **Nhận diện rủi ro với con người:** lộ thông tin, theo dõi ngoài mong đợi, phân biệt đối xử, truy cập sai người, sai dữ liệu, mất quyền kiểm soát.
4. **Đánh giá mức độ:** ước lượng khả năng xảy ra và mức ảnh hưởng; nêu rõ giả định thay vì chỉ gán nhãn “thấp/cao”.
5. **Đề xuất kiểm soát:** giảm thu thập, bỏ trường, tách mục đích, giới hạn truy cập, rút ngắn lưu giữ, kiểm soát đối tác và phương án thực thi quyền.
6. **Quyết định và theo dõi:** xác định rủi ro còn lại, chủ sở hữu, hành động, thời hạn; xin ý kiến và thực hiện thủ tục cần thiết khi pháp luật yêu cầu; cập nhật khi thay đổi tính năng hoặc dữ liệu.

Ví dụ về sổ rủi ro cho hệ thống hội thảo:

| Rủi ro | Ảnh hưởng tới chủ thể | Biện pháp | Cách kiểm chứng |
| --- | --- | --- | --- |
| Gửi email vé nhầm người | Lộ lịch tham dự hoặc thông tin liên hệ | Xác minh email, giới hạn nội dung vé, xử lý email lỗi | Kiểm thử luồng xác nhận và gửi thư |
| Đưa email vào log phân tích | Bị liên kết hành vi ngoài mục đích | Allowlist thuộc tính telemetry; chặn dữ liệu cá nhân ở log | Kiểm tra log thực tế và luồng SDK |
| Đối tác giữ danh sách sau sự kiện | Dữ liệu còn bị xử lý quá lâu | Điều khoản lưu giữ/xóa, cơ chế yêu cầu xóa và xác nhận | Kiểm tra khả năng xóa và bằng chứng từ đối tác |
| Nhân viên xuất toàn bộ danh sách | Tiết lộ thông tin tham dự | Phân quyền xuất, giới hạn trường, ghi vết và rà soát | Thử tài khoản không có quyền và kiểm tra audit |

Đánh giá là một **đầu vào thiết kế có hành động và người chịu trách nhiệm**, không chỉ là biểu mẫu được ký rồi lưu. Nếu mức rủi ro không thể chấp nhận hoặc yêu cầu bắt buộc chưa được đáp ứng, cần thay đổi phạm vi, biện pháp hoặc quyết định triển khai trước khi xử lý dữ liệu.

## 10. Sai lầm thường gặp và cách sửa

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| “Cứ thu thập, sau này có thể hữu ích” | Không có mục đích rõ, tăng bề mặt rủi ro | Thiết kế theo mục đích và dữ liệu tối thiểu; chỉ bổ sung khi có nhu cầu xác định |
| “Đã có chính sách riêng tư nên được dùng cho mọi việc” | Thông báo chung không tự tạo ra căn cứ hoặc phạm vi sử dụng phù hợp | Gắn mỗi luồng xử lý với mục đích, cơ sở, thông báo và kiểm soát cụ thể |
| “Đã mã hóa nên không còn vấn đề riêng tư” | Hệ thống vẫn có thể thu thập quá mức hoặc sử dụng sai | Kết hợp bảo mật với giới hạn thu thập, sử dụng và lưu giữ |
| “Băm email là ẩn danh” | Email băm có thể bị dò hoặc liên kết với dữ liệu khác | Đánh giá tái nhận diện; giảm hoặc tổng hợp dữ liệu khi có thể |
| “Xóa ở DB là xong” | Bản sao có thể còn trong log, backup và đối tác | Lập bản đồ luồng dữ liệu và quy trình xóa xuyên hệ thống |
| “Ô chọn đã tích sẵn giúp tăng tỷ lệ đồng ý” | Lựa chọn có thể thiếu tính tự nguyện, rõ ràng | Tùy chọn riêng biệt, không tích sẵn khi cần sự đồng ý chủ động |
| “Chỉ đánh giá sau khi sản phẩm ra mắt” | Sửa kiến trúc và khắc phục thiệt hại về sau khó hơn | Đánh giá khi lên yêu cầu, khi thay đổi mục đích và khi thêm đối tác |

## 11. Danh sách kiểm tra trước khi phát hành

Một nhóm có thể dùng các tiêu chí sau làm điều kiện chấp nhận cho tính năng xử lý dữ liệu cá nhân:

- [ ] Có mục đích cụ thể và cơ sở xử lý phù hợp cho từng loại dữ liệu; mô tả các mục đích dùng lại nếu có.
- [ ] Mỗi trường thu thập đều có lý do cần thiết; tính năng tùy chọn không cản trở chức năng chính.
- [ ] Giao diện thông báo và lựa chọn được rà soát; cấu hình mặc định bảo vệ quyền riêng tư.
- [ ] Bản đồ luồng dữ liệu có đủ DB, API, log, cache, analytics, backup và đối tác liên quan.
- [ ] API, báo cáo và dashboard chỉ xuất các trường người nhận thực sự cần.
- [ ] Quyền truy cập tối thiểu, bảo vệ truyền/lưu và quy tắc ghi log được kiểm tra bằng trường hợp thực tế.
- [ ] Có chính sách thời hạn lưu cho từng mục đích và cơ chế xóa/ngoại lệ hoạt động được.
- [ ] Quy trình nhận, xác minh và thực hiện yêu cầu của chủ thể được thử qua các hệ thống phụ thuộc.
- [ ] Tất cả đối tác xử lý/chia sẻ dữ liệu đã được đánh giá về trường dữ liệu, mục đích, bảo vệ, lưu giữ và nghĩa vụ liên quan.
- [ ] Đã xác định có cần PIA/DPIA hoặc thủ tục pháp lý khác; rủi ro còn lại có quyết định chịu trách nhiệm.
- [ ] Sự cố, sai lệch hoặc thay đổi mục đích có quy trình phát hiện, xử lý và truyền đạt thích hợp.
- [ ] Có chủ sở hữu vận hành cho các kiểm soát và lịch rà soát sau phát hành.

## 12. Áp dụng nguyên tắc khi ra quyết định kỹ thuật

Giả sử nhóm sản phẩm muốn thêm bản đồ vị trí người tham dự lên trang hội thảo. Trước khi chọn SDK bản đồ hoặc thêm cột `latitude`, `longitude`, hãy đi qua các câu hỏi theo thứ tự:

1. **Mục đích:** người dùng cần xem đường đến địa điểm hay ban tổ chức muốn theo dõi nơi người dùng đang ở? Hai mục đích này rất khác nhau.
2. **Phương án ít xâm lấn:** để chỉ đường, có thể hiển thị địa chỉ và mở ứng dụng bản đồ khi người dùng bấm, không cần thu thập vị trí của họ trên máy chủ.
3. **Thiết lập mặc định:** trình duyệt hoặc thiết bị chỉ hỏi quyền vị trí khi người dùng chủ động yêu cầu tính năng cần vị trí; không tự bật định vị liên tục.
4. **Luồng chia sẻ:** nếu tích hợp bản đồ bên ngoài, cần xét dữ liệu kỹ thuật được gửi cho nhà cung cấp, cách hiển thị thông báo và lựa chọn thay thế thích hợp.
5. **Kiểm chứng:** dùng công cụ kiểm tra lưu lượng để xác nhận hệ thống không thu thập hoặc lưu vị trí ngoài phạm vi đã quyết định.

Trong nhiều trường hợp, quyết định bảo vệ quyền riêng tư tốt nhất là **không tạo ra dữ liệu không cần thiết ngay từ đầu**. Khi không thể tránh xử lý dữ liệu cá nhân, hệ thống cần làm rõ mục đích, giới hạn phạm vi, cho người dùng thông tin và quyền kiểm soát phù hợp, bảo vệ dữ liệu suốt vòng đời và cung cấp bằng chứng về các kiểm soát đó.

> **Ghi nhớ:** Quyền riêng tư là thuộc tính có thể thiết kế, kiểm thử và vận hành. Mỗi dữ liệu được thu thập phải có lý do tồn tại, giới hạn sử dụng, người chịu trách nhiệm và điểm kết thúc vòng đời được xác định trước.
