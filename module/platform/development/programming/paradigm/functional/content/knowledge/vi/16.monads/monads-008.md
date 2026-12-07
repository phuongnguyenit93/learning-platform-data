# Ngữ cảnh Reader cho cấu hình và phụ thuộc chỉ đọc

Một chức năng tính giá có thể cần thuế suất, ngưỡng miễn phí vận chuyển và cách định dạng tiền. Một chức năng khác cần cấu hình ngôn ngữ, chính sách phân quyền hoặc một dịch vụ tra cứu. Nếu mọi hàm đều đọc trực tiếp biến toàn cục, chúng trở nên khó kiểm thử và khó dự đoán khi cấu hình thay đổi. Nếu mọi bước đều nhận thêm nhiều tham số giống nhau, chữ ký hàm có thể dài và việc truyền phụ thuộc qua nhiều tầng trở nên lặp lại.

Trong lập trình hàm, **Reader** mô hình hóa một phép tính **cần một môi trường để tạo kết quả**. Môi trường này thường chứa cấu hình và những phụ thuộc mà các bước bên trong cùng sử dụng. Ta có thể xây dựng, hợp thành và kiểm thử các phép tính Reader trước, rồi cung cấp môi trường cụ thể tại ranh giới ứng dụng.

Bài học thuộc chương **Monad** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là hiểu Reader ở mức mô hình ngôn ngữ: hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, cách suy luận về tác dụng phụ và đánh đổi khi dùng trừu tượng hàm trong thiết kế phần mềm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích kiểu `Reader<R, A>` bằng ngôn ngữ đơn giản: **một phép tính nhận môi trường `R` và tạo giá trị `A`**.
2. Phân biệt truyền cấu hình tường minh, sử dụng biến toàn cục và đưa môi trường vào Reader.
3. Cài đặt và sử dụng các thao tác `of`, `map`, `flatMap`, `ask`, `asks` và `local` bằng TypeScript.
4. Giải thích vì sao `flatMap` cho phép các bước phụ thuộc cùng đọc một môi trường mà người gọi không truyền lại môi trường ở từng bước.
5. Nhận diện ba định luật Monad của Reader và điều kiện để suy luận bằng những định luật đó.
6. Sử dụng Reader để tiêm phụ thuộc dễ kiểm thử, tùy biến cấu hình theo phạm vi và tổ chức quy tắc nghiệp vụ.
7. Phân biệt Reader thuần với các phụ thuộc đọc dữ liệu có I/O, và biết khi nào cần kết hợp Reader với Promise hoặc một mô hình hiệu ứng khác.
8. Đánh giá chi phí của Reader, tránh biến môi trường thành một đối tượng dịch vụ toàn cục khó kiểm soát.

## 2. Bài toán mở đầu: cùng một cấu hình xuất hiện ở nhiều bước

Giả sử đơn hàng được tính thuế và phí vận chuyển. Viết theo cách truyền tham số thông thường:

```ts
type PricingConfig = Readonly<{
  vatRate: number;
  freeShippingThresholdVnd: number;
  standardShippingFeeVnd: number;
}>;

function calculateTax(subtotalVnd: number, config: PricingConfig): number {
  return Math.round(subtotalVnd * config.vatRate);
}

function calculateShipping(
  subtotalVnd: number,
  config: PricingConfig,
): number {
  return subtotalVnd >= config.freeShippingThresholdVnd
    ? 0
    : config.standardShippingFeeVnd;
}

function calculateTotal(
  subtotalVnd: number,
  config: PricingConfig,
): number {
  const tax = calculateTax(subtotalVnd, config);
  const shipping = calculateShipping(subtotalVnd, config);
  return subtotalVnd + tax + shipping;
}

const productionConfig: PricingConfig = {
  vatRate: 0.10,
  freeShippingThresholdVnd: 500_000,
  standardShippingFeeVnd: 30_000,
};

calculateTotal(200_000, productionConfig); // 250_000
```

Đoạn mã này **đã có thiết kế tốt**: các hàm nhận đầu vào tường minh, không tự đọc biến toàn cục và có thể kiểm thử với cấu hình khác. Reader không phải điều kiện bắt buộc để viết hàm thuần.

Tuy nhiên, khi một phép tính nhiều bước đều cần cùng cấu hình, ta có thể muốn **xây dựng các phép tính có thể kết hợp** rồi chỉ cung cấp môi trường tại một vị trí:

```text
                        Cấu hình PricingConfig
                                  |
                                  v
            calculateTotalReader(200_000)  -- chạy --> 250_000
                  /                  \
          phép tính thuế        phép tính vận chuyển
                  \                  /
                    cùng đọc môi trường
```

Reader tổ chức cách truyền phụ thuộc này như một giá trị hàm và cung cấp các phép kết hợp mang định luật rõ ràng.

## 3. Reader thực chất là một hàm

Định nghĩa tối thiểu trong TypeScript:

```ts
type Reader<R, A> = (environment: R) => A;
```

Đọc thành lời:

- `R` là **kiểu môi trường** (*environment*): cấu hình, dữ liệu dùng chung hoặc tập phụ thuộc.
- `A` là **kiểu kết quả**.
- Một giá trị `Reader<R, A>` là một **hàm đang chờ môi trường `R` để tính ra `A`**.

Ví dụ:

```ts
type AppConfig = Readonly<{
  greeting: string;
  siteName: string;
}>;

const welcome: Reader<AppConfig, string> = (config) =>
  config.greeting + " từ " + config.siteName;

const config: AppConfig = {
  greeting: "Xin chào",
  siteName: "Học lập trình hàm",
};

const message = welcome(config);
// "Xin chào từ Học lập trình hàm"
```

Việc gọi `welcome(config)` thường được gọi là **chạy Reader** (*run Reader*). Trước đó, `welcome` đã là một phép tính hoàn chỉnh ở dạng hàm; nó chưa có kết quả chuỗi cụ thể vì chưa nhận được cấu hình.

### Môi trường là đầu vào, không phải trạng thái bị thay đổi

