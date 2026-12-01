# Cô lập quá trình build tài liệu cùng plugin MkDocs bên thứ ba

## 1. Mục tiêu bài học

TechDocs cho phép nhóm phát triển viết tài liệu bằng Markdown cùng repository của service, sau đó tạo website tĩnh để hiển thị trong Backstage. MkDocs cung cấp plugin để mở rộng quá trình build: tự sắp xếp navigation, tạo redirect, render sơ đồ, bổ sung macro hoặc xử lý nội dung theo quy tắc riêng của tổ chức. Khi dùng plugin bên thứ ba, nhóm platform phải quản lý cả dependency Python, cấu hình MkDocs và môi trường thực thi.

Một MkDocs plugin chạy trong quá trình sinh tài liệu. Plugin có thể đọc source tree, xử lý cấu hình do repository cung cấp, gọi mạng hoặc thực thi code. Vì vậy, việc cài plugin vào máy Backstage dùng chung hay cho phép mọi repository khai báo plugin tùy ý sẽ mở rộng đáng kể ranh giới tin cậy. Cần cô lập build, kiểm soát plugin được phép, cố định phiên bản dependency và tách quyền ghi storage khỏi môi trường chạy mã build.

Bài học thuộc chương **Vận hành TechDocs** của module **DEVOPS_BACKSTAGE**. Module xây dựng cổng thông tin lập trình viên, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ. Sau bài này, bạn có thể:

- Mô tả luồng Prepare, Generate và Publish của TechDocs.
- Phân biệt `techdocs.builder` với `techdocs.generator.runIn`.
- Giải thích cách MkDocs plugin bên thứ ba được cài đặt và nạp trong build runtime.
- Cấu hình custom Docker image cho TechDocs generator.
- Dùng `dangerouslyAllowAdditionalPlugins`, `defaultPlugins` và các allowlist liên quan đúng phạm vi.
- Chọn giữa build tại TechDocs backend và build trong CI/CD.
- Thiết kế môi trường build cô lập, giới hạn network, filesystem, credential và tài nguyên.
- Phân biệt MkDocs plugin chạy lúc build với TechDocs Addon chạy lúc đọc.
- Chẩn đoán plugin bị loại khỏi cấu hình, thiếu dependency, lỗi Docker và sai khác giữa local với CI.
- Xây dựng pipeline kiểm thử và publish tài liệu an toàn.

## 2. Luồng build TechDocs và ranh giới thực thi

### 2.1. Ba giai đoạn của TechDocs

Quy trình tạo tài liệu có ba giai đoạn:

1. **Prepare**: lấy source Markdown và cấu hình tài liệu từ repository được chỉ định bởi entity Catalog.
2. **Generate**: chạy MkDocs để tạo HTML tĩnh, CSS, JavaScript và các tài nguyên liên quan.
3. **Publish**: tải kết quả build lên storage mà Backstage có thể đọc.

Trong giai đoạn Generate, MkDocs nạp plugin đã được cài trong Python environment và được khai báo trong `mkdocs.yml`. Plugin có thể tham gia đọc file, tạo navigation, chuyển đổi Markdown, phát sinh trang hoặc tạo tài nguyên bổ sung. Vì vậy, đây là ranh giới thực thi code cần được bảo vệ.

```mermaid
flowchart LR
    A["Software Catalog entity"] --> B["Prepare"]
    B --> C["Repository source<br/>docs/ + mkdocs.yml"]
    C --> D["Isolated build runtime"]
    D --> E["MkDocs + TechDocs Core"]
    E --> F["Third-party plugins"]
    F --> G["Static HTML + assets"]
    G --> H["Publish"]
    H --> I["Object storage"]
    I --> J["TechDocs Reader"]
```

Annotation `backstage.io/techdocs-ref` trong `catalog-info.yaml` xác định nguồn tài liệu. Trong trường hợp thông thường, giá trị `dir:.` chỉ thư mục chứa `catalog-info.yaml`, `mkdocs.yml` và các file tài liệu cùng repository. Entity Catalog xác định namespace, kind và name để TechDocs lưu site đúng vị trí.

### 2.2. Phân biệt builder và generator runtime

Hai cấu hình thường bị nhầm lẫn:

| Cấu hình | Giá trị | Quyết định |
| --- | --- | --- |
| `techdocs.builder` | `local` hoặc `external` | Thành phần nào chịu trách nhiệm build và publish |
| `techdocs.generator.runIn` | `docker` hoặc `local` | Nếu backend build, MkDocs chạy trong Docker hay environment của backend |

Với `builder: local`, TechDocs backend thực hiện Generate và Publish khi người dùng mở trang tài liệu theo build strategy mặc định. `generator.runIn: docker` chạy MkDocs trong TechDocs container; `runIn: local` chạy MkDocs trong môi trường của tiến trình backend.

Với `builder: external`, backend không tự Generate và Publish theo build strategy mặc định. CI/CD của repository chịu trách nhiệm chạy TechDocs CLI, sau đó đưa site lên storage. Backend chủ yếu đọc static site để phục vụ TechDocs Reader.

