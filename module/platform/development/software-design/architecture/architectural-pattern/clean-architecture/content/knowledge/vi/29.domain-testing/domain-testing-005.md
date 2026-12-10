# Sử dụng kiểm thử theo bảng hoặc thuộc tính cho quy tắc tính toán phù hợp

Một quy tắc tính giá thường có nhiều trường hợp biên: không giảm giá, giảm toàn bộ, mức giảm ở giữa, làm tròn phần nhỏ nhất của tiền và giá trị rất lớn. Viết một test cho một ví dụ bình thường chưa đủ để chứng minh quy tắc đúng. Nhưng tạo hàng trăm ví dụ thủ công cũng khó đọc và dễ bỏ sót.

Trong Clean Architecture, quy tắc tính toán thuần nên nằm trong domain (value object, entity hoặc domain service) và được kiểm thử mà không cần HTTP, database hay broker. **Kiểm thử theo bảng (table-driven)** phù hợp khi ta biết trước các ví dụ quan trọng và kết quả mong đợi. **Kiểm thử theo thuộc tính (property-based)** phù hợp khi có thể phát biểu điều luôn đúng với một miền input rộng, rồi để công cụ sinh nhiều giá trị và tìm phản ví dụ.

Bài thuộc chương **Kiểm thử miền** của module Clean Architecture, tập trung vào việc chọn đúng phương pháp cho quy tắc tính toán. Ví dụ xuyên suốt là áp dụng phần trăm giảm giá cho một số tiền lưu bằng đơn vị nhỏ nhất (minor units), dùng số nguyên để tránh sai số floating point.

Sau bài học, bạn có thể:

- Chọn table-driven test cho ví dụ nghiệp vụ cụ thể và property-based test cho invariant tổng quát.
- Xây dựng test cho phép tính tiền có quy tắc làm tròn tường minh.
- Phát biểu các thuộc tính như giới hạn kết quả, tính đơn điệu và identity.
- Dùng generator, seed và shrinking để tìm và tái hiện phản ví dụ.
- Giữ test domain độc lập framework và infrastructure theo Dependency Rule.
- Tránh test trùng lặp, property quá yếu hoặc kiểm tra chi tiết triển khai.

## 1. Chọn phương pháp theo hình dạng của quy tắc

| Phương pháp | Câu hỏi phù hợp | Ví dụ | Điểm mạnh |
| --- | --- | --- | --- |
| **Table-driven** | Với input cụ thể này, kết quả phải chính xác là gì? | 10.000 đồng giảm 10% còn 9.000 đồng. | Dễ đọc, dễ review, diễn tả ví dụ nghiệp vụ và biên quan trọng. |
| **Property-based** | Với mọi input hợp lệ trong miền, điều gì luôn phải đúng? | Giá sau giảm không âm và không lớn hơn giá ban đầu. | Khám phá nhiều tổ hợp và biên mà người viết test không nghĩ tới. |
| **Example-based + property-based** | Có cả kết quả cụ thể lẫn invariant tổng quát? | Bảng kiểm tra rounding; property kiểm tra bounds và monotonicity. | Kết hợp tính dễ hiểu với độ bao phủ rộng. |

Không phải quy tắc nào cũng có property hữu ích. Nếu kết quả phụ thuộc bảng thuế, lịch ngày lễ hoặc chính sách do cơ quan bên ngoài quy định, một bộ ví dụ đã được domain expert xác nhận có thể là oracle đáng tin hơn một property tự suy diễn. Ngược lại, các phép tính có invariant toán học rõ ràng thường rất phù hợp với property-based testing.

## 2. Đặt quy tắc tính toán ở domain

Ta quy ước:

- Số tiền lưu bằng integer minor units; ví dụ VND dùng đồng, USD dùng cent.
- Tỷ lệ giảm giá lưu bằng basis points: 1 basis point (bp) = 0,01%; 1.000 bp = 10%; 10.000 bp = 100%.
- Chỉ chấp nhận subtotal không âm và tỷ lệ từ 0 đến 10.000 bp.
- Tiền giảm được làm tròn **half-up** đến minor unit gần nhất.
- Tiền sau giảm bằng subtotal trừ tiền giảm; không bao giờ âm.

Quy tắc làm tròn phải là quyết định nghiệp vụ được thống nhất. Nếu hệ thống chọn truncate, banker's rounding hoặc làm tròn ở từng dòng thay vì tổng đơn, phải thay cả implementation lẫn expected cases theo policy đó.

### 2.1. Value object và hàm domain thuần

