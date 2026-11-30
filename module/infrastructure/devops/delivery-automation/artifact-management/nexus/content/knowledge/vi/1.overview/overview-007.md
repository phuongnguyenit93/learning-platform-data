# Lộ trình từ kho Maven đầu tiên đến dịch vụ artifact dùng chung

## 1. Điểm xuất phát: vì sao cần một dịch vụ artifact?

Trong một dự án Java nhỏ, nhóm có thể chạy Maven, tạo tệp JAR rồi chuyển trực tiếp cho nhóm khác. Cách làm này sớm phát sinh vấn đề: không biết bản JAR nào đang chạy, không thể tái tạo bản phát hành, phụ thuộc vào Internet khi build, khó kiểm soát quyền tải lên và không có nơi lưu bản đã được kiểm thử. Khi nhiều ứng dụng cùng dùng thư viện, **artifact repository** trở thành một thành phần hạ tầng chung của quy trình build và phát hành.

**Sonatype Nexus Repository** giải quyết bài toán đó bằng cách lưu, phân phối và kiểm soát các gói phần mềm theo định dạng mà công cụ phát triển đã hiểu, trước hết là Maven, sau đó có thể mở rộng sang npm và Docker/OCI. Nexus không biên dịch mã nguồn thay cho CI và cũng không thay thế Git: Git quản lý mã nguồn, CI tạo artifact, Nexus quản lý sản phẩm build, còn hệ thống triển khai lấy đúng artifact đã được phê duyệt.

Mục tiêu của bài là đi từ **một kho Maven dùng được** tới **dịch vụ artifact có nhiều nhóm sử dụng**, có bảo mật, tính ổn định, khả năng khôi phục và quy tắc vận hành rõ ràng.

Sau bài học, người học có thể:

- Phân biệt kho **hosted**, **proxy** và **group** trong Nexus Repository 3, và biết khi nào dùng từng loại.
- Cấu hình Maven để tải dependency qua Nexus và phát hành JAR vào đúng kho releases/snapshots.
- Thiết kế lộ trình đưa CI/CD, phân quyền, retention và sao lưu vào dịch vụ dùng chung.
- Nhận biết các sai lệch thường gặp trong vận hành, kiểm tra bằng bằng chứng và xử lý theo thứ tự hợp lý.

## 2. Kiến trúc đích và các nguyên tắc thiết kế

### 2.1. Artifact và tọa độ Maven

Một Maven artifact thường được nhận diện bằng bộ tọa độ **groupId:artifactId:version**. Ví dụ:

~~~text
com.example.platform:billing-client:1.4.0
com.example.platform:billing-client:1.5.0-SNAPSHOT
~~~

Bản `1.4.0` là bản phát hành ổn định; bản kết thúc bằng `-SNAPSHOT` phục vụ vòng lặp phát triển. Ngoài tệp JAR, Maven thường cần tệp POM, metadata, checksum và có thể có sources hoặc Javadoc. Chỉ sao chép riêng một JAR vào thư mục chia sẻ không tạo ra một Maven repository đúng nghĩa.

Một artifact dùng chung cần có tối thiểu: tọa độ duy nhất, nội dung có thể tải lại, nguồn gốc build, phiên bản, mức độ tin cậy và chính sách lưu giữ. **Không ghi đè bản release đã phát hành** là quy tắc quan trọng: cùng một tọa độ phiên bản phải dẫn tới cùng nội dung theo thời gian.

### 2.2. Ba loại repository

| Loại kho | Vai trò | Ví dụ |
| --- | --- | --- |
| **Hosted** | Nexus lưu artifact do tổ chức phát hành lên | maven-releases, maven-snapshots, npm-hosted, docker-hosted |
| **Proxy** | Nexus tải và cache artifact từ upstream theo yêu cầu | maven-central, npm-proxy, docker-hub-proxy |
| **Group** | Cung cấp một URL đọc thống nhất cho nhiều hosted/proxy cùng định dạng | maven-public, npm-group, docker-group |

Group là **điểm đọc**, không phải nơi Maven deploy hoặc Docker push trực tiếp. Pipeline phải phát hành tới **hosted repository** thích hợp. Group chỉ kết hợp các thành viên cùng định dạng, và thứ tự thành viên có thể ảnh hưởng việc chọn artifact khi tồn tại bản trùng nhau.

~~~mermaid
flowchart LR
  Dev["Lập trình viên / CI"] -->|"Resolve dependencies"| G["maven-public (group)"]
  G --> R["maven-releases (hosted)"]
  G --> S["maven-snapshots (hosted)"]
  G --> P["maven-central (proxy)"]
  P --> C["Maven Central (upstream)"]
  CI["CI publish"] -->|"Release"| R
  CI -->|"Snapshot"| S
  App["CI/CD hoặc ứng dụng khác"] -->|"Resolve phiên bản đã chọn"| G
~~~

Trong ví dụ này, nhóm ứng dụng chỉ cần nhớ URL của `maven-public` để tải dependency; riêng pipeline phát hành biết URL `maven-releases` và `maven-snapshots`.

### 2.3. Ranh giới trách nhiệm

