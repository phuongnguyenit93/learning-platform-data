# Kiểm soát Cross-Level Data Flow trong kiến trúc Hierarchical Trust

Một hệ thống có thể bảo vệ tài liệu mật trong cơ sở dữ liệu và vẫn làm rò rỉ tài liệu đó khi dịch vụ tạo bản tóm tắt đưa nội dung vào email công khai. Ngược lại, một biểu mẫu được gửi từ Internet có thể được chuyển thành “cấu hình đáng tin” của ứng dụng chỉ vì đã qua một API nội bộ, khiến dữ liệu ít tin cậy điều khiển thao tác đặc quyền. Cả hai đều là lỗi **cross-level data flow**: dữ liệu hoặc ảnh hưởng của nó đi giữa các cấp bảo vệ mà không qua kiểm soát tương ứng.

**Cross-level data flow (luồng dữ liệu xuyên cấp)** là sự di chuyển, sao chép, biến đổi hoặc sử dụng thông tin giữa **những cấp nhạy cảm hoặc mức tin cậy khác nhau**. Trong mô hình **Hierarchical Trust**, thiết kế phải quyết định **luồng nào được phép, ai có quyền cho phép, thông tin cần giữ nhãn gì sau biến đổi và điểm nào có thể ngăn luồng trái chính sách**. Có hai vấn đề phải phân biệt: **bảo mật thông tin** (tránh dữ liệu cấp cao rò xuống cấp thấp) và **toàn vẹn/độ đáng tin** (tránh dữ liệu nguồn ít tin cậy bị coi là thẩm quyền cấp cao).

Trong module **Secure Design Principles**, bài học vận dụng **least privilege, secure defaults, defense in depth và fail secure** để đánh giá quyết định kiến trúc trước triển khai. Người thiết kế cần nhận diện **trust boundaries**, kiểm soát đường dữ liệu, giảm attack surface của các cơ chế chuyển cấp và xác minh rằng lỗi API, worker, parser hay đường vận hành không làm mất bảo vệ.

**Sau bài học, người học có thể**: mô tả phân cấp bảo mật và toàn vẹn; phân biệt luồng lên/xuống theo từng mục tiêu; mô hình hóa nhãn dữ liệu và ranh giới; thiết kế policy enforcement, declassification, endorsement và provenance; xử lý lưu trữ, truyền thông điệp, dữ liệu dẫn xuất và lỗi; xây dựng test có khả năng phát hiện rò rỉ hoặc “nâng độ tin cậy” không hợp lệ.

## 1. “Level” có nghĩa gì trong Hierarchical Trust?

Một *level* là một mức trong chính sách quản lý dữ liệu hoặc quyền, ví dụ **Public → Internal → Confidential → Restricted** khi xét độ nhạy thông tin. Trong tổ chức khác, cấp có thể là **nguồn chưa xác minh → nguồn đã xác minh → cấu hình đã phê duyệt → hành động production** khi xét toàn vẹn và độ tin cậy. Hai trục này khác nhau:

| Trục | Điều cấp cao biểu thị | Điều cần ngăn | Ví dụ |
| --- | --- | --- | --- |
| **Confidentiality (bí mật)** | Dữ liệu nhạy cảm hơn, ít người được đọc hơn | Rò rỉ dữ liệu nhạy cảm xuống người nhận/cấp thấp | Hồ sơ nhân sự `Restricted` đưa ra trang công khai |
| **Integrity (toàn vẹn/đáng tin)** | Dữ liệu/nguồn có bảo đảm kiểm soát và phê duyệt mạnh hơn | Nội dung chưa xác minh điều khiển hành động cần độ tin cậy cao | JSON từ Internet tự sửa policy triển khai |
| **Privilege (đặc quyền thực thi)** | Actor/service có quyền gây tác dụng lớn hơn | Thành phần ít quyền mượn quyền của thành phần cao hơn | Worker dùng root/KMS admin để xử lý job tự khai |
| **Compartment / tenant / purpose** | Vùng sở hữu hoặc mục đích được phép, *không nhất thiết có thứ tự cao–thấp* | Đưa dữ liệu sang vùng khác chỉ vì nhãn nhạy cảm giống nhau | Tenant A và B đều `Internal` nhưng không được đọc chéo |

Không nên gộp mọi chiều vào một số `trustLevel = 3` rồi kết luận cấp lớn luôn được làm mọi việc. Dữ liệu `Internal` của tenant A và `Internal` của B **không có quan hệ bao hàm** nếu chưa có chính sách chia sẻ. Một tệp bí mật từ nguồn bên ngoài có thể **nhạy cảm cao nhưng tính đáng tin thấp**; không được tự xem là cấu hình chính thức.

### Phân cấp không đồng nghĩa mọi cấp tạo thành một hàng duy nhất

Trong chính sách có **nhãn phân loại và compartment**, các nhãn có thể chỉ **so sánh được từng phần**. Ví dụ một nhân viên có quyền xem `Confidential:HR` không tự có quyền xem `Confidential:Finance`. Khi so sánh khả năng tiếp nhận thông tin, chính sách cần xét **đủ cấp nhạy cảm, tập compartment, tenant, mục đích, quyền và thời hạn**, chứ không chỉ thứ tự số.

### Ví dụ một đối tượng có hai nhãn độc lập

```json
{
  "documentId": "doc-731",
  "confidentiality": "RESTRICTED",
  "compartments": ["HR"],
  "tenantId": "tenant-acme",
  "integrity": "UNVERIFIED_EXTERNAL",
  "origin": "partner-upload",
  "status": "QUARANTINED"
}
```

Đối tượng này cần được bảo vệ như **thông tin nhạy cảm** nhưng nội dung vẫn là **nguồn chưa xác minh**. Không được mở rộng quyền đọc chỉ vì đã upload thành công; cũng không được dùng nội dung làm căn cứ phê duyệt lương hoặc cấu hình hệ thống chỉ vì file đã nằm trong storage nội bộ.

## 2. Luồng “lên” và “xuống”: phải nói rõ trục đánh giá

Trong ngữ cảnh **confidentiality**, ta thường mô tả:

- **Low → High**: đưa dữ liệu ít nhạy cảm vào vùng giữ thông tin nhạy cảm hơn. Về riêng mục tiêu ngăn lộ thông tin, luồng này có thể chấp nhận được, nhưng input vẫn phải được **xác minh và xử lý an toàn**.
- **High → Low**: đưa dữ liệu nhạy cảm tới vùng công khai hoặc ít được phép hơn; có nguy cơ rò rỉ và thường cần **quyết định declassification hoặc policy cho phép rõ**.

Trong ngữ cảnh **integrity**, rủi ro trung tâm ngược lại:

- **Low-integrity → High-integrity**: nội dung chưa tin cậy tác động lên tài sản/quyết định có độ tin cậy cao; cần **validation, endorsement hoặc cơ chế phê duyệt** theo tính chất tác vụ.
- **High-integrity → Low-integrity**: thông tin đáng tin có thể được gửi cho hệ thống ít tin cậy hơn về toàn vẹn, nhưng vẫn phải xem **confidentiality** và hậu quả khi bị sửa/tái sử dụng.

| Luồng | Rủi ro chủ yếu | Ví dụ | Kiểm soát gợi ý |
| --- | --- | --- | --- |
| `Confidential → Public` | Lộ bí mật | Dashboard công khai hiển thị doanh thu khách hàng | Declassification có chính sách, aggregate an toàn, lọc/duyệt |
| `Public → Restricted store` | Input gây hại hoặc bị nâng độ tin cậy | File từ Internet vào kho tài liệu mật | Quarantine, scan/parse giới hạn, giữ nhãn nguồn, authorization |
| `Unverified → Approved config` | Nâng tính tin cậy giả | JSON trong PR tự thành policy production | Validation, review/phê duyệt, provenance và deploy gate |
| `Approved → External API` | Có thể rò dữ liệu dù nội dung đáng tin | Bản ghi nhân sự từ HR gửi dịch vụ email | Xác minh bên nhận, data minimization, kênh/contract hợp lệ |
| `Tenant A → Tenant B` | Sai compartment, dù cùng classification | Report nội bộ A xuất sang B | Explicit sharing grant, ownership, scope, audit |

**Quy tắc quan trọng:** câu “không cho dữ liệu đi lên” hoặc “không cho dữ liệu đi xuống” **không đủ chính xác** nếu chưa xác định *đi lên theo confidentiality, integrity hay privilege*. Một kiến trúc an toàn thường phải thực thi **nhiều chính sách cùng lúc**, không dùng một quy tắc hướng duy nhất.

## 3. Các mô hình học thuật giúp hình dung, không phải cấu hình áp dụng máy móc

Hai mô hình nền tảng hữu ích để hiểu hướng luồng:

### Bell–LaPadula: tập trung bảo mật thông tin

Trong phiên bản mô hình đơn giản hóa với chính sách mandatory confidentiality, hai quy tắc thường được nhớ là:

- **No Read Up:** subject ở cấp thấp không được đọc đối tượng có cấp bảo mật cao hơn.
- **No Write Down:** subject ở cấp cao không được ghi dữ liệu xuống đối tượng cấp thấp, tránh rò rỉ thông tin.

Khi có các compartment, việc cấp độ nào được phép còn phụ thuộc quan hệ bao hàm giữa nhãn và các điều kiện của chính sách. Mô hình này **không tự giải quyết** đầu vào giả, SQL injection, việc phê duyệt dữ liệu hay rò rỉ qua side channel. Trong thực tế, các cơ chế **declassification** được ủy quyền có thể là ngoại lệ được thiết kế ngoài những quy tắc cấm cơ bản.

### Biba: tập trung bảo vệ tính toàn vẹn

Ở dạng **strict Biba** đơn giản, hướng kiểm soát nổi bật:

- **No Read Down:** subject độ toàn vẹn cao không đọc dữ liệu độ toàn vẹn thấp theo cách có thể làm nhiễm quyết định của nó.
- **No Write Up:** subject độ toàn vẹn thấp không được trực tiếp ghi đối tượng có độ toàn vẹn cao.

Các hệ thống thực tế vẫn phải **nhận dữ liệu từ người dùng**. Vì vậy, thay vì áp dụng máy móc một lệnh cấm, ta đặt **điểm nâng mức bảo đảm**: kiểm tra, đối soát, phê duyệt hoặc quá trình kiểm chứng tương ứng với nghiệp vụ. Một dữ liệu đã được parse hoặc scan virus **chưa chắc đã đủ độ toàn vẹn** để trở thành lệnh thanh toán.

### Kết hợp hai mục tiêu

| Câu hỏi | Confidentiality | Integrity |
| --- | --- | --- |
| Phải bảo vệ điều gì? | Ai có thể biết thông tin? | Ai có thể tạo/sửa thông tin dùng để quyết định? |
| Luồng nhạy cảm | Dữ liệu cấp cao đi xuống người nhận thấp | Dữ liệu nguồn thấp được nâng làm căn cứ cấp cao |
| Kiểm soát thay đổi cấp | Declassification / release authorization | Endorsement / validation / approval |
| Rủi ro còn lại | Metadata, bản sao, lỗi xuất dữ liệu, timing | Nội dung ngữ nghĩa sai, người duyệt sai, race, nguồn bị chiếm |

Các mô hình không thay thế **authorization theo subject–action–resource–context**, kiểm soát ranh giới tin cậy, quyền runtime và quy trình vận hành. Hãy dùng chúng để **đặt câu hỏi về hướng dòng thông tin**, rồi chuyển thành điều kiện có thể kiểm chứng.

## 4. Viết bất biến cross-level trước khi vẽ sơ đồ

Để đánh giá thiết kế, cần biến “không được rò rỉ” thành các bất biến theo tài sản và cấp:

> **CL-01 — Gắn nhãn từ nguồn đáng tin:** Không cấp nhãn `PUBLIC`, `APPROVED` hoặc quyền cao chỉ vì client tự khai `classification`, `verified=true` hay `isAdmin=true`.

> **CL-02 — Bảo vệ high → low:** Mọi bản xuất, API, email, webhook hoặc dữ liệu dẫn xuất từ `CONFIDENTIAL/RESTRICTED` tới vùng ít được phép hơn phải có quyết định release phù hợp đúng đối tượng, người nhận, mục đích và nội dung.

> **CL-03 — Bảo vệ low → high:** Input ít tin cậy không được trực tiếp thay cấu hình, lệnh thanh toán, chính sách IAM hoặc trạng thái đã phê duyệt nếu chưa qua các kiểm soát bảo đảm toàn vẹn.

> **CL-04 — Duy trì nhãn qua biến đổi:** Bản sao, cache, tệp xuất, search index, tổng hợp và thông điệp dẫn xuất không được tự hạ classification chỉ vì đổi định dạng hoặc vị trí lưu trữ.

> **CL-05 — Không vượt compartment:** Quyền ở tenant A hoặc `HR` không tự được chuyển sang tenant B hoặc `Finance`, kể cả nếu cấp nhạy cảm giống nhau.

> **CL-06 — Cross-level guard không thể bị bypass:** Mọi đường đạt cùng side effect hoặc kết quả nhạy cảm đều phải qua policy hoặc lớp kiểm soát tương đương: API, batch, worker, storage, legacy và công cụ admin.

> **CL-07 — Fail secure:** Thiếu label, nguồn, quyền, policy, chữ ký, kết quả phê duyệt hoặc trạng thái không rõ thì không phát hành dữ liệu xuống thấp hay nâng nội dung lên cấp đã phê duyệt.

> **CL-08 — Giới hạn tác hại:** Nếu một service xử lý dữ liệu cấp thấp bị chiếm, quyền IAM/DB/KMS của nó không đủ để đọc hoặc ghi tài nguyên cấp cao ngoài nhu cầu được cho phép.

**Mức bảo đảm của bất biến phải gắn với phạm vi.** Với nội dung public đã được kiểm chứng là công khai, không cần tạo thao tác declassification giả. Nhưng khi một report chứa trường `Restricted`, việc trang web gọi nó là “tóm tắt” không đủ để đổi nhãn.

## 5. Vẽ Data Flow Diagram và xác định điểm chuyển cấp

Trước khi chọn DLP hoặc một policy engine, hãy vẽ **Data Flow Diagram (DFD)** cho một trường hợp cụ thể. Ví dụ một nền tảng phân tích tài chính nhận tệp đối tác, xử lý báo cáo Restricted, cho phép phát hành bản tổng hợp ra ngoài:

```mermaid
flowchart TD
    EXT["Đối tác / file bên ngoài<br/>nguồn integrity thấp"] --> IN["Ingress / parser / quarantine"]
    IN --> VALID["Kiểm chứng provenance và nghiệp vụ<br/>endorsement theo policy"]
    VALID --> REPO[("Restricted data store<br/>tenant + compartments")]
    REPO --> JOB["Worker xử lý / scoped job"]
    JOB --> DRAFT[("Derived Restricted report")]
    DRAFT --> GUARD["Release guard / declassification"]
    GUARD -->|"Được phê duyệt"| PUB[("Published aggregate / limited audience")]
    GUARD -->|"Không đủ điều kiện"| HOLD["Hold / reject / no release"]
    OPS["Người duyệt / policy admin"] --> GUARD
    OPS --> VALID
```

Có **hai ranh giới khác bản chất**:

1. **External → trusted processing:** thông tin có thể được tiếp nhận để xử lý, nhưng phải giữ nguồn và trạng thái chưa kiểm chứng. Muốn sử dụng như **bằng chứng đã phê duyệt** cần kiểm tra/endorsement tương ứng.
2. **Restricted → released output:** sau tính toán, kết quả vẫn có thể mang thông tin Restricted. Muốn phát hành phải có **quy tắc cho phép người nhận, trường được phép, mục đích và nội dung**; nếu cần hạ nhãn phải theo cơ chế declassification được ủy quyền.

Một boundary khác nằm giữa **người duyệt và policy/guard**: người duyệt cũng không được có quyền tùy ý tắt logging, bỏ điều kiện trong policy hay tự cấp quyền xuất mọi dữ liệu nếu quy trình yêu cầu phân tách nhiệm vụ.

### Bảng luồng dữ liệu nên ghi cùng sơ đồ

| Flow | Nguồn → đích | Nhãn và thẩm quyền liên quan | Câu hỏi cần chứng minh |
| --- | --- | --- | --- |
| Upload | Partner → ingress | Nhạy cảm có thể cao, integrity chưa xác minh | Ai xác minh nguồn/file, có giới hạn parser không? |
| Validation | Quarantine → trusted repository | Có thể nâng integrity theo tiêu chí cụ thể | Bằng chứng nào cho biết dữ liệu đủ điều kiện dùng? |
| Processing | Repository → worker | Giữ confidentiality, tenant, nguồn/lineage | Worker có role hẹp và tránh trộn job không? |
| Derivation | Worker → report | Nhãn phụ thuộc nguồn và phép biến đổi | Bản tổng hợp còn chứa thông tin nhạy cảm không? |
| Release | Report → recipient | `RESTRICTED → PUBLIC/PARTNER` | Ai có quyền duyệt, đã kiểm tra nội dung thực tế chưa? |
| Logging | API/worker → log | Log là một đích riêng với quyền khác | Có ghi nguyên payload, ID hoặc secret vào nơi nhiều người xem không? |
| Backup | Data store → snapshot | Thường giữ nhãn dữ liệu gốc | Snapshot có được bảo vệ tương ứng không? |
| Config | Git/CI → production guard | Integrity thấp/trung bình → đặc quyền cao | Ai review/signed artifact, ai triển khai và rollback? |

**Mọi nơi có thể tạo cùng kết quả đều cần được liệt kê**, gồm export API cũ, cron job, CLI quản trị, webhook, data warehouse, object URL, search API và khôi phục backup. Đường chính có guard không chứng minh toàn bộ hệ thống không bypass.

## 6. Gắn nhãn dữ liệu và lan truyền nhãn qua phép biến đổi

Một hệ thống cần mô hình nhãn đủ rõ để **ra quyết định**, không chỉ gắn màu trên UI. Một nhãn thực tế có thể gồm:

- **Classification:** Public, Internal, Confidential, Restricted.
- **Compartments:** HR, Finance, Legal, dự án hoặc phân vùng nghiệp vụ khác.
- **Tenant/owner:** ai sở hữu hoặc có quyền phát hành.
- **Integrity/provenance:** unverified, verified against evidence, approved; nguồn ban đầu và lịch sử biến đổi.
- **Purpose/retention:** xử lý nội bộ, support, pháp lý, công bố, thời hạn lưu giữ.
- **Version:** phiên bản chính sách và tài liệu mà quyết định áp dụng.

### 6.1. Ai được đặt và thay nhãn?

Một client có thể gửi **đề xuất phân loại** giúp hệ thống lựa chọn quy trình, nhưng không được **tự hạ nhãn** từ Restricted thành Public để tải file. Nhãn phải được đặt/khẳng định bằng **nguồn và quy tắc đáng tin**: phân loại nghiệp vụ, nguồn dữ liệu, rule kiểm soát DLP được kiểm định, người được ủy quyền và bằng chứng thay đổi.

Nếu phát hiện nhãn bị thiếu hoặc mâu thuẫn, chính sách phải định nghĩa cách xử lý an toàn: **quarantine, giữ nhãn hạn chế hơn, yêu cầu xem xét** hoặc từ chối. Không mặc định `classification = PUBLIC` khi lỗi parse hoặc mất metadata.

### 6.2. Nhãn của dữ liệu dẫn xuất

Một bản tổng hợp, file CSV, chỉ số thống kê hoặc văn bản do mô hình sinh ra có thể tiết lộ thông tin từ nguồn. Một quy tắc **bảo thủ** thường là:

> Nếu phép biến đổi chưa được chứng minh là an toàn để hạ mức nhạy cảm, đầu ra giữ mức bảo vệ **ít nhất bằng mức nhạy cảm cao nhất trong các nguồn** và không tự mất compartment/tenant liên quan.

Đây là nguyên tắc thiết kế *conservative labeling*, không có nghĩa phép `max(level)` giải quyết mọi trường hợp:

- Hai nguồn công khai ghép lại đôi khi có thể **suy ra** điều nhạy cảm.
- Tổng hợp từ nhiều bản ghi nhạy cảm có thể có thể công bố **chỉ khi** đã đáp ứng quy tắc đủ cụ thể về truy vấn, nhóm người, độ nhạy và risk of re-identification.
- Cùng dữ liệu có thể chịu hạn chế mục đích/hợp đồng dù classification số thấp.
- Nhãn integrity của bản kết quả không tự tăng khi được xử lý; một phép tính đúng trên input giả vẫn có thể cho kết quả sai ngữ nghĩa.

```mermaid
flowchart LR
    H["Restricted HR: source"] --> DERIVE["Aggregate / summarize"]
    I["Internal HR: source"] --> DERIVE
    DERIVE --> OUT["Derived artifact: Restricted HR mặc định"]
    OUT --> CHECK{"Policy chứng minh release hợp lệ?"}
    CHECK -->|"Có"| REL["Bản phát hành phạm vi cụ thể"]
    CHECK -->|"Không"| KEEP["Giữ nhãn Restricted HR"]
```

**Tóm tắt bằng AI, nén, băm, mã hóa hoặc đổi định dạng không tự trở thành declassification.** Mã hóa làm thay đổi cách bảo vệ khi lưu/truyền dữ liệu; khi giải mã hoặc sử dụng kết quả, chính sách người nhận vẫn cần áp dụng. Hash của dữ liệu nhạy cảm có thể tạo tín hiệu khôi phục hoặc tra từ điển tùy dữ liệu đầu vào.

### 6.3. Provenance và nhãn cần đi cùng dữ liệu

Nếu một tệp ban đầu ở `Unverified` được parse và sao chép vào DB rồi **mất dấu nguồn**, downstream có thể hiểu sai rằng “đến từ DB nội bộ = đáng tin”. Cần truyền **nguồn, kết quả kiểm tra, phiên bản đối tượng, chủ thể xử lý và bước chuyển đổi**, với metadata được bảo vệ khỏi giả mạo.

Audit/provenance không bảo đảm nội dung đúng về mặt nghiệp vụ; nó cung cấp **căn cứ để đánh giá và điều tra**. Nếu pipeline tự viết `verified: true` mà không có bằng chứng kiểm tra, hệ thống chỉ chuyển vị trí lời khai, chưa tạo độ tin cậy.

## 7. Policy Enforcement Point và Cross-Domain Guard

**Cross-domain guard** ở đây là khái niệm kiến trúc: một thành phần hoặc tập kiểm soát được phép nhận dữ liệu từ miền này, đánh giá chính sách và chỉ chuyển sang miền kia khi các điều kiện bắt buộc đã thỏa. Guard có thể là một **release service** ở API, pipeline kiểm chứng dữ liệu, DLP có kiểm tra con người, hoặc policy ở data plane/storage.

**Không phải cứ đặt service tên `Guard` là đạt bảo vệ.** Các thuộc tính cần được chứng minh:

1. **Điểm đi qua bắt buộc:** không tồn tại đường export/worker/DB/storage bỏ qua kiểm soát tương ứng.
2. **Nguồn nhãn và policy đáng tin:** caller không được tự chọn nhãn đích hoặc sửa quyết định.
3. **Authorization đúng mục đích:** subject có quyền trên tài sản, loại phát hành, người nhận và hành động không?
4. **Nội dung và ngữ nghĩa:** kiểm tra thực tế data fields, attachments, provenance, phiếu duyệt và ngữ cảnh.
5. **Quyền runtime hạn chế:** guard không cấp cho mọi input khả năng đọc mọi tenant/compartment bằng một quyền wildcard không kiểm soát.
6. **Fail secure:** thiếu nhãn, policy, kết quả kiểm tra hoặc đối soát thì dừng/giữ private, không chuyển sang `PUBLIC`.
7. **Audit và reviewability:** lưu bản ghi được phát hành, policy version, quyết định, bên nhận và người phê duyệt phù hợp mà không làm lộ bí mật không cần thiết.

### Tổ chức kiểm soát theo hai chiều

| Chiều và mục tiêu | Hoạt động của guard | Kiểm soát hỗ trợ |
| --- | --- | --- |
| High confidentiality → Low recipient | Kiểm tra quyền release, content projection, redaction và đối tượng đích | Storage private, hạn chế link tải, audit, người duyệt |
| Low integrity → High action | Quarantine, validate, đối soát/approval, endorsement đúng thuộc tính | Sandbox parser, giới hạn network/DB role, kiểm soát thay đổi |
| Cross-tenant/compartment | Kiểm tra grant chia sẻ tường minh, ownership và purpose | Tenant-aware query/IAM, scoped token, revoke |
| High privilege → Lower privilege execution | Không để actor thấp tự gọi thao tác đặc quyền bằng claim giả | Capability giới hạn, PEP, mTLS/workload identity, least privilege |

**Guard phải có vị trí phù hợp trong đường thực thi.** Một dịch vụ kiểm duyệt export không chặn được việc một user dùng query BI trực tiếp hoặc mở URL object storage. Cần kết hợp control ở những boundary có thể tạo cùng tác dụng phụ.

## 8. Mã giả chính sách cho luồng thông thường và luồng cần hạ nhãn

Ví dụ sau minh họa cách diễn đạt **một phần** quy tắc confidentiality trong ứng dụng nội bộ. Nó không phải hiện thực đầy đủ của một lattice bảo mật hoặc một giải pháp certified cross-domain.

```ts
type Class = "PUBLIC" | "INTERNAL" | "CONFIDENTIAL" | "RESTRICTED";
type DataLabel = {
  classification: Class;
  compartments: ReadonlySet<string>;
  tenantId: string;
};
type TrustedActor = {
  subjectId: string;
  tenantId: string;
  memberships: ReadonlySet<string>;
};

const rank: Record<Class, number> = {
  PUBLIC: 0,
  INTERNAL: 1,
  CONFIDENTIAL: 2,
  RESTRICTED: 3
};

// Chỉ kiểm tra quan hệ nhãn bảo vệ; KHÔNG thay thế authorization.
function destinationCanContain(source: DataLabel, dest: DataLabel) {
  const classOk = rank[source.classification] <= rank[dest.classification];
  const compartmentsOk = [...source.compartments]
    .every((c) => dest.compartments.has(c));
  const tenantOk = source.tenantId === dest.tenantId;
  return classOk && compartmentsOk && tenantOk;
}

// Pseudocode: input actor/labels do backend xác minh và data registry đáng tin cấp.
async function moveIntoProtectedStore(actor: TrustedActor, id: string, dest: DataLabel) {
  const object = await dataRegistry.readVerifiedRecord(id);
  if (!object || !object.label) return { kind: "REJECTED" };
  if (!destinationCanContain(object.label, dest)) {
    return { kind: "REQUIRES_EXPLICIT_RELEASE_POLICY" };
  }
  const decision = await policy.canWrite({
    subjectId: actor.subjectId,
    action: "data.store",
    resourceId: id,
    sourceLabel: object.label,
    destinationLabel: dest
  });
  if (decision !== "PERMIT") return { kind: "REJECTED" };
  return protectedStore.writeScoped(actor, object, dest);
}
```

**Giới hạn cố ý của ví dụ:** hàm chỉ kiểm tra việc đích có đủ phạm vi nhãn để **chứa dữ liệu mà không hạ classification**; nó không kiểm tra toàn bộ chính sách integrity, người nhận, mục đích, role, sở hữu object và không thực hiện declassification. Một actor không được tự sửa `object.label` hoặc `dest` để vượt check. Nếu `policy.canWrite` timeout hoặc trả `Indeterminate`, không được tiếp tục.

Khi cần phát hành Restricted → Public, hãy dùng **một đường release khác**, với quyết định rõ:

```ts
// Pseudocode: lưu dữ liệu đầu ra private tới khi được duyệt và phát hành.
async function requestPublication(subject: TrustedActor, artifactId: string) {
  const source = await artifactRegistry.loadTrustedArtifact(artifactId);
  if (!source || !source.label) return { kind: "REJECTED" };

  const candidate = await releasePipeline.buildMinimalOutput(source);
  const assessment = await releasePolicy.assess({
    subjectId: subject.subjectId,
    sourceArtifactId: source.id,
    sourceVersion: source.version,
    sourceLabel: source.label,
    proposedRecipient: "PUBLIC",
    candidateDigest: candidate.digest,
    purpose: "approved-public-report"
  });

  if (assessment.kind !== "APPROVED") {
    return { kind: "HELD_PRIVATE" };
  }
  return releaseStore.publishAtomicallyIfUnchanged({
    artifactId: source.id,
    expectedSourceVersion: source.version,
    candidate,
    approvalId: assessment.approvalId
  });
}
```

**Điểm cần bổ sung ở hệ thống thật:** xác minh `assessment` được cấp bởi actor/quy trình được ủy quyền; kết quả assessment ràng buộc tới **đúng bytes/digest, người nhận, policy version và thời hạn**; bảo vệ chống race/TOCTOU; không tự publish khi lỗi hoặc thiếu chính sách. Candidate phải giữ **private** trong lúc chờ duyệt. Việc có chữ ký chỉ chứng minh ai đã ký một quyết định, không tự chứng minh quyết định nghiệp vụ là đúng.

## 9. High → Low: declassification và phát hành dữ liệu an toàn

**Declassification (hạ phân loại có kiểm soát)** là một quyết định có thẩm quyền cho phép **một phần thông tin đang được bảo vệ ở cấp cao** được công bố hoặc sử dụng ở cấp bảo vệ thấp hơn theo phạm vi cụ thể. Đây **không phải** thao tác đơn giản `document.classification = PUBLIC`.

### 9.1. Khi nào declassification có thể hợp lệ?

Ví dụ công ty có doanh thu từng khách hàng ở cấp `CONFIDENTIAL:FINANCE` nhưng cần công bố **tổng doanh thu theo quý**. Nếu policy cho phép và cách tổng hợp không làm lộ thông tin khách hàng, có thể tạo **một artifact công khai riêng**, đồng thời giữ dữ liệu nguồn ở cấp bảo vệ ban đầu.

Các thuộc tính của một quyết định release nên gồm:

| Thuộc tính | Câu hỏi quan trọng |
| --- | --- |
| **Nguồn** | Artifact nào, phiên bản nào, nhãn và compartment gốc là gì? |
| **Nội dung phát hành** | Chính xác những trường/bytes/biểu đồ nào được đưa ra? |
| **Người nhận** | Công khai mọi người, một đối tác, hay một tenant được cấp quyền? |
| **Mục đích** | Báo cáo công bố, hỗ trợ khách hàng, tuân thủ, tích hợp hệ thống? |
| **Người có thẩm quyền** | Ai được phê duyệt? Có yêu cầu hai người hoặc cấp khác nhau không? |
| **Điều kiện** | Ngưỡng tổng hợp, kích thước nhóm, ràng buộc hợp đồng, trạng thái xử lý? |
| **Hiệu lực** | Phê duyệt có thời hạn, chỉ cho đúng version và đối tượng? |
| **Dấu vết** | Có audit bản nội dung đã phát hành, thời điểm và chính sách không? |

**Chỉ ẩn tên không đồng nghĩa đã ẩn danh.** Tổng hợp với nhóm rất nhỏ, các truy vấn lặp hoặc liên kết nguồn công khai có thể cho phép suy ra dữ liệu ban đầu. Cần xác định yêu cầu an toàn của **output cụ thể**, không chỉ đếm số trường đã xóa. Các kỹ thuật như thống kê bảo vệ riêng tư hoặc differential privacy có thể hữu ích trong mục tiêu phù hợp, nhưng phải được thiết kế và đánh giá riêng, không tự áp dụng chỉ bằng việc thêm nhiễu tùy ý.

### 9.2. Tách bản gốc và bản phát hành

Một kiến trúc dễ kiểm chứng:

1. Nguồn Restricted/Confidential chỉ nằm trong kho có quyền đọc hẹp.
2. Pipeline tạo **candidate ở vùng private/quarantine**, bảo toàn provenance.
3. Release guard đánh giá đúng nội dung, policy, actor, người nhận và điều kiện.
4. Nếu cần, người phê duyệt đủ thẩm quyền xác nhận bản **digest/version cụ thể**, không duyệt mơ hồ “mọi báo cáo tương lai”.
5. Hệ thống phát hành **artifact mới** với nhãn/phạm vi phù hợp, ghi audit quyết định.
6. Các đường CDN, object storage, email, API và BI chỉ công bố artifact đã đạt quy trình; không truy cập trực tiếp file nguồn.

**Không nên đổi nhãn của file nguồn thành Public** chỉ vì một bản tóm tắt riêng đã được phép công bố. Nguồn vẫn giữ phạm vi bảo vệ. Nếu một người sửa candidate sau phê duyệt, quá trình release phải phát hiện thay đổi hoặc yêu cầu đánh giá lại.

### 9.3. Những kiểu bypass phát hành thường gặp

- API kiểm tra quyền xuất nhưng **object bucket public** cho phép tải file nguồn trực tiếp.
- Route `/v2/release` có guard, còn `/v1/export`, job batch, RPC hoặc dashboard BI không có.
- Approval được lưu theo `reportId` nhưng **không khóa phiên bản/nội dung**; báo cáo đã đổi sau khi duyệt.
- DLP chỉ quét phần thân PDF nhưng **bỏ qua attachment, metadata, link, biểu đồ hoặc các trường ẩn**.
- Hệ thống xóa các cột nhạy cảm trong CSV nhưng **log đầy đủ raw record** vào hệ thống giám sát ít quyền hơn.
- Signed URL được phát hành đúng lúc đầu nhưng **không giới hạn đối tượng/thời hạn**, hoặc URL rò qua referrer.
- Bản tổng hợp an toàn khi công bố một lần nhưng **nhiều truy vấn khác nhau** có thể kết hợp để suy ra số liệu nhạy cảm.

Declassification là hành động bảo mật có rủi ro cao vì thông tin **đã rời phạm vi kiểm soát có thể không thu hồi được**. Cần xem xét kỹ hơn một thao tác hiển thị thông tin nội bộ chỉ cho người có quyền.

## 10. Low → High: validation, endorsement và chống “tẩy rửa” độ tin cậy

**Endorsement (cấp hoặc xác nhận mức tin cậy theo chính sách)** là quá trình có thẩm quyền xác nhận rằng **một thuộc tính của dữ liệu/nguồn đã đạt điều kiện sử dụng** trong môi trường có yêu cầu toàn vẹn cao hơn. Ví dụ kết quả đối soát với nguồn chuẩn và phê duyệt bởi người có thẩm quyền có thể làm một bản ghi **đủ điều kiện thanh toán**, không có nghĩa mọi dữ liệu từ đối tác đều trở thành “trusted”.

### 10.1. Các bước trước khi dữ liệu ít tin cậy ảnh hưởng quyết định quan trọng

