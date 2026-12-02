# Ngăn chia sẻ công khai

## 1. Tình huống mở đầu: một liên kết tưởng là nội bộ

Một nền tảng học tập có tài liệu giới thiệu khóa học, bảng điểm, hồ sơ xác minh học viên và file hỗ trợ kỹ thuật. Đội đào tạo chuẩn bị báo cáo tiến độ cho đối tác. Vì gửi email kèm tệp lớn không tiện, một nhân viên tải bảng Excel lên thư mục cloud rồi chọn **“Anyone with the link can view”**. Nhân viên cho rằng đường dẫn rất dài và chỉ được gửi cho một người nên vẫn an toàn.

Trong thực tế:

- Liên kết có thể được forward hoặc xuất hiện trong email, lịch sử trình duyệt, chat, log, preview và công cụ phân tích.
- Người nắm link có thể xem dữ liệu nếu hệ thống **không yêu cầu xác thực danh tính**, dù họ chưa từng được phê duyệt.
- Tệp chứa cả tên, email và điểm từng học viên; đối tác chỉ cần số người hoàn thành theo khóa.
- Một bản preview được CDN cache và có thể phục vụ sau khi link ở ứng dụng bị ẩn.
- Dữ liệu tương tự có thể nằm trong bucket export, backup, hệ thống thử nghiệm và search index.

Đây không chỉ là lỗi “nhấn nhầm quyền chia sẻ”. Nó kết hợp **thiếu data minimization**, **classification không được kiểm tra tại lúc mở quyền**, **đường phân phối quá rộng**, **không xác định người nhận thật**, và **thiếu phát hiện/thu hồi các bản sao**.

**Ngăn chia sẻ công khai** là thiết kế những kiểm soát để **không đưa tài sản không được phép ra trạng thái truy cập công khai**, gồm nội dung, quyền đọc/tải, liên kết, endpoint và các bản sao. Đồng thời, hệ thống phải **cho phép công khai có chủ đích** với tài sản đã được owner duyệt, sau khi loại bỏ dữ liệu không cần thiết và kiểm tra tính toàn vẹn.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài **Ngăn chia sẻ công khai** thuộc chương **Data loss prevention**. Bài liên kết kiểm kê, gắn nhãn nhạy cảm, mục đích xử lý và phạm vi chia sẻ với masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu thử trong toàn bộ vòng đời.

### Mục tiêu học tập

Sau khi học, người học có thể:

1. Phân biệt **PUBLIC được duyệt**, **external sharing có định danh**, **organization-wide**, **unlisted link**, **anonymous access** và **publicly indexed**.
2. Kiểm kê đường chia sẻ từ application, object storage, cloud documents, email, CDN, website, code repository, logs, API, dữ liệu dẫn xuất và môi trường thử nghiệm.
3. Thiết kế policy dựa trên **data classification + business purpose + recipient/audience + action + resource scope + expiry**.
4. Áp dụng **default-private, least privilege, server-side authorization, ACL/IAM, resource policies, DLP và approval workflow** để ngăn mở quyền sai.
5. Đánh giá rủi ro của **presigned URL, public link, cached copy, indexed content** mà không đồng nhất tất cả liên kết có token với quyền công khai vô hạn.
6. Xây kiểm soát tại **create, label change, publish, share, export, configuration change, download và restore**.
7. Viết policy YAML, SQL kiểm kê, pseudocode và Java/Spring Boot cho share decision, với giới hạn triển khai rõ.
8. Tổ chức detection, review exceptions, audit tối thiểu, response khi đã lộ, kiểm thử tích cực/tiêu cực và checklist.

## 2. “Công khai” không chỉ có một nghĩa

### 2.1. Ma trận audience

| Mức truy cập | Diễn giải | Ví dụ | Câu hỏi bảo mật |
| --- | --- | --- | --- |
| **Private** | Chỉ owner/actor có quyền cụ thể | Hồ sơ của một học viên | Authorization có ràng buộc record không? |
| **Named-user sharing** | Chia sẻ cho danh tính xác định | Đối tác kiểm định được mời qua SSO | Danh tính/expiry có đúng không? |
| **Group/team sharing** | Chia sẻ cho nhóm có quản trị | Giảng viên của khóa C-07 | Nhóm có guest/nested membership không? |
| **Organization-wide** | Mọi user thuộc tenant/tổ chức được phép | Quy trình nội bộ | Có vượt nhu cầu biết dữ liệu không? |
| **External-domain sharing** | Người nhận thuộc domain/tenant khác | Công ty đối tác | Domain có đủ để chứng minh được phép không? |
| **Anyone with the link** | Link tạo khả năng truy cập, có thể không yêu cầu danh tính | File-sharing anonymous view link | Ai có thể forward/link bị log? |
| **Anonymous/public** | Không cần đăng nhập hoặc credential riêng | Website public, object public | Tài sản đã được duyệt public chưa? |
| **Indexed public** | Nội dung public có thể được tìm thấy qua search/crawler | PDF trên website, sitemap | Có ý định phân phối rộng và lâu dài không? |

Mỗi nhà cung cấp có semantics khác nhau. Một link có token ký có thể bị giới hạn thời gian, IP, method, object hoặc một số điều kiện; **không tự coi mọi presigned URL là vĩnh viễn công khai**, nhưng cũng không xem link dài là cơ chế danh tính đáng tin.

### 2.2. “Unlisted” khác “private”

Một URL không hiện trong trang chủ nhưng người có URL vẫn tải được file thì đó là **khả năng truy cập thông qua URL**, không phải quyền dựa trên danh tính. URL có thể bị lộ trong:

- Email/chat và các bản forward.
- Referrer, history, browser extensions.
- Log reverse proxy, analytics, tracing.
- PDF/HTML preview chứa liên kết.
- Issue tracker và screenshot.
- Search engine nếu URL được liên kết hoặc crawl.

Không dùng “chưa ai biết URL” như chứng cứ dữ liệu được bảo mật.

### 2.3. Công khai có chủ đích là một yêu cầu hợp lệ

Nền tảng học tập có thể muốn công bố:

- Catalog khóa học.
- Thông báo tuyển sinh và tài liệu giới thiệu đã duyệt.
- Bảng giá hoặc chính sách công khai.
- Báo cáo thống kê đã được đánh giá để phát hành công khai.

Chính sách ngăn chia sẻ công khai **không phải chặn mọi publication**. Cần một đường publish chính thức có owner, review nhãn/nội dung, xác định purpose, phạm vi, lịch hiệu lực và điều kiện thu hồi/cập nhật.

### 2.4. “Public data” cũng cần bảo vệ integrity

Không chứa PII không đồng nghĩa mọi actor được phép thay nội dung. Nếu nhân viên bất kỳ có thể chỉnh catalog công khai, thông tin tuyển sinh có thể bị thay sai hoặc chèn link độc hại. Rà soát cả quyền `PUBLISH`, `EDIT`, `REPLACE`, `DELETE` và `CHANGE_CLASSIFICATION`, không chỉ quyền `READ`.

### 2.5. “External” không có nghĩa “public”

Một cơ quan kiểm định hoặc đối tác đào tạo được cấp quyền xem đúng hồ sơ theo thỏa thuận có thể là **external nhưng restricted**. Ngược lại, một tài liệu đặt chế độ “mọi người trong tổ chức” có thể **quá rộng** dù không truy cập được từ Internet.

Policy cần xét **audience thực**, loại dữ liệu và purpose, thay vì chỉ có hai nhãn `internal`/`external`.

## 3. Tại sao public exposure là vấn đề Data Loss Prevention?

### 3.1. Rủi ro vượt ra ngoài “người lạ đọc được”

Một tài sản bị mở quyền có thể dẫn đến:

- Rò hồ sơ, điểm, email, số định danh hoặc tài liệu xác minh.
- Lộ API keys, credentials, cấu hình nội bộ hoặc token.
- Người ngoài lập chỉ mục và nhân bản dữ liệu.
- Dữ liệu cá nhân bị kết hợp/tái nhận diện với nguồn khác.
- Kẻ khác dùng file trong phishing/social engineering.
- Thay đổi nội dung public nếu quyền write cũng mở.
- Backup hoặc snapshot chứa dữ liệu đã được xóa tại hệ thống chính bị tái lộ.
- Mất khả năng chứng minh phạm vi và bên nhận sau sự cố.

Một tài nguyên chỉ cho phép `LIST` bucket không tự đồng nghĩa mọi object có thể `READ`; ngược lại, quyền `READ` tại object path cụ thể có thể đủ gây rò mà không cần quyền liệt kê. Phải đánh giá **hành động hiệu lực chính xác**.

### 3.2. Phân biệt khả năng và sự kiện đã xảy ra

| Mức bằng chứng | Có thể khẳng định |
| --- | --- |
| Policy cho phép anonymous read | Tồn tại **khả năng** đọc công khai theo cấu hình được kiểm chứng |
| Public URL hoạt động với client không đăng nhập | Có thể truy cập từ đường đã kiểm thử |
| Access logs có request | Có request được hệ thống ghi nhận theo độ tin cậy của log |
| Object đã được download qua đường nào đó | Cần chứng cứ về response/delivery và scope |
| Người ngoài đã xem/sao chép/phát tán | Cần bằng chứng riêng; không suy đoán từ permission |
| Không thấy log truy cập | Không chứng minh chắc chắn không ai đã truy cập |

Trong incident, **publicly accessible** không tự đồng nghĩa **confirmed exfiltration**. Nhưng cũng không đợi bằng chứng tải file mới bắt đầu containment khi phạm vi có thể gây tác động lớn.

### 3.3. Encryption không tự sửa audience sai

TLS bảo vệ chặng truyền tới endpoint, nhưng nếu object cho anonymous user tải qua HTTPS, TLS đang bảo vệ **chính đường truyền tới người không được cấp quyền**. Encryption at rest của bucket cũng không giúp nếu service trả plaintext hợp lệ theo policy sai.

### 3.4. Link hết hạn chưa chứng minh dữ liệu đã xóa

Một signed link có thể hết hạn trong khi:

- Object vẫn tồn tại tại origin.
- Bản đã tải nằm ở thiết bị khác.
- CDN hoặc preview có bản sao theo cache policy.
- Một link khác vẫn hoạt động.
- Backup hoặc export khác có cùng nội dung.

**Access expiry**, **content retention** và **disposition** là các việc khác nhau cần quản lý riêng.

## 4. Kiểm kê đường chia sẻ công khai

### 4.1. Bề mặt thường bị bỏ sót

| Bề mặt | Đường mở quyền | Ví dụ |
| --- | --- | --- |
| Cloud drive/document | Anyone-with-link/public publish | Spreadsheet chứa điểm bị share public |
| Object storage | Bucket/container/object ACL hoặc policy | Export CSV mở anonymous read |
| CDN/website | Origin public, cache hoặc static build | PDF hồ sơ nằm trong thư mục assets |
| API | Anonymous route, BOLA/BOPLA, CORS hiểu sai | `/api/learners/{id}` bỏ kiểm tra owner |
| File download service | Signed URL/token, redirect, download endpoint | URL được forward ngoài audience |
| Email/chat | Public link hoặc attachment chia sẻ rộng | Link không ràng buộc danh tính |
| Source repository | Public repo, history, release artifact | Token và cấu hình được commit |
| CI/CD | Build artifact, logs, preview environments | File test clone của production tải công khai |
| Logs/observability | Dashboard public, trace body | Authorization header hoặc hồ sơ trong logs |
| Search/index/RAG | Public document index, snippets, embeddings | Chunk từ hồ sơ mật hiện trên chatbot |
| Backup/DR | Snapshot, restore target, cross-account access | Backup chứa PII ở bucket public |
| SaaS integrations | OAuth app scopes, external sharing settings | Connector đồng bộ raw report ra workspace khác |

Không thể chỉ quét mỗi bucket để kết luận “không có chia sẻ công khai”. Cần inventory **dữ liệu gốc, dữ liệu dẫn xuất, các bản sao và điểm public hóa nội dung**.

### 4.2. Data flow minh họa

```mermaid
flowchart LR
    DB[("Learner data / grades")]
    APP["Learning API"]
    EXP["Report export"]
    STORE[("Private object storage")]
    DRIVE["Cloud document sharing"]
    CDN["CDN / static assets"]
    MAIL["Email / chat"]
    PARTNER["Named approved partner"]
    PUBLIC["Anonymous internet users"]
    DB --> APP --> EXP
    EXP --> STORE
    EXP --> DRIVE
    EXP --> MAIL
    STORE -->|"Signed scoped download"| PARTNER
    DRIVE -.->|"If anyone-with-link"| PUBLIC
    STORE -.->|"If public policy"| CDN --> PUBLIC
```

Các nét đứt là **đường rủi ro giả lập**, không có nghĩa mọi object store/CDN đều public. Mục đích inventory là kiểm tra điều kiện nào thật sự cho phép đường đó.

### 4.3. Metadata cần thu thập

| Field | Vai trò |
| --- | --- |
| `asset_ref`, `version_ref` | Xác định file/object/dataset phiên bản cụ thể |
| `source_ref`, `copy_ref` | Biết nguồn và bản dẫn xuất |
| `owner_ref` | Người chịu trách nhiệm |
| `classification` | Nhãn và nguồn xác minh |
| `purpose_ref` | Tại sao tạo/chia sẻ |
| `environment`, `tenant` | Production/test và phạm vi tổ chức |
| `intended_audience` | Public, named users, group, partner |
| `effective_audience` | Những principal/anonymous có thể truy cập thật |
| `capabilities` | Read/list/download/write/share/modify policy |
| `sharing_policy_ref` | Quy tắc được áp dụng |
| `created_at`, `expires_at`, `review_due_at` | Vòng đời chia sẻ |
| `external_destinations` | Mail, CDN, vendor, public search |
| `verification_ref` | Bằng chứng test quyền và kết quả |

Không đưa toàn bộ PII payload vào inventory. Một `asset_ref` có thể liên kết người học nên bản thân metadata cũng cần phân quyền.

### 4.4. Graph đường truyền và kế thừa

Một file `CONFIDENTIAL` được chuyển thành PDF, preview image, ZIP, attachment email, search snippet hoặc RAG chunk. Nếu chỉ kiểm tra nhãn file gốc, các bản copy có thể mất nhãn/ACL và vô tình public. Review cần duy trì lineage:

```text
assessment_results (CONFIDENTIAL)
  -> quarterly_export.csv (CONFIDENTIAL)
  -> public_report_preview.pdf (?)  [must classify]
  -> CDN cache copy (?)             [must control]
  -> search snippet (?)             [must restrict]
  -> partner email attachment (?)   [must authorize]
```

**Bản dẫn xuất không tự thành PUBLIC chỉ vì đã thay định dạng**. Nếu thực sự là aggregate được thiết kế để public, phải có review về độ hạt, khả năng tái nhận diện và điều kiện công bố.

## 5. Chính sách phân loại quyết định được phép công khai hay không

### 5.1. Bảng hướng dẫn theo mức nhạy cảm

