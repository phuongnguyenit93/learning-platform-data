# Ngôn ngữ hàm thuần túy và ngôn ngữ hỗ trợ nhiều phong cách

Khi học **Functional Programming (FP)**, một câu hỏi dễ gây nhầm lẫn là: nếu JavaScript, Python, Scala hay Kotlin đều viết được hàm thuần, vậy điều gì khiến Haskell thường được gọi là *ngôn ngữ hàm thuần túy*? Câu trả lời nằm ở **những gì ngôn ngữ bảo đảm** và **những gì lập trình viên tự lựa chọn**. Đây là một khác biệt ở cấp mô hình ngôn ngữ, ảnh hưởng trực tiếp đến cách thiết kế chương trình, suy luận về tác dụng phụ và chọn công cụ cho dự án.

Sau bài này, người học có thể:

- Phân biệt **hàm thuần (pure function)**, **phong cách lập trình hàm** và **ngôn ngữ hàm thuần túy**.
- Giải thích cách Haskell/Elm kiểm soát tác dụng phụ và cách ngôn ngữ đa phong cách áp dụng cùng nguyên tắc bằng cấu trúc chương trình.
- Nhìn ra vai trò của dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, đánh giá lười (*lazy evaluation*) và các phép trừu tượng như Functor/Monad.
- Đánh giá khi nào nên chọn ngôn ngữ thiên về tính thuần, khi nào nên áp dụng FP trong một ngôn ngữ đang dùng.

## 1. Phân biệt mức hàm, mức phong cách và mức ngôn ngữ

**Hàm thuần** là một phép tính mà kết quả chỉ phụ thuộc vào các đối số được truyền vào và khi thực hiện không gây tác dụng phụ có thể quan sát từ bên ngoài. Ta có thể thay lời gọi hàm bằng kết quả của nó mà không làm đổi ý nghĩa chương trình trong cùng ngữ cảnh. Tính chất này gọi là **tính thay thế tương đương (referential transparency)**.

Ví dụ, xét hai cách tính tổng tiền sau phí vận chuyển bằng TypeScript:

~~~typescript
let shippingFeeCents = 20_000;

function totalA(subtotalCents: number): number {
  return subtotalCents + shippingFeeCents;
}

function totalB(subtotalCents: number, feeCents: number): number {
  return subtotalCents + feeCents;
}
~~~

- **totalA** phụ thuộc một biến có thể thay đổi nằm ngoài tham số. Với cùng đầu vào, một lần gọi sau có thể cho kết quả khác; vì vậy nó không thuần.
- **totalB** nhận mọi dữ liệu cần thiết qua tham số. Không có thao tác bên ngoài, kết quả có thể suy ra chỉ từ đầu vào; đây là hàm thuần.

Một hàm có thể tạo biến cục bộ, dùng bộ nhớ tạm và thực hiện nhiều bước tính toán mà vẫn thuần nếu những thay đổi đó không lộ ra thành tác dụng phụ quan sát được. Ngược lại, gọi đồng hồ hệ thống, đọc tệp, ghi cơ sở dữ liệu, phát sinh số ngẫu nhiên không được truyền từ ngoài hay thay đổi đối tượng dùng chung đều làm phép tính phụ thuộc hoặc tác động đến thế giới bên ngoài.

Ba mức cần tách bạch:

| Mức | Câu hỏi đang xét | Ví dụ |
| --- | --- | --- |
| **Hàm** | Lời gọi này có thể được thay bằng kết quả của nó không? | Hàm cộng, tính tiền từ dữ liệu truyền vào |
| **Phong cách thiết kế** | Chương trình có ưu tiên dữ liệu bất biến, hợp thành và cô lập tác dụng phụ không? | Lõi xử lý đơn hàng thuần, lớp ngoài thực hiện I/O |
| **Ngôn ngữ** | Ngôn ngữ có buộc tác dụng phụ đi qua cơ chế tường minh không? | Haskell so với TypeScript |

