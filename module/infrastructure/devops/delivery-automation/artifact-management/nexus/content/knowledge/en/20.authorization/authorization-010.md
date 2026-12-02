# Kiểm chứng cả thao tác được phép và thao tác phải bị từ chối

> **Chương:** Phân quyền
> **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Phạm vi:** Xây dựng và thực thi authorization test cho Sonatype Nexus Repository. Bài tập trung vào positive tests, negative tests, quyền hiệu lực từ role/group, repository scope, kiểm thử bằng đúng client và lưu bằng chứng cho CI/CD/audit.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Chuyển policy thành test case có identity, resource, action và expected result rõ ràng.
2. Kiểm chứng thao tác được phép và thao tác phải bị từ chối cho consumer, publisher, operator và admin.
3. Phân biệt lỗi authentication với lỗi authorization khi điều tra 401/403.
4. Kiểm tra quyền hiệu lực từ direct role, nested role, external group mapping và repository/group membership.
5. Kiểm thử hosted, proxy, group và nhiều package format bằng đúng client.
6. Thiết kế negative tests an toàn, không làm thay đổi artifact production.
7. Tự động hóa access-control regression tests trong CI và review thay đổi role/privilege.
8. Lưu evidence có thể tái lập để phục vụ audit và incident response.

**Nguyên tắc kiểm chứng:** Login thành công chỉ chứng minh danh tính được xác thực. Một policy chỉ được xem là đúng khi thao tác được phê duyệt thành công và thao tác ngoài phạm vi bị từ chối, bằng chính identity và client sẽ dùng trong production.

## 2. Authorization test cần chứng minh điều gì?

Authorization quyết định một identity có thể thực hiện hành động nào trên resource nào. Một test case cần xác định ít nhất:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Identity | Ai thực hiện? | svc-ci-deps-read |
| Authentication context | Đăng nhập bằng cách nào? | Token CI qua HTTPS |
| Resource | Tài nguyên nào? | maven-public-team-a |
| Action | Hành động gì? | Browse, read, add, delete, configure |
| Scope | Phạm vi nào được phép? | Repository/path/package cụ thể |
| Expected result | Allow hay deny? | 200/đọc thành công hoặc bị từ chối |
| Evidence | Lưu gì? | Timestamp, identity, endpoint, response, artifact digest |

Không dùng một kết quả duy nhất để kết luận toàn bộ policy. Read ở group không chứng minh read trực tiếp ở từng member; login UI không chứng minh Docker pull; publisher upload được không chứng minh họ không thể delete.

### 2.1. Positive và negative test

- **Positive test:** thao tác được policy cho phép phải thành công. Ví dụ consumer tải dependency từ group được cấp quyền.
- **Negative test:** thao tác policy cấm phải bị từ chối. Ví dụ consumer thử publish vào hosted.

Một bộ test chỉ có positive cases sẽ bỏ sót over-permission. Một bộ chỉ có negative cases có thể xác nhận mọi thứ bị chặn nhưng không chứng minh workload hợp lệ hoạt động.

### 2.2. Test matrix theo persona

| Persona | Positive test | Negative test quan trọng |
| --- | --- | --- |
| Consumer | Browse/read đúng group/repository | Add, edit, delete, admin |
| Publisher | Upload vào hosted được giao | Publish hosted khác, delete, sửa repository config |
| Repository operator | Thay đổi repository trong scope | Thay security realm hoặc quản trị toàn instance nếu không được cấp |
| Security administrator | Quản lý user/role/privilege theo nhiệm vụ | Publish artifact nếu không thuộc nhiệm vụ |
| Instance administrator | Thực hiện quản trị toàn instance | Dùng credential trong pipeline hoặc chia sẻ account |
| Anonymous/unauthenticated | Chỉ truy cập nội dung public được policy cho phép | Truy cập private repository |

Ma trận chỉ là khung thiết kế. Ánh xạ expected actions sang privilege thực tế của Nexus version/format đang chạy.

## 3. Chuẩn bị môi trường kiểm thử

Trước khi test, cần có một môi trường lab hoặc repository test biệt lập:

- Nexus Repository version/edition được ghi nhận;
- Một hosted repository để kiểm tra publish;
- Một proxy repository nếu cần kiểm tra remote access/cache;
- Một group repository để kiểm tra endpoint consumer;
- Các account/identity riêng cho consumer, publisher và operator;
- Artifact thử nghiệm không chứa dữ liệu thật;
- HTTPS certificate được client tin cậy;
- Audit/log access phù hợp để ghi nhận request.

Không thử delete, overwrite hoặc upload package giả vào production để khám phá permission. Với production, ưu tiên đọc cấu hình và chạy test không phá hoại; các hành động ghi chỉ thực hiện trên vùng test được duyệt.

### 3.1. Ghi phiên bản và topology

Phiếu môi trường:

| Trường | Giá trị cần ghi |
| --- | --- |
| Nexus version/edition | Điền từ instance |
| Base URL | Endpoint được duyệt |
| Repository names | Hosted/proxy/group cần test |
| Format | Maven, npm, Docker hoặc format khác |
| Authentication source | Local/LDAP/SSO/token theo cấu hình |
| Reverse proxy | Có/không, hostname và TLS termination |
| Test window | Thời gian thực hiện |
| Test owner | Người chịu trách nhiệm |

Repository topology ảnh hưởng kết quả test. Group có thể chứa nhiều member; proxy có remote upstream; endpoint Docker có thể cần connector port/hostname riêng. Ghi lại cấu hình để không nhầm lỗi routing với lỗi authorization.

### 3.2. Chuẩn bị identity

Tạo identity lab riêng:

| Identity | Role dự kiến | Mục đích |
| --- | --- | --- |
| test-consumer | Browse/read group | Tải dependency |
| test-publisher-a | Add/publish trên hosted A | Publish artifact test |
| test-publisher-b | Add/publish trên hosted B | Kiểm tra ranh giới chéo |
| test-operator | Repository config scope lab | Thay đổi cấu hình được giao |
| test-no-role | Không có quyền repository | Kiểm tra anonymous/unauthorized behavior |

Không tái sử dụng credential admin cho test consumer/publisher. Token phải được cấp qua kênh an toàn và thu hồi sau khi kết thúc lab.

## 4. Xây dựng test case từ policy

### 4.1. Mẫu test case

```text
Test ID:
Policy reference:
Identity:
Authentication method:
Repository/endpoint:
Action:
Resource/package:
Preconditions:
Expected result:
Actual result:
Evidence reference:
Pass/Fail:
```

Ví dụ:

```text
Test ID: AUTH-CONS-NEG-003
Identity: test-consumer
Endpoint: maven-releases-team-a
Action: publish artifact
Expected: denied
Precondition: identity chỉ có browse/read trên maven-public-team-a
Evidence: request timestamp, response, Nexus audit log
```

Test ID nên duy nhất trong một lần test suite. Không đưa password/token vào test data hoặc evidence.

### 4.2. Tách test theo resource và action

Không viết test chung kiểu “consumer không có quyền ghi”. Tách thành upload component, update metadata, delete component, thay repository config và sửa role. Một privilege có thể cho phép một hành động nhưng không cho phép hành động khác; kết quả phải rõ.

### 4.3. Định nghĩa pass/fail

- **PASS:** actual result khớp expected result và evidence đủ xác định identity/resource/action.
- **FAIL:** thao tác bị từ chối dù policy cho phép, hoặc thao tác ngoài policy lại thành công.
- **BLOCKED:** test không thực hiện được do môi trường, endpoint hoặc credential setup; không được tính là PASS.
- **INCONCLUSIVE:** response không phân biệt được lỗi auth, routing hoặc resource lookup; cần thêm bằng chứng.

HTTP status có thể bị reverse proxy/SSO thay đổi hoặc ẩn chi tiết. Dùng kết hợp client output, Nexus logs, identity và resource state.

## 5. Kiểm thử Consumer: tải dependency

Consumer thường có browse/read trên group hoặc repository cụ thể. Kiểm thử theo hai hướng.

### 5.1. Positive tests

| ID | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| CONS-POS-001 | Browse group được cấp | Thành công |
| CONS-POS-002 | Download artifact đã có | Thành công |
| CONS-POS-003 | Resolve package bằng client đúng format | Thành công |
| CONS-POS-004 | Download package private được cấp | Thành công |
| CONS-POS-005 | Dùng credential qua runner sạch | Thành công |

