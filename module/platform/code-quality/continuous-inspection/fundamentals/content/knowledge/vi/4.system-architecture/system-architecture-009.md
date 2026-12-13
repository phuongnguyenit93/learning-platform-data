# Giới hạn chức năng theo phiên bản hoặc gói sản phẩm

Một sản phẩm phần mềm có thể cung cấp nhiều phiên bản hoặc gói dịch vụ với tập chức năng và hạn mức khác nhau. Ví dụ, gói cơ bản cho phép một số lượng dự án nhất định, gói chuyên nghiệp bổ sung phân tích nâng cao, còn gói doanh nghiệp có chính sách quản trị và tích hợp riêng. Khi thiết kế hệ thống, giới hạn này cần được biểu diễn thành chính sách rõ ràng, được kiểm tra nhất quán ở backend và được kiểm thử trong quy trình phát triển liên tục.

Với hệ thống đánh giá chất lượng mã, một số khả năng có thể thay đổi theo gói: số lượng repository được phân tích, tần suất quét, thời gian lưu lịch sử, rule bảo mật nâng cao, báo cáo tuân thủ, tích hợp quản trị hoặc quyền quản lý quality profile dùng chung. Kiến trúc cần bảo đảm người dùng chỉ sử dụng chức năng mà tổ chức đã được cấp, trong khi nhóm phát triển vẫn có thể triển khai, thử nghiệm và mở rộng sản phẩm an toàn.

## 1. Vì sao sản phẩm cần giới hạn chức năng theo gói hoặc phiên bản?

Giới hạn chức năng là một phần của mô hình sản phẩm và vận hành. Nó giúp tổ chức cung cấp các mức dịch vụ phù hợp với nhu cầu, chi phí hạ tầng, cam kết hỗ trợ và yêu cầu quản trị khác nhau.

Các lý do phổ biến gồm:

- **Khác biệt giá trị sản phẩm:** gói cơ bản đáp ứng nhu cầu cốt lõi; gói cao hơn bổ sung tự động hóa, báo cáo sâu hoặc tích hợp chuyên biệt.
- **Kiểm soát tài nguyên:** số repository, số lần quét, số người dùng, dung lượng lưu báo cáo hoặc thời gian lưu trữ có thể ảnh hưởng trực tiếp đến chi phí.
- **Cam kết dịch vụ:** một số gói có SLA, hỗ trợ ưu tiên, vùng triển khai riêng hoặc chính sách lưu giữ dữ liệu khác nhau.
- **Quản trị và tuân thủ:** khách hàng doanh nghiệp có thể cần SSO, audit log, quản lý tập trung, phân quyền nâng cao hoặc chính sách dữ liệu.
- **Đóng gói theo môi trường triển khai:** bản Community, bản Self-hosted và bản Cloud có thể có khả năng hoặc cách vận hành khác nhau.

Giới hạn cần được thể hiện rõ trong hợp đồng chức năng của sản phẩm. Nếu giao diện quảng bá một tính năng nhưng API không cho biết quyền truy cập hoặc lý do bị từ chối, người dùng sẽ khó hiểu và nhóm hỗ trợ khó xử lý yêu cầu.

Một thiết kế tốt phải trả lời được: tổ chức đang dùng gói nào, gói đó được phép làm gì, hạn mức được tính ra sao, điều gì xảy ra khi vượt giới hạn và hệ thống áp dụng thay đổi gói vào thời điểm nào.

## 2. Phân biệt phiên bản, gói sản phẩm, quyền và feature flag

Các khái niệm này thường xuất hiện cùng nhau nhưng có ý nghĩa khác nhau. Trộn lẫn chúng dễ tạo ra lỗi phân quyền hoặc khiến việc phát hành trở nên khó kiểm soát.

| Khái niệm | Ý nghĩa | Ví dụ | Nơi quyết định |
|---|---|---|---|
| Phiên bản phần mềm (software version) | Bản phát hành kỹ thuật của ứng dụng | 4.2.1, 5.0.0 | Quy trình build và phát hành |
| Edition hoặc product edition | Biến thể sản phẩm được đóng gói hoặc triển khai | Community, Enterprise, Self-hosted | Cấu hình sản phẩm hoặc license |
| Gói dịch vụ (plan/package) | Tập quyền lợi thương mại mà khách hàng đăng ký | Basic, Pro, Business | Hệ thống subscription/entitlement |
| Entitlement | Quyền lợi cụ thể mà một tổ chức hoặc tài khoản được cấp | advanced_security_scan, history_retention_days=90 | Dịch vụ quản lý quyền lợi |
| Permission/role | Quyền của người dùng trong phạm vi tổ chức | Admin được sửa quality profile | Hệ thống xác thực và phân quyền |
| Feature flag | Công tắc bật/tắt hoặc kiểm soát việc phát hành một tính năng | Bật giao diện phân tích mới cho 10% tổ chức | Hệ thống điều khiển phát hành |
| Quota/limit | Hạn mức có thể đo và tiêu thụ | Tối đa 20 repository hoặc 100 lần quét mỗi tháng | Dịch vụ quota/usage |

