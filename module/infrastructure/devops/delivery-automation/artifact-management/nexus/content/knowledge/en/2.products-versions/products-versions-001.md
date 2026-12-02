# Phân biệt Nexus Repository với Sonatype Lifecycle và Repository Firewall

## Mục tiêu bài học

Trong một chuỗi CI/CD, đội phát triển thường vừa cần nơi lưu và phân phối package, vừa cần biết dependency có rủi ro hay không, vừa cần ngăn package nguy hiểm lọt vào môi trường build. Ba nhu cầu này liên quan nhưng **không đồng nghĩa**. Sonatype cung cấp các khả năng tương ứng qua **Nexus Repository**, **Sonatype Lifecycle** và **Sonatype Repository Firewall**.

Sau bài học, bạn có thể:

- Phân biệt nhiệm vụ **quản lý artifact**, **đánh giá rủi ro ứng dụng** và **kiểm soát đầu vào của dependency**.
- Chọn đúng sản phẩm cho các tình huống Maven, npm, Docker registry và CI/CD.
- Giải thích mối quan hệ giữa hosted/proxy/group repository, chính sách bảo mật, kiểm tra license và cơ chế quarantine.
- Hiểu giới hạn của từng lớp kiểm soát để thiết kế vận hành, phân quyền và xử lý sự cố hợp lý.

> **Quy tắc ghi nhớ:** **Nexus Repository** trả lời “artifact được lưu, lấy và phát hành ở đâu?”; **Repository Firewall** trả lời “dependency bên ngoài có được đi vào proxy hay không?”; **Lifecycle** trả lời “các thành phần đang có trong ứng dụng này có đáp ứng chính sách ở giai đoạn phát triển/phát hành hay không?”.

## 1. Ba sản phẩm giải quyết ba bài toán khác nhau

| Khía cạnh | Nexus Repository | Sonatype Lifecycle | Repository Firewall |
|---|---|---|---|
| Mục tiêu chính | Lưu trữ, cache, tổ chức, phân phối artifact/package/image | Phân tích thành phần phần mềm của **ứng dụng**, đánh giá rủi ro và thực thi chính sách theo vòng đời phát triển | Đánh giá dependency **khi được yêu cầu qua proxy**, cách ly thành phần mới vi phạm chính sách |
| Đối tượng trọng tâm | Repository, asset, component, đường dẫn tải lên/tải xuống | Application, dependency và kết quả đánh giá theo stage | Thành phần bên ngoài được proxy repository tiếp nhận |
| Vị trí thường dùng | Dev/CI tải dependency; pipeline đẩy build output; CD lấy artifact | IDE/SCM/CI, cổng kiểm soát trước release và theo dõi ứng dụng | Ngay điểm lấy dependency từ upstream thông qua proxy |
| Đầu ra/hiệu ứng | URL registry, cache, package nội bộ, quyền đọc/ghi và quản trị lưu giữ | Báo cáo rủi ro, vi phạm policy, hướng khắc phục; có thể yêu cầu CI chặn build/release | Audit, cảnh báo hoặc **quarantine** thành phần mới; yêu cầu tải có thể bị từ chối |
| Cần kho artifact? | Bản thân nó là kho artifact | Không bắt buộc phải dùng Nexus Repository để quét ứng dụng | Tính năng bảo vệ tải qua proxy cần tích hợp với kho tương thích |
| Có thay thế hai sản phẩm còn lại? | Không tự động thực hiện toàn bộ SCA/policy gate | Không là kho phân phối package | Không là kho lưu artifact hoặc bộ quét đầy đủ ứng dụng |

**Điểm dễ nhầm:** Nexus Repository có thể được tích hợp tính năng an ninh và Firewall tùy **edition, license, phiên bản và cách triển khai**. Vì vậy, câu “Nexus có Firewall” có thể đúng với một gói sản phẩm cụ thể, nhưng không có nghĩa mọi bản Nexus Repository đều mặc định cung cấp đầy đủ chức năng Firewall. Tương tự, các khả năng phân tích ứng dụng của Lifecycle vẫn có mục tiêu và cách kích hoạt riêng.

## 2. Nexus Repository: hệ thống quản lý và phân phối artifact

