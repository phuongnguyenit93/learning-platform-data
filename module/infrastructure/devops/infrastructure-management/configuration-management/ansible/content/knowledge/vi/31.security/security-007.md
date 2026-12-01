# Xác minh nguồn role, collection và image trước khi sử dụng trong Ansible

## 1. Vì sao đây là bước bảo mật bắt buộc?

Ansible có thể tự động hóa cấu hình nhiều máy dựa trên **inventory**, **playbook**, **module**, **role**, **collection** và các **execution environment (EE)**. Điều này đem lại tính nhất quán nhưng cũng làm tăng *tầm ảnh hưởng* của một dependency không đáng tin cậy: một module độc hại hoặc một container image bị thay thế có thể chạy trên controller, trong môi trường thực thi hoặc tác động đến nhiều máy được quản lý khi playbook hoạt động với quyền cao.

Ví dụ: một kỹ sư tải role có tên gần giống role phổ biến; role đó chứa task gọi shell tải script bên ngoài. Nếu job template của AWX/Automation Controller có SSH credential dùng `become: true`, việc vô tình chạy role có thể khiến script được thực thi trên hàng chục máy production.

Trong chương **Bảo mật** của lộ trình Ansible, bài này tập trung vào kiểm tra **nguồn gốc (provenance)**, **tính toàn vẹn (integrity)**, **danh tính bên phát hành (authenticity)** và **mức rủi ro (risk)** trước khi cho phép một artifact đi vào playbook/role, collection hoặc image.

**Sau khi học, bạn có thể:**

- Phân biệt được các tầng tin cậy của role, collection, container image và image máy ảo.
- Kiểm tra namespace/owner, repository, phiên bản, commit/tag, dependency và hành vi mã nguồn trước khi nhận role.
- Biết **khi nào** Ansible Galaxy có thể kiểm tra chữ ký GPG của collection và khi nào phải dùng biện pháp khác.
- Ghim version/digest, dùng nguồn phân phối được duyệt, xây dựng bảng kiểm review và một pipeline với gate bảo mật.
- Xác minh image của Ansible Execution Environment, phân biệt digest, chữ ký, SBOM và quét lỗ hổng.
- Từ chối artifact đáng ngờ mà không phá cấu hình đang hoạt động hoặc vô hiệu hóa TLS/chữ ký để “cho qua”.

> **Nguyên tắc:** “Tải được”, “chạy được”, “có nhiều lượt download” và “không báo lỗ hổng” không đồng nghĩa với “đã chứng minh được nguồn đáng tin”. Một artifact đáng tin cần có **danh tính nguồn được phê duyệt**, **phiên bản xác định**, **bằng chứng toàn vẹn/xác thực tương ứng** và **kiểm thử hành vi**.

## 2. Bề mặt tấn công trong chuỗi cung ứng Ansible

Chuỗi cung ứng automation có thể hình dung như sau:

```mermaid
flowchart TD
    A["Repository playbook nội bộ"] --> B["requirements.yml: roles + collections"]
    B --> C["Galaxy / Automation Hub / SCM"]
    C --> D["Module / plugin / role code"]
    E["Registry container"] --> F["Execution Environment image"]
    D --> G["Ansible controller hoặc EE"]
    F --> G
    G --> H["Credential: SSH, WinRM, cloud, Vault"]
    H --> I["Managed hosts / Cloud APIs / Kubernetes"]
    J["AMI / VM template"] --> I
    K["Kiểm tra nguồn, version, signature, digest, policy"] -. "Gate" .-> C
    K -. "Gate" .-> F
    K -. "Gate" .-> J
```

Các cách làm sai thường gặp:

| Rủi ro | Ví dụ | Hậu quả |
| --- | --- | --- |
| **Typosquatting** | Chọn namespace/role có tên rất giống tên đã được duyệt. | Cài mã do bên khác phát hành. |
| **Dependency confusion** | Tên package/collection nội bộ bị phân giải sang public registry. | Lấy nhầm dependency do người ngoài kiểm soát. |
| **Tag bị thay thế** | Ghim Git tag hoặc Docker tag nhưng tag được sửa để trỏ nội dung mới. | Hai lần build cùng tag dùng mã khác nhau. |
| **Maintainer bị chiếm quyền** | Tài khoản phát hành role/collection bị lộ token. | Bản phát hành mới có thể độc hại dù namespace quen thuộc. |
| **Artifact bị sửa trên đường phân phối** | Tarball hoặc image bị thay đổi trong registry/mirror không tin cậy. | Mã không còn khớp bản được phê duyệt. |
| **Image nền cũ** | EE chứa hệ điều hành/package có CVE chưa xử lý. | Lỗ hổng ảnh hưởng job runner và dữ liệu job. |
| **Dependency bắc cầu** | Một collection kéo package Python/collection khác qua metadata. | Có code chưa review được cài vào EE. |
| **Đánh giá sai chữ ký** | Ký hợp lệ bằng một public key bất kỳ tự tải cùng artifact. | Chữ ký xác minh kỹ thuật được, nhưng chưa chứng minh người ký là publisher tin cậy. |
| **Quyền thực thi quá rộng** | Chạy role chưa review với `become` và cloud token production. | Một dependency có khả năng tác động nhiều tài nguyên. |

Đây là mối đe dọa ở **nguồn đầu vào**, không chỉ ở bước chạy job. Ansible Vault bảo vệ biến bí mật lúc lưu trữ; nó **không xác minh** role, collection hay image và không ngăn code được phép chạy sử dụng dữ liệu đã giải mã.

## 3. Bốn câu hỏi xác minh trước khi chấp nhận artifact

Một quy trình kiểm tra nên trả lời bốn câu hỏi độc lập:

1. **Nguồn này là ai?** Namespace, maintainer, tổ chức phát hành, URL repository/registry, tài khoản cloud owner và kênh phân phối có được phê duyệt không?
2. **Chính xác artifact nào?** Role/collection version hoặc Git commit nào; image tag/digest nào; VM image ID nào ở region/account nào?
3. **Nội dung có đúng với bản đã phê duyệt?** Chữ ký GPG/Sigstore có xác minh với public key hoặc identity **đã tin cậy từ trước** không; checksum có đến từ kênh độc lập không; manifest/file list có bị sửa không?
4. **Artifact có được phép thực thi trong môi trường đích?** Dependency tương thích, không có hành vi bất thường, không có lỗ hổng vượt ngưỡng, đã test trên môi trường giới hạn và phù hợp chính sách quyền?

| Bằng chứng | Chứng minh điều gì? | **Không** chứng minh điều gì? |
| --- | --- | --- |
| Version chính xác | Chọn bản release xác định theo metadata hiện có. | Không đảm bảo bản phát hành an toàn; một số tag có thể bị thay. |
| Git commit SHA | Chọn object Git với nội dung xác định theo hash. | Không chứng minh ai đã review hoặc commit đó an toàn. |
| SHA-256 checksum | Dữ liệu có khớp digest kỳ vọng. | Không chứng minh publisher nếu digest cũng lấy từ nguồn đã bị chiếm. |
| Chữ ký số hợp lệ | Artifact/manifest được ký bởi khóa/danh tính đã kiểm tra. | Người ký có thể vẫn phát hành code có lỗi hoặc có CVE. |
| SBOM | Liệt kê các thành phần/phụ thuộc mà công cụ tìm thấy. | Không chứng minh mọi component an toàn hoặc đầy đủ. |
| Vulnerability scan | Phát hiện lỗ hổng đã biết theo database và policy hiện tại. | Không loại trừ logic độc hại, backdoor hay zero-day. |
| Test Ansible/Molecule | Chứng minh behavior đo được trong môi trường test. | Không chứng minh provenance hay an toàn trên production. |

Không thay thế nhiều bằng chứng yếu bằng một nhãn “verified”. Nên áp dụng kết hợp kiểm tra nguồn, nội dung và hành vi.

## 4. Phân biệt role, collection, image và vị trí thực thi

**Role** chứa các task, handlers, templates, files, defaults và metadata để thực hiện một nhóm cấu hình. Một role lấy từ Galaxy hoặc Git có thể chứa `shell`/`command`, sửa `sudoers`, tải binary hoặc gọi API cloud.

