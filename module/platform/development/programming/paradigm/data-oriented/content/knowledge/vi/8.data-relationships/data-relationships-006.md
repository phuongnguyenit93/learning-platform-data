# Phi chuẩn hóa có chủ đích và chi phí đồng bộ dữ liệu lặp

## Mục tiêu và bối cảnh

Trong chương **Quan hệ dữ liệu** của **Data Oriented Programming**, câu hỏi quan trọng không chỉ là “có nên tách dữ liệu thành nhiều bảng hay không”, mà là **một thông tin tồn tại ở những đâu, nơi nào giữ giá trị có thẩm quyền và những bản sao phục vụ cách đọc nào**.

**Chuẩn hóa** thường giúp biểu diễn mỗi sự thật nghiệp vụ ở nơi thích hợp, giảm các trường phải cập nhật đồng thời. **Phi chuẩn hóa (denormalization)** là chủ động lưu thêm thông tin có thể tính lại hoặc lấy từ nơi khác, nhằm phục vụ truy vấn, độ trễ, tính sẵn sàng hay mô hình truy cập cụ thể. Đây có thể là lựa chọn đúng, miễn là chi phí đồng bộ dữ liệu lặp được xem như một phần của thiết kế.

Mục tiêu của bài:

1. Phân biệt **dữ liệu gốc có thẩm quyền**, **bản sao phục vụ đọc**, **giá trị dẫn xuất** và **sự kiện lịch sử có ý nghĩa riêng**.
2. Xác định khi nào việc lặp dữ liệu giúp ích, khi nào làm tăng rủi ro sai lệch.
3. Thiết kế read model phi chuẩn hóa bằng hàm biến đổi rõ đầu vào/đầu ra, không sửa nguồn dữ liệu.
4. Đánh giá những cách đồng bộ: cùng giao dịch, tái dựng khi đọc, cache invalidation và cập nhật bất đồng bộ qua sự kiện.
5. Lập hợp đồng về **độ mới**, **phiên bản**, **quyền sở hữu** và cách phát hiện dữ liệu dẫn xuất đã lỗi thời.
6. Liên hệ phi chuẩn hóa logic với AoS/SoA, tính cục bộ bộ nhớ, ECS, batch processing và SIMD mà không đánh đồng các khái niệm.

> **Phạm vi ví dụ:** chúng ta tính tổng giá trị các đơn có `status = "paid"` theo một quy tắc minh họa. Số tiền lưu bằng đồng Việt Nam, chưa tính thuế, vận chuyển, hoàn tiền, thời điểm ghi nhận doanh thu và các nghiệp vụ kế toán khác. Đó là chỉ số kỹ thuật của bài học, không phải công thức doanh thu chính thức.

## 1. Dữ liệu lặp có thể mang nhiều ý nghĩa khác nhau

Đừng kết luận hai trường là “dữ liệu trùng” chỉ vì tên hoặc giá trị của chúng giống nhau tại một thời điểm.

Giả sử sản phẩm `P-01` hiện có giá niêm yết `170000` VND, trong khi đơn đã thanh toán tháng trước lưu `unitPriceVnd = 150000`. Hai giá trị **khác nghĩa**:

- **Giá niêm yết hiện tại** là một thuộc tính của danh mục sản phẩm, có thể thay đổi.
- **Giá chốt tại lúc đặt hàng** là sự thật lịch sử của dòng đơn hàng, phải được giữ theo hợp đồng chứng từ.

Không nên bỏ giá chốt trong đơn rồi mỗi lần báo cáo lại dùng giá hiện tại của danh mục. Việc ghi lại giá tại thời điểm giao dịch là **snapshot nghiệp vụ cần thiết**, không đơn thuần là một bản sao dư thừa để tăng tốc truy vấn.

Ngược lại, nếu đơn hàng chỉ giữ `customerId`, còn màn hình danh sách lưu thêm `customerDisplayName` để tránh tra tên khách mỗi lần đọc, tên khách trong danh sách là **bản sao dẫn xuất**. Nếu khách đổi tên, bản sao đó có thể lỗi thời.

| Dữ liệu | Ý nghĩa | Nguồn có thẩm quyền | Có cần đồng bộ khi nguồn đổi? |
| --- | --- | --- | --- |
| `Customer.displayName` | Tên hiển thị hiện tại | Hồ sơ khách hàng | Có, với nơi hiển thị **tên hiện tại** |
| `Order.customerId` | Tham chiếu khách của đơn | Đơn hàng | Không thay chỉ vì khách đổi tên |
| `OrderCard.customerName` | Tên hiện tại được sao chép để hiển thị | Dẫn xuất từ `Customer.displayName` | Có, theo chính sách độ mới của read model |
| `OrderLine.unitPriceVnd` | Giá đã chốt cho dòng đơn | Dòng đơn hàng | Không thay khi giá danh mục đổi |
| `OrderCard.totalVnd` | Giá trị đơn được tính từ các dòng | Dẫn xuất từ `Order.lines` | Có, nếu các dòng của đơn được chỉnh sửa hợp lệ |
| `CustomerPaidSummary.paidTotalVnd` | Tổng các đơn `paid` của một khách | Dẫn xuất từ tập đơn | Có khi đơn/thanh toán liên quan thay đổi |

