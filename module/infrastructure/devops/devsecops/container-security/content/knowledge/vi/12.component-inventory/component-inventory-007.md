# Giới hạn của SBOM với phần mềm đóng gói hoặc tải động

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Kiểm kê thành phần  
> **Chủ đề:** Giới hạn của SBOM với phần mềm đóng gói hoặc tải động
>
> **Tình huống trọng tâm:** Một container image có SBOM hợp lệ, scanner báo không còn CVE mức cao. Khi chạy ứng dụng, nó tải plugin từ object storage và sử dụng một thư viện đã được gộp trong executable. Vì sao SBOM image không phản ánh đủ hai thành phần đó? Làm thế nào chứng minh **SBOM bao phủ cái gì, bỏ sót cái gì và có thể bổ sung bằng chứng ở đâu**?

## 1. Mục tiêu học tập và ranh giới kiến thức

**Software Bill of Materials (SBOM)** là bản kê thành phần phần mềm với thông tin danh tính, phiên bản và quan hệ tùy định dạng, công cụ và phương thức tạo. SBOM giúp kiểm kê dependency, truy tìm CVE, đánh giá giấy phép và quản lý chuỗi cung ứng. Tuy nhiên, một tài liệu được định dạng đúng **không tự bảo đảm đầy đủ mọi thành phần đã dùng khi chạy**.

Đối với container, hai tình huống đặc biệt khó là:

1. **Phần mềm đóng gói/gộp (bundled, shaded, embedded, statically linked, packed):** mã của thư viện nằm bên trong file thực thi, JAR, JavaScript bundle, Python executable hoặc archive; metadata package gốc có thể không còn.
2. **Phần mềm được tải động (dynamically loaded or acquired):** ứng dụng gọi `dlopen`, `importlib`, `import()`, tải plugin, modules hoặc binaries qua mạng/volume **sau khi image đã được build**; một lần quét image trước deploy không nhìn thấy những bytes tương lai.

Sau bài này, người học có thể:

- Giải thích **đơn vị và thời điểm quan sát** của SBOM: source, build, analyzed image, deployed environment và runtime.
- Phân biệt *không tìm thấy metadata*, *thành phần không nằm trong artifact*, *thành phần không được chạy trong một phiên quan sát* và *thành phần không tồn tại*.
- Mô tả giới hạn của SBOM với JavaScript bundlers, Java shaded/uber JAR, Python wheels/PyInstaller, Go/Rust/C++ static linking, native plugins và archives.
- Phân biệt **dynamic linking tại load time** với **tải code mới sau khi container khởi chạy**, và chọn bằng chứng tương ứng.
- Xây ma trận phạm vi giữa source graph, builder, final OCI image, volumes, runtime-loaded libraries và external services.
- Sử dụng các lệnh **chỉ đọc** phù hợp để kiểm tra archive, binary metadata, image index và runtime maps trong môi trường lab.
- Dùng Syft và các công cụ tương đương đúng phạm vi, nêu khi nào analyzer không nhìn thấy code và vì sao kết quả giữa source/image khác nhau.
- Thiết kế quy trình bổ sung **build SBOM, artifact SBOM, dependency evidence, deployment inventory và runtime observations** mà không tuyên bố bất kỳ nguồn nào là toàn tri.
- Liên kết SBOM với image/child digest, signature/provenance, plugin digest, thời gian quan sát, vulnerability analysis và response plan.
- Định nghĩa trạng thái `PASS/FAIL/MISSING/UNKNOWN/MANUAL_REVIEW/ACCEPTED_EXCEPTION` theo chính sách có thể kiểm toán.
- Thực hiện các bài lab an toàn, không tải code không rõ nguồn, không chạy executable nghi ngờ và không làm thay đổi production.

Bài nối trực tiếp nội dung **DEVSECOPS_CONTAINER_SECURITY** về thiết kế image, Dockerfile, SBOM/CVE, bảo mật registry, Linux privileges, Pod/Kubernetes policy, egress restrictions, secrets, runtime monitoring và incident response.

## 2. SBOM không phải bản sao đầy đủ của trạng thái thực thi

### 2.1. Hai câu hỏi phải đặt riêng

- **Image đã được phân phối chứa những thành phần nào?** Đây là câu hỏi về artifact bytes, metadata và dependency relationships tại một mốc build/phát hành.
- **Workload đang chạy đã hoặc có thể nạp những thành phần nào?** Đây là câu hỏi về deployment configuration, mounts, code loading, plugin lifecycle, network acquisition và thời gian quan sát.

Một SBOM được tạo từ filesystem của final image có thể trả lời một phần câu hỏi đầu tiên rất tốt. Nó **không tự quan sát** Pod đang mount một plugin từ volume hoặc lấy một thư viện mới từ HTTPS sau khi boot.

### 2.2. Ngôn ngữ chính xác khi mô tả kết quả

| Phát biểu | Được phép kết luận khi nào? | Không được suy ra |
|---|---|---|
| “Scanner nhận diện 42 packages” | Scanner đã đọc nguồn xác định và báo 42 matches | Chỉ có đúng 42 thành phần |
| “Không thấy package `foo` trong SBOM image” | `foo` không được catalog theo method/version/tool này | `foo` không bị bundle/static link |
| “`foo` không có trong final rootfs được kiểm kê” | Kiểm tra đủ file/layer phạm vi đã nêu | Pod không thể nhận `foo` từ volume/network |
| “Trong lần test này không quan sát thấy `foo` được load” | Runtime telemetry trên thời gian/test scope xác định | `foo` không được dùng trong branch hiếm |
| “Không có CVE findings” | Matching DB/tool/filter cho ra 0 findings | Không có vulnerability hoặc malware |
| “SBOM hợp lệ theo schema” | Đã validate đúng SPDX/CycloneDX version | Danh sách thành phần chắc chắn đầy đủ |
| “Artifact được ký” | Đã verify signature và signer identity | SBOM đúng, code an toàn hoặc plugin không thể thay |

**Quy tắc:** luôn đi kèm *đối tượng, thời điểm, công cụ, phạm vi, độ tin cậy và điều chưa đo được*.

### 2.3. “SBOM của cái gì?” quan trọng hơn “có SBOM không?”

Một dịch vụ có thể có nhiều SBOM liên quan:

- Source dependency SBOM từ manifest/lockfile.
- Build SBOM cho builder/toolchain và dependency resolution.
- Final-image SBOM từ OCI image rootfs.
- Platform-specific SBOM cho từng child manifest.
- Deployment inventory bổ sung init containers, sidecars, volumes và host/runtime dependencies.
- Runtime-instrumented inventory cho libraries/modules/processes thực sự được quan sát.
- Plugin registry catalog hoặc external-service dependency inventory.

Chúng không thể bị gộp thành **một danh sách phẳng không nhãn** vì trạng thái, ngữ cảnh và bằng chứng khác nhau.

## 3. Thuật ngữ: bundled, packed, static, dynamic và remote code

### 3.1. Phân loại kỹ thuật

| Khái niệm | Ý nghĩa | Ví dụ | Khó khăn với SBOM |
|---|---|---|---|
| **Bundled** | Mã của nhiều packages được gộp vào output | Webpack/Vite production JS | Mất cấu trúc `node_modules` |
| **Minified/obfuscated** | Đổi tên, tối giản hoặc biến đổi code | Minified JS, obfuscated .NET | Khó tìm tên/version gốc |
| **Shaded/relocated** | Package/classes được chép/đổi namespace | Java shaded JAR | Maven coordinates không còn trực tiếp |
| **Fat/uber archive** | Đóng gói nhiều archives/components | Spring Boot executable JAR, WAR | Cần phân tích nested archives |
| **Static linking** | Library object code được link vào executable | Go, Rust, C/C++ static binary | Không còn file `.so` riêng |
| **Dynamic linking** | Binary phụ thuộc thư viện được linker/loader nạp | ELF `DT_NEEDED` | Library thực có thể khác theo runtime path |
| **Runtime plugin load** | Process nạp module tùy điều kiện sau khi chạy | `dlopen`, Python `importlib` | Không biết plugin được chọn khi scan image |
| **Runtime acquisition** | Tải code/artifact sau khi container chạy | HTTPS plugin download, auto-updater | Bytes chưa nằm trong prebuilt image |
| **External dependency** | Dịch vụ/API khác được gọi qua mạng | SaaS, DB driver service, API | Không nên gọi external service là file trong image |

Một thành phần có thể thuộc **nhiều nhóm**: ví dụ plugin được tải động dưới dạng JAR chứa các dependencies đã shaded.

### 3.2. Packaging khác executable behavior

“Được đóng gói” không đồng nghĩa “được thực thi”. Một bundle có thể chứa code chưa reachable trong cấu hình hiện tại; một component được runtime load có thể chỉ dùng trong một endpoint hiếm. Với vulnerability triage cần thêm câu hỏi reachability và exploit conditions.

Ngược lại, “chưa quan sát thấy thực thi” không chứng minh code sẽ không chạy ngày mai, khi feature flag bật hoặc khi một input khác đến. **Coverage của bài test** là một biến số độc lập với coverage của SBOM.

## 4. Các loại SBOM theo thời điểm và phương pháp tạo

### 4.1. Sơ đồ nguồn bằng chứng

```mermaid
flowchart TD
    SRC["Source manifests / lockfiles"] --> BUILD["Resolve + compile + bundle / vendor"]
    BUILD --> IMG["Final OCI image filesystem"]
    IMG --> DEPLOY["Deployment: mounts + init/sidecars + config"]
    DEPLOY --> RUN["Runtime: dlopen / dynamic imports / download"]
    SRC -.-> S1["Source / build SBOM"]
    BUILD -.-> S2["Build evidence + builder SBOM"]
    IMG -.-> S3["Analyzed image SBOM"]
    DEPLOY -.-> S4["Deployed-environment inventory"]
    RUN -.-> S5["Runtime observations / runtime SBOM"]
    S1 --> CORR["Correlate subjects, scope, confidence"]
    S2 --> CORR
    S3 --> CORR
    S4 --> CORR
    S5 --> CORR
```

Trong thực hành SBOM, có các cách mô tả theo thiết kế, source, build, analyzed, deployed và runtime. Tên gọi có thể khác theo tài liệu/chuẩn; điều cần lưu là **thời điểm và cách thu thập**, không chỉ nhãn.

### 4.2. Bảng lợi ích và blind spots

| Nguồn | Nhìn tốt | Dễ bỏ sót |
|---|---|---|
| Source manifests/lockfiles | Declared/resolved dependencies | OS packages, code tải khi chạy, generated binaries |
| Build-time graph/provenance | Toolchain, resolved graph, compilation inputs | File chỉ có ở deployment/volume và code sau build |
| Artifact image scan | Installed OS/app packages, archives/files được hỗ trợ | Component ẩn trong bundle, runtime downloads |
| Nested/archive/binary analysis | Một số shaded JAR, wheels, Go build info, linked libraries | Obfuscated/encrypted blobs, exact version bị xóa |
| Deployed inventory | Image + init/sidecars/volumes/config | Nhánh plugin chỉ tải sau một sự kiện |
| Runtime instrumentation | Components thực sự load/execute trong quan sát | Code chưa kích hoạt, event hiếm, process quá ngắn |
| Provider plugin registry inventory | Approved plugin versions, provenance, hashes | Plugin được tải từ nguồn ngoài registry hoặc bị thay sau kiểm tra |

### 4.3. Một ví dụ minh họa

Source `package-lock.json` ghi `library-A@2.0`. Build tạo `dist/main.js` không chứa file `library-A/package.json`. Image scanner nhận diện Node runtime và vài OS packages nhưng không gắn tên library-A. Runtime tải thêm `plugin-B@1.4` từ server nội bộ.

Ba nguồn bằng chứng cần:

1. Source/build graph giải thích library-A là input của bundle.
2. Final image file hash và provenance cho biết `main.js` là output của build đã duyệt.
3. Plugin catalog và runtime fetch/load events xác nhận plugin-B version/hash thực sự được dùng.

**Không nên chỉnh SBOM image bằng tay để giả rằng plugin-B nằm trong image rootfs.** Có thể tạo linked BOM/attestation cho plugin và gắn quan hệ với release/runtime environment theo schema hợp lệ.

## 5. Vì sao đóng gói làm mất dấu danh tính package?

### 5.1. Bộ nhận dạng thường dựa vào metadata

Các công cụ catalog packages thường dò:

- Distro package databases như dpkg/rpm/apk.
- `package.json`, `package-lock.json`, `*.dist-info`, `pom.properties`, `META-INF`.
- File/manifest names, archive structure và package IDs.
- Go binary build info và một số compiler metadata.
- File hashes, ELF headers, signatures hoặc đặc trưng nhị phân.

Khi bundler tạo một file output, một số metadata có thể không được mang theo. Công cụ nhìn thấy **một tệp lớn**, không còn biết từng phần mã đến từ package nào nếu không có mapping/evidence bổ sung.

### 5.2. Biến đổi không thuận nghịch

Minification, dead-code elimination, relocation, link-time optimization, tree shaking hoặc binary stripping có thể thay đổi bytes/đường dẫn/tên symbol. Không tồn tại phương pháp tổng quát có thể **khôi phục chính xác và duy nhất** mọi package/version ban đầu từ một binary đã bị biến đổi tùy ý.

Hai package versions có thể tạo output giống nhau ở một đoạn mã, hoặc một package được fork/backport có cùng version string nhưng code khác. **Heuristic signature matching** có thể hữu ích nhưng cần uncertainty và false-positive handling.

### 5.3. Minh họa bằng sơ đồ

```mermaid
flowchart LR
    P1["package-A@1.2"] --> TRANS["Bundler / compiler / optimizer"]
    P2["package-B@3.0"] --> TRANS
    P3["vendored fork C"] --> TRANS
    TRANS --> BIN["single app.bundle.js / server executable"]
    BIN --> SCAN["Artifact scanner"]
    SCAN --> KNOWN["Có thể nhận diện runtime/file"]
    SCAN --> GAP["Không có tên/version từng component"]
    PROV["Build lockfile + provenance"] --> RECON["Correlate known build inputs to output"]
    BIN --> RECON
    KNOWN --> RECON
    GAP --> RECON
```

