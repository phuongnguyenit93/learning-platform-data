# Test fixture classification – Phân loại dữ liệu kiểm thử theo nguồn gốc, nội dung và rủi ro

**Test fixture classification** là quá trình xác định dữ liệu dùng để chuẩn bị, thực thi và kiểm chứng bài test thuộc **loại dữ liệu nào, nhạy cảm đến đâu, có bắt nguồn từ dữ liệu thật hay không, có thể liên kết/tái nhận diện hay không, được phép dùng ở môi trường và mục đích nào, ai được nhận, phải lưu trong bao lâu và cần xóa ra sao**. Một fixture có thể là vài giá trị trong unit test, JSON mẫu cho REST/gRPC, file ảnh/PDF, bản ghi SQL seed, message Kafka, snapshot database hoặc tập dữ liệu dùng để kiểm thử AI.

**Fixture không trở nên an toàn chỉ vì nằm trong thư mục test.** Một bản sao production được đặt tên customers-test.csv vẫn có thể chứa email, địa chỉ, hồ sơ định danh và secrets. Một file đã thay tên bằng giá trị giả nhưng vẫn giữ ngày sinh, mã bưu chính, lịch sử giao dịch và các định danh ổn định cũng có thể cho phép đối chiếu để tái nhận diện. Ngược lại, một fixture được tạo hoàn toàn bằng quy tắc synthetic và được kiểm tra không trùng dữ liệu thật có thể dùng rộng rãi hơn trong phạm vi đã duyệt.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **Development và testing**, bài này kết nối **kiểm kê dữ liệu, classification/labeling, minimization theo purpose/recipient, masking, giới hạn thu thập, retention, deletion, log, backup và dữ liệu kiểm thử trong toàn vòng đời**. Mục tiêu là xây được quy trình từ **fixture request → nguồn dữ liệu → biến đổi/generate → phân loại và phê duyệt → sử dụng có giới hạn → thu hồi/xóa và xác minh**, thay vì chỉ đặt tên file hoặc viết một dòng chú thích.

> **Nguyên tắc cốt lõi:** **Classification theo nội dung và lineage, không theo environment hoặc đuôi file.** “Synthetic”, “masked” và “anonymous” là các nhận định khác nhau; không tự hạ nhãn vì dùng thuật toán sinh dữ liệu, hash hay mã hóa. Khi không thể xác minh nguồn hoặc phép biến đổi, cần giữ **mức bảo vệ bảo thủ và trạng thái REVIEW_REQUIRED**, không mặc định PUBLIC để CI chạy dễ hơn.

## 1. Test fixture là gì và những nơi thường xuất hiện?

Một **test fixture** là tập điều kiện hoặc dữ liệu được chuẩn bị để test có thể chạy và so sánh kết quả mong đợi. Nó bao gồm cả **input, expected output, prerequisite state và artifacts trung gian**.

| Dạng fixture | Ví dụ | Đường dữ liệu phát sinh |
| --- | --- | --- |
| **Unit-test literal** | CustomerRef giả, status enum, synthetic email | Source code, Git history, CI logs. |
| **JSON/REST fixture** | Request/response snapshot trong test/resources | Repository, test reports, snapshots. |
| **SQL seed** | INSERT nhiều records vào DB test | Migration/seed scripts, DB container, dumps. |
| **WireMock/HTTP recording** | Body/header từ lời gọi upstream | Fixture file, mock server, debug logs. |
| **Kafka/message fixture** | Event trước/sau serialize và DLQ sample | Broker, schema registry, artifacts. |
| **UI screenshot/video** | Snapshot trang tài khoản để visual regression | Image store, CI attachments, bug tracker. |
| **Document/PDF/image** | Hợp đồng/giấy tờ giả để test OCR | Object storage, thumbnail, OCR result. |
| **Database snapshot/restore** | QA clone từ production/replica | Storage volumes, backup chain, temp exports. |
| **ML/AI evaluation set** | Prompt, expected summary, retrieved chunks | Model provider, vector store, trace, benchmark. |
| **Performance/load data** | Hàng triệu giao dịch tổng hợp | Batch generator, load test logs, metrics. |
| **Security test canary** | Giá trị token giả không có khả năng sử dụng | Logs, alerts, test reports và collector. |

### Fixture là tài sản dữ liệu, không chỉ file nguồn

Một test có thể tạo dữ liệu trong **RAM, local database, Docker volume, CI artifact, cloud bucket hoặc SaaS sandbox**. Phân loại phải tính cả các bản tồn tại sau chạy test, không chỉ file gốc trong Git.

### Những câu hỏi đầu tiên

Fixture dùng **để kiểm tra hành vi gì**, có thể thay bằng dữ liệu tổng hợp không, có bắt nguồn từ dữ liệu thật không, có bao nhiêu records/fields, có secrets hoặc linkable identifiers không, và sau chạy test những consumer/copies nào còn giữ nó?

## 2. Vì sao cần phân loại riêng dữ liệu kiểm thử?

Môi trường development/test có thể có **nhiều developer, package dependencies, cloud runners, CI logs, screenshots, shared artifacts, demo links và third-party testing tools**. Quyền/retention của chúng thường khác production.

| Nhầm lẫn | Hậu quả |
| --- | --- |
| “QA không phải production nên ít nhạy cảm” | Raw production copy bị chia sẻ cho quá nhiều người. |
| “Tên đã đổi thành Test User nên đã ẩn danh” | Quasi-identifiers và stable IDs vẫn giữ dấu vết người thật. |
| “Hash email rồi thì an toàn” | Email có không gian tìm kiếm nhỏ, hash có thể đối chiếu/dò. |
| “Test chỉ chạy một phút” | Data có thể còn trong container volume, object version, log và artifact lâu hơn. |
| “Mẫu response là dữ liệu giả” | Recording thật từ HAR/WireMock có thể chứa token/PII. |
| “Fixture nhỏ nên rủi ro thấp” | Một secret hoặc ID document duy nhất vẫn đáng bảo vệ. |
| “Dữ liệu ở private repo” | Vẫn được clone, cache, fork, export hoặc đưa vào public issue. |
| “Đã mã hóa backup test” | Người có key/restore quyền vẫn có plaintext. |

**Phân loại đúng giúp cả bảo mật lẫn chất lượng test:** người viết test hiểu cấu trúc dữ liệu nào cần giữ tính thực tế, dữ liệu nào có thể tạo mới, những thuộc tính nào cần biến đổi, và vì sao test không nên yêu cầu toàn bộ production database.

## 3. Phân biệt synthetic, fake, masked, pseudonymized và anonymized

Các từ này thường bị dùng thay thế cho nhau, nhưng mang ý nghĩa khác nhau.

| Loại | Định nghĩa thực dụng | Nhận xét về classification |
| --- | --- | --- |
| **Handcrafted synthetic** | Người viết tự tạo records/values không lấy từ người thật | Có thể rủi ro thấp nếu không vô tình nhúng secrets/thông tin thật. |
| **Rule-generated fake** | Generator dùng schema/rules để tạo names/phones/addresses | Cần kiểm tra collision với kênh thật và dữ liệu nhạy cảm vô tình. |
| **Statistically synthetic** | Sinh dữ liệu theo phân phối/tương quan từ tập nguồn | Cần đánh giá nguy cơ memorization, membership và tái nhận diện. |
| **Masked copy** | Thay/ẩn một số trường của dữ liệu nguồn | Phần chưa mask, joins, history, free text vẫn có thể nhạy cảm. |
| **Pseudonymized copy** | Đổi định danh thành token/ref, có khả năng tái liên kết qua mapping hoặc auxiliary data | Thường vẫn phải bảo vệ như dữ liệu có thể liên kết với cá nhân. |
| **Anonymized output** | Được đánh giá không thể xác định cá nhân theo bối cảnh và nguy cơ hợp lý | Cần đánh giá kỹ, không tuyên bố chỉ vì xóa tên. |
| **Production-derived subset** | Lấy một số rows/columns từ production | Vẫn là dữ liệu nguồn thật nếu chưa biến đổi/đánh giá đầy đủ. |
| **Recorded traffic** | HAR, request/response, mock recording từ luồng thật | Có thể chứa token, headers, device IDs, raw payload. |
| **Canary** | Giá trị giả được thiết kế để phát hiện leak | Phải bảo đảm không có hiệu lực trong hệ thống thật. |

### Synthetic không đồng nghĩa anonymous trong mọi trường hợp

Nếu một model sinh dữ liệu đã ghi nhớ hoặc sao chép gần nguyên records hiếm từ nguồn thật, output có thể mang rủi ro. Một generator tạo email với domain thật có thể tình cờ trùng địa chỉ người đang tồn tại; việc gửi mail/SMS thử đến các địa chỉ ấy gây ảnh hưởng.

### Masking không tự làm dữ liệu mất nhãn

Một production-derived dataset đã thay contactEmail nhưng giữ **postcode, ngày sinh, thời điểm khám, đơn hàng hiếm và stable customerRef** có thể vẫn nhận diện được. Cần kiểm tra **direct identifiers, quasi-identifiers, free text, media metadata, cross-table joins và external linkage**, không chỉ một cột.

## 4. Hai chiều phân loại: nội dung và mức tin cậy của nguồn gốc

Để quyết định fixture, không nên dùng một cờ duy nhất isSynthetic. Cần tách **sensitivity của nội dung** và **provenance/assurance của phép tạo dữ liệu**.

### Chiều A – Classification nội dung

Ví dụ một taxonomy nội bộ có **PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED**, bổ sung data categories **CONTACT, IDENTITY, LOCATION, PAYMENT, AUTH_SECRET, FREE_TEXT, LINKABLE_IDENTIFIER** và ràng buộc purpose/tenant/region/record class. Những mức này **chỉ minh họa**, không thay policy thật.

### Chiều B – Assurance về nguồn và biến đổi

| Provenance state | Ý nghĩa | Điều kiện sử dụng |
| --- | --- | --- |
| **VERIFIED_SYNTHETIC** | Không có lineage production, generator/inputs đã review | Có thể dùng theo policy phù hợp test/recipient. |
| **SYNTHETIC_UNVERIFIED** | Tuyên bố synthetic nhưng thiếu nguồn/kiểm chứng | Hạn chế share cho đến khi review. |
| **CONTROLLED_PRODUCTION_DERIVED** | Có nguồn thật, transformation/evidence/owner rõ | Chỉ môi trường/quyền/purpose được duyệt. |
| **RAW_PRODUCTION** | Có plaintext/fields từ nguồn thật chưa được xử lý | Không dùng mặc định cho dev/CI, bảo vệ theo dữ liệu gốc. |
| **RECORDED_UNREVIEWED** | Traffic/fixture ghi lại chưa được scrub/scan | Quarantine, không commit/publish. |
| **PROVENANCE_UNKNOWN** | Không biết ai tạo hoặc nguồn ở đâu | Giữ bảo vệ bảo thủ, REVIEW_REQUIRED. |

**Không suy VERIFIED_SYNTHETIC là PUBLIC.** Một fixture synthetic chứa secret test cho một sandbox, API path nội bộ hoặc kịch bản bảo mật vẫn có thể cần hạn quyền nếu giá trị có khả năng sử dụng hoặc làm lộ cấu trúc hệ thống. Ngược lại, một file syntax sample hoàn toàn giả có thể phù hợp để công khai sau review.

## 5. Ma trận fixture classification đề xuất

Trong phạm vi bài học, dùng **handling tier** để minh họa quyết định cho việc sử dụng trong development/testing. Đây không phải quy định chung hay thay phân loại nguồn.

| Tier minh họa | Dữ liệu | Allowed use gợi ý | Điều kiện |
| --- | --- | --- | --- |
| **T0 – Safe synthetic** | Handcrafted values, không dùng channel/thông tin thật | Unit test, source control, CI, tài liệu demo | Không chứa credentials hiệu lực, PII thật, các ID trùng thật hoặc copy từ production. |
| **T1 – Controlled synthetic** | Fake nhưng có realistic linkability/security scenarios | Test được duyệt, test suites hạn chế | Generator/rules rõ, không gọi email/SMS/payment endpoints thật, quota/copy control. |
| **T2 – Derived restricted** | Subset production đã mask/tokenize nhưng còn rủi ro | Isolated integration/QA theo approval | Source lineage, masking evidence, access/purpose/region/TTL và deletion. |
| **T3 – Raw sensitive** | Production rows, raw traffic, unmasked attachments/secrets | Chỉ tác vụ ngoại lệ được duyệt, không general dev/CI | Strong isolation, case-scoped authorization, owner approval, logging/output controls. |
| **TX – Unknown/quarantine** | Fixture không rõ nguồn, parser không đọc được, scan chưa đủ | Không phát hành hoặc dùng ở shared CI | Review/scan/provenance reconciliation trước khi mở. |

### Một trường hợp hai mức cùng tồn tại

Một fixture T0 chứa **synthetic customerName** nhưng có **real active API key** được dán vào file sẽ **không còn phù hợp T0**. Quyết định phải xét **field nhạy cảm nhất và nghĩa vụ liên quan**, không lấy trung bình số trường.

### Handling tier không tự cấp quyền

Người có quyền đọc tài liệu T0 không tự có quyền chạy load test phá hủy trên production; người QA được truy cập một T2 dataset không tự có quyền export nó ra laptop. **Principal, purpose, action, recipient, region và retention** vẫn cần đánh giá riêng.

## 6. Phân loại theo thành phần dữ liệu: field, row, file, dataset và snapshot

Một fixture có thể chứa nhiều mức nhạy cảm và nhiều loại bản sao. Phân loại nên đủ chi tiết để **giảm dữ liệu trước khi sinh hoặc copy**.

| Scope | Ví dụ | Cách quản trị |
| --- | --- | --- |
| **Field** | contactEmail, birthDate, apiToken | Category, label, transform rule và necessity. |
| **Nested path** | profile.contacts[*].phone, metadata.identity | JSON path schema và unknown-key handling. |
| **Row/record** | Một support ticket có attachment đặc biệt | Record-level label/context và scope. |
| **File/object** | dataset.json, fake-id.png, response.har | Hash/version, owner, source, content scan và copy refs. |
| **Dataset/relation** | 10.000 synthetic orders với join keys | Protection floor, linkage/uniqueness/inference. |
| **Archive/snapshot** | Tarball test-results hoặc DB snapshot | Gồm mọi child artifact/version có thể khôi phục. |
| **Runtime copy** | Container volume, broker topic, in-memory replay | Access/TTL/cleanup và logs. |

### Protection floor của một fixture hỗn hợp

Nếu một bundle có cả fake orders T0 và một raw customer record T3, bundle không trở thành T0 vì phần lớn là giả. Cần **tách hoặc loại raw record**; nếu không, mức bảo vệ của bundle phải đủ cho dữ liệu nhạy cảm nhất mà người đọc có thể tiếp cận.

### Không chỉ nhìn file extension

File .json có thể chứa secrets; ảnh .png có thể chứa tên/địa chỉ; một .db hoặc .sqlite chứa hàng nghìn bản ghi; file .log có thể mang token; PDF đã che hình có thể còn text layer hoặc metadata. **Inspection phải phù hợp loại nội dung và có thông tin coverage**.

## 7. Data inventory và lineage dành cho fixtures

Một fixture cần định danh ổn định để biết **ai tạo, từ đâu, phục vụ test nào, được chuyển đến đâu và đã xử lý hết copies chưa**.

