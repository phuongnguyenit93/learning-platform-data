# Tạo vai trò chỉ đọc và vai trò xuất bản có phạm vi hẹp

## Mục tiêu thực hành

Trong bài lab này, bạn cấu hình hai vai trò trên Sonatype Nexus Repository 3 cho một kho Maven hosted:

- **Reader** có thể xem và tải artifact trong repository được chỉ định nhưng không thể xuất bản, sửa hoặc xóa nội dung.
- **Publisher** có thể xuất bản artifact trong namespace Maven của nhóm `com.acme.payments`, nhưng không thể ghi vào namespace khác hoặc xóa artifact.

Bạn sẽ tạo content selector, privilege và role, gán role cho tài khoản thử nghiệm, sau đó kiểm tra quyền bằng cả thao tác được phép và bị từ chối. Bài lab áp dụng mô hình RBAC của Nexus: privilege xác định hành động trên tài nguyên, role tập hợp privilege và user nhận quyền thông qua role.

## Kịch bản và mô hình quyền

Giả sử nhóm phát triển Payments cần tải artifact từ `maven-releases-lab`; pipeline của nhóm chỉ được publish các tọa độ thuộc groupId `com.acme.payments`. Nhóm HR có namespace riêng và không được phép ghi vào namespace Payments.

```mermaid
flowchart TD
    A[Nexus hosted repository: maven-releases-lab]
    A --> R[Role: lab-maven-readonly]
    R --> RP[Privilege: repository read + browse]
    A --> S[Content selector: com.acme.payments]
    S --> P[Privilege: add + edit]
    P --> PR[Role: lab-maven-payments-publisher]
    RP --> U1[User: lab-reader]
    PR --> U2[User: lab-publisher]
```

Các quyền repository có ý nghĩa riêng:

| Action | Tác dụng | Dùng trong bài lab |
|---|---|---|
| `read` | Cho phép client như Maven, curl hoặc REST tải nội dung | Reader |
| `browse` | Cho phép xem cây nội dung trong giao diện Browse và tìm kiếm theo quyền được cấp | Reader |
| `add` | Cho phép gửi POST để thêm nội dung | Publisher |
| `edit` | Cho phép gửi PUT để tải lên hoặc sửa nội dung | Publisher |
| `delete` | Cho phép xóa nội dung | Không cấp cho hai role |

`read` và `browse` không thay thế nhau. Tài khoản chỉ có `read` có thể tải artifact bằng Maven hoặc curl nhưng không nhất thiết thấy mục Browse trên giao diện. Tài khoản chỉ có `browse` có thể xem nội dung trong UI nhưng không có quyền tải artifact bằng client. Vì vậy, role Reader trong bài này nhận cả hai quyền. Nếu chỉ cần tải dependency bằng CI mà không cần Browse UI, có thể bỏ `browse`.

Publisher dùng content selector để giới hạn quyền ghi theo đường dẫn. Content selector chỉ cấp quyền cho nội dung khớp biểu thức; nó không tạo ra quyền từ chối và không thu hồi quyền rộng được cấp qua role khác. Nexus cộng dồn privilege từ các role mà user nhận được. Do đó, một user có thêm quyền wildcard hoặc role quản trị vẫn có thể ghi ngoài namespace được chọn.

## Chuẩn bị

Thực hiện trên Nexus Repository 3 trong môi trường lab hoặc một repository thử nghiệm. Bạn cần tài khoản quản trị có quyền tạo repository, selector, privilege, role và user. Giao diện có thể hiển thị dưới Nexus One UI hoặc Classic UI tùy phiên bản; tên mục và luồng thao tác có thể khác đôi chút.

Chuẩn bị một Maven hosted repository với cấu hình sau:

| Thuộc tính | Giá trị mẫu |
|---|---|
| Repository name | `maven-releases-lab` |
| Format | Maven2 |
| Type | Hosted |
| Version policy | Release |
| Layout policy | Strict |
| Deployment policy | Disable redeploy |

