# So sánh cách giải một bài toán bằng mệnh lệnh và bằng hàm

Trong lập trình, cùng một yêu cầu có thể được diễn đạt bằng **chuỗi câu lệnh thay đổi trạng thái** (phong cách mệnh lệnh, *imperative*) hoặc bằng **các phép biến đổi dữ liệu được ghép từ những hàm nhỏ** (phong cách hàm, *functional*). Hai cách đều có thể tạo ra kết quả đúng. Khác biệt quan trọng nằm ở cách tổ chức logic, quản lý trạng thái, kiểm soát tác dụng phụ và suy luận về chương trình.

Bài học thuộc chương **Mô hình tư duy** của module **FUNCTIONAL_PROGRAMMING**. Qua một bài toán cụ thể, ta sẽ kết nối tư duy so sánh với các khái niệm nền tảng: hàm thuần (*pure function*), dữ liệu bất biến (*immutability*), hàm bậc cao, hợp thành hàm, và các đánh đổi khi áp dụng phong cách hàm vào phần mềm thực tế.

## 1. Bài toán: tổng hợp doanh thu theo khách hàng

Giả sử hệ thống nhận một danh sách giao dịch. Mỗi giao dịch có mã, khách hàng, trạng thái và số tiền. Hãy lập báo cáo doanh thu theo các quy tắc:

1. **Chỉ lấy giao dịch có trạng thái `paid`.** Các giao dịch `pending` và `refunded` không đóng góp vào doanh thu trong ví dụ này.
2. Cộng số tiền của các giao dịch hợp lệ cho từng khách hàng.
3. Trả về danh sách **giảm dần theo tổng doanh thu**; nếu tổng bằng nhau, sắp xếp mã khách hàng theo thứ tự chữ cái để kết quả ổn định.
4. Không làm thay đổi danh sách đầu vào.

Ví dụ được viết bằng **TypeScript**. Tiền được biểu diễn bằng số nguyên đồng Việt Nam để tránh sai số thập phân khi minh họa; giả định dữ liệu đã được kiểm tra hợp lệ và tổng vẫn nằm trong miền số nguyên an toàn của JavaScript.

~~~ts
type Payment = Readonly<{
  id: string;
  customerId: string;
  status: "paid" | "pending" | "refunded";
  amountVnd: number;
}>;

type CustomerTotal = Readonly<{
  customerId: string;
  totalVnd: number;
}>;

const payments: readonly Payment[] = [
  { id: "P1", customerId: "Lan",  status: "paid",     amountVnd: 120_000 },
  { id: "P2", customerId: "Minh", status: "pending",  amountVnd: 90_000 },
  { id: "P3", customerId: "Lan",  status: "paid",     amountVnd: 80_000 },
  { id: "P4", customerId: "Minh", status: "paid",     amountVnd: 150_000 },
  { id: "P5", customerId: "Lan",  status: "refunded", amountVnd: 50_000 },
  { id: "P6", customerId: "An",   status: "paid",     amountVnd: 200_000 },
];

// Dùng chung cho cả hai cách giải.
const compareTotals = (a: CustomerTotal, b: CustomerTotal): number =>
  b.totalVnd - a.totalVnd ||
  a.customerId.localeCompare(b.customerId);
~~~

Kết quả mong đợi:

| Khách hàng | Giao dịch được tính | Tổng doanh thu |
| --- | --- | ---: |
| An | P6 | 200.000 VND |
| Lan | P1, P3 | 200.000 VND |
| Minh | P4 | 150.000 VND |

Lưu ý: cách xử lý hoàn tiền ở đây là **bỏ giao dịch có trạng thái `refunded`**. Trong một hệ thống kế toán thực tế, hoàn tiền có thể được ghi thành một giao dịch âm riêng. Khi đó phải định nghĩa lại quy tắc nghiệp vụ trước khi áp dụng bất kỳ cách giải nào.

## 2. Cách 1 — tư duy mệnh lệnh: điều khiển các bước và trạng thái

Phong cách mệnh lệnh trả lời câu hỏi: **"Máy phải làm những bước nào, theo thứ tự nào, và mỗi bước sửa trạng thái gì?"**