**Cô lập build không đồng nghĩa chỉ đặt `builder: local`.** Cần xác định rõ code plugin sẽ chạy trong Docker container riêng, runner CI tạm thời hay trực tiếp trong tiến trình backend.

### 2.3. MkDocs plugin và TechDocs Addon

| Thành phần | Thời điểm chạy | Phạm vi tác động | Ví dụ |
| --- | --- | --- | --- |
| MkDocs plugin | Build time | Source tree, cấu hình MkDocs, output HTML | Tạo navigation, redirect, render nội dung |
| Markdown extension | Build time | Chuyển đổi Markdown thành HTML | Mermaid, admonition, cú pháp mở rộng |
| TechDocs Addon | Read time | Giao diện TechDocs Reader trong trình duyệt | Bổ sung React component, thông tin động |

Nếu cần tạo trang tĩnh hoặc thay đổi nội dung trong lúc build, MkDocs plugin là lựa chọn phù hợp. Nếu cần hiển thị dữ liệu động từ Backstage API hoặc thêm tương tác vào Reader, hãy đánh giá TechDocs Addon trước. Addon chạy ở frontend và có mô hình quyền khác với plugin Python chạy trong generator; cả hai vẫn cần review và kiểm soát dependency riêng.

## 3. Cài plugin trong đúng môi trường build

### 3.1. Xác định Python distribution và plugin ID

Một MkDocs plugin thường có hai tên:

- Tên package/distribution cài bằng `pip`.
- Tên plugin ID khai báo trong `mkdocs.yml`.

Hai tên này không nhất thiết giống nhau. Hãy đọc tài liệu của plugin để xác định chính xác cả hai, các dependency hệ thống, phiên bản Python và các tùy chọn cấu hình.

Ví dụ với `mkdocs-awesome-pages-plugin`:

```bash
pip install mkdocs-awesome-pages-plugin
```

Trong `mkdocs.yml`, plugin được khai báo bằng ID tương ứng:

```yaml
site_name: payments-api
docs_dir: docs

plugins:
  - techdocs-core
  - awesome-pages

nav:
  - Home: index.md
```

Việc cài package mới chỉ làm plugin có mặt trong Python environment. Plugin vẫn cần được khai báo trong cấu hình MkDocs hoặc được thêm bằng cấu hình default plugin của TechDocs. Ngược lại, chỉ ghi plugin ID trong `mkdocs.yml` mà không cài package sẽ dẫn tới lỗi không tìm thấy plugin.

### 3.2. Cài plugin khi build bằng CI/CD

Nếu CI chạy `@techdocs/cli` trực tiếp trong runner, cài plugin vào đúng runtime đang chạy CLI. Có thể cài dependency bằng requirements file đã pin phiên bản:

```text
mkdocs-awesome-pages-plugin==<approved-version>
```

Sau đó tạo environment riêng cho job và chạy CLI với `--no-docker` để sử dụng package đã cài trong environment đó:

```bash
python -m pip install --requirement requirements-techdocs.txt
npm install --global @techdocs/cli
techdocs-cli generate --source-dir . --output-dir ./site --no-docker --defaultPlugin awesome-pages
```

`--no-docker` có nghĩa engine và plugin chạy trong environment hiện tại của runner. Đây là lựa chọn hữu ích khi CI đã tạo container/job environment riêng và muốn kiểm soát dependency tại đó. Không nên dùng nó để chạy plugin trực tiếp trên một Backstage server dùng chung hoặc máy build có credential rộng.

Tùy cách tổ chức repository, `--defaultPlugin` có thể được dùng để thêm plugin mặc định cho lần build và đưa plugin đó vào tập được phép. Hãy kiểm tra output cấu hình và đảm bảo package tương ứng đã được cài. Nếu plugin chỉ được phép ở một số dự án, giới hạn lệnh này trong job/build profile của các dự án đó.

### 3.3. Cài plugin trong Docker image riêng

Nếu TechDocs backend hoặc TechDocs CLI chạy generator trong Docker, plugin phải nằm trong image được dùng cho build. Có thể tạo image kế thừa từ TechDocs container:

```dockerfile
FROM spotify/techdocs:<pinned-techdocs-version>

COPY requirements-techdocs.txt /tmp/requirements-techdocs.txt

RUN pip install --no-cache-dir \
    --requirement /tmp/requirements-techdocs.txt
```

Ví dụ `requirements-techdocs.txt`:

```text
mkdocs-awesome-pages-plugin==<approved-version>
```

Build và publish image nội bộ:

```bash
docker build -t registry.example.com/platform/techdocs-mkdocs:<image-version> .
docker push registry.example.com/platform/techdocs-mkdocs:<image-version>
```

Image phải tương thích với phiên bản TechDocs container, MkDocs, Python và các dependency mà plugin yêu cầu. Pin cả base image lẫn package version; trong pipeline nghiêm ngặt, dùng image digest và lock file có hash để build có thể tái lập.

