# Đăng nhập ban đầu và thay thông tin quản trị mặc định trong Nexus Repository

## Mục tiêu bài học

Sonatype Nexus Repository là trung tâm quản lý và phân phối artifact trong chuỗi build, kiểm thử và phát hành. Khi cài đặt xong, quản trị viên phải xác nhận người có quyền kiểm soát instance, thay thông tin mặc định và thiết lập ranh giới truy cập trước khi tạo repository **hosted**, **proxy**, **group**, cho phép tải Maven/npm hoặc đẩy Docker image từ CI/CD.

Trong chương **Quản trị ban đầu**, bài học này tập trung vào **lần đăng nhập đầu tiên** và **xử lý tài khoản quản trị mặc định** của **Nexus Repository tự lưu trữ (self-hosted), dòng 3.x**. Sau khi học, bạn có thể:

1. Xác định đúng URL giao diện và vị trí mật khẩu khởi tạo của tài khoản `admin`.
2. Lấy mật khẩu lần đầu trên máy cài trực tiếp, Docker hoặc Kubernetes mà không làm lộ bí mật ra log và mã nguồn.
3. Hoàn thành trình hướng dẫn khởi tạo, thay mật khẩu ngẫu nhiên bằng mật khẩu do tổ chức quản lý, cập nhật tên và email quản trị.
4. Quyết định có cho phép **anonymous access** hay không theo mức công khai của artifact.
5. Tạo và kiểm thử đường truy cập quản trị thường ngày, tài khoản đọc, tài khoản publish của CI; bảo vệ tài khoản `admin` làm phương án khôi phục.
6. Kiểm chứng cấu hình bằng tài khoản thực tế và lập biên bản bàn giao trước khi triển khai production.

> **Phạm vi:** Giao diện và tên menu thay đổi giữa **Nexus One UI** và **Classic UI**, cũng như giữa các bản Nexus Repository. Hướng dẫn nhắm đến cơ chế được Sonatype công bố cho bản self-hosted hiện đại. Không áp dụng mặc định quy trình này cho **Nexus Repository Cloud** hoặc sản phẩm Sonatype khác (ví dụ Sonatype Lifecycle/IQ).

## 1. Tài khoản mặc định và nguy cơ ở lần khởi động đầu

Nexus Repository có tài khoản local quản trị tên **`admin`**, sở hữu quyền điều hành toàn hệ thống. Trên **bản cài mới** hiện đại, Nexus sinh **mật khẩu ngẫu nhiên duy nhất** trong lần khởi động đầu và lưu tạm ở tệp:

```text
$data-dir/admin.password
```

Trong đó `$data-dir` là **thư mục dữ liệu Nexus đang sử dụng**, không nhất thiết trùng thư mục cài phần mềm. Trên bản native, đường dẫn mặc định thường tương ứng `sonatype-work/nexus3`. Trong Docker image chính thức, thư mục dữ liệu thông thường là `/nexus-data`. Với Kubernetes, vị trí thực tế phụ thuộc image, volume và cấu hình triển khai.

| Thành phần | Giá trị/ý nghĩa | Điều cần xác minh |
|---|---|---|
| Tài khoản quản trị khởi tạo | `admin` | Đúng Nexus instance và đúng local security realm |
| Mật khẩu lần đầu | Chuỗi ngẫu nhiên trong `admin.password` | Chỉ đọc từ **đúng data directory** sau khi Nexus khởi động |
| Vai trò | Quyền quản trị toàn hệ thống | Không dùng tài khoản này làm credential mặc định của mọi pipeline |
| Tài khoản `anonymous` | Danh tính được dùng cho request chưa xác thực; không phải tài khoản có mật khẩu để đăng nhập | Quyền đọc/browse phụ thuộc cấu hình anonymous và role |
| Mật khẩu sau khi setup | Do quản trị viên đặt và quản lý an toàn | Không còn dựa vào mật khẩu trong tệp khởi tạo |

**Không thử mặc định `admin/admin123`** cho bản cài Nexus Repository 3 mới. Đây là tổ hợp thường thấy trong tài liệu cũ hoặc tình huống khôi phục đặc biệt, không phải giả định đăng nhập an toàn hay chính xác cho lần khởi động mới. Tương tự, password trong `admin.password` **chỉ dùng cho bootstrap instance**, không phải “mật khẩu luôn đúng” sau khi đã đổi.