~~~ts
function summarizeImperative(
  input: readonly Payment[]
): CustomerTotal[] {
  // Trạng thái tích lũy chỉ tồn tại bên trong hàm.
  const totals = new Map<string, number>();

  for (const payment of input) {
    if (payment.status !== "paid") {
      continue;
    }

    const previousTotal = totals.get(payment.customerId) ?? 0;
    totals.set(
      payment.customerId,
      previousTotal + payment.amountVnd
    );
  }

  const result: CustomerTotal[] = [];
  for (const [customerId, totalVnd] of totals) {
    result.push({ customerId, totalVnd });
  }

  result.sort(compareTotals);
  return result;
}
~~~

Diễn tiến của bản đồ `totals` cho bộ dữ liệu mẫu:

| Giao dịch đang xét | Hành động | `totals` sau bước đó |
| --- | --- | --- |
| P1: Lan, paid, 120.000 | Cộng cho Lan | Lan: 120.000 |
| P2: Minh, pending | Bỏ qua | Lan: 120.000 |
| P3: Lan, paid, 80.000 | Cộng cho Lan | Lan: 200.000 |
| P4: Minh, paid, 150.000 | Cộng cho Minh | Lan: 200.000; Minh: 150.000 |
| P5: Lan, refunded | Bỏ qua | Không đổi |
| P6: An, paid, 200.000 | Cộng cho An | Lan: 200.000; Minh: 150.000; An: 200.000 |

Sau vòng lặp, ta chuyển `Map` thành danh sách rồi sắp xếp. Cách viết này có ưu điểm là quá trình cập nhật được thể hiện trực tiếp, dễ đặt điểm dừng để kiểm tra từng lần lặp, và thường dùng ít phép cấp phát bộ nhớ khi dữ liệu lớn.

Tuy nhiên, khi quy trình phát triển thành nhiều bước lọc, chuẩn hóa, gom nhóm và biến đổi, người đọc phải theo dõi cả **thứ tự câu lệnh** lẫn **những biến đang bị thay đổi**. Nếu một biến tích lũy được chia sẻ với mã khác, sự thay đổi trạng thái có thể gây tác dụng phụ khó dự đoán.

Ở ví dụ này, biến `totals` và mảng `result` đều được tạo mới trong hàm; chúng **không sửa dữ liệu đầu vào** và không thoát ra ngoài trước khi xử lý xong. Vì vậy, việc sử dụng vòng lặp và thay đổi biến cục bộ **không tự động khiến hàm trở thành hàm có tác dụng phụ quan sát được**.

## 3. Cách 2 — tư duy hàm: ghép các phép biến đổi

Phong cách hàm bắt đầu từ câu hỏi: **"Dữ liệu cần trải qua những phép biến đổi nào để trở thành kết quả?"**

Ta tách quá trình thành ba phép biến đổi:

~~~text
Danh sách giao dịch
       |
       v
Lọc những giao dịch đã thanh toán
       |
       v
Gom và cộng doanh thu theo khách hàng
       |
       v
Chuyển sang danh sách và sắp xếp
       |
       v
Báo cáo doanh thu
~~~

Mỗi bước nhận một giá trị và tạo ra một giá trị mới. Hàm `filter`, `reduce` và `map` là **hàm bậc cao**: chúng nhận một hàm khác làm đối số để xác định cách lọc, tích lũy hoặc ánh xạ phần tử.

~~~ts
const isPaidPayment = (payment: Payment): boolean =>
  payment.status === "paid";

// Phiên bản sử dụng bộ tích lũy bất biến.
// Mỗi bước trả về một Map mới, không sửa Map của bước trước.
function sumByCustomer(
  input: readonly Payment[]
): ReadonlyMap<string, number> {
  return input.reduce<ReadonlyMap<string, number>>(
    (totals, payment) => {
      const nextTotals = new Map(totals);
      nextTotals.set(
        payment.customerId,
        (totals.get(payment.customerId) ?? 0) +
          payment.amountVnd
      );
      return nextTotals;
    },
    new Map<string, number>()
  );
}

function toSortedSummary(
  totals: ReadonlyMap<string, number>
): CustomerTotal[] {
  return [...totals.entries()]
    .map(([customerId, totalVnd]) => ({
      customerId,
      totalVnd
    }))
    .sort(compareTotals);
}

function summarizeFunctional(
  input: readonly Payment[]
): CustomerTotal[] {
  return toSortedSummary(
    sumByCustomer(input.filter(isPaidPayment))
  );
}
~~~

Trong `sumByCustomer`, phép `new Map(totals)` là điểm quan trọng: nó sao chép bộ tích lũy trước khi cộng giao dịch mới. Như vậy, mỗi lần gọi hàm tích lũy tạo ra một giá trị độc lập; không có bước nào thay đổi giá trị của bước trước.

