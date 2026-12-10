# Phân loại quy tắc thuộc entity, domain service hoặc use case

Khi chuyển yêu cầu nghiệp vụ thành mã nguồn, một quyết định quan trọng là: **quy tắc này phải nằm trong entity, domain service hay use case?** Cả ba đều có thể chứa logic nghiệp vụ, nhưng chúng bảo vệ những loại quyết định khác nhau. Nếu đặt sai chỗ, entity dễ trở thành cấu trúc dữ liệu thiếu hành vi, domain service trở thành “hộp chứa mọi thứ”, còn use case phình to vì vừa tính toán nghiệp vụ vừa điều khiển database và framework.

Trong **Clean Architecture**, mục tiêu không chỉ là chia mã thành nhiều thư mục. Các **chính sách nghiệp vụ** cần độc lập với giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**. Entity biểu diễn đối tượng cùng những bất biến của nó; domain service biểu diễn quyết định miền nghiệp vụ không có một chủ thể entity phù hợp; use case tổ chức một mục tiêu ứng dụng, cộng tác với các thành phần miền nghiệp vụ thông qua boundary và port. Adapter và composition root phụ trách công nghệ, không nên quyết định thay chính sách của các tầng phía trong.

Bài này thuộc phần **Phân tích nghiệp vụ** và hướng dẫn cách đưa quy tắc vào đúng nơi thông qua câu hỏi phân loại, bảng trách nhiệm, ví dụ mã nguồn, kiểm thử và các trường hợp dễ nhầm.

Sau bài học, bạn có thể:

- Phân biệt **bất biến của đối tượng**, **quyết định nghiệp vụ giữa nhiều khái niệm** và **quy trình ứng dụng**.
- Giải thích khi nào ưu tiên entity, khi nào dùng domain service và khi nào đặt logic ở use case.
- Lập bảng phân loại quy tắc kèm lý do, dữ liệu cần thiết và kiểm thử xác nhận.
- Thiết kế một luồng đặt hàng sử dụng entity, domain service, use case, output port và adapter mà không đưa HTTP/ORM vào phía trong.
- Nhận diện và tái cấu trúc “fat controller”, “anemic domain model”, “god service” và những trường hợp trùng lặp chính sách.

## 1. Đọc yêu cầu dưới dạng những quyết định cụ thể

Giả sử cửa hàng trực tuyến có các yêu cầu:

> Khách đang hoạt động có thể đặt hàng. Mỗi dòng đơn phải có số lượng nguyên dương. Giá sản phẩm lấy từ danh mục của cửa hàng. Khách hạng GOLD được giảm 10% khi tiền hàng đạt 500.000 VND, tối đa giảm 100.000 VND. Đơn được lưu trước khi báo đặt hàng thành công.

Đây không phải một quy tắc duy nhất. Có ít nhất năm quyết định:

1. **Bất biến của đơn:** số lượng mỗi dòng phải là số nguyên dương.
2. **Trạng thái khách hàng:** khách bị đình chỉ không được đặt hàng.
3. **Chính sách định giá:** điều kiện và công thức giảm giá phụ thuộc hạng khách cùng tổng tiền hàng.
4. **Chính sách ứng dụng:** phải lấy giá đáng tin cậy, tính giảm giá, xác nhận đơn rồi lưu.
5. **Cơ chế kỹ thuật:** controller đọc request; adapter truy vấn sản phẩm và ghi dữ liệu vào database.

Nếu gộp tất cả vào một hàm `placeOrder()` trong controller, hệ thống khó phân biệt điều gì phải được giữ khi đổi kênh giao diện và điều gì được phép thay khi đổi công nghệ. **Phân loại quy tắc bắt đầu bằng cách tách câu yêu cầu thành những mệnh đề có thể kiểm tra**, trước khi chọn lớp hoặc thư mục.

## 2. Ba cấp sở hữu logic nghiệp vụ

| Thành phần | Câu hỏi cốt lõi | Đối tượng sở hữu | Ví dụ |
| --- | --- | --- | --- |
| **Entity / value object** | “Điều gì phải luôn đúng với đối tượng hoặc giá trị này?” | Trạng thái, hành vi và bất biến của một khái niệm miền nghiệp vụ. | `Order.addLine()` từ chối số lượng âm; `Order.confirm()` ngăn xác nhận đơn rỗng; `Customer.ensureActive()`. |
| **Domain service** | “Quyết định nghiệp vụ này liên quan nhiều đối tượng/khái niệm và không thuộc tự nhiên về một đối tượng nào?” | Một phép tính, chính sách hoặc hoạt động thuần nghiệp vụ có ngôn ngữ miền rõ ràng. | `DiscountPolicy.calculate(order, customer)` dựa vào tổng tiền đơn và hạng khách. |
| **Use case / application service** | “Để hoàn thành mục tiêu của người dùng, hệ thống phải gọi những bước nào, theo thứ tự nào?” | Điều phối hành động ứng dụng, lấy dữ liệu qua port, giao dịch, quyền thực hiện, kết quả. | `PlaceOrder.execute()` lấy khách và giá sản phẩm, tạo đơn, gọi chính sách giảm giá rồi lưu. |

Ba cấp này **không tạo thành hệ phân loại loại trừ tuyệt đối**. Một quyết định lớn có thể cần:

- Entity bảo vệ một bất biến nội tại.
- Domain service tính toán một chính sách dựa trên nhiều đối tượng.
- Use case bảo đảm đúng trình tự để sử dụng chính sách đó.
- Adapter áp dụng cơ chế lưu trữ hoặc kiểm soát cạnh tranh để kết quả không bị phá vỡ lúc chạy.

Điều quan trọng là mỗi **ý nghĩa chính sách** có một nơi sở hữu rõ ràng, dù các biện pháp bảo vệ có thể tồn tại thêm ở boundary hoặc database.

## 3. Khi nào quy tắc thuộc entity?

**Entity** có danh tính liên tục qua thời gian (ví dụ đơn hàng số `ORD-42`) và thường chịu trách nhiệm giữ trạng thái của chính nó hợp lệ. **Value object** không có danh tính độc lập, thường bảo vệ tính hợp lệ của giá trị như `Money`, `EmailAddress` hoặc `DateRange`. Khi câu hỏi là “đối tượng/giá trị này có thể tồn tại trong trạng thái đó không?”, hãy cân nhắc đặt quy tắc ở đây.

### 3.1. Quy tắc có chủ thể tự nhiên

Ví dụ:

- `Order` không thể có dòng hàng với số lượng bằng 0.
- `Order` không được sửa danh sách hàng sau khi đã xác nhận, nếu đó là quy định của nghiệp vụ.
- `Account` không được rút vượt số dư khả dụng (trong hệ thống có quy tắc này).
- `ReservationPeriod` yêu cầu giờ kết thúc sau giờ bắt đầu.

Ngôn ngữ mô tả quy tắc thường là **“đơn hàng phải…”, “tài khoản không được…”, “khoảng thời gian luôn…”**. Bất cứ caller nào thao tác lên đối tượng cũng phải tuân thủ điều đó.

