# Tách domain model khỏi DTO và cấu trúc hiển thị khi cần

> **Chương:** Thiết kế trạng thái  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một màn hình Angular hiển thị danh sách đơn thuê có thể nhận từ API JSON với các trường như `rental_id`, `status_code` và `daily_rate_vnd`. UI lại muốn hiện “Đang thuê”, “180.000 ₫/ngày”, kèm màu trạng thái và nút thao tác. Nếu dùng nguyên kiểu response của backend ở khắp component, mỗi lần API đổi tên trường hoặc thêm một mã trạng thái, thay đổi có thể lan tới template, reducer, selector, form và test. Ngược lại, nếu đưa các chuỗi hiển thị và CSS vào mô hình nghiệp vụ, chính sách ngôn ngữ và giao diện sẽ bị trộn vào dữ liệu mà toàn ứng dụng dùng chung.

Giải pháp là **xác định ranh giới dữ liệu**: **DTO** mô tả hợp đồng trao đổi với bên ngoài, **domain model** biểu diễn khái niệm và bất biến của nghiệp vụ, còn **view model** là hình dạng dữ liệu tiện cho một màn hình cụ thể. Không phải ứng dụng nào cũng cần ba lớp riêng, nhưng cần biết khi nào chúng **không còn đồng nhất về ý nghĩa**. Bài học sử dụng TypeScript, Angular `HttpClient`, RxJS, Signals và NgRx để minh họa cách ánh xạ, quản lý loading/error, tránh lưu lặp trạng thái và kiểm thử các ranh giới.

## 1. Ba mô hình trả lời ba câu hỏi khác nhau

| Khái niệm | Câu hỏi chính | Ví dụ dữ liệu | Ai sở hữu hợp đồng? |
| --- | --- | --- | --- |
| **DTO** (Data Transfer Object) | “Server gửi/nhận JSON theo cấu trúc nào?” | `status_code: "RUNNING"` | API/transport |
| **Domain model** | “Đơn thuê có ý nghĩa gì và phải giữ bất biến nào?” | `status: "active"`, giá thuê là số nguyên VND không âm | Nghiệp vụ ứng dụng |
| **View model** | “Màn hình này cần hiển thị và tương tác với dữ liệu ra sao?” | `statusLabel: "Đang thuê"`, `rateLabel: "180.000 ₫/ngày"` | UI và trải nghiệm người dùng |

```mermaid
flowchart LR
    API[HTTP response JSON] --> V[Kiểm tra dữ liệu runtime]
    V --> DTO[RentalDto]
    DTO --> MAP[Mapper dữ liệu]
    MAP --> DOMAIN[Rental - domain model]
    DOMAIN --> STORE[State service / NgRx Store]
    STORE --> SELECTOR[computed / selector]
    SELECTOR --> VM[RentalCardVm]
    VM --> UI[Angular template]
    INPUT[Form draft / user action] --> CMD[Application command]
    CMD --> OUT[CreateRentalRequestDto]
    OUT --> API2[HTTP request]
```

Ranh giới quan trọng nhất không phải tên file hay tên thư mục, mà là **hướng phụ thuộc**:

- Adapter của API hiểu tên trường, mã enum và định dạng của backend.
- Domain không cần biết JSON đang dùng `snake_case`, HTTP status hay màu badge.
- View model được dẫn xuất từ domain và ngữ cảnh UI (ví dụ locale, quyền, bộ lọc), không đóng vai trò dữ liệu nghiệp vụ gốc.
- Khi gửi thay đổi lên server, ánh xạ **ý định nghiệp vụ** sang request DTO có đúng những trường backend cho phép; không gửi ngược nguyên view model.

**Một nguồn sự thật:** Các giá trị `statusLabel`, `formattedPrice` và `isFinished` tính được từ một rental hiện tại thì thường dùng `computed()`/selector, không cần lưu song song ba writable Signal. Ngược lại, tổng số bản ghi do backend trả trong một danh sách phân trang **không** suy ra từ số mục trên trang, nên là dữ kiện nguồn riêng.

## 2. Ví dụ xuyên suốt: một đơn thuê thiết bị

Giả sử backend cung cấp `GET /api/rentals?status=RUNNING&page=1` và trả:

```json
{
  "items": [
    {
      "rental_id": "R-105",
      "customer_name": "Hà Nguyễn",
      "equipment_name": "Máy ảnh",
      "start_date": "2026-12-16",
      "end_date": "2026-12-19",
      "daily_rate_vnd": 180000,
      "status_code": "RUNNING"
    }
  ],
  "total_count": 42,
  "page": 1
}
```

**Hợp đồng ví dụ:** `start_date` là ngày bắt đầu được tính, `end_date` là ngày **kết thúc không bao gồm** trong khoảng thuê; mọi ngày dùng `YYYY-MM-DD`, không biểu diễn thời điểm UTC. Giá `daily_rate_vnd` là **số nguyên đồng**, không phải số thập phân của đơn vị nhỏ hơn. `total_count` là tổng số đơn theo cùng bộ lọc ở backend, còn `items` chỉ là phần tử của trang được trả.

Một màn hình có thể muốn:

```text
Đơn R-105 · Máy ảnh
Người thuê: Hà Nguyễn
16/12/2026 – 19/12/2026 (trả trước ngày 19/12)
180.000 ₫/ngày
[Đang thuê]
```

Không nên yêu cầu backend trả chuỗi tiếng Việt, nhãn giao diện và màu badge nếu những chi tiết đó chỉ phục vụ client. Cũng không nên đưa `dailyRateLabel = "180.000 ₫/ngày"` vào domain, vì nội dung đó phụ thuộc locale và cách trình bày.

## 3. DTO: phản ánh hợp đồng trao đổi, không giả vờ dữ liệu đã an toàn

DTO mô tả JSON ở ranh giới API. Đặt tên khớp schema backend giúp ánh xạ và phát hiện thay đổi:

```ts
export type RentalStatusCode = 'DRAFT' | 'RUNNING' | 'DONE';

export interface RentalDto {
  readonly rental_id: string;
  readonly customer_name: string | null;
  readonly equipment_name: string;
  readonly start_date: string;
  readonly end_date: string;
  readonly daily_rate_vnd: number;
  readonly status_code: RentalStatusCode;
}

export interface RentalPageDto {
  readonly items: readonly RentalDto[];
  readonly total_count: number;
  readonly page: number;
}
```

DTO có tên trường `snake_case` vì đó là giao thức thực tế. Không bắt component hoặc domain dùng theo naming của transport. Đối với API khác, DTO có thể chứa timestamp Unix, enum dạng số, trường tùy chọn, discriminated union hoặc object lồng sâu. Những chi tiết ấy được giữ ở adapter để thay đổi của server không làm lan rộng.

### Generic `HttpClient.get<RentalPageDto>()` có xác thực dữ liệu không?

