# Input độc hại được dùng làm dữ liệu nghiệp vụ

Một ứng dụng có thể không gặp lỗi cú pháp hay injection nào nhưng vẫn bị khai thác nếu tin rằng dữ liệu do client gửi lên phản ánh đúng ý định hoặc quyền hạn của người dùng. Kẻ tấn công có thể thay đổi giá, số lượng, mã chủ sở hữu, trạng thái đơn hàng, vai trò, thời hạn hoặc bất kỳ trường nào mà ứng dụng dùng để ra quyết định nghiệp vụ. Khi hệ thống tiếp nhận giá trị đó như dữ liệu hợp lệ và thực hiện hành động, lỗ hổng nằm ở cách ứng dụng tin và sử dụng dữ liệu.

Trong phạm vi `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, bài học này đặt việc kiểm soát input vào mô hình đe dọa của ứng dụng. Nội dung thuộc chương **Mô hình đe dọa** tập trung vào câu hỏi: dữ liệu không tin cậy có thể tác động đến quyết định nghiệp vụ nào, ai được phép thực hiện quyết định đó, và hệ thống phải kiểm chứng điều gì ở phía máy chủ? Mục tiêu là ngăn gian lận, vượt quyền, sai lệch dữ liệu, thao túng quy trình và rò rỉ thông tin do input bị diễn giải thành dữ liệu nghiệp vụ đáng tin cậy.

## 1. Vì sao dữ liệu nghiệp vụ là một bề mặt tấn công?

Input độc hại không nhất thiết phải chứa mã lệnh. Một số ví dụ đơn giản:

- Người mua sửa `unitPrice` trong request để đặt hàng với giá thấp hơn giá trong danh mục.
- Người dùng thay `accountId` hoặc `ownerId` để truy cập tài nguyên của người khác.
- Client gửi `role: "admin"`, `approved: true` hoặc `status: "paid"` dù giao diện không có trường đó.
- Người dùng thay số lượng, tỷ lệ chiết khấu, hạn mức, thời điểm hoặc đơn vị tiền tệ để làm sai kết quả tính toán.
- Một tệp CSV nhập hàng loạt chứa mã khách hàng, số dư hoặc trạng thái đã bị sửa.
- Một webhook cũ được gửi lại để lặp giao dịch hoặc chuyển trạng thái nhiều lần.

Trong các trường hợp này, chuỗi đầu vào có thể đúng cú pháp JSON, đúng kiểu chuỗi hoặc số, thậm chí vượt qua kiểm tra ở giao diện. Vấn đề là giá trị đó không được phép quyết định nghiệp vụ theo cách ứng dụng đang sử dụng.

**Ranh giới tin cậy phải được xác định theo nguồn và quyền kiểm soát dữ liệu.** Request từ trình duyệt, ứng dụng di động, đối tác, tệp nhập, message queue và webhook đều có thể chứa dữ liệu không tin cậy. Dữ liệu đã lưu trong database cũng có thể bắt nguồn từ những nguồn này, được nhập từ hệ thống cũ hoặc bị thay đổi bởi một luồng khác. Việc một giá trị đã tồn tại trong hệ thống không tự động chứng minh rằng nó đúng hoặc người đang yêu cầu được quyền sử dụng nó.

## 2. Mô hình hóa luồng dữ liệu và quyết định nghiệp vụ

Khi threat modeling, đừng chỉ đánh dấu request là một entry point. Hãy lần theo từng trường dữ liệu đến nơi nó ảnh hưởng đến quyết định, phép tính hoặc hành động có giá trị. Một luồng điển hình:

```mermaid
flowchart TD
    A["Người dùng / đối tác / tệp nhập"] --> B["Ranh giới tiếp nhận"]
    B --> C["Parse và canonicalization"]
    C --> D["Validation cấu trúc và miền giá trị"]
    D --> E["Xác thực danh tính và quyền trên đối tượng"]
    E --> F["Kiểm tra quy tắc và trạng thái nghiệp vụ"]
    F --> G["Tính toán bằng dữ liệu có thẩm quyền"]
    G --> H["Ghi thay đổi có kiểm soát"]
    H --> I["Sự kiện, API, báo cáo và log"]
    I --> J["Kiểm soát đầu ra theo từng sink"]
