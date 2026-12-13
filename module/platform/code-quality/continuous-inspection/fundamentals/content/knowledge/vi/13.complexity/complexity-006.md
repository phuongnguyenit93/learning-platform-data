# Chọn ngưỡng theo bối cảnh thay vì chia nhỏ cơ học

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Complexity giúp nhận diện những hàm, phương thức hoặc thành phần có luồng điều khiển và trách nhiệm khó hiểu. Tuy nhiên, một ngưỡng complexity chỉ có ý nghĩa khi được đọc trong bối cảnh của mã và mục tiêu kiểm soát chất lượng.

Một hàm vượt ngưỡng không tự động có thiết kế xấu, và một hàm dưới ngưỡng không mặc nhiên dễ bảo trì. Một quy tắc nghiệp vụ có nhiều trường hợp hợp lệ có thể cần nhiều nhánh rõ ràng. Ngược lại, một hàm có complexity thấp vẫn có thể khó hiểu nếu tên gọi mơ hồ, phụ thuộc trạng thái ẩn hoặc điều phối nhiều thành phần không liên quan.

Chia hàm chỉ để giảm điểm complexity có thể tạo ra nhiều hàm nhỏ nhưng không có ý nghĩa, làm luồng xử lý phân tán và tăng chi phí đọc. Nhóm cần chọn ngưỡng theo loại metric, ngôn ngữ, trách nhiệm, rủi ro, tần suất thay đổi và khả năng kiểm thử; sau đó dùng ngưỡng như tín hiệu để review và cải tiến có mục tiêu.

## 1. Complexity phản ánh khía cạnh nào của mã?

Complexity là nhóm chỉ số mô tả độ phức tạp của cấu trúc chương trình. Tùy công cụ, chỉ số có thể tập trung vào số đường đi điều khiển, mức nỗ lực nhận thức khi đọc mã, độ sâu lồng nhau, số lượng nhánh hoặc kích thước thành phần.

Complexity không phải một đại lượng duy nhất. Trước khi đặt ngưỡng, cần xác định chính xác công cụ đang đo loại nào, đơn vị là gì và áp dụng ở cấp hàm, phương thức, lớp hay toàn dự án.

Một số dạng thường gặp:

- **Cyclomatic complexity:** ước lượng số đường đi độc lập trong luồng điều khiển.
- **Cognitive complexity:** ước lượng mức khó khăn khi con người đọc và theo dõi luồng điều khiển.
- **Nesting depth:** đo độ sâu của các cấu trúc điều kiện hoặc vòng lặp lồng nhau.
- **Function hoặc method size:** đo số dòng, câu lệnh hoặc biểu thức trong một hàm.
- **Class complexity:** tổng hợp số phương thức, trách nhiệm hoặc độ phức tạp của một lớp theo định nghĩa công cụ.
- **Coupling và fan-out:** đo số phụ thuộc hoặc số thành phần mà một đơn vị mã gọi đến; đây là chỉ số thiết kế liên quan, không đồng nghĩa với complexity.

Các metric này có thể bổ sung cho nhau nhưng không thể thay thế lẫn nhau. Một hàm ngắn có thể có nhiều nhánh; một hàm dài có thể chủ yếu là danh sách ánh xạ dữ liệu đơn giản. Một lớp có ít phương thức vẫn có thể điều phối quá nhiều dependency.

### 1.1. Cyclomatic complexity

Cyclomatic complexity ước lượng số đường đi độc lập trong đồ thị luồng điều khiển. Cách tính phổ biến bắt đầu từ 1 cho một luồng tuyến tính và tăng khi có các điểm phân nhánh như if, case, vòng lặp hoặc toán tử điều kiện, tùy quy tắc của ngôn ngữ và công cụ.

Ví dụ:

~~~typescript
function shippingFee(weight: number, remote: boolean): number {
  let fee = 12000 + weight * 2500;

  if (remote) {
    fee += 15000;
  }

  return fee;
}
~~~

Hàm có một điều kiện nên cyclomatic complexity theo cách đếm phổ biến là 2: một đường đi khi remote là false và một đường đi khi remote là true. Công cụ có thể xử lý các toán tử logic hoặc cấu trúc switch theo quy tắc riêng, vì vậy cần dùng định nghĩa của công cụ đang triển khai.

Cyclomatic complexity hữu ích khi xem số đường đi cần được cân nhắc trong kiểm thử. Tuy nhiên, số đường đi không đồng nghĩa trực tiếp với số test bắt buộc trong mọi trường hợp. Các điều kiện có thể phụ thuộc nhau, có nhánh không thể xảy ra hoặc cần kiểm thử ở cấp tích hợp.

### 1.2. Cognitive complexity

Cognitive complexity hướng đến nỗ lực cần thiết để con người hiểu luồng xử lý. Chỉ số này thường xem xét các điểm làm gián đoạn luồng đọc tự nhiên như điều kiện, vòng lặp, nhánh lồng nhau, xử lý ngoại lệ hoặc luồng điều khiển phức tạp. Cấu trúc lồng sâu thường làm người đọc phải giữ nhiều ngữ cảnh cùng lúc.

Ví dụ:

~~~typescript
function canRefund(order: Order, user: User): boolean {
  if (order.status === "PAID") {
    if (user.active) {
      if (user.roles.includes("SUPPORT")) {
        if (order.refundedAmount < order.total) {
          return true;
        }
      }
    }
  }

  return false;
}
~~~

Logic có thể đúng, nhưng người đọc phải theo dõi nhiều điều kiện lồng nhau. Việc dùng guard clauses có thể làm luồng rõ hơn:

