# Public exposure review

## 1. Tình huống mở đầu: đã chọn “Public” có nghĩa là an toàn để công khai?

Một nền tảng đào tạo trực tuyến chuẩn bị mở đăng ký khóa học. Nhóm nội dung cần công khai **tên khóa, mô tả, lịch khai giảng và học phí** để người học tra cứu. Một nhân viên xuất tệp `courses_2026.xlsx` từ hệ thống quản trị rồi tải lên thư mục chia sẻ có đường dẫn công khai.

Trong tệp có thêm những sheet bị ẩn: danh sách học viên đã đăng ký, email liên hệ, ghi chú hỗ trợ và dự kiến giảm giá riêng cho từng đối tác. Bản xem trước website chỉ hiển thị bốn cột công khai, nhưng người biết đường dẫn có thể tải toàn bộ tệp. Sau đó công cụ tìm kiếm và dịch vụ preview tạo thêm bản sao hoặc trích đoạn.

Vấn đề không nằm ở việc công bố lịch khóa học — đó là một mục đích hợp lệ. Vấn đề là **đơn vị đã công khai một tài sản rộng hơn dữ liệu cần thiết** và chưa kiểm tra các đường tiếp cận thực tế.

**Public exposure review** là quá trình đánh giá trước, trong và sau khi một tài sản hoặc thông tin có thể được tiếp cận rộng rãi, nhằm trả lời:

1. **Có mục đích cụ thể để công khai không?**
2. **Đúng đối tượng dữ liệu và đúng phiên bản nào được phép công khai?**
3. **Ai có thể tiếp cận trong thực tế?** Người không đăng nhập, bất kỳ ai có URL, người đã xác thực, công cụ tìm kiếm, crawler hoặc bên nhận thứ ba?
4. **Tài sản có thông tin nhạy cảm trực tiếp, ẩn, dẫn xuất hoặc có thể suy luận không?**
5. **Có thể công bố một bản đã rút gọn thay vì nguồn gốc không?**
6. **Có đủ quyết định phê duyệt, điểm thực thi kỹ thuật, thời hạn, kiểm thử và khả năng xử lý khi cần thu hồi không?**

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài **Public exposure review** thuộc chương **Minimization chia sẻ**. Nó liên kết chính sách **kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ, hạn chế thu thập, masking/redaction, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử** trong toàn vòng đời.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **publicly accessible**, **publicly intended**, **anonymous access**, **link-based access**, **authenticated internet access**, **indexed/discoverable** và **public data đã được phê duyệt**.
2. Lập danh mục các **bề mặt public exposure** từ website, API, object storage, CDN, bucket, repo, dashboard, file export, tìm kiếm và các bản sao.
3. Thiết kế quy trình review dựa trên **purpose, owner, classification label, category, phiên bản, người nhận, thời hạn và mức tối thiểu dữ liệu**.
4. Tạo **public derivative** đã projection, aggregate/redact và kiểm chứng metadata, không cần mở quyền cho dữ liệu nguồn.
5. Kiểm tra cách hoạt động thực tế của link chia sẻ, signed URL, API, search index, preview, cache và quyền ẩn danh.
6. Lập bằng chứng review, cơ chế owner approval, kiểm tra sau triển khai, theo dõi drift và xử lý thu hồi.
7. Ứng phó sự cố dữ liệu bị public nhầm mà không đánh đồng “có thể truy cập” với “đã bị tải”.
8. Xây bộ test và checklist bảo đảm quy trình chia sẻ phục vụ công việc nhưng giới hạn tối đa phạm vi công khai.

## 2. Public exposure và public sharing: cần định nghĩa đúng

### 2.1. “Public” gồm nhiều trạng thái khác nhau

| Trạng thái | Diễn giải | Có thể xem là dữ liệu được phê duyệt công khai? |
| --- | --- | --- |
| **Publicly intended** | Tổ chức có chủ đích, chủ sở hữu và điều kiện phát hành đã được phê duyệt | Chỉ với nội dung, phiên bản và phạm vi cụ thể được duyệt |
| **Anonymous access** | Không cần danh tính/đăng nhập vẫn truy cập được | Không; đây chỉ là trạng thái kỹ thuật |
| **Anyone with link** | Ai có URL/token chia sẻ có thể dùng theo điều kiện link | Không tự động; URL có thể bị chuyển tiếp |
| **Authenticated over internet** | Endpoint có thể truy cập từ internet nhưng yêu cầu tài khoản | Không đồng nghĩa công khai dữ liệu |
| **Internet reachable, access denied** | Địa chỉ/port nhìn thấy được nhưng quyền từ chối | Có bề mặt tiếp xúc mạng, chưa chứng minh nội dung public |
| **Indexed/discoverable** | Công cụ tìm kiếm hoặc hệ thống danh mục tìm thấy trang/tệp | Không chứng minh nội dung đã được cho phép công bố |
| **Accidentally exposed** | Quyền hoặc cấu hình khiến dữ liệu lộ ngoài audience dự kiến | Phải đánh giá và xử lý như tình huống có nguy cơ |
| **Approved public artifact** | Bản xuất đã được kiểm tra, xác minh và phát hành qua kênh được duyệt | Có thể công khai theo phạm vi/phiên bản/hạn áp dụng |

Không suy luận “tệp có trong Google/Bing” nghĩa là được phê duyệt. Cũng không suy luận “API yêu cầu login” nghĩa là mọi user đã đăng nhập đều được xem mọi hồ sơ.

### 2.2. Công khai, chia sẻ cho đối tác và quyền xem trong ứng dụng khác nhau

Một nhà kiểm định có thể cần xem bằng chứng học tập nhưng không cần đường truy cập công khai. Có thể cấp quyền riêng theo người nhận, mục đích, hạn và điều kiện xử lý. **Chia sẻ hạn chế không nên bị thay bằng public link chỉ để tiện thao tác.**

Ngược lại, một giáo trình đã được cho phép phát hành cho mọi người có thể là nội dung nên công khai. Review không phải cơ chế “cấm chia sẻ tất cả”, mà bảo đảm **đúng nội dung được phát hành, không kéo theo nội dung dư hoặc bản sao nhạy cảm**.

### 2.3. Bốn chiều của exposure

Một review nên đánh giá ít nhất:

- **Audience:** ai thực tế có thể xem/tải, có ràng buộc danh tính không?
- **Content:** những trường, hàng, tài liệu, metadata, dữ liệu dẫn xuất nào được tiếp cận?
- **Action:** người nhận chỉ đọc, tải, tìm kiếm, chia sẻ lại, sửa hay gọi API hàng loạt?
- **Time and persistence:** quyền/URL còn hiệu lực bao lâu, bản sao/cache/index tồn tại thế nào?

Thêm **scale** (số bản ghi, tốc độ gọi), **discoverability** (có bị index/tìm kiếm không) và **context** (mục đích, hợp đồng, khu vực, version) nếu có tác động.

### 2.4. “Khó đoán URL” không phải authorization

Một URL dài không đoán được có thể hoạt động như một **bearer capability**: ai sở hữu nó có thể truy cập trong thời hạn. Nó vẫn có thể bị chuyển tiếp, lưu vào log, lịch sử trình duyệt, hệ thống chat hoặc công cụ quan sát. Không coi URL không xuất hiện trong menu là bằng chứng tài sản được bảo vệ theo danh tính.

Tương tự, `robots.txt` hoặc `noindex` có thể ảnh hưởng tới hành vi của một số crawler, nhưng **không phải biện pháp kiểm soát quyền truy cập**, không thay authentication, authorization hoặc cấu hình storage.

## 3. Công khai càng ít càng tốt nhưng vẫn đạt mục đích

### 3.1. Từ câu hỏi nghiệp vụ tới data contract

Một đề nghị “Cho public dữ liệu khóa học” quá rộng. Hãy viết:

> “Đưa lên trang tuyển sinh tên khóa, mô tả đã duyệt, lịch khai giảng, học phí niêm yết và liên kết đăng ký của các khóa đang mở; không xuất dữ liệu người học, giá riêng từng đối tác, ghi chú nội bộ hoặc bản dự thảo.”

Từ đó suy ra:

| Quyết định | Ví dụ |
| --- | --- |
| **Mục đích** | Người học tra cứu và đăng ký khóa |
| **Public audience** | Người truy cập website, không yêu cầu login |
| **Đơn vị dữ liệu** | Một khóa học đang mở đăng ký |
| **Cột cần** | `course_slug`, `public_title`, `public_description`, `schedule`, `listed_fee` |
| **Không cần** | Email người học, hợp đồng đối tác, ghi chú hỗ trợ, ngân sách nội bộ |
| **Quyền trên nội dung** | Được xem; chỉ nhóm có thẩm quyền được sửa |
| **Nguồn phê duyệt** | Bản nội dung đã được owner cho phép công bố |
| **Điểm kết thúc** | Đóng tuyển sinh hoặc bản mới thay thế |
| **Kiểm soát sau công bố** | URL, CDN, index, version, monitoring và quy trình cập nhật |

Khi purpose đã rõ, câu hỏi “có nên cho public bảng gốc không?” thường có thể trả lời bằng phương án **tạo bản public riêng**.

### 3.2. Thứ tự lựa chọn mức chia sẻ

Đối với mỗi nhu cầu, xem xét:

1. **Không chia sẻ** nếu không có mục đích được phép.
2. **Trả kết quả tổng hợp** hoặc trạng thái thay vì hồ sơ cá nhân nếu đủ.
3. **Tạo bản đã rút gọn** (projection, redaction) nếu chỉ một phần nội dung cần công khai.
4. **Chia sẻ theo danh tính** cho đối tác/nhân sự cụ thể thay vì public.
5. **Công bố bản public đã phê duyệt** nếu thật sự cần audience rộng.

Thứ tự này là phương pháp xét phương án ít lộ hơn, **không quy định mọi thông tin phải đi qua bước 1–4**. Tài liệu được thiết kế để phổ biến công khai có thể đi thẳng tới phương án 5 sau khi review đúng quy trình.

### 3.3. Public derivative: bản dẫn xuất riêng cho mục đích công bố

```mermaid
flowchart LR
    SOURCE[("Hệ thống nguồn: nội dung nội bộ, hồ sơ và metadata")]
    SCOPE["Approved public purpose + row scope"]
    SELECT["Column/document selection"]
    TRANS["Redact / aggregate / sanitize metadata"]
    VALIDATE["Review nội dung, phiên bản, dữ liệu suy luận"]
    PUBLIC[("Public artifact / public API")]
    INTERNAL[("Nguồn vẫn được bảo vệ")]
    SOURCE --> SCOPE --> SELECT --> TRANS --> VALIDATE --> PUBLIC
    SOURCE --> INTERNAL
```

Public derivative là **tài sản mới**: có version, owner, purpose, classification, thời điểm công bố, kênh, retention và lineage. Việc duyệt bản dẫn xuất không làm nhãn nguồn trở thành `PUBLIC`.

### 3.4. “Đã masking” chưa chắc “có thể public”

| Thao tác | Có thể giảm rủi ro gì? | Cần xác minh gì? |
| --- | --- | --- |
| Bỏ cột email | Không phát email thô | Còn ID hoặc cột nào có thể liên kết cá nhân không? |
| Thay mã học viên bằng chuỗi hash | Che định danh trực tiếp | Hash có thể bị dò/ghép, vẫn có thể là pseudonymous |
| Làm tròn điểm trung bình | Giảm độ chính xác xuất bản | Nhóm quá nhỏ hoặc query chồng lấp vẫn tiết lộ? |
| Tổng hợp số hoàn thành theo khóa | Không xuất từng hàng | Khóa có một người, suy luận từ các kỳ khác? |
| Che số giấy tờ trong PDF | Hạn chế nội dung nhìn thấy | Text layer, attachment, metadata đã bị loại thật chưa? |
| Xóa sheet riêng tư trước khi đăng XLSX | Giảm nội dung file | Hidden names, comments, formulas, pivot cache, external links? |
| Chuyển ảnh sang bản không có EXIF | Giảm metadata | Nội dung ảnh/ảnh nền có thông tin nhạy cảm không? |

