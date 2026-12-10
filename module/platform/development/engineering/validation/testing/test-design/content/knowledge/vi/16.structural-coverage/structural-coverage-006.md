# Ảnh hưởng của exception, early return và nhánh mặc định

Trong **VALIDATION_TESTING_TEST_DESIGN**, bao phủ cấu trúc giúp nhóm biết test đã thực thi những phần nào của mã nguồn: câu lệnh, nhánh quyết định, điều kiện và đường xử lý lỗi. Tuy nhiên, số liệu bao phủ dễ gây hiểu nhầm nếu chỉ nhìn vào luồng thành công. Một hàm có thể trả kết quả đúng trong trường hợp thông thường nhưng vẫn xử lý sai khi ném exception, thoát sớm hoặc nhận một giá trị không khớp bất kỳ nhánh tường minh nào.

Exception, early return và nhánh mặc định đều thay đổi luồng điều khiển. Chúng có thể khiến một phần mã không được thực thi, làm một nhánh khác trở thành đường kết thúc, hoặc đưa chương trình sang handler/fallback. Thiết kế test cần nhận diện các đường đi này, chuẩn bị đầu vào có thể kích hoạt chúng và kiểm tra cả kết quả lẫn tác dụng phụ.

## 1. Bao phủ cấu trúc đo điều gì?

Bao phủ cấu trúc (structural coverage) đo mức độ các thành phần điều khiển trong chương trình đã được thực thi bởi bộ test. Một số loại thường gặp:

| Loại bao phủ | Câu hỏi |
|---|---|
| Statement coverage | Những câu lệnh nào đã được thực thi? |
| Branch/decision coverage | Mỗi kết quả của quyết định đã được đi qua chưa? |
| Condition coverage | Mỗi điều kiện boolean thành phần đã nhận cả true và false chưa? |
| MC/DC | Mỗi điều kiện có chứng minh được ảnh hưởng độc lập đến kết quả quyết định không? |
| Function/method coverage | Những hàm hoặc phương thức nào đã được gọi? |
| Path coverage | Những đường đi nào qua cấu trúc điều khiển đã được thực thi? |
| Exception coverage | Những đường ném, bắt và xử lý exception nào đã được kiểm tra? |

Các công cụ có thể dùng cách đếm và định nghĩa hơi khác nhau, đặc biệt với exception, short-circuit, async code, macro hoặc mã được sinh tự động. Hãy xác định rõ công cụ đang đo loại bao phủ nào và cách nó xem một nhánh.

Bao phủ cấu trúc là bằng chứng về việc mã đã chạy, không phải bằng chứng rằng kết quả nghiệp vụ đúng. Một test có thể thực thi mọi câu lệnh nhưng không có assertion đủ mạnh. Ngược lại, một test có oracle tốt vẫn có thể chưa đi qua các nhánh quan trọng.

## 2. Exception thay đổi luồng điều khiển như thế nào?

Exception là cơ chế chuyển quyền điều khiển khỏi vị trí phát sinh lỗi để tìm handler phù hợp. Khi exception được ném:

- Các câu lệnh còn lại trong khối hiện tại có thể bị bỏ qua.
- Luồng có thể đi đến khối catch/handler phù hợp.
- Nếu không có handler trong phạm vi, exception tiếp tục lan lên caller.
- Khối finally hoặc cơ chế cleanup tương đương có thể vẫn chạy theo ngữ nghĩa ngôn ngữ.
- Trạng thái và tác dụng phụ đã thực hiện trước thời điểm ném exception có thể vẫn tồn tại.

Ví dụ:

~~~js
function loadProfile(userId, repository) {
  const user = repository.findById(userId);
  if (!user) {
    throw new NotFoundError("User not found");
  }

  return {
    id: user.id,
    displayName: user.displayName
  };
}
~~~

Hàm có ít nhất hai kết quả điều khiển quan trọng:

1. Không tìm thấy người dùng: ném NotFoundError và không thực thi phần tạo object kết quả.
2. Tìm thấy người dùng: tạo và trả hồ sơ.

Nếu bộ test chỉ dùng userId tồn tại, nhánh ném exception chưa được thực thi. Statement coverage của phần throw có thể chưa đạt, và quan trọng hơn, hợp đồng xử lý người dùng không tồn tại chưa được kiểm tra.