~~~typescript
function canRefund(order: Order, user: User): boolean {
  if (order.status !== "PAID") return false;
  if (!user.active) return false;
  if (!user.roles.includes("SUPPORT")) return false;
  if (order.refundedAmount >= order.total) return false;

  return true;
}
~~~

Hai cách viết có thể giữ cùng hành vi nhưng cấu trúc thứ hai thường dễ đọc theo từng điều kiện loại trừ. Việc giảm nesting có thể làm cognitive complexity thấp hơn, dù cyclomatic complexity không nhất thiết thay đổi tương ứng.

### 1.3. Function size và nesting depth

Function size và nesting depth thường được dùng cùng complexity để tìm hàm khó đọc. Chúng là tín hiệu bổ sung:

- Hàm dài có thể chứa nhiều trách nhiệm hoặc nhiều đoạn xử lý tuần tự.
- Hàm ngắn vẫn có thể có nhiều điều kiện lồng nhau.
- Nesting sâu có thể làm luồng điều khiển khó theo dõi.
- Hàm nhiều tham số có thể biểu thị hợp đồng quá rộng hoặc thiếu cấu trúc dữ liệu phù hợp.

Không nên dùng số dòng như đại diện duy nhất cho độ khó. Một hàm dài gồm bảng ánh xạ tường minh có thể dễ hiểu hơn một hàm ngắn chứa biểu thức điều kiện dày đặc.

## 2. Một ngưỡng không thể đại diện cho mọi loại complexity

Mỗi metric đo một khía cạnh khác nhau, nên ngưỡng phải gắn với đúng metric và đơn vị. Ví dụ, ngưỡng cyclomatic complexity của một hàm không thể áp dụng trực tiếp cho cognitive complexity hoặc tổng complexity của cả lớp.

| Metric | Đơn vị thường gặp | Câu hỏi hỗ trợ review |
|---|---|---|
| Cyclomatic complexity | Điểm trên hàm hoặc phương thức | Có bao nhiêu đường đi điều khiển cần xem xét? |
| Cognitive complexity | Điểm trên hàm hoặc phương thức | Luồng xử lý có khó đọc và theo dõi không? |
| Nesting depth | Số cấp lồng nhau | Người đọc phải giữ bao nhiêu tầng ngữ cảnh? |
| Function size | Dòng hoặc câu lệnh | Hàm có đang gánh nhiều bước hoặc trách nhiệm không? |
| Class complexity | Điểm hoặc số lượng ở cấp lớp | Lớp có quá nhiều vai trò hoặc hành vi không? |
| Coupling / fan-out | Số dependency hoặc lời gọi | Thay đổi ở thành phần này có kéo theo nhiều phụ thuộc không? |

Công cụ có thể tổng hợp một số metric thành rule hoặc issue. Cần đọc mô tả rule, phạm vi và đơn vị trước khi đưa ra ngưỡng nội bộ.

### 2.1. Ngưỡng là điểm bắt đầu điều tra

Ngưỡng giúp nhóm tìm khu vực cần review. Khi một hàm vượt ngưỡng, câu hỏi phù hợp là:

- Các nhánh có phản ánh các trường hợp nghiệp vụ riêng biệt không?
- Điều kiện có thể được đặt tên để làm rõ ý nghĩa không?
- Hàm có nhiều trách nhiệm hoặc nhiều lý do thay đổi không?
- Có trạng thái ẩn hoặc dependency khiến luồng khó theo dõi không?
- Test có bao phủ các đường đi quan trọng không?
- Có cách đơn giản hóa mà không che giấu quy tắc nghiệp vụ không?

Nếu không có vấn đề cụ thể, việc chia hàm chỉ để hạ điểm có thể làm thiết kế kém hơn.

### 2.2. Ngưỡng cảnh báo và ngưỡng chặn

Không phải mọi rule complexity đều cần chặn PR. Nhóm có thể phân biệt:

- **Ngưỡng cảnh báo:** tạo tín hiệu để reviewer xem xét; không nhất thiết làm quality gate thất bại.
- **Ngưỡng chặn:** áp dụng cho trường hợp có rủi ro rõ ràng, thường là mã mới hoặc thay đổi có ảnh hưởng lớn.
- **Ngưỡng theo dõi:** dùng để xem xu hướng của toàn dự án và xác định khu vực cần cải thiện.

Chính sách có thể đặt ngưỡng cảnh báo thấp hơn ngưỡng chặn, nhưng cần giải thích ý nghĩa và hành động tương ứng. Nếu mọi cảnh báo đều chặn merge, developer có thể bị thúc đẩy chia nhỏ cơ học hoặc tạo ngoại lệ không cần thiết.

## 3. Bối cảnh nào cần được xem xét khi chọn ngưỡng?

Một ngưỡng hữu ích phản ánh trách nhiệm và rủi ro của mã. Có thể xem xét các yếu tố sau.

### 3.1. Rủi ro nghiệp vụ

Một hàm xử lý phân quyền, tính tiền, xác thực hoặc trạng thái giao dịch có thể cần review kỹ hơn một hàm định dạng nội dung. Nhiều nhánh trong logic nghiệp vụ trọng yếu có thể đại diện cho nhiều trường hợp cần test riêng.

Cần xem:

- Hậu quả khi một nhánh xử lý sai.
- Dữ liệu hoặc tài sản bị ảnh hưởng.
- Thành phần có tiếp xúc với đầu vào không tin cậy không.
- Có thể rollback hoặc phục hồi dễ dàng không.
- Hành vi có liên quan đến bảo mật, tài chính hoặc dữ liệu quan trọng không.

