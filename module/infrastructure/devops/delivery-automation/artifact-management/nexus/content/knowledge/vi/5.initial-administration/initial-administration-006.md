# Tạo tài khoản dùng thử chỉ có quyền cần thiết trong Sonatype Nexus Repository

## 1. Mục tiêu: một tài khoản thử nghiệm, một mục đích rõ ràng

Sonatype Nexus Repository quản lý và phân phối artifact trong chuỗi CI/CD. Người dùng có thể đọc dependency từ **proxy/group repository**, tải bản phát hành từ **hosted repository** hoặc đẩy package, image lên registry của tổ chức. Những thao tác này không cần cùng mức quyền.

Khi mới cài đặt Nexus, một lỗi phổ biến là sử dụng tài khoản quản trị `admin` cho mọi hoạt động, hoặc gán vai trò có quyền trên tất cả repository cho một người chỉ muốn thử tải thư viện. Cách làm đó khiến thao tác thử nghiệm có thể ảnh hưởng nhầm đến phiên bản release, xóa artifact hoặc thay đổi cấu hình.

Bài trong phần **Quản trị ban đầu** này hướng dẫn tạo **một tài khoản local dùng thử, chỉ được phép đọc artifact ở một Maven hosted repository đã chọn**. Đây là ví dụ đại diện cho nguyên tắc **quyền tối thiểu (least privilege)** trong Nexus; sau khi hiểu cách tạo và kiểm chứng role, bạn có thể áp dụng cho npm, Docker registry hoặc tài khoản CI/CD theo nhu cầu thực.

### Kết quả cần đạt

- Giải thích được quan hệ giữa **user → role → privilege → repository/action**.
- Xác định rõ repository cần đọc, thao tác được phép và các thao tác phải bị chặn.
- Tạo role chỉ chứa privilege cần thiết và gán cho một user riêng biệt.
- Kiểm tra đăng nhập, tải artifact và truy cập ngoài phạm vi mà không làm thay đổi dữ liệu thật.
- Biết cách xử lý mật khẩu, quyền cộng dồn, anonymous access và thu hồi tài khoản khi kết thúc thử nghiệm.

> **Giả định:** ví dụ dùng Nexus Repository 3 có giao diện quản trị **Administration → Security → Roles/Users**, repository Maven 2 tên `maven-releases` và endpoint HTTPS `https://nexus.example.org`. Tên repository, tên mục trên giao diện, API và các privilege cụ thể có thể khác theo phiên bản/cấu hình. Hãy đối chiếu thực tế trước khi thao tác; mọi giá trị `example.org` trong bài là giả định.

## 2. Mô hình phân quyền của Nexus

Trong Nexus, quyền thường được cấp thông qua **role** chứa một hoặc nhiều **privilege**. User có thể nhận một hoặc nhiều role; role cũng có thể bao gồm role khác. Quyền hiệu lực là tập quyền phát sinh từ tất cả role được gán, kể cả các role lồng nhau.

```mermaid
flowchart TD
    U["User: nexus-demo-reader"] --> R["Role: role-demo-maven-readonly"]
    R --> P1["Privilege: maven-releases / read"]
    R --> P2["Privilege: maven-releases / browse (tùy mục đích)"]
    P1 --> A["Download artifact đã được phép"]
    P2 --> B["Duyệt nội dung repository trên UI"]
    W["Không cấp add / edit / delete / admin"] -.-> R
```

Các thành phần cần phân biệt:

| Thành phần | Ý nghĩa | Ví dụ trong bài |
| --- | --- | --- |
| **User** | Danh tính đăng nhập và thực hiện thao tác | `nexus-demo-reader` |
| **Role** | Tập hợp privilege hoặc role khác có thể gán cho user | `role-demo-maven-readonly` |
| **Privilege** | Quyền thực hiện một loại hành động trên đối tượng/phạm vi xác định | `nx-repository-view-maven2-maven-releases-read` |
| **Repository** | Kho logic phục vụ artifact, có format và type riêng | `maven-releases` (Maven 2 hosted) |
| **Action** | Thao tác cụ thể như browse, read, add, edit, delete | Tài khoản thử nghiệm chỉ cần read; có thể cần browse khi thử trên UI |

Các hành động thường gặp:

| Hành động | Tác dụng điển hình | Có cần cho tài khoản chỉ tải artifact? |
| --- | --- | --- |
| **browse** | Duyệt danh sách nội dung theo các công cụ/đường giao diện tương ứng | Chỉ khi yêu cầu xem danh sách trên UI |
| **read** | Đọc/tải nội dung repository | **Có** |
| **add** | Thêm nội dung mới | **Không** |
| **edit** | Thay đổi nội dung đã có theo format và chính sách | **Không** |
| **delete** | Xóa nội dung | **Không** |
| **admin** hoặc privilege quản trị khác | Thay cấu hình, chính sách, người dùng, quyền, task | **Không** |

Tên privilege repository-view của Nexus 3 thường có cấu trúc:

```text
nx-repository-view-<format>-<repository-name>-<action>
```

Với Maven 2 và repository `maven-releases`:

```text
nx-repository-view-maven2-maven-releases-read
nx-repository-view-maven2-maven-releases-browse
```

Lưu ý: đó là **tên privilege mẫu theo convention phổ biến**, không phải lời bảo đảm chúng xuất hiện nguyên văn trên mọi phiên bản hoặc hệ thống. Hãy chọn privilege thực sự hiện trong danh sách và kiểm tra format/type của repository mục tiêu.

**Không cấp** các quyền rộng như `nx-all`, các quyền quản trị bảo mật, quyền repository-admin, wildcard trên mọi repository hoặc role quản trị có sẵn để “thử cho tiện”. Trong mô hình role theo quyền cộng dồn, một role đọc hạn chế **không thu hồi được** quyền ghi mà user đã nhận từ role khác.

## 3. Chốt phạm vi truy cập trước khi tạo user

Trước khi nhấn nút tạo tài khoản, hãy lập một bảng quyền nhỏ. Mục tiêu của tài khoản phải trả lời được: ai dùng, dùng để làm gì, đọc từ đâu, tới khi nào và ai chịu trách nhiệm thu hồi.

| Thuộc tính | Cấu hình đề xuất cho buổi thử nghiệm |
| --- | --- |
| User ID | `nexus-demo-reader` |
| Loại tài khoản | Local user chỉ phục vụ thực hành, không dùng chung với `admin` |
| Mục đích | Kiểm tra tải một artifact Maven đã tồn tại |
| Repository | `maven-releases`, Maven 2 hosted |
| Quyền bắt buộc | `read` trong repository đó |
| Quyền tùy chọn | `browse` cùng repository nếu cần duyệt UI |
| Quyền bị loại | `add`, `edit`, `delete`, quyền quản trị, quyền repo khác |
| Thời hạn | Thời gian thực hành có người chịu trách nhiệm; disable/xóa sau khi hoàn tất |
| Cách xác thực | Mật khẩu riêng, được quản lý an toàn; chỉ truy cập HTTPS |

Nên xác định trước **một artifact đã tồn tại** để làm mẫu, ví dụ (chỉ là đường dẫn minh họa):

```text
https://nexus.example.org/repository/maven-releases/
  com/example/demo/1.0.0/demo-1.0.0.pom
```

Khi sử dụng, viết URL **một dòng** và thay bằng asset thật trong Nexus. Nếu repository chưa có artifact tương ứng, một HTTP 404 không chứng minh user thiếu quyền; nó có thể đơn giản là file chưa tồn tại. Không cần tạo repository hoặc upload artifact mới chỉ để chứng minh quyền đọc nếu tổ chức đã có một asset phi nhạy cảm phù hợp.

### 3.1. Tại sao chọn một hosted repository?

Hosted là nơi tổ chức lưu artifact đã publish. Chọn một hosted repository giúp quan sát trực tiếp quan hệ giữa quyền đọc và asset cần tải.

Trong môi trường sử dụng Maven phổ biến, developer có thể đọc qua **group** (ví dụ `maven-public`) tổng hợp hosted và proxy. Trường hợp đó yêu cầu xem lại privilege của **endpoint group** và hành vi quyền hiệu lực theo phiên bản/cấu hình Nexus. Đừng tự động suy rằng role đọc `maven-releases` sẽ có hiệu lực tương đương khi truy cập `maven-public` hoặc ngược lại; hãy kiểm tra đúng URL client thực sự gọi.

### 3.2. Những điều cần kiểm tra sẵn

Người quản trị chuẩn bị:

1. Xác nhận `maven-releases` tồn tại, đang online và là repository đúng format.
2. Xác nhận có artifact thử nghiệm không nhạy cảm; ghi lại đường dẫn tải chính xác.
3. Xác nhận Nexus đang phục vụ qua HTTPS và chính sách firewall/reverse proxy phù hợp.
4. Kiểm tra có bật **anonymous access** hay không, vì truy cập không đăng nhập có thể làm sai lệch phép thử quyền.
5. Xác định người quản trị có quyền tạo role và user; không trao tài khoản `admin` cho người chỉ cần thử tải package.
6. Nếu dùng local user, bảo đảm cơ chế xác thực **Nexus local** hoạt động trong phần realm/authentication tương ứng; cách gọi mục cấu hình phụ thuộc bản Nexus.

## 4. Bước 1: tạo role đọc tối thiểu

Đăng nhập bằng **tài khoản quản trị được ủy quyền** rồi đi tới khu vực Administration (biểu tượng bánh răng, tùy bản giao diện).

Quy trình minh họa:

1. Mở **Security → Roles**.
2. Chọn **Create role** hoặc thao tác tương đương; đối với Nexus role cục bộ, chọn loại role phù hợp với cấu hình của hệ thống.
3. Đặt **Role ID** là `role-demo-maven-readonly` và mô tả ngắn: “Chỉ đọc Maven releases cho bài thực hành; thu hồi sau buổi học”.
4. Trong **Privileges**, thêm `nx-repository-view-maven2-maven-releases-read`.
5. Nếu người dùng cần mở trình duyệt nội dung repository, thêm `nx-repository-view-maven2-maven-releases-browse`. Nếu kiểm tra bằng URL trực tiếp thì chỉ `read` thường là phạm vi hẹp hơn.
6. Kiểm tra mục **Roles** được kế thừa: role demo không nên chứa role quản trị, wildcard hay các role rộng không liên quan.
7. Lưu role và xem lại danh sách privilege đã gán.

Ví dụ bảng cuối cùng khi bạn **chỉ dùng curl tải artifact**, không duyệt UI:

| Role | Privilege | Mục đích |
| --- | --- | --- |
| `role-demo-maven-readonly` | `nx-repository-view-maven2-maven-releases-read` | Cho phép download từ Maven hosted đã chọn |

Nếu muốn người học tìm file bằng giao diện Nexus, thêm dòng `...-browse` theo nhu cầu. Việc cấp `browse` không tự cấp `read`; hai thao tác có vai trò khác nhau.

Không chọn những privilege sau cho bài thực hành này: quyền tạo/xóa repository, cấu hình blob store, tạo task, xem/sửa thông tin bảo mật, tạo user/role, sửa component hoặc xóa asset. Các quyền đó chỉ thuộc vai trò quản trị hoặc dịch vụ có nhiệm vụ riêng.

### 4.1. Giới hạn theo nội dung với content selector

Một số hệ thống cần cấp đọc **chỉ một namespace** trong repository dùng chung, ví dụ path Maven bắt đầu bằng `com/example/training/`. Khi phiên bản/tính năng Nexus phù hợp, quản trị viên có thể dùng **content selector** để tạo privilege theo bộ lọc nội dung.

Ví dụ biểu thức minh họa:

```text
path =^ "/com/example/training/"
```

Trong Nexus, cú pháp và ngữ nghĩa selector phải đối chiếu tài liệu và trình kiểm tra selector của chính phiên bản đang chạy; đường dẫn thực tế, định dạng, repository type và API có thể ảnh hưởng phép thử. Đừng giả định rằng thêm selector là đủ nếu user vẫn có một role đọc **toàn bộ repository**. Quyền cộng dồn từ role khác vẫn có thể mở rộng quyền truy cập. Với bài đầu tiên, một repository riêng là lựa chọn dễ hiểu và dễ kiểm chứng hơn.

## 5. Bước 2: tạo local user riêng cho buổi thực hành

Từ giao diện quản trị, đi tới **Security → Users** và tạo **local user** nếu hệ thống cho phép.

Các trường thường gặp:

| Trường | Ví dụ | Lưu ý |
| --- | --- | --- |
| User ID | `nexus-demo-reader` | Tên định danh dễ nhận biết, tránh trùng user thật |
| First/Last name | Demo / Reader | Phục vụ nhận diện tài khoản thử |
| E-mail | Địa chỉ thử nghiệm hợp lệ do tổ chức quản lý | Không dùng địa chỉ ngẫu nhiên của người ngoài |
| Password | Giá trị mạnh, riêng cho tài khoản này | Nhập bằng giao diện được bảo vệ, lưu trong secret manager nếu cần |
| Status | Active trong thời gian thực hành | Disable ngay khi không còn mục đích |
| Roles | `role-demo-maven-readonly` | Không gán thêm role quản trị hoặc role rộng |

Sau khi tạo, kiểm tra lại thông tin user và các role gắn trực tiếp. Nếu hệ thống tự bổ sung role mặc định hoặc mapping từ nguồn nhận dạng, cần xem **quyền hiệu lực sau kế thừa**, không chỉ đọc một dòng trong trường Roles.

Các nguyên tắc giữ credential an toàn:

- Tài khoản thử nghiệm phải có mật khẩu riêng, không tái sử dụng mật khẩu quản trị.
- Không đưa mật khẩu vào lệnh shell kèm tham số, file `pom.xml`, `settings.xml` được commit, ticket hoặc log CI.
- Không chia sẻ nguyên credentials trong ảnh chụp màn hình hay tài liệu thực hành.
- Nếu bài học chuyển sang tích hợp máy-máy, sử dụng secret manager/token do bản Nexus hỗ trợ, với quyền và vòng đời phù hợp; không lấy thông tin của tài khoản người học làm credential sản xuất.
- Khóa/disable user ngay khi phát hiện thông tin đăng nhập lộ hoặc quyền quá rộng.

**Lưu ý về identity provider:** nếu tổ chức sử dụng LDAP, SAML, OIDC hoặc cơ chế quản lý danh tính khác theo sản phẩm/cấu hình đang triển khai, user nhận role qua mapping có thể khác local user. Bài này chủ đích giới hạn vào trường hợp local để dễ quan sát quan hệ user–role–privilege.

## 6. Bước 3: xác minh quyền đọc bằng thao tác an toàn

Kiểm tra nên gồm **ca dương tính** (đọc đúng artifact được phép) và **ca âm tính** (không đọc được artifact ngoài phạm vi), cộng với **kiểm tra cấu hình** (không có quyền ghi/quản trị). Chỉ nhìn thấy role trên giao diện chưa đủ để kết luận quyền thực tế.

### 6.1. Thử tải asset đã tồn tại

Trên máy kiểm tra có `curl` và kết nối HTTPS tới Nexus, dùng **đúng URL của artifact có thật**:

```bash
curl --user nexus-demo-reader \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  'https://nexus.example.org/repository/maven-releases/com/example/demo/1.0.0/demo-1.0.0.pom'
```

`curl --user nexus-demo-reader` thông thường sẽ yêu cầu nhập mật khẩu tương tác vì đối số chỉ chứa user, nhờ đó không phải ghi mật khẩu ngay trong dòng lệnh hoặc lịch sử shell. Dùng `curl.exe` thay vì alias `curl` nếu chạy trong Windows PowerShell có alias không tương thích. Hãy thay URL minh họa bằng đường dẫn có thật.

Nếu HTTP **200** và artifact thực sự được trả về, ca đọc thành công. Trong ví dụ, `--output /dev/null` không lưu nội dung. Để kiểm chứng byte thật ở bài kiểm thử nâng cao, tải vào file tạm trong môi trường cô lập và so sánh checksum với metadata tin cậy, rồi xóa file thử đúng quy trình.

Nếu Nexus dùng cơ chế authentication khác Basic Auth, hãy sử dụng phương thức client được hỗ trợ. Không dùng `curl -k` để bỏ qua kiểm tra chứng chỉ TLS trong bài thực hành tiêu chuẩn.

### 6.2. Thử vào một repository ngoài phạm vi

Chọn **một URL asset có thật** trong repository mà user demo **không được cấp quyền**, ví dụ `maven-snapshots`. Thay bằng asset phù hợp trên môi trường thực tế:

```bash
curl --user nexus-demo-reader \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  'https://nexus.example.org/repository/maven-snapshots/com/example/demo/1.1.0-SNAPSHOT/demo-1.1.0-SNAPSHOT.pom'
```

