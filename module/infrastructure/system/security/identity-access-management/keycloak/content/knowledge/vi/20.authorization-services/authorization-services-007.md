# Evaluate để kiểm tra chính sách theo danh tính, ngữ cảnh

## Mục tiêu và phạm vi

Một policy nhìn đúng trên giao diện chưa chắc cho ra quyết định đúng với mọi người dùng, client và tài nguyên. Có thể role bị lọc khỏi token, nhóm con nằm ngoài phạm vi, điều kiện ngữ cảnh không được đọc hoặc nhiều policy bị ghép theo OR trong khi nghiệp vụ cần AND.

Chức năng Evaluate của Keycloak Authorization Services giúp mô phỏng yêu cầu cấp quyền, quan sát kết quả và tìm điều kiện dẫn đến cho phép hoặc từ chối. Đây là công cụ kiểm tra mô hình chính sách trong quá trình thiết kế và thay đổi cấu hình; kiểm chứng tích hợp tại API vẫn là một bước riêng.

Sau bài học, người học có thể:

- Chuẩn bị ca đánh giá với danh tính, client, tài nguyên, scope và ngữ cảnh rõ ràng.
- Chạy Evaluate với một ca được phép và các ca chỉ khác một điều kiện.
- Đọc kết quả theo resource, scope, permission và policy liên quan.
- Phân biệt thuộc tính của danh tính với thuộc tính ngữ cảnh.
- Điều tra khi Evaluate và lời gọi API thật cho kết quả khác nhau.

Các ví dụ áp dụng cho nền tảng Keycloak quản lý danh tính tập trung và phân quyền đa tenant, không phụ thuộc ngôn ngữ hay framework.

## 1. Evaluate kiểm tra câu hỏi nào?

Câu hỏi cần đánh giá là:

```text
Với danh tính S, client C và ngữ cảnh X,
các policy hiện tại có cho phép hành động A trên tài nguyên R không?
```

Ví dụ:

```text
S = người dùng Minh
C = finance-portal
X = các thuộc tính được policy sử dụng
A = export
R = báo cáo tài chính tenant A
```

Một kết quả cho phép chỉ có ý nghĩa với đầu vào và cấu hình đã được đánh giá. Không thể suy ra rằng Minh được xuất mọi tài nguyên, được dùng mọi client hoặc vẫn có quyền sau khi nhóm và role thay đổi.

Theo [tài liệu Policy Evaluation Tool của Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-evaluation-tool-overview.adoc), tab Evaluate khi chỉnh resource server hỗ trợ ba nhóm đầu vào:

| Nhóm đầu vào | Vai trò |
|---|---|
| Identity Information | Chọn thông tin danh tính đang yêu cầu quyền |
| Contextual Information | Bổ sung thuộc tính vào ngữ cảnh đánh giá |
| Permissions | Chọn resource và scope cần yêu cầu |

Các nhãn chi tiết và cách trình bày kết quả có thể khác giữa các phiên bản. Cần dùng giao diện của resource server đang kiểm tra, không chỉ nhìn một màn hình quản trị người dùng có tên tương tự.

## 2. Chuẩn bị mô hình và kết quả mong đợi trước khi bấm Evaluate

Giả sử resource server `report-api` có:

| Thành phần | Giá trị minh họa |
|---|---|
| Resource | `tenant-a-financial-report` |
| Resource đối chứng | `tenant-b-financial-report` |
| Scope đọc | `view` |
| Scope xuất | `export` |
| Role cần để xuất | Client role `report-exporter` của `report-api` |
| Group được phép | `/tenants/tenant-a/finance` |
| Client được phép | `finance-portal` |

Yêu cầu cho nhánh xuất thông thường:

```text
ExportTenantA = HasExporterRole
                AND InTenantAFinance
                AND UsesApprovedClient
```

