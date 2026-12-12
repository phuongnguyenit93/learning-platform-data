# Reject sớm ở boundary nhưng vẫn kiểm tra tại business layer

Ứng dụng nên từ chối dữ liệu sai ngay tại ranh giới tiếp nhận, trước khi dữ liệu đi sâu vào hệ thống. Tuy nhiên, kiểm tra ở boundary không thể thay thế các quy tắc nghiệp vụ. Một request có thể đúng JSON, đúng kiểu, đủ trường và nằm trong giới hạn kích thước nhưng vẫn yêu cầu một hành động không hợp lệ: mua vượt tồn kho, sửa tài khoản của tenant khác, chuyển đơn hàng sang trạng thái chưa được phép hoặc dùng một hạn mức đã hết.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học này trình bày cách đặt kiểm tra ở đúng tầng. Boundary chịu trách nhiệm biến dữ liệu bên ngoài thành đầu vào có cấu trúc, giới hạn tài nguyên và từ chối lỗi giao thức hoặc schema sớm. Business layer chịu trách nhiệm bảo vệ bất biến, quyền và quy tắc của nghiệp vụ dựa trên dữ liệu có thẩm quyền tại thời điểm thực hiện. Hai lớp bổ trợ nhau để ngăn input độc hại đi vào xử lý sâu và ngăn dữ liệu hợp lệ về cú pháp gây ra hành động sai.

## 1. Boundary và business layer giải quyết hai loại câu hỏi

**Boundary** là ranh giới nơi dữ liệu đi từ một nguồn bên ngoài vào một thành phần do ứng dụng kiểm soát. Ví dụ: HTTP controller, API gateway, webhook handler, bộ đọc tệp import, consumer của message queue hoặc adapter tích hợp đối tác. Boundary cần xác định dữ liệu có thể được phân tích an toàn và có phù hợp với hợp đồng đầu vào của giao diện đó không.

**Business layer** là phần thực thi quy tắc nghiệp vụ và thay đổi trạng thái của ứng dụng. Nó cần xác định hành động có hợp lệ trong bối cảnh hiện tại không, actor có quyền không, tài nguyên còn đủ không và các bất biến có được giữ sau thao tác không.

| Vị trí | Câu hỏi chính | Ví dụ kiểm tra |
|---|---|---|
| Boundary / adapter | Dữ liệu có parse được và đúng hợp đồng giao tiếp không? | JSON hợp lệ, trường bắt buộc, kiểu, định dạng, độ dài, giới hạn body, content type. |
| Application service | Actor có được yêu cầu use case này và phạm vi đối tượng có hợp lệ không? | Danh tính từ phiên đã xác minh, quyền trên đơn hàng, tenant hiện tại, quyền thực hiện thao tác. |
| Domain / business layer | Hành động có giữ đúng quy tắc và bất biến nghiệp vụ không? | Số lượng dương, trạng thái chuyển hợp lệ, hạn mức còn đủ, thời hạn còn hiệu lực. |
| Persistence / transaction | Thay đổi có được áp dụng nhất quán trước cạnh tranh đồng thời không? | Unique constraint, optimistic locking, cập nhật có điều kiện, transaction. |

Ranh giới thực tế có thể được tổ chức khác nhau tùy kiến trúc. Điều quan trọng là mỗi quy tắc được thực thi ở nơi có đủ thông tin và quyền kiểm soát để bảo vệ nó. Không nên đặt toàn bộ logic bảo mật vào controller, cũng không nên đợi đến database mới phát hiện một request sai định dạng.

## 2. Vì sao cần reject sớm?

Từ chối sớm giảm lượng dữ liệu không hợp lệ đi vào các thành phần phía sau. Điều này có một số lợi ích trực tiếp:

- **Giảm bề mặt xử lý:** parser, thư viện và dịch vụ nghiệp vụ không phải tiếp tục xử lý payload sai cấu trúc hoặc quá lớn.
- **Giảm nguy cơ diễn giải không nhất quán:** một định dạng được parse và chuẩn hóa rõ ràng tại điểm tiếp nhận, thay vì mỗi tầng tự diễn giải theo cách riêng.
- **Giảm chi phí và tác động phụ:** request lỗi bị dừng trước khi truy vấn tốn kém, tạo tác vụ nền, gửi thông báo hoặc ghi dữ liệu.
- **Tạo hợp đồng rõ ràng:** client và đối tác biết trường nào được nhận, kiểu nào được chấp nhận và giới hạn nào được áp dụng.
- **Hỗ trợ giám sát:** lỗi schema, payload vượt giới hạn và request sai định dạng có thể được thống kê mà không cần để chúng đi qua toàn bộ luồng nghiệp vụ.

Tuy nhiên, “reject sớm” không có nghĩa là tin rằng mọi dữ liệu đã qua boundary đều an toàn. Boundary chỉ biết hợp đồng của giao diện tại thời điểm nhận. Nó thường không biết trạng thái mới nhất của tài khoản, quyền trên đối tượng, tồn kho, số dư, chính sách giá hoặc điều kiện chuyển trạng thái. Những quy tắc đó phải được kiểm tra trong business layer, gần nơi hành động được quyết định.

## 3. Luồng kiểm soát theo tầng

Một luồng xử lý an toàn có thể được mô tả như sau:

~~~mermaid
flowchart TD
    A["Nguồn bên ngoài"] --> B["Boundary: giới hạn và parse"]
    B --> C{"Đúng giao thức và schema?"}
    C -- "Không" --> R["Từ chối request"]
    C -- "Có" --> D["Canonicalize theo hợp đồng"]
    D --> E["Application service: xác thực actor và quyền"]
    E --> F{"Được phép thực hiện?"}
    F -- "Không" --> R
    F -- "Có" --> G["Business layer: kiểm tra bất biến"]
    G --> H{"Quy tắc nghiệp vụ thỏa mãn?"}
    H -- "Không" --> R
    H -- "Có" --> I["Transaction / cập nhật có điều kiện"]
    I --> J["Kết quả và đầu ra an toàn"]
~~~

Các bước trên không phải lúc nào cũng là các service riêng biệt. Trong một ứng dụng nhỏ, controller có thể gọi trực tiếp application service; trong hệ thống nhiều dịch vụ, gateway và message consumer có thể tạo thêm boundary. Dù tổ chức thế nào, mọi đường vào có thể kích hoạt use case phải được bảo vệ.

## 4. Những gì nên kiểm tra tại boundary

Boundary nên xử lý các kiểm tra gắn với giao thức, cấu trúc và giới hạn đầu vào. Đây là những kiểm tra có thể thực hiện trước khi đọc trạng thái nghiệp vụ.

### 4.1. Kiểm tra giao thức và định dạng

- Chỉ nhận phương thức HTTP, content type và định dạng payload được endpoint hỗ trợ.
- Parse JSON, XML, multipart hoặc định dạng tệp bằng parser phù hợp; từ chối dữ liệu sai cú pháp.
- Kiểm tra encoding và quy tắc giải mã đã công bố; từ chối biểu diễn lỗi hoặc không được hỗ trợ.
- Không tự suy đoán định dạng khi header và nội dung mâu thuẫn.
- Với webhook, xác minh chữ ký theo quy trình của nhà cung cấp trên đúng raw payload trước khi tin nội dung; sau đó mới parse và kiểm tra schema.

### 4.2. Kiểm tra schema và kiểu dữ liệu

Định nghĩa schema riêng cho từng thao tác. Một endpoint tạo đơn hàng có thể chỉ nhận productId và quantity; endpoint cập nhật địa chỉ có thể nhận một tập trường khác. Không dùng nguyên model database làm schema request, vì model thường chứa trường nội bộ mà client không được phép sửa.

Kiểm tra:

- Trường bắt buộc, tùy chọn, nullable và trường không được phép.
- Kiểu dữ liệu chính xác, định dạng identifier, enum và cấu trúc lồng nhau.
- Độ dài chuỗi, số phần tử mảng, số lượng trường và độ sâu object.
- Số nguyên an toàn, độ chính xác decimal, giá trị hữu hạn và giới hạn số học.
- Quan hệ cục bộ có thể kiểm tra mà không cần tải trạng thái nghiệp vụ, chẳng hạn startDate không sau endDate nếu cả hai được gửi trong cùng request.

