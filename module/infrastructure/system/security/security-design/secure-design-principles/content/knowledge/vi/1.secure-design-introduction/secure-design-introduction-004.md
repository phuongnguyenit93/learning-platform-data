# Bảo mật như thuộc tính kiến trúc

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao bảo mật là **thuộc tính chất lượng của kiến trúc hệ thống** và phải được xem xét ngay khi thiết kế.
2. Chuyển mục tiêu bảo mật thành các **kịch bản có thể kiểm chứng**, thay vì chỉ liệt kê công nghệ hoặc tính năng.
3. Xác định tài sản, luồng dữ liệu, ranh giới tin cậy và những điểm cần thực thi chính sách bảo mật trong một kiến trúc.
4. Vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giảm bề mặt tấn công và xử lý lỗi theo hướng an toàn để đánh giá quyết định thiết kế.
5. Ghi nhận đánh đổi kiến trúc và đưa ra bằng chứng kiểm tra trước khi triển khai.

## 1. Bảo mật thuộc về kiến trúc, không chỉ thuộc về mã nguồn

Trong thiết kế phần mềm, *thuộc tính chất lượng* (quality attribute) mô tả hệ thống phải hoạt động **tốt đến mức nào** dưới những điều kiện cụ thể. Hiệu năng, khả năng mở rộng, tính sẵn sàng, khả năng bảo trì và bảo mật đều là những thuộc tính như vậy.

Với bảo mật, câu hỏi kiến trúc không dừng ở “đã có đăng nhập chưa?” mà còn bao gồm:

- Ai có thể truy cập tài sản nào, trong ngữ cảnh nào và thông qua đường đi nào?
- Thành phần nào chịu trách nhiệm xác thực danh tính, quyết định quyền truy cập và ghi nhận hành động?
- Điều gì xảy ra nếu một dịch vụ, thông tin xác thực hoặc ranh giới bảo vệ bị xâm phạm?
- Nếu dịch vụ xác thực, kho khóa hoặc cơ sở dữ liệu gặp lỗi thì hệ thống tiếp tục hay từ chối thao tác nào?
- Làm thế nào chứng minh các bảo đảm trên vẫn đúng khi hệ thống phát triển?

Một ứng dụng có thể dùng HTTPS, mã hóa cơ sở dữ liệu và triển khai thư viện xác thực đúng cách nhưng **vẫn thiếu an toàn ở cấp kiến trúc** nếu mọi dịch vụ nội bộ mặc nhiên được tin cậy, quyền truy cập chỉ kiểm tra ở giao diện hoặc dữ liệu của nhiều khách hàng được truy vấn mà không ràng buộc phạm vi.

Sửa lỗi ở cấp mã nguồn thường giải quyết được một trường hợp cụ thể. Sửa lỗi ở cấp kiến trúc có thể đòi hỏi đổi ranh giới dịch vụ, mô hình danh tính, cách sở hữu dữ liệu, giao thức giao tiếp hoặc cơ chế triển khai. Những quyết định này càng muộn càng khó điều chỉnh. Vì vậy, bảo mật cần có mặt trong yêu cầu, sơ đồ kiến trúc, quyết định kỹ thuật, kiểm thử và vận hành.

> **Nguyên tắc xuyên suốt:** Hãy thiết kế hệ thống sao cho hành vi an toàn là hành vi mặc định; khi một thành phần bị lỗi hoặc bị xâm phạm, phạm vi tác động được giới hạn và vẫn có thể phát hiện, khắc phục.

## 2. Từ mục tiêu bảo mật đến yêu cầu kiến trúc

### 2.1. Những thuộc tính cần bảo vệ

