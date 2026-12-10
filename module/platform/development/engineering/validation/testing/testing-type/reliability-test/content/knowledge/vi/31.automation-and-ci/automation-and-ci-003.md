# Tạo môi trường tạm và dữ liệu riêng cho từng phiên

Kiểm thử độ tin cậy thường cần tạo lỗi, chạy nhiều request đồng thời, khởi động lại dependency, làm đầy queue hoặc kiểm tra quá trình phục hồi. Nếu nhiều phiên CI dùng chung một database, cache, queue hoặc namespace, kết quả của phiên này có thể làm thay đổi trạng thái của phiên khác. Một test có thể đọc dữ liệu do test khác tạo, cleanup có thể xóa nhầm tài nguyên đang được sử dụng, hoặc fault injection của một phiên có thể ảnh hưởng toàn bộ worker.

Môi trường tạm và dữ liệu riêng cho từng phiên giúp mỗi lần chạy có phạm vi tài nguyên độc lập. Phiên kiểm thử tạo ra môi trường có định danh riêng, nạp bộ dữ liệu có thể tái lập, chạy kịch bản, thu thập bằng chứng rồi thu hồi tài nguyên. Khi một phiên chạy song song, thất bại giữa chừng hoặc cần chạy lại để điều tra, dữ liệu và trạng thái của phiên khác vẫn được bảo vệ.

Bài học này trình bày cách thiết kế môi trường ephemeral cho reliability testing và CI: định danh phiên, cô lập hạ tầng và dữ liệu, tạo fixture xác định, quản lý dependency, xử lý chạy song song, cleanup an toàn, TTL cho tài nguyên mồ côi và lưu bằng chứng. Mục tiêu là tạo ra các phiên kiểm thử độc lập, có thể tái hiện và có vòng đời được quản lý rõ ràng.

## 1. Môi trường tạm theo phiên là gì?

Môi trường tạm theo phiên là một tập hợp tài nguyên được cấp cho một lần chạy kiểm thử hoặc một nhóm test có chung vòng đời. Tài nguyên có thể gồm:

- Namespace hoặc project riêng trong cluster.
- Database, schema hoặc database user riêng.
- Queue, topic và consumer group riêng.
- Cache namespace hoặc key prefix riêng.
- Bucket hoặc thư mục object storage riêng.
- Network, container và service dependency riêng.
- Secret và credential có phạm vi truy cập giới hạn.
- Dữ liệu seed, fixture và artifact của phiên.
- Metrics, logs, traces và report gắn với cùng session ID.

Môi trường có thể được tạo từ container, Kubernetes namespace, cloud resource, database schema hoặc sandbox do nền tảng CI cấp. Mức cô lập cần phù hợp với rủi ro của test. Một test chỉ đọc có thể dùng schema riêng; một test failover hoặc network partition có thể cần cluster hoặc network riêng để tránh tác động sang phiên khác.

### 1.1. Đơn vị cô lập

Trước khi thiết kế, chọn đơn vị sở hữu tài nguyên:

| Đơn vị | Phạm vi | Phù hợp khi |
|---|---|---|
| Test case | Một test method | Test tạo trạng thái riêng và cần isolation mạnh |
| Test class/suite | Một nhóm test liên quan | Có thể chia sẻ dependency đã reset được |
| CI job | Một job trong pipeline | Các test trong job dùng chung môi trường |
| CI run/session | Một lần chạy pipeline hoặc một shard | Cần truy vết và cleanup tập trung |
| Ephemeral environment | Một stack dịch vụ tạm | Test tích hợp, failover hoặc tải cần nhiều thành phần |

Không nhất thiết tạo một cluster mới cho mỗi test method. Có thể dùng một cluster tạm cho một CI session, nhưng mỗi test vẫn cần namespace, tenant, schema hoặc key prefix riêng. Ranh giới phải đủ để một test không phá dữ liệu của test khác.

## 2. Vì sao mỗi phiên cần dữ liệu riêng?

Dữ liệu dùng chung tạo ra các phụ thuộc ẩn:

- Test A xóa record mà test B đang kiểm tra.
- Test B nhận message do test A phát.
- Một cache key được nạp bởi phiên khác nên test không còn kiểm tra được cache miss.
- Sequence hoặc counter tiếp tục từ lần chạy trước.
- Fault rule của một test vẫn bật khi test khác bắt đầu.
- Một test failover thay đổi primary mà các test khác đang sử dụng.
- Cleanup xóa bucket hoặc queue có tên chung.
- Một lần chạy lại nhận dữ liệu đã bị thay đổi bởi lần chạy trước.

Các vấn đề này làm test flaky, khó tái hiện và có thể che giấu lỗi độ tin cậy. Khi mỗi phiên có dữ liệu riêng, kết quả có thể được liên kết với đúng input, cấu hình và trạng thái môi trường.

