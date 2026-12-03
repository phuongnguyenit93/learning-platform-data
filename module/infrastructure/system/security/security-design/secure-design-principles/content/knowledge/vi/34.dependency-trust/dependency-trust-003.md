# Giảm dependency transitive

## 1. Vì sao phụ thuộc bắc cầu là một quyết định bảo mật kiến trúc?

Khi một ứng dụng cài đặt thư viện A, thư viện A có thể cần B, B lại cần C. Mặc dù nhóm phát triển chỉ khai báo A, ứng dụng hoặc quy trình build có thể tải, xử lý và đôi khi thực thi mã từ cả B và C. B và C được gọi là **dependency transitive** (phụ thuộc bắc cầu).

~~~text
Ứng dụng
   |
   +-- A: HTTP SDK                    <- direct dependency
   |    |
   |    +-- B: bộ serialize           <- transitive dependency
   |         |
   |         +-- C: thư viện parse    <- transitive nhiều tầng
   |
   +-- D: báo cáo                    <- direct dependency
        |
        +-- C: thư viện parse         <- cùng package qua đường khác
~~~

Số package trong ứng dụng có thể lớn hơn đáng kể so với số dòng khai báo trực tiếp. Mỗi phần tử của đồ thị mang theo một số giả định về độ tin cậy: ai duy trì mã nguồn, ai có quyền phát hành, artifact được lấy từ đâu, có được kiểm tra toàn vẹn hay không, được phép chạy trong môi trường nào và có thể chạm đến dữ liệu hoặc bí mật gì.

**Giảm phụ thuộc bắc cầu** là quá trình thu hẹp những package và đường tin cậy mà hệ thống thực sự cần, đồng thời kiểm soát những phụ thuộc không thể loại bỏ. Mục tiêu không phải đạt số package bằng 0; mục tiêu là giảm nguy cơ có thể xảy ra mà vẫn giữ đúng chức năng, tương thích và khả năng cập nhật an toàn.

Trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, vấn đề này kết nối trực tiếp với thiết kế an toàn:

- **Đặc quyền tối thiểu:** công cụ build, script cài đặt và thư viện runtime chỉ có quyền thực sự cần.
- **Mặc định an toàn:** gói không rõ nguồn hoặc phiên bản ngoài danh sách được duyệt không tự động được chấp nhận.
- **Phòng vệ chiều sâu:** kiểm soát từ lựa chọn thư viện, resolver, registry, build đến artifact và runtime.
- **Xử lý lỗi theo hướng bảo vệ:** khi không thể xác minh artifact, quy trình triển khai phải dừng hoặc áp dụng cơ chế đã phê duyệt; không tự bỏ qua kiểm tra.
- **Ranh giới tin cậy:** một thư viện đi qua ranh giới từ hệ sinh thái bên ngoài vào tiến trình có quyền truy cập dữ liệu của hệ thống.
- **Giảm bề mặt tấn công:** loại mã, tính năng, hook cài đặt và khả năng xử lý input không cần thiết.

### Kết quả học tập

Sau bài này, người học có thể:

1. Đọc đồ thị dependency trực tiếp và bắc cầu ở các scope build, test, runtime.
2. Phân biệt **package được tải**, **package có trong artifact**, **mã được thực thi** và **mã có thể được gọi tới**.
3. Ưu tiên giảm những nhánh có rủi ro theo chức năng, nguồn gốc, độ phơi lộ và quyền thực thi.
4. Lựa chọn biện pháp thay thế, bỏ module tùy chọn, giới hạn scope, exclusion hoặc cô lập thành phần phù hợp.
5. Quản lý lockfile, SBOM, provenance, nâng cấp và thay đổi đồ thị trong CI/CD.
6. Kiểm chứng không còn đường phụ thuộc không mong muốn mà vẫn giữ các bất biến nghiệp vụ và bảo mật.

## 2. Hiểu chính xác các loại phụ thuộc

| Loại | Ví dụ | Đặc điểm rủi ro |
| --- | --- | --- |
| Direct dependency | Ứng dụng khai báo SDK thanh toán | Nhóm ứng dụng chủ động chọn package |
| Transitive dependency | SDK thanh toán cần thư viện HTTP hoặc JSON | Có thể đổi theo lần nâng cấp SDK |
| Runtime dependency | Bộ parser được nạp khi xử lý request | Có thể xử lý input không tin cậy trong production |
| Build dependency | Plugin compiler, bundler, code generator | Có thể chạy ở CI với quyền truy cập registry, source và secrets |
| Development/test dependency | Test runner, linter, mock server | Thường không cần trong image production, nhưng vẫn có thể chạy mã khi build |
| Optional/peer dependency | Plugin không bắt buộc, package cần do bên sử dụng cung cấp | Cách cài đặt phụ thuộc package manager, nền tảng và cấu hình |
| Native/system dependency | Thư viện hệ điều hành, thư viện shared | Không nhất thiết xuất hiện trong lockfile của ngôn ngữ |
| Vendored/embedded code | Source hoặc binary được chép vào package khác | Có thể không hiện trong đồ thị package thông thường |

**Không thể kết luận production an toàn chỉ vì một dependency nằm trong devDependencies.** Trong pipeline CI, package development vẫn có thể thực thi script, đọc biến môi trường hoặc tạo đầu ra không đáng tin. Ngược lại, một package ở runtime tree có thể chưa từng chạy trong luồng đang xét, nhưng vẫn cần đánh giá rủi ro cài đặt, tải mã và khả năng được gọi trong tương lai.

### 2.1. Bốn tập khác nhau cần theo dõi

~~~text
Resolved graph       = những package mà resolver chọn theo manifest và lockfile
Downloaded graph     = những artifact thực sự đã được tải / lưu cache
Deployed artifact    = những package, file và binary có trong bản chạy
Execution/reachability = những đoạn mã có thể thực thi trong luồng cần bảo vệ
~~~

Các tập trên liên quan nhưng không đồng nhất. Một dependency có thể:

- Được khai báo nhưng chỉ phục vụ test, không nằm trong image runtime.
- Đã được build rồi loại khỏi bundle bằng tree shaking, nhưng script cài đặt của nó đã chạy ở CI.
- Nằm trong image dưới dạng package không sử dụng, làm tăng bề mặt và chi phí cập nhật.
- Không xuất hiện trong SBOM ngôn ngữ vì được vendor vào một binary hoặc image base.
- Chỉ thực thi khi bật một tính năng hiếm, khiến test thông thường không phát hiện.

Vì vậy, một chiến lược giảm rủi ro phải ghi rõ **đang làm giảm tập nào** và xác minh ở đúng giai đoạn.

## 3. Mô hình đe dọa: thư viện bên ngoài vượt ranh giới tin cậy

