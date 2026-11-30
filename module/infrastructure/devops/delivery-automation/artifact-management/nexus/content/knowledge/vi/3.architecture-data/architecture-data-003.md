# Mối liên hệ giữa dữ liệu nhị phân với siêu dữ liệu trong Sonatype Nexus Repository

## Mục tiêu bài học

Trong kiến trúc **Sonatype Nexus Repository**, artifact không chỉ là một tệp được đặt trên ổ đĩa. Để có thể tìm kiếm, kiểm soát quyền, xác minh phiên bản, tải lại và phân phối artifact qua CI/CD, hệ thống còn phải quản lý **siêu dữ liệu (metadata)** mô tả artifact đó.

Sau bài học, người học có thể:

1. Phân biệt **nội dung artifact**, **siêu dữ liệu cấp repository**, **metadata thuộc định dạng package** và **thông tin cấu hình/quản trị**.
2. Giải thích cách Nexus liên kết blob chứa byte thực tế với thành phần, asset, đường dẫn và phiên bản mà client nhìn thấy.
3. Theo dõi một luồng publish và download có sự phối hợp giữa metadata, dữ liệu nhị phân, phân quyền và checksum/digest.
4. Nhận biết sự khác nhau của Maven, npm và Docker trong cách đặt tên, lập chỉ mục, tham chiếu và phân phối nội dung.
5. Phân tích nguy cơ dữ liệu không nhất quán, thiết kế sao lưu/khôi phục và điều tra lỗi mà không can thiệp trực tiếp vào cấu trúc lưu trữ nội bộ.

## 1. Hai lớp dữ liệu luôn đi cùng nhau

Một hệ thống artifact repository phục vụ đồng thời hai câu hỏi:

- **“Cần lấy artifact nào?”** — do thông tin định danh, phiên bản, loại repository, trạng thái, quyền truy cập và metadata hỗ trợ.
- **“Những byte chính xác nào sẽ được trả về?”** — do nội dung artifact và cơ chế lưu trữ blob đảm nhận.

Ví dụ, một pipeline Maven yêu cầu `org.example:payment-core:1.4.0`. Chuỗi này giúp xác định thành phần và phiên bản; bản JAR cụ thể mới là các byte được tải về và thực thi. Nếu chỉ còn metadata mà mất byte của JAR, build sẽ không tải được dependency. Nếu chỉ còn byte JAR mà mất thông tin đường dẫn và mapping của repository, client cũng không có cách đáng tin cậy để tìm JAR qua tọa độ Maven.

| Khái niệm | Chức năng | Ví dụ |
| --- | --- | --- |
| **Nội dung artifact / binary data** | Byte được lưu và truyền cho client; có thể là file nén, binary hoặc file văn bản mang nội dung package | `.jar`, `.tgz`, Docker manifest, Docker layer |
| **Metadata cấp repository** | Gắn nội dung với repository, đường dẫn, thành phần, phiên bản, kích thước, checksum và thông tin quản trị/trạng thái | Repository `maven-releases`, path tới JAR, timestamp |
| **Metadata theo giao thức/định dạng** | Cho Maven/npm/Docker hiểu phiên bản, dependency, file, tag, manifest và quan hệ giữa các phần | Maven `.pom` / `maven-metadata.xml`, npm packument, OCI/Docker manifest |
| **Cấu hình và dữ liệu quản trị** | Quy định repository nào tồn tại và ai được thực hiện thao tác gì; có thể lưu ở các nơi khác nhau tùy phiên bản | Định nghĩa hosted/proxy/group, role, privilege, cleanup policy |

**Điểm cần phân biệt:** “metadata” không có nghĩa mọi thông tin đều nằm trong một bảng cơ sở dữ liệu. Metadata có thể là bản ghi nội bộ Nexus, chỉ mục tìm kiếm, tệp/response metadata theo định dạng package hoặc cấu hình quản trị. Một tệp POM hoặc Docker manifest, dù mang ý nghĩa mô tả, vẫn được lưu/truyền như **nội dung byte**. Cách Nexus hiện thực các cấu trúc nội bộ phụ thuộc phiên bản, edition và định dạng repository.

## 2. Mô hình dữ liệu logic: repository, component, asset và blob

Trong mô hình khái niệm thường dùng khi tìm hiểu Nexus Repository 3:

- **Repository** là không gian lưu trữ/điểm truy cập với định dạng và vai trò xác định, như Maven hosted hoặc npm proxy.
- **Component** đại diện cho một đơn vị package/version logic khi định dạng có khái niệm này; cách nhóm component khác nhau tùy định dạng.
- **Asset** là một đơn vị tài nguyên có đường dẫn/tên mà client có thể truy cập, ví dụ JAR, POM, tarball hoặc manifest.
- **Blob** là nội dung byte thực tế được backend lưu trữ, cùng dữ liệu hỗ trợ cần thiết để quản lý blob.

Một quan hệ trực quan:

```mermaid
flowchart TD
    C["Client: tên gói + phiên bản / đường dẫn / digest"]
    A["Repository endpoint"]
    X["Kiểm tra quyền và quy tắc repository"]
    M["Metadata logic: component, asset, path, checksum"]
    B["Blob store: nội dung byte"]
    R["Phản hồi: metadata phù hợp hoặc luồng byte artifact"]

    C --> A
    A --> X
    X --> M
    M -->|"tham chiếu nội dung"| B
    B --> R
    M -->|"khi yêu cầu metadata"| R
```

*Sơ đồ mô tả quan hệ chức năng, không phải sơ đồ bảng hoặc thứ tự gọi nội bộ bắt buộc của mọi phiên bản Nexus. Một yêu cầu còn có thể đi qua proxy cache, group repository, chỉ mục tìm kiếm và các lớp xử lý riêng của từng định dạng.*

### 2.1. Component không đồng nghĩa một file

Một bản phát hành Maven có thể bao gồm `payment-core-1.4.0.jar`, `payment-core-1.4.0.pom` và các checksum/metadata tương ứng. Nhiều asset có thể cùng phục vụ **một thành phần logic**.

Ngược lại, với Docker registry, một image tag liên quan đến manifest, config và nhiều layer; các layer có thể được dùng lại giữa nhiều image. Không được suy luận “một phiên bản package = một file vật lý = một blob”, vì quan hệ có thể là một-nhiều hoặc được chia sẻ theo nội dung và giao thức.

### 2.2. Đường dẫn client nhìn thấy khác địa chỉ vật lý

Maven client có thể dùng URL:

```text
https://nexus.example/repository/maven-releases/
  org/example/payment-core/1.4.0/payment-core-1.4.0.jar
```

Ở đây tên repository và phần path thuộc **giao diện truy cập logic**. Người vận hành không nên giả định trên đĩa phải có đúng cây thư mục `org/example/...` chứa JAR. Backend blob store có thể dùng tên định danh và bố cục riêng; Nexus quản lý mapping từ tài nguyên logic đến nội dung vật lý.

Hệ quả: **không khôi phục hay di chuyển một artifact bằng cách tự chép tệp tùy ý vào thư mục blob store**. Cách đó có thể bỏ qua metadata, checksum và giao dịch quản lý nội dung.

## 3. Metadata thực sự giúp làm những việc gì?

### 3.1. Định danh và phân giải dependency

Khi Maven yêu cầu một tọa độ GAV (**groupId, artifactId, version**), hoặc npm yêu cầu `@acme/ui@2.3.1`, client cần biết package/version nào tồn tại, có những tài nguyên nào và tìm chúng ở đâu.

Metadata giữ vai trò chỉ đường:

```text
Định danh package / phiên bản
        |
        v
Repository và quy tắc phân giải
        |
        v
Đường dẫn asset / manifest / metadata định dạng
        |
        v
Tham chiếu blob chứa byte cần tải
```

Nếu metadata chỉ tới sai nội dung hoặc đã bị xóa, yêu cầu có thể thất bại dù vẫn còn dữ liệu khác trên đĩa.

### 3.2. Kiểm soát quyền và chính sách

Nexus phải biết yêu cầu đang hướng đến repository nào và thao tác nào đang diễn ra: đọc, publish, xóa hay quản trị. Quyền truy cập được áp dụng theo cấu hình người dùng, role, privilege và ngữ cảnh repository/format; không đơn giản là permission của file vật lý trong blob store.

Ví dụ, job CI có quyền publish vào `maven-snapshots` nhưng chỉ được đọc `maven-releases`. Khi thực thi upload, Nexus cần xác định endpoint và quyền trước khi chấp nhận cập nhật nội dung và thông tin liên quan.

**Không nhầm lẫn:** metadata của artifact có thể cho biết tên hoặc đường dẫn, nhưng không thay thế cơ chế IAM/RBAC. Thông tin audit ai publish một phiên bản và từ pipeline nào có thể cần phối hợp log Nexus, CI run, tag và dữ liệu provenance bên ngoài.

### 3.3. Tìm kiếm, duyệt và đo đạc

Trang quản trị hoặc API tìm kiếm giúp duyệt package theo tên, phiên bản, repository, đôi khi theo định dạng. Những khả năng này dựa trên metadata và cơ chế lập chỉ mục phù hợp. **Search và download không nhất thiết đi qua cùng đường xử lý**; vì vậy kết quả tìm kiếm không xuất hiện ngay hoặc có độ trễ không luôn chứng minh blob đã mất.

Metadata cũng hỗ trợ tính toán kích thước, thống kê theo kho, lựa chọn asset cho cleanup và rà soát phiên bản. Cần phân biệt **dữ liệu được báo qua API/UI** với **dung lượng blob store thực tế**: xóa logic, cache, layer dùng chung hoặc cơ chế compact có thể làm hai con số khác nhau.

### 3.4. Toàn vẹn nội dung và truy xuất bản phát hành

Checksum hoặc digest cho phép so sánh byte mà client nhận với byte mong đợi. Ví dụ:

```text
Tên:           payment-core
Phiên bản:     1.4.0
Repository:    maven-releases
Asset:         payment-core-1.4.0.jar
Kích thước:    2 048 000 byte
Checksum:      SHA-256: <64 ký tự hex>
Build/run:     8174  (tham chiếu được CI duy trì)
```

*Đây là bản ghi minh họa để giải thích mối quan hệ, không phải schema JSON/YAML thực tế của Nexus.*

Checksum trả lời câu hỏi **byte có đúng nội dung mong đợi không**. Nó không tự chứng minh artifact do tác giả đáng tin cậy tạo ra hoặc dependency không có lỗ hổng. Muốn xác minh nguồn gốc cần các kiểm soát bổ sung như chữ ký, quy trình CI đáng tin cậy, SBOM, provenance và chính sách phát hành. Các checksum cũ như MD5/SHA-1 vẫn có thể xuất hiện vì tương thích hệ sinh thái, nhưng không nên coi là cơ chế an toàn mật mã hiện đại; ưu tiên digest mạnh hơn như SHA-256 khi workflow hỗ trợ.

## 4. Một lần publish cần phối hợp metadata và blob như thế nào?

Xét một CI job phát hành thư viện Maven `org.example:payment-core:1.4.0` lên hosted repository.

```mermaid
sequenceDiagram
    participant CI as CI/CD publisher
    participant NX as Nexus hosted repository
    participant META as Metadata / chỉ mục logic
    participant BLOB as Blob store
    participant CLIENT as Client tải artifact

    CI->>NX: Upload POM / JAR và thông tin định danh
    NX->>NX: Xác thực, kiểm quyền, kiểm định dạng/chính sách
    NX->>BLOB: Lưu nội dung và thông tin blob cần thiết
    NX->>META: Ghi/đồng bộ tham chiếu asset, package, checksum...
    NX-->>CI: Kết quả publish
    CLIENT->>NX: Yêu cầu đúng package / path / version
    NX->>META: Phân giải tài nguyên logic
    META-->>NX: Tham chiếu nội dung và metadata
    NX->>BLOB: Đọc nội dung tương ứng
    BLOB-->>NX: Luồng byte
    NX-->>CLIENT: Artifact và thông tin HTTP phù hợp
```

*Sơ đồ là các bước logic. Thứ tự ghi, cơ chế transaction, tính bất biến và hành vi retry phụ thuộc định dạng và phiên bản; không giả định database và blob store có một transaction ACID chung.*

Các điều kiện cần đồng thời đúng:

1. **Có quyền publish:** job được phép ghi vào đúng hosted repository.
2. **Định danh hợp lệ:** tọa độ Maven và tên/path tuân theo định dạng; metadata POM nhất quán với package phát hành.
3. **Nội dung được lưu:** byte JAR/POM đầy đủ và có cơ chế kiểm tra toàn vẹn phù hợp.
4. **Tham chiếu đọc được:** tài nguyên đã xuất bản được repository phân giải đúng cho client.
5. **Chính sách phiên bản được tôn trọng:** release đã cố định không nên bị ghi đè tùy ý; snapshot được xử lý theo quy trình riêng.

Nếu CI nhận lỗi ở giữa quá trình, **không vội publish lại bằng cách ghi đè hoặc thao tác trực tiếp blob store**. Kiểm tra kết quả thực tế từ API/đường tải được hỗ trợ, đối chiếu checksum và áp dụng retry an toàn với chính sách của từng định dạng. Một lần gọi API thất bại không đủ để kết luận hệ thống đã ghi cả blob và metadata thành công hay chưa.

### 4.1. Khi client tải lại

Đối với một yêu cầu download, Nexus tìm repository đích, xác định tài nguyên từ path hoặc tọa độ theo định dạng, kiểm quyền, rồi đọc và stream nội dung. Nếu đó là **group repository**, truy vấn có thể phải phân giải qua các thành viên group; nếu là **proxy repository**, Nexus có thể phục vụ từ cache hoặc tìm tới upstream khi phù hợp.

Lưu ý: các thiết lập về thứ tự thành viên group và chính sách cache ảnh hưởng artifact được trả về. Khi nhiều repository có tài nguyên trùng tên/path, cần khảo sát cấu hình và hành vi phân giải để tránh lấy nhầm phiên bản mong đợi.

## 5. Ba hệ sinh thái: Maven, npm, Docker

### 5.1. Maven: tọa độ GAV, POM, JAR và metadata phiên bản

Với Maven, một artifact thường được nhận dạng bằng `groupId:artifactId:version`, kèm `packaging` và tùy chọn `classifier`.

```text
org.example:payment-core:1.4.0

maven-releases/
└── org/example/payment-core/1.4.0/
    ├── payment-core-1.4.0.jar
    └── payment-core-1.4.0.pom
```

Cây trên biểu thị **đường dẫn Maven logic** mà client sử dụng; không phải thư mục blob store vật lý.