~~~ts
// domain/money.ts
export class Money {
  // Allowlist minh họa; production lấy danh sách từ policy tiền tệ của domain.
  private static readonly supportedCurrencies = new Set([
    "VND",
    "USD",
    "JPY",
  ]);

  private constructor(
    readonly minorUnits: bigint,
    readonly currency: string,
  ) {
    Object.freeze(this);
  }

  static create(
    minorUnits: bigint,
    currency: string,
  ): Money {
    if (typeof minorUnits !== "bigint" || minorUnits < 0n) {
      throw new Error("MONEY_CANNOT_BE_NEGATIVE");
    }
    if (!Money.supportedCurrencies.has(currency)) {
      throw new Error("INVALID_CURRENCY");
    }
    return new Money(minorUnits, currency);
  }
}

// domain/discount-rate.ts
export class DiscountRate {
  private constructor(readonly basisPoints: number) {
    Object.freeze(this);
  }

  static create(basisPoints: number): DiscountRate {
    if (!Number.isSafeInteger(basisPoints) ||
        basisPoints < 0 ||
        basisPoints > 10_000) {
      throw new Error("INVALID_DISCOUNT_RATE");
    }
    return new DiscountRate(basisPoints);
  }
}

// domain/pricing.ts
import { Money } from "./money";
import { DiscountRate } from "./discount-rate";

export function applyDiscount(
  subtotal: Money,
  rate: DiscountRate,
): Money {
  const discountMinor = (
    subtotal.minorUnits * BigInt(rate.basisPoints) + 5_000n
  ) / 10_000n;

  return Money.create(
    subtotal.minorUnits - discountMinor,
    subtotal.currency,
  );
}
~~~

Đây là phép tính thuần: cùng input luôn cho cùng output, không đọc clock, config, database hoặc service bên ngoài. `BigInt` giữ chính xác số nguyên lớn; không chuyển tiền sang `number` hoặc `float`.

Constructor private bảo đảm caller tạo `Money` và `DiscountRate` qua factory. Ví dụ dùng exception cho input vi phạm invariant để ngắn gọn; dự án có thể dùng `Result`/typed error nếu đó là convention domain. Test sẽ xác minh cả miền hợp lệ lẫn input bị từ chối.

## 3. Table-driven test: ví dụ và biên có kết quả xác định

Table-driven test gom các trường hợp cùng cấu trúc thành dữ liệu. Mỗi dòng nêu input, kết quả mong đợi và có thể thêm lý do để người review hiểu policy.

~~~ts
// domain/pricing.table.test.ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { Money } from "./money";
import { DiscountRate } from "./discount-rate";
import { applyDiscount } from "./pricing";

const cases = [
  {
    name: "không giảm giá",
    subtotal: 10_000n,
    rate: 0,
    expected: 10_000n,
  },
  {
    name: "giảm 10 phần trăm",
    subtotal: 10_000n,
    rate: 1_000,
    expected: 9_000n,
  },
  {
    name: "giảm toàn bộ",
    subtotal: 10_000n,
    rate: 10_000,
    expected: 0n,
  },
  {
    name: "làm tròn half-up: 1 minor unit giảm 50 phần trăm",
    subtotal: 1n,
    rate: 5_000,
    expected: 0n,
  },
  {
    name: "làm tròn half-up: 3 minor units giảm 50 phần trăm",
    subtotal: 3n,
    rate: 5_000,
    expected: 1n,
  },
  {
    name: "subtotal lớn vẫn giữ chính xác số nguyên",
    subtotal: 9_000_000_000_000_001n,
    rate: 1_000,
    expected: 8_100_000_000_000_001n,
  },
] as const;

for (const item of cases) {
  test(item.name, () => {
    const result = applyDiscount(
      Money.create(item.subtotal, "VND"),
      DiscountRate.create(item.rate),
    );

    assert.equal(result.minorUnits, item.expected);
    assert.equal(result.currency, "VND");
  });
}

test("từ chối tỷ lệ giảm ngoài miền", () => {
  assert.throws(() => DiscountRate.create(-1));
  assert.throws(() => DiscountRate.create(10_001));
  assert.throws(() => DiscountRate.create(12.5));
});

test("từ chối tiền âm và currency sai", () => {
  assert.throws(() => Money.create(-1n, "VND"));
  assert.throws(() => Money.create(100 as unknown as bigint, "VND"));
  assert.throws(() => Money.create(100n, "VN"));
});
~~~

Các case được chọn có chủ đích:

- **0% và 100%** là hai đầu miền tỷ lệ.
- **10%** là ví dụ dễ đối chiếu với nghiệp vụ.
- **1 và 3 minor units ở 50%** phân biệt cách xử lý phần lẻ và xác nhận half-up.
- **Số tiền lớn** phát hiện lỗi khi implementation vô tình chuyển `BigInt` sang floating point.
- **Input không hợp lệ** xác minh factory bảo vệ invariant của value object.

