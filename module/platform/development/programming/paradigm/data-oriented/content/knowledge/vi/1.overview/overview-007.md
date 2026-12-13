# Phân biệt định hướng dữ liệu với điều khiển bằng dữ liệu và Domain-Driven Design

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **lập trình định hướng dữ liệu** (*Data-Oriented Programming* — DOP), **lập trình điều khiển bằng dữ liệu** (*data-driven programming*) và **thiết kế hướng miền nghiệp vụ** (*Domain-Driven Design* — DDD) theo mục tiêu và câu hỏi thiết kế mà mỗi cách tiếp cận giải quyết.
2. Nhận biết một chương trình *có sử dụng dữ liệu*, *được cấu hình bằng dữ liệu* hoặc *mô hình hóa miền nghiệp vụ* có thật sự áp dụng DOP hay không.
3. Xây dựng một ví dụ kết hợp: hợp đồng dữ liệu rõ ràng, hàm xử lý tường minh, bộ quy tắc cấu hình được kiểm tra và mô hình miền nghiệp vụ có ranh giới.
4. Biết cách lựa chọn và kết hợp các phương pháp, tránh nhầm DOP với Data-Oriented Design, data-driven decision making hay event-driven architecture.
5. Giải thích vì sao cách tổ chức dữ liệu phục vụ **dễ hiểu và dễ kiểm thử** có liên hệ nhưng không đồng nghĩa với tối ưu **bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD**.

## 1. Cùng nói về “dữ liệu” nhưng không cùng trả lời một câu hỏi

Trong cuộc thảo luận về kiến trúc, có ba câu dễ gây nhầm lẫn:

- “Chúng tôi làm **data-oriented**: dữ liệu được tổ chức tường minh và các hàm xử lý tách biệt.”
- “Hệ thống **data-driven**: thay mức phí trong bảng cấu hình thì kết quả tính phí thay đổi.”
- “Chúng tôi áp dụng **DDD**: xác định rõ miền Vận chuyển, quy tắc nghiệp vụ và ranh giới trách nhiệm.”

Cả ba đều có thể đúng trong **cùng một hệ thống**, vì chúng nhìn vào những khía cạnh khác nhau.

| Cách tiếp cận | Câu hỏi cốt lõi | Đối tượng chú ý trước tiên | Kết quả mong muốn |
|---|---|---|---|
| **Data-Oriented Programming (DOP)** | Dữ liệu được biểu diễn, xác thực, truyền và biến đổi như thế nào để dễ hiểu, dễ kiểm soát? | Cấu trúc và hợp đồng dữ liệu; hàm xử lý; quyền thay đổi trạng thái; ranh giới I/O | Dòng xử lý tường minh, giảm trạng thái biến đổi ngầm, kiểm thử và kết hợp phép biến đổi dễ hơn |
| **Data-driven programming** | Có thể để một tập dữ liệu, cấu hình hoặc quy tắc quyết định *tham số/nhánh hành vi* nào được áp dụng không? | Bảng quy tắc, cấu hình, ánh xạ, mô hình khai báo và bộ thông dịch/thực thi | Thay đổi chính sách phù hợp mà ít phải chỉnh mã của bộ máy xử lý |
| **Domain-Driven Design (DDD)** | Phần mềm phản ánh đúng các khái niệm, bất biến và ranh giới của một miền nghiệp vụ phức tạp như thế nào? | Ngôn ngữ chung, bounded context, mô hình miền, entity, value object, aggregate và quy tắc nghiệp vụ | Mô hình đúng nghiệp vụ, phối hợp tốt với chuyên gia miền, tách những trách nhiệm có ý nghĩa |
| **Data-Oriented Design (DOD), hướng hiệu năng** | Dữ liệu nằm ở đâu trong bộ nhớ, phép tính truy cập phần nào, theo thứ tự nào? | Bố cục AoS/SoA, locality, cache, batch, ECS, SIMD | Tăng hiệu năng cho phép tính và khối lượng dữ liệu đã đo được |

**Điểm phân biệt nhanh:**

- DOP quan tâm **cách biểu diễn và xử lý dữ liệu**.
- Data-driven programming quan tâm **dữ liệu quyết định hành vi nào được chọn**.
- DDD quan tâm **hành vi nào đúng với miền nghiệp vụ và mô hình thuộc ngữ cảnh nào**.
- DOD hướng hiệu năng quan tâm **dữ liệu và phép tính được bố trí để phần cứng xử lý ra sao**.

Đừng suy luận rằng hệ thống có bảng cấu hình thì mặc nhiên theo DOP, có lớp `Order` thì mặc nhiên đã làm DDD, hoặc dùng `Float32Array` thì chắc chắn đạt hiệu năng tối ưu. Mỗi nhận định cần bằng chứng từ cách thiết kế thực tế.

## 2. Định hướng dữ liệu (Data-Oriented Programming) đặt trọng tâm ở đâu?

Theo góc nhìn lập trình định hướng dữ liệu của mô-đun này, ta thường bắt đầu bằng bốn câu hỏi:

1. **Dữ liệu là gì?** Những bản ghi, danh sách, giá trị, trạng thái và hợp đồng nào tồn tại?
2. **Dữ liệu hợp lệ khi nào?** Trường bắt buộc, đơn vị, bất biến và phiên bản được định nghĩa ra sao?
3. **Dữ liệu được xử lý thế nào?** Phép biến đổi nhận đầu vào gì và trả kết quả hoặc lỗi gì?
4. **Ai có thể thay đổi dữ liệu, ở đâu?** Có thể giữ biến đổi thuần, cô lập mutation và gom I/O vào ranh giới rõ ràng không?

Ví dụ, thay vì một đối tượng tự đọc giá, sửa đơn hàng, tính phí rồi ghi database trong cùng phương thức, ta có thể mô tả luồng:

```text
Đơn hàng hợp lệ + Chính sách phí giao hàng đã kiểm tra
                 |
                 v
      calculateShipping(...)   // tính toán nghiệp vụ
                 |
                 v
          Báo giá hoặc lỗi
                 |
                 v
       Lưu / hiển thị / gửi    // tác động bên ngoài
```

Phần tính toán có thể thử nghiệm bằng bộ dữ liệu cố định. Phần đọc cấu hình và ghi kết quả là I/O, được đặt tại vị trí có thể xử lý lỗi, kiểm soát đồng thời hoặc giám sát.

Một cách biểu diễn mục tiêu:

\[
f(\text{đầu vào},\,\text{quy tắc đã xác định})
\longrightarrow
\text{kết quả hoặc lỗi}
\]

Với cùng đầu vào và cùng bộ quy tắc, một **hàm thuần** cho cùng kết quả và không gây tác động phụ có thể quan sát được.

### 2.1. Dữ liệu trung tâm không có nghĩa “không có hành vi”

Đôi khi người học hiểu nhầm DOP là “mọi thứ chỉ còn JSON và không còn logic”. Thực ra, phép xử lý vẫn rất quan trọng. Khác biệt là các phép xử lý được **biểu diễn tường minh**, thay vì phụ thuộc vào quá nhiều trạng thái ẩn hoặc đường đi khó đoán.

