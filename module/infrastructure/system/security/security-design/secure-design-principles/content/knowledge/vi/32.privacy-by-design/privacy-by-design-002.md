# Data minimization từ kiến trúc

## 1. Giảm thiểu dữ liệu là một quyết định kiến trúc

**Data minimization** (giảm thiểu dữ liệu) là nguyên tắc chỉ thu thập, sử dụng, chia sẻ và lưu giữ dữ liệu phù hợp với **mục đích cụ thể, cần thiết và đã xác định**. Trong kiến trúc hệ thống, câu hỏi quan trọng không chỉ là “dữ liệu này có thể lưu được không?” mà là “thành phần nào thực sự cần dữ liệu nào, ở độ chi tiết nào, trong bao lâu và để thực hiện thao tác gì?”.

Giả sử một dịch vụ thương mại điện tử cần giao đơn hàng. Hệ thống giao nhận có thể cần tên người nhận, địa chỉ và một phương thức liên hệ trong khoảng thời gian giao hàng. Nhưng hệ thống thống kê tỷ lệ giao thành công thường chỉ cần mã đơn hàng, trạng thái và thông tin tổng hợp theo vùng. Nếu toàn bộ dịch vụ đều nhận bảng thông tin khách hàng đầy đủ, dữ liệu không cần thiết sẽ lan sang log, cache, hàng đợi, bản sao phân tích và hệ thống bên thứ ba.

Data minimization tốt phải được thiết kế **trước khi dữ liệu bước vào hệ thống** và thực thi tiếp ở mọi ranh giới. Xóa bớt cột sau khi đã sao chép dữ liệu tới mười nơi khó hơn nhiều so với thiết kế mỗi nơi chỉ nhận phần dữ liệu cần thiết ngay từ đầu.

Trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, giảm thiểu dữ liệu kết nối trực tiếp với:

- **Đặc quyền tối thiểu:** dịch vụ chỉ đọc những trường cần cho nhiệm vụ và chỉ trong phạm vi được cấp quyền.
- **Mặc định an toàn:** trường hoặc mục đích chưa được phê duyệt không tự động được thu thập, xuất ra API hoặc nhân bản.
- **Phòng vệ chiều sâu:** giới hạn dữ liệu ở tầng biểu mẫu, API, dịch vụ, sự kiện, kho lưu trữ và kênh quan sát.
- **Xử lý lỗi theo hướng bảo vệ:** lỗi xác minh quyền không được làm lộ toàn bộ hồ sơ để “dễ debug”.
- **Ranh giới tin cậy:** mỗi lần dữ liệu đi qua dịch vụ, tenant, nhà cung cấp hoặc vùng lưu trữ là một điểm phải quyết định lại phạm vi dữ liệu cần chuyển.
- **Giảm bề mặt tấn công:** ít dữ liệu nhạy cảm hơn đồng nghĩa ít nơi chứa, xử lý, sao chép hoặc có thể làm rò rỉ dữ liệu hơn.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt giảm thiểu dữ liệu với mã hóa, ẩn thông tin và quản lý quyền truy cập.
2. Tạo ánh xạ **mục đích → trường dữ liệu → thành phần → thời hạn → căn cứ xử lý**.
3. Thiết kế API, event, database và log chỉ chứa dữ liệu cần thiết.
4. Nhận diện dữ liệu phái sinh, bản sao, cache, backup và telemetry dễ bị bỏ sót.
5. Xây dựng cơ chế giới hạn vòng đời và xác minh việc xóa hoặc ngừng sử dụng dữ liệu.
6. Đánh giá trade-off giữa độ chính xác nghiệp vụ, hiệu năng, khả năng điều tra và quyền riêng tư.

## 2. Phân biệt các biện pháp bảo vệ dữ liệu

| Biện pháp | Câu hỏi chính | Ví dụ | Giới hạn cần hiểu |
| --- | --- | --- | --- |
| **Data minimization** | Có cần trường dữ liệu này cho mục đích này không? | Analytics chỉ nhận nhóm khu vực thay vì địa chỉ nhà | Phải xem xét xuyên suốt luồng dữ liệu và bản sao |
| **Purpose limitation** | Dữ liệu được sử dụng cho mục đích đã xác định nào? | Địa chỉ giao hàng không mặc nhiên được dùng cho quảng cáo | Một trường có thể cần cho mục đích A nhưng không được tự động dùng cho B |
| **Access control** | Ai được phép đọc/ghi? | Chỉ dịch vụ giao nhận đọc địa chỉ | Dữ liệu thừa vẫn tồn tại và vẫn có nguy cơ bị lộ |
| **Encryption** | Ai có thể giải mã hoặc quan sát khi truyền/lưu? | Mã hóa địa chỉ khi lưu | Dịch vụ có quyền giải mã vẫn xử lý dữ liệu đã thu thập |
| **Pseudonymization** | Có thể thay định danh trực tiếp bằng mã thay thế không? | Sử dụng customer_ref thay email | Dữ liệu vẫn có thể liên kết lại với cá nhân qua khóa ánh xạ |
| **Aggregation** | Có thể dùng số liệu nhóm thay cho bản ghi cá nhân không? | Số đơn thành công theo ngày, theo vùng | Nhóm nhỏ hoặc kết hợp với dữ liệu khác vẫn có thể tiết lộ thông tin |
| **Retention/deletion** | Cần giữ dữ liệu đến khi nào? | Xóa liên hệ giao hàng sau khi mục đích hết hiệu lực | Cần xử lý cả cache, sự kiện, bản sao và backup |

**Mã hóa không thay thế data minimization.** Mã hóa toàn bộ hồ sơ khách hàng rồi phân phối tới mọi dịch vụ vẫn tạo ra các đường truy cập thừa. Tương tự, đổi email thành hash không mặc nhiên làm dữ liệu vô danh: email có miền giá trị dễ đoán, hash có thể bị thử đoán và còn khả năng liên kết qua dữ liệu khác.