### 3.2. Hành vi phải bảo vệ trạng thái, không chỉ lưu dữ liệu

Một entity chỉ có getter/setter cho mọi trường và để toàn bộ kiểm tra ở controller dễ trở thành **anemic domain model**. Ví dụ, nếu controller và batch job đều được gọi `order.status = "CONFIRMED"` mà không qua hành vi kiểm tra, các đường vào khác nhau có thể bỏ qua cùng một bất biến.

Một thiết kế rõ hơn là:

~~~ts
class Order {
  private status: "DRAFT" | "CONFIRMED" = "DRAFT";
  private readonly lines: { quantity: number }[] = [];

  addLine(quantity: number): void {
    if (this.status !== "DRAFT") {
      throw new Error("Không thể sửa đơn đã xác nhận");
    }
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("Số lượng phải là số nguyên dương");
    }
    this.lines.push({ quantity });
  }

  confirm(): void {
    if (this.status !== "DRAFT" || this.lines.length === 0) {
      throw new Error("Không thể xác nhận đơn không hợp lệ");
    }
    this.status = "CONFIRMED";
  }
}
~~~

Ví dụ rút gọn để minh họa hành vi. Khi hệ thống có tiền tệ, giá sản phẩm, hoàn tiền hoặc sửa đơn, entity sẽ cần thêm mô hình trạng thái và bất biến phù hợp.

### 3.3. Một entity có thể tương tác với dữ liệu khác

Không nên suy ra rằng **“quy tắc cần hai tham số thì phải là domain service”**. Entity hoàn toàn có thể nhận một value object, thông số hoặc đối tượng miền nghiệp vụ làm đầu vào cho hành vi của mình, miễn là nó vẫn chịu trách nhiệm tự nhiên về kết quả.

Ví dụ, `order.applyDiscount(discountAmount)` có thể kiểm tra số tiền giảm không âm và không vượt tổng tiền đơn. Đó là bất biến của `Order`, dù số tiền giảm có thể do một domain service tính trước.

Nếu quy tắc liên quan nhiều **aggregate** (các cụm đối tượng có ranh giới nhất quán riêng), cần cân nhắc liệu entity có thực sự sở hữu quyết định tổng thể hay chỉ đang bị gán thêm trách nhiệm của toàn hệ thống.

## 4. Khi nào quy tắc thuộc domain service?

**Domain service** là một khái niệm trong mô hình miền, biểu diễn một chính sách hoặc hoạt động nghiệp vụ mà không có entity/value object đơn lẻ nào sở hữu tự nhiên. Nó mang **ngôn ngữ nghiệp vụ**, không phải tên cơ chế kỹ thuật.

Domain service thường phù hợp khi:

- Quy tắc ra quyết định dựa trên thông tin của **nhiều entity/value object** hoặc một tập dữ liệu miền.
- Gán quy tắc vào một entity sẽ khiến entity đó phải biết quá nhiều về miền của đối tượng khác.
- Quy tắc là một phép tính hay chính sách độc lập, được đặt tên bằng khái niệm thực của nghiệp vụ.
- Cùng một quy tắc cần được gọi từ nhiều use case, nhưng **tái sử dụng đơn thuần không phải điều kiện bắt buộc**.

Ví dụ:

- `DiscountPolicy` tính giảm giá dựa trên đơn hàng và hạng khách.
- `TransferFeePolicy` tính phí dựa trên tài khoản nguồn, tài khoản đích và loại giao dịch.
- `LoanEligibilityPolicy` quyết định khả năng mượn dựa trên thành viên, bản sao sách và số khoản mượn đang hoạt động.
- `ExchangeRateConversion` áp dụng quy tắc chuyển đổi tiền khi tỷ giá và chính sách làm tròn được cung cấp.

### 4.1. Domain service nên tập trung vào quyết định nghiệp vụ

Một domain service lý tưởng thường dễ kiểm thử bằng đầu vào/đầu ra, không biết HTTP và không gọi SDK hạ tầng. **“Không giữ trạng thái”** là đặc điểm thường gặp, nhưng không phải định nghĩa duy nhất. Có thể có domain service phụ thuộc vào các abstraction thuộc miền nghiệp vụ nếu bài toán thực sự cần, nhưng không nên đưa ORM hoặc API framework trực tiếp vào domain.

Chẳng hạn:

~~~ts
type CustomerTier = "STANDARD" | "GOLD";

class DiscountPolicy {
  calculate(subtotalVnd: number, tier: CustomerTier): number {
    if (tier !== "GOLD" || subtotalVnd < 500_000) return 0;
    return Math.min(Math.floor(subtotalVnd / 10), 100_000);
  }
}
~~~

Quy tắc giả định: khách GOLD được giảm 10% khi tiền hàng đạt 500.000 VND, tối đa 100.000 VND. `DiscountPolicy` không truy vấn database để tự tìm khách hay mặt hàng: **use case cung cấp dữ liệu cần thiết; domain service đưa ra quyết định**.

Trong hệ thống lớn, service có thể nhận `Order` và `Customer` thay cho các giá trị nguyên thủy nếu điều đó giúp mô tả chính sách rõ hơn. Trong mọi trường hợp, thuật toán phải quy định đơn vị tiền và cách làm tròn. Ví dụ này dùng số nguyên VND không âm; hệ thống tiền tệ phức tạp nên dùng value object tiền và kiểu số chính xác phù hợp.

### 4.2. Domain service không phải “nơi chứa logic còn thừa”

Một lớp tên `CommonDomainService` với các phương thức `sendEmail`, `saveOrder`, `validateRequest` và `calculateDiscount` đang gom những lý do thay đổi không liên quan.

Domain service không có nghĩa là:

- Bất kỳ lớp nào kết thúc bằng `Service`.
- Một use case được đặt trong thư mục `domain`.
- Một wrapper gọi repository rồi trả nguyên dữ liệu.
- Nơi chuyển tất cả hành vi khỏi entity để entity chỉ còn thuộc tính.

Hãy đặt tên theo **quy tắc được sở hữu**, ví dụ `DiscountPolicy`, `LateFeeCalculator` hoặc `LoanEligibilityPolicy`. Nếu không thể phát biểu trách nhiệm của service bằng một câu nghiệp vụ rõ ràng, nên xem lại ranh giới của nó.

## 5. Khi nào quy tắc thuộc use case?

**Use case** (còn gọi *application service* hoặc *interactor*) biểu diễn một mục tiêu cụ thể của tác nhân sử dụng hệ thống: đặt hàng, hủy đơn, mượn sách, duyệt khoản chi, tạo hóa đơn.

Một use case thường:

1. Nhận **input DTO** đã được chuyển từ một kênh đầu vào; xác định danh tính hoặc ngữ cảnh đáng tin cậy.
2. Kiểm tra điều kiện truy cập hoặc điều kiện cấp ứng dụng.
3. Lấy entity và dữ liệu cần thiết qua **output port**.
4. Gọi hành vi entity và domain service để áp dụng chính sách.
5. Điều phối persistence, transaction, thông báo hoặc sự kiện theo một hợp đồng nhất quán.
6. Trả **output DTO** hoặc lỗi có ý nghĩa cho adapter phía ngoài.