Dependency là mã do một nhóm bên ngoài tạo và phát hành. Một chuỗi cung ứng điển hình:

~~~text
[Người duy trì package]
           |
     Publish release
           v
[Public/private registry] -- metadata, artifact, signature/digest
           |
           | package resolver + lockfile
           v
[Developer workstation / CI builder]
           |
           | install hooks, compile, bundle, test
           v
[Artifact repository]
           |
           | image / application release
           v
[Production runtime] ---> [Network / Secrets / Database / Filesystem]
~~~

Ở mỗi cạnh của sơ đồ cần trả lời: **ai được phép xuất bản**, **artifact nào được tin**, **đã xác minh nội dung chưa**, **mã có thể được thực thi khi nào**, **quyền nào đi kèm** và **cách thu hồi một bản có vấn đề**.

### 3.1. Các cách một dependency làm tăng rủi ro

| Tình huống | Đường tác động | Cách suy xét |
| --- | --- | --- |
| Lỗ hổng parser | Input không tin cậy tới thư viện | Có thực sự sử dụng parser trên đường nhận input đó không? |
| Package bị chiếm quyền phát hành | Một bản update chứa mã độc | Artifact có được khóa phiên bản và xác minh nguồn gốc không? |
| Typosquatting/dependency confusion | Resolver kéo package khác với package dự định | Namespace, registry mapping và thứ tự nguồn đã bị khóa chưa? |
| Hook cài đặt | Script được chạy khi install/build | Builder có secrets, quyền mạng hoặc quyền ghi artifact gì? |
| Thư viện cũ không còn bảo trì | Không có bản vá hoặc fix tương thích | Có thể thay thế hay tách khỏi đường quan trọng không? |
| Nhánh optional ít dùng | Plugin kéo hàng chục package | Tính năng đó có thực sự cần và có cần cài trong mọi service? |
| Dữ liệu không phù hợp mục đích | SDK tự thu thập telemetry hoặc gửi dữ liệu | Chính sách dữ liệu và egress đã được kiểm tra chưa? |
| Giấy phép hoặc xuất xứ không rõ | Rủi ro quản trị và phân phối | Có bằng chứng đủ để chấp thuận sử dụng không? |

Đừng đánh đồng **dependency dễ bị khai thác** với **dependency được công cụ quét gắn cảnh báo**. Một CVE có thể nằm trong nhánh không được gọi đến, hoặc chỉ áp dụng cho cấu hình hiếm; ngược lại, package không có CVE đã công bố vẫn có thể phát hành mã độc hoặc thực thi script nguy hiểm.

### 3.2. Giảm số lượng và giảm quyền là hai hướng bổ sung

Giảm một package không đáng kể nhưng để lại plugin build có quyền đọc toàn bộ secret sẽ chưa chắc giảm rủi ro bằng việc hạn chế quyền plugin. Một thư viện thực thi trong tiến trình web có thể thừa hưởng quyền truy cập database của ứng dụng; khi tách thành một tiến trình quyền thấp với API tối thiểu, hậu quả nếu bị chiếm quyền có thể nhỏ hơn.

**Nguyên tắc:** trước tiên bỏ những phụ thuộc không cần thiết; với phần cần giữ lại, giảm quyền, giới hạn đường chạy, bảo vệ xuất xứ, kiểm tra cập nhật và giám sát hành vi.

## 4. Dựng đồ thị và lập bản kê từ nhiều nguồn

Không thể giảm đúng dependency bắc cầu nếu chỉ đọc manifest direct dependency. Cần kết hợp:

1. **Manifest** của dự án: phụ thuộc mà nhóm khai báo.
2. **Lockfile** hoặc dependency lock: phiên bản, integrity và quan hệ mà resolver đã chọn, theo cơ chế của package manager.
3. **Resolved graph** theo cấu hình cụ thể: compile, runtime, test, platform và biến thể.
4. **Artifact thực tế:** container image, ứng dụng đóng gói, binary và thư viện hệ điều hành.
5. **SBOM** (Software Bill of Materials): danh sách thành phần cùng quan hệ và phiên bản, sinh từ bản build/artifact phù hợp.
6. **Evidence**: báo cáo sử dụng mã, tìm đường gọi, dữ liệu telemetry và phân tích reachability có giới hạn.

Đặc biệt, **SBOM là bản kê, không tự chứng minh an toàn hoặc provenance**. Nó có thể thiếu dependency bị nhúng, phiên bản runtime được tải động hoặc thành phần hệ điều hành nếu công cụ/quy trình tạo SBOM không bao phủ chúng.

### 4.1. Ví dụ với npm

Giả sử một ứng dụng Node.js có file package-lock.json đã được tạo và commit:

~~~bash
# Đồ thị dependency trong môi trường hiện tại
npm ls --all

# Giải thích vì sao một package được kéo vào
npm explain yaml

# Cài lại chính xác dependency theo lockfile đã commit
npm ci

# Kiểm tra dependency có advisory trong phạm vi đã chọn
npm audit

# Cài runtime dependencies cho một stage production
npm ci --omit=dev
~~~

**Lưu ý:** đây là lệnh minh họa; cú pháp và hành vi chi tiết phụ thuộc phiên bản npm. **npm ci** xác nhận manifest và lockfile tương thích và cài theo lockfile; nó không bảo đảm package không có mã độc. **npm audit** chỉ cho biết các advisory mà nguồn quét nhận diện, không chứng minh sạch mọi rủi ro. **--omit=dev** giúp không cài dependency ở nhóm dev vào môi trường mục tiêu; nó không xóa tác động của các package đã chạy trong bước build riêng.

Không dựa duy nhất vào cây ở máy cá nhân. Nếu CI dùng OS, CPU architecture, package manager version hoặc flag khác, đồ thị cài đặt có thể khác.

### 4.2. Ví dụ với Gradle

Một dự án Gradle dùng JVM có thể xem dependency theo cấu hình:

~~~bash
./gradlew dependencies --configuration runtimeClasspath

# Tìm đường đưa một module vào runtime classpath
./gradlew dependencyInsight \
  --dependency org.example:legacy-parser \
  --configuration runtimeClasspath
~~~

Đây là ví dụ về workflow, không có nghĩa mọi project đều dùng cùng cấu hình hoặc tên module. Với Gradle Kotlin/Android, Java test fixtures hoặc project nhiều module, cần khảo sát các configuration liên quan riêng. Một module chỉ nằm trên testRuntimeClasspath cũng phải được đánh giá trong môi trường chạy test, nhưng không nên tính nó như thư viện runtime production nếu artifact cuối không mang theo.

### 4.3. Phải giữ đường phụ thuộc, không chỉ đếm package