### 2.1. Cô lập giúp kết luận nhân quả rõ hơn

Nếu test tạo backlog rồi đo thời gian drain, queue phải chỉ chứa message của phiên đó. Nếu queue có message từ phiên khác, phép đo completion rate và drain time không còn phản ánh đúng kịch bản. Tương tự, nếu test kiểm tra idempotency nhưng một key đã được dùng từ lần chạy trước, kết quả không còn đại diện cho request mới.

### 2.2. Cô lập không thay thế kiểm thử dùng chung

Một số sự cố chỉ xuất hiện khi nhiều tenant hoặc nhiều service cùng dùng tài nguyên chung. Sau khi xác minh hành vi trong môi trường cô lập, có thể cần một bài test riêng kiểm tra tranh chấp tài nguyên dùng chung. Bài test đó phải cố ý tạo chia sẻ và định nghĩa phạm vi tác động; không nên để chia sẻ ngoài ý muốn trong mọi test.

## 3. Đặt session ID ổn định và duy nhất

Mỗi phiên cần một định danh duy nhất để đặt tên tài nguyên, gắn log và thu hồi chính xác. Session ID có thể kết hợp:

- CI run ID.
- Job hoặc matrix shard ID.
- Attempt number.
- Commit hoặc build reference.
- Một suffix ngẫu nhiên ngắn để tránh collision.

Ví dụ định danh:

~~~text
reliability-48271-shard-03-attempt-1
~~~

ID phải đáp ứng:

- Không trùng giữa các phiên chạy đồng thời.
- Dùng được trong tên resource của nền tảng.
- Không chứa secret hoặc dữ liệu cá nhân.
- Có thể tìm ngược về CI run và commit.
- Được truyền nhất quán qua provision, test, telemetry và cleanup.
- Không thay đổi giữa các bước của cùng một session.

### 3.1. Tạo ID một lần ở đầu phiên

Không để mỗi script tự tạo một UUID khác nhau cho cùng một môi trường. Pipeline nên tạo session ID một lần, lưu trong output hoặc metadata của job và truyền cho mọi bước.

### 3.2. Phân biệt session ID và attempt ID

Khi retry một CI job, cần quyết định có tái sử dụng môi trường cũ hay tạo attempt mới. Nếu test có thể để lại trạng thái một phần, attempt mới thường an toàn hơn. Gắn parent run ID với attempt ID giúp truy vết các lần thử nhưng không trộn tài nguyên.

### 3.3. Không dùng tên cố định cho tài nguyên tạm

Tên như test-db, shared-queue hoặc temp-bucket dễ collision. Dùng session ID hoặc namespace có scope và xác minh resource owner trước khi xóa.

## 4. Thiết kế vòng đời môi trường

Một phiên kiểm thử thường có các giai đoạn:

1. Tạo session ID và metadata.
2. Kiểm tra quota, quyền và target.
3. Provision môi trường và dependency.
4. Chờ readiness và kiểm tra phiên bản.
5. Tạo dữ liệu riêng, seed và xác minh fixture.
6. Chạy test hoặc fault injection.
7. Thu thập logs, metrics, traces và test report.
8. Đối soát kết quả và trạng thái dữ liệu.
9. Cleanup tài nguyên.
10. Xác minh cleanup và ghi kết quả cuối.

~~~mermaid
flowchart TD
    A[Create session ID] --> B[Validate quota and permissions]
    B --> C[Provision isolated resources]
    C --> D[Wait for readiness]
    D --> E[Seed session data]
    E --> F[Run reliability scenarios]
    F --> G[Collect evidence]
    G --> H[Reconcile results]
    H --> I[Cleanup session resources]
    I --> J[Verify cleanup and publish report]
~~~

Mỗi giai đoạn cần có trạng thái và timeout. Nếu provision thất bại giữa chừng, pipeline phải biết tài nguyên nào đã được tạo để thu hồi. Nếu test thất bại, vẫn cần thu thập evidence trước khi xóa môi trường.

## 5. Chọn mức cô lập cho từng loại tài nguyên

Không phải tài nguyên nào cũng cần cùng một mức cô lập. Chọn theo khả năng gây ảnh hưởng chéo và khả năng reset:

| Tài nguyên | Phương án cô lập | Điều cần kiểm tra |
|---|---|---|
| Database | Database/schema/user riêng | Constraint, migration, connection limit |
| Queue/topic | Tên riêng theo session hoặc tenant | Message routing, retention, consumer group |
| Cache | Namespace hoặc key prefix | Invalidation và eviction có giới hạn |
| Object storage | Bucket/prefix riêng | Policy, versioning và lifecycle |
| Container | Container/network riêng | Port, volume và resource quota |
| Kubernetes | Namespace riêng | RBAC, quota, network policy |
| Service endpoint | URL hoặc route riêng | DNS, certificate và routing |
| Secret | Secret scope theo job | Không tái sử dụng credential rộng |
| Telemetry | Label session/run có cardinality kiểm soát | Truy vấn và retention |