**Use case cũng chứa chính sách**, đặc biệt là **quy tắc ứng dụng**: thao tác nào được thực hiện trong bối cảnh nào, thứ tự bước nào bắt buộc, khi nào kết thúc hoặc hủy bỏ quy trình. Vì vậy, không nên xem use case là một lớp không được có điều kiện `if`.

### 5.1. Điều phối không đồng nghĩa chỉ chuyển tiếp

Ví dụ đặt hàng:

~~~text
Receive trusted customer ID and requested items
  -> Load customer
  -> Check permission / customer eligibility
  -> Obtain current trusted product prices
  -> Build Order and validate its invariants
  -> Calculate discount using domain policy
  -> Confirm order
  -> Persist using OrderStore port
  -> Return order ID and payable amount
~~~

**Thứ tự là chính sách ứng dụng**: không được dùng giá do trình duyệt tự đưa để tính tiền; không báo thành công khi chưa lưu đơn theo cam kết. Nhưng use case không nên tự viết công thức giảm giá hoặc truy vấn SQL vì đó là hai trách nhiệm có lý do thay đổi khác nhau.

### 5.2. Phân quyền và giao dịch thường có hai lớp trách nhiệm

- **Authentication (xác thực danh tính)**: adapter nhận token/cookie/chứng chỉ và biến thành dữ liệu caller đã được xác minh. Không được tin `customerId` tự khai trong body.
- **Authorization (quyết định quyền)**: use case hoặc domain policy quyết định người gọi có được thao tác lên đối tượng cụ thể hay không. Các bất biến vốn thuộc entity tiếp tục được entity bảo vệ.
- **Tính nhất quán giao dịch**: use case nêu thao tác nào phải thành công cùng nhau; port và adapter hiện thực transaction, khóa hoặc cơ chế outbox.

Chẳng hạn, “không bán vượt số lượng tồn có thể cấp” là yêu cầu nghiệp vụ; giữ số lượng không âm thuộc domain, còn thực thi nhiều yêu cầu đồng thời thường cần thao tác nguyên tử trong adapter. Việc có entity kiểm tra một bất biến **không tự bảo đảm** an toàn cạnh tranh tại database.

## 6. Cây quyết định phân loại một quy tắc

Có thể đi từ yêu cầu đến owner theo trình tự:

~~~mermaid
flowchart TD
    A["Một quy tắc hoặc hành động cần phân loại"] --> B{"Đây là cơ chế giao thức, persistence, SDK hay lắp ghép?"}
    B -->|"Có"| OUT["Adapter / framework / composition root"]
    B -->|"Không"| C{"Nó bảo vệ bất biến hoặc hành vi tự nhiên của một entity/value object?"}
    C -->|"Có"| E["Entity / Value Object"]
    C -->|"Không"| D{"Nó là quyết định miền nghiệp vụ không có chủ thể entity phù hợp?"}
    D -->|"Có"| DS["Domain Service / Domain Policy"]
    D -->|"Không"| U{"Nó điều phối mục tiêu, quyền, thứ tự, I/O hoặc transaction của một use case?"}
    U -->|"Có"| UC["Use Case / Application Service"]
    U -->|"Chưa rõ"| R["Tách lại câu yêu cầu, xác định actor và lý do thay đổi"]
~~~

Sơ đồ là **hướng dẫn đặt câu hỏi**, không phải thuật toán phân loại đúng cho mọi miền nghiệp vụ. Một mục yêu cầu có thể vừa chứa quy tắc nghiệp vụ vừa chứa cơ chế. Khi đó hãy tách thành các quyết định nhỏ trước khi gán owner.

### 6.1. Năm câu hỏi kiểm tra quyết định

1. **Chủ thể của quy tắc:** ta đang nói “đơn hàng phải…” hay “để đặt hàng, ứng dụng phải…”?
2. **Dữ liệu cần dùng:** chỉ trạng thái của một đối tượng, hay dữ liệu từ nhiều khái niệm miền, hay dữ liệu phải gọi qua port?
3. **Lý do thay đổi:** chuyên gia nghiệp vụ thay một phép tính, hay đội sản phẩm thay trình tự chức năng, hay đội kỹ thuật thay database?
4. **Phạm vi đúng:** quy tắc phải đúng với mọi thao tác lên entity, hay chỉ với một use case cụ thể?
5. **Kiểm thử độc lập:** có thể kiểm thử quyết định với entity/domain service mà không khởi động framework không? Use case có thể kiểm thử bằng fake port không?

Nếu hai phương án đều có vẻ hợp lý, ưu tiên phương án giữ **bất biến gần dữ liệu cần bảo vệ**, biểu diễn **quyết định nghiệp vụ bằng ngôn ngữ miền** và giảm phụ thuộc qua boundary. Không có quy tắc nào bắt buộc “cứ liên quan hai entity là domain service” hay “cứ gọi repository là use case” mà không xét ngữ cảnh.

## 7. Lập bảng phân loại trước khi viết mã

Với use case đặt hàng ở đầu bài, có thể lập bảng:

| ID | Quy tắc / quyết định | Owner đề xuất | Vì sao? | Kiểm thử chính |
| --- | --- | --- | --- | --- |
| R1 | Số lượng dòng hàng phải nguyên dương. | **Order entity** (hoặc `OrderLine` value object). | Bất biến dữ liệu đơn hàng; mọi đường tạo/sửa đơn đều cần giữ. | Thêm số lượng 0, âm, số thực phải bị từ chối. |
| R2 | Không thêm dòng sau khi đơn đã xác nhận. | **Order entity**. | Quy tắc chuyển trạng thái và khả năng sửa đơn. | Xác nhận rồi gọi `addLine` bị từ chối. |
| R3 | Đơn không rỗng mới được xác nhận. | **Order entity**. | Bất biến vòng đời đơn. | `confirm()` trên đơn rỗng thất bại. |
| R4 | Khách bị đình chỉ không được thực hiện hoạt động đặt hàng. | **Customer entity** bảo vệ trạng thái; **use case** gọi kiểm tra trong luồng đặt. | Chính sách trạng thái của khách và điểm áp dụng mục tiêu đặt hàng. | Customer `SUSPENDED` bị từ chối, không lưu đơn. |
| R5 | Khách GOLD giảm 10% nếu tiền hàng đạt 500.000 VND, tối đa 100.000 VND. | **DiscountPolicy domain service**. | Quy tắc dựa trên cả đơn và hạng khách, không gắn tự nhiên với một đối tượng duy nhất. | Dưới ngưỡng, đúng ngưỡng, vượt trần. |
| R6 | Số tiền giảm không thể âm hoặc lớn hơn tiền hàng. | **Order entity**. | Bất biến số tiền đơn dù discount được tính từ đâu. | `confirm(discount)` với giá trị không hợp lệ bị từ chối. |
| R7 | Lấy giá bán hiện hành từ danh mục đáng tin cậy. | **PlaceOrder use case** quyết định nguồn; **ProductCatalog port** mô tả nhu cầu. | Điều phối ứng dụng và ranh giới I/O. | Không nhận giá do client tự đưa; giá thiếu bị xử lý. |
| R8 | Giá và dữ liệu mặt hàng được truy vấn qua database/HTTP. | **Catalog adapter**. | Cơ chế tích hợp cụ thể, không phải thuật toán giá nghiệp vụ. | Integration/contract test của adapter. |
| R9 | Lấy khách, dựng đơn, áp dụng chính sách, lưu rồi trả kết quả. | **PlaceOrder use case**. | Trình tự của mục tiêu ứng dụng. | Fake port ghi nhận thứ tự và kết quả. |
| R10 | Lưu đơn bền vững, lưu cùng giá chốt và giảm giá. | **Use case** nêu cam kết; **OrderStore port/adapter** hiện thực. | Ý nghĩa thành công và cơ chế lưu trữ khác nhau. | Kiểm thử tích hợp transaction và dữ liệu lưu. |
| R11 | Nhận token và xác minh danh tính khách. | **Input/auth adapter**. | Giao thức và cơ chế định danh. | Token sai không gọi use case. |
| R12 | Chuyển lỗi nghiệp vụ thành HTTP status và JSON. | **HTTP adapter/presenter**. | Trách nhiệm giao thức; use case không nên biết HTTP. | Mapping 400/403/409 tùy hợp đồng. |