Nexus Repository là một **repository manager** cho các hệ sinh thái như Maven, npm, Docker/OCI và nhiều định dạng khác. Nhiệm vụ chính là tạo điểm truy cập tập trung cho đội phát triển, giảm phụ thuộc trực tiếp vào kho công cộng và kiểm soát việc phát hành artifact nội bộ.

### 2.1. Ba loại repository phải hiểu trước

| Loại | Cách hoạt động | Ví dụ | Quy tắc vận hành |
|---|---|---|---|
| **Hosted** | Lưu artifact được tổ chức tải lên hoặc phát hành | `maven-releases`, `maven-snapshots`, `npm-hosted`, `docker-hosted` | Pipeline **publish/deploy** vào kho được cấp quyền ghi |
| **Proxy** | Làm trung gian tới upstream; cache nội dung khi được yêu cầu theo cấu hình | `maven-central-proxy`, `npm-proxy`, `dockerhub-proxy` | Dev/CI tải dependency qua Nexus; theo dõi kết nối upstream và cache |
| **Group** | Gộp các repository thành một URL tải dependency; việc tra cứu phụ thuộc thứ tự member | `maven-public`, `npm-all` | Dev/CI thường **resolve/download** qua group; group không phải đích publish artifact nội bộ |

Ví dụ tổ chức dùng Maven:

~~~text
Maven Central ──> maven-central-proxy ──┐
                                        ├──> maven-public ──> Developer / CI
maven-releases (hosted) ────────────────┤
maven-snapshots (hosted) ───────────────┘

Build thành công ──> Maven deploy ──> maven-releases hoặc maven-snapshots
~~~

Với npm, mô hình tương tự: npm client lấy package qua một group chứa `npm-proxy` và `npm-hosted`; khi phát hành package riêng, pipeline hướng tới hosted repository phù hợp. Với Docker, pipeline đẩy image vào Docker hosted registry, còn các lần pull image từ registry bên ngoài có thể được phục vụ qua Docker proxy. Cần cấu hình endpoint, TLS, cổng và quyền đăng nhập phù hợp với Docker client.

### 2.2. Ví dụ cấu hình Maven và npm

Ví dụ `settings.xml` cho **đường tải dependency** của Maven (URL mang tính minh họa):

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Đối với **đường publish**, `pom.xml` có thể khai báo:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Định danh trong `distributionManagement` phải khớp cấu hình xác thực tương ứng của Maven khi deploy. Không nhúng mật khẩu/token vào `pom.xml` hoặc đưa credential vào Git; dùng cơ chế secret của CI và tài khoản dịch vụ có quyền tối thiểu.

Ví dụ cấu hình registry để tải npm package qua group:

~~~ini
# .npmrc, chỉ minh họa URL registry
registry=https://nexus.example.org/repository/npm-all/
~~~

Khi phát hành một package nội bộ, chỉ định registry hosted cho bước publish (và thiết lập credential qua cơ chế an toàn của CI):

~~~bash
npm publish --registry=https://nexus.example.org/repository/npm-hosted/
~~~

Các ví dụ trên minh họa **phân phối và phát hành artifact**. Chúng không tự bảo đảm rằng dependency hợp lệ về lỗ hổng bảo mật hoặc giấy phép mã nguồn mở.

### 2.3. Nexus Repository quản lý điều gì trong vận hành?

- **Truy cập và phân quyền:** cấp quyền đọc/browse cho developer, quyền thêm artifact cho tài khoản publish, quyền quản trị cấu hình cho nhóm vận hành; tách tài khoản CI với tài khoản người dùng.
- **Availability và hiệu năng:** proxy/cache giảm tải trực tiếp lên upstream; nhóm vận hành quan sát lỗi upstream, dung lượng blob storage, thời gian đáp ứng và các nhu cầu backup/khôi phục.
- **Release và tính nhất quán:** tổ chức kho snapshot/release, chọn chính sách deploy lại hoặc không cho deploy lại theo yêu cầu bất biến của artifact.
- **Retention và cleanup:** quản lý tuổi đời và số lượng artifact, tránh xóa thành phần đang được tham chiếu; xác minh việc dọn database/asset và blob storage theo tài liệu phiên bản đang dùng.
- **Nguồn gốc:** truy vết component được lấy từ đâu hoặc pipeline nào phát hành; kết hợp checksum, provenance, chữ ký và log/audit nơi có hỗ trợ.