Không phải tất cả dữ liệu có liên quan đến một người đều bị cấm thu thập; nguyên tắc là có **lý do cần thiết rõ ràng, phạm vi phù hợp và thời hạn phù hợp**. Khi áp dụng vào thực tế, các quyết định còn phải được đối chiếu với yêu cầu pháp luật, hợp đồng và chính sách của tổ chức tại khu vực hoạt động. Bài này tập trung vào thiết kế kỹ thuật, không ấn định thời hạn lưu giữ có giá trị pháp lý cho mọi hệ thống.

## 3. Định nghĩa “cần thiết” bằng hợp đồng mục đích và dữ liệu

Một quyết định thu thập có thể được mô tả bằng bộ sáu thành phần:

~~~text
Mục đích -> Thao tác -> Trường dữ liệu -> Độ chi tiết
         -> Người/tiến trình nhận -> Thời hạn + điều kiện kết thúc
~~~

Chẳng hạn, “cải thiện trải nghiệm khách hàng” là mục đích quá rộng để biện minh cho việc giữ mọi trường. Mục đích hẹp hơn, có thể kiểm chứng là “tính tỷ lệ giao hàng đúng hẹn theo tỉnh và theo tuần”. Với mục đích này, các trường tối thiểu có thể là tuần, mã tỉnh, tổng số đơn và số đơn giao đúng hẹn; có thể không cần tên người nhận, số điện thoại, địa chỉ chi tiết hoặc lịch sử duyệt sản phẩm.

### 3.1. Một bảng quyết định mẫu

Giả định hệ thống có các chức năng đặt hàng, thanh toán, giao nhận, hỗ trợ và phân tích:

| Mục đích | Dữ liệu cần dùng | Dữ liệu không nên truyền kèm | Thành phần nhận | Khi nào xem xét xóa/thu gọn |
| --- | --- | --- | --- | --- |
| Xác thực phiên | Session reference, thời điểm hết hạn, trạng thái tài khoản | Địa chỉ giao hàng, lịch sử đơn hàng | Identity service | Khi phiên hết hạn hoặc bị thu hồi |
| Tạo đơn | Cart reference, sản phẩm, số lượng, tổng tiền, customer reference | Ngày sinh, toàn bộ lịch sử thao tác | Order service | Theo vòng đời đơn và nghĩa vụ lưu chứng từ |
| Giao hàng | Order reference, địa chỉ nhận, phương thức liên hệ cần thiết | Chi tiết thanh toán, sở thích mua sắm | Delivery service | Khi hoàn thành giao nhận và hết thời hạn cần xử lý phát sinh |
| Thanh toán | Số tiền, tiền tệ, order reference, token do nhà cung cấp cấp | Số thẻ nguyên vẹn, địa chỉ giao hàng nếu bên thanh toán không cần | Payment service / provider | Theo thời hạn xử lý giao dịch và nghĩa vụ lưu trữ |
| Thống kê hiệu suất | Mã vùng ở độ chi tiết phù hợp, ngày/tuần, trạng thái đơn | Tên, email, số điện thoại, địa chỉ chính xác | Analytics pipeline | Theo cửa sổ phân tích và chính sách dữ liệu tổng hợp |
| Hỗ trợ khách hàng | Mã yêu cầu, trạng thái đơn, thông tin liên hệ cần dùng cho ca hỗ trợ | Toàn bộ hồ sơ và dữ liệu xác thực nhạy cảm | Support service | Khi vụ việc kết thúc, trừ phần cần giữ theo nghĩa vụ áp dụng |

Các ví dụ về thời điểm xóa nêu **điều kiện nghiệp vụ**, chưa phải chính sách giữ dữ liệu hoàn chỉnh. Phải xác định thời hạn cụ thể theo loại dữ liệu và yêu cầu thực tế; không thể áp một TTL cho tất cả đơn hàng hoặc chứng từ.

### 3.2. Các câu hỏi sàng lọc trước khi thêm trường

Với mỗi trường đề xuất, người thiết kế yêu cầu nhóm nghiệp vụ trả lời:

1. **Mục đích cụ thể:** tác vụ nào sẽ không thực hiện được nếu thiếu trường đó?
2. **Lựa chọn ít dữ liệu hơn:** có thể dùng cờ đúng/sai, khoảng giá trị, mã vùng hoặc mã tham chiếu thay dữ liệu gốc không?
3. **Thời điểm:** có cần thu thập ngay khi đăng ký, hay chỉ khi người dùng thực hiện thao tác sử dụng?
4. **Nơi xử lý:** có cần gửi khỏi thiết bị, khỏi service sở hữu dữ liệu hoặc khỏi tổ chức không?
5. **Độ chính xác:** cần địa chỉ đầy đủ, mã bưu chính, tỉnh, hay chỉ số liệu tổng hợp?
6. **Thời hạn:** dấu hiệu nào cho biết mục đích đã kết thúc, và phải làm gì với bản sao?
7. **Lựa chọn người dùng và căn cứ xử lý:** dữ liệu tùy chọn có được phân biệt rõ với dữ liệu bắt buộc không?
8. **Giá phải trả:** dữ liệu đó làm tăng nguy cơ lộ, liên kết hồ sơ hoặc lạm dụng theo cách nào?

Nếu không có câu trả lời kiểm chứng được cho câu 1, trường đó chưa nên xuất hiện trong hợp đồng dữ liệu. Nếu có câu trả lời nhưng câu 2–6 có phương án tiết kiệm hơn, cần giải thích vì sao vẫn chọn phương án thu thập rộng hơn.

## 4. Bắt đầu bằng sơ đồ dữ liệu và ranh giới tin cậy

Hãy liệt kê **data source**, hệ thống xử lý, data sink và các đường xuất dữ liệu. Không chỉ vẽ database chính; cần cả hệ thống hỗ trợ, quan sát, ETL, công cụ quản trị và nhà cung cấp.

~~~text
 [Người dùng / Thiết bị]
           |
           | Form đặt hàng (chỉ trường cần cho checkout)
           v
 +---------------------+
 | API Gateway / BFF   |  <- Trust boundary: client -> backend
 +---------------------+
           |
           v
 +---------------------+      +----------------------+
 | Order Service       |----->| Payment Service      |
 | order_id, line items|      | amount, payment token|
 +---------------------+      +----------------------+
           |
           | order_id + delivery_ref (không gửi toàn bộ hồ sơ)
           v
 +---------------------+      +----------------------+
 | Delivery Service    |----->| Delivery Provider    |
 | contact, address    |      | dữ liệu giao nhận cần|
 +---------------------+      +----------------------+
           |
           | status + vùng ở mức cần dùng
           v
 +---------------------+
 | Analytics           |
 | dữ liệu tổng hợp    |
 +---------------------+

 Bên cạnh mỗi mũi tên: kiểm tra mục đích, trường, quyền, TTL và bản sao.