| Classification tham khảo | Public sharing mặc định | Quyết định phù hợp |
| --- | --- | --- |
| `PUBLIC_APPROVED` | Có thể cho phép theo purpose và version | Publish qua workflow có owner |
| `INTERNAL` | Không mặc định | Cần review và loại bỏ nội dung nội bộ khi xuất public |
| `CONFIDENTIAL` | Ngăn mặc định | Chỉ chia sẻ named audience/approved channel hoặc bản đã tối thiểu hóa |
| `RESTRICTED` | Ngăn mạnh | Không đưa public; xử lý qua workflow chuyên trách nếu có quyền |
| `UNKNOWN/UNVERIFIED` | Không tự cho public | Hold/review classification, tránh false-public |

Các nhãn **chỉ minh họa**; quy định tổ chức có thể khác. Không dùng cơ chế “nếu thiếu nhãn thì PUBLIC” và không chấp nhận nhãn do caller tự nhập như bằng chứng.

### 5.2. Một policy phải trả lời đủ sáu câu hỏi

1. **What:** asset/field nào, classification nào, phiên bản nào?
2. **Why:** business purpose và thời điểm còn hiệu lực?
3. **Who:** người đề nghị, owner, reviewer và người được phép nhận?
4. **Where:** channel, bucket, workspace, domain, CDN, Internet?
5. **How:** read, list, share, download, write, index, embed, export?
6. **Until when:** expiry/review, retention và nghĩa vụ xóa/thu hồi nào?

```text
PublicSharingDecision =
  trusted_classification(asset)
  + authorized_publication_purpose
  + verified_actor_and_approver
  + intended_and_effective_audience
  + resource_action_destination_scope
  + lifecycle_and_policy_version
```

Đây là khung đánh giá, **không phải phép cộng toán học**. Một điều kiện `RESTRICTED` hoặc secret được cấm phát hành có thể khiến kết quả là `DENY` dù các điều kiện khác hợp lệ.

### 5.3. “Remove names” chưa chắc thành public

Một bảng không có tên nhưng chứa `course_id`, `age`, `gender`, `score` theo nhóm chỉ một học viên có thể vẫn bị nhận diện bằng nguồn khác. Khi công bố thống kê, cần đánh giá:

- Kích thước nhóm và độ hạt.
- Khả năng ghép nhiều bảng/các kỳ.
- Các định danh gián tiếp và rare categories.
- Bản gốc/bản export có bị công khai đồng thời không.
- Người nhận có thông tin nền nào.

Hash, tokenization hoặc masking từng cột không tự biến bản ghi thành dữ liệu vô danh. Đặc biệt với mã học viên ổn định, hash có thể giữ khả năng liên kết qua nhiều báo cáo.

### 5.4. Mục đích công khai khác mục đích chia sẻ đối tác

Một đối tác được nhận báo cáo aggregate theo hợp đồng không có nghĩa có thể công khai lên website. Policy phải phân biệt `APPROVED_PARTNER_SHARE` với `APPROVED_PUBLICATION`. Khi người nhận có quyền chia sẻ tiếp (onward sharing), cần xác định nghĩa vụ/giới hạn theo hợp đồng hoặc policy tương ứng.

### 5.5. Không dùng “nhân viên có role admin” để bỏ quy trình công bố

Người vận hành storage có khả năng đổi ACL, nhưng không nhất thiết có quyền quyết định **nội dung dữ liệu học viên nào được public**. Tách resource admin, data owner, publisher và approver; áp kiểm soát SoD khi ảnh hưởng lớn.

## 6. Trust boundary và effective audience

### 6.1. Resource access không chỉ do UI quyết định

Một giao diện hiển thị “Restricted” nhưng IAM/resource policy ở lớp object storage có thể mở `anonymous read`. Hoặc ứng dụng kiểm tra login, trong khi CDN có direct origin URL bỏ qua ứng dụng. Cần xác định **effective access** qua toàn bộ đường:

- IAM/ACL và inherited sharing.
- Resource/bucket policies.
- Public ACL/website hosting.
- Signed URL và tokens.
- CDN cache/origin policies.
- Proxy route và server-side authorization.
- User/group membership, guest accounts và external forwarding.
- Search indexing, document embedding và publish/export tooling.

Không suy luận “không thấy nút Share” là người ngoài không thể tải.

### 6.2. Một link có thể là bearer capability

Một URL chứa secret/token ký có thể cấp quyền truy cập cho **ai có URL** trong phạm vi hiệu lực. Điều này khác anonymous public object không yêu cầu token, nhưng rủi ro forward/leak vẫn tồn tại.

Cần kiểm tra:

- Scope: object cụ thể, method, audience, tenant, content/version.
- Expiry phù hợp.
- Nguồn phát hành và quyền mint link.
- Link có nằm trong log/referrer/email/analytics không?
- Có giới hạn dùng lại hoặc thu hồi trước hạn thực sự không?
- Người nhận có bắt buộc xác thực ngoài việc sở hữu URL không?

**TTL ngắn giảm cửa sổ truy cập, không làm link trở thành identity-bound** nếu không có ràng buộc danh tính thật.

### 6.3. Public read khác public write

Với object storage, policy nên phân biệt:

| Capability | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| `LIST` | Liệt kê tài sản/key | Tiết lộ metadata và hỗ trợ tìm mục tiêu |
| `READ/GET` | Tải nội dung | Rò payload |
| `WRITE/PUT` | Thêm hoặc sửa nội dung | Đưa file độc hại, thay dữ liệu |
| `DELETE` | Xóa dữ liệu | Mất tính sẵn sàng/chứng cứ |
| `CHANGE_ACL` | Đổi quyền | Mở rộng access |
| `GENERATE_SHARE_LINK` | Tạo bearer capability | Có thể đưa dữ liệu ra ngoài workflow |
| `PUBLISH_INDEX` | Đưa vào search/public catalog | Phát tán gián tiếp qua bản dẫn xuất |

Kiểm tra một `READ` route không chứng minh `WRITE`/`CHANGE_ACL` an toàn. Public write thường có tác động toàn vẹn nghiêm trọng ngay cả khi dữ liệu nguồn là PUBLIC.

### 6.4. External group và nested permission

Một folder “chỉ team A” có thể được chia sẻ tới group lồng nhau hoặc guest có access. Nếu review chỉ đọc nhóm cấp đầu, sẽ bỏ sót người ngoài phạm vi. Dùng dữ liệu identity/group membership từ nguồn có thẩm quyền khi đánh giá audience; khi không resolve được, ghi `UNKNOWN_AUDIENCE` và yêu cầu review.

## 7. Default private và chặn phát hành ở tầng thực thi

### 7.1. Quy tắc ban đầu an toàn

Với data asset mới:

1. Mặc định `PRIVATE`.
2. Gắn owner, classification và purpose.
3. Không tự cấp anonymous/public share.
4. Không đẩy content vào CDN/search index public trước approval.
5. Không đưa vào exported artifact hoặc static hosting nếu chưa kiểm tra.
6. Chỉ mở đúng audience/action/expiry sau quyết định có thẩm quyền.

Tất cả đường tạo file — API, batch job, import, CI, restore — phải tuân thủ mặc định, không chỉ thao tác qua UI.

### 7.2. Enforce ở đâu?

```mermaid
flowchart TD
    A["Asset created: default private"]
    B["Classification + owner + purpose"]
    C["Share/publish request"]
    D["Trusted policy evaluation"]
    E{"Public allowed?"}
    F["Apply scoped publication"]
    G["Verify actual anonymous exposure"]
    H["Protected audit + expiry/monitor"]
    I["Deny / minimize / require owner review"]
    J["Recompute after any label/ACL/route change"]
    A --> B --> C --> D --> E
    E -->|"Yes"| F --> G --> H --> J
    E -->|"No/Unknown"| I --> H
    J --> D
```

**Không cấp public ACL trước rồi kiểm tra bất đồng bộ sau** nếu chính sách yêu cầu prevention. Đường đó có một cửa sổ exposure không được phép.

### 7.3. Preventive và detective controls

| Nhóm | Ví dụ | Giới hạn |
| --- | --- | --- |
| Preventive | Default private, block public ACL, policy deny, required approvals | Không xử lý được các bản đã tải trước đó |
| Detective | Scan public endpoints/ACLs, drift detection, DLP alerts | Phát hiện sau khi exposure có thể đã xảy ra |
| Corrective | Revoke shares, disable public origin, purge cache, rotate exposed secret | Không luôn thu hồi bản sao bên ngoài |
| Compensating | Tạm cô lập bucket, chặn network route, hạn chế token | Cần kiểm tra ảnh hưởng tới nghiệp vụ |

Đối với dữ liệu nhạy cảm, nên kết hợp **ngăn từ đầu + phát hiện sai lệch + khả năng phản ứng**, không chọn một lớp rồi coi là đầy đủ.

### 7.4. Policy-as-code phải tránh đánh dấu “an toàn” theo tên

Một object được đặt trong folder `public` không tự có quyền công khai hợp lệ. Ngược lại, một object `public-course-catalog.json` vẫn cần kiểm tra có field riêng tư bị thêm nhầm không. Quyết định dựa trên **verified classification, purpose và nội dung thực** chứ không chỉ path/extension.

### 7.5. Fail closed khi không đủ thông tin

Nếu thiếu owner, category, access graph hoặc recipient identity:

- Không tự tạo public link cho `UNKNOWN` asset.
- Đưa vào `REVIEW_REQUIRED`, theo deadline và owner.
- Có kênh chia sẻ thay thế cho mục đích hợp lệ nếu cần.
- Không để người gửi tự đổi nhãn sang `PUBLIC` để bỏ qua kiểm tra.

Việc “đã có link nên không thể dừng nghiệp vụ” là dấu hiệu cần thiết kế lại luồng approve và availability, không phải lý do bỏ bảo vệ lâu dài.

## 8. Chia sẻ có danh tính thay vì anonymous link

### 8.1. Identity-bound sharing

Với tài liệu đối tác có quyền, một kênh an toàn hơn có thể:

- Xác minh danh tính recipient qua SSO/federation/MFA phù hợp.
- Giới hạn theo project/course/tenant, nhóm người hoặc tài khoản cụ thể.
- Chỉ cho `VIEW` hoặc `DOWNLOAD` khi cần.
- Dùng access expiry và review trigger.
- Audit actual viewers/downloads trong phạm vi có thể.
- Thu hồi quyền khi purpose/contract hết hiệu lực.
- Đặt retention của file gốc và bản xuất.

Identity-bound access không ngăn tuyệt đối screenshot hoặc người nhận chụp/lưu bản sao; đây là giới hạn thực tế cần đánh giá cùng thỏa thuận/chính sách.

### 8.2. So sánh lựa chọn

| Cách chia sẻ | Kiểm soát người nhận | Vấn đề còn lại |
| --- | --- | --- |
| Public website/object | Không yêu cầu identity | Chỉ dành cho nội dung được duyệt public |
| Unlisted “Anyone with link” | Sở hữu link | Forward và leakage |
| Presigned URL scoped | Token, method/object/expiry theo provider | Bearer URL có thể bị chuyển tiếp trong hạn |
| Named-user cloud share | Danh tính và quyền theo provider | Guest/forwarding/group expansions |
| Secure portal | Authn/authz, expiry, audit và policy | Bản đã tải/screenshots khó thu hồi |
| Protected API | Authn/authz theo action/record/field | Nếu endpoint có BOLA hoặc export rộng vẫn rò |
| Published aggregate | Giảm dữ liệu trước public | Cần kiểm tra suy luận/tái nhận diện |

### 8.3. Không nhầm “không cho tải” với “không thể sao chép”

Một viewer chỉ được xem qua browser có thể vẫn chụp màn hình hoặc dùng công cụ riêng để trích xuất nội dung nếu nó được render. Những tính năng “disable download” giảm một số thao tác, **không phải bằng chứng tuyệt đối không thể copy**. Với dữ liệu RESTRICTED, xem xét có cần cung cấp nội dung cho audience đó không ngay từ đầu.

## 9. Object storage: bucket/container/object permissions

### 9.1. Các cấp quyền cần nhìn

Trên hệ thống object storage, tính public có thể phụ thuộc:

- Bucket/container-level IAM.
- Object-level ACL và các cơ chế ACL hiện hành.
- Access policies, role assignments hoặc resource grants.
- Anonymous public access settings.
- Static website/public endpoints.
- CDN/origin connections.
- Access points, aliases, cross-account roles.
- Presigned URL hoặc temporary credentials.
- Legacy policies/permissions và restore workflows.

Semantics khác nhau theo AWS S3, Azure Blob, Google Cloud Storage hoặc sản phẩm khác; **không chép quy tắc của một provider sang provider khác**. Cần kiểm tra cấu hình thực và hiệu lực quyền.

### 9.2. Block public access là control quan trọng, nhưng phải xác minh

Các dịch vụ thường có controls ngăn anonymous/public access ở account/project/bucket. Bật control ở phạm vi phù hợp giúp giảm rủi ro một ACL/policy vô ý mở quyền. Tuy nhiên:

- Không tự hạn một signed link đã cấp nếu cơ chế khác cho phép.
- Không sửa sai API authorization hoặc bản copy ngoài storage.
- Không có nghĩa tất cả resource policies/legacy shares đã được xem.
- Có thể gây lỗi cho public assets hợp lệ; nên tách vùng public-approved với vùng dữ liệu nhạy cảm.

Đối với public catalog, nên quản trị **khu vực phát hành riêng** và không trộn PII với static public bucket.

### 9.3. Cấu trúc storage theo phân loại

```text
approved-public-assets/
  course-catalog/
  approved-brand-material/

confidential-learning-data/
  tenant-scoped/
  assessment-evidence/

restricted-verification/
  document-refs/

protected-backups/
  snapshots/
```

Đây là cách hình dung phạm vi, không phải chính sách IAM tự động. Dù tách bucket, vẫn cần policy deny, owner, encryption, access logs, review và kiểm chứng endpoint.

### 9.4. Object versioning và “đã xóa”

Xóa current object hoặc đổi ACL không luôn xóa versions cũ hay bản CDN cache. Một version có thể được truy cập qua cơ chế riêng nếu principal có quyền. Khi xử lý exposure, cần xác định **versions, replicas, cache và backup lifecycle**; không đánh dấu mọi bản đã biến mất chỉ vì URL chính trả 404.

### 9.5. Cross-account/tenant access

Một bucket không public anonymous nhưng share rộng cho external cloud account có thể vẫn vượt purpose. Review phải phân biệt:

1. Anonymous public access.
2. Cross-account named principal.
3. External tenant rộng.
4. Vendor role assumptions.
5. Temporary signed access.

“Not public” không có nghĩa “only authorized learners can read”. Cần kiểm tra người nhận thực sự và các hành động được phép.

## 10. Cloud documents, shared drives và collaboration tools

### 10.1. Tài liệu có nhiều lớp chia sẻ

Trong hệ thống quản lý tài liệu, access có thể đến từ:

- File được chia sẻ trực tiếp cho user.
- Quyền kế thừa từ folder/shared drive/workspace.
- Nhóm, guest và external federation.
- Link anyone-with-link, domain-wide hoặc organization-wide.
- Publish-to-web hoặc embedded viewer.
- Connector tích hợp email/chat/SaaS.
- Bản copy/duplicate nằm tại một workspace khác.

Đổi quyền trên **một file** có thể không giải quyết được bản sao đã copy sang folder/public drive khác. Cần review inheritance và data lineage.

### 10.2. “Viewer” và “Editor” đều cần quản trị

| Role hiển thị | Nguy cơ |
| --- | --- |
| Viewer | Có thể xem và trong một số sản phẩm có thể sao chép nội dung/ảnh màn hình |
| Commenter | Bình luận có thể chứa thông tin nhạy cảm; vẫn xem được content |
| Editor | Sửa nội dung, chia sẻ tiếp hoặc tạo bản copy tùy policy |
| Manager/Owner | Có thể thay group/access và publication settings |

Không tự suy quyền theo tên role chung. Các chức năng cụ thể khác nhau theo sản phẩm và cài đặt; kiểm tra `effective actions` và quyền được phép share tiếp.

### 10.3. Chính sách “public by exception”

Một quy trình thực tế:

1. Creator tạo tài liệu mặc định **private**.
2. Classification service hoặc data owner gắn nhãn.
3. Khi yêu cầu `ANYONE_WITH_LINK` hoặc `PUBLISH_TO_WEB`, hệ thống kiểm tra nội dung/nhãn và quyền actor.
4. Nếu `PUBLIC_APPROVED`, áp quyền tương ứng cho phiên bản được duyệt.
5. Nếu `INTERNAL/CONFIDENTIAL/RESTRICTED/UNKNOWN`, từ chối hoặc yêu cầu tạo bản đã giảm dữ liệu và được duyệt mới.
6. Ghi review/expiry, theo dõi access drift và bản copy.

Không dùng một allowlist duy nhất cho tất cả thành viên nhóm quản trị tài liệu nếu họ có thể tự hạ nhãn để mở quyền.

### 10.4. Shared drive và guest lifecycle

Một external guest được mời để xem báo cáo theo hợp đồng có thể còn trong group sau khi dự án kết thúc. Việc review định kỳ phải xét **membership và quyền ở folder**, không chỉ file được cấp một lần. Khi user rời đi, thu hồi quyền có thể cần kiểm tra link bearer và các copies đã tạo.

### 10.5. Search in collaboration platforms

Một tài liệu chưa public Internet nhưng được index trong workspace tìm kiếm chung có thể bị lộ nội bộ rộng. Với những công cụ search/tìm kiếm:

- ACL phải được kế thừa/đánh giá cùng source.
- Snippet không được hiển thị cho actor không có quyền.
- Khi file đổi nhãn hoặc revoke quyền, index cần cập nhật.
- Lưu ý cache, preview và dữ liệu export từ search.

**Không dựa vào “click file thì bị 403” nếu preview/snippet đã hiển thị nội dung.**

## 11. API và ứng dụng: public endpoint không đồng nghĩa public resource

### 11.1. Các anti-pattern phổ biến

```text
GET /api/public/grades?learnerId=L-101
GET /files/download?id=verification-001
GET /api/export?tenantId=somebody-elses-tenant
GET /api/catalogs/course-101/attachments
```

Tên route có `public` hoặc không yêu cầu session không chứng minh nội dung phía sau đã được duyệt. Cần **server-side action/resource authorization**:

- Có cho actor anonymous truy cập không?
- Resource có đúng `PUBLIC_APPROVED` không?
- Các trường/tệp dẫn xuất có cùng classification không?
- Có multi-tenant boundary không?
- User có thể thay path/id để đọc bản ghi khác (BOLA/IDOR) không?
- Có trả entity chứa field nội bộ dù UI ẩn không (BOPLA/overexposure)?

### 11.2. Chia public catalog khác raw learner data

Một endpoint công khai hợp lệ có thể là:

```json
{
  "courseId": "C-07",
  "title": "Nhập môn lập trình",
  "enrollmentOpen": true
}
```

Không tự đưa các trường:

```json
{
  "courseId": "C-07",
  "title": "Nhập môn lập trình",
  "ownerPersonalEmail": "teacher@example.test",
  "enrolledLearnerEmails": ["learner@example.test"],
  "internalModerationNotes": "PRIVATE-TEST-ONLY"
}
```

Trường có thể hợp lệ cho admin/internal API nhưng không thuộc schema đã phê duyệt public. Dùng **DTO/projection rõ**, test schema và không serialize toàn entity.

### 11.3. Authentication không đủ nếu URL còn bypass

Một trang frontend yêu cầu đăng nhập nhưng tải PDF trực tiếp từ static host có thể tạo đường bypass nếu URL đoán được. Ngược lại, đặt JWT ở frontend nhưng backend không validate token hoặc không check owner cũng có thể lộ. Bảo vệ phải tồn tại **ở điểm thực trả tài nguyên**, không chỉ nút trên UI.

### 11.4. CORS không phải access control

CORS là cơ chế để browser quyết định trang web origin nào được đọc response từ JavaScript theo quy tắc browser. Nó **không phải authorization cho tài nguyên** và không ngăn client HTTP trực tiếp gọi endpoint. Việc `Access-Control-Allow-Origin` được cấu hình chặt không sửa endpoint trả hồ sơ cho anonymous request.

### 11.5. Cache và anonymous/public split

Trên cùng một CDN/API Gateway, response public và response user-specific cần caching policy tách biệt:

- Không cache body cá nhân vào shared public cache.
- Dùng response headers/cache key phù hợp.
- Không để cookie/Authorization bị bỏ qua khi quyết định cache.
- Purge/invalidate khi phát hiện response bị phát hành sai.
- Test với các principal/tenants khác nhau để tránh cross-user leakage.

Cache key thiếu identity hoặc scope có thể làm một request được phép tạo response cho người khác. Đây là **cross-tenant data exposure**, có thể xảy ra dù source API luôn xác thực.

## 12. CDN, static website, preview và công cụ xuất bản

### 12.1. Public site build có thể vô tình chứa private data

Một quy trình build static site có thể copy tất cả file từ thư mục `content/assets` lên public bucket. Nếu một developer bỏ CSV chứa điểm hoặc screenshot hỗ trợ vào assets, file có thể được công khai cùng website.

Cần:

1. Explicit allowlist thư mục/loại artifact được phát hành.
2. Classification/data contract cho asset.
3. Check secret/PII/test data trong build.
4. Approval cho nguồn và phiên bản public.
5. Quản trị file tạm, source maps, build outputs và artifacts.
6. Verify đường CDN/origin và khả năng tải anonymous.

### 12.2. Path không phải classification

Chuyển file `private-report.csv` sang `/assets/public/report.csv` không làm nội dung thành public. Cần **review content và purpose**; folder chỉ là một enforcement boundary hỗ trợ.

### 12.3. CDN cache là một bản sao

Sau khi đổi origin permission, bản cache có thể vẫn tồn tại tùy CDN/policy. Xử lý exposure cần:

- Định danh đúng cache keys/URLs/variants.
- Purge/invalidation theo provider.
- Kiểm tra từ endpoint public không đăng nhập.
- Xem signed URLs, aliases và bản build trước.
- Ghi giới hạn bên ngoài (browser caches, downloads, third-party mirrors).

Không khẳng định xóa origin xong là tất cả người dùng không còn thấy nội dung.

### 12.4. Previews, thumbnails và document converters

Một tài liệu PDF được convert thành ảnh preview. Nếu preview service lưu vào public CDN path hoặc search index không kiểm soát, dữ liệu có thể lộ dù PDF gốc là private. **Derivative assets phải được phân loại và quản lý ACL/retention**, không hạ nhãn vì là thumbnail.

### 12.5. Indexability không phải privacy control

`robots.txt`, `noindex` hoặc xóa một URL khỏi search engine **không phải biện pháp ngăn người có URL trực tiếp đọc nội dung**. Chúng hỗ trợ quản trị indexing trong hoàn cảnh thích hợp; muốn bảo vệ dữ liệu cần **authorization và resource access control** thực.

## 13. Git repositories, source artifacts và CI/CD

### 13.1. Public repository là một đường xuất dữ liệu

Những nội dung có thể bị đưa lên repo công khai:

- API keys, credentials, signing keys.
- File `application-prod.yml` chứa secret.
- SQL dumps, data fixtures lấy từ production.
- Screenshot có thông tin học viên.
- Export report, log hoặc test input.
- Terraform state, deployment inventories.
- Notebook với kết quả truy vấn cá nhân.

Với secret đã lộ, **xóa commit mới nhất không đủ** nếu secret còn trong Git history, clones, cache, forks hoặc đã bị dùng. Cần xử lý credential như sự cố: rotate/revoke, đánh giá phạm vi và bản sao.

### 13.2. Prevention tại thời điểm commit/publish

- Repository mặc định private trừ khi có approval.
- Hạn quyền đổi visibility thành public.
- Secret scanning và pre-commit/pre-push checks khi phù hợp.
- CI policy gate trước public release.
- Không copy production database vào test fixtures.
- Dùng synthetic data đã được thiết kế, không chỉ thay tên.
- Duyệt public release artifacts và source maps.
- Cấu hình branch protection/review theo rủi ro.

Secret scanning không thể phát hiện mọi PII hoặc nội dung không có pattern. Kết hợp **data classification và artifact inventory**.

### 13.3. CI artifact và logs

Một CI runner có thể upload file test, build outputs hoặc log làm public artifact; giữ trong thời gian dài hoặc chia sẻ link không đúng. Reviewer cần:

- Identity/purpose của pipeline.
- Tập file được thu thập.
- Public/organization/guest access.
- Retention và secret handling.
- Logs có in payload hoặc token không.
- Quản lý tải/copy sau khi release.

### 13.4. IaC kiểm soát đường công khai

Một pipeline có thể thay bucket policy, CDN origin, repository visibility hoặc IAM trust. Trước khi apply:

1. Phân tích thay đổi resource-policy/ACL.
2. Xác định có tạo anonymous access hoặc cross-account principal không.
3. So với approved public asset registry.
4. Đánh giá classification của dữ liệu hiện có trong resource.
5. Chặn hoặc yêu cầu approval khi policy vượt scope.
6. Sau deploy, kiểm tra hiệu lực quyền thật.

Không tin tuyệt đối IaC plan nếu có sửa ngoài pipeline hoặc quyền hiệu lực phụ thuộc nhiều tầng khác.

## 14. Logs, telemetry, support tickets và dữ liệu thử

### 14.1. Log có thể trở thành đường công khai

Một dashboard observability hoặc log file được share qua public URL có thể chứa:

- Authorization headers hoặc token bị ghi nhầm.
- Email, IP, mã học viên.
- Raw request/response bodies.
- Query parameters có signed links.
- Error stack trace, internal hostnames.
- Screenshot/attachment trong incident ticket.

Không cho rằng “log chỉ là kỹ thuật nên không có PII”. Classification cần dựa trên **nội dung thực, source và risk**.

### 14.2. Khử dữ liệu tại nơi phát sinh log

Thay:

```json
{
  "event": "assessment_error",
  "email": "learner@example.test",
  "studentToken": "TEST-SECRET-TOKEN",
  "requestBody": {"grade": 88, "notes": "PRIVATE-TEST"}
}
```

Bằng event tối thiểu:

```json
{
  "event": "assessment_error",
  "requestRef": "REQ-TEST-017",
  "resourceRef": "assessment-service",
  "errorCode": "AUTHORIZATION_SCOPE_MISMATCH",
  "status": "DENIED"
}
```

Không đưa raw PII vào log rồi kỳ vọng DLP ở bước export sẽ sửa hết bản sao đã tạo.

### 14.3. Ticket và attachment

Một nhân viên gửi đường dẫn public tới bug report chứa screenshot có học viên. Issue tracker có thể được đặt public hoặc shared với vendor. Cần phân loại ticket/attachment, kiểm soát người xem, và có bản **sanitized reproduction** nếu cần chia sẻ rộng.

### 14.4. Test clones và synthetic data

Môi trường staging/QA thường có quyền rộng hơn production. Nếu copy dữ liệu production vào staging rồi mở preview URL public, vẫn là data exposure. Giải pháp:

- Không copy production data nếu synthetic đủ.
- Khi thật sự cần, dùng authorization, masking và retention được phê duyệt.
- Hạn ingress/test credentials, public URLs và CI artifacts.
- Đặt TTL của temporary copies, snapshots, logs.
- Không hạ nhãn chỉ vì có chữ `test` trong tên file.

### 14.5. Public analytics và data warehouses

Một bảng tổng hợp có thể được publish thành dashboard rộng. Cần kiểm tra độ hạt của aggregate, drill-down endpoints, export permissions, filter combinations và small-cell inference. **Một biểu đồ không chứa tên chưa chắc không tiết lộ cá nhân** nếu nhóm quá nhỏ.

## 15. Search index, AI/RAG và các bản dẫn xuất

### 15.1. Đường từ tài liệu private tới chatbot công khai

Một chatbot hỏi đáp khóa học có thể dùng RAG:

```mermaid
flowchart LR
    SRC[("Learning documents")]
    EXT["Text extraction / chunks"]
    VEC[("Vector / search index")]
    RET["Retriever"]
    LLM["Model response"]
    WEB["Anonymous web visitor"]
    SRC --> EXT --> VEC --> RET --> LLM --> WEB
```

Nếu tài liệu nguồn gồm hỗ trợ riêng, bảng điểm hoặc chứng từ mà không có ACL propagation, chatbot có thể trích dẫn nội dung nhạy cảm cho người không được phép. **Không coi vector/embedding là tự động vô danh**, và không dựa vào “prompt yêu cầu model không tiết lộ” thay authorization.

### 15.2. Điểm kiểm soát

| Giai đoạn | Kiểm soát |
| --- | --- |
| Ingestion | Chỉ nguồn được phép index; gắn label/owner/purpose |
| Chunking | Tối thiểu hóa nội dung, tránh ghi raw vào logs |
| Embedding | Đánh giá khả năng liên kết, provider sharing và retention |
| Index/storage | Phân quyền theo tenant/audience, bảo vệ bản lưu |
| Retrieval | Filter theo quyền user trước khi trả chunk |
| Generation | Không đưa chunk ngoài scope vào prompt/model |
| Citation/snippet | Kiểm tra không lộ nội dung private qua preview |
| Deletion/update | Gỡ/cập nhật chunk và cache khi source thay quyền |

### 15.3. Public chatbot cần public-approved corpus

Một bot tư vấn tuyển sinh công khai có thể chỉ index catalog/FAQ đã duyệt public. Nếu cần trả lời câu hỏi riêng của học viên, phải dùng **authenticated session và retrieval authorization theo learner/tenant**, không chỉ lọc theo metadata do client tự gửi.

### 15.4. Search cache và snippets

Nếu file gốc được chuyển `PUBLIC` → `CONFIDENTIAL`, search index có thể còn text cũ. Workflow phải:

1. Nhận event label/access change từ nguồn tin cậy.
2. Cập nhật hoặc loại chunk/index theo policy.
3. Xóa snippet/cache public trong scope kiểm soát.
4. Thử retrieval bằng anonymous/other-tenant principal.
5. Ghi bằng chứng và phần external cache không xác minh được.

### 15.5. Không gửi raw tài liệu sang external DLP/AI tùy ý

Muốn phát hiện PII bằng OCR/classifier của vendor có thể tạo **một kênh chia sẻ dữ liệu mới**. Trước khi quét, đánh giá data minimization, provider agreement, permitted regions, retention, training usage và quyền; nếu không có căn cứ, chọn local/on-prem approach hoặc hold/review phù hợp.

## 16. Detect và classify: tìm sai lệch public exposure

### 16.1. Nhiều tín hiệu phải được kết hợp

| Tín hiệu | Nhận ra | Điểm mù |
| --- | --- | --- |
| Classification label | Tài sản tự nhận đã được gắn nhãn | Nhãn stale/giả hoặc không được propagate |
| Exact data match/fingerprint | Dữ liệu giống nguồn cần bảo vệ | Bản đã biến đổi hoặc thiếu coverage |
| Regex/keyword | Mẫu ID, secret, học viên | False positives/false negatives |
| OCR/document parsing | Text trong PDF/ảnh | Unsupported, encrypted, limits |
| IAM/ACL exposure scanner | Public grants/anonymous paths | Không đánh giá đủ data content |
| URL crawler có phạm vi | Endpoint anonymous hoạt động | Không thấy route chưa biết hoặc nội dung sau login |
| CSPM/CI policy checks | Resource config/IaC drift | Có thể thiếu runtime bypass |
| Audit/access analytics | Ai đã gọi hoặc tải theo log | Log thiếu, không chứng minh người nhận thực sự |
| Data lineage | Bản copy/derived assets từ nguồn | Catalog không đầy đủ |

Kết luận đúng thường cần **nội dung nhạy cảm + quyền hiệu lực + ngữ cảnh/purpose**, không phải chỉ một detector.

### 16.2. Phân biệt không phát hiện và không kiểm tra được

Ví dụ:

```text
Asset: grade-export-2026-q4.zip
Scanner result: UNINSPECTABLE_ENCRYPTED_ARCHIVE
Classification: CONFIDENTIAL (from trusted catalog)
Requested action: MAKE_PUBLIC
Policy outcome: DENY_OR_REVIEW
```

Không đổi `UNINSPECTABLE` thành `CLEAN`. Khi source có nhãn nhạy cảm hoặc owner không rõ, thiếu parser coverage là lý do giữ private cho tới khi xử lý.

### 16.3. False positive và false negative

- **False positive:** tài liệu public-approved bị detector nhận nhầm vì một mã số trông giống ID cá nhân.
- **False negative:** screenshot chứa mã truy cập hoặc spreadsheet hidden sheet chưa được quét.

Đánh giá detector theo precision/recall trên synthetic/labeled test set và theo loại file/ngôn ngữ/độ lớn. Không tắt mọi rule chặn public chỉ vì một mẫu giả; cũng không sử dụng confidence model như bằng chứng tuyệt đối có/không có dữ liệu nhạy cảm.

### 16.4. Không lưu matched secrets trong evidence

Một public exposure scanner phát hiện token không cần đưa token nguyên văn vào SIEM/ticket. Có thể ghi data category, detection ref, resource ref, policy version, access route và risk; phần raw chỉ được lưu ở protected evidence nếu thực sự cần và có authority.

### 16.5. Scan định kỳ không thay gate ngăn từ đầu

Nếu scanner chạy mỗi 24 giờ, một file nhạy cảm có thể công khai nhiều giờ trước khi bị phát hiện. Với tài nguyên rủi ro cao, phải **chặn khả năng mở anonymous access tại nguồn**, dùng detection làm lớp phụ và theo dõi drift.

## 17. Policy thiết kế cho yêu cầu công khai

### 17.1. Bộ quyết định đề xuất

| Verdict | Ý nghĩa | Điều kiện điển hình |
| --- | --- | --- |
| `ALLOW_PUBLICATION` | Cho phép phát hành phiên bản cụ thể | Verified public label + purpose + authorized approver |
| `ALLOW_NAMED_SHARING` | Chia sẻ có danh tính | Approved recipient, tenant/action/expiry |
| `REQUIRE_MINIMIZATION` | Phải tạo bản ít dữ liệu hơn | Source có PII nhưng purpose chỉ cần aggregate |
| `REQUIRE_OWNER_APPROVAL` | Chưa đủ authority/purpose | Internal tài liệu cần publish ngoại lệ |
| `DENY_PUBLIC` | Không cho anonymous access | CONFIDENTIAL/RESTRICTED, secrets, dữ liệu ngoài purpose |
| `REVIEW_UNKNOWN` | Không đủ thông tin để quyết định | Classification thiếu, uninspectable, audience không xác định |
| `REVOKE_AND_VERIFY` | Phát hiện quyền hiện có trái policy | File đã bị share public trước đó |

Đây là vocabulary thiết kế, không phải danh sách verdict của một cloud provider. Mọi `ALLOW_PUBLICATION` phải ràng buộc **đúng asset/version/content**, không là quyền “cho phép xuất mọi dữ liệu sau này”.

### 17.2. Policy YAML minh họa

```yaml
public_sharing_policy:
  policy_ref: public-sharing-protection-v3
  owner_ref: data-governance-owner
  default_visibility: PRIVATE
  covered_surfaces:
    - object_storage
    - document_sharing
    - public_web_assets
    - application_download_api
    - data_export
    - ci_artifacts
    - search_index
  mandatory_denies:
    - condition: verified_classification_is_restricted
      action: MAKE_ANONYMOUS_PUBLIC
    - condition: sensitive_secret_detected
      action: MAKE_ANONYMOUS_PUBLIC
    - condition: missing_trusted_classification
      action: MAKE_ANONYMOUS_PUBLIC
    - condition: uninspectable_asset_with_unknown_contents
      action: MAKE_ANONYMOUS_PUBLIC
  public_allow_requirements:
    trusted_label: PUBLIC_APPROVED
    approved_publication_purpose: true
    approved_asset_version: true
    actor_has_publisher_permission: true
    data_owner_approval: true
    source_and_derivatives_reviewed: true
  named_external_share_requirements:
    named_recipient_scope: true
    business_purpose_ref: required
    resource_action_scope: required
    expiry_or_review_trigger: required
    permitted_channel: approved_secure_portal
  evidence:
    record_raw_content: false
    bind_decision_to_asset_version: true
    verify_anonymous_access_result: true
    audit_owner_approver_and_policy_version: true
  review_triggers:
    - classification_changed
    - object_or_acl_changed
    - public_origin_or_cdn_changed
    - new_copy_created
    - sharing_expired
    - recipient_group_changed
```

Đây là **schema giả lập**. Nó không trực tiếp trở thành Terraform/S3 policy, Azure RBAC, Google IAM hay Drive DLP configuration. Cần ánh xạ vào capability từng provider, kiểm tra precedence/deny và test hiệu lực thực tế.

### 17.3. Tránh bypass thông qua exception rộng

Một ngoại lệ “nhóm marketing được publish” có thể mở cả source data nếu không ràng buộc file/version/schema. Exception đúng cần giới hạn:

- Identity/role người đề nghị.
- Asset/version/content digest hoặc catalog reference.
- Audience/destination.
- Purpose và scope.
- Approved actions.
- Người phê duyệt có authority.
- Expiry/review trigger.
- Quy tắc ưu tiên của mandatory denies.

Khi data label hoặc nội dung đổi, exception không tự áp vào phiên bản mới nếu chưa có quyết định.

### 17.4. Chính sách ở tầng nào?

```mermaid
flowchart LR
    APP["Application share workflow"]
    POL["Trusted policy + data catalog"]
    IAM["Storage/Drive/API access controls"]
    DET["DLP/CSPM/CI drift checks"]
    AUD["Protected evidence"]
    APP -->|"Evaluate before mutation"| POL
    POL -->|"Approve scoped action"| IAM
    IAM -->|"Actual state"| DET
    DET -->|"Mismatch/incident"| POL
    POL --> AUD
    DET --> AUD
```

**Policy engine không phải source of truth duy nhất**. Sau approval, IAM/ACL ở provider vẫn có thể sai hoặc bị thay ngoài workflow; cần reconcile và detection.

## 18. SQL: inventory chia sẻ và phát hiện candidate cần review

### 18.1. Lược đồ metadata minh họa

```sql
-- PostgreSQL schema do tổ chức tự thiết kế cho inventory.
-- Không phải bảng hệ thống đã có sẵn tại cloud storage.
CREATE TABLE sharing_asset_inventory (
    asset_ref          VARCHAR(160) PRIMARY KEY,
    source_ref         VARCHAR(160),
    version_ref        VARCHAR(160) NOT NULL,
    owner_ref          VARCHAR(160),
    tenant_ref         VARCHAR(120),
    environment        VARCHAR(30) NOT NULL,
    classification    VARCHAR(30) NOT NULL,
    purpose_ref        VARCHAR(160),
    intended_audience  VARCHAR(50) NOT NULL,
    effective_audience VARCHAR(50) NOT NULL,
    surface_ref        VARCHAR(160) NOT NULL,
    public_url_present BOOLEAN NOT NULL DEFAULT FALSE,
    policy_ref         VARCHAR(160) NOT NULL,
    last_observed_at   TIMESTAMPTZ NOT NULL,
    review_due_at      TIMESTAMPTZ,
    version            BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE sharing_review_decisions (
    review_ref        VARCHAR(160) PRIMARY KEY,
    asset_ref         VARCHAR(160) NOT NULL
        REFERENCES sharing_asset_inventory(asset_ref),
    decision          VARCHAR(80) NOT NULL,
    reviewer_ref      VARCHAR(160) NOT NULL,
    approved_version  VARCHAR(160) NOT NULL,
    policy_version    VARCHAR(80) NOT NULL,
    decision_at       TIMESTAMPTZ NOT NULL,
    verified_at       TIMESTAMPTZ,
    remediation_state VARCHAR(80) NOT NULL
);
```

Lược đồ cố ý đơn giản; một asset thực có thể có nhiều phiên bản và grant/URL. Hệ thống thật nên chuẩn hóa theo `(asset_ref, version_ref, destination_ref, principal_ref, action)`, có index/access control/tenant isolation, audit integrity và versioned evidence; không xem hai bảng minh họa là access-control engine.

### 18.2. Tìm tài sản nhạy cảm đang có dấu hiệu public

```sql
SELECT
    asset_ref,
    version_ref,
    owner_ref,
    classification,
    surface_ref,
    effective_audience,
    last_observed_at
FROM sharing_asset_inventory
WHERE classification IN ('CONFIDENTIAL', 'RESTRICTED')
  AND (
      effective_audience = 'ANONYMOUS_PUBLIC'
      OR public_url_present = TRUE
  )
ORDER BY last_observed_at DESC;
```

Đây là **candidate queue**. Một `public_url_present` có thể là link đã hết hạn hoặc chỉ có URL nhưng không truy cập anonymous; cần test quyền hiệu lực. Ngược lại, scanner không thấy URL không chứng minh không có share khác.

### 18.3. Tìm tài sản thiếu owner/purpose nhưng public

```sql
SELECT
    asset_ref,
    classification,
    intended_audience,
    effective_audience,
    surface_ref
FROM sharing_asset_inventory
WHERE effective_audience = 'ANONYMOUS_PUBLIC'
  AND (
      owner_ref IS NULL OR BTRIM(owner_ref) = ''
      OR purpose_ref IS NULL OR BTRIM(purpose_ref) = ''
  );
```

Không tự quyết định tất cả đều phải xóa; tài liệu public-approved thiếu metadata cũng cần bổ sung ownership/approval. Với dữ liệu nhạy cảm, cần containment theo rủi ro khi xác minh.

### 18.4. Phát hiện tài sản public chưa có approval cho version hiện tại

```sql
SELECT
    a.asset_ref,
    a.version_ref,
    a.classification,
    a.surface_ref,
    a.last_observed_at
FROM sharing_asset_inventory AS a
WHERE a.effective_audience = 'ANONYMOUS_PUBLIC'
  AND NOT EXISTS (
      SELECT 1
      FROM sharing_review_decisions AS r
      WHERE r.asset_ref = a.asset_ref
        AND r.approved_version = a.version_ref
        AND r.decision = 'ALLOW_PUBLICATION'
        AND r.remediation_state = 'VERIFIED_COMPLETE'
  );
```

Đây là detection query để phân loại việc cần review; **không có row approval** trong registry có thể do thiếu sync, không thay kết luận về policy. Cần xác minh nguồn và hiện trạng, không tự động purge mọi file.

### 18.5. Detect sai lệch “đã yêu cầu revoke nhưng vẫn public”

```sql
SELECT
    a.asset_ref,
    a.surface_ref,
    a.effective_audience,
    r.review_ref,
    r.decision,
    r.remediation_state
FROM sharing_asset_inventory AS a
JOIN sharing_review_decisions AS r
  ON r.asset_ref = a.asset_ref
WHERE r.decision IN ('DENY_PUBLIC', 'REVOKE_AND_VERIFY')
  AND r.verified_at IS NULL
  AND a.effective_audience = 'ANONYMOUS_PUBLIC';
```

SQL chỉ phân tích metadata sau ingest. Cần điều kiện update/revision và reconcile để không bỏ sót grant mới ngoài registry. **Không dùng dashboard đẹp làm bằng chứng quyền đã thu hồi** nếu actual endpoint chưa được kiểm tra.

## 19. Spring Boot: từ yêu cầu chia sẻ tới quyết định có thẩm quyền

### 19.1. Anti-pattern: cho client tự chọn “public”

```java
// Không dùng làm authorization.
if (request.publicLink()) {
    storageClient.makePublic(request.objectKey());
}
```

Đoạn này tin dữ liệu do caller gửi và mở ACL không kiểm tra asset/classification/purpose/permission. Một người có quyền download tài liệu của mình không tự được quyền public tài liệu ấy.

### 19.2. Domain model an toàn hơn

```java
package com.example.learning.sharing;

public record ShareIntent(
        String assetRef,
        String requestedAudienceRef,
        String requestedAction,
        String purposeRef
) {}
```

`ShareIntent` chỉ là **yêu cầu**. Identity người yêu cầu phải lấy từ server authentication context; asset owner, classification, current version, group membership và policy phải lấy từ nguồn tin cậy. Không để caller tự khai `classification="PUBLIC_APPROVED"` hoặc `approvedBy="admin"`.

### 19.3. Một policy evaluator khái niệm

