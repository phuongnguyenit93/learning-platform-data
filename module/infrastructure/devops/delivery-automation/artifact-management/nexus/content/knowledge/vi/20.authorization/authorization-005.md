# Dùng content selector để giới hạn một phần nội dung

## 1. Mục tiêu và tình huống sử dụng

Trong Sonatype Nexus Repository, quyền repository thông thường có thể áp dụng trên toàn repository. Khi nhiều team chia sẻ một repository, tổ chức đôi khi cần giới hạn một nhóm chỉ truy cập một phần nội dung, ví dụ Maven namespace, package npm hoặc một đường dẫn Raw.

**Content selector** mô tả tập nội dung bằng biểu thức điều kiện, sau đó được dùng trong privilege phù hợp để giới hạn những hành động được cấp trên phần nội dung đó. Trong Nexus Repository 3, cơ chế này thường được cấu hình bằng Content Selector và privilege loại Repository Content Selector. Cú pháp selector, thuộc tính và action hỗ trợ phụ thuộc Nexus version/edition.

Ví dụ mục tiêu:
- Team Payments chỉ đọc Maven artifact dưới namespace com/acme/payments.
- Team Mobile chỉ truy cập một package npm được chỉ định.
- Publisher chỉ thao tác trên khu vực Raw dành cho team.
- Auditor đọc một phạm vi artifact để đối soát release.

Bài này hướng dẫn xây selector, gắn vào privilege, ánh xạ privilege qua role và xác minh quyền hiệu lực. Nội dung thuộc chương **Phân quyền** của module Sonatype Nexus Repository, nơi quản lý repository, artifact, quyền truy cập và workflow phát hành.

> **Phạm vi:** Ví dụ minh họa Nexus Repository 3. Vị trí menu, loại selector, thuộc tính, action và hành vi theo repository format thay đổi theo version/edition. Hãy kiểm tra tài liệu của instance thực tế và thử ở repository sandbox trước production.

## 2. Content selector hoạt động ở đâu?

Content selector là biểu thức lọc nội dung repository theo thuộc tính mà Nexus cung cấp cho selector engine. Selector không phải user, role hay repository; nó xác định **nội dung nào** được privilege áp dụng.

```mermaid
flowchart TD
    U["User / CI identity"] --> R["Nexus role(s)"]
    R --> P["Repository Content Selector privilege"]
    P --> S["Content selector expression"]
    S --> C{"Content matches?"}
    C -- Yes --> A["Privilege applies to this content"]
    C -- No --> D["This privilege does not apply"]
    A --> X["Repository content"]
```

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| User/group | Ai đang truy cập? | LDAP group payments-readers |
| Role | User nhận tập quyền nào? | role-payments-read |
| Repository | Quyền nằm trên repository nào? | maven-hosted |
| Content selector | Nội dung nào được chọn? | Path thuộc namespace Payments |
| Action | Được làm gì? | Browse hoặc read nếu hỗ trợ |

Không nhầm selector với một chính sách deny. Selector xác định phạm vi mà privilege cụ thể áp dụng. Khi selector không match, privilege đó không cấp quyền cho nội dung ấy; user vẫn có thể có quyền từ role khác, privilege rộng hơn hoặc anonymous access.

## 3. Khi nào nên dùng content selector?

| Nhu cầu | Ví dụ scope | Cần kiểm tra |
| --- | --- | --- |
| Giới hạn Maven group | com/acme/payments | Path layout và metadata Maven |
| Giới hạn Raw folder | payments/releases/ | Path mà selector nhìn thấy |
| Giới hạn npm package | Một package name/namespace | Thuộc tính npm được hỗ trợ |
| Chỉ cho đọc một vùng | Namespace của team | Browse/read action |
| Giới hạn publish/delete | Vùng nội dung được quản lý | Add/edit/delete semantics |

Không dùng selector làm giải pháp duy nhất khi cần cô lập dữ liệu mạnh, kiểm soát secret, tách blob store/retention/backup hoặc ngăn mọi hình thức truy cập API/quản trị ngoài phạm vi selector hỗ trợ. Nếu yêu cầu là ranh giới tin cậy cứng, cân nhắc repository riêng, role riêng và biện pháp cô lập khác.

## 4. Hiểu selector expression và thuộc tính

