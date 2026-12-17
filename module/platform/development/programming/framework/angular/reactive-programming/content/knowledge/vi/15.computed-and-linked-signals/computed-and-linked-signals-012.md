# Kiểm thử giá trị dẫn xuất qua nhiều chuỗi cập nhật trạng thái

Một giá trị dẫn xuất trong Angular có thể đúng ở lần hiển thị đầu tiên nhưng sai sau một **chuỗi thao tác**: thêm sản phẩm, thay số lượng, bật thuế, đổi mức thuế, tắt thuế rồi bật lại; hoặc chọn một mục, lọc danh sách, giữ lựa chọn còn hợp lệ và đặt lại khi mục đó biến mất.

Nếu chỉ kiểm thử `expect(total()).toBe(100)` sau một thao tác, ta chưa biết hàm `computed` có đọc đúng dependency ở từng nhánh, còn giữ state cũ không, hay một `linkedSignal` có khôi phục lựa chọn hợp lệ sau nhiều lần thay nguồn. Vì vậy, chủ đề này tập trung vào **kiểm thử chuỗi chuyển trạng thái** (*sequence-based testing*): phát các hành động có thứ tự, đọc giá trị dẫn xuất ở những mốc thích hợp, kiểm tra cả **giá trị**, **bất biến**, **khả năng khôi phục**, và khi cần, **hành vi tính lại**.

Bài thuộc chương **Giá trị dẫn xuất** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trong bối cảnh tổ chức trạng thái và sự kiện bằng **Angular Signals, RxJS và NgRx**, người học sẽ kiểm tra các phép tính đồng bộ, liên hệ với request bất đồng bộ, hủy kết quả lỗi thời, quản lý subscription và kiểm thử chuyển trạng thái mà không phụ thuộc vào chi tiết nội bộ của framework.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Thiết kế **ma trận chuỗi hành động** để kiểm thử `computed` và `linkedSignal` qua nhiều bước, không chỉ một snapshot.
- Phân biệt **giá trị nguồn có thể ghi** (`signal`), **giá trị dẫn xuất chỉ đọc** (`computed`) và **state liên kết có thể ghi** (`linkedSignal`).
- Kiểm tra tính đúng đắn, bất biến và trạng thái rỗng khi thêm/xóa/chỉnh sửa danh sách.
- Xác minh **dependency động**, tính lazy/memoized và hành vi sau khi chuyển nhánh điều kiện.
- Kiểm thử chính sách `linkedSignal` giữ lựa chọn hợp lệ, reset khi lựa chọn không còn tồn tại.
- Viết unit test Signals và component test với `TestBed`, không lạm dụng đếm lượt change detection.
- Kiểm tra sự khác biệt giữa tính toán dẫn xuất đồng bộ và cập nhật kết quả HTTP có thể đến sai thứ tự.
- Xây dựng test theo **invariant**, theo **bảng bước**, và theo **mô hình tham chiếu** để mở rộng bộ kiểm thử.

## 1. Tại sao một test trạng thái cuối là chưa đủ?

Giả sử màn hình giỏ hàng có giá trị `total`:

~~~ts
import { computed, signal } from '@angular/core';

const price = signal(100);
const quantity = signal(1);

const total = computed(() => price() * quantity());

expect(total()).toBe(100);
~~~

Test này chứng minh công thức đúng với hai giá trị khởi tạo. Nó **không** chứng minh gì về:

- Thứ tự cập nhật giá trước hay số lượng trước.
- Cách xử lý khi số lượng về 0, khi item bị xóa hoặc giỏ hàng được reset.
- Việc state cũ có bị mutate tại chỗ khiến `computed` không nhận thay đổi.
- Việc một nhánh điều kiện không còn sử dụng một dependency.
- Việc thay đổi một source rồi thay đổi ngược lại có đưa derived state về kết quả đúng.
- Hành vi khi có update bất đồng bộ hoặc luồng kết quả HTTP đến sai thứ tự.

### 1.1. Tư duy theo chuỗi

Một chuỗi thử nghiệm gồm **trạng thái ban đầu**, nhiều **hành động** và các **điểm quan sát**:

~~~text
S0 --add(A)--> S1 --add(B)--> S2 --enableTax--> S3
                                                    |
                                                    v
S6 <--remove(A)-- S5 <--disableTax-- S4 <--setTax(20)

Tại mỗi Si:
  - State nguồn hiện tại là gì?
  - Derived value phải bằng bao nhiêu?
  - Invariant nào phải luôn đúng?
  - Tham chiếu cũ có bị mutate không?
~~~

Hai chuỗi có cùng trạng thái cuối **có thể đi qua các trạng thái trung gian khác nhau**. Nếu sản phẩm cho phép người dùng quan sát các mốc trung gian, một lỗi tại mốc đó cũng là lỗi thật.

### 1.2. Ba lớp kiểm thử nên tách biệt

| Lớp | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Unit test giá trị dẫn xuất** | Công thức và dependency đúng không? | `computed` trả tổng tiền đúng sau từng bước |
| **Test chuyển trạng thái / invariant** | Mọi hành động có giữ quy tắc nghiệp vụ không? | Không có quantity âm; xóa item không tồn tại là no-op |
| **Test tích hợp Angular/RxJS** | View và tác vụ async quan sát state đúng không? | DOM cập nhật; response cũ không ghi đè request mới |

Đừng bắt một test DOM dài phải chứng minh tất cả chi tiết của `computed`. Ngược lại, test công thức thuần không thể thay thế test xem template thật có render đúng sau khi người dùng tương tác.

## 2. Nền tảng: phân biệt `signal`, `computed` và `linkedSignal`

~~~ts
import { computed, linkedSignal, signal } from '@angular/core';

// Source state có thể ghi:
const quantity = signal(2);

// Dẫn xuất chỉ đọc:
const doubled = computed(() => quantity() * 2);

// State liên kết có thể được người dùng ghi đè:
const defaultQuantity = signal(1);
const chosenQuantity = linkedSignal(() => defaultQuantity());

quantity.set(3);
expect(doubled()).toBe(6);

chosenQuantity.set(5); // Được phép vì đây là linkedSignal.
defaultQuantity.set(2);
expect(chosenQuantity()).toBe(2); // Source thay đổi, tính mặc định mới.
~~~

`computed` có một quy tắc bất biến cốt lõi: **kết quả được tính từ state nguồn hiện đang được đọc**, không cần một bản sao WritableSignal khác chỉ để giữ tổng.

`linkedSignal` có thêm quyền ghi. Với dạng đơn giản `linkedSignal(() => source())`, người dùng có thể `set` giá trị thủ công, nhưng khi computation theo source cần chạy lại, linked state có thể được tính lại theo nguồn. Với dạng `source/computation`, ta có thể định nghĩa quy tắc giữ lựa chọn trước đó khi source đổi.

### 2.1. Những điều được phép khẳng định về `computed`

- `computed` **lazy**: hàm tính không nhất thiết chạy khi được khai báo.
- `computed` **memoized**: đọc lại khi dependency không đổi thường lấy giá trị đã cache.
- Dependency được ghi nhận dựa trên những **Signal thực sự được đọc trong lần tính gần nhất**.
- Khi dependency được coi là thay đổi theo equality của Signal, kết quả có thể cần được tính lại ở lần đọc tiếp theo.
- `computed` là **giá trị hiện tại**, không phải log tất cả event từng xảy ra.

Vì vậy, các test nên **gọi derived Signal ở mốc quan sát rõ ràng**. Không viết một kỳ vọng mơ hồ như “cứ `set` thì hàm computed phải chạy ngay lập tức đúng một lần”.

### 2.2. Điều không nên dùng làm bằng chứng

Một test chỉ đọc giá trị cuối thường không phát hiện được dependency thừa. Một test chỉ đếm số lần hàm tính chạy lại không chứng minh công thức đúng. Và một test dựa vào **số lần change detection nội bộ** có thể rất mong manh khi phiên bản hoặc cơ chế scheduling của Angular thay đổi.

