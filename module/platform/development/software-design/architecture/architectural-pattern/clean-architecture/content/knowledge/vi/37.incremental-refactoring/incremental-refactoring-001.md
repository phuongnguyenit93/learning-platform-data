# Khảo sát luồng thay đổi, đồ thị phụ thuộc và các điểm đau trong mã hiện có

## 1. Vì sao phải khảo sát trước khi tái cấu trúc?

Tái cấu trúc từng bước bắt đầu bằng việc hiểu hệ thống đang hoạt động như thế nào. Nếu chỉ nhìn một file dài rồi quyết định tách class, ta có thể bỏ sót caller khác, side effect, quy tắc nghiệp vụ ẩn hoặc dependency được chia sẻ ở nhiều nơi.

Hãy chọn một thay đổi thực tế, chẳng hạn “xuất bản khóa học”. Cần lần theo:

- Người dùng hoặc hệ thống nào khởi phát hành động?
- Request đi qua controller, application service và domain object nào?
- Dữ liệu được đọc/ghi qua repository hoặc API nào?
- Có phát event, gửi email, cập nhật search index hoặc ghi audit không?
- Những module nào import hoặc gọi thành phần đang định sửa?
- Thay đổi tương tự đã thường xuyên xuất hiện ở những file nào?

Khảo sát không nhằm vẽ một sơ đồ hoàn hảo cho toàn bộ hệ thống. Mục tiêu là tạo đủ bằng chứng để chọn một lát cắt nhỏ, hiểu phạm vi ảnh hưởng và bảo vệ hành vi trước khi sửa code.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Chọn một luồng nghiệp vụ cụ thể để khảo sát.
2. Dùng lịch sử Git và tìm kiếm mã để nhận diện vùng thay đổi thường xuyên.
3. Phân biệt luồng chạy runtime với đồ thị phụ thuộc mã nguồn.
4. Nhận diện coupling, dependency cycle, shotgun surgery và side effect ẩn.
5. Đánh giá điểm đau dựa trên bằng chứng thay vì cảm giác.
6. Thiết lập characterization tests và baseline trước khi refactor.

## 2. Bắt đầu từ một thay đổi có thật

Không bắt đầu bằng câu hỏi “module nào xấu nhất?”. Hãy chọn một yêu cầu người dùng hoặc một lỗi đã xảy ra gần đây:

> Khi quản trị viên xuất bản khóa học, hệ thống phải kiểm tra trạng thái, lưu thay đổi, ghi audit và phát sự kiện để cập nhật catalog.

Viết lại hành vi quan sát được:

| Bước | Hành vi cần tìm hiểu | Câu hỏi khảo sát |
| --- | --- | --- |
| 1 | Nhận lệnh xuất bản | HTTP controller, CLI hay message handler? |
| 2 | Xác định khóa học | ID, tenant và quyền được lấy từ đâu? |
| 3 | Kiểm tra điều kiện | Quy tắc nằm ở entity, service hay controller? |
| 4 | Lưu trạng thái | Repository nào ghi dữ liệu? Có transaction không? |
| 5 | Ghi nhận hành động | Audit có cùng transaction với thay đổi không? |
| 6 | Thông báo hệ thống khác | Event được phát khi nào, retry ra sao? |

Đây là bản đồ luồng nghiệp vụ. Nó giúp giới hạn phạm vi khảo sát theo một kết quả cụ thể thay vì đọc toàn bộ codebase không có mục tiêu.

## 3. Dùng lịch sử thay đổi để tìm vùng có rủi ro

Git history cho biết code đã thay đổi ở đâu và những file nào thường thay đổi cùng nhau. Một số lệnh hữu ích:

~~~bash
# Xem file thường xuất hiện trong các commit gần đây của vùng course.
git log --since="90 days ago" --name-only --pretty=format: -- src/course

# Xem lịch sử thay đổi của một file.
git log --follow --stat -- src/course/course-service.ts

