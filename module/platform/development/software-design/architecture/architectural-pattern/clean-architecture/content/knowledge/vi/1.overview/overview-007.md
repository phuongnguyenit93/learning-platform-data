# Tình huống phù hợp, chi phí ban đầu và giới hạn của Clean Architecture

Clean Architecture giúp **tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework**. Mục tiêu của việc tách này là để thay đổi phần kỹ thuật mà ít làm ảnh hưởng đến các quy tắc có giá trị lâu dài đối với hệ thống. Tuy nhiên, những ranh giới đó cần được thiết kế, nối kết và kiểm thử; vì vậy, Clean Architecture không phải lựa chọn mặc định cho mọi dự án.

Bài học này tập trung vào câu hỏi ra quyết định: **khi nào lợi ích về khả năng thay đổi và kiểm thử đủ lớn để bù cho chi phí thiết kế ban đầu?** Người học sẽ đánh giá tình huống phù hợp, nhận diện các loại chi phí, hiểu giới hạn của mô hình và chọn phạm vi áp dụng thực tế.

## 1. Cơ sở để đánh giá sự phù hợp

Theo **Dependency Rule**, phụ thuộc trong mã nguồn phải hướng về các chính sách phía trong: thành phần chứa quy tắc nghiệp vụ không được phụ thuộc trực tiếp vào controller, ORM, cơ sở dữ liệu, giao diện người dùng hay framework. Có thể hình dung quan hệ phụ thuộc như sau:

```mermaid
flowchart LR
    UI["HTTP / CLI / UI adapter"] --> UC["Use case"]
    DB["Database adapter"] --> PORT["Port / boundary do use case định nghĩa"]
    UC --> PORT
    UC --> ENTITY["Entity / chính sách nghiệp vụ"]
    ROOT["Composition root"] -. "khởi tạo và kết nối" .-> UI
    ROOT -. "khởi tạo và kết nối" .-> DB
    ROOT -. "khởi tạo và kết nối" .-> UC
```

Mũi tên liền biểu thị **phụ thuộc mã nguồn**. Ví dụ, use case được phép biết hợp đồng `OrderRepository` nhưng không biết `PrismaOrderRepository`. Adapter cụ thể triển khai hợp đồng đó; **composition root** khởi tạo các đối tượng và nối các phụ thuộc ở lúc chạy. Mũi tên nét đứt trong sơ đồ chỉ hoạt động kết nối, không phải quy định rằng chính sách nghiệp vụ được phép import composition root.

Khi xem xét có nên áp dụng kiến trúc này hay không, hãy phân biệt:

- **Chính sách nghiệp vụ**: quy tắc quyết định hệ thống được phép làm gì, chẳng hạn điều kiện hoàn trả, mức tín dụng hoặc cách tính phí.
- **Chi tiết thực thi**: nhận HTTP request, gọi SDK thanh toán, truy vấn dữ liệu, xuất thông báo, sử dụng framework.
- **Mức độ biến động**: phần nào thường thay đổi và phần nào có thể giữ ổn định qua nhiều đợt phát triển.

Clean Architecture mang lại lợi ích rõ nhất khi **chính sách cần ổn định và có thể kiểm thử độc lập**, trong khi chi tiết kỹ thuật hoặc kênh tương tác có khả năng thay đổi.

## 2. Những tình huống phù hợp