Lưu ý: với half-up, 1 minor unit giảm 50% có discount 0,5, được làm tròn thành 1; do đó giá sau giảm là 0. Với 3 minor units, discount 1,5 làm tròn thành 2; giá sau giảm còn 1. Hai ví dụ này giúp khóa rõ chính sách tie-breaking.

## 4. Property-based test: kiểm tra điều luôn đúng

Một ví dụ xác nhận 10.000 giảm 10% còn 9.000. Nó không chứng minh các giá trị khác, các tỷ lệ khác hoặc các điểm làm tròn đều đúng. Property-based testing phát biểu invariant tổng quát và sinh nhiều input trong miền hợp lệ.

Với `applyDiscount`, có thể phát biểu:

1. **Bounded result:** \(0 \leq discounted \leq subtotal\).
2. **Currency preservation:** currency của kết quả giống currency đầu vào.
3. **Identity:** tỷ lệ 0 bp giữ nguyên subtotal.
4. **Full discount:** 10.000 bp đưa kết quả về 0.
5. **Monotonicity:** với cùng subtotal, tỷ lệ giảm lớn hơn không làm giá sau giảm tăng.
6. **Determinism:** cùng subtotal và rate luôn cho cùng kết quả.

### 4.1. Sinh input bằng fast-check

~~~ts
// domain/pricing.property.test.ts
import { test } from "node:test";
import assert from "node:assert/strict";
import fc from "fast-check";
import { Money } from "./money";
import { DiscountRate } from "./discount-rate";
import { applyDiscount } from "./pricing";

const subtotalArb = fc.bigInt({
  min: 0n,
  max: 10n ** 24n,
});
const rateArb = fc.integer({
  min: 0,
  max: 10_000,
});
const currencyArb = fc.constantFrom("VND", "USD", "JPY");

test("giá sau giảm luôn nằm trong [0, subtotal]", () => {
  fc.assert(
    fc.property(subtotalArb, rateArb, (subtotal, rate) => {
      const result = applyDiscount(
        Money.create(subtotal, "VND"),
        DiscountRate.create(rate),
      );

      assert.ok(result.minorUnits >= 0n);
      assert.ok(result.minorUnits <= subtotal);
      assert.equal(result.currency, "VND");
    }),
    { numRuns: 1_000 },
  );
});

test("0 bp giữ nguyên subtotal", () => {
  fc.assert(
    fc.property(subtotalArb, (subtotal) => {
      const result = applyDiscount(
        Money.create(subtotal, "USD"),
        DiscountRate.create(0),
      );
      assert.equal(result.minorUnits, subtotal);
    }),
  );
});

test("10000 bp đưa giá sau giảm về zero", () => {
  fc.assert(
    fc.property(subtotalArb, (subtotal) => {
      const result = applyDiscount(
        Money.create(subtotal, "USD"),
        DiscountRate.create(10_000),
      );
      assert.equal(result.minorUnits, 0n);
    }),
  );
});

test("giữ nguyên currency với mọi loại tiền được hỗ trợ", () => {
  fc.assert(
    fc.property(subtotalArb, rateArb, currencyArb, (subtotal, rate, currency) => {
      const result = applyDiscount(
        Money.create(subtotal, currency),
        DiscountRate.create(rate),
      );
      assert.equal(result.currency, currency);
    }),
  );
});

test("cùng input luôn cho cùng output", () => {
  fc.assert(
    fc.property(subtotalArb, rateArb, currencyArb, (subtotal, rate, currency) => {
      const input = Money.create(subtotal, currency);
      const discount = DiscountRate.create(rate);
      const first = applyDiscount(input, discount);
      const second = applyDiscount(input, discount);

      assert.equal(first.minorUnits, second.minorUnits);
      assert.equal(first.currency, second.currency);
    }),
  );
});

test("tăng tỷ lệ giảm không làm giá sau giảm tăng", () => {
  fc.assert(
    fc.property(
      subtotalArb,
      rateArb,
      rateArb,
      (subtotal, firstRate, secondRate) => {
        const lower = Math.min(firstRate, secondRate);
        const higher = Math.max(firstRate, secondRate);
        const lowerPrice = applyDiscount(
          Money.create(subtotal, "VND"),
          DiscountRate.create(lower),
        ).minorUnits;
        const higherPrice = applyDiscount(
          Money.create(subtotal, "VND"),
          DiscountRate.create(higher),
        ).minorUnits;

        assert.ok(higherPrice <= lowerPrice);
      },
    ),
    { numRuns: 2_000 },
  );
});
~~~

