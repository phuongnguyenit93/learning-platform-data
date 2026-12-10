# Định dạng thời gian, tiền tệ, nhãn và thông báo theo ngữ cảnh hiển thị

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **sự thật nghiệp vụ** của entity/use case với **cách biểu diễn cho người dùng** do presenter quyết định.
2. Thiết kế response model và presentation context có ngôn ngữ, vùng hiển thị, múi giờ, độ chi tiết và quyền công bố thông tin rõ ràng.
3. Định dạng **thời gian** theo múi giờ IANA và locale mà không biến đổi thời điểm gốc; phân biệt instant, ngày lịch, offset và quy tắc thời gian nghiệp vụ.
4. Định dạng **tiền tệ** theo đơn vị, độ chính xác và quy tắc hiển thị, tránh mất tiền vì làm tròn hoặc dùng kiểu số không phù hợp.
5. Ánh xạ **mã trạng thái, nhãn và thông báo** từ response model sang view model một cách nhất quán, có khả năng bản địa hóa và kiểm soát thông tin được công bố.
6. Kiểm thử presenter độc lập HTTP server, cơ sở dữ liệu và framework; giữ các phụ thuộc đúng chiều theo **Dependency Rule** của Clean Architecture.

## 1. Presenter biến kết quả nghiệp vụ thành điều người dùng nhìn thấy

Trong Clean Architecture, entity và use case trả lời các câu hỏi nghiệp vụ:

- Một đơn hàng hiện có trạng thái **AWAITING_PAYMENT** hay **PAID**?
- Tổng tiền được xác định là bao nhiêu **VND**?
- Đơn được tạo vào **thời điểm nào** trên trục thời gian?
- Truy cập có được phép không? Use case thành công hay bị từ chối với mã lý do nào?

Người dùng lại cần một biểu diễn phù hợp với ngữ cảnh:

- **vi-VN**, múi giờ **Asia/Ho_Chi_Minh**: nhãn “Chờ thanh toán”, số tiền hiển thị theo quy ước tiếng Việt, thời điểm là giờ địa phương của người xem.
- **en-US**, múi giờ **America/Los_Angeles**: nhãn “Awaiting payment”, định dạng tiền và thời gian theo locale tương ứng.
- **Giao diện rút gọn:** chỉ cần tổng tiền, nhãn trạng thái và thời gian ngắn.
- **Giao diện chi tiết:** thêm ngày giờ đầy đủ, múi giờ, lời nhắc hoặc ngữ cảnh giải thích.

**Presenter** nằm ở vòng interface adapters và làm nhiệm vụ chuyển **response model của application** thành **view model hoặc transport response**. Nó có thể được cài như một lớp triển khai output boundary hoặc như một hàm chuyển đổi dữ liệu thuần được controller gọi sau khi use case trả kết quả.

Định dạng là một **trách nhiệm kỹ thuật có ý nghĩa trải nghiệm**, không phải việc xác định lại chính sách nghiệp vụ. Presenter không được tự hỏi database xem đơn đã thanh toán chưa, đổi trạng thái đơn hay tính lại số tiền cần thu bằng các quy tắc kinh doanh chưa có trong use case.

### Phân biệt bốn lớp dữ liệu

| Lớp dữ liệu | Ví dụ | Ai sở hữu? | Có nên đổi theo locale không? |
| --- | --- | --- | --- |
| **Domain value** | MoneyVnd(2500000), trạng thái AWAITING_PAYMENT | Domain | Không đổi ý nghĩa hoặc giá trị |
| **Application response model** | Mã đơn, mốc thời gian UTC, Money, trạng thái, mã lỗi | Use case/application | Thường không |
| **Presentation context** | vi-VN, Asia/Ho_Chi_Minh, chế độ compact | Tầng giao tiếp / sở thích người dùng đã xác thực | Có |
| **View model / HTTP DTO** | “2.500.000 ₫”, “Chờ thanh toán”, thời gian địa phương | Presenter / interface adapter | Có, theo hợp đồng hiển thị |

Tên lớp chỉ mang tính gợi ý. Một ứng dụng nhỏ có thể dùng kiểu dữ liệu thuần thay vì tạo nhiều class, miễn ranh giới sở hữu và phụ thuộc không bị đảo ngược.

## 2. Vì sao không định dạng trong entity hoặc use case?

Hãy xét phương thức sau:

~~~typescript
// Ví dụ có chủ ý minh họa thiết kế yếu.
class Order {
  totalVnd = 2500000;
  status = "AWAITING_PAYMENT";

  displayTotal(): string {
    return this.totalVnd.toLocaleString("vi-VN") + " ₫";
  }

  displayStatus(): string {
    return this.status === "AWAITING_PAYMENT"
      ? "Chờ thanh toán"
      : "Đã thanh toán";
  }
}
~~~

Thiết kế này khiến Order phụ thuộc vào ngôn ngữ và cách đặt nhãn của một giao diện. Nếu một ứng dụng di động cần tiếng Anh, một email cần định dạng ngắn, hoặc sản phẩm đổi bản dịch, domain có thể phải sửa và triển khai lại chỉ vì yêu cầu hiển thị. Tệ hơn, nhánh else trên gán nhãn “Đã thanh toán” cho mọi trạng thái khác, kể cả CANCELLED.

Các quyết định nên được tách:

- **Domain:** trạng thái nào tồn tại, chuyển trạng thái nào hợp lệ, số tiền có đơn vị và bất biến nào.
- **Use case:** kết quả nào được công bố cho người gọi, có quyền xem dữ liệu nào, mã lỗi ứng dụng là gì.
- **Presenter:** mã trạng thái được đặt nhãn ra sao, định dạng tiền và thời gian thế nào, văn bản giải thích nào phù hợp với ngữ cảnh được phép.
- **Controller/transport adapter:** locale, timezone, kênh giao tiếp được chọn và xác thực như thế nào; HTTP status, JSON và header được tạo ở đâu.

### Phép thử thay đổi

Nếu đổi **ngôn ngữ hiển thị** mà phải sửa Order entity hoặc OrderRepository, ranh giới có khả năng đặt sai. Nếu đổi **giới hạn miễn phí vận chuyển** mà chỉ sửa file bản dịch, logic nghiệp vụ cũng đang bị đặt sai. Một presenter tốt giúp hai loại thay đổi này độc lập.

## 3. Tình huống xuyên suốt: trình bày kết quả xem đơn hàng

Xét use case **ShowOrderDetail**. Trong ví dụ, bản ghi đáng tin cậy của đơn chứa:

- Mã đơn **O-17**.
- Tổng tiền **2.500.000 VND**.
- Thời điểm tạo **2026-01-15T02:30:00.000Z** (UTC).
- Trạng thái **AWAITING_PAYMENT**.

Giả định use case đã kiểm tra đơn tồn tại và người yêu cầu có quyền xem. Presenter nhận kết quả ứng dụng, **không** tự đi tìm dữ liệu bổ sung hoặc quyết định quyền truy cập.

~~~text
Sự thật nghiệp vụ:
orderId = O-17
total = 2500000 VND
createdAt = 2026-01-15T02:30:00.000Z
status = AWAITING_PAYMENT

Ngữ cảnh A:
locale = vi-VN
timeZone = Asia/Ho_Chi_Minh
view = detail

