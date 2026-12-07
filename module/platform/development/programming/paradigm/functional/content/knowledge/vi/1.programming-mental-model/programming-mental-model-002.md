# Vấn đề của trạng thái thay đổi và phụ thuộc khó quan sát

Trong lập trình hàm (Functional Programming), một điểm khởi đầu quan trọng là học cách nhìn chương trình như các phép biến đổi dữ liệu có thể suy luận được. Trở ngại lớn nhất của cách suy luận này thường không nằm ở cú pháp, mà ở **trạng thái bị thay đổi** (mutable state) và **những yếu tố chi phối kết quả nhưng không hiện ra trong lời gọi hàm** (hidden dependencies). Hai vấn đề này khiến việc đọc mã, kiểm thử và tìm nguyên nhân lỗi trở nên khó khăn ngay cả khi từng hàm đều rất ngắn.

Bài học thuộc chương **Mô hình tư duy** của module **FUNCTIONAL_PROGRAMMING**. Nội dung tập trung vào việc nhận diện vấn đề trước khi áp dụng các công cụ như pure function, dữ liệu bất biến, hàm bậc cao hay hợp thành hàm. Đây cũng là nền tảng để hiểu vì sao lập trình hàm quan tâm đến tác dụng phụ và ranh giới giữa tính toán với tương tác bên ngoài.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **trạng thái thay đổi**, **tác dụng phụ** và **phụ thuộc khó quan sát**; giải thích mối liên hệ giữa chúng.
2. Phân tích vì sao cùng một lời gọi hàm có thể cho kết quả khác nhau theo thời điểm, thứ tự thực thi hoặc tác nhân khác.
3. Nhận diện lỗi do dùng chung tham chiếu, phụ thuộc biến toàn cục, phụ thuộc thời gian, và cập nhật trạng thái xen kẽ trong xử lý bất đồng bộ.
4. Biến một thao tác khó suy luận thành phép tính nhận đầu vào tường minh, trả về kết quả hoặc trạng thái mới, rồi đặt I/O ở ranh giới phù hợp.
5. Đánh giá khi nào cách tiếp cận bất biến giúp ích và khi nào vẫn cần cơ chế quản lý trạng thái, giao dịch hoặc đồng bộ.

## 1. Vì sao đầu vào nhìn thấy chưa đủ để giải thích kết quả?

Hãy xét câu hỏi quen thuộc: “Hàm này trả về gì?”. Với một phép tính thuần túy, ta có thể trả lời bằng cách xem tham số và thân hàm. Nhưng ở một chương trình có trạng thái thay đổi, hành vi thực tế có thể phụ thuộc vào:

- Giá trị của các biến đã bị sửa trong những lần chạy trước.
- Một đối tượng được nhiều phần chương trình cùng tham chiếu.
- Cấu hình, biến môi trường, bộ nhớ đệm hoặc singleton có thể đổi.
- Thời điểm hiện tại, số ngẫu nhiên, dữ liệu từ API/cơ sở dữ liệu.
- Thứ tự các thao tác bất đồng bộ hoặc các yêu cầu chạy song song.

Ta có thể hình dung một phép tính thực tế là:

**Kết quả tại thời điểm t = f(đầu vào tường minh, trạng thái tại t, môi trường tại t).**

Nếu chữ ký hàm chỉ cho thấy “đầu vào tường minh”, người đọc thiếu các yếu tố còn lại để giải thích kết quả. Khi đó phải lần theo lịch sử chương trình: ai đã sửa gì, sửa lúc nào, thao tác nào chạy trước. Sự ràng buộc vào lịch sử và thứ tự gọi này thường được gọi là **phụ thuộc theo thời gian** (*temporal coupling*).

Ví dụ, hành động “tính tổng đơn hàng” tưởng như chỉ cần danh sách sản phẩm. Nếu hàm còn đọc thuế suất từ biến toàn cục và âm thầm thay đổi giá trong giỏ, tổng tiền không còn được giải thích chỉ bằng danh sách truyền vào.