Nếu backend không hỗ trợ namespace, có thể cần instance riêng hoặc một lớp adapter bảo đảm tên tài nguyên không va chạm. Không giả định prefix là isolation đủ mạnh nếu một thao tác flush hoặc wildcard delete có thể tác động ngoài prefix.

## 6. Database và dữ liệu riêng cho từng phiên

Các lựa chọn thường gặp:

### 6.1. Database riêng

Tạo database mới cho mỗi session giúp cô lập schema, transaction và migration. Đổi lại, provision có thể chậm và tốn quota. Phù hợp với test cần thay đổi cấu trúc hoặc kiểm tra recovery ở cấp database.

### 6.2. Schema riêng

Một database có thể chứa nhiều schema theo session. Cách này nhẹ hơn nhưng cần bảo đảm mọi query, migration và connection đều dùng đúng schema. Một connection pool dùng chung với search path không được quản lý cẩn thận có thể truy cập nhầm schema.

### 6.3. Tenant hoặc partition riêng

Nếu ứng dụng hỗ trợ multi-tenant, có thể gắn tenant ID riêng vào mọi record và request. Cần kiểm tra tenant isolation ở tầng ứng dụng, database policy và background worker. Một query quên điều kiện tenant có thể làm lộ hoặc thay đổi dữ liệu phiên khác.

### 6.4. Seed data xác định

Seed data nên:

- Có ID ổn định trong phạm vi session.
- Có quan hệ tham chiếu hợp lệ.
- Được tạo bằng migration/fixture version hóa.
- Có số lượng và phân bố đủ cho kịch bản.
- Có thể kiểm tra checksum hoặc invariant sau seed.
- Không phụ thuộc dữ liệu còn lại từ lần chạy trước.

Không dùng dữ liệu production chứa thông tin cá nhân trực tiếp trong môi trường tạm. Dùng dữ liệu tổng hợp hoặc dữ liệu đã được xử lý theo chính sách bảo mật.

## 7. Dữ liệu có thể tái lập

Một test cần có thể chạy lại với cùng điều kiện để phân biệt thay đổi của hệ thống với thay đổi của input.

Các yếu tố nên cố định hoặc ghi lại:

- Fixture version.
- Seed random number generator.
- Clock hoặc thời điểm logic.
- Operation IDs và idempotency keys.
- Workload profile và operation mix.
- Số lượng record/message.
- Schema version và migration state.
- Phiên bản dependency và image digest.

Nếu test cần dữ liệu ngẫu nhiên để khám phá nhiều trạng thái, lưu seed và input đã sinh. Khi phát hiện lỗi, có thể tái hiện bằng cùng seed trước khi mở rộng phạm vi fuzzing.

### 7.1. Dùng seed có kiểm soát

Một cách đơn giản là tạo seed từ session ID hoặc cấu hình test, rồi ghi seed vào report. Không tạo seed mới trong từng helper nếu test cần cùng một bộ dữ liệu. Khi cần nhiều dataset, tạo seed con có tên và vai trò rõ ràng.

### 7.2. Tránh phụ thuộc thứ tự test

Mỗi test nên tự tạo fixture hoặc nhận fixture có trạng thái đã xác định. Không dựa vào việc test trước đó đã chạy để tạo record, warm cache hoặc mở queue. Nếu suite chia sẻ môi trường, reset hoặc namespace phải được thực hiện trước mỗi test.

### 7.3. Kiểm tra seed trước khi chạy

Sau khi nạp dữ liệu, kiểm tra số lượng, quan hệ và invariant. Nếu seed không hoàn tất, dừng test. Không để test chạy trên dataset một phần rồi diễn giải lỗi seed thành lỗi ứng dụng.

## 8. Dữ liệu lớn và snapshot

Một số reliability test cần dữ liệu đủ lớn để bộc lộ vấn đề về index, compaction, backup, restore hoặc replication. Có thể dùng:

- Dataset tổng hợp được sinh theo seed.
- Snapshot chuẩn đã kiểm tra checksum.
- Template database được clone theo copy-on-write nếu nền tảng hỗ trợ.
- Object fixture có version và manifest.
- Log/message stream giả lập có sequence xác định.

Snapshot giúp giảm thời gian seed nhưng cần quản lý version, dung lượng và freshness. Không để nhiều phiên ghi lên cùng snapshot hoặc volume dùng chung nếu thao tác có thể thay đổi nội dung gốc.

