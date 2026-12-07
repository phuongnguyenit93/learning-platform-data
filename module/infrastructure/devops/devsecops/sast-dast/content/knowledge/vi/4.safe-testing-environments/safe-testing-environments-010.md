# Khôi phục dữ liệu, dọn tài khoản và trả môi trường về trạng thái ban đầu

## Mục tiêu bài học

Trong DevSecOps, một phiên kiểm thử bảo mật chỉ thực sự kết thúc khi hệ thống đã được **đưa về trạng thái vận hành được chấp nhận**, dữ liệu và tài khoản thử nghiệm được xử lý đúng, các tác vụ quét dừng hẳn và người phụ trách xác nhận kết quả. Một báo cáo ZAP hoàn tất không đồng nghĩa ứng dụng staging đã sạch: scanner có thể tạo session, yêu cầu giao dịch, file upload, hàng đợi hoặc dữ liệu tạm. Ngay cả khi chỉ chạy SAST với Semgrep hoặc CodeQL, pipeline vẫn có thể để lại workspace, artifact và thông tin nhạy cảm cần quản lý.

Đối với module **DEVSECOPS_SAST_DAST**, cần phân biệt: **SAST** phân tích mã nguồn hoặc biểu diễn trung gian, thường không thay đổi dữ liệu của ứng dụng đang chạy; **DAST** gửi yêu cầu tới ứng dụng thực thi, có thể tạo trạng thái mới hoặc kích hoạt tác động không mong muốn. Việc đọc và xác minh phát hiện, xử lý cảnh báo sai, rồi đưa Semgrep, CodeQL, ZAP vào CI/CD phải đi cùng một quy trình kết thúc kiểm thử an toàn và có thể kiểm chứng.

Sau bài học, bạn có thể:

1. Xác định **trạng thái gốc (baseline)** cần phục hồi và các tài nguyên bị tác động bởi một phiên SAST/DAST.
2. Chọn giữa **khôi phục bản sao/snapshot**, **xóa có chọn lọc dữ liệu test** và **tạo mới môi trường tạm** theo mức độ cô lập và loại dữ liệu.
3. Thu hồi tài khoản, session, token, secret và quyền truy cập được cấp riêng cho kiểm thử, đồng thời tránh vô hiệu hóa tài khoản dùng chung.
4. Xử lý các tác động ngoài database như email, queue, webhook, object storage, cache, search index và dịch vụ bên thứ ba.
5. Kiểm chứng môi trường sạch bằng bằng chứng trước/sau, báo cáo tồn đọng và đưa bước dọn dẹp vào CI/CD.

## 1. “Trạng thái ban đầu” nghĩa là gì?

Trong một môi trường kiểm thử bảo mật, **trạng thái ban đầu** không chỉ là nội dung một bảng database. Nó là tập hợp trạng thái có liên quan đến hoạt động của hệ thống tại thời điểm được thống nhất **trước khi kiểm thử**:

| Nhóm trạng thái | Ví dụ cần kiểm tra | Sai lầm dễ mắc |
| --- | --- | --- |
| **Dữ liệu nghiệp vụ** | Đơn hàng, giao dịch thử, người dùng, file đính kèm, trạng thái phê duyệt | Chỉ xóa bảng đơn hàng nhưng bỏ quên payment/refund hoặc dữ liệu liên quan |
| **Danh tính và phiên** | Tài khoản test, role, nhóm quyền, session, access/refresh token, API key | Xóa user nhưng token hoặc service account vẫn còn hiệu lực |
| **Tài nguyên ứng dụng** | File object storage, cache, index tìm kiếm, job đang chạy, hàng đợi | Database được restore nhưng worker tiếp tục phát sự kiện từ queue |
| **Cấu hình và bảo vệ** | Feature flag, WAF/rate limit, firewall allowlist, logging, proxy/agent test | Quên bật lại chế độ bảo vệ hoặc bỏ quên ngoại lệ IP |
| **Hạ tầng và dịch vụ** | Container, namespace, tài nguyên cloud, endpoint callback, DNS test | Môi trường test vẫn tiêu thụ tài nguyên hoặc trỏ sang hệ thống thật |
| **Bằng chứng kiểm thử** | Run ID, commit/build, scan report, finding, audit log, hồ sơ cleanup | Xóa toàn bộ log cùng dữ liệu test, mất khả năng truy vết |

**Không nhất thiết phải trở về trạng thái giống từng byte.** Trong một môi trường staging dùng chung, dữ liệu hợp lệ có thể tiếp tục thay đổi vì nhóm phát triển khác đang làm việc. Mục tiêu là phục hồi một **baseline được định nghĩa và chấp thuận**, giữ lại các thay đổi hợp lệ, loại bỏ tác động do kiểm thử tạo ra và ghi rõ ngoại lệ còn tồn tại.

Ví dụ: trước khi quét DAST, staging có 100 đơn hàng hợp lệ. Scanner tạo thêm 12 đơn hàng đánh dấu thuộc run `SEC-042`. Trong lúc kiểm thử, nhóm QA khác hợp lệ tạo thêm 3 đơn hàng. Nếu restore toàn bộ database về snapshot cũ, 3 đơn hàng của QA sẽ bị mất. Trên môi trường dùng chung, xóa **đúng 12 đơn hàng do run tạo ra** (sau khi xác minh quan hệ dữ liệu và quyền xóa) thường phù hợp hơn khôi phục toàn bộ. Ngược lại, một môi trường ephemeral dùng riêng cho run có thể được hủy và tạo mới sau khi lưu đủ bằng chứng.

### 1.1. Định nghĩa trạng thái “đã hoàn tất”

Đợt kiểm thử có thể chuyển sang trạng thái **CLEANUP_VERIFIED** khi:

- Các job, spider, active scan, proxy/agent tạo lưu lượng, scheduled job và tác vụ nền do đợt test khởi tạo đã dừng.
- Dữ liệu thử nghiệm được xóa/khôi phục/giữ lại theo quyết định có kiểm soát, không còn thao tác ngoại vi chưa xử lý.
- Tài khoản và credential tạm đã bị thu hồi hoặc vô hiệu hóa; tài khoản dùng chung và dịch vụ hợp lệ không bị ảnh hưởng.
- Cấu hình runtime và bảo vệ trở về baseline đã ghi nhận hoặc có ngoại lệ được chấp nhận.
- Người phụ trách đã đối chiếu bằng chứng, chạy smoke test và xác nhận những tồn đọng, nếu có.
- Scan report và audit evidence cần thiết vẫn được lưu theo chính sách, với secret và dữ liệu nhạy cảm đã được che hoặc loại bỏ.

Nếu một điều kiện chưa đạt, ghi **CLEANUP_PENDING** hoặc **CLEANUP_FAILED** kèm owner, mức ảnh hưởng và bước xử lý. Đừng đánh dấu “đã khôi phục” chỉ vì lệnh cleanup trả mã thoát 0.

## 2. Phân tích tác động của SAST và DAST trước khi dọn dẹp

Tác động khác nhau theo kỹ thuật và cấu hình:

| Hoạt động | Những thứ có thể để lại | Cần xử lý sau kiểm thử |
| --- | --- | --- |
| **Semgrep SAST** | Artifact JSON/SARIF, log, cache, workspace, đường dẫn hoặc đoạn mã nhạy cảm | Lưu report cần thiết, hạn chế quyền xem, dọn workspace/cache theo chính sách runner |
| **CodeQL SAST** | CodeQL database, build/extraction output, dependency và artifact phân tích | Lưu kết quả theo commit, dọn database trung gian, kiểm tra quyền và nơi lưu source |
| **ZAP passive/baseline** | History, session, dữ liệu xác thực, traffic do spider/bộ import API tạo ra | Xác minh các request đã tạo; xóa session và artifact nhạy cảm; kiểm tra dữ liệu ứng dụng |
| **ZAP active scan** | Dữ liệu tạo/sửa/xóa, lỗi tạm, session, request vào endpoint nhạy cảm, tài nguyên bị tiêu thụ | Rà soát thay đổi dữ liệu và cấu hình; xử lý side effect, so sánh baseline, smoke test |
| **Test thủ công theo vai trò** | Tài khoản, role, order ID, access token, file thử, thay đổi trạng thái | Hủy quyền/token, dọn đúng record và liên kết, xác minh phân quyền |
| **IAST/agent test nếu được dùng** | Agent/instrumentation, log runtime, cấu hình gắn agent | Gỡ agent theo quy trình, khôi phục cấu hình, kiểm tra sức khỏe ứng dụng |

**DAST passive scanning** chỉ phân tích lưu lượng đã quan sát, nhưng **spider, browser automation hoặc test script tạo ra lưu lượng đó** vẫn có thể tác động đến ứng dụng. Vì vậy không thể lấy nhãn “baseline/passive” làm bằng chứng rằng chẳng có gì cần khôi phục.

Hồ sơ trước đợt kiểm thử nên chỉ rõ từng kỹ thuật sẽ chạy, dữ liệu có thể tạo ra và cách hoàn nguyên dự kiến. Khâu cleanup là một phần của kế hoạch kiểm thử, không phải việc phát sinh sau khi công cụ dừng.

## 3. Chuẩn bị khả năng phục hồi từ trước lúc quét

### 3.1. Ghi baseline có thể so sánh

Với một đợt DAST hoặc kiểm thử phân quyền, trước lúc gửi request nên thu thập tối thiểu:

1. **Định danh môi trường:** tên môi trường, service, build ID, commit, vùng hạ tầng và feature flags quan trọng.
2. **Phạm vi dữ liệu:** database/schema, các tenant test, object storage prefix, queue/topic, index và cache namespace liên quan.
3. **Danh tính:** tài khoản test, role và hạn hiệu lực; không lưu mật khẩu, token hoặc khóa bí mật trực tiếp trong báo cáo.
4. **Điểm khôi phục:** snapshot/backup phù hợp, thời điểm tạo, vị trí lưu, khả năng phục hồi và chủ sở hữu; lưu ý hệ thống có nhiều datastore cần tính nhất quán.
5. **Dấu vết trước test:** số lượng bản ghi theo tenant, trạng thái đơn hàng/giao dịch test, danh sách tài nguyên hoặc checksum của tập dữ liệu được phép ghi nhận.
6. **Điều kiện vận hành:** health check, tỷ lệ lỗi, latency cơ sở, job đang chạy và người có quyền dừng.

Không cần xuất toàn bộ dữ liệu thật để chứng minh baseline. Có thể dùng **metadata có phạm vi** như record count theo tenant giả, checksum của fixture, phiên bản migration và trạng thái feature flag, với quyền đọc đã được cho phép.

### 3.2. Tạo định danh riêng cho mỗi phiên test

Mỗi run nên có ID không trùng, ví dụ `SEC-042`. Dữ liệu do run tạo ra nên gắn **run_id**, **tenant test**, **resource tag**, hoặc prefix riêng để nhận diện chính xác trong bước cleanup.

~~~yaml
# Manifest minh họa, không phải cấu hình Semgrep, CodeQL hay ZAP.
test_run:
  id: "SEC-042"
  environment: "staging-isolated"
  build: "B-101"
  owner: "AppSec team"
  started_at: "2026-12-15T20:00:00+07:00"
  allowed_tenant: "tenant-sec-042"
  resources:
    database_schema: "sec_test_042"
    object_prefix: "security-tests/SEC-042/"
    cache_namespace: "sec-test-042"
    accounts: ["buyer-sec-042-a", "buyer-sec-042-b"]
  restore_strategy: "remove test-owned resources after evidence capture"
  backup_reference: "BACKUP-EXAMPLE-042"
  cleanup_owner: "Staging operations"