**Không có biện pháp duy nhất biến mọi dữ liệu thành công khai.** Cần kiểm tra file cuối và nguy cơ kết hợp với thông tin bên ngoài.

## 4. Public exposure surface inventory: dữ liệu có thể lộ ở đâu?

### 4.1. Những đường lộ thường gặp

| Bề mặt | Ví dụ | Review cần kiểm tra |
| --- | --- | --- |
| **Website/CMS** | Trang khóa học, file đính kèm, draft preview | Phiên bản, widget, metadata, quyền preview, publish state |
| **REST/GraphQL API** | Endpoint công khai, GraphQL resolver | Record/field authorization, rate/volume, nested fields, enumeration |
| **Object storage** | Bucket/container, object URL, ACL | Public read, bucket/object policy, inherited permissions, versions |
| **CDN/edge cache** | Cache tệp hoặc API response | Cache key, TTL, invalidation, route origin, private content caching |
| **Share links/signed URLs** | Link tải bài giảng hoặc báo cáo | Ai giữ link, expiry, hành động, revocation và lịch sử phát link |
| **BI/dashboard** | Báo cáo chia sẻ qua URL hoặc iframe | Underlying data export, drill-down, filter/facet, nhóm nhỏ |
| **Search index** | Trang/tệp bị index, snippet, autocomplete | Có lập chỉ mục nhầm private content, noindex và quyền search không? |
| **Public repository** | Tài liệu, ví dụ, CI artifacts, source map | PII/secret trong file, commit history, issue, release artifacts |
| **Static file hosting** | Thư mục `/uploads`, `/exports`, backup archive | Directory listing, file cũ, file tạm, route bypass |
| **Preview/thumbnail** | PDF thumbnail, video transcript, ảnh thu nhỏ | Nội dung bị trích ra không cùng quyền nguồn |
| **Documentation/wiki** | Hướng dẫn công khai, mẫu API, ảnh chụp | Dữ liệu thật trong screenshot, endpoint, sample payload |
| **Logs/observability** | Log hoặc dashboard public nhầm | Token, URL ký, truy vấn chứa PII, quyền export |
| **Development/test** | Website staging, demo data, test bucket | Có copy production? Auth bị tắt? Cấu hình drift? |
| **Third-party distribution** | Embed, đối tác, mạng xã hội, hệ thống lưu trữ | Bản sao, cache, quyền tiếp tục dùng và khả năng takedown |

Một số đường là public **ở lớp network** nhưng không public **ở lớp dữ liệu**; một số khác là internal URL nhưng dễ bị phát link qua công cụ làm việc. Inventory cần mô tả cả **quyền thực tế** và **đường dữ liệu**, không chỉ nhãn “external/internal”.

### 4.2. Data flow đa bản sao

```mermaid
flowchart TD
    SRC[("Database / file gốc: nhiều dữ liệu")]
    JOB["Public derivative job"]
    ART[("File/JSON output đã review")]
    WEB["Website / API"]
    OBJ[("Object storage")]
    CDN["CDN / edge"]
    SEARCH["Search engine / snippets"]
    THIRD["Bên thứ ba / người tải"]
    BACK[("Backup / version / archive")]
    SRC --> JOB --> ART
    ART --> WEB
    ART --> OBJ --> CDN
    WEB --> SEARCH
    WEB --> THIRD
    CDN --> THIRD
    ART --> BACK
    OBJ --> BACK
```

Sau khi phát hành, dữ liệu có thể trở thành nhiều **bản sao không đồng bộ**. Xóa bản gốc trên website **không chứng minh** đã thu hồi cache, kết quả tìm kiếm, archive, bản tải xuống hoặc bản đã chia sẻ lại.

### 4.3. Inventory tối thiểu theo exposure

```yaml
public_exposure_inventory:
  asset_id: public-course-catalog
  owner: learning-content-owner
  source_ref: course-management-system
  public_artifact_ref: public-course-catalog-v5
  authorized_purpose: learner_course_discovery
  classification: PUBLIC
  classification_state: REVIEWED
  source_label: CONFIDENTIAL
  approved_version: v5
  exposure_type: anonymous_read
  entrypoints:
    - public_course_api
    - course_catalog_web
    - content_delivery_cdn
  public_fields:
    - course_slug
    - public_title
    - public_description
    - schedule
    - listed_fee
  prohibited_fields:
    - learner_email
    - partner_private_terms
    - internal_notes
    - verification_documents
  share_action: read_only
  retention_policy_ref: public-catalog-publication-lifecycle
  next_review_trigger: source_or_permission_change
```

Đây là metadata **mang tính minh họa**, không phải file cấu hình IAM hay chính sách hiện hành. Nhãn nguồn không nhất thiết luôn là `CONFIDENTIAL`; ví dụ muốn nhấn mạnh rằng bản công khai được tách khỏi hệ thống nguồn có nhiều trường cần bảo vệ.

## 5. Gắn nhãn: PUBLIC là kết luận được xác minh, không phải giả định

### 5.1. Taxonomy minh họa

| Mức phân loại | Đặc điểm | Điều kiện cân nhắc public |
| --- | --- | --- |
| `PUBLIC` | Nội dung đã được phép phát hành rộng | Chỉ đúng phiên bản và hành động được duyệt |
| `INTERNAL` | Nội dung cho hoạt động nội bộ | Không public nếu chưa có quy trình thay đổi/phát hành |
| `CONFIDENTIAL` | Có dữ liệu cá nhân hoặc nghiệp vụ cần hạn chế | Không công bố nguyên trạng; đánh giá public derivative riêng |
| `RESTRICTED` | Có nội dung rủi ro cao, bí mật hoặc chứng từ nhạy cảm | Không dùng đường public thông thường; dùng quy trình chuyên trách nếu có nghĩa vụ công bố đặc biệt |
| `UNKNOWN/UNVERIFIED` | Chưa biết đủ nội dung, nguồn hoặc tình trạng scan | Mặc định không tự phát hành đến khi xác minh |

Các nhãn, ví dụ và biện pháp phụ thuộc taxonomy của tổ chức. Có một số thông tin cá nhân được phép công bố theo căn cứ/điều kiện riêng; **không dùng bảng đơn giản này thay kết luận pháp lý hoặc nghiệp vụ**.

### 5.2. Phân biệt nhãn cấp nguồn và nhãn bản phát hành

Một giáo trình `INTERNAL/DRAFT` có thể tạo ra bản PDF đã duyệt `PUBLIC`. Một bản `PUBLIC` ở lần xuất bản trước **không làm mọi bản sửa sau đó cũng public**; comment mới, hình ảnh nhúng hoặc metadata có thể làm thay đổi mức rủi ro.

Quy trình đề xuất:

1. Đánh dấu version nguồn.
2. Tạo file dẫn xuất với những phần đã được phép.
3. Quét và review **file cuối**.
4. Owner xác nhận purpose, version và kênh.
5. Gắn nhãn/trạng thái phát hành cho **artifact cụ thể**.
6. Chặn thay nội dung bên dưới một approval không còn tương ứng.

### 5.3. “Chưa phát hiện PII” không phải chứng nhận an toàn

Tool có thể:

- Không đọc được tệp nén có mật khẩu.
- Bỏ sót chữ trong ảnh/OCR.
- Không xét speaker notes, layer hoặc object nhúng.
- Không phát hiện nội dung cá nhân trong đoạn văn tự do.
- Không biết nghĩa vụ hợp đồng hoặc tính bí mật thương mại.

Khi scan thiếu hoặc mâu thuẫn, đánh dấu `NEEDS_REVIEW`, hạn chế quyền và yêu cầu người có trách nhiệm xác minh. **Không dùng điểm confidence cao của detector để tự mở public access.**

### 5.4. Quyền phát hành tách khỏi quyền xem

Người được xem `INTERNAL` hay `CONFIDENTIAL` trong hệ thống **không tự có quyền public**. Cần phân biệt:

- `READ`: xem nội dung theo nhiệm vụ.
- `DOWNLOAD`: tạo bản sao cục bộ.
- `EXPORT`: trích/xử lý tập dữ liệu.
- `SHARE_EXTERNAL`: chuyển cho người nhận ngoài vùng tin cậy.
- `PUBLISH_PUBLIC`: làm nội dung sẵn có cho audience rộng.
- `EDIT_PUBLIC_ARTIFACT`: thay nội dung công khai.
- `REVOKE_PUBLICATION`: thu hồi phát hành trong phạm vi kiểm soát.

Người có quyền `PUBLISH_PUBLIC` không nhất thiết được phép xuất toàn bộ database nguồn. Mô hình hành động có thể phân quyền riêng cho tạo bản dẫn xuất và phê duyệt bản đó.

## 6. Ma trận quyết định exposure review

### 6.1. Các chiều của một quyết định

| Chiều | Ví dụ câu hỏi review |
| --- | --- |
| **Purpose** | Người xem công khai cần nhận thông tin này để làm gì? |
| **Source/content** | File/bảng/document nào và những trường nào được xuất? |
| **Data category** | PII, kết quả học tập, secret, hợp đồng, giấy tờ, dữ liệu bên thứ ba? |
| **Actual audience** | Không đăng nhập, anyone-with-link, nhân sự nội bộ, đối tác cụ thể? |
| **Action** | Xem, tải, tìm kiếm, sửa, in, API bulk? |
| **Version** | Đã duyệt đúng object/file/commit/version/hash chưa? |
| **Discovery** | Có thể bị index, preview, trích đoạn hoặc share lại không? |
| **Volume** | Bao nhiêu hàng, field, đối tượng; có enumeration/bulk download không? |
| **Time** | Mở bao lâu, có thời điểm chốt quyền, chu kỳ review? |
| **Destination** | Website, CDN, public bucket, đối tác, repo, nền tảng khác? |
| **Obligations** | Nghĩa vụ hợp đồng, dữ liệu của trẻ em, retention, yêu cầu chia sẻ? |
| **Evidence** | Có kết quả kiểm thử truy cập ẩn danh, scanner, review của owner không? |

### 6.2. Ma trận hành động minh họa

| Tình huống | Quyết định khởi đầu | Điều kiện xử lý |
| --- | --- | --- |
| Giáo trình đã duyệt đúng version, chỉ có nội dung công khai | `ALLOW_PUBLIC_AFTER_VERIFY` | Kiểm tra metadata, quyền origin/CDN, link |
| Bảng điểm cá nhân có tên/email | `DENY_PUBLIC_RAW` | Chia sẻ riêng theo người nhận, hoặc dùng số liệu tổng hợp |
| Trang lịch khóa có thêm field nội bộ | `TRANSFORM_AND_REVIEW` | Tạo DTO/schema công khai riêng |
| ZIP/PDF không thể quét hết | `NEEDS_REVIEW` | Không tự công bố khi thiếu bằng chứng |
| Trang báo cáo có lớp chỉ một học viên | `DISCLOSURE_REVIEW` | Đánh giá suy luận, độ hạt và ngưỡng công bố |
| Signed link tới file mật được gửi cho đối tác cụ thể | `RESTRICTED_SHARE_REVIEW` | Không đánh đồng với anonymous public; kiểm tra hạn, kênh, recipient |
| Thư mục staging chứa dữ liệu production | `DENY_OR_CONTAIN` | Hạn quyền, xử lý bản sao và môi trường |
| Backup hoặc token nằm trong public repository | `INCIDENT_CONTAINMENT` | Không chỉ đổi nhãn; điều tra/cắt đường truy cập |
| Kênh báo giá công khai nhưng chứa điều khoản riêng từng khách | `TRANSFORM_AND_REVIEW` | Chỉ công bố giá/điều khoản được phép |