- **JAR** chứa các byte mã/nguồn lực được build.
- **POM** là tệp nội dung XML có metadata dependency, tên và phiên bản để Maven hiểu cách tiêu thụ package; POM cũng là một asset phải được lưu và phân phối.
- **`maven-metadata.xml`** có thể mô tả danh sách phiên bản hoặc thông tin snapshot theo quy tắc Maven; có thể được tạo/cập nhật từ các thao tác repository.
- **Metadata nội bộ Nexus** liên kết đường dẫn logic, repository và nội dung lưu trữ với thông tin cần phục vụ API và quản trị.

Tệp `.pom` là “metadata theo giao thức” về mặt ý nghĩa, nhưng xét kỹ thuật vẫn là **dữ liệu byte** mà Nexus phải lưu hoặc trả về. Tương tự, `maven-metadata.xml` có thể là tài nguyên/response metadata mà Maven client tải về; không được đồng nhất với mọi bản ghi metadata nội bộ Nexus.

**Ví dụ:** cùng phiên bản `1.4.0`, JAR tải được nhưng POM thiếu sẽ khiến một số workflow dependency resolution gặp vấn đề. Kết luận “artifact đầy đủ” phải dựa trên bộ asset theo định dạng và nhu cầu sử dụng, không chỉ kiểm tra một file JAR.

### 5.2. npm: metadata package và tarball

Một npm package `@acme/ui@2.3.1` thường liên quan hai loại tài nguyên:

- **Package metadata** trả về từ registry: các version, dependency, thông tin phân phối, dist-tags... tùy cách client yêu cầu.
- **Tarball `.tgz`** chứa nội dung của phiên bản package mà client tải để cài đặt.

Ví dụ minh họa một phần metadata theo giao thức npm:

```json
{
  "name": "@acme/ui",
  "dist-tags": {
    "latest": "2.3.1"
  },
  "versions": {
    "2.3.1": {
      "name": "@acme/ui",
      "version": "2.3.1",
      "dependencies": {
        "react": "^18.0.0"
      },
      "dist": {
        "tarball": "https://nexus.example/repository/npm-hosted/@acme/ui/-/ui-2.3.1.tgz"
      }
    }
  }
}
```

*JSON chỉ nhằm minh họa quan hệ version → tarball; không phải mẫu response Nexus hoàn chỉnh hay URL tarball bắt buộc. Đường dẫn thực phụ thuộc registry và cách cấu hình endpoint.*

Một tình huống quan trọng là **dist-tag `latest` có thể thay đổi để trỏ tới version khác**, trong khi byte của một tarball cũ không đổi. Do đó, thay đổi metadata có thể thay đổi kết quả `npm install @acme/ui@latest` mà không cần thay nội dung package đã lưu. Để build có khả năng lặp lại, cần lockfile và chính sách registry tương ứng.

Ngoài ra, thông tin dependency trong `package.json` nằm bên trong tarball; metadata registry có thể chứa bản thể hiện riêng để phục vụ việc phân giải package. Hai nguồn có vai trò liên quan nhưng không phải cùng một đối tượng lưu trữ.

### 5.3. Docker / OCI: tag, manifest, digest và layer

Đối với Docker/OCI image, cần chú ý đến **cấu trúc tham chiếu theo nội dung**:

```mermaid
flowchart TD
    TAG["Tag: registry.example/team/api:1.4.0"]
    MAN["Manifest (digest sha256:...)"]
    CONF["Image config (digest sha256:...)"]
    L1["Layer A (digest sha256:...)"]
    L2["Layer B (digest sha256:...)"]
    L3["Layer C (digest sha256:...)"]
    TAG --> MAN
    MAN --> CONF
    MAN --> L1
    MAN --> L2
    MAN --> L3
```

- **Tag** là tên tham chiếu dễ đọc, ví dụ `1.4.0` hoặc `latest`; tùy chính sách registry, tag có thể được chuyển sang manifest khác.
- **Manifest** là tài liệu JSON theo định dạng registry/OCI, khai báo config và các layer cần thiết; bản thân manifest cũng có byte và digest.
- **Config và layer** là các blob có digest riêng. Nội dung có thể dùng lại giữa nhiều image, nên tổng kích thước image client thấy không bằng tổng dung lượng vật lý mới cần cấp phát.
- **Digest** cho phép định danh một đối tượng nội dung cụ thể theo hàm băm; trong workflow cần tính bất biến, triển khai theo digest đáng tin cậy hơn chỉ dùng tag.

Ví dụ image được ghi nhận trong manifest triển khai:

```text
registry.example/team/api@sha256:<digest-64-hex>
```

*Chuỗi trên là khuôn dạng minh họa, không phải digest thực tế để pull.*

Đừng nhầm hai lớp tham chiếu:

1. Ở **giao thức Docker/OCI**, tag trỏ đến manifest; manifest trỏ đến config/layer bằng digest.
2. Ở **lớp lưu trữ Nexus**, hệ thống còn quản lý repository, quyền, ánh xạ nội dung và backend blob store. Digest mà client thấy **không nhất thiết là đường dẫn file vật lý** trên ổ đĩa Nexus.