Trong thiết kế Reader thuần, nhiều phép tính **đọc cùng môi trường** nhưng không làm nó thay đổi. Có thể hình dung:

\[
\operatorname{Reader}(R,A) \cong R \to A
\]

Reader không phải một biến toàn cục ẩn. Người gọi **vẫn quyết định** môi trường nào được sử dụng khi chạy phép tính.

Trong TypeScript, `Readonly<T>` là giới hạn **ở mức hệ kiểu và chỉ nông**: nó không tự đóng băng đối tượng lúc chạy, cũng không cấm các hàm được truyền vào tạo tác dụng phụ. Phần sau sẽ làm rõ giới hạn này.

### Reader không tự là một Promise

`Reader<R,A>` thường là hàm đồng bộ. Nó không tự chạy bất đồng bộ, không tự memoize, không tạo cache và không tự xử lý lỗi. Nếu môi trường chứa một hàm truy cập mạng trả về Promise, kiểu tính toán tương ứng phải mô tả phần bất đồng bộ đó.

## 4. Từ hàm thường đến phép tính Reader

Quay lại ví dụ giá sản phẩm. Thay vì nhận `subtotalVnd` và `config` đồng thời, ta có thể **cố định dữ liệu nghiệp vụ trước**, trả về một Reader chỉ còn cần cấu hình:

```ts
type PricingConfig = Readonly<{
  vatRate: number;
  freeShippingThresholdVnd: number;
  standardShippingFeeVnd: number;
}>;

type Reader<R, A> = (environment: R) => A;

function taxFor(subtotalVnd: number): Reader<PricingConfig, number> {
  return (config) => Math.round(subtotalVnd * config.vatRate);
}

function shippingFor(subtotalVnd: number): Reader<PricingConfig, number> {
  return (config) =>
    subtotalVnd >= config.freeShippingThresholdVnd
      ? 0
      : config.standardShippingFeeVnd;
}

function totalFor(subtotalVnd: number): Reader<PricingConfig, number> {
  return (config) =>
    subtotalVnd
    + taxFor(subtotalVnd)(config)
    + shippingFor(subtotalVnd)(config);
}

const config: PricingConfig = {
  vatRate: 0.10,
  freeShippingThresholdVnd: 500_000,
  standardShippingFeeVnd: 30_000,
};

const calculateOrder = totalFor(200_000); // Reader<PricingConfig, number>
const result = calculateOrder(config);    // 250_000
```

Điểm thay đổi nằm ở **thứ tự cung cấp tham số**:

1. `totalFor(200_000)` tạo một phép tính được tham số hóa bằng giá trị đơn hàng.
2. `calculateOrder(config)` cung cấp môi trường và nhận kết quả.

Về bản chất, đây là **currying/partial application** dùng một cách có chủ đích. Lợi ích của mô hình Reader xuất hiện rõ hơn khi có nhiều phép tính cần hợp thành và ta có thể dùng chung những thao tác kết hợp.

**Không nên mặc định mọi hàm hai tham số phải chuyển sang Reader.** Hàm `calculateTotal(subtotal, config)` ở phần trước vẫn rất dễ hiểu. Reader là một lựa chọn tổ chức phụ thuộc khi quy mô và số bước hợp thành khiến lựa chọn ấy có lợi.

## 5. Bộ công cụ Reader tối thiểu

Ta cài đặt các thao tác thường gặp bằng những hàm TypeScript. Những hàm này được dùng làm nền cho các ví dụ sau; trong dự án thật có thể dùng thư viện cung cấp API tương ứng.

```ts
export type Reader<R, A> = (environment: R) => A;

// Đưa một giá trị vào ngữ cảnh Reader: kết quả không phụ thuộc môi trường.
export function ofReader<R, A>(value: A): Reader<R, A> {
  return (_environment) => value;
}

// Biến đổi kết quả A thành B, giữ cùng môi trường R.
export function mapReader<R, A, B>(
  source: Reader<R, A>,
  transform: (value: A) => B,
): Reader<R, B> {
  return (environment) => transform(source(environment));
}

// Bước kế tiếp phụ thuộc kết quả của bước trước và vẫn dùng môi trường R.
export function flatMapReader<R, A, B>(
  source: Reader<R, A>,
  next: (value: A) => Reader<R, B>,
): Reader<R, B> {
  return (environment) =>
    next(source(environment))(environment);
}

// Lấy toàn bộ môi trường.
export function askReader<R>(): Reader<R, R> {
  return (environment) => environment;
}

// Trích một thông tin từ môi trường.
export function asksReader<R, A>(
  select: (environment: R) => A,
): Reader<R, A> {
  return select;
}

// Chạy Reader cần môi trường Inner bằng cách thích nghi từ Outer.
export function localReader<Outer, Inner, A>(
  source: Reader<Inner, A>,
  adapt: (outer: Outer) => Inner,
): Reader<Outer, A> {
  return (outer) => source(adapt(outer));
}
```

Các hàm trên được viết bằng **function values** và **closure**:

- `ofReader` tạo phép tính luôn trả về giá trị đã cho.
- `mapReader` biến đổi **kết quả** nhưng không thay môi trường.
- `flatMapReader` cho phép bước sau tạo **một Reader mới** dựa trên kết quả bước trước, rồi chạy Reader mới ấy với **cùng môi trường**.
- `askReader` và `asksReader` đọc toàn bộ hoặc một phần môi trường.
- `localReader` thích nghi môi trường trong phạm vi một phép tính.

Những thao tác này chưa hề cần biến toàn cục, đối tượng có thể sửa đổi hay cơ chế khởi chạy runtime đặc biệt.

## 6. Map: biến đổi kết quả, giữ môi trường

Giả sử môi trường chứa cấu hình giá. Ta muốn đọc thuế suất rồi chuyển nó thành một chuỗi hiển thị:

