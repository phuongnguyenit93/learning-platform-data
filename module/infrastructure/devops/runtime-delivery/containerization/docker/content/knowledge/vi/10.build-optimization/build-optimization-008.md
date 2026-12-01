# Chọn image nền theo tương thích, khả năng cập nhật và yêu cầu chẩn đoán

Một image nền (base image) được chọn lúc viết Dockerfile sẽ ảnh hưởng trực tiếp đến **ứng dụng có chạy đúng hay không**, **đội vận hành có thể vá lỗ hổng kịp thời không** và **có đủ công cụ để điều tra sự cố không**. Chọn image nhỏ nhất không luôn là cách tối ưu: image có thể thiếu thư viện hệ thống, chứng chỉ CA, dữ liệu múi giờ, shell hoặc công cụ cần thiết; ngược lại, image lớn và nhiều gói không cần thiết khiến quá trình phân phối, cập nhật và quản lý bề mặt tấn công khó hơn.

Bài học thuộc chương **Tối ưu bản dựng** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nội dung kết nối Docker Engine, image và layer, Dockerfile/BuildKit, container, mạng, volume với kỹ năng tối ưu build, kiểm soát tài nguyên, bảo mật chuỗi cung ứng và chẩn đoán lỗi trong triển khai. Trọng tâm là **quy trình ra quyết định có kiểm chứng**, không phải một bảng xếp hạng cố định giữa Debian, Alpine, distroless hay `scratch`.

## 1. Vì sao chọn base image là một quyết định kiến trúc?

Một Dockerfile thường bắt đầu bằng:

```dockerfile
FROM python:3.12-slim
```

`FROM` chọn điểm xuất phát cho stage đang build. Base image cung cấp tập filesystem và metadata ban đầu; các bước `RUN`, `COPY`, `ENV`, `USER`, `ENTRYPOINT` sau đó tạo image cuối. Cùng một chương trình có thể dùng nhiều base image, nhưng **kết quả chưa chắc tương đương**.

Ví dụ một Python service dùng thư viện cần native extension: với image dựa trên Debian/glibc, trình quản lý gói có thể tìm được wheel tương thích `manylinux`; với image Alpine/musl, có thể cần wheel `musllinux` hoặc phải biên dịch từ source. Một chương trình Go biên dịch tĩnh có thể chạy trên image `scratch`, nhưng nếu cần CA certificates, timezone database hoặc gọi chương trình ngoài, image đó có thể thiếu những thành phần thiết yếu.

Bốn câu hỏi phải trả lời trước khi chọn:

1. **Tương thích:** binary, runtime và dependency có hoạt động chính xác trên OS/architecture/libc và filesystem của base không?
2. **Khả năng duy trì:** nguồn image có được cập nhật, cung cấp bản vá, phát hành digest/tag và thông tin hỗ trợ phù hợp không?
3. **Khả năng quan sát/chẩn đoán:** có thể điều tra lỗi tiến trình, DNS, TLS, mạng, filesystem và quyền ngay cả khi image tối giản không có shell không?
4. **Hiệu quả và rủi ro:** kích thước tải xuống, cache, tốc độ build, tài nguyên khi chạy, số package và bằng chứng chuỗi cung ứng có phù hợp mục tiêu không?

```mermaid
flowchart TD
    A["Ứng dụng và yêu cầu vận hành"] --> B{"Có native dependency hoặc phụ thuộc OS?"}
    B -->|Có| C["Chọn runtime / libc / package tương thích"]
    B -->|Không hoặc đã kiểm chứng| D["Xét image tối giản"]
    C --> E["Đánh giá lịch vá và nguồn cung ứng"]
    D --> E
    E --> F["Thiết kế phương án log, healthcheck, debug"]
    F --> G["Build và chạy kiểm thử thực tế"]
    G --> H{"Đạt tiêu chí đo được?"}
    H -->|Chưa| I["Điều chỉnh base, dependency hoặc quy trình"]
    I --> E
    H -->|Đạt| J["Pin artifact, triển khai và theo dõi cập nhật"]
```

**Nguyên tắc:** image nền tốt nhất là image **đáp ứng yêu cầu với tổng chi phí vận hành và rủi ro chấp nhận được**, không chỉ là image có cột `SIZE` thấp nhất.

## 2. Phân loại những nhóm base image thường gặp

| Nhóm | Đặc điểm nổi bật | Điểm mạnh | Điểm cần đánh giá |
| --- | --- | --- | --- |
| **General-purpose distro** (Debian, Ubuntu, UBI và tương tự) | Có hệ sinh thái gói và runtime hệ điều hành tương đối đầy đủ | Dễ cài thư viện, quen thuộc khi điều tra lỗi | Nhiều package, kích thước và chính sách bảo trì cần quản lý |
| **Biến thể `slim`/minimal** | Giảm bớt package khỏi distro thông dụng | Giữ hệ libc/ABI quen thuộc, cân bằng kích thước và khả năng debug | Không bảo đảm sẵn mọi tiện ích, locale hoặc thư viện |
| **Alpine-based** | Hệ thống nhỏ, thường dùng musl libc và BusyBox | Nền nhỏ, package manager gọn | Tương thích native binary/wheel, DNS và thư viện phải kiểm thử |
| **Distroless/chiseled runtime** | Chỉ giữ những thành phần cần chạy ứng dụng; thường không có shell/package manager | Ít công cụ không cần thiết trong runtime | Debug trực tiếp khó; CA, timezone, dynamic libraries, user cần kiểm chứng |
| **`scratch`** | Image rỗng, không có filesystem nền | Hợp cho binary tự chứa có đủ dependency | Không shell, không gói, thường phải tự cung cấp CA/data/file cần thiết |
| **Vendor/hardened runtime** | Do nhà cung cấp duy trì với một phạm vi hỗ trợ/chính sách cụ thể | Có thể có quy trình vá, ký, hỗ trợ và báo cáo bảo mật rõ ràng | Cần kiểm chứng hợp đồng, phiên bản, chi phí, nguồn và tính tương thích |

