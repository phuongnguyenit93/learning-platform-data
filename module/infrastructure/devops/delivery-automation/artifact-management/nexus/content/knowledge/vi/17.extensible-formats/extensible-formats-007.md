# Nhận diện các định dạng khác như Ansible, Alpine và Hugging Face

## 1. Vì sao cần nhận diện định dạng mở rộng?

Một tổ chức dùng **Sonatype Nexus Repository** để quản lý Maven, npm, Docker và các artifact của chuỗi build/phát hành. Khi mở rộng sang hạ tầng Linux, automation và machine learning, nhóm vận hành gặp nhiều loại nội dung khác nhau:

- **Ansible Collections** chứa role, module, plugin và nội dung automation được phân phối qua Ansible Galaxy.
- **Alpine packages** là các file .apk cùng metadata chỉ mục mà apk dùng để tìm và cài package cho Alpine Linux.
- **Hugging Face models/datasets** gồm nhiều file lớn, revision theo Git commit và API phục vụ tải model hoặc dataset.

Các định dạng này không thể được vận hành như một thư mục chứa file thông thường nếu muốn client sử dụng đầy đủ metadata, API, xác thực và cơ chế kiểm tra tính toàn vẹn của định dạng. Nexus có thể cung cấp các repository format-specific để tích hợp với công cụ gốc. Tuy nhiên, **mỗi định dạng có capability khác nhau**: không phải định dạng nào cũng hỗ trợ đủ hosted, proxy và group.

Bài thuộc chương **Định dạng mở rộng** trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Đề bài trực tiếp là **nhận diện các định dạng khác như Ansible, Alpine và Hugging Face**.

Sau bài này, bạn có thể:

1. Nhận biết loại artifact, client và giao thức mà từng định dạng sử dụng.
2. Phân biệt capability repository hosted/proxy/group của Ansible, Alpine và Hugging Face.
3. Chọn đúng endpoint cho Ansible Galaxy, Alpine apk và Hugging Face Hub client.
4. Hiểu metadata/index, key/signature, revision, token và cache của từng format.
5. Đánh giá phiên bản Nexus, edition và giới hạn giao thức trước khi thiết kế.
6. Kiểm tra nguồn package/model thực tế qua Nexus thay vì chỉ xác nhận UI hoặc HTTP endpoint hoạt động.
7. Thiết lập quyền, retention, CI/CD và cách xử lý lỗi phù hợp cho từng loại nội dung.

> Hostname, tên repository, package và model trong bài là ví dụ. Capability, UI, endpoint và client compatibility có thể thay đổi theo Nexus version và deployment. Hãy xác minh với tài liệu cho đúng phiên bản trước khi áp dụng.

## 2. Ma trận nhận diện nhanh

| Định dạng | Hệ sinh thái/client | Artifact chính | Hosted | Proxy | Group |
| --- | --- | --- | --- | --- |
| **Ansible** | Ansible Galaxy API v3, ansible-galaxy | Collection archive .tar.gz | Có | Có | Có |
| **Alpine** | Alpine Package Keeper, apk | Package .apk, metadata index .tar.gz | Có | Có | Có |
| **Hugging Face** | Hugging Face Hub, hf, huggingface_hub | Model/dataset files theo repo và revision | Không theo ma trận hiện hành | Có | Không theo ma trận hiện hành |