Không. Generic chỉ hướng dẫn **TypeScript tại thời điểm biên dịch**; nó không kiểm tra nội dung JSON server gửi khi chạy. Một response có `daily_rate_vnd: "180000"` hoặc `status_code: "ARCHIVED"` vẫn có thể được trả từ mạng dù TypeScript kỳ vọng `number` và một union ba giá trị.

```ts
// Sai nếu xem generic là phép xác thực runtime:
const page$ = http.get<RentalPageDto>('/api/rentals');

// Đúng hướng ở ranh giới không tin cậy:
const rawPage$ = http.get<unknown>('/api/rentals');
// Sau đó kiểm tra và ánh xạ unknown -> DTO -> domain.
```

Không phải API nội bộ nào cũng phải xây bộ validator thủ công lớn. Có thể dùng schema validation như Zod, Valibot hoặc một decoder có sẵn. Điều quan trọng là **không gọi phép ép kiểu `as RentalPageDto` là validation**.

## 4. Domain model: mô tả ý nghĩa nghiệp vụ và bất biến

Đơn thuê trong nghiệp vụ không cần biết server gọi mã trạng thái là `RUNNING` hay `ACTIVE`. Nó cần hiểu giá thuê, khoảng ngày, trạng thái và danh tính của đơn:

```ts
export type RentalStatus = 'draft' | 'active' | 'completed';

export interface RentalPeriod {
  readonly startDate: string; // Ngày lịch YYYY-MM-DD.
  readonly endDate: string;   // Cận cuối không bao gồm.
}

export interface Rental {
  readonly id: string;
  readonly customerName: string | null;
  readonly equipmentName: string;
  readonly period: RentalPeriod;
  readonly dailyRateVnd: number;
  readonly status: RentalStatus;
}

export interface RentalPage {
  readonly rentals: readonly Rental[];
  readonly totalCount: number;
  readonly page: number;
}
```

Một số **bất biến** của mô hình ví dụ:

1. `id` không rỗng; các thuộc tính định danh/hiển thị bắt buộc khác phải đúng kiểu và có nội dung nếu hợp đồng yêu cầu.
2. `dailyRateVnd` là số nguyên an toàn, không âm. Trạng thái thuê được giới hạn vào `draft/active/completed`.
3. `period.startDate` và `period.endDate` là ngày lịch hợp lệ, với `startDate < endDate` theo quy tắc *cận cuối không bao gồm*.
4. Nếu chưa có tên người thuê, `customerName = null`; không ép thành chuỗi rỗng rồi mất ý nghĩa “chưa biết”.
5. `totalCount` của trang do API xác nhận; không thay bằng `rentals.length` khi dữ liệu có phân trang.

`readonly` ở TypeScript giúp ngăn sửa tình cờ tại compile time, nhưng **không tự đóng băng object ở runtime**. Khi state thay đổi, hãy tạo bản mới thông qua reducer/service action thay vì mutate lén dữ liệu được chia sẻ. Nếu nghiệp vụ có bất biến phức tạp, cân nhắc dùng factory/aggregate methods thay vì cho mọi nơi tự tạo một `Rental` không được kiểm tra.

### “Domain” không có nghĩa bắt buộc phải là class

Model domain có thể là interface/type kết hợp các hàm thuần:

```ts
export function isRentalEditable(rental: Rental): boolean {
  return rental.status === 'draft';
}

export function isRentalFinished(rental: Rental): boolean {
  return rental.status === 'completed';
}
```

Các quy tắc này không phụ thuộc Angular, template, locale, CSS hoặc HTTP. Nếu quy tắc chỉnh sửa còn phụ thuộc quyền người dùng, hãy thêm thông tin permission tại lớp thích hợp; **đừng đồng nhất** `status === 'draft'` với việc người đang đăng nhập luôn có quyền chỉnh sửa.

## 5. Kiểm tra DTO ở runtime và ánh xạ sang domain

Ta đặt decoder ở ranh giới nhận JSON. Mục đích là biến `unknown` thành DTO đã kiểm tra được các trường quan trọng, sau đó chuyển DTO thành model có ý nghĩa nghiệp vụ.

### 5.1. Hàm kiểm tra giá trị đơn giản

```ts
function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === 'object' &&
    !Array.isArray(value);
}

function isStatusCode(value: unknown): value is RentalStatusCode {
  return value === 'DRAFT' ||
    value === 'RUNNING' ||
    value === 'DONE';
}

function isDateOnly(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;

  // Dùng UTC để xác nhận ngày lịch, không biến ngày thành
  // một thời điểm hiển thị theo timezone của máy người dùng.
  const parsed = new Date(value + 'T00:00:00.000Z');
  return !Number.isNaN(parsed.getTime()) &&
    parsed.toISOString().slice(0, 10) === value;
}
```

Đây là validator minh họa cho ngày lịch `YYYY-MM-DD`. Nếu sản phẩm xử lý múi giờ, lịch thuê xuyên DST hoặc quy tắc ngày riêng, nên dùng biểu diễn date-only và thư viện lịch phù hợp. **Không tự chuyển date-only thành `new Date('YYYY-MM-DD')` rồi format theo local timezone** nếu điều đó có thể làm lệch ngày.

### 5.2. Decoder DTO tường minh

```ts
export function decodeRentalDto(raw: unknown): RentalDto {
  if (!isRecord(raw)) {
    throw new Error('Rental phải là object.');
  }

  const id = raw['rental_id'];
  const name = raw['customer_name'];
  const equipment = raw['equipment_name'];
  const start = raw['start_date'];
  const end = raw['end_date'];
  const rate = raw['daily_rate_vnd'];
  const status = raw['status_code'];

  if (typeof id !== 'string' || id.trim().length === 0 ||
      (name !== null && typeof name !== 'string') ||
      typeof equipment !== 'string' || equipment.trim().length === 0 ||
      typeof start !== 'string' || !isDateOnly(start) ||
      typeof end !== 'string' || !isDateOnly(end) ||
      typeof rate !== 'number' || !Number.isSafeInteger(rate) ||
      rate < 0 ||
      !isStatusCode(status)) {
    throw new Error('Rental DTO không đúng hợp đồng.');
  }

  if (start >= end) {
    throw new Error('Ngày kết thúc phải sau ngày bắt đầu.');
  }

  return {
    rental_id: id,
    customer_name: name,
    equipment_name: equipment,
    start_date: start,
    end_date: end,
    daily_rate_vnd: rate,
    status_code: status
  };
}
```

Đặc điểm của decoder:

- Không nhận chuỗi `"180000"` thay cho số; việc chuyển chuỗi thành số phải là một quyết định rõ ràng khi API thật cho phép.
- Không tự biến mã enum lạ thành `draft` hoặc `completed`, vì như vậy có thể đảo ngược ý nghĩa nghiệp vụ.
- Kiểm tra ngày thật (ví dụ ngày 31/02 sẽ không vượt qua kiểm tra), không chỉ so regex.
- Không giữ thêm các field không thuộc hợp đồng. Nếu cần hỗ trợ DTO phiên bản mới, mở rộng schema/migration có chủ đích.