Hai nhóm thường cần xử lý khác nhau:

- **Sự thật độc lập theo thời điểm:** được lưu lại để bảo vệ ý nghĩa lịch sử, kể cả khi có trường cùng tên ở nơi khác.
- **Bản sao hoặc kết quả tính toán:** có thể được tạo lại từ nguồn; phải có chiến lược làm mới, kiểm tra phiên bản và xử lý lỗi đồng bộ.

## 2. Bắt đầu từ biểu diễn nguồn rõ quan hệ

Thiết kế gốc có thể tách thông tin khách hàng khỏi đơn hàng. Đơn giữ `customerId` để biểu diễn quan hệ; nhiều đơn có thể thuộc cùng một khách.

```text
Customer C-01: tên "An"
    │
    ├──── Order O-101 (paid): 2 × 150.000 + 1 × 80.000
    │
    └──── Order O-103 (paid): 1 × 200.000

Customer C-02: tên "Bình"
    │
    └──── Order O-102 (pending): 1 × 100.000
```

Một cách biểu diễn bằng TypeScript:

```ts
type Customer = Readonly<{
  id: string;
  displayName: string;
}>;

type OrderStatus = "pending" | "paid" | "cancelled";

type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  status: OrderStatus;
  lines: readonly OrderLine[];
}>;

type SourceSnapshot = Readonly<{
  revision: number;
  customers: ReadonlyMap<string, Customer>;
  orders: readonly Order[];
}>;

const sourceV1: SourceSnapshot = {
  revision: 1,
  customers: new Map([
    ["C-01", { id: "C-01", displayName: "An" }],
    ["C-02", { id: "C-02", displayName: "Bình" }],
  ]),
  orders: [
    {
      id: "O-101", customerId: "C-01", status: "paid",
      lines: [
        { sku: "P-01", quantity: 2, unitPriceVnd: 150_000 },
        { sku: "P-02", quantity: 1, unitPriceVnd: 80_000 },
      ],
    },
    {
      id: "O-102", customerId: "C-02", status: "pending",
      lines: [
        { sku: "P-03", quantity: 1, unitPriceVnd: 100_000 },
      ],
    },
    {
      id: "O-103", customerId: "C-01", status: "paid",
      lines: [
        { sku: "P-04", quantity: 1, unitPriceVnd: 200_000 },
      ],
    },
  ],
};
```

Ở ví dụ này, `SourceSnapshot` đại diện cho **một phiên bản dữ liệu có thể đọc nhất quán**. `revision` là số phiên bản toàn cục tăng khi một thay đổi nghiệp vụ được chấp nhận. Đây là quy ước của ví dụ, không phải thứ TypeScript tự cấp hoặc bảo đảm.

Một hệ thống thực tế phải kiểm tra khi nhận dữ liệu:

- `customerId` trong mỗi đơn phải tham chiếu đến khách tồn tại, hoặc phải có chính sách riêng cho khách đã ngừng hoạt động.
- `id` khách và đơn không rỗng; ID đơn duy nhất trong tập dữ liệu.
- `quantity` là số nguyên dương an toàn; `unitPriceVnd` là số nguyên không âm an toàn.
- Phép nhân và tổng tiền cũng phải nằm trong phạm vi `Number.isSafeInteger`.
- Reader không được sửa trực tiếp các object và `Map` đang được chia sẻ.

`ReadonlyMap`, `readonly` và `Readonly<T>` biểu đạt ý định ở cấp kiểu TypeScript; chúng **không** khóa object hoặc bộ nhớ ở runtime. Nếu còn một bí danh mutable được phép ghi, “snapshot” có thể bị thay đổi. Cần kiểm soát quyền sở hữu hoặc tạo bản sao khi đi qua ranh giới không tin cậy.

## 3. Tạo bản đọc phi chuẩn hóa từ dữ liệu nguồn

Trang danh sách đơn hàng thường cần mã đơn, tên khách, trạng thái và số tiền. Nếu mỗi lần tải trang lại lấy từng khách rồi quét từng dòng để tính tổng, có thể phải truy cập nhiều nguồn hoặc lặp phép tính.

Ta có thể tạo một **read model** `OrderCard` chứa những trường đã được phối ghép và tính toán:

```ts
type OrderCard = Readonly<{
  orderId: string;
  customerId: string;
  customerName: string;
  status: OrderStatus;
  totalVnd: number;
  sourceRevision: number;
}>;

function orderTotalVnd(order: Order): number {
  let total = 0;
  for (const line of order.lines) {
    if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitPriceVnd) || line.unitPriceVnd < 0) {
      throw new Error("Dòng đơn hàng không hợp lệ");
    }

    const value = line.quantity * line.unitPriceVnd;
    if (!Number.isSafeInteger(value)) {
      throw new Error("Giá trị dòng vượt số nguyên an toàn");
    }
    total += value;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Tổng đơn vượt số nguyên an toàn");
    }
  }
  return total;
}

function buildOrderCards(snapshot: SourceSnapshot): readonly OrderCard[] {
  return snapshot.orders.map((order) => {
    const customer = snapshot.customers.get(order.customerId);
    if (!customer) {
      throw new Error("Không tìm thấy khách: " + order.customerId);
    }
    return {
      orderId: order.id,
      customerId: customer.id,
      customerName: customer.displayName,
      status: order.status,
      totalVnd: orderTotalVnd(order),
      sourceRevision: snapshot.revision,
    };
  });
}

const cardsV1 = buildOrderCards(sourceV1);
console.log(cardsV1);
/*
[
  { orderId: "O-101", customerId: "C-01", customerName: "An",
    status: "paid", totalVnd: 380000, sourceRevision: 1 },
  { orderId: "O-102", customerId: "C-02", customerName: "Bình",
    status: "pending", totalVnd: 100000, sourceRevision: 1 },
  { orderId: "O-103", customerId: "C-01", customerName: "An",
    status: "paid", totalVnd: 200000, sourceRevision: 1 }
]
*/
```

Ở đây, `"An"` xuất hiện trong cả hai `OrderCard` của C-01. Tên không còn được lấy trực tiếp từ một bản ghi khách duy nhất mỗi khi đọc danh sách. Tổng `380000` của O-101 là giá trị **dẫn xuất** từ các dòng; nếu có sửa dòng hợp lệ, read model cần tính lại.

`buildOrderCards` chỉ đọc `SourceSnapshot` và tạo các object mới. Nó không có I/O, không thay `customers` hoặc `orders`. Tách phép biến đổi khỏi mô hình giúp dùng cùng bộ đầu vào để kiểm thử và tái dựng read model khi cần.

### Lợi ích có thể đo và cái giá đi kèm

**Lợi ích đọc:** màn hình có thể đọc một bản ghi `OrderCard` đã chứa dữ liệu nó cần, không phải tham gia phép ghép khách và tính tổng dòng tại mỗi lần truy vấn.

**Chi phí ghi và lưu trữ:** phải cấp phát hoặc lưu các trường `customerName`, `totalVnd` và metadata phiên bản; khi khách đổi tên hoặc các dòng đơn đổi, cần cập nhật bản dẫn xuất tương ứng. Chuyển đổi một lần rồi đọc nhiều lần có thể hợp lý; tái dựng toàn bộ cho mỗi lần đọc có thể không mang lại lợi ích.

**Rủi ro nhất quán:** một bản đọc có thể còn tên cũ trong lúc nguồn đã đổi tên mới. Muốn hiểu hệ thống có đáp ứng yêu cầu không, phải quy định **mức độ mới tối thiểu** mà người dùng hoặc tác vụ cần.

## 4. Khi nguồn thay đổi: làm gì với các bản sao?

Giả sử chủ sở hữu dữ liệu khách hàng xác nhận đổi tên C-01 từ `"An"` thành `"An Nguyễn"`. Nếu UI đang hiển thị `cardsV1`, tên ở hai dòng vẫn là `"An"`. Đây không nhất thiết là lỗi ngay lập tức nếu giao diện cho phép đọc snapshot cũ; nhưng là lỗi nếu hợp đồng yêu cầu luôn hiển thị tên mới sau khi cập nhật thành công.

Để minh họa chuyển đổi bất biến, ta tạo một `SourceSnapshot` mới:

```ts
function renameCustomer(
  previous: SourceSnapshot,
  customerId: string,
  newDisplayName: string
): SourceSnapshot {
  const customer = previous.customers.get(customerId);
  if (!customer) throw new Error("Không tìm thấy khách hàng");

  const normalizedName = newDisplayName.trim();
  if (normalizedName.length === 0 || normalizedName.length > 80) {
    throw new Error("Tên hiển thị không hợp lệ");
  }

  const nextRevision = previous.revision + 1;
  if (!Number.isSafeInteger(nextRevision)) {
    throw new Error("Phiên bản không còn là số nguyên an toàn");
  }

  const nextCustomers = new Map(previous.customers);
  nextCustomers.set(customerId, {
    ...customer,
    displayName: normalizedName,
  });

  return { ...previous, revision: nextRevision, customers: nextCustomers };
}

const sourceV2 = renameCustomer(sourceV1, "C-01", "An Nguyễn");
const cardsV2 = buildOrderCards(sourceV2);

console.log(cardsV1[0]?.customerName); // "An"
console.log(cardsV2[0]?.customerName); // "An Nguyễn"
console.log(cardsV2[2]?.customerName); // "An Nguyễn"
console.log(cardsV1[0]?.sourceRevision); // 1
console.log(cardsV2[0]?.sourceRevision); // 2
```

Phép cập nhật chỉ tạo `Map` mới và object khách C-01 mới; các đơn không đổi được tái sử dụng theo hợp đồng không sửa. Cả `cardsV1` và `cardsV2` có thể tồn tại để phục vụ reader đang đọc những phiên bản khác nhau. Đây là một ví dụ của **structural sharing** và **xử lý dữ liệu theo phiên bản**.

Nếu read model được lưu thành bảng/cache độc lập, một lệnh đổi tên khách có thể cần làm mới nhiều dòng. Gọi `d` là số đơn đang có bản card chứa tên của khách đó:

- Làm mới **toàn bộ** các card thường cần quét `n` đơn, dù chỉ một khách thay đổi.
- Làm mới **theo khách** có thể tra các card cần thay bằng index `customerId → orderIds`, nhưng phải duy trì index đó khi có đơn mới hoặc khi đơn chuyển khách (nếu nghiệp vụ cho phép).
- Nếu chỉ cần tên hiện tại khi người dùng mở chi tiết, có thể bỏ trường tên trong card và đọc tên khách khi cần, tránh chi phí nhân bản tên.

**Không nên đánh dấu `cardsV1` thành dữ liệu mới bằng cách chỉ thay `sourceRevision`.** Phiên bản là bằng chứng về nguồn đã dùng khi tạo phép chiếu; đổi nhãn mà không tính lại giá trị sẽ khiến dữ liệu cũ trông như đã được làm mới.

### Một biểu đồ phụ thuộc đơn giản

```mermaid
flowchart TD
    C["Customer C-01: displayName"] --> A["OrderCard O-101: customerName"]
    C --> B["OrderCard O-103: customerName"]
    O1["Order O-101: lines/status"] --> A
    O2["Order O-103: lines/status"] --> B
    O1 --> S["CustomerPaidSummary C-01"]
    O2 --> S
```

Khi `Customer.displayName` đổi, hai card phụ thuộc phải được làm mới, nhưng **`CustomerPaidSummary` không nhất thiết thay đổi** vì tổng thanh toán không phụ thuộc tên. Đó là lý do một sơ đồ phụ thuộc trường chính xác thường hiệu quả hơn chính sách vô hiệu hóa tất cả dữ liệu ở mọi nơi.

## 5. Chọn chính sách đồng bộ theo yêu cầu nhất quán

Có ít nhất bốn chiến lược thường gặp. Không có một chiến lược tốt nhất cho mọi trường hợp.

| Chiến lược | Cách hoạt động | Điểm mạnh | Giá phải trả |
| --- | --- | --- | --- |
| **Tính khi đọc** | Lấy nguồn có thẩm quyền rồi ghép/tính khi cần | Thông tin mới theo nguồn đã đọc, ít bản sao lưu lâu | Thời gian truy vấn và tài nguyên đọc lớn hơn |
| **Cập nhật cùng giao dịch** | Ghi nguồn và read model trong cùng giao dịch có bảo đảm nguyên tử | Sau commit, nguồn và bản dẫn xuất nhất quán ở phạm vi giao dịch | Ghi chậm hơn, phạm vi khóa/giao dịch và số dòng cập nhật tăng |
| **Cache + invalidation** | Lưu kết quả đọc; khi nguồn đổi thì xóa/đánh dấu cache để tái tính | Tăng tốc các lần đọc lặp lại | Có cửa sổ dữ liệu cũ; cạnh tranh tái tính, lỗi invalidation |
| **Sự kiện bất đồng bộ** | Ghi nguồn rồi phát sự kiện cho bộ dựng read model | Có thể mở rộng read workload riêng, tách vòng đời ghi/đọc | Độ trễ hội tụ, xử lý lặp/sai thứ tự và khôi phục lỗi |

**Cập nhật cùng giao dịch** chỉ bảo đảm nguyên tử nếu các bản ghi thực sự nằm trong cùng phạm vi giao dịch được hệ thống lưu trữ hỗ trợ. Ghi một bảng rồi gọi API dịch vụ khác là **hai thao tác riêng**; không thể gọi chúng là một giao dịch chỉ vì nằm trong một hàm ứng dụng.

Với **sự kiện bất đồng bộ**, nên dùng một cơ chế ghi sự kiện bền vững cùng với cập nhật nguồn, chẳng hạn transactional outbox khi phù hợp. Nếu nguồn commit nhưng sự kiện mất trước khi phát, bản đọc có thể không bao giờ được cập nhật. Ngược lại, nếu sự kiện được phát trước rồi nguồn rollback, reader có thể nhận một sự kiện không phản ánh trạng thái đã commit.

### Những hợp đồng độ mới cần viết rõ

Thay vì mô tả “cache cập nhật tương đối nhanh”, hãy chọn một cam kết có thể đo:

- **Nhất quán mạnh ở phạm vi giao dịch:** sau một commit thành công, mọi lần đọc từ nơi có bảo đảm thích hợp thấy trạng thái đã commit.
- **Read-your-writes trong một phiên làm việc:** người vừa đổi tên nhìn thấy tên mới qua đường đọc được thiết kế hỗ trợ, có thể đọc thẳng nguồn hoặc bản cache cục bộ đã cập nhật.
- **Nhất quán cuối cùng:** read model có thể tạm thời cũ nhưng hội tụ nếu sự kiện được xử lý thành công; cần giới hạn/truy vết độ trễ và quy trình khôi phục.
- **Snapshot theo phiên bản:** reader cố định một revision, chấp nhận không phải mới nhất nhưng yêu cầu các trường cùng thuộc một phiên bản hợp lệ.