Các nhóm **không tạo thành một thang an toàn tuyệt đối**. Image có nhiều package chưa chắc không an toàn; image thiếu shell cũng không tự ngăn được mọi cuộc tấn công. Cần xem quyền runtime, package thực tế, tốc độ cung cấp bản vá, nguồn build, chữ ký/chứng thực và cách triển khai.

### Một số tên tham chiếu minh họa

```dockerfile
FROM python:3.12-slim
```

```dockerfile
FROM python:3.12-alpine
```

```dockerfile
FROM scratch
```

Hai tag Python chỉ để minh họa các dòng image khác nhau; **tag có thể dịch chuyển theo thời gian** và tập package cụ thể phụ thuộc phiên bản. `scratch` không được pull như một distro bình thường; nó biểu thị stage không có filesystem nền. Với distroless/chiseled, phải chọn đúng repository, runtime và phiên bản thực sự tồn tại, sau đó kiểm tra tài liệu nhà cung cấp.

## 3. Tương thích: hệ điều hành, kiến trúc, libc và native dependency

### 3.1. Linux/Windows và architecture không thể thay thế tùy ý

Image có thông tin nền tảng như `os`, `architecture` và đôi khi `variant`. Một image Linux `amd64` không mặc nhiên chạy được như image Linux `arm64` hoặc Windows. Docker Desktop có lớp hỗ trợ Linux VM, và một số builder/runtime có thể dùng emulation cho kiến trúc khác, nhưng emulation có giới hạn về tốc độ và tương thích.

Kiểm tra image đã có trên Engine:

```bash
docker image inspect --format \
  'os={{.Os}} arch={{.Architecture}} variant={{.Variant}}' \
  python:3.12-slim
```

Nếu cần xác minh khả năng hỗ trợ đa nền tảng của một tag trên registry, có thể dùng công cụ được cài đặt, ví dụ:

```bash
docker buildx imagetools inspect python:3.12-slim
```

`buildx imagetools inspect` đọc thông tin registry; `docker image inspect` thường mô tả image nền tảng cụ thể đang có tại Engine. Không coi một tag hỗ trợ nhiều platform là bằng chứng binary ứng dụng của bạn chạy đúng trên tất cả các platform đó.

### 3.2. glibc, musl và ABI

Nhiều distro như Debian/Ubuntu dùng **glibc**, còn Alpine sử dụng **musl libc**. Hai libc có những khác biệt về ABI, thư viện động và một số hành vi hệ thống. Điều này đáng chú ý với:

- Python packages có native modules (ví dụ phần mở rộng C/C++).
- Node.js native add-ons.
- Binary C/C++ biên dịch sẵn, thư viện database/SSL hoặc driver.
- Java khi dùng JNI, thư viện native hay font/rendering của hệ điều hành.
- Go khi bật cgo hoặc gọi thư viện C.

Các Python wheels `manylinux` và `musllinux` được xây cho những mục tiêu tương thích khác nhau. Nếu dependency không có wheel phù hợp với Alpine, `pip` có thể phải **build từ source**, cần compiler/headers và tăng thời gian, độ phức tạp hoặc lỗi build. Không khẳng định mọi Python package đều lỗi trên Alpine: nhiều package pure-Python và nhiều wheel musllinux hoạt động bình thường.

Ví dụ một lỗi kiểu loader:

```text
exec /app/server: no such file or directory
```

Khi file `/app/server` **thực sự tồn tại**, thông báo có thể do ELF interpreter (dynamic loader) mà binary yêu cầu không có trong image, chứ không hẳn do đường dẫn chính file bị sai. Cần kiểm tra kiến trúc, dynamic linking và các shared libraries thay vì chỉ thêm quyền thực thi.

### 3.3. Runtime và dữ liệu hệ thống ngoài libc

Ngoài libc, chương trình có thể cần:

| Thành phần | Ứng dụng thường phụ thuộc | Triệu chứng nếu thiếu |
| --- | --- | --- |
| **CA certificate bundle** | HTTPS client, kết nối TLS tới API/database | `certificate verify failed`, `x509: certificate signed by unknown authority` |
| **Timezone data** | Hiển thị giờ theo khu vực, tác vụ lịch | Sai offset hoặc không tìm thấy timezone |
| **Locale/ICU** | Sắp xếp chuỗi, định dạng ngày/số, Unicode | Khác kết quả giữa môi trường |
| **Dynamic loader / shared libs** | Binary liên kết động, native extension | Binary không chạy, lỗi missing library |
| **Font/graphics libraries** | Xuất PDF/ảnh, xử lý văn bản | Thiếu font, lỗi render, khác layout |
| **`/etc/passwd`, UID/GID phù hợp** | Các API tra cứu user, ownership và quyền file | Không tìm được user hoặc lỗi permission |
| **Shell và công cụ phụ trợ** | Entrypoint dạng shell, script, subprocess | `sh: not found`, không có `curl`, `ps`, `tar` |
| **Writable path** | File tạm, cache ứng dụng, PID file | `Read-only file system`, `Permission denied` |

Hãy kiểm tra những thứ ứng dụng thực sự cần. Một API đơn giản không cần font nhưng một service render báo cáo có thể bắt buộc phải có. `scratch` và nhiều distroless image không có mặc định tất cả thành phần trong bảng; một số runtime tối giản vẫn đóng gói CA bundle, timezone hoặc user metadata. **Không suy đoán từ nhãn “minimal”**; cần inspect image và thử chức năng.

