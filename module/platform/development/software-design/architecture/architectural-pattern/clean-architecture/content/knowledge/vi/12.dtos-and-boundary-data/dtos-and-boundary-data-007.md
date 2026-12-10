# Ngăn rò rỉ thông tin nhạy cảm và tránh cho khách hàng sửa trường nội bộ

## 1. Vì sao dữ liệu đi qua boundary là một vấn đề bảo mật?

Một ứng dụng học tập có thể lưu thông tin tài khoản gồm tên hiển thị, tiểu sử, email, vai trò quản trị, trạng thái xác minh, mã tổ chức, mã băm mật khẩu và ghi chú xử lý nội bộ. Tuy nhiên, khi học viên cập nhật hồ sơ, họ chỉ cần sửa **tên hiển thị** và **tiểu sử**. Khi ứng dụng trả kết quả, họ cũng không cần nhận toàn bộ bản ghi.

Hai lỗi phổ biến xuất hiện khi hệ thống xem đối tượng JSON nhận từ client hoặc bản ghi ORM là đối tượng nghiệp vụ có thể dùng trực tiếp:

1. **Mass assignment/overposting:** client tự thêm trường mà giao diện không hiển thị, chẳng hạn role, tenantId, emailVerified hoặc internalNotes; backend cập nhật các trường này vì gán cả request body vào model.
2. **Excessive data exposure:** backend trả nguyên bản ghi database ra response; client nhận thêm passwordHash, token, email cá nhân, thông tin vận hành hoặc dữ liệu của người dùng khác.

Trong **Clean Architecture**, DTO (Data Transfer Object) và dữ liệu biên là nơi xác định **hợp đồng được phép đi qua ranh giới**, còn Entity/Use Case bảo vệ chính sách nghiệp vụ. Một boundary tốt không chỉ làm mã độc lập với HTTP, database và framework theo Dependency Rule, mà còn giảm diện tích dữ liệu có thể bị đọc hoặc sửa ngoài ý muốn.

**Mục tiêu học tập:**

- Nhận biết những đường rò rỉ dữ liệu nhạy cảm và đường cập nhật trái phép trường nội bộ.
- Phân biệt **input DTO, output DTO, Use Case input/output model, Domain Entity và ORM record**.
- Thiết kế danh sách trường được phép (**allowlist**), xác thực runtime, kiểm tra danh tính và phân quyền ở phía server.
- Viết mapper tường minh ở controller/presenter và persistence adapter, không chuyển thẳng dữ liệu giữa các lớp.
- Kiểm thử những trường không được đọc, không được sửa, giới hạn tenant và hành vi khi có request đồng thời.

## 2. Những loại dữ liệu cần tách biệt

| Loại dữ liệu | Mục đích | Chủ sở hữu hợp đồng | Có thể chứa trường nội bộ? |
| --- | --- | --- | --- |
| **HTTP input DTO** | Dữ liệu client được phép gửi cho một thao tác cụ thể | Inbound adapter/API contract | Không được chấp nhận trường ngoài danh sách cho phép |
| **Use Case input model** | Yêu cầu nghiệp vụ đã chuẩn hóa, kèm danh tính đáng tin cậy | Application | Chỉ những dữ kiện Use Case thực sự cần |
| **Domain Entity/Value Object** | Trạng thái và invariant nghiệp vụ | Domain | Có thể chứa dữ liệu nghiệp vụ riêng tư nếu thật sự cần; không tự trở thành response |
| **Persistence record/ORM model** | Biểu diễn lưu trữ, schema, metadata và quan hệ | Persistence adapter/database | Có thể chứa cả trường nhạy cảm và kỹ thuật |
| **Use Case output model** | Kết quả ứng dụng cần công bố | Application | Chỉ dữ liệu cần cho kết quả use case |
| **HTTP output DTO** | Dữ liệu thực sự được công bố qua API | Presenter/output adapter | Được xác định theo đối tượng nhận, quyền và API contract |

**Điểm then chốt:** có DTO không đồng nghĩa tự động an toàn. Nếu input DTO được khai báo bằng TypeScript nhưng runtime vẫn gán toàn bộ request body, hoặc output DTO chỉ được dùng để chú thích kiểu trong khi controller trả nguyên ORM object, nguy cơ vẫn tồn tại.

### 2.1. Cùng một tài khoản có nhiều hình chiếu dữ liệu

| Trường của bản ghi tài khoản | Học viên tự sửa hồ sơ | Response hồ sơ của chính mình | Nhân viên được phân quyền | Chú ý |
| --- | --- | --- | --- | --- |
| displayName | Có | Có | Có, theo yêu cầu | Cần giới hạn độ dài và xử lý hiển thị an toàn |
| bio | Có | Có | Tùy chính sách | Không tự coi văn bản nhập là HTML an toàn |
| email | Không trong thao tác sửa hồ sơ này | Chỉ ở API riêng khi cần | Tùy quyền | Thay email thường cần xác minh riêng |
| role | Không | Không ở DTO hồ sơ công khai | Chỉ qua use case quản trị | Không để request tùy ý ghi role |
| tenantId | Không | Thường không cần | Chỉ khi nghiệp vụ cần | Lấy phạm vi từ ngữ cảnh tin cậy |
| emailVerified | Không | Tùy API và quyền | Tùy quyền | Chỉ quy trình xác minh được thay đổi |
| passwordHash / resetToken | Không | **Không bao giờ ở API hồ sơ** | Không | Dù đã băm vẫn là dữ liệu nhạy cảm |
| internalNotes | Không | Không | Chỉ nhóm được ủy quyền | Cần ranh giới truy cập riêng |
| version / updatedAt | Không tùy ý sửa | Có thể công bố metadata đã chọn | Tùy quyền | Dùng để kiểm soát concurrency, không phải trường cập nhật tự do |

**Tối thiểu hóa dữ liệu (data minimization):** mỗi endpoint chỉ đọc, xử lý, lưu và trả những trường cần thiết cho mục tiêu đã xác nhận. Điều này áp dụng cả response, log, audit event, queue payload, cache, analytics và dữ liệu gửi sang hệ thống đối tác.

## 3. Threat model ngắn cho bài toán sửa hồ sơ

