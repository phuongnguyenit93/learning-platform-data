# Phân quyền truy cập nguồn, đầu ra và nơi lưu checkpoint

Một dataflow graph thường đọc dữ liệu từ nhiều nguồn, chuyển dữ liệu qua nhiều processor, ghi kết quả đến sink và lưu checkpoint để tiếp tục sau lỗi. Mỗi điểm đều là một ranh giới bảo mật. Nếu chỉ kiểm tra quyền ở API đầu vào, một node có thể vô tình đọc nguồn ngoài phạm vi, một sink có thể ghi sang tenant khác, hoặc checkpoint có thể làm lộ dữ liệu mà người dùng không có quyền xem.

Bảo mật graph cần được thiết kế xuyên suốt vòng đời dữ liệu: **xác thực danh tính, quyết định quyền trên từng resource, truyền ngữ cảnh an toàn qua các stage, cô lập tenant, bảo vệ secret, mã hóa dữ liệu và checkpoint, kiểm toán truy cập, và thu hồi quyền khi run kết thúc**. Mỗi source, sink và checkpoint store cần quyền tối thiểu phù hợp với đúng nhiệm vụ của nó.

Bài này trình bày threat model cho dataflow, phân biệt authentication và authorization, thiết kế quyền theo source/processor/sink/checkpoint, bảo vệ tenant và dữ liệu nhạy cảm, quản lý secret, mã hóa và integrity, lưu trữ checkpoint an toàn, audit/retention và minh họa bằng Java 17.

## 1. Xác định ranh giới bảo mật của graph

Một pipeline đơn giản có thể có các ranh giới:

```mermaid
flowchart LR
    U["Caller / Scheduler"] -->|Identity + request| S["Source"]
    S -->|Authorized records| P["Processors"]
    P -->|Authorized result| K["Sink"]
    P -->|State / offset| C["Checkpoint store"]
    C -->|Restore after restart| P
    K -->|Audit event| A["Audit system"]
    S -->|Audit event| A
    C -->|Audit event| A
```

Các ranh giới quan trọng:

- **Caller → graph:** ai được tạo, chạy, dừng hoặc xem trạng thái graph?
- **Graph → source:** graph được đọc topic, table, object hoặc API nào?
- **Processor → dependency:** node được gọi service hoặc đọc secret nào?
- **Graph → sink:** graph được ghi kết quả vào đâu và với phạm vi nào?
- **Graph → checkpoint store:** graph được đọc/ghi state, offset và metadata nào?
- **Operator → observability:** ai được xem payload, trace, log và checkpoint?

Không giả định một quyền duy nhất như dataflow:run tự động cho phép mọi thao tác bên trong graph. Quyền điều khiển graph và quyền truy cập dữ liệu là hai nhóm khác nhau.

## 2. Threat model: điều gì có thể xảy ra?

| Mối đe dọa | Ví dụ | Hậu quả |
| --- | --- | --- |
| Unauthorized source read | Graph đọc topic của tenant khác | Lộ dữ liệu |
| Unauthorized sink write | Processor ghi báo cáo sang bucket không được phép | Rò rỉ hoặc sửa dữ liệu |
| Checkpoint disclosure | Người dùng tải checkpoint chứa payload nhạy cảm | Lộ dữ liệu dù source đã được bảo vệ |
| Checkpoint tampering | Kẻ tấn công sửa offset hoặc state | Bỏ qua record, phát lại hoặc làm sai kết quả |
| Confused deputy | Service account có quyền rộng bị lợi dụng để đọc thay caller | Vượt quyền gián tiếp |
| Tenant spoofing | Event tự khai tenant khác | Truy cập chéo tenant |
| Secret exposure | Token nằm trong config, log hoặc checkpoint | Chiếm quyền dependency |
| Replay | Phát lại checkpoint/command cũ | Lặp side effect hoặc rollback state |
| Privilege escalation | Processor được cấp quyền quản trị không cần thiết | Mở rộng phạm vi tấn công |
| Resource exhaustion | Tạo vô số graph/run hoặc checkpoint | Cạn CPU, storage hoặc connection |

Threat model nên xác định tài sản cần bảo vệ, actor, ranh giới tin cậy, hành động nhạy cảm, hậu quả và biện pháp giảm thiểu. Với graph nhiều tenant, tenant isolation phải là invariant xuyên suốt source, processor, sink và checkpoint.

## 3. Authentication và authorization

Hai khái niệm này giải quyết hai câu hỏi khác nhau:

- **Authentication (xác thực):** request hoặc workload là ai?
- **Authorization (phân quyền):** danh tính đó được phép làm gì trên resource nào?

Một request có token hợp lệ vẫn có thể không có quyền đọc một source cụ thể.

### 3.1. Danh tính của người gọi và workload

Graph có thể được khởi chạy bởi người dùng qua giao diện/API, scheduler, service khác, workflow engine hoặc operator. Danh tính của người khởi chạy không nhất thiết giống danh tính runtime dùng để đọc source. Cần ghi nhận:

1. **Initiator identity:** ai yêu cầu chạy graph?
2. **Workload identity:** process hoặc service account nào thực thi graph?
3. **Delegated scope:** workload được phép thực hiện thay initiator trong phạm vi nào?

Không nên lấy username hoặc tenant từ payload rồi coi đó là identity đã xác thực.

### 3.2. Workload identity

Mỗi graph hoặc nhóm workload nên có service identity riêng, ví dụ:

```text
service:orders-enrichment
service:billing-export
service:customer-profile-refresh
```

Không dùng một credential quản trị chung cho mọi graph. Nếu một graph bị xâm nhập, phạm vi thiệt hại phải giới hạn ở những resource mà identity đó được cấp.

### 3.3. Token và credential

Ưu tiên credential ngắn hạn do identity provider hoặc secret manager cấp. Token cần audience đúng service đích, scope tối thiểu, expiration phù hợp, rotation và revocation. Không ghi token vào log, metric label hoặc checkpoint.

Không truyền bearer token nguyên bản qua mọi node nếu node sau không cần quyền đó. Khi có thể, dùng workload identity hoặc cấp token riêng theo dependency.

## 4. Authorization theo resource và action

Quyền nên được xác định bởi ba yếu tố:

\[
Permission = Principal + Action + Resource
\]

Ví dụ:

- Principal: service:orders-enrichment.
- Action: read.
- Resource: topic:orders.tenant-a.

Một permission khác có thể là write trên bucket:reports.tenant-a. Có quyền đọc topic không có nghĩa được ghi bucket; có quyền chạy graph không có nghĩa được đọc mọi checkpoint.

### 4.1. Ma trận quyền tham khảo

| Thành phần | Action thường cần | Resource |
| --- | --- | --- |
| Source reader | Read/list/subscribe | Topic, table, object, API |
| Processor | Invoke/read dependency | API, model, reference data |
| Sink writer | Write/append/commit | Topic, table, bucket |
| Checkpoint store | Read/write/list/delete theo policy | Prefix hoặc object checkpoint |
| Graph operator | Start/stop/inspect | Graph/run metadata |
| Auditor | Read audit metadata | Audit log/store |

Chỉ cấp action thật sự cần. Ví dụ sink chỉ append kết quả có thể không cần quyền delete hoặc overwrite.

### 4.2. Quyền phải được kiểm tra ở nơi thực thi

UI có thể ẩn nút hoặc API gateway có thể kiểm tra quyền, nhưng source adapter, sink adapter và checkpoint store vẫn cần enforcement. Đây là defense in depth.

Không dựa vào một cờ authorized=true do client gửi. Policy decision phải dựa trên identity đã xác thực và resource được xác định ở server side.

### 4.3. Policy theo resource cụ thể

Một policy thực tế có thể xét principal/workload identity, action, resource name/namespace, tenant, environment, data classification, run state/approval, thời gian và điều kiện mạng. Policy nên được tập trung quản lý và có version/audit để biết tại sao một request được allow hoặc deny.

## 5. Least privilege cho từng node

Least privilege nghĩa là mỗi thành phần chỉ có quyền cần thiết để hoàn thành nhiệm vụ.

| Node | Quyền cần | Quyền không cần |
| --- | --- | --- |
| Order source | Read topic orders của tenant được phép | Delete topic, đọc billing |
| Normalize | Xử lý payload đã cấp | Truy cập database trực tiếp |
| Customer lookup | Read API profile với scope hẹp | Ghi profile hoặc đọc mọi tenant |
| Risk calculation | Đọc model/rule version được chỉ định | Quản lý secret hoặc sửa policy |
| Report sink | Append báo cáo vào prefix được cấp | Xóa bucket hoặc sửa IAM |
| Checkpoint writer | Ghi checkpoint prefix của graph/run | Đọc checkpoint graph khác |

### 5.1. Tách service account theo nhiệm vụ