Hãy kiểm tra **giá trị nghiệp vụ trước**, sau đó thêm các kiểm thử chi tiết về memoization hoặc dependency chỉ khi đó là hợp đồng cần bảo vệ.

## 3. Thiết kế ví dụ xuyên suốt: giỏ hàng và thuế có điều kiện

Ta định nghĩa state giỏ hàng với các quy tắc:

1. Một dòng hàng gồm `id`, `unitPrice` và `quantity`.
2. Giá và số lượng là số nguyên không âm; một item mới phải có số lượng dương.
3. `subtotal` bằng tổng `unitPrice × quantity`.
4. Nếu thuế tắt, `total === subtotal` và `taxPercent` **không được đọc trong phép tính total**.
5. Nếu thuế bật, `total === subtotal + Math.round(subtotal × taxPercent / 100)`.
6. Xóa một item không tồn tại không làm thay đổi danh sách.
7. Các thao tác chỉnh sửa tạo bản mới cho mảng và dòng thay đổi, giữ nguyên snapshot cũ.

Đơn vị ở ví dụ là **đơn vị tiền giả định** (số nguyên), không phải chính sách thuế thực tế. Ta cố ý chọn số dễ kiểm tra để tập trung vào cơ chế state.

### 3.1. Store thử nghiệm

~~~ts
import { computed, signal } from '@angular/core';

export interface QuoteLine {
  readonly id: string;
  readonly unitPrice: number;
  readonly quantity: number;
}

export class QuoteState {
  private readonly lineSource = signal<readonly QuoteLine[]>([]);
  private readonly taxEnabledSource = signal(false);
  private readonly taxPercentSource = signal(10);

  readonly lines = this.lineSource.asReadonly();
  readonly taxEnabled = this.taxEnabledSource.asReadonly();
  readonly taxPercent = this.taxPercentSource.asReadonly();

  readonly subtotal = computed(() =>
    this.lines().reduce(
      (sum, line) => sum + line.unitPrice * line.quantity,
      0,
    ),
  );

  readonly total = computed(() => {
    const base = this.subtotal();

    if (!this.taxEnabled()) {
      return base;
    }

    return base + Math.round(
      base * this.taxPercent() / 100,
    );
  });

  upsert(nextLine: QuoteLine): void {
    if (
      !Number.isInteger(nextLine.unitPrice) ||
      nextLine.unitPrice < 0 ||
      !Number.isInteger(nextLine.quantity) ||
      nextLine.quantity < 1
    ) {
      throw new Error('Dòng hàng không hợp lệ');
    }

    this.lineSource.update(current => {
      const found = current.some(line => line.id === nextLine.id);
      const copy = { ...nextLine };

      return found
        ? current.map(line =>
            line.id === copy.id ? copy : line,
          )
        : [...current, copy];
    });
  }

  remove(id: string): void {
    this.lineSource.update(current =>
      current.some(line => line.id === id)
        ? current.filter(line => line.id !== id)
        : current,
    );
  }

  setTaxEnabled(enabled: boolean): void {
    this.taxEnabledSource.set(enabled);
  }

  setTaxPercent(percent: number): void {
    if (!Number.isInteger(percent) || percent < 0 || percent > 100) {
      throw new Error('Phần trăm phải từ 0 đến 100');
    }

    this.taxPercentSource.set(percent);
  }

  clear(): void {
    this.lineSource.set([]);
  }
}
~~~

### 3.2. Vì sao cách thiết kế này dễ kiểm thử?

- **Một chủ sở hữu state nguồn:** `lineSource`, `taxEnabledSource`, `taxPercentSource` được giữ private.
- **API đọc công khai:** `lines`, `taxEnabled`, `taxPercent` không cho bên ngoài gọi `set`/`update` qua kiểu WritableSignal.
- **Derived values:** `subtotal` và `total` không có setter, luôn được tính từ state nguồn.
- **Logic điều kiện:** khi thuế tắt, nhánh `total` không đọc `taxPercent()`.
- **Immutable update:** `upsert` và `remove` không mutate mảng hay các item cũ.
- **Validation:** thao tác không hợp lệ được từ chối trước khi tạo state sai.
- **No-op có chủ đích:** `remove('missing')` trả cùng mảng cũ.

`asReadonly()` **không deep-freeze** object trong mảng ở runtime. Các field `readonly` hỗ trợ kiểm tra kiểu TypeScript; về mặt thiết kế, caller vẫn phải không mutate dữ liệu đọc được, hoặc dùng biện pháp bảo vệ snapshot nếu ranh giới tin cậy đòi hỏi.

### 3.3. Sơ đồ dẫn xuất

~~~mermaid
flowchart TB
  A[lineSource] --> B[subtotal computed]
  B --> D[total computed]
  C[taxEnabledSource] --> D
  E[taxPercentSource] -->|Chỉ khi thuế bật| D
  D --> F[Angular template / test assertion]
~~~

Ở nhánh thuế tắt, `taxPercentSource` **không là dependency hiện hành** của `total` nếu tính lại đã đi qua nhánh đó. Ở nhánh thuế bật, nó trở thành dependency.

## 4. Lập bảng chuỗi hành động trước khi viết test

Thay vì bắt đầu bằng code test rồi suy ra kỳ vọng, hãy **tính tay một chuỗi tiêu biểu**:

| Bước | Hành động | Subtotal | Thuế bật? | Mức thuế | Total kỳ vọng |
| --- | --- | ---: | --- | ---: | ---: |
| S0 | Khởi tạo | 0 | Không | 10% | 0 |
| S1 | Thêm A: 100 × 1 | 100 | Không | 10% | 100 |
| S2 | Thêm B: 50 × 2 | 200 | Không | 10% | 200 |
| S3 | Bật thuế | 200 | Có | 10% | 220 |
| S4 | Đổi mức thuế thành 20% | 200 | Có | 20% | 240 |
| S5 | Tắt thuế | 200 | Không | 20% | 200 |
| S6 | Đổi mức thuế thành 30% (vẫn tắt) | 200 | Không | 30% | 200 |
| S7 | Xóa A | 100 | Không | 30% | 100 |
| S8 | Bật thuế lại | 100 | Có | 30% | 130 |
| S9 | Xóa B | 0 | Có | 30% | 0 |

Tại S6, tổng không đổi **không phải** vì mức thuế mới bị bỏ qua vĩnh viễn; nó chỉ không cần thiết trong nhánh thuế tắt. Tại S8, `total` phải sử dụng **30% hiện tại**, không phải 20% được dùng lần trước khi bật thuế.

### 4.1. Test chuỗi theo từng checkpoint

~~~ts
describe('QuoteState - chuỗi chuyển trạng thái', () => {
  it('tính đúng sau mỗi hành động', () => {
    const quote = new QuoteState();

    expect(quote.subtotal()).toBe(0); // S0
    expect(quote.total()).toBe(0);

    quote.upsert({ id: 'A', unitPrice: 100, quantity: 1 });
    expect(quote.subtotal()).toBe(100); // S1
    expect(quote.total()).toBe(100);

    quote.upsert({ id: 'B', unitPrice: 50, quantity: 2 });
    expect(quote.subtotal()).toBe(200); // S2
    expect(quote.total()).toBe(200);

    quote.setTaxEnabled(true);
    expect(quote.total()).toBe(220); // S3

    quote.setTaxPercent(20);
    expect(quote.total()).toBe(240); // S4

    quote.setTaxEnabled(false);
    expect(quote.total()).toBe(200); // S5

    quote.setTaxPercent(30);
    expect(quote.total()).toBe(200); // S6

    quote.remove('A');
    expect(quote.subtotal()).toBe(100); // S7
    expect(quote.total()).toBe(100);

    quote.setTaxEnabled(true);
    expect(quote.total()).toBe(130); // S8

    quote.remove('B');
    expect(quote.subtotal()).toBe(0); // S9
    expect(quote.total()).toBe(0);
  });
});
~~~

