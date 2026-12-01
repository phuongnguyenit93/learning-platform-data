# Duy trì tài liệu, ví dụ và thông tin liên hệ có chủ sở hữu

Internal Developer Platform (IDP) chỉ hữu ích khi developer có thể tự tìm được hướng dẫn đáng tin cậy, làm theo ví dụ thành công và biết liên hệ đúng nhóm khi gặp vấn đề. Một trang tài liệu không có owner, ví dụ không còn chạy được hoặc thông tin liên hệ trỏ tới người đã chuyển nhóm có thể khiến golden path thất bại dù hệ thống nền tảng vẫn hoạt động bình thường.

Tài liệu, ví dụ và thông tin liên hệ cần được quản lý như một phần của sản phẩm nền tảng. Mỗi nội dung phải có chủ sở hữu chịu trách nhiệm về tính chính xác, người rà soát phù hợp, thời điểm kiểm tra lại và kênh hỗ trợ ổn định. Khi service, API, template, policy hoặc team thay đổi, nội dung liên quan cần được cập nhật cùng thay đổi kỹ thuật.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, việc này đặc biệt quan trọng vì platform engineering cung cấp các capability dùng chung cho nhiều nhóm: service catalog, template, self-service API, provisioning, deployment, identity, secrets, observability và vận hành. Bài học này trình bày cách xác định owner, chuẩn hóa metadata, duy trì ví dụ có thể chạy, công bố thông tin liên hệ bền vững, tự động kiểm tra độ mới và quản lý vòng đời tài liệu.

## 1. Vì sao tài liệu cần có chủ sở hữu?

Tài liệu không có owner thường lỗi thời theo cách âm thầm. Một API có thể đổi endpoint, template chuyển sang runtime mới, quy trình cấp quyền thay đổi hoặc support channel được thay thế nhưng hướng dẫn cũ vẫn xuất hiện trong kết quả tìm kiếm. Developer làm theo hướng dẫn sai rồi phải tự tìm cách sửa hoặc mở ticket.

Các vấn đề thường gặp:

- Không rõ ai chịu trách nhiệm khi một trang hướng dẫn sai.
- Ví dụ dùng phiên bản dependency hoặc CLI đã ngừng hỗ trợ.
- Lệnh trong README không còn khớp với script trong template.
- Runbook ghi sai tên dashboard, alert hoặc bước rollback.
- Trang service catalog không nêu team owner hoặc kênh hỗ trợ hiện hành.
- Tài liệu onboarding dẫn tới nhóm chat đã đóng hoặc cá nhân không còn phụ trách.
- Hai trang mô tả cùng một quy trình nhưng nội dung mâu thuẫn.
- Không ai biết trang nào là nguồn có thẩm quyền.

Owner tạo ra trách nhiệm rõ ràng. Review date và automation giúp phát hiện nội dung có nguy cơ lỗi thời. Ví dụ chạy được giúp xác minh tài liệu phản ánh hành vi thật của hệ thống. Kênh liên hệ ổn định giúp developer nhận được hỗ trợ ngay cả khi nhân sự thay đổi.

## 2. Xác định phạm vi nội dung cần quản lý

Không chỉ trang hướng dẫn mới cần owner. Mọi nội dung mà developer hoặc operator dựa vào để sử dụng và vận hành IDP đều cần ownership.

| Loại nội dung | Ví dụ | Điều cần duy trì |
|---|---|---|
| Concept/how-to | Cách tạo service, chọn template, cấp database | Quy trình, điều kiện tiên quyết và kết quả mong đợi |
| API reference | Endpoint, schema, authentication, error code | Khớp API version và contract hiện hành |
| Template documentation | Biến đầu vào, giá trị mặc định, cấu trúc repository | Khớp template version được hỗ trợ |
| Runnable example | Sample app, script, manifest, Terraform module | Cài đặt, test và build được trong môi trường công bố |
| Runbook | Xử lý queue stuck, rollback deployment, rotate secret | Trigger, bước xử lý, quyền cần thiết và escalation |
| Architecture/design | Sơ đồ hệ thống, dependency, trust boundary | Phản ánh kiến trúc đã triển khai và quyết định hiện hành |
| Policy/process | Quota, allowlist, exception, approval | Rule, owner, phạm vi và ngày hiệu lực |
| Service catalog entry | Mô tả capability, owner, tier, support path | Metadata và trạng thái dịch vụ |
| Contact information | Team alias, support portal, on-call route | Kênh đang hoạt động và kỳ vọng phản hồi |
| Troubleshooting/FAQ | Lỗi thường gặp, cách chẩn đoán | Triệu chứng, nguyên nhân và cách xác minh |
| Release/migration note | Thay đổi API, template, runtime | Phiên bản ảnh hưởng và hướng dẫn chuyển đổi |

### 2.1. Tài liệu cho developer và tài liệu vận hành

Tài liệu developer hướng dẫn cách sử dụng capability, hiểu giới hạn và hoàn thành công việc. Tài liệu vận hành hướng dẫn platform owner hoặc on-call theo dõi, xử lý, khôi phục và chuyển cấp sự cố. Hai loại có thể liên kết nhưng cần xác định audience và quyền truy cập rõ ràng.

### 2.2. Nội dung bên ngoài repository

Thông tin có thể nằm trong portal, service catalog, wiki, ticketing system hoặc knowledge base. Dù vị trí lưu khác nhau, ownership metadata vẫn cần được ghi nhận. Nếu một nội dung không thể đặt trong docs-as-code, cần có cơ chế review, versioning và audit tương đương.

## 3. Phân biệt các vai trò sở hữu

