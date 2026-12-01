# Lựa chọn base image tối giản, distroless hoặc scratch theo nhu cầu

## 1. Mục tiêu và phạm vi

Base image quyết định những gì có sẵn trong filesystem của image ứng dụng: thư viện hệ thống, runtime ngôn ngữ, chứng thư CA, timezone data, công cụ hệ thống và đôi khi cả shell cùng package manager. Chọn base image vì vậy ảnh hưởng đến kích thước image, khả năng tương thích, cách vá lỗi, mức độ dễ quan sát và cách vận hành container.

Có nhiều lựa chọn với mức độ tối giản khác nhau. Một image Linux đầy đủ cung cấp nhiều tiện ích và khả năng tương thích; biến thể slim giảm bớt package; Alpine có footprint nhỏ và dùng musl libc; distroless chỉ chứa runtime cùng các thành phần cần thiết theo từng biến thể; còn scratch là image rỗng để xây dựng filesystem tối thiểu từ đầu.

Không có lựa chọn nhỏ nhất nào phù hợp cho mọi ứng dụng. Base image cần được chọn theo dependency thực tế và yêu cầu vận hành. Một image quá tối giản có thể thiếu thư viện native, chứng thư, timezone, user database hoặc công cụ cần thiết để ứng dụng hoạt động. Ngược lại, image có quá nhiều package làm tăng dung lượng, bề mặt cần vá và số thành phần phải quản lý.

Bài học thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, tập trung vào cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Việc lựa chọn base image là một quyết định quan trọng trong quy trình build và triển khai image.

Sau bài học, người học có thể:

- Phân biệt image Linux đầy đủ, slim, Alpine, distroless và scratch.
- Xác định dependency runtime trước khi chọn base image.
- Chọn base image phù hợp với ngôn ngữ, thư viện native và kiến trúc CPU.
- Dùng multi-stage build để tách công cụ build khỏi image runtime.
- Kiểm tra khả năng chạy, chứng thư, timezone, user và khả năng quan sát.
- Đánh giá cập nhật bảo mật, nguồn gốc image và chi phí vận hành.

## 2. Base image ảnh hưởng đến điều gì?

Base image là điểm bắt đầu của một stage trong Dockerfile. Các chỉ thị tiếp theo bổ sung ứng dụng, thư viện, cấu hình và metadata. Với multi-stage build, stage build có thể dùng image đầy đủ công cụ, trong khi stage runtime dùng một base image khác nhỏ hơn.

Base image ảnh hưởng đến các nhóm sau:

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Hệ điều hành và libc | Ứng dụng cần glibc, musl hay thư viện native nào? |
| Language runtime | Có cần JRE, Node.js, Python runtime hoặc runtime khác trong image cuối không? |
| Chứng thư và TLS | Ứng dụng có gọi HTTPS, xác thực TLS hoặc cần trust store riêng không? |
| Timezone và locale | Ứng dụng có phụ thuộc múi giờ, locale hoặc dữ liệu định dạng không? |
| User và filesystem | Tiến trình chạy bằng UID/GID nào, cần ghi vào thư mục nào? |
| Công cụ vận hành | Có cần shell, package manager, curl, ps hoặc công cụ chẩn đoán không? |
| Bảo mật và bảo trì | Base image có được cập nhật, quét lỗ hổng và truy vết nguồn gốc không? |
| Nền tảng | Image hỗ trợ kiến trúc CPU và hệ điều hành đích nào? |

Image tối giản có thể giảm số package, dung lượng truyền và số thành phần có thể chứa lỗ hổng. Tuy nhiên, kích thước nhỏ không tự động chứng minh image an toàn. Ứng dụng, thư viện được copy vào, cấu hình runtime, kernel host, quyền container và quy trình cập nhật vẫn quyết định phần lớn rủi ro.

## 3. Các lựa chọn base image phổ biến

### 3.1. Image Linux đầy đủ

Các image dựa trên Debian, Ubuntu hoặc một bản phân phối phổ biến thường có nhiều package hệ thống, shell, package manager và tiện ích quản trị. Chúng phù hợp khi ứng dụng phụ thuộc nhiều thư viện native, cần công cụ chẩn đoán hoặc cần môi trường tương thích gần với máy chủ truyền thống.

