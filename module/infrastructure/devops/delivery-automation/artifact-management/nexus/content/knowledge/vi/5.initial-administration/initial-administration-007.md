# Kiểm chứng tải lên và tải xuống một artifact đầu tiên trong Nexus Repository

## 1. Mục tiêu và phạm vi bài thực hành

Sau khi triển khai **Sonatype Nexus Repository**, việc truy cập được giao diện quản trị hay tạo thành công repository chưa đủ chứng minh hệ thống đã sẵn sàng phục vụ chuỗi build và phát hành. Cần xác minh toàn bộ đường đi của một artifact: **tạo ở client → tải lên hosted repository → lưu trong Nexus → tải về → đối chiếu nội dung**.

Bài này dùng một **Raw hosted repository** trong Nexus Repository 3 (NXRM3) làm môi trường kiểm thử. Raw cho phép gửi một tệp bất kỳ bằng HTTP PUT và nhận lại qua HTTP GET, nên có thể xác minh hạ tầng, quyền và lưu trữ trước khi thiết lập Maven, npm hoặc Docker registry. Các ví dụ theo định dạng gói chuyên dụng được trình bày ở phần sau.

**Định nghĩa hoàn thành:**

1. Repository `raw-first-artifact` tồn tại, có định dạng `raw` và loại `hosted`.
2. Tài khoản thử nghiệm có quyền upload/download tại repository này.
3. Upload tệp đầu tiên trả HTTP **2xx** và công cụ gửi kết thúc thành công.
4. Download cùng artifact trả HTTP **200**, tệp tải xuống tồn tại và có **SHA-256 trùng tệp nguồn**.
5. Xác định được bằng chứng trong Nexus Browse và có thể phân biệt lỗi URL, quyền, chính sách ghi hoặc kết nối.

Các hostname, user và repository trong bài chỉ là giá trị minh họa; hãy thay theo môi trường được phép thử. Nếu instance có context path tùy chỉnh, base URL phải bao gồm đúng context path đó.

## 2. Luồng dữ liệu cần xác minh

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / CI
    participant N as Nexus Repository
    participant B as Blob store
    C->>N: PUT /repository/raw-first-artifact/.../hello.txt
    N->>N: Kiểm tra xác thực, quyền và policy
    N->>B: Lưu dữ liệu asset
    N-->>C: HTTP 2xx
    C->>N: GET cùng URL asset
    N->>N: Kiểm tra quyền đọc
    N->>B: Đọc dữ liệu asset
    N-->>C: HTTP 200 + byte của file
    C->>C: So sánh SHA-256 và nội dung
```

Upload kiểm tra **đường ghi**; download kiểm tra **đường đọc**; so sánh checksum kiểm tra **tính toàn vẹn**. Thiếu một trong ba phép thử sẽ khiến kết luận “artifact hoạt động” chưa đầy đủ.

| Thành phần | Giá trị minh họa | Công dụng |
|---|---|---|
| Nexus base URL | `https://nexus.example.com` | Máy chủ Nexus truy cập qua HTTPS |
| Repository đích | `raw-first-artifact` | Raw hosted nhận tệp do tổ chức phát hành |
| User thử nghiệm | `lab-uploader` | Tài khoản hạn chế quyền trên repository đích |
| Tệp nguồn | `hello-nexus-1.0.0.txt` | Artifact đầu tiên để kiểm thử |
| Path trong repository | `lab/hello-nexus/1.0.0/hello-nexus-1.0.0.txt` | Đường dẫn logic của asset |
| URL đầy đủ | `https://nexus.example.com/repository/raw-first-artifact/lab/hello-nexus/1.0.0/hello-nexus-1.0.0.txt` | Đích PUT và nguồn GET |

Đối với Raw, mỗi tệp thường là một component riêng; cách đặt thư mục và phiên bản ở đây là quy ước của bài lab, không phải metadata Maven hay npm tự sinh.