### 5.3. Mapper thuần cho trạng thái

```ts
const API_STATUS_TO_DOMAIN = {
  DRAFT: 'draft',
  RUNNING: 'active',
  DONE: 'completed'
} as const satisfies Record<RentalStatusCode, RentalStatus>;

export function toRental(dto: RentalDto): Rental {
  return {
    id: dto.rental_id,
    customerName: dto.customer_name,
    equipmentName: dto.equipment_name,
    period: {
      startDate: dto.start_date,
      endDate: dto.end_date
    },
    dailyRateVnd: dto.daily_rate_vnd,
    status: API_STATUS_TO_DOMAIN[dto.status_code]
  };
}
```

Hàm `toRental` không gọi HTTP, không mutate DTO và không biết Angular. Nó có thể được dùng trong adapter REST, test hoặc một công cụ import có cùng hợp đồng. Nếu backend đổi `RUNNING` thành `IN_PROGRESS`, nơi phải cập nhật đầu tiên là decoder/mapper và test hợp đồng, không phải mọi component đang hiển thị badge.

### 5.4. Decoder danh sách phân trang

```ts
export function decodeRentalPage(raw: unknown): RentalPage {
  if (!isRecord(raw) ||
      !Array.isArray(raw['items']) ||
      typeof raw['total_count'] !== 'number' ||
      !Number.isSafeInteger(raw['total_count']) ||
      raw['total_count'] < 0 ||
      typeof raw['page'] !== 'number' ||
      !Number.isSafeInteger(raw['page']) ||
      raw['page'] < 1) {
    throw new Error('Rental page DTO không hợp lệ.');
  }

  const rentals = raw['items'].map(item =>
    toRental(decodeRentalDto(item))
  );

  return {
    rentals,
    totalCount: raw['total_count'],
    page: raw['page']
  };
}
```

Đây là hướng xử lý **transport raw → domain page**. Nếu một phần tử sai hợp đồng, ví dụ chọn **fail cả trang**, thay vì âm thầm bỏ phần tử. Khi sản phẩm muốn hiển thị phần còn dùng được kèm cảnh báo, có thể chọn chính sách *partial success* với error list, nhưng cần mô hình hóa rõ chứ không tự ý nuốt lỗi.

Đừng tính `totalCount = rentals.length`: trang có 20 mục có thể chỉ là trang 1 của 120 mục. Ngược lại, tổng do backend trả có thể thay đổi theo thời gian; nó là một snapshot cho bộ lọc cụ thể, không phải hằng số toàn hệ thống.

## 6. View model: đưa dữ liệu thành hình dạng màn hình cần

Domain có `dailyRateVnd: 180000` và `status: 'active'`. UI có thể cần nhãn tiếng Việt, định dạng tiền và chuỗi mô tả khoảng ngày. Những giá trị này **dẫn xuất được**, nên không cần lưu thành các writable fields cạnh Rental.

```ts
export interface RentalCardVm {
  readonly id: string;
  readonly title: string;
  readonly customerLabel: string;
  readonly periodLabel: string;
  readonly dailyRateLabel: string;
  readonly statusLabel: string;
  readonly statusTone: 'neutral' | 'info' | 'success';
  readonly isFinished: boolean;
}

const STATUS_LABEL: Record<RentalStatus, string> = {
  draft: 'Nháp',
  active: 'Đang thuê',
  completed: 'Đã hoàn thành'
};

const STATUS_TONE: Record<RentalStatus, RentalCardVm['statusTone']> = {
  draft: 'neutral',
  active: 'info',
  completed: 'success'
};

const vndFormatter = new Intl.NumberFormat('vi-VN', {
  style: 'currency',
  currency: 'VND',
  maximumFractionDigits: 0
});

function formatDateOnly(value: string): string {
  const parts = value.split('-');
  // value đã được decoder kiểm tra là YYYY-MM-DD.
  return parts[2] + '/' + parts[1] + '/' + parts[0];
}

export function toRentalCardVm(rental: Rental): RentalCardVm {
  return {
    id: rental.id,
    title: 'Đơn ' + rental.id + ' · ' + rental.equipmentName,
    customerLabel: rental.customerName ?? 'Chưa có tên người thuê',
    periodLabel:
      formatDateOnly(rental.period.startDate) +
      ' – ' +
      formatDateOnly(rental.period.endDate),
    dailyRateLabel: vndFormatter.format(rental.dailyRateVnd) + '/ngày',
    statusLabel: STATUS_LABEL[rental.status],
    statusTone: STATUS_TONE[rental.status],
    isFinished: isRentalFinished(rental)
  };
}
```

Thí dụ `customerName === null` không được hiểu là “Khách ẩn danh” nếu backend chỉ có nghĩa “chưa cập nhật thông tin”. Nhãn hiển thị có thể tùy UX, còn domain vẫn giữ `null` để không mất thông tin gốc.

**Tránh nhét quyền bảo mật vào view model:** `isFinished` được tính từ trạng thái, còn việc **người dùng có quyền chỉnh sửa** cần thông tin quyền hoặc policy ở tầng ứng dụng. Một nút bị ẩn/disabled trên UI không thay thế kiểm tra quyền tại backend.

### Khi locale thay đổi

Ví dụ trên giả định locale cố định `vi-VN`. Nếu ứng dụng có bộ chọn ngôn ngữ hoặc đơn vị tiền, `locale`/`currency` phải trở thành **đầu vào của mapper trình bày** để computed/selector tính lại khi chúng đổi:

```ts
export function formatRate(
  rental: Rental,
  locale: string
): string {
  return new Intl.NumberFormat(locale, {
    style: 'currency',
    currency: 'VND',
    maximumFractionDigits: 0
  }).format(rental.dailyRateVnd);
}
```

Không tự đưa bản dịch chuỗi vào domain model. Nếu dùng NgRx selector memoized với chỉ input `rentals`, việc đổi locale độc lập không kích hoạt selector chạy lại; cần đưa locale vào danh sách input của selector.

## 7. Chia rõ DTO, domain, view model và form draft

Một form chỉnh sửa ngày thuê có thể cần **bản nháp** khác với domain hiện tại. Người dùng muốn sửa, xem trước, rồi Hủy mà dữ liệu server chưa thay đổi.

