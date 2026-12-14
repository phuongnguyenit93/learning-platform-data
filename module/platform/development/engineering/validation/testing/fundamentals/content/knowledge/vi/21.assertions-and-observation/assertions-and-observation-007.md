# Assertion đủ rõ để chỉ ra hành vi sai khi thất bại

> **Chương:** Assertion và quan sát  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Vì sao assertion phải nói rõ điều gì sai?

Một test đặt ghế chạy qua API và nhận HTTP 409. Test được đánh dấu PASS vì người viết chỉ kiểm tra rằng response không phải 200. Nhưng response 409 có thể đến từ lỗi xác thực, ghế không tồn tại hoặc một xung đột không liên quan. Test chưa chứng minh đúng hành vi nghiệp vụ: ghế đang được khách khác giữ phải bị từ chối theo contract, và lượt giữ ban đầu phải còn nguyên.

Một ví dụ khác: test thanh toán kiểm tra response.success là true. Assertion này pass, nhưng hệ thống có thể tạo hai payment record hoặc phát hành hai vé khi callback được gửi lặp.

**Assertion** là điều kiện được kiểm tra để quyết định một kết quả quan sát có đáp ứng kỳ vọng hay không. Assertion tốt diễn đạt một quy tắc có ý nghĩa, đối chiếu actual result với expected result và khi thất bại cung cấp đủ thông tin để người đọc hiểu điều gì đã sai.

Một test không chỉ cần kết luận PASS/FAIL. Khi FAIL, nhóm cần biết:
- Hành vi hoặc invariant nào bị vi phạm?
- Giá trị nào được mong đợi và giá trị thực tế là gì?
- Điều kiện, dữ liệu và execution nào tạo ra failure?
- Failure xảy ra ở bước nào và có bằng chứng nào?
- Đây có thể là defect sản phẩm, lỗi test hay vấn đề môi trường?

Assertion mơ hồ làm giảm giá trị của test dù test đã chạy. Assertion quá yếu tạo false positive; assertion quá chặt vào chi tiết triển khai tạo false negative khi sản phẩm vẫn đáp ứng yêu cầu.

### Mục tiêu học tập

Sau bài này, người học có thể:
- Phân biệt observation, expected result, test oracle và assertion.
- Viết assertion gắn với requirement, quy tắc hoặc invariant cụ thể.
- Chọn cách so sánh phù hợp cho giá trị, tập hợp, trạng thái, lỗi và side effect.
- Tạo thông điệp failure có expected, actual và ngữ cảnh hữu ích.
- Tránh assertion chỉ kiểm tra truthy, status chung hoặc chi tiết nội bộ không thuộc contract.
- Kiểm tra bất đồng bộ, thời gian, số liệu và kết quả có tolerance.
- Chia assertion để khoanh vùng failure mà vẫn giữ được invariant tổng thể.
- Đánh giá chất lượng assertion qua khả năng phát hiện lỗi và chẩn đoán.

## 2. Phân biệt observation, expected result, oracle và assertion

Các khái niệm liên quan nhưng có vai trò khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Observation** | Dữ liệu/hành vi thực tế thu được khi chạy test. | API trả HTTP 409, body có error code SEAT_UNAVAILABLE. |
| **Expected result** | Kết quả mong muốn theo yêu cầu hoặc test basis. | Không tạo hold mới khi ghế đã có hold còn hiệu lực. |
| **Test oracle** | Căn cứ hoặc cơ chế quyết định observation có đúng không. | API contract, acceptance criterion và invariant một hold còn hiệu lực cho mỗi ghế. |
| **Assertion** | Điều kiện cụ thể dùng để so sánh/kiểm tra. | response.status === 409; activeHolds.length === 1. |
| **Failure message** | Thông tin hiển thị khi assertion không đạt. | Expected one active hold for A12, received two; run RUN-042. |

Observation không tự nói lên đúng hay sai. Cùng một HTTP 409 có thể đúng trong trường hợp ghế đang bị giữ nhưng sai trong trường hợp khách đang yêu cầu ghế AVAILABLE.

Oracle phải có nguồn đáng tin cậy. Không suy ra expected result từ chính kết quả hiện tại của implementation, nếu không test có thể lặp lại cùng giả định sai.

## 3. Bắt đầu từ hành vi cần chứng minh

Trước khi viết assertion, hãy diễn đạt quy tắc bằng câu có chủ thể, điều kiện và kết quả.

