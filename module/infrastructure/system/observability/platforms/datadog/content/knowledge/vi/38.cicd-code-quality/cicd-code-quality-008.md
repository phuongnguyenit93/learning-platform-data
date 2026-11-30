# Source Code Integration và điều hướng từ telemetry đến mã

Một lỗi ở `CouponPolicy.java:84` có thể rất dễ hiểu khi mở đúng phiên bản file, nhưng lại gây nhầm lẫn nếu người điều tra mở nhánh `main` vừa thay đổi. Trong lúc triển khai cuốn chiếu, hai phiên bản ứng dụng còn có thể cùng tạo lỗi với số dòng khác nhau. Đường dẫn đến mã chỉ có giá trị khi nó đưa người đọc về đúng repository, commit và vị trí liên quan đến telemetry đang xem.

Source Code Integration của Datadog kết nối dữ liệu quan sát với repository để hỗ trợ xem mã liên quan khi điều tra lỗi, profile chậm và các vấn đề khác. Mục tiêu là rút ngắn thao tác tìm đúng mã từ bằng chứng vận hành. [Tổng quan Source Code Integration](https://docs.datadoghq.com/source_code/).

Bài học sử dụng dịch vụ Java `checkout-api` trong một repository minh họa `example-shop/commerce`. Những tên, lỗi và đường dẫn dưới đây phục vụ giải thích; không yêu cầu kết nối tài khoản hay triển khai ứng dụng thật để đọc bài.

## 1. Hiểu ba phần tạo nên một liên kết đúng

Một đường điều hướng từ telemetry đến mã cần nối được ba nhóm thông tin:

| Nhóm thông tin | Vai trò | Câu hỏi cần xác nhận |
| --- | --- | --- |
| Repository | Xác định nơi lưu mã | Có đúng dự án và đúng SCM instance không? |
| Commit của artifact | Xác định phiên bản mã đã tạo dữ liệu | Hash này có thuộc artifact đang chạy không? |
| File và dòng hoặc vị trí hàm | Xác định phần mã liên quan | Vị trí này có tồn tại tại commit đó không? |

Ngoài ra còn cần khả năng truy cập repository. Một hash đúng không làm người dùng có quyền đọc repository riêng tư, và một integration đã cài không tự tạo ra commit metadata cho mọi ứng dụng.

Có thể hình dung luồng liên kết như sau:

```mermaid
flowchart LR
    A["Trace, lỗi, profile hoặc test"] --> B["Repository + commit"]
    A --> C["Stack frame hoặc vị trí mã"]
    B --> D["File đúng phiên bản"]
    C --> D
    E["Kết nối SCM và quyền đọc"] --> D
    D --> F["Đọc mã và tiếp tục điều tra"]
```

Sơ đồ mô tả các điều kiện cần kiểm chứng, không có nghĩa mọi loại telemetry đều chứa stack frame. Một metric CPU chỉ cho biết tài nguyên đang bận; để chuyển tới một hàm cụ thể thường cần thêm profile hoặc bằng chứng ở cấp mã.

### Liên kết và đoạn mã xem trước

Datadog phân biệt code snippets, hiển thị đoạn mã ngay trong giao diện, với context links đưa người dùng tới file, Git blame hoặc commit trong SCM. Khả năng này có mặt ở các sản phẩm liên quan, với yêu cầu dữ liệu đầu vào riêng. [Code Snippets and Context Links](https://docs.datadoghq.com/source_code/snippets-and-links/).

Cần nghiệm thu hai thao tác riêng: liên kết có mở đúng vị trí không, và đoạn xem trước có thể được hiển thị trong Datadog không. Chỉ thấy một nút dẫn về repository chưa chứng minh stack frame đã được ánh xạ chính xác đến một dòng mã.

## 2. Bảo toàn quan hệ giữa artifact và commit

Trong ví dụ, nhóm build artifact từ commit A, gắn phiên bản phát hành `2026.11.29.1` và triển khai lên production. Sau đó repository đã có commit B. Khi lỗi do artifact A phát sinh, liên kết cần dẫn tới mã ở A dù `main` đang trỏ sang B.

```text
Commit A → artifact A → instance A → lỗi A
Commit B → artifact B → instance B → lỗi B
```

`A` và `B` là ký hiệu trong bài. Khi cấu hình thực tế phải dùng hash Git đầy đủ của commit tương ứng.

| Tình huống | Metadata cần phản ánh | Cách làm dễ sai |
| --- | --- | --- |
| Triển khai artifact A sau khi nhánh đã tiến tới B | Commit dùng để build A | Lấy HEAD mới nhất lúc deploy |
| Rollback về artifact cũ | Commit của artifact được rollback | Giữ biến commit từ lần deploy mới nhất |
| Hai phiên bản cùng hoạt động | Mỗi instance mang metadata của artifact riêng | Gán chung SHA cho mọi instance theo service |
| Build lại cùng mã nhưng cấu hình build khác | Commit đúng cùng thông tin artifact để phân biệt | Giả định SHA đủ giải thích mọi khác biệt binary |
| Đổi tên hoặc di chuyển file sau lần phát hành | Đường dẫn ở commit của lần phát hành | Mở vị trí mới ở nhánh hiện tại |

Service, env và version vẫn hữu ích để khoanh vùng, nhưng tên version do nhóm chọn không tự trở thành Git SHA. Một bản phát hành có thể dùng tên nghiệp vụ; cần duy trì quan hệ rõ ràng từ bản phát hành đến artifact và commit.

Thông tin Git nên được lấy ở bước build rồi đi cùng artifact sang các môi trường. Cách làm này giúp staging và production dùng cùng nguồn mã đã kiểm tra, thay vì mỗi môi trường tự đoán từ repository tại thời điểm deploy.

Datadog hỗ trợ đưa dữ liệu repository và commit vào build artifact để SDK đọc và gắn `git.repository_url`, `git.commit.sha` vào span; cách nhúng phụ thuộc SDK. [Service Mapping for Source Code Integration](https://docs.datadoghq.com/source_code/service-mapping/).

## 3. Kết nối repository qua SCM integration

Bước kết nối SCM giải quyết việc Datadog nhận diện và truy cập repository phục vụ tính năng nguồn mã. Nó khác với bước gắn Git metadata vào telemetry. Thực hiện một bước không thay thế bước còn lại.

Datadog có các integration SCM cho GitHub, GitLab, Azure DevOps và Bitbucket với phạm vi SaaS/on-premises khác nhau. Cần kiểm tra provider, loại instance và Datadog site thực tế theo bảng hỗ trợ hiện hành trước khi chọn phương án. [SCM Providers](https://docs.datadoghq.com/source_code/source-code-management/).

Với repository minh họa trên GitHub, lộ trình thiết lập nên bắt đầu từ GitHub integration trong Datadog, chọn tài khoản hoặc organization, xác định tính năng nguồn mã cần dùng, rồi cài hoặc cập nhật GitHub App cho đúng repository. Integration GitHub có nhiều nhóm tính năng; chỉ nhận được repository events chưa chứng minh phần truy cập mã đã được thiết lập. [GitHub integration](https://docs.datadoghq.com/integrations/github/).

Trước khi kiểm tra trên telemetry, ghi rõ các giá trị:

```text
Datadog organization: organization sẽ điều tra checkout-api
SCM provider: GitHub
SCM instance: github.com
Repository: example-shop/commerce
Phạm vi triển khai thử: checkout-api / staging
Kết quả mong đợi: mở file tại commit của artifact đang chạy
```

Đây là bản mô tả phạm vi do nhóm lập, không phải file cấu hình được Datadog tự đọc. Khi dùng GitHub Enterprise hoặc SCM self-hosted, URL instance và khả năng kết nối phải được xác nhận thêm theo hướng dẫn của provider.

### Tách ba loại quyền và dữ liệu

| Lớp | Cần xác nhận | Không nên dùng làm bằng chứng thay thế |
| --- | --- | --- |
| Kết nối của integration/App | App được cài đúng nơi và cho phép tính năng nguồn mã cần thiết | Một repository khác trong cùng organization đã hoạt động |
| Metadata trên dữ liệu quan sát | Repository và commit của event khớp artifact | App đã kết nối thành công |
| Truy cập khi người dùng mở mã | Người điều tra có thể truy cập repository và hoàn thành kết nối xem trước nếu được yêu cầu | Người quản trị khác mở được file |

Chọn phạm vi repository và quyền theo chức năng đang thiết lập, theo các yêu cầu được integration hiển thị. Không bật các tính năng tự động nhận xét pull request hoặc hành động trên mã chỉ để kiểm tra một liên kết đọc file.

Đối với code snippets, hướng dẫn Datadog mô tả bước **Connect to preview** và có thể yêu cầu người dùng ủy quyền với SCM trong lần đầu cho repository. Nếu liên kết hoạt động nhưng preview chưa hiện, hãy kiểm tra lớp này trước khi đổi commit metadata. [Cách mở code snippets và context links](https://docs.datadoghq.com/source_code/snippets-and-links/).

## 4. Đưa metadata của bản build vào ứng dụng

Bắt đầu từ một service có APM hoạt động và đang nhận span. Nếu chưa có dữ liệu ứng dụng, một kết nối SCM không tự tạo ra trace để điều tra.

Với ứng dụng Java, Datadog hỗ trợ các cách như nhúng Git properties trong artifact hoặc cung cấp biến môi trường `DD_GIT_*`. Với Spring Boot, tracer có thể đọc `git.properties` được tạo trong quá trình build theo cấu hình phù hợp. Cần kiểm tra điều kiện phiên bản và mô hình triển khai trong hướng dẫn Java. [Nhúng Git information vào Java build artifacts](https://docs.datadoghq.com/source_code/service-mapping/java/).

### 4.1. Ví dụ cấp metadata tại runtime

Giả sử hệ thống phát hành đã lưu `ARTIFACT_COMMIT_SHA` và `ARTIFACT_REPOSITORY_URL` cùng artifact. Đoạn Bash sau minh họa việc chuyển chúng vào môi trường ứng dụng đã được instrument:

```bash
: "${ARTIFACT_COMMIT_SHA:?Missing commit recorded for this artifact}"
: "${ARTIFACT_REPOSITORY_URL:?Missing repository recorded for this artifact}"

export DD_GIT_COMMIT_SHA="$ARTIFACT_COMMIT_SHA"
export DD_GIT_REPOSITORY_URL="$ARTIFACT_REPOSITORY_URL"

# Khởi chạy ứng dụng bằng entrypoint đã được cấu hình APM của dự án.
```

Hai biến `ARTIFACT_*` là quy ước của ví dụ, không phải biến mà Datadog tự phát hiện. CI hoặc hệ thống phát hành phải cung cấp chúng từ bản build đang triển khai. Cũng không đặt API key của công cụ CI vào hai biến này; chúng chỉ mang thông tin nguồn mã.

Datadog mô tả `DD_GIT_COMMIT_SHA` và `DD_GIT_REPOSITORY_URL` là cách gắn thông tin tương ứng lên APM spans khi dùng cấu hình hỗ trợ. Phải đưa giá trị build sang môi trường runtime, nơi SDK của ứng dụng đọc được. [Tag telemetry bằng Git environment variables](https://docs.datadoghq.com/source_code/service-mapping/other/).

Sau khi triển khai thử, chọn một span mới để kiểm tra thuộc tính thực tế. Chỉ thấy biến trong cấu hình deployment chưa chứng minh tracer đã đọc hoặc metadata đã đi tới Datadog.

### 4.2. Nhúng metadata vào artifact thay vì suy ra lúc khởi động

Một bản triển khai có thể không chứa Git executable hoặc thư mục `.git`, và điều đó không ngăn nhóm truyền metadata đã ghi ở build. Artifact chỉ cần mang đúng thông tin để cơ chế instrument tương ứng đọc hoặc được hệ thống phát hành cấp lại thông tin đó một cách nhất quán.

Có thể thiết kế hợp đồng build như sau:

```text
artifact: checkout-api / bản phát hành 2026.11.29.1
repository: https://github.com/example-shop/commerce
commit: hash đầy đủ của commit được build
source-subdirectory: services/checkout
build-identity: định danh build hoặc digest của artifact
```

Đây là thông tin minh họa trong hồ sơ phát hành, không phải cấu trúc file chung mà mọi SDK Datadog tự đọc. Cách chuyển sang `git.properties`, biến môi trường hoặc cơ chế khác phải theo ngôn ngữ và SDK đã chọn.

Ưu điểm của hợp đồng này là có thể đối chiếu từ instance → artifact → commit. Nếu image được retag nhưng không được build lại, Git metadata vẫn theo artifact. Nếu mã được build lại từ commit khác nhưng tên image không đổi, hồ sơ phải làm lộ khác biệt đó thay vì dựa vào một tên tag có thể thay đổi.

### 4.3. Khi dùng OpenTelemetry SDK

Với OpenTelemetry SDK, hướng dẫn Datadog dùng resource attributes `vcs.repository.url.full` và `vcs.ref.head.revision`. Cần xác nhận dữ liệu OpenTelemetry đã tới Datadog và SDK đọc cấu hình resource tương ứng; không giả định biến dành cho Datadog SDK sẽ tự áp dụng cho mọi OpenTelemetry SDK. [Git information với OpenTelemetry SDKs](https://docs.datadoghq.com/source_code/service-mapping/opentelemetry/).

| Cơ chế instrument thực tế | Điểm kiểm tra khi thêm metadata |
| --- | --- |
| Datadog SDK | Chọn hướng dẫn của ngôn ngữ và mô hình triển khai |
| OpenTelemetry SDK | Resource attributes được đưa vào resource thật và đi qua pipeline export |
| Datadog SDK có sử dụng OpenTelemetry API | Xác định SDK đang thực hiện instrument/export trước khi chọn cấu hình |

Ở bước nghiệm thu, nhìn vào telemetry đã nhận và kết quả điều hướng. Việc manifest có một khóa cấu hình là đầu vào, còn span có metadata đúng và liên kết hoạt động mới là bằng chứng của luồng dữ liệu.

## 5. Đồng bộ Git metadata trong CI khi cần

Ngoài gắn metadata lên span, một số luồng thiết lập cần đồng bộ thông tin repository và file để tạo liên kết. Datadog mô tả `datadog-ci git-metadata upload` như một lựa chọn cho đường tích hợp thủ công; dữ liệu gồm URL repository, SHA và danh sách đường dẫn file được Git theo dõi. Cần thực hiện cho commit cần đồng bộ. [Đường tích hợp metadata thủ công](https://docs.datadoghq.com/source_code/source-code-management/).

Ví dụ dưới dùng CLI đã được cài trong môi trường CI, Git có trong PATH và lệnh chạy tại checkout cần báo cáo. `DD_API_KEY` phải được CI cấp từ secret; site minh họa cần đổi theo organization đích.

```bash
export DD_SITE=datadoghq.com

git rev-parse --verify HEAD

datadog-ci git-metadata upload \
  --repository-url https://github.com/example-shop/commerce
```

Theo tài liệu CLI, `--repository-url` cho phép thay URL suy ra từ remote. Công cụ cần chạy trong repository Git và dùng `DD_API_KEY` cùng cấu hình site phù hợp. [Lệnh git-metadata của datadog-ci](https://github.com/DataDog/datadog-ci/blob/master/packages/base/src/commands/git-metadata/README.md).

Dùng URL chuẩn, không kèm thông tin xác thực. Trong monorepo, URL này vẫn là repository `commerce`, không phải đường dẫn trình duyệt tới riêng `services/checkout`. Thư mục service là phần đường dẫn mã bên trong repository.

Cần phân biệt các kết quả của bước CI:

| Kết quả đã xác nhận | Điều chưa tự được xác nhận |
| --- | --- |
| CLI đã đồng bộ metadata của checkout | Artifact triển khai có cùng commit |
| Runtime có Git tags đúng | Người dùng có quyền mở repository riêng tư |
| Kết nối SCM đọc được repository | Stack frame chứa đủ vị trí file/dòng |
| Liên kết mở được file | File được mở đúng revision và dòng tương ứng |

Không biến upload metadata thành bước thay thế cấu hình APM. Nếu ứng dụng vẫn gửi SHA sai, đồng bộ đúng commit ở CI cũng không sửa được danh tính trên telemetry mới.

### Giữ đúng ngữ cảnh checkout

Trước bước đồng bộ, xác nhận checkout là commit của artifact sẽ build hoặc đã build. Tránh chạy lệnh từ một repository công cụ ở job phát hành rồi báo metadata đó cho ứng dụng khác.

Với shallow clone, checkout đặc biệt hoặc provider chưa được hỗ trợ đầy đủ, hãy kiểm tra giới hạn công cụ và dữ liệu nó báo cáo. Không coi việc lệnh kết thúc không lỗi là bằng chứng mọi commit lịch sử đều đã có trong Datadog. Chọn một commit và file cụ thể để đối chiếu với telemetry của bản tương ứng.

## 6. Ánh xạ vị trí mã, đặc biệt trong monorepo

Ngay cả khi repository và commit đều đúng, đường dẫn vẫn có thể không khớp. Ví dụ repository minh họa có cấu trúc:

```text
commerce/
  services/
    checkout/
      src/main/java/com/example/shop/CouponPolicy.java
    catalog/
      src/main/java/com/example/shop/CouponPolicy.java
  web/
    src/checkout/CouponPanel.tsx
```

Tên `CouponPolicy.java` xuất hiện ở hai service. Một stack frame chỉ có tên file mà không đủ ngữ cảnh không cho phép người điều tra tự chọn ngẫu nhiên. Cần đối chiếu package, service, đường dẫn trong repository và commit của bản build.

Trong môi trường build, đường dẫn có thể là:

```text
/work/agent/job-42/commerce/services/checkout/src/main/java/...
```

Trong repository, đường dẫn cần tìm bắt đầu từ thư mục được Git theo dõi:

```text
services/checkout/src/main/java/com/example/shop/CouponPolicy.java
```

Đường dẫn workspace của runner không phải URL SCM. Tương tự, vị trí file bên trong image không nhất thiết giống cấu trúc nguồn ở repository. Đây là lý do cần kiểm tra liên kết thực tế thay vì chỉ so sánh tên file.

Một lần nghiệm thu nên có file đã đổi tên giữa hai commit. Ví dụ ở A file là `CouponPolicy.java`, ở B chuyển thành `CouponValidator.java`. Nếu lỗi từ A mở được file cũ tại A, liên kết đang phản ánh lịch sử đúng. Nếu nó cố mở tên mới ở B, cần xem lại revision được chọn.

### Mã được sinh hoặc biến đổi

Không phải mọi frame đều trỏ thẳng về một file nguồn do nhóm viết. Code generation, transpilation và minification tạo thêm một lớp ánh xạ. Cần nhận diện loại artifact và dữ liệu hỗ trợ tương ứng trước khi quy lỗi cho SCM integration.

Với Node.js được transpile, hướng dẫn Datadog yêu cầu tạo và phát hành source maps cùng ứng dụng, đồng thời dùng `--enable-source-maps` khi chạy Node.js để code links và snippets hoạt động. [Source mapping cho Node.js](https://docs.datadoghq.com/source_code/service-mapping/nodejs/).

Với mã thư viện bên ngoài, repository và commit của ứng dụng có thể không chứa file ở frame đó. Hãy bắt đầu từ một frame thuộc mã ứng dụng mà nhóm kiểm soát; việc frame của dependency không mở trong repository ứng dụng chưa chứng minh kết nối toàn bộ bị hỏng.

## 7. Điều tra một lỗi từ telemetry đến dòng mã

Giả sử ở staging xuất hiện lỗi minh họa:

```text
IllegalArgumentException: Coupon rule is incomplete
  at com.example.shop.CouponPolicy.evaluate(CouponPolicy.java:84)
  at com.example.shop.CheckoutService.create(CheckoutService.java:132)
```

Trước khi đọc dòng 84, khoanh vùng dữ liệu: `service=checkout-api`, môi trường staging, khoảng thời gian sau phát hành và phiên bản đang kiểm tra. Mở một lỗi hoặc trace cụ thể; không suy ra mọi event trong một nhóm đều cùng artifact khi đang có nhiều phiên bản.

Error Tracking nhóm các lỗi tương tự thành issue dựa trên fingerprint từ những thuộc tính như loại lỗi, thông điệp hoặc stack trace. Vì vậy, khi kiểm tra revision, chọn event đại diện cần điều tra trong issue thay vì chỉ đọc tiêu đề tổng hợp. [Error Tracking Explorer](https://docs.datadoghq.com/error_tracking/explorer/).

Quy trình cho ví dụ:

1. Chọn một event có lỗi từ instance đang chạy artifact A.
2. Kiểm tra Git metadata trên dữ liệu liên quan, đối chiếu với hồ sơ phát hành A.
3. Chọn frame `CouponPolicy.evaluate` thuộc service cần điều tra.
4. Dùng liên kết file hoặc preview mà giao diện cung cấp.
5. Khi mở SCM, xác nhận URL hoặc trình chọn revision đang ở commit A.
6. Đọc điều kiện ở dòng liên quan và các dòng xung quanh, rồi quay lại telemetry để kiểm tra giả thuyết.

Ở bước cuối, liên kết đến mã giúp định hướng nhưng không tự chứng minh nguyên nhân. Ví dụ dòng ném exception có thể là nơi phát hiện dữ liệu thiếu, trong khi nguồn dữ liệu sai đến từ dependency hoặc cấu hình. Cần kết hợp trace, log và ngữ cảnh request phù hợp để phân biệt.

### Dùng file, commit và blame đúng mục đích

| Thao tác | Dùng để làm gì | Giới hạn suy luận |
| --- | --- | --- |
| Xem file tại revision | Đọc logic thực tế của bản phát hành | Không cho biết dữ liệu đầu vào trong request lỗi |
| Xem commit | Hiểu thay đổi trong một lần sửa | Thay đổi gần thời điểm lỗi chưa đủ chứng minh quan hệ nhân quả |
| Xem Git blame | Xem lịch sử dòng mã | Người sửa dòng gần nhất chưa chắc là người tạo nguyên nhân lỗi |
| Xem đoạn mã trong Datadog | Đọc nhanh ngữ cảnh mà không chuyển trang | Khi cần hiểu luồng rộng hơn, vẫn phải đọc thêm mã liên quan |

Giữ đường điều tra dựa trên bằng chứng: event nào, artifact nào, commit nào, frame nào và giả thuyết nào đã được kiểm tra. Điều này giúp người khác tiếp tục mà không phải bắt đầu lại từ một ảnh chụp lỗi thiếu revision.

## 8. Áp dụng cho profile, test và lỗi frontend

Các sản phẩm có thể dùng cùng thông tin nguồn mã nhưng vẫn cần dữ liệu riêng để xác định vị trí. Không lấy việc một link trong APM hoạt động làm bằng chứng mọi loại dữ liệu đã được cấu hình đầy đủ.

### 8.1. Từ profile đến hàm cần đọc

Trong Continuous Profiler, chọn service, env, version và khoảng thời gian phù hợp trước khi đọc flame graph. Flame graph cho biết phân bố công việc theo các frame; cách đọc phụ thuộc loại profile đang xét. [Tìm và xem profile](https://docs.datadoghq.com/profiler/profile_visualizations/).

Ví dụ CPU profile cho thấy `CouponPolicy.evaluate` chiếm phần đáng chú ý sau phát hành A. Khi mở mã, kiểm tra revision A và vòng lặp liên quan trước khi so sánh với B. Nếu production còn hai phiên bản, một profile của instance A không đại diện cho mã ở B.

Việc frame rộng trên profile không tự chứng minh cần sửa ngay hàm đó. Có thể số request đã tăng hoặc phân bố đầu vào khác trước. Liên kết mã giúp tìm đúng chỗ để đặt giả thuyết; metrics về lưu lượng, latency và dữ liệu profile cung cấp bằng chứng để đánh giá giả thuyết.

### 8.2. Từ test thất bại đến mã đã kiểm thử

Datadog hỗ trợ điều hướng từ failed test run sang repository thông qua thông tin và vị trí có trong dữ liệu kiểm thử. Trong Test Optimization, bắt đầu từ **Test Runs**, chọn một thực thi lỗi rồi dùng preview hoặc context link trên frame phù hợp. [Context links cho Test Optimization](https://docs.datadoghq.com/source_code/snippets-and-links/).

Commit của test run có thể khác commit đang chạy ở production. Ví dụ pull request B đang được kiểm thử trong khi production vẫn là A. Người điều tra phải giữ rõ câu hỏi: “test ở B lỗi do đâu?” hay “request ở A lỗi do đâu?”. Mở cùng tên file nhưng ở hai revision là hành vi đúng với hai câu hỏi đó.

Nếu chỉ có tên test và kết quả pass/fail mà không có frame hoặc vị trí nguồn tương ứng, không tự suy ra Datadog có thể mở đúng dòng của test. Cần kiểm tra dữ liệu do test framework và đường thu thập thực tế cung cấp.

### 8.3. Với lỗi frontend đã minify

Source maps giúp chuyển vị trí trong bundle JavaScript đã minify về mã gốc. Hướng dẫn Datadog phân biệt cách ghép bằng Debug ID với cách ghép bằng service/version; repository metadata được thu thập khi uploader chạy trong Git working directory phù hợp. Cần dùng source map của đúng artifact phát hành. [Tải JavaScript source maps](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/).

Trong ví dụ, browser báo lỗi ở `checkout.abc123.min.js`. Repository có `web/src/checkout/CouponPanel.tsx`. Chỉ thêm URL repository chưa đủ biến một vị trí trong bundle thành dòng TypeScript tương ứng; cần có lớp ánh xạ của bản build đó.

Khi nghiệm thu frontend, tách hai câu hỏi:

1. Stack trace đã được đưa về file nguồn và dòng đọc được chưa?
2. Link của file nguồn đó có mở đúng repository và revision chưa?

Câu thứ nhất thất bại thì kiểm tra source map và cách ghép artifact. Câu thứ hai thất bại thì kiểm tra Git metadata, đường dẫn và quyền SCM. Đổi quyền repository không sửa được source map của một bundle khác.

### 8.4. Với log và metric

Một log có stack trace có thể là bằng chứng để bắt đầu điều tra, nhưng không nên giả định mọi chuỗi có `File.java:84` đều tự có liên kết nguồn mã. Hãy kiểm tra khả năng của sản phẩm đang dùng và dữ liệu đi kèm. Nếu log liên kết tới trace đã có metadata đúng, có thể theo đường đó để tiếp tục.

Một metric tổng hợp như tỷ lệ lỗi theo service thường giúp phát hiện vấn đề, còn dữ liệu chi tiết giúp định vị mã. Không cần thêm hash Git vào mọi metric chỉ để có thể mở repository. Nên giữ Git metadata ở nơi phục vụ điều tra và cân nhắc nhu cầu gom nhóm khi thiết kế các chiều dữ liệu.

## 9. Tình huống: liên kết mở được nhưng đưa tới sai bản mã

Nhóm triển khai `checkout-api` theo hai giai đoạn:

| Thời điểm | Hoạt động | Trạng thái nguồn và runtime |
| --- | --- | --- |
| 09:00 | Build artifact A | Tạo từ commit A |
| 09:10 | Deploy một phần artifact A | Các instance mới chạy A |
| 09:12 | Merge thêm thay đổi B | `main` chuyển sang B |
| 09:15 | Có lỗi coupon | Event đến từ một instance A |
| 09:20 | Người điều tra mở file trên `main` | File hiện tại đã là mã B |

Tại 09:20, dòng 84 ở B có thể khác dòng gây lỗi ở A. Nếu người điều tra chỉ nhìn tên file và kết luận “dòng này không thể ném lỗi”, họ đang kiểm tra sai phiên bản.

Cách xác minh có thể thực hiện theo chuỗi:

1. Lấy một event ở 09:15 và xác định instance, version cùng phạm vi triển khai.
2. Đối chiếu artifact của instance đó với hồ sơ phát hành A.
3. Kiểm tra event/spans có `git.commit.sha` là A hay không.
4. Mở context link và kiểm tra revision ở SCM.
5. So sánh dòng mã tại A với stack frame; chỉ sau đó đọc thay đổi ở B nếu cần đánh giá khả năng khắc phục.

Có hai kết quả điều tra khác nhau:

- **Metadata trên event là B:** lỗi nằm trước bước điều hướng, thường cần xem lại cách runtime nhận thông tin build hoặc việc gán metadata dùng chung cho service.
- **Metadata trên event là A nhưng link mở B:** cần kiểm tra cách liên kết được tạo, revision và hành vi khi mở SCM; không đổi event thành B để làm nó khớp trang đang mở.

Tiếp theo, nhóm rollback về một artifact trước A. Một lần kiểm tra mới cần cho thấy telemetry của artifact rollback dẫn về commit tương ứng. Nếu metadata vẫn là A, hệ thống đang gắn commit theo lần deploy gần nhất chứ chưa theo artifact thực tế.

Bài học vận hành ở đây là bảo toàn lịch sử. Dữ liệu cũ tiếp tục nói về mã cũ; một thay đổi mới trong repository không được làm các event trước đó trông như phát sinh từ mã mới.

## 10. Khoanh vùng khi link hoặc preview chưa hoạt động

Thay vì cài lại integration từ đầu, hãy xác định phần nào trong chuỗi đã có bằng chứng đúng.

| Hiện tượng | Kiểm tra đầu tiên | Hướng điều tra tiếp |
| --- | --- | --- |
| Không có telemetry để mở | Service, env, thời gian và instrument ứng dụng | Giải quyết đường nhận dữ liệu trước phần source code |
| Telemetry có nhưng thiếu Git metadata | Cấu hình build/runtime và SDK thực tế | Xác nhận giá trị theo artifact được đưa tới process |
| Có repository nhưng SHA sai | Hồ sơ build và lần deploy/rollback | Tìm nơi lấy SHA mới nhất thay cho SHA artifact |
| Git metadata đúng nhưng không mở được repository | Provider, instance, repository được integration bao phủ | Kiểm tra truy cập người dùng và kết nối SCM |
| Link mở repository nhưng không đúng file | Đường dẫn tại commit đã chọn | Xem monorepo, workspace prefix, rename hoặc mã được sinh |
| Link mở file đúng nhưng dòng không khớp | Revision của file và dữ liệu vị trí | Kiểm tra artifact, source map/debug information nếu cần |
| Context link hoạt động nhưng preview chưa hiện | Kết nối xem trước và khả năng truy cập | Không tự đổi Git metadata đang đúng |
| Một service hoạt động, service khác không | Cấu hình riêng của từng artifact/SDK | Không suy rộng từ cùng organization hoặc cùng repository |
| Lỗi frontend vẫn chỉ hiện bundle minify | Cách ghép source map với artifact | Kiểm tra lớp ánh xạ trước lớp SCM |
| Chỉ lỗi ở frame thư viện ngoài | Frame thuộc ứng dụng hay dependency | Chọn đúng repository và phạm vi mã có thể đối chiếu |

Một cách kiểm tra hữu ích là mở file thủ công tại chính hash mà telemetry báo, bằng tài khoản có quyền đọc. Nếu tại commit đó file không tồn tại, cần tìm hiểu metadata hoặc đường dẫn trước khi nghi ngờ preview. Nếu file tồn tại và mở thủ công được, tiếp tục kiểm tra kết nối SCM và điều hướng trong Datadog.

Đừng sửa triệu chứng bằng cách thay mọi link về nhánh `main`. Cách đó có thể làm đường dẫn hết báo lỗi khi file mới xuất hiện, nhưng đánh mất ý nghĩa phiên bản của event lịch sử.

Khi cần phối hợp xử lý, chuẩn bị một bộ bằng chứng nhỏ:

```text
Datadog: organization, service, env, event hoặc trace cần kiểm tra
Artifact: định danh và commit được hồ sơ phát hành ghi nhận
Metadata: repository và SHA thực tế trên telemetry
Vị trí: frame, file và dòng đang được mở
Kết quả: URL đích/revision, link hoạt động hay lỗi truy cập
Phạm vi: một instance, một service hay nhiều repository
```

Không đưa API key, token SCM hoặc dữ liệu request không cần thiết vào ghi chép. Dữ liệu nhận diện phiên bản và vị trí thường đủ để khoanh vùng lỗi liên kết.

## 11. Bài thực hành: kiểm tra hai revision và một lần rollback

Dùng một ứng dụng thực hành đã có APM, repository do bạn quản lý và một môi trường riêng để thử. Chọn một hàm nhỏ có thể tạo lỗi kiểm soát được, chẳng hạn kiểm tra coupon thiếu trường bắt buộc.

### Chuẩn bị

1. Chọn commit A có file và dòng dễ xác định; ghi hash đầy đủ vào hồ sơ artifact A.
2. Tạo commit B có thay đổi vị trí hoặc tên hàm nhưng vẫn giữ một tình huống kiểm tra tương đương; tạo artifact B.
3. Kết nối repository và cấu hình metadata theo cơ chế SDK đang dùng.
4. Xác định đường kiểm tra bằng event cụ thể, không bằng tổng số lỗi trên dashboard.

### Thực hiện và đối chiếu

| Bước | Thao tác trong môi trường thực hành | Kết quả cần xác nhận |
| --- | --- | --- |
| 1 | Chạy A và tạo lỗi mẫu | Event chứa metadata của A |
| 2 | Mở mã từ frame của event A | Đúng repository, file và commit A |
| 3 | Chạy B và tạo lỗi mẫu | Event mới chứa metadata của B |
| 4 | Mở lại event A | Vẫn dẫn về A dù repository đã có B |
| 5 | Mở event B | Dẫn về vị trí tương ứng ở B |
| 6 | Rollback về A và tạo event mới | Metadata mới phản ánh artifact A đã rollback |
| 7 | Kiểm tra bằng người dùng phù hợp | Phân biệt truy cập SCM với độ đúng của metadata |

Trong mỗi bước, lưu hash từ hồ sơ artifact, Git tags thực tế và revision ở trang đích. Nếu ba giá trị không khớp, ghi lại điểm bắt đầu sai trong chuỗi; không thay đổi nhiều lớp cùng lúc.

Có thể mở rộng với một file đổi tên hoặc service khác trong monorepo để kiểm tra đường dẫn. Với frontend, bổ sung một bài đối chiếu bundle/source map riêng trước khi kết luận liên kết TypeScript hoạt động.

Thực hành đạt yêu cầu khi người khác có thể chọn một event bất kỳ trong tập mẫu và xác định đúng mã của artifact đã tạo ra nó. Một liên kết mở được repository nhưng luôn đưa về bản mới nhất chưa đáp ứng mục tiêu này.

## 12. Duy trì liên kết trong quy trình phát hành

Source Code Integration cần được giữ cùng quy trình build và deploy. Khi đổi image nền, plugin build, SDK, đường dẫn repository hoặc cơ chế phát hành, hãy kiểm tra metadata của một bản thử trước khi mở rộng.

Có thể phân công trách nhiệm như sau:

| Phần việc | Người hoặc nhóm cần sở hữu |
| --- | --- |
| Ghi repository và commit của artifact | Nhóm xây quy trình build |
| Bảo toàn metadata qua deploy/rollback | Nhóm quản lý phát hành hoặc nền tảng |
| Kết nối SCM và phạm vi repository | Người quản lý integration tương ứng |
| Kiểm tra frame, source maps hoặc vị trí mã | Nhóm sở hữu ứng dụng |
| Đối chiếu từ telemetry tới mã khi điều tra | Nhóm vận hành và phát triển service |

Khi bàn giao, xác nhận các điều kiện:

- Một telemetry mẫu đã được tìm thấy trong đúng service, env và version.
- Repository và commit trên dữ liệu khớp artifact thực tế.
- File/dòng tại revision đó giải thích được vị trí của frame.
- Context link mở đúng revision; preview được kiểm tra riêng nếu sử dụng.
- Hai phiên bản và rollback không dùng nhầm metadata chung.
- Monorepo hoặc mã biến đổi có đường ánh xạ đã được kiểm chứng trong phạm vi áp dụng.
- Các lớp quyền truy cập và người sở hữu cấu hình đã rõ ràng.

Khi các điều kiện này được giữ, trace, lỗi, profile hoặc test trở thành điểm bắt đầu có ngữ cảnh để đọc mã. Người điều tra có thể tập trung vào giả thuyết nguyên nhân và bằng chứng runtime, thay vì mất thời gian tìm xem dữ liệu đang nói về bản mã nào.