Một ngôn ngữ cho phép viết hàm thuần **không đồng nghĩa** với ngôn ngữ bảo đảm tính thuần cho các hàm thông thường. Và dùng cú pháp lambda hoặc các hàm **map/filter/reduce** cũng chưa đủ để một chương trình trở nên thuần nếu bên trong chúng vẫn đọc và sửa trạng thái chia sẻ.

## 2. Ngôn ngữ hàm thuần túy: tính thuần là quy tắc nền

Với một ngôn ngữ hàm thuần túy, các biểu thức tính toán thông thường được tổ chức theo hướng **không tùy ý thực hiện tác dụng phụ**. Những hành động như nhập xuất, giao tiếp mạng hoặc thay đổi trạng thái được mô tả và quản lý thông qua cơ chế riêng. Điều đó cho phép người đọc dựa vào kiểu dữ liệu và cấu trúc của chương trình để phân biệt phần tính toán với phần tương tác bên ngoài.

**Haskell** là ví dụ điển hình. Xét bài toán tính tổng tiền theo đơn vị xu (cents), dùng số nguyên để tránh vấn đề làm tròn của số thực:

~~~haskell
subtotal :: [(Integer, Integer)] -> Integer
subtotal = sum . map (\(price, quantity) -> price * quantity)

main :: IO ()
main = do
  let lines = [(12000, 2), (5000, 1)]
  print (subtotal lines)
~~~

Kết quả được in ra là **29000**.

- **subtotal** nhận danh sách cặp *(đơn giá, số lượng)* và trả về một số nguyên. Kiểu **[(Integer, Integer)] -> Integer** biểu diễn một phép tính thuần; từ những đối số này, hàm không tự ý đọc tệp hay in ra màn hình.
- **map** áp dụng hàm nhân cho từng dòng hàng; **sum** cộng các kết quả; toán tử **(.)** hợp thành hai phép tính. Đây là cách dùng hàm bậc cao và hợp thành để mô tả *tính gì*.
- **main :: IO ()** biểu diễn một chương trình có hành động nhập xuất. **print** nằm tại ranh giới I/O, còn **subtotal** giữ nguyên khả năng suy luận và tái sử dụng.

Điểm cốt lõi: **ngôn ngữ thuần hàm vẫn thực hiện được tác dụng phụ**. Haskell không cấm chương trình đọc bàn phím, ghi log hoặc gọi API; nó khiến các thao tác ấy phải được thể hiện qua cơ chế được quản lý, thường là kiểu **IO**. Một giá trị **IO a** mô tả một hành động có thể tạo ra giá trị kiểu **a** khi được runtime thực thi; không thể đối xử với nó như một giá trị **a** thuần thông thường.

**Elm** cũng ưu tiên mô hình thuần: logic **update/view** làm việc với dữ liệu và tạo kết quả; các yêu cầu tương tác với thế giới ngoài được biểu diễn qua **Cmd** và dữ liệu đầu vào đến từ **Sub** trong kiến trúc Elm. **PureScript** là một ví dụ khác có thiết kế ngôn ngữ và thư viện quản lý hiệu ứng tường minh. Cách đóng gói cụ thể khác nhau, nhưng mục tiêu chung là giúp lập trình viên **nhìn thấy ranh giới tác dụng phụ**.

Không nên hiểu những bảo đảm này theo nghĩa tuyệt đối rằng mọi chương trình Haskell đều kết thúc, không thể lỗi hoặc không có cơ chế đặc biệt để thao tác trạng thái. Haskell vẫn có tính toán không kết thúc, giá trị không xác định và các API chuyên dụng cho trạng thái/I/O; điều được bảo đảm trong lối viết thông thường là **tách tính toán thuần khỏi hiệu ứng qua kiểu và cấu trúc chương trình**.

## 3. Ngôn ngữ hỗ trợ nhiều phong cách: tính thuần là lựa chọn thiết kế

