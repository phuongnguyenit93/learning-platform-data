# Tránh test phụ thuộc thứ tự hoặc trạng thái của test khác

Một test đáng tin cậy phải cho cùng kết quả khi chạy riêng, chạy trong toàn bộ suite, chạy trước hoặc sau test khác và chạy song song trong điều kiện được hỗ trợ. Nếu test chỉ pass khi một test khác đã tạo dữ liệu, làm nóng cache, đặt đồng hồ hoặc khởi tạo biến toàn cục, test đó đang phụ thuộc vào trạng thái bên ngoài mà nó không tự quản lý.

Sự phụ thuộc này làm cho kết quả test khó dự đoán. Một test có thể pass trên máy lập trình viên nhưng fail trong CI; suite có thể pass khi chạy tuần tự nhưng fail khi chạy song song; một test fail có thể làm hàng loạt test sau fail theo dây chuyền. Việc chạy lại nhiều lần đôi khi làm lỗi biến mất mà không giải quyết nguyên nhân.

Thiết kế test độc lập nghĩa là mỗi test tự chuẩn bị các điều kiện cần thiết, chỉ sử dụng dữ liệu và tài nguyên mà nó sở hữu, kiểm tra kết quả của chính nó và dọn dẹp phần trạng thái mà nó tạo ra. Các test có thể dùng chung môi trường hoặc database, nhưng không được ngầm dựa vào thay đổi do test khác tạo ra.

Bài học này hướng dẫn nhận diện và loại bỏ phụ thuộc thứ tự/trạng thái, thiết kế fixture và dữ liệu riêng, quản lý setup/teardown, xử lý transaction và tài nguyên ngoài, chạy song song an toàn, kiểm soát thời gian/ngẫu nhiên và kiểm chứng tính độc lập của test suite.

Sau bài học, người học có thể:

- Nhận biết test phụ thuộc thứ tự, dữ liệu dùng chung hoặc trạng thái toàn cục.
- Phân biệt workflow test có chủ đích với sự phụ thuộc ngầm giữa các test.
- Thiết kế mỗi test có precondition, dữ liệu, expected result và cleanup riêng.
- Dùng fixture, factory, builder và namespace dữ liệu để cô lập test.
- Quản lý transaction, database, file, queue, cache và dịch vụ ngoài trong test.
- Viết setup/teardown an toàn kể cả khi assertion hoặc setup thất bại.
- Thiết kế test có thể chạy song song mà không tranh chấp dữ liệu.
- Kiểm soát clock, random seed, environment và cấu hình để tăng tính xác định.
- Phát hiện flaky test bằng chạy đảo thứ tự, lặp lại và chạy song song.
- Truy vết lỗi cô lập bằng test ID, resource ID và bằng chứng trạng thái trước/sau.

## 1. Tính độc lập của test là gì?

Một test độc lập có thể được thực thi trong môi trường được hỗ trợ mà không cần một test khác chạy trước để tạo dữ liệu hoặc thiết lập trạng thái. Nó tự khai báo và chuẩn bị precondition, thực hiện hành động, xác minh kết quả và quản lý tài nguyên do nó tạo ra.

Tính độc lập không có nghĩa mọi test phải tạo mới toàn bộ hạ tầng. Nhiều test có thể dùng chung một database test, container, browser hoặc server. Điều quan trọng là dữ liệu và trạng thái mutable được cô lập, đồng thời test không dựa vào tác động phụ của test khác.

### 1.1. Các đặc điểm của test độc lập

- Có thể chạy riêng và cho kết quả đúng.
- Không yêu cầu test khác chạy trước hoặc sau.
- Tự tạo hoặc khai báo dữ liệu ban đầu cần thiết.
- Không phụ thuộc ID, file, cache entry hoặc tài khoản do test khác tạo.
- Không để trạng thái mutable tồn tại ngoài phạm vi sở hữu mà không có quản lý.
- Có thể chạy lại sau khi thất bại mà không cần reset thủ công toàn môi trường.
- Khi chạy song song, không ghi đè dữ liệu hoặc tranh chấp tài nguyên ngoài dự kiến.
- Cleanup không xóa dữ liệu hoặc tài nguyên thuộc test khác.

### 1.2. Test độc lập không nhất thiết là test đơn lẻ

Một test có thể kiểm tra nhiều bước trong cùng một workflow, ví dụ tạo đơn, thanh toán và hủy đơn. Đây vẫn là một test độc lập nếu nó tự tạo đơn, điều khiển thanh toán, xác minh từng bước và dọn dữ liệu của chính nó.

Vấn đề xuất hiện khi test A tạo đơn, test B dựa vào ID của đơn đó để thanh toán, rồi test C dựa vào trạng thái của B để hủy. Khi đó, test B và C không thể chạy riêng hoặc đổi thứ tự. Nếu mục tiêu là kiểm tra workflow đầu-cuối, hãy giữ các bước trong cùng một test hoặc một scenario có vòng đời rõ ràng.

### 1.3. Sơ đồ phụ thuộc ngầm

```mermaid
flowchart LR
    A[Test A: tạo user] --> B[Test B: đăng nhập user]
    B --> C[Test C: xóa user]
```

Nếu mỗi test phụ thuộc test trước, suite chỉ hoạt động theo một thứ tự cố định. Thiết kế độc lập chuyển thành:

```mermaid
flowchart TD
    A[Test A: tạo user riêng → kiểm tra → cleanup]
    B[Test B: tạo user riêng → đăng nhập → cleanup]
    C[Test C: tạo user riêng → xóa → xác minh]
```

Mỗi test có thể chạy riêng, theo thứ tự bất kỳ hoặc song song nếu tài nguyên nền hỗ trợ.

## 2. Dấu hiệu test phụ thuộc thứ tự hoặc trạng thái

Các triệu chứng thường xuất hiện ở nhiều cấp:

- Test pass khi chạy riêng nhưng fail trong suite.
- Test pass khi chạy theo thứ tự mặc định nhưng fail khi shuffle.
- Test pass tuần tự nhưng fail khi chạy parallel.
- Chạy lại test fail thì pass mà không thay đổi code.
- Một test fail làm nhiều test sau fail vì dữ liệu bị để lại.
- Test cần chạy một test “khởi tạo” trước để tạo user, record hoặc cấu hình.
- Test chỉ pass sau khi xóa database, cache hoặc thư mục tạm bằng tay.
- Test phụ thuộc ID cố định hoặc dữ liệu tồn tại từ một lần chạy trước.
- Kết quả thay đổi theo timezone, ngày chạy, random seed hoặc môi trường.
- Cleanup của một test làm test khác mất dữ liệu.

### 2.1. Phân biệt lỗi sản phẩm và lỗi cô lập

Một test fail trong suite không tự động chứng minh sản phẩm có lỗi. Hãy kiểm tra:

1. Test có pass khi chạy riêng với cùng cấu hình không?
2. Kết quả có thay đổi khi đảo thứ tự không?
3. Test có dùng chung ID, tài khoản, file, queue hoặc cache key không?
4. Có test nào sửa hoặc xóa trạng thái mà test hiện tại đang đọc không?
5. Có resource nào chưa cleanup sau một lần chạy trước không?
6. Lỗi có lặp lại khi chạy song song không?

Nếu chỉ fail trong một thứ tự hoặc khi có test khác cùng chạy, ưu tiên điều tra shared state và fixture lifecycle.

### 2.2. Failure cascade

Failure cascade xảy ra khi một test làm sai trạng thái dùng chung và khiến nhiều test tiếp theo fail. Ví dụ test tạo user thất bại trước bước lưu, nhưng test sau vẫn giả định user đã tồn tại. Các lỗi phía sau có thể chỉ là hệ quả.

Khi điều tra, tìm lỗi đầu tiên trong chuỗi và trạng thái đã thay đổi tại thời điểm đó. Không sửa từng test downstream bằng cách thêm điều kiện né lỗi nếu nguyên nhân gốc là test đầu tiên không tự quản lý dữ liệu.

## 3. Các nguồn shared state thường gặp

Shared state là trạng thái có thể được nhiều test đọc hoặc sửa. Nó không chỉ nằm trong database.

| Nguồn trạng thái | Ví dụ phụ thuộc | Cách cô lập thường dùng |
|---|---|---|
| Database | Cùng email, order ID hoặc bản ghi cấu hình | Fixture riêng, ID duy nhất, transaction hoặc schema riêng |
| File system | Nhiều test ghi cùng file `output.csv` | Thư mục tạm riêng cho mỗi test |
| Cache | Test sau đọc entry do test trước làm nóng | Cache key riêng hoặc reset cache có kiểm soát |
| Queue/topic | Message cũ còn trong queue | Queue/subscription riêng, correlation ID và drain có kiểm soát |
| Process/global variable | Static counter, singleton mutable | Reset hoặc tạo instance riêng |
| Environment/config | Test đổi env var rồi không khôi phục | Scope cấu hình và restore trong teardown |
| Clock/timezone | Test đổi clock hoặc phụ thuộc ngày hiện tại | Clock injection, fixed clock, timezone rõ |
| Randomness | Dữ liệu sinh ngẫu nhiên không lưu seed | Seed cố định hoặc ghi seed khi fail |
| External account | Nhiều test cùng sửa một tài khoản sandbox | Account/tenant riêng hoặc khóa tài nguyên có chủ đích |
| Browser/session | Cookie, local storage hoặc tab dùng chung | Browser context/profile riêng |
| Port/process | Test cùng bind một cổng cố định | Port động hoặc resource allocator |
| Rate limit/quota | Test này tiêu quota làm test khác bị giới hạn | Quota riêng, mock hoặc lịch chạy có kiểm soát |

### 3.1. Shared immutable state và shared mutable state