Nexus Content Selector sử dụng CSEL (Content Selector Expression Language) trong các phiên bản hỗ trợ. Cấu trúc và tập thuộc tính được phép phụ thuộc version. Hai thuộc tính thường gặp trong ví dụ là:
- format: định dạng repository, ví dụ maven2 hoặc raw.
- path: đường dẫn content mà selector engine đánh giá.

Biểu thức Maven minh họa:

```text
format == "maven2" and path =^ "/com/acme/payments/"
```

Biểu thức này chọn nội dung thuộc format Maven2 và path bắt đầu bằng namespace Payments. Hãy xác nhận operator, thuộc tính và path representation trong CSEL documentation của Nexus version thực tế.

### 4.1. Toán tử

Một số toán tử thường gặp trong biểu thức:
- ==: so sánh bằng.
- !=: so sánh khác.
- =^: kiểm tra tiền tố.
- =$: kiểm tra hậu tố.
- =~: so khớp regular expression.

Tập toán tử và cú pháp cần được xác minh trong tài liệu phiên bản. Ưu tiên biểu thức đơn giản, dễ review; tránh regex phức tạp nếu path prefix đáp ứng nhu cầu.

Ví dụ Raw path:

```text
format == "raw" and path =^ "/payments/releases/"
```

Ví dụ kết hợp điều kiện:

```text
format == "maven2" and path =^ "/com/acme/payments/" and path =$ ".pom"
```

Đây là ví dụ tư duy lọc. Xác minh path có dấu slash đầu/cuối hay không, cách biểu diễn asset/component và cách Nexus đánh giá extension trong format tương ứng.

### 4.2. Path cần được kiểm tra thực tế

Đừng suy luận path chỉ từ cách package hiện trong UI. Một artifact có thể có component coordinates, asset path, metadata, checksum và nhiều asset thuộc cùng component. Hãy tạo artifact test, xem path/attributes mà selector engine sử dụng và thử biểu thức trên các mẫu đó.

## 5. Thiết kế selector an toàn, dễ bảo trì

| Tên selector | Mục đích |
| --- | --- |
| sel-maven-payments | Maven namespace Payments |
| sel-raw-payments-releases | Raw path release Payments |
| sel-npm-acme-ui | Package npm được duyệt nếu hỗ trợ |
| sel-audit-approved-artifacts | Phạm vi artifact dành cho audit |

Nguyên tắc:
1. Scope rõ, chỉ bao gồm format và path cần thiết.
2. Tránh wildcard quá rộng.
3. Có owner cho từng selector.
4. Tránh duplicate expression cho cùng mục đích.
5. Lưu expression, lý do, owner và ngày thay đổi trong quy trình quản trị.
6. Có positive và negative test, gồm path tiền tố gần giống.

Không xem tên selector như biện pháp bảo mật. Điều kiện thực thi nằm trong biểu thức và privilege được gán.

## 6. Tạo content selector trong Nexus

Tên menu có thể thay đổi theo version. Trong UI quản trị, tìm khu vực Security/Content Selectors hoặc mục tương ứng.

Quy trình:
1. Đăng nhập bằng tài khoản quản trị được phân công.
2. Mở chức năng Content Selectors.
3. Tạo selector với tên rõ nghĩa.
4. Nhập biểu thức CSEL.
5. Lưu selector.
6. Dùng chức năng preview/test nếu phiên bản có.
7. Kiểm tra selector match artifact dự kiến và loại trừ artifact ngoài phạm vi.

Ví dụ:

```text
Name: sel-maven-payments
Expression:
format == "maven2" and path =^ "/com/acme/payments/"
```

Ví dụ Raw:

```text
Name: sel-raw-payments-releases
Expression:
format == "raw" and path =^ "/payments/releases/"
```

Tên và expression chỉ mang tính minh họa. Không gắn selector vào role production trước khi kiểm tra path thực tế và negative cases.

### 6.1. Test selector

| Artifact path | Kết quả mong đợi |
| --- | --- |
| /com/acme/payments/api/2.1/api-2.1.pom | Match |
| /com/acme/payments/common/2.1/common-2.1.jar | Match |
| /com/acme/mobile/app/2.1/app-2.1.pom | Không match |
| /com/acme/payments-old/api/2.1/api.pom | Không match nếu cần ranh giới chính xác |
| /com/acme/payments | Kiểm tra edge case không có slash cuối |