Nexus Repository là lớp **lưu trữ và luân chuyển** của chuỗi cung ứng phần mềm. Để phát hiện rủi ro trên toàn bộ dependency của một ứng dụng và thực thi chính sách xuyên CI/CD, cần thêm lớp phân tích phù hợp.

## 3. Sonatype Lifecycle: đánh giá thành phần trong ngữ cảnh ứng dụng

**Sonatype Lifecycle** tập trung vào **Software Composition Analysis (SCA)** và quản trị rủi ro của thành phần bên thứ ba/mã nguồn mở đang được ứng dụng sử dụng. Đối tượng làm việc chính là một **application** được định danh trong hệ thống chính sách. Đánh giá có thể dựa trên manifest, artifact và/hoặc dữ liệu quét do tích hợp cung cấp, tùy hệ sinh thái và loại scan.

Một báo cáo Lifecycle có thể giúp đội kỹ thuật trả lời:

- Ứng dụng chứa những dependency nào, kể cả dependency gián tiếp trong phạm vi quét?
- Thành phần nào có lỗ hổng đã biết, vấn đề giấy phép hoặc vi phạm tiêu chí chất lượng/chính sách đã cấu hình?
- Rủi ro liên quan đến ứng dụng nào, đội nào và giai đoạn nào?
- Nên nâng cấp, thay thế, rà soát hoặc xin chấp thuận ngoại lệ cho thành phần nào?

### 3.1. Chính sách dựa trên giai đoạn

Lifecycle có thể áp dụng hành động khác nhau theo các stage, chẳng hạn:

| Stage | Ngữ cảnh sử dụng | Câu hỏi cần trả lời |
|---|---|---|
| **Develop** | IDE/build trong phát triển | Developer cần được cảnh báo sớm về dependency nào? |
| **Source** | Tích hợp source control | Commit hoặc nhánh chính có phát sinh rủi ro mới không? |
| **Build** | Maven/Gradle/npm hoặc CI scanner | Build ứng dụng có vi phạm chính sách đến mức cần chặn không? |
| **Stage Release / Release** | Kiểm tra trước phát hành | Bản ứng dụng sắp phát hành có đủ điều kiện qua cổng chất lượng không? |
| **Operate** | Đánh giá/giám sát ứng dụng đang vận hành | Rủi ro mới ảnh hưởng các ứng dụng đã phát hành ra sao? |
| **Proxy** | Kênh Repository Firewall | Thành phần mới qua proxy có được tiếp nhận không? |

Các action chính là **No Action**, **Warn** và **Fail**. Đối với Lifecycle, việc `Fail` có làm pipeline thực sự thất bại hay không còn phụ thuộc scanner/plugin/CI có được tích hợp và cấu hình để thực thi quyết định đó. Một báo cáo có violation **không đồng nghĩa** Jenkins/GitLab CI tự động dừng nếu chưa cấu hình cổng kiểm soát.

Ví dụ chính sách của một tổ chức (chỉ để minh họa, cần tinh chỉnh theo khẩu vị rủi ro):

~~~text
Policy: Chặn component vượt ngưỡng rủi ro bảo mật nghiêm trọng
  Develop: Warn       # cảnh báo developer sớm
  Build:   Fail       # chặn pipeline CI nếu tích hợp thực thi action
  Release: Fail       # không phát hành ứng dụng vi phạm
~~~

Việc quản trị waiver/exception phải có người phê duyệt, lý do, phạm vi áp dụng và thời hạn xem xét lại. Chấp nhận một ngoại lệ **không vá lỗ hổng** của component.

### 3.2. Lifecycle nằm ở đâu trong CI/CD?

Với ứng dụng Java dùng Maven, luồng khái niệm:

1. Pipeline lấy source và tải dependency qua Nexus Repository (group/proxy).
2. Maven build, chạy test và sinh artifact.
3. Tích hợp Lifecycle quét/đánh giá ứng dụng với **application ID** và stage `build`.
4. CI đọc kết quả policy; dừng hoặc tiếp tục theo cấu hình enforcement.
5. Nếu đạt yêu cầu, pipeline publish artifact sang Nexus **hosted**; CD sử dụng artifact đã được kiểm tra.

Ví dụ cấu trúc pipeline ở mức **pseudocode**, tên bước không phải lệnh CLI có thể chạy trực tiếp:

~~~yaml
stages:
  - resolve_dependencies_from_nexus
  - build_and_test
  - evaluate_application_with_sonatype_lifecycle:
      application_id: payments-service
      policy_stage: build
      fail_pipeline_on_policy_fail: true
  - publish_artifact_to_nexus_hosted
~~~

Ở hệ sinh thái npm, tương tự: `npm ci` lấy package qua Nexus; kiểm tra Lifecycle đánh giá tập dependency của ứng dụng theo phương pháp tích hợp được hỗ trợ; `npm publish` hoặc khâu đóng gói chỉ thực hiện sau cổng kiểm soát phù hợp. Với Docker, Lifecycle có các cách đánh giá application/container theo tính năng tích hợp được cấp phép; đừng suy từ việc image đã được push thành công vào registry rằng mọi thành phần trong image đã được quét và chấp thuận.

### 3.3. Lifecycle khác phần mềm quét lỗ hổng “một lần” ở điểm nào?

Lifecycle gắn kết quả với **ứng dụng, tổ chức, stage và chính sách**; dùng dữ liệu này để hỗ trợ xử lý vi phạm trong quá trình phát triển và phát hành. Khi có lỗ hổng mới được công bố cho một dependency vốn đã nằm trong ứng dụng, tính năng giám sát liên tục (khi được cấp phép và cấu hình) có thể đánh giá lại snapshot trước đó. Để nhận diện dependency vừa thêm/bớt hoặc thay đổi thành phần ứng dụng, vẫn cần **scan mới**; chỉ đánh giá lại báo cáo cũ không thể khám phá source hay dependency mới.

## 4. Repository Firewall: bảo vệ lúc dependency đi vào proxy

**Sonatype Repository Firewall** áp dụng thông tin rủi ro và chính sách để **đánh giá các component được yêu cầu qua proxy repository**. Khi một dependency mới từ upstream vi phạm policy có hành động `Fail` ở stage **Proxy**, Firewall có thể **quarantine** component đó trước khi nó sẵn có cho các lần tải qua proxy.

Trong mô hình self-hosted, Firewall được cung cấp bởi thành phần đánh giá/chính sách liên quan đến **Sonatype IQ Server** và tích hợp với repository manager; ở mô hình cloud, cách triển khai dịch vụ sẽ khác. Firewall hiện hỗ trợ kết hợp phù hợp với Nexus Repository và một số mô hình tích hợp JFrog Artifactory. Khả năng hỗ trợ package format, Docker và cơ chế bảo vệ cụ thể phải được kiểm tra theo **edition, phiên bản, license, repository type**.

### 4.1. Ví dụ: package npm chưa có trong cache

Giả sử đội phát triển chạy `npm ci`, trong dependency tree có package giả định `example-risky-lib@2.0.0`:

1. npm client gửi yêu cầu qua `npm-all`, Nexus chuyển tới `npm-proxy`.
2. Nếu đây là component **mới được yêu cầu**, tích hợp Firewall đánh giá theo chính sách repository/Proxy.
3. Component vi phạm một policy có action `Fail` ở stage `Proxy` bị cách ly.
4. npm client không tải được thành phần qua proxy đó; log có thể hiện lỗi HTTP và/hoặc đường dẫn tới báo cáo quarantine tùy client/format.
5. Nhóm phụ trách kiểm tra thông tin rủi ro, chọn phiên bản an toàn hơn hoặc xem xét **waiver có phạm vi và thời hạn**; sau đó đánh giá lại để xác nhận trạng thái.

~~~mermaid
flowchart LR
    U["Registry công cộng"] --> P["Nexus proxy"]
    F["Repository Firewall / IQ"] -. "đánh giá policy ở stage Proxy" .-> P
    P --> Q{"Vi phạm policy Fail?"}
    Q -->|Có| X["Quarantine: từ chối tải"]
    Q -->|Không| C["Cache / cung cấp package"]
    C --> D["Developer hoặc CI"]
    X --> R["Đội bảo mật rà soát, thay version hoặc waiver"]
~~~

**Lưu ý khi đọc sơ đồ:** Firewall là **khả năng được tích hợp** vào đường proxy, không nhất thiết là một máy chủ registry phải đặt trực tiếp giữa upstream và Nexus. Sơ đồ thể hiện vị trí **quyết định chính sách**, không mô tả topology triển khai vật lý.

