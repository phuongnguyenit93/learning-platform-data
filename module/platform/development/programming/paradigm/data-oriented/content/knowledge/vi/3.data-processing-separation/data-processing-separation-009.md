# Thiết kế mô-đun quanh phép biến đổi và hợp đồng dữ liệu

Trong **DATA_ORIENTED_PROGRAMMING**, một mô-đun nên làm rõ **dữ liệu đi vào**, **phép biến đổi được thực hiện** và **dữ liệu đi ra**. Cách tổ chức này giúp người đọc nhìn thấy quy tắc nghiệp vụ mà không phải lần theo những phương thức vừa thay đổi đối tượng, vừa truy vấn cơ sở dữ liệu, vừa gửi thông báo. Nó phù hợp với mục tiêu của lập trình lấy dữ liệu làm trung tâm: biểu diễn hợp đồng rõ ràng, giảm trạng thái biến đổi và tách xử lý khỏi mô hình dữ liệu. Khi khối lượng xử lý tăng, ranh giới rõ ràng còn tạo điều kiện để cân nhắc xử lý theo lô, bố trí bộ nhớ và tính cục bộ dữ liệu dựa trên đo đạc thực tế.

Bài này thuộc chương **Tách dữ liệu và xử lý**. Trọng tâm là thiết kế ranh giới mô-đun theo *phép biến đổi và hợp đồng dữ liệu*; không phải quy tắc bắt buộc rằng mỗi hàm phải nằm trong một tệp hay mọi phần mềm đều phải thuần hàm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện một mô-đun đang trộn dữ liệu nghiệp vụ, quy tắc tính toán và tác dụng phụ (I/O, lưu trữ, thời gian, ghi log).
- Mô tả một phép biến đổi bằng đầu vào, đầu ra, bất biến, điều kiện lỗi và chính sách số học cụ thể.
- Tách phần kiểm tra ở biên, phần biến đổi dữ liệu và phần điều phối tác dụng phụ; tổ chức mô-đun theo trách nhiệm thực tế.
- Kiểm thử phép biến đổi độc lập với mạng, cơ sở dữ liệu và đồng hồ hệ thống; đánh giá khi nào cần thêm xử lý theo lô hoặc tối ưu bộ nhớ.

## 2. Từ đối tượng có hành vi ẩn sang luồng dữ liệu nhìn thấy được

Giả sử một hệ thống bán hàng có đối tượng `Order` với phương thức `calculateAndSave()`. Phương thức này tự đọc bảng giá hiện tại, cộng tiền, sửa `order.total`, ghi xuống cơ sở dữ liệu và phát sự kiện. Để hiểu kết quả tính tiền, người đọc phải biết trạng thái nội bộ của `Order`, thời điểm bảng giá được đọc, hành vi của kho lưu trữ và cách xử lý lỗi giữa chừng.

Có thể thay cách phân chia đó bằng ba trách nhiệm:

1. **Thu nhận và chuẩn hóa dữ liệu:** nhận yêu cầu chưa tin cậy, kiểm tra cấu trúc và lấy một bản chụp bảng giá cụ thể.
2. **Biến đổi:** nhận đơn hàng hợp lệ cùng bản chụp bảng giá, tính ra bản nháp hóa đơn; không tự sửa đơn đầu vào hay truy cập hệ thống ngoài.
3. **Điều phối và ghi kết quả:** quyết định gọi phép biến đổi khi nào, lưu bản nháp đã tính, chuyển lỗi sang phản hồi API hoặc thực hiện các tác dụng phụ khác.

```mermaid
flowchart LR
    A["HTTP / CSV / sự kiện<br/>dữ liệu chưa tin cậy"] --> B["Adapter: kiểm tra và chuẩn hóa"]
    B --> C["OrderInput"]
    D["Kho bảng giá"] --> E["Adapter: lấy CatalogSnapshot"]
    C --> F["priceOrder(order, catalog)<br/>phép biến đổi thuần"]
    E --> F
    F --> G{"Result"}
    G -->|Thành công| H["Điều phối: lưu hóa đơn"]
    G -->|Lỗi nghiệp vụ| I["Điều phối: trả lỗi"]
```