Với đồ thị ở đầu bài, nếu gỡ A thì C **vẫn có thể còn** do D. Một thao tác exclusion ở một nhánh cũng không đảm bảo package bị loại hoàn toàn, vì resolver có thể chọn lại qua đường khác.

~~~text
Trước: App -> A -> B -> C
             \ 
              -> D -> C

Sau bỏ nhánh A:
       App -> D -> C    (C vẫn tồn tại)
~~~

Kết quả phải được kiểm tra bằng **đồ thị sau thay đổi** và, nếu mục tiêu là giảm artifact production, bằng danh sách thành phần của chính artifact sau build.

## 5. Ưu tiên những nhánh có rủi ro thực tế

Không nên chỉ tối ưu chỉ số “số package ít nhất”. Hãy phân loại theo mục đích và khả năng tạo tác động:

| Câu hỏi | Dấu hiệu ưu tiên cao |
| --- | --- |
| Package nằm ở đâu? | Có trong production runtime hoặc chạy ở CI với quyền cao |
| Có thực thi không? | Có đường gọi xử lý dữ liệu không tin cậy hoặc có install hook |
| Có thể ảnh hưởng gì? | Đọc secrets, mạng, filesystem, quyền tenant, thông tin nhạy cảm |
| Nguồn gốc có kiểm soát không? | Xuất bản từ registry/maintainer ít kiểm soát, artifact khó xác minh |
| Có được duy trì không? | Lâu không cập nhật, không có bản vá hợp lệ, upstream ngừng hỗ trợ |
| Sửa có khó không? | Không có owner, nhiều đường kéo vào, thay đổi gây breaking API |
| Có thay thế ít rủi ro hơn không? | Nhu cầu rất hẹp nhưng kéo một SDK/plugin lớn |
| Phạm vi sản phẩm? | Nhiều service cùng dùng, image phân phối rộng, dùng qua trust boundary |

Có thể dùng mô hình phân loại **Cao / Trung bình / Thấp** theo **mức phơi lộ, tác động và tính khả thi của khai thác**; cần ghi rõ bằng chứng, giả định và người chịu trách nhiệm. Đừng tự tạo một con số chính xác giả chỉ bằng việc cộng số dependencies.

### 5.1. Ví dụ so sánh hai nhánh

**Nhánh A:** package nhỏ dùng để format CLI trong bước test, được khóa phiên bản và build trong môi trường không có secrets. **Nhánh B:** SDK hỗ trợ nhiều provider, cài script native, có quyền mạng khi build và phụ thuộc một XML parser xử lý dữ liệu upload của người dùng trong production.

Nhánh B đáng ưu tiên đánh giá hơn, ngay cả nếu số lượng package ít hơn nhánh A. Có thể tìm cách chỉ dùng một provider, bỏ plugin XML không cần hoặc cô lập parser khỏi tiến trình có quyền truy cập database.

### 5.2. Không đơn giản hóa “reachability” thành bằng chứng an toàn

Reachability analysis giúp xác định một hàm hoặc API nguy hiểm có thể được gọi từ ứng dụng, nhưng có giới hạn:

- Reflection, dynamic import và native code có thể không được phân tích đầy đủ.
- Mã độc trong install script chạy **trước runtime**; không cần đường gọi từ ứng dụng.
- Lỗ hổng ở package manager, compiler hoặc bundler có thể tác động trong build.
- Một nhánh ít dùng hôm nay có thể được kích hoạt bởi cấu hình trong tương lai.
- Một thư viện bị xâm nhập có thể chạy logic khởi tạo ngoài các hàm ứng dụng chủ động gọi.

Dùng reachability để **ưu tiên**, không dùng nó làm lý do duy nhất để bỏ kiểm tra nguồn hoặc nâng cấp dependency.

## 6. Cách giảm dependency transitive từ kiến trúc

Thứ tự ưu tiên thực tế là **bỏ nhu cầu thừa → thu hẹp interface → thay direct dependency quá rộng → giới hạn phạm vi cài đặt → loại nhánh bắc cầu có kiểm chứng → cô lập phần còn cần**.

### 6.1. Loại chức năng và dependency trực tiếp không cần thiết

Một direct dependency là đầu mối của cả cây:

- Thử xóa package dùng cho tính năng đã bị bỏ nhưng vẫn còn trong manifest.
- Chuyển công cụ chỉ chạy test sang dependency dành cho test/build phù hợp.
- Thay một utility dùng một phép tính đơn giản bằng tính năng có sẵn của ngôn ngữ, **nếu** hành vi và bảo mật dễ kiểm chứng hơn.
- Tránh viết lại các thành phần bảo mật phức tạp như mật mã, xử lý chứng chỉ, xác thực token chỉ để giảm số package; code tự viết có thể nguy hiểm hơn thư viện được duy trì tốt.

Ví dụ: nếu chỉ cần HTTP GET cơ bản và môi trường runtime đã hỗ trợ một HTTP client đáng tin, có thể cân nhắc bỏ SDK đa năng kéo theo hàng loạt module tùy chọn. Nhưng phải kiểm thử timeout, retry, TLS, proxy, chuẩn hóa URL, redirect và chống SSRF trước khi thay.

### 6.2. Chọn package theo chức năng hẹp

Một “all-in-one SDK” tích hợp nhiều cloud provider, chuyển đổi file, telemetry và plugins có thể kéo nhiều parser/phần phụ. Có thể:

1. Chọn module con chính thức chỉ cho provider đang dùng.
2. Dùng client API có interface hẹp.
3. Đặt adapter riêng để ứng dụng không phụ thuộc sâu vào kiểu dữ liệu của SDK.
4. Giữ phạm vi chức năng rõ ràng, ngăn module mới tự động được bật bởi update.

Ví dụ về ranh giới phụ thuộc ở cấp module:

~~~text
Business logic ---> interface StoragePort
                            |
                     StorageAdapter
                            |
                    Provider-specific SDK
~~~

Khi thay provider hoặc giảm SDK, chỉ adapter cần đổi. **Interface hẹp** cũng tạo cơ hội giới hạn quyền của SDK; nếu adapter chỉ cần ghi một bucket, không cấp quyền quản trị toàn tài khoản cloud.

### 6.3. Chỉ phân phối thành phần cần chạy

Tách môi trường build khỏi môi trường runtime bằng multi-stage build hoặc quy trình đóng gói tương đương. Không sao chép nguyên toàn bộ thư mục build, cache, toolchain và test fixtures vào image runtime.

Ví dụ ý tưởng cho dịch vụ Node.js:

~~~dockerfile
# Ví dụ minh họa; bản triển khai thật phải pin base image theo digest.
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY --from=build /app/dist ./dist
USER node
CMD ["node", "dist/server.js"]
~~~