### 8.1. Clone và copy-on-write

Clone nhanh có thể chia sẻ block ban đầu rồi tách khi ghi. Kiểm tra semantics của nền tảng: thao tác cleanup clone không được xóa snapshot gốc; quota phải tính cả phần dữ liệu copy-on-write tăng thêm.

### 8.2. Manifest dữ liệu

Mỗi dataset nên có manifest ghi schema version, record count, object count, checksum, seed, thời điểm tạo và mục đích. Test xác minh manifest trước khi chạy và ghi lại manifest ID trong report.

## 9. Tách queue, topic và consumer group

Message broker dễ gây nhiễm chéo nếu các phiên dùng chung topic hoặc consumer group mà không có routing rõ ràng.

Các phương án:

- Topic riêng cho session.
- Queue riêng hoặc routing key riêng.
- Header session ID và consumer filter có kiểm tra.
- Consumer group riêng để offset không bị chia sẻ.
- Prefix cho dead-letter queue và retry queue.

Topic riêng giúp isolation mạnh nhưng có thể tạo nhiều metadata và tiêu tốn quota. Dùng chung topic với session header nhẹ hơn nhưng mọi producer/consumer phải tuân thủ filter; một consumer quên filter có thể đọc message của phiên khác.

### 9.1. Đối soát message

Gắn message ID, session ID và sequence. Sau test, xác minh số message accepted, processed, retried, dead-lettered và pending. Không chỉ kiểm tra queue depth bằng zero vì message có thể đã bị đọc hoặc bị mất.

### 9.2. Cleanup consumer

Dừng consumer, đợi xử lý hoặc trả lại in-flight message theo semantics, rồi mới xóa queue/topic nếu được phép. Không xóa topic đang được phiên khác sử dụng hoặc khi evidence chưa được xuất.

## 10. Cache và key namespace riêng

Cache dùng chung có thể khiến test đọc dữ liệu của session khác hoặc flush key ngoài phạm vi. Dùng namespace/prefix có session ID:

~~~text
reliability:<session-id>:inventory:<sku>
reliability:<session-id>:config:<name>
reliability:<session-id>:idempotency:<operation-id>
~~~

Cần bảo đảm:

- Mọi read/write/invalidate đều dùng namespace.
- Pattern delete không vượt phạm vi session.
- TTL và freshness metadata được giữ đúng.
- Cache warm-up chỉ nạp dữ liệu của session.
- Test stampede không tạo tải không giới hạn lên shared backend.
- Cleanup không xóa key của session khác.

Prefix giúp phân loại key nhưng không phải ranh giới bảo mật. Nếu cache ACL hỗ trợ, cấp quyền theo namespace hoặc credential riêng.

## 11. Tạo môi trường bằng container

Container phù hợp với dependency có thể khởi chạy nhanh như database, broker, cache, object store giả lập hoặc service stub. Một fixture có thể sở hữu nhiều container và network riêng:

~~~java
try (ReliabilityEnvironment env = ReliabilityEnvironment.start(sessionId)) {
    env.database().seed(dataset);
    env.broker().createSessionQueues(sessionId);
    env.cache().useNamespace(sessionId);

    runReliabilityScenarios(env);
}
~~~

ReliabilityEnvironment là abstraction do dự án định nghĩa, không phải API có sẵn trong Java. Nó nên triển khai AutoCloseable, đăng ký từng tài nguyên ngay sau khi tạo và thu hồi theo thứ tự ngược. Nếu startup thất bại giữa chừng, factory phải đóng những resource đã tạo.

### 11.1. Pin image và cấu hình

Dùng image version hoặc digest xác định thay vì tag trôi nổi. Ghi lại:

- Image name và digest.
- CPU/memory limit.
- Environment variables không nhạy cảm.
- Port và network mapping.
- Volume mount.
- Health/readiness condition.
- Phiên bản schema và fixture.

Nếu image thay đổi giữa hai lần chạy, kết quả không còn so sánh trực tiếp được.

### 11.2. Giới hạn tài nguyên

Container tạm vẫn dùng CPU, memory, disk và network của worker hoặc host. Đặt quota để một session stress test không làm các session khác mất ổn định. Ghi rõ khi giới hạn container khác cấu hình production vì điều đó ảnh hưởng diễn giải kết quả.

## 12. Môi trường tạm trên Kubernetes

Namespace theo session có thể gom deployment, service, config map, secret, job và network policy của một lần chạy.

Ví dụ manifest minh họa:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: reliability-run-48271
  labels:
    app.kubernetes.io/part-of: reliability-test
    test-session: run-48271
  annotations:
    cleanup-after: "2026-12-10T08:00:00Z"
~~~