Dữ liệu bất biến có thể được chia sẻ an toàn hơn, ví dụ schema, bộ hằng số hoặc fixture read-only đã được xác minh. Dữ liệu mutable cần được quản lý chặt vì một test có thể thay đổi nó và ảnh hưởng test khác.

Không phải mọi shared state đều nguy hiểm. Một test database dùng chung vẫn có thể an toàn nếu mỗi test tạo dữ liệu riêng và không có truy vấn hoặc cleanup vượt phạm vi. Ngược lại, một biến static nhỏ có thể gây phụ thuộc lớn nếu mọi test cùng thay đổi.

## 4. Thiết kế precondition cho từng test

Precondition mô tả trạng thái phải tồn tại trước khi hành động được thực hiện. Một test độc lập phải tạo hoặc xác minh precondition của chính nó.

### 4.1. Precondition cần cụ thể

Thay vì ghi:

> Có một người dùng hợp lệ trong hệ thống.

Hãy ghi:

> Test tạo một người dùng mới với email duy nhất trong namespace của test, trạng thái `ACTIVE`, role `CUSTOMER` và mật khẩu test đã biết. Không sử dụng tài khoản do test khác tạo.

Precondition cụ thể giúp xác định nguồn dữ liệu và tránh giả định ẩn.

### 4.2. Arrange – Act – Assert

Mẫu Arrange–Act–Assert (AAA) giúp thể hiện vòng đời của test:

1. **Arrange:** tạo dữ liệu và trạng thái ban đầu.
2. **Act:** thực hiện hành động đang kiểm thử.
3. **Assert:** xác minh kết quả và các bất biến liên quan.

Cleanup có thể nằm trong teardown hoặc khối `finally`, nhưng phải được xác định như một phần của vòng đời test.

```javascript
test("a customer can read their own order", async () => {
  const customer = await fixtures.createCustomer();
  const order = await fixtures.createOrder({
    customerId: customer.id,
    status: "PAID"
  });

  const response = await api.as(customer).get(`/orders/${order.id}`);

  expect(response.status).toBe(200);
  expect(response.body.orderId).toBe(order.id);
  expect(response.body.customerId).toBe(customer.id);
});
```

Ví dụ minh họa: customer và order được tạo trong cùng test, nên test không cần một test đăng ký hoặc tạo đơn chạy trước.

### 4.3. Không dùng trạng thái hiện tại của môi trường làm precondition ngầm

Các giả định như “database đang rỗng”, “cache đã được xóa”, “queue chưa có message” hoặc “tài khoản sandbox chưa bị khóa” cần được kiểm soát rõ. Nếu test yêu cầu môi trường sạch, phải có cơ chế tạo môi trường riêng hoặc reset có xác nhận; không dựa vào việc ai đó vừa chạy cleanup thủ công.

## 5. Fixture, factory và builder

Fixture là dữ liệu hoặc tài nguyên được chuẩn bị để test sử dụng. Factory và builder giúp tạo fixture có cấu trúc và giảm lặp code.

### 5.1. Fixture tốt

- Có tên thể hiện trạng thái hoặc mục đích.
- Tạo dữ liệu tối thiểu cần thiết.
- Trả về ID/handle để test tham chiếu chính xác.
- Không âm thầm dùng dữ liệu của test khác.
- Có vòng đời rõ: function, test, class, worker hoặc suite.
- Cleanup đúng phạm vi sở hữu.

### 5.2. Factory và builder

Ví dụ:

```javascript
const customer = await customerFactory.create({
  status: "ACTIVE",
  role: "CUSTOMER"
});

const order = await orderFactory.create({
  customerId: customer.id,
  items: [{ sku: "SKU-TEST-01", quantity: 2 }]
});
```

Factory nên tạo dữ liệu hợp lệ theo mặc định và cho phép override những thuộc tính liên quan đến test. Tránh factory tự tạo quá nhiều dữ liệu phụ hoặc gọi dịch vụ ngoài mà test không biết.

### 5.3. Fixture dùng chung

Fixture ở scope rộng như session hoặc worker có thể tiết kiệm thời gian, nhưng nếu mutable thì cần cân nhắc:

- Có test nào sửa fixture không?
- Test khác có đọc trạng thái sau khi sửa không?
- Có reset hoàn toàn giữa các test không?
- Chạy song song có thể dùng chung instance không?

Fixture read-only có thể chia sẻ. Fixture mutable nên tạo riêng theo test hoặc cung cấp API reset rõ ràng.

### 5.4. Tránh fixture quá thông minh

Một fixture ẩn nhiều hành động như tạo user, tạo order, thu tiền, gửi event và làm nóng cache khiến test khó biết precondition thực tế. Hãy làm rõ những hành động ảnh hưởng tới expected result. Fixture có thể gói chi tiết kỹ thuật, nhưng không nên che giấu các quy tắc nghiệp vụ quan trọng.

## 6. Dữ liệu test riêng và namespace

Dữ liệu test cần có định danh đủ riêng để các lượt chạy không đè lên nhau.

### 6.1. Tạo ID duy nhất

Có thể dùng:

- Test run ID.
- Worker/process ID.
- Test case ID.
- Suffix duy nhất do framework cung cấp.

Ví dụ key logic:

```text
testRun-2026-12-10/worker-03/USER-LOGIN-04/customer
```

Đây là định danh minh họa; không cần nhúng thông tin cá nhân hoặc bí mật vào ID. Mục tiêu là tách dữ liệu giữa test run và worker.

### 6.2. Không dùng email hoặc business key cố định nếu có thể xung đột

Email `test@example.com` hoặc mã đơn `ORD-001` thường gây lỗi uniqueness khi chạy lặp hoặc song song. Hãy sinh giá trị riêng cho test, đồng thời giữ cấu trúc hợp lệ để kiểm tra validation.

Nếu test đang kiểm tra duplicate email, cần tạo một email riêng cho test rồi gửi lại chính email đó trong cùng test. Không cần dùng một email cố định chung cho toàn suite.

### 6.3. Dữ liệu tối thiểu và dữ liệu mục tiêu

Tạo đúng các bản ghi cần thiết để kiểm tra. Dữ liệu quá rộng có thể làm test phụ thuộc vào thứ tự, sort mặc định hoặc dữ liệu còn sót. Với test list/search, tạo một tập nhỏ có phân biệt rõ và truy vấn theo namespace của test.

### 6.4. Seed data

Seed data dùng chung chỉ an toàn nếu được quản lý như dữ liệu bất biến, có version và được khởi tạo trước khi suite chạy. Nếu test thay đổi seed record, cần copy hoặc tạo bản riêng. Không để một test sửa dữ liệu seed rồi kỳ vọng test sau vẫn thấy trạng thái ban đầu.

## 7. Setup và teardown có trách nhiệm

Setup chuẩn bị điều kiện trước test; teardown giải phóng tài nguyên sau test. Cả hai phải an toàn khi có lỗi.

### 7.1. Setup

Setup nên:

- Tạo đúng fixture cần thiết.
- Xác nhận dữ liệu đã sẵn sàng trước khi test dùng.
- Lưu handle/ID để cleanup.
- Không dựa vào test trước.
- Dừng sớm nếu setup không hoàn tất, thay vì tiếp tục với trạng thái nửa vời.

### 7.2. Teardown

Teardown nên:

- Chỉ xóa hoặc reset tài nguyên do test sở hữu.
- Chạy dù assertion fail hoặc exception xảy ra.
- Đóng connection, file, browser context và server phụ trợ.
- Dừng worker hoặc consumer do test khởi động.
- Giải phóng lock/semaphore và khôi phục environment/config.
- Báo lỗi cleanup mà không làm mất lỗi chính.

### 7.3. Cleanup trong `finally`

```javascript
const resources = [];

try {
  const customer = await fixtures.createCustomer();
  resources.push(() => fixtures.deleteCustomer(customer.id));

  const order = await fixtures.createOrder({ customerId: customer.id });
  resources.push(() => fixtures.deleteOrder(order.id));

  await exerciseOrderFlow(order.id);
} finally {
  for (const cleanup of resources.reverse()) {
    await cleanup();
  }
}
```

Đăng ký cleanup ngay sau khi tạo từng tài nguyên để nếu bước tạo tiếp theo thất bại, tài nguyên đã tạo trước đó vẫn được dọn. Ví dụ minh họa cần bổ sung cách tổng hợp lỗi cleanup theo framework đang dùng.

### 7.4. Cleanup không được xóa tài nguyên của test khác

Tránh lệnh cleanup kiểu “xóa mọi user có email bắt đầu bằng test” nếu nhiều worker cùng dùng namespace đó. Mỗi test nên xóa theo ID hoặc namespace riêng của nó. Nếu buộc phải reset toàn bộ môi trường, thực hiện ở cấp môi trường sau khi chắc chắn không có test khác đang chạy.

## 8. Cô lập database

Database là nguồn phụ thuộc thứ tự phổ biến nhất vì nhiều test có thể đọc và ghi cùng bảng.

### 8.1. Các chiến lược

| Chiến lược | Cách hoạt động | Lưu ý |
|---|---|---|
| Transaction per test | Mỗi test chạy trong transaction và rollback sau test | Không bao phủ được mọi thao tác qua connection khác hoặc commit thực |
| Schema/database per test | Mỗi test hoặc worker có vùng dữ liệu riêng | Tốn tài nguyên; cần quản lý tạo và xóa |
| Namespace/tenant per test | Mỗi test dùng tenant hoặc partition riêng | Mọi query và cleanup phải giữ đúng scope |
| Unique records | Dữ liệu có ID riêng trong database chung | Cần cleanup và truy vấn chính xác |
| Ephemeral database/container | Tạo DB riêng cho suite hoặc nhóm test | Cung cấp isolation tốt nhưng khởi động tốn thời gian |