**Ngôn ngữ đa phong cách (multi-paradigm)** có thể kết hợp lập trình hàm, hướng đối tượng, mệnh lệnh và các kỹ thuật khác. Những ngôn ngữ như **Scala, F#, OCaml, JavaScript/TypeScript, Kotlin, Python** đều có thể hỗ trợ ít nhất một phần các kỹ thuật FP. Mức độ ưu tiên lập trình hàm khác nhau đáng kể: chẳng hạn, Scala và F# có hệ sinh thái FP phong phú, còn JavaScript thường dùng FP chung với các cấu trúc mệnh lệnh.

Cùng phép tính của ví dụ Haskell có thể được viết thuần trong TypeScript:

~~~typescript
type OrderLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

function subtotalCents(lines: readonly OrderLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
}

async function completeOrder(
  lines: readonly OrderLine[],
  charge: (amountCents: number) => Promise<void>
): Promise<void> {
  const amountCents = subtotalCents(lines);
  await charge(amountCents);
}

const lines: readonly OrderLine[] = [
  { unitPriceCents: 12000, quantity: 2 },
  { unitPriceCents: 5000, quantity: 1 }
];

console.log(subtotalCents(lines)); // 29000
~~~

**subtotalCents** là một phép tính thuần đối với những dữ liệu được truyền vào: nó không sửa mảng hay gọi ra bên ngoài. Trong **completeOrder**, thao tác **charge** được tiêm qua tham số và thực hiện ở lớp điều phối; việc gọi nó là tác dụng phụ. Đây là cấu trúc thường gọi là **functional core, imperative shell**: lõi nghiệp vụ thuần được bao quanh bởi lớp đọc/ghi, I/O và điều phối.

TypeScript cho phép làm việc theo cách này nhưng không mặc định bảo đảm rằng mọi hàm khai báo kiểu **number -> number** đều thuần. Ví dụ, một lập trình viên vẫn có thể chèn lệnh ghi log, gọi API hoặc đọc biến toàn cục ngay trong **subtotalCents**. Các quy ước, review, kiểm thử, công cụ lint và một số thư viện quản lý hiệu ứng có thể tăng kỷ luật, nhưng không tương đương với việc ngôn ngữ tự kiểm soát tính thuần của mọi hàm.

Ngoài ra, **readonly** trong TypeScript là ràng buộc tại thời điểm kiểm tra kiểu và thường chỉ nông: nó **không tự đóng băng đối tượng ở runtime** hoặc bảo đảm không có tham chiếu khác sửa dữ liệu. Tương tự, **const** ngăn gán lại biến nhưng không tự biến mọi trường của đối tượng thành bất biến.

~~~typescript
const order = { items: [{ quantity: 1 }] };
order.items[0].quantity = 2; // Hợp lệ trong JavaScript
~~~

Muốn thiết kế với dữ liệu bất biến, ta cần xem ai đang sở hữu tham chiếu, các thao tác có tạo dữ liệu mới hay sửa dữ liệu dùng chung và ranh giới nhận dữ liệu từ bên ngoài có được kiểm soát không.

## 4. So sánh theo bảo đảm, không theo nhãn

| Tiêu chí | Ngôn ngữ hàm thuần túy | Ngôn ngữ hỗ trợ nhiều phong cách |
| --- | --- | --- |
| **Mặc định tư duy** | Tính toán thuần; hiệu ứng được biểu diễn tường minh | Cho phép pha trộn phép tính và hiệu ứng trong một thân hàm |
| **Bảo đảm ở mức ngôn ngữ** | Cơ chế kiểu/cấu trúc ngăn biểu thức thuần tùy ý thực hiện I/O | Thường phải dựa thêm vào quy ước, API, lint và review |
| **Dữ liệu và trạng thái** | Ưu tiên biến đổi giá trị bất biến; trạng thái được quản lý qua cơ chế riêng | Có thể dùng bất biến hoặc sửa đổi tại chỗ |
| **Khả năng suy luận** | Dễ nhận diện phần thuần thông qua kiểu và phép hợp thành | Vẫn suy luận tốt nếu các ranh giới được giữ rõ ràng |
| **Tích hợp với mã hiện có** | Phụ thuộc hệ sinh thái, runtime và giao tiếp với hệ thống khác | Thường thuận lợi khi dự án đã dùng chính ngôn ngữ đó |
| **Đổi lại** | Cần học cách biểu diễn hiệu ứng và cấu trúc kiểu | Cần kỷ luật để tránh trạng thái ẩn và hiệu ứng rải rác |

