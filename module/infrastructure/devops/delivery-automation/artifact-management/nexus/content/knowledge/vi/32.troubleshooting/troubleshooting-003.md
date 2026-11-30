# Chẩn đoán thiếu quyền add, edit hoặc quyền theo đường dẫn

Khi một người dùng hoặc pipeline không thể publish artifact lên Sonatype Nexus Repository, nguyên nhân thường nằm ở quyền thao tác trên repository, quyền theo namespace/path, role được gán cho tài khoản hoặc endpoint mà client đang gọi. Một lỗi `403 Forbidden` có thể xuất hiện dù tài khoản đăng nhập thành công; ngược lại, người dùng có thể nhìn thấy artifact trong giao diện nhưng vẫn không tải xuống hoặc upload được vì `browse`, `read`, `add` và `edit` là các quyền khác nhau.

Bài này hướng dẫn phân tích quyền hiệu lực theo chuỗi **user/group → role → privilege → repository hoặc content selector**, phân biệt quyền quản trị repository với quyền thao tác artifact, sau đó kiểm tra từng bước bằng một tình huống Maven, npm hoặc Docker. Mục tiêu là cấp đúng quyền tối thiểu để nhóm build phát hành artifact trong namespace của mình mà không mở rộng quyền ghi cho toàn repository.

## 1. Hiểu mô hình phân quyền của Nexus

Nexus Repository dùng Role-Based Access Control (RBAC). Một user có thể nhận role trực tiếp hoặc thông qua group; role gom một hay nhiều privilege và có thể chứa role khác. Privilege xác định hành động được phép cùng phạm vi tài nguyên.

```mermaid
flowchart TD
    U[User hoặc service account] -->|được gán trực tiếp| R[Role]
    G[Group từ LDAP/IdP hoặc local] -->|được gán| R
    R --> P1[Repository View privilege]
    R --> P2[Repository Content Selector privilege]
    R --> P3[Application / Repository Admin privilege]
    P1 --> REPO[Repository hoặc format]
    P2 --> SEL[Content Selector + repository]
    SEL --> PATH[Path / namespace được chọn]
    P3 --> CFG[Cấu hình và chức năng quản trị]
```

Để một request được chấp nhận, Nexus xác định danh tính request, tìm các role/privilege áp dụng rồi kiểm tra hành động trên tài nguyên được yêu cầu. Cần kiểm tra toàn bộ role của user, kể cả role được kế thừa và role mặc định; chỉ nhìn một role có tên như `developer` hoặc `publisher` chưa đủ để biết quyền thực tế.

Các nguồn danh tính thường gặp:

- **Local user:** tài khoản được quản lý trong Nexus.
- **External realm:** LDAP, SAML hoặc cơ chế xác thực ngoài đã cấu hình. User có thể được ánh xạ từ group bên ngoài sang role Nexus.
- **Anonymous user:** danh tính áp dụng cho request không được xác thực khi anonymous access được bật. Credential sai hoặc hết hạn vẫn cần được chẩn đoán như lỗi xác thực.
- **Service account:** tài khoản dành riêng cho pipeline hoặc automation, nên có role riêng và chỉ nhận quyền cần cho repository đích.

Nếu đăng nhập được bằng trình duyệt nhưng pipeline vẫn lỗi, hãy xác minh hai phía đang dùng cùng hostname, realm, tài khoản và credential. Docker client còn có bước lấy bearer token từ Docker Bearer Token Realm; xác thực thành công ở UI không tự chứng minh luồng token của Docker đã cấu hình đúng.

## 2. Phân biệt các action thường bị nhầm

| Action | Ý nghĩa trong quyền repository | Khi nào cần |
|---|---|---|
| `browse` | Xem danh sách/nội dung trong giao diện hoặc kết quả tìm kiếm; không cấp quyền tải file | Người dùng cần duyệt repository nhưng không cần tải artifact |
| `read` | Đọc hoặc tải nội dung repository; tự nó không cấp quyền browse danh sách | Maven/npm/Docker client cần resolve hoặc pull artifact |
| `add` | Thêm nội dung mới vào repository | Pipeline publish artifact hoặc package mới |
| `edit` | Sửa nội dung hiện có; với `repository-view`, cho phép sửa nội dung qua HTTP PUT | Client cập nhật/ghi đè asset hoặc thao tác push cần PUT |
| `delete` | Xóa nội dung repository | Chỉ cấp cho nhóm có nhiệm vụ xóa artifact |
| `create` / `update` | Tạo hoặc cập nhật đối tượng/cấu hình của Repository Manager, thường thuộc application privilege | Quản trị user, role, repository hoặc tính năng UI tương ứng |