Rủi ro cao không có nghĩa phải ép mọi hàm xuống complexity thấp nhất. Nó có nghĩa nhóm cần bằng chứng rõ hơn: test cho nhánh quan trọng, tên điều kiện dễ hiểu, xử lý lỗi có chủ đích và review phù hợp.

### 3.2. Vai trò và trách nhiệm của thành phần

Một hàm điều phối workflow có thể có nhiều bước nhưng mỗi bước được đặt tên rõ và thực hiện một trách nhiệm ở cấp cao. Một hàm khác có ít dòng nhưng kết hợp xác thực, tính toán, ghi dữ liệu và gửi thông báo.

Cần hỏi hàm hoặc lớp có một lý do thay đổi rõ ràng không. Nếu nhiều quy tắc độc lập cùng nằm trong một đơn vị, có thể cần tách theo trách nhiệm. Nếu nhiều nhánh chỉ là các trường hợp của cùng một quy tắc, giữ chúng trong một hàm có thể giúp người đọc thấy toàn bộ chính sách ở một nơi.

### 3.3. Ngôn ngữ và phong cách lập trình

Ngôn ngữ có cấu trúc điều khiển, biểu thức và abstraction khác nhau. Một số ngôn ngữ khuyến khích pattern matching; ngôn ngữ khác dùng switch hoặc chuỗi if. Cách công cụ tính complexity cũng có thể khác.

Ví dụ, một biểu thức pattern matching có thể thể hiện nhiều trường hợp một cách ngắn gọn, nhưng vẫn cần kiểm tra từng nhánh. Không nên so sánh điểm complexity giữa hai ngôn ngữ hoặc hai công cụ nếu định nghĩa và cách tính không tương thích.

### 3.4. Tần suất thay đổi và độ ổn định

Một hàm thường xuyên được sửa có thể tích lũy điều kiện và ngoại lệ theo thời gian. Đây là khu vực đáng xem xét vì mỗi thay đổi mới phải hiểu lại các nhánh cũ.

Một hàm phức tạp nhưng ổn định, có test tốt và ít thay đổi có thể không cần refactor ngay. Ngược lại, một hàm có complexity vừa phải nhưng nằm trên luồng thường xuyên thay đổi có thể đáng được cải thiện trước.

Có thể kết hợp complexity với change frequency, số lần chỉnh sửa, số tác giả thay đổi và defect history để xác định hotspot. Những dữ liệu này giúp ưu tiên thay vì chỉ sắp xếp theo điểm cao nhất.

### 3.5. Khả năng kiểm thử và bằng chứng hiện có

Complexity cao thường làm số đường đi cần cân nhắc tăng. Nếu test hiện tại không kiểm tra các nhánh quan trọng, rủi ro sẽ lớn hơn.

Hãy xem:

- Test có kiểm tra cả nhánh thành công và thất bại không?
- Điều kiện biên có được xác minh không?
- Các nhánh có phụ thuộc vào thời gian, mạng hoặc trạng thái bên ngoài không?
- Có thể tạo test ổn định bằng dependency injection hoặc test double không?
- Có regression test cho các lỗi đã từng xảy ra không?

Một hàm complexity cao nhưng có test rõ ràng vẫn có thể cần refactor để giảm chi phí thay đổi. Test tốt không loại bỏ vấn đề đọc hiểu, nhưng giúp refactor an toàn hơn.

## 4. Khi nào nên chia nhỏ hàm?

Tách hàm có ích khi nó làm rõ một trách nhiệm, đặt tên cho một khái niệm hoặc tạo ranh giới có thể kiểm thử. Mục tiêu là giúp người đọc hiểu luồng và giúp thay đổi một quy tắc mà không phải điều chỉnh nhiều phần không liên quan.

Các dấu hiệu nên cân nhắc tách:

- Một đoạn xử lý có mục đích riêng và có thể đặt tên rõ.
- Hàm có nhiều nhóm điều kiện cho các giai đoạn khác nhau.
- Một số nhánh xử lý lỗi hoặc chuyển đổi dữ liệu có thể được tách độc lập.
- Có đoạn logic lặp được dùng ở nhiều vị trí và cùng thay đổi theo một quy tắc.
- Một phần có thể kiểm thử độc lập mà không cần thiết lập toàn bộ workflow.
- Hàm có nhiều lý do thay đổi thuộc các trách nhiệm khác nhau.

### 4.1. Tách theo ý nghĩa, không theo số dòng

Ví dụ, một hàm xử lý hoàn tiền có thể thực hiện các bước:

1. Kiểm tra trạng thái giao dịch.
2. Xác minh quyền của người gọi.
3. Tính số tiền có thể hoàn.
4. Gửi yêu cầu đến cổng thanh toán.
5. Cập nhật trạng thái và ghi audit log.

Nếu mỗi bước có quy tắc riêng, có thể tách thành các hàm được đặt tên theo ý nghĩa. Hàm điều phối ở cấp cao sẽ cho thấy thứ tự xử lý.

~~~typescript
async function refundOrder(order: Order, actor: User): Promise<RefundResult> {
  validateRefundEligibility(order);
  authorizeRefund(actor, order);

  const amount = calculateRefundableAmount(order);
  const paymentResult = await requestPaymentRefund(order, amount);

  await recordRefundOutcome(order, paymentResult);

  return paymentResult;
}
~~~