Với graph nhạy cảm, có thể dùng identity riêng cho source connector, external API connector, sink connector và checkpoint service. Nếu runtime không hỗ trợ identity riêng từng node, hãy dùng adapter/service boundary có quyền hẹp và không đưa credential rộng vào object graph.

### 5.2. Không kế thừa quyền ngầm

Một processor nhận được object chứa credential không nên tự động có quyền dùng credential đó. Truyền dữ liệu cần xử lý và capability tối thiểu thay vì toàn bộ client/secret manager handle.

### 5.3. Thu hồi quyền

Khi graph kết thúc hoặc bị dừng, hủy token ngắn hạn nếu hỗ trợ, đóng connection/session, dừng refresh loop, thu hồi lease, xóa temporary credential và giữ audit record theo retention policy.

## 6. Truyền security context qua graph

Graph thường có nhiều thread và async boundary. Security context phải đi theo execution một cách tường minh và không bị thay bằng dữ liệu từ event.

### 6.1. Context bất biến

Một context có thể gồm:

```java
record ExecutionContext(
        String principalId,
        String tenantId,
        String graphId,
        String runId,
        String policyVersion) {}
```

Context được tạo sau authentication/authorization ở ranh giới tin cậy. Các node có thể đọc context nhưng không được tự sửa tenant hoặc principal.

### 6.2. Không tin tenant trong payload

Event có field tenantId có thể cần để kiểm tra consistency, nhưng không được dùng để nâng quyền. Tenant scope phải đến từ authenticated execution context hoặc claim đã được xác minh.

Khi event tenant khác execution tenant, graph phải reject/quarantine theo policy. Không tự chuyển sang tenant được ghi trong event.

### 6.3. Async context propagation

ThreadLocal không tự động truyền an toàn qua CompletableFuture, executor khác hoặc reactive scheduler. Nếu authorization, trace hoặc audit dựa vào context:

- Truyền context như tham số tường minh.
- Dùng context propagation của framework đã được kiểm tra.
- Capture context tại ranh giới đã xác thực.
- Không capture mutable request object hoặc token dài hạn vào callback.

Không lấy principal từ thread hiện tại sau khi đã chuyển scheduler nếu framework không bảo đảm propagation.

### 6.4. Delegation và confused deputy

Confused deputy xảy ra khi một service có quyền rộng thực hiện thao tác thay caller mà không giới hạn đúng scope caller được cấp.

Giảm rủi ro bằng cách giữ initiator identity và workload identity riêng, kiểm tra delegated scope trước khi tạo graph, giới hạn resource/action trong execution context, cấp credential theo audience/scope và ghi audit gồm cả initiator lẫn workload.

## 7. Tenant isolation

Với multi-tenant graph, mọi resource có thể truy cập phải được ràng buộc với tenant: source topic/table/prefix, cache key, partition key, intermediate state, sink destination, checkpoint namespace và trace/log access.

### 7.1. Row-level và object-level authorization

Ở database, row-level security có thể buộc mọi query chỉ thấy record thuộc tenant hiện tại. Ở object storage, prefix hoặc bucket policy có thể giới hạn object key theo tenant.

Không chỉ lọc tenant trong application code nếu database hoặc storage có cơ chế policy mạnh hơn. Dùng cả hai khi phù hợp.

### 7.2. Tenant-aware cache key

Cache key phải chứa tenant nếu cùng entity ID có thể xuất hiện ở nhiều tenant. Key chỉ chứa customerId có thể trả profile của tenant khác.

### 7.3. Partition và shuffle

Khi graph repartition/shuffle dữ liệu, partition key phải giữ tenant boundary. Tránh gộp record của nhiều tenant vào state chung nếu aggregate có thể tiết lộ thông tin chéo tenant.

### 7.4. Checkpoint isolation

Checkpoint path nên được tạo từ tenant đã xác thực và graph/run identity:

```text
checkpoints/
  tenant-a/
    orders-enrichment/
      run-2026-12-06/
        partition-03/
          state.bin
```

Đây là ví dụ cấu trúc logic. Quyền storage cần giới hạn prefix; không để caller tùy ý truyền path tuyệt đối.

## 8. Bảo vệ source

Source là nơi dữ liệu đi vào graph và có thể chứa thông tin nhạy cảm.

### 8.1. Read scope

Connector chỉ nên được cấp read đúng topic/table/object, subscribe đúng consumer group, đọc đúng partition hoặc tenant scope, và không có quyền delete/alter nếu không cần.

### 8.2. Validate schema và trust boundary

Dữ liệu từ source cần được xem là input không tin cậy:

- Validate schema và size.
- Kiểm tra tenant/resource ownership.
- Xử lý malformed payload.
- Giới hạn nesting, record size và decompression ratio.
- Không thực thi code hoặc expression tùy ý từ payload.

### 8.3. Data minimization

Chỉ đọc các field cần cho graph. Nếu node downstream không cần email, token hoặc thông tin định danh trực tiếp, hãy bỏ field đó sớm trong pipeline.

### 8.4. Source credentials

Credential đọc source nên được lấy từ secret manager/workload identity, có scope và thời hạn phù hợp. Không hardcode vào source config hoặc đóng gói trong image.

## 9. Bảo vệ processor và dependency

Processor có thể gọi API, model service, database hoặc script runtime.

### 9.1. Dependency allowlist

Chỉ cho phép node gọi endpoint/service đã khai báo. Hạn chế dynamic URL từ input vì có thể dẫn đến SSRF hoặc truy cập metadata endpoint nội bộ.

### 9.2. Egress control

Network policy nên giới hạn destination và port mà graph được phép kết nối. Tách egress policy theo workload hoặc connector.

### 9.3. Validate output giữa các stage

Không giả định output của processor luôn an toàn. Kiểm tra schema, size, tenant và classification trước khi đưa sang sink hoặc checkpoint.

### 9.4. Không log payload tùy tiện

Processor có thể xử lý PII, payment data hoặc secret. Log metadata cần thiết như event type, run ID, error category; mask hoặc loại bỏ payload nhạy cảm.

## 10. Bảo vệ sink và output

Sink là nơi dữ liệu rời khỏi graph. Một lỗi phân quyền ở đây có thể làm lộ dữ liệu ra bucket, topic hoặc hệ thống khác.

### 10.1. Destination allowlist

Destination nên được cấu hình và kiểm tra theo policy. Không cho payload tự quyết định bucket, table, schema hoặc URL đích.

### 10.2. Write scope

Sink chỉ cần action cụ thể: append thay vì admin, write vào prefix đã cấp thay vì toàn bucket, insert vào table/schema được phép thay vì DDL, publish vào topic đúng tenant.

### 10.3. Output classification

Trước khi ghi, xác định output có chứa public data, internal data, confidential business data, personal data hay credential/secret. Destination phải có classification và retention tương ứng. Không ghi dữ liệu nhạy cảm vào debug topic hoặc bucket dùng chung không có policy.

### 10.4. Export và download

Quyền xem graph status không tự động cấp quyền download output. Download cần authorization riêng trên object/report và cần audit.

## 11. Bảo vệ checkpoint và intermediate state

Checkpoint có thể chứa source offsets/partition positions, window/aggregate state, pending output, deduplication keys, event payload, metadata về graph/schema/transform version, timer, watermark và retry state.

Vì vậy, checkpoint thường có độ nhạy tương đương dữ liệu nguồn hoặc cao hơn. Chỉ bảo vệ source mà để checkpoint mở quyền là chưa đủ.

### 11.1. Quyền đọc/ghi riêng

Tách action checkpoint:read, checkpoint:write, checkpoint:list, checkpoint:delete và checkpoint:restore.

Một runtime chỉ cần ghi checkpoint có thể không cần quyền list/delete toàn bộ checkpoint. Operator restore cần quyền khác với service writer.

### 11.2. Namespace theo tenant, graph và run

Tạo checkpoint key từ các thành phần đã được validate ở server side:

```text
<tenant>/<graph>/<run>/<partition>/<checkpoint-version>
```

Không ghép path trực tiếp từ chuỗi tùy ý trong payload. Chặn .., separator lạ, ký tự điều khiển và tên quá dài. Nếu storage hỗ trợ prefix IAM, giới hạn quyền vào đúng namespace.

### 11.3. Atomic checkpoint

Checkpoint không nên xuất hiện như một object hoàn chỉnh khi mới ghi một phần. Một pattern phổ biến:

1. Ghi payload vào object tạm hoặc object version mới.
2. Tính checksum và xác minh kích thước.
3. Ghi metadata gồm graph/run/partition/schema/source offset.
4. Commit manifest/pointer atomically.
5. Chỉ sau commit mới coi checkpoint là hợp lệ.

Nếu crash trước commit, checkpoint dở dang không được restore như một snapshot hoàn chỉnh.

### 11.4. Integrity và authenticity

Checksum phát hiện hỏng dữ liệu ngoài ý muốn. Nếu attacker có thể sửa cả payload lẫn checksum, checksum đơn thuần không chống giả mạo.