Với dữ liệu có kiểu, đừng tự động chuyển mọi đầu vào sang kiểu mong muốn mà không có chính sách rõ ràng. Ví dụ, chuỗi "12" có thể khác số 12; chuỗi rỗng không nên tự động biến thành số 0; null không đồng nghĩa với trường bị thiếu. Sự khác biệt này đặc biệt quan trọng trong API cập nhật một phần.

### 4.3. Giới hạn tài nguyên trước khi xử lý sâu

Đặt giới hạn cho kích thước request, kích thước từng trường, số phần tử, độ sâu JSON, số dòng import, số tệp, kích thước tệp, thời gian parse và tần suất yêu cầu. Kiểm tra giới hạn ở proxy/gateway và ứng dụng khi phù hợp, vì mỗi lớp có thể nhìn thấy một dạng request khác nhau. Không giải nén hoặc parse một tệp lớn hoàn toàn vào bộ nhớ trước khi áp dụng giới hạn phù hợp.

Giới hạn phải dựa trên nhu cầu thực tế của use case. Từ chối payload vượt ngưỡng với phản hồi phù hợp và ghi nhận sự kiện cần thiết; tránh phản hồi stack trace, đường dẫn nội bộ hoặc chi tiết parser cho client.

### 4.4. Canonicalization trước khi đánh giá

Nếu cùng một giá trị có nhiều biểu diễn, boundary cần áp dụng quy tắc chuẩn hóa đã được thiết kế cho hợp đồng. Ví dụ: chuẩn hóa Unicode theo chính sách của định danh, parse ngày giờ với timezone rõ ràng, chuẩn hóa URL hoặc đường dẫn trước khi so sánh, quy định đơn vị số tiền.

Không chuẩn hóa tùy tiện để “làm cho đầu vào sạch”. Xóa ký tự, đổi hoa thường hoặc giải mã nhiều lần có thể làm thay đổi ý nghĩa. Quan trọng nhất là tầng kiểm tra và tầng sử dụng phải nhìn cùng một giá trị chuẩn. Không để gateway kiểm tra một dạng nhưng service phía sau giải mã hoặc diễn giải lại thành dạng khác.

## 5. Những gì phải kiểm tra tại business layer

Business layer kiểm tra các điều kiện phụ thuộc vào actor, đối tượng, trạng thái và chính sách có thẩm quyền. Đây là các điều kiện có thể thay đổi theo thời gian hoặc khác nhau giữa các khách hàng.

### 5.1. Quyền và phạm vi đối tượng

Danh tính phải đến từ phiên hoặc token đã xác minh, không lấy từ trường userId, tenantId, role hay isAdmin trong body. Application service kiểm tra actor có quyền thực hiện hành động trên đối tượng cụ thể trong phạm vi tenant hay không. Việc endpoint yêu cầu đăng nhập hoặc ID khó đoán không thay thế authorization trên từng đối tượng.

Ví dụ, orderId có thể là một identifier đúng định dạng nhưng actor không sở hữu đơn hàng đó. Boundary có thể xác nhận nó là UUID hợp lệ; business layer vẫn phải tải đơn hàng trong phạm vi được phép và kiểm tra quyền đọc, sửa hoặc hủy.

### 5.2. Bất biến và trạng thái nghiệp vụ

Các quy tắc như số dư không âm, số lượng không vượt tồn kho, hạn mức chưa bị sử dụng hết, đơn hàng chỉ được hủy trước khi giao hoặc tài khoản phải đang hoạt động là các bất biến nghiệp vụ. Chúng phải được kiểm tra ở business layer vì phụ thuộc vào dữ liệu có thẩm quyền và trạng thái hiện tại.

Trạng thái không nên được đặt trực tiếp theo giá trị tùy ý từ client. Thay vào đó, client yêu cầu một hành động như cancelOrder; business layer xác định trạng thái hiện tại, quyền actor và điều kiện chuyển đổi. Điều này giữ cho quy trình có thể kiểm toán và ngăn bỏ qua bước phê duyệt.