### 4.2. Quarantine không đồng nghĩa mọi bản đã có đều bị chặn

Một giới hạn rất quan trọng trong vận hành: **Repository Firewall không tự cách ly các component đã có sẵn trong proxy repository trước đó chỉ vì vừa bật tính năng**. Những component này có thể được **audit**, nhưng cơ chế quarantine chủ yếu áp dụng cho **component mới được yêu cầu**. Nếu xóa một thành phần khỏi cache và nó được yêu cầu lại, lần yêu cầu mới có thể chịu quarantine theo chính sách hiện tại.

Hệ quả:

- Không dùng Firewall như bằng chứng rằng **toàn bộ artifact đang được lưu trong Nexus đều an toàn**.
- Để quản lý dependency đã tồn tại trong các ứng dụng, tích hợp **Lifecycle** với CI/CD và các quy trình kiểm soát ứng dụng.
- Khi Firewall vừa được bật, phải rà soát báo cáo audit, chính sách và phạm vi proxy được bảo vệ; kiểm thử hành vi cho từng package ecosystem.
- Khi proxy không liên lạc được với dịch vụ đánh giá, chính sách cách ly có thể tác động tới các lần tải thành phần mới (cơ chế “fail closed” khi quarantine đang bật). Vì vậy cần giám sát kết nối IQ/Firewall, tính sẵn sàng và hướng xử lý sự cố.

### 4.3. Chính sách tại đầu vào khác cổng kiểm tra ứng dụng

| Tình huống | Firewall | Lifecycle |
|---|---|---|
 Developer lần đầu yêu cầu package bị đánh giá rủi ro cao qua npm proxy | Có thể quarantine ngay tại `Proxy` nếu policy áp dụng | Có thể cảnh báo thêm khi dependency xuất hiện trong ứng dụng được quét |
 Package cũ đã nằm trong cache trước khi bật Firewall | Có thể audit; **không mặc định quarantine hồi tố** | Phát hiện và đánh giá khi scan ứng dụng chứa package đó |
 Ứng dụng dùng nhiều thư viện, cần báo cáo rủi ro theo ứng dụng | Không thay thế báo cáo application | Đây là phạm vi chính |
 Pipeline phải dừng khi chính sách bảo mật ứng dụng bị vi phạm | Có thể gián tiếp khiến build lỗi do không tải được dependency | Có thể chặn rõ ràng tại stage `Build`/`Release` khi CI được cấu hình |
 Image do nhóm tự build và đẩy lên Docker hosted | Kiểm soát **Docker proxy ingress** là một trường hợp khác; không nên giả định Firewall đã quét image nội bộ mới push | Đánh giá application/container bằng workflow phù hợp |

## 5. Cách ghép ba lớp vào kiến trúc CI/CD

Một kiến trúc điển hình:

~~~mermaid
flowchart TB
    EXT["Upstream: Maven Central / npm / container registry"] --> PROXY["Nexus proxy repositories"]
    FW["Repository Firewall / IQ Server"] -. "policy và quarantine khi nhập qua proxy" .-> PROXY
    H["Nexus hosted: thư viện và artifact nội bộ"] --> GROUP["Nexus group (nếu format hỗ trợ)"]
    PROXY --> GROUP
    GROUP --> CI["Dev / CI resolve dependencies"]
    CI --> BUILD["Build + Test"]
    BUILD --> LC["Sonatype Lifecycle: đánh giá application"]
    LC --> DEC{"Policy gate đạt?"}
    DEC -->|Đạt| PUBLISH["Publish artifact -> Nexus hosted"]
    DEC -->|Không đạt| FIX["Sửa dependency hoặc xử lý ngoại lệ"]
    PUBLISH --> CD["CD: triển khai artifact được chọn"]
~~~

Đường **publish** có thể sử dụng hosted riêng ngoài group, như sơ đồ đã thể hiện. Việc Lifecycle dùng chung nền tảng chính sách/IQ Server với Firewall **không có nghĩa** hai năng lực này là cùng một sản phẩm hoặc cùng một license.

### 5.1. Thứ tự triển khai thực tế