Hai cặp quyền cần phân biệt:

- Có `browse` nhưng thiếu `read`: người dùng thấy tên component hoặc tag trong UI/search nhưng tải artifact bị từ chối.
- Có `read` nhưng thiếu `browse`: client biết URL có thể tải artifact, nhưng giao diện Browse hoặc tìm kiếm không liệt kê nội dung như mong đợi. Với Search UI, còn cần `nx-search-read`.

Tương tự, `add` và `edit` không đồng nghĩa. Một request tạo asset mới có thể cần `add`; request ghi đè/cập nhật asset có thể cần `edit`. Một số client hoặc định dạng gửi nhiều loại HTTP method trong cùng quy trình. Hãy ghi nhận method và path thực tế từ log/client debug để xác định action thiếu. Ví dụ Docker push theo hướng dẫn Sonatype cần `add,edit` trên content selector phù hợp; không suy rộng tổ hợp này cho mọi định dạng mà không kiểm thử.

`create` cũng không phải quyền upload. Action này thường tạo một đối tượng trong cấu hình Nexus và không tự cấp quyền nhìn thấy hoặc sửa nội dung repository vừa được tạo.

## 3. Chọn đúng loại privilege

### Repository View: quyền trên nội dung repository

Repository View privilege cấp quyền tổng quát trên nội dung của một repository hoặc một format. Dạng permission được mô tả như sau:

```text
nexus:repository-view:{format}:{repository}:{actions}
```

Ví dụ, role của nhóm build có thể được cấp `add` và `edit` trên repository Maven hosted `maven-releases`:

```text
nexus:repository-view:maven2:maven-releases:add,edit
```

Các privilege dựng sẵn thường có ID dạng `nx-repository-view-<format>-<repository>-<action>`, ví dụ `nx-repository-view-maven2-maven-releases-add`. Hãy chọn privilege đúng format và đúng tên repository đang tồn tại.

### Repository Admin: quyền quản trị cấu hình repository

Repository Admin privilege kiểm soát việc quản lý cấu hình repository, chẳng hạn xem, sửa hoặc xóa cấu hình. Dạng permission:

```text
nexus:repository-admin:{format}:{repository}:{actions}
```

Ví dụ `nx-repository-admin-maven2-maven-releases-edit` cho phép sửa cấu hình repository theo phạm vi privilege đó. Nó không thay thế quyền `repository-view` để upload artifact. Nếu người dùng có thể mở trang cấu hình nhưng `mvn deploy` vẫn bị từ chối, kiểm tra quyền nội dung thay vì tiếp tục thêm quyền quản trị.

### Repository Content Selector: quyền theo path hoặc namespace

Khi nhiều nhóm dùng chung một hosted repository, cấp `add/edit` toàn repository có thể cho phép một nhóm ghi vào namespace của nhóm khác. Content Selector cho phép xác định tập nội dung theo path/namespace, sau đó gắn selector vào một privilege và privilege vào role.

Dạng permission:

```text
nexus:repository-content-selector:{selector}:{format}:{repository}:{actions}
```

Ví dụ: nhóm Payments được ghi vào namespace Maven `/com/acme/payments/` của repository `maven-releases`. Tạo selector với biểu thức:

```text
format == "maven2" and path =^ "/com/acme/payments/"
```

Sau đó tạo Repository Content Selector privilege gắn selector này với format `maven2`, repository `maven-releases` và actions `add,edit`. Gắn privilege vào role `payments-publisher`, rồi gán role cho user hoặc group Payments.

Đường dẫn trong selector là đường dẫn nội dung repository và phải bắt đầu bằng dấu `/`. Với Maven, groupId thường được biểu diễn thành các thư mục trong path; ví dụ `com.acme.payments` tương ứng phần đầu `/com/acme/payments/`. Đừng đoán path từ tên project: hãy mở Browse hoặc dùng Preview của selector để so sánh với asset thực tế.

## 4. Các nguyên tắc quan trọng khi dùng Content Selector

