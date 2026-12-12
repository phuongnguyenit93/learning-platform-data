# Validation cú pháp và validation ngữ nghĩa

Dữ liệu đi vào ứng dụng qua URL, header, cookie, body JSON, biểu mẫu, tệp tải lên hoặc API của hệ thống khác đều có thể bị người gửi thay đổi. Input validation là lớp kiểm soát đầu tiên để xác định dữ liệu có đúng hình dạng và có ý nghĩa trong miền nghiệp vụ hay không. Hai câu hỏi cần được trả lời riêng là: **giá trị có đúng cú pháp mà giao diện đầu vào quy định không?** và **giá trị đó có hợp lệ trong ngữ cảnh sử dụng cụ thể không?**

Bài học này phân biệt validation cú pháp (syntactic validation) với validation ngữ nghĩa (semantic validation), trình bày cách phối hợp hai lớp kiểm tra ở ranh giới tin cậy và chỉ ra những giới hạn cần giữ khi dữ liệu được dùng trong truy vấn, xử lý tệp, API, log hoặc đầu ra HTML.

## 1. Hai lớp kiểm tra trả lời hai câu hỏi khác nhau

**Validation cú pháp** xác định dữ liệu có tuân theo cấu trúc, kiểu, định dạng và ngữ pháp đã công bố hay không. Nó kiểm tra cách biểu diễn của giá trị.

Ví dụ:

- Mã đơn hàng phải có dạng ORD- theo sau bởi các chữ số.
- Trường quantity phải là số nguyên, không phải chuỗi tùy ý, số thập phân hay giá trị null.
- Ngày phải tuân theo định dạng ISO 8601 mà API hỗ trợ.
- Trường email phải tuân theo quy tắc cú pháp email được ứng dụng lựa chọn.
- Request JSON phải parse được và có các trường bắt buộc với đúng kiểu.

**Validation ngữ nghĩa** xác định giá trị đã parse có hợp lý và được phép trong miền dữ liệu, quy tắc nghiệp vụ và trạng thái hiện tại hay không. Nó kiểm tra ý nghĩa của giá trị.

Ví dụ:

- Ngày bắt đầu không được sau ngày kết thúc.
- Số lượng đặt hàng phải lớn hơn 0 và không vượt quá giới hạn đơn hàng.
- Ngày giao hàng phải nằm trong khoảng thời gian mà dịch vụ hỗ trợ.
- Một loại tiền tệ phải được hỗ trợ cho giao dịch đang thực hiện.
- Một chuyển khoản phải tuân thủ hạn mức và số dư khả dụng tại thời điểm ghi nhận.

Một giá trị có thể đúng cú pháp nhưng sai ngữ nghĩa. Chuỗi 2026-02-31 có thể khớp biểu thức định dạng YYYY-MM-DD, nhưng không phải ngày lịch hợp lệ. Số nguyên 9000 có thể hợp lệ về cú pháp cho trường số lượng, nhưng vượt giới hạn đặt hàng. Ngược lại, một giá trị có thể có ý nghĩa trong nghiệp vụ nhưng không được biểu diễn đúng cú pháp API yêu cầu, chẳng hạn ngày viết theo định dạng địa phương trong khi API chỉ nhận ISO 8601.

| Tiêu chí | Validation cú pháp | Validation ngữ nghĩa |
|---|---|---|
| Câu hỏi | Dữ liệu có đúng cấu trúc và định dạng không? | Dữ liệu có hợp lý trong ngữ cảnh này không? |
| Thời điểm | Sau khi nhận và parse dữ liệu | Sau khi có giá trị đã parse, có thể cần tra cứu trạng thái nghiệp vụ |
| Phạm vi | Kiểu, trường bắt buộc, grammar, format, độ dài, enum/schema | Miền giá trị, quan hệ giữa trường, quy tắc nghiệp vụ, trạng thái tài nguyên |
| Ví dụ | quantity là số nguyên dương theo schema | Số lượng không vượt tồn kho hoặc giới hạn đơn hàng |
| Kết quả lỗi | Không parse được hoặc sai schema | Parse được nhưng không thỏa điều kiện nghiệp vụ |