Các hàm được tách nên đại diện cho khái niệm có ý nghĩa, không phải chỉ chia một đoạn dài thành các phần tùy ý.

### 4.2. Dùng guard clauses để làm rõ điều kiện loại trừ

Khi hàm có nhiều điều kiện lồng nhau, guard clauses có thể giúp luồng chính dễ theo dõi:

~~~typescript
function canApplyDiscount(order: Order, customer: Customer): boolean {
  if (order.status !== "DRAFT") return false;
  if (!customer.active) return false;
  if (order.total <= 0) return false;
  if (customer.discountBlocked) return false;

  return true;
}
~~~

Cách này phù hợp khi các điều kiện là những lý do độc lập để từ chối. Nếu điều kiện có thứ tự ưu tiên hoặc cần giữ cấu trúc cây để phản ánh quy tắc nghiệp vụ, không nên chuyển đổi chỉ để giảm nesting.

### 4.3. Tách phần tính toán khỏi I/O

Một hàm vừa tính toán vừa gọi mạng, đọc database và ghi log thường khó kiểm thử. Có thể tách logic thuần khỏi thao tác I/O:

- Hàm thuần nhận dữ liệu và trả kết quả.
- Adapter thực hiện truy cập bên ngoài.
- Hàm điều phối kết nối hai phần.

Cách chia này giúp test logic với nhiều dữ liệu mà không cần phụ thuộc hạ tầng, đồng thời làm rõ nơi có thể phát sinh lỗi bên ngoài.

### 4.4. Tách nhánh nghiệp vụ thành strategy khi có nhiều biến thể ổn định

Nếu một workflow có nhiều thuật toán hoặc chính sách thay thế, strategy hoặc polymorphism có thể phù hợp. Mỗi strategy chứa một biến thể có trách nhiệm rõ, còn phần điều phối chọn strategy theo ngữ cảnh.

Không nên dùng strategy cho vài nhánh đơn giản chỉ để giảm điểm. Pattern bổ sung abstraction và chi phí điều hướng; nó chỉ có ích khi các biến thể thực sự độc lập hoặc có xu hướng phát triển riêng.

## 5. Khi nào nên giữ hàm có nhiều nhánh?

Nhiều nhánh có thể là cách diễn đạt trực tiếp và dễ kiểm tra của một quy tắc nghiệp vụ. Chia chúng ra đôi khi làm người đọc phải mở nhiều tệp để hiểu toàn bộ chính sách.

Có thể giữ cấu trúc hiện tại khi:

- Các nhánh là những trường hợp của cùng một quyết định.
- Điều kiện có tên rõ và thể hiện trực tiếp yêu cầu nghiệp vụ.
- Hàm có kích thước vừa phải và dễ đọc.
- Test kiểm tra các trường hợp quan trọng.
- Các nhánh ít thay đổi và không có nhiều trách nhiệm phụ.
- Việc tách sẽ tạo hàm wrapper hoặc helper không có ý nghĩa riêng.

Ví dụ, một hàm phân loại trạng thái đơn hàng bằng switch có thể dễ đọc hơn nhiều hàm nhỏ tương ứng với từng trạng thái. Nếu các trường hợp cùng tạo ra một quyết định đơn giản, giữ chúng trong một switch rõ ràng là hợp lý.

~~~typescript
function nextOrderStatus(event: OrderEvent): OrderStatus {
  switch (event.type) {
    case "PAYMENT_CONFIRMED":
      return "PAID";
    case "PAYMENT_FAILED":
      return "PAYMENT_FAILED";
    case "CANCEL_REQUESTED":
      return "CANCELLED";
    case "REFUND_COMPLETED":
      return "REFUNDED";
    default:
      return "PENDING";
  }
}
~~~

Số nhánh cần được kiểm thử, nhưng không nhất thiết phải chia thành nhiều hàm nếu mỗi trường hợp chỉ là một ánh xạ trực tiếp.

## 6. Chia nhỏ cơ học có thể làm thiết kế tệ hơn

Nếu mục tiêu duy nhất là đưa điểm complexity xuống dưới ngưỡng, developer có thể tách hàm theo từng nhánh hoặc từng vài dòng. Kết quả là số lượng hàm tăng nhưng khả năng hiểu hệ thống không cải thiện.

Một số dấu hiệu chia nhỏ cơ học:

- Hàm mới chỉ có một câu lệnh gọi lại helper mà không thêm ý nghĩa.
- Tên helper lặp lại tên biến hoặc mô tả cú pháp thay vì mục đích.
- Người đọc phải mở nhiều hàm để hiểu một điều kiện đơn giản.
- Các helper chia sẻ nhiều trạng thái hoặc phụ thuộc ngầm.
- Luồng điều khiển bị phân tán qua nhiều lớp hoặc tệp.
- Hàm cha trở thành danh sách lời gọi không có cấu trúc nghiệp vụ rõ ràng.
- Số tham số và dữ liệu truyền qua các helper tăng đáng kể.
- Test phải mock quá nhiều hàm nội bộ chỉ vì cấu trúc bị chia vụn.

Ví dụ không tốt:

~~~typescript
function isActive(user: User): boolean {
  return checkActive(user);
}

function checkActive(user: User): boolean {
  return user.status === "ACTIVE";
}
~~~

Nếu checkActive không đại diện cho một khái niệm được dùng lại hoặc ranh giới có ý nghĩa, helper này chỉ thêm một bước điều hướng. Nó không giúp giảm đáng kể chi phí hiểu hoặc thay đổi.