# Xem ai và commit nào thay đổi một đoạn code.
git blame -L 20,90 -- src/course/course-service.ts

# Tìm các điểm có thể đang thay đổi trạng thái khóa học.
rg -n "publish|published|status" src
~~~

Diễn giải kết quả:

- **Change frequency:** một file thay đổi thường xuyên có thể là vùng nghiệp vụ đang tiến hóa nhanh.
- **Co-change:** nhiều file thường cùng đổi trong một commit có thể thuộc cùng một capability hoặc đang bị coupling.
- **Hotspot:** file vừa có churn cao vừa phức tạp thường đáng khảo sát kỹ.
- **Ownership:** nhiều nhóm cùng sửa một vùng có thể cho thấy boundary chưa rõ hoặc trách nhiệm chồng lấn.

Không kết luận rằng file có nhiều commit chắc chắn thiết kế kém. File đó có thể là nơi tập trung hợp lý của một capability đang phát triển. Cần đối chiếu lịch sử với lý do commit, yêu cầu sản phẩm, bug và cấu trúc phụ thuộc.

## 4. Lần theo luồng chạy runtime

Runtime flow cho biết một thao tác thực sự gọi qua những thành phần nào. Dùng breakpoint, debugger, structured logs hoặc distributed trace để xác nhận; tên method và import graph chưa đủ để biết nhánh code nào chạy trong production.

Ví dụ luồng xuất bản khóa học:

~~~mermaid
sequenceDiagram
  actor Admin
  participant HTTP as CourseController
  participant Svc as CourseService
  participant DB as CourseRepository
  participant Audit as AuditWriter
  participant Bus as EventPublisher
  Admin->>HTTP: POST /courses/CLEAN-101/publish
  HTTP->>Svc: publish(courseId, actor)
  Svc->>DB: findById(courseId)
  DB-->>Svc: Course
  Svc->>Svc: kiểm tra status
  Svc->>DB: save(status = published)
  Svc->>Audit: append audit record
  Svc->>Bus: publish CoursePublished
  Svc-->>HTTP: result
  HTTP-->>Admin: HTTP response
~~~

Khi khảo sát, ghi rõ:

- Nhánh lỗi: không tìm thấy, không đủ quyền, trạng thái không hợp lệ.
- Side effect: email, audit, cache invalidation, event, file hoặc search index.
- Thứ tự và tính nguyên tử: bước nào nằm trong transaction, bước nào chạy sau commit?
- Retry và timeout: request có thể thực hiện lại sau khi client timeout không?
- Nguồn dữ liệu: actor, tenant, thời gian và trạng thái lấy từ đâu?

Đặc biệt, phân biệt “đã gọi method” với “side effect đã hoàn tất”. Một lệnh publish event có thể chỉ ghi vào queue; consumer cập nhật catalog sau đó. Đây là khác biệt quan trọng khi thiết kế characterization test và rollback.

## 5. Vẽ đồ thị phụ thuộc mã nguồn

Runtime flow và dependency graph trả lời hai câu hỏi khác nhau:

- Runtime flow: request hoặc job gọi những thành phần nào khi chạy?
- Dependency graph: file/module nào import, tham chiếu hoặc phụ thuộc compile-time vào module nào?

Ví dụ:

~~~mermaid
flowchart TB
  Controller["CourseController"] --> Service["CourseService"]
  Service --> Entity["Course"]
  Service --> RepoPort["CourseRepository interface"]
  Sql["SqlCourseRepository"] --> RepoPort
  Service --> AuditPort["AuditWriter interface"]
  AuditAdapter["SqlAuditWriter"] --> AuditPort
  Root["Composition root"] --> Controller
  Root --> Service
  Root --> Sql
  Root --> AuditAdapter
~~~

Đồ thị mong muốn cho Clean Architecture cho thấy application phụ thuộc vào port, còn SQL adapter triển khai port. Nếu CourseService import trực tiếp SqlCourseRepository, source dependency đã hướng ra ngoài.