Ví dụ: gói Pro có thể cấp entitlement advanced_security_scan. Tuy nhiên, chỉ người có role phù hợp mới được thay đổi cấu hình quét. Một feature flag có thể tạm tắt giao diện mới trong lúc triển khai, dù khách hàng vẫn có quyền sử dụng tính năng theo hợp đồng.

Có thể diễn đạt quyết định truy cập bằng ba câu hỏi độc lập:

1. Sản phẩm đã triển khai có hỗ trợ khả năng này không?
2. Tổ chức hiện tại có entitlement hoặc quota phù hợp không?
3. Người dùng hiện tại có permission để thực hiện thao tác đó không?

Feature flag bổ sung câu hỏi vận hành: tính năng có đang được bật cho tổ chức hoặc nhóm người dùng này trong đợt phát hành hay không?

Không nên dùng một cờ giao diện để thay thế cho quyền lợi sản phẩm hoặc quyền truy cập. Ẩn nút trên frontend không ngăn người dùng gọi trực tiếp API.

## 3. Mô hình entitlement cho chức năng và hạn mức

Entitlement là biểu diễn có cấu trúc của quyền lợi mà một tổ chức được cấp. Thay vì rải điều kiện kiểm tra tên gói ở nhiều module, hệ thống nên có một nơi chuyển gói sản phẩm thành tập quyền lợi cụ thể.

### 3.1. Hai nhóm entitlement

**Entitlement dạng capability** xác định một khả năng có được phép sử dụng hay không:

- advanced_security_scan: phân tích bảo mật nâng cao.
- shared_quality_profiles: chia sẻ quality profile trong toàn tổ chức.
- audit_log_export: xuất audit log.
- sso_integration: tích hợp đăng nhập một lần.
- compliance_reports: tạo báo cáo tuân thủ.

**Entitlement dạng limit** xác định số lượng hoặc phạm vi sử dụng:

- max_repositories: số repository được kết nối.
- max_concurrent_scans: số lần quét đồng thời.
- monthly_scan_credits: số lượt quét trong chu kỳ.
- history_retention_days: số ngày lưu lịch sử.
- max_team_members: số thành viên tối đa.

Tách hai nhóm giúp API diễn đạt chính xác hơn. Một khả năng có thể được cấp nhưng vẫn bị giới hạn số lần dùng. Ví dụ tổ chức được phép chạy phân tích nâng cao nhưng chỉ có 50 lượt quét trong tháng.

### 3.2. Ví dụ catalog quyền lợi

| Entitlement | Basic | Pro | Enterprise |
|---|---:|---:|---:|
| max_repositories | 3 | 20 | Theo hợp đồng |
| max_concurrent_scans | 1 | 5 | 20 |
| advanced_security_scan | Không | Có | Có |
| shared_quality_profiles | Không | Có | Có |
| history_retention_days | 14 | 90 | 365 |
| audit_log_export | Không | Không | Có |
| sso_integration | Không | Không | Có |

Bảng trên chỉ là ví dụ minh họa cách mô hình hóa, không phải mức giá hoặc chính sách mặc định. Giá trị thực tế phải đến từ catalog sản phẩm và hợp đồng được tổ chức phê duyệt.

Không nên coi tên gói là nguồn sự thật duy nhất. Khi cần thay đổi một hạn mức hoặc cấp ngoại lệ cho một khách hàng, hệ thống nên lưu entitlement đã được tính toán hoặc ghi đè có kiểm soát, kèm nguồn cấp, thời điểm hiệu lực và lịch sử thay đổi.

### 3.3. Cấu trúc dữ liệu gợi ý

Một mô hình dữ liệu đơn giản có thể gồm:

~~~typescript
type EntitlementValue = boolean | number | string;

type Entitlement = {
  key: string;
  value: EntitlementValue;
  source: "plan" | "contract_override" | "trial";
  effectiveFrom: string;
  effectiveUntil?: string;
};