Một nội dung có thể có nhiều người tham gia nhưng cần một owner chính chịu trách nhiệm cuối cùng về tính chính xác và vòng đời.

| Vai trò | Trách nhiệm |
|---|---|
| Content owner | Chịu trách nhiệm nội dung đúng, đầy đủ, có owner và được review đúng hạn |
| Service/capability owner | Xác nhận hành vi kỹ thuật, giới hạn, SLO và dependency được mô tả đúng |
| Technical reviewer | Rà soát lệnh, cấu hình, API, security và tính khả thi |
| Documentation maintainer | Quản lý cấu trúc, style, navigation, link và công cụ docs |
| Support/contact owner | Duy trì kênh hỗ trợ, escalation path và kỳ vọng phản hồi |
| Approver | Phê duyệt nội dung có rủi ro cao như production runbook hoặc security policy |
| Publisher | Đưa nội dung đã duyệt lên portal hoặc phát hành version |
| Consumer | Developer/operator sử dụng và phản hồi khi nội dung sai hoặc khó hiểu |

Với nội dung nhỏ, một team có thể kiêm nhiều vai trò. Với runbook production hoặc tài liệu security quan trọng, nên có review độc lập từ service owner và nhóm chuyên môn.

### 3.1. Owner là team hoặc role bền vững

Nên gán ownership cho một team hoặc role có khả năng tiếp tục tồn tại qua thay đổi nhân sự. Có thể ghi người chịu trách nhiệm hiện tại như contact bổ sung, nhưng không nên chỉ dùng email cá nhân làm owner duy nhất.

### 3.2. Một owner chính cho mỗi tài liệu

Nếu có nhiều team cùng đóng góp, xác định một primary owner và các contributor/reviewer. Khi có tranh chấp về nội dung, primary owner điều phối quyết định và chịu trách nhiệm cập nhật.

### 3.3. Owner phải có quyền sửa

Không giao trách nhiệm cho một team nhưng không cấp quyền truy cập repository, portal hoặc quy trình phát hành. Ownership cần đi cùng quyền cập nhật và thời gian vận hành để thực hiện review.

## 4. Gắn tài liệu với service catalog và capability

Service catalog là điểm tra cứu phù hợp để liên kết capability với tài liệu và thông tin hỗ trợ. Một developer tìm thấy dịch vụ trong catalog nên biết:

- Dịch vụ giải quyết vấn đề gì và dành cho ai.
- Team nào sở hữu capability.
- Hướng dẫn bắt đầu nhanh và ví dụ mẫu ở đâu.
- API/template version nào đang được hỗ trợ.
- Trạng thái, SLO hoặc giới hạn quan trọng.
- Kênh hỗ trợ thường ngày và escalation khi có incident.
- Lần cuối nội dung được kiểm tra và ngày review tiếp theo.
- Nội dung nào là nguồn có thẩm quyền.

### 4.1. Liên kết bằng định danh ổn định

Dùng `service_id`, `capability_id`, `template_id` hoặc `api_id` để liên kết tài liệu với catalog. Tránh chỉ dựa vào tiêu đề hoặc URL có thể thay đổi. Khi một service đổi tên, liên kết theo ID giúp cập nhật navigation và tìm kiếm dễ hơn.

### 4.2. Phân biệt tài liệu capability và tài liệu service cụ thể

Một capability như provisioning database có thể dùng chung cho nhiều service. Tài liệu capability mô tả quy trình chuẩn; tài liệu service riêng mô tả cấu hình, dependency và vận hành của một ứng dụng. Nên liên kết thay vì sao chép nguyên nội dung để giảm nguy cơ hai bản lệch nhau.

### 4.3. Catalog không thay thế nội dung chi tiết

Catalog nên tóm tắt và điều hướng. Các hướng dẫn dài, runbook hoặc API reference cần nằm ở nơi hỗ trợ versioning và review tốt. Catalog hiển thị owner, trạng thái và đường dẫn tới nội dung có thẩm quyền.

## 5. Metadata tối thiểu cho một tài liệu

Mỗi trang cần metadata đủ để tìm owner, audience, phiên bản và thời điểm review. Có thể dùng front matter hoặc trường tương đương trong CMS.

| Trường | Mục đích |
|---|---|
| `doc_id` | Định danh ổn định của tài liệu |
| `title` | Tiêu đề dễ hiểu |
| `service_id` / `capability_id` | Liên kết với catalog |
| `owner_team` | Team chịu trách nhiệm chính |
| `technical_reviewer` | Role/team rà soát kỹ thuật |
| `support_channel` | Kênh hỗ trợ ổn định |
| `audience` | Developer, operator, security hoặc admin |
| `doc_type` | How-to, reference, runbook, example, policy |
| `criticality` | Mức ảnh hưởng nếu nội dung sai |
| `status` | Draft, active, deprecated, archived |
| `version_scope` | API/template/runtime version áp dụng |
| `last_reviewed_at` | Ngày review gần nhất |
| `next_review_at` | Hạn review tiếp theo |
| `review_interval_days` | Chu kỳ review đề xuất |
| `source_of_truth` | Nơi có thẩm quyền cho nội dung |

### 5.1. Ví dụ front matter

```yaml
---
doc_id: idp.database-provisioning.quickstart
title: Tạo database staging từ Internal Developer Platform
service_id: idp-database-provisioning
owner_team: platform-data-services
technical_reviewer: database-platform-owner
support_channel: "#help-platform-data"
audience:
  - developer
doc_type: how-to
criticality: standard
status: active
version_scope:
  idp_api: "v2"
  template: "database-client-3.x"
last_reviewed_at: "2026-11-20"
next_review_at: "2027-02-20"
review_interval_days: 90
source_of_truth: docs-as-code
---
```