Ví dụ:
- Khi ghế A12 đang có hold còn hiệu lực, khách H2 không được tạo hold thứ hai.
- Khi callback thanh toán có cùng event ID được gửi lặp, hệ thống không tạo payment hoặc ticket thứ hai.
- Khi người dùng không phải chủ đơn và không có quyền hỗ trợ, API không trả dữ liệu đơn.
- Khi số vé vượt giới hạn, request bị từ chối và không tạo order.

Sau đó xác định observation phù hợp:
- Response/API.
- UI hoặc thông báo.
- Trạng thái dữ liệu.
- Event/message.
- Side effect ở hệ thống phụ thuộc.
- Log/audit hoặc metric nếu đó là yêu cầu.

### 3.1. Chuyển quy tắc thành assertion

Quy tắc: “Một ghế không có hai lượt giữ còn hiệu lực cùng lúc.”

Các assertion có thể gồm:
1. Request của H2 bị từ chối theo API contract.
2. Hold của H1 vẫn còn hiệu lực.
3. Chỉ có một hold còn hiệu lực cho suất S-101 và ghế A12.
4. Không tạo order hoặc payment cho request bị từ chối.

Mỗi assertion kiểm tra một khía cạnh của cùng quy tắc. Nếu chỉ kiểm tra response, test có thể bỏ sót dữ liệu sai; nếu chỉ kiểm tra database, test có thể bỏ sót response sai contract.

### 3.2. Assertion phải có test basis

Một assertion cần trả lời được: “Tại sao giá trị này là đúng?” Nguồn có thể là:
- Requirement/acceptance criteria.
- Business rule hoặc policy.
- API/event contract.
- Invariant dữ liệu.
- Tiêu chuẩn chất lượng được áp dụng.
- Quy tắc thời gian, tính toán hoặc quyền truy cập đã được phê duyệt.

Nếu chưa có nguồn để xác định expected result, ghi câu hỏi cần làm rõ. Không tự tạo expected result chỉ để test có thể chạy.

## 4. Assertion cụ thể hơn kiểm tra “không có lỗi”

Một số assertion yếu thường gặp:
- expect(response).toBeTruthy().
- expect(result).not.toBeNull().
- expect(status).toBeGreaterThan(0).
- “Màn hình hiển thị bình thường.”
- “Không có exception.”
- “Có dữ liệu trả về.”

Chúng chỉ kiểm tra một tín hiệu rất rộng. Một response có thể truthy nhưng sai trạng thái, sai số tiền hoặc thiếu dữ liệu quan trọng.

### 4.1. Tăng độ cụ thể

| Assertion yếu | Assertion có ý nghĩa hơn |
|---|---|
| Response tồn tại | HTTP status và error code đúng với contract của trường hợp. |
| Có một order | Order thuộc đúng customer, show và trạng thái mong đợi. |
| Tổng tiền lớn hơn 0 | Tổng tiền bằng giá vé, phí và discount theo quy tắc đã duyệt. |
| Không có exception | Thao tác hoàn tất trong giới hạn, trả kết quả đúng và không có side effect sai. |
| Có một ticket | Có đúng một ticket gắn với order đã thanh toán và seat tương ứng. |
| User không truy cập được | Request bị từ chối và response không chứa dữ liệu đơn nhạy cảm. |

Không phải lúc nào assertion dài hơn cũng tốt hơn. Chọn điều kiện đủ phân biệt hành vi đúng và sai, tránh thêm những chi tiết không thuộc test basis.

## 5. Chọn phép so sánh phù hợp

Assertion phải phù hợp kiểu dữ liệu và semantics. So sánh sai cách có thể tạo kết luận sai.

| Kiểu kết quả | Phép kiểm tra thường dùng | Lưu ý |
|---|---|---|
| Boolean | true/false chính xác | Thông điệp cần nói điều kiện nào không đạt. |
| Số nguyên/ID | equality | Không biến ID thành so sánh gần đúng. |
| Tiền | equality theo đơn vị nhỏ nhất hoặc decimal rule | Làm rõ currency và rounding. |
| Số đo liên tục | tolerance/range | Chọn tolerance từ yêu cầu, không tùy tiện. |
| Chuỗi | exact/normalized/contains theo contract | Không bỏ qua khác biệt có ý nghĩa. |
| Collection | size, membership, uniqueness, ordering | Chỉ kiểm tra thứ tự nếu contract quy định. |
| Object | field/semantic equality | Tránh so sánh field nội bộ không ổn định. |
| Timestamp | range hoặc quan hệ trước/sau | Xác định clock và timezone. |
| Error | type/code/message/side effect | Không chỉ xác nhận có exception. |