Không có một chiến lược phù hợp cho mọi loại test. Chọn theo mục tiêu: unit test có thể dùng repository fake; integration test cần database thật; test transaction phải xác minh commit/rollback thật thì không nên dựa hoàn toàn vào transaction rollback do framework bọc ngoài.

### 8.2. Giới hạn của transaction rollback per test

Transaction rollback per test tiện cho việc dọn dữ liệu, nhưng có thể gây hiểu lầm:

- Một worker bất đồng bộ dùng connection riêng có thể không nhìn thấy transaction chưa commit.
- Message consumer có thể chạy ngoài transaction test.
- Code production có thể tự commit hoặc mở transaction độc lập.
- Test không chứng minh durability sau commit.
- Một số thao tác DDL hoặc external side effect không rollback cùng transaction.

Với test cần xác minh hành vi commit hoặc transaction boundary, dùng cách cô lập phù hợp và đọc lại từ connection độc lập.

### 8.3. Kiểm tra trạng thái ban đầu

Không giả định bảng rỗng. Tạo bản ghi riêng, query theo ID và xác minh trạng thái trước khi Act. Nếu precondition không đạt, test cần fail ở bước setup với thông báo rõ thay vì tiếp tục và fail ở assertion không liên quan.

### 8.4. Cleanup dữ liệu có quan hệ

Xóa theo thứ tự phụ thuộc khóa ngoại hoặc dùng cơ chế cascade được xác nhận. Nếu cleanup thất bại, ghi rõ ID còn sót để có thể điều tra. Không che cleanup failure vì nó có thể làm nhiễm test run tiếp theo.

## 9. Cô lập file, cache và trạng thái tiến trình

### 9.1. File system

- Tạo thư mục tạm riêng cho từng test.
- Không dùng tên file cố định trong thư mục chung.
- Đóng file handle trước cleanup.
- Kiểm tra test không đọc nhầm output cũ.
- Dọn thư mục ngay cả khi test fail.

### 9.2. Cache

- Dùng cache key riêng hoặc namespace riêng.
- Reset đúng key thay vì xóa cache toàn cục khi test khác đang chạy.
- Kiểm tra cache hit/miss có chủ đích.
- Kiểm soát TTL và clock nếu test thời gian.
- Không giả định cache đã warm bởi test trước.

### 9.3. Biến global, singleton và static state

Các biến static, singleton mutable, registry toàn cục hoặc module-level cache có thể tồn tại giữa nhiều test trong cùng process. Cần:

- Tạo instance mới nếu có thể.
- Cung cấp reset API cho test.
- Khôi phục giá trị ban đầu sau mỗi test.
- Không để test thay đổi cấu hình toàn cục mà không restore.
- Chạy test theo thứ tự đảo để phát hiện rò rỉ state.

### 9.4. Environment variables và cấu hình

Nếu test thay `TZ`, locale, endpoint hoặc feature flag, phải khôi phục sau test. Tránh nhiều test song song cùng thay environment variable của một process. Nếu cần cấu hình khác nhau, chạy trong process riêng hoặc inject config vào instance.

## 10. Cô lập queue, event và background worker

Message queue tạo ra trạng thái tồn tại sau khi test kết thúc nếu message chưa được consume hoặc ack.

### 10.1. Dùng correlation ID và queue riêng

- Mỗi test có correlation ID riêng.
- Consumer chỉ lấy message thuộc test hoặc namespace được chỉ định.
- Dùng topic/subscription riêng khi cần cô lập mạnh.
- Không đọc “message tiếp theo bất kỳ” từ queue chung rồi giả định đó là message của test.

### 10.2. Chờ điều kiện, không chờ một khoảng cố định

Khi test cần đợi event được xử lý, poll theo correlation ID hoặc chờ signal có deadline. Không dùng sleep cố định rồi đọc message đầu tiên trong queue.

### 10.3. Cleanup consumer

- Dừng consumer do test tạo.
- Chờ worker kết thúc hoặc hủy theo cơ chế an toàn.
- Ack/nack message đúng semantics.
- Không xóa message thuộc test khác.
- Ghi lại event ID chưa xử lý nếu cleanup không thể hoàn tất.

### 10.4. Eventual consistency và test độc lập

Test có thể cần chờ projection hội tụ, nhưng việc chờ phải gắn với resource ID/version của chính test. Không dựa vào việc test trước đã phát event hoặc worker đã làm nóng projection.

## 11. Cô lập browser và session

UI test có thể phụ thuộc cookie, local storage, tab hoặc trạng thái đăng nhập từ test trước.

Nên:

- Tạo browser context/profile riêng cho test hoặc worker.
- Khởi tạo session theo đúng precondition.
- Không dùng chung tài khoản mutable giữa test song song nếu thao tác có thể thay đổi profile hoặc quyền.
- Xóa cookie/local storage khi test yêu cầu trạng thái chưa đăng nhập.
- Đóng tab/context và giải phóng browser resource trong teardown.
- Tránh dùng cùng một download path hoặc file name.

Nếu việc đăng nhập tốn thời gian và dùng storage state đã xác minh, có thể tái sử dụng trạng thái read-only cho test không thay đổi session. Khi test thay đổi mật khẩu, role hoặc token, cần session riêng.

## 12. Chạy test song song an toàn

Parallel execution giúp giảm thời gian suite nhưng làm lộ các shared state và resource conflict.

### 12.1. Điều kiện để chạy song song

- Test có dữ liệu riêng hoặc namespace riêng.
- Setup/teardown không tác động tài nguyên của test khác.
- Không dùng chung mutable fixture.
- Không dựa vào thứ tự thực thi.
- Port, file path, queue và account được phân bổ riêng.
- Hệ thống dưới test hỗ trợ mức concurrency được cấu hình.
- Test có timeout và cleanup đáng tin cậy.

### 12.2. Worker-scoped resource

Một số tài nguyên đắt có thể được tạo một lần cho mỗi worker, ví dụ browser hoặc database schema. Khi đó, mỗi test trong worker vẫn cần dữ liệu riêng. Worker scope không có nghĩa mọi test trong worker được phép sửa cùng một record.

### 12.3. Khi nào cần khóa tài nguyên test?

Nếu một tài khoản sandbox hoặc thiết bị phần cứng không thể tạo bản riêng, có thể dùng resource lock để tuần tự hóa những test cần tài nguyên đó. Lock phải có timeout và cleanup. Chỉ khóa phạm vi tối thiểu; không biến toàn bộ suite thành tuần tự nếu chỉ một vài test cần tài nguyên dùng chung.

### 12.4. Tránh dùng thứ tự để né tranh chấp

Chạy một nhóm test theo thứ tự cố định có thể che giấu race condition. Nếu tài nguyên thực sự chỉ cho một client dùng tại một thời điểm, mô hình hóa giới hạn đó bằng lock hoặc môi trường riêng và ghi rõ lý do.

## 13. Kiểm soát thời gian, timezone và random

Test có thể phụ thuộc ngày hiện tại, giờ hệ thống, thứ tự ngẫu nhiên hoặc dữ liệu sinh tự động.

### 13.1. Clock injection

Thay vì gọi trực tiếp system clock trong logic nghiệp vụ, inject một `Clock` để test có thể kiểm soát thời điểm.

```javascript
class FixedClock {
  constructor(instant) {
    this.instant = new Date(instant);
  }

  now() {
    return new Date(this.instant);
  }
}

test("expires a reservation at the deadline", async () => {
  const clock = new FixedClock("2026-12-10T10:00:00Z");
  const service = new ReservationService(repository, clock);
  // Arrange deadline relative to the fixed instant, then assert explicitly.
});
```

Test không còn phụ thuộc ngày chạy. Với test kiểm tra elapsed time hoặc scheduler thật, cần phân biệt fake clock với monotonic clock và thời gian thực.

### 13.2. Timezone và locale

- Ghi timezone rõ trong test data.
- Không giả định máy chạy test dùng UTC hoặc một locale cụ thể.
- Kiểm tra biên ngày, giờ mùa hè nếu phạm vi hỗ trợ.
- Restore cấu hình timezone sau test.
- Dùng timestamp có offset hoặc UTC khi phù hợp.

### 13.3. Random seed

Random data hữu ích để khám phá nhiều đầu vào nhưng cần khả năng tái lập:

- Ghi seed cho mỗi test run.
- Khi fail, in seed và input đã sinh.
- Có thể chạy lại với cùng seed.
- Không dùng random để tạo điều kiện quan trọng mà không kiểm soát miền.
- Nếu mục tiêu là property-based exploration, lưu counterexample để tái lập.

### 13.4. Shuffle test order

Chạy suite với thứ tự ngẫu nhiên có seed giúp phát hiện test phụ thuộc thứ tự. Khi fail, lưu seed để tái lập. Shuffle là công cụ phát hiện, không phải giải pháp thay thế cho fixture isolation.

## 14. Test phụ thuộc ngoài và sandbox

External service có thể giữ trạng thái giữa các test: payment sandbox, email account, cloud bucket, SaaS workspace hoặc rate limit.

Chiến lược:

- Dùng sandbox/test account riêng nếu nhà cung cấp hỗ trợ.
- Tạo resource với ID duy nhất và cleanup đúng scope.
- Mock/stub ở unit test khi mục tiêu không phải tích hợp thật.
- Dùng contract/integration test có phạm vi rõ cho kết nối thật.
- Ghi nhận request ID, provider reference và trạng thái cuối.
- Không giả định thao tác xóa ở phía client đã xóa hoàn toàn dữ liệu provider.
- Giới hạn concurrency theo quota và chính sách nhà cung cấp.