Nếu build pipeline không có trustworthy input/output mapping, không thể tự tuyên bố “bundle chứa chính xác packages X/Y/Z” chỉ vì một SBOM source từ branch cùng tên.

## 6. JavaScript/TypeScript: bundling, tree-shaking và dynamic imports

### 6.1. Một bundle có thể chứa mã không còn tên package

Các công cụ như Webpack, Rollup, esbuild hoặc Vite có thể kết hợp nhiều npm dependencies, đổi tên variables, chia chunks, loại dead code. Trong final container chỉ còn:

```text
/app/public/assets/index-abc123.js
/app/public/assets/vendor-def456.js
/app/public/index.html
```

`node_modules` và `package-lock.json` có thể đã bị loại khỏi runtime image. Scanner chỉ dựa vào installed npm metadata sẽ có blind spot đối với mã đã được bundle vào `*.js`.

### 6.2. Direct/static import và dynamic import

```javascript
import { parseInvoice } from "./invoice.js";

async function loadFormatter(locale) {
  if (locale === "ja") {
    return import("./formatters/ja.js");
  }
  return import("./formatters/default.js");
}
```

Đây là code minh họa. **`import()` không mặc nhiên có nghĩa tải từ Internet.** Bundler có thể tạo các chunks đã nằm sẵn trong image/website assets, hoặc browser tải chunk qua HTTP từ CDN. Vấn đề inventory là: **chunk nào tồn tại ở build output, chunk nào được serve từ phiên bản deploy nào, và version của library nào nằm trong chunk đó?**

### 6.3. Source maps và build manifests

Source maps hoặc bundler manifests có thể giúp liên hệ output chunk với source modules và package paths, nhưng:

- Source map có thể bị tắt hoặc stripped trong production.
- Source map không nhất thiết ghi đầy đủ dependency version/supplier.
- Không nên public source maps nếu chúng tiết lộ source code/internal paths theo threat model.
- Một file `asset-manifest.json` thường ánh xạ chunks chứ không phải chuẩn SBOM.
- CDN có thể cache các chunk versions khác image hiện tại.

Đường khuyến nghị: tạo **dependency inventory tại build** từ resolved lockfile/compilation graph; lưu manifest chứa hashes của chunks; kiểm tra final image chứa đúng chunks và ghi deployment CDN release nếu có.

### 6.4. Tree-shaking tạo cả false positives lẫn false negatives

- Source SBOM có thể kê package được khai báo nhưng code đã bị loại hoàn toàn khỏi production output; điều này không chứng minh vulnerability reachable.
- Image-only scanner có thể không biết package được bundle và bỏ sót CVE.
- Một package có nhiều submodules: chỉ một hàm được bundle, nhưng version package vẫn liên quan đến advisory; cần usage/reachability triage.
- Một library có bản patched/forked mà metadata bị loại có thể gây matching sai.

Không tự xóa package khỏi SBOM chỉ vì tree-shaking *có thể* loại bỏ nó; cần evidence từ build output/graph và ghi **scope** rõ ràng.

### 6.5. CDN và remote import là một boundary riêng

Nếu browser tải JS từ CDN ngoài container:

```text
Container image digest I → index.html
Browser → https://cdn.example.invalid/release/chunk.js
```

Chunk là **deployment dependency**, không nhất thiết là file trong image I. Để quản trị:

- Pin version và content hash/SRI nơi phù hợp.
- Bảo vệ CDN publish permissions và cache invalidation.
- Inventory release assets từ CDN/build outputs.
- Giám sát remote script sources qua CSP và network policy phù hợp.
- Không dùng URL có `latest`/mutable contents mà thiếu integrity validation.

**SRI/CSP chỉ áp dụng đúng ngữ cảnh browser/web; không thể tự dùng để kiểm soát plugin Java hoặc native `dlopen`.**

## 7. Java: shaded JAR, uber JAR, Spring Boot và class loading

### 7.1. Những kiểu đóng gói khác nhau

| Kiểu artifact | Cấu trúc | Hệ quả inventory |
|---|---|---|
| JAR đơn lẻ | Classes, `META-INF/MANIFEST.MF` | Metadata Maven có thể hiện hoặc không |
| Spring Boot executable JAR | `BOOT-INF/classes` và nested `BOOT-INF/lib/*.jar` | Scanner phải hỗ trợ nested JAR discovery |
| Shaded JAR | Classes của nhiều dependencies gộp và đổi packages | POM/library identity có thể mất |
| WAR/EAR | Web libraries + app classes + server-provided components | Container runtime/server cũng có dependencies |
| GraalVM native image | Java code AOT thành native executable | Không còn cấu trúc JAR đầy đủ trong final artifact |

Không nhầm **nested JAR có file tên/version** với **shaded bytecode** đã mất dấu ranh giới package.

### 7.2. Ví dụ shaded/relocated classes

Giả sử build dùng Maven Shade Plugin hoặc Gradle Shadow để chuyển:

```text
org.vendor.json.Parser
→ com.mycompany.shadow.json.Parser
```

Cùng bytecode ban đầu có thể đổi namespace và bị tối ưu. Nếu scanner nhận diện bằng package name, nó có thể không gắn được với tọa độ Maven `org.vendor:json-lib:...`.

Các nguồn bổ sung:

- Maven/Gradle resolved dependency graph tại đúng build.
- Build plugin configuration/reloction rules.
- Signed provenance cho JAR digest và source commit.
- SBOM build-stage hoặc plugin sinh SBOM từ project dependencies.
- Archive/class metadata và heuristic fingerprints khi cần.

### 7.3. Class loader và plugin architecture

Một ứng dụng Java có thể dùng `ServiceLoader`, URLClassLoader hoặc extension directories. Nếu nó load JAR từ `/plugins` được mount sau deploy, SBOM image chính **không tự thấy JAR đó**.

Đối với Spring Boot plugin architecture hoặc OSGi:

- Inventory artifact core và plugin artifacts riêng.
- Ghi plugin version/hash/source và class loader scope.
- Tách plugin có sẵn trong image vs mounted/downloaded lúc chạy.
- Có acceptance policy cho plugin manifests, signatures, dependencies và license.
- Thu runtime class-loading telemetry nếu phù hợp; không coi logs mặc định là đủ cho mọi class.

### 7.4. Lệnh read-only cho archive

Trong workspace **lab đã được phép**:

```bash
jar tf app.jar
```

Hoặc trên hệ có `unzip`:

```bash
unzip -l app.jar
```

Các lệnh liệt kê file mà không chạy application code, nhưng archive không tin cậy vẫn phải được phân tích trong sandbox với giới hạn tài nguyên vì có thể chứa metadata/ZIP edge cases gây quá tải. Không chạy `java -jar` với artifact nghi ngờ chỉ để “xem packages”.

### 7.5. Đọc `pom.properties` có giới hạn

Một JAR có thể chứa `META-INF/maven/group/artifact/pom.properties`, giúp nhận diện Maven coordinates, nhưng nó có thể bị loại/giả/sai trong shaded build. **Metadata tự khai** phải được đối chiếu build inputs và hashes khi dùng làm security evidence.

## 8. Python: wheels, zipapp, PyInstaller, Nuitka và import động

### 8.1. Package đã cài khác executable đã “freeze”

Với Python thông thường, `site-packages/*.dist-info` cho phép tìm tên/version của installed distributions. Khi ứng dụng được đóng thành một executable hoặc archive bằng PyInstaller, zipapp, Nuitka hoặc bundler tương đương:

- Metadata `.dist-info` có thể bị thay đổi, đóng nén hoặc không được mang theo.
- Native extensions `*.so`/`*.pyd` được nhúng theo platform.
- Import hooks và runtime loader có thể trích code ra thư mục tạm khi chạy.
- Binary output có thể chỉ được scanner nhìn như executable chung.
- Python interpreter và standard library có thể được bundle hoặc đi từ base image.

Không mặc định mọi file PyInstaller có thể đọc bằng `unzip -l`; định dạng của `onefile` executable không nhất thiết là ZIP thuần.

### 8.2. Dynamic import và điều kiện runtime

```python
from importlib import import_module

def load_approved_plugin(name: str):
    allowlist = {"csv": "app.plugins.csv", "json": "app.plugins.json"}
    if name not in allowlist:
        raise ValueError("unsupported plugin")
    return import_module(allowlist[name])
```

Ví dụ dùng allowlist để minh họa hạn chế plugin names; không tự thực hiện plugin download. Một source-scanner chỉ tìm câu `import foo` tĩnh có thể bỏ sót string được truyền cho `import_module`. Ngược lại, analyzer thấy `allowlist` có thể nhận diện dependency candidates dù trong bài test plugin `csv` chưa từng load.

### 8.3. Native wheels và hai loại dependency

Một Python wheel có thể bao gồm:

- Python modules và metadata package.
- Compiled extension `.so`/`.pyd`.
- Vendored `libcrypto`, `libstdc++` hoặc codecs.
- Entry points cho plugin registration.
- Dependencies đánh dấu theo Python version/OS/architecture.

Vì vậy phải kết hợp wheel metadata/`RECORD`, installed environment, native file analysis và platform mapping. Một source lockfile trên AMD64 không chứng minh binary ARM64 final artifact giống nhau.

### 8.4. Inventory của runtime extraction

Với PyInstaller one-file hoặc app tự giải nén:

- Image scanner có thể thấy **packed executable**.
- Runtime process có thể giải nén modules ra temporary path.
- Runtime inventory có thể thấy unpacked files hoặc libraries được load.
- Filename/temp path không đủ để xác định package origin/version nếu không có build provenance.
- Extraction output có thể thay theo runtime/build version và permissions.

**Không tạo một “SBOM image” bằng cách trộn vô điều kiện extracted temp files**; ghi phương pháp runtime và liên kết với executable digest, tránh duplicate counts.

### 8.5. Security note

Không chạy một packed binary không tin cậy trên host chỉ để giải nén hoặc đọc metadata. Ưu tiên static tools trong sandbox và builder-provided inventory. Nếu artifact encrypted/obfuscated, chấp nhận trạng thái **không thể khôi phục danh tính package với bằng chứng hiện có**.

## 9. Go, Rust, C/C++: static linking và symbol stripping

### 9.1. Vì sao một binary có thể “chứa cả cây dependency”

Một Go server được build với CGO disabled thường chứa code từ Go standard library và nhiều modules trong một executable. Static linking của C/Rust có thể đưa thư viện vào executable mà không còn file `libfoo.so` riêng. Link-time optimization và stripping có thể loại symbol/metadata.

Một image `scratch` chứa `/app/server` không có dpkg/rpm/apk DB vẫn có thể có **nhiều third-party components embedded**.

### 9.2. Go build info

Nếu binary Go được phép phân tích và Go toolchain sẵn có trong **host lab**:

```bash
go version -m /path/to/server
```

Công cụ có thể tìm main module, module dependencies hoặc build settings nếu Go build information còn và được nhận diện. Tuy nhiên:

- Nó không phải package list của OS base.
- Main module version có thể là `(devel)`.
- Metadata có thể thiếu, bị sửa hoặc không diễn giải được.
- Go build info cho thấy dependency information, không tự chứng minh code thực **reachable**.
- File chỉ được build từ source/commit đã review nếu có provenance đáng tin.

### 9.3. C/C++/Rust binary analysis

```bash
file /path/to/server
readelf -h /path/to/server
readelf -d /path/to/server
```

Trên hệ có binutils và ELF binary, `readelf -d` thường cho `DT_NEEDED` entries của **dynamic linked libraries**. Nếu không có dynamic section, **không kết luận** không có thư viện được link tĩnh hoặc không có code ngoài.

`ldd` có rủi ro tùy loader/implementation với binary không tin cậy; **không chạy `ldd` trên untrusted artifacts** để làm kiểm kê. Dùng static metadata analysis và môi trường sandbox.

### 9.4. Build graph mới là nguồn bù quan trọng

Bằng chứng nên lưu:

| Đầu vào | Vì sao cần? |
|---|---|
| `go.mod`/`go.sum`, `Cargo.lock`, Conan/vcpkg lock | Dependency resolution |
| Compiler, linker, build flags | Static/native target và biến đổi output |
| Source commit và build job | Map inputs→binary bytes |
| Artifact digest/file hashes | Ràng buộc build evidence với file thật |
| Vendor archives và checksum | Library được copy ngoài package manager |
| Native ABI/architecture | CVE matching và compatibility |
| SBOM generated at build | Ghi lại component graph trước khi metadata mất |
| Signed provenance/attestation | Trust origin, không thay completeness review |

Một SBOM source chỉ gắn commit nhưng không chứng minh chính **binary digest** được tạo từ commit đó là một thiếu sót về artifact correlation.

## 10. Archives nén, mã hóa, obfuscation và nested packaging

### 10.1. Những dạng dễ bỏ sót

- ZIP/TAR lồng nhau, JAR chứa JAR hoặc nén resources.
- Proprietary installer archives/embedded resource sections.
- Compressed executable packers và encrypted payloads.
- Base64/hex embedded scripts hoặc self-extracting installers.
- Archive chỉ được unpack khi user kích hoạt feature.
- Multi-stage build tạo archive ở builder rồi copy vào final rootfs.
- Model/tool asset chứa code plugin hoặc runtime shared library.

### 10.2. Giới hạn của archive analyzer

Một scanner có thể:

- Nhận diện đuôi `.zip`/`.jar`, nhưng không giải mã mọi custom format.
- Bỏ qua nested archives vượt depth/size limits.
- Không tìm components trong encrypted archive khi không có key.
- Đọc file names nhưng thiếu package version/PURL.
- Chỉ đọc merged filesystem, không thấy layer history hoặc remote fetch.
- Dò một đoạn fingerprint và cho **match chưa chắc chắn**.