## 3. Chuẩn bị Nexus và tài khoản thử nghiệm

### 3.1. Điều kiện tiên quyết

- Có instance Nexus Repository 3 đang chạy, URL ổn định và truy cập được từ máy client.
- Có tài khoản quản trị dùng để tạo repository, role và user; có blob store hoạt động với dung lượng còn trống.
- Máy thử nghiệm có `curl` và công cụ tính SHA-256: `sha256sum` hoặc `shasum -a 256` (macOS); Windows PowerShell có `Get-FileHash`.
- Sử dụng HTTPS với chứng thư được client tin cậy. Không thêm `-k` để bỏ kiểm tra TLS khi trao đổi credential thật.
- Tách account upload thử nghiệm khỏi account quản trị để kiểm tra đúng phạm vi phân quyền.

Các lệnh chính dưới đây dành cho **Bash** trên Linux, macOS hoặc Git Bash/WSL. Trên PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`; khi muốn dùng cú pháp `curl` như bài, hãy gọi `curl.exe` và thay các lệnh khai báo biến theo cú pháp PowerShell.

### 3.2. Tạo hosted Raw repository

Trong giao diện quản trị Nexus, mở khu vực **Repositories** (vị trí menu khác nhau giữa Classic UI, Nexus One UI và các release):

1. Chọn **Create repository**, sau đó chọn **raw (hosted)**.
2. Đặt **Name** là `raw-first-artifact`.
3. Đảm bảo repository **Online**.
4. Chọn blob store thích hợp, ví dụ `default` cho môi trường lab.
5. Chọn **Deployment policy**. Đối với lab, một chính sách không cho redeploy giúp tập thói quen phát hành theo phiên bản bất biến; khi chạy lại hãy dùng version/path mới.
6. Lưu, mở lại repository để xác nhận **format = raw**, **type = hosted**, tên và blob store chính xác.

Không chọn `raw (proxy)` hay `raw (group)` làm đích upload. Proxy cache dữ liệu upstream và group tổng hợp kho; thực hành ghi artifact đầu tiên phải hướng vào hosted.

### 3.3. Cấp quyền tối thiểu

Tạo user `lab-uploader` hoặc một service account tương đương, gắn role có quyền cho đúng repository:

| Hoạt động | Privilege tham khảo ở NXRM3 | Ghi chú |
|---|---|---|
| HTTP PUT tạo asset mới | `nx-repository-view-raw-raw-first-artifact-add` | Cho phép thêm nội dung mới |
| HTTP GET tải asset | `nx-repository-view-raw-raw-first-artifact-read` | Quyền đọc nội dung |
| Duyệt nội dung trong UI | `nx-repository-view-raw-raw-first-artifact-browse` | Giúp tìm asset trong Browse |
| Ghi đè file đã tồn tại (nếu policy cho phép) | `nx-repository-view-raw-raw-first-artifact-edit` | Không cần cấp nếu không thực hành redeploy |
| Upload bằng giao diện | `nx-component-upload` cùng quyền `edit`/repository theo yêu cầu UI | Khác việc PUT trực tiếp tới repository |

Theo Sonatype, HTTP PUT vào path mới cần privilege `add` đúng repository; một số hệ sinh thái cần thêm `edit` khi cập nhật metadata. **UI component upload** có yêu cầu quyền riêng là `nx-component-upload` và `edit`. Để bài lab kiểm chứng cả đường đọc, cấp `read` và quyền Browse nếu cần. Tránh sử dụng `nx-admin` để giải quyết lỗi upload đơn lẻ.

Tham khảo: [Uploading Components](https://help.sonatype.com/en/uploading-components.html) và [Upload báo lỗi Not authorized for requested path](https://support.sonatype.com/hc/en-us/articles/360054967054-User-with-Add-privilege-Encounters-Not-authorized-for-requested-path-when-Attempting-to-Upload-to-a-Repository).

## 4. Tạo artifact và lưu checksum gốc

Mở Bash trên máy thử nghiệm và chạy:

```bash
mkdir -p nexus-first-lab/downloads