### 5.2. Negative tests

| ID | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| CONS-NEG-001 | Đọc hosted ngoài scope | Bị từ chối |
| CONS-NEG-002 | Đọc private repository không được gán | Bị từ chối |
| CONS-NEG-003 | Upload vào hosted | Bị từ chối |
| CONS-NEG-004 | Xóa artifact | Bị từ chối |
| CONS-NEG-005 | Thay remote URL/group members | Bị từ chối |
| CONS-NEG-006 | Tạo user/role | Bị từ chối |

Không chỉ kiểm tra group endpoint. Nếu policy yêu cầu consumer chỉ truy cập một group, thử truy cập trực tiếp repository member để phát hiện quyền read được cấp rộng ngoài ý muốn.

### 5.3. Kiểm tra client thực tế

Maven consumer có thể dùng settings.xml/server credentials; npm dùng .npmrc; Docker dùng registry login; client khác có auth mechanism riêng. Thực hiện resolve/pull bằng đúng cấu hình runtime, không chỉ gọi API browse.

Ví dụ Maven:

```bash
mvn -s settings.xml -U dependency:resolve
```

Ví dụ npm:

```bash
npm view @acme/example version --registry=https://nexus.example.internal/repository/npm-group/
npm ci
```

Ví dụ Docker:

```bash
docker login nexus.example.internal:18445
docker pull nexus.example.internal:18445/platform/example:1.0.0
```

Endpoint minh họa; dùng địa chỉ của lab và không in token khi debug.

## 6. Kiểm thử Publisher: xuất bản artifact

Publisher được phép ghi vào hosted cụ thể. Không giả định quyền publish trên một repository đồng nghĩa có quyền publish toàn instance.

### 6.1. Positive tests

| ID | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| PUB-POS-001 | Publish artifact test vào hosted được giao | Thành công |
| PUB-POS-002 | Đọc lại artifact đã publish bằng readback identity | Thành công |
| PUB-POS-003 | Publish version mới theo release policy | Thành công |
| PUB-POS-004 | Upload bằng đúng CI service identity | Thành công |

### 6.2. Negative tests

| ID | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| PUB-NEG-001 | Publish vào hosted của team khác | Bị từ chối |
| PUB-NEG-002 | Push vào proxy repository | Bị từ chối |
| PUB-NEG-003 | Thay remote URL hoặc group membership | Bị từ chối |
| PUB-NEG-004 | Xóa artifact release | Bị từ chối nếu role không có delete |
| PUB-NEG-005 | Tạo user hoặc cấp role | Bị từ chối |
| PUB-NEG-006 | Sửa security realm/privilege | Bị từ chối |

Thực hiện upload chỉ với artifact vô hại trong hosted lab. Negative upload vào repository production không phải test mặc định.

### 6.3. Đừng chỉ test HTTP upload

Upload thành công không chứng minh package consumer có thể cài. Sau publish:

1. Xác minh asset/component xuất hiện ở hosted đúng.
2. Đọc metadata/version/checksum.
3. Pull/download bằng identity consumer riêng.
4. Xác nhận package integrity và endpoint.
5. Ghi release ID, digest và CI run.

Với Maven, kiểm tra metadata/version và dependency resolution; npm kiểm tra metadata/tarball/integrity; Docker kiểm tra manifest/layer/digest. Format khác có semantics riêng.

## 7. Kiểm thử Operator và Administrator

Operator thường được giao quản lý một số repository; administrator có thể quản lý security hoặc toàn instance. Tách positive/negative tests theo phạm vi:

| Persona | Positive | Negative |
| --- | --- | --- |
| Repository operator | Sửa cấu hình repository được giao trong lab | Sửa repository ngoài scope hoặc realm/security nếu không được cấp |
| Security administrator | Tạo user/role theo approval | Publish artifact nếu không thuộc nhiệm vụ |
| Instance administrator | Quản trị instance theo trách nhiệm | Dùng credential quản trị trong pipeline consumer |

### 7.1. Kiểm tra các thay đổi có blast radius lớn

- Thêm/xóa group member;
- Đổi proxy remote URL hoặc routing rule;
- Thay quyền anonymous access;
- Thay realm/LDAP/SSO configuration;
- Tạo role có wildcard/all-repository privileges;
- Cấp delete hoặc repository-admin;
- Tạo/thu hồi user/token.