```ts
type PricingConfig = Readonly<{
  vatRate: number;
  freeShippingThresholdVnd: number;
  standardShippingFeeVnd: number;
}>;

// Giả sử Reader, asksReader và mapReader đã được định nghĩa.
const readVatRate = asksReader(
  (config: PricingConfig) => config.vatRate,
);

const vatLabel = mapReader(
  readVatRate,
  (rate) => "VAT: " + Math.round(rate * 100) + "%",
);

const environment: PricingConfig = {
  vatRate: 0.10,
  freeShippingThresholdVnd: 500_000,
  standardShippingFeeVnd: 30_000,
};

console.log(vatLabel(environment)); // "VAT: 10%"
```

`mapReader` có thể được diễn giải bằng kiểu:

\[
\operatorname{map}:
\operatorname{Reader}(R,A)
\times (A\to B)
\to\operatorname{Reader}(R,B)
\]

Nó **không** thay cách đọc môi trường; chỉ áp dụng hàm `A → B` lên giá trị do Reader nguồn tạo ra.

Nếu phép biến đổi chỉ cần một dữ liệu từ môi trường, `asksReader` thường ngắn hơn việc viết riêng `askReader` rồi `mapReader`:

```ts
const vatLabelDirect = asksReader(
  (config: PricingConfig) =>
    "VAT: " + Math.round(config.vatRate * 100) + "%",
);
```

Đây là ví dụ về việc chọn API phù hợp với ý định. Không phải mọi bước đều cần được diễn đạt bằng chuỗi tổ hợp dài.

## 7. FlatMap: kết quả bước trước ảnh hưởng bước sau

Đây là chỗ **Monad** có ý nghĩa rõ nhất. Với một phép tính Reader trả về `A`, nếu từ `A` ta tạo được một Reader khác trả về `B`, `flatMapReader` ghép chúng thành một Reader chung:

\[
\operatorname{flatMap}:
\operatorname{Reader}(R,A)
\times (A\to\operatorname{Reader}(R,B))
\to\operatorname{Reader}(R,B)
\]

Bước sau có thể cần đồng thời:

- **Kết quả của bước trước**.
- **Cùng môi trường `R`** đã cấp cho toàn bộ phép tính.

Ví dụ tính chi phí:

```ts
type PricingConfig = Readonly<{
  vatRate: number;
  freeShippingThresholdVnd: number;
  standardShippingFeeVnd: number;
}>;

type Invoice = Readonly<{
  subtotalVnd: number;
  taxVnd: number;
  shippingVnd: number;
  totalVnd: number;
}>;

// Giả sử dùng các helper Reader ở phần 5.
function invoiceFor(subtotalVnd: number): Reader<PricingConfig, Invoice> {
  const tax = asksReader(
    (config: PricingConfig) =>
      Math.round(subtotalVnd * config.vatRate),
  );

  return flatMapReader(tax, (taxVnd) =>
    mapReader(askReader<PricingConfig>(), (config): Invoice => {
      const shippingVnd =
        subtotalVnd >= config.freeShippingThresholdVnd
          ? 0
          : config.standardShippingFeeVnd;

      return {
        subtotalVnd,
        taxVnd,
        shippingVnd,
        totalVnd: subtotalVnd + taxVnd + shippingVnd,
      };
    }),
  );
}

const config: PricingConfig = {
  vatRate: 0.10,
  freeShippingThresholdVnd: 500_000,
  standardShippingFeeVnd: 30_000,
};

console.log(invoiceFor(200_000)(config));
// {
//   subtotalVnd: 200000,
//   taxVnd: 20000,
//   shippingVnd: 30000,
//   totalVnd: 250000
// }
```

**Quan sát:** `flatMapReader` tự đưa **cùng `config`** cho Reader tính thuế và Reader tạo hóa đơn. Trong hàm callback, `taxVnd` được đưa từ kết quả trước; môi trường vẫn sẵn có thông qua `askReader`.

### Tại sao không chỉ dùng map?

Nếu callback của `mapReader` trả về **một Reader**, kiểu sẽ bị lồng:

\[
\operatorname{Reader}(R,\operatorname{Reader}(R,B))
\]

`flatMapReader` chạy và làm phẳng một lớp ngữ cảnh, trả về:

\[
\operatorname{Reader}(R,B)
\]

Đây là khác biệt chung giữa `map` và `flatMap` trong nhiều Monad như Option, Result và List. Với Reader, lớp ngữ cảnh là **hàm nhận môi trường**, không phải một đối tượng hộp có phương thức `map` bắt buộc.

### Cần tránh diễn đạt vòng vèo

Ví dụ trên minh họa `flatMap`. Với quy tắc đơn giản, phiên bản này có thể dễ đọc hơn:

```ts
const invoiceSimple = (subtotalVnd: number): Reader<PricingConfig, Invoice> =>
  (config) => {
    const taxVnd = Math.round(subtotalVnd * config.vatRate);
    const shippingVnd =
      subtotalVnd >= config.freeShippingThresholdVnd
        ? 0
        : config.standardShippingFeeVnd;

    return {
      subtotalVnd,
      taxVnd,
      shippingVnd,
      totalVnd: subtotalVnd + taxVnd + shippingVnd,
    };
  };
```

Cả hai đều phù hợp mô hình Reader. Dùng `flatMap` khi việc ghép các bước phụ thuộc có lợi rõ ràng, chẳng hạn các bước xuất phát từ nhiều module, cần tái sử dụng hoặc thay thế độc lập.

## 8. Ask và asks: đọc đúng phần môi trường cần thiết

`askReader` trả về môi trường, còn `asksReader` chỉ lấy thông tin cần thiết:

```ts
type Environment = Readonly<{
  appName: string;
  locale: string;
  featureFlags: Readonly<{
    showDiscounts: boolean;
  }>;
}>;

const all = askReader<Environment>();
const locale = asksReader(
  (env: Environment) => env.locale,
);
const canShowDiscounts = asksReader(
  (env: Environment) => env.featureFlags.showDiscounts,
);

const env: Environment = {
  appName: "Learning Platform",
  locale: "vi-VN",
  featureFlags: { showDiscounts: true },
};

console.log(all(env).appName);          // "Learning Platform"
console.log(locale(env));               // "vi-VN"
console.log(canShowDiscounts(env));     // true
```

Tại sao `asksReader` hữu ích?