Đây là **định hướng ra quyết định**, không phải phân loại tự động tất cả trường hợp. Khi nghĩa vụ bắt buộc và chính sách kỹ thuật mâu thuẫn, phải có người có thẩm quyền giải quyết; không để người tạo file tự vượt qua quy định.

### 6.3. Không dùng “đã có phê duyệt” làm điều kiện toàn năng

Một approval phải gắn với **nội dung, phiên bản, mục đích, audience, action và thời hạn**. Ví dụ phê duyệt gửi báo cáo cho một nhà kiểm định trong 7 ngày không hợp thức hóa việc public cả folder đó. Một người có thể phê duyệt nội dung về mặt biên tập nhưng không có thẩm quyền quyết định công bố hồ sơ cá nhân.

### 6.4. Xem xét hậu quả confidentiality và integrity

Review không chỉ xét “có bí mật gì bị lộ?”. Nếu một người ngoài có thể **sửa giáo trình, bảng giá hay hướng dẫn an toàn** trên kênh chính thức, dù nội dung vốn công khai, vấn đề integrity nghiêm trọng có thể xảy ra. Quyền **public read** và **public write** phải phân biệt rõ; hiếm có lý do trao quyền sửa không kiểm soát trên kênh công bố.

## 7. Quy trình review trước khi công khai

### 7.1. Quy trình theo vòng đời

```mermaid
flowchart TD
    A["Đề nghị xuất bản hoặc phát hiện đường public mới"]
    B["Xác định owner, purpose, audience, hành động"]
    C{"Nguồn, nội dung, label và version đã biết đủ?"}
    D["Giữ hạn chế / thu thập bằng chứng / owner review"]
    E["Thiết kế bản public tối thiểu"]
    F["Kiểm tra field, file ẩn, metadata, suy luận"]
    G{"Đạt policy và nghĩa vụ áp dụng?"}
    H["DENY hoặc yêu cầu sửa"]
    I["Owner/approver xác nhận artifact/version"]
    J["Publish qua đường được kiểm soát"]
    K["Kiểm thử truy cập thực tế, scope, cache"]
    L["Theo dõi thay đổi/TTL/điểm kết thúc"]
    M["Thu hồi/cập nhật/review lại khi cần"]
    A --> B --> C
    C -->|"Không"| D --> C
    C -->|"Có"| E --> F --> G
    G -->|"Không"| H --> E
    G -->|"Có"| I --> J --> K --> L --> M
```

Quy trình này hỗ trợ cả **phát hành có chủ đích** và **kiểm tra một tài sản vốn đã đang lộ**. Nếu phát hiện đang public nhầm dữ liệu nhạy cảm, không cần chờ đủ thủ tục xuất bản để **thực hiện containment khẩn cấp** theo quy trình sự cố.

### 7.2. P0 — Xác định tài sản, phiên bản và chủ sở hữu

Trước khi xuất bản, xác định:

- `asset_id`, nguồn, phân loại và owner.
- Nội dung và định dạng thực tế; các file đính kèm/tệp con.
- `source_version` và `artifact_version` hoặc hash nếu phù hợp.
- Trạng thái phê duyệt, nhóm người nhận, mục đích.
- Những đường public/copy đã tồn tại.

Nếu người dùng chỉ gửi “file trên Drive tên `final-new-2.xlsx`”, không đủ căn cứ để phê duyệt nội dung. Cần object/version có thể kiểm chứng.

### 7.3. P1 — Kiểm tra sự cần thiết và lựa chọn thay thế

Hỏi:

1. Công khai cho mọi người có thực sự cần không?
2. Có thể dùng trang/tệp tổng hợp thay raw data không?
3. Có thể chỉ công bố cột/trang/phần được phép không?
4. Nếu chỉ một bên nhận cần, vì sao không cấp quyền riêng?
5. Có thể giới hạn thời điểm công bố hoặc tự hết hạn khi nhiệm vụ kết thúc không?
6. Kênh có bảo vệ metadata, preview, attachment và bản sao không?

Không tự công bố hồ sơ cá nhân chỉ vì muốn giảm số lần trả lời yêu cầu từ đối tác.

### 7.4. P2 — Dựng và kiểm tra public artifact

Đối với dữ liệu dạng bảng:

- Row filtering theo tập được phép công bố.
- Field allowlist thay `SELECT *`.
- Tổng hợp hoặc suppress các nhóm có rủi ro suy luận.
- Chuẩn hóa giá trị công khai, không dùng hidden fields.
- Schema validation cho output.

Đối với tài liệu:

- Kiểm tra version, comment/track changes.
- Kiểm tra speaker notes, hidden sheets, form data, attachment, thumbnail, text layer.
- Redaction thực sự, không chỉ đặt hình lên nội dung.
- Xóa metadata không cần, kể cả tên tác giả hoặc vị trí nếu rủi ro.
- Rà soát bản preview và file tải cuối.

### 7.5. P3 — Phê duyệt và điểm thực thi

Một review hợp lệ cần có:

- Người đề nghị và business owner.
- Bằng chứng nội dung/version.
- Danh sách dữ liệu được công khai và phần đã loại.
- Audience và hành động cho phép.
- Người phê duyệt có thẩm quyền tương ứng với nhãn/rủi ro.
- Điều kiện retention, link, owner và mốc review.
- Kết quả policy kỹ thuật và plan rollback.

**Không chỉ ghi “approved=true” trong database rồi tin mọi publisher.** Nếu artifact bị thay thế hoặc route/CDN đổi, approval phải được kiểm tra lại theo điều kiện kích hoạt phù hợp.

### 7.6. P4 — Kiểm thử sau phát hành

Kiểm tra:

1. Chỉ đúng đường public được phép mở trong chế độ không đăng nhập.
2. Những endpoint/file nguồn không được phép vẫn bị từ chối.
3. Các query parameters, object IDs, GraphQL/nested fields không mở rộng dữ liệu.
4. Tệp tải thật không chứa cột/metadata/attachment bị cấm.
5. CDN/edge có đúng cache behavior và không đưa response cá nhân vào public cache.
6. Link đã được cấu hình đúng audience, expiry và download action.
7. Audit và monitoring ghi metadata cần thiết nhưng không ghi secret/public URL có token vào log rộng.

Với hệ thống có quyền thay đổi bất đồng bộ, cần xác minh **trạng thái thực tế**, không chỉ xem màn hình cài đặt ở giao diện quản trị.

### 7.7. P5 — Review theo sự kiện và kết thúc phát hành

Cần review lại khi:

- Tài sản thay nội dung/version.
- Nhãn/category/purpose hoặc nghĩa vụ thay đổi.
- Quyền origin, bucket, CDN, reverse proxy hay gateway thay đổi.
- Có endpoint mới, bản export mới, vendor mới.
- File cần hết hiệu lực, link bị chuyển tiếp, owner rời nhiệm vụ.
- Scanner phát hiện PII/secret hoặc có nghi vấn exposure.

Không giữ một approval `PUBLIC` vĩnh viễn cho “mọi file tương lai trong folder” nếu folder có thể nhận dữ liệu loại khác.

## 8. Trách nhiệm và phê duyệt theo vai trò

### 8.1. Ma trận vai trò

| Vai trò | Trách nhiệm chính | Không được mặc định làm |
| --- | --- | --- |
| Content/business owner | Xác định mục đích và nội dung được phép công bố | Bỏ qua điều kiện bảo vệ dữ liệu/nhà cung cấp |
| Data steward | Kiểm kê, label, category, lineage và minimization | Tự sửa quyền production không qua kiểm soát |
| Privacy/legal theo phạm vi | Đánh giá nghĩa vụ liên quan khi cần | Phê duyệt thay bản nội dung chưa được owner xem |
| Security/infra | Xác minh public access, CDN, bucket, API, kiểm soát | Quyết định nội dung nào phục vụ nghiệp vụ mà không có owner |
| Publisher/developer | Tạo public derivative và cấu hình phát hành đúng version | Tự thay nhãn nguồn cho tiện triển khai |
| Reviewer/auditor | Kiểm tra bằng chứng, giới hạn, lịch review | Truy cập dữ liệu vượt scope của nhiệm vụ |
| Incident responder | Containment, evidence, đánh giá phạm vi và điều phối | Hứa thu hồi tuyệt đối các bản đã tải bên ngoài |

Một tổ chức nhỏ có thể gộp vai trò nhưng vẫn cần **sự phân tách phê duyệt và thực thi tương xứng với rủi ro**.

### 8.2. Phê duyệt theo tính chất hành động

- Đăng lịch khóa học theo mẫu đã duyệt: có thể có luồng tự động với contract và kiểm soát xác định.
- Phát hành bản PDF mới: owner xác minh nội dung và metadata của bản cuối.
- Công bố số liệu thống kê nhạy cảm: có thể cần đánh giá data disclosure, nhóm nhỏ và quyền xuất.
- Công bố dữ liệu cá nhân/hồ sơ nguyên bản: không đi đường tự phục vụ thông thường; cần đánh giá theo nghĩa vụ áp dụng.
- Public bucket policy hay origin mới: yêu cầu kỹ thuật và quản trị quyền độc lập với biên tập.

Đừng biến việc phê duyệt một trang vào quy trình cồng kềnh nếu schema public an toàn đã được kiểm soát bằng kỹ thuật; cũng đừng biến “đã có mẫu” thành quyền đẩy mọi trường không kiểm tra ra internet.

### 8.3. Mẫu phiếu public review

```yaml
public_exposure_review:
  review_id: PUBREV-2026-021
  asset_ref: public-course-catalog-v5
  source_ref: course-management-system
  requester_role: content_publisher
  business_owner_ref: learning-content-owner
  purpose_id: learner_course_discovery
  exposure_type: anonymous_public_read
  allowed_actions: [VIEW, DOWNLOAD_APPROVED_CONTENT]
  output_schema_ref: public-course-catalog-schema-v2
  content_version: v5
  classification: PUBLIC
  classification_review: PASSED
  content_checks:
    - schema_allowlist
    - personal_data_and_secret_scan
    - hidden_content_and_metadata_review
    - derivative_and_small_group_review_if_applicable
  infrastructure_checks:
    - only_approved_entrypoints_public
    - origin_and_cdn_scope_verified
    - anonymous_access_test
    - unauthorized_source_access_denied
  approval_status: APPROVED_FOR_VERSION
  approved_by_ref: responsible_publisher
  policy_ref: public-content-publication-policy
  rollback_route_ref: approved_publication_rollback
  recheck_trigger: version_or_permission_change
```

Đây là schema minh họa, không phải cách lưu phê duyệt đủ an toàn nếu mọi trường đều có thể bị sửa bởi client. **Approval, policy và object version phải lấy từ nguồn đáng tin**. Tham chiếu tới bằng chứng nên nằm trong vùng có quyền, không dán token, PII hoặc tài liệu nguồn nhạy cảm vào ticket review.

## 9. S3, Blob storage, GCS và các cấu hình public access

### 9.1. Hai lớp cấu hình

Trong object storage, quyền public có thể phát sinh do kết hợp:

- Cấu hình bucket/container và object.
- IAM/resource policies hoặc ACL khi sản phẩm còn dùng cơ chế đó.
- Nhóm danh tính cho phép anonymous/all users.
- Endpoint, website hosting hoặc gateway/proxy phía trước.
- Signed URLs, token chia sẻ và thời hạn.
- CDN trỏ origin có quyền khác.
- Cấu hình tài khoản/tổ chức, các biện pháp chặn public hoặc policy guardrail.

Chi tiết phụ thuộc dịch vụ/phiên bản. **Không dùng một ví dụ cấu hình cloud làm bằng chứng chắc chắn cho cloud khác.**

### 9.2. Lỗi thường gặp

| Lỗi | Tại sao nguy hiểm? | Hướng kiểm tra |
| --- | --- | --- |
| Public read cả bucket thay vì một object public | Mọi file mới có thể lộ theo policy | Review phạm vi resource/prefix và account guards |
| Public quyền listing | Lộ tên object/path và hỗ trợ khám phá dữ liệu | Hạn chế list; không coi “tắt listing” là đủ nếu URL trực tiếp còn public |
| Dùng chung bucket private và public assets | Dễ nhầm quyền hoặc cấu hình inheritance | Tách vùng public/personal data khi hợp lý |
| Tên object chứa email/ID cá nhân | Metadata và đường dẫn đã tiết lộ thông tin | Dùng object key không mang PII, đặt tên theo nội dung công khai |
| File mới ghi đè object đã duyệt | Version đã phê duyệt không còn trùng nội dung | Version/hash pinning và quy trình publish |
| Signed URL sống lâu hoặc được log | Người giữ URL có thể tải trong thời hạn | Giới hạn hạn, scope, kênh, không log token |
| CDN cache private API response | Nội dung có thể phục vụ sai audience | Cache key, headers, auth-aware rules và kiểm thử thực tế |
| Staging bucket chứa bản copy production | Đường public có thể lộ dữ liệu thật | Synthetic test data, ACL và inventory |

### 9.3. Nguyên tắc kiến trúc

Một lựa chọn thường an toàn hơn là **tạo một vùng phát hành chứa duy nhất các artifact đã được duyệt**, với pipeline kiểm tra schema và quyền, thay vì bật public trên bucket nguồn. Nơi phát hành có thể dùng CDN/object store/gateway tùy kiến trúc; cần bảo đảm không có đường bypass tới file gốc.

### 9.4. Public ACL, CORS, encryption và network restrictions

- **CORS** điều tiết việc JavaScript trên trình duyệt đọc response từ origin khác; nó **không thay authentication/authorization** và không bảo vệ file khỏi truy cập trực tiếp bằng client khác.
- **Encryption at rest** không tự ngăn người có quyền đọc object lấy nội dung.
- **HTTPS** bảo vệ dữ liệu trên đường truyền, không chứng minh tài sản được phép public.
- **Ẩn directory listing** không chặn truy cập trực tiếp vào object có URL.
- **Network firewall** có thể giới hạn một số đường, nhưng phải xem có CDN, gateway, route hoặc link khác còn mở không.
- **Public access block** hoặc organization guardrail (nếu nền tảng hỗ trợ) có thể giảm lỗi, nhưng cần xác minh hiệu quả với origin và đường phân phối cụ thể.

### 9.5. Kiểm thử an toàn

Với tài sản đã được tổ chức cho phép kiểm thử, kiểm tra **ẩn danh**, **tài khoản không thuộc scope**, **đúng tài khoản được duyệt** và **đường tải qua CDN/gateway**; dùng tài sản thử không chứa dữ liệu thật khi có thể. Không quét, tải hoặc sao chép dữ liệu từ bucket không thuộc phạm vi được cấp phép.

## 10. Signed URLs và sharing links: không đồng nhất với quyền công khai

### 10.1. Bearer URL là gì?

Một signed URL/presigned URL thường chứa thông tin cấp quyền có thời hạn hoặc token, để **người giữ URL** thực hiện một thao tác theo phạm vi cho phép. Tùy hệ thống, URL có thể bị ràng buộc thêm với danh tính, network hoặc điều kiện khác; không mặc định mọi provider thực thi giống nhau.

Điểm cần hiểu:

- URL chưa chắc cho phép **anonymous access không điều kiện**, nhưng người nhận có thể **chuyển tiếp URL** cho người khác trong thời hạn nếu không có cơ chế ràng buộc danh tính.
- Khó đoán URL chỉ giảm khả năng tìm ra ngẫu nhiên, **không phải bảo đảm không thể lộ**.
- Hạn một giờ giới hạn cửa sổ tải nhưng không thu hồi bản đã được tải về.
- Log URL có query token vào APM, referrer, ticket hoặc chat có thể tạo đường rò mới.
- Xóa URL khỏi giao diện không đồng nghĩa token/ký đã bị vô hiệu hóa ở origin.

### 10.2. Ma trận chia sẻ qua link

| Cơ chế | Ai có thể dùng? | Cần review |
| --- | --- | --- |
| Public object URL | Người truy cập nếu origin policy cho phép | Nội dung public đã duyệt, version, expiry nếu áp dụng |
| Anyone-with-link | Bất kỳ ai giữ link theo điều kiện share | Có cần audience rộng đến vậy không, TTL và khả năng chuyển tiếp |
| Signed URL không gắn identity | Người sở hữu token có thể sử dụng trong hạn | Thời hạn, object/action, kênh phân phối, khả năng revoke |
| Portal yêu cầu đăng nhập | Actor được xác minh và policy cho phép | Row/object/recipient scope, auth, download audit |
| Link nội bộ với ACL theo nhóm | Thành viên nhóm đã cấp quyền | Nhóm có quá rộng, có người ngoài, có link cũ không |
| Link cho đối tác cụ thể | Người nhận đã được phê duyệt | Purpose, danh tính, hợp đồng/điều kiện, hạn và bản sao |

Không có phương án luôn tốt cho mọi use case. Một tài liệu công khai thực sự có thể dùng public URL. Tài liệu chứa điểm cá nhân cho đối tác chỉ nên đi qua **đường nhận có kiểm soát phù hợp mục đích**, không chuyển sang public link vì thuận tiện.

### 10.3. Rủi ro URL chứa thông tin nhạy cảm

Không nên tạo đường dẫn như:

```text
/public/reports/learner-a@example.test/score-86.csv
```

Ngay cả khi server sau đó từ chối nội dung, tên file và path có thể xuất hiện ở log, trình duyệt, proxy hoặc công cụ theo dõi. Dùng định danh opaque phù hợp và bảo vệ metadata. **Opaque ID không tự là authorization**; server vẫn phải xác minh quyền.

### 10.4. Quy trình phát link hợp lệ

1. Kiểm tra quyền hành động `SHARE/EXPORT/DOWNLOAD`.
2. Xác minh đúng artifact/version và người nhận/purpose.
3. Chọn loại link tối thiểu đáp ứng tác vụ.
4. Áp thời hạn và action scope tương xứng.
5. Không ghi/hiển thị token ngoài kênh cần thiết.
6. Ghi audit metadata (không token thô) về người cấp, đối tượng, thời điểm và kết quả.
7. Xác minh link hết hạn/thu hồi theo semantics provider.
8. Quản lý bản đã tải hoặc được bên nhận lưu theo điều kiện áp dụng.

## 11. CDN, cache, preview và search engine

### 11.1. CDN có thể tiếp tục trả nội dung sau khi origin đã đổi

Khi file công khai đã được cache, việc hạ nhãn tại cơ sở dữ liệu hoặc khóa object nguồn **không đảm bảo ngay lập tức nội dung biến mất khỏi mọi edge**. Cần:

- Xác định cache key và TTL.
- Kiểm tra response có thể bị cache bởi shared cache hay không.
- Cấu hình invalidation/purge theo sản phẩm.
- Xác minh nội dung sau thay đổi từ các đường được phép.
- Xử lý trình duyệt, proxy và bản tải ngoài phạm vi kiểm soát ở mức thực tế.

Với private API, cache không được khiến response của user A trả cho user B. Đặc biệt kiểm tra query parameters, cookies, Authorization và thay đổi tenant trong cache key/behavior.

### 11.2. Preview cũng là một bản sao

Nhiều dịch vụ tạo preview từ PDF/video/ảnh hoặc file Office, gồm thumbnail, text index, OCR, transcript và ảnh từng trang. Nếu file gốc chỉ chứa phần công khai sau khi redaction, preview của **bản cũ** có thể vẫn lộ nội dung trước redaction.

Review cần xem:

1. Preview được tạo từ version nào?
2. Service nào xử lý nội dung gốc?
3. Preview/index có nhãn và ACL khớp nội dung không?
4. Có thể làm mới/xóa cache preview đúng nghĩa không?
5. Có bị phát tới một vendor hoặc public embed không?

### 11.3. Search indexing không phải bằng chứng quyền

`robots.txt`, `noindex` hoặc yêu cầu gỡ kết quả tìm kiếm có thể hỗ trợ hạn chế **khám phá hoặc hiển thị**, nhưng không chặn người đang biết URL truy cập origin. Một trang đã được index cũng có thể có snippet hoặc bản lưu bên ngoài mà tổ chức không hoàn toàn kiểm soát.

**Biện pháp bảo vệ dữ liệu nhạy cảm là chặn truy cập tại origin/gateway và xử lý bản công khai**, không chỉ chặn crawler hoặc xóa kết quả tìm kiếm.

### 11.4. Search API, facets và autocomplete

Một endpoint tìm kiếm có thể trả ba cột công khai nhưng tiết lộ thêm qua:

- Số lượng kết quả sau filter theo thuộc tính nhạy cảm.
- Snippet có email hoặc ghi chú cá nhân.
- Autocomplete tên học viên.
- Sort order cho phép suy luận điểm của một cá nhân.
- “Related documents” liên kết tới file private.

Cần kiểm tra **field-level, record-level và inference exposure**, không chỉ xem một kết quả JSON mẫu.

## 12. Public API: kiểm tra row, field, volume và suy luận

### 12.1. Ví dụ API khóa học công khai

Giả sử có endpoint:

```text
GET /public/api/courses
GET /public/api/courses/{slug}
```

Một API public hợp mục đích có thể trả:

```json
{
  "courseSlug": "spring-boot-foundations",
  "title": "Spring Boot Foundations",
  "summary": "Giới thiệu các thành phần cốt lõi",
  "publicStartDate": "2026-12-15",
  "listedFee": 1200000,
  "registrationStatus": "OPEN"
}
```

Số tiền/ngày là ví dụ giả lập. API không nên trả thêm `instructorPrivateEmail`, `learnerList`, `partnerPricing`, `internalNotes` hoặc `draftContent` chỉ vì chúng có trong `CourseEntity`.

### 12.2. Projection, không serialize entity

Không làm:

```java
// Anti-pattern: entity có thể chứa dữ liệu nội bộ hoặc field mới.
@GetMapping("/public/api/courses/{slug}")
public CourseEntity getPublicCourse(@PathVariable String slug) {
    return courseRepository.findBySlug(slug).orElseThrow();
}
```

Ví dụ DTO riêng:

```java
package com.example.learning.publication;

import java.math.BigDecimal;
import java.time.LocalDate;

public record PublicCourseView(
        String courseSlug,
        String title,
        String summary,
        LocalDate publicStartDate,
        BigDecimal listedFee,
        String registrationStatus
) {}
```