Đây là test mang tính **kịch bản**. Nó chứng minh những giá trị cụ thể có thể được người dùng quan sát qua nhiều thao tác nối tiếp; một lỗi ở S4 không thể bị che bởi việc sau đó S5 quay về giá gốc.

### 4.2. Đừng kiểm thử chỉ bằng giá trị cuối

~~~ts
// Yếu: có thể bỏ lỡ những giá trị sai ở giữa.
quote.upsert({ id: 'A', unitPrice: 100, quantity: 1 });
quote.setTaxEnabled(true);
quote.setTaxEnabled(false);

expect(quote.total()).toBe(100);
~~~

Kết quả cuối đúng không chứng minh lần bật thuế đã tính đúng. Nên kiểm tra ở các mốc **chuyển nhánh**, **thay source khi nhánh đang bật**, **thay source khi nhánh đang tắt** và **bật lại nhánh**.

## 5. Kiểm thử invariant: quy tắc phải đúng ở mọi bước

Một **invariant** là tính chất phải được duy trì qua mọi trạng thái hợp lệ, không phụ thuộc chính xác vào chuỗi hành động.

Trong ví dụ `QuoteState`:

- `subtotal() >= 0` khi dữ liệu dòng hàng hợp lệ.
- Nếu thuế tắt: `total() === subtotal()`.
- Nếu thuế bật: `total() === subtotal() + Math.round(subtotal() * taxPercent() / 100)`.
- Không có hai dòng cùng `id` vì `upsert` thay thế dòng đã tồn tại.
- Không có dòng `quantity < 1` do validation.
- Khi xóa item không tồn tại, mảng giữ nguyên identity.

Ta có thể viết helper:

~~~ts
function expectQuoteInvariant(quote: QuoteState): void {
  const lines = quote.lines();

  expect(lines.every(line => line.quantity >= 1)).toBe(true);
  expect(new Set(lines.map(line => line.id)).size)
    .toBe(lines.length);

  const expectedSubtotal = lines.reduce(
    (sum, line) => sum + line.unitPrice * line.quantity,
    0,
  );

  expect(quote.subtotal()).toBe(expectedSubtotal);

  const expectedTotal = quote.taxEnabled()
    ? expectedSubtotal + Math.round(
        expectedSubtotal * quote.taxPercent() / 100,
      )
    : expectedSubtotal;

  expect(quote.total()).toBe(expectedTotal);
}
~~~

Sau **mỗi action** trong chuỗi, gọi `expectQuoteInvariant(quote)`. Khi thêm một chức năng mới như nhập mã giảm giá, invariants giúp phát hiện ảnh hưởng tới toàn bộ quy tắc hiện có.

### 5.1. Kết hợp test kịch bản với invariant

~~~ts
it('giữ invariant qua chuỗi thay đổi', () => {
  const quote = new QuoteState();

  expectQuoteInvariant(quote);

  quote.upsert({ id: 'A', unitPrice: 100, quantity: 1 });
  expectQuoteInvariant(quote);

  quote.setTaxEnabled(true);
  expectQuoteInvariant(quote);

  quote.upsert({ id: 'A', unitPrice: 100, quantity: 3 });
  expectQuoteInvariant(quote);

  quote.setTaxPercent(25);
  expectQuoteInvariant(quote);

  quote.remove('missing');
  expectQuoteInvariant(quote);

  quote.clear();
  expectQuoteInvariant(quote);
});
~~~

Test invariant không thay thế test số cụ thể: nếu helper dùng lại **chính hàm tính bị lỗi** của hệ thống làm oracle, test có thể lặp lại sai lầm. Helper trên **tự tính** tổng từ dữ liệu nguồn nên giảm phụ thuộc vào implementation `computed` cần kiểm tra.

### 5.2. Khi mô hình có số thực

Nếu tiền được lưu bằng số thực hoặc có chính sách làm tròn, cần định nghĩa đơn vị và quy tắc rounding trước khi test. Không nên mặc định dùng `toBe` cho những công thức số thực tích lũy. Có thể dùng đơn vị tiền nhỏ nhất dưới dạng integer, hoặc `toBeCloseTo` khi nghiệp vụ cho phép dung sai.

Trong bài này dùng số nguyên để có kỳ vọng quyết định, giúp tập trung vào sequence testing.

## 6. Kiểm thử bất biến tham chiếu và thao tác no-op

State có thể trả kết quả số đúng mà vẫn mắc lỗi mutate object cũ. Vì vậy, test thêm **identity** và **snapshot trước/sau**.

~~~ts
it('upsert tạo snapshot mới và không sửa snapshot cũ', () => {
  const quote = new QuoteState();

  quote.upsert({ id: 'A', unitPrice: 100, quantity: 1 });
  quote.upsert({ id: 'B', unitPrice: 50, quantity: 1 });

  const before = quote.lines();
  const oldA = before[0];
  const oldB = before[1];

  quote.upsert({ id: 'A', unitPrice: 100, quantity: 3 });

  const after = quote.lines();

  expect(after).not.toBe(before);
  expect(after[0]).not.toBe(oldA);
  expect(after[1]).toBe(oldB);
  expect(before[0].quantity).toBe(1);
  expect(after[0].quantity).toBe(3);
});
~~~

Khi chỉ sửa A, B được giữ lại cùng object reference — một dạng **structural sharing**. Test không bắt buộc clone toàn bộ dữ liệu; nó bảo đảm phần đã thay đổi có bản mới và snapshot cũ còn nguyên.

### 6.1. No-op phải không tạo thay đổi ngoài ý muốn

~~~ts
it('remove id không tồn tại giữ nguyên mảng', () => {
  const quote = new QuoteState();

  quote.upsert({ id: 'A', unitPrice: 100, quantity: 1 });
  const before = quote.lines();

  quote.remove('not-exist');

  expect(quote.lines()).toBe(before);
  expect(quote.subtotal()).toBe(100);
});
~~~

Trả lại cùng mảng trong một no-op giúp tránh invalidation không cần thiết. Nhưng không phải mọi API đều bắt buộc giữ identity khi nội dung không thay đổi; hãy biến điều này thành **hợp đồng có chủ đích** khi test.

### 6.2. Tránh test đụng vào private state

Không nên ép kiểu `as any` để sửa `lineSource` từ bên ngoài rồi khẳng định store hoạt động. Test tốt là test **API công khai** của store. Nếu thật sự cần mô phỏng dữ liệu khởi tạo bất thường, thiết kế factory/constructor injection phù hợp thay vì phá encapsulation chỉ cho test.

## 7. Kiểm thử dependency động và tính lazy của computed

Một `computed` có nhánh điều kiện sẽ có tập dependency thay đổi khi nhánh được thực thi.

Ví dụ:

~~~ts
import { computed, signal } from '@angular/core';

const showDetail = signal(false);
const title = signal('A');
const description = signal('B');

let evaluations = 0;

const label = computed(() => {
  evaluations += 1; // Chỉ dùng để đo trong test.

  return showDetail()
    ? title() + ':' + description()
    : title();
});
~~~

Test nên chứng minh:

1. Chưa đọc `label()` thì hàm có thể chưa chạy.
2. Nhánh đóng **không** đọc `description()`.
3. Nhánh mở bắt đầu theo dõi `description()`.
4. Sau khi đóng lại và đã đọc kết quả của nhánh đóng, `description()` rời tập dependency hiện hành.
5. Đọc đi đọc lại khi state không đổi sử dụng cache.

~~~ts
it('đổi dependency theo chuỗi mở/đóng', () => {
  expect(evaluations).toBe(0);

  expect(label()).toBe('A');
  expect(evaluations).toBe(1);

  expect(label()).toBe('A');
  expect(evaluations).toBe(1); // Memoized.

  description.set('C');
  expect(label()).toBe('A');
  expect(evaluations).toBe(1); // Nhánh false không đọc description.

  showDetail.set(true);
  expect(label()).toBe('A:C');
  expect(evaluations).toBe(2);

  description.set('D');
  expect(label()).toBe('A:D');
  expect(evaluations).toBe(3);

  showDetail.set(false);
  expect(label()).toBe('A');
  expect(evaluations).toBe(4);

  description.set('E');
  expect(label()).toBe('A');
  expect(evaluations).toBe(4);
});
~~~

