# Dependency Inversion Principle trong quan hệ giữa chính sách và cơ chế

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **chính sách nghiệp vụ** (policy) với **cơ chế thực thi** (mechanism/detail), kể cả khi chúng đang nằm chung một lớp.
2. Diễn giải hai mệnh đề của **Dependency Inversion Principle (DIP)** và liên hệ chúng với **Dependency Rule** trong Clean Architecture.
3. Thiết kế **port (interface)** thuộc tầng chính sách, để các **adapter** của cơ sở dữ liệu, HTTP hoặc dịch vụ ngoài triển khai mà không kéo chi tiết hạ tầng vào use case.
4. Ghép đối tượng tại **composition root**, kiểm thử use case bằng fake và nhận diện các trường hợp đảo chiều phụ thuộc chỉ mang tính hình thức.

## 1. Vì sao chính sách không nên phụ thuộc vào cơ chế?

Trong một hệ thống phần mềm, **chính sách** trả lời câu hỏi *hệ thống phải quyết định điều gì theo quy tắc nghiệp vụ?*; **cơ chế** trả lời câu hỏi *hệ thống thực hiện công việc kỹ thuật đó bằng cách nào?*

Ví dụ với nghiệp vụ phê duyệt hoàn tiền:

- Chính sách: chỉ đơn hoàn tiền ở trạng thái `PENDING` và có số tiền hợp lệ không vượt 5.000.000 VND mới được phê duyệt.
- Cơ chế: nhận HTTP request, đọc dữ liệu từ PostgreSQL, sử dụng thư viện truy vấn, ghi bản ghi và chuyển kết quả thành HTTP response.

Hai loại quyết định thay đổi vì những lý do khác nhau. Doanh nghiệp có thể điều chỉnh hạn mức phê duyệt nhưng vẫn dùng PostgreSQL; nhóm kỹ thuật có thể thay PostgreSQL bằng một nguồn lưu trữ khác mà không thay hạn mức phê duyệt. Nếu logic xét duyệt trực tiếp tạo kết nối SQL hoặc gọi API framework, một thay đổi kỹ thuật có nguy cơ lan sang mã thể hiện quy tắc nghiệp vụ.

| Tiêu chí | Chính sách (policy) | Cơ chế (mechanism/detail) |
| --- | --- | --- |
| Câu hỏi trung tâm | Quyết định nào là đúng theo nghiệp vụ? | Kết nối, vận chuyển, lưu trữ và hiển thị thế nào? |
| Ví dụ | Điều kiện phê duyệt; hạn mức; chuyển trạng thái hợp lệ | SQL, ORM, HTTP controller, message broker |
| Lý do thay đổi | Quy định, quy trình và mô hình nghiệp vụ | Công nghệ, vận hành, tích hợp, tối ưu hạ tầng |
| Mức cần ổn định | Thường là phần cần được bảo vệ khỏi biến động kỹ thuật | Có thể thay thế theo nhu cầu kỹ thuật |

Điều này không có nghĩa chính sách *không bao giờ thay đổi*; ý chính là **thay đổi ở cơ chế không được tự động buộc chính sách phải đổi**.

## 2. Hai mệnh đề của Dependency Inversion Principle

DIP phát biểu hai nguyên tắc bổ sung cho nhau:

1. **Mô-đun cấp cao không nên phụ thuộc vào mô-đun cấp thấp; cả hai nên phụ thuộc vào abstraction.** Mô-đun cấp cao thể hiện chính sách và trường hợp sử dụng; mô-đun cấp thấp xử lý các công việc kỹ thuật cụ thể.
2. **Abstraction không nên phụ thuộc vào detail; detail nên phụ thuộc vào abstraction.** Hợp đồng không được bị chi phối bởi kiểu dữ liệu hoặc API của thư viện, cơ sở dữ liệu hay framework cụ thể.

Đây là sự **đảo chiều phụ thuộc của mã nguồn**, không nhất thiết là đảo chiều lời gọi lúc chạy. Use case vẫn cần *gọi* chức năng lưu trữ, nhưng mã nguồn use case chỉ biết `RefundRepository`, không biết `PostgresRefundRepository`. Lớp lưu trữ nhập (import) hợp đồng đó và triển khai nó.

Sơ đồ quan hệ phụ thuộc ban đầu thường là:

```text
ApproveRefund (chính sách) ──import/gọi trực tiếp──> Prisma/PostgreSQL (cơ chế)
```

