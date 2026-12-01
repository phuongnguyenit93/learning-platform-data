# LDAP filter anomaly: giám sát bất thường truy vấn LDAP để phát hiện injection và lạm dụng directory

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **LDAP search filter** là gì, phân biệt cú pháp filter với giá trị thuộc tính, **Distinguished Name (DN)**, search base, scope và controls.
2. Nhận diện các dấu hiệu bất thường như **filter malformed, operator khác baseline, wildcard bất thường, substring search đột biến, OR quá rộng, độ sâu/độ dài lớn, result count tăng và query latency bất thường**.
3. Phân biệt **LDAP filter injection** với **truy vấn LDAP hợp lệ nhưng quá rộng/đắt** và với **lỗi cấu hình quyền thư mục**.
4. Thiết kế telemetry có phân loại nguồn, operation, query shape, result code, page size, duration, entry count và request correlation nhưng **không làm lộ bind password/PII/raw filters**.
5. Sử dụng **RFC 4515 value escaping** và safe filter builder, không áp dụng nhầm DN escaping hay dựa vào blacklist meta-character.
6. Phân tích vì sao **dấu `*`, `(|...)` hoặc `(!...)`** có thể hợp lệ trong filter do ứng dụng sở hữu nhưng bất thường nếu chúng xuất hiện ở vị trí **giá trị người dùng**.
7. Phối hợp **phát hiện**, **ngăn chặn ở source**, **least-privilege directory ACL**, **search base/scope allowlist**, size/time budgets và request-rate controls.
8. Xây dựng dashboard/SIEM detections có **baseline theo endpoint/service identity** và xử lý false positives thay vì kết luận mọi lỗi LDAP đều là tấn công.
9. Kiểm thử xuyên suốt từ HTTP input tới LDAP library, directory server, response và audit, bao gồm biến thể escaped/unescaped, Unicode, paging, lỗi xác thực và nested filters.
10. Triển khai runbook điều tra sự cố bảo toàn quyền riêng tư, tránh tự gửi raw filters, credentials hay PII vào ticket và hệ thống observability.

## 1. LDAP filter anomaly là gì?

**LDAP (Lightweight Directory Access Protocol)** thường dùng để tìm user, group, device, entitlement và các đối tượng thư mục. Một **LDAP search filter** là biểu thức logic mô tả điều kiện chọn entry. Ví dụ:

```text
(uid=alice)
(&(objectClass=person)(uid=alice))
(|(uid=alice)(mail=alice@example.test))
(&(objectClass=person)(!(accountStatus=disabled)))
```

**LDAP filter anomaly** là hiện tượng **hình dạng, dữ liệu, tần suất, kết quả hoặc chi phí** của những filter/search operations lệch khỏi điều được phép hoặc **baseline vận hành** của một client/service.

Ví dụ một endpoint `GET /users?username=...` thường chỉ phát ra filter dạng:

```text
(&(objectClass=person)(uid=<escaped-username>))
```

Nếu telemetry cho thấy endpoint đó đột ngột phát ra **OR filter nhiều nhánh, substring query dẫn đầu bằng wildcard, search trả hàng nghìn entries, hoặc parse errors tăng**, cần điều tra. Nhưng đó **chưa phải bằng chứng đủ** rằng có injection: code rollout, directory schema change, data migration và legitimate admin search cũng có thể tạo hình dạng khác.

**Mục tiêu của monitoring:** phát hiện sớm các đường dữ liệu đi từ input không tin cậy tới LDAP search semantics, đánh giá tác động, phản ứng phù hợp, và cung cấp tín hiệu để sửa root cause.

Monitoring không thay cho **đúng API xây filter, schema validation, directory ACL và authorization**.

## 2. Bối cảnh của module Injection Prevention

Injection xảy ra khi **dữ liệu không tin cậy** được diễn giải thành **cú pháp/lệnh** thay vì chỉ là giá trị dữ liệu. Với LDAP search:

```text
Input từ HTTP / message / DB / job
  -> application constructs LDAP filter
  -> LDAP server parses filter syntax
  -> directory returns matching entries
```

Nếu code **nối chuỗi trực tiếp** input vào filter, một phần input có thể thay đổi **operator và cấu trúc logic** của truy vấn.

Nhưng “anomaly” là khái niệm **rộng hơn injection**. Một filter hợp cú pháp, được sinh từ code trusted và parameterized/escaped đúng, vẫn có thể:

- Quét subtree quá lớn.
- Trả quá nhiều group members.
- Dùng substring match khiến index kém hiệu quả.
- Tạo fan-out từ nhiều OR clauses.
- Yêu cầu nhiều attributes không cần thiết.
- Gây tìm kiếm lâu hoặc đánh vào endpoint nhiều lần.
- Đọc dữ liệu ngoài quyền do directory ACL hoặc application authorization sai.

Vì thế **monitoring vừa hỗ trợ security detection, vừa hỗ trợ availability và data governance**; muốn phân loại chính xác phải biết **source, expected query shape, role, search base/scope và business action**.

## 3. LDAP search filter không phải DN hay toàn bộ search request

Một LDAP search request thường gồm nhiều thành phần:

| Thành phần | Ví dụ | Ý nghĩa bảo mật |
| --- | --- | --- |
| **Search base DN** | `ou=people,dc=example,dc=test` | Cây đối tượng có thể tìm kiếm |
| **Search scope** | `BASE`, `ONELEVEL`, `SUBTREE` | Phạm vi độ sâu của tìm kiếm |
| **Filter** | `(&(objectClass=person)(uid=alice))` | Điều kiện chọn entries |
| **Requested attributes** | `uid`, `cn`, `mail` | Trường được trả về, có thể nhạy cảm |
| **Size limit** | `50` | Số entries tối đa theo request/server behavior |
| **Time limit** | `3s` | Giới hạn thời gian server search |
| **Controls** | Paged Results, server-side sort... | Có thể thay cách và chi phí truy vấn |
| **Bind identity** | Service account cụ thể | Directory ACL xác định quyền |
| **Referrals / dereferencing** | Theo cấu hình | Có thể mở rộng truy cập/routing |

**Một filter có dấu hiệu bất thường chưa đủ để hiểu toàn bộ tác động.** Ví dụ filter `(objectClass=*)` dưới search base một entry với scope BASE thường khác hẳn cùng filter ở root directory với scope SUBTREE.

Tương tự, filter có vẻ cụ thể nhưng caller yêu cầu attribute bí mật qua service identity quá đặc quyền có thể là data exposure. Monitoring nên quan sát **search operation tổng thể**, không chỉ raw filter text.

## 4. Cú pháp filter LDAP cơ bản

Cú pháp biểu diễn chuỗi LDAP filter thường liên quan **RFC 4515**. Một vài dạng chính:

```text
(attribute=value)                  # equality
(attribute=*)                      # attribute presence
(attribute=prefix*)                # substring
(&(condition1)(condition2))        # AND
(|(condition1)(condition2))        # OR
(!(condition))                     # NOT
(attribute>=value)                 # greater-or-equal
(attribute<=value)                 # less-or-equal
(attribute~=value)                 # approx match (server/schema-dependent)
```

Có thêm **extensible match** và matching rules được directory implementation hỗ trợ. Không phải mọi attribute cho phép mọi matching operator, và semantics tùy schema, matching rules, server và indices.

**Quan trọng cho detection:**

- `&`, `|`, `!` là **operator nodes** ở vị trí cú pháp xác định.
- `*` có thể biểu thị **presence/substrings**, nhưng cũng có thể là một **ký tự literal** nếu được escape đúng trong assertion value.
- Các ký tự `(`, `)` là filter grouping syntax, nhưng cũng có thể là dữ liệu trong giá trị sau escaping.
- Số lượng operator nodes, depth, substring count và broad-match patterns là tín hiệu **query shape** hữu ích.
- Một filter do admin console thiết kế có OR/NOT nhiều nhánh là bình thường; một lookup `uid` đơn giản phát ra chúng có thể bất thường.

**Không tạo detector kiểu “tất cả filter có dấu ngoặc là tấn công”**: mọi filter hợp lệ ở string representation đều có cấu trúc ngoặc.

## 5. RFC 4515 escaping: operator syntax khác assertion value

Các ký tự đặc biệt ở **assertion value** có thể cần được escape:

| Ký tự giá trị | Escape trong LDAP filter string |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL (U+0000) | `\00` |

Ở đây `\2a` là ba ký tự văn bản backslash + `2a` trong **filter string**, biểu diễn octet `*` như **literal value**, không làm wildcard operator.

Ví dụ muốn tìm `uid` có giá trị literal `an*test`:

```text
(uid=an\2atest)
```

Dấu `*` trong giá trị đã được encode theo quy tắc filter nên **không** là substring wildcard.

**Nhưng:**

1. Escaping là bảo vệ **giá trị bên trong filter**, không phải cách đưa arbitrary attribute name/operator/filter fragment từ client vào cú pháp.
2. DN/RDN escaping **khác** filter value escaping; không thay thế cho nhau.
3. Cần dùng đúng thư viện cho schema/filter của runtime thay vì tự đặt chuỗi `replace` đơn lẻ.
4. Không double-escape: giá trị đã bị escape có thể bị thay ngữ nghĩa nếu encode thêm.
5. LDAP filter escaping không thay directory ACL, result size/time budgets hoặc object-level authorization.
6. Việc một filter chứa escaped octets không tự là anomaly: usernames, CN hoặc mail attributes có thể có ký tự đặc biệt hợp lệ.

## 6. Ví dụ giá trị chứa ký tự đặc biệt không phải tấn công

Những giá trị hiển thị/họ tên có thể hoàn toàn hợp lệ:

```text
Display name:  An (Team R&D)
Username:      r&d*ops
Department:    Platform\Infrastructure
```

Nếu ứng dụng tìm theo `uid` hoặc `cn`, một encoder đúng sẽ giữ nguyên **giá trị logic** nhưng thay phần biểu diễn cần thiết trong filter.

```text
Input logical value:     r&d*ops
LDAP assertion value:    r&d\2aops
Full filter:             (uid=r&d\2aops)
```

Một detector chỉ tìm raw pattern `\2a` có thể báo nhầm mọi user có dấu sao hợp lệ. Ngược lại, nếu raw value không được escape và sinh wildcard trong filter, filter shape có thể đổi **về mặt cấu trúc**.

