# Đánh đổi giữa kích thước image, khả năng tương thích và vận hành

> **Phạm vi bài học:** Chương **Thiết kế image** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Người học xây dựng tư duy bảo mật container từ thiết kế và build image, quét lỗ hổng và SBOM, bảo vệ registry, hạn chế đặc quyền Linux, secrets, chính sách Pod/Kubernetes đến giám sát runtime và ứng phó sự cố. Bài này tập trung vào **quyết định chọn và tối ưu container image**: giảm dữ liệu không cần thiết mà vẫn chạy đúng, vá được, quan sát được và phục hồi được.

**Một image nhỏ không tự động là image an toàn nhất.** Việc bỏ shell, package manager, thư viện và dữ liệu hệ thống có thể giảm một số cơ hội bị lạm dụng, nhưng cũng có thể làm ứng dụng không giải quyết được DNS, không xác thực được TLS, mất tương thích native dependency hoặc khiến đội ứng phó không có công cụ kiểm tra. Ngược lại, image đầy đủ giúp debug thuận tiện nhưng có thể chứa nhiều executable, package và mã không cần thiết, làm tăng chi phí phân phối, scan và quản lý lỗ hổng.

Quyết định DevSecOps phù hợp phải cân bằng ít nhất **ba trục: kích thước — tương thích — khả năng vận hành**, dưới điều kiện không làm yếu các nguyên tắc về nguồn gốc, bản vá và quyền tối thiểu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **kích thước compressed khi phân phối**, **uncompressed image size**, **dung lượng thực trên host** và **lượng dữ liệu cần tải khi đã có cache**.
2. So sánh base image đa dụng, `slim`, Alpine/musl, distroless và `scratch` bằng rủi ro, runtime dependencies và yêu cầu vận hành thay vì chỉ nhìn số MB.
3. Thiết kế multi-stage build để bỏ compiler, package manager và test artifacts khỏi image runtime; hiểu giới hạn của tối ưu layer và cache.
4. Phát hiện khác biệt tương thích: glibc/musl, shared libraries, Python wheels, Node native add-ons, Java/.NET runtime, CA certificates, timezone/locale, CPU architecture.
5. Gắn lựa chọn image với non-root UID, filesystem chỉ đọc, secrets, SBOM, CVE scanning, provenance, registry trust và quy trình cập nhật digest.
6. Thiết kế bộ phép đo cold pull, startup, memory/CPU, khả năng debug, rollback và quy trình chọn image có **bằng chứng tái hiện**.

## 2. Bài toán thực tế: giảm từ 350 MB xuống 20 MB có phải luôn tốt?

Nhóm duy trì `orders-api`, một HTTP API dùng HTTPS để gọi payment backend. Ứng dụng xử lý JSON, lưu file tạm, ghi log ra stdout và phải phục vụ trên Kubernetes. Nhóm đang cân nhắc bốn ứng viên:

| Ứng viên giả định | Mục tiêu | Dự báo lợi ích | Câu hỏi cần kiểm chứng |
|---|---|---|---|
| A: Linux/Python hoặc Node image đầy đủ | Tương thích tối đa với tool/dependency quen thuộc | Dễ cài và debug, xây dựng nhanh | Có bao nhiêu executable và package thực sự cần ở runtime? |
| B: Base `slim` cùng hệ sinh thái | Giữ ABI quen thuộc, loại bớt package | Dung lượng và package ít hơn | Các thư viện, timezone hoặc font mà ứng dụng dùng có còn đủ? |
| C: Alpine nhỏ hơn | Thu nhỏ base image và footprint | Có thể tải ít dữ liệu hơn | Native modules có hỗ trợ **musl** hay đang yêu cầu **glibc**? |
| D: Distroless hoặc `scratch` | Chỉ giữ runtime tối thiểu | Giảm nhiều công cụ có thể bị lạm dụng | Đủ CA, DNS, shared libs, observability, debug và quy trình vá không? |

Nếu A có kích thước truyền qua registry lớn nhưng đã được cache trên 95% node, việc đổi sang D có thể **không cải thiện nhiều cold pull của rollout thông thường**. Nếu D thiếu CA trust store hoặc binary bị thiếu thư viện, nó có thể lỗi TLS ngay khi triển khai. Nếu D có cấu hình không thể debug bằng `kubectl exec -- sh`, tổ chức phải chuẩn bị quy trình quan sát bằng log/metrics/traces và debug qua image/tool riêng.

**Không có “ứng viên thắng” trước khi đo.** Trong ví dụ này, thành công nghĩa là API chạy đúng trên các platform cần hỗ trợ, bảo vệ được bí mật, có bản vá kịp thời, startup đạt SLO, log/telemetry đủ và rollback được khi sự cố.

## 3. Hiểu image OCI trước khi tối ưu

### 3.1. Image không phải một file ZIP duy nhất

Container image hiện đại theo mô hình OCI thường có:

- **Manifest**: tham chiếu tới image configuration và các layer.
- **Image configuration**: metadata, môi trường, entrypoint, working directory, user và rootfs diff IDs.
- **Layers**: các thay đổi filesystem có thứ tự, thường phân phối dưới dạng blob nén.
- **Image index/manifest list**: có thể trỏ tới những manifest khác nhau cho `linux/amd64`, `linux/arm64` và các platform khác.
- **Referrers/attestations** theo hệ sinh thái registry hỗ trợ: chữ ký, SBOM và provenance có thể được gắn với image/digest theo cơ chế riêng.

~~~mermaid
flowchart TD
    A["Image reference: repo@sha256:digest"] --> B{"Manifest hoặc OCI index?"}
    B --> C["Platform: linux/amd64 manifest"]
    B --> D["Platform: linux/arm64 manifest"]
    C --> E["Config: USER, ENTRYPOINT, Env, RootFS"]
    C --> F["Layer 1: base filesystem"]
    C --> G["Layer 2: runtime dependencies"]
    C --> H["Layer 3: application"]
    D --> I["Platform-specific layers/config"]
    J["SBOM, signature, provenance"] -. "Gắn/đối chiếu digest" .-> A
~~~

Chính **digest** định danh nội dung được tham chiếu theo chuẩn phân phối, nhưng cần phân biệt digest của **OCI index nhiều kiến trúc** và digest của **manifest từng platform**. Một tag như `orders-api:latest` là tên có thể bị cập nhật; `image@sha256:...` làm cố định nội dung tham chiếu, song **không tự cập nhật bản vá** khi base image thay đổi.

### 3.2. Layer thêm rồi xóa không có nghĩa dữ liệu chưa từng xuất hiện

Ví dụ có vấn đề:

~~~dockerfile
FROM debian:bookworm
RUN apt-get update && apt-get install -y build-essential
RUN rm -rf /usr/bin/gcc /usr/bin/g++
~~~

Lệnh ở layer sau có thể làm file không còn thấy ở filesystem hợp nhất cuối cùng, nhưng **bytes trong layer trước vẫn là một phần của image history/blob được phân phối**. Tương tự, sao chép secret vào image rồi xóa ở layer sau vẫn có thể để lại dữ liệu trong layer cũ hoặc metadata.

Biện pháp thích hợp là **không đưa bí mật vào bất kỳ layer nào** và dùng **multi-stage build** để compiler/test tools ở build stage, chỉ chuyển artifact cần thiết sang runtime stage.

### 3.3. Build cache và runtime image là hai đối tượng khác nhau

Cache được dùng để **tăng tốc build**, còn runtime image là artifact được **push, pull và chạy**. Một cache build có thể rất lớn dù final runtime image nhỏ. Ngược lại, xóa cache ở bước build không nhất thiết làm giảm image đã có những layer lớn trước đó.

Phải quản trị cả ba:

1. Dữ liệu tồn tại trong **final image** và những layer được phân phối.
2. Dữ liệu tồn tại trong **build cache/CI workspace**, có thể chứa artifact nhạy cảm hoặc chiếm disk.
3. Dữ liệu nằm trong **registry/host cache** sau khi pull/deploy.

Không biến build cache thành nơi giữ secrets lâu dài và không xóa bừa storage của runtime đang chạy để “tối ưu image”.

## 4. Bốn thước đo dung lượng thường bị đánh đồng

| Thước đo | Ý nghĩa | Điều không suy ra được |
|---|---|---|
| **Compressed transfer size** | Tổng bytes layer/blob nén cần chuyển qua registry ở một trường hợp pull cụ thể | Không bằng uncompressed image size, không luôn là số MB được tải khi cache có sẵn |
| **Uncompressed/virtual image size** | Dung lượng layer sau giải nén theo cách runtime/tool tính | Không bằng disk usage thực do layer dedup, snapshotter và metadata |
| **Physical disk footprint** | Lượng disk/inode mà host dùng cho content store, snapshots, container writable layers, logs | Không nhất thiết có thể cộng size từng image rồi ra đúng disk |
| **Build context/cache size** | Dữ liệu gửi vào builder và cache được tạo khi build | Không nhất thiết được mang vào final image |