**Điều kiện áp dụng:** cấu trúc dist, native modules, postinstall scripts, quyền file, image base và các dependency cần lúc runtime phải được kiểm tra theo ứng dụng thật. Ví dụ trên chỉ minh họa việc tách bước build và cài nhóm runtime; **không đảm bảo** image tối thiểu, reproducible hay bảo mật chỉ vì dùng multi-stage.

Ngay cả khi devDependencies không có trong production image, chúng vẫn được thực thi ở CI. Vì vậy phải đánh giá và giới hạn quyền CI, đặc biệt secrets và network egress.

### 6.4. Exclusion: chỉ bỏ nhánh đã chứng minh không cần

Trong Gradle Kotlin DSL, có thể khai báo loại một module bắc cầu khỏi một dependency:

~~~kotlin
dependencies {
    implementation("org.example:reporting-client:2.4.0") {
        exclude(group = "org.example", module = "unused-xml-plugin")
    }
}
~~~

**Đây là ví dụ tên giả định.** Exclusion có thể làm ứng dụng lỗi runtime nếu package thực sự được dùng. Cần chạy integration tests, kiểm tra các đường phụ thuộc khác, và kiểm tra lại runtimeClasspath cùng artifact cuối. Exclusion ở một cạnh không bảo đảm module bị loại khỏi tất cả đường đi.

Với npm, một cơ chế như **overrides** có thể ép chọn phiên bản bắc cầu để vá lỗi hoặc đồng nhất đồ thị. **Override không đồng nghĩa xóa dependency**; thay version cần kiểm tra semver/API, test và khả năng upstream hỗ trợ. Nếu cần loại tận gốc một nhánh, có thể phải đổi package cha, thay SDK hoặc đưa thay đổi tới upstream.

### 6.5. Cô lập thư viện cần dùng nhưng rủi ro cao

Nếu phải xử lý file do người dùng tải lên bằng parser phức tạp:

~~~text
Upload API
    |
    | chỉ bytes và metadata đã giới hạn
    v
Parser worker (ít quyền, giới hạn CPU/RAM, không có DB credential)
    |
    | kết quả đã kiểm tra schema
    v
Domain service (quyền nghiệp vụ riêng)
~~~

Cách này không giảm số package của toàn hệ thống, nhưng **giảm blast radius** của một dependency nếu bị khai thác. Cần xác định giới hạn input, tài nguyên, timeout, filesystem, network egress và xác thực đường giữa worker với domain service.

Không thể coi “chạy trong container” là cách ly tuyệt đối. Cấu hình quyền tiến trình, sandbox, kernel và cơ chế gọi hệ thống mới quyết định mức cách ly có hiệu lực.

## 7. Khóa phiên bản và kiểm soát thay đổi đồ thị

Giảm dependency một lần không đủ nếu lần cập nhật kế tiếp âm thầm kéo thêm 30 package. Cần coi đồ thị là một **đối tượng được quản trị**, không chỉ là kết quả tạm thời của lệnh cài đặt.

### 7.1. Lockfile và khả năng tái tạo

Lockfile giúp cố định những phiên bản và mối quan hệ mà resolver đã chọn trong phạm vi package manager hỗ trợ. Với một bản phát hành:

- Commit manifest và lockfile phù hợp.
- Dùng chế độ cài đặt không tự thay đổi lockfile trong CI.
- Cố định phiên bản package manager/toolchain và nền tảng build khi cần tái lập kết quả.
- Kiểm tra integrity hoặc checksum và các nguồn tải của artifact, theo cơ chế hệ sinh thái.
- Kiểm tra các gói được kéo từ private registry đúng namespace và mapping đã quy định.
- Xây dựng và lưu bằng chứng về resolved graph, SBOM và digest của artifact thực tế.

**Khóa phiên bản không có nghĩa bất động mãi mãi.** Nếu một release đã được khóa nhưng mang lỗ hổng, cần cập nhật theo quy trình. Tính tái lập giúp biết chính xác thành phần nào đang chạy và kiểm chứng bản sửa, không thể thay thế công việc bảo trì.

Một phạm vi version quá rộng như “lấy bản mới nhất tương thích” có thể làm đồ thị thay đổi ngoài ý muốn ở nơi không có lockfile. Ngược lại, khóa mọi dependency mà không có lịch cập nhật sẽ kéo dài thời gian tồn tại của mã có lỗ hổng. Phải kết hợp **pin/lock + kiểm soát diff + cập nhật định kỳ**.

### 7.2. Kiểm tra diff của dependency graph

Một dependency update cần trả lời:

| Câu hỏi | Bằng chứng |
| --- | --- |
| Gói direct nào đổi? | Manifest diff |
| Gói bắc cầu nào thêm, xóa hoặc đổi phiên bản? | Resolved graph diff và lockfile diff |
| Có package mới từ registry/namespace khác? | Registry metadata và danh sách nguồn được duyệt |
| Package mới có install script hoặc native code? | Manifest/package analysis ở đúng phiên bản |
| Có thay đổi license, người phát hành, trạng thái bảo trì? | Metadata và đánh giá quản trị |
| Số thành phần trong artifact runtime thay đổi thế nào? | SBOM của artifact trước/sau |
| Đã kiểm tra chức năng và an toàn chưa? | Test, scan, mô hình đe dọa nếu cần |

Một pull request chỉ đổi một dòng direct dependency nhưng kéo thêm một chuỗi SDK mới vẫn là **thay đổi kiến trúc** nếu chuỗi đó thực thi trong production, dùng quyền mạnh hoặc mở đường dữ liệu ra ngoài.

### 7.3. Policy kiểm soát dependency trong CI

Một chính sách phù hợp có thể gồm:

1. Dependency mới phải có mục đích và owner.
2. Package thuộc nhóm rủi ro cao phải có phê duyệt an ninh.
3. Thay đổi runtime graph so với baseline phải được báo cáo rõ.
4. Tải package từ registry ngoài danh sách hoặc thiếu bằng chứng toàn vẹn phải bị chặn theo chính sách.
5. Lỗ hổng đã xác minh và có khả năng tác động tới sản phẩm phải được xử lý theo SLA đã định.
6. Ngoại lệ phải có phạm vi, lý do, bằng chứng bù trừ, owner và hạn xem xét lại.
7. Bản phát hành phải liên kết được với dependency graph và SBOM đã dùng khi build.

Ví dụ một báo cáo diff ngắn, tên gói đều giả định:

~~~text
Dependency change proposal #219
Direct: reporting-client 2.3.0 -> 2.4.0
Added transitive:
  - document-renderer 4.2.1 (runtime)
  - native-image-helper 1.1.0 (install hook)