```

Ở mỗi bước, hãy trả lời ba câu hỏi:

1. **Ai kiểm soát giá trị?** Người dùng hiện tại, một dịch vụ bên ngoài, quản trị viên, tác vụ nền hay hệ thống tự tính?
2. **Giá trị có thẩm quyền đến từ đâu?** Client chỉ nên gửi ý định hoặc dữ liệu cần thiết; giá, quyền, trạng thái thanh toán và các kết quả quan trọng thường phải được lấy hoặc tính ở phía máy chủ.
3. **Giá trị có thể gây ra điều gì?** Thay đổi số tiền, quyền sở hữu, trạng thái quy trình, quyết định phê duyệt, dữ liệu báo cáo, thông báo hoặc hành động trên hệ thống khác?

Một trường input trở nên quan trọng khi nó có thể ảnh hưởng đến tài sản, quyền truy cập, số tiền, tính toàn vẹn hồ sơ, khả năng sẵn sàng hoặc bằng chứng kiểm toán. Đó là các điểm cần ưu tiên trong sơ đồ luồng dữ liệu và danh sách đe dọa.

## 3. Xác định tài sản, tác nhân và bề mặt tiếp nhận

### 3.1. Tài sản và quyết định cần bảo vệ

Tài sản không chỉ là bản ghi database. Hãy lập danh sách các quyết định và kết quả mà ứng dụng cần bảo vệ:

| Tài sản hoặc quyết định | Ví dụ về dữ liệu ảnh hưởng | Hậu quả nếu bị thao túng |
|---|---|---|
| Tiền và giá trị giao dịch | Giá, số lượng, phí, thuế, coupon, số dư | Thất thoát tài chính, thanh toán sai, gian lận. |
| Danh tính và quyền | User ID, tenant ID, role, owner ID, quyền được chọn | Truy cập chéo tài khoản, nâng quyền, lộ dữ liệu. |
| Trạng thái quy trình | `pending`, `approved`, `paid`, `shipped`, `closed` | Bỏ qua bước phê duyệt, ghi nhận giao dịch giả, xử lý sai thứ tự. |
| Hạn mức và tài nguyên | Số lượng, quota, dung lượng, số lần thử | Vượt hạn mức, cạn tài nguyên, từ chối dịch vụ. |
| Hồ sơ và báo cáo | Danh mục, điểm, số dư, lịch sử, dữ liệu nhập | Sai lệch báo cáo, quyết định sai, dữ liệu bị đầu độc. |
| Bằng chứng và truy vết | Actor, thời gian, nguồn sự kiện, mã giao dịch | Khó điều tra, audit không đáng tin cậy. |

### 3.2. Tác nhân và năng lực của họ

Mô tả tác nhân bằng khả năng thực tế thay vì chỉ gắn nhãn “người dùng xấu”. Ví dụ, một người dùng đã đăng nhập có thể sửa request của chính họ, gọi API trực tiếp, gửi lại request, thay identifier, thay thứ tự thao tác hoặc tải tệp lên. Một đối tác có thể gửi webhook, retry khi timeout hoặc gửi dữ liệu sai định dạng. Một nhân viên nội bộ có thể có quyền hợp lệ nhưng nhập nhầm hoặc lạm dụng quyền được cấp.

Xác định thêm các giả định về xác thực, thiết bị, mạng, tenant, quyền của service account và quyền của tác vụ nền. Threat model hữu ích phải xem xét cả người dùng hợp lệ có thể thao tác vượt phạm vi nghiệp vụ của họ, không chỉ request chưa đăng nhập.

### 3.3. Tìm tất cả entry point

Đừng chỉ xem form trên giao diện. Lập danh sách các kênh có thể đưa dữ liệu vào:

- Body, query string, path parameter và header của API.
- Trường ẩn, trường chỉ đọc, tham số do ứng dụng di động gửi và request được tạo trực tiếp.
- Cookie, token, claim hoặc metadata được dùng để suy ra danh tính và quyền.
- Tệp CSV, Excel, XML, JSON, ảnh, tài liệu và dữ liệu import hàng loạt.
- Webhook, callback, message queue, tác vụ đồng bộ và tích hợp đối tác.
- Dữ liệu được sao chép từ hệ thống cũ, cache, cấu hình hoặc công cụ quản trị.

Với mỗi entry point, ghi rõ ai có thể gửi dữ liệu, xác thực được thực hiện ở đâu, schema nào áp dụng, giới hạn kích thước/tần suất ra sao và thành phần nào sử dụng dữ liệu tiếp theo.

## 4. Các kiểu đe dọa khi input trở thành dữ liệu nghiệp vụ

| Kiểu đe dọa | Cách dữ liệu bị lợi dụng | Ví dụ tác động |
|---|---|---|
| Parameter tampering | Sửa giá trị client gửi để thay đổi kết quả. | Giá, phí vận chuyển hoặc số lượng bị thay đổi. |
| Mass assignment | Binder ánh xạ cả trường mà client không được phép sửa vào đối tượng nội bộ. | Request thêm `isAdmin`, `creditLimit` hoặc `approvedBy`. |
| IDOR / BOLA | Thay ID của đối tượng nhưng máy chủ không kiểm tra quyền trên đối tượng đó. | Đọc hoặc sửa đơn hàng thuộc tài khoản khác. |
| Type confusion | Giá trị có kiểu hoặc biểu diễn khác với giả định của ứng dụng. | Chuỗi rỗng, số âm, số quá lớn hoặc kiểu boolean làm sai nhánh logic. |
| State transition abuse | Gửi trạng thái đích mà quy trình không cho phép. | Đơn hàng chuyển thẳng từ `pending` sang `paid`. |
| Replay và duplicate | Gửi lại sự kiện hoặc request đã xử lý. | Giao dịch, điểm thưởng hoặc tác vụ được thực hiện nhiều lần. |
| Race condition | Nhiều request đồng thời vượt qua kiểm tra dựa trên cùng trạng thái cũ. | Dùng vượt số dư hoặc vượt số lượng còn lại. |
| Import/data poisoning | Tệp hoặc tích hợp đưa dữ liệu sai lệch vào hệ thống. | Báo cáo, danh mục hoặc hồ sơ bị sửa hàng loạt. |
| Resource exhaustion | Input hợp lệ về cú pháp nhưng vượt giới hạn tài nguyên. | Tệp quá lớn, danh sách quá dài hoặc phép tính tốn kém. |
| Audit manipulation | Giá trị actor, thời gian hoặc lý do do client tự khai được tin cậy. | Lịch sử thay đổi không phản ánh người thực hiện thật. |

Các kiểu này có thể kết hợp. Ví dụ, mass assignment có thể đổi chủ sở hữu của bản ghi; IDOR có thể cho phép sửa bản ghi đó; log lại ghi actor do client cung cấp nên quá trình điều tra cũng bị sai lệch.

## 5. Kiểm soát input theo ý nghĩa nghiệp vụ

### 5.1. Parse và canonicalization nhất quán

Trước khi đánh giá, ứng dụng phải hiểu rõ biểu diễn của dữ liệu. Chọn parser theo định dạng, quy định encoding, đơn vị, múi giờ và cách biểu diễn số. Nếu có nhiều biểu diễn cho cùng một giá trị, hãy canonicalize theo chính sách đã xác định rồi mới validation.

Ví dụ cần quy định rõ:

- Số tiền dùng đơn vị nhỏ nhất của tiền tệ (ví dụ đồng hoặc cent) hay kiểu decimal có scale cố định; không dùng số dấu phẩy động nhị phân cho phép tính tiền cần độ chính xác.
- Thời điểm được gửi dưới dạng UTC có offset rõ ràng hay ngày theo múi giờ nghiệp vụ.
- Mã định danh phân biệt hoa thường hay không, có chuẩn Unicode nào được phép và có chấp nhận khoảng trắng đầu/cuối không.
- Một trường số chấp nhận dạng số JSON hay chuỗi số; có từ chối `NaN`, vô cực, số mũ hoặc phần thập phân ngoài quy định không.

Canonicalization không phải là xóa tùy tiện mọi ký tự lạ hoặc tự động đổi mọi chuỗi sang chữ thường. Việc biến đổi có thể làm hai định danh khác nhau trở thành một, hoặc khiến ứng dụng và hệ thống downstream hiểu khác nhau. Quy tắc chuẩn hóa phải nhất quán với database, thư viện, giao thức và nghiệp vụ. Tránh giải mã nhiều lần hoặc để một tầng kiểm tra một dạng nhưng tầng khác lại diễn giải dạng khác.

### 5.2. Validation cấu trúc và miền giá trị

Kiểm tra schema trước khi chạy nghiệp vụ:

- Kiểu dữ liệu chính xác, trường bắt buộc, trường tùy chọn và trường không được phép.
- Độ dài tối thiểu/tối đa, tập giá trị cho phép, định dạng và giới hạn số học.
- Mối quan hệ giữa các trường, ví dụ ngày kết thúc không trước ngày bắt đầu, số lượng phải dương, đơn vị tiền tệ thuộc danh sách hỗ trợ.
- Giới hạn kích thước request, số phần tử mảng, độ sâu cấu trúc, số dòng import và thời gian xử lý.

Ưu tiên allowlist và kiểu dữ liệu rõ ràng. Không chỉ kiểm tra “không chứa ký tự nguy hiểm”, bởi một chuỗi có thể không chứa ký tự đặc biệt nhưng vẫn là giá trị nghiệp vụ không được phép. Validation ở client giúp người dùng nhập liệu thuận tiện; máy chủ phải lặp lại các kiểm tra bảo mật và nghiệp vụ vì client có thể bị thay thế hoàn toàn.

### 5.3. Kiểm tra quyền trên từng đối tượng và từng hành động

Xác thực cho biết người gọi là ai. Authorization quyết định người đó có được thực hiện hành động trên đối tượng cụ thể trong tenant hoặc phạm vi cụ thể hay không. Không suy ra quyền từ việc client biết ID, gửi `ownerId`, chọn role hoặc cung cấp một URL khó đoán.

Máy chủ nên lấy actor từ phiên hoặc token đã xác minh, tải đối tượng trong phạm vi mà actor được phép truy cập, rồi kiểm tra quyền hành động. Ví dụ, thay vì tìm đơn hàng chỉ bằng `orderId`, truy vấn phải ràng buộc theo tenant hoặc chủ sở hữu được phép; với quyền quản trị, vẫn cần kiểm tra quyền cụ thể và ghi nhận actor thật.

Không dùng giá trị `userId`, `tenantId`, `role` hoặc `isAdmin` trong body làm nguồn xác định danh tính hiện tại. Nếu một thao tác quản trị cần chỉ định người thụ hưởng khác, hãy coi đó là một trường nghiệp vụ riêng, xác thực quyền cho hành động đó và ghi lại nguồn quyết định.

### 5.4. Kiểm tra trạng thái và quy tắc chuyển đổi

Trạng thái là kết quả của một quy trình, thường không phải trường client có quyền đặt tùy ý. Định nghĩa state machine với các chuyển đổi hợp lệ và điều kiện cho từng chuyển đổi.

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted
    Submitted --> Approved
    Submitted --> Rejected
    Approved --> Paid
    Paid --> Fulfilled
    Rejected --> [*]
    Fulfilled --> [*]
```