Để chạy Docker registry qua Nexus, endpoint, TLS, reverse proxy hoặc connector cần được cấu hình phù hợp với Docker client và phiên bản Nexus. Một URL Maven/npm dạng `/repository/<name>/` không được tự động áp dụng nguyên xi cho mọi Docker deployment.

### 5.4. So sánh nhanh

| Định dạng | Khóa định danh mà client quan tâm | Metadata giúp phân giải | Nội dung cần đọc/lưu |
| --- | --- | --- | --- |
| Maven | `groupId:artifactId:version[:classifier]` và packaging | POM, danh sách version/snapshot, thông tin repository | JAR/WAR, POM, checksum và asset liên quan |
| npm | Tên package, version, dist-tag | Package document/packument, dependency, URL tarball | Tarball `.tgz` và nội dung metadata được phục vụ |
| Docker / OCI | Tên image, tag hoặc digest | Tag → manifest; manifest → config/layer | Manifest, config, layer và blob theo digest |

Cách thiết kế của từng định dạng quyết định **cái gì là một asset**, **cái gì là metadata theo giao thức** và **cách client tham chiếu đến dữ liệu**. Không nên thiết kế retention, backup hoặc kiểm tra tính toàn vẹn bằng giả định một định dạng giống định dạng khác.

## 6. Hosted, proxy và group ảnh hưởng mối quan hệ dữ liệu ra sao?

### 6.1. Hosted repository

Hosted lưu artifact do tổ chức publish. Nexus quản lý thông tin phiên bản, đường dẫn asset và tham chiếu blob tương ứng để hỗ trợ download, kiểm soát quyền, search và cleanup. Khi cần rollback, điều quan trọng là **giữ cả bộ nội dung cần thiết và quan hệ metadata**, cùng khả năng biết pipeline nào đã sinh ra artifact.

### 6.2. Proxy repository

Proxy là lớp trung gian và cache trước repository bên ngoài. Khi một dependency được yêu cầu:

1. Nexus xét nội dung/metadata cache và chính sách làm mới.
2. Nếu cần, Nexus kết nối upstream để lấy thông tin hoặc nội dung.
3. Dữ liệu được phục vụ và có thể được cache cho các yêu cầu tương lai theo hành vi định dạng/cấu hình.

Vì vậy, cache có thể chứa **một phần** các package và metadata từng được yêu cầu. Có metadata về phiên bản ở upstream không bảo đảm mọi byte của phiên bản đó đang nằm cục bộ. Khi mất upstream, package chưa cache có thể không tải được; một số metadata cần refresh cũng có thể gây khác biệt trong phân giải.

**Tình huống:** metadata upstream vừa thêm một phiên bản mới, nhưng Nexus đang giữ cache metadata cũ. Client có thể không nhìn thấy phiên bản mới ngay; kiểm tra chính sách TTL/refresh, upstream và cơ chế cache thay vì sửa trực tiếp cơ sở dữ liệu.

### 6.3. Group repository

Group tạo endpoint đọc tổng hợp các repository thành viên tương thích định dạng. Khi client hỏi một path hoặc package, Nexus phân giải qua tập thành viên theo cơ chế của định dạng/cấu hình.

**Group không phải bản sao vật lý độc lập** chứa mọi byte của hosted/proxy thành viên. Quan hệ logic group → repository thành viên → asset → blob giúp hiểu vì sao thay đổi cấu hình thành viên hoặc thứ tự phân giải có thể ảnh hưởng artifact được client nhìn thấy, dù byte ở các repository nguồn vẫn còn.

## 7. Tính nhất quán: có metadata chưa chắc có nội dung, và ngược lại

Do metadata và nội dung có vòng đời lưu trữ khác nhau, các lỗi có thể biểu hiện khác nhau.

| Tình huống | Triệu chứng có thể gặp | Cách điều tra phù hợp |
| --- | --- | --- |
| Metadata/asset còn, blob bị mất hoặc không đọc được | Search vẫn thấy version nhưng download lỗi | Kiểm tra log, health blob store, dung lượng và backup; liên hệ quy trình khôi phục được hỗ trợ |
| Blob còn, tham chiếu metadata bị mất | Dung lượng còn chiếm chỗ nhưng path không phân giải được | Đối chiếu backup/restore và công cụ quản trị được hỗ trợ; không tự chèn bản ghi DB |
| Chỉ mục tìm kiếm chậm cập nhật | Search chưa thấy artifact, nhưng URL chính xác có thể tải được | Kiểm tra API, trạng thái tác vụ/index và phiên bản Nexus trước khi kết luận mất dữ liệu |
| Proxy metadata đã cũ hoặc cache miss | Không thấy version mới, lỗi upstream hoặc timeout | Kiểm tra kết nối upstream, cache và chính sách metadata theo định dạng |
| Artifact bị thay thế dưới cùng tag/version | Client khác nhau có thể lấy nội dung không mong đợi | Đối chiếu digest/checksum, cấu hình quyền ghi và chính sách bất biến |
| Cleanup chọn nhầm bản cần giữ | Artifact đang dùng trong production biến mất khỏi endpoint | Kiểm tra quy tắc retention, danh sách đang triển khai và bản backup trước khi điều chỉnh |