## 4. Khả năng cập nhật: từ tag đến chính sách vá lỗi

Một base image phù hợp hôm nay có thể không còn phù hợp sau một vài tháng nếu mất hỗ trợ hoặc không có bản vá cho dependency quan trọng.

### 4.1. Đánh giá nguồn và vòng đời hỗ trợ

Trước khi chấp nhận một base image cho production, cần biết:

1. **Ai phát hành và duy trì?** Dự án upstream, tổ chức, vendor hay một repository không rõ chủ sở hữu?
2. **Có lịch bảo trì và tuyên bố hỗ trợ?** OS distro, language runtime, major/minor version có còn được hỗ trợ?
3. **Bản vá bảo mật được tích hợp thế nào?** Có rebuild image khi base package đổi không; có release notes/advisory?
4. **Có những kiến trúc nào?** Nền tảng triển khai có được hỗ trợ chính thức?
5. **Có kênh thông tin về lỗ hổng?** Scanner, SBOM, security advisories, nguồn dữ liệu package.
6. **Có bằng chứng artifact?** Digest, chữ ký, provenance/attestation nếu yêu cầu.

Một image “có ngày cập nhật mới” không đủ chứng minh nó đã nhận tất cả bản vá cần thiết. Ngược lại, một CVE được scanner liệt kê chưa tự chứng minh ứng dụng khai thác được; cần xác định bản package, phạm vi ảnh hưởng, bản vá sẵn có và điều kiện khai thác.

### 4.2. Tag dễ dùng nhưng có thể thay đổi

```dockerfile
FROM python:3.12-slim
```

Tag này tiện cho việc nhận bản cập nhật nhưng có thể được trỏ tới một image mới trong tương lai. Hai lần build cùng Dockerfile ở thời điểm khác nhau có thể dùng base khác nhau nếu builder lấy lại tag.

Để kiểm soát artifact, một pipeline có thể pin theo digest:

```dockerfile
# Digest dưới đây là placeholder; phải thay bằng giá trị xác minh từ registry.
FROM python:3.12-slim@sha256:<digest-da-xac-minh>
```

Digest bảo đảm tham chiếu đến một nội dung image/manifest hoặc index cụ thể, tùy artifact, nhưng **không bảo đảm nội dung đó an toàn**. Việc pin quá lâu cũng có mặt trái: không tự nhận bản vá khi upstream phát hành image mới.

**Chiến lược tốt:** pin để build ổn định **và** chủ động cập nhật digest theo lịch/rủi ro, build lại, quét/kiểm thử và phát hành artifact mới. Cách cập nhật phải phù hợp với yêu cầu availability và phạm vi thử nghiệm.

### 4.3. Kéo tag mới chưa chắc áp dụng khi build

Build cache, lựa chọn builder và chính sách pull có thể khiến bản dựng tiếp tục dùng dữ liệu đã lưu. Để yêu cầu builder kiểm tra image nền mới hơn:

```bash
docker build --pull -t service:candidate .
```

`--pull` yêu cầu cố gắng lấy phiên bản mới hơn của image được tham chiếu; không bảo đảm mọi dependency bên trong image đã được vá. `--no-cache` có thể làm builder chạy lại bước build nhưng cũng **không phải một bản vá bảo mật**. Khi muốn cập nhật, cần kết hợp cập nhật tham chiếu base, dependency và quy trình phát hành, không chỉ xóa cache.

### 4.4. Rebuild image cuối là một phần của vá lỗi

Nếu base image chứa bản sửa, container đang chạy từ **image cũ** không tự đổi chỉ vì upstream đã push base mới.

```mermaid
sequenceDiagram
    participant Up as Nhà cung cấp base
    participant CI as CI / BuildKit
    participant Reg as Registry
    participant Prod as Runtime
    Up->>Reg: Phát hành base image có bản vá
    CI->>Reg: Pull hoặc cập nhật digest base
    CI->>CI: Build lại + kiểm thử + scan
    CI->>Reg: Push image ứng dụng mới
    Prod->>Reg: Kéo image đã duyệt
    Prod->>Prod: Tạo lại container
```

`docker restart` container cũ không nạp lại image mới. Với Compose có thể dùng quy trình `docker compose pull`/`docker compose up -d` hoặc `docker compose up -d --build` tùy service được build hay pull; việc áp dụng image/config mới phải được xác nhận bằng image ID/digest và container ID thực tế.

## 5. Khả năng chẩn đoán: có shell hay không chỉ là một phần

Khi dịch vụ gặp lỗi, đội vận hành thường dùng:

```bash
docker logs CONTAINER
docker inspect CONTAINER
docker top CONTAINER
docker stats CONTAINER
docker exec -it CONTAINER sh
```

Ba lệnh `logs`, `inspect`, `top` không yêu cầu phải có shell trong image. `docker exec ... sh` chỉ dùng được nếu container đang chạy và thực sự có binary `sh`.

Một số image như distroless, chiseled hoặc `scratch` cố tình **không chứa shell hoặc package manager**. Đây có thể là lợi thế giảm thành phần runtime, nhưng đồng thời thay đổi quy trình điều tra.