Mũi tên diễn tả **dòng phụ thuộc dữ liệu**, không yêu cầu mỗi ô là một tiến trình hay một dịch vụ riêng. Phép tính ở giữa chỉ phụ thuộc vào những giá trị đã được truyền vào; I/O được đặt ở các biên có thể quan sát và kiểm soát.

### Khi nào được gọi là phép biến đổi thuần?

Với cùng một đầu vào và cùng các quy tắc, hàm thuần trả cùng kết quả, không làm thay đổi dữ liệu bên ngoài phạm vi hàm. Một hàm đọc thời gian hiện tại, dùng biến toàn cục có thể thay đổi hoặc tự gọi API để lấy tỷ giá **không** còn là phép biến đổi thuần. Muốn kiểm thử tái lập, hãy truyền thời điểm, tỷ giá hay bảng giá như các **giá trị đầu vào**. Không nhất thiết biến toàn bộ ứng dụng thành các hàm thuần: thao tác lưu trữ, gửi thông báo và nhận yêu cầu vẫn cần thiết, nhưng nên có ranh giới rõ.

## 3. Hợp đồng dữ liệu phải nói rõ điều gì?

Kiểu dữ liệu là phần đầu tiên của hợp đồng, nhưng **kiểu tĩnh không thay thế kiểm tra lúc chạy**. Ví dụ `quantity: number` chưa đảm bảo số nguyên dương; `totalVnd: number` chưa khẳng định đơn vị là đồng Việt Nam hay cho biết cách xử lý tràn số.

| Thành phần hợp đồng | Câu hỏi cần trả lời | Ví dụ trong hệ thống hóa đơn |
| --- | --- | --- |
| Cấu trúc và ý nghĩa | Có những trường nào, mỗi trường đại diện cho gì? | `sku`, `quantity`, `unitPriceVnd`, `catalogVersion` |
| Tiền điều kiện | Đầu vào phải hợp lệ thế nào trước khi xử lý? | Mã khách hàng và đơn hàng hợp lệ; mỗi số lượng là số nguyên dương |
| Bất biến và hậu điều kiện | Kết quả luôn phải thỏa điều gì? | `totalVnd` bằng tổng `amountVnd` của từng dòng; thứ tự dòng được giữ nguyên |
| Đơn vị và độ chính xác | Cộng, nhân, làm tròn theo chính sách nào? | Tiền tính bằng **VND nguyên**, không dùng số thực dấu phẩy động cho số tiền thập phân |
| Lỗi dự kiến | Khi thiếu dữ liệu hoặc vượt miền tính toán thì sao? | Trả lỗi có mã xác định cho SKU không tồn tại, số lượng sai hoặc tổng quá lớn |
| Phiên bản và nguồn dữ liệu | Kết quả được tạo từ dữ liệu nào? | Ghi nhận `catalogVersion` để có thể giải thích số tiền |
| Quyền sở hữu dữ liệu | Ai được phép thay đổi giá trị, trong khoảng thời gian nào? | Bảng giá là bản chụp cố định cho một lần tính; phép biến đổi không sửa nó |

Hợp đồng có nhiều tầng. Tại biên HTTP/CSV cần kiểm tra dữ liệu nhận được dưới dạng `unknown` bằng bộ kiểm tra lúc chạy; sau đó ánh xạ thành kiểu miền nghiệp vụ. Bên trong mô-đun, kiểu dữ liệu thể hiện hình dạng, còn các kiểm tra miền nghiệp vụ xử lý những ràng buộc như số nguyên dương và tính an toàn của phép nhân. Tại biên lưu trữ, các ràng buộc cơ sở dữ liệu và chính sách giao dịch bảo vệ tính nhất quán lâu dài.