**Lưu ý về giao dịch:** cập nhật dữ liệu và metadata cần được Nexus điều phối. Không nên mặc định hai nơi có transaction nguyên tử chung hay mọi lỗi giữa chừng đều được tự sửa. Khi có mất điện, hết dung lượng, lỗi backend hoặc thao tác khôi phục không nhất quán, cần xem log và tài liệu vận hành cho đúng phiên bản/edition, dùng API/task được hỗ trợ, tránh sửa blob store hoặc cơ sở dữ liệu bằng tay.

### 7.1. Phân biệt “mất nội dung” với “không tìm thấy”

Ba câu hỏi điều tra theo thứ tự:

1. **Có được truy cập không?** Kiểm tra authentication, authorization, endpoint, tên repository, kiểu định dạng và chứng chỉ TLS. `401`/`403` có thể là vấn đề danh tính/quyền, không phải mất blob.
2. **Có phân giải được tài nguyên logic không?** Kiểm tra chính xác name, version, classifier, tag/digest, URL và thông tin từ API/UI phù hợp. `404` chưa đủ để kết luận lỗi vật lý.
3. **Nếu tham chiếu tồn tại, blob có đọc được và đúng byte không?** Dùng log, các công cụ kiểm tra được hỗ trợ, checksum/digest và quy trình backup/restore đã kiểm thử để xác minh.

Lỗi HTTP `5xx` có thể đến từ nhiều tầng khác nhau (server, blob store, upstream, proxy ngược); phải đọc thông báo và ngữ cảnh, không suy nguyên nhân chỉ từ mã trạng thái.

### 7.2. Bất biến artifact và tính tái lập build

Cùng một tên phiên bản không đảm bảo cùng byte nếu quy trình cho phép ghi đè. Muốn có kết quả tái lập:

- Khóa phiên bản dependency theo cơ chế của hệ sinh thái (Maven pin version, npm lockfile, Docker digest khi cần).
- Xác định repository chính thức và tránh các nguồn có cùng tên nhưng khác nội dung.
- Cấm hoặc hạn chế ghi đè các bản release cần bất biến; snapshots/tags thử nghiệm có vòng đời riêng.
- Lưu checksum/digest cùng thông tin CI run, commit, kiểm thử và môi trường triển khai.
- Giữ artifact trong thời hạn phù hợp với chính sách rollback.

Metadata giúp **tìm và liên kết**, digest giúp **xác định byte**, còn kiểm soát pipeline giúp **đảm bảo cách byte được tạo và phê duyệt**. Cần đủ cả ba khi yêu cầu truy xuất và kiểm toán phát hành.

## 8. Cleanup, xóa và thu hồi dung lượng

Một cleanup policy thường dựa trên thuộc tính/metadata của asset hoặc component, ví dụ tuổi, thời điểm sử dụng hoặc đặc tính định dạng theo khả năng được phiên bản Nexus hỗ trợ. Khi asset bị xóa ở mức logic, dữ liệu lưu trữ vật lý có thể chưa được thu hồi ngay.

```mermaid
flowchart LR
    POLICY["Policy và thông tin sử dụng/version"] --> SELECT["Xác định nội dung đủ điều kiện xóa"]
    SELECT --> LOGIC["Xóa/đánh dấu xóa theo cơ chế Nexus"]
    LOGIC --> RECLAIM["Tác vụ dọn blob / compact phù hợp"]
    RECLAIM --> SPACE["Dung lượng vật lý có thể được thu hồi"]
```

Vì blob có thể được dùng lại, hoặc backend có cơ chế xóa trễ, **không cộng kích thước tất cả tag/image rồi xem đó là dung lượng chắc chắn thu hồi được**. Cần theo dõi không gian sử dụng trên backend sau cleanup và tính tới trường hợp dọn dẹp nền cần thời gian hoặc tác vụ riêng.

**Ví dụ nguy hiểm:** hệ thống tự xóa mọi Docker tag cũ hơn 14 ngày, trong khi production đang chạy image 30 ngày tuổi. Khi cần scale-out hoặc rollback, registry có thể không còn cung cấp nội dung cần thiết. Phải bổ sung danh sách artifact/digest đang được triển khai và cửa sổ giữ rollback vào chính sách.

Quy tắc vận hành:

- Phân chia retention giữa snapshot, artifact thử nghiệm và release cần giữ dài hạn.
- Kiểm tra tác động trước khi áp dụng cleanup diện rộng.
- Theo dõi repository tăng trưởng, dung lượng backend, thời gian/tình trạng tác vụ cleanup.
- Không dùng lệnh hệ điều hành xóa file trong blob store như một “cleanup” thay thế cho Nexus.

## 9. Sao lưu và khôi phục: bảo vệ mối liên hệ, không chỉ bảo vệ byte

