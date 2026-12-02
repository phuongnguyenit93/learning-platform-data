# Tệp thực thi, gói ứng dụng, ảnh container và nội dung tĩnh

Trước khi triển khai một ứng dụng, nhóm phát triển cần xác định chính xác những gì sẽ được chuyển từ môi trường build sang môi trường đích. Đầu ra của quá trình build có thể là tệp thực thi, gói ứng dụng, ảnh container hoặc tập tin tĩnh. Mỗi loại artifact có cách đóng gói, phụ thuộc, cách khởi chạy và yêu cầu phân phối khác nhau.

**Artifact triển khai** là đầu ra đã được tạo và kiểm tra từ mã nguồn cùng các đầu vào build. Nó được lưu trữ, định danh phiên bản và chuyển tới môi trường chạy. Artifact cần đủ thông tin để triển khai lặp lại, truy vết về lần build đã tạo ra nó và xác minh tính toàn vẹn trước khi sử dụng. Việc hiểu đúng loại artifact giúp pipeline chọn đúng bước kiểm thử, lưu trữ, phân phối và khởi chạy.

## 1. Tệp thực thi: chương trình đã được biên dịch hoặc đóng gói để chạy

Tệp thực thi (executable) là đầu ra có thể được hệ điều hành hoặc runtime nạp để thực hiện chương trình. Với ứng dụng native, compiler và linker có thể tạo tệp nhị phân như ELF trên Linux, PE trên Windows hoặc Mach-O trên macOS. Với ứng dụng Java, đầu ra thường là bytecode trong file JAR hoặc một tập class; runtime Java nạp bytecode và thực thi trên JVM. Các nền tảng khác cũng có định dạng và runtime riêng.

Ví dụ, một dịch vụ viết bằng Go có thể được biên dịch thành binary cho Linux x86-64. Binary đó có thể chạy trực tiếp trên máy Linux tương thích mà không cần cài compiler. Tuy nhiên, điều này không có nghĩa nó không có phụ thuộc: chương trình có thể cần thư viện hệ thống, chứng chỉ CA, cấu hình, quyền truy cập hoặc một phiên bản kernel đáp ứng yêu cầu.

Đối với tệp thực thi, pipeline cần quan tâm:

- **Hệ điều hành và kiến trúc CPU:** binary Linux ARM64 không thể mặc nhiên chạy trên Windows x86-64. Nền tảng build phải tạo đúng target cho môi trường đích.
- **Runtime và thư viện:** ứng dụng Java cần JVM phù hợp; ứng dụng native có thể phụ thuộc thư viện động hoặc ABI của hệ điều hành.
- **Quyền thực thi:** file cần quyền và đường dẫn phù hợp; không nên cấp quyền ghi hoặc quyền quản trị rộng hơn nhu cầu.
- **Tham số khởi chạy:** command-line arguments, biến môi trường và working directory có thể ảnh hưởng cách chương trình hoạt động.
- **Thông tin debug:** symbol và file map có thể cần để chẩn đoán lỗi, nhưng không nhất thiết phải phân phối công khai cùng binary production.

Tệp thực thi thường phù hợp với công cụ CLI, agent, worker nhỏ hoặc dịch vụ được cài trực tiếp lên VM/host. Nó giúp kiểm soát việc khởi chạy ở cấp hệ điều hành, nhưng môi trường cài đặt phải bảo đảm runtime và thư viện tương thích.

## 2. Gói ứng dụng: gom chương trình và metadata thành một đơn vị phân phối

Gói ứng dụng (application package) tập hợp các file cần thiết để cài đặt hoặc chạy ứng dụng theo một quy ước. Gói có thể chứa binary, thư viện, tài nguyên, file cấu hình mẫu, script cài đặt, metadata và hướng dẫn nâng cấp. Nó giúp hệ thống phân phối biết gói nào được cài, phiên bản nào đang hiện diện và các phụ thuộc cần đáp ứng.

Một số ví dụ phổ biến:

- **JAR/WAR:** JAR thường chứa class, resource và metadata của ứng dụng Java; WAR đóng gói ứng dụng web theo mô hình triển khai của servlet container.
- **Gói hệ điều hành:** DEB và RPM chứa file, metadata, dependency và script phục vụ cài đặt/gỡ cài đặt trên các họ Linux tương ứng.
- **Gói ứng dụng nền tảng:** package cho .NET, Node.js hoặc các runtime khác có thể chứa assembly, dependency đã restore, module và metadata.
- **Bundle phát hành:** file ZIP hoặc TAR có thể chứa binary, thư viện, static files và script triển khai theo cấu trúc do nhóm quy định.