| Thuộc tính | Câu hỏi thiết kế | Ví dụ quyết định kiến trúc |
| --- | --- | --- |
| **Bí mật (Confidentiality)** | Ai được xem dữ liệu, kể cả qua log, bản sao lưu và hệ thống tích hợp? | Phân loại dữ liệu, kiểm soát truy cập theo tài nguyên, mã hóa khi truyền và khi lưu |
| **Toàn vẹn (Integrity)** | Ai được sửa dữ liệu và làm sao phát hiện sửa đổi trái phép? | Kiểm tra quyền ghi, ràng buộc dữ liệu, giao dịch, dấu vết kiểm toán |
| **Sẵn sàng (Availability)** | Hệ thống có thể phục vụ hợp lệ khi quá tải, bị tấn công hoặc một phụ thuộc gặp sự cố không? | Cô lập tài nguyên, giới hạn tốc độ, hàng đợi, dự phòng, khôi phục |
| **Trách nhiệm giải trình (Accountability)** | Có thể xác định ai đã thực hiện hành động quan trọng và kết quả ra sao không? | Nhật ký kiểm toán có kiểm soát truy cập và chính sách lưu giữ |
| **Tính riêng tư (Privacy)** | Có thu thập và chia sẻ quá nhiều dữ liệu cá nhân không? | Tối thiểu hóa dữ liệu, thời hạn lưu giữ, hạn chế truy cập và xuất dữ liệu |

Các thuộc tính tương tác với nhau. Chẳng hạn, khi nhà cung cấp xác thực tạm thời không hoạt động, từ chối một thao tác nhạy cảm có thể bảo toàn tính bí mật nhưng làm giảm tính sẵn sàng. Kiến trúc phải chỉ rõ **thao tác nào cần từ chối**, cách thông báo lỗi, cách khôi phục và cách theo dõi sự cố; không giải quyết đánh đổi bằng cách âm thầm bỏ qua kiểm tra quyền.

### 2.2. Viết yêu cầu bằng kịch bản có thể kiểm chứng

Một câu như “hệ thống phải bảo mật tốt” không đủ để hướng dẫn thiết kế hoặc kiểm thử. Hãy viết kịch bản theo cấu trúc:

**Tác nhân/kích thích → bối cảnh → tài sản hoặc chức năng chịu tác động → phản ứng mong muốn → tiêu chí kiểm chứng.**

Ví dụ đối với nền tảng quản lý tài liệu nhiều tổ chức (*multi-tenant*):

| Thành phần | Kịch bản |
| --- | --- |
| Tác nhân | Người dùng đã đăng nhập thuộc tổ chức A |
| Kích thích | Gửi yêu cầu đọc tài liệu có mã định danh thuộc tổ chức B |
| Bối cảnh | API hoạt động bình thường; người dùng có thể đoán hoặc biết mã tài liệu |
| Phản ứng | Dịch vụ từ chối, không trả nội dung hoặc metadata nhạy cảm; ghi sự kiện theo quy định |
| Tiêu chí kiểm chứng | Toàn bộ trường hợp truy cập chéo tổ chức trong bộ kiểm thử đều bị từ chối, kể cả khi gọi API trực tiếp |

Đây là yêu cầu về **ranh giới cô lập dữ liệu**, không phải yêu cầu “thêm một nút ẩn tài liệu” trên giao diện. Nó ảnh hưởng tới cách lấy danh tính, truy vấn dữ liệu, thực thi chính sách và kiểm thử tích hợp.

Các kịch bản khác nên được đặt ra trước triển khai:

- Khi thông tin xác thực hết hạn hoặc chữ ký không hợp lệ, mọi API cần xác thực phải từ chối yêu cầu.
- Khi dịch vụ quyết định quyền truy cập không thể đưa ra quyết định, thao tác nhạy cảm phải từ chối theo chính sách định trước.
- Khi một tài khoản dịch vụ bị lộ, quyền của tài khoản đó chỉ cho phép truy cập dữ liệu và thao tác cần thiết.
- Khi một thành phần xử lý yêu cầu bị xâm phạm, kẻ tấn công không được mặc nhiên truy cập toàn bộ kho dữ liệu hoặc khóa bí mật.
- Khi xảy ra sự kiện quản trị quan trọng, hệ thống phải tạo dấu vết kiểm toán đủ để điều tra mà không ghi mật khẩu, token hay nội dung nhạy cảm không cần thiết.

## 3. Nhìn kiến trúc qua tài sản, luồng dữ liệu và ranh giới tin cậy