Sau khi áp dụng DIP, **hợp đồng do phía chính sách sở hữu**:

```text
ApproveRefund ──phụ thuộc──> RefundRepository <──triển khai── PostgresRefundRepository
       (use case)                (port)                     (adapter)
```

Các mũi tên trên chỉ **phụ thuộc mã nguồn**. Tại thời điểm chạy, một đối tượng `ApproveRefund` có thể gọi `save()` trên đối tượng `PostgresRefundRepository` được truyền vào. Điều này không làm use case phụ thuộc trực tiếp vào tên lớp hay thư viện PostgreSQL khi biên dịch.

### DIP liên hệ với Dependency Rule như thế nào?

Trong Clean Architecture, **Dependency Rule** yêu cầu các phụ thuộc mã nguồn đi **vào trong**, từ phần chi tiết bên ngoài đến phần chính sách bên trong. Entity chứa quy tắc nghiệp vụ cốt lõi; use case điều phối nghiệp vụ ứng dụng; interface adapter chuyển đổi dữ liệu; framework và database là những chi tiết ở ngoài cùng.

```mermaid
flowchart TB
    subgraph OUTER["Bên ngoài: cơ chế"]
        HTTP["HTTP Controller"]
        SQL["PostgresRefundRepository"]
    end
    subgraph INNER["Bên trong: chính sách"]
        UC["ApproveRefund - use case"]
        PORT["RefundRepository - output port"]
        ENTITY["Refund - entity"]
        UC --> PORT
        UC --> ENTITY
    end
    HTTP --> UC
    SQL --> PORT
    SQL --> ENTITY
```

Mũi tên thể hiện quan hệ **import/tham chiếu kiểu** giữa các thành phần; chúng không nhất thiết thể hiện thứ tự thực thi. Port được đặt cùng tầng với nhu cầu nghiệp vụ mà nó phục vụ, thường là tầng application/use case. Không cần chuyển mọi interface vào tầng entity.

DIP là nguyên tắc thiết kế phụ thuộc tổng quát; Dependency Rule áp dụng nguyên tắc ấy thành ranh giới kiến trúc cụ thể. **Dependency Injection (DI)** là một cách đưa implementation vào qua constructor hoặc hàm tạo; chỉ dùng DI mà vẫn để use case phụ thuộc vào interface của ORM thì chưa giải quyết đúng vấn đề.

## 3. Ví dụ: tách nghiệp vụ phê duyệt hoàn tiền khỏi PostgreSQL

Giả sử ứng dụng có yêu cầu: chỉ duyệt yêu cầu hoàn tiền đang chờ, số tiền phải là số nguyên VND dương và không vượt 5.000.000 VND. Khi duyệt thành công, hệ thống lưu trạng thái `APPROVED`.

### 3.1. Thiết kế bị phụ thuộc trực tiếp vào cơ chế

```ts
import { PrismaClient } from "@prisma/client";

class ApproveRefund {
  constructor(private readonly prisma: PrismaClient) {}

  async execute(id: string): Promise<void> {
    const refund = await this.prisma.refund.findUnique({ where: { id } });
    if (!refund) throw new Error("REFUND_NOT_FOUND");
    if (refund.status !== "PENDING") throw new Error("REFUND_NOT_PENDING");
    if (refund.amountVnd <= 0 || refund.amountVnd > 5_000_000) {
      throw new Error("INVALID_REFUND_AMOUNT");
    }

    await this.prisma.refund.update({
      where: { id },
      data: { status: "APPROVED" },
    });
  }
}
```

Ở đây, quy tắc kinh doanh và thao tác Prisma nằm chung một mô-đun. `ApproveRefund` phải biết API `findUnique`, `update` và hình dạng dữ liệu do ORM trả về. Khi thay công cụ lưu trữ, use case có thể phải sửa theo dù điều kiện phê duyệt không thay đổi. Kiểm thử hành vi nghiệp vụ cũng bị gắn với cách giả lập Prisma.

### 3.2. Đưa quy tắc bất biến vào entity

Ví dụ tiếp theo dùng TypeScript, chia thành các file tương ứng với ranh giới kiến trúc. Phần entity chỉ chứa trạng thái và quy tắc duyệt; không import HTTP, SQL hay ORM.