Sơ đồ chỉ minh họa một quy trình. Trong ứng dụng thực tế, mỗi cạnh cần có actor được phép, điều kiện dữ liệu, kiểm tra tồn tại và tác động phụ. Ví dụ, chuyển từ `Approved` sang `Paid` phải dựa trên xác nhận thanh toán đáng tin cậy từ nhà cung cấp hoặc sổ cái nội bộ; client không thể tự đặt `status = "Paid"`.

Thực hiện chuyển trạng thái trong một giao dịch hoặc thao tác cập nhật có điều kiện để trạng thái được kiểm tra và thay đổi nguyên tử. Nếu có nhiều dịch vụ cùng cập nhật, cần quy định nguồn sự thật, xử lý phiên bản và cách giải quyết sự kiện đến trễ.

### 5.5. Tính lại giá trị có thẩm quyền ở phía máy chủ

Client nên gửi ý định cần thực hiện và những dữ liệu thực sự do người dùng lựa chọn. Máy chủ lấy giá, thuế, phí, chiết khấu, hạn mức, quyền và trạng thái từ nguồn có thẩm quyền, sau đó tính lại kết quả. Không tin tổng tiền hoặc kết quả tính toán được gửi từ giao diện.

Ví dụ dưới đây minh họa việc chỉ nhận các trường được phép, xác định actor từ phiên đã xác minh và tính tổng từ catalog phía máy chủ:

```ts
type CreateOrderInput = {
  productId: string;
  quantity: number;
};

async function createOrder(session: VerifiedSession, body: unknown) {
  const input = parseCreateOrderInput(body) as CreateOrderInput;

  if (!Number.isSafeInteger(input.quantity) || input.quantity < 1 || input.quantity > 20) {
    throw new ValidationError("Số lượng không hợp lệ");
  }

  const product = await catalog.findPurchasable(input.productId);
  if (!product) {
    throw new ValidationError("Sản phẩm không khả dụng");
  }

  const unitPrice = product.currentPriceMinorUnits;
  const total = calculateTotal(unitPrice, input.quantity);

  return database.transaction(async (tx) => {
    await inventory.reserve(tx, product.id, input.quantity);
    return tx.orders.insert({
      customerId: session.userId,
      productId: product.id,
      quantity: input.quantity,
      unitPriceMinorUnits: unitPrice,
      totalMinorUnits: total,
      status: "pending"
    });
  });
}
```

`parseCreateOrderInput` cần từ chối trường ngoài hợp đồng, kiểm tra kiểu và định dạng. Ví dụ giả định `VerifiedSession` chỉ được tạo sau khi xác minh phiên; `catalog.findPurchasable` kiểm tra sản phẩm có thể bán; `reserve` thực hiện cập nhật tồn kho có kiểm soát. Các hàm này là phần của thiết kế minh họa, không phải thư viện có sẵn. Điểm quan trọng là `customerId`, giá, tổng tiền và trạng thái ban đầu do máy chủ quyết định. Trong hệ thống có coupon, thuế hoặc giá theo tenant, các yếu tố đó cũng phải được kiểm tra và tính ở phía máy chủ.