### 5.3. Giá trị phải được tính hoặc lấy từ nguồn có thẩm quyền

Không tin các kết quả mà client gửi như giá, tổng tiền, thuế, phí, số dư, điểm thưởng hoặc quyền. Boundary có thể kiểm tra một trường quantity là số nguyên trong khoảng cho phép, nhưng business layer cần lấy giá từ catalog, tính lại tổng và kiểm tra tồn kho hoặc hạn mức trong bối cảnh hiện tại.

### 5.4. Điều kiện phụ thuộc dữ liệu và thời gian

Kiểm tra “đối tượng còn tồn tại”, “coupon còn hiệu lực”, “số lượng còn đủ” hoặc “trạng thái chưa thay đổi” có thể trở nên lỗi thời giữa lúc kiểm tra và lúc ghi. Business layer phải thực hiện kiểm tra gần với thao tác cập nhật và phối hợp với transaction, khóa, optimistic concurrency hoặc cập nhật có điều kiện để bảo vệ bất biến trước request đồng thời.

## 6. Ví dụ: boundary kiểm tra hợp đồng, business layer bảo vệ quy tắc

Giả sử API nhận yêu cầu tạo đơn hàng. Request chỉ chứa mã sản phẩm và số lượng. Ví dụ TypeScript dưới đây dùng tên hàm minh họa; chi tiết parser và repository phụ thuộc framework của ứng dụng.

~~~ts
type CreateOrderCommand = {
  productId: string;
  quantity: number;
};

// Boundary: parse, allowlist trường và kiểm tra giới hạn cục bộ.
function parseCreateOrderRequest(raw: unknown): CreateOrderCommand {
  const value = schema.parse(raw); // schema từ chối trường ngoài hợp đồng

  if (!Number.isSafeInteger(value.quantity) || value.quantity < 1 || value.quantity > 20) {
    throw new RequestValidationError("Số lượng không hợp lệ");
  }

  return {
    productId: value.productId,
    quantity: value.quantity
  };
}

// Application/business layer: kiểm tra actor, trạng thái và dữ liệu có thẩm quyền.
async function createOrder(actor: VerifiedActor, command: CreateOrderCommand) {
  return database.transaction(async (tx) => {
    const product = await catalog.findPurchasable(tx, command.productId);
    if (!product) throw new BusinessRuleError("Sản phẩm không khả dụng");

    await authorization.requireCanPurchase(actor, product);

    const reservation = await inventory.reserveIfAvailable(
      tx,
      product.id,
      command.quantity
    );
    if (!reservation) throw new BusinessRuleError("Không đủ hàng tồn kho");

    const total = calculateTotalMinorUnits(
      product.currentPriceMinorUnits,
      command.quantity
    );

    return tx.orders.insert({
      customerId: actor.userId,
      productId: product.id,
      quantity: command.quantity,
      unitPriceMinorUnits: product.currentPriceMinorUnits,
      totalMinorUnits: total,
      status: "pending"
    });
  });
}
~~~

Boundary loại request sai schema, số lượng sai kiểu hoặc ngoài giới hạn trước khi gọi use case. Business layer tiếp tục xác nhận sản phẩm còn được bán, actor được mua, tồn kho còn đủ và giá đến từ catalog. reserveIfAvailable cần bảo vệ việc giữ hàng khỏi cạnh tranh đồng thời, ví dụ bằng câu lệnh cập nhật có điều kiện hoặc cơ chế transaction thích hợp. VerifiedActor phải được tạo từ danh tính đã xác minh. Các hàm schema, authorization, catalog và inventory là phần minh họa cho hợp đồng thiết kế.

Nếu client gửi thêm unitPrice, total, customerId hoặc status, schema boundary từ chối các trường đó hoặc adapter không ánh xạ chúng vào command. Dù có trường nào lọt qua, business layer vẫn chỉ dùng actor, catalog và trạng thái tồn kho có thẩm quyền để tạo đơn hàng.