| Nhu cầu | Image có shell/công cụ | Image tối giản không shell |
| --- | --- | --- |
| Đọc log ứng dụng | `docker logs`, telemetry | Tương tự, ưu tiên stdout/stderr |
| Xem tiến trình | `ps` qua exec, `docker top` | `docker top` từ Engine |
| Xem cấu hình/runtime | `cat`, `env` qua exec, `docker inspect` | `docker inspect`, log cấu hình an toàn, endpoint diagnostic |
| Kiểm tra DNS/TLS | `getent`, `nslookup`, `curl` nếu có | Container debug riêng, công cụ mạng được phê duyệt, log ứng dụng |
| Xem file trong container | Shell + lệnh đọc | `docker cp` cho file được phép, inspect mounts hoặc công cụ debug hỗ trợ |
| Điều tra lỗi native | `ldd`/tools nếu có | Phân tích trong stage debug riêng có cùng môi trường ABI |
| Cài nhanh công cụ | Có thể dùng package manager nhưng dễ gây drift | Không cài runtime trực tiếp; dùng image debug đã chuẩn bị |

**Không cần và không nên bắt mọi production image phải có Bash.** Điều quan trọng là có **phương án quan sát thay thế** đã thử nghiệm trước khi sự cố xảy ra.

### 5.1. Tách runtime image khỏi debug image

Một phương án hiệu quả là giữ runtime image nhỏ, tạo **debug stage/image riêng** có công cụ để phân tích cùng ứng dụng và ABI.

```dockerfile
# Ví dụ cấu trúc minh họa; các bước build thật phải có chương trình phù hợp.
FROM debian:bookworm-slim AS debug
RUN apt-get update \
    && apt-get install -y --no-install-recommends procps ca-certificates \
    && rm -rf /var/lib/apt/lists/*

FROM debian:bookworm-slim AS runtime
COPY --from=debug /etc/ssl/certs /etc/ssl/certs
# COPY thêm binary ứng dụng sau khi đã build phù hợp
```

Đoạn Dockerfile chỉ minh họa **phân tách stage**, chưa phải một image ứng dụng chạy được; package và CA trong stage cuối phải được chọn theo yêu cầu thật. Với multi-stage build, chỉ những file được `COPY --from` mới đi sang stage đích; không tự chuyển toàn bộ tiện ích debug.

Nếu cần debug một container đang chạy, không mặc định gắn image debug vào host network, PID namespace hoặc volume production. Chia sẻ namespace có thể mở quyền quan sát nhạy cảm, phải được phê duyệt và kiểm soát.

### 5.2. Các kênh chẩn đoán ít phụ thuộc image

- **Logs/metrics/tracing:** xuất ra stdout/stderr và hệ thống quan sát tập trung; tránh in secret.
- **Healthcheck/readiness:** có tiêu chí sức khỏe rõ ràng; healthcheck phải dùng lệnh thực sự có trong image nếu chạy trong container.
- **Docker inspect và events:** tra trạng thái, cấu hình, image ID, mounts, network, OOM.
- **Container debug riêng:** chạy ở cùng network khi được phép để kiểm tra DNS/cổng, nhưng không mặc định thấy cùng filesystem hoặc PID.
- **Tooling của nền tảng:** một số bản Docker có công cụ debug bổ sung; khả năng sử dụng phụ thuộc phiên bản và quyền.
- **Staging với cùng ABI:** lặp lại lỗi bằng image/cấu hình tương đương có công cụ debug, tránh sửa tay production.

Nếu chỉ có một image không shell và không có log, telemetry hoặc quy trình debug, chi phí xử lý sự cố có thể cao hơn lợi ích vài megabyte tiết kiệm được.

## 6. Kích thước image và tài nguyên: tối ưu cái gì?

Những con số dễ nhầm:

| Chỉ số | Ý nghĩa | Không suy luận |
| --- | --- | --- |
| **Kích thước image** | Tổng kích thước mà công cụ hiển thị theo mô hình image/store | Không bằng chính xác dữ liệu truyền qua mạng |
| **Layer blob nén** | Dữ liệu phân phối từ registry, có thể chia sẻ với image khác | Không bằng tổng dung lượng sau unpack |
| **Shared layers/cache** | Nội dung dùng lại giữa nhiều image/build | Không thể cộng thẳng size các image để tính đĩa |
| **Thời gian build** | Tác động của package install, native compile, cache | Base nhỏ chưa chắc build nhanh |
| **Thời gian pull/khởi động** | Phụ thuộc mạng, I/O, cache, startup app | Không chỉ phụ thuộc số MB của base |
| **CPU/RAM runtime** | Tải thực tế của ứng dụng và dependency | Không đo được chỉ từ size image |

Ví dụ Alpine có thể ít dữ liệu nền hơn Debian slim, nhưng phải cài compiler, headers và biên dịch native dependency có thể làm **thời gian build và độ phức tạp CI cao hơn**. Ngược lại, Debian slim có thể lớn hơn nhưng lấy dependency qua binary package/wheel có sẵn và cho kết quả ổn định hơn.

Dùng `docker image ls`, `docker image inspect` và `docker system df -v` để có một phần góc nhìn về kích thước. Benchmark phải giữ tương đương **mã ứng dụng, dependency, nền tảng, cache và điều kiện mạng**. Kiểm tra riêng dung lượng image cuối, thời gian build sạch, build lặp, pull và mức sử dụng CPU/RAM.

Một image nhỏ hơn không trực tiếp làm giảm giới hạn cgroup. Các giới hạn như CPU và memory thuộc cấu hình container/runtime, không phải chỉ số suy ra từ base image.

## 7. Ma trận lựa chọn theo workload

Bảng dưới đây là **điểm bắt đầu đánh giá**, không phải quy tắc bắt buộc:

| Workload | Base nên thử đầu tiên | Vì sao | Điều kiện đổi lựa chọn |
| --- | --- | --- | --- |
| Python API có native packages | Python dựa trên distro `slim` | Thường thuận lợi cho glibc/manylinux, chẩn đoán tương đối dễ | Alpine nếu tất cả dependency có wheel/build phù hợp; distroless sau khi đã kiểm chứng |
| Node.js với native add-ons | Runtime Node glibc/slim được hỗ trợ | Giảm rủi ro mismatch native module | Alpine nếu kiểm thử ABI, binary và runtime đủ |
| Java service | JRE/runtime tối giản tương thích bản JDK | Thường chỉ cần runtime ở image cuối | Distroless/chiseled khi font, CA, timezone, JNI đã được kiểm chứng |
| Go binary thuần, `CGO_ENABLED=0` | Runtime minimal hoặc `scratch` | Có thể ít dependency hệ điều hành | Dùng runtime đầy đủ hơn nếu cần CA/zoneinfo/external executables |
| C/C++ binary liên kết động | Distro/runtime cùng libc và thư viện cần thiết | Tránh lỗi loader/ABI | Base tối giản nếu tập thư viện đã được lập danh mục và đóng gói |
| Công cụ phục vụ troubleshooting | Distro có toolchain debug | Linh hoạt khi điều tra | Dùng riêng image debug, không đưa mọi công cụ vào production |
| Hệ thống cần hỗ trợ vendor/compliance | Base có chính sách hỗ trợ rõ ràng | Có advisory, lifecycle, provenance và trách nhiệm hỗ trợ | Chỉ đổi sau khi đánh giá yêu cầu pháp lý/chính sách và tính tương thích |

Các image thực tế có nhiều biến thể và không có một tiêu chí duy nhất phân biệt “phù hợp Python/Java/Go”. **Hãy dùng dependency graph và thử nghiệm ứng dụng cụ thể** thay vì lựa chọn từ logo hệ điều hành.

### Một quy trình ra quyết định có thể lặp lại

1. Liệt kê dependency runtime: interpreter, native libraries, certificates, timezone, fonts, locales, shell/subprocess, quyền ghi.
2. Xác định OS/architecture đích, libc và security constraints.
3. Chọn **ít nhất hai ứng viên hợp lý** (ví dụ `slim` và Alpine).
4. Kiểm tra chính sách cập nhật, hỗ trợ và nguồn artifact của từng ứng viên.
5. Build/cài dependency và chạy test trên chính base đó; ghi lỗi nếu có.
6. Đánh giá debug workflow trong trạng thái **ứng dụng không healthy**.
7. Đo thời gian build/pull, kích thước, startup, CPU/RAM, kết quả scan và lỗi tương thích.
8. Chọn base theo các ngưỡng đã được nhóm thống nhất, ghi lại lý do và cơ chế xem xét lại.

## 8. Thực hành: so sánh Debian slim và Alpine với cùng Python service

Bài tập dùng Python **standard library** để hai image có thể chạy mà không cần cài package từ `pip`. Mục tiêu là đánh giá khác biệt của base một cách có hệ thống, không cố chứng minh rằng một nền tảng luôn tốt hơn nền tảng kia.

**Điều kiện:** Docker Engine/Docker Desktop chạy Linux containers, Docker CLI có quyền build và tải được `python:3.12-slim` cùng `python:3.12-alpine`. Tạo thư mục riêng `base-image-lab/`. Nếu cổng hoặc tên container đã được sử dụng, chọn tên/cổng khác; không xóa container không thuộc bài tập.

### Bước 1 — Tạo ứng dụng `app.py`

```python
import json
import os
import platform
import ssl
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/healthz":
            self.send_error(404)
            return

        payload = {
            "ok": True,
            "python": sys.version.split()[0],
            "system": platform.system(),
            "machine": platform.machine(),
            "libc": platform.libc_ver(),
            "openssl": ssl.OPENSSL_VERSION,
            "uid": os.getuid(),
        }
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


print("Starting app on port 8080", flush=True)
HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Endpoint `/healthz` xuất ra một số thông tin runtime để so sánh. `platform.libc_ver()` **không phải phép kiểm định ABI đầy đủ**; giá trị có thể không nhận diện musl trên Alpine. Chỉ dùng trong bài thực hành để quan sát, không dùng làm giải pháp inventory hoặc healthcheck production. Trong production, không nên công khai quá nhiều chi tiết runtime ra endpoint mà khách hàng truy cập được.

### Bước 2 — Tạo hai Dockerfile

Tệp `Dockerfile.slim`:

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py ./app.py

ENV PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
USER 65532:65532

CMD ["python", "-u", "/app/app.py"]
```

Tệp `Dockerfile.alpine`:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py ./app.py

ENV PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
USER 65532:65532

CMD ["python", "-u", "/app/app.py"]
```

Hai Dockerfile giống nhau ngoại trừ `FROM`. UID/GID số giúp không cần tạo user có tên trong image, nhưng ứng dụng chỉ được đọc/ghi những đường dẫn được cấp quyền; nếu cần ghi vào `/app`, phải điều chỉnh quyền một cách có chủ đích thay vì chạy root.

Tạo `.dockerignore`:

```dockerignore
.git
.venv
__pycache__
*.pyc
*.log
.env
.env.*
```

### Bước 3 — Build cùng build context

Từ thư mục `base-image-lab/`:

```bash
docker build --pull \
  -f Dockerfile.slim \
  -t base-lab:slim .

docker build --pull \
  -f Dockerfile.alpine \
  -t base-lab:alpine .
```

`--pull` giúp yêu cầu kiểm tra base mới, nhưng không pin artifact. Để so sánh tái lập nghiêm túc, thay các tag bằng digest đã xác minh và giữ ổn định platform cùng builder.

### Bước 4 — Kiểm tra cấu hình, image và lịch sử

```bash
docker image ls base-lab