Removed transitive:
  - legacy-template-engine 0.9.4
Runtime package count: 47 -> 48
Risk review: REQUIRED (new native install hook)
Owner: reporting-platform
Decision: BLOCK until build permissions and package provenance reviewed
~~~

Đây là dữ liệu minh họa, không mô tả một lần phát hành thực tế. Giá trị của diff không nằm ở thay đổi **47 → 48** mà ở việc nhận ra một script native mới sẽ chạy tại ranh giới build.

## 8. Bảo vệ quá trình resolve, build và phát hành

Một dependency có thể gây hậu quả **trước khi ứng dụng khởi chạy**. Vì vậy, giảm cây dependency phải đi cùng kiểm soát môi trường build.

### 8.1. Resolver và nguồn package

Các biện pháp quan trọng:

- Dùng namespace và registry mapping rõ ràng cho package nội bộ; tránh để resolver ưu tiên nhầm package công khai cùng tên.
- Kiểm soát nguồn package được phép, certificate/trust store và danh tính publish theo hệ sinh thái.
- Kiểm tra checksum/integrity của artifact; khi có chứng thực ký, kiểm tra trên đúng gói đã phát hành.
- Tránh lấy package từ URL hoặc nhánh Git thay đổi được mà không gắn commit/digest bất biến và đánh giá nguồn.
- Cân nhắc registry proxy/cache do tổ chức quản lý khi cần quản trị nguồn và khả năng truy vết.
- Theo dõi gói bị xóa khỏi registry, bị thay quyền sở hữu hoặc phát hành bản không còn phù hợp chính sách.

Đường đi **registry → builder** là trust boundary rõ ràng: dữ liệu từ bên ngoài có thể trở thành mã chạy với quyền của công cụ build. Chỉ dùng HTTPS không bảo đảm nội dung và người phát hành luôn đáng tin.

### 8.2. Giới hạn quyền của công cụ build

Một script install độc hại có thể thử đọc khóa, token, mã nguồn hoặc truy cập mạng. Các biện pháp phòng vệ chiều sâu:

1. Chạy build trong môi trường ngắn hạn, tách biệt, không dùng máy có session cá nhân.
2. Không đưa production secrets vào bước cài dependency và chạy test không cần chúng.
3. Hạn chế quyền ghi của job, quyền publish artifact và network egress.
4. Quản lý install scripts theo chính sách; tắt script khi quy trình phù hợp, và kiểm thử các package thật sự cần bước build native.
5. Kiểm tra đầu ra, provenance và việc gắn artifact digest trước khi đưa sang môi trường triển khai.
6. Giữ bản ghi package manager version, registry, lockfile, nền tảng và danh tính job.

**Không nên áp dụng vô điều kiện cờ tắt tất cả install scripts**: một số dependency hợp lệ cần biên dịch hoặc chuẩn bị binary. Quy trình đúng là biết script nào được chạy, vì sao, và cấp đúng quyền cho nó; nếu tắt script, phải xác nhận chức năng sau build.

### 8.3. Dependency của image và hệ điều hành

Giảm dependency npm hoặc Gradle nhưng dùng image base chứa nhiều gói hệ thống không cần thiết có thể vẫn làm rộng bề mặt. Với artifact cuối:

- Chọn image base và hệ điều hành phù hợp nhu cầu runtime.
- Loại package quản trị hoặc debug không cần khi chạy production.
- Cố định tham chiếu image theo digest trong quy trình cần tái lập.
- Áp dụng cập nhật bản vá bảo mật cho cả image base và thư viện hệ thống.
- Chạy tiến trình dưới quyền thấp và cấu hình filesystem/network phù hợp.
- Sinh hoặc kiểm tra SBOM bao gồm tầng hệ điều hành, runtime và package ngôn ngữ.

Chuyển sang image “siêu nhỏ” không tự động an toàn hơn nếu làm mất khả năng vá, quan sát hoặc kiểm chứng; cần thử khả năng vận hành và quy trình cập nhật thực tế.

## 9. Kiểm chứng việc giảm dependency đã đạt mục tiêu

Một thay đổi “xóa dependency” chỉ hoàn tất khi chứng minh:

1. Thành phần dự định loại bỏ **không còn đường vào** resolved graph ở các scope liên quan.
2. Artifact runtime đã build **không còn chứa** thành phần đó nếu đây là mục tiêu.
3. Tính năng cần giữ chạy đúng, kể cả đường lỗi, tải lớn và cấu hình ít dùng.
4. Không có dữ liệu hoặc quyền mới bị mở rộng do phương án thay thế.
5. Build có thể tái tạo, các thành phần giữ lại được định danh và cập nhật được.

### 9.1. Chuỗi kiểm tra trước và sau

~~~text
Baseline:
  Manifest + lockfile + resolved graph + artifact SBOM
                    |
                    v
Identify target path(s) and owner
                    |
                    v
Remove / replace / exclude / isolate
                    |
                    v
Update lockfile through approved resolver
                    |
                    v
Build + tests + security checks
                    |
                    v
Compare final graph and deployed artifact
                    |
                    v
Review behavior, record decision and release
~~~

Chạy **lại toàn bộ bước kiểm tra liên quan sau khi thay đổi lockfile**. Không lấy kết quả quét trước khi xóa làm bằng chứng cho artifact sau khi xóa.

### 9.2. Ma trận kiểm thử thực tế

| Kiểm thử | Mục đích | Điều kiện đạt |
| --- | --- | --- |
| Resolved graph theo môi trường | Không còn đường kéo nhánh mục tiêu | Mọi đường tới module đã xác định đều được loại bỏ hoặc chấp thuận |
| Build sạch từ lockfile | Phát hiện phụ thuộc môi trường cũ | Cài và build được mà không dùng thư mục/cached module tự phát |
| Unit + integration | Phát hiện chức năng bị cắt theo | Các chức năng còn dùng hoạt động đúng |
| Test cấu hình ít dùng | Tìm plugin được nạp động | Không lỗi class/module missing khi kích hoạt đường hợp lệ |
| Security regression | Giữ phân quyền, validation và kiểm tra đầu vào | Không xuất hiện allow trái phép, parser bypass, SSRF hoặc rò rỉ mới |
| Runtime SBOM | Kiểm chứng bản phân phối | Component inventory phản ánh package thực tế được đưa vào |
| Install/build sandbox | Kiểm tra tác dụng phụ của package | Không có truy cập secrets hoặc egress ngoài chính sách |
| Container/startup/health | Xác minh chạy production | Khởi động, readiness, graceful shutdown và observability đạt yêu cầu |
| Performance/compatibility | Kiểm tra trade-off | Latency, memory, API contract nằm trong ngưỡng được duyệt |