## 7. Tại sao không chỉ kiểm tra ở một nơi?

### 7.1. Chỉ kiểm tra ở boundary là không đủ

Một request có thể vượt qua schema nhưng vẫn không hợp lệ theo nghiệp vụ. Ví dụ, quantity = 3 là số nguyên dương và đúng schema, nhưng kho chỉ còn hai sản phẩm. orderId có định dạng đúng, nhưng actor không có quyền trên đơn hàng. status thuộc enum hợp lệ, nhưng chuyển từ trạng thái hiện tại sang trạng thái đó bị cấm.

Ngoài ra, business logic có thể được gọi từ nhiều nguồn: HTTP controller, tác vụ nền, message consumer, CLI quản trị, import job hoặc service khác. Nếu quy tắc chỉ nằm trong HTTP boundary, những đường gọi khác có thể bỏ qua chúng. Business layer phải tự bảo vệ các bất biến và quyền thuộc trách nhiệm của nó.

### 7.2. Chỉ kiểm tra ở business layer cũng không đủ

Đợi đến business layer mới phát hiện JSON hỏng, tệp quá lớn hoặc cấu trúc lồng sâu có thể khiến parser, bộ nhớ và CPU đã chịu tác động. Payload không đúng hợp đồng cũng có thể kích hoạt các nhánh xử lý phức tạp không cần thiết. Vì vậy, kiểm tra giao thức, schema và giới hạn tài nguyên phải diễn ra sớm, ngay tại boundary thích hợp.

### 7.3. Tránh kiểm tra trùng lặp không có chủ sở hữu

Defense in depth không có nghĩa là sao chép mọi đoạn validation vào controller, service, domain và repository. Sao chép cùng một quy tắc ở nhiều nơi dễ dẫn đến lệch chính sách: một endpoint cho phép giá trị mà endpoint khác từ chối, hoặc một lớp thay đổi giới hạn mà lớp khác không được cập nhật.

Hãy xác định chủ sở hữu của từng loại quy tắc:

| Loại quy tắc | Nơi sở hữu chính | Có thể kiểm tra bổ sung ở đâu? |
|---|---|---|
| Content type, cú pháp, schema request | Boundary của giao diện | Gateway có thể áp dụng giới hạn tổng thể; consumer có schema riêng. |
| Giới hạn kích thước và tần suất | Gateway và boundary ứng dụng | Tầng lưu trữ hoặc parser có thể có giới hạn riêng theo định dạng. |
| Quyền trên use case và đối tượng | Application service / authorization policy | Gateway có thể chặn truy cập thô, nhưng service vẫn phải kiểm tra quyền nghiệp vụ. |
| Bất biến domain | Domain model / business service | Database constraint bảo vệ bất biến cần giữ trước cạnh tranh và lỗi lập trình. |
| Tính toàn vẹn và duy nhất | Database và business transaction | Application layer kiểm tra sớm để tạo thông báo lỗi dễ hiểu. |

Có thể dùng chung schema hoặc hàm kiểm tra để tránh lệch hợp đồng, nhưng không nên buộc domain phụ thuộc vào HTTP request model. Domain nên biểu diễn khái niệm và bất biến của nghiệp vụ, còn adapter chịu trách nhiệm chuyển đổi từ giao thức bên ngoài sang command hoặc value object phù hợp.

## 8. Các tình huống dễ bỏ sót

### 8.1. Nhiều boundary trong cùng một hệ thống

Một API có thể nhận request, ghi message rồi consumer xử lý sau. HTTP boundary cần kiểm tra schema và giới hạn request. Message consumer là một boundary mới: message có thể đến từ producer lỗi, bị sửa, phát lại hoặc tồn tại lâu hơn phiên bản schema ban đầu. Consumer phải xác thực nguồn theo mô hình hệ thống, kiểm tra version/schema, giới hạn kích thước và xử lý idempotency. Business layer vẫn kiểm tra quyền và bất biến phù hợp với actor hoặc nguồn sự kiện.

### 8.2. Tệp import và xử lý hàng loạt