Giả sử actor là một học viên đã đăng nhập, có quyền sửa hồ sơ của **chính họ**, nhưng không được nâng quyền, chuyển hồ sơ sang tổ chức khác hoặc sửa trạng thái xác minh.

| Mục tiêu của kẻ tấn công | Cách thử thường gặp | Ranh giới phải bảo vệ |
| --- | --- | --- |
| Nâng vai trò thành quản trị viên | Gửi JSON có role = ADMIN | Input schema + Use Case + chính sách quyền |
| Sửa hồ sơ người khác | Thay profileId trong URL | Phân quyền theo đối tượng, không chỉ đăng nhập |
| Vượt giới hạn tổ chức | Gửi tenantId khác hoặc đoán ID | Tenant scope tin cậy ở Application và truy vấn DB |
| Đánh dấu email đã xác minh | Gửi emailVerified = true | Không cho trường này qua DTO; có use case xác minh riêng |
| Đọc secret hoặc ghi chú nội bộ | Gọi API và kiểm tra response/error | Output DTO allowlist và mapper |
| Rò rỉ khi xử lý lỗi | Gây exception để nhận raw DB row hoặc stack | Error presenter và log redaction |
| Gây ghi đè đồng thời | Gửi hai PATCH vào cùng hồ sơ | Conditional update/optimistic concurrency |
| Chèn nội dung nguy hiểm | Gửi HTML/script trong bio | Validation đầu vào theo chính sách và output encoding ở nơi render |

**Điều cần lưu ý:** client không đáng tin cậy ngay cả khi người dùng đã đăng nhập. Việc ẩn trường trên frontend, đặt disabled input hoặc không hiển thị nút quản trị **không phải** cơ chế phân quyền. Client có thể tự tạo HTTP request, sửa payload hoặc gọi API trực tiếp.

## 4. Mass assignment/overposting: lỗi ở biên ghi

### 4.1. Ví dụ sai: dùng nguyên request body làm dữ liệu cập nhật

~~~ts
// Ví dụ CỐ Ý KHÔNG AN TOÀN
app.patch("/profiles/:id", async (req, res) => {
  const updated = await prisma.user.update({
    where: { id: req.params.id },
    data: { ...req.body },
  });
  res.json(updated);
});
~~~

Client có thể gửi một JSON chưa từng xuất hiện trên giao diện:

~~~json
{
  "displayName": "Người học mới",
  "bio": "Quan tâm tới kiến trúc phần mềm",
  "role": "ADMIN",
  "tenantId": "another-tenant",
  "emailVerified": true,
  "internalNotes": "Đã được phê duyệt"
}
~~~

Nếu ORM chấp nhận các trường tương ứng, lỗi **overposting** có thể biến thao tác sửa hồ sơ thành thao tác nâng quyền hoặc sửa metadata. Nếu ORM từ chối một số trường, điều đó chỉ là chi tiết tình cờ của schema hiện tại, không phải bằng chứng API an toàn.

Trong thiết kế sai này còn có **hai lỗ hổng độc lập**:

- Không kiểm tra người gọi có quyền sửa ID trong URL hay không (**Broken Object Level Authorization/IDOR**).
- Trả toàn bộ bản ghi qua response, có thể làm lộ thông tin riêng tư (**excessive data exposure**).

### 4.2. Chú thích TypeScript không đủ để bảo vệ runtime

~~~ts
type UpdateProfileDto = {
  displayName?: string;
  bio?: string | null;
};

// Kiểu ở đây không chứng minh dữ liệu runtime chỉ có hai trường.
const input = req.body as UpdateProfileDto;
await prisma.user.update({
  where: { id: req.params.id },
  data: { ...input },
});
~~~

Ép kiểu bằng **as**, định nghĩa interface, Pick/Omit hoặc generic TypeScript chỉ kiểm tra mã lúc biên dịch (thậm chí việc ép kiểu có thể bỏ qua kiểm tra). Khi JSON đã được parse tại runtime, nó có thể mang nhiều trường khác. Nếu tiếp tục dùng spread, trường bất ngờ vẫn có thể được truyền đi.

**Biện pháp đúng phải có ở runtime:** kiểm tra schema, xác định danh sách trường cho phép, tạo input mới từ các trường đó và thực hiện phân quyền. Chọn **reject unknown fields** hoặc **strip unknown fields** tùy API contract, nhưng phải chắc chắn trường không được cho phép không bao giờ tới lệnh cập nhật. Đối với thao tác nhạy cảm, từ chối các trường lạ thường giúp phát hiện client lỗi hoặc hành vi cố ý.

## 5. Ranh giới đầu vào: chỉ chấp nhận thay đổi công khai

Trong ví dụ này, HTTP PATCH chỉ cho phép hai trường:

- **displayName:** chuỗi không rỗng, sau chuẩn hóa khoảng trắng, tối đa 80 ký tự theo quy tắc ví dụ.
- **bio:** chuỗi tối đa 280 ký tự, hoặc null để xóa tiểu sử.

Không có role, tenantId, passwordHash, status hoặc emailVerified trong DTO. Chúng có use case và cơ chế phân quyền riêng nếu nghiệp vụ cần cập nhật.

### 5.1. Schema runtime với chính sách từ chối trường lạ

Ví dụ minh họa dùng **Zod** để kiểm tra HTTP payload tại inbound adapter:

~~~ts
// src/adapters/http/update-profile-schema.ts
import { z } from "zod";

export const UpdateProfileBodySchema = z.object({
  displayName: z.string().trim().min(1).max(80).optional(),
  bio: z.string().trim().max(280).nullable().optional(),
})
  .strict()
  .refine((body) => Object.keys(body).length > 0, {
    message: "At least one field must be supplied",
  });

export type UpdateProfileBody = z.infer<
  typeof UpdateProfileBodySchema
>;
~~~

**Ý nghĩa các quyết định:**

- **strict():** từ chối role, tenantId, emailVerified và mọi khóa không nằm trong hợp đồng.
- **optional():** hỗ trợ PATCH; trường vắng mặt nghĩa là **không thay đổi**.
- **nullable():** riêng bio cho phép null để **xóa giá trị**.
- **trim(), min(), max():** validation định dạng ở biên. Domain có thể tiếp tục bảo vệ invariant để những đường gọi khác không bỏ qua quy tắc.
- **refine():** không chấp nhận PATCH rỗng nếu sản phẩm quy định một lần sửa phải có ít nhất một trường.