Với một dashboard tổng hợp chậm vài giây, nhất quán cuối cùng có thể chấp nhận. Với kiểm tra tồn kho, chuyển tiền hoặc giới hạn cấp phát, dựa vào bản sao có thể lỗi thời để đưa ra quyết định quan trọng có thể gây sai lệch; những quyết định đó thường cần kiểm tra tại nguồn có thẩm quyền với thao tác phối hợp phù hợp.

## 6. Ngăn bản sao bị cập nhật lặp, sai thứ tự hoặc bỏ sót

Một read model theo sự kiện cần xử lý ba vấn đề cơ bản:

1. **Lặp lại:** message được giao nhiều lần. Việc cập nhật phải có tính idempotent theo ID sự kiện/phiên bản, tránh cộng tổng tiền hai lần.
2. **Sai thứ tự:** sự kiện phiên bản mới có thể đến trước phiên bản cũ. Không được để cập nhật cũ ghi đè kết quả mới.
3. **Bỏ sót:** sự kiện có thể không đến hoặc handler có thể lỗi. Phải có cách chạy lại hoặc tái dựng từ nguồn.

Ví dụ với sự kiện đổi tên khách:

```ts
type CustomerRenamed = Readonly<{
  customerId: string;
  customerVersion: number;
  newDisplayName: string;
}>;

type CustomerNameProjection = Readonly<{
  customerId: string;
  version: number;
  displayName: string;
}>;

// Giả định có snapshot từ nguồn đáng tin cậy trước khi nhận sự kiện.
function applyRename(
  current: CustomerNameProjection,
  event: CustomerRenamed
): CustomerNameProjection {
  if (current.customerId !== event.customerId) {
    throw new Error("Sự kiện của khách khác");
  }
  if (!Number.isSafeInteger(event.customerVersion) ||
      event.customerVersion <= 0) {
    throw new Error("Phiên bản sự kiện không hợp lệ");
  }

  if (event.customerVersion <= current.version) {
    return current; // Sự kiện đã xử lý hoặc cũ.
  }
  if (event.customerVersion !== current.version + 1) {
    throw new Error("Thiếu sự kiện trung gian; cần tái đồng bộ");
  }

  const name = event.newDisplayName.trim();
  if (!name) throw new Error("Tên trống");

  return {
    customerId: current.customerId,
    version: event.customerVersion,
    displayName: name,
  };
}

const p1: CustomerNameProjection = {
  customerId: "C-01", version: 1, displayName: "An",
};
const renameEvent: CustomerRenamed = {
  customerId: "C-01", customerVersion: 2, newDisplayName: "An Nguyễn",
};
const p2 = applyRename(p1, renameEvent);

console.log(p2.displayName); // "An Nguyễn"
console.log(applyRename(p2, renameEvent) === p2); // true
```

Mẫu trên chỉ minh họa projection **một khách** với phiên bản tăng từng bước. Phiên bản `customerVersion` thuộc khách riêng, **không được đánh đồng** với `SourceSnapshot.revision` toàn cục đã dùng trước đó. Muốn áp dụng vào nhiều `OrderCard`, cần thêm cách tìm mọi card của khách này, thực hiện cập nhật theo đúng phiên bản và bảo đảm thao tác lưu projection có điều kiện để hai worker không ghi đè nhau.

Nếu sự kiện phiên bản 4 đến khi projection đang ở 2, handler từ chối thay vì đoán tên ở phiên bản 3. Hệ thống thực cần hàng đợi xử lý lại, lấy snapshot mới từ nguồn hoặc tái dựng projection. Với thông tin được phép lấy từ một snapshot hiện tại, một chiến lược khác có thể là cập nhật thẳng lên phiên bản mới nhất; lựa chọn này cũng phải là một hợp đồng rõ ràng.

### Không cộng dồn theo sự kiện nếu không có bảo vệ

Ví dụ một message `OrderPaid` bị giao hai lần. Nếu handler chỉ viết:

```ts
// Sai nếu cùng sự kiện được giao lặp lại:
// summary.paidTotalVnd += event.amountVnd;
```

thì kết quả sẽ tăng gấp đôi. Cần lưu ID sự kiện đã áp dụng hoặc điều kiện phiên bản, hoặc chọn cách **tái tính từ tập đơn nguồn đã được xác nhận**. Với phép tổng hợp, cần định nghĩa sự kiện nào làm tăng, giảm hoặc hiệu chỉnh giá trị khi đơn bị hủy, hoàn tiền hoặc thay đổi trạng thái. Không thể chỉ cộng số tiền mãi mãi.

## 7. Đánh giá chi phí đọc, ghi và độ khuếch đại cập nhật

Để ra quyết định có căn cứ, hãy đo các đại lượng liên quan đến hệ thống thực:

- `R`: số lần đọc trong một khoảng thời gian.
- `W`: số lần thay đổi nguồn trong cùng khoảng.
- `d`: số bản ghi dẫn xuất trung bình phải cập nhật khi một thay đổi xảy ra.
- `C_join`: chi phí trung bình đọc có ghép/tính từ nguồn.
- `C_card`: chi phí trung bình đọc read model đã materialize.
- `C_sync`: chi phí tăng thêm để cập nhật các bản dẫn xuất theo một lần ghi.
- Chi phí lưu trữ, bộ nhớ, xây index, thu gom bộ nhớ, khôi phục và ảnh hưởng khi có sự cố.