~~~

Đây là **manifest minh họa**, không có nghĩa mọi ứng dụng đều hỗ trợ tách schema hay gắn tag lên bản ghi. Khi không có cơ chế phân biệt dữ liệu test với dữ liệu hợp lệ, **không chạy lệnh xóa diện rộng** dựa trên suy đoán. Cần trao đổi với chủ dữ liệu để chọn phép khôi phục phù hợp.

### 3.3. Lựa chọn môi trường theo khả năng phục hồi

Ưu tiên theo thứ tự khả thi:

1. **Môi trường tạm, dùng riêng (ephemeral):** cấp phát theo run, dùng dữ liệu tổng hợp, có thể hủy cả namespace/tài nguyên sau khi thu evidence. Hạn chế side effect ra ngoài môi trường.
2. **Staging tách riêng cho security testing:** có snapshot/backup, fixture reset được, mock email/payment và tài khoản test rõ ràng.
3. **Staging dùng chung:** cần quy trình cleanup có chọn lọc, tránh restore toàn cục làm mất dữ liệu của người khác; ghi các hoạt động đồng thời và phối hợp người vận hành.
4. **Production:** chỉ khi phạm vi và ủy quyền thực sự cho phép; không áp dụng các thao tác reset/xóa vì tiện lợi. Cần biện pháp giảm tác động và kế hoạch riêng được phê duyệt.

Chỉ tạo backup chưa đủ: **restore phải được thiết kế và kiểm chứng** trên môi trường phù hợp, với quyền thực thi, phụ thuộc liên dịch vụ và giới hạn mất dữ liệu rõ ràng.

## 4. Quy trình kết thúc kiểm thử từ dừng tác vụ đến nghiệm thu

~~~mermaid
flowchart TD
    A["Kết thúc kiểm thử hoặc chạm điều kiện dừng"] --> B["Dừng scanner, script, job và request mới"]
    B --> C["Chốt run ID, thu bằng chứng tối thiểu"]
    C --> D["Đối chiếu thay đổi với baseline/manifest"]
    D --> E{"Có trạng thái ứng dụng hoặc bên ngoài bị tác động?"}
    E -->|Có| F["Khôi phục hoặc bù trừ theo kế hoạch được duyệt"]
    E -->|Không| G["Thu hồi tài khoản, session, credential tạm"]
    F --> G
    G --> H["Khôi phục cấu hình và dọn artifact tạm"]
    H --> I["Kiểm tra dữ liệu + smoke test + bảo mật"]
    I --> J{"Đạt tiêu chí phục hồi?"}
    J -->|Không| K["Ghi tồn đọng, báo owner, xử lý tiếp"]
    K --> I
    J -->|Có| L["Owner xác nhận và đóng run"]
~~~

Quy trình chi tiết gồm sáu giai đoạn.

### Giai đoạn 1 — Dừng sinh tác động mới

- Dừng ZAP, spider, active scan, browser automation, API test runner hoặc job theo lịch đã khởi động.
- Kiểm tra retry, background task, webhook trigger hoặc job queue còn chờ có thể phát sinh thao tác sau khi scanner đã dừng.
- Với các pipeline quét định kỳ, tạm ngăn run kế tiếp nếu nó có thể đụng dữ liệu đang được khôi phục.
- Ghi thời điểm dừng, run ID, build và lý do: hoàn tất, hết cửa sổ, gặp sự cố hay dừng khẩn cấp.

Tắt tiến trình scanner không bảo đảm request đã gửi sẽ không còn được worker xử lý. Việc kiểm tra queue và các tác vụ bất đồng bộ là bước riêng.

### Giai đoạn 2 — Thu và bảo quản bằng chứng cần thiết

Lưu report của Semgrep/CodeQL/ZAP, log tối thiểu phục vụ triage, test case, các thay đổi mà run gây ra và bản ghi sự cố nếu có. Trước khi lưu lâu dài cần che token, cookie, mật khẩu, dữ liệu người dùng, thông tin cá nhân và payload không cần thiết.

**Giữ evidence** không có nghĩa giữ mã độc thử nghiệm, credential hay dữ liệu khách hàng trong artifact công khai. Bằng chứng cần đúng phạm vi, phân quyền truy cập, thời hạn lưu và liên kết với finding/issue. Không xóa audit log cần thiết để “làm sạch” môi trường.

### Giai đoạn 3 — Khôi phục dữ liệu và tác động phụ

Chọn phương án phù hợp cho từng datastore; đối chiếu manifest và xác nhận phụ thuộc trước khi xóa/khôi phục. Với staging dùng chung, nên khóa quy trình cleanup theo run/tenant test để không va vào run khác.

### Giai đoạn 4 — Thu hồi quyền và tài nguyên tạm

Vô hiệu hóa tài khoản test chuyên dụng, thu hồi token/session/khóa được cấp riêng, gỡ quyền tạm, dừng agent hoặc cổng proxy được bật để kiểm thử. Không xóa tài khoản dùng chung hoặc khóa đang được dịch vụ khác sử dụng khi chưa kiểm tra tác động.

### Giai đoạn 5 — Xác minh trạng thái sau khôi phục

So sánh lại các bất biến quan trọng: dữ liệu test không còn, người dùng thật/nhóm khác không bị mất dữ liệu, luồng nghiệp vụ cốt lõi vẫn hoạt động, các chính sách bảo vệ đã bật và không có job thử nghiệm tồn đọng.

### Giai đoạn 6 — Bàn giao và đóng đợt kiểm thử

Ghi trạng thái cleanup, bằng chứng, người xác nhận, thời gian, các ngoại lệ còn mở và hạn xử lý. Nếu phát hiện tác động không thể hoàn nguyên, phải mô tả **rõ phần chưa khôi phục** và chuyển cho owner xử lý; không đóng run dưới nhãn “môi trường đã như ban đầu”.

