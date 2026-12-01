# Build options, runtime options và ảnh container được tối ưu

Một cấu hình có trong biến môi trường chưa chắc được áp dụng tại thời điểm container khởi động. Keycloak phân biệt những tùy chọn tham gia bước chuẩn bị/build server với những tùy chọn được đọc khi chạy. Nếu nhầm hai nhóm này, một bản triển khai có thể dùng cấu hình cũ, tự thực hiện thêm công việc lúc startup hoặc không khởi động theo kỳ vọng.

Ảnh container được tối ưu giúp chuyển phần chuẩn bị có thể làm trước sang pipeline, tạo artifact nhất quán và giảm công việc tại thời điểm chạy. Mục tiêu không chỉ là startup nhanh hơn, mà còn là biết chính xác mỗi replica đang chạy cùng mã, provider và tập khả năng nào.

Bài học thuộc chương **Dữ liệu và cấu hình**, tập trung vào quy trình đóng gói/vận hành Keycloak production, không phụ thuộc ngôn ngữ hay framework của các ứng dụng tích hợp.

## 1. Ba giai đoạn cần phân biệt

### 1.1. Chuẩn bị artifact và build server

Tại giai đoạn này, pipeline lựa chọn phiên bản Keycloak, database vendor, feature tùy chọn, provider và những tùy chọn được phiên bản đánh dấu là build-time. Keycloak chuẩn bị server theo các lựa chọn đó.

Đây không phải quá trình phát hành token hoặc tạo realm. Nó là một giai đoạn tạo server artifact sẵn sàng để chạy.

### 1.2. Khởi động runtime

Tại runtime, server cần thông tin môi trường thực tế: kết nối database, credential, hostname công khai, thông số proxy và các tùy chọn runtime được hỗ trợ.

Những giá trị này thường khác giữa staging và production, hoặc thay đổi khi rotation credential. Chúng không nên bị đóng cứng vào image chỉ vì có thể biểu diễn bằng `ENV` trong Dockerfile.

### 1.3. Cấu hình dữ liệu của realm/client

Realm, client, role, group, authentication flow và nhiều cấu hình nghiệp vụ danh tính được quản lý trong dữ liệu Keycloak. Đây là một lớp khác với build/runtime options của server.

```mermaid
flowchart LR
    SRC[Phiên bản Keycloak và provider] --> BUILD[Build với các lựa chọn build-time]
    BUILD --> IMG[Image bất biến theo digest]
    IMG --> RUN[Khởi động runtime]
    ENV[Cấu hình và secret của môi trường] --> RUN
    RUN --> DATA[(Database: realm, client, người dùng, quyền)]
```

Một image giống nhau không chứng minh hai môi trường có cùng realm policy. Ngược lại, import cùng realm không chứng minh hai server có cùng feature/provider.

## 2. Phân loại build options và runtime options

Các tùy chọn chính xác cần được kiểm tra theo phiên bản Keycloak đang dùng. Không suy rằng tên bắt đầu bằng `KC_` thì chắc chắn là runtime; biến môi trường chỉ là một cách cấp giá trị.

| Nhóm | Ví dụ thường gặp trong mô hình tương ứng | Lý do phân loại |
|---|---|---|
| Build-time | Database vendor, một số feature, bật khả năng health/metrics theo phiên bản | Tác động tới server được chuẩn bị ở bước build |
| Runtime | Địa chỉ database, username/password, hostname và proxy options được hỗ trợ | Phụ thuộc môi trường chạy |
| Artifact cần có trước build | Provider tùy chỉnh và dependency liên quan | Server cần chuẩn bị với đúng tập artifact |
| Dữ liệu realm | Client, role, authentication flow, identity provider | Thuộc trạng thái/cấu hình danh tính trong dữ liệu |

Ví dụ về ý định:

```text
Build:
  Database vendor = PostgreSQL
  Health capability = enabled theo thiết kế
  Metrics capability = enabled theo thiết kế
  Provider set = phiên bản đã kiểm chứng

Runtime:
  Database endpoint = database của môi trường tương ứng
  Database credential = lấy từ secret manager
  Public hostname = địa chỉ chuẩn của môi trường
  Proxy/TLS configuration = phù hợp topology thực tế
```