**Ví dụ minh họa:** Một image có tổng layer nén 45 MB, uncompressed size 125 MB, nhưng node đã có 40 MB blob nén dùng chung từ image khác. Lượng tải bổ sung trong một pull cụ thể có thể nhỏ hơn 45 MB. Còn khi nhiều container dùng cùng các layer, disk có thể được chia sẻ; writable layers, logs và volumes làm disk tiếp tục tăng ngoài image size.

### 4.1. Cold pull và warm pull

- **Cold pull**: node chưa có các blob cần thiết, bị ảnh hưởng bởi kích thước nén, số blob, độ trễ registry, băng thông, xác thực và tốc độ giải nén.
- **Warm pull**: một phần/toàn bộ blob đã có trong content store; có thể nhanh hơn nhiều dù image metadata vẫn báo “lớn”.
- **Cold start ứng dụng**: còn có container create, mount, runtime initialization, JIT/class loading, migration, DNS/TLS và readiness; không chỉ image pull.

Đừng khẳng định “giảm 50% image size sẽ giảm 50% startup latency”. Phải đo từng giai đoạn và theo điều kiện mạng/node phù hợp.

### 4.2. Kích thước image và số layer

Ít layer **không tự động** tốt hơn trong mọi tình huống. Layer dùng chung có thể giúp cache tốt hơn; gộp tất cả vào một layer làm mất khả năng tái sử dụng một số phần hoặc khiến thay đổi nhỏ phải tải blob lớn.

Một mục tiêu hữu ích là **phân ranh giới layer theo tần suất thay đổi**: base/dependencies ổn định, app artifact thay thường xuyên. Trong Dockerfile, đặt bước copy manifest dependency trước source code có thể giúp cache dependency, miễn việc đó **không làm hỏng quy tắc tái lập và bảo mật nguồn**.

## 5. Ba trục đánh đổi và các tiêu chí bổ sung

### 5.1. Kích thước

Kích thước nhỏ có thể giảm:

- Chi phí truyền layer mới qua mạng và thời gian scale ở môi trường có cache thấp.
- Chi phí lưu trữ registry/cache và một phần disk/inode trên node.
- Số package, executable và thư viện **không cần** nằm trong runtime image.

Nhưng các lợi ích trên phụ thuộc layer sharing, cấu hình nén, filesystem/snapshotter, mạng, tần suất build và cache. Bỏ 30 MB package nhưng mất tương thích hoặc công cụ phục hồi không phải tối ưu hữu ích.

### 5.2. Khả năng tương thích

Kiểm tra ít nhất:

- **CPU architecture và ABI**: `amd64`, `arm64`, instruction set cụ thể, binary format.
- **libc**: `glibc` so với `musl`; native extensions và cách resolve DNS/user/group.
- **Dynamic shared libraries**: OpenSSL/libcrypto, ICU, libstdc++, libgcc, NSS, fonts và các thư viện native ứng dụng cần.
- **Dữ liệu runtime**: CA certificates, timezone database, locale, templates, MIME types.
- **Runtime ngôn ngữ**: Python/Node/JVM/.NET, interpreter và modules phải tồn tại trong final stage.
- **Khả năng tương thích với môi trường**: UID non-root, rootfs read-only, `/tmp`, storage volumes, Kubernetes probes và signal handling.

Tương thích không chỉ nghĩa là “container đã start”; một ứng dụng có thể chạy HTTP bình thường nhưng lỗi khi parse ngày giờ, kiểm tra TLS, xác thực với LDAP hoặc xử lý tệp với charset hiếm.

### 5.3. Khả năng vận hành

- Image có được nhà cung cấp vá/đăng bản mới đúng lịch không?
- Đội có thể lấy logs, metrics, traces và error details mà không cần shell trong production container không?
- Khi lỗ hổng trong thư viện xuất hiện, có quy trình rebuild/push/rollout đủ nhanh không?
- Có cách debug đã được phê duyệt (ephemeral debug container, staging replica, core dump an toàn, tracing) không?
- Image có hỗ trợ non-root, least privilege, read-only rootfs, healthcheck và graceful shutdown không?
- Có thể xác minh signature, SBOM, provenance và digest ứng với đúng platform không?

**Quyết định tốt phải phù hợp khả năng đội vận hành**, không chỉ đẹp trong bảng benchmark.

## 6. So sánh các họ base image phổ biến

| Loại | Ví dụ định hướng | Điểm mạnh | Điểm cần kiểm chứng |
|---|---|---|---|
| Linux đa dụng | Debian/Ubuntu/RHEL-based runtime image | Tương thích thư viện và hệ sinh thái công cụ rộng; dễ debug | Package/executable thừa, kích thước, chu kỳ bản vá |
| Biến thể `slim`/minimal | Debian slim, UBI minimal, runtime-specific slim | Giữ ABI quen thuộc, giảm phần mềm phổ thông không cần | Thiếu package/CA/locale/font hoặc build tools nếu app dựa ngầm vào chúng |
| Alpine | Base Alpine dựa trên musl | Thường nhỏ, package manager nhẹ | Native dependencies dùng glibc; wheels/binary native và hành vi libc |
| Distroless | Runtime image không chứa shell/package manager thông thường | Runtime footprint hẹp, ít tool có thể bị lạm dụng | Debug trực tiếp khó; phải xác minh đủ runtime libraries, certs, UID và bản vá base |
| `scratch` | Empty base | Gần như không mang OS filesystem mặc định | Chỉ phù hợp khi tự cung cấp **mọi** file cần thiết, thường là static binary và dữ liệu runtime có chọn lọc |
| Runtime image được vendor hỗ trợ | UBI, .NET runtime, Java runtime hoặc distroless vendor | Ma trận hỗ trợ/security advisory và tính nhất quán hệ sinh thái | License, FIPS/compliance requirements, update và platform support theo vendor |

Tên sản phẩm chỉ là ví dụ, **không phải xếp hạng bảo mật**. Một image `slim` được cập nhật đều, scan được và chạy ổn có thể là lựa chọn tốt hơn image `scratch` do nhóm tự ghép nhưng thiếu CA, yếu observability và không có chu kỳ rebuild.

### 6.1. Image đầy đủ: khi nào đáng giữ?

Hữu ích khi workload có nhiều dependency động hoặc yêu cầu khắc phục sự cố bằng công cụ host-equivalent ở môi trường **staging**. Tuy vậy, không phải vì quen dùng `apt`/`bash` mà runtime image phải chứa compiler, editor, `curl`, `git`, package manager và package database đầy đủ.

Đặt câu hỏi: công cụ đó **thực sự được ứng dụng gọi khi production chạy** hay chỉ phục vụ build/debug? Nếu chỉ cần build thì đưa vào build stage; nếu chỉ dùng để debug, chuẩn bị **debug image riêng**.

### 6.2. Slim: điểm cân bằng thường hữu ích

Đối với ứng dụng dùng native modules/glibc, biến thể slim của cùng distro/runtime thường giảm package mà giữ hệ sinh thái binary quen thuộc. Nhưng slim không tự loại bỏ mọi CVE và có thể thiếu command `ping`/`ps`/`bash` hoặc CA/tzdata/locale cần thiết.

Hãy chạy test integration (TLS, DNS, file, encoding, signal, timezone) thay vì chỉ chạy unit tests trên builder image.

### 6.3. Alpine/musl: nhỏ nhưng có phí chuyển đổi

Alpine dùng **musl libc**, trong khi nhiều binary/wheel được xây cho **glibc**. Một native package có thể:

- Không có wheel tương thích với Alpine/musl và buộc biên dịch từ source.
- Cần thư viện hệ thống hoặc compiler mà runtime không có.
- Có hành vi khác ở DNS/NSS, locale, threading, memory allocation hoặc error handling tùy dependency.
- Được hỗ trợ khác nhau bởi nhà cung cấp SDK, JDK, APM agent, crypto library.

Một image base nhỏ có thể khiến **build stage lớn và chậm hơn** do compile native dependencies. Không cố giải quyết bằng cách sao chép ngẫu nhiên glibc libraries vào Alpine hoặc vô hiệu hóa TLS validation.

### 6.4. Distroless: không có shell không có nghĩa không thể bị khai thác

Distroless cố ý chỉ giữ tập runtime files cần thiết, thường không có shell hay package manager. Việc không thể `kubectl exec -- /bin/sh` giảm một số lựa chọn sau khai thác, nhưng **application process** vẫn có thể bị tấn công, gọi syscall, truy cập network và secrets theo quyền của nó.

Distroless đòi hỏi:

1. Build stage tách riêng, chỉ copy runtime artifact và libs chính xác.
2. Entry point dùng **exec form**, không trông chờ shell.
3. Log/tracing/metrics đã chuẩn bị; debug bằng replica hoặc ephemeral container có RBAC kiểm soát.
4. Quy trình cập nhật **base image và artifact**, không trông chờ `apt upgrade` trong container runtime.
5. Scanner/SBOM hỗ trợ cách đóng gói và dữ liệu package của base image đã chọn; thiếu report không có nghĩa không có CVE.

### 6.5. `scratch`: tối thiểu tuyệt đối là trách nhiệm tối đa

`FROM scratch` tạo một final filesystem rỗng. Nó không có shell, dynamic linker, libc, CA certificates, timezone data hoặc user database trừ khi builder **tự copy** vào. Một Go binary build với `CGO_ENABLED=0` có thể hoạt động, nhưng cần kiểm tra các đường chức năng: TLS, DNS, timezone, user lookup và những file cấu hình đi kèm.