- Trích xuất cấu hình có tên, có kiểu, có thể dùng lại.
- Cho thấy một phép tính thực sự cần trường nào.
- Dễ kiểm tra với một cấu hình giả.
- Giảm việc lặp truy cập thuộc tính dài trong nhiều hàm.

Tuy nhiên, nếu phải tạo hàng chục Reader chỉ để đọc những thuộc tính xuất hiện một lần, gọi thẳng `env.locale` trong hàm Reader có thể dễ hiểu hơn.

## 9. Local: thay môi trường cho một phạm vi, không sửa cấu hình gốc

Một chức năng có thể cần **cấu hình tạm thời**: dùng ngôn ngữ khác khi tạo email, áp dụng thuế suất riêng cho thử nghiệm, hoặc chọn một namespace khác khi dựng báo cáo.

`localReader` cho phép tạo Reader mới từ Reader cũ bằng cách biến đổi môi trường **trước khi chạy Reader cũ**.

```ts
type LanguageConfig = Readonly<{
  locale: string;
  prefix: string;
}>;

const greet = asksReader(
  (env: LanguageConfig) =>
    env.prefix + " (" + env.locale + ")",
);

const original: LanguageConfig = {
  locale: "vi-VN",
  prefix: "Xin chào",
};

const englishGreeting = localReader(
  greet,
  (env: LanguageConfig): LanguageConfig => ({
    ...env,
    locale: "en-US",
    prefix: "Hello",
  }),
);

console.log(greet(original));            // "Xin chào (vi-VN)"
console.log(englishGreeting(original));   // "Hello (en-US)"
console.log(original.locale);             // "vi-VN"
```

Cách làm này tạo một **đối tượng môi trường mới** cho nhánh tính toán cụ thể. Đối tượng `original` vẫn giữ nguyên; các phép tính Reader khác tiếp tục nhận môi trường gốc khi được gọi với `original`.

### Thích nghi một môi trường lớn cho một Reader nhỏ

`localReader` còn dùng để **thu nhỏ giao diện phụ thuộc**:

```ts
type MailConfig = Readonly<{
  fromAddress: string;
}>;

type AppEnvironment = Readonly<{
  mail: MailConfig;
  appName: string;
  releaseVersion: string;
}>;

const getSender: Reader<MailConfig, string> =
  (mail) => mail.fromAddress;

const senderFromApp: Reader<AppEnvironment, string> =
  localReader(getSender, (env: AppEnvironment) => env.mail);

const appEnv: AppEnvironment = {
  mail: { fromAddress: "noreply@example.test" },
  appName: "Learning Platform",
  releaseVersion: "1.0",
};

console.log(senderFromApp(appEnv)); // "noreply@example.test"
```

Hàm `getSender` chỉ phụ thuộc `MailConfig`, dù ứng dụng có nhiều cấu hình hơn. Điều này giúp các module giữ **hợp đồng phụ thuộc hẹp**, thay vì kéo toàn bộ đối tượng môi trường lớn vào mọi chức năng.

## 10. Reader với Dependency Injection

**Dependency Injection (DI)** là kỹ thuật cung cấp phụ thuộc từ bên ngoài thay vì để chức năng tự tạo hoặc tự tìm chúng. Reader là một cách diễn đạt DI theo phong cách hàm.

Giả sử muốn hiển thị đơn hàng. Chức năng cần:

- Một cấu hình về tiền tố hiển thị.
- Một hàm tìm đơn hàng theo mã.
- Một hàm định dạng tiền.

```ts
type Order = Readonly<{
  id: string;
  totalVnd: number;
}>;

type OrderDependencies = Readonly<{
  findById: (id: string) => Order | undefined;
  formatAmount: (amountVnd: number) => string;
}>;

type AppEnvironment = Readonly<{
  labelPrefix: string;
  dependencies: OrderDependencies;
}>;

type Reader<R, A> = (environment: R) => A;

function orderLabelFor(id: string): Reader<AppEnvironment, string | undefined> {
  return (env) => {
    const order = env.dependencies.findById(id);

    if (order === undefined) {
      return undefined;
    }

    return env.labelPrefix + order.id
      + ": " + env.dependencies.formatAmount(order.totalVnd);
  };
}
```

Ở biên ứng dụng, tạo môi trường thật:

```ts
const orders: readonly Order[] = [
  { id: "A01", totalVnd: 125_000 },
  { id: "A02", totalVnd: 90_000 },
];

const application: AppEnvironment = {
  labelPrefix: "Đơn ",
  dependencies: {
    findById: (id) => orders.find((order) => order.id === id),
    formatAmount: (n) => n.toLocaleString("vi-VN") + " đ",
  },
};

const label = orderLabelFor("A01")(application);
// "Đơn A01: 125.000 đ"
```

Trong kiểm thử, thay môi trường bằng một phiên bản nhỏ có hành vi dự đoán được:

```ts
const fakeEnvironment: AppEnvironment = {
  labelPrefix: "TEST-",
  dependencies: {
    findById: (id) =>
      id === "X" ? { id: "X", totalVnd: 1_000 } : undefined,
    formatAmount: (amount) => String(amount) + " VND",
  },
};

console.log(orderLabelFor("X")(fakeEnvironment));
// "TEST-X: 1000 VND"

console.log(orderLabelFor("missing")(fakeEnvironment));
// undefined
```

**Điểm có giá trị:** Không cần đọc cấu hình thật, truy cập cơ sở dữ liệu thật hay sửa biến toàn cục để kiểm thử cách hiển thị. Reader giúp truyền phụ thuộc tường minh qua hệ kiểu.

Tuy nhiên, vì `findById` là **một hàm được truyền từ bên ngoài**, Reader **không tự chứng minh** nó thuần. Nếu phiên bản thật truy cập cơ sở dữ liệu, kết quả có thể phụ thuộc trạng thái bên ngoài và phát sinh I/O. Ta cần mô hình hóa hiệu ứng, lỗi và bất đồng bộ theo hợp đồng riêng.

## 11. Reader và các định luật Monad