**Đừng tắt giới hạn archive size/depth tùy tiện**, đặc biệt khi quét artifacts không tin cậy; ZIP bombs/path traversal/symlink traversal và resource exhaustion cần được phòng chống bằng sandbox và quotas.

### 10.3. Chẩn đoán bằng evidence thay vì đoán

Một inventory có thể cần fields:

```yaml
unresolved_artifact:
  location: "/app/bin/opaque-plugin.pkg"
  sha256: "<ACTUAL_FILE_HASH>"
  observed_type: "vendor-packed-binary"
  parser: "unsupported"
  component_identity: "UNKNOWN"
  origin: "<APPROVED_VENDOR_OR_UNKNOWN>"
  scope: "final-image"
  disposition: "MANUAL_REVIEW"
```

Đây là schema **nội bộ minh họa**, không phải SPDX hoặc CycloneDX mặc định. Với production, phải lưu giá trị thật, owner và quyết định xử lý; không tự suy đoán package version từ filename.

### 10.4. Một packed file không tự là malware

Một native executable được pack để giảm kích thước có thể hoàn toàn hợp lệ, nhưng thiếu khả năng phân tích làm giảm **security assurance**. Đánh giá bằng nguồn gốc, chữ ký, compiler pipeline, sandbox analysis và policy. Không gán nhãn “độc hại” chỉ vì scanner không hỗ trợ format; cũng không cho PASS vô điều kiện.

## 11. Dynamic linking khác runtime download

### 11.1. ELF loader và `DT_NEEDED`

Một executable ELF có thể khai báo:

```text
NEEDED: libssl.so.3
NEEDED: libc.so.6
```

Đó là **tên thư viện mà dynamic loader cần tìm**, không phải định danh đầy đủ của bytes runtime. Loader search paths, `RPATH`/`RUNPATH`, `LD_LIBRARY_PATH`, symlinks và volume mounts có thể ảnh hưởng file được chọn.

| Cách kiểm | Trả lời được | Chưa chứng minh |
|---|---|---|
| `readelf -d` | Main binary khai báo cần thư viện nào? | Tất cả runtime plugins |
| Image filesystem scan | Final image chứa files gì? | Files chắc được process load |
| `/proc/<pid>/maps` hoặc runtime audit | Process đã map thư viện gì trong một cửa sổ đo? | Nhánh code khác không bao giờ load file đó |

### 11.2. `dlopen` là một đường nạp riêng

Ví dụ C **chỉ review**, không cần biên dịch/chạy:

```c
#include <dlfcn.h>

void load_optional_codec(int enabled) {
    if (!enabled) return;
    void *h = dlopen("libcodec_optional.so", RTLD_NOW);
    if (h) {
        /* use a symbol under application policy */
        dlclose(h);
    }
}
```

`libcodec_optional.so` có thể không nằm trong `DT_NEEDED` của main executable. Tuy nhiên nếu file đã nằm trong image, một scanner image có analyzer phù hợp **vẫn có thể tìm thấy nó**. Chỉ kết luận rằng `DT_NEEDED` của một file không mô tả mọi đường load.

### 11.3. Path không xác nhận package/version

Hai Pods có thể đều dùng `/app/plugins/libcodec.so` nhưng bytes khác do volume. Cần **file hash, supplier, builder metadata, platform, load time và provenance**. Một file path chỉ là vị trí quan sát, không phải secure identity.

## 12. Tải code sau startup tạo khoảng trống thời gian của SBOM

### 12.1. Một chuỗi khởi động giả định

```text
1. Start app image digest I
2. Read approved plugin version from config
3. Fetch plugins/analytics-$VERSION.tar.gz from internal registry
4. Verify artifact digest + trusted publisher signature
5. Unpack into writable plugin volume
6. Load plugin and handle specialized requests
```

SBOM của image I trước startup **không thể biết bytes của plugin tương lai** nếu remote location/version thay đổi. Đây là giới hạn **phạm vi/thời điểm**, không phải lỗi của SPDX hay CycloneDX.

### 12.2. Các nguồn thành phần khác nhau

| Thao tác | Có trong final image? | Bằng chứng cần bổ sung |
|---|---|---|
| `RUN curl` khi Docker build rồi copy output | Có nếu đã ship | Image scan + build provenance |
| Builder tải dependency nhưng không copy sang final | Không mặc định | Builder/source BOM |
| Entrypoint fetch JAR sau startup | Không trong prebuilt image | Plugin artifact và runtime acquisition log |
| Init container tải plugin vào `emptyDir` | Ở runtime volume | Init image + volume/file inventory |
| Sidecar ghi shared volume | Có thể đổi thời gian thực | Sidecar SBOM + file monitoring |
| Browser tải chunk từ CDN | Có thể ngoài server image | CDN release asset manifest |

### 12.3. Phân phối plugin an toàn

Nếu dynamic loading là yêu cầu bắt buộc:

- Approved registry, TLS identity và allowlisted egress.
- Exact plugin version **và content digest**.
- Signature/publisher verification; trust policy cho ai được phát hành.
- Credential read-only giới hạn đúng path/TTL.
- SBOM/CVE/license evaluation **của plugin artifact**, không chỉ app image.
- Registry retention, rollback và revocation.
- Runtime hashes/loads correlated tới plugin catalog.

Pin image I **không khóa** plugin P nếu P tải ngoài image. Cần pin, sign, scan và audit **cả hai**. Tránh các lệnh `curl URL | sh` hoặc auto-install `latest` tại startup.

## 13. Plugin registries, versioning và auto-update

### 13.1. Các trạng thái cần tách biệt

- **Available:** artifact tồn tại trên registry.
- **Approved:** đạt release policy.
- **Configured:** Pod/feature flags cho phép dùng.
- **Downloaded:** bytes đã nhận.
- **Installed:** unpack/copy thành file.
- **Loaded:** process đã nạp plugin.
- **Executed:** code đã được chạy trong phiên quan sát.
- **Removed:** file có thể biến mất, nhưng process/cache còn dữ liệu.

Không gọi “đã được tải” chỉ vì plugin available. Không gọi “không tồn tại” chỉ vì `NOT_OBSERVED` khi test không kích hoạt plugin.

### 13.2. Metadata plugin minh họa

```yaml
plugin_record:
  plugin_id: codec-optional
  version: "<VERIFIED_VERSION>"
  artifact_uri: registry.example.invalid/plugins/codec
  sha256: "<ACTUAL_ARTIFACT_HASH>"
  publisher_identity: "<VERIFIED_IDENTITY>"
  workload_image_digest: "sha256:<APP_IMAGE_DIGEST>"
  platform: linux/amd64
  configured: true
  downloaded: UNKNOWN
  loaded: NOT_OBSERVED
  evidence_source: "<REGISTRY_AND_RUNTIME_REFERENCE>"
```

Đây là **schema nội bộ**, không phải CycloneDX BOM JSON. Nếu không có telemetry, ghi `UNKNOWN` thay vì giá trị Boolean suy đoán.

### 13.3. Các loader không giống nhau

- Java `ServiceLoader`, URLClassLoader, OSGi/JAR plugins.
- Python `importlib` và package entry points.
- Node.js `require()`, `import()` và native `*.node`.
- C/C++ `dlopen` và codec/GPU device plugins.
- APM/profiling agent injection.
- CDN-delivered frontend scripts.
- Database extensions, ML model runners và vendor modules.

Phải biết nguồn package, loader API, quyền filesystem/network và có kiểm soát signer/hash trên đường load.

### 13.4. Container tự đổi code phá giả định immutable release

Một Pod có thể giữ `image@sha256:I` nhưng chạy plugin mới sau auto-update. Hậu quả:

- Không thể tái tạo bằng chỉ image digest.
- SBOM image cũ không phản ánh bytes loaded.
- Rollback image không rollback plugin.
- Hai replicas cùng image có plugin versions khác.
- Runtime writable path là nơi attacker có thể thay binary.

Ưu tiên immutable image rebuild/rollout. Với plugin cập nhật độc lập, quản trị nó như **release artifact có hash, scan, signature, approval, retention và monitoring**.

## 14. Kubernetes: nhiều nguồn phần mềm ngoài app image

### 14.1. Sơ đồ deployed/runtime components

```mermaid
flowchart TD
    APP["App image digest A"] --> POD["Pod runtime"]
    INIT["Init image digest I"] --> VOL["emptyDir/PVC"]
    CSI["CSI/external volume"] --> VOL
    REG["Plugin registry"] --> VOL
    VOL --> POD
    SIDE["Sidecar image digest S"] --> POD
    HOST["Node kernel/drivers/runtime"] -.-> POD
    APP -.-> SA["App image SBOM"]
    INIT -.-> SI["Init image SBOM"]
    SIDE -.-> SS["Sidecar SBOM"]
    POD --> OBS["Effective deployed/runtime inventory"]
    SA --> C["Linked evidence"]
    SI --> C
    SS --> C
    OBS --> C
```

SBOM app image A không tự bao gồm packages của I, S, node kernel hoặc bytes trong volume. Đây là **giới hạn scope hợp lệ** nếu công cụ chỉ được yêu cầu scan A.

### 14.2. Init container đưa plugin vào `emptyDir`

Ví dụ **chỉ review, không deploy nguyên văn**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: plugin-demo
  namespace: lab
spec:
  initContainers:
    - name: prepare-plugins
      image: registry.example.invalid/demo/preparer@sha256:<INIT_DIGEST>
      command: ["/bin/preparer", "--output", "/plugins"]
      volumeMounts:
        - name: plugins
          mountPath: /plugins
  containers:
    - name: app
      image: registry.example.invalid/demo/app@sha256:<APP_DIGEST>
      volumeMounts:
        - name: plugins
          mountPath: /app/plugins
          readOnly: true
  volumes:
    - name: plugins
      emptyDir: {}
```

Init container có thể ghi JAR/ELF vào `emptyDir` trước khi app chạy. App mount `readOnly: true` **không chứng minh plugin đáng tin**. Cần kiểm init image provenance, plugin hash, signed catalog và runtime loader allowlist.

### 14.3. Sidecar injection và node artifacts

Mutating admission có thể inject sidecar, agent hoặc volumes khác source Deployment YAML. Phải xem PodSpec **sau admission** và runtime resolved image identity. Node kernel, containerd/runc, CNI/CSI, GPU drivers và hostPath-mounted files thuộc host/deployment inventory, không phải app image packages.

### 14.4. Không đưa secret values vào SBOM

Secret volumes, projected tokens và CSI secret mounts cũng là runtime inputs, nhưng **không ghi passwords/private keys/API tokens thô vào SBOM**. Chỉ lưu reference type/path/policy metadata khi cần, bảo vệ metadata theo ACL và xử lý secret values tại secret manager.

## 15. Multi-platform và plugin có native binary riêng

### 15.1. Index không có nghĩa binaries giống nhau

```text
OCI index I
  linux/amd64 -> child manifest M1
  linux/arm64 -> child manifest M2

Dynamic plugin:
  amd64 -> codec-x86_64.so hash P1
  arm64 -> codec-aarch64.so hash P2
```

Tương tự image child M1/M2, plugin P1/P2 có thể khác libc/ABI/native dependencies. Một catalog chỉ ghi `codec@1.2` không đủ xác định bytes, architecture hoặc CVE exposure.

### 15.2. CPU features và nhánh runtime

Image `linux/amd64` có thể load optimized code theo CPU features (ví dụ AVX) trên node mới và fallback trên node cũ. Test một node không chứng minh mọi code path đã được nạp. Ghi node/platform/features theo scope và native plugin variants khi lập runtime inventory.

### 15.3. Attestation entries không phải runnable platforms

Một image index có thể chứa metadata/attestation descriptors (đôi khi hiện `unknown/unknown`). Đừng coi mọi descriptor là CPU architecture. Đọc media type/annotations, kiểm đúng child manifests cho release platforms và verify provenance/attestations theo subject.

## 16. SBOM schema diễn đạt bằng chứng, không tự phát hiện thành phần

### 16.1. Hạn chế của thu thập khác hạn chế của định dạng

SPDX và CycloneDX hỗ trợ mô tả components/packages, hashes, references và quan hệ theo **version của chuẩn**. Chúng không tự phân rã mọi packed binary hoặc dự đoán code sẽ được tải ngày mai. Có hai câu hỏi khác nhau:

1. **Representation:** dữ liệu đã biết có thể ghi hợp lệ ở schema nào?
2. **Evidence acquisition:** làm sao biết dữ liệu đó thực sự đúng với artifact và scope?

Một SBOM có thể **schema-valid mà vẫn thiếu hoặc sai dữ liệu** do generator hoặc quá trình phân tích. Signature chỉ giúp kiểm tra issuer/identity và tính nguyên vẹn của bản ghi, không tạo ra thông tin package không có.

### 16.2. Có thể cần nhiều linked BOMs

Ví dụ mô hình ý niệm:

```text
image-index I
   CONTAINS image-child M1 (amd64)
   CONTAINS image-child M2 (arm64)

image-child M1
   CONTAINS /app/server (file hash B)
   GENERATED_FROM build job J / source commit C

plugin P (file hash H)
   APPROVED_BY plugin catalog
   DEPLOYED_WITH workload release I
   OBSERVED_LOADING by Pod Q at time T
```

Các nhãn quan hệ trên là **minh họa**, không phải exact SPDX/CycloneDX relationship syntax. Một hệ thống có thể lưu file BOM riêng cho image, plugin, node/deployment rồi liên kết bằng digest, external references và attestations thích hợp theo schema/tool.

### 16.3. Không ghi version theo suy đoán

```yaml
unresolved_component:
  file: "/plugins/libcodec.so"
  sha256: "<ACTUAL_FILE_HASH>"
  file_type: "ELF shared object"
  suspected_family: "codec-lib"
  package_version: UNKNOWN
  discovery_method: "runtime-file-metadata"
  evidence_confidence: low
  disposition: MANUAL_REVIEW