| Tình huống | Vì sao tách ranh giới có giá trị | Ranh giới nên chú trọng |
| --- | --- | --- |
| Nghiệp vụ phức tạp với nhiều ngoại lệ, chẳng hạn duyệt hoàn tiền hoặc tính phí bảo hiểm | Quy tắc cần được kiểm thử với nhiều trường hợp, không phụ thuộc dữ liệu thử nghiệm hay môi trường chạy | Entity, use case và các hợp đồng dữ liệu |
| Sản phẩm tồn tại lâu dài, yêu cầu thay đổi liên tục | Giảm phạm vi ảnh hưởng khi thêm quy tắc hoặc thay công nghệ; thuận lợi cho việc kiểm soát hồi quy | Các use case theo chức năng và bộ kiểm thử nghiệp vụ |
| Cùng nghiệp vụ phục vụ REST API, tác vụ theo lịch, hàng đợi hoặc ứng dụng quản trị | Nhiều điểm vào có thể sử dụng cùng một use case; không lặp quy tắc tại từng controller | Input boundary và các adapter ở phía ngoài |
| Cần tích hợp nhiều nhà cung cấp hoặc thay nhà cung cấp | Chính sách không gắn trực tiếp với SDK, định dạng dữ liệu hay cơ chế xác thực của đối tác | Output port và adapter tích hợp |
| Hệ thống cần kiểm thử quy tắc nhanh và ổn định | Có thể dùng fake/in-memory adapter để kiểm thử quyết định của use case, rồi kiểm thử riêng các adapter thật | Port, unit test cho chính sách và integration test cho adapter |
| Nhóm phát triển lớn, có người chịu trách nhiệm rõ cho từng miền chức năng | Ranh giới ngăn sự phụ thuộc tùy tiện và giúp review thay đổi ở đúng nơi | Module theo tính năng, quy tắc import và composition root |

Ví dụ, hệ thống thương mại điện tử phải xử lý đổi trả với nhiều điều kiện: số ngày kể từ giao hàng, loại hàng, trạng thái giao dịch, nhóm khách hàng và quy trình kiểm duyệt. Nếu logic này nằm trực tiếp trong HTTP controller và truy vấn ORM, việc bổ sung kênh xử lý từ hàng đợi hoặc thay cách lưu dữ liệu sẽ buộc nhóm sửa mã nghiệp vụ ở nhiều nơi. Khi đó, tách **use case phê duyệt đổi trả** cùng các port lưu trữ và thời gian có giá trị thực tế.

Ngược lại, lợi ích có thể rất nhỏ nếu dịch vụ chỉ cung cấp vài thao tác CRUD đơn giản và không chứa quy tắc nghiệp vụ đáng kể. Thêm nhiều interface và lớp trung gian trong tình huống đó chủ yếu làm tăng công việc đọc, sửa và bảo trì mã nguồn.

### Những câu hỏi nên trả lời trước khi chọn

1. **Quy tắc nghiệp vụ có độc lập với công nghệ không?** Có thể mô tả và kiểm thử quyết định chính mà không cần khởi chạy web server hay database?
2. **Điều gì thay đổi thường xuyên?** Quy tắc, nguồn dữ liệu, nhà cung cấp, kênh truy cập hay tất cả? Việc tách ranh giới có cô lập đúng loại thay đổi này không?
3. **Có nhiều luồng thực thi dùng chung chính sách không?** Chẳng hạn cùng tính phí cho API, xử lý đơn hàng theo lịch và job nhập dữ liệu?
4. **Hệ thống dự kiến được bảo trì bao lâu?** Số lần thay đổi trong tương lai có đủ để hoàn lại chi phí thiết lập và duy trì cấu trúc không?
5. **Nhóm có khả năng duy trì Dependency Rule không?** Các thành viên có hiểu rõ port, adapter, composition root và cách kiểm thử mỗi ranh giới?
6. **Có thể bắt đầu từ một chức năng nhiều rủi ro thay đổi không?** Một phạm vi nhỏ giúp kiểm chứng lợi ích trước khi mở rộng toàn hệ thống.

Không có một câu trả lời “có” duy nhất đủ để bắt buộc dùng Clean Architecture. Cần cân nhắc **tổng hợp độ phức tạp nghiệp vụ, khả năng thay đổi, tuổi thọ sản phẩm và năng lực nhóm**.

## 3. Các trường hợp nên chọn kiến trúc đơn giản hơn