**Collection** là gói namespaced có thể chứa roles **và** plugins như module, lookup, filter, connection, inventory, action. Plugin có thể chạy logic trên controller/EE ngay khi playbook sử dụng, không nhất thiết chỉ ở managed host.

**Container image** trong Ansible thường là **Execution Environment image**, chứa `ansible-core`, collections, Python libraries và system packages. Image này chạy automation trong AWX/Automation Controller hoặc `ansible-navigator`; nếu image không tin cậy, mã có thể truy cập dữ liệu job và credential được cấp cho job.

**VM image** như AWS AMI hoặc image máy ảo nội bộ là template cấp phát managed host. Nó có thể chứa user, dịch vụ, agent, khóa và cấu hình hệ điều hành. Kiểm tra image này khác kiểm tra image EE, vì chứng cứ nguồn thuộc cloud account/publisher hoặc image pipeline của tổ chức.

Một thay đổi nhỏ ở bất kỳ tầng nào có thể ảnh hưởng kết quả triển khai, nên pipeline phải biết **artifact cụ thể đã được chạy** thay vì chỉ lưu tên playbook.

## 5. Xác minh nguồn của role trước khi cài đặt

### 5.1. Thẩm định maintainer, repository và bản phát hành

Trước khi chấp nhận một role từ Galaxy hoặc repository Git:

- Đối chiếu **namespace và tên** với danh sách được phép dùng; chú ý ký tự gần giống, tên viết sai và fork không được phê duyệt.
- Kiểm tra liên kết repository gốc, chủ sở hữu, lịch sử commit và người phát hành. Số lượt download, sao hoặc badge chỉ là tín hiệu hỗ trợ, không phải bảo đảm tin cậy.
- Xem thời điểm phát hành gần nhất, chính sách bảo trì, mức hỗ trợ phiên bản Ansible/OS, changelog, license và issue bảo mật chưa được giải quyết.
- Đọc `meta/main.yml` để hiểu role dependencies, Galaxy metadata và hỗ trợ OS; không chỉ xem `tasks/main.yml`.
- Rà soát `handlers/`, `tasks/`, `templates/`, `files/`, `defaults/`, `vars/` và các script/binary đi kèm.
- Tìm thao tác chạy lệnh từ mạng, thay đổi SSH/sudo, tải artifact không xác minh, ghi credential hoặc gọi endpoint bên ngoài.
- Xác định cách test role với `--check --diff`, Molecule hoặc VM trước khi cho dùng với credential production.

Tên file chứa trong role có thể không nhạy cảm nhưng **logic xử lý** vẫn có khả năng tác động mạnh; kiểm tra source code là một phần của phê duyệt nguồn.

### 5.2. Ghim version trong requirements.yml

Ví dụ thư mục lab (chỉ minh họa sử dụng role có trên Galaxy):

```yaml
---
roles:
  - name: geerlingguy.apache
    version: "3.2.0"
```

Dùng bản đã được xác minh theo chính sách của bạn; phiên bản trong ví dụ là cú pháp mẫu, không phải lời khuyên triển khai nó trực tiếp lên production. Cài role vào thư mục tách biệt cho lab:

```bash
ansible-galaxy role install \
  -r requirements.yml \
  --roles-path ./vendor_roles

ansible-galaxy role list --roles-path ./vendor_roles
```

Có thể chọn từ Git repository với commit cụ thể, ví dụ **đường dẫn/commit giả lập**:

```yaml
---
roles:
  - name: organization.approved_role
    src: git+https://git.example.test/ansible/approved-role.git
    scm: git
    version: "0123456789abcdef0123456789abcdef01234567"
```

Commit `012345...` chỉ là placeholder: nếu không có commit đó trong repo, lệnh cài sẽ thất bại; người học phải thay bằng SHA commit đã được đội quản trị duyệt. Git commit giúp cố định object hơn branch mutable như `main`, nhưng **không chứng minh commit đó do đúng publisher đáng tin phát hành**.

Dùng `git ls-remote` để lấy hash không phải bước xác minh danh tính. Nếu publisher dùng **signed tag** hoặc **signed commit**, có thể kiểm tra bằng Git sau khi lấy repository trong môi trường review:

```bash
# Chạy trong một checkout lab của repository đã phê duyệt.
git verify-tag v1.2.3
git verify-commit 0123456789abcdef0123456789abcdef01234567
```

Hai lệnh trên chỉ thành công khi object thực sự có chữ ký hợp lệ và Git/GPG được cấu hình đúng; không phải repo nào cũng ký. Phải **xác nhận fingerprint/danh tính người ký qua kênh tin cậy**, không chỉ tin public key mới được tải cùng release. Đừng tự chạy ví dụ SHA giả như thể đó là commit thật.

### 5.3. Không đánh đồng role với signed collection

Không nên hướng dẫn “dùng `ansible-galaxy collection verify` để xác minh role cài từ Git”. `role` và `collection` là hai kiểu artifact khác nhau. Các tùy chọn chữ ký GPG được Ansible mô tả cụ thể cho **collections được phát hành qua distribution server hỗ trợ ký**; chúng không mặc định cung cấp kiểm chứng tương đương cho mọi role từ Galaxy hay Git.

Với role thiếu chữ ký đáng tin, chính sách an toàn có thể yêu cầu duyệt trực tiếp repository/commit, hash artifact qua kênh độc lập, mirror nội bộ đã thẩm định và test trong môi trường giới hạn; nếu không xác minh được nguồn, **không nâng quyền để chạy thử trên production**.

## 6. Xác minh collection trước khi sử dụng

Collection có thể chứa plugin chạy trên controller và code thực thi trên host/cloud API. Vì vậy cần đánh giá cả package metadata lẫn nội dung plugin.

### 6.1. Kiểm tra tên, phiên bản và dependency

Ví dụ `requirements.yml` tách phần collections:

```yaml
---
collections:
  - name: ansible.posix
    version: "==1.6.2"
    source: https://galaxy.ansible.com
```

`1.6.2` là version ví dụ; trước khi cài, đối chiếu sự tồn tại của release và khả năng tương thích với `ansible-core` trong project. Cú pháp `==` yêu cầu chính xác version thay vì chọn bản mới nhất trong khoảng. Với nhiều role và collection, file requirements cũng có thể chứa hai key `roles` và `collections`; theo tài liệu Ansible, có thể dùng `ansible-galaxy install -r requirements.yml` cho cả hai, nhưng các trường hợp chỉ định đường dẫn cài riêng có hạn chế nên thường **tách bước cài role và collection** trong CI để kiểm soát rõ ràng.

Các lệnh chỉ đọc đã cài:

```bash
ansible --version
ansible-galaxy collection list
ansible-doc ansible.posix.synchronize
```

`ansible-doc` xác minh plugin/module hiện có và hiển thị documentation, **không phải** bằng chứng cryptographic provenance. Sau khi tải về cần kiểm tra `galaxy.yml` hoặc metadata manifest, collection dependencies, plugin FQCN thực tế và những package Python/system phụ thuộc.

### 6.2. Cơ chế chữ ký GPG của Ansible Galaxy

Theo hướng dẫn **Ansible Community Documentation – Installing collections**, các distribution server **có hỗ trợ ký collection** có thể cung cấp chữ ký detached ASCII-armored cho `MANIFEST.json`. Ansible xác minh chữ ký của manifest rồi dùng manifest xác minh các file thuộc collection.

Luồng cần có:

1. Chọn **distribution server được duyệt** có hỗ trợ collection signing.
2. Lấy **public key của publisher/server** qua kênh tin cậy, đối chiếu fingerprint với chính sách tổ chức.
3. Import key vào một GnuPG keyring **riêng cho kiểm chứng collection**.
4. Cài collection với `--keyring` và policy yêu cầu có chữ ký hợp lệ.
5. Chạy lại lệnh `ansible-galaxy collection verify` để kiểm tra artifact đã cài khi cần.

Ví dụ **chỉ chạy khi đã có key được xác nhận và collection do server hỗ trợ ký phát hành**:

```bash
# Public key phải được nhận và xác minh fingerprint qua kênh tin cậy.
gpg --no-default-keyring \
  --keyring ~/.ansible/pubring.kbx \
  --import /secure/trust/collection-publisher.asc

gpg --no-default-keyring \
  --keyring ~/.ansible/pubring.kbx \
  --fingerprint

# Chọn đúng server nội bộ/trusted đã hỗ trợ signed collection.
ansible-galaxy collection install example_ns.example_coll \
  --server https://hub.example.test/api/galaxy/content/published/ \
  --keyring ~/.ansible/pubring.kbx \
  --required-valid-signature-count '+1'
```