1. **Chuẩn hóa Nexus Repository trước:** xác định repository format, hosted/proxy/group, upstream hợp lệ, URL cho dev/CI, chiến lược cache, quyền và phương án backup/restore.
2. **Tách resolve khỏi publish:** developer và build job được quyền lấy package từ group; job phát hành riêng có quyền ghi vào hosted. Tránh cấp quyền publish diện rộng.
3. **Tích hợp Firewall tại các proxy cần bảo vệ:** xác nhận quyền sử dụng tính năng, kết nối IQ/Firewall, chọn repository bảo vệ và đặt policy Proxy phù hợp trước khi bật quarantine.
4. **Tích hợp Lifecycle theo application:** gán application ID, cấu hình policy/stage, thử scan/report, rồi bật enforcement ở các pipeline có khả năng xử lý vi phạm.
5. **Lập quy trình ngoại lệ:** ai phê duyệt waiver, thời hạn, lý do, cách theo dõi và kế hoạch thay dependency; lưu chứng cứ để audit.
6. **Quan sát cả ba lớp:** lỗi đăng nhập/kho trên Nexus, yêu cầu bị quarantine của Firewall, kết quả vi phạm ứng dụng trong Lifecycle; phân loại vấn đề theo lớp để tránh xử lý sai.

### 5.2. Quyết định chọn sản phẩm theo yêu cầu

| Yêu cầu | Năng lực ưu tiên | Lý do |
|---|---|---|
 Cache Maven Central/npm registry để build ổn định hơn | Nexus Repository **proxy** | Giảm truy cập trực tiếp upstream và tạo endpoint nội bộ |
 Phân phối JAR nội bộ hoặc private npm package | Nexus Repository **hosted** | Cho phép publish, cấp quyền và tổ chức phiên bản |
 Một URL Maven cho package nội bộ và công cộng | Nexus Repository **group** | Tổng hợp nguồn tải với thứ tự member đã cấu hình |
 Không cho package nguy hiểm mới qua proxy | Repository Firewall | Quyết định tại điểm nhập và quarantine theo policy Proxy |
 Báo cáo lỗ hổng/license của ứng dụng trước khi release | Sonatype Lifecycle | Phân tích trong ngữ cảnh ứng dụng, giai đoạn và chính sách |
 Dừng build vì thành phần trong ứng dụng vi phạm chính sách | Lifecycle + tích hợp CI/CD | Cổng policy dành cho ứng dụng |
 Đã có nhiều package cũ trong cache, muốn kiểm soát rủi ro | Lifecycle cho ứng dụng + audit kho | Firewall không thay thế kiểm tra hồi tố ở mức ứng dụng |

## 6. Vận hành và xử lý sự cố: tìm đúng lớp chịu trách nhiệm

Các hiện tượng thường gặp có nguyên nhân rất khác nhau, ngay cả khi developer chỉ thấy chung một biểu hiện là **build thất bại**.

| Hiện tượng | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|
 Maven/npm nhận `401` hoặc `403` khi đọc package | Credential, realm, role/privilege Nexus, **và** dashboard Firewall/quarantine | Phân biệt lỗi phân quyền với policy block; đọc log/request ID trước khi đổi quyền |
 Maven báo không tìm thấy artifact | URL group/proxy, thứ tự member, version, upstream connectivity, cache và negative cache | Kiểm tra tọa độ package, đường đi từ client đến repository và upstream |
 Component mới bị từ chối tải dù upstream còn tồn tại | Dashboard Firewall và action `Fail` ở stage `Proxy` | Đối chiếu violation; thử bản khác; xin waiver có kiểm soát nếu cần |
 Maven build/test hoàn tất nhưng CI thất bại ở bước security check | Application ID, stage, report và policy action của Lifecycle | Xác định dependency vi phạm; cập nhật version hoặc xử lý waiver theo quy trình |
 Docker pull lỗi | Registry endpoint/TLS/port, authentication, proxy cache, tương thích Firewall theo phiên bản/format | Tách lỗi kết nối registry khỏi quarantine/policy |
 Artifact publish thất bại | Đích hosted, quyền deploy, version đã tồn tại, chính sách redeploy | Sửa cấu hình publish hoặc version thay vì mở quyền read/write bừa bãi |
 Dung lượng Nexus tăng nhanh | Retention/cleanup task, blob store, snapshot và chính sách giữ artifact | Xác định artifact còn cần trước khi xóa; kiểm chứng backup và quy trình restore |

**Ví dụ phân tích chuỗi lỗi:**