| Bối cảnh | Lựa chọn thường hợp lý hơn | Khi nào nên đánh giá lại |
| --- | --- | --- |
| Prototype để xác thực ý tưởng, yêu cầu còn thay đổi nhanh | Một ứng dụng đơn giản có cấu trúc theo tính năng, tránh thiết kế nhiều port chưa có nhu cầu | Khi quy tắc cốt lõi bắt đầu ổn định và sản phẩm được phát triển dài hạn |
| Dịch vụ CRUD mỏng, chủ yếu kiểm tra dữ liệu đầu vào và gọi database | Controller–service–repository với trách nhiệm rõ ràng | Khi service có nhiều nhánh nghiệp vụ hoặc nhiều kênh thực thi |
| Công cụ nội bộ nhỏ, vòng đời ngắn, ít người bảo trì | Module/layer đơn giản, kiểm thử các luồng quan trọng | Khi công cụ trở thành hệ thống lâu dài hoặc có nhiều tích hợp |
| Mã gần như hoàn toàn gắn với một công nghệ cụ thể, ví dụ bộ chuyển đổi định dạng của một SDK | Đóng gói thành adapter hoặc module chuyên biệt | Khi phát sinh chính sách nghiệp vụ độc lập hoặc cần hỗ trợ nhà cung cấp khác |
| Hệ thống cũ còn thiếu test, khó xác định quy tắc và người sở hữu | Bổ sung characterization test, xác định ranh giới từng chức năng trước | Khi đã có bằng chứng về các hành vi cần bảo toàn và các điểm tách phù hợp |

Một hệ thống hoàn toàn có thể kết hợp cách làm: **chức năng có nhiều quy tắc quan trọng** dùng use case và port, còn chức năng CRUD đơn giản giữ cấu trúc gọn hơn. Điều cốt lõi là không để sự đơn giản ở phần ngoài kéo logic nghiệp vụ quan trọng phụ thuộc ngược vào framework.

## 4. Chi phí ban đầu phải trả

Việc tách chính sách khỏi hạ tầng đòi hỏi những công việc có thể nhìn thấy ngay, trong khi phần lợi ích thường xuất hiện ở các lần thay đổi sau.

| Khoản chi phí | Công việc thực tế | Rủi ro nếu áp dụng máy móc |
| --- | --- | --- |
| Phân tích miền nghiệp vụ | Xác định entity, bất biến, use case và phần nào thực sự là chính sách | Đặt tên lớp theo kỹ thuật thay vì theo hành vi nghiệp vụ |
| Thiết kế boundary và port | Xác định input/output, kiểu dữ liệu và phương thức cần thiết | Tạo interface cho mọi class dù không có ranh giới biến động |
| Viết adapter | Chuyển đổi giữa mô hình nghiệp vụ và HTTP, ORM, SDK, message | Lặp DTO, mapping và logic chuyển đổi không cần thiết |
| Composition root | Cấu hình dependency injection, vòng đời đối tượng và implementation cụ thể | Khởi tạo phân tán, service locator hoặc dependency ẩn |
| Xây dựng kiểm thử | Unit test cho chính sách, integration test cho adapter và kiểm thử luồng chính | Chỉ dùng mock rồi tưởng rằng hệ thống đã tích hợp đúng |
| Đào tạo và review | Thống nhất hướng phụ thuộc, tổ chức package/module và quy ước code review | Mỗi nhóm hiểu port/adapter khác nhau, phát sinh cấu trúc không nhất quán |
| Duy trì ranh giới | Kiểm tra import và xử lý thay đổi hợp đồng qua các lớp | Chấp nhận “đi tắt” khiến nghiệp vụ lại phụ thuộc ORM hoặc framework |

**Chi phí ban đầu không chỉ là số lượng file tăng lên.** Chi phí lớn hơn thường nằm ở việc khám phá chính sách thật, chọn ranh giới có ý nghĩa và giữ chúng nhất quán. Nếu hiểu sai nghiệp vụ hoặc chia port sai vị trí, hệ thống vẫn có thể khó thay đổi dù có đầy đủ các folder `domain`, `application`, `infrastructure`.

### Hiểu điểm hòa vốn

Có thể xem tổng chi phí theo vòng đời là:

```text
Tổng chi phí ≈ chi phí thiết kế ban đầu
             + chi phí sửa đổi qua các lần yêu cầu thay đổi
             + chi phí kiểm thử, sửa lỗi và vận hành
```

Clean Architecture thường **tăng phần đầu**, với kỳ vọng **giảm một phần chi phí thay đổi và kiểm thử về sau**. Kỳ vọng này chỉ trở thành hiện thực khi ranh giới đúng với các điểm biến động và nhóm thực sự tuân thủ Dependency Rule. Không có tỷ lệ tiết kiệm hay mốc số lượng lớp áp dụng chung cho mọi dự án.

Ví dụ minh họa: một tính năng ban đầu chỉ có một API và một cách lưu trữ có thể được triển khai rất nhanh bằng service gọi ORM trực tiếp. Nếu sau đó có thêm job xử lý, nhà cung cấp khác và nhiều quy tắc phê duyệt, nhóm phải chi phí để tách logic đã lẫn với HTTP và ORM. Trong một sản phẩm dự đoán trước được những thay đổi như vậy, thiết lập ranh giới sớm có thể rẻ hơn việc tách lại sau. Nhưng nếu các thay đổi không xảy ra, kiến trúc nhiều lớp tạo chi phí mà không đem lại lợi ích tương ứng.

## 5. Ví dụ: chi phí thêm vào để đổi lấy khả năng kiểm thử và thay adapter

Xét chính sách ví dụ: chỉ cho phép yêu cầu trả hàng khi đơn **đã giao** và trong vòng **14 × 24 giờ** từ thời điểm giao. Đây là quy tắc giả định nhằm minh họa cách thiết kế, không phải chính sách áp dụng cho mọi cửa hàng.

Cách cài đặt ghép chặt thường đặt truy vấn ORM, kiểm tra thời hạn và trả HTTP response cùng một controller. Một bài kiểm thử quy tắc sẽ phải chuẩn bị database, request/response và có thể cả thời gian hệ thống thực. Khi cần chạy từ hàng đợi, phần quyết định dễ bị sao chép.

Với Clean Architecture, use case nhận port do phía application định nghĩa và không import HTTP hay thư viện ORM:

```typescript
type Order = {
  id: string;
  status: "DELIVERED" | "RETURN_APPROVED" | "CANCELLED";
  deliveredAt: Date;
};

interface OrderRepository {
  findById(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

interface Clock {
  now(): Date;
}

class ApproveReturn {
  constructor(
    private readonly orders: OrderRepository,
    private readonly clock: Clock
  ) {}

  async execute(orderId: string) {
    const order = await this.orders.findById(orderId);

    if (!order || order.status !== "DELIVERED") {
      return { approved: false, reason: "NOT_ELIGIBLE" };
    }

    const elapsedMs =
      this.clock.now().getTime() - order.deliveredAt.getTime();
    const returnWindowMs = 14 * 24 * 60 * 60 * 1000;

    if (elapsedMs < 0 || elapsedMs > returnWindowMs) {
      return { approved: false, reason: "OUT_OF_WINDOW" };
    }

    await this.orders.save({ ...order, status: "RETURN_APPROVED" });
    return { approved: true };
  }
}
```

**Phần phải xây thêm**: `OrderRepository`, `Clock`, adapter truy vấn dữ liệu thật, adapter lấy thời gian và composition root truyền các implementation vào `ApproveReturn`. HTTP controller chuyển input thành `orderId`, gọi use case rồi ánh xạ kết quả thành status code. Nếu có job từ hàng đợi, job có thể gọi cùng use case theo hợp đồng của nó.

**Phần thu được**: có thể kiểm thử kịch bản đúng hạn, quá hạn, trạng thái không phù hợp và đơn không tồn tại với một repository in-memory cùng clock cố định. Việc đổi ORM chỉ sửa adapter liên quan, miễn là hợp đồng và ngữ nghĩa nghiệp vụ vẫn tương thích. Vẫn cần integration test để xác nhận mapping, truy vấn và transaction với database thực hoạt động đúng.