Trong code thực, nên **khởi tạo các Signal bên trong từng `it` hoặc helper fixture** để tránh kết quả test phụ thuộc vào thứ tự chạy test khác. Mẫu phía trên được trình bày liền với khai báo để dễ thấy quan hệ; trong test suite hãy đặt khai báo ngay trong test/hàm tạo fixture.

### 7.1. Tại sao phải đọc lại sau khi đổi nhánh?

`computed` là lazy. Khi gọi `showDetail.set(false)`, phép tính mới **không nhất thiết được chạy ngay**. Nếu test lập tức thay `description` rồi suy luận về dependency mà không hề đọc lại `label()`, có thể vô tình kiểm tra một trạng thái cache chưa được đánh giá lại.

Để kiểm tra “description không còn được theo dõi ở nhánh đóng”, hãy:

1. Chuyển `showDetail` thành false.
2. Đọc `label()` để nhánh false được thực thi.
3. Thay `description`.
4. Đọc `label()` rồi kiểm tra không tăng `evaluations`.

Đây là kiểm thử dựa trên **hành vi công khai và điểm quan sát rõ ràng**, thay vì dựa vào chi tiết scheduler nội bộ.

### 7.2. Đừng nhầm giá trị không đổi với hàm không chạy

Nếu một dependency có thể đổi nhưng công thức cuối vẫn trả cùng số, `computed` có thể được đánh giá lại để xác định kết quả. Khi chỉ assert `total()` bằng cùng số, chưa biết cache đã bị tính lại hay chưa.

Nếu cần bảo vệ hiệu năng do một nhánh không phụ thuộc vào nguồn phụ, dùng bộ đếm như trên. Tuy nhiên, không gắn logic sản phẩm vào bộ đếm đánh giá; `computed` không phải một công cụ đếm event.

## 8. Kiểm thử linkedSignal: lựa chọn thủ công và reset theo nguồn

`linkedSignal` đặc biệt phù hợp với state có **giá trị mặc định phụ thuộc dữ liệu nguồn nhưng người dùng vẫn có thể ghi đè**. Một dropdown ví dụ:

- Khi danh sách rỗng, lựa chọn bằng `null`.
- Khi có option đầu tiên, chọn option đầu.
- Người dùng được chọn thủ công một option hợp lệ.
- Nếu danh sách cập nhật nhưng lựa chọn còn hợp lệ, **giữ lựa chọn**.
- Nếu lựa chọn không còn trong danh sách, chọn option đầu tiên mới; nếu danh sách rỗng, reset `null`.
- Không cho API chọn một ID ngoài danh sách hợp lệ.

### 8.1. Store lựa chọn có quy tắc

~~~ts
import { computed, linkedSignal, signal } from '@angular/core';

interface Option {
  readonly id: string;
  readonly label: string;
}

export class OptionSelection {
  private readonly optionSource = signal<readonly Option[]>([]);

  readonly options = this.optionSource.asReadonly();

  private readonly selectedSource = linkedSignal({
    source: this.optionSource,
    computation: (options, previous) => {
      const oldId = previous?.value;

      if (
        oldId != null &&
        options.some(option => option.id === oldId)
      ) {
        return oldId;
      }

      return options[0]?.id ?? null;
    },
  });

  readonly selectedId = this.selectedSource.asReadonly();

  readonly selectedOption = computed(() => {
    const id = this.selectedId();

    if (id === null) {
      return null;
    }

    return this.options().find(option => option.id === id) ?? null;
  });

  setOptions(next: readonly Option[]): void {
    // Tạo bản sao mảng và object để không chia sẻ mutable data đầu vào.
    this.optionSource.set(next.map(option => ({ ...option })));
  }

  choose(id: string): void {
    if (this.options().some(option => option.id === id)) {
      this.selectedSource.set(id);
    }
  }
}
~~~

`selectedSource` là WritableSignal từ `linkedSignal` và có thể `set` trong method `choose`. `selectedId` được công khai dưới dạng Signal chỉ đọc để consumer không bypass validation.

Trong computation, `previous?.value` cho phép giữ giá trị do người dùng chọn **nếu nó còn hợp lệ khi nguồn options thay đổi**. Đây là behavior khác với `computed(() => options()[0])`, vốn không cho phép người dùng chọn khác và không nhớ lựa chọn thủ công.

### 8.2. Ma trận chuỗi lựa chọn

| Bước | Hành động | Options | Selected ID kỳ vọng |
| --- | --- | --- | --- |
| L0 | Khởi tạo | `[]` | `null` |
| L1 | Nạp `A, B` | `[A, B]` | `A` |
| L2 | Người dùng chọn `B` | `[A, B]` | `B` |
| L3 | Thay danh sách thành `B, C` | `[B, C]` | `B` (giữ lại) |
| L4 | Thay danh sách thành `C` | `[C]` | `C` (reset) |
| L5 | Thay danh sách thành `[]` | `[]` | `null` |
| L6 | Thay danh sách thành `D, E` | `[D, E]` | `D` |
| L7 | Thử chọn `unknown` | `[D, E]` | `D` (bỏ qua ID sai) |

### 8.3. Test toàn bộ chuỗi

~~~ts
it('giữ hoặc reset lựa chọn sau nhiều lần đổi options', () => {
  const selection = new OptionSelection();

  expect(selection.selectedId()).toBeNull(); // L0
  expect(selection.selectedOption()).toBeNull();

  selection.setOptions([
    { id: 'A', label: 'Option A' },
    { id: 'B', label: 'Option B' },
  ]);

  expect(selection.selectedId()).toBe('A'); // L1

  selection.choose('B');
  expect(selection.selectedId()).toBe('B'); // L2

  selection.setOptions([
    { id: 'B', label: 'B mới' },
    { id: 'C', label: 'Option C' },
  ]);

  expect(selection.selectedId()).toBe('B'); // L3
  expect(selection.selectedOption()?.label).toBe('B mới');

  selection.setOptions([
    { id: 'C', label: 'Option C' },
  ]);

  expect(selection.selectedId()).toBe('C'); // L4

  selection.setOptions([]);
  expect(selection.selectedId()).toBeNull(); // L5
  expect(selection.selectedOption()).toBeNull();

  selection.setOptions([
    { id: 'D', label: 'Option D' },
    { id: 'E', label: 'Option E' },
  ]);

  expect(selection.selectedId()).toBe('D'); // L6

  selection.choose('unknown');
  expect(selection.selectedId()).toBe('D'); // L7
});
~~~

Test này bao gồm cả **đổi dữ liệu nhưng giữ ID**, **xóa ID đang chọn**, **danh sách rỗng**, **mở lại sau rỗng** và **chặn lựa chọn không hợp lệ**. Chỉ kiểm tra “khởi tạo thì chọn phần tử đầu” là chưa đủ cho hợp đồng linked state.

### 8.4. Cẩn trọng với nguồn options đổi nhưng giá trị vẫn hợp lệ

Ở L3, ID được chọn vẫn là `B` nhưng object label của B đổi từ `Option B` sang `B mới`. `selectedOption` là `computed` đọc cả `selectedId` và `options` khi có selection, nên nó phải lấy **object B mới nhất** từ options mới. Chỉ kiểm tra ID không đổi có thể bỏ sót lỗi “giữ object cũ trong state”.

Test `selectedOption()?.label` vì vậy quan trọng không kém test `selectedId()`.

### 8.5. Test invariant của selection

~~~ts
function expectValidSelection(selection: OptionSelection): void {
  const id = selection.selectedId();
  const options = selection.options();

  if (options.length === 0) {
    expect(id).toBeNull();
    expect(selection.selectedOption()).toBeNull();
    return;
  }

  expect(id).not.toBeNull();
  expect(options.some(option => option.id === id)).toBe(true);
  expect(selection.selectedOption()?.id).toBe(id);
}
~~~