Không nên cài package động từ PyPI trong mỗi lần người dùng mở trang TechDocs. Việc build image trước giúp kiểm tra dependency, quét lỗ hổng và review thay đổi trước khi đưa vào môi trường vận hành.

### 3.4. Chọn môi trường cài đặt theo build mode

| Build mode | Nơi cài plugin | Cấu hình chọn runtime |
| --- | --- | --- |
| Backend local + Docker | Custom TechDocs image | `techdocs.generator.dockerImage` |
| Backend local + local runtime | Python environment của Backstage backend | `techdocs.generator.runIn: local` |
| CI + Docker | Custom image được CLI sử dụng | `techdocs-cli generate --docker-image ...` |
| CI + `--no-docker` | Python environment của CI runner/job | `techdocs-cli generate --no-docker` |

Một lỗi phổ biến là cài plugin trong container của Backstage nhưng generator thực tế chạy ở container `spotify/techdocs` khác. Cũng có thể xảy ra chiều ngược lại: plugin đã cài trong custom image nhưng backend vẫn chạy generator local. Luôn kiểm tra chính xác environment thực thi MkDocs.

## 4. Cho phép plugin trong TechDocs

### 4.1. Allowlist mặc định

TechDocs kiểm tra các plugin được khai báo trong `mkdocs.yml`. Allowlist mặc định hiện hành gồm:

- `techdocs-core`
- `search`
- `material/search`
- `redirects`
- `group`
- `material/group`

Plugin nằm ngoài danh sách mặc định sẽ bị loại khỏi cấu hình trước khi build và TechDocs ghi warning. Hành vi này được đưa vào từ thay đổi breaking của `@backstage/plugin-techdocs-node` 2.0.0, thuộc đợt phát hành Backstage v1.55.0.

Vì vậy, khi nâng cấp Backstage, một plugin từng chạy được có thể đột nhiên biến mất khỏi build. Hãy kiểm tra warning trong log và cập nhật allowlist có chủ đích.

### 4.2. Cho phép plugin bổ sung khi backend build local

Trong `app-config.yaml`, có thể khai báo các plugin đã được kiểm duyệt:

```yaml
techdocs:
  builder: local
  generator:
    runIn: docker
    dockerImage: registry.example.com/platform/techdocs-mkdocs:<image-version>
    mkdocs:
      dangerouslyAllowAdditionalPlugins:
        - awesome-pages
```

`dangerouslyAllowAdditionalPlugins` mở rộng allowlist của TechDocs. Chỉ thêm plugin đã được review trong môi trường của tổ chức. Tài liệu chính thức lưu ý MkDocs plugin chạy trong quá trình Generate và có thể gọi ra ngoài hoặc thực thi code; cần audit cả plugin lẫn mọi option mà tác giả tài liệu có thể truyền trong `mkdocs.yml`.

Đây là cấu hình ở phạm vi TechDocs backend, không phải một danh sách quyền riêng cho từng entity. Nếu nhiều team có thể gửi cấu hình tài liệu vào cùng một Backstage instance, cần cân nhắc ranh giới tin cậy của toàn bộ nhóm repository được build.

### 4.3. Dùng defaultPlugins khi plugin là tiêu chuẩn chung

`defaultPlugins` tự động thêm plugin vào cấu hình của mọi site và cũng tự động cho phép plugin đó:

```yaml
techdocs:
  generator:
    mkdocs:
      defaultPlugins:
        - techdocs-core
        - awesome-pages
```

Cách này phù hợp khi tổ chức thực sự muốn plugin xuất hiện ở tất cả site và image/runtime đã cài plugin. Nếu plugin chỉ phục vụ một số repository, không nên đưa vào `defaultPlugins` toàn cục vì mọi build sẽ có plugin đó và phải chấp nhận cùng ranh giới tin cậy.

Khi dùng TechDocs CLI, option `--defaultPlugin` thực hiện việc thêm và cho phép plugin cho lần Generate. Cấu hình cụ thể cần khớp với phiên bản CLI mà pipeline đang cài.

### 4.4. Phân biệt plugin allowlist với top-level keys

Một số plugin yêu cầu cấu hình MkDocs ở cấp cao nhất, ví dụ `hooks`. TechDocs cũng kiểm tra các top-level key của `mkdocs.yml`. Có thể cho phép key bổ sung bằng:

```yaml
techdocs:
  generator:
    mkdocs:
      dangerouslyAllowAdditionalKeys:
        - hooks
```

Các key này được chuyển qua mà không được TechDocs validation kiểm tra. Chỉ cho phép key thực sự cần thiết sau khi đọc tài liệu plugin và review cách plugin xử lý cấu hình. Khi dùng CLI, tùy chọn tương ứng là `--dangerouslyAllowAdditionalKeys`.

Không mở rộng danh sách key theo kiểu cho phép mọi cấu hình tùy ý. Mỗi key được thêm vào làm tăng số loại dữ liệu mà repository có thể đưa vào quá trình build.

### 4.5. Markdown extensions có allowlist riêng