- **Lỗi A:** `npm ci` không tải được một dependency mới, màn hình Firewall ghi `Proxy Failing` → bắt đầu từ chính sách/quarantine, không cố sửa bằng cách cấp thêm quyền Nexus.
- **Lỗi B:** `npm ci` chạy xong, đến stage Sonatype Lifecycle thì job bị chặn → dependency đã tải thành công nhưng **ứng dụng** không qua chính sách ở stage `Build`.
- **Lỗi C:** Artifact hợp lệ nhưng CI không thể `mvn deploy` vào `maven-releases` → tập trung vào credential, quyền ghi, đường hosted và quy định phiên bản trong Nexus.

## 7. Giới hạn cần ghi nhớ khi thiết kế bảo mật

1. **Có Nexus Repository không mặc nhiên có SCA đầy đủ.** Kho có thể quản lý và phân phối artifact đúng cách mà không đánh giá rủi ro của toàn bộ ứng dụng.
2. **Có Firewall không bảo đảm mọi thứ trong cache đều đã được chặn theo chính sách hiện tại.** Component tồn tại từ trước có cách xử lý khác component vừa được tải lần đầu.
3. **Có Lifecycle không tự động chặn build.** Phải gắn đúng application/stage, bật tích hợp và xác nhận CI thực thi hành động `Fail`.
4. **Sản phẩm bảo mật không thay thế kiểm soát truy cập, backup, TLS, secret và retention.** Đây vẫn là trách nhiệm vận hành repository và pipeline.
5. **Phạm vi hỗ trợ thay đổi theo format, phiên bản và license.** Đặc biệt phải xác minh khả năng Firewall cho Docker/OCI và edition Nexus đang chạy; không suy từ Maven/npm sang mọi loại registry.
6. **Waiver là chấp nhận rủi ro có kiểm soát, không phải bản vá.** Ưu tiên dependency/version an toàn hơn; với ngoại lệ bắt buộc, ghi rõ lý do, chủ sở hữu và hạn xem xét lại.

### Câu hỏi tự kiểm tra

1. Nếu muốn một URL để ứng dụng Maven lấy thư viện nội bộ và từ Maven Central, bạn tạo repository loại nào? **Group**, chứa hosted và proxy phù hợp.
2. Nếu đội bảo mật muốn chặn dependency mới từ npm registry trước khi developer tải về, cần đặt enforcement ở đâu? **Repository Firewall** tại proxy, với policy action thích hợp ở stage **Proxy**.
3. Một thư viện đã có trong cache 6 tháng trước vừa được phát hiện có CVE. Firewall có mặc định quarantine nó ngay không? **Không**; cần audit và đánh giá ứng dụng qua **Lifecycle** cùng các biện pháp bổ sung.
4. Vì sao pipeline vẫn publish JAR dù báo cáo Lifecycle có violation? Có thể stage/action chưa thiết lập thành cổng chặn hoặc CI chưa thực thi kết quả `Fail`.
5. Nếu cần lưu image Docker do tổ chức tự build để triển khai, thành phần cốt lõi là gì? **Docker hosted repository** trên Nexus, đi kèm các kiểm soát bảo mật và đánh giá image phù hợp.

## Tài liệu tham khảo chính thức

- [Sonatype Platform Overview](https://help.sonatype.com/en/sonatype-product-overview.html) — vai trò các sản phẩm.
- [Nexus Repository: Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted, proxy và group.
- [Nexus Repository: Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) — tính năng theo edition.
- [Sonatype Lifecycle: Policy Concepts](https://help.sonatype.com/en/policy-concepts.html) và [Policy Actions](https://help.sonatype.com/en/policy-actions.html) — stage và enforcement.
- [Sonatype Repository Firewall](https://help.sonatype.com/en/repository-firewall.html), [Firewall Quarantine](https://help.sonatype.com/en/firewall-quarantine.html) — phạm vi bảo vệ, audit, quarantine và giới hạn.
- [Firewall for Docker](https://help.sonatype.com/en/firewall-for-docker.html) — điều kiện và khả năng bảo vệ image qua proxy.

*Các URL, định danh repository, application và policy trong ví dụ đều mang tính minh họa. Khi triển khai, hãy kiểm tra tài liệu ứng với phiên bản/edition thực tế của hệ thống.*