Reader có thể được xem là Monad khi được trang bị thao tác đưa giá trị vào ngữ cảnh (`ofReader`) và kết hợp các bước phụ thuộc (`flatMapReader`) theo những định luật phù hợp.

Đặt:

\[
\operatorname{pure}(a) = \lambda r.a
\]

và:

\[
(m \mathbin{>>=} f)(r)=f(m(r))(r)
\]

Trong đó `m: Reader<R,A>` và `f: A → Reader<R,B>`. Ký hiệu `>>=` nghĩa là `flatMap`/`bind`.

### 11.1. Đơn vị trái (*left identity*)

\[
\operatorname{flatMap}(\operatorname{pure}(a), f)=f(a)
\]

Khi chạy với cùng môi trường `r`:

\[
\begin{aligned}
\operatorname{flatMap}(\operatorname{pure}(a),f)(r)
&=f(\operatorname{pure}(a)(r))(r)\\
&=f(a)(r).
\end{aligned}
\]

Nghĩa là đưa một giá trị `a` vào Reader rồi chuyển ngay sang bước `f` tương đương gọi `f(a)`.

### 11.2. Đơn vị phải (*right identity*)

\[
\operatorname{flatMap}(m,\operatorname{pure})=m
\]

Với môi trường `r`:

\[
\begin{aligned}
\operatorname{flatMap}(m,\operatorname{pure})(r)
&=\operatorname{pure}(m(r))(r)\\
&=m(r).
\end{aligned}
\]

Sau một phép tính Reader, việc chỉ bọc lại kết quả vào Reader không làm thay đổi giá trị quan sát được.

### 11.3. Tính kết hợp (*associativity*)

\[
\operatorname{flatMap}(\operatorname{flatMap}(m,f),g)
=
\operatorname{flatMap}
\bigl(m,\ a\mapsto\operatorname{flatMap}(f(a),g)\bigr)
\]

Cả hai vế, khi chạy với `r`, đều cho:

\[
g\bigl(f(m(r))(r)\bigr)(r).
\]

Điều này cho phép nhóm lại các bước nối tiếp mà không phải thay logic của từng bước, vì **mọi bước đều nhận cùng môi trường `r`**.

### Điều kiện để áp dụng các định luật

Các đẳng thức nói về **tương đương giá trị của các hàm**: với cùng đầu vào môi trường, hai Reader tạo kết quả tương đương. Để dùng chúng như phép tái cấu trúc không đổi hành vi chương trình, những phép tính trong mô hình phải đủ thuần và được xác định phù hợp.

Nếu các hàm bên trong ghi log, đọc trạng thái có thể thay đổi hoặc ném exception, việc nhóm lại có thể khiến số lần hoặc thứ tự đánh giá khác đi trong một số phép biến đổi. Không nên lấy định luật Monad như giấy phép tự do đổi thứ tự mọi I/O.

## 12. Reader khác State, Writer, Option và Result ở đâu?

Một số ngữ cảnh Monad có thể trông tương tự vì cùng có `map` và `flatMap`, nhưng mỗi ngữ cảnh diễn đạt **một nhu cầu khác nhau**.

| Ngữ cảnh | Mô hình giản lược | Trách nhiệm chính |
| --- | --- | --- |
| **Reader** | `R → A` | Đọc môi trường chung, không truyền lại ở từng bước |
| **State** | `S → (A, S)` | Truyền giá trị **và trạng thái mới** qua các bước |
| **Writer** | `(A, W)`, với cách kết hợp `W` | Tích lũy thông tin phụ như nhật ký thuần |
| **Option** | `Some(A) / None` | Có hoặc không có giá trị |
| **Result** | `Ok(A) / Err(E)` | Thành công hoặc thất bại có dữ liệu lỗi |
| **ReaderTask** | `R → Promise<A>` | Đọc môi trường rồi thực hiện phép tính bất đồng bộ |

Một ví dụ cho thấy sự khác nhau:

- Với Reader, hai bước đọc `config.locale` đều nhận cùng giá trị từ một môi trường được cấp, trừ khi ta chủ động áp dụng `local`.
- Với State, bước thứ nhất có thể cập nhật trạng thái, và bước thứ hai nhận trạng thái sau khi cập nhật.
- Với Result, bước trước có lỗi thì bước kế tiếp có thể được bỏ qua và lỗi được truyền tiếp.
- Với Writer, kết quả đi kèm một giá trị ghi nhận được gộp theo quy tắc đã định.

Các loại này có thể **kết hợp** khi bài toán thực sự cần: chẳng hạn phụ thuộc đọc chỉ đọc và một đường lỗi. Nhưng không phải mọi cách xếp chồng hai cấu trúc đều tự sinh ra một Monad mới mà không có quy tắc riêng.

## 13. Reader thuần và I/O: giới hạn của “phụ thuộc chỉ đọc”

Một điểm dễ hiểu nhầm là: **giao diện không cho sửa cấu hình không đồng nghĩa chương trình không tạo tác dụng phụ**.

```ts
type Env = Readonly<{
  now: () => number;
  log: (message: string) => void;
}>;

type Reader<R, A> = (environment: R) => A;

const reportTime: Reader<Env, string> = (env) => {
  const time = env.now();       // Đọc đồng hồ: kết quả thay đổi.
  env.log("Đã đọc giờ");        // Ghi log: tác dụng phụ.
  return String(time);
};
```

Đối tượng `Env` có các thuộc tính `readonly`, nhưng `now()` và `log()` vẫn là các hàm thực thi được. Tương tự, một kết nối cơ sở dữ liệu chỉ cho phép `SELECT` vẫn thực hiện I/O và có thể thất bại hoặc trả dữ liệu thay đổi theo thời gian.

Vì vậy, khi nói Reader đại diện cho **cấu hình và phụ thuộc chỉ đọc**, cần hiểu:

1. Reader **không truyền một trạng thái mới** như State.
2. Có thể thiết kế hợp đồng môi trường không cho cập nhật các trường cấu hình.
3. **Độ thuần** của phép tính còn phụ thuộc bản chất các hàm và dữ liệu mà Reader sử dụng.
4. Cần mô hình rõ thời điểm chạy, lỗi, hủy và I/O nếu môi trường cung cấp các dịch vụ bên ngoài.