1. **Tạo selector trước privilege.** Vào Settings → Content Selectors, tạo selector với tên và biểu thức CSEL. Chọn repository để Preview, kiểm tra các kết quả khớp, rồi Save.
2. **Tạo privilege đúng loại.** Vào Settings → Security → Privileges, chọn Create Privilege → Repository Content Selector. Chọn selector, repository/format và actions cần thiết.
3. **Gắn privilege vào role.** Mở Settings → Roles, thêm privilege vào role phù hợp và Save. Sau đó kiểm tra role được gán cho đúng user/group.
4. **Kiểm tra cả quyền đã có.** Content Selector chỉ bổ sung quyền cho phần path khớp; nó không thu hồi quyền đã được cấp bởi privilege khác hoặc selector khác.
5. **Giữ biểu thức đơn giản.** Với triển khai HA/PostgreSQL, ưu tiên `==`, `=^`, `and`, `or` và ngoặc. Tránh regex `=~` khi có thể vì chi phí truy vấn có thể cao; nếu bắt buộc dùng, kiểm tra hiệu năng với dữ liệu thực.

Ví dụ selector cho một nhóm Maven khác:

```text
format == "maven2" and path =^ "/com/acme/platform/"
```

Selector trên chỉ mô tả phần nội dung phù hợp; quyền cuối cùng còn phụ thuộc repository và action được chọn trong privilege. Nếu privilege gắn với nhầm repository, hoặc path thực tế khác dấu hoa/thường, dấu gạch chéo hay namespace, request vẫn có thể bị từ chối.

Sonatype khuyến nghị Content Selector chủ yếu để cấp quyền ghi theo namespace. Nếu cần giới hạn quyền đọc dữ liệu riêng tư, cách phù hợp thường là đưa dữ liệu vào hosted repository riêng và giới hạn quyền trên repository đó. Content Selector không phải cơ chế deny: một privilege rộng ở role khác vẫn có thể cấp quyền đọc/ghi ngoài path mong muốn.

### Lưu ý với group repository

Group repository cung cấp một endpoint tổng hợp các member. Quyền trên group có thể cho phép user truy cập nội dung của member thông qua endpoint group, kể cả khi user không có quyền gọi trực tiếp endpoint của member. Ngược lại, quyền trên group không tự cấp quyền truy cập trực tiếp vào từng member repository. Khi kiểm tra quyền, hãy ghi rõ client đang gọi URL của group hay URL của hosted/proxy member.

Content Selector gắn với group cũng cần được kiểm tra cẩn thận: quyền trên group có thể làm lộ nội dung từ các member theo cách không giống với quyền gắn trực tiếp trên từng member. Không coi selector trên group là ranh giới bảo mật duy nhất cho repository riêng tư.

## 5. Quy trình chẩn đoán theo từng bước

### Bước 1: Ghi lại request bị lỗi

Thu thập các thông tin sau từ client hoặc pipeline:

- Thời điểm lỗi và hostname/port Nexus.
- Username hoặc service account (không ghi mật khẩu/token vào ticket).
- HTTP method, URL đầy đủ, repository đích và path của artifact.
- HTTP status, response body đã loại bỏ thông tin nhạy cảm và request/correlation ID nếu có.
- Loại client và phiên bản: Maven, npm, Docker/Podman, curl hoặc REST API.

Không bắt đầu bằng việc thêm `nx-all`. Cần biết request nào thất bại trước khi thay đổi role.

### Bước 2: Phân biệt xác thực và phân quyền

- `401 Unauthorized` thường cho biết request chưa được xác thực hợp lệ hoặc credential không được gửi/không được chấp nhận.
- `403 Forbidden` thường cho biết user đã được nhận diện nhưng không có privilege cho hành động/tài nguyên đó.
- `404 Not Found` có thể là URL, repository, context path hoặc asset không tồn tại; một số client/proxy cũng có thể che chi tiết lỗi. Không kết luận đây chắc chắn là lỗi quyền.

Mã HTTP cụ thể có thể khác theo phiên bản, endpoint, reverse proxy và client. Với REST API ở các bản Nexus mới, Sonatype mô tả việc phân biệt 401 cho request không có credential và 403 cho user đã xác thực nhưng thiếu quyền. Hãy đối chiếu cả response body và log phía server.

Nếu nghi ngờ sai credential, thử đăng nhập bằng cùng tài khoản qua một luồng được phép, kiểm tra token hết hạn, username, realm và cấu hình secret của CI. Không dùng mật khẩu admin để “thử nhanh” trong pipeline.

### Bước 3: Xác định đúng repository và đúng thao tác

Kiểm tra URL mà client sử dụng:

- Download dependency thường trỏ tới group hoặc proxy repository.
- Publish Maven/npm/Docker cần trỏ tới hosted repository được cấu hình cho phép ghi.
- Group repository không phải endpoint publish chung cho mọi định dạng. Nếu pipeline publish vào group/proxy, hãy kiểm tra cấu hình endpoint trước khi thay quyền.
- Xác nhận repository đang Online, đúng format, đúng tên và đúng port/context path.