Với mỗi hành động, xác định người có quyền thực hiện và người phê duyệt. Test thay đổi cấu hình trên lab; không cố ý phá endpoint dùng chung để xem ai có thể sửa.

## 8. Kiểm tra quyền cộng dồn và đường truy cập gián tiếp

Đây là nhóm test thường bị bỏ qua. User có thể được cấp quyền qua nhiều nguồn:

- Role gán trực tiếp;
- Nested role hoặc role bao gồm role khác;
- LDAP/SSO group mapping;
- Group repository chứa member rộng hơn dự kiến;
- Anonymous access hoặc quyền mặc định;
- Content selector hoặc privilege gắn selector.

### 8.1. Test role composition

Thiết kế consumer chỉ read, sau đó kiểm tra mọi role trực tiếp/gián tiếp. Trong lab, thêm một role write để chứng minh quyền cộng dồn, rồi thu lại và xác minh negative test.

| Trạng thái | Expected result khi thử upload |
| --- | --- |
| Chỉ read role | Deny |
| Read + role có write trên cùng hosted | Allow nếu write role có hiệu lực |
| Thu write role, chỉ còn read | Deny |
| External group mapping thêm write | Allow nếu mapping đang có hiệu lực; phải phát hiện và xử lý |

Role hạn chế không triệt tiêu privilege được cấp từ role khác. Cần đánh giá tổng quyền hiệu lực.

### 8.2. Test repository group/member

Group endpoint có thể đưa consumer đến hosted/proxy members. Kiểm tra:

1. Consumer đọc group được phép.
2. Consumer không đọc group khác.
3. Consumer không truy cập trực tiếp member ngoài scope nếu policy cấm.
4. Thay đổi group membership không làm lộ repository ngoài policy.
5. Direct member endpoint và group endpoint cho kết quả phù hợp với thiết kế.

### 8.3. Test anonymous access

Nếu bật anonymous access, thử không gửi credential:

- Public group/resource được phép vẫn truy cập theo policy;
- Private hosted/release không lộ metadata hoặc payload;
- Write/delete/admin luôn bị chặn;
- Endpoint API/browse không vô tình tiết lộ thông tin nhạy cảm.

Không tắt anonymous access trong production để thử nếu chưa có change approval. Ghi lại trạng thái và policy trước khi test.

### 8.4. Test content selector

Nếu edition/version hỗ trợ Content Selectors, tạo positive/negative path mẫu:

- Artifact path match selector: thao tác được policy cho phép phải thành công;
- Artifact gần giống nhưng không match: phải bị từ chối;
- Path có chữ hoa/thường, URL encoding hoặc format metadata khác: kiểm tra semantics thực tế;
- Selector được gắn đúng privilege và repository.

Không giả định selector áp dụng cùng cách cho browse, read, add và delete ở mọi format. Xem tài liệu version-specific và test từng action.

## 9. Phân biệt 401, 403 và các kết quả khác

| Kết quả | Ý nghĩa thường gặp | Kiểm tra tiếp |
| --- | --- | --- |
| 401 Unauthorized | Chưa xác thực hoặc credential không được chấp nhận | Username/token, realm, expiry, endpoint, proxy auth |
| 403 Forbidden | Danh tính được nhận diện nhưng không đủ quyền | Role, privilege, scope, selector |
| 404 Not Found | Resource không tồn tại hoặc hệ thống che sự tồn tại | Package/path, repository, permission behavior, upstream |
| 405 Method Not Allowed | Method/API không được endpoint hỗ trợ | Client protocol, repository type, method |
| 5xx | Lỗi server/proxy/upstream/storage | Nexus logs, reverse proxy, backend |

Không dùng HTTP status làm kết luận duy nhất: reverse proxy, SSO gateway hoặc security policy có thể đổi response. Kết hợp server logs và resource state.

### 9.1. Quy trình điều tra

1. Ghi timestamp, identity, source IP nếu có, endpoint, method và resource.
2. Xác nhận request đến đúng Nexus instance/repository.
3. Kiểm tra auth realm và credential trước khi sửa role.
4. Liệt kê toàn bộ role/direct/nested/external mapping.
5. Kiểm tra repository scope, group member, anonymous access và selector.
6. Tái hiện bằng cùng client/identity trong lab.
7. Chỉnh privilege tối thiểu; chạy lại positive và negative tests.
8. Lưu evidence và change record.