`example_ns.example_coll` và URL `hub.example.test` chỉ là placeholder để diễn giải giao thức; không khẳng định server này tồn tại hoặc hỗ trợ chữ ký. Chỉ chạy trên collection/distribution server thật đã được phê duyệt. `+1` có ý nghĩa quan trọng: **nếu không có signature hợp lệ, phải fail**, không được âm thầm coi trường hợp không có chữ ký là đã xác minh thành công.

Sau khi cài có thể xác minh lại:

```bash
ansible-galaxy collection verify example_ns.example_coll \
  --server https://hub.example.test/api/galaxy/content/published/ \
  --keyring ~/.ansible/pubring.kbx \
  --required-valid-signature-count '+1'
```

Lệnh verify có thể cần truy cập distribution server để đối chiếu manifest; tùy phiên bản và chế độ offline, phạm vi xác minh có thể khác. **Không** coi “verify không báo lỗi” là chứng cứ nguồn đáng tin nếu chưa thiết lập đúng trusted key và policy.

### 6.3. Giới hạn rất quan trọng của chữ ký collection

Cơ chế GPG ở trên **không áp dụng cho mọi nguồn cài collection**. Theo tài liệu Ansible, chữ ký do người dùng cung cấp **không được dùng** để kiểm chứng collection cài trực tiếp từ Git repository, source directory, URL hay local tarball. Hỗ trợ ký của server cũng không có trên mọi distribution server.

Vì vậy:

- Collection từ **signed Galaxy/Automation Hub server**: dùng keyring và yêu cầu chữ ký thực sự hợp lệ theo policy.
- Collection từ **Git**: xác minh repository owner, commit hoặc signed tag, review source và build artifact qua pipeline được phê duyệt; không giả định `--signature` của Galaxy giúp xác minh đường Git.
- Collection dạng **tar.gz**: checksum từ kênh độc lập, signed release hoặc hệ thống artifact nội bộ; `ansible-galaxy collection verify` có giới hạn riêng với tarball và không đồng nghĩa signature verification cho tarball trực tiếp.
- Không giải quyết lỗi bằng `--disable-gpg-verify`, `--ignore-certs` hoặc bỏ qua các GPG status code như `BADSIG`. Cần điều tra lỗi key, artifact hoặc distribution server trước.

Quy trình phải ghi nhận rõ **điều gì đã được xác minh**. Một bản cài chưa có chữ ký có thể được chấp thuận qua một quy trình thay thế khắt khe hơn, nhưng không nên ghi trạng thái “GPG verified” khi không có bằng chứng đó.

## 7. Đọc metadata và mã nguồn của collection

Cần kiểm tra nội dung thực tế của collection chứ không chỉ tên/phiên bản:

| Khu vực | Kiểm tra gì? | Rủi ro ví dụ |
| --- | --- | --- |
| `galaxy.yml` / `MANIFEST.json` | Namespace, version, authors, dependencies, metadata. | Release giả, phụ thuộc bị thay thế. |
| `plugins/modules/` | Module chạy trên managed hosts, network/cloud action. | Lệnh ghi/xóa ngoài phạm vi, request tới endpoint khác. |
| `plugins/action/` | Code chạy ở controller khi task kích hoạt. | Truy cập file/credential local. |
| `plugins/lookup/` và `plugins/filter/` | Logic có thể thực thi khi render biến/template. | Gọi mạng, đọc môi trường hoặc xử lý dữ liệu nhạy cảm. |
| `plugins/inventory/` | Kết nối tới nguồn host động, parse dữ liệu. | Chọn nhầm production, gọi API ngoài ý muốn. |
| `plugins/connection/` | Cách mở phiên tới target. | Bỏ xác minh TLS/host key, logging secret. |
| `roles/` | Task, handlers, templates, script kèm theo. | Thay file SSH/sudo hoặc chạy URL không xác minh. |
| Python/system requirements | Package cần cài vào EE. | Version vulnerable, native extension không rõ nguồn. |

Các dấu hiệu cần review kỹ: `curl | bash`, `wget` tải file vào đường thực thi, `shell`/`command` không giới hạn input, `become: true` rộng, `no_log` được dùng để che thao tác không có lý do, tắt host key checking, thay file `/etc/sudoers` hoặc gửi token tới domain ngoài danh sách cho phép.

Không phải mọi use-case của `shell` hay `no_log` đều xấu. Phân tích dựa trên mục đích, dữ liệu đầu vào, quyền cần thiết và phép thử. Đặc biệt, phải review logic ở **đúng version/commit sẽ được cài**, không chỉ xem nhánh `main` hiện tại.

## 8. Container image của Execution Environment: điều gì cần xác minh?

Ansible Execution Environment (EE) là container image dùng để chạy job, thường chứa:

- `ansible-core` và `ansible-runner` hoặc thành phần thực thi phù hợp.
- Collections và role được đóng gói hoặc dùng trong job.
- Python packages, thư viện hệ điều hành, binary, certificate bundle và các plugin bổ sung.
- Base image có hệ điều hành và package manager riêng.

Nếu image bị thay, mã chưa được review có thể chạy trong môi trường có khả năng sử dụng credential của job. Vì vậy EE image phải được xem là **một artifact thực thi có đặc quyền theo ngữ cảnh job**, không chỉ là cách đóng gói tiện lợi.

### 8.1. Tag, digest và chữ ký là ba cơ chế khác nhau

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Image tag | `registry.example.test/automation/ee:1.4.0` | Tên dễ đọc, có thể được registry/publisher thay đổi để trỏ digest khác. |
| Image digest | `registry.example.test/automation/ee@sha256:<digest>` | Định danh nội dung manifest OCI cụ thể theo hash. |
| Chữ ký image | Cosign/Sigstore hoặc Podman simple signing theo policy. | Xác thực artifact tương ứng được ký bởi danh tính/khóa tin cậy nếu chính sách được thực thi. |
| SBOM | SPDX hoặc CycloneDX mô tả package. | Giúp điều tra dependency, license, CVE và thành phần. |
| Provenance attestation | Metadata về build source, workflow và builder. | Giúp truy nguồn quá trình tạo image; chỉ đáng tin khi danh tính/provenance được kiểm chứng. |

**Ghim digest không thay thế kiểm tra nguồn.** Digest giúp không lấy một manifest khác khi tag bị thay, nhưng nếu từ đầu bạn chấp nhận digest của image độc hại thì việc pin digest chỉ giúp tái tạo chính image độc hại đó. Cần gắn digest với publisher/build pipeline đã được phê duyệt.

Với image đa kiến trúc, một tag có thể trỏ **OCI index** chứa nhiều manifest theo kiến trúc (amd64/arm64). Khi audit, lưu cả digest reference dùng để pull và thông tin platform thực thi; đừng giả định hai kiến trúc nhận byte layers giống hệt nhau chỉ vì có cùng tag.

### 8.2. Đọc metadata image trước khi đưa vào EE

Trên máy kiểm tra có Podman và quyền truy cập registry được phê duyệt:

```bash
# Ví dụ tham khảo: thay bằng registry và artifact đã được duyệt.
podman pull registry.example.test/automation/ee-base:1.4.0

# Xem metadata của image đã tải.
podman image inspect registry.example.test/automation/ee-base:1.4.0

# Quan sát image và digest được ghi nhận sau pull.
podman images --digests
```

Các lệnh trên **chưa** tự chứng minh image được publisher tin cậy ký. Nếu đang dùng Podman signature policy, cần cấu hình trusted key và `policy.json` để pull được **kiểm tra chữ ký**. Không coi một lần `podman pull` thành công là xác nhận nguồn khi chính sách máy đang cho phép mọi image unsigned.

Các điểm cần thẩm định:

1. Registry hostname có thuộc allowlist? TLS và chứng chỉ registry được xác minh?
2. Repo/namespace có đúng đội phát hành, tên image có bị typosquatting không?
3. Version/digest có được phê duyệt cùng release note hoặc pipeline build không?
4. Base image có phải bản được tổ chức bảo trì và còn cập nhật không?
5. Image chạy bằng user nào, có entrypoint/script nào khác thường, có mount secret hoặc Docker socket không?
6. Image chứa phiên bản Ansible/collection/Python/system package nào; có CVE hoặc package ngoài danh sách không?
7. Quy trình quét, ký, attest và phát hành có bằng chứng gắn đúng digest không?
8. Controller/runner sau này **có thực sự enforce** chính sách xác minh image khi pull không?

## 9. Chữ ký image: đừng nhầm Cosign với GPG của Ansible Galaxy

Có nhiều hệ sinh thái ký image. Hai hướng thực tế là:

- **Cosign/Sigstore** với chữ ký OCI và tùy chọn attestations. Client dùng public key hoặc kiểm tra certificate identity/OIDC issuer theo policy để xác minh đúng publisher.
- **Podman/container image signature policy** (ví dụ chữ ký GPG kiểu simple signing do một registry/Automation Hub hỗ trợ), được enforce qua `policy.json` và khóa đáng tin.

Đây **không phải** cơ chế GPG cho `MANIFEST.json` của *Ansible collection*. Mỗi kiểu chữ ký cần công cụ, policy và trust root riêng.

### 9.1. Ví dụ Cosign với public key đã kiểm chứng

Nếu tổ chức phát hành image bằng Cosign và cung cấp public key qua kênh tin cậy, có thể minh họa bước xác minh **image theo digest**:

```bash
# Thay <APPROVED_DIGEST> bằng 64 ký tự hex thật đã được phê duyệt.
cosign verify \
  --key /secure/trust/ee-publisher.pub \
  registry.example.test/automation/ee@sha256:<APPROVED_DIGEST>
```

Lệnh trên chỉ mang tính minh họa, không thể chạy nguyên trạng với placeholder. Phải kiểm chứng **public key và fingerprint** từ policy/đầu mối phát hành có thẩm quyền, không lấy key không xác minh từ cùng một chỗ vừa tải image. Nếu publisher dùng **keyless signing**, phải dùng tùy chọn xác thực certificate identity và OIDC issuer phù hợp thay cho `--key`, theo chính sách Sigstore hiện hành.

Kết quả xác minh chữ ký chỉ nói lên mối liên hệ của artifact với key/identity đã tin cậy; vẫn cần quét vulnerability, kiểm tra dependencies và test hành vi.

### 9.2. Podman policy và Ansible Builder

Ansible Builder hỗ trợ image verification khi dùng **Podman**. Trong tài liệu Ansible Builder, `--container-policy` có các giá trị:

| Giá trị | Ý nghĩa | Dùng khi nào |
| --- | --- | --- |
| `ignore_all` | Sinh policy không xác minh chữ ký. | Chỉ trong tình huống thử nghiệm không nhạy cảm đã được đánh giá; không dùng làm chính sách production. |
| `system` | Dùng `policy.json` tại vị trí chuẩn của hệ thống theo cấu hình sẵn. | Máy build đã được quản trị và có policy tin cậy. |
| `signature_required` | Builder tạo policy từ cấu hình image để yêu cầu chữ ký khi build. | Muốn enforce signature theo cơ chế image/publisher được Builder hỗ trợ. |

Trên AAP 2.6, Private Automation Hub có khả năng ký Execution Environment images; client dùng Podman có thể thiết lập policy và public key để chỉ pull image có chữ ký được phép. Giao diện Hub báo image “Signed” cho biết trạng thái ký ở Hub, **không tự chứng minh mọi execution node đã enforce xác minh khi pull**. Cần kiểm tra chính client/runner/policy.

Ví dụ lệnh build EE dùng policy đã được cài đặt trên máy build:

```bash
ansible-builder build \
  --container-runtime podman \
  --container-policy system \
  --tag registry.example.test/automation/ee-web:1.4.0
```

**Điều kiện:** `policy.json` của hệ thống phải được cấu hình kiểm chứng các image nền với key/trust policy đã duyệt, registry có quyền truy cập phù hợp, và file `execution-environment.yml` hợp lệ. Nếu policy hệ thống chưa được thiết lập, chỉ dùng `--container-policy system` không tự tạo ra chính sách bảo mật.

Khi mirror một image đã ký sang registry khác, identity trong chữ ký có thể vẫn là **tên ở registry gốc**; tài liệu Builder có trường `signature_original_name` để mô tả trường hợp đó. Không vô hiệu hóa signature verification chỉ để vượt qua mismatch: cần thiết kế đúng identity và mirror được phép.

## 10. Ghim base image và dependency khi xây dựng Execution Environment

EE không chỉ chứa image nền; nó có thể cài **collection**, **Python dependencies** và **system packages** trong quá trình build. Một phiên bản collection được pin nhưng Python package không được pin vẫn khiến hai bản build sử dụng nội dung khác nhau.

Ví dụ cấu trúc dự án minh họa:

```text
ee-build/
├── execution-environment.yml
├── requirements.yml
├── requirements.txt
└── bindep.txt
```

`execution-environment.yml` theo **Ansible Builder definition version 3**:

```yaml
---
version: 3
images:
  base_image:
    # Giá trị dưới đây là placeholder minh họa, không phải digest thật.
    name: "registry.example.test/approved/ee-base:1.4.0@sha256:<APPROVED_DIGEST>"

dependencies:
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
```

Ví dụ `requirements.yml` dùng trong build:

```yaml
---
collections:
  - name: ansible.posix
    version: "==1.6.2"
  - name: community.general
    version: "==9.5.0"
```

Các version trên minh họa cú pháp pin; trước khi xây dựng cần xác nhận release tồn tại, có tương thích với bản `ansible-core` và có phương án xác minh nguồn. Không mặc định mọi collection trong public Galaxy có chữ ký GPG được cung cấp bởi server.

`requirements.txt` và `bindep.txt` cũng là đầu vào chuỗi cung ứng:

```text
# requirements.txt (minh họa - phải review và chọn phiên bản thực)
requests==2.32.3
```

```text
# bindep.txt (minh họa cho EE nền RPM, package phải có trên base image)
git
```

Với Python, có thể dùng lockfile có hash theo cơ chế `pip --require-hashes` trong quy trình phù hợp. Tuy nhiên Ansible Builder và tập phụ thuộc của collection cần được cấu hình cho phép kiểm soát thực sự; không giả định ghim một package là đã ghim toàn bộ cây phụ thuộc. Một build mới từ repo có thêm dependency sẽ cần review lại **transitive dependency**.

Sau khi có image chuẩn và pass kiểm thử, đẩy lên registry được duyệt, ghi nhận **digest sau push**, scan/report và ký artifact theo chính sách. Với Controller/AWX, chọn đúng EE image được phê duyệt cho job template hoặc organization; nếu có thể, tham chiếu theo digest hoặc version bất biến và enforce pull-policy. Không sử dụng tag `latest` làm bằng chứng bản nào đã thực thi.

## 11. VM image: xác minh nguồn AMI hoặc image máy chủ

“Image” còn có thể là **VM image/AMI**, không chỉ container EE. Khi Ansible tạo máy cloud, một AMI độc hại hoặc lỗi thời có thể chứa tài khoản backdoor, SSH key cố định, agent không rõ nguồn hoặc package bị cài thêm.

Các câu hỏi phải kiểm tra:

1. **Owner/publisher:** AMI thuộc AWS account ID nào? Có phải account chính thức của vendor hoặc image pipeline nội bộ?
2. **Region và ID:** AMI ID được kiểm chứng trong region cụ thể chưa? Đừng lấy một ID trên blog rồi giả định nó đáng tin trên mọi tài khoản/khu vực.
3. **Ngày tạo và trạng thái:** image đang available, còn được bảo trì, đã deprecated hay đã có bản thay thế bảo mật?
4. **Nguồn build:** có pipeline Packer/EC2 Image Builder hoặc quy trình kiểm chứng tạo image, log, signed provenance và SBOM không?
5. **Nội dung:** OS version, package updates, tài khoản/authorized_keys, cloud-init, agent monitoring, certificate trust, cấu hình SSH và audit policy.
6. **Quyền truy cập:** image có công khai ngoài ý muốn, có snapshot volume chứa dữ liệu/secret còn sót không?
7. **Kiểm thử:** có VM lab được dựng từ đúng image, kiểm tra boot, SSH, package, vulnerability và cleanup không?