Nếu test dùng một tài khoản payment chung, một test có thể thay đổi balance hoặc trạng thái verification làm test khác fail. Hãy cô lập account hoặc điều phối resource dùng chung một cách tường minh.

## 15. Test độc lập và workflow nhiều bước

Một workflow nhiều bước có thể được kiểm tra trong một test case hoặc một scenario có trạng thái rõ ràng.

### 15.1. Giữ các bước phụ thuộc trong cùng scenario

Ví dụ:

```text
Arrange: tạo customer và cart riêng
Act 1: submit cart
Assert 1: order ở trạng thái PENDING
Act 2: xác nhận payment bằng payment stub
Assert 2: order ở trạng thái PAID
Act 3: cancel order theo chính sách
Assert 3: trạng thái và hoàn tiền đúng
Cleanup: xóa dữ liệu do scenario tạo
```

Các bước có phụ thuộc nghiệp vụ thật, nhưng toàn bộ scenario tự chuẩn bị và quản lý vòng đời. Không tách thành ba test riêng nếu test sau cần kết quả do test trước tạo ra.

### 15.2. Khi cần chia nhỏ test

Nếu workflow dài và cần kiểm tra nhiều component, có thể chia thành unit/integration test riêng với fixture riêng cho từng test. Mỗi test tạo trạng thái đầu vào trực tiếp, không cần chạy toàn bộ workflow để có dữ liệu.

### 15.3. Shared test context

Một framework có thể cung cấp context dùng chung trong một scenario. Điều đó phù hợp khi các bước là một test duy nhất. Không nên biến context thành biến global cho toàn suite hoặc để scenario khác tái sử dụng trạng thái mutable.

## 16. Kiểm chứng tính độc lập của test suite

Tính độc lập nên được kiểm tra có chủ đích, không chỉ giả định từ cấu trúc code.

### 16.1. Chạy từng test riêng

Chọn test quan trọng và chạy riêng với môi trường sạch. Nếu fail vì thiếu dữ liệu do test khác tạo, test chưa độc lập.

### 16.2. Chạy đảo thứ tự

Chạy suite với nhiều seed shuffle. Khi fail, lưu seed và thứ tự test để tái lập.

### 16.3. Chạy song song

Chạy test theo mức parallel phù hợp. Lỗi uniqueness, file collision, shared account hoặc cache contamination thường xuất hiện ở bước này.

### 16.4. Lặp lại test nhạy cảm

Chạy lặp một test với cùng dữ liệu và cấu hình. Nếu kết quả khác nhau, kiểm tra race, clock, random, background worker và cleanup. Không chỉ tăng số lần retry để làm pass.

### 16.5. Chạy sau một test cố tình làm bẩn trạng thái

Có thể viết test harness kiểm tra teardown: test A tạo dữ liệu rồi cố ý kết thúc sớm; test B chạy sau và xác minh không bị ảnh hưởng. Cách này hữu ích cho resource lifecycle, nhưng cần giới hạn trong một scenario test harness rõ ràng, không biến test nghiệp vụ thường thành chuỗi phụ thuộc.

## 17. Phân tích và xử lý flaky test

Flaky test là test có kết quả không ổn định trong cùng điều kiện được cho là tương đương. Phụ thuộc thứ tự là một nguyên nhân, nhưng không phải nguyên nhân duy nhất.

### 17.1. Phân loại nguyên nhân

- Shared data hoặc cleanup không đầy đủ.
- Race condition và lịch thực thi không xác định.
- Dependency ngoài hoặc mạng không ổn định.
- Clock/timezone hoặc deadline quá chặt.
- Random input không được lưu seed.
- Queue/eventual consistency chưa được chờ theo điều kiện.
- Test dùng chung browser/session/process state.
- Resource pool hoặc quota bị cạn.
- Assertion dựa trên thứ tự không được hợp đồng bảo đảm.

### 17.2. Quy trình điều tra

1. Lưu test ID, run ID, worker ID và seed.
2. Chạy test riêng với cùng cấu hình.
3. Chạy suite theo thứ tự mặc định và shuffle.
4. Chạy parallel để xác định tranh chấp.
5. Thu thập dữ liệu và trạng thái trước/sau.
6. Tìm test hoặc worker đã tạo/sửa resource liên quan.
7. Sửa ownership, fixture hoặc synchronization tại nguyên nhân gốc.
8. Chạy lại các chế độ từng làm lộ lỗi.

### 17.3. Không dùng retry để che flaky test

Retry có thể giúp giảm tác động của lỗi hạ tầng tạm thời nếu được thiết kế và báo cáo rõ. Nhưng nếu test nghiệp vụ fail ngẫu nhiên rồi được chạy lại đến khi pass, kết quả suite có thể che giấu race hoặc shared state. Báo riêng số lần retry và tỷ lệ flaky; không tính lần pass sau retry như thể lần đầu luôn ổn định.

## 18. Ma trận kiểm tra độc lập

| ID | Cách chạy | Điều muốn phát hiện | Expected result |
|---|---|---|---|
| ISO-01 | Chạy test riêng | Thiếu precondition do test khác tạo | Test tự chuẩn bị dữ liệu và pass |
| ISO-02 | Chạy sau test bất kỳ | Phụ thuộc trạng thái còn sót | Kết quả không đổi |
| ISO-03 | Shuffle order với seed | Phụ thuộc thứ tự | Suite vẫn pass hoặc lỗi được tái lập để sửa |
| ISO-04 | Chạy parallel | Collision dữ liệu/resource | Không ghi đè hoặc xóa dữ liệu test khác |
| ISO-05 | Lặp lại cùng seed | Random/time/race | Kết quả có thể tái lập |
| ISO-06 | Setup thất bại giữa chừng | Rò rỉ tài nguyên đã tạo | Cleanup phần đã tạo và báo lỗi setup |
| ISO-07 | Assertion fail | Teardown không chạy | Tài nguyên vẫn được giải phóng |
| ISO-08 | Cleanup thất bại | Lỗi cleanup bị che | Lỗi được báo và resource còn sót được nhận diện |
| ISO-09 | Background event đến muộn | Queue contamination | Test chỉ nhận event thuộc resource/correlation của nó |
| ISO-10 | Test đổi clock/config | Global state không restore | Test sau thấy cấu hình ban đầu |

## 19. Mẫu test case độc lập

```markdown
## Test ID: ISO-ORDER-01

- Requirement/Rule ID:
- Component/API:
- Test owner:
- Isolation scope:
- Parallel-safe: yes/no and reason

### Preconditions and fixture ownership
- Data created by this test:
- Shared immutable fixture:
- External resources:
- Initial state:

### Arrange
- Create unique test namespace/IDs:
- Seed required records:
- Configure clock/random/environment:
- Verify preconditions:

### Act
- Operation under test:
- Request/correlation ID:

### Assert
- Expected result:
- Business invariants:
- No dependency on other test output:

### Cleanup
- Resources owned by this test:
- Cleanup order:
- Cleanup behavior if setup/assertion fails:
- Evidence for leftover resources:

### Reproducibility
- Test run/worker ID:
- Random seed:
- Execution order/parallel mode:
- Environment/version:
```

## 20. Những sai lầm thường gặp

**Dùng test trước để tạo dữ liệu cho test sau.** Điều này khóa thứ tự và khiến test sau không chạy riêng được. Tạo fixture trong từng test hoặc gộp các bước phụ thuộc thành một scenario.

**Dùng ID cố định.** Chạy lặp hoặc song song có thể xung đột uniqueness. Sinh ID theo test/run namespace.

**Dùng database rỗng làm giả định.** Môi trường có thể còn dữ liệu từ lần chạy trước. Tạo record riêng và query theo ID; nếu cần môi trường rỗng, reset có kiểm soát.

**Cleanup quá rộng.** Xóa tất cả dữ liệu test có thể xóa tài nguyên của worker khác. Cleanup theo ownership/ID.

**Chỉ cleanup khi test pass.** Assertion fail có thể để lại dữ liệu và làm nhiễm suite. Dùng teardown/finally và đăng ký cleanup ngay sau khi tạo resource.

**Dùng transaction rollback cho mọi loại test.** Cơ chế này có thể che commit thật và không bao phủ connection/worker khác. Chọn isolation theo mục tiêu test.

**Dùng chung mutable singleton hoặc browser session.** Trạng thái từ test trước ảnh hưởng test sau. Tạo instance/context riêng hoặc reset có xác minh.

**Dùng sleep để chờ trạng thái.** Thời gian chờ không chứng minh điều kiện đã đạt. Poll theo điều kiện với deadline hoặc dùng signal đáng tin cậy.

**Chạy tuần tự để che race.** Suite pass tuần tự không chứng minh an toàn khi parallel. Kiểm tra concurrency ở mức được hỗ trợ.

**Retry đến khi pass.** Retry có thể che flaky test và tạo báo cáo sai. Điều tra nguyên nhân, lưu số lần retry và phân biệt lỗi tạm thời.

**Không ghi seed hoặc thứ tự chạy.** Lỗi ngẫu nhiên không thể tái lập. Lưu seed, test order, worker và dữ liệu đầu vào.

## 21. Checklist review tính độc lập của test

- Test có thể chạy riêng mà không cần test khác tạo dữ liệu không?
- Precondition có được tạo hoặc xác minh trong chính test không?
- Dữ liệu mutable có namespace/ID riêng không?
- Test có phụ thuộc dữ liệu còn sót từ lần chạy trước không?
- Fixture shared có thực sự bất biến không?
- Setup có dừng rõ khi thất bại giữa chừng không?
- Cleanup có được đăng ký ngay sau khi tạo tài nguyên không?
- Teardown có chạy khi assertion hoặc action fail không?
- Cleanup chỉ xóa tài nguyên do test sở hữu không?
- Database transaction có phù hợp với mục tiêu kiểm thử không?
- File, cache, queue, browser và external account có được cô lập không?
- Clock, timezone, environment và random seed có được kiểm soát/restore không?
- Test có chạy song song mà không collision không?
- Barrier, latch và polling có deadline không?
- Có kiểm tra shuffled order và repeated execution không?
- Flaky retry có được báo riêng và điều tra không?
- Evidence có run ID, worker ID, resource ID và seed không?