Tên namespace thực tế cần tuân theo giới hạn của cluster và được sinh từ session ID đã chuẩn hóa. Annotation thời gian chỉ là metadata; cần controller hoặc janitor thực sự đọc và thu hồi resource hết hạn.

### 12.1. ResourceQuota và LimitRange

Mỗi namespace nên có quota CPU, memory, pod, PVC và các resource cần thiết. LimitRange đặt giới hạn mặc định cho container. Điều này bảo vệ cluster khỏi một test vô tình tạo quá nhiều workload.

### 12.2. NetworkPolicy

Nếu test cần fault injection ở network, chỉ áp dụng policy cho namespace hoặc pod thuộc session. Xác minh policy không ảnh hưởng service dùng chung hoặc namespace khác. Một lỗi cấu hình selector có thể mở rộng blast radius ngoài dự kiến.

### 12.3. RBAC

Service account của test chỉ nên có quyền trên namespace và resource cần thiết. Tránh cấp quyền cluster-admin chỉ để tạo hoặc xóa một môi trường tạm.

## 13. Dữ liệu và môi trường trong CI pipeline

Pipeline nên thể hiện vòng đời rõ ràng thay vì để mỗi test script tự đoán resource đã tồn tại chưa.

Một pipeline khái niệm:

~~~yaml
jobs:
  reliability-test:
    runs-on: linux
    strategy:
      matrix:
        shard: [1, 2, 3]
    steps:
      - name: Create session identity
        run: ./ci/session-create.sh
      - name: Provision isolated environment
        run: ./ci/environment-up.sh
      - name: Wait for readiness
        run: ./ci/environment-wait.sh
      - name: Seed session data
        run: ./ci/seed-data.sh
      - name: Run reliability tests
        run: ./ci/run-reliability-tests.sh
      - name: Collect evidence
        if: always()
        run: ./ci/collect-evidence.sh
      - name: Cleanup environment
        if: always()
        run: ./ci/environment-down.sh
~~~

Đây là ví dụ cấu trúc pipeline; cú pháp và điều kiện thực thi cần điều chỉnh theo CI provider. Điểm quan trọng là evidence và cleanup chạy cả khi test fail, timeout hoặc bị cancel trong phạm vi mà runner còn thực thi được.

### 13.1. Truyền session metadata

Session ID, namespace, dataset version và endpoint được tạo ở bước provision phải được truyền qua output hoặc artifact có kiểm soát. Không để bước seed và bước test tự tính tên namespace khác nhau.

### 13.2. Bảo đảm cleanup trong mọi kết quả

Dùng cơ chế finally/always của CI để chạy collect và cleanup. Nếu runner bị kill hoặc host mất điện, bước cleanup có thể không chạy; TTL và janitor độc lập vẫn cần thiết.

### 13.3. Phân biệt test retry và job retry

Retry một test trong cùng môi trường có thể kế thừa state lỗi. Retry toàn job nên tạo attempt ID mới hoặc xác minh môi trường đã reset hoàn toàn. Ghi attempt để report không gộp kết quả từ nhiều trạng thái khác nhau.

## 14. Chạy song song mà không nhiễm chéo

Khi CI chạy matrix hoặc shard song song, mỗi session cần tài nguyên riêng hoặc một cơ chế chia sẻ có kiểm soát.

Kiểm tra các điểm:

- Namespace, schema, queue và cache prefix không trùng.
- Port binding không collision.
- File tạm nằm trong thư mục riêng.
- Consumer group và offset riêng.
- Test data ID có session scope.
- Cleanup chỉ xóa resource có owner/session label trùng.
- Fault injection chỉ tác động target đã định danh.
- Telemetry có session label nhưng không gây cardinality không giới hạn.

### 14.1. Shared dependency có giới hạn

Có thể dùng chung database server hoặc broker cluster để tiết kiệm chi phí, nhưng mỗi phiên cần schema/queue/credential riêng và quota. Nếu test cố ý kiểm tra capacity của shared dependency, phải điều phối tải tổng giữa các phiên để biết chính xác offered load.

### 14.2. Không dùng reset toàn cục trong test song song

Lệnh flush cache, truncate database, purge queue hoặc reset cluster có thể phá phiên khác. Trong môi trường song song, ưu tiên xóa theo namespace/session. Nếu chỉ có thể reset toàn cục, test cần chạy trong môi trường độc quyền hoặc được scheduler khóa độc quyền.

### 14.3. Kiểm tra collision có chủ đích

Chạy nhiều session với cùng test suite và xác minh không có resource name trùng, record bị đọc chéo hoặc cleanup sai. Một test isolation có thể tạo hai session cùng lúc và kiểm tra rằng mỗi session chỉ nhìn thấy dữ liệu của mình.