Giả sử chỉ sao lưu thư mục chứa blob mà không sao lưu các thành phần metadata/cấu hình cần thiết. Sau sự cố, có thể còn phần lớn byte artifact nhưng không khôi phục được các repository và tham chiếu mà client cần để tải chúng. Chiều ngược lại, bản sao database/metadata mà thiếu blob sẽ có thông tin về artifact nhưng không còn nội dung để phục vụ.

Một phương án phục hồi phải bảo vệ **một trạng thái hệ thống nhất quán**, bao gồm các thành phần mà kiến trúc Nexus và phiên bản triển khai yêu cầu:

- **Nội dung blob store** và các phụ thuộc lưu trữ liên quan.
- **Metadata/cơ sở dữ liệu** dùng để phân giải repository, component/asset và vị trí nội dung.
- **Cấu hình hệ thống** cần thiết để tái lập endpoint, kết nối, chính sách, tài khoản dịch vụ và các tích hợp (bảo vệ secret theo quy trình riêng).
- **Thông tin ngoài Nexus** nếu cần tái dựng lịch sử phát hành, ví dụ CI run, commit, manifest triển khai hoặc kết quả kiểm thử.

Sao lưu blob và metadata tại **hai thời điểm không nhất quán** có thể tạo bản khôi phục chứa tham chiếu mồ côi hoặc nội dung không được tham chiếu. Do đó, nên dùng quy trình backup/snapshot **được nhà cung cấp hỗ trợ cho phiên bản, backend và mô hình triển khai cụ thể**; phối hợp checkpoint/quiesce nếu phương án yêu cầu và kiểm tra khả năng restore. Không áp dụng tùy tiện một cách copy file khi server đang ghi dữ liệu liên tục.

### 9.1. Bài diễn tập restore tối thiểu

1. Xác định **RPO** (mức mất dữ liệu cho phép) và **RTO** (thời gian phục hồi mục tiêu).
2. Chọn một bản backup có thông tin phiên bản/config khớp với môi trường kiểm thử cách ly.
3. Restore các thành phần theo đúng quy trình được hỗ trợ; khởi động và kiểm tra health.
4. Đăng nhập bằng danh tính thử nghiệm, xem danh sách repository, kiểm tra quyền đọc.
5. Tải một phiên bản Maven, một npm tarball và một image bằng digest đã được ghi nhận từ trước.
6. Đối chiếu checksum/digest và xác nhận pipeline thử nghiệm có thể sử dụng artifact phục hồi.
7. Ghi nhận thời gian, lỗi, dữ liệu không khôi phục được và cải tiến runbook.

Không nên chỉ kết luận restore thành công vì tiến trình Nexus đã khởi động hoặc trang quản trị đã truy cập được. **Phải kiểm chứng đường truy xuất từ metadata đến nội dung thật**.

### 9.2. Không nhầm backup với cache

Proxy repository có thể cache lại dữ liệu công khai khi upstream còn tồn tại, nhưng:

- Upstream có thể bị xóa, thay đổi, giới hạn truy cập hoặc mất kết nối.
- Artifact nội bộ ở hosted không có nơi nào khác để lấy lại nếu không lưu bản nguồn độc lập.
- Metadata cache, trạng thái phiên bản và quy trình cấp quyền có thể ảnh hưởng khả năng tái tạo.

Vì vậy, phạm vi backup phải do yêu cầu kinh doanh, khả năng tái tạo và chính sách dữ liệu quyết định; không được giả định mọi thứ trong proxy đều bỏ qua được hoặc mọi artifact đều dễ build lại.

## 10. Quan sát và vận hành dựa trên quan hệ metadata–blob

Khi Nexus phục vụ nhiều nhóm phát triển, nên theo dõi tối thiểu:

| Chỉ số / kiểm tra | Ý nghĩa đối với quan hệ metadata–blob |
| --- | --- |
| Tỷ lệ download thành công, lỗi `4xx/5xx` | Phát hiện vấn đề phân giải, quyền, upstream hoặc đọc nội dung |
| Độ trễ metadata và download | Phân biệt chậm phân giải/version với chậm truyền blob lớn |
| Dung lượng blob store và xu hướng tăng | Phát hiện retention chưa hiệu quả hoặc nguy cơ đầy đĩa |
| Tình trạng DB, lưu trữ và tác vụ nền | Phát hiện tầng metadata hoặc blob có vấn đề |
| Lỗi proxy/upstream và cache miss | Xác định phần phụ thuộc vào nguồn bên ngoài |
| Kết quả backup/restore định kỳ | Chứng minh có thể khôi phục cùng lúc tham chiếu và byte |
| Tỷ lệ checksum/digest mismatch khi kiểm tra | Phát hiện lỗi toàn vẹn hoặc phân phối sai artifact |

**Runbook mẫu: “Artifact hiển thị trong UI nhưng tải lỗi”**