Gói ứng dụng không đồng nghĩa với container image. Gói thường được cài vào một hệ điều hành hoặc runtime đã tồn tại. Container image là một filesystem image kèm metadata cấu hình để runtime container tạo môi trường thực thi từ image đó. Một gói DEB có thể được cài bên trong container image; một JAR có thể được sao chép vào image để chạy bằng JVM.

Khi tạo package, nên xác định rõ:

- Tên sản phẩm, phiên bản và nền tảng hỗ trợ.
- Danh sách file, đường dẫn cài đặt và dependency.
- Script hoặc hook cài đặt, nâng cấp, gỡ cài đặt nếu định dạng hỗ trợ.
- Cấu hình mặc định và cách cung cấp cấu hình riêng theo môi trường.
- Quy tắc tương thích giữa phiên bản package với dữ liệu, runtime và các package liên quan.
- Cách xác minh package sau khi cài đặt và cách quay lại phiên bản trước.

Package manager có thể giải quyết dependency và ghi nhận trạng thái cài đặt, nhưng pipeline vẫn phải kiểm thử quá trình cài, nâng cấp và gỡ bỏ. Một package cài thành công chưa bảo đảm dịch vụ bên trong khởi động được hoặc phục vụ đúng.

## 3. Ảnh container: filesystem và metadata cho môi trường chạy có thể tái tạo

Ảnh container (container image) là artifact bất biến gồm các lớp filesystem và metadata cấu hình. Container runtime sử dụng image để tạo container, áp dụng command, entrypoint, biến môi trường, user và các thiết lập runtime. Image thường được lưu trong container registry và được tham chiếu bằng tên repository cùng tag hoặc digest.

Ví dụ:

```text
registry.example.com/commerce/orders-api:2.4.1
registry.example.com/commerce/orders-api@sha256:<digest>
```

Tag như `2.4.1` dễ đọc và tiện dùng trong cấu hình. Digest xác định nội dung image chính xác và không thay đổi khi tag được gán lại. Với triển khai production cần khả năng truy vết, nên lưu digest đã được kiểm thử và triển khai cùng metadata phiên bản tương ứng.

Một Dockerfile minh họa quy trình tạo image:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/orders-api.jar app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Trong ví dụ, image nền cung cấp Java runtime, file JAR được sao chép vào image và container chạy bằng user không phải root. `EXPOSE` mô tả cổng ứng dụng dự kiến sử dụng; nó không tự mở cổng mạng hoặc tạo route từ bên ngoài. Port mapping, Service hoặc ingress được cấu hình ở lớp triển khai/runtime.

Các thuộc tính quan trọng của container image:

- **Layer:** các lớp filesystem được tái sử dụng và cache khi build hoặc pull. Thay đổi một lớp có thể ảnh hưởng kích thước và thời gian phân phối.
- **Base image:** quyết định hệ điều hành nền, thư viện hệ thống và runtime. Base image cần được cập nhật khi có bản vá bảo mật.
- **Entrypoint và command:** xác định tiến trình chính khi container khởi động; cần thiết kế để nhận tín hiệu dừng và thoát đúng cách.
- **User và quyền:** nên chạy với user ít quyền nhất có thể, giới hạn filesystem ghi và quyền truy cập thiết bị.
- **Architecture:** image cần có manifest và biến thể phù hợp với kiến trúc node, ví dụ amd64 hoặc arm64.
- **Registry:** nơi lưu trữ, kiểm soát quyền pull/push, retention, replication và khả năng truy cập từ môi trường triển khai.

Container image giúp đóng gói ứng dụng cùng phần lớn runtime dependencies, làm cho artifact dễ chuyển giữa các môi trường. Tuy nhiên, image không chứa mọi thứ cần thiết của môi trường chạy. Secret, cấu hình theo môi trường, volume dữ liệu, network policy, CPU/memory limit và quyền truy cập thường được cấp khi tạo container hoặc bởi nền tảng điều phối.