type OrganizationSubscription = {
  organizationId: string;
  planCode: string;
  status: "trialing" | "active" | "past_due" | "suspended" | "cancelled";
  periodStart: string;
  periodEnd: string;
  entitlements: Entitlement[];
};
~~~

Trong hệ thống thực tế, có thể lưu catalog gói riêng, bản đăng ký riêng và các quyền lợi được tính toán. Cách này tránh sao chép toàn bộ định nghĩa gói vào từng tổ chức, đồng thời cho phép lưu snapshot entitlement tại thời điểm hợp đồng có hiệu lực.

Cần xác định rõ nguồn có thẩm quyền. Nếu hệ thống thanh toán là nơi quản lý đăng ký, dịch vụ entitlement nên nhận sự kiện thay đổi từ đó và cập nhật trạng thái có xác thực. Các module nghiệp vụ chỉ đọc quyền lợi từ dịch vụ hoặc bản dữ liệu đã được đồng bộ, không tự suy luận quyền từ tên gói do client gửi lên.

## 4. Kiến trúc kiểm tra quyền lợi trong hệ thống

Một kiến trúc thường gặp có các thành phần:

- **Catalog service:** định nghĩa gói, capability và hạn mức.
- **Subscription service:** quản lý gói, chu kỳ, trạng thái thanh toán và thời gian hiệu lực.
- **Entitlement service:** tính toán quyền lợi hiệu lực của tổ chức, gồm gói cơ sở và ngoại lệ hợp đồng.
- **Authorization layer:** kết hợp entitlement với danh tính và role để quyết định một hành động cụ thể.
- **Quota/usage service:** ghi nhận mức sử dụng, cấp phát quota và ngăn vượt hạn mức.
- **Product API:** thực thi nghiệp vụ sau khi kiểm tra quyền.
- **Frontend:** hiển thị tính năng khả dụng, trạng thái bị giới hạn và đường dẫn nâng gói.

### 4.1. Luồng quyết định

~~~mermaid
flowchart TD
    A[Người dùng gọi chức năng] --> B[API xác thực danh tính]
    B --> C[Đọc tổ chức và role]
    C --> D[Đọc entitlement hiệu lực]
    D --> E{Có capability?}
    E -- Không --> F[Trả lỗi feature unavailable]
    E -- Có --> G{Role được phép?}
    G -- Không --> H[Trả lỗi forbidden]
    G -- Có --> I{Còn quota?}
    I -- Không --> J[Trả lỗi quota exceeded]
    I -- Có --> K[Thực hiện nghiệp vụ]
    K --> L[Ghi nhận usage và audit]
~~~

Các bước có thể được đóng gói trong middleware hoặc policy service, nhưng quyết định cuối cùng phải được thực thi ở phía server. Frontend có thể gọi API capability để biết nên hiển thị gì, nhưng API nghiệp vụ vẫn phải kiểm tra quyền độc lập.

### 4.2. API kiểm tra quyền lợi

Một endpoint đọc quyền lợi có thể trả về dữ liệu đã được chuẩn hóa:

~~~json
{
  "organizationId": "org_123",
  "plan": "pro",
  "capabilities": {
    "advanced_security_scan": true,
    "shared_quality_profiles": true,
    "audit_log_export": false
  },
  "limits": {
    "max_repositories": 20,
    "max_concurrent_scans": 5,
    "history_retention_days": 90
  }
}
~~~

Frontend dùng dữ liệu này để trình bày trạng thái. Không nên để client gửi một trường như plan=enterprise trong request rồi tin giá trị đó. Server phải lấy tổ chức từ phiên xác thực, sau đó truy xuất entitlement có thẩm quyền.

API có thể cung cấp các mã lỗi ổn định như:

- FEATURE_NOT_ENTITLED: tổ chức chưa được cấp capability.
- QUOTA_EXCEEDED: đã sử dụng hết hạn mức.
- PLAN_INACTIVE: đăng ký không còn ở trạng thái cho phép.
- FORBIDDEN: người dùng không có permission.
- FEATURE_TEMPORARILY_DISABLED: feature flag đang tạm tắt.

Mã lỗi nên tách bạch để giao diện có thể hướng dẫn đúng. Ví dụ, FEATURE_NOT_ENTITLED có thể hiển thị thông tin về gói phù hợp; FORBIDDEN nên hướng người dùng đến quản trị viên của tổ chức.

### 4.3. Kiểm tra capability ở backend

Ví dụ dưới đây minh họa một policy guard:

~~~typescript
type FeatureContext = {
  organizationId: string;
  userId: string;
  roles: string[];
};