Ưu điểm:

- Tương thích rộng với phần mềm được build cho hệ sinh thái của bản phân phối.
- Dễ cài đặt thêm package trong lúc build.
- Có shell và nhiều tiện ích hỗ trợ điều tra sự cố.
- Tài liệu, quy trình vá lỗi và hệ sinh thái package phong phú.

Hạn chế:

- Kích thước thường lớn hơn các biến thể tối giản.
- Có nhiều package hơn cần theo dõi và cập nhật.
- Nếu giữ công cụ build và debug trong image production, bề mặt tấn công và chi phí bảo trì tăng.

Image đầy đủ có thể là lựa chọn hợp lý khi tính tương thích và khả năng vận hành quan trọng hơn mức giảm kích thước. Có thể dùng nó ở stage build, rồi tạo runtime stage riêng để chỉ giữ thành phần cần thiết.

### 3.2. Biến thể slim

Các image như Debian slim hoặc biến thể slim của language runtime giữ nền tảng quen thuộc nhưng loại bớt package và tiện ích không cần thiết. Chúng thường là điểm cân bằng tốt giữa tính tương thích, kích thước và khả năng vận hành.

Slim phù hợp khi:

- Ứng dụng cần glibc hoặc package từ hệ sinh thái Debian.
- Muốn giảm package so với image đầy đủ nhưng vẫn cần thư viện hệ thống quen thuộc.
- Cần runtime ngôn ngữ đã được đóng gói sẵn.
- Muốn giữ khả năng cài thêm package trong build stage hoặc môi trường dẫn xuất.

Không nên giả định mọi biến thể slim đều có cùng package. Cần kiểm tra danh sách thư viện, chứng thư CA, timezone data, user mặc định và cách cập nhật của tag cụ thể.

### 3.3. Alpine Linux

Alpine là một bản phân phối nhỏ, dùng musl libc và BusyBox, thường được chọn khi cần image nền gọn và package manager đơn giản. Các image Alpine có thể giảm kích thước đáng kể so với một số image Debian hoặc Ubuntu tương đương.

Ưu điểm:

- Footprint nhỏ.
- Có package manager apk để cài package trong build.
- Có shell và các tiện ích BusyBox cơ bản.
- Phù hợp với ứng dụng và binary được build, kiểm thử cho musl.

Điểm cần cân nhắc lớn là Alpine dùng musl thay cho glibc. Một binary hoặc thư viện native được build cho glibc có thể không chạy trực tiếp trên Alpine. Một số package có thể cần biên dịch lại, bổ sung compatibility layer hoặc chọn base image khác.

Vì vậy, không nên chọn Alpine chỉ dựa vào kích thước. Hãy kiểm tra kiến trúc binary, dynamic linker, thư viện native và kiểm thử ứng dụng trong chính image dự kiến phát hành.

### 3.4. Distroless

Distroless là nhóm image chỉ chứa ứng dụng hoặc language runtime cùng các thư viện hệ thống cần thiết, loại bỏ shell, package manager và nhiều tiện ích người dùng thường gặp trong một bản phân phối Linux đầy đủ.

Các biến thể distroless được xây dựng theo nhu cầu. Có biến thể dành cho binary tĩnh, ứng dụng cần thư viện C/C++, Java, Node.js hoặc các runtime khác. Một số biến thể có trust store hoặc cấu hình user non-root; thành phần cụ thể phụ thuộc image và tag được chọn.

Ưu điểm:

- Giảm package và tiện ích không cần thiết trong image runtime.
- Có thể giảm kích thước so với image runtime đầy đủ.
- Hạn chế các công cụ tương tác có sẵn bên trong container.
- Có thể dùng biến thể đã tích hợp language runtime, giảm việc tự cài runtime.

Hạn chế:

- Thường không có shell và package manager.
- Khó dùng các lệnh như sh, bash, curl, ps hoặc apt/apk để điều tra trực tiếp.
- Phải chọn đúng biến thể theo thư viện runtime và ứng dụng.
- Việc thêm package sau khi chọn image không thuận tiện; cần sửa Dockerfile hoặc tạo stage khác.
- Khi có lỗi tương thích, phải dựa vào log, metrics, công cụ từ host hoặc image debug.