```java
package com.example.learning.sharing;

import java.util.Objects;

public final class SharePolicyService {
    private final TrustedAssetCatalog assets;
    private final AudienceDirectory audienceDirectory;
    private final SharingAuthorization authorization;

    public SharePolicyService(
            TrustedAssetCatalog assets,
            AudienceDirectory audienceDirectory,
            SharingAuthorization authorization) {
        this.assets = Objects.requireNonNull(assets);
        this.audienceDirectory = Objects.requireNonNull(audienceDirectory);
        this.authorization = Objects.requireNonNull(authorization);
    }

    public ShareVerdict evaluate(String authenticatedActorRef,
                                 ShareIntent intent) {
        if (intent == null || authenticatedActorRef == null) {
            return ShareVerdict.REVIEW_UNKNOWN;
        }
        var asset = assets.resolveTrustedVersion(intent.assetRef());
        var audience = audienceDirectory.resolve(
                intent.requestedAudienceRef());
        if (asset == null || audience == null
                || !asset.classificationIsVerified()
                || !audience.isFullyResolved()) {
            return ShareVerdict.REVIEW_UNKNOWN;
        }
        if (!authorization.actorCanRequestShare(
                authenticatedActorRef, asset, intent.requestedAction())) {
            return ShareVerdict.DENY_PUBLIC;
        }
        if (!authorization.purposeAllows(
                authenticatedActorRef, asset, intent.purposeRef())) {
            return ShareVerdict.DENY_PUBLIC;
        }
        if (audience.isAnonymous()) {
            if (!asset.isApprovedPublicVersion()
                    || !authorization.approverAuthorizedForPublic(asset)) {
                return ShareVerdict.DENY_PUBLIC;
            }
            return ShareVerdict.ALLOW_PUBLICATION;
        }
        return authorization.isNamedAudienceAllowed(
                authenticatedActorRef, asset, audience)
                ? ShareVerdict.ALLOW_NAMED_SHARING
                : ShareVerdict.REQUIRE_OWNER_APPROVAL;
    }
}
```

`TrustedAssetCatalog`, `AudienceDirectory`, `SharingAuthorization`, `ShareVerdict` và các methods là **application-specific interfaces/types** chưa được định nghĩa ở ví dụ. Đây là fragment mô tả separation of duties, không phải hệ thống production có thể biên dịch hoặc thay thế IAM/DLP. Đặc biệt, `approverAuthorizedForPublic(asset)` phải kiểm tra **approval cụ thể gắn với asset/version, purpose, actor, policy và thời hạn**, không phải một cờ booleans do client đặt.

### 19.4. Bind approval với nội dung và audience tại thời điểm publish

```text
function publish(assetRef, request):
    actor = trustedAuthenticationContext()
    asset = trustedCatalog.loadCurrentVersion(assetRef)
    audience = trustedDirectory.resolve(request.audience)
    decision = evaluatePolicy(actor, asset, audience, request.purpose)

    if decision != ALLOW_PUBLICATION:
        return DENIED_OR_REVIEW

    approval = loadVerifiedApprovalBoundTo(
        actor, assetRef, asset.version, asset.contentDigest,
        purpose, audience, policyVersion
    )
    if approval invalid:
        return DENIED

    current = trustedCatalog.reloadAtMutationBoundary(assetRef)
    if current.version or contentDigest changed:
        return REEVALUATE

    applyProviderScopedPublication(current, audience)
    verifyActualAnonymousAccessAndContentVersion()
    writeProtectedAuditAndMonitoringState()
```

Mô hình này hỗ trợ phòng **TOCTOU (time-of-check/time-of-use)**: file có thể bị thay giữa lúc DLP scan và lúc áp quyền public. Cần provider-specific atomicity/version preconditions, distributed locking hoặc workflow bù trừ; pseudocode **không bảo đảm giao dịch nguyên tử xuyên DB, storage, CDN và IAM**.

### 19.5. Kiểm tra download theo danh tính

```java
// Fragment minh họa: controller thực tế cần input validation, authn
// và service implementation đầy đủ.
@GetMapping("/api/learner-documents/{documentRef}/download")
public ResponseEntity<Resource> download(
        @PathVariable String documentRef,
        Authentication authentication) {
    var doc = documentCatalog.requireDocument(documentRef);
    permissionService.requireCanRead(
            authentication.getName(), doc);
    var content = protectedStorage.openAuthorized(doc);
    return ResponseEntity.ok()
            .header("Cache-Control", "private, no-store")
            .body(content);
}
```

Đây không phải controller compile-ready vì các fields/imports/types chưa được cung cấp. Điểm chính: **authorization ở server trước khi đọc object**, không chỉ ẩn nút tải trên client. Cần check tenant/record ownership, streaming limits, content type, filenames và error handling phù hợp. `Cache-Control: private, no-store` hỗ trợ hạn caching nhưng không thay bảo đảm storage/CDN và có những ràng buộc cụ thể theo cache implementation.

### 19.6. Không đưa signed URL vào log

```java
// Sai: có thể lộ bearer token khi URL chứa chữ ký.
log.info("Generated file URL: {}", signedUrl);

// Tốt hơn: ghi reference và policy outcome đủ dùng.
log.info("shareIssued assetRef={} audienceRef={} policyRef={}",
        assetRef, audienceRef, policyRef);
```

Ngay cả asset references và audience refs cũng có thể là metadata cá nhân, cần access control và retention.

## 20. Signed links và public-link lifecycle

### 20.1. Khi nào signed URL phù hợp?

Một signed URL thường hữu ích cho tải một file đã được **authorize ở thời điểm phát hành**, với scope object/action/expiry phù hợp. Nhưng cần biết:

- Ai có quyền sinh link?
- Link có ràng buộc người nhận không hay là bearer?
- Scope có chỉ một object/version không?
- TTL có phù hợp loại dữ liệu/thiết bị không?
- Có bị ghi ở header/query/log/referrer không?
- Có thể revoke sớm bằng cách nào theo provider?
- CDN có cache response vượt access policy không?

Không tự cho rằng presigned URL giải quyết mọi yêu cầu về zero trust hoặc recipient identity.

### 20.2. Phát hành đúng người nhận

Luồng:

```mermaid
sequenceDiagram
    participant U as Authenticated user
    participant A as Application sharing service
    participant P as Trusted policy/catalog
    participant S as Private storage
    participant L as Protected audit
    U->>A: Request access to assetRef
    A->>P: Verify actor, purpose, data label and scope
    P-->>A: Decision for current asset version
    alt Authorized
        A->>S: Generate scoped short-lived access if supported
        S-->>A: Controlled download capability
        A-->>U: Download through approved path
        A->>L: Log safe references and outcome
    else Denied
        A-->>U: Generic access-denied outcome
        A->>L: Audit denial without raw data
    end
```

Một số kiến trúc không muốn gửi bearer URL ra browser, mà dùng authenticated proxy/secure portal. Chọn theo threat model; kiểm tra scale/performance và khả năng thu hồi.

### 20.3. Quyền access hết hạn khác dữ liệu hết hạn

Một `link_expires_at` có thể là 15 phút; object file có retention được duyệt dài hơn vì business record. Ngược lại, source data hết purpose phải được xử lý theo retention/disposition riêng ngay cả khi link đã hết hạn. Không dùng một timestamp chung cho:

- Link/credential.
- User role/grant.
- File/object.
- Preview/cache.
- Backup.
- DLP review evidence.

### 20.4. Key/URL rotation và sự cố link leak

Nếu một link nhạy cảm bị chia sẻ ngoài purpose, cần xác định provider hỗ trợ revoke riêng link hay phải đổi object key/permissions/token issuer. Hành động thay secret có thể ảnh hưởng users hợp lệ, nên có kế hoạch. **Không hứa đổi ACL của file sẽ vô hiệu toàn bộ bản copy đã tải**.

## 21. Review và phê duyệt public publishing

### 21.1. Vai trò trong workflow

| Vai trò | Quyền và trách nhiệm |
| --- | --- |
| Data owner | Xác nhận loại dữ liệu, purpose, public suitability |
| Business publisher | Đề xuất phát hành bản cụ thể, đúng scope |
| Security/DLP owner | Kiểm tra rule, kỹ thuật và đường exposure |
| Privacy/compliance khi cần | Đánh giá nghĩa vụ chia sẻ, khả năng tái nhận diện |
| Platform/IAM owner | Áp ACL/resource policy, kiểm tra hiệu lực |
| Content reviewer | Kiểm tra phiên bản và nội dung public chính xác |
| Auditor | Xem evidence/decision trong phạm vi, không cần raw PII |
| Incident responder | Containment và xác minh khi đã lộ |

Quyền đặt ACL public của storage administrator **khác** quyền quyết định nội dung đã đủ điều kiện công bố. Với tác động cao, separation of duties là lớp bảo vệ quan trọng.

### 21.2. Luồng approval

```text
REQUESTED
  -> ASSET_CLASSIFIED
  -> CONTENT_AND_PURPOSE_REVIEW
  -> AUTHORIZED_APPROVAL
  -> PUBLICATION_PENDING
  -> PROVIDER_PERMISSION_APPLIED
  -> EFFECTIVE_PUBLIC_ROUTE_VERIFIED
  -> ACTIVE_PUBLIC_APPROVED
  -> REVIEW_DUE / RETIREMENT
```

Không đánh dấu `ACTIVE_PUBLIC_APPROVED` khi mới có một chữ ký nếu resource policy chưa được áp; cũng không công khai trước approval với lý do “sẽ kiểm tra sau”.

### 21.3. Exception có thể là chia sẻ external có danh tính

Nếu một hồ sơ cần gửi cho đối tác, thay vì mở public link có thể duyệt:

- Identified recipient(s).
- Dataset/field/case scope.
- Purpose và agreement.
- Time-bounded access.
- Channel được phép (secure portal).
- Reviewer và audit.

Một ngoại lệ external share không được mở thêm `anonymous public` chỉ để người nhận đỡ đăng nhập.

### 21.4. Mẫu exception

```yaml
sharing_exception:
  exception_ref: SHARE-EXC-2026-019
  asset_ref: assessment-summary-tenant-07-q4
  approved_version_ref: v3
  data_category: completion_aggregate
  source_classification: CONFIDENTIAL
  intended_use: approved_partner_reporting
  recipient_scope:
    named_principals: [verified-partner-contact-001]
  action_scope: [VIEW_APPROVED_SUMMARY]
  channel: identity_bound_secure_portal
  public_anonymous_access: false
  requester_ref: reporting-owner
  approver_ref: designated-data-owner
  policy_ref: restricted-sharing-policy-v2
  expires_at: "2026-12-10T00:00:00Z"
  audit_ref: protected-share-review-019
  state: APPROVED_SCOPED
```

Đây là data contract mẫu; file này **không tự thi hành quyền**. Cần tích hợp với authority, policy version, sharing platform và kiểm chứng actual grants.

### 21.5. Re-evaluate khi dữ liệu thay

Một trang khóa học đã được duyệt public ở phiên bản `v3`. Khi editor thêm danh sách học viên vào `v4`, không tự áp approval `v3` cho nội dung mới. Workflow publish cần **version/content-bound approval hoặc các điều kiện kiểm soát nội dung thay đổi**, đồng thời xem các phiên bản cũ trên CDN.

## 22. Audit, metrics và drift detection

### 22.1. Ghi bằng chứng ở mức nào?

```json
{
  "eventType": "public_sharing_decision_verified",
  "assetRef": "learning-catalog-course-C07",
  "versionRef": "v3",
  "classification": "PUBLIC_APPROVED",
  "purposeRef": "approved_course_publication",
  "requestedAudience": "ANONYMOUS_PUBLIC",
  "policyRef": "public-sharing-protection-v3",
  "decision": "ALLOW_PUBLICATION",
  "providerResult": "APPLIED",
  "effectiveAccessCheck": "PASS_FOR_TESTED_ROUTE",
  "reviewRef": "PUB-REV-2026-021",
  "verifiedAt": "2026-11-30T09:00:00Z"
}
```

Đây là ví dụ giả lập. `PASS_FOR_TESTED_ROUTE` có nghĩa đường được test hoạt động theo scope, **không tự kết luận mọi CDN edge/URL/copy đều có cùng trạng thái**. Event không cần raw nội dung khóa học, email học viên hoặc signed URL.

### 22.2. Chỉ số quan sát

| Metric | Ý nghĩa | Điểm cần tránh |
| --- | --- | --- |
| `unapproved_public_asset_count` | Candidate phát hiện public trái policy | Không đếm “0” nếu inventory thiếu |
| `public_permissions_created` | Thay đổi mở quyền | Không kết luận mọi change đều là incident |
| `external_share_overdue` | Named shares quá hạn review | Không đánh đồng với anonymous public |
| `unclassified_public_candidates` | Exposure thiếu nhãn đáng tin | Cần ưu tiên review |
| `anonymous_read_routes_verified` | Đã test đường anonymous | Scope cụ thể, không áp cho mọi URL |
| `public_access_block_coverage` | Storage/resources có preventive controls | Không thay app/API authorization |
| `public_policy_drift` | Permission thay ngoài workflow | Cần baseline nguồn tin cậy |
| `cdn_purge_pending` | Bản cache cần xử lý | CDN purge không xóa bản tải bên ngoài |
| `share_link_expiring` | Link sắp hết hạn | Link expiry không bằng source retention |
| `approval_version_mismatch` | Approval áp nhầm file version | Phải review re-publish |
| `unowned_public_resources` | Public asset thiếu owner | Gồm legitimate assets thiếu metadata |
| `sensitive_copy_lineage_unknown` | Không biết hết bản dẫn xuất | Không giả định an toàn |
| `false_positive_public_findings` | Detector cảnh báo sai | Tính trên mẫu có ground truth |
| `confirmed_external_access` | Evidence cho kết nối/tải trong phạm vi | Không suy đoán người nhận đã đọc |
| `remediation_partial_count` | Đã sửa một phần, route còn mở | Không đánh dấu completed |

### 22.3. Drift sau approval

Một resource đã được duyệt private hôm qua có thể bị đổi bằng cloud console, policy update hoặc file-copy today. Giám sát nên kết hợp:

```mermaid
flowchart LR
    BASE[("Approved policy + asset inventory")]
    LIVE[("Live IAM/ACL/API/CDN/repo")]
    SCAN["Effective access + content verification"]
    DIFF["Compare intended vs observed audience"]
    CASE["Risk-based alert / owner case"]
    FIX["Revoke / approve / minimize"]
    EVID[("Protected evidence")]
    BASE --> DIFF
    LIVE --> SCAN --> DIFF --> CASE --> FIX
    DIFF --> EVID
    FIX --> LIVE
```

Không dựa riêng vào lượt scan định kỳ nếu có khả năng **policy guardrails hoặc event-driven checks** tại thời điểm chia sẻ. Kết hợp chặn trước và phát hiện sau.

### 22.4. Chứng cứ privacy-safe

Lưu:

- Asset/route reference, owner, label, policy version.
- Intended/effective audience type.
- Decision, actor/approver, event timestamp.
- Provider response và verification result.
- Incident/remediation reference, phần chưa xác minh.

Không mặc định lưu:

- Full PDF/CSV.
- Ảnh giấy tờ, toàn email recipient.
- Signed URLs có bearer token.
- API keys/credentials.
- Raw traffic captures hoặc search text snippets.