## 22. Tự kiểm tra kiến thức

1. Vì sao một test pass khi chạy riêng nhưng fail trong suite có thể đang phụ thuộc thứ tự?
2. Shared immutable state khác shared mutable state như thế nào?
3. Khi nào nên gộp nhiều bước thành một workflow test thay vì tách thành các test phụ thuộc nhau?
4. Vì sao transaction rollback per test không phù hợp cho mọi integration test?
5. Cleanup nên được đăng ký vào thời điểm nào để tránh rò rỉ khi setup thất bại?
6. Làm thế nào cô lập test dùng chung database nhưng vẫn chạy song song?
7. Vì sao retry đến khi pass không phải cách sửa flaky test?
8. Cần lưu thông tin gì để tái lập một lỗi do shuffle/random?

**Gợi ý trả lời:**

1. Có thể một test trước đã tạo hoặc thay đổi dữ liệu mà test hiện tại ngầm sử dụng; chạy riêng không có trạng thái đó nên kết quả khác.
2. Immutable state không bị thay đổi và có thể chia sẻ nếu thật sự read-only; mutable state có thể bị test khác sửa và gây nhiễm.
3. Khi các bước phụ thuộc cùng một workflow nghiệp vụ và mục tiêu test là kiểm tra toàn bộ luồng; scenario tự chuẩn bị và cleanup toàn bộ dữ liệu.
4. Worker/connection ngoài transaction không thấy dữ liệu chưa commit; code có thể tự commit hoặc mở transaction riêng; rollback ngoài có thể che durability và transaction behavior cần kiểm tra.
5. Ngay sau khi tạo từng resource, để nếu bước tiếp theo thất bại thì tài nguyên đã tạo vẫn được dọn.
6. Dùng ID/namespace riêng, fixture riêng, query/cleanup theo ownership và tránh shared mutable records; chỉ khóa resource không thể nhân bản.
7. Retry có thể che race/shared state và làm báo cáo pass giả; cần tìm nguyên nhân gốc và ghi nhận retry riêng.
8. Random seed, test order, test/run ID, worker ID, environment, resource IDs và trạng thái trước/sau.

## 23. Ghi nhớ khi tránh phụ thuộc thứ tự hoặc trạng thái

- Mỗi test phải tự chuẩn bị precondition và quản lý dữ liệu/tài nguyên của chính nó.
- Phụ thuộc workflow có chủ đích nên nằm trong cùng scenario có vòng đời rõ ràng.
- Tách shared immutable fixture khỏi shared mutable state.
- Dùng ID và namespace riêng; không giả định database, cache hoặc queue đang rỗng.
- Setup/teardown phải an toàn khi lỗi xảy ra giữa chừng và cleanup chỉ tác động resource do test sở hữu.
- Chọn chiến lược database isolation theo mục tiêu; transaction rollback không thay thế mọi integration test.
- Cô lập file, cache, queue, browser, account, clock, config và random.
- Chạy song song khi tài nguyên được cô lập; khóa có chủ đích nếu resource không thể nhân bản.
- Dùng shuffle, repeat và parallel execution để phát hiện phụ thuộc ẩn.
- Không dùng retry hoặc thứ tự cố định để che flaky test.
- Lưu seed, run ID, worker ID, resource ID và bằng chứng trạng thái để tái lập lỗi.
# Tránh test phụ thuộc thứ tự hoặc trạng thái của test khác

Trong **VALIDATION_TESTING_TEST_DESIGN**, mỗi test case cần tạo được điều kiện ban đầu của chính nó, thực hiện một hành động có mục tiêu và xác minh kết quả độc lập. Một test đáng tin cậy phải cho cùng kết quả khi chạy riêng, chạy trong toàn bộ suite, chạy trước hoặc sau test khác và chạy trên worker song song trong phạm vi môi trường đã xác định.

Test phụ thuộc thứ tự (order-dependent test) xảy ra khi kết quả của một test thay đổi tùy test nào đã chạy trước. Test phụ thuộc trạng thái (state-dependent test) xảy ra khi test dựa vào dữ liệu, cấu hình hoặc trạng thái do một test khác tạo ra hoặc để lại. Hai dạng này thường xuất hiện cùng nhau: test A tạo một tài khoản hoặc thay đổi cấu hình; test B giả định tài khoản hoặc cấu hình đó đã tồn tại.

Các test như vậy làm cho suite khó tái lập. Chúng có thể pass khi chạy riêng nhưng fail trong CI, chỉ fail ở một shard, hoặc thay đổi kết quả sau khi thêm một test mới. Cách xử lý bắt đầu từ việc làm rõ tiền điều kiện, quyền sở hữu fixture, nguồn trạng thái dùng chung và vòng đời cleanup; sau đó xác minh bằng chạy riêng, đảo thứ tự và chạy song song.

Sau bài học, người học có thể:

- Nhận diện test phụ thuộc thứ tự, dữ liệu hoặc trạng thái toàn cục.
- Phân biệt dependency nghiệp vụ có chủ đích với phụ thuộc ngầm giữa test case.
- Tạo trạng thái ban đầu trong từng test bằng fixture hoặc factory.
- Quản lý database, cache, session, clock, queue và file theo phạm vi test.
- Tránh ID cố định, dữ liệu mutable dùng chung và assertion dựa vào thứ tự.
- Thiết kế setup/teardown an toàn khi test pass, fail hoặc timeout.
- Chẩn đoán test chỉ fail trong suite hoặc khi chạy song song.
- Dùng random order, repeat và parallel execution để phát hiện nhiễm chéo.
- Chuyển test phụ thuộc thành test độc lập hoặc một scenario tích hợp có mục tiêu rõ.
- Duy trì truy vết từ requirement tới fixture, hành động, expected result và bằng chứng.

## 1. Thế nào là test phụ thuộc thứ tự hoặc trạng thái?

Một test độc lập không cần test khác chuẩn bị dữ liệu hoặc khôi phục trạng thái trước khi nó chạy. Test có thể dùng chung hạ tầng, nhưng phải kiểm soát phạm vi dữ liệu và trạng thái mà nó đọc hoặc thay đổi.

### Phụ thuộc thứ tự

Test B chỉ pass nếu test A chạy trước:

~~~text
Test A:
    create customer "customer-100"

Test B:
    order = findCustomer("customer-100")
    assert order exists
~~~

Test B không tự tạo customer cần thiết. Khi chạy riêng, nó fail; khi suite chạy A trước B, nó pass.

### Phụ thuộc trạng thái

Test có thể tự tạo dữ liệu nhưng vẫn phụ thuộc trạng thái để lại:

~~~text
Test A:
    set featureFlag "newCheckout" = true

Test B:
    result = checkout()
    assert result uses new checkout flow
~~~

Nếu Test B không khai báo hoặc thiết lập feature flag, kết quả của nó phụ thuộc cấu hình toàn cục. Đây là phụ thuộc trạng thái dù Test B có thể chạy riêng trên máy của một người đang bật flag.

### Những dấu hiệu dễ nhận biết

- Test pass riêng nhưng fail trong suite.
- Test chỉ pass khi chạy theo thứ tự mặc định.
- Chạy suite lần thứ hai cho kết quả khác lần đầu.
- Một test fail sau khi thêm test không liên quan.
- Test trên một worker pass nhưng trên worker khác fail.
- Test cần dữ liệu do một test khác tạo.
- Test thay đổi cấu hình, clock hoặc cache mà không reset.
- Kết quả phụ thuộc ID tự tăng, thời điểm chạy hoặc random seed không được kiểm soát.

### Không phải mọi chuỗi hành động đều là phụ thuộc test

Một scenario tích hợp có thể cố ý kiểm tra nhiều bước: tạo đơn, thanh toán, giao hàng. Đây là một test case có chuỗi hành vi nghiệp vụ rõ ràng. Vấn đề xuất hiện khi một test case khác phải chạy trước để tạo tiền điều kiện mà test hiện tại không khai báo.

## 2. Vì sao test độc lập quan trọng?

Test độc lập giúp kết quả có thể giải thích. Khi một test fail, người phát triển có thể tái hiện bằng cách chạy chính test đó với dữ liệu và cấu hình đã mô tả.

### Tính xác định

Cùng đầu vào và cùng môi trường được kiểm soát phải tạo cùng kết quả, ngoại trừ các biến thiên được đặc tả rõ. Nếu kết quả phụ thuộc thứ tự suite, test không phản ánh chính xác hành vi của sản phẩm.

### Khả năng tái lập

Một test cần có thể chạy lại sau khi fail. Nếu trạng thái phụ thuộc test trước, việc chạy lại riêng có thể không tái hiện lỗi.

### Chạy song song

CI thường chia test thành nhiều worker. Test dùng chung dữ liệu mutable hoặc cleanup toàn cục có thể ghi đè hoặc xóa dữ liệu của worker khác.

### Khả năng bảo trì

Khi test độc lập, có thể:

- Chạy một test để điều tra.
- Di chuyển test giữa suite hoặc shard.
- Thay đổi thứ tự chạy.
- Thêm test mới mà không làm thay đổi tiền điều kiện test cũ.
- Chạy lại một phần suite sau khi sửa lỗi.

### Tín hiệu chất lượng