Sau đó đối chiếu method với action: download cần `read`; duyệt danh sách cần `browse`; upload nội dung mới cần `add`; cập nhật nội dung đã tồn tại có thể cần `edit`. Với Docker push, kiểm tra cả `add` và `edit` theo hướng dẫn format.

### Bước 4: Tính quyền hiệu lực của user

Trong giao diện Security:

1. Mở Users và xác nhận user đúng là tài khoản trong request. Nếu dùng LDAP/SSO, kiểm tra realm và group mapping.
2. Mở Roles và xem role gán trực tiếp, role qua group, role lồng nhau và Default Role.
3. Mở từng role để xem privilege; tìm privilege repository view, content selector và application/admin.
4. Kiểm tra Anonymous Access nếu request không gửi credential hoặc client đang vô tình dùng anonymous.
5. Tìm privilege rộng như `nx-all`, wildcard repository view hoặc role quản trị. Quyền từ các role được cộng dồn; role hẹp không thể phủ định quyền rộng từ role khác.

Default Role được áp dụng cho user đã xác thực; Anonymous Role áp dụng cho request chưa xác thực khi anonymous access được bật. Vì thế, một privilege vô tình đặt trong Default Role có thể ảnh hưởng tới mọi user đăng nhập, còn quyền trong Anonymous Role có thể mở nội dung cho người không đăng nhập.

### Bước 5: Kiểm tra Content Selector và path

Nếu quyền được cấp theo đường dẫn, kiểm tra tuần tự:

1. Selector có tồn tại và đúng tên không?
2. Biểu thức có đúng CSEL syntax, format và dấu `/` đầu path không?
3. Preview selector trên đúng repository có hiển thị asset bị lỗi không? Preview giới hạn số kết quả để giảm tải, vì vậy hãy lọc theo tên/path cụ thể khi cần.
4. Privilege có dùng đúng selector, format, repository và actions không?
5. Privilege có được gắn vào role đang hiệu lực cho user không?
6. Có privilege rộng nào ở role khác đang làm quyền bị rộng hơn hoặc có selector khác đang được cộng thêm không?

Nếu Preview không trả về asset cần ghi, hãy sửa biểu thức dựa trên path thật. Nếu Preview có asset nhưng upload vẫn bị từ chối, tập trung kiểm tra actions `add`/`edit`, repository đích và role assignment.

### Bước 6: Thử lại bằng tài khoản và endpoint thật

Sau khi cập nhật role, privilege hoặc selector:

- Đăng xuất/đăng nhập lại UI hoặc làm mới credential/token của client để loại trừ session cũ.
- Chạy lại đúng lệnh hoặc pipeline gây lỗi với cùng endpoint và path.
- Thử một upload mới vào namespace được phép.
- Thử cập nhật một asset thử nghiệm nếu yêu cầu có quyền `edit`.
- Thử upload vào namespace ngoài phạm vi bằng tài khoản kiểm thử; thao tác này phải bị từ chối.
- Kiểm tra download/browse theo đúng yêu cầu của nhóm, bảo đảm không vô tình cấp `read` hoặc `browse` rộng hơn.

Với Nexus Repository từ 3.89.0, permissions cache được bật mặc định và tự xóa khi có thay đổi liên quan đến bảo mật như role hoặc authorization. Nếu hành vi chưa cập nhật, kiểm tra phiên bản và xác nhận thay đổi đã Save/đồng bộ từ IdP trước khi cân nhắc các biện pháp vận hành khác; không chỉnh cấu hình cache như phản xạ đầu tiên.

## 6. Ví dụ theo định dạng artifact

### Maven: upload bị từ chối ở một groupId

Giả sử pipeline phát hành `com.acme.payments:ledger-service:1.4.0` vào hosted repository `maven-releases`.

1. Kiểm tra `distributionManagement` hoặc cấu hình deploy của Maven đang trỏ tới URL hosted `maven-releases`, không phải group `maven-public`.
2. Xác nhận user/service account có role `payments-publisher`.
3. Xác nhận role có Repository Content Selector privilege gắn selector `/com/acme/payments/` với `add,edit` trên `maven2` và `maven-releases`.
4. Dùng Browse hoặc selector Preview để xác nhận path asset thực tế nằm dưới `/com/acme/payments/`.
5. Thử deploy một phiên bản kiểm thử mới. Nếu chỉ ghi đè phiên bản đã có bị từ chối, xem lại `edit` và chính sách redeploy của hosted repository; quyền đúng không vượt qua chính sách repository cấm redeploy.