`Disable redeploy` giúp ngăn publish lại một tọa độ release đã tồn tại. Khi chạy thử nhiều lần, hãy tăng version hoặc dùng tọa độ thử nghiệm mới. Không dùng repository production để thử các lệnh upload và từ chối quyền.

Tạo hai tài khoản riêng, ví dụ `lab-reader` và `lab-publisher`. Không gán tài khoản thử nghiệm vào role quản trị, role có wildcard `*` hoặc role khác có quyền ghi repository. Kiểm tra cả quyền Anonymous: nếu Anonymous đã được cấp quyền đọc hoặc ghi trên repository này thì phép thử bằng tài khoản riêng không thể chứng minh repository đang được bảo vệ đúng.

## Phần 1: Tạo role chỉ đọc

### Tạo role

1. Mở **Settings → Security → Roles**.
2. Chọn **Create Role** và chọn loại **Nexus role**.
3. Đặt Role ID là `lab-maven-readonly`, Role Name là `Lab Maven Read Only`.
4. Trong **Privileges**, chọn **Edit Privileges**.
5. Tìm và thêm hai privilege được Nexus tạo cho repository `maven-releases-lab`:

   - `nx-repository-view-maven2-maven-releases-lab-read`
   - `nx-repository-view-maven2-maven-releases-lab-browse`

6. Xác nhận lựa chọn và lưu role.

Các privilege trên giới hạn theo đúng format `maven2` và repository `maven-releases-lab`. Không chọn `nx-repository-view-*-*`, `nx-all` hoặc privilege có phạm vi toàn bộ repository.

Nếu người dùng cần sử dụng trang Search của Nexus, kiểm tra quyền ứng dụng `nx-search-read` theo phiên bản đang chạy. Từ Nexus Repository 3.76.0, Sonatype tách quyền tìm kiếm khỏi quyền tải nội dung: có thể kết hợp `nx-search-read` với `browse` để tìm và xem nội dung mà không cấp `read` cho client. Các phiên bản trước 3.76.0 có khác biệt về yêu cầu quyền khi tìm kiếm; kiểm tra tài liệu đúng phiên bản trước khi áp dụng mô hình chỉ cho phép xem.

### Gán role cho tài khoản Reader

1. Mở **Settings → Security → Users**.
2. Tạo user `lab-reader` (hoặc mở user thử nghiệm đã chuẩn bị).
3. Gán role `lab-maven-readonly` cho user.
4. Lưu thay đổi và đăng nhập bằng tài khoản này trong một cửa sổ riêng tư hoặc terminal riêng.

Role này cho phép đọc nội dung của toàn bộ repository `maven-releases-lab`. Nếu chỉ muốn user đọc một nhóm artifact cụ thể, cân nhắc đặt artifact trong một hosted repository riêng cho nhóm đó. Sonatype khuyến nghị dùng content selector chủ yếu để cấp quyền ghi theo namespace; để giới hạn quyền đọc, cách rõ ràng hơn là tách nội dung vào repository riêng và cấp quyền repository-level.

## Phần 2: Tạo content selector cho Publisher

Maven ánh xạ groupId thành các thư mục trong đường dẫn repository. Ví dụ:

| Maven groupId | Prefix trong repository |
|---|---|
| `com.acme.payments` | `/com/acme/payments/` |
| `com.acme.hr` | `/com/acme/hr/` |

Ta chỉ cho phép publisher ghi vào prefix Payments.

1. Mở **Settings → Content Selectors**. Trong Classic UI, mục này thường nằm tại **Settings → Repository → Content Selectors**.
2. Chọn **Create selector**.
3. Đặt tên `maven-payments-only` và mô tả `Chỉ cho phép ghi namespace com.acme.payments`.
4. Nhập Search Expression:

   ```text
   format == "maven2" and path =^ "/com/acme/payments/"
   ```

   `path` phải bắt đầu bằng dấu `/`. Toán tử `=^` kiểm tra tiền tố, phù hợp cho namespace cố định và thường hiệu quả hơn biểu thức chính quy khi chỉ cần so khớp prefix.