Cách thực hành tốt là giữ **lõi tính toán thuần** thành các hàm tường minh nhận dữ liệu; ở ranh giới chương trình, Reader giúp cung cấp cấu hình và các cổng phụ thuộc.

### Readonly không phải deep freeze

```ts
type Config = Readonly<{
  options: { locale: string };
}>;

const cfg: Config = {
  options: { locale: "vi-VN" },
};

// cfg.options = { locale: "en-US" }; // TypeScript báo lỗi.
cfg.options.locale = "en-US"; // Vẫn có thể thay đổi thuộc tính lồng.
```

Muốn giới hạn sâu hơn trong hệ kiểu, cần đánh dấu `readonly` cho các kiểu con hoặc sử dụng mô hình dữ liệu bất biến tương ứng. Dù vậy, kiểu TypeScript được xóa khi chạy, nên bất biến lúc runtime là một yêu cầu riêng.

## 14. ReaderTask: phụ thuộc đọc dữ liệu bất đồng bộ

Trong thực tế, nhiều phụ thuộc cung cấp dữ liệu theo cách bất đồng bộ: đọc file cấu hình, tải thông tin người dùng hoặc truy vấn dịch vụ. Nếu hàm phụ thuộc trả về `Promise`, có thể dùng mô hình đơn giản:

```ts
type ReaderTask<R, A> = (environment: R) => Promise<A>;

function mapReaderTask<R, A, B>(
  source: ReaderTask<R, A>,
  transform: (value: A) => B,
): ReaderTask<R, B> {
  return async (env) => transform(await source(env));
}

function flatMapReaderTask<R, A, B>(
  source: ReaderTask<R, A>,
  next: (value: A) => ReaderTask<R, B>,
): ReaderTask<R, B> {
  return async (env) => next(await source(env))(env);
}
```

`ReaderTask<R,A>` **chỉ là tên cho một hàm trả Promise**. Cách khai báo này chưa tự cung cấp một thư viện xử lý lỗi, dừng tác vụ hay giới hạn số lượng lời gọi đồng thời.

### Ví dụ: tra người dùng và định dạng kết quả

```ts
type User = Readonly<{
  id: string;
  name: string;
}>;

type UserEnvironment = Readonly<{
  labelPrefix: string;
  findUserById: (id: string) => Promise<User | undefined>;
}>;

type ReaderTask<R, A> = (environment: R) => Promise<A>;

function userLabelFor(
  id: string,
): ReaderTask<UserEnvironment, string | undefined> {
  return async (env) => {
    const user = await env.findUserById(id);
    return user === undefined
      ? undefined
      : env.labelPrefix + user.name;
  };
}

const fakeEnvironment: UserEnvironment = {
  labelPrefix: "Người dùng: ",
  findUserById: async (id) =>
    id === "u1" ? { id: "u1", name: "Minh" } : undefined,
};

const label = await userLabelFor("u1")(fakeEnvironment);
// "Người dùng: Minh"
```

**Thời điểm khởi chạy:** Chỉ tạo `userLabelFor("u1")` chưa gọi `findUserById`. Công việc bất đồng bộ bắt đầu khi chạy hàm ReaderTask bằng `(fakeEnvironment)`.

`ReaderTask` tách được việc **xây một phép tính phụ thuộc môi trường** khỏi việc **cấp môi trường và khởi chạy**. Tuy vậy, Promise một khi được tạo thường đã bắt đầu công việc; bỏ `await` không có nghĩa công việc được hủy.

### Lỗi, hủy và thời gian chờ

Với một phép tính thực sự gọi mạng, `Promise` có thể bị từ chối. Khi cần đưa lỗi vào hệ kiểu, có thể dùng:

\[
R \to Promise<Result<A,E>>
\]

hoặc một thư viện có trừu tượng Reader + Task + Either thích hợp. Tuy nhiên, điều này làm tăng số lớp ngữ cảnh và chi phí học; chỉ nên chọn khi tính rõ ràng của xử lý lỗi, kết hợp và kiểm thử được cải thiện.

Hủy tác vụ cần API hỗ trợ, ví dụ truyền `AbortSignal` trong môi trường hoặc tham số thực thi; không thể giả định `ReaderTask` hay `Promise` tự có cơ chế hủy.

## 15. Môi trường hẹp giúp thiết kế module dễ bảo trì

Một nguy cơ của Reader là tạo một môi trường quá lớn:

```ts
type Everything = Readonly<{
  db: unknown;
  mailer: unknown;
  logger: unknown;
  cache: unknown;
  search: unknown;
  locale: string;
  payment: unknown;
  featureFlags: unknown;
}>;
```

Nếu mọi Reader đều nhận `Everything`, các module có thể âm thầm lệ thuộc bất cứ trường nào, khó xác định phụ thuộc thực sự. Thiết kế này dễ biến thành **service locator** ẩn sau kiểu dữ liệu.

Tốt hơn, xác định cấu hình nhỏ theo nhu cầu:

```ts
type LocaleEnv = Readonly<{ locale: string }>;
type TaxEnv = Readonly<{ vatRate: number }>;

type AppEnv = Readonly<{
  locale: string;
  pricing: TaxEnv;
  applicationName: string;
}>;

const language: Reader<LocaleEnv, string> =
  (env) => env.locale;

const taxRate: Reader<TaxEnv, number> =
  (env) => env.vatRate;

// Đưa Reader hẹp vào môi trường ứng dụng ở ranh giới.
const appLanguage: Reader<AppEnv, string> =
  localReader(language, (app: AppEnv) => ({ locale: app.locale }));

const appTaxRate: Reader<AppEnv, number> =
  localReader(taxRate, (app: AppEnv) => app.pricing);
```

**Lợi ích:** Đọc chữ ký `Reader<TaxEnv, number>` biết ngay phép tính chỉ cần `vatRate`. Kiểm thử có thể cấp một đối tượng nhỏ, các module được giới hạn phụ thuộc và cấu trúc ứng dụng tổng thể có thể thay đổi mà không làm lộ mọi chi tiết.

