# Đối tượng kiểm thử: hàm, thành phần, dịch vụ, hệ thống hoặc sản phẩm

> **Chương:** Đối tượng và căn cứ  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm, từ error, defect, failure, verification và validation đến cấp độ, loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá bao phủ theo rủi ro.

## 1. Vì sao phải xác định đúng đối tượng kiểm thử?

Giả sử bạn phụ trách kiểm thử tính năng **đặt vé xem phim**. Khi khách chọn hai vé và mã giảm giá, nhóm phát triển thông báo: “Hàm tính tiền đã có 100% test pass”. Tuy nhiên, người dùng vẫn có thể bị tính tiền sai nếu dịch vụ đặt vé gửi nhầm số lượng, hệ thống thanh toán làm tròn khác quy tắc, hoặc giao diện hiển thị giá trước khuyến mãi nhưng thu giá sau khuyến mãi.

Hàm tính tiền pass là một **bằng chứng có giá trị** cho một phạm vi cụ thể. Nó chưa chứng minh thành phần sử dụng hàm đúng, dịch vụ giao tiếp đúng, hệ thống vận hành đúng hay toàn bộ sản phẩm phù hợp nhu cầu người mua.

Để kiểm thử có ý nghĩa, trước tiên phải trả lời:

1. **Đối tượng nào đang được kiểm tra?** Một hàm, thành phần, dịch vụ, hệ thống hay sản phẩm?
2. **Ranh giới của nó ở đâu?** Những đầu vào/đầu ra, trạng thái và phụ thuộc nào thuộc phạm vi?
3. **Dựa trên căn cứ nào để đánh giá đúng/sai?** Quy tắc tính tiền, giao diện API, hợp đồng, yêu cầu nghiệp vụ, nhu cầu người dùng?
4. **Loại bằng chứng nào cần thu thập?** Giá trị trả về, trạng thái database, HTTP response, giao dịch đối soát, hành trình thực tế?
5. **Điều gì còn nằm ngoài phạm vi?** Những thành phần giả lập, môi trường khác thực tế, kịch bản chưa kiểm tra và rủi ro tồn dư?

Chọn sai đối tượng hoặc mô tả ranh giới mơ hồ có thể dẫn tới hai cực đoan: **test chạy nhiều nhưng bỏ sót rủi ro quan trọng**, hoặc **test quá rộng, chậm và khó xác định nguyên nhân khi fail**.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích khái niệm **đối tượng kiểm thử** (*test object/test item*), **hệ thống đang được kiểm thử** (*system under test — SUT*) và **căn cứ kiểm thử** (*test basis*).
- Phân biệt đối tượng ở phạm vi **hàm, thành phần, dịch vụ, hệ thống, sản phẩm** theo ranh giới, phụ thuộc, oracle và loại failure có thể quan sát.
- Hiểu mối liên hệ nhưng không đánh đồng **đối tượng**, **cấp độ kiểm thử** và **loại kiểm thử**.
- Thiết kế trường hợp kiểm thử và chọn dữ liệu/môi trường phù hợp với phạm vi đã định.
- Kết hợp bằng chứng từ nhiều đối tượng để đánh giá yêu cầu, trải nghiệm người dùng, mức bao phủ và rủi ro.
- Trình bày rõ những gì đã kiểm tra, những gì còn chưa biết và ai cần hành động khi có failure.

## 2. Các khái niệm nền tảng

### 2.1. Đối tượng kiểm thử là gì?

**Đối tượng kiểm thử (test object)** là hiện vật hoặc phần tử được chọn để đánh giá qua một hoạt động kiểm thử. Nó có thể là một hàm, lớp, module, thành phần, dịch vụ, API, cấu hình, tài liệu yêu cầu, hệ thống hoặc sản phẩm. Trong bài này tập trung vào năm phạm vi kỹ thuật và sản phẩm thường gặp.

Một đối tượng kiểm thử không nhất thiết phải là chương trình đang chạy. Ví dụ, **bản thiết kế luồng thanh toán** có thể là đối tượng của hoạt động review tĩnh; **dịch vụ thanh toán đã triển khai** có thể là đối tượng của kiểm thử động.

**Test item** thường chỉ phần tử hoặc phiên bản cụ thể đem kiểm tra, chẳng hạn package thư viện v2.3, bản build `rc-4` hoặc endpoint trong một triển khai. **SUT** là hệ thống hoặc tập hợp phần tử đang được xem là đối tượng trong lần kiểm thử đó. Các thuật ngữ có thể được tổ chức/công cụ dùng hơi khác nhau; trong báo cáo phải nêu **đúng tên, phiên bản và ranh giới thực tế**.

Ví dụ: cùng là `PricingService`, nhưng trong test unit, SUT có thể là một hàm tính giảm giá; trong integration test, SUT là toàn dịch vụ tính giá với database và cache; trong system test, SUT có thể là toàn ứng dụng đặt vé gọi dịch vụ ấy.

### 2.2. Căn cứ kiểm thử là gì?

**Căn cứ kiểm thử (test basis)** là nguồn thông tin dùng để phân tích, thiết kế và xác định kết quả mong đợi của kiểm thử: yêu cầu, acceptance criteria, business rule, API contract, sơ đồ thiết kế, state machine, threat model, user journey, quy định nghiệp vụ hoặc ràng buộc chất lượng.

**Test oracle** là cách xác định kết quả của một lần thử đúng hay sai. Căn cứ có thể dẫn đến oracle, nhưng không đồng nhất với nó. Ví dụ:

- **Căn cứ:** “Tổng tiền vé bằng đơn giá nhân số lượng, sau đó áp dụng chiết khấu hợp lệ theo quy tắc làm tròn.”
- **Oracle:** Với 2 vé giá 120.000 đồng/vé và giảm giá 10% cho toàn đơn, số tiền thanh toán phải là **216.000 đồng**, với giả định không có phí khác.
- **Đối tượng:** Hàm `calculateTotal` hoặc toàn dịch vụ checkout, tùy câu hỏi cần trả lời.
- **Bằng chứng:** Giá trị thực tế, phiên bản mã/build, dữ liệu đầu vào và assertion hoặc đối soát.

Nếu yêu cầu không quy định phí dịch vụ, việc tự giả định “không có phí” chỉ phù hợp khi nêu rõ trong test; trường hợp quy tắc chưa xác định cần làm rõ với nghiệp vụ trước khi coi một kết quả là failure.

### 2.3. Phạm vi, ranh giới và phụ thuộc

Khi xác định đối tượng, hãy viết được câu:

> “Trong lần kiểm thử này, SUT là **[tên + phiên bản]**; chúng tôi điều khiển **[đầu vào/điều kiện]**, quan sát **[đầu ra/trạng thái/tác động]**, dùng **[căn cứ + oracle]**, và các phụ thuộc **[thật/giả lập/bị loại trừ]**.”

Ví dụ:

> “SUT là dịch vụ đặt vé build `rc-4`, chạy trên staging; gửi HTTP request qua API thật, dùng database thử nghiệm, còn cổng thanh toán là sandbox. Oracle gồm mã trạng thái, bản ghi đặt vé, số ghế còn lại và quy tắc một ghế không được bán trùng.”

Nhận định “dịch vụ đặt vé đã pass” chỉ đáng tin khi đi kèm phạm vi đó.