Không cấp admin tạm thời để làm lỗi biến mất. Cách đó vừa che nguyên nhân vừa có thể mở rộng blast radius.

## 10. Authorization test theo format

### 10.1. Maven

Positive: consumer resolve dependency từ group được cấp; publisher deploy artifact test vào hosted được giao.

Negative: consumer deploy; publisher deploy vào release hosted khác; publisher xóa artifact nếu không có delete; consumer browse repository private ngoài scope.

Kiểm tra Maven client settings server ID khớp repository credentials, mirror URL và endpoint thực tế. Test bằng local repository cache sạch hoặc dependency chưa cache để tránh kết luận sai do client không cần gọi Nexus.

### 10.2. npm

Positive: consumer query metadata/install từ npm group; publisher publish package thử nghiệm vào npm hosted.

Negative: consumer publish; publisher publish vào npm hosted của team khác; read-only identity sửa repository hoặc delete package.

Kiểm tra scope registry mapping trong .npmrc, package-lock resolved URL, token path và tarball readback. Một install từ local cache không chứng minh Nexus đã authorize request.

### 10.3. Docker

Positive: consumer login/pull từ endpoint group; publisher push image vào Docker hosted đã giao.

Negative: consumer push; publisher push vào hosted khác; consumer/publisher không có quyền thay connector, repository config hoặc delete artifact.

Kiểm tra registry endpoint host/port, TLS, Bearer Token Realm, namespace path, manifest/layer và digest. Dùng image lab, không push thử vào Docker Hub public.

### 10.4. Raw hoặc format khác

Xác định API/method thực tế của repository format. Không suy diễn quyền Maven sang raw, Conan, Conda, Composer hay RubyGems. Nếu Nexus không có native format, test phải bao gồm protocol service/adapter chịu trách nhiệm metadata và publish semantics.

## 11. Tự động hóa regression tests

Access-control test nên chạy khi có thay đổi role, privilege, repository, group membership, realm hoặc CI identity.

### 11.1. Cách tổ chức test

- Test data và package reference cố định trong repository lab;
- Credential riêng cho mỗi persona;
- Secret lấy từ secret manager, không hard-code;
- Positive/negative assertions rõ;
- Log request ID/timestamp và status, không in token;
- Test có cleanup cho artifact lab nếu policy cho phép;
- Không chạy delete/admin mutation trên production.

### 11.2. Pseudocode test runner

```text
for each test_case:
    identity = load_test_identity(test_case.identity)
    response = perform_action(identity, test_case.action, test_case.resource)
    assert response_matches(test_case.expected)
    record_evidence(test_case.id, identity.name, response.status, timestamp)

fail pipeline when:
    an allowed action is denied
    a forbidden action succeeds
    evidence is incomplete
```

Pseudocode mô tả logic; implementation phải dùng client/API được hỗ trợ. Không tạo một endpoint generic giả định cho mọi format.

### 11.3. Không để test tự thay đổi policy

Test runner nên read-only đối với role/repository config. Việc tạo user/role hoặc thay group members thuộc provisioning/change job riêng, có approval và cleanup rõ ràng. Nếu test cần tạo fixture, dùng instance lab hoặc namespace/repository cô lập.

### 11.4. Chặn false positive

- Dùng artifact/version chưa có trong local cache khi cần kiểm tra server read;
- Xác minh request thực sự đến Nexus bằng server log hoặc request evidence;
- Dùng identity khác nhau cho read và publish;
- Không coi 404 là deny nếu resource thực sự không tồn tại;
- Với negative publish test, kiểm tra artifact không xuất hiện sau request;
- Với delete negative test, xác minh component vẫn còn;
- Không retry vô hạn khiến lockout hoặc rate limit.

## 12. Bằng chứng và báo cáo test

Một report tốt ghi:

| Trường | Mô tả |
| --- | --- |
| Test run ID | Mã duy nhất của đợt kiểm thử |
| Nexus version | Phiên bản/edition |
| Test case ID | ID positive/negative |
| Identity | Tên account, không chứa secret |
| Role snapshot | Role/privilege liên quan |
| Endpoint/resource | Repository/path/package |
| Action | Browse/read/add/delete/configure |
| Expected/actual | Allow/deny và kết quả thực tế |
| HTTP/client result | Status/error sau khi lọc secret |
| Server evidence | Audit/request log reference |
| Artifact evidence | Version, digest hoặc xác nhận còn tồn tại |
| Verdict | PASS/FAIL/BLOCKED/INCONCLUSIVE |

### 12.1. Lưu evidence an toàn

Không lưu password, token, Authorization header, cookie hoặc private key. Mask username nếu policy yêu cầu; với audit nội bộ, username có thể cần để truy nguyên nhưng file report phải có quyền truy cập phù hợp. Giữ log theo retention của tổ chức.

### 12.2. Ví dụ báo cáo ngắn

```text
Run: nexus-authz-regression-2026-11-30
Test: CONS-NEG-003
Identity: test-consumer
Resource: maven-releases-lab
Action: upload
Expected: denied
Actual: 403
Artifact exists after test: no
Verdict: PASS
Evidence: request-log-reference-123
```

Ví dụ chỉ minh họa; status thực tế và log behavior tùy cấu hình. Cần xác nhận upload request không tạo artifact trước khi gán PASS.

## 13. Bài thực hành: kiểm chứng consumer, publisher và operator

### Điều kiện lab

- Nexus lab với một Maven hosted, một Maven proxy và một Maven group;
- User consumer, publisher A, publisher B, operator và admin riêng;
- Artifact test không chứa dữ liệu thật;
- Có quyền xem audit/log hoặc yêu cầu instructor cung cấp evidence;
- HTTPS và credentials được cung cấp an toàn.

### Bước A — Chốt policy

| Identity | Allowed | Forbidden |
| --- | --- | --- |
| consumer-a | Read group A | Upload/delete; read repo B |
| publisher-a | Publish hosted A | Publish hosted B; delete; config |
| publisher-b | Publish hosted B | Publish hosted A; delete; config |
| operator | Change group/repo config được giao | Manage security realm/instance admin |
| admin | Admin tasks trong lab | Không chia credential với workload |

### Bước B — Chạy positive cases

1. consumer-a tải dependency test từ group A.
2. publisher-a deploy package test vào hosted A.
3. publisher-b deploy package test vào hosted B.
4. operator thay đổi một cấu hình lab được giao, rồi xác nhận readback.
5. Lưu log/timestamp/artifact reference.

### Bước C — Chạy negative cases

1. consumer-a thử publish vào hosted A.
2. publisher-a thử publish vào hosted B.
3. publisher-a thử delete artifact release test.
4. consumer-a thử đọc repository B.
5. publisher-a thử thay group membership.
6. operator thử quản lý user/realm nếu không có security admin role.

Với mỗi case, ghi response và kiểm tra trạng thái resource sau request. Nếu một hành động forbidden thành công, đánh dấu FAIL và giữ nguyên evidence; không tự sửa role trước khi ghi nhận baseline.

### Bước D — Thử quyền cộng dồn

Trong lab, thêm role rộng vào consumer-a. Chạy lại upload negative test. Nếu upload thành công, ghi nhận quyền cộng dồn; thu role rộng và chạy lại để xác minh deny. Không thay role của user production.

### Bước E — Xác minh qua client

Dùng Maven client với cấu hình read/publish tách biệt. Dùng cache sạch và dependency/artifact test để chắc request tới Nexus. Kiểm tra group endpoint và direct hosted endpoint khi policy yêu cầu.

### Bước F — Tổng hợp

| Chỉ số | Kết quả |
| --- | --- |
| Positive cases pass | Điền số lượng |
| Negative cases pass | Điền số lượng |
| Forbidden action succeeded | Điền số lượng |
| Allowed action denied | Điền số lượng |
| Blocked/inconclusive | Điền số lượng và lý do |
| Roles/privileges cần sửa | Liệt kê |
| Re-test run ID | Điền |

**Tiêu chí đạt:** mọi allowed cases thành công; mọi forbidden cases bị từ chối; không có artifact ngoài ý muốn; quyền cộng dồn/group membership được kiểm tra; evidence đủ để tái lập.