Markdown extension không phải MkDocs plugin. TechDocs có allowlist riêng cho `markdown_extensions`; ngoài nhóm mặc định, extension khác có thể bị loại khỏi cấu hình và phát warning.

Với extension bổ sung, cấu hình backend có thể dùng:

```yaml
techdocs:
  generator:
    mkdocs:
      dangerouslyAllowAdditionalExtensions:
        - markdown_inline_mermaid
```

TechDocs CLI có option `--dangerouslyAllowAdditionalExtensions`. Ví dụ `markdown-inline-mermaid` cần package và dependency tương ứng trong generator image/runtime, khai báo trong `markdown_extensions`, rồi được cho phép qua extension allowlist. Không thêm tên extension vào `dangerouslyAllowAdditionalPlugins` vì đó là hai loại extension point khác nhau.

### 4.6. Kiểm tra cấu hình plugin theo đúng phiên bản

Trước khi bật plugin, hãy xác minh:

1. Plugin hỗ trợ phiên bản MkDocs/Python đang dùng.
2. Package đã được cài trong image hoặc runner thực tế.
3. Plugin ID trong `mkdocs.yml` chính xác.
4. Plugin có trong allowlist hoặc được thêm bằng cấu hình phù hợp.
5. Các top-level key và Markdown extension mà plugin cần đã được cho phép riêng.
6. Cấu hình plugin không chứa lệnh, URL hoặc path vượt ra ngoài phạm vi build được cấp.
7. Plugin không phụ thuộc package hệ thống bị thiếu trong container.

## 5. Chọn chiến lược build để cô lập plugin

### 5.1. Backend local với Docker generator

Cấu hình Basic có thể dùng backend local và Docker generator:

```yaml
techdocs:
  builder: local
  generator:
    runIn: docker
    dockerImage: registry.example.com/platform/techdocs-mkdocs:<image-version>
    mkdocs:
      dangerouslyAllowAdditionalPlugins:
        - awesome-pages
  publisher:
    type: local
```

Khi người dùng mở TechDocs page, backend Prepare source, chạy generator container, rồi Publish output. Custom image cung cấp plugin đã được cài sẵn.

Ưu điểm là cấu hình đơn giản và phù hợp thử nghiệm hoặc tổ chức nhỏ. Tuy nhiên, build được kích hoạt từ luồng phục vụ TechDocs, vì vậy cần cân nhắc tải tài nguyên, số lần build, độ tin cậy của source và quyền truy cập của backend tới Docker daemon.

`generator.runIn: docker` tạo môi trường dependency riêng cho generator, nhưng không tự động bảo đảm sandbox an toàn tuyệt đối. Quyền Docker daemon, volume mount, network, user và quyền của container vẫn cần được cấu hình theo chính sách hạ tầng.

### 5.2. CI/CD external builder

Với hệ thống production, Backstage khuyến nghị build tài liệu trong CI/CD và chuyển TechDocs backend sang external mode. Pipeline của repository chạy Generate/Publish; Backstage đọc site tĩnh từ storage.

Cấu hình backend:

```yaml
techdocs:
  builder: external
  publisher:
    type: googleGcs
```

Khi `builder` là `external`, backend không chạy generator theo build strategy mặc định. `generator.runIn` và `generator.dockerImage` của backend không quyết định image CI đang sử dụng; pipeline phải tự chỉ định runtime cho TechDocs CLI.

Chiến lược này tách tải build và dependency plugin khỏi Backstage runtime. Có thể cấp runner, image và quyền riêng cho từng nhóm repository; đồng thời chỉ cấp credential publish ở giai đoạn cần ghi storage.

### 5.3. CI dùng custom Docker image

Ví dụ pipeline rút gọn:

```bash
npm install --global @techdocs/cli

techdocs-cli generate \
  --source-dir . \
  --output-dir ./site \
  --docker-image registry.example.com/platform/techdocs-mkdocs:<image-version> \
  --defaultPlugin awesome-pages

techdocs-cli publish \
  --publisher-type googleGcs \
  --storage-name "$TECHDOCS_BUCKET" \
  --entity default/Component/payments-api
```

Image được truyền qua `--docker-image` và phải chứa plugin. `--defaultPlugin` thêm và cho phép plugin cho lần build theo cấu hình CLI. `--entity` cần dùng đúng entity triplet của Catalog; namespace, kind và name phải khớp entity được tài liệu hóa.

Trong pipeline thực tế, nên tách Generate và Publish thành hai job/stage nếu có thể. Generate chạy với source và dependency cần thiết; Publish chỉ nhận artifact đã tạo và mới được cấp quyền ghi storage.

### 5.4. CI dùng --no-docker

Nếu CI runner đã là container/job environment tạm thời và cài đủ dependency, có thể chạy:

```bash
python -m pip install --requirement requirements-techdocs.txt
npm install --global @techdocs/cli

techdocs-cli generate \
  --source-dir . \
  --output-dir ./site \
  --no-docker \
  --defaultPlugin awesome-pages
```