### Exception không phải một giá trị trả về thông thường

Không nên nhầm việc hàm trả một giá trị lỗi với việc hàm ném exception. Ví dụ:

- Hàm trả object kết quả có trường error là một hợp đồng trả về.
- Hàm ném exception chuyển luồng điều khiển đến caller hoặc handler.

Hai cách này đòi hỏi test khác nhau. Với exception, cần xác minh loại exception, thông tin cần thiết và nơi xử lý. Với error result, cần kiểm tra giá trị trả về và các trường hợp dữ liệu.

## 3. Phân biệt đường ném, đường bắt và đường lan truyền

Một exception path có thể gồm nhiều điểm cần kiểm tra:

| Điểm | Câu hỏi kiểm thử |
|---|---|
| Nguồn phát sinh | Điều kiện nào khiến exception được ném? |
| Loại exception | Đúng loại hoặc subtype được quy định chưa? |
| Handler | Handler nào bắt exception? |
| Phân loại | Handler có phân biệt lỗi nghiệp vụ, lỗi dữ liệu và lỗi hạ tầng không? |
| Tác động phụ | Có dữ liệu hoặc tài nguyên nào đã thay đổi trước khi lỗi xảy ra? |
| Lan truyền | Exception có tiếp tục lên caller khi không thuộc loại được xử lý không? |
| Chuyển đổi | Exception có được ánh xạ thành mã lỗi hoặc kết quả theo hợp đồng không? |

Ví dụ, một tầng repository có thể ném lỗi kết nối, tầng service có thể chuyển thành lỗi dịch vụ tạm thời, còn tầng API chuyển lỗi đó thành phản hồi theo hợp đồng. Chỉ kiểm tra API trả lỗi chưa chứng minh repository và service phân loại đúng mọi loại exception.

Không nhất thiết mọi tầng đều cần test tích hợp. Có thể kiểm tra việc chuyển đổi exception ở unit test và kiểm tra hợp đồng phản hồi ở API test. Cần bảo đảm mỗi trách nhiệm quan trọng có bằng chứng phù hợp.

## 4. Exception trong try/catch/finally

Khối try/catch/finally tạo thêm đường điều khiển:

~~~js
async function reserveInventory(order, inventory) {
  let reservation = null;

  try {
    reservation = await inventory.reserve(order.items);
    await saveReservation(order.id, reservation);
    return reservation;
  } catch (error) {
    if (error instanceof InsufficientStockError) {
      return { accepted: false, reason: "INSUFFICIENT_STOCK" };
    }
    throw error;
  } finally {
    recordAttempt(order.id);
  }
}
~~~

Các trường hợp cần xem xét:

- reserve thành công và save thành công.
- reserve ném InsufficientStockError.
- reserve ném lỗi hạ tầng khác.
- reserve thành công nhưng save thất bại.
- finally vẫn phải thực hiện ghi nhận lần thử theo hợp đồng.

Ví dụ này còn có một rủi ro: nếu reserve đã giữ hàng nhưng saveReservation thất bại, hàm có thể ném lỗi trong khi tài nguyên đã được giữ. Có thể cần hành động bù trừ để giải phóng reservation. Test nên xác minh trạng thái và tác dụng phụ, không chỉ xác minh exception được ném.

### Kiểm tra finally và cleanup

Khối finally thường được dùng để đóng tài nguyên, giải phóng lock hoặc ghi nhận trạng thái. Test cần kiểm tra cleanup trong cả đường thành công và đường exception:

- Tài nguyên được đóng đúng một lần.
- Lock được giải phóng kể cả khi thao tác thất bại.
- Cleanup không bị bỏ qua do early return.
- Lỗi phát sinh trong cleanup được xử lý theo chính sách và không che giấu lỗi gốc một cách ngoài ý muốn.

Ngữ nghĩa chi tiết phụ thuộc ngôn ngữ. Ví dụ JavaScript có thể cho phép return hoặc throw trong finally ghi đè kết quả return/throw trước đó. Trong Java, try-with-resources có quy tắc riêng về suppressed exception. Test cần theo đúng ngôn ngữ và runtime đang dùng.

## 5. Early return làm thay đổi những đường đi nào?

Early return là việc kết thúc hàm trước khi đến cuối thân hàm khi một điều kiện đã được đáp ứng. Cách viết này thường giúp giảm nesting và làm rõ guard clause, nhưng tạo ra các đường kết thúc riêng.