Prefix /com/acme/payments/ giúp tránh match nhầm /com/acme/payments-old/ trong ví dụ. Vẫn cần kiểm tra representation và path normalization trong Nexus version.

## 7. Tạo Repository Content Selector privilege

Tạo selector chưa tự cấp quyền. Cần tạo privilege sử dụng selector đó.

Trong khu vực Security/Privileges, chọn loại Repository Content Selector nếu version/edition có hỗ trợ. Cấu hình theo các trường UI yêu cầu, thường gồm:
- Tên privilege.
- Repository format.
- Repository cụ thể.
- Content selector.
- Action được cấp.

Ví dụ ý định:

```text
Privilege: priv-maven-payments-read
Format: Maven2
Repository: maven-hosted
Selector: sel-maven-payments
Action: browse + read (nếu UI/version cung cấp)
```

Action cụ thể phụ thuộc Nexus version và loại privilege. Không giả định mọi format hỗ trợ cùng action, hoặc read luôn bao gồm browse. Đọc mô tả action trong UI/tài liệu và kiểm tra bằng client thực tế.

### 7.1. Browse và read

Trong nhiều cấu hình Nexus, browse cho phép liệt kê/duyệt nội dung, còn read cho phép lấy nội dung. User chỉ có browse có thể thấy artifact nhưng không download; user chỉ có read có thể không browse theo cách mong muốn. Ngữ nghĩa phụ thuộc version/format.

Nếu use case cần cả tìm kiếm/duyệt và tải, kiểm tra:
- Mở trang repository/browse.
- Tìm component.
- Download POM/JAR hoặc file cần dùng.
- Dùng Maven/client thực tế restore từ repository.

Không cấp browse/read toàn repository chỉ để chữa lỗi UI nếu điều đó mở rộng phạm vi quá yêu cầu.

### 7.2. Action ghi và xóa

Nếu UI cho phép action add, edit hoặc delete trên content selector, chỉ cấp sau khi xác minh semantics theo format/version. Với publisher, kiểm tra privilege client upload cần và phạm vi delete có thể tác động. Selector hẹp vẫn gây tác động lớn nếu expression quá rộng.

## 8. Ánh xạ privilege vào role và user/group

Sau khi tạo privilege, đưa nó vào role phù hợp. Ví dụ:

```text
Role: role-payments-reader
Privileges:
  - priv-maven-payments-read

LDAP group:
  - payments-readers
```

CI publisher có thể cần một role riêng với quyền read dependency từ nguồn được duyệt và upload vào hosted repository Payments. Không cần quyền quản trị realm, tạo repository hoặc xóa asset team khác.

Quy trình:
1. Tạo role có tên và owner rõ.
2. Thêm đúng content selector privileges.
3. Gán role cho user/group hoặc identity mapping được hỗ trợ.
4. Đăng nhập bằng test identity.
5. Kiểm tra hành động được phép và bị từ chối.
6. Kiểm tra effective permissions, gồm role khác mà user nhận.

Không gắn selector privilege vào role vốn đã có browse/read toàn repository rồi kết luận user đã bị giới hạn.

## 9. Quyền cộng dồn và tránh mở rộng ngoài ý muốn

Nexus có thể cấp quyền từ direct user roles, LDAP/SSO group mapping, local roles, built-in roles và anonymous access.

Ví dụ:
- Role A: read chỉ namespace com/acme/payments.
- Role B: read toàn bộ maven-hosted.
- User nhận cả A và B.

User vẫn có thể đọc toàn repository nhờ Role B. Selector ở Role A không phủ định privilege rộng ở Role B.

| Nguồn quyền | Câu hỏi |
| --- | --- |
| User trực tiếp | Có role gán thẳng nào không? |
| LDAP/AD group | Có group rộng hoặc nested group không? |
| Local role | Có role cũ chưa thu hồi? |
| Built-in role | Có quyền mặc định/quản trị bao quát? |
| Anonymous | Request không login có read được không? |
| Repository privilege | Có browse/read toàn repository không? |
| Selector privilege | Selector và action đúng scope không? |

Content selector không phải deny rule áp lên mọi quyền khác. Khi cần cô lập mạnh, loại bỏ privilege rộng và cân nhắc repository riêng.

## 10. Kiểm thử quyền từ góc nhìn client