Gọi helper này sau mỗi thao tác trong sequence. Điều kiện “mọi options đều có ID duy nhất” là một giả định dữ liệu đầu vào; nếu sản phẩm có thể nhận duplicate ID, cần thêm validation hoặc chính sách lựa chọn rõ ràng.

## 9. Chuyển chuỗi test thành bảng dữ liệu

Khi có nhiều hành động liên tiếp, việc viết các lệnh `expect` thủ công dễ dài và bỏ sót checkpoint. Có thể định nghĩa một **bảng bước có kiểu**, rồi phát từng action và kiểm tra kỳ vọng.

~~~ts
type QuoteAction =
  | { type: 'upsert'; line: QuoteLine }
  | { type: 'remove'; id: string }
  | { type: 'tax-enabled'; value: boolean }
  | { type: 'tax-percent'; value: number }
  | { type: 'clear' };

function dispatchQuote(
  quote: QuoteState,
  action: QuoteAction,
): void {
  switch (action.type) {
    case 'upsert':
      quote.upsert(action.line);
      break;
    case 'remove':
      quote.remove(action.id);
      break;
    case 'tax-enabled':
      quote.setTaxEnabled(action.value);
      break;
    case 'tax-percent':
      quote.setTaxPercent(action.value);
      break;
    case 'clear':
      quote.clear();
      break;
  }
}
~~~

Bảng test:

~~~ts
const steps: readonly {
  action: QuoteAction;
  subtotal: number;
  total: number;
}[] = [
  {
    action: {
      type: 'upsert',
      line: { id: 'A', unitPrice: 100, quantity: 1 },
    },
    subtotal: 100,
    total: 100,
  },
  {
    action: { type: 'tax-enabled', value: true },
    subtotal: 100,
    total: 110,
  },
  {
    action: { type: 'tax-percent', value: 25 },
    subtotal: 100,
    total: 125,
  },
  {
    action: { type: 'remove', id: 'A' },
    subtotal: 0,
    total: 0,
  },
];

it('đúng sau mỗi bước trong bảng', () => {
  const quote = new QuoteState();

  for (const step of steps) {
    dispatchQuote(quote, step.action);

    expect(quote.subtotal()).toBe(step.subtotal);
    expect(quote.total()).toBe(step.total);
    expectQuoteInvariant(quote);
  }
});
~~~

Cách này có ba lợi ích: thứ tự hành động hiển thị rõ, mỗi bước có oracle độc lập và các invariant được kiểm tra nhất quán.

### 9.1. Ghi nhãn step để dễ chẩn đoán lỗi

Trong bộ test lớn, nên thêm `name`/`stepId` cho từng bước rồi sử dụng thông báo khi assert. Nếu fail ở bước “tắt thuế sau khi đổi mức”, lỗi sẽ dễ tìm hơn so với một assertion không biết đang ở state nào.

Không nhất thiết cần framework chuyên dụng để kiểm thử sequence: một mảng action có kiểu và vòng `for` đã đủ cho nhiều bài toán.

## 10. Kiểm thử theo mô hình tham chiếu thay vì tự tính toàn bộ kỳ vọng

Với nhiều chuỗi dài, có thể xây một **mô hình tham chiếu thuần** (*reference model*) đơn giản hơn implementation Signals. Test sẽ phát cùng action lên mô hình và store, rồi so sánh kết quả.

~~~ts
interface QuoteModel {
  lines: readonly QuoteLine[];
  taxEnabled: boolean;
  taxPercent: number;
}

function stepModel(
  model: QuoteModel,
  action: QuoteAction,
): QuoteModel {
  switch (action.type) {
    case 'upsert':
      return {
        ...model,
        lines: [
          ...model.lines.filter(line => line.id !== action.line.id),
          { ...action.line },
        ],
      };

    case 'remove':
      return {
        ...model,
        lines: model.lines.filter(line => line.id !== action.id),
      };

    case 'tax-enabled':
      return { ...model, taxEnabled: action.value };

    case 'tax-percent':
      return { ...model, taxPercent: action.value };

    case 'clear':
      return { ...model, lines: [] };
  }
}

function expectedTotal(model: QuoteModel): number {
  const subtotal = model.lines.reduce(
    (sum, line) => sum + line.unitPrice * line.quantity,
    0,
  );

  return model.taxEnabled
    ? subtotal + Math.round(
        subtotal * model.taxPercent / 100,
      )
    : subtotal;
}
~~~

Sau đó:

~~~ts
it('so khớp với mô hình qua chuỗi action', () => {
  const quote = new QuoteState();

  let model: QuoteModel = {
    lines: [],
    taxEnabled: false,
    taxPercent: 10,
  };

  const actions: readonly QuoteAction[] = [
    {
      type: 'upsert',
      line: { id: 'A', unitPrice: 100, quantity: 1 },
    },
    {
      type: 'upsert',
      line: { id: 'B', unitPrice: 50, quantity: 2 },
    },
    { type: 'tax-enabled', value: true },
    { type: 'tax-percent', value: 20 },
    { type: 'remove', id: 'A' },
    { type: 'clear' },
  ];

  for (const action of actions) {
    model = stepModel(model, action);
    dispatchQuote(quote, action);

    expect(quote.total()).toBe(expectedTotal(model));
    expectQuoteInvariant(quote);
  }
});
~~~

**Giới hạn của oracle:** Nếu mô hình tham chiếu sao chép nguyên cùng một thuật toán hoặc bug của implementation, hai bên vẫn có thể “cùng sai”. Vì vậy, với kịch bản trọng yếu, giữ thêm **test bảng có kết quả tính tay** như mục 4 để kiểm chứng độc lập.

### 10.1. Test theo hoán vị thứ tự

Một số thao tác có thể giao hoán, một số không:

- “Đặt thuế = 20%” và “thêm dòng A” cho **giá trị cuối** như nhau nếu tổng dựa trên state hiện tại.
- “Xóa A” rồi “thêm A” **không** giống “thêm A” rồi “xóa A”.
- “Chọn B” rồi “xóa B khỏi options” phải fallback; đảo thứ tự có thể dẫn đến policy khác.

Đừng áp một giả định “mọi action đổi thứ tự vẫn cho cùng kết quả” lên toàn bộ store. Xác định **những cặp thao tác thực sự được kỳ vọng giao hoán** rồi viết test riêng.

## 11. Kiểm thử component Angular: giá trị dẫn xuất có xuất hiện trên DOM?

Test Signals thuần là nhanh và trực tiếp. Nhưng Angular template có thể có điều kiện hiển thị, đường dữ liệu `OnPush` và trạng thái UI. Ta cần một test kiểm tra trải nghiệm người dùng.

### 11.1. Component mẫu

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-quote-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [QuoteState],
  template: `
    <h2>Báo giá</h2>

    <p data-testid="subtotal">
      Tạm tính: {{ quote.subtotal() }}
    </p>
    <p data-testid="total">
      Thành tiền: {{ quote.total() }}
    </p>

    <button type="button" (click)="add()">
      Thêm sản phẩm A
    </button>
    <button
      type="button"
      (click)="quote.setTaxEnabled(!quote.taxEnabled())"
    >
      Bật/tắt thuế
    </button>
  `,
})
export class QuotePanelComponent {
  readonly quote = inject(QuoteState);

  add(): void {
    const previous = this.quote.lines().find(
      line => line.id === 'A',
    );

    this.quote.upsert({
      id: 'A',
      unitPrice: 100,
      quantity: (previous?.quantity ?? 0) + 1,
    });
  }
}
~~~

Ở đây `QuoteState` được cung cấp tại **component** để mỗi instance của panel có state riêng. Angular sẽ inject instance tại component injector. Đây là class không bắt buộc gắn `@Injectable` vì không yêu cầu dependency trong constructor; nếu sau này store inject service khác, cần cung cấp metadata phù hợp.