Giả định permission xuất báo cáo tenant A đã liên kết đúng các policy này, và API bảo vệ đúng tài nguyên. Ví dụ này mô tả mô hình cần chuẩn bị; các tên trên không phải cấu hình mặc định của Keycloak.

Chuẩn bị các danh tính thử nghiệm có chủ đích:

| Người dùng thử nghiệm | Role xuất | Membership | Mục đích |
|---|---|---|---|
| Minh | Có | Finance tenant A | Ca cơ sở có thể được phép |
| Lan | Không | Finance tenant A | Cô lập điều kiện thiếu role |
| Bình | Có | Finance tenant B | Cô lập ranh giới tổ chức |
| An | Có | Nhóm con của Finance tenant A | Kiểm tra phạm vi nhóm con |

Không dùng tài khoản quản trị có nhiều quyền làm danh tính duy nhất. Một tài khoản đặc quyền có thể được cấp quyền qua nhánh khác, che khuất lỗi trong nhánh đang định kiểm tra.

Trước mỗi ca, ghi kết quả mong đợi bằng ngôn ngữ nghiệp vụ. Nếu chỉ nhìn kết quả công cụ rồi gọi kết quả đó là “đúng”, quá trình kiểm tra không còn khả năng phát hiện policy viết sai.

## 3. Thiết lập danh tính: user, client và role không thể thay thế nhau

### 3.1. Chọn đúng user

Danh tính cần đánh giá là người dùng đang yêu cầu quyền, không mặc định là người quản trị đăng nhập Admin Console.

Đối chiếu realm, định danh tài khoản và các membership liên quan. Tên hiển thị giống nhau có thể khiến chọn nhầm người dùng thử nghiệm. Nếu dùng người dùng từ nguồn liên kết, cũng cần biết membership và role phục vụ policy được lấy từ đâu.

Nếu phiên bản có ô thêm hoặc chọn role trong phần mô phỏng, hãy ghi rõ role nào do công cụ cung cấp cho ca thử, role nào đến từ cấu hình tài khoản. Việc chọn một giả định trong Evaluate không phải bằng chứng rằng token của người dùng thật sẽ mang đúng giả định đó.

### 3.2. Chọn đúng client trong ngữ cảnh đánh giá

Client là một đầu vào quan trọng nếu có Client policy hoặc role thuộc miền client. Resource server sở hữu chính sách và ứng dụng yêu cầu quyền có thể là hai đối tượng khác nhau.

Trong ví dụ:

```text
Resource server chứa cấu hình: report-api
Ứng dụng đang yêu cầu quyền: finance-portal
```

Không mặc định chọn `report-api` ở mọi ô Client chỉ vì đang mở cấu hình của nó. Hãy đối chiếu ý nghĩa trường trên phiên bản đang chạy và luồng thật mà bạn muốn mô phỏng.

Với luồng có backend trung gian, token exchange hoặc service account, cần xác định principal và client mà cơ chế đánh giá thực sự thấy. Token của máy không tự trở thành danh tính người dùng chỉ vì ca Evaluate chọn một user có quyền.

### 3.3. Biết policy lấy role từ đâu

Role policy có thể kiểm tra role từ token hoặc từ nguồn role của người dùng khi bật `Fetch Roles`; realm role và client role cũng là hai miền khác nhau. Cấu hình này được mô tả trong [tài liệu Role policy](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-role-policy.adoc).

Do đó, khi ca mô phỏng cho phép nhưng API thật bị từ chối, một giả thuyết cần kiểm tra là token thật không mang role mà Evaluate đang sử dụng. Hãy kiểm tra role scope mappings và mapper trước khi đổi policy thành rộng hơn.

Ngược lại, nếu đã bật Fetch Roles theo thiết kế, việc chỉ nhìn token có thể chưa giải thích đầy đủ quyết định. Hồ sơ kiểm chứng cần ghi cả nguồn quyền mà policy sử dụng.

