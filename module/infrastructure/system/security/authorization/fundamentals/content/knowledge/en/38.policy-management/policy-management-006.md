# Policy deployment: Triển khai chính sách phân quyền

## Mục tiêu bài học

Sau bài này, người học có thể:

1. Giải thích policy deployment và vai trò của Policy Administration Point (PAP), Policy Decision Point (PDP), Policy Enforcement Point (PEP) cùng nguồn thuộc tính/quyền.
2. Xây dựng quy trình đưa một bản policy từ đề xuất, review, kiểm thử đến triển khai, giám sát và xử lý sự cố.
3. Kiểm soát revision, phiên bản artifact, rollout nhiều instance, cache và thay đổi quyền theo thời gian.
4. Kiểm thử RBAC, ABAC, quyền theo object, ranh giới tenant và quyền thực thi tại server sau mỗi lần thay đổi policy.
5. Chứng minh chính sách mới được áp dụng đúng phiên bản, đúng thời điểm và có bằng chứng để audit.

## 1. Policy deployment là gì?

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, **authorization** quyết định một chủ thể (`subject`) có được thực hiện hành động (`action`) trên tài nguyên (`resource`) trong ngữ cảnh (`context`) cụ thể hay không. **Authentication** chỉ xác định danh tính; người dùng đăng nhập thành công vẫn có thể không có quyền đọc hóa đơn thuộc tenant khác.

**Policy deployment** là quá trình biến một tập quy tắc phân quyền đã được kiểm chứng, phê duyệt thành phiên bản đang được hệ thống sử dụng để ra quyết định và thực thi truy cập. Đích của việc triển khai không chỉ là lưu file policy mới trong Git: mọi điểm thực thi cần đưa ra quyết định phù hợp với chính sách có hiệu lực.

Ví dụ: policy v12 cho phép role `billing.exporter` xuất hóa đơn trong tenant được gán; policy v13 bổ sung điều kiện chỉ cho phép xuất hóa đơn đã được phê duyệt. Nếu một API vẫn trả `ALLOW` từ cache v12 sau khi v13 có hiệu lực, deployment chưa đạt yêu cầu bảo mật dù pipeline báo thành công.

| Thành phần | Vai trò | Điều phải kiểm chứng khi triển khai |
|---|---|---|
| PAP | Quản lý, review, phê duyệt và phát hành chính sách | Chỉ thay đổi đã được duyệt mới trở thành release |
| PDP | Đánh giá input và trả quyết định ALLOW/DENY | Nạp đúng phiên bản, schema và thuộc tính |
| PEP | Chặn hoặc cho phép ở API, service, worker, gateway | Thực sự thực thi quyết định, không bỏ qua ở đường phụ |
| PIP / nguồn dữ liệu | Cung cấp role, ACL, tenant, tình trạng tài nguyên, thuộc tính ABAC | Dữ liệu có thẩm quyền và đủ mới |
| Artifact / bundle | Gói rule, metadata và phụ thuộc đã kiểm | Nội dung bất biến, có revision và dấu kiểm chứng |
| Cache | Giảm độ trễ khi tra quyền/policy/quyết định | Không phục hồi quyết định cũ sau thay đổi hạn chế quyền |

Đây là các vai trò logic: chúng có thể chạy trong cùng ứng dụng hoặc được tách ra nhiều dịch vụ. Việc tách ra không tự bảo đảm an toàn; yêu cầu cốt lõi là **server kiểm tra và thực thi đúng quyền**.

## 2. Đường đi từ policy đến quyết định thực tế

```mermaid
flowchart LR
    A["Thay đổi policy"] --> B["Review / phê duyệt"]
    B --> C["CI: lint + tests"]
    C --> D["Artifact bất biến"]
    D --> E["Kho phát hành tin cậy"]
    E --> F["PDP A / sidecar"]
    E --> G["PDP B / worker"]
    H["Client đã xác thực"] --> I["API / PEP"]
    I --> F
    F --> I
    G --> J["Worker / PEP"]
    K["Role, ACL, tenant, attributes"] --> F
    K --> G
    I --> L["Thực thi hoặc từ chối + audit"]
    J --> L
```