## 4. Nội dung tĩnh: file được phân phối để client hoặc máy chủ phục vụ

Nội dung tĩnh (static assets) là các file được phân phối mà không cần biên dịch hay xử lý nghiệp vụ riêng cho từng request. Ví dụ gồm HTML, CSS, JavaScript đã bundle, font, ảnh, icon, video, file tải xuống và tài liệu công khai.

Với ứng dụng web, quá trình build frontend thường biến mã nguồn thành một thư mục output chứa HTML, CSS, JavaScript và tài nguyên đi kèm. Tập output này có thể được triển khai lên web server, object storage hoặc CDN. Browser tải các file theo URL và thực thi hoặc hiển thị chúng.

Ví dụ cấu trúc đầu ra:

```text
dist/
  index.html
  assets/
    app.8f31c2.js
    app.19a0d4.css
    logo.2a71b0.svg
```

Tên file có hash nội dung giúp cache lâu vì khi nội dung thay đổi, URL cũng thay đổi. `index.html` thường được cache ngắn hơn hoặc yêu cầu revalidation để client nhận được tham chiếu tới bundle mới. Nếu HTML cũ tham chiếu tới asset đã bị xóa quá sớm, người dùng có thể gặp lỗi tải tài nguyên sau một lần phát hành.

Khi triển khai static assets, cần chú ý:

- **Cache policy:** thiết lập `Cache-Control`, ETag hoặc Last-Modified phù hợp với file có hash và file entry point.
- **Atomic publish:** tải đủ các asset mới trước khi cập nhật entry point hoặc route để tránh trang tham chiếu đến file chưa tồn tại.
- **CDN invalidation:** chỉ invalidate các đường dẫn cần thiết; file có hash thường không cần xóa cache nếu URL mới được tạo.
- **MIME type và nén:** server cần trả Content-Type đúng và có thể phân phối gzip/Brotli cho các file phù hợp.
- **Đường dẫn và base URL:** ứng dụng phải được build với public path phù hợp khi chạy ở domain hoặc subpath khác nhau.
- **Bảo mật:** kiểm tra file công khai, tránh đưa source map, file cấu hình nội bộ, credential hoặc dữ liệu không dành cho client vào thư mục phân phối.

Static assets thường không cần tiến trình ứng dụng liên tục để được phục vụ nếu object storage hoặc CDN đảm nhiệm việc phân phối. Tuy nhiên, việc phát hành chúng vẫn cần versioning, kiểm tra tính toàn vẹn, khả năng cache và phương án quay lại phiên bản trước.

## 5. So sánh các loại artifact

| Loại artifact | Nội dung thường có | Cách sử dụng | Phụ thuộc chính |
|---|---|---|---|
| Tệp thực thi | Binary hoặc bytecode | Chạy trực tiếp hoặc qua runtime | Hệ điều hành, kiến trúc CPU, runtime, thư viện |
| Gói ứng dụng | Binary, thư viện, resource, metadata cài đặt | Cài vào host hoặc runtime hiện có | Package manager, dependency, quyền và layout hệ thống |
| Ảnh container | Layer filesystem và metadata runtime | Pull image rồi tạo container | Container runtime, kiến trúc node, cấu hình và tài nguyên bên ngoài |
| Nội dung tĩnh | HTML, CSS, JS, ảnh, font và file tải xuống | Phục vụ qua web server, object storage hoặc CDN | URL, MIME type, cache, domain và cấu hình phân phối |

Các loại artifact có thể lồng nhau. Một container image có thể chứa binary và package; package có thể chứa nội dung tĩnh; ứng dụng web có thể dùng image để build nhưng output cuối cùng lại được upload lên CDN. Khi thiết kế pipeline, hãy phân biệt artifact đầu ra của từng bước để không nhầm image dùng cho build với tập file thực sự được phát hành.

## 6. Phiên bản, tính bất biến và khả năng truy vết

Artifact cần có định danh rõ ràng. Một cách phổ biến là dùng phiên bản phát hành, build number hoặc commit SHA, kết hợp với checksum/digest. Tag dễ đọc cho con người, còn checksum giúp phát hiện thay đổi nội dung.

Ví dụ metadata cho một lần build có thể ghi:

```yaml
name: orders-api
version: 2.4.1
sourceCommit: 4d2a91c
buildId: ci-1842
artifact:
  type: container-image
  reference: registry.example.com/commerce/orders-api
  digest: sha256:<digest>
```