Distroless không có nghĩa là image không có lỗ hổng và cũng không tạo ranh giới cô lập mạnh hơn kernel container. Nó chỉ giảm những thành phần được đóng gói trong filesystem. Ứng dụng và thư viện còn lại vẫn cần cập nhật, quét và kiểm thử.

### 3.5. Scratch

Scratch là image rỗng đặc biệt được Docker hỗ trợ làm điểm bắt đầu. Nó không chứa shell, package manager, libc, chứng thư CA, timezone data hay bất kỳ tiện ích hệ thống nào. Khi dùng scratch, Dockerfile chỉ đưa vào filesystem những tệp được copy từ build stage hoặc build context.

Scratch phù hợp khi:

- Ứng dụng là binary tĩnh, tự mang theo các thành phần cần thiết.
- Có thể xác định chính xác những file runtime cần copy.
- Không cần shell hoặc package manager trong container.
- Đã kiểm tra các phụ thuộc như CA certificates, timezone, DNS và user lookup.

Scratch không phù hợp với ứng dụng cần dynamic linker hoặc các shared library mà image rỗng không cung cấp, trừ khi các thư viện đó được copy đầy đủ và đúng phiên bản. Những ứng dụng Java, Node.js hoặc Python thông thường cần runtime và thư viện tương ứng, vì vậy scratch thường không phải lựa chọn trực tiếp trừ khi đóng gói runtime rất cụ thể.

Scratch cũng không cung cấp các file hệ thống mà nhiều ứng dụng mặc định giả định tồn tại. Nếu ứng dụng cần trust store, timezone database, /etc/passwd, /etc/group hoặc thư mục tạm, người build phải cung cấp chúng theo nhu cầu.

## 4. So sánh các lựa chọn

| Tiêu chí | Linux đầy đủ | Slim | Alpine | Distroless | Scratch |
|---|---|---|---|---|---|
| Thành phần hệ thống | Nhiều package và tiện ích | Giảm bớt package | Bộ công cụ nhỏ, BusyBox | Chỉ runtime và thư viện được chọn | Không có thành phần mặc định |
| libc thường gặp | Thường glibc theo distro | Thường glibc theo distro | musl | Tùy biến thể, thường theo nền tảng của image | Không có libc |
| Shell | Thường có | Có thể có | Có BusyBox shell | Thường không | Không |
| Package manager | Thường có | Có thể có | apk | Không | Không |
| Language runtime | Tùy image | Có thể có | Có thể có | Có biến thể theo runtime | Không |
| Dễ debug bên trong | Cao hơn | Khá | Có công cụ cơ bản | Thấp | Rất thấp |
| Mức tối giản | Thấp hơn | Trung bình | Cao | Cao | Cao nhất |
| Yêu cầu tự cung cấp dependency | Thấp hơn | Trung bình | Tùy ứng dụng | Cao hơn | Rất cao |
| Trường hợp phù hợp | Tương thích rộng, debug, ứng dụng phức tạp | Cân bằng giữa tương thích và kích thước | Workload tương thích musl | Runtime production cần ít package | Binary tĩnh và filesystem có thể kiểm soát đầy đủ |

Mức độ tối giản không phải thước đo duy nhất. Một image distroless có runtime phù hợp có thể là lựa chọn tốt hơn scratch cho ứng dụng Java; một image Debian slim có thể an toàn và dễ bảo trì hơn Alpine nếu ứng dụng phụ thuộc glibc; image đầy đủ có thể phù hợp hơn khi phần mềm bên thứ ba yêu cầu các package cụ thể.

## 5. Xác định dependency trước khi chọn image

### 5.1. Kiểm tra binary và dynamic library

Với binary Linux, cần xác định nó có phải binary tĩnh hay phụ thuộc dynamic linker và shared libraries.

Các công cụ có thể dùng trong build stage hoặc môi trường kiểm tra:

~~~bash
file ./app
readelf -l ./app
readelf -d ./app
ldd ./app
~~~