Một binary “static” theo báo cáo tool cũng cần kiểm tra phụ thuộc thực tế và behavior ứng dụng. Với ứng dụng phụ thuộc glibc dynamic libraries, native modules hoặc external programs, `scratch` thường không phải lựa chọn đơn giản.

## 7. Tương thích ABI và thư viện native: nguyên nhân phổ biến nhất của tối ưu thất bại

### 7.1. glibc, musl và dynamic loader

Một executable Linux động có thể yêu cầu:

- Dynamic interpreter như `/lib64/ld-linux-x86-64.so.2` hoặc đường dẫn theo platform.
- Thư viện qua `DT_NEEDED`: `libc.so.6`, `libstdc++.so.6`, `libssl.so.*`, v.v.
- Phiên bản ABI/symbol tương ứng với môi trường build.

Nếu thư viện thiếu, lỗi có thể là `No such file or directory` **dù executable vẫn tồn tại**: có thể dynamic loader/interpreter được nhúng trong ELF không có trong image.

### 7.2. Công cụ kiểm tra an toàn trong build/staging

Với **artifact đã biết và được tin cậy**:

~~~bash
# Xem định dạng/kiến trúc ELF.
file /out/orders-api

# Liệt kê dynamic dependencies/interpreter của ELF nếu có.
readelf -h /out/orders-api
readelf -l /out/orders-api
readelf -d /out/orders-api
~~~

`readelf` đọc metadata của binary, không chạy ứng dụng. `ldd` có thể hữu ích với executable tin cậy trong môi trường kiểm soát, nhưng **không chạy `ldd` trên executable không tin cậy** vì tùy môi trường/loại ELF, cơ chế của nó có thể dẫn tới thực thi. Khi phân tích artifact không tin cậy, ưu tiên phương pháp inspect tĩnh trong sandbox phù hợp.

Lệnh `file`/`readelf` thường ở **builder/debug environment**, không cần cài vào final distroless/scratch image.

### 7.3. Python wheels

Python package có native extensions có thể dùng wheel `manylinux` dành cho môi trường glibc hoặc `musllinux` cho musl. Nếu chuyển từ `python:...-slim` sang Alpine:

- Các wheel đã chọn có thể không còn phù hợp.
- Pipeline có thể chuyển từ tải wheel dựng sẵn sang compile tại build time.
- Native extension có thể cần `libpq`, `libxml2`, `libssl` hoặc thư viện runtime khác.

**Không copy một virtualenv từ Alpine builder sang Debian final**, hoặc ngược lại, rồi mong mọi native extension chạy đúng. Builder/final phải tương thích Python version, architecture, ABI và shared libs.

### 7.4. Node.js và native add-ons

Một ứng dụng JavaScript thuần có thể dễ chuyển base hơn ứng dụng dùng addon N-API/native binary. Một gói npm có postinstall tải binary dựa theo libc/architecture hoặc compile source. Đánh giá:

- Phiên bản Node và chính sách hỗ trợ runtime.
- ABI/N-API/native module và platform prebuilt.
- Thư viện shared object, font/image processing, browser automation.
- Package install scripts và quyền mạng khi build.

Không dùng `npm ci --omit=dev` như bằng chứng chắc chắn không còn mã/tool build: một dependency “production” có thể mang binary, script hoặc package nhiều quyền. Cần inventory SBOM và kiểm tra filesystem thực.

### 7.5. Java, .NET và các SDK doanh nghiệp

- **Java:** JRE/runtime nhỏ hơn JDK; `jlink` có thể tạo runtime module tối thiểu, nhưng phải kiểm tra TLS, reflection, charset, locale, monitoring, security providers, native agents, CA và timezone.
- **.NET:** Các lựa chọn runtime/deps/trim/AOT tùy framework; trimming có thể ảnh hưởng reflection/dynamic loading, native ABI và diagnostic tools.
- **Go/Rust/C/C++:** Static linking có thể hỗ trợ `scratch`/distroless, nhưng TLS trust, DNS, CGO, plugin, FIPS/crypto compliance và native libs vẫn phải kiểm tra.

**Không có “ngôn ngữ nào luôn cho image nhỏ và an toàn nhất”.** Kiến trúc phần mềm, dependency và yêu cầu tổ chức quan trọng hơn một con số của base image.

## 8. Những dữ liệu runtime thường bị bỏ quên

| Thành phần | Dấu hiệu bị thiếu | Cách xác minh |
|---|---|---|
| CA certificates/trust store | HTTPS/mTLS fail với lỗi verify, không tin issuer | Test tới endpoint/CA được duyệt, kiểm tra trust bundle và thời hạn |
| Timezone database | Sai múi giờ, chuyển đổi thời gian lỗi | Test `UTC` và múi giờ nghiệp vụ, lịch DST nếu liên quan |
| Locale/charset | Lỗi sort/collation/Unicode hoặc định dạng ngày/số | Test dữ liệu đa ngôn ngữ, charset và native library locale |
| DNS resolver/NSS | Resolve host/service thất bại hoặc lookup user/group sai | Test DNS trong namespace Pod, tìm kiếm `/etc/resolv.conf`/`nsswitch.conf` nếu cần |
| Shared libraries | “not found”, “version GLIBC_x not found”, linker failure | Inspect ELF và runtime libs trong final image |
| User/group metadata | Tên user không resolve dù UID số đã chạy | Xem app có thật cần `/etc/passwd`/`/etc/group` không |
| Fonts/templates/assets | Render PDF/ảnh khác, file không tìm thấy | Integration test output có fixture phù hợp |
| Writable temp/cache | `EROFS`/`EACCES`, mất file tạm | Test `/tmp` và volume, permissions non-root |
| Signal handling/PID 1 | Shutdown kéo dài, SIGTERM không được xử lý | Test terminate/rolling update, entrypoint exec form |
| Healthcheck/debug | Pod active nhưng không ready, thiếu log | Test startup/readiness/liveness, metrics, error messages |

### 8.1. DNS và TLS là phép thử bắt buộc

Nhiều ứng dụng demo chỉ trả chuỗi `hello world` nên không phát hiện lỗi CA hoặc resolver. Với image cực nhỏ, hãy có integration test:

1. Gọi service nội bộ qua DNS của môi trường dự kiến (nếu có quyền).
2. Gọi endpoint HTTPS thử nghiệm với CA hợp lệ.
3. Xác minh endpoint dùng chứng thư không được tin **bị từ chối**; không dùng `-k`/`--insecure` để chữa lỗi.
4. Test certificate rotation/trust bundle update theo phương thức vận hành.

### 8.2. PID 1, signal và shell-form

Dockerfile có thể dùng:

~~~dockerfile
# Nên dùng exec form để tiến trình app nhận tín hiệu trực tiếp.
ENTRYPOINT ["/app/orders-api"]
~~~

So với:

~~~dockerfile
# Shell-form phụ thuộc /bin/sh và có thể làm sai cách truyền signal.
ENTRYPOINT /app/orders-api
~~~

Image distroless/`scratch` thường không có shell nên shell-form có thể thất bại. Dù dùng exec form, ứng dụng vẫn phải **xử lý SIGTERM, dừng nhận request, flush dữ liệu và reap children nếu cần**. Kubernetes quản lý graceful termination bằng thời hạn và tín hiệu tới process chính; không nên suy ra image ít package thì shutdown đúng.

## 9. Multi-stage build: tách toolchain khỏi runtime

### 9.1. Nguyên lý

Multi-stage build dùng một hoặc nhiều `FROM` cho builder/test và một `FROM` riêng cho runtime. Chỉ những file được `COPY --from=...` và các lệnh ở runtime stage mới trở thành filesystem cuối cùng của image được chọn.

~~~mermaid
flowchart LR
    S["Source + lockfiles"] --> B["Build stage: compiler, SDK, tests"]
    B --> T{"Artifact được kiểm thử?"}
    T -->|"Không"| X["Build thất bại"]
    T -->|"Có"| A["Executable / runtime deps đã kiểm tra"]
    A --> R["Runtime stage: base nhỏ + non-root"]
    R --> Q["SBOM + scan + provenance"]
    Q --> P["Push registry theo digest"]
~~~

Điểm chính: **không cài compiler vào final runtime image** nếu không cần. Tuy nhiên, build cache/runner vẫn có toolchain, source và artifact, vì vậy pipeline CI cũng cần isolation, quyền network, secret handling và dọn cache có kiểm soát.

### 9.2. Ví dụ Go: builder SDK, final distroless

Ví dụ sau minh họa cấu trúc, **không phải mẫu tag/version cuối cùng cho production**. Tại thời điểm phát hành, phải chọn các phiên bản còn được hỗ trợ, pin digest base image nếu chính sách yêu cầu và kiểm tra platform phù hợp:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS build

ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .

# Chỉ phù hợp nếu ứng dụng và dependencies có thể build khi tắt CGO.
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/orders-api ./cmd/orders-api

FROM gcr.io/distroless/static-debian12:nonroot
WORKDIR /
COPY --from=build /out/orders-api /orders-api
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/orders-api"]
~~~