### 10.1. Positive tests

Tài khoản payments-reader cần:
- Truy cập đúng repository.
- Browse namespace Payments nếu có browse.
- Download artifact được chọn.
- Restore dependency cần thiết qua Maven/client.
- Không cần quyền admin.

### 10.2. Negative tests

Cùng identity cần bị từ chối với namespace Mobile, namespace Payments-Old ngoài scope, repository khác, upload/delete khi chỉ có read và thao tác quản trị.

Không chỉ test giao diện web. Maven, npm, NuGet, Docker hoặc HTTP client gọi endpoint khác nhau. Kiểm tra protocol thực tế mà user sử dụng.

| Identity | Artifact Payments | Artifact Mobile | Upload Payments | Admin repository |
| --- | --- | --- | --- | --- |
| payments-reader | Allow read | Deny | Deny | Deny |
| payments-publisher | Allow read theo scope | Deny | Allow theo policy | Deny |
| mobile-reader | Deny | Allow read | Deny | Deny |
| nexus-admin | Theo quyền admin | Theo quyền admin | Theo quyền admin | Allow theo phân công |

Đây là kết quả mong muốn; phải xác nhận bằng test sau khi gán tất cả role/group.

## 11. Ví dụ theo repository format

### 11.1. Maven

Maven group path thường biểu diễn groupId với dấu chấm chuyển thành slash:

```text
com.acme.payments:payment-api:2.7.1
com/acme/payments/payment-api/2.7.1/payment-api-2.7.1.jar
```

Selector path prefix có thể khoanh namespace:

```text
format == "maven2" and path =^ "/com/acme/payments/"
```

Kiểm cả POM, JAR, sources, javadoc, checksum và metadata cần thiết. Selector chỉ match một extension có thể làm Maven resolution thiếu asset.

### 11.2. Raw

```text
format == "raw" and path =^ "/payments/releases/"
```

Test binary, checksum, SBOM và manifest trong path; xác nhận selector không vô tình bao gồm payments-dev.

### 11.3. npm và format khác

Cấu trúc package và thuộc tính selector khác theo format. Không giả định npm name được biểu diễn giống Maven group path hoặc Raw path. Xác minh thuộc tính CSEL hỗ trợ cho npm/NuGet/Docker trong Nexus version và test trên repository type tương ứng.

Nếu biểu thức không thể mô tả chính xác namespace package, cân nhắc repository riêng thay vì regex phức tạp khó audit.

## 12. Quản lý thay đổi selector

Selector là một phần của chính sách truy cập. Thay đổi expression có thể mở rộng hoặc thu hẹp dữ liệu mà user được xem/sửa.

Quy trình:
1. Tạo ticket nêu nhu cầu, owner và repository.
2. Lưu expression hiện tại và expression đề xuất.
3. Review positive/negative test cases.
4. Thử trên staging/sandbox.
5. Kiểm tra role nào đang dùng selector.
6. Áp dụng qua change control.
7. Xác minh effective permissions.
8. Lưu audit record và rollback plan.

Không đổi selector dùng chung mà chưa đánh giá các role/privilege phụ thuộc; một thay đổi có thể ảnh hưởng nhiều team.

## 13. Chẩn đoán lỗi content selector

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| User không thấy artifact cần thiết | Selector quá hẹp/sai path | Inspect path/attributes, test expression |
| User thấy ngoài scope | Privilege rộng khác hoặc expression rộng | Effective roles, anonymous, group mapping |
| Browse được nhưng download 403 | Thiếu read action/privilege | Browse/read action và request |
| Download được nhưng UI không browse | Thiếu browse action | Browse privilege theo version |
| Maven thiếu POM/JAR | Selector không match mọi asset | Path extension, metadata, checksum |
| Invalid expression | Sai cú pháp/operator/attribute | CSEL docs, quotes, parentheses |
| Selector Raw chạy nhưng npm không | Format attributes/path khác | Format-specific support |
| User mới vẫn có quyền cũ | Session/cache hoặc membership chưa cập nhật | Re-login, cache/session, role mapping |
| Publisher upload 403 | Thiếu action/selector hoặc path ngoài scope | Upload action, hosted repository, effective role |
| User xóa ngoài ý muốn | Role khác có delete rộng | Effective privileges và membership |