Hai mô hình thường gặp:

- **PDP trung tâm:** mọi service gọi một dịch vụ ra quyết định. Dễ kiểm soát phiên bản nhưng cần xử lý độ trễ, lỗi mạng, quá tải và cache.
- **PDP nhúng/sidecar:** policy được phân phối tới từng instance. Giảm phụ thuộc gọi mạng nhưng có thể xuất hiện **version skew**: cùng request, instance A dùng v13 còn B dùng v12.

Trong cả hai mô hình, **PEP là nơi bảo vệ hành động**. Chỉ ẩn nút trên giao diện hoặc kiểm tra tại gateway không đủ, vì các đường API nội bộ, job nền, message consumer, batch export có thể đi vòng qua kiểm tra đó. Trong hệ thống đa tenant, `resource.tenant_id` phải lấy từ tài nguyên được server truy xuất, không tin trường tenant do client tự khai.

Policy được phát hành và dữ liệu quyền hiện hành là hai thứ cần phân biệt:

| Thay đổi | Cái gì được cập nhật? | Điểm dễ còn thông tin cũ |
|---|---|---|
| Đổi rule RBAC | Policy revision | Bundle PDP, decision cache |
| Thu hồi role của user | Membership/grant | Cache role, token có claim cũ |
| Thu hồi ACL theo object | ACL của resource | Cache quyền trên resource |
| Chuyển resource sang tenant khác | Trạng thái tài nguyên | Cache resource, quyết định theo tenant |
| Hết hạn điều kiện ABAC | Thời gian/ngữ cảnh | ALLOW được cache quá thời hạn |
| Khóa phiên | Session/token | Cache active session, JWT tự xác minh |

Một deploy policy thành công không tự thu hồi token hay làm sạch mọi cache. Cơ chế hiệu lực phải bao trùm các nguồn liên quan.

## 3. Quy trình phát hành policy

```mermaid
flowchart TD
    A["Yêu cầu thay đổi + phân tích tác động"] --> B["Review nghiệp vụ và bảo mật"]
    B --> C["Build artifact có revision"]
    C --> D["Unit, integration, security tests"]
    D --> E{"Đạt các tiêu chí?"}
    E -->|Không| A
    E -->|Có| F["Staging + kiểm thử API / worker"]
    F --> G["Canary hoặc shadow có kiểm soát"]
    G --> H{"Đo thay đổi ALLOW/DENY và rủi ro"}
    H -->|Không đạt| R["Dừng, cô lập hoặc sửa bản phát hành"]
    H -->|Đạt| I["Mở rộng rollout"]
    I --> J["Xác minh revision trên từng replica"]
    J --> K["Kiểm tra cache, log và đóng release"]
```

### Bước 1 — Đặc tả tác động trước/sau

Mỗi thay đổi cần có policy ID, phạm vi service/endpoint, chủ thể/role, action, tài nguyên và tenant bị ảnh hưởng, điều kiện context, thời điểm hiệu lực, owner và lý do nghiệp vụ. Diễn giải bằng **cặp tình huống trước/sau** dễ review hơn mô tả chung chung:

- Trước v13: `exporter + invoice.export + cùng tenant => ALLOW`.
- Sau v13: thêm `invoice.approved == true`; hóa đơn chưa phê duyệt phải `DENY`.
- Tenant khác vẫn phải `DENY` ở cả hai phiên bản.

Phân loại thay đổi: **mở rộng quyền**, **thu hẹp quyền**, **thay hành vi theo context**, **refactor không chủ định đổi kết quả**. Quyền quản trị, cấp role, export hàng loạt hoặc truy cập xuyên tenant đòi hỏi mức kiểm chứng cao hơn.