**“Không thấy trong npm ls” chưa đủ** nếu package đã được vendor vào source, bundle thành binary hoặc tồn tại ở tầng image base. **“Không thấy trong SBOM” cũng chưa đủ** nếu công cụ quét không phân tích được loại artifact tương ứng.

### 9.3. Kiểm tra dependency trùng phiên bản

Một cây có thể kéo nhiều phiên bản cùng thư viện:

~~~text
App
  |-- SDK-A --> lib-json 1.x
  |-- SDK-B --> lib-json 2.x
  +-- Tool-C -> lib-json 1.x
~~~

Trùng phiên bản có thể làm tăng kích thước, tải bảo trì và khó vá, nhưng **ép đồng bộ về một phiên bản** có thể phá tương thích ABI/API hoặc làm thay đổi ngữ nghĩa. Nên:

- Xem đường phụ thuộc và phạm vi version mà package cha hỗ trợ.
- Ưu tiên nâng package cha để chúng dùng một nhánh còn được hỗ trợ.
- Chỉ áp override/constraint khi đã kiểm thử chức năng và tích hợp.
- Không xóa hoặc ép một library chỉ vì “trùng tên”; có thể có lý do classloader hoặc vùng cách ly khác nhau.

## 10. Case study: SDK báo cáo kéo thêm parser không cần thiết

### 10.1. Bối cảnh

Một dịch vụ **invoice-api** chỉ xuất báo cáo CSV nhưng dùng SDK tổng hợp hỗ trợ cả PDF, XLSX và XML. Trong dependency graph, SDK kéo các thành phần:

~~~text
invoice-api
   |
   +-- all-format-export-sdk 4.0
       |
       +-- csv-writer 2.0
       +-- pdf-renderer 3.1
       |    +-- image-decoder 1.7
       +-- spreadsheet-engine 5.0
       +-- xml-parser 0.8
            +-- native-helper 1.2
~~~

Các package, phiên bản và số liệu trong case study đều **giả định**, chỉ để thực hành ra quyết định kiến trúc.

Yêu cầu nghiệp vụ: tạo CSV của những hóa đơn thuộc tenant đang đăng nhập, không xuất PDF, XLSX hoặc XML. Dịch vụ có thể đọc dữ liệu nhạy cảm của khách hàng; công cụ build có quyền tải package từ registry.

### 10.2. Xác định điều gì phải được giữ

| Thành phần | Chức năng thực tế | Hành động đề xuất |
| --- | --- | --- |
| csv-writer | Sinh CSV, được ứng dụng sử dụng | Giữ hoặc dùng bộ xuất CSV nhỏ hơn, đủ tin cậy |
| pdf-renderer | Không có endpoint gọi PDF | Tìm cách bỏ nhánh nếu không có plugin ẩn cần dùng |
| image-decoder | Chỉ phục vụ PDF | Bỏ gián tiếp cùng PDF renderer |
| spreadsheet-engine | Tính năng chưa triển khai | Bỏ nếu xác nhận không có consumer |
| xml-parser | Không xử lý XML theo contract hiện tại | Kiểm tra đường gọi động rồi bỏ |
| native-helper | Chỉ đi cùng nhánh XML | Kiểm tra install hook và loại đường kéo vào |

**Không gỡ ngẫu nhiên từ lá lên gốc.** Nếu SDK tổng hợp buộc tải mọi plugin, phương án phù hợp có thể là thay SDK bằng csv-writer và một adapter nhỏ. Cũng có thể upstream cung cấp phiên bản “CSV-only”; cần xem cách tổ chức package thực tế.

### 10.3. Kế hoạch thay đổi

1. **Baseline:** ghi graph, lockfile, runtime SBOM, source của module, endpoint thực tế và rủi ro của install hooks.
2. **Kiểm tra contract:** hiện chỉ có chức năng xuất CSV; rà soát đường gọi ở code, job định kỳ và feature flag.
3. **Đưa vào adapter:** một interface ExportCsv nhận dữ liệu đã được giới hạn theo tenant, tạo stream CSV.
4. **Thay SDK:** dùng thư viện CSV chuyên biệt hoặc module con chính thức, không tái triển khai parser bảo mật phức tạp.
5. **Xóa đường cũ:** cập nhật manifest và lockfile, kiểm tra cả runtime và build graph.
6. **Bảo vệ dữ liệu:** test CSV escaping để giảm nguy cơ công thức được thực thi khi mở bằng phần mềm bảng tính; kiểm tra encoding, memory limits và xuất theo tenant.
7. **Đo tương thích:** kiểm tra tiêu đề cột, dấu phân cách, ký tự đặc biệt, stream lớn và API response.
8. **So artifact:** sinh SBOM sau build; xác nhận các nhánh PDF/XLSX/XML không còn trong runtime artifact nếu đây là mục tiêu.
9. **Rollout:** triển khai có điều kiện dừng, theo dõi tỷ lệ lỗi, latency và bất biến phân quyền.

### 10.4. Một lỗi dễ bỏ sót

Thay SDK bằng một CSV writer thuần có thể giảm dependency nhưng lại làm sai **CSV formula injection** nếu giá trị đầu ra do người dùng kiểm soát và được mở trong phần mềm bảng tính. Đây là ví dụ cho thấy **giảm số package không được đánh đổi bảo mật của chức năng**.

Một test cần đưa các chuỗi bắt đầu bằng ký tự có thể được phần mềm bảng tính diễn giải là công thức, theo các quy tắc của định dạng và môi trường tiêu thụ thực tế. Hệ thống phải thiết kế cách xử lý tương ứng, thay vì chỉ chứng minh cây package ít hơn.

### 10.5. Kết quả đo minh họa

Giả sử sau thay đổi:

| Chỉ số | Trước | Sau | Ý nghĩa |
| --- | ---: | ---: | --- |
| Runtime packages trong phạm vi service | 48 | 19 | Giảm thành phần phân phối |
| Nhánh có install hook native | 1 | 0 | Giảm một đường thực thi trong build |
| Parser không liên quan CSV | 3 | 0 | Bỏ các đường xử lý input không cần |
| CSV functional tests | 18/18 | 18/18 | Không thấy hồi quy trong bộ test này |
| Tenant isolation tests | 12/12 | 12/12 | Bất biến phân tách tenant vẫn đạt trong test |

Các số liệu này **không chứng minh tuyệt đối hệ thống an toàn hơn**: phải xem quyền build, provenance của thư viện mới, dữ liệu runtime, độ bao phủ test và khả năng cập nhật. Nhưng chúng tạo bằng chứng rõ ràng cho thay đổi đã thực hiện.

## 11. Anti-pattern và cách sửa