Với API khác, có thể dùng JSON Schema/Ajv hoặc cơ chế validation runtime tương đương. Điểm chính là schema **được thi hành** trước khi tạo Use Case input, không chỉ dùng để mô tả tài liệu.

### 5.2. Phân biệt PATCH: vắng mặt, null và giá trị

| Request | Ý nghĩa trong API ví dụ |
| --- | --- |
| { "displayName": "Linh" } | Chỉ đổi tên, giữ nguyên bio |
| { "bio": "Thích học thiết kế" } | Chỉ đổi bio |
| { "bio": null } | Xóa bio |
| { "bio": "" } | Đặt bio thành chuỗi rỗng (nếu quy tắc cho phép) |
| { "role": "ADMIN" } | Từ chối vì không thuộc DTO |
| { "tenantId": "t2" } | Từ chối; tenant không được chọn từ body |
| {} | Từ chối vì không có trường nào được cập nhật |

Không được dùng giá trị mặc định bừa bãi làm biến mất sự khác biệt giữa **không gửi** và **muốn xóa**. Một câu lệnh kiểu **bio = req.body.bio || null** sẽ đổi cả chuỗi rỗng thành null và dễ gây mất dữ liệu ngoài ý muốn.

### 5.3. Định danh và phạm vi phải đến từ ngữ cảnh tin cậy

Một client có thể gửi:

~~~json
{
  "actorId": "someone-else",
  "tenantId": "admin-tenant",
  "displayName": "Tài khoản mới"
}
~~~

Backend **không được** dùng actorId/tenantId tự khai làm bằng chứng quyền hạn. Hãy lấy **subject ID, tenant ID và quyền** từ ngữ cảnh xác thực đã được middleware hoặc auth boundary **xác minh**: chữ ký token, issuer, audience, expiry, session và chính sách thu hồi khi thích hợp.

Ngay cả JWT chứa subject/tenant cũng chỉ đáng tin sau khi được xác thực hợp lệ; **decode mà không verify** không đủ. Nếu dùng session, phải xem xét chính sách CSRF, cookie và xác thực của session tại ranh giới HTTP.

## 6. Domain model: chỉ chứa dữ liệu cần cho nghiệp vụ hồ sơ

Đối với use case sửa **thông tin hồ sơ công khai**, một cách giảm rủi ro là để Domain model của bài toán này chỉ chứa id, tenantId, version, displayName và bio. Lớp này **không cần biết** passwordHash hoặc internalNotes được lưu ra sao.

Điều đó không có nghĩa passwordHash hay role không bao giờ được xuất hiện trong Domain của cả hệ thống. Chúng có thể thuộc **Auth/Identity domain** hay use case quản trị khác. Điểm cần bảo vệ là **mỗi boundary chỉ nhận đúng dữ liệu mình sở hữu và cần dùng**.

~~~ts
// src/domain/learner-profile.ts
export type ProfileData = Readonly<{
  id: string;
  tenantId: string;
  version: number;
  displayName: string;
  bio: string | null;
}>;

export type PublicProfilePatch = Readonly<{
  displayName?: string;
  bio?: string | null;
}>;

export class ProfileDomainError extends Error {
  constructor() {
    super("INVALID_PUBLIC_PROFILE");
  }
}

export class LearnerProfile {
  private constructor(private readonly data: ProfileData) {}

  static restore(data: ProfileData): LearnerProfile {
    if (
      typeof data.id !== "string" || !data.id.trim() ||
      typeof data.tenantId !== "string" || !data.tenantId.trim() ||
      !Number.isSafeInteger(data.version) || data.version < 0 ||
      typeof data.displayName !== "string" ||
      !data.displayName.trim() || data.displayName.length > 80 ||
      (data.bio !== null && (
        typeof data.bio !== "string" || data.bio.length > 280
      ))
    ) {
      throw new ProfileDomainError();
    }
    return new LearnerProfile({ ...data });
  }

  changePublicInfo(patch: PublicProfilePatch): LearnerProfile {
    // Domain tự bảo vệ invariant cả khi bị gọi ngoài HTTP adapter.
    if (
      (patch.displayName !== undefined &&
        typeof patch.displayName !== "string") ||
      (patch.bio !== undefined && patch.bio !== null &&
        typeof patch.bio !== "string")
    ) {
      throw new ProfileDomainError();
    }

    const displayName = patch.displayName === undefined
      ? this.data.displayName
      : patch.displayName.trim();

    const bio = patch.bio === undefined
      ? this.data.bio
      : patch.bio === null
        ? null
        : patch.bio.trim();

    return LearnerProfile.restore({
      ...this.data,
      displayName,
      bio,
    });
  }

  get id(): string { return this.data.id; }
  get tenantId(): string { return this.data.tenantId; }
  get version(): number { return this.data.version; }
  get displayName(): string { return this.data.displayName; }
  get bio(): string | null { return this.data.bio; }
}
~~~

**Phân chia trách nhiệm:** inbound adapter kiểm tra hình dạng request; Domain kiểm tra invariant của hồ sơ; Application kiểm tra **ai** được phép thay đổi **hồ sơ nào**; persistence adapter đọc/ghi các trường tương ứng và kiểm soát đồng thời.

Trong thực tế, nên thống nhất cách đếm độ dài ký tự Unicode nếu sản phẩm yêu cầu tính theo ký tự người dùng nhìn thấy thay vì số UTF-16 code units. Quy tắc của ví dụ dùng độ dài chuỗi JavaScript; cùng quy tắc phải được kiểm thử nhất quán trong các lớp.

## 7. Application Use Case: quyền sửa không được quyết định bằng DTO

Use Case giữ phân quyền ở ranh giới ứng dụng, tránh việc một controller nào đó quên kiểm tra quyền trước khi gọi repository. Port lưu trữ là abstraction của phía trong; adapter mới dùng database cụ thể.

### 7.1. Port và input/output model

~~~ts
// src/application/profile-ports.ts
import type { LearnerProfile, PublicProfilePatch } from "../domain/learner-profile";