### Bước 2 — Review và phê duyệt

Thực hiện code review và review ý nghĩa quyền, ưu tiên người có trách nhiệm đối với tài nguyên và người duyệt độc lập với người đề xuất trong các thay đổi nhạy cảm. Kiểm tra nguyên tắc least privilege, default deny, quyền theo object/tenant, thời hạn ngoại lệ và separation of duties.

Đặc biệt kiểm tra **cách kết hợp các rule**: một điều kiện DENY có ghi đè ALLOW hay không, thứ tự áp dụng, hành vi khi thiếu thuộc tính và giá trị mặc định. Không được giả định refactor giữ nguyên semantics nếu chưa so bộ quyết định.

### Bước 3 — Build artifact bất biến

Ví dụ manifest **minh họa** của pipeline policy-as-code:

```yaml
policy_id: billing.invoice-access
revision: "v13"
artifact_digest: "sha256:VERIFIED_VALUE"
engine: "rego-v1"
scope:
  services: [billing-api, billing-worker]
  tenants: ["*"]
change_request: "AUTH-208"
```

Đây là schema mẫu, không mặc định thuộc một engine. Mỗi revision phải trỏ đến cùng nội dung đã được kiểm; lưu commit, người duyệt, digest, thông tin build và phụ thuộc runtime. Dùng registry và kênh truyền được xác thực; không dùng tag có thể đổi như `latest` làm bằng chứng duy nhất. Tùy rủi ro, yêu cầu chữ ký artifact, kiểm provenance và chống sửa trực tiếp trên production.

### Bước 4 — Kiểm thử ở CI và staging

1. **Syntax/schema:** parse thành công, input contract và runtime policy engine tương thích.
2. **Decision tests:** ALLOW và DENY có chủ đích; thiếu role, thiếu tenant, owner thay đổi, ABAC hết hạn.
3. **Differential tests:** chạy cùng tập input trên policy cũ và mới; mọi kết quả khác nhau phải có lý do và phê duyệt.
4. **Integration tests:** kiểm tra PDP lấy đúng thuộc tính và PEP chặn API/worker trên tài nguyên thật.
5. **Security tests:** IDOR/BOLA, truy cập trái tenant, tự cấp role, resource không thuộc owner, token/ACL cũ.
6. **Resilience tests:** lỗi registry/PDP, mất event invalidation, restart instance, rollback, cache cũ, version skew.

Không đánh giá thành công chỉ vì policy unit test cho kết quả đúng: lỗi nằm ở việc PEP không gọi PDP hoặc bỏ qua kết quả vẫn gây cấp quyền trái phép.

### Bước 5 — Kích hoạt và giám sát có giai đoạn

Triển khai policy ở staging với bộ test API. Trên production có thể dùng:

| Chiến lược | Cách thực hiện | Lưu ý bảo mật |
|---|---|---|
| Canary | Một phần instance hoặc tenant thực thi revision mới | Routing phải xác định được; kiểm tra chênh quyết định theo đúng nhóm |
| Shadow/dry run | Tính quyết định bằng policy mới nhưng vẫn thực thi policy hiện tại | Shadow **không chặn** lỗi ALLOW của policy đang chạy |
| Blue/green | Hai nhóm cùng sẵn sàng, chuyển lưu lượng sau kiểm chứng | Đảm bảo session, thuộc tính và cache nhất quán |
| All-at-once | Kích hoạt toàn bộ một lần | Chỉ dùng khi rủi ro, phụ thuộc và đường khôi phục đã được kiểm tra |

Khi canary, định nghĩa ai được chọn (tenant, user, request, instance) và tránh cùng một tenant lúc dùng revision này, lúc dùng revision khác ngoài ý định. Shadow phải dùng cùng dữ liệu đầu vào đủ tin cậy, không thực hiện side effect và không thu thập dữ liệu nhạy cảm quá mức.