### 5.1. Equality và gần đúng

Với số tiền, nên so sánh theo decimal hoặc đơn vị nhỏ nhất của currency. Với số đo hoặc kết quả tính toán có sai số được phép, dùng tolerance được xác định từ requirement.

Ví dụ:
- Expected latency: không vượt 300 ms ở percentile và tải đã định.
- Expected distance: nằm trong sai số đo được phê duyệt.
- Expected amount: đúng 250000 VND theo quy tắc làm tròn.

Không dùng tolerance để che sai lệch nghiệp vụ. Nếu tiền cần chính xác tuyệt đối theo minor unit, assertion gần đúng có thể cho phép thu sai tiền.

### 5.2. Thứ tự collection

Nếu API trả danh sách mà contract không đảm bảo thứ tự, không nên assertion theo vị trí phần tử. Có thể so sánh tập ID sau khi chuẩn hóa hoặc kiểm tra membership/uniqueness.

Nếu thứ tự có ý nghĩa nghiệp vụ, chẳng hạn ưu tiên giao dịch theo thời gian, expected order phải được nêu rõ và kiểm tra chính xác.

## 6. Assertion có thông điệp failure hữu ích

Khi test fail, framework thường hiển thị expected và actual. Nhưng thông điệp mặc định có thể không đủ để xác định test đang kiểm tra quy tắc nào hoặc dữ liệu nào gây ra lỗi.

### 6.1. Thông tin nên có

Một failure message hữu ích thường cho biết:
- Test case ID hoặc tên hành vi.
- Điều kiện quan trọng.
- Expected result.
- Actual result.
- ID dữ liệu/đối tượng liên quan.
- Execution ID, build hoặc correlation ID nếu có.
- Vị trí/field hoặc checkpoint bị sai.

Ví dụ:

~~~text
TC-HOLD-014 — Reject a second active hold for the same seat
Expected: 1 active hold for show S-101 / seat A12
Actual:   2 active holds (HOLD-101, HOLD-102)
Customer requesting second hold: H2
Execution: RUN-042
Build: 2.8.1
~~~

Thông điệp này giúp điều tra ngay quy tắc uniqueness và dữ liệu liên quan.

### 6.2. Không chỉ viết “Expected true, received false”

Thông điệp:
~~~text
Expected true, received false
~~~

không cho biết điều kiện true là gì. Có thể sửa thành:
~~~text
Expected H2's hold request to be rejected because A12 has an active hold for H1.
Actual: request returned HELD with holdId HOLD-102.
~~~

Thông điệp phải ngắn, chính xác và không chứa password, token, payment credential hoặc dữ liệu cá nhân không cần thiết.

### 6.3. Dùng assertion message động có kiểm soát

Ví dụ TypeScript với Node.js strict assert:

~~~typescript
import assert from "node:assert/strict";

assert.equal(
  response.status,
  409,
  "TC-HOLD-014: expected HTTP 409 for an already-held seat; " +
  "received " + response.status +
  " for show=" + showId + ", seat=" + seatId + ", run=" + runId
);
~~~

Nếu framework tự tạo diff tốt, ưu tiên tận dụng diff đó và bổ sung ngữ cảnh ngắn. Tránh tạo message quá dài hoặc in toàn bộ payload có thể chứa secret.

## 7. Assertion theo response và contract

API test thường kiểm tra nhiều lớp của response:
- Status code.
- Content type/schema.
- Error code hoặc success code.
- Field bắt buộc.
- Giá trị field.
- Header/version/correlation ID nếu contract yêu cầu.
- Side effect hoặc trạng thái cuối.

### 7.1. Ví dụ request bị từ chối

~~~typescript
expect(response.status).toBe(409);
expect(response.body.code).toBe("SEAT_UNAVAILABLE");
expect(response.body.seatId).toBe("A12");
expect(response.body).not.toHaveProperty("holdId");
~~~

Các assertion trên có ý nghĩa nếu contract quy định status, code và response shape đó. Không mặc định mọi API đều phải dùng 409 hoặc phải echo seatId.

### 7.2. Tránh assertion phụ thuộc nội dung không ổn định

Không nên kiểm tra toàn bộ error message nếu:
- Văn bản có thể được dịch theo locale.
- Nội dung có thể thay đổi mà semantics không đổi.
- Message chứa timestamp hoặc correlation ID động.

Thường nên kiểm tra error code và field path ổn định; kiểm tra nội dung hiển thị ở test UI/localization riêng khi đó là mục tiêu.