docker image inspect --format \
  'id={{.Id}} os={{.Os}} arch={{.Architecture}} size={{.Size}} user={{.Config.User}}' \
  base-lab:slim

docker image inspect --format \
  'id={{.Id}} os={{.Os}} arch={{.Architecture}} size={{.Size}} user={{.Config.User}}' \
  base-lab:alpine

docker image history base-lab:slim
docker image history base-lab:alpine
```

Ghi lại kích thước, ID và các bước image history. Trường `Size` là số byte Docker Engine biểu diễn, không đồng nghĩa dung lượng truyền/pull qua registry. Các bản base khác thời điểm có thể ảnh hưởng kết quả.

### Bước 5 — Khởi chạy hai container

```bash
docker run -d --rm \
  --name base-lab-slim \
  -p 127.0.0.1:18081:8080 \
  base-lab:slim

docker run -d --rm \
  --name base-lab-alpine \
  -p 127.0.0.1:18082:8080 \
  base-lab:alpine
```

Với Engine cục bộ, thử hai endpoint:

```bash
curl http://127.0.0.1:18081/healthz
curl http://127.0.0.1:18082/healthz
```

Nếu CLI đang kết nối daemon từ xa, cổng publish nằm trên **host của Engine**, không tự xuất hiện trên laptop. Có thể dùng Docker CLI kiểm tra log/exec mà không publish cổng nếu điều kiện mạng không cho phép.

Kiểm tra ngữ cảnh bên trong từng container:

```bash
docker exec base-lab-slim id
docker exec base-lab-alpine id

docker exec base-lab-slim cat /etc/os-release
docker exec base-lab-alpine cat /etc/os-release