## 4. Thiết lập resource và scope: kiểm tra đúng hành động trên đúng đối tượng

Trong phần Permissions, bắt đầu bằng một resource và một scope cụ thể:

```text
Resource = tenant-a-financial-report
Scope = export
```

Sau khi thêm yêu cầu quyền đó, kiểm tra lại danh sách trước khi đánh giá. Chọn `view` rồi kết luận về `export` là một lỗi phương pháp, vì hai scope có thể liên kết các permission khác nhau.

Một số resource có thể biểu diễn loại tài nguyên, trong khi resource khác biểu diễn một instance. Cần biết mô hình đang dùng. Policy cho loại “báo cáo” không tự chứng minh rằng dữ liệu của từng tenant đã được lọc đúng tại API.

Tài liệu Keycloak mô tả rằng thêm yêu cầu mà không chỉ định Resources hoặc Scopes có thể mô phỏng toàn bộ tài nguyên và scope được bảo vệ. Vì vậy, để trống không nên được hiểu là “không yêu cầu quyền nào”. Với ca chẩn đoán đầu tiên, chọn rõ đối tượng giúp kết quả dễ giải thích hơn.

Khi đã hiểu một cặp resource/scope, có thể mở rộng sang:

- Cùng resource nhưng scope khác.
- Cùng scope nhưng resource thuộc tenant khác.
- Nhiều resource hoặc scope trong một lần đánh giá.

Với đánh giá nhiều quyền, phải đọc kết quả của từng quyền. Một kết quả dương ở một scope không chứng minh tất cả quyền trong danh sách đều được cấp.

## 5. Thiết lập ngữ cảnh: thêm dữ liệu chưa có nghĩa policy sẽ sử dụng dữ liệu đó

Contextual Information cho phép bổ sung thuộc tính ngữ cảnh cho ca mô phỏng. Nhưng một thuộc tính chỉ ảnh hưởng kết quả nếu policy đang đọc đúng khóa, đúng nguồn và đúng kiểu dữ liệu.

Ví dụ một hệ thống đã có policy kiểm tra mạng tin cậy với hợp đồng:

```text
Policy NetworkAllowed đọc thuộc tính ngữ cảnh request.network_zone.
Giá trị corp được chấp nhận.
Giá trị khác hoặc thiếu thuộc tính bị từ chối.
```

Đây là policy minh họa của ứng dụng, không phải khẳng định rằng Keycloak mặc định có khóa hoặc provider tên `NetworkAllowed`. Trước khi chạy ca thử, phải có cơ chế policy hỗ trợ việc đọc và đánh giá thuộc tính đó.

Các ca ngữ cảnh có thể là:

| Ca | Khóa | Giá trị | Kỳ vọng của NetworkAllowed |
|---|---|---|---|
| C1 | `request.network_zone` | `corp` | Điều kiện mạng đạt |
| C2 | `request.network_zone` | `external` | Điều kiện mạng không đạt |
| C3 | Không cung cấp | Không có | Từ chối theo hợp đồng |
| C4 | `request.networkZone` | `corp` | Không được nhầm với khóa đúng |

Nếu C1 và C2 có cùng kết quả, chưa thể kết luận Keycloak bỏ qua ngữ cảnh. Cần kiểm tra policy có chạy không, có đọc đúng nguồn không và có nhánh khác cấp quyền không.

### 5.1. Phân biệt ba nơi chứa thuộc tính

| Nơi chứa | Ví dụ | Điểm cần kiểm tra |
|---|---|---|
| Danh tính | Role, claim `department` trong access token | Nguồn claim, mapper, chủ thể và client scope |
| Resource | Tenant, chủ sở hữu hoặc mức bảo mật của resource đã đăng ký | Giá trị resource và cách đồng bộ với dữ liệu thật |
| Ngữ cảnh | Thuộc tính môi trường hoặc thông tin đánh giá bổ sung | Nguồn tạo, độ tin cậy và policy nào đọc |