**Vì sao có ích?**

- SDK/Go compiler và source build tools không nằm trong final stage.
- Final image dùng non-root UID số; không phụ thuộc tên `app` có tồn tại trong `/etc/passwd`.
- Binary được copy với ownership mặc định của stage runtime (thường là root), còn tiến trình chạy UID 65532 chỉ cần quyền đọc/thực thi; không nên cấp quyền ghi mã ứng dụng cho chính UID này.
- `TARGETOS`/`TARGETARCH` hỗ trợ build từng target khi builder tương thích và dependency cho phép.

**Những gì phải kiểm tra trước production:**

1. `CGO_ENABLED=0` có hợp lệ với tất cả dependencies không? Nếu dùng CGO/native library, lựa chọn static base có thể thất bại.
2. Binary là ELF cho đúng kiến trúc, không có dynamic dependencies ngoài dự kiến.
3. Final image có CA/trust/timezone data đúng nhu cầu, hoặc ứng dụng đã được cấu hình tương ứng.
4. UID 65532 có quyền đọc config/secret và ghi vào volumes/tmpfs được gắn tại runtime; đừng cho rootfs writable chỉ vì permission.
5. Có test HTTPS, DNS, graceful shutdown, log/metrics/traces và probes.
6. `golang:1.25-bookworm` và base distroless trong ví dụ chỉ là **tag minh họa**; cần bảo đảm bản cập nhật và các platform được hỗ trợ tại ngày build.

### 9.3. Nếu dùng `scratch` thay distroless?

Ví dụ tối giản khác:

~~~dockerfile
FROM scratch
COPY --from=build /out/orders-api /orders-api
USER 10001:10001
ENTRYPOINT ["/orders-api"]
~~~

Chỉ chạy khi binary thực sự không yêu cầu linker/shared libraries bị thiếu và mọi file runtime cần thiết đã được cung cấp. **Không dùng như khuyến nghị thay thế tự động** cho distroless: thiếu CA có thể khiến TLS fail; thiếu timezone data có thể ảnh hưởng logic nghiệp vụ. Tất cả phải được test trên final image thực.

### 9.4. Multi-stage chưa bảo đảm không lộ secret

Nếu secret từng được đưa vào source/context, gán trong `ARG`/`ENV` hoặc ghi ra artifact được copy sang runtime, multi-stage **không tự xóa** dấu vết. Cần:

- Không đưa secret vào build context; tạo `.dockerignore` phù hợp.
- Không commit secret vào repository.
- Sử dụng BuildKit secret mounts/SSH mounts khi builder và luồng build hỗ trợ.
- Kiểm tra logs, provenance, exported cache, artifacts và image config.
- Xóa/revoke credential nếu phát hiện đã bị lộ, không chỉ rebuild image.

## 10. Ví dụ Python: giữ ABI nhất quán giữa builder và runtime

Một mô hình đa giai đoạn để giảm compiler mà vẫn dùng hệ sinh thái glibc:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm AS wheels
WORKDIR /build
COPY requirements.txt .
RUN python -m pip wheel --no-cache-dir \
    --wheel-dir /wheels -r requirements.txt

FROM python:3.13-slim-bookworm AS runtime
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
# BuildKit bind-mount wheel artifacts từ stage trước mà không copy vào layer.
RUN --mount=type=bind,from=wheels,source=/wheels,target=/wheels,ro \
    python -m pip install --no-cache-dir --no-index \
      --find-links=/wheels -r requirements.txt
COPY . /app
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "app"]
~~~

**Giới hạn quan trọng:**

- Đây là ví dụ cho một ứng dụng Python có module `app` và `requirements.txt`; phải điều chỉnh theo cấu trúc mã thật.
- Cần pin/lock dependency, kiểm chứng hash/provenance của package theo chính sách và kiểm tra tính lặp lại của build.
- Wheel native có thể cần thư viện shared runtime chưa có trong `python:...-slim`; `pip install` thành công chưa chắc import/execute thành công.
- Builder và final dùng cùng dòng Python/base để giảm lệch ABI; production nên pin digest và có quy trình cập nhật tag/digest.
- `RUN --mount=type=bind,from=wheels` yêu cầu BuildKit/Dockerfile frontend tương thích: wheels chỉ được mount trong lệnh cài đặt, **không tạo một layer chứa nguyên wheel cache** trong final image. Nếu `COPY --from=wheels /wheels /wheels` ở một layer rồi xóa ở layer tiếp theo, bytes của wheel có thể vẫn nằm trong layer cũ.
- `COPY .` có thể đưa dữ liệu không cần thiết vào final image. Dùng `.dockerignore`, hoặc tốt hơn là `COPY` chỉ những thư mục/file app thực sự cần.
- Mã nguồn được copy với ownership mặc định (thường root), không thuộc quyền ghi của UID ứng dụng; tách riêng những thư mục dữ liệu cần ghi và cấp quyền cho volume/mount tương ứng.
- Nếu install package cần compilers/system headers ở builder, thêm đúng những package đó **chỉ tại builder stage**, không cài chúng ở final.
- Nếu có native wheels với thư viện runtime, phải đưa đúng runtime libs vào final qua package nguồn tin cậy và scan lại.

### 10.1. Khi nào không nên cố ép Python vào distroless/scratch?

Một ứng dụng Python cần interpreter, stdlib, extension modules, SSL/native libs và nhiều file runtime. Chuyển sang `scratch` mà không có thiết kế đóng gói đầy đủ dễ tạo image “có vài MB nhưng không chạy được”. `Slim` hoặc distroless cho Python được hỗ trợ phù hợp có thể cân bằng tốt hơn giữa kích thước, cập nhật và khả năng vận hành.

## 11. Dockerfile tối ưu đúng nghĩa: cả build và bảo mật

### 11.1. Chỉ copy file cần dùng

Ví dụ `.dockerignore` định hướng:

~~~dockerignore
.git
.venv
node_modules
__pycache__
*.pyc
.env
.env.*
*.pem
*.key
test-results
coverage
dist
tmp
~~~

**Lưu ý:** Đây là gợi ý, không phải mẫu dùng nguyên xi cho mọi dự án. Nếu build thật cần file cert **public** hoặc thư mục `dist` đã được tạo bằng pipeline, phải thiết kế lại flow và kiểm tra nội dung. `.dockerignore` không thay thế secret scanning, và một key đã commit vẫn cần **thu hồi/rotation**.

Nên sử dụng danh sách **allowlist `COPY`** khi có thể, thay vì liên tục bổ sung blacklist dựa vào file vô tình lọt vào.

### 11.2. Cài package đúng scope và dọn cache trong cùng bước

Ví dụ trên Debian-based runtime nếu thật sự cần thư viện hệ thống:

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
~~~

Gộp cài đặt và dọn `/var/lib/apt/lists` trong cùng `RUN` giúp tránh đưa metadata cache thừa vào layer trước. Đây không phải biện pháp bảo mật tuyệt đối: package đã cài vẫn hiện diện và cần vá; `apt-get install` còn phụ thuộc nguồn repository và version.

**Không xóa package database chỉ để làm scanner “không thấy lỗi”**. Mất metadata có thể làm scanner giảm độ bao phủ trong khi executable/library vẫn còn. Ưu tiên giải quyết CVE thật và xây SBOM trước/sau build.

### 11.3. Dùng lockfile, không biến build thành mạng mở vô hạn

Với môi trường JavaScript, Python, Go hay Java:

- Lock dependencies và xác minh nguồn, hashes khi tool hỗ trợ.
- Xác định ai được chạy install scripts/hooks trong CI.
- Dùng internal registry/proxy đã kiểm soát và quyền read-only khi có thể.
- Ghi provenance builder, toolchain và base image digest.
- Không tự tải binary bằng `curl | sh` từ URL bất kỳ trong Dockerfile.

Khả năng build lại một image sau 3 tháng quan trọng không kém việc hôm nay tạo image nhỏ: nếu build phụ thuộc URL và tag biến động, đội có thể không tái tạo được artifact để điều tra.

### 11.4. BuildKit secrets

Khi build cần truy cập một private dependency registry, có thể dùng BuildKit secret mounts:

~~~dockerfile
# syntax=docker/dockerfile:1
# Ví dụ cú pháp: secret mount chỉ tồn tại trong phạm vi RUN này.
RUN --mount=type=secret,id=package_token \
    test -s /run/secrets/package_token \
    && ./scripts/fetch-private-dependencies.sh \
        /run/secrets/package_token
~~~

Ví dụ yêu cầu script do dự án cung cấp, builder hỗ trợ và policy cho phép. **Điều kiện bắt buộc:** script không in token vào log, không ghi token ra artifact/cache/image layers và không đưa token vào URL lưu trong metadata. Secret mount giúp tránh một số kiểu lộ qua `ARG`/`ENV`, nhưng **không bảo đảm an toàn nếu lệnh build cố ý ghi/đẩy secret đi nơi khác**.

## 12. Multi-platform image: tối ưu phải đúng kiến trúc

### 12.1. AMD64 và ARM64 không mặc nhiên cùng image

Một ứng dụng Go/Rust/Python/Node có thể chạy trên cả `linux/amd64` và `linux/arm64`, nhưng:

- Binary/native wheel có platform cụ thể.
- Base image có thể không phát hành đủ platform.
- TLS/crypto instructions, CPU features, dependencies có thể khác.
- Image index có thể tham chiếu các manifest/layer khác nhau, kích thước cũng khác.

Một image “25 MB” đo trên amd64 có thể không có cùng kích thước hoặc hoàn toàn không tồn tại cho arm64.

### 12.2. Ví dụ buildx multi-platform

Sau khi pipeline đã được cấu hình builder, registry và quyền push phù hợp:

~~~bash
# Chỉ minh họa cú pháp. Thay repository/tag trong môi trường CI đã duyệt.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.invalid/team/orders-api:release-candidate \
  --push .
~~~

Lệnh này **tạo/push artifact thật**, nên không dùng tùy tiện với repository production. Trong CI, cần ký/ghi provenance và xác minh digest của **index** cũng như từng platform manifest; chạy integration tests thực hoặc có môi trường emulation phù hợp với giới hạn của nó.

### 12.3. Test trên platform thật khi có native code

QEMU/binfmt emulation có thể giúp build/test một số binary nhưng không thay thế hoàn toàn testing trên node thật, nhất là về performance, kernel features và instruction set. Nếu workload yêu cầu ARM64, cần có ít nhất một kênh test thực trên ARM64 hoặc phương án validation tương đương được tổ chức phê duyệt.

**Không khẳng định image multi-arch an toàn** chỉ vì buildx push thành công. Cần scan/SBOM, smoke/integration tests và runtime policy cho các platform được phát hành.

## 13. Vận hành khi image không có shell/package manager

### 13.1. Điều gì thay đổi trong incident response?

Với runtime image đầy đủ, operator thường có thể `exec` một shell rồi chạy `ps`, `curl`, `ls` để quan sát. Với distroless/scratch:

- `kubectl exec -- sh` có thể thất bại vì **không có `/bin/sh`**, không phải vì Pod chết.
- Không thể `apt install` công cụ ngay trong container để debug.
- Một số hệ thống quan sát đòi binary/agent trong image; phải thiết kế lại để dùng telemetry bên ngoài.
- Debug bằng cách “sửa tay” running container sẽ gây drift và khó tái tạo.

### 13.2. Các lựa chọn quan sát được kiểm soát

1. **Structured logs:** Ứng dụng ghi sự kiện, correlation ID, lỗi có ngữ cảnh, nhưng loại bỏ token/secret.
2. **Metrics/tracing:** Endpoint hoặc instrumentation phù hợp để xem lỗi kết nối, memory, request latency, startup.
3. **Ephemeral debug container** của Kubernetes khi phiên bản và RBAC/policy cho phép; công cụ debug nằm trong **image riêng được phê duyệt**, không cài thêm vào image production.
4. **Staging reproduction:** Chạy cùng image digest và runtime config tương đương trong môi trường debug bị cô lập.
5. **Node/runtime telemetry:** Kubelet/CRI logs, events, eBPF/EDR theo chính sách, không mặc định mở hostPath/privileged mode.

Ephemeral container **không tự có quyền xem hết filesystem/process của container mục tiêu**; phạm vi chia sẻ namespace, process targeting, runtime support và security context quyết định khả năng quan sát. Đừng tạo debug Pod privileged mount rootfs host chỉ vì ứng dụng không có shell.

### 13.3. Mẫu quy trình chẩn đoán không cần shell trong app image

Trên cluster được cấp quyền xem Pod:

~~~bash
# Quan sát Pod và container states/events.
kubectl get pod orders-api -n demo -o wide
kubectl describe pod orders-api -n demo

# Xem log của ứng dụng, có thể cần chọn container và --previous.
kubectl logs orders-api -n demo -c app --tail=200

# Không chạy lệnh thay đổi Pod khi chưa có quyền và playbook.
~~~

Nếu muốn `kubectl debug` để thêm ephemeral container, phải tuân theo RBAC/admission, bảo mật debug image, dữ liệu đang có trong Pod và quy trình incident response. Không biến debug exception thành quyền thường trực.

## 14. Image tối giản có giúp giảm lỗ hổng?

### 14.1. Giảm attack surface là có cơ sở, nhưng không đồng nghĩa xóa CVE

Loại bỏ shell, compiler, package thừa và thư viện không dùng có thể giảm:

- Số đường code thực thi có thể bị khai thác.
- Công cụ “living off the land” có sẵn sau khi app bị xâm phạm.
- Khối lượng package cần inventory, vá và đánh giá.

Nhưng image nhỏ hơn **không tự giảm lỗ hổng trong ứng dụng hoặc kernel**. Một thư viện dễ bị khai thác duy nhất trong image 10 MB vẫn nghiêm trọng. Còn một base image lớn nhưng được vá kịp thời và không cho app quyền gọi tool thừa có thể có residual risk thấp hơn.

### 14.2. Quét CVE cần context

| Tình huống scan | Diễn giải hợp lý | Điều không thể kết luận |
|---|---|---|
| Image A có 200 package, nhiều CVE nhưng không reachable | Cần triage theo severity, exploitability, có patch và exposure | Không tự khẳng định mọi CVE có thể khai thác |
| Image B có 25 package, một CVE trong library xử lý input không tin cậy | Có thể rủi ro đáng kể dù package count thấp | Không tự khẳng định “ít CVE là an toàn” |
| Distroless thiếu thông tin package khiến scanner báo rất ít CVE | Có thể mất coverage của một số nguồn dữ liệu | Không tự khẳng định các binary/library không có lỗ hổng |
| Image mới pin digest nhưng không rebuild suốt 9 tháng | Tái lập tốt tại một thời điểm nhưng có thể thiếu bản vá | Digest pinning không tự là cơ chế patch |

**Quan điểm thực hành:** Đánh giá CVE theo package/version, ảnh hưởng thật, bề mặt truy cập, bản vá, VEX/exception có bằng chứng và deadline xử lý. Không “làm xanh dashboard” bằng cách xóa metadata package hoặc bỏ quét OS layer.

### 14.3. SBOM và provenance cho final runtime image

SBOM có thể theo định dạng SPDX/CycloneDX, ghi OS packages, language dependencies và thành phần khác mà công cụ nhận biết. Khi dùng multi-stage:

- SBOM của **builder** hữu ích để đánh giá toolchain và provenance.
- SBOM của **final runtime image** là bằng chứng quan trọng để đánh giá thành phần thực được phân phối.
- Dependency bị copy dạng executable/static link có thể cần phương pháp nhận diện khác với package manager database.
- Với multi-platform, xem xét SBOM riêng hoặc metadata gắn chính xác với digest từng platform.

Một chữ ký image chứng minh đối tượng được ký bởi danh tính/khóa theo trust policy; nó **không chứng minh mã không có CVE**. Provenance giúp truy nguyên build, còn CVE scanning và runtime controls xử lý vấn đề khác.

### 14.4. Patch cadence quan trọng hơn size tại một thời điểm

Tổ chức cần theo dõi:

1. Base image publisher có phát hành bản sửa bảo mật và advisory không?
2. Image build có **pin base digest** và bot/quy trình cập nhật digest sau advisory không?
3. Dependency/ngôn ngữ có lockfile, SBOM và khả năng rebuild không?
4. Có SLA rollout và cách rollback application state khi image mới lỗi không?
5. Node có thể pull digest mới, admission có verify provenance/chữ ký không?

Không sửa CVE bằng cách chạy `apt upgrade` trong một container production đang chạy: điều đó tạo trạng thái lệch image được review, mất khi container bị tái tạo và khó kiểm toán. Hãy rebuild image từ nguồn đã kiểm soát rồi rollout.

## 15. Non-root, filesystem chỉ đọc và file ownership trong image

Một image ít package nhưng chạy mặc định UID 0 với filesystem writable rộng có thể vẫn làm tăng hậu quả khi app bị chiếm.

### 15.1. Đặt UID/GID rõ ràng

Ví dụ:

~~~dockerfile
WORKDIR /app
COPY ./dist/ /app/
USER 10001:10001
ENTRYPOINT ["/app/orders-api"]
~~~

Phải bảo đảm executable có bit execute phù hợp và không phụ thuộc quyền root ở runtime. Ở ví dụ này mã ứng dụng giữ ownership mặc định của image (thường root) để UID ứng dụng **không tự ghi đè code**; chỉ cấp quyền ghi cho dữ liệu nghiệp vụ ở volume riêng. Numeric UID thường thuận lợi với Kubernetes, nhưng **không tự cấp quyền file/volume**: một mount được gắn sau đó có owner/group khác có thể vẫn từ chối ghi.

### 15.2. Tách ba vùng file

| Vùng | Quyền mong muốn | Ví dụ |
|---|---|---|
| Code/binary và thư viện | Chỉ đọc/thực thi, không sửa từ app | `/app/orders-api`, `/usr/lib/...` |
| Cấu hình/secret | Chỉ đọc bởi app khi cần, quyền theo identity | `/etc/orders/config.yaml`, Secret volume |
| State/temp | Ghi chỉ ở đúng đường dẫn được phép | `/var/lib/orders`, `/tmp` |

Với Kubernetes:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
  seccompProfile:
    type: RuntimeDefault