Runbook:
1. Ghi principal, repository, request URL/path, method và HTTP status.
2. Xác định artifact thuộc format/repository nào.
3. Kiểm expression và path/attributes thực tế.
4. Kiểm privilege: repository, format, selector và action.
5. Kiểm mọi role, group, direct assignment và anonymous access.
6. So sánh positive/negative tests.
7. Kiểm session/cache khi group mapping thay đổi.
8. Điều chỉnh selector/role ở staging.
9. Re-test browse/read/write/delete bằng test identity.
10. Lưu kết quả và cập nhật runbook/owner.

## 14. Tình huống thực hành

**Tình huống A.** Team Payments dùng Maven hosted chung, chỉ nên đọc com.acme.payments.

**Đáp án:** Tạo selector giới hạn format Maven và path namespace; tạo Repository Content Selector privilege với repository/action phù hợp; gắn role reader; kiểm POM/JAR Payments đọc được và Mobile bị từ chối. Xác nhận không còn role read toàn repository.

**Tình huống B.** User có selector Payments nhưng vẫn đọc Mobile.

**Đáp án:** Có thể user nhận privilege browse/read toàn repository từ role khác, LDAP group hoặc anonymous access. Kiểm effective permissions, không chỉ selector riêng.

**Tình huống C.** User browse package nhưng Maven restore nhận 403.

**Đáp án:** Kiểm read action và request POM/JAR/checksum/metadata. Browse và read có thể là action riêng; test Maven client theo Nexus version.

**Tình huống D.** Prefix /com/acme/payments cũng match payments-old.

**Đáp án:** Giới hạn ranh giới path bằng slash cuối nếu representation phù hợp, ví dụ /com/acme/payments/; test cả edge case.

**Tình huống E.** CI publisher upload ngoài namespace.

**Đáp án:** Kiểm privilege add/upload có selector đúng repository và identity có quyền rộng nào khác không. Test upload path được phép lẫn bị cấm.

**Tình huống F.** Nhiều team mất quyền sau khi sửa expression.

**Đáp án:** Xác định role/privilege tái sử dụng selector, so expression cũ/mới, rollback theo change record và test từng nhóm.

**Tình huống G.** Selector Maven không dùng nguyên trạng cho npm.

**Đáp án:** Path/attributes phụ thuộc format. Dùng selector hỗ trợ cho format/version hoặc tách repository; không copy expression chỉ đổi chuỗi format mà không test.

## 15. Checklist nghiệm thu

- [ ] Xác định Nexus version/edition và khả năng content selector.
- [ ] Xác định repository format và path/attributes selector engine đánh giá.
- [ ] Expression có owner, tên rõ và scope tối thiểu.
- [ ] Có positive và negative tests, gồm path tiền tố gần giống.
- [ ] Tạo đúng Repository Content Selector privilege.
- [ ] Chọn đúng repository, selector và action theo version.
- [ ] Gắn privilege vào role chuyên biệt; không cấp quyền rộng ngoài ý muốn.
- [ ] Kiểm LDAP group, local role, built-in role và anonymous access.
- [ ] Kiểm effective permissions bằng test identities.
- [ ] Test browse/read và upload/delete nếu được dùng.
- [ ] Test bằng package client/API thực tế, không chỉ UI.
- [ ] Thay đổi selector có review, staging test, audit và rollback.
- [ ] Có runbook cho 403, thiếu metadata và expression mismatch.
- [ ] Cân nhắc repository riêng nếu cần ranh giới cô lập mạnh hơn.

## 16. Kết luận

Content selector giúp thu hẹp phạm vi nội dung mà một privilege Nexus áp dụng, thường bằng biểu thức CSEL dựa trên format và path/thuộc tính được hỗ trợ. Để giới hạn truy cập, cần tạo selector, tạo Repository Content Selector privilege với repository/action phù hợp, rồi gán privilege qua role cho user/group.

Selector không tự tạo quyền và cũng không phủ định quyền rộng từ role khác. Phải kiểm effective permissions, anonymous access và group mapping; thử cả truy cập được phép lẫn bị từ chối bằng client thực tế. Khi path, format, action hoặc version khác nhau, xác minh tài liệu và thử trong sandbox. Nếu cần cô lập dữ liệu mạnh, cân nhắc repository riêng thay vì dựa riêng vào một biểu thức selector.