Một mô hình quyết định ban đầu:

```text
Lợi ích đọc (đơn vị tài nguyên) ≈ R × (C_join − C_card)
Chi phí cập nhật tăng thêm     ≈ W × C_sync
Chỉ nên cân nhắc phi chuẩn hóa lưu bền nếu lợi ích đọc đủ lớn
so với chi phí cập nhật, lưu trữ và rủi ro nhất quán.
```

**Ví dụ giả định, không phải kết quả benchmark:** trong một ngày có 20.000 lượt đọc và 200 lượt cập nhật. Nếu read model tiết kiệm bình quân 4 ms công việc trên mỗi lượt đọc thì tiết kiệm tổng cộng `20.000 × 4 = 80.000 ms` (80 giây **thời gian thao tác cộng dồn**). Nếu cập nhật bản dẫn xuất tốn thêm trung bình 30 ms mỗi lần ghi, tăng thêm `200 × 30 = 6.000 ms` (6 giây cộng dồn). Các con số này chỉ minh họa phép tính; chúng **không** phản ánh chi phí đồng thời, phân vị độ trễ, nhân công vận hành, dung lượng lưu trữ hoặc rủi ro dữ liệu sai.

Đặc biệt, `d` có thể làm chi phí ghi tăng mạnh: một thay đổi tên khách có một triệu đơn đã lưu dạng card sẽ buộc cập nhật rất nhiều bản ghi nếu card nhân bản tên. Với bài toán đó, giữ `customerId` và tra tên từ một bảng khách được cache, hoặc chỉ materialize nhóm đơn đang hoạt động, có thể hợp lý hơn.

### Bốn câu hỏi định lượng

| Câu hỏi | Dấu hiệu nên xem xét phi chuẩn hóa | Dấu hiệu nên giữ cấu trúc nguồn/ghép khi đọc |
| --- | --- | --- |
| Tần suất đọc và ghi? | Đọc nhiều, trường dẫn xuất ít thay đổi | Ghi nhiều hoặc dữ liệu lặp thường xuyên thay đổi |
| Độ trễ mục tiêu? | Truy vấn ghép/tính không đạt yêu cầu sau khi tối ưu hợp lý | Truy vấn nguồn đã đáp ứng SLO |
| Khả năng chấp nhận dữ liệu cũ? | Có chính sách độ mới rõ và cơ chế phát hiện chậm | Quyết định cần giá trị mới nhất tại nguồn |
| Độ phức tạp vận hành? | Có năng lực theo dõi, rebuild, phát lại sự kiện | Không có cơ chế phục hồi hoặc kiểm chứng nhất quán |

Không lấy mỗi số lượng dòng hoặc số lượng bảng làm tiêu chí duy nhất. Bố trí index, phân vùng dữ liệu, mẫu truy vấn, mạng và cache cũng ảnh hưởng chi phí thực tế.

## 8. Phân biệt phi chuẩn hóa với việc chọn bố trí bộ nhớ

**Phi chuẩn hóa logic** tạo thêm bản sao hoặc dữ liệu dẫn xuất để phục vụ nhu cầu sử dụng. **Bố trí bộ nhớ** quyết định các trường/phần tử được đặt và truy cập ra sao. Hai quyết định có liên quan nhưng không đồng nghĩa.

Ví dụ:

- `OrderCard` lặp tên khách và tổng tiền là **phi chuẩn hóa logic**.
- `OrderCard[]` dưới dạng mảng các đối tượng là một lựa chọn **Array of Structures (AoS)**.
- Tách `totalVnd` thành một `Float64Array`, `isPaid` thành `Uint8Array` là một phép chiếu **Structure of Arrays (SoA)**.
- SoA được tạo **tạm thời** từ cùng snapshot để xử lý một lượt có thể không cần lưu bền một bản sao. Nhưng nếu giữ SoA như cache độc lập, nó cũng cần chiến lược làm mới khi nguồn thay đổi.

```ts
type RevenueColumns = Readonly<{
  totalVnd: Float64Array;
  isPaid: Uint8Array;
  sourceRevision: number;
}>;

function toRevenueColumns(
  cards: readonly OrderCard[]
): RevenueColumns {
  if (cards.length === 0) {
    return {
      totalVnd: new Float64Array(),
      isPaid: new Uint8Array(),
      sourceRevision: 0, // 0 quy ước là không có phiên bản nguồn.
    };
  }

  const revision = cards[0]!.sourceRevision;
  const totalVnd = new Float64Array(cards.length);
  const isPaid = new Uint8Array(cards.length);

  cards.forEach((card, i) => {
    if (card.sourceRevision !== revision) {
      throw new Error("Không được trộn các phiên bản nguồn");
    }
    totalVnd[i] = card.totalVnd;
    isPaid[i] = card.status === "paid" ? 1 : 0;
  });

  return { totalVnd, isPaid, sourceRevision: revision };
}

function sumPaidColumns(columns: RevenueColumns): number {
  if (columns.totalVnd.length !== columns.isPaid.length) {
    throw new Error("Cột không thẳng hàng");
  }

  let total = 0;
  for (let i = 0; i < columns.totalVnd.length; i++) {
    if (columns.isPaid[i] !== 1) continue;
    total += columns.totalVnd[i]!;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Tổng vượt số nguyên an toàn");
    }
  }
  return total;
}

console.log(sumPaidColumns(toRevenueColumns(cardsV1))); // 580000
```