Ngữ cảnh B:
locale = en-US
timeZone = America/Los_Angeles
view = compact
~~~

Cùng một instant UTC ứng với **09:30 ngày 15/01/2026** tại Thành phố Hồ Chí Minh và **18:30 ngày 14/01/2026** tại Los Angeles (thời điểm ví dụ nằm trong giờ chuẩn của California). Hai ngày địa phương khác nhau **không có nghĩa dữ liệu đơn hàng thay đổi**.

Hình thức chuỗi ngày giờ và ký hiệu VND có thể khác nhau tùy locale/runtime; không nên tự ghép bằng một khuôn chữ cố định khi định dạng cần hỗ trợ nhiều vùng. Trong code, dùng **Intl.DateTimeFormat** và **Intl.NumberFormat** để tạo biểu diễn theo thông tin locale được cung cấp.

### Luồng kiến trúc

~~~mermaid
flowchart LR
    CLIENT["Web / CLI / Mobile"] --> CTRL["Controller / input adapter"]
    CTRL --> UC["ShowOrderDetail use case"]
    UC --> DOM["Domain value objects"]
    UC --> PORT["OrderReader port"]
    PERSIST["Persistence adapter"] -.->|implements| PORT
    PERSIST --> DB[("Storage")]
    UC --> RESULT["Application result"]
    CTRL --> CTX["Presentation context"]
    RESULT --> PRES["Presenter"]
    CTX --> PRES
    PRES --> VIEW["View model / response DTO"]
    VIEW --> CLIENT
~~~

Mũi tên chính cho thấy **luồng dữ liệu khi chạy**. Xét **hướng phụ thuộc mã nguồn**, controller, presenter và persistence adapter thuộc vòng ngoài nên có thể import kiểu application/domain. Application và domain **không** import presenter, controller, Intl formatter của UI, JSON DTO, ORM hay database driver.

## 4. Ngữ cảnh hiển thị là dữ liệu đầu vào có nguồn gốc rõ ràng

**Presentation context** không đồng nghĩa với **business context**. Nó cho biết cách nhìn dữ liệu, không quyết định một giao dịch có được phép diễn ra hay không.

| Thuộc tính | Ý nghĩa | Nguồn hợp lý | Điều cần tránh |
| --- | --- | --- | --- |
| **locale** | Ngôn ngữ và quy ước trình bày | Sở thích tài khoản hoặc lựa chọn được hỗ trợ từ Accept-Language | Cho locale đổi số tiền/currency thực |
| **timeZone** | Múi giờ để đổi instant thành giờ người xem | Sở thích người dùng, cấu hình phiên, chọn lựa được kiểm tra | Dùng timezone máy chủ một cách ngầm định |
| **density / channel** | Cần chuỗi ngắn hay đầy đủ; web/CLI/email | Route hoặc ngữ cảnh giao tiếp | Đưa kích thước UI vào use case |
| **audience** | Bối cảnh hiển thị công khai/nội bộ | Quyền đã được application xác định, chính sách công bố dữ liệu | Tin role tự khai trong query parameter |
| **accessibility needs** | Nội dung cho screen reader, nhãn rõ nghĩa | Cài đặt giao diện | Chỉ dùng màu/icon không có text |
| **calendar / numbering** | Quy ước lịch và chữ số nếu sản phẩm hỗ trợ | Chính sách locale đã xác định | Mặc định mọi người dùng cùng hệ lịch và chữ số |

Nên có **mặc định được công bố** nếu không biết sở thích người dùng, ví dụ vi-VN và Asia/Ho_Chi_Minh cho một sản phẩm chỉ vận hành ở Việt Nam. Nhưng đó là **lựa chọn của sản phẩm**, không phải kết luận rằng mọi người dùng nói tiếng Việt đều sống tại Việt Nam hay mọi người dùng ở Việt Nam đều muốn giờ Việt Nam.

### Nguồn ngữ cảnh cần được kiểm soát

- HTTP **Accept-Language** là gợi ý ngôn ngữ của client, không phải bằng chứng về quốc gia, timezone hoặc quyền truy cập.
- Query parameter timezone có thể được chấp nhận theo hợp đồng, nhưng cần validate tên múi giờ IANA và có giới hạn phù hợp; chuỗi tùy ý có thể làm formatter phát sinh lỗi.
- Header hoặc body tự khai **isAdmin** không thể cấp quyền hiển thị dữ liệu nhạy cảm.
- Khi người dùng có hồ sơ sở thích, cần xác định rõ thứ tự ưu tiên giữa hồ sơ, lựa chọn hiện tại và mặc định hệ thống.

Presenter có thể nhận một context **đã được chuẩn hóa** từ adapter và chỉ làm nhiệm vụ format. Việc phân tích Accept-Language có trọng số, kiểm tra principal và ngăn dữ liệu độc hại thuộc về tầng giao tiếp.

## 5. Domain và response model: giữ dữ liệu có cấu trúc, chưa format

Ví dụ code dùng TypeScript (ES2020+ cho BigInt) và các API Intl chuẩn. Khi triển khai thực tế, mỗi block có chú thích file logic và cần được đưa vào project có cấu hình build, runtime và type checking phù hợp.

### 5.1. Value Object MoneyVnd

Trong ví dụ này, tiền được lưu là **số nguyên đơn vị VND**, không có xu lẻ. Domain bảo vệ giá trị và không chứa thông tin ngôn ngữ:

~~~typescript
// domain/MoneyVnd.ts
export class MoneyVnd {
  constructor(public readonly units: bigint) {
    if (units < 0n) {
      throw new Error("NEGATIVE_MONEY");
    }
    Object.freeze(this);
  }

  plus(other: MoneyVnd): MoneyVnd {
    return new MoneyVnd(this.units + other.units);
  }
}
~~~

MoneyVnd(2500000n) là **sự thật về tiền**, còn chuỗi “2.500.000 ₫” hoặc biểu diễn theo en-US là **hình thức trình bày**. Dùng BigInt giúp tránh tự động làm tròn những số nguyên vượt miền an toàn của JavaScript Number; không chuyển BigInt sang Number chỉ để dùng formatter.

Khi làm việc với nhiều tiền tệ, miền nên có value object gồm **amount và currency** (cùng quy ước đơn vị nhỏ nhất/scale được xác định), thay vì cho presenter suy currency từ locale. Locale chỉ thay đổi **cách biểu diễn**; nó **không** chuyển 100 USD thành VND.

### 5.2. Use case cung cấp dữ liệu, không cung cấp bản dịch

~~~typescript
// application/ShowOrderDetail.ts
import { MoneyVnd } from "../domain/MoneyVnd";

export type OrderState =
  | "AWAITING_PAYMENT"
  | "PAID"
  | "CANCELLED";

export type OrderSnapshot = Readonly<{
  id: string;
  ownerId: string;
  createdAtEpochMs: number;
  total: MoneyVnd;
  state: OrderState;
}>;

export type ShowOrderInput = Readonly<{
  orderId: string;
  actorId: string;
}>;

export type ShowOrderResult =
  | Readonly<{
      kind: "FOUND";
      data: {
        id: string;
        createdAtEpochMs: number;
        total: MoneyVnd;
        state: OrderState;
      };
    }>
  | Readonly<{
      kind: "REJECTED";
      reason: "ORDER_NOT_FOUND" | "FORBIDDEN";
    }>;