| Thuộc tính | Câu hỏi |
| --- | --- |
| fixtureRef/assetRef | Bộ fixture nào, version/hash nào? |
| sourceType/sourceRef | Handcrafted, generated, recorded, masked copy hay raw? |
| sourceSchemaRef | Schema/data contract nào mô tả field paths? |
| dataCategoryRefs/labels | Có CONTACT/IDENTITY/SECRET/FREE_TEXT hoặc categories khác? |
| ownerRef/approvedPurposeRef | Người chịu trách nhiệm và mục tiêu test được duyệt? |
| transformationRef/version | Phép sinh/masking nào đã chạy, input nào được phép? |
| assurance/evidenceRef | Đã kiểm chứng synthetic/coverage/risk ở mức nào? |
| environment/recipientScope | Local, CI, QA, SaaS vendor, shared demo, public repo? |
| retentionPolicyRef/expiresAt | Có cần giữ hay có thể tạo lại? Khi nào xóa? |
| copyLineageRef | Repo, artifacts, volume, cache, bucket, reports, backup? |
| hold/exceptionRefs | Có nghĩa vụ hoặc case-scoped exception nào? |

### Sơ đồ luồng dữ liệu

~~~mermaid
flowchart TD
    REQ["Test case and purpose"] --> SELECT["Choose safe source"]
    SELECT --> SYN["Approved synthetic generator"]
    SELECT --> DER["Approved source subset + transformation"]
    DER --> SCAN["Privacy/content risk verification"]
    SYN --> SCAN
    SCAN --> DEC{"Fixture label + evidence sufficient?"}
    DEC -->|No| Q["Quarantine / owner review"]
    DEC -->|Yes| REG["Fixture registry + versioned manifest"]
    REG --> DEV["Local/CI/QA allowed environments"]
    DEV --> RUN["Execution: DB, API, broker, UI, AI tests"]
    RUN --> COPY["Logs, screenshots, reports, archives, caches"]
    REG --> POLICY["Access, region, purpose, retention controls"]
    POLICY --> DEV
    POLICY --> COPY
    COPY --> DISPOSE["Expiry, cleanup, per-copy evidence"]
    RUN --> DISPOSE
~~~

**Một file fixture tự được tạo lại sau xóa** nếu pipeline không bị chặn có thể quay trở lại trong artifacts. Do đó lifecycle phải bao gồm cả **generator source, CI config, source lineage, old commits/versions và cleanup/replay behavior**, không chỉ thư mục output cuối cùng.

## 8. Nguyên tắc data minimization khi tạo fixtures

Mục tiêu test cần được phân rã thành **những thuộc tính và quan hệ thực sự cần**, thay vì clone toàn dataset rồi cố xóa phần nhạy cảm.

### Ví dụ kiểm thử trạng thái giao hàng

| Thuộc tính | Có cần? | Lựa chọn tối thiểu |
| --- | --- | --- |
| orderRef | Có | Stable synthetic opaque ID. |
| orderStatus | Có | Enum/status transitions. |
| updatedAt | Có nếu test sắp xếp/thời gian | Synthetic timestamp có kiểm soát. |
| deliveryRegion | Có nếu test routing theo vùng | Region bucket giả, không full address. |
| customerEmail | Không | Omit. |
| contactPhone | Không | Omit. |
| identityDocument | Không | Không tạo/copy. |
| paymentToken | Không | Không tạo/copy. |
| internalSupportNote | Không | Không tạo/copy. |

**Không thu phần không cần rồi xóa sau** nếu có thể không tạo nó ngay từ đầu. Việc copy raw vào staging tạo ra một tài sản nhạy cảm, dù sau đó masking thành công.

### Test đầy đủ hơn không đồng nghĩa dùng dữ liệu thật

Để kiểm tra format phone, có thể tạo **synthetic values theo pattern**, dùng kênh sandbox chặn gửi thật. Để kiểm thử tài liệu OCR, có thể tạo tài liệu giả với bố cục đa dạng. Nếu thật sự cần distribution từ production, cần **mục đích, approval, privacy-preserving synthesis, statistical utility và disclosure risk review** phù hợp.

## 9. Fixture contract: mô tả đầu vào, output và giới hạn

Fixture nên có một **contract** độc lập với tên file, ghi rõ version, allowed categories, source và biến đổi; nhất là khi dùng trong reusable test libraries hoặc chia sẻ nhiều nhóm.

~~~yaml
fixtureContract:
  fixtureRef: ORDER_STATUS_CASES
  version: "2.0"
  ownerRef: order-platform-test-owner
  purposeRefs: [ORDER_STATUS_TRANSITION_TEST]
  sourceMode: HANDCRAFTED_SYNTHETIC
  provenanceState: VERIFIED_SYNTHETIC
  handlingTier: T0_SAFE_SYNTHETIC
  schemaRef: ORDER_STATUS_FIXTURE_SCHEMA@2
  allowedFields:
    - orderRef
    - status
    - updatedAt
    - regionBucket
  forbiddenFields:
    - customerEmail
    - contactPhone
    - deliveryAddress
    - identityDocument
    - paymentToken
    - activeCredential
  consumers:
    - LOCAL_UNIT_TESTS
    - APPROVED_CI_PIPELINES
  generatorRef: ORDER_STATUS_FIXTURE_FACTORY@2
  testDataUniquenessScope: TEST_RUN
  outboundNotificationsAllowed: false
  retentionPolicyRef: EPHEMERAL_TEST_OUTPUT
  approvalRef: fixture-contract-approval-opaque-1
~~~

**Đây là contract minh họa**, không phải YAML mà JUnit/Spring tự thực thi. Cần biến thành schema validation, factory constraints, policy gates, CI checks và runtime isolation. Nếu generator thực tế thêm email có thể liên hệ thật, tier đã khai báo không còn đáng tin.

## 10. Dataset realist đến đâu là đủ?

Một test thường cần **tính cấu trúc và điều kiện biên**, không cần bản ghi y hệt người thật.

| Nhu cầu | Cách đạt độ thực tế | Rủi ro cần tránh |
| --- | --- | --- |
| **Validation** | Mẫu hợp lệ/không hợp lệ, unicode, độ dài, null, nested JSON | Dùng địa chỉ/ID thật trong examples. |
| **Referential integrity** | Synthetic foreign keys nhất quán giữa tables | Giữ production customer IDs/tokens. |
| **Performance** | Synthetic distribution, skew được tạo theo rule | Copy raw production logs/rows không cần. |
| **Search** | Corpus giả với term, typos, multilingual text | Test search với support notes thật. |
| **Fraud/business rules** | State transitions, edge cases, synthetic scores | Giữ hồ sơ hành vi hiếm để mô phỏng. |
| **Data migration** | Versioned schema fixtures, nullability, referential constraints | Dùng production dump mặc định. |
| **AI/RAG quality** | Synthetic knowledge articles và expected answers | Dùng prompt/ticket chứa PII thật. |
| **Security controls** | Invalid token strings, authorization matrix | Credential thật hoặc tài khoản production. |

### Test dữ liệu hiếm

Các giá trị outlier (tuổi rất cao, hành vi hiếm, địa chỉ vùng ít người) có thể khiến dữ liệu dẫn xuất **dễ nhận diện** nếu sao chép từ source thật. Tốt hơn **tạo các tình huống hiếm theo rule giả** không gắn với một cá nhân thực tế, sau đó kiểm tra tính hữu dụng của test.

## 11. Thiết kế Synthetic Test Data Factory

Một factory chuyên cho fixture có thể cung cấp **schema ổn định, default an toàn và các builder cho kịch bản biên**, giảm tình trạng mỗi developer tự viết họ tên, email hoặc key ngẫu nhiên. Factory nên tạo dữ liệu theo **purpose**, không theo “full CustomerEntity”.

### Java record chỉ chứa các field cần cho test

~~~java
package com.example.testing.fixtures;

import java.time.Instant;

public record OrderStatusFixture(
    String orderRef,
    String status,
    Instant updatedAt,
    String regionBucket
) {}
~~~

### Factory deterministic cho unit test

~~~java
package com.example.testing.fixtures;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.UUID;

public final class OrderStatusFixtures {
    private OrderStatusFixtures() {}

    public static OrderStatusFixture forCase(String caseId, String status) {
        if (caseId == null || !caseId.matches("[a-zA-Z0-9_-]{1,48}")) {
            throw new IllegalArgumentException("Invalid synthetic case ID");
        }
        if (!java.util.Set.of("CREATED", "PAID", "SHIPPED", "DELIVERED")
                .contains(status)) {
            throw new IllegalArgumentException("Unsupported fixture status");
        }

        String stableId = UUID.nameUUIDFromBytes(
            ("test-fixture:order-status:" + caseId)
                .getBytes(StandardCharsets.UTF_8)
        ).toString();

        return new OrderStatusFixture(
            "order-test-" + stableId,
            status,
            Instant.parse("2026-01-01T00:00:00Z"),
            "SYNTHETIC_REGION_A"
        );
    }
}
~~~

**Deterministic ID dùng để tái lập bài test, không phải credential hoặc bảo đảm không thể đoán.** Đừng dùng ID có thể dự đoán trong môi trường bảo mật thật làm access token hoặc ownership proof. Factory cần chạy trong **test namespace**; các bài test song song dùng chung DB phải tách runId/tenant test hoặc cleanup để không va chạm.

### Tại sao bỏ email?

Test order-status không cần email. Nếu có bài test email validation, tạo fixture riêng sử dụng **domain dành cho ví dụ/kiểm thử** như example.invalid hoặc example.test và bảo đảm mock email provider không gửi thư thật. Một email trông giả nhưng dùng domain người khác sở hữu vẫn có thể được gửi đến người thật khi tích hợp nhầm.

### Case-based factory

Factory có thể cung cấp các tình huống như **missing status, invalid transition, duplicate event, delayed update, unknown region, high retry count**. Đừng thêm full customer profile chỉ vì muốn tái dùng một class; từng case chỉ nên mang fields cần để tạo expected behavior.

## 12. Test fixture builder phải chống mở rộng field ngoài ý muốn

Nếu builder mặc định tạo tất cả thuộc tính của CustomerEntity rồi test chỉ đọc status, data đã được tạo và có thể bị persist/log. **Builder API nên không có field nhạy cảm nếu scenario không cần**.

### Một builder an toàn ở mức thiết kế

~~~text
OrderStatusCaseBuilder
  .caseId("delayed-carrier-event")
  .status("SHIPPED")
  .updatedAt(fixedSyntheticInstant)
  .regionBucket("SYNTHETIC_REGION_A")
  .build()

ShipmentContactCaseBuilder
  .caseId("contact-relay-validation")
  .relayToken(inertSyntheticReference)
  .testRecipient(internalNonDeliverableMailbox)
  .build()

IdentityDocumentOcrCaseBuilder
  .template("synthetic-document-template")
  .renderWithWatermark("TEST DATA - NOT A REAL DOCUMENT")
  .build()
~~~

Tách builder theo **data categories và mục đích** giúp review dễ hơn. Nếu bài test về phone parsing, không cần trường paymentToken; nếu test về token validation, không dùng token đang có hiệu lực.

### Tính bất biến và default

Giá trị mặc định nên là **synthetic, non-deliverable, non-privileged và bounded**. Không default API base URL tới production, không lấy credential từ environment production khi factory khởi tạo, không gắn user ID thật vào fixture logs.

### Tránh fake dữ liệu vượt qua kiểm tra an toàn

Một số tests buộc phải gửi “trông như dữ liệu nhạy cảm” để kiểm tra regex/DLP. Hãy dùng **canary có cấu trúc xác định và không mang khả năng sử dụng thật**, tách rõ fixture T1 security-tests khỏi dữ liệu T0 cho public examples; không sử dụng giấy tờ hay token thật trong fixtures.

## 13. Tính quyết định của fixtures và nguy cơ do seed

**Deterministic fixtures** giúp giảm flaky tests, nhưng một stable seed dùng cho mọi environment có thể tạo **ID trùng, khó cleanup hoặc sự nhầm lẫn với dữ liệu thật**.

| Thiết kế | Ưu điểm | Rủi ro và cách giảm |
| --- | --- | --- |
| Fixed seed theo test case | Reproduce lỗi | Tách namespace và không biến ID thành credential. |
| Random seed theo test run | Tránh đụng dữ liệu giữa runs | Ghi seed metadata-only để tái hiện, không log sensitive values. |
| Generator version pinning | Output ổn định trong CI | Khi nâng generator cần review fixtures mới/format changes. |
| Time virtualization | Test timeouts/retention mà không phụ thuộc đồng hồ thật | Không copy event timestamps của khách hàng. |
| Fixture schema version | Bắt breaking changes | Không auto-accept field mới từ persistence entity. |
| Locale-specific fake data | Test validation đa vùng | Domain/phone/address không gửi ra mạng thật. |

### Ghi lại seed nhưng không ghi raw records

Một test report có thể lưu **fixtureRef, generatorVersion, seedRef, scenarioRef, schemaVersion và testRunRef** để tái tạo fixture T0. Trường hợp T2/T3 cần đánh giá liệu **seed/transform artifacts có thể tái tạo dữ liệu thật**; không công bố chúng rộng rãi. Seed không phải thứ được phép log vô điều kiện nếu nó đồng thời là bí mật hoặc dẫn tới truy xuất dữ liệu hạn chế.

## 14. Khi nào được dùng production-derived fixtures?

Mặc định ưu tiên **synthetic hoặc safe masked subsets**. Production-derived chỉ nên được xem xét khi một test quan trọng **không thể tái hiện đủ bằng dữ liệu giả phù hợp**, có sự chấp thuận có thẩm quyền và có giải pháp bảo vệ các bản sao.

### Bộ câu hỏi trước khi approve

1. **Test mục tiêu:** tình huống lỗi gì, vì sao synthetic không đủ?
2. **Dữ liệu tối thiểu:** bảng/cột/record/time window nào thực sự cần?
3. **Mức nguồn:** có identity, contact, payment, secret, free text, document và inference risks?
4. **Legal/purpose governance:** việc tái sử dụng dữ liệu cho kiểm thử có được phép trong hoàn cảnh áp dụng không?
5. **Biện pháp xử lý:** projection, sampling, static masking, tokenization, deletion of unused fields, schema-compatible synthesis?
6. **Độ tin cậy:** đánh giá khả năng liên kết, uniqueness và reconstruction, không chỉ kiểm tra regex.
7. **Môi trường:** region, tenant, CI runner, developer access, vendor tools và secrets?
8. **Vòng đời:** object versions, volumes, temporary dumps, logs, backups, export và expiration?
9. **Kết quả test:** có thể bảo toàn bug reproduction mà không giữ những chi tiết nhận diện?
10. **Review/expiry:** ai phê duyệt, khi nào bắt buộc review lại, exception bị revoke thế nào?

### Ví dụ giảm scope

Bug xuất hiện do **order state có sự kiện out-of-order**. Thay vì copy 5.000 production orders với customer profile và address, có thể trích xuất **state-machine pattern/ordering metadata**, rồi tạo synthetic events cùng quan hệ thời gian. Như vậy giữ được phần cần cho kiểm thử nhưng không phải đưa PII thật vào QA.

### Tuyệt đối không xem “đã ký NDA” là đủ

NDA hoặc quyền thành viên nội bộ không tự cấp phép lưu/xử lý hồ sơ cá nhân ở mọi môi trường, mọi mục đích. Cần **actual data authorization, minimization, access control, lifecycle và evidence**.