| Cách làm sai | Vì sao rủi ro | Cách cải thiện |
| --- | --- | --- |
| Xóa trực tiếp thư mục trong node_modules | Lần install tiếp theo tạo lại, dễ phá runtime | Sửa manifest/lockfile và loại đường phụ thuộc từ gốc |
| Chỉ chạy một lệnh scan trên manifest | Không thấy đầy đủ đồ thị hoặc artifact | Kiểm tra resolved graph, runtime SBOM và build provenance |
| Cài cả toolchain vào image runtime | Tăng thành phần và khả năng thực thi thừa | Tách build và runtime, xác minh artifact cuối |
| Exclude transitive module chỉ vì có CVE | Package cha có thể cần module đó | Chứng minh module không được dùng, test hoặc nâng upstream |
| Bỏ trực tiếp một library mã hóa để tự viết | Có thể tạo lỗi mật mã nghiêm trọng hơn | Chọn thư viện được bảo trì, thu hẹp interface và quyền |
| Chỉ đếm package mà bỏ qua install hooks | Mã độc có thể chạy ở CI | Quản lý script và giới hạn quyền builder |
| Tin rằng khóa version là đủ an toàn | Package được khóa vẫn có thể bị lỗi hoặc độc hại | Kiểm tra nguồn, cập nhật và theo dõi advisory |
| Dùng override mà không test | Có thể phá API/ABI hoặc thay đổi hành vi | Xác minh tương thích và rollback |
| Xem image nhỏ nhất là mục tiêu tuyệt đối | Có thể ảnh hưởng khả năng vá và vận hành | Đo đúng rủi ro, test observability và update path |
| Tắt toàn bộ kiểm tra vì scanner báo nhiễu | Mất khả năng phát hiện rủi ro mới | Triage có ngữ cảnh, ngoại lệ có hạn và chủ sở hữu |
| Một SDK dùng chung được cài ở mọi service | Lan truyền bề mặt tấn công không cần thiết | Tách SDK theo khả năng và ranh giới dịch vụ |
| Gỡ module chỉ khỏi runtime nhưng quên build | Nguy cơ ở CI vẫn tồn tại | Xem toàn chuỗi từ resolver đến artifact |

### 11.1. Không nhầm SBOM, SCA và kiểm thử runtime

**SBOM** cung cấp bản kê thành phần. **SCA** (Software Composition Analysis) giúp liên hệ các thành phần với advisory, license hoặc chính sách. **Kiểm thử chức năng/bảo mật** kiểm chứng hành vi trong những tình huống được thử. Các biện pháp bổ sung cho nhau; không biện pháp đơn lẻ nào bảo đảm mọi lỗ hổng đã bị loại bỏ.

Khi scanner cảnh báo một package bắc cầu, xử lý theo thứ tự:

1. Xác định package và phiên bản **thực** trong artifact hoặc scope bị ảnh hưởng.
2. Xác định advisory có áp dụng cho phiên bản và tính năng được dùng không.
3. Tìm tất cả đường kéo package đó vào.
4. Đánh giá khả năng phơi lộ, điều kiện khai thác và phạm vi quyền.
5. Chọn phương án: cập nhật package cha, thay dependency, loại nhánh, cô lập hoặc bù trừ có thời hạn.
6. Xây dựng lại, kiểm tra artifact sau sửa và ghi quyết định.

Nếu một lỗ hổng có khả năng khai thác cao đang ảnh hưởng production, cần ưu tiên chặn tác động theo quy trình ứng cứu, song song với phương án giảm cây dependency lâu dài.

## 12. Xây dựng chỉ số theo dõi bề mặt phụ thuộc

Các chỉ số hữu ích không chỉ gồm số lượng package:

- **Direct/transitive count theo scope:** bao nhiêu package production runtime, build/test và image base.
- **New dependencies per release:** những package mới được thêm vào và tỷ lệ có owner/mục đích rõ ràng.
- **Transitive depth và fan-out:** những nhánh sâu hoặc package cha kéo nhiều thành phần cần được chú ý.
- **Duplicate versions:** số thư viện có nhiều phiên bản và nguyên nhân tương thích.
- **Known vulnerable components:** số phần tử có advisory áp dụng theo severity và mức phơi lộ, thời gian đến khi xử lý.
- **Unknown/unverified origin:** package thiếu nguồn phát hành hoặc thông tin toàn vẹn cần thiết.
- **Install hooks / native packages:** số thành phần có khả năng thực thi trong build cần kiểm soát quyền.
- **Unused branch removal:** số nhánh đã loại mà có bằng chứng không còn trong artifact.
- **SBOM coverage:** phần trăm artifact và môi trường có bản kê phù hợp, cập nhật được.
- **Exception age:** thời gian tồn tại các ngoại lệ của chính sách dependency.

Không tối ưu một con số bằng cách **giấu dependency** trong binary hoặc vendor source mà không ghi vào inventory. Việc đó có thể làm dashboard “sạch” hơn nhưng làm giảm khả năng vá, tìm kiếm ảnh hưởng và điều tra nguồn gốc.

### 12.1. Tránh mục tiêu tỷ lệ cắt giảm tùy ý

Giả sử giảm từ 100 package xuống 70 nhưng:

- thay một thư viện được bảo trì tốt bằng đoạn tự viết chưa kiểm thử;
- giữ nguyên package có lỗ hổng xử lý input không tin cậy;
- mất khả năng cập nhật package cha;
- tăng quyền runtime hoặc build.

Thay đổi đó chưa chắc là cải thiện bảo mật. Một báo cáo tốt phải mô tả **đường rủi ro nào được đóng**, **đường nào còn tồn tại**, **trade-off nghiệp vụ**, và **bằng chứng kiểm chứng**.

## 13. Quy trình áp dụng trong architecture review

Khi thiết kế service hoặc bổ sung một thư viện, yêu cầu người đề xuất điền một decision record ngắn:

| Mục | Nội dung cần ghi |
| --- | --- |
| Business capability | Tính năng cụ thể cần package |
| Direct dependency và version | Tên, nguồn, phiên bản, phạm vi build/runtime |
| Transitive graph | Số lượng, các nhánh nổi bật, đường kéo gói rủi ro |
| Alternative | Standard library, module con, dịch vụ riêng hoặc thư viện khác |
| Trust boundary | Registry, builder, runtime, dữ liệu và quyền có thể chạm đến |
| Data/security effect | Loại input, tài sản bảo vệ, quyền mạng và dữ liệu nhạy cảm |
| Maintenance/provenance | Người duy trì, nguồn artifact, cách xác minh và cập nhật |
| Verification | Test, SBOM, graph diff, scan và tiêu chí rollout |
| Owner/review date | Người chịu trách nhiệm và thời điểm xem xét lại |