Ví dụ lệnh **chỉ đọc** với AWS CLI (phải thay placeholder bằng AMI ID thật và dùng AWS profile được phép):

```bash
aws ec2 describe-images \
  --region ap-southeast-1 \
  --image-ids ami-0123456789abcdef0 \
  --query 'Images[].{Id:ImageId,Owner:OwnerId,Name:Name,State:State,Created:CreationDate,Arch:Architecture,Deprecated:DeprecationTime}' \
  --output table
```

Kết quả giúp kiểm tra owner ID, tên, trạng thái, thời gian nhưng **không chứng minh nội dung AMI an toàn**. Cần so account ID với danh sách publisher được duyệt, chấp nhận image theo pipeline riêng, rồi kiểm tra boot + Ansible connectivity và trạng thái hệ điều hành trên VM lab.

Nếu dùng image private của doanh nghiệp, quá trình “được tạo bởi account nội bộ” cũng không đủ: account/build pipeline có thể bị chiếm hoặc image đã bị thay đổi ngoài quy trình. Hãy giữ provenance và có cơ chế phê duyệt digest/snapshot/version thích hợp.

## 12. SBOM, quét CVE và kiểm thử hành vi

Sau khi xác minh nguồn và hash/chữ ký, tiếp tục kiểm tra thành phần và khả năng vận hành:

| Bước | Công cụ ví dụ | Kết quả cần lưu | Hạn chế |
| --- | --- | --- | --- |
| SBOM | Syft, builder metadata, công cụ quản trị dependency. | Danh sách package/libraries + phiên bản, định dạng SPDX/CycloneDX. | Không phải mọi thành phần đều phát hiện hoàn toàn. |
| Vulnerability scan | Trivy, Grype hoặc scanner tổ chức. | Lỗ hổng, severity, fixed version, exception được phê duyệt. | DB/CVE cập nhật theo thời gian; có false positive/negative. |
| Static analysis | `ansible-lint`, code review, kiểm tra YAML và shell. | Anti-pattern, hành vi nguy cơ cao, quy tắc policy. | Không tự phát hiện mọi logic độc hại. |
| Unit/role tests | Molecule, `ansible-playbook --syntax-check`. | Kết quả unit/role, idempotence, resource scope. | Container test không thay thế VM/systemd/network thật. |
| Runtime integration | Staging/VM/canary, test ứng dụng. | Kết nối, config, handler, health check và rollback. | Không thay thế nguồn gốc và signature validation. |

Ví dụ luồng kiểm tra một EE image đã được chọn đúng digest:

```bash
# Lệnh minh họa: thay tên/digest bằng artifact được phê duyệt.
trivy image \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  registry.example.test/automation/ee@sha256:<APPROVED_DIGEST>
```

`trivy` phải được cài trong môi trường kiểm tra; đặt ngưỡng severity và cách xử lý lỗ hổng theo policy của doanh nghiệp. Scanner phát hiện CVE đã biết không thể kết luận collection đã an toàn trước một backdoor không có CVE.

Các ngoại lệ (ví dụ CVE false positive hoặc thành phần không bị ảnh hưởng) phải có mã ticket, lý do, người duyệt, thời hạn và cách kiểm chứng, thay vì thêm `--exit-code 0` cho toàn pipeline để làm kết quả pass.

## 13. Hash và chữ ký: thực hành kiểm tra tính toàn vẹn

Trong các tình huống cần chuyển artifact qua mirror nội bộ hoặc lưu offline, có thể kiểm tra SHA-256:

```bash
# Trên Linux, sau khi file đã được nhận từ nguồn cho phép:
sha256sum approved-collection.tar.gz

# expected.sha256 phải được lấy qua kênh có xác thực độc lập.
sha256sum -c expected.sha256
```

Ví dụ `expected.sha256` có dạng:

```text
<64_HEX_CHARS_FROM_APPROVED_CHANNEL>  approved-collection.tar.gz
```

Đây chỉ là mô tả format; dòng có placeholder **không phải checksum hợp lệ**. Một checksum và artifact tải cùng từ mirror đã bị chiếm có thể bị sửa đồng thời; cần so với checksum đã được phê duyệt qua kênh khác hoặc một chữ ký số hợp lệ gắn với trust anchor.

**So sánh nhanh:**

- `SHA-256`: hash kiểm tra **toàn vẹn** so với giá trị kỳ vọng, không có thông tin danh tính publisher.
- `GPG signature`: có thể xác minh tính toàn vẹn và khóa ký, nhưng chỉ có ý nghĩa về publisher nếu fingerprint/chuỗi tin cậy được xác nhận.
- `Cosign/OCI signature`: liên kết chữ ký với image digest và danh tính theo cơ chế cụ thể; không thay thế policy/vulnerability scan.
- `Git commit hash`: xác định object, nhưng nguồn Git, xác thực repository và trạng thái review vẫn cần kiểm chứng.

Một trường hợp mẫu: bạn đã review Git commit A và nhận artifact từ CI build commit A. Chỉ nhìn số version “1.4.0” trong filename không đủ; phải liên kết artifact digest với commit A qua **signed provenance/CI record đáng tin**, nếu không một file khác vẫn có thể được đặt cùng tên.

## 14. Quy trình phê duyệt dependency trước khi nhập vào dự án

Một quy trình thực tế nên có **đầu vào rõ ràng và trạng thái phê duyệt** thay vì để từng kỹ sư tự cài version mới trên laptop.

### 14.1. Bảng kiểm theo loại artifact

| Bằng chứng | Role | Collection | EE/container image | VM image |
| --- | --- | --- | --- | --- |
| Nguồn/phạm vi sở hữu | Galaxy namespace hoặc Git org/repo. | Galaxy/Automation Hub namespace và publisher. | Registry, repository và nhóm phát hành. | Cloud account ID, pipeline và region. |
| Version cố định | Role release/tag hoặc commit. | Collection exact version/manifest. | Image digest đã được phê duyệt. | AMI ID/image version, snapshot và region. |
| Xác thực nội dung | Signed tag/commit hoặc checksum từ kênh tin cậy khi có. | GPG signature/manifest khi distribution server hỗ trợ; quy trình thay thế với Git/tarball. | Chữ ký OCI/GPG/Sigstore theo chính sách image; digest. | Provenance của pipeline tạo image, nguồn publisher, integrity metadata. |
| Review dependency | Role dependencies, script và task. | Galaxy dependencies, Python/system packages, plugin code. | Base image, layers, collections, Python/system packages. | OS packages, agents, startup scripts, tài khoản/SSH. |
| Thử trong môi trường cô lập | Molecule/VM và `--check` thích hợp. | Plugin test và playbook smoke test. | Chạy job với EE canary trong môi trường hạn chế. | Cấp VM lab rồi kiểm tra OS/network/Ansible. |
| Kết quả audit | Tên/commit/owner/reviewer. | FQCN/version/signing policy. | Registry@digest, signer, SBOM, CVEs. | Account, AMI ID, version, pipeline và test. |

**Chỉ sau khi có bằng chứng phù hợp**, artifact mới được đưa vào allowlist hoặc mirror nội bộ. Một artifact không có chữ ký không nhất thiết luôn bị cấm trong mọi tổ chức, nhưng phải có **ngoại lệ hoặc quy trình xác minh thay thế được duyệt**, được ghi đúng mức độ bảo đảm, không được giả vờ đã qua kiểm tra chữ ký.

### 14.2. Ma trận ra quyết định

```mermaid
flowchart TD
    A["Đề nghị thêm role / collection / image"] --> B{"Publisher/source có trong allowlist?"}
    B -->|Không| C["Dừng và yêu cầu thẩm định nguồn"]
    B -->|Có| D{"Version/digest/commit xác định?"}
    D -->|Không| E["Ghim bản đã duyệt trước khi build"]
    D -->|Có| F{"Có cơ chế xác thực bắt buộc theo policy?"}
    F -->|Có| G{"Chữ ký / trust identity hợp lệ?"}
    G -->|Không| H["BLOCK: không dùng artifact"]
    G -->|Có| I["Review dependency + CVE + behavior"]
    F -->|Không| J["Thực hiện xác minh thay thế được duyệt"]
    J --> I
    I --> K{"Đạt security gate và test?"}
    K -->|Không| L["Quarantine / sửa / xử lý ngoại lệ có duyệt"]
    K -->|Có| M["Mirror/approve + lưu bằng chứng"]
    M --> N["Cấu hình EE / playbook canary"]
```