## 2. Trạng thái thay đổi làm suy luận phụ thuộc vào lịch sử

**Trạng thái** là thông tin được duy trì qua nhiều bước thực thi: số lượng hàng tồn, giỏ hàng, phiên đăng nhập, bộ đếm, trạng thái giao diện. **Trạng thái thay đổi** nghĩa là giá trị đó có thể bị chỉnh sửa sau khi được tạo. Bản thân việc lưu trạng thái là cần thiết trong nhiều hệ thống; khó khăn phát sinh khi nơi tạo thay đổi và nơi đọc thay đổi không rõ ràng.

### 2.1. Ví dụ: áp dụng giảm giá trực tiếp lên dữ liệu đầu vào

Đoạn TypeScript sau có vẻ đơn giản:

~~~ts
type LineItem = {
  sku: string;
  unitPrice: number;
  quantity: number;
};

function discountInPlace(items: LineItem[], rate: number): void {
  for (const item of items) {
    item.unitPrice = item.unitPrice * (1 - rate);
  }
}

const cart: LineItem[] = [
  { sku: "BOOK", unitPrice: 100_000, quantity: 1 },
];

const cartOnAnotherScreen = cart;

discountInPlace(cart, 0.1);
console.log(cart[0].unitPrice);                // 90_000

discountInPlace(cart, 0.1);
console.log(cart[0].unitPrice);                // 81_000
console.log(cartOnAnotherScreen[0].unitPrice); // 81_000
~~~

Có ba vấn đề:

1. **Tham số bị thay đổi:** tên hàm gợi ý giảm giá, nhưng thao tác đồng thời thay đổi dữ liệu mà bên gọi sở hữu. Mọi phần mã dùng cùng đối tượng đều thấy giá mới.
2. **Thứ tự gọi quyết định kết quả:** thực hiện hai lần giảm 10% tạo ra giá 81.000, thay vì hai lần độc lập cùng tính trên giá gốc 100.000. Nếu thao tác bị gọi lặp do render lại hoặc retry, kết quả thay đổi.
3. **Bản sao tưởng tượng không phải bản sao dữ liệu:** phép gán cho biến cartOnAnotherScreen chỉ sao chép **tham chiếu** tới cùng mảng; phần tử bên trong không được nhân bản.

Trong JavaScript/TypeScript, việc khai báo một biến bằng const ngăn gán lại biến đó, **không làm đối tượng được tham chiếu trở thành bất biến**. Tương tự, sao chép mảng bằng toán tử trải chỉ tạo mảng mới ở mức ngoài; các đối tượng lồng bên trong vẫn có thể dùng chung tham chiếu.

### 2.2. Vì sao aliasing khó phát hiện?

**Aliasing** xảy ra khi nhiều tên hoặc đường dẫn trỏ tới cùng vùng dữ liệu có thể thay đổi. Lỗi thường xuất hiện xa vị trí sửa dữ liệu: một màn hình chỉ đọc giá sản phẩm nhưng giá đã bị sửa trong logic giảm giá ở màn hình khác.

~~~mermaid
flowchart LR
    A["cart"] --> C["Cùng mảng LineItem"]
    B["cartOnAnotherScreen"] --> C
    D["discountInPlace"] -->|sửa unitPrice| C
    C --> E["Hai nơi đọc cùng giá mới"]
~~~

Khi xem một câu lệnh đọc thuộc tính, bạn không thể kết luận giá trị chỉ từ đoạn mã đó: phải tìm **tất cả** nơi có thể ghi vào đối tượng dùng chung. Số nơi có thể ghi càng nhiều thì phạm vi phải khảo sát khi debug càng lớn.

### 2.3. Phân biệt thay đổi giá trị và tạo giá trị mới

Đoạn sau tính giá sau giảm mà không sửa giá gốc:

~~~ts
type ReadonlyItem = Readonly<{
  sku: string;
  unitPrice: number;
  quantity: number;
}>;

function discountedTotal(
  items: readonly ReadonlyItem[],
  rate: number,
): number {
  return items.reduce(
    (sum, item) => sum + item.unitPrice * item.quantity * (1 - rate),
    0,
  );
}