## 15. Pipeline production → test phải ngăn raw copies lan ra

Nếu thật sự cần nguồn production, cần thiết kế **đường trích xuất được phê duyệt, projection sớm, transformation isolation và promotion gate**.

~~~mermaid
flowchart TD
    P["Approved production source"] --> A["Purpose, owner and source scope authorization"]
    A --> S["Minimal field/row selection"]
    S --> ISO["Isolated restricted staging"]
    ISO --> T["Transform / mask / synthesize"]
    T --> V["Content + linkability + referential integrity tests"]
    V --> D{"Approved for intended test tier?"}
    D -->|No| R["Quarantine and remediate; no shared export"]
    D -->|Yes| M["Versioned fixture manifest + evidence"]
    M --> E["Restricted test environment deployment"]
    E --> O["Logs, snapshots, screenshots and downstream copies"]
    O --> L["Scoped retention, deletion and evidence"]
    R --> L
    ISO --> L
~~~

**Raw staging không được bỏ qua khỏi inventory**, dù chỉ tồn tại ngắn. Nó cần quyền, encryption, region, logs, TTL và xử lý khi transformation fail. Không export raw database dump vào developer laptop rồi chạy masking script “sau”.

### Thứ tự biến đổi có ý nghĩa

Projection bỏ field không cần **trước** khi đưa dữ liệu qua thêm process là tốt hơn masking sau copy; nếu phải có staging, đặt trong **boundary được phê duyệt**. Dữ liệu không cần giữ để test nên loại khỏi mọi output, không chỉ ẩn khỏi UI.

### Một kênh xuất duy nhất không đủ

Transformation pipeline có thể tạo **temporary files, error logs, quarantine samples, intermediate tables, backups và debug traces**. Phải xác minh các outputs phụ này không giữ raw PII/secret ngoài policy, kể cả khi output chính được mask.

## 16. Pseudonymization và referential integrity trong fixtures

Một lỗi thường gặp khi masking dữ liệu quan hệ: thay customerRef ở bảng customers nhưng không thay ở orders, tickets hoặc logs, làm test fail; hoặc giữ customerRef thật để join dễ, khiến fixture vẫn liên kết được với production.

### Yêu cầu khi tạo pseudonymous references

| Yếu tố | Cách xử lý |
| --- | --- |
| **Stable mapping trong fixture** | Cùng source entity cho cùng synthetic ref trong scope được duyệt. |
| **Tách giữa datasets/runs** | Không dùng cùng token làm phép join cross-system ngoài purpose. |
| **Mapping vault** | Nếu giữ map nguồn→token, bảo vệ như tài sản nhạy cảm và hạn retention. |
| **Key rotation/compromise** | Có plan cho key/secret dùng để token hóa. |
| **Free text và filenames** | Thay nguồn ID ẩn trong notes, path, metadata và attachments. |
| **Foreign keys/unique constraints** | Kiểm tra consistency sau masking, không giữ real identifiers để “dễ debug”. |
| **Logs/export history** | Không bỏ qua trước/sau images, stream/replay. |

### Mã giả liên kết an toàn

~~~text
for each selectedSyntheticEntityGroup:
    sourceRefs = approvedMinimalSubset(scope)
    protectedMapping = scopedTokenizationService.createMapping(sourceRefs)
    for each relation in selectedTables:
        replaceSourceReferences(relation, protectedMapping)
    validateForeignKeysAndScenarioInvariants()
    removeUnnecessarySourceFields()

publishOnlyAfterIndependentPrivacyAndUtilityChecks()
deleteOrRestrictTemporaryMappingByApprovedLifecycle()
~~~

**Không đưa mapping/secret vào Git hoặc output test.** Khi cần fixture có thể chia sẻ rộng, nên dùng **ID mới không phụ thuộc nguồn** thay cho pseudonymization có thể đảo ngược. Kể cả HMAC/hash ổn định, dữ liệu còn linkable theo use case nên không tự tuyên bố anonymous.

## 17. Kiểm tra nguy cơ tái nhận diện khi đánh giá hạ nhãn

Khả năng tái nhận diện có thể phát sinh từ **direct identifiers, quasi-identifiers, unique records, rare events, joins, auxiliary data hoặc model memorization**.

### Bài kiểm tra tư duy

Một dataset đã mask email và họ tên nhưng giữ **ngày sinh chính xác, mã địa điểm chi tiết, thời điểm giao dịch, hành vi hiếm và customerRef ổn định**. Một đối tác có lịch sử đơn hàng riêng có thể ghép và nhận ra một cá nhân. Dataset không tự trở thành T0 chỉ vì không có trường email.

### Các lớp đánh giá

1. **Identifier scan:** names, email, phone, account/identity numbers, secrets.
2. **Quasi-identifier risk:** kết hợp tuổi, vùng, ngày giờ, nhóm nghề, hành vi hiếm.
3. **Cross-table linkage:** stable IDs, device/address, merchant reference, event ordering.
4. **External linkage:** dữ liệu bên nhận đang có hoặc nguồn công khai có thể dùng để đối chiếu.
5. **Inference attacks:** membership, differencing, small-group statistics, vector retrieval.
6. **Temporal/context leakage:** sequence hiếm hoặc timestamp rất chính xác.
7. **Model memorization/near duplicate:** nếu sinh dữ liệu từ model học trên production.
8. **Document media metadata:** EXIF, PDF text layer, hidden attachments, OCR artifacts.

### Đừng coi một chỉ số là cam kết tuyệt đối

Các phép đo k-anonymity-like, l-diversity-like, differential privacy hoặc uniqueness tests **có phạm vi và giả định**. Không tự áp một ngưỡng chung rồi tuyên bố tất cả output ẩn danh. Việc hạ nhãn cần đánh giá **threat model, recipients, utility/privacy tradeoff và evidence**.

## 18. Free text, email, phone và địa chỉ trong fixtures

Free text dễ mang PII hoặc secrets được sao chép từ ticket, chat hay log. Regex chỉ bắt một số patterns; tên người và nội dung nhạy cảm có thể không theo định dạng chuẩn.

| Loại | Fixture tốt | Tránh |
| --- | --- | --- |
| **Email validation** | synthetic-user@example.invalid hoặc example.test | Email người thật/domain doanh nghiệp bên ngoài. |
| **Phone input** | Chuỗi giả không định tuyến trong sandbox, validation cases | Gọi SMS tới số ngẫu nhiên có thể tồn tại thật. |
| **Address** | Synthetic Street / Demo Region / fictional postal fields | Địa chỉ khách hàng thật hoặc địa điểm cá nhân cụ thể. |
| **Support message** | Mẫu tự viết về lỗi giao hàng | Copy một ticket production rồi che tên. |
| **Credit-card validation** | Test values theo hướng dẫn sandbox provider và không charge | Thẻ thật hoặc dữ liệu thanh toán khách hàng. |
| **Identity document** | Tài liệu mẫu có watermark TEST, dữ liệu giả | Chụp/tái sử dụng giấy tờ thật. |
| **Auth headers** | Placeholder inert và test authorization stub | Bearer token/API key còn hiệu lực. |

### Địa chỉ/phone giả vẫn có thể gây tác động

Một generator phát số điện thoại hợp lệ ngẫu nhiên không bảo đảm số đó **không thuộc người thật**. Kết hợp với **outbound network deny**, mock SMS/email/webhook/payment providers và kiểm thử sandbox credentials để tránh gửi thông báo hoặc tạo giao dịch ngoài ý muốn.

### Nội dung từ bug reports

Khi một bug report chứa screenshot hoặc HTTP payload thật, không copy nguyên vào fixture repo. Cần **sanitization, redaction có kiểm chứng cả metadata và hidden text**, permission review và safe storage; nếu không thể làm sạch, dùng restricted evidence/case access thay vì fixture dùng chung.

## 19. Fixture files đa phương tiện, PDF và OCR

Một fixture ảnh hoặc PDF có thể chứa thông tin trong **pixels, EXIF/GPS, title/author/comments, embedded fonts/images, invisible text, annotations, thumbnails hoặc attachments**.

### Các kiểu lỗi thường gặp

| Loại | Nguy cơ | Hành động |
| --- | --- | --- |
| **OCR image** | Ảnh giấy tờ thật dù filename giả | Tạo synthetic image/document có watermark. |
| **PDF redaction** | Chỉ tô hình đen nhưng text layer còn copy được | Redaction thực và kiểm tra nội dung underlying. |
| **Screenshot UI** | Tên, email, token trong màn hình | Dùng seeded synthetic account, review toàn hình. |
| **HAR/HTTP recording** | Cookie, bearer, URL params, response bodies | Allowlist fields, remove auth headers, review. |
| **Video recording** | Nhiều frame/âm thanh chứa dữ liệu thật | Synthetic environment và content scanning phù hợp. |
| **ZIP/tar of fixtures** | Có hidden files, backup, old versions | Liệt kê mọi entry, kiểm tra extensions/content. |
| **Audio transcription test** | Giọng người thật, số liên hệ trong transcript | Synthetic speech/transcript và consent/recipient review. |

### Content scanning cần nói rõ giới hạn

Nếu scanner chỉ đọc filename và text có thể trích xuất nhưng không inspect pixels/audio, ghi **PARTIAL_COVERAGE**. Nếu encrypted archive không được giải mã, ghi **DECRYPT_UNAVAILABLE** và bảo vệ bảo thủ; không công bố “scan sạch”.

### Không giữ raw recording trong vendor test tool

Một UI testing SaaS có thể tự thu **video, screenshots, network traces hoặc DOM snapshots**. Fixture T2/T3 vào môi trường đó có thể phát tới nhà cung cấp mới. Cần kiểm tra **data categories, region, retention, access, subprocessors và deletion capabilities** trước khi dùng.

## 20. HTTP recordings, mocks và contract tests

**Recorded mocks** giúp tái hiện lỗi tích hợp, nhưng có thể là bản sao đầy đủ request/response thật, bao gồm **cookies, authorization, query parameters, personal data, internal headers và diagnostic IDs**.

### Ví dụ recording chưa an toàn

~~~json
{
  "request": {
    "method": "POST",
    "url": "/api/shipments?customerEmail=real-value-redacted-in-example",
    "headers": {
      "Authorization": "Bearer REAL_TOKEN_SHOULD_NEVER_BE_CAPTURED"
    },
    "body": {
      "customerProfile": "production-payload"
    }
  },
  "response": {
    "status": 500,
    "body": {
      "upstreamResponse": "raw-production-diagnostic"
    }
  }
}
~~~

**Đây là mô tả anti-pattern bằng placeholder, không chứa token hoặc data thật.** Một recording thật có thể đi vào Git history dù đã xóa ở commit sau.

### Contract mock an toàn hơn

~~~json
{
  "scenarioRef": "carrier-timeout-synthetic-01",
  "request": {
    "method": "POST",
    "routeTemplate": "/api/shipments",
    "body": {
      "shipmentRef": "shipment-test-001",
      "regionBucket": "DEMO_REGION_A"
    }
  },
  "response": {
    "status": 504,
    "body": {
      "errorCode": "CARRIER_TIMEOUT",
      "retryable": true
    }
  }
}
~~~

### Quy trình record-and-sanitize

Ưu tiên **tạo mock bằng schema/handcrafted cases**. Nếu recording là cần thiết, chỉ record trong boundary được duyệt; bỏ secrets/payload không cần **trước khi lưu** hoặc quarantine raw capture, rồi dùng allowlist transform và independent check. Không đưa raw recording lên công cụ lưu trữ fixture chung trước khi review.

### Golden files/snapshot tests

Khi test snapshot response, assert **exact allowed field paths** và sử dụng synthetic values. Không tự update golden snapshot khi API thêm trường mới chưa được phân loại. Snapshot cũ vẫn là copy, cần xóa/retention review nếu từng chứa PII thật.

## 21. SQL seed fixtures: giữ schema thực nhưng dữ liệu tối thiểu

Một bộ SQL seed tốt kiểm tra **constraints, foreign keys, indexes, row-level policy và business transitions** mà không nhập raw production rows.

### Ví dụ seed synthetic

~~~sql
-- Chạy chỉ trong database test đã được xác minh, không trên production.
INSERT INTO customer_profile (
    tenant_ref, customer_ref, account_state
) VALUES
    ('tenant-test-a', 'customer-test-001', 'ACTIVE'),
    ('tenant-test-b', 'customer-test-002', 'SUSPENDED');

INSERT INTO orders (
    tenant_ref, order_ref, customer_ref, status, sku_code
) VALUES
    ('tenant-test-a', 'order-test-a-001', 'customer-test-001', 'SHIPPED', 'SKU-DEMO'),
    ('tenant-test-b', 'order-test-b-001', 'customer-test-002', 'CREATED', 'SKU-DEMO');
~~~

**Giả định:** schema thật có các trường/constraints như ví dụ và cho phép omitted columns mặc định/NULL. Đây chỉ là ví dụ minh họa, cần sửa cho khớp migrations. Kịch bản T0 này **không cần contactEmail, address, identityDocument hoặc paymentToken**; đừng thêm chúng chỉ để “đầy đủ dữ liệu”.

### Test data có nhiều tenants

Đối với RLS hoặc object authorization, cần seed ít nhất các tenant/owner scenarios để chứng minh **principal A không đọc được B**. Cần kết hợp fixture T0 với trusted authentication test identities, không dựa vào tenantRef tự khai trong request. Nếu raw production snapshots dùng để test RLS thì bản thân hoạt động test lại tạo rủi ro không cần thiết.

### SQL fixtures không nên chứa secrets

Không để **real DB credentials, OAuth refresh tokens, API keys hoặc payment secrets** trong INSERT, DDL, migrations hay dump. Kể cả seed dữ liệu xấu phục vụ DLP/secret detection cũng dùng **inert canary**, có nhãn riêng và outbound connection chặn.

## 22. Spring Boot integration tests và Testcontainers

Testcontainers cho phép khởi tạo **database/container riêng cho test**, phù hợp việc dùng fixtures synthetic. Nhưng container mới không tự làm dữ liệu an toàn: nếu test khôi phục raw production dump vào container thì vẫn là raw production copy.

### Mô hình integration test

~~~text
@SpringBootTest
  -> Start test-only PostgreSQL container
  -> Apply versioned migrations
  -> Insert minimal synthetic fixtures using test factory
  -> Execute API/repository with test principals
  -> Assert allowed and denied paths
  -> Inspect output/log artifacts for forbidden fields
  -> Cleanup database/volumes/artifacts
~~~

### Java skeleton có cảnh báo về version

~~~java
package com.example.testing.integration;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class OrderRepositoryIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("testdb")
            .withUsername("fixture_test_user")
            .withPassword("inert-test-only-password");

    @DynamicPropertySource
    static void dataSource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void usesSyntheticSeedAndNarrowQueries() {
        // Test migrations/fixtures và assertions theo schema thực tế.
        // Không kết nối hoặc restore từ production.
    }
}
~~~

**Lưu ý:** đoạn code là skeleton phục vụ kiến trúc, không phải bộ test hoàn chỉnh; version dependencies/Testcontainers/Spring Boot phải phù hợp project và được đánh giá bảo mật. Inert test-only password chỉ có ý nghĩa khi **container không expose ra ngoài**; không dùng credential này cho môi trường thật.

### Cách kiểm soát vùng chạy