```ts
// domain/Refund.ts
export type RefundStatus = "PENDING" | "APPROVED";

export class Refund {
  constructor(
    public readonly id: string,
    public readonly amountVnd: number,
    private currentStatus: RefundStatus,
  ) {}

  get status(): RefundStatus {
    return this.currentStatus;
  }

  approve(): void {
    if (this.currentStatus !== "PENDING") {
      throw new Error("REFUND_NOT_PENDING");
    }
    if (!Number.isSafeInteger(this.amountVnd) || this.amountVnd <= 0) {
      throw new Error("INVALID_REFUND_AMOUNT");
    }
    if (this.amountVnd > 5_000_000) {
      throw new Error("APPROVAL_LIMIT_EXCEEDED");
    }

    this.currentStatus = "APPROVED";
  }
}
```

Đặt `approve()` trong entity giúp bảo vệ quy tắc chuyển trạng thái ở những nơi sử dụng đối tượng này. Giá trị `5_000_000` đại diện cho một chính sách cố định trong ví dụ; nếu hạn mức thay đổi theo loại khách hàng hoặc cấu hình được phê duyệt, có thể đưa quyết định đó vào domain service/policy và truyền dữ liệu cần thiết cho entity. Không nên bắt entity tự gọi cơ sở dữ liệu để tìm cấu hình.

### 3.3. Định nghĩa output port và use case ở tầng application

```ts
// application/RefundRepository.ts
import type { Refund } from "../domain/Refund";

export interface RefundRepository {
  findById(id: string): Promise<Refund | null>;
  save(refund: Refund): Promise<void>;
}
```

`RefundRepository` diễn đạt **nhu cầu của use case**: lấy một `Refund` và lưu `Refund` sau khi thay đổi. Nó không nói đến `PrismaClient`, câu SQL, HTTP status, connection pool hay tên bảng.

```ts
// application/ApproveRefund.ts
import type { RefundStatus } from "../domain/Refund";
import type { RefundRepository } from "./RefundRepository";

export class ApproveRefund {
  constructor(private readonly refunds: RefundRepository) {}

  async execute(id: string): Promise<{ id: string; status: RefundStatus }> {
    const refund = await this.refunds.findById(id);
    if (!refund) throw new Error("REFUND_NOT_FOUND");

    refund.approve();
    await this.refunds.save(refund);

    return { id: refund.id, status: refund.status };
  }
}
```

Use case chịu trách nhiệm **điều phối**: nạp dữ liệu, yêu cầu entity áp dụng quy tắc, lưu kết quả và trả dữ liệu ứng dụng. Nếu cách lưu trữ thay đổi, chữ ký và logic của `ApproveRefund` vẫn có thể được giữ nguyên.

### 3.4. Cho adapter hạ tầng phụ thuộc vào port

Adapter PostgreSQL biết chi tiết bảng và SQL. Những chi tiết đó được giữ tại tầng infrastructure:

```ts
// infrastructure/SqlRefundRepository.ts
import { Refund, type RefundStatus } from "../domain/Refund";
import type { RefundRepository } from "../application/RefundRepository";

type RefundRow = {
  id: string;
  amount_vnd: number;
  status: RefundStatus;
};

// Giao diện kỹ thuật nội bộ của adapter, không lộ vào application.
export interface SqlClient {
  query<Row>(
    sql: string,
    parameters: readonly unknown[],
  ): Promise<{ rows: Row[] }>;
}

export class SqlRefundRepository implements RefundRepository {
  constructor(private readonly db: SqlClient) {}

  async findById(id: string): Promise<Refund | null> {
    const result = await this.db.query<RefundRow>(
      "SELECT id, amount_vnd, status FROM refunds WHERE id = $1",
      [id],
    );
    const row = result.rows[0];
    return row ? new Refund(row.id, row.amount_vnd, row.status) : null;
  }

  async save(refund: Refund): Promise<void> {
    await this.db.query(
      "UPDATE refunds SET status = $1 WHERE id = $2",
      [refund.status, refund.id],
    );
  }
}
```

Đây là một adapter minh họa cho trọng tâm DIP; hệ thống thực tế còn cần đảm bảo tính nguyên tử, xử lý ghi đồng thời, lỗi kết nối và ánh xạ kiểu dữ liệu. SQL sử dụng tham số thay vì nối trực tiếp dữ liệu vào câu truy vấn.