Đưa `department=finance` vào ngữ cảnh không tự tạo claim danh tính `department`. Đưa `tenant_id=tenant-a` vào mô phỏng không tự chuyển tài nguyên tenant B thành tài nguyên tenant A.

Tài liệu về evaluation context liệt kê một số thuộc tính môi trường như `kc.client.network.ip_address`, `kc.client.id` và `kc.realm.name`, đồng thời phân biệt identity được tạo từ token với execution context. Xem [tài liệu evaluation context](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-evaluation-api.adoc).

Không mặc định mọi provider đều dùng mọi thuộc tính trong bảng tài liệu hoặc cho phép ghi đè mọi giá trị. Đặc biệt, nhập một chuỗi “thời gian” tùy chọn không phải cách bảo đảm mọi Time policy được mô phỏng ở thời điểm đó; cần kiểm tra provider và phiên bản hỗ trợ cách kiểm thử nào.

### 5.2. Ngữ cảnh mô phỏng không chứng minh độ tin cậy lúc chạy thật

Trong Evaluate, người quản trị chủ động nhập giá trị giả định. Trong production, cần trả lời ai được phép tạo giá trị đó.

Với `request.network_zone=corp`, nếu frontend có thể tự gửi `corp` mà API tin ngay, chính sách có thể cho phép theo dữ liệu giả mạo. Tích hợp thật cần một nguồn đã kiểm chứng, chẳng hạn thành phần mạng được tin cậy xác định vùng mạng theo thiết kế.

Tương tự, địa chỉ IP qua reverse proxy phụ thuộc cách xử lý proxy headers và danh sách proxy tin cậy. Không thể suy từ một ca mô phỏng địa chỉ nội bộ rằng đường truyền thực tế chống giả mạo địa chỉ đã đúng.

## 6. Chạy một ca cơ sở và đọc từ quyết định cuối xuống điều kiện

Quy trình khái niệm trên Admin Console:

1. Chọn đúng realm và client đóng vai resource server.
2. Mở phần Authorization, sau đó chọn Evaluate.
3. Thiết lập danh tính và client theo ca thử đã định nghĩa.
4. Thêm thuộc tính ngữ cảnh nếu policy cần.
5. Thêm đúng resource và scope vào yêu cầu quyền.
6. Kiểm tra lại đầu vào và bấm Evaluate.
7. Mở chi tiết kết quả theo khả năng giao diện của phiên bản đang dùng.

Với ca cơ sở Minh–finance-portal–tenant A–export, kỳ vọng là cho phép nếu các điều kiện và nguồn dữ liệu đúng với giả định.

Đọc kết quả theo thứ tự:

- Quyền cuối cùng cho cặp resource/scope đang quan tâm là gì?
- Permission nào được áp dụng cho quyền đó?
- Policy thành phần nào cho phép, policy nào từ chối?
- Logic phủ định và decision strategy kết hợp chúng ra sao?
- Có permission khác cùng cấp quyền mà trước đó chưa được tính đến không?

Các nhãn như `PERMIT`, `DENY`, `GRANT` hoặc cách trình bày cây chi tiết có thể khác theo giao diện và loại kết quả. Quan trọng là phân biệt kết quả của một policy thành phần với quyền cuối cùng được cấp.

Nếu giao diện có hiển thị token hoặc tập quyền phát sinh, chỉ dùng như bằng chứng cho ca mô phỏng. Không đưa token đó vào báo cáo công khai hoặc coi nó là token của phiên đăng nhập thật của người dùng.

## 7. Đổi một yếu tố mỗi lần để xác định nguyên nhân

Sau ca cơ sở, chạy các ca đối chứng:

| Mã | Thay đổi so với ca cơ sở | Kỳ vọng |
|---|---|---|
| E01 | Không thay đổi | Cho phép |
| E02 | Đổi sang Lan thiếu role xuất | Từ chối |
| E03 | Đổi sang Bình chỉ thuộc Finance tenant B | Từ chối |
| E04 | Dùng client ngoài danh sách được duyệt | Từ chối |
| E05 | Yêu cầu resource của tenant B | Không được suy quyền từ ca tenant A |
| E06 | Đổi scope từ export sang view | Theo chính sách view đã định nghĩa riêng |
| E07 | Dùng thành viên nhóm con Finance tenant A | Theo chủ ý của Extend to Children |

Nếu bổ sung policy NetworkAllowed vào nhánh AND, thêm ca ngữ cảnh corp, external và thiếu khóa. Chỉ đưa các ca này vào kỳ vọng khi policy đọc ngữ cảnh đã được triển khai và liên kết với permission.

Group policy có thể dựa trên group membership hoặc Groups Claim theo cấu hình và phiên bản; phạm vi nhóm con phụ thuộc `Extend to Children`. Đây là các yếu tố cần ghi trong ca E07, theo [tài liệu Group policy](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-group-policy.adoc).

Không sửa cả user, resource, client và ngữ cảnh trong cùng một bước rồi kết luận một role nào đó là nguyên nhân. Khi nhiều yếu tố thay đổi, kết quả khác đi không cho biết điều kiện nào đã gây ra khác biệt.

## 8. Dùng Evaluate để phát hiện lỗi AND/OR và nhánh cấp quyền ngoài dự kiến

Giả sử E02, E03 và E04 đều được phép dù mỗi ca thiếu một điều kiện bắt buộc. Một giả thuyết là policy aggregate đang dùng cách kết hợp OR.

Với aggregated policy, `Unanimous` cần mọi policy thành phần cho kết quả dương; `Affirmative` cần ít nhất một kết quả dương; `Consensus` so số lượng kết quả dương và âm. Xem [tài liệu decision strategy](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-aggregated-policy.adoc).

Sơ đồ chẩn đoán:

```mermaid
flowchart TD
    S[Ca thử cho phép ngoài kỳ vọng] --> I{Đầu vào đúng ca cần kiểm tra?}
    I -->|Không| F[Sửa đầu vào và chạy lại]
    I -->|Có| P{Permission dự kiến có áp dụng?}
    P -->|Không| M[Kiểm tra resource, scope và liên kết permission]
    P -->|Có| C[Đọc kết quả từng policy thành phần]
    C --> A[Kiểm tra AND, OR và Logic phủ định]
    A --> O[Kiểm tra permission hoặc nhánh khác đang cấp quyền]
    O --> R[Sửa mô hình có chủ đích và chạy lại toàn bộ ca liên quan]
```

Một policy từ chối không bảo đảm quyền cuối cùng bị từ chối nếu mô hình có nhánh khác cho phép. Ngược lại, một policy thành phần cho phép không đủ để kết luận quyền cuối cùng được cấp.

Không sửa lỗi bằng cách thử ngẫu nhiên `Positive`, `Negative` hoặc đổi chiến lược đến khi một màn hình hiện màu mong muốn. Trước tiên hãy viết biểu thức nghiệp vụ, sau đó đối chiếu cấu hình và kiểm chứng từng trường hợp.

## 9. Khi Evaluate khác với API thật

Evaluate thành công chứng minh một quyết định với đầu vào mô phỏng. Lời gọi thật còn đi qua xác thực token, truyền ngữ cảnh, yêu cầu quyền, cache và điểm thực thi tại API.