- file cho biết loại binary và kiến trúc.
- readelf -l có thể hiển thị interpreter được yêu cầu khi chạy binary.
- readelf -d hiển thị dynamic section và các thư viện được khai báo.
- ldd có thể cho biết shared library được tìm thấy hoặc còn thiếu đối với binary đáng tin cậy.

Không nên dựa vào một lệnh duy nhất. Hãy kiểm tra đúng binary được phát hành và chạy thử trên base image cuối cùng. Với binary không đáng tin cậy, ưu tiên công cụ phân tích tĩnh như readelf thay vì thực thi nó qua các tiện ích có thể gọi loader.

### 5.2. Kiểm tra ngôn ngữ và runtime

Các loại ứng dụng có yêu cầu khác nhau:

| Ứng dụng | Dependency cần xem xét |
|---|---|
| Go | CGO, dynamic library, DNS resolver, CA certificates, timezone và file hệ thống được ứng dụng đọc |
| Rust | libc, dynamic linker, native library và cách liên kết binary |
| C/C++ | glibc hoặc musl, libstdc++, libgcc và shared library khác |
| Java | JRE/JDK, native library, CA certificates, timezone và font nếu ứng dụng cần |
| Node.js | Node runtime, native addon, libc và shared library |
| Python | Python interpreter, package native, shared library, CA và timezone |
| .NET | .NET runtime hoặc self-contained publish, native dependency và globalization data |

Ví dụ, một ứng dụng Java không thể chạy chỉ vì đã copy file JAR vào scratch. Nó còn cần Java runtime và các thư viện hệ thống mà runtime phụ thuộc. Một binary Go được build tĩnh có thể phù hợp với scratch hơn, nhưng vẫn cần kiểm tra CA certificates nếu gọi HTTPS và dữ liệu timezone nếu dùng múi giờ IANA.

### 5.3. Kiểm tra chứng thư CA

Ứng dụng gọi HTTPS cần trust store chứa các CA tin cậy. Image đầy đủ hoặc distroless có thể cung cấp trust store tùy biến thể. Image scratch không có sẵn chứng thư.

Nếu thiếu CA bundle, ứng dụng có thể gặp lỗi xác thực chứng thư khi kết nối HTTPS dù DNS và mạng vẫn hoạt động. Cần xác định ứng dụng dùng trust store hệ điều hành hay một trust store riêng, sau đó copy hoặc cấu hình đúng bundle trong runtime image.

Không nên copy một chứng thư tự ký hoặc CA nội bộ vào image dùng chung mà không có quy trình quản lý tin cậy. CA nội bộ và trust policy nên được quản lý như cấu hình bảo mật của môi trường.

### 5.4. Timezone, locale và DNS

Một số ứng dụng cần timezone database để chuyển đổi múi giờ theo tên vùng như Asia/Ho_Chi_Minh. Một image tối giản có thể thiếu dữ liệu tzdata. Nếu ứng dụng chỉ dùng UTC, có thể không cần toàn bộ bộ dữ liệu timezone; nếu nghiệp vụ yêu cầu múi giờ địa phương hoặc lịch sử DST, cần cung cấp dữ liệu tương ứng.

Locale và dữ liệu globalization cũng có thể ảnh hưởng định dạng ngày tháng, số và sắp xếp chuỗi. Với Java hoặc .NET, kiểm tra runtime và cấu hình globalization cụ thể.

Container runtime thường cung cấp một số file mạng như /etc/resolv.conf và /etc/hosts theo cấu hình container. Tuy nhiên, ứng dụng có thể cần NSS hoặc thành phần resolver đặc biệt. Cần thử phân giải DNS và kết nối thực tế trong runtime image, không chỉ xác nhận binary đã khởi động.

## 6. Lựa chọn theo nhu cầu vận hành

### 6.1. Khi nên dùng image đầy đủ hoặc slim

Chọn Debian/Ubuntu hoặc biến thể slim khi:

- Ứng dụng phụ thuộc glibc hoặc package native từ hệ sinh thái Debian.
- Nhà cung cấp phần mềm chỉ hỗ trợ một bản phân phối hoặc một nhóm package cụ thể.
- Nhóm cần công cụ chẩn đoán có sẵn trong giai đoạn đầu triển khai.
- Chưa thể liệt kê đầy đủ dependency runtime và cần một môi trường tương thích rộng để kiểm tra.
- Kích thước image không phải ràng buộc chính, trong khi độ ổn định và hỗ trợ quan trọng hơn.