Cấu trúc bản ghi và hàm thao tác có thể là các module với API rõ ràng; dữ liệu không nhất thiết phải được công khai cho mọi chỗ sửa. Thiết kế vẫn cần đóng gói quy tắc cập nhật, xác thực đầu vào và phân quyền.

Cũng không phải lúc nào DOP cũng cấm thay đổi tại chỗ (*mutation*). Với dữ liệu nghiệp vụ nhỏ, giá trị bất biến có thể giúp dễ suy luận; với hàng triệu phần tử cần cập nhật mỗi khung hình, mutation trong vùng nhớ có chủ sở hữu rõ ràng có thể hợp lý hơn.

### 2.2. DOP khác “có dữ liệu” như thế nào?

Hầu như chương trình nào cũng xử lý dữ liệu. Nhưng một phương thức `calculateFee()` tự đọc biến toàn cục, dùng thời điểm hệ thống, sửa trạng thái chia sẻ rồi gửi email sẽ khó được xem là **phép biến đổi dữ liệu tường minh** chỉ vì nó có tham số là một bản ghi.

Dấu hiệu tích cực của DOP là:

- Hợp đồng dữ liệu phân biệt được đầu vào thô với dữ liệu đã xác thực.
- Quy tắc cập nhật trạng thái có vị trí dễ tìm và đầu ra rõ ràng.
- Các phép tính độc lập với database, môi trường hoặc mạng ở nơi có thể.
- Tác động phụ, mutation và quyền sở hữu trạng thái có chủ đích.
- Các bài kiểm thử có thể cấp dữ liệu đầu vào rồi đối chiếu dữ liệu kết quả.

## 3. “Điều khiển bằng dữ liệu” (data-driven programming) là gì?

Trong **data-driven programming**, một phần quyết định mà trước đây có thể viết cứng bằng `if/else` hoặc `switch` được biểu diễn dưới dạng **dữ liệu mà bộ xử lý đọc và áp dụng**.

Giả sử phí vận chuyển phụ thuộc vào hạng khách và vùng giao hàng.

Cách viết cố định trong mã:

```typescript
function feeHardcoded(tier: "standard" | "vip", region: "urban" | "remote"): number {
  if (tier === "vip" && region === "urban") return 0;
  if (tier === "vip" && region === "remote") return 20_000;
  if (tier === "standard" && region === "urban") return 30_000;
  return 50_000;
}
```

Nếu doanh nghiệp muốn thay phí vùng xa cho khách thường từ 50.000đ thành 45.000đ, người phát triển phải sửa mã, kiểm thử và triển khai phiên bản chương trình mới, trừ khi hệ thống đã có cơ chế cấu hình khác.

Với data-driven programming, những giá trị và điều kiện chọn quy tắc có thể được đưa vào bảng:

| Hạng khách | Vùng giao | Phí cơ bản | Miễn phí khi tạm tính đạt |
|---|---|---:|---:|
| `standard` | `urban` | 30.000đ | 300.000đ |
| `standard` | `remote` | 50.000đ | 600.000đ |
| `vip` | `urban` | 0đ | 0đ |
| `vip` | `remote` | 20.000đ | 250.000đ |

Một **bộ máy xử lý chung** nhận thông tin đơn hàng, tìm đúng dòng quy tắc rồi tính số tiền. Thay bảng phí đã xác thực có thể thay đổi kết quả mà không cần sửa logic chọn quy tắc.

```mermaid
flowchart TD
    A["Bảng chính sách<br/>phiên bản v1 / v2"] --> B["Kiểm tra schema<br/>và bất biến"]
    B --> C["ShippingPolicy hợp lệ"]
    D["Yêu cầu báo giá"] --> E["Bộ máy tính phí"]
    C --> E
    E --> F["Phí vận chuyển hoặc lỗi"]
```

**Vẫn phải có mã xử lý.** Dữ liệu chỉ thay đổi phần được thiết kế là có thể cấu hình. Nếu xuất hiện một quy tắc mới như “phí giao hàng phụ thuộc cả khối lượng thể tích và khu vực giao nguy hiểm”, bộ máy hiện tại có thể chưa đủ khả năng diễn đạt. Khi đó phải mở rộng mô hình và thuật toán, chứ không thể chỉ thêm một chuỗi tùy ý vào cấu hình.

### 3.1. “Được điều khiển bằng dữ liệu” ở mức nào?

Có nhiều cấp độ:

| Cấp độ | Dữ liệu điều khiển điều gì? | Ví dụ | Mức linh hoạt |
|---|---|---|---|
| Tham số | Giá trị đầu vào của thuật toán | Thuế suất, ngưỡng miễn phí, hệ số | Thấp, dễ kiểm soát |
| Bảng ánh xạ | Chọn một nhánh đã biết | Phí theo vùng và hạng khách | Vừa |
| Khai báo quy tắc | Chọn điều kiện và phép toán trong tập cho phép | DSL lọc đơn theo trường và toán tử đã định nghĩa | Cao hơn, cần bộ máy và kiểm tra chặt |
| Workflow cấu hình | Chọn bước và thứ tự xử lý | Quy trình phê duyệt theo loại yêu cầu | Cao, phải quản lý trạng thái và tác động phụ |

Độ linh hoạt càng cao, yêu cầu về kiểm tra cấu hình, quản lý phiên bản, kiểm thử hồi quy, phân quyền người sửa và khả năng quan sát càng lớn.

### 3.2. Phân biệt với những cách dùng khác của “data-driven”

Cụm từ *data-driven* còn xuất hiện trong các ngữ cảnh khác:

- **Data-driven decision making:** quyết định kinh doanh dựa trên số liệu, báo cáo, thử nghiệm hoặc phân tích. Đây là **cách ra quyết định**, không mặc nhiên là kiến trúc chương trình.
- **Data-driven development:** dùng số liệu sản phẩm, benchmark hoặc hành vi người dùng để ưu tiên phát triển. Điều này không nói rõ bộ xử lý có đọc bảng quy tắc để quyết định hành vi hay không.
- **Event-driven architecture:** hành vi được kích hoạt bởi **sự kiện** như `OrderPaid`, `ItemReserved`. Sự kiện có thể chứa dữ liệu, nhưng trọng tâm là cơ chế truyền và xử lý sự kiện; không đồng nghĩa với cấu hình điều khiển bằng dữ liệu.
- **Data pipeline / xử lý dữ liệu:** xử lý ETL, thống kê hoặc luồng dữ liệu lớn; một pipeline có thể được cấu hình bằng dữ liệu hoặc có luồng xử lý viết cố định.

Khi nghe “data-driven”, hãy hỏi: **dữ liệu cụ thể nào đang quyết định điều gì?** Nếu không xác định được, thuật ngữ rất dễ bị dùng mơ hồ.

## 4. Domain-Driven Design (DDD) tập trung vào ý nghĩa nghiệp vụ

DDD là cách tiếp cận giúp phát triển phần mềm phản ánh đúng một **miền nghiệp vụ**, đặc biệt khi nghiệp vụ phức tạp, nhiều quy tắc thay đổi và có các nhóm với cách hiểu khác nhau.

Các câu hỏi DDD thường đặt ra:

- Doanh nghiệp gọi khái niệm này là **báo giá vận chuyển**, **lệnh giao hàng** hay **cước cuối cùng**? Các từ có nghĩa giống nhau ở mọi bộ phận không?
- Một **Shipment** tồn tại từ khi nào? Khi nào được phép phát hành nhãn vận chuyển?
- Quy tắc nào bắt buộc nhất quán trong một thao tác giao dịch?
- “Đơn hàng” của bộ phận bán hàng có giống “đơn hàng” mà kế toán xử lý không?
- Hệ thống nên chia thành những **bounded context** nào và tích hợp giữa chúng bằng hợp đồng gì?

### 4.1. Những khái niệm DDD cần nắm

| Khái niệm | Ý nghĩa thực dụng | Ví dụ |
|---|---|---|
| **Ubiquitous Language** (ngôn ngữ chung) | Thuật ngữ có nghĩa rõ ràng giữa chuyên gia nghiệp vụ và người phát triển, trong từng ngữ cảnh | Phân biệt “báo giá vận chuyển” với “phí đã thu” |
| **Bounded Context** (ngữ cảnh giới hạn) | Ranh giới mà một mô hình và bộ thuật ngữ được định nghĩa nhất quán | Ordering, Shipping, Billing |
| **Entity** (thực thể) | Đối tượng miền có danh tính và vòng đời, dù thuộc tính thay đổi | `Shipment` với mã vận đơn |
| **Value Object** (đối tượng giá trị) | Biểu diễn khái niệm theo giá trị và bất biến, thường bất biến | `Money`, `Address`, `Weight` |
| **Aggregate** (cụm nhất quán) | Ranh giới thực thi những bất biến cần được giữ cùng nhau khi thay đổi | Vận đơn và các dòng kiện hàng trong cùng aggregate |
| **Domain Service** | Quy tắc miền không tự nhiên thuộc riêng một entity/value object | Dịch vụ xác định phương án giao phù hợp |
| **Repository** | Trừu tượng để lấy và lưu các aggregate khi cần | Kho vận đơn |
| **Domain Event** | Sự việc có ý nghĩa nghiệp vụ đã xảy ra | `ShippingLabelCreated` |

Không phải mọi ứng dụng đều cần toàn bộ các mẫu trên; áp dụng mọi khái niệm DDD vào một ứng dụng CRUD đơn giản có thể gây chi phí không cần thiết.

### 4.2. Vì sao phải có bounded context?

Cùng từ “Order” có thể chứa ý nghĩa khác nhau:

| Bounded context | “Order” được quan tâm dưới góc nhìn | Bất biến hoặc dữ liệu đặc thù |
|---|---|---|
| **Ordering** | Khách đặt gì, giá hiển thị, đơn có được chấp nhận không | Số lượng, ưu đãi, trạng thái xác nhận |
| **Shipping** | Có những kiện hàng nào, giao ở đâu, bằng phương thức nào | Kích thước, địa chỉ, nhãn giao, khả năng giao |
| **Billing** | Khoản phải thu, thuế, khoản điều chỉnh, thanh toán | Chứng từ, tiền tệ, quy tắc ghi nhận |

Ép cả ba ngữ cảnh dùng một lớp `Order` khổng lồ có thể làm các quy tắc chồng chéo. DDD khuyến khích làm rõ **quyền sở hữu mô hình** và cách trao đổi giữa các ngữ cảnh. Ví dụ, Shipping có thể nhận một bản dữ liệu tối thiểu về kiện hàng từ Ordering thay vì sửa trực tiếp toàn bộ Aggregate Order.

```mermaid
flowchart LR
    O["Ordering<br/>Order, OrderLine"] -->|ShippingRequest DTO| S["Shipping<br/>Shipment, ShippingQuote"]
    S -->|ShipmentCreated event| B["Billing<br/>Invoice, Charge"]
    O -->|OrderAccepted event| B
```

Sơ đồ là mô hình trao đổi minh họa. Trong ứng dụng cụ thể, thứ tự trao đổi và trách nhiệm phát sự kiện phải được thiết kế theo luồng nghiệp vụ, nhất quán giao dịch và phân quyền dữ liệu; không có sơ đồ tích hợp chung bắt buộc cho mọi doanh nghiệp.

### 4.3. DDD có bắt buộc hành vi phải nằm trong class?

**Không.** Trong nhiều tài liệu và codebase, mô hình miền giàu hành vi (*rich domain model*) có thể dùng entity chứa phương thức bảo vệ bất biến:

```typescript
class Shipment {
  private labelId: string | null = null;

  constructor(public readonly id: string) {}

  createLabel(labelId: string): void {
    if (this.labelId !== null) {
      throw new Error("Nhãn giao hàng đã được tạo");
    }
    if (labelId.trim() === "") {
      throw new Error("Mã nhãn không hợp lệ");
    }
    this.labelId = labelId;
  }
}
```

Cũng có thể biểu diễn cùng quy tắc bằng dữ liệu và một hàm chuyển trạng thái:

```typescript
type ShipmentState = Readonly<{
  id: string;
  labelId: string | null;
}>;

type ShipmentResult =
  | Readonly<{ ok: true; state: ShipmentState }>
  | Readonly<{ ok: false; reason: "ALREADY_LABELED" | "INVALID_LABEL" }>;

function createLabel(
  shipment: ShipmentState,
  labelId: string
): ShipmentResult {
  if (shipment.labelId !== null) {
    return { ok: false, reason: "ALREADY_LABELED" };
  }
  if (labelId.trim() === "") {
    return { ok: false, reason: "INVALID_LABEL" };
  }
  return {
    ok: true,
    state: { ...shipment, labelId }
  };
}
```

Hai ví dụ khác **hình thức tổ chức mã**, nhưng có thể phục vụ cùng một **bất biến miền**: một vận đơn không được tạo nhãn lần thứ hai bằng thao tác thông thường.

DDD được đánh giá ở **tính chính xác của mô hình nghiệp vụ và các ranh giới**, không chỉ ở việc dùng `class`. DOP được đánh giá ở **độ tường minh của dữ liệu và phép xử lý**, không chỉ ở việc dùng `object literal` hay `JSON`.

> Một thiết kế DOP thiếu bảo vệ bất biến có thể làm hỏng miền nghiệp vụ. Một thiết kế DDD bỏ qua luồng dữ liệu và tác động phụ có thể vẫn khó đọc, khó kiểm thử. Hai góc nhìn bổ sung cho nhau.

## 5. Ví dụ xuyên suốt: tính phí vận chuyển theo cả ba cách tiếp cận

Ta xây dựng một bộ tính phí vận chuyển nhỏ, giữ ba mục tiêu tách biệt:

1. **DDD:** định nghĩa rõ “báo giá vận chuyển”, hạng khách, vùng giao, ngữ nghĩa của các ngưỡng và trách nhiệm của miền Shipping.
2. **Data-driven programming:** phí và ngưỡng miễn phí được lưu dưới dạng bộ quy tắc có phiên bản; bộ máy đọc và áp dụng chúng.
3. **DOP:** đầu vào, chính sách và kết quả có hợp đồng rõ ràng; hàm tính phí nhận dữ liệu và trả kết quả; đọc file, database và mạng nằm ngoài hàm tính.

### 5.1. Định nghĩa thuật ngữ và giả định nghiệp vụ

Chúng ta giả định:

- Có hai hạng khách: `standard` và `vip`.
- Có hai vùng giao hàng: `urban` và `remote`.
- Tạm tính đơn hàng là **số nguyên không âm theo đơn vị VND**, đã được hệ thống Ordering tính hợp lệ trước đó.
- Phí vận chuyển dựa vào **đúng một quy tắc** ứng với tổ hợp hạng khách và vùng giao.
- Nếu tạm tính **lớn hơn hoặc bằng** ngưỡng `freeFromVnd`, phí bằng 0; nếu thấp hơn, phí bằng `baseFeeVnd`.
- Quy tắc trong ví dụ không xét trọng lượng, ngày lễ, thuế, chương trình ưu đãi khác hay khả năng giao; các điều này có thể cần bổ sung trong ứng dụng thực.

Tên trường `freeFromVnd` là một **hợp đồng miền**: ngưỡng là bao gồm hay không bao gồm? Ở đây là **bao gồm**. Nếu người phát triển dùng toán tử `>` thay vì `>=`, kết quả ở đúng ngưỡng sẽ sai dù chương trình chạy bình thường.

### 5.2. Biểu diễn cấu trúc dữ liệu với TypeScript

```typescript
type CustomerTier = "standard" | "vip";
type Region = "urban" | "remote";

type ShippingRequest = Readonly<{
  tier: CustomerTier;
  region: Region;
  subtotalVnd: number;
}>;

type ShippingRule = Readonly<{
  tier: CustomerTier;
  region: Region;
  baseFeeVnd: number;
  freeFromVnd: number;
}>;

type ShippingPolicy = Readonly<{
  version: string;
  rules: ReadonlyArray<ShippingRule>;
}>;

type ShippingQuote = Readonly<{
  policyVersion: string;
  shippingFeeVnd: number;
}>;

type ErrorCode =
  | "INVALID_INPUT"
  | "INVALID_POLICY"
  | "RULE_MISSING"
  | "RULE_CONFLICT";

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; code: ErrorCode; message: string }>;

function fail(code: ErrorCode, message: string): Result<never> {
  return { ok: false, code, message };
}
```

Những kiểu này đóng ba vai trò:

- **Hợp đồng đầu vào:** một yêu cầu báo giá có hạng khách, vùng và tạm tính.
- **Hợp đồng chính sách:** một bộ quy tắc được định danh bằng phiên bản.
- **Hợp đồng kết quả:** giá trị phí luôn ghi lại phiên bản chính sách đã áp dụng, phục vụ giải thích và đối soát.

Kiểu `Readonly` hỗ trợ hạn chế gán lại ở **thời điểm biên dịch**. Nó không tự kiểm tra JSON từ mạng hoặc ngăn đối tượng bị sửa trong JavaScript lúc chạy. Nếu muốn dùng dữ liệu nhận từ bên ngoài, phải kiểm tra thực tế trước khi tạo `ShippingRequest` hoặc `ShippingPolicy`.

### 5.3. Kiểm tra cấu hình điều khiển trước khi dùng

Dữ liệu cấu hình cần được kiểm tra như bất kỳ đầu vào không tin cậy nào. Một bảng có hai quy tắc cùng khóa hoặc giá trị phí âm có thể gây kết quả sai.

```typescript
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function isTier(value: unknown): value is CustomerTier {
  return value === "standard" || value === "vip";
}

function isRegion(value: unknown): value is Region {
  return value === "urban" || value === "remote";
}

function isNonNegativeSafeInteger(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) && value >= 0;
}

function parseShippingPolicy(raw: unknown): Result<ShippingPolicy> {
  if (!isRecord(raw) ||
      typeof raw.version !== "string" ||
      raw.version.trim() === "" ||
      !Array.isArray(raw.rules)) {
    return fail("INVALID_POLICY", "Thiếu phiên bản hoặc danh sách quy tắc");
  }

  const seen = new Set<string>();
  const rules: ShippingRule[] = [];

  for (const entry of raw.rules) {
    if (!isRecord(entry) ||
        !isTier(entry.tier) ||
        !isRegion(entry.region) ||
        !isNonNegativeSafeInteger(entry.baseFeeVnd) ||
        !isNonNegativeSafeInteger(entry.freeFromVnd)) {
      return fail("INVALID_POLICY", "Quy tắc có trường không hợp lệ");
    }

    const key = entry.tier + ":" + entry.region;
    if (seen.has(key)) {
      return fail("RULE_CONFLICT", "Trùng tổ hợp hạng khách và vùng giao");
    }
    seen.add(key);

    rules.push({
      tier: entry.tier,
      region: entry.region,
      baseFeeVnd: entry.baseFeeVnd,
      freeFromVnd: entry.freeFromVnd
    });
  }

  return {
    ok: true,
    value: { version: raw.version, rules }
  };
}

function parseShippingRequest(raw: unknown): Result<ShippingRequest> {
  if (!isRecord(raw) ||
      !isTier(raw.tier) ||
      !isRegion(raw.region) ||
      !isNonNegativeSafeInteger(raw.subtotalVnd)) {
    return fail("INVALID_INPUT", "Yêu cầu báo giá không hợp lệ");
  }

  return {
    ok: true,
    value: {
      tier: raw.tier,
      region: raw.region,
      subtotalVnd: raw.subtotalVnd
    }
  };
}
```

Việc kiểm tra làm rõ những điều quan trọng:

- **Không có quy tắc trùng:** khi một tổ hợp xuất hiện hai lần, hệ thống từ chối cấu hình thay vì bí mật dùng “dòng đầu tiên thắng”.
- **Chỉ cho phép giá trị phù hợp:** tiền và ngưỡng phải là số nguyên không âm trong miền biểu diễn an toàn của JavaScript `number`.
- **Chỉ giữ trường có hợp đồng:** các trường bất ngờ trong JSON thô không được sao chép tùy ý vào mô hình nội bộ.
- **Giữ phiên bản:** khi thay bảng chính sách, kết quả vẫn có thể liên hệ với bản cấu hình đã dùng.

Hàm này **chưa yêu cầu đủ bốn tổ hợp** ngay khi đọc chính sách. Trường hợp thiếu quy tắc sẽ được báo ở bước tính. Trong hệ thống cần chính sách bao phủ mọi tổ hợp, có thể thêm kiểm tra tính đầy đủ khi phát hành phiên bản cấu hình.

### 5.4. Viết bộ máy xử lý thành một phép biến đổi thuần

```typescript
function quoteShipping(
  request: ShippingRequest,
  policy: ShippingPolicy
): Result<ShippingQuote> {
  // Giả định request và policy đã đi qua hàm parse tương ứng.
  const rule = policy.rules.find(
    item => item.tier === request.tier &&
            item.region === request.region
  );

  if (rule === undefined) {
    return fail(
      "RULE_MISSING",
      "Không có quy tắc cho hạng khách và vùng giao"
    );
  }

  const shippingFeeVnd = request.subtotalVnd >= rule.freeFromVnd
    ? 0
    : rule.baseFeeVnd;

  return {
    ok: true,
    value: {
      policyVersion: policy.version,
      shippingFeeVnd
    }
  };
}

const rawPolicy: unknown = {
  version: "shipping-2026-v1",
  rules: [
    { tier: "standard", region: "urban",
      baseFeeVnd: 30_000, freeFromVnd: 300_000 },
    { tier: "standard", region: "remote",
      baseFeeVnd: 50_000, freeFromVnd: 600_000 },
    { tier: "vip", region: "urban",
      baseFeeVnd: 0, freeFromVnd: 0 },
    { tier: "vip", region: "remote",
      baseFeeVnd: 20_000, freeFromVnd: 250_000 }
  ]
};

const rawRequest: unknown = {
  tier: "standard",
  region: "urban",
  subtotalVnd: 250_000
};

const parsedPolicy = parseShippingPolicy(rawPolicy);
const parsedRequest = parseShippingRequest(rawRequest);

if (parsedPolicy.ok && parsedRequest.ok) {
  const quote = quoteShipping(
    parsedRequest.value,
    parsedPolicy.value
  );

  // quote:
  // { ok: true, value: {
  //     policyVersion: "shipping-2026-v1",
  //     shippingFeeVnd: 30000
  //   } }
}
```