Các cách khảo sát:

- IDE “Find Usages” để tìm caller và implementation.
- Tìm import bằng ripgrep hoặc công cụ phân tích AST.
- Dùng dependency-cruiser, Madge hoặc công cụ tương đương để tạo dependency graph.
- Bật rule phát hiện circular dependency và import sai layer.
- Kiểm tra dynamic import, service locator và dependency injection configuration nếu static graph không thể hiện đầy đủ.

Ví dụ với dependency-cruiser đã được cài trong dự án:

~~~bash
# Xuất đồ thị để xem bằng Graphviz hoặc công cụ đọc DOT.
npx depcruise --output-type dot src > dependency-graph.dot

# Kiểm tra các rule kiến trúc đã cấu hình.
npx depcruise --validate .dependency-cruiser.cjs src
~~~

Không nhầm fan-in/fan-out với chất lượng. Module có fan-in cao có thể là abstraction ổn định được dùng rộng rãi; module có fan-out cao có thể là orchestrator hợp lý. Điều đáng chú ý là module phải biết quá nhiều chi tiết không thuộc trách nhiệm của nó hoặc có quá nhiều caller khó thay đổi cùng lúc.

## 6. Nhận diện điểm đau bằng bằng chứng

Không đánh giá một module chỉ bằng số dòng code. Hãy kết hợp các dấu hiệu:

| Điểm đau | Bằng chứng có thể thu thập | Rủi ro |
| --- | --- | --- |
| Shotgun surgery | Một yêu cầu nhỏ thường sửa nhiều file ở các layer không liên quan | Chi phí thay đổi và bỏ sót logic |
| Divergent logic | Cùng một quy tắc xuất hiện ở nhiều controller/service | Hành vi không nhất quán |
| Dependency cycle | Module A import B và B import A | Khó tách, test và thay thế |
| Fat controller/service | Nhiều điều kiện nghiệp vụ, SQL, HTTP và side effect trong cùng class | Trách nhiệm trộn lẫn |
| Hidden side effect | Method tưởng chỉ đọc nhưng ghi cache, phát event hoặc thay đổi dữ liệu | Test và rollback khó dự đoán |
| High coupling | Thay đổi một module buộc nhiều consumer sửa theo | Phạm vi ảnh hưởng lớn |
| Low testability | Test cần dựng framework/database cho một quy tắc thuần | Feedback chậm, lỗi dễ lọt |
| Unclear ownership | Nhiều team sửa cùng logic, không rõ ai quyết định contract | Xung đột và thay đổi thiếu đồng bộ |

### 6.1. Phân biệt hotspot với điểm đau thật

Ví dụ file CourseService thay đổi 25 lần trong 90 ngày:

- Nếu 20 lần là thêm các use case liên quan khóa học và service điều phối rõ ràng, tần suất cao có thể phản ánh ownership hợp lý.
- Nếu 20 lần đều phải sửa cùng một điều kiện xuất bản ở nhiều đường gọi, quy tắc có thể đang bị phân tán.
- Nếu mỗi thay đổi còn phải sửa controller, ORM model, event handler và test snapshot không liên quan, cần khảo sát coupling và boundary.

Số lần thay đổi chỉ là tín hiệu để đặt câu hỏi. Hãy đọc commit và liên kết với yêu cầu/incident để xác nhận nguyên nhân.

## 7. Lập bản đồ điểm đau cho ví dụ xuất bản khóa học

Sau khi khảo sát một luồng, ghi nhận kết quả ở dạng ngắn:

| Quan sát | Bằng chứng giả định | Hệ quả | Hướng khảo sát tiếp |
| --- | --- | --- | --- |
| Controller tự kiểm tra status | Có hai endpoint chứa cùng điều kiện | Quy tắc có thể lệch nhau | Xác định invariant thuộc Course |
| Service import ORM model | Use case và query builder nằm chung file | Khó test nghiệp vụ độc lập | Xem xét repository port |
| Save và audit tách transaction | Có đường lỗi ghi audit sau khi update đã commit | Lịch sử có thể thiếu | Kiểm tra outbox/transaction boundary |
| Nhiều consumer import CourseService | Fan-in cao, thay đổi service ảnh hưởng nhiều module | Refactor có blast radius lớn | Tìm public contract cần giữ |
| Không có test trạng thái closed | Không có bằng chứng cho nhánh từ chối | Refactor dễ thay đổi hành vi | Viết characterization test |

Các phát hiện trên chỉ là ví dụ. Với hệ thống thật, mỗi dòng cần gắn đường dẫn file, commit, trace hoặc test cụ thể. Không ghi nhận “code xấu” mà không có bằng chứng và hệ quả.

## 8. Thiết lập baseline và characterization tests

Trước khi chuyển logic, ghi lại hành vi hiện tại ở ranh giới có thể quan sát. Characterization test trả lời: “Hệ thống hiện làm gì với input này?” Nó có thể ghi nhận cả hành vi chưa lý tưởng, miễn đó là hành vi đang được consumer sử dụng và cần quyết định rõ có giữ hay thay đổi.

Ví dụ service cũ có thể được gọi từ controller:

~~~ts
// src/legacy/publish-course.ts
type CourseStatus = "draft" | "published" | "closed";
type PublishResult =
  | { kind: "published" }
  | { kind: "not_found" }
  | { kind: "invalid_state" };

interface LegacyCourseStore {
  findById(id: string): Promise<{ id: string; status: CourseStatus } | null>;
  updateStatus(id: string, status: CourseStatus): Promise<void>;
}

export async function legacyPublishCourse(
  id: string,
  store: LegacyCourseStore,
): Promise<PublishResult> {
  const course = await store.findById(id);
  if (!course) return { kind: "not_found" };
  if (course.status !== "draft") return { kind: "invalid_state" };
  await store.updateStatus(id, "published");
  return { kind: "published" };
}
~~~

Test ghi nhận kết quả và side effect:

~~~ts
// test/characterization/publish-course.test.ts
import { describe, expect, it, vi } from "vitest";
import { legacyPublishCourse } from "../../src/legacy/publish-course";

describe("legacy publish behavior", () => {
  it("publishes a draft course and writes the new status", async () => {
    const updateStatus = vi.fn(async () => {});
    const store = {
      async findById() {
        return { id: "CLEAN-101", status: "draft" as const };
      },
      updateStatus,
    };

    await expect(legacyPublishCourse("CLEAN-101", store))
      .resolves.toEqual({ kind: "published" });
    expect(updateStatus).toHaveBeenCalledWith("CLEAN-101", "published");
  });

  it("does not write when the course is already closed", async () => {
    const updateStatus = vi.fn(async () => {});
    const store = {
      async findById() {
        return { id: "CLEAN-101", status: "closed" as const };
      },
      updateStatus,
    };

    await expect(legacyPublishCourse("CLEAN-101", store))
      .resolves.toEqual({ kind: "invalid_state" });
    expect(updateStatus).not.toHaveBeenCalled();
  });

  it("returns not_found without writing when the course is missing", async () => {
    const updateStatus = vi.fn(async () => {});
    const store = {
      async findById() { return null; },
      updateStatus,
    };

    await expect(legacyPublishCourse("MISSING", store))
      .resolves.toEqual({ kind: "not_found" });
    expect(updateStatus).not.toHaveBeenCalled();
  });
});
~~~

Đây là ví dụ rút gọn của một legacy seam; trong dự án thật, ưu tiên gọi entry point đang tồn tại thay vì viết lại implementation chỉ để test. Nếu test được viết sau khi đã refactor, nó không còn là bằng chứng độc lập về hành vi trước thay đổi.