## 3. Năm phạm vi đối tượng kiểm thử thường gặp

| Đối tượng | Ranh giới minh họa | Đầu vào/đầu ra quan sát được | Failure đặc trưng | Giới hạn nếu chỉ thử tại đây |
|---|---|---|---|---|
| **Hàm (function)** | Một hàm/phương thức hoặc đơn vị logic nhỏ. | Tham số, giá trị trả về, exception, tác dụng phụ được kiểm soát. | Sai thuật toán, sai giá trị biên, điều kiện rẽ nhánh. | Chưa chứng minh caller gửi đúng dữ liệu hay tương tác thật. |
| **Thành phần (component)** | Module/thư viện/subsystem nhỏ có trách nhiệm và giao diện rõ. | API nội bộ, trạng thái thành phần, dữ liệu từ dependency được kiểm soát. | Sai phối hợp giữa các hàm, cache/trạng thái sai, sai giao diện module. | Có thể chưa dùng hạ tầng và các thành phần ngoài thực tế. |
| **Dịch vụ (service)** | Một đơn vị cung cấp chức năng qua API/message, có triển khai/cấu hình/phụ thuộc riêng. | HTTP/gRPC/message, database, event, timeout, retry, trạng thái. | Sai hợp đồng API, persistence, phân quyền, retry, giao tiếp với dependency. | Chưa chứng minh luồng xuyên nhiều dịch vụ và trải nghiệm người dùng. |
| **Hệ thống (system)** | Tập thành phần/dịch vụ tích hợp tạo ra chức năng end-to-end. | Hành trình qua API/UI, dữ liệu giữa các dịch vụ, luồng sự kiện, chất lượng vận hành. | Đứt luồng, trạng thái không nhất quán, tích hợp hỏng, lỗi hiệu năng. | Có thể chưa đánh giá đầy đủ sự hữu ích của sản phẩm trong bối cảnh thực. |
| **Sản phẩm (product)** | Giải pháp người dùng/khách hàng trải nghiệm, kể cả quy trình và tương tác dịch vụ hỗ trợ trong phạm vi. | Nhiệm vụ người dùng, kết quả kinh doanh, khả dụng, trợ năng, vận hành thực tế. | Đúng kỹ thuật nhưng không giải quyết nhu cầu, luồng gây hiểu nhầm, thiếu khả năng phục hồi nghiệp vụ. | Việc thử sản phẩm trên mẫu hữu hạn không bảo đảm mọi người dùng/tình huống đều thành công. |

**Không phải lúc nào năm phạm vi cũng xếp thành năm “hộp” lồng nhau hoàn hảo.** Một thành phần có thể là thư viện dùng chung cho nhiều dịch vụ; một dịch vụ có thể đóng vai trò cả hệ thống độc lập đối với khách hàng API; một sản phẩm có thể phụ thuộc nhiều hệ thống nội bộ và đối tác ngoài. Ranh giới do **mục tiêu kiểm thử và kiến trúc thực tế** quyết định.

### 3.1. Đối tượng khác với cấp độ và loại kiểm thử

Ba chiều thường bị nhầm:

| Chiều phân loại | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Đối tượng** | “Ta đang kiểm tra cái gì?” | Hàm tính giá, thành phần giữ ghế, dịch vụ đặt vé, hệ thống bán vé, sản phẩm mua vé. |
| **Cấp độ kiểm thử** | “Ta tổ chức kiểm tra ở phạm vi tích hợp/trách nhiệm nào?” | Component/unit, integration, system, acceptance testing. |
| **Loại/thuộc tính kiểm thử** | “Ta muốn kiểm tra điều gì?” | Chức năng, bảo mật, hiệu năng, độ tin cậy, tương thích, khả dụng, trợ năng. |

Một **dịch vụ** có thể là đối tượng kiểm thử ở cấp component khi thử riêng logic của nó; là một bên trong integration test khi kiểm tra với database hoặc dịch vụ khác; hoặc là hệ thống cần chấp nhận khi khách hàng dùng API độc lập. Tương tự, **security testing** có thể áp dụng cho hàm kiểm tra quyền, endpoint của dịch vụ, hệ thống hoặc sản phẩm.

### 3.2. Kiểm thử tĩnh và động có thể áp dụng ở nhiều phạm vi

- **Tĩnh:** review quy tắc hàm, interface thành phần, OpenAPI contract của dịch vụ, kiến trúc hệ thống, user journey và đặc tả sản phẩm; không cần thực thi code.
- **Động:** chạy function test, component test, API/integration test, system test, usability/acceptance test; quan sát kết quả thực tế.

Kết hợp cả hai giúp tìm vấn đề sớm. Không nên đợi có toàn hệ thống mới phát hiện rằng yêu cầu “giữ ghế trong 10 phút” chưa xác định mốc bắt đầu hoặc hành vi ở thời điểm hết hạn.

## 4. Ví dụ xuyên suốt: nền tảng đặt vé

Giả sử sản phẩm bán vé có các khả năng: tìm suất chiếu, chọn ghế, giữ ghế, tính giá, thanh toán và gửi vé điện tử. Mô hình đơn giản hóa:

```mermaid
flowchart TD
    U["Người mua vé"] --> UI["Web/Mobile UI"]
    UI --> B["Booking API / dịch vụ đặt vé"]
    B --> SEAT["SeatHold Component"]
    B --> PRICE["Pricing Component"]
    B --> DB[("Booking Database")]
    B --> PAY["Payment Service"]
    PAY --> PSP["Cổng thanh toán bên ngoài"]
    B --> MAIL["Ticket Delivery Service"]
    MAIL --> MSG["Email/SMS provider"]
```

Các mũi tên chỉ **quan hệ minh họa**, không biểu diễn chính xác giao thức, thứ tự gọi hoặc kiến trúc bắt buộc.

Từ một quy tắc nghiệp vụ “một ghế chỉ bán cho một đơn hợp lệ” có thể chọn nhiều đối tượng:

1. **Hàm:** `canHoldSeat(status, expiresAt, now)` quyết định ghế còn có thể giữ hay không.
2. **Thành phần:** `SeatHoldComponent` phối hợp kiểm tra trạng thái, giữ chỗ và hết hạn.
3. **Dịch vụ:** `BookingService` tiếp nhận yêu cầu đặt ghế, lưu database, xử lý lỗi và retry.
4. **Hệ thống:** web app cùng booking, payment và ticket delivery thực hiện một giao dịch mua vé trọn vẹn.
5. **Sản phẩm:** khách tìm ghế, hiểu thời gian giữ, thanh toán an toàn, nhận vé và biết xử lý khi thanh toán chập chờn.

Mỗi phạm vi cung cấp **một lát cắt bằng chứng khác nhau**. Để quyết định phát hành, cần chọn kết hợp phù hợp rủi ro chứ không lấy một mức thay thế toàn bộ.

## 5. Đối tượng là hàm: kiểm tra logic nhỏ và chính xác

### 5.1. Ranh giới cần xác định

Hàm có thể thuần túy (*pure function*) hoặc có tác dụng phụ. Với hàm thuần túy, cùng đầu vào tạo cùng đầu ra, không thay đổi trạng thái bên ngoài; test thường nhanh và dễ tái hiện. Với hàm đọc đồng hồ, database hoặc dịch vụ, cần kiểm soát phụ thuộc để kết quả đáng tin.