Ranh giới giữa hai lớp đôi khi phụ thuộc hợp đồng API. Ví dụ, một giá trị không nằm trong enum có thể được xem là lỗi schema hoặc lỗi miền giá trị. Điều quan trọng là hợp đồng phải rõ ràng, mọi lớp xử lý phải áp dụng nhất quán và lỗi phải được phân loại ổn định.

## 2. Xác định hợp đồng đầu vào trước khi kiểm tra

Không thể kiểm tra tốt nếu ứng dụng chưa định nghĩa dữ liệu nào được chấp nhận. Với mỗi endpoint hoặc chức năng, hãy mô tả schema cho từng trường:

- Tên trường và vị trí nhận: path, query, header, cookie, JSON body, form hay file.
- Trường bắt buộc, tùy chọn, có cho phép null hoặc chuỗi rỗng hay không.
- Kiểu dữ liệu và định dạng biểu diễn.
- Độ dài tối thiểu/tối đa, giới hạn số lượng phần tử và kích thước tổng thể.
- Tập giá trị được chấp nhận hoặc quy tắc grammar.
- Quan hệ với trường khác và quy tắc nghiệp vụ liên quan.
- Chính sách với trường không được hỗ trợ, trường trùng lặp hoặc giá trị mặc định.

Ví dụ hợp đồng cho API tạo đơn hàng:

| Trường | Hợp đồng cú pháp | Điều kiện ngữ nghĩa |
|---|---|---|
| customerId | Chuỗi định danh đúng mẫu, độ dài giới hạn | Tài khoản khách hàng tồn tại và đang ở trạng thái được phép giao dịch |
| items | Mảng có ít nhất một phần tử; mỗi phần tử có productId và quantity đúng kiểu | Sản phẩm có thể bán; số lượng nằm trong giới hạn cho từng sản phẩm |
| quantity | Số nguyên, không nhận số thập phân hoặc chuỗi pha trộn | Lớn hơn 0 và không vượt hạn mức mua |
| currency | Chuỗi mã tiền tệ theo schema, chẳng hạn ba chữ cái viết hoa | Tiền tệ được hỗ trợ cho cửa hàng và phương thức thanh toán |
| deliveryDate | Ngày hợp lệ theo định dạng API | Nằm trong lịch giao hàng được hỗ trợ |
| note | Chuỗi có độ dài tối đa | Nội dung được chấp nhận theo chính sách sản phẩm; khi hiển thị phải encode đúng ngữ cảnh |

Phân biệt rõ các trạng thái của trường: thiếu (missing), null, chuỗi rỗng và giá trị mặc định. Chúng không nhất thiết mang cùng ý nghĩa. Chẳng hạn, thiếu deliveryDate có thể có nghĩa là dùng ngày mặc định, trong khi deliveryDate: null có thể là request sai schema. Không tự động chuyển mọi giá trị thành chuỗi hoặc số bằng ép kiểu lỏng vì điều đó có thể làm mất khác biệt mà hợp đồng cần kiểm tra.

## 3. Validation cú pháp: kiểm tra cấu trúc và cách biểu diễn

### Parse bằng parser chuẩn

Dùng parser của nền tảng hoặc thư viện được duy trì để xử lý URL, JSON, ngày, MIME multipart và các định dạng phức tạp. Tránh tự viết parser bằng cách tách chuỗi hoặc regex cho toàn bộ ngôn ngữ.

Ví dụ, JSON body phải được parse trước khi kiểm tra schema:

~~~javascript
let body;

try {
  body = JSON.parse(requestBody);
} catch {
  throw new BadRequestError("Malformed JSON");
}

if (body === null || typeof body !== "object" || Array.isArray(body)) {
  throw new BadRequestError("Expected a JSON object");
}
~~~

Đoạn mã này kiểm tra cú pháp JSON và hình dạng cấp cao nhất. Nó chưa xác nhận trường nào bắt buộc, kiểu của từng trường hoặc tính hợp lệ nghiệp vụ. Những kiểm tra đó cần thực hiện ở các bước tiếp theo.

Giới hạn kích thước request và số lượng phần tử trước hoặc trong quá trình parse theo khả năng của nền tảng. Một JSON hợp lệ nhưng rất lớn, mảng lồng nhau quá sâu hoặc chuỗi cực dài vẫn có thể tiêu tốn tài nguyên đáng kể. Input validation cần đi cùng giới hạn body, timeout, giới hạn độ sâu và rate limit phù hợp.