Hàm `toSortedSummary` dùng `map` để chuyển từng cặp `[customerId, totalVnd]` thành một đối tượng báo cáo. Lệnh `sort` trong JavaScript **có thay đổi mảng mà nó nhận**, nhưng mảng đó vừa được tạo mới từ `map`, nên không có dữ liệu của bên gọi bị thay đổi. Nếu dùng môi trường hỗ trợ ES2023, ta có thể thay `sort` bằng `toSorted` để biểu thị ý định bất biến rõ hơn.

Phép hợp thành thể hiện ngay trong `summarizeFunctional`:

`input → filter(isPaidPayment) → sumByCustomer → toSortedSummary`.

Người đọc có thể tìm hiểu từng hàm riêng rồi ghép lại để hiểu toàn bộ thuật toán. Việc đặt tên cho các phép biến đổi giúp chuyển sự chú ý từ *"biến nào đang đổi?"* sang *"đầu ra của bước này có nghĩa gì?"*.

## 4. Kiểm chứng hai cách giải là tương đương

Cùng một đầu vào phải cho ra cùng một báo cáo:

~~~ts
const expected: CustomerTotal[] = [
  { customerId: "An", totalVnd: 200_000 },
  { customerId: "Lan", totalVnd: 200_000 },
  { customerId: "Minh", totalVnd: 150_000 }
];

const imperativeResult = summarizeImperative(payments);
const functionalResult = summarizeFunctional(payments);

console.assert(
  JSON.stringify(imperativeResult) === JSON.stringify(expected),
  "Kết quả mệnh lệnh không như mong đợi"
);

console.assert(
  JSON.stringify(functionalResult) === JSON.stringify(expected),
  "Kết quả phong cách hàm không như mong đợi"
);
~~~

Hai hàm thực hiện **cùng một quy tắc nghiệp vụ** và đều nhận `readonly Payment[]`. Bản mệnh lệnh cập nhật `Map` riêng theo từng giao dịch; bản hàm biểu diễn rõ hơn chuỗi phép biến đổi và sao chép `Map` sau mỗi bước cộng.

Kiểm chứng tương đương không có nghĩa hai cách có chi phí tính toán giống nhau. Nó chỉ xác nhận rằng với dữ liệu được kiểm thử, **hành vi quan sát được ở đầu ra là giống nhau**.

## 5. Điểm khác biệt ở mô hình suy luận

| Khía cạnh | Phong cách mệnh lệnh | Phong cách hàm trong ví dụ |
| --- | --- | --- |
| Đơn vị tư duy chính | Câu lệnh, vòng lặp, thứ tự thực thi | Dữ liệu đầu vào, phép biến đổi, kết quả đầu ra |
| Tích lũy doanh thu | Sửa trực tiếp `Map` cục bộ | `reduce` tạo `Map` mới cho từng bước |
| Trình bày logic | `for`, `if`, `continue`, `set` | `filter`, `reduce`, `map`, hợp thành hàm |
| Truy vết | Theo dõi trạng thái tại từng vòng lặp | Theo dõi đầu vào/đầu ra của từng hàm |
| Mở rộng nghiệp vụ | Thêm điều kiện hoặc bước trong luồng xử lý | Thêm phép biến đổi và ghép vào pipeline |
| Điểm cần chú ý | Ai sở hữu và được phép sửa trạng thái? | Phép biến đổi có rõ nghĩa và có chi phí sao chép lớn không? |

### 5.1. Trạng thái thay đổi khác với tác dụng phụ

**Trạng thái thay đổi (*mutation*)** là việc sửa một giá trị đang tồn tại. **Tác dụng phụ (*side effect*)** là sự tương tác hay thay đổi có thể quan sát ở ngoài phạm vi phép tính thuần, như ghi tệp, cập nhật cơ sở dữ liệu, in log, gửi yêu cầu mạng, hoặc sửa một đối tượng mà mã gọi đang nắm giữ.

Hai khái niệm liên quan nhưng không đồng nhất:

- Một hàm có thể dùng `Map` thay đổi được **bên trong phạm vi riêng**, nhưng vẫn không thay đổi trạng thái của bên gọi và trả về kết quả phụ thuộc chỉ vào đầu vào.
- Một đoạn mã có thể dùng cú pháp `map` và `filter` nhưng vẫn có tác dụng phụ nếu callback sửa dữ liệu bên ngoài.