const original: readonly ReadonlyItem[] = [
  { sku: "BOOK", unitPrice: 100_000, quantity: 1 },
];

console.log(discountedTotal(original, 0.1)); // 90_000
console.log(discountedTotal(original, 0.1)); // 90_000
console.log(original[0].unitPrice);          // 100_000
~~~

Ở đây kết quả được **tính từ dữ liệu**, thay vì ghi kết quả đè lên dữ liệu. Dấu readonly trong TypeScript giúp trình biên dịch phát hiện một số phép ghi sai; nó **không tự đóng băng đối tượng lúc chạy**. Bất biến thực sự còn cần quy ước sở hữu dữ liệu, thiết kế API và đôi khi là các cấu trúc dữ liệu bất biến.

## 3. Phụ thuộc khó quan sát: hàm dùng những gì không khai báo?

Một **phụ thuộc** là mọi dữ kiện hoặc dịch vụ cần thiết để một thao tác thực hiện. Phụ thuộc có thể lành mạnh khi được thể hiện rõ bằng tham số hoặc một hợp đồng API. Nó trở nên khó quan sát khi nằm ngoài chữ ký hàm và người gọi không thấy nó ảnh hưởng thế nào đến kết quả.

### 3.1. Đọc biến toàn cục

~~~ts
let taxRate = 0.1;

function totalWithTax(subtotal: number): number {
  return subtotal * (1 + taxRate);
}

console.log(totalWithTax(100)); // 110
taxRate = 0.08;
console.log(totalWithTax(100)); // 108
~~~

Cùng một lời gọi totalWithTax(100) cho hai kết quả. Điều thay đổi là **taxRate** bên ngoài tham số. Để tái hiện một lỗi tính tiền, ta phải biết thuế suất đã có giá trị nào ở đúng thời điểm hàm chạy.

Nếu đưa thuế suất thành đầu vào:

~~~ts
function totalWithTax(subtotal: number, taxRate: number): number {
  return subtotal * (1 + taxRate);
}

totalWithTax(100, 0.1);  // 110
totalWithTax(100, 0.08); // 108
~~~

thì nguyên nhân khác biệt đã có mặt trong chính lời gọi. Việc sửa thuế suất ở nơi khác không thể âm thầm đổi kết quả của một lời gọi đã có đủ tham số.

*Thuế suất ở đây chỉ là số giả định phục vụ giải thích, không phải quy tắc thuế thực tế.*

### 3.2. Phụ thuộc vào đồng hồ, ngẫu nhiên, I/O và closure

Các dấu hiệu thường gặp bao gồm:

| Dấu hiệu trong hàm | Phụ thuộc khó thấy | Hệ quả khi suy luận |
| --- | --- | --- |
| Đọc biến toàn cục hoặc cấu hình mutable | Giá trị do nơi khác thay đổi | Cùng tham số có thể ra kết quả khác |
| Đọc thời gian hiện tại | Đồng hồ và múi giờ | Kết quả thay đổi theo thời điểm, khó tái hiện |
| Sinh số ngẫu nhiên | Trạng thái bộ sinh số/ngẫu nhiên hệ thống | Khó lặp đúng một trường hợp lỗi |
| Đọc cơ sở dữ liệu hoặc gọi API | Dữ liệu bên ngoài, lỗi mạng, độ trễ | Kết quả còn phụ thuộc môi trường và thứ tự I/O |
| Đọc biến bị giữ trong closure | Lịch sử các lời gọi trước | Hành vi bị chi phối bởi trạng thái riêng ẩn |

Ví dụ về closure có trạng thái ẩn:

~~~ts
function makeCounter() {
  let count = 0;

  return function next(): number {
    count += 1;
    return count;
  };
}

const next = makeCounter();
next(); // 1
next(); // 2, dù lời gọi vẫn không truyền tham số nào
~~~