### Kiểm tra kiểu và định dạng nghiêm ngặt

Không nên dựa vào ép kiểu tự động để biến dữ liệu thành giá trị hợp lệ. Trong JavaScript, các biểu thức như Number(" "), parseInt("12abc") hoặc phép so sánh lỏng có thể tạo kết quả ngoài ý muốn. Hãy xác định chính xác định dạng đầu vào rồi mới parse.

Ví dụ, API nhận số trang dưới dạng query string:

~~~javascript
const pageValues = url.searchParams.getAll("page");

if (pageValues.length > 1) {
  throw new BadRequestError("page must appear once");
}

const rawPage = pageValues[0] ?? "1";

// Cú pháp: chữ số thập phân, không dấu, không số mũ, không số 0 đứng đầu.
if (!/^[1-9][0-9]{0,4}$/.test(rawPage)) {
  throw new BadRequestError("Invalid page format");
}

const page = Number(rawPage);

if (!Number.isSafeInteger(page)) {
  throw new BadRequestError("Invalid page number");
}
~~~

Biểu thức chính quy chỉ kiểm tra cú pháp và độ dài biểu diễn. Nó không thay thế kiểm tra giới hạn nghiệp vụ. Ví dụ 99999 có thể đúng định dạng nhưng số trang tối đa của dịch vụ chỉ là 5000; điều kiện đó thuộc validation ngữ nghĩa.

Với định danh, nên dùng grammar rõ ràng, chẳng hạn chữ hoa, chữ số và dấu gạch nối với độ dài giới hạn. Tránh sửa một chuỗi sai thành chuỗi khác bằng cách xóa ký tự lạ rồi tiếp tục xử lý. Cách làm đó có thể khiến hai đầu vào khác nhau biến thành cùng một định danh hoặc làm thay đổi ý nghĩa người dùng gửi.

### Kiểm tra trường, kiểu và phần tử lặp

Schema cần xác định:

- Có trường bắt buộc nào bị thiếu không?
- Có trường nào mang sai kiểu, sai cấu trúc lồng nhau hoặc vượt độ dài không?
- Có trường không được hỗ trợ cần từ chối không?
- Tham số đơn trị có bị lặp không?
- Mảng có số phần tử và kích thước phần tử nằm trong giới hạn không?

Ví dụ query role=user&role=admin có thể được các framework hoặc thành phần trung gian diễn giải khác nhau. Nếu role được định nghĩa là đơn trị, hãy lấy toàn bộ giá trị và từ chối khi có nhiều hơn một giá trị. Nếu một tham số thực sự là danh sách, hãy định nghĩa rõ cách xử lý thứ tự, phần tử trùng và số lượng tối đa.

JSON cũng có thể chứa tên thuộc tính trùng lặp. Nhiều parser chỉ giữ một giá trị, thường là giá trị xuất hiện sau cùng. Nếu hệ thống ký số, kiểm tra bảo mật hoặc gateway diễn giải JSON khác với ứng dụng, dữ liệu có thể bị hiểu không nhất quán. Với hợp đồng nhạy cảm, cần chọn parser hoặc lớp kiểm tra có chính sách rõ ràng về khóa trùng, và bảo đảm mọi thành phần cùng diễn giải payload theo một cách.

### Ngày, giờ, số và Unicode

Một chuỗi ngày khớp định dạng chưa chắc là ngày hợp lệ. Hãy parse bằng thư viện ngày giờ có quy tắc rõ ràng, kiểm tra ngày lịch, múi giờ và độ chính xác. Nếu API nhận timestamp, cần quy định rõ UTC hay offset, đơn vị giây hay mili giây, và cách xử lý giá trị không có múi giờ.

Số cũng cần chú ý đến:

- Tràn số hoặc vượt miền an toàn của kiểu số.
- NaN, Infinity, số mũ và dấu âm ngoài quy định.
- Sai số dấu phẩy động khi xử lý tiền tệ.
- Khác biệt dấu thập phân hoặc dấu phân nhóm theo locale.
- Số nguyên lớn vượt độ chính xác của kiểu dữ liệu.

Với tiền tệ, dùng kiểu decimal hoặc đơn vị nhỏ nhất (ví dụ số xu) với giới hạn rõ ràng; không dựa vào số dấu phẩy động nhị phân để so sánh số tiền chính xác.