Ví dụ sau có hình thức dùng `map`, nhưng callback sửa một biến ngoài hàm:

~~~ts
let processed = 0;

const ids = payments.map((payment) => {
  processed += 1; // Tác dụng phụ: thay đổi trạng thái bên ngoài callback.
  return payment.id;
});
~~~

Ngược lại, cả `summarizeImperative` và `summarizeFunctional` ở trên đều có thể được xem là **hàm thuần ở ranh giới sử dụng**: không đọc trạng thái bên ngoài, không thay đổi đầu vào và cho kết quả như nhau khi gọi lại với cùng dữ liệu. Điều này giả định các hàm phụ trợ như bộ so sánh cũng không có tác dụng phụ.

### 5.2. Tính bất biến giúp suy luận thế nào?

Khi dữ liệu không bị sửa sau khi đã tạo, ta có thể dựa vào các giá trị trung gian để suy luận. Chẳng hạn, khi tính tổng cho giao dịch P3, bộ tích lũy trước P3 vẫn thể hiện Lan: 120.000; giá trị sau P3 là một bộ tích lũy khác với Lan: 200.000.

Sự tách biệt này đặc biệt có ích khi có nhiều bước xử lý, cần viết kiểm thử cho từng bước, hoặc nhiều phần của hệ thống cùng tham chiếu tới dữ liệu. Đổi lại, cách sao chép `Map` ngây thơ có thể tiêu tốn tài nguyên; bất biến không bắt buộc phải được thực hiện bằng cách sao chép toàn bộ cấu trúc dữ liệu ở mọi bước.

### 5.3. Hàm thuần và khả năng thay thế biểu thức

Với một hàm thuần `f(x)`, trong cùng điều kiện thực thi, có thể thay lời gọi `f(x)` bằng giá trị kết quả mà không đổi hành vi của phần còn lại. Đó là trực giác của **tính trong suốt tham chiếu** (*referential transparency*).

Trong bài toán này, `isPaidPayment(payments[0])` luôn cho `true`; `sumByCustomer` với cùng danh sách giao dịch đã thanh toán luôn cho cùng ánh xạ tổng tiền theo giá trị. Vì không phụ thuộc vào đồng hồ, dữ liệu mạng hay biến toàn cục, các phép biến đổi này dễ kiểm thử riêng và dễ kết hợp lại.

## 6. Tác dụng phụ nên nằm ở ranh giới ứng dụng

Trong thực tế, dữ liệu giao dịch đến từ API hoặc cơ sở dữ liệu; báo cáo được hiển thị hoặc lưu trữ. Các thao tác đó là tác dụng phụ không tránh khỏi. Phong cách hàm khuyến khích **tách phần xử lý thuần** khỏi phần tương tác với thế giới bên ngoài:

~~~ts
async function printRevenueReport(
  loadPayments: () => Promise<readonly Payment[]>
): Promise<void> {
  const loaded = await loadPayments();      // I/O tại ranh giới.
  const report = summarizeFunctional(loaded); // Tính toán thuần.
  console.table(report);                    // I/O tại ranh giới.
}
~~~

Nhờ tách biệt này, ta có thể kiểm thử phần tính toán bằng dữ liệu cố định, không cần mạng hay cơ sở dữ liệu. Hàm `printRevenueReport` vẫn có tác dụng phụ, nhưng vị trí thực hiện chúng rõ ràng.

## 7. Đánh đổi về hiệu năng và khả năng bảo trì

Giả sử có `n` giao dịch và `k` khách hàng khác nhau trong những giao dịch đã thanh toán.

- **Bản mệnh lệnh** dùng `Map` thay đổi tại chỗ, thường có chi phí gom nhóm trung bình khoảng `O(n)`; cộng thêm `O(k log k)` cho việc sắp xếp báo cáo.
- **Bản hàm trong bài** sao chép `Map` sau mỗi giao dịch hợp lệ. Nếu có nhiều khách hàng, tổng chi phí sao chép có thể tới `O(n × k)`, ngoài chi phí sắp xếp `O(k log k)`. Các bản sao cũng tạo áp lực cấp phát và thu gom bộ nhớ.