Trong `toRevenueColumns`, cờ `isPaid[i]` và `totalVnd[i]` phải cùng thuộc một card. Nếu thêm/xóa/sắp xếp một cột nhưng quên cột kia, phép tính có thể sai dù **giá trị từng phần tử** đều hợp lệ.

Ví dụ dùng `Float64Array` cho tiền vì nó biểu diễn chính xác mọi số nguyên trong phạm vi safe integer của JavaScript; nếu tổng số tiền vượt giới hạn đó thì cần kiểu dữ liệu/chiến lược xử lý phù hợp. `TypedArray` không trở thành bất biến chỉ vì được đặt trong một object `Readonly`. Các view tạo bởi `subarray()` còn có thể chia sẻ cùng buffer; cần quản lý quyền sở hữu vùng ghi.

Các cột liên tiếp có thể cải thiện **tính cục bộ bộ nhớ** khi quét nhiều lần trên ít trường. Xử lý theo **batch** có thể chia quét thành các lô với vùng dữ liệu và kết quả cục bộ. **SIMD** có thể thực hiện một phép tính trên nhiều phần tử số nếu môi trường hỗ trợ; việc chỉ dùng `TypedArray` không bảo đảm JavaScript engine dùng SIMD. Nên đo tổng thời gian gồm cả chuyển đổi sang cột, đồng bộ cache và đọc/ghi.

Trong **ECS (Entity–Component–System)**, cùng một thành phần có thể được nhiều system đọc, còn một số system khác tạo dữ liệu dẫn xuất, chẳng hạn `WorldTransform` từ quan hệ cha-con và `LocalTransform`. Nếu materialize `WorldTransform` để render nhanh, phải có cơ chế đánh dấu dirty, thứ tự cập nhật và xử lý khi cấu trúc cha-con thay đổi. Đây cũng là bài toán chi phí đồng bộ dữ liệu dẫn xuất, được đặt trong bối cảnh game/mô phỏng.

## 9. Thiết kế cho lỗi và khả năng tái dựng

Phi chuẩn hóa có chủ đích cần một **đường khôi phục**. Nếu read model sai hoặc bị xóa, phải biết cách dựng lại từ sự thật có thẩm quyền.

Một quy trình có thể gồm:

1. **Chọn nguồn và mốc nhất quán:** lấy snapshot theo revision, transaction snapshot hoặc điểm đánh dấu log phù hợp.
2. **Tái dựng bản dẫn xuất:** chạy phép chuyển đổi xác định với dữ liệu gốc đã kiểm tra.
3. **Bắt kịp thay đổi đang phát sinh:** phát lại những sự kiện sau mốc snapshot, không áp dụng lặp.
4. **Đối chiếu:** so sánh số bản ghi, ID, tổng tiền, phiên bản và các bất biến nghiệp vụ.
5. **Công bố atomically khi có thể:** chuyển reader sang projection hoàn chỉnh; tránh đọc một phần bản mới, một phần bản cũ.
6. **Theo dõi sau công bố:** đo thời gian chậm, số sự kiện tồn đọng và tỷ lệ lệch giữa nguồn với bản dẫn xuất.

Không phải mọi hệ thống đều cần một hệ thống sự kiện phức tạp. Nếu chỉ có vài nghìn đơn và một báo cáo ít khi chạy, tính lại từ nguồn có thể đơn giản và đáng tin hơn. Khi khối lượng lớn, cần thiết kế đủ chi tiết để chi phí tái dựng không làm gián đoạn dịch vụ.

### Các tín hiệu nên giám sát

| Tín hiệu | Ý nghĩa |
| --- | --- |
| `sourceRevision - projectedRevision` | Chênh lệch phiên bản trong trường hợp có cùng hệ đánh số |
| Thời gian kể từ sự kiện chưa áp dụng lâu nhất | Độ trễ hội tụ của read model |
| Số lần retry và lỗi áp dụng sự kiện | Khả năng đồng bộ gặp vấn đề |
| Số bản ghi không tìm thấy tham chiếu khách | Dữ liệu gốc hoặc phép chuyển có quan hệ sai |
| Chênh lệch tổng tiền giữa nguồn và projection | Dữ liệu dẫn xuất có thể sai |
| Thời gian và bộ nhớ để rebuild | Khả năng phục hồi trong tình huống thực tế |

Không lấy `sourceRevision - projectedRevision` làm số sự kiện còn thiếu nếu mỗi hệ thống dùng một bộ đếm khác nhau. Nếu một projection xây từ nhiều nguồn, thường phải theo dõi **watermark hoặc phiên bản riêng cho từng nguồn**, không thể gói mọi tính nhất quán vào một số toàn cục không có định nghĩa rõ.