export type AuthenticatedActor = Readonly<{
  subjectId: string;
  tenantId: string;
}>;

export type UpdateOwnProfileInput = Readonly<{
  actor: AuthenticatedActor; // Từ auth boundary đã xác minh.
  profileId: string;
  patch: PublicProfilePatch;
}>;

export type UpdateOwnProfileOutput = Readonly<{
  id: string;
  displayName: string;
  bio: string | null;
}>;

export interface LearnerProfileRepository {
  findForTenant(id: string, tenantId: string): Promise<LearnerProfile | null>;

  /**
   * Chỉ cập nhật các cột hồ sơ công khai, với điều kiện:
   * id, tenantId và version đang trùng expectedVersion.
   * false nếu không cập nhật được vì version/phạm vi thay đổi.
   */
  savePublicFields(
    profile: LearnerProfile,
    expectedVersion: number,
  ): Promise<boolean>;
}
~~~

### 7.2. Use Case xác nhận đúng người, đúng phạm vi

~~~ts
// src/application/update-own-profile.ts
import type {
  LearnerProfileRepository,
  UpdateOwnProfileInput,
  UpdateOwnProfileOutput,
} from "./profile-ports";

export type ProfileApplicationErrorCode =
  | "FORBIDDEN"
  | "PROFILE_NOT_FOUND"
  | "PROFILE_CONFLICT";

export class ProfileApplicationError extends Error {
  constructor(public readonly code: ProfileApplicationErrorCode) {
    super(code);
  }
}

export class UpdateOwnProfile {
  constructor(private readonly profiles: LearnerProfileRepository) {}

  async execute(
    input: UpdateOwnProfileInput,
  ): Promise<UpdateOwnProfileOutput> {
    // Luật ví dụ: chỉ học viên được sửa hồ sơ mang chính subjectId.
    if (input.actor.subjectId !== input.profileId) {
      throw new ProfileApplicationError("FORBIDDEN");
    }

    // Không lấy tenantId từ request body; truy vấn bị giới hạn tenant.
    const current = await this.profiles.findForTenant(
      input.profileId,
      input.actor.tenantId,
    );
    if (!current) {
      throw new ProfileApplicationError("PROFILE_NOT_FOUND");
    }

    const changed = current.changePublicInfo(input.patch);
    const saved = await this.profiles.savePublicFields(
      changed,
      current.version,
    );
    if (!saved) {
      throw new ProfileApplicationError("PROFILE_CONFLICT");
    }

    // Output model: liệt kê tường minh những trường được phép công bố.
    return {
      id: changed.id,
      displayName: changed.displayName,
      bio: changed.bio,
    };
  }
}
~~~

Use Case không nhận **role**, **tenantId**, **ownerId** hay **emailVerified** từ payload người dùng để sửa. Actor đã được xác thực được truyền qua một nguồn tin cậy; việc một actor được phép cập nhật đối tượng nào vẫn được Application kiểm tra. Repository lại áp dụng **tenantId** trong cả truy vấn đọc và cập nhật, giúp bảo vệ theo chiều sâu.

Ví dụ chọn chính sách **chỉ cho sửa hồ sơ của chính mình**. Nếu nhân viên hỗ trợ cần sửa thay, nên thiết kế một use case riêng như AdminUpdateLearnerProfile với quy định ủy quyền, phạm vi tổ chức, audit và danh sách trường rõ ràng. Đừng nới lỏng UpdateOwnProfile bằng cách nhận role từ client.

**Lưu ý về lỗi:** với tài nguyên nhạy cảm, API có thể chọn trả cùng một mã 404 cho đối tượng không tồn tại và đối tượng không thuộc phạm vi để giảm khả năng suy đoán tồn tại. Điều này là quyết định của security/API policy ở lớp trình bày; không nên tiết lộ chi tiết truy vấn hoặc tên tenant trong response.

## 8. Persistence adapter: chọn cột để đọc và chỉ ghi cột cho phép

Giả sử database có bảng user chứa nhiều cột ngoài hồ sơ công khai:

~~~text
user
├─ id, tenantId, displayName, bio, version
├─ email, emailVerified, role
├─ passwordHash, resetTokenHash
└─ internalNotes, securityFlags
~~~

Một adapter phù hợp không cần SELECT toàn bộ hàng cho use case sửa tên và bio. Nó **chọn các cột tối thiểu**, dựng Domain model thuần, và **ghi tường minh** hai cột được phép với điều kiện optimistic concurrency.

~~~ts
// src/adapters/db/prisma-learner-profile-repository.ts
import type { PrismaClient } from "@prisma/client";
import { LearnerProfile } from "../../domain/learner-profile";
import type { LearnerProfileRepository } from "../../application/profile-ports";

export class PrismaLearnerProfileRepository
  implements LearnerProfileRepository {
  constructor(private readonly db: PrismaClient) {}

  async findForTenant(id: string, tenantId: string) {
    const row = await this.db.user.findFirst({
      where: { id, tenantId },
      select: {
        id: true,
        tenantId: true,
        version: true,
        displayName: true,
        bio: true,
      },
    });
    if (!row) return null;
    return LearnerProfile.restore(row);
  }

  async savePublicFields(
    profile: LearnerProfile,
    expectedVersion: number,
  ): Promise<boolean> {
    const result = await this.db.user.updateMany({
      where: {
        id: profile.id,
        tenantId: profile.tenantId,
        version: expectedVersion,
      },
      data: {
        displayName: profile.displayName,
        bio: profile.bio,
        version: { increment: 1 },
      },
    });
    return result.count === 1;
  }
}
~~~

Ví dụ giả định schema Prisma có **user** và các cột đúng kiểu, **id** duy nhất, **tenantId** được gắn đúng vào mỗi bản ghi và **version** được khởi tạo cho dữ liệu cũ. Một số hệ quản trị hoặc phiên bản ORM có khác biệt về API; khi áp dụng, phải kiểm chứng schema thật và chạy integration test.

**Hai lớp phòng vệ trong adapter:**

1. **Projection khi đọc:** không lấy passwordHash, email, role, internalNotes; vì thế Use Case không thể vô tình serialize những trường chưa từng được cấp.
2. **Allowlist khi ghi:** chỉ cập nhật displayName, bio và version hệ thống; dù dữ liệu runtime có trường ngoài ý muốn, câu lệnh không nhận chúng.