| Mô hình | Chức năng | Có thể ghi không? | Vòng đời |
| --- | --- | --- | --- |
| `RentalDto` | JSON nhận từ server | Chỉ dùng tại adapter | Một response |
| `Rental` | Dữ kiện nghiệp vụ đã ánh xạ | Thay qua action/service có kiểm soát | State hiện hành |
| `RentalCardVm` | Chuỗi và thuộc tính hiển thị | Thường **chỉ dẫn xuất** | Tính từ domain + UI context |
| `EditRentalDraft` | Dữ liệu người dùng đang chỉnh nhưng chưa lưu | Có | Khi form mở đến lúc submit/hủy |
| `UpdateRentalRequestDto` | Payload gửi server | Tạo một lần khi submit | Một HTTP request |

Tạo draft từ Rental là **bản sao có chủ đích**, không phải anti-pattern lưu lặp state: hai giá trị có quyền thay đổi và vòng đời khác nhau. Draft tồn tại để việc gõ vào form **không** làm thay domain ngay lập tức.

```ts
export interface EditRentalDraft {
  readonly startDate: string;
  readonly endDate: string;
  readonly customerNote: string;
}

export function initialRentalDraft(rental: Rental): EditRentalDraft {
  return {
    startDate: rental.period.startDate,
    endDate: rental.period.endDate,
    customerNote: ''
  };
}
```

Nếu domain được cập nhật từ server trong khi form mở, cần chính sách conflict: giữ draft và cảnh báo, hủy draft, hoặc merge có kiểm soát. Không viết effect tự động sao chép mọi thay đổi domain vào form vì có thể xóa mất dữ liệu chưa lưu của người dùng.

## 8. Chiều ghi: application command → request DTO

Không gửi ngược nguyên `RentalCardVm` lên endpoint cập nhật; các trường `statusLabel`, `statusTone` hoặc chuỗi tiền tệ không thuộc hợp đồng API. Cũng không luôn gửi nguyên domain: có những trường chỉ server được phép quyết định, ví dụ giá thuê đã phê duyệt hoặc trạng thái thanh toán.

Giả sử endpoint tạo đơn nhận:

```json
{
  "equipment_id": "EQ-17",
  "start_date": "2026-12-16",
  "end_date": "2026-12-19",
  "customer_note": null
}
```

Ta định nghĩa ý định ở tầng ứng dụng và DTO xuất:

```ts
export interface CreateRentalCommand {
  readonly equipmentId: string;
  readonly startDate: string;
  readonly endDate: string;
  readonly customerNote: string;
}

export interface CreateRentalRequestDto {
  readonly equipment_id: string;
  readonly start_date: string;
  readonly end_date: string;
  readonly customer_note: string | null;
}

export function toCreateRentalRequest(
  command: CreateRentalCommand
): CreateRentalRequestDto {
  const equipmentId = command.equipmentId.trim();
  if (!equipmentId ||
      !isDateOnly(command.startDate) ||
      !isDateOnly(command.endDate) ||
      command.startDate >= command.endDate) {
    throw new Error('Thông tin tạo đơn thuê không hợp lệ.');
  }

  const note = command.customerNote.trim();
  return {
    equipment_id: equipmentId,
    start_date: command.startDate,
    end_date: command.endDate,
    customer_note: note.length > 0 ? note : null
  };
}
```

Ở đây application command **không** chứa giá `dailyRateVnd` vì giả định server chịu trách nhiệm tính giá. Nếu backend có nghiệp vụ khác, hợp đồng request cần được thống nhất chứ không suy từ DTO response. Với cập nhật, thường dùng một `UpdateRentalCommand`/`UpdateRentalRequestDto` khác, không dùng DTO tạo mới cho mọi thao tác.

**Validation hai phía:** Client kiểm tra để báo lỗi nhanh và tránh request vô nghĩa; backend vẫn phải xác nhận kho thiết bị, ngày thuê, quyền truy cập và giá. Typed TypeScript không phải cơ chế bảo mật.

## 9. Angular Repository: ranh giới HTTP trả domain, không trả DTO

Component hoặc state service thường không cần biết backend dùng `status_code = RUNNING`. Một adapter HTTP (repository) có thể xử lý chuyển đổi trước khi dữ liệu vào ứng dụng:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map } from 'rxjs';

export type RentalFilterStatus = 'all' | RentalStatus;

export interface RentalQuery {
  readonly status: RentalFilterStatus;
  readonly page: number;
}

const DOMAIN_TO_API_STATUS = {
  draft: 'DRAFT',
  active: 'RUNNING',
  completed: 'DONE'
} as const satisfies Record<RentalStatus, RentalStatusCode>;

@Injectable({ providedIn: 'root' })
export class RentalsRepository {
  private readonly http = inject(HttpClient);

  list(query: RentalQuery): Observable<RentalPage> {
    if (!Number.isSafeInteger(query.page) || query.page < 1) {
      throw new Error('Trang phải là số nguyên dương.');
    }

    const params: Record<string, string | number> = {
      page: query.page
    };
    if (query.status !== 'all') {
      params['status'] = DOMAIN_TO_API_STATUS[query.status];
    }

    return this.http.get<unknown>('/api/rentals', { params }).pipe(
      map(decodeRentalPage)
    );
  }

  create(command: CreateRentalCommand): Observable<Rental> {
    return this.http
      .post<unknown>(
        '/api/rentals',
        toCreateRentalRequest(command)
      )
      .pipe(
        map(raw => toRental(decodeRentalDto(raw)))
      );
  }
}
```

**Hợp đồng:** `RentalsRepository.list()` trả domain `RentalPage`, không để mọi consumer tự gọi `toRental()`. `create()` ánh xạ command sang request DTO và parse response cùng quy tắc. Khi API đổi định dạng, phần lớn thay đổi được gói trong adapter.

`HttpClient.get<unknown>` làm rõ điểm cần xác thực JSON. Nếu dữ liệu sai, `decodeRentalPage()` throw trong toán tử `map`, Observable đi vào nhánh error; không silently render dữ liệu giả. Ở application service, lỗi được chuẩn hóa thành trạng thái lỗi có thông điệp người dùng, thay vì hiển thị stack trace.

### Đừng coi repository là nơi định dạng UI

Repository không trả `rateLabel` và `statusTone`, bởi cùng dữ liệu Rental có thể xuất hiện ở danh sách, trang chi tiết, file xuất CSV và dashboard thống kê. Mỗi consumer có nhu cầu trình bày khác nhau, trong khi domain vẫn giữ một ý nghĩa chung.

## 10. State service với RxJS, Signals và view model dẫn xuất

Một danh sách có bộ lọc status và page. Filter là **ý định người dùng**, còn `RentalPage` là dữ liệu đã qua adapter. Ta dùng `toObservable()` để biến thay đổi query thành luồng tải, `switchMap()` hủy GET cũ và `toSignal()` đưa state vào template.

### 10.1. Union loading/error/success

```ts
export type RentalListState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly query: RentalQuery }
  | {
      readonly kind: 'success';
      readonly query: RentalQuery;
      readonly page: RentalPage;
    }
  | {
      readonly kind: 'error';
      readonly query: RentalQuery;
      readonly message: string;
    };