Đường dẫn phiên bản snapshot ở ví dụ chỉ minh họa; URL snapshot thực tế có thể mang tên tệp timestamped. Nếu endpoint thử là public hoặc asset không tồn tại, kết quả không đủ chứng minh tính giới hạn quyền. Vì vậy cần phối hợp phép thử với việc **kiểm tra role** và chính sách anonymous.

Kết quả mong muốn là user không truy cập được nội dung ngoài phạm vi. Tùy cấu hình Nexus/reverse proxy, phản hồi có thể là **403**, **401** hoặc **404** được che giấu. Không dựa vào một mã HTTP đơn lẻ để suy luận chính xác nguyên nhân.

### 6.3. So sánh với truy cập không có danh tính

Để loại trừ tình huống quyền đọc thực ra xuất phát từ anonymous access:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  'https://nexus.example.org/repository/maven-releases/com/example/demo/1.0.0/demo-1.0.0.pom'
```

Nếu **cả yêu cầu có và không có đăng nhập đều được tải thành công**, repository có thể đang công khai qua anonymous hoặc cơ chế trung gian khác. Điều đó **không chứng minh role vừa cấp có tác dụng**. Hãy xem cấu hình anonymous access, proxy, cache và chính sách tổ chức; thực hiện kiểm tra với repository/asset được bảo vệ phù hợp.

### 6.4. Xác nhận không có quyền ghi, xóa và quản trị

Đối với tài khoản chỉ đọc, kiểm tra **Security → Roles/Users** bằng quyền quản trị và bảo đảm user không có privilege `add`, `edit`, `delete`, quyền admin hoặc role rộng do kế thừa. Có thể đăng nhập user thử và xác nhận các chức năng quản trị không khả dụng.

**Không thử nghiệm xóa artifact thật hoặc upload một gói mới vào release chỉ để kiểm tra quyền bị từ chối.** Nếu cần kiểm tra đường ghi theo tiêu chí chấp nhận, thực hiện trong repository sandbox riêng, dùng dữ liệu giả được phê duyệt và thiết kế thao tác có thể khôi phục; kiểm tra log, kết quả và quyền hiệu lực. Các thao tác đọc trong ví dụ trên không thay đổi trạng thái repository.

### 6.5. Bảng diễn giải kết quả HTTP

| Hiện tượng | Khả năng cần kiểm tra | Bước tiếp theo |
| --- | --- | --- |
| 200 với asset thuộc repository được phép | Quyền đọc hoạt động hoặc nội dung được mở công khai | Thử không đăng nhập để phân biệt, kiểm tra checksum nếu cần |
| 401 | Sai/mất credential, realm hoặc cơ chế xác thực | Kiểm tra user active, mật khẩu/token, cấu hình authentication, log |
| 403 | Đã xác thực nhưng không có quyền, hoặc policy chặn | Đối chiếu privilege, role kế thừa, endpoint group/hosted |
| 404 | Path hoặc version sai; đôi khi tài nguyên bị che giấu | Xác minh asset có thật với tài khoản được phép, kiểm tra download URL |
| 30x | Redirect qua reverse proxy hoặc xử lý endpoint | Kiểm tra Location và HTTPS; không tự động gửi bí mật tới host ngoài dự kiến |
| 5xx | Lỗi Nexus, storage, proxy hoặc upstream | Kiểm tra log, trạng thái repository, backend và kết nối mạng |

## 7. Phân biệt quyền thử đọc và quyền publish của CI/CD

Khi triển khai Nexus cho Maven, npm và Docker, mỗi loại client sẽ có mục đích riêng. Đừng mở rộng tài khoản demo để “dùng luôn” làm service account cho pipeline.

| Người dùng/ứng dụng | Nhu cầu | Phạm vi quyền hợp lý |
| --- | --- | --- |
| Người thử tải Maven | Tải một JAR/POM | Read trên một hosted hoặc group đúng endpoint; browse nếu cần UI |
| Developer dùng Maven/npm | Resolve dependency từ hosted + proxy | Read trên repository/group được phê duyệt; không tự có quyền publish |
| CI publish release Maven | Deploy phiên bản release đã kiểm thử | Quyền ghi cần thiết trên `maven-releases` hosted, giới hạn đúng format/repo và chính sách redeploy |
| CI publish npm | `npm publish` package nội bộ | Quyền publish trên `npm-hosted` theo hành động/giao thức thực tế |
| CI push Docker | Push image lên Docker hosted | Quyền ghi phù hợp trên Docker hosted, endpoint connector đúng và TLS; có thể cần phối hợp read/add/edit |
| Runtime/production | Pull package/image đã phê duyệt | Read trên registry/repository đích; không cấp quyền xóa hoặc cấu hình |

Với các thao tác publish, tập privilege có thể khác theo **format**, phiên bản Nexus và hành vi client (chẳng hạn một số quá trình push cần cả `add`, `edit` và/hoặc `read`). Vì vậy phải đo nhu cầu bằng luồng CI thật trong môi trường thử nghiệm; đừng sao chép role Maven read-only rồi mở mọi action trên mọi kho.

Nếu organization dùng **content selector** để giới hạn namespace, quyền của client qua group/proxy và privilege khác có thể ảnh hưởng hiệu lực. Quyền tối thiểu luôn được xác định dựa trên **tập endpoint và hành động thật** mà client cần, rồi mới được kiểm chứng bằng phép thử.

## 8. Những lỗi thường gặp khi tạo tài khoản dùng thử

### 8.1. Người dùng vẫn tải được mọi package dù role mới chỉ read một repo

**Nguyên nhân có thể:** user được gán thêm role rộng, role lồng nhau, wildcard privilege, anonymous access, hoặc client đang truy cập endpoint/registry ngoài dự định.

**Cách xử lý:** kiểm tra toàn bộ role hiệu lực và thử với tài nguyên thực sự được bảo vệ. So sánh yêu cầu authenticated/anonymous, kiểm tra URL và reverse proxy.

### 8.2. Có `browse` nhưng tải file bị từ chối

**Nguyên nhân:** `browse` không đồng nghĩa với `read`. Trong nhiều cấu hình, user có thể thấy nội dung danh sách nhưng không có quyền đọc byte.

**Cách xử lý:** thêm `read` chỉ cho đúng repository hoặc path cần dùng; thử lại URL artifact.

### 8.3. Có `read` nhưng UI không hiển thị cây nội dung

**Nguyên nhân:** browse qua UI có thể cần privilege `browse` hoặc quyền truy cập chức năng giao diện tương ứng.

**Cách xử lý:** trước tiên thử tải URL trực tiếp, sau đó bổ sung `browse` nếu nội dung đào tạo thực sự yêu cầu duyệt giao diện.

### 8.4. User không đăng nhập được dù đã tồn tại

**Nguyên nhân có thể:** tài khoản bị disable, nhập sai mật khẩu, cấu hình authentication realm không đúng, trùng user ID giữa các nguồn hoặc bị policy bên ngoài chặn.

**Cách xử lý:** xác minh trạng thái Active, realm, auth log và cơ chế đổi/reset mật khẩu được hỗ trợ; tránh thử nhiều mật khẩu liên tiếp trên tài khoản thật.

### 8.5. Tài khoản đọc trên hosted được nhưng Maven qua group thất bại

**Nguyên nhân:** client đang truy cập `maven-public` trong khi quyền đã cấp theo `maven-releases`, hoặc group chứa proxy/hosted member không khớp nhu cầu.

**Cách xử lý:** kiểm tra URL trong `settings.xml`/CI, xác định đúng group/member và cấp quyền tối thiểu cho **endpoint client thực sự sử dụng**, rồi kiểm tra bằng một artifact tồn tại.

### 8.6. Quyền thay đổi nhưng CLI vẫn nhận 401/403

**Nguyên nhân có thể:** client đang dùng credential cũ trong Maven `settings.xml`, npm `.npmrc`, Docker credential store, reverse proxy cache hoặc thông tin xác thực khác với user bạn vừa cập nhật.

**Cách xử lý:** xác định credential source an toàn, tránh in secret trong log; xác minh đúng user và endpoint. Với Docker, cần kiểm tra thêm repository connector, host name và TLS.

## 9. Vòng đời của tài khoản thực hành

Tài khoản ít quyền vẫn cần người chịu trách nhiệm và thời hạn sử dụng. Một quy trình đơn giản:

1. **Ghi lại yêu cầu:** ai dùng, mục đích, repository, action, thời hạn.
2. **Tạo role nhỏ:** chỉ privilege cần thiết, không kế thừa role có quyền rộng.
3. **Tạo user:** credential riêng, không tái sử dụng admin.
4. **Kiểm chứng:** đọc thành công asset cho phép; thử tài nguyên bị chặn; kiểm tra anonymous và các role khác.
5. **Theo dõi trong thời gian dùng:** log xác thực, lỗi phân quyền và thay đổi role phù hợp với chính sách tổ chức.
6. **Kết thúc:** disable user ngay khi hết hạn, thu hồi token/secret liên quan nếu có; xóa user/role demo khi không còn phụ thuộc và chính sách lưu giữ cho phép.

Không xóa repository hoặc artifact chỉ vì đã kết thúc tài khoản demo: **quyền truy cập** và **vòng đời artifact** là hai vấn đề khác nhau. Nếu role được dùng chung cho đối tượng khác, hãy kiểm tra danh sách user phụ thuộc trước khi xóa role.

Với tài khoản tích hợp CI/CD lâu dài, cần thay quy trình thực hành bằng chính sách cấp quyền dịch vụ, quản lý bí mật, rotation và giám sát phù hợp. Tránh dùng một tài khoản dùng chung cho mọi pipeline vì khó quy trách nhiệm thao tác và giới hạn phạm vi sự cố.

## 10. Bài tập tự kiểm tra

**Tình huống A.** Bạn tạo `role-demo-maven-readonly` với đúng privilege `nx-repository-view-maven2-maven-releases-read`, nhưng user còn nhận `nx-all` từ một role khác. User có bị giới hạn quyền đọc không?

**Đáp án:** Không. Quyền hiệu lực được cộng dồn từ các role. Cần loại bỏ role rộng và kiểm tra kế thừa trước khi xem user là chỉ đọc.

**Tình huống B.** User tải artifact bằng URL được nhưng không thấy danh sách file trên UI. Có nên cấp quyền quản trị repository?

**Đáp án:** Không. Hãy xem user cần duyệt UI thật không. Nếu cần, cấp `browse` trong phạm vi repository đó; không cấp quyền admin.

**Tình huống C.** Một yêu cầu không đăng nhập cũng tải được artifact mà user demo vừa tải. Có thể kết luận role read hoạt động chính xác không?

**Đáp án:** Chưa. Có thể repository cho anonymous đọc. Cần so sánh policy, role và thử tài nguyên có bảo vệ để xác minh hiệu lực.

**Tình huống D.** CI muốn dùng tài khoản demo để `npm publish` hoặc `docker push` nhằm tiết kiệm số lượng tài khoản. Điều gì cần thay đổi?

**Đáp án:** Tạo service account và role riêng phù hợp với đúng format, hosted repository và hành động publish; quản lý secret theo chuẩn CI. Giữ tài khoản demo read-only cho mục đích thử đọc.

**Tình huống E.** Gọi URL ở repository ngoài quyền bị HTTP 404. Điều này chắc chắn là hệ thống từ chối vì thiếu quyền?

**Đáp án:** Không. Có thể path sai, file chưa tồn tại, repository khác hoặc hệ thống cố tình che tài nguyên. Xác minh tồn tại asset bằng tài khoản được phép và đối chiếu log/quyền.

## 11. Checklist hoàn thành

- [ ] Chọn đúng một repository và asset đã tồn tại, tránh dùng dữ liệu nhạy cảm.
- [ ] Role demo có privilege `read` tối thiểu, `browse` chỉ khi cần.
- [ ] User demo được gán đúng role, không nhận quyền admin/wildcard qua vai trò khác.
- [ ] Mật khẩu hoặc token không xuất hiện trong Git, log hay ví dụ chia sẻ.
- [ ] Đã thử đọc asset được phép bằng URL thực tế và đối chiếu với truy cập anonymous.
- [ ] Đã kiểm tra không có quyền ghi, xóa, quản trị và không mở truy cập ngoài phạm vi.
- [ ] Đã ghi người phụ trách và thời hạn disable/thu hồi user thử nghiệm.

**Kết luận:** Trong Sonatype Nexus Repository, cấp quyền theo mục đích của từng người dùng hoặc pipeline. Với bài thực hành ban đầu, một local user chỉ cần một role đọc giới hạn theo repository. Tạo tài khoản là bước đầu; việc **kiểm chứng quyền hiệu lực và thu hồi sau khi dùng** mới làm cho nguyên tắc quyền tối thiểu hoạt động trong thực tế.