Boundary của file upload cần giới hạn kích thước, loại tệp được hỗ trợ, số dòng và parser. Mỗi dòng cần được kiểm tra schema và báo lỗi cụ thể. Tuy nhiên, dòng có accountId đúng định dạng vẫn có thể nằm ngoài phạm vi mà người import được phép quản lý; dòng có số dư là decimal hợp lệ vẫn có thể vi phạm chính sách cập nhật. Business layer cần kiểm tra quyền, quy tắc và tính nhất quán cho từng bản ghi hoặc lô. Với thao tác lớn, dùng staging và phê duyệt trước khi commit.

### 8.3. Webhook và retry

Webhook handler cần xác minh chữ ký theo giao thức, parse payload và kiểm tra schema. Business layer phải kiểm tra event có áp dụng được cho trạng thái hiện tại không, có đúng đối tượng không và đã xử lý chưa. Dùng event ID hoặc idempotency key cùng lưu trữ nguyên tử để retry không nhân đôi tác động. Chữ ký hợp lệ chứng minh nguồn gửi theo khóa đã cấu hình; nó không tự chứng minh mọi giá trị nghiệp vụ trong event phù hợp với trạng thái hệ thống.

### 8.4. Dữ liệu từ database hoặc cache

Dữ liệu đã lưu có thể được tạo bởi phiên bản ứng dụng cũ, import, tiến trình khác hoặc một lỗi trước đó. Không cần parse lại mọi trường ở mọi lần đọc, nhưng các bất biến quan trọng phải được bảo vệ khi tạo và cập nhật, đồng thời có chiến lược phát hiện dữ liệu cũ hoặc sai lệch. Khi đọc dữ liệu từ hệ thống ngoài hoặc cache có thể không đồng bộ, cần kiểm tra version, nguồn và trạng thái trước khi dùng cho quyết định nhạy cảm.

### 8.5. Cập nhật một phần và trường bị thiếu

Với PATCH, cần phân biệt rõ trường không xuất hiện (không yêu cầu thay đổi), trường có giá trị null (có thể yêu cầu xóa hoặc đặt rỗng) và trường có giá trị cụ thể. Boundary parse đúng semantics này; business layer xác định việc xóa hoặc thay đổi có được phép không và có làm vi phạm bất biến không. Không dùng một object request đầy đủ để ghi đè toàn bộ model vì có thể vô tình đặt lại các trường không được gửi.

## 9. Phản hồi lỗi và ghi nhận sự kiện

Lỗi boundary thường là lỗi giao thức hoặc schema, ví dụ payload không parse được, thiếu trường bắt buộc hoặc vượt giới hạn. Lỗi business thường là hành động không được phép trong bối cảnh hiện tại, ví dụ không đủ tồn kho, không có quyền hoặc trạng thái không hỗ trợ. Phân loại rõ giúp client xử lý đúng và giúp vận hành nhận diện lỗi.

Phản hồi cần nhất quán, không chứa stack trace, câu SQL, đường dẫn nội bộ, dữ liệu của người khác hoặc chi tiết giúp dò tìm tài nguyên nhạy cảm. Có thể trả mã lỗi ổn định và thông điệp ngắn cho người dùng; chi tiết phục vụ điều tra được ghi trong log có kiểm soát.

Không ghi toàn bộ payload không giới hạn vào log. Ghi loại lỗi, endpoint/use case, correlation ID, actor đã xác minh nếu có, kích thước hoặc mã trường liên quan và kết quả xử lý. Che token, mật khẩu, dữ liệu cá nhân và bí mật. Dữ liệu đầu vào có thể chứa CR/LF hoặc nội dung giả mạo log, vì vậy hãy dùng logger có cấu trúc và mã hóa theo định dạng log. Cần giới hạn tần suất log lỗi để một luồng request sai không gây cạn tài nguyên lưu trữ.

## 10. Kiểm thử theo từng tầng

Kiểm thử cần xác nhận dữ liệu sai bị chặn ở tầng phù hợp và các bất biến vẫn được giữ khi use case được gọi từ đường vào khác.