Ví dụ:

~~~js
function calculateDiscount(customer, cart) {
  if (!customer) return 0;
  if (!customer.isActive) return 0;
  if (cart.total < 500000) return 0;

  return cart.total * 0.1;
}
~~~

Hàm có nhiều điểm kết thúc:

- Không có customer.
- Customer không hoạt động.
- Giá trị giỏ hàng thấp hơn ngưỡng.
- Tất cả điều kiện đạt và tính giảm giá.

Nếu test chỉ kiểm tra khách hàng hoạt động với giỏ hàng đủ lớn, các nhánh return sớm chưa được kiểm tra. Một test tổng quát có thể gọi hàm nhiều lần với dữ liệu khác nhau để đi qua từng nhánh, nhưng cần assertion riêng cho từng kết quả.

### Early return có thể che giấu tác dụng phụ

Hãy xem:

~~~js
async function submitOrder(order, notifier) {
  if (!order) return { ok: false, reason: "MISSING_ORDER" };
  if (order.status !== "DRAFT") {
    return { ok: false, reason: "INVALID_STATUS" };
  }

  await persistOrder(order);
  await notifier.send(order.id);
  return { ok: true };
}
~~~

Ngoài kết quả trả về, test cần xác minh:

- Với order thiếu, không ghi dữ liệu và không gửi thông báo.
- Với trạng thái không hợp lệ, không ghi dữ liệu và không gửi thông báo.
- Với trạng thái DRAFT, dữ liệu được lưu và thông báo được gửi đúng theo hợp đồng.

Chỉ assert reason là chưa đủ nếu mục tiêu còn yêu cầu không có tác dụng phụ.

## 6. Guard clause và các điều kiện độc lập

Early return thường được dùng như guard clause. Khi có nhiều guard, mỗi điều kiện có thể tạo một nhánh riêng. Test cần xác định:

- Mỗi guard có thể được kích hoạt độc lập không?
- Khi nhiều guard cùng sai, guard nào được đánh giá trước?
- Thứ tự kiểm tra có ảnh hưởng đến lỗi trả về hoặc tác dụng phụ không?
- Có dữ liệu nào được truy cập trước khi guard phù hợp chạy không?

Ví dụ:

~~~js
function transfer(account, amount) {
  if (!account) return "ACCOUNT_REQUIRED";
  if (account.status !== "ACTIVE") return "ACCOUNT_INACTIVE";
  if (amount <= 0) return "INVALID_AMOUNT";
  if (account.balance < amount) return "INSUFFICIENT_FUNDS";

  account.balance -= amount;
  return "ACCEPTED";
}
~~~

Một bộ test có thể gồm:

| Test | Account | Status | Amount | Balance | Kết quả mong đợi |
|---|---|---|---:|---:|---|
| T1 | null | — | 100 | — | ACCOUNT_REQUIRED |
| T2 | Có | SUSPENDED | 100 | 500 | ACCOUNT_INACTIVE |
| T3 | Có | ACTIVE | 0 | 500 | INVALID_AMOUNT |
| T4 | Có | ACTIVE | 600 | 500 | INSUFFICIENT_FUNDS |
| T5 | Có | ACTIVE | 300 | 500 | ACCEPTED, số dư còn 200 |

Nếu test T1 có amount sai đồng thời account null, kết quả vẫn là ACCOUNT_REQUIRED theo thứ tự guard trong ví dụ. Điều này có thể là hành vi cần kiểm tra nếu thứ tự lỗi thuộc hợp đồng. Nếu không, nên dùng dữ liệu độc lập để cô lập từng guard trước.

## 7. Nhánh mặc định là một phần của hợp đồng xử lý

Nhánh mặc định (default branch) xử lý các giá trị không khớp những nhánh đã liệt kê hoặc cung cấp giá trị dự phòng. Nó có thể xuất hiện trong:

- Câu lệnh switch.
- Cấu trúc if/else cuối cùng.
- Giá trị mặc định của tham số hoặc cấu hình.
- Nhánh fallback khi không tìm thấy handler.
- Bộ phân loại enum hoặc trạng thái.
- Cấu hình retry, timeout hoặc chính sách.

Ví dụ:

~~~js
function feeForDelivery(zone) {
  switch (zone) {
    case "INNER_CITY":
      return 20000;
    case "SUBURB":
      return 35000;
    case "REMOTE":
      return 60000;
    default:
      throw new UnsupportedZoneError(zone);
  }
}
~~~

Default trong ví dụ từ chối giá trị ngoài tập được hỗ trợ. Một nhánh mặc định khác có thể trả giá trị fallback:

~~~js
function labelForStatus(status) {
  switch (status) {
    case "PAID": return "Đã thanh toán";
    case "CANCELLED": return "Đã hủy";
    default: return "Chưa xác định";
  }
}
~~~

Hai kiểu default có ý nghĩa khác nhau:

- **Default từ chối:** giá trị không hỗ trợ phải gây lỗi hoặc kết quả từ chối rõ ràng.
- **Default fallback:** hệ thống dùng một giá trị dự phòng để tiếp tục.

Test phải xác minh đúng chính sách. Không mặc định nhánh default luôn là lỗi.

## 8. Phân biệt giá trị chưa biết, giá trị thiếu và giá trị không hợp lệ

Nhánh default thường nhận nhiều loại đầu vào khác nhau nếu mô hình dữ liệu không phân biệt rõ. Các trường hợp sau có thể có hành vi khác nhau:

| Đầu vào | Ý nghĩa có thể có |
|---|---|
| Trường bị thiếu | Caller không cung cấp giá trị |
| null | Caller chủ động cung cấp giá trị rỗng |
| Chuỗi rỗng | Có trường nhưng không có nội dung |
| Giá trị enum đã biết | Thuộc tập trạng thái được hỗ trợ |
| Giá trị enum mới/không biết | Caller hoặc hệ thống ngoài gửi phiên bản mới |
| Sai kiểu | Dữ liệu không đúng schema |
| Giá trị hợp lệ về kiểu nhưng không hỗ trợ | Cần chính sách fallback hoặc từ chối |

Không gộp các trường hợp này vào một test “giá trị khác”. Với API có versioning, giá trị enum mới có thể đến từ một dịch vụ được nâng cấp trước. Default có thể cần xử lý tương thích thay vì làm toàn bộ luồng thất bại.

Ví dụ, nếu client cũ nhận trạng thái đơn mới là ON_HOLD, hệ thống có thể:

- Hiển thị nhãn “Chưa xác định” nhưng vẫn cho đọc dữ liệu.
- Từ chối một hành động không hiểu được.
- Ghi log và chuyển sang xử lý thủ công.

Chính sách phải được xác định theo mục đích của từng trường. Một default hiển thị có thể an toàn trong khi default thực thi hành động nghiệp vụ có thể nguy hiểm.

## 9. Nhánh mặc định và forward compatibility

Trong hệ thống phân tán, một service có thể gửi enum hoặc event mới trước khi consumer được cập nhật. Nhánh default giúp consumer không sụp đổ khi gặp giá trị chưa biết, nhưng fallback sai có thể làm sai nghiệp vụ.

Thiết kế test nên phân biệt:

- Giá trị đã biết và được hỗ trợ.
- Giá trị hợp lệ theo schema nhưng chưa được consumer biết.
- Giá trị sai schema.
- Giá trị thiếu hoặc null.
- Giá trị đã bị deprecated nhưng vẫn có thể xuất hiện trong dữ liệu cũ.

Với giá trị chưa biết, kiểm tra cả khả năng tiếp tục an toàn và giới hạn hành động. Ví dụ, consumer có thể lưu event thô và đưa vào dead-letter queue để điều tra; không nên tự chuyển trạng thái đơn thành COMPLETED chỉ vì default branch được thiết kế để “tiếp tục”.

Nếu default là fallback hiển thị, xác minh nó không làm mất dữ liệu gốc. Nếu default là từ chối, xác minh lỗi có thể quan sát và không có tác dụng phụ ngoài dự kiến.

## 10. Cách exception, early return và default ảnh hưởng đến coverage

Ba cấu trúc có thể tác động khác nhau đến các số liệu:

| Cấu trúc | Statement coverage | Branch coverage | Rủi ro khi chỉ chạy luồng thành công |
|---|---|---|---|
| Throw/exception | Câu lệnh throw và handler có thể chưa chạy | Đường ném/bắt/lan truyền chưa được đi qua | Lỗi bị chuyển sai loại hoặc không được xử lý |
| Early return | Các câu lệnh sau return bị bỏ qua trong lần chạy đó | Nhánh guard true/false chưa đủ trường hợp | Bỏ sót điều kiện đầu vào và tác dụng phụ không được chặn |
| Default branch | Câu lệnh fallback có thể chưa chạy | Nhánh không khớp các case chưa được kiểm tra | Giá trị mới hoặc không hợp lệ bị xử lý sai |

Một test đi qua nhánh default có thể tăng branch coverage nhưng vẫn chưa chứng minh fallback đúng. Tương tự, test bắt exception có thể tăng coverage nhưng chỉ assert rằng “có lỗi”, bỏ qua loại lỗi và trạng thái sau lỗi.

### Ví dụ về statement coverage và branch coverage

Với đoạn mã:

~~~js
function isEligible(user) {
  if (!user) return false;
  if (!user.active) return false;
  return user.age >= 18;
}
~~~

Một test duy nhất với user hoạt động và đủ tuổi có thể thực thi các câu lệnh kiểm tra user và return cuối, nhưng không đi qua các nhánh return sớm. Statement coverage và branch coverage sẽ phản ánh mức khác nhau tùy công cụ, nhưng rõ ràng các trường hợp user thiếu và user không hoạt động chưa được kiểm tra.

Hãy tạo test cho từng nhánh return sớm và cho trường hợp đủ điều kiện. Nếu cần condition coverage, phải làm cho từng điều kiện boolean nhận cả true và false trong ngữ cảnh phù hợp.

## 11. Thiết kế test cho exception

Với mỗi điểm có thể ném exception, hãy xem xét:

1. Điều kiện không gây lỗi: đường thành công.
2. Điều kiện gây exception dự kiến: đường handler tương ứng.
3. Exception loại khác: có được lan truyền hoặc chuyển đổi đúng không?
4. Lỗi xảy ra sau một phần tác dụng phụ: trạng thái có được bù trừ hoặc ghi nhận không?
5. Lỗi xảy ra trong cleanup/finally: lỗi gốc và lỗi cleanup được xử lý thế nào?
6. Nhiều lỗi cùng có thể xảy ra: handler hoặc thứ tự ưu tiên có đúng không?

### Ví dụ ma trận exception

| Tình huống | Kết quả mong đợi |
|---|---|
| Repository trả user | Trả hồ sơ |
| Repository trả không có user | Ném NotFoundError |
| Repository ném lỗi kết nối | Lỗi được chuyển đổi hoặc lan truyền theo hợp đồng |
| Repository trả dữ liệu sai schema | Từ chối hoặc báo lỗi dữ liệu theo chính sách |
| Ghi log lỗi thất bại | Không làm mất thông tin lỗi gốc ngoài chính sách |

Không cần tạo test cho mọi exception nội bộ nếu nó không ảnh hưởng đến hợp đồng hoặc rủi ro. Ưu tiên các exception có thể quan sát, làm thay đổi trạng thái hoặc ảnh hưởng đến dữ liệu/tài nguyên.

### Kiểm tra loại exception và nội dung

Khi hợp đồng quy định loại exception, test nên xác minh đúng lớp hoặc mã lỗi, không chỉ xác minh có bất kỳ exception nào. Có thể kiểm tra:

- Loại exception hoặc error code.
- Mã tài nguyên hoặc correlation ID nếu được phép.
- Thông tin nguyên nhân ở mức không lộ dữ liệu nhạy cảm.
- Exception không làm thay đổi trạng thái không liên quan.
- Caller nhận đúng kết quả theo hợp đồng.

Tránh assert toàn bộ message nếu thông điệp có thể thay đổi theo locale hoặc phiên bản. Chỉ kiểm tra message khi nội dung là một phần hợp đồng người dùng nhìn thấy.

## 12. Thiết kế test cho early return

Với mỗi guard clause, tạo test sao cho:

- Điều kiện guard được kích hoạt.
- Các guard trước đó không che mất điều kiện đang kiểm tra.
- Điều kiện hợp lệ để đi qua guard.
- Khi nhiều guard cùng sai, kiểm tra thứ tự chỉ khi thứ tự là một phần hợp đồng.
- Không có tác dụng phụ sau điểm return.

Ví dụ với hàm chuyển tiền ở phần trước, có thể thiết kế test độc lập cho:

- Account thiếu.
- Account bị khóa.
- Amount bằng 0.
- Số dư không đủ.
- Chuyển tiền thành công.

Với mỗi test từ chối, kiểm tra số dư không thay đổi và không tạo giao dịch. Với test thành công, kiểm tra số dư hai bên và giao dịch được ghi nhận đúng một lần nếu đó là hành vi của chức năng.

### Early return trong async function

Một async function có thể return trước khi gọi dịch vụ ngoài. Test cần xác minh:

- Promise resolve/reject đúng theo hợp đồng.
- Không gọi dependency nếu guard không đạt.
- Không tạo tác vụ nền hoặc thông báo.
- Không để Promise hoặc tài nguyên đang chờ bị rò rỉ.

Ví dụ, nếu user không có quyền, hàm phải trả kết quả từ chối trước khi gọi payment provider. Một assertion về response thôi chưa đủ; cần kiểm tra provider mock không nhận lệnh.

## 13. Thiết kế test cho nhánh default

Để kiểm tra default branch, trước tiên liệt kê toàn bộ giá trị được hỗ trợ. Sau đó tạo đầu vào ngoài tập đó theo từng loại:

- Giá trị hợp lệ về kiểu nhưng chưa biết.
- Giá trị đã biết nhưng không được hỗ trợ trong ngữ cảnh hiện tại.
- Trường thiếu.
- null.
- Chuỗi rỗng hoặc whitespace nếu trường là text.
- Sai kiểu hoặc sai schema.

Với từng trường hợp, xác minh:

- Default branch có được kích hoạt đúng không?
- Kết quả fallback hoặc lỗi có đúng hợp đồng không?
- Có lưu lại giá trị nguồn cần truy vết không?
- Có tác dụng phụ nào không nên xảy ra không?
- Dữ liệu không xác định có bị biến thành trạng thái nghiệp vụ nguy hiểm không?

Nếu switch có default throw, test phải chứng minh các case đã biết không vô tình rơi vào default do lỗi chính tả hoặc khác biệt chữ hoa/thường. Nếu default trả fallback, test phải chứng minh giá trị hợp lệ mới không bị xử lý như một case cũ khi chưa có quyết định.

## 14. Kết hợp statement, branch và condition coverage

Không nên chọn một tỷ lệ coverage duy nhất làm đại diện cho toàn bộ chất lượng. Mỗi loại phát hiện một khoảng trống khác nhau.

Ví dụ:

~~~js
function approve(user, amount) {
  if (user && user.active && amount > 0) {
    return true;
  }
  return false;
}
~~~

Một bộ test nên bao gồm các tổ hợp để kiểm tra:

- user null.
- user tồn tại nhưng inactive.
- user active nhưng amount không dương.
- user active và amount dương.

Để đạt condition coverage, cần làm cho từng điều kiện boolean nhận cả true và false. Tuy nhiên, short-circuit có thể khiến một số biểu thức không được đánh giá khi điều kiện trước đã false. Công cụ có thể báo condition coverage theo cách khác nhau; hãy đọc định nghĩa cụ thể của công cụ.

### MC/DC khi cần chứng minh ảnh hưởng độc lập

Modified Condition/Decision Coverage (MC/DC) yêu cầu chứng minh mỗi điều kiện thành phần có thể độc lập làm thay đổi kết quả quyết định trong khi các điều kiện khác được kiểm soát phù hợp. Nó thường được dùng trong các lĩnh vực có yêu cầu bảo đảm cao.

MC/DC không chỉ là chạy mỗi điều kiện một lần true và một lần false. Cần xây dựng cặp test cho thấy thay đổi một điều kiện làm đổi kết quả quyết định, đồng thời giữ các điều kiện còn lại phù hợp với logic. Với biểu thức có short-circuit hoặc điều kiện phụ thuộc, việc chọn cặp test cần cẩn thận.

## 15. Cyclomatic complexity và đường đi kiểm thử

Cyclomatic complexity ước lượng số đường đi độc lập trong đồ thị luồng điều khiển. Với một đồ thị có P thành phần liên thông, công thức tổng quát là:

\[
V(G) = E - N + 2P
\]

Trong đó:

- E là số cạnh.
- N là số nút.
- P là số thành phần liên thông.