type EntitlementReader = {
  hasCapability(
    organizationId: string,
    capability: string
  ): Promise<boolean>;
};

async function requireCapability(
  context: FeatureContext,
  entitlementReader: EntitlementReader,
  capability: string
): Promise<void> {
  const allowed = await entitlementReader.hasCapability(
    context.organizationId,
    capability
  );

  if (!allowed) {
    throw new Error("FEATURE_NOT_ENTITLED");
  }
}
~~~

Đây chỉ là ví dụ về kiểm tra capability. Một endpoint thật còn cần xác thực người dùng, kiểm tra membership, permission theo role, trạng thái tài khoản và quota. Các bước này nên được tổ chức thành policy rõ ràng để không có endpoint nào vô tình bỏ qua.

## 5. Áp dụng giới hạn vào sản phẩm kiểm tra chất lượng mã liên tục

Với nền tảng continuous inspection, giới hạn gói có thể tác động đến nhiều điểm trong luồng làm việc:

| Khả năng | Ví dụ entitlement hoặc limit | Điểm thực thi |
|---|---|---|
| Kết nối repository | max_repositories | API tạo kết nối và đồng bộ repository |
| Phân tích bảo mật nâng cao | advanced_security_scan | Scheduler và API khởi chạy scan |
| Quét đồng thời | max_concurrent_scans | Queue hoặc worker dispatcher |
| Quality profile dùng chung | shared_quality_profiles | API tạo, sửa và chia sẻ profile |
| Lịch sử kết quả | history_retention_days | Job lưu trữ và truy vấn báo cáo |
| Báo cáo tuân thủ | compliance_reports | API tạo và xuất báo cáo |
| Audit log | audit_log_export | API truy vấn và xuất log |
| Tích hợp SSO | sso_integration | Luồng cấu hình và đăng nhập |

Giới hạn phải được áp dụng ở đúng điểm tạo ra tác động. Ví dụ, kiểm tra max_concurrent_scans chỉ ở giao diện không đủ vì nhiều request đồng thời có thể cùng vượt qua kiểm tra. Worker dispatcher hoặc một cơ chế cấp phát quota nguyên tử phải bảo đảm số tác vụ được nhận không vượt giới hạn.

### 5.1. Giới hạn số repository

Khi tổ chức thêm repository, backend cần xác định số kết nối đang hoạt động và entitlement max_repositories. Kiểm tra phải an toàn khi có hai request tạo repository cùng lúc. Nếu chỉ đọc số lượng rồi ghi mà không có transaction hoặc cơ chế khóa phù hợp, cả hai request có thể cùng thấy còn chỗ và tạo vượt hạn mức.

Một thiết kế đáng tin cậy có thể dùng transaction với khóa theo organization, unique constraint phù hợp hoặc quota reservation. Nếu thao tác đồng bộ repository kéo dài, hệ thống cần phân biệt trạng thái pending, active và failed để tính quota nhất quán.

### 5.2. Giới hạn lượt quét và concurrency

Lượt quét có thể được tính theo lần khởi tạo, lần hoàn thành hoặc lượng tài nguyên sử dụng. Chính sách cần định nghĩa rõ cách tính để tránh tranh chấp với khách hàng.

- **Quota theo kỳ:** số lượt quét được cấp lại theo chu kỳ đăng ký.
- **Concurrency limit:** số tác vụ được chạy cùng lúc.
- **Rate limit:** số request được phép trong một khoảng thời gian.
- **Usage-based billing:** tính phí hoặc ghi nhận theo tài nguyên thực dùng.

Các khái niệm này không thể thay thế cho nhau. Một tổ chức có thể còn nhiều scan credits nhưng vẫn phải chờ vì đã đạt giới hạn scan đồng thời.

Khi cấp quota cho worker, nên có reservation và cơ chế hoàn trả nếu tác vụ không được thực hiện. Hệ thống cần xử lý retry và sự kiện trùng lặp theo hướng idempotent để không trừ quota hai lần.

### 5.3. Giới hạn rule hoặc báo cáo nâng cao

Nếu gói cao hơn mở khóa một bộ rule bảo mật hoặc báo cáo tuân thủ, entitlement phải được kiểm tra khi cấu hình và khi thực thi phân tích. Nếu chỉ ẩn lựa chọn rule trong giao diện, người dùng có thể gọi API trực tiếp hoặc gửi cấu hình cũ đã lưu.