Closure không có lỗi tự thân; nó là một tính năng ngôn ngữ hữu ích. Nhưng khi closure **ghi và đọc một biến tồn tại qua nhiều lần gọi**, lời gọi tiếp theo phụ thuộc lịch sử trước đó. Dữ liệu đã được “giấu” bên trong hàm, nên ta cần hiểu vòng đời của đối tượng hàm để kiểm tra nó.

### 3.3. Trạng thái thay đổi, phụ thuộc ẩn và tác dụng phụ không đồng nghĩa

Ba khái niệm liên quan nhưng cần tách biệt:

- **Mutable state:** một giá trị được lưu giữ có thể bị thay đổi theo thời gian.
- **Hidden dependency:** yếu tố mà kết quả/hành vi phụ thuộc vào nhưng người gọi không thấy rõ trong hợp đồng của hàm; có thể là giá trị mutable, thời gian hay dịch vụ bên ngoài.
- **Side effect (tác dụng phụ):** hành động có ảnh hưởng quan sát được ngoài giá trị trả về, chẳng hạn ghi tệp, gửi yêu cầu mạng, sửa đối tượng bên ngoài, cập nhật cơ sở dữ liệu hoặc ghi log.

Một hàm có thể **đọc** biến toàn cục mà không ghi gì: nó vẫn phụ thuộc vào trạng thái ngoài và có thể không thuần túy. Một hàm có thể **ghi log** nhưng luôn trả cùng kết quả: việc trả về lặp lại không xóa đi tác dụng phụ. Ngược lại, hàm thuần túy không sửa dữ liệu bên ngoài và cho kết quả như nhau với cùng đầu vào.

## 4. Tại sao hai vấn đề này làm chi phí phát triển tăng?

**Khó suy luận cục bộ.** Khi đọc riêng một hàm, ta không có đủ thông tin về trạng thái và nguồn dữ liệu thực tế. Người bảo trì phải dựng lại đồ thị phụ thuộc và trình tự thực thi; một lỗi trong hàm A có thể bắt nguồn từ hành động của B từ trước đó.

**Khó kiểm thử độc lập.** Bài test cần thiết lập rồi dọn dẹp biến toàn cục, cơ sở dữ liệu hoặc thời gian; các test có thể ảnh hưởng lẫn nhau. Một test chạy riêng thì đạt nhưng chạy cùng cả bộ lại thất bại vì trạng thái còn sót.

**Khó tái hiện và ghi nhận sự cố.** Biết “khách hàng nhập giỏ X” chưa đủ nếu giá phụ thuộc cả chính sách lúc chạy, dữ liệu tồn kho, thời gian, phiên bản cấu hình và những thao tác đã xảy ra.

**Caching dễ sai.** Nếu kết quả thật sự phụ thuộc vào tham số và thuế suất toàn cục, cache chỉ dùng tham số làm khóa sẽ trả kết quả cũ sau khi thuế suất đổi. Muốn cache đúng, phải biết và biểu diễn tất cả dữ kiện ảnh hưởng tới kết quả, hoặc có cơ chế vô hiệu hóa phù hợp.

**Bất đồng bộ có thể làm lỗi xuất hiện theo thứ tự chạy.** Xét ví dụ rút gọn:

~~~ts
let available = 1;

async function reserve(itemId: string): Promise<boolean> {
  if (available < 1) return false;
  await saveReservation(itemId); // I/O: nhường quyền chạy cho tác vụ khác
  available -= 1;
  return true;
}
~~~

Nếu hai lời gọi reserve bắt đầu gần nhau, cả hai có thể đều thấy available = 1 **trước** khi thao tác lưu bất đồng bộ hoàn tất. Khi đó cả hai đều thành công, rồi available thành -1. Đây là lỗi do các bước “kiểm tra rồi cập nhật” bị xen kẽ. Trong hệ thống thực tế, cần thao tác nguyên tử, transaction hoặc cơ chế đồng bộ phù hợp ở nơi lưu trạng thái. **Viết một hàm tính toán thuần túy không tự giải quyết được tranh chấp cập nhật dữ liệu dùng chung.**