## 10. Các lỗi thiết kế thường gặp

| Lỗi | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Không có nguồn có thẩm quyền | Tên khách bị sửa trực tiếp cả ở bảng khách và card | Chọn một nguồn, quy định writer |
| Không phân biệt lịch sử với dữ liệu lặp | Dùng giá danh mục hiện tại cho đơn cũ | Giữ giá chốt theo nghiệp vụ |
| Cập nhật một nơi, quên nơi khác | Đổi `Customer.displayName`, card giữ tên cũ vô hạn | Duy trì phụ thuộc và chính sách làm mới |
| Double-write xuyên dịch vụ không có bảo đảm | Ghi DB nguồn thành công, ghi cache lỗi | Dùng invalidation, outbox hoặc quy trình phục hồi |
| Event handler không idempotent | Sự kiện `OrderPaid` làm tăng tổng hai lần | Dedupe/phiên bản/tái tính từ nguồn |
| Trộn phiên bản trong một báo cáo | Tên khách ở v2, số tiền đơn ở v1 mà không có quy tắc | Snapshot hoặc watermark nhất quán |
| Tái dựng không kiểm chứng | Projection mới thiếu hàng nhưng vẫn công bố | Đối chiếu ID, đếm, tổng và mẫu |
| Quá nhiều trường dẫn xuất | Card chứa toàn bộ hồ sơ khách và nhiều chỉ số không dùng | Chỉ lưu trường thực sự cần |
| Đánh đồng projection với nguồn | Dựa vào cache chậm để quyết định còn hàng | Kiểm tra tại nguồn có thẩm quyền |

## 11. Bài tập vận dụng

**Bài 1 – Xác định đâu là dữ liệu lặp.** Danh mục sản phẩm có `currentPriceVnd`; dòng đơn có `unitPriceVnd` đã chốt; danh sách đơn có `customerName` và `totalVnd`. Hãy phân loại các trường thành sự thật lịch sử, dữ liệu hiện hành và dữ liệu dẫn xuất. Trường nào phải cập nhật khi danh mục thay giá hoặc khách đổi tên?

**Bài 2 – Viết chính sách đồng bộ.** Một màn hình quản trị cần tên khách mới ngay sau khi người dùng lưu hồ sơ. Một báo cáo tổng hợp có thể chậm tối đa vài phút. Hãy đề xuất cách đọc, cập nhật và một tín hiệu đo độ mới cho từng chức năng. Giải thích vì sao hai chức năng có thể dùng hai chiến lược khác nhau.

**Bài 3 – Kiểm tra bằng dữ liệu mẫu.** Dùng `sourceV1` và `buildOrderCards`, xác nhận O-101 có `totalVnd = 380000`, O-103 có `totalVnd = 200000`; tổng các đơn `paid` bằng **580000 VND**. Sau `renameCustomer`, xác nhận các card của C-01 đều hiện `"An Nguyễn"` ở phiên bản 2, trong khi `cardsV1` vẫn giữ tên cũ. Nếu thay dòng đơn của O-101, bản dẫn xuất nào phải tính lại?

**Bài 4 – Sự kiện đến sai thứ tự.** Cho projection C-01 đang ở phiên bản 3. Sự kiện phiên bản 5 đến trước phiên bản 4, sau đó phiên bản 4 đến hai lần. Thiết kế cách phát hiện thiếu phiên bản, xử lý retry và ngăn sự kiện cũ ghi đè projection mới.

**Bài 5 – Tính chi phí khuếch đại.** Một khách có 50.000 đơn được materialize thành card có `customerName`. Khi khách đổi tên, ước lượng số dòng phải cập nhật nếu sửa toàn bộ card. So sánh với thiết kế card chỉ giữ `customerId` và bổ sung tên qua cache theo khách lúc đọc. Nêu những phép đo cần có để chọn giữa hai cách.

**Bài 6 – Cân nhắc SoA và tính đúng.** Tạo cột `totalVnd` và `isPaid` từ card, so sánh tổng với phép duyệt object. Thử hoán đổi riêng hai phần tử của `totalVnd` để thấy nguy cơ mất căn chỉnh. Xác định ai được quyền ghi buffer, khi nào cần xây lại sau thay đổi nguồn và tại sao một phép tăng tốc SIMD không thể sửa lỗi quan hệ dữ liệu.

## Ghi nhớ

**Phi chuẩn hóa là một thỏa thuận có chủ đích: đổi chi phí đọc lấy chi phí lưu trữ, cập nhật và đảm bảo nhất quán.** Hãy xác định sự thật có thẩm quyền, những bản sao dẫn xuất và vòng đời của mỗi bản; mô tả rõ ai đọc, ai ghi, sự kiện nào làm dữ liệu cũ, bản đọc được phép chậm bao lâu và cách tái dựng khi có lỗi. Giữ phép biến đổi tách khỏi mô hình nguồn giúp kiểm thử và tái tạo read model. Khi cân nhắc cache, AoS/SoA, ECS, batch hay SIMD, hãy xác minh **ngữ nghĩa không đổi và các quan hệ vẫn đúng** trước khi coi kết quả đo hiệu năng là một cải tiến.