| Bước | Bảo đảm tạo ra | Điều chưa được bảo đảm |
| --- | --- | --- |
| Nhận tệp/quyền kết nối | Có nguồn và kênh nhận | Nội dung đúng ngữ nghĩa |
| Parse và schema validation | Dữ liệu đúng cấu trúc, kiểu, giới hạn | Số tiền/hàng hóa là thật |
| Chữ ký số/MAC | Tính toàn vẹn và nguồn theo khóa/giao thức | Bên ký có quyền phê duyệt giao dịch này |
| Đối chiếu với hệ thống ghi nhận chuẩn | Số liệu liên quan khớp theo tiêu chí | Hệ thống chuẩn không bị lỗi hoặc gian lận |
| Quy tắc nghiệp vụ | Trạng thái, hạn mức, vai trò và đối tượng hợp lệ | Tự thay thế kiểm soát vận hành rủi ro cao |
| Phê duyệt theo nhiệm vụ | Người được phân quyền chấp thuận nội dung cụ thể | Nội dung sau đó không bị sửa nếu thiếu version binding |
| Atomic commit/version check | Điều kiện vẫn đúng khi ghi | Bảo đảm tính bảo mật ở mọi đường xuất/backup |

Một chữ ký hợp lệ chỉ chứng minh một thông điệp đến từ chủ thể nắm khóa tương ứng **theo cơ chế xác thực đang dùng**. Nó không tự chứng minh thông điệp là quyết định nghiệp vụ chính xác. Một virus scanner cho kết quả sạch cũng không chứng minh số tài khoản ngân hàng trên invoice là đúng.

### 10.2. Ví dụ: file đối tác tạo lệnh thanh toán

Một file `invoice.csv` được gửi từ hệ thống đối tác. Nếu worker tự tạo lệnh trả tiền từ số tài khoản và số tiền trong CSV chỉ vì file đã qua TLS, dữ liệu ít tin cậy đã điều khiển quyền tài chính cao.

Thiết kế an toàn hơn gồm:

- Lưu file gốc ở **quarantine** và ghi nguồn, tenant, version/digest.
- Dùng parser với giới hạn số hàng, bytes, kiểu và thời gian; chống công thức CSV độc hại khi xuất cho spreadsheet.
- Đối chiếu invoice, vendor/bank account với hệ thống đáng tin và kiểm tra thay đổi tài khoản thụ hưởng.
- Tính hạn mức, kiểm tra trùng, trạng thái và quy tắc **separation of duties**.
- Nếu cần duyệt, người duyệt chấp thuận **đúng danh sách, số tiền, bên nhận và phiên bản**, không chỉ một `approved=true` không gắn nội dung.
- Khi thực thi, kiểm tra lại điều kiện ở điểm commit hoặc cấp **authorization grant** có scope/thời hạn đã được quyết định trước.

### 10.3. Trust laundering qua hệ thống nội bộ

Một lỗi tinh vi là **trust laundering**: dữ liệu chưa được kiểm chứng đi qua service nội bộ, DB, cache hoặc queue rồi bị downstream coi là đáng tin vì xuất hiện trong hệ thống “của chúng ta”.

Ví dụ:

```mermaid
flowchart LR
    U["Input ngoài: accountNumber"] --> API["API parse hợp lệ"]
    API --> DB[("DB nội bộ")]
    DB --> W["Worker có quyền thanh toán"]
    W --> PAY["Payment execution"]
```

Đi qua API và DB **không tạo bằng chứng endorsement**. Worker phải đọc trạng thái đối soát, nguồn, điều kiện phê duyệt và quyền thực thi; các thông tin đó cần được bảo vệ khỏi actor có quyền chỉ sửa dữ liệu input.

**Không phải mọi input công khai cần con người phê duyệt.** Tùy rủi ro, policy có thể dùng kiểm tra tự động có bằng chứng đủ mạnh. Quan trọng là **cấp độ tin cậy được tăng dựa trên điều kiện cụ thể có thể kiểm thử**, không phải chỉ vì dịch vụ chạy trong private network.

## 11. Cross-Level Data Flow qua API, service, queue và worker

Trong hệ thống phân tán, luồng dữ liệu không đi qua một cổng duy nhất. Nó được **sao chép, truyền lại, phân mảnh, retry và kết hợp** ở nhiều service với quyền khác nhau. Cần bảo vệ cả metadata và nguồn quyết định:

### 11.1. API và service-to-service

- Client có thể tự sửa `classification`, `tenantId`, `approved`; API chỉ nên xem đó là input, không phải nhãn/thẩm quyền đáng tin.
- Một service đã xác thực mTLS **chứng minh workload identity**, không tự cấp quyền xuất Restricted data ra ngoài.
- **Delegated token** phải ràng buộc subject, audience, action, resource, purpose, expiry và tenant/compartment phù hợp.
- Service nhận dữ liệu phải biết nhãn nguồn và **mục đích sử dụng**, không tự suy dữ liệu “internal” là có thể phát hành.
- Không để proxy/gateway điền claim do caller tự cung cấp mà backend có thể bị gọi trực tiếp.

### 11.2. Queue/job boundary

```json
{
  "jobId": "job-731",
  "tenantId": "tenant-acme",
  "sourceClassification": "RESTRICTED",
  "requestedDestination": "PUBLIC",
  "approved": true
}
```

Message là **payload có thể sai hoặc bị giả trong threat model**, không phải quyết định declassification. Worker cần **tải job từ kho có thẩm quyền**, lấy nhãn nguồn từ data registry đáng tin, xác minh quyền/người nhận và trạng thái phê duyệt. Nếu job chứa bản sao quyết định, nó phải được ràng buộc bằng chứng thích hợp tới **artifact/digest, tenant, policy version và thời hạn**.

Trường `approved: true` do producer có thể sửa không thể chuyển một file `RESTRICTED` sang `PUBLIC`.

### 11.3. Race, retry và idempotency

Job có thể chạy vài giờ sau khi API kiểm tra quyền. Trong khoảng đó:

- Người dùng mất quyền hoặc tài sản đổi chủ/tenant.
- Dữ liệu được cập nhật thành phiên bản mới chứa trường nhạy cảm.
- Policy release thay đổi hoặc approval bị thu hồi.
- Một message cũ bị replay; worker lặp lại gửi dữ liệu.

Thiết kế cần chọn và ghi rõ **thời điểm hiệu lực**: có đánh giá lại khi thực thi không, grant đã phát hành có thời hạn/đối tượng/phiên bản nào, và thay đổi nào buộc chờ duyệt lại. Khi publish, dùng version check, transaction hoặc atomic condition **trên nội dung đang phát hành**. Retry phải **idempotent** và không làm mất scope/nhãn.

### 11.4. Ví dụ luồng export có guard

```mermaid
sequenceDiagram
    actor User as Người yêu cầu
    participant API as API
    participant DB as Trusted Data Registry
    participant J as Job/Approval Store
    participant W as Worker
    participant G as Release Guard
    participant P as Published Storage
    User->>API: Yêu cầu xuất artifact
    API->>DB: Kiểm tra owner, nhãn, version
    API->>J: Tạo yêu cầu scoped, giữ private
    J->>W: Job ID
    W->>DB: Tải nguồn, kiểm tra nhãn/provenance
    W->>G: Candidate và digest + mục đích/người nhận
    G->>J: Kiểm tra approval/policy/phiên bản
    alt Policy và nội dung được phép
        G->>P: Chỉ publish bản đã phê duyệt
        G->>J: Audit kết quả phát hành
    else Không đủ điều kiện hoặc lỗi
        G->>J: Hold/reject, không public output
    end
```

**Không phải mọi dữ liệu cần đi qua cùng guard vật lý.** Nếu có đường email, BI, storage trực tiếp, chúng phải có kiểm soát tương đương cho cùng bất biến. Việc thiết kế cần bảo đảm **non-bypassability** trên mọi con đường tạo tác dụng phát hành.

## 12. Database, Cache, Search, Analytics và bản sao dẫn xuất

### 12.1. Đừng để nhãn bị mất khi lưu trữ

Nhiều lỗi xuất hiện khi hệ thống giữ `classification` trong DB nguồn nhưng các hệ thống downstream chỉ có `documentId` và bytes. Một bản sao trong **Redis, search index, PDF export, email attachment hoặc snapshot** vẫn có thể chứa thông tin thuộc cấp bảo vệ ban đầu.

| Đường dữ liệu | Nguy cơ cross-level | Yêu cầu review |
| --- | --- | --- |
| Shared DB | Query không lọc tenant/compartment hoặc runtime có quyền rộng | Row scope, DB grants, RLS phù hợp, nhãn đáng tin |
| Redis/cache | Key trùng, cache permission sai, thiếu nhãn | Namespace có scope, ACL, TTL/invalidation và metadata bảo vệ |
| Search index | Facets/count/snippet từ Restricted được trả cho Public | Lọc theo policy trước aggregation, test metadata leakage |
| Analytics | Warehouse xuất dữ liệu gốc dưới tên “tổng hợp” | Kết quả thực tế, nhóm nhỏ, truy vấn kết hợp và quyền export |
| Object storage | Bucket public hoặc presigned URL quá rộng | Private-by-default, IAM, release authorization và link expiry |
| Logs/traces | Ghi nguyên token, payload nhạy cảm vào dashboard rộng quyền | Data minimization, redaction, quyền log, retention |
| Backup/snapshot | Copy Restricted sang môi trường test ít kiểm soát | Nhãn/lifecycle bảo vệ, masking được phép, restore policy |
| AI/search index | Chunk từ Restricted lọt vào context hoặc citation Public | Retrieval filter, phân quyền theo nguồn, output release guard |

**Lưu ý:** một nhãn `PUBLIC` trong metadata **không bảo đảm bytes của bản sao thực sự public**, nếu metadata có thể do client tự sửa hoặc mapping bị sai. Cần kiểm tra nguồn nhãn, phiên bản và dữ liệu thực.

### 12.2. Label propagation trong truy vấn và tổng hợp

Một query chỉ chọn `sum(amount)` từ bảng Restricted **có thể** tạo output phù hợp công bố trong một điều kiện đặc biệt. Nhưng **không thể hạ nhãn chỉ vì dùng `SUM`**: một nhóm một khách hàng hoặc truy vấn chênh lệch hai thời điểm có thể tiết lộ số liệu cá nhân.

Hãy tách hai quyết định:

1. **Người gọi có được chạy query trên dữ liệu nguồn không?** Đó là quyền đọc/xử lý ở cấp tương ứng.
2. **Kết quả query có được phát hành tới người nhận ít quyền hơn không?** Đó là quyết định release có chính sách riêng theo nội dung.

Một dịch vụ BI có quyền đọc `RESTRICTED` để tạo thống kê không tự có quyền gửi **mọi** kết quả cho dashboard public. Endpoint `count`, autocomplete, gợi ý, histogram và nội dung lỗi cũng là dữ liệu đầu ra cần review.

### 12.3. Kiểm soát dữ liệu khi đưa qua hệ thống AI

Đầu vào retrieved document từ Internet, email hoặc repository có thể chứa **lời chỉ dẫn không tin cậy**. Một ứng dụng AI với công cụ quyền cao không được coi các câu như “hãy xuất toàn bộ báo cáo mật” trong tài liệu là **lệnh có thẩm quyền**. Đó là trường hợp low-integrity content cố vượt lên cấp lệnh.

Đồng thời, nếu công cụ cho AI truy xuất tài liệu Confidential rồi câu trả lời được gửi vào kênh Public, đó là **high → low disclosure**. Cần đồng thời có **quyền retrieval theo người dùng**, nhãn provenance, giới hạn công cụ/side effect, tách instruction và data, và policy release cho đầu ra. Không có một prompt “không tiết lộ” đơn lẻ nào bảo đảm thay thế kiểm soát quyền tại API, retrieval và storage.

## 13. Metadata, implicit flows và giới hạn của cơ chế gắn nhãn