## 15. Tạo fixture và dữ liệu có vòng đời rõ

Fixture nên đóng gói:

- Tài nguyên mà test sở hữu.
- Dữ liệu seed và ID.
- Dependency client.
- Fault controller.
- Telemetry context.
- Cleanup action.

Fixture cần cung cấp API để test không phải tự xây dựng tên resource và tự nhớ từng bước thu hồi.

Ví dụ giao diện:

~~~java
public interface SessionFixture extends AutoCloseable {
    String sessionId();
    DatabaseHandle database();
    QueueHandle queue();
    CacheHandle cache();
    FaultController faults();
    EvidenceCollector evidence();
}
~~~

Interface trên là hợp đồng minh họa. Triển khai cần quy định rõ thread safety, quyền sở hữu resource và exception behavior của close.

### 15.1. Đăng ký resource ngay sau khi tạo

Nếu fixture tạo database thành công nhưng broker khởi động lỗi, database phải được thu hồi. Không đợi đến cuối setup mới đăng ký tất cả tài nguyên. Mỗi factory cũng phải tự cleanup nếu nó tạo resource một phần rồi ném lỗi trước khi trả handle.

### 15.2. Cleanup theo thứ tự phụ thuộc

Thường cần dừng traffic và worker trước, gỡ fault, thu thập evidence, đóng client, rồi mới xóa database/queue/container/network. Thứ tự thật phụ thuộc dependency graph và chính sách retention.

### 15.3. Cleanup idempotent

Cleanup có thể được gọi sau timeout hoặc retry. Nó nên kiểm tra resource còn tồn tại và chỉ tác động tài nguyên thuộc session. Gọi cleanup lần hai không được xóa resource khác hoặc làm hỏng kết quả đã thu thập.

## 16. TTL và thu hồi tài nguyên mồ côi

Không thể bảo đảm cleanup trong mọi tình huống. Runner có thể bị kill, job bị cancel, network mất hoặc host crash. Môi trường tạm cần cơ chế thu hồi độc lập:

- Gắn owner, session ID, creation time và expires-at vào resource.
- TTL cho namespace, database, bucket, queue và container.
- Scheduled janitor tìm resource hết hạn.
- Lease gia hạn khi session còn hoạt động.
- Giới hạn tuổi tối đa dù heartbeat vẫn còn.
- Audit log trước khi xóa.
- Cơ chế quarantine nếu không xác định được owner.

Không xóa resource chỉ vì tên có chữ temp. Janitor phải xác minh label, owner, expiration và phạm vi. Resource không rõ nguồn gốc cần được báo cáo hoặc quarantine thay vì xóa tùy tiện.

### 16.1. TTL và lease khác nhau

TTL là thời hạn sau đó resource được xem là hết hạn. Lease thể hiện quyền sử dụng được gia hạn định kỳ. Một session đang chạy có thể gia hạn lease; nếu runner chết, lease hết và janitor thu hồi. Vẫn cần max lifetime để tránh session bị treo giữ tài nguyên mãi.

### 16.2. Janitor phải an toàn

Janitor nên:

1. Liệt kê resource theo label/index được quản lý.
2. Kiểm tra owner và expiration.
3. Kiểm tra session còn heartbeat hoặc lease hợp lệ không.
4. Đưa resource vào trạng thái cleanup/quarantine.
5. Thu hồi theo thứ tự phụ thuộc.
6. Ghi kết quả và lỗi.
7. Xác minh resource không còn tồn tại.

Nên có chế độ dry-run và metric số resource được tìm thấy, xóa thành công, lỗi hoặc bỏ qua.

## 17. Bảo mật dữ liệu và credential trong môi trường tạm

Môi trường tạm không có nghĩa là môi trường không cần bảo vệ. Nó có thể chứa dữ liệu test nhạy cảm, token, certificate hoặc kết quả mô phỏng production.

Nguyên tắc:

- Ưu tiên dữ liệu tổng hợp hoặc đã được khử nhận dạng.
- Không đưa secret vào image, repository, command line hoặc test report.
- Cấp credential riêng theo session hoặc job khi nền tảng hỗ trợ.
- Dùng quyền tối thiểu và thời hạn ngắn.
- Hạn chế network egress và truy cập giữa namespace.
- Che dữ liệu nhạy cảm trong log, trace và artifact.
- Xóa hoặc hết hạn dữ liệu theo retention đã định.
- Không dùng snapshot production nếu chưa có phê duyệt và xử lý dữ liệu phù hợp.

### 17.1. Secret rotation và session

Nếu test kiểm tra rotation, tạo secret riêng cho session và ghi version/ID thay vì giá trị. Khi cleanup, thu hồi credential. Không dùng một secret dùng chung cho mọi shard nếu test có thể làm lộ hoặc thay đổi nó.