Đây là ví dụ minh họa, không phải schema bắt buộc. Tên team và support channel cần trỏ tới nguồn hiện hành trong tổ chức. Không đưa token, mật khẩu hoặc thông tin cá nhân nhạy cảm vào metadata.

### 5.2. Metadata phải được xác thực

CI hoặc CMS nên kiểm tra các trường bắt buộc, owner hợp lệ, ngày tháng đúng định dạng, status nằm trong tập cho phép và liên kết tới service/capability tồn tại. Tài liệu thiếu owner không nên được phát hành như nội dung active.

### 5.3. Owner không còn tồn tại

Nếu team được giải thể hoặc đổi tên, ownership record cần được chuyển sang team kế nhiệm. Có thể dùng alias/ID team từ directory có thẩm quyền để phát hiện owner không hợp lệ.

## 6. Chuẩn hóa cấu trúc và chất lượng nội dung

Một tài liệu tốt cần giúp người đọc hoàn thành một nhiệm vụ cụ thể và biết khi nào cần dừng hoặc chuyển cấp.

Với hướng dẫn thực hành, nên có:

1. Mục đích và kết quả mong đợi.
2. Đối tượng và điều kiện tiên quyết.
3. Quyền hoặc entitlement cần có.
4. Phiên bản tool/runtime/template được hỗ trợ.
5. Các bước thực hiện theo thứ tự.
6. Ví dụ đầu vào và kết quả đầu ra.
7. Cách xác minh thành công.
8. Lỗi thường gặp và cách khắc phục.
9. Giới hạn, chi phí hoặc rủi ro cần biết.
10. Owner, support channel và ngày review.

Với runbook, cần bổ sung trigger, severity, impact, dashboard, lệnh chẩn đoán, bước containment, recovery, rollback, điều kiện kết thúc và escalation. Với API reference, cần schema, authentication, error semantics, rate limit, versioning và ví dụ request/response.

### 6.1. Viết theo tác vụ người dùng

Tiêu đề nên mô tả việc người dùng muốn làm, ví dụ “Tạo môi trường staging” thay vì “Thông tin provisioning”. Mỗi trang nên tập trung vào một mục tiêu chính và liên kết sang nội dung liên quan.

### 6.2. Phân biệt yêu cầu bắt buộc và gợi ý

Dùng ngôn ngữ rõ ràng để phân biệt bước bắt buộc, lựa chọn tùy chọn và khuyến nghị. Nếu một bước cần approval hoặc có thể gây chi phí, nêu rõ điều kiện và tác động trước khi người đọc thực hiện.

### 6.3. Giữ nội dung có thể tìm kiếm

Dùng thuật ngữ nhất quán với portal, API và service catalog. Đưa tên capability, service ID hoặc error code vào nơi phù hợp để người dùng tìm được từ nhiều điểm vào.

## 7. Duy trì ví dụ có thể chạy

Ví dụ là một phần quan trọng của tài liệu kỹ thuật. Một đoạn YAML, lệnh CLI hoặc repository mẫu có thể được sao chép trực tiếp vào công việc thật. Vì vậy, ví dụ cần có owner và được kiểm thử như code.

### 7.1. Ví dụ phải gắn với phiên bản

Ghi rõ phiên bản CLI, API, SDK, runtime, template hoặc provider mà ví dụ hỗ trợ. Nếu dùng endpoint `v2`, không để người đọc hiểu nhầm ví dụ tương thích với `v1`.

### 7.2. Dữ liệu ví dụ phải an toàn

Dùng tên resource giả, domain mẫu và credential placeholder. Không dùng dữ liệu production, token thật, private key hoặc ID có thể cấp quyền. Nếu ví dụ cần secret, hướng dẫn lấy từ secret manager bằng identity phù hợp.

### 7.3. Ví dụ phải có thể tái lập

Nêu điều kiện môi trường, dependency và lệnh chính xác. Pin dependency hoặc cung cấp lockfile khi cần. Nếu ví dụ phụ thuộc sandbox bên ngoài, ghi rõ giới hạn và cách reset.

### 7.4. Chạy ví dụ trong CI

Có thể đặt ví dụ trong thư mục riêng và tạo pipeline:

- Kiểm tra cú pháp YAML/JSON/HCL.
- Chạy formatter và linter.
- Cài dependency theo lockfile.
- Chạy unit hoặc integration test.
- Validate API request/response với mock hoặc sandbox.
- Build sample project.
- Chạy smoke test nếu có runtime.
- Kiểm tra không có secret hoặc tài nguyên production.

### 7.5. Đánh dấu ví dụ không thể chạy tự động

Một số ví dụ mô tả thao tác đặc quyền hoặc cần môi trường không thể dựng trong CI. Cần ghi rõ lý do, owner xác nhận và cách review thủ công. Không để ví dụ không được kiểm thử trông giống như đã được CI xác minh.

## 8. Quản lý ví dụ mẫu và sample repository

Sample repository thường được dùng làm điểm bắt đầu cho developer hoặc làm bằng chứng cho một tutorial.

Một sample nên có:

- Owner team và contact channel.
- Template/runtime/API version tương thích.
- README với prerequisite và lệnh chạy.
- Lockfile hoặc dependency pinning.
- Test và build script.
- Security defaults phù hợp.
- Sample data giả và không nhạy cảm.
- CI kiểm tra định kỳ.
- Release tag hoặc commit reference được tài liệu trỏ tới.
- Hướng dẫn cleanup và reset môi trường.

### 8.1. Sample là sản phẩm được duy trì

Nếu sample không còn được hỗ trợ, hãy đánh dấu deprecated và chỉ tới sample thay thế. Không để một repository mẫu cũ tiếp tục đứng đầu kết quả tìm kiếm mà không có cảnh báo.