- Test database phải có **test-only service identity và network scope**.
- Chặn truy cập từ CI đến **production DB, email/SMS/payment endpoints và SaaS không duyệt** khi có thể.
- Không cho test loader nhận file backup tùy ý bằng path hoặc URI không được kiểm soát.
- Artifact/volume cleanup cần được test theo CI runner behavior; **container stopped** không đồng nghĩa host volume/snapshot đã bị xóa.
- Không ghi DB password hoặc connect URI chứa credential vào CI logs.
- Kiểm tra image registry, versions và external dependencies; **synthetic fixture không loại trừ supply-chain risk**.

## 23. Test fixtures cho REST, GraphQL, gRPC và messaging

Mỗi giao diện nên có **fixture phù hợp contract**, không dùng một full CustomerEntity cho mọi test.

| Interface | Fixture cần | Những gì không nên tự mang theo |
| --- | --- | --- |
| **REST** | Minimal request/response DTO, success/error variants | Full entity, token, contact fields không dùng. |
| **GraphQL** | Allowed selection set, nested/alias deny cases | Production profile hoặc data loader dumps. |
| **gRPC/Protobuf** | Versioned messages với fields được phê duyệt | Legacy unknown raw fields trong replay. |
| **Kafka/message broker** | EventId, eventType, status, synthetic entityRef | Entire source entity, raw before/after images. |
| **Webhook** | Approved recipient schema và inert delivery target | Real merchant/customer webhook URL. |
| **SSE/WebSocket** | Synthetic state transitions và revocation cases | Long-lived raw session history. |
| **AI tool response** | Order status/ETA và synthetic retrieval docs | Raw full customer profile, confidential tickets. |

### Fixture phải chứng minh negative scenarios

Một GraphQL test có thể yêu cầu **field không được phép** nhưng fixture của record vẫn T0. Test cần xác minh policy trả deny/omit an toàn; không phải đưa một giấy tờ thật vào fixture để chứng minh cấm đọc identityDocumentRef.

### Message replay

Một fixture event ở schema v1 có thể chứa field đã bị loại ở v2. Khi test migration/replay, dùng **synthetic v1 payload**; không tự trích historical production broker events. Phải kiểm tra consumer không tự nới quyền khi gặp unknown fields.

## 24. Test fixture classification trong CI/CD

CI tạo nhiều **copies**: checkout Git, cache dependencies, build artifacts, reports, screenshots, test database, log, container volume và artifact uploads. Dù test data đầu vào đã được mask, những artifacts này cần được inventory và xử lý theo policy.

### Các điểm cần gate

| Điểm CI | Chính sách tối thiểu |
| --- | --- |
| **Pull request** | Kiểm tra fixture source, manifest, secrets/PII patterns và newly added fields. |
| **Repository scanning** | Source/data classification scan với ngoại lệ canary có scope; không bypass all. |
| **Build/test execution** | Job credentials giới hạn, network egress và test identities. |
| **Artifact upload** | Chỉ approved reports/screenshots, field-level sanitization và TTL. |
| **Test failure** | Không dump entire fixture/database row vào stack trace. |
| **Retry** | Không lưu thêm raw retry payload/recordings. |
| **Cache reuse** | Không share sensitive fixture cache giữa repos/tenants/roles. |
| **Fork/untrusted PR** | Không cung cấp production secrets hoặc T2/T3 dataset. |
| **Runner cleanup** | Xóa temp files/volumes và kiểm tra khả năng giữ dữ liệu của platform. |
| **Deploy preview** | Không populate với raw production customer records. |

### Pull request từ người ngoài

Một workflow dành cho PR không tin cậy có thể chạy code bất kỳ từ nhánh của contributor. Không cấp **secret hoặc restricted fixture dataset** cho runner đó chỉ vì test suite cần. Có thể dùng synthetic fixture T0 cho public/untrusted builds, còn integration tests có quyền cao chạy trên **trusted branch/isolated approval gate**.

### Generated artifacts là bản copy

JUnit XML, HTML report, Allure attachments, screenshots, videos và Docker logs có thể tồn tại sau khi job kết thúc. Một fixture T2 bị in vào screenshot không trở thành T0 chỉ vì file là .png; cần kiểm tra artifact before-upload và TTL/download ACL.

## 25. Secret scanning, PII scanning và false positives

Fixture bảo mật thường cố ý chứa chuỗi giống token, email hoặc account ID. Scanner có thể báo finding, nhưng cũng có thể bỏ sót secret thật. Cần **kỹ thuật đánh giá có scope**, không tạo ngoại lệ vô điều kiện “bỏ qua thư mục tests”.

### Những loại finding

| Finding | Hành động phù hợp |
| --- | --- |
| **Verified real secret** | Chặn publish, triage/rotate/revoke theo owner nếu khả năng sử dụng còn tồn tại. |
| **Known inert canary** | Cho phép theo allowlist có ID, pattern và scope cụ thể; vẫn ghi evidence. |
| **Unknown token-like value** | Review, không tự đánh giá giả bằng tên file. |
| **PII pattern in recorded fixture** | Kiểm tra lineage/coverage, quarantine nếu chưa được duyệt. |
| **Undecodable encrypted blob** | DECRYPT_UNAVAILABLE, không tuyên bố CLEAN. |
| **Scanner unavailable** | Fail safely cho external publish/shared CI, có review theo policy. |
| **Public examples có email domain thật** | Thay bằng reserved example/test domain và chặn outbound. |

### Scanner cũng là nơi nhận dữ liệu

Một SaaS secret/PII scanner có thể đọc nội dung repo, uploads hoặc artifacts. Với T2/T3, cần xét **recipient, purpose, region, retention, logs và contract** trước khi gửi. Dùng local/approved scanning khi thích hợp; không gửi raw production-derived fixtures sang dịch vụ chưa được xét duyệt chỉ để phân loại chúng.

### Suppression có thời hạn

Nếu test cần canary trông giống secret, suppression phải có **fixtureRef, ruleRef, scope, owner, reason, review trigger và không mở rộng sang files khác**. Không thêm global ignore-all cho tests. Khi canary bị copy vào nơi khác, suppression ở repo gốc không tự cấp phép copy đó.

## 26. Test fixtures và môi trường development dùng chung

Một developer laptop, shared QA cluster hoặc ephemeral preview có **threat model khác nhau**. Classification phải dẫn đến **per-environment allowed tier và access policy**.

| Môi trường | Dữ liệu nên ưu tiên | Điểm rủi ro |
| --- | --- | --- |
| **Local dev** | T0 synthetic, T1 controlled synthetic | IDE plugins, local backups, screen sharing, logs. |
| **Unit CI** | T0/T1 theo test | Untrusted PR, shared runner, artifact uploads. |
| **Integration CI** | Synthetic + isolated test DB/broker | Container volumes, network egress, credentials. |
| **Shared QA** | Synthetic/approved T2 subset có điều kiện | Nhiều teams, SaaS tools, snapshots, access creep. |
| **Staging/preproduction** | Synthetic hoặc production-derived đã duyệt | Cấu hình gần production nhưng kiểm soát khác. |
| **Performance lab** | Generated distribution/rate scenarios | Outbound emails/payments, volume and DoS. |
| **Security test lab** | Inert attack strings/canaries | Không dùng exploit-bearing credentials/real secrets. |
| **Demo/sales sandbox** | Public-safe synthetic | Khách/đối tác có thể tải/copy screenshots, exports. |
| **Forensic isolated reproduction** | Chỉ exception case-scoped nếu cần | T3/raw access, legal/incident evidence, restricted lifecycle. |

### “Environment=staging” không hạ classification

Nếu staging chứa raw production records, phải quản lý mức bảo vệ của raw records, dù staging có tên “test”. Không dùng production backup làm seed mặc định chỉ vì kiến trúc staging giống production.

### Dữ liệu demo

Demo có thể được phát qua webinar, ảnh chụp, public links hoặc video recording; do đó cần **T0 content được review**. Một demo sandbox sử dụng production-like data T2 là đường disclosure dễ bị bỏ qua.

## 27. Local developer workflow và AI coding assistants

Fixture có thể bị đọc bởi **IDE indexer, local code search, cloud coding assistant, issue attachments, chat prompts và automated debugging tools**. Nếu developer dùng T2/T3 thì bản sao có thể vượt quyền/region đã duyệt.

### Các quy tắc thực dụng

- Dùng **T0/T1 fixture** khi chia sẻ snippets với công cụ AI/hỗ trợ code.
- Không paste raw tickets, HAR, screenshots, dumps hoặc identity documents vào prompt hoặc issue.
- Với công cụ bên ngoài, đánh giá **data recipient, storage/training settings, retention và permissions** trước khi truyền dữ liệu hạn chế.
- Không tin “đã băm email” là đủ để công bố nếu output vẫn linkable.
- Khi cần tái hiện bug, chia sẻ **minimal synthetic reproduction** với scenario metadata thay raw source.
- Bảo đảm sample config sử dụng **placeholder inert** thay production secrets, URLs hoặc customer identifiers.

### Lộ dữ liệu qua terminal output

Một bài test fail có thể in nguyên JSON request/response khi debug, rồi output đó được đưa vào công cụ phân tích hoặc AI. Hạn chế **assertion messages, test runner verbosity, ORM SQL binds và HTTP wire logging**. Không để classification chỉ bảo vệ file fixture mà bỏ qua output của test.

## 28. Dữ liệu fixtures trong logs, traces và crash reports

T0/T1 synthetic có thể phù hợp để log một phần trong test, nhưng **loggers không biết mọi fixture đều giả**. Một pipeline dùng chung có thể nhận T2/T3 trong tương lai, do đó nên dùng defaults an toàn.

### Những nơi có thể lộ

| Đường ghi | Rủi ro | Kiểm soát |
| --- | --- | --- |
| **JUnit assertion failure** | Expected/actual chứa full object | Assert reason/path/count thay raw record. |
| **Mock HTTP tracing** | Authorization/Cookie/body được dump | Field allowlist và inert test header. |
| **Database SQL logging** | Bind params chứa raw source | SQL template/status/time, không in sensitive values. |
| **CI console** | Dữ liệu xuất hiện ở build log chung | Logger policy, artifact scanning và access TTL. |
| **Screenshot/report** | DOM/PII được chụp và share | Synthetic accounts, restricted attachments. |
| **APM/error tracker** | Test request bodies được vendor thu | Disable raw capture hoặc pre-ingest minimization. |
| **Crash/core dump** | Memory dump chứa raw fixture | Hạn tạo/đọc/retention theo tier. |
| **Broker DLQ** | Message bị retry và lưu lâu | Event contract tối thiểu và queue TTL/ACL. |

### “An toàn ở source” khác “an toàn ở sink”

Một synthetic fixture T0 không nên dùng để **biện minh bật response-body logging mặc định** cho toàn test cluster. Nếu cùng config được tái sử dụng trong môi trường có data thật, control phải an toàn khi input classification tăng.

### Structured test telemetry

Ưu tiên **fixtureRef, scenarioRef, caseRef, outcome, schemaVersion, errorCode, duration và correlationRef opaque**. Không tự ghi toàn customer DTO, query result hoặc raw request body vào mỗi failure.

## 29. Fixture bundles, package registries và chia sẻ giữa nhóm

Một bộ fixtures có thể đóng gói thành **JAR test-fixtures, npm fixture package, Docker image, object archive hoặc sample project**. Khi publish, tất cả child files và metadata cần cùng được review.

### Checklist trước publish

1. Có **manifest fixture refs, generator versions, categories, owner và intended recipients**?
2. Không chứa production credentials, recorded tokens, raw PII, hidden PDFs/media metadata?
3. Source/derived provenance rõ; tất cả nested/archived files được inspect theo phạm vi?
4. Package chỉ chứa **T0/T1 theo policy**, không vô tình bundle T2/T3.
5. Changelog nêu **new fields/datasets** và tương thích fixture contract.
6. Artifact có quyền đọc/download, region và retention phù hợp?
7. Có **SBOM/supply-chain review** khi package thực thi code hoặc kéo dependencies?
8. Nếu phát hiện leak, biết **package versions, mirrors, caches và consumers** để xử lý?

### Immutable versions

Đã publish artifact chứa PII rồi xóa file ở HEAD không làm mọi **version/caches/forks** biến mất. Cần version-level inventory, revocation/replacement strategy và incident response; không tuyên bố cleanup hoàn tất khi registry vẫn cho download bản cũ.

## 30. Retention và deletion của fixture theo vòng đời

Không có thời hạn chung cho mọi fixture. **T0 source fixtures** có thể được giữ theo lifecycle của project nếu thật sự cần; **T2/T3 runtime copies** cần retention/purpose/hold khác và thường phải được hạn chế hơn.

| Tài sản | Retention cần xác định | Lưu ý |
| --- | --- | --- |
| **Synthetic source file** | Gắn với test contract/project lifecycle | Xóa phiên bản không còn dùng nếu chứa dữ liệu không phù hợp. |
| **Generated dataset output** | Giữ đến hết run hoặc theo nhu cầu tái hiện có scope | Không lưu vô hạn vì dễ tái tạo. |
| **Masked production-derived fixture** | Theo approved test purpose/expiry | Không kéo dài khi CI cần cache. |
| **Raw staging/extract** | TTL rất ngắn theo policy và quan hệ dependency | Tách quyền, record copy lineage và verify disposal. |
| **CI logs/reports/screenshots** | Artifact TTL và access policy | Có thể giữ nội dung T2/T3 nếu test fail. |
| **Database/container volumes** | Cleanup sau run, verify theo runner/provider | Container stopped ≠ volume erased. |
| **Kafka/DLQ/replay history** | Event retention và consumer purpose | Bản retry giữ body/headers khác primary event. |
| **Cloud test bucket** | Object versions, snapshots và lifecycle rules | Delete marker ≠ mọi version đã bị xử lý. |
| **Vendor testing SaaS** | Contract retention/deletion/attestation | Khách hàng có thể không quan sát backup nội bộ. |
| **Incident evidence** | Scoped hold/forensic needs nếu có | Không dùng giữ mọi raw fixture vô hạn. |

### Trigger và xử lý khi mục đích kết thúc

Một fixture T2 chỉ được duyệt cho **case reproduction** có thể phải bị thu hồi khi bug được khắc phục và evidence review hoàn tất. Không tự reset expiry vì file được tải lại, hay vì người dùng chạy test thêm lần nữa; cần **approval mới khi mở rộng purpose/scope**.

### Xóa ở nhiều bề mặt

Disposal có thể cần **repo artifact, object version, test DB/volume, cache, screenshot, CI archive, vendor copies và local developer downloads**. Không báo “xóa toàn bộ” nếu chỉ xóa thư mục workspace. Ghi **EXECUTED/VERIFIED/PROVIDER_ATTESTED/PENDING/EXCEPTION** theo khả năng chứng minh.

## 31. Fixture manifest JSON: classification phải có bằng chứng và version

Manifest là **metadata theo một fixture version cụ thể**, không phải giấy chứng nhận mọi file cùng tên đều an toàn. Cần liên kết **artifact identity/hash, schema, nguồn, classification, transformation, owner, purpose, allowed recipients, scan/verification evidence và lifecycle**.