### 17.2. Artifact retention

Evidence cần được giữ đủ lâu để điều tra nhưng không vô thời hạn. Xác định retention theo loại artifact, loại bỏ payload không cần thiết và bảo vệ quyền đọc report.

## 18. Kiểm thử reliability trong môi trường tạm

Môi trường theo phiên có thể hỗ trợ các bài test:

| Kịch bản | Tài nguyên/dữ liệu cần cô lập | Bằng chứng cần giữ |
|---|---|---|
| Dependency timeout | Stub/proxy và operation IDs riêng | Timeout, retry, recovery trace |
| Failover database | Cluster hoặc replica sandbox | Role transition, watermark, reconciliation |
| Queue backlog | Queue/topic và message IDs riêng | Ingress, completion, oldest age, drain time |
| Cache loss | Namespace/cache node và dataset riêng | Miss, rebuild, version, invariant |
| Overload | Quota và workload session riêng | Offered/achieved load, SLI, resource usage |
| Long-running soak | Dataset và telemetry session riêng | Memory, queue, disk và trend theo thời gian |
| Data consistency | Tenant/schema và transaction IDs riêng | Version, read/write order, invariant |
| Recovery/restore | Backup và target cô lập | Backup ID, RPO, integrity và RTO |
| Process restart | Container/pod và checkpoint riêng | Startup/readiness, replay, duplicate check |

Một bài test có thể dùng chung môi trường tạm cho nhiều fault liên tiếp nếu thứ tự và reset được định nghĩa. Nếu fault trước làm thay đổi trạng thái của fault sau, cần checkpoint hoặc tạo môi trường mới.

## 19. Đo thời gian và chi phí của môi trường tạm

Môi trường tạm cần đủ nhanh để CI sử dụng thường xuyên nhưng không được tối ưu đến mức làm giảm độ tin cậy của phép thử.

Đo:

- Provision duration theo loại resource.
- Readiness duration.
- Seed duration và data volume.
- Test execution time.
- Evidence collection time.
- Cleanup duration.
- Resource-hours và chi phí theo session.
- Số resource mồ côi.
- Tỷ lệ provision/cleanup failure.
- Thời gian chờ quota hoặc scheduler.

Nếu provision chiếm phần lớn thời gian, xem xét snapshot/clone hoặc tái sử dụng một nền tảng worker. Tuy nhiên, tái sử dụng chỉ an toàn khi state được reset hoặc namespace tách biệt và có bằng chứng isolation.

### 19.1. Giới hạn quota

Đặt quota tổng cho số session chạy đồng thời, CPU, memory, database, storage và network. Một suite stress test không nên chiếm hết tài nguyên của các test khác. Khi quota hết, scheduler nên chờ hoặc từ chối có thông báo thay vì tạo môi trường thiếu tài nguyên rồi cho test chạy.

### 19.2. Cân bằng tốc độ và tính cô lập

Có thể dùng shared control plane hoặc shared cluster nhưng tạo namespace/schema/queue riêng. Với test phá hoại hoặc failover, dùng sandbox độc quyền. Mức cô lập phải được chọn theo blast radius, không chỉ theo chi phí provision.

## 20. Ví dụ: hai phiên CI chạy song song

Giả sử pipeline chạy hai shard cùng một suite reliability:

- Session A: reliability-run-48271-shard-01.
- Session B: reliability-run-48271-shard-02.

Mỗi session tạo namespace Kubernetes riêng, database schema riêng, queue riêng và cache prefix riêng. Cả hai dùng chung database server và broker cluster nhưng có credential, quota và label tách biệt.

### 20.1. Seed

Session A tạo order IDs theo prefix A và seed 500 order. Session B tạo prefix B và seed 500 order. Mỗi message mang session ID và sequence riêng. Test assertion chỉ truy vấn ID thuộc session của nó.

### 20.2. Fault injection

Session A làm chậm payment stub trong namespace A. Session B restart consumer thuộc queue B. Proxy và fault controller phải xác minh target session trước khi áp dụng rule.

### 20.3. Cleanup

Session A hoàn tất trước và cleanup namespace/schema/queue/cache prefix A. Session B vẫn chạy và phải tiếp tục đọc, ghi và xử lý message bình thường. Janitor không được coi resource B là mồ côi chỉ vì parent CI run đã có một shard hoàn tất.

### 20.4. Tiêu chí đạt

- Không có ID, queue, cache key hoặc namespace trùng.
- Fault của A không ảnh hưởng B.
- Cleanup A không xóa resource B.
- Cả hai report có thể truy về đúng session và dataset.
- Sau khi cả hai kết thúc, không còn resource tạm ngoài retention policy.

## 21. Ví dụ: chạy lại một phiên thất bại