## 5. Góc nhìn lập trình hàm: cho dữ liệu và tác động xuất hiện rõ ràng

Lập trình hàm khuyến khích chuyển phần tính toán thành các **pure function**: giá trị trả về do đầu vào quyết định, không tạo tác dụng phụ quan sát được. Khi cùng một biểu thức có thể thay bằng giá trị của nó mà không đổi hành vi chương trình, ta có tính **tham chiếu trong suốt** (*referential transparency*). Từ đó, hàm dễ kiểm thử, dễ ghép nối và dễ suy luận riêng.

Ta có thể thực hiện ba thay đổi:

1. **Biến phụ thuộc thành đầu vào tường minh:** truyền chính sách giá, múi giờ hoặc dữ liệu đã tải vào phép tính, thay vì để phép tính tự đi tìm chúng.
2. **Trả trạng thái mới thay vì sửa trạng thái nhận vào:** hàm biến đổi dữ liệu cho ra giá trị mới và giữ dữ liệu cũ để đối chiếu khi cần.
3. **Đưa I/O đến ranh giới:** một tầng điều phối thực hiện tải dữ liệu, gọi phép tính thuần túy, rồi lưu kết quả hoặc gửi thông báo.

### 5.1. Ví dụ hoàn chỉnh: tính báo giá từ dữ liệu và chính sách

Giả sử ứng dụng cần tính tổng đơn hàng theo một tỷ lệ giảm giá và một tỷ lệ thuế giả định. Ta định nghĩa hợp đồng của phép tính:

~~~ts
type Item = Readonly<{
  sku: string;
  unitPrice: number; // Đơn vị nhỏ nhất của tiền tệ trong ví dụ
  quantity: number;
}>;

type PricingPolicy = Readonly<{
  discountRate: number;
  taxRate: number;
}>;

type Quote = Readonly<{
  subtotal: number;
  discount: number;
  tax: number;
  total: number;
}>;

function quote(
  items: readonly Item[],
  policy: PricingPolicy,
): Quote {
  const subtotal = items.reduce(
    (sum, item) => sum + item.unitPrice * item.quantity,
    0,
  );
  const discount = Math.round(subtotal * policy.discountRate);
  const taxableAmount = subtotal - discount;
  const tax = Math.round(taxableAmount * policy.taxRate);

  return {
    subtotal,
    discount,
    tax,
    total: taxableAmount + tax,
  };
}

const items: readonly Item[] = [
  { sku: "BOOK", unitPrice: 100_000, quantity: 1 },
];
const policy: PricingPolicy = {
  discountRate: 0.1,
  taxRate: 0.08,
};

console.log(quote(items, policy));
// { subtotal: 100000, discount: 10000, tax: 7200, total: 97200 }
~~~

**Điều có thể kiểm tra trực tiếp:**

- Hàm quote không đọc đồng hồ, biến toàn cục hay dữ liệu mạng; cũng không sửa items và policy.
- Cùng items và policy luôn cho cùng bốn trường kết quả.
- Muốn biết vì sao tổng tiền là 97.200, ta chỉ cần dữ liệu hàng hóa, chính sách và quy tắc tính ngay trong hàm.
- Một lần áp dụng lại quote không giảm tiếp giá gốc: giảm giá là **phép tính trên đầu vào**, không phải thao tác “trừ dần vào giỏ”.

Nếu cần thay đổi số lượng, có thể tạo một phiên bản giỏ mới:

~~~ts
function changeQuantity(
  items: readonly Item[],
  sku: string,
  quantity: number,
): Item[] {
  return items.map(item =>
    item.sku === sku ? { ...item, quantity } : item
  );
}

const updated = changeQuantity(items, "BOOK", 2);
console.log(items[0].quantity);   // 1
console.log(updated[0].quantity); // 2
~~~

Hàm tạo mảng mới, chỉ tạo đối tượng mới cho phần tử được đổi và có thể dùng lại tham chiếu tới các phần tử khác. Đây là ví dụ đơn giản của **chia sẻ cấu trúc**; bất biến không có nghĩa là luôn sao chép toàn bộ cây dữ liệu. Tuy vậy, nếu các phần tử còn chứa đối tượng lồng nhau có thể sửa, cần thiết kế quy tắc bất biến cho các cấp đó.