## 6. Các tình huống cần đưa vào threat model

### 6.1. Sửa giá và số lượng

**Tình huống:** Client gửi `productId`, `quantity`, `unitPrice` và `total`. Người dùng sửa giá hoặc tổng tiền trước khi gửi request.

**Câu hỏi đe dọa:** Máy chủ có dùng giá client gửi để tạo hóa đơn không? Giá có thể thay đổi giữa lúc xem sản phẩm và lúc đặt hàng không? Số lượng có được kiểm tra với tồn kho trong cùng giao dịch không? Phép tính có tràn số hoặc làm tròn sai không?

**Kiểm soát:** Chỉ nhận ID và số lượng theo hợp đồng; lấy giá hiện hành từ catalog có thẩm quyền; tính lại tổng ở máy chủ bằng số nguyên đơn vị nhỏ nhất hoặc decimal chính xác; kiểm tra coupon, thuế, phí và tồn kho theo quy tắc nghiệp vụ; lưu snapshot giá và chính sách áp dụng để giải thích giao dịch sau này.

### 6.2. Sửa định danh và quyền sở hữu

**Tình huống:** API nhận `recordId` hoặc `accountId` từ client. Người dùng thay ID bằng một giá trị khác và máy chủ truy vấn đối tượng mà không ràng buộc quyền.

**Câu hỏi đe dọa:** Quyền được kiểm tra trên từng bản ghi hay chỉ ở cấp endpoint? Tenant ID đến từ phiên đã xác minh hay request? Có đường dẫn phụ như export, download, bulk update hoặc tác vụ nền bỏ qua kiểm tra không?

**Kiểm soát:** Ràng buộc truy vấn theo phạm vi actor được phép; kiểm tra quyền trên từng hành động; áp dụng cùng chính sách cho API, tác vụ nền và chức năng hàng loạt; không xem ID khó đoán là cơ chế authorization. Trả lỗi không tiết lộ sự tồn tại của đối tượng ngoài phạm vi nếu chính sách yêu cầu.

### 6.3. Mass assignment và cập nhật một phần

**Tình huống:** Endpoint nhận cả một object từ client và gán thẳng vào model database. Những trường nội bộ như `role`, `balance`, `approvedAt`, `tenantId` hoặc `createdBy` vô tình được cập nhật.

**Kiểm soát:** Dùng DTO hoặc schema riêng cho từng thao tác; chỉ ánh xạ các trường được phép; từ chối trường không nhận diện thay vì âm thầm bỏ qua khi điều đó giúp phát hiện client lệch hợp đồng. Tách model lưu trữ khỏi request model. Các trường hệ thống được thiết lập ở service phía máy chủ và chỉ thay đổi qua hành động có authorization rõ ràng.