Trước khi chọn biện pháp phòng thủ, hãy trả lời ba câu hỏi: **đang bảo vệ thứ gì**, **dữ liệu di chuyển ra sao** và **ở đâu mức tin cậy thay đổi**.

Với một dịch vụ quản lý tài liệu, tài sản có thể bao gồm nội dung tài liệu, quyền chia sẻ, định danh người dùng, khóa mã hóa, thông tin tổ chức, bản sao lưu và sự kiện kiểm toán. Bề mặt tiếp xúc không chỉ là HTTP API mà còn có webhook, tác vụ nền, hàng đợi, tài khoản dịch vụ, công cụ quản trị và quy trình khôi phục.

Sơ đồ dưới đây minh họa các ranh giới đáng chú ý. Vị trí các khối chỉ biểu thị miền vận hành; **ở trong mạng nội bộ không tự động đồng nghĩa với được tin cậy**.

```mermaid
flowchart LR
    U["Người dùng / trình duyệt"]
    subgraph EDGE["Ranh giới Internet → hệ thống"]
        G["API Gateway"]
    end
    subgraph APP["Miền dịch vụ ứng dụng"]
        I["Bộ xác thực danh tính"]
        S["Document Service"]
        P["Chính sách phân quyền"]
    end
    subgraph DATA["Ranh giới dịch vụ → dữ liệu"]
        D[("Cơ sở dữ liệu tài liệu")]
        A[("Kho nhật ký kiểm toán")]
    end
    U -->|"HTTPS; yêu cầu chưa đáng tin"| G
    G -->|"Yêu cầu đã được định tuyến"| S
    S -->|"Xác minh ngữ cảnh danh tính"| I
    S -->|"Kiểm tra hành động + tài nguyên"| P
    S -->|"Truy vấn giới hạn theo tổ chức"| D
    S -->|"Sự kiện bảo mật tối thiểu"| A
```

Đối với mỗi mũi tên, kiến trúc sư phải xác định:

1. **Danh tính:** Bên gọi được nhận diện bằng cơ chế nào? Danh tính người dùng và danh tính dịch vụ có được phân biệt không?
2. **Ủy quyền:** Ai ra quyết định cho phép hành động trên tài nguyên cụ thể? Quyết định dựa trên dữ liệu nào và được thực thi ở đâu?
3. **Bảo vệ dữ liệu:** Thông tin nào đi qua luồng này? Có cần mã hóa, loại bỏ trường nhạy cảm, ràng buộc tổ chức hoặc hạn chế lưu giữ không?
4. **Rủi ro khi lỗi:** Nếu yêu cầu bị giả mạo, lặp lại, trễ, bị thay đổi hoặc thành phần đích không phản hồi thì điều gì xảy ra?
5. **Khả năng quan sát:** Có dữ liệu nào đủ để phát hiện truy cập trái phép mà không tạo thêm một nguồn rò rỉ dữ liệu mới?

**Ranh giới tin cậy (trust boundary)** là điểm mà dữ liệu hoặc hành động đi từ vùng có giả định bảo mật này sang vùng khác. Ví dụ: trình duyệt → API, API → dịch vụ, dịch vụ → cơ sở dữ liệu, hệ thống → đối tác, hoặc quản trị viên → công cụ vận hành. Mỗi ranh giới cần có giả định rõ ràng và biện pháp xác minh tương ứng.

## 4. Những nguyên tắc an toàn phải trở thành quyết định kiến trúc

### 4.1. Đặc quyền tối thiểu (least privilege)

Mỗi người dùng, dịch vụ, tác vụ nền và hệ thống tích hợp chỉ nhận quyền cần thiết để thực hiện nhiệm vụ.

**Hệ quả kiến trúc:** Dùng danh tính riêng cho từng dịch vụ; tách quyền đọc, ghi, quản trị; giới hạn quyền của tài khoản cơ sở dữ liệu; tránh cấp khóa có quyền toàn hệ thống cho mọi thành phần. Quyền cần được xét trên **hành động + tài nguyên + ngữ cảnh**, không chỉ theo vai trò chung chung.