Ví dụ hàm tính tiền minh họa bằng TypeScript:

```typescript
type PriceInput = {
  unitPrice: number;      // VND, số nguyên không âm
  quantity: number;       // số nguyên dương
  discountPercent: number; // từ 0 đến 100
};

function calculateTotal(input: PriceInput): number {
  const { unitPrice, quantity, discountPercent } = input;
  if (!Number.isInteger(unitPrice) || unitPrice < 0) {
    throw new Error("Invalid unitPrice");
  }
  if (!Number.isInteger(quantity) || quantity <= 0) {
    throw new Error("Invalid quantity");
  }
  if (!Number.isInteger(discountPercent) ||
      discountPercent < 0 || discountPercent > 100) {
    throw new Error("Invalid discountPercent");
  }
  // Quy tắc làm tròn chỉ là một giả định minh họa.
  return Math.round(unitPrice * quantity * (100 - discountPercent) / 100);
}
```

Đây là ví dụ dạy học: giả định không có phí bổ sung, chiết khấu nguyên phần trăm và đầu vào đủ nhỏ để tính toán trong giới hạn số nguyên chính xác của JavaScript. Hệ thống tài chính thực tế cần quy tắc tiền tệ, kiểu số, làm tròn và kiểm soát tràn chính xác theo nghiệp vụ.

### 5.2. Căn cứ và test case

| Test ID | Dữ liệu đầu vào | Expected result | Mục đích |
|---|---|---|---|
| `FN-PRICE-01` | Giá 120.000; số lượng 2; giảm 10%. | **216.000 đồng**. | Luồng hợp lệ có giảm giá. |
| `FN-PRICE-02` | Giá 120.000; số lượng 1; giảm 0%. | **120.000 đồng**. | Giá trị biên không giảm. |
| `FN-PRICE-03` | Giá 120.000; số lượng 1; giảm 100%. | **0 đồng**. | Giá trị biên giảm tối đa theo giả định. |
| `FN-PRICE-04` | Số lượng 0. | Phát sinh lỗi đầu vào theo hợp đồng hàm. | Phân vùng dữ liệu không hợp lệ. |
| `FN-PRICE-05` | Giảm 101%. | Phát sinh lỗi đầu vào. | Giá trị ngoài khoảng. |

Những test trên sử dụng **phân vùng tương đương** và **giá trị biên**. Nếu muốn kiểm tra thêm thuật toán, có thể kiểm tra tính chất (*property*) “với dữ liệu hợp lệ và không thay đổi các tham số khác, tăng mức giảm giá không làm tăng tổng tiền”, nhưng phải thận trọng với tác động của quy tắc làm tròn.

### 5.3. Bằng chứng và giới hạn

- **Bằng chứng tốt:** test ID, đầu vào, assertion, kết quả thực tế, phiên bản code, cách thay thế phụ thuộc nếu có.
- **Lỗi có thể phát hiện:** công thức sai, sai nhánh điều kiện, xử lý input xấu không đúng.
- **Chưa chứng minh:** web gửi đúng mã khuyến mãi, database lưu đúng, payment service thu đúng tiền, người dùng hiểu bảng giá.

Không nên viết “tính năng thanh toán đã pass” chỉ từ test của một hàm tính tiền.

## 6. Đối tượng là thành phần: kiểm tra trách nhiệm và trạng thái nội bộ

**Thành phần** là phần chức năng có giao diện và trách nhiệm được xác định, có thể bao gồm nhiều hàm/lớp và trạng thái. Ranh giới không nhất thiết trùng một thư mục hoặc một class.

Ví dụ: `SeatHoldComponent` nhận yêu cầu giữ ghế, điều khiển trạng thái `AVAILABLE → HELD → SOLD/EXPIRED`, phối hợp lưu trạng thái và xử lý hết hạn. Khi test thành phần này, ta quan tâm **sự phối hợp giữa các hàm và bất biến của thành phần**, ngoài từng hàm đơn lẻ.

### 6.1. Những câu hỏi quan trọng

- Khi hai yêu cầu giữ ghế đến gần như đồng thời, thành phần có đảm bảo **tối đa một lượt giữ hợp lệ** không?
- Nếu một bước cập nhật thất bại, trạng thái có trở về nhất quán không?
- Hết hạn giữ ghế có chuyển trạng thái đúng ở **giá trị biên** không?
- Gọi lại cùng thao tác có tạo trạng thái trùng hoặc mất dữ liệu không?
- Interface của thành phần có thông báo lỗi rõ và ổn định cho caller không?

Ví dụ bảng trạng thái:

| Trạng thái trước | Sự kiện | Trạng thái mong đợi | Ghi chú về oracle |
|---|---|---|---|
| `AVAILABLE` | Giữ chỗ hợp lệ | `HELD` | Có một lượt giữ với người sở hữu và thời hạn rõ. |
| `HELD`, chưa hết hạn | Khách khác yêu cầu giữ | Vẫn `HELD` bởi khách cũ | Không tạo lượt giữ thứ hai. |
| `HELD`, đã hết hạn | Tiến trình xử lý hết hạn | `EXPIRED` hoặc trạng thái theo đặc tả | Phải làm rõ điều kiện cho phép giữ lại. |
| `HELD`, thanh toán hợp lệ | Xác nhận thanh toán | `SOLD` | Không thể bán cho đơn thứ hai. |
| `SOLD` | Yêu cầu giữ mới | Vẫn `SOLD` | Trả lỗi/phản hồi theo hợp đồng. |

**Lưu ý:** Một số kiến trúc dùng `AVAILABLE` sau khi hết hạn thay vì lưu `EXPIRED` như trạng thái chính. Test phải bám **mô hình trạng thái thật được duyệt**, không áp quy ước ví dụ làm chân lý.

### 6.2. Phụ thuộc và test double

Khi test thành phần, có thể dùng:

- **Stub/fake clock:** kiểm soát thời gian nhằm thử trước, đúng và sau lúc hết hạn.
- **Fake repository:** lưu dữ liệu trong bộ nhớ theo interface để kiểm tra logic.
- **Spy/mock:** xác minh thành phần gọi collaborator theo hợp đồng trong trường hợp thực sự cần quan sát tương tác.
- **Database thực trong test:** dùng khi cần kiểm tra ràng buộc dữ liệu, transaction hoặc xử lý đồng thời.

Thay thế phụ thuộc giúp test nhanh và ổn định nhưng tạo **khoảng cách với thực tế**. Fake repository chạy tuần tự có thể không phản ánh transaction isolation; mock không phát hiện lỗi schema hoặc index. Nếu tính nhất quán dữ liệu là rủi ro cao, cần thêm integration test với database đại diện.

## 7. Đối tượng là dịch vụ: hợp đồng, trạng thái bền vững và phụ thuộc

Một **dịch vụ** thường có ranh giới triển khai hoặc cung cấp API/message rõ ràng. Dịch vụ có thể vận hành độc lập, có database, queue, cache và cấu hình riêng. Khi kiểm thử dịch vụ, cần xét cả **contract bên ngoài** và **hành vi bên trong ở mức có thể quan sát**.

Ví dụ `BookingService` nhận yêu cầu:

```http
POST /api/bookings
Content-Type: application/json
Idempotency-Key: booking-req-1001

{
  "showId": "SHOW-01",
  "seatId": "A12",
  "customerId": "C-1001"
}
```

Đây là hợp đồng minh họa; không phải API bắt buộc. Những câu hỏi cần làm rõ từ **căn cứ kiểm thử**:

1. API trả `201 Created`, `200 OK`, `202 Accepted` hay phản hồi nào khi tạo thành công?
2. Nếu ghế đã bị giữ, phản hồi là gì? Có làm rò thông tin người mua khác không?
3. Nếu gửi lại cùng `Idempotency-Key`, dịch vụ có trả kết quả nhất quán và tránh tạo đơn trùng không?
4. Hệ thống xác thực `customerId` ra sao? Có cho phép caller tự nhận danh tính người khác không?
5. Khi database, queue hoặc dịch vụ phụ thuộc mất kết nối, có ghi trạng thái nửa chừng không?
6. Nếu API có phiên bản mới, consumer cũ có tiếp tục hoạt động theo cam kết tương thích không?

### 7.1. Kiểm thử contract và kiểm thử tích hợp

Hai phạm vi bổ sung nhau:

- **Contract testing:** kiểm tra provider/consumer tuân thủ cấu trúc request/response/message và ý nghĩa giao tiếp đã cam kết; có thể dùng schema, consumer-driven contract hoặc ví dụ được duyệt.
- **Integration testing:** kiểm tra các thành phần **tương tác thật trong điều kiện thử**, ví dụ dịch vụ đặt vé với database, message broker hoặc payment sandbox.

Contract pass không chứng minh hệ thống lưu dữ liệu đúng hoặc xử lý retry đồng thời đúng. Integration test với một consumer cũng chưa chứng minh mọi consumer ngoài thực tế đều tương thích. Cần chọn theo thay đổi và rủi ro.

### 7.2. Dịch vụ có thể fail dù các hàm đều pass

| Vấn đề ở cấp dịch vụ | Ví dụ | Bằng chứng cần thu |
|---|---|---|
| Sai mapping dữ liệu | UI gửi `quantity` là 2 nhưng service chuyển thành 1. | Request, response, log được bảo vệ, bản ghi cuối. |
| Sai persistence/transaction | Một ghế được giữ trong hai đơn song song. | Hai request ID, giao dịch, dữ liệu đối soát, test concurrency. |
| Retry gây tác động phụ | Gửi lại yêu cầu tạo hai đơn. | Kết quả retry, idempotency key, số bản ghi. |
| Lỗi phân quyền | Người dùng xem đơn của người khác. | Ma trận role–resource và kết quả API thực tế. |
| Timeout/fallback sai | Service báo thất bại nhưng thực tế giao dịch đã được tạo. | Trace phân tán, trạng thái bên ngoài và khả năng truy vấn lại. |
| Sai API contract | Thay tên trường JSON làm consumer không parse được. | Kết quả contract test và consumer integration. |

### 7.3. Môi trường kiểm thử dịch vụ

Ghi rõ:

- Build/container image, API version và cấu hình feature flag.
- Database test: loại DB, schema/migration, dữ liệu ban đầu và isolation.
- Queue/cache/service discovery và đặc tính retry thực hoặc giả lập.
- Dịch vụ ngoài: thật, sandbox, mock, hoặc fault injection.
- Xác thực: token thử nghiệm, vai trò và thời hạn; không dùng bí mật thật trong báo cáo.
- Điều kiện hạ tầng: timeout, giới hạn kết nối, vùng mạng, tài nguyên.

Một test chạy trong môi trường sandbox chỉ hỗ trợ kết luận trong **những điều kiện tương ứng**; cần làm rõ điều gì vẫn chưa được chứng minh về production.

## 8. Đối tượng là hệ thống: luồng chức năng qua nhiều thành phần

Ở cấp hệ thống, ta xem **tập thành phần phối hợp** tạo ra hành vi cần thiết. Đối tượng có thể là ứng dụng bán vé gồm UI, booking, payment và ticket delivery chạy chung trong môi trường tích hợp.

### 8.1. Kịch bản end-to-end

```gherkin
Feature: Mua vé thành công

  Scenario: Khách mua một ghế còn trống
    Given suất chiếu SHOW-01 còn ghế A12
    And khách C-1001 đã đăng nhập hợp lệ
    When khách chọn ghế A12 và tiếp tục thanh toán
    And cổng thanh toán thử nghiệm xác nhận giao dịch thành công
    Then đơn hàng có trạng thái thanh toán thành công
    And ghế A12 không còn được bán cho đơn khác
    And khách được cấp một vé hợp lệ theo quy tắc nghiệp vụ
    And số tiền trên đơn, thanh toán và biên nhận nhất quán
```

Một test UI báo “Thanh toán thành công” chưa đủ nếu thanh toán thật thất bại, vé chưa được phát hành hoặc database còn mở ghế. Oracle hệ thống nên kiểm tra **kết quả qua nhiều lớp** và có khả năng đối soát độc lập.

### 8.2. Lỗi chỉ lộ khi ghép các thành phần

- Hàm tính giá đúng nhưng checkout gửi **sai currency** cho payment service.
- Booking service ghi đơn thành công, nhưng event cấp vé bị mất khi broker restart.
- API đáp ứng hợp đồng, nhưng proxy/gateway giới hạn kích thước request nhỏ hơn yêu cầu.
- Các dịch vụ riêng lẻ kiểm tra phân quyền, nhưng luồng qua gateway bỏ sót một điểm truy cập.
- Component xử lý timeout đúng khi thử đơn lẻ, nhưng hệ thống retry theo tầng khiến một sự kiện bị xử lý nhiều lần.
- Service xử lý dữ liệu hợp lệ, nhưng tương tác với UI làm mất nội dung tiếng Việt hoặc định dạng múi giờ.

Các failure này yêu cầu hiểu luồng **từ đầu đến cuối** và phụ thuộc thực tế, khó phát hiện nếu chỉ chạy test nhỏ được cô lập.

### 8.3. Kiểm thử hệ thống không chỉ là kiểm thử chức năng

Ngoài happy path, cần xem các thuộc tính có rủi ro:

| Thuộc tính | Câu hỏi ở cấp hệ thống | Ví dụ bằng chứng |
|---|---|---|
| Hiệu năng | Ở mức tải đại diện, giao dịch có đáp ứng độ trễ và tỷ lệ lỗi đã cam kết? | p95, thông lượng, tỷ lệ lỗi, cấu hình tải và hạ tầng. |
| Bảo mật | Có truy cập trái phép dữ liệu hoặc vượt quyền qua nhiều dịch vụ? | Kết quả ma trận phân quyền, kiểm tra phiên và token. |
| Độ tin cậy | Khi mất kết nối bên thứ ba, hệ thống khôi phục mà không trùng giao dịch? | Fault-injection, retry, đối soát và log. |
| Tương thích | Luồng hoạt động trên trình duyệt/thiết bị được hỗ trợ? | Ma trận trình duyệt, phiên bản và kết quả chạy. |
| Quan sát vận hành | Có phát hiện sớm giao dịch bị treo, mất event hoặc sai lệch dữ liệu? | Metric, trace, cảnh báo và bài diễn tập ứng phó. |
| Khôi phục | Có thể rollback hoặc sửa dữ liệu sau failure theo kế hoạch không? | Thử rollback, đối soát và quy trình phục hồi. |