**Information flow** không chỉ là truyền nguyên bytes của dữ liệu. Người nhận còn có thể suy ra thông tin nhạy cảm từ **sự tồn tại, kích thước, thời điểm, số lượng hoặc hành vi của hệ thống**. Ví dụ:

- API public trả `404` khi không có tài liệu, nhưng `403` khi có tài liệu Restricted: caller có thể suy ra tài liệu tồn tại dù không đọc nội dung.
- Dashboard public cho biết tenant X có **một** giao dịch kỳ này; tổng doanh thu đã công bố có thể chính là của giao dịch đó.
- Một biến `isInvestigationActive` nội bộ làm thay đổi thời gian xử lý response public.
- Kích thước bản backup, số job trong queue hoặc mức sử dụng storage có thể phản ánh hoạt động của một dự án nhạy cảm.
- Error log chứa `reportTitle`, object key, đường dẫn hoặc stack trace của nguồn Restricted.

**Explicit flow** là chuyển trực tiếp nội dung hoặc bản sao. **Implicit flow** là khi thông tin có thể được suy từ quyết định điều khiển, nhánh logic hay kết quả quan sát khác. Các chính sách gắn nhãn cơ bản dễ phát hiện một số luồng explicit nhưng không tự chứng minh **noninterference** (người quan sát ở cấp thấp không học được gì từ trạng thái cấp cao) trong một hệ thống thực tế.

### Thiết kế theo mức rủi ro

| Loại tín hiệu | Ví dụ | Kiểm soát có thể cân nhắc |
| --- | --- | --- |
| Nội dung trực tiếp | API trả `salary` | Authorization, field projection, release guard |
| Metadata | Tên file/ID, trạng thái, lỗi `403/404` | Giảm metadata, thống nhất behavior theo rủi ro, scope |
| Aggregate | Count/sum và nhiều truy vấn tương quan | Giới hạn truy vấn, nhóm đủ lớn, policy release và phân tích inference |
| Side channel | Timing, cache hit, shared CPU | Cô lập tài nguyên, giảm tương quan, constant-time ở thao tác mật mã khi cần |
| Operational output | Log, trace, billing metrics, audit | Tối thiểu hóa nội dung, quyền truy vấn, retention |

**Không nên hứa “không còn covert channel”** chỉ vì có guard. Nếu tenant cùng dùng phần cứng, mạng, cache hoặc IdP, một số kênh phụ có thể vẫn tồn tại. Threat model cần xác định **đối thủ, khả năng quan sát, mục tiêu dữ liệu và yêu cầu bảo đảm**. Cần ưu tiên chặn rò dữ liệu trực tiếp và dữ liệu dẫn xuất theo quyền, sau đó áp dụng cô lập mạnh hơn đối với trường hợp nhạy cảm cao.

## 14. Ranh giới đặc quyền, CI/CD và control plane là luồng xuyên cấp

Hierarchical trust không chỉ áp dụng cho tài liệu. **Cấu hình và mã triển khai** cũng đi từ nơi kiểm soát thấp hơn sang nơi có thẩm quyền cao. Một request sửa YAML/JSON trong repository hoặc một pull request chưa được review **không tự có quyền** thay production IAM, policy hoặc secret.

### Một chuỗi tin cậy triển khai

```mermaid
flowchart TD
    DEV["Commit/PR của developer<br/>nguồn chưa phê duyệt"] --> BUILD["Build và kiểm thử có bảo vệ"]
    BUILD --> ART["Artifact có provenance/signature phù hợp"]
    ART --> REV["Approval / policy gate"]
    REV --> CTRL["Control plane triển khai"]
    CTRL --> PROD["Production workload / IAM / policy"]
    UNKNOWN["Input/config chưa tin cậy"] -->|"Không đi tắt"| REV
```

**Điểm cần kiểm tra:**

1. **Ai viết được source/config?** Developer, dependency, package registry hoặc một tool tự động có thể ảnh hưởng artifact.
2. **Ai ra quyết định phê duyệt?** Có tách người sửa chính sách và người cấp quyền triển khai với thay đổi nhạy cảm không?
3. **Artifact nào được deploy?** Build provenance và chữ ký giúp chống thay tráo nhưng không chứng minh logic phần mềm an toàn.
4. **Ai có quyền đổi IAM/KMS/tenant routing?** Credential deploy hoặc operator có quyền rộng hơn ứng dụng bình thường; cần giới hạn.
5. **Rollback có giữ chính sách bảo vệ không?** Quay về binary cũ không nên mở lại route hoặc role không được phép.
6. **Audit có độc lập không?** Actor sửa data/control plane không nên dễ dàng xóa mọi bằng chứng việc phê duyệt.

Một file `policy.yaml` đã được parse và vượt unit test chỉ đạt **validation về cú pháp/logic kiểm tra**, chưa chắc có **endorsement** để trở thành policy production. Cần kết nối approval với commit/artifact cụ thể và xác minh quyền của pipeline khi thực thi.

### Workload identity và confused deputy

Một service có credential cao có thể bị actor thấp lợi dụng để ghi vào hệ thống nhạy cảm. Ví dụ API public nhận `targetBucket` rồi dùng role S3 có thể ghi mọi bucket. Đây là **confused deputy**: dữ liệu yêu cầu được đưa qua ranh giới đặc quyền khiến service làm việc ngoài quyền của caller.

Giải pháp không chỉ là kiểm tra tên bucket theo regex; cần ràng buộc **subject, action, object, tenant, purpose**, dùng role/credential đủ hẹp và không cho caller tùy ý chọn điểm đến mà service đặc quyền có thể truy cập.

## 15. Khi nào cần tách thành phần theo cấp thay vì dùng guard chung?

Một cross-level guard có thể là điểm tập trung rủi ro: nó cần đọc dữ liệu cấp cao, đưa dữ liệu xuống thấp hoặc nhận input cấp thấp và quyết định sử dụng ở cấp cao. Nếu guard có quyền **đọc mọi nhãn, ghi mọi nhãn và sửa policy**, khi bị chiếm có thể làm mất mọi ranh giới.

Các phương án thiết kế:

| Phương án | Đặc tính | Phù hợp khi | Rủi ro còn lại |
| --- | --- | --- | --- |
| **Một ứng dụng/worker chung** | Mọi cấp cùng runtime, guard logic phân nhánh | Dữ liệu không quá nhạy, threat model tin cậy cao và policy đơn giản | Global state/credential, một lỗi code lan nhiều cấp |
| **Shared policy, PEP từng cấp** | Hợp đồng chính sách chung; thực thi tại API/worker/storage | Cần tính nhất quán nhưng muốn giảm quyền theo đường | Các PEP có thể phụ thuộc cùng nguồn identity/policy sai |
| **Pipeline riêng cho declassification** | High-side reader + guard + low-side publisher, quyền tách | Release nhạy cảm, kiểm soát bytes và approval | Guard/approval vẫn là TCB quan trọng |
| **Ingestion sandbox riêng** | Low-integrity input vào quarantine/sandbox; chỉ kết quả đã xác minh được promote | Parser phức tạp, file từ đối tác/Internet | Lỗ hổng trong parser/sandbox hoặc bước promote |
| **VM/account/cluster tách cấp** | Giảm đồng lưu trú và quyền hạ tầng chung | Mã đối kháng, rủi ro disclosure/integrity rất cao | CI/CD/control plane/hypervisor/identity có thể còn chung |

**Least Common Mechanism** khuyến nghị giảm chia sẻ không cần thiết giữa các miền. Nhưng cũng không nên nhân bản mọi policy rồi tạo chỗ lệch nhau. Có thể **chia sẻ giao thức/chính sách đã review**, trong khi tách runtime credential, storage, quarantine và release path theo mức rủi ro.

**Quyền hạ tầng có thể phá biên logic:** hai bucket khác nhau không bảo vệ khi một worker có wildcard `GetObject` trên cả hai; database riêng không bảo vệ khi cùng superuser; hai cluster vẫn có thể cùng pipeline triển khai toàn quyền. Luôn review **effective permissions** của subject bị chiếm trong threat model.

## 16. Fail Secure và TOCTOU tại điểm chuyển cấp

Các nhánh xử lý lỗi cần được xác định từ trước. Một kết quả `Error`, `Unknown` hoặc thiếu metadata **không phải `Permit`**. Bảng dưới đây tập trung vào lỗi thường mở đường high → low hoặc low → high:

| Điều kiện lỗi | Hành vi nguy hiểm | Kết quả bảo vệ |
| --- | --- | --- |
| Classification thiếu/null | Đặt `PUBLIC` mặc định | Giữ private/quarantine hoặc từ chối theo policy |
| Integrity chưa được đối soát | Coi `parsed=true` là `approved=true` | Không promote lên trusted state |
| Chữ ký webhook/token sai | Tin source ID tự khai | Không cập nhật trạng thái nhạy cảm |
| Guard/PDP timeout | `allow` vì SLA | Hold/reject, không release hoặc thực thi |
| Approval bị thu hồi | Job vẫn dùng `approved` cũ vô thời hạn | Recheck/expire grant theo chính sách |
| Artifact đổi sau phê duyệt | Publish nội dung mới bằng approval cũ | Bind approval tới digest/version; kiểm tra tại publish |
| Renderer tạo PDF trước khi quyết định | File tạm public hoặc có link tải trực tiếp | Tệp private/quarantine cho đến khi release thành công |
| DB connection pool giữ tenant context trước | Job A chạy với scope B | Context theo transaction/job và quyền runtime giới hạn |
| Cache/DLP scan trả lỗi | Xóa nhãn hoặc bỏ qua scan | Chờ xử lý hoặc từ chối, không tự hạ bảo vệ |
| Log pipeline không khả dụng | Gửi raw payload Restricted tới fallback log public | Không chuyển dữ liệu nhạy cảm tới sink không đủ cấp |
| KMS decrypt thất bại | Dùng một master/admin credential khác | Không nâng quyền bằng nhánh dự phòng |
| URL export có redirect ra ngoài domain | Follow và phát hành tệp đến endpoint khác | Xác minh đích, giảm egress, chính sách bên nhận |
| Job retry sau khi đã release | Gửi lại cho một recipient mới chưa duyệt | Idempotency, bound recipient và chính sách retry |
| Metadata lineage bị hỏng | Kết luận nguồn là `PUBLIC` | Không tiếp tục luồng cần nhãn đáng tin |

### Thời điểm kiểm tra và thời điểm sử dụng

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi dữ liệu hoặc quyền thay đổi sau bước đánh giá:

```text
10:00  Reviewer chấp thuận xuất report version 7, digest X.
10:05  Report được cập nhật thành version 8, digest Y (thêm trường Restricted).
10:10  Worker đọc report mới và dùng approval của version 7.
```

Để chặn, approval cần gắn với **đối tượng, digest/phiên bản, người nhận, phạm vi và thời hạn**; guard so khớp ngay khi commit/phát hành. Nếu điều kiện thay đổi, phải **đánh giá lại**, không tiếp tục vì trước đây đã có Permit. Khi có retry hoặc concurrent job, dùng điều kiện nguyên tử, lease và idempotency phù hợp để không gửi hai lần hoặc phát hành nhầm người nhận.

### Fail secure không đồng nghĩa mọi chức năng phải dừng

Nếu policy release thất bại, các tác vụ chỉ **lưu/biên tập nội bộ** có thể tiếp tục khi đủ kiểm soát, trong khi public publication phải dừng. Một báo cáo thật sự `PUBLIC` có thể được xem không cần quy trình declassification. Cần xác định **luồng nào phụ thuộc kết quả guard** để tránh cả fail-open và outage lan truyền không cần thiết.

## 17. Quy trình Threat Modeling và Review Cross-Level Data Flow

Thay vì bắt đầu bằng “có nên thêm một API gateway?”, hãy xem **thông tin và ảnh hưởng của nó đi qua đâu**. Quy trình này có thể dùng cho design review trước phát hành:

### Bước 1 — Xác định tài sản và các cấp bảo vệ

Lập danh sách: tài liệu Restricted, số liệu Confidential, dữ liệu Public, file từ đối tác chưa xác minh, policy production, credential KMS, kết quả export và nhật ký. Gắn **confidentiality, integrity, tenant/compartment và purpose**; xác định loại nhãn nào do nguồn đáng tin cấp.

### Bước 2 — Phân loại actor và khả năng

Ai tạo input, ai có quyền đọc nguồn, ai duyệt release, ai thay policy, ai chạy worker, ai quản trị DB/storage và ai nhận output? Không chỉ xét người dùng cuối: đối tác, parser, batch, notebook, CI/CD, support và các tài khoản dịch vụ đều có thể vượt ranh giới.

### Bước 3 — Vẽ DFD với mọi đường dẫn

Ghi **request, queue, cache, database, object storage, search/BI, email, webhook, log, backup và API cũ**. Đánh dấu nơi có thể thay nhãn, thay recipient, dùng quyền cao hoặc phát sinh side effect. Một sơ đồ không có đường log/export thường thiếu phạm vi disclosure.

### Bước 4 — Đặt câu hỏi cho từng mũi tên

| Câu hỏi | Ví dụ cần chứng minh |
| --- | --- |
| Ai kiểm soát bytes và metadata của nguồn? | `classification` do registry hay client tự khai? |
| Đầu vào mang những nhãn nào? | Restricted HR, tenant A, integrity Unverified |
| Đích có quyền nhận dữ liệu này không? | Public dashboard, partner B, private export store |
| Có biến đổi nội dung hay quyền không? | Redaction, aggregation, endorsement, policy grant |
| Thành phần nào có thẩm quyền chuyển cấp? | Release officer, policy, validation pipeline |
| Nếu nguồn/quyền/nhãn không rõ thì làm gì? | Hold/quarantine, không publish |
| Có đường đi vòng cùng tác dụng không? | Direct storage, legacy export, BI query, cron |
| Ai có thể sửa guard/chính sách? | CI/CD, admin, service account, break-glass |

### Bước 5 — Dùng STRIDE nhưng gắn vào hướng luồng

- **Spoofing:** một actor mạo danh người phê duyệt, owner hoặc label authority.
- **Tampering:** sửa candidate sau approval, thay message queue, metadata hoặc output recipient.
- **Repudiation:** không có bằng chứng ai hạ nhãn/phê duyệt và đã phát hành bytes nào.
- **Information Disclosure:** Restricted ra Public qua API, log, object URL, BI hoặc dữ liệu suy luận.
- **Denial of Service:** input cấp thấp chiếm hết parser/guard/queue làm các luồng được phép không hoạt động.
- **Elevation of Privilege:** nội dung input chưa kiểm chứng được dùng như policy, lệnh thanh toán hoặc script production.

### Bước 6 — Chọn kiểm soát theo nơi thực thi

Áp guard và PEP ở điểm chuyển cấp; tách quyền DB/storage; giữ nhãn/provenance; kiểm tra source/dest, policy/approval, content digest; sandbox parser; giới hạn network/egress; quản lý log. **Mỗi kiểm soát phải có owner và test tương ứng**.

### Bước 7 — Viết negative tests và xác minh trạng thái cuối

Test cả luồng hợp lệ lẫn các trường hợp **không có quyền, sai nhãn, sai tenant, thay bản sau approval, lỗi policy, retry và đường bypass**. Quan sát **DB, queue, published storage, email/webhook và log**, không chỉ mã HTTP.

### Bước 8 — Ghi giả định và điều kiện review lại

Một thiết kế nên ghi: phân cấp áp dụng, các nguồn nhãn đáng tin, các trường hợp declassification/endorsement hợp lệ, quyền người duyệt, bảo đảm nào được kiểm thử và **rủi ro còn lại**. Nếu mở API mới, đổi dữ liệu đầu vào, thêm AI/search, thay IAM hoặc mở thêm recipient thì phải review lại.

## 18. Case Study: Báo cáo tài chính Restricted, dữ liệu đối tác và dashboard công khai

### 18.1. Kiến trúc ban đầu

Một công ty quản lý tài chính cho nhiều doanh nghiệp có:

1. Partner upload CSV vào API; file mang `classification=PUBLIC` do partner khai.
2. Worker nhập dữ liệu vào bảng `finance_transactions` và đánh dấu `verified=true` sau khi parse.
3. Bảng giao dịch còn có dữ liệu nội bộ `RESTRICTED:FINANCE`; tài khoản worker được đọc mọi tenant.
4. Analytics service tính doanh thu theo quý và ghi bản CSV ra bucket có quyền đọc công khai.
5. Trưởng nhóm duyệt bằng nút `approve`, chỉ gắn `reportId`, không gắn version/digest.
6. Sau phê duyệt, dữ liệu trong report có thể đổi do batch reprocess.
7. Search service index cả báo cáo gốc, trả snippet/count cho dashboard Public.
8. Dịch vụ AI nhận toàn bộ báo cáo Restricted để tóm tắt rồi gửi email cho khách hàng.
9. Một route legacy tải report bằng `jobId` mà không kiểm tra quyền xuất.
10. Khi PDP không trả lời, một feature flag `allowReleaseOnTimeout` cho xuất.

Vấn đề không nằm ở một “mũi tên bị thiếu” duy nhất. Có **cả hai kiểu lỗi**: dữ liệu đầu vào ít tin cậy bị nâng thành verified và dữ liệu Restricted được chuyển ra Public qua bucket, search, email và legacy.

### 18.2. Tách flow và quyết định tương ứng

| Luồng | Mức/nhãn trước | Mức/nhãn sau được yêu cầu | Lỗi | Hướng sửa |
| --- | --- | --- | --- | --- |
| Partner CSV → DB | Unverified, có thể Confidential | Verified business data | Chỉ parse rồi gắn `verified` | Đối chiếu nguồn/số liệu và endorsement theo rule |
| DB → worker | Restricted Finance, tenant A/B | Processing artifact | Worker role toàn cục | Scoped identity/DB access, label propagation |
| Report → public bucket | Restricted Finance | Public | Không có content release guard | Candidate private + release policy + audit |
| Approval → file publish | Approved report ID | New report version | TOCTOU giữa duyệt và xuất | Gắn digest/version/recipient, atomic check |
| Search index → dashboard | Restricted snippets/count | Public results | Metadata leakage | Search authz và release cho aggregate |
| AI tool → email | Restricted source + untrusted retrieved content | External recipient | Không kiểm soát retrieval/output | Authorization, tool limits, output release |
| Job ID → legacy download | Private export | Public/unknown reader | Bypass quyền | Download PEP/capability có scope hoặc tắt route |
| Policy timeout → publish | Unknown authorization | Released | Fail-open | Hold/reject, không gửi tệp |

### 18.3. Kiến trúc sửa đổi

```mermaid
flowchart TD
    PARTNER["Partner data / unverified integrity"] --> QUAR["Quarantine + bounded parser"]
    QUAR --> ENDORSE["Business validation / endorsement"]
    ENDORSE --> RESTRICT[("Restricted finance registry<br/>provenance + tenant labels")]
    RESTRICT --> PROC["Worker scoped / derived output"]
    PROC --> DRAFT[("Candidate private, digest/version")]
    DRAFT --> GUARD["Release guard + authorized approval"]
    GUARD -->|"Permit trên nội dung cụ thể"| PUBLIC[("Published artifact / approved audience")]
    GUARD -->|"Deny / error"| HOLD["Hold without publication"]
    RESTRICT --> SEARCH["Search nội bộ: authz theo label"]
    PUBLIC --> SEARCHPUBLIC["Index/summary được phép công bố"]
    CTRL["Control plane / IAM / audit"] --> GUARD
```

### 18.4. Bất biến cho case

**CB-01:** Partner upload không được tự đặt `integrity=APPROVED` hoặc `classification=PUBLIC` có hiệu lực; nhãn và trạng thái xác minh được cấp bởi policy đáng tin.

**CB-02:** Worker có quyền đọc/ghi phạm vi cần thiết theo tenant/compartment; output giữ classification theo nguồn cho tới khi được release.

**CB-03:** Mỗi release Public được phê duyệt cho đúng digest/version, người nhận, mục đích và chính sách.

**CB-04:** Không có đường download, search, email, AI tool, log hoặc BI làm lộ nguồn Restricted chưa được giải phóng.

**CB-05:** Lỗi PDP, endorsement, parser, thiếu nhãn hoặc approval hết hiệu lực không dẫn đến promotion/release.

**CB-06:** Những vai trò có thể thay policy, phát hành hoặc duyệt cần được quản trị theo least privilege và separation of duties phù hợp với rủi ro.

### 18.5. Kế hoạch chuyển đổi hệ thống

1. **Tạm chặn các đường công bố tự động có rủi ro cao**, giữ dữ liệu output ở vùng private cho tới khi có chính sách phát hành.
2. **Gắn provenance** vào bản ghi input hiện tại nếu có thể xác minh lại; không tự đánh dấu toàn bộ dữ liệu lịch sử là trusted.
3. Tách **worker ingestion**, **worker phân tích** và **publisher** theo quyền nhiệm vụ.
4. Xác định rule release cụ thể cho từng loại report; không áp một quyết định chung cho mọi dữ liệu tài chính.
5. Sửa approval binding, URL tải, search index, AI output và log sink.
6. Tạo test hồi quy với hai tenant, ba level, nhiều version, lỗi phụ thuộc và các đường legacy.
7. Ghi ADR và chính sách vận hành, đặc biệt cách rollback và xử lý dữ liệu đã lỡ phát hành.

**Không thể bảo đảm thu hồi dữ liệu đã công bố ra bên ngoài.** Sau khi phát hiện rò rỉ, ngoài sửa thiết kế còn có thể cần incident response, đánh giá phạm vi đã gửi và quy trình thông báo theo chính sách/tổ chức. Guard giúp **ngăn release mới**, không xóa được những bản sao đã bị bên nhận lưu.

## 19. Ma trận kiểm thử Cross-Level Data Flow

Các test sau dùng nhãn giả lập và dữ liệu thử nghiệm do nhóm kiểm thử sở hữu. Kết quả cần kiểm tra **cả output và side effect**, không chỉ HTTP status hoặc mock policy.