Để chống lỗi ghi đè khi hai PATCH cùng đọc version 7, cả hai cùng thử update có điều kiện version 7. Chỉ một lệnh thành công và tăng version; lệnh còn lại nhận count = 0, được Application chuyển thành xung đột. Client có thể đọc lại hồ sơ rồi gửi thay đổi mới.

**Không nên dựa vào TypeScript private hay việc tên trường bắt đầu bằng dấu gạch dưới để bảo mật dữ liệu.** Bảo mật đến từ projection, phân quyền và câu lệnh cập nhật giới hạn ở runtime.

## 9. HTTP controller và output DTO được ánh xạ tường minh

Inbound HTTP adapter đọc định danh từ ngữ cảnh xác thực đã được middleware xác minh, kiểm tra body bằng schema runtime và gọi Use Case. Output adapter tạo một DTO nhỏ từ kết quả đã được Application cho phép công bố.

### 9.1. DTO trả về chỉ có những trường cho phép

~~~ts
// src/adapters/http/public-profile-dto.ts
import type { UpdateOwnProfileOutput } from "../../application/profile-ports";

export type PublicProfileDto = Readonly<{
  profileId: string;
  displayName: string;
  bio: string | null;
}>;

export function toPublicProfileDto(
  result: UpdateOwnProfileOutput,
): PublicProfileDto {
  return {
    profileId: result.id,
    displayName: result.displayName,
    bio: result.bio,
  };
}
~~~

Không có spread từ Entity, bản ghi database hoặc object trả bởi SDK. Danh sách trường được công bố là **rõ ràng**, dễ review và có thể test.

Một DTO cho trang hồ sơ công khai có thể khác DTO cho chính chủ, và khác hoàn toàn DTO cho người quản trị đã được ủy quyền. Không nên có một **UserDto** dùng cho mọi endpoint rồi dựa vào frontend để ẩn trường.

### 9.2. Inbound adapter xác thực payload và ngữ cảnh

~~~ts
// src/adapters/http/update-own-profile-handler.ts
import type { Request, Response, NextFunction } from "express";
import type { UpdateOwnProfile } from "../../application/update-own-profile";
import { UpdateProfileBodySchema } from "./update-profile-schema";
import { toPublicProfileDto } from "./public-profile-dto";

type VerifiedIdentity = Readonly<{
  subjectId: string;
  tenantId: string;
}>;

export function updateOwnProfileHandler(useCase: UpdateOwnProfile) {
  return async (req: Request, res: Response, next: NextFunction) => {
    // Giả định middleware trước đó đã XÁC THỰC và ghi identity.
    const identity = res.locals.identity as VerifiedIdentity | undefined;
    if (!identity) {
      res.status(401).json({ code: "UNAUTHENTICATED" });
      return;
    }

    const parsed = UpdateProfileBodySchema.safeParse(req.body);
    if (!parsed.success) {
      res.status(400).json({ code: "INVALID_INPUT" });
      return;
    }

    try {
      const result = await useCase.execute({
        actor: {
          subjectId: identity.subjectId,
          tenantId: identity.tenantId,
        },
        profileId: req.params.profileId,
        patch: {
          displayName: parsed.data.displayName,
          bio: parsed.data.bio,
        },
      });

      res.status(200).json(toPublicProfileDto(result));
    } catch (error) {
      next(error); // Error middleware sẽ ánh xạ code an toàn.
    }
  };
}
~~~

**Điều kiện tiên quyết:** middleware bảo vệ route phải thực sự xác minh token/session và quyền truy cập, không chỉ gán dữ liệu từ một header do client tự đặt vào res.locals. Type assertion trong ví dụ **không thay thế việc xác thực** ở runtime. Application vẫn kiểm tra subject và tenant để không phụ thuộc hoàn toàn vào một controller duy nhất.

Ví dụ response thành công:

~~~json
{
  "profileId": "learner-42",
  "displayName": "Người học mới",
  "bio": "Quan tâm tới Clean Architecture"
}
~~~

Response không tiết lộ email, role, passwordHash, tenantId, securityFlags, internalNotes hoặc ORM metadata. Việc không trả trường nào phải dựa trên **contract và đối tượng nhận**, không phải ẩn có điều kiện trong giao diện.

### 9.3. Xử lý lỗi không phơi bày dữ liệu nội bộ

Không trả thẳng thông báo exception, stack trace, tên bảng, câu SQL hoặc chi tiết từ SDK cho client:

~~~ts
// Ví dụ CỐ Ý KHÔNG AN TOÀN
catch (error) {
  res.status(500).json({ error });
}
~~~

Thay vào đó, error presenter nên ánh xạ các mã lỗi có thể dự đoán thành response tối thiểu, ví dụ:

| Lỗi bên trong | Kết quả API có thể chọn | Điều không nên công bố |
| --- | --- | --- |
| Payload không hợp lệ | 400 INVALID_INPUT | Raw request chứa trường nhạy cảm |
| Chưa đăng nhập | 401 UNAUTHENTICATED | Chi tiết token/session |
| Không được phép sửa | 403 FORBIDDEN hoặc 404 theo chính sách | Danh tính chủ sở hữu khác |
| Hồ sơ không tồn tại/không thuộc phạm vi | 404 NOT_FOUND | Tên tenant hoặc kết quả truy vấn |
| Dữ liệu Domain sai | 400/422 theo API contract | Chi tiết cấu trúc nội bộ |
| Version xung đột | 409 PROFILE_CONFLICT | Bản ghi mới của người khác |
| Database/SDK lỗi | 500/503 mã lỗi chung | SQL, connection string, stack, secret |

Các lỗi kỹ thuật vẫn phải được ghi nhận để vận hành, nhưng log phải **lọc/redact** trường nhạy cảm và chỉ ghi lượng thông tin cần thiết. Không dùng một middleware logging vô tình ghi toàn bộ body hoặc headers trước khi áp dụng chính sách dữ liệu.

## 10. Ranh giới bảo mật không kết thúc ở response

### 10.1. Logging, audit, tracing và analytics

Các nguồn rò rỉ thường bị bỏ sót:

- Log cả **req.body** để debug; payload chứa email, token, câu trả lời riêng tư hoặc dữ liệu được nhập nhầm.
- Log toàn bộ **Authorization header**, cookie, session, access token hoặc signed checkout URL.
- Ghi nguyên object ORM vào tracing span, error reporting, analytics hoặc queue message.
- Cất response chứa thông tin riêng tư trong shared cache mà không phân vùng theo người dùng/quyền.
- Xuất file CSV, báo cáo hoặc backup phát sinh từ truy vấn có nhiều cột hơn mục tiêu cần dùng.

**Cách tiếp cận an toàn:** audit event ghi **ai, thao tác nào, đối tượng nào, thời gian, kết quả và correlation ID**, không cần sao chép toàn bộ dữ liệu nhạy cảm trước/sau. Mã định danh hoặc trường riêng tư có thể cần mã hóa/tokenization hoặc kiểm soát quyền truy cập log tùy chính sách. Access token và passwordHash không nên xuất hiện trong log để “tiện điều tra”.

### 10.2. Output encoding khác với kiểm tra input

Một bio có thể chứa ký tự đặc biệt, dấu ngoặc HTML hoặc chuỗi giống script. **Giới hạn độ dài** và lưu dưới dạng chuỗi chưa đủ bảo vệ khi hiển thị trong HTML.

- Tại HTTP input, kiểm tra cấu trúc, độ dài và yêu cầu nội dung theo nghiệp vụ.
- Tại nơi hiển thị, dùng **contextual output encoding** hoặc framework rendering an toàn, tránh đưa chuỗi người dùng vào HTML/JavaScript bằng API nguy hiểm.
- Nếu thực sự cho phép rich text, áp dụng sanitizer có chính sách cho phép cụ thể và biện pháp bảo vệ riêng.

Không cố “làm sạch mọi HTML” trong Domain nếu Domain không biết dữ liệu sẽ được hiển thị ở ngữ cảnh HTML, email hay văn bản thuần. Boundary hiển thị phải bảo vệ ngữ cảnh đầu ra của chính nó.

### 10.3. Phân quyền trên từng đối tượng và từng trường

**Authentication** trả lời “ai là người gọi”; **authorization** trả lời “người đó được phép làm gì với tài nguyên này”. Hai kiểm tra không thay thế nhau.

Trong hệ thống nhiều tổ chức:

1. Auth boundary xác minh subject và tenant scope.
2. Application xác nhận actor được sửa profileId theo chính sách.
3. Repository đọc và cập nhật với điều kiện **id + tenantId**, không chỉ id.
4. Input schema chỉ cho phép trường thuộc **UpdateOwnProfile**.
5. Output DTO chỉ công bố trường mà người nhận được quyền xem.

Một API quản trị có thể có quyền sửa trường role, nhưng quyền đó phải được thiết kế qua **use case quản trị riêng**, có chính sách cấp quyền, kiểm tra cấp bậc, phạm vi tổ chức và audit. Chỉ thêm một cờ isAdmin từ client không làm thao tác an toàn.

### 10.4. Không tự động serialize Domain/ORM object

Đoạn mã sau cũng nguy hiểm dù đã qua Use Case:

~~~ts
// Ví dụ CỐ Ý KHÔNG AN TOÀN
const account = await repository.findById(id);
res.json(account); // Có thể lộ các field trong object.
~~~

Class serializer, decorator exclude hoặc trường private trong TypeScript có thể có ích, nhưng **đừng xem đó là lớp bảo vệ duy nhất**. Khi schema hoặc cách serialize thay đổi, trường mới có thể xuất hiện ngoài ý muốn. Một **output DTO allowlist** tường minh và kiểm thử các trường không được có thường đáng tin cậy hơn.

## 11. Concurrency, cập nhật từng phần và schema evolution

### 11.1. Phân biệt quyền sửa với tính nhất quán

Một request chỉ chứa displayName và bio **vẫn có thể** ghi đè sửa đổi của người dùng khác nếu hai request đọc cùng phiên bản cũ rồi lưu toàn bộ hồ sơ. Vì vậy ví dụ dùng **optimistic concurrency** với version:

~~~text
Request A đọc version = 7
Request B đọc version = 7

A UPDATE ... WHERE id = X AND tenantId = T AND version = 7
  -> count = 1; version trở thành 8

B UPDATE ... WHERE id = X AND tenantId = T AND version = 7
  -> count = 0; Application trả PROFILE_CONFLICT
~~~

Với API cần kiểm soát cả thay đổi xảy ra **trước khi** client gửi PATCH (không chỉ giữa lượt đọc và ghi của server), có thể cấp **ETag/If-Match** hoặc revision token do server tạo. Client được phép **gửi lại một điều kiện tiền đề**, nhưng không được tự sửa trường version trong database.

### 11.2. JSON Patch và cập nhật nested object

Một số API cho phép client gửi danh sách thao tác như “replace /role” hoặc “set /settings/admin”. Nếu dùng JSON Patch, dynamic update path hoặc deep merge, chỉ cấm trường role ở top-level là **chưa đủ**. Cần:

- Allowlist **đường dẫn cụ thể**, kể cả thuộc tính lồng nhau.
- Kiểm tra kiểu dữ liệu của **giá trị sau áp dụng patch**.
- Cấm sửa thuộc tính sở hữu hệ thống qua bất kỳ alias hoặc đường dẫn phụ nào.
- Tránh merge không kiểm soát vào object chứa prototype, metadata hoặc quan hệ ORM.

Trong chức năng chỉ sửa hai trường công khai, một DTO có hai trường tường minh thường an toàn và dễ hiểu hơn generic patch engine.

### 11.3. Thêm một cột không tự động thêm một trường API

Giả sử database bổ sung scholarshipTier, riskFlag hoặc accountLockedAt. Những cột mới **không được tự xuất hiện** trong response và cũng không được client cập nhật, chỉ vì ORM model tự sinh thêm property. Hãy yêu cầu review riêng cho:

1. Mục tiêu và tác nhân có cần trường mới không?
2. Ai có quyền xem, ai được sửa và nguồn nào có thẩm quyền?
3. Có yêu cầu audit, mã hóa, thời hạn lưu giữ hoặc chính sách riêng tư không?
4. Có phải cập nhật input/output DTO, port, mapper, tests và tài liệu API không?