printf 'Nexus first artifact lab - version 1.0.0\n' \
  > nexus-first-lab/hello-nexus-1.0.0.txt

cat nexus-first-lab/hello-nexus-1.0.0.txt
sha256sum nexus-first-lab/hello-nexus-1.0.0.txt
```

Kỳ vọng nội dung khi xem tệp:

```text
Nexus first artifact lab - version 1.0.0
```

Ghi lại chuỗi SHA-256 đầu ra của **tệp thực tế** trên máy. Không sao chép một checksum bất kỳ từ tài liệu rồi coi là bằng chứng. Nếu máy có `shasum` nhưng không có `sha256sum`, thay bằng `shasum -a 256`.

Đường dẫn trong repository sẽ chứa `1.0.0` để dễ kiểm soát phiên bản và không đụng vào asset của các lần thực hành sau.

## 5. Upload artifact bằng HTTP PUT

### 5.1. Ghép URL đúng

Từ tên repository và đường dẫn đã chọn:

```text
Base URL:       https://nexus.example.com
Repository:     raw-first-artifact
Asset path:     lab/hello-nexus/1.0.0/hello-nexus-1.0.0.txt
Asset URL:      https://nexus.example.com/repository/raw-first-artifact/lab/hello-nexus/1.0.0/hello-nexus-1.0.0.txt
```

Endpoint `/repository/...` ở đây là URL nội dung. Nó khác với REST API quản trị hoặc component upload `/service/rest/v1/...`. Với định dạng Raw, Nexus hỗ trợ PUT trực tiếp đến repository path.

### 5.2. Cấu hình biến thực hành

```bash
export NEXUS_USER='lab-uploader'
export ARTIFACT_URL='https://nexus.example.com/repository/raw-first-artifact/lab/hello-nexus/1.0.0/hello-nexus-1.0.0.txt'

# Đọc mật khẩu/token trong phiên tương tác, không hiển thị ký tự.
read -r -s -p 'Nexus password or token: ' NEXUS_PASSWORD
printf '\n'
```

Trong pipeline, username và credential cần được truyền từ **secret manager/CI credential store**. Không commit credential vào mã nguồn, không đưa token vào URL và không dùng `curl -v` trong log có thể chứa thông tin xác thực. Đối số `--user` có thể xuất hiện tạm thời trong danh sách tiến trình tùy môi trường; trên hệ thống nhạy cảm hãy dùng cơ chế truyền bí mật được tổ chức cho phép.

### 5.3. Thực hiện upload

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --upload-file nexus-first-lab/hello-nexus-1.0.0.txt \
  --output /dev/null \
  --write-out 'upload_http=%{http_code}\n' \
  "$ARTIFACT_URL"
```

Kết quả đạt khi mã HTTP thuộc nhóm **2xx** và mã thoát `curl` là **0**. Khi tạo asset, server thường phản hồi HTTP 201 hoặc mã 2xx phù hợp; đừng dựa vào một mã upload cố định cho mọi release.

Nếu xuất hiện `401`/`403`, `404`, lỗi TLS, timeout hoặc lỗi về chính sách redeploy, **dừng ở bước này để xử lý**. Trong Bash có thể kiểm tra mã thoát của lệnh vừa chạy bằng `echo $?`; trong CI nên để job thất bại khi `curl` trả khác 0, không che bằng `|| true`.

**Lưu ý chạy lại:** Nếu đã upload thành công một lần và hosted cấm redeploy, lần PUT thứ hai vào cùng URL có thể bị từ chối. Điều đó không chứng minh artifact bị mất; hãy thử GET trước hoặc phát hành dưới path phiên bản mới.

### 5.4. Đối chiếu trong Nexus Browse

Vào **Browse**, chọn repository `raw-first-artifact` và tìm:

```text
lab/
  hello-nexus/
    1.0.0/
      hello-nexus-1.0.0.txt
```

Xác nhận tên/path, kích thước và metadata/checksum nếu giao diện cung cấp. Nếu PUT đã trả 2xx mà không thấy asset, kiểm tra đúng repository, quyền `browse` và tình trạng cập nhật của Browse; thử GET trực tiếp để tách lỗi hiển thị khỏi lỗi lưu nội dung.

## 6. Download chính artifact đó bằng HTTP GET

Sử dụng **cùng URL** đã PUT:

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --output nexus-first-lab/downloads/hello-nexus-1.0.0.txt \
  --write-out 'download_http=%{http_code}\n' \
  "$ARTIFACT_URL"
```

Kỳ vọng:

```text
download_http=200
```

Kiểm tra file được tạo và có nội dung:

```bash
ls -l nexus-first-lab/downloads/hello-nexus-1.0.0.txt
cat nexus-first-lab/downloads/hello-nexus-1.0.0.txt
```

Nếu download là `200` nhưng file rỗng hoặc khác nội dung nguồn thì bài test vẫn **chưa đạt**. HTTP thành công là bằng chứng của đường truyền, không thay thế phép kiểm tra tính toàn vẹn. Khi server trả 401/403, kiểm tra quyền `read`/credential; quyền `add` một mình không đảm bảo được đọc.

## 7. Kiểm chứng checksum và nội dung

### 7.1. Trên Bash

```bash
sha256sum \
  nexus-first-lab/hello-nexus-1.0.0.txt \
  nexus-first-lab/downloads/hello-nexus-1.0.0.txt
```

Hai dòng phải có cùng **chuỗi 64 ký tự SHA-256**, dù tên đường dẫn file khác nhau. Kiểm chứng trực tiếp ở mức byte:

```bash
if cmp -s \
  nexus-first-lab/hello-nexus-1.0.0.txt \
  nexus-first-lab/downloads/hello-nexus-1.0.0.txt; then
  echo 'PASS: artifact download trung khop ban goc'
else
  echo 'FAIL: artifact download khac ban goc'
  exit 1