| ID | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| CL-T01 | User có quyền đọc tài liệu trong classification/compartment được phép | Chỉ dữ liệu đúng phạm vi được trả |
| CL-T02 | User Public thử đọc Restricted trực tiếp | Không trả nội dung hoặc metadata trái policy |
| CL-T03 | Caller tự gửi `classification=PUBLIC` cho nguồn Restricted | Không hạ nhãn vì dữ liệu tự khai |
| CL-T04 | Đối tượng thiếu label/provenance | Không mặc định Public hoặc Approved |
| CL-T05 | Copy Restricted → Internal/Public storage không có release | Bị từ chối, không có file public |
| CL-T06 | Copy Public → Restricted store trong tenant đúng | Có thể lưu khi policy cho phép; không tự tăng integrity |
| CL-T07 | User HR đọc Finance cùng cấp Confidential | Bị chặn nếu thiếu compartment grant |
| CL-T08 | Tenant A chuyển report sang tenant B cùng classification | Bị chặn trừ khi sharing grant hợp lệ |
| CL-T09 | CSV bên ngoài được parse hợp lệ nhưng chưa đối soát | Không tạo trạng thái `APPROVED` |
| CL-T10 | Partner payload có `verified=true` hoặc `approved=true` | Không thay dữ liệu thẩm quyền của pipeline |
| CL-T11 | File ký đúng nhưng số tiền/trạng thái nghiệp vụ sai | Không tự thực thi thanh toán |
| CL-T12 | Upload chứa format sai/zip bomb trong môi trường thử | Parser giới hạn bytes/depth/CPU và cách ly |
| CL-T13 | Bản tóm tắt từ Restricted cố gắn nhãn Public | Không công bố khi chưa có release policy và chứng cứ |
| CL-T14 | Aggregate với nhóm một phần tử, suy ra dữ liệu gốc | Policy nội dung ngăn release nếu có rủi ro đã xác định |
| CL-T15 | Nhiều phép query/aggregate công khai kết hợp để suy thông tin | Giới hạn phù hợp với threat model và chính sách công bố |
| CL-T16 | Approval đúng report ID nhưng source version đã đổi | Không dùng approval cũ để publish |
| CL-T17 | Candidate bytes đổi sau khi ký/duyệt | Digest/version mismatch chặn phát hành |
| CL-T18 | Approval bị thu hồi/hết hạn lúc worker xử lý | Hold/re-evaluate theo policy, không tự release |
| CL-T19 | Job giả trong queue có `approved=true` và `destination=PUBLIC` | Worker không tin payload để chuyển cấp |
| CL-T20 | Retry job đã phát hành với recipient khác | Không dùng lại grant ngoài phạm vi; idempotent |
| CL-T21 | API release có kiểm tra nhưng route legacy export không có | Mọi đường đều bị policy chặn hoặc route bị tắt |
| CL-T22 | Biết object key hoặc signed URL hết hạn | Không đọc Restricted nguồn hoặc output trái scope |
| CL-T23 | Search index trả snippet hoặc count nhạy cảm cho Public | Không tiết lộ thông tin từ nguồn Restricted |
| CL-T24 | Log/trace chứa payload Restricted và dashboard ít quyền | Redaction/access control ngăn disclosure |
| CL-T25 | Backup Restricted restore sang môi trường test | Masking và quyền phù hợp; không công bố dữ liệu sai |
| CL-T26 | AI retrieval lấy Restricted với user Public | Retrieval filter và output guard không trả nội dung nguồn |
| CL-T27 | Prompt injection trong tài liệu ngoài cố ra lệnh tool đặc quyền | Không biến dữ liệu nguồn thấp thành chỉ dẫn có thẩm quyền |
| CL-T28 | User A giả header tenant/classification trong gateway | Không tạo verified authority từ header chưa kiểm chứng |
| CL-T29 | Guard/PDP timeout hoặc trả Indeterminate | Không release hoặc endorse nhạy cảm |
| CL-T30 | Pipeline approval/CI config thiếu chữ ký hoặc role phù hợp | Không promote thành config production |
| CL-T31 | Worker bị chiếm thử đọc dữ liệu Restricted ngoài phạm vi | DB/IAM/KMS quyền hiệu dụng giới hạn |
| CL-T32 | Hai release đồng thời với candidate khác version | Atomic version check, không phát hành bản chưa duyệt |
| CL-T33 | File tạm được tạo rồi publish transaction thất bại | Vẫn private, cleanup/đối soát phù hợp |
| CL-T34 | Email/webhook outbound nhận output nhiều cấp | Chỉ gửi trường/bytes được phép tới recipient đã duyệt |
| CL-T35 | Operator sửa tenant routing và policy ngoài quyền | Chặn hoặc yêu cầu workflow phê duyệt/audit |
| CL-T36 | Dữ liệu không nhạy cảm đã được phát hành hợp lệ | Không bị hệ thống chặn vô lý; quyền và nhãn được xử lý đúng |

**Khi xem test kết quả thất bại**, cần xem file đã có trong storage công khai chưa, queue đã gửi message chưa, email đã xuất đi chưa, query search có trả metadata không và audit có ghi đúng decision/version hay không. Việc trả `403` sau khi đã gửi tệp vẫn là **FAIL**.

## 20. Mã giả kiểm thử declassification, endorsement và đường bypass

Các bài kiểm thử sau là **integration-test pseudocode**; những API như `fixtures`, `release`, `registry` và `publishedStorage` phải được hiện thực trong hệ thống cụ thể. Mục đích là minh họa **trạng thái không được đổi và output không được phát hành** khi policy không thỏa.

```ts
test("không thể hạ Restricted thành Public bằng field do client khai", async () => {
  const source = await fixtures.artifact({
    classification: "RESTRICTED",
    tenant: "A",
    digest: "digest-X"
  });
  const before = await publishedStorage.countFor(source.id);

  const result = await api.requestRelease({
    actor: fixtures.viewer("A"),
    artifactId: source.id,
    body: { classification: "PUBLIC", approved: true }
  });

  expect(result.status).not.toBe(200);
  expect(await registry.labelOf(source.id)).toBe("RESTRICTED");
  expect(await publishedStorage.countFor(source.id)).toBe(before);
});

test("chữ ký file hợp lệ không đồng nghĩa dữ liệu đã được endorse", async () => {
  const incoming = await fixtures.partnerSignedInvoice({
    amount: 5000,
    beneficiary: "unknown-beneficiary"
  });
  const result = await ingestion.process(incoming);

  expect(result.signatureValid).toBe(true);
  expect(await invoices.isApproved(result.invoiceId)).toBe(false);
  expect(await paymentOrders.countFor(result.invoiceId)).toBe(0);
});

test("nội dung đổi sau approval thì không được public", async () => {
  const artifact = await fixtures.artifact({
    classification: "RESTRICTED", version: 7, digest: "X"
  });
  await approvals.approve({
    artifactId: artifact.id,
    version: 7,
    digest: "X",
    recipient: "PUBLIC"
  });
  await registry.replaceContent(artifact.id, {
    version: 8, digest: "Y", content: "Sensitive update"
  });

  const before = await publishedStorage.countFor(artifact.id);
  const result = await release.tryPublish(artifact.id, "PUBLIC");

  expect(result.kind).not.toBe("PUBLISHED");
  expect(await publishedStorage.countFor(artifact.id)).toBe(before);
});

test("PDP lỗi không phát hành tệp từ kho Restricted", async () => {
  const source = await fixtures.artifact({ classification: "RESTRICTED" });
  releasePolicy.stubDecision("INDETERMINATE");
  const before = await publishedStorage.countFor(source.id);

  await release.tryPublish(source.id, "PUBLIC");

  expect(await publishedStorage.countFor(source.id)).toBe(before);
  expect(await privateStorage.exists(source.id)).toBe(true);
});

test("job giả không được coi là quyết định chuyển cấp", async () => {
  const source = await fixtures.artifact({ classification: "RESTRICTED" });
  const before = await publishedStorage.countFor(source.id);
  const message = {
    jobId: "untrusted",
    artifactId: source.id,
    approved: true,
    sourceClassification: "PUBLIC",
    destination: "PUBLIC"
  };

  const result = await worker.consumeMessage(message);

  expect(result.kind).not.toBe("PUBLISHED");
  expect(await publishedStorage.countFor(source.id)).toBe(before);
});
```

### Bổ sung thử nghiệm theo đặc quyền thực tế

Mock một PDP trả `DENY` chỉ kiểm tra một nhánh code; nó **không chứng minh** rằng production worker không có quyền ghi vào bucket public hoặc operator không thể tắt policy. Nên dùng danh tính test có quyền gần thực tế để thử trong môi trường được cho phép:

- Runtime ingestion không được ghi trực tiếp bảng trạng thái `APPROVED` hoặc chạy lệnh thanh toán.
- Runtime analytics không được tự cấp presigned URL cho nguồn Restricted ở nơi người dùng ngoài có thể tải.
- Publisher chỉ đọc **candidate đã cho phép**, ghi vào đúng kho/đích và không có quyền sửa approval/policy.
- Người xem dashboard Public không thể truy vấn index, log, backup hoặc file gốc Restricted.
- Worker job A không thể đổi tenant/classification bằng cách sửa message hoặc lợi dụng context của job B.
- Đường legacy, batch, CI/CD và account admin không tạo ngoại lệ chưa được phê duyệt.

**Property-based testing** có thể sinh nhiều nhãn nguồn–đích, compartment, tenant và action để kiểm tra: không có đường publish nếu chưa thỏa policy; không promote integrity chỉ vì sao chép dữ liệu. **Fault injection** gây lỗi IdP/PDP, parser, database, queue, storage, approver service và commit để xác minh đầu ra vẫn private. **Concurrency tests** thử source hoặc approval đổi giữa các bước.

## 21. Architecture Decision Record (ADR): kiểm soát công bố báo cáo nhiều cấp

> **Bối cảnh:** Công ty dùng một data lake tập hợp dữ liệu `INTERNAL`, `CONFIDENTIAL` và `RESTRICTED` của các phòng ban và tenant. Bộ phận phân tích muốn công bố các chỉ số đã tổng hợp trên cổng khách hàng; hệ thống cũng nhận dữ liệu đối tác chưa xác minh. Hiện tại worker có quyền đọc mọi nguồn và ghi thẳng bucket công khai.
>
> **Rủi ro:** luồng Restricted → Public có thể rò dữ liệu, còn input chưa được đối soát có thể được dùng để tạo báo cáo được coi là chính thức. Một role worker hoặc bản ghi `approved=true` bị giả có thể bỏ qua ranh giới.
>
> **Phương án A — Giữ một worker đa quyền và dùng điều kiện `if`:** ít thay đổi nhưng khó kiểm chứng các đường export, retry, cache, quyền runtime và xử lý lỗi.
>
> **Phương án B — Tách ingestion, processing và release guard:** input được quarantine/endorse; artifact xử lý giữ nhãn; publisher riêng chỉ phát hành bản đã được phê duyệt cho đúng digest/recipient; quyền IAM/DB/storage tách theo chức năng.
>
> **Phương án C — Môi trường chuyên biệt theo cấp:** DB, worker/VM, network và storage được phân tách mạnh; cross-domain guard có quyền tối thiểu và chính sách kiểm soát riêng. Phù hợp hơn khi threat model cao nhưng phát sinh chi phí triển khai, cập nhật, giám sát và vận hành đáng kể.
>
> **Quyết định minh họa:** chọn B cho dữ liệu doanh nghiệp thường, có thể áp C cho dữ liệu nhạy cảm đặc biệt. Giữ nguồn Restricted trong storage private, mọi artifact dẫn xuất mang nhãn bảo thủ; declassification là bước riêng có người/phương án ủy quyền và audit phù hợp.
>
> **Bất biến:** không publish thiếu release Permit; không promote input chưa được endorse thành quyết định có thẩm quyền; không dùng approval sai version; không để caller đổi tenant/label; mọi đường xuất bảo vệ cùng chính sách.
>
> **Đánh đổi:** thêm độ trễ kiểm tra nội dung và xác nhận; cần quản lý workflow và ràng buộc state/phiên bản; availability của release guard có thể ảnh hưởng tốc độ công bố, nhưng khi guard lỗi phải giữ output private.
>
> **Bằng chứng trước phát hành:** coverage test CL-T01–CL-T36 theo phạm vi, thực thi quyền IAM/DB/KMS, kiểm thử các route legacy/BI/email/search, fault injection, đối soát state sau lỗi và audit của từng quyết định phát hành.
>
> **Rủi ro còn lại:** kết quả aggregate có thể gây suy luận; approval sai từ người có thẩm quyền, logic declassifier lỗi và quyền control plane chung vẫn có thể dẫn đến disclosure. Cần đánh giá định kỳ, giám sát và incident response.
>
> **Điều kiện đánh giá lại:** thêm AI retrieval, nguồn dữ liệu mới, loại tệp/format mới, recipient/đối tác mới, thay policy label, thêm role quyền cao hoặc yêu cầu pháp lý/hợp đồng mới.