Để giảm false positives, so sánh:

- **Query template được server sở hữu** theo endpoint/operation.
- **AST/filter structure** cuối cùng (nếu có parser an toàn ở application/adapter).
- **Provenance của từng segment**: operator từ code hay từ input.
- **Result count, duration, scan scope** so với baseline.
- **Validation/escaping outcome** từ filter builder.

Không giữ raw username/password trong telemetry chỉ để tìm vài ký tự đáng ngờ.

## 7. LDAP filter injection: source và sink

Ví dụ anti-pattern:

```python
# KHÔNG AN TOÀN: username từ request bị nối vào filter syntax.
def unsafe_filter(username: str) -> str:
    return "(&(objectClass=person)(uid=" + username + "))"
```

Nếu `username` chứa cú pháp dành cho filter parser, ứng dụng có thể tạo filter khác với lookup `uid` mong muốn, hoặc tạo filter lỗi. Một số payload làm search broad, một số chỉ gây syntax error.

**Không cần cung cấp payload khai thác đầy đủ** để nhận ra vấn đề. Hãy quan sát chỗ quyết định:

```text
Constant prefix with uid=
  + untrusted assertion value
  + constant suffix
= filter text (có thể bị parser hiểu sai nếu value chưa escaped)
```

Phòng vệ chủ động là **escape assertion value** bằng API phù hợp; nếu client được chọn cấu trúc truy vấn, chọn từ **enum/typed filter builder** được kiểm soát.

Monitoring giúp phát hiện những endpoint chưa áp đúng phòng vệ, nhưng **không nên dùng SIEM alert như cơ chế chống injection duy nhất**.

## 8. Python ldap3: tạo filter giá trị an toàn

Với thư viện `ldap3`, có helper `escape_filter_chars` để encode giá trị cho filter. Ví dụ:

```python
from ldap3.utils.conv import escape_filter_chars


def user_lookup_filter(username: str) -> str:
    if not isinstance(username, str):
        raise TypeError("username phải là string")
    if len(username) < 1 or len(username) > 128:
        raise ValueError("username ngoài phạm vi cho phép")

    safe_value = escape_filter_chars(username)
    return f"(&(objectClass=person)(uid={safe_value}))"
```

Lưu ý:

- Các operator `&`, equality assertion và attribute `uid` là **source tĩnh do server sở hữu**.
- Chỉ **assertion value** được escaped. Nó không trở thành operator mới.
- `username` là input chưa tin cậy, nhưng việc input chứa dấu sao/dấu ngoặc không tự là lý do cấm nếu business cho phép.
- Độ dài 128 chỉ là **contract ví dụ**; policy thực tế phụ thuộc schema directory.
- Không truyền một **filter fragment** có sẵn từ HTTP vào `escape_filter_chars` rồi cho client quyết định cả filter AST.
- `escape_filter_chars` không phải API escape DN. Nếu xây DN/RDN, cần helper theo **DN grammar** riêng.
- Thư viện/runtime có thể thay đổi version; pin dependency và có integration tests đối chiếu behavior trên directory test được cấp phép.

**Không dùng user/password của bind identity làm search filter input**, và đừng log credentials khi xảy ra exception.

## 9. Cấu trúc filter cho phép phát hiện gì?

Một representation dạng AST minh họa:

```text
AND
├─ equality(objectClass, "person")
└─ equality(uid, "<user-value>")
```

Những chỉ số cấu trúc có thể trích ra mà **không giữ assertion values**:

- `operatorTypes`: AND, OR, NOT, equality, presence, substring, range, extensible.
- `maxDepth`: độ sâu nested boolean operators.
- `nodeCount`: số filter nodes tổng.
- `orBranchCount`: số nhánh OR.
- `attributeNames` đã được allowlist/nhóm theo schema, tránh raw attribute names từ client nếu nhạy cảm.
- `presenceCount`: số kiểm tra hiện diện `(attr=*)`.
- `substringCount` và `leadingWildcardCount`.
- `filterByteLength` và `estimatedCostClass` theo policy.
- `shapeId`: identifier chuẩn hóa cho approved template.
- `builderValidationOutcome`: accepted/rejected/unsupported.
- `escapeApplied` hoặc builder mode, do server ghi lại chứ không suy từ text.

Nếu parse filter thành AST, phải bảo đảm **parser độc lập chịu resource limits**. Đừng dùng một AST analyzer mới không có bounds để phân tích những filter dài hàng megabyte rồi gây DoS ở chính hệ thống giám sát.

**Không chuẩn hóa bằng cách xóa mọi nội dung trong ngoặc**: làm như vậy có thể xóa các operator thực sự và làm detector mất sự khác biệt quan trọng.

## 10. Nhận biết các lớp anomaly thay vì một quy tắc đơn

Có thể chia bất thường thành bốn nhóm:

| Nhóm | Tín hiệu | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Cú pháp** | Filter malformed, escape sai, parse error | Input có lọt vào filter grammar? |
| **Cấu trúc** | Unexpected OR/NOT, wildcards, depth, node count | Filter có lệch approved query template? |
| **Hành vi** | Result count, latency, resource use, paging bất thường | Query có scan/fan-out rộng hoặc abuse không? |
| **Ngữ cảnh** | Search base/scope/attributes/role ngoài policy | Caller có dùng directory capability ngoài quyền không? |

**Không coi bốn nhóm này tương đương nhau.** Một malformed filter thường chỉ khiến LDAP server trả protocol error, chưa chứng minh data leak. Một filter hợp cú pháp nhưng thiếu tenant/OU restriction có thể gây disclosure nghiêm trọng dù detector syntax không thấy gì.

Trước khi gửi cảnh báo nghiêm trọng, đối chiếu thêm:

- Endpoints/service identity.
- Schema/tenant context.
- Loại operation (login lookup vs admin search vs sync).
- Địa chỉ caller (nếu có trusted ingress information).
- Deployment/version/feature flag vừa thay.
- Directory server result code, matched entry count và latency.
- Các thành phần bảo vệ thực sự có chặn trước LDAP hay không.

## 11. Tín hiệu thứ nhất: filter malformed và parse errors

Một endpoint lookup đơn giản thường tạo filter hợp lệ. Nếu số lỗi cú pháp LDAP tăng sau requests chứa dữ liệu lạ, đó có thể là tín hiệu của **unsafe string concatenation**.

Ví dụ telemetry ở mức category:

```json
{
  "event": "ldap.search.failed",
  "operationId": "users.lookupByUid",
  "filterShapeId": "person_by_uid_v1",
  "outcome": "invalid_filter",
  "directoryResultCategory": "filter_syntax_error",
  "requestId": "req-731"
}
```

Đừng log:

```json
{
  "filter": "raw user-controlled LDAP filter with values",
  "username": "sensitive raw value",
  "bindPassword": "secret"
}
```

**Không phải mọi LDAP result code đều được gọi là “syntax error”.** Một số errors xảy ra vì schema, unsupported matching rule, ACL, unavailable server, referral behavior hoặc resource limits. Cần map mã theo DB/directory driver và version thật, không tự đoán.

False positives:

- Deployment có bug trong filter builder.
- Cấu hình nhóm/OU bị thay.
- Unicode/encoding incompatibility.
- Client được phép tìm theo cú pháp nâng cao nhưng validator cũ không hỗ trợ.
- Directory server nâng phiên bản hoặc thay schema.

**Không tạo alert từ một lỗi đơn lẻ với ngữ cảnh tối thiểu** trừ khi operation và risk level yêu cầu.

## 12. Tín hiệu thứ hai: operators không thuộc approved shape

Giả sử một API chỉ có query template:

```text
(&(objectClass=person)(uid=<value>))
```

Expected shape:

```json
{
  "operationId": "users.lookupByUid",
  "shapeId": "person_by_uid_v1",
  "operators": ["AND", "EQUALITY", "EQUALITY"],
  "maxDepth": 2,
  "wildcardCount": 0
}
```

Nếu filter thực tế phát ra `OR` hoặc `NOT` nodes, điều đó có thể cho thấy:

- Ứng dụng đã cho input ảnh hưởng tới cú pháp.
- Một code path không được ghi nhận đang dùng dynamic filter.
- Một rollout đổi query template.
- Một SDK/library/parser bug.
- Một admin query bị gắn sai operation ID.

**Detector tốt hơn** là so **approved AST shape** theo operation ID. Nó không chỉ dựa trên chữ `|` hoặc `!` xuất hiện ở raw HTTP value.

Nếu ứng dụng dùng **query builder** tạo filter trực tiếp từ typed AST, builder có thể emit `shapeId` và metrics cấu trúc mà không cần parse raw filter lần nữa. Telemetry có provenance đáng tin hơn khi emit tại lớp có quyền xây query.

## 13. Tín hiệu thứ ba: wildcard, presence và substring search

Dấu sao `*` trong filter có thể là:

- Presence filter: `(mail=*)`.
- Substring filter: `(cn=Ann*)` hoặc `(cn=*Ann*)`.
- Literal asterisk trong assertion value khi escaped: `(uid=an\2atest)`.

Chính **cấu trúc parse** quyết định nó mang nghĩa gì. Một search hợp lệ trên admin directory có thể dùng substring; một exact uid lookup thì không.

Những bất thường cần xem:

1. Exact-match operation bỗng có presence/substring match.
2. Leading wildcard xuất hiện nhiều trong endpoint trước đây chỉ prefix search.
3. Số wildcard/substrings trên mỗi request tăng bất thường.
4. Query broad trả nhiều entries nhưng client chỉ cần một user.
5. Result size nhỏ nhưng latency/scan cost cao.
6. Request batch với rất nhiều substring searches nhằm làm quá tải directory.
7. Attribute có index kém bị dùng trong wildcard search.

**Không suy luận rằng mọi wildcard đều là injection.** Search UI tìm theo tên có thể cố ý dùng substring; tốt hơn là cấp nó một **operation ID riêng, budget và baseline**.

## 14. Tín hiệu thứ tư: OR branching, filter depth và node count

Một filter OR lớn có thể hợp lệ cho truy vấn batch:

```text
(|(uid=user-a)(uid=user-b)(uid=user-c))
```

Nhưng nếu ứng dụng thường lookup một user mỗi request, việc phát ra nhiều OR branches có thể là dấu hiệu **input điều khiển cấu trúc** hoặc **query amplification**.