Nếu sau này thay PostgreSQL bằng một kho dữ liệu khác, chỉ cần có một adapter mới đáp ứng `RefundRepository` và thay cấu hình ghép nối ở điểm khởi tạo. Không cần nhập driver mới vào entity hoặc use case.

### 3.5. Ghép implementation ở composition root

```ts
// bootstrap/makeApproveRefund.ts
import { ApproveRefund } from "../application/ApproveRefund";
import {
  SqlRefundRepository,
  type SqlClient,
} from "../infrastructure/SqlRefundRepository";

export function makeApproveRefund(db: SqlClient): ApproveRefund {
  const repository = new SqlRefundRepository(db);
  return new ApproveRefund(repository);
}
```

Tại **composition root** (ví dụ startup của web server), ứng dụng khởi tạo SQL client từ cấu hình môi trường rồi gọi `makeApproveRefund(db)` để truyền implementation vào use case. HTTP controller chỉ cần gọi `approveRefund.execute(id)` và chuyển đổi kết quả/lỗi sang HTTP response. Tầng ngoài được phép biết tầng trong khi lắp ráp hệ thống; hướng phụ thuộc mã nguồn của use case không bị đảo ngược.

Không bắt buộc dùng một DI container. Constructor injection hoặc hàm tạo thuần như trên là đủ khi số lượng phụ thuộc còn quản lý được.

## 4. Kiểm thử chính sách mà không cần cơ sở dữ liệu

Một dấu hiệu rõ ràng của DIP được áp dụng tốt là có thể kiểm thử quy tắc bằng một implementation in-memory của cùng port:

```ts
// test/ApproveRefund.test.ts
import { test } from "node:test";
import { strict as assert } from "node:assert";
import { Refund } from "../domain/Refund";
import { ApproveRefund } from "../application/ApproveRefund";
import type { RefundRepository } from "../application/RefundRepository";

class FakeRefundRepository implements RefundRepository {
  constructor(private readonly items: Map<string, Refund>) {}

  async findById(id: string): Promise<Refund | null> {
    return this.items.get(id) ?? null;
  }

  async save(refund: Refund): Promise<void> {
    this.items.set(refund.id, refund);
  }
}

test("duyệt yêu cầu hợp lệ và lưu trạng thái mới", async () => {
  const refunds = new Map([
    ["refund-1", new Refund("refund-1", 1_000_000, "PENDING")],
  ]);
  const useCase = new ApproveRefund(new FakeRefundRepository(refunds));

  const result = await useCase.execute("refund-1");

  assert.deepEqual(result, { id: "refund-1", status: "APPROVED" });
  assert.equal(refunds.get("refund-1")?.status, "APPROVED");
});

test("không duyệt yêu cầu vượt hạn mức", async () => {
  const refunds = new Map([
    ["refund-2", new Refund("refund-2", 6_000_000, "PENDING")],
  ]);
  const useCase = new ApproveRefund(new FakeRefundRepository(refunds));

  await assert.rejects(
    useCase.execute("refund-2"),
    /APPROVAL_LIMIT_EXCEEDED/,
  );
  assert.equal(refunds.get("refund-2")?.status, "PENDING");
});
```

Các tình huống nên kiểm tra tiếp gồm: không tìm thấy yêu cầu, trạng thái đã `APPROVED`, số tiền bằng 0 hoặc không phải số nguyên an toàn, số tiền đúng hạn mức và lỗi khi `save()`. Fake giúp kiểm tra **quyết định nghiệp vụ** nhanh, xác định rõ, độc lập với database. Đồng thời vẫn cần **integration test** riêng cho SQL adapter để xác nhận mapping, truy vấn, giao dịch và tính nhất quán khi nhiều yêu cầu chạy đồng thời; fake không chứng minh được những điều này.

> **Lưu ý về đồng thời:** Ví dụ `findById` → `approve` → `save` chưa giải quyết trường hợp hai tiến trình duyệt cùng một yêu cầu. Ở production, có thể dùng transaction, optimistic locking hoặc cập nhật có điều kiện. Cơ chế bảo vệ phải được triển khai tại adapter/ranh giới lưu trữ phù hợp, trong khi bất biến nghiệp vụ vẫn được diễn đạt rõ ở phía chính sách.

## 5. Thiết kế abstraction đúng hướng

Không phải cứ thêm interface là đạt DIP. Hãy xác định **ai có nhu cầu** và **ai sở hữu hợp đồng**.