Có thể bắt đầu bằng image đầy đủ để xác nhận dependency, sau đó thử biến thể slim và kiểm thử lại. Việc chuyển sang image nhỏ hơn cần được xem như thay đổi môi trường runtime, phải xác minh tương thích.

### 6.2. Khi nên dùng Alpine

Chọn Alpine khi:

- Ứng dụng hoặc binary đã được build và kiểm thử với musl.
- Các package cần thiết có sẵn trong repository Alpine.
- Muốn image nhỏ nhưng vẫn cần shell, package manager và một số tiện ích hệ thống.
- Nhóm có thể duy trì quy trình build/test riêng cho nền tảng Alpine.

Nếu binary được build trên Debian/glibc, hãy kiểm tra dynamic linker và shared library trước khi chuyển sang Alpine. Việc thêm một gói compatibility không phải lúc nào cũng giải quyết được mọi khác biệt ABI.

### 6.3. Khi nên dùng distroless

Chọn distroless khi:

- Ứng dụng có runtime và dependency rõ ràng.
- Có biến thể distroless phù hợp với ngôn ngữ hoặc thư viện của ứng dụng.
- Muốn giảm package và công cụ không cần thiết trong image production.
- Nhóm đã có log, metrics, tracing và quy trình debug từ bên ngoài container.
- Pipeline có thể build, quét và kiểm thử image cuối cùng trước khi phát hành.

Distroless phù hợp với workload production đã được chuẩn hóa. Nếu nhóm thường xuyên cần cài tiện ích trực tiếp trong container để điều tra, cần xây dựng image debug riêng hoặc dùng ephemeral debug container theo nền tảng điều phối.

### 6.4. Khi nên dùng scratch

Chọn scratch khi:

- Binary có thể chạy mà không cần dynamic linker hoặc shared library ngoài.
- Có thể cung cấp mọi file dữ liệu cần thiết.
- Ứng dụng không phụ thuộc shell, package manager hoặc tiện ích hệ thống.
- Có thể chạy bằng UID/GID số và ghi vào các đường dẫn đã chuẩn bị.
- Đã kiểm thử DNS, TLS, timezone, logging, signal và shutdown.

Scratch thường phù hợp với một số binary Go hoặc Rust được liên kết tĩnh và các chương trình chuyên dụng. Cần xem xét kỹ CGO, native dependency và file hệ thống; không nên kết luận rằng một binary nhỏ là tự chứa hoàn toàn chỉ dựa trên ngôn ngữ lập trình.

## 7. Sơ đồ ra quyết định