Unicode có thể biểu diễn ký tự nhìn giống nhau bằng các code point khác nhau. Nếu ứng dụng cần so sánh định danh Unicode, hãy quy định chính sách chuẩn hóa, ví dụ NFC, và áp dụng nhất quán trước khi kiểm tra tính duy nhất và tra cứu. Không tự ý chuẩn hóa mọi loại dữ liệu: chính sách đối với tên đăng nhập, nội dung tự do, mật khẩu và mã định danh có thể khác nhau. Cần tránh dùng hình thức hiển thị của ký tự để kết luận hai chuỗi là cùng một định danh.

## 4. Validation ngữ nghĩa: kiểm tra miền giá trị và ngữ cảnh

Sau khi parse và xác nhận schema, ứng dụng kiểm tra xem giá trị có ý nghĩa trong miền nghiệp vụ hay không. Những kiểm tra phổ biến gồm:

**Miền giá trị:** số lượng phải dương, tỷ lệ phần trăm nằm trong khoảng cho phép, ngày không nằm ngoài thời gian hỗ trợ, trạng thái thuộc tập chuyển đổi hợp lệ.

**Quan hệ giữa các trường:** ngày bắt đầu không sau ngày kết thúc; số lượng nhân đơn giá phải phù hợp giới hạn giao dịch; địa chỉ giao hàng phải tương thích với phương thức vận chuyển; ít nhất một trong các phương thức liên hệ phải được cung cấp.

**Tài nguyên tham chiếu:** sản phẩm, danh mục, mã tiền tệ hoặc mã cấu hình được tham chiếu phải tồn tại và đang được hỗ trợ. Việc một ID có đúng cú pháp không chứng minh tài nguyên tương ứng tồn tại.

**Trạng thái và thời điểm:** đơn hàng chỉ được hủy khi đang ở trạng thái cho phép; phiếu giảm giá còn hiệu lực tại thời điểm áp dụng; tài khoản chưa bị khóa khi giao dịch được ghi nhận.

**Giới hạn nghiệp vụ:** số lượng tối đa mỗi đơn, hạn mức chuyển tiền, số lần thử, tổng giá trị, dung lượng lưu trữ hoặc khoảng thời gian truy vấn.

Một ví dụ kiểm tra quan hệ ngày:

~~~javascript
const start = parseIsoDate(input.startDate);
const end = parseIsoDate(input.endDate);

if (!start || !end) {
  throw new ValidationError("Dates must be valid ISO dates");
}

if (start > end) {
  throw new ValidationError("startDate must not be after endDate");
}

const maxRangeDays = 31;
if (daysBetween(start, end) > maxRangeDays) {
  throw new ValidationError("Date range is too large");
}
~~~

Trong ví dụ này, parser xác định hai ngày có hợp lệ theo định dạng và lịch hay không. So sánh thứ tự và giới hạn khoảng thời gian là các điều kiện ngữ nghĩa. Hàm daysBetween cần được định nghĩa theo lịch và múi giờ mà nghiệp vụ sử dụng; không nên tự giả định một ngày luôn bằng 24 giờ trong mọi múi giờ.

### Kiểm tra ngữ nghĩa có thể cần trạng thái dữ liệu

Một số điều kiện chỉ xác định được khi tra cứu dữ liệu hiện tại. Ví dụ, productId đúng mẫu nhưng sản phẩm đã ngừng bán; mã giảm giá tồn tại nhưng đã hết hạn; tài khoản đích tồn tại nhưng không nhận loại giao dịch này.

Các kiểm tra này phải được thực hiện ở phía server trên nguồn dữ liệu có thẩm quyền. Dữ liệu gửi từ client như available=true, isAdmin=true, balance=1000000 hoặc discount=50 không phải bằng chứng về trạng thái thật. Hãy tính toán hoặc đọc trạng thái từ nguồn đáng tin cậy.

Với điều kiện có thể thay đổi đồng thời, không chỉ kiểm tra một lần rồi mới ghi dữ liệu sau một khoảng thời gian. Ví dụ, kiểm tra tồn kho rồi tạo đơn hàng có thể bị lỗi race condition nếu hai request cùng mua sản phẩm cuối cùng. Hãy áp dụng ràng buộc ở cơ sở dữ liệu, transaction, khóa phù hợp hoặc thao tác cập nhật có điều kiện để kiểm tra và ghi nhận trạng thái một cách nhất quán.