~~~json
{
  "fixtureRef": "ORDER_STATUS_CASES",
  "fixtureVersion": "2.0.1",
  "artifactRef": "artifact-opaque-0042",
  "artifactSha256Ref": "sha256-of-reviewed-artifact-stored-in-registry",
  "sourceMode": "HANDCRAFTED_SYNTHETIC",
  "sourceRef": "approved-order-status-fixture-factory",
  "sourceSchemaRef": "ORDER_STATUS_FIXTURE_SCHEMA@2",
  "generatorVersion": "2.0",
  "provenanceAssurance": "VERIFIED_SYNTHETIC",
  "contentClassification": {
    "labelVocabularyRef": "DATA_LABELS@2",
    "sensitivityFloor": "INTERNAL",
    "categoryRefs": [
      "LINKABLE_SYNTHETIC_REFERENCE",
      "OPERATIONAL_STATE",
      "SYNTHETIC_TIMESTAMP"
    ],
    "unknownFieldCount": 0
  },
  "fixtureHandlingTier": "T0_SAFE_SYNTHETIC",
  "approval": {
    "ownerRef": "order-test-owner",
    "purposeRef": "ORDER_STATUS_TRANSITION_TEST",
    "decisionRef": "fixture-approval-opaque-28",
    "policyRef": "TEST_FIXTURE_CLASSIFICATION@3",
    "approvedEnvironments": ["LOCAL_UNIT", "TRUSTED_CI"],
    "approvedRecipients": ["ORDER_PLATFORM_ENGINEERING"]
  },
  "verification": {
    "sourceLineageReviewRef": "source-review-opaque-21",
    "schemaValidationRef": "schema-test-opaque-10",
    "contentScanRef": "scan-opaque-20",
    "coverageState": "COMPLETE_WITHIN_DECLARED_SCOPE",
    "syntheticCollisionCheckRef": "collision-check-opaque-7",
    "verifiedAt": "2026-11-30T08:00:00Z"
  },
  "lifecycle": {
    "retentionPolicyRef": "EPHEMERAL_TEST_OUTPUT",
    "copyLineageRef": "fixture-copy-graph-opaque-12",
    "currentState": "ACTIVE"
  }
}
~~~

### Không ghi sai ý nghĩa của hash

**artifactSha256Ref** là tham chiếu tới digest dùng để gắn evidence với bytes đã review; nó **không ẩn danh nội dung** và không chứng minh fixture không chứa PII. Với tập dữ liệu nhỏ/dễ đoán, hash còn có thể cho phép đối chiếu. Không nên lưu raw hashes của dữ liệu cá nhân như một phương án loại bỏ classification.

### Label và assurance là hai trục

Fixture có thể **provenance=VERIFIED_SYNTHETIC** nhưng content vẫn thuộc nhóm test credential theo hợp đồng bảo vệ riêng. Một **production-derived fixture đã biến đổi** vẫn cần giữ source classification và transformation evidence cho đến khi có quyết định output phù hợp. Không gộp thành isSafe=true.

### Thay đổi dù chỉ một field

Nếu generator bổ sung nested JSON path, fixtureVersion/artifact hash phải đổi và **classification/field necessity review** được chạy lại theo policy. Một manifest cũ không còn là bằng chứng cho output mới.

## 32. Policy-as-data: điều kiện sử dụng fixtures theo tier, environment và purpose

YAML sau là **mô hình policy minh họa**, không phải cú pháp tự động của GitHub Actions, GitLab, Jenkins, JUnit hoặc Spring Boot. Nó cần được hiện thực bằng **catalog, CI rules, IAM, scan/approval services và runtime data boundaries**.

~~~yaml
testFixtureClassificationPolicy:
  policyId: TEST_FIXTURE_CLASSIFICATION
  version: "3.0"
  approvalState: APPROVED
  dataGovernanceRole: privacy_data_governance
  securityReviewerRole: appsec
  fixtureOwnerRole: test_data_owner
  sourceDataOwnerRole: source_data_owner
  taxonomyRef: DATA_LABELS@2
  allowedPurposeRegistryRef: APPROVED_TEST_PURPOSES
  trustedFixtureRegistryRef: FIXTURE_PROVENANCE_CATALOG

  classification:
    requireSourceAndOutputProvenance: true
    requireContentAndCategoryLabels: true
    separateSensitivityFromHandlingTier: true
    bindLabelToExactArtifactVersion: true
    prohibitClientClaimedClassificationDowngrade: true
    unknownSourceAction: RESTRICT_AND_REVIEW
    unknownContentAction: RESTRICT_AND_REVIEW
    prohibitAnonymousClaimFromMaskingAlone: true

  defaultSource:
    preferHandcraftedOrRuleGeneratedSynthetic: true
    requireMinimalFieldsAndRecordCount: true
    requireNonDeliverableContactValues: true
    prohibitRealActiveCredentials: true
    requireOutboundSideEffectIsolation: true
    requireDeterministicContractAndVersionWhenUseful: true

  sourceDerivedException:
    requireApprovedBusinessNecessity: true
    requireSourceOwnerAndSecurityReview: true
    requireScopedSourceRowsAndFields: true
    requireRestrictedStagingAndCopyLineage: true
    requireMaskingTransformManifest: true
    requireRiskOfReidentificationAssessment: true
    requireTestUtilityAndIntegrityVerification: true
    requireExplicitExpiryAndRenewal: true
    prohibitRawCopyToDeveloperLaptopByDefault: true

  environmentRules:
    localDeveloper:
      allowedTiers: [T0_SAFE_SYNTHETIC, T1_CONTROLLED_SYNTHETIC]
    untrustedPullRequestCi:
      allowedTiers: [T0_SAFE_SYNTHETIC]
      exposeProductionSecrets: false
    trustedIntegrationCi:
      allowedTiers: [T0_SAFE_SYNTHETIC, T1_CONTROLLED_SYNTHETIC]
      requireNetworkEgressPolicy: true
    sharedQa:
      allowedTiers: [T0_SAFE_SYNTHETIC, T1_CONTROLLED_SYNTHETIC]
      productionDerivedRequiresException: true
    isolatedSensitiveReproduction:
      allowedTiers: [T0_SAFE_SYNTHETIC, T1_CONTROLLED_SYNTHETIC, T2_DERIVED_RESTRICTED]
      rawT3RequiresCaseScopedApproval: true
      requireRestrictedPrincipalAndRegion: true
      requireRuntimeAccessAudit: true
    publicDemo:
      allowedTiers: [T0_SAFE_SYNTHETIC]
      requirePrePublishReview: true

  distribution:
    requireApprovedRecipientAndPurpose: true
    requireArtifactScanBeforePublish: true
    prohibitUnknownOrRawSensitiveFixturesInSharedPackages: true
    requireCopyLineageForExportsAndSaasTools: true
    requireNetworkAndApiDestinationAllowlist: true
    prohibitUnreviewedAiToolingUpload: true

  runtime:
    prohibitProductionDatabaseConnectionsFromTestJobs: true
    prohibitRealEmailSmsAndPaymentSideEffects: true
    requireTestOnlyCredentialsAndTenantScopes: true
    requireSafeLoggingAndErrorOutputs: true
    requireEphemeralVolumeAndArtifactReview: true
    requireCleanupAndExpiryVerification: true

  lifecycle:
    requireRetentionPolicyPerFixtureAndCopy: true
    requireSourceCorrectionAndDeletionImpactReview: true
    requireValidHoldScopeBeforeDisposal: true
    requireRestoreTimeCurrentPolicyReconciliation: true
    prohibitInfiniteRetentionFromFixtureNameOrTier: true

  reviewTriggers:
    - new_fixture_source_or_recording
    - new_sensitive_field_or_nested_path
    - new_external_ci_runner_or_vendor
    - test_generator_or_masking_rule_changed
    - source_data_classification_upgraded
    - raw_sensitive_content_found_in_test_artifacts
    - new_region_tenant_or_copy_destination
    - approved_test_purpose_completed
    - retention_hold_or_deletion_decision_changed
~~~

### Kiểm tra semantics trước khi áp dụng

**T2_DERIVED_RESTRICTED và T3_RAW_SENSITIVE không tự được phép trong mọi isolated lab.** Các hành động trong policy yêu cầu thẩm quyền, nguồn dữ liệu, purpose, access, region, retention và evidence riêng; allowedTiers chỉ là một **điều kiện cần**, không phải permission grant.

### Không có một môi trường an toàn cho mọi nội dung

Một “private CI” vẫn có thể dùng vendor runner và external artifact storage. Khi đổi CI provider, bật AI debugging hoặc thêm video recording, **recipient/copy set đã thay đổi**. Phải xét lại policy, không suy từ tên environment.

## 33. SQL catalog: fixture metadata, decisions và copies

Ví dụ PostgreSQL sau thể hiện **catalog quản trị**, không phải dữ liệu source và không tự thực thi IAM. Quyền catalog cần được bảo vệ vì việc biết những fixture nhạy cảm tồn tại ở đâu cũng có thể là thông tin không công khai.

~~~sql
CREATE SCHEMA IF NOT EXISTS test_data_governance;

CREATE TABLE test_data_governance.fixture_asset (
    fixture_ref             text NOT NULL,
    version_ref             text NOT NULL,
    source_mode             text NOT NULL,
    source_ref              text NOT NULL,
    source_schema_ref       text NOT NULL,
    owner_ref               text NOT NULL,
    purpose_ref             text NOT NULL,
    data_label_ref          text NOT NULL,
    provenance_state        text NOT NULL,
    handling_tier           text NOT NULL,
    current_decision_ref    text NOT NULL,
    artifact_digest_ref     text NOT NULL,
    retention_policy_ref    text NOT NULL,
    reviewed_at             timestamptz,
    PRIMARY KEY (fixture_ref, version_ref)
);

CREATE TABLE test_data_governance.fixture_field (
    fixture_ref             text NOT NULL,
    version_ref             text NOT NULL,
    field_path_ref          text NOT NULL,
    category_ref            text NOT NULL,
    sensitivity_ref         text NOT NULL,
    transform_rule_ref      text,
    review_state            text NOT NULL,
    PRIMARY KEY (fixture_ref, version_ref, field_path_ref, category_ref),
    FOREIGN KEY (fixture_ref, version_ref)
      REFERENCES test_data_governance.fixture_asset (fixture_ref, version_ref)
);

CREATE TABLE test_data_governance.fixture_decision_history (
    decision_ref            text PRIMARY KEY,
    fixture_ref             text NOT NULL,
    version_ref             text NOT NULL,
    action_ref              text NOT NULL,
    policy_ref              text NOT NULL,
    state                   text NOT NULL,
    reviewer_ref            text,
    evidence_ref            text,
    reason_code             text,
    decided_at              timestamptz NOT NULL,
    FOREIGN KEY (fixture_ref, version_ref)
      REFERENCES test_data_governance.fixture_asset (fixture_ref, version_ref)
);

CREATE TABLE test_data_governance.fixture_copy (
    copy_ref                text PRIMARY KEY,
    fixture_ref             text NOT NULL,
    version_ref             text NOT NULL,
    destination_ref         text NOT NULL,
    recipient_ref           text NOT NULL,
    environment_ref         text NOT NULL,
    region_ref              text NOT NULL,
    effective_label_ref     text NOT NULL,
    retention_policy_ref    text NOT NULL,
    disposition_state       text NOT NULL,
    verified_at             timestamptz,
    FOREIGN KEY (fixture_ref, version_ref)
      REFERENCES test_data_governance.fixture_asset (fixture_ref, version_ref)
);
~~~

### Vì sao key gồm fixtureRef + version?

Một fixture version 1 chỉ có order status, còn version 2 thêm contactEmail, không thể dùng **cùng approval** như một asset bất biến. Stable identity và version giúp gắn đúng policy/copy/disposition với **artifact cụ thể**, kể cả khi tên file giống nhau.

### Catalog không chứng minh file được làm sạch

Nếu fixture_asset ghi VERIFIED_SYNTHETIC nhưng file content có raw token, trạng thái governance sai. Cần **scan, structured validation, transform evidence và runtime artifact checks**; không để một YAML manifest tự xác nhận tính an toàn của chính nó.

## 34. SQL truy vấn tìm fixture rủi ro và stale approvals

~~~sql
-- Fixture chưa có mức assurance chấp nhận được cho chia sẻ.
SELECT
    fixture_ref, version_ref, source_mode,
    provenance_state, handling_tier, reviewed_at
FROM test_data_governance.fixture_asset
WHERE provenance_state IN (
    'PROVENANCE_UNKNOWN',
    'SYNTHETIC_UNVERIFIED',
    'RECORDED_UNREVIEWED'
)
   OR reviewed_at IS NULL;

-- Trường/path chưa được duyệt hoặc có category nhạy cảm.
SELECT
    fixture_ref, version_ref, field_path_ref,
    category_ref, sensitivity_ref, review_state
FROM test_data_governance.fixture_field
WHERE review_state <> 'APPROVED'
   OR category_ref IN (
       'AUTH_SECRET',
       'IDENTITY',
       'CONTACT',
       'PAYMENT'
   );

-- Copy đang tồn tại ở môi trường chia sẻ và chưa được xác minh.
SELECT
    copy_ref, fixture_ref, version_ref,
    destination_ref, environment_ref, disposition_state
FROM test_data_governance.fixture_copy
WHERE environment_ref IN ('PUBLIC_DEMO', 'UNTRUSTED_CI', 'SHARED_QA')
  AND (
      verified_at IS NULL
      OR disposition_state IN ('UNKNOWN', 'REVIEW_REQUIRED', 'PARTIAL')
  );

-- Một fixture có nhiều bản copy với các label hiệu lực khác nhau.
SELECT
    fixture_ref, version_ref,
    COUNT(DISTINCT effective_label_ref) AS label_variants,
    COUNT(*) AS known_copies
FROM test_data_governance.fixture_copy
GROUP BY fixture_ref, version_ref
HAVING COUNT(DISTINCT effective_label_ref) > 1;
~~~

### Truy vấn là tín hiệu, không phải kết luận

Hai copies có label khác nhau có thể là **một bản raw T3 và một bản synthetic output đã được review**, hoặc là lỗi propagation. Cần xem **transform lineage, bytes, category, decision và destination access**. Tương tự, không tìm thấy copy trong catalog không chứng minh nó không tồn tại ở Git forks, runner caches hoặc vendor.

### Staleness của approval

Một decision còn hiệu lực trên giấy nhưng **generator, source schema, masking logic hoặc retention policy** đã thay đổi thì cần revalidate. Catalog phải so **observed revisions** từ trusted registries, không suy mọi approval cũ đều áp cho artifact mới.

## 35. Pseudocode: classify fixture trước commit, publish hoặc sử dụng