### 6.1. Complexity có thể giảm trong một hàm nhưng tăng ở nơi khác

Khi chuyển các nhánh sang helper, điểm của hàm ban đầu có thể giảm. Tuy nhiên, tổng độ phức tạp của workflow không nhất thiết giảm. Người đọc vẫn phải hiểu tất cả helper và quan hệ giữa chúng.

Vì vậy, hãy xem cả:

- Complexity của hàm nguồn và các hàm mới.
- Số lượng hàm và trách nhiệm của từng hàm.
- Coupling và fan-out.
- Độ sâu điều hướng khi đọc.
- Độ rõ của tên gọi và hợp đồng.
- Khả năng kiểm thử ở cấp phù hợp.

Đừng tối ưu một điểm số cục bộ mà làm cấu trúc tổng thể khó hiểu hơn.

### 6.2. Abstraction quá sớm cũng tạo chi phí

Hai đoạn logic hiện tại giống nhau nhưng có thể phát triển theo hai hướng khác nhau. Nếu gộp quá sớm, abstraction sẽ tích lũy tham số, cờ điều khiển hoặc nhánh đặc biệt. Khi đó, một hàm dùng chung có thể phức tạp hơn hai đoạn độc lập.

Chỉ nên trích xuất khi có bằng chứng rằng chúng cùng một khái niệm hoặc cùng lý do thay đổi. Nếu chưa chắc, giữ riêng và theo dõi là lựa chọn hợp lý.

## 7. Ví dụ xuyên suốt: hàm tính quyết định hoàn tiền

Giả sử hệ thống có hàm quyết định một yêu cầu hoàn tiền có đủ điều kiện xử lý hay không. Hàm ban đầu kết hợp trạng thái đơn hàng, quyền người dùng, thời hạn, số tiền và trạng thái tranh chấp.

~~~typescript
function canRefund(order: Order, user: User, now: Date): boolean {
  if (order.status === "PAID") {
    if (user.active) {
      if (user.roles.includes("SUPPORT") || user.roles.includes("ADMIN")) {
        if (now.getTime() <= order.refundDeadline.getTime()) {
          if (order.refundedAmount < order.total) {
            if (!order.disputed) {
              return true;
            }
          }
        }
      }
    }
  }

  return false;
}
~~~

Hàm có nhiều điều kiện lồng nhau. Trước khi refactor, cần xác định các điều kiện tương ứng với quy tắc nào và liệu thứ tự đánh giá có ảnh hưởng đến hành vi hay không.

### 7.1. Làm rõ quy tắc bằng tên điều kiện

Một cách cải thiện có thể là đặt tên cho các điều kiện độc lập:

~~~typescript
function canRefund(order: Order, user: User, now: Date): boolean {
  const isPaid = order.status === "PAID";
  const hasPermission =
    user.active &&
    (user.roles.includes("SUPPORT") || user.roles.includes("ADMIN"));
  const isWithinDeadline =
    now.getTime() <= order.refundDeadline.getTime();
  const hasRemainingAmount =
    order.refundedAmount < order.total;
  const hasNoDispute = !order.disputed;

  return (
    isPaid &&
    hasPermission &&
    isWithinDeadline &&
    hasRemainingAmount &&
    hasNoDispute
  );
}
~~~

Tên điều kiện giúp người đọc nhận diện các quy tắc. Tuy nhiên, nếu các điều kiện có chi phí hoặc side effect thì việc tính tất cả trước có thể làm thay đổi hành vi so với short-circuit của phiên bản ban đầu. Trong ví dụ này, các phép kiểm tra chỉ đọc dữ liệu; với logic thực tế, phải bảo toàn thứ tự và side effect.

### 7.2. Tách theo trách nhiệm nếu quy tắc cần được dùng hoặc kiểm thử riêng

Nếu quyền hoàn tiền là một chính sách độc lập, có thể tách:

~~~typescript
function hasRefundPermission(user: User): boolean {
  return user.active &&
    (user.roles.includes("SUPPORT") || user.roles.includes("ADMIN"));
}

function isRefundWithinDeadline(order: Order, now: Date): boolean {
  return now.getTime() <= order.refundDeadline.getTime();
}

function hasRefundableBalance(order: Order): boolean {
  return order.refundedAmount < order.total;
}

function canRefund(order: Order, user: User, now: Date): boolean {
  if (order.status !== "PAID") return false;
  if (!hasRefundPermission(user)) return false;
  if (!isRefundWithinDeadline(order, now)) return false;
  if (!hasRefundableBalance(order)) return false;
  if (order.disputed) return false;

  return true;
}
~~~

Cách tách có ý nghĩa nếu các quy tắc có thể được tái sử dụng, kiểm thử độc lập hoặc thay đổi riêng. Nếu chúng chỉ được dùng một lần và tên biến đã đủ rõ, phiên bản dùng named conditions có thể dễ đọc hơn.

### 7.3. Xác minh hành vi sau refactor

Trước khi thay đổi, cần có test cho:

- Đơn hàng chưa thanh toán.
- Người dùng không hoạt động.
- Người dùng không có vai trò phù hợp.
- Yêu cầu ngoài thời hạn.
- Số tiền đã hoàn bằng hoặc vượt tổng tiền.
- Đơn hàng đang tranh chấp.
- Trường hợp đủ mọi điều kiện.

Sau refactor, chạy lại test để bảo đảm kết quả không đổi. Nếu hàm dùng thời gian hiện tại, nên truyền thời điểm vào thay vì gọi trực tiếp đồng hồ hệ thống để test có thể lặp lại.