## 5. Validation không thay thế authorization

Validation ngữ nghĩa có thể xác nhận một orderId đúng định dạng, đơn hàng tồn tại và trạng thái của nó cho phép hủy. Nhưng điều đó chưa chứng minh người gửi có quyền hủy đơn hàng ấy.

**Authorization** là quyết định độc lập dựa trên danh tính đã xác thực, vai trò, quyền, quan hệ sở hữu, tenant và chính sách truy cập. Không dùng một giá trị do client gửi như userId, tenantId, ownerId hoặc role để tự xác định quyền của người gửi.

Một luồng xử lý an toàn thường cần:

1. Xác thực danh tính bằng cơ chế phiên hoặc token đã được kiểm chứng.
2. Parse và validation cú pháp dữ liệu request.
3. Validation ngữ nghĩa đối với miền giá trị và quy tắc nghiệp vụ.
4. Kiểm tra quyền trên tài nguyên và hành động cụ thể.
5. Thực hiện thao tác trong transaction hoặc cơ chế nhất quán khi trạng thái có thể thay đổi.
6. Trả kết quả với dữ liệu đầu ra được serialize/encode đúng cách.

Thứ tự chi tiết có thể thay đổi theo kiến trúc và chính sách chống dò tìm tài nguyên. Ví dụ, một API có thể kiểm tra quyền trước khi trả lỗi chi tiết về trạng thái tài nguyên để tránh tiết lộ tài nguyên có tồn tại hay không. Dù triển khai theo thứ tự nào, validation và authorization phải là hai quyết định được xác định rõ.

## 6. Ví dụ tổng hợp: tạo đơn hàng

Giả sử API nhận JSON:

~~~json
{
  "items": [
    { "productId": "P-1042", "quantity": 2 }
  ],
  "currency": "VND",
  "deliveryDate": "2026-12-20",
  "note": "Giao vào giờ hành chính"
}
~~~

Có thể chia kiểm tra như sau:

| Bước | Kiểm tra | Loại |
|---|---|---|
| Parse JSON | Body là JSON hợp lệ, giới hạn kích thước được đáp ứng | Parse/cú pháp |
| Schema | items là mảng; productId là chuỗi đúng mẫu; quantity là số nguyên; currency là chuỗi mã hợp lệ | Cú pháp |
| Schema | deliveryDate là ngày hợp lệ theo định dạng API; note không vượt độ dài | Cú pháp |
| Quy tắc ngày | Ngày giao nằm trong lịch dịch vụ hỗ trợ | Ngữ nghĩa |
| Quy tắc sản phẩm | Sản phẩm đang được bán và số lượng nằm trong giới hạn | Ngữ nghĩa |
| Quy tắc tiền tệ | Cửa hàng và phương thức thanh toán hỗ trợ VND | Ngữ nghĩa |
| Authorization | Người dùng hiện tại được phép tạo đơn cho tài khoản/tenant liên quan | Kiểm soát truy cập |
| Ghi nhận | Tính giá từ dữ liệu server và cập nhật tồn kho/đơn hàng nhất quán | Nghiệp vụ và transaction |
| Phản hồi | Serialize JSON; khi hiển thị note trong HTML thì encode theo ngữ cảnh | Output handling |

Mã minh họa rút gọn:

~~~javascript
async function createOrder(request, currentUser) {
  const rawBody = await readBodyWithLimit(request, 64 * 1024);
  const input = parseJsonObject(rawBody);

  // Validation cú pháp: schema, kiểu, format, độ dài.
  validateOrderSchema(input);

  // Validation ngữ nghĩa: ngày, sản phẩm, số lượng, tiền tệ.
  const products = await loadProducts(input.items);
  validateOrderRules(input, products);

  // Authorization là bước kiểm tra riêng.
  authorizeCreateOrder(currentUser, input);

  // Kiểm tra và ghi nhận trạng thái cùng nhau để tránh race condition.
  return database.transaction(async (tx) => {
    const currentProducts = await tx.lockProducts(input.items);
    validateAvailability(input.items, currentProducts);

    const total = calculateTotalFromTrustedPrices(input.items, currentProducts);
    return tx.insertOrder({
      customerId: currentUser.customerId,
      items: input.items,
      currency: input.currency,
      deliveryDate: input.deliveryDate,
      total
    });
  });
}
~~~