~~~

Đoạn YAML **minh họa securityContext cho container Linux**; vị trí `seccompProfile` cần theo API cấp Pod/container và cấu hình thực tế. Cần bổ sung volume/tmpfs khi app cần ghi. `readOnlyRootFilesystem` không tự biến mọi mount thành read-only và không thay NetworkPolicy/secret management.

### 15.3. Rootless runtime không phải non-root application

Một engine rootless có thể chạy container bên trong thấy UID 0. Ngược lại, Dockerfile `USER 10001` không làm Docker daemon host rootful thành rootless. Đây là hai ranh giới quyền khác nhau; lựa chọn image nên tương thích với **non-root application** và các cấu hình container runtime/user namespace do nền tảng hỗ trợ.

## 16. Đo lường có thể tái hiện thay vì chỉ so size ở một screenshot

### 16.1. Phải cố định môi trường đo

Trong một lần benchmark, lưu:

- Image reference theo digest, platform cụ thể, ngày build và base digest.
- Host/node: OS/kernel, CPU architecture, dung lượng RAM, disk/snapshotter, runtime và phiên bản.
- Network: registry, vùng địa lý, bandwidth/latency và đường proxy.
- Cache: cold/warm, trạng thái shared blobs, builder cache và thời điểm prune nếu có.
- Workload: cùng bộ integration tests, config/secrets giả lập, traffic profile, concurrency.
- Chỉ số: compressed bytes, uncompressed size, build time, cold pull, startup/readiness, peak memory, CPU, error rate, thời gian phục hồi.

Không benchmark Alpine trên một node vừa được cache, rồi benchmark Debian trên node chưa có cache và coi kết quả là công bằng.

### 16.2. Lệnh inspect chỉ đọc

Với image đã tồn tại trong engine được phép truy vấn:

~~~bash
# Thông tin size/OS/architecture của image local theo CLI hỗ trợ.
docker image inspect <image-ref> \
  --format 'ID={{.Id}} OS={{.Os}} Arch={{.Architecture}} Size={{.Size}}'

# Lịch sử các layer và lệnh build; output có thể chứa metadata nhạy cảm.
docker history --no-trunc <image-ref>

# Một số engine/buildx cho phép inspect manifest nhiều platform.
docker buildx imagetools inspect <image-ref>
~~~

**Thay `<image-ref>` bằng image đã được duyệt trước khi chạy.** `.Size` là số đo local theo engine, **không phải** bytes mà registry sẽ truyền trong mọi tình huống. `docker history` có thể lộ build arguments/commands; redact trước khi chia sẻ. `imagetools inspect` có thể truy vấn registry; cần network và quyền read phù hợp.

Nếu cần bytes nén chính xác, phân tích **manifest descriptors và layer blob sizes** theo platform qua tool OCI/registry được tổ chức cho phép, rồi ghi rõ cache state và image index. Không dựa vào `docker image ls` như đo thực tế duy nhất.

### 16.3. Phép đo pull/startup

Có thể đo trong môi trường lab/CI:

1. Tạo node/runner kiểm thử **có trạng thái cache được xác định**.
2. Pull từng digest theo cùng platform và ghi network bytes/time từ registry/runtime telemetry.
3. Start container với cùng resource limits, mounts và securityContext.
4. Đo từ yêu cầu khởi chạy đến app **Ready thực sự**, không chỉ đến khi process PID xuất hiện.
5. Chạy integration tests với cùng traffic; đo p50/p95 latency, CPU, memory và lỗi.
6. Lặp đủ lần, báo median/p95 và độ biến thiên, không chọn một lần tốt nhất.

Lệnh `time docker pull ...` có thể gợi ý thời gian tổng nhưng chịu ảnh hưởng cache và registry; **không đủ** để kết luận nguyên nhân. Không `docker image prune -a` trên máy production để tạo cold cache; sử dụng ephemeral test node.

### 16.4. Quy tắc so sánh

Giảm 40% compressed bytes nhưng startup CPU tăng 80%, lỗi TLS ở môi trường staging hoặc không thể vá CVE kịp hạn có thể là quyết định **không đạt** dù image nhỏ. Ngược lại, nếu hai ứng viên cùng đạt mọi test và SLO, giảm kích thước/layers thực sự có thể là lợi ích đáng kể khi cluster autoscale liên tục.

## 17. Một ma trận đánh giá định lượng có trọng số

Tổ chức giả định có dịch vụ `orders-api` cần HTTPS, xử lý file có locale, chạy trên amd64/arm64, SLO startup p95 dưới 10 giây và cần rollout khẩn trong 24 giờ khi có advisory nghiêm trọng.

**Trọng số ví dụ** (phải điều chỉnh theo threat model của tổ chức):

| Tiêu chí | Trọng số | Tại sao quan trọng |
|---|---:|---|
| Tương thích API, TLS, DNS, locale, native deps, multiarch | 30% | Không được tối ưu bằng cách làm mất chức năng |
| Bảo mật, patch cadence, provenance, SBOM/scan coverage | 25% | Giảm nguy cơ khai thác và bảo đảm xử lý CVE |
| Vận hành: log/metrics/traces, debug, rollback, incident response | 20% | Giảm thời gian phát hiện/phục hồi |
| Hiệu năng: cold pull, startup, memory/CPU | 15% | Đáp ứng autoscale và SLO |
| Kích thước nén/disk footprint | 10% | Giảm chi phí truyền/lưu trữ khi có ý nghĩa |

**Cách tính điểm tham khảo:** Chấm từng mục 1–5 theo bằng chứng; điểm tổng = tổng của `điểm × trọng số`. Nhưng điều kiện **bắt buộc** như TLS verification, không lộ secret, supported platform, capability/UID và SLO phải đạt trước khi so điểm. Một image lỗi HTTPS không được thắng nhờ tổng điểm size cao.

### 17.1. Quyết định mẫu

| Ứng viên | Kiểm thử chức năng | Bảo mật/vá | Quan sát/khôi phục | Dung lượng | Kết luận có điều kiện |
|---|---|---|---|---|---|
| Full distro | Đạt | Có package dư cần harden | Dễ debug | Lớn | Chấp nhận nếu có lý do hỗ trợ, nhưng nên thử slim |
| Slim cùng ABI | Đạt sau khi thêm lib runtime đúng nhu cầu | Patch và scan thuận lợi | Cần debug tool riêng cho một số tác vụ | Trung bình | **Ưu tiên POC** nếu mọi điều kiện đạt |
| Alpine | Native dependency chưa được vendor hỗ trợ đầy đủ | Có thể nhỏ, vẫn phải patch | Hệ sinh thái khác | Nhỏ | Tạm loại vì rủi ro tương thích chưa giải quyết |
| Distroless | Đạt trong staging nếu đủ CA/libs | Ít công cụ dư, cần SBOM/patch chính xác | Debug theo playbook | Rất nhỏ | Có thể chọn nếu đội đáp ứng quan sát/rollout |
| Scratch | TLS/timezone hoặc native deps chưa đạt | Tối thiểu file nhưng tự chịu trách nhiệm toàn bộ runtime | Yêu cầu công cụ ngoài | Cực nhỏ | Không chọn đến khi requirements/test đáp ứng |

Đây là **dữ liệu minh họa**, không phải kết quả benchmark hay xếp hạng thực tế của những sản phẩm. Quyết định cuối cùng dựa trên phép đo thực và khả năng vận hành của đội.

## 18. Bài thực hành an toàn

Các lab thực hiện trên repository mẫu/VM/runner CI được phép, không đẩy image chưa kiểm chứng lên registry production và không thao tác xóa cache của node đang phục vụ ứng dụng thật. Nếu chưa có engine hoặc không có quyền kéo image, có thể làm **bài tập đọc Dockerfile và thiết kế kiểm chứng**.

### Lab A — Phân biệt kích thước và layers

Hai image giả định:

~~~text
Image A (amd64):
  compressed layers: 60 MB
  uncompressed size: 150 MB
  node đã cache 50 MB compressed blobs liên quan
  startup to Ready: 3.5 s

Image B (amd64):
  compressed layers: 25 MB
  uncompressed size: 70 MB
  node chưa có blob nào
  startup to Ready: 6.0 s
~~~

**Câu hỏi:**

1. Nếu so tổng bytes nén **khi không có cache**, image nào ít hơn?
2. Trong điều kiện cache như đề, có chắc B tải ít dữ liệu hơn A không?
3. Image nào có startup to Ready tốt hơn trong số liệu đã cho?
4. Có thể kết luận B luôn scale chậm hơn A không? Cần đo thêm những gì?

**Đáp án định hướng:** B nhỏ hơn về tổng compressed size, nhưng trong ví dụ node cache A có thể chỉ cần tải thêm một phần nhỏ; chưa có đủ thông tin descriptor/layers để tính chính xác. A có startup to Ready ngắn hơn ở lần đo này. Không kết luận tổng quát khi chưa chuẩn hóa cache, network, resource, kiến trúc và nhiều lần lặp.

### Lab B — Phát hiện “xóa package ở layer sau” không an toàn

Cho Dockerfile:

~~~dockerfile
FROM debian:bookworm
COPY private-config.json /tmp/private-config.json
RUN apt-get update && apt-get install -y build-essential
RUN rm -f /tmp/private-config.json
RUN apt-get purge -y build-essential
CMD ["/usr/local/bin/app"]
~~~

**Câu hỏi:** Tại sao image cuối vẫn có thể lộ secret và chứa dữ liệu build tool trong layer trước? Cần sửa kiến trúc build thế nào?

**Gợi ý:** `COPY` và `RUN` tạo layer theo lịch sử filesystem; xóa/purge ở layer sau không nhất thiết xóa bytes ở blob trước. Không đưa file secret vào build context/layer, dùng secret mount hợp lệ; dùng builder stage riêng, copy đúng output sang runtime stage. Nếu secret thật từng bị đưa vào image, phải thu hồi/rotate credential và xử lý artifact/registry/cache theo playbook.

### Lab C — Chọn Alpine hay slim cho Python native dependency

Một Python API dùng package có C extension, xử lý Unicode và kết nối PostgreSQL bằng TLS. Builder `python:...-slim` tải được wheel và app test đạt. Khi chuyển sang Alpine, pip chuyển sang compile source, build chậm và runtime lỗi thiếu thư viện.

**Yêu cầu phân tích:**

1. Thông tin ABI/wheel nào cần đối chiếu: `manylinux`, `musllinux`, glibc/musl?
2. Những lib runtime nào phải được inventory và scan?
3. Có nên copy toàn bộ thư mục `/usr/lib` từ builder sang Alpine để “chữa nhanh” không?
4. Chọn baseline nào cho staging để đo kích thước, build time, TLS, startup và CVE?

**Gợi ý:** Không sao chép chéo ABI/cây thư viện không kiểm soát. Thử slim cùng distro/ABI với builder trước. Nếu Alpine là yêu cầu bắt buộc, build với toolchain tương thích musl và kiểm thử native dependencies đầy đủ; đánh giá chi phí vận hành, không chỉ base image size.

### Lab D — Review multi-stage Go

Đọc Dockerfile trong mục 9.2 và lập danh sách **12 phép kiểm tra**:

- Go/OS/arch version và digest base images.
- Không cần CGO/native dependencies, hoặc đã có chiến lược runtime libs.
- Binary kiến trúc đúng và dependency tĩnh/động được ghi nhận.
- CA trust và HTTPS failure tests.
- DNS, timezone/locale nếu ứng dụng yêu cầu.
- Non-root UID và quyền volume/config/secret.
- Rootfs read-only, writable paths và mount strategy.
- Graceful shutdown và Kubernetes probes.
- Runtime logs/tracing/metrics và debug playbook.
- SBOM runtime và khả năng scan native/static dependencies.
- Chữ ký/provenance, registry policy và cập nhật digest.
- Multiarch CI và khả năng rollback release.

**Đầu ra:** Một bảng `Check | Cách đo | Kết quả mong đợi | Bằng chứng | Owner`. Nếu chưa đo, ghi “chưa xác minh”, không tự đánh dấu pass.

### Lab E — Xây bộ benchmark có ý nghĩa

Thiết kế thí nghiệm so image full/slim/distroless bằng:

1. Cùng source commit, lockfile và target architecture.
2. Cùng node/VM/CRI và resource limits.
3. Hai điều kiện rõ ràng: cold cache và warm cache.
4. Pull bytes/time, uncompressed image size, disk footprint và layer sharing.
5. Readiness p50/p95, latency/error rate khi tải, CPU/memory.
6. Failure cases: DNS, TLS verify, cert rotation, signal termination, readonly rootfs, missing secret.
7. Khả năng quan sát và thời gian khôi phục bằng debug image đã duyệt.
8. CVE/SBOM/provenance, cadence update base image.

**Gợi ý:** Báo cả số liệu thô, số lần chạy, platform, cache state và sai lệch. Nếu image D nhỏ hơn nhưng readiness p95 vượt SLO hoặc thiếu khả năng kiểm soát TLS, loại trước khi chấm tổng.

### Lab F — Phân tích một sự cố production giả định

~~~text
Ngày 1: orders-api đổi từ Debian slim sang scratch.
Ngày 2: API vẫn trả 200 ở health endpoint.
Ngày 3: payment requests lỗi xác thực TLS, nhưng health endpoint vẫn xanh.
Ngày 3: kubectl exec -- sh thất bại vì image không có shell.
Ngày 4: đội phát hiện runtime image thiếu CA trust bundle dự kiến.
~~~

**Câu hỏi:**

1. Test acceptance nào đã thiếu ở giai đoạn chuyển image?
2. Tại sao `/health` trả 200 không chứng minh hệ thống gọi backend qua TLS đúng?
3. Khi không có shell, cần log/metrics/tracing/debug strategy gì?
4. Có nên đặt `TLS_VERIFY=false` hay dùng `curl -k` để sửa production không?
5. Kế hoạch rollback/khắc phục giữ nguyên supply-chain trust thế nào?

**Đáp án:** Thiếu integration test HTTPS/certificate validation tới backend, test theo CA/trust thực và observability cho dependency. Không vô hiệu hóa TLS verification để làm biến mất lỗi; sửa trust bundle từ nguồn tin cậy và rebuild/pin digest/verify/rollout, hoặc rollback image đã duyệt sau khi đánh giá tương thích state. Dùng logs, traces và staging/debug image riêng theo quyền được cấp.

### Lab G — Quyết định dựa trên threat model

Xét ba workload:

| Workload | Yêu cầu đặc biệt | Những gì cần ưu tiên |
|---|---|---|
| Edge collector ARM64, mạng không ổn định | Cold pull ít, hoạt động offline, binary Go và CA cần thiết | Multiarch thật, digest cache, nhỏ vừa đủ, offline update và rollback |
| Python inference API dùng native libraries | NumPy/BLAS/CUDA hoặc libs vendor, performance | ABI/driver/toolchain support, runtime libs, memory và patch; size thứ yếu nếu ảnh hưởng chức năng |
| API Java có tiêu chuẩn tuân thủ | Nhà cung cấp JDK/JRE, crypto, observability agent, TLS | Runtime được hỗ trợ, crypto requirements, scan/patch và diagnostics |

**Bài tập:** Chọn một base/kiến trúc build có điều kiện cho từng workload; ghi rủi ro còn lại, phép kiểm tra và cách phát hành bản vá. Không được trả lời chỉ bằng “chọn image nhỏ nhất”.

## 19. Quy trình quyết định image trong CI/CD

~~~mermaid
flowchart TD
    A["Thu yêu cầu app và threat model"] --> B["Chọn ứng viên base được hỗ trợ"]
    B --> C["Multi-stage build, lock dependencies, pin digest"]
    C --> D["Build cho platforms cần thiết"]
    D --> E["Test chức năng: TLS, DNS, native libs, probes"]
    E --> F{"Test bắt buộc đạt?"}
    F -->|"Không"| B
    F -->|"Có"| G["SBOM + CVE triage + secret scan + provenance"]
    G --> H{"Policy bảo mật đạt?"}
    H -->|"Không"| C
    H -->|"Có"| I["Benchmark size/pull/startup/memory"]
    I --> J["Vận hành: debug, logs, rollback, patch cadence"]
    J --> K{"Đạt SLO/khả năng vận hành?"}
    K -->|"Không"| B
    K -->|"Có"| L["Ký/verify, push registry, rollout canary"]
    L --> M["Theo dõi runtime và cập nhật base digest"]
~~~

### 19.1. Các gate nên có

| Gate | Tín hiệu pass | Tín hiệu fail hoặc cần xem lại |
|---|---|---|
| Artifact provenance | Source/build identity theo chính sách; image digest rõ | Không truy nguyên được builder/source hoặc dùng tag biến động không kiểm soát |
| Runtime dependencies | App chạy trên final image đúng platform, không thiếu lib/CA | Chỉ test ở builder, lỗi ELF/TLS/DNS ở final |
| Non-root/least privilege | Chạy UID non-root, hạn chế cap/mount, logs và data paths đúng | Phải chạy privileged/root hoặc mở rootfs không cần thiết để “sửa lỗi” |
| Scanner và SBOM | Có report cho final image/platform, CVE triage và license policy | Công cụ không nhận diện được packages hoặc báo thiếu dữ liệu mà vẫn đánh dấu “0 CVE” |
| Size/performance | Số đo đạt budget và SLO theo cold/warm conditions | Size giảm nhưng readiness/latency hoặc tải file vượt SLO |
| Operations | Health/readiness, logs/traces, debugging và rollback đã thử | Mất tín hiệu khi sự cố, không thể khôi phục an toàn |
| Patch policy | Có lịch cập nhật base/runtime và digest rollout | Image pin digest nhưng bị bỏ quên không được vá |

### 19.2. Đặt ngưỡng size thế nào cho hợp lý?

Một budget theo loại workload hữu ích hơn ngưỡng 50 MB áp cho tất cả:

- Go static API: budget có thể nhỏ; cần CA/TLS và debug plan.
- Python/JVM API: runtime và libs có thể lớn hơn nhiều; đánh giá theo baseline cùng hệ sinh thái.
- ML/inference: model weights/accelerator libs có thể vượt xa base image; cân nhắc phân phối artifact/model và cache riêng.
- Edge: compressed transfer và hỗ trợ offline có trọng số cao.