Đây là **mô hình hợp đồng dữ liệu**, không phải toàn bộ API. Repository cần chỉ lấy cột được phép; backend kiểm tra `publicationStatus=APPROVED`, đúng tenant/kênh, đúng version và thời điểm. Không nhận giá trị `isPublic=true` từ client như quyết định đã phê duyệt.

### 12.3. Query SQL theo whitelist

```sql
SELECT public_slug,
       public_title,
       public_summary,
       public_start_date,
       listed_fee,
       registration_status
FROM approved_public_courses
WHERE publication_status = 'PUBLISHED'
  AND visible_from <= :now_utc
  AND (visible_until IS NULL OR visible_until > :now_utc)
  AND public_slug = :requested_slug;
```

`approved_public_courses` là **view/data product giả lập** chỉ chứa trường public. Truy vấn không tự tạo bảo mật nếu role DB có thể truy vấn bảng nguồn hoặc endpoint khác cho thấy nội dung private. Lưu ý `now_utc` từ server/time source đáng tin, không lấy từ tham số caller để mở bản chưa tới ngày phát hành.

### 12.4. Enumeration và bulk extraction

Public API cần xem:

- Có thể thay object ID để lấy draft hoặc hồ sơ không công khai không?
- Có endpoint liệt kê “ẩn” nhưng trả metadata private không?
- Paging/limit có thể bị bỏ qua bằng tham số lớn không?
- Search/filter và GraphQL nested resolver có thể lấy dữ liệu không thuộc contract không?
- Có đường `/debug`, `/admin`, `/export` bypass policy không?
- Với dữ liệu public hợp lệ, rate/volume controls có cần để bảo vệ availability hoặc giới hạn lạm dụng không?

Rate limiting không biến dữ liệu nhạy cảm thành dữ liệu được phép public; **kiểm soát quyền và chọn field đúng là điều kiện trước**.

### 12.5. Data output có thể lộ qua status/error

Một response 403/404 khác nhau, error message hoặc headers có thể tiết lộ ID người học, tài sản đã tồn tại hay không, owner hoặc tên file private. Không trả raw exception/query và object nội bộ trong public error response. Cần giữ đủ thông tin hỗ trợ vận hành qua request ID hoặc mã lỗi an toàn.

## 13. File và dữ liệu phi cấu trúc: kiểm tra bản phát hành cuối

### 13.1. File Office/PDF

| Định dạng | Điểm dễ bỏ sót trước public |
| --- | --- |
| Word | Comment, tracked changes, content ẩn, author và object nhúng |
| Excel | Hidden sheets, named ranges, formulas, pivot cache, external links |
| PowerPoint | Speaker notes, off-slide content, object nhúng |
| PDF | Text layer, form fields, attachment, annotation, metadata |
| ZIP/Archive | File con, file trùng, phiên bản cũ, nội dung không đọc được |
| Ảnh | EXIF, tọa độ, thumbnail, người/vật thể trong ảnh |
| Video/Audio | Phụ đề, transcript, metadata, nội dung nền và thông tin cá nhân |
| Markdown/HTML | Comment, link private, embedded script/config, source map |

Với PDF, việc đặt hộp màu đen lên văn bản có thể để lại text layer có thể copy/search. **Redaction phải xóa nội dung khỏi artifact cuối** theo công cụ phù hợp và được kiểm chứng. Với ZIP hoặc nội dung mã hóa không thể kiểm tra, không xác nhận “an toàn để công khai” chỉ vì scanner trả kết quả rỗng.

### 13.2. Metadata là dữ liệu

Ngay cả khi nội dung chính đã được làm sạch, tên file, đường dẫn, tác giả, thời điểm, comment, số lần sửa, EXIF, tên sheet hoặc các URL nhúng có thể tiết lộ thông tin cá nhân hay nội bộ.

Checklist file trước public:

1. Đúng phiên bản, tên file public và owner.
2. Nội dung được phép công bố, không có phần ẩn.
3. Metadata đã được đánh giá.
4. Attachment/link nhúng không mở sang nguồn private.
5. Tải thử **file cuối**, không chỉ xem thumbnail.
6. Đánh giá version cũ, cache, preview và lịch sử công bố.

### 13.3. Public repository, code sample và release artifact

Các rủi ro:

- Commit chứa token, private key hoặc file cấu hình environment.
- API example chứa dữ liệu học viên thật.
- Screenshot debug hiển thị email hoặc dữ liệu nhạy cảm.
- Source map phát hành cả thông tin về code/đường dẫn ngoài nhu cầu.
- Build logs, CI artifacts, package metadata hoặc file archive được đăng tải.
- Git history vẫn chứa nội dung đã xóa ở commit mới.

Không nghĩ “xóa secret khỏi file hiện tại” luôn đủ. Nếu credential thực sự đã lộ, cần đánh giá thu hồi/rotation, các bản sao và lịch sử theo quy trình sự cố. Mục đích của public repository có thể hợp lệ, nhưng **nó không phải nơi lưu dữ liệu kiểm thử production**.

## 14. Rủi ro suy luận từ thống kê và dữ liệu dẫn xuất

### 14.1. Ít trường không đồng nghĩa không nhận diện được

Một báo cáo public có:

```csv
course_id,period,completed_count
C-ONE,2026-Q4,1
```

Nếu công chúng đã biết khóa `C-ONE` chỉ có một học viên, họ có thể suy ra trạng thái hoàn thành của người đó. Tương tự, việc công bố hai bản gần nhau về kỳ báo cáo có thể giúp suy ngược một thay đổi cá nhân từ hiệu số.

### 14.2. Những cách giảm rủi ro

- Gom các khóa/kỳ thành nhóm đủ lớn khi đáp ứng mục đích.
- Giới hạn chi tiết theo thời gian/địa lý/nhóm.
- Áp suppression hoặc threshold công bố được owner phê duyệt.
- Kiểm tra queries chồng lấp, complementary disclosure và join với nguồn công khai khác.
- Chỉ chia sẻ chi tiết qua cổng có quyền khi audience rộng không cần.
- Đánh giá chất lượng số liệu; không làm tròn tùy tiện khiến báo cáo sai nghiêm trọng.

Không đưa ra một ngưỡng nhóm chung áp dụng ở mọi tình huống. Độ an toàn còn phụ thuộc đặc tính tập dữ liệu, nguồn đối chiếu và kiểu truy vấn.

### 14.3. Hashing và pseudonymization không phải magic

Một bảng public gồm `learner_hash` và `score` vẫn có thể bị liên kết nếu hash ổn định hoặc có thể dò. Kể cả không đọc ngược hash, một chuỗi bền vững vẫn cho phép theo dõi cùng người qua nhiều kỳ. Phải đánh giá khả năng liên kết và **không công bố dữ liệu theo từng người nếu purpose chỉ cần tổng hợp**.

### 14.4. Đúng audience mới quyết định mức disclosure

Một nhà kiểm định được cấp quyền theo hợp đồng có thể hợp lệ nhận một bộ thông tin chi tiết hơn bản cho công chúng. Cần **hai data contracts và hai kênh chia sẻ**, không giảm kiểm soát bằng cách public toàn dữ liệu rồi hi vọng đối tác tự giới hạn sử dụng.

## 15. Thiết kế kiểm soát tại backend và release pipeline

### 15.1. Phân quyền theo hành động

Một yêu cầu phát hành nên được kiểm tra theo:

```text
principal + approved_purpose + source/derived_artifact
  + content_version + public_fields + target_channel
  + action(PUBLISH_PUBLIC) + approval + current_policy
```

Đây là mô hình khái niệm. Các thuộc tính phải đến từ nguồn tin cậy; không để client gửi `approved=true`, `label=PUBLIC` rồi tự phát.

### 15.2. Pseudocode tạo bản public

```text
function proposePublicRelease(actor, request):
    if not canRequestPublicPublication(actor, request.assetRef):
        return DENY

    source = loadTrustedAssetMetadata(request.assetRef)
    if source is UNKNOWN or source.labelState != VERIFIED:
        return NEEDS_REVIEW

    purpose = validatePublicationPurpose(actor, source, request.purpose)
    if purpose not permitted:
        return DENY

    contract = loadApprovedPublicContract(source.assetType, purpose)
    if contract missing:
        return NEEDS_REVIEW

    derived = buildMinimalPublicArtifact(
        authorizedSource=source,
        allowedRows=contract.publicRows,
        allowedFields=contract.publicFields,
        requiredTransforms=contract.transforms
    )
    if scanCoverageIncomplete(derived):
        return QUARANTINE_AND_REVIEW
    if not satisfiesDisclosureAndMetadataChecks(derived, contract):
        return DENY_OR_REWORK

    review = persistReviewForExactVersion(derived, contract, purpose)
    return PENDING_APPROVAL(review.id)

function publishApprovedArtifact(reviewId, targetChannel):
    review = loadTrustedReview(reviewId)
    artifact = loadExactReviewedArtifact(review.artifactRef)
    if not isApprovalValidNow(review, artifact, targetChannel):
        return DENY
    if not targetChannel.hasVerifiedPublicGuardrails:
        return DENY

    publishVersionAtomicallyOrSafely(artifact, targetChannel)
    schedulePostPublishVerification(artifact, targetChannel)
    auditMinimalReleaseMetadata(review, artifact)
    return PUBLISHED_PENDING_VERIFICATION
```

Pseudocode chưa giải quyết mọi vấn đề race condition, version pinning, signature hay deployment atomicity; triển khai thật cần ngăn tình huống **file thay đổi sau review nhưng trước publish**. `PUBLISHED_PENDING_VERIFICATION` nhắc rằng thao tác upload thành công chưa đồng nghĩa mọi đường exposure đã được xác minh.

### 15.3. Schema output public phải được khóa

Ví dụ data contract:

```json
{
  "contractId": "public-course-catalog-v2",
  "purpose": "learner_course_discovery",
  "allowedFields": [
    "courseSlug",
    "title",
    "summary",
    "publicStartDate",
    "listedFee",
    "registrationStatus"
  ],
  "forbiddenCategories": [
    "learner_personal_data",
    "authentication_secret",
    "private_partner_terms"
  ],
  "sourceVersionRef": "content-approved-v5",
  "publicationMode": "anonymous_read",
  "requireOutputValidation": true
}
```

Một contract nên có **default deny cho field mới**. Khi entity thêm `privateDiscountNote`, endpoint cũ không tự mở cột. Output validator cũng nên kiểm tra nested objects và file/metadata; field allowlist top-level không phát hiện mọi dữ liệu ẩn.

### 15.4. Kiểm soát publish trên CI/CD

Có thể:

1. Quản lý public routes/buckets bằng IaC và code review.
2. Chạy kiểm tra resource policy tránh public rộng ngoài mục đích.
3. Dùng artifact pipeline chỉ lấy schema đã cho phép.
4. Kiểm tra secret/PII trong repo và tài liệu ví dụ bằng dữ liệu thử có kiểm soát.
5. So sánh manifest/hash của artifact được review với artifact triển khai.
6. Kiểm tra nội dung public theo test và smoke test sau deploy.
7. Ghi release owner, rollback target, TTL/review trigger.

Scanner không bắt mọi dạng dữ liệu nhạy cảm, nên **security check trong CI là lớp phòng vệ bổ sung**, không thay review nghiệp vụ và kiểm tra phiên bản cuối.

## 16. Kiểm thử public exposure theo điều kiện được phép

### 16.1. Ma trận actor × channel × asset