Suite có nhiều test phụ thuộc thường tạo false negative (fail không do lỗi sản phẩm) và có thể che giấu false positive (pass nhờ trạng thái tình cờ). Điều đó làm giảm độ tin cậy của mọi kết quả CI.

## 3. Phân biệt dependency nghiệp vụ và dependency giữa test

Không nên xóa mọi quan hệ giữa các thao tác. Một hệ thống có quan hệ nghiệp vụ thật, nhưng mỗi test vẫn phải tự chuẩn bị dữ liệu cần thiết.

| Tình huống | Có hợp lệ không? | Cách thiết kế |
|---|---|---|
| Test tạo đơn rồi thanh toán đơn trong cùng scenario | Có | Một workflow có mục tiêu rõ |
| Test B dùng đơn do Test A tạo | Không nên | Test B tự tạo đơn trong Arrange |
| Test kiểm tra hai transaction cạnh tranh cùng tài khoản | Có | Chia sẻ fixture trong phạm vi test đó |
| Test dựa vào feature flag do test trước bật | Không | Thiết lập flag rõ trong Arrange và khôi phục |
| Test đọc dữ liệu seed bất biến của môi trường | Có điều kiện | Khai báo seed/version và không sửa dữ liệu |
| Test dùng chung một tài khoản rồi thay đổi password | Rủi ro cao | Tạo tài khoản riêng hoặc reset có kiểm soát |

### Dependency được khai báo

Nếu một test thật sự cần trạng thái do workflow trước tạo, hãy đặt toàn bộ workflow vào cùng scenario hoặc dùng fixture được quản lý rõ ràng. Không dựa vào việc một test khác tình cờ chạy trước.

### Dữ liệu seed dùng chung

Seed bất biến có thể được chia sẻ để tiết kiệm thời gian nếu:

- Nội dung được version hóa.
- Test không sửa seed.
- Mọi test biết seed là tiền điều kiện.
- Mỗi test tạo bản sao hoặc dữ liệu con riêng khi cần thay đổi.

Nếu seed có thể bị sửa, nó không còn là nguồn dữ liệu dùng chung an toàn.

## 4. Xác định nguồn trạng thái có thể gây phụ thuộc

Trước khi sửa test, lập bản đồ trạng thái mà test có thể đọc hoặc thay đổi.

### Database

- Bản ghi được tạo bởi test khác.
- Trường trạng thái được cập nhật nhưng không reset.
- Sequence hoặc auto-increment.
- Transaction commit ngoài transaction bao test.
- Bản ghi dùng chung bị xóa bởi teardown.
- Unique constraint gây xung đột khi chạy lặp.

### Cache và persistence context

- Cache key dùng chung.
- ORM identity map giữ object cũ.
- Second-level cache chưa invalidated.
- Session hoặc security context còn principal trước.
- Read model hoặc replica chưa hội tụ.

### Trạng thái tiến trình

- Static field hoặc singleton mutable.
- Global registry.
- Biến môi trường bị thay đổi.
- Feature flag.
- Locale, timezone hoặc default encoding.
- System property.
- Thread-local state.

### Thời gian và random

- Clock giả lập không reset.
- Test phụ thuộc ngày hiện tại hoặc timezone máy.
- Random seed dùng chung hoặc thay đổi thứ tự gọi.
- ID được sinh dựa trên timestamp có thể trùng.

### Tài nguyên bất đồng bộ và bên ngoài

- Queue còn message cũ.
- Consumer xử lý sau khi test kết thúc.
- Job scheduler còn lịch chạy.
- File hoặc object dùng chung tên.
- Webhook đến muộn.
- Sandbox account giữ trạng thái giữa các test.

### Bảng kiểm kê trạng thái

| Nguồn trạng thái | Câu hỏi cần đặt | Biện pháp thường dùng |
|---|---|---|
| Database | Ai tạo và ai xóa record? | Fixture riêng, transaction hoặc cleanup theo scope |
| Cache | Key có được dùng chung không? | Namespace hoặc invalidation đúng scope |
| Global state | Có thay đổi trong test không? | Inject dependency, reset hoặc process riêng |
| Clock | Test có đổi thời gian không? | Clock riêng cho từng test |
| Random | Seed có cố định và độc lập không? | Seed theo test ID |
| Queue/job | Có tác vụ chạy sau test không? | Correlation ID, drain/cancel và wait |
| File | Có tên hoặc path cố định không? | Temp directory/prefix riêng |

## 5. Mỗi test phải tự chuẩn bị tiền điều kiện

Arrange cần thể hiện trạng thái ban đầu mà test yêu cầu. Không dựa vào test khác để tạo dữ liệu.

### Tạo fixture trong test

~~~text
test customer can cancel own pending order:
    // Arrange
    customer = CustomerFactory.create(status = ACTIVE)
    order = OrderFactory.create(
        owner = customer,
        status = PENDING
    )
    token = TokenFactory.forUser(customer)

    // Act
    response = api.cancelOrder(token, order.id)

    // Assert
    assert response.status == 200
    assert readOrder(order.id).status == CANCELLED
~~~

Test tự tạo customer, order và token cần thiết. Nó không cần chạy test đăng ký khách hàng hoặc test đăng nhập trước đó.

### Factory và builder

Factory nên tạo dữ liệu hợp lệ với giá trị mặc định có ý nghĩa. Builder cho phép chỉ rõ trạng thái đặc biệt:

~~~text
order = OrderBuilder()
    .ownedBy(customer)
    .withStatus(PENDING_PAYMENT)
    .withTotal(195000)
    .build()
~~~

Tên helper cần diễn đạt điều kiện. Tránh helper chung như prepareData() nếu người đọc không biết nó tạo gì.

### Tạo dữ liệu tối thiểu

Fixture chỉ nên chứa dữ liệu cần cho hành vi. Fixture lớn làm tăng thời gian, số quan hệ và khả năng xung đột.

Ví dụ test kiểm tra quyền đọc hóa đơn ngoài tenant chỉ cần:

- Hai tenant.
- Một user ở mỗi tenant.
- Một hóa đơn ở mỗi tenant.
- Token hoặc principal tương ứng.

Không cần tạo toàn bộ bộ dữ liệu của một tổ chức.

### Không dùng kết quả của Act để làm tiền điều kiện

Nếu test kiểm tra hành vi hủy đơn, đừng gọi hủy đơn trong setup rồi kiểm tra lại trạng thái hủy. Chuẩn bị đơn ở trạng thái trước khi hủy bằng fixture hoặc dữ liệu seed có kiểm soát.

## 6. Quản lý dữ liệu duy nhất và phạm vi sở hữu

Test có thể chạy cùng lúc hoặc lặp lại nhiều lần. ID và dữ liệu duy nhất giúp tránh va chạm nhưng cần được kết hợp với phạm vi sở hữu.

### Tạo định danh theo test

Một định danh có thể kết hợp run ID, worker ID và test ID:

~~~text
scope = "run-42-worker-3-test-order-cancel"
email = "customer+" + scope + "@example.test"
tenantId = "tenant-" + scope
idempotencyKey = scope + "-payment"
~~~

Giá trị cụ thể cần phù hợp định dạng và giới hạn của ứng dụng. Không dùng thông tin cá nhân thật để tạo dữ liệu thử nghiệm.

### Không giả định ID tự tăng

Test không nên giả định record mới luôn có ID 1 hoặc ID tiếp theo. Sequence có thể không rollback và thứ tự insert có thể thay đổi.

Lấy ID từ factory hoặc response tạo dữ liệu. Nếu cần kiểm tra sequence, hãy viết test chuyên biệt cho hành vi đó.

### Cleanup theo tài nguyên sở hữu

Ghi lại ID hoặc namespace do test tạo và chỉ dọn những tài nguyên đó. Không xóa toàn bộ bảng hoặc reset toàn database dùng chung khi test khác có thể đang chạy.

### Uniqueness không tự tạo isolation

Hai test có email khác nhau vẫn có thể thay đổi cùng feature flag, cache config hoặc tài khoản sandbox. Kiểm tra toàn bộ trạng thái dùng chung, không chỉ khóa chính.

## 7. Không chia sẻ mutable fixture

Fixture mutable được chia sẻ là nguồn phổ biến của test phụ thuộc trạng thái.

### Vấn đề với fixture toàn cục

~~~text
sharedOrder = Order(status = PENDING)

test A:
    sharedOrder.status = CONFIRMED

test B:
    assert sharedOrder.status == PENDING
~~~

Test B có thể fail tùy thứ tự. Nếu test B chạy trước A, nó pass; nếu chạy sau A, nó fail.

### Cách sửa

- Tạo object mới trong mỗi test.
- Dùng immutable fixture nếu thực sự cần chia sẻ.
- Copy dữ liệu seed trước khi thay đổi.
- Reset mọi field mutable trong teardown nếu không thể tránh chia sẻ.

Tạo object mới thường dễ hiểu hơn reset một object có nhiều trạng thái ẩn.

### Builder có trạng thái nội bộ

Builder hoặc factory cũng có thể giữ state nếu được tái sử dụng. Tạo builder mới cho mỗi test hoặc bảo đảm builder không mutable sau khi build.

### Collection và singleton

Không chia sẻ list, map hoặc registry mutable giữa các test nếu mỗi test có thể thêm, xóa hoặc cập nhật phần tử. Nếu cần kiểm tra registry dùng chung của ứng dụng, tạo instance mới hoặc reset qua API test được hỗ trợ.

## 8. Reset trạng thái toàn cục và cấu hình

Test thường thay đổi cấu hình để kiểm tra nhánh đặc biệt. Nếu không khôi phục, test sau sẽ chạy trong môi trường khác.

### Feature flag

~~~text
original = featureFlags.get("newCheckout")
try:
    featureFlags.set("newCheckout", true)
    run test