export interface OrderReader {
  findById(id: string): Promise<OrderSnapshot | null>;
}

export interface ShowOrderInputBoundary {
  execute(input: ShowOrderInput): Promise<ShowOrderResult>;
}

export class ShowOrderDetail implements ShowOrderInputBoundary {
  constructor(private readonly orders: OrderReader) {}

  async execute(input: ShowOrderInput): Promise<ShowOrderResult> {
    const order = await this.orders.findById(input.orderId);
    if (!order) {
      return { kind: "REJECTED", reason: "ORDER_NOT_FOUND" };
    }
    if (order.ownerId !== input.actorId) {
      return { kind: "REJECTED", reason: "FORBIDDEN" };
    }

    return {
      kind: "FOUND",
      data: {
        id: order.id,
        createdAtEpochMs: order.createdAtEpochMs,
        total: order.total,
        state: order.state
      }
    };
  }
}
~~~

Những quyết định có chủ ý:

1. Use case nhận **actorId đã xác thực** từ input adapter, tự quyết định có được xem đơn hay không.
2. **createdAtEpochMs** là một instant biểu diễn bằng mili-giây từ Unix epoch UTC, không phải chuỗi ngày giờ đã bản địa hóa.
3. **total** vẫn là MoneyVnd, không phải String có dấu phân cách hàng nghìn.
4. **state** là mã nghiệp vụ có ý nghĩa ổn định; không phụ thuộc bản dịch.
5. Application result **không chứa ownerId** vì nó không cần được công bố cho presenter.
6. Use case không import Intl, HTTP status, JSON response hoặc React/Vue component.

Đây là use case đọc dữ liệu đơn giản; với dữ liệu nhạy cảm, hệ thống thật cần kiểm soát quyền, dữ liệu được phép xuất và consistency của bản ghi theo nghiệp vụ. Presenter không được nhận mọi field của entity rồi tự quyết định quyền truy cập ở phút cuối.

## 6. Presenter định dạng theo context mà không sửa kết quả

Chúng ta dùng hai locale và ba timezone **được hỗ trợ trong ví dụ**. Trong sản phẩm quốc tế, danh sách có thể lớn hơn, nhưng luôn cần chiến lược fallback rõ ràng và xác định môi trường có dữ liệu locale/ICU tương ứng.

### 6.1. Context và nhãn có bản dịch

~~~typescript
// adapters/presentation/PresentationContext.ts
export type DisplayLocale = "vi-VN" | "en-US";
export type DisplayTimeZone =
  | "UTC"
  | "Asia/Ho_Chi_Minh"
  | "America/Los_Angeles";
export type DisplayDensity = "compact" | "detail";

export type PresentationContext = Readonly<{
  locale: DisplayLocale;
  timeZone: DisplayTimeZone;
  density: DisplayDensity;
}>;
~~~

~~~typescript
// adapters/presentation/OrderLabels.ts
import type {
  OrderState
} from "../../application/ShowOrderDetail";
import type { DisplayLocale }
  from "./PresentationContext";

export type PublicErrorCode = "ORDER_NOT_FOUND";

type CopySet = Readonly<{
  status: Readonly<Record<OrderState, string>>;
  hint: Readonly<Record<OrderState, string>>;
  errors: Readonly<Record<PublicErrorCode, string>>;
}>;

export const COPY: Readonly<Record<DisplayLocale, CopySet>> = {
  "vi-VN": {
    status: {
      AWAITING_PAYMENT: "Chờ thanh toán",
      PAID: "Đã thanh toán",
      CANCELLED: "Đã hủy"
    },
    hint: {
      AWAITING_PAYMENT: "Đơn hàng đang chờ hoàn tất thanh toán.",
      PAID: "Khoản thanh toán đã được ghi nhận.",
      CANCELLED: "Đơn hàng này đã được hủy."
    },
    errors: {
      ORDER_NOT_FOUND: "Không tìm thấy đơn hàng."
    }
  },
  "en-US": {
    status: {
      AWAITING_PAYMENT: "Awaiting payment",
      PAID: "Paid",
      CANCELLED: "Cancelled"
    },
    hint: {
      AWAITING_PAYMENT: "This order is awaiting payment.",
      PAID: "Payment has been recorded.",
      CANCELLED: "This order has been cancelled."
    },
    errors: {
      ORDER_NOT_FOUND: "Order not found."
    }
  }
};
~~~

Các nhãn được đặt trong **catalog do tầng presentation sở hữu**, không phải trong entity hoặc enum business. Dùng Record<OrderState, string> giúp TypeScript nhắc cập nhật bản dịch khi bổ sung trạng thái mới (với dữ liệu runtime lạ từ bên ngoài vẫn cần validation ở adapter).

**Nhãn không phải quyết định nghiệp vụ.** Presenter có thể giải thích “Chờ thanh toán”, nhưng không được suy ra người này **được phép thanh toán ngay** chỉ vì trạng thái AWAITING_PAYMENT. Việc hiển thị nút hành động được phép phải dựa vào capability/permission do use case cung cấp hoặc endpoint quyết định độc lập.

### 6.2. Formatter thời gian và VND

~~~typescript
// adapters/presentation/OrderFormatters.ts
import { MoneyVnd } from "../../domain/MoneyVnd";
import type { PresentationContext }
  from "./PresentationContext";

export function formatOrderTime(
  epochMs: number,
  context: PresentationContext
): string {
  if (!Number.isSafeInteger(epochMs) ||
      !Number.isFinite(new Date(epochMs).getTime())) {
    throw new Error("INVALID_INSTANT");
  }

  const formatter = new Intl.DateTimeFormat(context.locale, {
    timeZone: context.timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23"
  });

  const localized = formatter.format(new Date(epochMs));

  // Bản chi tiết ghi rõ múi giờ để tránh đọc sai ý nghĩa.
  return context.density === "detail"
    ? localized + " (" + context.timeZone + ")"
    : localized;
}

export function formatVnd(
  amount: MoneyVnd,
  context: PresentationContext
): string {
  return new Intl.NumberFormat(context.locale, {
    style: "currency",
    currency: "VND",
    currencyDisplay: "symbol",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0
  }).format(amount.units);
}
~~~

Hai hàm này **không thay đổi tổng tiền hay thời điểm**. Chúng chỉ tạo chuỗi hiển thị. Tên múi giờ đặt ở cuối bản detail là quyết định UX đơn giản; trong UI thực tế có thể dùng nhãn múi giờ được dịch hoặc thông tin offset phù hợp.

Intl.DateTimeFormat sẽ áp dụng quy tắc múi giờ khi đổi instant sang lịch địa phương. Intl.NumberFormat định dạng ký hiệu tiền, khoảng cách, dấu phân cách theo locale. **Không tự đoán chính xác chuỗi cuối theo mọi môi trường ICU/CLDR**; đặc biệt có thể xuất hiện dấu cách không ngắt dòng hoặc ký hiệu tiền khác nhau theo dữ liệu locale.

### 6.3. Presenter tạo HTTP view model

~~~typescript
// adapters/http/ShowOrderHttpPresenter.ts
import type {
  ShowOrderResult
} from "../../application/ShowOrderDetail";
import type {
  PresentationContext
} from "../presentation/PresentationContext";
import { COPY } from "../presentation/OrderLabels";
import {
  formatOrderTime, formatVnd
} from "../presentation/OrderFormatters";