Các chỉ số:

- `orBranches`: số điều kiện OR sau normalization.
- `maxDepth`: độ lồng của AND/OR/NOT.
- `nodeCount`: tổng operator/assertion nodes.
- `filterBytes`: độ dài filter UTF-8.
- `distinctAttributes`: số loại attribute được tham chiếu.
- `filterTemplateId`: template approved.

**Giới hạn độ sâu không đủ**: một OR rộng một tầng với hàng nghìn nhánh vẫn có thể gây parse/search cost lớn. Giới hạn tổng nodes và filter bytes hỗ trợ depth budget.

Đối với batch lookup hợp pháp, dùng explicit **max IDs per batch** và pagination/quota. Không cho client gửi arbitrary LDAP filter tree chỉ vì UI cần tìm nhiều người.

## 15. Tín hiệu thứ năm: result count, scanned entries và latency

Một query đáng nghi không nhất thiết gây lỗi syntax. Một filter injection có thể vẫn hợp lệ nhưng trả **quá nhiều entries**; một query hợp pháp nhưng thiếu index cũng có thể chậm.

Telemetry vận hành nên đo (khi platform cho phép):

- `returnedEntryCount`.
- `durationMs` từ client và server.
- `resultCodeCategory`.
- `timeLimitExceeded` hoặc `sizeLimitExceeded`.
- `pageCount`/`requestedPageSize` nếu có Paged Results.
- `estimatedEntriesExamined`, `searchCandidates`, `indexHit` nếu directory server cung cấp metrics đáng tin.
- `backendQueueTimeMs` hoặc connection-pool saturation.
- Per-operation/tenant/requestor rate và concurrency.

**Không phải mọi LDAP server đều cung cấp scanned entries, index usage hoặc identical diagnostic format**. Nếu không có, không giả định hoặc phát minh chỉ số; dùng những metrics được instrument thật.

Một response trả **0 entries** nhưng mất nhiều giây cũng có thể là dấu hiệu expensive search. Ngược lại, một indexed search trả 1.000 entries có thể là use case được phép của batch admin operation.

## 16. Search base, scope, attributes và controls là một phần của anomaly

Filter không tồn tại độc lập:

```text
Case A:
  base: ou=employees,dc=example,dc=test
  scope: ONELEVEL
  filter: (uid=alice)
  attributes: uid, cn
  sizeLimit: 1

Case B:
  base: dc=example,dc=test
  scope: SUBTREE
  filter: (uid=alice)
  attributes: *
  sizeLimit: large
```

Cùng filter nhưng phạm vi truy vấn và rủi ro dữ liệu có thể khác:

- `base DN` có thể mở rộng từ một OU sang toàn directory.
- `SUBTREE` có thể đi sâu hơn `BASE` hoặc `ONELEVEL`.
- Requested attributes `*` biểu diễn tập user attributes theo protocol, nhưng **không nên coi là luôn trả mọi thuộc tính**; operational attributes và ACL còn có quy tắc riêng.
- Server-side sort/VLV/paging controls có thể làm nhiều việc hơn.
- Referral chasing có thể chuyển truy vấn tới directory khác theo client/server policy.
- Dereference aliases có thể thay tập đối tượng được duyệt.

**Cần allowlist search bases/scopes/attributes theo operation**, không chỉ escaped filter value. Dynamic base DN từ input cần DN-specific handling và authorization; search filter escaping không bảo vệ search base.

## 17. LDAP bind failures và search filter anomalies không phải một sự kiện

LDAP authentication thường có bước **bind** hoặc xác minh credentials, còn LDAP search filter được dùng để tìm identity/group:

```text
Application login request
  -> service-account search for user DN
  -> user bind / credential verification theo kiến trúc
  -> group/member lookup
  -> application authorization decision
```

**Phân biệt telemetry:**

| Operation | Dữ liệu đáng xem | Không nên kết luận |
| --- | --- | --- |
| **Search** | Filter shape, base, scope, result category, latency | Result count lớn chắc chắn là password attack |
| **Bind** | Bind result category, rate, service/user identity category | Mọi bind failure là LDAP filter injection |
| **Modify/Add/Delete** | Change type, target scope, authorized actor, outcome | Escaped filter bảo vệ mọi directory write |
| **Compare** | Attribute/value contract, result category | Có thể coi như filter search thông thường |
| **Group expansion** | Graph depth/fan-out, resolved memberships | Chỉ filter depth đủ đo chi phí |

Không log bind passwords, password hashes, challenge tokens hoặc raw credentials. Đặc biệt, nếu triển khai dùng `userPassword` hoặc attributes liên quan xác thực, không ghi chúng vào filter/telemetry.

Có thể **kết hợp** signals: một endpoint vừa có filter structural anomaly vừa có bind-error spike trong cùng cửa sổ có thể đáng ưu tiên hơn mỗi tín hiệu đơn. Nhưng phải tránh gán nguyên nhân “injection” nếu chưa chứng minh dataflow.

## 18. Những bề mặt dữ liệu dẫn tới LDAP filter

Nguồn không tin cậy không chỉ là form tìm kiếm:

- Username/email trong login, forgot-password và directory lookup.
- User/group filters từ dashboard quản trị.
- Query parameters của SCIM/REST/GraphQL gateway được dịch thành LDAP.
- Saved searches trong database.
- Group-membership rules do tenant admin định nghĩa.
- Event từ message queue, scheduled sync và automation jobs.
- CRM/HR/IdP integration fields.
- Imported CSV, LDIF metadata hoặc provisioning payloads.
- Những lookup phụ khi kiểm tra authorization.
- Filter templates trong plugin hoặc runtime configuration.
- LLM/agent output được sử dụng để tạo search conditions.

**Second-order anomaly** có thể xuất hiện khi input được lưu trước, tới ngày sau worker mới xây filter từ giá trị đó. Truy vấn đã không còn gắn trực tiếp với request gốc; vì vậy telemetry nên lưu **operation ID, job ID, provenance category và request correlation** thay vì cố ghi raw filter.

Một saved search được tạo bởi admin cũng cần giới hạn. “Admin” có quyền tìm kiếm trong phạm vi nào không đồng nghĩa được phép chạy arbitrary filter trên toàn directory hoặc đọc mọi attribute.

## 19. Sơ đồ giám sát: từ request tới phát hiện

```mermaid
flowchart TD
    A["HTTP/API/job source"] --> B["Authn + action/tenant authorization"]
    B --> C["Typed input schema / canonicalization"]
    C --> D["Approved LDAP filter builder"]
    D --> E["Query-shape & request policy check"]
    E --> F{"Hợp policy?"}
    F -- "Không" --> G["Reject + safe structured security event"]
    F -- "Có" --> H["Directory search with limits"]
    H --> I["Result code, count, duration, paging telemetry"]
    G --> J["Normalized telemetry pipeline"]
    I --> J
    J --> K["Baseline by operation/service/tenant tier"]
    K --> L{"Anomaly / threat correlation?"}
    L -- "Có" --> M["Alert + triage + evidence review"]
    L -- "Không" --> N["Metrics & trend analysis"]
```

**Nguyên tắc kiến trúc:** monitoring không được nhận hoặc giữ bí mật mà bản thân nó không cần. Nên phát ra **metadata đã chuẩn hóa** tại lớp LDAP adapter, sau khi input đã được kiểm soát, và tách pipeline phân tích khỏi luồng request chính để tránh giám sát làm tăng latency hoặc trở thành điểm nghẽn.

Có thể dùng **server access/audit logs** của directory kết hợp với client-side instrumentation để đối chiếu. Nhưng không giả định directory server sẽ ghi `requestId` từ HTTP tự động; cần thiết kế correlation ở ứng dụng hoặc dựa trên timestamp/connection identity có giới hạn.

## 20. Nguồn telemetry: application, LDAP client, server và network

Một kiến trúc thực tế có nhiều tầng quan sát:

| Tầng | Có thể biết | Hạn chế |
| --- | --- | --- |
| API controller | Route/operation, authenticated principal, input validation result | Không tự biết filter cuối cùng hoặc directory result |
| LDAP adapter/filter builder | Approved shape, escaped value path, base/scope/attribute allowlist | Không biết scan cost thật nếu server không báo |
| LDAP client wrapper | Search latency, result category, entries returned, retries, paging | Chỉ biết response mà client nhận |
| Directory server | Binds, search operations, result codes, backend latency/index diagnostics nếu bật | Format/log levels/fields phụ thuộc server và cấu hình |
| Reverse proxy/gateway | Requests to app, rate/concurrency | Không thấy LDAP filter qua TLS hoặc ở process khác |
| Network observability | Connections, volume, timing | LDAPS/StartTLS che payload; không dùng packet capture làm giám sát thường trực |
| SIEM/APM | Correlation, anomaly windows, trend dashboards | Dữ liệu có thể thiếu provenance hoặc bị redact |

**Nếu LDAP qua TLS**, một thiết bị mạng ngoài endpoint thường không đọc được filter payload. Không khuyến khích phá TLS/thu packet chứa credentials chỉ để lấy visibility. Ưu tiên **instrumentation tại LDAP adapter/server được quản lý** với chính sách dữ liệu tối thiểu.

Bảo đảm đồng bộ thời gian, schema version và request IDs giữa app, job runner và log collector để việc liên kết dữ liệu không trở thành phỏng đoán.

## 21. Thiết kế event schema an toàn

Một sự kiện search **được server tạo**:

```json
{
  "event": "ldap.search.completed",
  "schemaVersion": 1,
  "requestId": "req-3f72",
  "operationId": "identity.lookupByUid",
  "clientService": "identity-api",
  "directoryId": "corp-ldap",
  "filterShapeId": "person_uid_v1",
  "searchBaseId": "people-ou",
  "scope": "SUBTREE",
  "attributeSetId": "uid-minimal",
  "filterBytes": 49,
  "filterNodeCount": 3,
  "filterMaxDepth": 2,
  "orBranchCount": 0,
  "presenceCount": 0,
  "substringCount": 0,
  "resultCount": 1,
  "durationMs": 18,
  "resultCategory": "success",
  "policyOutcome": "allowed"
}
```

**Ý nghĩa:**