Không nên tuyên bố “đạt p95” mà không ghi **mức tải, khoảng thời gian, môi trường và phương pháp đo**. Kiểm thử hệ thống cũng không thể đại diện cho mọi trạng thái sản xuất.

## 9. Đối tượng là sản phẩm: phù hợp nhu cầu và bối cảnh thực tế

**Sản phẩm** hướng đến giá trị người dùng/khách hàng. Phạm vi này có thể bao gồm phần mềm, thông báo, quy trình hỗ trợ, điều khoản, thao tác của nhân viên và dịch vụ ngoài khi chúng tạo thành trải nghiệm được hứa hẹn.

Ví dụ, hệ thống đặt vé có thể tạo đúng vé, nhưng sản phẩm vẫn không đáp ứng mục đích sử dụng nếu:

- Người mua không biết ghế mới **được giữ**, chưa thanh toán.
- Email chứa mã vé nhưng liên kết mở sai trên điện thoại thông dụng.
- Người dùng không thể tra cứu kết quả khi mạng mất ở bước thanh toán.
- Cách xử lý hủy/đổi vé không khớp chính sách hiển thị cho khách.
- Thông báo lỗi khó hiểu đối với người dùng mục tiêu hoặc không đáp ứng nhu cầu trợ năng.

Đây là các câu hỏi **validation** về mức phù hợp mục đích sử dụng, có thể đồng thời chứa yêu cầu kỹ thuật cần verification.

### 9.1. Ví dụ một phiên thử tác vụ

**Nhiệm vụ:** “Hãy mua một vé ghế A12 cho suất chiếu tối nay và kiểm tra xem bạn đã mua thành công hay chưa.”

Người điều phối quan sát:

- Người tham gia có tìm đúng ghế và hiểu tình trạng giữ chỗ?
- Có hoàn tất thanh toán mà không cần hướng dẫn trực tiếp?
- Sau khi có lỗi mạng, có biết trạng thái giao dịch và cách tiếp tục an toàn?
- Có tìm thấy mã vé và hướng dẫn sử dụng?
- Các hạn chế trên thiết bị, ngôn ngữ, khả năng tiếp cận có làm người dùng không hoàn thành nhiệm vụ?

Ghi bằng chứng như bước đi của người tham gia, thời điểm mắc kẹt, cách diễn giải thông báo, việc hoàn thành nhiệm vụ và giới hạn của mẫu. **Quan sát trên nhóm nhỏ không phải tỷ lệ thành công của toàn bộ người dùng**. Nếu cần đo hiệu quả ở quy mô lớn, phải thiết kế phép đo và mẫu phù hợp, tránh quy kết nguyên nhân từ chỉ số thay đổi đơn lẻ.

### 9.2. Sản phẩm không phải “system test đặt tên khác”

System test chủ yếu xác nhận **hành vi hệ thống tích hợp** theo yêu cầu. Product validation xem xét **giải pháp có dùng được, hữu ích, dễ hiểu và phù hợp quy trình thật hay không**. Hai việc có vùng giao nhau; một thử nghiệm chấp nhận thực tế có thể hỗ trợ cả hai nếu tiêu chí và bằng chứng được mô tả rõ.

Ví dụ: yêu cầu UI “hiển thị chữ *Đang giữ chỗ*” có thể pass bằng UI test; nhưng người dùng vẫn nhầm đó là vé đã mua. Khi ấy hệ thống **đúng đặc tả hiện có**, song sản phẩm có thể cần sửa nội dung và luồng để đáp ứng nhu cầu. Phản hồi validation cần được chuyển thành acceptance criteria mới và được verification trong vòng sau.

## 10. Chuyển ranh giới đối tượng thành kế hoạch kiểm thử

### 10.1. Sáu câu hỏi thiết kế cho mọi đối tượng

Trước khi viết test case, hãy điền:

1. **What — Cái gì?** Đối tượng, phiên bản, trách nhiệm, hành vi hoặc thuộc tính cần đánh giá.
2. **Why — Vì sao?** Yêu cầu, lỗi từng gặp, hậu quả nếu sai và rủi ro cần giảm.
3. **Boundary — Ranh giới?** Thành phần nằm trong SUT; caller, database, cổng thanh toán, người dùng nào nằm ngoài.
4. **Oracle — Đúng/sai dựa trên gì?** Quy tắc, ví dụ tính toán, invariant, hợp đồng hoặc mục tiêu tác vụ.
5. **How — Bằng cách nào?** Review, test tĩnh/động, cấp độ/loại test, dữ liệu, môi trường, thủ công/tự động.
6. **Evidence — Lưu gì?** Actual/expected, kết quả, build, môi trường, log, defect, coverage và điểm chưa biết.

Nếu thiếu căn cứ, đừng tự điền expected result từ cách chương trình hiện đang chạy. Việc hỏi lại product owner/kiến trúc sư và làm rõ tiêu chí là một hoạt động chất lượng hữu ích.

### 10.2. Ma trận đối tượng và chiến lược kiểm thử

| Phạm vi | Test basis chính | Kỹ thuật thường có ích | Môi trường/đầu vào | Tự động hay thủ công? |
|---|---|---|---|---|
| Hàm | Thuật toán, contract hàm, business rule. | Phân vùng tương đương, giá trị biên, bảng quyết định, property test. | Dữ liệu nhỏ, phụ thuộc kiểm soát; đồng hồ giả nếu cần. | Ưu tiên tự động hóa các quy tắc ổn định. |
| Thành phần | Interface, state machine, invariants, thiết kế. | State transition, kiểm thử kết hợp, thử lỗi phụ thuộc. | Fake/stub phù hợp hoặc repository thật khi rủi ro yêu cầu. | Chủ yếu tự động, kết hợp review. |
| Dịch vụ | API/event contract, schema, phân quyền, SLO, quy tắc giao dịch. | API/contract/integration, retry, fault injection, security. | Service deployment, DB/queue, sandbox/real dependencies có kiểm soát. | Tự động hóa hồi quy và contract; khám phá khi cần. |
| Hệ thống | Yêu cầu hệ thống, hành trình liên dịch vụ, thuộc tính chất lượng. | End-to-end, security, performance, resilience, compatibility. | Môi trường tích hợp gần thực tế, dữ liệu và các tác nhân đại diện. | Kết hợp tự động với kiểm thử thủ công có mục đích. |
| Sản phẩm | Nhu cầu người dùng, acceptance criteria, user journey, quy trình vận hành. | UAT, thử tác vụ, usability, accessibility, pilot/observability. | Người dùng/nghiệp vụ đại diện, thiết bị và ngữ cảnh sử dụng. | Quan sát thủ công có thiết kế; tự động hóa chỉ số/tiêu chí ổn định khi phù hợp. |

Không nên dùng bảng như quy tắc cứng. Ví dụ bảo mật có thể cần test **ngay ở hàm** xác thực token; performance có thể đo ở một component; usability có thể bắt đầu từ prototype trước khi có sản phẩm chạy.

### 10.3. Mô hình chọn điểm kiểm thử