Kết quả phân tích đã tạo cũng cần có chính sách truy cập rõ. Khi tổ chức hạ gói, hệ thống cần xác định họ có được xem kết quả lịch sử, xuất báo cáo cũ hoặc tiếp tục sử dụng dữ liệu đã tạo trước đó hay không. Quyền dùng tính năng mới và quyền truy cập tài sản đã tạo là hai quyết định riêng.

## 6. Thiết kế quota và xử lý tình huống vượt giới hạn

Hạn mức nên có đơn vị, chu kỳ và quy tắc tính rõ ràng. Tránh dùng một con số chung mà không nói nó áp dụng theo người dùng, tổ chức, dự án hay khoảng thời gian.

| Loại giới hạn | Đơn vị ví dụ | Câu hỏi chính sách cần trả lời |
|---|---|---|
| Số lượng tài nguyên | Repository, project, member | Tài nguyên đã xóa hoặc ngừng hoạt động có được tính không? |
| Tần suất | Request/phút, scan/ngày | Khoảng thời gian tính là cửa sổ trượt hay cửa sổ cố định? |
| Dung lượng | GB lưu trữ, MB artifact | Có tính bản sao lưu và dữ liệu đã hết hạn không? |
| Đồng thời | Scan đang chạy, job đang xử lý | Khi đạt ngưỡng, tác vụ mới bị từ chối hay đưa vào hàng đợi? |
| Thời gian lưu giữ | Số ngày | Dữ liệu nào bị xóa, lưu trữ lạnh hoặc chỉ ẩn khỏi giao diện? |
| Mức tiêu thụ | Credits, compute minutes | Retry, tác vụ lỗi và tác vụ bị hủy được tính thế nào? |

### 6.1. Hành vi khi đạt giới hạn

Có một số lựa chọn phổ biến:

- **Từ chối thao tác mới:** phù hợp khi không thể vượt giới hạn mà vẫn giữ cam kết tài nguyên.
- **Đưa vào hàng đợi:** phù hợp với tác vụ nền, nếu sản phẩm công bố rõ thời gian chờ và thứ tự xử lý.
- **Cho phép vượt có kiểm soát:** chỉ áp dụng khi hợp đồng cho phép overage hoặc có cơ chế thanh toán tương ứng.
- **Chuyển sang chế độ chỉ đọc:** phù hợp khi tổ chức hết quyền tạo mới nhưng vẫn cần xem tài sản và kết quả đã có.
- **Cảnh báo trước ngưỡng:** thông báo khi mức sử dụng gần hết để quản trị viên chủ động điều chỉnh.

Không nên tự động xóa dữ liệu hoặc ngắt dịch vụ chỉ vì tổ chức vượt một hạn mức mà chính sách chưa quy định. Hành vi phải dự đoán được, được ghi nhận và có hướng dẫn khắc phục.

### 6.2. API quota có tính nguyên tử

Ví dụ sau minh họa một thao tác reserve quota ở phía server. Trong triển khai thật, thao tác tăng bộ đếm và kiểm tra giới hạn cần nằm trong cùng transaction hoặc một lệnh nguyên tử tại kho dữ liệu phù hợp.

~~~typescript
type QuotaResult =
  | { allowed: true; reservationId: string }
  | { allowed: false; code: "QUOTA_EXCEEDED" };

interface QuotaService {
  reserve(
    organizationId: string,
    quotaKey: string,
    amount: number
  ): Promise<QuotaResult>;
}

async function startScan(
  organizationId: string,
  quotaService: QuotaService
) {
  const result = await quotaService.reserve(
    organizationId,
    "monthly_scan_credits",
    1
  );

  if (!result.allowed) {
    throw new Error(result.code);
  }

  // Tạo scan với reservationId để hỗ trợ đối soát và hoàn trả.
  return createScan({
    organizationId,
    reservationId: result.reservationId
  });
}
~~~

Nếu tạo scan thất bại sau khi reserve, hệ thống cần giải phóng reservation hoặc đối soát để tránh mất quota không hợp lý. Nếu tác vụ được retry, request cần có idempotency key để một yêu cầu logic không tạo nhiều lượt tính phí.

## 7. Nâng gói, hạ gói và thay đổi quyền lợi

Thay đổi gói là một sự kiện nghiệp vụ có ảnh hưởng đến quyền sử dụng và dữ liệu. Hệ thống cần quy định thời điểm hiệu lực và cách xử lý tài nguyên vượt hạn mức.

### 7.1. Khi nâng gói

Khi tổ chức nâng gói, quyền lợi mới có thể có hiệu lực ngay hoặc từ đầu chu kỳ tiếp theo tùy hợp đồng. Quy trình thường gồm:

1. Xác nhận giao dịch hoặc thay đổi hợp đồng đã được hệ thống có thẩm quyền ghi nhận.
2. Tính lại entitlement hiệu lực.
3. Phát sự kiện thay đổi gói và cập nhật cache.
4. Cho phép các capability mới khi entitlement có hiệu lực.
5. Ghi audit event và thông báo trạng thái cho quản trị viên.

Không nên cấp quyền chỉ vì frontend đã nhận được thông báo thanh toán thành công. Backend phải xác minh sự kiện và trạng thái đăng ký theo nguồn dữ liệu có thẩm quyền.

### 7.2. Khi hạ gói hoặc hết hạn dùng thử

Hạ gói có thể khiến số repository, lượt quét hoặc thời gian lưu lịch sử vượt giới hạn mới. Sản phẩm cần có chính sách rõ ràng, chẳng hạn:

- Không cho tạo thêm tài nguyên cho đến khi số lượng nằm trong giới hạn.
- Cho quản trị viên chọn tài nguyên tiếp tục hoạt động.
- Chuyển một số tính năng sang chỉ đọc.
- Dừng tác vụ mới nhưng cho tác vụ đang chạy hoàn thành trong một khoảng thời gian.
- Giữ dữ liệu lịch sử trong thời gian chuyển tiếp trước khi áp dụng chính sách lưu trữ mới.

Không nên tự chọn tài nguyên để xóa nếu hợp đồng không cho phép. Nếu dữ liệu sắp bị xóa theo chính sách lưu giữ, cần thông báo và ghi lại thời điểm, phạm vi cùng căn cứ thực hiện.

### 7.3. Trạng thái subscription và hành vi sản phẩm

| Trạng thái | Hành vi cần xác định |
|---|---|
| Trialing | Capability và hạn mức dùng thử, ngày kết thúc, dữ liệu sau khi trial hết hạn |
| Active | Quyền lợi theo gói và ngoại lệ hợp đồng đang có hiệu lực |
| Past due | Thời gian ân hạn, thao tác nào bị hạn chế, cách khôi phục |
| Suspended | Khả năng truy cập, xuất dữ liệu và xử lý tác vụ đang chạy |
| Cancelled | Thời điểm kết thúc quyền, chính sách giữ dữ liệu và khôi phục |
| Expired | Hành vi sau khi hết hiệu lực và điều kiện đăng ký lại |

Tên trạng thái có thể khác nhau giữa các hệ thống thanh toán. Điều quan trọng là ánh xạ trạng thái bên ngoài thành một chính sách entitlement nhất quán, được kiểm thử và có khả năng kiểm toán.

## 8. Cache, đồng bộ và tính nhất quán của quyền lợi

Đọc entitlement từ một dịch vụ từ xa trong mọi request có thể tăng độ trễ và tạo điểm phụ thuộc. Cache giúp giảm tải, nhưng quyền lợi thay đổi phải được phản ánh đúng lúc.

Các lựa chọn thường gặp:

- Cache theo organizationId và phiên bản entitlement.
- Dùng TTL ngắn cho dữ liệu cần cập nhật nhanh.
- Phát sự kiện EntitlementsChanged để xóa hoặc làm mới cache.
- Gắn version hoặc revision vào snapshot để phát hiện dữ liệu cũ.
- Có cơ chế fallback rõ ràng khi entitlement service không truy cập được.

Cần quyết định chính sách khi dịch vụ entitlement gặp sự cố. Với thao tác nhạy cảm như xuất dữ liệu bảo mật hoặc thay đổi quyền quản trị, có thể cần từ chối khi không xác minh được quyền. Với thao tác đọc ít rủi ro, sản phẩm có thể dùng snapshot còn hiệu lực trong giới hạn được quy định. Không nên áp dụng một chính sách fail-open hoặc fail-closed cho mọi chức năng mà không phân loại rủi ro.

Sự kiện thay đổi gói cần có mã sự kiện duy nhất và xử lý idempotent. Nếu webhook được gửi lại, hệ thống không được nhân đôi quyền, nhân đôi quota hoặc kéo dài thời hạn ngoài ý muốn.

## 9. Bảo mật và khả năng kiểm toán

Giới hạn theo gói là một phần của kiểm soát truy cập. Các lỗi phổ biến có thể dẫn đến việc khách hàng sử dụng tính năng không được cấp hoặc truy cập dữ liệu của tổ chức khác.