export type HttpView = Readonly<{
  status: number;
  body: unknown;
}>;

export class ShowOrderHttpPresenter {
  constructor(
    private readonly context: PresentationContext
  ) {}

  toHttp(result: ShowOrderResult): HttpView {
    const copy = COPY[this.context.locale];

    if (result.kind === "REJECTED") {
      // Không tiết lộ đơn hàng của người khác có tồn tại hay không.
      return {
        status: 404,
        body: {
          code: "ORDER_NOT_FOUND",
          message: copy.errors.ORDER_NOT_FOUND
        }
      };
    }

    const order = result.data;
    const amount = {
      value: order.total.units.toString(),
      currency: "VND",
      display: formatVnd(order.total, this.context)
    };

    const when = new Date(order.createdAtEpochMs);
    if (!Number.isFinite(when.getTime())) {
      throw new Error("INVALID_INSTANT");
    }

    return {
      status: 200,
      body: {
        orderId: order.id,
        createdAt: when.toISOString(),
        createdAtDisplay: formatOrderTime(
          order.createdAtEpochMs, this.context
        ),
        total: amount,
        status: {
          code: order.state,
          label: copy.status[order.state]
        },
        hint: this.context.density === "detail"
          ? copy.hint[order.state]
          : null
      }
    };
  }
}
~~~

Trong phản hồi này:

- **createdAt** là ISO 8601 UTC phục vụ máy đọc và tránh phụ thuộc múi giờ.
- **createdAtDisplay** là chuỗi dành cho người dùng theo locale và timezone.
- **total.value** là số nguyên VND ở dạng chuỗi; có thể dùng để truyền chính xác qua JSON mà không ép BigInt thành JavaScript Number.
- **total.currency** là mã đơn vị thực của số tiền; presenter không lấy từ locale.
- **total.display** là chuỗi hiển thị có ký hiệu và dấu phân cách theo locale.
- **status.code** là mã ổn định, **status.label** là bản dịch; không đảo ngược bằng cách parse nhãn để quyết định nghiệp vụ.
- **hint** chỉ là chú thích theo context; nó không tự cấp quyền hay kích hoạt hành động.

BigInt không được JSON.stringify trực tiếp trong cấu trúc JSON thông thường. Bởi vậy presenter **chủ động chuyển BigInt sang chuỗi** trước khi trả body cho HTTP adapter. Không trả nguyên MoneyVnd hoặc object của domain với kỳ vọng framework tự chọn cấu trúc hiển thị.

**Bảo vệ runtime:** nếu database trả mã trạng thái không nằm trong OrderState, adapter khôi phục dữ liệu phải phát hiện thay vì để presenter xuất nhãn undefined. Nếu use case thật có thể trả một trạng thái mới, phải cập nhật contract và bản dịch phù hợp trước khi công bố.

## 7. Controller chọn context và lắp presenter vào luồng

Presenter không nên tự đọc cookie, header HTTP hoặc singleton chứa currentUser. Tầng giao tiếp/những thành phần cấu hình nguồn sở thích chọn **PresentationContext đã được chuẩn hóa**, rồi truyền vào presenter.

~~~typescript
// adapters/http/SelectPresentationContext.ts
import type {
  DisplayLocale,
  DisplayTimeZone,
  PresentationContext
} from "../presentation/PresentationContext";

const supportedZones: readonly DisplayTimeZone[] = [
  "Asia/Ho_Chi_Minh",
  "America/Los_Angeles",
  "UTC"
];

export function selectContext(input: {
  preferredLocale?: string;
  preferredTimeZone?: string;
  density?: string;
}): PresentationContext {
  const locale: DisplayLocale =
    input.preferredLocale === "en-US"
      ? "en-US" : "vi-VN";

  const timeZone: DisplayTimeZone =
    supportedZones.includes(
      input.preferredTimeZone as DisplayTimeZone
    )
      ? input.preferredTimeZone as DisplayTimeZone
      : "Asia/Ho_Chi_Minh";

  return {
    locale,
    timeZone,
    density: input.density === "compact"
      ? "compact" : "detail"
  };
}
~~~

Đây là **allowlist minh họa**. Một sản phẩm toàn cầu nên hỗ trợ các timezone IANA thực sự cần thiết và validate bằng cơ chế phù hợp, thay vì chỉ ba lựa chọn. Nếu người dùng đưa một timezone không nhận diện được, chính sách có thể trả lỗi input hoặc fallback an toàn; không được lặng lẽ đổi giờ làm người dùng hiểu sai khi hợp đồng yêu cầu timezone cụ thể.

~~~typescript
// adapters/http/showOrderHandler.ts
import type {
  ShowOrderInputBoundary
} from "../../application/ShowOrderDetail";
import { selectContext } from "./SelectPresentationContext";
import { ShowOrderHttpPresenter }
  from "./ShowOrderHttpPresenter";

export async function showOrderHandler(
  request: {
    orderId: string;
    authenticatedActorId: string;
    preferredLocale?: string;
    preferredTimeZone?: string;
    density?: string;
  },
  useCase: ShowOrderInputBoundary
) {
  // Router/auth middleware phải xác minh authenticatedActorId.
  const result = await useCase.execute({
    orderId: request.orderId,
    actorId: request.authenticatedActorId
  });

  const context = selectContext({
    preferredLocale: request.preferredLocale,
    preferredTimeZone: request.preferredTimeZone,
    density: request.density
  });

  return new ShowOrderHttpPresenter(context).toHttp(result);
}
~~~

Đoạn handler giả định parser, validation và xác thực đã được thực hiện ở router/middleware. Ví dụ về chọn locale cố ý đơn giản: **không** phải parser đầy đủ của Accept-Language với các quality value. Trong dự án thật cần ưu tiên sở thích đã lưu, lựa chọn được hỗ trợ từ header và chiến lược fallback đã chốt.

Nếu response thay đổi theo ngôn ngữ do Accept-Language, tầng HTTP cần quản lý **Vary: Accept-Language** hoặc chiến lược caching khác; khi còn phụ thuộc người dùng/timezone, cần chống cache dùng chung làm lộ dữ liệu. **Dữ liệu hiển thị cá nhân hóa không được cache công khai chỉ vì URL giống nhau.**

### Một chiều phụ thuộc, nhiều bề mặt trình bày

Nếu cần CLI:

~~~typescript
// adapters/cli/OrderCliPresenter.ts
import type {
  ShowOrderResult
} from "../../application/ShowOrderDetail";
import type {
  PresentationContext
} from "../presentation/PresentationContext";
import { COPY } from "../presentation/OrderLabels";
import {
  formatOrderTime, formatVnd
} from "../presentation/OrderFormatters";

export function toCliText(
  result: ShowOrderResult,
  context: PresentationContext
): string {
  if (result.kind === "REJECTED") {
    return COPY[context.locale].errors.ORDER_NOT_FOUND;
  }

  return [
    result.data.id,
    COPY[context.locale].status[result.data.state],
    formatVnd(result.data.total, context),
    formatOrderTime(result.data.createdAtEpochMs, context)
  ].join(" | ");
}
~~~

Cùng một ShowOrderDetail use case và các formatter thuần có thể phục vụ HTTP/CLI mà không sửa domain. Presenter của từng kênh vẫn được quyền chọn cấu trúc output khác nhau theo nhu cầu giao tiếp.