- `operationId`, `filterShapeId`, `searchBaseId` và `attributeSetId` là **IDs từ registry server**, không phải arbitrary text do client gửi.
- `requestId` là correlation identifier đã được sanitize/server-generated.
- `filterBytes`/counts đo **structure hoặc length**, không chứa assertion values.
- `resultCategory` từ thư viện/server result mapping, không chứa raw diagnostic message.
- `clientService` là caller đã xác thực trong kiến trúc.
- `policyOutcome` là quyết định của enforcement, không phải ý định client.

Nếu cần gắn principal/tenant, hãy cân nhắc **pseudonymous identifiers**, phân quyền xem telemetry và retention. Không đưa email, tên đầy đủ hoặc DN người dùng vào metric labels với cardinality cao.

**Một event JSON được encode đúng không tự cho phép mọi người đọc nó**; bảo mật của log store cần RBAC, tenant segmentation và data classification.

## 22. Những field không nên đưa vào log mặc định

Tránh:

```json
{
  "bindPassword": "DO_NOT_LOG",
  "authorizationHeader": "DO_NOT_LOG",
  "rawFilter": "(mail=private-user@example.test)",
  "requestBody": {
    "username": "private-user@example.test"
  },
  "userDn": "uid=private-user,ou=people,dc=example,dc=test",
  "fullReturnedEntries": [
    {"mail": "private-user@example.test"}
  ]
}
```

Ngay cả khi filter không chứa password, nó có thể chứa **email, username, phone number, employee ID, group name hoặc business secrets**.

Nếu cần debug chuyên sâu:

1. Dùng environment có dữ liệu tổng hợp khi tái hiện.
2. Thu metadata cấu trúc trước.
3. Chỉ bật log chi tiết khi có approval/retention/access restriction.
4. Loại hoặc mask secret fields trước khi dữ liệu ra khỏi trusted process.
5. Không truyền raw filter vào APM trace attributes theo mặc định.
6. Có hạn mức log bytes/rate.
7. Không gắn raw DN/filter hoặc IP làm metric label vô hạn.
8. Kiểm toán ai đã đọc hoặc export diagnostic data.

**Hash raw filter đơn giản không chắc bảo mật**: với các giá trị low-entropy (email/usernames phổ biến), một hash không có secret có thể bị dictionary attack. Nếu cần correlation, dùng stable operation shape ID; nếu cần pseudonymous subject hash, dùng keyed hashing có key management và TTL/rotation phù hợp.

## 23. Filter shape normalization: không mất thông tin an ninh

Mục tiêu normalization là tách **cấu trúc query** khỏi **giá trị riêng tư**. Ví dụ:

```text
Input filters:
  (&(objectClass=person)(uid=alice))
  (&(objectClass=person)(uid=bob))

Canonical shape:
  AND(EQ(objectClass, <CONSTANT>), EQ(uid, <VALUE>))

Shape ID:
  person_uid_v1
```

**Không cần lưu raw LDAP assertion value** để biết cả hai queries theo cùng approved template.

Nhưng một canonicalizer kém có thể tạo blind spot:

```text
Potentially different:
  (uid=alice)              # equality
  (uid=*)                  # presence
  (uid=a*)                 # substring

Dangerous normalization:
  (uid=<ANYTHING>)
```

Nếu normalization chỉ thay mọi nội dung sau `=` thành placeholder, nó có thể **che mất khác biệt equality/presence/substring**. Cần parse hoặc có builder metadata đủ hiểu operator types.

Cũng cần chú ý **escaping stage**: `\2a` trong assertion value biểu thị dấu sao literal, không nên bị gộp với `*` wildcard operator. Một normalizer chỉ dùng regex text có thể nhầm hai trường hợp.

**Mục tiêu bảo mật không phải fingerprint mọi raw string** mà là so với **query family có quyền được thực thi**.

## 24. Chọn baseline theo từng use case

Các operation khác nhau cần baseline khác nhau:

| Operation | Filter shape thông thường | Search/limit policy |
| --- | --- | --- |
| `identity.lookupByUid` | AND với equality `objectClass`, `uid` | Một entry, attribute tối thiểu |
| `identity.lookupByMail` | Equality `mail`, objectClass | Kết quả ít, xử lý duplicates rõ |
| `groups.lookupMembership` | Equality `member` hoặc matching rule được duyệt | Bounded result, scoped groups |
| `directory.adminSearch` | AND/OR/substrings từ typed DSL | Depth/node/limit budgets riêng |
| `sync.enumerateUsers` | Broad filter, paging | Dedicated service role, batch window |
| `login.findUser` | Exact lookup | Thời gian nhanh, chống enumeration |
| `reports.groupStats` | Query tùy thiết kế | Quota/report scheduling riêng |

**Không dùng một “max OR branches” cố định cho mọi operation** mà không hiểu nghiệp vụ. Một admin search batch 20 IDs có thể hợp lệ; cùng 20 IDs trong password-reset lookup đơn sẽ bất thường.

Dù baseline khác, mọi operation vẫn cần **hard safety caps** về filter bytes, time, result count, paging, concurrency và directory ACL.

## 25. Hard policy và anomaly scoring không cùng vai trò

Cần phân biệt:

**Hard policy (enforcement):**

- Không cho caller gửi raw LDAP filter.
- Attribute/operator/search base/scope được chọn từ allowlist.
- Filter length/depth/nodes trong giới hạn đã kiểm thử.
- Page size/result count/timeouts và request rate không vượt capacity.
- Service role chỉ có directory ACL đúng nhu cầu.
- Không được tìm/đọc object hoặc attribute ngoài authorization.

**Anomaly scoring (monitoring):**

- OR branch count tăng so với baseline.
- Search latency tăng bất thường theo `operationId`.
- Tần suất malformed filters tăng.
- Query result count rộng hơn bình thường.
- Rate/burst theo user/tenant/service tăng.
- Có correlation với auth failures hoặc deployment changes.

Một operation vượt **hard policy** nên bị từ chối trực tiếp bằng logic deterministic, không “cho chạy rồi đợi SIEM alert”. Anomaly scoring giúp đánh giá tình huống không vượt policy rõ ràng nhưng vẫn đáng điều tra.

**Không để failure của monitoring pipeline biến thành một đường fail-open của LDAP builder.** Nếu exporter log/SIEM down, filter validation/authorization và hard limits vẫn phải hoạt động.

## 26. Thresholds: số minh họa, không phải chuẩn ngành

Một hệ thống có thể thử nghiệm các ngưỡng ban đầu như:

```yaml
# Ví dụ policy minh họa, KHÔNG là cấu hình chuẩn của LDAP.
operation: identity.lookupByUid
allowed_shape_ids:
  - person_uid_v1
filter_limits:
  max_utf8_bytes: 512
  max_depth: 4
  max_nodes: 12
  max_or_branches: 0
search:
  allowed_base_ids:
    - people-ou
  allowed_scope: SUBTREE
  max_requested_attributes: 4
  max_results: 2
  server_time_limit_seconds: 3
  client_deadline_ms: 4000
monitoring:
  invalid_filter_errors_per_5m_warning: 10
  unexpected_shapes_per_5m_critical: 3
```

Các con số **chỉ minh họa**; phải hiệu chỉnh theo thực tế, directory schema, traffic và SLO. `max_results: 2` trong ví dụ cho phép phát hiện duplicate identity data, không có nghĩa mọi lookup cần query hai entries.

Đối với sync jobs hoặc admin search, thresholds khác. Per-tenant limits có thể dựa vào capacity và entitlement, nhưng **không cho client tự khai tier/budget**.

**Filter byte limit không đủ**: một filter ngắn vẫn có thể trả cả directory nếu scope rộng, và một filter dài có thể là batch query hợp pháp được xử lý hiệu quả.

## 27. Python ldap3: search có giới hạn và result projection

Ví dụ một wrapper minh họa thực hiện lookup `uid` bằng filter escaped, base DN cố định và attributes hẹp:

```python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars


class DirectoryLookupError(Exception):
    pass


def lookup_user(conn, username: str):
    if not isinstance(username, str):
        raise ValueError("username sai kiểu")
    if not 1 <= len(username) <= 128:
        raise ValueError("username ngoài giới hạn")

    escaped = escape_filter_chars(username)
    search_filter = (
        "(&(objectClass=person)(uid=" + escaped + "))"
    )

    # Chỉ ví dụ: conn là LDAP connection đã được tạo bởi
    # trusted connection factory, TLS/bind đúng policy.
    try:
        ok = conn.search(
            search_base="ou=people,dc=example,dc=test",
            search_filter=search_filter,
            search_scope=SUBTREE,
            attributes=["uid", "cn"],
            size_limit=2,
            time_limit=3,
        )
    except Exception:
        # Không forward raw LDAP exception, filter hoặc credentials.
        raise DirectoryLookupError("DIRECTORY_UNAVAILABLE") from None

    if not ok:
        # Phân loại từ safe result code ở adapter trong ứng dụng thật.
        raise DirectoryLookupError("DIRECTORY_SEARCH_FAILED")

    entries = conn.entries
    if len(entries) > 1:
        # Duplicate identity cần policy rõ, không chọn đại entry đầu.
        raise DirectoryLookupError("IDENTITY_AMBIGUOUS")
    if not entries:
        return None

    entry = entries[0]
    return {
        "uid": str(entry.uid.value),
        "displayName": str(entry.cn.value),
    }
```

**Giới hạn và assumptions:**

1. `conn` cần một connection riêng/phù hợp với concurrency pattern của thư viện; tránh share mutable state giữa requests.
2. Server identity/TLS được xác minh; LDAP bind credentials không được log.
3. `uid` và `cn` phải có trong schema/entry và có type hợp lệ; production cần **DTO validation** và kiểm tra những attributes có thể missing/multivalued.
4. `ok`/`conn.result` semantics phụ thuộc LDAP server/client; không dùng một boolean như chứng cứ authz.
5. `time_limit` là server-side LDAP search limit theo giao thức/implementation; **còn cần client/network deadline**.
6. `size_limit` và `time_limit` giảm tác động nhưng không thay ACL; server có thể trả result code liên quan limit và partial results.
7. Không đưa `search_filter`, `conn.result` thô hoặc `conn.entries` vào HTTP error/log.
8. Không tự coi username hợp lệ là bằng chứng caller có quyền đọc những entry khác.
9. Với authentication, identity lookup và password verification phải được triển khai bằng cơ chế thích hợp, không so password bằng arbitrary search filter.
10. Không dùng `except Exception` để bỏ qua những lỗi lập trình trong production mà không có telemetry/error classification giới hạn; ví dụ chỉ muốn nhấn mạnh **không công khai exception thô**.