Với một đồ thị điều khiển đơn liên thông, có thể ước lượng bằng số điểm quyết định cộng 1. Tuy nhiên, cách đếm thực tế cần chú ý các nhánh exception, điều kiện ghép, short-circuit, switch và mã sinh tự động.

Cyclomatic complexity có thể giúp ước lượng số đường đi độc lập cần xem xét, nhưng không chứng minh đã kiểm tra mọi đường đi. Một đường đi độc lập về mặt đồ thị cũng có thể không khả thi do ràng buộc dữ liệu hoặc trạng thái.

### Khi exception và early return làm tăng độ phức tạp

Mỗi guard có thể tạo một nhánh thoát; mỗi handler có thể tạo thêm đường xử lý; default branch thêm đường cho giá trị không khớp. Khi số đường tăng:

- Ưu tiên các đường có tác động nghiệp vụ lớn.
- Dùng bảng quyết định cho nhiều điều kiện kết hợp.
- Dùng phân lớp tương đương và giá trị biên cho miền đầu vào.
- Dùng mô hình trạng thái cho chuỗi hành động và trạng thái.
- Ghi rõ đường không khả thi và căn cứ loại bỏ.

Không cố đạt path coverage toàn phần nếu vòng lặp, retry hoặc trạng thái bất đồng bộ làm số đường không giới hạn. Chọn giới hạn có căn cứ và kiểm tra các đường đi đại diện/rủi ro cao.

## 16. Ví dụ tổng hợp: xử lý yêu cầu hoàn tiền

Giả sử một hàm xử lý hoàn tiền có các quy tắc minh họa:

- Thiếu giao dịch thì từ chối sớm.
- Giao dịch chưa thanh toán thì từ chối.
- Giao dịch đã hoàn tiền toàn bộ thì trả kết quả đã xử lý, không tạo hoàn tiền mới.
- Giao dịch đủ điều kiện thì gọi nhà cung cấp.
- Nhà cung cấp có thể ném lỗi tạm thời hoặc lỗi từ chối vĩnh viễn.
- Trạng thái không nhận diện được phải đi vào nhánh default an toàn.

Bộ test có thể bao gồm:

| Test | Tình huống | Đường điều khiển cần đi qua | Kết quả cần xác minh |
|---|---|---|---|
| RF-01 | Không có giao dịch | Early return | Từ chối, provider không được gọi |
| RF-02 | Chưa thanh toán | Early return | Từ chối, không tạo hoàn tiền |
| RF-03 | Đã hoàn tiền | Early return/idempotent result | Không gửi lệnh hoàn tiền lần hai |
| RF-04 | Đủ điều kiện, provider thành công | Luồng thành công | Ghi nhận hoàn tiền đúng một lần |
| RF-05 | Provider timeout | Exception handler hoặc propagation | Trạng thái chờ đối soát/retry theo chính sách |
| RF-06 | Provider từ chối vĩnh viễn | Exception/error mapping | Lỗi được phân loại đúng |
| RF-07 | Trạng thái giao dịch không biết | Default branch | Từ chối hoặc fallback theo hợp đồng |

Trong các test RF-01 đến RF-03, cần xác minh provider không được gọi. Với RF-05, không kết luận giao dịch thất bại chỉ vì timeout; nếu có khả năng provider đã xử lý, phải đối soát trước khi retry. Với RF-07, kiểm tra không biến trạng thái không biết thành đã hoàn tiền.

## 17. Đọc báo cáo coverage một cách có trách nhiệm

Khi xem báo cáo:

1. Xác định loại coverage đang đo và mẫu số của nó.
2. Xem các dòng chưa được bao phủ có phải mã thực thi, mã sinh hoặc mã không thuộc phạm vi.
3. Tìm các exception handler chưa được kích hoạt.
4. Tìm các return sớm hoặc default branch chưa được đi qua.
5. Xác định test nào đã đi qua nhánh nhưng không có assertion tương ứng.
6. Xem đường chưa phủ có thể xảy ra trong nghiệp vụ hay không.
7. Bổ sung test hoặc ghi lý do loại trừ có thể kiểm chứng.

Một nhánh không được bao phủ có thể là lỗi thiết kế test, nhưng cũng có thể là mã chết, điều kiện không thể xảy ra hoặc tính năng ngoài phạm vi. Không xóa hoặc vô hiệu hóa mã chỉ để tăng tỷ lệ. Trước tiên, xác định vai trò và tính khả thi của nhánh đó.