1. Ghi lại repository, format, version, URL/manifest digest, thời điểm và CI run liên quan.
2. Thử bằng một tài khoản đọc hợp lệ, xác nhận endpoint, role và đường dẫn.
3. Đối chiếu metadata/UI/API với yêu cầu của client và log Nexus quanh thời điểm lỗi.
4. Kiểm tra tình trạng lưu trữ backend, dung lượng đĩa, lỗi I/O và lỗi upstream nếu qua proxy.
5. Nếu nghi mất blob hoặc hỏng tham chiếu, dừng thao tác dọn dẹp/migration có thể làm tình hình xấu hơn; xác minh backup và áp dụng công cụ/quy trình hỗ trợ đúng phiên bản.
6. Khi phục hồi xong, tải nội dung thật, kiểm checksum/digest và chạy lại pipeline tiêu biểu.

Không thao tác trực tiếp trên các bảng DB nội bộ, file blob hoặc cấu trúc chứa metadata để sửa đường dẫn. Những thay đổi này có thể phá vỡ đồng bộ hoặc bị phiên bản Nexus sau không nhận diện.

## 11. Bài tập tình huống

### Bài tập 1 — Xác định đâu là byte, đâu là metadata

Một pipeline ghi nhận:

```text
Repository: maven-releases
Package:    org.example:payment-core:1.4.0
Asset path: org/example/payment-core/1.4.0/payment-core-1.4.0.jar
Checksum:   SHA-256 = <digest-64-hex>
File:       payment-core-1.4.0.jar
CI run:     build-8174
```

Hãy chỉ ra dữ liệu nào là byte artifact, thông tin nào hỗ trợ phân giải asset và thông tin nào cần CI duy trì để truy xuất nguồn gốc.

**Đáp án gợi ý:** nội dung file JAR là byte thực; repository, tọa độ, path và checksum giúp nhận diện/xác thực asset; build-8174 là tham chiếu thuộc luồng CI/provenance. Không kết luận rằng mọi thông tin đều thuộc một bảng metadata hoặc đều nằm trong một blob duy nhất.

### Bài tập 2 — Tình huống Docker tag thay đổi

Ngày thứ Hai, tag `team/api:stable` trỏ đến manifest digest A. Ngày thứ Ba, cùng tag được chuyển sang digest B. Sáng thứ Tư, một pod mới pull `:stable`.

**Câu hỏi:** có thể đảm bảo pod mới dùng đúng byte của A không? Nếu muốn bảo đảm cùng image giữa staging và production, lưu và truyền nhận dạng nào?

**Đáp án gợi ý:** không thể đảm bảo nếu tag được phép thay đích. Dùng tham chiếu bằng **manifest digest** (ví dụ `image@sha256:...`), lưu digest đã kiểm thử và kiểm tra quyền/retention để nội dung đó vẫn tải được. Với image đa kiến trúc, chú ý digest của index/manifest list và manifest theo nền tảng.

### Bài tập 3 — Khôi phục chỉ từ blob store

Sau sự cố, đội vận hành còn bản sao blob store của ngày hôm qua nhưng mất metadata/cơ sở dữ liệu liên quan đến các repository. Hãy nêu hai rủi ro và thiết kế thêm ba kiểm tra cho backup sau này.

**Đáp án gợi ý:** không phân giải được path/version đến blob, thiếu trạng thái repository/quyền; các blob hiện diện không chứng minh release tải lại được. Thực hiện backup nhất quán DB–blob–config theo quy trình hỗ trợ, restore thử trên môi trường cách ly, tải package Maven/npm/Docker và kiểm chứng checksum/digest.

### Bài tập 4 — Phân loại nguyên nhân

Một phiên bản npm xuất hiện khi tìm kiếm nhưng `npm install` thất bại. Hãy nêu ít nhất bốn nhóm nguyên nhân cần kiểm tra trước khi tuyên bố “blob đã hỏng”.

**Đáp án gợi ý:** URL/registry và xác thực, quyền đọc repository, metadata dist/tarball không khớp hoặc cache lỗi thời, upstream không khả dụng, lỗi mạng/TLS, chính sách cleanup, lỗi đọc blob hoặc mất dung lượng. Thu thập log và kết quả request thực tế để phân biệt.

## 12. Tổng kết

Trong Nexus Repository, **metadata cho biết artifact là gì, được tìm ở đâu, thuộc repository nào và liên hệ với phiên bản ra sao**; **blob store cung cấp nội dung byte để client tải về**. Hai lớp chỉ có giá trị khi quan hệ giữa chúng nhất quán và có khả năng phục hồi.

Với Maven, POM và metadata phiên bản hỗ trợ phân giải JAR và dependency; với npm, package metadata và dist-tags dẫn tới tarball; với Docker/OCI, tag dẫn tới manifest, từ đó đến config và layer theo digest. Hosted/proxy/group bổ sung các cách lưu, cache và tổng hợp tài nguyên, nhưng không loại bỏ nhu cầu kiểm soát toàn vẹn, quyền truy cập và vòng đời artifact.

Đối với vận hành CI/CD, nguyên tắc quan trọng nhất là: **xác định artifact bằng định danh và checksum/digest phù hợp; quản lý nội dung qua API/quy trình được hỗ trợ; sao lưu và kiểm chứng restore cả metadata lẫn blob; luôn kiểm tra khả năng tải byte thật trước khi tuyên bố một bản phát hành đã an toàn.**