## 5. Chọn cách khôi phục dữ liệu phù hợp

Không có một lệnh restore phù hợp cho mọi trường hợp. Ba cách thường dùng:

| Cách xử lý | Phù hợp khi | Điều kiện và rủi ro chính |
| --- | --- | --- |
| **Hủy/tạo lại môi trường ephemeral** | Hạ tầng, dữ liệu, queue, storage đều được cô lập theo run | Chỉ hủy tài nguyên có tag/ID đúng; xác nhận không dùng chung volume, network, secret hoặc external service |
| **Khôi phục snapshot/backup** | Môi trường riêng, không có ghi hợp lệ khác sau thời điểm snapshot | Kiểm tra tính nhất quán, dependency, điểm khôi phục và quyền thực hiện; snapshot cũ có thể làm mất thay đổi hợp lệ |
| **Dọn có chọn lọc theo manifest** | Staging dùng chung, dữ liệu test có run ID/tenant ID rõ ràng | Phải hiểu khóa ngoại, event, audit, object, queue; xác minh tập mục tiêu trước khi xóa; tránh ảnh hưởng run khác |

**Rollback một giao dịch SQL** có thể hoàn nguyên thay đổi trong transaction đó, nhưng **không tự hoàn nguyên** email đã gửi, webhook đã gọi, event đã xuất sang queue hoặc thao tác với dịch vụ ngoài. Tương tự, restore database không tự đồng bộ object storage, cache và search index.

### 5.1. Khôi phục database có kiểm soát

Với dữ liệu giả được tạo riêng cho run:

1. Từ manifest, xác định danh sách bảng, entity, tenant và ID cụ thể do test tạo.
2. Kiểm tra các quan hệ: order items, payments, audit records, attachments, event outbox, vật thể liên quan.
3. Kiểm tra khả năng đồng thời: có người hoặc job nào đang ghi những bản ghi này không?
4. Chạy **bản xem trước (dry run)**: đếm và liệt kê định danh mục tiêu với quyền phù hợp.
5. Chỉ thực hiện xóa/khôi phục khi đã có đúng quyền và xác nhận từ chủ dữ liệu; bảo toàn audit trail theo chính sách.
6. Xác minh sau thao tác bằng số lượng, quan hệ, fixture checksum và smoke test.

Pseudocode sau minh họa tư duy an toàn, **không phải script để chạy trực tiếp**:

~~~text
manifest = load_approved_test_manifest(run_id)
assert environment == manifest.environment
assert manifest.resources_are_test_owned
assert cleanup_authorized_for(manifest)

stop_new_test_requests(run_id)
verify_async_workers_quiesced(run_id)
capture_required_evidence_and_redact_secrets()

candidate_ids = preview_resources_owned_by(run_id)
review(candidate_ids, expected_counts, dependent_entities)
require_explicit_approval_if_shared_environment()

remove_or_restore_only_approved_resources(candidate_ids)
verify_no_test_owned_resources_remain(run_id)
verify_other_tenants_and_baseline_invariants_unchanged()
~~~

Nếu cần minh họa truy vấn xác nhận trên bảng có hỗ trợ trường `test_run_id`:

~~~sql
-- Chỉ là truy vấn đọc trên một bảng giả lập, phục vụ kiểm tra trước/sau.
-- Giá trị :run_id phải do ứng dụng bind bằng tham số.
SELECT test_run_id, COUNT(*) AS test_rows
FROM test_orders
WHERE test_run_id = :run_id
GROUP BY test_run_id;
~~~

Lệnh này chỉ hữu ích nếu **bảng và nhãn test_run_id thực sự có nghĩa và đáng tin cậy**. Không chuyển tùy tiện thành `DELETE FROM orders WHERE ...` khi chưa hiểu hệ thống. Đặc biệt, không xóa log nghiệp vụ bắt buộc, dữ liệu liên quan từ người dùng thật hoặc thay đổi của nhóm QA khác để làm cho số đếm “đẹp” hơn.

### 5.2. Khôi phục dữ liệu ngoài database

| Hệ thống | Tác động có thể xảy ra | Bước phục hồi và kiểm chứng |
| --- | --- | --- |
| **Object storage** | File upload thử, file export hoặc file malware giả lập | Xác nhận prefix/tag test, loại bỏ đúng object, kiểm tra versioning và link còn hiệu lực |
| **Cache/session store** | Cache bị thay, session test còn hoạt động | Vô hiệu hóa key/session có phạm vi, không flush toàn bộ cache dùng chung |
| **Search index** | Document test đã được lập chỉ mục | Xóa/reindex đúng tenant hoặc run; kiểm tra kết quả tìm kiếm không còn dữ liệu test |
| **Queue/topic/outbox** | Event chưa tiêu thụ, retry hoặc dead-letter | Kiểm tra message, worker, retry và tác động đã phát; xử lý có chủ đích, không xóa queue dùng chung |
| **Email/SMS/push** | Thông điệp đã gửi ra bên ngoài | Không thể “unsend”; ghi incident, đánh giá tác động, dùng mock/sink cho lần sau |
| **Webhook/API bên thứ ba** | Tạo đối tượng hoặc giao dịch ở đối tác | Dùng sandbox và cơ chế hủy/bù trừ được phép; xác minh trạng thái ở cả hai phía |
| **Job scheduler** | Job test được lên lịch chạy sau khi phiên test kết thúc | Hủy đúng job ID, kiểm tra lịch chạy và kết quả đã phát sinh |
| **Feature flag và cấu hình** | Bật debug, vô hiệu hóa rate limit, thêm allowlist scanner | Đối chiếu baseline được lưu, khôi phục giá trị đã duyệt, xác minh dịch vụ hoạt động |