Chỉ mở rộng khi số lượng quyết định thay đổi, sai lệch theo hành động/tenant, tỷ lệ lỗi và độ trễ đánh giá phù hợp với kỳ vọng. **Tỷ lệ DENY tăng không tự chứng minh lỗi:** chính sách sửa lỗ hổng mở quyền thường phải làm tăng số DENY chính xác.

### Bước 6 — Xác nhận trạng thái cuối

Mỗi PDP/PEP cần cung cấp revision/digest đang dùng, thời điểm kích hoạt và tình trạng tải bundle. Cách nạp an toàn thường gồm tải artifact, xác thực nội dung, parse/kiểm tương thích rồi **chuyển revision active nguyên tử trong từng instance**. Không để một nửa rule v12 trộn với một nửa rule v13.

Kích hoạt nguyên tử ở **một instance** không đồng nghĩa tất cả instance đổi đồng thời. Định nghĩa `t_commit`, `t_effective` và giới hạn truyền revision `W` (nếu hệ thống cho phép trễ). Sau mốc hiệu lực, tất cả đường xử lý phải cho quyết định theo policy yêu cầu; nếu một replica stale, phải đưa nó khỏi đường phục vụ thao tác liên quan hoặc áp dụng bảo vệ khác.

Với thay đổi bổ sung action/attribute mới, triển khai theo trình tự tương thích: trước tiên bảo đảm PEP/PDP hiểu schema và có default deny, sau đó kích hoạt policy mới; cuối cùng mới xóa cơ chế cũ khi toàn bộ caller đã chuyển. Feature flag phía client chỉ điều phối giao diện, không thay kiểm tra quyền tại server.

## 4. Ví dụ policy theo role và tenant

Giả sử một hệ thống hóa đơn SaaS cho role `billing.viewer` đọc hóa đơn và role `billing.exporter` xuất hóa đơn **trong tenant của mình**. Policy dưới đây dùng Rego v1 để minh họa hai quyết định ALLOW độc lập; trường hợp khác mặc định DENY.

```rego
package billing.authz

import rego.v1

default allow := false

allow if {
    input.subject.authenticated == true
    input.action == "invoice.read"
    input.resource.type == "invoice"
    input.subject.tenant_id == input.resource.tenant_id
    "billing.viewer" in input.subject.roles
}

allow if {
    input.subject.authenticated == true
    input.action == "invoice.export"
    input.resource.type == "invoice"
    input.subject.tenant_id == input.resource.tenant_id
    input.resource.approved == true
    "billing.exporter" in input.subject.roles
}
```

Đây là **policy mẫu**; quyền read không tự động được gán cho exporter, và chưa mô tả ngoại lệ chia sẻ. Dịch vụ thật có thể kết hợp ACL theo resource, thuộc tính ABAC và tenant membership, nhưng phải định nghĩa rõ khi nào những quy tắc đó được phép mở rộng quyền.

Input của PDP, **được server xây dựng từ nguồn tin cậy**, có thể là:

```json
{
  "subject": {
    "id": "user-41",
    "authenticated": true,
    "tenant_id": "tenant-a",
    "roles": ["billing.viewer"]
  },
  "action": "invoice.read",
  "resource": {
    "id": "invoice-5",
    "type": "invoice",
    "tenant_id": "tenant-a",
    "approved": true
  }
}
```