| Test | Actor/đường kiểm tra | Kỳ vọng |
| --- | --- | --- |
| Trang khóa học đã duyệt | Anonymous browser | Đọc được đúng cột public |
| Bảng điểm lớp học | Anonymous/browser không đăng nhập | Không đọc được dữ liệu |
| Bảng điểm lớp khác | Giảng viên không được phân công | Bị từ chối dù đã đăng nhập |
| File nguồn sau khi phát public derivative | Anonymous object URL | Không đọc được nguồn |
| CDN URL cho file đã duyệt | Anonymous client | Đọc đúng artifact/version |
| CDN URL cho file chưa duyệt | Anonymous client | Không trả nội dung nhạy cảm |
| Share link hết hạn | Người giữ link | Bị chặn theo semantics đã thiết kế |
| Share link bị chuyển tiếp | Người ngoài recipient nếu yêu cầu identity-bound | Không được dùng để bypass người nhận |
| Public API thêm `fields=email` | Anonymous caller | Không trả field cấm |
| Public GraphQL nested field | Anonymous caller | Không trả private nested object |
| Thay object ID từ public sang private | Anonymous caller | Không lộ private content |
| Tìm kiếm theo email | Public search | Không phát lộ profile/snippet ngoài purpose |
| Bản PDF public | Tải file cuối | Không có metadata/comment/attachment nhạy cảm |
| XLSX public | Tải và xem sheet ẩn/pivot | Không có các dữ liệu ngoài contract |
| Repo public | Kiểm tra sample/commit history trong phạm vi được phép | Không có credentials hoặc dữ liệu thật |
| Staging/test portal | Anonymous browser | Không lộ bản copy production |
| Chuyển label sang mức cao hơn | Link cũ/cache/CDN | Bị hạn chế/xử lý đúng quy trình và giới hạn thực tế |
| Backup restore | Public endpoint sau restore | Không tái phát hành content/quyền đã thu hồi |

### 16.2. Negative test và positive test

**Positive:** người không đăng nhập vẫn xem được trang khóa học công khai đã duyệt; URL, CDN và bản tải chứa nội dung đúng.

**Negative:** người không đăng nhập, người đã đăng nhập nhưng không có quyền, người có URL cũ hoặc caller sửa tham số không nhận được bảng điểm, giấy tờ, file nguồn hoặc field bí mật.

Trường hợp chỉ test “public page trả 200” mà không test “private source trả 403/404 theo contract” **không đủ**. Ngược lại, chỉ kiểm tra tất cả trả 403 làm hệ thống công bố không hoạt động.

### 16.3. Test với dữ liệu canary

Dùng dữ liệu giả lập cố ý đặt trong các trường **không được phép phát hành**:

```json
{
  "courseSlug": "spring-boot-foundations",
  "publicTitle": "Spring Boot Foundations",
  "privateReviewerEmail": "canary-private@example.test",
  "internalNote": "CANARY-DO-NOT-PUBLISH",
  "testDocumentRef": "CANARY-PRIVATE-DOCUMENT"
}
```

Kiểm tra các canary không xuất hiện trong:

- Public API, nested JSON, HTML source và script-injected state.
- File CSV/XLSX/PDF tải thật.
- CDN origin và edge response.
- Search index, previews, thumbnails, sitemap hoặc public docs.
- Public repository, CI build artifact hoặc source map.
- Telemetry/log/dashboard bên có quyền public.

**Không thấy canary ở một endpoint không chứng minh các kênh khác an toàn.** Cần kiểm tra nhiều đường và thay đổi sau khi deploy.

### 16.4. Kiểm tra exposure không được biến thành hành động thu thập quá mức

Việc kiểm thử tài sản thực tế phải tuân thủ phạm vi được ủy quyền và nguyên tắc minimization:

- Ưu tiên fixture/tài sản giả lập.
- Chỉ kiểm tra resource đã được chỉ định và có quyền.
- Không tải hàng loạt dữ liệu thật để “thử xem có mở được không”.
- Không ghi token/PII vào test report hoặc chat.
- Chỉ lưu metadata/bằng chứng tối thiểu của kết quả.
- Nếu phát hiện file thật đang lộ, **dừng khai thác nội dung** và chuyển quy trình xử lý sự cố.

### 16.5. Regression test sau thay đổi

Lặp test khi thay:

- Dataset schema.
- Public DTO, serializer hoặc GraphQL schema.
- Resource policy/IAM/CDN config.
- Nội dung hoặc version của file.
- Search index, preview service hoặc website CMS.
- Export/report logic.
- Cloud provider/SDK/infrastructure module.
- Quy tắc retention, owner hoặc audience.

Một review chỉ thực hiện lúc go-live không đủ cho một môi trường có deploy và thay đổi dữ liệu liên tục.

## 17. Theo dõi drift và phát hiện public exposure bất thường

### 17.1. Những tín hiệu cần giám sát

| Tín hiệu | Lý do |
| --- | --- |
| Bucket/container/object đổi public access policy | Có thể mở audience ngoài phê duyệt |
| Cấu hình CDN/origin thay đổi | Có thể bỏ qua auth hoặc cache response private |
| Public route/API/schema thêm field | Có thể lộ dữ liệu không thuộc contract |
| Share link mới có quyền rộng/hạn dài | Tăng cơ hội chuyển tiếp |
| File public bị thay version ngoài workflow | Approval không còn khớp nội dung |
| Search index có private asset ID hoặc snippet | Có thể đã trích nội dung ngoài scope |
| Repo có secret hoặc file dữ liệu thật | Rò credential/dữ liệu qua phát hành mã |
| Staging tạo public endpoint từ bản sao production | Exposure không chủ đích |
| Lượt tải lớn/bất thường | Cần xem lại volume controls và nguy cơ lạm dụng |
| Object đã “unpublish” nhưng CDN còn trả | Invalidation/retention chưa đạt |
| Owner/permission/label đổi | Có thể làm quyết định public cũ hết hiệu lực |

Các tín hiệu cần được ưu tiên theo **nhãn, lượng dữ liệu, audience và tác động thực tế**; không nhất thiết mỗi request tải một file công khai đều là sự cố.

### 17.2. Kiến trúc kiểm soát drift

```mermaid
flowchart LR
    INVENTORY[("Approved publication registry")]
    ACTUAL["Observed routes / ACL / CDN / API schemas"]
    COMPARE["Compare approved vs effective exposure"]
    ALERT["Risk triage / owner review"]
    FIX["Rollback, restrict, reapprove"]
    AUDIT[("Audit và test evidence")]
    INVENTORY --> COMPARE
    ACTUAL --> COMPARE
    COMPARE --> ALERT --> FIX
    COMPARE --> AUDIT
    FIX --> ACTUAL
```

Một nguồn đăng ký đã phê duyệt nhưng **không đo effective exposure** sẽ bỏ sót trường hợp có đường bypass. Ngược lại, chỉ quét cấu hình public mà không biết purpose/owner sẽ không phân biệt được bản giáo trình công khai hợp lệ và bảng điểm mở nhầm.

### 17.3. Chỉ số vận hành

| KPI | Cách diễn giải |
| --- | --- |
| % tài sản public có owner, purpose và version | Bao phủ quản trị nội dung |
| % public entrypoints đối chiếu registry | Kiểm soát chênh lệch thực tế–phê duyệt |
| Số tài sản không nhãn/scan thiếu bị phát hành | Lỗi quy trình cần ưu tiên xử lý |
| Số public artifacts có field ngoài allowlist | Chất lượng projection/serializer |
| Số cấu hình public access không có approval | Drift/IaC hoặc thao tác thủ công |
| Tỷ lệ kiểm thử anonymous và unauthorized đạt | Hiệu lực kiểm soát truy cập |
| Số trường hợp public cache phục vụ private content | Rủi ro cache nghiêm trọng |
| Số phát hiện PII/secret trong public data | Chất lượng phòng ngừa và detector |
| Số link tồn tại sau khi hết mục đích | Điểm yếu lifecycle |
| Thời gian phát hiện → containment | Khả năng phản ứng |
| Tỷ lệ đóng sự cố có kiểm tra bản sao | Chất lượng khắc phục, không chỉ đóng ticket |

Không dùng **“số public files càng ít càng tốt”** làm KPI tuyệt đối: tài liệu cần phổ biến hợp lệ là giá trị của sản phẩm. Mục tiêu là **ít dữ liệu thừa và ít đường lộ không được phê duyệt**, không phải cấm công khai nội dung đã được cho phép.

## 18. Logging và audit của public exposure

### 18.1. Review event mẫu

```json
{
  "eventType": "public_release_approved",
  "reviewRef": "PUBREV-2026-021",
  "artifactRef": "public-course-catalog-v5",
  "purposeRef": "learner_course_discovery",
  "approvalVersion": 2,
  "targetChannelRef": "public-course-catalog",
  "result": "APPROVED",
  "auditTime": "2026-11-30T08:00:00Z"
}
```

Đây là dữ liệu minh họa. Audit nên có nguồn danh tính người phê duyệt, policy/version và bằng chứng hành động phù hợp, nhưng **không cần sao chép file nguồn hoặc nội dung email/giấy tờ** vào bản ghi event. Tham chiếu tới tài sản vẫn có thể liên kết dữ liệu nhạy cảm và cần phân quyền.

### 18.2. Không ghi signed URL vào log

Ví dụ thông báo lỗi không nên chứa toàn URL có token hoặc query signature. Ưu tiên ghi:

- `artifact_ref`.
- `delivery_action`.
- `request_ref`.
- `expiry_class` hoặc thời hạn dưới dạng metadata nếu cần.
- Kết quả policy và lỗi dạng mã.

Không tự ghi header Authorization, cookie, session ID hoặc toàn HTTP query string vào APM để chứng minh đã có request tải.

### 18.3. Đảm bảo integrity của audit

Kết quả review và thao tác public là quyết định có hậu quả. Cần quản trị:

- Người nào được tạo/sửa/phê duyệt review.
- Chống thay đổi trái phép bản ghi approval.
- Truy vết phiên bản policy và artifact.
- Ghi lúc publish, download (khi mục đích cần), revoke và thay quyền.
- Truy cập log/audit theo vai trò và retention.

Audit là bằng chứng hỗ trợ điều tra, **không thay thế kiểm tra effective access**: một dòng “publication revoked” không chứng minh CDN/cache đã ngừng phục vụ file ở mọi nơi.

## 19. Retention, thu hồi, xóa và giới hạn quyền kiểm soát

### 19.1. Phân biệt các thời hạn

| Thời hạn | Ý nghĩa |
| --- | --- |
| **Purpose validity** | Mục đích công bố còn tồn tại không? |
| **Approval validity** | Quyết định phê duyệt còn áp dụng cho version/audience này không? |
| **Link/credential expiry** | Link hoặc token có còn dùng được không? |
| **Origin artifact retention** | File lưu ở origin đến khi nào? |
| **CDN/cache lifetime** | Bản sao cache còn có thể được phục vụ không? |
| **Search/index lifetime** | Chỉ mục hoặc trích đoạn còn hiển thị không? |
| **Recipient copy retention** | Bản đã tải/chia sẻ lại do bên nhận giữ bao lâu? |

Các mốc khác nhau. **Link hết hạn không làm biến mất file đã tải**, và xóa object tại origin không bảo đảm bản sao ở mọi nơi đã biến mất.

### 19.2. Unpublish là một quy trình, không chỉ một nút

1. Xác định artifact/version/source và tất cả entrypoints có thể theo dõi.
2. Dừng phát link/đường công khai mới.
3. Thu hồi hoặc hạn chế quyền tại origin/gateway.
4. Invalidate/purge CDN/preview/index theo khả năng và quy trình.
5. Xử lý artifact, lịch sử version, backup và bản sao nội bộ theo retention.
6. Xác minh từ các đường được phép rằng nội dung không còn public.
7. Đánh giá bản ngoài hệ thống, search snippet và việc thông báo bên nhận khi cần.
8. Lưu kết quả **đã xác minh** và giới hạn còn lại.