## 8. Thời gian: instant, ngày lịch và múi giờ không thể tùy tiện thay thế

Thời gian là nguồn lỗi phổ biến trong presenter. Cần hiểu **dữ liệu gốc đại diện điều gì** trước khi format.

### 8.1. Instant là một thời điểm duy nhất

CreatedAt của đơn hàng thường là **instant**: một mốc trên trục thời gian, ví dụ 2026-01-15T02:30:00.000Z. Khi presenter format:

~~~text
UTC instant: 2026-01-15T02:30:00.000Z
Asia/Ho_Chi_Minh: 2026-01-15 09:30
America/Los_Angeles: 2026-01-14 18:30
~~~

Giữ **giá trị instant** trong domain/application; việc hiển thị theo timezone không biến instant thành một dữ liệu khác. Cũng không nên dùng timezone của **server đang chạy** làm mặc định bất ngờ.

### 8.2. Date-only không phải instant

Một ngày sinh **2000-04-20**, ngày nghỉ phép **2027-01-01** hoặc ngày đến hạn theo lịch địa phương có thể là **calendar date**. Nếu ép thành “nửa đêm UTC” rồi tự đổi sang timezone của người xem, ngày hiển thị có thể lùi sang hôm trước.

Với date-only, nên biểu diễn rõ một kiểu ngày lịch hoặc chuỗi ISO date có validation theo miền. Chỉ chuyển thành instant khi quy tắc **múi giờ + thời điểm trong ngày** đã được xác định.

### 8.3. Offset không thay thế timezone

Một offset như **UTC+07:00** mô tả chênh lệch ở một thời điểm; một timezone IANA như **America/Los_Angeles** bao gồm quy tắc thay đổi offset theo lịch sử và daylight saving. Không gắn cứng “Los Angeles = UTC-8” cho cả năm.

Với lịch đặt hẹn tương lai, yêu cầu nghiệp vụ đôi khi là “9 giờ sáng mỗi thứ Hai theo múi giờ địa phương”. Đó là **quy tắc lịch** cần mô hình hóa cẩn thận, không chỉ là việc presenter đổi instant.

### 8.4. Trường hợp DST gây mơ hồ

Trong một số timezone, đồng hồ nhảy qua một khoảng giờ (một giờ địa phương **không tồn tại**) hoặc lặp lại một khoảng giờ (một giờ địa phương **xảy ra hai lần**). Nếu client gửi “01:30” mà không có ngày, timezone, offset hoặc cách giải quyết mơ hồ, presenter **không thể** tự chọn instant đúng.

Điều cần làm:

- Đưa quyết định diễn giải thời điểm vào **hợp đồng nhập dữ liệu/use case** phù hợp.
- Lưu dữ liệu gốc có ngữ nghĩa rõ ràng: instant cho một sự kiện đã xảy ra, local date-time + timezone khi chính sách là lịch địa phương.
- Presenter chỉ format một giá trị đã xác định, không lén sửa chính sách đặt lịch.

### 8.5. Bảo đảm hiển thị đủ ngữ cảnh

Với giao diện chi tiết của lịch hẹn hoặc giao dịch nhạy cảm về thời gian, nên hiển thị **múi giờ hoặc tên vùng** bên cạnh giờ địa phương. Việc chỉ ghi “09:30” có thể gây hiểu nhầm giữa người dùng ở nhiều nơi.

Định dạng tương đối như “5 phút trước” phụ thuộc **thời điểm hiện tại**. Nếu cần tính thời gian tương đối, presenter nên nhận một clock/now được cung cấp hoặc giá trị đã xác định, không để test phụ thuộc ngẫu nhiên vào thời gian chạy; sau một khoảng thời gian, UI cần chiến lược cập nhật nhãn tương đối phù hợp.

## 9. Tiền tệ: ý nghĩa và độ chính xác trước cách hiển thị

Presenter có thể tạo chuỗi tiền tệ theo locale, nhưng không được thay đổi:

- **Đơn vị tiền** mà nghiệp vụ đã chốt.
- **Số tiền chính xác** đã được domain/use case tính.
- **Quy tắc làm tròn nghiệp vụ**, nếu có thuế, chiết khấu, tỷ giá hoặc chia tiền.

### 9.1. Locale không phải currency

Một người dùng en-US hoàn toàn có thể xem đơn **VND**. Presenter nên format VND theo en-US, chứ không tự suy đổi thành USD. Việc đổi tiền cần **tỷ giá và chính sách chuyển đổi** do use case/domain xử lý, không phải dấu phân cách trong formatter.

| Dữ liệu miền | Ngữ cảnh | Việc presenter làm | Việc presenter không được làm |
| --- | --- | --- | --- |
| 2500000 VND | vi-VN | Format số, ký hiệu VND theo locale | Chuyển sang USD |
| 2500000 VND | en-US | Dùng dấu phân cách/ký hiệu theo en-US | Thay giá trị hoặc currency |
| 19.99 USD trong mô hình cents | vi-VN | Format với scale hợp lệ và ký hiệu USD | Đọc 1999 cents như 1999 USD |
| Tiền hoàn với trạng thái PENDING | Mọi locale | Format số tiền được công bố | Tự nói “đã hoàn tiền” trước khi xác nhận |

### 9.2. Vì sao tránh Number cho tiền lớn?

JavaScript Number chỉ bảo đảm chính xác mọi số nguyên trong khoảng **Number.MIN_SAFE_INTEGER đến Number.MAX_SAFE_INTEGER**. Với số tiền lưu dưới dạng số nguyên, đặc biệt qua JSON hoặc database, ép một số lớn sang Number có thể mất chữ số.

Trong ví dụ:

~~~typescript
// Đúng: BigInt và chuỗi decimal ở ranh giới JSON.
const exactAmount = 2500000n;
const valueForJson = exactAmount.toString();

// Rủi ro: Number có thể mất tính chính xác với số nguyên lớn.
const unsafe = Number("9007199254740993");
~~~

Nếu use case cần trả số tiền chính xác cho client, có thể dùng:

~~~json
{
  "value": "2500000",
  "currency": "VND",
  "display": "..."
}
~~~

Trường **display** được tạo theo locale, có thể khác nhau. Trường **value/currency** biểu diễn giá trị máy đọc ổn định theo hợp đồng. Không parse chuỗi display ngược lại để thanh toán, tính thuế hoặc lưu tiền.

### 9.3. Làm tròn là quyết định có hai lớp

**Nghiệp vụ:** thuế được làm tròn ở từng dòng hay trên tổng? Ngân hàng làm tròn theo half-up, half-even hay quy tắc khác? Phí được tính bằng cent hay đơn vị nhỏ hơn? Đây là các quyết định ảnh hưởng **số tiền thật** và phải được xác định trong domain/use case.

**Trình bày:** màn hình hiển thị bao nhiêu chữ số thập phân, biểu diễn ký hiệu tiền thế nào? Presenter được điều chỉnh **hình thức**, không được âm thầm làm mất phần giá trị mà nghiệp vụ cần. Ví dụ MoneyVnd trong bài chỉ cho phép số nguyên VND; formatter dùng zero fraction digits vì mô hình này không có phần lẻ, không phải vì mọi tiền tệ đều không có phần lẻ.

