# Kiểm tra các repository mặc định trước khi sử dụng Nexus Repository

> **Chương:** Quản trị ban đầu  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Ngữ cảnh:** Sonatype Nexus Repository quản lý và phân phối artifact trong chuỗi build/release, bao gồm hosted, proxy và group repository cho Maven, npm, Docker, cùng các yêu cầu về quyền truy cập, lưu giữ, CI/CD, sao lưu và xử lý sự cố.  
> **Thời điểm đối chiếu:** 30/11/2026. Tên repository có sẵn có thể thay đổi theo bản phát hành, cách triển khai hoặc cấu hình đã được khôi phục; **danh sách thực tế của instance** là nguồn xác nhận cuối cùng.

## 1. Mục tiêu bài học

Sau khi cài Nexus Repository và hoàn tất đăng nhập quản trị ban đầu, không nên ngay lập tức chuyển mọi build job sang Nexus. Cần biết repository nào đang tồn tại, format và type tương ứng, có truy cập được hay không, proxy lấy dữ liệu từ đâu, group trỏ tới những thành viên nào và quyền đọc/ghi đã phù hợp với chính sách nội bộ chưa.

Kết thúc bài, người học có thể:

1. Nhận diện các repository Maven và NuGet thường được tạo khi cài Nexus Repository 3 dạng một node.
2. Phân biệt **hosted**, **proxy**, **group**, cùng cách dùng từng repository cho dependency download và artifact publish.
3. Kiểm tra danh sách trong giao diện quản trị và lấy inventory bằng REST API chỉ đọc.
4. Đối chiếu các cấu hình trọng yếu: URL, trạng thái online, remote URL, group member và thứ tự, blob store, version/deployment policy.
5. Thực hiện một lượt smoke test an toàn trước khi cấu hình Maven, npm và Docker CI/CD, đồng thời nhận diện vấn đề về quyền truy cập, cache hoặc storage.

**Quy tắc:** “Có repository mặc định” không đồng nghĩa “repository đã phù hợp với production”. Các repository mẫu là điểm khởi đầu để kiểm tra và thiết kế quyền truy cập.

## 2. Những repository nào thường có sau khi cài?