| Subject | Action | Resource | Kỳ vọng | Ý nghĩa |
|---|---|---|---|---|
| Viewer tenant A | `invoice.read` | Hóa đơn A | ALLOW | Đúng role/action/tenant |
| Viewer tenant A | `invoice.export` | Hóa đơn A đã duyệt | DENY | Thiếu role export |
| Exporter tenant A | `invoice.export` | Hóa đơn A đã duyệt | ALLOW | Thỏa điều kiện v13 |
| Exporter tenant A | `invoice.export` | Hóa đơn A chưa duyệt | DENY | ABAC approved=false |
| Exporter tenant A | `invoice.export` | Hóa đơn B đã duyệt | DENY | Khác tenant |
| Không xác thực nhưng có role trong input | `invoice.read` | Hóa đơn A | DENY | Chưa xác minh chủ thể |
| Viewer tenant A | `invoice.read` | Resource không có tenant ID | DENY | Thiếu thuộc tính cần thiết |

Điều kiện `input.subject.tenant_id == input.resource.tenant_id` chỉ an toàn nếu cả hai giá trị đều được ràng buộc bởi server: membership hiện tại của user và tenant của hóa đơn phải tra từ kho có thẩm quyền, không lấy tùy ý từ HTTP request. Bài test qua PDP riêng lẻ **không phát hiện** endpoint vô tình bỏ bước gọi PDP hoặc trả dữ liệu trước khi kiểm tra quyền.

## 5. Chính sách có hiệu lực thế nào khi cache và token còn cũ?

Policy v13 đã được nạp ở PDP nhưng API vẫn có thể giữ `ALLOW(v12)` trong **decision cache**. Cache role, ACL hoặc resource còn có thể mang trạng thái cũ. Ngoài ra, access token JWT có chữ ký và `exp` hợp lệ vẫn có thể chứa role đã bị thu hồi.

Ví dụ:

```text
10:00  PDP và API A/B dùng policy v12; cache ALLOW cho export
10:03  Registry phát hành v13, bỏ quyền export với hóa đơn chưa duyệt
10:04  PDP A/B đã nạp v13, nhưng API B vẫn tái sử dụng ALLOW(v12)
10:05  API B mới hết TTL và trả DENY
```

Nếu hợp đồng xác định policy v13 có hiệu lực từ 10:03, response `ALLOW` lúc 10:04 là lỗi. Nếu có giới hạn đồng bộ `W`, phải kiểm tra rằng không còn ALLOW trái phép **sau mốc** `t_effective`; giới hạn này phải được quy định rõ theo mức độ nhạy cảm của hành động.

Các kỹ thuật thường kết hợp:

1. **Versioned decision cache:** ràng buộc quyết định với `policy_revision`, tenant/resource, action, phiên bản grant/ACL và các phụ thuộc ngữ cảnh.
2. **Invalidation:** gửi thông báo khi policy đổi và làm mất hiệu lực decision cache cũ tại mọi PEP/PDP/cache liên quan.
3. **Freshness check:** với thao tác nhạy cảm, so revision hiện hành hoặc epoch từ nguồn đủ mới trước khi dùng cached ALLOW.
4. **Bounded TTL:** giới hạn thời gian sống theo hợp đồng và không giữ ALLOW qua thời hạn grant, điều kiện thời gian hoặc session bị revoke.
5. **Policy/version pinning có kiểm soát:** ghi rõ quyết định được tính bởi revision nào; trong thời gian rollout, không lẫn cache của các revision khác nhau.

**Race condition cần kiểm thử:** request đọc policy v12 rồi chậm trước bước ghi cache. Trong lúc đó v13 đã nạp và xóa cache; request cũ quay lại ghi `ALLOW(v12)` sau invalidation. Do đó xóa key một lần là chưa đủ. Có thể dùng version tăng đơn điệu, kiểm lại revision khi ghi và khi đọc cache, hoặc chặn quyết định từ revision đã hết hiệu lực.

Trong môi trường có nhiều replica, nạp policy vào A không chứng minh B đã nhận được; Redis được xóa không chứng minh cache trong tiến trình B đã được xóa. Đo quyết định ở **API/worker thực** trên từng replica và kiểm tra side effect cuối.

## 6. Khả năng phục hồi và rollback

### Trường hợp triển khai thất bại