`--no-docker` chạy engine và plugin trong environment hiện tại. Đây không phải chế độ sandbox của TechDocs; runner/job phải cung cấp isolation. Tránh chạy lệnh này trên máy dùng chung hoặc runner tồn tại lâu có nhiều credential.

### 5.5. So sánh chiến lược

| Tiêu chí | Backend local + Docker | CI/CD external + Docker | CI/CD external + no-docker |
| --- | --- | --- | --- |
| Nơi chạy plugin | TechDocs container do backend gọi | Container image trong CI | Environment của CI runner |
| Dependency | Custom `dockerImage` | Image chỉ định cho CLI | requirements/lock file của job |
| Cô lập với Backstage backend | Tốt hơn chạy local trong backend process, tùy cấu hình container | Tách biệt rõ khỏi backend | Tách biệt nếu runner/job được cô lập |
| Thời điểm build | Theo yêu cầu TechDocs | Theo pipeline | Theo pipeline |
| Credential publish | Backend có quyền publisher | Có thể tách riêng ở stage Publish | Có thể tách riêng ở stage Publish |
| Phù hợp | Thử nghiệm, nhóm nhỏ, nhu cầu đơn giản | Production, nhiều repository và plugin | CI đã quản lý chặt Python environment |

## 6. Thiết kế ranh giới bảo mật cho plugin bên thứ ba

### 6.1. Coi plugin và cấu hình là code thực thi

MkDocs plugin được cài từ package Python nhưng chạy bên trong quá trình build. Plugin có thể:

- Đọc nội dung và file cấu hình trong source tree.
- Đọc environment variables mà process được cấp.
- Gọi HTTP tới dịch vụ bên ngoài.
- Ghi file vào workspace hoặc output directory.
- Thực thi logic Python và các dependency được cài cùng package.
- Xử lý option do người viết tài liệu đặt trong `mkdocs.yml`.

Vì vậy, chỉ kiểm tra tên package là chưa đủ. Cần review phiên bản, mã nguồn, dependency transitive, cấu hình và quyền của build runtime.

### 6.2. Giới hạn quyền của build container hoặc runner

Các biện pháp nên cân nhắc:

- Chạy mỗi build trong container hoặc runner tạm thời, xóa sau khi hoàn tất.
- Chạy dưới user không đặc quyền; tránh privileged container.
- Chỉ mount source và output directory cần thiết; không mount toàn bộ host filesystem.
- Không đưa Docker socket hoặc credential quản trị cluster vào build container.
- Đặt giới hạn CPU, memory, process, disk và thời gian chạy.
- Dùng filesystem read-only cho phần hệ thống nếu image hỗ trợ; chỉ cấp vùng ghi cho workspace và output.
- Giới hạn network egress tới package registry, SCM hoặc dịch vụ thực sự cần.
- Không cho plugin truy cập metadata endpoint hoặc private network ngoài phạm vi được duyệt.
- Tách credential đọc source và credential ghi storage; chỉ cấp quyền ghi trong stage Publish.
- Không chạy build từ pull request không tin cậy với secret của production.

Các biện pháp này phụ thuộc CI runner và container runtime. Docker image tùy chỉnh chỉ đóng gói dependency; nó không tự áp dụng mọi chính sách isolation nêu trên.

### 6.3. Tách build và publish

Plugin chỉ cần quyền đọc source và ghi static output. Nó thường không cần credential ghi bucket hoặc quyền quản trị Backstage. Tách hai bước:

```mermaid
flowchart TD
    A["Pull request / commit đã được duyệt"]
    B["Build job<br/>Không có storage write credential"]
    C["Container plugin đã pin"]
    D["Kiểm tra site output"]
    E["Artifact static site"]
    F["Publish job<br/>Credential giới hạn vào bucket"]
    G["TechDocs storage"]

    A --> B --> C --> D --> E --> F --> G
```

Sau Generate, kiểm tra artifact trước khi Publish:

- Có `index.html` và các trang dự kiến.
- Không chứa `.env`, token, private key hoặc file cấu hình nội bộ.
- Không có đường dẫn asset trỏ tới file ngoài site.
- Không chứa dữ liệu build log hoặc source file nhạy cảm.
- Entity triplet và metadata của site đúng repository/commit.

Tách job giúp giảm nguy cơ plugin lấy credential publish trong khi chạy. Artifact giữa hai job cũng nên có nguồn gốc rõ ràng, gắn với commit SHA và thời điểm build.

### 6.4. Quản lý dependency và chuỗi cung ứng

Đối với plugin được phép sử dụng:

1. Chọn package từ nguồn tin cậy và review maintainer/release history.
2. Pin phiên bản package và dependency transitive.
3. Dùng lock file hoặc requirements có hash nếu quy trình hỗ trợ.
4. Quét vulnerability và license theo chính sách tổ chức.
5. Build image có tag bất biến hoặc digest.
6. Tạo SBOM và lưu lại phiên bản TechDocs/MkDocs/Python/plugin.
7. Rebuild image định kỳ để nhận bản vá.
8. Chạy regression test với một tập tài liệu đại diện trước khi promote image.