**Cách đọc R4 và R10:** một dòng có thể nêu **owner của ý nghĩa** và nơi **thực thi hoặc gọi**. Điều đó không có nghĩa được sao chép cùng điều kiện ở nhiều thành phần độc lập. Ví dụ, `Customer` bảo vệ ý nghĩa trạng thái `SUSPENDED`; `PlaceOrder` phải gọi hành vi đó vì đây là mục tiêu liên quan đến khách.

Đây là bảng phân loại để phân tích nghiệp vụ, không phải bảng phân công nhân sự. Có thể thêm cột “actor yêu cầu thay đổi”, “input cần thiết”, “dữ liệu qua port” và “rủi ro cạnh tranh” nếu đang review một hệ thống lớn.

## 8. Ví dụ xuyên suốt bằng TypeScript

Các đoạn dưới đây thể hiện **cùng một thiết kế** ở nhiều tầng; tên class và chữ ký có thể ghép lại thành dự án TypeScript. Ví dụ cố ý không chọn một HTTP framework hay ORM cụ thể để tập trung vào Dependency Rule.

Giả định để khoanh vùng: tiền dùng số nguyên VND; một đơn có tổng tiền hàng không vượt 10 tỷ VND trong ví dụ; sản phẩm không quản lý tồn kho tại thời điểm đặt; chính sách GOLD chỉ giảm trên tiền hàng, chưa gồm thuế và vận chuyển; xử lý thanh toán ngoài phạm vi. Hệ thống thương mại thực tế phải bổ sung những quy tắc còn thiếu.

### 8.1. Entity giữ bất biến và hành vi có chủ thể

~~~ts
// domain/order.ts
export type OrderLine = Readonly<{
  productId: string;
  quantity: number;
  unitPriceVnd: number;
}>;

export class InvalidOrder extends Error {}

export class Order {
  private state: "DRAFT" | "CONFIRMED" = "DRAFT";
  private readonly items: OrderLine[] = [];
  private discount = 0;

  constructor(
    public readonly id: string,
    public readonly customerId: string,
  ) {
    if (!id.trim() || !customerId.trim()) {
      throw new InvalidOrder("Thiếu định danh đơn hoặc khách hàng");
    }
  }

  addLine(productId: string, quantity: number, unitPriceVnd: number): void {
    if (this.state !== "DRAFT") {
      throw new InvalidOrder("Không thể sửa đơn đã xác nhận");
    }
    if (!productId.trim() ||
        !Number.isSafeInteger(quantity) || quantity <= 0 ||
        !Number.isSafeInteger(unitPriceVnd) || unitPriceVnd < 0) {
      throw new InvalidOrder("Dòng đơn hàng không hợp lệ");
    }

    const nextSubtotal = this.subtotalVnd + quantity * unitPriceVnd;
    if (!Number.isSafeInteger(nextSubtotal) ||
        nextSubtotal > 10_000_000_000) {
      throw new InvalidOrder("Giá trị đơn vượt giới hạn hỗ trợ");
    }
    this.items.push({ productId, quantity, unitPriceVnd });
  }

  get subtotalVnd(): number {
    return this.items.reduce(
      (sum, item) => sum + item.quantity * item.unitPriceVnd,
      0,
    );
  }

  get totalVnd(): number {
    return this.subtotalVnd - this.discount;
  }

  get discountVnd(): number {
    return this.discount;
  }

  get status(): "DRAFT" | "CONFIRMED" {
    return this.state;
  }

  get lines(): readonly OrderLine[] {
    return this.items.map((item) => ({ ...item }));
  }

  confirm(discountVnd: number): void {
    if (this.state !== "DRAFT" || this.items.length === 0) {
      throw new InvalidOrder("Chỉ xác nhận đơn nháp có hàng hóa");
    }
    if (!Number.isSafeInteger(discountVnd) ||
        discountVnd < 0 ||
        discountVnd > this.subtotalVnd) {
      throw new InvalidOrder("Số tiền giảm không hợp lệ");
    }
    this.discount = discountVnd;
    this.state = "CONFIRMED";
  }
}
~~~

Lưu ý: `Order` **không tự biết khách thuộc hạng GOLD hay STANDARD**, và cũng không cần biết cách tra giá bán trong cơ sở dữ liệu. Nó bảo vệ các điều kiện luôn đúng với bản thân: dòng hàng hợp lệ, không sửa sau xác nhận, không giảm âm hoặc giảm vượt tổng tiền.

Để tránh sai số dấu phẩy động, hệ thống tiền tệ phức tạp nên dùng `Money` value object, đơn vị nhỏ nhất phù hợp và kiểu số nguyên có giới hạn được quản lý rõ. Ví dụ áp dụng ngưỡng 10 tỷ để phép tính `Number` không vượt vùng an toàn.

### 8.2. Customer entity sở hữu trạng thái riêng

~~~ts
// domain/customer.ts
export type CustomerTier = "STANDARD" | "GOLD";

export class CustomerSuspended extends Error {}

export class Customer {
  constructor(
    public readonly id: string,
    public readonly tier: CustomerTier,
    private readonly state: "ACTIVE" | "SUSPENDED",
  ) {}

  ensureCanOrder(): void {
    if (this.state !== "ACTIVE") {
      throw new CustomerSuspended("Khách hàng không được đặt hàng");
    }
  }
}
~~~

Khách hàng biết trạng thái và hạng thành viên của mình. `Customer.ensureCanOrder()` diễn đạt chính sách gắn với khách; use case chọn thời điểm phải thực hiện kiểm tra. Nếu quy tắc đình chỉ của hệ thống chỉ có ý nghĩa riêng khi đặt hàng, có thể lựa chọn một domain policy hoặc use case thay thế, nhưng cần tránh để mỗi controller tự diễn giải trạng thái.