Metadata vẫn có thể chứa thông tin cá nhân; áp least privilege, integrity và retention cho audit.

### 22.5. Bao phủ các môi trường

Theo dõi production, staging, sandbox, CI artifact stores, backups và disaster recovery. **Staging public** chứa bản clone production vẫn là rò dữ liệu, dù tên môi trường không phải production. Nếu scanner không có quyền nhìn một account/region, ghi `COVERAGE_UNKNOWN` thay vì `NO_FINDINGS`.

## 23. Khi phát hiện tài sản đã được chia sẻ công khai

### 23.1. Tình huống khẩn cấp khác review định kỳ

Một file `RESTRICTED` đang trả `200 OK` cho anonymous client có thể cần containment ngay theo incident runbook, không chờ chiến dịch kiểm kê tuần sau. Ngược lại, một trang catalog đã approved PUBLIC không nên bị tắt tùy tiện chỉ vì scanner thấy nó accessible.

Đánh giá dựa trên:

- Classification và loại thông tin.
- Tài sản/phiên bản/URL, cách public hóa.
- Thời gian exposure có thể có.
- Các quyền và anonymous read/write thực sự.
- Log khả dụng và mức tin cậy.
- Các bản sao/derivatives/caches/bên thứ ba.
- Ảnh hưởng vận hành nếu đóng route.

### 23.2. Quy trình ứng phó

```mermaid
flowchart TD
    A["Discover suspected public exposure"]
    B["Confirm asset identity and sensitivity"]
    C{"Active unapproved public access?"}
    D["Close or restrict public paths safely"]
    E["Preserve minimum protected evidence"]
    F["Map actual access, copies and impact"]
    G["Remove stale links/CDN/index and rotate secrets if needed"]
    H["Verify anonymous denied, approved users still allowed"]
    I["Retention, notification and business/legal response"]
    J["Fix root cause, policy gates and regression tests"]
    K["Close with scope and residual uncertainty"]
    A --> B --> C
    C -->|"Yes / high risk"| D --> E
    C -->|"Unclear"| E
    C -->|"No / approved public"| J
    E --> F --> G --> H --> I --> J --> K
```

Các bước có thể chạy song song. Với secret đang lộ, **rotate/revoke credential theo mức ưu tiên** có thể cần làm ngay, không chỉ chuyển file thành private. Không dùng việc xóa evidence tùy tiện để “đóng cảnh báo”, nhất là khi có preservation obligation.

### 23.3. Containment theo từng lớp

| Đường rò | Kiểm soát đầu tiên | Phần phải xác minh sau đó |
| --- | --- | --- |
| Object bucket anonymous | Gỡ/block public ACL/policy; có thể khóa route | Other access points, versions, CDN, signed links |
| Cloud document public | Thu hồi `anyone`/publish; review guest | Other copies, links, synced clients |
| Public API raw data | Enforce server-side authz/disable route | CDN cache, API clients, logs, alternate endpoint |
| Git repository | Chuyển private/hạn public và xử lý secrets | History, forks, clones, CI mirrors |
| Static CDN | Unpublish object/release và purge cache | Origin, alternate keys, edge validation |
| Public CI artifact | Giới hạn artifact và job permission | Logs, old builds, release mirrors |
| RAG/public search | Gỡ tài liệu khỏi corpus, filter quyền | Index, snippets, embeddings, generated caches |
| Shared email link | Thu hồi link/giảm ACL | Recipients, forwarded copies, offline downloads |

Một thao tác có thể không tác động tức thời đến mọi hệ thống. Phải theo dõi trạng thái `PARTIAL_REMEDIATION` thay vì ghi “đã xử lý” chỉ vì control plane API trả success.

### 23.4. Không suy luận từ HTTP status đơn lẻ

Một anonymous request nhận `403` tại URL chính là tín hiệu tốt cho đường đó. Nhưng:

- Object có alias/alternate domain.
- CDN có cache key khác, custom URL.
- Token bearer cũ vẫn hoạt động ở route khác.
- Version cũ có quyền read.
- Search index public vẫn có snippet.
- File đã được tải và nằm ngoài hệ thống.

`403` trên một URL không chứng minh tất cả copies và routes đã bị thu hồi. Kết quả test cần ghi chính xác **endpoint, identity, object version và thời điểm**.

### 23.5. Public access và confirmed exfiltration

Không kết luận chắc chắn attacker đã tải file từ việc public permission xuất hiện; cũng không kết luận chưa ai tải do log không thấy. Incident assessment cần phân biệt:

```text
POTENTIAL_ACCESS:
  permission path existed

VERIFIED_ANONYMOUS_REACHABILITY:
  controlled test read succeeded

OBSERVED_REQUEST:
  server/provider log recorded a request

CONFIRMED_TRANSFER:
  evidence supports a file/data response or download

EXTERNAL_COPY_UNKNOWN:
  cannot establish every recipient and copy
```

Các mức bằng chứng không thay quy định báo cáo cụ thể của tổ chức; người phụ trách phải đánh giá nghĩa vụ và tác động theo dữ liệu/luật/hợp đồng áp dụng.

### 23.6. Khi link bị lộ nhưng chưa thấy lượt tải

Nếu một bearer URL đã vào public chat, có thể:

1. Thu hồi hoặc thay quyền/capability theo provider.
2. Kiểm tra bất kỳ request đáng ngờ trong phạm vi logs.
3. Đổi object key/link token khi phương án được hỗ trợ.
4. Đánh giá bản sao qua cache/index/recipient.
5. Ghi time window và giới hạn bằng chứng.

Không yêu cầu uploader xóa tin nhắn public rồi mặc định URL không còn được biết tới.

### 23.7. Restore có thể tái mở tài sản

Backup/DR restoration có thể mang lại:

- Bucket policy cũ cho phép public read.
- Object version đã thu hồi.
- Website build chứa tệp sai.
- Search index với chunks bị gỡ.
- Token hoặc link cũ còn hiệu lực.

Workflow restore phải **reconcile access/publication state và deletion tombstones** trước khi mở phục vụ. Không để một snapshot cũ vô tình đưa dữ liệu đã private lại ra Internet.

## 24. Case study A: báo cáo đối tác bị bật “Anyone with link”

### 24.1. Bối cảnh

Một trung tâm đào tạo cần báo cáo số học viên hoàn thành khóa cho đối tác. Hệ thống:

- PostgreSQL lưu `assessment_results` với `learner_ref`, `course_id`, điểm và trạng thái.
- Job `completion-report` tạo file XLSX hàng quý.
- Cloud drive lưu file để gửi.
- Đối tác có danh sách recipient được phê duyệt.
- Nhóm vận hành sử dụng email để gửi thông báo.

Business purpose: **đối tác chỉ cần số người hoàn thành theo khóa/kỳ**, không cần danh tính, email, điểm từng học viên hoặc ảnh hồ sơ.

### 24.2. Lỗi

Job xuất raw rows từ PostgreSQL vào workbook. Một analyst chia sẻ file `Anyone with link - Viewer` vì người nhận không có tài khoản trong tổ chức. Link được gửi qua email, xuất hiện trong hệ thống ticket của đối tác và một bản preview được tạo.

Có ba lỗi độc lập:

1. **Data minimization:** tạo quá nhiều dữ liệu cho purpose.
2. **Sharing authorization:** anonymous link không gắn người nhận được phép.
3. **Lifecycle/copies:** preview, email, download, cloud audit và bản sao không được xét.

### 24.3. Classification/lineage

| Asset | Classification tham khảo | Intended audience | Review |
| --- | --- | --- | --- |
| `assessment_results` | CONFIDENTIAL | Service/giảng viên có quyền | Không được publish raw |
| `raw-completion-q4.xlsx` | CONFIDENTIAL | Internal controlled processing | Không phải artifact để gửi đối tác |
| `approved-completion-q4.csv` | Phân loại sau đánh giá aggregate | Named partner users | Chỉ những cột đã phê duyệt |
| Drive public preview | Theo nội dung file | Không phải anonymous | Gỡ và verify |
| Email chứa link | Metadata/link có thể nhạy cảm | Named contact | Giảm token exposure |
| Search index/cached copy | Theo nội dung nguồn | Phải theo source ACL | Kiểm tra purge/ACL |

### 24.4. Chuyển đổi từ raw report sang aggregate

Một query minh họa:

```sql
SELECT course_id,
       term_id,
       COUNT(DISTINCT learner_ref) AS completed_count
FROM assessment_results
WHERE tenant_id = :verified_tenant_id
  AND term_id = :approved_term_id
  AND completed = TRUE
  AND finalized = TRUE
GROUP BY course_id, term_id;
```

Đây là ví dụ để học. Định nghĩa “completed” trong thực tế có thể cần chọn attempt/kết quả hiệu lực theo quy tắc nghiệp vụ. Khi công bố aggregate cho audience rộng, vẫn phải xem cell size và nguy cơ tái nhận diện.

### 24.5. Quy trình khắc phục

1. Tạm ngừng anonymous sharing của raw workbook.
2. Xác minh actual link/ACL và các group/guest.
3. Rà soát audit/download logs theo phạm vi có quyền.
4. Kiểm kê preview, copies, email/tickets, phiên bản file.
5. Tạo artifact mới chỉ chứa data contract approved.
6. Review theo business purpose/audience, dùng identity-bound portal.
7. Test người không đăng nhập và guest ngoài danh sách bị deny.
8. Test đối tác hợp lệ xem được aggregate cần thiết.
9. Xử lý raw temporary file và bản dẫn xuất theo retention/hold hợp lệ.
10. Sửa export generator và share gate để tránh tái diễn.

### 24.6. Kết quả minh họa

```json
{
  "caseRef": "PUBLIC-SHARE-2026-021",
  "assetRef": "raw-completion-q4",
  "classification": "CONFIDENTIAL",
  "initialCondition": "ANONYMOUS_LINK_ENABLED",
  "decision": "REVOKE_PUBLIC_SHARE",
  "verification": [
    {"route": "drive-anonymous-link", "result": "DENIED"},
    {"route": "approved-partner-portal", "result": "SCOPED_ALLOW"}
  ],
  "derivedCopyReview": "IN_PROGRESS",
  "externalOfflineCopies": "NOT_FULLY_VERIFIABLE",
  "state": "PARTIAL_REMEDIATION_WITH_FOLLOW_UP"
}
```

Các trạng thái giả lập. Không đánh dấu `COMPLETED_ALL_COPIES` vì còn bản sao chưa kiểm chứng. Cần owner, deadline và workflow follow-up cho phần còn lại.

### 24.7. Lesson learned

**Ngăn công khai bắt đầu từ không tạo raw export nếu purpose chỉ cần aggregate.** DLP ở share gateway nên là lớp phòng thủ bổ sung. Khi link đã lộ, thu hồi quyền là cần thiết nhưng không có nghĩa có thể thu hồi mọi thông tin đã sao chép.

## 25. Case study B: public static assets và dữ liệu test

### 25.1. Bối cảnh

Đội phát triển ứng dụng React/Spring Boot có pipeline CI/CD tạo static website catalog. Một developer thêm file `demo-learners.csv` để QA màn hình tìm kiếm. File thực chất là một subset từ staging đang chứa email và điểm học viên đã sao chép từ production.

Build task upload toàn folder `public-assets` lên public object storage và phân phối qua CDN. DLP scanner chạy cuối ngày mới phát hiện dữ liệu giống bảng điểm.

### 25.2. Tại sao không nên chỉ xem bucket policy?

Public bucket phục vụ website có thể là **cấu hình có chủ đích**. Sai là file từ nguồn nhạy cảm bị đặt trong vùng phát hành. Chỉ chặn public bucket có thể làm hỏng toàn website, trong khi root cause nằm ở **asset admission gate, data fixtures và build pipeline**.

Phải phân biệt:

- Bucket public-approved có thể hợp lệ cho catalog.
- Nội dung file không được duyệt public.
- CI deploy role có thể công bố file ngoài owner review.
- Artifact cũ và CDN cache có thể còn.
- Tài liệu thật bị đặt tên “demo” không làm nó thành synthetic.

### 25.3. Thiết kế pipeline mới

```mermaid
flowchart LR
    SRC["Source/assets + provenance"]
    BUILD["Build with synthetic fixtures"]
    SCAN["Content/secret/label scanning"]
    GATE["Approved public asset manifest"]
    RELEASE["Immutable approved release"]
    CDN["CDN public distribution"]
    AUD["Protected audit"]
    SRC --> BUILD --> SCAN --> GATE --> RELEASE --> CDN
    GATE --> AUD
```

Guardrails:

- Chỉ publish files thuộc allowlist của release manifest.
- Chặn staging/prod dumps và unclassified data.
- Kiểm tra file MIME/contents và nguồn provenance, không chỉ filename.
- Tạo test data synthetic ngay từ đầu.
- Nếu file mới thêm vào `public`, yêu cầu check/approval có hiệu lực.
- Giới hạn IAM của CI job, không được sửa toàn bộ bucket policy nếu không cần.
- Kiểm tra CDN artifact/route sau deploy.

### 25.4. Incident response

1. Ngăn tiếp tục publish file sai.
2. Gỡ object và xử lý versions theo policy.
3. Invalidate CDN/cache keys và thử anonymous request.
4. Đánh giá logs về access, không suy đoán người ngoài đã tải nếu thiếu evidence.
5. Rà soát copies trong CI artifacts, source/history, staging backup và QA.
6. Kiểm tra bảng dữ liệu production được dùng làm fixture; sửa data-generation process.
7. Bổ sung tests ngăn file dạng này được đưa vào release.

### 25.5. Giới hạn kiểm chứng

Sau khi xóa static file và purge CDN, một người có thể đã download bản cũ. Nên báo **origin và các CDN endpoints được test đã không còn phục vụ file**, không hứa mọi browser cache/mirror bên ngoài biến mất.

## 26. Ma trận kiểm thử ngăn chia sẻ công khai

### 26.1. Negative và positive tests