Khôi phục một phần nhưng quên side effect bất đồng bộ là nguồn gây “tái xuất hiện” dữ liệu test: sau khi xóa bản ghi, worker còn chạy lại ghi vào database hoặc index. Vì vậy **ngừng nguồn phát sinh → kiểm tra tác vụ tồn đọng → hoàn nguyên → xác minh** là thứ tự quan trọng.

### 5.3. Khi không thể hoàn nguyên toàn bộ

Có những tác động không đảo ngược được: email thật đã gửi, webhook đã chạm đối tác, một audit event hợp lệ phải được giữ, hoặc dữ liệu test đã đi vào báo cáo tổng hợp.

Lúc này cần ghi:

- Tác động gì đã xảy ra, khi nào, do run nào và trên đối tượng nào.
- Điều gì đã khôi phục, điều gì không khôi phục được và vì sao.
- Đánh giá ảnh hưởng và người chịu trách nhiệm tiếp theo; có cần xử lý sự cố không.
- Biện pháp bù trừ (nếu hợp lệ), như gửi thông báo, sửa trạng thái đối tác, đóng khóa test hoặc dọn kết quả tổng hợp.
- Bằng chứng xác nhận và quyết định chấp nhận tồn đọng của người có thẩm quyền.

Đừng dùng một cờ `cleanup_success=true` để che mất các ngoại lệ này.

## 6. Dọn tài khoản, token và quyền truy cập thử nghiệm

Tài khoản thử nghiệm có thể tồn tại ở nhiều lớp: database người dùng, Identity Provider/SSO, phiên trình duyệt, OAuth client, API key, CI secret, service account hoặc công cụ scan.

### 6.1. Lập danh mục trước khi thu hồi

| Loại định danh | Câu hỏi cần trả lời | Cách kết thúc an toàn |
| --- | --- | --- |
| **Tài khoản người dùng test** | Tạo riêng cho run hay dùng chung nhiều nhóm? Có tài nguyên sở hữu liên quan không? | Xác minh chủ sở hữu; vô hiệu hóa/xóa account riêng, xử lý dữ liệu phụ thuộc |
| **Role/quyền tạm** | Có quyền admin/debug được cấp thêm trong thời gian test? | Thu hồi quyền, đối chiếu ma trận role ban đầu |
| **Access/refresh token** | Token có còn hiệu lực sau khi user bị vô hiệu hóa không? | Thu hồi session/refresh token và kiểm tra cơ chế hết hạn theo hệ thống |
| **API key/OAuth client** | Khóa có cấp riêng cho ZAP, script hoặc runner không? | Revoke key/client được cấp riêng; kiểm tra webhook hoặc integration sử dụng |
| **Service account/CI credential** | Là tài khoản tạm hay phục vụ pipeline chung? | Chỉ thu hồi credential tạm; với tài khoản dùng chung cần owner và kế hoạch rotate |
| **Allowlist/ngoại lệ bảo vệ** | Đã mở IP scanner, bypass WAF/rate limit hoặc tắt xác thực chưa? | Xóa đúng ngoại lệ tạm, khôi phục policy và xác minh bằng test phù hợp |

Thứ tự thao tác cần cân nhắc quan hệ phụ thuộc. Nếu xóa user trước khi truy vết đơn hàng và file do user tạo, việc tìm dữ liệu rác có thể khó hơn. Thực tế thường **thu thập manifest và bằng chứng trước**, vô hiệu hóa quyền gây tác động khi cần, xử lý tài nguyên phụ thuộc, sau đó hoàn tất thu hồi và xác nhận mọi session/credential.

### 6.2. Không làm gián đoạn tài khoản dùng chung

Ví dụ, ZAP dùng tài khoản `qa-shared` do cả nhóm QA sử dụng. Xóa tài khoản này sau đợt quét sẽ phá vỡ các test khác. Cách đúng là đối chiếu hồ sơ quyền sở hữu; nếu scanner dùng session/token riêng, thu hồi session/token đó. Khi credential dùng chung đã bị lộ trong log hoặc cần rotate, phối hợp owner để cập nhật những nơi phụ thuộc và lên lịch thay đổi có kiểm soát.

Việc **disable user** không luôn làm mất hiệu lực JWT đã phát hành trước đó nếu ứng dụng chỉ xác minh chữ ký và thời hạn token. Vì thế phải hiểu cơ chế revoke, thời gian sống token, refresh flow và khả năng chặn session ở ứng dụng, không kết luận đã xóa quyền chỉ vì user record không còn.

### 6.3. Xác minh sau thu hồi

Trong môi trường được phép, thử đăng nhập và truy cập an toàn bằng tài khoản test đã bị vô hiệu hóa phải bị từ chối theo chính sách; đồng thời xác nhận tài khoản người dùng hợp lệ không bị ảnh hưởng. Dùng request/response rút gọn làm evidence, **không** lưu token thật vào ticket, chat hoặc report.

## 7. Ví dụ xuyên suốt: làm sạch một phiên DAST cho API đơn hàng

Giả sử nhóm kiểm thử API staging của hệ thống bán hàng, với **dữ liệu giả** và phê duyệt cho GET/POST một số endpoint test. Đây là tình huống minh họa, không phải lệnh chạy trên hệ thống thật.

### 7.1. Trước phiên kiểm thử

Nhóm tạo một manifest:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Run ID | `SEC-042` |
| Môi trường | `staging-isolated` |
| Build/SAST commit | `B-101` / `abc1234` |
| Tài khoản | `buyer-sec-042-a`, `buyer-sec-042-b` |
| Tenant test | `tenant-sec-042` |
| Dữ liệu ban đầu | 8 đơn hàng fixture, không có yêu cầu hoàn tiền |
| Tài nguyên phụ | Object prefix `security-tests/SEC-042/`, cache namespace `sec-test-042` |
| Phương án | Cleanup theo run ID và kiểm tra quan hệ, có backup phù hợp |