### 8.3. Domain service quyết định chính sách liên quan hai entity

~~~ts
// domain/discount-policy.ts
import { Order } from "./order";
import { Customer } from "./customer";

export class DiscountPolicy {
  calculate(order: Order, customer: Customer): number {
    if (customer.tier !== "GOLD" || order.subtotalVnd < 500_000) {
      return 0;
    }
    return Math.min(Math.floor(order.subtotalVnd / 10), 100_000);
  }
}
~~~

Quy tắc tính giảm giá cần thông tin **đơn hàng** và **hạng khách**, nhưng không cần biết SQL hay request. Nó không lấy dữ liệu thay cho use case, không lưu đơn và không trả HTTP response.

Có thể đặt công thức trong `Order` nếu miền nghiệp vụ thật xác định giá ưu đãi luôn là trách nhiệm của đơn và việc truyền hạng khách chỉ là một phần đầu vào. Việc chọn domain service trong ví dụ này nhằm thể hiện một **chính sách định giá liên quan hai khái niệm có thể phát triển độc lập**. Tiêu chí quan trọng là *ai sở hữu ý nghĩa quy tắc* và *nó cần biết những dữ liệu gì*, không phải đếm số class.

### 8.4. Application định nghĩa port của những gì nó cần

~~~ts
// application/ports.ts
import { Customer } from "../domain/customer";
import { Order } from "../domain/order";

export interface CustomerReader {
  findById(id: string): Promise<Customer | null>;
}

export interface ProductCatalog {
  getPrices(
    ids: readonly string[],
  ): Promise<ReadonlyMap<string, number>>;
}

export interface OrderWriter {
  save(order: Order): Promise<void>;
}

export interface OrderIdGenerator {
  next(): string;
}
~~~

Use case **sở hữu nhu cầu giao tiếp**, được thể hiện qua `CustomerReader`, `ProductCatalog`, `OrderWriter` và `OrderIdGenerator`. SQL adapter hoặc HTTP client adapter thuộc vòng ngoài sẽ triển khai chúng. Một port nên phản ánh hành động cần thiết bằng ngôn ngữ nghiệp vụ, thay vì sao chép API của ORM.

### 8.5. Use case điều phối mà không tính lại công thức miền

~~~ts
// application/place-order.ts
import { CustomerSuspended } from "../domain/customer";
import { DiscountPolicy } from "../domain/discount-policy";
import { Order, InvalidOrder } from "../domain/order";
import type {
  CustomerReader, ProductCatalog, OrderWriter, OrderIdGenerator,
} from "./ports";

export type PlaceOrderInput = Readonly<{
  actor: Readonly<{ customerId: string }>;
  lines: readonly { productId: string; quantity: number }[];
}>;

export type PlaceOrderOutput = Readonly<{
  orderId: string;
  totalVnd: number;
  discountVnd: number;
}>;

export class CustomerNotFound extends Error {}
export class ProductNotFound extends Error {}

export class PlaceOrder {
  constructor(
    private readonly customers: CustomerReader,
    private readonly catalog: ProductCatalog,
    private readonly orders: OrderWriter,
    private readonly ids: OrderIdGenerator,
    private readonly discounts: DiscountPolicy,
  ) {}

  async execute(input: PlaceOrderInput): Promise<PlaceOrderOutput> {
    if (!input.actor?.customerId?.trim() ||
        !Array.isArray(input.lines) || input.lines.length === 0) {
      throw new InvalidOrder("Thiếu khách hàng hoặc sản phẩm");
    }

    const customer = await this.customers.findById(input.actor.customerId);
    if (customer === null) throw new CustomerNotFound();
    customer.ensureCanOrder();

    const prices = await this.catalog.getPrices(
      input.lines.map((line) => line.productId),
    );
    const order = new Order(this.ids.next(), customer.id);

    for (const item of input.lines) {
      const unitPriceVnd = prices.get(item.productId);
      if (unitPriceVnd === undefined) throw new ProductNotFound();
      order.addLine(item.productId, item.quantity, unitPriceVnd);
    }

    const discountVnd = this.discounts.calculate(order, customer);
    order.confirm(discountVnd);
    await this.orders.save(order);

    return {
      orderId: order.id,
      totalVnd: order.totalVnd,
      discountVnd: order.discountVnd,
    };
  }
}
~~~

**Phân loại logic trong ví dụ:**

- `PlaceOrder` quyết định **trình tự** lấy khách, lấy giá, dựng và lưu đơn. Đó là quy tắc ứng dụng.
- `Customer.ensureCanOrder()` bảo vệ trạng thái khách; `Order.addLine()` và `Order.confirm()` bảo vệ trạng thái đơn. Đó là quy tắc entity.
- `DiscountPolicy.calculate()` quyết định giảm giá liên quan đơn và khách. Đó là domain service.
- Các port cho biết use case cần khả năng nào; không chứa SQL hoặc HTTP.

Các điều kiện đầu vào thô như cấu trúc JSON, độ dài payload, tên trường và xác thực token được xử lý ở input adapter. `actor.customerId` trong ví dụ phải được tạo từ **nguồn xác thực đáng tin cậy**; không lấy trực tiếp từ field `customerId` do người dùng tự gửi. Use case vẫn kiểm tra các điều kiện thiết yếu để không bị phụ thuộc hoàn toàn vào một controller cụ thể.

### 8.6. Adapter và composition root giữ chi tiết bên ngoài

HTTP controller có thể chuyển một request đã xác thực thành `PlaceOrderInput`:

~~~ts
// infrastructure/http/order-route.ts (mã minh họa)
router.post("/orders", async (request, response, next) => {
  try {
    const output = await placeOrder.execute({
      actor: { customerId: request.auth.customerId },
      lines: request.body.lines,
    });
    response.status(201).json(output);
  } catch (error) {
    next(error);
  }
});
~~~

Đoạn mã giả định middleware đã xác thực `request.auth` và lớp giao tiếp có kiểm tra sơ bộ request. Error handler ánh xạ lỗi của application/domain sang trạng thái HTTP phù hợp. Controller không tự tính mức giảm giá và không tự quyết định trạng thái khách.

Adapter lưu đơn có thể dùng một database transaction để ghi cả header và các dòng đơn:

~~~ts
// infrastructure/sql/sql-order-writer.ts (mã minh họa)
import type { OrderWriter } from "../../application/ports";
import type { Order } from "../../domain/order";

export class SqlOrderWriter implements OrderWriter {
  constructor(private readonly db: Database) {}

  async save(order: Order): Promise<void> {
    await this.db.transaction(async (tx) => {
      await tx.insertOrder({
        id: order.id,
        customerId: order.customerId,
        status: order.status,
        subtotalVnd: order.subtotalVnd,
        discountVnd: order.discountVnd,
        totalVnd: order.totalVnd,
      });
      for (const line of order.lines) {
        await tx.insertOrderLine(order.id, line);
      }
    });
  }
}
~~~