export type RentalListVm =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading' }
  | { readonly kind: 'error'; readonly message: string }
  | {
      readonly kind: 'ready';
      readonly items: readonly RentalCardVm[];
      readonly totalCount: number;
      readonly page: number;
      readonly isEmpty: boolean;
    };

function sameQuery(
  left: RentalQuery | null,
  right: RentalQuery | null
): boolean {
  if (left === null || right === null) return left === right;
  return left.status === right.status && left.page === right.page;
}
```

### 10.2. Facade điều phối nguồn và trình bày

```ts
import { Injectable, Signal, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, distinctUntilChanged, map,
  of, startWith, switchMap
} from 'rxjs';

@Injectable()
export class RentalsListFacade {
  private readonly repository = inject(RentalsRepository);
  private readonly _query = signal<RentalQuery | null>(null);

  readonly query = this._query.asReadonly();

  private readonly state$ = toObservable(this._query).pipe(
    distinctUntilChanged(sameQuery),
    switchMap(query => {
      if (query === null) {
        return of({ kind: 'idle' } as RentalListState);
      }

      return this.repository.list(query).pipe(
        map(page => ({
          kind: 'success',
          query,
          page
        } as RentalListState)),
        startWith({
          kind: 'loading',
          query
        } as RentalListState),
        catchError(() => of({
          kind: 'error',
          query,
          message: 'Không tải được danh sách đơn thuê.'
        } as RentalListState))
      );
    })
  );

  readonly state: Signal<RentalListState> = toSignal(this.state$, {
    initialValue: { kind: 'idle' } as RentalListState
  });

  readonly view = computed<RentalListVm>(() => {
    const query = this.query();
    if (query === null) return { kind: 'idle' };

    const current = this.state();
    if (current.kind === 'idle' ||
        !sameQuery(current.query, query) ||
        current.kind === 'loading') {
      return { kind: 'loading' };
    }
    if (current.kind === 'error') {
      return {
        kind: 'error',
        message: current.message
      };
    }

    const items = current.page.rentals.map(toRentalCardVm);
    return {
      kind: 'ready',
      items,
      page: current.page.page,
      totalCount: current.page.totalCount,
      isEmpty: items.length === 0
    };
  });

  search(status: RentalFilterStatus): void {
    this._query.set({ status, page: 1 });
  }

  goToPage(page: number): void {
    if (!Number.isSafeInteger(page) || page < 1) return;
    this._query.update(current =>
      current === null ? null : { ...current, page }
    );
  }
}
```

**Một nguồn sự thật và các chuyển đổi:**

1. Filter `_query` là nguồn đồng bộ được phép ghi qua các phương thức nghiệp vụ. Không lưu thêm `statusLabel` hoặc `filteredRentals` dưới dạng writable Signal.
2. Repository nhận query và trả domain. `switchMap` unsubscribe GET đang chờ khi query đổi; kết quả của trang trước không được ghi vào state mới.
3. `state` chứa một trong bốn nhánh; không coi `[]` trước HTTP là “server xác nhận không có đơn”.
4. `view` tính danh sách `RentalCardVm` và giá trị `isEmpty` **chỉ trong nhánh success**.
5. `sameQuery` và guard trong computed tránh ghép response của bộ lọc trước vào màn hình vừa được cập nhật, ngay cả khi Signal query đổi trước chu kỳ RxJS mới phát.
6. `totalCount` giữ nguyên từ domain page (nguồn backend), không tính từ `items.length`.

**Giới hạn rõ ràng:** facade minh họa chưa có nút refresh cùng query, vì `distinctUntilChanged(sameQuery)` loại emission trùng. Nếu cần reload sau mutation, thêm một `revision` vào request key hoặc dùng trigger refresh riêng, nhưng không thêm một `effect()` ghi đè domain chỉ để buộc request chạy.

### 10.3. Dùng trong component standalone

```ts
import { Component, inject } from '@angular/core';
import { RentalsListFacade } from './rentals-list.facade';

@Component({
  selector: 'app-rentals-list',
  standalone: true,
  providers: [RentalsListFacade],
  template: `
    <button type="button" (click)="facade.search('all')">
      Tất cả
    </button>
    <button type="button" (click)="facade.search('active')">
      Đang thuê
    </button>

    @let vm = facade.view();
    @switch (vm.kind) {
      @case ('idle') {
        <p>Chọn bộ lọc để bắt đầu.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải đơn thuê...</p>
      }
      @case ('error') {
        <p role="alert">{{ vm.message }}</p>
      }
      @case ('ready') {
        @for (item of vm.items; track item.id) {
          <article>
            <h3>{{ item.title }}</h3>
            <p>{{ item.customerLabel }}</p>
            <p>{{ item.periodLabel }}</p>
            <p>{{ item.dailyRateLabel }}</p>
            <p>{{ item.statusLabel }}</p>
          </article>
        } @empty {
          <p>Không có đơn thuê nào trên trang này.</p>
        }
        <p>Trang {{ vm.page }} · Tổng {{ vm.totalCount }} đơn</p>
      }
    }
  `
})
export class RentalsListComponent {
  readonly facade = inject(RentalsListFacade);
}
```

Template chỉ biết `RentalListVm`; nó không cần tham chiếu tới `status_code`, `daily_rate_vnd` hay decoder. Nếu đổi ngôn ngữ, chuỗi UI được điều chỉnh ở tầng trình bày. Nếu backend thay đổi schema, adapter được sửa mà không cần đi qua mọi view.

## 11. NgRx: lưu domain state, selector tính view model

Trong một tính năng có nhiều component dùng chung entity, NgRx Store là lựa chọn phù hợp. Reducer nên giữ **dữ liệu nghiệp vụ** và metadata cần thiết, không đồng thời lưu `rentals`, `rentalCards`, `totalLabels` và các chuỗi đã format.

```ts
import { createFeatureSelector, createSelector } from '@ngrx/store';

interface RentalsFeatureState {
  readonly entities: Readonly<Record<string, Rental>>;
  readonly ids: readonly string[];
  readonly query: RentalQuery | null;
  readonly totalCount: number | null;
  readonly loading: boolean;
  readonly error: string | null;
}

const selectRentalsFeature =
  createFeatureSelector<RentalsFeatureState>('rentals');

export const selectPageRentals = createSelector(
  selectRentalsFeature,
  state => state.ids
    .map(id => state.entities[id])
    .filter((rental): rental is Rental => rental !== undefined)
);

export const selectRentalCards = createSelector(
  selectPageRentals,
  rentals => rentals.map(toRentalCardVm)
);