Đây là **hai cách thiết lập ranh giới**, không phải thang xếp hạng chất lượng. Một ứng dụng TypeScript được thiết kế cẩn thận có thể có lõi thuần rất dễ kiểm thử; một ứng dụng Haskell vẫn có thể phức tạp do ranh giới I/O, mô hình miền hoặc thuật toán được thiết kế kém.

## 5. Các khái niệm FP có liên hệ với lựa chọn ngôn ngữ ra sao?

### 5.1. Dữ liệu bất biến

Dữ liệu bất biến giúp một giá trị không bị thay đổi bất ngờ khi đi qua nhiều hàm. Thay vì sửa đơn hàng gốc, hàm trả một phiên bản mới:

~~~typescript
type Item = Readonly<{ name: string; quantity: number }>;

function increaseQuantity(item: Item): Item {
  return { ...item, quantity: item.quantity + 1 };
}

const before: Item = { name: "Sach", quantity: 1 };
const after = increaseQuantity(before);
// before.quantity = 1; after.quantity = 2
~~~

Với ngôn ngữ thuần hàm, cách biến đổi giá trị mới là lựa chọn tự nhiên và thường được thư viện dữ liệu hỗ trợ tốt. Trong ngôn ngữ đa phong cách, ta chủ động dùng kiểu bất biến, phép sao chép và cấu trúc dữ liệu phù hợp; cần lưu ý sao chép nông vẫn có thể chia sẻ các đối tượng lồng nhau.

### 5.2. Hàm bậc cao và hợp thành

Hàm bậc cao nhận hàm làm đối số hoặc trả hàm như kết quả. **map**, **filter**, **reduce/fold** và hợp thành giúp diễn đạt chuỗi biến đổi dữ liệu:

~~~typescript
const payableCents = lines
  .filter((line) => line.quantity > 0)
  .map((line) => line.unitPriceCents * line.quantity)
  .reduce((sum, amount) => sum + amount, 0);
~~~

Ý tưởng tương tự xuất hiện trong cả Haskell lẫn TypeScript. Nhưng tính thuần phụ thuộc vào **toàn bộ thao tác**: nếu callback của **map** sửa biến toàn cục, đoạn mã sử dụng hàm bậc cao vẫn có hiệu ứng phụ.

### 5.3. Đệ quy

Đệ quy biểu diễn một phép tính bằng chính phép tính đó trên bài toán nhỏ hơn, đặc biệt hợp với danh sách, cây và cấu trúc bất biến. Ví dụ:

~~~haskell
sumList :: [Integer] -> Integer
sumList [] = 0
sumList (x:xs) = x + sumList xs
~~~

Đệ quy **không phải yêu cầu bắt buộc** của FP. Trong thực tế, người viết thường dùng **map/fold**, vòng lặp trên dữ liệu cục bộ hoặc thuật toán tối ưu hơn tùy ngôn ngữ. Hỗ trợ tối ưu đệ quy đuôi (*tail call optimization*) cũng khác nhau giữa runtime, nên đệ quy sâu có thể gây tràn ngăn xếp trong một số môi trường.

### 5.4. Đánh giá lười là một trục độc lập