Ví dụ quyết định ngắn:

> **Quyết định:** bỏ SDK xuất nhiều định dạng trong invoice-api, chỉ dùng API xuất CSV được kiểm thử. **Lý do:** hiện không có luồng PDF/XLSX/XML; các nhánh này thêm parser và install hook không cần. **Bằng chứng cần có:** graph diff, runtime SBOM, integration tests CSV, bảo vệ tenant và giới hạn dữ liệu xuất. **Rollback:** chuyển về bản release trước chỉ nếu bản đó vẫn đáp ứng yêu cầu an toàn; nếu có lỗ hổng đã biết, giữ chặn truy cập và sửa tiến tới.

### 13.1. Checklist trước khi triển khai

- [ ] Đã định nghĩa chức năng mà direct dependency phải cung cấp.
- [ ] Đã phân biệt runtime, build, test, optional và thành phần OS/native.
- [ ] Đã tạo baseline graph và SBOM của artifact trước thay đổi.
- [ ] Đã tìm các đường kéo vào mọi package mục tiêu.
- [ ] Đã cân nhắc bỏ nhu cầu, dùng standard library, module con hoặc adapter hẹp.
- [ ] Không loại bỏ thành phần bảo mật quan trọng chỉ để giảm số package.
- [ ] Nếu dùng exclusion/override, đã chứng minh tương thích và kiểm thử đường ít dùng.
- [ ] Lockfile, nguồn tải, integrity và quyền builder được quản lý theo chính sách.
- [ ] Đã kiểm tra install hooks, quyền mạng và secrets trong CI.
- [ ] Đã kiểm chứng đồ thị mới và thành phần của artifact production.
- [ ] Đã chạy unit/integration/security regression, kiểm tra lỗi và hiệu năng phù hợp.
- [ ] Đã ghi các rủi ro còn lại, owner, cách cập nhật và kế hoạch rollback.
- [ ] Có cơ chế phát hiện dependency mới không được phê duyệt ở các release sau.

## 14. Bài tập thực hành

### Bài tập A — Truy nguyên dependency bắc cầu

Cho đồ thị giả định:

~~~text
Application
  |-- auth-sdk -> crypto-helper -> legacy-xml-parser
  |-- report-sdk -> pdf-renderer -> legacy-xml-parser
  |-- analytics-client -> http-client
  +-- test-runner -> mock-server -> legacy-xml-parser
~~~

Giả định application production chỉ tạo báo cáo CSV và không xử lý XML; package legacy-xml-parser có advisory liên quan đến một chế độ parsing cụ thể.

Hãy trả lời:

1. Có bao nhiêu đường từ Application tới legacy-xml-parser?
2. Nếu bỏ report-sdk, parser có biến mất khỏi runtime hay khỏi toàn bộ build graph không?
3. Điều gì cần kiểm tra trước khi bỏ hoặc thay auth-sdk?
4. Vì sao test-runner vẫn cần được đánh giá trong CI dù không xuất hiện ở runtime?
5. Hãy đề xuất thứ tự thay đổi và cách chứng minh parser không còn tồn tại trong runtime artifact.

**Gợi ý:** với đồ thị này có ba đường tới parser. Bỏ một nhánh không xóa hai nhánh còn lại. Cần phân biệt mục tiêu runtime với toàn bộ chuỗi build/test.

### Bài tập B — Quyết định thay SDK hay exclude

Một ứng dụng dùng SDK thanh toán hỗ trợ nhiều provider. SDK kéo plugin XML và script cài native. Nhóm phát triển muốn exclude trực tiếp hai package này bằng một cấu hình build.

Hãy lập bảng so sánh ba phương án:

- Giữ SDK, nâng lên bản được hỗ trợ có module tùy chọn.
- Chuyển sang client chỉ cho provider đang dùng và một adapter hẹp.
- Exclude hai package trong nhánh hiện tại.

Với mỗi phương án, ghi **tác động nghiệp vụ**, **nguy cơ runtime/build**, **cách kiểm chứng**, **phụ thuộc vào upstream** và **điều kiện không được triển khai**. Không chọn exclude nếu chưa chứng minh SDK không gọi các module đó trong các luồng hợp lệ.

### Bài tập C — Đánh giá change request

Một pull request chỉ tăng version của direct dependency từ 2.0 lên 2.1. Resolved graph cho thấy thêm:

~~~text
NEW: install-helper (postinstall hook; network access)
NEW: experimental-parser
UPDATED: json-core 3.1 -> 4.0
REMOVED: old-parser
~~~

Hãy viết ngắn một review gồm:

1. Những câu hỏi phải hỏi trước khi cho phép merge.
2. Cách kiểm tra provenance và quyền của hook.
3. Kiểm thử cần chạy cho parser mới và thay đổi major version của json-core.
4. Cách xác nhận artifact production có hoặc không có experimental-parser.
5. Tiêu chí cho phép, chặn hoặc tạo ngoại lệ có thời hạn.

### Bài tập D — Thiết kế chính sách dependency cho nhóm

Một nhóm vận hành 20 service, dùng npm, Gradle và container image. Hiện chỉ quét CVE trên manifest, không lưu graph và không biết package nào nằm trong runtime image.

Hãy thiết kế quy trình tối thiểu với các bước: **baseline → lockfile → graph/SBOM → kiểm tra thay đổi → review rủi ro → kiểm thử → phát hành → theo dõi**. Xác định dữ liệu cần lưu cho mỗi release và cách ứng cứu khi một dependency bắc cầu bị xác nhận có lỗ hổng.

**Tiêu chí đạt:** quy trình có owner, phân biệt build/runtime, xác định đúng đường phụ thuộc, có bằng chứng provenance, kiểm chứng bản sửa và không đưa secrets rộng vào CI.

## 15. Tổng kết

Giảm dependency transitive là một cách **giảm những đoạn mã và mối quan hệ tin cậy không cần thiết** mà hệ thống phải tiếp nhận. Công việc bắt đầu từ kiến trúc và chức năng thực tế, đi qua đồ thị dependency, nguồn artifact, quyền build và bản phân phối, sau đó kết thúc bằng test và bằng chứng đo được.

Trước mỗi lần bổ sung hoặc cập nhật một SDK, hãy hỏi: **“Những package nào sẽ đi vào build và production vì quyết định này? Chúng được phép chạy ở đâu, với quyền gì, và có cách nào đáp ứng cùng mục tiêu với ít mã, ít đặc quyền và ít ranh giới tin cậy hơn?”** Khi câu trả lời được ghi thành một quyết định có kiểm chứng, việc cập nhật dependency mới giúp hệ thống phát triển linh hoạt mà vẫn giữ nguyên các bất biến bảo mật.

