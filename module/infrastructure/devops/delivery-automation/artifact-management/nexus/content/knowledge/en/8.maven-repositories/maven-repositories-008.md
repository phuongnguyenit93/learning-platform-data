# Chọn deployment policy và kiểm soát ghi đè phiên bản trong Maven repository

## 1. Tình huống khởi đầu: vì sao cùng một phiên bản lại có hai nội dung?

Giả sử pipeline phát hành thư viện Java lên **Sonatype Nexus Repository** với tọa độ Maven:

~~~text
com.example.platform:payment-client:2.3.0
~~~

Ngày thứ Hai, bản `2.3.0` được build từ commit A. Ngày thứ Ba, một người sửa mã rồi chạy lại pipeline nhưng vẫn giữ `<version>2.3.0</version>`. Nếu kho chấp nhận ghi đè, một ứng dụng đã tải JAR từ hôm trước có thể dùng nội dung A, còn ứng dụng tải hôm sau lại nhận nội dung B dưới **cùng một tọa độ**.

Hệ quả là khó tái hiện build, kiểm chứng checksum, truy nguồn thay đổi hoặc rollback. Ngay cả khi package đã được kiểm thử, việc thay byte mà không thay version khiến bản được triển khai có thể khác bản được phê duyệt.

**Deployment policy** trong Maven hosted repository của Nexus quyết định repo có tiếp nhận upload mới, có cho ghi đè asset đã tồn tại hay chỉ phục vụ đọc. Chính sách này cần được thiết kế cùng **Maven version policy** (Release/Snapshot/Mixed), quyền CI và cách cấp phiên bản.

Bài thuộc chương **Kho Maven** trong module học vận hành Sonatype Nexus Repository cho chuỗi build/phát hành. Nội dung tập trung vào việc chọn policy phù hợp cho **Maven hosted**, xác minh bằng Maven client, và xử lý việc publish trùng phiên bản. Các khái niệm hosted, proxy và group được dùng để đặt chính sách vào đúng vị trí trong kiến trúc Nexus.

Sau bài này, bạn có thể:

1. Phân biệt chính xác **Maven version policy**, **deployment policy** và **quy tắc cấp phiên bản** của dự án.
2. Chọn `Disable redeploy`, `Allow redeploy` hoặc `Read-only` theo vòng đời release/snapshot.
3. Cấu hình URL `distributionManagement` để Maven deploy tới hosted thay vì group.
4. Thiết kế pipeline ngăn trùng release và kiểm chứng không có hành vi ghi đè ngoài ý muốn.
5. Phân tích lỗi deploy do version policy, deployment policy, quyền, URL hoặc kết nối.
6. Đối chiếu checksum và lịch sử build để xử lý tình huống một phiên bản đã tồn tại.

> Tên kho, URL, tọa độ và mã lỗi minh họa trong bài không phản ánh một Nexus cụ thể. Tên trường UI và hành vi trả mã HTTP có thể khác theo phiên bản Nexus Repository 3, phiên bản Maven, cơ chế reverse proxy và cách client upload. Hãy kiểm chứng trong môi trường thử nghiệm trước khi áp dụng cho dịch vụ dùng chung.

## 2. Ba lớp quy tắc thường bị nhầm lẫn

### 2.1. Maven version policy: phiên bản nào hợp lệ?

Một Maven hosted repository trong Nexus có **Version policy**, thường với các lựa chọn:

| Version policy | Ý nghĩa | Cách dùng phổ biến |
| --- | --- | --- |
| **Release** | Chấp nhận các artifact Maven có version phát hành, không mang hậu tố `-SNAPSHOT` | `maven-releases` |
| **Snapshot** | Chấp nhận artifact/version theo cơ chế Maven SNAPSHOT | `maven-snapshots` |
| **Mixed** | Cho phép cả release và snapshot theo chính sách tương ứng | Môi trường có lý do đặc biệt để chung kho |

Ví dụ:

~~~text
2.3.0            -> Release
2.4.0-SNAPSHOT   -> Snapshot
2.4.0-beta.1     -> Vẫn là phiên bản không có hậu tố -SNAPSHOT
~~~

Maven phân biệt snapshot chủ yếu bằng hậu tố `-SNAPSHOT`; các phiên bản kiểu `-RC1`, `-beta`, `-alpha` **không tự trở thành snapshot Maven**. Tổ chức có thể đặt quy tắc release riêng cho prerelease, nhưng không được nhầm quy tắc đó với bộ lọc snapshot của repository.

### 2.2. Deployment policy: được phép ghi những gì?

Deployment policy điều khiển hành vi **upload/redeploy asset** của hosted repository. Những lựa chọn thường thấy trong Nexus Repository 3:

| Deployment policy | Hành vi dự kiến | Rủi ro hoặc mục đích |
| --- | --- | --- |
| **Disable redeploy** | Cho phép publish asset mới; từ chối ghi đè cùng asset/path đã có | Phù hợp giữ nội dung release ổn định |
| **Allow redeploy** | Cho phép upload lại và ghi đè nội dung tại cùng asset/path khi các điều kiện khác cho phép | Hữu ích cho một số workflow snapshot/phát triển, nhưng không phù hợp mặc định cho release bất biến |
| **Read-only** | Không tiếp nhận upload mới qua đường deploy thông thường; nội dung hiện có vẫn có thể phục vụ đọc nếu có quyền | Đóng băng kho, migration/cutover hoặc giai đoạn chỉ đọc có kiểm soát |

**Version policy** trả lời “loại phiên bản này có được nhận vào repository không?”. **Deployment policy** trả lời “asset/path này được tạo mới, ghi đè hay không được ghi?”. Hai chính sách hoạt động đồng thời.

Chẳng hạn, một kho cấu hình `Release + Allow redeploy` có thể nhận release mới và có thể ghi đè release cũ, nên **Release policy một mình không bảo đảm bất biến**.

### 2.3. Project version và quyền phát hành