### 5.2. Giữ tác dụng phụ ở phần điều phối

Đặt I/O quanh hàm quote:

~~~ts
type SavedPolicy = PricingPolicy & Readonly<{ version: string }>;

type CheckoutDeps = Readonly<{
  loadItems: (orderId: string) => Promise<readonly Item[]>;
  loadPolicy: () => Promise<SavedPolicy>;
  saveInvoice: (record: {
    orderId: string;
    policyVersion: string;
    total: number;
  }) => Promise<void>;
}>;

async function createInvoice(
  orderId: string,
  deps: CheckoutDeps,
): Promise<Quote> {
  const items = await deps.loadItems(orderId);
  const policy = await deps.loadPolicy();
  const result = quote(items, policy);

  await deps.saveInvoice({
    orderId,
    policyVersion: policy.version,
    total: result.total,
  });

  return result;
}
~~~

Ở đây createInvoice **không thuần túy**: nó gọi I/O và kết quả có thể bị ảnh hưởng bởi dữ liệu ngoài. Tuy nhiên, các phụ thuộc I/O được khai báo trong deps, còn phần tính toán quote có thể kiểm tra độc lập bằng dữ liệu thường. Mô hình này hay được gọi là **functional core, imperative shell**: lõi tính toán thuần túy, lớp biên điều phối tác dụng phụ.

Truyền deps vào giúp kiểm thử bằng các hàm giả lập, **không biến một phép gọi I/O thành hàm thuần túy**. Để bảo đảm hóa đơn dùng dữ liệu và chính sách nhất quán, hệ thống thực tế vẫn cần quy định về snapshot, phiên bản chính sách, xác thực đầu vào, làm tròn tiền, giao dịch khi lưu và cách xử lý lỗi mạng. Ví dụ trên chỉ minh họa cách tổ chức phụ thuộc; không phải đặc tả tính thuế hay quy trình thanh toán hoàn chỉnh.

## 6. Đặt câu hỏi đúng khi đọc mã có trạng thái

Khi gặp một hàm khó hiểu, hãy rà theo bảng sau:

| Câu hỏi | Nếu câu trả lời là “có” | Hướng cải thiện |
| --- | --- | --- |
| Hàm có sửa tham số hoặc đối tượng dùng chung? | Kết quả phụ thuộc các lần gọi trước và nơi giữ tham chiếu | Tạo giá trị mới; giới hạn quyền ghi |
| Hàm có đọc giá trị mà chữ ký không cho biết? | Lời gọi không chứa đủ dữ kiện để tái hiện | Truyền đầu vào hoặc khai báo phụ thuộc |
| Hàm có lấy thời gian, random, cấu hình động, DB? | Kết quả phụ thuộc môi trường/thời điểm | Đọc ở ranh giới và truyền giá trị đã lấy vào phần tính |
| Hàm có vừa đọc vừa cập nhật trạng thái qua await? | Hai tác vụ có thể xen kẽ và phá vỡ bất biến hệ thống | Dùng cập nhật nguyên tử/transaction/đồng bộ phù hợp |
| Hàm có gửi dữ liệu ra ngoài hoặc phát sinh log? | Hành vi vượt ra ngoài giá trị trả về | Thể hiện rõ tác dụng phụ, kiểm thử bằng mock/stub khi phù hợp |

Một mẹo thực hành: với mỗi biểu thức **y = f(x)**, thử tự hỏi “nếu tôi gọi lại f với đúng x, trong cùng một chương trình, liệu y luôn giống nhau và liệu có thứ gì khác bị thay đổi không?”. Nếu không thể chắc chắn, hãy xác định **dữ kiện ẩn** hoặc **tác dụng phụ** đã làm mất khả năng suy luận đó.

### Khi nào không nên cấm mọi thay đổi?