Đối với checkpoint nhạy cảm, dùng authenticated encryption hoặc MAC/signature với key được bảo vệ riêng. Restore cần xác minh checkpoint đến từ graph/run được phép, tenant và partition đúng, schema/transform version tương thích, source offset không bị rollback trái policy và integrity/authentication hợp lệ.

### 11.5. Replay và rollback

Một checkpoint cũ có thể làm graph đọc lại dữ liệu hoặc lặp side effect. Cần version/sequence đơn điệu, commit marker và policy chống rollback. Sink vẫn phải idempotent hoặc tham gia transaction protocol phù hợp.

### 11.6. Retention và deletion

Checkpoint cần retention rõ ràng:

- Giữ checkpoint gần nhất cần để phục hồi.
- Giữ lịch sử theo thời hạn audit/compliance.
- Xóa checkpoint hết hạn bằng service identity có quyền delete riêng.
- Khi xóa tenant/run, xóa cả object, manifest, index và bản replica theo policy.
- Không xóa checkpoint đang được restore hoặc đang là recovery point hợp lệ.

## 12. Secret management

Secret gồm database password, API key, signing key, encryption key và credential connector.

### 12.1. Không lưu secret trong graph definition

Graph definition nên tham chiếu secret bằng tên/identifier. Runtime lấy secret từ secret manager hoặc workload identity. Không commit secret vào Git, YAML, environment dump, log hay checkpoint.

### 12.2. Rotation

Thiết kế để credential có thể rotate mà không cần sửa source code: secret có version, runtime refresh theo policy, connection pool tái tạo an toàn, credential cũ bị revoke sau thời gian overlap và audit việc đọc secret.

### 12.3. Tách secret theo dependency

Node chỉ cần credential của dependency nó gọi. Không truyền toàn bộ secret bundle cho mọi processor.

### 12.4. Redaction

Log exception có thể vô tình chứa URL với password, authorization header hoặc SQL parameter. Dùng redaction ở logger/telemetry exporter và kiểm tra cả error path.

## 13. Encryption in transit và at rest

### 13.1. In transit

Dùng TLS cho kết nối source, sink, checkpoint store và dependency. Với workload nội bộ có yêu cầu cao, cân nhắc mutual TLS để xác thực cả client và server.

Kiểm tra hostname/certificate; không tắt certificate verification để sửa lỗi kết nối.

### 13.2. At rest

Mã hóa source storage nếu chứa dữ liệu nhạy cảm, sink/output storage, checkpoint và intermediate materialization, backup/replica, secret/config store.

### 13.3. Key management

Encryption key cần được lưu trong KMS/HSM hoặc hệ thống quản lý key phù hợp, tách quyền dùng key khỏi quyền quản trị storage, có rotation/version, audit decrypt/encrypt và backup/recovery policy.

Envelope encryption thường dùng data encryption key để mã hóa object, sau đó dùng key-encryption key trong KMS để bảo vệ data key. Không lưu plaintext key bên cạnh ciphertext.

### 13.4. Phân vùng key theo tenant

Với yêu cầu isolation cao, có thể dùng key hoặc encryption context theo tenant. Cần đảm bảo restore chỉ giải mã được khi identity có quyền với đúng tenant/key context.

## 14. Audit và observability bảo mật

Audit log cần trả lời ai đã làm gì, với resource nào, khi nào và kết quả ra sao.

Nên ghi initiator identity, workload identity, tenant, graph ID/run ID, resource/action, policy decision (allow/deny), policy version/reason code, timestamp/correlation ID và checkpoint version hoặc sink destination khi thích hợp.

Không ghi bearer token, secret, raw sensitive payload hoặc encryption key vào audit.

### 14.1. Audit các hành động quan trọng

- Tạo, start, stop, resume graph.
- Đọc source hoặc mở subscription.
- Ghi sink/export.
- Đọc, ghi, restore, xóa checkpoint.
- Đọc secret hoặc decrypt object.
- Thay đổi policy/role.
- Denied access và retry bất thường.

### 14.2. Audit phải chống sửa đổi

Nếu audit có giá trị điều tra, hãy gửi đến store có access tách biệt, retention rõ và khả năng phát hiện tampering. Workload graph không nên có quyền xóa audit record của chính nó.

### 14.3. Không dùng metric label cho identity chi tiết

Metric label nên có cardinality thấp như graph, node, action, outcome. Principal ID, event ID và resource ID chi tiết nên nằm trong audit/traces có access control.

## 15. Java 17: kiểm tra quyền tại source, sink và checkpoint