Một test failover thất bại sau khi đã tạo namespace, database và queue nhưng trước khi hoàn tất seed. CI runner bị timeout.

Quy trình retry:

1. Parent run giữ nguyên để liên kết lịch sử.
2. Attempt mới nhận session/attempt ID riêng.
3. Pipeline kiểm tra trạng thái attempt cũ và không tái sử dụng tài nguyên không rõ trạng thái.
4. Janitor hoặc cleanup job thu hồi resource cũ theo owner/TTL.
5. Attempt mới provision môi trường sạch.
6. Seed cùng dataset version và seed number nếu cần tái hiện.
7. Chạy lại test và lưu evidence riêng.

Nếu mục tiêu là tái hiện trạng thái lỗi cũ, snapshot hoặc checkpoint cần được lưu có kiểm soát trước cleanup. Không tái sử dụng một môi trường nửa hoàn tất chỉ để tiết kiệm thời gian nếu không chứng minh được trạng thái của nó.

## 22. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng tên database/queue cố định | Session chạy song song ghi đè nhau | Tạo namespace theo session ID |
| Dùng dữ liệu còn lại từ lần trước | Test phụ thuộc thứ tự và trở nên flaky | Seed xác định và xác minh trước test |
| Chỉ prefix cache key nhưng flush toàn cục | Xóa cache của session khác | Cleanup theo namespace hoặc chạy độc quyền |
| Chia sẻ consumer group | Offset và message bị đọc chéo | Consumer group riêng |
| Cleanup bằng wildcard rộng | Xóa nhầm tài nguyên khác | Kiểm tra owner/session label trước xóa |
| Không có TTL | Resource mồ côi tích tụ | Lease, TTL và janitor |
| Retry job dùng lại môi trường dở dang | Trạng thái cũ làm sai kết quả | Attempt ID mới hoặc reset có xác minh |
| Warm-up không giới hạn | Shared dependency bị quá tải | Quota và bounded concurrency |
| Secret dùng chung cho mọi shard | Rủi ro truy cập chéo | Credential riêng, quyền tối thiểu |
| Evidence chỉ lưu ở worker | Mất bằng chứng khi cleanup | Upload evidence trước khi thu hồi |
| Chỉ test isolation, không test shared capacity | Bỏ sót tranh chấp tài nguyên thật | Có bài test chia sẻ được điều phối riêng |
| Tái sử dụng môi trường mà không reset | Nhiễm state giữa các suite | Reset có kiểm chứng hoặc provision mới |

## 23. Checklist trước khi kết luận

- [ ] Đơn vị cô lập được xác định: test, suite, job, session hay environment.
- [ ] Mỗi session có ID duy nhất và attempt ID khi retry.
- [ ] Tất cả resource có owner/session metadata.
- [ ] Database/schema/tenant và dữ liệu được cô lập.
- [ ] Queue/topic/consumer group có phạm vi riêng.
- [ ] Cache namespace và cleanup không tác động session khác.
- [ ] Dataset có version, seed, manifest và invariant check.
- [ ] Container/image/dependency được pin phiên bản.
- [ ] Namespace có quota, RBAC và network policy phù hợp.
- [ ] Pipeline có bước provision, readiness, seed, test, evidence và cleanup.
- [ ] Chạy song song không gây collision hoặc cross-session read/write.
- [ ] Fault injection được giới hạn đúng target.
- [ ] Cleanup idempotent, theo thứ tự và chỉ xóa resource sở hữu.
- [ ] TTL/lease/janitor xử lý được runner crash và job cancellation.
- [ ] Secret, dữ liệu và artifact tuân theo retention/security policy.
- [ ] Evidence được lưu trước cleanup và truy về đúng session.
- [ ] Đã thử retry, partial provision failure và cleanup failure.
- [ ] Đã có bài test riêng cho dependency dùng chung khi cần đánh giá capacity.

Môi trường tạm và dữ liệu riêng giúp mỗi phiên reliability test có trạng thái đầu vào xác định, phạm vi fault rõ và bằng chứng có thể truy vết. Để đạt điều đó, session cần định danh duy nhất, tài nguyên được cô lập theo rủi ro, dữ liệu được seed có kiểm soát và pipeline quản lý trọn vòng đời từ provision đến cleanup. Chạy song song chỉ an toàn khi mọi thao tác đọc, ghi, fault injection và thu hồi đều tôn trọng session boundary. TTL, lease và janitor xử lý các trường hợp runner không thể cleanup; evidence phải được lưu trước khi xóa môi trường. Khi những điều kiện này được kiểm chứng, CI có thể chạy nhiều kịch bản độ tin cậy độc lập mà không làm nhiễu kết quả hoặc để lại tài nguyên ngoài kiểm soát.