## 8. Assertion theo state và invariant

Response có thể đúng nhưng trạng thái lưu sai. Với nghiệp vụ có state, cần kiểm tra state transition và invariant.

Ví dụ:
- Hold chuyển từ AVAILABLE sang HELD.
- Payment chuyển từ PENDING sang PAID.
- Ticket chỉ được phát hành khi payment đạt trạng thái thành công.
- Một order không thể có hai payment thành công cho cùng một lần thu tiền logic.

### 8.1. Kiểm tra trước và sau

Một test state transition có thể ghi:
- State ban đầu.
- Hành động.
- State mong đợi.
- State không được phép.
- Các side effect liên quan.

Ví dụ:
- Trước: order O-200 ở PENDING, không có ticket.
- Hành động: xử lý callback thanh toán hợp lệ.
- Sau: order PAID, có đúng một payment hợp lệ và đúng một ticket.
- Không được: tạo hai ticket hoặc đánh dấu PAID nếu amount/currency không khớp.

### 8.2. Assertion invariant

Invariant là điều kiện phải luôn đúng trong phạm vi được xác định.

Ví dụ:
- Không có hai hold ACTIVE cho cùng show/seat.
- Tổng tiền order bằng tổng các thành phần theo quy tắc.
- Mỗi ticket tham chiếu đúng một order.
- User không đọc được dữ liệu ngoài tenant.
- Payment thành công không thể có amount khác số tiền phải thu.

Invariant thường hữu ích hơn việc kiểm tra một field riêng lẻ, nhưng phải xác định phạm vi và thời điểm quan sát. Ví dụ, trong workflow bất đồng bộ có thể tồn tại trạng thái trung gian hợp lệ; không áp invariant cuối cùng trước khi workflow hoàn tất.

## 9. Assertion cho side effect và tương tác

Một hành động có thể tạo side effect ở nhiều hệ thống:
- Gửi email.
- Phát event.
- Gọi payment provider.
- Ghi audit log.
- Tạo file hoặc report.
- Cập nhật cache.

Hãy chỉ assertion side effect thuộc mục tiêu hoặc rủi ro cần kiểm tra.

### 9.1. Ví dụ callback lặp

Khi cùng event ID được gửi hai lần, có thể cần kiểm tra:
- Payment ledger chỉ có một giao dịch logic.
- Ticket service chỉ phát hành một vé.
- Response callback theo contract.
- Event duplicate không gây side effect lặp.
- Audit/trace thể hiện được event đã được xử lý idempotent.

### 9.2. Tránh kiểm tra quá nhiều tương tác nội bộ

Nếu test nghiệp vụ chỉ cần chứng minh “khách nhận được một vé sau thanh toán thành công”, không nhất thiết assert mọi lời gọi hàm nội bộ theo thứ tự cụ thể. Điều đó làm test gắn chặt implementation.

Tuy nhiên, nếu mục tiêu là kiểm tra integration contract — ví dụ application phải gửi đúng amount và currency cho payment gateway — thì assertion tương tác là phù hợp.

## 10. Assertion cho lỗi và negative testing

Một test kiểm tra dữ liệu sai hoặc hành động không được phép cần xác minh nhiều hơn “có exception”.

### 10.1. Những điều cần kiểm tra

- Loại/mã lỗi theo contract.
- Field hoặc điều kiện gây lỗi.
- HTTP status hoặc result type.
- Không có dữ liệu sai được lưu.
- Không phát sinh side effect trái phép.
- Dữ liệu hợp lệ trước đó không bị thay đổi.
- Không lộ stack trace/secret/thông tin nội bộ.
- Request hợp lệ tiếp theo vẫn hoạt động nếu đó là yêu cầu.

### 10.2. Ví dụ từ chối số lượng vé ngoài giới hạn

~~~typescript
expect(response.status).toBe(400);
expect(response.body.code).toBe("INVALID_QUANTITY");
expect(response.body.field).toBe("quantity");

expect(await orderRepository.findByRequestId(requestId)).toBeUndefined();
expect(await ticketRepository.countByRequestId(requestId)).toBe(0);
~~~

Các assertion này kiểm tra cả response và việc không tạo order/ticket. Nếu contract dùng status hoặc error code khác, phải thay theo đặc tả thật.

### 10.3. Kiểm tra exception cụ thể

Không nên chỉ viết:
~~~typescript
expect(() => parseQuantity("many")).toThrow();
~~~