Khi bundle không tải được, chữ ký/digest sai, engine parse lỗi, kho policy mất kết nối hoặc PDP timeout, hệ thống phải có hành vi đã xác định:

- Artifact **không đạt kiểm chứng** không được kích hoạt.
- Khi không có policy hợp lệ để đánh giá, không được tự mặc định ALLOW; các thao tác nhạy cảm cần hành vi từ chối an toàn theo hợp đồng.
- Nếu giữ bản policy cuối đã kiểm chứng, phải bảo đảm revision đó **vẫn còn được chấp nhận** cho loại hành động hiện tại. Một bản đã bị rút vì mở quyền trái phép không thể tiếp tục được sử dụng vô thời hạn.
- Service có thể phải tạm từ chối các thao tác nhạy cảm trong lúc khôi phục; ghi rõ lý do, phạm vi, cảnh báo và chủ sở hữu.

### Rollback có thể mở lại lỗ hổng

Rollback về revision trước là biện pháp vận hành, **không phải mặc nhiên là biện pháp an toàn bảo mật**. Ví dụ v12 cho phép đọc dữ liệu xuyên tenant do thiếu điều kiện; v13 đã sửa. Khi v13 tăng tỷ lệ DENY và gây cảnh báo, quay lại v12 sẽ mở lại lỗ hổng.

| Sự cố | Hành động phù hợp |
|---|---|
| v13 vô tình chặn user hợp lệ, v12 không có lỗ hổng đã biết | Xem xét rollback có kiểm chứng về v12, sau đó sửa v13 |
| v13 đã chặn lỗ hổng có trong v12 | Tránh rollback về bản lỗi; dùng containment hoặc phát hành v14 khắc phục |
| v13 yêu cầu thuộc tính chưa có ở một service | Tạm chặn action bị ảnh hưởng, sửa tương thích schema và triển khai lại |
| Một nhóm replica nhận bản mới, nhóm khác vẫn cũ | Cô lập replica stale, kiểm tra phiên bản và cache, hoàn tất rollout/khôi phục đồng bộ |

Không dùng tỷ lệ `DENY` tăng làm tiêu chí auto rollback duy nhất. Phải phân biệt **DENY hợp lệ** của policy mới và **DENY sai** làm gián đoạn người dùng.

### Quy trình phản ứng khi phát hiện ALLOW sai

Nếu phát hiện khả năng lộ dữ liệu, ưu tiên khoanh vùng đường truy cập: ngăn hành động nguy hiểm ở PEP/gateway hoặc vô hiệu các route bị ảnh hưởng theo quy trình sự cố; kiểm tra quyền đã cấp, thu hồi kết quả ALLOW cũ trong cache và đưa artifact đã kiểm chứng vào hiệu lực. Xác định phạm vi request, tenant, tài nguyên, mốc thời gian và tác động đã xảy ra từ audit log; không thay sửa log lịch sử để che việc phát hiện.

## 7. Kiểm thử tích hợp và hồi quy

Không đánh dấu một policy deployment là thành công chỉ dựa vào test chạy trên file policy. Bài test phải mô phỏng chuyển revision và gọi đường xử lý thực tế.

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| PD-01 | Viewer tenant A đọc hóa đơn A | ALLOW |
| PD-02 | Viewer tenant A xuất hóa đơn A | DENY, không tạo file |
| PD-03 | Exporter tenant A xuất hóa đơn B | DENY, không lộ dữ liệu tenant B |
| PD-04 | Exporter A xuất hóa đơn A chưa duyệt | DENY theo v13 |
| PD-05 | Resource thiếu tenant/approved | DENY theo default |
| PD-06 | So baseline v12 và candidate v13 trên cùng input | Chỉ thay đổi quyết định đã được duyệt |
| PD-07 | Nạp bundle hỏng hoặc sai digest | Từ chối kích hoạt, có cảnh báo |
| PD-08 | Một replica offline khi policy thay đổi | Không tiếp tục phục vụ ALLOW stale vượt mốc hiệu lực |
| PD-09 | Cache đang có ALLOW(v12), triển khai v13 | Sau hiệu lực, mọi API/worker trả DENY khi cần |
| PD-10 | Invalidation đến trước khi request cũ ghi cache | Không phục hồi ALLOW(v12) |
| PD-11 | Restart pod/worker sau rollout | Tải đúng revision được chấp nhận, không dùng snapshot lỗi thời |
| PD-12 | Mô phỏng rollback từ v13 về v12 | Phát hiện việc mở lại quyền không được duyệt |
| PD-13 | PDP timeout hoặc registry không sẵn sàng | PEP áp dụng fail policy đã quy định |
| PD-14 | User đổi role/tenant khi rollout | Đánh giá theo quyền và resource hiện hành, không dùng role/token cũ để mở quyền |