Đây là **đánh đổi của cách hiện thực bất biến bằng sao chép `Map`**, không phải giới hạn cố hữu của mọi chương trình hàm. Thư viện dùng cấu trúc dữ liệu bền vững (*persistent data structures*) có thể chia sẻ phần lớn cấu trúc giữa các phiên bản. Một lựa chọn thực dụng khác là dùng một `Map` cục bộ thay đổi được bên trong hàm thuần, rồi chỉ trả về dữ liệu kết quả độc lập, như bản mệnh lệnh trong bài.

Trong thiết kế phần mềm, có thể phối hợp cả hai: **dùng các hàm nhỏ, có ranh giới rõ để tổ chức logic; dùng thay đổi trạng thái cục bộ khi cần hiệu năng**. Tiêu chí đánh giá nên là tính đúng đắn, khả năng đọc hiểu, kiểm thử, chi phí vận hành và mức độ kiểm soát tác dụng phụ.

## 8. Liên hệ với những ý tưởng sâu hơn của lập trình hàm

Bài toán doanh thu chủ yếu dùng hàm thuần, bất biến, hàm bậc cao và hợp thành. Các khái niệm khác trong module có liên hệ nhưng không cần ép vào mọi lời giải:

- **Đệ quy:** một cách mô tả quá trình tích lũy bằng lời gọi hàm trên phần dữ liệu còn lại. Trong JavaScript, đệ quy quá sâu có thể làm tràn ngăn xếp; `reduce` thường thuận tiện hơn cho danh sách thông thường.
- **Lazy evaluation:** chỉ xử lý phần tử khi có nhu cầu. `Array.filter`, `Array.map` và `Array.reduce` trong ví dụ đều xử lý **ngay** (*eager*); một pipeline dựa trên iterator hoặc generator có thể trì hoãn xử lý, hữu ích khi dữ liệu rất lớn hoặc có khả năng dừng sớm.
- **Functor:** mô hình hóa việc ánh xạ giá trị bên trong một ngữ cảnh mà vẫn giữ cấu trúc ngữ cảnh; `Array.map` là ví dụ quen thuộc.
- **Monad:** bổ sung cách ghép các phép tính sinh ra giá trị đã nằm trong một ngữ cảnh; với mảng, `flatMap` có thể diễn đạt việc một phần tử sinh ra nhiều phần tử rồi làm phẳng kết quả. Khái niệm này đặc biệt hữu ích khi học cách hợp thành phép tính có thể thất bại, bất đồng bộ hoặc mang ngữ cảnh.

Các khái niệm đó giúp mở rộng cách suy luận về luồng dữ liệu và tác dụng phụ, nhưng **viết nhiều `map`/`reduce` chưa đủ để kết luận thiết kế đã tốt hoặc hoàn toàn thuần**.

## 9. Bài tập tự kiểm tra

1. Nếu thêm giao dịch `{ id: "P7", customerId: "Minh", status: "paid", amountVnd: 70_000 }`, báo cáo mới có thứ tự nào? Giải thích vì sao.
2. Nếu một callback trong `filter` đồng thời ghi log, pipeline còn hoàn toàn thuần không? Kết quả doanh thu có nhất thiết sai không?
3. Nếu dữ liệu tăng lên một triệu giao dịch với rất nhiều khách hàng khác nhau, phần nào của bản hàm cần được xem xét lại trước tiên?
4. Viết một hàm `isLargePayment(payment)` kiểm tra giao dịch có số tiền từ 100.000 VND trở lên, rồi bổ sung quy tắc này vào cả hai cách giải. Hai hàm tổng hợp có còn cho kết quả giống nhau không?

**Gợi ý đối chiếu:** câu 1: Minh có 220.000 VND, đứng trước An và Lan (cùng 200.000 VND, An trước Lan). Câu 2: callback có tác dụng phụ ghi log dù kết quả lọc vẫn có thể đúng. Câu 3: cần đo chi phí sao chép `Map` trong `reduce`. Câu 4: thêm cùng điều kiện cho cả hai cách thì kết quả vẫn tương đương; với dữ liệu ban đầu, P3 (80.000) bị loại.

---

**Điều cần nắm:** lập trình mệnh lệnh mô tả cách chương trình tiến hành từng bước và cập nhật trạng thái; lập trình hàm nhấn mạnh việc ghép những phép biến đổi có đầu vào/đầu ra rõ ràng. Cả hai có thể tạo ra giải pháp thuần, dễ kiểm thử. Năng lực cốt lõi là biết đặt ranh giới tác dụng phụ, quản lý trạng thái hợp lý và chọn cách diễn đạt phù hợp với bài toán.