Ví dụ trên đã giản lược nhiều việc của hệ thống thật: xử lý nhiều yêu cầu đồng thời, kiểm soát transaction, lỗi I/O và cách diễn giải “14 ngày theo lịch” so với “14 × 24 giờ”. Các vấn đề đó **không tự được giải quyết** bởi việc thêm interface. Chúng cần chính sách và cơ chế thực thi được xác định rõ.

## 6. Giới hạn mà Clean Architecture không giải quyết thay

### 6.1. Tách phụ thuộc không đồng nghĩa đơn giản hóa nghiệp vụ

Khi nghiệp vụ vốn có quá nhiều quy tắc, exception hoặc trạng thái mâu thuẫn, đổi cấu trúc package không tự làm chính sách trở nên dễ hiểu. Nhóm vẫn cần mô hình miền phù hợp, xác nhận yêu cầu với chuyên gia nghiệp vụ và kiểm thử các bất biến quan trọng.

Ngược lại, chia mỗi hành động nhỏ thành nhiều class `UseCase`, `Port`, `Mapper` mà không có mục đích rõ ràng có thể khiến luồng đơn giản trở nên khó lần theo hơn.

### 6.2. Không tự bảo đảm hiệu năng hoặc khả năng mở rộng

Mỗi boundary có thể kèm mapping và lời gọi gián tiếp. Những chi phí này thường nhỏ so với truy vấn mạng hoặc database, nhưng **không nên mặc định là không đáng kể**: hệ thống xử lý dữ liệu lớn, thời gian thực hoặc cần truy vấn tối ưu có thể bị ảnh hưởng bởi cách phân lớp.

Clean Architecture không tự khắc phục truy vấn N+1, khóa database, cache sai, độ trễ dịch vụ ngoài hay thuật toán kém. Hãy đo hiệu năng theo luồng thực tế. Với báo cáo hoặc truy vấn đọc phức tạp, có thể dùng **read model/query adapter chuyên biệt** mà vẫn để quy tắc nghiệp vụ quan trọng ở phía trong; không cần ép mọi truy vấn đi qua một mô hình entity giàu hành vi.

### 6.3. Không tự bảo đảm tính nhất quán và độ tin cậy

Use case gọi hai adapter không tự tạo transaction nguyên tử giữa database và dịch vụ ngoài. Các hệ thống cần thiết kế rõ ràng transaction boundary, idempotency, retry, outbox hoặc cơ chế bù trừ khi thích hợp. Tương tự, phân tách port không thay thế kiểm soát truy cập, bảo mật dữ liệu, quan sát hệ thống và vận hành sự cố.

Ranh giới kiến trúc làm nơi ra quyết định rõ hơn, nhưng **cơ chế đảm bảo đúng đắn khi chạy** vẫn phải được xây dựng và kiểm chứng.

### 6.4. Không giúp thay công nghệ “miễn phí”

Port có thể giảm sự phụ thuộc vào một thư viện, nhưng đổi database quan hệ sang dạng tài liệu có thể thay đổi cả khả năng truy vấn, nhất quán và mô hình dữ liệu. Khi khác biệt về ngữ nghĩa lan đến chính sách nghiệp vụ, chỉ viết adapter mới là chưa đủ.

Tương tự, nếu port lộ các khái niệm `PrismaClient`, `HttpRequest`, `JpaEntity` hoặc cú pháp SQL, Dependency Rule có thể trông đúng ở mức thư mục nhưng việc cô lập công nghệ đã thất bại.

### 6.5. Không tự tạo ranh giới tổ chức hoặc dịch vụ

Một hệ thống có Clean Architecture vẫn có thể là **monolith**; không bắt buộc tách thành microservice. Ngược lại, nhiều microservice chưa chắc có chính sách độc lập với framework. Việc chọn ranh giới triển khai, quyền sở hữu dữ liệu và giao tiếp liên dịch vụ là các quyết định khác, cần đánh giá riêng.

### 6.6. Không có cấu trúc thư mục duy nhất đúng