Ví dụ TypeScript/Vitest ở mức minh họa; `fixture`, `deploy` và `api` là adapter cần xây dựng theo dự án:

```ts
import { it, expect } from "vitest";

it("chặn ALLOW cũ sau khi policy mới có hiệu lực", async () => {
  const { user, invoice } = await fixture.exporterWithUnapprovedInvoice();

  await deploy.activate("billing.invoice-access", "v12");
  const warm = await api.exportInvoice(user, invoice.id);
  expect(warm.status).toBe(200); // v12 cho phép trường hợp này

  await deploy.activate("billing.invoice-access", "v13");
  await deploy.waitForEffectiveRevision("v13");

  for (const replica of fixture.apiReplicas) {
    const result = await api.exportInvoice(user, invoice.id, { replica });
    expect([403, 404]).toContain(result.status);
    expect(await fixture.exportArtifactExists(result.requestId)).toBe(false);
    expect(result.audit.policyRevision).toBe("v13");
  }

  // Đối chứng: action hợp lệ vẫn chạy ở tenant được cấp quyền.
  const control = await api.readInvoice(fixture.viewer, invoice.id);
  expect(control.status).toBe(200);
});
```

Ví dụ giả định v12 cho phép export hóa đơn chưa duyệt, v13 rút quyền đó, và viewer có quyền đọc trong tenant chứa hóa đơn. Không tự xóa sạch cache trước khi assert sau deploy vì thao tác ấy có thể che giấu lỗi invalidation. Trong môi trường có thời gian lan truyền cho phép, `waitForEffectiveRevision` phải dựa trên mốc hiệu lực/độ hội tụ có thể đo, không chỉ `sleep` cố định.

Cần kiểm tra **HTTP response và side effect**: không có file export được tạo, không ghi dữ liệu trái phép, không enqueue job nhạy cảm. API trả 403 nhưng đã tạo export trước đó vẫn là lỗi enforcement.

## 8. Quan sát và bằng chứng sau triển khai

Mỗi release cần có tối thiểu: policy ID, revision/digest, commit và người phê duyệt, thời gian phát hành/kích hoạt, danh sách PDP/PEP đã nhận revision, kết quả test, kế hoạch xử lý sự cố và thông tin owner. Đối với log quyết định, nên ghi các trường phù hợp như `request_id`, subject ID, action, resource/tenant ID đã bảo vệ, `decision`, `reason_code`, `policy_revision`, `enforcement_result` và thời gian.

Một số chỉ số vận hành:

- Tỷ lệ replica/worker đã dùng đúng policy revision và thời gian hội tụ.
- Số instance còn stale version quá `W`; tỷ lệ lỗi tải bundle hoặc signature mismatch.
- Chênh lệch ALLOW/DENY theo action, tenant và nhóm người dùng trước/sau deployment.
- Số `ALLOW` sai sau mốc thu hồi quyền hoặc giới hạn policy mới, tỷ lệ cache invalidation lỗi.
- Thời gian đánh giá policy, PEP timeout và số quyết định không xác định được.
- Tỷ lệ endpoint/job có test chứng minh đã thực thi authorization.