Trước test, nhóm xác nhận mail/webhook dẫn tới mock, job chạy ngoài phạm vi đã được loại trừ, và danh sách endpoint ZAP không vượt phạm vi phê duyệt. Các mốc và tài sản trong ví dụ chỉ nhằm minh họa cách lập hồ sơ.

### 7.2. Trong phiên kiểm thử

Semgrep và CodeQL phân tích backend ở commit đã chỉ định. ZAP và test thủ công tạo 4 đơn hàng giả mới; một ca thử upload tạo 2 file giả; công cụ sinh thêm session và một event trong outbox để xử lý bất đồng bộ. Khi báo cáo phát hiện nghi vấn phân quyền, người kiểm thử lưu bằng chứng tối thiểu để tái hiện, không tiếp tục tạo thêm bản ghi không cần thiết.

Tại thời điểm kết thúc, có thể ghi:

~~~text
Run SEC-042, observed effects (illustrative)
  scanner jobs: 1 ZAP + 1 API test job
  test orders created: 4
  test objects uploaded: 2
  application sessions: 2
  asynchronous events: 1 outbox event
  test accounts: 2
  source commit tested by SAST: abc1234
~~~

### 7.3. Sau phiên: thứ tự xử lý có căn cứ

1. Dừng ZAP và API test job, chặn retry tự động, kiểm tra event outbox đã được tiêu thụ hay vẫn chờ.
2. Lưu report Semgrep/CodeQL/ZAP gắn với commit/build, che token và dữ liệu không cần thiết.
3. Xác minh 4 đơn hàng và 2 file đúng thuộc run `SEC-042`; kiểm tra quan hệ đơn hàng–file–event.
4. Khôi phục/xóa những tài nguyên test được phép, xử lý outbox và index/cache liên quan; **giữ nguyên 8 đơn hàng fixture**.
5. Thu hồi 2 tài khoản test chuyên dụng, session và token; xác nhận không làm ảnh hưởng user của nhóm QA khác.
6. Khôi phục các feature flag hoặc cấu hình ngoại lệ nếu có; kiểm tra trạng thái service, request lỗi và thao tác đọc đơn hàng bằng tài khoản test hợp lệ khác.
7. Lưu biên bản sau kiểm tra; nếu event đã dẫn tới tác động bên ngoài không thể đảo ngược, mở issue và ghi tồn đọng.

Một biên bản nghiệm thu có thể có dạng:

~~~yaml
# Ví dụ về báo cáo cleanup, không phải cấu hình công cụ.
cleanup:
  run_id: "SEC-042"
  environment: "staging-isolated"
  stopped_scanners: true
  preserved_evidence_reference: "REPORT-SEC-042"
  planned_test_orders_to_remove: 4
  verified_test_orders_remaining: 0
  planned_test_objects_to_remove: 2
  verified_test_objects_remaining: 0
  account_sessions_revoked: true
  outbox_checked: true
  baseline_fixture_orders_remaining: 8
  smoke_tests: "passed"
  exceptions: []
  status: "CLEANUP_VERIFIED"
  verified_by_role: "Environment owner"
  verified_at: "2026-12-15T22:30:00+07:00"
~~~

Biên bản này cần đối chiếu với bằng chứng thật khi triển khai. Không được điền `passed` hoặc `verified` theo mặc định mà chưa kiểm tra.

## 8. Tự động hóa cleanup trong CI/CD

Khi Semgrep/CodeQL chạy trên pull request và ZAP chạy sau deploy staging, pipeline nên coi **cleanup là một giai đoạn có trạng thái riêng**. Lỗi scanner, timeout, bị hủy job hoặc phát hiện vulnerability không được khiến dữ liệu thử nghiệm mặc nhiên bị bỏ lại.

~~~mermaid
flowchart TD
    A["Khởi tạo run ID và môi trường test"] --> B["Chụp baseline + manifest + điểm khôi phục"]
    B --> C["Chạy SAST/DAST trong phạm vi được duyệt"]
    C --> D["Thu report và evidence an toàn"]
    D --> E["Cleanup dù scan thành công, lỗi hay bị hủy"]
    E --> F["Đối chiếu manifest, dữ liệu, credential, cấu hình"]
    F --> G{"Có xác nhận phục hồi?"}
    G -->|Có| H["Đóng run, cho phép tái sử dụng môi trường"]
    G -->|Không| I["Đánh dấu CLEANUP_FAILED, báo owner"]
    I --> J["Giữ môi trường khỏi run mới, xử lý thủ công"]
~~~

Trong CI/CD có thể dùng cơ chế cleanup/finally/always của nền tảng, nhưng cần nhớ: **một cleanup step không bảo đảm sẽ chạy trong mọi tình huống** (ví dụ máy runner mất điện hoặc bị hủy cứng). Vì vậy phải có **reconciliation** định kỳ cho run hoặc tài nguyên bị bỏ dở, dựa trên ID, tuổi đời và quyền sở hữu; thao tác xóa vẫn phải tuân theo phạm vi đã duyệt.

### 8.1. Các kiểm soát nên thiết kế

- **Tính định danh:** mọi tài nguyên tạm có run ID, owner và điều kiện sống; không chỉ nhận diện bằng tên gần giống.
- **Tính lặp lại an toàn (idempotency):** chạy cleanup lần hai không làm xóa tài nguyên khác hoặc tạo thêm side effect.
- **Chế độ xem trước:** có thể liệt kê dự kiến xóa bao nhiêu record/object và cơ sở nhận diện trước khi thao tác.
- **Nguyên tắc quyền tối thiểu:** runner chỉ có quyền cleanup tài nguyên test do nó sở hữu; không có quyền xóa database/namespace chung.
- **Giới hạn đồng thời:** hai run DAST không cùng chỉnh một tenant/fixture; nếu staging dùng chung, có cơ chế điều phối theo scope.
- **Thu và giữ bằng chứng trước:** kết quả SAST/DAST không mất khi môi trường ephemeral bị hủy; artifact được phân quyền và có retention hợp lệ.
- **Quan sát được lỗi:** lỗi cleanup phải xuất hiện riêng trên pipeline, issue và dashboard; không bị che bởi “scan success”.
- **Nghiệm thu bằng bất biến:** số record thuộc run về 0, baseline dữ liệu quan trọng nguyên vẹn, token không còn hiệu lực, smoke test đạt.