Ví dụ sau minh họa:

- Principal có tenant và grant gắn với action/resource cụ thể.
- Source yêu cầu quyền READ trên tenant được yêu cầu.
- Processor kiểm tra tenant của event khớp execution context.
- Sink yêu cầu quyền WRITE và dùng tenant từ principal để xác định destination.
- Checkpoint store có action READ/WRITE riêng, tự tạo storage key từ tenant và ID đã validate.
- Checkpoint có checksum để phát hiện hỏng dữ liệu ngoài ý muốn.

Policy trong demo là allowlist trong memory để học cách đặt enforcement point. Production cần policy engine/identity provider, storage IAM, authenticated encryption và audit store thực tế.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public class SecureDataflowAccessDemo {
    enum Action {
        READ,
        WRITE,
        CHECKPOINT_READ,
        CHECKPOINT_WRITE
    }

    record Principal(
            String id,
            String tenantId,
            Set<Grant> grants) {
        Principal {
            Objects.requireNonNull(id);
            Objects.requireNonNull(tenantId);
            grants = Set.copyOf(grants);
        }
    }

    record Grant(Action action, String resourceType, String resourceName) {}

    record Resource(
            String type,
            String tenantId,
            String name) {}

    record OrderEvent(
            String tenantId,
            String orderId,
            long amountCents) {}

    record Report(
            String tenantId,
            String reportId,
            long totalCents) {}

    record CheckpointId(
            String graphId,
            String runId,
            String partitionId) {
        private static final Pattern SAFE_SEGMENT =
                Pattern.compile("[A-Za-z0-9._-]{1,80}");

        CheckpointId {
            validateSegment(graphId);
            validateSegment(runId);
            validateSegment(partitionId);
        }

        private static void validateSegment(String value) {
            if (value == null
                    || !SAFE_SEGMENT.matcher(value).matches()
                    || value.equals(".")
                    || value.equals("..")) {
                throw new IllegalArgumentException(
                        "Invalid checkpoint path segment");
            }
        }
    }

    static final class Authorizer {
        void require(
                Principal principal,
                Action action,
                Resource resource) {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(action);
            Objects.requireNonNull(resource);

            boolean sameTenant =
                    principal.tenantId().equals(resource.tenantId());
            boolean hasGrant = principal.grants().contains(
                    new Grant(action, resource.type(), resource.name()));

            if (!sameTenant || !hasGrant) {
                throw new SecurityException(
                        "Access denied: action=" + action
                                + ", resource=" + resource.type()
                                + "/" + resource.name());
            }
        }
    }

    static final class OrderSource {
        private final Authorizer authorizer;

        OrderSource(Authorizer authorizer) {
            this.authorizer = authorizer;
        }

        List<OrderEvent> read(
                Principal principal,
                String requestedTenant) {
            Resource resource =
                    new Resource("topic", requestedTenant, "orders");
            authorizer.require(principal, Action.READ, resource);

            // A real connector reads only after authorization succeeds.
            return List.of(
                    new OrderEvent(requestedTenant, "order-101", 12_500),
                    new OrderEvent(requestedTenant, "order-102", 7_500));
        }
    }

    static final class ReportSink {
        private final Authorizer authorizer;

        ReportSink(Authorizer authorizer) {
            this.authorizer = authorizer;
        }

        void write(Principal principal, Report report) {
            Resource resource =
                    new Resource("bucket-prefix", report.tenantId(), "reports");
            authorizer.require(principal, Action.WRITE, resource);

            if (!principal.tenantId().equals(report.tenantId())) {
                throw new SecurityException("Cross-tenant output rejected");
            }

            // A real sink writes to a server-configured destination.
            System.out.println(
                    "WRITE report tenant=" + principal.tenantId()
                            + " id=" + report.reportId()
                            + " totalCents=" + report.totalCents());
        }
    }

    static final class CheckpointStore {
        private final Authorizer authorizer;

        CheckpointStore(Authorizer authorizer) {
            this.authorizer = authorizer;
        }

        String save(
                Principal principal,
                CheckpointId id,
                byte[] payload) {
            Resource resource = checkpointResource(principal, id);
            authorizer.require(
                    principal, Action.CHECKPOINT_WRITE, resource);

            String storageKey = storageKey(principal, id);
            String checksum = sha256(payload);

            // Replace this with authenticated encryption and atomic object commit.
            System.out.println(
                    "CHECKPOINT_WRITE key=" + storageKey
                            + " bytes=" + payload.length
                            + " sha256=" + checksum);
            return checksum;
        }

        void restore(
                Principal principal,
                CheckpointId id,
                byte[] payload,
                String expectedChecksum) {
            Resource resource = checkpointResource(principal, id);
            authorizer.require(
                    principal, Action.CHECKPOINT_READ, resource);

            String actualChecksum = sha256(payload);
            if (!MessageDigest.isEqual(
                    actualChecksum.getBytes(StandardCharsets.US_ASCII),
                    expectedChecksum.getBytes(StandardCharsets.US_ASCII))) {
                throw new SecurityException("Checkpoint integrity check failed");
            }

            System.out.println(
                    "CHECKPOINT_RESTORE key=" + storageKey(principal, id));
        }

        private Resource checkpointResource(
                Principal principal,
                CheckpointId id) {
            return new Resource(
                    "checkpoint",
                    principal.tenantId(),
                    id.graphId() + "/" + id.runId()
                            + "/" + id.partitionId());
        }

        private String storageKey(Principal principal, CheckpointId id) {
            // Tenant comes from authenticated principal, never from payload.
            return "checkpoints/" + principal.tenantId()
                    + "/" + id.graphId()
                    + "/" + id.runId()
                    + "/" + id.partitionId();
        }
    }

    static void validateEventTenant(
            Principal principal,
            OrderEvent event) {
        if (!principal.tenantId().equals(event.tenantId())) {
            throw new SecurityException(
                    "Event tenant does not match execution tenant");
        }
    }

    static String sha256(byte[] payload) {
        try {
            byte[] digest =
                    MessageDigest.getInstance("SHA-256").digest(payload);
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    public static void main(String[] args) {
        Authorizer authorizer = new Authorizer();
        OrderSource source = new OrderSource(authorizer);
        ReportSink sink = new ReportSink(authorizer);
        CheckpointStore checkpoints = new CheckpointStore(authorizer);

        Principal worker = new Principal(
                "service:orders-enrichment",
                "tenant-a",
                Set.of(
                        new Grant(Action.READ, "topic", "orders"),
                        new Grant(Action.WRITE, "bucket-prefix", "reports"),
                        new Grant(
                                Action.CHECKPOINT_READ,
                                "checkpoint",
                                "orders/run-42/partition-0"),
                        new Grant(
                                Action.CHECKPOINT_WRITE,
                                "checkpoint",
                                "orders/run-42/partition-0")));

        List<OrderEvent> events = source.read(worker, "tenant-a");
        long total = 0;
        for (OrderEvent event : events) {
            validateEventTenant(worker, event);
            total = Math.addExact(total, event.amountCents());
        }

        Report report =
                new Report(worker.tenantId(), "daily-orders", total);
        sink.write(worker, report);

        CheckpointId checkpointId =
                new CheckpointId("orders", "run-42", "partition-0");
        byte[] state = "offset=2;total=20000"
                .getBytes(StandardCharsets.UTF_8);
        String checksum = checkpoints.save(
                worker, checkpointId, state);
        checkpoints.restore(
                worker, checkpointId, state, checksum);

        Principal otherTenant = new Principal(
                "service:other-tenant",
                "tenant-b",
                Set.of(new Grant(Action.READ, "topic", "orders")));
        try {
            source.read(otherTenant, "tenant-a");
            throw new AssertionError("Cross-tenant read should be denied");
        } catch (SecurityException expected) {
            System.out.println("CROSS_TENANT_READ_DENIED");
        }
    }
}
```

Lưu thành SecureDataflowAccessDemo.java, biên dịch và chạy bằng JDK 17+:

```text
javac SecureDataflowAccessDemo.java
java SecureDataflowAccessDemo
```

Output minh họa:

```text
WRITE report tenant=tenant-a id=daily-orders totalCents=20000
CHECKPOINT_WRITE key=checkpoints/tenant-a/orders/run-42/partition-0 bytes=20 sha256=...
CHECKPOINT_RESTORE key=checkpoints/tenant-a/orders/run-42/partition-0
CROSS_TENANT_READ_DENIED
```

Checksum cụ thể được tạo từ payload ở runtime. Ví dụ không kết nối storage thật; nó minh họa vị trí enforcement và namespace key. SHA-256 checksum chỉ phát hiện thay đổi ngoài ý muốn khi checksum được bảo vệ. Production cần authenticated encryption/MAC hoặc signature, storage IAM, atomic commit và audit.

## 16. Kiểm thử bảo mật cho graph

Security test cần xác minh cả allow path và deny path.

### 16.1. Source authorization

- Principal có quyền đọc đúng tenant/topic thì được đọc.
- Principal thiếu READ bị từ chối.
- Principal tenant A yêu cầu source tenant B bị từ chối.
- Không có source read nào xảy ra trước authorization.

### 16.2. Processor và context propagation

- Event tenant khác execution context bị reject.
- Async callback vẫn nhận đúng principal/tenant context.
- Payload không thể thay đổi principal hoặc scope.
- Node không có credential không thể tự gọi dependency bảo vệ.

### 16.3. Sink authorization

- Write đúng tenant/destination được phép.
- Cross-tenant output bị từ chối.
- Sink append-only không có quyền delete.
- Caller không thể chọn arbitrary destination qua payload.

### 16.4. Checkpoint authorization và integrity

- Runtime chỉ đọc/ghi namespace của graph/run được cấp.
- Checkpoint của tenant khác bị từ chối.
- Sửa payload hoặc checksum bị phát hiện.
- Checkpoint chưa commit không được restore.
- Checkpoint cũ bị từ chối nếu rollback không được phép.
- Delete/list/restore được kiểm tra theo action riêng.

### 16.5. Secret và audit

- Token không xuất hiện trong log hoặc checkpoint.
- Rotation không làm graph dùng credential cũ vô hạn.
- Mỗi access denial có audit event.
- Workload không thể xóa audit record.
- Principal không có quyền decrypt không thể đọc ciphertext.

## 17. Vận hành an toàn và phản ứng sự cố

Khi phát hiện truy cập trái phép:

1. Chặn workload hoặc revoke credential liên quan.
2. Dừng run nếu tiếp tục có thể làm lộ hoặc sửa dữ liệu.
3. Bảo toàn audit, trace và checkpoint cần cho điều tra.
4. Xác định source, sink, tenant và checkpoint bị ảnh hưởng.
5. Xoay secret/key nếu có dấu hiệu lộ.
6. Kiểm tra side effect đã commit và khả năng replay.
7. Khôi phục từ checkpoint đã xác minh hoặc source-of-truth.
8. Chỉ resume sau khi policy và identity đã được sửa.

Không xóa log/checkpoint ngay khi phát hiện sự cố; giữ theo quy trình evidence retention và quyền truy cập hạn chế.

## 18. Checklist bảo mật dataflow

Trước khi đưa graph vào production:

1. Initiator và workload identity có được xác thực riêng không?
2. Source có quyền read tối thiểu theo resource/tenant không?
3. Processor có chỉ gọi dependency được allowlist không?
4. Sink có destination allowlist và write scope hẹp không?
5. Checkpoint read/write/list/delete/restore có quyền riêng không?
6. Security context có được truyền an toàn qua async boundary không?
7. Tenant có được kiểm tra xuyên source, processor, cache, sink và checkpoint không?
8. Payload có bị xem là untrusted input không?
9. Secret có nằm ngoài graph definition, log và checkpoint không?
10. Credential có rotation, expiry và revocation không?
11. Source, sink và checkpoint có encryption in transit/at rest không?
12. Checkpoint có integrity/authenticity, version và atomic commit không?
13. Restore có chống replay/rollback không?
14. Audit có ghi initiator, workload, resource, action và decision không?
15. Retention/deletion có bao phủ cả checkpoint, replica và manifest không?
16. Có test deny path và cross-tenant access không?
17. Workload có bị giới hạn CPU, memory, connection và storage để giảm DoS không?

## 19. Tổng kết

Phân quyền dataflow phải bao phủ toàn bộ đường đi của dữ liệu. Source cần quyền đọc đúng resource; processor chỉ được gọi dependency trong scope; sink chỉ được ghi destination được phép; checkpoint store cần quyền riêng cho read, write, restore và delete. Workload identity, tenant scope và policy phải được giữ nhất quán qua mọi async boundary.

Checkpoint là dữ liệu nhạy cảm: nó có thể chứa payload, state, offset và thông tin đủ để replay. Bảo vệ checkpoint bằng namespace theo tenant/graph/run, storage IAM, encryption có authentication, integrity check, atomic commit, anti-rollback và retention. Secret cần được quản lý bên ngoài graph definition và cấp theo từng dependency.

Một graph an toàn cần chứng minh rằng **mỗi source, processor, sink và checkpoint chỉ truy cập đúng dữ liệu, đúng tenant và đúng hành động mà workload được cấp phép**. Hãy kiểm tra cả đường allow và deny, đồng thời ghi audit đủ để truy vết khi có sự cố.