| Thành phần | Chịu trách nhiệm chính |
| --- | --- |
| Git | Lưu source, lịch sử thay đổi, nhãn phát hành |
| Build tool (Maven/npm/Docker) | Tạo và đóng gói artifact |
| CI/CD | Kiểm thử, cấp phiên bản, phát hành và ghi nhận bằng chứng build |
| Nexus | Lưu trữ, phân phối, cache, phân quyền, thực thi chính sách kho |
| Runtime/deployment | Chạy đúng phiên bản artifact đã được lựa chọn |

Nexus không tự bảo đảm một gói là an toàn. Kiểm tra lỗ hổng, SBOM, ký artifact, phê duyệt và chặn gói không đạt chuẩn cần được thiết kế như các kiểm soát riêng; khả năng tích hợp sẵn tùy phiên bản, bản quyền và công cụ đang sử dụng.

## 3. Lộ trình triển khai theo từng cột mốc

Một lộ trình thực tế có thể chia thành năm giai đoạn. Mỗi giai đoạn có **đầu ra kiểm chứng được**, thay vì chỉ tính là hoàn thành khi giao diện Nexus đã mở được.

| Giai đoạn | Việc cần làm | Điều kiện hoàn thành |
| --- | --- | --- |
| **0. Xác định nhu cầu** | Xác định nhóm sử dụng, định dạng gói, nhịp build, nhu cầu lưu giữ, mô hình mạng | Có danh sách producer/consumer và chuẩn tọa độ, phiên bản, URL |
| **1. Maven đầu tiên** | Tạo hosted releases/snapshots, proxy Maven Central, group đọc và cấu hình Maven | Một thư viện được deploy; ứng dụng khác tải được qua group |
| **2. Dùng chung có kiểm soát** | TLS, DNS, tài khoản dịch vụ, quyền đọc/ghi, tiêu chuẩn phát hành | Nhóm thứ hai onboard mà không dùng tài khoản admin |
| **3. Tích hợp delivery** | CI publish tự động, kiểm thử, khóa release, provenance, retention, giám sát | Commit/tag phù hợp tạo đúng artifact và được kiểm soát |
| **4. Dịch vụ đa định dạng, tin cậy** | Bổ sung npm/Docker, năng lực lưu trữ, sao lưu/khôi phục, kịch bản sự cố | Phục hồi thử thành công và có quy trình hỗ trợ các nhóm |

Các cột mốc có thể triển khai dần, nhưng nên thiết kế **quy tắc đặt tên và phân quyền** từ đầu để tránh phải đổi URL hoặc di chuyển artifact khi số lượng nhóm tăng.

## 4. Giai đoạn 0 — Chuẩn bị trước khi mở Nexus

Trả lời những câu hỏi sau bằng số liệu hoặc quyết định rõ ràng:

1. **Ai tạo artifact?** Ví dụ: pipeline của nhóm nền tảng phát hành `com.example.platform:billing-client`.
2. **Ai tải artifact?** Có nhóm nội bộ, runner CI, hệ thống triển khai hoặc người dùng bên ngoài hay không?
3. **Định dạng và tần suất?** Maven đang là ưu tiên; npm và Docker sẽ mở rộng sau. Xác định số build/ngày và kích thước trung bình.
4. **Cần giữ bao lâu?** SNAPSHOT có thể dọn theo thời gian sử dụng; release đang phục vụ production phải được bảo vệ.
5. **Mục tiêu dịch vụ?** Xác định RPO (mất dữ liệu tối đa chấp nhận được), RTO (thời gian khôi phục tối đa), dung lượng và tăng trưởng.
6. **Nexus được đặt ở đâu?** Nên có DNS ổn định, HTTPS hợp lệ, kho lưu trữ bền vững, backup và đường mạng từ runner.

Ví dụ quy ước ban đầu:

| Hạng mục | Quy ước minh họa |
| --- | --- |
| DNS chung | https://nexus.example.internal |
| Kho release | maven-releases |
| Kho snapshot | maven-snapshots |
| Proxy Maven Central | maven-central |
| Group tải dependency | maven-public |
| GroupId nội bộ | com.example.platform |
| Nguyên tắc phiên bản | Phiên bản release bất biến; bản phát triển kết thúc bằng -SNAPSHOT |
| Chủ sở hữu dịch vụ | Nhóm platform/devops; nhóm ứng dụng sở hữu artifact mình phát hành |

Các địa chỉ thuộc miền `example.internal` trong bài chỉ là mẫu; khi triển khai phải thay bằng hostname thực tế có DNS và chứng chỉ TLS phù hợp.

## 5. Giai đoạn 1 — Tạo kho Maven đầu tiên

### 5.1. Chuẩn bị Nexus

Dùng bản **Nexus Repository 3** phù hợp với tổ chức và kiểm tra yêu cầu triển khai của bản đang sử dụng. Với môi trường vận hành dài hạn, cần có lưu trữ bền vững cho blob store và dữ liệu metadata, tài khoản quản trị riêng, kết nối HTTPS qua Nexus hoặc reverse proxy, giám sát dung lượng và quy trình nâng cấp.