Metadata này là minh họa cho thông tin truy vết; cấu trúc thực tế tùy hệ thống quản lý artifact. Điều quan trọng là có thể nối artifact với commit nguồn, pipeline run, công cụ build và kết quả kiểm thử.

Quy tắc bất biến có nghĩa artifact sau khi phát hành không bị sửa nội dung tại chỗ. Nếu cần thay đổi, pipeline tạo artifact mới với định danh mới. Không nên build lại một phiên bản đã phát hành rồi ghi đè cùng tag mà không thể phân biệt nội dung. Làm như vậy sẽ khiến môi trường staging và production có thể chạy nội dung khác nhau dù cùng hiển thị một version string.

Để tăng khả năng truy vết, có thể lưu:

- Commit hoặc revision mã nguồn.
- Phiên bản công cụ và dependency phục vụ build.
- Build ID, thời gian và danh tính pipeline.
- Digest/checksum của artifact và chữ ký số nếu có.
- Kết quả test, scan lỗ hổng và kiểm tra policy.
- SBOM (Software Bill of Materials) liệt kê thành phần/phụ thuộc trong artifact.

Khi triển khai, môi trường đích nên tham chiếu artifact đã được build và kiểm tra trước đó. Nếu cần cùng một binary/image đi qua staging rồi production, pipeline promote chính artifact đó thay vì build lại từ source ở mỗi môi trường. Cấu hình theo môi trường được cung cấp ở bước triển khai.

## 7. Bảo mật và chất lượng artifact

Artifact là đầu vào trực tiếp của môi trường chạy, vì vậy pipeline cần kiểm soát cả nguồn gốc lẫn nội dung. Một artifact hợp lệ về định dạng vẫn có thể chứa dependency có lỗ hổng, file thừa, secret hoặc chương trình không đúng với commit dự kiến.

Các kiểm tra thường áp dụng:

- **Kiểm tra nguồn:** chỉ build từ repository, branch/tag và commit được phép; kiểm soát quyền sửa pipeline.
- **Quản lý dependency:** pin phiên bản hoặc checksum khi phù hợp, quét dependency và cập nhật thư viện có lỗ hổng.
- **Secret scanning:** ngăn token, private key và credential lọt vào binary, package, image layer, source map hoặc static bundle.
- **Image/package scanning:** kiểm tra OS package, library, cấu hình mặc định và các thành phần lỗi thời.
- **SBOM và provenance:** lưu danh sách thành phần cùng bằng chứng artifact được tạo bởi pipeline đáng tin cậy.
- **Ký và xác minh:** ký artifact hoặc metadata phát hành, sau đó xác minh chữ ký trước khi triển khai nếu hệ thống hỗ trợ.
- **Quyền registry:** tách quyền push khỏi pull, dùng credential ngắn hạn khi có thể và giới hạn quyền ghi tag phát hành.

Không phải mọi artifact đều cần cùng một bộ kiểm tra. Binary native cần kiểm tra định dạng, kiến trúc và dependency hệ thống; container image cần kiểm tra layer, user, base image và digest; static assets cần kiểm tra nội dung công khai, source map, header và cấu hình cache. Các bước chung như provenance, checksum và secret scanning vẫn hữu ích cho nhiều loại.

## 8. Chọn cách phân phối và triển khai

Loại artifact quyết định một phần cách triển khai:

1. **Tệp thực thi:** chuyển file tới host hoặc VM, xác minh checksum, cấp quyền cần thiết, đặt cấu hình và đăng ký service manager để khởi chạy.
2. **Gói ứng dụng:** publish lên package repository, cài đúng phiên bản trên host, kiểm tra dependency và chạy hook theo quy trình kiểm soát.
3. **Ảnh container:** push image lên registry, triển khai bằng digest hoặc tag bất biến, cấp cấu hình/secret và tài nguyên runtime qua orchestrator.
4. **Nội dung tĩnh:** upload tập output lên object storage hoặc web server, kiểm tra đường dẫn, cập nhật manifest/HTML và điều chỉnh cache/CDN.