Bên cạnh hai policy phía Nexus còn có:

- **Phiên bản trong POM**: `<version>2.3.0</version>` hoặc `<version>2.4.0-SNAPSHOT</version>`.
- **CI release rules**: chỉ nhánh/tag được bảo vệ mới được publish release; metadata phát hành liên kết tới commit và pipeline run.
- **Repository privilege**: tài khoản CI có quyền ghi đúng hosted, tránh cấp delete/admin không cần thiết.
- **Quy ước bất biến**: một version release đã phát hành phải tham chiếu tới cùng byte nội dung và đủ thông tin để truy lại.

Nexus deployment policy giúp thực thi rào chắn ở tầng kho, nhưng **không thay thế hoàn toàn quản trị quyền và provenance**. Người có quyền quản trị sâu vẫn có thể thay policy hoặc xóa artifact nếu không được kiểm soát; `Disable redeploy` không tự biến kho thành hệ thống lưu trữ WORM hoặc cơ chế chữ ký mật mã.

## 3. Release và Snapshot có vòng đời khác nhau

### 3.1. Release là đơn vị được phê duyệt

Release thường được dùng trong staging, production, rollback và các hệ thống consumer độc lập. Với một tọa độ:

~~~text
com.example.platform:payment-client:2.3.0
~~~

mọi lần resolve hợp lệ cần nhận lại nội dung đã được phát hành dưới version đó. Nếu cần sửa bug, hãy phát hành **2.3.1** (hoặc version mới theo quy tắc tổ chức), rồi chọn phiên bản nào được triển khai.

Đối với Maven release, thiết kế mặc định có thể là:

~~~text
Repository:         maven-releases
Format/type:        maven2 / hosted
Version policy:     Release
Deployment policy:  Disable redeploy
Producer:           CI release account
Consumer:           Maven group / application builds
~~~

**Không ghi đè release** giúp hỗ trợ kiểm tra checksum, truy nguồn từ commit và rollback về version đã biết.

### 3.2. Snapshot phục vụ vòng lặp phát triển

SNAPSHOT cho phép nhiều bản build liên tiếp của một version phát triển:

~~~text
com.example.platform:payment-client:2.4.0-SNAPSHOT
~~~

Trong cách deploy Maven snapshot thông dụng, phiên bản logic `2.4.0-SNAPSHOT` có thể ánh xạ tới các asset gắn timestamp và số build, ví dụ:

~~~text
payment-client-2.4.0-20261130.023000-1.jar
payment-client-2.4.0-20261130.031500-2.jar
maven-metadata.xml
~~~

Đây là **minh họa mẫu tên**, không phải danh sách file được bảo đảm cho mỗi lần deploy. `maven-metadata.xml` mô tả các phiên bản snapshot để consumer resolve bản phù hợp. Cách triển khai timestamp/build number, metadata và việc ghi cập nhật asset phụ thuộc Maven và Nexus.

Vì snapshot có thể cần cập nhật metadata liên tục, thiết kế phổ biến là:

~~~text
Repository:         maven-snapshots
Format/type:        maven2 / hosted
Version policy:     Snapshot
Deployment policy:  Allow redeploy
Retention:          Cleanup snapshot cũ theo nhu cầu
~~~

Điểm quan trọng: **snapshot có tính thay đổi theo thời gian**, ngay cả khi các file snapshot gắn timestamp riêng không bị ghi đè. Nếu muốn áp dụng `Disable redeploy` cho snapshot vì chính sách riêng, cần kiểm thử toàn bộ flow publish và cập nhật metadata trên đúng phiên bản Nexus/Maven; không chỉ thử upload một JAR duy nhất rồi kết luận ổn.

### 3.3. Vì sao không nên dùng Mixed cho mọi trường hợp?

`Mixed` có thể tiện cho một số workflow cũ, nhưng gộp release và snapshot vào cùng hosted repository làm phức tạp:

- Chính sách chặn ghi đè release nhưng vẫn cập nhật snapshot.
- Phân quyền giữa pipeline release và pipeline nhánh phát triển.
- Cleanup/retention: release cần giữ, snapshot có thể bị xóa theo thời gian.
- Báo cáo và điều tra khi nhiều producer dùng chung một URL publish.

Không phải `Mixed` luôn sai; nhưng nếu ưu tiên rõ ràng về immutable release và vòng đời snapshot, **hai hosted riêng** dễ quản trị và kiểm chứng hơn.

## 4. Ma trận quyết định chọn policy

| Mục đích repository | Version policy | Deployment policy gợi ý | Lý do |
| --- | --- | --- | --- |
| Hosted Maven release dùng cho production | Release | **Disable redeploy** | Cấm thay asset đã công bố dưới cùng đường dẫn |
| Hosted Maven snapshot cho CI phát triển | Snapshot | **Allow redeploy** | Phù hợp quy trình cập nhật snapshot metadata và vòng lặp publish |
| Hosted release đã ngừng nhận bản mới trong cutover | Release | **Read-only** | Giữ phục vụ đọc trong khi chặn publish |
| Hosted dùng để tiếp nhận artifact cũ khi migration | Tùy dữ liệu | Quyết định theo kịch bản migration, thường bảo vệ khỏi overwrite | Tránh mất byte gốc và tránh cấu hình tạm kéo dài |
| Hosted thử nghiệm trong lab | Release/Snapshot theo bài thử | Theo mục tiêu thử nghiệm | Có thể thử hành vi từng policy bằng version bỏ đi |
| Mixed repository phục vụ hệ thống legacy | Mixed | Cần đánh giá đặc thù trước | Một policy ghi áp dụng cho cả release và snapshot trong kho |

Đối với **proxy** và **group**, không áp dụng khái niệm deploy vào hosted theo cách trên: proxy lấy dữ liệu từ upstream, group tổng hợp nhiều repository để consumer tải. **Không thiết kế `distributionManagement` tới group** rồi mong deployment policy của các member tự chọn nơi ghi.