### 8.2. Ví dụ pseudocode cho job quét và dọn dẹp

~~~text
run_id = new_unique_test_run_id()
manifest = provision_isolated_test_resources(run_id)
record_baseline_and_recovery_plan(manifest)

try:
    run_approved_sast_and_dast(manifest)
finally:
    stop_scanners_and_async_test_jobs(run_id)
    preserve_necessary_findings_without_secrets()
    cleanup_result = cleanup_only_run_owned_resources(manifest)
    verification = verify_baseline_invariants(manifest)

    if not cleanup_result.ok or not verification.ok:
        mark_run("CLEANUP_FAILED")
        prevent_reuse_of_affected_scope()
        notify_environment_owner_with_evidence()
    else:
        mark_run("CLEANUP_VERIFIED")
~~~

Đây là pseudocode để diễn đạt logic, **không phải lệnh để chạy trực tiếp**. Trong triển khai thực tế, cần cơ chế xử lý khi bước `finally` không được thực hiện, log có thể mất, hoặc scanner tạo tác vụ chậm còn tiếp tục chạy sau khi cleanup.

### 8.3. Tách lỗi kiểm thử và lỗi dọn dẹp

| Trạng thái phát hiện | Trạng thái cleanup | Ý nghĩa khi review |
| --- | --- | --- |
| Scan hoàn tất, không có finding | CLEANUP_VERIFIED | Chỉ có kết luận “không thấy finding trong phạm vi scan”, môi trường đã nghiệm thu |
| Scan có finding cần sửa | CLEANUP_VERIFIED | Giữ finding để xử lý, có thể bàn giao lại môi trường |
| Scan lỗi giữa chừng | CLEANUP_VERIFIED | Báo “scan incomplete”, nhưng đã phục hồi môi trường |
| Scan hoàn tất | CLEANUP_FAILED | **Không được coi đợt kiểm thử đã đóng hoàn toàn**; cần xử lý tài nguyên/tác động còn lại |
| Scan bị hủy cứng | CLEANUP_UNKNOWN | Cần reconcile trạng thái, xác minh công cụ/job đã dừng và phục hồi có kiểm soát |

Phân biệt này quan trọng vì *kiểm thử tìm thấy bao nhiêu lỗi* và *môi trường sau kiểm thử có an toàn hay không* là hai tiêu chí độc lập.

## 9. Xử lý các tình huống khó trong thực tế

| Tình huống | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Shared staging có người khác tạo đơn trong lúc test | Restore snapshot toàn cục làm mất dữ liệu hợp lệ | Dùng manifest và cleanup có chọn lọc; nếu cần restore phải điều phối owner và khóa ghi hợp lệ |
| Scanner đã dừng nhưng queue còn retry | Dữ liệu test quay lại sau khi xóa | Dừng/kiểm tra worker và message liên quan, xử lý trước khi khôi phục |
| Xóa tài khoản test nhưng refresh token vẫn có hiệu lực | Quyền truy cập tồn tại sau cleanup | Thu hồi session/token theo cơ chế của hệ thống; xác minh bằng test có kiểm soát |
| File thử đã phát tán đến CDN/cache | Xóa object gốc nhưng bản cache vẫn tồn tại | Kiểm tra/invalidate đúng key và TTL theo quyền, không xóa cache dùng chung hàng loạt |
| Snapshot có từ trước một migration quan trọng | Restore khiến schema hoặc dịch vụ không tương thích | Kiểm tra phiên bản schema, điều kiện point-in-time recovery, dependency và smoke test |
| Email thật hoặc webhook bên thứ ba đã gửi | Không thể rollback sự kiện ngoài hệ thống | Ghi sự cố, bù trừ nếu được phép, thông báo owner, cải thiện mock cho lần sau |
| Runner mất kết nối trước cleanup | Bỏ sót tài nguyên tạm và credential | Reconcile theo run ID, tuổi đời, owner; xác minh trước khi cleanup |
| SAST artifact chứa secret trong code snippet | Rò rỉ qua log hoặc report | Rà soát, che dữ liệu, giới hạn quyền và retention; xử lý secret theo quy trình |
| Thu hồi credential dùng chung làm hỏng CI | Job hợp lệ khác thất bại | Kiểm tra ownership và dependency; thay đổi credential dùng chung theo kế hoạch riêng |
| Scanner thay cấu hình bảo vệ để thử nghiệm | Feature flag, allowlist hoặc chế độ debug bị bỏ quên | So sánh với baseline cấu hình, khôi phục và kiểm chứng chính sách |

Khi không chắc một tài nguyên có do run sở hữu hay không, **không đoán rồi xóa**. Dừng cleanup phần đó, ghi kết quả chưa chắc chắn và xin chủ tài sản xác minh.

## 10. Mẫu checklist bàn giao môi trường

Có thể dùng checklist này cho đợt kiểm thử thủ công, ZAP hoặc pipeline CI/CD:

### Trước khi kết thúc test

- [ ] Đã xác nhận hết phạm vi kiểm thử hoặc có quyết định dừng có lý do.
- [ ] Đã ghi run ID, môi trường, build, danh sách tài nguyên test và người chịu trách nhiệm.
- [ ] Đã có baseline/manifest, kế hoạch khôi phục và bản sao dữ liệu nếu cần.
- [ ] Đã biết phụ thuộc ngoài database: queue, webhook, object storage, cache, index, email.

### Trong quá trình cleanup