**Lỗi cũng là dữ liệu.** Với lỗi dự kiến của nghiệp vụ, kiểu kết quả phân biệt `ok` và `error` giúp hàm gọi phải xem xét cả hai nhánh. Ngoại lệ vẫn thích hợp cho lỗi ngoài dự kiến hoặc lỗi hạ tầng ở lớp điều phối; không nên giấu lỗi SKU không tồn tại bằng cách ngầm lấy giá bằng `0`.

## 4. Ví dụ TypeScript: mô-đun tính hóa đơn

Ta thiết kế phép biến đổi `priceOrder`: nhận đơn hàng đã được kiểm tra cơ bản và một bản chụp bảng giá, trả một bản nháp hóa đơn hoặc lỗi nghiệp vụ. Ở đây, một sản phẩm có thể có giá `0` (ví dụ hàng tặng), SKU lặp lại được giữ thành các dòng riêng và thứ tự dòng đầu vào được bảo toàn. Hai trường `orderId` và `customerId` phải được adapter xác thực trước khi gọi hàm.

### 4.1. Định nghĩa hợp đồng trước khi viết thuật toán

```ts
type OrderItem = Readonly<{
  sku: string;
  quantity: number;
}>;

type OrderInput = Readonly<{
  orderId: string;
  customerId: string;
  items: readonly OrderItem[];
}>;

type CatalogSnapshot = Readonly<{
  version: string;
  prices: ReadonlyMap<string, number>; // đơn giá VND nguyên
}>;

type InvoiceLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  amountVnd: number;
}>;

type InvoiceDraft = Readonly<{
  orderId: string;
  customerId: string;
  catalogVersion: string;
  lines: readonly InvoiceLine[];
  totalVnd: number;
}>;

type PricingError = Readonly<{
  code:
    | "EMPTY_ITEMS"
    | "INVALID_QUANTITY"
    | "UNKNOWN_SKU"
    | "INVALID_PRICE"
    | "AMOUNT_OVERFLOW";
  sku?: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: PricingError }>;
```

`readonly` và `ReadonlyMap` mô tả ý định **không biến đổi qua giao diện** ở mức TypeScript. Chúng không tự đóng băng mọi đối tượng lúc chạy. Adapter phải tạo bản chụp bảng giá độc lập, bảo đảm không có tác nhân khác sửa bản chụp trong lúc tính toán (chẳng hạn bằng cách không chia sẻ tham chiếu `Map` có thể ghi).

### 4.2. Cài đặt một phép biến đổi có thể kiểm thử độc lập

```ts
function priceOrder(
  order: OrderInput,
  catalog: CatalogSnapshot
): Result<InvoiceDraft> {
  if (order.items.length === 0) {
    return { ok: false, error: { code: "EMPTY_ITEMS" } };
  }

  const lines: InvoiceLine[] = [];
  let totalVnd = 0;

  for (const item of order.items) {
    if (!Number.isSafeInteger(item.quantity) || item.quantity <= 0) {
      return {
        ok: false,
        error: { code: "INVALID_QUANTITY", sku: item.sku },
      };
    }

    const unitPriceVnd = catalog.prices.get(item.sku);
    if (unitPriceVnd === undefined) {
      return {
        ok: false,
        error: { code: "UNKNOWN_SKU", sku: item.sku },
      };
    }
    if (!Number.isSafeInteger(unitPriceVnd) || unitPriceVnd < 0) {
      return {
        ok: false,
        error: { code: "INVALID_PRICE", sku: item.sku },
      };
    }

    const amountVnd = item.quantity * unitPriceVnd;
    if (
      !Number.isSafeInteger(amountVnd) ||
      !Number.isSafeInteger(totalVnd + amountVnd)
    ) {
      return {
        ok: false,
        error: { code: "AMOUNT_OVERFLOW", sku: item.sku },
      };
    }

    lines.push({
      sku: item.sku,
      quantity: item.quantity,
      unitPriceVnd,
      amountVnd,
    });
    totalVnd += amountVnd;
  }

  return {
    ok: true,
    value: {
      orderId: order.orderId,
      customerId: order.customerId,
      catalogVersion: catalog.version,
      lines,
      totalVnd,
    },
  };
}
```