Các hàm trong ví dụ đại diện cho những trách nhiệm riêng. validateOrderSchema không tra cứu quyền; validateOrderRules kiểm tra quy tắc nghiệp vụ; authorizeCreateOrder kiểm tra quyền; transaction kiểm tra lại điều kiện phụ thuộc trạng thái ngay tại thời điểm ghi nhận. Giá được tính từ dữ liệu đáng tin cậy trên server thay vì nhận tổng tiền do client tự khai báo.

## 7. Lỗi thường gặp và cách khắc phục

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Chỉ kiểm tra bằng regex | Bỏ sót ngày không tồn tại, quan hệ trường sai hoặc trạng thái nghiệp vụ không hợp lệ | Parse bằng thư viện phù hợp, sau đó kiểm tra ngữ nghĩa |
| Dùng ép kiểu lỏng | Chuỗi lẫn ký tự, số mũ, null hoặc giá trị đặc biệt bị diễn giải ngoài ý muốn | Kiểm tra grammar nghiêm ngặt trước khi chuyển kiểu |
| Chỉ kiểm tra ở client | Người dùng có thể bỏ qua giao diện và gửi request trực tiếp | Thực hiện validation có thẩm quyền ở server |
| Dùng blocklist ký tự | Bỏ sót cách biểu diễn khác và làm hỏng dữ liệu hợp lệ | Xác định schema/allowlist theo trường và từ chối dữ liệu sai |
| Tự sửa dữ liệu sai thành dữ liệu khác | Thay đổi ý nghĩa hoặc tạo định danh va chạm | Từ chối giá trị sai; chỉ canonicalize theo quy tắc đã định |
| Coi ID đúng mẫu là tài nguyên hợp lệ | Tài nguyên có thể không tồn tại, đã bị xóa hoặc không còn hoạt động | Tra cứu và kiểm tra trạng thái ở server |
| Coi tài nguyên tồn tại là người gửi có quyền | IDOR hoặc truy cập chéo tenant | Thực hiện authorization trên từng tài nguyên và hành động |
| Kiểm tra rồi ghi sau mà không bảo vệ đồng thời | Race condition làm vượt tồn kho hoặc hạn mức | Transaction, constraint hoặc cập nhật có điều kiện |
| Dùng validation để chống XSS/SQL injection | Dữ liệu có thể hợp lệ nhưng vẫn nguy hiểm tại sink | Tham số hóa truy vấn và output encoding theo ngữ cảnh |
| Trả lỗi nội bộ chi tiết | Lộ schema, dữ liệu hoặc cấu trúc hệ thống | Trả lỗi ổn định, giới hạn chi tiết và ghi log có kiểm soát |

Không nên xóa dấu nháy, dấu ngoặc hoặc ký tự đặc biệt khỏi mọi đầu vào với kỳ vọng làm dữ liệu an toàn. Những ký tự đó có thể hợp lệ trong tên, ghi chú hoặc nội dung văn bản. Validation quyết định dữ liệu có phù hợp hợp đồng hay không; sanitization chỉ phù hợp khi chủ đích chấp nhận một loại nội dung có cấu trúc như HTML rich text; output encoding bảo vệ tại nơi dữ liệu được sử dụng.

Ngay cả dữ liệu vượt qua validation vẫn phải được dùng an toàn. SQL phải dùng prepared statement hoặc API truy vấn có tham số. Lệnh hệ điều hành nên được gọi bằng API truyền executable và danh sách đối số riêng, tránh ghép đầu vào vào shell command. HTML và thuộc tính HTML cần output encoding phù hợp; JavaScript không nên được tạo bằng cách nối chuỗi dữ liệu; JSON cần serializer chuẩn. Với tệp tải lên, kiểm tra kích thước, loại nội dung thực tế, cấu trúc và quy tắc lưu trữ; phần mở rộng hoặc MIME type do client khai báo không đủ để chứng minh tệp an toàn.

## 8. Xử lý lỗi validation và ghi log