Không hứa “gỡ hoàn toàn khỏi internet” trong mọi tình huống. Một số người đã tải/chụp ảnh hoặc hệ thống khác lưu bản riêng nằm ngoài khả năng kỹ thuật thu hồi tức thời.

### 19.3. Backup/restore có thể tái lộ

Backup cũ có thể khôi phục:

- Public ACL đã bị thu hồi.
- Object bị gỡ hoặc bản chưa được redact.
- Phiên bản CMS chưa qua review.
- Cấu hình CDN/origin cũ.

Sau restore, phải đối chiếu các quyết định phê duyệt, thay nhãn, revoke và xóa **xảy ra sau snapshot**. Không cho artifact chưa xác minh tự phát hành từ restore; có thể dùng môi trường cách ly để kiểm tra trước khi mở đường công khai.

## 20. Ứng phó khi phát hiện dữ liệu bị công khai ngoài ý muốn

### 20.1. Quy trình ưu tiên

**Public exposure sai** có thể là sự cố cần xử lý nhanh vì phạm vi người xem không xác định được đầy đủ. Quy trình mẫu:

```mermaid
flowchart TD
    DETECT["Phát hiện nghi vấn exposure"]
    CONTAIN["Ngăn phát tán thêm: restrict/revoke/disable path"]
    EVIDENCE["Bảo toàn chứng cứ tối thiểu và timeline"]
    SCOPE["Xác định asset, fields, version, access paths, recipients"]
    IMPACT["Đánh giá tác động, nghĩa vụ và mức xác minh"]
    CLEAN["Xử lý origin, CDN, search, exports, backups khi có thể"]
    TEST["Kiểm thử quyền thực tế và hồi quy"]
    LESSON["Root cause, policy/CI change, evidence closure"]
    DETECT --> CONTAIN --> EVIDENCE --> SCOPE --> IMPACT --> CLEAN --> TEST --> LESSON
```

Trong thực tế, containment và bảo toàn chứng cứ có thể tiến hành song song; không để nhu cầu điều tra trì hoãn việc giảm phát tán dữ liệu đang lộ.

### 20.2. Tình huống A — bảng điểm bị mở bằng share link

Một nhân viên tạo link `anyone_with_link` cho `grades.xlsx`. Các bước:

1. Thu hồi/hạn chế link trong khả năng được cấp và dừng gửi thêm.
2. Xác định tài sản, nội dung, học viên bị ảnh hưởng, metadata, link type, thời gian mở.
3. Kiểm tra lượt truy cập/tải đã quan sát và các nơi đã gửi link.
4. Xác minh quyền nguồn, preview, version, cache, bản export và người nhận.
5. Đánh giá nghĩa vụ liên quan và phương án hỗ trợ/ thông báo khi cần.
6. Sửa cơ chế chia sẻ: chỉ gửi bản cần thiết qua recipient-specific path.
7. Regression test cấu hình default và UI microcopy.

**Có URL công khai không chứng minh dữ liệu đã bị tải**, nhưng **không có log tải cũng không chứng minh chắc chắn chưa ai xem**. Cần ghi rõ thông tin quan sát được và phần chưa thể xác minh.

### 20.3. Tình huống B — secret nằm trong public repository

Một tệp ví dụ Spring Boot trên repository công khai chứa credential:

- Ngừng dùng credential, đánh giá thu hồi/rotation và ảnh hưởng theo quy trình.
- Loại secret khỏi nguồn hiện tại và đánh giá lịch sử/bản sao.
- Xem log truy cập hoặc hành động nghi vấn khi hợp lệ, tránh in lại secret trong ticket.
- Dùng secret manager/biến môi trường được quản trị theo cách phù hợp.
- Thêm secret scanning và pre-commit/CI checks, đồng thời review ví dụ code.

Xóa một commit hoặc đổi repository visibility **không thể bảo đảm mọi bản clone ngoài tổ chức biến mất**.

### 20.4. Tình huống C — CDN trả phản hồi của tài khoản khác

Một private endpoint `/api/learners/me` bị cache như tài nguyên public do cache key không xét danh tính. Người dùng A nhận nội dung của B.

Ứng phó:

1. Hạn chế hoặc tắt cache sai, tránh tiếp tục trả dữ liệu cá nhân.
2. Đối chiếu route, cache key, response headers và các đối tượng có thể bị ảnh hưởng.
3. Purge các bản sao edge phù hợp và kiểm tra origin/auth.
4. Dùng request canary/identities thử để xác minh ngăn cache lẫn tenant/user.
5. Đánh giá sự kiện truy cập/ảnh hưởng và nghĩa vụ xử lý.
6. Thiết kế test phát hiện hành vi cache tương tự cho các private route.

Sửa `Cache-Control` một chỗ nhưng vẫn để rule edge ghi đè sai có thể không khắc phục được. Cần đo **kết quả thực tế** trên đường phân phối.

### 20.5. Tình huống D — báo cáo aggregate suy luận được dữ liệu cá nhân

Một báo cáo công khai theo từng lớp và tháng cho thấy lớp chỉ một học viên có trạng thái “không hoàn thành”. Dù không có email, công chúng biết người duy nhất của lớp.

Giải pháp phải đánh giá **độ hạt, kết hợp nguồn, quyền phát hành và cách sửa báo cáo**, không chỉ chạy thêm scanner tìm PII. Có thể gộp nhóm hoặc chuyển báo cáo chi tiết tới đối tác được ủy quyền.

## 21. Case study xuyên suốt: phát hành catalog và báo cáo đào tạo

### 21.1. Bối cảnh

Hệ thống học tập có:

- `course_catalog`: tên khóa, mô tả, lịch, phí, draft notes và kế hoạch nội bộ.
- `learner_profiles`: ID, email, số điện thoại, trạng thái tài khoản.
- `assessment_results`: khóa, học viên, điểm, thời điểm hoàn thành.
- `verification_documents`: giấy tờ xác minh và chứng chỉ.
- `support_tickets`: nội dung hỗ trợ có thể chứa thông tin cá nhân.
- `content_assets`: PDF, video, slide, file Office.

Người truy cập cần **catalog tuyển sinh**; một nhà kiểm định cần **số liệu hoàn thành**; học viên cần **xem chứng chỉ của chính họ**. Ba nhu cầu này không thể dùng cùng một cơ chế “public folder”.

### 21.2. Quyết định chia sẻ

| Nhu cầu | Audience | Cách cấp dữ liệu phù hợp |
| --- | --- | --- |
| Catalog khóa học | Công chúng | Public DTO/file được duyệt chỉ chứa nội dung tuyển sinh |
| Báo cáo hoàn thành cho nhà kiểm định | Đối tác cụ thể | Bản tổng hợp hạn chế, kênh theo recipient và thỏa thuận |
| Chứng chỉ của học viên | Học viên được xác thực | Self-service endpoint theo ownership, không mặc định public |
| Giáo trình phát hành | Công chúng nếu owner phê duyệt | Bản PDF/video sạch metadata/đính kèm phù hợp |
| Log lỗi kỹ thuật cho hỗ trợ | Nhóm hỗ trợ được giao | Event metadata tối thiểu, không public |
| Dữ liệu test hệ thống | Developer/test automation có quyền | Synthetic fixtures, không đưa production vào public staging |

### 21.3. Pipeline phát catalog

**Bước 1 — Contract:** chỉ `course_slug`, `public_title`, `summary`, `public_schedule`, `listed_fee` và `registration_status`.

**Bước 2 — Row scope:** chỉ khóa đã được owner cho phép tuyển sinh và đang trong cửa sổ công bố; không bao gồm draft hoặc khóa chỉ dành cho nhóm nội bộ.

**Bước 3 — Transform:** tạo JSON hoặc trang tĩnh riêng. Không join bảng học viên hay hỗ trợ.

**Bước 4 — Content review:** xác minh mô tả, link và media. Không trỏ tới tài liệu lưu trong private bucket nếu không có luồng cấp quyền.

**Bước 5 — Publish:** đưa artifact cụ thể lên vùng phát hành, chỉ quyền public read; quyền sửa thuộc publisher có thẩm quyền.

**Bước 6 — Verify:** request ẩn danh nhận đúng output, private origin/endpoint không mở, CDN trả đúng bản.

**Bước 7 — Lifecycle:** khi khóa ngừng tuyển sinh, xem có cần ẩn khỏi catalog, giữ trang thông tin cũ hoặc redirect theo mục đích/retention được duyệt.

### 21.4. Pipeline số liệu hoàn thành

Nhà kiểm định cần số hoàn thành theo khóa/kỳ. Định hướng query:

```sql
SELECT r.course_id,
       COUNT(DISTINCT r.learner_id) AS completed_count
FROM assessment_results AS r
WHERE r.tenant_id = :verified_tenant_id
  AND r.term_id = :approved_term_id
  AND r.course_id IN (:server_authorized_course_ids)
  AND r.completed = TRUE
  AND r.finalized = TRUE
GROUP BY r.course_id;
```

`learner_id` cần cho phép đếm người duy nhất nhưng không có trong output. Query không lấy email hoặc giấy tờ. Sau tính toán, đánh giá rủi ro nhóm nhỏ và yêu cầu công bố. **Không cho kết quả này lên public web chỉ vì không chứa tên người**; nhu cầu thực tế chỉ là gửi cho đối tác cụ thể.

### 21.5. Tình huống chứng chỉ có URL kiểm tra

Nền tảng muốn cho doanh nghiệp kiểm tra tính xác thực của chứng chỉ qua QR code. Không có nghĩa `/certificate/{id}` phải trả hồ sơ cá nhân đầy đủ.

Một phương án có thể là **cổng xác minh chỉ trả những thuộc tính thật sự cần và đã được phép tiết lộ**, với kiểm soát chống enumeration và đánh giá khả năng liên kết. Tùy mục đích, cổng có thể xác thực bên kiểm tra, dùng token/consent theo luồng được thiết kế hoặc chỉ trả trạng thái xác thực giới hạn; **QR khó đoán không tự là quyền**.

### 21.6. Khi một bản giáo trình bị thay đổi sau duyệt

Phiên bản `v2` được duyệt public; nhóm biên soạn tạo `v3` có speaker note trích phản hồi riêng của một học viên. Nếu hệ thống dùng chung URL và tự thay file, approval của `v2` không còn phù hợp.

Review phải kiểm tra version binding, tách draft khỏi vùng public, xuất bản `v3` sau khi loại nội dung riêng, làm mới CDN/preview và giữ audit/rollback. **Không thay đổi nhãn của toàn kho giáo trình** chỉ vì một bản tài liệu đã được phép công khai.

## 22. Câu hỏi thường gặp

**Q1. Nếu file ở bucket private nhưng có signed URL thì có public không?**

Không nhất thiết là “anonymous public object”. Tuy nhiên người giữ signed URL có thể tải trong phạm vi token, vì vậy phải đánh giá **ai nhận URL, khả năng chuyển tiếp, hạn, nội dung và quyền thực tế**. Không gắn nhãn `PUBLIC` chỉ vì tạo được URL.

**Q2. Nếu tệp không được Google index, có an toàn chưa?**

Chưa. Người biết URL vẫn có thể truy cập nếu origin cho phép. Indexing và authorization là hai lớp khác nhau.

**Q3. Nếu đã mã hóa HTTPS và mã hóa ở storage, có thể cho mọi người xem được không?**

Không. Mã hóa bảo vệ đường truyền/lưu trữ trong một số điều kiện; nó không thay quyết định **người nào được nhận nội dung gì**.