Sau khi cài đặt và đổi mật khẩu quản trị ban đầu, vào phần quản lý **Repositories** để tạo các repository. Tên menu và lựa chọn cụ thể có thể khác nhau giữa phiên bản/phân phối. Chọn định dạng **maven2** cho cả bốn kho dưới đây:

| Tên | Loại | Thiết lập cốt lõi |
| --- | --- | --- |
| maven-releases | hosted | Version policy **Release**, deployment policy **Disable redeploy** |
| maven-snapshots | hosted | Version policy **Snapshot**; cho phép publish snapshot theo quy định |
| maven-central | proxy | Remote storage là Maven Central qua HTTPS; cache có cấu hình phù hợp |
| maven-public | group | Chứa maven-releases, maven-snapshots và maven-central |

Một số cài đặt có lựa chọn **Mixed**. Ở quy mô nhóm, tách release và snapshot thường giúp triển khai quyền, cleanup và hạn chế ghi đè rõ ràng hơn. Không nên bật redeploy cho release chỉ để khắc phục lỗi version; hãy xuất bản phiên bản mới.

Các URL điển hình:

~~~text
https://nexus.example.internal/repository/maven-releases/
https://nexus.example.internal/repository/maven-snapshots/
https://nexus.example.internal/repository/maven-central/
https://nexus.example.internal/repository/maven-public/
~~~

### 5.2. Cấu hình Maven tải dependency qua group