`fast-check` sinh input, chạy property nhiều lần và thu nhỏ (shrink) input khi tìm thấy phản ví dụ. Ví dụ, nếu lỗi chỉ xảy ra ở subtotal nhỏ và rate đúng 5.000 bp, shrinking có thể đưa ra một cặp giá trị rất nhỏ để tái hiện và dễ hiểu.

`numRuns` là số mẫu được chạy trong một lần test, không phải bằng chứng toán học cho mọi input. Chọn miền generator có chủ đích: bao gồm 0, giá trị sát biên, giá trị lớn và những tỷ lệ gây tie khi làm tròn. Table-driven tests vẫn cần giữ các ví dụ đã được domain expert xác nhận.

### 4.2. Test tính đơn điệu theo từng cặp rate

Property monotonicity trong ví dụ so sánh hai rate bất kỳ sau khi sắp xếp. Nó kiểm tra quan hệ giữa hai lần tính, không phụ thuộc một expected amount cụ thể. Nếu implementation dùng rounding không nhất quán hoặc nhầm chiều tỷ lệ, test có cơ hội tìm phản ví dụ.

### 4.3. Đừng viết property chỉ nhắc lại implementation

Property yếu:

~~~ts
fc.assert(
  fc.property(subtotalArb, rateArb, (subtotal, rate) => {
    const result = applyDiscount(
      Money.create(subtotal, "VND"),
      DiscountRate.create(rate),
    );
    assert.equal(typeof result.minorUnits, "bigint");
  }),
);
~~~

Property này chỉ kiểm tra kiểu dữ liệu, không kiểm tra quy tắc giảm giá. Property tốt diễn đạt điều người dùng nghiệp vụ kỳ vọng: kết quả có giới hạn, 0% là identity, 100% là zero và tỷ lệ tăng không làm giá tăng.

## 5. Bổ sung property về rounding và sai số cho phép

Khi policy quy định half-up, có thể kiểm tra discount được làm tròn gần giá trị lý tưởng trong giới hạn nửa minor unit. Tránh dùng floating point để tạo oracle; chuyển công thức về số nguyên:

~~~ts
test("discount half-up lệch không quá nửa minor unit", () => {
  fc.assert(
    fc.property(subtotalArb, rateArb, (subtotal, rate) => {
      const result = applyDiscount(
        Money.create(subtotal, "VND"),
        DiscountRate.create(rate),
      );
      const actualDiscount = subtotal - result.minorUnits;
      const scaledIdeal = subtotal * BigInt(rate);

      // discount = round-half-up(subtotal * rate / 10000)
      // Điều kiện số nguyên tương đương:
      // 2 * |actual * 10000 - scaledIdeal| <= 10000.
      const error = (
        actualDiscount * 10_000n - scaledIdeal
      );
      assert.ok(error >= -5_000n && error <= 5_000n);
    }),
  );
});
~~~

Property này diễn đạt sai số làm tròn theo đơn vị nguyên đã scale. Nếu policy thay đổi sang rounding mode khác, property và table cases phải thay đổi cùng nhau. Đừng giữ một test rounding dựa trên assumption cũ sau khi nghiệp vụ thay đổi.

## 6. Tổ chức test để giữ Dependency Rule

Domain test chỉ cần import domain types/functions và test framework. Nó không cần:

- Khởi động HTTP server hoặc broker.
- Kết nối database thật khi kiểm tra một phép tính thuần.
- Mock repository nếu domain function không gọi repository.
- Đọc environment variable hoặc clock hệ thống.
- Tạo JWT, request, ORM entity hoặc framework context.

Ví dụ cấu trúc:

~~~text
src/
  domain/
    money.ts
    discount-rate.ts
    pricing.ts
  application/
    checkout/
      calculate-order-total.ts
  adapters/
    http/
    persistence/
test/
  domain/
    pricing.table.test.ts
    pricing.property.test.ts
~~~

Test import từ `domain/**` đi vào vòng trong. Nếu domain test phải dựng Express, PostgreSQL hoặc message broker chỉ để kiểm tra công thức, đó là tín hiệu domain đang phụ thuộc sai chiều hoặc phép tính chưa được tách thành policy thuần.

Application test có thể kiểm tra use case gọi domain function đúng lúc và xử lý output port phù hợp; persistence integration test xác minh mapping/transaction. Mỗi tầng trả lời một câu hỏi khác nhau.

## 7. Kiểm soát generator, seed và khả năng tái hiện lỗi

Property-based test có thể thất bại với input ngẫu nhiên. Để biến lỗi thành regression test:

1. Giữ nguyên output của test runner: seed, path/iteration và counterexample.
2. Chạy lại với seed/path mà thư viện cung cấp để tái hiện.
3. Rút counterexample thành một table-driven case có tên diễn tả lỗi.
4. Sửa implementation và chạy lại cả example-based lẫn property-based tests.
5. Không thay seed cố định chỉ để test “xanh” nếu lỗi vẫn chưa được giải thích.

Có thể dùng seed cố định trong CI để kết quả dễ tái hiện, nhưng vẫn cần đủ số lần chạy và nhiều miền input. Một số dự án chạy số vòng lớn hơn ở nightly pipeline; test pull request giữ thời gian phản hồi ngắn.

Không dùng generator chỉ tạo dữ liệu “đẹp” như số dương nhỏ, tỷ lệ tròn 10% hoặc string ASCII đơn giản nếu quy tắc có thể gặp số lớn, biên 0, giá trị lẻ, Unicode hoặc dữ liệu bất thường. Generator phải phản ánh miền đầu vào hợp lệ và các vùng rủi ro.

## 8. Những lỗi thường gặp

| Lỗi | Vì sao không hiệu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ có một happy-path test. | Không kiểm tra biên và rounding. | Bổ sung table cases cho 0, max, tie và số lớn. |
| Dùng `number` cho tiền. | Floating point có thể làm sai kết quả. | Integer minor units/decimal arithmetic phù hợp domain. |
| Property kiểm tra implementation detail. | Test có thể xanh dù policy sai. | Phát biểu invariant từ góc nhìn nghiệp vụ. |
| Generator bỏ qua biên. | Nhiều mẫu vẫn không chạm vùng dễ lỗi. | Sinh 0, max, sát biên và giá trị gây tie. |
| Property quá rộng nhưng oracle yếu. | Test phức tạp mà không phát hiện lỗi thật. | Chọn ít property mạnh, có ý nghĩa. |
| Table và property mâu thuẫn. | Không rõ policy nào là nguồn sự thật. | Xác định rounding/overflow policy trước rồi đồng bộ test. |
| Seed lỗi bị bỏ đi. | Lỗi khó tái hiện và có thể xuất hiện lại. | Ghi seed/counterexample, thêm regression case. |
| Mock quá nhiều trong domain test. | Che mất hành vi thực và làm test khó đọc. | Test pure function/value object trực tiếp. |
| Dùng property test thay mọi example. | Khó giải thích một quy tắc cụ thể cho reviewer. | Giữ table cases cho quyết định nghiệp vụ quan trọng. |

## 9. Checklist review

- [ ] Quy tắc tính toán được đặt trong domain/value object/domain service phù hợp.
- [ ] Miền input hợp lệ và invalid cases được định nghĩa rõ.
- [ ] Đơn vị tiền, độ chính xác và rounding mode được ghi thành policy.
- [ ] Không dùng floating point cho tiền nếu domain cần độ chính xác thập phân.
- [ ] Table-driven cases bao phủ happy path, biên và kết quả nghiệp vụ quan trọng.
- [ ] Property-based tests phát biểu invariant tổng quát, không lặp lại implementation.
- [ ] Generator bao phủ miền hợp lệ, giá trị sát biên và số lớn.
- [ ] Có property cho bounds, identity, monotonicity hoặc các invariant phù hợp khác.
- [ ] Seed/counterexample có thể lưu và tái hiện.
- [ ] Counterexample quan trọng được chuyển thành regression example có tên.
- [ ] Domain tests không cần database, broker, HTTP hoặc framework.
- [ ] Application và persistence được kiểm thử riêng ở boundary tương ứng.
- [ ] CI chạy test ổn định với thời gian hợp lý; vòng chạy mở rộng có thể đặt ở pipeline riêng.

## Kết luận

Table-driven testing trả lời câu hỏi **“với ví dụ này, kết quả phải là gì?”**; property-based testing trả lời **“điều gì luôn đúng trên toàn miền input hợp lệ?”**. Với quy tắc giảm giá, bảng test khóa các trường hợp 0%, 100%, rounding và số tiền lớn; property test kiểm tra bounds, identity, currency và monotonicity trên nhiều input được sinh tự động.

Đặt phép tính thuần trong domain giúp cả hai loại test chạy nhanh và không phụ thuộc infrastructure. Khi property tìm ra phản ví dụ, lưu seed và chuyển trường hợp quan trọng thành regression test. Kết hợp ví dụ nghiệp vụ rõ ràng với invariant tổng quát giúp bảo vệ chính sách tính toán khi hệ thống được refactor hoặc thay đổi adapter.