**Lazy evaluation** trì hoãn tính toán cho đến khi cần kết quả. Haskell có ngữ nghĩa đánh giá không nghiêm ngặt (*non-strict*) theo mặc định, nên biểu thức sau có thể lấy ba phần tử đầu từ một danh sách vô hạn:

~~~haskell
take 3 [1..]  -- [1,2,3]
~~~

Ngược lại, Elm chủ yếu đánh giá nghiêm ngặt (*strict/eager*) dù vẫn theo mô hình thuần hàm. JavaScript đánh giá biểu thức thông thường một cách eager nhưng có **generator/iterator** để tạo luồng giá trị theo nhu cầu. Vì vậy:

- **Thuần hay không thuần** trả lời câu hỏi phép tính có hiệu ứng hay trạng thái ẩn không.
- **Lười hay nghiêm ngặt** trả lời câu hỏi phép tính được thực hiện khi nào.

Hai trục này **không quyết định lẫn nhau**. Đánh giá lười có thể tiết kiệm công khi chỉ dùng một phần dữ liệu, nhưng cũng có thể khiến bộ nhớ bị giữ lâu hoặc làm thời điểm lỗi khó dự đoán hơn; phải đo và hiểu mô hình thực thi cụ thể.

## 6. Kiểm soát tác dụng phụ: khác biệt quan trọng nhất trong thiết kế

Hãy xét yêu cầu: lấy thời điểm hiện tại để kiểm tra một phiếu mua hàng đã hết hạn hay chưa.

Một cách cài đặt phụ thuộc đồng hồ ngay trong phép tính:

~~~typescript
function expiredA(expiresAtMs: number): boolean {
  return Date.now() >= expiresAtMs;
}
~~~

**expiredA** không thuần vì **Date.now()** thay đổi theo thời điểm gọi. Ta có thể chuyển thông tin về thời gian thành tham số:

~~~typescript
function expiredB(expiresAtMs: number, nowMs: number): boolean {
  return nowMs >= expiresAtMs;
}

function checkExpiry(expiresAtMs: number): boolean {
  return expiredB(expiresAtMs, Date.now());
}
~~~

Lúc này **expiredB** là lõi tính toán thuần, có thể kiểm thử với bất kỳ mốc thời gian nào. **checkExpiry** là ranh giới lấy dữ liệu từ đồng hồ và vì vậy không thuần. Trong Haskell, thao tác lấy thời gian được đưa vào **IO**; sau đó ta truyền giá trị thời gian đã đọc cho một hàm thuần.

Sơ đồ tư duy:

~~~text
Thế giới bên ngoài
  |  đọc thời gian, HTTP, database, file
  v
[Biên tác dụng phụ] ---> dữ liệu đầu vào
                              |
                              v
                     [Lõi nghiệp vụ thuần]
                              |
                              v
                         kết quả/ý định
                              |
                              v
                     [Biên tác dụng phụ]
                              |
                              v
                     ghi/lưu/gửi/hiển thị
~~~

Trong ngôn ngữ thuần hàm, **kiểu và các API hiệu ứng** hỗ trợ giữ ranh giới này. Trong ngôn ngữ đa phong cách, ta vẫn triển khai được cùng kiến trúc bằng cách tách mô-đun, truyền phụ thuộc rõ ràng và kiểm soát việc gọi các API không thuần. Tách biên như vậy giúp kiểm thử phần nghiệp vụ mà không cần đồng hồ giả, tệp thật hoặc máy chủ đang chạy; lớp biên vẫn cần các kiểm thử tích hợp phù hợp.

## 7. Functor và Monad xuất hiện ở đâu?

Khi cần biến đổi dữ liệu **trong một ngữ cảnh**, chẳng hạn một giá trị có thể vắng mặt, một phép tính có thể thất bại hoặc một hành động I/O, FP dùng những phép trừu tượng giúp việc hợp thành nhất quán hơn.