### 11.2. Test render qua nhiều thao tác

~~~ts
import { TestBed } from '@angular/core/testing';

it('DOM phản ánh chuỗi cập nhật state dẫn xuất', () => {
  TestBed.configureTestingModule({
    imports: [QuotePanelComponent],
  });

  const fixture = TestBed.createComponent(QuotePanelComponent);
  const component = fixture.componentInstance;

  const text = () => fixture.nativeElement.textContent as string;

  fixture.detectChanges();
  expect(text()).toContain('Thành tiền: 0');

  component.add();
  fixture.detectChanges();
  expect(text()).toContain('Thành tiền: 100');

  component.add();
  fixture.detectChanges();
  expect(text()).toContain('Thành tiền: 200');

  component.quote.setTaxEnabled(true);
  fixture.detectChanges();
  expect(text()).toContain('Thành tiền: 220');

  component.quote.setTaxPercent(25);
  fixture.detectChanges();
  expect(text()).toContain('Thành tiền: 250');

  component.quote.setTaxEnabled(false);
  fixture.detectChanges();
  expect(text()).toContain('Thành tiền: 200');

  fixture.destroy();
});
~~~

Test này xác minh giá trị **được render ra template**. Nó không cần assert số lần Angular gọi change detection. `detectChanges()` là điểm quan sát rõ ràng sau mỗi thao tác trong môi trường TestBed.

### 11.3. Hai component instance không được dùng nhầm state

Vì `providers: [QuoteState]` được đặt ở component, tạo hai fixture:

~~~ts
const first = TestBed.createComponent(QuotePanelComponent);
const second = TestBed.createComponent(QuotePanelComponent);

first.componentInstance.add();

expect(first.componentInstance.quote.total()).toBe(100);
expect(second.componentInstance.quote.total()).toBe(0);

first.destroy();
second.destroy();
~~~

Nếu store vô tình được dùng như singleton root, test cách ly sẽ phát hiện instance thứ hai bị ảnh hưởng. Đối với ứng dụng có state chung theo chủ đích, kỳ vọng phải được thiết kế tương ứng; không mặc định mọi store đều phải cô lập.

## 12. Tách phép tính đồng bộ khỏi luồng kết quả bất đồng bộ

Trong chương trình Angular thực tế, state nguồn có thể đến từ HTTP hoặc một Observable. `computed` đọc **giá trị Signal hiện tại**, nhưng nó **không tự điều phối** thứ tự response HTTP.

Ví dụ người dùng yêu cầu dữ liệu cho hai bộ lọc:

~~~text
T0: tìm "angular"  -> Request A bắt đầu
T1: tìm "rxjs"     -> Request B bắt đầu
T2: B trả về       -> UI nên hiển thị kết quả "rxjs"
T3: A trả về muộn  -> UI không được quay về "angular"
~~~

Nếu mỗi HTTP `subscribe` độc lập rồi `products.set(response)`, dữ liệu A đến muộn có thể ghi đè B. Việc có `computed(() => products().length)` không sửa được race này: computed sẽ tính đúng số lượng **theo state nguồn đang bị ghi sai**.

### 12.1. Chọn `switchMap` khi chỉ cần request mới nhất

~~~ts
import { HttpClient } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  map,
  of,
  startWith,
  Subject,
  switchMap,
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; items: Product[] }
  | { kind: 'error'; query: string };

@Component({
  selector: 'app-search-sequence',
  standalone: true,
  template: `
    @switch (state().kind) {
      @case ('idle') {
        <p>Chưa tìm kiếm.</p>
      }
      @case ('loading') {
        <p>Đang tìm...</p>
      }
      @case ('ready') {
        <p>Đã có kết quả.</p>
      }
      @case ('error') {
        <p role="alert">Không tải được kết quả.</p>
      }
    }
    <p>Số kết quả: {{ resultCount() }}</p>
  `,
})
export class SearchSequenceComponent {
  private readonly http = inject(HttpClient);
  private readonly searches = new Subject<string>();

  readonly state = toSignal(
    this.searches.pipe(
      switchMap(query =>
        this.http.get<Product[]>('/api/search', {
          params: { q: query },
        }).pipe(
          map((items): SearchState => ({
            kind: 'ready',
            query,
            items,
          })),
          catchError(() => of<SearchState>({
            kind: 'error',
            query,
          })),
          startWith({ kind: 'loading' as const, query }),
        ),
      ),
    ),
    { initialValue: { kind: 'idle' } as SearchState },
  );

  readonly resultCount = computed(() => {
    const current = this.state();

    return current.kind === 'ready'
      ? current.items.length
      : 0;
  });

  search(query: string): void {
    this.searches.next(query.trim());
  }
}
~~~

Ví dụ giả định ứng dụng đã cấu hình `provideHttpClient()` và API `GET /api/search?q=...` trả `Product[]`. `toSignal` subscribe vào pipeline trong injection context; vì vậy các lần `search(...)` về sau có người nhận. `catchError` nằm trong HTTP inner để lỗi một lần không làm ngừng nguồn `searches`.

`resultCount` là `computed` đọc **state hiện tại từ `toSignal`**. Nó chỉ quan tâm tới `items` khi state là `ready`; với `idle/loading/error`, trả 0. Đây là một giá trị dẫn xuất đồng bộ trên đầu một luồng bất đồng bộ.

### 12.2. Test sequence bằng `HttpTestingController`

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