Nếu parser phải ném ValidationError với field quantity, hãy kiểm tra đúng loại và metadata ổn định. Tránh phụ thuộc toàn bộ stack trace hoặc message nội bộ nếu không phải contract.

## 11. Assertion bất đồng bộ và kết quả eventual

Nhiều hệ thống xử lý qua queue, event hoặc background worker. Kết quả không xuất hiện ngay sau khi request trả về.

Một assertion tức thời như expect(ticket).toBeDefined() ngay sau khi gửi callback có thể fail dù hệ thống vẫn hoạt động đúng và ticket được tạo sau đó. Ngược lại, đợi một khoảng sleep dài rồi thấy ticket không đảm bảo test có thể tái hiện ổn định.

### 11.1. Dùng điều kiện chờ có giới hạn

Có thể chờ đến khi:
- Event được consumer xử lý.
- Order chuyển trạng thái.
- Ticket xuất hiện.
- Queue đạt điều kiện rỗng hoặc có acknowledgement.
- Một trạng thái cuối được quan sát qua API.

Cần có:
- Timeout tối đa.
- Khoảng polling phù hợp.
- Điều kiện dừng rõ.
- Thông tin actual state khi timeout.

Ví dụ pseudo-code:

~~~typescript
async function waitUntil<T>(
  read: () => Promise<T>,
  predicate: (value: T) => boolean,
  timeoutMs: number
): Promise<T> {
  const deadline = Date.now() + timeoutMs;

  while (Date.now() < deadline) {
    const value = await read();
    if (predicate(value)) return value;
    await new Promise(resolve => setTimeout(resolve, 100));
  }

  const lastValue = await read();
  throw new Error(
    "Timed out after " + timeoutMs + "ms; last observed value: " +
    JSON.stringify(lastValue)
  );
}
~~~

Trong test cần thời gian xác định, có thể dùng clock được điều khiển thay Date.now. Timeout phải dựa trên SLA hoặc đặc tính môi trường, không đặt quá ngắn khiến test chập chờn.

### 11.2. Phân biệt eventual success và latency requirement

Nếu requirement chỉ nói event cuối cùng phải được xử lý trong thời hạn tối đa, assertion có thể chờ trạng thái đến trước deadline.

Nếu requirement có latency cụ thể, cần đo thời gian từ mốc bắt đầu tới observation và assertion cả trạng thái lẫn ngưỡng thời gian. Không biến một test functional thành performance test bằng cách thêm ngưỡng tùy ý.

## 12. Assertion cho thời gian và số liệu

### 12.1. Timestamp

Xác định:
- Clock nào có thẩm quyền?
- Timezone/offset nào được dùng?
- Mốc có bao gồm hay không?
- Có tolerance do scheduler hoặc network không?
- So sánh tuyệt đối hay quan hệ trước/sau?

Ví dụ hold có expiresAt:
- Expected: đúng heldAt + duration theo clock server.
- Actual: timestamp trả về và trạng thái hold.
- Assertion: expiresAt bằng giá trị kỳ vọng theo đơn vị/precision contract; trước expiry hold còn hiệu lực; sau expiry không còn active sau khi worker xử lý.

### 12.2. Floating point và tolerance

Nếu phép tính dùng floating point, không so sánh exact khi sai số biểu diễn được phép. Nhưng tolerance phải:
- Có lý do kỹ thuật hoặc yêu cầu đo.
- Nhỏ hơn mức sai lệch nghiệp vụ có thể chấp nhận.
- Được ghi rõ trong test.
- Không dùng thay thế cho quy tắc tiền tệ chính xác.

### 12.3. Phần trăm, thống kê và hiệu năng

Với test hiệu năng:
- Xác định sample size và thời gian đo.
- Chọn percentile (ví dụ p95) theo SLA.
- Xác định tải và môi trường.
- Ghi ngưỡng và confidence/variability nếu cần.
- Tránh kết luận từ một request đơn lẻ.

Assertion cần phù hợp phương pháp đo. Một giá trị trung bình đạt SLA có thể che p95/p99 rất xấu.

## 13. Assertion cho collection, object và schema

### 13.1. Collection

Có thể kiểm tra:
- Số phần tử.
- Membership.
- Uniqueness.
- Không có phần tử ngoài phạm vi.
- Thứ tự nếu contract quy định.
- Tập con hoặc tập chính xác.

Ví dụ:
~~~typescript
expect(tickets).toHaveLength(1);
expect(tickets.map(ticket => ticket.seatId)).toEqual(["A12"]);
expect(new Set(tickets.map(ticket => ticket.id)).size).toBe(tickets.length);
~~~