**Functor** cung cấp ý tưởng **map một hàm thuần lên giá trị ở trong ngữ cảnh**, giữ nguyên cấu trúc ngữ cảnh. Với Haskell, **Maybe a** biểu diễn giá trị có thể có (**Just**) hoặc không có (**Nothing**):

~~~haskell
fmap (+1) (Just 2)  -- Just 3
fmap (+1) Nothing   -- Nothing
~~~

**Monad** bổ sung khả năng **nối các bước mà mỗi bước tự trả về một giá trị trong ngữ cảnh** (thường qua phép bind, ký hiệu **>>=**). Chẳng hạn, hàm kiểm tra số dương trả về **Maybe**:

~~~haskell
positiveDouble :: Integer -> Maybe Integer
positiveDouble x =
  if x > 0 then Just (x * 2) else Nothing

Just 3 >>= positiveDouble  -- Just 6
Just 0 >>= positiveDouble  -- Nothing
~~~

**Maybe** là một ví dụ hoàn toàn có thể tính thuần; Monad **không đồng nghĩa** với tác dụng phụ. **IO** cũng có cấu trúc Monad, nhờ đó các hành động nhập xuất có thể được nối theo trình tự mà ranh giới hiệu ứng vẫn được biểu diễn trong kiểu. Trong các ngôn ngữ đa phong cách, người học sẽ gặp những ý tưởng gần gũi qua **map/flatMap**, **Option/Result**, hoặc thư viện tổ chức các tác vụ bất đồng bộ và hiệu ứng.

Điều đáng học ở đây không phải thuộc tên cấu trúc, mà là câu hỏi: **khi các bước có thể thiếu dữ liệu, thất bại hoặc cần hiệu ứng, cơ chế nào giúp hợp thành chúng mà không giấu logic điều phối khắp nơi?**

## 8. Nên chọn ngôn ngữ nào, hoặc áp dụng FP đến mức nào?

Việc chọn ngôn ngữ phụ thuộc ràng buộc thực tế hơn là khẩu hiệu “thuần tốt hơn” hay “đa phong cách linh hoạt hơn”.

| Bối cảnh | Hướng xem xét | Vì sao |
| --- | --- | --- |
| Xây dựng hệ thống mới, đội ngũ quen với FP và muốn quản lý hiệu ứng chặt | Xem xét Haskell, Elm hoặc ngôn ngữ có cơ chế hiệu ứng tường minh phù hợp nền tảng | Có thêm bảo đảm từ mô hình ngôn ngữ, thuận lợi khi suy luận về lõi nghiệp vụ |
| Dự án đang chạy bằng TypeScript, Python, Kotlin hoặc Java | Giữ ngôn ngữ hiện tại, đưa hàm thuần và dữ liệu bất biến vào các luồng quan trọng | Tận dụng hạ tầng và hệ sinh thái sẵn có, cải thiện khả năng kiểm thử từng phần |
| Mã nguồn pha trộn I/O với quy tắc nghiệp vụ khiến lỗi khó tái hiện | Tách functional core khỏi lớp điều phối và truyền đầu vào tường minh | Thu hẹp tác dụng phụ, dễ thử các trường hợp biên |
| Xử lý luồng dữ liệu lớn hoặc cần hiệu năng rất cụ thể | Đo cách thực thi thực tế, cấu trúc dữ liệu và chiến lược eager/lazy | Hiệu năng phụ thuộc thuật toán, chi phí cấp phát, runtime và tải thực, không chỉ nhãn FP |

Một số tiêu chí lựa chọn nên được kiểm tra cùng nhau: loại ứng dụng (web, dịch vụ, giao diện, nhúng), thư viện có sẵn, khả năng tích hợp, công cụ build/debug, kinh nghiệm của đội, yêu cầu độ trễ và khả năng tuyển dụng/bảo trì. Ngôn ngữ thuần hàm giúp giảm một số loại trạng thái ẩn, nhưng vẫn đòi hỏi kỹ năng mô hình hóa miền, quản lý lỗi và thiết kế I/O.