### Thay đổi một build option cần một artifact phù hợp

Nếu image đã được build cho một database vendor hoặc một tập feature, không giả định đặt một giá trị khác lúc `start --optimized` sẽ tái cấu hình đầy đủ server.

Tùy phiên bản và tùy chọn, sự không khớp có thể dẫn đến cảnh báo, lỗi hoặc giá trị không có hiệu lực như mong đợi. Quy tắc vận hành là: thay đổi có ý nghĩa build-time phải đi qua bước build và kiểm chứng artifact mới.

Không chỉ quan sát biến môi trường trong manifest rồi kết luận server đã dùng giá trị đó.

## 3. `start`, `start --optimized` và `start-dev`

### `start`

Lệnh chạy production theo mô hình được hỗ trợ có thể kiểm tra hoặc thực hiện bước chuẩn bị cần thiết khi cấu hình build thay đổi. Hành vi cụ thể phụ thuộc phiên bản và trạng thái server artifact.

Điều này thuận tiện trong một số tình huống nhưng không nên trở thành cách vô tình build lại trên từng replica mà không được quản lý. Công việc phát sinh lúc startup có thể ảnh hưởng thời gian khởi động và tính nhất quán triển khai.

### `start --optimized`

Chế độ optimized sử dụng server đã được chuẩn bị và bỏ qua những công việc build/check tương ứng theo cơ chế của phiên bản. Pipeline phải bảo đảm artifact đã được build đúng từ trước.

Nếu thiếu provider hoặc lựa chọn build-time sai, `--optimized` không tự sửa thiết kế. Nó dựa trên giả định người triển khai đang cung cấp đúng server artifact.

### `start-dev`

Development mode phục vụ phát triển và thử nghiệm, với những mặc định/hành vi khác production. Không dùng nó làm đường tắt để tránh cấu hình hostname, TLS, database hoặc các điều kiện production.

Một container khởi động được bằng development mode chưa chứng minh nó đáp ứng yêu cầu vận hành thực tế.

## 4. Ảnh tối ưu cần chứa gì và không nên chứa gì?

### Nên chứa

- Một phiên bản Keycloak đã được chọn và kiểm chứng.
- Server artifact sau bước build với các lựa chọn phù hợp.
- Provider, theme và dependency cần thiết, có nguồn và phiên bản rõ ràng.
- Cấu hình chung không bí mật thực sự thuộc artifact.
- Thông tin truy vết build, kiểm kê dependency hoặc bằng chứng tương ứng theo quy trình tổ chức.

### Không nên đóng gói như cấu hình cố định

- Database password, client secret, token hoặc credential quản trị.
- Private key sản xuất hoặc bản sao lưu nhạy cảm không thuộc thiết kế artifact.
- Database dump hay realm export chứa credential thật.
- Địa chỉ/credential chỉ cần trong bước tải artifact từ kho riêng.
- Cấu hình development tạm thời không phục vụ production.

Image có thể được sao chép, cache hoặc quét ở nhiều nơi. Một secret đã nằm trong layer có thể tiếp tục tồn tại dù một bước Dockerfile sau đó xóa file chứa nó.

Build argument cũng không mặc nhiên là kênh bí mật. Nếu bước build cần truy cập kho riêng, dùng cơ chế cấp secret tạm phù hợp với công cụ build và kiểm tra nó không đi vào layer, log, cache hoặc artifact cuối.

## 5. Ví dụ multi-stage image

Dockerfile minh họa sau cần được cấp `KEYCLOAK_IMAGE` bằng một image reference đã phê duyệt, tốt nhất gắn digest. Cùng một reference được dùng cho cả hai stage để tránh trộn các phiên bản/phần phân phối không tương thích.

```dockerfile
ARG KEYCLOAK_IMAGE

FROM ${KEYCLOAK_IMAGE} AS builder

WORKDIR /opt/keycloak

ENV KC_DB=postgres \
    KC_HEALTH_ENABLED=true \
    KC_METRICS_ENABLED=true

# Nếu có provider tùy chỉnh, COPY artifact đã kiểm chứng vào
# thư mục providers trước lệnh build, với quyền đọc phù hợp.

RUN /opt/keycloak/bin/kc.sh build

FROM ${KEYCLOAK_IMAGE}

COPY --from=builder /opt/keycloak/ /opt/keycloak/

ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
CMD ["start", "--optimized"]
```