### 8.2. Không copy nội dung mà không có nguồn

Nếu nhiều tutorial dùng chung một đoạn cấu hình, nên tham chiếu snippet hoặc package có version. Nếu phải copy để đảm bảo người đọc có đủ ngữ cảnh, cần có test phát hiện các bản sao bị lệch hoặc quy trình cập nhật đồng bộ.

## 9. Duy trì thông tin liên hệ ổn định

Developer cần biết liên hệ ai khi gặp câu hỏi thường ngày, yêu cầu truy cập, lỗi provisioning hoặc sự cố production. Thông tin liên hệ nên trỏ tới team hoặc role có thể thay người mà không phải sửa mọi trang.

Thông tin liên hệ nên phân biệt:

| Loại liên hệ | Mục đích | Ví dụ |
|---|---|---|
| General support | Câu hỏi sử dụng, onboarding và troubleshooting | Portal support form hoặc team channel |
| Service owner | Quyết định về capability, roadmap và giới hạn | Service catalog owner team |
| Operational/on-call | Sự cố đang ảnh hưởng dịch vụ | On-call routing qua incident system |
| Security reporting | Lỗ hổng hoặc sự cố bảo mật | Security incident intake |
| Access request | Xin quyền theo quy trình | IAM/access workflow |
| Feedback/product request | Đề xuất cải tiến capability | Platform product backlog hoặc feedback form |

### 9.1. Dùng team alias và routing bền vững

Ưu tiên team channel, support portal, group alias hoặc on-call schedule được quản lý tập trung. Tránh chỉ ghi tên cá nhân hoặc email cá nhân trong tài liệu lâu dài. Nếu cần chỉ định người liên hệ tạm thời, hãy gắn ngày hết hạn và owner cập nhật.

### 9.2. Nêu kỳ vọng phản hồi

Ghi rõ kênh nào dành cho câu hỏi thường ngày, kênh nào dành cho incident, giờ hỗ trợ, mức ưu tiên và thời gian phản hồi mục tiêu nếu có. Không mô tả một kênh chat là kênh khẩn cấp nếu không có người trực.

### 9.3. Phân biệt support và incident escalation

Một câu hỏi về cách dùng template không nên gửi vào kênh page on-call. Một production outage không nên chỉ được đăng vào kênh hỏi đáp không có trực. Tài liệu cần hướng người dùng tới đúng quy trình dựa trên mức tác động.

### 9.4. Kiểm tra liên kết liên hệ

CI hoặc job định kỳ có thể kiểm tra URL, group alias hoặc support route còn tồn tại. Với channel nội bộ không thể kiểm tra bằng public link checker, dùng API hoặc directory integration được phê duyệt; nếu không thể tự động kiểm tra, đặt owner xác minh trong review định kỳ.

## 10. Chọn nguồn có thẩm quyền (source of truth)

Một nội dung có thể được hiển thị ở nhiều nơi nhưng cần xác định bản nào là nguồn có thẩm quyền.

Ví dụ:

- API schema: repository OpenAPI hoặc protobuf được version hóa.
- Template input: template manifest và schema trong repository.
- Service owner/contact: service catalog hoặc team directory.
- Runbook: repository vận hành có review và release process.
- Policy: policy-as-code repository hoặc policy catalog.
- Product guide: docs-as-code repository được publish lên portal.

### 10.1. Tránh nhiều bản sao độc lập

Nếu portal, wiki và README cùng chứa một quy trình, hãy chọn một nguồn có thẩm quyền và tạo link hoặc publish tự động. Bản sao thủ công dễ trở nên mâu thuẫn.

### 10.2. Đồng bộ thông tin metadata

Owner và support channel có thể lấy từ catalog/team directory khi build docs hoặc render portal. Điều này giảm việc phải cập nhật cùng thông tin ở nhiều file. Nếu có cache, cần định nghĩa thời gian đồng bộ và cách phát hiện dữ liệu stale.

### 10.3. Ghi nhận nguồn bên ngoài

Nếu tài liệu dựa trên hướng dẫn của provider, ghi phiên bản hoặc đường dẫn nguồn và ngày kiểm tra. Khi provider thay đổi tài liệu hoặc API, owner cần đánh giá tác động tới nội dung nội bộ.

## 11. Quy trình tạo, review và phát hành tài liệu

Tài liệu cần một lifecycle rõ giống như code hoặc service.

```mermaid
flowchart TD
    A[Phát sinh nhu cầu tài liệu] --> B[Xác định audience, owner và source of truth]
    B --> C[Soạn nội dung và ví dụ]
    C --> D[Kiểm tra tự động: metadata, links, snippets]
    D --> E[Technical review và content review]
    E -->|Cần sửa| C
    E -->|Đạt| F[Approve và publish]
    F --> G[Theo dõi feedback, usage và change triggers]
    G --> H[Review định kỳ hoặc khi hệ thống thay đổi]
    H -->|Còn đúng| I[Cập nhật review date]
    H -->|Cần sửa| C
    H -->|Không còn dùng| J[Deprecate và chuyển hướng]
    J --> K[Archive theo retention]
    I --> G
```

### 11.1. Draft

Người viết xác định mục tiêu, audience, owner, version scope và nguồn có thẩm quyền. Draft cần có ví dụ hoặc bước xác minh phù hợp với loại tài liệu.

### 11.2. Review

Reviewer kiểm tra tính chính xác, độ rõ ràng, an toàn, khả năng thực hiện và tính nhất quán với service catalog/API/policy. Tài liệu production hoặc security cần reviewer chuyên môn.

### 11.3. Publish