Ví dụ, dịch vụ tạo ảnh xem trước tài liệu có thể cần đọc một bản tài liệu được chỉ định trong thời gian ngắn. Nó không cần quyền liệt kê tài liệu của mọi tổ chức hoặc chỉnh sửa phân quyền. Nếu bị xâm phạm, tập quyền nhỏ sẽ giảm phạm vi thiệt hại.

### 4.2. Mặc định an toàn (secure by default)

Một tài nguyên mới nên được tạo ở trạng thái riêng tư; tính năng chia sẻ công khai và quyền quản trị cần được bật bằng hành động rõ ràng. Cấu hình mặc định không được mở API quản trị ra Internet hoặc bật chế độ gỡ lỗi có thể làm lộ dữ liệu.

**Hệ quả kiến trúc:** Thiết kế cơ chế cấp quyền theo hướng *deny by default*, đặt chính sách mặc định ngay trong dịch vụ và mô hình dữ liệu, đồng thời bảo đảm môi trường mới triển khai cũng nhận những cấu hình đó.

### 4.3. Phòng vệ chiều sâu (defense in depth)

Không có một lớp phòng thủ nào bảo đảm tuyệt đối. Hệ thống nên có nhiều lớp độc lập, ví dụ: kiểm tra danh tính, phân quyền ở dịch vụ, lọc dữ liệu theo tổ chức, giới hạn đặc quyền của tài khoản cơ sở dữ liệu, mã hóa và giám sát sự kiện.

**Hệ quả kiến trúc:** Lỗi cấu hình tại gateway không tự động cho phép truy cập trái phép nếu dịch vụ vẫn kiểm tra quyền trên tài nguyên. Tuy nhiên, nhiều lớp dùng chung một sai lầm hoặc một bí mật quản trị không tạo ra sự độc lập thực sự.

### 4.4. Giảm bề mặt tấn công (attack surface reduction)

Mỗi API, cổng mạng, quyền quản trị, dữ liệu lưu trữ, dependency hoặc kênh tích hợp có thể trở thành đường tấn công.

**Hệ quả kiến trúc:** Không công khai dịch vụ không cần thiết; tắt endpoint thử nghiệm; phân tách kênh quản trị; hạn chế dữ liệu trả về; giảm thời gian tồn tại của token, khóa tạm hoặc bản sao nhạy cảm; loại bỏ quyền và tính năng không còn dùng.

### 4.5. Xử lý lỗi theo hướng an toàn (fail securely)

Khi kiểm tra chữ ký, xác thực hoặc phân quyền thất bại, hệ thống không được tự suy diễn “cho phép” để duy trì trải nghiệm. Phải có phản ứng lỗi rõ ràng, nhất quán và hạn chế tiết lộ thông tin nội bộ.

**Hệ quả kiến trúc:** Xác định chính sách khi một dependency bảo mật mất kết nối; phân loại lỗi mà người dùng nhận được; không ghi bí mật vào log; thiết kế cơ chế phục hồi không cần nới quyền. Một số dịch vụ công khai có thể tiếp tục phục vụ nội dung không nhạy cảm khi dependency lỗi, nhưng điều này phải được đánh giá theo từng thao tác.

### 4.6. Phân tách trách nhiệm và khả năng kiểm toán

Quyền sửa chính sách, xuất dữ liệu và xóa dấu vết kiểm toán không nên mặc nhiên nằm trong cùng một tài khoản hoặc cùng một chức năng. Nhật ký cần được bảo vệ trước sửa/xóa trái phép, có thời hạn lưu giữ và quyền truy cập thích hợp.

**Hệ quả kiến trúc:** Phân tách tài khoản vận hành, quyền quản trị và quyền đọc nhật ký; ghi lại các thay đổi quyền, truy cập dữ liệu nhạy cảm và hành động quản trị quan trọng để hỗ trợ điều tra sự cố.

## 5. Ví dụ xuyên suốt: bảo vệ tài liệu giữa các tổ chức