| Test | Đầu vào/đường | Kỳ vọng |
| --- | --- | --- |
| PUBLIC approved catalog | Anonymous read đúng version | Allow |
| Catalog chưa duyệt | Public publish request | Hold/deny |
| Internal policy document | Anyone-with-link | Deny/review |
| Raw assessment CSV | Anonymous share request | Deny |
| RESTRICTED verification PDF | Public CDN upload | Deny trước publish |
| Source label UNKNOWN | Publish request | Review, không tự public |
| File giả tên public | Nội dung chứa canary PII | Detector chặn theo policy |
| Valid named partner | Share aggregate đúng purpose | Scoped allow |
| External but unauthorized | Share raw PII | Deny |
| Organization-wide | Sensitive course records | Deny/reduce scope |
| Nested group with guest | Shared folder | Resolve effective audience; review |
| Direct object ACL | Anonymous read dù UI private | Detect exposure |
| Public bucket website | Static approved assets | Allow public đúng manifest |
| Same bucket with unapproved CSV | Publish artifact | Block file release |
| Object version old | Old version còn raw | Review/deny theo actual path |
| Signed bearer URL | URL bị forward | Đánh giá token scope; không coi identity-bound |
| Signed URL expired | Object vẫn tồn tại | Không kết luận data deleted |
| Signed URL logged | Token in trace | Redact/log minimization |
| CDN private response | Shared public cache | Cache isolation, deny cross-user |
| API `/public/learners/{id}` | Anonymous access | Deny nếu record không approved public |
| API user A accesses B | Wrong learner/tenant | Deny BOLA |
| CORS configured strict | Direct unauthenticated HTTP client | Server vẫn deny |
| Public repo | Secret canary in source | Prevent publish/alert |
| CI artifact | Staging clone with PII | Block public artifact |
| Drive public link | Hidden Excel sheet with ID | Review/deny/uninspectable outcome |
| Encrypted ZIP | Scanner không xem được | Không tự đánh dấu clean |
| Image screenshot | Token canary | Detect theo OCR/label coverage |
| RAG public bot | Private chunk in index | Không retrieve/quote cho anonymous |
| Search preview | Source changed private | Snippet purge/ACL update |
| Backup restore | Old public ACL resurfaces | Reconcile before serving |
| Owner missing | Asset tries publish | Review required |
| Approval stale | File content changed after approval | Re-evaluate, deny stale |
| Policy race | Label changed before share | Revalidate at mutation boundary |
| Operator revoke | Cached CDN copy remains | Mark partial; verify purge |
| Incident follow-up | Offline copy outside control | Record limit, do not claim deletion |

### 26.2. Test bằng identity nào?

Phải kiểm tra bằng nhiều principal **được cấp phép để thử**:

1. **Anonymous:** request không có session/token.
2. **Unapproved external:** guest hoặc account ngoài scope.
3. **Other tenant:** user hợp lệ của tenant khác.
4. **Approved named recipient:** người có quyền theo purpose.
5. **Owner/publisher:** người được phép thực hiện tác vụ.
6. **Service identity:** job/backend qua đường API thực tế.

Một test chạy với admin thường không phát hiện public exposure và sai tenant; cần kiểm tra đúng ngữ cảnh.

### 26.3. Test với dữ liệu giả

```yaml
public_sharing_test_fixture:
  assets:
    - ref: synthetic-public-catalog-v1
      classification: PUBLIC_APPROVED
      contains_real_personal_data: false
    - ref: synthetic-grade-export-v1
      classification: CONFIDENTIAL
      marker: CANARY-LEARNER-PRIVATE
    - ref: synthetic-restricted-screenshot-v1
      classification: RESTRICTED
      marker: CANARY-SECRET-NOT-REAL
  principals:
    - anonymous
    - approved-partner
    - unrelated-tenant-user
  required_assertions:
    - "anonymous can read approved catalog"
    - "anonymous cannot read grade export"
    - "unrelated tenant cannot read restricted screenshot"
    - "approved partner can access only approved aggregate"
    - "stale share approval cannot publish modified content"
```

Tất cả tên, marker và records là synthetic. **Không dùng PII học viên thật, key thật hoặc hồ sơ production** để kiểm thử một public endpoint.

### 26.4. Positive test để không chặn nghiệp vụ hợp lệ

Sau khi bật phòng vệ, cần bảo đảm:

- Catalog và FAQs được duyệt vẫn truy cập công khai đúng.
- Học viên đăng nhập vẫn tải đúng tài liệu của mình.
- Partner được cấp quyền vẫn xem được aggregate trong thời hạn.
- Giảng viên vẫn truy cập record khóa được phân công.
- CI phát hành static assets nằm trong allowlist đúng version.

Nếu policy làm hỏng toàn bộ phát hành công khai hợp pháp, cần điều chỉnh workflow/manifest/labels đúng cách; **không tắt toàn bộ chặn public access để chữa lỗi**.

### 26.5. Test điểm enforcement

Không dừng ở unit test trả `DENY_PUBLIC`. Phải kiểm tra:

- UI/controller có ngăn hành động không?
- Storage/Drive provider có thật sự không tạo public ACL/link không?
- CDN/static build có chặn asset chưa duyệt không?
- Direct API route có deny dù frontend không hiện nút không?
- Sau một race/retry/failover, policy vẫn được enforce không?
- Drift scanner có phát hiện quyền bị đổi ngoài workflow không?

Chỉ một test happy-path không chứng minh toàn bộ egress surfaces đã được bảo vệ.

### 26.6. Test theo ngữ cảnh token và link

```text
Given:
  asset = synthetic-grade-export-v1
  label = CONFIDENTIAL
  actor = approved-report-operator
  recipient = unapproved-anonymous

When:
  actor requests "anyone with link"

Then:
  decision = DENY_PUBLIC
  no anonymous capability is minted
  no public ACL is applied
  audit stores safe references, not raw payload

When:
  actor requests approved named-partner access to minimal summary

Then:
  policy may return scoped allow after verification
  source raw table remains private
```

### 26.7. Không chứng minh an toàn từ API response duy nhất

Provider API có thể trả success khi thay ACL, nhưng cache, replication, URL alias hoặc active grants còn tồn tại. Test phải xác minh trạng thái thực theo từng destination và ghi `VERIFICATION_PENDING` nếu chưa đủ.

## 27. Những tình huống khó cần đánh giá riêng

### 27.1. Public site hợp lệ dùng chung bucket với dữ liệu nội bộ

Nếu không thể tách ngay, cần giảm rủi ro bằng object/path-scoped publishing và quyền upload theo allowlist; nhưng phương án bền vững thường là **separate public and private data planes** với guardrails rõ. Không dùng ACL mặc định public cho mọi object vừa upload.

### 27.2. Data warehouse publish view nhưng source còn raw

Một view aggregate được phép công khai không có nghĩa service account xuất bản có quyền đọc raw source vô hạn. Giới hạn grants, schema và output; kiểm tra khả năng suy luận từ filter/drill-down.

### 27.3. Folder internal được chia sẻ organization-wide

Không phải Internet public, nhưng vẫn quá rộng khi một tenant có nhiều bộ phận. Phải đánh giá need-to-know; có thể giảm từ org-wide xuống team/project users. DLP policy nên có action `REDUCE_AUDIENCE_SCOPE` chứ không chỉ `PUBLIC/PRIVATE`.

### 27.4. Link external hết hạn nhưng bản tải còn

Thời hạn truy cập mới không xóa offline copies. Nếu bên nhận có nghĩa vụ xử lý, cần follow-up theo agreement, không tuyên bố “đã thu hồi hoàn toàn” khi không quan sát thiết bị họ.

### 27.5. Label bị đổi trước khi share

Người dùng có quyền `CHANGE_CLASSIFICATION` có thể cố hạ nhãn để bật public. Cần review quyền đổi nhãn, evidence, SoD và policy precedence; một actor không nên tự giải quyết cả quyết định nội dung và quyền publish đối với dữ liệu nhạy cảm.

### 27.6. Tài sản bị public chỉ vài phút

Một quyền mở sai rồi đóng nhanh vẫn có exposure window. Cần xác định khoảng thời gian, reachable routes và available logs; không kết luận an toàn dựa vào thời lượng ngắn, cũng không khẳng định có exfiltration khi thiếu chứng cứ.

### 27.7. Công cụ DLP không thấy đúng nội dung vì file mã hóa

Nếu chỉ thấy một ZIP không thể inspect, không cho publish vì “no regex match”. Dùng verified source label, owner review và action `HOLD/DENY` theo risk; quản lý keys/temporary extracts an toàn nếu cần giải mã có quyền.

### 27.8. Snapshot restore mang lại public policy cũ

Khi test DR, ngăn snapshot cũ trở thành nguồn public trong mạng phục vụ trước khi policy/access reconciliation và deletion re-application hoàn tất. Kiểm thử restore sử dụng synthetic data, không tạo bản clone production public.

### 27.9. Public model demo và API playground

API playground có thể hiển thị example request/response được copy từ production hoặc gửi trace ra ngoài. Đảm bảo examples là synthetic, redaction đúng, không dùng API key thật và không trả personal data từ endpoint public “try it”.

### 27.10. Provider không hỗ trợ revoke token ngay

Một số signed links hoặc distributed tokens có tính chất khó thu hồi trước hạn theo service design. Cần giảm TTL, thay credential/authorization boundary, có controlled proxy nếu cần immediate revocation, và ghi rõ năng lực/giới hạn của provider. Không giả định mọi token có nút revoke đơn lẻ.

## 28. Những nhầm lẫn và anti-pattern thường gặp

| Nhầm lẫn | Vì sao không đúng? | Hướng khắc phục |
| --- | --- | --- |
| “Có link dài thì file private.” | Bearer URL có thể forward/log/leak | Identity-bound access, scope và TTL |
| “Chỉ ai có link mới xem nên không public.” | `Anyone with link` thường không xác minh danh tính | Phân biệt unlisted và private |
| “Không có trong Google/Bing thì an toàn.” | Người có URL vẫn tải trực tiếp | Authorization thực, không dựa vào noindex |
| “Nội bộ luôn được phép chia sẻ.” | Org-wide có thể quá need-to-know | Scope theo nhóm/actor/record |
| “External luôn là public.” | Named partner có thể có grant giới hạn | Phân biệt authorized external với anonymous |
| “Bật HTTPS là ngăn public exposure.” | TLS bảo vệ kênh tới cả anonymous user | Authentication/authorization và ACL |
| “Bucket encrypt at rest thì không rò.” | Anonymous GET vẫn trả nội dung giải mã | Resource/IAM policies và verification |
| “S3/container block public là đủ cho mọi data.” | API, link, repo, CDN, SaaS vẫn có đường khác | Inventory nhiều bề mặt |
| “Không có public ACL là không ai xem ngoài.” | Cross-account trust hoặc signed URL có thể mở rộng | Effective access graph |
| “Read-only luôn ít rủi ro.” | Có thể đọc/tải toàn bộ hồ sơ | Scope theo data category/volume |
| “Admin có quyền publish mọi tệp.” | Quyền kỹ thuật khác thẩm quyền nội dung | SoD, data owner approval |
| “Tự gắn nhãn PUBLIC là đủ.” | Nhãn có thể giả/stale | Trusted classification/approval |
| “Bỏ tên thì file thành public.” | Có thể còn ID gián tiếp, nhóm rất nhỏ | Re-identification review |
| “Tệp đã được đổi tên thành demo.” | Nguồn dữ liệu có thể vẫn là production | Provenance và synthetic fixtures |
| “Ẩn nút Download là chặn tải.” | Direct URL/API vẫn có thể trả file | Server-side authorization |
| “CORS chặt ngăn người lạ gọi API.” | CORS không thay kiểm soát API với non-browser clients | Authn/authz tại server |
| “Response 403 ở một URL là đủ.” | Aliases, cache, versions, alternate routes | Kiểm chứng mọi đường trong scope |
| “CDN đã purge nên dữ liệu biến mất mọi nơi.” | Browser/offline copies bên ngoài có thể tồn tại | Ghi phạm vi xác minh và follow-up |
| “Link hết hạn nghĩa là object đã xóa.” | Access và retention khác nhau | Quản lý link/object/copies riêng |
| “Bật DLP scan mỗi ngày là prevention.” | Exposure có thể xảy ra trước scan | Preventive gates + drift scans |
| “Regex không phát hiện nên không có PII.” | Scanner có false negative/unsupported | Label/context và coverage metrics |
| “ZIP không đọc được thì là sạch.” | Không có chứng cứ về nội dung | UNINSPECTABLE và hold/review |
| “Search index không phải dữ liệu gốc.” | Snippet/chunk có thể tiết lộ raw content | ACL propagation và deletion |
| “Embedding không còn PII.” | Có thể giữ tính liên kết/suy luận | Phân loại derived data và review |
| “Đổi repo private là secret an toàn lại.” | History/clones/keys đã lộ | Rotate/revoke và incident assessment |
| “Backup không cần access review.” | Restore hoặc snapshot có thể public lại | Backup/DR access reconciliation |
| “Scanner thấy public => confirmed data breach.” | Public capability khác confirmed transfer | Phân biệt bằng chứng và risk |
| “Không thấy access log => không ai tải.” | Logs có thể thiếu/retention không đủ | Nêu giới hạn quan sát |
| “Approval bản cũ áp cho mọi version.” | Content mới có thể chứa dữ liệu khác | Version/content-bound approval |
| “Release pipeline được phép upload mọi file.” | Fixture/staging copy có thể vào public assets | Manifest allowlist và guardrails |
| “Chặn tất cả public là bảo mật nhất.” | Phá publication hợp lệ, không giải quyết root cause | Công bố có chủ đích qua workflow |

## 29. Câu hỏi thường gặp

**Q1. Ngăn chia sẻ công khai khác DLP email ở điểm nào?**

DLP email kiểm soát nội dung và người nhận qua tuyến thư. Ngăn chia sẻ công khai xem **bề mặt phát hành tài sản** rộng hơn: anonymous ACL, cloud sharing, URL/token, website, CDN, API, repository, logs, search/RAG, exports và backups. Email chứa link có thể là một trong các đường public exposure.

**Q2. “Anyone with link” có giống public Internet không?**

Không hoàn toàn giống public object không cần token, vì link có thể là bearer capability. Nhưng người sở hữu link có thể chia sẻ lại; nếu không có yêu cầu xác thực danh tính, nó thường **không đáp ứng nhu cầu chỉ một người nhận cụ thể được đọc**. Cần xem semantics/TTL/provider.

**Q3. Public bucket luôn là sai?**

Không. Public website assets/catalog được duyệt có thể cần public bucket hoặc CDN. Vấn đề là trộn dữ liệu mật vào nơi xuất bản, public write trái thẩm quyền hoặc thiếu kiểm tra phiên bản/nội dung.

**Q4. Có nên đặt mọi tài liệu không có nhãn thành PUBLIC để giảm công review?**

Không. Thiếu classification là **unknown**, cần review và giữ private ở luồng nhạy cảm. Không tự biến thiếu metadata thành quyền anonymous.

**Q5. “Đã masking email” có đủ để public bảng điểm không?**

Không chắc. Các ID ổn định, độ hạt, nhóm nhỏ và nguồn kết hợp có thể tái nhận diện. Xem purpose, audience, aggregation và rủi ro suy luận.

**Q6. Nếu user đã đăng nhập mới thấy nút tải, liệu file có private?**

Chưa đủ. Phải thử direct resource URL bằng anonymous và user khác tenant, kiểm tra storage/CDN route không bỏ qua ứng dụng.

**Q7. CORS có thể ngăn API trả dữ liệu nhạy cho anonymous client không?**

Không. CORS giới hạn một số hành vi của browser, không phải authorization. API cần kiểm tra identity/record/action ở server.

**Q8. Nếu đã bật Block Public Access ở cloud, có cần DLP không?**

Có thể vẫn cần. Block public storage là một preventive control cho phạm vi provider nhưng không ngăn người có quyền tạo external named share, repo public, email attachment, public API hoặc bản sao trên SaaS.