Với USD/EUR/JPY/KWD hay các tiền tệ khác, cần xử lý **minor units và scale** theo mô hình chuẩn của sản phẩm; không mặc định tất cả tiền tệ có hai chữ số thập phân. Khi giá trị lớn hoặc nhiều chữ số lẻ, không nên chuyển số tiền chính xác sang Number chỉ vì API formatter thuận tiện. Có thể dùng thư viện money/decimal được kiểm thử và cơ chế định dạng theo locale phù hợp.

## 10. Nhãn trạng thái và thông báo: mã ổn định, từ ngữ có ngữ cảnh

Mã nghiệp vụ như **AWAITING_PAYMENT** là một khái niệm có ý nghĩa tương đối ổn định; một nhãn giao diện có thể thay đổi theo ngôn ngữ, kênh và giọng điệu sản phẩm.

~~~text
Business state: AWAITING_PAYMENT
vi-VN label: Chờ thanh toán
en-US label: Awaiting payment

Business state: CANCELLED
vi-VN label: Đã hủy
en-US label: Cancelled
~~~

Presenter nên giữ **mã ổn định** bên cạnh nhãn khi hợp đồng API cần cho client xử lý logic; client không nên viết điều kiện:

~~~typescript
// Sai: dùng bản dịch làm điều kiện nghiệp vụ.
if (response.status.label === "Đã thanh toán") {
  // ...
}
~~~

Thay vào đó:

~~~typescript
// Đúng: điều kiện dựa trên code được hợp đồng quy định.
if (response.status.code === "PAID") {
  // Chỉ dùng để chọn cách hiển thị; các thao tác vẫn cần quyền.
}
~~~

**Đặc biệt:** không dùng mã trạng thái đơn hàng làm điều kiện **duy nhất** để hiện các hành động nhạy cảm như “Hoàn tiền”, “Xóa đơn” hoặc “Duyệt thanh toán”. Use case/authorization policy cần công bố capability phù hợp hoặc endpoint phải tự xác thực quyền khi người dùng thực hiện hành động.

### 10.1. Thông báo có nội dung hay chỉ có mã lỗi?

Application có thể trả:

~~~text
{ kind: REJECTED, reason: ORDER_NOT_FOUND }
~~~

Presenter ánh xạ thành:

~~~json
{
  "code": "ORDER_NOT_FOUND",
  "message": "Không tìm thấy đơn hàng."
}
~~~

Nếu chuyển sang en-US, message đổi ngôn ngữ trong khi code giữ nguyên. Cách này giúp sửa bản dịch, độ dài, cách diễn đạt và hỗ trợ accessibility mà không cần sửa logic nghiệp vụ.

Với nhiều lỗi có tham số như “Bạn chỉ còn 2 ngày để thanh toán”, use case nên trả **tham số có kiểu và đơn vị rõ ràng**; presenter format và kết hợp trong catalog bản dịch theo quy tắc plural của locale. Tránh nối chuỗi thủ công nếu cần nhiều ngôn ngữ với trật tự từ khác nhau.

### 10.2. Không lộ thông tin qua message

Một code nội bộ như FORBIDDEN có thể được presenter biểu diễn thành ORDER_NOT_FOUND để tránh xác nhận đơn của người khác có tồn tại hay không, khi chính sách bảo mật yêu cầu. Nhưng quyết định **người này có quyền xem không** phải được xử lý trong use case hoặc cơ chế ủy quyền thích hợp, không phải bằng việc chỉ che nút bấm ở UI.

Không gửi stack trace, tên bảng SQL, token, địa chỉ riêng tư hoặc nội dung ngoại lệ của provider vào thông báo công khai. Log/metric kỹ thuật phục vụ vận hành có thể chứa error code riêng, nhưng phải lọc thông tin nhạy cảm và tuân thủ chính sách lưu giữ.

### 10.3. Ngữ cảnh và khả năng tiếp cận

Một nhãn trạng thái được biểu diễn bằng **màu xanh/đỏ** hoặc icon đơn lẻ có thể khó hiểu với một số người dùng. Presenter/view model nên cung cấp text đầy đủ hoặc accessibility label khi cần; màu và icon là lựa chọn UI bổ sung.

Thông báo lỗi cần được hiển thị trong ngôn ngữ nhất quán, có cấu trúc để screen reader đọc và không quá phụ thuộc thứ tự từ tiếng Việt khi dịch sang ngôn ngữ khác. Với thời gian/tiền tệ, screen reader có thể cần biểu diễn nói riêng với chuỗi màn hình; đó là nhiệm vụ presentation, không phải domain.

## 11. Test presenter theo ma trận locale, timezone và kết quả

Presenter thường có ít nghiệp vụ phức tạp, nhưng lại rất dễ có lỗi **biên**: định dạng khác timezone, số tiền sai độ chính xác, trạng thái không dịch, response rò rỉ thông tin hoặc lỗi khi cấu hình locale không hợp lệ.

### 11.1. Kiểm thử formatter xác định

~~~typescript
// adapters/presentation/OrderFormatters.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { MoneyVnd } from "../../domain/MoneyVnd";
import {
  formatOrderTime,
  formatVnd
} from "./OrderFormatters";
import type { PresentationContext }
  from "./PresentationContext";

const vietnam: PresentationContext = {
  locale: "vi-VN",
  timeZone: "Asia/Ho_Chi_Minh",
  density: "detail"
};

test("đổi instant thành giờ địa phương, không đổi dữ liệu gốc", () => {
  const epochMs = Date.parse("2026-01-15T02:30:00.000Z");
  const rendered = formatOrderTime(epochMs, vietnam);

  assert.match(rendered, /09:30/);
  assert.ok(rendered.includes("Asia/Ho_Chi_Minh"));
  assert.equal(
    new Date(epochMs).toISOString(),
    "2026-01-15T02:30:00.000Z"
  );
});

test("locale khác có thể đổi cách hiển thị, không đổi tiền", () => {
  const money = new MoneyVnd(2_500_000n);
  const vietnamText = formatVnd(money, vietnam);
  const englishText = formatVnd(money, {
    locale: "en-US",
    timeZone: "America/Los_Angeles",
    density: "compact"
  });

  assert.ok(vietnamText.length > 0);
  assert.ok(englishText.length > 0);
  assert.equal(money.units, 2_500_000n);
});

test("instant không hợp lệ bị từ chối", () => {
  assert.throws(
    () => formatOrderTime(Number.NaN, vietnam),
    /INVALID_INSTANT/
  );
});
~~~

Kiểm thử trên cố ý không hard-code toàn bộ chuỗi tiền bao gồm dấu cách/ký hiệu, vì một số môi trường ICU/CLDR có thể khác nhau. Trong **môi trường triển khai đã được kiểm soát**, nên bổ sung snapshot/golden test cho chuỗi hiển thị chính xác mà sản phẩm cam kết.

Với kiểm thử phần ngày/giờ, có thể dùng **Intl.DateTimeFormat.formatToParts** hoặc fixture trên runtime chuẩn hóa để xác minh các thành phần năm/tháng/ngày/giờ độc lập thứ tự dấu phân cách theo locale. Nếu test cần khẳng định múi giờ khác nhau, hãy chọn mốc UTC gần ranh giới ngày để phát hiện việc dùng nhầm timezone mặc định.