```mermaid
flowchart TD
    A["Xác định yêu cầu và rủi ro"] --> B["Mô tả failure/hậu quả cần phát hiện"]
    B --> C{"Quan sát được ở ranh giới nhỏ nào?"}
    C -->|Hàm/thành phần| D["Test logic, invariant, trạng thái"]
    C -->|API/dịch vụ| E["Test contract, persistence, retry, phân quyền"]
    C -->|Liên dịch vụ| F["Test hệ thống, E2E, thuộc tính phi chức năng"]
    C -->|Hành trình thực tế| G["Thử tác vụ/UAT/pilot sản phẩm"]
    D --> H["Đánh giá bằng chứng và khoảng trống"]
    E --> H
    F --> H
    G --> H
    H --> I{"Đủ bằng chứng theo rủi ro?"}
    I -->|Chưa| J["Bổ sung phạm vi hoặc điều kiện kiểm thử"]
    J --> C
    I -->|Có| K["Báo cáo kết luận có giới hạn"]
```

**Nguyên tắc thực hành:** tìm phạm vi **nhỏ nhất đủ quan sát được failure cần phát hiện** để có phản hồi nhanh, rồi bổ sung bằng chứng ở ranh giới lớn hơn nếu rủi ro liên quan giao tiếp, hạ tầng hoặc trải nghiệm. Không phải mọi yêu cầu đều cần một test ở cả năm phạm vi.

## 11. Dữ liệu và môi trường thay đổi khi phạm vi lớn lên

### 11.1. Dữ liệu cần đại diện cho điều kiện gây failure

| Đối tượng | Dữ liệu thường cần | Sai lầm dễ gặp |
|---|---|---|
| Hàm | Giá trị hợp lệ/không hợp lệ, biên, tổ hợp tham số. | Chỉ dùng một bộ giá trị trung bình. |
| Thành phần | Chuỗi trạng thái, trạng thái có từ trước, dữ liệu hết hạn, lỗi phụ thuộc. | Không reset state, test phụ thuộc lần chạy trước. |
| Dịch vụ | Request ID, idempotency key, tài khoản/role, dữ liệu DB, message/event. | Dùng mock che mất ràng buộc DB hoặc retry. |
| Hệ thống | Đơn hàng qua nhiều thành phần, dữ liệu đồng bộ giữa dịch vụ, trạng thái đối tác. | Chỉ kiểm tra giao diện mà không đối soát kết quả cuối. |
| Sản phẩm | Người dùng đại diện, nhiệm vụ thực tế, bối cảnh, thiết bị và điều kiện truy cập. | Chọn người thử không đại diện rồi suy rộng cho toàn bộ người dùng. |

Dữ liệu cần có thể **tái tạo, cô lập và dọn sạch**. Với trường hợp đồng thời hoặc bất đồng bộ, phải ghi các ID tương quan, thời điểm và số lần thử. Khi kiểm tra luồng thanh toán, ưu tiên tài khoản và dữ liệu giả lập được phép; không đưa thông tin thẻ, token hoặc dữ liệu cá nhân vào log chia sẻ.

### 11.2. Mức độ giống production là một lựa chọn theo rủi ro

Không thể và không cần sao chép production cho mọi unit test. Nhưng khi đối tượng là dịch vụ/hệ thống cần xác minh transaction, queue, hạ tầng, tải hoặc security, môi trường quá khác thực tế có thể khiến kết luận yếu.

Một báo cáo tốt nêu rõ:

- Build/commit và feature flags thực sự đã kiểm tra.
- Phiên bản database, cấu hình queue và điểm khác production có liên quan.
- Phụ thuộc nào là mock, stub, sandbox hoặc dịch vụ thật.
- Dữ liệu thử có phản ánh trạng thái giao dịch, lịch sử, lưu lượng và quyền truy cập không.
- Những loại failure chưa thể đánh giá vì môi trường hoặc quyền truy cập hạn chế.

**Blocked** do môi trường không phải pass hoặc fail của sản phẩm; đó là **khoảng trống bằng chứng** cần xử lý theo rủi ro.

## 12. Dùng nhiều đối tượng để phân tích một failure

Giả sử người mua được thông báo **“Thanh toán thành công”**, nhưng không có vé điện tử trong tài khoản.

Không nên kết luận ngay “hàm phát hành vé bị lỗi”. Hãy kiểm tra bằng chứng và chia phạm vi:

| Câu hỏi điều tra | Đối tượng phù hợp | Dấu hiệu/bằng chứng |
|---|---|---|
| Hàm tạo mã vé có trả mã hợp lệ? | Hàm | Input, return value, exception; test logic/biên. |
| Thành phần cấp vé có chuyển trạng thái đúng? | Thành phần | State trước/sau, dữ liệu cục bộ, điều kiện lỗi. |
| Dịch vụ cấp vé có nhận event và ghi dữ liệu? | Dịch vụ | Consumer log, event ID, DB record, retry/dead-letter queue. |
| Booking, payment, ticket delivery có đồng bộ? | Hệ thống | Trace xuyên dịch vụ, các trạng thái cuối, đối soát. |
| Người dùng có tìm được vé và biết cách khôi phục? | Sản phẩm | Quan sát tác vụ, email/app, hướng dẫn hỗ trợ. |

Sau khi tìm nguyên nhân, **confirmation testing** tập trung xác nhận failure đã biết được sửa trong điều kiện tái hiện. **Regression testing** kiểm tra các chức năng có thể bị ảnh hưởng bởi thay đổi. Hai loại hoạt động có thể sử dụng nhiều đối tượng: retest service consumer, regression các luồng hệ thống khác, rồi validation lại trải nghiệm nếu thay đổi giao diện hoặc quy trình.

Phân biệt:

- **Error:** sai sót của con người dẫn đến thiết kế/triển khai không đúng.
- **Defect/fault:** khiếm khuyết trong mã, tài liệu hoặc cấu hình.
- **Failure:** hành vi quan sát được không đáp ứng tiêu chí, như đã thanh toán mà không cấp vé.

Một failure có thể có nhiều nguyên nhân; điều tra phải dựa trên log và phép kiểm tra thay vì chỉ suy luận từ triệu chứng.

## 13. Đánh giá mức bao phủ và rủi ro theo từng đối tượng

“Có nhiều test” không đồng nghĩa “bao phủ rủi ro tốt”. Nên truy vết **yêu cầu → rủi ro → đối tượng → test → bằng chứng → trạng thái**.

### 13.1. Ma trận truy vết minh họa

| Yêu cầu / rủi ro | Đối tượng nên kiểm tra | Test/bằng chứng cần có | Khoảng trống nếu chỉ thử một phạm vi |
|---|---|---|---|
| Tổng tiền đúng theo quy tắc | Hàm tính tiền; dịch vụ checkout; hệ thống thanh toán. | Unit test biên, API amount, đối soát charge. | Hàm đúng nhưng amount truyền sang cổng sai. |
| Không bán trùng ghế | SeatHold component; booking service/DB; hệ thống. | State test, concurrent integration test, E2E đối soát. | Fake DB pass nhưng transaction thực gây race condition. |
| Người mua không xem đơn người khác | Hàm kiểm tra quyền; API service; UI/system. | Permission matrix, unauthorized API, kiểm tra luồng truy cập. | UI ẩn nút nhưng endpoint vẫn cho truy cập. |
| Thanh toán lỗi không làm mất đơn | Payment/booking services; hệ thống; sản phẩm. | Timeout/retry/fault injection, đối soát, thử tác vụ tra cứu. | Server xử lý đúng nhưng khách không biết trạng thái. |
| Khách hiểu thời hạn giữ ghế | UI/system; sản phẩm. | UI test hiển thị countdown; quan sát người dùng. | Text đúng yêu cầu nhưng người dùng vẫn nhầm. |