### 6.4. Lặp request, webhook và sự kiện đến trễ

**Tình huống:** Client retry khi mất phản hồi; nhà cung cấp gửi lại webhook; một sự kiện cũ đến sau sự kiện mới. Nếu mỗi lần nhận đều tạo tác động, giao dịch hoặc điểm thưởng có thể bị nhân đôi.

**Kiểm soát:** Dùng idempotency key hoặc event ID duy nhất trong phạm vi được xác định; lưu kết quả đã xử lý một cách nguyên tử; xác minh chữ ký webhook trên raw payload theo hướng dẫn của nhà cung cấp và kiểm tra timestamp/replay window khi giao thức hỗ trợ. Không chỉ dựa vào địa chỉ IP hoặc trường `eventType` do người gửi tự khai. Kiểm tra trạng thái hiện tại và phiên bản sự kiện trước khi áp dụng thay đổi; thiết kế retry có thể lặp lại mà không tạo thêm tác động.

### 6.5. Cạnh tranh và cập nhật đồng thời

**Tình huống:** Hai request cùng đọc số dư hoặc tồn kho còn đủ, cả hai đều qua validation rồi cùng ghi giao dịch. Kết quả cuối vượt giới hạn dù mỗi request riêng lẻ có vẻ hợp lệ.

**Kiểm soát:** Dùng transaction, khóa phù hợp, optimistic concurrency với version hoặc câu lệnh cập nhật có điều kiện ở database. Đặt ràng buộc toàn vẹn ở database cho các bất biến quan trọng. Đừng tách kiểm tra và ghi thành hai thao tác không được bảo vệ khi dữ liệu có thể thay đổi đồng thời.

### 6.6. Import tệp và tích hợp dữ liệu

**Tình huống:** Tệp nhập chứa giá trị sai miền, identifier trùng, cột bị ánh xạ nhầm hoặc hàng nghìn bản ghi ngoài phạm vi người tải lên. Một luồng import có thể vượt qua giao diện và tác động đến nhiều tài khoản cùng lúc.

**Kiểm soát:** Xác thực định dạng thật và giới hạn kích thước; dùng parser phù hợp; xác định schema và ánh xạ cột rõ ràng; kiểm tra từng dòng cùng các quy tắc liên dòng; kiểm tra quyền của người nhập trên từng đối tượng hoặc phạm vi; tạo bản xem trước và báo lỗi theo dòng; giới hạn số dòng và thời gian xử lý. Với thao tác hàng loạt quan trọng, dùng chế độ staging, phê duyệt và commit có kiểm soát. Ghi nhận hash hoặc phiên bản nguồn, người nhập và kết quả xử lý để hỗ trợ kiểm toán.

## 7. Kiểm soát bổ sung theo từng loại dữ liệu

| Loại dữ liệu | Các kiểm tra cần xem xét | Rủi ro nếu bỏ qua |
|---|---|---|
| Số tiền và số lượng | Đơn vị, scale, giới hạn, dấu âm, số nguyên an toàn, phép nhân/cộng và làm tròn. | Sai số tài chính, tràn số, vượt hạn mức. |
| Ngày giờ | Định dạng, timezone, khoảng thời gian, thời hạn, thứ tự sự kiện và clock source. | Hết hạn sai, bypass thời hạn, xử lý sự kiện sai thứ tự. |
| Identifier | Kiểu, namespace, tenant, tính duy nhất và quyền trên đối tượng. | IDOR, nhầm đối tượng, ghi chéo tenant. |
| Enum và trạng thái | Allowlist, chuyển trạng thái hợp lệ, actor và điều kiện chuyển. | Bỏ qua quy trình, trạng thái không thể giải thích. |
| Văn bản nghiệp vụ | Độ dài, Unicode, quy tắc tên, nội dung trùng và chính sách ký tự. | Nhầm danh tính, sai tìm kiếm, lạm dụng nội dung. |
| Tệp và metadata | Kích thước, định dạng thực, parser, tên lưu trữ, quyền và nguồn tải. | Tệp nguy hiểm, path traversal, cạn tài nguyên. |
| Dữ liệu tích hợp | Chữ ký, nguồn, schema, version, timestamp, replay và idempotency. | Giả mạo, phát lại, dữ liệu cũ ghi đè dữ liệu mới. |