Bốn vòng tròn khái niệm không có nghĩa mọi project phải tạo đúng bốn folder, một interface cho mỗi class hoặc một DTO cho mỗi bước. Điều phải giữ là **hướng phụ thuộc mã nguồn và ranh giới giữa chính sách với chi tiết thực thi**. Nên tổ chức theo chức năng nếu điều đó giúp người đọc tìm trọn một use case dễ hơn.

## 7. Những cách áp dụng sai thường gặp

| Dấu hiệu | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| “Interface hóa” mọi class, kể cả logic thuần không có biến thể | Quá nhiều lớp chuyển tiếp, tăng công sức đọc và sửa | Chỉ tạo port ở ranh giới có phụ thuộc cần đảo chiều hoặc có nhu cầu thay thế/kiểm thử |
| Use case trả về HTTP response hoặc import entity của ORM | Quy tắc lại phụ thuộc giao thức và lưu trữ | Đặt DTO/boundary phù hợp phía application; ánh xạ HTTP/ORM ở adapter |
| Tạo một generic repository khổng lồ để dùng cho mọi miền | Port bị kéo theo thao tác dữ liệu chung, không thể hiện nhu cầu use case | Thiết kế phương thức theo mục đích sử dụng và giới hạn của miền |
| Chỉ kiểm thử use case bằng mock, bỏ qua adapter thật | Hợp đồng có vẻ đúng nhưng truy vấn, mapping hoặc transaction có thể sai | Kết hợp unit test chính sách với integration/contract test cho adapter |
| Chuyển toàn bộ hệ thống cũ sang cấu trúc mới trong một lần | Phạm vi thay đổi lớn, khó phân biệt lỗi kiến trúc với hồi quy nghiệp vụ | Tách dần theo chức năng có lợi ích rõ và giữ các bài test hành vi hiện hữu |
| Ràng buộc use case vào dependency injection container | Khó kiểm thử và khó chuyển framework | Dùng constructor injection hoặc cách truyền phụ thuộc không gắn với framework tại lõi |
| Tách use case nhưng vẫn lặp quy tắc tại controller, job và listener | Nhiều nguồn sự thật, thay đổi chính sách dễ bỏ sót | Đưa quyết định nghiệp vụ về một nơi; adapter chỉ chuyển đổi giao thức và điều phối đầu vào |

Không phải mọi kiểu trùng lặp đều đáng loại bỏ: một số validation thuộc giao thức nhận dữ liệu, một số là **bất biến nghiệp vụ** phải được kiểm tra dù yêu cầu đến từ HTTP, CLI hay hàng đợi. Việc đặt đúng trách nhiệm quan trọng hơn mục tiêu “không lặp một dòng nào”.

## 8. Lộ trình áp dụng từng phần, kiểm chứng được hiệu quả

Một cách giảm rủi ro là bắt đầu với một **vertical slice** có quy tắc đáng kể và thường phải sửa, chẳng hạn “duyệt đổi trả”:

1. **Chọn một chức năng cụ thể và ghi nhận vấn đề hiện tại.** Ví dụ: khi bổ sung kênh nhập đơn mới, nhóm phải sửa cùng quy tắc tại hai controller; unit test buộc kết nối database.
2. **Ghi lại các trường hợp nghiệp vụ và kiểm thử hành vi đang có.** Với hệ thống cũ, bổ sung characterization test trước khi tái cấu trúc để bảo toàn kết quả đúng.
3. **Định nghĩa chính sách độc lập.** Tách entity hoặc hàm nghiệp vụ thuần và use case điều phối; xác định input, output và bất biến quan trọng.
4. **Tạo port tối thiểu tại điểm tiếp xúc hạ tầng.** Viết adapter hiện tại để thực thi port, đưa wiring về composition root, giữ controller mỏng.
5. **Kiểm thử đúng tầng.** Unit test cho các nhánh chính sách, integration test cho adapter và một số end-to-end test cho luồng người dùng quan trọng; kiểm tra chiều import để phát hiện phụ thuộc ngược.
6. **Đánh giá sau các thay đổi thực tế.** So sánh độ dễ hiểu, phạm vi file phải sửa, thời gian chạy test và lỗi hồi quy. Chỉ mở rộng kiểu tổ chức này đến các chức năng khác khi có bằng chứng nó mang lại lợi ích.