export const selectPageCount = createSelector(
  selectRentalsFeature,
  state => state.totalCount
);
```

Ở đây `entities` và `ids` là một dạng state được **chuẩn hóa theo ID**. Việc dùng entity adapter NgRx có thể giúp giảm code reducer khi danh sách lớn. `selectRentalCards` là giá trị dẫn xuất được memoize. Nếu locale động, bổ sung locale vào input selector và mapper, không dùng formatter global cố định rồi chờ selector tự cập nhật.

**Phân biệt tổng:** `state.ids.length` là số rental trong tập ID đã tải (thường là một trang). `totalCount` được lưu riêng vì backend đã cung cấp một dữ kiện mà tập ID hiện tại không suy ra được.

Nếu chọn một rental để chỉnh sửa, lưu `selectedRentalId` là hợp lý. Object rental được chọn nên dùng selector tìm từ `entities`, tránh giữ thêm một bản copy của Rental có thể bị lỗi thời khi reducer cập nhật entity.

### NgRx Effects nên ánh xạ ở đâu?

`RentalsRepository.list()` đã trả domain, nên Effect có thể dispatch `rentalsLoaded({ page })` mà không cần gửi DTO vào action. Reducer cập nhật entity và metadata; selector tạo view model. Nếu ứng dụng đã định nghĩa action ở biên adapter mang DTO, cũng có thể map trong Effect, nhưng đừng để cùng một mapping bị sao chép ở nhiều component hoặc reducer.

**Request key và race:** Khi người dùng đổi filter nhanh, Effect có thể dùng `switchMap` theo action lựa chọn mới; reducer hoặc facade cũng có thể kiểm tra `requestKey` trước khi chấp nhận success. Chỉ so status `loading` là chưa đủ nếu response cũ về không đúng thứ tự. Test Effect và reducer phải chứng minh không ghép dữ liệu của hai truy vấn.

## 12. Khi nào nên tách lớp, khi nào không cần?

Mục tiêu của ba mô hình không phải tạo cấu trúc cho đẹp mà để **cô lập những quyết định thay đổi độc lập**.

### Nên tách DTO và domain khi

- Backend dùng tên trường, enum, định dạng ngày/giá khác với cách ứng dụng nói về nghiệp vụ.
- Cùng domain được nạp từ REST, WebSocket, bộ nhớ offline hoặc nhiều phiên bản API.
- Domain có bất biến và hành động nghiệp vụ phải được kiểm soát.
- Dữ liệu bên ngoài cần runtime validation/normalization để tránh làm hỏng Store.
- API có thể đổi schema độc lập với UI; nhiều tính năng cần dùng một model ổn định.

### Nên có view model riêng khi

- Một màn hình cần chuỗi format, nhãn, icon/tone, dữ liệu gộp hoặc thuộc tính để render.
- Nhiều thành phần UI cần cùng logic presentation và muốn test riêng không cần DOM.
- Locale, theme hoặc quyền của người dùng là đầu vào của cách trình bày.
- Template trở nên khó đọc vì nhiều phép tính và điều kiện lặp đi lặp lại.

### Có thể không cần ba loại riêng khi

- Tính năng CRUD nhỏ, API trả đúng cấu trúc mà UI dùng và chưa có bất biến domain đáng kể.
- Chỉ có một component ngắn, DTO thực chất là dữ liệu read-only đã được kiểm tra, còn view model không có phép biến đổi đáng kể.
- Việc tạo model trung gian chỉ dẫn đến copy từng trường 1:1 mà không cô lập được thay đổi hoặc làm rõ ý nghĩa.

Khi đó có thể dùng cùng một type cho nhiều ngữ cảnh, **nhưng vẫn phải giữ rõ ranh giới tin cậy của dữ liệu ngoài và không trộn logic render vào quy tắc nghiệp vụ**. Khả năng thêm mapper về sau là một lựa chọn kiến trúc, không phải lý do bắt buộc phải tạo tất cả các lớp từ ngày đầu.

## 13. Những bẫy thiết kế thường gặp

| Bẫy | Hệ quả | Cách sửa |
| --- | --- | --- |
| Xem `HttpClient.get<MyDto>()` như validation | JSON sai kiểu vẫn đi vào app | Đọc `unknown` rồi kiểm tra hoặc dùng schema decoder |
| Component trực tiếp kiểm tra `status_code === 'RUNNING'` | Backend đổi enum thì nhiều màn cùng vỡ | Map sang `RentalStatus` tại adapter |
| Domain giữ `formattedPrice` hoặc `statusLabel` | Trộn nghiệp vụ với locale/UI | Dẫn xuất bằng mapper view/computed/selector |
| Store giữ cả domain entity và object card có thể ghi | Có hai bản sự thật dễ lệch | Lưu domain; selector tạo VM |
| Dùng `rentals.length` làm tổng phân trang | Sai khi backend chỉ trả một trang | Giữ `totalCount` từ backend |
| Biến `null` customer thành chuỗi rỗng ở decoder | Mất nghĩa “chưa có dữ liệu” | Giữ null ở domain, chọn nhãn ở UI |
| Parse ngày lịch thành Date rồi format theo local timezone | Có nguy cơ lệch một ngày | Giữ date-only/Temporal hoặc quy tắc lịch rõ ràng |
| Gửi `getRawValue()` hoặc VM trực tiếp lên API | Có thể gửi field không được phép sửa | Tạo command và request DTO tường minh |
| Dùng spread `{ ...dto } as Rental` | Chỉ đổi type trên giấy, không map/invariant | Mapper thuần với trường cụ thể |
| Biến mọi lỗi decode thành mảng rỗng | UI hiểu nhầm lỗi là success rỗng | Union loading/success/error rõ ràng |
| Mở nhiều subscription HTTP trong component | Trùng request, lỗi race khi query đổi | Repository + `switchMap`/resource, owner phù hợp |
| Hard-code locale trong selector nhưng locale có thể đổi | VM không được tính lại | Đưa locale vào dependency của selector/computed |
| Chọn nhiều tầng cho một form cực đơn giản | Boilerplate vượt giá trị | Tách lớp dựa trên ranh giới thay đổi thực sự |

## 14. Kiểm thử mapper: rẻ, nhanh và ít phụ thuộc framework

Mapper và decoder là hàm thuần, nên test bằng dữ liệu JSON ngay cả khi không có TestBed. Những ca này đáng kiểm tra hơn nhiều so với chỉ test một label ở template.

```ts
describe('Rental mapping', () => {
  const validDto: RentalDto = {
    rental_id: 'R-105',
    customer_name: 'Hà Nguyễn',
    equipment_name: 'Máy ảnh',
    start_date: '2026-12-16',
    end_date: '2026-12-19',
    daily_rate_vnd: 180000,
    status_code: 'RUNNING'
  };

  it('map status và tên trường đúng', () => {
    const rental = toRental(decodeRentalDto(validDto));

    expect(rental.id).toBe('R-105');
    expect(rental.status).toBe('active');
    expect(rental.dailyRateVnd).toBe(180000);
    expect(rental.period).toEqual({
      startDate: '2026-12-16',
      endDate: '2026-12-19'
    });
  });

  it('giữ null có ý nghĩa nghiệp vụ', () => {
    const rental = toRental(decodeRentalDto({
      ...validDto,
      customer_name: null
    }));
    expect(rental.customerName).toBeNull();
    expect(toRentalCardVm(rental).customerLabel)
      .toBe('Chưa có tên người thuê');
  });

  it('từ chối enum lạ thay vì đoán', () => {
    expect(() => decodeRentalDto({
      ...validDto,
      status_code: 'ARCHIVED'
    })).toThrow();
  });

  it('từ chối giá sai kiểu hoặc âm', () => {
    expect(() => decodeRentalDto({
      ...validDto,
      daily_rate_vnd: '180000'
    })).toThrow();
    expect(() => decodeRentalDto({
      ...validDto,
      daily_rate_vnd: -1
    })).toThrow();
  });

  it('từ chối ngày không hợp lệ và khoảng ngày ngược', () => {
    expect(() => decodeRentalDto({
      ...validDto,
      start_date: '2026-02-31'
    })).toThrow();
    expect(() => decodeRentalDto({
      ...validDto,
      start_date: '2026-12-20'
    })).toThrow();
  });

  it('giữ totalCount của backend, không suy từ số item', () => {
    const page = decodeRentalPage({
      items: [validDto],
      total_count: 42,
      page: 1
    });
    expect(page.rentals.length).toBe(1);
    expect(page.totalCount).toBe(42);
  });
});
```

Với `toRentalCardVm` có nhãn tiền tệ, test có thể xác minh theo locale được yêu cầu; tránh assert quá chặt vào dấu khoảng trắng đặc biệt của `Intl.NumberFormat` trên mọi runtime. Nên test những phần mang **ý nghĩa nghiệp vụ** bằng number/domain, còn cách hiển thị bằng test UI phù hợp với môi trường ứng dụng.

## 15. Kiểm thử repository và luồng chuyển trạng thái

Đối với adapter HTTP, dùng `HttpTestingController` để kiểm tra request/query và cung cấp body giả. Với facade Signals, cần đồng bộ lịch phát của `toObservable()` trước khi assert request; trong Angular hiện đại có thể dùng `TestBed.tick()`.

### 15.1. Repository nhận DTO nhưng trả domain

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';

describe('RentalsRepository', () => {
  let repository: RentalsRepository;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        RentalsRepository,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    repository = TestBed.inject(RentalsRepository);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('map response list và giữ total count', () => {
    let actual: RentalPage | undefined;
    repository.list({ status: 'active', page: 2 })
      .subscribe(page => { actual = page; });

    const request = httpMock.expectOne(req =>
      req.url === '/api/rentals' &&
      req.method === 'GET' &&
      req.params.get('status') === 'RUNNING' &&
      req.params.get('page') === '2'
    );

    request.flush({
      items: [{
        rental_id: 'R-105',
        customer_name: null,
        equipment_name: 'Máy ảnh',
        start_date: '2026-12-16',
        end_date: '2026-12-19',
        daily_rate_vnd: 180000,
        status_code: 'RUNNING'
      }],
      total_count: 42,
      page: 2
    });

    expect(actual?.rentals[0].status).toBe('active');
    expect(actual?.totalCount).toBe(42);
  });

  it('cho lỗi decode đi qua Observable error', () => {
    let failed = false;
    repository.list({ status: 'all', page: 1 })
      .subscribe({
        error: () => { failed = true; }
      });

    httpMock.expectOne(req =>
      req.url === '/api/rentals' &&
      req.params.get('page') === '1' &&
      !req.params.has('status')
    ).flush({
      items: [{
        rental_id: 'R-106',
        status_code: 'UNKNOWN'
      }],
      total_count: 1,
      page: 1
    });

    expect(failed).toBeTrue();
  });
});
```