- [ ] Scanner, job CI, browser automation, retry và tác vụ bất đồng bộ thuộc run đã dừng.
- [ ] Report/finding và bằng chứng cần giữ đã được lưu, khử bí mật, phân quyền.
- [ ] Đã xem trước và xác nhận danh sách record/object/tài nguyên do run tạo.
- [ ] Đã hoàn nguyên đúng dữ liệu test; không xóa nhầm dữ liệu hợp lệ của nhóm khác.
- [ ] Đã xử lý queue, index, cache, file, job lịch và tác động ngoài hệ thống.
- [ ] Tài khoản/role/session/token/credential tạm đã được thu hồi.
- [ ] Cấu hình bảo vệ, logging, feature flag và ngoại lệ truy cập đã về baseline.

### Xác minh và bàn giao

- [ ] Đã đối chiếu dữ liệu sau cleanup với baseline và những thay đổi hợp lệ khác.
- [ ] Smoke test chức năng cốt lõi và health check đạt theo tiêu chí đã chốt.
- [ ] Không còn run-owned resources hoặc đã có danh sách tồn đọng kèm owner.
- [ ] Các finding bảo mật vẫn được theo dõi; cleanup không làm mất lịch sử kiểm thử.
- [ ] Đã ghi trạng thái CLEANUP_VERIFIED/FAILED/UNKNOWN và bằng chứng tương ứng.
- [ ] Owner môi trường đã xác nhận cho phép tái sử dụng, hoặc đã yêu cầu cách ly.

## 11. Bài tập tình huống

### Tình huống A — Snapshot và dữ liệu hợp lệ

Staging dùng chung có snapshot lúc 09:00. ZAP chạy từ 09:10 đến 09:40 và tạo 20 bản ghi test. Trong khoảng đó, một nhóm khác tạo 5 bản ghi hợp lệ. Đồng nghiệp đề xuất restore ngay snapshot lúc 09:00.

**Câu hỏi:** có nên restore toàn bộ không? Cần điều kiện nào trước khi xử lý?

**Gợi ý:** restore có thể xóa 5 bản ghi hợp lệ. Cần xác minh khả năng tách dữ liệu theo run ID/tenant, các quan hệ và side effect; ưu tiên cleanup có chọn lọc nếu đủ an toàn. Chỉ thực hiện khôi phục toàn cục khi có kế hoạch, thỏa thuận của chủ môi trường và biện pháp giữ lại thay đổi hợp lệ.

### Tình huống B — Tài khoản đã xóa nhưng token còn sống

Một tài khoản test dùng JWT có thời hạn 60 phút. Sau scan, người vận hành xóa user khỏi bảng chính và đánh dấu hoàn tất. 10 phút sau API vẫn chấp nhận JWT cũ.

**Câu hỏi:** bước nào thiếu?

**Gợi ý:** phải xem cơ chế xác thực token và thu hồi quyền thực tế, chẳng hạn revoke session/refresh token, denylist hoặc rút ngắn phiên theo hệ thống; kiểm tra việc thay đổi user record có ảnh hưởng đến token hay không. Xác minh an toàn rằng token không còn truy cập được endpoint bảo vệ; không lưu JWT vào report.

### Tình huống C — Dữ liệu thử xuất hiện trở lại

Đội đã xóa đơn hàng test và file upload, nhưng sau vài phút search index lại có đơn hàng test. Một event trong outbox vẫn đang retry.

**Câu hỏi:** vì sao cleanup trước đó chưa hoàn thành và xử lý theo thứ tự nào?

**Gợi ý:** queue/outbox là nguồn phát sinh trạng thái còn hoạt động. Cần kiểm tra job và retry, ngừng tác động mới, xử lý event thuộc run theo quyền, tiếp tục đồng bộ index/cache rồi xác minh lần cuối.

### Tình huống D — SAST không gửi request, có cần cleanup không?

Semgrep và CodeQL chạy trong CI, không đụng vào staging. Sau pipeline, workspace còn CodeQL database và file report có đoạn mã chứa credential cũ.

**Câu hỏi:** những việc gì vẫn cần làm?

**Gợi ý:** giữ artifact theo nhu cầu triage và chính sách, che/giới hạn truy cập thông tin nhạy cảm, xử lý credential lộ theo quy trình, xóa dữ liệu trung gian ở runner phù hợp. Không cần rollback database ứng dụng nếu không có hoạt động nào làm thay đổi nó.

### Tình huống E — CI báo scan pass nhưng cleanup fail

ZAP chạy xong và không có finding mới. Cleanup không xóa được namespace vì runner mất quyền; pipeline vẫn hiển thị màu xanh.

**Câu hỏi:** trạng thái đúng là gì, đội cần làm gì?

**Gợi ý:** scan có thể thành công, nhưng trạng thái cleanup là CLEANUP_FAILED hoặc UNKNOWN cho tới khi xác minh. Khóa khả năng tái sử dụng phạm vi bị ảnh hưởng, thông báo owner, thu hồi credential nếu cần và xử lý namespace theo manifest/ủy quyền. Sửa pipeline để hiển thị lỗi cleanup riêng.

## Ghi nhớ

**Dừng kiểm thử là bước đầu; xác minh phục hồi mới là điểm kết thúc.** Hãy định nghĩa baseline, gắn dữ liệu với run ID, dừng nguồn tạo tác động, lưu bằng chứng cần thiết, khôi phục dữ liệu và dịch vụ phụ trợ, thu hồi danh tính/credential tạm, khôi phục cấu hình rồi nghiệm thu bằng kiểm tra thực tế. Với Semgrep/CodeQL, trọng tâm cleanup thường là workspace, artifact và quyền truy cập mã; với ZAP và các phép DAST, phải kiểm tra cả trạng thái runtime lẫn tác động bất đồng bộ. Đưa cleanup thành một kết quả có thể truy vết trong CI/CD giúp hoạt động kiểm thử bảo mật **không để lại một môi trường kém an toàn hơn trước khi bắt đầu**.