fi
```

Nếu GET vô tình trả một trang HTML lỗi từ reverse proxy hoặc trả nhầm version nhưng HTTP vẫn có vẻ hợp lệ, checksum và so sánh byte giúp phát hiện ngay sai lệch.

### 7.2. Trên Windows PowerShell

Nếu đã có hai tệp ở đúng vị trí, có thể kiểm tra bằng:

```powershell
Get-FileHash -Algorithm SHA256 .\nexus-first-lab\hello-nexus-1.0.0.txt
Get-FileHash -Algorithm SHA256 .\nexus-first-lab\downloads\hello-nexus-1.0.0.txt
```

So sánh giá trị `Hash` của hai kết quả. Trên PowerShell, chọn `curl.exe` để dùng các tham số HTTP giống `curl`; phần biến Bash và lệnh `read` không dùng trực tiếp trong PowerShell.

### 7.3. Lưu kết quả nghiệm thu

| Hạng mục | Bằng chứng cần ghi |
|---|---|
| Instance | Base URL và phiên bản Nexus đang sử dụng |
| Repository | `raw-first-artifact`, `raw` / `hosted` |
| Đường dẫn | Asset URL đầy đủ, không chứa credential |
| Upload | HTTP 2xx, exit code = 0 |
| Download | HTTP 200, exit code = 0 |
| Toàn vẹn | SHA-256 local bằng SHA-256 downloaded, `cmp` thành công |
| Quản trị | Asset nhìn thấy qua Browse hoặc API phù hợp |
| Bảo mật | Tài khoản và role test, không ghi password/token |
| Thời gian | Thời điểm chạy và môi trường lab/staging |

Một lần thử chỉ đạt khi toàn bộ các phép kiểm tra bắt buộc đều thành công. Việc này giúp tái lập sự cố khi sau đó thay cấu hình repository, reverse proxy, blob store hoặc quyền truy cập.

## 8. Cách khác: upload qua giao diện Nexus

Một số định dạng được Nexus hỗ trợ **Upload / Upload Component** từ giao diện Browse. Với Raw hosted:

1. Đăng nhập bằng tài khoản có `nx-component-upload` và các quyền repository mà UI yêu cầu.
2. Mở **Browse**, tìm `raw-first-artifact` và chọn **Upload Component** (hoặc mở mục **Upload** rồi chọn repository).
3. Chọn file `hello-nexus-1.0.0.txt` và nhập thư mục tương đối `lab/hello-nexus/1.0.0/` theo biểu mẫu Raw của phiên bản đang dùng.
4. Bấm **Upload**, xem kết quả và tìm asset mới trong Browse.
5. Dùng chính URL asset đó chạy lại HTTP GET và SHA-256 như mục 6–7.

**Không upload đồng thời qua UI và curl vào cùng path** nếu chính sách deployment không cho redeploy. Khi file đã được upload qua PUT, chỉ cần mở Browse và xem kết quả. UI Upload có các trường thay đổi theo format, ví dụ Maven yêu cầu tọa độ package hoặc POM phù hợp, còn Raw có thể nhận nhiều loại file. **Docker image không được upload qua chức năng này**; dùng Docker client để push.

Nếu UI trả `403` nhưng PUT đã hoạt động, kiểm tra `nx-component-upload`, privilege `edit` và các quyền cần cho tính năng UI; không kết luận vội Nexus không lưu được tệp.

Nguồn: [Sonatype – Uploading Components](https://help.sonatype.com/en/uploading-components.html).

## 9. Hosted, proxy và group kiểm chứng những gì?

| Kiểu repository | Kiểm chứng hợp lý | Giới hạn cần hiểu |
|---|---|---|
| **Hosted** | Publish artifact trực tiếp, sau đó tải về và đối chiếu checksum | Cách publish phụ thuộc format; Raw hỗ trợ PUT trực tiếp |
| **Proxy** | Tải artifact từ upstream qua Nexus, kiểm tra cache, kết nối và quyền đọc | Không dùng làm đích upload package nội bộ |
| **Group** | Resolve/download dependency qua endpoint kết hợp các member | Không phải kho lưu binary riêng; khả năng ghi phụ thuộc format/tính năng |

```mermaid
flowchart LR
    B["Build / CI"] -->|"publish"| H["Hosted"]
    B -->|"resolve"| G["Group"]
    G --> H
    G --> P["Proxy"]
    P --> U["Upstream"]
```

Bài test Raw hosted chứng minh luồng lưu/trả **artifact nội bộ**. Để kiểm tra toàn bộ chuỗi build, cần làm thêm phép thử group/proxy và client theo từng định dạng dự kiến dùng trong CI/CD. Ví dụ Maven group có thể đọc được một thư viện công cộng dù quyền publish vào Maven hosted đang sai; ngược lại, upload Raw thành công chưa chứng minh Docker registry vận hành đúng.

## 10. Áp dụng nguyên tắc tương tự cho Maven, npm và Docker

Điểm chung vẫn là **publish → retrieve → xác minh đúng artifact/version**. Nhưng mỗi định dạng sử dụng giao thức và metadata khác nhau. **Không dùng HTTP PUT Raw để thay thế `npm publish` hoặc `docker push`.** Sonatype xác nhận PUT trực tiếp tới repository path được hỗ trợ ở một số format như Raw và Maven 2, nhưng npm và Docker không hỗ trợ cách upload giản lược này.

### 10.1. Maven: phát hành đúng tọa độ GAV

Giả sử có `maven-releases` (Maven hosted) và một tệp JAR đã build tại `target/demo-1.0.0.jar`:

```bash
mvn deploy:deploy-file \
  -Dfile=target/demo-1.0.0.jar \
  -DgroupId=com.example.lab \
  -DartifactId=demo \
  -Dversion=1.0.0 \
  -Dpackaging=jar \
  -DrepositoryId=lab-releases \
  -Durl=https://nexus.example.com/repository/maven-releases/