Chỉ publish khi metadata hợp lệ, owner được xác nhận và các kiểm tra bắt buộc đạt. Nội dung có thể được phát hành cùng version của service hoặc độc lập với version sản phẩm, miễn là scope tương thích được ghi rõ.

### 11.4. Maintain

Owner theo dõi feedback, broken links, usage, support ticket liên quan và thay đổi hệ thống. Review định kỳ là một lớp kiểm soát; trigger từ thay đổi kỹ thuật thường quan trọng hơn lịch cố định.

### 11.5. Deprecate và archive

Khi nội dung không còn đúng hoặc không còn được hỗ trợ, đánh dấu deprecated, nêu lý do, ngày ngừng và đường dẫn thay thế. Archive khi không còn nhu cầu sử dụng nhưng vẫn cần giữ lịch sử hoặc bằng chứng. Không xóa nội dung vận hành quan trọng mà không kiểm tra retention và incident reference.

## 12. Xác định chu kỳ review theo mức độ quan trọng

Không phải mọi trang cần review hàng tuần. Chu kỳ nên dựa trên mức ảnh hưởng nếu nội dung sai, tốc độ thay đổi và tần suất sử dụng.

| Mức | Ví dụ | Chu kỳ gợi ý | Trigger cần review ngay |
|---|---|---|---|
| Critical | Production incident runbook, security response, privileged access | 30-90 ngày | Thay đổi quy trình, quyền, alert hoặc incident |
| High | Provisioning, deployment, backup/restore, API production | 90 ngày | API/template/runtime hoặc dependency thay đổi |
| Standard | Developer how-to, catalog guide, integration examples | 180 ngày | Feedback lỗi, support trend hoặc version mới |
| Low | Overview, glossary, tài liệu tham khảo ít thay đổi | 365 ngày | Thay đổi kiến trúc hoặc thuật ngữ |

Đây là gợi ý để khởi đầu; tổ chức cần điều chỉnh theo tốc độ thay đổi và rủi ro. Một trang được dùng trong incident response có thể cần review thường xuyên hơn dù ít được mở trong ngày bình thường.

### 12.1. Review date không chứng minh nội dung đúng

Việc cập nhật `last_reviewed_at` chỉ có ý nghĩa khi reviewer thực sự kiểm tra nội dung và xác nhận scope. Không nên tự động đổi ngày review chỉ vì pipeline chạy hoặc file được chỉnh sửa định dạng.

### 12.2. Review trigger theo change event

Các thay đổi sau nên tạo việc review tài liệu liên quan:

- API schema hoặc endpoint thay đổi.
- Template version hoặc default input thay đổi.
- Runtime, base image hoặc dependency support thay đổi.
- IAM role, secret workflow hoặc policy thay đổi.
- SLO, alert, dashboard hoặc runbook thay đổi.
- Team owner, support channel hoặc on-call route thay đổi.
- Service được deprecate hoặc chuyển provider.
- Incident cho thấy runbook hoặc hướng dẫn không chính xác.

### 12.3. Ownership review queue

Dashboard có thể liệt kê nội dung sắp đến hạn, quá hạn, owner không còn hợp lệ và tài liệu có nhiều support case. Owner cần có backlog và thời gian xử lý thay vì chỉ nhận email nhắc tự động.

## 13. Tự động kiểm tra tài liệu và ví dụ

Automation giúp phát hiện lỗi lặp lại và giảm effort review thủ công. Một pipeline docs có thể gồm:

- Markdown lint và heading validation.
- Front matter/schema validation.
- Link checker nội bộ và external link checker có giới hạn.
- Kiểm tra anchor, image và file reference.
- Kiểm tra owner/team ID và support route.
- Kiểm tra `last_reviewed_at` và `next_review_at`.
- Chạy code snippet, shell command hoặc sample project trong sandbox.
- Validate YAML/JSON/HCL/OpenAPI/protobuf.
- Kiểm tra version compatibility của ví dụ.
- Secret scanning và kiểm tra dữ liệu nhạy cảm.
- Build site và kiểm tra navigation/search metadata.

### 13.1. Link checker

Link checker nên phân biệt lỗi thật với endpoint yêu cầu authentication, rate limit hoặc tạm thời unavailable. Có thể retry có giới hạn và allowlist các domain nội bộ cần session. Broken link quan trọng nên chặn publish; link tham khảo bên ngoài có thể tạo warning để owner review.

### 13.2. Snippet test

Đánh dấu code block nào có thể chạy tự động và cung cấp environment tương ứng. Snippet cần được thực thi trong sandbox có quyền tối thiểu, timeout và cleanup. Không chạy ví dụ tùy ý với credential hoặc quyền production.

### 13.3. Sample repository test

Với tutorial dài, có thể giữ sample project trong repository riêng và chạy build/test trong CI. Tài liệu trỏ tới release/tag đã kiểm thử thay vì branch thay đổi liên tục.

### 13.4. Kiểm tra contact metadata

Job định kỳ có thể đối chiếu owner team và support route với directory/catalog. Nếu team alias bị xóa hoặc service không còn owner, tạo ticket cho content owner hoặc service owner.

## 14. Quản lý độ mới và phát hiện tài liệu lỗi thời

Một trang có thể chưa đến ngày review nhưng đã sai vì hệ thống thay đổi. Ngược lại, một trang ít thay đổi có thể vẫn chính xác dù lâu chưa sửa. Vì vậy, cần kết hợp thời gian với tín hiệu thực tế.

Các tín hiệu staleness:

- `next_review_at` đã quá hạn.
- API/template/runtime version trong tài liệu không còn được hỗ trợ.
- Link hoặc command không còn hoạt động.
- Owner team hoặc support channel không tồn tại.
- Service catalog cho thấy capability đã deprecated.
- Support ticket lặp lại cùng lỗi hướng dẫn.
- Developer feedback báo ví dụ không chạy.
- Code snippet CI thất bại.
- Runbook tham chiếu alert/dashboard đã bị xóa.
- Tài liệu không có lượt review kể từ lần thay đổi lớn gần nhất.

### 14.1. Freshness status

Có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| `current` | Đã được owner review trong chu kỳ và không có trigger chưa xử lý |
| `review_due` | Sắp tới hạn review |
| `overdue` | Đã quá hạn review |
| `change_triggered` | Có thay đổi kỹ thuật cần đánh giá |
| `stale` | Có bằng chứng nội dung không còn chính xác hoặc liên kết hỏng |
| `deprecated` | Không khuyến khích sử dụng và có hướng thay thế |
| `archived` | Không còn được publish như nội dung hiện hành |

Freshness status nên được tính từ metadata và tín hiệu, không thay thế quyết định của owner. Một trang overdue có thể vẫn đúng; một trang current vẫn có thể sai nếu change trigger chưa được ghi nhận.

### 14.2. Feedback loop từ support

Khi ticket được gắn với `doc_id`, dashboard có thể tìm trang tạo ra nhiều câu hỏi hoặc lỗi. Owner xem lại wording, ví dụ và điều kiện tiên quyết. Không nên kết luận tài liệu sai chỉ vì có nhiều lượt truy cập; nội dung quan trọng có thể được dùng thường xuyên mà không có vấn đề.

## 15. Đồng bộ tài liệu với thay đổi kỹ thuật

Tài liệu cần được cập nhật trong cùng quy trình thay đổi API, template, policy hoặc service khi có tác động tới người dùng.

### 15.1. Documentation impact trong pull request

PR thay đổi public API, input template, error code, default policy hoặc runbook cần có mục đánh giá tác động tài liệu. Có thể yêu cầu:

- Cập nhật API reference hoặc schema-generated docs.
- Sửa quickstart và ví dụ.
- Cập nhật migration/deprecation note.
- Cập nhật troubleshooting và runbook.
- Điều chỉnh service catalog metadata.
- Xác nhận support channel hoặc owner không đổi.

### 15.2. Release checklist

Trước khi phát hành capability, xác minh tài liệu tương ứng có version scope đúng, sample build pass, owner/contact hợp lệ và hướng dẫn rollback/troubleshooting đã sẵn sàng.

### 15.3. Tự động phát hiện dependency

Có thể liên kết tài liệu với API spec, template manifest hoặc service ID trong metadata. Khi file nguồn thay đổi, pipeline tạo danh sách docs cần review. Không phải mọi thay đổi nội bộ đều cần sửa docs, nhưng owner cần xác nhận tác động.

### 15.4. Versioned documentation

Với API hoặc template có nhiều version được hỗ trợ, tài liệu cần chỉ rõ version. Nếu chỉ hiển thị bản mới nhất, người dùng đang vận hành version cũ có thể làm theo lệnh không tương thích. Có thể giữ docs theo version hoặc cung cấp migration guide với bảng tương thích.

## 16. Handover khi owner hoặc team thay đổi

Ownership không được để trống khi nhân sự nghỉ, team tái cấu trúc hoặc service chuyển đơn vị.

Một quy trình handover nên gồm:

1. Xác định tài liệu, ví dụ, runbook và catalog entry thuộc owner cũ.
2. Xác định team kế nhiệm hoặc owner mới.
3. Chuyển quyền repository, portal và support route.
4. Bàn giao dependency, version scope, review cadence và issue đang mở.
5. Kiểm tra contact/on-call route mới.
6. Cập nhật metadata và directory mapping.
7. Reviewer mới xác nhận nội dung quan trọng.
8. Ghi ngày hiệu lực và audit trail.

### 16.1. Không dùng cá nhân làm điểm lỗi đơn

Nếu một tài liệu chỉ có một cá nhân biết cách cập nhật hoặc duy trì sample, cần thêm backup owner trong team. Tài liệu quan trọng nên có ít nhất một reviewer dự phòng hoặc nhóm có quyền sở hữu.

### 16.2. Team giải thể hoặc sáp nhập

Platform product owner hoặc governance owner cần quyết định nội dung chuyển sang team nào, được deprecate hay archive. Không tự động gán toàn bộ tài liệu của team cũ cho platform team nếu họ không vận hành capability đó.

## 17. Thông tin liên hệ trong runbook và support page

Một trang liên hệ tốt phải nói rõ kênh nào dùng cho tình huống nào.

Ví dụ cấu trúc:

```yaml
support:
  general:
    channel: "#help-platform-data"
    purpose: "Câu hỏi sử dụng và troubleshooting thông thường"
    hours: "Business hours"
  service_owner:
    team: "platform-data-services"
    catalog_id: "idp-database-provisioning"
  incident:
    route: "on-call-platform-data"
    system: "incident-management"
    severity_threshold: "Production impact or data risk"
  security:
    route: "security-incident-intake"
```

Đây là cấu trúc minh họa. Tên channel, team và routing phải được xác minh trong hệ thống nội bộ. Không ghi số điện thoại cá nhân, token hoặc thông tin nhạy cảm vào trang công khai nội bộ nếu không cần thiết.

### 17.1. Hướng dẫn escalation

Ghi rõ khi nào cần escalation: production outage, nguy cơ mất dữ liệu, security incident, lỗi ảnh hưởng nhiều team hoặc vượt ngưỡng SLO. Nêu thông tin cần chuẩn bị như service ID, environment, request ID, thời điểm, impact và bước đã thử. Không yêu cầu gửi secret hoặc dữ liệu nhạy cảm trong ticket.