```

Đây là record điều tra nội bộ, không phải SBOM chuẩn. Không ghi `codec-lib@2.0` vào production SBOM chỉ vì filename có vẻ giống: CVE matching có thể gây sai cả false positives và false negatives.

### 16.4. Correlation keys tối thiểu

- Source commit/tree digest.
- Builder identity, job ID, toolchain và build time.
- Final OCI index/child manifest digest và platform.
- Output binary/file hash.
- SBOM document ID/digest, tool/version/format.
- Plugin artifact URI, exact digest, signer identity.
- Kubernetes workload, Pod UID/node/namespace, runtime event UTC.
- Policy version và acceptance decision.

**Mỗi bằng chứng phải được gắn với đúng subject.** Không ghép một runtime plugin của release R2 vào image SBOM R1 chỉ vì cùng tên service.

## 17. Độ đầy đủ, độ chính xác và độ tin cậy của SBOM

### 17.1. Không tự tạo “95% complete”

Một báo cáo “SBOM bao phủ 95%” chỉ có ý nghĩa nếu **mẫu số được định nghĩa và phương pháp đo được kiểm chứng**. Với opaque binary và runtime plugins chưa tải, tổng số thành phần thực có thể **không xác định**. Con số cao không có giải thích thường tạo false confidence.

Nên dùng **coverage matrix và evidence confidence** thay vì một điểm số tùy ý.

### 17.2. Ma trận ví dụ

| Thành phần/phạm vi | Source | Build | Image scan | Runtime | Đánh giá |
|---|---|---|---|---|---|
| Debian packages | Không liên quan | Base metadata | dpkg recognized | Shared libs load | CONFIRMED cho OS image scope |
| npm code bundled thành JS | Lockfile có | Bundler graph | Không có npm metadata | Không đủ module mapping | PARTIAL |
| Go modules trong binary | `go.mod` | Build info | Một phần được detect | Binary đã chạy | PARTIAL/CONFIRMED tùy provenance |
| Remote plugin P | Plugin catalog | Không nằm trong build | Không có | Đã load file hash H | OBSERVED; cần verify P↔H |
| Proprietary packed binary | Không | File hash | Parser unsupported | Chưa thử feature | UNKNOWN |
| Sidecar packages | Sidecar source | Sidecar builder | Không nằm trong app image | Sidecar đang chạy | Khác artifact scope |

### 17.3. Ba thuộc tính cần tách

**Coverage** trả lời loại artifacts/paths/platforms/time nào đã được kiểm.  
**Confidence** nói về sức mạnh bằng chứng cho một package match.  
**Correctness** là dữ liệu name/version/relationship có chính xác không.

Ví dụ đã xác nhận file hash H tồn tại ở runtime, nhưng chưa biết package name/version: **file identity confidence cao**, **component identity confidence thấp**.

### 17.4. Trạng thái gợi ý

- `CONFIRMED`: nhận diện có evidence đáng tin trong scope.
- `PARTIAL`: biết file/component family nhưng thiếu version/relationships.
- `UNKNOWN`: chưa có đủ dữ liệu.
- `NOT_OBSERVED`: chưa thấy trong observation window.
- `NOT_IN_ARTIFACT`: không có trong artifact đã kiểm theo method đã mô tả.
- `MISSING`: report bắt buộc chưa có.
- `NOT_APPLICABLE`: control nằm ngoài scope có giải thích.
- `ACCEPTED_EXCEPTION`: đã duyệt risk gap có owner/expiry.
- `FAIL`: vi phạm policy đã được xác nhận.

`NOT_OBSERVED` **không được biến thành** “plugin không bao giờ load”. `UNKNOWN` **không được biến thành** PASS chỉ vì tool không báo CVE.

### 17.5. Flow review

```mermaid
flowchart TD
    A["Collect image/source/runtime evidence"] --> B["Verify subject digest, platform, scope"]
    B --> C{"Component identity có metadata?"}
    C -->|"Có"| D["Cross-check lockfile/vendor/build evidence"]
    C -->|"Không"| E["File hash/binary/archive review"]
    D --> F{"Version/source chắc chắn?"}
    E --> F
    F -->|"Có"| G["CONFIRMED + CVE/license analysis"]
    F -->|"Chưa"| H["UNKNOWN/PARTIAL, owner + follow-up"]
    G --> I["Link deployment/runtime observations"]
    H --> I
    I --> J["Release gate: approve/block/exception"]
```

## 18. Syft: vì sao source và image scans có thể khác nhau?

### 18.1. Các catalogers theo loại đầu vào

Syft dùng **catalogers** để đọc file patterns và package metadata. Theo hướng dẫn Syft, những catalogers mặc định có thể khác giữa **container image** và **source directory**. Image scan thường thiên về installed packages; directory scan có thể xem cả declared dependencies.

Do đó:

```bash
# Minh họa; chỉ dùng trên máy lab đã có Syft được phê duyệt.
syft dir:/path/to/source -o syft-json
syft registry.example.invalid/team/app@sha256:<REAL_DIGEST> -o syft-json
```

Hai report không nhất thiết có cùng packages/versions. Lệnh chỉ có ý nghĩa khi source/image thực có và người học có quyền scan; `<REAL_DIGEST>` không phải giá trị chạy được.

Nguồn hướng dẫn: [Syft Package Catalogers](https://oss.anchore.com/docs/guides/sbom/catalogers/).

### 18.2. Tùy chọn catalogers cần kiểm version

```bash
syft --version
syft --help
# Với phiên bản Syft hỗ trợ và source directory lab:
syft dir:/path/to/source --select-catalogers java,go
```

Nếu override defaults bằng một tập catalogers hẹp, bạn **có thể vô tình bỏ OS/Python/JS packages**. Để so sánh hai report, ghi exact catalogers/configurations và warning/error messages. Không tự suy scanner đã chạy “mọi analyzer” chỉ từ exit code 0.

### 18.3. Một binary/file được thấy không có nghĩa package đã được catalog

Trên final image chỉ có `app.bundle.js`, một JAR shaded hoặc packed executable, Syft có thể thấy files nhưng không khôi phục toàn bộ original package versions. Một số Go binaries/JARs hỗ trợ đọc metadata; kết quả thực phụ thuộc analyzer, byte structure và version.

Cách khắc phục không phải luôn đổi scanner: cần **build-time dependency graph, bundle manifests, provenance, file hashes và plugin catalog** bổ sung.

### 18.4. Đừng union hai BOMs thành “final-image contents”

Source SBOM có thể liệt kê devDependencies đã bị tree-shaking loại khỏi runtime. Image SBOM có OS packages không nằm trong source manifest. Gộp hai tập rồi gắn label tất cả “contained in final image” tạo false positives.

Thay vào đó, giữ nhãn scope **SOURCE_DECLARED, BUILD_RESOLVED, IMAGE_FOUND, EMBEDDED_WITH_EVIDENCE, MOUNTED, RUNTIME_OBSERVED** trong hệ thống nội bộ và ánh xạ đúng relationship semantics khi xuất chuẩn.

## 19. Phân tích archive/binary: vừa hữu ích vừa có giới hạn

### 19.1. Phương pháp và kết quả

| Công cụ | Bằng chứng | Giới hạn |
|---|---|---|
| `file` | Magic bytes/file format và architecture | Không có package source/version |
| `readelf -h` | ELF machine type | Không biết publisher |
| `readelf -d` | `NEEDED`/loader metadata | Không thấy static code/`dlopen` plugins |
| `jar tf`/`unzip -l` | Archive entries/nested JAR paths | Không bảo đảm components/shaded origins |
| `go version -m` | Go embedded build/module info | Có thể thiếu hoặc là `(devel)` |
| `sha256sum` | Artifact bytes identity | Không có package semantics |
| Build SBOM | Resolved build inputs | Không bảo đảm final output nếu không liên kết digest |
| Binary fingerprint | Possible match | Có rủi ro false match/version ambiguity |

### 19.2. Từ file hash đến package name là bước suy luận có chứng cứ

```text
File hash H
   ↳ build artifact output từ job J
   ↳ job J dùng source commit C và lockfile L
   ↳ verified provenance liên kết H với J
   ↳ build BOM ghi library-X@1.2
   ↳ final artifact scan xác nhận bytes H
```

Nếu không có provenance/digest mapping, việc thấy cùng tên `libX.so` chưa chắc là version 1.2. Nhà cung cấp có thể fork, rebuild hoặc backport code mà không đổi tên file.

### 19.3. An toàn khi xử lý archive không tin cậy

Một archive có thể có path traversal `../`, absolute paths, symlinks, ZIP bombs, lượng file cực lớn hoặc malformed headers. Ưu tiên liệt kê metadata trước, chỉ phân tích trong sandbox read-only có resource quotas. **Không chạy `unzip -o` lên host workspace chung**, không chạy `java -jar` hoặc packed executable chưa tin cậy chỉ để liệt kê packages.

### 19.4. SBOM cũng có metadata nhạy cảm

BOM có thể tiết lộ private package names, internal registry URLs, source paths hoặc product architecture. Lưu theo ACL/retention và redaction policy; không gửi raw private SBOM lên các dịch vụ public khi chưa được cho phép. Không bao giờ đưa secret values vào inventory.

## 20. Runtime observability nhìn được gì và thiếu gì?

### 20.1. Process memory maps

Trên Linux, `/proc/<pid>/maps` có thể thể hiện memory mappings của process, gồm executable/shared objects và anonymous regions. Một thao tác **chỉ đọc** trên host lab:

```bash
cat /proc/self/maps
```

Đây là process chạy `cat`, **không phải application server**. Để xem app, cần đúng PID namespace/quyền và thay `self` bằng PID thực khi được phép.

### 20.2. Giới hạn quan sát

- Chỉ snapshot tại thời điểm đo; library đã unload có thể bị bỏ sót.
- File bị delete/replace sau khi map làm path khác bytes mới.
- JIT/anonymous executable memory không có package name/version rõ.
- Pure Python/JS modules không tạo mapping `.so` riêng cho từng package.
- Process quá ngắn hoặc error path hiếm có thể không được quan sát.
- Kernel `hidepid`/namespace/ptrace controls có thể hạn chế truy cập.
- Một path `/plugins/libX.so` không đủ chứng minh publisher và version.

Có thể bổ sung loader tracing, auditd/eBPF hoặc EDR được phê duyệt để thu historical load events, nhưng cần đánh giá resource overhead, tenant privacy và quyền node. Không triển khai privileged monitoring agent trên production chỉ để thực hiện bài lab.

### 20.3. Observation window và workload test matrix

Một smoke test chỉ gọi `/healthz` không chứng minh plugin payment codec đã load. Test coverage có thể cần:

- API endpoints quan trọng.
- Configurations/feature flags.
- Tenant-specific and platform paths.
- Scheduled jobs và error/retry fallbacks.
- Startup/shutdown/hot reload.
- GPU/CPU feature variants.
- Plugin update/revocation flows.

Ngay cả full test matrix vẫn có đường chưa kích hoạt; runtime inventory là **bằng chứng những gì đã thấy**, không chứng minh những gì không thể xảy ra.

### 20.4. Correlate runtime file với release

Nếu telemetry báo process load `/plugins/libcodec.so`:

1. Ghi workload/Pod UID/node/platform/PID/time.
2. Xác định source: image, volume, host mount hay download.
3. Thu **file content digest** khi còn khả dụng, lưu chain of custody.
4. Đối chiếu plugin catalog, signer và approved version.
5. Gắn loaded-file event với release image digest và policy version.
6. Mở gap nếu path đã xóa, bytes không còn hoặc artifact origin UNKNOWN.
7. Đánh giá CVE/license và phản ứng theo blast radius.

Không suy package version chỉ từ pathname hoặc một process-map line.

## 21. Liên kết SBOM của nhiều artifact thành một bức tranh triển khai

### 21.1. Đừng ép mọi component vào image BOM

Giả sử một dịch vụ có:

- App image A, digest I.
- Sidecar image S.
- Init image J, tạo plugin vào volume.
- Plugin artifact P được tải riêng.
- Linux node N cùng container runtime.
- Browser assets từ CDN release C.

Chúng là **các subjects khác nhau**. Việc lưu mỗi component vào image I dưới quan hệ “contained” là sai nếu nó chỉ nằm trên node hoặc trong plugin volume.

### 21.2. Một deployment inventory có thể ánh xạ các subjects

```yaml
deployment_inventory:
  workload: "reporting-api"
  environment: "production"
  namespace: "reports"
  observed_at_utc: "<UTC_TIME>"
  app:
    image_digest: "sha256:<APP_INDEX>"
    platform: linux/amd64
    child_manifest_digest: "sha256:<APP_CHILD>"
    sbom_reference: "<APP_SBOM_DIGEST>"
  init:
    image_digest: "sha256:<INIT_IMAGE>"
  sidecar:
    image_digest: "sha256:<SIDECAR_IMAGE>"
  plugins:
    - artifact_hash: "<PLUGIN_HASH>"
      source: "<APPROVED_PLUGIN_REGISTRY>"
      version: "<VERIFIED_VERSION>"
      loaded: OBSERVED
  node:
    inventory_reference: "<NODE_INVENTORY_ID>"
  runtime_evidence:
    report_reference: "<RUNTIME_EVENTS_ID>"
  known_gaps:
    - "one optional encrypted plugin unavailable to scanner"