Bây giờ hãy nhìn ở **ba mức thiết kế**:

| Mức | Điều xảy ra trong ví dụ |
|---|---|
| **DDD** | Có thuật ngữ miền “báo giá vận chuyển”, đơn vị VND, ngưỡng miễn phí *bao gồm*, phiên bản chính sách và quy tắc thiếu/trùng |
| **Data-driven** | Thay `baseFeeVnd` trong bảng hợp lệ sẽ đổi phí, nhưng không đổi thuật toán `quoteShipping` |
| **DOP** | Đầu vào, chính sách, kết quả, lỗi đều là dữ liệu rõ ràng; `quoteShipping` không sửa dữ liệu và không gọi I/O |

Ví dụ: thay `baseFeeVnd` của dòng `standard + urban` thành 25.000đ trong **phiên bản chính sách mới** thì cùng yêu cầu tạm tính 250.000đ có phí 25.000đ. Thay đổi nằm ở dữ liệu chính sách; nhưng chỉ được kích hoạt sau khi phiên bản mới vượt qua kiểm tra, thử nghiệm và quy trình phê duyệt phù hợp.

Một lưu ý về tên: `quoteShipping` là **báo giá** dựa trên dữ liệu và chính sách được cấp. Nó không xác nhận đã mua dịch vụ giao, đặt chỗ với hãng vận chuyển, thu tiền hay khóa giá. Những quyết định đó thuộc các bước nghiệp vụ khác.

### 5.5. Khi tích hợp vào hệ thống, DDD và DOP gặp nhau ở ranh giới

Giả sử có ba bounded context:

- **Ordering:** sở hữu dòng đơn hàng và tạm tính hợp lệ.
- **Shipping:** sở hữu cách diễn giải vùng giao, chính sách báo giá và tính hợp lệ của báo giá.
- **Billing:** chịu trách nhiệm số tiền phải thu, chứng từ và trạng thái thanh toán.

Một luồng báo giá có thể diễn ra:

```mermaid
sequenceDiagram
    participant O as Ordering
    participant A as Shipping API
    participant P as Policy Store
    participant F as quoteShipping()
    O->>A: Gửi dữ liệu yêu cầu báo giá
    A->>A: Kiểm tra hợp đồng và quyền truy cập
    A->>P: Lấy phiên bản chính sách được áp dụng
    P-->>A: Chính sách thô
    A->>A: Kiểm tra và chuẩn hóa chính sách
    A->>F: ShippingRequest + ShippingPolicy
    F-->>A: Result<ShippingQuote>
    A-->>O: Báo giá hoặc lỗi
```

Việc đặt tên và ranh giới giữa Ordering và Shipping là **quyết định DDD**. Việc chọn chính sách từ kho cấu hình là **data-driven programming**. Việc đưa dữ liệu đã kiểm tra vào một hàm tính phí với kết quả tường minh là **DOP**.

Chú ý rằng sơ đồ chưa xử lý những bài toán như đồng tiền khác VND, giá có hiệu lực theo thời gian, nhiều kho hàng, phí hãng vận chuyển hoặc việc cố định báo giá lúc đặt hàng. Khi thêm những yêu cầu đó, các bounded context phải thống nhất hợp đồng và trách nhiệm trước khi mở rộng bộ máy tính phí.

## 6. Ma trận để thấy các cách tiếp cận có thể độc lập

DOP và data-driven programming là **hai trục riêng**. Một hệ thống có thể làm tốt một trục mà chưa dùng trục còn lại.

| | Quy tắc viết cố định trong mã | Quy tắc do dữ liệu/cấu hình điều khiển |
|---|---|---|
| **Xử lý dữ liệu tường minh theo DOP** | Hàm thuần nhận đơn hàng, dùng các nhánh điều kiện cố định và trả báo giá | Hàm thuần nhận đơn hàng **và chính sách đã xác thực**, chọn quy tắc và trả báo giá |
| **Xử lý chứa nhiều trạng thái/phụ thuộc ngầm** | Phương thức sửa biến toàn cục rồi tính phí theo `if` cố định | Phương thức đọc cấu hình động, sửa trạng thái ẩn rồi tính phí; *có data-driven nhưng chưa tường minh về luồng dữ liệu* |

DDD lại là **trục mô hình nghiệp vụ**: bất kỳ ô nào trong bảng đều có thể xây dựng trên một miền được phân tích tốt hoặc một mô hình nghiệp vụ yếu. Một hệ thống đơn giản không dùng kỹ thuật chiến lược DDD chuyên sâu vẫn có thể thiết kế DOP rõ ràng; một hệ thống DDD rất giàu mô hình miền có thể chọn data-driven rules cho một số chính sách.

Không nên hình dung các thuật ngữ là ba “trường phái” phải lựa chọn duy nhất một.

### Một ví dụ DDD nhưng không nhất thiết data-driven

Miền Kho hàng có bất biến “không thể xuất quá số lượng còn trong kho”. Quy tắc này có thể được thực thi bằng một hàm hoặc phương thức aggregate:

```typescript
function issueStock(
  available: number,
  requested: number
): number | null {
  if (!Number.isSafeInteger(available) || available < 0 ||
      !Number.isSafeInteger(requested) || requested <= 0 ||
      requested > available) {
    return null;
  }

  return available - requested;
}
```

Đây là một **quy tắc miền cố hữu**; không nhất thiết phải đẩy nó thành cấu hình cho phép quản trị viên tùy ý đổi điều kiện “không xuất vượt tồn”. Việc định hướng theo DDD giúp ta tìm ra bất biến; DOP có thể giúp cách thực thi tường minh. Cố biến mọi ràng buộc thành bảng cấu hình chưa chắc làm hệ thống tốt hơn.

## 7. Lựa chọn kỹ thuật từ bản chất của quy tắc

Một cách phân biệt hữu ích là hỏi quy tắc thuộc nhóm nào:

| Loại quy tắc | Ví dụ | Cách triển khai thường phù hợp |
|---|---|---|
| **Bất biến miền phải luôn đúng** | Không thể tạo hai nhãn đang hiệu lực cho cùng một kiện nếu nghiệp vụ cấm | Bảo vệ trong aggregate/hàm chuyển trạng thái và ranh giới ghi |
| **Chính sách có thể thay đổi theo nghiệp vụ** | Mức phí theo vùng, hạn mức ưu đãi, ngưỡng miễn phí | Bảng quy tắc có phiên bản + bộ xử lý + kiểm tra cấu hình |
| **Phép biến đổi ổn định** | Tính tổng các dòng giá, lọc bản ghi, chuẩn hóa dữ liệu | Hàm hoặc pipeline nhận dữ liệu và trả kết quả |
| **Quyết định cần thông tin bên ngoài** | Chọn hãng giao theo tình trạng vận chuyển hiện tại | Tầng điều phối đọc nguồn dữ liệu ngoài, sau đó quyết định dựa trên snapshot rõ ràng |
| **Phần tính toán quy mô lớn** | Cập nhật vị trí hàng triệu vật thể | Cân nhắc SoA, batch, locality, ECS, SIMD theo profiling |

Các quy tắc có thể giao nhau. Chẳng hạn, mức giảm giá được cấu hình bằng dữ liệu nhưng vẫn phải được **bảo vệ bằng bất biến miền** “tổng phải trả không được âm” và **kiểm tra đầu vào** “tỷ lệ giảm phải nằm trong giới hạn cho phép”. Không vì dùng bảng quy tắc mà bỏ phần bảo vệ này.

## 8. Những nhầm lẫn phổ biến và cách sửa

### Nhầm lẫn 1: “Có JSON config tức là đang làm DOP”

Cấu hình JSON mới chứng minh hệ thống có **dữ liệu cấu hình**. Nếu bộ máy xử lý dùng biến toàn cục, đọc nguồn ngoài tùy ý và sửa trạng thái chia sẻ, mức độ tường minh của phép xử lý vẫn thấp.

**Cách sửa:** truy vết từ input và phiên bản config tới output; đóng gói bước kiểm tra, làm rõ tham số của hàm, tránh I/O trong logic thuần khi có thể.

### Nhầm lẫn 2: “DDD là thiết kế database hoặc đặt tên entity”

DDD không dừng ở bảng `Order`, `Shipment` hay vẽ sơ đồ ERD. Bounded context, ngôn ngữ chung, bất biến miền và cách các nhóm dùng khái niệm mới là phần quan trọng. Hai hệ thống có cùng database schema vẫn có thể có mô hình miền khác nhau.

**Cách sửa:** hỏi chuyên gia nghiệp vụ về ý nghĩa của dữ liệu, trạng thái hợp lệ, quy tắc chuyển trạng thái và sự khác nhau giữa các ngữ cảnh.

### Nhầm lẫn 3: “DDD bắt buộc OOP, còn DOP loại bỏ OOP”

DDD thường được minh họa bằng mô hình đối tượng giàu hành vi, nhưng không bị giới hạn ở duy nhất một hình thức ngôn ngữ. Một entity có thể được bảo vệ bởi hàm chuyển trạng thái thuần và các ranh giới module nghiêm ngặt. Ngược lại, lớp bất biến với phương thức không tác động phụ cũng có thể đạt đặc tính xử lý dữ liệu rõ ràng.

**Cách sửa:** đánh giá hợp đồng, khả năng giữ bất biến và luồng phụ thuộc cụ thể thay vì chỉ dựa vào tên từ khóa ngôn ngữ.

### Nhầm lẫn 4: “Bảng quy tắc thay thế hoàn toàn mã nghiệp vụ”

Một cấu hình chỉ biểu đạt được những toán tử và trường mà engine hiểu. Nếu cấu hình cho phép thực thi mã tùy ý như `eval` hoặc nạp script không kiểm soát, hệ thống có thể phát sinh rủi ro bảo mật, tính nhất quán và khả năng kiểm chứng.

**Cách sửa:** bắt đầu bằng **bộ từ vựng quy tắc giới hạn**, có schema, kiểm tra ngữ nghĩa, phân quyền chỉnh sửa, thử nghiệm trước khi phát hành và cơ chế quay về phiên bản trước. Với chính sách rất phức tạp, cân nhắc rule engine hoặc workflow chuyên dụng khi có lý do rõ ràng.

### Nhầm lẫn 5: “DOP luôn nhanh vì có từ data-oriented”

“Data-oriented” có thể được dùng trong hai góc nhìn:

- **DOP:** biểu diễn và biến đổi dữ liệu rõ ràng, giảm trạng thái biến đổi khó quản lý.
- **DOD hướng hiệu năng:** tối ưu bố trí dữ liệu theo mẫu truy cập, bộ nhớ cache và phép toán trên nhiều phần tử.

Một phép biến đổi thuần có thể tạo rất nhiều bản sao và trở nên chậm trên tập dữ liệu lớn. Một vòng lặp cập nhật tại chỗ trong SoA có thể nhanh, nhưng không thuần. Hai cách đều có thể đúng trong phạm vi cần thiết.

### Nhầm lẫn 6: “Data-driven” đồng nghĩa với “dùng AI hoặc analytics”

Chạy mô hình học máy hoặc đọc báo cáo kinh doanh không nhất thiết là data-driven *programming*. Trong kiến trúc chương trình, câu hỏi phải là **giá trị hoặc biểu thức nào trong dữ liệu quyết định hành vi của phần mềm**, và bộ máy nào giải thích những giá trị ấy.

## 9. Gắn DOP với Data-Oriented Design ở tầng hiệu năng

Mô-đun Data-Oriented Programming cũng xem xét cách bố trí dữ liệu, locality, ECS, xử lý theo lô và SIMD. Cần tách rõ **lợi ích kiến trúc** với **lợi ích hiệu năng**.

Giả sử một game có một triệu thực thể, mỗi thực thể có vị trí và vận tốc. Một hệ thống di chuyển chỉ cần `x, y, vx, vy`:

```text
Cách nhìn dữ liệu nghiệp vụ:
    Entity có Position và Velocity;
    MovementSystem cập nhật Position.

Cách nhìn truy cập bộ nhớ:
    x[]  y[]  vx[]  vy[]
    đọc tuần tự và cập nhật nhiều phần tử mỗi lượt.
```

Các ý tưởng liên hệ:

- **Data locality:** dữ liệu cùng được dùng có bố cục thuận tiện để CPU truy cập, giảm việc tải dữ liệu không liên quan trong một số kiểu xử lý.
- **Structure of Arrays (SoA):** các giá trị cùng trường được lưu trong mảng riêng. Với kiểu mảng liên tục phù hợp, cách này có thể giúp quét một vài trường trên rất nhiều phần tử.
- **Batch processing:** một system xử lý cả nhóm phần tử thay vì phân tán thành nhiều lời gọi riêng rẽ.
- **Entity–Component–System (ECS):** entity được định danh; component biểu diễn dữ liệu; system thực thi hành vi lên những entity có component phù hợp. Có nhiều biến thể ECS và bố cục lưu trữ khác nhau.
- **SIMD:** khả năng xử lý nhiều phần tử số trong cùng kiểu phép toán, phụ thuộc nền tảng, trình biên dịch hoặc runtime và cách tổ chức dữ liệu.

Ví dụ minh họa phép cập nhật theo SoA:

```typescript
type MotionColumns = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
};

function advance(data: MotionColumns, dt: number): void {
  const n = data.x.length;
  if (data.y.length !== n ||
      data.vx.length !== n ||
      data.vy.length !== n ||
      !Number.isFinite(dt)) {
    throw new Error("Dữ liệu chuyển động không hợp lệ");
  }

  for (let i = 0; i < n; i++) {
    data.x[i] += data.vx[i] * dt;
    data.y[i] += data.vy[i] * dt;
  }
}
```