`Database`, `tx.insertOrder` và `tx.insertOrderLine` là API minh họa, không phải phương thức chuẩn của một ORM. Adapter hiện thực **cơ chế** ghi và mapping dữ liệu; application yêu cầu **cam kết** lưu đơn thành công trước khi trả kết quả. Nếu giao dịch lỗi, adapter không được âm thầm trả thành công.

Composition root đặt ở vòng ngoài:

~~~ts
// infrastructure/bootstrap.ts (mã minh họa)
const db = connectDatabase(config.databaseUrl);
const placeOrder = new PlaceOrder(
  new SqlCustomerReader(db),
  new SqlProductCatalog(db),
  new SqlOrderWriter(db),
  new UuidOrderIdGenerator(),
  new DiscountPolicy(),
);
registerOrderRoute(placeOrder);
~~~

Composition root được phép tham chiếu cả interface phía trong và adapter phía ngoài để lắp ghép; domain/use case không import chính composition root. Đó là chiều phụ thuộc được Clean Architecture yêu cầu.

~~~mermaid
flowchart TB
    subgraph INF["Framework và Interface Adapters"]
        HTTP["HTTP Controller"]
        SQL["SQL Customer/Catalog/Order Adapters"]
        CR["Composition Root"]
    end
    subgraph APP["Application"]
        UC["PlaceOrder Use Case"]
        PORT["CustomerReader / ProductCatalog / OrderWriter"]
    end
    subgraph DOM["Domain"]
        ORDER["Order Entity"]
        CUSTOMER["Customer Entity"]
        DP["DiscountPolicy Domain Service"]
    end
    HTTP --> UC
    UC --> PORT
    UC --> ORDER
    UC --> CUSTOMER
    UC --> DP
    DP --> ORDER
    DP --> CUSTOMER
    SQL -. "implements" .-> PORT
    CR --> HTTP
    CR --> SQL
    CR --> UC
~~~

Sơ đồ thể hiện **chiều phụ thuộc mã nguồn**, không phải thứ tự lời gọi lúc chạy. Khi `PlaceOrder` gọi `OrderWriter.save()`, đối tượng SQL cụ thể thực thi ở vòng ngoài, nhưng type của adapter mới phụ thuộc vào port của application, không phải ngược lại.

## 9. Kiểm thử đúng loại quy tắc ở đúng ranh giới

Một lợi ích lớn khi phân loại chính xác là biết **kiểm thử nào phải tồn tại và cần giả lập gì**.

| Loại logic | Kiểm thử ưu tiên | Cần database/framework thật? | Ví dụ |
| --- | --- | --- | --- |
| Entity / value object | Unit test bất biến và chuyển trạng thái. | Không. | Không thêm số lượng 0, không sửa đơn sau xác nhận. |
| Domain service | Unit test bảng quyết định và trường hợp biên. | Không nếu service thuần. | GOLD tại ngưỡng 500.000; trên ngưỡng; chạm mức trần. |
| Use case | Unit test điều phối bằng fake port và các nhánh kết quả. | Không. | Khách bị đình chỉ không lưu; lấy giá từ catalog; tạo đơn và lưu. |
| Output adapter | Integration/contract test với hạ tầng thực. | Có, khi kiểm thử hiện thực thật. | Ghi header/line trong transaction; mapping không làm mất giá chốt. |
| HTTP adapter | Test request mapping, xác thực và status/lỗi trả về. | Dùng framework test hoặc kiểm thử tích hợp phù hợp. | Body sai, token thiếu, kết quả 201, lỗi có mã đúng. |
| Kiến trúc | Quy tắc import/module dependency. | Không cần hạ tầng nếu có công cụ kiểm tra tĩnh. | Domain không import ORM; application không import controller. |

### 9.1. Unit test entity và domain service

~~~ts
// Mã minh họa, giả định đã import các lớp và node:assert/strict.
const order = new Order("order-1", "customer-1");
assert.throws(() => order.addLine("book", 0, 300_000), InvalidOrder);

order.addLine("book", 2, 300_000);
const gold = new Customer("customer-1", "GOLD", "ACTIVE");
const policy = new DiscountPolicy();

assert.equal(order.subtotalVnd, 600_000);
assert.equal(policy.calculate(order, gold), 60_000);

order.confirm(60_000);
assert.equal(order.totalVnd, 540_000);
assert.throws(() => order.addLine("pen", 1, 10_000), InvalidOrder);

const standard = new Customer("customer-2", "STANDARD", "ACTIVE");
assert.equal(policy.calculate(order, standard), 0);
~~~

Cần bổ sung các mốc **499.999**, **500.000** và mức tổng tiền khiến giảm giá đạt trần **100.000**. Mỗi bài test nên thể hiện một phát biểu nghiệp vụ, ví dụ “GOLD dưới ngưỡng không được giảm” hoặc “số tiền giảm không vượt mức trần”.

### 9.2. Unit test use case bằng fake port

~~~ts
const savedOrders: Order[] = [];
const useCase = new PlaceOrder(
  {
    async findById(id) {
      return new Customer(id, "GOLD", "ACTIVE");
    },
  },
  {
    async getPrices() {
      return new Map([["book", 600_000]]);
    },
  },
  {
    async save(order) {
      savedOrders.push(order);
    },
  },
  { next: () => "order-42" },
  new DiscountPolicy(),
);

const result = await useCase.execute({
  actor: { customerId: "customer-1" },
  lines: [{ productId: "book", quantity: 2 }],
});

assert.deepEqual(result, {
  orderId: "order-42",
  totalVnd: 1_100_000,
  discountVnd: 100_000,
});
assert.equal(savedOrders.length, 1);
assert.equal(savedOrders[0].status, "CONFIRMED");
~~~

Fake port chỉ chứng minh use case sử dụng hợp đồng đúng; nó **không chứng minh SQL adapter có transaction**. Kiểm thử tích hợp riêng phải xác minh rằng lỗi ghi một dòng làm rollback toàn bộ đơn, các giá trị được lưu đúng và các trạng thái cạnh tranh được xử lý theo yêu cầu.

### 9.3. Kiểm thử “logic đặt sai tầng”

Ngoài kiểm thử hành vi, có thể thiết lập kiến trúc test hoặc quy tắc lint/module:

- `domain/**` không import `application/**`, `infrastructure/**`, `express`, `prisma` hoặc framework cụ thể.
- `application/**` chỉ import domain và abstraction phù hợp; không import SQL adapter.
- Adapter hiện thực port do phía trong định nghĩa.
- Composition root được phép biết các adapter và use case để lắp ghép.

Mã đặt trong thư mục `domain` nhưng import ORM vẫn vi phạm ý nghĩa tách lớp. Ngược lại, một domain service tính toán thuần có thể được hiện thực bằng hàm mà không bắt buộc tạo class, miễn là phụ thuộc đúng chiều và trách nhiệm rõ.

## 10. Các tình huống khó phân loại

### 10.1. Quy tắc “khách không được đặt quá 5 đơn mỗi ngày”

Đây là **chính sách nghiệp vụ**, nhưng cần thông tin về nhiều đơn hoặc lịch sử của khách. Có một số thiết kế hợp lý:

- Nếu `Customer` hoặc một aggregate **đã sở hữu** bộ đếm đơn theo ngày và bảo đảm tính nhất quán, entity có thể tự bảo vệ giới hạn.
- Nếu cần dữ liệu của nhiều đơn không nằm trong một aggregate, một `DailyOrderLimitPolicy` ở domain có thể nhận số đơn đã đặt trong ngày và xác định điều kiện cho phép.
- `PlaceOrder` lấy số liệu qua port và gọi chính sách trước khi lưu; adapter đảm bảo thao tác nguyên tử cần thiết khi nhiều yêu cầu chạy đồng thời.

Không nên cho domain service import thẳng `PrismaClient` để đếm đơn chỉ vì nó “cần dữ liệu”. Domain service giữ **quy tắc giới hạn**; application hoặc một abstraction domain được thiết kế đúng chịu trách nhiệm cung cấp thông tin cần thiết.

**Cảnh báo cạnh tranh:** đọc bộ đếm rồi kiểm tra ở application vẫn có thể cho hai yêu cầu song song cùng vượt hạn mức. Cần bảo đảm atomicity ở cơ chế ghi, chẳng hạn khóa/transaction hoặc thao tác cập nhật có điều kiện; test unit policy không thay thế được test tích hợp concurrency.

### 10.2. Quy tắc “người dùng chỉ hủy đơn của mình”

Đây thường là **authorization ở cấp đối tượng**. Use case biết người thực hiện và mục tiêu thao tác, nên có thể kiểm tra quyền hoặc gọi một domain policy dùng chung. `Order` vẫn giữ quy tắc trạng thái “đơn đã giao không được hủy”.

Middleware xác thực JWT thuộc adapter. Không để điều kiện duy nhất kiểm tra chủ đơn nằm trong một controller HTTP, vì luồng CLI hoặc background worker có thể bỏ qua.

### 10.3. Quy tắc “phí vận chuyển phụ thuộc địa chỉ, trọng lượng và đối tác giao hàng”

Tách hai phần:

1. **Chính sách tính phí** thuộc domain service nếu công thức thuộc nghiệp vụ, dựa trên trọng lượng, vùng giao và loại dịch vụ.
2. **Lấy báo giá từ hãng vận chuyển** là I/O qua port và adapter. Use case gọi port, chuyển kết quả về dạng dữ liệu nghiệp vụ rồi dùng chính sách nếu cần.

Nếu mức phí hoàn toàn do nhà vận chuyển quyết định theo API của họ, domain có thể chỉ có quy tắc chọn và chấp nhận báo giá; không nên tự nhân bản công thức không thuộc quyền sở hữu của hệ thống.

### 10.4. Quy tắc “phải ghi log khi đơn được xác nhận”

Cần phân biệt:

- **Audit nghiệp vụ:** “mỗi lần xác nhận phải có bằng chứng ai đã thực hiện, lúc nào và kết quả gì” có thể là yêu cầu nghiệp vụ và nhất quán do use case xác định.
- **Telemetry kỹ thuật:** trace, metric, log phục vụ vận hành do adapter/hạ tầng thực hiện.

Domain có thể phát sinh một domain event `OrderConfirmed` nếu hữu ích, nhưng việc phát message ra broker hoặc lưu outbox là cơ chế cần phối hợp với use case và adapter. Một domain event trong bộ nhớ tự nó không bảo đảm sự kiện được chuyển đi an toàn.

### 10.5. Quy tắc “đơn đặt hàng phải được thanh toán trước khi xuất kho”

Trạng thái “đơn đã thanh toán” và “đơn được phép xuất kho” có thể là bất biến/chính sách miền. Nhưng việc **gọi cổng thanh toán, chờ webhook, cập nhật đơn và gửi lệnh xuất kho** là một quy trình ứng dụng, thường có nhiều use case hoặc workflow dài hạn.

Nếu gồm nhiều dịch vụ và thời điểm khác nhau, cần xác định rõ trạng thái, idempotency, retry và cơ chế bù trừ. Không nhét một workflow mạng dài vào entity chỉ vì nó mang ý nghĩa nghiệp vụ.

## 11. Những dấu hiệu logic đang đặt sai tầng

| Dấu hiệu | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Controller viết công thức giảm giá hoặc kiểm tra trạng thái cốt lõi. | Khi thêm kênh mới dễ sao chép hoặc bỏ sót chính sách. | Chuyển bất biến vào entity; chính sách đa đối tượng vào domain service; controller chỉ chuyển giao thức. |
| Entity chỉ có getter/setter, mọi luật nằm ở use case. | Có thể tạo trạng thái không hợp lệ từ đường gọi khác. | Đưa hành vi bảo vệ trạng thái về entity/value object. |
| Domain service biết HTTP response, ORM hoặc transaction API. | Thay framework/database làm thay đổi domain. | Tách I/O vào use case/port; adapter hiện thực cơ chế. |
| Use case có hàng trăm dòng tính toán nghiệp vụ thuần. | Quy tắc khó tái sử dụng và test riêng; use case có nhiều lý do thay đổi. | Tìm chủ thể entity hoặc domain policy, chỉ giữ phần điều phối. |
| Repository tự quyết định giảm giá, quyền hủy hoặc hạn mức mà phía trong không biết. | Database trở thành nơi sở hữu chính sách khó quan sát. | Di chuyển ý nghĩa chính sách về domain/application, giữ constraint DB khi cần bảo vệ bổ sung. |
| Mỗi màn hình kiểm tra cùng bất biến khác nhau. | Chính sách không nhất quán giữa kênh. | Tạo một nguồn sự thật trong domain và sử dụng qua use case. |
| Tạo interface cho mọi hàm thuần để “đúng Clean Architecture”. | Quá nhiều lớp trống, khó theo dõi luồng. | Dùng port tại boundary có phụ thuộc cần đảo chiều; hàm miền thuần không cần giả lập kỹ thuật. |
| Một `DomainService` chứa mọi phương thức của hệ thống. | Tăng coupling và khó xác định owner của từng quy tắc. | Tách theo chính sách có ngôn ngữ miền rõ, cân nhắc SRP/ISP. |

## 12. Quy trình refactor từ mã đang trộn trách nhiệm

Giả sử controller hiện có mã dạng:

~~~ts
// Mã cũ (minh họa vấn đề)
const customer = await db.customers.findById(req.user.id);
if (customer.status !== "ACTIVE") throw new Error("Forbidden");
const subtotal = req.body.lines.reduce(
  (sum, line) => sum + line.quantity * line.price,
  0,
);
const discount =
  customer.tier === "GOLD" && subtotal >= 500_000
    ? Math.min(Math.floor(subtotal / 10), 100_000)
    : 0;
await db.orders.insert({ subtotal, discount });
res.status(201).json({ total: subtotal - discount });
~~~

Đoạn này có hai vấn đề đáng chú ý: **giá lấy từ input không đáng tin cậy** và **chính sách nghiệp vụ gắn vào controller/ORM**. Để tái cấu trúc mà giảm rủi ro:

1. **Ghi lại hành vi mong muốn:** xác định chính sách giá, trạng thái khách, ngưỡng chiết khấu, các trường hợp thất bại và thời điểm được báo thành công.
2. **Tách mệnh đề và lập bảng owner:** bất biến đơn ở `Order`; trạng thái khách ở `Customer`; chiết khấu ở `DiscountPolicy`; điều phối ở `PlaceOrder`; SQL và HTTP ở adapter.
3. **Viết kiểm thử quy tắc thuần:** các trường hợp biên của số lượng, trạng thái, giảm giá. Không cần dựng server.
4. **Đưa mô hình miền vào trước:** tạo entity và domain service; thay việc sửa field tùy ý bằng lời gọi có ý nghĩa.
5. **Định nghĩa port và chuyển điều phối sang use case:** catalog trả giá đáng tin cậy; use case không thấy ORM.
6. **Chuyển database/HTTP thành adapter:** kiểm tra mapping, transaction và các lỗi giao thức bằng integration test.
7. **Xóa đường xử lý cũ sau khi đã xác nhận luồng mới:** tránh duy trì hai công thức giảm giá song song.
8. **Kiểm tra phụ thuộc:** không còn import ngược từ domain/application ra framework; xác minh cùng use case có thể được gọi từ một kênh khác.

Nếu luồng cũ có thanh toán, tồn kho hoặc nhiều hành động bên ngoài, cần thiết kế cam kết nhất quán của use case trước khi chia nhỏ. Việc chuyển hàm sang một class khác **không tự giải quyết** race condition, duplicate payment hoặc lỗi giữa các hệ thống.

## 13. Checklist phân loại quy tắc khi review

- [ ] Mỗi phát biểu nghiệp vụ đã được tách thành một quyết định kiểm chứng được.
- [ ] Bất biến của entity/value object nằm gần trạng thái cần bảo vệ.
- [ ] Entity không biết request, response, database, ORM hoặc framework.
- [ ] Domain service có một chính sách nghiệp vụ rõ ràng, không trở thành nơi chứa I/O hoặc “logic còn thừa”.
- [ ] Use case thể hiện rõ mục tiêu, thứ tự, điều kiện thực hiện, port và kết quả.
- [ ] Use case gọi hành vi entity/domain service thay vì sao chép công thức hoặc bất biến.
- [ ] Giá trị từ hệ thống ngoài được lấy và chuẩn hóa qua adapter/port; không tin dữ liệu client không xác thực.
- [ ] Những quy tắc dùng dữ liệu nhiều aggregate có thiết kế nhất quán/concurrency phù hợp.
- [ ] Domain và application phụ thuộc vào abstraction phía trong; adapter phụ thuộc vào hợp đồng đó.
- [ ] Có unit test entity/domain service, test use case với fake port và integration test adapter.
- [ ] Mỗi chính sách có một nguồn sự thật; kiểm tra bổ sung ở boundary/database không tự ý mâu thuẫn.
- [ ] Quyết định chia lớp xuất phát từ trách nhiệm thực, không chỉ từ tên thư mục hoặc số dòng.

## 14. Bài tập tự đánh giá

**Bài tập 1 — Xác định chủ sở hữu.** Với một ví điện tử, phân loại các yêu cầu: số tiền chuyển phải dương; không thể chuyển vượt số dư khả dụng; phải xác thực người dùng; phí chuyển tiền phụ thuộc loại tài khoản nguồn và ngân hàng đích; lưu giao dịch rồi mới trả kết quả.

**Gợi ý:** Số tiền hợp lệ thuộc `Money`/`TransferAmount`; bảo vệ số dư trong entity/aggregate `Wallet` hoặc domain policy tùy mô hình; xác thực thuộc input adapter; phí đa đối tượng có thể là domain service; thứ tự và cam kết lưu thuộc use case/port.

**Bài tập 2 — Quy tắc có hai đối tượng.** Chính sách “không được cấp phòng họp nếu số người vượt sức chứa của phòng” nên thuộc entity hay domain service?

**Gợi ý:** Nếu sức chứa và số người tham dự được truyền vào phương thức `Room.canHost(attendeeCount)`, đây vẫn có thể là hành vi tự nhiên của `Room`. Nếu bài toán chọn phòng dựa trên nhiều phòng, ưu tiên khách, thiết bị và các hạn chế phức tạp, một `RoomAllocationPolicy` ở domain service có thể phù hợp. Số lượng đối tượng đầu vào không tự quyết định owner.

**Bài tập 3 — Kiểm tra sai tầng.** Một lớp `DiscountService` gọi ORM để lấy khách, đọc request body, tính giảm giá, lưu đơn và tạo JSON response. Hãy phân chia lại.

**Gợi ý:** Adapter lấy request và danh tính; use case lấy customer/catalog qua port, điều phối; domain service giữ công thức; entity giữ bất biến của đơn; SQL adapter lưu qua port; presenter tạo JSON.

**Bài tập 4 — Cạnh tranh dữ liệu.** Một use case kiểm tra “kho còn 1 sản phẩm”, sau đó ghi đơn. Hai request đồng thời đều đọc tồn = 1 và cùng thành công. Unit test của entity kiểm tra tồn không âm đã đủ chưa?

**Gợi ý:** Chưa. Kiểm tra tồn không âm thuộc domain, nhưng đảm bảo *không bán vượt tồn khi cạnh tranh* cần cơ chế cấp phát nguyên tử/transaction hoặc khóa phù hợp. Application phải yêu cầu cam kết đó qua port và integration test adapter xác nhận thực thi.

**Bài tập 5 — Tranh luận hai phương án.** Nhóm A muốn đặt `DiscountPolicy.calculate()` trong `Order`; nhóm B muốn dùng domain service. Cả hai đều có thể đúng không?

**Gợi ý:** Có thể. Hãy xét trách nhiệm mà chuyên gia nghiệp vụ nhận diện, dữ liệu và phụ thuộc cần sử dụng, liệu Order phải biết các biến thể khách hàng/chiến dịch hay không, tần suất thay đổi và khả năng giữ bất biến. Không có số lượng lớp tối ưu cố định. Ưu tiên mô hình dễ diễn đạt và ít lý do thay đổi không liên quan.

## Kết luận

Phân loại quy tắc theo entity, domain service và use case là một **quyết định về sở hữu chính sách**, không phải thủ tục chuyển code sang ba thư mục. **Entity/value object bảo vệ trạng thái và bất biến tự nhiên**; **domain service diễn đạt chính sách miền không có chủ thể đơn lẻ phù hợp**; **use case tổ chức mục tiêu và điều phối cộng tác**. Output port và adapter cô lập cơ chế kỹ thuật, còn composition root kết nối các thành phần.

Khi một quy tắc khó phân loại, hãy tách nó thành những quyết định nhỏ, hỏi ai có lý do thay đổi, xác định dữ liệu thật sự cần, tìm nơi có thể kiểm thử độc lập và rà lại **Dependency Rule**. Cách làm này giúp nghiệp vụ có một nguồn sự thật rõ ràng và giúp hệ thống thay đổi giao diện, database hoặc framework mà không phải viết lại chính sách cốt lõi.