### npm: package scoped không khớp path

Với package như `@acme/ui-kit`, URL/path có thể được biểu diễn khác nhau giữa client, registry và asset lưu trong Nexus. Không lấy chuỗi package name rồi tự suy ra biểu thức CSEL. Hãy bật log client ở mức phù hợp, xem request thực tế và dùng selector Preview để đối chiếu asset. Xác nhận `.npmrc` đang publish tới hosted registry dự kiến; package download có thể đi qua group registry và cần quyền `read` trên endpoint đó.

### Docker: push bị từ chối dù `docker login` thành công

Docker Registry dùng API path đặc thù. Với content selector theo team, tài liệu Sonatype minh họa prefix `/v2/team/`, ví dụ:

```text
path =^ "/v2/team/"
```

Để push theo path này, privilege có thể cần actions `add,edit`; pull cần `read`, và Browse UI/Search có thể cần thêm `browse` cùng `nx-search-read`. Kiểm tra Docker Bearer Token Realm đã nằm trong Active Realms. Lệnh `docker login` phải dùng hostname và port registry (hoặc subdomain connector); không thêm context path dạng `/repository-name` vào registry URL. Docker client cũng lưu credential trong `~/.docker/config.json`, nên hãy xác minh nó đang dùng đúng registry/account.

Lưu ý rằng Docker selectors có quy tắc path riêng; selector phù hợp cho `docker pull` không nhất thiết phù hợp cho `docker push`. Hãy kiểm tra hướng dẫn Docker của Sonatype và thử trên repository staging.

## 7. Ma trận triệu chứng và hướng kiểm tra

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra đầu tiên |
|---|---|---|
| UI thấy component nhưng tải file bị từ chối | Có `browse`, thiếu `read` | Repository View hoặc Content Selector privilege có `read` trên đúng repository không? |
| Client tải được URL nhưng UI Browse trống | Có `read`, thiếu `browse`; thiếu `nx-search-read` khi dùng Search UI | Thêm đúng quyền browse/search nếu nghiệp vụ cần xem danh sách |
| Upload artifact mới bị 403 | Thiếu `add`, role chưa gán hoặc sai repository đích | Xác minh method/path, hosted repository và action `add` |
| Chỉ ghi đè artifact cũ bị từ chối | Thiếu `edit` hoặc hosted repository cấm redeploy | Kiểm tra `edit` và Deployment Policy của repository |
| Ghi được namespace A nhưng không ghi được namespace B | Selector chỉ cho phép A hoặc path B không khớp | Dùng Preview và so sánh path thực tế |
| Selector Preview có kết quả nhưng user vẫn bị từ chối | Privilege chưa gắn vào role/user; sai repo/action; request đi endpoint khác | Kiểm tra chuỗi selector → privilege → role → user và URL client |
| User được cấp quyền hẹp nhưng vẫn ghi được mọi nơi | Một role khác cấp `add/edit` rộng hoặc wildcard | Rà tất cả role, role lồng nhau, Default Role và group mapping |
| Có `repository-admin-edit` nhưng publish artifact thất bại | Nhầm quyền sửa cấu hình repository với quyền sửa nội dung | Cấp Repository View hoặc Content Selector privilege phù hợp |
| Docker login thành công nhưng push bị 403 | Thiếu `add/edit`, selector không khớp `/v2/...`, sai repository hoặc bearer realm | Kiểm tra realm, registry endpoint và path selector |
| Maven/npm resolve được nhưng deploy thất bại | Read endpoint và deploy endpoint khác nhau; deploy trỏ nhầm group/proxy | Xác minh URL hosted và role ghi trên hosted repository |

## 8. Mẫu role tối thiểu cho nhóm phát hành

Ví dụ tổ chức có một hosted Maven repository dùng chung cho nhiều nhóm. Mỗi nhóm chỉ được ghi vào namespace của mình:

| Thành phần | Payments | Platform |
|---|---|---|
| User/group | `grp-payments-build` | `grp-platform-build` |
| Role | `payments-publisher` | `platform-publisher` |
| Content Selector | `/com/acme/payments/` | `/com/acme/platform/` |
| Repository | `maven-releases` | `maven-releases` |
| Actions | `add,edit` | `add,edit` |
| Quyền đọc | Cấp riêng theo nhu cầu resolve artifact | Cấp riêng theo nhu cầu resolve artifact |
| Quyền xóa/quản trị | Không cấp nếu nhóm không có nhiệm vụ này | Không cấp nếu nhóm không có nhiệm vụ này |