```

Đây là **schema đề xuất nội bộ**, không phải một CycloneDX hay SPDX object chuẩn. Production pipeline cần ánh xạ đúng thành phần/relationships tới chuẩn mà tổ chức chọn và tránh ghi secrets vào record.

### 21.3. Mối liên hệ nào cần tính toàn vẹn?

- **Source→builder→output:** signed build provenance hoặc bằng chứng tin cậy tương đương.
- **Output→image:** file hash và OCI manifest/child digest.
- **Image→SBOM:** SBOM subject và signature/attestation được verify.
- **Deployment→image:** Pod spec, resolved runtime imageID/child mapping.
- **Plugin catalog→downloaded file:** content digest, signature/publisher, policy decision.
- **File→loaded process:** runtime event, file hash, Pod UID/time/node.
- **Node→workload:** node inventory/host kernel/runtime version.

Nếu không liên kết được những đường này, có thể có nhiều SBOM nhưng **không biết chúng mô tả code nào thực đang chạy**.

### 21.4. Không giả định raw logs là trustworthy

Pod bị chiếm có thể ghi logs giả hoặc xóa dấu vết cục bộ. Với security-critical confirmation, ưu tiên registry/CI attestation, admission logs, provider audit hoặc telemetry được thu bên ngoài workload và có controls chống sửa. Cần giữ thời gian UTC và actor identity.

## 22. SBOM, VEX và reachability: giới hạn của mỗi nguồn

### 22.1. Có package không đồng nghĩa lỗ hổng exploitable

SBOM cho biết package/library **được nhận diện** trong một artifact/scope. Vulnerability scanner so nó với advisory data. Nhưng exploitability còn tùy:

- Vulnerable code thực có được compile/giữ trong bundle không?
- Reachable từ untrusted input hay không?
- Library được load qua nhánh runtime nào?
- Plugin có đang enabled ở tenant/environment cụ thể?
- Có patched vendor fork/backport không?
- Host/runtime privilege và network exposure ra sao?
- Version/advisory matching có chính xác không?

**Không kết luận** “không reachable” chỉ vì một healthcheck không load thư viện.

### 22.2. VEX có vai trò khác SBOM

**Vulnerability Exploitability eXchange (VEX)** có thể diễn đạt trạng thái ảnh hưởng và justification đối với một vulnerability theo product/artifact. Nó không phải phương pháp tự khôi phục hidden component identities hoặc phát hiện code tải động.

Nếu một VEX tuyên bố “not affected” vì code không hiện diện/reachable, phải có **evidence, subject, author/issuer và thời hạn review**. Một plugin được thêm sau build có thể làm thay đổi trạng thái đó dù image digest giữ nguyên.

### 22.3. Bốn tình huống cần phân biệt

| SBOM | Runtime plugin | CVE context | Cách xử lý |
|---|---|---|---|
| X có trong source BOM | X bị tree-shake ra khỏi output | Có thể không present ở runtime | Cần build-output evidence trước khi ghi VEX |
| X bị bundle, metadata không còn | Code X có trong binary | Scanner không match X | Dùng build graph/provenance, không coi sạch |
| Plugin Y không nằm trong app image | Y được load từ volume | CVE của Y ảnh hưởng runtime | Gắn plugin BOM, scan/patch Y |
| Plugin Z approved nhưng chưa load | Z có thể load theo feature flag | Exposure còn điều kiện | Review potential attack path, không lấy NOT_OBSERVED làm kết luận |

### 22.4. CVE mới không làm digest cũ thay đổi

Một artifact I có thể giữ nguyên bytes trong khi advisory database phát hiện CVE mới. Cần re-evaluate SBOM/plugin catalog và deployments đang sử dụng. Nếu remediation yêu cầu thay binary, phải build plugin/image mới, verify và rollout. **Re-scan không tự vá lỗi.**

## 23. Thiết kế release gate khi có code bundled và dynamic components

### 23.1. Gate phải kiểm được cả thành phần “khó thấy”

Một pipeline có thể chạy:

```mermaid
flowchart LR
    SRC["Source/lockfiles"] --> BUILD["Build + bundle + provenance"]
    BUILD --> IMG["Push final OCI image digest"]
    BUILD --> BBOM["Build dependency graph + BOM"]
    IMG --> SCAN["Image SBOM + binary/archive analysis"]
    SCAN --> COR["Correlate binary output / build evidence"]
    BBOM --> COR
    PLUG["Approved plugin versions + digests + BOM"] --> COR
    COR --> GATE{"Coverage + CVE/license + trust policy?"}
    GATE -->|"Pass"| DEP["Deploy digest-pinned"]
    GATE -->|"Unknown/Fail"| HOLD["Block or approved time-limited exception"]
    DEP --> OBS["Runtime file/module observations"]
    OBS --> DRIFT["Alert unexpected plugin or bytes"]
```

Đây là mô hình khái niệm, không phải công cụ tự thi hành nếu chưa cấu hình RBAC/IAM/admission/plugin loader/telemetry.

### 23.2. Các đầu vào bắt buộc

1. Source commit + trusted builder identity.
2. Exact final image digest/platform/child manifests.
3. Build dependency graph sau resolve và bundler configuration.
4. Image SBOM cho rootfs/files đã được catalog.
5. Evidence cho bundled/static components từ source/build/binary.
6. Danh sách plugin được phép tải, exact plugin digests và sources.
7. SBOM/CVE/license triage cho plugin artifacts khi policy yêu cầu.
8. Runtime/deployment constraints: mounts, egress, allowlists, Pod security.
9. Signature/provenance verification cho image và external artifacts.
10. Policy owner, approval, known gaps và retention.

### 23.3. Gate pseudocode

```text
require release.image_digest is present
require source_commit and approved_builder verified
require image_sbom.subject == inspected_image_manifest_digest
require all_target_platform_children_have_SBOM
require build_BOM linked to output_binary_hashes
require bundled_component_gaps triaged with owner

for each configured_dynamic_plugin:
  require plugin exact_digest and approved_source
  require signature/trust policy satisfied
  require component_inventory / CVE review for plugin artifact
  require loader enforced hash+origin allowlist

require deployment mounts and egress comply with plugin policy
require runtime telemetry/attestation sufficient for drift detection
require exceptions have approver, justification and expiry

if required_evidence_missing: HOLD
if confirmed_policy_violation: BLOCK
otherwise: RELEASE
```

Đây là **pseudocode**, không phải lệnh production. Một deployment không hỗ trợ plugin có thể đặt toàn bộ plugin section thành `NOT_APPLICABLE` khi có evidence loader không thể tải code ngoài artifact scope.

### 23.4. Gate phải chống tag race

Nếu pipeline quét `:staging` lúc tag trỏ D1, sau đó tag chuyển D2, results D1 không bảo đảm D2 đạt. Ràng buộc scan/SBOM/provenance tới **digest thực**, deploy theo digest và verify runtime resolved identity.

Plugin cũng tương tự: `plugin:stable` không thay content hash P1, và một plugin approval cho P1 không tự áp P2.

## 24. Thiết kế runtime không cho code bất ngờ xuất hiện

### 24.1. Cơ chế phòng ngừa ưu tiên

**Cách đơn giản nhất để giảm khoảng trống inventory** thường là không cho app tự tải/ghi executable code sau deploy. Khi thực tế cho phép:

- Immutable image digest, base image patch cadence.
- Read-only root filesystem khi app có thể chạy.
- Không mount writable code directories không cần.
- Drop capabilities, `allowPrivilegeEscalation: false` và seccomp `RuntimeDefault`.
- Non-root UID/GID và quyền file rõ ràng.
- Network egress allowlist tới plugin provider.
- Admission rules cho image/volumes/init containers/sidecars.
- Hạn chế ServiceAccount, CSI/hostPath và runtime sockets.
- Plugin allowlist enforced **trước khi load**, không chỉ audit sau.
- Signature/hash verification trên downloaded artifacts.
- Runtime file/load telemetry cho high-risk systems.

### 24.2. Các kiểm soát không thay nhau

| Control | Giảm rủi ro gì | Không bảo đảm |
|---|---|---|
| Read-only rootfs | Chặn ghi lên rootfs | Không chặn ghi vào writable volume |
| NetworkPolicy/egress | Giảm endpoints truy cập | Không chặn load plugin đã có trên volume |
| Container non-root | Giảm một số quyền process | Không ngăn đọc file plugin đã cấp |
| Seccomp/LSM | Hạn chế syscalls/file/resource operations | Không xác minh signer hoặc software version |
| Image digest pinning | Khóa image object | Không khóa remote plugin |
| SBOM+scan | Tăng visibility/vulnerability tracking | Không thay approval/enforcement |
| Signature verification | Xác nhận identity/bytes theo policy | Không chứng minh component không có CVE |
| Runtime monitoring | Phát hiện một số load/drift events | Không chặn mọi tấn công nếu không có policy |

### 24.3. Khi app thực sự cần plugin writable

Tạo một **volume/path chỉ cho plugin được duyệt**, hạn chế ai được ghi; app container có thể mount read-only sau khi plugin-preparer hoàn thành. Nhưng nếu plugin-loader có thể tải code mới vào một path khác hoặc dùng memory-only execution, mounted-volume policy một mình chưa đủ.

Cần threat model theo plugin loader thực tế, nguồn artifact và quyền process; không chỉ thiết kế Kubernetes YAML rồi coi đã chặn tất cả dynamic code.

### 24.4. CPU, ABI và runtime loaded dependencies

Nếu một plugin cần native libraries, acceptance tests phải chạy trên đúng OS/architecture/libc/driver. Một plugin hash P được duyệt cho AMD64 không tự được duyệt cho ARM64. Scan/test/signer policy áp trên từng binary artifact nếu chúng khác nhau.

## 25. Drift: phân biệt component drift với risk drift

### 25.1. Ba loại thay đổi

**Artifact drift:** Pod chạy image digest khác release đã phê duyệt.

**Runtime component drift:** image digest không đổi nhưng plugin/volume file hoặc injected agent thay; process load code khác so với approved inventory.

**Risk drift:** bytes không đổi, nhưng advisory database mới có CVE, vendor thu hồi signature hoặc publisher trust thay đổi.

### 25.2. Ma trận tín hiệu

| Tín hiệu | Giải thích ban đầu | Hành động |
|---|---|---|
| Pod resolved image digest khác approved | Image rollout/tag movement | Kiểm deployment/registry audit |
| Plugin file hash không thuộc allowlist | Unapproved code hoặc version drift | Contain, verify artifact origin |
| Runtime load event từ `/tmp` | JIT/legitimate extraction hoặc malicious injection | Triage origin/process/permission |
| Mới phát hiện SBOM source package nhưng final bundle không chứa | Source vs artifact scope mismatch | Build-output correlation |
| Signed plugin P1 vẫn chạy, CVE mới | Risk drift | Re-evaluate and patch/mitigate |
| Scanner đột ngột báo 0 packages | Tool config/DB/source lỗi hoặc rootfs metadata thay | Inspect scanner warnings |
| ARM64 child khác SBOM expected | Platform mix-up hoặc rebuild change | Verify index/child mapping |

### 25.3. Quan sát liên tục không phải quét liên tục mọi file

Thay vì liên tục quét toàn image filesystem gây chi phí cao, có thể:

- Cache SBOM theo immutable digest.
- Re-evaluate vulnerability data định kỳ.
- Collect runtime file-load events và hash artifacts được load.
- Monitor plugin registry publishes, signature changes và deployments.
- Re-scan khi plugin/image digest hoặc policy thay.
- Audit exceptions và đảm bảo không hết hạn im lặng.

Một file đã hash P1 nhưng đổi thành P2 trước lúc load là **TOCTOU problem** nếu verifier và loader không gắn với cùng bytes. Cần enforce digest từ content store/trusted loader, không chỉ đo và log ở thời điểm khác nhau.

### 25.4. Runtime observation gaps

Có thể bỏ sót short-lived processes, unusual languages, in-memory modules, files đã xóa và paths không được instrument. Báo coverage của detector theo node/runtime/version và **đừng coi không có alert là bằng chứng vắng code**.

## 26. Incident response khi phát hiện thành phần ngoài inventory

### 26.1. Kịch bản

Runtime monitor thấy `/app/plugins/payment-driver.so` được load bởi Pod có image digest I. Image SBOM và plugin registry allowlist không chứa artifact hash H. Đây là finding **unknown/unapproved**; không tự kết luận malware trước khi triage, nhưng cần xử lý theo mức độ rủi ro do đây là code có thể chạy trong workload xử lý thanh toán.

### 26.2. Runbook

```mermaid
flowchart TD
    ALERT["Unexpected loaded component hash H"] --> ID["Map process/Pod/node/platform/time/image I"]
    ID --> EVID["Preserve load event, file hash, Pod spec, registry/build audit"]
    EVID --> SOURCE{"Artifact source & signer verified?"}
    SOURCE -->|"Không"| CONTAIN["Contain plugin update/egress/workload per IR policy"]
    SOURCE -->|"Có"| TRIAGE["Review scope, vulnerabilities, change approvals"]
    CONTAIN --> SCOPE["Check other Pods/tenants, credentials & lateral paths"]
    TRIAGE --> SCOPE
    SCOPE --> FIX["Rebuild/replace or approve documented plugin artifact"]
    FIX --> VERIFY["Retest: inventory, signatures, CVE, native runtime & deny tests"]
    VERIFY --> MON["Update allowlist/SBOM linkage, alerts and retention"]