5. Trong **Preview Repository**, chọn `maven-releases-lab` rồi chọn **Preview**.
6. Kiểm tra các kết quả khớp thuộc `/com/acme/payments/`. Nếu có artifact mẫu, xác nhận đường dẫn thuộc `/com/acme/hr/` không xuất hiện.
7. Lưu selector.

Preview giúp kiểm tra biểu thức trên dữ liệu đang có. Nếu repository còn trống, hãy kiểm tra biểu thức bằng một repository lab đã có artifact mẫu hoặc tiếp tục xác minh bằng các ca upload ở phần kiểm thử. Không mở rộng selector thành `/com/acme/` chỉ để làm cho phép thử thành công.

## Phần 3: Tạo privilege ghi theo selector

1. Mở **Settings → Security → Privileges**.
2. Chọn **Create Privilege** rồi chọn loại **Repository Content Selector**.
3. Đặt tên dễ nhận biết, ví dụ `maven-payments-publish`.
4. Chọn Content Selector `maven-payments-only`.
5. Chọn repository `maven-releases-lab`.
6. Trong Actions, chỉ chọn `add` và `edit`.
7. Lưu privilege.

Hai action này hỗ trợ các kiểu upload phổ biến qua HTTP: `add` cho POST và `edit` cho PUT. Không chọn `delete`. Không thêm quyền repository-admin vì publisher không cần tạo, sửa cấu hình hoặc xóa repository. Nếu công cụ CI cần tải artifact để xác minh sau publish, đánh giá riêng nhu cầu `read`; chỉ cấp quyền đó trong phạm vi thích hợp và theo mô hình repository của tổ chức.

## Phần 4: Tạo role Publisher và gán user

1. Mở **Settings → Security → Roles** và chọn **Create Role**.
2. Chọn **Nexus role**.
3. Đặt Role ID là `lab-maven-payments-publisher`, Role Name là `Lab Maven Payments Publisher`.
4. Trong **Privileges**, thêm privilege `maven-payments-publish` vừa tạo.
5. Lưu role.
6. Mở **Settings → Security → Users**, tạo hoặc chọn user `lab-publisher`.
7. Chỉ gán role `lab-maven-payments-publisher` cùng các role đăng nhập tối thiểu mà hệ thống yêu cầu. Không gán role Reader nếu publisher không cần tải artifact.

Content selector chỉ giới hạn privilege được tạo từ selector đó. Nếu user nhận thêm một privilege repository-level như `nx-repository-view-maven2-maven-releases-lab-edit`, quyền ghi sẽ mở rộng ra toàn repository. Hãy rà soát toàn bộ role trực tiếp, role được lồng (contained roles), nhóm từ LDAP/IdP và quyền Anonymous khi đánh giá hiệu lực.

## Phần 5: Cấu hình Maven client để thử publish

Ví dụ sau dùng project Maven có groupId nằm trong namespace được cấp. URL phải trỏ trực tiếp tới hosted repository `maven-releases-lab`.

Trong `pom.xml`, cấu hình tọa độ thử nghiệm và `distributionManagement`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.payments</groupId>
  <artifactId>payment-api-lab</artifactId>
  <version>1.0.0-lab.1</version>
  <packaging>pom</packaging>

  <distributionManagement>
    <repository>
      <id>nexus-lab</id>
      <url>https://nexus.example.com/repository/maven-releases-lab/</url>
    </repository>
  </distributionManagement>
</project>
```

Trong `settings-lab.xml`, khai báo credential với cùng `id` của repository. Truyền username và password qua biến môi trường hoặc secret store của CI:

```xml
<settings>
  <servers>
    <server>
      <id>nexus-lab</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

Không commit `settings-lab.xml` chứa credential thật vào Git. Trong pipeline, lấy credential từ secret store và cấp cho job ở thời gian chạy.

Chạy lệnh bằng tài khoản `lab-publisher`:

```bash
mvn -s settings-lab.xml deploy
```

**Kết quả mong đợi:** Maven deploy thành công. Artifact được lưu dưới đường dẫn bắt đầu bằng `/com/acme/payments/`. Nếu repository từ chối do version đã tồn tại, tăng version thử nghiệm; không bật redeploy chỉ để lặp lại phép thử.

## Phần 6: Kiểm tra quyền bằng các ca dương và âm

Dùng một artifact đã publish thành công để kiểm tra tải xuống. Các lệnh dưới đây minh họa Bash; đặt `NEXUS_USER` và `NEXUS_PASSWORD` bằng credential của từng tài khoản. Không ghi credential trực tiếp vào command dùng chung hoặc log pipeline.

```bash
REPO_URL="https://nexus.example.com/repository/maven-releases-lab"
ARTIFACT_PATH="com/acme/payments/payment-api-lab/1.0.0-lab.1/payment-api-lab-1.0.0-lab.1.pom"

curl -sS -o downloaded.pom -w 'HTTP %{http_code}\n' \
  -u "${NEXUS_USER}:${NEXUS_PASSWORD}" \
  "${REPO_URL}/${ARTIFACT_PATH}"
```

Chạy lần lượt với từng tài khoản:

| Tài khoản | Thao tác | Kết quả mong đợi |
|---|---|---|
| `lab-reader` | GET artifact đã publish trong repository | Thành công, thường HTTP 200 |
| `lab-reader` | Upload một file thử nghiệm bằng PUT vào repository lab | Bị từ chối, thường HTTP 403 khi xác thực hợp lệ nhưng thiếu quyền |
| `lab-reader` | Xóa artifact thử nghiệm | Bị từ chối |
| `lab-publisher` | Publish project groupId `com.acme.payments` | Thành công |
| `lab-publisher` | Publish project có groupId `com.acme.hr` vào cùng repository | Bị từ chối |
| `lab-publisher` | Xóa artifact đã publish | Bị từ chối |

Để thử quyền upload của Reader, dùng một đường dẫn kiểm thử riêng trong repository lab và một file vô hại:

```bash
curl -i -u "${NEXUS_USER}:${NEXUS_PASSWORD}" \
  --upload-file ./authorization-probe.pom \
  "${REPO_URL}/com/acme/payments/authorization-probe/1.0.0/authorization-probe-1.0.0.pom"
```

Đăng nhập bằng `lab-reader` khi chạy lệnh. Kết quả mong đợi là request bị từ chối. Nếu request thành công, dừng bài lab, kiểm tra lại mọi role/privilege của user và xóa artifact probe bằng tài khoản quản trị sau khi đã ghi nhận bằng chứng.

Để thử phạm vi của Publisher, tạo một project Maven thứ hai với groupId `com.acme.hr`, artifactId `hr-api-lab` và version mới, giữ nguyên URL `distributionManagement`. Chạy `mvn -s settings-lab.xml deploy` bằng `lab-publisher`. Request phải bị từ chối vì đường dẫn không khớp selector. Khi kiểm tra, phân biệt lỗi xác thực với lỗi phân quyền: HTTP 401 thường chỉ ra credential hoặc realm; HTTP 403 thường cho thấy user đã xác thực nhưng không có privilege phù hợp. Một số luồng client có thể hiển thị lỗi Maven tổng quát, vì vậy cần xem response và log Nexus để xác định nguyên nhân.

Nếu Publisher cần xác minh artifact vừa publish bằng GET, hãy cấp thêm một quyền `read` có phạm vi phù hợp sau khi đánh giá nhu cầu. Không cấp `read` hoặc `browse` toàn repository chỉ để làm cho lệnh kiểm tra tiện hơn.

## Ma trận quyền kỳ vọng