| Thiết kế | Đánh giá | Lý do |
| --- | --- | --- |
| `ApproveRefund` nhận `RefundRepository` do application định nghĩa | Phù hợp | Use case diễn đạt nhu cầu; adapter triển khai chi tiết |
| `ApproveRefund` nhận `PrismaClient` qua constructor | Chưa đạt mục tiêu | Có DI nhưng vẫn phụ thuộc trực tiếp API của ORM |
| Interface `RefundRepository` đặt ở infrastructure và trả `Prisma.Refund` | Vi phạm ranh giới | Use case vẫn phải biết kiểu và hợp đồng do cơ chế chi phối |
| Adapter SQL import `RefundRepository` và ánh xạ row thành `Refund` | Phù hợp | Phụ thuộc từ ngoài đi vào; chi tiết dữ liệu nằm ở adapter |
| Port tổng quát `executeSql(query: string): Promise<any>` | Abstraction kém | Chính sách phải biết SQL và cơ chế truy vấn |

Một port tốt nên có những đặc điểm sau:

- **Tên theo nhu cầu của use case**, như `findById` và `save`, thay vì theo API của công cụ lưu trữ.
- **Kiểu dữ liệu ở phía trong** là domain object hoặc DTO ứng dụng; không chứa `Request`, `Response`, `ResultSet`, entity ORM hay loại lỗi độc quyền của driver.
- **Hợp đồng vừa đủ** cho các use case thực sự cần đến; tránh một interface hàng chục phương thức buộc mọi adapter phải triển khai chức năng không dùng.
- **Quy ước lỗi và tính nhất quán rõ ràng**: cần phân biệt không tìm thấy, ghi thất bại, xung đột phiên bản; mô tả yêu cầu giao dịch khi nghiệp vụ cần.
- **Có thể triển khai và kiểm thử độc lập**: một fake đơn giản và một adapter thực đều tuân thủ cùng ngữ nghĩa.

### Không nhầm DIP với các khái niệm liên quan

| Khái niệm | Vai trò | Câu hỏi kiểm tra |
| --- | --- | --- |
| **DIP** | Định hướng phụ thuộc giữa chính sách, abstraction và detail | Use case đang import điều gì? |
| **Dependency Rule** | Ràng buộc phụ thuộc đi vào các tầng trong của Clean Architecture | Kiểu dữ liệu và import có vượt ranh giới vào chiều sai không? |
| **Dependency Injection** | Cơ chế cung cấp đối tượng phụ thuộc từ bên ngoài | Đối tượng cụ thể được truyền vào ở đâu? |
| **Inversion of Control (IoC)** | Ý tưởng chuyển việc điều phối/khởi tạo sang nơi khác | Ai quyết định luồng điều khiển hoặc vòng đời đối tượng? |

DI là công cụ thường dùng để hiện thực hóa DIP, nhưng **không thay thế** DIP. Ngược lại, DIP cũng có thể đạt được qua truyền hàm (function injection) hay những cấu trúc khác, miễn là chính sách không biết implementation cụ thể.

## 6. Sai lầm phổ biến và cách nhận biết

**Sai lầm 1 — Interface ở sai phía ranh giới.** Đặt `IDatabaseService` trong package hạ tầng rồi để use case import interface đó chỉ thay tên kiểu cụ thể bằng một kiểu khác do hạ tầng sở hữu. Khi đổi API hạ tầng, abstraction vẫn kéo theo chính sách. Hãy khai báo port cạnh nơi sử dụng nó và để adapter import vào.

**Sai lầm 2 — Rò rỉ kiểu dữ liệu của framework.** Port trả `Response`, `Prisma.Model`, `EntityManager` hoặc `QueryBuilder`, làm tầng bên trong phải import thư viện bên ngoài. Hãy chuyển đổi sang domain object/DTO ở adapter và xác định kiểu lỗi ứng dụng có ý nghĩa nghiệp vụ.

**Sai lầm 3 — Lạm dụng abstraction.** Tạo interface cho mọi class, kể cả hàm tính toán thuần ổn định và không có ranh giới biến động nào, khiến hệ thống khó đọc. Tập trung đặt port tại điểm chính sách cần giao tiếp với cơ chế có thể thay đổi: persistence, đồng hồ, email, API, file system, message broker.