Sonatype công bố Ansible và Alpine với hosted, proxy, group; Hugging Face hiện được mô tả là **proxy repository** để tập trung truy cập model/dataset. Vì thế, không nên lấy mô hình của Ansible/Alpine rồi áp dụng nguyên xi cho Hugging Face. Khả năng cụ thể còn phụ thuộc Nexus version và edition đang triển khai. Xem [Formats](https://help.sonatype.com/en/formats.html), [Ansible Repositories](https://help.sonatype.com/en/ansible-repositories.html), [Alpine Repositories](https://help.sonatype.com/en/alpine-repositories.html) và [Hugging Face Repositories](https://help.sonatype.com/en/hugging-face-repositories.html).

### 2.1. Mốc phiên bản cần biết

| Tính năng | Mốc được tài liệu Sonatype công bố | Ghi chú |
| --- | --- | --- |
| Ansible repository format | Nexus Repository 3.93.0 | Tích hợp Ansible Galaxy v3; tài liệu nêu tương thích ansible-galaxy 2.9+ |
| Alpine repository format | Nexus Repository 3.93.0 | Hỗ trợ APK hosted/proxy/group, tạo metadata và quản lý RSA key |
| Hugging Face proxy | Nexus Repository 3 | Proxy model/dataset; khả năng hỗ trợ từng API cần kiểm tra |
| Hugging Face Bearer token auth | Nexus Repository 3.95.0 trở lên | Client và cấu hình token phải tương thích |
| Hugging Face Xet | Tài liệu hiện hành ghi đang được phát triển/sắp hỗ trợ | Không mặc định rằng mọi luồng Xet đã chạy qua proxy |

Các mốc trên là mốc công bố trong tài liệu format. Trước khi triển khai, xác minh phiên bản đang chạy, release notes, feature matrix và loại deployment (self-hosted hay Cloud). Xem [Ansible](https://help.sonatype.com/en/ansible-repositories.html), [Alpine](https://help.sonatype.com/en/alpine-repositories.html) và [Hugging Face](https://help.sonatype.com/en/hugging-face-repositories.html).

### 2.2. Chọn theo luồng dữ liệu, không chỉ theo đuôi file

Một file .tar.gz có thể là Ansible Collection hoặc archive không có format metadata. Một file .apk là package Alpine và cần index/signature đúng định dạng. Một file .safetensors có thể là model artifact được phục vụ bởi Hugging Face Hub API. **Đuôi file không đủ để nhận diện repository format.**

Hãy hỏi:

- Công cụ client là gì?
- Client truy cập API/path nào?
- Server cần tạo hoặc phục vụ metadata gì?
- Authentication và authorization diễn ra ở đâu?
- Artifact được nhận diện theo collection/version, package/version hay model repository/revision/file?
- Có cần proxy, hosted hay chỉ cần cache upstream?

## 3. Ansible Galaxy Collections

### 3.1. Collection là gì?

Ansible Collection là đơn vị phân phối nội dung automation. Một collection có thể chứa role, playbook, module, plugin, filter, lookup hoặc callback plugin, metadata mô tả namespace, collection name, version, dependencies, tài liệu và nội dung hỗ trợ.

Tên collection thường có dạng:

~~~text
namespace.collection
~~~

Ví dụ minh họa:

~~~text
acme.platform
community.general
~~~

Collection được đóng gói thành archive .tar.gz theo cấu trúc Ansible Galaxy. Đây không phải một PyPI package hoặc Maven component chỉ vì nội dung được lưu dưới dạng archive.

### 3.2. Nexus hỗ trợ Ansible Galaxy v3

Nexus hỗ trợ Ansible Galaxy **API v3** để tích hợp với lệnh ansible-galaxy. Tài liệu Sonatype ghi hỗ trợ Ansible từ Nexus Repository 3.93.0, trong các edition Community/Pro và Cloud. Tài liệu cũng nêu tương thích với ansible-galaxy 2.9 trở lên, cùng các kiểu repository hosted, proxy và group. [Sonatype Ansible Repositories](https://help.sonatype.com/en/ansible-repositories.html)

| Loại repository | Dùng cho Ansible |
| --- | --- |
| Hosted | Lưu collection nội bộ do nhóm automation phát hành |
| Proxy | Cache collection từ Galaxy upstream hoặc server được cấu hình |
| Group | Gộp nhiều Ansible Galaxy repositories sau một URL đọc |

Ví dụ đặt tên:

~~~text
ansible-hosted
ansible-galaxy-proxy
ansible-automation-group
~~~

Luồng:

~~~mermaid
flowchart LR
  CI["CI publisher"] -->|"publish collection"| H["ansible-hosted"]
  User["Developer / automation runner"] -->|"ansible-galaxy install"| G["ansible-automation-group"]
  G --> H
  G --> P["ansible-galaxy-proxy"]
  P --> U["Galaxy upstream"]
~~~

Publisher cần endpoint upload của hosted. Consumer dùng endpoint Galaxy API đọc của group. Không publish collection vào group chỉ vì đó là URL mà runner dùng để install.

### 3.3. Cấu hình Ansible client

Tùy mô hình Nexus và endpoint thực tế, có thể cấu hình server trong ansible.cfg:

~~~ini
[galaxy]
server_list = nexus_internal, nexus_public

[galaxy_server.nexus_internal]
url = https://nexus.example.internal/repository/ansible-automation-group/
token = <token-from-secret-store>

[galaxy_server.nexus_public]
url = https://galaxy.ansible.com/
~~~

Đây là cấu hình định hướng. URL API mà Ansible Galaxy v3 yêu cầu có thể được Nexus công bố dưới dạng base URL; hãy lấy endpoint chính xác từ cấu hình repository và tài liệu phiên bản, không tự thêm/bỏ path theo phỏng đoán. Với môi trường chỉ cho phép nguồn được duyệt, bỏ server public khỏi danh sách hoặc khóa nguồn bằng policy của tổ chức.

Không commit token thật vào ansible.cfg. Token authentication được tài liệu Ansible của Sonatype nêu hỗ trợ; service account token và phương thức gửi Basic/Bearer cụ thể cần khớp cấu hình Nexus cũng như client. Xem [Ansible Repositories](https://help.sonatype.com/en/ansible-repositories.html) và [Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html).

### 3.4. Cài collection qua group

Ví dụ:

~~~bash
ansible-galaxy collection install acme.platform \
  --server https://nexus.example.internal/repository/ansible-automation-group/
~~~

Chỉ định version:

~~~bash
ansible-galaxy collection install acme.platform:2.4.0 \
  --server https://nexus.example.internal/repository/ansible-automation-group/
~~~

Tên collection và version là minh họa. Nếu dùng server_list trong ansible.cfg, có thể dùng tên server theo CLI version và cấu hình tương ứng. Kiểm tra:

~~~bash
ansible-galaxy collection list
ansible-galaxy collection verify acme.platform
~~~

Khả năng verify phụ thuộc metadata/signature của collection và công cụ. Lệnh list cho biết collection đã cài trong environment; nó không tự chứng minh collection đã được tải từ Nexus. Để kiểm tra nguồn, xem verbose output và Nexus request log.

### 3.5. Publish collection nội bộ

Một dự án collection thường có galaxy.yml với namespace, name, version và mô tả. Build archive:

~~~bash
ansible-galaxy collection build
~~~

Kết quả là archive collection trong thư mục hiện hành. Trước publish, kiểm tra namespace, name, version có đúng ownership không; dependencies có được pin hoặc giới hạn phù hợp không; role/module/plugin cần phát hành có nằm trong archive; không đóng gói secret, file environment hoặc dữ liệu CI nội bộ; và version đã được kiểm thử.

Nexus hosted lưu và phục vụ collection nội bộ. Cách upload chính xác nên lấy từ hướng dẫn Ansible Repository của Sonatype cho bản Nexus triển khai và endpoint upload đã tạo. Nếu client/API hỗ trợ lệnh publish tương ứng, kiểm tra response và xác nhận collection hiện diện trong hosted trước khi yêu cầu consumer cài từ group. Không dùng endpoint group/proxy làm đích ghi.

### 3.6. Ansible metadata và dependency

Metadata collection quan trọng vì Ansible Galaxy client cần biết namespace/name/version, dependencies và các file/endpoint của collection. Khi gặp lỗi:

- Sai base URL hoặc API path có thể khiến client nhận 404 dù repository đang Online.
- Collection có trên hosted nhưng group không chứa hosted member sẽ không tìm thấy.
- Token hợp lệ nhưng thiếu quyền read/upload vẫn có thể trả 403.
- Dependency collection không có trong group có thể làm install thất bại sau khi collection chính đã tìm thấy.
- Version metadata chưa cập nhật hoặc cache proxy chưa fresh có thể làm bản mới chưa xuất hiện.

Hãy điều tra cả collection chính và dependency, không dừng ở việc endpoint trả HTTP 200.

## 4. Alpine Linux APK repositories

### 4.1. APK là gì?

Alpine Linux sử dụng **Alpine Package Keeper (apk)** để cài đặt và quản lý package. Package file thường có đuôi:

~~~text
.apk
~~~

Repository cung cấp thêm metadata index cho client tìm tên/version/package dependencies. Nexus hỗ trợ Alpine repository format từ **3.93.0**, gồm hosted, proxy và group trong Community/Pro. Format hỗ trợ package .apk và metadata có phần mở rộng .tar.gz; Nexus có thể tạo metadata cho hosted và tập hợp nhiều repository sau group endpoint. [Alpine Repositories](https://help.sonatype.com/en/alpine-repositories.html)

### 4.2. Alpine repository types

| Loại | Vai trò |
| --- | --- |
| Hosted | Lưu package Alpine nội bộ, tạo metadata repository |
| Proxy | Truy cập/cache upstream Alpine mirrors |
| Group | Gộp các kho Alpine cùng phạm vi để client dùng một endpoint |

Ví dụ:

~~~text
alpine-hosted
alpine-v3.20-main-proxy
alpine-v3.20-community-proxy
alpine-v3.20-group
~~~

Tên chỉ là ví dụ. Một repository hoặc group có thể phục vụ channel/branch khác nhau; tránh gộp package của các phiên bản Alpine không tương thích vào cùng một endpoint tùy tiện.

### 4.3. URL có version và channel

URL Alpine trong Nexus thường có dạng:

~~~text
https://<nexus-host>/repository/<repository-name>/<alpine-version>/<channel>
~~~

Ví dụ:

~~~text
https://nexus.example.internal/repository/alpine-v3.20-group/v3.20/main
https://nexus.example.internal/repository/alpine-v3.20-group/v3.20/community
~~~

Trong đó nexus-host là hostname/cổng Nexus được công bố; repository-name là tên Alpine repository hoặc group; alpine-version là ví dụ v3.20 hoặc edge; channel là ví dụ main hoặc community theo cấu trúc upstream.

Đừng dùng path của version/channel khác. Package APK thường phụ thuộc Alpine release, architecture và repository channel.

### 4.4. Cấu hình apk client

Trong Alpine Linux, danh sách repository thường nằm trong:

~~~text
/etc/apk/repositories
~~~

Ví dụ:

~~~text
https://nexus.example.internal/repository/alpine-v3.20-group/v3.20/main
https://nexus.example.internal/repository/alpine-v3.20-group/v3.20/community
~~~

Sau khi cập nhật cấu hình:

~~~bash
apk update
apk search curl
apk add curl
~~~

- apk update tải lại metadata index.
- apk search tìm package theo repository metadata.
- apk add cài package và dependencies.

Các lệnh trên phải chạy trên image/host Alpine tương thích, với chứng chỉ TLS và quyền đọc endpoint đúng. Kết quả tìm package không chứng minh package đã cài đến từ member nào; xem cấu hình repositories, log Nexus và package metadata khi audit.

### 4.5. RSA signing key và package integrity

Một điểm vận hành quan trọng của Alpine là xác minh chữ ký package/index. Nexus hỗ trợ quản lý nhiều RSA key pair và gán key cho từng Alpine repository để hỗ trợ tính toàn vẹn. Tùy cách cấu hình, client phải tin public key tương ứng trước khi cập nhật/cài package.

Luồng khái quát:

~~~mermaid
flowchart LR
  N["Nexus Alpine repository"] -->|"APKINDEX + signature"| C["Alpine apk client"]
  N -->|"Package .apk"| C
  K["Public signing key"] --> T["/etc/apk/keys/"]
  T --> C
  C --> V["Verify trust/integrity"]
  V --> I["Install package"]
~~~

Đối với client, public key được cài vào trusted keys directory, thường là:

~~~text
/etc/apk/keys/
~~~

Sau khi có key đúng, cập nhật index và cài package theo quy trình. Không sử dụng --allow-untrusted như biện pháp mặc định để vượt lỗi chữ ký; tùy chọn này bỏ qua kiểm tra trust và làm giảm bảo vệ package integrity. Xem [Configure Alpine with Nexus](https://help.sonatype.com/en/configure-alpine-with-nexus.html).

Lưu ý:

- Private signing key phải được bảo vệ chặt, không đưa vào image hoặc source repository.
- Public key cần phân phối qua kênh tin cậy và gắn với đúng repository/owner.
- Khi rotate key, phải lập kế hoạch chuyển tiếp để client tin key mới trước khi repository bắt đầu ký bằng key đó.
- Không đồng nhất TLS certificate với APK signing key. TLS bảo vệ kênh kết nối; key ký package/index giúp xác minh nội dung theo cơ chế APK.
- So sánh signature/metadata từ đúng nguồn và kiểm tra architecture/version trước khi cài.

### 4.6. Tương thích apk-tools

Tài liệu Sonatype ghi nhận thử nghiệm tương thích với Alpine Linux 3.17 trở lên và apk-tools 2.12.14 trở lên; các tổ hợp cũ hơn có thể gặp lỗi định dạng metadata. Khi client báo package file format error, ghi lại Alpine version và apk-tools version trước khi kết luận Nexus trả file sai. Kiểm tra tài liệu tương thích của bản Nexus được triển khai trước khi nâng cấp client hoặc server. [Configure Alpine with Nexus](https://help.sonatype.com/en/configure-alpine-with-nexus.html)

## 5. Hugging Face Hub repositories

### 5.1. Model, dataset và revision

Hugging Face Hub lưu trữ nhiều loại nội dung:

- **Models:** weights, tokenizer files, configuration, model card và các file hỗ trợ.
- **Datasets:** dữ liệu, script/configuration và metadata để tải tập dữ liệu.
- **Spaces:** ứng dụng/demo tích hợp với model và dataset.

Một model repository có thể chứa nhiều file dung lượng lớn, ví dụ:

~~~text
config.json
tokenizer.json
model.safetensors
model-00001-of-00004.safetensors
model-00002-of-00004.safetensors
README.md
~~~

Một repository có thể có nhiều revision/branch/tag và commit hash. Vì vậy, model name đơn lẻ không đủ để tái hiện chính xác nội dung đã dùng. Hãy ghi repository ID, revision/commit hash, file names, file size và hash/digest nếu có.

### 5.2. Nexus hỗ trợ Hugging Face theo kiểu proxy

Tài liệu Sonatype hiện mô tả Nexus Repository 3 hỗ trợ **proxying Hugging Face models và datasets** trong self-hosted Community/Pro và Cloud. Ma trận format hiện hành đánh dấu Hugging Face là **proxy**, không có hosted/group. Điều này có nghĩa Nexus có thể tập trung truy cập và cache nội dung Hub theo proxy; không nên mô tả Hugging Face như Ansible/Alpine có thể publish model vào hosted hoặc gộp group. Xem [Hugging Face Repositories](https://help.sonatype.com/en/hugging-face-repositories.html) và [Formats matrix](https://help.sonatype.com/en/formats.html).

Ví dụ tên proxy:

~~~text
huggingface-models-proxy
~~~

Dùng endpoint được Nexus hiển thị sau khi tạo repository, không đoán path. Khi proxy cần truy cập private/gated model, cấu hình credential upstream và quyền Nexus phù hợp.

### 5.3. Hugging Face Git revision và cache

Hugging Face repository sử dụng Git revision identity. Nexus hỗ trợ giữ lại Git commit hashes khi cache các repository revision khác nhau, giúp phân biệt phiên bản nội dung. Khi tải, nên pin revision cụ thể thay vì luôn dùng branch động như main.

Dữ liệu tham chiếu nên ghi:

| Trường | Ví dụ |
| --- | --- |
| Repository ID | acme/vision-model |
| Revision | Commit hash đã phê duyệt |
| File | model.safetensors |
| Task/model family | Classification, embedding, generation... |
| Size | Kích thước thực tải |
| Hash | SHA-256 hoặc checksum quản trị |
| Nexus proxy | Tên repository được dùng |
| Cache state | Lần tải đầu hay cache hit |
| Access identity | Service account/consumer role |

Không lấy branch main làm version bất biến. Một commit hash giúp định danh revision, nhưng vẫn cần xác minh file bytes và access policy.

### 5.4. Cấu hình Bearer token

Tài liệu Sonatype ghi Hugging Face Bearer token authentication được hỗ trợ từ Nexus Repository **3.95**. Vì vậy, trước khi dùng token, xác nhận Nexus version đạt mốc hỗ trợ; repository proxy và identity được cấu hình đúng; token có quyền đọc model/dataset upstream nếu cần; client gửi token tới endpoint Nexus theo cơ chế Hugging Face tooling hỗ trợ; và không đưa token vào Git, Docker image hay log.

Với phiên bản cũ hơn, không suy luận rằng Bearer authentication đã được hỗ trợ chỉ vì Hugging Face CLI có thể login với Hugging Face Hub. Hãy dùng phương thức authentication được Nexus và client hỗ trợ. [Hugging Face Repositories](https://help.sonatype.com/en/hugging-face-repositories.html)

### 5.5. Client configuration và kiểm tra endpoint

Hugging Face client/library có cơ chế cấu hình endpoint Hub; tên biến môi trường và cách truyền credential phụ thuộc phiên bản thư viện. Khi triển khai, dùng phần **Configure Hugging Face with Nexus** và **Hugging Face CLI Usage** trong tài liệu Sonatype cho đúng bản Nexus. Lấy endpoint proxy từ UI, sau đó cấu hình client bằng biến/option được phiên bản huggingface_hub hỗ trợ.

Ví dụ về mặt ý tưởng:

~~~bash
# Endpoint minh họa: thay bằng URL Hugging Face proxy được Nexus công bố.
export HF_ENDPOINT="https://nexus.example.internal/repository/huggingface-models-proxy"

# Kiểm tra lệnh client và revision theo phiên bản huggingface_hub đang dùng.
hf download acme/vision-model config.json --revision <commit-hash>
~~~

Nếu CLI phiên bản đang dùng không nhận HF_ENDPOINT hoặc yêu cầu cấu hình endpoint qua API khác, theo tài liệu của client. Không giả định mọi request, đặc biệt các API tree/snapshot và download nhiều file, đều được hỗ trợ trên mọi Nexus/huggingface_hub version.

### 5.6. Xet và giới hạn protocol

Hugging Face đang dùng Xet cho một số luồng truyền file lớn. Trang tài liệu Sonatype hiện ghi hỗ trợ Hugging Face Xet đang được phát triển/sắp hỗ trợ. Do đó, trước khi nâng huggingface_hub hoặc dùng repo/model dựa trên luồng Xet, kiểm tra compatibility matrix và release notes đúng deployment. Nếu một endpoint metadata hoạt động nhưng tải file lớn thất bại, cần phân biệt API tree/snapshot, redirect, Xet transport và proxy cache.

Không khẳng định “Hugging Face model đã proxy được” đồng nghĩa mọi API, file lớn, LFS/Xet và mọi phiên bản client đều hoạt động. Thử các file thật của workload, revision cụ thể và kích thước đại diện. [Hugging Face Repositories](https://help.sonatype.com/en/hugging-face-repositories.html)

## 6. So sánh ba định dạng theo vòng đời

| Tiêu chí | Ansible | Alpine | Hugging Face |
| --- | --- | --- | --- |
| Đơn vị chính | Collection | APK package | Model/dataset repository file |
| Client | ansible-galaxy | apk | hf/huggingface_hub |
| Metadata | Galaxy collection metadata/API | APKINDEX và package metadata | Hub API, repo tree, revision |
| Integrity | Collection archive/signature theo flow hỗ trợ | RSA key/signature và APK verification | Git commit revision, checksum/file integrity |
| Hosted | Có | Có | Không theo ma trận hiện hành |
| Proxy | Có | Có | Có |
| Group | Có | Có | Không theo ma trận hiện hành |
| Publish nội bộ | Hosted collection | Hosted APK package | Cần luồng lưu trữ/đăng tải khác ngoài Nexus HF proxy |
| Vấn đề nổi bật | Collection dependency và Galaxy API | Version/channel/architecture/signing key | File lớn, revision, gated access, Xet/API support |

### 6.1. Chọn loại repository theo nhu cầu

- Nếu cần **phát hành collection nội bộ** và cài từ nhiều nguồn Ansible, thiết kế hosted + proxy + group.
- Nếu cần **mirror package Alpine**, cache upstream qua proxy; nếu cần package nội bộ, dùng hosted; group phù hợp cho endpoint apk thống nhất theo version/channel.
- Nếu cần **cache model/dataset từ Hub**, dùng Hugging Face proxy và pin commit. Nếu cần lưu trữ model artifact riêng do tổ chức build, đánh giá format/repository phù hợp khác hoặc object/model registry chuyên biệt; không giả định Hugging Face Nexus proxy là hosted model registry.

## 7. Quy trình tạo repository và chuẩn hóa vận hành

### 7.1. Preflight trước khi tạo

| Câu hỏi | Ý nghĩa |
| --- | --- |
| Nexus version nào? | Xác định Ansible/Alpine/HF capability và API hỗ trợ |
| Self-hosted hay Cloud? | Tính năng, network route và quyền quản trị có thể khác |
| Edition nào? | Kiểm tra ma trận format/enterprise support |
| Client/tool version? | Ansible 2.9+, apk-tools tương thích, Hugging Face Hub library |
| Upstream nào? | Galaxy server, Alpine mirror, Hugging Face Hub hoặc registry private |
| Repository type? | Hosted/proxy/group theo capability thật |
| Auth type? | Token/Basic/anonymous theo format và client |
| Trust/integrity? | Signature, public key, revision hash, TLS |
| Data size/lifecycle? | Collection nhỏ, APK, model nhiều GB |
| Owner và consumer? | Quyền upload, read, retention và incident contact |

### 7.2. Tạo repository theo format

Trong Administration → Repositories (tên menu có thể khác theo bản Nexus):

1. Chọn Create repository.
2. Chọn format tương ứng: Ansible, Alpine hoặc Hugging Face.
3. Chọn type được format hỗ trợ và phù hợp yêu cầu.
4. Đặt tên phản ánh upstream, version/channel hoặc namespace.
5. Với proxy, nhập remote storage/upstream và xác thực nguồn nếu cần.
6. Với Alpine hosted, cấu hình key/signing và metadata theo hướng dẫn.
7. Với Ansible hosted, quy định namespace/version và quy trình publish collection.
8. Với Hugging Face, cấu hình proxy, access credentials và phạm vi model/dataset.
9. Kiểm tra Blob Store, network/TLS và quyền read/write.
10. Lưu repository, kiểm tra trạng thái Online và chạy thử bằng client gốc.

Không sao chép các field Maven/NuGet sang format mới. Mỗi format có metadata, endpoint và cách client truy cập riêng.

### 7.3. Cấu trúc group và trust boundary

Ansible/Alpine group nên chỉ chứa các member cùng format và cùng phạm vi tin cậy. Ví dụ không ghép Alpine v3.20/main với edge/community thành một endpoint chung nếu consumer không được phép nhận package lẫn release/channel.

Tương tự, Ansible group không nên gộp collection nội bộ nhạy cảm với server upstream chưa được duyệt khi cùng namespace có thể bị trùng. Group giúp gom endpoint nhưng không tự tạo source-of-truth hoặc ngăn dependency confusion.

Hugging Face proxy không có group trong ma trận hiện hành, nên việc muốn một URL hợp nhất nhiều HF upstream phải được giải quyết theo cấu hình proxy/client hoặc kiến trúc khác được hỗ trợ, không tự tạo group giả định.

## 8. Authentication và authorization theo format

### 8.1. Ba lớp danh tính

Một luồng proxy có thể có:

~~~text
Client → Nexus:
  Consumer identity/token, quyền đọc repository Nexus

Nexus → Upstream:
  Nexus proxy credentials, quyền đọc upstream

Publisher → Nexus hosted:
  Publisher identity, quyền upload đúng repository
~~~

Không dùng một credential admin cho cả ba luồng. Nexus service account tokens có hỗ trợ Basic/Bearer khác nhau theo format và client; kiểm tra bảng hỗ trợ chính thức. Ví dụ tài liệu hiện hành ghi Alpine và Ansible hỗ trợ Basic theo client chuẩn, Hugging Face có Bearer từ Nexus 3.95. Xem [Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html).

### 8.2. Phân quyền gợi ý

| Vai trò | Ansible | Alpine | Hugging Face |
| --- | --- | --- | --- |
| Consumer | Read group | Read group | Read proxy |
| Publisher nội bộ | Upload hosted collection | Upload package hosted | Không publish vào HF proxy |
| Proxy operator | Quản lý upstream/proxy | Quản lý mirror, channel và key | Quản lý upstream/token |
| Security/key owner | Collection trust/signing theo flow | RSA private/public key lifecycle | Hub token, revision approval |
| Cleanup/operator | Retention theo collection/version | Retention theo package/release | Cache policy và disk usage |

Cấp quyền read/write tối thiểu. Quyền xóa và thay đổi key/proxy URL phải có phê duyệt riêng. Một service account consumer không cần quyền thay đổi repository hoặc publish artifact.

## 9. Metadata, integrity và source provenance

### 9.1. Ansible

Kiểm tra namespace, collection name, version, dependencies và archive. Khi có checksum/signature từ quy trình phát hành, lưu chúng cùng pipeline/build record. Đối chiếu collection archive tải qua hosted/group với archive được build trước upload.

### 9.2. Alpine

Kiểm tra Alpine version và channel; package name/version/release; architecture; APKINDEX tương ứng; RSA signing key và chữ ký index/package theo flow; hash của file .apk đã tải.

Không dùng --allow-untrusted như giải pháp vận hành để bỏ qua signature error. Nếu client không trust public key, điều tra key distribution và repo assignment.

### 9.3. Hugging Face

Kiểm tra repository ID và owner; revision/commit hash đã pin; file list và file size; hash của các file quan trọng nếu quy trình cung cấp; gated/private access policy; upstream token và Nexus consumer identity; client version/API endpoint và phương thức tải.

Một model card hoặc tên model không xác nhận byte của weights. Khi dùng production inference, ghi revision và hash để có thể truy nguyên file đã triển khai.

## 10. Cache, hiệu năng và retention

### 10.1. Khác biệt tải dữ liệu

| Format | Đặc trưng tải | Tác động cache |
| --- | --- | --- |
| Ansible | Collection archive thường nhỏ hơn model; metadata và dependency lookup quan trọng | Cache giúp runner không phải gọi Galaxy mỗi lần |
| Alpine | Nhiều package nhỏ, index theo version/channel/architecture | Metadata freshness và cache package ảnh hưởng apk update/add |
| Hugging Face | Model/dataset file có thể rất lớn và nhiều shard | Disk, bandwidth, concurrency và revision-aware cache rất quan trọng |

### 10.2. Cache hit không chứng minh upstream khỏe

Nếu một collection/APK/model file đã cache, client có thể tải được trong khi upstream đang lỗi auth/network. Kiểm tra cache miss bằng artifact/revision chưa được cache trong lab để xác nhận outbound thực tế.

Không xóa cache production để thử. Với Hugging Face, một model có nhiều shard và file lớn; cache miss hàng loạt có thể gây tải đáng kể lên upstream và Nexus storage.

### 10.3. Retention theo ý nghĩa artifact

- Ansible collection version đang được playbook sử dụng có thể cần giữ lại để tái hiện automation.
- Alpine package đang được base image hoặc release branch tham chiếu có thể cần giữ theo thời gian hỗ trợ.
- Hugging Face model revision đang chạy trong production phải được bảo vệ để rollback và tái lập inference.

Không chỉ dựa vào lượt download gần đây. Retention cần xét consumer thực, lock/revision, deployment hiện tại, backup, rollback và nghĩa vụ audit.

## 11. Troubleshooting theo định dạng

| Triệu chứng | Ansible | Alpine | Hugging Face |
| --- | --- | --- | --- |
| 404 | Sai Galaxy API base URL, collection không tồn tại, group thiếu member | Sai version/channel path hoặc APKINDEX/package không có | Sai repo ID, revision hoặc proxy endpoint |
| 401 | Token/credential client sai hoặc realm/auth không tương thích | Token/credential sai hoặc anonymous policy | Token Hub/Nexus sai, Bearer chưa được hỗ trợ trên version |
| 403 | Identity thiếu quyền read/upload | Thiếu quyền read/write hoặc policy key | Hub gated access, Nexus RBAC hoặc token scope |
| Metadata lỗi | Galaxy v3 response/dependency/version | APKINDEX không khớp package/channel | Repo tree/API/revision response không đầy đủ |
| Cài/tải lỗi | Collection dependency hoặc archive không hoàn chỉnh | apk-tools/client compatibility, signature | File lớn, redirect, revision/API hoặc Xet transport |
| Cache miss thất bại | Nexus không truy cập Galaxy upstream | Nexus không truy cập Alpine mirror | Nexus proxy không lấy được Hub file |
| Integrity/signature | Archive hash/signature theo quy trình | RSA trust key và APK verification | Commit/hash và file integrity |
| Version không đúng | Collection version/dependency constraint | Alpine release/channel/architecture | Branch động thay đổi, revision chưa pin |

### 11.1. Điều tra theo từng chặng

**Client → Nexus**

- Đúng endpoint và path chưa?
- TLS certificate có hợp lệ?
- Client gửi auth đúng phương thức?
- Identity có quyền read/upload?
- Request metadata hay file binary bị lỗi?

**Nexus repository**

- Repository Online?
- Đúng format và type?
- Hosted/proxy/group đã cấu hình member?
- Metadata/index được tạo/cập nhật?
- Cache có thể đang giữ not-found hoặc metadata cũ?
- Signing key/token/upstream credentials đúng?

**Nexus → upstream**

- DNS/TCP/TLS có hoạt động từ môi trường Nexus?
- Upstream yêu cầu token hoặc allowlist IP?
- Có redirect sang host khác?
- Có rate limit, quota hoặc file size limit?
- Model/revision/package thực sự tồn tại và được phép truy cập?

### 11.2. Lỗi chỉ xảy ra trên một client

Ghi phiên bản client và môi trường:

- ansible-galaxy --version
- Alpine release và apk --version
- hf --version hoặc phiên bản huggingface_hub
- URL endpoint đã bỏ secret.
- Repository/group được sử dụng.
- Revision/collection/package/version.
- HTTP status và thời điểm.
- Nexus log cùng cache state.

Không nâng cấp server hoặc thay đổi security realm trước khi xác định client version và request cụ thể.

## 12. CI/CD và quy trình publish/consume

### 12.1. Pipeline Ansible

~~~text
Checkout collection source
  → lint/test role, module, playbook
  → validate galaxy.yml và dependencies
  → ansible-galaxy collection build
  → upload archive vào Ansible hosted
  → cài thử qua Ansible group
  → verify version/content
  → ghi commit, archive hash và pipeline ID
~~~

### 12.2. Pipeline Alpine

~~~text
Build package trong môi trường Alpine phù hợp
  → kiểm tra package metadata và dependency
  → ký bằng key được quản lý
  → publish .apk lên Alpine hosted
  → xác minh metadata/index và signature
  → apk update/add từ group trên image test
  → ghi package/version/architecture/key ID
~~~

Private key ký package không nên nằm trong source repository. Dùng secret/key management, phân quyền và rotation có kiểm soát.

### 12.3. Pipeline Hugging Face

Nexus HF hiện là proxy theo format matrix. Một workflow tiêu thụ model có thể:

~~~text
Chọn model/revision đã review
  → xác định model ID, commit hash và file list
  → cấu hình Hugging Face client tới Nexus proxy
  → cấp credential read-only
  → tải file/shard
  → kiểm tra hash, size và metadata
  → ghi revision, Nexus endpoint, client version và pipeline ID
  → lưu manifest triển khai để tái hiện/rollback
~~~

Nếu cần publish model do tổ chức train, không upload vào Hugging Face proxy như thể đây là hosted. Đánh giá object storage hoặc artifact/model registry có hỗ trợ upload/versioning phù hợp.

### 12.4. Chất lượng và provenance

Mỗi pipeline cần lưu ít nhất:

| Trường | Ansible | Alpine | Hugging Face |
| --- | --- | --- | --- |
| Artifact identity | namespace.collection:version | package/version/release/arch | repo ID + commit revision |
| Source | Source control/upstream Galaxy | Build repo/upstream mirror | Hugging Face Hub |
| Destination | Hosted/group URL | Hosted/group URL | Proxy endpoint |
| Integrity | Archive hash/signature nếu có | APK/index signature và hash | Commit/hash/file manifest |
| Client version | ansible-galaxy | apk/apk-tools | hf/huggingface_hub |
| Pipeline | Build/test/publish ID | Build/sign/publish ID | Model approval/download ID |
| Owner | Automation team | OS/platform team | ML/model owner |

Không coi việc tải qua Nexus là bằng chứng artifact đã qua review. Cần kết hợp kiểm tra nguồn, signature/hash, license, vulnerability/malware review và owner approval theo mức độ rủi ro.

## 13. Bài thực hành: nhận diện và kiểm tra ba format

### 13.1. Bối cảnh lab

Một Nexus lab đã được nâng cấp tới phiên bản hỗ trợ các format trong phạm vi bài. Operator cung cấp:

~~~text
ansible-hosted
ansible-proxy
ansible-group

alpine-hosted
alpine-proxy
alpine-group

huggingface-proxy
~~~

Các tên chỉ là ví dụ; xác nhận format capability trước khi tạo repository thật.

### 13.2. Phần A — Ansible

1. Xác minh Ansible format và type hosted/proxy/group.
2. Kiểm tra upstream Galaxy URL của proxy.
3. Cài một collection public đã biết qua group.
4. Build một collection lab nội bộ.
5. Publish vào hosted theo endpoint/API được Nexus hướng dẫn.
6. Cài collection nội bộ qua group và xác minh namespace/name/version.
7. Thử consumer thiếu read privilege và publisher thiếu write privilege.

Lệnh mẫu:

~~~bash
ansible-galaxy collection install community.general \
  --server https://nexus.example.internal/repository/ansible-group/

ansible-galaxy collection list
~~~

### 13.3. Phần B — Alpine

1. Xác minh Alpine hosted/proxy/group và đúng version/channel.
2. Thêm URL group vào /etc/apk/repositories của Alpine test image.
3. Thêm public signing key đúng repository vào /etc/apk/keys/ nếu dùng signed metadata.
4. Chạy apk update và apk search.
5. Cài một package test.
6. Kiểm tra package/version/architecture và signature.
7. Thử sai channel hoặc thiếu public key trong lab để nhận diện lỗi.

Mẫu repository URL:

~~~text
https://nexus.example.internal/repository/alpine-group/v3.20/main
~~~

### 13.4. Phần C — Hugging Face

1. Xác minh Nexus version hỗ trợ Hugging Face proxy và authentication được yêu cầu.
2. Tạo proxy trỏ upstream theo hướng dẫn của phiên bản.
3. Chọn model public nhỏ hoặc file metadata test để xác nhận endpoint.
4. Cấu hình Hugging Face client bằng endpoint proxy được công bố.
5. Pin commit revision thay vì dùng branch động.
6. Tải một file, ghi revision, size và SHA-256.
7. Thử gated/private model chỉ trong môi trường có quyền, bằng token được cấp read-only.
8. Kiểm tra giới hạn API/file lớn/Xet theo client version; ghi rõ phần nào chưa được hỗ trợ.

Không dùng model có license hoặc access condition chưa được phê duyệt trong lab doanh nghiệp.

### 13.5. Ma trận nghiệm thu

| Tiêu chí | Ansible | Alpine | Hugging Face |
| --- | --- | --- | --- |
| Format đúng | Ansible Galaxy | Alpine/APK | Hugging Face |
| Capability đúng | Hosted/proxy/group | Hosted/proxy/group | Proxy |
| Client truy cập | ansible-galaxy | apk | hf/huggingface_hub |
| Metadata hoạt động | Galaxy v3 collection metadata | APKINDEX | Hub API/revision |
| Artifact tải được | Collection archive | .apk | Model/dataset file |
| Integrity được kiểm tra | Archive hash/signature nếu có | RSA/index/package trust | Commit và hash/file manifest |
| Authentication đúng | Token/anonymous theo policy | Token/anonymous theo policy | Basic/Bearer theo Nexus version |
| Nguồn được ghi nhận | Collection version/source | Release/channel/arch/source | Repo ID/commit/source |
| Cache miss test | Proxy upstream | Alpine mirror | Hub model/file |
| Owner/retention | Automation team | OS/platform team | ML/model owner |

### 13.6. Phiếu bằng chứng

~~~text
Nexus version/edition/deployment:
Repository format:
Repository name/type:
Client name/version:
Public endpoint (đã bỏ secret):
Upstream:
Repository/group members:
Identity/role:
Metadata/index result:
Artifact identity:
Revision/version/channel/architecture:
Downloaded filename(s):
Size:
SHA-256 or signature verification:
Cache hit/miss:
Nexus log evidence:
Client result:
Known limitations:
Owner:
Reviewer/date:
~~~

## 14. Câu hỏi tự đánh giá

1. Ansible Collection khác một file archive .tar.gz thông thường ở điểm nào?
2. Nexus hỗ trợ API nào để tích hợp Ansible Galaxy CLI?
3. Vì sao Ansible group có thể giúp thống nhất endpoint cài collection?
4. APKINDEX giữ vai trò gì trong Alpine repository?
5. Tại sao Alpine client cần tin public RSA key của repository?
6. Khác biệt giữa TLS certificate và package/index signing key là gì?
7. URL Alpine cần chứa những thành phần nào để tránh trộn version/channel?
8. Vì sao cần kiểm tra phiên bản apk-tools khi gặp lỗi metadata?
9. Hugging Face model repository có thể chứa những file nào và vì sao revision hash quan trọng?
10. Theo capability matrix hiện hành, Hugging Face Nexus hỗ trợ type repository nào?
11. Mốc Nexus nào được Sonatype nêu cho Hugging Face Bearer token authentication?
12. Vì sao không thể coi Hugging Face proxy là hosted model registry?
13. Điều gì có thể khiến metadata/API tải được nhưng file model lớn thất bại?
14. Vì sao cache hit không chứng minh upstream vẫn khỏe?
15. Những thông tin nào cần lưu trong CI để có thể tái hiện collection, Alpine package hoặc model revision đã triển khai?

**Tiêu chí hoàn thành:** người học nhận diện được cấu trúc và giao thức của Ansible Collections, Alpine APK và Hugging Face models/datasets; phân biệt chính xác hosted/proxy/group theo từng format; cấu hình được client gốc tới endpoint Nexus phù hợp; kiểm tra metadata, integrity, authentication và cache; đồng thời ghi nhận phiên bản, nguồn và giới hạn hỗ trợ trước khi đưa vào CI/CD.