Đây là mẫu về trình tự đóng gói, chưa phải toàn bộ cấu hình triển khai production. Các build option minh họa phải được xác nhận là phù hợp với phiên bản đã chọn.

### Vì sao hai stage cùng base reference?

Server được chuẩn bị ở builder cần được chạy trên nền tương thích. Dùng base tag trôi hoặc hai tag khác nhau có thể tạo artifact mà thành phần được build và môi trường chạy không khớp.

Digest giúp xác định nội dung cụ thể. Nó không thay thế kiểm chứng nguồn cung cấp, kiểm thử, cập nhật bảo mật hoặc quản lý vòng đời image.

### Vì sao provider phải có trước build?

Nếu thêm hoặc thay provider sau bước build rồi chạy optimized, phần chuẩn bị server có thể không phản ánh đúng artifact cuối. Thay provider cần trở lại bước build và kiểm thử tương ứng.

Một số quy trình copy/container filesystem có thể làm thay đổi metadata của file provider. Nếu phiên bản phát hiện artifact khác với lúc build, cần bảo đảm quá trình đóng gói giữ trạng thái/metadata nhất quán hoặc dùng cách xử lý được tài liệu phiên bản hỗ trợ. Không bỏ qua cảnh báo về provider chỉ vì nội dung file nhìn có vẻ giống nhau.

### Multi-stage không tự loại bỏ bí mật

Nếu builder chép secret vào `/opt/keycloak` rồi stage cuối copy toàn bộ thư mục đó, secret vẫn được đưa sang image cuối. Cả intermediate image, cache và log build cũng cần được quản lý.

Review đường copy và nội dung artifact, không chỉ kiểm tra số lượng stage trong Dockerfile.

## 6. Runtime configuration được cấp từ môi trường

Ví dụ triển khai có thể cấp các giá trị riêng môi trường như sau. Đây là một đoạn cấu hình minh họa, không phải manifest đầy đủ:

```yaml
args:
  - start
  - --optimized

env:
  - name: KC_HOSTNAME
    value: https://sso.example.com

  - name: KC_DB_URL
    valueFrom:
      secretKeyRef:
        name: keycloak-runtime
        key: database-url

  - name: KC_DB_USERNAME
    valueFrom:
      secretKeyRef:
        name: keycloak-runtime
        key: database-username

  - name: KC_DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: keycloak-runtime
        key: database-password
```

Ví dụ giả định entrypoint là công cụ khởi động Keycloak như trong Dockerfile. Nền tảng thật cần cấu hình thêm mạng, TLS/proxy, volume, tài nguyên, health checks và những thành phần tương ứng.

Tên `Secret` không bảo đảm mọi dữ liệu bên trong được mã hóa và phân quyền đúng. Nền tảng điều phối/secret manager vẫn phải có kiểm soát đọc, audit và chính sách lưu trữ phù hợp.

### Secret rotation không đồng nghĩa process đọc lại ngay

Nếu credential được truyền qua biến môi trường, process đang chạy thường không tự nhận giá trị mới chỉ vì secret store đã thay đổi. Cần biết cơ chế reload/restart và vòng đời connection pool.

Với file mount hoặc secret agent cũng vậy: file đổi không chứng minh Keycloak tự đọc lại mọi tùy chọn. Dùng phương thức được hỗ trợ và kiểm chứng hành vi cụ thể.

### Không cần rebuild chỉ để thay một runtime secret

Tách đúng runtime secret giúp rotation credential không buộc phát hành một image chứa bí mật mới. Tuy nhiên, rollout/reload phù hợp vẫn có thể cần thiết để process nhận giá trị mới.

## 7. Một image hay nhiều image cho nhiều môi trường?

Một image có thể được promote từ thử nghiệm sang production nếu các môi trường dùng cùng lựa chọn build-time, phiên bản và tập provider. Các giá trị runtime và dữ liệu realm vẫn được cấp riêng.

Nếu môi trường cần database vendor hoặc tập feature khác nhau, cần artifact build phù hợp. Không dùng khẩu hiệu “một image cho mọi nơi” để bỏ qua khác biệt build-time có thật.