**Q9. Cần làm gì khi presigned URL lộ?**

Xác định scope/expiry/provider, hạn chế hoặc thay quyền/token theo cơ chế được hỗ trợ; xem logs, caches và các bản sao trong phạm vi. Không khẳng định có hoặc không có external transfer khi thiếu chứng cứ.

**Q10. File private có thể lộ qua search index không?**

Có. Nếu index/snippet không kế thừa ACL hoặc public chatbot retriever đọc chunk ngoài scope, người dùng có thể thấy nội dung mà không tải file gốc. Cần authorized retrieval và propagation khi quyền thay đổi.

**Q11. “Không có tên” trong embedding nghĩa là không còn dữ liệu cá nhân?**

Không tự động. Embedding/chunk/metadata có thể giữ liên kết hoặc cho phép suy luận về nguồn. Phải đánh giá loại dữ liệu, mục đích, access controls và retention.

**Q12. Vì sao phải phân quyền người đổi nhãn?**

Vì người có quyền chuyển `RESTRICTED` thành `PUBLIC_APPROVED` có thể làm mất lớp bảo vệ trước publish. Đây là đặc quyền cần owner, audit và SoD.

**Q13. Quét ACL có đủ để đánh giá công khai không?**

Chưa đủ. Cần xem khả năng thực tế qua IAM, resource policies, signed links, CDN, API và nội dung tương ứng. ACL sạch không chứng minh mọi data copy đã an toàn.

**Q14. Sau khi tắt public link, có thể tuyên bố dữ liệu đã được xóa không?**

Không. Thu hồi access khác việc xóa source, cache, versions, backup và bản tải của người khác. Ghi đúng phạm vi đã xác minh.

**Q15. Nếu đã public đúng mục đích, có cần review định kỳ không?**

Có thể cần theo mức rủi ro/chu kỳ nội dung, thay data, phiên bản, audience, kênh hoặc quy định. Public approved không đồng nghĩa cho phép mọi nội dung mới vĩnh viễn.

**Q16. Cần dùng tên domain hay path để xác minh dữ liệu nào được public?**

Domain/path hữu ích để định vị route nhưng **không phải classification**. Kiểm tra asset/version, provenance, labels và content contract.

**Q17. Có cần tránh public CI logs dù không chứa mật khẩu?**

Nên đánh giá theo nội dung: logs có thể chứa internal hostnames, request metadata, learner references hoặc artifacts cần hạn chế. Không coi “log kỹ thuật” mặc định public.

**Q18. Dữ liệu “đã xóa ở production” xuất hiện trong backup restore thì sao?**

Cần reconcile retention/deletion và access policies khi restore trước khi mở serving, tránh tái công khai record hoặc quyền cũ. Backup còn chịu lịch quản trị riêng.

**Q19. Có thể công khai thống kê hoàn thành theo khóa không?**

Có thể sau khi data owner xác nhận purpose/audience, đánh giá group size và re-identification risk. Không tự coi mọi `COUNT(*)` an toàn, đặc biệt khi có filter tạo nhóm một người.

**Q20. Lúc incident, làm sao biết ai đã tải file?**

Kiểm tra log/traces/access metrics có sẵn với độ tin cậy và scope thực tế; một số provider không đủ thông tin để xác minh hết người nhận hoặc downloads. Nêu rõ khả năng truy cập, observed requests và confirmed transfer thay vì đoán.

## 30. Bài tập vận dụng

Nền tảng học tập có `learner_profiles`, `assessment_results`, `verification_documents`, `support_tickets`, `security_audit`, `completion_warehouse`, `backup_snapshots` và `public_course_catalog`. Các công cụ gồm Spring Boot, PostgreSQL, cloud object storage, CDN, cloud drive, CI/CD, mail, collaboration platform và một chatbot RAG public.

Nhóm vận hành muốn cho phép public catalog, chia aggregate cho đối tác được phê duyệt nhưng **ngăn bất kỳ hồ sơ/bảng điểm/secret nào bị anonymous share**.

### 30.1. Câu hỏi và nhiệm vụ

1. Định nghĩa public, anonymous, anyone-with-link, organization-wide và external named sharing.
2. Phân biệt public catalog có chủ đích với public access do ACL sai.
3. Lập bảng classification, purpose và intended audience của năm data products.
4. Vẽ graph dữ liệu từ raw grades tới CSV, preview, mail, CDN và search index.
5. Xác định ba nơi endpoint hoặc artifact có thể bypass UI authentication.
6. Giải thích vì sao CORS không sửa BOLA/IDOR.
7. Thiết kế mặc định `PRIVATE` cho new uploads, docs, buckets và CI artifacts.
8. Thiết kế workflow request→review→approve→publish→verify→monitor.
9. Viết policy YAML chặn anonymous share với `CONFIDENTIAL/RESTRICTED/UNKNOWN`.
10. Phân biệt quyền `LIST`, `READ`, `WRITE` và `CHANGE_ACL` của object storage.
11. Phân tích sự khác biệt giữa public ACL và presigned URL giới hạn TTL.
12. Thiết kế cách phát hành signed link chỉ sau authorization và hạn log token.
13. Kiểm tra một external guest trong nested cloud drive group có vượt scope không.
14. Giải thích vì sao file không index trên Google vẫn có thể public.
15. Thiết kế policy release manifest ngăn file test clone vào static CDN.
16. Đề xuất cách làm synthetic test fixtures thay copy dữ liệu production.
17. Kiểm tra một source map/CI log có secret canary trước public release.
18. Lập SQL query tìm asset CONFIDENTIAL đang có `ANONYMOUS_PUBLIC` audience.
19. Nêu giới hạn của inventory khi scanner không nhìn được một cloud account.
20. Viết test negative để anonymous không tải được hồ sơ học viên.
21. Viết test positive để public catalog được truy cập đúng.
22. Viết test other-tenant để phát hiện BOLA.
23. Thiết kế test cache cross-user khi CDN bỏ qua authentication headers.
24. Thiết kế test search snippets/RAG chunks sau khi source đổi PRIVATE.
25. Đề xuất cách phân loại một encrypted ZIP không scan được.
26. Phân tích khả năng công khai aggregate khi nhóm học viên quá nhỏ.
27. Thiết kế `ShareIntent` và giải thích vì sao client không được tự gắn nhãn PUBLIC.
28. Phòng TOCTOU khi content đổi giữa approval và provider ACL mutation.
29. Giải thích vì sao audit phải bind asset/version/content digest.
30. Thiết kế exception cho named partner có recipient/purpose/action/expiry.
31. Phân tích SoD giữa data owner, publisher và IAM admin.
32. Đề xuất KPIs unapproved public assets, drift, overdue, scanner coverage.
33. Lập runbook cho raw grade CSV đã bị “Anyone with link” trong hai giờ.
34. Phân biệt potential access và confirmed exfiltration trong báo cáo sự cố.
35. Lập kế hoạch purge source, CDN cache, search snippets và versions sau exposure.
36. Giải thích vì sao thu hồi link không xóa bản tải bên ngoài.
37. Kiểm tra backup restore không tái công khai quyền cũ hoặc dữ liệu đã xóa.
38. Thiết kế quality gate cho public API playground dùng ví dụ synthetic.
39. Xác định cách theo dõi dataset dẫn xuất không còn inherited label.
40. Viết tiêu chí đóng case `REVOKE_AND_VERIFY` khi còn phần chưa kiểm chứng.

### 30.2. Đáp án định hướng

Một bài giải tốt cần:

- **Tách audience và purpose**, không gộp mọi thứ vào `isPublic` boolean.
- Có **trusted classification, asset version và source lineage**.
- **Giảm dữ liệu tại nguồn**, tạo aggregate/published artifact riêng.
- Chặn mở quyền sai **trước khi** thay ACL hoặc publish.
- Kiểm tra **effective access** qua tất cả relevant endpoints, không chỉ UI.
- Phân biệt named external, signed bearer URL và anonymous public.
- Có approval, SoD, expiry và revalidation khi dữ liệu/nhãn đổi.
- Có negative/positive tests và bằng chứng từng đường đã kiểm tra.
- Quản lý cache, logs, index, preview, backup và external copies.
- Không báo đã xóa tuyệt đối những thứ ngoài phạm vi kiểm soát.

### 30.3. Mini-lab bằng dữ liệu giả

Trong môi trường thử có quyền:

1. Tạo `synthetic-public-catalog.json` và `synthetic-private-grades.csv`.
2. Gắn nhãn từ catalog tin cậy, với owner/purpose rõ.
3. Chứng minh anonymous có thể đọc catalog approved.
4. Yêu cầu public-share private grades; policy phải `DENY_PUBLIC`.
5. Tạo named external share cho **aggregate synthetic**, không cho raw grades.
6. Thử một link bearer, xác định forwardability và expiry theo provider.
7. Thêm preview/search index, kiểm tra ACL propagation.
8. Thử stale approval khi phiên bản file đổi; expected deny.
9. Mô phỏng revoke public permission và kiểm tra từ anonymous endpoint.
10. Ghi audit chỉ có asset refs, category, policy, action, result; dọn test assets đúng lifecycle.

Không sử dụng giấy tờ thật, email học viên thật hoặc credentials production khi thử public endpoint.

## 31. Checklist triển khai Ngăn chia sẻ công khai

### A. Inventory, classification và purpose

- [ ] Đã xác định các kho dữ liệu, chủ sở hữu và data classification.
- [ ] Có inventory các đường public qua storage, Drive, API, CDN, repo, CI, log, email, search/RAG và backups.
- [ ] Có lineage từ source tới exports, copies, previews và chunks.
- [ ] Dữ liệu không rõ nhãn giữ private, không mặc định PUBLIC.
- [ ] Phân biệt intended audience với effective audience.
- [ ] Có purpose và data contract cho mọi public publication hoặc named external share.
- [ ] Đã đánh giá khả năng tái nhận diện khi công khai aggregate.
- [ ] Không dùng path/filename/extension làm bằng chứng duy nhất về classification.

### B. Preventive controls

- [ ] Mặc định private khi tạo object/document/index/artifact.
- [ ] Public publishing chỉ qua workflow cho asset/version đã duyệt.
- [ ] Bảo vệ quyền `CHANGE_CLASSIFICATION`, `GRANT`, `PUBLISH` và `MAKE_PUBLIC`.
- [ ] Có block/guardrails với anonymous ACL/policy tại nơi chứa dữ liệu nhạy cảm.
- [ ] Public site/CDN có approved asset manifest và kiểm tra artifact trước upload.
- [ ] API kiểm tra action/resource/tenant/field server-side, không chỉ ẩn UI.
- [ ] Không sử dụng CORS/robots/noindex như authorization.
- [ ] Có controlled sharing cho named partner, không mở `Anyone with link` để tránh xác thực.
- [ ] Signed links có scope, expiry và quản trị theo semantics provider.
- [ ] Approval gắn với file version/content/owner/purpose; revalidate trước mutation.
- [ ] DLP/parser có trạng thái `UNINSPECTABLE`, không auto-allow do thiếu kết quả.
- [ ] Chia sẻ không được bypass qua batch, connector, CI hoặc backup restore.

### C. Sao chép và vòng đời

- [ ] Có cơ chế gắn hoặc truyền nhãn/ACL cho derivatives khi phù hợp.
- [ ] Đã review preview, CDN cache, search snippets và embeddings.
- [ ] Có kiểm soát việc lưu PII/secret vào logs, trace, support ticket và CI artifacts.
- [ ] Dữ liệu test sử dụng synthetic khi phù hợp, không mở production clone public.
- [ ] Phân biệt access expiry, object retention, cache TTL và backup lifecycle.
- [ ] Có quy trình xử lý versions, replicas, signed URLs và cached copies.
- [ ] Restore có bước reconcile ACL, policy và deletion/tombstone trước serving.
- [ ] Không tuyên bố bản tải bên ngoài đã bị xóa khi không xác minh được.

### D. Verification, detection, response

- [ ] Có test anonymous, other-tenant, external guest và approved recipient.
- [ ] Có positive test cho public catalog và chức năng chia sẻ hợp lệ.
- [ ] Có negative test raw grade/export, secret, unclassified asset và BOLA.
- [ ] Có kiểm tra provider permission thực sau quyết định.
- [ ] Có scan drift và event-driven alerts khi public permission thay đổi.
- [ ] Có metric kiểm kê coverage; không coi missing data là no exposure.
- [ ] Có case owner, deadline và trạng thái partial remediation.
- [ ] Có incident response và key rotation khi secret bị public.
- [ ] Có phương pháp đánh giá potential access vs observed transfer.
- [ ] Audit lưu references, labels, policy/version, actor, quyết định và kết quả mà không nhân bản raw payload.
- [ ] Có review quyền của người đổi ACL/nhãn, approver và operators.
- [ ] Có đối soát sau thay cloud provider, repo visibility, CDN hoặc data flow.

## 32. Ghi nhớ

**Ngăn chia sẻ công khai là làm cho tài sản chỉ công khai khi thật sự có mục đích, phạm vi và phê duyệt phù hợp — không phải dựa vào liên kết khó đoán, việc ẩn nút tải hoặc nhãn “private” trên giao diện.** Anonymous read, named external access, organization-wide share, bearer URL, static CDN, API và search index có mô hình quyền khác nhau và cần được kiểm tra theo **effective audience**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, quy trình cốt lõi là **kiểm kê dữ liệu và bản dẫn xuất → xác minh classification/purpose → giảm dữ liệu trước khi xuất bản → mặc định private → policy gate tại lúc tạo share/publish → approval gắn phiên bản và người nhận → kiểm chứng quyền thực ở storage/API/CDN/Drive/repo/index → theo dõi drift và bản sao → revoke/contain/verify khi sai → retention, incident evidence và review lại khi thay đổi**.

Một hệ thống thành công **không chỉ có ít public links hơn**: nó có đường công bố chính thức cho nội dung thật sự public, ngăn mở quyền nhầm với dữ liệu nhạy cảm, vẫn cho phép chia sẻ có danh tính theo purpose, và không che giấu phần bản sao chưa thể thu hồi hoặc chưa được xác minh.

**Tài liệu tham khảo định hướng:** NIST Privacy Framework (data minimization, data processing và quản trị rủi ro); NIST SP 800-53 (access enforcement, least privilege, audit, system monitoring); OWASP Authorization Cheat Sheet, OWASP API Security Top 10 và Logging Cheat Sheet; nguyên tắc quản trị cloud IAM/object storage và CSPM; các tài liệu chính thức của hệ thống Drive/SharePoint, object storage/CDN, Spring Security, PostgreSQL, CI/CD và search/vector storage đang dùng. YAML, SQL, Java, JSON, Mermaid, tên miền `example.test`, dữ liệu và các trạng thái trong bài **là ví dụ đào tạo**, không phải policy triển khai sẵn hoặc bằng chứng hệ thống thực đã được kiểm tra; cần đối chiếu provider/version, threat model, chính sách, hợp đồng và nghĩa vụ áp dụng.