Với một hệ thống lớn, có thể tạo các cách kết hợp môi trường cần thiết; song vẫn nên ưu tiên kiểu rõ ràng và thao tác nhỏ hơn một lớp type-level abstraction rất phức tạp.

## 16. Chi phí và đánh đổi khi dùng Reader

Reader thích hợp khi **nhiều bước hợp thành cùng cần môi trường**, nhưng không phải mọi hàm đều cần được biểu diễn thành Reader.

| Tình huống | Cách thường phù hợp | Lý do |
| --- | --- | --- |
| Một hàm cần một tham số cấu hình | Truyền tham số trực tiếp | Dễ đọc nhất, ít lớp trừu tượng |
| Nhiều hàm cùng dùng cấu hình và cần ghép bước | Reader hoặc closure có tên | Có thể dùng cùng môi trường ở mọi bước |
| Chức năng phụ thuộc dịch vụ cần thay bằng fake khi kiểm thử | Truyền giao diện phụ thuộc / Reader | Phụ thuộc rõ ràng và thay thế được |
| Mỗi bước cần cập nhật trạng thái cho bước sau | State hoặc truyền trạng thái mới tường minh | Reader không mang trạng thái cập nhật |
| Cần thất bại có kiểu và bỏ qua bước kế tiếp | Result / Either, có thể kết hợp Reader | Chỉ Reader không mô hình lỗi |
| Cần tác vụ mạng bất đồng bộ | ReaderTask hoặc hàm nhận phụ thuộc trả Promise | Biểu diễn rõ thời điểm cấp môi trường và chạy |
| Cần ghi log hoặc thao tác bắt buộc theo thứ tự | Hiệu ứng rõ ràng ở ranh giới | Readonly không kiểm soát I/O |
| Ứng dụng nhỏ, chỉ một vài hàm | Hàm thường, object và DI đơn giản | Tránh chi phí đọc hiểu các combinator |

Một số chi phí thực tế cần cân nhắc:

- **Độ gián tiếp:** Phải hiểu rằng `f(x)` trả về một hàm đang chờ `env`; lỗi có thể chỉ xuất hiện khi chạy phép tính.
- **Nhiều lớp hàm:** `map`/`flatMap` có thể làm mã dài hơn cách viết `(env) => ...` đơn giản.
- **Ranh giới kiểu:** TypeScript không có higher-kinded types trực tiếp; viết một hệ thống typeclass tổng quát cho mọi Monad có thể tạo nhiều mã phụ trợ.
- **Kích thước môi trường:** Một môi trường quá lớn làm mờ quan hệ phụ thuộc thực.
- **Tác dụng phụ:** Đưa dịch vụ vào môi trường không tự kiểm soát việc gọi dịch vụ hay bảo đảm kết quả lặp lại.
- **Hiệu năng:** Closure và nhiều tầng lời gọi có chi phí; thường không đáng kể nhưng vẫn cần đo khi chạy ở đường xử lý nóng.

Reader có thể giảm **việc truyền tham số lặp lại** trong một phép tính lớn, nhưng cũng có thể khiến việc tìm “hàm này thực sự cần gì?” khó hơn nếu thiết kế môi trường kém.

## 17. Quy trình áp dụng vào codebase

Khi muốn đưa Reader vào một phần ứng dụng, có thể đi từng bước:

**Bước 1 — Nhận diện cấu hình/phụ thuộc lặp lại.** Những hàm nào đang nhận cùng một nhóm tham số, hay âm thầm truy cập biến toàn cục?

**Bước 2 — Tách lõi nghiệp vụ thành hàm thuần.** Ví dụ, thuế và phí vận chuyển nên nhận giá trị số và cấu hình đã xác định; nếu có thể, chúng không nên gọi I/O.

**Bước 3 — Khai báo môi trường hẹp.** Chỉ chứa thuộc tính và cổng phụ thuộc mà chức năng cần; đánh dấu `readonly` phù hợp.

**Bước 4 — Bắt đầu bằng hàm Reader đơn giản.** Viết `(env) => result` trước khi cân nhắc thêm `flatMap` hoặc thư viện.

**Bước 5 — Chỉ thêm combinator khi cần hợp thành.** `asks` phù hợp với truy cập cấu hình; `map` cho biến đổi kết quả; `flatMap` khi bước sau dựa vào kết quả trước và vẫn cần môi trường; `local` khi cần thay hoặc thích nghi môi trường trong một phạm vi.

**Bước 6 — Chạy Reader tại ranh giới.** Cấp môi trường thật ở entry point hoặc lớp điều phối; trong kiểm thử, cấp fake.

**Bước 7 — Kiểm tra hành vi của các cổng phụ thuộc.** Nếu có I/O, exception, Promise, timeout hoặc hủy, bổ sung mô hình và quy trình vận hành tương ứng.

**Bước 8 — Đánh giá độ rõ và chi phí.** Nếu người đọc phải đi qua quá nhiều lớp để hiểu phép tính đơn giản, có thể giữ lại cách truyền tham số thông thường.

### Minh họa luồng dữ liệu

```mermaid
flowchart TB
  A["Tầng khởi tạo ứng dụng"] --> B["Cấu hình và phụ thuộc"]
  C["Tạo Reader cho nghiệp vụ"] --> D["Hợp thành Reader"]
  D --> E["Chạy Reader với môi trường"]
  B --> E
  E --> F["Giá trị hoặc kết quả bất đồng bộ"]
  G["Bộ kiểm thử"] --> H["Môi trường fake"]
  H --> E
```

Điểm quan trọng là **cùng một phép tính** có thể chạy với môi trường sản xuất hoặc môi trường kiểm thử. Điều này giúp kiểm soát phụ thuộc mà không thay đổi công thức nghiệp vụ.

## 18. Bài tập và đáp án gợi ý

### Bài tập 1 — Xác định kiểu Reader

Cho:

```ts
type Config = { locale: string; retries: number };

const showLocale = (config: Config): string => config.locale;
```

Hàm `showLocale` có thể được xem là Reader kiểu gì? Việc gọi `showLocale` với môi trường có ý nghĩa gì?

**Đáp án:** `Reader<Config, string>`. Hàm nhận môi trường `Config` rồi trả về chuỗi locale. Chạy Reader chính là gọi `showLocale(config)`.

### Bài tập 2 — Map không làm đổi môi trường

Cho Reader đọc thuế suất:

```ts
const vatRate: Reader<{ vatRate: number }, number> =
  (env) => env.vatRate;
```

Viết Reader mới trả về phần trăm dưới dạng chuỗi bằng `mapReader`.

**Đáp án tham khảo:**

```ts
const vatLabel = mapReader(
  vatRate,
  (rate) => String(Math.round(rate * 100)) + "%",
);

console.log(vatLabel({ vatRate: 0.10 })); // "10%"
```

Môi trường vẫn có kiểu `{ vatRate: number }`; chỉ kiểu kết quả thay đổi từ `number` sang `string`.

### Bài tập 3 — FlatMap và môi trường chung

`flatMapReader(source, next)` gọi `source` với môi trường `env1` rồi gọi Reader do `next` tạo ra với `env2`. Có đúng định nghĩa Reader Monad không? Cần dùng môi trường nào?

**Đáp án:** Trong Reader Monad chuẩn, **hai bước dùng cùng một môi trường**. Với `flatMapReader` đã định nghĩa, cả hai nhận `env` duy nhất do người gọi cung cấp. Thay ngầm sang một môi trường khác có thể làm thay đổi ngữ nghĩa và không còn là phép bind Reader đã nêu.

### Bài tập 4 — Local và cấu hình thử nghiệm

Có Reader đọc `locale`, môi trường ban đầu là `{ locale: "vi-VN" }`. Hãy tạo Reader khác luôn dùng `"en-US"` mà không sửa đối tượng gốc.

**Đáp án tham khảo:**

```ts
const locale: Reader<{ locale: string }, string> =
  (env) => env.locale;

const english = localReader(
  locale,
  (env: { locale: string }) => ({ ...env, locale: "en-US" }),
);

const original = { locale: "vi-VN" };

console.log(locale(original));  // "vi-VN"
console.log(english(original)); // "en-US"
console.log(original.locale);   // "vi-VN"
```

### Bài tập 5 — Readonly và tác dụng phụ

Môi trường có kiểu `Readonly<{ fetchUser: (id: string) => Promise<User> }>`. Việc gọi `fetchUser` trong Reader có chắc là phép tính thuần vì thuộc tính `fetchUser` được đánh dấu readonly không?

**Đáp án:** Không. `readonly` hạn chế gán lại thuộc tính qua hệ kiểu; bản thân hàm có thể đọc mạng, ném lỗi, thay đổi cache hoặc trả dữ liệu khác nhau theo thời gian. Với trường hợp này, nên xem xét `ReaderTask` và hợp đồng lỗi/hủy phù hợp.

### Bài tập 6 — Kiểm tra định luật Monad

Giả sử `m: Reader<R,A>` và `f: A → Reader<R,B>`. Tại sao `flatMapReader(ofReader(a), f)` tương đương `f(a)`?

**Đáp án:** Với mỗi môi trường `r`, `ofReader(a)(r) = a`; theo định nghĩa `flatMapReader`, kết quả là `f(a)(r)`. Hai Reader tương đương như hàm theo kết quả quan sát được trong mô hình thuần.

### Bài tập 7 — Chọn đúng công cụ

Có một hàm nhận hai số và trả tổng, không sử dụng cấu hình. Nhóm đề xuất bắt buộc trả về `Reader<AppEnvironment, number>` để “đồng nhất kiến trúc”. Bạn có nên làm vậy không?

**Gợi ý đáp án:** Thường không. Một hàm `add(a,b)` thuần và trực tiếp là đủ. Có thể nâng giá trị lên Reader bằng `ofReader` khi cần kết hợp với pipeline Reader, nhưng đừng bắt mọi hàm mang môi trường mà nó không cần.

### Bài tập 8 — Chỉ chạy tác vụ sau khi cấp môi trường

Cho `loadUser: ReaderTask<Env, User>`. Khi chỉ khai báo `const job = loadUser;`, tác vụ đã bắt đầu chưa? Khi nào bắt đầu?

**Đáp án:** Chưa, nếu `loadUser` chỉ là hàm được xây dựng mà chưa gọi. Tác vụ bắt đầu khi có lời gọi `job(env)` (bản thân cổng dịch vụ có thể có hành vi khởi chạy khác nếu đã tạo tài nguyên trước đó ở nơi khác). Khi Promise đã được tạo, không nên giả định việc bỏ `await` sẽ hủy tác vụ.

## 19. Ghi nhớ

**Reader là cách biểu diễn một phép tính phụ thuộc môi trường dưới dạng hàm `R → A`.** Nó đặc biệt hữu ích khi nhiều bước cùng cần cấu hình và các phụ thuộc chỉ đọc, còn người gọi muốn **chọn môi trường tại ranh giới ứng dụng**. Các phép `ask`, `asks`, `map`, `flatMap` và `local` cho phép đọc, biến đổi, hợp thành và thay đổi phạm vi môi trường theo những quy luật rõ ràng.

Reader không tự chứng minh hàm thuần, không làm dữ liệu bất biến ở runtime, không xử lý lỗi hoặc I/O thay người viết mã. Khi có tác vụ bất đồng bộ, `ReaderTask<R,A> = R → Promise<A>` giúp biểu diễn môi trường cùng thời điểm khởi chạy, nhưng lỗi và hủy vẫn cần hợp đồng riêng. Hãy bắt đầu từ hàm thường, đưa Reader vào khi nó làm **phụ thuộc rõ hơn, phép tính dễ hợp thành hơn và kiểm thử dễ hơn**; giữ môi trường nhỏ và chọn cách viết mà người bảo trì có thể đọc hiểu trực tiếp.