finally:
    featureFlags.set("newCheckout", original)
~~~

Nếu có thể, inject cấu hình riêng cho service hoặc test context thay vì sửa global flag.

### Environment variable và system property

Ghi giá trị cũ, thiết lập trong phạm vi test và khôi phục trong finally/teardown. Với test song song, thay đổi biến môi trường toàn process có thể ảnh hưởng worker khác; ưu tiên cấu hình scoped hoặc process riêng.

### Locale và timezone

Test ngày tháng nên đặt timezone rõ ràng. Không giả định máy CI và máy phát triển dùng cùng timezone. Nếu thay đổi default timezone toàn process, phải khôi phục và tránh chạy song song với test khác.

### Static state, singleton và thread-local

Reset sau test hoặc thiết kế dependency injection để mỗi test có instance riêng. Thread-local cần được dọn ở đúng thread thực thi; teardown trên thread khác có thể không xóa được trạng thái của worker.

### Clock và random

Inject clock và random generator:

~~~text
clock = FakeClock("2026-12-10T09:00:00Z")
random = Random(seed = 12008)
service = ExpiryService(clock, random)
~~~

Mỗi test có clock và random riêng. Không dùng một singleton fake clock nếu test có thể advance đồng hồ song song.

## 9. Cô lập database, transaction và cache

Test dùng database thật cần kiểm soát ranh giới ghi và đọc.

### Transaction rollback

Rollback sau mỗi test có thể nhanh, nhưng chỉ dọn được thay đổi thuộc transaction đó. Nếu service mở connection khác hoặc commit transaction riêng, dữ liệu vẫn tồn tại.

Trước khi dựa vào rollback, xác minh:

- Test và ứng dụng có dùng chung transaction không?
- Có asynchronous worker ghi sau test không?
- Có thao tác không hỗ trợ rollback không?
- Có side effect ngoài database không?

### Cleanup theo ID hoặc namespace

Khi không thể rollback, tạo scope riêng và cleanup đúng tài nguyên. Thực hiện cleanup theo thứ tự quan hệ và bảo đảm nó chạy cả khi test fail.

### Schema hoặc database riêng

Với integration test nặng hoặc test song song, schema/database riêng có thể cung cấp isolation mạnh hơn. Cân nhắc thời gian tạo, migration và tài nguyên.

### Cache

- Prefix key theo test/run nếu cache hỗ trợ.
- Xóa đúng key do test tạo.
- Không clear toàn bộ cache dùng chung khi worker khác đang chạy.
- Kiểm tra cache invalidation trong test riêng nếu đó là mục tiêu.

### Persistence context và identity map

Đọc lại entity trong cùng context có thể trả object đang được quản lý. Nếu cần xác minh dữ liệu đã commit, dùng context mới hoặc đường đọc độc lập. Không để một test phụ thuộc entity còn trong identity map của test khác.

## 10. Queue, event và tác vụ nền

Message có thể được xử lý sau khi test kết thúc và gây nhiễm dữ liệu của test tiếp theo.

### Gắn correlation ID

Mỗi test phát event nên dùng correlation ID hoặc test scope riêng. Assertion chỉ chờ và kiểm tra message thuộc test hiện tại.

### Chờ điều kiện hoàn tất

Không dùng sleep cố định rồi giả định consumer đã xong. Chờ điều kiện có giới hạn:

~~~text
wait until:
    operation with correlationId = currentTestId is COMPLETED

assert:
    resulting record matches expected
~~~

Khi timeout, lưu queue depth, message state và correlation ID.

### Dọn tác vụ nền

- Chờ hoặc hủy job do test tạo.
- Xóa message thuộc scope nếu môi trường cho phép.
- Xác minh consumer không còn ghi vào tài nguyên đã cleanup.
- Dọn retry và dead-letter record đúng scope.
- Không purge queue dùng chung.

### Webhook và callback đến muộn

Một callback có thể đến sau teardown. Dùng endpoint hoặc test scope riêng khi có thể; nếu không, consumer phải xác định correlation ID và từ chối callback không còn hợp lệ theo policy. Không tái sử dụng ID có thể bị callback cũ tác động.

## 11. File, sandbox và dependency bên ngoài

Trạng thái dùng chung không chỉ ở ứng dụng.

### File và object storage

Dùng thư mục tạm hoặc prefix riêng cho từng test. Không dùng cùng tên file cố định nếu test có thể ghi đồng thời. Cleanup đúng prefix và dọn file tạm khi xử lý thất bại.

### Dịch vụ sandbox

Với payment, email hoặc đối tác:

- Dùng customer/merchant test riêng.
- Gắn idempotency key riêng.
- Tránh gửi email hoặc thông báo thật.
- Dọn giao dịch và tài nguyên thử nghiệm theo khả năng của sandbox.
- Ghi rõ giới hạn rate hoặc trạng thái dùng chung.

### Fake dependency

Nếu mục tiêu là kiểm tra logic ứng dụng, fake hoặc stub giúp tránh phụ thuộc trạng thái của dịch vụ bên ngoài. Nếu mục tiêu là tích hợp thật, dùng tài khoản sandbox và scope riêng; không giả định sandbox tự reset giữa test.

## 12. Setup và teardown an toàn

Setup và teardown cần có cấu trúc rõ để tránh trạng thái sót.

### Setup

Setup nên:

- Tạo fixture cần thiết.
- Thiết lập cấu hình scoped.
- Khởi tạo fake clock hoặc dependency.
- Ghi nhận tài nguyên được tạo để cleanup.
- Không phụ thuộc test khác.

### Teardown

Teardown nên:

- Dừng hoặc chờ tác vụ bất đồng bộ.
- Thu hồi tài nguyên theo scope.
- Khôi phục cấu hình đã thay đổi.
- Xóa session, cache key hoặc file tạm.
- Báo lỗi nếu cleanup thất bại.

### Dùng try/finally hoặc hook tương đương

~~~text
scope = TestScope()
originalFlag = featureFlags.get("newCheckout")

try:
    featureFlags.set("newCheckout", true)
    scope.createFixtures()
    execute test
finally:
    scope.stopBackgroundJobs()
    scope.cleanupResources()
    featureFlags.set("newCheckout", originalFlag)
~~~

Nếu một bước cleanup thất bại, cần ghi lại tài nguyên còn sót và tiếp tục dọn những tài nguyên độc lập khác khi an toàn. Không nuốt lỗi teardown khiến suite sau chạy trên môi trường không rõ trạng thái.

### Teardown không nên xóa dữ liệu toàn cục

Một lệnh reset toàn database hoặc clear toàn cache có thể làm hỏng test đang chạy trên worker khác. Cleanup phải có quyền sở hữu rõ ràng và phạm vi giới hạn.

## 13. Chẩn đoán test chỉ fail trong suite

Khi test pass riêng nhưng fail trong suite, đừng bắt đầu bằng cách tăng timeout hoặc khóa toàn bộ suite. Hãy tìm khác biệt về trạng thái và thứ tự.

### Quy trình điều tra

1. Ghi test ID, run ID, worker/shard và thứ tự test.
2. Chạy test fail riêng trên môi trường sạch.
3. Chạy lại cùng test sau test nghi vấn.
4. Đảo thứ tự hai test.
5. Kiểm tra fixture, database, cache và global state trước/sau.
6. Kiểm tra queue/job còn chạy sau khi test kết thúc.
7. Kiểm tra ID cố định, sequence, timestamp và random seed.
8. Xác minh cleanup có chạy và có thành công.
9. Tạo bản tái hiện tối thiểu giữ được thứ tự gây lỗi.

### Dùng binary search trên thứ tự suite

Nếu suite lớn, chia đôi danh sách test trước test bị ảnh hưởng để tìm nhóm có khả năng làm thay đổi trạng thái. Sau đó thu hẹp tới test cụ thể. Đây là cách điều tra, không phải giải pháp cuối cùng; vẫn cần sửa phụ thuộc hoặc cô lập trạng thái.

### So sánh trạng thái trước và sau

Lưu snapshot có chọn lọc:

- Bản ghi và version.
- Feature flag.
- Cache key liên quan.
- Queue/job state.
- Clock và timezone.
- Static registry hoặc session.

Không dump dữ liệu nhạy cảm toàn hệ thống nếu chỉ cần một vài trường để xác định khác biệt.

### Phân biệt lỗi sản phẩm và lỗi test

Nếu test B chỉ fail khi test A chạy trước, có thể:

- A để lại trạng thái test không được dọn.
- B có tiền điều kiện bị thiếu.
- Sản phẩm có lỗi thật khi nhiều workflow tương tác.

Nếu hành vi kết hợp đó là yêu cầu sản phẩm, hãy viết một integration scenario riêng có setup và expected rõ. Không để hai test độc lập vô tình tạo thành một scenario không được quản lý.

## 14. Xác minh độc lập thứ tự

Để chứng minh test không phụ thuộc thứ tự, cần chạy nhiều cấu hình thực thi.

### Chạy riêng

Chạy từng test quan trọng trên fixture sạch. Nếu test fail riêng, đó có thể là thiếu setup hoặc lỗi sản phẩm, không phải order dependency.

### Chạy cùng suite

So sánh kết quả khi test chạy trong suite đầy đủ. Ghi nhận worker, shard và thứ tự.

### Đảo thứ tự

Chạy A rồi B, sau đó B rồi A. Kết quả của từng test phải giữ nguyên nếu chúng được thiết kế độc lập.

### Randomize order

Dùng khả năng random order của test runner. Ghi lại seed để tái lập thứ tự gây lỗi. Randomize nên được chạy định kỳ trong CI hoặc một pipeline phù hợp.

### Chạy lặp