Sau khi phân phối, pipeline cần xác minh artifact thực tế đã được nhận đúng. Với binary hoặc package có thể so checksum trên host; với container có thể kiểm tra image digest đang chạy; với static assets có thể tải thử các URL quan trọng và so nội dung/hash. Sau đó mới đánh giá health check, request thực tế và tín hiệu vận hành của ứng dụng.

Rollback cũng khác nhau theo loại artifact. Binary/package có thể cài lại phiên bản trước nếu dữ liệu và runtime tương thích. Container có thể cập nhật workload về digest trước đó. Static assets có thể chuyển entry point hoặc manifest về bản trước, nhưng cần giữ các file cũ đủ lâu để client/cache đang giữ HTML cũ vẫn tải được. Không nên xóa artifact cũ ngay sau phát hành nếu nó còn cần cho rollback hoặc đang được instance sử dụng.

## 9. Ví dụ: pipeline phát hành một ứng dụng web có API

Giả sử hệ thống gồm frontend, `orders-api` và một tác vụ đối soát. Pipeline có thể tạo các đầu ra sau:

| Thành phần | Artifact | Nơi lưu trữ | Cách triển khai |
|---|---|---|---|
| Frontend | Tập HTML/CSS/JS/ảnh tĩnh có hash | Object storage hoặc CDN origin | Upload version mới, xác minh asset, cập nhật entry point |
| `orders-api` | Container image có digest | Container registry | Promote digest đã test, cập nhật workload và health check |
| `reconcile-payments` | Image hoặc package có command chạy job | Registry hoặc package repository | Khởi chạy execution theo lịch, theo dõi trạng thái và kết quả |

Các đầu ra có thể được tạo trong cùng pipeline từ một commit, nhưng được phát hành và rollback theo vòng đời riêng. Ví dụ, thay đổi CSS có thể chỉ cần cập nhật static assets; thay đổi API cần cập nhật container image; thay đổi logic đối soát cần kiểm tra cả job và schema dữ liệu mà nó đọc/ghi.

```mermaid
flowchart TD
    A[Source code va dependency] --> B[CI build va test]
    B --> C[Frontend static bundle]
    B --> D[Orders API image]
    B --> E[Reconciliation job artifact]
    C --> F[Object storage / CDN]
    D --> G[Container registry]
    E --> H[Artifact registry]
    G --> I[Deploy API va health check]
    H --> J[Schedule job va verify execution]
    F --> K[Verify URL, hash va cache]
```

Điểm quan trọng là mỗi artifact phải có phiên bản và bằng chứng kiểm tra riêng. Việc frontend đã upload thành công không chứng minh API đã sẵn sàng; việc image đã pull được không chứng minh job hoàn thành đúng; việc job trả mã thoát 0 cũng cần đối chiếu với kết quả nghiệp vụ.

## 10. Những nhầm lẫn thường gặp

- **Coi source code là artifact triển khai:** source là đầu vào build; môi trường production thường nhận binary, package, image hoặc static output đã được tạo và kiểm tra.
- **Cho rằng container image chứa toàn bộ môi trường:** image không tự chứa secret, dữ liệu bền vững, network policy hoặc cấu hình riêng của production.
- **Dùng tag có thể thay đổi làm định danh duy nhất:** tag thuận tiện nhưng digest mới giúp xác định nội dung chính xác.
- **Build lại khi promote giữa môi trường:** build lại có thể tạo artifact khác; nên promote đúng artifact đã kiểm thử và cấp cấu hình riêng ở bước deploy.
- **Cho rằng static assets không cần versioning:** cache của browser và CDN có thể giữ file cũ; cần hash nội dung, cache policy và thứ tự publish hợp lý.
- **Xóa artifact cũ ngay sau phát hành:** hành động này có thể làm mất khả năng rollback hoặc khiến instance đang chạy không còn nguồn để khôi phục.
- **Đưa secret vào image hoặc bundle:** image và static files có thể được phân phối rộng; secret phải được cấp lúc chạy qua cơ chế quản lý phù hợp.

Khi bàn giao một lần phát hành, hãy ghi rõ loại artifact, phiên bản, digest/checksum, nguồn build, vị trí lưu trữ, môi trường sử dụng và kết quả xác minh. Nhờ vậy, nhóm có thể biết chính xác nội dung nào đang được triển khai, tái sử dụng artifact đã kiểm thử và chọn cách phục hồi phù hợp nếu phát hành gặp lỗi.