Một bản kê artifact có thể ghi:

| Thuộc tính | Ý nghĩa |
|---|---|
| Base image digest | Nội dung Keycloak gốc đã dùng |
| Server build options | Các lựa chọn tham gia chuẩn bị server |
| Provider/theme version | Tập artifact bổ sung |
| Image digest đầu ra | Định danh artifact được triển khai |
| Test evidence | Kết quả startup, flow và tích hợp đã kiểm chứng |
| Runtime contract | Nhóm tùy chọn/secret cần được cấp khi chạy |

Không ghi giá trị credential thật vào bản kê. Runtime contract mô tả điều kiện cần, không trở thành nơi chứa secret.

## 8. Tránh nhầm lẫn do nhiều nguồn cấu hình

Keycloak có thể nhận cấu hình từ tham số lệnh, biến môi trường, file cấu hình và những cơ chế được phiên bản hỗ trợ. Giá trị hiệu lực phụ thuộc thứ tự ưu tiên và, với build options, trạng thái đã được chuẩn bị.

Những lỗi thường gặp:

- Dockerfile có một giá trị, manifest có giá trị khác và người review chỉ nhìn một nơi.
- Tham số command line ghi đè cấu hình mà đội vận hành tưởng đang dùng.
- Một biến build-time được thêm ở runtime nhưng artifact chưa được rebuild.
- Mount volume lên một thư mục lớn làm che khuất nội dung server/config/provider trong image.
- Template triển khai thêm development option ngoài ý muốn.

Duy trì một nguồn ý định rõ ràng cho từng nhóm cấu hình và kiểm tra giá trị hiệu lực trong môi trường kiểm soát. Có thể dùng công cụ hiển thị cấu hình mà phiên bản cung cấp, nhưng phải rà soát/che dữ liệu nhạy cảm trong output thay vì mặc định mọi thứ đều an toàn để đưa vào log.

Không in toàn bộ biến môi trường hoặc mọi file cấu hình để chẩn đoán một lỗi startup đơn lẻ.

## 9. Tối ưu image và hardening container là hai công việc liên quan

Bước `build` và `--optimized` không tự thực hiện mọi yêu cầu bảo vệ container.

Cần đánh giá riêng:

- Process chạy bằng user không đặc quyền phù hợp với base image.
- Quyền đọc/ghi của artifact, secret mount và thư mục runtime.
- Capability, privilege escalation và những quyền container không cần.
- Cổng được xuất bản và nguồn có thể truy cập.
- Volume và filesystem writable thực sự cần cho phiên bản/cấu hình.
- Tài nguyên, startup timeout và cơ chế dừng process.

Không bật read-only filesystem rồi giả định mọi đường ghi đã được loại bỏ. Xác định các đường tạm/runtime cần thiết và kiểm thử, tránh cấp quyền ghi cho toàn bộ image chỉ để sửa một lỗi nhỏ.

Image có khai báo cổng không tự tạo firewall. Ngược lại, không có khai báo cổng cũng không chứng minh process không nhận kết nối nếu nền tảng vẫn route tới nó.

### Health và metrics

Bật khả năng health/metrics trong build không đồng nghĩa phải công bố endpoint đó ra Internet. Listener, interface và route cần được bảo vệ theo thiết kế của phiên bản.

Probe phải gọi đúng endpoint/cổng đang phục vụ và phù hợp vòng đời startup. Một liveness probe quá sớm có thể liên tục giết server đang khởi động hợp lệ; một probe quá lỏng có thể báo khỏe khi server chưa sẵn sàng nhận lưu lượng.

## 10. Quy trình CI/CD cho optimized image

### Bước 1: Chọn đầu vào có thể truy vết

Chốt phiên bản/base digest, tập provider và build options. Không lấy ngẫu nhiên tag trôi hoặc provider không có nguồn trong mỗi lần build.

### Bước 2: Chuẩn bị artifact

Xác minh nội dung, dependency và quyền file cần thiết. Đảm bảo không đưa database dump, file export chứa credential hoặc secret của môi trường vào build context ngoài nhu cầu.