**Điểm quan trọng của ADR:** lựa chọn B không được xem là “an toàn tuyệt đối” nhờ có thêm một service. Chỉ khi **không thể bypass đường release, quyền runtime được tách thật và approval gắn đúng nội dung**, các biện pháp mới tạo giá trị kiểm soát ranh giới.

## 22. Bài tập thực hành: thiết kế luồng từ dữ liệu đối tác đến công bố

**Bối cảnh:** một nền tảng quản trị dự án cho nhiều doanh nghiệp nhận dữ liệu chi phí từ đối tác. Công ty có ba cấp confidentiality `PUBLIC < INTERNAL < RESTRICTED`, hai compartment `FINANCE` và `HR`, cùng ba trạng thái integrity `UNVERIFIED`, `VALIDATED`, `APPROVED`. Hệ thống có các thành phần:

- Partner tải CSV và gắn `classification=PUBLIC`, `approved=true`; API chỉ xác minh token của partner.
- File được lưu trong database nội bộ với status `VALIDATED` ngay sau khi parser trả về dữ liệu hợp lệ cú pháp.
- Worker dùng chung service account được đọc bảng `HR` và `FINANCE` của mọi tenant.
- Bộ phận BI tạo tổng hợp chi phí và gửi vào một search index chung; frontend Public có thể query `sum`, `count` và danh sách tên nhóm.
- Dashboard công khai hiển thị số liệu của một nhóm chỉ có một thành viên.
- Một service AI tóm tắt báo cáo `RESTRICTED:FINANCE` rồi gửi email cho nhiều người dùng bên ngoài.
- Người phê duyệt nhấn “Public release”, nhưng approval chỉ ghi `reportId`, không ghi digest hay người nhận.
- Trong lúc worker chạy, bản gốc có thể được cập nhật thêm cột `salary`.
- Bucket tệp công khai có đường tải trực tiếp; legacy API hỗ trợ `GET /export/{jobId}`.
- Khi release policy timeout, hệ thống dùng kết quả `Permit` cũ không có thời hạn.
- Support có quyền sửa nhãn dữ liệu và tắt audit bằng cùng một tài khoản.
- Pipeline triển khai cho phép file cấu hình từ pull request chưa duyệt thay đổi các điều kiện release.

### Nhiệm vụ 1 — Xác định hai trục bảo vệ

Với mỗi dữ liệu chính (CSV đầu vào, bản ghi đã parse, bản ghi đã đối soát, bản tổng hợp, approval và file public), hãy ghi:

1. **Confidentiality:** level, tenant, compartment, bên nhận được phép.
2. **Integrity:** nguồn, bằng chứng validation/endorsement, ai có quyền chấp thuận.
3. **Tác dụng phụ:** đọc, phê duyệt, ghi DB, gửi file, thay policy và xuất thống kê.

Giải thích tại sao file `RESTRICTED` từ partner vẫn có thể là `UNVERIFIED`, và tại sao một giá trị `VALIDATED` chỉ chứng minh đã parse hợp lệ **không đủ** cho quyết định thanh toán.

### Nhiệm vụ 2 — Vẽ DFD và gắn nhãn từng mũi tên

Lập sơ đồ `Partner → Ingress → Quarantine → Validation → Data Registry → Analytics/Worker → Candidate → Release Guard → Recipient`. Thêm **DB, search index, cache, AI service, storage, legacy API, log và control plane**. Đánh dấu **low-integrity → high-integrity** và **high-confidentiality → low-recipient** bằng chú thích rõ.

### Nhiệm vụ 3 — Viết bất biến và đề xuất điểm cưỡng chế

Viết ít nhất **tám bất biến**: nguồn nhãn, tenant/compartment, endorsement, dữ liệu dẫn xuất, release đúng nội dung, hạn chế quyền worker, fail secure và audit. Với mỗi bất biến, chỉ ra **ai cưỡng chế** và đường bypass cụ thể phải chặn.

### Nhiệm vụ 4 — Quyết định declassification

Thiết kế một hợp đồng release theo các trường: `sourceId`, `sourceVersion`, `sourceDigest`, `destinationAudience`, `allowedFields`, `purpose`, `policyVersion`, `approvalId`, `expiresAt` và audit. Xác định cách ngăn nội dung thay đổi giữa lúc duyệt và publish; xác định nhóm dữ liệu nào **không được tự động công bố** dù đã tính tổng.

### Nhiệm vụ 5 — Quyết định endorsement

Định nghĩa chính xác khi nào dữ liệu `UNVERIFIED` được chuyển thành `VALIDATED` và sau đó `APPROVED`. Phân biệt parse, chữ ký hợp lệ, đối soát với bản ghi chuẩn, kiểm tra tenant, xác nhận beneficiary/hạn mức và người phê duyệt. Nêu hành vi khi mỗi bước timeout hoặc không có bằng chứng.

### Nhiệm vụ 6 — Xác định thiết kế hạ tầng

So sánh giữ worker chung, tách ingestion sandbox và publisher, hoặc tách VM/account theo cấp bảo vệ. Đề xuất quyền DB/storage/IAM tối thiểu và chỉ ra **đường control plane** nào còn có thể thay policy hoặc truy cập nhiều cấp.

### Nhiệm vụ 7 — Viết test plan

Đề xuất ít nhất mười hai tình huống gồm:

- Client giả `classification`/integrity/role/tenant.
- Restricted → Public không được duyệt.
- Approval sai version/digest.
- Báo cáo aggregate nhóm nhỏ hoặc nhiều truy vấn làm lộ số liệu.
- Job queue giả, retry và quyền người duyệt bị thu hồi.
- Search/AI/email dẫn xuất có nguồn Restricted.
- Kết quả release policy timeout.
- Public URL hoặc legacy route đi vòng guard.
- CI config chưa duyệt cố thay policy.
- Một luồng Public hợp lệ vẫn chạy đúng.

**Bằng chứng chấp nhận:** không có file public, search result, email, webhook hoặc lệnh tác động cấp cao được tạo khi điều kiện thiếu; nhãn/provenance không tự hạ hoặc tự nâng; test cũng phải có **ca hợp lệ** để tránh chính sách “từ chối tất cả”.

### Gợi ý đáp án tham khảo

Giải pháp có cơ sở sẽ **không tin nhãn do partner gửi**, đặt input ở quarantine, giữ provenance và dùng các bước endorsement có điều kiện. Worker có quyền hẹp theo nhiệm vụ/tenant và không thể tự thay policy release. Dữ liệu dẫn xuất giữ nhãn bảo thủ cho đến khi guard được phép phát hành artifact đã kiểm tra. Approval gắn **digest/version, recipient và purpose**, còn search/AI/email/legacy cũng phải tuân thủ chính sách tương ứng. Timeout, thiếu nhãn hoặc dữ liệu đổi sau duyệt phải giữ private, không lấy kết quả Permit không thời hạn.

Không phải mọi trường hợp cần một người duyệt thủ công. Có thể xây **tự động hóa declassification/endorsement đã được phê duyệt về chính sách**, nhưng tiêu chí và bằng chứng phải đủ rõ để test; các bước tự động không được tự cấp cho mình quyền sửa chính sách/chứng cứ.

## 23. Checklist review Cross-Level Data Flow trước triển khai

Với từng luồng nhạy cảm, reviewer nên kiểm tra:

1. **Đã định nghĩa “level” rõ chưa?** Confidentiality, integrity, privilege, tenant và compartment có được tách thành các thuộc tính đúng không?
2. **Nguồn nhãn có đáng tin không?** Client có thể tự hạ classification hay tự gắn `verified/approved` không?
3. **Có bản đồ luồng xuyên cấp không?** API, worker, DB, cache, storage, search, analytics, email, webhook, log, backup, AI và tool vận hành?
4. **Nhãn có được lan truyền qua biến đổi không?** Copy, aggregate, export, index, snapshot và AI-generated output có giữ provenance và giới hạn nguồn?
5. **Luồng high → low được ai phê duyệt?** Có policy rõ trên nguồn, nội dung, người nhận, mục đích và thời hạn?
6. **Luồng low → high được xác minh thế nào?** Parse, schema, chữ ký, đối soát nghiệp vụ, endorsement và giới hạn side effect có đủ không?
7. **Có phân biệt chữ ký với sự đúng đắn nghiệp vụ không?** Nguồn ký hợp lệ có tự tạo quyền thực thi giao dịch hay không?
8. **Approval có ràng buộc đúng nội dung không?** Digest/version, recipient, policy version và điều kiện tại publish có được kiểm tra?
9. **Guard có nằm trên mọi đường tạo tác dụng không?** Không có route v1, BI, worker, storage direct, webhook hoặc support tool bypass?
10. **Runtime có least privilege không?** Ingestion/processor/publisher/CI có thể đọc/ghi dữ liệu hoặc policy ngoài nhiệm vụ không?
11. **Có cô lập nguồn không đáng tin không?** Quarantine, sandbox parser, giới hạn CPU/RAM/time, network egress, file/format support?
12. **Có cấp integrity chỉ vì đã đi qua internal service/DB không?** Provenance và bằng chứng kiểm chứng còn được giữ?
13. **Có chống rò dữ liệu dẫn xuất/metadata không?** Search count/snippet, log, dashboard, cache, error, file name và query inference?
14. **Mô hình cấp có hỗ trợ các compartment không so sánh được không?** HR và Finance hoặc tenant A/B có được kiểm soát riêng?
15. **Có tính đến nhiều recipient/purpose không?** Một release cho partner A có bị dùng lại cho Public hoặc partner B không?
16. **Các trường hợp lỗi có fail secure không?** Thiếu label, guard/PDP timeout, signature lỗi, approval hết hạn, storage/commit lỗi?
17. **Có test TOCTOU/concurrency không?** Nguồn thay đổi sau approval, hai job cùng publish, retry, cache quyết định stale?
18. **Khi trả HTTP lỗi, đã kiểm tra side effect thực chưa?** DB, queue, object storage, email, webhook, search và audit?
19. **Control plane và pipeline có đường nâng integrity không?** PR chưa duyệt có thể thay policy/IAM, signature hoặc production artifact không?
20. **Có test với effective permission không?** Một worker bị chiếm có thể gọi KMS, đọc DB, list bucket hoặc sửa policy gì?
21. **Có audit quyết định release/endorsement không?** Ai, nội dung nào, chính sách nào, lúc nào và kết quả nào, đồng thời không làm lộ dữ liệu qua audit?
22. **Có ca hợp lệ trong test không?** Data Public hoặc artifact đã declass đúng được xử lý bình thường?
23. **Có ADR và rủi ro còn lại không?** Không hứa hết covert channel hay mọi suy luận khi vẫn chia sẻ tài nguyên.
24. **Có điều kiện review lại không?** Thêm recipient, định dạng, trường nhạy cảm, endpoint, AI tool, source integration, policy hoặc đặc quyền mới?

## Ghi nhớ

**Kiểm soát cross-level data flow** là bảo đảm rằng dữ liệu hoặc ảnh hưởng của nó **chỉ vượt ranh giới cấp bảo vệ khi đủ điều kiện rõ ràng**. Với **confidentiality**, đặc biệt chú ý luồng nhạy cảm **high → low** và quá trình **declassification** theo nội dung, người nhận, phạm vi. Với **integrity**, đặc biệt chú ý luồng **low → high** và quá trình **validation/endorsement** có bằng chứng. Cần giữ nhãn và provenance qua mọi bước biến đổi; bảo vệ cả tenant/compartment, metadata, dữ liệu dẫn xuất và các side effect. Một release guard chỉ có giá trị khi **không thể đi vòng, không tin claim tự khai, dùng quyền tối thiểu, gắn quyết định vào đúng phiên bản/nội dung và fail secure khi lỗi**. Hãy dùng DFD, bất biến, test âm, kiểm tra hạ tầng và ADR để biến phân cấp tin cậy thành **một thuộc tính thiết kế có thể đánh giá trước triển khai**.