### 11.2. Presenter test với application result

~~~typescript
// adapters/http/ShowOrderHttpPresenter.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { MoneyVnd } from "../../domain/MoneyVnd";
import { ShowOrderHttpPresenter }
  from "./ShowOrderHttpPresenter";

const presenter = new ShowOrderHttpPresenter({
  locale: "vi-VN",
  timeZone: "Asia/Ho_Chi_Minh",
  density: "detail"
});

test("trả code ổn định và nhãn tiếng Việt", () => {
  const response = presenter.toHttp({
    kind: "FOUND",
    data: {
      id: "O-17",
      createdAtEpochMs: Date.parse(
        "2026-01-15T02:30:00.000Z"
      ),
      total: new MoneyVnd(2_500_000n),
      state: "AWAITING_PAYMENT"
    }
  });

  assert.equal(response.status, 200);
  assert.deepEqual(
    (response.body as any).status,
    {
      code: "AWAITING_PAYMENT",
      label: "Chờ thanh toán"
    }
  );
  assert.equal(
    (response.body as any).total.value,
    "2500000"
  );
  assert.equal(
    (response.body as any).total.currency,
    "VND"
  );
  assert.equal(
    (response.body as any).createdAt,
    "2026-01-15T02:30:00.000Z"
  );
});

test("không tiết lộ đơn hàng người khác", () => {
  const response = presenter.toHttp({
    kind: "REJECTED",
    reason: "FORBIDDEN"
  });

  assert.deepEqual(response, {
    status: 404,
    body: {
      code: "ORDER_NOT_FOUND",
      message: "Không tìm thấy đơn hàng."
    }
  });
});
~~~

Đoạn test dùng cast any để ngắn gọn với HttpView.body kiểu unknown; ở code sản xuất, nên định nghĩa **discriminated DTO type** hoặc type guard cho response để tránh bỏ qua kiểm tra kiểu. Test presenter không cần bật HTTP server, kết nối database hoặc tạo framework context.

### 11.3. Ma trận kiểm thử nên có

| Tình huống | Kết quả mong đợi | Ranh giới được kiểm tra |
| --- | --- | --- |
| Cùng instant, vi-VN và America/Los_Angeles | Giờ/ngày địa phương phù hợp với timezone | Formatter thời gian |
| Instant gần nửa đêm UTC | Có thể khác ngày mà không đổi ISO UTC | Formatter thời gian |
| Timezone không được hỗ trợ | Chặn/fallback theo hợp đồng trước presenter | Context selector |
| Date-only như ngày sinh | Không tự dịch thành ngày khác | Contract dữ liệu thời gian |
| VND với tổng rất lớn | Không mất chữ số vì Number conversion | Money/formatter/DTO |
| Mã AWAITING_PAYMENT với vi-VN | Nhãn “Chờ thanh toán” | Localization catalog |
| Mã CANCELLED với en-US | Nhãn “Cancelled” | Localization catalog |
| Unknown state do dữ liệu lỗi | Không im lặng render undefined/nhãn sai | Persistence mapping và contract |
| FORBIDDEN và NOT_FOUND | Không lộ tồn tại đơn theo chính sách | Presenter/error mapping |
| Compact so với detail | Chuỗi/ghi chú đúng mức độ chi tiết | Presenter context |
| Cùng dữ liệu ở web và CLI | Cùng code business, format theo kênh | Presenter adapters |
| Header Accept-Language không hợp lệ | Fallback đúng, không ném lỗi ngẫu nhiên | Input adapter/context |
| Response dành cho tài khoản A bị cache cho B | Không để lộ dữ liệu chéo người dùng | HTTP integration/cache policy |

### 11.4. Unit test khác integration test

**Unit test presenter** xác minh mapping từ ShowOrderResult + PresentationContext sang view model. **HTTP integration test** xác minh router, middleware, content negotiation, header Vary/Cache-Control, JSON serialization và auth. **Use case test** kiểm tra quyền, trạng thái và khả năng đọc đơn. **Repository integration test** kiểm tra chuyển đổi số tiền/thời gian từ database sang domain model.

Không dùng unit test presenter để chứng minh database lưu số tiền chính xác hoặc người dùng đã được xác thực. Mỗi ranh giới phải có bằng chứng kiểm thử phù hợp với trách nhiệm của nó.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng cải thiện |
| --- | --- | --- |
| Entity có getFormattedTotal(locale) | Domain phụ thuộc yêu cầu UI | Giữ Money có cấu trúc, format ở presenter |
| Use case trả thông báo tiếng Việt cố định | Không dùng lại đa ngôn ngữ | Trả mã lỗi và tham số có nghĩa |
| Presenter tự tra database để lấy trạng thái mới | Logic, quyền và dữ liệu bị phân tán | Use case cung cấp response model đầy đủ |
| Dùng timezone server để format mọi request | Người dùng ở múi giờ khác thấy sai ngày/giờ | Context có timezone được chọn rõ |
| Biến ngày sinh thành UTC midnight | Lùi ngày khi đổi timezone | Giữ date-only như ngày lịch |
| Đổi currency theo locale | Giá trị tiền bị thay đổi không có chính sách | Currency là dữ liệu miền; locale chỉ format |
| Chuyển BigInt sang Number trước khi format | Có thể mất chữ số | Formatter hỗ trợ kiểu exact / money library phù hợp |
| Nối chuỗi bản dịch với tham số tùy ý | Khó đổi ngữ pháp, plural, thứ tự từ | Catalog bản địa hóa có tham số có kiểu |
| Kiểm tra quyền ở presenter bằng hide button | API vẫn có thể bị gọi không hợp lệ | Use case/policy xác thực quyền |
| Trả stack trace/SQL error trong message | Rò rỉ thông tin | Mã lỗi công khai, log/trace có kiểm soát |
| Dùng nhãn đã dịch để quyết định chuyển trạng thái | Đổi bản dịch làm thay đổi logic | Dùng mã trạng thái ổn định |
| Hard-code một snapshot Intl ở mọi môi trường | Test lỗi do dữ liệu locale khác | Chuẩn hóa ICU/CLDR và test theo hợp đồng |
| Singleton presenter giữ response mutable | Trộn dữ liệu giữa request đồng thời | Presenter thuần hoặc request scope |

### Không để presenter biến thành “god object”

Presenter có thể có logic định dạng đáng kể; điều đó không xấu nếu đó là logic của **biểu diễn**. Tuy nhiên, nếu một presenter đồng thời:

1. Gọi payment provider để tính phí.
2. Kiểm tra đơn có được phép hoàn tiền hay không.
3. Cập nhật database.
4. Dịch message sang ba ngôn ngữ.
5. Tạo JSON response.

thì ít nhất ba trách nhiệm đầu đang được đặt sai. Dịch message, chọn cấu trúc JSON và cách hiển thị tiền/ngày giờ là trách nhiệm trình bày; việc lấy dữ liệu và thay đổi trạng thái phải đi qua use case và output port phù hợp.

## 13. Khi nào cần output boundary interface?

Clean Architecture kinh điển thường mô tả **interactor gọi một output boundary interface** mà presenter triển khai. Ví dụ:

~~~typescript
// application/ShowOrderOutputBoundary.ts
import type { ShowOrderResult } from "./ShowOrderDetail";