Hàm dùng `lines` và `totalVnd` như **biến cục bộ** để xây dựng kết quả. Đây là trạng thái biến đổi có phạm vi hẹp, không thoát ra ngoài và không tạo ra tác dụng phụ. Đòi hỏi tuyệt đối không có phép gán nào thường chỉ làm mã khó đọc hơn; mục tiêu là tránh trạng thái chia sẻ khó theo dõi.

Ví dụ sử dụng:

```ts
const catalog: CatalogSnapshot = {
  version: "price-list-v3",
  prices: new Map([
    ["A", 15_000],
    ["B", 40_000],
  ]),
};

const result = priceOrder(
  {
    orderId: "O-17",
    customerId: "C-5",
    items: [
      { sku: "A", quantity: 2 },
      { sku: "B", quantity: 1 },
    ],
  },
  catalog
);

if (result.ok) {
  console.log(result.value.totalVnd); // 70000
  console.log(result.value.catalogVersion); // "price-list-v3"
}
```

Mỗi dòng ghi rõ đơn giá và thành tiền, nên đầu ra có thể được kiểm toán ngay cả khi bảng giá đang vận hành thay đổi sau đó. Hàm xử lý số tiền trong phạm vi `Number.isSafeInteger`; nếu hệ thống cần xử lý số tiền lớn hơn giới hạn số nguyên an toàn của JavaScript, phải thay kiểu và quy tắc số học một cách nhất quán (ví dụ `bigint` ở tầng tính toán và quy ước tuần tự hóa ở biên). Nếu thêm thuế, giảm giá hay đổi tiền tệ, hợp đồng phải nêu thứ tự áp dụng và quy tắc làm tròn **trước khi** viết phép biến đổi.

### 4.3. Đặt I/O tại lớp điều phối

Ví dụ mã giả TypeScript dưới đây mô tả nơi nối các thành phần; `parseOrderRequest`, `catalogRepository`, `invoiceRepository` và các hàm tạo phản hồi là các cổng/adapter của ứng dụng, không thuộc `priceOrder`:

```ts
async function submitOrder(rawBody: unknown, deps: Dependencies) {
  const parsed = parseOrderRequest(rawBody); // kiểm tra dữ liệu ngoài
  if (!parsed.ok) return badRequest(parsed.error);

  const snapshot = await deps.catalogRepository.loadSnapshot(); // I/O
  const priced = priceOrder(parsed.value, snapshot); // biến đổi dữ liệu
  if (!priced.ok) return pricingFailure(priced.error);

  await deps.invoiceRepository.save(priced.value); // I/O
  return created(priced.value);
}
```

Phần điều phối cần xử lý riêng lỗi hạ tầng (không tải được bảng giá, không ghi được hóa đơn), yêu cầu xác thực/phân quyền và tính nguyên tử hoặc idempotency khi lưu. Nếu tồn kho, giá và đơn hàng phải nhất quán trong một giao dịch, chỉ truyền một snapshot vào hàm tính là **chưa đủ**: phải có giao thức kiểm tra phiên bản, khóa hoặc giao dịch thích hợp ở tầng lưu trữ. Mô-đun biến đổi chịu trách nhiệm tính đúng **trên snapshot đã nhận**, không tự bảo đảm snapshot đó còn hợp lệ khi ghi.

## 5. Phân chia mô-đun theo trách nhiệm và sự thay đổi

Không có quy tắc phải tách mỗi hàm thành một mô-đun. Hãy gom những phép biến đổi chia sẻ cùng khái niệm, hợp đồng và lý do thay đổi; tách các cổng tương tác với hạ tầng để việc sửa API, cơ sở dữ liệu hay thuật toán tính không kéo theo nhau.