Ví dụ này cho thấy ngưỡng complexity nên dẫn đến câu hỏi về cấu trúc và bằng chứng. Kết quả tốt là logic dễ hiểu hơn và test rõ hơn, không chỉ là điểm số thấp hơn.

## 8. Chọn ngưỡng theo cấp độ và trách nhiệm

Nhóm có thể định nghĩa ngưỡng riêng cho function, class hoặc module nếu metric và công cụ hỗ trợ. Tuy nhiên, cần tránh áp dụng cùng một con số cho các đơn vị khác nhau.

### 8.1. Cấp hàm hoặc phương thức

Đây thường là cấp phù hợp để phát hiện nhiều nhánh và luồng điều khiển khó đọc. Khi hàm vượt ngưỡng, review các nhánh, nesting, trách nhiệm và test.

### 8.2. Cấp lớp

Ở cấp lớp, tổng complexity có thể tăng đơn giản vì lớp có nhiều phương thức. Cần xem lớp có nhiều trách nhiệm, trạng thái hoặc dependency không. Chỉ số tổng không đủ để kết luận từng phương thức đều cần tách.

### 8.3. Cấp module hoặc project

Metric tổng thể hữu ích cho dashboard và xu hướng. Tuy nhiên, một tổng số có thể che khuất một số hotspot. Hãy xem phân bố theo hàm, module và khu vực nghiệp vụ thay vì chỉ dùng trung bình.

### 8.4. Phân biệt ngưỡng theo ngôn ngữ và rule

Nếu dự án dùng nhiều ngôn ngữ, hãy kiểm tra cách analyzer tính metric trong từng ngôn ngữ. Có thể cần quality profile riêng hoặc rule cấu hình riêng. Không nên giả định điểm complexity của hai analyzer là có thể so sánh trực tiếp.

## 9. Thiết lập ngưỡng từ baseline và bằng chứng

Không nên chọn một con số chỉ vì nó phổ biến trong một bài viết hoặc cấu hình mẫu. Hãy xây dựng ngưỡng từ dữ liệu dự án.

Một quy trình tham khảo:

1. **Xác định metric:** chọn cyclomatic, cognitive hoặc chỉ số cụ thể mà nhóm muốn kiểm soát.
2. **Xác định đơn vị:** hàm, phương thức, lớp hoặc module.
3. **Thu thập baseline:** chạy analyzer trên nhánh chính và xác minh phạm vi mã.
4. **Xem phân bố:** tìm giá trị phổ biến, các điểm cực đoan và hotspot, không chỉ xem trung bình.
5. **Đối chiếu rủi ro:** xem những hàm phức tạp có nằm trên luồng quan trọng hoặc thường xuyên thay đổi không.
6. **Đối chiếu test:** kiểm tra nhánh có được bảo vệ và có lỗi lặp lại không.
7. **Chọn mức cảnh báo:** dùng để tạo danh sách review và backlog.
8. **Chọn điều kiện cho New Code:** ngăn thay đổi mới làm complexity tăng không kiểm soát.
9. **Thử nghiệm:** áp dụng trên một số dự án hoặc nhóm trước khi mở rộng.
10. **Rà soát:** điều chỉnh theo defect, thời gian review, phản hồi developer và xu hướng metric.

### 9.1. Xem phân bố thay vì chỉ nhìn trung bình

Giả sử một dự án có 100 hàm. Phần lớn hàm có complexity thấp, nhưng có ba hàm rất cao nằm trong module thanh toán. Trung bình toàn dự án có thể vẫn ở mức thấp.

Nếu chỉ theo dõi trung bình, nhóm sẽ bỏ qua các hotspot. Nên xem:

- Hàm có điểm cao nhất.
- Số hàm vượt ngưỡng.
- Phân vị cao của phân bố nếu công cụ hoặc hệ thống báo cáo hỗ trợ.
- Vị trí các hàm trong luồng nghiệp vụ.
- Mức độ thay đổi và lịch sử defect của chúng.

Một dashboard hữu ích nên cho phép drill down từ tổng quan đến từng hàm hoặc rule issue.

### 9.2. Ngưỡng khác nhau theo loại thành phần

Có thể đặt ngưỡng cảnh báo khác nhau cho module nghiệp vụ quan trọng, thư viện dùng chung hoặc mã giao diện. Tuy nhiên, khác biệt cần được giải thích bằng trách nhiệm và rủi ro, không phải vì nhóm muốn một số module dễ đạt gate hơn.

Nếu một module có quy tắc nghiệp vụ phức tạp nhưng được mô hình hóa bằng bảng quyết định, có thể cần review cách biểu diễn và test thay vì ép giảm nhánh. Nếu một hàm điều phối có nhiều trách nhiệm độc lập, tách theo trách nhiệm có thể là cải tiến thực sự.

### 9.3. Không đặt ngưỡng quá thấp

Ngưỡng quá thấp có thể tạo quá nhiều cảnh báo cho cấu trúc hợp lý. Khi cảnh báo dày đặc, developer dễ bỏ qua hoặc tạo ngoại lệ. Chỉ số mất giá trị nếu không còn giúp phân biệt hotspot.

Hãy dùng dữ liệu để chọn mức cảnh báo có thể hành động và xem lại tỷ lệ cảnh báo được xác nhận là vấn đề thực sự.

### 9.4. Không đặt ngưỡng quá cao