| Hiện tượng | Những giả thuyết cần kiểm tra |
|---|---|
| Evaluate cho phép, API từ chối | Token sai audience, hết hạn, thiếu role/claim, khác client, thiếu scope hoặc khác ngữ cảnh |
| Evaluate từ chối, API vẫn trả dữ liệu | API chưa thực thi quyền, endpoint bị bỏ sót, nhánh fallback hoặc cache đang mở quyền |
| Cùng user nhưng hai client có kết quả khác | Role scope mappings, mapper, Client policy hoặc luồng truyền danh tính khác nhau |
| Chuyển nhóm nhưng API chưa đổi quyết định | Token/claim cũ, nguồn membership, cache hoặc quyền đã được cấp trước đó |
| Cùng ca nhưng kết quả khác giữa môi trường | Khác realm, resource ID, policy, dữ liệu nhóm/role, thời gian hoặc cấu hình provider |

Cách đối chiếu hữu ích:

1. Ghi issuer, subject, client và audience của token thật sau khi xác minh.
2. Ghi resource ID và scope mà tích hợp thực tế yêu cầu.
3. So sánh claim danh tính, resource attributes và context mà policy sử dụng.
4. So sánh phiên bản cấu hình và thời điểm đánh giá.
5. Theo dõi kết quả tại API: quyền được dùng cho đúng resource/action hay chỉ kiểm tra “có token”.

Một RPT hoặc quyết định đã cache có thể mang quyền được đánh giá trước khi cấu hình thay đổi. Vì vậy, phải ghi nhận thời điểm cấp quyền và thời gian tái sử dụng. Không gọi một ca thất bại là “Keycloak không cập nhật” khi chưa phân biệt quyết định mới với quyền đang được dùng lại.

Các mã HTTP cũng không tương đương trực tiếp với một policy duy nhất. `401` có thể xuất phát từ xác thực token; `403` có thể từ chính sách ở gateway hoặc API; lỗi nghiệp vụ có thể xuất hiện sau khi authorization đã cho phép. Cần mã tương quan và log đủ để xác định tầng đưa ra quyết định.

## 10. Lưu ca kiểm chứng để thay đổi policy có thể được rà soát

Một hồ sơ ca kiểm chứng nên có đầu vào, kỳ vọng, kết quả và lý do. Ví dụ dưới đây là định dạng tài liệu minh họa, không phải schema cấu hình hoặc request REST của Keycloak:

```yaml
caseId: report-export-E03
purpose: Không mở quyền xuất tenant A cho thành viên tenant B
realm: workforce-test
resourceServer: report-api
identity:
  userReference: test-user-binh
  requestingClient: finance-portal
requestedPermission:
  resourceReference: tenant-a-financial-report
  scope: export
context: {}
expectedDecision: DENY
expectedReason: Không thuộc nhóm Finance tenant A
policyRevision: report-export-v3
actualDecision: CHUA_CHAY
```

Trong thực tế, thêm thời điểm, phiên bản Keycloak, nguồn dữ liệu và liên kết cấu hình được rà soát. Không lưu secret hay bearer token đầy đủ trong bộ ca.

Khi một policy được tái sử dụng cho nhiều permission, cần chạy lại ca ở những permission bị ảnh hưởng. Không chỉ chạy ca vừa sửa. Các ca biên như thiếu thuộc tính, nhóm con, sai client, resource khác tenant và thời điểm sát cửa sổ đóng thường có giá trị hơn việc lặp lại nhiều ca được phép tương tự nhau.

Có thể phát triển các ca này thành kiểm thử tự động tại tầng tích hợp phù hợp sau khi đã hiểu chính xác đầu vào và giao thức của phiên bản triển khai. Mục tiêu là giữ được ý nghĩa nghiệp vụ trong các lần thay đổi, không chỉ chứng minh công cụ trả về một phản hồi thành công.

Evaluate được sử dụng hiệu quả khi mỗi kết quả đều gắn với một giả thuyết rõ ràng: danh tính nào, ngữ cảnh nào, quyền nào và vì sao phải cho phép hoặc từ chối. Từ đó, công cụ giúp giải thích mô hình chính sách; kiểm chứng tại API xác nhận mô hình đó thực sự bảo vệ dữ liệu trong luồng chạy thật.