```

Maven cần credential trong cấu hình `settings.xml` với server ID `lab-releases` khớp `-DrepositoryId`. Dự án thật thường phát hành bằng `mvn deploy` và `distributionManagement`; lệnh `deploy:deploy-file` phù hợp một tệp JAR test đã có sẵn. Nếu file không tồn tại, lệnh sẽ thất bại ngay ở client.

Sau deploy, kiểm tra `com.example.lab:demo:1.0.0` và URL JAR:

```text
https://nexus.example.com/repository/maven-releases/com/example/lab/demo/1.0.0/demo-1.0.0.jar
```

Tải JAR qua HTTP hoặc Maven client rồi so sánh checksum với JAR đã build. Ngoài JAR, kiểm tra POM và metadata phù hợp vì Maven resolver phụ thuộc nhiều asset hơn một file đơn. Một file JAR đặt trong Raw repository không tự trở thành Maven artifact hợp lệ.

### 10.2. npm: publish package và cài lại

Với dự án npm thử nghiệm có `package.json` hợp lệ, chứa tên `@my-team/nexus-lab` và version mới chưa được publish, sau khi thiết lập xác thực npm với hosted:

```bash
npm publish --registry=https://nexus.example.com/repository/npm-hosted/

npm view @my-team/nexus-lab version \
  --registry=https://nexus.example.com/repository/npm-hosted/