Ngưỡng quá cao có thể bỏ qua hàm đã khó đọc và khó kiểm thử. Nếu nhóm chỉ quan tâm các giá trị cực đoan, nhiều hàm complexity trung bình nhưng nằm trên luồng rủi ro cao sẽ không được xem xét.

Ngưỡng cần kết hợp với review rủi ro và hotspot, không chỉ là bộ lọc số học.

## 10. New Code, Legacy Code và quality gate

Đối với codebase lâu năm, nhiều hàm có complexity cao có thể đã tồn tại. Buộc mọi PR phải giảm toàn bộ complexity của dự án có thể tạo khối lượng công việc quá lớn và làm các thay đổi nhỏ bị chặn bởi nợ kỹ thuật không liên quan.

Một cách tiếp cận là theo dõi overall complexity để lập kế hoạch, đồng thời kiểm soát New Code:

- Không tạo thêm hàm vượt ngưỡng đã thống nhất mà không có review.
- Không làm complexity của hàm đang sửa tăng đáng kể nếu không có lý do.
- Với thay đổi trên hotspot, yêu cầu test và review phù hợp.
- Ghi nhận ngoại lệ có lý do và người chịu trách nhiệm.
- Đưa các hotspot cũ vào backlog theo mức rủi ro.

### 10.1. New Code gate

Quality gate có thể đánh giá complexity trên phần mã mới theo khả năng của nền tảng. Tùy công cụ, điều kiện có thể áp dụng cho số issue mới, điểm complexity hoặc rule vi phạm.

Ví dụ chính sách khái niệm:

~~~yaml
quality_gate:
  scope: new_code
  complexity:
    warning_threshold: 10
    review_required_above: 15
  exception:
    rationale_required: true
    owner_required: true
~~~

Các giá trị trong ví dụ chỉ minh họa cách biểu diễn chính sách, không phải ngưỡng khuyến nghị chung. Công cụ có thể không hỗ trợ trực tiếp các trường này; cần chuyển thành rule, issue workflow hoặc bước kiểm tra phù hợp.

### 10.2. Xử lý khi sửa một hàm legacy

Khi developer chạm vào một hàm cũ, phần dòng được sửa có thể thuộc New Code theo baseline. Nếu complexity tăng, nhóm cần xem:

- Có thêm nhánh nghiệp vụ thực sự cần thiết không?
- Có thể đặt tên điều kiện để làm rõ không?
- Có trách nhiệm nào nên tách ra không?
- Test đã kiểm tra các đường đi mới chưa?
- Thay đổi có làm tăng coupling hoặc phân tán luồng không?

Không nên tự động bắt buộc giảm complexity của cả hàm nếu điều đó dẫn đến refactor ngoài phạm vi và rủi ro lớn. Có thể ghi nhận hotspot và lập kế hoạch riêng nếu chưa thể cải thiện an toàn trong PR.

### 10.3. Không biến metric thành mục tiêu cá nhân

Không nên dùng số hàm dưới ngưỡng hoặc số điểm complexity giảm để xếp hạng developer. Cách đo như vậy có thể khuyến khích chia nhỏ cơ học, tạo helper không cần thiết hoặc tránh xử lý các logic khó.

Hãy dùng metric ở cấp codebase, module và PR để hỗ trợ review và cải tiến hệ thống. Đánh giá chất lượng cần kết hợp hành vi, test, maintainability và kết quả vận hành.

## 11. Đo hiệu quả sau khi refactor

Một refactor tốt cần cải thiện khả năng hiểu, kiểm thử hoặc thay đổi mà vẫn giữ hành vi mong muốn. Complexity giảm là một bằng chứng, không phải điều kiện đủ.

Sau refactor, kiểm tra:

- Hành vi trước và sau có được bảo toàn không?
- Các hàm mới có tên và trách nhiệm rõ không?
- Luồng điều phối có dễ theo dõi hơn không?
- Số lượng dependency và trạng thái chia sẻ có tăng không?
- Test có rõ hơn và ổn định hơn không?
- Có thể kiểm tra các nhánh quan trọng độc lập không?
- Complexity giảm ở đúng hotspot hay chỉ chuyển sang helper?
- Review có ít phải lần theo nhiều tệp hơn không?

### 11.1. Kết hợp metric với bằng chứng khác

Có thể theo dõi đồng thời:

| Bằng chứng | Điều muốn biết |
|---|---|
| Complexity theo hàm | Hotspot cấu trúc có giảm không? |
| Branch coverage | Các nhánh quan trọng có được thực thi không? |
| Test assertions | Test có kiểm tra kết quả đúng không? |
| Defect và regression | Thay đổi có giảm lỗi lặp lại không? |
| Review feedback | Reviewer có hiểu luồng nhanh hơn không? |
| Change frequency | Hàm có dễ thay đổi hơn khi yêu cầu mới xuất hiện không? |
| Coupling | Refactor có tạo phụ thuộc không mong muốn không? |

Một refactor có thể không làm complexity giảm nhiều nhưng cải thiện đáng kể tên gọi và ranh giới trách nhiệm. Ngược lại, điểm giảm mạnh nhưng test khó hiểu và helper tăng lên có thể là dấu hiệu tối ưu metric thay vì thiết kế.

## 12. Những sai lầm thường gặp khi đặt ngưỡng complexity