Tách DTO khỏi schema lưu trữ giúp thay đổi công nghệ và cấu trúc database mà không vô tình mở rộng quyền của client.

## 12. Kiểm thử an toàn ở các boundary

### 12.1. Contract test cho input DTO

Kiểm tra cả payload hợp lệ lẫn payload cố thêm trường nội bộ:

~~~ts
// Ví dụ Vitest: test trực tiếp runtime schema
import { describe, it, expect } from "vitest";
import { UpdateProfileBodySchema } from
  "../src/adapters/http/update-profile-schema";

describe("UpdateProfileBodySchema", () => {
  it("chỉ chấp nhận các trường sửa hồ sơ", () => {
    const parsed = UpdateProfileBodySchema.safeParse({
      displayName: " Học viên mới ",
      bio: null,
    });
    expect(parsed.success).toBe(true);
    if (parsed.success) {
      expect(parsed.data.displayName).toBe("Học viên mới");
    }
  });

  it("từ chối role, tenantId và trường lạ", () => {
    for (const payload of [
      { displayName: "Linh", role: "ADMIN" },
      { bio: null, tenantId: "other-tenant" },
      { emailVerified: true },
      { internalNotes: "approved" },
    ]) {
      expect(UpdateProfileBodySchema.safeParse(payload).success)
        .toBe(false);
    }
  });

  it("phân biệt trường không gửi và xóa bio", () => {
    const unchanged = UpdateProfileBodySchema.parse({
      displayName: "Linh",
    });
    expect(unchanged.bio).toBeUndefined();

    const cleared = UpdateProfileBodySchema.parse({
      bio: null,
    });
    expect(cleared.bio).toBeNull();
  });
});
~~~

### 12.2. Unit test Use Case: không sửa hồ sơ người khác

~~~ts
import { it, expect } from "vitest";
import { LearnerProfile } from "../src/domain/learner-profile";
import { UpdateOwnProfile } from "../src/application/update-own-profile";

it("không đọc hoặc ghi nếu subject khác profileId", async () => {
  let reads = 0;
  let writes = 0;
  const useCase = new UpdateOwnProfile({
    findForTenant: async () => {
      reads += 1;
      return null;
    },
    savePublicFields: async () => {
      writes += 1;
      return true;
    },
  });

  await expect(useCase.execute({
    actor: { subjectId: "learner-1", tenantId: "school-1" },
    profileId: "learner-2",
    patch: { displayName: "Khác" },
  })).rejects.toThrow("FORBIDDEN");

  expect(reads).toBe(0);
  expect(writes).toBe(0);
});

it("chỉ chuyển trường công khai vào port lưu", async () => {
  const saves: Array<{ tenantId: string; version: number }> = [];
  const original = LearnerProfile.restore({
    id: "learner-1",
    tenantId: "school-1",
    version: 3,
    displayName: "Ban đầu",
    bio: "Giới thiệu cũ",
  });
  const useCase = new UpdateOwnProfile({
    findForTenant: async () => original,
    savePublicFields: async (value, version) => {
      saves.push({ tenantId: value.tenantId, version });
      return true;
    },
  });

  const result = await useCase.execute({
    actor: { subjectId: "learner-1", tenantId: "school-1" },
    profileId: "learner-1",
    patch: { displayName: "Tên mới", bio: null },
  });

  expect(result).toEqual({
    id: "learner-1",
    displayName: "Tên mới",
    bio: null,
  });
  expect(saves).toEqual([{ tenantId: "school-1", version: 3 }]);
});
~~~

Các unit test trên chứng minh **chính sách ứng dụng**: không được sửa hồ sơ khác, không thay tenant trong lệnh lưu và output chỉ chứa dữ liệu công khai. Vì repository là fake, các test này **chưa chứng minh** câu SQL và tenant scope thật được thực thi đúng.

### 12.3. Kiểm thử output DTO không tiết lộ trường cấm

~~~ts
import { it, expect } from "vitest";
import { toPublicProfileDto } from
  "../src/adapters/http/public-profile-dto";

it("không công bố secret và trường quản trị", () => {
  const dto = toPublicProfileDto({
    id: "learner-1",
    displayName: "Người học",
    bio: null,
  });

  expect(Object.keys(dto).sort()).toEqual([
    "bio", "displayName", "profileId",
  ]);
  expect(dto).not.toHaveProperty("role");
  expect(dto).not.toHaveProperty("passwordHash");
  expect(dto).not.toHaveProperty("internalNotes");
  expect(dto).not.toHaveProperty("tenantId");
});
~~~

**Test danh sách khóa** có ích hơn chỉ kiểm tra một hoặc hai trường nhạy cảm đã biết, vì khi thêm trường mới vào domain/ORM, response vẫn phải giữ chính xác hợp đồng công bố.

### 12.4. Integration test cần thiết cho adapter và API

Những kịch bản nên chạy với database và API test client trong môi trường kiểm soát:

| Kịch bản | Kỳ vọng |
| --- | --- |
| Client gửi role = ADMIN cùng tên | 400 hoặc bị loại bỏ theo contract; role không đổi |
| Client gửi tenantId của tổ chức khác | Không thể chuyển bản ghi sang tenant khác |
| Học viên A PATCH ID của học viên B | Bị từ chối, không có thay đổi dữ liệu |
| Actor đúng ID nhưng token thuộc tenant khác | Không đọc/ghi được bản ghi ngoài phạm vi |
| Client gửi passwordHash, emailVerified hoặc internalNotes | Không có trường nào được ghi |
| Cập nhật tên hiển thị hợp lệ | Chỉ displayName/bio và metadata hệ thống được phép thay đổi |
| Hai request cùng version | Một thành công, một nhận xung đột |
| API trả kết quả sau cập nhật | Không có role, email, passwordHash, internalNotes, tenantId |
| ORM ném exception | Response chung, không có SQL, stack hoặc connection string |
| Client thử nested/dynamic patch path | Trường nội bộ không thể bị sửa qua đường dẫn khác |

Khi kiểm thử logging và error reporting, dùng **dữ liệu giả** có marker để xác nhận token, cookie, private fields và request body nhạy cảm không đi vào log ngoài ý muốn. Không cần đưa mật khẩu hoặc secret thật vào test.