Baseline nên bao gồm:

- Kết quả nghiệp vụ và mã lỗi/HTTP status được consumer quan sát.
- Side effect: database writes, audit, event, email, cache invalidation.
- Số lần gọi dependency nếu đó là đặc tính quan trọng.
- Latency/error rate cho luồng đang có vấn đề, nếu có số liệu vận hành.
- Những hành vi chưa rõ hoặc chưa được test, ghi thành câu hỏi cần xác minh.

## 9. Chọn lát cắt refactor có rủi ro kiểm soát được

Sau khảo sát, ưu tiên một thay đổi nhỏ có:

- Quy tắc hoặc trách nhiệm xác định được.
- Điểm vào và consumer đã biết.
- Test có thể khóa hành vi trước khi sửa.
- Phạm vi side effect có thể kiểm soát.
- Giá trị cải thiện rõ, chẳng hạn loại bỏ điều kiện lặp hoặc tách SQL khỏi use case.

Ví dụ lộ trình cho PublishCourse:

1. Bổ sung characterization tests cho draft, closed và not found.
2. Chuyển kiểm tra trạng thái thành hành vi Course.publish().
3. Đưa điều phối vào use case PublishCourse.
4. Định nghĩa CourseRepository port ở application.
5. Bọc persistence hiện tại bằng adapter triển khai port.
6. Wiring use case và adapter tại composition root.
7. Chuyển một controller sang gọi use case; giữ contract response.
8. Xóa logic cũ chỉ sau khi tất cả caller đã chuyển.
9. Chạy regression, integration và architecture tests; theo dõi luồng sau triển khai.

Không cần đổi database hoặc chia microservice trong cùng bước nếu mục tiêu hiện tại chỉ là tách domain behavior. Mỗi bước nên có thể review, kiểm thử và rollback độc lập.

## 10. Đánh giá blast radius và mức ưu tiên

Một module có nhiều consumer hoặc nằm trên đường đi của nhiều workflow cần được thay đổi thận trọng. Có thể xếp hạng định tính:

| Yếu tố | Câu hỏi |
| --- | --- |
| Tần suất thay đổi | Vùng này có thường xuyên bị sửa không? |
| Phạm vi phụ thuộc | Bao nhiêu module/caller chịu ảnh hưởng? |
| Mức độ nghiệp vụ | Lỗi ở đây ảnh hưởng tiền, quyền, dữ liệu hay trải nghiệm nào? |
| Độ phủ test | Có test bảo vệ các nhánh quan trọng không? |
| Độ bất định | Có side effect hoặc consumer chưa rõ không? |

Có thể chấm từng yếu tố từ 1–5 để hỗ trợ thảo luận, nhưng không coi tổng điểm là phép đo khách quan. Một thao tác ít thay đổi nhưng liên quan quyền quản trị hoặc dữ liệu nhạy cảm vẫn có thể cần ưu tiên cao.

Khi blast radius lớn hoặc độ bất định cao, trước tiên bổ sung quan sát, test và contract. Không nên bắt đầu bằng một đợt đổi cấu trúc diện rộng.

## 11. Sai lầm thường gặp khi khảo sát

| Sai lầm | Vì sao nguy hiểm? | Cách tránh |
| --- | --- | --- |
| Chỉ đọc file dài nhất | Bỏ qua entry point và consumer thực | Bắt đầu từ một luồng nghiệp vụ |
| Chỉ nhìn Git churn | Nhầm vùng phát triển tích cực với thiết kế tệ | Đối chiếu commit, bug và dependency |
| Chỉ vẽ runtime sequence | Bỏ qua import cycle và compile-time coupling | Khảo sát cả call path và dependency graph |
| Chỉ vẽ import graph | Không thấy event, retry, queue và side effect runtime | Dùng trace/debugger và kiểm tra handler |
| Refactor trước khi có test | Không biết thay đổi đã làm lệch hành vi nào | Characterization tests trước |
| Chia nhỏ file theo cảm giác | Tạo nhiều abstraction nhưng không giảm coupling | Gắn mỗi thay đổi với một điểm đau có bằng chứng |
| Thay nhiều boundary cùng lúc | Khó xác định nguyên nhân khi lỗi | Chọn một lát cắt, xác minh rồi tiếp tục |
| Bỏ qua caller ít được dùng | Có thể phá CLI, worker hoặc integration cũ | Tìm usages và rà consumer ngoài HTTP |