Hàm `advance` **chủ động sửa mảng tại chỗ**. Vẫn có thể có thiết kế dữ liệu rõ ràng nếu vùng nhớ được sở hữu và cập nhật ở những chỗ xác định. `Float32Array` có đặc điểm làm tròn số dấu phẩy động 32 bit; không phù hợp thay thế cách biểu diễn tiền tệ chính xác.

Điều quan trọng: **SoA không tự động nhanh hơn mọi dạng AoS**, ECS không bảo đảm tự động khai thác cache, và SIMD không tự xuất hiện chỉ vì ta dùng typed array. Cần benchmark trên dữ liệu đại diện, profiler và kiểm tra tính đúng trước/sau tối ưu.

Trong hệ thống giao hàng, bài toán báo giá có thể ưu tiên **DDD để hiểu miền + data-driven cho bảng phí + DOP để kiểm thử**. Nếu về sau phải tính phí cho hàng chục triệu dòng và profiler cho thấy thời gian xử lý là vấn đề, ta mới cân nhắc bố trí dữ liệu theo cột hoặc vector hóa cho phần tính toán tương ứng.

## 10. Kiến trúc kết hợp trong một ứng dụng thực

Một cấu trúc mô-đun tham khảo có thể được tổ chức theo trách nhiệm:

```text
shipping/
  domain/
    shipping-types.ts          # Khái niệm và hợp đồng miền
    quote-shipping.ts          # Hàm báo giá thuần
    policy-validation.ts       # Kiểm tra dữ liệu chính sách
  application/
    request-shipping-quote.ts  # Điều phối: quyền, I/O, phiên bản
  infrastructure/
    policy-repository.ts       # Đọc/lưu phiên bản chính sách
    shipping-api.ts            # Adapter giao tiếp bên ngoài
```

Đây chỉ là sơ đồ minh họa, không phải yêu cầu tạo các file trên trong bài học. Ranh giới module thực tế phụ thuộc quy mô và kiểu hệ thống. Một ứng dụng đơn giản có thể gom nhiều phần trong một vài file; nhưng vẫn giữ được những trách nhiệm rõ ràng.

Luồng chung:

```mermaid
flowchart TD
    U["Yêu cầu báo giá"] --> V["Xác thực và phân quyền"]
    V --> A["Application orchestration"]
    R["Repository chính sách"] --> A
    A --> P["Policy đã kiểm tra<br/>và được chốt phiên bản"]
    P --> Q["quoteShipping(request, policy)"]
    V --> Q
    Q --> X{"Result"}
    X -->|Success| S["Lưu hoặc trả báo giá"]
    X -->|Failure| E["Trả lỗi theo hợp đồng"]
```

**Ai chịu trách nhiệm điều gì?**

- Chuyên gia miền và nhóm phát triển thống nhất ý nghĩa của “báo giá”, vùng giao, thời gian hiệu lực và các bất biến. Đây là đóng góp quan trọng của DDD.
- Người vận hành chính sách chỉ chỉnh những trường cấu hình được phép, trong phạm vi có kiểm soát. Đây là ưu điểm của data-driven programming khi chính sách cần thay đổi thường xuyên.
- Người phát triển đảm bảo cấu trúc dữ liệu, phép tính thuần và phần I/O tách bạch, có thể kiểm thử. Đây là lợi ích của DOP.
- Nhóm hiệu năng chọn cách đo và tối ưu dữ liệu lớn khi có nút thắt xác thực được. Đây là phần DOD hướng hiệu năng.

### 10.1. Kiểm soát cấu hình vận hành là một phần của thiết kế

Nếu chính sách phí nằm ngoài mã chương trình, cần quyết định:

1. **Quyền sửa:** ai được sửa bảng, ai có quyền duyệt?
2. **Phiên bản và thời gian hiệu lực:** báo giá dùng bản nào; bản cũ có được tính lại không?
3. **Độ đầy đủ của bảng:** thiếu tổ hợp hạng khách/vùng thì từ chối hay có quy tắc dự phòng?
4. **Xung đột và ưu tiên:** nếu có nhiều quy tắc cùng áp dụng, thứ tự ưu tiên có được định nghĩa rõ không?
5. **Kiểm tra khi phát hành:** bộ kiểm tra schema, thử nghiệm ví dụ và bài toán biên có chạy trước khi kích hoạt không?
6. **Khả năng truy vết:** mỗi báo giá có thể chỉ ra mã phiên bản/chính sách đã dùng không?
7. **Khôi phục:** nếu phiên bản mới sai, có thể quay về bản đã kiểm tra mà vẫn giữ lịch sử không?

Không giải quyết những điểm này, data-driven có thể chỉ chuyển lỗi từ mã nguồn sang cấu hình mà khó phát hiện hơn.

### 10.2. Kiểm soát bất biến của DDD khi cấu hình thay đổi

Một chính sách được cấu hình có thể không thỏa bất biến mà domain yêu cầu. Ví dụ:

- Phí âm có thể khiến báo giá không hợp lệ.
- Ngưỡng miễn phí có thể sai đơn vị hoặc vượt giới hạn hợp đồng.
- Chính sách thiếu trường hợp vùng xa có thể khiến đơn hàng không thể báo giá.
- Hai quy tắc cùng mức ưu tiên có thể làm kết quả phụ thuộc vào thứ tự tải file.
- Một thay đổi danh sách vùng có thể làm mất ý nghĩa cũ của dữ liệu đã lưu.

DDD giúp phát biểu **điều kiện nào bắt buộc đúng**; DOP giúp thiết kế nơi kiểm tra rõ ràng; data-driven đòi hỏi các điều kiện đó được áp dụng cả lên **dữ liệu cấu hình** trước khi kích hoạt.

## 11. Kiểm thử ba tầng với cùng một tình huống

Có thể xác định chiến lược kiểm thử theo trách nhiệm:

| Tầng | Ví dụ kiểm tra | Mục tiêu |
|---|---|---|
| **Mô hình miền (DDD)** | Không thể thu phí âm; ngưỡng miễn phí bao gồm điểm bằng; báo giá không có nghĩa là đã thu tiền | Bảo vệ ngữ nghĩa và bất biến |
| **Dữ liệu cấu hình (data-driven)** | Từ chối rule trùng; từ chối số âm; thiếu rule báo lỗi; chọn đúng phiên bản | Bảo đảm bảng quy tắc đáng tin cậy |
| **Phép biến đổi (DOP)** | Cùng request và policy cho cùng kết quả; không sửa đầu vào; trả lỗi có cấu trúc | Dễ tái hiện và kiểm tra luồng |
| **Tích hợp** | Repository trả chính sách đúng phiên bản, quyền truy cập được kiểm tra, lỗi I/O được xử lý | Xác minh ranh giới thực tế |

Ví dụ một vài trường hợp biên cho `quoteShipping`:

```typescript
const requestAtThreshold: ShippingRequest = {
  tier: "standard",
  region: "urban",
  subtotalVnd: 300_000
};

const policy: ShippingPolicy = {
  version: "test-v1",
  rules: [
    { tier: "standard", region: "urban",
      baseFeeVnd: 30_000, freeFromVnd: 300_000 }
  ]
};

const atThreshold = quoteShipping(requestAtThreshold, policy);
if (!atThreshold.ok || atThreshold.value.shippingFeeVnd !== 0) {
  throw new Error("Tính phí sai tại ngưỡng miễn phí");
}

const belowThreshold = quoteShipping(
  { ...requestAtThreshold, subtotalVnd: 299_999 },
  policy
);
if (!belowThreshold.ok || belowThreshold.value.shippingFeeVnd !== 30_000) {
  throw new Error("Tính phí sai dưới ngưỡng");
}

const missingRule = quoteShipping(
  { tier: "vip", region: "remote", subtotalVnd: 200_000 },
  policy
);
if (missingRule.ok || missingRule.code !== "RULE_MISSING") {
  throw new Error("Phải báo lỗi thiếu quy tắc");
}
```

Các test chỉ kiểm tra những điều có ý nghĩa với nghiệp vụ và hợp đồng. Không cần tạo test so khớp nội bộ vòng lặp `find` hay giả lập lại đúng từng bước triển khai.

## 12. Bài tập phân loại tình huống

### Tình huống A — màn hình có thể cấu hình

Một hệ thống đọc JSON mô tả các trường cần hiển thị và điều kiện ẩn/hiện. Trong phần xử lý, một đối tượng giao diện giữ nhiều biến mutable, tự gọi API và tự cập nhật cấu hình.

**Câu hỏi:** Hệ thống có data-driven không? Đã chắc là DOP chưa? DDD có bắt buộc không?

**Gợi ý:** Việc JSON lựa chọn trường hiển thị là dấu hiệu của *data-driven programming*. Nhưng chưa có bằng chứng rằng trạng thái và luồng xử lý được biểu diễn tường minh. DDD chỉ cần ở mức phù hợp nếu các khái niệm/ngữ cảnh nghiệp vụ phức tạp đòi hỏi mô hình hóa sâu.

### Tình huống B — quy trình duyệt khoản vay

Một ngân hàng có các bước thẩm định, phê duyệt, giải ngân. Từng bước có thuật ngữ, quyền, trạng thái và quy tắc nhất quán riêng. Một số hạn mức/ràng buộc có thể được cấu hình theo sản phẩm.

**Câu hỏi:** Ba phương pháp nên được áp dụng ở đâu?

**Gợi ý:** DDD giúp phân định các bounded context và bất biến về trạng thái/khoản vay; data-driven có thể cấu hình hạn mức/phân luồng trong phạm vi cho phép; DOP giúp biểu diễn yêu cầu, kết quả thẩm định và phép chuyển trạng thái rõ ràng. Những quy định bắt buộc về phân quyền và kiểm toán không được giao hoàn toàn cho cấu hình tùy ý.

### Tình huống C — mô phỏng game

Một game lưu vị trí và vận tốc trong `Float32Array`, áp dụng `MovementSystem` cho nhiều entity. Mọi thông số lực hấp dẫn được viết cố định trong code, không có bảng cấu hình.

**Câu hỏi:** Đây có phải data-oriented hay data-driven không?

**Gợi ý:** Có dấu hiệu rõ của Data-Oriented Design ở cách bố trí/truy cập bộ nhớ và xử lý hệ thống. Chưa đủ dữ kiện để gọi nó là data-driven programming, vì thông số còn viết cố định. Cũng chưa thể kết luận phép xử lý là thuần hoặc trạng thái không bị chia sẻ ngầm; cần xem thiết kế thực tế.

### Tình huống D — cùng một hàm báo giá, thay chính sách

Nhóm phát triển có hàm `quoteShipping(request, policy)` thuần, và chính sách được nhận từ repository dưới dạng JSON đã được kiểm tra. Các bất biến miền được xác nhận bằng test.

**Câu hỏi:** Điểm nào thuộc DOP, điểm nào thuộc data-driven và điểm nào thuộc DDD?

**Gợi ý:** Chữ ký hàm và việc tách I/O thể hiện DOP; chính sách JSON quyết định giá trị phí thể hiện data-driven; cách định nghĩa báo giá, thuật ngữ và bất biến miền thuộc DDD.

## 13. Checklist khi lựa chọn cho dự án thật

Trước khi quyết định kiến trúc, tự trả lời các câu sau:

1. **Miền có phức tạp không?** Có nhiều thuật ngữ bị hiểu khác nhau, nhiều trạng thái và quy tắc bất biến? Nếu có, ưu tiên khám phá miền và bounded context theo DDD.
2. **Độ minh bạch của xử lý đã đủ chưa?** Có thể truyền dữ liệu cố định vào phép tính để tái hiện kết quả không? Nếu chưa, cải thiện hợp đồng dữ liệu, hàm biến đổi và ranh giới I/O theo DOP.
3. **Những gì thay đổi thường xuyên?** Mức phí/ngưỡng/bảng ánh xạ có thay đổi thường xuyên nhưng thuật toán ổn định không? Nếu có, cân nhắc data-driven rules với schema và phiên bản.
4. **Ai được phép sửa chính sách?** Có cách kiểm tra, phê duyệt, quan sát và khôi phục cấu hình không?
5. **Bất biến nào tuyệt đối không được cấu hình vượt qua?** Những điều kiện bảo đảm an toàn và đúng nghiệp vụ phải được thực thi ở lớp đáng tin cậy.
6. **Có nút thắt hiệu năng đã đo được chưa?** Nếu cần xử lý dữ liệu lớn, đo allocation, CPU, thời gian I/O, cache và mẫu truy cập trước khi thay bố cục dữ liệu hoặc dùng ECS/SIMD.
7. **Phức tạp thêm vào có đáng không?** Không áp đặt rule engine, nhiều tầng abstraction hoặc aggregate lớn chỉ vì muốn áp dụng tên một phương pháp.

## 14. Tổng kết

Có thể ghi nhớ ba câu hỏi trong một quyết định thiết kế:

- **DOP:** “Dữ liệu đi qua những phép xử lý nào, theo hợp đồng gì, và trạng thái được kiểm soát ở đâu?”
- **Data-driven programming:** “Những lựa chọn hành vi nào được mô tả bằng dữ liệu cấu hình để bộ xử lý áp dụng?”
- **DDD:** “Các khái niệm và bất biến đúng với nghiệp vụ là gì, và mô hình nào thuộc về ngữ cảnh nào?”

Chúng **không loại trừ nhau**. Một hệ thống có thể dùng DDD để xác định ý nghĩa “báo giá vận chuyển”, data-driven programming để thay đổi chính sách phí theo phiên bản, và DOP để tạo các phép biến đổi có đầu vào/kết quả tường minh, dễ thử nghiệm. Khi khối lượng tính toán tăng, Data-Oriented Design giúp xem xét locality, bố cục bộ nhớ, batch, ECS hoặc SIMD bằng **đo đạc thực tế**.

Nguyên tắc quan trọng nhất là **xác định vấn đề mình đang giải quyết trước khi chọn thuật ngữ và kỹ thuật**: đúng nghiệp vụ, dễ hiểu và dễ kiểm thử, thay đổi chính sách linh hoạt, hay hiệu năng xử lý dữ liệu lớn. Một thiết kế tốt thường kết hợp các phương pháp theo đúng trách nhiệm của từng phần.