Maven đọc **settings.xml** của người dùng hoặc một tệp riêng mà CI chỉ định bằng `-s`. Ví dụ tệp `.mvn/ci-settings.xml` chứa cấu hình chung cho dự án:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>

  <servers>
    <server>
      <id>nexus-maven-public</id>
      <username>${env.NEXUS_READ_USERNAME}</username>
      <password>${env.NEXUS_READ_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_PUBLISH_USERNAME}</username>
      <password>${env.NEXUS_PUBLISH_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_PUBLISH_USERNAME}</username>
      <password>${env.NEXUS_PUBLISH_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

**Giải thích cấu hình:**

- `mirrorOf=*` đưa việc resolve repository của Maven qua group. Điều này chỉ phù hợp khi group/proxy có thể cung cấp tất cả repository được dự án yêu cầu; repository đặc biệt cần cấu hình riêng thay vì vô tình chặn đường tải.
- `nexus-maven-public` là server ID dùng cho xác thực **tải xuống** nếu không cho phép anonymous read. Nếu cho phép đọc ẩn danh, có thể bỏ thông tin đăng nhập đọc.
- Hai server ID còn lại khớp với khai báo **distributionManagement** để xác thực **phát hành**; dùng tài khoản có quyền upload tới đúng hosted repository.
- Các biến môi trường trong settings được cấp từ nơi quản lý secrets của CI hoặc phiên làm việc được ủy quyền; không commit mật khẩu thật vào Git và không ghi thông tin xác thực vào log.

**Maven mirror xử lý dependency resolution**, còn địa chỉ deploy phải được khai báo riêng. Không trỏ `distributionManagement` vào `maven-public`.

### 5.3. Cấu hình POM để publish đúng kho

Trong tệp **pom.xml** của dự án thư viện:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.platform</groupId>
  <artifactId>billing-client</artifactId>
  <version>1.5.0-SNAPSHOT</version>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <url>https://nexus.example.internal/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <url>https://nexus.example.internal/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
~~~

Đây là POM rút gọn để minh họa tọa độ và đích phát hành. Dự án thực tế còn khai báo compiler, dependencies, kiểm thử và plugin cần thiết. Maven dựa trên hậu tố phiên bản: `1.5.0-SNAPSHOT` được deploy tới `snapshotRepository`, còn `1.5.0` tới `repository`.

Chạy từ môi trường có quyền truy cập Nexus và đã cấp biến môi trường phù hợp:

~~~bash
mvn -B -ntp -s .mvn/ci-settings.xml clean deploy
~~~

Lệnh chạy lifecycle bao gồm build, test (nếu cấu hình) rồi deploy. Cần kiểm tra lệnh kết thúc thành công và artifact xuất hiện tại hosted repository tương ứng. Một ứng dụng khác có thể khai báo dependency:

~~~xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>billing-client</artifactId>
  <version>1.5.0-SNAPSHOT</version>
</dependency>
~~~

Ứng dụng dùng cùng mirror group để resolve. Với bản snapshot, metadata và cơ chế cập nhật cache của Maven quyết định thời điểm nhìn thấy bản mới; khi điều tra một sự cố cache cụ thể có thể dùng `mvn -U` để yêu cầu kiểm tra bản cập nhật. Không dùng lệnh này như biện pháp chữa mọi lỗi tải dependency.

### 5.4. Phép thử hoàn thành giai đoạn 1

Kiểm chứng đường đi trọn vẹn bằng hai dự án hoặc hai môi trường Maven độc lập:

1. Dự án **producer** có phiên bản `1.5.0-SNAPSHOT`, chạy `clean deploy` thành công và thấy POM/JAR trong `maven-snapshots`.
2. Dự án **consumer** dùng dependency trên, tải được thông qua `maven-public` với Maven cache local sạch.
3. Chuyển producer sang một phiên bản release mới, publish vào `maven-releases` và kiểm tra hành vi từ chối ghi đè phiên bản release cũ.
4. Ngắt đường tải trực tiếp Maven Central đối với máy thử nghiệm (nếu môi trường cho phép) và xác nhận dependency đã có trong proxy cache vẫn được phục vụ. **Cache không đồng nghĩa có thể chạy offline với mọi dependency chưa từng tải.**

Đầu ra là URL đọc ổn định, hai URL phát hành và một ví dụ producer-consumer đã kiểm chứng. Khi đó kho Maven đã thật sự có ích cho nhóm phát triển.

## 6. Giai đoạn 2 — Chuyển từ kho của một nhóm sang dịch vụ dùng chung

### 6.1. Chuẩn hóa danh tính, quyền và kết nối

Dịch vụ dùng chung phải loại bỏ việc truyền tài khoản admin cho mỗi pipeline. Thiết lập vai trò theo nhu cầu thực tế, sử dụng người dùng/nhóm ngoài Nexus (ví dụ LDAP/SSO) nếu phiên bản, chính sách và hạ tầng hỗ trợ. Chỉ cấp quyền cho đúng định dạng, repository và thao tác cần thiết.

| Vai trò | Quyền cần thiết | Không cần |
| --- | --- | --- |
| Consumer / runner build | Đọc các hosted/proxy/group được phép | Publish hoặc thay chính sách kho |
| CI publisher của nhóm A | Đọc dependency; tạo/upload artifact trong hosted được cấp | Ghi vào kho nhóm B, xóa release |
| Maintainer / release engineer | Duyệt và thực hiện công việc phát hành được ủy quyền | Toàn quyền quản trị nền tảng |
| Nexus administrator | Quản lý repository, blob store, backup, cấu hình dịch vụ | Sử dụng hàng ngày để build ứng dụng |

**Quyền xóa và quyền thay deployment policy** cần hạn chế mạnh hơn quyền upload. Với release bất biến, tài khoản CI chỉ nên được cấp quyền cần để publish một phiên bản mới; không dùng chung tài khoản với quyền quản trị. Tùy phiên bản Nexus, tên privilege/role và mức độ phân tách quyền có thể khác nhau: kiểm tra các thao tác thực tế bằng tài khoản thử trước khi đưa vào sản xuất.

Hạ tầng mạng tối thiểu: DNS ổn định, TLS hợp lệ với runner và máy trạm, kiểm soát inbound/outbound, kho dữ liệu có đủ dung lượng và log truy cập/audit phù hợp. Nếu Nexus đứng sau reverse proxy, phải bảo đảm URL bên ngoài, header chuyển tiếp, giới hạn upload và timeout phù hợp với artifact lớn.

### 6.2. Ban hành hợp đồng sử dụng cho các nhóm

Công bố một trang hướng dẫn ngắn gồm:

- **URL đọc chuẩn** theo định dạng, ví dụ Maven dùng `/repository/maven-public/`.
- **Quy tắc đặt tên**: namespace `groupId`, owner, phiên bản, tag, nguồn mã và pipeline tạo artifact.
- **URL ghi** cho từng loại artifact; bản release không được overwrite và không đổi nội dung sau khi phát hành.
- **Cách xin quyền** qua nhóm sở hữu dịch vụ; secret nằm trong CI secret manager, có quy trình thu hồi/luân chuyển.
- **Retention** tách snapshot và release; đường liên hệ khi cần khôi phục hoặc điều tra một gói.
- **Trách nhiệm của producer**: build ổn định, kiểm thử, lưu thông tin commit và công bố các breaking change.

Ví dụ thay đổi hành vi: trước đây mỗi nhóm sửa `pom.xml` để thêm URL tải thư viện từ một máy cá nhân; sau khi dùng dịch vụ, máy trạm và CI resolve qua group thống nhất, còn pipeline phát hành tới hosted repository theo quyền đã cấp.

### 6.3. Onboarding theo nhóm thử nghiệm

Chọn một thư viện nội bộ ít rủi ro, có một producer và ít nhất hai consumer. Với mỗi consumer, kiểm tra đường truy cập, truststore/chứng chỉ, settings, credential đọc và hiện tượng cache. Khi thêm nhóm, không đổi các tọa độ Maven đang được dùng để tránh kéo theo sửa mã nguồn không cần thiết.

Không nên di chuyển hàng loạt mọi artifact cũ trong một bước. Cần thống kê bản nào còn được sử dụng, bản nào có thể được build lại có kiểm soát, bản nào cần giữ nguyên byte và checksum. Việc chuyển kho phải có ánh xạ tọa độ rõ ràng và kế hoạch quay lại nếu dependency resolution bị gián đoạn.

## 7. Giai đoạn 3 — Tích hợp CI/CD và bảo đảm đường phát hành

### 7.1. Từ lệnh thủ công sang pipeline

Một pipeline Maven khả dụng thường đi qua các bước sau:

~~~mermaid
flowchart TD
  A["Commit hoặc tag"] --> B["Checkout và xác định phiên bản"]
  B --> C["Resolve dependency qua Nexus group"]
  C --> D["Build + unit/integration tests"]
  D --> E{"Kiểm tra chất lượng đạt?"}
  E -->|"Không"| F["Dừng, ghi log và báo lỗi"]
  E -->|"Có"| H{"Loại phiên bản"}
  H -->|"SNAPSHOT"| S["Publish vào maven-snapshots"]
  H -->|"Release"| R["Publish vào maven-releases"]
  S --> V["Xác minh artifact và metadata"]
  R --> V
  V --> K["Triển khai theo artifact/version đã lưu"]
~~~

Trong CI, cấu hình Maven `-s .mvn/ci-settings.xml` có thể được commit nếu tệp chỉ tham chiếu tới biến môi trường; username/password thực tế được inject dưới dạng secrets. Khóa/tag phát hành và quyền deploy cần bảo vệ ở hệ thống CI. Nếu CI và mạng hỗ trợ, giới hạn quyền publish theo nhánh/tag đáng tin cậy.

Có hai rủi ro cần giải quyết sớm:

- **Build lại sau khi phê duyệt** có thể tạo ra byte khác (dependency động, timestamp, môi trường). Phát hành artifact đã qua kiểm thử và triển khai theo đúng tọa độ/checksum; không dựng lại một bản mới chỉ vì chuyển môi trường.
- **Ghi đè release** làm mất khả năng truy xuất. Tạo phiên bản mới khi có thay đổi, và giữ dấu vết từ commit tới pipeline run, artifact và môi trường triển khai.

Với bản snapshot, nhiều build có thể chia sẻ cùng version logic nhưng Maven triển khai các snapshot được gắn timestamp và metadata theo cấu hình. Điều này phục vụ phát triển; không nên dùng một tọa độ snapshot trôi nổi làm tham chiếu cố định cho môi trường production.

### 7.2. Ví dụ quy tắc pipeline tối thiểu

| Tín hiệu đầu vào | Yêu cầu | Kết quả |
| --- | --- | --- |
| Pull request | Resolve từ group; build và test | Không publish release |
| Merge nhánh phát triển | POM là phiên bản SNAPSHOT và test đạt | Publish snapshot nếu chính sách cho phép |
| Tag phát hành đã được bảo vệ | POM là phiên bản release tương ứng, test/quality gate đạt | Publish một lần vào maven-releases |
| Deploy lên staging/production | Có tọa độ và checksum của bản được chọn | Tải đúng artifact, ghi nhận phiên bản triển khai |

Những quy tắc này có thể diễn đạt bằng Jenkins, GitLab CI, GitHub Actions hoặc hệ thống tương đương. CI chỉ quyết định **khi nào** được publish; Nexus thực thi **tài khoản nào** được ghi và **kho nào** tiếp nhận gói.

Một ví dụ logic ở mức nền tảng:

~~~text
if pull_request:
    build_and_test()
elif branch == "main" and pom_version.ends_with("-SNAPSHOT"):
    build_and_test()
    publish_to_snapshot_hosted()
elif protected_release_tag and pom_version == expected_release_version:
    build_and_test()
    pass_quality_gates()
    publish_to_release_hosted_once()
else:
    stop_with_clear_reason()
~~~

Đây là mã giả về điều kiện vận hành, không phải cú pháp triển khai sẵn của một CI cụ thể.

### 7.3. Nguồn gốc và tính toàn vẹn

Mỗi artifact quan trọng nên truy được tới commit SHA, repository nguồn, job/run ID, phiên bản công cụ build, thời điểm publish, kết quả kiểm thử và checksum. Có thể bổ sung SBOM, chữ ký và quét lỗ hổng theo yêu cầu tổ chức. Những thông tin này có thể được ghi trong metadata/POM, hệ thống CI hoặc sổ đăng ký phát hành; không giả định Nexus tự thu thập đầy đủ mọi trường.

Nguyên tắc triển khai an toàn: **xây dựng một lần, đánh giá artifact đó, rồi triển khai chính artifact đó**. Nếu cần đưa một bản từ môi trường thử nghiệm sang môi trường production, quy trình phải bảo toàn nội dung và nguồn gốc; khả năng staging/promotion tự động phụ thuộc phiên bản Nexus và công cụ bổ trợ.

## 8. Giai đoạn 4 — Mở rộng sang npm và Docker

Khi Maven đã ổn định, cùng một dịch vụ Nexus có thể dùng cho các hệ sinh thái khác. Mỗi định dạng có protocol và xác thực riêng; không áp dụng nguyên xi thiết lập Maven.

### 8.1. npm: hosted, proxy, group

Một bố cục thường dùng:

| Repository | Loại | Dùng cho |
| --- | --- | --- |
| npm-hosted | hosted | Package nội bộ do nhóm publish |
| npm-proxy | proxy | Cache registry npm upstream |
| npm-group | group | Registry chung để `npm install` |

Ví dụ cấu hình registry tải dependency:

~~~ini
registry=https://nexus.example.internal/repository/npm-group/
~~~

Khi publish package nội bộ, dùng endpoint **npm-hosted**, chẳng hạn:

~~~bash
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
~~~

Cần đăng nhập hoặc cấu hình token dành cho npm theo cơ chế mà Nexus và phiên bản npm hỗ trợ. Token phải được bảo vệ trong CI; không để credential nằm trực tiếp trong `.npmrc` được commit. Nếu dùng package scope, có thể đặt registry riêng cho scope để chỉ các package nội bộ đi qua đường mong muốn.

### 8.2. Docker/OCI: registry và endpoint riêng

Với Docker, cần phân biệt:

- **docker-hosted**: nơi đẩy image nội bộ.
- **docker-proxy**: cache image từ registry upstream.
- **docker-group**: đầu mối pull image từ nhiều member.

Docker client dùng endpoint registry dạng `host[:port]`, khác cách Maven/npm sử dụng đường dẫn `/repository/<name>/`. Nhiều triển khai Nexus cấu hình **Docker repository connector** với cổng riêng hoặc reverse proxy theo tên miền. Ví dụ dưới đây giả định đã cấu hình endpoint TLS `registry.example.internal` trỏ tới docker-hosted:

~~~bash
docker login registry.example.internal
docker tag billing-api:1.4.0 registry.example.internal/billing-api:1.4.0
docker push registry.example.internal/billing-api:1.4.0
~~~

Để pull qua docker-group, tổ chức có thể cấp endpoint khác, ví dụ `registry-read.example.internal`. Kiểm tra Docker Bearer Token Realm, chứng chỉ TLS, thiết lập reverse proxy và giới hạn kích thước upload trước khi onboarding nhóm. Không suy ra rằng một URL Maven group cũng dùng được cho Docker.

**Lưu ý về quản trị:** tránh tái sử dụng tag có ý nghĩa phát hành như `1.4.0` để chỉ nhiều nội dung image khác nhau; ở khâu triển khai cần cân nhắc pin bằng digest để giữ đúng nội dung đã xét duyệt.

## 9. Chính sách lưu giữ, dung lượng và dọn dẹp

Kho artifact tăng theo số pipeline, số phiên bản, kích thước package và các bản tải qua proxy. Trước khi đặt cleanup policy, đo mức tăng dung lượng, nhu cầu rollback và mức sử dụng thực tế. Quy tắc ví dụ:

| Đối tượng | Chính sách gợi ý | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Maven SNAPSHOT | Giữ bản gần đây theo thời gian/số phiên bản; xóa bản cũ không còn sử dụng | Một môi trường kiểm thử còn pin snapshot cũ sẽ thất bại |
| Maven release | Giữ theo vòng đời sản phẩm; cần duyệt trước khi xóa | Mất khả năng rollback và tái dựng |
| npm package nội bộ | Giữ phiên bản được tham chiếu; dọn bản thử theo chính sách | Package trong lockfile không còn tải được |
| Docker tags/images | Dọn tag không sử dụng và xét kỹ phần layer còn chia sẻ | Triển khai/rollback bị thiếu image |
| Proxy cache | Điều chỉnh tuổi cache và dung lượng theo nhu cầu | Cache miss gây phụ thuộc upstream; eviction quá mức tăng tải mạng |

Với Nexus, cleanup policy và tác vụ dọn dẹp được cấu hình theo khả năng của **phiên bản đang chạy**. Cần kiểm tra tiêu chí lọc, repository đích, công việc định kỳ và tác động đến dung lượng blob store thực tế. Việc xóa component và việc thu hồi dung lượng lưu trữ có thể là các bước khác nhau; không giả định xóa một bản ghi làm dung lượng ổ đĩa giảm ngay.

Một công thức ước lượng sơ bộ:

~~~text
Dung lượng artifact mới / tháng
  ≈ số build publish / ngày × kích thước trung bình × 30

Nhu cầu lưu trữ
  ≈ artifact còn giữ + proxy cache + metadata + khoảng trống vận hành
~~~

Đây chỉ là ước lượng đầu vào; lớp/layer chia sẻ ở Docker, nhiều loại asset, cơ chế deduplication và mức nén có thể làm số liệu thực tế khác đáng kể. Theo dõi tốc độ tăng và cảnh báo sớm thay vì đợi ổ đầy.

## 10. Sao lưu, khôi phục và vận hành dịch vụ dùng chung

### 10.1. Sao lưu đủ thành phần

Một bản backup chỉ gồm thư mục JAR **chưa đủ** để khôi phục Nexus. Theo hướng dẫn của phiên bản/kiến trúc đã cài, cần bảo vệ đồng bộ:

- **Blob stores** chứa nội dung package.
- **Metadata/database** mô tả repository, component, asset và trạng thái ứng dụng.
- **Cấu hình và secrets** cần thiết để tái tạo dịch vụ: kết nối, TLS, tích hợp định danh và chính sách hạ tầng, với quy trình lưu bí mật an toàn.
- **Thông tin khôi phục**: phiên bản Nexus tương thích, sơ đồ đường dẫn/dung lượng, thứ tự khôi phục và cách xác minh.

Phương pháp snapshot/backup phải cho trạng thái nhất quán giữa blob và metadata; quy trình phù hợp phụ thuộc backend đang sử dụng và hướng dẫn chính thức của bản triển khai. Cần lưu backup ở vị trí tách biệt với máy Nexus, bảo vệ quyền truy cập và kiểm tra khả năng đọc lại.

**Bài thử restore:** dựng môi trường cô lập, khôi phục dữ liệu nhất quán, khởi động Nexus với phiên bản tương thích, rồi kiểm tra download một release và một snapshot tiêu biểu, xác thực tài khoản, quyền, checksum và các repository đang hoạt động. Ghi lại thời gian thực tế để biết RTO có đáp ứng yêu cầu hay không. Không dùng bản backup chưa từng phục hồi thử làm bằng chứng duy nhất cho khả năng khôi phục.

### 10.2. Giám sát và cảnh báo

Ít nhất nên giám sát: tỷ lệ lỗi HTTP khi tải/publish, latency, dung lượng khả dụng và tốc độ tăng của blob store, sức khỏe tiến trình, tài nguyên máy, kết quả các scheduled tasks, thời hạn chứng chỉ và kết quả backup/restore test. Kết hợp log ứng dụng, access log và log reverse proxy để xác định lỗi nằm ở client, network hay Nexus.

Định nghĩa chỉ tiêu dịch vụ dựa trên nhu cầu thực, ví dụ độ sẵn sàng tải dependency trong giờ làm việc hoặc thời gian phản hồi publish với artifact cỡ điển hình. Không áp đặt một SLO chung cho mọi tổ chức khi chưa có đường cơ sở đo lường.

### 10.3. Bảng xử lý sự cố thường gặp

| Triệu chứng | Khả năng cần kiểm tra | Hướng xử lý đầu tiên |
| --- | --- | --- |
| HTTP **401** | Thiếu/sai credential, token hết hạn | Kiểm tra server ID Maven, secret CI, cơ chế xác thực của client |
| HTTP **403** | Tài khoản đã nhận diện nhưng thiếu privilege | Kiểm tra quyền trên hosted/group tương ứng; không cấp admin để thử |
| HTTP **404** khi resolve | Sai group URL, tọa độ, phiên bản; cache/metadata chưa đồng bộ | Kiểm tra đường dẫn, tên version và artifact có thực tại hosted/upstream |
| HTTP **400/409** khi deploy | Sai repository policy, cố ghi đè release hoặc dữ liệu không hợp lệ | Đối chiếu POM version, hosted repo đích và deployment policy |
| HTTP **502/504** qua reverse proxy | Backend chậm/không kết nối được, timeout, upload lớn | So khớp log proxy và Nexus, kiểm tra sức khỏe backend |
| TLS handshake/certificate error | CA, hostname, chuỗi chứng chỉ hoặc truststore sai | Xác minh chứng chỉ từ chính runner/client gặp lỗi |
| Build thỉnh thoảng thất bại | Upstream rate-limit, mạng, cache miss, tài nguyên thiếu | Đối chiếu thời điểm lỗi với log, metrics và trạng thái proxy |
| Dung lượng tăng nhanh | Snapshot publish dày, cache mở rộng, cleanup chưa hoàn tất | Phân tích theo kho, đặt retention đúng trước khi xóa dữ liệu |

Chọn một lần chạy thất bại cụ thể làm mốc điều tra: lưu URL, mã HTTP, thời điểm, repository, client, tọa độ và request ID nếu có. Thử bằng tài khoản với quyền tương đương để tái hiện; không công khai header Authorization hay token trong báo cáo.

### 10.4. Nâng cấp và thay đổi cấu hình

Nexus là dịch vụ chung nên phải có bảo trì có kiểm soát. Trước khi nâng cấp: đọc ghi chú phát hành và yêu cầu tương thích của phiên bản đích; lưu backup có thể phục hồi; kiểm tra plugin, Java/runtime, database, blob store và dung lượng; thông báo cửa sổ bảo trì; thực hiện smoke test Maven/npm/Docker sau nâng cấp.

Thay đổi repository member, thứ tự group hoặc policy cache có thể ảnh hưởng việc resolve dependency ngay cả khi hostname không đổi. Ghi lại cấu hình trước/sau và thử trên workload đại diện.

## 11. Đưa nhiều nhóm lên Nexus mà không làm gián đoạn phát hành

Một kế hoạch chuyển đổi an toàn có thứ tự sau:

1. **Lập danh mục hiện trạng:** nhóm nào đang publish đâu, ứng dụng đang lấy dependency từ đâu, phiên bản nào cần giữ, đường mạng và credentials.
2. **Chuẩn bị endpoint mới:** tạo hosted/proxy/group, kiểm thử TLS, quyền, logging và backup; thống nhất quy ước `groupId` và version.
3. **Chạy pilot:** chọn thư viện dùng chung, đưa producer vào CI publish, chuyển một consumer sang `maven-public`, xác minh tải thành công trên runner sạch.
4. **Mở rộng có theo dõi:** chuyển các consumer theo đợt, so sánh tốc độ build, lỗi resolution, cache hit/miss và quyền truy cập.
5. **Ngừng đường phát hành cũ:** sau khi đã đối chiếu artifact/checksum và xác minh không còn consumer phụ thuộc đích cũ; lưu hướng dẫn rollback.

**Lưu ý:** nếu có cùng tọa độ Maven ở kho cũ và kho mới nhưng checksum khác nhau, phải giải quyết xung đột trước khi group hoặc mirror được đưa vào sử dụng rộng rãi. Không cho hai pipeline độc lập publish những byte khác nhau dưới cùng một release version.

### Ví dụ tình huống

Nhóm **Billing** phát hành `com.example.platform:billing-client:1.4.0`. Nhóm **Checkout** đang chép thủ công JAR vào CI. Sau khi chuyển đổi:

- Billing publish `1.4.0` một lần vào `maven-releases` bằng CI account của nhóm.
- Checkout khai báo dependency `com.example.platform:billing-client:1.4.0` trong POM và resolve qua `maven-public`.
- Khi Billing chuẩn bị `1.5.0-SNAPSHOT`, Checkout có thể thử nghiệm riêng mà không ảnh hưởng bản `1.4.0` đang triển khai.
- Nếu release `1.5.0` gặp sự cố, nhóm triển khai chọn lại `1.4.0`; không cần build lại nhánh cũ để tạo artifact cùng tên.
- Nhóm platform quản lý quyền, backup, dung lượng và khôi phục; Billing chịu trách nhiệm độ đúng của thư viện và thông tin phát hành.

Đây là thời điểm Nexus chuyển từ một nơi đặt JAR thành **dịch vụ dùng chung có hợp đồng sử dụng**.

## 12. Checklist nghiệm thu dịch vụ artifact

Đánh dấu các hạng mục bằng bằng chứng thực tế (pipeline run, log, URL hoặc biên bản khôi phục), không chỉ bằng ảnh màn hình cấu hình.

| Kiểm tra | Bằng chứng kỳ vọng |
| --- | --- |
| Producer publish SNAPSHOT | Job thành công; POM/JAR/metadata nằm trong maven-snapshots |
| Producer publish release | Job thành công; release bất biến và bị từ chối khi cố overwrite |
| Consumer sạch resolve qua group | Build thành công; artifact được lấy từ maven-public |
| Tài khoản publish đúng phạm vi | CI nhóm A ghi được kho được cấp, bị chặn ở kho không được cấp |
| Secret và TLS | Không có credential thật trong repo/log; kết nối được xác thực |
| Cache/proxy | Dependency hợp lệ được tải từ upstream và cache theo chính sách |
| CI/CD và truy vết | Artifact liên hệ được với commit, phiên bản, pipeline run và checksum |
| Cleanup | Có policy khác nhau cho snapshot và release, đã đánh giá tác động |
| Backup/restore | Restore thử được, có log thời gian và kiểm tra checksum |
| Giám sát và xử lý sự cố | Có cảnh báo dung lượng, lỗi, kết quả backup và người nhận trách nhiệm |
| npm/Docker (nếu triển khai) | Publish/pull qua đúng hosted/group endpoint, xác thực và TLS hoạt động |

**Tiêu chí thành công cốt lõi:** nhóm phát triển khác có thể tự tích hợp Maven bằng tài liệu chuẩn, pipeline publish an toàn bằng quyền tối thiểu, artifact đã phát hành có thể truy lại và dịch vụ có khả năng được khôi phục khi có sự cố.

## 13. Bài thực hành cuối bài

**Bối cảnh:** một công ty có ba nhóm Java. Trước đây nhóm A chép JAR qua thư mục mạng; nhóm B lấy dependency trực tiếp từ Maven Central; nhóm C muốn triển khai tự động hàng ngày. Công ty cần xây một dịch vụ Nexus dùng chung trước khi bổ sung npm và Docker.

**Yêu cầu thực hành:**

1. Thiết kế bốn repository Maven gồm hai hosted (releases/snapshots), một proxy và một group; vẽ sơ đồ client đọc/publish.
2. Tạo một thư viện `com.example.training:shared-api:0.1.0-SNAPSHOT`, publish vào snapshot hosted bằng tài khoản CI, rồi dùng project khác resolve qua group.
3. Phát hành `0.1.0` vào releases; thử publish lại cùng version để chứng minh policy bất biến.
4. Tạo vai trò consumer và publisher; chứng minh consumer không có quyền publish.
5. Đề xuất retention cho snapshots, quy trình backup/restore và ít nhất ba tín hiệu cảnh báo.
6. Mô tả cách thêm npm-hosted/npm-proxy/npm-group, sau đó lập phương án endpoint Docker registry qua TLS mà không lẫn lộn URL Maven.

**Câu hỏi tự kiểm tra:**

- Vì sao chỉ có hosted repository chưa giải quyết đầy đủ bài toán dependency từ upstream?
- Vì sao ứng dụng nên tải qua group, trong khi pipeline phải publish tới hosted?
- Có thể dùng `maven-public` làm đích `distributionManagement` không? Vì sao?
- Tại sao giữ nguyên checksum của release có ý nghĩa quan trọng cho rollback?
- Những thành phần nào cần được khôi phục cùng nhau để Nexus thực sự sử dụng được?

Nếu người học trả lời được các câu hỏi và hoàn tất phép thử producer-consumer, họ đã có nền tảng để vận hành Nexus theo mô hình một dịch vụ artifact dùng chung và tiếp tục mở rộng hệ thống theo nhu cầu phát hành thực tế.