Hãy cảnh báo khi image tăng bất thường **so với phiên bản trước**, nhưng không tự fail khi tăng do bản vá bảo mật, thêm CA hoặc dependency runtime hợp lệ. Mức tăng phải có lý do và review.

## 20. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Image nhỏ nhất luôn an toàn nhất.” | Bảo mật còn phụ thuộc CVE còn lại, provenance, quyền runtime và khả năng vá/quan sát. |
| “Alpine nhỏ nên luôn nhanh hơn Debian slim.” | Kết quả phụ thuộc native deps, build time, libc, network/cache và startup. |
| “Không có shell thì kẻ tấn công không làm được gì.” | Process/app vẫn có code, syscall, network và secrets theo quyền được cấp. |
| “Không có package manager thì không có CVE.” | Thư viện/binary vẫn có thể có CVE; scanner có thể thiếu metadata. |
| “Dùng `scratch` là không cần CA.” | HTTPS verification cần trust roots phù hợp nếu app gọi TLS. |
| “Tạo binary tĩnh nghĩa là không cần kiểm tra runtime.” | DNS, TLS, timezone, libc/CGO behavior và data files vẫn phải kiểm thử. |
| “Giảm số layer chắc chắn giảm pull time.” | Layer reuse, compressed bytes, network và cache quan trọng hơn số layer đơn lẻ. |
| “Xóa secret ở layer sau làm secret biến mất khỏi image.” | Bytes có thể còn trong layer trước hoặc metadata/cache. |
| “Docker image ls báo 100 MB nghĩa là pull luôn tải 100 MB.” | Hiển thị size local khác compressed transfer; cache có thể giảm bytes cần tải. |
| “Một image digest dùng chung mọi kiến trúc không cần kiểm tra.” | Digest có thể là OCI index; từng platform manifest khác nhau và cần test/scan tương ứng. |
| “`USER 10001` đồng nghĩa runtime rootless.” | Nó đặt danh tính app; daemon có thể vẫn rootful. |
| “Distroless không debug được nên không thể vận hành.” | Có thể vận hành bằng log/metrics/traces, staging và ephemeral debug image có kiểm soát. |
| “Xóa package database khiến image an toàn hơn.” | Có thể làm scanner giảm coverage mà không loại bỏ thư viện dễ lỗi. |
| “Pin digest đồng nghĩa đã cập nhật bản vá.” | Pin giữ tính nhất quán; phải có quy trình thay digest khi bản vá phát hành. |
| “Build thành công nghĩa là image chạy được.” | Cần test **final image**: deps, CA, DNS, UID, volumes, signal và probes. |
| “Health endpoint 200 chứng minh mọi tích hợp nghiệp vụ tốt.” | Phải test riêng TLS, dependency connectivity và hành vi quan trọng. |
| “Ứng dụng non-root tự chạy trên read-only rootfs.” | Cần phân tách state/temp và mount/permissions đúng. |
| “SBOM của build stage thay thế SBOM runtime.” | Thành phần final được phân phối khác toolchain build; cần xác minh cả hai theo mục đích. |

## 21. Checklist nghiệm thu thiết kế image

- [ ] Đã phân loại yêu cầu chức năng: runtime, ABI, native libs, TLS, DNS, timezone/locale, fonts/assets và platform.
- [ ] Đã so sánh ít nhất hai lựa chọn base được hỗ trợ; có ghi rõ trade-off kích thước, tương thích và vận hành.
- [ ] Base image có nguồn tin cậy, vòng đời hỗ trợ, chính sách update và digest được kiểm soát.
- [ ] Dùng multi-stage khi có toolchain; không mang compiler/test/cache không cần vào runtime.
- [ ] Dùng `.dockerignore` và `COPY` có chọn lọc; không đưa secret, SSH key, local env hoặc file test nhạy cảm vào layers.
- [ ] Build dependencies theo lockfile, có kiểm tra nguồn và hash/provenance khi công cụ hỗ trợ.
- [ ] Không đặt secrets trong `ARG`/`ENV` hoặc Docker history; dùng secret injection/mount và rotation phù hợp.
- [ ] Binary/interpreter và shared libs phù hợp base: glibc/musl, Python wheels, native add-ons, CPU architecture.
- [ ] Final image có CA trust, DNS/locale/timezone và filesystem dữ liệu cần thiết; TLS verification không bị tắt.
- [ ] Entry point là exec form khi phù hợp; process PID 1 xử lý signal và graceful shutdown.
- [ ] App chạy numeric non-root UID/GID nếu có thể, không yêu cầu privileged/capability không cần.
- [ ] Rootfs có thể read-only; state/temp được tách vào volume/tmpfs với quyền chính xác.
- [ ] Có SBOM và scan final runtime image theo platform; phân loại CVE theo risk/patch và kiểm tra license.
- [ ] Signature/provenance được tạo và kiểm tra theo chính sách; registry IAM giới hạn.
- [ ] Cold/warm pull và readiness được đo trên môi trường chuẩn hóa, không chỉ ghi size từ `docker image ls`.
- [ ] Memory/CPU/error rate đã so sánh; image nhỏ hơn không làm vượt SLO.
- [ ] Debug plan, logs, metrics/traces và Kubernetes events đáp ứng incident response khi không có shell.
- [ ] CI có smoke/integration test trên **final image** cho TLS, DNS, volumes, signal, failure cases và platforms.
- [ ] Có quy trình rebuild khi base/language dependency có advisory; digest mới được phê duyệt/rollout và rollback được.
- [ ] Có bằng chứng đo, người phê duyệt và lý do chọn image phù hợp threat model; không tối ưu chỉ theo MB.

## 22. Tổng kết

**Thiết kế image là bài toán tối ưu có ràng buộc, không phải cuộc thi image nhỏ nhất.** Kích thước ảnh hưởng phân phối, cache và một phần bề mặt phần mềm; tương thích quyết định ứng dụng có xử lý đúng ABI, TLS, DNS, native dependencies và platform; khả năng vận hành quyết định đội có thể vá, quan sát, ứng phó và rollback an toàn.

Trong **DEVSECOPS_CONTAINER_SECURITY**, lựa chọn thực tế thường bắt đầu từ **base được hỗ trợ và có nguồn tin cậy**, sử dụng **multi-stage build, dependencies có lock, chỉ mang runtime artifacts cần thiết**, sau đó áp non-root, filesystem/secret policy, tạo SBOM/scan và ký provenance. Chỉ sau khi **test final image và đo cold/warm pull, readiness, memory, các lỗi tích hợp** mới quyết định chuyển sang slim, Alpine, distroless hoặc scratch.

Một image lớn hơn một chút nhưng **dễ vá, tương thích, có log/metrics tốt, chạy non-root và vượt qua kiểm tra bảo mật** có thể giảm rủi ro toàn hệ thống tốt hơn một image cực nhỏ mà thiếu CA, không debug được và thường xuyên lỗi. Hãy luôn hỏi: **“Nhỏ hơn bao nhiêu, theo phép đo nào, đổi lại điều gì, và chúng ta có bằng chứng gì để vận hành an toàn?”**

## Tài liệu tham khảo để đối chiếu khi triển khai

1. [OCI Image Specification](https://github.com/opencontainers/image-spec): manifest, config, layers, index và semantics của image.
2. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): tách build/test/runtime stages.
3. [Docker — Building best practices](https://docs.docker.com/build/building/best-practices/): cache, base images, Dockerfile layout và tối ưu có kiểm soát.
4. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `COPY`, `USER`, `RUN`, `ENTRYPOINT` và các cú pháp build.
5. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): quản lý credential trong BuildKit không sử dụng `ARG`/`ENV`.
6. [Docker — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): image index, buildx và target architectures.
7. [GoogleContainerTools — distroless](https://github.com/GoogleContainerTools/distroless): image runtime tối giản, điều kiện sử dụng và debug variants.
8. [Alpine Linux — About](https://www.alpinelinux.org/about/): nền tảng Alpine và musl libc.
9. [Python Packaging — Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/): wheel/ABI compatibility và platform tags.
10. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, digest, pull policy và registry.
11. [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): quan sát và ephemeral debug container.
12. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, capabilities, seccomp và filesystem.
13. [SPDX Specification](https://spdx.dev/): định dạng chuẩn SBOM và metadata thành phần.
14. [CycloneDX](https://cyclonedx.org/): hệ sinh thái SBOM cho thành phần ứng dụng.
15. [SLSA](https://slsa.dev/): framework bảo vệ supply chain và provenance.
16. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): rủi ro image, registry và runtime trong toàn vòng đời container.

> **Giới hạn áp dụng:** Dockerfile, tag và đường dẫn trong bài là **ví dụ học tập**, không phải tuyên bố phiên bản mới nhất/đã hỗ trợ của một sản phẩm tại ngày triển khai. Trước khi áp production, hãy chọn base/language version hiện được hỗ trợ, pin digest đã kiểm chứng, kiểm tra platform và tính tương thích thực tế, dùng environment/registry được phép, đồng thời có phương án rollout/rollback và giám sát sau phát hành.