~~~mermaid
flowchart TD
    A["Xác định ứng dụng và dependency runtime"] --> B{"Có cần shell/package tools trong container production?"}
    B -->|Có| C{"Cần tương thích glibc hoặc package distro?"}
    C -->|Có| D["Chọn Debian/Ubuntu hoặc slim"]
    C -->|Không; đã kiểm thử musl| E["Cân nhắc Alpine"]
    B -->|Không| F{"Có distroless variant phù hợp runtime?"}
    F -->|Có| G["Cân nhắc distroless"]
    F -->|Không| H{"Binary tĩnh và file runtime đã xác định đầy đủ?"}
    H -->|Có| I["Cân nhắc scratch"]
    H -->|Không| J["Dùng slim hoặc base phù hợp dependency"]
    D --> K["Build, scan và kiểm thử image cuối"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

Sơ đồ là hướng dẫn lựa chọn ban đầu. Quyết định cuối cùng phải dựa trên kết quả build và kiểm thử của ứng dụng trong image đích.

## 8. Dùng multi-stage build để tách build image và runtime image

Multi-stage build cho phép dùng image có compiler, package manager và source toolchain ở stage build, rồi copy artifact sang runtime image tối giản. Nhờ vậy, không cần cài compiler vào image production.

Một cấu trúc tổng quát:

~~~dockerfile
FROM build-image AS build
WORKDIR /src
COPY . .
RUN ./build-command

FROM runtime-image AS runtime
WORKDIR /app
COPY --from=build /src/output /app/output
USER 10001:10001
ENTRYPOINT ["/app/output"]
~~~

Stage build có thể chứa package manager, shell và công cụ kiểm thử. Stage runtime chỉ nhận artifact và dependency cần thiết. Không phải mọi file trong build stage đều cần copy; hãy xác định rõ runtime cần những gì.

## 9. Ví dụ: binary Go tĩnh chạy trên scratch

Ví dụ sau minh họa một ứng dụng Go được biên dịch với CGO tắt và chạy trong scratch. Build stage cài CA certificates để copy trust store vào runtime image:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM golang:1.24-alpine AS build
WORKDIR /src

RUN apk add --no-cache ca-certificates
COPY go.mod go.sum ./
RUN go mod download

COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN mkdir -p /out
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" \
    -o /out/server ./cmd/server

FROM scratch AS runtime
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
COPY --from=build /out/server /server

USER 65532:65532
ENTRYPOINT ["/server"]
~~~

Giải thích:

- Stage build dùng Go toolchain và apk để chuẩn bị compiler cùng CA bundle.
- CGO_ENABLED=0 yêu cầu Go build không dùng CGO cho binary này; cần xác nhận ứng dụng và dependency tương thích.
- TARGETOS và TARGETARCH cho phép BuildKit truyền nền tảng đích để cross-compile.
- Stage runtime bắt đầu từ scratch nên không có shell, package manager hay libc mặc định.
- Binary và CA bundle được copy rõ ràng từ build stage.
- USER dùng UID/GID số để chạy không đặc quyền mà không cần /etc/passwd.

Ví dụ giả định ứng dụng không cần shared library, timezone database hoặc file hệ thống khác. Nếu ứng dụng cần timezone theo tên vùng, có thể copy dữ liệu zoneinfo phù hợp. Nếu cần tạo file tạm, phải chuẩn bị thư mục có quyền ghi hoặc gắn volume; scratch không tự tạo các thư mục tiện ích mà ứng dụng mong đợi.

Sau khi build, cần kiểm tra binary thực tế và chạy thử trong image cuối. CGO tắt không phải bằng chứng duy nhất rằng binary không cần bất kỳ file hệ thống nào.

## 10. Ví dụ: Java chạy trên distroless

Ứng dụng Java thường cần JVM/JRE và các thư viện runtime. Một biến thể distroless dành cho Java có thể cung cấp runtime phù hợp, trong khi stage build dùng image Maven hoặc Gradle đầy đủ công cụ.

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml .
RUN mvn -B -DskipTests dependency:go-offline

COPY src ./src
RUN mvn -B -DskipTests package

FROM gcr.io/distroless/java21-debian12:nonroot AS runtime
WORKDIR /app
COPY --from=build --chown=65532:65532 /workspace/target/app.jar /app/app.jar

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Stage build chứa Maven và JDK để tạo JAR. Runtime stage dùng biến thể distroless có Java runtime; không cần copy compiler hoặc Maven. Tag minh họa cần được xác nhận còn được duy trì và phù hợp với chính sách phiên bản của dự án trước khi dùng production.

Với distroless, không thể dựa vào shell bên trong image để chạy lệnh chẩn đoán. Ứng dụng cần xuất log ra stdout/stderr, cung cấp health endpoint hoặc metrics phù hợp và được quan sát qua nền tảng. Khi cần công cụ debug, có thể build một target debug riêng dựa trên image runtime hoặc dùng cơ chế debug từ host/orchestrator.

## 11. Kiểm thử image tối giản trước khi phát hành

Một image build thành công chưa chắc chạy đúng trong production. Cần kiểm thử chính image runtime cuối cùng, vì stage build thường có nhiều thư viện và công cụ mà runtime không có.

Các nhóm kiểm tra quan trọng:

| Kiểm tra | Mục tiêu | Cách thực hiện |
|---|---|---|
| Khởi động | Binary hoặc runtime có chạy được không? | Chạy container và kiểm tra exit code, log |
| Dynamic library | Có thiếu linker hoặc shared library không? | file, readelf, ldd trên binary phù hợp và kiểm tra runtime |
| TLS | HTTPS có xác thực CA được không? | Gọi endpoint thử nghiệm với trust store đúng |
| DNS | Tên dịch vụ có phân giải được không? | Thực hiện truy vấn từ ứng dụng hoặc công cụ test phù hợp |
| Timezone | Thời gian nghiệp vụ có đúng không? | Kiểm tra UTC và timezone cần dùng |
| User và quyền | Tiến trình có chạy non-root và ghi đúng nơi không? | Inspect cấu hình user, kiểm tra thư mục ghi |
| Signal | Ứng dụng có nhận SIGTERM và dừng an toàn không? | Dừng container với timeout và quan sát log |
| Health và metrics | Có thể quan sát tình trạng mà không cần shell không? | Kiểm tra endpoint, metrics, tracing và log |
| Nền tảng | Image có đúng kiến trúc đích không? | Build và chạy trên từng platform cần hỗ trợ |
| Security | Image và dependency có được theo dõi lỗ hổng không? | Quét image, SBOM và quy trình cập nhật |

Các lệnh Docker có thể hỗ trợ kiểm tra:

~~~bash
# Build đúng target runtime
docker build --target runtime -t app:runtime .

# Xem cấu hình user và entrypoint
docker image inspect app:runtime

# Chạy thử và lấy log
docker run --rm app:runtime

# Dừng container đang chạy theo grace period
docker stop --timeout 30 app-container
~~~

Với distroless hoặc scratch, docker exec -it CONTAINER sh thường thất bại vì image không chứa shell. Đây là hành vi dự kiến. Dùng log, metrics, inspect, docker top, công cụ host hoặc image debug để điều tra.

## 12. Bảo mật và bảo trì base image

### 12.1. Ít package hơn giúp giảm phần cần quản lý

Image có ít package hơn thường có ít thành phần cần quét và cập nhật hơn. Việc loại compiler, package manager, shell và công cụ không cần thiết khỏi runtime có thể giảm bề mặt tấn công và giảm dung lượng phân phối.

Tuy nhiên, vẫn cần cập nhật các thành phần còn lại. Một image distroless hoặc scratch có thể chứa binary ứng dụng với lỗ hổng; thư viện được copy từ stage build cũng có thể mang lỗ hổng. Không có shell không có nghĩa tiến trình không thể bị khai thác.

### 12.2. Pin phiên bản và digest

Nên chọn tag có phiên bản rõ ràng thay vì phụ thuộc vào tag thay đổi như latest. Khi cần bảo đảm base image không đổi giữa các lần build, có thể pin theo digest. Cần có quy trình chủ động nâng digest khi upstream phát hành bản vá.

Pin digest giúp build có đầu vào xác định hơn nhưng không tự cập nhật bản vá. Nếu giữ digest cũ vô thời hạn, image có thể tiếp tục dùng base đã lỗi thời.

### 12.3. Quét và truy vết nguồn gốc

Pipeline nên:

- Quét base image và image cuối theo chính sách lỗ hổng.
- Tạo hoặc lưu SBOM để biết package và dependency nào có trong image.
- Theo dõi nguồn gốc, chữ ký và provenance của artifact nếu quy trình phát hành yêu cầu.
- Cập nhật base image định kỳ và khi có lỗ hổng ảnh hưởng.
- Build lại ứng dụng khi dependency hoặc base image được vá.
- Lưu digest image đã kiểm thử và triển khai để truy vết.

Kết quả scanner cần được đánh giá theo khả năng khai thác, package thực sự có trong runtime và chính sách xử lý của tổ chức. Việc chọn image tối giản có thể giảm số phát hiện, nhưng không nên xem số lượng CVE thấp là tiêu chí duy nhất để kết luận an toàn.

## 13. Các lỗi thường gặp khi chọn base image

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Binary chạy trên Debian nhưng lỗi trên Alpine | Khác biệt glibc và musl hoặc thiếu shared library | Build cho musl hoặc chọn base tương thích glibc |
| Container scratch khởi động rồi báo thiếu file | Thiếu CA, timezone, config hoặc thư mục runtime | Liệt kê file ứng dụng cần và copy có chủ đích |
| HTTPS lỗi xác thực chứng thư | Runtime image thiếu trust store hoặc CA nội bộ | Cung cấp CA bundle đúng và kiểm tra chính sách tin cậy |
| Java không chạy trong scratch | Không có JVM/JRE và thư viện cần thiết | Dùng distroless Java hoặc runtime image phù hợp |
| Không thể docker exec vào container | Image không có shell | Dùng log, inspect, host tools hoặc image debug |
| Ứng dụng không ghi được file | Thư mục không tồn tại hoặc user không có quyền | Tạo thư mục ở build stage, đặt ownership hoặc dùng volume |
| Thời gian hiển thị sai múi giờ | Thiếu tzdata hoặc cấu hình timezone không đúng | Dùng UTC hoặc cung cấp timezone data cần thiết |
| Image nhỏ nhưng khó vá | Base hoặc binary không có quy trình cập nhật rõ | Pin nguồn, theo dõi upstream và build lại định kỳ |
| Image runtime thiếu native library | Chỉ copy binary/JAR mà bỏ dependency | Phân tích dependency và kiểm thử trên runtime cuối |
| Scanner báo ít CVE nhưng ứng dụng vẫn không an toàn | Chỉ nhìn số phát hiện của base image | Đánh giá ứng dụng, cấu hình, quyền và chuỗi cung ứng |

## 14. Quy trình lựa chọn base image

Có thể áp dụng quy trình sau cho mỗi workload:

1. **Xác định runtime:** ứng dụng là Go, Rust, Java, Node.js, Python, .NET hay binary native?
2. **Liệt kê dependency:** xác định libc, dynamic library, CA, timezone, locale, font, file cấu hình và thư mục ghi.
3. **Xác định nhu cầu vận hành:** có cần shell, package manager, công cụ debug hoặc agent trong container không?
4. **Chọn một vài ứng viên:** image đầy đủ/slim, Alpine, distroless hoặc scratch theo dependency.
5. **Tạo runtime stage riêng:** dùng multi-stage build để chỉ chuyển artifact và file cần thiết.
6. **Kiểm thử image cuối:** khởi động, gọi dependency ngoài, kiểm tra TLS/DNS, quyền, signal và health.
7. **Đo và quét:** so sánh kích thước, thời gian pull, tài nguyên, SBOM và kết quả scanner.
8. **Chốt nguồn và lịch cập nhật:** pin tag hoặc digest, theo dõi upstream và có quy trình rebuild khi có bản vá.
9. **Lưu kết quả triển khai:** ghi nhận digest image đã kiểm thử để đảm bảo rollout dùng đúng artifact.

Không nên chọn base image chỉ bằng phép so sánh kích thước tải xuống. Cần tính cả thời gian build, khả năng tương thích, chi phí debug, chính sách vá lỗi và công việc vận hành dài hạn.

## 15. Kết luận

Image Linux đầy đủ và slim phù hợp khi cần tính tương thích, package hệ thống hoặc khả năng chẩn đoán. Alpine là lựa chọn gọn khi ứng dụng tương thích với musl và các package của Alpine. Distroless phù hợp với runtime production đã được xác định rõ dependency và có quy trình quan sát từ bên ngoài. Scratch dành cho ứng dụng có thể tự cung cấp binary cùng mọi file runtime cần thiết, thường là một số binary được liên kết tĩnh.

Multi-stage build giúp dùng môi trường đầy đủ công cụ để biên dịch và kiểm thử, rồi tạo runtime image nhỏ hơn bằng cách copy đúng artifact. Trước khi phát hành, cần xác minh libc, shared library, CA certificates, timezone, DNS, user, quyền ghi, signal và khả năng quan sát trong chính image cuối.

Base image tối giản có thể giảm dung lượng và số package phải quản lý, nhưng không thay thế việc vá lỗi, quét image, kiểm soát quyền container và bảo vệ kernel host. Lựa chọn tốt là image nhỏ nhất vẫn đáp ứng đầy đủ dependency, tính tương thích và yêu cầu vận hành đã được kiểm thử.