**Q4. Nếu xóa PII khỏi CSV và giữ ID dạng hash thì file có thể public?**

Không mặc nhiên. Hash có thể liên kết hoặc dò; dữ liệu dẫn xuất có thể suy luận từ nguồn khác. Phải đánh giá nội dung cuối và mục đích.

**Q5. Nếu một file đã được owner phê duyệt, các version mới có được public tự động?**

Chỉ khi workflow có chính sách rõ, bảo đảm mọi thay đổi qua kiểm soát phù hợp. Không lấy approval của version cũ làm giấy phép mở mọi nội dung mới.

**Q6. Nếu API cần đăng nhập nhưng có thể gọi từ internet, đó là exposure không?**

Có bề mặt truy cập qua internet, nhưng không đồng nghĩa dữ liệu public. Cần kiểm thử authentication, authorization, object scope, field scope và đường bypass.

**Q7. Nếu không cho listing bucket, có ngăn người biết object URL tải không?**

Không nhất thiết. Quyền listing và đọc object là các hành động khác nhau.

**Q8. Nếu CDN đã được purge, đã thu hồi hoàn toàn chưa?**

Chưa thể khẳng định. Cần kiểm tra origin, các edge, browser/proxy caches, index, link và bản đã tải trong phạm vi thực tế.

**Q9. Nếu báo cáo tổng hợp không có tên/email thì không cần review?**

Vẫn cần khi nhóm nhỏ hoặc nguồn công khai khác có thể giúp suy luận, và cần xem nghĩa vụ hợp đồng hay điều kiện phát hành.

**Q10. Có nên dùng AI để quét mọi dữ liệu trước public không?**

Có thể dùng detector được phê duyệt để hỗ trợ, nhưng nó có thể bỏ sót dữ liệu, nhất là ảnh/đính kèm/ngữ cảnh. Đưa dữ liệu vào công cụ AI cũng là một luồng xử lý/chia sẻ cần được quản trị. Không tự gửi hồ sơ nhạy cảm sang dịch vụ chưa được phép.

**Q11. Nếu phát hiện một link public nhầm, có nên ngay lập tức xóa toàn bộ chứng cứ không?**

Không. Cần ưu tiên giảm phát tán, đồng thời bảo toàn bằng chứng cần thiết trong phạm vi được phép để xác định ảnh hưởng, không nhân bản dữ liệu thô sang nơi không bảo vệ.

**Q12. Nếu website cần công khai thông tin cho mọi người, minimization có làm khó chức năng không?**

Minimization đúng làm rõ dữ liệu **đủ và cần cho công chúng**, giúp kênh phát hành ổn định và giảm việc vô tình gộp nội dung nội bộ với bản công khai. Nó không yêu cầu cấm xuất bản thông tin vốn được phép.

## 23. Bài tập thực hành

Một trung tâm đào tạo dùng Spring Boot, object storage, CDN, dashboard BI, hệ thống tìm kiếm và kho Git. Người dùng đề nghị:

1. Đăng catalog khóa học từ một spreadsheet có sheet ẩn ghi thông tin học viên.
2. Công bố PDF giáo trình với comment và speaker notes của giảng viên.
3. Gửi báo cáo hoàn thành theo khóa/kỳ cho một nhà kiểm định qua link.
4. Phát hành QR để bên tuyển dụng kiểm tra chứng chỉ.
5. Mở endpoint `GET /public/learners/{id}` để “tiện hỗ trợ”.
6. Đưa một bản sao database production vào bucket staging để demo.
7. Cho công chúng xem thống kê lớp chỉ một học viên.
8. Public một repository có screenshot và ví dụ cấu hình app.
9. Sử dụng CDN cache cả `/api/courses` và `/api/learners/me`.
10. Hạ quyền một file đã lộ nhưng vẫn còn preview/search snippet.

### Yêu cầu

1. Xác định **business purpose**, audience, action và thời hạn cho từng đề nghị.
2. Chỉ rõ những trường hoặc tài liệu nào **không cần công khai**.
3. Phân biệt các tình huống nên **public**, **chia sẻ hạn chế**, **tạo bản dẫn xuất**, **cần review** hoặc **từ chối/contain**.
4. Lập bảng inventory của website, API, bucket, CDN, repo, search, backup và file export.
5. Thiết kế contract JSON/schema cho public catalog với default deny field mới.
6. Đề xuất quy trình làm sạch metadata/comment/hidden sheet trước phát hành.
7. Nêu lý do signed URL không đảm bảo chỉ người được chỉ định sử dụng.
8. Giải thích vì sao không dùng `robots.txt` làm cơ chế chống lộ.
9. Viết ba ca kiểm thử public access cho actor ẩn danh, user không thuộc scope và user được phép.
10. Viết một ca test thay object ID hoặc field selection để tìm lỗi BOLA/BOPLA theo quyền đã được phép kiểm thử.
11. Thiết kế cách phát hành PDF `v3` mà không dùng nhầm approval của `v2`.
12. Xây checklist CDN cache tránh trả private learner data.
13. Phân tích rủi ro suy luận từ thống kê lớp một học viên và đề xuất biến đổi.
14. Nêu quy trình đóng public link và các nơi cần tìm bản sao.
15. Giải thích khác nhau giữa “URL còn truy cập được”, “đã có lượt xem” và “đã tải xuống”.
16. Thiết kế audit event không ghi PII, secret hoặc token link.
17. Đề xuất KPI đo chênh lệch giữa **registry phê duyệt** và **exposure thực tế**.
18. Trình bày quy trình xử lý credential vô tình nằm trong public repository.
19. Nêu quy trình review khi thay schema API hoặc bật CDN mới.
20. Tạo kế hoạch test regression ngăn dữ liệu production bị public từ môi trường staging.

### Hướng đối chiếu

| Tình huống | Kết luận cần có |
| --- | --- |
| Catalog có sheet ẩn | Không public spreadsheet gốc; tạo bản tối thiểu đã kiểm tra |
| PDF có comment | Redaction/loại metadata và xác minh file cuối đúng version |
| Báo cáo cho một đối tác | Cân nhắc cổng recipient-specific thay public link |
| QR xác minh chứng chỉ | Chỉ trả thuộc tính tối thiểu, cân nhắc enumeration và quyền người tra |
| Public endpoint học viên | Không tự công khai hồ sơ vì nhu cầu hỗ trợ |
| Staging chứa production | Giữ hạn chế/contain; thay bằng synthetic data và kiểm tra quyền |
| Báo cáo nhóm một người | Cần đánh giá suy luận; aggregate/suppress hoặc thu hẹp audience |
| Repository có screenshot/config | Kiểm tra secret, PII và history; xử lý credential nếu đã lộ |
| CDN cache private endpoint | Sai ranh giới; fix cache behavior và kiểm thử chéo người dùng |
| Preview còn nội dung | Unpublish không chỉ xóa origin; review preview/index/bản sao |

Một đáp án tốt phải giải thích **vì sao có thể hoặc không thể public** theo nhu cầu cụ thể, không chỉ liệt kê nhãn. Với nội dung nhạy cảm chưa biết đủ, mặc định không tự mở quyền; với nội dung đã được phép phát hành, chứng minh đúng schema/version và đường truy cập thực tế.

## 24. Checklist Public exposure review

### Trước khi phát hành

- [ ] Đã xác định purpose công khai, owner, audience và action cần.
- [ ] Đã cân nhắc kênh chia sẻ hạn chế thay public khi audience nhỏ.
- [ ] Có object ID/source/version và kiểm tra nhãn/category.
- [ ] Bản nguồn và artifact công khai được phân biệt.
- [ ] Đã chọn tối thiểu rows/fields/pages cần công khai.
- [ ] Đã rà soát data category gồm PII, secret, hợp đồng và dữ liệu bên thứ ba.
- [ ] Không dùng toàn entity, `SELECT *` hoặc file gốc chứa dữ liệu dư.
- [ ] Redaction/masking/aggregation được kiểm tra trên output thật.
- [ ] Đã kiểm tra nhóm nhỏ và nguy cơ suy luận nếu xuất số liệu.
- [ ] Đã kiểm tra hidden sheets, comment, notes, attachment, EXIF, text layer và metadata.
- [ ] Scanner không đọc được hết thì không coi là “không có vấn đề”.
- [ ] Có approval đúng người, đúng version, channel và thời hạn.
- [ ] Có cấu hình origin/CDN/API/storage theo default deny ngoài vùng public đã duyệt.
- [ ] Đã xét URL ký, share link, quyền list/read, index và preview.
- [ ] Có rollback/containment path và kế hoạch kiểm thử sau phát hành.

### Sau phát hành và trong vận hành

- [ ] Anonymous test nhận đúng artifact public, không đọc được nguồn private.
- [ ] Authenticated user không tự thấy mọi resource của tenant khác.
- [ ] API/GraphQL không trả field/nested object ngoài contract.
- [ ] CDN cache đúng audience, version và không rò private response.
- [ ] Tệp tải thật không chứa dữ liệu bị cấm hoặc bản cũ.
- [ ] Log/Audit không chứa signed token, cookie, password hoặc bản raw data.
- [ ] Có registry owner/purpose/label/version/entrypoints của public asset.
- [ ] Theo dõi drift của resource policies, share links, API schema và search index.
- [ ] Có review trigger khi asset, owner, policy, label hoặc vendor đổi.
- [ ] Có lifecycle cho link, origin, CDN cache, preview, search, backup và bản dẫn xuất.
- [ ] Có quy trình thu hồi và lưu bằng chứng trạng thái thực tế.
- [ ] Có ca thử dữ liệu canary và quyền sau đổi version/restore.
- [ ] Khi phát hiện public nhầm, ưu tiên containment và assessment, không chỉ xóa UI link.
- [ ] Báo cáo rõ điều đã xác minh và giới hạn không thể thu hồi ở bên nhận.

## 25. Ghi nhớ

**Public exposure review là đánh giá sự khác biệt giữa nội dung *được phép công khai* và nội dung *thực sự có thể bị tiếp cận công khai*.** Nhãn `PUBLIC` chỉ có ý nghĩa khi được gắn cho đúng dữ liệu, đúng phiên bản và mục đích; một đường URL hoạt động không phải bằng chứng phê duyệt, và việc xóa URL khỏi giao diện không bảo đảm mọi bản sao đã biến mất.

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, quy trình là **inventory và classification → purpose/audience/action → tạo public derivative tối thiểu → kiểm tra field, nội dung ẩn, metadata và suy luận → phê duyệt theo phiên bản → thực thi quyền trên API/storage/CDN → kiểm thử actual exposure → theo dõi drift, retention, thu hồi và xử lý bản sao**.

Mục tiêu không phải ngăn mọi hoạt động xuất bản, mà là **công bố đúng thông tin cần thiết với đúng audience và quyền, trong khi giữ các phần không cần thiết ngoài bề mặt công khai**.

**Tài liệu tham khảo định hướng:** OWASP Authorization Cheat Sheet, OWASP API Security Top 10 (Broken Object Level Authorization, Broken Object Property Level Authorization, Security Misconfiguration), OWASP Logging Cheat Sheet; NIST Privacy Framework về data minimization và quản trị rủi ro; NIST SP 800-53 về access control, audit và bảo vệ thông tin; tài liệu chính thức của nền tảng object storage, CDN, CMS, search và signed URL đang triển khai để xác minh semantics thực tế. Các ma trận, YAML/JSON, SQL, Java và sơ đồ chỉ phục vụ học tập, cần đối chiếu chính sách, hợp đồng, công nghệ và nghĩa vụ áp dụng.