**Sai lầm 4 — Chuyển tất cả logic vào adapter.** Nếu `SqlRefundRepository` tự quyết định hạn mức duyệt, thay adapter có thể làm thay nghiệp vụ. Adapter nên chịu trách nhiệm chuyển đổi và giao tiếp kỹ thuật, còn quy tắc duyệt ở entity/use case hoặc domain service.

**Sai lầm 5 — Nghĩ rằng fake thay được integration test.** Test fake chỉ xác nhận use case tuân thủ hợp đồng giả định. Cần kiểm tra adapter thật có cùng ngữ nghĩa, đặc biệt với giao dịch, cạnh tranh ghi, retry và xử lý lỗi từ hệ thống ngoài.

## 7. Quy trình tái cấu trúc một use case đang gắn với framework

1. **Chỉ ra chính sách cần giữ nguyên**: điều kiện, bất biến, đầu vào/đầu ra và các tình huống lỗi có ý nghĩa nghiệp vụ; bổ sung kiểm thử hành vi trước khi chuyển code nếu cần.
2. **Xác định thao tác với cơ chế**: đọc/ghi dữ liệu, gửi thông điệp, lấy thời gian, gọi API; phân biệt thao tác nào thực sự thuộc nhu cầu của use case.
3. **Tạo port ở tầng trong** với phương thức và kiểu dữ liệu theo ngôn ngữ nghiệp vụ. Di chuyển bất biến vào entity/domain service và quy trình điều phối vào use case.
4. **Viết adapter** để chuyển dữ liệu, ánh xạ lỗi và thực hiện thao tác hạ tầng; cho adapter triển khai port.
5. **Ghép phụ thuộc tại composition root** để controller hoặc entry point sử dụng use case đã được cung cấp implementation.
6. **Xác minh hai lớp kiểm thử**: unit test cho chính sách bằng fake; integration test cho adapter thật. Kiểm tra các import để đảm bảo không có kiểu framework lọt vào domain/application.

Một cách rà soát thực tế là thử trả lời câu hỏi: **Nếu ngày mai thay PostgreSQL bằng dịch vụ lưu trữ khác, những file nào phải sửa?** Với ranh giới DIP tốt, câu trả lời tập trung ở adapter, cấu hình và composition root; các quy tắc phê duyệt và bài test của use case không cần sửa chỉ vì thay công nghệ.

## 8. Bài tập vận dụng

Một ứng dụng bán hàng có lớp `CreateOrderService` nhận trực tiếp `Express.Request`, dùng `PrismaClient` để kiểm tra tồn kho, tính tổng tiền, lưu đơn hàng rồi dùng SDK email để gửi xác nhận. Hãy đề xuất cách thiết kế lại theo DIP:

1. Liệt kê phần nào là chính sách và phần nào là cơ chế.
2. Đề xuất ít nhất hai output port và xác định tầng sở hữu mỗi port.
3. Vẽ hướng phụ thuộc mã nguồn từ controller, use case, entity và adapter tới các abstraction.
4. Nêu cách test quy tắc tính tiền mà không khởi động Express, Prisma hoặc dịch vụ email.

**Gợi ý tự kiểm:** `CreateOrder` nhận DTO ứng dụng, điều phối entity/domain service; các port như `InventoryAvailability`/`OrderRepository` hoặc `OrderConfirmationSender` được định nghĩa phía application khi use case cần; adapter Prisma và email SDK triển khai các port. Express controller chuyển HTTP request thành input DTO, composition root lắp đặt implementation. Quy tắc tính tiền được kiểm thử với dữ liệu thuần; adapter có integration test riêng. Nếu gửi email có thể thất bại sau khi lưu đơn, cần xác định rõ chính sách xử lý (ví dụ outbox hoặc retry) thay vì bỏ qua tính nhất quán.

## Tổng kết kiến thức

**DIP bảo vệ chính sách khỏi sự biến động của cơ chế bằng cách đảo hướng phụ thuộc mã nguồn thông qua các abstraction thuộc phía chính sách.** Trong Clean Architecture, các use case và entity quyết định nghiệp vụ; port mô tả những gì chúng cần; adapter đáp ứng port bằng công nghệ cụ thể; composition root kết nối các đối tượng khi chạy. Giá trị thực tế được thể hiện qua khả năng đổi hạ tầng trong phạm vi giới hạn, kiểm thử nghiệp vụ độc lập và giữ Dependency Rule nhất quán giữa các tầng.