Giả sử một hệ thống SaaS cho phép nhiều tổ chức quản lý tài liệu riêng. Mỗi tài liệu có `id`, `tenantId`, `ownerId`, mức phân loại và chính sách chia sẻ.

### 5.1. Quyết định thiết kế dễ mắc lỗi

Một API `GET /documents/{id}` chỉ xác thực người gọi rồi đọc tài liệu bằng `id`. Giao diện đã ẩn nút mở tài liệu nếu người dùng không có quyền, nhưng kẻ tấn công có thể gọi API trực tiếp với mã của tài liệu khác. Đây là vấn đề **ủy quyền ở cấp đối tượng** (*broken object-level authorization*).

Sai sót cốt lõi không nằm ở việc định danh tài liệu dễ hay khó đoán, mà ở chỗ dịch vụ không xác minh **người gọi có quyền với chính tài liệu được yêu cầu hay không**.

### 5.2. Quyết định kiến trúc an toàn hơn

- Gateway hoặc middleware kiểm tra thông tin xác thực và tạo ngữ cảnh danh tính **đã được xác minh**. Dịch vụ không lấy `tenantId` hoặc vai trò trực tiếp từ tham số do client tự khai.
- Document Service là điểm thực thi chính sách truy cập đối với tài liệu, kể cả khi yêu cầu đến từ API, webhook hoặc tác vụ nền.
- Truy vấn dữ liệu giới hạn ngay theo `tenantId` phù hợp; chính sách tiếp tục kiểm tra chủ sở hữu, quyền chia sẻ và mức phân loại.
- Tài khoản cơ sở dữ liệu của dịch vụ chỉ được thực hiện thao tác cần thiết; nơi phù hợp có thể bổ sung cơ chế cô lập ở tầng dữ liệu.
- Hành động từ chối và các thay đổi quyền quan trọng được ghi nhận bằng metadata tối thiểu, không ghi toàn bộ tài liệu hoặc token.

Đoạn TypeScript sau là **mã giả minh họa luồng quyết định**, không phải đoạn tích hợp có thể dùng ngay với mọi framework:

```ts
type Principal = {
  userId: string;
  tenantId: string; // Lấy từ danh tính đã được phía server xác minh
  permissions: string[];
};

async function readDocument(principal: Principal, documentId: string) {
  if (!principal.userId || !principal.tenantId) {
    throw new UnauthorizedError();
  }

  // Truy vấn đã giới hạn trong phạm vi tổ chức của người gọi.
  const document = await db.documents.findFirst({
    where: {
      id: documentId,
      tenantId: principal.tenantId,
      deletedAt: null
    },
    select: {
      id: true,
      tenantId: true,
      ownerId: true,
      classification: true,
      title: true,
      body: true
    }
  });

  // Chính sách kiểm tra quyền với chính tài nguyên đang được truy cập.
  if (!document || !canReadDocument(principal, document)) {
    throw new NotFoundError(); // Không xác nhận sự tồn tại của tài liệu khác quyền
  }

  return { id: document.id, title: document.title, body: document.body };
}
```

Trong hệ thống thực, `canReadDocument` cần một chính sách xác định, có kiểm thử (ví dụ quyền sở hữu, chia sẻ, phân loại tài liệu). Hệ thống cũng cần xác minh chữ ký, thời hạn, đối tượng nhận và nơi phát hành token trước khi hình thành `Principal`; giới hạn truy cập vào cả thao tác ghi, tìm kiếm, export, bản xem trước, cache và truy vấn nền. Chỉ kiểm tra ở một endpoint là chưa đủ.

### 5.3. Bảng kiểm chứng cho ví dụ