~~~text
function classifyFixture(fixtureRef, exactArtifactVersion, actor, destination):
    assertAuthenticated(actor)
    assertAuthorized(actor, "REQUEST_FIXTURE_CLASSIFICATION", fixtureRef)

    artifact = trustedArtifactRegistry.resolveExactVersion(
        fixtureRef, exactArtifactVersion
    )
    if artifact is null:
        return RESTRICT("ARTIFACT_IDENTITY_UNKNOWN")

    source = trustedProvenanceRegistry.resolve(artifact)
    purpose = trustedTestPurposeRegistry.resolveApproved(artifact.purposeRef)
    if source is null or purpose is null:
        return RESTRICT_AND_REVIEW("SOURCE_OR_PURPOSE_UNKNOWN")

    schema = trustedFixtureContractRegistry.getApprovedSchema(
        artifact.schemaRef
    )
    if schema is null or artifact.hasUnreviewedFieldPaths(schema):
        return RESTRICT_AND_REVIEW("SCHEMA_OR_FIELD_DRIFT")

    contentFinding = trustedScopedScanner.inspect(
        artifact.bytes, artifact.format, source.context
    )
    if contentFinding.coverageIncomplete:
        handlingFloor = trustedClassificationPolicy.fallbackForUnknown(source)
    else:
        handlingFloor = trustedClassificationPolicy.compose(
            source.sensitivity,
            contentFinding.categories,
            source.linkabilityAndRecordClassRestrictions
        )

    if source.originatedFromProduction:
        transform = trustedTransformRegistry.getEvidenceForExactArtifact(artifact)
        if transform is null or not trustedReview.approvedPrivacyAndUtility(transform):
            return RESTRICT_AND_REVIEW("DERIVATION_NOT_VERIFIED")

    tier = trustedFixtureTierPolicy.decide(
        handlingFloor, source.provenanceAssurance,
        contentFinding, purpose
    )
    if not trustedDestinationPolicy.allowed(
        tier, purpose, actor, destination
    ):
        return DENY("DESTINATION_NOT_APPROVED")

    decision = trustedFixtureGovernance.recordVersionedDecision(
        artifact, source, contentFinding, tier, destination
    )
    if not decision.persistedAndAudited:
        return RESTRICT("DECISION_REGISTRATION_FAILED")

    return APPROVED_WITH_SCOPE_AND_EXPIRY(decision.ref)
~~~

### Không dựa vào self-attestation không xác minh

Việc một người tự đặt sourceMode=SYNTHETIC hoặc tên file fake_customers.json **không thể tự hạ nhãn**. Cần generator provenance, content evidence và owner decision. Nếu content scanner không đọc được nested archive, **không đánh dấu CLEAN**.

### Ranh giới khi CI không thể đọc artifact

Một bài test có fixture encrypted mà scanner không decrypt được cần báo **DECRYPT_UNAVAILABLE/REVIEW_REQUIRED**. Không cấp quyền chung cho scanner vào mọi production keys; có thể dùng **approved local inspection**, restricted staging hoặc thay bằng T0 synthetic để tránh mở rộng access.

## 36. CI gate: quyết định trước khi fixture ra khỏi boundary

CI nên kiểm tra cả **nguồn file, manifest, category, actual content và các output artifacts**. Không chỉ kiểm tra tên thư mục hoặc một regex cho token.

### Luồng pipeline gợi ý

~~~mermaid
flowchart TD
    PR["PR / fixture generation / recorded sample"] --> LIST["Enumerate exact files and versions"]
    LIST --> PROV["Check provenance, contract and approvals"]
    PROV --> SCAN["Scoped secret/PII/media scan"]
    SCAN --> DIFF["Schema + field classification diff"]
    DIFF --> POLICY{"Policy allows intended CI/recipient?"}
    POLICY -->|No| DENY["Block publish; safe diagnostics"]
    POLICY -->|Yes| TEST["Run tests in isolated environment"]
    TEST --> OUT["Scan logs, screenshots, reports, artifacts"]
    OUT --> ODEC{"All output copies compliant?"}
    ODEC -->|No| Q["Quarantine and incident/review"]
    ODEC -->|Yes| SHARE["Publish approved minimal artifacts"]
    SHARE --> TTL["Register retention/expiry and copy evidence"]
    DENY --> REVIEW["Owner review and remediation"]
    Q --> REVIEW
~~~

### Pseudocode release gate

~~~text
function permitTestJob(jobRef, fixtureRefs, actor):
    job = trustedCiRegistry.resolveJob(jobRef)
    environment = trustedEnvironmentRegistry.resolve(job.runnerAndNetwork)
    if job.isUntrustedPullRequest:
        assertNoSensitiveSecretsExposed(job)

    for ref in fixtureRefs:
        artifact = trustedFixtureRegistry.getExactVersionAndDigest(ref)
        classification = trustedDecisionRegistry.currentFor(artifact)
        if classification is null or classification.stale:
            return BLOCK("FIXTURE_DECISION_MISSING_OR_STALE")
        if not trustedPolicy.allows(
            classification,
            job.approvedTestPurpose,
            environment,
            job.outputRecipients
        ):
            return BLOCK("FIXTURE_TIER_OR_RECIPIENT_NOT_ALLOWED")

    result = executeIsolatedTestWithMinimalFixtureAccess(job, fixtureRefs)
    outputs = collectArtifactMetadataAndRunApprovedScans(result)

    if outputs.hasUnexpectedSensitiveContentOrUnknownCopies:
        quarantineOutputsAndNotifyOwner(outputs)
        return BLOCK_ARTIFACT_PUBLICATION("OUTPUT_CLASSIFICATION_FAILED")

    publishOnlyApprovedReports(outputs)
    registerOutputCopyLineageAndExpiry(outputs)
    return COMPLETE_WITH_VERIFIED_SCOPE(result)
~~~

### Hành vi khi fail

**Fail-safe** không nhất thiết có nghĩa dừng toàn bộ build của mọi repository: có thể chạy unit tests T0 trong nhánh không tin cậy và bỏ qua job cần dữ liệu hạn chế. Nhưng **không được tự mở T2/T3 hoặc raw secret cho untrusted runner** để “chạy hết bộ test”.

### Kiểm tra output sau execution

Một số leak chỉ xuất hiện khi test chạy và tạo **test report, screenshot, failed assertion, HTTP recording hoặc crash dump**. Pipeline cần scan **artifact trước publish**; classification input PASS không bảo đảm output copies PASS.

## 37. Java/JUnit: kiểm tra fixture contract và field allowlist

Trong bài test unit, có thể kiểm chứng fixture factory chỉ tạo **những fields được phê duyệt**, không chứa contact/secret dù production entity thêm cột.

~~~java
package com.example.testing.fixtures;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderStatusFixturesTest {
    @Test
    void factoryEmitsOnlyApprovedSyntheticFields() throws Exception {
        OrderStatusFixture fixture =
            OrderStatusFixtures.forCase("shipment-delayed", "SHIPPED");

        ObjectMapper mapper = new ObjectMapper()
            .registerModule(new JavaTimeModule());
        JsonNode json = mapper.valueToTree(fixture);
        Set<String> fields = new HashSet<>();
        json.fieldNames().forEachRemaining(fields::add);

        assertEquals(
            Set.of("orderRef", "status", "updatedAt", "regionBucket"),
            fields
        );
        assertTrue(fixture.orderRef().startsWith("order-test-"));
        assertFalse(json.has("customerEmail"));
        assertFalse(json.has("contactPhone"));
        assertFalse(json.has("deliveryAddress"));
        assertFalse(json.has("paymentToken"));
        assertFalse(json.has("identityDocument"));
    }
}
~~~

**Đây là code ví dụ, chưa được chạy trong project.** Nó giả định có JUnit 5, Jackson Databind và jackson-datatype-jsr310 cùng version phù hợp. Một test root-level fieldset chỉ bảo đảm **shape của fixture T0 này**, không chứng minh các mocks, Testcontainers seed, snapshot files hoặc test reports khác đều không chứa dữ liệu nhạy cảm.

### Negative test cần bổ sung

- Generator tự thêm field chưa có trong contract → **FAIL**.
- Fixture chứa giá trị nhận dạng giống contact thật → **REVIEW/BLOCK** theo approved detector.
- Unknown JSON path xuất hiện từ schema mới → **RESTRICT**.
- Fixture T2 bị nạp vào untrusted PR CI → **DENY**.
- Fixture T0 cố gửi webhook tới endpoint production → **network policy DENY**.
- Error handler in raw fixture vào artifact → **artifact scan FAIL**.
- Test chạy trong parallel workers tạo trùng IDs → isolation/uniqueness test FAIL hoặc namespace bổ sung.
- T2 transform vẫn còn stable source ID → privacy review FAIL, không tự downgrade.

## 38. Contract tests cho HTTP, event, GraphQL và AI fixtures

Fixture đúng source chưa đủ nếu **expected output hoặc recorded response** có trường không được phép.

| Contract | Kiểm tra |
| --- | --- |
| **REST JSON** | Exact field allowlist, nested fields, error body và URI/header metadata. |
| **GraphQL** | Resolver field/nested authorization, alias/fragment, query complexity và selection sets. |
| **gRPC/Proto** | Message version, FieldMask chỉ trong allowed fields, unknown-field handling. |
| **Kafka/AsyncAPI** | Schema version, minimal event payload, subscriber purpose, replay/DLQ. |
| **Webhook** | Recipient-specific fields, no real destination, inert signatures in sandbox. |
| **RAG/AI** | Tool response chỉ có synthetic fields cần thiết, không raw ticket/retrieved source. |
| **UI snapshot** | Data generated from synthetic account, review pixels/DOM/metadata. |
| **Security negative tests** | Inert canary, expected denial, không log raw credential. |

### Test nêu rõ nhãn của expected output

Nếu một test kỳ vọng API trả phone dù use case chỉ cần status, **test fixture có thể củng cố một thiết kế excessive response**. Cần review cả **necessity của expected fields**, không coi “test pass” là proof rằng response contract đã được tối thiểu.

### Mocking không loại bỏ policy của downstream

Khi test một service dùng mock carrier API, cần đảm bảo integration production vẫn có **field-scoped recipient contract**. Mock có thể trả ít fields trong unit test nhưng actual SDK khác; cần integration test với synthetic payload để phát hiện response drift.

## 39. Privacy regression tests cho production-derived fixtures

Một transform pipeline muốn giảm nhãn fixture cần chứng minh **không còn những dữ liệu đã xác định là không được chuyển**, và output còn phù hợp test.

### Phân chia kiểm thử

| Lớp | Kiểm tra | Chưa chứng minh |
| --- | --- | --- |
| **Schema/projection** | Không có các trường cấm hoặc ngoài contract | Free text/LOB không còn PII. |
| **Identifier detection** | Known email/phone/ID/token patterns không có | Không có giá trị biến thể/phi cấu trúc. |
| **Referential integrity** | Foreign keys, uniqueness và state transitions đúng | Không còn linkability với external data. |
| **Collision checks** | Synthetic identifiers không map sang source IDs theo rules | Không có mọi collision trong thế giới thật. |
| **Rare combinations** | Uniqueness/outliers được đánh giá | Đầu ra tự động anonymous. |
| **Text/media inspection** | Named entities, OCR, metadata được review | Tất cả file formats hoặc semantic inference đã được giải quyết. |
| **Distribution/utility** | Test vẫn tái hiện bug/logic đúng | Privacy guarantee. |
| **Lineage/copies** | Raw staging và output có owner/TTL | Không có shadow copy chưa biết. |

### Test transform không dựa vào output count duy nhất

Nếu script báo maskedFields=100%, vẫn có thể giữ **rare customerRef, free text hoặc timestamp**. Cần review tính phù hợp từng field, độ bao phủ detector và khả năng re-identify. Kết quả có thể là **T2 approved with restrictions**, không nhất thiết T0.

### Đừng dùng output làm nguồn cho lần masking tiếp theo vô hạn

Khi một copy được derivation lại nhiều lần, phải giữ **source lineage, transform version và policy revisions**. Nếu mất provenance, không được chỉ dựa tên masked_masked_customers.csv để công bố “đã ẩn danh”.

## 40. Restore, backup và test environments: chống hồi sinh dữ liệu thật

Một bản restore từ production có thể tái tạo dữ liệu đã được correction/deletion sau thời điểm backup. Kể cả sau masking, **test DB dump** có thể chứa trạng thái cũ, và QA có thể chuyển nó sang một môi trường rộng hơn.

### Restore gate

~~~text
Approve restore purpose and exact backup/source version
  -> Resolve classification and record classes at capture
  -> Check current source restrictions, deletion/correction/holds
  -> Restore to private isolated environment
  -> Apply approved projection/masking and current decisions
  -> Validate access, tenant scope, secrets, outbound egress
  -> Register new fixture copy/version/owner/expiry
  -> Only then allow scoped testing
  -> Reconcile disposal across volumes, snapshots and outputs
~~~

### Giới hạn của dữ liệu snapshot

**Snapshot không phải một bộ fixtures được chia sẻ công khai**. Một full DB snapshot có thể chứa nhiều tenant, dữ liệu lịch sử, audit tables, WAL/PITR và secrets; không chuyển cho QA chỉ vì test cần một trường hợp. Nếu cần khôi phục riêng một sự cố, tạo **isolated, case-scoped reproduction** theo approval, không biến thành seed dùng chung mọi sprint.

### Deletion/correction ledger

Khi subject data đã bị xóa hoặc sửa theo quyết định có thẩm quyền, một restore từ backup cũ phải có **replay/reconciliation decisions hiện hành trước khi mở read/export**, trong giới hạn hệ thống cho phép. Không tuyên bố đã xóa mọi bản vật lý chỉ vì job dọn QA hoàn thành; backup/version của vendor có thể có lifecycle riêng.

## 41. Runbook khi tìm thấy dữ liệu thật hoặc secret trong fixture

**Classification incident** ở fixture có thể xảy ra do commit nhầm HAR, copy dữ liệu production vào testcase, log HTTP chứa token hoặc screenshot từ tài khoản thật. Cần xử lý cả **source, lịch sử và tất cả bản sao**.

### Quy trình ứng phó

1. **Triage:** xác định fixtureRef/version, loại dữ liệu, nguồn, thời gian phát hiện, người nhận và confidence. Không paste raw values vào ticket.
2. **Contain:** chặn publish/artifact downloads, thu hẹp repo/CI access nếu cần, ngắt integration/vendored copy tiếp tục nhận raw dữ liệu.
3. **Validate secret impact:** nếu credential còn có thể dùng được, phối hợp owner **revoke/rotate** theo hệ thống và risk; không chỉ xóa file.
4. **Inventory copies:** Git history/forks/clones, artifact registries, CI caches/logs/screenshots, containers, buckets/versions, issues/chat, SaaS vendors và local downloads.
5. **Assess exposure:** ai có thể đọc và ai đã đọc/tải theo evidence; phân biệt **potential access** với **confirmed access**.
6. **Reclassify:** gắn nhãn/source provenance đúng cho artifact và copies, dừng dùng chung T0 nếu thực chất T2/T3.
7. **Remediate:** thay raw fixture bằng synthetic reproduction, scrub logs, hạn quyền/demand disposal đúng policy và valid hold.
8. **Re-check code paths:** vì sao fixture recorder/factory/generator/CI gate không phát hiện? Test cả retry/error.
9. **Verify scoped outcomes:** source fixed, artifact publication blocked, access restrictions, vendor response/evidence và outstanding copies.
10. **Prevent recurrence:** CI policy-as-code, secret canaries, test accounts, source/owner review và periodic drift checks.

### Git history không tự sạch khi xóa file ở HEAD

Thực hiện commit xóa dữ liệu ở nhánh hiện tại **không bảo đảm đã xóa các commit, forks, clones và caches**. Có thể cần quy trình history rewrite/purge phù hợp với tổ chức, đồng thời **rotate secrets** và đánh giá downloads đã có. Không ghi trạng thái ALL_COPIES_VERIFIED_DELETED nếu còn backups/vendor copies chưa có evidence.

### Bằng chứng không được tạo thêm leak

Incident report nên ghi **artifact hash/ref, data category, source/recipient scope, timestamps, policy decisions và review outcome**, không đính kèm raw production sample vào email hoặc chat phổ biến. Nếu cần forensic evidence, giữ trong **restricted evidence store** với purpose/retention/hold riêng.