Tài liệu [Repository Types](https://help.sonatype.com/en/repository-types.html) của Sonatype mô tả **bảy** repository được cấu hình sẵn cho một triển khai Nexus Repository thông thường:

| Tên | Format | Type | Mục đích |
|---|---|---|---|
| `maven-central` | `maven2` | **proxy** | Tải và lưu cache dependency từ Maven Central cho Maven/Gradle. |
| `maven-releases` | `maven2` | **hosted** | Lưu phiên bản release ổn định do tổ chức publish. |
| `maven-snapshots` | `maven2` | **hosted** | Lưu các phiên bản phát triển/SNAPSHOT của tổ chức. |
| `maven-public` | `maven2` | **group** | Một URL đọc kết hợp `maven-releases`, `maven-snapshots` và `maven-central`. |
| `nuget.org-proxy` | `nuget` | **proxy** | Truy cập NuGet Gallery qua Nexus. |
| `nuget-hosted` | `nuget` | **hosted** | Lưu package NuGet nội bộ. |
| `nuget-group` | `nuget` | **group** | Một điểm truy cập chung cho `nuget-hosted` và `nuget.org-proxy`. |

Đây là **danh mục kỳ vọng để đối chiếu**, không phải danh sách đảm bảo cho mọi hệ thống. Nếu instance được nâng cấp từ bản cũ, được khôi phục backup, dùng template riêng hoặc đã có người quản trị trước, danh sách và các giá trị cấu hình có thể khác.

### Ngoại lệ quan trọng: HA khởi tạo mới

Theo tài liệu [High Availability Deployment](https://help.sonatype.com/en/high-availability-deployment.html), khi Nexus Repository **được khởi tạo lần đầu với HA bật sẵn**, các repository mặc định và blob store mặc định **không được tạo tự động**. Vì vậy nếu bản HA mới có danh sách rỗng, chưa đủ căn cứ để kết luận cài đặt lỗi; cần kiểm tra topology và kế hoạch tạo repository/blob store cho HA.

Đối với một node được cài thông thường, các repository khởi tạo mặc định dùng file blob store tên **`default`**, nằm dưới data directory. Đây là lưu trữ nhị phân dùng chung được Sonatype mô tả trong [Storage Guide](https://help.sonatype.com/en/storage-guide.html). Đối với HA, không suy ra blob store `default` tồn tại khi mới cài.

### npm và Docker có mặc định không?

**Đừng mặc định rằng có `npm-hosted`, `npm-proxy`, `docker-hosted` hay `docker-proxy`.** Những tên này thường xuất hiện trong bài hướng dẫn hoặc môi trường đã cấu hình nhưng **không nằm trong bảy repository mặc định** kể trên. Nếu tổ chức sẽ triển khai registry npm hoặc Docker, hãy ghi chúng vào danh sách **repository cần thiết kế/tạo sau**; không lấy một ví dụ blog để khẳng định chúng đã có trên instance.

## 3. Hiểu type trước khi kiểm tra

```mermaid
flowchart LR
  C["Developer / CI / CD"] -->|"GET dependency"| G["maven-public\n(group)"]
  G --> H1["maven-releases\n(hosted)"]
  G --> H2["maven-snapshots\n(hosted)"]
  G --> P["maven-central\n(proxy)"]
  P -->|"Cache miss"| U["Maven Central\n(upstream)"]
  CI["Pipeline publish"] -->|"Deploy release"| H1
  CI -->|"Deploy SNAPSHOT"| H2
```

| Type | Lưu trữ gì? | Thao tác build điển hình | Cần chú ý |
|---|---|---|---|
| **Hosted** | Artifact do tổ chức upload; Nexus là nơi lưu được quản lý | Publish `com.example:service:1.2.0` hoặc `1.3.0-SNAPSHOT` | Quyền `add`/`edit`, deployment policy, retention, backup |
| **Proxy** | Bản sao/cache của dependency lấy từ upstream | Download JUnit từ Maven Central qua Nexus | Remote URL, TLS, cache age, proxy connectivity, quota/độ tin cậy upstream |
| **Group** | Ghép kết quả từ nhiều hosted/proxy thành một endpoint; bản thân group không phải bản sao thứ hai của mọi artifact | Maven/Gradle resolve qua một URL `maven-public` | Thành viên và thứ tự tra cứu; quyền đọc; không nhầm group với đích deploy Maven |

Nexus lần lượt tìm trong các **group member** theo thứ tự cấu hình và lấy kết quả phù hợp đầu tiên. Sonatype khuyến nghị **hosted đặt trước proxy** để ưu tiên artifact nội bộ và giảm truy vấn ra remote. Nếu một tọa độ Maven tồn tại ở nhiều member với nội dung khác nhau, thứ tự có thể thay đổi file mà client nhận được; cần xử lý xung đột namespace và kiểm soát quyền publish.

Ví dụ: build sử dụng thư viện `org.junit.jupiter:junit-jupiter-api` từ Maven Central qua `maven-public`. Khi build của chính tổ chức phát hành `com.acme:billing:2.4.0`, việc **publish** phải tới hosted `maven-releases`; pipeline development với `com.acme:billing:2.5.0-SNAPSHOT` tới `maven-snapshots`. Group `maven-public` chủ yếu dùng để **resolve/download**, không dùng thay đích deploy Maven.

## 4. Chuẩn bị phiên kiểm tra trên instance

Trước khi mở Settings, ghi lại bốn thông tin sau:

- **Địa chỉ và phạm vi môi trường**: ví dụ `https://nexus.example.internal` của **dev/staging**, **production** hay **HA**; đừng để lẫn endpoint của hai môi trường.
- **Version và edition**: xem trong giao diện hoặc mục thông tin hệ thống; các tab/khả năng có thể khác nhau theo phiên bản và entitlement.
- **Quyền tài khoản**: để xem hết cấu hình cần tài khoản quản trị hoặc vai trò quản trị repository phù hợp; tài khoản developer có thể chỉ thấy repository mà họ được phép `browse`.
- **Trạng thái sau cài đặt**: wizard ban đầu đã đổi mật khẩu `admin` và xác định chính sách anonymous access hay chưa? Những bước này ảnh hưởng trực tiếp đến kiểm thử repository.

Trong tài liệu này, các thao tác kiểm tra chỉ **đọc**. Không thử `DELETE` repository, thay đổi thứ tự group, bật anonymous hoặc sửa deployment policy trên production khi chưa có kế hoạch thay đổi.

## 5. Kiểm tra repository qua giao diện web

### Bước 1 — Mở danh sách quản trị

1. Đăng nhập bằng tài khoản có quyền phù hợp.
2. Vào **Settings → Repository → Repositories** ở giao diện Classic hoặc **Settings → Repositories** ở Nexus One UI; tên nhóm Settings có thể khác giữa phiên bản.
3. Ghi lại danh sách **Name, Format, Type, Status, URL, Blob Store**; chú ý cả thông tin **Size**, **Health Check** nếu có.
4. Đếm các repository theo **format/type**, đối chiếu với bảng ở mục 2; nếu thiếu, khoanh vùng nguyên nhân (HA mới, quyền, cài đặt tùy biến, được xóa trước đó).
5. Dùng nút xem chi tiết từng repository; **không lưu/chỉnh sửa** nếu đang kiểm tra hiện trạng.

Các cột được mô tả tại [Repository Management](https://help.sonatype.com/en/repository-management.html). **Size** trên màn hình là ước lượng tổng bytes artifact từ database, không bao gồm toàn bộ file index/metadata; có độ trễ cập nhật và **không thay thế** kiểm tra dung lượng blob store thực tế.

### Bước 2 — Xác nhận từng repository có đúng format/type

Trên mỗi hàng, kiểm tra:

| Repository | Điều cần xác minh |
|---|---|
| `maven-central` | Format `maven2`, type `proxy`, status hợp lý, remote URL là Maven Central được phê duyệt |
| `maven-releases` | Format `maven2`, type `hosted`, version policy **Release**, không cho sửa release ngoài chính sách |
| `maven-snapshots` | Format `maven2`, type `hosted`, version policy **Snapshot**, áp dụng retention và quyền publish riêng |
| `maven-public` | Format `maven2`, type `group`, có đủ member dự kiến, hosted trước proxy |
| `nuget.org-proxy` | Format `nuget`, type `proxy`, remote URL/phiên bản giao thức phù hợp client thực tế |
| `nuget-hosted` | Format `nuget`, type `hosted`, quyền publish giới hạn theo đội |
| `nuget-group` | Format `nuget`, type `group`, có `nuget-hosted` và `nuget.org-proxy` theo nhu cầu |

Nếu repository có tên khớp nhưng type khác, **không coi là đạt**. Chỉ đổi tên một repository không làm nó trở thành proxy hoặc hosted; tên có thể do người quản trị tự đặt.

### Bước 3 — Kiểm tra trạng thái online và kết nối remote

Sonatype phân biệt trạng thái **Online/Offline** ở hosted/group và nhiều trạng thái proxy:

| Trạng thái proxy thường gặp | Diễn giải khi kiểm tra |
|---|---|
| **Online – Uninitialized** | Proxy mới tạo, chưa khởi tạo kết nối. |
| **Online – Ready to Connect** | Sẵn sàng kết nối nhưng chưa có xác nhận kết nối thành công. |
| **Online – Remote Available** | Đã có kết nối/response thành công với upstream. |
| **Online – Remote Manually Blocked** | Người quản trị chủ động cấu hình chặn kết nối tới upstream. |
| **Online – Remote Auto Blocked / Unavailable** | Nexus phát hiện vấn đề với remote, có thể tạm ngừng truy cập để bảo vệ hệ thống. |
| **Offline** | Repository bị đặt offline, không khả dụng cho client. |

**Không suy luận “Online” tức luôn tải được dependency.** Proxy có thể bị chặn, upstream lỗi, thiếu proxy credentials, lỗi DNS/TLS hoặc cache đã cũ. Kiểm tra thông báo trạng thái, log và phép tải artifact có kiểm soát ở mục 7.

Với proxy, xem **Remote Storage**; riêng Maven Central, tài liệu Maven Repositories đưa URL ví dụ `https://repo1.maven.org/maven2/`. Có các host hợp lệ khác của Maven Central; xác minh host hiện được Sonatype/công ty phê duyệt, TLS và kết nối mạng, tránh tự chỉnh URL theo thói quen. Cache age và chính sách negative cache có thể khiến kết quả kiểm tra khác với upstream ở cùng thời điểm.

### Bước 4 — Kiểm tra group member và thứ tự ưu tiên

Mở `maven-public` và quan sát **Group → Member Repositories**:

```text
maven-public (group; maven2)
    ├── maven-releases  (hosted)
    ├── maven-snapshots (hosted)
    └── maven-central   (proxy)
```

Tên và thứ tự trên là ví dụ minh họa cấu hình hợp lý; hãy **ghi lại thứ tự thực tế** thay vì coi nó là giá trị bất biến. Đảm bảo:

- Tất cả member cần thiết xuất hiện **đúng một lần** theo kiến trúc đã định.
- Thành viên có **cùng format** tương thích với group.
- **Hosted trước proxy** khi phù hợp; nếu package cùng tên xuất hiện ở nhiều member, ưu tiên của group có thể ảnh hưởng nội dung build nhận được.
- Không đưa một proxy truy cập registry không được tổ chức cho phép vào group chung.
- Quyền client được cấp tại **group URL** và/hoặc repository thành viên theo trường hợp sử dụng.

Theo Sonatype, quyền cấp trên group sẽ áp dụng cho các member **khi request đi qua group**; request đi thẳng vào URL của từng member vẫn cần quyền tương ứng. Vì vậy kiểm thử thành công với `maven-public` **không chứng minh** tài khoản có thể đọc trực tiếp `maven-releases`.

Mở `nuget-group`, xác minh thành viên `nuget-hosted` và `nuget.org-proxy` theo định hướng tổ chức. Nếu công ty không dùng NuGet, ghi lại lý do giữ/khóa truy cập; **không xóa tự động** các repository mẫu.

### Bước 5 — Kiểm tra hosted release/snapshot và blob store

Các thông số quyết định việc CI publish an toàn:

| Thiết lập | Tại sao phải kiểm tra |
|---|---|
| **Online** | Hosted tắt không thể phục vụ publish/download bình thường. |
| **Blob Store** | Xác nhận binaries ghi tới nơi có đủ dung lượng, backup và quyền truy cập. |
| **Strict Content Type Validation** | Kiểm tra MIME của file theo format, nhưng không phải kiểm tra malware hoặc package provenance. |
| **Version Policy** với Maven | Release/Snapshot/Mixed ảnh hưởng loại version được nhận. |
| **Deployment Policy** | “Disable redeploy” ngăn ghi đè cùng component; “Allow redeploy” cho phép theo điều kiện; “Read-only” cấm deploy. |
| **Cleanup Policy** | Quyết định version cũ có thể bị dọn; cần phù hợp với yêu cầu rollback/lưu giữ. |

Ví dụ thiết kế nội bộ thường đặt `maven-releases` theo hướng **không redeploy release**, còn `maven-snapshots` có quy trình dọn phiên bản thử nghiệm cũ. **Không áp dụng chính sách dọn hàng loạt** trước khi phân loại artifact đang phục vụ production hoặc rollback. Nếu giao diện hiển thị blob store `default`, nhớ rằng đó có thể là thư mục trong data directory; kế hoạch vận hành phải tính dung lượng và backup tương ứng.

## 6. Dùng REST API để lưu inventory mà không đổi cấu hình

Nexus Repository cung cấp endpoint liệt kê:

- `GET /service/rest/v1/repositories`: danh sách repository mà **người gọi có quyền browse**; cung cấp tên, format, type, URL và thông tin cơ bản.
- `GET /service/rest/v1/repositories/{repositoryName}`: thông tin cơ bản cho một repository.
- `GET /service/rest/v1/repositorySettings`: nhiều chi tiết cấu hình hơn, phụ thuộc quyền truy cập.
- `GET /service/rest/v1/repositories/{format}/{type}/{repositoryName}`: thông tin chi tiết theo format/type, trong đó group thường có danh sách member và proxy có remote URL.

Đối chiếu API đã được cài trên instance bằng **Nexus One UI → API** hoặc **Classic → Settings → System → API**; đường dẫn Swagger JSON cũng có tại `/service/rest/swagger.json`. Endpoint GET sử dụng để kiểm tra sẽ không chủ động cập nhật configuration.

### 6.1. Lấy danh sách tên, format, type và URL

Đoạn ví dụ dùng Bash, `curl` và `jq`, giả sử đã đặt:

- `NEXUS_URL`, ví dụ `https://nexus.example.internal`, **không** có dấu `/` cuối.
- `NEXUS_NETRC` trỏ tới một file `.netrc` được cấp từ kho bí mật/quy trình bảo mật của tổ chức; entry tương ứng host Nexus, file có quyền đọc hạn chế (chẳng hạn `chmod 600` trên Unix).
- Tài khoản có quyền **browse** các repository cần kiểm tra. **Không nhập password literal** vào câu lệnh lưu trong Git hoặc CI logs.

```bash
# Ví dụ giả định NEXUS_URL và NEXUS_NETRC đã được thiết lập an toàn.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  -H 'Accept: application/json' \
  "$NEXUS_URL/service/rest/v1/repositories" |
jq -r '.[] | [.name, .format, .type, .url] | @tsv'
```

Ví dụ output mô phỏng (không phải kết quả thật của môi trường):

```text
maven-central      maven2  proxy   https://nexus.example.internal/repository/maven-central
maven-releases     maven2  hosted  https://nexus.example.internal/repository/maven-releases
maven-snapshots    maven2  hosted  https://nexus.example.internal/repository/maven-snapshots
maven-public       maven2  group   https://nexus.example.internal/repository/maven-public
nuget.org-proxy    nuget   proxy   https://nexus.example.internal/repository/nuget.org-proxy
nuget-hosted       nuget   hosted  https://nexus.example.internal/repository/nuget-hosted
nuget-group        nuget   group   https://nexus.example.internal/repository/nuget-group
```

**Lưu ý khi đối chiếu:** API liệt kê bị **lọc theo quyền của người gọi**. Nếu trả về bốn repo, chưa thể kết luận server chỉ có bốn repo; cần xác minh bằng tài khoản quản trị hoặc quyền inventory được giao. API cũng không bắt buộc trả về đúng thứ tự chữ cái, nên hãy **so sánh tập hợp** chứ không so sánh thứ tự dòng.

### 6.2. Kiểm tra riêng proxy, hosted và group

```bash
# Xem cấu hình Maven group; field thực tế phụ thuộc Nexus version.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  "$NEXUS_URL/service/rest/v1/repositories/maven/group/maven-public" |
jq '{name, online, group, storage}'

# Xem Maven Central proxy, gồm remote URL và cache policy nếu API trả về.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  "$NEXUS_URL/service/rest/v1/repositories/maven/proxy/maven-central" |
jq '{name, online, proxy, negativeCache, storage, maven}'

# Xem Maven release hosted, gồm quy tắc lưu trữ và Maven policy.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  "$NEXUS_URL/service/rest/v1/repositories/maven/hosted/maven-releases" |
jq '{name, online, storage, cleanup, maven}'
```

Một phản hồi group thường có cấu trúc `group.memberNames`; proxy thường có `proxy.remoteUrl`, `proxy.contentMaxAge` hoặc `proxy.metadataMaxAge`; hosted thường có `storage.writePolicy`. **Đừng viết script lỗi nếu field không có**: xem schema Swagger của bản thực tế, kiểm tra field trước khi sử dụng. `jq` trong ví dụ hiển thị `null` cho field thiếu; `null` **không** mặc nhiên có nghĩa cấu hình sai.

### 6.3. Mẫu kiểm kê phục vụ bàn giao

Đối với mỗi repository, lưu ít nhất:

```text
Ngày/giờ kiểm tra (timezone): _________________________
Environment / Nexus URL: _____________________________
Nexus version / edition / topology: ___________________
Repository name: _____________________________________
Format / type: _______________________________________
Status (online / proxy remote): _______________________
Client URL: __________________________________________
Blob store: __________________________________________
Proxy remote URL + cache policy (nếu có): ______________
Group members theo thứ tự (nếu có): ____________________
Maven version/layout policy (nếu có): __________________
Hosted deployment policy (nếu có): ____________________
Cleanup/retention và yêu cầu rollback: _________________
Role có browse/read: __________________________________
Role có add/edit/delete: ______________________________
Smoke test: HTTP status / artifact / thời gian: _______
Sai lệch so với cấu hình mong đợi: ____________________
Người xử lý / hạn hoàn thành: _________________________
```

Cảnh báo khi ghi bằng chứng: API cấu hình chi tiết có thể chứa thông tin nhạy cảm về URL, realm hoặc cấu hình upstream. Không đính kèm JSON thô chứa credentials vào ticket công khai; chỉ lưu các field đã được rà soát.

## 7. Smoke test trước khi cho CI/CD sử dụng

Một smoke test tốt cần kiểm tra được **đường download thật**, **quyền truy cập** và sự nhất quán của group. Phải dùng endpoint công khai, artifact cụ thể đã biết; kiểm thử **GET** có thể làm proxy tải và **cache** artifact khi chưa có, vì vậy nó không hoàn toàn “không phát sinh thay đổi dữ liệu”. Thực hiện trước trên môi trường dev/staging hoặc trong phạm vi đã cho phép.

### 7.1. Thử đọc artifact Maven Central qua group

Ví dụ artifact JUnit `junit:junit:4.13.2`, file POM:

```bash
curl --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  -o /dev/null \
  -w 'HTTP=%{http_code} bytes=%{size_download} time=%{time_total}s\n' \
  "$NEXUS_URL/repository/maven-public/junit/junit/4.13.2/junit-4.13.2.pom"
```

Nếu được 200 và bytes > 0, đường đọc qua group tới Maven Central đã phục vụ artifact đó. Chạy lại một lần để so sánh thời gian response của cache nóng nếu chính sách cho phép. **Không kết luận mọi Maven dependency đều hoạt động** chỉ từ một artifact; các package khác có thể cần upstream khác, quyền khác hoặc gặp negative cache.

### 7.2. Thử bằng tài khoản có quyền tối thiểu

Thử ba danh tính ở mức phù hợp với môi trường:

| Danh tính | Đối với `maven-public` | Đối với `maven-releases` / `maven-snapshots` |
|---|---|---|
| Read-only build user | Có thể đọc dependency qua group | Chỉ được đọc trực tiếp nếu vai trò cho phép |
| Publisher CI | Được resolve dependency theo yêu cầu | Được `add` vào hosted đã chỉ định; `edit` chỉ khi quy trình cho phép redeploy |
| Không xác thực (anonymous) | Chỉ được đọc nếu hệ thống cố ý bật anonymous và role cấp quyền | Không được upload; không được xem private artifact nếu không có quyền |

**401** thường chỉ ra chưa được xác thực hoặc cơ chế xác thực không phù hợp; **403** thường chỉ ra danh tính đã bị từ chối thao tác; **404** có thể do artifact không tồn tại, sai repo/path, upstream không có, quyền/bảo mật hoặc cache negative; **5xx/502/503** gợi ý lỗi server/proxy/upstream/backend. Kiểm tra response và log trước khi sửa repository.

Theo [Anonymous Access](https://help.sonatype.com/en/anonymous-access.html), vai trò mặc định `nx-anonymous` có quyền **browse/read trên mọi repository** nếu global anonymous access được bật. Sonatype khuyến nghị **tắt anonymous trong production** khi không cần; khi cần thì dùng vai trò tùy chỉnh giới hạn repository được đọc. Trạng thái bật/tắt anonymous là cấu hình toàn cục, không thể kết luận chỉ từ một URL trả 401.

### 7.3. Kiểm tra publish theo môi trường phù hợp

**Không dùng production làm nơi “test write” ngẫu nhiên.** Để xác minh upload, dùng repository thử nghiệm riêng hoặc phiên bản thử đúng namespace/định dạng được đội vận hành cho phép, đảm bảo:

- Maven release publish vào `maven-releases`; SNAPSHOT vào `maven-snapshots`.
- Tài khoản CI chỉ có quyền ghi cần thiết tới hosted đó, không có quyền xóa hoặc quản trị cả instance.
- Pipeline cấu hình `distributionManagement` hoặc deployment plugin chính xác, credentials không nằm trong `pom.xml`/log.
- Kiểm tra response khi deploy trùng version theo chính sách “Disable redeploy”, hiểu **409 Conflict** hoặc lỗi tương đương là tình trạng cần phân tích, không mặc định do thiếu CPU.
- Với các repo/npm/Docker tạo mới, kiểm thử bằng client đúng giao thức và quyền phù hợp. Docker có cơ chế registry connector, realm/token và URL khác Maven; không lấy kết quả Maven để chứng minh Docker đã hoạt động.

Smoke test read đúng không chứng minh quyền upload hợp lệ; phải kiểm tra riêng theo từng vai trò và chỉ thực hiện ghi khi được phép.

## 8. Checklist kiểm tra trước khi đưa vào sản xuất

| Kiểm tra | Tiêu chí đạt | Khi chưa đạt |
|---|---|---|
| Inventory | Có danh sách name/format/type/URL; đánh dấu khác biệt với baseline | Kiểm tra quyền API/UI, bản HA hoặc cấu hình đã thay đổi |
| Maven defaults | `maven-central` proxy, `maven-releases` / `maven-snapshots` hosted và `maven-public` group hoạt động theo nhu cầu | Xác minh từng repo và members; thiết kế tạo mới nếu chưa có |
| NuGet defaults | Có hoặc có quyết định rõ vì sao không dùng; không mở quyền rộng vô tình | Kiểm tra nhu cầu .NET, repo NuGet hiện tại và role |
| Proxy | Remote URL HTTPS đúng, TLS/DNS hoạt động, cache policy hợp lý | Xem status, logs, upstream, proxy/network |
| Group | Members đúng; thứ tự được duyệt; hosted trước proxy nếu thích hợp | Ghi nhận sai lệch, đề xuất thay đổi có kiểm thử |
| Hosted | Version policy, redeploy policy, cleanup và backup phù hợp release/rollback | Thiết kế quy tắc publish và retention |
| Blob store | Biết backend, capacity, backup, trường hợp HA và giới hạn độ trễ | Đối chiếu Data/Blob Store với sơ đồ hạ tầng |
| Security | Mật khẩu admin đã thay; anonymous theo chính sách; roles tối thiểu | Hoàn tất bước bảo mật trước khi cấp CI credentials |
| Client smoke test | GET artifact qua group thành công; log/HTTP status được lưu | Phân tích quyền, URL, proxy, cache |
| CI/CD | URL đọc và URL publish được phân biệt, có phương án npm/Docker khi cần | Cập nhật cấu hình build và runbook |

**Tiêu chí chấp nhận:** có **bảng đối chiếu thực tế**, lý do của mọi khác biệt với cấu hình mặc định, và bằng chứng ít nhất một đường download hợp lệ. Khi chưa có repository mặc định trong HA mới, tiêu chí đạt là **biết rõ cần tạo những repository nào**, không phải ép hệ thống phải giống bản một node.

## 9. Ví dụ quyết định sau lượt kiểm tra

Giả sử tổ chức có 12 dự án Java, 6 dự án Node.js và 5 dịch vụ Docker:

- Danh sách API cho thấy đủ **bảy repository Maven/NuGet mặc định**; `maven-public` dùng được qua HTTPS.
- `maven-releases` và `maven-snapshots` đang dùng blob store `default` trên ổ có ít dung lượng còn trống.
- Anonymous access vẫn bật và `nx-anonymous` có read/browse toàn bộ repository; release nội bộ cần bảo vệ.
- Chưa có npm hoặc Docker repo nhưng pipeline dự kiến chuyển sang Nexus trong tháng tới.

Quyết định quản trị hợp lý:

1. **Ghi lại baseline** gồm URL, status, remote URL, member list và số liệu dung lượng. Không phá bỏ repository mẫu đang được build dùng.
2. **Xử lý quyền truy cập** theo yêu cầu bảo vệ release nội bộ; tách build reader, publish CI và administrator; tắt hoặc giới hạn anonymous theo quy trình.
3. **Đánh giá blob store** và phương án retention/backup trước khi số lượng image Docker tăng mạnh.
4. **Thiết kế riêng npm-hosted, npm-proxy, npm-group** và **Docker hosted/proxy/group** theo nhu cầu, cổng/connector, TLS, authentication, cleanup và khả năng restore. Không suy luận các repo này có sẵn.
5. **Thử Maven read** qua group và thử publish riêng trên repository test. Sau đó mới cập nhật `settings.xml`, `.npmrc` hoặc thông tin registry Docker trong CI.

Ví dụ này minh họa quyết định dựa trên **bằng chứng kiểm tra**, không phải phản ánh cấu hình của instance cụ thể nào.

## 10. Các vấn đề thường gặp và cách khoanh vùng

| Dấu hiệu | Khả năng gây ra | Kiểm tra hợp lý trước tiên |
|---|---|---|
| Danh sách Repositories rỗng trên HA mới | HA không tự tạo defaults khi khởi tạo | Xác nhận topology; thiết kế repo/blob store theo HA |
| API list ít repository hơn UI admin | Tài khoản API không đủ `browse` privilege | So quyền role của tài khoản đọc |
| `maven-public` trả 404 nhưng `maven-central` có thể tải dependency | Group thiếu member hoặc thứ tự/permissions/sai path | Kiểm tra member list, quyền và URL artifact |
| `maven-central` không lấy dependency mới | Remote unreachable, auto-block, proxy URL/TLS, cache | Xem trạng thái proxy, logs, request upstream |
| Release Maven bị từ chối upload | Trỏ nhầm `maven-public`, thiếu `add`, release policy hoặc redeploy conflict | Xem `distributionManagement`, role, deployment policy |
| Snapshot Maven đi vào release | Maven version policy hoặc đích publish sai | Kiểm tra `-SNAPSHOT` và `snapshotRepository` |
| Repo tên đúng nhưng type/format khác mong đợi | Cấu hình tùy biến hoặc đặt tên không phản ánh type | Kiểm tra chi tiết repo, không dựa vào tên |
| URL qua reverse proxy sai host hoặc schema | Base URL/proxy forwarding không nhất quán | Đối chiếu URL trên UI với URL client sử dụng |
| HTTP 401/403 khi browse | Anonymous bị chặn hoặc role thiếu read/browse | Thử tài khoản phù hợp; không tự bật anonymous |
| Docker/npm không thấy trong danh sách | Chưa được cấu hình | Tạo kế hoạch repository riêng theo format |
| Dung lượng báo trên Repositories thấp hơn disk thực | Size không gồm metadata/index, deleted blobs còn chiếm chỗ | So với Blob Stores và filesystem; kiểm tra cleanup/compact |
| Group trả dependency ngoài ý muốn | Member order hoặc namespace collision | Kiểm tra thứ tự hosted/proxy, tên package và bản nội bộ |

## 11. Câu hỏi luyện tập

1. Hãy liệt kê bốn Maven repository thường thấy trên bản Nexus Repository một node mới cài. Repo nào là proxy, hosted và group?
2. `maven-public` có ba member nhưng artifact lại tồn tại cả ở hosted nội bộ và proxy. Điều gì quyết định phiên bản được trả về?
3. Vì sao không nên dùng `maven-public` như đích mặc định cho `mvn deploy`?
4. Một instance HA mới không có repository hay blob store mặc định. Đây có nhất thiết là lỗi cài đặt không?
5. Vì sao không thể kết luận máy không có `nuget-hosted` chỉ dựa vào `GET /service/rest/v1/repositories` của một tài khoản read-only?
6. Một build nhận 401 khi gọi Maven proxy. Cần kiểm tra những gì trước khi bật global anonymous access?
7. `maven-releases` đang cho phép redeploy cùng version. Điều này ảnh hưởng khả năng tái lập build và audit ra sao?
8. Vì sao thay đổi `Remote Storage` của một proxy cần được xem xét cẩn thận khi đã có cache?
9. Sau khi download JUnit qua `maven-public` trả 200, vì sao chưa thể khẳng định publishing release và Docker pull đều hoạt động?
10. Hãy lập mẫu inventory cho Maven group: tên, format, type, status, URL, blob store, members theo thứ tự, quyền role và kết quả smoke test.

## 12. Tài liệu chính thức

Các liên kết dưới đây là nguồn kiểm tra khi triển khai; tài liệu và tên mục giao diện có thể được Sonatype cập nhật theo phiên bản:

1. [Repository Types](https://help.sonatype.com/en/repository-types.html) — các repository Maven/NuGet được cấu hình sẵn, hosted/proxy/group và hành vi group.
2. [Repository Management](https://help.sonatype.com/en/repository-management.html) — danh sách, trường status, URL, blob store và quyền quản trị.
3. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — online, remote storage, group order, Maven policies, cleanup/deployment.
4. [Repositories API](https://help.sonatype.com/en/repositories-api.html) và [API Reference](https://help.sonatype.com/en/api-reference.html) — liệt kê, lấy thông số, schema và permission của API.
5. [Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — Maven Central proxy, releases/snapshots hosted, group `maven-public` và cách tích hợp build.
6. [Storage Guide](https://help.sonatype.com/en/storage-guide.html) — blob store mặc định và quan hệ repository ↔ blob store.
7. [High Availability Deployment](https://help.sonatype.com/en/high-availability-deployment.html) — trường hợp HA mới không tự tạo default repository/blob store.
8. [Anonymous Access](https://help.sonatype.com/en/anonymous-access.html), [Access Control](https://help.sonatype.com/en/access-control.html) và [Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html) — vai trò, quyền và bảo mật giai đoạn đầu.
9. [Browsing Repositories](https://help.sonatype.com/en/browsing-repositories.html) — duyệt nội dung theo danh tính/privilege.

> **Kết quả cần có trước khi sử dụng Nexus trong CI/CD:** xác minh **các repository hiện có**, biết **URL nào dành cho đọc** và **URL nào dành cho publish**, kiểm tra **quyền và blob store**, rồi lưu **inventory + smoke test** làm mốc vận hành ban đầu.