Đừng bắt đầu bằng việc **chạy role đáng ngờ** chỉ để xem điều gì xảy ra. Kiểm tra metadata, repository và artifact trong môi trường review có ít quyền trước; nếu cần chạy thử, dùng lab/CI runner cô lập **không** có credential production hoặc quyền đến mạng nội bộ nhạy cảm.

## 15. Ví dụ pipeline kiểm soát nguồn Ansible

Giả sử một nhóm sử dụng role từ Git đã phê duyệt, collection từ signed Automation Hub và EE image từ private registry. Có thể tổ chức các gate theo thứ tự:

| Gate | Nội dung | Khi thất bại |
| --- | --- | --- |
| **1. Source policy** | So namespace, Git host, registry và cloud owner với allowlist. | Từ chối artifact không đúng nguồn. |
| **2. Version policy** | Chặn `latest`/`main` chưa duyệt; yêu cầu exact version/commit/digest. | Yêu cầu ghim bản cụ thể. |
| **3. Authenticity** | Kiểm tra chữ ký có trusted key/identity theo loại artifact, hoặc cơ chế thay thế đã duyệt. | Dừng; không tự tắt TLS hoặc GPG. |
| **4. Dependencies** | Rà soát cây phụ thuộc và package được builder tự cài. | Chặn dependency không được phép hoặc có thay đổi ngoài review. |
| **5. Vulnerability/SBOM** | Tạo SBOM, scan image/package, xét mức rủi ro và ngoại lệ. | Từ chối hoặc yêu cầu đánh giá có người phê duyệt. |
| **6. Behavior tests** | Syntax, lint, Molecule, unit/integration test trên môi trường giới hạn. | Dừng phát hành hoặc yêu cầu sửa playbook/role. |
| **7. Release & execution** | Build, sign, lưu digest/provenance và chạy canary; theo dõi job events. | Rollback/dừng rollout theo quy trình. |

Ví dụ một chuỗi lệnh **minh họa**, cố ý có placeholder; các phần xác minh phải dùng registry/key/artifact được quản lý thật:

```bash
set -euo pipefail

# 1. Xem công cụ đang chạy trong môi trường build.
ansible --version
ansible-galaxy collection list

# 2. Cài role đã được phê duyệt theo requirements và path riêng.
ansible-galaxy role install \
  -r requirements.yml \
  --roles-path ./vendor_roles

# 3. Cài collection từ distribution server đã hỗ trợ chữ ký.
ansible-galaxy collection install approved_ns.approved_coll \
  --server https://hub.example.test/api/galaxy/content/published/ \
  --keyring /secure/trust/galaxy-pubring.kbx \
  --required-valid-signature-count '+1'

# 4. Xác minh lại collection đã cài.
ansible-galaxy collection verify approved_ns.approved_coll \
  --server https://hub.example.test/api/galaxy/content/published/ \
  --keyring /secure/trust/galaxy-pubring.kbx \
  --required-valid-signature-count '+1'

# 5. Kiểm tra source/playbook và test role trên lab phù hợp.
ansible-playbook -i inventories/lab.ini playbooks/site.yml --syntax-check
ansible-lint
```

Các lệnh trên **không tạo một CI pipeline có thể chạy nguyên trạng**: `approved_ns.approved_coll`, host Automation Hub, keyring và đường dẫn project là placeholder; file `requirements.yml` phải mô tả những role đã được phê duyệt. Bước tải collection có signature sẽ **fail đúng thiết kế** nếu server không hỗ trợ ký hoặc key không khớp. Thay vì thêm `--disable-gpg-verify` để lách gate, phải xem lại nguồn artifact hoặc yêu cầu phê duyệt một quy trình thay thế.

Nếu dùng signed image, thêm bước xác minh **image theo digest** và chính sách pull của Podman/runner trước khi build/job. Nếu dùng Git dependency, thêm bước đối chiếu commit hoặc signed tag với trusted publisher; không dùng Galaxy signature verification để “bao phủ” đường Git.

### 15.1. Vì sao chọn fail-closed?

Đối với nguồn được yêu cầu ký, các trạng thái sau phải được xử lý là **chưa đạt**:

- Không có signature trong nguồn phân phối.
- Public key không nằm trong trust store được phê duyệt.
- Chữ ký sai, hết hạn hoặc key bị thu hồi theo policy.
- Version/digest được pull khác bản đã review.
- Scanner không truy cập được database hoặc bước scan không chạy nhưng pipeline vẫn tính pass.
- Code review phát hiện task ngoài phạm vi hoặc dependency trỏ tới domain không được phép.

Một pipeline “pass” khi tool kiểm tra chết giữa chừng không phải là một security gate đáng tin cậy. Cần phân biệt **scan pass** với **scan skipped/unavailable** và xác định policy khi nguồn dữ liệu tạm gián đoạn.

## 16. Dùng artifact đã duyệt trong AWX / Automation Controller

Khi chuyển từ CLI sang AWX/Automation Controller, chuỗi cung ứng còn một bước: **đảm bảo job thực thi đúng artifact** đã được thẩm định.

### 16.1. Project và nguồn playbook

- Project nên trỏ repository Git đã được kiểm soát branch protection, review và release.
- Trước khi cho job sử dụng, kiểm tra **SCM revision** cụ thể đã được đồng bộ; nhánh `main` có thể đổi sau review.
- Cấu hình project update và job template sao cho không âm thầm nhận commit chưa được phê duyệt trước khi chạy production.
- Với role/collection lấy ngoài repo, kiểm tra cách chúng được đóng gói vào EE hoặc tải trong project update; nguồn và version phải thống nhất với build được duyệt.

Không giả định “job template tên Deploy Prod” là bằng chứng logic playbook hay dependency không thay đổi. Xem job event/source revision, EE image thực tế, inventory, credential và quyền Execute theo run.

### 16.2. Execution Environment và registry

- Dùng registry/namespace đã duyệt, hạn chế registry credential theo nguyên tắc least privilege.
- Chọn image theo digest hoặc release bất biến, ghi lại image digest trong hồ sơ phát hành.
- Đảm bảo image đã ký và **runner/controller/container runtime** enforce policy khi pull. Việc UI hiển thị Signed ở Hub không thay cho kiểm tra client.
- Không cho user có quyền Execute mở rộng tùy ý chọn EE image không đáng tin, sửa inventory hay thêm credential theo cách vượt chính sách.
- Test một job canary với EE mới để kiểm tra Python/collections/plugins thực tế.

**Bảo vệ secret:** AWX/Controller có thể cấp SSH/cloud credentials cho job; role, collection plugin hoặc EE image có khả năng tiếp cận secret khi được phép chạy trong phiên job. Vault hoặc masked field không phải sandbox chống mã đã được tin cho chạy. Vì vậy **phê duyệt dependency là điều kiện tiên quyết**, không chỉ là bổ sung cho phân quyền RBAC.

### 16.3. Lưu bằng chứng sau mỗi job

Một bản ghi audit tối thiểu gồm: job ID, project SCM revision, inventory ID/nhóm host, job template version, execution environment image digest, Ansible/collection versions, signer hoặc nguồn phát hành đã kiểm tra, người/cơ chế phê duyệt và kết quả kiểm thử. Tránh lưu mật khẩu/secret trong log hoặc artifact; dùng `no_log: true` tại các task có dữ liệu nhạy cảm và phân quyền người xem job output.

## 17. Cập nhật định kỳ và phản ứng khi nguồn bị xâm phạm

**Pin phiên bản** giúp ổn định triển khai, nhưng không có nghĩa giữ một dependency có CVE mãi mãi. Cần lịch đánh giá cập nhật và một nhánh ứng phó khi có dấu hiệu publisher bị xâm phạm.

Quy trình cập nhật có kiểm soát:

1. Theo dõi advisory của Ansible, collection/role publisher, base image và vulnerability scanner.
2. Xác định phiên bản đang sử dụng và các job/EE bị ảnh hưởng.
3. Chọn bản thay thế được publisher phê duyệt, lấy metadata/chữ ký/digest qua nguồn tin cậy.
4. Review diff source, dependency, Python/system packages và thay đổi privilege.
5. Build EE/test role trên môi trường cô lập, thử canary và health check.
6. Ghi quyết định release mới, cập nhật pin và tài liệu phục hồi.
7. Thu hồi/loại bỏ artifact cũ khỏi đường sử dụng sau khi hoàn tất thay thế; lưu lại bằng chứng cần thiết theo retention policy.

Nếu **nghi ngờ nguồn bị chiếm quyền**:

- **Ngừng nhận bản mới** từ publisher/registry đang nghi ngờ và cô lập artifact chưa được phê duyệt.
- Tạm dừng job template/pipeline sử dụng artifact bị ảnh hưởng nếu có nguy cơ thực thi mã độc với credential mạnh.
- Xác định image digest/collection version/role commit thực sự đã chạy ở từng job, không chỉ tên tag.
- Rà soát log egress, thay đổi trên host, job events, và dấu hiệu rò rỉ credential theo quy trình incident response.
- **Xoay credential** đã có khả năng bị mã đáng ngờ tiếp cận; không đủ nếu chỉ rollback package/image.
- Xác minh nguồn sạch từ publisher/kênh độc lập trước khi phục hồi; có thể rebuild EE từ base image mới và dependency đã review.

Rollback từ image tag mới về tag cũ cũng cần kiểm tra digest và chữ ký của bản cũ: không được suy luận bản cũ an toàn chỉ vì “đã chạy được trước đây”.

## 18. Những lỗi và ngộ nhận thường gặp

| Biểu hiện | Ngộ nhận hoặc nguyên nhân | Cách xử lý đúng |
| --- | --- | --- |
| Role có nhiều lượt download nên được cho chạy production | Mức phổ biến không chứng minh danh tính hoặc review code. | Kiểm tra namespace, repo owner, commit/tag, task, dependencies và test. |
| Pin role `main` hoặc image `latest` rồi cho là reproducible | Branch/tag có thể đổi theo thời gian. | Ghim commit SHA, release được xác minh, image digest sau push. |
| `sha256sum -c` pass nhưng artifact vẫn nghi ngờ | Digest được lấy từ cùng nguồn bị chiếm. | Đối chiếu expected checksum từ kênh độc lập, signed metadata hoặc pipeline được phê duyệt. |
| GPG “Good signature” nhưng không rõ người ký | Public key không được đối chiếu fingerprint/danh tính. | Xác minh trust anchor; đánh giá key rotation/revocation. |
| Galaxy collection không có signature | Distribution server không hỗ trợ ký hoặc collection chưa được ký. | Không ghi “signed”; dùng nguồn khác hoặc quy trình thay thế có duyệt. |
| Collection từ Git không được verify bằng Galaxy GPG | `ansible-galaxy` không áp dụng cơ chế user signature giống signed server cho Git/tarball. | Xác minh Git signature/repository/commit và provenance riêng. |
| Tắt GPG/TLS để build qua được | Đang phá cơ chế kiểm tra nguồn. | Điều tra CA, keyring, server và policy; chỉ tạo ngoại lệ chính thức khi có cơ sở. |
| Image theo digest nhưng còn CVE nghiêm trọng | Digest xác định artifact, không kiểm tra mức an toàn. | Dùng SBOM/scan và policy xử lý CVE. |
| Quét lỗ hổng pass nhưng có script độc hại | Scanner CVE không phát hiện mọi logic hành vi. | Review source, behavior tests và giới hạn quyền. |
| EE image Signed trong Hub nhưng runner kéo unsigned image | Client chưa enforce policy hoặc đang dùng nguồn khác. | Kiểm tra Podman `policy.json`/registry identity tại môi trường thực thi. |
| CI collection version đúng nhưng job dùng bản khác | EE cũ, collection path khác hoặc project update tự đồng bộ thêm. | Ghi và đối chiếu EE digest/SCM revision/`ansible-galaxy collection list` trong đúng môi trường job. |
| AMI có tên “official” nhưng owner ID không khớp | Tên image có thể được bên khác đặt tương tự. | Xác minh owner account ID và pipeline phát hành. |
| Builder dùng image đã mirror nhưng signature name mismatch | Chữ ký gắn danh tính image gốc. | Thiết kế trust policy và `signature_original_name` đúng theo tài liệu, không tắt xác minh. |
| Runner test thất bại do package version mới | Dependency range quá rộng hoặc transitive deps thay. | Ghim tập dependency được duyệt, review diff và rebuild có kiểm soát. |
| Key bị thu hồi vẫn tiếp tục được chấp nhận | Trust store/cache/policy chưa được cập nhật. | Cập nhật trusted keys và kiểm chứng trạng thái signature theo quy trình incident. |

## 19. Bài tập thực hành không cần cấp quyền production

### Bài A — Thẩm định một role trước khi cài

Chọn **một role công khai cho phép review** do giảng viên hoặc nhóm platform duyệt. Không cài thẳng lên host production. Lập phiếu review gồm:

1. Namespace, role name, repository URL, publisher, license và release đang xem xét.
2. Version hoặc Git commit SHA **cụ thể**.
3. Các file trong `tasks/`, `handlers/`, `templates/`, `files/`, `meta/` có tác dụng gì.
4. Các lệnh `shell`, tải mã từ internet, quyền `become` hoặc sửa file hệ thống nào cần lý do.
5. Role dependencies và những package bên ngoài cần cài.
6. Kết quả `--syntax-check`, lint và Molecule/VM test nếu môi trường có sẵn.
7. Quyết định **Approve / Reject / Needs review** và lý do.

**Câu hỏi:** role có signed tag từ maintainer nhưng chứa script tải từ URL chưa có checksum thì đã đủ an toàn để chạy với credential production chưa? Giải thích vì sao chữ ký của tag chưa xác minh nội dung được tải động tại runtime.

### Bài B — Kiểm tra collection và giới hạn signature

Đọc documentation của một collection được phân phối qua Galaxy/Automation Hub. Ghi lại FQCN, version được duyệt, dependency và server phân phối. Trên một lab có **signed distribution server và public key đã được xác minh**, thực hành:

```bash
ansible-galaxy collection install namespace.collection \
  --keyring /secure/trust/pubring.kbx \
  --required-valid-signature-count '+1'

ansible-galaxy collection verify namespace.collection \
  --keyring /secure/trust/pubring.kbx \
  --required-valid-signature-count '+1'
```

Hai lệnh dùng `namespace.collection` giả lập, yêu cầu thay bằng FQCN thực và cung cấp đúng server hỗ trợ signed collections (ví dụ thông qua `--server` hoặc cấu hình Galaxy của lab). Nếu lab không có nguồn ký, **không tự tạo kết quả “verified”**; mô tả vì sao không thể thực hiện bài kiểm tra ký, rồi đề xuất quy trình thay thế kiểm tra nguồn/commit/repository.

**Câu hỏi:** có thể dùng cùng lệnh signature verification cho một collection cài từ Git commit không? Vì sao không?

### Bài C — Đọc và đánh giá danh tính của một image

Với một EE image từ registry lab được nhóm hạ tầng cho phép:

1. Ghi lại registry, namespace, image name và tag đang đề xuất.
2. Lấy image digest thật bằng công cụ registry/runtime.
3. Kiểm chứng chữ ký bằng **trust root đã được duyệt** nếu nguồn có ký. Ghi rõ Cosign/Sigstore hay cơ chế GPG/Podman đang dùng.
4. Tạo hoặc đọc SBOM, chạy scan CVE theo policy.
5. Kiểm tra image labels/entrypoint/user, package và Ansible version trong môi trường test.
6. Chạy job/`ansible-navigator` thử nghiệm với inventory không nhạy cảm; xác nhận dùng đúng image digest.
7. Ghi quyết định và những điều **chưa thể** xác minh.

**Câu hỏi:** vì sao chỉ ghim digest mà không biết ai đã xây image không đáp ứng yêu cầu provenance?

### Bài D — AMI chính thức hay chỉ có tên giống chính thức?

Cho hai hồ sơ AMI giả định cùng tên `ubuntu-base-secured` nhưng khác `OwnerId`. Đối chiếu owner account ID với danh sách được phê duyệt, region, CreationDate, package baseline và pipeline build. Chỉ chọn image khi đủ bằng chứng. Không tạo VM thực nếu chưa được cấp ngân sách/quyền.