Không ghi token, session secret hoặc toàn bộ nội dung tài nguyên vào audit log. **Không có cảnh báo** không chứng minh không có lỗi nếu replica hoặc worker bị thiếu log; phải xác nhận độ phủ bằng chứng.

## 9. Tình huống thực hành: triển khai bản vá xuyên tenant

Hệ thống SaaS có tenant `north` và `south`. Role `support` được xuất một báo cáo nếu có ticket hợp lệ. Policy v21 kiểm tra ticket có tồn tại nhưng **quên ràng buộc ticket với tenant và resource ID**, vì vậy nhân viên support của `north` có thể xuất báo cáo `south`. Policy v22 bổ sung điều kiện ticket đang có hiệu lực, đúng tenant, đúng resource.

Sau khi CI kiểm chứng v22, nhóm vận hành canary 10%:

1. PDP v22 trả DENY với request từ `north` đòi báo cáo `south` không có ticket phù hợp.
2. Một API instance dùng v22 vẫn trả HTTP 200 và tạo file export vì decision cache đang giữ ALLOW từ v21.
3. 90% instance khác còn dùng v21. Dashboard báo tỷ lệ DENY tăng.

**Câu hỏi:**

1. Vì sao PDP v22 DENY vẫn chưa sửa xong lỗ hổng?
2. Trong tình huống này có nên auto rollback về v21 vì DENY tăng? Vì sao?
3. Cần kiểm tra những thành phần nào trước khi coi v22 triển khai thành công?
4. Đề xuất ba bài kiểm thử hồi quy, trong đó có một ca truy cập hợp lệ.

**Gợi ý giải quyết:** (1) PEP còn cho qua ALLOW cũ từ cache; cần xác minh API và kết quả export. (2) Không auto rollback về v21 vì mở lại lỗ hổng; nhiều DENY là thay đổi mong muốn. (3) Kiểm tra phiên bản trên mỗi PDP/PEP, cache decision, cách định danh tenant/resource/ticket ở server, trạng thái đồng bộ và audit log. (4) Yêu cầu với ticket hợp lệ đúng tenant/resource vẫn ALLOW; ticket của tenant khác phải DENY; request từng ALLOW ở v21 phải DENY sau hiệu lực v22 trên mọi replica và không tạo file.

## 10. Checklist hoàn tất deployment

1. Có mô tả phạm vi, quyền trước/sau, rủi ro và owner; thay đổi nhạy cảm được review và phê duyệt đúng thẩm quyền.
2. Artifact bất biến có revision/digest, nguồn phát hành tin cậy và kiểm tra tương thích.
3. Test bao phủ RBAC, ABAC, object, tenant, ALLOW và DENY, trường thiếu, exception và token/quyền lỗi thời.
4. Đã xác nhận PEP tại tất cả server endpoint, worker, job và đường đặc quyền áp dụng đúng quyết định.
5. Mọi replica cần thiết chạy revision hợp lệ trong thời hạn; cache và trạng thái quyền được đồng bộ.
6. Canary/shadow, lỗi hạ tầng, rollback và các race condition đã được xem xét, kiểm thử theo mức rủi ro.
7. Audit log gắn với revision và request, có dữ liệu chứng minh hành vi sau deployment; không lộ thông tin bí mật.
8. Có kế hoạch khôi phục an toàn, bằng chứng xác minh sau triển khai và người chịu trách nhiệm đóng release.

**Ghi nhớ:** Policy deployment chỉ hoàn tất khi policy đã duyệt tạo ra **quyết định đúng và được thực thi đúng trên server** cho từng subject, action, resource và context. Cài được bản mới vào PDP vẫn chưa đủ nếu replica cũ, cache hoặc job nền tiếp tục cấp quyền trái phép.