it('response cũ không ghi đè trạng thái mới', () => {
  TestBed.configureTestingModule({
    imports: [SearchSequenceComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(SearchSequenceComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  expect(component.state().kind).toBe('idle');

  component.search('angular');

  const oldRequest = http.expectOne(req =>
    req.url === '/api/search' &&
    req.params.get('q') === 'angular',
  );

  expect(component.state().kind).toBe('loading');

  component.search('rxjs');

  expect(oldRequest.cancelled).toBe(true);

  const latestRequest = http.expectOne(req =>
    req.url === '/api/search' &&
    req.params.get('q') === 'rxjs',
  );

  latestRequest.flush([
    { id: '1', name: 'RxJS' },
    { id: '2', name: 'NgRx' },
  ]);

  expect(component.state().kind).toBe('ready');
  expect(component.resultCount()).toBe(2);

  http.verify();
  fixture.destroy();
});
~~~

Test này kiểm tra **một chuỗi hai request chồng nhau**, không chỉ response cuối. Vì `switchMap` hủy đăng ký request cũ khi request mới đến, `oldRequest.cancelled` cho biết phía Angular testing đã thấy việc hủy.

**Quan trọng:** `switchMap` thích hợp với tác vụ **đọc chỉ cần kết quả mới nhất**. Nó không bảo đảm server đã hủy công việc, và không nên được áp dụng mặc định cho thanh toán hoặc lệnh lưu cần xử lý mọi lần. Với lệnh ghi, dùng `concatMap`/`exhaustMap`/`mergeMap` theo hợp đồng và idempotency phía server.

### 12.3. Test lỗi rồi phục hồi

Một chuỗi khác cần kiểm tra:

1. `search('a')` → loading.
2. API trả `503` → error.
3. `search('b')` → loading.
4. API trả dữ liệu → ready, `resultCount` cập nhật.

Nếu đặt `catchError` **ngoài `switchMap`** rồi trả một Observable hoàn tất, pipeline có thể ngừng nghe `searches` sau lỗi đầu. Test chuỗi này sẽ phát hiện màn hình không thể phục hồi.

~~~ts
component.search('a');

const failed = http.expectOne(req =>
  req.params.get('q') === 'a',
);

failed.flush('Server error', {
  status: 503,
  statusText: 'Service Unavailable',
});

expect(component.state().kind).toBe('error');

component.search('b');

const recovered = http.expectOne(req =>
  req.params.get('q') === 'b',
);

recovered.flush([{ id: 'b', name: 'Sản phẩm B' }]);

expect(component.state().kind).toBe('ready');
expect(component.resultCount()).toBe(1);
~~~

Đây là **đoạn của một test độc lập**: cần tạo `TestBed`, `fixture`, `component` và `http` riêng như test trước. Không chạy nó nối vào fixture đã destroy.

## 13. Đồng bộ hóa test với Angular: khi nào cần chờ?

Có ba trường hợp cần phân biệt:

| Nguồn/cơ chế | Test thường cần gì? | Lưu ý |
| --- | --- | --- |
| `signal.set` / `signal.update` + đọc `computed()` trực tiếp | Thường assert **đồng bộ** ngay sau action | Hàm tính được đánh giá khi đọc; không cần timer |
| Component template đọc Signal | `fixture.detectChanges()` ở điểm quan sát | Test nội dung DOM, không số lượt CD nội bộ |
| `toObservable`, effect, HTTP, timer, debounce | Cần điều khiển emission và/hoặc ổn định Angular | Không đoán thứ tự microtask/timer; dùng API test phù hợp |

### 13.1. Đừng dùng `setTimeout` thật để “chờ computed”

~~~ts
// Không cần và khiến test chậm, dễ flaky:
source.set(10);
setTimeout(() => {
  expect(derived()).toBe(20);
}, 1000);
~~~

Với `computed` thuần, đọc `derived()` sau khi `source.set(...)` là đủ để lấy giá trị đồng bộ mới nhất. Sự bất đồng bộ nằm ở **effect, Observable bridge hoặc API I/O**, không phải ở công thức computed đồng bộ.

### 13.2. Khi kết hợp `toObservable`

`toObservable(signal)` dùng cơ chế effect của Angular. Nhiều lần `set` liên tiếp có thể được **coalesce** thành emission của trạng thái đã ổn định thay vì một emission cho từng lần set.

Ví dụ:

~~~ts
query.set('a');
query.set('ab');
query.set('abc');
~~~

Một test không nên mặc định nhận **ba HTTP request**, trừ khi thiết kế thực sự dùng nguồn event đảm bảo từng lần. Với UX “tìm theo giá trị cuối”, việc gộp trạng thái là chấp nhận được; với UX “xử lý mọi command”, dùng nguồn event riêng, chẳng hạn `Subject` hoặc NgRx action.

Khi viết test tích hợp, dùng `HttpTestingController` để phát response chủ động và dùng cơ chế ổn định `fixture.whenStable()`/`detectChanges()` tương ứng với cơ chế Angular hiện hành. Tránh `setTimeout(1000)` ngoài ý muốn khiến test phụ thuộc tốc độ máy chạy.

### 13.3. Khi có nhiều state update trong cùng một tick

Một sequence có thể thay nhiều source rồi chỉ đọc derived cuối:

~~~ts
const first = signal(1);
const second = signal(2);
const sum = computed(() => first() + second());

first.set(10);
second.set(20);

expect(sum()).toBe(30);
~~~

Test này kiểm tra **trạng thái cuối sau nhóm cập nhật**. Nếu yêu cầu phải kiểm tra cả state trung gian 12 sau khi đổi `first`, hãy đọc `sum()` **giữa hai lần set**. Chính **vị trí checkpoint** quyết định những trạng thái nào thực sự được quan sát.

## 14. Các phản ví dụ cần đưa vào bộ test

### 14.1. Mutation tại chỗ che cập nhật

~~~ts
const list = signal([{ id: 'A', quantity: 1 }]);
const count = computed(() =>
  list().reduce((sum, item) => sum + item.quantity, 0),
);

expect(count()).toBe(1);

list()[0].quantity = 2; // Sai: sửa object bên trong.

expect(count()).toBe(1); // Cache có thể vẫn là giá trị cũ.
~~~

Đoạn này minh họa **lỗi thiết kế**, không phải hành vi cần giữ. Bài test chính thức nên kiểm tra **method public tạo snapshot mới**, như mục 6, và tránh mutate object đang được Signal giữ.

### 14.2. Chỉ kiểm tra selected ID, bỏ qua object hiện tại

Một `linkedSignal` có thể giữ `selectedId='B'` khi options thay đổi, nhưng object B được tải lại có label mới. Nếu implementation giữ **object B cũ** thay vì dẫn xuất `selectedOption` từ options hiện tại, UI có thể hiển thị dữ liệu cũ. Cần assert cả ID và thuộc tính của `selectedOption` ở L3.

### 14.3. Dùng effect để copy derived state

~~~ts
// Anti-pattern nếu chỉ muốn tổng = số lượng * giá:
effect(() => {
  totalWritable.set(quantity() * price());
});
~~~

Một test đơn giản có thể thấy dữ liệu cuối đúng sau khi Angular chạy effect, nhưng nó tạo thêm một state có thể lệch trong lúc chờ effect. Với giá trị thuần, hãy dùng:

~~~ts
const total = computed(() => quantity() * price());
~~~

### 14.4. Chỉ thử một thứ tự action

Một bug có thể chỉ xuất hiện khi:

- Thuế đổi **khi đang tắt**, rồi được bật lại.
- Lựa chọn biến mất **sau khi** người dùng chọn thủ công.
- Request A bị chậm, B trả trước.
- Danh sách được reset rồi tải lại.
- Một action no-op diễn ra giữa hai update có ý nghĩa.

Để có coverage tốt, chọn các chuỗi đại diện cho **ranh giới và lần chuyển trạng thái** chứ không chỉ nhân số lượng bước một cách ngẫu nhiên.

### 14.5. Đếm effect chạy thay cho giá trị dẫn xuất

`effect` có lifecycle và lịch thực thi khác với `computed`. Nếu test cố khẳng định “mỗi `set` đều làm effect chạy một lần tức thì”, nó có thể sai vì các cập nhật được batch hoặc effect được scheduling. Khi kiểm tra công thức dẫn xuất, **đọc `computed()` trực tiếp**; khi kiểm tra side effect, dùng test riêng phù hợp với cơ chế effect của Angular.

## 15. Liên hệ với NgRx và kiểm thử chuỗi reducer

NgRx cũng tổ chức **giá trị dẫn xuất** qua selector, nhưng state được cập nhật bởi reducer xử lý action. Tư duy test theo chuỗi tương tự:

~~~text
Action A -> Reducer -> State S1 -> Selector output V1
Action B -> Reducer -> State S2 -> Selector output V2
Action C -> Reducer -> State S3 -> Selector output V3
~~~

Khi một feature có nhiều nguồn state và luồng event dùng chung, có thể:

- Test **reducer** theo bảng action/state.
- Test **selector** với nhiều trạng thái đầu vào đại diện.
- Test **effect** với các action và response HTTP theo thời gian.
- Test **component** xác nhận render state sau những bước quan trọng.

Angular `computed` tương ứng về vai trò **suy diễn dữ liệu** với selector, nhưng không nên đồng nhất cơ chế cache và dependency của hai hệ thống. Các bài test cần dựa vào **API và hợp đồng hành vi công khai** của công cụ đang dùng.

### 15.1. Vì sao không dùng một test để chứng minh tất cả?

Một integration test đầy đủ từ click tới HTTP và DOM thường chậm và khó chẩn đoán. Với logic tính tổng giỏ hàng, unit test `QuoteState` sẽ chính xác hơn. Với race A/B, test `HttpTestingController` là cần thiết. Với lựa chọn UI, test `linkedSignal` theo chuỗi có thể đủ nếu rendering là cơ chế đơn giản.

Chiến lược tốt là **nhiều test nhỏ kiểm tra những bất biến rõ ràng**, cộng một vài kịch bản end-to-end quan trọng cho hành vi người dùng.

## 16. Checklist khi thiết kế bộ kiểm thử sequence

| Câu hỏi | Điều cần kiểm |
| --- | --- |
| **State nguồn ban đầu là gì?** | Không bỏ qua empty/null/zero |
| **Các action có ý nghĩa nào?** | Thêm, sửa, xóa, reset, bật/tắt, chọn, nạp lại |
| **Trạng thái trung gian nào được người dùng nhìn thấy?** | Checkpoint sau những bước quan trọng |
| **Derived value đúng theo công thức độc lập không?** | Dùng giá trị tính tay hoặc oracle riêng |
| **Invariant nào luôn phải đúng?** | Không trùng ID, quantity hợp lệ, selection hợp lệ |
| **Thay đổi ở nhánh không hoạt động có làm tính lại không?** | Test `computed` dependency động bằng bộ đếm |
| **Đổi nhánh rồi trở lại thì sao?** | Kiểm tra dependency cũ được loại bỏ và dữ liệu mới nhất được đọc |
| **Dữ liệu cũ có bị mutate không?** | So sánh snapshot và object identity |
| **Linked state có giữ override còn hợp lệ không?** | Chuỗi chọn → đổi nguồn → giữ/reset |
| **Nguồn dữ liệu rỗng rồi có lại thì sao?** | Reset null rồi chọn mặc định mới |
| **Tác vụ HTTP có thể về sai thứ tự không?** | Test hủy/ignore response cũ bằng concurrency operator |
| **Test có phụ thuộc thời gian thực không?** | Ưu tiên TestBed, HttpTestingController, TestScheduler |
| **Test có phụ thuộc implementation nội bộ không?** | Assert giá trị/hợp đồng, không đo số lượt CD không được bảo đảm |
| **Test có chạy độc lập không?** | Khởi tạo store/Signal/fixture mới cho từng ca |

### Một bộ test tối thiểu nên có

1. Chuỗi tổng tiền **add → enableTax → changeTax → disableTax → enableTax → remove**.
2. Chuỗi dependency **nhánh A → đổi nguồn chỉ của B → vào B → trở lại A**.
3. Chuỗi linked selection **empty → nạp options → chọn tay → options còn id → options mất id → empty**.
4. Test immutable update giữ snapshot cũ, và no-op không tạo thay đổi ngoài ý muốn.
5. Component test render sau ít nhất ba bước thay state.
6. HTTP test hai request chồng nhau và một ca lỗi rồi phục hồi nếu feature có async.

Đây là một baseline có ý nghĩa cho bài toán state dẫn xuất; hệ thống có thêm quyền truy cập, phân trang, cache hoặc thao tác ghi cần những chuỗi bổ sung theo rủi ro thực tế.

## 17. Bài tập thực hành

**Bài 1 — Lập bảng kỳ vọng.** Một giỏ hàng có A: giá 80, số lượng 2; B: giá 40, số lượng 1. Thuế ban đầu tắt, mức thuế 10%. Theo thứ tự: bật thuế, đổi mức thành 25%, tắt thuế, xóa B, bật thuế. Hãy lập bảng `subtotal` và `total` sau từng bước, rồi viết test với `QuoteState`.

**Bài 2 — Dependency động.** Cho `computed(() => expanded() ? title() + description() : title())`. Viết chuỗi gồm: đọc khi false, đổi description, bật expanded, đổi description lần nữa, tắt expanded, đổi description lần cuối. Dùng biến đếm để chỉ ra lần nào computed phải được đánh giá lại khi được đọc.

**Bài 3 — linkedSignal.** Danh sách ban đầu `[A, B, C]`, lựa chọn mặc định A. Người dùng chọn C, sau đó danh sách đổi thành `[B, C]`, rồi thành `[A, B]`, rồi thành `[]`, cuối cùng thành `[D]`. Dự đoán `selectedId` sau từng bước theo chính sách “giữ nếu còn hợp lệ, nếu không chọn phần tử đầu, rỗng thì null”.

**Bài 4 — Invariant và identity.** Viết test cho method `remove('missing')`: nó phải giữ nguyên mảng nếu ID không tồn tại. Viết test khác cho `upsert` sửa A nhưng không mutate snapshot trước đó, đồng thời giữ nguyên object B không đổi.

**Bài 5 — Chuyển trạng thái HTTP.** Người dùng tìm `angular` rồi `rxjs`. Request `rxjs` trả trước, `angular` trả sau. Chọn cách tổ chức stream để UI chỉ giữ request mới. Viết các assertion cho trạng thái loading, hủy request cũ và `resultCount` sau response mới.

**Bài 6 — Thiết kế oracle.** Viết một `stepModel` thuần với các action `add`, `remove`, `setTaxPercent`, `enableTax`. So sánh store và mô hình sau mọi action. Giải thích tại sao vẫn cần một vài test kỳ vọng được tính tay.

**Bài 7 — Test UX.** Dựng component Angular `OnPush` có hai nút tăng/giảm số lượng. Viết TestBed test sau mỗi lần bấm để xác nhận template không hiển thị dữ liệu cũ, và chỉ dùng `fixture.detectChanges()` ở điểm quan sát.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Subtotal ban đầu `80 × 2 + 40 = 200`; thuế 10% → total **220**; thuế 25% → **250**; tắt thuế → **200**; xóa B → subtotal **160**, total **160**; bật lại 25% → total **200**.
2. Nhánh false chỉ đọc `expanded` và `title`, nên đổi description không cần đánh giá lại. Bật true làm description trở thành dependency; đổi description khi true làm giá trị mới cần tính; tắt false và đọc lại sẽ loại description khỏi dependency hiện hành.
3. Ban đầu A; chọn C → C; options [B,C] → C; options [A,B] → A; options [] → null; options [D] → D.
4. No-op phải giữ `after === before`; sửa A làm mảng và object A mới, nhưng `before.A` giữ giá trị cũ; B không đổi giữ cùng reference.
5. Dùng `switchMap` cho GET chỉ lấy kết quả mới nhất. Trong test, sau khi phát truy vấn mới, request cũ có thể có `cancelled === true`; response mới đưa UI sang ready và `resultCount` tính từ items mới.
6. Oracle nên dùng công thức rõ và hàm biến đổi độc lập. Nếu oracle lặp lại cùng một bug logic với store, hai bên có thể cùng sai; test bảng tính tay bảo vệ điểm đó.
7. Dùng `TestBed.createComponent`, kích hoạt hành động, `fixture.detectChanges()` rồi assert DOM ở mỗi mốc. Không dùng số lượt change detection như hợp đồng cần test.

</details>

## Ghi nhớ

- **Kiểm thử giá trị dẫn xuất phải kiểm tra chuỗi trạng thái**, không chỉ một snapshot đúng.
- **`computed` lazy và memoized**; đọc tại các checkpoint đã định nghĩa để kiểm tra giá trị và dependency động.
- **Đổi nhánh có thể thêm/bỏ dependency**; test cả nguồn ở nhánh không hoạt động và lúc quay lại nhánh có sử dụng nó.
- **`linkedSignal` có state có thể ghi**, nên cần test lựa chọn thủ công, giữ khi còn hợp lệ, reset khi nguồn thay đổi và trường hợp danh sách rỗng.
- **Invariant và model-based test** mở rộng coverage qua nhiều action, nhưng phải giữ thêm các kịch bản kỳ vọng tính tay để tránh cùng sai giữa oracle và implementation.
- **Immutable update** là điều kiện để Signal phát hiện thay đổi đúng; test cả object identity và snapshot cũ.
- **Angular/RxJS test khác test computed thuần**: bất đồng bộ cần test lịch request, hủy kết quả lỗi thời, trạng thái lỗi và lifecycle, không chỉ assert total cuối.
- **Đừng gắn ý nghĩa nghiệp vụ với số lần effect/change detection chạy**; quan sát output và hợp đồng public API.

Một bộ kiểm thử đáng tin cậy mô tả **người dùng có thể đi qua những trạng thái nào**, mỗi trạng thái phải giữ điều gì đúng, và khi đi tiếp thì giá trị dẫn xuất phải biến đổi ra sao. Khi kết hợp kiểm thử chuỗi, invariant, dependency động và tác vụ bất đồng bộ, bạn có thể phát hiện lỗi mà test “giá trị cuối đúng” thường bỏ sót.