Một yêu cầu có thể cần **nhiều test ở cùng một đối tượng** hoặc các đối tượng khác nhau. Chiến lược tốt là chọn đủ bằng chứng cho các kịch bản có tác động lớn, tránh tạo test trùng lặp không thêm giá trị.

### 13.2. Các loại coverage không thể thay thế nhau

| Thước đo | Ý nghĩa | Không tự chứng minh |
|---|---|---|
| **Code/branch coverage** | Phần mã hoặc nhánh được thực thi khi chạy test. | Các assertion đúng, dữ liệu đại diện hay hệ thống an toàn. |
| **Requirement coverage** | Bao nhiêu yêu cầu được liên kết với test hoặc có kết quả thực thi, tùy định nghĩa. | Mọi nhánh quan trọng đều đã kiểm tra. |
| **Risk/scenario coverage** | Các kịch bản rủi ro được nhận diện đã có bằng chứng chưa. | Những kịch bản chưa được nhận diện không tồn tại. |
| **Interface/integration coverage** | Những hợp đồng, mối tương tác, consumer/provider nào đã kiểm tra. | Hệ thống end-to-end hoạt động trong mọi điều kiện. |
| **Environment/user coverage** | Các cấu hình, thiết bị và nhóm người dùng đã được thử. | Mọi người dùng và production đều tương tự. |

Nếu báo “80% coverage”, phải nêu rõ **80% của tập nào, đo khi nào và bằng cách nào**. Một nhóm đạt 95% branch coverage ở hàm thanh toán vẫn có thể bỏ sót kịch bản callback lặp giữa hai dịch vụ.

### 13.3. Ưu tiên dựa trên hậu quả

Khi nguồn lực giới hạn, cân nhắc:

1. **Tác động:** thất thoát tiền, sai dữ liệu, lộ thông tin, gián đoạn nghiệp vụ, hại trải nghiệm.
2. **Khả năng/phơi nhiễm:** điều kiện dễ gặp, số người dùng hoặc giao dịch chịu ảnh hưởng, thay đổi vừa triển khai.
3. **Tính khó phát hiện:** failure có được phát hiện sớm bởi test/monitoring, hay âm thầm tồn tại?
4. **Chất lượng bằng chứng hiện có:** pass/fail/blocked/not run, môi trường, mô hình phụ thuộc.
5. **Chi phí và giá trị thông tin:** test nào có khả năng giảm sự không chắc chắn nhiều nhất trước quyết định.

Ví dụ, có thể ưu tiên một integration test xác nhận không bán trùng ghế hơn việc thêm 50 unit test hiển thị thông báo ít rủi ro, **nếu** bán trùng ghế là nguy cơ trọng yếu hiện chưa được kiểm tra.

## 14. Mẫu mô tả đối tượng kiểm thử và báo cáo kết quả

### 14.1. Test object charter ngắn

```text
TEST OBJECT:
  Tên/phiên bản: [BookingService rc-4]
  Loại/phạm vi: [Dịch vụ, API + persistence]
  Trách nhiệm: [Tạo/giữ đơn, quản lý trạng thái đặt vé]
  Thuộc SUT: [API process, database schema, queue consumer...]
  Phụ thuộc ngoài: [Payment sandbox, email stub...]

TEST BASIS:
  Yêu cầu/contract: [REQ-BOOK-01, OpenAPI vX, state machine...]
  Oracle: [một ghế không có hai lượt giữ còn hiệu lực...]
  Rủi ro: [bán trùng, mất trạng thái, truy cập trái phép...]

THIẾT KẾ/THỰC THI:
  Test case: [IDs, loại test, mức ưu tiên]
  Dữ liệu/môi trường: [fixtures, build, DB, flags, clock, load]
  Bằng chứng: [expected/actual, trace, DB query, log, defect ID]

KẾT LUẬN:
  Pass/fail/blocked/not run: [số liệu + mẫu số]
  Điều đã xác minh: [đúng điều kiện, phạm vi]
  Điều chưa biết: [kịch bản và phụ thuộc chưa thử]
  Rủi ro tồn dư: [tác động, ưu tiên]
  Hành động tiếp: [sửa, retest, regression, bổ sung test]
```

*“Test object charter” ở đây là mẫu làm việc ngắn, không phải định dạng bắt buộc của mọi tổ chức.*

### 14.2. Ví dụ diễn giải một báo cáo

> “Trên `BookingService rc-4` tại staging, các test API đặt ghế cơ bản và trạng thái sai đã đạt theo các tiêu chí `REQ-BOOK-01/02`. Test concurrent requests với database thật phát hiện hai yêu cầu cùng giữ được ghế A12, đã lập defect `BUG-27`. Test timeout của payment sandbox bị chặn nên chưa có bằng chứng về phục hồi khi mất kết nối. Nhóm đề nghị xử lý defect dữ liệu, retest kịch bản đồng thời, bổ sung regression cho thanh toán và chỉ đánh giá phát hành sau khi các rủi ro ưu tiên cao được xem xét.”

Báo cáo này xác định **đối tượng, phiên bản, môi trường, căn cứ, kết quả, khoảng trống và hành động**; không biến “API pass” thành tuyên bố toàn sản phẩm đã đạt.

## 15. Những hiểu lầm phổ biến

| Nhận định dễ sai | Vì sao sai/thiếu | Cách hiểu đúng |
|---|---|---|
| “Unit test của hàm pass nên cả tính năng pass.” | Caller, dữ liệu, tích hợp và UX có thể lỗi. | Kết luận trong phạm vi hàm; chọn test ranh giới lớn hơn theo rủi ro. |
| “Component và service luôn cùng một cấp độ.” | Thành phần có thể là module trong tiến trình; dịch vụ có API triển khai độc lập, nhưng ranh giới phụ thuộc kiến trúc. | Mô tả đối tượng cụ thể rồi mới chọn cấp độ test. |
| “End-to-end test thay thế được unit test.” | E2E chậm, khó khoanh vùng, có thể không phủ logic biên. | Kết hợp test nhỏ nhanh và test tích hợp/E2E có mục đích. |
| “100% code coverage chứng minh tính năng đúng.” | Code được thực thi chưa chắc kết quả được kiểm tra đúng. | Kết hợp oracle, test data, requirement/risk coverage. |
| “Service dùng mock đều pass, nên tích hợp đã an toàn.” | Mock có thể khác hợp đồng/hành vi thật. | Thêm contract/integration test với dependency đại diện. |
| “System test pass thì product validation không cần.” | Tính đúng theo đặc tả chưa chắc phù hợp nhu cầu người dùng. | Thử nhiệm vụ thực tế và đánh giá mục đích sử dụng. |
| “Product test chỉ kiểm tra giao diện.” | Sản phẩm bao gồm trải nghiệm, quy trình, đầu ra nghiệp vụ và hỗ trợ khi cần. | Đánh giá hành trình và giá trị trọn vẹn trong phạm vi xác định. |
| “Blocked nghĩa là không có lỗi.” | Chưa có đủ bằng chứng thực thi. | Báo điểm mù và rủi ro liên quan. |
| “Càng nhiều test ở mỗi tầng càng tốt.” | Test trùng lặp có chi phí, có thể không giảm rủi ro trọng yếu. | Chọn điểm quan sát và loại test theo hậu quả, độ tin cậy, giá trị thông tin. |