## 42. Metrics và monitoring cho Test fixture classification

Một chương trình dữ liệu kiểm thử không nên chỉ đo “bao nhiêu files có hậu tố -fake”. Cần đo **tỷ lệ sử dụng synthetic, completeness của provenance, kết quả scan/field review, quyền môi trường, sự tồn tại của copies và độ tin cậy của cleanup**.

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| **Fixture inventory coverage** | Tỷ lệ files/datasets/packages có fixtureRef, owner và source | Unowned fixtures và shadow archives. |
| **Verified synthetic share** | Tỷ lệ test sử dụng T0/T1 đã verify | Test quá phụ thuộc production copies. |
| **Production-derived exception count** | Số T2/T3 fixtures còn hiệu lực, theo purpose | Exception kéo dài không kiểm soát. |
| **Unknown provenance count** | Fixture không biết source/transform | Copy từ HAR/issue chưa qua review. |
| **Classification/version coverage** | Artifact có label gắn exact digest/version | Manifest stale hoặc tên file dùng lại. |
| **Field/schema drift** | New JSON/SQL paths chưa có category/label | Generator/DTO tự thêm trường mới. |
| **Secret/PII scan coverage** | Số bytes/paths/formats đã kiểm tra | Chỉ scan text nhưng có PDF/ảnh. |
| **Scanner failure/unsupported count** | Files không đọc/giải mã được | Báo false-clean hoặc bypass. |
| **Masking residual risk** | Findings/rare combinations còn sau transform | Hạ nhãn không có evidence. |
| **Referential integrity pass rate** | Synthetic IDs/FKs giữ business invariants | Test flakiness hoặc người dùng giữ raw IDs. |
| **Fixture test utility** | Những bug/scenarios cần mô phỏng còn tái hiện được | Masking phá điều kiện kiểm thử, dẫn đến đòi raw data. |
| **T2/T3 in untrusted CI** | Vi phạm môi trường/recipient policy | Runner policy hoặc plugin misconfiguration. |
| **Outbound side-effect violations** | Test gửi email/SMS/payment/webhook ra ngoài | Fake contact trùng thật, egress chưa chặn. |
| **Unexpected CI artifact findings** | Log/screenshot/report có fields ngoài contract | Raw output leak khi test fail. |
| **Copy lineage completeness** | Repo/CI/QA/SaaS/backup có owner và TTL | Data remains outside source registry. |
| **Expired copies awaiting disposition** | Artifact hết hạn chưa xử lý hoặc chưa có evidence | Cleanup job/retention/hold ambiguity. |
| **Restore reactivation failures** | Raw data bị hồi sinh khi test restore | Deletion/correction ledger chưa áp. |
| **Vendor evidence backlog** | Chưa có confirmation scope về copies ở SaaS | Contract/capability gap. |
| **Fixture incident containment delay** | Thời gian chặn publication/credential impact | Runbook hoặc IAM rollback chưa hiệu quả. |
| **Unauthorized fixture download attempts** | Người không có scope thử tải artifact | Shared links, permissions, account compromise. |

### Đo không làm lộ dữ liệu mới

Các metric labels nên dùng **fixtureRef, tier, categoryRef, environmentRef, policyVersion, reasonCode và aggregate counts**. Không nhúng **email, phone, customerRef thật hoặc raw token** vào dashboard và alert. Đối với incident cần điều tra một record, dùng **case-scoped evidenceRef** và authorization riêng.

### Tránh KPI dẫn sai

Một team có thể đạt “100% fixtures synthetic” bằng cách tự ghi sourceMode=SYNTHETIC trong YAML, nhưng vẫn chứa copied production addresses. KPI cần dựa **verified provenance/scan coverage và runtime copy controls**. “0 scanner finding” cũng không đủ nếu detector không hỗ trợ PDF, ảnh hoặc packed archives.

## 43. Ma trận kiểm thử end-to-end cho Fixture classification

| Kịch bản | Kết quả cần đạt |
| --- | --- |
| Handcrafted order-status fixture T0 | Chỉ chứa allowed fields, không PII/secret thật. |
| Fixture factory thêm email dù test không cần | Exact fieldset/contract test FAIL. |
| Developer dùng domain email có thể gửi thật | Contact validation/egress policy yêu cầu sửa hoặc chặn. |
| Test cố gửi SMTP/SMS tới endpoint thật | Network/send-stub gate DENY. |
| Fixture chứa real active API key | Secret scan chặn publish, incident assessment. |
| Inert secret canary trong negative test | Scoped exception/evidence hợp lệ, không ignore toàn repository. |
| Recorded HAR có Authorization header | Quarantine; remove raw before promotion. |
| Mock response được ghi từ CRM production | Source provenance không được tự coi synthetic. |
| Faker generator trùng user ID có thể link thật | Collision/linkability review, không tự hạ nhãn. |
| Stable deterministic seed được reuse giữa tenants | Test isolation phát hiện conflict/cross-tenant join. |
| SQL seed thiếu foreign key mapping sau masking | Referential integrity test fail, không giữ raw ID để chữa. |
| JSON fixture thêm $.customer.identityNumber | Unknown path block/review và schema version increment. |
| Free-text ticket chứa số định danh giả theo format | Detector nhận diện theo coverage; owner review synthetic validity. |
| Free-text ticket chứa tên/PII thật không theo regex | Semantic/content reviewer có thể phát hiện, scan limits nêu rõ. |
| PDF có black rectangle nhưng hidden text chứa PII | Underlying-content test fail. |
| Ảnh sample có EXIF GPS thật | Metadata scan/cleanroom generator review fail. |
| ZIP gồm nested SQL dump ngoài manifest | Archive enumeration phát hiện unknown child file. |
| Encrypted fixture scanner không giải mã được | DECRYPT_UNAVAILABLE, không CLEAN. |
| Scanner chỉ quét 10% subset | Coverage state phản ánh sampling, không 100%. |
| Production-derived data xóa email nhưng giữ quasi-IDs | Reidentification assessment không auto downgrade. |
| Production subset có customerRef thật | T2/restricted handling hoặc tạo synthetic ref mới. |
| Source schema đổi nhưng fixture manifest giữ digest cũ | Artifact/version binding reject stale approval. |
| Một fixture T2 đi vào local dev workspace | Policy chặn hoặc yêu cầu exception theo scope. |
| T2 được dùng trong untrusted PR CI | Không cấp file và không cấp sensitive credentials. |
| CI job chạy mock payment nhưng production endpoint được cấu hình | Network policy chặn side effect và alert. |
| Testcontainers dừng nhưng persistent volume còn | Cleanup verification phát hiện copy orphaned. |
| Test CI fail và in full entity vào JUnit XML | Output artifact scan fail/quarantine trước publish. |
| Screenshot từ real account lọt vào Allure | Artifact classification phát hiện PII và chặn upload. |
| Error tracker tự đính kèm request body | Telemetry path bị phát hiện và giới hạn. |
| AI coding assistant được cấp T2 fixture | Recipient policy deny nếu chưa được duyệt. |
| New UI testing SaaS thu video/screenshot | Vendor/region/retention review trước khi cấp dữ liệu. |
| Fixture repo private bị fork ra ngoài | Inventory/incident xử lý copies theo evidence, không tự xóa được. |
| Git HEAD đã xóa raw file nhưng commit cũ còn | Không báo verified deletion của lịch sử. |
| T2 fixture hết hạn, scheduled job vẫn tái tạo | Expiry/purpose gate chặn generator/run mới. |
| QA restore snapshot cũ chứa deleted contact | Restore-time current decision reconciliation trước serving. |
| Full backup và incremental có nhãn khác nhau | Restore-point handling đủ cho dữ liệu có thể phục hồi. |
| Vendor API không có physical erasure proof | Ghi provider-attested/unknown scope trung thực. |
| Test role không có read permission tải T3 fixture | DENY, audit metadata-only. |
| Một dataset T0 bị mix với raw T3 trong ZIP | Bundle không được giữ nhãn T0; block/tách. |
| Masked output không giữ enough business invariants | Utility test fail; cải thiện synthetic rules thay vì bỏ masking. |
| Tokenization mapping vault bị đưa vào report | Scanner/copy access policy phát hiện và ngăn. |
| Synthetic fixture dùng reserved domain nhưng hệ thống gửi thật | Sandbox egress controls vẫn chặn outbound. |
| Demo artifact dùng image có dữ liệu khách thật | Prepublish review fail, thay bằng synthetic. |
| Classification decision chưa có owner/purpose | RESTRICT_AND_REVIEW, không public/shared export. |

### Phân chia test theo lớp

**Unit:** fixture factory, schema/field allowlist, deterministic IDs, ref integrity và classification rules. **Integration:** SQL seed, Testcontainers, network isolation, auth roles, secret scanner, artifact publisher và copy registry. **End-to-end:** synthetic/tier-appropriate data đi qua **repo → CI → database/API/broker/UI/AI → logs/reports/SaaS → cleanup** với negative access và disposition tests.

### Kiểm thử “không lộ” cần nêu phạm vi

Không thể chứng minh tuyệt đối không tồn tại hidden copy chỉ bằng một regex hoặc test ở 1 runner. Ghi rõ **scanner coverage, allowed file formats, những sinks đã kiểm, thời điểm và quyền quan sát**; nơi provider không thể truy vấn nội bộ thì ghi hạn chế và loại evidence phù hợp.

## 44. Bài tập tình huống: bộ fixture kiểm thử nền tảng giao hàng

Một nhóm phát triển Spring Boot quản lý orders, customer profiles, support tickets và tích hợp carrier/CRM SaaS. Nhóm muốn cải thiện integration tests, nhưng hiện có nhiều bộ dữ liệu lẫn lộn.

### Hiện trạng

~~~text
application:
  services: order-service, customer-service, shipping-service, support-service
  storage: managed PostgreSQL + object storage + Kafka
  environments: developer laptops, shared CI, QA, staging, vendor demo

fixture A: orders-basic.json
  hand-written orderRef, state, timestamps
  no contact/email/phone fields
  stable seed per test suite

fixture B: customers-masked.csv
  source: exported production customers table
  email replaced with hash(customerEmail)
  name changed to "Test User"
  birthDate, postcode, customerRef, orderHistory still real
  masked in a developer laptop script

fixture C: carrier-error.har
  recorded from production HTTP client
  contains Authorization header and query with customer phone
  stored under src/test/resources

fixture D: identity-verification.pdf
  actual customer document with black rectangle covering visible ID
  original text layer and PDF metadata not inspected

fixture E: kafka-order-events.jsonl
  exported from production broker
  includes before/after images, customerRef and contact fields
  kept in CI DLQ for replay tests

fixture F: synthetic-shipment-scenarios.json
  generated from schemas and hand-crafted state patterns
  uses fake non-deliverable email domain
  one test mistakenly hits real SMS vendor endpoint

fixture G: ai-support-evaluation.json
  prompts copied from recent customer tickets
  expected answers include snippets of real messages
  sent to third-party AI evaluation SaaS

shared infrastructure:
  CI runner stores JUnit reports and UI screenshots for a long default period
  one QA job restores a full production DB snapshot for each release
  test database occasionally reused across tenants
  test logs have raw HTTP body capture enabled
  developer assistant may read files in the workspace

events:
  new column identityDocumentRef added to OrderEntity
  privacy team approved contact-data deletion for one subject
  carrier credentials recently rotated after a leak
  vendor demo is scheduled for external participants

team proposal:
  mark entire src/test/resources as SYNTHETIC
  allow all fixtures in CI because only tests read them
  consider hashing/masking enough to call data anonymous
  delete fixture files from main branch after demo
  keep original production snapshot in case a bug returns
~~~

### Nhiệm vụ

1. Phân loại A–G theo **source/provenance, content categories, tier và action**; chỉ ra UNKNOWN.
2. Tìm **data fields không cần cho từng test**, đề xuất projection/synthetic reproduction.
3. Đánh giá **hash email và stable customerRef** có đủ giảm khả năng liên kết không.
4. Kiểm tra **PDF hidden text/metadata, HAR auth headers, Kafka before/after records**.
5. Thiết kế **CI gate** cho untrusted PR, trusted CI và shared QA.
6. Chọn cách **thay production snapshot QA** bằng synthetic/approved subset.
7. Đánh giá **network egress, SMS/email/payment side effects**, secret handling.
8. Mô tả cách xử lý **AI evaluation SaaS** khi prompt chứa ticket thật.
9. Chỉ ra những bản sao ở Git history, caches, logs, screenshots, broker, DB volume và vendor.
10. Thiết kế **fixture manifest, owner, purpose, digest, classification, approval, expiry và copy graph**.
11. Xử lý **deletion/correction ledger** khi restore snapshot cũ.
12. Viết **negative tests** bảo đảm T2/T3 không đi vào PR CI và demo.
13. Lập **incident response** cho carrier credentials/PII đã nằm trong fixtures.
14. Đề xuất metrics và bằng chứng “đã an toàn theo scope” thay cho câu “scanner sạch”.

## 45. Hướng giải tham khảo cho tình huống

### Bước 1 – Phân loại đúng từng fixture

| Fixture | Nhận định | Hành động |
| --- | --- | --- |
| **A: orders-basic.json** | T0 candidate – handcrafted synthetic, không có PII nếu verified | Review schema/seed/collisions, dùng cho unit/CI. |
| **B: customers-masked.csv** | T2/possibly higher handling – production-derived, còn quasi-IDs/stable keys | Quarantine khỏi shared use; source/transform/linkability review, không gọi anonymous. |
| **C: carrier-error.har** | T3/unknown-sensitive – raw production traffic có Authorization | Chặn commit/publish, credential impact assessment, tạo mock synthetic mới. |
| **D: identity-verification.pdf** | T3 raw identity data cho đến khi xác minh khác | Không share, giữ policy nghiêm, tạo document hoàn toàn synthetic để test. |
| **E: kafka-order-events.jsonl** | T3 raw production-derived event history | Restrict, thay bằng minimal synthetic versioned events, dọn DLQ/copies. |
| **F: synthetic-shipment-scenarios.json** | T1 candidate – content fake nhưng flow có side effect thật | Chặn outbound SMS, test-only credentials và environment policy trước approved use. |
| **G: ai-support-evaluation.json** | T3/production-derived tickets dù trình bày dạng prompt | Ngừng chuyển cho vendor nếu chưa duyệt, kiểm kê copies và tạo synthetic evaluation set. |

**Không hạ nhãn toàn thư mục** chỉ vì có fixture A tốt. B–G có nguy cơ khác nhau theo nguồn/nội dung/recipient; tier phải gắn với **đúng artifact version**, không gắn chung một label cho mọi test resources.

### Bước 2 – Thay thế dữ liệu thật bằng tín hiệu test thực sự cần

Với B, nếu test mục tiêu là **sorting, pagination hoặc state transition**, chỉ cần **synthetic keys, status, timestamps và bounded categories**. Nếu test cần ràng buộc dữ liệu cụ thể, tạo **synthetic correlated rows** với FK mapping mới; không giữ birthDate/postcode/orderHistory thật nếu không cần.

Với C, giữ **HTTP method, route template, status/error code, timeout behavior** thay raw headers/body. Với D, dựng **synthetic PDF có text layer giả được kiểm soát**, có watermark test. Với E, dùng **Kafka event fixture tối thiểu** với eventId, orderRef, eventType, eventVersion và ordering để test replay.