## 12. Hồ sơ khảo sát và checklist

Trước khi bắt đầu refactor, ghi một hồ sơ ngắn:

| Mục | Nội dung cần có |
| --- | --- |
| Change scenario | Yêu cầu hoặc bug cụ thể |
| Entry points | HTTP, queue, CLI, scheduler hoặc consumer khác |
| Runtime path | Các bước và dependency được gọi |
| Static dependencies | Import graph, cycles, fan-in/fan-out đáng chú ý |
| Business rules | Invariant và policy đang nằm ở đâu |
| Side effects | Database, audit, events, email, cache, external API |
| Pain points | Bằng chứng, hệ quả và file/module liên quan |
| Baseline | Tests, outcomes, metrics và behavior cần giữ |
| Candidate seam | Port, entity, use case hoặc adapter dự kiến |
| Risk/rollback | Consumer bị ảnh hưởng và cách quay lại |

### Checklist review

- Đã chọn một thay đổi nghiệp vụ cụ thể chưa?
- Đã tìm entry point và tất cả caller quan trọng?
- Đã phân biệt runtime flow với source dependency graph?
- Đã xem lịch sử thay đổi và co-change thay vì chỉ nhìn số dòng?
- Đã nhận diện domain rule, I/O và side effect?
- Đã ghi lại hành vi hiện tại bằng test hoặc bằng chứng tương đương?
- Đã đánh giá blast radius và vùng chưa rõ?
- Lát cắt đề xuất có nhỏ, kiểm thử được và rollback được?
- Có thể giải thích mỗi thay đổi sẽ giải quyết điểm đau nào?

## 13. Bài tập vận dụng

**Tình huống A — Service thay đổi liên tục:** CourseService xuất hiện trong nhiều commit và được nhiều module gọi. Hãy xác định thêm bằng chứng nào cần có trước khi quyết định tách service.

**Tình huống B — Controller ngắn nhưng workflow phức tạp:** Controller chỉ gọi một method nhưng trace cho thấy method đó ghi database, gửi email và phát event. Cần khảo sát những dependency và failure mode nào?

**Tình huống C — Refactor PublishCourse:** Hãy lập danh sách characterization tests, runtime steps, source dependencies và side effects cần xác minh trước khi đưa quy tắc xuất bản vào entity.

**Gợi ý:** (A) xem co-change, callers, commit intent, duplicate rules, dependency graph và testability; (B) kiểm tra transaction, retry, idempotency, thứ tự side effects và lỗi từng dependency; (C) test draft/closed/not found, xác định controller/service/repository/event/audit, rồi mới chọn seam.

## 14. Kết luận

Khảo sát luồng thay đổi, đồ thị phụ thuộc và điểm đau giúp refactor bắt đầu từ bằng chứng. Runtime flow cho biết một hành động thực sự đi qua đâu; dependency graph cho biết module nào biết module nào; lịch sử Git và test cho biết vùng nào thường thay đổi và hành vi nào cần bảo vệ.

Hãy ghi nhận side effect, caller, blast radius và baseline trước khi sửa. Một lát cắt refactor tốt có mục tiêu rõ, test được, thay đổi ít boundary và có thể rollback. Cách làm này giúp đưa domain rule, use case, port và adapter về đúng trách nhiệm mà vẫn giữ hệ thống hoạt động qua từng bước nhỏ.