### Sơ đồ đường ghi và đường đọc

~~~mermaid
flowchart LR
  CI1["CI release (tag bảo vệ)"] -->|"mvn deploy, version 2.3.0"| R["maven-releases hosted
Release + Disable redeploy"]
  CI2["CI development"] -->|"mvn deploy, 2.4.0-SNAPSHOT"| S["maven-snapshots hosted
Snapshot + Allow redeploy"]
  C["Maven / CI consumer"] -->|"Resolve dependency"| G["maven-public group"]
  G --> R
  G --> S
  G --> P["maven-central proxy"]
  P --> U["Maven Central"]
~~~

Các tên `maven-releases`, `maven-snapshots`, `maven-public` là quy ước ví dụ, không phải tên cố định của Nexus. Group có thể bỏ snapshot nếu consumer production không được phép tải dependency snapshot.

## 5. Cách áp dụng chính sách trong giao diện Nexus

Các bước thao tác sau phù hợp mô hình quản trị Nexus Repository 3, còn tên chính xác của mục giao diện có thể thay đổi tùy bản:

1. Đăng nhập bằng tài khoản có quyền quản lý repository trên môi trường được cấp phép.
2. Mở **Administration** và danh sách **Repositories**.
3. Chọn repository hiện có hoặc tạo repository **maven2 (hosted)** mới.
4. Đặt tên và cấu hình **Version policy**: `Release` hoặc `Snapshot`.
5. Cấu hình **Deployment policy**: `Disable redeploy`, `Allow redeploy` hoặc `Read-only`, theo ma trận quyết định.
6. Kiểm tra **Blob store**, trạng thái online và các mục áp dụng như layout policy hoặc cleanup policy.
7. Lưu cấu hình nếu được ủy quyền, kiểm tra lại giá trị đã lưu và ghi nhận thay đổi.
8. Kiểm tra riêng với tài khoản **CI publisher** và **consumer** ở môi trường thử nghiệm.

Một số bản Nexus có trường **Layout policy** (ví dụ Strict/Permissive) để kiểm soát mức tuân thủ cấu trúc Maven. Layout policy liên quan đường dẫn/metadata, **không thay thế Deployment policy**. Tên trường và lựa chọn chính xác phải được xác nhận trên phiên bản đang chạy.

### 5.1. Vì sao không đổi policy trực tiếp khi đang có pipeline?

Nếu đổi một kho release từ `Disable redeploy` sang `Allow redeploy` trong lúc CI còn publish, cùng tọa độ đã tồn tại có thể bị thay byte. Nếu chuyển đột ngột sang `Read-only`, mọi pipeline dự kiến publish mới có thể thất bại.

Trước thay đổi trên kho dùng chung, cần biết producer, consumer, phiên bản đang deploy, thời điểm publish và rollback plan. Kết hợp bảo vệ quyền CI cùng cảnh báo thay đổi cấu hình để tránh việc tạm bật `Allow redeploy` nhưng quên bật lại.

### 5.2. Quyền xóa khác với quyền ghi

Một tài khoản có quyền upload artifact mới không nhất thiết cần quyền xóa component, sửa repository hoặc tạo cleanup task. Thực thi **nguyên tắc quyền tối thiểu**:

| Vai trò | Quyền cần có | Không nên có |
| --- | --- | --- |
| Maven consumer | Đọc/browse đúng group và kho liên quan | Upload, delete, sửa policy |
| CI release publisher | Publish version mới vào maven-releases | Delete/redeploy release cũ, quản trị repo |
| CI snapshot publisher | Publish vào maven-snapshots | Quản trị releases, xóa tùy ý |
| Repository maintainer | Xem/duyệt các thay đổi chính sách theo phân quyền | Quyền admin toàn cục nếu không cần |
| Nexus operator | Vận hành cấu hình, quyền, backup và sự cố | Dùng tài khoản admin chung cho job build |

Privilege chi tiết khác nhau theo phiên bản/format; kiểm tra bằng tài khoản thử có đúng vai trò, không chỉ dựa vào menu trong UI.

## 6. Cấu hình Maven producer phát hành đúng hosted repository

### 6.1. Ví dụ POM

Trong project `payment-client`, Maven cần tọa độ và URL đích deploy:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.platform</groupId>
  <artifactId>payment-client</artifactId>
  <version>2.4.0-SNAPSHOT</version>
  <packaging>jar</packaging>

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

Đây là POM rút gọn để minh họa tọa độ và `distributionManagement`. Dự án thực tế cần source code, plugins, compiler/toolchain và tests tương ứng. Khi phiên bản kết thúc `-SNAPSHOT`, Maven deploy tới `snapshotRepository`; với `2.4.0`, Maven deploy tới `repository`.

**Không trỏ `distributionManagement` vào Maven group** như `maven-public`. Group phục vụ dependency resolution; chỉ hosted mới là đích publish của producer trong mô hình này.

### 6.2. Maven settings: xác thực và mirror

Tệp settings dành cho CI có thể đặt ở `.mvn/ci-settings.xml`, còn thông tin bí mật được cấp qua môi trường CI:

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
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

Nếu hệ thống cho phép anonymous read, có thể không cần credential cho mirror đọc. Còn với hosted cần xác thực, `server.id` phải khớp `distributionManagement.repository.id` hoặc `snapshotRepository.id`. **Tên server ID không bắt buộc trùng tên repository** nhưng nên đặt rõ nghĩa để tránh lỗi.

`mirrorOf=*` yêu cầu group có thể phục vụ các remote repository mà build cần; với môi trường có repository ngoài đặc thù, cần điều chỉnh thay vì vô tình chặn nguồn dependency. Password và token thật không được lưu trong Git, log hoặc tài liệu học.

Chạy từ máy build có Java/Maven, quyền và kết nối thích hợp:

~~~bash
mvn -B -ntp -s .mvn/ci-settings.xml clean deploy
~~~

Lệnh đi qua các phase build/test tương ứng với POM rồi chạy `deploy`. Thành công của Maven client cần được kiểm tra cùng trạng thái artifact trong Nexus, không chỉ qua một dòng log upload.

## 7. Chính xác điều gì có thể bị ghi đè?

### 7.1. Phân biệt component, asset và metadata

Một Maven release thường bao gồm nhiều asset:

~~~text
com/example/platform/payment-client/2.3.0/
  payment-client-2.3.0.pom
  payment-client-2.3.0.jar
  payment-client-2.3.0-sources.jar      (nếu có)
  payment-client-2.3.0-javadoc.jar      (nếu có)
~~~

Nexus có thể lưu thêm checksum và metadata theo cách định dạng Maven yêu cầu. **Component** là đơn vị package/version được quản lý; **asset** là tệp cụ thể có đường dẫn và nội dung.

Deployment policy được áp dụng trên thao tác upload/ghi đè asset qua cơ chế triển khai được Nexus hỗ trợ. Chính vì một component có nhiều asset, một lượt `mvn deploy` có thể bao gồm nhiều request và metadata updates. Không giả định toàn bộ lượt deploy nhiều asset là **một transaction nguyên tử**: khi một request cuối bị từ chối, những asset trước đó có thể đã được tạo hoặc có trạng thái cần đối chiếu.

Do đó, khi một lượt redeploy thất bại, phải kiểm tra component/asset và checksum ở repository trước khi sửa hoặc chạy lại; **không tự xóa file blob**.

### 7.2. Release không nên được sửa theo cùng version

Với `Disable redeploy`, nếu một upload nhắm tới **asset/path đã tồn tại**, Nexus dự kiến từ chối việc thay nó. Điều này ngăn ghi đè trực tiếp một JAR/POM đã phát hành theo đường upload thông thường.

Tuy nhiên, **một upload tới asset mới dưới cùng thư mục/version chưa chắc bị chặn chỉ vì version đã tồn tại**. Ví dụ một lần build đầu chỉ publish JAR/POM; lần sau thử bổ sung classifier sources ở một path chưa có. Chính sách là rào chắn đối với ghi đè asset, không nên coi là cơ chế “khóa vĩnh viễn toàn bộ tọa độ version” cho mọi loại asset tương lai.

Để đạt bất biến ở mức release package, ngoài policy phải kiểm soát quy trình publish, danh sách asset dự kiến, quyền, phiên bản và kiểm thử sau phát hành.

### 7.3. Metadata snapshot có thể cần được cập nhật

Các file `maven-metadata.xml` là một phần của cơ chế Maven để consumer tìm đúng bản snapshot timestamped. Pipeline thường tạo asset snapshot mới, đồng thời phải cập nhật metadata phục vụ resolution. Vì vậy, chính sách snapshot cần được thử với **hai lần publish liên tiếp cùng base version** và một lần consumer resolve, thay vì chỉ kiểm tra rằng request đầu tiên được chấp nhận.

Nếu muốn cho snapshot bất biến hoàn toàn vì yêu cầu audit, cân nhắc **version duy nhất cho từng build** hoặc một release/prerelease được cấp phiên bản mới, cộng với chính sách kho và quy tắc consume cố định. Không thể chỉ thay một tùy chọn trong UI mà bảo đảm mọi Maven client tự nhận đúng phiên bản mong muốn.

## 8. Kiểm thử policy bằng ma trận có thể tái hiện

Thực hiện trên **Nexus lab hoặc hosted repository thử nghiệm** được phép dùng, với package/version riêng để không ảnh hưởng production. Một kế hoạch thử ngắn:

| Lần | Repository | Version | Hành động | Kỳ vọng |
| --- | --- | --- | --- | --- |
| A1 | `maven-releases` (Release + Disable redeploy) | `0.1.0` | Publish mới | Thành công nếu đủ quyền, POM và artifact hợp lệ |
| A2 | Cùng kho | `0.1.0` | Publish lại cùng các asset/path | Ghi đè bị từ chối |
| A3 | Cùng kho | `0.1.1` | Publish mới | Thành công nếu đủ điều kiện |
| B1 | `maven-snapshots` (Snapshot + Allow redeploy) | `0.2.0-SNAPSHOT` | Publish build 1 | Thành công |
| B2 | Cùng kho | `0.2.0-SNAPSHOT` | Publish build 2 | Thành công theo workflow snapshot thông dụng; metadata cập nhật |
| B3 | Cùng kho | `0.2.0-SNAPSHOT` | Consumer resolve sau build 2 | Maven nhận bản snapshot phù hợp metadata/update policy |
| C1 | `maven-releases` (Read-only) | `0.1.2` | Publish mới | Bị từ chối |
| D1 | `maven-releases` (Release) | `0.3.0-SNAPSHOT` | Publish snapshot | Bị từ chối theo version policy |

Các kỳ vọng cần đối chiếu response và giao diện của bản Nexus cụ thể. Nếu thử snapshot với cùng source tree, vẫn phải phân biệt hai lần publish có cùng byte hay không và có tạo timestamp mới hay không.

### 8.1. Chuẩn bị artifact thử nghiệm

Dùng một project Maven nhỏ mang tên `repo-policy-lab`, POM có:

~~~xml
<groupId>com.example.training</groupId>
<artifactId>repo-policy-lab</artifactId>
<version>0.1.0</version>
~~~

Để chạy nhiều vòng mà vẫn bảo toàn dữ liệu test:

1. Xác nhận trong môi trường thử nghiệm chưa tồn tại version `0.1.0`.
2. Chạy `mvn clean deploy` với đúng settings và URL hosted.
3. Ghi tọa độ, thời điểm, mã HTTP, đường dẫn POM/JAR và checksum.
4. Chạy lại cùng version để xác minh từ chối overwrite.
5. So sánh checksum sau lượt bị từ chối với checksum ban đầu.
6. Chuyển POM sang `0.1.1` và publish lại để xác minh version mới đi qua.

Nếu `0.1.0` đã tồn tại từ lần thử trước, hãy dùng version thử nghiệm khác. Không xóa hoặc bật `Allow redeploy` với release thật chỉ để lặp lại bài học.

### 8.2. Xác minh bằng checksum

Một cách kiểm chứng tính bất biến là lưu hash SHA-256 của tệp JAR được publish. Tính hash ở máy build bằng công cụ phù hợp:

~~~bash
sha256sum target/repo-policy-lab-0.1.0.jar
~~~

Trên hệ điều hành khác có thể dùng công cụ tính SHA-256 tương ứng, chẳng hạn PowerShell `Get-FileHash -Algorithm SHA256`. Để tránh lỗi cache, lấy lại artifact bằng Maven hoặc HTTP client từ endpoint thực sự, rồi tính hash trên tệp được tải về.

Ví dụ bảng bằng chứng:

| Kiểm tra | SHA-256 | Kết quả |
| --- | --- | --- |
| Build A, upload lần 1 | `SHA256_A` | Publish thành công |
| Tải sau lần 1 | `SHA256_A` | Trùng |
| Build B (đã sửa code) cùng version | `SHA256_B` | Không được ghi đè |
| Tải sau nỗ lực redeploy | `SHA256_A` | Byte ở Nexus không đổi |

Các chuỗi `SHA256_A`, `SHA256_B` là placeholder để ghi giá trị thật, **không phải hash hợp lệ**. Sự trùng khớp hash xác nhận nội dung tệp so sánh là giống nhau với xác suất rất cao; nguồn gốc build vẫn cần pipeline provenance, quyền truy cập và bản ghi phiên bản.

### 8.3. Kiểm tra phần asset còn thiếu sau deploy lỗi

Nếu upload nhiều asset và lỗi xảy ra ở bước sau, kiểm tra xem POM, JAR, metadata và các classifier có đầy đủ hay không. Không giả định một mã lỗi cuối cùng có nghĩa **mọi** request trước đều bị rollback. Những bước khắc phục có thể gồm phát hành version mới hoặc một thủ tục quản trị được phê duyệt; thao tác xóa/sửa thủ công trên repository production phải được kiểm soát vì ảnh hưởng consumer.

## 9. Tích hợp chính sách vào CI/CD

### 9.1. Nguyên tắc kiểm soát hai đầu

Tầng **Nexus** đặt rào chắn ghi đè. Tầng **CI** quyết định khi nào phiên bản mới được xuất bản và ai có quyền làm việc đó. Dùng cả hai tầng giúp giảm lỗi cấu hình hoặc thao tác thủ công.

Một pipeline ví dụ:

~~~mermaid
flowchart TD
  A["Commit / pull request / tag"] --> B["Checkout và xác định Maven version"]
  B --> C["Build + unit/integration tests"]
  C --> D{"Chất lượng đạt?"}
  D -->|"Không"| STOP["Dừng; ghi log"]
  D -->|"Có"| E{"Nguồn phát hành"}
  E -->|"PR"| PR["Không publish release"]
  E -->|"Nhánh phát triển"| F{"Version kết thúc -SNAPSHOT?"}
  F -->|"Có"| S["Publish maven-snapshots"]
  F -->|"Không"| STOP
  E -->|"Tag release được bảo vệ"| R{"Version release mới hợp lệ?"}
  R -->|"Có"| U["Publish maven-releases (immutable)"]
  R -->|"Không"| STOP
  S --> V["Xác minh metadata và artifact"]
  U --> V
  V --> W["Ghi tọa độ, checksum và CI run ID"]
~~~

Sơ đồ không buộc CI phải chạy riêng mọi bước, nhưng thể hiện ranh giới quan trọng giữa pull request, build phát triển và release được phê duyệt.

### 9.2. Các kiểm tra nên có trước khi publish

| Kiểm tra | Lý do |
| --- | --- |
| Version của POM khớp loại pipeline | Tránh publish release dưới nhánh phát triển hoặc publish SNAPSHOT dưới tag release |
| Tag release được bảo vệ và gắn với commit xác định | Truy vết được source tạo artifact |
| Unit/integration/security/quality gates cần thiết đã đạt | Không phát hành package chưa qua tiêu chí chất lượng |
| Version chưa được phát hành dưới tọa độ dự kiến | Tránh lỗi deploy muộn và giảm khả năng đè nội dung |
| Tài khoản CI chỉ có privilege trên hosted đích | Không để workflow của team A thay artifact team B |
| Repository đang có đúng version/deployment policy | Phát hiện cấu hình bị thay đổi trước đợt release |
| Không có hai pipeline đồng thời publish cùng release | Tránh race condition khi kiểm tra rồi upload |
| Build ghi được checksum, commit và CI run ID | Hỗ trợ audit, tái hiện và rollback |

Bước “version chưa tồn tại” là **kiểm tra tiện ích**, không thay được rào chắn `Disable redeploy` phía server: hai pipeline có thể đồng thời thấy version chưa tồn tại. Nexus phải tiếp tục chặn ghi đè ở thời điểm upload.

### 9.3. Pseudocode kiểm soát pipeline

~~~text
verify_branch_and_tag_policy()
maven_version = read_project_version()

if release_tag:
    require(maven_version is not a SNAPSHOT)
    require(tag_matches_release_version(maven_version))
    run_tests_and_quality_gates()
    ensure_release_not_previously_published()
    publish_to_maven_releases()
    verify_download_and_record_checksum()
elif trusted_development_branch:
    require(maven_version ends with "-SNAPSHOT")
    run_tests()
    publish_to_maven_snapshots()
else:
    run_tests_only()
~~~

Đây là logic minh họa, không phải mã cấu hình hoàn chỉnh của Jenkins, GitLab CI hay GitHub Actions. Một triển khai thật phải xử lý secret injection, runner trust, các tag được bảo vệ và dữ liệu lỗi.

### 9.4. “Build once, promote the same bytes”

Một lỗi thiết kế là CI build bản `2.3.0` để kiểm thử nhưng lúc triển khai production lại rebuild từ nhánh có thể đã thay đổi. Ngay cả khi source commit không đổi, môi trường, dependency không khóa hoặc công cụ build có thể tạo byte khác.

Quy trình tốt là:

~~~text
Git commit → CI build & test → Maven release artifact (checksum)
           → phê duyệt → deployment lấy đúng artifact/checksum
~~~

Nếu cần chuyển artifact giữa các repository hoặc hệ thống, việc copy/promotion phải **giữ nguyên byte, metadata và provenance** theo cơ chế được công cụ và phiên bản hỗ trợ. Không mặc định rằng mọi bản Nexus có workflow promotion giống nhau hoặc thao tác copy luôn giữ đầy đủ chứng cứ; cần kiểm thử.

## 10. Những lỗi thường gặp và cách phân loại

| Hiện tượng | Nguyên nhân nên kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `401 Unauthorized` | Thiếu/sai thông tin xác thực, server ID Maven không khớp | Kiểm tra `settings.xml`, secret CI và cơ chế auth |
| `403 Forbidden` | Tài khoản đã xác thực nhưng thiếu privilege trên repository đích | Kiểm tra role/read/add/edit phù hợp, không cấp admin để thử |
| `404 Not Found` | Sai URL hosted, đường dẫn sai hoặc endpoint không tồn tại | Kiểm tra repository name/format và reverse proxy |
| `400/409` khi deploy trùng | Deployment policy từ chối ghi đè hoặc version không hợp lệ | Xem log cụ thể, policy, tọa độ và asset đã tồn tại |
| `405 Method Not Allowed` hoặc lỗi tương đương | Trỏ tới group/proxy hoặc HTTP routing sai | Xác minh `distributionManagement` trỏ hosted |
| Release `-SNAPSHOT` bị từ chối | Version policy Release | Đổi đúng version hoặc đích hosted snapshots |
| Mới upload snapshot nhưng consumer thấy bản cũ | Maven metadata/cache/update policy, proxy/group membership | Kiểm tra metadata, URL group, `mvn -U` khi phù hợp |
| Upload báo timeout, retry lại báo trùng version | Lần đầu có thể đã thành công phía server | Kiểm tra component/asset/hash trước khi retry |
| Deploy dừng giữa nhiều asset | Mạng, proxy, storage, request policy | Rà soát asset đã có và checksum, tránh giả định rollback |
| Một version release có checksum khác giữa các môi trường | Ghi đè, rebuild hoặc cache/mirror dùng nguồn khác | Dừng phát hành, truy nguồn và điều tra artifact |
| `mvn deploy` chạy được nhưng không thấy trên repo dự kiến | URL deploy/profile/settings sai, repository đã đổi | Đối chiếu effective settings, log upload và UI Browse |

Mã HTTP cụ thể không nên coi là quy tắc tuyệt đối cho mọi nguyên nhân: Nexus hoặc reverse proxy có thể trả mã khác theo định dạng, phiên bản và điểm thất bại. **Thông điệp lỗi, log client, server, repository configuration và trạng thái artifact** mới là bộ bằng chứng đủ để kết luận.

### 10.1. Lỗi do trỏ sai URL

Cấu hình sai:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-public</id>
    <url>https://nexus.example.internal/repository/maven-public/</url>
  </repository>
</distributionManagement>
~~~

`maven-public` là **group** trong ví dụ, phù hợp tải dependency nhưng không phải nơi publish.

Cấu hình đúng:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
</distributionManagement>
~~~

Đường đọc dependency vẫn có thể dùng Maven mirror group trong `settings.xml`.

### 10.2. Trường hợp timeout sau khi đã upload

Một pipeline báo lỗi network ở cuối `mvn deploy`. Lập tức retry cùng release version có thể tạo **lỗi redeploy** dù artifact thật đã được Nexus nhận.

Cách xử lý:

1. Kiểm tra log client để xác định asset nào đã được upload và thời điểm lỗi.
2. Dùng Browse/API hoặc client đọc để xác định component/version hiện có.
3. Tải lại POM/JAR và đối chiếu checksum với bản build đã được phê duyệt.
4. Kiểm tra các asset còn thiếu, metadata và tác động tới consumer.
5. Nếu đầy đủ và đúng byte, ghi nhận artifact đã tồn tại rồi cho pipeline tiếp tục theo quy trình phát hành được duyệt.
6. Nếu không đầy đủ hoặc byte khác, đưa vào quy trình xử lý release sự cố, quyết định version mới hoặc phương án phục hồi được phép. Không tự bật `Allow redeploy`.

Nhờ vậy, một lỗi mạng tạm thời không trở thành lý do phá policy bất biến.

## 11. Chính sách redeploy liên quan thế nào đến cache và consumer?

### 11.1. Tại sao ghi đè release đặc biệt nguy hiểm?

Giả sử service A và B đều khai báo:

~~~xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>payment-client</artifactId>
  <version>2.3.0</version>
</dependency>
~~~

Service A đã cache JAR có hash A trong local Maven repository. Sau đó, ai đó ghi đè bản `2.3.0` lên Nexus bằng hash B. Service B build trên runner sạch và nhận hash B. Hai service chia sẻ cùng tọa độ Maven nhưng thực tế khác byte, khiến lỗi khó tái hiện.

Đây không chỉ là vấn đề Nexus. Maven local cache, proxy cache, remote mirror và công cụ build có thể giữ nội dung ở các thời điểm khác nhau. **Tăng TTL hoặc xóa cache client không sửa được nguyên tắc version phải bất biến**.

### 11.2. SNAPSHOT cần ghi rõ mức độ “trôi”

Consumer dùng `2.4.0-SNAPSHOT` có thể nhận bản build mới hơn khi metadata/update policy cho phép. Đây là hành vi có ích cho tích hợp liên tục nhưng không phù hợp với tình huống phải tái hiện chính xác production sau nhiều tuần.

Đối với production, nên dùng release version bất biến và lưu checksum hoặc artifact identifier. Với môi trường thử nghiệm snapshot, cần ghi chính xác timestamped snapshot hoặc CI run/digest tương ứng khi truy lỗi, thay vì chỉ ghi base version.

### 11.3. Mối quan hệ với Maven Central proxy và group

Trong kiến trúc thông dụng:

~~~text
CI release  → maven-releases (hosted, no redeploy)
CI snapshot → maven-snapshots (hosted, allow redeploy)

Maven/Gradle client → maven-public (group)
                        ├─ maven-releases (hosted)
                        ├─ maven-snapshots (hosted, nếu cần)
                        └─ maven-central (proxy)
~~~

Maven group cần chứa đúng member cho phạm vi consumer. Kho proxy lấy gói từ upstream, không phải nơi người dùng ghi artifact nội bộ. Nếu có cùng tọa độ version ở nhiều member với byte khác nhau, cần điều tra thứ tự và nội dung; đổi deployment policy của một kho không tự giải quyết xung đột nguồn đã tồn tại.

## 12. Chuyển kho cũ sang chính sách bất biến

Một tổ chức đã vận hành `maven-internal` với `Mixed + Allow redeploy` nhiều năm. Việc chuyển sang hai hosted riêng và khóa release cần có kế hoạch vì có thể đã tồn tại version bị thay nội dung.

### 12.1. Khảo sát hiện trạng

Thu thập:

- Danh sách package/version được publish gần đây, pipeline producer và consumer.
- Release nào có bằng chứng checksum/provenance, release nào có nguy cơ đã redeploy.
- Version nào đang phục vụ production, staging hoặc rollback.
- POM/`distributionManagement`, server ID, secret CI và URL group.
- Cleanup/retention và bản backup/khôi phục có thể kiểm chứng.
- Quyền write/delete và những người có thể thay deployment policy.

Nếu phát hiện cùng một release có nhiều byte khác nhau trong cache hoặc môi trường khác nhau, phải xử lý xung đột trước khi coi version đó là bản phát hành đáng tin cậy.

### 12.2. Tạo hosted mới và chuyển producer

Ví dụ tạo:

~~~text
maven-releases  -> maven2 hosted, Release, Disable redeploy
maven-snapshots -> maven2 hosted, Snapshot, Allow redeploy
maven-public    -> maven2 group, chứa các member theo nhu cầu
~~~

Cập nhật template CI và POM `distributionManagement`, thử bằng package/version mới trên lab hoặc môi trường chuyển đổi. Chuyển dần producer, đặt điều kiện không có hai job cùng publish một release ở hai endpoint. Đối với artifact cũ, kế hoạch migration cần giữ byte/metadata và đối chiếu hash trước-sau; không “build lại” artifact lịch sử rồi giữ nguyên version nếu cần khả năng tái hiện.

### 12.3. Bật chính sách nghiêm ngặt đúng thời điểm

Sau khi kiểm chứng producer/consumer, giữ group read ổn định, khóa hosted releases và giảm quyền upload/delete không cần thiết. Có thể đưa kho legacy sang `Read-only` trong giai đoạn ngừng tiếp nhận, nếu vẫn có consumer cần tải các gói cũ.

Không nên xóa kho cũ chỉ vì không thấy lượt download gần đây; cần đối chiếu dependency, khả năng rollback, retention và backup. Không nên vội đổi group members khi một release cùng tọa độ tồn tại ở hai kho với byte khác nhau.

## 13. Bảo mật, retention và khả năng khôi phục

### 13.1. Chặn redeploy không phải là cơ chế sao lưu

`Disable redeploy` bảo vệ khỏi một loại thao tác ghi đè thông thường, nhưng không thay thế backup, kiểm soát tài khoản quản trị hoặc bảo vệ blob store. Để khôi phục Nexus cần tính nhất quán giữa **metadata/database và blob store** theo kiến trúc được bản Nexus hỗ trợ.

Bài kiểm tra khôi phục cần tải lại những release đại diện và đối chiếu checksum. Quy trình phải ghi RPO/RTO, phạm vi lưu giữ, cách bảo vệ bí mật và kiểm chứng sau restore.

### 13.2. Retention cần phân biệt release và snapshot

| Nhóm dữ liệu | Cách đặt retention | Cần tránh |
| --- | --- | --- |
| Release Maven đã dùng | Giữ theo vòng đời sản phẩm và nghĩa vụ rollback | Cleanup tự động làm mất version cần thiết |
| Snapshot Maven phát triển | Cleanup bản cũ theo thời gian sử dụng hoặc số bản được giữ | Xóa snapshot mà môi trường test còn tham chiếu |
| Maven proxy cache | Cache theo nhu cầu dependency/upstream và giới hạn lưu trữ | Dọn quá mạnh gây cache miss và lệ thuộc upstream |
| Artifact trong quá trình chuyển kho | Giữ bản xác minh/backup cho tới khi migration có bằng chứng | Xóa source trước khi kiểm tra checksum và consumer |

Một chính sách xóa snapshot khác với **deployment policy**: snapshot có thể được publish nhiều lần nhưng chỉ giữ số bản phù hợp. Việc xóa component và thu hồi dung lượng blob store có thể qua các tác vụ khác nhau; không tự xóa file blob theo đường dẫn vật lý.

### 13.3. Kiểm tra policy và quyền định kỳ

Sau các đợt nâng cấp, thay đổi đội ngũ hoặc tích hợp CI mới, kiểm tra:

- Maven release hosted vẫn có `Version policy = Release` và `Deployment policy = Disable redeploy`.
- Snapshot hosted vẫn tương thích cách Maven deploy và cập nhật metadata.
- `distributionManagement` của các producer không trỏ nhầm group.
- Secret CI còn hiệu lực, chỉ có quyền cần thiết trên đúng hosted.
- Không có workflow dùng tài khoản admin để upload hoặc tạm đổi policy khi lỗi build.
- Có đường truy vết version → commit → pipeline run → checksum.
- Restore test chứng minh release còn tải được và giữ nguyên nội dung.

## 14. Bài thực hành: thiết kế và kiểm chứng chính sách phát hành

### 14.1. Bối cảnh

Một công ty có ba pipeline Java:

- **Library CI** phát hành `com.example.platform:payment-client`.
- **Integration CI** publish snapshot nhiều lần mỗi ngày.
- **Checkout CI** tải dependency qua `maven-public`.

Trên Nexus tồn tại hai Maven hosted: `maven-releases` và `maven-snapshots`. Hiện tại một số pipeline đôi khi chạy lại tag release cũ và thử publish cùng version.

### 14.2. Yêu cầu

1. Cấu hình và giải thích **Version policy** cùng **Deployment policy** cho từng hosted.
2. Viết `distributionManagement` trỏ đúng hai URL.
3. Xác định role tối thiểu của Release CI, Snapshot CI và Checkout CI.
4. Publish release thử nghiệm `0.1.0`, ghi checksum và chạy lại một build có nội dung khác nhưng cùng version.
5. Chứng minh nỗ lực ghi đè bị chặn và byte của artifact đã publish không thay đổi.
6. Publish hai bản `0.2.0-SNAPSHOT`, đối chiếu metadata và khả năng consumer resolve.
7. Đưa hosted release sang chế độ `Read-only` trong lab rồi thử upload version mới để hiểu hành vi; khôi phục policy ban đầu sau khi ghi nhận kết quả.
8. Ghi lại cách xử lý khi CI timeout sau upload nhưng phiên bản release có thể đã tồn tại.

### 14.3. Phiếu kiểm chứng mẫu

| Test ID | Điều kiện | Kết quả kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| R1 | Release mới + Disable redeploy | Publish thành công | Maven log, Nexus Browse, checksum |
| R2 | Publish lại asset cùng version/path | Từ chối ghi đè | HTTP/client log; checksum không đổi |
| R3 | Release version kế tiếp | Publish thành công | Artifact mới có tọa độ mới |
| S1 | Snapshot build 1 và build 2 | Workflow snapshot thành công | Asset timestamped, metadata và log |
| S2 | Consumer resolve snapshot sau build 2 | Nhận bản phù hợp update policy | Effective settings, resolved artifact |
| RO1 | Kho Read-only + version mới | Upload bị từ chối | HTTP/client log |
| VP1 | SNAPSHOT tới Release hosted | Từ chối | Log và policy xác nhận |
| RBAC1 | Consumer cố publish | Từ chối vì thiếu quyền | Privilege, tài khoản thử |
| AUD1 | Release đã duyệt, truy lại từ CI run | Đúng checksum/provenance | Hash, commit và pipeline ID |

Thực hiện test trên kho lab với tài khoản được cấp quyền; không chỉnh cấu hình production chỉ để mô phỏng một lỗi. Thông tin đăng nhập phải đến từ secret manager/credential store, không để trong báo cáo.

### 14.4. Câu hỏi tự đánh giá

1. `Release` trong Version policy có tự động ngăn mọi upload ghi đè không? Vì sao?
2. `Disable redeploy` khác `Read-only` ở tình huống publish version mới thế nào?
3. Vì sao snapshot `2.4.0-SNAPSHOT` có thể cần cập nhật `maven-metadata.xml` sau nhiều lần deploy?
4. Nếu một lượt `mvn deploy` upload bốn asset rồi thất bại ở asset cuối, có thể khẳng định không asset nào được lưu không?
5. Tại sao kiểm tra “version chưa tồn tại” ở CI không thay thế rào chắn phía Nexus?
6. Vì sao phải so hash sau một nỗ lực redeploy bị từ chối thay vì chỉ nhìn Maven exit code?
7. Khi release upload timeout và retry báo trùng version, hành động tiếp theo nên là gì?
8. Nếu cùng version release có byte khác giữa hai group member, nguyên nhân và hướng xử lý có liên quan tới deployment policy thế nào?
9. Vì sao dùng `Read-only` khi cutover có thể hợp lý nhưng không thay được backup?
10. Bạn sẽ thiết kế quyền của release publisher như thế nào để giảm nguy cơ xóa hoặc sửa artifact đã phát hành?

### 14.5. Checklist nghiệm thu

| Hạng mục | Bằng chứng cần có |
| --- | --- |
| Phân biệt Version policy và Deployment policy | Nêu chính xác Release/Snapshot/Mixed và ba lựa chọn upload |
| Release immutable | Hosted release chặn ghi đè cùng asset/path |
| Snapshot publish liên tục | Hai lần deploy và resolve được metadata phù hợp |
| Maven URL đúng | `distributionManagement` hướng về hosted, mirror hướng về group |
| Role phân tách | Consumer không publish; publisher không admin/xóa tùy ý |
| CI gate | Chỉ tag/nhánh phù hợp được publish và có kiểm thử |
| Checksum/provenance | Tọa độ liên kết commit, CI run và byte artifact |
| Retry an toàn | Timeout không dẫn tới mở khóa redeploy tùy tiện |
| Retention | Release, snapshot và proxy cache có chính sách riêng |
| Khôi phục | Có kế hoạch backup/restore và kiểm tra tải lại artifact |

**Tiêu chí hoàn thành:** người học có thể giải thích lựa chọn deployment policy cho **Maven hosted releases/snapshots**, chứng minh bằng phép thử rằng release không bị ghi đè, hiểu cách cập nhật snapshot metadata, đồng thời thiết kế đường publish, quyền CI và quy trình xử lý version trùng mà vẫn giữ được tính tái hiện của artifact trong Nexus Repository.