| Tình huống | Kết quả kỳ vọng | Lớp bảo vệ được kiểm tra |
| --- | --- | --- |
| Người dùng A đọc tài liệu được phép trong tổ chức A | Trả đúng các trường được cấp quyền | Danh tính, chính sách tài nguyên |
| Người dùng A đọc mã tài liệu của tổ chức B | Bị từ chối; không tiết lộ dữ liệu tổ chức B | Ràng buộc tổ chức, phân quyền |
| Người dùng A đoán một mã tài liệu không tồn tại | Không tiết lộ thông tin hữu ích để phân biệt tài liệu của tổ chức khác | Cách phản hồi lỗi |
| Client tự đổi `tenantId` trong request | Không mở rộng quyền | Ngữ cảnh danh tính tin cậy từ server |
| Dịch vụ chính sách lỗi hoặc không thể đưa ra quyết định | Thao tác nhạy cảm không được cho phép | Xử lý lỗi an toàn |
| Nhân viên nền xử lý bản xem trước | Chỉ truy cập đúng tài liệu, đúng thời hạn và phạm vi | Danh tính dịch vụ, đặc quyền tối thiểu |

## 6. Đánh giá kiến trúc bằng mô hình đe dọa

**Threat modeling** là hoạt động đặt câu hỏi có hệ thống về những gì có thể xảy ra sai ở cấp kiến trúc. Việc này nên bắt đầu từ sơ đồ luồng dữ liệu và được cập nhật khi thêm tích hợp, thay đổi quyền hoặc thay đổi nơi lưu dữ liệu.

Một vòng đánh giá thực tế gồm:

1. **Lập danh mục tài sản:** dữ liệu nào nhạy cảm, thao tác nào có giá trị, bí mật nào tồn tại?
2. **Vẽ luồng và ranh giới:** ai gọi ai, qua kênh nào, dùng danh tính nào và dữ liệu ở lại đâu?
3. **Liệt kê mối đe dọa:** giả mạo danh tính, sửa đổi dữ liệu, vượt quyền, tiết lộ thông tin, từ chối dịch vụ, thiếu dấu vết truy cứu… Có thể dùng STRIDE để gợi ý nhưng không nên coi việc điền biểu mẫu là mục tiêu cuối cùng.
4. **Đánh giá rủi ro:** khả năng xảy ra, mức độ tác động, tài sản và giả định liên quan; ưu tiên theo bối cảnh hệ thống.
5. **Chọn cách giảm thiểu:** điều chỉnh ranh giới, quyền, luồng dữ liệu, cấu hình, quy trình phục hồi hoặc khả năng phát hiện.
6. **Tạo bằng chứng:** kiểm thử, kết quả rà soát cấu hình, đánh giá thiết kế và người chịu trách nhiệm cho rủi ro còn lại.

| Mối đe dọa | Giả định kiến trúc cần xem lại | Hướng xử lý |
| --- | --- | --- |
| Đọc chéo tổ chức | “Đăng nhập rồi là được đọc theo ID” | Ủy quyền trên từng tài nguyên và ràng buộc tenant ở tầng dữ liệu |
| Dịch vụ xử lý nền bị xâm phạm | “Mọi dịch vụ nội bộ đáng tin” | Danh tính riêng, quyền hẹp, giới hạn truy cập mạng và dữ liệu |
| Rò rỉ bản sao lưu hoặc log | “Dữ liệu chỉ nằm trong database chính” | Kiểm soát truy cập, mã hóa, giảm dữ liệu và thời hạn lưu giữ trên mọi bản sao |
| Mất kết nối hệ thống phân quyền | “Không kiểm tra được thì cho qua” | Từ chối thao tác nhạy cảm; giám sát và cơ chế phục hồi |
| Tấn công làm cạn tài nguyên | “Mọi người gọi đều có cùng quyền tiêu thụ” | Giới hạn theo tác nhân, hạn ngạch, cô lập tài nguyên và xử lý tải |

Điểm quan trọng là **đánh giá hậu quả khi một lớp bị vượt qua**. Nếu gateway bị cấu hình sai, dịch vụ có tiếp tục phân quyền không? Nếu một tài khoản dịch vụ bị lộ, nó có đọc được dữ liệu của mọi khách hàng không? Nếu log bị truy cập, log có chứa bí mật đủ để mở rộng cuộc tấn công không? Những câu hỏi này kiểm tra phòng vệ chiều sâu ở cấp thiết kế.

## 7. Bảo mật phải được cân đối với các thuộc tính kiến trúc khác