Một file bị loại khỏi image cuối nhưng vẫn được gửi vào build context có thể đã đi qua hệ thống build/cache. Giới hạn context và dùng cơ chế ignore phù hợp.

### Bước 3: Build và ghi nhận kết quả

Chạy bước chuẩn bị Keycloak theo đúng tập tùy chọn, tạo image và ghi digest đầu ra. Kiểm tra log theo mục tiêu, không bật debug có thể làm lộ credential ngoài ý muốn.

### Bước 4: Kiểm thử image bằng runtime configuration thử nghiệm

Dùng secret và database thử riêng. Khởi động bằng optimized mode để kiểm tra chính artifact sẽ được triển khai, thay vì dùng một lệnh khác âm thầm build lại rồi kết luận image đúng.

### Bước 5: Kiểm chứng chức năng và phụ thuộc

Kiểm thử startup, kết nối database/TLS, hostname/issuer, provider, login, MFA, token và các flow quan trọng. Với thay đổi ảnh hưởng schema, đưa migration vào kế hoạch nâng cấp được hỗ trợ.

### Bước 6: Promote cùng artifact

Triển khai digest đã kiểm chứng. Đảm bảo mọi replica cùng digest và đúng runtime contract của môi trường, không rebuild riêng trên từng node.

### Bước 7: Theo dõi rollout

Quan sát startup, readiness, lỗi kết nối, issuer, provider và những lần lấy token mới. Xác nhận replica cũ được dừng đúng cách và không có một nhóm chạy artifact ngoài kế hoạch.

## 11. Ma trận kiểm chứng build/runtime

| Thay đổi | Cách xử lý dự kiến | Điều cần kiểm chứng |
|---|---|---|
| Database password | Cập nhật secret/runtime theo cơ chế được hỗ trợ | Kết nối mới dùng credential mới, không chỉ pool cũ còn sống |
| Public hostname | Cập nhật runtime và kế hoạch quan hệ tin cậy liên quan | Discovery, issuer, redirect và phía client/API |
| Database vendor | Build artifact phù hợp và kế hoạch dữ liệu riêng | Driver/cấu hình/build khớp, dữ liệu được chuyển theo quy trình |
| Tập feature build-time | Rebuild | Feature hiệu lực đúng trên image mới |
| Thêm/thay provider | Đưa artifact trước build rồi rebuild | Startup, flow liên quan và metadata artifact |
| Cập nhật theme | Đóng gói/kiểm thử theo kiểu theme và quy trình tương ứng | Rendering, CSP, tài nguyên và các flow |
| Chỉ đổi role/client trong realm | Quản lý dữ liệu/configuration phù hợp | Quyền và hành vi token, không suy từ image digest |
| Cập nhật phiên bản Keycloak | Image mới cùng kế hoạch nâng cấp | Schema, provider, compatibility và phục hồi |

Tập tùy chọn nào là build-time phải dựa trên phiên bản thật. Bảng này giúp đặt câu hỏi đúng, không thay thế kiểm tra tùy chọn được hỗ trợ.

## 12. Rollback không chỉ là đổi image tag

Nếu rollout chỉ thay một thành phần runtime không làm đổi dữ liệu/schema, phương án quay lại có thể đơn giản hơn. Nếu phiên bản mới đã cập nhật schema hoặc dữ liệu, chạy lại image cũ có thể không được hỗ trợ hoặc không an toàn.

Kế hoạch rollback cần xét:

- Đường nâng cấp và khả năng tương thích giữa các phiên bản.
- Migration nào đã thực hiện và tác động đến dữ liệu.
- Provider/theme có tương thích với image cũ không.
- Runtime secret hoặc hostname đã thay đổi chưa.
- Các thay đổi thu hồi credential/quyền có được giữ lại không.

Không để rollback image kéo theo khôi phục cấu hình chứa secret đã bị lộ. Không coi restore database cũ là một thao tác vô hại vì nó có thể làm mất thay đổi bảo mật gần đây hoặc làm sống lại credential cũ.

Nếu cần restore, phải có RPO, môi trường, thứ tự và kiểm chứng rõ ràng. Thực hiện theo quy trình khôi phục đã được thử, thay vì ứng biến bằng cách trộn image cũ với database mới.

## 13. Chẩn đoán các lỗi thường gặp