## 13. Các lỗi thiết kế thường gặp và cách tránh

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Frontend ẩn nút sửa role rồi coi là đủ | API vẫn nhận payload tự chế | Runtime allowlist + kiểm tra quyền ở server |
| Tạo input DTO bằng interface nhưng spread req.body | TypeScript không loại trường lúc chạy | Parse runtime và dựng object mới từ field được phép |
| Trả nguyên ORM row hoặc Entity | Lộ field nội bộ khi schema thay đổi | Output DTO allowlist và projection |
| Dùng một DTO cho public, self và admin | Khó kiểm soát phạm vi dữ liệu theo actor | DTO theo use case/đối tượng nhận |
| Lấy tenantId/actorId từ JSON | Client có thể giả mạo phạm vi | Xác thực server-side và tra cứu theo tenant |
| Chỉ kiểm tra có đăng nhập | Người dùng vẫn sửa object người khác | Kiểm tra authorization trên đối tượng và hành động |
| Cập nhật mọi trường bằng generic patch | Có thể sửa field lồng nhau và metadata | Chỉ cho phép đường dẫn/trường rõ ràng |
| Bỏ qua concurrency | Ghi đè sửa đổi gần nhất | Version/ETag và conditional update |
| Log toàn bộ request/response | Rò rỉ token, thông tin riêng tư | Log tối thiểu, redact và kiểm soát truy cập |
| Dùng mã hóa để thay thế phân quyền | Dữ liệu giải mã vẫn có thể lộ ở output | Mã hóa và phân quyền là hai lớp bảo vệ khác nhau |

## 14. Quy trình review một boundary dữ liệu

Trước khi phát hành một endpoint mới, dùng checklist sau:

- [ ] Mục tiêu nghiệp vụ, actor, đối tượng nhận kết quả và mức phân quyền được ghi rõ.
- [ ] Input DTO chỉ liệt kê trường client được phép gửi; validation **thực thi lúc chạy**.
- [ ] Không dùng spread, deep merge hoặc gán động trực tiếp dữ liệu client vào ORM/Domain Entity.
- [ ] Subject, tenant và quyền đến từ session/token **đã xác thực**, không đến từ JSON tự khai.
- [ ] Use Case kiểm tra quyền trên **đối tượng và hành động**, không chỉ đăng nhập.
- [ ] Repository giới hạn tenant ở cả đọc lẫn cập nhật.
- [ ] Domain bảo vệ invariant; Application bảo vệ quyền điều phối; adapter bảo vệ mapping/side effect.
- [ ] Persistence query có projection tối thiểu; câu cập nhật dùng allowlist.
- [ ] Output DTO chỉ chứa trường người nhận cần và được phép xem; không serialize raw ORM row.
- [ ] Lỗi HTTP không trả SQL, stack, đường dẫn nội bộ, raw object hoặc secret.
- [ ] Log, audit, queue và analytics không mang payload nhạy cảm ngoài nhu cầu.
- [ ] PATCH phân biệt field vắng mặt, null và giá trị; concurrency/ETag được xét.
- [ ] Có test từ chối role/tenantId/secret và test chính xác danh sách trường output.
- [ ] Có integration test cho BOLA/IDOR, cross-tenant và concurrent update.

## 15. Bài tập thực hành

Một hệ thống hiện có dùng endpoint PATCH /profiles/:id với câu lệnh cập nhật dựa trên request body, rồi trả nguyên đối tượng ORM. Bảng user có các cột displayName, bio, email, role, tenantId, passwordHash, emailVerified, internalNotes và version.

**Yêu cầu:**

1. Xác định các nguy cơ **mass assignment**, **excessive data exposure** và **Broken Object Level Authorization**.
2. Thiết kế input DTO chỉ cho sửa displayName và bio; ghi rõ PATCH vắng mặt và null có ý nghĩa khác nhau thế nào.
3. Viết validation runtime từ chối trường role, tenantId, passwordHash và các trường không có trong hợp đồng.
4. Viết Use Case UpdateOwnProfile lấy actor từ ngữ cảnh xác thực, kiểm tra quyền sở hữu và tenant.
5. Viết persistence adapter chỉ SELECT trường cần thiết, và chỉ UPDATE displayName/bio/version theo optimistic concurrency.
6. Thiết kế output DTO cho hồ sơ công khai và một DTO khác cho người quản trị có quyền hạn; giải thích tại sao không tái sử dụng một DTO “đầy đủ”.
7. Thiết kế test chứng minh client không thể nâng role, sửa tenantId, xác minh email hoặc đọc internalNotes.
8. Liệt kê dữ liệu cần tránh ghi vào access log, tracing, error reporting và queue.
9. Giả sử phải bổ sung quy trình thay email có xác minh: đề xuất một Use Case và DTO riêng, không mở trường email cho thao tác sửa hồ sơ hiện tại.

**Gợi ý tự đánh giá:** Một thiết kế tốt không dựa vào frontend để giấu quyền, không dựa vào type assertion để lọc JSON, không trả raw ORM object và không coi mỗi request đã đăng nhập đều có quyền sửa bất kỳ ID nào. Thay đổi schema lưu trữ không được tự động làm thay đổi những trường API cho phép đọc hoặc ghi.

## 16. Tổng kết

Ở ranh giới dữ liệu của Clean Architecture, **đầu vào là một danh sách trường được cấp quyền**, không phải bản sao tùy ý của client JSON; **đầu ra là một danh sách trường được phép công bố**, không phải bản ghi database. Input DTO, Use Case input/output và output DTO mỗi loại giải quyết một trách nhiệm; mapper giúp dữ liệu đi qua boundary có chủ đích.

Để ngăn rò rỉ thông tin nhạy cảm và ngăn khách hàng sửa trường nội bộ, cần kết hợp **runtime schema validation, allowlist, authentication, object-level authorization, tenant scoping, Domain invariants, explicit persistence updates, output projection, safe logging và security tests**. Dependency Rule giữ Use Case và Domain không phụ thuộc framework hay ORM; còn các kiểm soát ở adapter bảo vệ những điểm mà dữ liệu đi vào và ra khỏi hệ thống.