## 28. Giám sát policy ở lớp tạo filter, không chờ server phát hiện

Một cách tiếp cận mạnh hơn regex-based detection là **typed filter builder**:

```typescript
type LookupOperation =
  | { kind: "byUid"; uid: string }
  | { kind: "byEmail"; email: string };

type QueryTelemetry = {
  operationId: string;
  filterShapeId: string;
  searchBaseId: string;
  scope: "SUBTREE";
};

function buildDirectoryQuery(input: LookupOperation): {
  filter: string;
  meta: QueryTelemetry;
} {
  switch (input.kind) {
    case "byUid":
      return {
        filter:
          "(&(objectClass=person)(uid=" +
          escapeLdapFilterValue(input.uid) +
          "))",
        meta: {
          operationId: "identity.lookupByUid",
          filterShapeId: "person_uid_v1",
          searchBaseId: "people-ou",
          scope: "SUBTREE",
        },
      };
    case "byEmail":
      return {
        filter:
          "(&(objectClass=person)(mail=" +
          escapeLdapFilterValue(input.email) +
          "))",
        meta: {
          operationId: "identity.lookupByEmail",
          filterShapeId: "person_mail_v1",
          searchBaseId: "people-ou",
          scope: "SUBTREE",
        },
      };
  }
}
```

`escapeLdapFilterValue` là **adapter phải triển khai bằng thư viện LDAP filter-escaping đã được kiểm chứng**, không phải built-in TypeScript. Thực tế còn cần validate type/length và reject unsupported operation variants trước switch.

Lợi ích:

- Operator/attribute/base DN không đến từ client.
- `meta` xuất phát từ **builder**, không chứa raw assertion value.
- Detector có thể so `filterShapeId` với allowlist per endpoint.
- Một unsafe code path sử dụng raw filter sẽ không phát đúng builder metadata, giúp phát hiện **bypass trong code review/instrumentation**.

Tuy nhiên, đừng cho gọi trực tiếp một API LDAP khác **không đi qua builder** rồi coi telemetry đầy đủ. Cần inventory mọi directory client, background job và third-party SDK.

## 29. Telemetry wrapper: tách result metrics khỏi assertion values

Pseudocode ở application layer:

```text
function monitoredSearch(requestContext, query):
    require query.meta.operationId in registry
    require query.meta.filterShapeId allowed for operationId
    require query.baseId, scope, attributes allowed
    require query.sizeLimits and timeLimits within hard policy

    started = monotonicNow()
    try:
        result = ldapClient.search(query)
        emitSafeEvent(
            operationId = query.meta.operationId,
            shapeId = query.meta.filterShapeId,
            baseId = query.meta.searchBaseId,
            resultCategory = classify(result.resultCode),
            returnedEntryCount = boundedCount(result.entries),
            durationMs = elapsed(started),
            requestId = requestContext.trustedRequestId
        )
        return validateAndAuthorizeResults(result)
    catch exception:
        emitSafeEvent(
            operationId, shapeId, baseId,
            resultCategory = classifyException(exception),
            durationMs = elapsed(started)
        )
        raise PublicDirectoryError("DIRECTORY_UNAVAILABLE")
```

**Đây là pseudocode**, không phải API thư viện cụ thể. Tương tác thật cần kiểm tra semantics của search limits, partial results, paged responses, cancellation, connection pooling và client errors.

Một **monitoring wrapper** phải đảm bảo:

- Không attach raw `exception` làm span event rồi dùng allowlist ở bước sau.
- Không làm `str(exception)`/`repr(query)` vì có thể lộ filter/credentials.
- Không truy vấn thêm directory chỉ để “xác minh” một alert mà thiếu quyền/cost budget.
- Không ghi metrics labels từ raw username hoặc toàn bộ DN.
- Không tự động nâng quyền service account khi search thất bại.
- Không khiến log failure trở thành lý do retry LDAP search không giới hạn.

## 30. Bảo mật kết nối: TLS và bind identity vẫn quyết định hậu quả

LDAP search filter anomaly detection không chữa sự cố ở lớp kết nối:

- **LDAPS hoặc StartTLS** được cấu hình và xác thực certificate/server identity đúng theo môi trường.
- Không gửi bind secrets qua kênh chưa được bảo vệ khi threat model yêu cầu confidentiality.
- LDAP client không được chấp nhận certificate không đáng tin chỉ để “cho chạy”.
- Service bind account có **least-privilege read permissions**, không được đọc toàn bộ directory hoặc secrets nếu API chỉ lookup uid.
- Tránh dùng shared domain admin credentials cho API searches.
- Credentials rotation/revocation và secret storage phù hợp.
- Referrals và outbound directory endpoints cần được kiểm soát.
- Network egress giới hạn directory servers được phép.
- Connection pooling/isolation không làm lẫn tenant/session credentials.

Ngay cả khi filter được escape hoàn hảo và detector không báo lỗi, một bind identity có quyền quá rộng hoặc kết nối bị nghe lén vẫn có thể làm lộ directory data.

**Monitoring là visibility; directory ACL/TLS và application authorization là prevention.**

## 31. Response minimization: search result hợp lệ chưa chắc được công bố

Một LDAP server có thể trả về attributes mà bind account được phép đọc, nhưng API caller chỉ được phép thấy một phần.

Ví dụ:

```text
Directory entry:
  uid
  cn
  mail
  memberOf
  telephoneNumber
  employeeNumber

API "search users" contract:
  id
  displayName
```

Một adapter nên:

1. Request **đúng attributes cần thiết**, không lấy `*` theo thói quen.
2. Convert entries thành DTO có fields server-owned.
3. Kiểm tra quyền tenant/group/field theo API policy.
4. Không trả raw DN, `memberOf`, email hoặc employee ID nếu không được phép.
5. Không dùng `conn.entries` thô trong JSON response.
6. Không làm lộ raw filter trong public errors.
7. Có pagination/resource limits phù hợp.

**Một query không bất thường vẫn có thể gây BOLA/excessive data exposure** nếu ứng dụng thiếu authorization. Ngược lại, một filter anomaly bị chặn không đồng nghĩa mọi directory attribute đã được bảo vệ.

## 32. False positives: không dùng “ký tự đáng sợ” làm định nghĩa tấn công

Các tình huống dễ báo nhầm:

- Một username hợp lệ chứa dấu `*` literal và filter đã escape thành `\2a`.
- Một nhóm quản trị chạy search nhiều OR clauses theo use case đã duyệt.
- Một sync job theo lịch đọc nhiều pages.
- Schema thay đổi, thêm membership matching rule.
- Directory data tăng khiến duration/result count thay đổi tự nhiên.
- Unindexed attribute gây latency cao sau một deployment.
- Một ứng dụng mới đổi search scope/base DN có chủ đích.
- Một user hỗ trợ dùng wildcard search vì chỉ biết một phần display name.
- Một network outage làm nhiều LDAP operations cùng timeout.
- Một LDAP client upgrade thay filter serialization nhưng **không đổi logic semantics**.
- Một lỗi Unicode/encoding hợp pháp tạo invalid-filter category do bug.

Để giảm báo nhầm:

1. Baseline theo `operationId`/service/caller class.
2. Phân biệt login, admin search, sync/batch workflows.
3. Có change-calendar/schema version labels.
4. Đánh giá result/latency và resource usage cùng query shape.
5. Dùng hard policy cho những điều không bao giờ được phép.
6. Gắn owner và runbook cho mỗi alert rule.
7. Thu feedback từ security và directory operations.
8. Hiệu chỉnh thresholds dựa trên dữ liệu thật, không hardcode khắp nơi.
9. Không auto-block user chỉ vì họ có tên chứa dấu ngoặc.
10. Không giảm directory ACL để “giảm false positives”.

**Một detector tốt phải giải thích nó thấy điều gì khác thường**, không chỉ ném ra nhãn “LDAP injection” từ một regex.

## 33. SIEM rule: kết hợp nhiều tín hiệu có căn cứ

Một alert mạnh thường kết hợp các trường hợp:

- Một **simple lookup operation** phát ra filter shape khác allowlist.
- Cùng lúc có nhiều `invalid_filter` hoặc `protocol_error`.
- Search base/scope không thuộc registry của operation.
- Result count lớn hoặc query latency vượt baseline.
- Request frequency tăng từ cùng source/principal/tenant.
- Directory ACL từ chối attributes không thuộc contract.

Ví dụ logic **pseudocode**, không phải syntax chuẩn của một SIEM vendor:

```text
RULE unexpected_ldap_lookup_shape:

WINDOW = 5 minutes
GROUP_BY = clientService, operationId

MATCH:
  event begins with "ldap.search"
  AND operationId = "identity.lookupByUid"
  AND (
       filterShapeId NOT_IN approvedShapes(operationId)
       OR policyOutcome = "rejected_shape"
       OR searchBaseId NOT_IN approvedBases(operationId)
  )

SEVERITY:
  critical if repeated attempts >= configured threshold
           AND correlated with invalid_filter errors
  warning otherwise

ACTION:
  create alert with requestId list (bounded)
  include operationId, shapeId, outcome, count
  DO NOT attach raw filter, usernames, bind secret
```

**Không nên auto-block directory server toàn cục** chỉ vì vài alerts: điều đó có thể gây denial of service cho authentication và business applications. Phản ứng trước hết nên gắn vào **affected endpoint/source** và có kế hoạch thay đổi đã được duyệt.

Đối với những policy violations mà builder biết chắc, **reject trước LDAP** và ghi một event an toàn; đừng chờ threshold mới cưỡng chế.

## 34. Alert trên result count và latency: tránh bẫy quan hệ nhân quả

Một vài quy tắc giám sát có thể là:

```text
For identity.lookupByUid:
  expected return = 0..1 entries
  detect returnedEntryCount > 1 (data integrity/ambiguity)
  detect p95 latency rising above operation baseline
  detect repeated timeout/size-limit errors

For directory.adminSearch:
  detect high pageCount + long duration + high result volume
  compare against admin-search baseline, not lookupByUid

For sync.enumerateUsers:
  high result volume may be expected
  detect execution outside approved schedule or job identity
```