~~~

Các ranh giới cần được ghi rõ:

- **Client → Server:** input có thể do người dùng hoặc attacker kiểm soát; server không chấp nhận mọi trường chỉ vì client gửi.
- **Service → Service:** service nhận chỉ được nhận trường cần thiết cho tác vụ và có quyền phù hợp.
- **Tenant → Tenant:** mã tham chiếu đơn hàng không được cho phép vượt tenant, kể cả khi payload đã tối giản.
- **Tổ chức → Bên thứ ba:** payload cần được thiết kế riêng theo hợp đồng và nhu cầu thực tế của provider.
- **Production → Analytics/Support/Observability:** đường đọc “phụ trợ” vẫn có thể tạo bản sao nhạy cảm tồn tại lâu hơn dữ liệu gốc.
- **Vùng vận hành → Backup/Archive:** bản sao phục hồi không tự biến mất khi bản ghi chính được xóa.

Trên mỗi cạnh của sơ đồ, gắn nhãn:

~~~text
[Purpose] + [Data fields] + [Sensitivity] + [Allowed recipient]
          + [Access check] + [Retention] + [Audit owner]
~~~

Như vậy, ranh giới tin cậy không còn là đường vẽ trừu tượng: nó trở thành nơi kiểm tra dữ liệu nào thực sự được phép đi qua.

## 5. Thu thập tối thiểu ngay tại giao diện và API

### 5.1. Thu thập theo thời điểm sử dụng

Không nên yêu cầu địa chỉ nhà, số điện thoại, ngày sinh hoặc thông tin nghề nghiệp ở bước đăng ký nếu chức năng tạo tài khoản không cần chúng. Chỉ yêu cầu thông tin giao hàng khi khách thực sự chọn giao hàng; chỉ yêu cầu thông tin bổ sung cho dịch vụ hoặc vùng có điều kiện tương ứng.

**Progressive collection** nghĩa là hỏi dữ liệu đúng lúc phát sinh tác vụ, giải thích mục đích và chỉ lấy phần cần thiết. Cần lưu ý trải nghiệm người dùng: số lần hỏi tăng có thể gây bất tiện; có thể lưu lựa chọn cho người dùng nếu cần, nhưng phải có mục đích và chính sách giữ dữ liệu riêng, không mặc định lưu mãi.

Nếu chỉ cần biết người dùng **đủ 18 tuổi**, một kết quả xác minh tuổi hoặc thông tin khẳng định điều kiện có thể là phương án ít dữ liệu hơn so với lưu toàn bộ ngày sinh và ảnh giấy tờ. Tuy nhiên, phải đánh giá độ tin cậy của bên xác minh, khả năng giả mạo, thời hạn hiệu lực và nghĩa vụ chứng minh trước khi chọn mô hình này.

### 5.2. API dùng allowlist, không dùng “nhận tất cả rồi bỏ dần”

Sai lầm thường gặp là chuyển toàn bộ input thành bản ghi:

~~~typescript
// Không nên: body có thể chứa các trường không nằm trong hợp đồng.
await orders.create({ ...req.body, customerId: req.user.id });
~~~

Thiết kế có kiểm soát tốt hơn nên:

1. Xác thực schema đầu vào bằng **allowlist**.
2. Từ chối hoặc loại các trường ngoài hợp đồng theo chính sách nhất quán; với API nhạy cảm nên ưu tiên từ chối để phát hiện lỗi tích hợp.
3. Lấy danh tính, tenant và quyền từ ngữ cảnh xác thực tin cậy ở server.
4. Chỉ ánh xạ trường đã phê duyệt vào model lưu trữ.
5. Chỉ trả về các trường thuộc response contract của caller.

Ví dụ TypeScript dùng Zod (giả định đã có middleware xác thực):

~~~typescript
import { z } from "zod";

const CreateOrderInput = z.object({
  cartId: z.string().uuid(),
  destinationRef: z.string().uuid(),
  shippingOptionId: z.string().uuid()
}).strict();

type Principal = { userId: string; tenantId: string };

async function createOrder(rawBody: unknown, principal: Principal) {
  const input = CreateOrderInput.parse(rawBody);

  // Kiểm tra cart và destinationRef thuộc đúng tenant/người dùng.
  // Không được dựa vào UUID hoặc schema validation như một phép kiểm quyền.
  await authorizeCart(principal, input.cartId);
  await authorizeDestination(principal, input.destinationRef);

  const order = await orderRepository.create({
    cartId: input.cartId,
    destinationRef: input.destinationRef,
    shippingOptionId: input.shippingOptionId,
    customerRef: principal.userId,
    tenantId: principal.tenantId
  });

  return {
    orderId: order.id,
    status: order.status,
    total: order.total
  };
}
~~~

*Các hàm authorizeCart, authorizeDestination và orderRepository là giao diện minh họa; khi triển khai cần xử lý giao dịch, chống TOCTOU và phân quyền trên đối tượng thực.*

Trong ví dụ này, **destinationRef** chỉ là khóa tham chiếu đến hồ sơ địa chỉ được quản lý tại một dịch vụ có quyền truy cập phù hợp. Việc dùng tham chiếu chỉ giúp giảm phát tán địa chỉ; bản thân khóa tham chiếu không phải bằng chứng về quyền truy cập. Đầu nhận phải kiểm tra quyền và mục đích trước khi tra cứu.

### 5.3. Response và endpoint quản trị cũng cần tối giản

Một endpoint trả về toàn bộ thực thể database bằng cơ chế tự động serialize có thể làm lộ các trường mới được bổ sung về sau. Hãy xây dựng **response DTO** tường minh cho từng vai trò và trường hợp sử dụng. Với giao diện nội bộ, tránh lý do “admin cần xem hết”: người hỗ trợ có thể chỉ cần trạng thái đơn và bốn số cuối của số liên hệ, trong khi đội giao nhận cần số liên hệ đầy đủ ở thời điểm giao hàng.