Mô hình này giúp nhóm phát hành trong namespace được giao. Trước khi áp dụng, rà soát các role mặc định và role rộng khác để chắc chắn chúng không vô tình cấp quyền ghi toàn repository. Nếu tổ chức cần tách cả quyền đọc, hãy cân nhắc hosted repository riêng cho từng mức độ bảo mật.

## 9. Những cách xử lý dễ tạo thêm rủi ro

- **Gán `nx-all` hoặc role admin để thử:** có thể làm lỗi biến mất nhưng che khuất nguyên nhân và cấp quyền vượt nhu cầu. Dùng một role thử nghiệm giới hạn trên staging để xác định action thiếu.
- **Coi `edit` là quyền thay thế `add`:** tạo mới và cập nhật nội dung là các hành động khác nhau; hãy kiểm tra cả method và action.
- **Dùng Content Selector để deny một quyền đã cấp rộng:** selector không thu hồi privilege khác. Phải loại bỏ quyền rộng khỏi các role có liên quan.
- **Cấp quyền ghi trên group endpoint:** có thể mở quyền qua nội dung của các member. Publish vào hosted repository chuyên dụng và chỉ cấp quyền trên endpoint đó.
- **Dùng regex phức tạp cho mọi namespace:** có thể gây chi phí xử lý cao, đặc biệt trên PostgreSQL/HA. Ưu tiên prefix selector `=^` khi phù hợp.
- **Chia sẻ tài khoản admin trong CI/CD:** làm khó truy vết và tăng tác động khi credential lộ. Tạo service account riêng, quản lý secret tập trung và luân chuyển token theo chính sách.
- **Đưa token hoặc mật khẩu vào log:** che credential trước khi đính kèm log vào ticket hoặc chia sẻ với nhóm khác.

## 10. Checklist xác minh sau khi sửa quyền

- [ ] Xác định đúng user/service account và nguồn xác thực.
- [ ] Xác định đúng repository, format, URL, HTTP method và asset path.
- [ ] Phân biệt quyền browse/read/add/edit/delete với quyền create/update cấu hình.
- [ ] Kiểm tra toàn bộ role trực tiếp, role lồng nhau, group và Default/Anonymous Role.
- [ ] Xác nhận privilege là Repository View, Repository Admin hay Repository Content Selector đúng mục đích.
- [ ] Preview selector trên repository thật và xác nhận chỉ khớp namespace được phép.
- [ ] Kiểm tra quyền đã được gắn vào role và role đã được gán cho user/group.
- [ ] Kiểm thử upload mới, cập nhật asset thử nghiệm, download và thao tác ngoài path được phép.
- [ ] Xác nhận không cấp thêm `delete`, wildcard hoặc quyền admin nếu không cần.
- [ ] Lưu lại người phê duyệt, thay đổi role/privilege, kết quả thử và thời điểm xác minh.

## Tài liệu tham khảo

- [Sonatype: Access Control](https://help.sonatype.com/en/access-control.html) — mô hình RBAC, role mặc định, anonymous role và nguyên tắc least privilege.
- [Sonatype: Privileges](https://help.sonatype.com/en/privileges.html) — action `browse/read/add/edit`, Repository View, Repository Admin và Repository Content Selector.
- [Sonatype: Content Selectors](https://help.sonatype.com/en/content-selectors.html) — CSEL, preview, path selector, giới hạn và best practices.
- [Sonatype: Roles](https://help.sonatype.com/en/roles.html) — tạo role, gắn privilege và role lồng nhau.
- [Sonatype: Repository Management](https://help.sonatype.com/en/repository-management.html) — phân biệt repository-admin và cấu hình repository.
- [Sonatype: Content Selectors and Docker](https://help.sonatype.com/en/content-selectors-and-docker.html) — path selector cho Docker pull/push và actions tương ứng.
- [Sonatype: Docker Authentication](https://help.sonatype.com/en/docker-authentication.html) — Docker Bearer Token Realm và đăng nhập Docker client.
- [Sonatype: Realms](https://help.sonatype.com/en/realms.html) — nguồn xác thực và thứ tự realm.
- [Sonatype: Nexus Repository 3.91.0 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-91-0-release-notes.html) — thay đổi phản hồi 401/403 cho các REST API endpoint.