## 16. Bài tập thực hành: lựa chọn đối tượng phù hợp

### Tình huống

Một ứng dụng ngân hàng hiển thị số dư tài khoản sau khi chuyển tiền. Nhóm phát triển có:

- 40 unit test cho hàm định dạng số tiền, tất cả pass.
- 12 integration test cho API chuyển khoản, 11 pass và 1 bị blocked vì môi trường không mô phỏng được timeout.
- Chưa chạy end-to-end khi chuyển tiền thành công nhưng thông báo mạng bị mất.
- Một số người dùng thử nghiệm nói “không biết giao dịch đã hoàn tất hay cần bấm lại”.

**Yêu cầu:**

1. Xác định ít nhất **bốn đối tượng kiểm thử** hợp lý và câu hỏi cần đặt cho mỗi đối tượng.
2. Đề xuất một test case ưu tiên cao, chỉ rõ SUT, test basis, dữ liệu và oracle.
3. Phân biệt kết quả thuộc **verification** với kết quả thuộc **validation**.
4. Viết hai câu báo cáo về điều đã có bằng chứng và rủi ro còn lại.

### Gợi ý đáp án

| Đối tượng | Câu hỏi cần kiểm tra |
|---|---|
| Hàm định dạng số tiền | Có làm tròn, phân tách hàng nghìn và hiển thị đơn vị đúng theo quy tắc? |
| Thành phần quản lý trạng thái giao dịch | Có phân biệt `PENDING/SUCCESS/FAILED` và không hiển thị thành công sớm? |
| Dịch vụ chuyển khoản | Khi timeout/retry, có đảm bảo không thực hiện chuyển khoản trùng và trả trạng thái có thể truy vấn? |
| Hệ thống ngân hàng | Từ thao tác chuyển đến sổ cái, số dư và lịch sử giao dịch có nhất quán không? |
| Sản phẩm ngân hàng | Người dùng có hiểu rõ trạng thái, biết tra cứu và không bấm lại một cách rủi ro? |

**Test ưu tiên cao:** Khi thực hiện chuyển tiền và client mất phản hồi ở thời điểm dịch vụ đã xử lý giao dịch, gửi lại yêu cầu theo cơ chế đã quy định. SUT có thể là dịch vụ chuyển khoản cùng các phụ thuộc sổ cái đại diện. Căn cứ là quy tắc chống chuyển tiền trùng, trạng thái giao dịch và hợp đồng retry/idempotency. Dữ liệu là hai tài khoản thử, giao dịch ID duy nhất, số tiền phù hợp, điều kiện fault injection. Oracle phải xác nhận **chỉ một lần ghi nhận giao dịch có hiệu lực**, số dư/ledger nhất quán và người dùng có thể truy vấn kết quả.

**Verification** tập trung vào đúng quy tắc chuyển khoản, trạng thái, số dư, API và xử lý timeout. **Validation** quan sát xem người dùng có hiểu và hoàn thành nhiệm vụ an toàn khi mất mạng hay không. Hai loại bằng chứng bổ sung nhau; kết quả unit test định dạng tiền không thể chứng minh các rủi ro giao dịch và trải nghiệm đã được xử lý.

Ví dụ báo cáo:

> “Các test hàm định dạng số tiền đều pass và phần lớn test API chuyển khoản đã hoàn tất, nhưng kịch bản timeout bị blocked và luồng người dùng mất phản hồi sau khi chuyển chưa có bằng chứng. Cần kiểm thử hành vi chống lặp và nhất quán sổ cái ở cấp dịch vụ/hệ thống, đồng thời đánh giá trải nghiệm khôi phục trạng thái trước khi kết luận đủ điều kiện phát hành.”

## 17. Checklist xác định đối tượng kiểm thử

### Xác định phạm vi

- [ ] Đã nêu **tên, phiên bản và mục đích** của đối tượng kiểm thử?
- [ ] Đã xác định phần nào ở **trong SUT**, phần nào là phụ thuộc hoặc ngoài phạm vi?
- [ ] Đã phân biệt **đối tượng** với **cấp độ** và **loại kiểm thử**?
- [ ] Đã xác định yêu cầu/contract/nhiệm vụ người dùng làm **test basis**?
- [ ] Có oracle cụ thể để đánh giá expected/actual?

### Thiết kế và thực thi

- [ ] Đã chọn trường hợp theo rủi ro, có các giá trị biên, trạng thái lỗi và tương tác quan trọng?
- [ ] Dữ liệu, môi trường, mock/sandbox, build và cấu hình được ghi nhận?
- [ ] Đã chọn test tự động hoặc thủ công theo khả năng quan sát và tính lặp?
- [ ] Khi rủi ro nằm ở ranh giới tích hợp hoặc trải nghiệm, đã bổ sung test phạm vi tương ứng?
- [ ] Có bằng chứng có thể truy vết: test ID, expected/actual, log, defect, trạng thái pass/fail/blocked/not run?

### Kết luận và phản hồi

- [ ] Kết luận chỉ áp dụng cho **đối tượng và điều kiện đã thử**, không suy rộng tùy tiện?
- [ ] Coverage được định nghĩa rõ mẫu số và loại coverage?
- [ ] Những kịch bản/phụ thuộc chưa thử được trình bày như **khoảng trống bằng chứng**?
- [ ] Defect có tác động và ưu tiên xử lý; có kế hoạch confirmation/regression?
- [ ] Có người chịu trách nhiệm và hành động tiếp theo để giảm rủi ro quan trọng?

## 18. Ghi nhớ cốt lõi

**Đối tượng kiểm thử trả lời “ta đang kiểm tra cái gì?”** Hàm giúp kiểm tra logic; thành phần giúp kiểm tra trách nhiệm và trạng thái; dịch vụ giúp kiểm tra hợp đồng, persistence và phụ thuộc; hệ thống giúp kiểm tra hành trình tích hợp; sản phẩm giúp xác nhận giải pháp đáp ứng nhu cầu sử dụng.

**Căn cứ kiểm thử trả lời “dựa vào đâu để biết đúng?”** Cùng một yêu cầu có thể cần bằng chứng ở nhiều đối tượng, nhưng không phải test ở phạm vi rộng hơn luôn tốt hơn: điểm kiểm tra phải phù hợp failure và hậu quả cần phát hiện. Hãy chọn phạm vi đủ hẹp để tìm lỗi nhanh, đủ rộng để chứng minh rủi ro trọng yếu được kiểm soát, và luôn nêu rõ những gì chưa được kiểm chứng.

Trước khi nói “đã kiểm thử xong”, hãy hỏi: **Đối tượng và phiên bản nào đã được thử? Bằng chứng dựa trên căn cứ nào? Những ranh giới và rủi ro quan trọng nào vẫn còn thiếu?**