### 13.2. Object và schema

Có thể kiểm tra:
- Field bắt buộc tồn tại.
- Kiểu và format.
- Field nhạy cảm không xuất hiện.
- Enum nằm trong miền.
- Quan hệ giữa field.
- Giá trị quan trọng chính xác.

Không nhất thiết snapshot toàn bộ object nếu nhiều field động hoặc nội bộ không thuộc contract. Chọn assertion trên phần semantics cần chứng minh.

### 13.3. Snapshot testing

Snapshot có thể hữu ích cho output ổn định, ví dụ cấu trúc tài liệu hoặc component UI. Nhưng snapshot lớn có thể tạo nhiều thay đổi khó review và dễ được cập nhật máy móc mà không đánh giá expected behavior.

Nếu dùng snapshot:
- Giữ phạm vi nhỏ và có ý nghĩa.
- Loại bỏ timestamp/ID ngẫu nhiên theo cách có kiểm soát.
- Review diff như một thay đổi yêu cầu.
- Không cập nhật snapshot chỉ để làm test pass.
- Bổ sung assertion ngữ nghĩa cho hành vi quan trọng.

## 14. Chia assertion để khoanh vùng failure

Một test có thể cần nhiều assertion. Cách tổ chức ảnh hưởng khả năng chẩn đoán.

### 14.1. Một assertion lớn

Ví dụ:
~~~typescript
expect(order).toMatchObject({
  status: "PAID",
  amount: 250000,
  currency: "VND",
  ticketCount: 1
});
~~~

Ưu điểm là ngắn gọn. Tuy nhiên, tùy framework, diff có thể cho biết nhiều field sai cùng lúc hoặc dừng ở lỗi đầu tiên.

### 14.2. Nhiều assertion có tên ý nghĩa

~~~typescript
expect(order.status).toBe("PAID");
expect(order.amount).toBe(250000);
expect(order.currency).toBe("VND");
expect(tickets).toHaveLength(1);
expect(tickets[0].orderId).toBe(order.id);
~~~

Cách này giúp biết điều kiện nào fail. Nhưng nếu framework dừng ngay ở assertion đầu tiên, các assertion sau có thể không chạy. Có thể dùng grouped/soft assertions khi framework hỗ trợ và khi việc thu nhiều failure không gây side effect hoặc che giấu lỗi setup.

### 14.3. Không tách đến mức mất ý nghĩa

Một test không cần assert từng getter hoặc field nội bộ. Hãy nhóm theo mục tiêu nghiệp vụ và tạo test riêng khi:
- Quy tắc có thể fail độc lập.
- Điều kiện setup khác nhau.
- Owner/risk khác nhau.
- Một failure không nên ngăn thu bằng chứng cho mục tiêu khác.

## 15. Tránh false positive và false negative

### 15.1. False positive

Test pass dù sản phẩm sai. Nguyên nhân:
- Assertion quá rộng (toBeTruthy).
- Chỉ kiểm tra status 2xx.
- Expected result lấy từ actual result.
- Không kiểm tra side effect.
- Test dùng dữ liệu không kích hoạt nhánh cần thử.
- Assertion bị bỏ qua hoặc test không chờ async.
- Catch exception rồi không assert.

### 15.2. False negative

Test fail dù sản phẩm đáp ứng yêu cầu. Nguyên nhân:
- Assert chi tiết implementation không thuộc contract.
- So sánh thứ tự không được đảm bảo.
- Timestamp không có tolerance phù hợp.
- Test phụ thuộc environment hoặc dữ liệu cũ.
- Snapshot chứa ID/time động.
- Assertion quá chặt vào câu chữ dịch được.

### 15.3. Cách review

Hỏi:
- Nếu sản phẩm có defect quan trọng, assertion này có fail không?
- Nếu sản phẩm đúng nhưng implementation đổi, assertion có còn pass không?
- Expected result có độc lập với implementation không?
- Test có thực sự kích hoạt điều kiện?
- Có quan sát đủ lớp cần thiết không?
- Failure message có cho biết điều gì sai?

## 16. Quan sát và lưu bằng chứng

Assertion là kết luận; observation và evidence giúp hiểu kết luận đó.

Bằng chứng có thể gồm:
- Request/response đã lọc secret.
- Correlation ID và event ID.
- State trước/sau.
- Log hoặc trace.
- Screenshot/video khi UI là đối tượng kiểm thử.
- Query/report có kiểm soát.
- Build, environment, config và execution ID.