Không dùng tag `latest` cho generator image production vì cùng một pipeline có thể tạo output khác nhau theo thời điểm.

### 6.5. Kiểm soát nguồn tài liệu

`mkdocs.yml` và Markdown có thể được sửa bởi contributor của repository. Nếu cho phép mọi nhánh hoặc fork chạy build với quyền truy cập rộng, người gửi PR có thể thay đổi plugin config để thử đọc environment hoặc gọi dịch vụ mạng.

Nên áp dụng chính sách:

- Chỉ build plugin mở rộng cho branch/repository đã được tin cậy.
- Pull request từ fork chạy job không có secret và quyền ghi.
- Review thay đổi `mkdocs.yml`, requirements và Dockerfile như thay đổi code.
- Dùng allowlist plugin theo danh mục do platform team quản lý.
- Từ chối plugin không được duyệt hoặc option có khả năng vượt ranh giới filesystem/network.
- Theo dõi warning và lỗi allowlist thay vì bỏ qua log.

### 6.6. Chỉ cấp allowlist tối thiểu

Allowlist của TechDocs backend áp dụng cho những build do backend thực hiện theo cấu hình đó. Nếu có nhiều nhóm với mức độ tin cậy khác nhau, một allowlist rộng toàn cục có thể làm các plugin được phép sẵn sàng cho nhiều repository hơn dự kiến.

Có thể chọn một trong các hướng:

- Dùng một bộ plugin nhỏ, được chuẩn hóa cho toàn tổ chức.
- Dùng CI profile/image riêng cho nhóm repository cần plugin bổ sung.
- Dùng custom build strategy để chọn build mode theo entity nếu kiến trúc yêu cầu.
- Tách Backstage instance hoặc build service theo trust boundary khi rủi ro yêu cầu.

Không xem `dangerouslyAllowAdditionalPlugins` là cơ chế phân quyền theo người dùng hay entity. Đây là allowlist ở generator configuration.

## 7. Cấu hình mẫu end-to-end

### 7.1. Repository chứa tài liệu

Cấu trúc tối thiểu:

```text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
├── requirements-techdocs.txt
└── docs/
    ├── index.md
    └── architecture.md
```

`catalog-info.yaml` liên kết entity với tài liệu:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
```

`mkdocs.yml` khai báo plugin:

```yaml
site_name: payments-api
docs_dir: docs

plugins:
  - techdocs-core
  - awesome-pages
```

Nếu không khai báo `techdocs-core`, TechDocs mặc định tự thêm plugin này trừ khi cấu hình `omitTechdocsCorePlugin` được bật. Giữ plugin core trong cấu hình giúp người đọc nhận biết rõ những thành phần nền tảng của site.

### 7.2. Custom image cho backend local

Dockerfile:

```dockerfile
FROM spotify/techdocs:<pinned-techdocs-version>

COPY requirements-techdocs.txt /tmp/requirements-techdocs.txt

RUN pip install --no-cache-dir \
    --requirement /tmp/requirements-techdocs.txt
```

`app-config.yaml`:

```yaml
techdocs:
  builder: local
  generator:
    runIn: docker
    dockerImage: registry.example.com/platform/techdocs-mkdocs:<image-version>
    mkdocs:
      dangerouslyAllowAdditionalPlugins:
        - awesome-pages
  publisher:
    type: local
```

Đảm bảo image đã được publish vào registry và runtime của Backstage có quyền pull image. `dockerImage` chỉ có tác dụng khi generator chạy trong Docker và với MkDocs engine.

### 7.3. CI/CD external build

Backstage `app-config.yaml`:

```yaml
techdocs:
  builder: external
  publisher:
    type: googleGcs
```

Pipeline thực hiện:

1. Checkout đúng commit của repository.
2. Tạo build environment hoặc container đã pin.
3. Cài TechDocs CLI và plugin dependencies.
4. Chạy `techdocs-cli generate`.
5. Kiểm tra static output.
6. Chuyển output qua artifact storage.
7. Chạy Publish với credential ghi bucket được cấp riêng.
8. Ghi lại commit SHA, image digest và phiên bản plugin.

Ví dụ lệnh Generate và Publish:

```bash
techdocs-cli generate \
  --source-dir . \
  --output-dir ./site \
  --docker-image registry.example.com/platform/techdocs-mkdocs:<image-version> \
  --defaultPlugin awesome-pages

techdocs-cli publish \
  --publisher-type googleGcs \
  --storage-name "$TECHDOCS_BUCKET" \
  --entity default/Component/payments-api