Giới hạn của chúng:

- `returnedEntryCount > 1` có thể là duplicate data do directory schema, không chắc injection.
- `p95 latency` tăng có thể do network, GC, index, server queue hoặc directory maintenance.
- Cùng một user gửi nhiều requests có thể là retry của frontend.
- `sizeLimitExceeded` có thể báo rằng server **đã ngăn trả quá nhiều kết quả**, không có nghĩa attacker đã nhận mọi entry.
- Paged search có thể trả từng page nhỏ nhưng tổng cộng nhiều dữ liệu, cần quan sát `pageCount` hoặc work tổng.
- Một client bỏ cuộc trước khi nhận response không nhất thiết dừng backend LDAP search.

**Không dùng một ngưỡng latency toàn cục** cho mọi directory operation. So theo endpoint/shape/service/capacity tier để tránh nhiều cảnh báo không có ích.

## 35. Alert severity dựa trên khả năng tác động

Có thể phân cấp xử lý:

| Mức | Điều kiện điển hình | Hướng xử lý |
| --- | --- | --- |
| **Thông tin** | Một request bị schema reject, không gửi LDAP | Đếm trend và hỗ trợ developer debug |
| **Warning** | Invalid-filter burst nhỏ hoặc latency tăng ở một operation | Kiểm tra rollout/traffic/source |
| **High** | Unexpected operator/shape lặp lại từ public endpoint | Triage dataflow, áp rate-limit/source block theo policy |
| **Critical** | Correlated unusual shape + broad results + possible cross-tenant read | Kích hoạt incident process, kiểm tra exposure/credentials và cô lập đường nguy hiểm |

Đây chỉ là **khung ví dụ**. Một single confirmed injection leading to unauthorized data có thể cần xử lý khẩn cấp ngay cả khi chỉ một event; ngược lại, nhiều syntactic errors không nhất thiết mang ý đồ tấn công.

Tín hiệu **đáng tin** phụ thuộc việc instrumentation có bị bypass hay giả mạo không. Không nâng severity lên “confirmed compromise” chỉ vì một raw string trông đáng ngờ.

## 36. Correlation với authentication mà không làm user enumeration nặng hơn

LDAP thường được gọi ở login. Một số truy vấn filter nhằm tìm DN để bind sau đó, nên có nguy cơ **username enumeration** nếu app trả lỗi khác nhau hoặc timings khác biệt.

Monitoring có thể tương quan:

- Login lookup invalid-filter anomalies.
- Bind failures tăng đột biến.
- Account lockout events theo directory policy.
- Tần suất password-reset lookups.
- Login attempts bị rate-limit.
- Một client liên tục truy vấn nhiều identity selectors.

Nhưng phải bảo vệ:

1. **Không ghi password hoặc raw username** trong security events.
2. Không hiện “không tìm thấy uid” và “sai mật khẩu” khác nhau nếu API policy yêu cầu chống enumeration.
3. Không chạy lookup bổ sung cho mỗi login fail chỉ để xác minh một alert.
4. Không tự khóa hàng loạt accounts bởi một actor có thể tạo malicious traffic gây lockout.
5. Có rate limits và anti-abuse policy phù hợp tại ingress.
6. Phân tách signals **credential stuffing** với **LDAP filter injection**; chúng có thể cùng tồn tại, không phải một lỗ hổng.

Cần tuân thủ chính sách privacy đối với login/security telemetry vì dữ liệu hành vi xác thực có thể nhạy cảm dù chỉ là counts.

## 37. LDAP matching rules và truy vấn membership phức tạp

Một số directory engines hỗ trợ matching rules nâng cao. Ví dụ trong môi trường Active Directory có **matching rule for recursive/in-chain membership** theo OID đặc thù, nhưng không nên coi là tính năng LDAP chuẩn ở mọi server.

Rủi ro cần giám sát:

- Truy vấn mở rộng group membership nhiều cấp.
- Group nesting tạo fan-out lớn hoặc cycles/graph complexity.
- Thay đổi matching rule hoặc nested search logic theo deployment.
- Query latency và số entries tăng mà filter string không dài.
- Chạy recursive membership lookup nhiều lần cho một authentication request.
- Bỏ qua caching/quota và repeatedly query the same expensive groups.

**Không cần chặn mọi extensible match**. Nếu business cần recursive group resolution, hãy cấp một **approved operation ID**, allowlisted matching-rule OID, base DN/attributes, size/time budgets, dedup và versioned tests.

Nếu matching rule được client chọn bằng raw text, đó là **query structure control** cần allowlist, không phải một assertion value mà `escape_filter_chars` có thể bảo vệ.

## 38. Rate limiting và bảo vệ availability

Một detector thường đến sau request, trong khi một directory search đắt có thể đã chạy. Do đó nên có resource guards:

- Per-principal/per-tenant/per-operation request rate.
- Concurrent LDAP searches per service worker.
- Search time limit ở directory server và client/network deadline.
- Max page size và total pages/result budget.
- Max number of OR branches, filter nodes và input string bytes.
- Base DN, scope, attributes, controls allowlists.
- Retry budget và exponential backoff cho directory outage.
- Circuit breaker có phân biệt server errors với validation rejections.
- Queuing/backpressure, tránh mở vô hạn connections.
- Limits trên scheduled sync jobs và report generation.
- Per-bind-account access policy và ACL.

**Không giả định LDAP server-side time limit** tự ngắt mọi thao tác mạng/worker chờ response, và không mặc định `sizeLimit` ngăn mọi expensive scan. Client deadline, cancellation và directories' own quotas vẫn cần kiểm thử.

Monitoring cần phát hiện **cost anomalies** nhưng hệ thống phải chặn **resource exhaustion** ngay ở admission/execution boundaries.

## 39. Client identity, network và directory permissions

Để đánh giá anomaly, cần biết request do ai thực hiện:

```text
Public API user
  -> authenticated app principal
  -> identity-service HTTP operation
  -> LDAP service bind account
  -> directory search
```

LDAP server thường chỉ biết **service bind account**, không biết trực tiếp end-user identity của HTTP request nếu không có thiết kế delegation. Một bind account dùng chung cho mọi tenant khiến server-side audit chỉ thấy một actor.

Cách cải thiện:

- Application telemetry ghi **trusted principal category/tenant scope**, nhưng không raw personal IDs ở metrics.
- Directory access logs cho biết bind identity, connection và search operation.
- Correlation bằng request ID/operation ID và connection/session metadata khi an toàn.
- Service identity chỉ có quyền đọc những OU/attributes cần thiết.
- Không dùng admin bind để “tránh permission issues”.
- Nếu nhiều tenants cùng directory, đánh giá ACL/scope theo từng tenant.
- Không cho client điều khiển `bind DN`, base DN hoặc domain controller tùy ý.
- Giữ egress đến approved directory endpoints.

**Một query shape hoàn toàn bình thường vẫn có thể rò dữ liệu nếu service bind account có quyền quá rộng và application authorization sai.** Monitoring không thay directory permissions.

## 40. Code test: giá trị có ký tự đặc biệt phải giữ nghĩa equality

Ví dụ `pytest` cho helper trong mục 8:

```python
import pytest

from app.directory_filters import user_lookup_filter


@pytest.mark.parametrize(
    "username",
    [
        "alice",
        "an*ops",
        "name(with)parentheses",
        "path\\segment",
        "user with spaces",
        "người-dùng",
    ],
)
def test_filter_values_remain_data(username):
    result = user_lookup_filter(username)

    assert result.startswith("(&(objectClass=person)(uid=")
    assert result.endswith("))")

    if "*" in username:
        assert "\\2a" in result
    if "(" in username:
        assert "\\28" in result
    if ")" in username:
        assert "\\29" in result
    if "\\" in username:
        assert "\\5c" in result


def test_reject_invalid_username_type_and_length():
    with pytest.raises(TypeError):
        user_lookup_filter({"uid": "alice"})

    with pytest.raises(ValueError):
        user_lookup_filter("")

    with pytest.raises(ValueError):
        user_lookup_filter("a" * 129)
```

**Lưu ý:** Các assertions nhìn vào string form chỉ là kiểm tra sơ bộ; chúng không chứng minh filter được directory server interpret đúng mọi Unicode octet/matching-rule behavior. Integration test nên dùng **directory test có schema/ACL giống deployment**, chỉ với test accounts.

Các test trên cũng không chứng minh backend authorization đúng. Một escaped lookup tới OU ngoài scope vẫn có thể vi phạm quyền nếu app cho phép.

## 41. Code test: telemetry không chứa giá trị nhạy cảm

Pseudocode test đối với một monitored LDAP adapter:

```typescript
import { describe, it, expect, vi } from "vitest";

describe("LDAP search telemetry", () => {
  it("emits structural metadata only", async () => {
    const secretMarker = "private-user@example.test";
    const events: unknown[] = [];
    const emit = (event: unknown) => events.push(event);

    const adapter = buildMonitoredDirectoryAdapter({
      ldapClient: fakeLdapClient({ entries: [] }),
      emit,
    });

    await adapter.lookupByEmail(secretMarker, {
      requestId: "req-test-1",
      authorizedTenantId: "tenant-test",
    });

    const serialized = JSON.stringify(events);

    expect(serialized).toContain("identity.lookupByEmail");
    expect(serialized).toContain("person_mail_v1");
    expect(serialized).not.toContain(secretMarker);
    expect(serialized).not.toContain("bindPassword");
    expect(serialized).not.toContain("rawFilter");
  });

  it("does not log raw LDAP exceptions", async () => {
    const secretMarker = "SECRET_MARKER";
    const events: unknown[] = [];
    const adapter = buildMonitoredDirectoryAdapter({
      ldapClient: fakeLdapClient({
        throwError: new Error(
          "bind detail " + secretMarker
        ),
      }),
      emit: (event: unknown) => events.push(event),
    });

    await expect(
      adapter.lookupByEmail("user@example.test", {
        requestId: "req-test-2",
        authorizedTenantId: "tenant-test",
      })
    ).rejects.toThrow();

    expect(JSON.stringify(events)).not.toContain(secretMarker);
  });
});
```

`buildMonitoredDirectoryAdapter` và `fakeLdapClient` là **test abstractions cần triển khai**, không phải APIs có sẵn của một LDAP library.