Một thiết kế an toàn cần xem xét đánh đổi một cách minh bạch:

| Quyết định | Lợi ích bảo mật | Chi phí/đánh đổi | Cách quản lý |
| --- | --- | --- | --- |
| Kiểm tra quyền cho mỗi thao tác nhạy cảm | Giảm nguy cơ vượt quyền do token hoặc quyền thay đổi | Thêm độ trễ và phụ thuộc | Cache có thời hạn và khả năng thu hồi phù hợp; đo độ trễ |
| Tách dịch vụ và quyền dữ liệu | Hạn chế phạm vi xâm phạm | Tăng độ phức tạp vận hành | Quy ước danh tính dịch vụ, kiểm thử hợp đồng, quản lý chính sách |
| Mã hóa và quản lý khóa chuyên biệt | Giảm rủi ro khi dữ liệu hoặc bản sao bị lộ | Phụ thuộc vào vòng đời khóa, chi phí quản trị | Luân chuyển, phân quyền và kế hoạch khôi phục khóa |
| Ghi nhật ký kiểm toán chi tiết | Tăng khả năng điều tra | Tăng lưu trữ và nguy cơ lộ dữ liệu trong log | Chỉ ghi trường cần thiết, giới hạn truy cập, quy định thời hạn lưu |
| Từ chối khi không thể xác minh quyền | Bảo toàn bí mật và toàn vẹn | Có thể ảnh hưởng sẵn sàng | Thiết kế dự phòng, trả lỗi rõ ràng, theo dõi sự cố |

Không có lựa chọn nào phù hợp cho mọi hệ thống. Ứng dụng nội bộ ít dữ liệu nhạy cảm và hệ thống thanh toán quy mô lớn có mức rủi ro khác nhau. Điều bắt buộc là **nêu rõ giả định, đối tượng bị ảnh hưởng, rủi ro còn lại và bằng chứng chấp nhận**.

## 8. Ghi quyết định bằng Architecture Decision Record (ADR)

Một ADR ngắn giúp nhóm phát triển hiểu lý do của ranh giới và cơ chế bảo vệ, đặc biệt khi yêu cầu hiệu năng hoặc thời gian triển khai gây áp lực thay đổi thiết kế.

Ví dụ:

```text
ADR-007: Thực thi phân quyền tài liệu tại Document Service

Trạng thái: Đã chấp nhận
Bối cảnh: Hệ thống phục vụ nhiều tổ chức. Gateway xác thực người dùng,
nhưng API tài liệu có nhiều đường gọi (web, mobile, tác vụ nền).

Quyết định:
- Mọi thao tác tài liệu đi qua Document Service.
- Service kiểm tra quyền trên từng hành động và tài nguyên.
- Truy vấn giới hạn tenantId từ ngữ cảnh danh tính đã xác minh.
- Không thể xác minh quyền => từ chối thao tác nhạy cảm.

Lựa chọn đã cân nhắc: Chỉ kiểm tra quyền tại gateway.
Lý do không chọn: Gateway không có đầy đủ ngữ cảnh tài nguyên;
các luồng nội bộ có thể bỏ qua cơ chế kiểm tra này.

Hệ quả: Tốn thêm chi phí truy vấn/chính sách; cần kiểm thử nhiều tenant,
kiểm thử thay đổi quyền và đo thời gian phản hồi.

Bằng chứng chấp nhận: Bộ kiểm thử truy cập chéo tenant, ghi/đọc trái quyền,
và lỗi dependency phân quyền đều đạt.
```

ADR không thay thế triển khai hoặc kiểm thử. Nó giữ lại **lý do của quyết định**, phạm vi áp dụng và điều kiện khiến nhóm cần xem xét lại quyết định đó.

## 9. Đưa thuộc tính bảo mật vào vòng đời phát triển