| Tầng | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Gateway / boundary | Body quá lớn, content type sai, JSON hỏng, cấu trúc quá sâu. | Bị từ chối trước khi gọi business use case; tài nguyên được giới hạn. |
| Schema | Thiếu trường, sai kiểu, enum lạ, trường ngoài hợp đồng, chuỗi quá dài. | Lỗi validation nhất quán; không có tác động phụ. |
| Canonicalization | Unicode, URL, ngày giờ hoặc đơn vị có nhiều biểu diễn. | Các tầng dùng cùng quy tắc; không kiểm tra một dạng rồi sử dụng dạng khác. |
| Authorization | Actor hợp lệ nhưng truy cập đối tượng hoặc tenant khác. | Business layer từ chối; không tiết lộ hoặc thay đổi dữ liệu trái quyền. |
| Domain invariant | Số lượng hợp lệ về kiểu nhưng vượt tồn kho; chuyển trạng thái bị cấm. | Use case từ chối và giữ nguyên bất biến. |
| Concurrency | Hai request đồng thời dùng tài nguyên cuối cùng. | Không vượt tồn kho, số dư hoặc hạn mức. |
| Alternate entry point | Cùng command đến từ HTTP, queue, import hoặc tác vụ nền. | Các bất biến business được áp dụng nhất quán ở mọi đường gọi. |
| Side effects | Request lỗi sau một bước kiểm tra hoặc trước commit. | Không tạo đơn hàng, phát message, thanh toán hoặc gửi thông báo một phần ngoài ý muốn. |
| Error/logging | Input chứa bí mật, CR/LF hoặc dữ liệu rất dài. | Phản hồi không lộ chi tiết; log có cấu trúc, được che và có giới hạn. |

Nên có kiểm thử đơn vị cho schema và quy tắc domain, kiểm thử tích hợp cho transaction và authorization, cùng kiểm thử API cho hợp đồng boundary. Đặc biệt, kiểm thử lỗi phải xác nhận trạng thái database và các side effect, không chỉ kiểm tra HTTP status. Một endpoint trả 400 hoặc 403 vẫn có thể đã ghi một phần dữ liệu nếu logic không được bao trong transaction hoặc không xử lý lỗi đúng cách.

## 11. Checklist thiết kế và review

1. Đã xác định mọi boundary: HTTP, webhook, file import, queue, adapter và công cụ quản trị chưa?
2. Mỗi boundary có giới hạn kích thước, thời gian, số phần tử và định dạng phù hợp chưa?
3. Schema request có riêng cho từng use case và chỉ cho phép trường client được gửi không?
4. Parse, canonicalization và validation có dùng cùng cách diễn giải ở các tầng không?
5. Danh tính actor có đến từ nguồn đã xác minh và quyền có được kiểm tra trên từng đối tượng không?
6. Business layer có tự bảo vệ bất biến, trạng thái, hạn mức và quy tắc tính toán không?
7. Các điều kiện phụ thuộc dữ liệu thay đổi có được kiểm tra sát thao tác ghi và bảo vệ trước cạnh tranh không?
8. Message, webhook và import có kiểm tra lại ở boundary riêng, hỗ trợ idempotency và schema version không?
9. Quy tắc có một nơi sở hữu rõ ràng, tránh sao chép logic dễ lệch giữa các tầng không?
10. Lỗi có được phân loại và phản hồi an toàn; log có giới hạn, cấu trúc và che dữ liệu nhạy cảm không?
11. Kiểm thử có chứng minh request sai không tạo thay đổi hoặc side effect ngoài ý muốn ở mọi đường gọi không?

Thiết kế tốt là từ chối sớm những gì boundary có thể xác định chắc chắn, sau đó để business layer quyết định hành động có hợp lệ với actor, đối tượng và trạng thái hiện tại hay không. Mỗi lớp chịu trách nhiệm cho loại quy tắc mà nó có đủ thông tin để thực thi; nhờ vậy, dữ liệu sai bị chặn trước khi tiêu tốn tài nguyên và các bất biến nghiệp vụ vẫn được bảo vệ dù use case được gọi qua bất kỳ boundary nào.