docker logs base-lab-slim
docker logs base-lab-alpine
```

Kết quả mong đợi: cả hai cung cấp `/healthz` và chạy với UID 65532. Hệ điều hành nền khác nhau; giá trị `libc` do hàm Python trả về không phải bằng chứng duy nhất về hệ thư viện. Mặc dù cả hai base ở ví dụ có shell và tiện ích cơ bản, **đừng mặc định image tối giản khác cũng có**.

### Bước 6 — Đo và ghi lại kết quả

Dùng bảng thực nghiệm:

| Tiêu chí | `base-lab:slim` | `base-lab:alpine` |
| --- | --- | --- |
| Build thành công? | Ghi thực tế | Ghi thực tế |
| `/healthz` phản hồi 200? | Ghi thực tế | Ghi thực tế |
| OS/architecture | Ghi thực tế | Ghi thực tế |
| Kích thước theo `image inspect` | Ghi bytes thực tế | Ghi bytes thực tế |
| UID/GID runtime | Ghi thực tế | Ghi thực tế |
| Cơ chế debug có sẵn | Ghi công cụ đã kiểm tra | Ghi công cụ đã kiểm tra |
| Native dependency test bổ sung | Ghi kết quả nếu có | Ghi kết quả nếu có |
| Bản vá/quy trình cập nhật | Ghi nguồn đã xác minh | Ghi nguồn đã xác minh |
| Kết quả scan image | Ghi scanner/advisory và ngày | Ghi scanner/advisory và ngày |

Có thể quan sát snapshot sử dụng tài nguyên:

```bash
docker stats --no-stream base-lab-slim base-lab-alpine
```

Kết quả đo ở một thời điểm không đủ cho benchmark performance. Nếu ứng dụng có CPU-intensive workload hoặc native library thật, hãy chạy bài kiểm thử tải và dependency đặc thù; ví dụ standard-library này không đủ chứng minh tương thích toàn bộ stack sản phẩm.

### Bước 7 — Dọn dẹp

```bash
docker stop base-lab-slim base-lab-alpine
docker image rm base-lab:slim base-lab:alpine
```

Hai container có `--rm` sẽ được xóa sau khi kết thúc theo cơ chế thông thường. Chỉ xóa các image do bài tập tạo ra, không xóa cache/image được workload khác sử dụng.

## 9. Multi-stage build: giảm thành phần runtime mà vẫn build thuận tiện

Khi ứng dụng cần compiler, package manager hoặc công cụ debug để build, không nhất thiết đưa chúng vào **image cuối**. Multi-stage build cho phép dùng một stage có toolchain và một stage runtime nhỏ hơn.

Ví dụ Go minh họa:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.24-alpine AS build

WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -o /out/server ./cmd/server

FROM scratch AS runtime
COPY --from=build /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

Ví dụ giả định repository có chương trình Go ở `./cmd/server` và có thể build không dùng cgo. Tùy module Go, cần bước download dependency và cấu trúc Dockerfile/cache hợp lý hơn. Image `scratch` không có shell, CA bundle, timezone data hoặc các dynamic libraries mặc định; nếu chương trình HTTPS outbound cần CA, cần đưa vào đúng CA bundle từ nguồn đáng tin hoặc chọn base runtime đã cung cấp thành phần đó.

Không dùng ví dụ `scratch` cho mọi Go program: binary sử dụng cgo, gọi thư viện hệ điều hành hoặc phụ thuộc lệnh bên ngoài có thể cần runtime khác. Phải kiểm tra architecture và dynamic linking; bản build thành công **không chứng minh** binary có thể chạy trong filesystem rỗng.

Tương tự với Java/Node/Python, multi-stage có thể tách phần build assets/toolchain khỏi runtime, nhưng runtime cuối vẫn phải chứa **đúng interpreter/JRE, native libraries và dữ liệu hệ thống cần thiết**.

### So sánh multi-stage với cài công cụ rồi xóa

Nếu cài compiler và gói build trong một layer rồi xóa ở layer sau, nội dung có thể vẫn nằm trong các blob layer trước. Multi-stage chỉ sao chép **artifact được chọn** sang stage cuối, giảm nguy cơ mang toàn bộ toolchain sang runtime. Tuy nhiên, secrets trong build log/cache/layer của stage trước vẫn phải được bảo vệ bằng cơ chế BuildKit phù hợp; multi-stage không phải cơ chế xóa mọi dấu vết.

## 10. Bảo mật chuỗi cung ứng: kích thước nhỏ không tương đương an toàn

Quyết định base image cũng là quyết định **tin cậy một chuỗi nguồn cung ứng**. Một image có ít package có thể tạo ít đầu vào cần bảo trì, nhưng độ an toàn không được xác định bằng số package duy nhất.

### Các kiểm soát cần đi cùng lựa chọn base

- **Nguồn phát hành:** registry, repository và nhà duy trì được phê duyệt.
- **Digest và platform:** ghi chính xác manifest/index digest cùng OS/architecture.
- **Chữ ký và provenance:** xác minh nguồn artifact, danh tính builder và quy trình build theo chính sách.
- **SBOM:** lập danh sách thành phần và dependency để truy vết ảnh hưởng khi có lỗ hổng.
- **Vulnerability scan:** quét image cuối và đánh giá CVE theo mức độ ảnh hưởng, fix availability, exception và thời gian xử lý.
- **Cập nhật chủ động:** theo dõi advisory, sửa Dockerfile/dependency, rebuild và tạo lại container.
- **Runtime hardening:** chạy user không root, giới hạn capability, filesystem readonly khi phù hợp, hạn chế network và cgroup.
- **Secret hygiene:** không `COPY` hoặc đưa credential vào `ARG`, `ENV`, `LABEL`; dùng BuildKit secrets khi cần.

Scanner có thể khác nhau về database, nhận diện package và cách diễn giải bản vá backport của distro. Không chỉ so sánh **số lượng CVE thô** giữa các base rồi kết luận base có ít CVE nhất luôn tốt nhất. Cần xem lỗ hổng có ảnh hưởng thực tế, có bản vá hay không, đường cập nhật, mức nghiêm trọng và khả năng khai thác.

### Kiểm tra bằng công cụ

Một số môi trường có Docker Scout hoặc scanner khác:

```bash
# Chỉ thực hiện nếu Docker Scout có sẵn và được tổ chức cho phép.
docker scout cves base-lab:slim
docker scout cves base-lab:alpine
```

Nếu không có tiện ích này, sử dụng scanner được phê duyệt tại CI hoặc registry. Lệnh quét **không tự vá image** và không thay kiểm thử ứng dụng. Những dữ liệu scan quan trọng cần được ghi thời điểm/phiên bản database và liên kết tới digest artifact.

## 11. Chẩn đoán các lỗi đặc trưng khi chọn sai image nền

| Triệu chứng | Khả năng nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| `exec ... no such file or directory` dù binary tồn tại | Thiếu ELF interpreter hoặc sai kiến trúc | Xem `file`/`readelf` ở môi trường debug phù hợp, image platform và loader |
| `error while loading shared libraries` | Thiếu thư viện động trong runtime | Liệt kê library dependencies và đồng bộ ABI |
| `pip` phải compile native package trên Alpine | Thiếu wheel musllinux phù hợp | Kiểm tra wheel availability, compiler headers, thử base glibc/slim |
| TLS certificate verify thất bại | Thiếu hoặc lỗi CA bundle/chain, clock | Kiểm tra CA, trust store, thời gian và endpoint |
| Timezone không được nhận diện | Thiếu zoneinfo hoặc cấu hình timezone | Kiểm tra tzdata, nhu cầu timezone của ứng dụng |
| PDF/render text sai | Font/locale/ICU không đầy đủ | Kiểm tra fonts, locale và render regression tests |
| `docker exec ... sh` thất bại | Image distroless/scratch không có shell | Dùng Engine logs/inspect/top hoặc debug image riêng |
| `RUN apt-get ...` không có lệnh | Base Alpine dùng `apk`, runtime minimal có thể không có package manager | Nhận diện distro trước khi viết bước install |
| Một image chạy trên x86 nhưng lỗi trên ARM | Thiếu manifest/binary thích hợp hoặc có native dependency | Kiểm tra multi-platform manifest và test từng platform |
| Dùng image tag cũ, scanner còn báo CVE | Chưa cập nhật base digest/dependency/rebuild | Kiểm tra nguồn advisory, tag digest và pipeline |
| Image nhỏ nhưng CI build rất chậm | Native build, cache miss, tải dependency, emulation | Đo từng bước build, giữ cache, chọn base phù hợp |
| Container restart liên tục sau đổi base | CMD/entrypoint, permission, thiếu file hoặc native lib | `docker inspect`, `docker logs`, `docker top`, exit code và kiểm thử |
| Ứng dụng không ghi được `/tmp` hoặc `/app` | UID không đủ quyền hoặc root filesystem read-only | Kiểm tra quyền thư mục, user, mount và nơi lưu trạng thái |
| Image mới không xuất hiện ở service đang chạy | Container cũ chưa được recreate | So sánh image ID/digest, triển khai container mới theo quy trình |

### Ví dụ tình huống: từ Alpine về slim

Một API Python đang chạy trên base slim. Nhóm chuyển sang Alpine vì quan sát image nền nhỏ hơn, nhưng pipeline phát hiện một extension thiếu wheel phù hợp và phải compile nhiều phút. Ở staging, ứng dụng lại thất bại do phụ thuộc native library.

Cách xử lý không phải khẳng định “Alpine không dùng được”, mà là: kiểm tra ABI/wheel, các package hệ thống, thời gian build và lỗi runtime. Nếu chi phí chuyển đổi không phù hợp, giữ base slim có thể là lựa chọn tối ưu tổng thể. Nếu dependency hỗ trợ musllinux đầy đủ và test vượt qua các yêu cầu, Alpine vẫn có thể phù hợp.

### Ví dụ tình huống: từ slim sang distroless

Một đội chuyển runtime image sang biến thể distroless để giảm công cụ không cần thiết. Deployment chạy ổn cho đến khi có lỗi DNS và nhóm không thể `docker exec ... sh`.

Cách xử lý là chuẩn bị trước logs, telemetry, health endpoints an toàn, Docker inspect, debug stage hoặc container debug được cấp quyền. **Không nhất thiết đưa Bash trở lại image production**, nhưng cần bảo đảm khả năng chẩn đoán đủ cho quy trình ứng cứu và dữ liệu nhạy cảm không bị phơi lộ.

## 12. Checklist phê duyệt base image cho production

| Câu hỏi | Bằng chứng cần ghi |
| --- | --- |
| Base có hỗ trợ OS/architecture đích không? | Manifest/index/platform, thử nghiệm trên nền tảng chạy |
| Runtime, libc và native packages tương thích? | Test tích hợp, binary dependencies, package/wheel availability |
| CA, timezone, locale, fonts và user đủ chưa? | Test TLS, định dạng thời gian, render, quyền ghi và UID |
| Nguồn image có đáng tin? | Registry, owner/maintainer, chính sách phát hành |
| Version có còn được hỗ trợ? | Lifecycle/advisory/maintenance policy được xác minh |
| Lộ trình cập nhật digest và rebuild rõ chưa? | Automation, người phụ trách, kiểm thử, rollout/rollback |
| Image có thể chẩn đoán khi không có shell? | Log, metrics, readiness, debug workflow và runbook |
| Kích thước/thời gian build/pull phù hợp? | Số đo trên môi trường tương đương, cache status |
| Security scan có đạt policy? | Báo cáo theo image digest, CVE triage và exception |
| Chứng cứ chuỗi cung ứng đầy đủ? | SBOM, chữ ký, attestation/provenance nếu yêu cầu |
| Không chứa secret, toolchain hoặc file thừa? | Dockerfile review, `.dockerignore`, image scan và content check |
| Container có quyền tối thiểu và dữ liệu bền vững? | `USER`, capabilities, mounts, resource limits, backup |
| Có kế hoạch thay thế base khi EOL? | Owner, lịch nâng version và thử nghiệm hồi quy |

**Chỉ nên chốt lựa chọn sau khi đã quan sát cả điều kiện bình thường lẫn tình huống lỗi.** Khi các mục tiêu xung đột, ghi lại lý do chấp nhận trade-off: ví dụ chọn base lớn hơn để có hỗ trợ vendor hoặc chọn runtime không shell nhưng có quy trình debug chuẩn hóa.

## 13. Câu hỏi tự kiểm tra

1. Vì sao chọn image nhỏ nhất không đồng nghĩa tối ưu toàn bộ quy trình Docker?
2. Điểm khác biệt giữa glibc và musl ảnh hưởng đến Python wheels và native dependencies thế nào?
3. Những ứng dụng nào cần CA certificate bundle, timezone, fonts hoặc locale trong runtime image?
4. Khi binary tồn tại nhưng báo `no such file or directory`, vì sao phải kiểm tra dynamic loader và architecture?
5. Base image theo tag và theo digest khác nhau thế nào về tính ổn định và cập nhật?
6. Vì sao pin digest không thể thay cho chính sách chủ động vá lỗ hổng?
7. Khi upstream phát hành base mới, lệnh `docker restart` trên container cũ có áp dụng được bản vá không?
8. Image distroless hoặc `scratch` không có shell: những công cụ quan sát nào vẫn có thể dùng từ Docker Engine?
9. Vì sao nên thiết kế debug image/stage riêng thay vì cài mọi công cụ vào production runtime?
10. Multi-stage build giảm khả năng đưa toolchain vào runtime image như thế nào?
11. Với Go, `CGO_ENABLED=0` giúp gì nhưng chưa giải quyết hết nhu cầu runtime nào?
12. Kích thước image, blob nén, layer chia sẻ và memory usage của container khác nhau ra sao?
13. Vì sao số lượng CVE thô không đủ để xếp hạng độ an toàn của hai image nền?
14. Khi so sánh slim với Alpine, những điều kiện thử nghiệm nào phải giữ giống nhau?
15. Nếu việc chuyển base làm CI build lâu hơn nhiều, cần xem xét cache và native compilation thế nào?
16. Làm sao xác nhận image đang chạy thuộc đúng digest, OS/architecture và phiên bản đã phê duyệt?
17. Những bằng chứng nào nên lưu trước khi quyết định base image đáp ứng yêu cầu chẩn đoán?
18. Vì sao việc vá base cần đi kèm build lại, scan/test và tạo lại container?

**Ghi nhớ:** Chọn base image theo **tương thích của ứng dụng**, **khả năng nhận bản vá và nguồn hỗ trợ**, **khả năng chẩn đoán khi gặp lỗi**, cùng với **số đo hiệu năng/kích thước và rủi ro chuỗi cung ứng**. `slim`, Alpine, distroless và `scratch` đều hữu ích trong bối cảnh phù hợp; không có lựa chọn đúng tuyệt đối. Hãy kiểm chứng bằng workload thực tế, ghi nhận digest và chủ động rebuild/triển khai lại khi cần cập nhật.