Test nên kiểm tra thêm HTTP response, log sink và APM spans thực tế. Một event sạch không đảm bảo global error middleware không ghi `error.stack` hoặc `conn.result` thô ở nơi khác.

## 42. Ma trận kiểm thử LDAP filter anomaly

| Trường hợp | Input/điều kiện | Kỳ vọng |
| --- | --- | --- |
| Exact lookup hợp lệ | `uid=alice` | Approved shape, 0/1 entry |
| Literal asterisk | Username chứa `*` | Escape `\2a`, không chuyển substring |
| Literal parentheses | Username chứa `(`/`)` | Escape `\28`/`\29` |
| Literal backslash | Username chứa `\` | Escape `\5c` |
| NUL assertion value | Text chứa NUL theo contract | Escape hoặc reject theo schema rõ |
| Unicode name | UTF-8 hợp lệ | Không phá filter parsing |
| Empty username | Input rỗng | Reject trước LDAP |
| Oversized username | Length vượt schema | Reject trước LDAP |
| Wrong input type | Object/array thay string | Reject |
| Expected AND shape | `person_by_uid_v1` | Accepted, event đúng shape |
| Unexpected OR | Exact lookup phát sinh OR | Hard policy reject/alert |
| Unexpected NOT | Lookup phát sinh NOT | Reject/alert theo baseline |
| Presence operator | Exact lookup chuyển presence | Reject hoặc high anomaly |
| Substring wildcard | Admin search approved | Không báo nhầm nếu trong budget |
| Leading wildcard | Search đắt ngoài policy | Cost policy/review |
| OR branching | Số nhánh vượt limit | Reject trước server |
| Deep nesting | Filter depth vượt cap | Reject |
| Wide shallow filter | Nhiều nodes nhưng depth thấp | Node-count budget hoạt động |
| Huge filter | UTF-8 bytes vượt cap | Reject trước parser nặng |
| Extensible match | OID nằm ngoài allowlist | Reject |
| Recursive membership | Approved matching rule nhưng fan-out cao | Limits và behavior metrics |
| Base DN sai | Client tìm ngoài allowed OU | Reject |
| Search scope rộng | BASE chuyển SUBTREE trái policy | Reject/alert |
| Attributes nhạy cảm | Request thêm `userPassword`/private field | Attribute allowlist/ACL chặn |
| LDAP bind failure | Wrong password | Không tự gán LDAP injection |
| Invalid filter result | Syntax errors tăng | Safe event/correlation |
| Permission denied | Directory ACL từ chối | Không retry bằng admin bind |
| Network timeout | Directory chậm | Deadline, backoff, safe error |
| Size limit | Server limit reached | Không leak partial result ngoài policy |
| Paged search | Nhiều pages | Per-operation total work cap |
| Legitimate sync job | Broad search trong schedule | Baseline riêng, quota |
| Admin batch lookup | Approved OR filter | Không false positive |
| Data drift | Directory lớn lên | Calibrate result/latency baseline |
| Index regression | Query chậm sau schema upgrade | Performance alert không suy diễn injection |
| Server upgrade | Result code/log format đổi | Mapping và regression tests |
| Client library upgrade | Escape representation đổi | Semantic test, không chỉ raw text |
| HTTP request correlation | Request ID từ trusted ingress | Có metadata liên kết không lộ PII |
| Raw filter logging | Assertion value là email | Không ghi raw filter vào log/APM |
| Metrics cardinality | Nhiều usernames | Không tạo labels theo user/filter |
| Cross-tenant object | User A lookup data B | Authorization/ACL chặn |
| Second-order saved filter | Stored input đưa vào worker | Validation và builder vẫn áp |
| Invalid filter monitor down | Telemetry exporter unavailable | Enforcement vẫn hoạt động |
| Search cancellation | Client disconnect | Work được hủy theo platform policy |
| Alert flood | Nhiều rejected requests | Alert grouping/backpressure |
| False-positive literal | Username có `\2a` escaped | Không alert injection chỉ vì escape |
| Incident evidence | Logs chứa safe metadata | Không làm lộ bind secrets/PII |
| Job status | Tenant A xem sync job B | Object-level authorization |

**Một unit test chỉ xác nhận escaping đúng chưa chứng minh anomaly detector hoạt động**, và một alert được phát ra chưa chứng minh query đã bị ngăn. Cần test cả **enforcement decision, LDAP invocation count, server responses, telemetry và incident workflow**.

## 43. Integration test với directory được cấp phép

Một integration suite có thể tạo dữ liệu giả:

```text
Base OU people:
  uid=alice        -> thuộc test-tenant-A
  uid=bob          -> thuộc test-tenant-B
  uid=an*ops       -> literal asterisk trong uid (nếu schema cho phép)

Test client:
  service account chỉ được đọc uid/cn dưới OU được cấp

Test application operations:
  identity.lookupByUid
  directory.adminSearch
  sync.enumerateUsers
```

Bộ test nên xác minh:

1. Giá trị literal `*`/`(`/`)` vẫn được tìm bằng equality, không wildcard.
2. Lọc user A không trả user B nếu application/ACL scope yêu cầu.
3. Unknown filter fragments không được đưa tới directory.
4. Search base/scope/attributes không được đổi bằng raw HTTP input.
5. Result count/latency/timeouts xuất hiện trong telemetry như categories/metrics đã duyệt.
6. Logs và traces không chứa username/email, raw filter hoặc bind password.
7. Invalid syntax/unsupported matching rules được phân loại an toàn.
8. Scheduled sync có baseline khác lookup thường.
9. Paged search có total-work budget.
10. Runtime bind role không có quyền mà admin role sở hữu.
11. Directory side effects không xảy ra trước authorization.
12. Network/TLS failures không bị fallback sang insecure LDAP.
13. Monitoring failure không làm bỏ qua filter validation.
14. Repeated anomalies tạo alert với bounded fields, không tạo alert storm.

**Không dùng production directory chứa dữ liệu người dùng thật cho các test có mục đích đẩy filter đến giới hạn tải.** Dùng môi trường isolated/staging, fake entries và size/time caps.

## 44. Case study: identity lookup trong SaaS nhiều tenant

Một nền tảng SaaS cung cấp endpoint tra cứu thành viên để chia sẻ tài liệu:

```http
GET /api/members/search?username=alice
Authorization: Bearer [valid-token]
```

Backend dùng LDAP để lấy `uid`, `cn` và group membership. Tenant A và B được phân vùng theo OU hoặc ACL policy, nhưng ứng dụng dùng một service bind account để lookup.

### 44.1. Thiết kế ban đầu

```python
# KHÔNG AN TOÀN: minh họa điểm lỗi.
def search_members(conn, user_input):
    ldap_filter = (
        "(&(objectClass=person)(uid=" + user_input + "))"
    )

    conn.search(
        search_base="dc=example,dc=test",
        search_filter=ldap_filter,
        attributes=["*"],
    )

    return conn.entries
```

Sai ở nhiều lớp:

- `user_input` đi thẳng vào **filter syntax**.
- Search base mở rộng toàn directory.
- Không có size/time limits trong call.
- Requested attributes rộng hơn nhu cầu.
- Không có tenant/object authorization.
- Raw `conn.entries` có thể lộ fields không cần.
- No safe telemetry; lỗi có thể đưa `search_filter` vào log.
- Một service bind account quyền cao có thể làm tăng tác động.
- Không có baseline theo operation nên detector khó phân biệt admin search và lookup.

### 44.2. Điều đã được quan sát

Sau một thay đổi frontend, directory server thấy `invalid-filter` events tăng. Cùng lúc một số request trả nhiều entries hơn bình thường và search latency tăng.

**Phân tích không nên nhảy ngay đến kết luận “đã bị khai thác”.** Nhóm cần xem:

1. Requests có thật sự đến từ public search endpoint không?
2. Có filter shape khác `person_uid_v1` không?
3. App có đang nối raw input vào filter không?
4. Entries đã được trả về API clients hay chỉ bị chặn bởi directory limits?
5. Directory ACL có cho bind account đọc OU/attributes của tenant khác không?
6. Một rollout hoặc data migration có làm traffic thay đổi không?
7. HTTP logs có giữ raw usernames/filters không, có cần khắc phục privacy không?

### 44.3. Thiết kế mới

```text
Authenticated user + authorized tenant
  -> search contract: lookupByUid only
  -> typed username validation (length/type)
  -> LDAP filter assertion-value escaping
  -> fixed filter AST shape person_uid_v1
  -> approved base OU / scope / attribute set
  -> directory least-privilege bind account
  -> size/time/page/concurrency limits
  -> transform entries into minimal DTO
  -> tenant/object/field authorization
  -> safe response + safe telemetry
```

Ví dụ query sau builder:

```text
(&(objectClass=person)(uid=<escaped-value>))
```

Hệ thống không log `<escaped-value>`, mà log `filterShapeId=person_uid_v1` cùng result category và duration.

Với một tenant-specific OU, **không nối raw tenant slug thành DN**; dùng tenant-to-OU registry do server sở hữu, DN escaping khi cần và strict authorization. Một OU boundary không tự đảm bảo ACL nếu service bind vẫn được đọc các nhánh khác.

### 44.4. Dashboard và alert

Dashboard theo `operationId`:

- Rate search/success/invalid-filter/timeout.
- Filter shape counts.
- p50/p95/p99 latency và result count distribution.
- Rejected query policy outcomes.
- Search base/scope deviations.
- Paging/work budget utilization.
- Client/tenant tiers theo pseudonymous identifiers.
- Directory server saturation.

Một alert quan trọng:

```text
identity.lookupByUid
AND unexpected filterShapeId or rejected query structure
AND repeated failures within 5 minutes
=> warning/high according to correlation