### 16.1. Ghi evidence có chọn lọc

Không cần lưu toàn bộ database dump cho mọi test. Thu bằng chứng đủ để:
- Tái hiện failure.
- Xác định dữ liệu liên quan.
- Đối chiếu expected/actual.
- Phân biệt product defect với environment/test issue.

### 16.2. Bảo vệ thông tin nhạy cảm

- Không in password, token, secret hoặc dữ liệu thanh toán.
- Mask thông tin cá nhân trong log/screenshot.
- Giới hạn quyền đọc artifact.
- Dùng retention policy.
- Giữ correlation ID nhưng tránh dùng dữ liệu cá nhân làm ID.

## 17. Assertion và khả năng bảo trì test

Assertion nên ổn định trước những thay đổi không ảnh hưởng hành vi yêu cầu.

### 17.1. Assert contract, không assert implementation detail

Ưu tiên:
- Public API behavior.
- Business state.
- User-visible result.
- Invariant và side effect được yêu cầu.

Cẩn thận với:
- Tên private method.
- Thứ tự gọi hàm nội bộ không được cam kết.
- Cấu trúc object nội bộ có thể refactor.
- Số lượng query DB nếu không phải yêu cầu hiệu năng.
- Câu chữ log không phải contract.

Có những test ở cấp unit cần kiểm tra interaction nội bộ để xác minh orchestration; điều đó phù hợp khi interaction chính là mục tiêu. Vấn đề là không biến mọi test thành kiểm tra implementation.

### 17.2. Helper assertion

Có thể tạo helper cho quy tắc dùng lại:

~~~typescript
function expectExactlyOneActiveHold(
  holds: Hold[],
  showId: string,
  seatId: string,
  now: number
): void {
  const active = holds.filter(
    hold => hold.showId === showId &&
      hold.seatId === seatId &&
      hold.expiresAt > now
  );

  expect(active).toHaveLength(1);
}
~~~

Helper cần:
- Tên thể hiện quy tắc.
- Tham số đủ để chẩn đoán.
- Failure message giữ context.
- Không ẩn setup hoặc thay đổi state.
- Có test cho chính helper nếu logic phức tạp.

Truyền now từ cùng clock/test fixture đang dùng trong kịch bản để helper không phụ thuộc đồng hồ máy thật.

## 18. Ví dụ hoàn chỉnh: giữ ghế và callback thanh toán

### 18.1. Test giữ ghế đang được giữ

**Requirement:** một ghế không có hai hold còn hiệu lực cùng lúc.

**Setup:**
- S-101 đang mở bán.
- A12 được H1 giữ đến thời điểm T-expiry.
- H2 có quyền đặt vé.
- Thời gian quan sát nhỏ hơn T-expiry.

**Action:** H2 gửi yêu cầu giữ A12.

**Assertions:**
1. API trả status/code theo contract từ chối xung đột.
2. Không có hold mới thuộc H2.
3. Hold của H1 vẫn còn hiệu lực.
4. Có đúng một hold còn hiệu lực cho S-101/A12.
5. Không có order/payment side effect cho request H2.

Failure message nên nêu show, seat, customer, expected/actual count và execution ID.

### 18.2. Test callback thanh toán được gửi lặp

**Requirement:** xử lý callback idempotent theo event ID.

**Setup:** order O-200 PENDING, chưa có payment thành công/ticket; event EVT-9001 hợp lệ.

**Action:** gửi callback thành công hai lần với cùng event ID và payload.

**Assertions:**
1. Order cuối cùng PAID theo state model.
2. Có đúng một payment logic cho reference.
3. Có đúng một ticket cho order.
4. Amount/currency khớp order.
5. Callback lặp không tạo side effect mới.
6. Trace/audit cho phép xác định event duplicate.

Không assert một response code cố định nếu contract cho phép nhiều response hợp lệ cho lần callback lặp. Hãy assert semantics idempotency và response contract đã được xác nhận.

## 19. Quy trình thiết kế assertion và checklist review

### 19.1. Quy trình

1. Đọc requirement, acceptance criteria và risk.
2. Viết expected behavior bằng ngôn ngữ nghiệp vụ.
3. Chọn observation và oracle.
4. Xác định state, side effect và invariant cần kiểm tra.
5. Chọn phép so sánh phù hợp.
6. Viết assertion có tên/message rõ.
7. Chạy test với dữ liệu đúng và dữ liệu cố ý sai để kiểm tra assertion có phát hiện defect.
8. Review false positive/false negative.
9. Lưu evidence cần thiết và execution context.