| Hành động | Reader | Publisher |
|---|---:|---:|
| Tải artifact từ `maven-releases-lab` | Cho phép | Không cấp trong cấu hình tối thiểu |
| Xem nội dung qua Browse UI | Cho phép | Không cấp trong cấu hình tối thiểu |
| Publish dưới `com.acme.payments` | Từ chối | Cho phép |
| Publish dưới `com.acme.hr` | Từ chối | Từ chối |
| Sửa hoặc ghi đè artifact | Từ chối | Chỉ trong namespace được selector cho phép và còn phụ thuộc deployment policy |
| Xóa artifact | Từ chối | Từ chối |
| Quản lý cấu hình repository | Từ chối | Từ chối |

## Xử lý lỗi thường gặp

| Hiện tượng | Cách kiểm tra |
|---|---|
| Reader tải được bằng curl nhưng không thấy Browse | Kiểm tra privilege `browse` trên đúng repository; `read` không tự cấp quyền Browse UI |
| Reader thấy Browse nhưng Maven tải artifact bị 401/403 | Kiểm tra privilege `read`, credential và realm; `browse` không thay thế `read` cho client |
| Publisher bị từ chối khi deploy trong namespace được phép | Kiểm tra repository format/name trong privilege, selector preview, dấu `/` đầu path, groupId và actions `add,edit` |
| Publisher ghi được namespace khác | Rà soát các role khác, contained roles, LDAP/IdP mapping, quyền wildcard và Anonymous; content selector không thu hồi quyền từ privilege khác |
| Publisher không thể publish lại cùng version | Kiểm tra deployment policy `Disable redeploy`; dùng version thử nghiệm mới |
| UI không hiển thị đúng các mục Settings | Kiểm tra phiên bản, loại UI và quyền quản trị của tài khoản đang thao tác |

## Thu hồi và dọn dẹp

Sau khi hoàn thành:

1. Ghi lại kết quả từng ca, user, role, selector, privilege, repository và thời điểm kiểm tra.
2. Dùng tài khoản quản trị xóa artifact probe và project thử nghiệm nếu không cần giữ lại.
3. Thu hồi role khỏi user thử nghiệm hoặc xóa user lab theo quy trình của môi trường.
4. Xóa role, privilege và content selector chỉ khi chúng không được dùng ở nơi khác.
5. Xác nhận Anonymous và các role dùng chung vẫn có đúng phạm vi quyền ban đầu.

Không xóa role hoặc selector đang được user, nhóm IdP hay quy trình khác sử dụng. Với môi trường dùng LDAP/SAML/OIDC, kiểm tra cả role mapping bên ngoài vì quyền có thể được cấp lại khi user đăng nhập lần sau.

## Tiêu chí nghiệm thu

Bài lab đạt khi có bằng chứng cho tất cả điểm sau:

- `lab-reader` tải được artifact từ `maven-releases-lab` và không thể upload hoặc xóa nội dung.
- `lab-publisher` publish thành công trong namespace `com.acme.payments`.
- Cùng `lab-publisher` bị từ chối khi publish vào namespace `com.acme.hr`.
- Publisher không có quyền delete hoặc quản trị repository.
- Selector preview và các ca kiểm thử xác nhận đường dẫn được phép/không được phép đúng như thiết kế.
- Không có quyền rộng từ role khác, role lồng, nhóm IdP hoặc Anonymous làm thay đổi kết quả.
- Credential thử nghiệm được giữ trong secret store hoặc file cục bộ không commit; artifact và tài khoản lab được dọn dẹp theo kế hoạch.

Lưu bằng chứng gồm ảnh cấu hình selector/privilege/role đã che thông tin nhạy cảm, ma trận kết quả HTTP, log deploy và danh sách role hiệu lực của từng user. Không lưu password, token hoặc secret vào báo cáo.

## Tài liệu tham khảo

- [Sonatype: Roles](https://help.sonatype.com/en/roles.html)
- [Sonatype: Privileges](https://help.sonatype.com/en/privileges.html)
- [Sonatype: Content Selectors](https://help.sonatype.com/en/content-selectors.html)
- [Sonatype: Browsing Repositories](https://help.sonatype.com/en/browsing-repositories.html)