```

Lệnh mẫu minh họa một job duy nhất. Trong pipeline production, tách Publish sang job riêng để build plugin không được tiếp cận credential ghi storage. Không chạy Publish từ artifact do nhánh không tin cậy tạo ra.

## 8. Quy trình kiểm tra plugin trước khi đưa vào sử dụng

### 8.1. Checklist đánh giá plugin

| Hạng mục | Câu hỏi cần trả lời |
| --- | --- |
| Chức năng | Plugin giải quyết vấn đề nào mà TechDocs Core hoặc Addon chưa đáp ứng? |
| Tương thích | Có hỗ trợ phiên bản MkDocs/Python/TechDocs đang dùng? |
| Nguồn gốc | Package được phát hành từ đâu, maintainer và lịch sử thay đổi thế nào? |
| Dependency | Có dependency native, browser hoặc binary bổ sung không? |
| Network | Plugin có gọi endpoint bên ngoài trong build không? |
| Filesystem | Plugin đọc/ghi những path nào? |
| Cấu hình | Contributor có thể truyền option nào qua `mkdocs.yml`? |
| Allowlist | Plugin ID, top-level key và Markdown extension nào cần được cho phép? |
| Output | Plugin sinh HTML/JS/CSS hoặc asset nào? |
| Vận hành | Có thể pin, scan, update và rollback image không? |

### 8.2. Thử nghiệm trong sandbox

Trước khi thêm plugin vào allowlist dùng chung:

1. Tạo repository thử nghiệm không chứa secret.
2. Build bằng image riêng chỉ có plugin cần đánh giá.
3. Giới hạn network và filesystem của runner.
4. Dùng một bộ tài liệu có cấu hình plugin bình thường và cấu hình biên.
5. Quan sát log, process, file được tạo và network egress.
6. Kiểm tra site output và link nội bộ.
7. Thử plugin thiếu dependency hoặc cấu hình sai để xác nhận lỗi dễ chẩn đoán.
8. Quét output và image.
9. Chỉ promote image sau khi review kết quả.

### 8.3. Kiểm tra khả năng tái lập

Build cùng commit hai lần bằng cùng image digest và dependency lock. So sánh:

- Tập file output.
- `techdocs_metadata.json`.
- Nội dung HTML và asset.
- Link và navigation.
- Warning/error trong log.
- Kết quả checksum của artifact nếu pipeline yêu cầu reproducibility.

Một plugin có timestamp, random value hoặc tải nội dung động trong build có thể làm output thay đổi dù source commit không đổi. Nếu cần build tái lập, hãy tắt hành vi động hoặc cache/pin nguồn dữ liệu đầu vào.

## 9. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Log báo plugin bị loại | Plugin ID không thuộc allowlist | Thêm đúng ID vào allowlist hoặc dùng `--defaultPlugin` trong CLI |
| `No module named ...` | Package chưa cài trong generator runtime | Cài vào đúng Docker image hoặc CI environment |
| `Plugin ... is not installed` | Plugin ID khai báo sai hoặc distribution không đăng ký entry point như mong đợi | Đối chiếu tài liệu package và `mkdocs.yml` |
| Build local chạy, CI lỗi | Hai môi trường có dependency hoặc phiên bản khác nhau | Dùng chung custom image/lock file và pin CLI |
| Custom image không được sử dụng | `runIn` không phải docker, builder external hoặc CLI thiếu `--docker-image` | Kiểm tra builder mode và lệnh Generate |
| `hooks` bị loại hoặc config validation fail | Top-level key không nằm trong allowlist | Chỉ thêm `hooks` vào `dangerouslyAllowAdditionalKeys` sau khi review |
| Markdown extension bị loại | Dùng extension allowlist thay vì plugin allowlist | Cài extension và thêm `dangerouslyAllowAdditionalExtensions` |
| Build không truy cập được endpoint | Network egress bị chặn hoặc plugin phụ thuộc dịch vụ ngoài | Xác định endpoint cần thiết và cho phép đúng đích |
| Docker-in-Docker lỗi | Backstage container không có runtime/socket phù hợp | Dùng CI external builder hoặc cấu hình `runIn: local` có chủ đích |
| Build treo hoặc dùng quá nhiều tài nguyên | Plugin tạo tác vụ nặng, tải tài nguyên lớn hoặc chạy vô hạn | Đặt timeout/resource limit và kiểm tra plugin |
| Site sinh file nhạy cảm | Plugin đọc source/config rộng hoặc output copy nhầm file | Thu hẹp source, scan artifact và bỏ dữ liệu bí mật khỏi build |
| Site build thành công nhưng không hiển thị | Publish sai entity triplet, bucket hoặc storage config | Kiểm tra `--entity`, publisher và quyền đọc của backend |

Khi chẩn đoán, hãy kiểm tra theo thứ tự: plugin ID có được phép không, package có trong đúng runtime không, cấu hình có được TechDocs chấp nhận không, generator có dùng đúng image không và output có được publish đúng entity không.

## 10. Bài thực hành: triển khai plugin MkDocs bên thứ ba an toàn

### Bối cảnh

Nhóm Platform Engineering muốn dùng `awesome-pages` để tạo navigation theo cấu trúc thư mục trong tài liệu của một số service. Plugin chỉ được sử dụng ở nhóm repository đã được duyệt. Backstage production cần phục vụ tài liệu tĩnh và không trực tiếp chạy plugin khi người dùng mở trang.

### Các bước thực hiện

1. Tạo repository thử nghiệm có `catalog-info.yaml`, `mkdocs.yml` và thư mục `docs/`.
2. Xác minh plugin distribution, plugin ID, phiên bản Python/MkDocs và dependency.
3. Tạo `requirements-techdocs.txt` với phiên bản plugin được pin.
4. Tạo Docker image kế thừa TechDocs container đã pin và cài plugin.
5. Quét image, review package dependency và ghi lại image digest.
6. Thêm plugin ID vào `mkdocs.yml`.
7. Dùng TechDocs CLI để build thử với custom image.
8. Kiểm tra plugin allowlist; dùng `--defaultPlugin` cho lần build CLI nếu cần thêm và cho phép plugin.
9. Kiểm tra navigation, link, asset và output static site.
10. Thiết lập CI job chạy build trong container/runner tạm thời, không có storage write credential.
11. Scan artifact, sau đó chuyển artifact sang job Publish có credential giới hạn.
12. Cấu hình Backstage với `techdocs.builder: external` và publisher tương ứng.
13. Mở TechDocs của entity để xác minh site được đọc từ storage.
14. Thử build từ pull request không tin cậy và xác nhận job không có secret.
15. Ghi lại quy trình nâng cấp plugin, rebuild image và rollback.

### Tiêu chí hoàn thành

- Plugin distribution và plugin ID được xác định chính xác.
- Plugin được cài trong đúng runtime thực thi MkDocs.
- Custom image và dependency được pin phiên bản.
- Plugin được cho phép bằng allowlist đúng phạm vi.
- Build chạy trong môi trường cô lập, giới hạn quyền và tài nguyên.
- Build job không có credential ghi storage.
- Publish job chỉ nhận static artifact đã được kiểm tra.
- Backstage external builder đọc được site đã publish.
- Build cùng commit và image version cho kết quả ổn định theo yêu cầu.
- Pull request không tin cậy không thể truy cập secret hoặc tài nguyên production.

### Câu hỏi tự kiểm tra

1. Ba giai đoạn Prepare, Generate và Publish có trách nhiệm gì?
2. `techdocs.builder` khác `techdocs.generator.runIn` như thế nào?
3. Vì sao cài plugin trong Backstage backend không bảo đảm Docker generator có thể nạp plugin?
4. Plugin ID trong `mkdocs.yml` có nhất thiết trùng tên package cài bằng pip không?
5. TechDocs v1.55 thay đổi hành vi allowlist plugin như thế nào?
6. `dangerouslyAllowAdditionalPlugins` khác `defaultPlugins` ở điểm nào?
7. Vì sao `dangerouslyAllowAdditionalKeys` cần được dùng thận trọng?
8. Markdown extension có chung allowlist với MkDocs plugin không?
9. `--no-docker` thay đổi ranh giới thực thi ra sao?
10. Vì sao nên tách Generate và Publish thành hai job?
11. Khi nào TechDocs Addon phù hợp hơn MkDocs plugin?
12. Vì sao custom Docker image không tự động bảo đảm build sandbox an toàn?

## 11. Nguyên tắc vận hành plugin MkDocs bên thứ ba

- Xem MkDocs plugin và cấu hình của nó là code chạy trong build.
- Cài package trong đúng generator runtime, không cài theo cảm tính vào Backstage backend.
- Phân biệt builder mode với generator runtime.
- Pin TechDocs image, Python package và dependency.
- Chỉ cho phép plugin đã được audit; tránh mở rộng allowlist toàn cục khi không cần.
- Phân biệt plugin, top-level MkDocs key và Markdown extension.
- Dùng Docker hoặc CI runner tạm thời với quyền tối thiểu.
- Không cấp storage write credential cho process chạy plugin.
- Scan output trước khi Publish và không đưa secret vào build context.
- Dùng external builder cho production khi muốn tách build khỏi Backstage runtime.
- Dùng TechDocs Addon cho nhu cầu tương tác ở thời điểm đọc.
- Theo dõi warning, version, build artifact và quy trình rollback.

## Tài liệu tham khảo

- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/): `generator.runIn`, `dockerImage`, `defaultPlugins`, plugin allowlist, additional keys/extensions và builder.
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/): cài plugin cho CI/local generation và khai báo plugin trong `mkdocs.yml`.
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/): `generate`, `--no-docker`, `--docker-image`, `--defaultPlugin` và `publish`.
- [Backstage — TechDocs Concepts](https://backstage.io/docs/features/techdocs/concepts/): Prepare, Generate, Publish, TechDocs container và phân biệt Addon với MkDocs plugin.
- [Backstage — Getting Started](https://backstage.io/docs/features/techdocs/getting-started/): builder, generator và publisher trong cấu hình cơ bản.
- [Backstage — Release v1.55.0](https://backstage.io/docs/releases/v1.55.0/): thay đổi allowlist MkDocs plugin và hành vi loại plugin ngoài danh sách mặc định.