export interface ShowOrderOutputBoundary {
  present(result: ShowOrderResult): void;
}
~~~

Interactor có thể nhận interface này trong constructor và gọi present khi hoàn tất. Adapter triển khai interface, dùng presentation context để chuyển thành view model. Quan hệ **import** vẫn từ adapter đến application; interactor chỉ biết interface.

Nhưng đây **không phải con đường duy nhất**. Trong một use case đơn giản, interactor trả một **application result thuần** và controller gọi presenter sau đó, như ví dụ chính. Cách này vẫn giữ Dependency Rule. Chọn interface khi có lợi ích thật: nhiều presenter, tương tác output phức tạp, convention của codebase, hoặc nhu cầu kiểm thử bằng spy.

**Đừng nhầm output boundary của presenter với outbound gateway port** gọi dịch vụ ngoài. ShippingRateGateway cung cấp giá để use case quyết định; ShowOrderOutputBoundary tiếp nhận kết quả đã quyết định để trình bày. Việc hai thứ đều được gọi là “output” không khiến chúng có cùng trách nhiệm.

### Phân chia giữa presenter và thành phần UI

Presenter có thể trả một **view model** gồm số tiền đã format, nhãn trạng thái và thông báo. UI component chịu trách nhiệm bố cục, font, màu, icon, tương tác, accessibility behavior và responsive layout. Ở các ứng dụng client-rendered, việc format có thể diễn ra ở frontend presenter/view-model mapper thay vì backend; vẫn cần giữ ranh giới với use case/domain.

Nếu API công khai phục vụ nhiều client, cân nhắc trả cả **dữ liệu máy đọc** và **dữ liệu hiển thị** hoặc chỉ dữ liệu máy đọc cho client tự format. Quyết định này phụ thuộc hợp đồng phân quyền, caching, locale và cách đồng bộ bản dịch giữa các client; không có quy tắc một đáp án đúng cho mọi hệ thống.

## 14. Quy trình thiết kế presenter cho một tính năng mới

1. **Làm rõ sự thật nghiệp vụ:** số tiền gốc, currency, trạng thái, thời điểm và những dữ liệu use case được phép công bố.
2. **Định nghĩa application result:** kiểu dữ liệu có nghĩa, mã lỗi ổn định, không chứa HTTP DTO hoặc chuỗi đã được bản địa hóa nếu không cần.
3. **Chốt presentation context:** locale, timezone, mật độ hiển thị/kênh, thứ tự ưu tiên và fallback; xác định nguồn sở thích tin cậy.
4. **Chọn formatter chuyên trách:** ngày giờ, tiền, số lượng, phần trăm; dùng API/thư viện hỗ trợ độ chính xác và quy tắc locale cần thiết.
5. **Tạo catalog nhãn/thông báo:** ánh xạ từ mã nghiệp vụ sang bản dịch, có kiểm soát thay đổi và xử lý mã chưa hỗ trợ.
6. **Xây view model:** chọn field được công bố, mã ổn định và chuỗi hiển thị; tránh serialize trực tiếp entity.
7. **Bảo vệ dữ liệu/transport:** không lộ thông tin nhạy cảm, tránh HTML injection trong nơi render, cấu hình cache/Vary đúng.
8. **Lắp presenter tại interface adapter/composition root:** không import nó vào domain. Nếu stateful, tạo theo phạm vi request.
9. **Kiểm thử:** ma trận locale/timezone, số tiền exact, lỗi và bản dịch, mapping HTTP, integration với runtime/ICU thực.
10. **Đánh giá sự thay đổi độc lập:** thử đổi ngôn ngữ, múi giờ, web thành CLI và định dạng API; xác nhận quy tắc nghiệp vụ không phải sửa.

## 15. Bài tập vận dụng: trình bày hóa đơn và thời hạn thanh toán

Một ứng dụng quản lý hóa đơn cần hiển thị:

~~~text
invoiceId: INV-204
amountMinorUnits: 129999 (đơn vị cent)
currency: USD
issuedAt: 2026-03-08T06:30:00.000Z
dueDate: 2026-03-31 (ngày lịch)
status: PAYMENT_PENDING
~~~

Người dùng A chọn en-US / America/Los_Angeles, giao diện chi tiết. Người dùng B chọn vi-VN / Asia/Ho_Chi_Minh, giao diện di động rút gọn.

**Yêu cầu:**

1. Xác định dữ liệu nào là domain fact, application result, presentation context và view model.
2. Giải thích vì sao **issuedAt** cần đổi theo timezone, còn **dueDate** có thể phải giữ nguyên ngày lịch và không dịch qua UTC midnight.
3. Thiết kế Money value object chứa amountMinorUnits và currency; xác định cách format USD **theo đúng scale**, không làm mất số cent.
4. Thiết kế presenter trả statusCode = PAYMENT_PENDING cùng label tiếng Anh/tiếng Việt; không dùng label để quyết định người dùng được phép thanh toán.
5. Đề xuất thông báo cho trường hợp INVOICE_NOT_FOUND, PAYMENT_PENDING và PROVIDER_UNAVAILABLE mà không lộ chi tiết kỹ thuật.
6. Liệt kê các ca test ở ranh giới ngày địa phương, daylight saving tại Los Angeles, tiền có phần thập phân và trạng thái chưa có bản dịch.
7. Nếu backend trả chuỗi hiển thị theo Accept-Language, đề xuất quy định caching và Vary phù hợp để tránh hiển thị nhầm ngôn ngữ hoặc lộ hóa đơn giữa hai người dùng.

### Hướng giải tham khảo

**Money** giữ 129999 cent USD như giá trị chính xác, tương đương **1299.99 USD** trước định dạng; việc format không cần và không được thay đổi số tiền. **issuedAt** là instant: format theo timezone của người xem. **dueDate** là calendar date, không tự chuyển múi giờ nếu chính sách chỉ nói đến ngày lịch. **PAYMENT_PENDING** là mã có ý nghĩa nghiệp vụ; presenter tạo nhãn “Pending payment” hoặc “Chờ thanh toán” tùy locale.

Application cung cấp mã hóa đơn, giá trị tiền có đơn vị/scale, issuedAt, dueDate và trạng thái sau khi kiểm tra quyền truy cập. Presenter tạo view model riêng theo ngữ cảnh. HTTP adapter bảo đảm authentication, caching theo người dùng/ngôn ngữ, status và dữ liệu công khai phù hợp. Nếu người dùng có quyền thực hiện thanh toán là câu hỏi nghiệp vụ riêng, không được suy ra chỉ từ nhãn hoặc trạng thái được dịch.

## Ghi nhớ

**Presenter chuyển dữ liệu và kết quả nghiệp vụ thành biểu diễn phù hợp với người xem; nó không tạo ra sự thật nghiệp vụ mới.** Domain giữ giá trị tiền, thời điểm và trạng thái; use case quyết định quyền truy cập và kết quả; presenter chọn ngôn ngữ, múi giờ, dấu phân cách, nhãn và thông báo theo context. Khi giữ **giá trị máy đọc và chuỗi hiển thị tách biệt**, định dạng chính xác và kiểm soát dữ liệu công bố, hệ thống có thể đổi UI, locale, timezone hoặc framework mà không phải thay chính sách nghiệp vụ — đúng tinh thần **Dependency Rule** của Clean Architecture.