**Câu hỏi:** một image tạo từ account nội bộ, nhưng không có build log/SBOM/kiểm thử và chứa secret cố định, có được chấp nhận chỉ vì owner account đúng không?

### Bài E — Thiết kế security gate cho Pull Request

Viết một workflow ở mức kế hoạch (không cần chạy CI thật) với các gate: kiểm tra nguồn, exact version/digest, signature policy, dependency audit, SBOM/CVE scan, syntax/lint, Molecule/VM và review trước khi canary. Dự kiến hành vi khi:

- Public key nhà phát hành không có trong trusted keyring.
- Collection không được ký mặc dù chính sách yêu cầu.
- Scanner không tải được vulnerability database.
- Tag image thay digest sau review.
- Test pass nhưng role có task tải script `latest.sh` từ bên thứ ba ở runtime.
- Dependency được phát hành bản vá khẩn cấp.

**Kết quả mong đợi:** Không có đường đi “skip lỗi và vẫn tự động deploy production” khi bằng chứng bắt buộc chưa đạt; các ngoại lệ có người duyệt, lý do, thời hạn và phương án giảm thiểu.

## 20. Checklist nghiệm thu trước khi sử dụng trong môi trường nhiều máy

Có thể dùng checklist sau trong Pull Request, change ticket hoặc form phê duyệt dependency:

| Nội dung | Điều kiện PASS | Nếu chưa PASS |
| --- | --- | --- |
| **Danh tính nguồn** | Publisher/namespace/owner/registry nằm trong allowlist. | Đưa artifact vào chờ thẩm định. |
| **Artifact cụ thể** | Đã xác định version, commit, SHA/digest hoặc AMI ID+owner phù hợp. | Không chạy mã hoặc image không xác định. |
| **Trust root** | Public key/certificate identity được xác nhận từ kênh đáng tin. | Không coi chữ ký là bằng chứng xác thực publisher. |
| **Signature đúng cơ chế** | GPG của signed collection, OCI/Podman/Cosign cho image khi policy yêu cầu. | Điều tra; không lách bằng cờ vô hiệu kiểm tra. |
| **Dependency tree** | Đã review role/collection dependencies, Python/system packages và base image. | Chặn bản build kéo dependency ngoài phạm vi. |
| **Source code behavior** | Không còn thao tác nguy cơ cao chưa giải thích/phê duyệt. | Review/loại bỏ hoặc cô lập. |
| **Vulnerability/SBOM** | Đạt threshold; mọi ngoại lệ có ticket, owner, hạn. | Không ghi “scan pass” nếu scanner chưa chạy. |
| **Kiểm thử** | Syntax, lint, role test, image/VM integration và canary tương ứng rủi ro. | Chưa cho chạy production. |
| **Quyền thực thi** | IAM/RBAC/credential/inventory chỉ đủ phạm vi cần thiết. | Giảm quyền, sửa template/policy. |
| **Bằng chứng và truy vết** | Có bản ghi signer, version/digest/commit, job source revision, người duyệt. | Không thể chứng minh artifact đã dùng là bản được review. |
| **Phục hồi** | Có rollback/replace/revoke credential và quy trình xử lý nguồn bị xâm phạm. | Chưa đạt readiness vận hành. |

Quy tắc ra quyết định nên được công bố rõ: **Pass** khi đủ bằng chứng; **Reject** khi bằng chứng sai hoặc có nguy cơ không được chấp nhận; **Quarantine/Needs review** khi thông tin chưa đầy đủ. Trong bối cảnh tự động hóa có quyền sửa nhiều host, tình trạng “không biết nguồn” không nên được chuyển thành “mặc định tin cậy”.

## 21. Câu hỏi tự đánh giá

1. Vì sao một role đã được tải từ Galaxy vẫn có thể gây rủi ro bảo mật?
2. Sự khác nhau giữa *authenticity*, *integrity* và *vulnerability status* là gì?
3. Git commit SHA và Git signed tag cung cấp những loại bằng chứng khác nhau thế nào?
4. `ansible-galaxy collection verify` có kiểm chứng được chữ ký GPG cho một collection cài trực tiếp từ Git/tarball không?
5. Trong chính sách bắt buộc signed collection, tại sao tùy chọn `--required-valid-signature-count '+1'` quan trọng?
6. Vì sao không nên bỏ qua trạng thái `BADSIG` hay `NO_PUBKEY` chỉ để pipeline tiếp tục?
7. Một Docker/OCI tag `1.4.0` khác image digest ở điểm nào?
8. Image đã ký bằng khóa không thuộc trust store được duyệt có thể được coi là an toàn không?
9. Vì sao một EE image pass CVE scan vẫn có thể chứa code nguy hiểm hoặc dependencies không phù hợp?
10. SBOM và provenance attestation bổ sung cho chữ ký số ra sao?
11. Để xác minh AMI, ngoài AMI ID cần đối chiếu thêm những thông tin nào?
12. Tại sao Ansible Vault không thay thế việc review role/collection/image?
13. Một job template chỉ có quyền Execute nhưng dùng credential production có thể tạo rủi ro gì khi image không được xác minh?
14. Nếu phiên bản dependency đang pin bị phát hiện có CVE nghiêm trọng, nên xử lý thế nào mà vẫn giữ quy trình nguồn tin cậy?
15. Điều kiện nào khiến security gate phải từ chối thay đổi dù build và test đều chạy thành công?

## 22. Tài liệu tham khảo

Các liên kết dưới đây tập trung vào tài liệu chính thức và hướng dẫn kiểm tra theo cơ chế phù hợp. Khi Ansible, collection, registry hoặc AAP được nâng cấp, cần đối chiếu **đúng version đang vận hành**.

- [Ansible Community Documentation — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): nguồn collection, version constraints, requirements, GPG signature verification và giới hạn theo distribution server.
- [Ansible Community Documentation — Verifying collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_verifying.html): `ansible-galaxy collection verify` và kiểm tra nội dung collection đã cài.
- [Ansible Community Documentation — Galaxy User Guide](https://docs.ansible.com/projects/ansible/latest/galaxy/user_guide.html): role từ Galaxy/Git, ghim version và commit.
- [Ansible Community Documentation — ansible-galaxy CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-galaxy.html): lệnh role/collection và các tùy chọn kiểm chứng.
- [Ansible Builder Documentation — Execution environment definition](https://docs.ansible.com/projects/builder/en/stable/definition/): cấu trúc `images`, dependency và chính sách ký image khi dùng Podman.
- [Ansible Community Documentation — Building an Execution Environment](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/build_execution_environment.html): build EE và kiểm tra image đầu ra.
- [Red Hat AAP 2.6 — Secure automation with container signing](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/administer-assembly_working_with_signed_containers): ký EE image trong Automation Hub, cấu hình khóa và chính sách xác minh của client.
- [Red Hat AAP 2.6 — Define and build execution environments](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/administer-define__create__and_build_execution_environments): base image, dependency và công cụ build.
- [Sigstore Documentation](https://docs.sigstore.dev/): Cosign, identity/certificate và kiểm tra chữ ký OCI.
- [Open Container Initiative — Image Specification](https://github.com/opencontainers/image-spec): image manifest, digest và multi-platform image index.
- [OWASP Software Supply Chain Security Guidance](https://owasp.org/www-project-software-supply-chain-security/): các nhóm rủi ro supply chain và biện pháp quản trị.
- [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final): tư duy kiểm soát nguồn phát hành, build và artifacts trong vòng đời phần mềm.

**Ghi nhớ:** Trước khi sử dụng một role, collection hoặc image trong Ansible, phải biết **ai phát hành**, **chính xác bản nào**, **bằng chứng xác thực/toàn vẹn nào có thể kiểm chứng** và **nội dung có an toàn cho phạm vi thực thi hay không**. Role nên được kiểm tra namespace, commit và code; signed collection phải được xác minh qua server/keyring hỗ trợ; EE image cần digest, nguồn ký, dependency và chính sách pull; VM image cần owner và provenance. Không dùng lỗi TLS/chữ ký hoặc thiếu bằng chứng làm lý do bỏ qua kiểm soát khi automation có thể tác động nhiều máy.