Phản hồi lỗi cần giúp client sửa request nhưng không tiết lộ thông tin nội bộ. Có thể trả danh sách lỗi theo trường, mã lỗi ổn định và thông điệp ngắn. Ví dụ:

~~~json
{
  "error": "VALIDATION_FAILED",
  "fields": [
    {
      "name": "quantity",
      "code": "OUT_OF_RANGE",
      "message": "Số lượng phải nằm trong giới hạn cho phép."
    }
  ]
}
~~~

HTTP 400 Bad Request thường dùng cho request sai cú pháp hoặc schema; 422 Unprocessable Content có thể dùng khi nội dung parse được nhưng không thỏa điều kiện xử lý. Quy ước status code phụ thuộc hợp đồng API; điều quan trọng là áp dụng nhất quán và không biến lỗi validation thành lỗi máy chủ 500.

Không trả stack trace, câu SQL, đường dẫn hệ thống, nội dung tệp nội bộ hoặc chi tiết xác nhận tài khoản nhạy cảm. Khi cần tránh dò tìm tài nguyên, có thể dùng thông báo chung cho trường hợp không tồn tại và không có quyền.

Log nên ghi mã lỗi, endpoint, correlation ID, loại kiểm tra thất bại và thông tin đã được giảm thiểu. Không ghi access token, session cookie, mật khẩu, toàn bộ payload hoặc dữ liệu cá nhân không cần thiết. Nếu ghi một phần đầu vào để điều tra, cần giới hạn độ dài, che dữ liệu nhạy cảm và xử lý CR/LF để dữ liệu người dùng không thể giả mạo dòng log.

## 9. Quy trình triển khai theo ranh giới tin cậy

Một quy trình có thể áp dụng cho API, biểu mẫu, upload và các đầu vào khác:

1. **Giới hạn tài nguyên:** giới hạn kích thước body, độ dài trường, số phần tử, độ sâu lồng nhau, thời gian parse và tần suất request.
2. **Phân tích bằng parser chuẩn:** xác định cấu trúc URL, JSON, multipart hoặc định dạng tương ứng; từ chối dữ liệu không parse được.
3. **Chuẩn hóa có chủ đích:** chỉ canonicalize khi hợp đồng định nghĩa các biểu diễn tương đương và thực hiện tại một lớp thống nhất trước khi áp dụng chính sách phụ thuộc vào dạng chuẩn.
4. **Validation cú pháp:** kiểm tra trường, kiểu, grammar, format, độ dài, giá trị bắt buộc, phần tử trùng và schema.
5. **Validation ngữ nghĩa:** kiểm tra miền giá trị, quan hệ trường, tài nguyên tham chiếu, thời gian, trạng thái và giới hạn nghiệp vụ.
6. **Authorization:** xác định người gửi được phép thực hiện hành động trên tài nguyên và tenant cụ thể hay không.
7. **Thực thi nhất quán:** dùng transaction hoặc ràng buộc dữ liệu cho các điều kiện phụ thuộc trạng thái có thể thay đổi đồng thời.
8. **Xử lý an toàn tại sink:** tham số hóa SQL, gọi tiến trình an toàn, kiểm tra đường dẫn, sanitize rich text khi cần và encode đầu ra theo ngữ cảnh.
9. **Phản hồi và log có kiểm soát:** trả lỗi ổn định, không lộ bí mật, ghi đủ thông tin vận hành nhưng giảm thiểu dữ liệu nhạy cảm.

Canonicalization cần được phối hợp giữa proxy, web server, framework và ứng dụng. Không kiểm tra một biểu diễn rồi sử dụng một biểu diễn khác sau khi giải mã hoặc chuyển đổi. Nếu một lớp giải mã URL trước và lớp sau tiếp tục giải mã lần nữa, chuỗi đã được kiểm tra có thể khác với chuỗi thực sự được dùng. Hãy xác định rõ lớp chịu trách nhiệm parse/normalize và kiểm thử các dạng mã hóa tương đương.

## 10. Ma trận kiểm thử

Kiểm thử nên bao gồm cả dữ liệu đúng và sai ở từng lớp:

| Nhóm | Dữ liệu thử | Kết quả mong đợi |
|---|---|---|
| Thiếu trường | Thiếu trường bắt buộc | Lỗi schema có thể nhận diện |
| Kiểu sai | Chuỗi thay cho số, object thay cho mảng, null ngoài hợp đồng | Bị từ chối theo schema |
| Sai grammar | ID có ký tự lạ, ngày sai định dạng, số có dấu hoặc số mũ ngoài quy định | Bị từ chối ở validation cú pháp |
| Biên độ dài | Chuỗi rỗng, đúng độ dài tối đa, vượt tối đa, payload rất lớn | Chấp nhận/từ chối theo giới hạn đã công bố |
| Giá trị lịch | Ngày không tồn tại, timestamp thiếu múi giờ khi yêu cầu offset | Bị từ chối hoặc xử lý theo chính sách thời gian rõ ràng |
| Biên miền | Số lượng 0, âm, tại hạn mức, vượt hạn mức | Chỉ giá trị trong miền được phép mới được chấp nhận |
| Quan hệ trường | Ngày bắt đầu sau ngày kết thúc; tổng số lượng vượt giới hạn | Bị từ chối ở validation ngữ nghĩa |
| Tham chiếu | Product ID đúng mẫu nhưng không tồn tại hoặc đã ngừng bán | Bị từ chối theo trạng thái nghiệp vụ |
| Trạng thái đồng thời | Hai request cùng mua đơn vị hàng cuối | Không vượt tồn kho nhờ transaction/constraint |
| Quyền truy cập | ID hợp lệ nhưng thuộc tenant khác | Bị từ chối bởi authorization |
| Unicode | Chuỗi có dạng chuẩn tương đương hoặc ký tự nhìn giống nhau | Áp dụng chính sách chuẩn hóa và duy nhất nhất quán |
| Injection và XSS | Giá trị hợp lệ về schema chứa ký tự đặc biệt | Được dùng an toàn qua tham số hóa và output encoding |
| Log | Đầu vào có CR/LF hoặc chứa token | Log không bị giả mạo và không lưu bí mật |

Các kiểm thử biên cần chạy ở server/API, không chỉ qua giao diện. Kiểm thử tích hợp cần xác nhận proxy, gateway và ứng dụng cùng hiểu request theo một quy tắc. Kiểm thử đồng thời cần xác nhận các ràng buộc nghiệp vụ vẫn đúng khi nhiều request cùng cập nhật một tài nguyên.

## 11. Checklist triển khai

- [ ] Hợp đồng đầu vào định nghĩa rõ trường bắt buộc, kiểu, format, độ dài và giới hạn số lượng.
- [ ] Parser chuẩn được dùng cho JSON, URL, ngày giờ và định dạng phức tạp.
- [ ] Validation cú pháp kiểm tra nghiêm ngặt, không dựa vào ép kiểu lỏng hoặc regex thay cho parser.
- [ ] Validation ngữ nghĩa kiểm tra miền giá trị, quan hệ trường, trạng thái và quy tắc nghiệp vụ.
- [ ] Thiếu, null, chuỗi rỗng, giá trị mặc định và tham số lặp có chính sách riêng.
- [ ] Mọi kiểm tra có thẩm quyền đều được thực hiện ở server.
- [ ] Authorization được thực hiện riêng cho danh tính, tenant, tài nguyên và hành động.
- [ ] Điều kiện phụ thuộc trạng thái được bảo vệ bằng transaction, constraint hoặc cập nhật có điều kiện.
- [ ] Canonicalization được định nghĩa rõ, thống nhất giữa các lớp và không giải mã lặp.
- [ ] Dữ liệu đã validation vẫn được tham số hóa/encode đúng tại SQL, shell, HTML, JavaScript, URL, JSON và log.
- [ ] Lỗi trả về ổn định, không tiết lộ stack trace, bí mật hoặc thông tin nội bộ.
- [ ] Kiểm thử gồm trường hợp sai schema, sai ngữ nghĩa, giá trị biên, Unicode, truy cập chéo tài nguyên và request đồng thời.

Validation cú pháp xác nhận dữ liệu được biểu diễn đúng hợp đồng; validation ngữ nghĩa xác nhận giá trị phù hợp với miền và ngữ cảnh nghiệp vụ. Kết hợp hai lớp với authorization, xử lý trạng thái nhất quán và bảo vệ tại sink giúp ứng dụng kiểm soát dữ liệu không tin cậy từ lúc nhận đến lúc sử dụng và phản hồi.