1. **Dùng một ngưỡng cho mọi metric:** bỏ qua sự khác nhau giữa cyclomatic, cognitive và nesting.
2. **So sánh điểm giữa các ngôn ngữ hoặc công cụ khác nhau:** định nghĩa và cách tính có thể không tương thích.
3. **Chia hàm theo số dòng:** tạo helper không có ý nghĩa.
4. **Tách từng nhánh thành một hàm:** làm luồng nghiệp vụ phân tán.
5. **Chỉ nhìn complexity tổng thể:** bỏ qua hotspot nằm trong module quan trọng.
6. **Chỉ nhìn hàm có điểm cao nhất:** bỏ qua các hàm có điểm vừa phải nhưng thay đổi liên tục.
7. **Dùng gate để chặn mọi cảnh báo:** khiến nhóm tối ưu chỉ số và tạo ngoại lệ.
8. **Bỏ qua test:** giảm complexity nhưng không kiểm tra hành vi.
9. **Refactor abstraction quá sớm:** gom các quy tắc có lý do thay đổi khác nhau.
10. **Coi complexity thấp là bảo đảm dễ bảo trì:** bỏ qua tên gọi, coupling, trạng thái và trách nhiệm.
11. **Ép legacy code đạt ngưỡng ngay:** tạo công việc lớn không theo rủi ro.
12. **Không ghi nhận ngoại lệ:** làm chính sách khó giải thích và khó rà soát.

## 13. Ví dụ chính sách theo bối cảnh

Các trường hợp dưới đây minh họa cách chọn hành động; không đưa ra ngưỡng số cố định cho mọi dự án.

| Bối cảnh | Tín hiệu complexity | Hành động phù hợp |
|---|---|---|
| Hàm tính tiền có nhiều nhánh biên | Cyclomatic tăng và logic ảnh hưởng dữ liệu tài chính | Review quy tắc, bổ sung test cho từng trường hợp, cân nhắc tách theo khái niệm nghiệp vụ |
| Bộ chuyển đổi dữ liệu có nhiều mapping | Hàm dài nhưng các nhánh là ánh xạ tường minh | Cân nhắc bảng cấu hình hoặc nhóm mapping; không chia mỗi dòng thành helper |
| Hàm điều phối nhiều dịch vụ | Complexity vừa phải nhưng fan-out và coupling cao | Xem lại ranh giới orchestration và dependency |
| Parser xử lý nhiều loại cú pháp | Nhiều nhánh là đặc trưng của grammar | Dùng cấu trúc phân loại rõ, test theo loại token; cân nhắc strategy nếu các nhánh phát triển độc lập |
| Hàm cũ ít thay đổi, có test tốt | Complexity cao nhưng rủi ro thay đổi hiện tại thấp | Theo dõi và lập kế hoạch, không refactor chỉ để đạt điểm |
| Hàm mới trên luồng xác thực | Complexity tăng nhanh và test thiếu nhánh | Yêu cầu review, test và đơn giản hóa trước khi merge nếu rủi ro chưa được kiểm soát |

Ngưỡng và hành động nên được thống nhất trong quality profile, hướng dẫn review và quy trình ngoại lệ để developer biết điều gì được kỳ vọng.

## 14. Checklist chọn ngưỡng và xử lý complexity

Khi cấu hình rule hoặc review một hàm vượt ngưỡng, hãy kiểm tra:

- [ ] Đã xác định đúng metric: cyclomatic, cognitive, nesting hay size.
- [ ] Đã biết đơn vị và cách công cụ tính.
- [ ] Không so sánh trực tiếp điểm từ các công cụ hoặc ngôn ngữ không tương thích.
- [ ] Đã hiểu trách nhiệm và quy tắc nghiệp vụ của hàm.
- [ ] Đã đánh giá rủi ro nếu một nhánh xử lý sai.
- [ ] Đã xem tần suất thay đổi và lịch sử defect.
- [ ] Đã xem test hiện tại có bao phủ các đường đi quan trọng không.
- [ ] Có thể đặt tên cho một khái niệm hoặc trách nhiệm riêng trước khi tách.
- [ ] Việc chia nhỏ làm luồng rõ hơn và không tạo coupling không cần thiết.
- [ ] Không tách helper chỉ để giảm điểm hoặc số dòng.
- [ ] Đã xem complexity của cả hàm mới và hàm gọi.
- [ ] Đã phân biệt New Code với hotspot legacy.
- [ ] Ngưỡng cảnh báo và ngưỡng chặn có hành động rõ ràng.
- [ ] Ngoại lệ có lý do, owner và thời điểm xem lại.
- [ ] Sau refactor, test và phân tích được chạy lại trên đúng revision.
- [ ] Hiệu quả được đánh giá cùng test, review và khả năng thay đổi.

## Kết luận

Ngưỡng complexity cần phản ánh loại metric, ngôn ngữ, trách nhiệm, rủi ro và khả năng kiểm thử của thành phần. Cyclomatic complexity giúp xem số đường đi điều khiển; cognitive complexity tập trung vào nỗ lực đọc hiểu; nesting và function size cung cấp tín hiệu bổ sung. Khi một hàm vượt ngưỡng, nhóm nên điều tra các nhánh, trách nhiệm, dependency và bằng chứng test trước khi quyết định refactor. Chỉ chia nhỏ khi việc đó tạo ra tên gọi, ranh giới hoặc trách nhiệm có ý nghĩa; giữ nguyên cấu trúc khi các nhánh thể hiện trực tiếp một quy tắc dễ hiểu. Quality profile và quality gate nên dùng ngưỡng để phát hiện hotspot và kiểm soát New Code, còn cải tiến legacy code cần được ưu tiên theo rủi ro. Mục tiêu là làm mã dễ hiểu, kiểm thử và thay đổi hơn, không phải chỉ làm cho một con số thấp đi.