### Coverage cao vẫn có thể bỏ lọt lỗi

Ví dụ test thực thi catch block nhưng chỉ xác minh rằng hàm không crash. Handler có thể đang chuyển mọi lỗi thành lỗi xác thực, kể cả lỗi hệ thống. Coverage vẫn tăng nhưng phân loại lỗi sai.

Test đi qua default branch nhưng không xác minh dữ liệu hoặc tác dụng phụ. Test đi qua early return nhưng không kiểm tra dependency không bị gọi. Do đó, mọi nhánh quan trọng cần gắn với expected result và assertion có ý nghĩa.

## 18. Checklist thiết kế test cho exception, early return và default

- [ ] Đã liệt kê điểm ném exception và loại lỗi có thể phát sinh.
- [ ] Đã kiểm tra đường thành công, đường handler và đường lan truyền cần thiết.
- [ ] Handler phân loại đúng exception và ánh xạ đúng kết quả theo hợp đồng.
- [ ] Tác dụng phụ trước lỗi được kiểm tra hoặc bù trừ.
- [ ] Cleanup/finally được xác minh trong cả đường thành công và lỗi.
- [ ] Mỗi early return quan trọng có test kích hoạt riêng.
- [ ] Các guard được cô lập để tránh điều kiện trước che mất điều kiện sau.
- [ ] Không có dependency hoặc tác dụng phụ sau early return ngoài dự kiến.
- [ ] Default branch được kiểm tra bằng giá trị chưa biết, thiếu, null và sai kiểu theo hợp đồng.
- [ ] Default fallback không tạo trạng thái nghiệp vụ sai hoặc làm mất dữ liệu nguồn.
- [ ] Statement, branch và condition coverage được hiểu theo định nghĩa công cụ.
- [ ] MC/DC được áp dụng khi yêu cầu mức bảo đảm phù hợp.
- [ ] Nhánh không khả thi hoặc ngoài phạm vi có lý do truy vết.
- [ ] Mỗi nhánh quan trọng có assertion và bằng chứng.

## 19. Bài tập áp dụng

Một hàm xác nhận đặt lịch có các quy tắc:

- Nếu lịch không tồn tại, trả lỗi NOT_FOUND ngay.
- Nếu lịch đã hủy hoặc hết hạn, trả lỗi trạng thái.
- Nếu người dùng không có quyền, từ chối.
- Nếu lịch hợp lệ, gửi yêu cầu xác nhận đến dịch vụ ngoài.
- Nếu dịch vụ ngoài timeout, ghi nhận trạng thái chờ đối soát.
- Nếu dịch vụ trả trạng thái không biết, đi qua nhánh default và không xác nhận lịch.

Hãy thực hiện:

1. Vẽ sơ đồ luồng điều khiển và đánh dấu từng early return, điểm ném/bắt exception và default branch.
2. Lập danh sách test cho từng guard, đường thành công, timeout và trạng thái không biết.
3. Với mỗi early return, xác minh dịch vụ ngoài không bị gọi.
4. Với timeout, xác định bằng chứng cần có để phân biệt chưa xử lý với đã xử lý nhưng mất phản hồi.
5. Với default, kiểm tra lịch không chuyển sang CONFIRMED và dữ liệu gốc vẫn truy vết được.
6. Đề xuất assertion cho finally/cleanup nếu hàm có giữ lock hoặc tài nguyên.
7. Đối chiếu bộ test với statement, branch và condition coverage; nêu những giới hạn mà tỷ lệ coverage không phản ánh.

**Tiêu chí tự đánh giá:** Mỗi đường điều khiển quan trọng có test và expected result; exception được phân loại đúng; early return ngăn tác dụng phụ không mong muốn; default xử lý an toàn giá trị chưa biết; báo cáo coverage được dùng để tìm khoảng trống thay vì thay thế đánh giá chất lượng.

Exception, early return và nhánh mặc định làm thay đổi cách chương trình đi qua mã nguồn và tạo ra các đường xử lý có rủi ro riêng. Khi test kích hoạt có chủ đích từng đường, xác minh kết quả cùng tác dụng phụ và đọc báo cáo coverage theo đúng định nghĩa, nhóm có thể đánh giá độ bao phủ cấu trúc sát với hành vi thực tế hơn.