| Thời điểm | Câu hỏi bắt buộc | Đầu ra có thể kiểm chứng |
| --- | --- | --- |
| Xác định yêu cầu | Tài sản và kịch bản lạm dụng nào quan trọng? | Kịch bản bảo mật có tiêu chí chấp nhận |
| Thiết kế kiến trúc | Ranh giới tin cậy, trách nhiệm kiểm soát và điểm thực thi ở đâu? | Sơ đồ luồng dữ liệu, mô hình đe dọa, ADR |
| Triển khai | Các lớp bảo vệ có được áp dụng nhất quán trên mọi đường gọi không? | Mã, cấu hình, quy tắc phân quyền và review |
| Kiểm thử | Nếu gọi API trực tiếp, đổi tenant, mất dependency hoặc dùng quyền tối thiểu thì điều gì xảy ra? | Kiểm thử tích hợp, phân quyền, lỗi và cấu hình |
| Vận hành | Có phát hiện được lạm dụng, thu hồi quyền, luân chuyển bí mật và khôi phục an toàn không? | Giám sát, cảnh báo, diễn tập và quy trình ứng phó |

Ngoài unit test, nên có kiểm thử tích hợp hoặc end-to-end phản ánh đúng **đường đi thực tế của yêu cầu**: danh tính được xác minh, dịch vụ thực thi quyền, truy vấn được giới hạn và kết quả trả về không rò rỉ dữ liệu. Đánh giá kiến trúc cần được thực hiện lại khi thêm loại người dùng, API, kênh xử lý nền, dịch vụ bên thứ ba hoặc thay đổi mô hình lưu trữ.

### Checklist trước khi chấp nhận một thiết kế

- [ ] Xác định được tài sản quan trọng, người dùng, tác nhân dịch vụ và mức nhạy cảm dữ liệu.
- [ ] Sơ đồ thể hiện luồng dữ liệu, phụ thuộc và ranh giới tin cậy.
- [ ] Yêu cầu bảo mật được viết thành các kịch bản có tiêu chí kiểm chứng.
- [ ] Danh tính được xác minh và phân quyền được thực thi tại các điểm có đủ ngữ cảnh tài nguyên.
- [ ] Quyền của dịch vụ, người dùng, database và công cụ quản trị tuân thủ đặc quyền tối thiểu.
- [ ] Quyền mặc định bị giới hạn; đường quản trị, tính năng thử nghiệm và dữ liệu không cần thiết được thu hẹp.
- [ ] Có nhiều lớp bảo vệ độc lập; đã xem xét điều gì xảy ra nếu một lớp bị vượt qua.
- [ ] Lỗi xác thực, phân quyền và phụ thuộc nhạy cảm có hành vi an toàn được định nghĩa trước.
- [ ] Có kiểm thử truy cập trái quyền, trường hợp thất bại và các đường gọi ngoài giao diện.
- [ ] Đánh đổi, rủi ro còn lại và người chịu trách nhiệm đã được ghi nhận.

## 10. Câu hỏi tự đánh giá

1. Vì sao thêm HTTPS và màn hình đăng nhập chưa đủ để kết luận một kiến trúc an toàn?
2. Nếu gateway đã xác thực token, tại sao Document Service vẫn cần phân quyền trên từng tài liệu?
3. Ranh giới tin cậy giữa hai microservice có thể tồn tại dù cả hai chạy trong cùng mạng riêng không? Vì sao?
4. Khi hệ thống phân quyền bị lỗi, thiết kế của bạn xử lý việc đọc tài liệu nhạy cảm như thế nào? Điều này tác động ra sao đến tính sẵn sàng?
5. Nếu một service account bị lộ, những quyết định nào giúp giới hạn phạm vi ảnh hưởng?
6. Hãy viết một kịch bản bảo mật có tác nhân, kích thích, phản ứng và tiêu chí kiểm chứng cho chức năng **chia sẻ tài liệu**.

**Ghi nhớ:** Bảo mật trở thành thuộc tính kiến trúc khi các yêu cầu bảo vệ được thể hiện thành **ranh giới, trách nhiệm, chính sách, đường đi dữ liệu, phản ứng lỗi và bằng chứng kiểm chứng**. Khi đó, đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và giảm bề mặt tấn công là những lựa chọn thiết kế có thể đánh giá trước khi hệ thống đi vào vận hành.