Đặc biệt với Unicode và định danh, quy tắc hiển thị có thể khiến hai chuỗi trông gần giống nhau nhưng khác mã ký tự. Nếu tên người dùng, tên miền, mã hàng hoặc tên tổ chức có ý nghĩa bảo mật, hãy xác định chính sách chuẩn hóa, so sánh và hiển thị nhất quán; cảnh báo hoặc từ chối các trường hợp nhập nhằng theo yêu cầu nghiệp vụ. Không tự ý gộp hai định danh chỉ vì chúng trông giống nhau.

## 8. Sanitization và output encoding vẫn cần đúng chỗ

Kiểm tra nghiệp vụ trả lời câu hỏi “giá trị này có được phép và có đúng trong quy trình này không?”. Sanitization và output encoding giải quyết những câu hỏi khác:

- Nếu trường cho phép rich text hoặc HTML, sanitizer có allowlist giới hạn cấu trúc và thuộc tính được phép. Nếu chỉ cần tên, mô tả thuần hoặc ghi chú văn bản, hãy lưu và xử lý như văn bản thay vì biến nó thành HTML.
- Khi hiển thị dữ liệu nghiệp vụ trong HTML, JavaScript, URL hoặc JSON, dùng API và encoding đúng ngữ cảnh tại điểm xuất. Dữ liệu hợp lệ về mặt nghiệp vụ vẫn có thể chứa ký tự làm hỏng cú pháp đầu ra.
- Khi đưa dữ liệu vào SQL, dùng parameterized query; khi gọi chương trình hệ điều hành, tách executable và đối số; khi ghi log, dùng logger có cấu trúc và che dữ liệu nhạy cảm.

Một giá trị vượt qua validation nghiệp vụ không vì thế mà trở nên đáng tin cậy cho mọi sink. Ngược lại, output encoding đúng không chứng minh rằng người dùng có quyền đặt giá, đổi chủ sở hữu hoặc chuyển trạng thái. Threat model phải ghi nhận cả kiểm soát tính đúng đắn nghiệp vụ lẫn kiểm soát an toàn tại điểm sử dụng dữ liệu.

## 9. Chuyển threat model thành yêu cầu và kiểm thử

Với mỗi luồng dữ liệu quan trọng, lập một bản ghi ngắn gồm nguồn, trường, actor, đối tượng, quyết định, tác động, kiểm soát và cách kiểm chứng. Một mẫu có thể dùng trong review:

| Mục | Nội dung cần ghi |
|---|---|
| Luồng / entry point | API tạo đơn hàng, webhook thanh toán, import tài khoản, v.v. |
| Dữ liệu do ai kiểm soát | Client, đối tác, nhân viên, tác vụ nền hoặc hệ thống nội bộ. |
| Tài sản bị ảnh hưởng | Tiền, quyền, trạng thái, hồ sơ, hạn mức hoặc audit. |
| Quyết định được thực hiện | Tính tổng, thay chủ sở hữu, phê duyệt, cấp quyền, ghi nhận sự kiện. |
| Ranh giới tin cậy | Nơi dữ liệu đi từ nguồn không tin cậy sang service hoặc hệ thống khác. |
| Đe dọa | Tampering, mass assignment, IDOR, replay, race, import poisoning, v.v. |
| Kiểm soát | Parse, validation, authorization, state machine, transaction, idempotency. |
| Bằng chứng kiểm thử | Test âm/dương, quyền khác tenant, request lặp, cạnh tranh, dữ liệu biên. |

### 9.1. Ma trận kiểm thử tối thiểu