### 19.2. Checklist

**Test basis và oracle**
- [ ] Assertion có liên kết với requirement/risk/contract?
- [ ] Expected result được xác định độc lập với actual result?
- [ ] Observation là nguồn đủ tin cậy?
- [ ] Điều kiện nghiệp vụ và trạng thái trung gian được làm rõ?

**Độ cụ thể**
- [ ] Kiểm tra đúng giá trị/code/state cần thiết?
- [ ] Không chỉ dùng truthy/non-null/status chung?
- [ ] Có kiểm tra side effect và invariant quan trọng?
- [ ] Collection/order/tolerance theo đúng contract?
- [ ] Async assertion chờ condition với timeout rõ?

**Chẩn đoán**
- [ ] Failure message nói expected và actual?
- [ ] Có ID dữ liệu, test và execution cần thiết?
- [ ] Không chứa secret hoặc dữ liệu nhạy cảm?
- [ ] Có thể xác định assertion nào fail mà không đọc toàn bộ implementation?

**Bảo trì**
- [ ] Assertion kiểm tra contract thay vì chi tiết nội bộ không ổn định?
- [ ] Không phụ thuộc thứ tự hoặc timestamp không được bảo đảm?
- [ ] Helper assertion có tên và semantics rõ?
- [ ] Test có thể fail khi cố ý đưa vào defect tương ứng?

## 20. Bài tập thực hành

### Tình huống

Một test thanh toán hiện tại chỉ có:

~~~typescript
expect(response.ok).toBeTruthy();
~~~

Trong khi requirement quy định:
- Order phải được chuyển sang PAID sau callback hợp lệ.
- Payment amount/currency phải khớp order.
- Chỉ phát hành một ticket cho mỗi ghế.
- Callback gửi lặp cùng event ID không tạo payment/ticket trùng.
- Callback không hợp lệ không làm thay đổi order.

**Yêu cầu:**
1. Chỉ ra vì sao assertion hiện tại quá yếu.
2. Đề xuất các observation và oracle.
3. Viết assertion cho callback thành công.
4. Viết assertion cho callback lặp.
5. Viết assertion cho callback sai chữ ký.
6. Đề xuất failure message có expected, actual và execution context.
7. Nêu evidence cần giữ và thông tin nhạy cảm cần loại bỏ.

### Gợi ý lời giải

Với callback thành công:
- Kiểm tra status/code theo contract.
- Order O-200 chuyển PAID.
- Payment reference có đúng amount và currency.
- Ticket count cho order/seat bằng 1.
- Ticket liên kết đúng order.
- Không có payment/ticket trùng.

Với callback lặp:
- Gửi cùng event ID hai lần.
- Chờ workflow hoàn tất.
- Kiểm tra chỉ một payment logic và một ticket.
- Không giả định response lần hai phải giống response lần đầu nếu contract quy định response duplicate riêng.

Với callback sai chữ ký:
- Kiểm tra request bị từ chối theo contract.
- Order vẫn PENDING.
- Không tạo payment/ticket.
- Không tiết lộ secret hoặc thông tin xác thực trong response/log.

Failure message có thể nêu: O-200 expected exactly one ticket for seat A12; actual=2; event=EVT-9001; run=RUN-042. Bằng chứng lưu request ID, event ID, response đã lọc, state trước/sau và correlation ID.

## 21. Ghi nhớ

**Assertion tốt vừa kết luận đúng/sai, vừa giúp người đọc hiểu vì sao test thất bại.** Hãy bắt đầu từ hành vi và oracle, chọn observation phù hợp, so sánh đúng semantics và kiểm tra cả state/side effect khi rủi ro yêu cầu. Thông điệp failure nên chỉ rõ expected, actual và ngữ cảnh; tránh truthy check, status chung hoặc chi tiết implementation không thuộc contract.

Với workflow bất đồng bộ, hãy chờ điều kiện có giới hạn thay vì sleep tùy ý. Với số liệu và thời gian, chọn equality/tolerance theo yêu cầu. Với collection và object, kiểm tra membership, uniqueness và field có ý nghĩa; chỉ kiểm tra thứ tự hoặc snapshot khi contract cần. Thu evidence đủ để tái hiện nhưng không làm lộ secret.

Trước khi hoàn tất test, hãy hỏi: **“Nếu assertion này fail, người khác có biết quy tắc nào bị vi phạm, giá trị mong đợi là gì, thực tế ra sao và cần xem bằng chứng nào để tìm nguyên nhân không?”**