Lỗi parse không bị biến thành `[]`. Trong facade, `catchError` ở inner stream chuyển lỗi ấy thành trạng thái `error` để UI không nhầm thành danh sách rỗng thành công.

### 15.2. Facade hủy request cũ và không trộn DTO của hai bộ lọc

```ts
describe('RentalsListFacade', () => {
  let facade: RentalsListFacade;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        RentalsRepository,
        RentalsListFacade,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    facade = TestBed.inject(RentalsListFacade);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('chỉ hiển thị kết quả của query mới nhất', () => {
    facade.search('draft');
    TestBed.tick();
    const old = httpMock.expectOne(req =>
      req.url === '/api/rentals' &&
      req.params.get('status') === 'DRAFT'
    );

    facade.search('active');
    TestBed.tick();
    expect(old.cancelled).toBeTrue();

    const current = httpMock.expectOne(req =>
      req.url === '/api/rentals' &&
      req.params.get('status') === 'RUNNING'
    );
    current.flush({
      items: [{
        rental_id: 'R-105',
        customer_name: 'Hà Nguyễn',
        equipment_name: 'Máy ảnh',
        start_date: '2026-12-16',
        end_date: '2026-12-19',
        daily_rate_vnd: 180000,
        status_code: 'RUNNING'
      }],
      total_count: 42,
      page: 1
    });

    const vm = facade.view();
    expect(vm.kind).toBe('ready');
    if (vm.kind !== 'ready') return;
    expect(vm.items.map(item => item.id)).toEqual(['R-105']);
    expect(vm.totalCount).toBe(42);
  });
});
```

Ở đây `TestBed.tick()` giúp đồng bộ các công việc Signals/effect đã được lên lịch bởi `toObservable()`; nó khác `tick()` của `fakeAsync` dùng điều khiển đồng hồ ảo. Nếu dự án có phiên bản Angular/testing setup khác, chọn cơ chế đồng bộ tương ứng. Không dùng timeout thật để tạo “race” trong unit test.

### 15.3. Những case khác nên thử

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Response thiếu `daily_rate_vnd` | Decoder từ chối; UI báo lỗi |
| Status code mới chưa hỗ trợ | Không tự gán nhãn status cũ |
| `customer_name = null` | Domain giữ null, VM có nhãn fallback |
| Một trang có 3 mục nhưng totalCount = 120 | UI hiểu tổng 120, không phải 3 |
| Chuyển filter khi request cũ đang chờ | Request cũ bị hủy; view không nhận bản ghi cũ |
| HTTP 503 rồi người dùng tìm lại | Stream ngoài tiếp tục hoạt động |
| Form draft đang mở khi entity reload | Không âm thầm xóa nhập liệu chưa lưu |
| Server trả giá tiền dạng chuỗi | Không nhập nhằng số với string |
| Locale đổi trong lúc màn hình active | View model được format lại nếu locale là dependency |
| Command tạo mới có ghi chú trắng | Request gửi `customer_note: null` theo hợp đồng |

## 16. Bài thực hành: tách dữ liệu cho dashboard thiết bị thuê