Trong dự án đã triển khai, bước cuối rất quan trọng: hoàn thành việc “chuyển folder” chưa chứng minh được kiến trúc tốt hơn. Có thể chọn dừng ở một mô hình **lai** nếu các chức năng còn lại vẫn đơn giản và ít biến động.

## 9. Ma trận quyết định thực hành

| Bối cảnh quan sát | Cách áp dụng gợi ý | Điều cần xác nhận |
| --- | --- | --- |
| Quy tắc nghiệp vụ phức tạp, có nhiều tích hợp và nhiều lần thay đổi dự kiến | Áp dụng Clean Architecture rõ ràng cho miền trọng tâm: entity, use case, port, adapter, composition root | Ranh giới có thực sự bảo vệ chính sách khỏi chi tiết kỹ thuật không? |
| Có một số luồng nghiệp vụ quan trọng, phần còn lại chủ yếu CRUD | Áp dụng có chọn lọc cho luồng quan trọng; phần đơn giản dùng module/layer gọn | Các chức năng có trách nhiệm rõ và không sao chép chính sách không? |
| Chức năng nhỏ, ít quy tắc, thời gian làm sản phẩm ngắn | Ưu tiên tổ chức đơn giản, giữ mã dễ đọc và test được | Có dấu hiệu độ phức tạp, kênh tương tác hoặc tuổi thọ sản phẩm tăng lên không? |
| Legacy system đang khó kiểm thử và gắn chặt framework | Tách từng luồng sau khi có kiểm thử bảo vệ hành vi | Có kiểm soát được lỗi hồi quy và chi phí migration theo từng bước không? |

**Nguyên tắc chọn lựa:** chỉ thêm ranh giới khi ranh giới đó bảo vệ một chính sách quan trọng, cô lập một phụ thuộc hay thay đổi, hoặc tạo khả năng kiểm thử có giá trị. Nếu một abstraction không phục vụ điều nào trong các mục tiêu trên, hãy xem xét loại bỏ hoặc trì hoãn nó.

## 10. Câu hỏi tự kiểm tra

1. Vì sao một ứng dụng CRUD nhỏ có thể bị tăng tổng chi phí khi áp dụng đầy đủ Clean Architecture ngay từ đầu?
2. Nếu một use case không import ORM nhưng output port trả ra đối tượng đặc thù ORM, ranh giới đã thực sự cô lập database chưa? Vì sao?
3. Khi thay nhà cung cấp thanh toán, những phần nào thường nên được sửa? Có trường hợp nào phải sửa cả chính sách nghiệp vụ không?
4. Unit test use case chạy được không cần database có chứng minh transaction và retry hoạt động đúng trong môi trường thật không? Cần bổ sung kiểu kiểm thử nào?
5. Với hệ thống cũ có nhiều controller chứa cùng quy tắc, bạn sẽ chọn chức năng nào để tách trước và dùng chỉ dấu gì để kiểm tra lợi ích?

**Kết luận:** Clean Architecture là khoản đầu tư vào **khả năng thay đổi có kiểm soát**. Khoản đầu tư này hợp lý nhất khi chính sách nghiệp vụ đủ quan trọng, có vòng đời dài hoặc phải phục vụ nhiều cách tương tác, trong khi database, giao diện và framework là chi tiết có thể biến động. Áp dụng đúng nghĩa là giữ Dependency Rule, thiết kế port/adapter theo nhu cầu thật, nối phụ thuộc tại composition root và kiểm thử cả chính sách lẫn hạ tầng. Giới hạn về hiệu năng, giao dịch, tính đúng đắn và năng lực nhóm vẫn cần được xử lý như những quyết định kỹ thuật riêng.