```

### 26.3. Bằng chứng cần giữ

- Image index/child digest và signer/provenance identity.
- Plugin path/hash, source, signature/publisher, timestamp.
- Node OS/architecture, Pod UID/namespace, process identity.
- Init/sidecar image IDs và mounted volumes/PVC details.
- Loader logs, runtime load events và network download traces.
- Registry/plugin catalog publish history và approval changes.
- Source/build SBOMs, vulnerability scan DB and tool versions.
- Relevant secrets/IAM permissions của workload.
- Runtime policy, network egress logs và observed behavior.
- Owner, risk decision, containment, rotation và postmortem.

Không in raw tokens/private keys trong incident report. Với host/registry/signing compromise, mở rộng phạm vi điều tra; không chỉ xóa plugin file hoặc rebuild một image rồi gọi đã khắc phục.

### 26.4. Containment vs evidence

Nếu plugin có khả năng exfiltrate credentials, ưu tiên containment theo runbook và risk level; đồng thời lưu bằng chứng ngoại vi đáng tin trước khi xóa ephemeral Pod hoặc volume khi khả thi. Một file đã delete có thể đang được process map trong memory; **xóa file không nhất thiết dừng code đang chạy**.

## 27. Tình huống quyết định sản phẩm và mức chấp nhận

### 27.1. Bốn mô hình phân phối

| Mô hình | Dễ kiểm kê? | Rủi ro chính | Khuyến nghị |
|---|---|---|---|
| Dependencies đầy đủ trong immutable image | Tương đối dễ | Bundled/opaque code vẫn có thể ẩn | Build BOM + image scan + pin digest |
| Plugin artifact pin digest, load từ trusted registry | Trung bình | Runtime availability, verification bypass | Plugin BOM + allowlist/signature + runtime audit |
| Plugin URL/tag mutable, runtime auto-update | Khó | Drift, supply-chain hijack | Hạn chế hoặc thiết kế lại lifecycle |
| User-supplied arbitrary plugins/scripts | Rất khó | Code execution của untrusted tenants | Strong sandbox, tenant isolation, explicit risk acceptance |

### 27.2. Khi nào có thể chấp nhận UNKNOWN?

Một thành phần chưa nhận diện version có thể được tạm chấp thuận nếu tổ chức có:

- Owner/approver và documented business need.
- Verified supplier/source artifact hash.
- Compensating controls: isolation, no secrets, restricted egress, quotas.
- Monitoring/alerts và patch notification process.
- Thời hạn exception và kế hoạch thu được metadata.
- Rollback/kill switch thử nghiệm.
- Dấu vết decision liên kết release artifact digest.

**Không** dùng `ACCEPTED_EXCEPTION` như một báo cáo package version giả hoặc PASS kỹ thuật.

### 27.3. Ưu tiên xử lý

| Finding | Ưu tiên định hướng |
|---|---|
| Runtime tải unsigned executable từ arbitrary URL | Cao, có thể block |
| Plugin được load có hash khác artifact đã duyệt | Cao, điều tra ngay |
| Opaque binary từ vendor đáng tin nhưng chưa có SBOM | Manual review với deadline |
| Sourcemap không công khai nhưng build BOM được verify | Có thể chấp nhận nếu coverage đáp ứng |
| Scanner không hỗ trợ nested JAR nhưng source graph đầy đủ | Cần output correlation/spot checks |
| Không thấy thư viện load trong một test 20 giây | Không đủ để kết luận “not affected” |

Các mức ưu tiên là ví dụ; cần xét service exposure, secrets, privileges, môi trường và asset criticality.

## 28. Bài thực hành 1 — So sánh source dependency với JavaScript bundle

### 28.1. Mục tiêu và môi trường

Xác định vì sao `package.json`, lockfile, source imports và final bundle **không phải cùng một loại inventory**. Bài có thể hoàn thành trên giấy. Nếu dùng workspace lab, **không chạy npm install hoặc build scripts từ repository không đáng tin**; chúng có thể thực thi lifecycle scripts và truy cập mạng.

### 28.2. Dữ liệu mô phỏng

Source manifest:

```json
{
  "name": "bundle-lab",
  "private": true,
  "dependencies": {
    "ui-format": "1.2.0",
    "date-lib": "3.0.0"
  },
  "devDependencies": {
    "test-runner": "5.0.0"
  }
}
```

```text
package-lock:
  ui-format@1.2.0 → transitive parse-core@2.1.0
  date-lib@3.0.0
  test-runner@5.0.0

Final image:
  /srv/assets/app-a1b2c3.js  (minified JS; no node_modules)
  /srv/assets/app-a1b2c3.js.map (not distributed)
  /srv/index.html

Deployed frontend:
  app-a1b2c3.js on image
  plugin-extra.js optionally loaded from CDN when feature enabled
```

Các tên/versions là **giả định**, không phải packages thật đã xác minh.

### 28.3. Nhiệm vụ

Điền ma trận:

| Thành phần | Declared | Resolved | Chứng cứ nằm trong bundle | Runtime availability |
|---|---|---|---|---|
| `ui-format` | Có | Có | Chưa có mapping xác thực | Có thể |
| `parse-core` | Không trực tiếp | Transitive | UNKNOWN | Có thể |
| `date-lib` | Có | Có | Có thể bị tree-shake | Có thể |
| `test-runner` | Dev dependency | Có | Không được giả có trong final | Không cần |
| `plugin-extra.js` | Không trong lockfile | Không | Không thuộc image | Chỉ khi CDN tải |

Viết rõ **làm sao xác nhận** phần nào của `app-a1b2c3.js` đến từ thư viện nào: bundler module manifest, build SBOM, output hashes, source/provenance, có thể là source map được bảo vệ.

### 28.4. Câu hỏi có đáp án định hướng

1. Có thể coi `test-runner` là final-image package chỉ vì source manifest ghi nó không? **Không.**
2. Image scanner không tìm `parse-core` có chứng minh code đã không được bundle? **Không.**
3. Runtime không tải `plugin-extra.js` trong smoke test có chứng minh production không bao giờ tải? **Không.**
4. Cách quản lý CDN plugin? **Pin content hash/version, trusted source, manifest và deployment integrity policy.**
5. Một source map public có luôn tốt cho bảo mật? **Không; cân nhắc thông tin proprietary/internal paths.**

**Tiêu chí đạt:** không gộp source, final output và runtime-loaded code thành một danh sách giả có độ chính xác tuyệt đối.

## 29. Bài thực hành 2 — Java nested JAR và shaded dependencies

### 29.1. Dữ liệu hai artifacts

**Artifact A:**

```text
app-boot.jar
  BOOT-INF/classes/com/example/App.class
  BOOT-INF/lib/spring-core-*.jar
  BOOT-INF/lib/json-helper-*.jar
```

**Artifact B:**

```text
app-shaded.jar
  com/example/App.class
  com/company/shadow/json/Parser.class
  META-INF/MANIFEST.MF
  (không còn json-helper.jar riêng)