Một dashboard Angular nhận response từ `GET /api/equipment?page=2`:

```json
{
  "items": [
    {
      "equipment_id": "EQ-17",
      "title": "Máy chiếu",
      "availability_code": "IN_STOCK",
      "daily_price_vnd": 120000,
      "available_units": 3
    },
    {
      "equipment_id": "EQ-18",
      "title": "Máy ảnh",
      "availability_code": "OUT_OF_STOCK",
      "daily_price_vnd": 250000,
      "available_units": 0
    }
  ],
  "total_count": 38,
  "page": 2
}
```

Màn hình muốn hiển thị card thiết bị với nhãn “Còn hàng/Hết hàng”, giá theo ngày và nút “Chọn thuê”. Quyền chọn thuê còn phụ thuộc người dùng có được phép đặt đơn và thiết bị còn hàng hay không; chính sách backend luôn là nơi kiểm tra cuối cùng.

**Yêu cầu:**

1. Định nghĩa `EquipmentDto` phản ánh `snake_case` và `availability_code`; dùng decoder cho JSON dạng `unknown`, kiểm tra giá và số lượng là số nguyên không âm.
2. Định nghĩa `Equipment` ở domain với tên camelCase và status có ý nghĩa như `'available' | 'unavailable'`. Xác định rõ cách xử lý nếu `availability_code = IN_STOCK` nhưng `available_units = 0`: xem là lỗi hợp đồng hay áp dụng policy nào.
3. Tạo `EquipmentCardVm` với nhãn trạng thái, giá formatted và thuộc tính cho phép chọn từ **cả availability và permission**; không nhét chuỗi màu/CSS vào domain.
4. Viết adapter `GET /api/equipment` trả một `EquipmentPage` gồm danh sách domain cùng `totalCount = 38`. Không lấy tổng từ `items.length = 2`.
5. Dùng Signal store hoặc NgRx selector dẫn xuất các card; không lưu đồng thời entity domain và card đã format như hai writable state.
6. Tạo request DTO cho hành động thuê bằng ID thiết bị và khoảng ngày, không gửi giá hiển thị đã format. Kiểm thử ánh xạ DTO, validation, null/thiếu field, stale response và thay filter.

**Tự đối chiếu dữ kiện:** trang 2 trong ví dụ có **2 thiết bị**, nhưng tổng là **38**. Giá của `EQ-17` hiển thị theo `vi-VN` là 120.000 đồng/ngày, còn `EQ-18` là 250.000 đồng/ngày; chúng vẫn được lưu ở domain dưới dạng số nguyên `120000` và `250000`. Nút chọn thuê của EQ-18 phải bị vô hiệu hóa nếu không còn hàng, nhưng UI disable **không** thay thế kiểm tra tồn kho và quyền trên server. Nếu API trả `daily_price_vnd: "120000"`, decoder phải xử lý theo chính sách rõ ràng, không ngầm ép kiểu rồi cho rằng hợp đồng luôn đúng.

## 17. Checklist trước khi chốt thiết kế

1. **Có ranh giới API rõ ràng?** DTO phản ánh transport; dữ liệu JSON ngoài được validate/parse trước khi thành domain.
2. **Domain có ý nghĩa riêng?** Bất biến, trạng thái và các hàm nghiệp vụ không phụ thuộc Angular, HTTP, CSS hay locale.
3. **View model thực sự phục vụ UI?** Nhãn, định dạng, dữ liệu gộp và hiển thị được dẫn xuất từ domain + ngữ cảnh màn hình.
4. **Có tránh lưu lặp không?** Không giữ bản domain và bản view writable rồi cố đồng bộ bằng effect.
5. **Có ngoại lệ dữ kiện nguồn?** Tổng server phân trang, snapshot giá chốt, quyền xác nhận và bản nháp có vòng đời riêng không phải “derived value thừa”.
6. **Đã xử lý null và enum lạ?** Không tự chọn giá trị mặc định làm sai ý nghĩa nghiệp vụ.
7. **Có quy tắc ngày/tiền cụ thể?** Ngày lịch khác thời điểm timezone; số nguyên VND khác cents của USD.
8. **Có mapping chiều ghi rõ ràng?** Command/form draft → request DTO, không gửi nguyên VM hoặc raw object không được phép.
9. **Có xử lý loading/error/empty?** Lỗi parse là lỗi dữ liệu, không phải success với danh sách rỗng.
10. **Có hủy request cũ theo query?** `switchMap`/resource và request key guard ngăn dữ liệu lệch bộ lọc.
11. **Có tách owner và scope?** Repository có thể dùng chung; facade state theo component/route/root tùy nhu cầu.
12. **Có xét đa ngôn ngữ?** Formatter/label phụ thuộc locale/theme/permission phải được dẫn xuất khi đầu vào thay đổi.
13. **Đã kiểm thử độc lập?** Unit test mapper không cần Angular; test HTTP với `HttpTestingController`; test state với query đổi nhanh.
14. **Có đang over-engineer?** Chỉ thêm abstraction nếu cô lập được một hợp đồng, bất biến hoặc quyết định thay đổi độc lập.

## Kết luận

Tách DTO, domain model và view model là cách **giữ trách nhiệm ở đúng ranh giới**, không phải mục tiêu tạo thật nhiều interface. DTO nói theo ngôn ngữ của hệ thống trao đổi; domain giữ ý nghĩa và bất biến nghiệp vụ; view model phục vụ một màn hình và ngữ cảnh trình bày. Với Angular, lớp repository nên nhận JSON chưa tin cậy, validate và ánh xạ thành domain; state service/NgRx giữ dữ kiện nguồn và metadata thật; `computed()`/selector chuyển domain thành hình dạng UI khi cần. Khi gửi dữ liệu, dùng command và request DTO riêng để tránh ghi nhầm trường không được phép. Cấu trúc này hỗ trợ những mục tiêu của `ANGULAR_REACTIVE_PROGRAMMING`: dữ liệu đồng bộ và bất đồng bộ nhất quán, hủy request lỗi thời, giảm state trùng lặp và kiểm thử rõ từng chuyển đổi.

## Tài liệu tham khảo

- Angular — [HTTP client](https://angular.dev/guide/http): `HttpClient`, request, response và quản lý luồng HTTP.
- Angular — [Signals](https://angular.dev/guide/signals): `signal()`, `computed()` và dependency tracking.
- Angular — [RxJS interop with Angular signals](https://angular.dev/ecosystem/rxjs-interop): `toObservable()` và `toSignal()`.
- Angular — [HTTP client testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `expectOne()` và `flush()`.
- TypeScript — [TypeScript Handbook](https://www.typescriptlang.org/docs/handbook/intro.html): union types, narrowing và mô hình hóa dữ liệu.
- NgRx — [NgRx Store guide](https://ngrx.io/guide/store): selectors, trạng thái và luồng action/reducer.