If unauthorized result access is confirmed
=> incident response, không cần chờ thêm 5 phút
```

Không tự động gửi raw LDAP filters hoặc returned entries vào ticket của on-call.

### 44.5. Acceptance tests

- Literal `*`, `(`, `)`, `\` được escape, không thay filter operator.
- Username không đúng schema bị reject trước LDAP.
- Filter shape của lookup không xuất hiện `OR`/`NOT` tự phát.
- Tenant A không thấy thành viên B qua lookup hoặc autocomplete.
- Bind identity không có quyền đọc attributes ngoài mục tiêu.
- Search base/scope/attributes không thể bị client mở rộng.
- LDAP search có server/client time limit và bounded result.
- Anomaly events không chứa raw usernames/filter/credentials.
- Benign admin/sync searches không báo nhầm khi trong policy.
- Exception middleware không trả raw directory diagnostic.
- Directory outage không làm code bypass validation hoặc dùng unencrypted fallback.
- Regression tests chạy sau nâng phiên bản LDAP client/server và ứng dụng.

## 45. Runbook điều tra LDAP filter anomaly

Khi nhận cảnh báo:

**Bước 1 — Xác minh sự kiện.** Kiểm tra time window, directory/service, operation ID, source component, kết quả và có policy block hay không.

**Bước 2 — Phân biệt source.** Event đến từ login lookup, account sync, privileged admin search hay code path không được ghi nhận?

**Bước 3 — Kiểm tra thay đổi hợp lệ.** Có deployment/schema/index/feature flag migration nào trùng thời điểm?

**Bước 4 — Xem shape.** Có operator/attribute/base DN/scope/matching-rule vượt approved template không? Không cần raw assertion value để phân loại ban đầu.

**Bước 5 — Xem behavior.** Result count, duration, pages, timeout, sizeLimitExceeded, bind failures hoặc access-denied spikes có phù hợp anomaly không?

**Bước 6 — Đánh giá exposure.** Search results có rời backend qua HTTP/GraphQL/cache/export không? User/tenant/action nào thực sự có quyền?

**Bước 7 — Xác minh root cause.** Query builder có nối raw input? Có một alternate LDAP wrapper/SDK bypassing builder? Filter escaping và DN escaping có đúng context?

**Bước 8 — Giảm thiểu.** Chặn đường query không được phép, rate-limit đúng source, giảm bind account ACL, áp hard query limits và rollback tính năng lỗi nếu cần.

**Bước 9 — Xác định ảnh hưởng.** Sử dụng directory audit và response/access records có quyền để đánh giá data exposure; **không khẳng định chắc chắn bị lộ dữ liệu chỉ từ invalid-filter count**.

**Bước 10 — Khắc phục.** Dùng escaped assertion values, fixed query AST, trusted base/scope/attrs, object authorization, size/time quotas.

**Bước 11 — Kiểm thử.** Chạy positive/negative tests trên directory cô lập, xác minh không có log/trace PII.

**Bước 12 — Ghi nhận.** Giữ evidence tối thiểu với request IDs, operation shape, outcome, timeline, owner và remediation; hạn chế retention/access theo policy.

Nếu xác nhận có dữ liệu nhạy cảm/credentials bị lộ, phối hợp incident response, key rotation/revocation và data governance theo quy trình của tổ chức.

## 46. Những ngộ nhận thường gặp

| Ngộ nhận | Sự thật |
| --- | --- |
| “Filter có dấu `*` là chắc chắn injection” | Wildcard/presence có thể hợp lệ, literal asterisk có thể được escaped |
| “Filter có OR là tấn công” | Batch/admin filters thường dùng OR có chủ đích |
| “Filter sai cú pháp nghĩa directory đã lộ dữ liệu” | Có thể bị reject trước khi trả results; cần kiểm tra exposure |
| “Không có invalid filter errors nghĩa không có injection” | Injection có thể tạo filter hợp lệ nhưng scope rộng |
| “Chỉ dùng regex trên raw filter là đủ” | Cần hiểu operator semantics, escaping và context |
| “Escape LDAP filter value bảo vệ cả base DN” | DN/RDN có grammar escaping riêng |
| “Escaping làm user có quyền đọc mọi entry” | Directory ACL và application authz độc lập |
| “Bind failure là filter injection” | Bind liên quan authentication, có thể là sai mật khẩu hoặc outages |
| “Query trả 0 entry thì không tốn tài nguyên” | Unindexed scans vẫn có thể đắt |
| “Size limit chặn mọi expensive search” | Giới hạn kết quả không đồng nhất scan cost |
| “Timeout HTTP sẽ dừng directory search” | Backend/server có thể tiếp tục nếu cancellation không propagate |
| “Tất cả LDAP servers có cùng telemetry” | Diagnostics/result mappings phụ thuộc server/version |
| “TLS làm monitoring không thể thực hiện” | Instrument tại client adapter hoặc directory server |
| “Phải log raw filter mới phát hiện được injection” | Query-shape metadata và behavior metrics thường đủ |
| “Hash raw username luôn ẩn danh” | Low-entropy hashes dễ bị đoán nếu không có secret/policy |
| “Admin có quyền viết arbitrary LDAP filter” | Admin capability vẫn cần OU/ACL/query budgets |
| “Connection bind account là admin sẽ ít lỗi hơn” | Overprivilege làm tăng blast radius |
| “Một anomaly alert chứng minh actor độc hại” | False positives do rollout, schema và traffic hợp lệ |
| “Monitoring exporter hỏng thì cho qua mọi validation” | Hard security policy phải độc lập telemetry |
| “Một parser AST tự viết không cần giới hạn” | Filter parser/analysis cũng có thể bị DoS |
| “Sửa query builder là xong monitoring” | Vẫn cần theo dõi load, ACL, search scope và regressions |
| “Đã escape là không cần limit query” | Valid broad searches vẫn có thể gây exhaustion |
| “Không log password là đủ privacy” | Filter có thể chứa email, uid, DN và group memberships |
| “Mọi directory search cùng một baseline” | Login, admin, sync có shape và cost khác nhau |

## 47. Checklist code review cho LDAP filter anomaly monitoring

1. Có inventory đầy đủ các code paths gọi LDAP search, bind, compare, modify và sync không?
2. Mỗi search operation có `operationId` ổn định và owner không?
3. User input có chỉ đi vào **assertion value đã escape theo RFC 4515** không?
4. Attribute names/operators/matching rules có đến từ trusted allowlist không?
5. Có tránh raw LDAP filter string từ HTTP/queue/config không?
6. Dynamic base DN có được validate/authorize và escape theo **DN grammar** riêng không?
7. Search base/scope/attribute list/controls có contract per operation không?
8. Có result size/time limits và client deadline độc lập không?
9. Có filter bytes/depth/nodes/OR branches budgets ở app nếu cần không?
10. Có per-tenant/service rate và concurrency controls không?
11. Bind account có least-privilege directory ACL không?
12. Connection dùng TLS/identity validation đúng configuration không?
13. Có không log bind credentials/password fields/private entries không?
14. Directory ACL và object/tenant/field authorization có được kiểm thử không?
15. Telemetry có ghi `filterShapeId`, operation, safe result category, latency và returned count không?
16. Shape ID có được builder server tạo, không do client tự khai không?
17. Có phân biệt `\2a` literal với wildcard `*` trong analysis không?
18. Có nhìn search base/scope/paging/result count ngoài filter text không?
19. Có không lưu raw filter, username, email, DN và returned entries trong log mặc định không?
20. Metrics labels có cardinality bounded và không chứa PII không?
21. Có correlation request → LDAP client → server audit mà không lộ thông tin không?
22. Baseline có tách login lookup, admin search, group membership và sync jobs không?
23. Hard enforcement có hoạt động cả khi monitoring/SIEM unavailable không?
24. Rule alerts có giải thích evidence và mức tin cậy, không tự gán “confirmed injection” không?
25. Có đánh giá false positives từ Unicode, schema/index upgrades và legitimate wildcard searches không?
26. Có rate limit/alert grouping để tránh alert storm không?
27. Có test malformed filter và filter hợp cú pháp nhưng query broad không?
28. Có test complete backend data exposure, không chỉ parse errors không?
29. Có test exceptions không lộ raw filter/credentials qua HTTP, logs/APM không?
30. Có phân biệt LDAP bind failures với injection search anomalies không?
31. Có kiểm soát expensive matching-rule/group membership queries không?
32. Có xét connection pooling, retries, paging, referrals và child background jobs không?
33. Có test saved-search/queue data như **second-order inputs** không?
34. Có kiểm tra data results được DTO-minimize trước khi trả API không?
35. Có on-call runbook cho triage, exposure assessment và rollback không?
36. Có thể phản ứng bằng hardening đúng endpoint/source thay vì khóa toàn directory không?
37. Có kiểm tra privacy, log ACL, retention và pseudonymization policy không?
38. Có test directory vendor/client upgrades với schema và query-shape regression không?
39. Có thống kê thực tế precision/false-positive rate cho detector sau rollout không?
40. Có người chịu trách nhiệm chung cho filter builder, directory ACL và SIEM detection không?

## 48. Ghi nhớ

**LDAP filter anomaly monitoring** là giám sát **cấu trúc, phạm vi, tần suất và chi phí** của directory searches để phát hiện những truy vấn lệch contract, dấu hiệu LDAP injection và việc lạm dụng tài nguyên. Không nên chỉ tìm một chuỗi `*`, `(|` hoặc dấu ngoặc trong raw input: những ký hiệu đó có thể là **cú pháp hợp lệ** hoặc **literal được escape**, tùy filter parser và use case.

Phòng vệ cần hai đường song song:

```text
PREVENTION:
  untrusted input
    -> schema validation
    -> fixed/typed LDAP filter builder
    -> RFC 4515 value escaping
    -> trusted base DN / scope / attrs / matching-rule allowlist
    -> directory ACL + tenant/object authorization
    -> size/time/paging/rate/concurrency budgets

MONITORING:
  trusted operationId + filterShapeId
    -> safe structural query metadata
    -> result category, count, duration, rate
    -> baseline per operation/service
    -> SIEM rules + correlation + triage
    -> remediation and regression tests
```

**Một malformed filter không tự chứng minh có data leak; một filter hợp lệ không tự chứng minh an toàn.** Cần đối chiếu dữ liệu đã trả, quyền thực tế của LDAP bind account và application caller, search scope, attributes và logs. Tương tự, **anomaly detection không thay input escaping hoặc query authorization**; hard security policy phải chặn từ source.

Bài học quan trọng nhất: **giám sát query shape không thu thập assertion values bí mật**, kết hợp quan sát hành vi với allowlisted query contracts, và dùng cảnh báo để nhanh chóng tìm ra chỗ **dữ liệu chưa tin cậy bị diễn giải thành LDAP filter syntax hoặc bị phép tìm kiếm quá rộng vượt quyền**.