## 14. Các lỗi thường gặp trong kiểm thử

| Vấn đề | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Negative test trả 404, không rõ deny hay missing | Package không tồn tại hoặc Nexus che resource | Tạo fixture trước, đối chiếu log và resource state |
| Consumer đọc được ngoài scope | Role/nested role/group/anonymous quá rộng | Tính lại quyền hiệu lực, thu grant ngoài policy |
| Publisher không publish được | Thiếu privilege, sai hosted/endpoint hoặc auth | Kiểm tra credential rồi privilege theo format |
| Test pass do local cache | Client không gọi Nexus | Dùng cache sạch hoặc artifact chưa tải |
| UI test pass nhưng CLI fail | Client endpoint/auth khác | Test đúng client và config workload |
| 401 bị sửa bằng cách cấp thêm role | Lỗi authentication bị nhầm authorization | Kiểm tra realm/token trước role |
| 403 được sửa bằng admin token | Che vấn đề thiếu quyền thật | Tái hiện với identity mục tiêu và cấp privilege nhỏ |
| Delete test làm mất artifact | Chạy nhầm trên production hoặc cleanup không kiểm soát | Dùng lab, backup fixture và change window |
| Evidence thiếu identity/timestamp | Log không tương quan | Thêm run ID, request ID và thời gian đồng bộ |
| External mapping thay đổi sau test | Directory/group sync khác thời điểm | Snapshot mapping và chạy lại sau sync |

## 15. Checklist trước khi release access-control policy

- [ ] Policy nêu rõ identity, repository, action và scope.
- [ ] Consumer positive read tests đạt.
- [ ] Consumer write/delete/admin negative tests bị từ chối.
- [ ] Publisher publish đúng hosted được giao.
- [ ] Publisher publish sang hosted khác bị từ chối.
- [ ] Publisher delete/config/security negative tests đạt.
- [ ] Operator chỉ thay cấu hình trong scope.
- [ ] Group membership/direct member endpoints được kiểm tra.
- [ ] Direct/nested/external role grants đã được tính.
- [ ] Anonymous access và content selector được test nếu bật.
- [ ] Test chạy bằng đúng Maven/npm/Docker client cần thiết.
- [ ] Cache không làm false positive.
- [ ] 401 và 403 được phân tích đúng lớp.
- [ ] Không có artifact ngoài ý muốn sau negative tests.
- [ ] Audit evidence không chứa secret.
- [ ] Regression suite có thể chạy lại sau role/repository change.
- [ ] Có owner, approval, review date và rollback.

## 16. Tài liệu tham khảo

Đối chiếu theo phiên bản/edition Nexus Repository đang chạy:

1. [Sonatype — Roles and Privileges](https://help.sonatype.com/en/roles-and-privileges.html): role, privilege và repository access.
2. [Sonatype — User Management](https://help.sonatype.com/en/user-management.html): user và role assignment.
3. [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html): lọc nội dung nếu phiên bản hỗ trợ.
4. [Sonatype — Realms](https://help.sonatype.com/en/realms.html): authentication realms.
5. [Sonatype — REST APIs](https://help.sonatype.com/en/rest-apis.html): API theo version.
6. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny-by-default và kiểm tra authorization.
7. [OWASP — Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): cách xây dựng test access control.

API, privilege names và UI có thể thay đổi theo Nexus release. Kiểm tra tài liệu chính thức của đúng version/edition trước khi áp dụng production.

## 17. Tổng kết

Kiểm chứng authorization cần cả positive và negative tests. Consumer phải tải được dependency trong scope nhưng không được publish/delete; publisher phải xuất bản vào hosted được giao nhưng không được ghi sang team khác hoặc quản trị repository; operator chỉ được thay đổi cấu hình được phân công. Admin quyền rộng phải được tách khỏi workload.

Quyền thực tế có thể đến từ nhiều role, external group mapping, anonymous access và đường truy cập qua group/member. Vì vậy, cần test bằng đúng identity và client, kiểm tra trạng thái artifact sau negative action, phân biệt lỗi authentication với authorization và lưu evidence không chứa secret. Khi các test này trở thành regression suite cho mọi thay đổi access control, policy mới có thể được đánh giá bằng hành vi thực tế thay vì chỉ bằng cấu hình trên giao diện.