| Thành phần | Phụ trách | Không nên gánh thêm |
| --- | --- | --- |
| `order-contracts` | Kiểu miền, ý nghĩa trường, bất biến và mã lỗi | Gọi HTTP, đọc cơ sở dữ liệu |
| `order-pricing` | `priceOrder` và các phép biến đổi liên quan đến định giá | Cấu hình kết nối, gửi email, ghi hóa đơn |
| `order-input-adapter` | Giải mã, kiểm tra dữ liệu không tin cậy, chuyển về `OrderInput` | Quy tắc tính thành tiền |
| `catalog-repository` | Tạo snapshot bảng giá có phiên bản, quản lý vòng đời dữ liệu | Sửa tổng tiền trên hóa đơn |
| `submit-order` | Thứ tự bước, giao dịch, lỗi hạ tầng, phản hồi | Nhân số lượng với đơn giá ngay trong controller |

Hai mô-đun giao tiếp bằng dữ liệu và kết quả có nghĩa rõ ràng. Ví dụ `order-pricing` có thể được gọi từ HTTP, job xử lý theo lô hoặc công cụ kiểm toán mà không cần chạy máy chủ web. Phía lưu trữ có thể thay đổi từ SQL sang một hệ thống khác mà không buộc thuật toán tính tiền phải hiểu cách truy vấn bảng.

Để chọn ranh giới phù hợp, hãy hỏi:

1. **Đầu vào và đầu ra có mô tả được độc lập không?** Nếu phải đọc hàng loạt biến toàn cục mới biết hàm cần gì, hợp đồng còn thiếu.
2. **Điều gì khiến thành phần phải sửa?** Thay chính sách giá nên tập trung ở định giá; đổi schema HTTP nên chủ yếu tác động adapter.
3. **Ai chịu trách nhiệm với lỗi?** Lỗi dự kiến thuộc hợp đồng biến đổi; lỗi mạng hoặc giao dịch thuộc lớp tương tác tương ứng.
4. **Có thật sự cần lớp trừu tượng mới không?** Một pipeline nhỏ có thể chỉ cần vài hàm cùng tệp. Thêm interface, factory và nhiều lớp chuyển tiếp khi chưa có nhu cầu chỉ tăng chi phí đọc mã.

## 6. Thiết kế kiểm thử từ hợp đồng

Các trường hợp kiểm thử nên xuất phát từ bất biến và ranh giới dữ liệu, không chỉ từ từng nhánh `if` trong cài đặt.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| `A × 2` với giá `15.000 VND`, `B × 1` với giá `40.000 VND` | `ok`, hai dòng đúng thứ tự, `totalVnd = 70.000`, đúng phiên bản bảng giá |
| Không có dòng hàng | `EMPTY_ITEMS` |
| Số lượng bằng `0`, số âm, số lẻ hoặc vượt số nguyên an toàn | `INVALID_QUANTITY` |
| SKU không có trong snapshot | `UNKNOWN_SKU`, không lặng lẽ dùng giá `0` |
| Giá âm, số lẻ, `NaN` hoặc vượt số nguyên an toàn | `INVALID_PRICE` |
| Tích `quantity × unitPriceVnd` hoặc tổng tích lũy không còn là số nguyên an toàn | `AMOUNT_OVERFLOW` |
| Gọi hai lần với cùng đơn hàng và cùng snapshot không bị sửa | Kết quả tương đương; không thay đổi đầu vào |

Ngoài các ví dụ trên, có thể kiểm thử theo tính chất: nếu thành công, `totalVnd === sum(lines.map(line => line.amountVnd))`, tổng không âm, mỗi `amountVnd === quantity * unitPriceVnd`, số dòng không đổi và thứ tự SKU được giữ. Vì `priceOrder` không đọc I/O, các kiểm thử này chạy trực tiếp với dữ liệu nhỏ do bài kiểm thử tạo ra. Kiểm thử tích hợp riêng sẽ kiểm tra adapter, bản chụp bảng giá và giao dịch lưu trữ.

## 7. Liên hệ với xử lý theo lô, bố trí bộ nhớ và hiệu năng