```

Đây là hai **mô hình minh họa**, không phải một bản kê của JAR thực. Artifact A có dấu nested JAR; artifact B đã đổi package name/relocation.

### 29.2. Lệnh chỉ đọc nếu có file lab đáng tin

```bash
jar tf app-boot.jar
jar tf app-shaded.jar
```

Hoặc:

```bash
unzip -l app-boot.jar
unzip -l app-shaded.jar
```

Chỉ list entries, không chạy `java -jar`. Với archive không tin cậy, dùng sandbox/quota; không extraction ra thư mục chung.

### 29.3. Nhiệm vụ

- Liệt kê nested JAR packages mà scanner **có thể** nhận diện trong A.
- Với B, giải thích tại sao relocated classes không đủ khôi phục Maven coordinates.
- Ghi nguồn build Maven/Gradle graph, Shade/Shadow config và artifact digest cần đối chiếu.
- Chỉ ra classloader plugin path nào có thể load **JAR ngoài artifact B**.
- Phân biệt package inventory với runtime loaded classes.

### 29.4. Test tình huống khó

Scanner báo:

```text
A: json-helper 2.3 from BOOT-INF/lib/json-helper-2.3.jar
B: unknown classes com/company/shadow/json/*
```

Có nên kết luận B đã loại bỏ json-helper và hết CVE? **Không.** Library có thể đã được shaded/modified; cần build provenance và bytecode analysis với độ tin cậy phù hợp.

**Tiêu chí đạt:** trình bày được khác biệt nested archive vs shaded bytecode, không tự bịa version.

## 30. Bài thực hành 3 — Python wheel/zipapp và packed executable

### 30.1. Tình huống

Một nhóm có ba artifacts:

```text
A: wheels/client_lib-1.0.0-py3-none-any.whl
B: app.pyz (zipapp archive chứa modules)
C: app-onefile (PyInstaller or other packed executable)
```

Giả định A/B/C từ **build lab được phê duyệt**, không có file nhạy cảm.

### 30.2. Các phép kiểm tra read-only

```bash
# Liệt kê entries của wheel và zipapp chuẩn, không thực thi code.
unzip -l wheels/client_lib-1.0.0-py3-none-any.whl
unzip -l app.pyz

# Kiểm format/machine type của binary cuối khi có tool Linux.
file app-onefile
```

Đối với wheel, quan sát `*.dist-info/METADATA`, `WHEEL` và `RECORD` nếu được lưu. `RECORD` có thể ghi file hashes theo wheel packaging conventions; vẫn phải đối chiếu bytes/hashes thực.

### 30.3. Giới hạn phải nêu

- B có thể chứa code nhưng không có installed `dist-info` cho mọi dependency.
- C không nhất thiết đọc được bằng `unzip -l` vì PyInstaller onefile không phải ZIP thuần.
- C có thể giải nén libraries vào temp path khi chạy; image-only scan có thể chỉ thấy packed executable.
- Nếu runtime tải thêm Python plugin qua network, cả A/B/C inventory không tự bao phủ.
- Không thực thi app-onefile chỉ để xác định package khi binary không đáng tin.

### 30.4. Bảng nộp bài

| Artifact | Nhận diện qua metadata nào? | Rủi ro missing component | Evidence bổ sung |
|---|---|---|---|
| Wheel A | `.dist-info`/wheel tags | Bundled/native libs | File hash, wheel metadata, scanner |
| Zipapp B | ZIP entries và source/build data | Mất distribution boundaries | Resolved lockfile, build BOM |
| Packed exe C | PE/ELF, metadata tùy tool | Hidden embedded modules | Provenance, build artifacts, safe analysis |

**Tiêu chí đạt:** không dùng kết quả `unzip -l` của wheel để suy thành inventory của packed executable.

## 31. Bài thực hành 4 — Go binary và thư viện nạp động

### 31.1. Hai loại bằng chứng

Giả sử image lab `scratch` chỉ có `/app/server`, nhưng build sử dụng Go modules và process có thể nạp một native codec plugin thông qua library binding.

Một lần image scanner báo “0 installed OS packages”. Điều đó **không chứng minh** app không chứa code third-party.

### 31.2. Lệnh chỉ đọc trên binary lab đã được phép

```bash
file /path/to/server
readelf -h /path/to/server
readelf -d /path/to/server
go version -m /path/to/server
```

Các lệnh dùng host/lab tools; không yêu cầu chạy binary hay cài toolchain vào final image. Output phụ thuộc file thực; nếu không có Go build info hoặc dynamic section, ghi `UNKNOWN/NOT_PRESENT` theo loại evidence thay vì tự PASS.

### 31.3. Bài toán suy luận

- `go version -m` cho thấy module A: package có chắc reachable? **Không**, cần code/path analysis.
- `readelf -d` không thấy `libcodec.so`: plugin có chắc không thể tải? **Không**, có thể `dlopen` hoặc cơ chế dynamic plugin riêng.
- Final image có một ELF file: OS package count thấp có nghĩa dependency count thấp? **Không.**
- Nếu binary stripped metadata: nên làm gì? **Ghi hash, source commit, build graph/provenance và coverage gap.**
- Nếu plugin binary là ARM64 trong workload AMD64: review gì? **ABI/architecture mismatch và platform-specific artifact selection.**

### 31.4. Mẫu report

```text
App image/child digest:
Binary file path/hash:
ELF machine/format:
Dynamic NEEDED list:
Go build info source and confidence:
Source/build lockfiles:
Runtime plugin path/hash/source:
Known unknowns:
Next validation step:
```

**Tiêu chí đạt:** phân biệt static dependency evidence với runtime-loaded file evidence.

## 32. Bài thực hành 5 — Đọc runtime library maps mà không suy diễn quá mức

### 32.1. Tình huống và yêu cầu an toàn

Bài lab sử dụng **process của chính người học trong Linux lab**, không dùng quyền privileged, không truy cập `/proc` của Pod/người dùng khác và không cài eBPF kernel probes. Mục tiêu là hiểu observation window, không khám phá secrets trong process memory.

Có thể chạy:

```bash
cat /proc/self/maps
```

Đây là memory maps của **chương trình `cat`**, không phải của ứng dụng thanh toán. Chỉ cần thấy cột address ranges, permission flags, offset/device/inode và path entries.

### 32.2. Dữ liệu trace giả định

```text
t=10:00:00 process 125 loaded /usr/lib/libssl.so.3
t=10:01:02 process 125 dlopen /app/plugins/codec.so
t=10:01:15 process 125 dlclose /app/plugins/codec.so
t=10:02:00 /proc/125/maps snapshot: libssl.so.3, no codec.so
```

### 32.3. Câu hỏi

1. Vì sao snapshot 10:02 không thấy `codec.so`? **Plugin có thể đã unload.**
2. Có đủ chứng cứ tên/version codec package chỉ từ `codec.so` không? **Không**; cần file hash + provenance.
3. Nếu path `codec.so` đã bị xóa, có chắc process không còn code của nó? **Không**; memory mapping/copy có thể còn tùy loader/runtime.
4. Nếu một Python module thuần đã import, `/proc/<pid>/maps` có luôn hiện file `.py`? **Không**.
5. Runtime trace chỉ ghi `libssl.so.3` có bao phủ mọi code path? **Không**.
6. Nếu không có permission đọc process khác? Ghi **NOT_RUN/permission boundary**, không dùng `sudo` hoặc `--privileged` để vượt policy.

### 32.4. Bằng chứng tối thiểu

```text
Process and container identity:
PID namespace / host:
Observation start/end UTC:
Collector/version:
Event type: map/load/unload
File path at event time:
File hash if safely available:
Source artifact/plugin catalog:
Possible missed events:
Confidence and next action:
```

**Tiêu chí đạt:** phân biệt **process mapping snapshot** với **lịch sử đã load** và **toàn bộ tập plugins có thể load**.

## 33. Bài thực hành 6 — Kiểm tra Pod có thể nhận phần mềm ngoài app image

### 33.1. Điều kiện

Có quyền read-only tới namespace **lab được cấp phép**. Bài không đọc Kubernetes Secret objects, không `kubectl exec` vào production, không mount hostPath và không tạo Pod mới. Nếu không có cluster, thực hiện bằng mẫu YAML ở mục 14.

### 33.2. Quan sát Pods và architecture

```bash
kubectl config current-context
kubectl get pods -n lab -o wide
kubectl get nodes -L kubernetes.io/arch,kubernetes.io/os
```

Tùy quyền, xem tên containers/images:

```bash
kubectl get pod plugin-demo -n lab \
  -o jsonpath='{.spec.initContainers[*].image}'

kubectl get pod plugin-demo -n lab \
  -o jsonpath='{.spec.containers[*].image}'

kubectl get pod plugin-demo -n lab \
  -o jsonpath='{.spec.volumes[*].name}'

kubectl get pod plugin-demo -n lab \
  -o jsonpath='{.status.containerStatuses[*].imageID}'
```

Tên `plugin-demo` chỉ là ví dụ; cần thay bằng Pod thật được phép kiểm. `imageID` có thể là manifest/config/CRI-specific format, không tự bằng top-level index digest.

### 33.3. Nhiệm vụ

Từ Pod spec (hoặc YAML mẫu), lập:

| Thành phần | Source artifact | Vị trí trên runtime | Có trong app-image SBOM? |
|---|---|---|---|
| Application | App image digest A | App container rootfs | Có thể, nếu được catalog |
| Init container | Init image digest I | Init container | Không tự thuộc SBOM A |
| Plugin output | Init process / registry | Shared `emptyDir` | Không trong prebuilt image A |
| Sidecar | Sidecar image digest S | Sidecar rootfs | Không tự thuộc A |
| CSI-host artifacts | Driver/provider/node | Mounts/node | Cần inventory riêng |

Chú ý **không dùng `kubectl get secret -o yaml`** hoặc in env values. Inventory code/artifact không đòi tiết lộ credentials.

### 33.4. Những câu hỏi cần trả lời

- Ai được phép sửa `initContainers` và `volumes`?
- Plugin-preparer đọc code từ registry nào; có pin digest/hash không?
- App loader có kiểm signature/plugin allowlist?
- Volume `readOnly` ở app có thực sự ngăn update từ sidecar/init process không?
- Có cùng plugin hash trên hai Pod replicas và hai architectures không?
- Bằng chứng nào cho biết plugin thực sự được load, không chỉ tồn tại trong volume?

**Tiêu chí đạt:** không khẳng định app image SBOM bao phủ toàn bộ phần mềm trong Pod.

## 34. Bài thực hành 7 — Đối chiếu Syft source/image với plugin artifact

### 34.1. Điều kiện và phạm vi

Syft được cài đặt từ nguồn/phương pháp được tổ chức phê duyệt. Có một directory source **lab** và một image **lab** được phép đọc. Nếu cần truy cập registry, chỉ sử dụng mạng/credential được cấp quyền.

### 34.2. Các lệnh mẫu

```bash
syft version

# Scan source directory lab: có thể thấy declared dependency metadata.
syft dir:./lab-source -o syft-json > source-sbom-lab.json

# Scan image lab: thường thấy installed components.
syft secure-lab:review -o syft-json > image-sbom-lab.json
```

Nếu image không tồn tại hoặc Syft không có quyền đọc Docker daemon/registry, dừng và ghi `NOT_RUN`. Không sử dụng tag public thực cho sản phẩm nội bộ và không xuất nội dung SBOM proprietary ra kênh công khai.

### 34.3. Bài toán

Giả sử có kết quả giả định:

```text
Source SBOM:
  npm dependencies: A, B, C, D
  dev-only package: T

Image SBOM:
  OS package base: O1, O2, O3
  Bundled binary: app.js, no npm names identified

Runtime:
  app loaded plugin-P from approved registry with hash H
```

Hãy phân loại theo:

- **DECLARED:** source A/B/C/D/T.
- **RESOLVED:** chỉ khi có lockfile/resolver evidence.
- **FOUND_IN_IMAGE:** O1/O2/O3 và artifact file `app.js`.
- **EMBEDDED:** A/B/C/D **chưa chắc**; cần build-output mapping.
- **EXTERNAL_PLUGIN:** plugin-P hash H, phải có BOM/scan riêng.
- **OBSERVED:** sự kiện load plugin-P với timestamp/Pod identity.
- **UNKNOWN:** thành phần chưa biết do packed format hoặc thiếu parser.

### 34.4. Nhiệm vụ chất lượng

1. Ghi Syft tool version và nguồn đầu vào.
2. Kiểm danh sách catalogers/configuration theo phiên bản.
3. Không lấy difference count làm bằng chứng tool sai.
4. Đối chiếu output hashes với build/provenance.
5. Đề xuất một plugin inventory record mà **không thêm P vào image rootfs SBOM sai scope**.
6. Ghi ít nhất ba loại uncertainty và owner cần xử lý.

**Tiêu chí đạt:** tạo được correlation report, không union toàn bộ source/image/plugin packages thành một tập “shipped in image”.

## 35. Bài thực hành 8 — Release gate khi phát hiện plugin ngoài inventory

### 35.1. Tình huống tabletop

Một release production có:

```text
App image index: I
AMD64 child: M1
ARM64 child: M2

Build BOM: source C with libs A, B
Image SBOM M1: Debian packages + /app/server
Image SBOM M2: Alpine packages + /app/server

Approved plugin:
  name: telemetry-codec
  digest: P1
  signer: trusted-publisher

Runtime observed on ARM64:
  /plugins/telemetry-codec.so
  hash: P2 (P2 != P1)
  source: unknown
  first seen: 2026-12-14T10:12:00Z

CI gate:
  scan only M1
  plugin allowlist checks file name, not content hash
```

Các hashes là ký hiệu. Timestamp chỉ phục vụ tình huống giả định, không phải incident thực.

### 35.2. Phát hiện tối thiểu

- ARM64 child M2 chưa có vulnerability/complete inventory evidence.
- Plugin hash runtime **khác** digest P1 được duyệt.
- Source/signer của P2 chưa xác thực.
- Loader policy chỉ so filename có thể bị bypass bằng bytes thay.
- Chưa biết app đã dùng P2 để làm gì hoặc có lộ secrets không.
- Cùng index I không làm plugin P2 tự approved.

### 35.3. Thiết kế gate sửa lại

```text
Build:
  verified source C + builder
  capture image index I and child M1/M2
  build BOM linked to each output binary

Assessment:
  require image SBOM + native tests on M1, M2
  require plugin P1 exact digest + signer + SBOM/CVE review
  require runtime loader checks signature/hash before load

Deployment:
  pin index digest I
  restrict writable plugin directories and egress
  admission policy for init/sidecars/volumes
  maintain approved plugin digest set per platform

Runtime:
  collect file-load hash + Pod UID/node/time
  if loaded artifact not approved: alert/contain
  periodically re-evaluate CVEs of I and P1
```

### 35.4. Quyết định theo trạng thái

| Kiểm soát | Status | Kết quả |
|---|---|---|
| M1 SBOM | Có | Có thể PASS nếu schema/coverage hợp lệ |
| M2 SBOM | MISSING | Block multi-platform release hoặc giới hạn ARM64 |
| P1 signature | Verified | Không chấp thuận P2 |
| P2 signer/source | UNKNOWN | Contain/review |
| Runtime loader filename-only policy | FAIL | Sửa enforcement |
| Incident scope | Chưa biết | Triage Pod secrets/egress/other nodes |
| Rollback | Chưa test | Verify registry/plugin artifact retention |

### 35.5. Câu hỏi

1. Có nên xóa report P2 để “CI xanh” không? **Không**, phải giữ evidence và xử lý root cause.
2. Nếu P2 do release hợp lệ nhưng chưa cập nhật allowlist? **Still unapproved until process reconciles**, cần approval/verification, không tự gọi malware.
3. Nếu P2 load trong ARM64 node, có chắc AMD64 không bị ảnh hưởng? **Không**, cần inventory và runtime events cả hai pools.
4. Xóa plugin file có chấm dứt code đã load? **Không chắc**, có thể vẫn còn trong process memory.
5. Có phải rebuild image I sẽ tự revoke plugin P2? **Không**, nếu remote registry/plugin loader còn cho tải P2.
6. Nếu vulnerability DB thay sau release, nên làm gì? **Re-evaluate inventory artifacts và patch/mitigate theo policy**.

**Tiêu chí đạt:** trình bày được một release policy **vừa kiểm image, vừa kiểm plugin artifact, vừa kiểm runtime drift** và có xử lý thiếu evidence minh bạch.

## 36. Checklist kiểm chứng SBOM khi dùng phần mềm đóng gói hoặc tải động

### 36.1. Định nghĩa subject và thời điểm

- [ ] Đã biết service, source commit và build job chính xác.
- [ ] Đã biết final OCI index/manifest digest và registry repository.
- [ ] Với multi-platform, đã liệt kê runnable child manifests và `os/arch/variant`.
- [ ] Đã phân biệt image ID/config digest với registry manifest/index digest.
- [ ] Đã ghi source/snapshot/tool/version/UTC timestamp của mỗi BOM.
- [ ] Đã phân biệt source BOM, build BOM, image BOM, deployed inventory và runtime observation.
- [ ] Có linkage giữa build output binary hash với source/build dependency graph.
- [ ] Bản BOM có schema đúng version và signature/provenance được verify theo policy.
- [ ] Không gắn mọi source dependency thành “contained in final image” theo suy đoán.

### 36.2. Bundling và package identity

- [ ] Đã xác định frontend JavaScript bundles/chunks có source/build mapping.
- [ ] Đã review nested Java JARs, shaded/relocated classes và application server dependencies.
- [ ] Đã review Python wheels, zipapp, packed executables và native extensions.
- [ ] Đã đọc được Go/Rust/C/C++ build/link metadata khi có.
- [ ] Đã phân biệt static libraries với dynamic `DT_NEEDED` dependencies.
- [ ] Đã đánh giá plugins/loaders không hiển thị trong main binary import list.
- [ ] Có record hash/source/confidence cho unknown binary artifacts.
- [ ] Không suy package version từ tên file, SONAME hoặc symbol duy nhất.
- [ ] Không coi package manager DB rỗng ở distroless/`scratch` là zero dependencies.
- [ ] Không chạy untrusted executable hoặc unpack archive nguy hiểm trên host production.
- [ ] Có chính sách giới hạn archive size/depth và resource quotas khi scan.

### 36.3. Runtime acquisition và deployment scope

- [ ] Đã kiểm kê init containers và sidecar image digests riêng.
- [ ] Đã review `emptyDir`, PVC, CSI, hostPath và shared writable mounts.
- [ ] Có catalog cho remote plugins, exact hashes và signer identities.
- [ ] Plugin loader enforce approval trước khi load, không chỉ log afterward.
- [ ] Runtime egress và plugin sources có allowlist hợp lý.
- [ ] Không để arbitrary code tải từ unsigned/mutable `latest` trong production.
- [ ] APM/injected agents và CDN chunks được link đúng deployment scope.
- [ ] Có inventory host kernel/runtime/driver riêng nếu ảnh hưởng workload.
- [ ] Không ghi Secret values/private keys vào SBOM hoặc runtime evidence.
- [ ] Có platform-specific plugin records và native compatibility tests.
- [ ] Đã test hot reload/update và xử lý plugin tồn tại ngoài allowlist.
- [ ] Runtime observations có window, method, node, PID/workload identity và gaps.

### 36.4. CVE/risk gate và vận hành

- [ ] Vulnerability report dùng đúng SBOM subject và advisory DB version/time.
- [ ] Vendor patches, fork/backport và actual code reachability được xem xét.
- [ ] VEX/not-affected statement có evidence và subject đúng khi dùng.
- [ ] Unknown/missing components không bị coi PASS.
- [ ] Đã xác định owner/approver/expiry cho mọi exception.
- [ ] Plugin/image signatures, trusted publishers và release provenance được verify.
- [ ] Registry retention giữ image/child blobs và plugin artifacts để rollback.
- [ ] Có monitoring artifact drift, runtime component drift và risk drift.
- [ ] Có negative test để chặn plugin sai signer/digest.
- [ ] Có runbook điều tra runtime loaded code không có trong SBOM.
- [ ] Thực tế production dùng image/plugin versions đã được kiểm, không chỉ mutable tags.
- [ ] Khi thay code, cập nhật BOM, scan, tests, approvals và rollout record.

## 37. Các ngộ nhận cần tránh

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “SBOM hợp lệ theo SPDX/CycloneDX nghĩa đầy đủ.” | Schema validity không bảo đảm discovery completeness. |
| “Không thấy thư viện trong SBOM nghĩa không có trong executable.” | Có thể đã bundle, shade, static link hoặc bị obfuscate. |
| “Package name nằm trong source lockfile nghĩa có trong final image.” | Dev-only/tree-shaken dependencies có thể không ship. |
| “Một file bundle chỉ là một thành phần.” | Có thể chứa code từ nhiều thư viện. |
| “Minified JS không thể có CVE vì không còn tên package.” | Mã vulnerable có thể vẫn nằm trong bundle. |
| “Source map tự chứng minh đúng package versions.” | Cần kiểm nguồn/build/provenance và công cụ tạo map. |
| “`import()` trong JS luôn tải qua Internet.” | Có thể load local/prebuilt chunk hoặc remote asset tùy build/deployment. |
| “Một JAR Spring Boot giống shaded JAR.” | Nested jars giữ một số ranh giới, shaded classes có thể mất Maven identity. |
| “`pom.properties` luôn đáng tin.” | Metadata có thể thiếu hoặc tự khai, cần verify với build. |
| “Python PyInstaller executable là ZIP thuần.” | Onefile format có thể khác, dùng analyzer phù hợp. |
| “`site-packages` từ builder chắc có trong final image.” | Multi-stage/packing có thể biến đổi hoặc không ship. |
| “Static Go binary có zero dependencies.” | Code modules/standard library vẫn có thể được link vào executable. |
| “`readelf -d` không thấy libX thì app không dùng libX.” | Có thể static link hoặc nạp động qua `dlopen`. |
| “Mọi thứ có `.so` trong filename đều được load.” | File có mặt không chứng minh process đã nạp. |
| “`/proc/pid/maps` là inventory vĩnh viễn.” | Chỉ snapshot, có thể bỏ lỡ load/unload trước đó. |
| “Không thấy plugin trong smoke test nghĩa nó không thể chạy.” | Feature flags/tenants/error paths có thể chưa kích hoạt. |
| “Packed file khó scan chắc là malware.” | Phải xét origin/trust/evidence, không kết luận từ thiếu metadata. |
| “Packed file khó scan chắc vô hại.” | UNKNOWN cần manual review và compensating controls. |
| “Một scanner hỗ trợ JAR thì chắc đọc mọi nested/encrypted archive.” | Phụ thuộc analyzer settings, depth/format/size limits. |
| “Để tăng coverage cứ tắt mọi giới hạn decompression.” | ZIP bomb, memory/disk exhaustion là rủi ro thực. |
| “Image digest I khóa luôn plugin tải từ URL.” | Chỉ khóa image object; plugin cần digest/policy riêng. |
| “Plugin ở registry là plugin được phê duyệt.” | Available khác approved, downloaded, loaded, executed. |
| “Plugin filename hợp lệ tức đúng binary.” | Cần hash và trusted signature/origin. |
| “Một SBOM app image bao phủ init container/sidecar.” | Đó là image artifacts khác, cần BOM riêng. |
| “`readOnlyRootFilesystem` chặn plugin từ PVC.” | Writable volume vẫn có thể chứa code; cần mount/loader policy. |
| “Kubernetes Secrets phải được copy vào SBOM để inventory runtime.” | Không ghi giá trị secret; quản trị bằng secrets system. |
| “Cùng OCI index digest nghĩa ARM64/AMD64 chạy cùng bytes.” | Index chọn child manifests khác nhau. |
| “Một SBOM AMD64 đủ kiểm ARM64.” | Native libraries/plugins có thể khác theo platform. |
| “`unknown/unknown` index entry là CPU mới.” | Có thể là attestation/metadata descriptor. |
| “Union source BOM và image BOM sẽ luôn đúng hơn.” | Dễ tạo false positives nếu gắn sai scope/relationships. |
| “CVE scanner không báo tức component không có CVE.” | DB/coverage/identification/reachability đều có giới hạn. |
| “VEX not affected nghĩa library không tồn tại.” | Cần xem cụ thể status/justification, subject và evidence. |
| “Signature xác thực nghĩa code không có lỗ hổng.” | Signature kiểm origin/integrity theo policy, không thay security assessment. |
| “No runtime alerts nghĩa không có dynamic code.” | Sensor có observation windows/blind spots. |
| “Runtime loaded file path đủ định danh package/version.” | Same path có thể trỏ bytes khác. |
| “Xóa plugin file dừng code đã load ngay.” | Process memory có thể còn code, cần containment đúng. |
| “SBOM không đổi nghĩa risk không đổi.” | Advisory/vendor trust/attack intelligence có thể thay. |
| “Re-scan image cũ làm hết lỗ hổng.” | Cần patch/rebuild/redeploy hoặc mitigation thực. |

## 38. Câu hỏi ôn tập có đáp án định hướng

1. **SBOM là gì?** Bản kê thành phần phần mềm/relationships với metadata theo schema và phương thức tạo.
2. **Tại sao SBOM valid có thể thiếu?** Schema kiểm định biểu diễn, không chứng minh mọi code được phát hiện.
3. **Bundling là gì?** Kết hợp nhiều modules/dependencies vào artifact output.
4. **Minification làm inventory khó ra sao?** Tên/ranh giới module/package có thể mất.
5. **Shaded JAR khác nested JAR thế nào?** Shaded có thể đổi/ghép classes, nested còn JAR files riêng.
6. **Source graph có luôn giống final runtime?** Không, do dev-only dependencies, tree-shaking, multi-stage build.
7. **Một image chỉ có `server` static nghĩa không có third-party code?** Không.
8. **`go version -m` giúp gì?** Tìm Go embedded build/module metadata nếu có.
9. **Nếu Go build info thiếu nên làm gì?** Link provenance/source build graph và ghi coverage gap.
10. **`DT_NEEDED` thể hiện gì?** Dynamic libraries được main ELF khai báo trực tiếp, không phải mọi plugin.
11. **Vì sao `dlopen` khó kiểm?** Plugin được chọn theo điều kiện runtime, không nhất thiết có trong ELF `NEEDED`.
12. **Runtime download khác build download ở đâu?** Runtime bytes có thể không nằm trong final OCI image.
13. **Kubernetes init container liên quan gì?** Có thể đặt executable vào shared volume trước khi app chạy.
14. **SBOM của app image bao gồm sidecar không?** Không tự động, sidecar có image artifact riêng.
15. **Plugin mount read-only là trusted chưa?** Chưa; vẫn phải verify origin/hash/signature.
16. **`import()` JS luôn là remote download không?** Không.
17. **Nếu JS chạy chunk từ CDN thì catalog ở đâu?** Deployment/CDN asset manifest + release integrity.
18. **PyInstaller onefile luôn là ZIP không?** Không.
19. **Có thể tin tên file `libfoo.so.1` để suy patched version không?** Không.
20. **Tại sao phải hash file thực được load?** Bởi path/name không cố định content.
21. **`/proc/<pid>/maps` có là lịch sử mọi library loads?** Không, chủ yếu snapshot mapping.
22. **Runtime test chưa gọi một endpoint có chứng minh plugin không tồn tại?** Không.
23. **Ứng dụng dùng JIT/anonymous memory có thể khó inventory vì sao?** Không có file/package mapping trực tiếp.
24. **Scanner thiếu encrypted archive metadata nên kết luận gì?** UNKNOWN/MANUAL_REVIEW.
25. **Có nên giải nén archive không tin cậy lên host?** Không, dùng sandbox/quota.
26. **Có thể dùng SBOM source làm BOM final image không?** Không nếu chưa correlate output.
27. **PURL/version có thể tự đoán từ bundled code không?** Không nên; cần evidence.
28. **Hai Syft scans khác nhau là lỗi?** Không nhất thiết, source/image catalogers/scope khác.
29. **Override Syft catalogers bừa có rủi ro gì?** Bỏ sót ecosystem/package matches.
30. **Một nguồn package metadata tin cậy cho Go là gì?** Build info/provenance nếu xác thực được.
31. **Cùng index digest I có thể có hai child binaries không?** Có.
32. **Plugin P trên amd64 có tự là P trên arm64 không?** Không, cần platform-specific hashes.
33. **Attestation `unknown/unknown` có phải runtime platform?** Không mặc định.
34. **Plugin available có bằng approved không?** Không.
35. **Approved có bằng loaded không?** Không.
36. **Loaded có bằng executed trong mọi request không?** Không.
37. **Để chứng minh plugin không bị thay, cần gì?** Exact digest/signature verification được enforce tại load path.
38. **SBOM image không chứa plugin P có phải SBOM sai không?** Không nếu P ngoài image, nhưng deployment inventory thiếu P nếu không ghi.
39. **VEX có tìm được dependency ẩn không?** Không, VEX diễn đạt vulnerability impact theo evidence.
40. **Một not-affected VEX có thể bị invalid bởi plugin mới?** Có nếu plugin làm thay scope/reachability.
41. **Risk drift là gì?** Advisory/threat information đổi dù artifact bytes không đổi.
42. **Component drift là gì?** Runtime chạy code/plugins ngoài approved inventory.
43. **Artifact drift là gì?** Image/plugin digest thực khác approved release.
44. **Một hash cho file chứa nhiều modules có cho biết tên tất cả modules không?** Không.
45. **Tại sao cần build-output binary hash mapping?** Ràng buộc source/build BOM với đúng bytes được ship.
46. **Có thể chỉ giữ tag `stable` để chứng minh artifact?** Không, tag có thể mutable.
47. **Một positive runtime trace là bằng chứng gì?** File/module đã được quan sát tại thời điểm/scope cụ thể.
48. **Một negative trace là bằng chứng gì?** Chưa quan sát trong window, không chứng minh vắng mãi mãi.
49. **Monitoring plugin có thay SBOM không?** Không, là nguồn bổ sung về runtime.
50. **Giải pháp nào giảm gap tốt nhất khi không cần plugin động?** Không cho runtime download/execute arbitrary code, rebuild immutable image.
51. **Cần gì nếu plugin động bắt buộc?** Approved registry, digest/signature, plugin BOM/scan, loader enforcement và runtime audit.
52. **App image `read-only` có vẫn tải code vào volume được không?** Có thể, nếu volume writable.
53. **Có nên ghi raw tokens vào BOM để mô tả runtime config không?** Không.
54. **Khi phát hiện plugin hash khác allowlist phải làm gì?** Triage/contain, giữ evidence, kiểm origin và incident scope.
55. **Vì sao không chỉ xóa plugin file để khắc phục?** Code có thể đã load, source/policy chưa sửa.
56. **Mục tiêu cuối bài?** Hiểu SBOM theo **artifact + scope + thời điểm + evidence**, và bổ sung runtime/plugin metadata đúng cách.

## 39. Tài liệu tham khảo và kết luận

Tài liệu nên được đối chiếu theo **version thực tế của Docker, Kubernetes, SPDX/CycloneDX, Syft, compiler, bundler và scanner**. Không sao chép phiên bản package trong ví dụ như thể đang hiện hành:

- [CISA — Software Bill of Materials](https://www.cisa.gov/sbom) — bối cảnh SBOM, cách sử dụng và visibility của supply chain.
- [SPDX Specification](https://spdx.dev/specifications/) — mô hình BOM, packages/files và relationships.
- [CycloneDX Specification](https://cyclonedx.org/specification/overview/) — BOM components, dependencies, evidence/relationships theo schema.
- [CycloneDX — Vulnerability Exploitability eXchange](https://cyclonedx.org/capabilities/vex/) — vulnerability impact statements và justification.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifest, index, config và layers.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — content-addressed artifact distribution.
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — build/runtime artifacts khác nhau.
- [Docker — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/) — architecture-specific child images.
- [Docker Buildx — imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/) — image index và manifests.
- [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/) — provenance/SBOM attestations và image metadata.
- [Syft](https://github.com/anchore/syft) — software package catalogers và SBOM generation.
- [Syft — Package Catalogers](https://oss.anchore.com/docs/guides/sbom/catalogers/) — phân biệt catalogers theo input và cấu hình.
- [Syft — Configuration Reference](https://oss.anchore.com/docs/reference/syft/configuration/) — parser/cataloger settings và giới hạn archives.
- [Syft — Go Support](https://oss.anchore.com/docs/capabilities/go/) — Go build/module metadata extraction.
- [Grype](https://github.com/anchore/grype) — vulnerability matching với image/SBOM.
- [Trivy Documentation](https://trivy.dev/latest/docs/) — image/SBOM vulnerability scanning và limitations theo mode.
- [Webpack — Code Splitting](https://webpack.js.org/guides/code-splitting/) — chunks/dynamic import khi bundling.
- [Maven Shade Plugin](https://maven.apache.org/plugins/maven-shade-plugin/) — relocation/shading và JAR contents.
- [Python importlib](https://docs.python.org/3/library/importlib.html) — dynamic imports.
- [PyInstaller — Operating Mode](https://pyinstaller.org/en/stable/operating-mode.html) — one-file/frozen Python executables.
- [Go Command — Embedded Build Info](https://pkg.go.dev/cmd/go#hdr-Print_Go_version) — `go version -m`.
- [Kubernetes — Init Containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/) — init workloads trước app.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — shared/ephemeral/persistent volume scope.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image digest, runtime pull và platform.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — privilege/UID/rootfs controls.
- [Sigstore — Verify Signatures](https://docs.sigstore.dev/cosign/verifying/verify/) — signing identity/trust verification.
- [SLSA Framework](https://slsa.dev/) — build provenance và trusted output identity.

### 39.1. Sơ đồ tư duy cuối bài

```text
SOURCE:
    manifests, lockfiles, dependency graph
          ↓
BUILD:
    bundler/compiler, shading, static linking, transformation
          ↓
FINAL IMAGE:
    OCI digest + files + OS packages + identifiable binaries
          ↓
ARTIFACT SBOM:
    discovered components with known coverage/unknowns
          │
          ├── Deployment: init/sidecars, CSI/PVC, node/driver
          └── Runtime: dynamic imports, dlopen, plugin download, CDN
                            ↓
    Linked plugin/deployment/runtime evidence
                            ↓
    CVE/license/VEX + provenance/signature + release policy
                            ↓
    Monitoring: unexpected code, component drift, risk drift, IR
```

### 39.2. Ba nguyên tắc kết luận

**Thứ nhất: không nhầm “đã quan sát” với “toàn bộ có thể tồn tại”.** Một image SBOM mô tả artifact trong phạm vi công cụ có thể thu thập. Một runtime trace mô tả điều đã được quan sát. Cả hai đều có blind spots, nên cần ghi rõ thời điểm, platform và phương pháp.

**Thứ hai: lấy bằng chứng trước khi gán package identity.** Với bundle, shaded JAR, static executable hoặc encrypted plugin, nên dùng source/build graph, output hashes, trusted provenance và static analysis phù hợp. Nếu vẫn thiếu, trạng thái `UNKNOWN/PARTIAL` tốt hơn một version bịa đặt.

**Thứ ba: code nằm ngoài image cần chính sách và inventory độc lập.** Init/sidecar binaries, plugins được mount hoặc tải từ mạng và CDN assets có lifecycle riêng. Pin image digest không bảo đảm pin những artifacts đó; phải dùng plugin registry/publisher trust, digest verification, deployment references, runtime telemetry và khả năng revoke/rollback.

**Kết luận:** **SBOM là bản kê có phạm vi và phương pháp tạo, không phải lời cam kết biết mọi dòng code đã và sẽ chạy.** Với phần mềm được gộp/đóng gói hoặc tải động, DevSecOps cần nối **source/build evidence → final image digest/child platform → SBOM coverage → bundled output hash → plugin provenance/digest → deployed/runtime observation → CVE/VEX policy → monitoring và incident response**. Khi nói rõ những giới hạn này và chặn đường nạp code chưa được phê duyệt, tổ chức có thể khai thác giá trị thực của SBOM mà không tạo cảm giác an toàn sai lệch trong container security.