| Nhóm kiểm thử | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Trường ngoài hợp đồng | Thêm `role`, `ownerId`, `status` hoặc trường nội bộ vào request. | Bị từ chối hoặc không thể thay đổi trường được bảo vệ; hành vi được ghi nhận phù hợp. |
| Miền giá trị | Số âm, số 0, số quá lớn, chuỗi thay số, giá trị thiếu, enum lạ. | Validation phía máy chủ từ chối rõ ràng; không có thay đổi một phần. |
| Authorization | Thay ID sang đối tượng của user hoặc tenant khác. | Không đọc hoặc sửa được đối tượng ngoài phạm vi. |
| Quy trình | Yêu cầu chuyển trạng thái bỏ qua bước hoặc sai actor. | Chuyển đổi bị từ chối và trạng thái không đổi. |
| Tính toán | Sửa giá/tổng, thay đơn vị, làm tròn hoặc gửi coupon không đủ điều kiện. | Máy chủ tính lại và áp dụng đúng chính sách. |
| Replay | Gửi cùng request hoặc webhook nhiều lần. | Chỉ có một tác động nghiệp vụ theo idempotency contract. |
| Đồng thời | Hai request cùng dùng một hạn mức hoặc tồn kho cuối cùng. | Bất biến vẫn được giữ; một request có thể bị từ chối hoặc retry an toàn. |
| Import | Dòng trùng, sai cột, sai tenant, tệp lớn hoặc giá trị biên. | Không ghi dữ liệu trái phép; lỗi có thể truy vết và xử lý theo chính sách giao dịch. |
| Đầu ra | Dữ liệu nghiệp vụ hợp lệ chứa ký tự đặc biệt được hiển thị hoặc ghi log. | Không phát sinh injection, giả mạo log hoặc lộ bí mật. |

Kiểm thử cần xác minh cả kết quả và tác động phụ: database có thay đổi không, sự kiện có được phát không, email hoặc thanh toán có được kích hoạt không, log có phản ánh đúng actor không. Một endpoint trả lỗi vẫn có thể đã ghi một phần dữ liệu nếu thao tác không nguyên tử.

### 9.2. Ưu tiên xử lý rủi ro

Ưu tiên cao cho luồng input có thể thay đổi tiền, quyền, quyền sở hữu, trạng thái phê duyệt, dữ liệu nhạy cảm hoặc tài nguyên dùng chung. Đánh giá khả năng khai thác dựa trên quyền cần có, mức độ dễ gửi request, số lượng đối tượng có thể bị ảnh hưởng, khả năng phát hiện và khả năng đảo ngược. Với import hàng loạt, webhook và tác vụ nền, cân nhắc quy mô tác động và độ trễ phát hiện vì một đầu vào có thể lan ra nhiều bản ghi hoặc dịch vụ.

Không nên chỉ chấm điểm theo việc endpoint có đăng nhập hay không. Một endpoint yêu cầu đăng nhập vẫn có thể bị khai thác bởi người dùng hợp lệ nếu kiểm tra quyền đối tượng hoặc quy tắc nghiệp vụ thiếu sót. Ngược lại, dữ liệu công khai có thể ít rủi ro nếu nó không ảnh hưởng đến quyết định nhạy cảm và được giới hạn tài nguyên phù hợp.

## 10. Checklist review

1. Đã liệt kê tất cả nguồn input, gồm API, client, tệp, webhook, message và hệ thống cũ chưa?
2. Đã xác định trường nào do client kiểm soát và trường nào phải do máy chủ quyết định chưa?
3. Parse và canonicalization có nhất quán với các tầng xử lý sau không?
4. Schema có giới hạn kiểu, miền giá trị, quan hệ giữa trường và kích thước không?
5. Có từ chối hoặc bỏ qua an toàn các trường ngoài hợp đồng để ngăn mass assignment không?
6. Actor được lấy từ danh tính đã xác minh và quyền được kiểm tra trên từng đối tượng, tenant và hành động chưa?
7. Giá, số dư, hạn mức, quyền và trạng thái có được tính hoặc xác nhận từ nguồn có thẩm quyền không?
8. Các chuyển trạng thái, cập nhật đồng thời, retry và replay có được kiểm soát không?
9. Import và tích hợp có xác thực nguồn, schema, giới hạn, idempotency và khả năng kiểm toán không?
10. Dữ liệu đã hợp lệ về nghiệp vụ có tiếp tục được xử lý an toàn theo ngữ cảnh HTML, JavaScript, URL, JSON, SQL, shell, tệp và log không?
11. Kiểm thử có chứng minh được rằng request sai không tạo thay đổi hoặc tác động phụ ngoài ý muốn không?

Khi hoàn tất threat model, mỗi trường quan trọng phải có nguồn có thẩm quyền, quy tắc chấp nhận, actor được phép, quyết định mà nó có thể tác động và bằng chứng kiểm thử. Cách tiếp cận này giúp phát hiện những lỗi mà kiểm tra cú pháp đơn thuần không thể thấy: input trông hợp lệ nhưng sai quyền, sai ngữ cảnh, sai trạng thái hoặc sai ý nghĩa nghiệp vụ.