### “Đã đổi biến môi trường nhưng server vẫn dùng lựa chọn cũ”

Xác định đó là build option hay runtime option, xem nguồn cấu hình ghi đè và artifact đã được chuẩn bị với giá trị nào. Nếu thuộc build-time, tạo image mới theo quy trình thay vì sửa thêm nhiều biến không rõ hiệu lực.

### “Optimized mode không nhận provider mới”

Kiểm tra provider có tồn tại trước bước build không, image cuối có copy đúng server artifact không và metadata file có giữ được trạng thái cần thiết không. Không thêm provider trực tiếp vào container đang chạy rồi coi đó là phát hành hoàn chỉnh.

### “Mỗi replica khởi động khác nhau”

So sánh image digest, build provenance, runtime contract và volume mount. Tag giống nhau không chắc có cùng nội dung nếu registry tag bị cập nhật.

### “Image nhỏ hơn nhưng không khởi động”

Kiểm tra quá trình thu gọn có bỏ file, quyền hoặc thành phần runtime cần thiết không. Không thay base image hoặc cắt thư mục theo phỏng đoán chỉ để giảm dung lượng.

### “Build thành công nhưng không kết nối được database”

Build không chứng minh endpoint, credential, TLS, firewall, schema hoặc pool runtime đúng. Kiểm tra tầng kết nối thực tế và không đưa secret production vào build để làm cho phép thử build vượt qua.

### “Health đã bật nhưng probe lỗi”

Kiểm tra đúng cổng/interface/path, thời điểm readiness và chính sách mạng. Việc bật khả năng không tự cấu hình đường probe của orchestrator.

### “Start chạy được nhưng optimized start lỗi”

Có thể lệnh không optimized đã thực hiện phần chuẩn bị mà artifact thiếu. Kiểm tra build pipeline và thử lại chính optimized image từ môi trường sạch, tránh dựa vào trạng thái đã bị thay đổi của một container cũ.

## 14. Ví dụ pipeline cho nền tảng học tập

Một nền tảng dùng cùng database vendor và provider ở staging/production. Pipeline tạo một image với:

- Phiên bản Keycloak và base digest đã chọn.
- Các provider cần thiết được đặt trước bước build.
- Khả năng health/metrics theo thiết kế.
- Không có credential, realm export nhạy cảm hoặc hostname production đóng cứng.

Image được khởi động ở staging bằng `start --optimized`, dùng database/secret thử và hostname staging. Sau kiểm thử, cùng digest được promote sang production với runtime configuration riêng.

Trong một lần thay provider, đội chỉ copy file vào stage cuối. Kiểm thử optimized phát hiện server artifact không được chuẩn bị với provider đó. Đội sửa thứ tự đóng gói rồi rebuild, thay vì cho production tự chạy một lệnh build khi khởi động.

Trong một lần rotation database password, không có image mới được tạo. Secret được cập nhật và workload được thực hiện cơ chế nhận cấu hình mới theo kế hoạch. Phép thử mở kết nối mới xác nhận credential mới hoạt động; pool cũ không được dùng làm bằng chứng duy nhất.

## 15. Tiêu chí hoàn thành

Một optimized image và quy trình vận hành phù hợp cần có bằng chứng rằng:

- Build options và runtime options đã được phân loại theo phiên bản.
- Provider và artifact cần thiết có trước bước build.
- Image được nhận diện bằng nội dung cụ thể và có nguồn có thể truy vết.
- Secret môi trường không nằm trong layer, log, cache hoặc artifact ngoài thiết kế.
- Server được kiểm thử bằng chính chế độ optimized dự kiến dùng khi triển khai.
- Runtime configuration, TLS/database, hostname và health checks được kiểm chứng riêng.
- Mọi replica chạy đúng digest và không tự thay artifact ngoài pipeline.
- Rollback/nâng cấp xét cả schema, dữ liệu và thay đổi bảo mật gần đây.

Ranh giới build/runtime rõ ràng giúp mỗi image mô tả đúng khả năng của server, còn mỗi môi trường cung cấp đúng cấu hình và credential cần để chạy. Tối ưu startup chỉ là một kết quả của quá trình đóng gói có thể kiểm soát và kiểm chứng này.