Chạy cùng test hoặc suite nhiều lần để phát hiện trạng thái sót và flaky behavior. Ghi số lần chạy, số lần fail và seed.

### Chạy song song

Chạy test trên nhiều worker để phát hiện xung đột dữ liệu, cleanup toàn cục và shared mutable state. Bảo đảm concurrency test có fixture và tài nguyên được phân vùng đúng.

## 15. Kiểm tra trạng thái sau test

Một test có thể pass assertion chính nhưng để lại trạng thái khiến test sau fail.

### Kiểm tra resource ownership

Ghi nhận các tài nguyên test tạo:

- Record ID.
- Tenant hoặc namespace.
- Cache key.
- Message ID.
- Job ID.
- File path.
- External sandbox resource ID.

Teardown chỉ dọn các tài nguyên đó.

### Kiểm tra cleanup

Với test có cleanup quan trọng, có thể xác minh:

- Record test không còn sau cleanup.
- Không còn job hoặc message thuộc scope.
- File tạm đã được xóa.
- Feature flag hoặc cấu hình trở về giá trị ban đầu.
- Fake clock hoặc random generator không được dùng chung.

Nếu cleanup là một tính năng sản phẩm, hãy có test riêng cho cleanup. Không để mọi test nghiệp vụ phải tự chứng minh toàn bộ cơ chế dọn dẹp.

### Trạng thái cần giữ lại có chủ đích

Một số test kiểm tra audit hoặc lịch sử cần giữ record sau thao tác. Khi đó, record phải nằm trong namespace riêng hoặc được dọn bởi cơ chế quản lý test sau khi assertion hoàn tất.

## 16. Refactor test phụ thuộc thành test độc lập

Giả sử Test A đăng ký user và Test B đăng nhập user đó. Nếu mục tiêu Test B là xác minh đăng nhập, nó không cần phụ thuộc Test A.

### Trước khi sửa

~~~text
Test A:
    register user@example.test

Test B:
    login user@example.test
    assert login success
~~~

Test B chỉ chạy được sau Test A.

### Sau khi sửa

~~~text
Test B:
    // Arrange
    user = UserFactory.create(
        email = uniqueEmail(),
        passwordHash = hash("test-password"),
        status = ACTIVE
    )

    // Act
    result = authenticationService.login(
        user.email,
        "test-password"
    )

    // Assert
    assert result.authenticated == true
    assert result.userId == user.id
~~~

Test đăng nhập tự tạo user ở trạng thái cần thiết. Test đăng ký vẫn kiểm tra riêng hành vi đăng ký.

### Khi cần kiểm tra workflow đăng ký rồi đăng nhập

Tạo một test scenario mới:

~~~text
Arrange:
    unique registration input

Act:
    register user
    login with registered credentials

Assert:
    registration succeeded
    login authenticated the created user
~~~

Scenario này có dependency nghiệp vụ có chủ đích nằm trong cùng test, thay vì phụ thuộc thứ tự của hai test độc lập.

## 17. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
|---|---|---|
| Test B dùng record do Test A tạo | B fail khi chạy riêng | Tạo fixture trong B |
| Shared mutable fixture | Kết quả phụ thuộc thứ tự | Instance mới hoặc immutable data |
| ID/email cố định | Xung đột khi chạy lặp/song song | Unique ID theo test scope |
| Cleanup toàn bảng | Xóa dữ liệu worker khác | Cleanup theo tài nguyên sở hữu |
| Thay đổi global flag không reset | Test sau chạy cấu hình sai | Scoped config hoặc finally |
| Dùng chung fake clock | Test advance giờ của nhau | Clock riêng từng test |
| Message cũ còn trong queue | Consumer làm nhiễm test mới | Correlation ID, drain/cancel |
| Sleep cố định rồi giả định job xong | Flaky và chậm | Chờ điều kiện có giới hạn |
| Dựa vào thứ tự ID tự tăng | Fail khi sequence thay đổi | Dùng ID trả về từ fixture |
| Chỉ chạy suite tuần tự | Che giấu race và shared state | Random order và parallel run |
| Tăng timeout để che lỗi | Che giấu deadlock hoặc backlog | Thu thập timeline và tìm nguyên nhân |
| Nuốt lỗi teardown | Trạng thái còn sót không được biết | Báo cleanup failure |
| Test một workflow qua nhiều test độc lập | Phụ thuộc ngầm khó quản lý | Một scenario tích hợp có mục tiêu |

## 18. Mẫu đặc tả tính độc lập và ma trận truy vết

### Mẫu test independence record

| Trường | Nội dung |
|---|---|
| Test ID | Mã test |
| Requirement / Rule ID | Yêu cầu hoặc quy tắc được kiểm tra |
| Preconditions | Trạng thái ban đầu |
| Fixture ownership | Dữ liệu do test tạo và sở hữu |
| Shared resources | Tài nguyên dùng chung có liên quan |
| State setup | Cách tạo state cần thiết |
| Act | Hành động chính |
| Assertions | Expected result và forbidden side effect |
| Cleanup | Cách thu hồi trạng thái |
| Independence evidence | Kết quả chạy riêng, đảo thứ tự và song song |

### Mẫu test case

~~~text
Test ID:
Tên:
Requirement / Rule / Risk ID:

Arrange:
- Fixture:
- Initial state:
- Unique test scope:
- Dependencies/configuration:

Act:
- Hành động chính:

Assert:
- Expected result:
- Expected state:
- Forbidden side effects:

Cleanup:
- Owned resources:
- Reset global state:
- Stop async work:

Independence verification:
- Run alone:
- Run after/before related test:
- Random order seed:
- Parallel worker:
- Repeat count:

Evidence:
~~~

### Ma trận truy vết ví dụ

| Requirement / Rule | Rủi ro phụ thuộc | Test ID | Bằng chứng độc lập |
|---|---|---|---|
| RULE-AUTH-01: Đăng nhập user đang hoạt động | Test dùng user do test đăng ký tạo | TC-IND-AUTH-01 | Tự tạo user; chạy riêng pass |
| RULE-ORDER-01: Hủy đơn PENDING | Shared order bị test khác xác nhận | TC-IND-ORDER-01 | Fixture mới cho mỗi test |
| RULE-FLAG-01: Feature flag điều khiển checkout | Global flag bị giữ sau test | TC-IND-FLAG-01 | Flag được scope và khôi phục |
| RULE-QUEUE-01: Consumer xử lý event đúng | Message cũ còn trong queue | TC-IND-QUEUE-01 | Correlation ID và queue cleanup |
| RULE-PARALLEL-01: Test không ghi đè dữ liệu nhau | ID và namespace dùng chung | TC-IND-PARALLEL-01 | Chạy nhiều worker không xung đột |

Các ID là ví dụ minh họa. Trong dự án, dùng mã requirement, risk và test thực tế.

## 19. Quy trình xử lý test phụ thuộc thứ tự hoặc trạng thái

1. **Xác nhận triệu chứng:** ghi test ID, thứ tự, worker và điều kiện pass/fail.
2. **Chạy riêng:** xác định test có tự chuẩn bị đủ tiền điều kiện không.
3. **Kiểm kê trạng thái:** database, cache, global config, clock, queue, file và dependency.
4. **Tìm test gây nhiễm:** chạy trước/sau, đảo thứ tự hoặc thu hẹp danh sách.
5. **So sánh state:** chụp trạng thái trước và sau ở phạm vi cần thiết.
6. **Sửa Arrange:** tạo fixture trong test và dùng unique scope.
7. **Sửa cleanup:** thu hồi tài nguyên sở hữu và reset cấu hình.
8. **Kiểm soát async:** chờ hoặc hủy job, lọc message bằng correlation ID.
9. **Xác minh:** chạy riêng, random order, lặp và song song.
10. **Truy vết:** liên kết requirement, risk, test, fixture và bằng chứng.

## 20. Checklist trước khi hoàn tất

- [ ] Test có tên và mục tiêu hành vi rõ ràng.
- [ ] Test tự chuẩn bị mọi tiền điều kiện cần thiết.
- [ ] Không phụ thuộc record do test khác tạo.
- [ ] Fixture mutable không được chia sẻ giữa các test.
- [ ] ID, email, key và namespace không xung đột.
- [ ] Không phụ thuộc ID tự tăng hoặc thứ tự insert.
- [ ] Database transaction và cleanup có phạm vi rõ.
- [ ] Cache, session và persistence context không giữ state ngoài ý muốn.
- [ ] Feature flag, environment, locale, timezone và clock được khôi phục.
- [ ] Random seed được kiểm soát hoặc lưu lại.
- [ ] Queue, event, job và webhook không tác động test sau.
- [ ] File và tài nguyên sandbox có scope riêng.
- [ ] Teardown chạy khi pass/fail và báo lỗi nếu cleanup thất bại.
- [ ] Test chạy riêng cho kết quả như trong suite.
- [ ] Đã thử đảo thứ tự hoặc random order khi phù hợp.
- [ ] Đã kiểm tra chạy song song nếu suite hỗ trợ.
- [ ] Test workflow nhiều bước được tổ chức thành scenario có chủ đích.
- [ ] Requirement ID, Risk ID và Test ID được liên kết với bằng chứng.

## Kết luận

Test không nên dựa vào thứ tự chạy hoặc trạng thái do test khác để lại. Mỗi test cần tự tạo tiền điều kiện, sở hữu dữ liệu và tài nguyên của mình, kiểm soát trạng thái toàn cục và dọn dẹp cả tác vụ bất đồng bộ. Chạy riêng, đảo thứ tự, random order, lặp và chạy song song là các cách kiểm chứng tính độc lập. Khi có workflow nghiệp vụ cần nhiều bước, hãy mô tả nó thành một scenario rõ ràng trong cùng test thay vì tạo dependency ngầm giữa các test case.