Phân chia theo dữ liệu và phép biến đổi mở ra cơ hội tối ưu **khi có số đo**. Nếu cần định giá một triệu dòng hàng, ta có thể gom chúng thành một lô, hạn chế truy vấn bảng giá cho từng dòng và đo chi phí cấp phát, duyệt bộ nhớ hoặc truy cập cache. Dữ liệu dạng *array of structures* (mảng các bản ghi) dễ biểu đạt từng dòng hóa đơn; nếu một thuật toán chủ yếu quét cột `quantity` và `unitPriceVnd`, dạng *structure of arrays* (mỗi trường là một mảng liên tiếp) đôi khi cải thiện tính cục bộ và khả năng vector hóa/SIMD.

Tuy nhiên, **hợp đồng nghiệp vụ không đồng nghĩa với cách bố trí vật lý của dữ liệu**. Có thể giữ API `OrderInput → InvoiceDraft`, rồi chọn bộ đệm cột cho một bước tính toán nội bộ khi phép đo cho thấy có lợi. Việc áp dụng ECS, SIMD hay cấu trúc cột không tự làm cho mô-đun đúng hơn; các thay đổi đó có thể tăng chi phí chuyển đổi dữ liệu và độ phức tạp, nhất là với số lượng bản ghi nhỏ. Trước hết cần chứng minh tính đúng, sau đó đo tải thực tế, độ trễ và bộ nhớ để quyết định.

## 8. Các sai lầm thường gặp

- **Chỉ thêm kiểu mà không ghi bất biến:** `number` không biểu đạt được số lượng nguyên dương, tiền tệ hoặc giới hạn số học. Nêu hợp đồng bằng lời, kiểm tra ở biên và trong phép biến đổi khi phù hợp.
- **Che giấu I/O trong hàm có tên `calculate`:** kết quả thay đổi theo thời gian hoặc hệ thống ngoài mà chữ ký hàm không thể hiện. Chuyển dữ liệu cần dùng thành tham số đầu vào.
- **Dùng một đối tượng chia sẻ rồi sửa qua nhiều bước:** khó biết bước nào làm thay đổi giá trị. Ưu tiên tạo đầu ra mới; giới hạn biến đổi cục bộ, sử dụng cấu trúc có quyền sở hữu rõ.
- **Nhầm `readonly` với bất biến lúc chạy:** bản chụp dùng chung vẫn có thể bị nơi khác sửa. Xác định quyền sở hữu và cách tạo snapshot tại adapter.
- **Chỉ quan tâm tính toán, bỏ qua nhất quán khi lưu:** kết quả đúng trên snapshot cũ vẫn có thể xung đột với tồn kho hoặc giá hiện hành. Thiết kế kiểm tra phiên bản/giao dịch ở lớp điều phối và lưu trữ.
- **Tách quá nhiều mô-đun hoặc tối ưu quá sớm:** hàng chục lớp mỏng và cấu trúc dữ liệu đặc biệt có thể khó hiểu hơn một pipeline ngắn. Chọn ranh giới theo trách nhiệm, rồi đo trước khi tối ưu.

## 9. Bài tập vận dụng

Một dịch vụ tính phí giao hàng nhận địa chỉ, khối lượng gói hàng và bảng mức phí theo vùng. Hãy phác thảo hợp đồng `calculateShippingFee(request, rateSnapshot)` với các trường sau: đơn vị khối lượng, cách xác định vùng, phiên bản bảng phí, quy tắc làm tròn, lỗi địa chỉ/vùng không hợp lệ và kết quả tính phí. Tiếp đó, phân biệt bước nào chỉ biến đổi dữ liệu, bước nào phải gọi dịch vụ định tuyến hoặc lưu đơn. Nếu hệ thống xử lý 100.000 gói mỗi đợt, hãy nêu **một phép đo** cần thực hiện trước khi đổi sang xử lý theo lô hoặc bố trí cột.

**Điểm cần nhớ:** một mô-đun dễ hiểu cho biết nó nhận gì, bảo đảm điều gì và trả gì. Khi phép biến đổi đứng riêng khỏi I/O, ta kiểm tra được quy tắc bằng dữ liệu cụ thể, tái sử dụng nó trong nhiều luồng và chủ động quyết định nơi cần tối ưu hiệu năng.