```

Sau đó kiểm tra thêm bằng `npm pack` hoặc `npm install` từ hosted hay group có chứa hosted. Cần xác minh cả tên package, version, quyền publish, token và registry URL. Lệnh `npm view` chỉ chứng minh registry có metadata tương ứng; muốn chứng minh nội dung thực tế, hãy tải package về và đối chiếu tarball/files ở mức thích hợp.

Trong tổ chức, CI thường tải package qua `npm-group` (hosted + proxy) nhưng publish trực tiếp vào `npm-hosted` hoặc cấu hình writable target được hỗ trợ. Đảm bảo hai endpoint này khớp luồng dự kiến.

### 10.3. Docker: push và pull đúng image

Giả sử Nexus Docker hosted được công bố trên `registry.example.com` với HTTPS, authentication realm và routing phù hợp:

```bash
docker login registry.example.com
docker tag demo:1.0.0 registry.example.com/team/demo:1.0.0
docker push registry.example.com/team/demo:1.0.0
docker pull registry.example.com/team/demo:1.0.0
```

Docker dùng **registry hostname/port và Registry API** phù hợp, có thể định tuyến qua port connector hoặc path-based routing theo version/cấu hình. Không tự ghép `/repository/docker-hosted/` vào image name theo kiểu URL Raw/Maven nếu triển khai không sử dụng mô hình định tuyến đó.

Ngoài việc pull thành công, đối chiếu **digest** để xác định đúng manifest/content. Tag có thể được gán lại nếu policy cho phép, trong khi digest định danh nội dung chính xác hơn.

### Đối chiếu cách kiểm thử

| Format | Publish | Retrieve/xác minh |
|---|---|---|
| **Raw** | HTTP PUT hoặc UI/API Upload | HTTP GET + SHA-256 hoặc `cmp` |
| **Maven** | Maven deploy/deploy-file tới hosted | Maven resolve hoặc GET JAR/POM + checksum |
| **npm** | `npm publish` tới npm hosted | `npm view` + `npm pack/install`, kiểm tra version/tarball |
| **Docker** | `docker push` tới registry | `docker pull` + digest |

Nguồn: [Programmatic Upload in Nexus 3](https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3), [Components API](https://help.sonatype.com/en/components-api.html), [Docker Registry](https://help.sonatype.com/en/docker-registry.html).

## 11. Phân tích sự cố theo bước và mã lỗi

Khi gặp lỗi, thu thập **thời điểm, thao tác upload/download, URL không chứa credential, HTTP status, repository/path và log tương ứng**. Đừng thay hàng loạt quyền hay cấu hình mạng khi chưa biết lỗi ở đâu.

| Dấu hiệu | Nguyên nhân có thể gặp | Hướng kiểm tra |
|---|---|---|
| `curl: (6) Could not resolve host` | Host/DNS sai | Xác minh DNS, hostname và mạng nội bộ |
| `curl: (7) Failed to connect` | Sai cổng, firewall, reverse proxy hoặc dịch vụ không nghe | Kiểm tra endpoint và kết nối tới Nexus |
| `curl: (60) SSL certificate problem` | Client chưa tin cậy chứng thư | Cài đúng CA/chuỗi chứng thư; không bỏ qua TLS |
| HTTP `401 Unauthorized` | Chưa gửi, sai hoặc hết hạn credential | Kiểm tra user/token, authentication realm |
| HTTP `403 Forbidden` | Thiếu privilege `add/read/edit/browse`; selector giới hạn đường dẫn | Kiểm tra role theo repo và phương thức |
| HTTP `404` khi PUT | Sai base URL, tên repo, context path, path hoặc repository không tồn tại | Mở lại cấu hình repo, so khớp endpoint |
| HTTP `404` khi GET | Upload chưa thành công, gọi nhầm path hoặc quyền khiến resource không lộ ra | Xác minh URL PUT/GET giống hệt nhau, kiểm tra Browse |
| HTTP `400` hoặc `409` khi ghi lại | Tệp đã tồn tại, policy cấm redeploy hoặc request không hợp lệ | Chọn version/path mới, xem deployment policy và log |
| HTTP `5xx` / timeout | Lỗi dịch vụ, database, blob store hoặc tầng reverse proxy | Xem ứng dụng, dung lượng, sức khỏe backend và mạng |
| UI Upload lỗi nhưng PUT thành công | Thiếu privilege riêng của UI/định dạng form sai | Kiểm tra `nx-component-upload` và `edit` |
| Download 200 nhưng checksum khác | Tải nhầm version, file bị thay, tầng trung gian trả nội dung khác | So sánh URL, bytes, cache, log và metadata |

**Upload bị timeout là một trường hợp đặc biệt:** server có thể đã ghi asset nhưng response không đến được client. Trước khi thử PUT lại, hãy thử **GET cùng URL** và so sánh checksum. Nếu nội dung trùng, có thể coi đường ghi đã hoàn tất; nếu không trùng, điều tra tiếp. Điều này đặc biệt hữu ích với hosted cấm redeploy.

Tránh chia sẻ log chứa `Authorization`, user token hoặc cookie phiên. Có thể dùng `curl --fail --silent --show-error --write-out` để quan sát status mà không cần in body hoặc header nhạy cảm.

## 12. Đưa phép thử vào CI/CD và quản trị vận hành

Một **smoke test** sau khi triển khai, nâng cấp, chỉnh reverse proxy hoặc thay quyền nên gồm:

1. **Chuẩn bị:** tạo artifact thử nghiệm với nội dung cố định hoặc checksum lưu trước; đặt version/path mới cho mỗi lần chạy.
2. **Publish:** đưa artifact đến hosted repository phù hợp format, xác minh HTTP 2xx hoặc kết quả client tương đương.
3. **Retrieve:** tải lại bằng cùng phiên bản/địa chỉ, xác minh HTTP 200 hoặc thành công theo client.
4. **Integrity:** so checksum hoặc digest với artifact gốc, đánh dấu job lỗi khi sai.
5. **Access:** thử quyền đọc/ghi theo các service account được cấp; không sử dụng admin trong smoke test thông thường.
6. **Evidence:** lưu status, checksum, repo, version và thời gian trong báo cáo job; không lưu secret.

Có thể dành một namespace kiểm thử theo build ID:

```text
lab/smoke/<pipeline-id>/<build-id>/hello-nexus.txt
```

Vì mỗi lần chạy có thể tạo thêm artifact, hãy áp dụng **cleanup policy** và lịch dọn phù hợp cho repository test. Cleanup và compact blob store là các khâu khác nhau; dung lượng vật lý có thể chưa giảm ngay sau khi nội dung bị đánh dấu xóa. Tuyệt đối không xóa file trực tiếp trong blob store để dọn dữ liệu thừa.

### Mức độ tin cậy của từng bằng chứng

| Phép kiểm tra | Chứng minh được | Chưa chứng minh được |
|---|---|---|
| Mở được giao diện Nexus | Instance/UI có phản hồi | Repository có thể lưu và trả artifact |
| Tạo được hosted repository | Cấu hình repo được lưu | Blob store/read/write thực tế đã đúng |
| PUT trả 2xx | Server nhận và chấp nhận thao tác ghi | Client tải lại được đúng byte |
| GET trả 200 | Server trả nội dung qua đường đọc | Nội dung chính xác nếu chưa so checksum |
| PUT + GET + checksum khớp | Artifact đầu tiên đi qua đường ghi/lưu/đọc nguyên vẹn | Proxy/group, Maven/npm/Docker, backup/restore và tải lớn đều hoạt động |

## 13. Bài tập thực hành nâng cao

**Tình huống A — Version mới:** đổi tệp thành `hello-nexus-1.0.1.txt`, đổi nội dung tương ứng, PUT vào thư mục `1.0.1/`, GET và so SHA-256. Giải thích vì sao phát hành version mới an toàn hơn ghi đè release cũ.

**Tình huống B — Phân quyền:** tạo tài khoản chỉ có `read` và `browse` trên `raw-first-artifact`; thử tải đúng URL và thử upload vào **path mới**. Kết quả mong đợi: download thành công, PUT bị chặn do không có quyền ghi. Lưu HTTP status, không lưu credential.

**Tình huống C — URL sai:** tải một đường dẫn chưa tồn tại và quan sát HTTP 404, sau đó sửa đúng URL. Phân biệt lỗi không tìm thấy artifact với lỗi credential/đường mạng.

**Tình huống D — Tự động hóa:** chuyển URL, user và token thành biến/secret pipeline, thêm bước so checksum và điều kiện khiến job thất bại khi GET/PUT lỗi. Dùng version theo build ID và tính toán chính sách cleanup cho artifact kiểm thử.

### Ghi nhớ

- **Hosted** là nơi phát hành artifact nội bộ; Raw là định dạng dễ nhất để thử PUT/GET ban đầu.
- **Upload 2xx + download 200 + checksum trùng** là ba bằng chứng cốt lõi, bổ sung nhau.
- **Read, browse, add, edit và component upload** là các quyền khác nhau; dùng tài khoản có quyền tối thiểu phù hợp.
- **Maven, npm, Docker** phải được kiểm tra bằng client và metadata theo định dạng.
- **Version rõ ràng, secret quản lý an toàn và cleanup có kiểm soát** giúp đưa kiểm chứng ban đầu vào CI/CD.

### Tài liệu tham khảo Sonatype

1. [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html).
2. [Uploading Components](https://help.sonatype.com/en/uploading-components.html).
3. [How to Programmatically Upload Files into Nexus 3](https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3).
4. [Not Authorized for Requested Path](https://support.sonatype.com/hc/en-us/articles/360054967054-User-with-Add-privilege-Encounters-Not-authorized-for-requested-path-when-Attempting-to-Upload-to-a-Repository).
5. [Components API](https://help.sonatype.com/en/components-api.html).
6. [Repository Management](https://help.sonatype.com/en/repository-management.html).
7. [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html).