Đối với API danh sách, tìm kiếm và xuất dữ liệu, cần kiểm soát cả các trường có thể lọc/sắp xếp. Không cho phép suy luận dữ liệu nhạy cảm qua số lượng kết quả, thông báo lỗi, thời gian đáp ứng hoặc truy vấn tổng hợp không được kiểm soát.

## 6. Tách dữ liệu theo mục đích ở tầng lưu trữ

### 6.1. Tránh “bảng hồ sơ siêu lớn” dùng cho mọi dịch vụ

Một bảng customer_profile chứa danh tính, thông tin thanh toán, lịch sử mua hàng, số điện thoại, địa chỉ, thiết bị và dữ liệu marketing dễ tạo ra quyền đọc quá rộng. Một thiết kế có ranh giới rõ hơn:

| Phạm vi sở hữu | Dữ liệu chính | Quyền đọc |
| --- | --- | --- |
| Identity | user_ref, thông tin xác thực cần thiết, chính sách phiên | Dịch vụ định danh |
| Orders | order_ref, customer_ref, items, trạng thái, tổng tiền | Đặt hàng và những nghiệp vụ được phép |
| Delivery | delivery_ref, địa chỉ liên hệ, lịch giao, thời hạn sử dụng | Giao nhận và provider được chọn |
| Payments | payment_ref, provider token, trạng thái giao dịch | Thanh toán; giới hạn theo chức năng |
| Analytics | Chỉ số tổng hợp đủ độ phân giải | Các vai trò có mục đích phân tích được phê duyệt |

**Không nhất thiết là năm database vật lý.** Có thể bắt đầu từ các schema, quyền hoặc mô-đun riêng, miễn là đường truy cập dữ liệu được kiểm soát. Tách vật lý chỉ có giá trị nếu API, backup, nhóm quản trị và quyền đọc cũng phản ánh cùng ranh giới.

### 6.2. Chọn mức độ chi tiết tối thiểu

Ví dụ:

- Tính phí giao theo vùng: thử dùng mã vùng hoặc khu vực đã chuẩn hóa, không gửi địa chỉ chi tiết đến dịch vụ định giá nếu không cần.
- Xác nhận một ngưỡng: dùng kết quả “đạt/không đạt” nếu logic nghiệp vụ không yêu cầu giá trị gốc.
- Phân tích sự cố: dùng error code và nhóm endpoint, không lưu request body mặc định.
- Phân nhóm người dùng: dùng nhóm tuổi rộng nếu mục đích cho phép và kiểm tra nguy cơ tái nhận dạng.

**Dữ liệu phái sinh vẫn cần được quản trị.** Điểm rủi ro, nhóm hành vi, danh sách đặc trưng, vector biểu diễn hoặc kết quả suy luận có thể liên quan đến một cá nhân, dù không chứa tên. Không kết luận một dữ liệu đã được “ẩn danh” chỉ vì đã bỏ email.

### 6.3. Cấu trúc lưu trữ có hạn sử dụng

Ví dụ PostgreSQL giả định dữ liệu liên hệ giao hàng được tách khỏi hồ sơ đơn:

~~~sql
CREATE TABLE delivery_contact (
    delivery_ref UUID PRIMARY KEY,
    tenant_ref UUID NOT NULL,
    order_ref UUID NOT NULL,
    encrypted_recipient TEXT NOT NULL,
    encrypted_address TEXT NOT NULL,
    encrypted_phone TEXT,
    purpose_code TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    legal_hold BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX idx_delivery_contact_expiry
    ON delivery_contact (expires_at)
    WHERE legal_hold = FALSE;
~~~

Đây là **mô hình minh họa**, không phải schema triển khai hoàn chỉnh: cần có kiểm tra quyền ở mức bản ghi/tenant, quản trị khóa, chính sách sao lưu, ràng buộc nghiệp vụ và cơ chế ngăn tạo hồ sơ vô thời hạn. Trường **expires_at** phải được tính từ mục đích hợp lệ và chính sách lưu giữ đã phê duyệt, không chọn tùy tiện. Cờ **legal_hold** phải có quy trình quản lý riêng và không được dùng như lý do giữ dữ liệu vô thời hạn.

## 7. Giảm thiểu trên luồng sự kiện, tích hợp và bản sao

### 7.1. Event là một hợp đồng dữ liệu độc lập

Một event kiểu “OrderCreated” thường bị biến thành bản sao nguyên trạng của toàn bộ order và customer. Điều này tạo thêm kho chứa dữ liệu ở broker, consumer, dead-letter queue, hệ thống replay và dashboard kiểm tra event.

Event phục vụ phân tích tỷ lệ đặt hàng có thể chỉ cần:

~~~json
{
  "event_type": "order.created",
  "schema_version": 1,
  "event_id": "c65cf16a-1966-4a34-9fb7-6f50ec2c9914",
  "order_ref": "0c888e58-78cc-4718-bc08-8215ea654388",
  "occurred_at": "2026-12-03T10:00:00Z",
  "region_bucket": "south",
  "order_total_bucket": "100k-500k"
}
~~~

Thông tin ví dụ đều giả định. Không đưa tên, số điện thoại, địa chỉ giao nhận, token thanh toán hoặc nội dung giỏ hàng chi tiết nếu consumer không cần. Nếu consumer cần làm một thao tác có quyền, có thể truyền mã tham chiếu rồi gọi API chuyên dụng, nơi chủ sở hữu dữ liệu kiểm tra danh tính dịch vụ, tenant, purpose và phạm vi trường.

Giải pháp dùng tham chiếu có trade-off: tạo phụ thuộc vào dịch vụ nguồn, độ trễ và khả năng thất bại khi gọi. Cần đánh giá độ tin cậy, dùng cache có TTL ngắn khi cần và hạn chế sao chép những trường nhạy cảm không phục vụ chức năng. Một số consumer thực sự cần payload đầy đủ; khi đó tạo event chuyên biệt, kiểm soát người nhận, retention và bảo vệ nội dung thay vì phát rộng trong topic chung.

### 7.2. Bản sao thường bị quên

| Đường dữ liệu | Nguy cơ | Kiểm soát ở cấp kiến trúc |
| --- | --- | --- |
| Message broker / DLQ | Payload tồn tại lâu hơn database nguồn | Thiết kế schema tối giản, TTL, quyền topic, xử lý DLQ |
| Cache/CDN | Dữ liệu cá nhân nằm trong key hoặc response được cache | Cache-control đúng phạm vi, mã khóa không nhạy cảm, TTL, phân vùng tenant |
| Search index | Toàn văn hóa cả trường nhạy cảm | Chỉ index trường cần tìm; quyền lọc trước khi trả kết quả |
| BI/ETL | Copy toàn bảng vào data lake | Projection theo mục đích, tổng hợp tại nguồn nếu khả thi, catalog & retention |
| Third-party SaaS | Dữ liệu được gửi ra ngoài tổ chức | Truyền theo danh sách trường cho từng integration, kiểm soát provider và retention |
| Backup/snapshot | Dữ liệu đã xóa vẫn tồn tại trong bản sao | Chính sách thời hạn, bảo mật backup, quy trình khôi phục có áp dụng lại việc xóa |
| Test/staging | Dữ liệu thật dùng để thử nghiệm | Dữ liệu tổng hợp hoặc tập đã biến đổi phù hợp; không clone toàn bộ production mặc định |

Minimization phải bao gồm **dữ liệu ở nơi lưu**, **dữ liệu đang di chuyển** và **dữ liệu được tạo thêm trong quá trình vận hành**. Một service xóa bản ghi đúng hạn nhưng toàn bộ payload còn trong DLQ nhiều tháng chưa đạt mục tiêu xuyên suốt.

## 8. Logs, tracing, metrics và khả năng quan sát không được phá vỡ privacy

Observability cần đủ thông tin để tìm lỗi và điều tra sự cố, nhưng log lại rất dễ trở thành hệ thống lưu bản sao dữ liệu cá nhân thứ hai.

**Các nguyên tắc thiết kế:**

1. Mặc định log **event type, timestamp, service, status, duration, error_code, correlation reference**; không log request/response body.
2. Đặt quy tắc cho trường nhạy cảm ở **serializer** hoặc thư viện logging dùng chung; không phụ thuộc vào mỗi developer tự nhớ che bí mật.
3. Lưu thông tin danh tính thực chỉ ở kho có quyền hạn hẹp, nếu điều tra thật sự cần; liên kết qua mã tham chiếu có kiểm soát.
4. Giới hạn cardinality nhãn metric; tránh user_id, email, địa chỉ, token hoặc raw URL query trong label.
5. Dùng sampling, TTL và chế độ ghi debug có thời hạn, được phê duyệt; bảo đảm việc bật debug không vô tình ghi toàn bộ dữ liệu thật.
6. Trace propagation có thể cần trace_id; không tự nhét PII hoặc token vào baggage, span attributes, exception message.

Ví dụ:

~~~typescript
// Không nên: PII và token có thể đi vào hệ thống log tập trung.
logger.info("create-order", { requestBody: req.body, headers: req.headers });

// Tốt hơn: chỉ ghi các trường được duyệt cho mục tiêu vận hành.
logger.info("order.create.result", {
  service: "order-api",
  operation: "create",
  orderRef: order.id,
  status: "accepted",
  durationMs: elapsedMs,
  correlationRef: req.context.traceId
});
~~~

**orderRef** và **correlationRef** vẫn có thể liên kết tới một cá nhân. Không mặc nhiên coi chúng là dữ liệu vô danh; giới hạn ai được tìm kiếm, thời hạn lưu và khả năng ghép nối với kho chính. Trong tình huống điều tra bảo mật, có thể cần dữ liệu chi tiết hơn, nhưng nên đưa qua quy trình truy cập đặc biệt, thời gian hữu hạn và nhật ký kiểm toán.

### 8.1. Khi dữ liệu “không xuất hiện” cũng là tín hiệu

Không thể lấy lý do tối giản để làm mất khả năng chứng minh hệ thống hoạt động đúng. Ví dụ không lưu raw token, nhưng có thể cần log **mã quyết định phân quyền**, **policy version**, **thời điểm**, **service** và **outcome** để kiểm tra trường hợp allow/deny. Hãy xác định **bằng chứng tối thiểu đủ dùng** theo mô hình đe dọa và yêu cầu điều tra, thay vì chọn hai cực đoan: ghi tất cả hoặc không ghi gì.

## 9. Thiết kế vòng đời dữ liệu: tạo, sử dụng, hết hạn, xóa

Không có vòng đời thì minimization chỉ giới hạn số trường, còn dữ liệu vẫn tích lũy mãi. Với mỗi loại dữ liệu, cần có **trạng thái hết mục đích**, **chủ sở hữu**, **thời gian lưu**, **cơ chế xóa** và **cách chứng minh**.

~~~text
Collect -> Validate -> Use -> Limit access -> Expire
                                            |
                         +------------------+-----------------+
                         |                                    |
                       Delete                     Retain under explicit
                         |                         valid obligation/hold
                         v                                    |
               Remove downstream copies          Review and re-evaluate
                         |
                   Verify + Audit
~~~

### 9.1. Retention là một phần của schema và event contract

Một chính sách có thể được biểu diễn như sau:

| Data class | Chủ sở hữu | Điểm bắt đầu tính hạn | Điều kiện xem xét xóa | Ngoại lệ |
| --- | --- | --- | --- | --- |
| Session tạm thời | Identity | Khi tạo session | Session hết hạn hoặc thu hồi | Điều tra sự cố có căn cứ phù hợp |
| Liên hệ giao hàng | Delivery | Khi hoàn thành giao và xử lý phát sinh | Mục đích liên hệ đã hết, vượt thời hạn đã phê duyệt | Tranh chấp hoặc nghĩa vụ lưu giữ hợp lệ |
| Sự kiện kỹ thuật | Platform/SRE | Thời điểm phát sinh | Qua cửa sổ điều tra đã định | Sự cố mở cần bảo toàn chứng cứ |
| Dữ liệu aggregate | Analytics | Khi tạo chỉ số | Không còn nhu cầu phân tích, hoặc mức tổng hợp không còn an toàn | Các nghĩa vụ phù hợp |

Các mốc là **trigger để áp dụng chính sách**, không phải thời gian giữ cố định cho mọi hệ thống. Thời hạn cụ thể phải được gắn với từng mục đích, vùng pháp lý và nghiệp vụ.

### 9.2. Xóa dữ liệu ở hệ phân tán

Một thao tác xóa đúng cách có thể cần nhiều bước:

1. Xác định đối tượng, tenant và loại dữ liệu theo bộ định danh nội bộ đáng tin.
2. Kiểm tra yêu cầu, nghĩa vụ lưu giữ và các trường hợp ngoại lệ hợp lệ.
3. Ghi nhận quyết định xử lý, phạm vi và deadline của từng hệ thống nhận.
4. Xóa hoặc vô hiệu hóa dữ liệu tại nguồn; phát tín hiệu cho các consumer có bản sao, tránh lộ thêm dữ liệu trong event xóa.
5. Thực hiện tại cache, index, analytics, object storage, message queue nếu hệ thống có bản sao và chính sách cho phép.
6. Ghi nhận trạng thái từng nơi; retry tác vụ lỗi và báo những điểm chưa hoàn thành.
7. Đảm bảo việc **restore backup**, **replay event** hoặc **đồng bộ lại** không tái tạo dữ liệu đã phải xóa.

Ví dụ một tác vụ xóa dữ liệu giao nhận đã hết hạn (PostgreSQL, minh họa):

~~~sql
DELETE FROM delivery_contact
WHERE expires_at < CURRENT_TIMESTAMP
  AND legal_hold = FALSE;
~~~

Trong hệ thống thật, cần chạy theo batch phù hợp với tải, ghi audit số bản ghi/đợt, quản lý lỗi và kiểm tra rằng không có tham chiếu nghiệp vụ nào còn cần thông tin ấy. Xóa khỏi bảng chính không đồng nghĩa đã xóa khỏi snapshot, WAL, bản sao dự phòng hoặc hệ thống khác. **Backup** thường có vòng đời và mô hình xóa riêng; cần chính sách giới hạn retention, kiểm soát phục hồi và quy trình áp dụng lại quyết định xóa sau restore.

### 9.3. Tránh lưu lịch sử mãi mãi chỉ vì có khả năng “sau này cần”

Nguyên tắc “có thể hữu ích” là nguồn chính của thu thập thừa. Nếu phát sinh nhu cầu phân tích mới, hãy mô tả mục đích, đánh giá dữ liệu tối thiểu và căn cứ sử dụng rồi thiết kế đường thu thập phù hợp. Đừng mặc định hợp nhất tất cả lịch sử vào data lake không giới hạn thời gian.

## 10. Phân tích, machine learning và dữ liệu phái sinh

Các pipeline phân tích rất dễ tạo ra bản sao khó theo dõi: raw events → bảng staging → features → model artifacts → báo cáo. Cần đặt câu hỏi minimization tại **từng bước**.

| Nhu cầu | Phương án ít dữ liệu hơn | Điều phải kiểm tra |
| --- | --- | --- |
| Số đơn thành công theo tỉnh | Tổng hợp theo ngày/tuần và vùng | Nhóm quá nhỏ có bị suy luận cá nhân không? |
| Đo conversion | Chỉ số theo cohort đủ lớn | Có cần ID cá nhân bền vững không? |
| Phát hiện gian lận | Chỉ những feature cần thiết và đã đánh giá | Tác động sai lệch, hạn lưu, quyền, nguy cơ liên kết |
| Gợi ý sản phẩm | Dữ liệu gần thời gian thực hoặc feature ít chi tiết | Thời hạn history, mục đích sử dụng và lựa chọn người dùng |
| Huấn luyện mô hình | Dataset chọn lọc, tách và hạn chế đặc trưng | Dữ liệu mẫu, nhãn, model output có thể tiết lộ thông tin không? |

**Aggregation không đảm bảo ẩn danh.** Một nhóm chỉ có một người hoặc dữ liệu có thể ghép với nguồn khác vẫn dễ bị tái nhận dạng. Các kỹ thuật như ngưỡng kích thước nhóm, suppression, giới hạn truy vấn và differential privacy có thể giúp giảm rủi ro trong trường hợp thích hợp, nhưng phải đánh giá giả định, độ chính xác và cách sử dụng ngân sách riêng tư; không xem tên kỹ thuật là bằng chứng bảo vệ tự động.

Đối với ML, dữ liệu có thể còn trong **feature store, cache huấn luyện, checkpoint, model artifact hoặc hệ thống đánh giá**. Nếu phạm vi dùng dữ liệu thay đổi hoặc có yêu cầu xóa áp dụng, cần chính sách xem xét cả những thành phần này, bao gồm khả năng cần tái tạo dataset hoặc mô hình tùy ngữ cảnh.

## 11. Ví dụ xuyên suốt: xác nhận điều kiện mà không giữ dữ liệu gốc

### Bài toán

Một dịch vụ chỉ cho phép người dùng đã đạt ngưỡng tuổi hợp lệ truy cập một chức năng cụ thể. Kiến trúc đơn giản nhưng thu thập thừa có thể lưu **ngày sinh, ảnh giấy tờ, địa chỉ và số giấy tờ** ngay trong user_profile để trả lời câu hỏi có/không.

### Thiết kế giảm thiểu

~~~text
 [Người dùng] --- bằng chứng cần thiết ---> [Bên xác minh tin cậy]
                                                 |
                       assertion: đủ điều kiện, phạm vi, hạn dùng
                                                 |
                                                 v
 [Ứng dụng] <--- kết quả xác minh có thể kiểm chứng
     |
     +--> Chỉ lưu trạng thái đủ điều kiện và hạn dùng nếu cần
     +--> Kiểm tra nguồn, tính toàn vẹn, đối tượng, mục đích và TTL
     +--> Không lưu ảnh giấy tờ/ngày sinh khi không có lý do riêng
~~~

Ở đây, assertion có thể giảm dữ liệu ứng dụng phải xử lý, nhưng **bên xác minh vẫn xử lý dữ liệu**. Cần đánh giá việc chuyển dữ liệu tới bên thứ ba, quyền người dùng, thỏa thuận xử lý, thời gian giữ bằng chứng và mức độ tin cậy của chứng nhận. Nếu assertion bị giả mạo hoặc dùng lại cho tài khoản khác, kết quả tối giản về số trường cũng không an toàn. Ràng buộc assertion với đúng subject, context và thời hạn sử dụng; từ chối khi không thể xác minh.

### So sánh hai phương án

| Khía cạnh | Thu thập hồ sơ đầy đủ | Lưu assertion tối thiểu |
| --- | --- | --- |
| Dữ liệu ứng dụng lưu | Ngày sinh, ảnh giấy tờ, mã giấy tờ, kết quả | Kết quả, issuer, phạm vi sử dụng, hạn dùng, tham chiếu cần thiết |
| Bề mặt lộ lọt | Nhiều dữ liệu nhạy cảm ở backend ứng dụng | Ít hơn ở backend ứng dụng, nhưng xuất hiện ranh giới mới với issuer |
| Kiểm chứng | Ứng dụng tự xác thực giấy tờ và chống giả mạo | Cần xác minh chữ ký/nguồn, đối tượng, audience, expiry và chống replay |
| Khả năng audit | Có thể dựa vào hồ sơ gốc | Cần bằng chứng tối thiểu phù hợp để giải thích quyết định |
| Trade-off | Tăng trách nhiệm lưu dữ liệu | Phụ thuộc nhà xác minh và độ tin cậy của assertion |

Không phải trường hợp nào cũng dùng được assertion: nếu luật hoặc nghiệp vụ yêu cầu dữ liệu gốc, phải phân tích chính xác phần bắt buộc và tối giản các phần khác. Quyết định cần đi qua thiết kế hệ thống và đánh giá quyền riêng tư, không được suy chỉ từ công nghệ.

## 12. Đo lường minimization như một thuộc tính hệ thống

Một khẩu hiệu “chúng ta thu thập ít dữ liệu” khó kiểm chứng. Cần các phép đo vận hành và kiểm tra thiết kế:

- **Field necessity coverage:** tỷ lệ trường có mục đích, owner, độ nhạy và thời hạn được ghi nhận.
- **Data copy inventory:** số kho và luồng chứa từng loại dữ liệu nhạy cảm; bao gồm log, queue, backup và test.
- **Retention compliance:** tỷ lệ bản ghi hết hạn được xử lý đúng theo chính sách và thời hạn đã duyệt.
- **Export minimization:** tỷ lệ API/event trả đúng trường contract, không có trường nhạy cảm ngoài danh sách.
- **Access scope:** số dịch vụ/role có quyền đọc trường nhạy cảm so với số dịch vụ thực sự cần.
- **Deletion completion:** tỷ lệ yêu cầu xóa hoàn tất ở các thành phần trong phạm vi, có bằng chứng kiểm tra và xử lý lỗi.
- **Privacy regression:** số lần thay đổi schema làm phát sinh trường không có mục đích hoặc luồng dữ liệu mới chưa đánh giá.

Các số đo này cần đối chiếu với **chất lượng chức năng**: giảm dữ liệu không được khiến giao nhận thất bại, không làm mất bằng chứng điều tra quan trọng hoặc làm quyền truy cập sai lệch. Giá trị cần tối ưu là **dữ liệu vừa đủ cho mục đích hợp lệ**, không phải số byte thấp nhất bằng mọi giá.

### 12.1. Ước lượng tác động kiến trúc

Giả sử hệ thống phát sinh **30.000 đơn/ngày**, một bản ghi liên hệ giao hàng thừa trung bình **0,5 KiB** và đang được sao chép sang ba hệ thống phụ trợ không cần dùng. Sau 365 ngày:

~~~text
30.000 đơn/ngày x 365 ngày = 10.950.000 đơn/năm
10.950.000 x 0,5 KiB       = 5.475.000 KiB / bản sao
Ba bản sao                 = 16.425.000 KiB (~15,7 GiB)
~~~

Đây chỉ là ví dụ số học về dung lượng payload, chưa tính index, hệ thống log, metadata, backup hoặc overhead của lưu trữ. Điều đáng quan tâm hơn số GiB là ba tập dữ liệu không cần thiết đã tạo ra **ba điểm truy cập và ba quy trình xóa**. Nếu chỉ một bản sao có quyền quá rộng, nguy cơ lộ lọt tăng dù dung lượng không lớn.

## 13. Thiết kế kiểm thử và quy trình review

Data minimization nên đi vào **architecture review**, **API/schema review**, **threat modeling** và **CI/CD**. Các kiểm thử cần kiểm chứng cả đường bình thường và lỗi.

| Bài kiểm thử | Tác động phải quan sát | Kết quả mong đợi |
| --- | --- | --- |
| Client gửi thêm trường birthDate vào API đặt hàng | Input validation | Từ chối hoặc bỏ trường theo chính sách, tuyệt đối không persist |
| Support role yêu cầu toàn bộ delivery_contact | Phân quyền ở service sở hữu | Chỉ trường và record được cho phép; không trả raw entity |
| Event OrderCreated được publish | Event contract | Không chứa số điện thoại, địa chỉ, token hoặc PII không cần |
| Bật debug khi production lỗi | Logging/redaction | Không xuất request body, cookie, authorization header |
| Dữ liệu hết hạn | TTL worker + consumer | Được xử lý theo chính sách ở nguồn và các bản sao trong phạm vi |
| Restore snapshot cũ | Backup/recovery | Việc xóa đã được ghi nhận không bị mất hiệu lực sau phục hồi |
| Dịch vụ analytics hỏi dữ liệu theo user_id | Purpose + access control | Chỉ được nhận tập dữ liệu phù hợp mục đích và quyền |
| User có ID đơn của tenant khác | Authorization | Không thể tra cứu dữ liệu dù có tham chiếu hợp lệ về cú pháp |
| Một trường mới được thêm vào database | DTO/schema contract | Không tự xuất qua API, event và log |

### 13.1. Kiểm tra schema tự động

Có thể lưu một **data contract** để mỗi API/event khai báo trường được phép và mục đích. Một ví dụ mang tính minh họa:

~~~yaml
name: order.created
owner: order-platform
purpose: downstream-order-processing
fields:
  - name: event_id
    classification: internal
  - name: order_ref
    classification: personal-linkable
  - name: occurred_at
    classification: internal
  - name: order_status
    classification: internal
forbidden_fields:
  - email
  - raw_phone
  - shipping_address
  - access_token
review_on_schema_change: true
~~~

Hệ thống kiểm tra hợp đồng có thể so sánh event được serialize với allowlist và phát hiện trường mới. Tuy nhiên, **danh sách cấm không bao giờ đầy đủ**; nên dùng allowlist làm nguồn sự thật, review ngữ nghĩa các trường mới và kiểm soát dữ liệu được giấu trong chuỗi tự do như description, message hoặc error text.

### 13.2. Checklist trước khi phê duyệt kiến trúc

- [ ] Mỗi mục đích xử lý được mô tả cụ thể và có owner.
- [ ] Mọi trường thu thập đều có lý do cần thiết, độ chi tiết và thời điểm phù hợp.
- [ ] Dữ liệu tùy chọn, dữ liệu bắt buộc và căn cứ xử lý được phân biệt rõ.
- [ ] API input/output có allowlist; không serialize raw entity tùy tiện.
- [ ] Dịch vụ và tenant chỉ truy cập những trường và đối tượng được cấp quyền.
- [ ] Event, queue, cache, log, trace, BI và nhà cung cấp đã được đưa vào sơ đồ dữ liệu.
- [ ] Mọi bản sao có thời hạn xử lý, owner và chính sách truy cập phù hợp.
- [ ] Có phương án hết hạn/xóa/khôi phục và chứng minh thực thi cho từng data class.
- [ ] Dữ liệu phái sinh, aggregate, feature store và model artifact được đánh giá rủi ro liên kết.
- [ ] Đã thử các trường hợp dữ liệu thừa, lỗi phân quyền, bản sao cũ và log trong chế độ debug.
- [ ] Thay đổi schema hoặc mở tích hợp mới phải được review privacy và security.

## 14. Tình huống thực hành

### Bài tập A — Sửa thiết kế “profile dùng chung”

Một nền tảng lưu cùng bảng **customer_profile** với các trường: customer_id, email, full_name, phone, home_address, birthday, payment_card_number, purchase_history, marketing_preferences, device_history. Bốn dịch vụ Order, Delivery, Analytics và Support đều có quyền SELECT toàn bảng và dùng chung backup. Event OrderCreated gửi toàn bộ profile cho tất cả consumer.

Hãy đề xuất:

1. Dữ liệu tối thiểu của từng dịch vụ theo mục đích và tác vụ cụ thể.
2. Ít nhất ba trust boundary và cơ chế kiểm soát tương ứng.
3. API hoặc event contract thay thế payload OrderCreated.
4. Vòng đời cho thông tin liên hệ giao hàng, analytics và bản sao backup.
5. Hai kiểm thử hồi quy ngăn trường mới tự phát tán.

**Gợi ý đánh giá:** tách thông tin thẻ khỏi Order và dùng cơ chế thanh toán phù hợp với provider; Delivery chỉ có địa chỉ và liên hệ khi thật sự giao; Analytics dùng nhóm hoặc tổng hợp; Support dùng trường được phê duyệt cho từng ca; mọi ID tham chiếu vẫn phải được kiểm tra quyền.

### Bài tập B — Quyết định trade-off

Một nhóm SRE yêu cầu lưu **mọi HTTP request body** trong 180 ngày để debug sự cố hiếm. Nhóm sản phẩm đề xuất thu thập toàn bộ vị trí GPS để dự đoán thời gian giao hàng, trong khi hiện tại chỉ tính theo mã khu vực. Hãy viết ngắn:

- Mục tiêu chính xác và bằng chứng cần thiết.
- Phương án ít dữ liệu hơn (telemetry có cấu trúc, truy vấn theo sự cố, bucket/khu vực hoặc tính toán trên thiết bị nếu phù hợp).
- Rủi ro bảo mật, quyền riêng tư, độ chính xác và vận hành.
- Điều kiện giới hạn thời hạn, quyền truy cập và cơ chế kiểm chứng trước khi bật production.

### Bài tập C — Kiểm toán xóa xuyên hệ thống

Khách hàng yêu cầu xử lý dữ liệu cá nhân liên quan đến một đơn đã hoàn tất. Dữ liệu xuất hiện ở PostgreSQL, cache, broker, DLQ, data lake, hệ thống support và backup. Hãy lập bảng **hệ thống → loại dữ liệu → mục đích hiện tại → quyết định xử lý → owner → bằng chứng hoàn thành**. Phân biệt dữ liệu có thể xóa ngay, dữ liệu có nghĩa vụ lưu hợp lệ và dữ liệu cần xử lý theo vòng đời backup.

**Tiêu chí đạt:** phương án bao quát bản sao và quá trình restore, không suy diễn “đã xóa” từ một câu lệnh SQL, không bỏ qua quyền và phạm vi tenant.

## 15. Tổng kết thiết kế

**Data minimization từ kiến trúc** được thực hiện bằng một chuỗi quyết định cụ thể: xác định mục đích, chọn trường và mức độ chi tiết tối thiểu, kiểm soát dữ liệu tại mỗi trust boundary, giới hạn quyền và nơi lưu, thiết kế thời hạn xử lý rồi kiểm chứng được việc xóa. Điều này bổ trợ cho mã hóa, xác thực, phân quyền và phòng vệ chiều sâu nhưng không thể được thay thế bằng những cơ chế đó.

Một câu hỏi hữu ích trước mỗi thay đổi schema, API hoặc event là: **“Nếu dữ liệu này bị lộ, bị sao chép hoặc không xóa được, liệu việc thu thập và truyền nó có thật sự cần thiết cho mục đích đã nêu?”** Nếu câu trả lời chưa rõ, thiết kế cần tiếp tục thu hẹp phạm vi trước khi triển khai.