### 17.2. Kỳ vọng phản hồi

Nếu tổ chức có support hours hoặc response target, ghi rõ và liên kết tới policy hiện hành. Không tự đặt cam kết phản hồi nếu team chưa thống nhất năng lực trực. Với incident, dùng incident severity và on-call policy thay vì hứa thời gian qua một kênh chat chung.

### 17.3. Kiểm tra contact định kỳ

Ít nhất trong mỗi chu kỳ review, xác minh channel còn hoạt động, team owner còn hợp lệ, support portal nhận request và on-call route có lịch trực. Contact sai có thể gây tác động lớn hơn một đoạn mô tả hơi cũ.

## 18. Quản lý tài liệu trong service lifecycle

Ownership cần đi theo service từ lúc thiết kế tới khi decommission.

| Giai đoạn service | Tài liệu cần có | Kiểm tra ownership |
|---|---|---|
| Proposed | Problem statement, owner, dependency và support model | Có team chịu trách nhiệm không? |
| Onboarding | Quickstart, template, API, access và cost guidance | Owner/contact có được catalog ghi nhận không? |
| Production readiness | Runbook, SLO, dashboard, backup/restore, escalation | Reviewer vận hành/security đã xác nhận chưa? |
| Operate | Troubleshooting, incident procedure, release note | Review trigger và contact còn đúng không? |
| Change/migration | Compatibility, migration, deprecation guide | Owner cũ/mới và version scope đã rõ chưa? |
| Retire | Consumer migration, data retention, support end date | Nội dung cũ đã deprecate/archive đúng cách chưa? |

Một service không nên chuyển sang production nếu thiếu runbook tối thiểu, owner và escalation route phù hợp với mức criticality. Với service thử nghiệm, yêu cầu có thể nhẹ hơn nhưng vẫn cần owner và ngày hết hạn.

## 19. Ví dụ: duy trì tài liệu cho `invoice-api`

Giả sử Team Finance vận hành `invoice-api` trên IDP. Dịch vụ dùng template TypeScript, database provisioning workflow, shared CI runner và observability platform.

### 19.1. Bộ tài liệu

Catalog entry liên kết tới:

- Quickstart tạo repository từ template `service-api`.
- API reference cho endpoint nội bộ.
- Hướng dẫn tạo database staging.
- Sample project có test và build.
- Runbook xử lý database connection saturation.
- Deployment và rollback guide.
- Support page với channel thường ngày và on-call route.

### 19.2. Ownership

Team Finance là content owner cho runbook và vận hành ứng dụng. Platform Data Services sở hữu hướng dẫn provisioning database. Platform Developer Experience sở hữu hướng dẫn template và portal. Security sở hữu hướng dẫn về secret và access policy. Catalog liên kết tới các nguồn có thẩm quyền thay vì sao chép nguyên nội dung.

### 19.3. Review trigger

Khi template chuyển từ version 3.x sang 4.x, PR template tạo task review quickstart và sample project. Khi database API đổi error code hoặc connection policy, owner cập nhật troubleshooting và runbook. Khi Team Finance đổi support channel, catalog metadata và support page được đồng bộ.

### 19.4. Kiểm tra tự động

CI validate front matter, kiểm tra link, chạy sample project, xác thực YAML manifest và quét secret. Job định kỳ kiểm tra owner/team alias và các tài liệu quá hạn. Nếu sample build fail, publish docs liên quan bị cảnh báo hoặc chặn tùy criticality.

### 19.5. Handover

Khi `invoice-api` chuyển sang Team Billing, service catalog owner được cập nhật theo ngày hiệu lực. Team Billing nhận repository, runbook, support route và danh sách review còn mở. On-call route được kiểm tra trước khi Team Finance rời vai trò owner.

## 20. Chỉ số đo chất lượng ownership và freshness

Các chỉ số nên giúp phát hiện tài liệu thiếu trách nhiệm, ví dụ hỏng và contact lỗi thời.

| Chỉ số | Ý nghĩa |
|---|---|
| Owned documentation coverage | Tỷ lệ tài liệu active có owner team hợp lệ |
| Critical doc ownership coverage | Tỷ lệ runbook/security docs critical có owner và reviewer |
| Review compliance | Tỷ lệ tài liệu được review trước hoặc đúng hạn |
| Overdue documentation count | Số tài liệu quá hạn review |
| Stale content rate | Tỷ lệ nội dung có version/link/example không còn đúng |
| Runnable example pass rate | Tỷ lệ sample/snippet được kiểm thử thành công |
| Broken link rate | Tỷ lệ link hỏng trong tài liệu active |
| Contact validity rate | Tỷ lệ support route/team alias còn hoạt động |
| Owner handover completion | Tỷ lệ thay đổi ownership được cập nhật đầy đủ |
| Support cases linked to docs | Số case có doc ID và reason liên quan tài liệu |
| Repeated documentation issue rate | Tỷ lệ câu hỏi lặp lại cùng root cause tài liệu |
| Time to update after change | Thời gian từ technical change tới docs update |

Không nên tối ưu review compliance bằng cách chỉ cập nhật ngày review. Cần kết hợp tỷ lệ ví dụ chạy được, feedback và support case để đo chất lượng thực.

## 21. Quản trị và quyền truy cập tài liệu

Tài liệu có thể chứa thông tin nội bộ nhạy cảm như kiến trúc, endpoint, incident procedure hoặc security control. Cần phân loại audience và áp dụng quyền truy cập phù hợp.