Lập trình thực tế luôn có trạng thái: tồn kho phải giảm, dữ liệu phải lưu, giao diện phải phản hồi, sự kiện phải ghi nhận. Điểm cốt lõi không phải xóa mọi thay đổi, mà là **làm nơi thay đổi đủ rõ, đủ hẹp và có thể kiểm soát**. Một biến cục bộ thay đổi bên trong hàm nhưng không thể quan sát từ bên ngoài đôi khi là cách triển khai dễ hiểu và hiệu quả. Với mảng rất lớn hoặc luồng dữ liệu hiệu năng cao, tạo bản sao thường xuyên cũng có chi phí về thời gian và bộ nhớ.

Hãy đánh giá theo ranh giới sở hữu dữ liệu: ai được ghi, ai được đọc, khi nào cần trạng thái cũ, và hệ thống bảo đảm điều gì khi có nhiều tác vụ? Dữ liệu bất biến giúp loại bỏ một nhóm lỗi do sửa chung; nó không tự thay thế quy tắc nghiệp vụ, kiểm soát cạnh tranh hoặc cơ chế giao dịch.

## 7. Bài tập tự kiểm tra

**Bài 1 — Dự đoán và giải thích.** Với hàm discountInPlace ở mục 2, vì sao gọi hai lần với mức 10% không cho kết quả 90.000 ở lần thứ hai? Nếu một màn hình khác cũng dùng mảng cart, nó thấy giá nào và vì sao?

**Bài 2 — Tìm phụ thuộc ẩn.** Cho hàm:

~~~ts
let currencyRate = 25_000;
function toVnd(usd: number) {
  return usd * currencyRate;
}
~~~

Hãy chỉ ra đầu vào tường minh, đầu vào ẩn và viết lại hàm để một phép tính tỷ giá có thể tái hiện độc lập:

~~~ts
function toVnd(usd: number, rate: number) {
  return usd * rate;
}
~~~

**Bài 3 — Xác định ranh giới.** Một quy trình đặt hàng cần tải giỏ hàng, tính tiền, kiểm tra tồn kho, ghi hóa đơn và gửi email. Hãy chỉ ra thao tác nào có thể là phép tính thuần túy và thao tác nào bắt buộc tạo/đọc tác dụng bên ngoài. Giải thích vì sao việc tính tổng tiền thuần túy không ngăn được hai yêu cầu cùng đặt món hàng cuối cùng.

**Bài 4 — Tìm lỗi có thể tái hiện.** Một test hàm totalWithTax khi chạy riêng thì đạt, nhưng thất bại khi chạy sau test thay đổi taxRate. Hãy mô tả nguyên nhân và hai cách khắc phục: truyền chính sách vào hàm tính, hoặc cô lập và khôi phục trạng thái dùng chung trong test còn phụ thuộc vào nó.

## Ghi nhớ

- **Mutable state** khiến giá trị hiện tại có thể phụ thuộc các thao tác xảy ra trước đó; khi nhiều nơi cùng giữ tham chiếu, ảnh hưởng của phép ghi càng khó theo dõi.
- **Hidden dependencies** khiến chữ ký hàm không phản ánh hết yếu tố quyết định kết quả; cùng tham số không nhất thiết tạo cùng kết quả.
- **Pure function** giúp chuyển phép tính về mối quan hệ rõ ràng giữa đầu vào và đầu ra. Dữ liệu bất biến giữ các giá trị cũ ổn định để dễ so sánh, kiểm thử và hợp thành.
- **Side effect** vẫn cần thiết để chương trình tương tác với thế giới bên ngoài. Đặt nó ở ranh giới rõ ràng sẽ giúp kiểm soát và kiểm thử tốt hơn; đồng thời vẫn cần giao dịch và đồng bộ khi cập nhật trạng thái dùng chung.

Nắm chắc hai vấn đề nền tảng này sẽ giúp bạn hiểu vì sao lập trình hàm ưu tiên tính thuần túy, bất biến và hợp thành: chúng giảm số yếu tố vô hình phải giữ trong đầu khi suy luận về một đoạn chương trình.