Các nguyên tắc cần áp dụng:

- **Thực thi ở backend:** mọi API và worker thực hiện tính năng cần kiểm tra entitlement ở phía server.
- **Ràng buộc tenant:** entitlement phải được tra cứu theo organization đã xác thực, không theo organization tùy ý từ request.
- **Tách entitlement khỏi role:** gói quyết định tổ chức được mua khả năng nào; role quyết định người dùng nào được thực hiện hành động.
- **Bảo vệ API nội bộ:** worker, webhook và tác vụ định kỳ cũng cần kiểm tra trạng thái quyền phù hợp.
- **Ghi audit:** lưu thay đổi gói, entitlement override, người thực hiện, nguồn sự kiện và thời gian hiệu lực.
- **Giảm lộ thông tin:** phản hồi lỗi không để lộ dữ liệu subscription hoặc thông tin hợp đồng của tổ chức khác.

Một kiểm tra quyền có thể đúng ở API khởi tạo nhưng bị bỏ qua ở worker chạy tác vụ nền. Vì vậy, cần xác định quyền được kiểm tra tại thời điểm yêu cầu, thời điểm thực thi hay cả hai. Với tác vụ chạy lâu, chính sách cần nói rõ nếu entitlement bị thu hồi giữa chừng thì tác vụ được tiếp tục, tạm dừng hay hủy.

## 10. Kiểm thử ma trận gói trong CI

Khi sản phẩm có nhiều gói, số đường đi cần kiểm thử tăng nhanh. Một thay đổi có thể hoạt động ở Pro nhưng vô tình mở tính năng ở Basic, hoặc làm gói Enterprise mất một khả năng đã cam kết.

Nên xây dựng ma trận kiểm thử theo:

- Gói hoặc edition.
- Capability được bật/tắt.
- Hạn mức dưới ngưỡng, đúng ngưỡng và vượt ngưỡng.
- Role của người dùng.
- Trạng thái subscription.
- Feature flag và trạng thái rollout.
- Tenant hoặc tổ chức sở hữu tài nguyên.

### 10.1. Ma trận ví dụ

| Trường hợp | Gói | Role | Trạng thái | Kết quả mong đợi |
|---|---|---|---|---|
| Chạy quét cơ bản | Basic | Member | Active | Cho phép nếu còn quota |
| Chạy phân tích bảo mật nâng cao | Basic | Admin | Active | Từ chối vì thiếu entitlement |
| Chạy phân tích bảo mật nâng cao | Pro | Member | Active | Cho phép nếu role và quota đạt |
| Chỉnh sửa quality profile dùng chung | Pro | Member | Active | Từ chối nếu thiếu permission |
| Xuất audit log | Enterprise | Admin | Active | Cho phép |
| Tạo repository khi đã đạt hạn mức | Basic | Admin | Active | Từ chối với QUOTA_EXCEEDED |
| Chạy chức năng khi đăng ký hết hiệu lực | Pro | Admin | Expired | Theo chính sách hết hạn đã công bố |
| Truy cập dữ liệu tenant khác | Enterprise | Admin | Active | Từ chối do ràng buộc tenant |

Bảng kiểm thử cần được chuyển thành test tự động cho policy và API quan trọng. Không nhất thiết chạy toàn bộ tổ hợp trong mọi commit. Có thể chia thành:

- Unit test cho phép tính entitlement và policy.
- Integration test cho API, quota và transaction.
- Contract test giữa subscription service và entitlement service.
- E2E test cho các luồng nâng/hạ gói quan trọng.
- Regression test cho các lỗi phân quyền hoặc vượt quota đã từng xảy ra.

### 10.2. Kiểm tra quality gate cho mã liên quan đến entitlement

Trong PR thay đổi logic gói sản phẩm, quality gate có thể yêu cầu:

1. Test cho cả trường hợp có và không có entitlement.
2. Test role độc lập với gói.
3. Test vượt quota và request đồng thời.
4. Test tenant isolation.
5. Test subscription hết hạn hoặc bị tạm ngưng.
6. Test webhook trùng lặp và cache invalidation.
7. Không có đường gọi API hoặc worker quan trọng bỏ qua policy.

Coverage nên được đọc cùng với chất lượng assertion. Một nhánh kiểm tra quyền bị từ chối được thực thi chưa đủ; test cần xác minh đúng mã lỗi, không phát sinh tác dụng phụ và dữ liệu không bị thay đổi khi quyền bị từ chối.

### 10.3. Theo dõi sau phát hành

Sau triển khai, nhóm có thể theo dõi:

- Số lần từ chối do thiếu entitlement.
- Số lần vượt quota và tỷ lệ request bị đưa vào hàng đợi.
- Độ trễ đọc entitlement và tỷ lệ cache hit.
- Số sự kiện subscription bị retry hoặc xử lý lỗi.
- Số ngoại lệ quyền lợi đang còn hiệu lực.
- Các lỗi truy cập chéo tenant hoặc worker chạy khi quyền không còn hiệu lực.

Các metric này giúp nhận ra chính sách quá chặt, đồng bộ chậm hoặc lỗ hổng thực thi. Không ghi giá trị secret, token hoặc dữ liệu hợp đồng nhạy cảm vào metric label hay log công khai.

## 11. Những sai lầm thường gặp khi giới hạn tính năng

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ ẩn nút trên frontend | API vẫn có thể bị gọi trực tiếp | Kiểm tra entitlement và permission tại backend |
| Dùng tên gói rải rác trong mã | Khó đổi gói, dễ có logic không nhất quán | Dùng entitlement key và policy tập trung |
| Trộn entitlement với role | Gói và quyền người dùng khó quản lý độc lập | Đánh giá capability của tổ chức và permission của người dùng riêng |
| Kiểm tra quota bằng thao tác đọc rồi ghi rời rạc | Request đồng thời có thể vượt hạn mức | Dùng transaction, atomic counter hoặc reservation |
| Dùng feature flag làm quyền sản phẩm | Tắt/bật rollout có thể vô tình cấp hoặc thu hồi quyền | Tách feature flag, entitlement và authorization |
| Không xử lý cache khi đổi gói | Khách hàng tiếp tục dùng quyền cũ hoặc bị chặn nhầm | Invalidate theo sự kiện, version và TTL |
| Không định nghĩa chính sách hạ gói | Dữ liệu hoặc tài nguyên vượt hạn mức không có cách xử lý nhất quán | Quy định thời gian chuyển tiếp, read-only, giữ và xóa dữ liệu |
| Chỉ kiểm thử một gói | Lỗi có thể làm rò rỉ tính năng giữa các gói | Dùng ma trận gói, role, trạng thái và quota |
| Không ghi audit thay đổi quyền | Khó giải thích ai cấp quyền và khi nào | Ghi nguồn, actor, revision và thời điểm hiệu lực |

## 12. Checklist thiết kế giới hạn chức năng theo gói

- [ ] Đã phân biệt software version, edition, plan, entitlement, permission và feature flag.
- [ ] Mỗi capability và quota có mã định danh, ý nghĩa, đơn vị và chính sách rõ ràng.
- [ ] Có nguồn dữ liệu có thẩm quyền cho catalog và subscription.
- [ ] Entitlement được tính theo tổ chức và thời gian hiệu lực.
- [ ] Backend kiểm tra quyền trước khi thực hiện hành động.
- [ ] Frontend chỉ dùng quyền lợi để trình bày trải nghiệm, không làm ranh giới bảo mật.
- [ ] Role và entitlement được đánh giá độc lập.
- [ ] Quota được cấp phát an toàn khi có request đồng thời và retry.
- [ ] Có chính sách rõ khi nâng gói, hạ gói, hết hạn hoặc thanh toán trễ.
- [ ] Cache có version, TTL và cơ chế đồng bộ khi quyền lợi thay đổi.
- [ ] Webhook và sự kiện subscription được xử lý idempotent.
- [ ] Có audit log cho thay đổi gói và entitlement override.
- [ ] CI kiểm thử ma trận gói, role, trạng thái, quota và tenant.
- [ ] Quality gate kiểm tra các đường API và worker quan trọng.
- [ ] Có metric theo dõi từ chối quyền, vượt quota, cache và đồng bộ.
- [ ] Chính sách dữ liệu lịch sử và tài nguyên khi hạ gói được công bố rõ.

Giới hạn chức năng theo phiên bản hoặc gói sản phẩm là một quyết định kiến trúc liên quan đến quyền truy cập, tài nguyên và cam kết dịch vụ. Khi mô hình entitlement được tập trung, backend thực thi nhất quán, quota được quản lý an toàn và các trạng thái thay đổi gói được xử lý rõ ràng, sản phẩm có thể mở rộng nhiều gói mà vẫn giữ được tính bảo mật và khả năng vận hành. Ma trận kiểm thử trong CI cùng các chỉ số vận hành giúp phát hiện sớm lỗi cấp quyền, vượt hạn mức và khác biệt hành vi giữa các gói.