- Public-to-company developer docs có thể mở cho mọi nhân viên.
- Production runbook có thể giới hạn cho operator/on-call.
- Security response và vulnerability detail có thể cần nhóm chuyên trách.
- Secret, token và private key không được lưu trong tài liệu.
- Contact route khẩn cấp cần sẵn sàng cho người có trách nhiệm nhưng không nhất thiết công khai rộng.
- Audit cần ghi nhận thay đổi owner, approver và quyền truy cập.

### 21.1. Quyền sửa và quyền publish

Không phải ai có quyền sửa draft cũng được publish runbook production. Có thể yêu cầu reviewer/approver độc lập cho nội dung critical. Quyền publish cần gắn với vai trò và workflow.

### 21.2. Retention

Giữ lịch sử version và ngày hiệu lực để điều tra sự cố hoặc xác định hướng dẫn nào được công bố tại thời điểm xảy ra thay đổi. Nội dung archive cần được đánh dấu rõ để không xuất hiện như hướng dẫn hiện hành trong search.

## 22. Những sai lầm thường gặp

**Chỉ ghi tên cá nhân làm owner.** Khi người đó chuyển nhóm, tài liệu mất chủ. Hãy dùng team/role bền vững và có backup owner.

**Không gắn tài liệu với service catalog.** Developer khó tìm đúng hướng dẫn và owner. Hãy liên kết bằng service/capability ID.

**Copy cùng nội dung ở nhiều nơi.** Các bản sao nhanh chóng mâu thuẫn. Hãy chọn source of truth và publish/link tự động.

**Chỉ review theo lịch.** API hoặc policy có thể thay đổi ngay sau lần review. Hãy tạo trigger từ technical change.

**Cập nhật ngày review mà không kiểm tra.** Metadata trông mới nhưng nội dung vẫn sai. Hãy ghi reviewer và bằng chứng kiểm tra phù hợp.

**Ví dụ không chạy được.** Developer phải tự sửa dependency và lệnh. Hãy kiểm thử snippet/sample trong CI.

**Dùng credential thật trong ví dụ.** Tạo nguy cơ lộ secret. Hãy dùng placeholder và hướng dẫn lấy secret an toàn.

**Contact trỏ tới channel không còn hoạt động.** Developer không nhận được hỗ trợ. Hãy xác minh route trong mỗi chu kỳ review và khi team thay đổi.

**Không phân biệt support thường ngày và incident.** On-call bị nhiễu hoặc incident bị gửi sai nơi. Hãy ghi rõ severity và escalation path.

**Không handover khi team đổi owner.** Runbook và support route trở nên vô chủ. Hãy đưa docs ownership vào service transfer checklist.

**Không deprecate nội dung cũ.** Search tiếp tục trả về hướng dẫn lỗi thời. Hãy đánh dấu, chuyển hướng và archive có kiểm soát.

## 23. Danh sách kiểm tra triển khai

- [ ] Mỗi tài liệu active có `doc_id`, owner team và audience.
- [ ] Có technical reviewer phù hợp với criticality.
- [ ] Tài liệu liên kết với service/capability ID trong catalog.
- [ ] Source of truth được xác định và tránh bản sao độc lập.
- [ ] Version scope của API/template/runtime được ghi rõ.
- [ ] Hướng dẫn có prerequisite, bước thực hiện và cách xác minh.
- [ ] Ví dụ có owner, dữ liệu giả an toàn và dependency pinning.
- [ ] Snippet/sample được chạy trong CI hoặc có lý do review thủ công.
- [ ] Runbook có trigger, severity, recovery và escalation.
- [ ] Contact dùng team alias/support route bền vững.
- [ ] Support hours và kỳ vọng phản hồi được mô tả chính xác.
- [ ] `last_reviewed_at` và `next_review_at` có giá trị hợp lệ.
- [ ] Chu kỳ review phù hợp với criticality và tốc độ thay đổi.
- [ ] API/template/policy changes tạo documentation review trigger.
- [ ] CI kiểm tra metadata, link, snippet, schema và secret.
- [ ] Có dashboard cho overdue, stale, ownerless và broken contact.
- [ ] Có quy trình handover khi team/service owner thay đổi.
- [ ] Nội dung deprecated/archive không xuất hiện như hướng dẫn hiện hành.
- [ ] Quyền sửa, review, publish và retention được xác định.

## 24. Bài tập áp dụng

Chọn một capability của IDP như service catalog, database provisioning hoặc deployment workflow. Lập danh sách tài liệu cần thiết cho developer và operator. Với mỗi tài liệu, xác định `doc_id`, owner team, technical reviewer, audience, criticality, version scope, support channel và chu kỳ review.

Tiếp theo, chọn một ví dụ CLI/API và một runbook. Thiết kế kiểm tra tự động để xác minh snippet chạy được, link còn hợp lệ, owner tồn tại và contact route hoạt động. Mô phỏng một thay đổi API làm ví dụ lỗi thời và một lần team owner giải thể; mô tả workflow tạo review task, handover ownership và cập nhật catalog. Cuối cùng, đề xuất dashboard đo owned documentation coverage, review compliance, runnable example pass rate và contact validity.

## Kết luận

Tài liệu, ví dụ và thông tin liên hệ là một phần của trải nghiệm và mô hình vận hành IDP. Mỗi nội dung cần có owner team, reviewer, audience, version scope, source of truth và lịch review phù hợp. Ví dụ phải được kiểm thử trong môi trường an toàn; contact cần dùng team/role và routing bền vững; còn thay đổi API, template, policy hoặc ownership phải kích hoạt cập nhật tương ứng. Khi ownership và freshness được quản lý như một phần của service lifecycle, developer có thể tự phục vụ với hướng dẫn đáng tin cậy và biết đúng nơi cần liên hệ khi cần hỗ trợ.