Với ngôn ngữ đa phong cách, có thể bắt đầu từ một vùng nghiệp vụ có đầu vào/đầu ra rõ ràng: tách phép tính khỏi truy cập dữ liệu; thay cập nhật trạng thái dùng chung bằng phép biến đổi giá trị; đưa thời gian, cấu hình hoặc nguồn ngẫu nhiên vào tham số; sau đó đo tác động đến độ rõ ràng, hiệu năng và chi phí thay đổi.

## 9. Những ngộ nhận cần tự kiểm tra

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Ngôn ngữ thuần hàm không làm được I/O.” | Chương trình vẫn làm I/O; ngôn ngữ kiểm soát cách biểu diễn và thực thi các hiệu ứng đó. |
| “Viết map, filter là đã có hàm thuần.” | Callback vẫn có thể sửa trạng thái ngoài hoặc gọi API có hiệu ứng. |
| “Dùng const hoặc readonly nghĩa là dữ liệu đã bất biến hoàn toàn.” | const không đóng băng đối tượng; readonly của TypeScript chủ yếu là bảo đảm kiểm tra kiểu và có giới hạn về độ sâu. |
| “Hàm thuần chắc chắn luôn kết thúc và không thể phát sinh lỗi.” | Tính thuần khác với tính toàn phần (*totality*); phép tính vẫn có thể không kết thúc hoặc không xác định cho một số đầu vào. |
| “Mọi ngôn ngữ hàm đều lazy.” | Haskell có ngữ nghĩa non-strict; Elm là ví dụ ngôn ngữ thuần hàm chủ yếu strict. |
| “Monad chỉ dùng để làm I/O.” | Monad cũng mô tả hợp thành các phép tính thuần trong ngữ cảnh như Maybe. |
| “Chọn Haskell sẽ tự động làm ứng dụng nhanh hơn.” | Hiệu năng phải được đo trên thuật toán và workload thực; các đánh đổi về cấp phát, thunks, I/O và runtime vẫn tồn tại. |

## 10. Bài thực hành suy luận

Xem ba đoạn chương trình sau và tự trả lời: **giá trị nào có thể thay thế trực tiếp bằng kết quả, hiệu ứng nằm ở đâu, và ngôn ngữ có bảo đảm điều đó không?**

~~~typescript
// A
const taxCents = (baseCents: number, ratePercent: number): number =>
  Math.round(baseCents * ratePercent / 100);

// B
let currentRatePercent = 10;
const currentTaxCents = (baseCents: number): number =>
  Math.round(baseCents * currentRatePercent / 100);

// C
const printTax = (baseCents: number, ratePercent: number): void => {
  console.log(taxCents(baseCents, ratePercent));
};
~~~

**Lời giải:** **A** thuần đối với các tham số số hữu hạn hợp lệ; **B** không thuần vì đọc trạng thái có thể thay đổi; **C** không thuần vì ghi ra console, dù nó tái sử dụng phép tính thuần từ **A**. TypeScript cho phép cả ba cách viết. Một hệ thống chú trọng FP thường giữ **A** trong lõi nghiệp vụ và đặt thao tác như **C** tại lớp biên; giá trị tỷ lệ thuế sẽ được truyền tường minh thay vì đọc từ biến toàn cục.

Khi gặp một hàm mới, hãy đặt bốn câu hỏi thực tế: **Đầu vào đã mô tả hết những gì hàm cần chưa? Hàm có thay đổi điều gì bên ngoài không? Kết quả có thể hợp thành với hàm khác và kiểm thử độc lập không? Ngôn ngữ kiểm soát các ranh giới đó bằng cơ chế nào?** Những câu hỏi này giúp vận dụng tư duy Functional Programming nhất quán dù dùng ngôn ngữ thuần hàm hay ngôn ngữ hỗ trợ nhiều phong cách.