Hãy đối chiếu [Install Self-Hosted Nexus Repository](https://help.sonatype.com/en/install-nexus-repository.html) và [Users](https://help.sonatype.com/en/users.html) của Sonatype cho cơ chế tài khoản quản trị khởi tạo.

### Vì sao phải làm ngay?

Trước khi hoàn thành setup, bất kỳ ai có quyền đọc tệp khởi tạo và truy cập tới instance đều có thể cố đăng nhập bằng quyền `admin`. Đồng thời, Sonatype lưu ý rằng **trước khi cấu hình anonymous**, hệ thống có thể cho phép request không xác thực **đọc nội dung repository**. Vì vậy:

- Chỉ công bố giao diện qua mạng quản trị đã được kiểm soát trong giai đoạn bootstrap; dùng HTTPS khi truy cập qua mạng.
- Giới hạn quyền hệ điều hành và Kubernetes đối với tệp `admin.password`.
- Hoàn thành đổi mật khẩu và quyết định anonymous **trước khi thêm artifact nội bộ hoặc mở truy cập cho người dùng/CI**.
- Không coi việc giao diện truy cập được là đồng nghĩa hệ thống đã hoàn tất cấu hình bảo mật.

## 2. Xác nhận địa chỉ giao diện và đúng instance

Ở bản cài thử nghiệm, giao diện Nexus thường truy cập qua `http://localhost:8081/`. Trong triển khai nội bộ hoặc production, tổ chức có thể cấu hình hostname, HTTPS, ingress và reverse proxy, ví dụ:

```text
https://nexus.example.internal/
```

Đường dẫn trên chỉ là **ví dụ**, không phải địa chỉ thật. Trước khi đăng nhập:

1. Xác minh hostname, cổng, chứng chỉ TLS và route do đội vận hành cung cấp.
2. Xác minh đây là đúng môi trường (`staging`, `production`) và phiên bản Nexus đích.
3. Bảo đảm Nexus đã khởi động hoàn toàn; UI xuất hiện quá sớm hoặc reverse proxy trả `502/503` chưa khẳng định ứng dụng sẵn sàng.
4. Kiểm tra trang hoặc trạng thái hiển thị **Sign in**; thông tin vị trí nút thay đổi theo giao diện.
5. Không nhập mật khẩu quản trị vào giao diện HTTP không mã hóa nếu truy cập qua mạng có thể bị nghe lén. Có thể dùng kết nối loopback trong môi trường thực hành cô lập; với production nên đặt HTTPS hợp lệ.

Về mặt nhận diện, lưu trong biên bản **URL, môi trường, phiên bản/build và kiểu triển khai**; không ghi lại mật khẩu.

## 3. Tìm mật khẩu khởi tạo theo hình thức cài đặt

### 3.1. Cài trực tiếp trên Linux

Xác nhận thư mục dữ liệu đã cấu hình; đường dẫn mặc định **có thể** là:

```text
/opt/sonatype-work/nexus3/admin.password
```

Đường dẫn trên minh họa; một số bản cài có `sonatype-work/nexus3` nằm cạnh thư mục giải nén, một số hệ thống dùng đường dẫn riêng. Đọc file từ **terminal quản trị đáng tin cậy** bằng tài khoản có quyền:

```bash
# Thay đường dẫn bằng $data-dir thực tế của hệ thống.
test -f /opt/sonatype-work/nexus3/admin.password &&
  cat /opt/sonatype-work/nexus3/admin.password
```

Nếu tệp thuộc user dịch vụ `nexus`, sử dụng quyền truy cập được cấp phù hợp (ví dụ một phiên `sudo -u nexus` đã được kiểm soát); **không `chmod 777` hoặc đổi toàn bộ thư mục dữ liệu thành public** chỉ để đọc tệp. Nội dung lệnh `cat` sẽ hiển thị mật khẩu trên màn hình; tránh ghi màn hình, sao chép vào ticket, bật session recording chứa secret hoặc paste vào chat.

Kiểm tra file qua `test -f` chỉ nói đường dẫn tồn tại. Nếu không có file, hãy kiểm tra đúng `$data-dir` và trạng thái instance trước khi kết luận có lỗi.

### 3.2. Docker image chính thức

Với Docker image `sonatype/nexus3`, thư mục dữ liệu thường là `/nexus-data`. Khi container đang chạy:

```bash
# "nexus" là tên container ví dụ; thay bằng tên thực tế.
docker exec nexus test -f /nexus-data/admin.password
docker exec -it nexus cat /nexus-data/admin.password
```

Điều kiện cần:

- Container đã chạy đủ để Nexus tạo mật khẩu bootstrap.
- Người thực hiện được phép truy cập Docker daemon/container.
- Dữ liệu ở `/nexus-data` được gắn volume bền vững để cấu hình, tài khoản và artifact còn lại sau restart.

**Không** coi việc tạo lại container với dữ liệu cũ là một **lần cài mới**: tài khoản và mật khẩu sau setup vẫn nằm trong hệ thống dữ liệu hiện có. Việc xóa volume để “lấy lại mật khẩu mặc định” có thể khiến toàn bộ repository, metadata và cấu hình bị mất.

### 3.3. Kubernetes

Xác định đúng namespace, Pod và đường mount. Nếu Pod đã hoạt động, có thể chạy:

```bash
# Ví dụ: namespace repo-system, pod nexus-0; thay bằng giá trị thực tế.
kubectl exec -n repo-system pod/nexus-0 -- \
  test -f /nexus-data/admin.password

kubectl exec -n repo-system -it pod/nexus-0 -- \
  cat /nexus-data/admin.password
```

Với Pod nhiều container, chọn đúng container bằng `-c <container-name>`. Với mô hình multi-node/HA và dữ liệu dùng chung, phải đọc theo cấu hình bootstrap của hệ thống đó; không tự giả định mọi Pod sẽ tạo mật khẩu riêng.

Quyền `kubectl exec` là quyền nhạy cảm. Chỉ cấp cho người phụ trách triển khai; tránh các thao tác sao chép mật khẩu ra Kubernetes ConfigMap, file values.yaml, pipeline log hoặc secret lưu dưới dạng văn bản trong Git.

### 3.4. Windows

Trên Windows, xác định chính xác **data directory** từ cấu hình service/installer trước khi dùng PowerShell:

```powershell
# Ví dụ minh họa: thay D:\nexus-data bằng data directory thực tế.
$passwordFile = 'D:\nexus-data\admin.password'
Test-Path -LiteralPath $passwordFile -PathType Leaf
Get-Content -LiteralPath $passwordFile
```

Không đoán data directory từ thư mục cài `nexus.exe`. Tài khoản chạy Windows Service và tài khoản đăng nhập PowerShell có thể có phạm vi quyền khác nhau. Hãy xử lý mật khẩu hiển thị ở terminal như một secret.

### 3.5. Bản cài hiện có hoặc nâng cấp

Với instance đã hoàn tất onboarding, `admin.password` có thể **không còn tồn tại**. Đó không phải bằng chứng rằng ứng dụng đã hỏng hoặc Nexus tự sinh mật khẩu mới. Tài khoản `admin` sau lần đổi mật khẩu cần đăng nhập bằng mật khẩu đang được quản lý; nếu thực sự mất quyền quản trị, đi theo quy trình khôi phục được Sonatype hỗ trợ cho **đúng loại database và phiên bản**.

**Tuyệt đối không** xóa thư mục `db`, `blobs`, volume `/nexus-data` hay khởi tạo lại instance production để có thêm mật khẩu bootstrap. Những dữ liệu này gắn với repository, chính sách và tài khoản.

## 4. Lần đăng nhập đầu tiên và hoàn tất setup wizard

Ở một bản self-hosted mới, trình tự thông thường:

1. Truy cập URL Nexus đã xác minh bằng trình duyệt tin cậy.
2. Chọn **Sign in** và điền username **`admin`**.
3. Nhập mật khẩu ngẫu nhiên vừa lấy từ `$data-dir/admin.password`.
4. Sau khi xác thực, Nexus hiển thị **onboarding/setup wizard**. Chọn đổi mật khẩu quản trị theo lời nhắc.
5. Tạo mật khẩu mới theo chính sách tổ chức, xác nhận lại và hoàn thành bước thay đổi.
6. Quyết định **Anonymous Access** theo nhu cầu truy cập. Trên hệ thống lưu artifact nội bộ, thông thường tắt anonymous hoặc giới hạn role rất chặt.
7. Hoàn tất wizard; đăng xuất và đăng nhập lại với **mật khẩu mới** để kiểm chứng.

Một số bản/giao diện cho phép thay mật khẩu từ API quản trị; với nội dung hướng dẫn ban đầu, sử dụng UI giúp người vận hành xác minh cả bước cấu hình anonymous. Khi tự động hóa qua API, hãy tra chính **API Reference/Swagger của instance**, kiểm tra endpoint, quyền và version; tránh cố định một đường dẫn API cũ cho mọi release.

### Chọn mật khẩu quản trị mới như thế nào?

Sử dụng mật khẩu **duy nhất, dài, ngẫu nhiên** do password manager hoặc hệ thống quản lý bí mật của tổ chức tạo; kiểm tra chính sách password validator trong instance. Không sử dụng tên dự án, hostname, ngày sinh, `admin123`, mật khẩu của LDAP hoặc cùng một secret trên staging và production.

Quản lý vòng đời mật khẩu:

| Giai đoạn | Cách xử lý | Bằng chứng |
|---|---|---|
| Bootstrap | Lấy mật khẩu một lần từ `admin.password`, giới hạn quyền tiếp cận | Người thao tác và thời điểm, **không ghi giá trị** |
| Đổi mật khẩu | Dùng UI/API được hỗ trợ, tạo secret mới độc lập | Kết quả thao tác thành công |
| Lưu trữ | Lưu secret trong vault/password manager được cấp quyền | ID bản ghi hoặc nhóm quản lý, **không chụp giá trị** |
| Xác minh | Đăng xuất, đăng nhập lại bằng mật khẩu mới | Có thể truy cập chức năng quản trị được phép |
| Vận hành | Chỉ dùng admin khi cần; cấp tài khoản/role riêng cho hoạt động thường ngày | Danh sách người/nhóm được quyền |
| Xử lý sự cố | Dùng quy trình khôi phục chính thức, backup trước mọi thay đổi dữ liệu | Biên bản sự cố và kết quả phục hồi |

**Không dùng API với mật khẩu đặt trực tiếp trong dòng lệnh**, ví dụ `curl -u admin:<password>` hoặc body chứa password trong lịch sử shell, vì có thể bị lộ qua terminal history, danh sách tiến trình hoặc log pipeline.

## 5. Thay thông tin hồ sơ quản trị mặc định

Đổi mật khẩu là bước cấp thiết nhất, nhưng chưa hoàn tất thay thông tin mặc định. Tài khoản `admin` còn có thông tin tên, họ và email cấu hình sẵn. Sonatype khuyến nghị **thay email quản trị mặc định** bằng một địa chỉ được tổ chức quản lý.

### Cập nhật tên và email

Sau khi đăng nhập:

1. Mở menu **Account / Profile** từ biểu tượng tài khoản ở góc phải (vị trí phụ thuộc UI).
2. Kiểm tra các trường **First Name**, **Last Name**, **Email**.
3. Thay email mặc định bằng email nhóm quản trị/phụ trách trực nhận thông báo, ví dụ `nexus-ops@example.internal` (địa chỉ **minh họa**).
4. Cập nhật tên hiển thị nếu cần và lưu thay đổi.
5. Mở lại hồ sơ để xác nhận thay đổi được lưu.

Email này cần phù hợp quy trình vận hành và có người tiếp nhận khi xảy ra sự cố. Việc điền đúng email **không đồng nghĩa** Nexus đã gửi thư được. Nếu muốn dùng thông báo và luồng khôi phục qua email, quản trị viên còn phải cấu hình SMTP và thử gửi thư theo tài liệu của bản đang chạy.

### “Thay tài khoản admin mặc định” có phải đổi username?

**Phân biệt ba việc khác nhau:**

| Việc | Ý nghĩa | Cách xử lý |
|---|---|---|
| Thay mật khẩu `admin` | Vô hiệu hóa mật khẩu khởi tạo | Bắt buộc thực hiện ngay khi bootstrap |
| Thay tên/email của `admin` | Thay thông tin liên hệ và nhận diện hồ sơ | Chỉnh trong Account hoặc Users UI |
| Dùng tên đăng nhập khác cho quản trị viên | Không dùng `admin` cho thao tác cá nhân thường ngày | Tạo user riêng hoặc tích hợp IdP, gán role phù hợp và kiểm thử |

User ID là định danh đăng nhập; chỉnh **First Name/Last Name** không tự đổi username `admin`. Không giả định có thể đổi trực tiếp ID mặc định bằng cách sửa database. Nếu muốn có username quản trị khác, tạo **tài khoản mới** qua chức năng được hỗ trợ, gán role theo trách nhiệm, kiểm tra đăng nhập thành công rồi mới thay đổi chính sách sử dụng tài khoản `admin`.

Sonatype khuyến nghị bảo vệ tài khoản `admin` để dùng như **fallback/break-glass** khi hệ thống xác thực bên ngoài (LDAP, SAML, OIDC...) gặp sự cố. Việc vô hiệu hóa hoặc xóa tài khoản này cần có phương án khôi phục đã được kiểm thử, không phải bước mặc định của lần khởi tạo.

## 6. Quyết định Anonymous Access ngay trong onboarding

**Anonymous Access** quyết định người chưa đăng nhập có thể xem UI, tìm kiếm hoặc tải artifact hay không. Trong Nexus Repository self-hosted, role mặc định `nx-anonymous` có thể bao gồm quyền **read** và **browse** trên nhiều repository. Vì vậy, nếu định lưu Maven package nội bộ, npm package riêng hoặc image Docker dành cho production, **không để mặc định đọc công khai mà chưa phân tích nhu cầu**.

| Mô hình sử dụng | Quyết định gợi ý | Hệ quả cần xử lý |
|---|---|---|
| Artifact nội bộ / source proprietary | **Tắt anonymous** trên toàn instance | Maven/npm/Docker client cần credentials hoặc token phù hợp |
| Một số package công khai, số khác riêng tư | Chỉ bật nếu chính sách cho phép; **thu hẹp role anonymous** tới repository được duyệt | Kiểm thử truy cập từng repository; không dùng role wildcard `*` rộng |
| Registry chỉ phục vụ CI/CD | Tắt anonymous; tạo service account chỉ đọc/publish tương ứng | Pipeline phải được cấu hình secret và role trước rollout |
| Môi trường học thử cô lập | Có thể cho phép đọc thử nghiệm khi không chứa dữ liệu nội bộ | Không sao chép cấu hình này nguyên vẹn sang production |

Vị trí cấu hình theo tài liệu Sonatype:

- **Nexus One UI:** `Settings → Security → Anonymous Access`.
- **Classic UI:** `Settings → Anonymous Access`.

Tại đây, bỏ chọn **Allow anonymous users to access the server** để tắt, rồi lưu. Nếu cho phép anonymous, phải rà soát user/role và quyền `nx-anonymous`; với Docker anonymous pull còn có yêu cầu realm và cấu hình tại repository cụ thể. Việc chỉnh anonymous yêu cầu các quyền phù hợp, ví dụ `nx-settings` read/update.

Tham khảo [Anonymous Access](https://help.sonatype.com/en/anonymous-access.html), [Access Control](https://help.sonatype.com/en/access-control.html) và [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html).

### Kiểm thử anonymous bằng kết quả thực

Chuẩn bị **URL của artifact thử nghiệm đã tồn tại** trong kho mà bạn dự định bảo vệ, chẳng hạn:

```bash
NEXUS_ASSET_URL="https://nexus.example.internal/repository/maven-private/com/example/demo/1.0.0/demo-1.0.0.pom"

# Không cung cấp -u, cookie hoặc Authorization header.
curl --fail-with-body --silent --show-error \
  --output /dev/null \
  --write-out "HTTP=%{http_code}\n" \
  "$NEXUS_ASSET_URL"
```

**Chú ý:** flag `--fail-with-body` cần phiên bản curl có hỗ trợ; có thể bỏ flag này khi muốn xem chính xác mã HTTP mà không coi `401/403` là lỗi shell. Mã `401` hoặc `403` thường cho thấy request không được phép; `200` với nội dung bảo vệ là dấu hiệu cần điều tra quyền anonymous/caching/proxy. `404` không chứng minh quyền đúng nếu URL asset sai. Với tài nguyên công khai được cho phép, `200` có thể là kết quả chủ đích.

Kiểm tra từ **phiên không có cookie đăng nhập**, khác với mở link trong trình duyệt đang dùng tài khoản admin. Với Docker, cần thử bằng `docker pull` từ client chưa có thông tin đăng nhập cho hostname registry tương ứng; truy cập UI thành công hay thất bại không đại diện đầy đủ cho Docker Registry V2.

## 7. Tách người quản trị, người đọc artifact và tài khoản CI/CD

Sau khi bảo vệ `admin`, mới cấu hình các định danh phục vụ hoạt động ngày thường. Nexus hỗ trợ phân quyền theo **role** và **privilege**; việc download/upload artifact không đòi hỏi quyền quản trị toàn hệ thống.

Ví dụ:

| Định danh | Mục đích | Quyền định hướng | Nơi sử dụng |
|---|---|---|---|
| `admin` mặc định | Khởi tạo, khôi phục khẩn cấp | Quản trị đầy đủ, giữ secret trong vault | Chỉ phiên quản trị đặc biệt |
| User quản trị vận hành | Tạo repo, role, cấu hình cần thiết | Role quản trị có kiểm soát theo tổ chức | Đội DevOps |
| `ci-dependency-read` | Tải dependency | `read`/`browse` trên Maven/npm group được phép | Maven/Gradle/npm CI |
| `ci-maven-publish` | Publish JAR/POM | `add` và `edit` nếu thực sự cần trên **Maven hosted** thích hợp | Job phát hành Maven |
| `ci-npm-publish` | Publish npm private | Quyền ghi phù hợp trên **npm hosted** | Job phát hành npm |
| `ci-docker-push` | Push image | Quyền theo repository Docker hosted, xác thực Docker đúng realm | Job build/push image |
| `artifact-auditor` | Xem artifact, policy, metadata | Quyền chỉ đọc đã được duyệt | Kiểm tra/audit |

Đây là **ma trận hướng dẫn**, phải đối chiếu các privilege của đúng format/version; không dùng tên role mẫu như một role có sẵn trong hệ thống. Một số hệ sinh thái cần thêm quyền metadata hoặc hoạt động tương ứng để client hoạt động. Tuy nhiên không vì lỗi `403` mà gán `nx-admin` cho CI.

Trong Nexus Repository, các action thường gặp gồm `browse`, `read`, `add`, `edit` và `delete`. Quyền **đọc component** khác quyền **quản trị cấu hình repository**. Cấp ở phạm vi **đúng repository**, chẳng hạn `maven-public` để đọc và `maven-releases` để ghi; không dùng privilege wildcard cho toàn hệ thống chỉ vì cấu hình nhanh.

Với Maven/npm/Docker:

- **Hosted** thường là đích để CI **publish/push** artifact nội bộ.
- **Proxy** thường cache registry upstream.
- **Group** thường cung cấp endpoint **đọc** hợp nhất cho developer và CI.

Đừng sử dụng tài khoản `admin` trong `settings.xml`, `.npmrc`, lệnh `docker login` hoặc các biến môi trường pipeline. Ưu tiên service account/token chuyên biệt, cất trong secret store của CI; chỉ mở phạm vi tối thiểu theo công việc.

### Cấu hình tích hợp xác thực ngoài

Nếu tổ chức có LDAP/SSO/IdP và phiên bản/edition hỗ trợ:

1. Tạo/kiểm tra role trong IdP, mapping nhóm và quyền repository ở Nexus.
2. Thử đăng nhập bằng ít nhất một tài khoản của người vận hành.
3. Thử truy cập đúng hành động: đọc một artifact, xem cấu hình theo quyền.
4. Xác định ai quản lý vòng đời tài khoản, thu hồi người nghỉ việc và khôi phục khi IdP bị sự cố.
5. Giữ đường truy cập `admin` trong cơ chế break-glass được bảo vệ.

Với tài khoản dùng **external realm**, thay password thường thực hiện ở IdP; màn hình đổi mật khẩu local có thể không khả dụng. Theo [Working with Your User Profile](https://help.sonatype.com/en/working-with-your-user-profile.html), tính năng đổi password từ hồ sơ áp dụng cho **local realm**, với quyền `nx-userschangepw`.

## 8. Xác minh đăng nhập và thay đổi mật khẩu sau onboarding

Sau khi wizard kết thúc, nên thực hiện một lượt kiểm tra độc lập:

| Bài kiểm tra | Kết quả kỳ vọng | Nếu sai thì sao? |
|---|---|---|
| Đăng xuất rồi đăng nhập `admin` bằng mật khẩu **mới** | Thành công | Kiểm tra instance, realm, trạng thái user và secret đã lưu |
| Đăng nhập bằng mật khẩu bootstrap cũ | Bị từ chối | Nếu vẫn được chấp nhận, kiểm tra wizard/instance khác hoặc thao tác đổi password chưa thành công |
| Mở Account/Profile | Tên và email mới được lưu | Kiểm tra quyền cập nhật, validation hoặc form chưa Save |
| Truy cập asset riêng khi chưa đăng nhập | Bị từ chối | Rà soát anonymous và quyền role |
| User chỉ đọc tải artifact qua group | Thành công | Rà soát quyền `read`, group members, credentials và URL |
| User chỉ đọc thử upload vào hosted | Bị từ chối | Nếu upload được, quyền đang rộng hơn thiết kế |
| Service account CI publish vào hosted thử nghiệm | Thành công | Kiểm tra privilege, deployment policy, định dạng và client config |
| User vận hành thực hiện chức năng đúng role | Thành công, không có quyền ngoài phạm vi | Điều chỉnh role/privilege |
| Khôi phục quyền admin qua vault/đầu mối trực | Đúng người có quyền truy cập | Sửa quy trình quản lý secret trước khi production |

Không lưu mật khẩu cũ hoặc mật khẩu mới trong báo cáo để “chứng minh” rằng đã đổi. Chỉ ghi **mốc thời gian, người chịu trách nhiệm, hình thức xác minh và kết quả pass/fail**.

### Ví dụ kiểm tra authenticated read

Với tài khoản đọc đã tạo, dùng `curl` theo chế độ nhập mật khẩu tương tác:

```bash
# Tùy curl, --user "ci-dependency-read" sẽ hỏi mật khẩu qua terminal.
# Không ghi mật khẩu vào lệnh, không thực hiện trong CI không tương tác.
curl --silent --show-error \
  --user "ci-dependency-read" \
  --output /dev/null \
  --write-out "HTTP=%{http_code}\n" \
  "https://nexus.example.internal/repository/maven-public/com/example/demo/1.0.0/demo-1.0.0.pom"
```

Kết quả `200` trên asset **đã tồn tại**, cùng với `401/403` ở thử nghiệm không credential, là bằng chứng đầu tiên rằng ranh giới truy cập đang đúng. Cần test bằng client thật (`mvn`, `npm`, `docker`) để xác minh cấu hình token, registry URL và phạm vi quyền khi triển khai CI/CD.

## 9. Lỗi thường gặp khi đăng nhập lần đầu

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| Không thấy `admin.password` | Nexus chưa khởi động xong, đọc nhầm `$data-dir`, hệ thống đã onboarding hoặc storage không đúng mount | Xác minh service/log, data directory, volume và trạng thái setup; không xóa dữ liệu |
| Mật khẩu file không đăng nhập được | Nhầm instance, file thuộc data directory khác, đã đổi password, nhập thừa khoảng trắng | Đối chiếu URL/node/mount; nếu đã setup dùng mật khẩu hiện hành |
| Trình duyệt báo `502/503` | Reverse proxy, upstream, service chưa sẵn sàng | Kiểm tra backend, readiness, DNS/cổng/TLS và log ứng dụng |
| Sign in thành công nhưng UI không vào Admin | Role/user khác, token/cookie cũ, phiên đăng nhập sai instance | Đăng xuất hẳn, đối chiếu username, role, nguồn realm và phiên bản |
| Wizard không xuất hiện | Instance đã cấu hình, UI khác, session/cookie hoặc lỗi startup | Xác định instance thực sự mới hay đã restore; kiểm tra khả năng đổi password từ profile |
| Đã đổi mật khẩu nhưng đăng nhập lại thất bại | Password manager chưa lưu, thông tin chưa lưu, realm khác hoặc nhiều instance | Xác nhận bằng dữ liệu an toàn trước khi thực hiện quy trình reset |
| Anonymous vẫn tải được artifact riêng | Quyền `nx-anonymous` còn rộng, cấu hình chưa Save, cache/reverse proxy hoặc URL public | Xem Settings/Anonymous, roles, kiểm tra từ session thật sự không credential |
| Tắt anonymous làm Maven/npm/Docker CI lỗi `401` | Trước đây CI dựa vào quyền download không xác thực | Tạo read account/token, chỉnh client configuration, kiểm thử lại |
| Docker `docker login` trả lỗi | Docker Bearer Token Realm chưa bật, hostname/port registry sai, TLS/connector hoặc quyền | Dùng đúng endpoint Docker registry, kiểm tra realm, TLS và privilege |
| Email profile đổi rồi nhưng thông báo không đến | SMTP chưa cấu hình hoặc địa chỉ chưa hợp lệ | Cấu hình mail server, test gửi thư và log |
| Tài khoản quản trị vận hành không thấy Security | Chưa được cấp role/privilege quản trị tương ứng | Kiểm tra user source, role mapping và quyền `nx-*` phù hợp |

### Phân biệt đăng nhập thất bại và thiếu quyền

- `401 Unauthorized` thường chỉ đến xác thực không hợp lệ, credential hết hạn hoặc realm không nhận user.
- `403 Forbidden` thường chỉ đến yêu cầu đã được nhận diện nhưng không được cấp quyền.
- `404 Not Found` có thể là sai URL/resource, hoặc do chính sách che giấu tài nguyên trong một số lớp proxy; đừng kết luận quyền đúng chỉ từ `404`.

Khi chẩn đoán cần ghi **thời điểm, URL đã che dữ liệu nhạy cảm, username/realm, mã HTTP, correlation log và bản Nexus**. Không gửi mật khẩu, token, cookie, Authorization header hoặc toàn bộ `.npmrc`/`config.json` cho nhóm hỗ trợ.

## 10. Quên mật khẩu `admin` sau khi đã thiết lập

Sau khi hoàn tất onboarding, mật khẩu trong `admin.password` không phải phương án khôi phục lâu dài. Đường giải quyết được đề xuất theo thứ tự:

1. Kiểm tra password manager/vault và lịch sử bàn giao hợp lệ.
2. Nếu có tài khoản quản trị thứ hai còn hoạt động, dùng cơ chế **đổi/reset password được giao diện/API hỗ trợ** theo quyền hiện có.
3. Xác minh nguyên nhân: người dùng nhập nhầm, tài khoản bị khóa/vô hiệu hóa, realm ngoại vi mất kết nối hay mất hẳn credential local.
4. Nếu không còn quyền quản trị, đọc [Reset the Admin Password](https://help.sonatype.com/en/reset-the-admin-password.html) của Sonatype cho **đúng database và phiên bản**; bảo đảm có backup và kế hoạch bảo trì.
5. Sau khôi phục, ngay lập tức đặt lại mật khẩu mạnh, rà soát role, thay token/secret có thể bị ảnh hưởng và kiểm chứng đường vào break-glass.

**Không sửa trực tiếp database chỉ theo một đoạn SQL tìm được trên mạng**: schema khác nhau giữa H2, PostgreSQL và các bản cũ; quy trình khôi phục có thể yêu cầu dừng ứng dụng hoặc database. Trên production, chỉnh sửa không được chuẩn bị có thể làm hỏng tài khoản, phân quyền hoặc dữ liệu. Đặc biệt, các chỉ dẫn đặt về một mật khẩu khôi phục dễ đoán chỉ mang tính **bước trung gian**, phải đổi ngay sau khi truy cập.

## 11. Những việc liên quan cần hoàn tất sau khi bảo vệ admin

Đăng nhập ban đầu là bước đầu trong vận hành, không tự động cấu hình toàn bộ repository. Sau khi hoàn tất:

| Hạng mục | Cần chuẩn bị | Vì sao liên quan tài khoản quản trị |
|---|---|---|
| SMTP và email quản trị | Mail server, người nhận, test send | Thông báo lỗi và khôi phục tài khoản |
| TLS/reverse proxy | Chứng chỉ tin cậy, hostname riêng cho Docker | Bảo vệ credential và registry endpoints |
| Maven/npm/Docker repos | Phân tách hosted/proxy/group, permissions | Đội build có đường đọc/ghi đúng |
| CI/CD service accounts | Vault/token, role `read`/`add` đúng kho | Không dùng admin password cho automation |
| Backup/restore | Bao gồm dữ liệu, database, blob store và cấu hình phù hợp | Có thể khôi phục cả account/role sau sự cố |
| Cleanup/retention | Policy riêng cho release, snapshot, cache, image | Ngăn mất artifact quan trọng do quyền admin/cleanup không kiểm soát |
| Audit/log | Theo dõi đăng nhập và thay đổi quản trị trong phạm vi hệ thống hỗ trợ | Điều tra truy cập bất thường và thay đổi quyền |
| Nâng cấp Nexus | Sao lưu, release notes, compatibility và smoke test | Tránh mất quyền vận hành sau thay đổi phiên bản/realm |

Hãy hoàn thành cấu hình truy cập và quyền trước khi mở rộng sử dụng cho developer. Các policy dọn artifact, backup và thiết lập Docker registry cần được kiểm thử riêng trên staging, nhưng đều phụ thuộc ranh giới quyền mà quản trị viên vừa cấu hình.

## 12. Thực hành tình huống: bàn giao một Nexus mới

**Bối cảnh:** Đội DevOps cài Nexus Repository 3 self-hosted trong môi trường staging, dùng Docker image chính thức. Dự kiến có ba loại artifact: Maven dependency/JAR nội bộ, npm private package và Docker image ứng dụng. Developer được phép download, CI chỉ được publish vào hosted repo của dự án; người ngoài mạng nội bộ không được xem artifact.

**Nhiệm vụ:**

1. Ghi địa chỉ UI, phiên bản, loại deployment và đường dẫn `$data-dir` thực tế.
2. Tìm `admin.password` từ đúng container và thực hiện đăng nhập đầu tiên. Ghi thao tác thành công **không ghi mật khẩu**.
3. Hoàn tất wizard: thay mật khẩu admin, tắt anonymous, cập nhật First/Last Name và email liên hệ.
4. Tạo một tài khoản vận hành riêng và một nhóm tài khoản kỹ thuật với role tối thiểu. Không copy role `nx-admin` sang mọi CI job.
5. Tạo hoặc sử dụng Maven/npm/Docker repository thử nghiệm phù hợp; cấu hình một job hoặc công cụ chỉ **đọc** rồi một job chỉ **publish** vào hosted repo dành cho staging.
6. Từ client chưa đăng nhập, thử tải asset nội bộ tồn tại; kết quả phải bị từ chối. Từ account đã cấp quyền đọc, cùng asset phải tải được.
7. Xác nhận `admin` vẫn truy cập được bằng secret lưu trong vault và có người chịu trách nhiệm bảo vệ.
8. Viết biên bản bàn giao theo mẫu ở mục 13.

**Tiêu chí đạt:** Có bằng chứng rằng (a) password bootstrap không còn dùng để đăng nhập, (b) account/admin email đã cập nhật, (c) anonymous không thể đọc artifact riêng, (d) CI dùng credential có quyền tối thiểu, và (e) đường truy cập quản trị có thể khôi phục khi IdP/CI gặp sự cố.

## 13. Mẫu biên bản cấu hình quản trị ban đầu

| Trường | Giá trị cần ghi |
|---|---|
| Môi trường và URL | `staging` / `https://nexus.example.internal/` (**ví dụ**) |
| Nexus version/edition | Số build và edition thực tế |
| Kiểu triển khai | Native / Docker / Kubernetes; vị trí `$data-dir` |
| Người thực hiện | Tên tài khoản hoặc nhóm được ủy quyền |
| Mật khẩu bootstrap đã được thay | **PASS/FAIL**, thời điểm; **không ghi giá trị mật khẩu** |
| Secret quản trị đã lưu | ID bản ghi vault/nhóm quản lý; **không ghi secret** |
| Email admin đã cập nhật | Địa chỉ liên hệ chính thức đã được duyệt |
| Anonymous Access | Disabled hoặc Enabled-with-restricted-role; kèm lý do |
| Kiểm thử anonymous | URL asset mẫu, HTTP status, thời gian kiểm thử |
| Kiểm thử admin đăng nhập lại | PASS/FAIL, đã xác minh đúng instance |
| CI/developer roles | User/role, repository và phạm vi quyền được duyệt |
| Kiểm thử Maven/npm/Docker | Client, endpoint, hành động và kết quả |
| Phương án khôi phục | Vault break-glass, backup và người chịu trách nhiệm |
| Người duyệt / ngày | Thông tin kiểm soát thay đổi |

### Checklist trước khi cho hệ thống phục vụ người dùng

- [ ] Đã truy cập đúng instance và lấy mật khẩu bootstrap từ đúng data directory.
- [ ] Đã đăng nhập `admin` và hoàn tất setup wizard.
- [ ] Đã thay mật khẩu mạnh, duy nhất; kiểm tra mật khẩu khởi tạo cũ bị từ chối.
- [ ] Đã lưu mật khẩu mới an toàn; không lộ trong terminal recording, Git, log hoặc biên bản.
- [ ] Đã cập nhật tên/email quản trị và kiểm tra kênh liên hệ có người nhận.
- [ ] Đã quyết định anonymous access; nếu bật phải giới hạn role và thử truy cập thật.
- [ ] Đã tạo và kiểm thử account vận hành riêng, account chỉ đọc và CI publish tối thiểu.
- [ ] Đã kiểm tra đường truy cập Maven/npm/Docker với các trạng thái đăng nhập khác nhau.
- [ ] Đã bảo vệ tài khoản `admin` như đường khôi phục, kèm kế hoạch backup/restore.
- [ ] Đã lập biên bản xác minh, người chịu trách nhiệm và thời điểm bàn giao.

## 14. Câu hỏi tự kiểm tra

1. Vì sao một máy Nexus mới có thể không chấp nhận `admin123`, và bạn nên tìm mật khẩu lần đầu ở đâu?
2. Container Nexus được tạo lại nhưng giữ nguyên volume `/nexus-data`. Có nên kỳ vọng xuất hiện mật khẩu admin mới không? Vì sao?
3. Vì sao đổi mật khẩu admin xong vẫn phải kiểm tra anonymous access?
4. Đổi First Name/Last Name của `admin` có đổi username khi đăng nhập không? Nếu muốn dùng username quản trị khác cho hoạt động thường ngày nên làm gì?
5. Tại sao không nên đặt tài khoản `admin` và password trong `settings.xml`, `.npmrc` hoặc job Docker push?
6. Cách phân biệt tình huống user không xác thực được với tình huống đã xác thực nhưng thiếu quyền upload Maven hosted?
7. Nếu mất mật khẩu admin và không còn admin thứ hai, nên làm gì trước khi áp dụng hướng dẫn sửa database?
8. Bạn sẽ kiểm thử thế nào để chắc chắn một package npm nội bộ không thể bị tải bằng quyền anonymous, trong khi CI đọc được qua token đã cấp?

## 15. Tài liệu chính thức để tra theo phiên bản

- [Install Self-Hosted Nexus Repository — Post Install Checklist](https://help.sonatype.com/en/install-nexus-repository.html): tài khoản `admin`, `admin.password`, đổi mật khẩu, anonymous, email, SMTP và backup.
- [Users](https://help.sonatype.com/en/users.html): tài khoản `admin`/`anonymous`, quản trị user, trạng thái active/disabled và vai trò.
- [Working with Your User Profile](https://help.sonatype.com/en/working-with-your-user-profile.html): thay tên, email, mật khẩu của tài khoản local.
- [Anonymous Access](https://help.sonatype.com/en/anonymous-access.html): đường dẫn UI mới/cũ, cấu hình và quyền của user anonymous.
- [Access Control](https://help.sonatype.com/en/access-control.html) và [Privileges](https://help.sonatype.com/en/privileges.html): nguyên tắc quyền tối thiểu, role/privilege cho repository và UI.
- [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html): realm/token và cách xác thực Docker client.
- [Authentication](https://help.sonatype.com/en/authentication.html) và [User Tokens](https://help.sonatype.com/en/user-tokens.html): các loại realm/token và phương pháp cấp quyền cho client.
- [Reset the Admin Password](https://help.sonatype.com/en/reset-the-admin-password.html): quy trình khôi phục khi mất quyền admin theo loại database.
- [Nexus Repository REST API Reference](https://help.sonatype.com/en/api-reference.html): API người dùng, đổi mật khẩu và anonymous; xác minh endpoint bằng Swagger trên instance.

**Ghi nhớ:** Ngay sau khi cài Nexus Repository, lấy mật khẩu khởi tạo từ **đúng `$data-dir/admin.password`**, đăng nhập bằng `admin`, **thay mật khẩu**, **đặt lại email quản trị**, **quyết định và kiểm thử anonymous access**, rồi cấp các tài khoản/role riêng cho quản trị thường ngày và CI/CD. Việc hoàn tất và xác minh các bước này là nền tảng để bảo vệ artifact Maven, npm và Docker trong toàn bộ chuỗi build và phát hành.