### Bước 3 – Cách ly môi trường và chặn side effects

Untrusted PR CI chỉ nhận **T0 đã verify**; integration CI chạy synthetic data trong test containers. Dùng network deny hoặc mock providers để test không gửi **SMS/email/payment/webhook thật**. Đối với F, có email test domain không đủ nếu SDK vẫn gọi endpoint production; cần **test-only credentials, route allowlist và egress controls**.

### Bước 4 – Quản trị source-derived exception

Nếu có case bug không thể mô phỏng bằng synthetic, chủ sở hữu dữ liệu lập **exception** có source scope, fields, records, purpose, transformation, privacy risk review, recipient/environment, expiry và copies. Dữ liệu T2/T3 ở isolated QA với **đúng quyền và hạn dùng**, không đưa vào local repo hay demo.

### Bước 5 – Triage artifacts đã phát ra

Với C/D/E/G, đánh giá **Git history/forks, CI caches/logs/reports, screenshots, broker replay/DLQ, object versions, QA snapshots, developer laptops và AI vendor records**. Nếu carrier credential trong HAR còn hiệu lực hoặc đã từng có khả năng sử dụng, phối hợp owner xác minh trạng thái revoke/rotate sau leak. Không tuyên bố secret không thể bị lộ chỉ vì nó vừa được thay.

### Bước 6 – Restore/deletion

QA không tự restore full production DB làm seed chung. Nếu restore cho mục đích có thẩm quyền, xử lý ở **isolated recovery/test environment**, thực thi **current deletion/correction/hold decisions** trước serving và bảo vệ mọi bản copy. Khi người dùng yêu cầu xóa contact, xóa source hiện tại không làm old snapshot trở thành harmless.

### Bước 7 – AI evaluation

Dừng dùng raw customer ticket prompts khi chưa được phép; xác định vendor recipient, region, retention và copies; tạo **synthetic evaluation prompts và expected answers** có độ khó tương đương, không dùng lại câu chuyện/tên riêng của khách. Nếu dùng production-derived eval set theo ngoại lệ, cần risk/recipient approval và đúng handling tier.

### Bước 8 – Kiểm chứng và báo cáo trung thực

Lập manifest cho A–G và từng bản đã biến đổi; chạy **schema allowlist, content+metadata scans, referential integrity, collision/linkability tests, negative environment checks, network egress tests và output artifact scans**. Báo cáo trạng thái theo từng copy: **QUARANTINED, SOURCE_REPLACED, ACCESS_RESTRICTED, DISPOSITION_PENDING, PROVIDER_ATTESTED hoặc VERIFIED_IN_SCOPE**.

### Bước 9 – Tiêu chí hoàn thành

Được phép mở demo hoặc CI sharing khi **chỉ các T0/T1 đã verify và đúng purpose** đi vào đó; mọi T2/T3 có scope/owner/approval/lifecycle riêng; không còn known raw leaks trong kết quả đã kiểm, và các copies chưa xử lý được ghi rõ. **Không lấy “xóa ở main branch” làm bằng chứng xóa toàn Git history hoặc vendor.**

## 46. Anti-pattern và cách khắc phục

| Anti-pattern | Vì sao không an toàn hoặc không đủ | Cách cải thiện |
| --- | --- | --- |
| Coi thư mục test là PUBLIC | Directory không nói gì về nguồn/nội dung | Classification theo artifact/field/version. |
| Mọi dữ liệu ở staging đều ít nhạy cảm | Có thể là full production copy | Giữ source sensitivity, purpose và controls. |
| Đặt tên fake_customers.csv rồi tự tin dữ liệu giả | File có thể được export từ production | Provenance/scan/owner evidence. |
| Hash email nghĩa là đã anonymous | Dễ dò và có thể join across datasets | Linkability review, tokenization có scope hoặc synthetic. |
| Thay tên thành “Test User” là đủ masking | Còn postcode, dates, history và free text | Field necessity/independent privacy assessment. |
| Giữ stable customerRef thật để test FK | Có thể tra ngược hồ sơ thật | Scoped synthetic refs và referential integrity mapping. |
| Faker tạo số điện thoại ngẫu nhiên là an toàn | Có thể trùng số thật và bị gửi SMS | Inert values, mock/deny outbound. |
| Dùng real API key vì test integration cần | Credential có thể bị lộ và sử dụng | Test-only scoped keys/secrets manager/sandbox. |
| Đưa credential thật vào negative test | Tạo khả năng khai thác không cần | Inert canary không có hiệu lực. |
| Hardcode seed giống nhau trong shared DB | Test có thể ghi đè/đọc chéo fixture | Run-specific namespace và cleanup. |
| Copy production dump lên laptop để mask | Tạo raw local copy rộng quyền | Restricted staging + projection/transform. |
| Coi mọi stat-synthetic output an toàn | Model có thể memorize record hiếm | Privacy/utility risk evaluation. |
| Scanner báo CLEAN nên public | Có thể thiếu OCR/JSON/archives/decrypt | Coverage state + reviewer + policy. |
| Bỏ qua EXIF/text layer | File ẩn PII ngoài phần hiển thị | Content/metadata inspection. |
| Trích HAR thật vào mocks | Headers/query/body có token/PII | Construct synthetic recording from contract. |
| Chỉ đổi response body mà giữ Authorization | Mock vẫn chứa secret | Whole request/response allowlist. |
| Đánh dấu toàn folder T0 vì một file giả | Bundle có T3 bị phân loại sai | Per artifact/version + highest accessible handling. |
| Gắn nhãn bằng comment và không enforce | CI vẫn publish raw artifact | Policy gate + runtime controls. |
| Không version fixture manifest | New fields dùng approval cũ | Exact digest/schema/generator binding. |
| Dùng untrusted PR CI với T2 fixtures | Contributor code có thể đọc/tải | T0-only and no production credentials. |
| Testcontainers làm dataset tự an toàn | Container chứa raw data vẫn nhạy cảm | Synthetic seeding and isolation. |
| Container stopped nghĩa là data erased | Volume/cache/snapshot có thể còn | Cleanup and verify across copies. |
| Cho test kết nối production endpoint | Side effects lên người thật | Network deny + mocks + sandbox. |
| Chỉ test happy path | Leaks xảy ra trong lỗi, retries, report | Negative paths và output scans. |
| Debug log full response để dễ xem | Tạo copy ở log/vendor | Metadata-only structured events. |
| Tắt scanner vì false positive canary | Bỏ lọt real secrets/PII | Scoped suppression có owner/review. |
| Đặt raw customer data vào snapshot tests | Snapshot được chia sẻ/committed | Synthetic fixtures và exact fieldsets. |
| Không scan nested ZIP/package | Hidden dump hoặc metadata có thể lộ | Enumerate all entries + format-aware inspection. |
| Assume binary fixtures không chứa PII | PDF/media/SQLite có thể chứa nhiều dữ liệu | Format-aware classification/coverage. |
| Gửi T2 fixture cho coding assistant không review | Recipient/region mới nhận dữ liệu | T0 reproduction hoặc approved tooling. |
| Retention vô hạn vì bug có thể quay lại | Mục đích đã hết, access creep | Purpose-limited expiry/renewal. |
| Delete file ở Git HEAD là xóa mọi bản | History/forks/caches còn | Incident copy inventory/remediation. |
| Xóa toàn QA backup để đáp ứng một yêu cầu | Có thể phá recovery/hold/dữ liệu khác | Per record/copy decision + restore reconciliation. |
| Hủy key chung để xóa một record | Có thể ảnh hưởng nhiều data assets | Scope/copy/dependency review. |
| Revoke OAuth API và coi vendor copy đã mất | Dữ liệu sync trước đó vẫn có | Vendor disposition workflow/evidence. |
| Một số phần trăm masking được coi là ẩn danh | Chưa xét uniqueness/linkability/inference | Content/privacy threat assessment. |
| Chỉ đo số file có YAML | Manifest có thể stale/sai | Verified provenance và actual test outputs. |
| Tự đổi T3 thành T0 để qua CI gate | Classification authority bị bypass | Independent approval/audit, deny downgrade. |
| Dùng T0 test coverage để khẳng định T2 an toàn | Hai tiers có risk khác nhau | Test scope/assurance gắn exact artifact. |

## 47. Checklist tự đánh giá trước khi sử dụng fixture

- Tôi hiểu **fixture** có thể là file, database state, message, mock, ảnh, report hoặc bản sao runtime?
- Tôi xác định **mục đích kiểm thử** và vì sao từng field/record cần thiết?
- Tôi phân biệt **handcrafted synthetic, generated fake, production-derived, masked, pseudonymized, anonymized và recorded traffic**?
- Tôi không xem environment **dev**, **test** hoặc thư mục **src/test/resources** là yếu tố tự hạ nhãn?
- Tôi biết **T0/T1/T2/T3/TX** chỉ là handling tier minh họa, không thay content classification và recipient rights?
- Fixture có **sourceRef, ownerRef, purposeRef, schemaVersion, generator/transform version, exact artifact identity/digest**?
- Tôi có **provenance assurance** được kiểm chứng, không chỉ khai báo synthetic trong metadata?
- Tôi biết dữ liệu có thể link qua **IDs, quasi-identifiers, rare records, timestamps, joins, auxiliary data**?
- Tôi không coi việc **hash email hoặc xóa tên** là chứng minh anonymous?
- Tôi kiểm tra nested JSON, free text, attachments, PDF text layer, images/EXIF, archives và source recordings?
- Scanner có ghi **coverage, detector limitations, unsupported/decrypt failures** thay vì cờ CLEAN mơ hồ?
- Một fixture chưa biết nguồn hoặc scan chưa đủ có **REVIEW_REQUIRED và protection floor**?
- Tôi có ưu tiên tạo fixture **synthetic từ scenario/contract** thay raw production dump?
- Fixture factory chỉ tạo **fields cần thiết**, không full CustomerEntity hoặc entire DB row?
- Synthetic email dùng **reserved test domains** và không tự gửi mail thật?
- Phone/SMS/payment/webhook tests có **sandbox, mock hoặc outbound network deny**?
- Test identifiers deterministic không bị dùng như **credential hoặc ownership proof**?
- Parallel test runs có namespace/scope để **không dùng chung records giữa tenants/jobs**?
- Seed SQL có đủ foreign keys/business constraints nhưng không nhúng raw PII/secrets?
- Khi cần production-derived data, có **source owner/exception/purpose/scope/expiry/region/access approval**?
- Raw staging được **inventory, protected, logged safely và disposed**, không mask trên developer laptop mặc định?
- Transform có **field projection, masking/tokenization, free text/media handling và linkability tests**?
- Masked output có được **verify data utility** nhưng không vì thế mặc định hạ nhãn?
- Tôi có phân loại **source artifact, derived artifact và các bản copy** riêng?
- Testcontainers/container volumes có **cleanup verification**, không chỉ stop container?
- Test job có bị chặn kết nối tới production DB/real external providers không?
- Untrusted PR runner chỉ nhận **fixtures được phép**, không có T2/T3 hoặc secrets?
- CI có gate **trước publish** cho manifest/provenance, schema drift, scanners và destination policy?
- CI có scan **sau test** đối với JUnit XML, screenshots, logs, videos, exports và archives?
- Test failure message không dump entire fixture/SQL bind values/response body?
- HTTP recordings không chứa Authorization/Cookie và customer payload thật?
- Kafka/DLQ/replay, GraphQL/gRPC test files và AI tool responses có **minimal fields**?
- UI/demo/AI evaluation chỉ sử dụng fixtures đúng **audience và third-party recipient**?
- Tôi có xem xét **IDE plugins, cloud coding assistants, issue tickets và code review attachments** là nơi có thể nhận copy?
- Fixture package/public sample đã kiểm tra **nested files, old versions và artifact caches**?
- Cache/object version/backups/QA exports có owner, approved recipient và retention?
- Fixture T2/T3 khi hết purpose có **expiry/renewal và per-copy disposition evidence**?
- Khi restore backup cũ, có **current deletion/correction/hold reconciliation** trước serving?
- Tôi hiểu **xóa HEAD không xóa Git history/forks/vendor copies**?
- Nếu phát hiện secret thật, có đánh giá **revoke/rotate và access exposure**, không chỉ xóa file?
- Có runbook **contain, inventory copies, reclassify, remediate và verify**?
- Reports không ghi raw PII để chứng minh detector đã tìm thấy PII?
- Tests có bao phủ **negative tier/environment access, unknown fields, scanner failures, media hidden content, outbound side effects và stale approvals**?
- Metrics đo **verified source, classification coverage, linkability residual risk, artifact leakage và cleanup**, không chỉ số fixtures?
- Tôi có thể giải thích **ai phê duyệt một fixture, phiên bản nào, cho test nào, ở đâu, tới ai, trong bao lâu**?
- Tôi có thể chứng minh một fixture **đúng nội dung cần kiểm thử, đúng nguồn và mức bảo vệ, đúng người nhận và đúng vòng đời** trong phạm vi evidence có được?

## 48. Bộ hồ sơ triển khai tối thiểu và kết quả học tập

Một đội muốn đưa **Test fixture classification** vào quy trình phát triển nên có bốn nhóm artifact có thể review:

1. **Fixture inventory và versioned manifests:** fixtureRef, exact digest, source/provenance, data category/label, tier, owner, purpose, generator/transform và schema version.
2. **Policy và approval workflow:** allowed tiers theo môi trường, recipient/region/action, production-derived exceptions, CI gates, scanner coverage và safe fallback khi UNKNOWN.
3. **Technical verification:** synthetic factory, SQL seed/JUnit/Testcontainers examples, schema/field allowlist tests, privacy/linkability and utility checks, network isolation, CI artifact scans.
4. **Lifecycle và incident evidence:** copy graph của Git/CI/QA/logs/SaaS/backup, retention/expiry, current deletion/correction reconciliation, actual disposition và runbook secret/PII leakage.

Nếu thiếu **(1)**, không thể biết dữ liệu từ đâu và phê duyệt áp cho version nào. Nếu thiếu **(2)**, người dùng có thể ghi “fake” để qua build. Nếu thiếu **(3)**, policy không chứng minh bytes thực tại runtime. Nếu thiếu **(4)**, dữ liệu nhạy cảm có thể tiếp tục tồn tại trong artifacts sau khi test kết thúc hoặc bug được sửa.

### Đầu ra học tập cần đạt

Người học có thể **phân loại fixtures theo nguồn gốc và nội dung**, giải thích vì sao synthetic/masked/pseudonymized/anonymized khác nhau, chọn **T0/T1/T2/T3/TX** theo scenario và environment được duyệt, bảo toàn tính thực tế của test bằng factory/SQL seeds không cần PII thật, xây **manifest JSON, policy YAML, SQL catalog, CI gate, JUnit verification và Mermaid workflow**, kiểm soát artifacts/logs/media/AI/vendor, rồi thực hiện **retention, deletion, restore reconciliation và incident response** có bằng chứng.

**Kết luận:** Test fixture classification là một phần của **data protection by design**, không phải thao tác đặt tên sample data. Fixture chỉ thực sự phù hợp khi nó có **nguồn rõ, nội dung tối thiểu, classification và provenance được kiểm chứng, quyền/người nhận đúng purpose, môi trường được giới hạn và vòng đời các bản sao được quản lý**.

