# Phân biệt một component Maven với các asset đi kèm

## 1. Vì sao cần phân biệt component và asset?

Khi vận hành Sonatype Nexus Repository cho các dự án Java và pipeline CI/CD, người quản trị thường gặp hai màn hình hoặc API với các con số khác nhau: **số component** và **số asset**. Một phiên bản thư viện có thể chỉ được tính là một component nhưng được lưu dưới nhiều file `.pom`, `.jar`, `-sources.jar`, `-javadoc.jar`, checksum và chữ ký. Nếu nhầm hai khái niệm, bạn có thể:

- Tưởng rằng repository chứa nhiều phiên bản thư viện hơn thực tế vì đếm số file.
- Kết luận thiếu package khi thấy POM nhưng không thấy file JAR, hoặc ngược lại.
- Xóa nhầm cả một phiên bản khi chỉ định xóa component thay vì kiểm tra asset.
- Nhầm lỗi checksum, metadata hoặc classifier với lỗi không tìm thấy dependency.
- Ước lượng sai dung lượng và phạm vi backup/retention khi quản trị hosted, proxy, group.

Đây là kiến thức nền tảng của chương **Kho Maven** trong module vận hành Nexus Repository. Bài học giải thích cách nhận diện component, tìm asset gắn với component và sử dụng thông tin đó khi xuất bản artifact từ Maven hoặc tải qua Nexus.

**Mục tiêu sau bài học:**

1. Mô tả quan hệ **một component Maven → nhiều asset liên quan**.
2. Giải thích tọa độ **GAV** và vai trò của `extension`, `classifier`, `packaging`.
3. Phân loại chính xác POM, JAR, sources, Javadoc, checksum, chữ ký và `maven-metadata.xml`.
4. Đọc cấu trúc đường dẫn Maven2 và các giá trị trong Nexus UI/REST API.
5. Giải thích tác động của hosted/proxy/group và SNAPSHOT đến số lượng file thực tế.
6. Chẩn đoán các tình huống thiếu asset, sai classifier, lỗi metadata và hành vi xóa/cập nhật.

> **Quy tắc ghi nhớ:** Trong Nexus, **component** là thực thể logic nhận diện một phiên bản package Maven theo GAV; **asset** là một file cụ thể của phiên bản đó hoặc một file khác được lưu trong repository. Một component có thể chứa nhiều asset. Không phải mọi file Maven metadata đều là một component riêng.

## 2. Tên gọi dễ nhầm: artifact của Maven và component/asset của Nexus

Trong hệ sinh thái Maven, từ **artifact** có thể được dùng cho một file phát hành cụ thể (ví dụ `sdk-1.4.0.jar`), hoặc nói rộng hơn về dependency có tọa độ để Maven tìm và tải. Trong Nexus Repository, hai lớp khái niệm được phân biệt:

| Khái niệm | Nghĩa ở cấp quản lý | Định danh minh họa |
|---|---|---|
| **Maven component (Nexus)** | Một đơn vị package ở **một version**; tập hợp các file liên quan | `com.acme.payments:payment-sdk:1.4.0` |
| **Maven asset (Nexus)** | Một file đơn lẻ có đường dẫn trong repository | `payment-sdk-1.4.0.jar` |
| **Maven coordinate (GAV)** | Tọa độ logic của component | `groupId` + `artifactId` + `version` |
| **Artifact variant** | File cùng GAV nhưng khác extension/classifier | `payment-sdk-1.4.0-sources.jar` |
| **Maven repository metadata** | Dữ liệu phục vụ Maven tìm version/snapshot | `maven-metadata.xml` |
| **Nexus repository** | Kho chứa và phân phối các component/asset | `maven-releases`, `maven-central-proxy` |

Sonatype xác định một **Maven component** bằng bộ **Group ID, Artifact ID, Version (GAV)**. Các file cùng GAV như POM, JAR và source JAR nằm trong cùng nhóm logic component trong Nexus. Số asset thực tế có thể nhiều hoặc ít tùy packaging và nội dung đã publish hoặc đã được proxy cache.

**Lưu ý:** Khái niệm component trong giao diện và REST API **được xác định trong từng repository**. Nếu cùng GAV xuất hiện ở hai hosted hoặc một hosted và proxy, đừng mặc định chúng là đúng một bản lưu vật lý hay có cùng bytes; cần đối chiếu repository, đường dẫn và checksum.

## 3. GAV là danh tính của một Maven component

Xét một thư viện Java giả định:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.payments</groupId>
  <artifactId>payment-sdk</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>
</project>
~~~

Danh tính logic trong Maven:

~~~text
groupId    = com.acme.payments
artifactId = payment-sdk
version    = 1.4.0

GAV       = com.acme.payments:payment-sdk:1.4.0
~~~

Nexus hiển thị component theo các trường tương ứng:

~~~text
format     = maven2
group      = com.acme.payments
name       = payment-sdk
version    = 1.4.0
repository = maven-releases
~~~

Dòng `repository` giúp xác định **bản lưu trong kho nào**. Cùng một GAV có thể hiện diện trong các repository khác nhau; không nên coi GAV đơn độc là khóa duy nhất của cả hệ thống Nexus.

### 3.1. Những thuộc tính dễ bị nhầm với danh tính component

| Thuộc tính | Ví dụ | Tác dụng | Tự tạo component khác GAV không? |
|---|---|---|---|
| `groupId` | `com.acme.payments` | Namespace của package, ánh xạ thành thư mục | **Có**, nếu đổi groupId |
| `artifactId` | `payment-sdk` | Tên của package | **Có**, nếu đổi artifactId |
| `version` | `1.4.0` | Phiên bản logic | **Có**, nếu đổi version |
| `packaging` | `jar`, `pom`, `war` | Quy định loại output và hành vi build/publish | Thường **không**, khi GAV vẫn giữ nguyên |
| `extension` | `jar`, `pom`, `war` | Đuôi file asset được tải/đẩy | **Không**: là biến thể file |
| `classifier` | `sources`, `javadoc`, `tests` | Phân biệt biến thể của cùng version | **Không**: là biến thể file |
| Checksum/digest | SHA-1, SHA-256, MD5... | Xác minh nội dung của một file | **Không** |
| Signature | File `.asc` | Chữ ký tách rời của một asset | **Không** |
| Repository name | `maven-releases` | Kho hosted/proxy nơi asset tồn tại | Không đổi GAV; **đổi bản lưu/nguồn** |

`packaging`, `type`, `extension` không phải luôn là một phép ánh xạ 1-1. Ví dụ một dự án có `packaging=pom` thường chỉ publish POM, còn một số loại package tạo file `.war`, `.ear` hoặc đính kèm nhiều file. Maven resolver sử dụng `type`/`classifier` của dependency để chọn asset theo handler phù hợp; không thể suy rằng mọi GAV đều phải có `.jar`.

### 3.2. Sơ đồ một component và nhiều asset

~~~mermaid
flowchart TD
  C["Component: com.acme.payments:payment-sdk:1.4.0"]
  C --> P["payment-sdk-1.4.0.pom"]
  C --> J["payment-sdk-1.4.0.jar"]
  C --> S["payment-sdk-1.4.0-sources.jar"]
  C --> D["payment-sdk-1.4.0-javadoc.jar"]
  C -. "các file đi kèm, nếu được publish" .-> K[".sha1 / .md5 / .asc / checksum khác"]
~~~

**Một component không mặc nhiên có đủ tất cả file trong sơ đồ.** Một thư viện chỉ có POM, hoặc POM và JAR, vẫn có thể hợp lệ; source/Javadoc JAR là các artifact đính kèm tùy cách build. Sự có mặt của checksum/signature cũng tùy công cụ, quy trình publish và chính sách kho.

## 4. Đọc đường dẫn asset theo Maven2 layout

Maven2 repository layout ánh xạ tọa độ logic thành URL. Với version release, cấu trúc cơ bản:

~~~text
<repository-root>/<groupId dạng đường dẫn>/<artifactId>/<version>/
    <artifactId>-<version>[-classifier].<extension>
~~~

Quy tắc: dấu chấm trong `groupId` được chuyển thành dấu `/`.

Ví dụ GAV `com.acme.payments:payment-sdk:1.4.0`:

~~~text
https://nexus.example.org/repository/maven-releases/
  com/acme/payments/payment-sdk/1.4.0/
    payment-sdk-1.4.0.pom
    payment-sdk-1.4.0.jar
    payment-sdk-1.4.0-sources.jar
    payment-sdk-1.4.0-javadoc.jar
~~~

Cách đọc từng đường dẫn:

| URL/path đuôi | GAV liên quan | Extension | Classifier |
|---|---|---|---|
| `payment-sdk-1.4.0.pom` | `com.acme.payments:payment-sdk:1.4.0` | `pom` | Không có |
| `payment-sdk-1.4.0.jar` | Cùng GAV | `jar` | Không có |
| `payment-sdk-1.4.0-sources.jar` | Cùng GAV | `jar` | `sources` |
| `payment-sdk-1.4.0-javadoc.jar` | Cùng GAV | `jar` | `javadoc` |
| `payment-sdk-1.4.0-tests.jar` | Cùng GAV, nếu build tạo test JAR | `jar` | `tests` |
| `payment-sdk-1.4.0.pom.sha1` | Checksum của POM, nếu tồn tại | File checksum riêng | Không phải một artifact variant để thêm vào dependency |
| `payment-sdk-1.4.0.jar.asc` | Chữ ký của JAR, nếu tồn tại | File chữ ký | Không phải classifier `asc` |

**Phân biệt hai loại thuộc tính:**

- Một **asset** có thể mang trường `checksum` trong metadata REST API của Nexus, ví dụ `checksum.sha1`, dù không có một file `.sha1` được hiển thị tương ứng ở nơi bạn đang xem.
- Một **file checksum** `payment-sdk-1.4.0.jar.sha1` là tài nguyên có đường dẫn riêng nếu được lưu/cung cấp, không phải bản thân hash trong JSON. Không nên đếm số version bằng cách đếm các file checksum.

Đường dẫn trên có tính minh họa; chỉ triển khai endpoint HTTP/TLS và quyền đúng theo hệ thống đang vận hành. Ở Nexus, server lưu nội dung asset trong **blob store** và metadata trong hệ quản lý phù hợp; đường dẫn Maven là **đường truy cập logic**, không đồng nghĩa phải tồn tại một file cùng cấu trúc dưới filesystem blob store.

## 5. Vai trò của từng file thường gặp

### 5.1. POM: mô tả dependency và cách Maven sử dụng component

File `.pom` là POM được publish cho component. Nó có thể chứa:

- GAV, tên, mô tả, license, thông tin dự án.
- Danh sách dependencies và quản lý version.
- Parent, module hoặc các khai báo khác phục vụ mô hình Maven.
- `packaging` để xác định output chính.

Ví dụ rút gọn:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.payments</groupId>
  <artifactId>payment-sdk</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>
  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.13</version>
    </dependency>
  </dependencies>
</project>
~~~

Khi một ứng dụng khai báo dependency `payment-sdk:1.4.0`, Maven thường cần **POM** để xây dựng dependency graph, đồng thời tải **JAR** để dùng bytecode. POM không chứa toàn bộ bytecode của JAR.

Không phải mọi component Maven đều có main JAR. Ví dụ parent POM và BOM sử dụng `packaging=pom`. Nếu một BOM chỉ có `billing-bom-1.0.0.pom`, việc không thấy `billing-bom-1.0.0.jar` là **bình thường**.

### 5.2. JAR chính: mã bytecode hoặc tài nguyên được đóng gói

`payment-sdk-1.4.0.jar` là asset binary chính của một component có packaging jar. Một phiên bản có thể phát hành file JAR mà **không** có source/Javadoc attachment; Maven vẫn có thể sử dụng JAR nếu metadata/dependencies hợp lệ.

Không dùng kích thước JAR để suy dung lượng của cả component. POM, source JAR, Javadoc, checksum và các asset khác cũng tiêu thụ tài nguyên lưu trữ hoặc cache.

### 5.3. Sources JAR và Javadoc JAR: cùng GAV, khác classifier

Các bản đính kèm thường được tạo bởi plugin build tương ứng:

~~~text
payment-sdk-1.4.0.jar          # artifact chính
payment-sdk-1.4.0-sources.jar  # Java source để IDE xem và điều hướng
payment-sdk-1.4.0-javadoc.jar  # tài liệu API
~~~

Trong Maven dependency coordinate, classifier có thể được yêu cầu trực tiếp. Ví dụ mô tả source JAR:

~~~xml
<dependency>
  <groupId>com.acme.payments</groupId>
  <artifactId>payment-sdk</artifactId>
  <version>1.4.0</version>
  <type>jar</type>
  <classifier>sources</classifier>
</dependency>
~~~

Đây là một **asset variant** của cùng GAV, không phải một component version khác. Thông thường IDE/Maven plugin quản lý tải sources/Javadoc tự động; không cần khai báo source JAR như dependency ứng dụng trong project production.

### 5.4. Checksum và chữ ký: xác thực nội dung từng file

Các file `.sha1`, `.md5` hoặc checksum khác có thể đi kèm artifact/metadata, tùy repository và client. Hash trong Nexus REST API thường gắn với **mỗi asset**, ví dụ:

~~~json
{
  "path": "com/acme/payments/payment-sdk/1.4.0/payment-sdk-1.4.0.jar",
  "checksum": {
    "sha1": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "md5": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  }
}
~~~

Các chuỗi hex trên **chỉ là giá trị minh họa**, không phải checksum thật. Checksum dùng để phát hiện byte thay đổi/hỏng, nhưng **MD5 và SHA-1 không đủ là bằng chứng an ninh chống giả mạo** trước đối thủ chủ động. Đối với provenance và integrity có yêu cầu bảo mật, cần bổ sung hash hiện đại như SHA-256, chữ ký xác thực, quy trình publish đáng tin cậy và policy kiểm soát nguồn.

Chữ ký `.asc` (nếu có) là file phụ liên quan đến artifact, được kiểm tra theo khóa và chính sách của người phát hành. Nexus Repository lưu/phân phối artifact; việc phát hiện lỗ hổng và tuân thủ license ở cấp ứng dụng còn liên quan đến các khả năng như Sonatype Lifecycle, không tự phát sinh từ một checksum hợp lệ.

### 5.5. Maven metadata không phải một component version bổ sung

`maven-metadata.xml` giúp Maven khám phá versions, thông tin release và bản SNAPSHOT timestamped:

~~~text
com/acme/payments/payment-sdk/
    maven-metadata.xml
    maven-metadata.xml.sha1         # nếu được cung cấp
    1.4.0/
        payment-sdk-1.4.0.pom
        payment-sdk-1.4.0.jar

com/acme/payments/payment-sdk/1.5.0-SNAPSHOT/
    maven-metadata.xml             # metadata snapshot trong thư mục version
    ...
~~~

Metadata này **khác file `payment-sdk-1.4.0.pom`** và không tạo một GAV version mới. Theo mô hình Maven, repository metadata là những file mà Maven xử lý khi resolve/discover. Trong Nexus, các file metadata có thể được lưu/cung cấp dưới dạng asset và được quản lý theo quy tắc riêng của format; không mặc định mọi `maven-metadata.xml` đều được liệt kê như asset thành viên của một component GAV cụ thể.

**Hệ quả:** Nếu REST API liệt kê nhiều asset hơn tổng asset gắn trên từng component trả về, có thể liên quan metadata ở cấp repository hoặc pagination. Không suy rằng dữ liệu bị sai nếu chỉ dựa vào phép cộng thô.

## 6. SNAPSHOT: cùng base version nhưng đường dẫn file thay đổi

Với release `1.4.0`, tên thư mục và tên file thường trùng version. Với SNAPSHOT, Maven tách:

- **base version:** ví dụ `1.5.0-SNAPSHOT`, thường là thư mục.
- **timestamped effective version:** ví dụ `1.5.0-20261130.030405-2`, được ghi trong tên file khi publish SNAPSHOT độc nhất.
- **metadata:** `maven-metadata.xml` cho biết build timestamp/version tương ứng để Maven resolve.

Ví dụ:

~~~text
com/acme/payments/payment-sdk/1.5.0-SNAPSHOT/
    maven-metadata.xml
    payment-sdk-1.5.0-20261130.030405-2.pom
    payment-sdk-1.5.0-20261130.030405-2.jar
    payment-sdk-1.5.0-20261130.030405-2-sources.jar
    payment-sdk-1.5.0-20261130.033015-3.pom
    payment-sdk-1.5.0-20261130.033015-3.jar
~~~

Đây là minh họa về **nhiều lần publish**; file thực tế tùy chính sách unique SNAPSHOT, plugin và retention. Không cố suy số component từ cách đếm tên file snapshot theo timestamp: Nexus có cách xác định component và quản lý snapshots theo metadata/phiên bản riêng. Khi điều tra, cần đọc GAV mà Nexus báo, metadata, đường dẫn asset và thời điểm publish.

**Lỗi thường gặp:** Người dùng yêu cầu `1.5.0-SNAPSHOT` nhưng mở trực tiếp URL `payment-sdk-1.5.0-SNAPSHOT.jar` và nhận 404, vì repository đã lưu dạng timestamped. Maven resolver dựa vào metadata để tìm tên file phù hợp; cần đọc cả `maven-metadata.xml` thay vì ghép URL theo cảm tính.

## 7. Quan hệ component/asset tại hosted, proxy và group

~~~mermaid
flowchart TB
  CI["CI: mvn deploy"] --> H["Hosted: maven-releases"]
  H --> BC["Component GAV"]
  BC --> AP["POM asset"]
  BC --> AJ["JAR asset"]
  BC --> AS["Sources / Javadoc assets"]
  UP["Maven Central"] --> P["Proxy: maven-central-proxy"]
  P --> PC["Component sau khi được cache"]
  PC --> PA["Những asset đã fetch/cache"]
  H --> G["Group: maven-public"]
  P --> G
  G --> DEV["Developer / Maven resolve"]
~~~

### 7.1. Hosted: publish có thể tạo nhiều asset cho một component

Với Maven deploy cho project `jar`, pipeline thường upload POM và main JAR, rồi các artifact đính kèm nếu build tạo ra. Tùy plugin, thao tác có thể gồm nhiều HTTP requests, checksum và metadata. Khi một request thất bại giữa chừng, cần kiểm tra **từng asset**, không chỉ dựa vào log “deploy started”.

Nếu không có `sources` JAR, lý do có thể đơn giản là Maven Source Plugin chưa được cấu hình để tạo/attach asset; không cần tạo component khác.

### 7.2. Proxy: cache chỉ những gì được yêu cầu và đủ điều kiện

Một Maven proxy trỏ upstream có thể:

1. Lần đầu client yêu cầu POM → Nexus tải và cache POM.
2. Lần sau client yêu cầu JAR → Nexus tải và cache JAR.
3. IDE sau đó yêu cầu sources → Nexus mới tải sources nếu upstream có.

Do vậy, trong một thời điểm nhất định, component đã có trên proxy nhưng **danh sách asset được cache chưa đầy đủ** so với mọi file upstream. Không đòi proxy phải tải toàn bộ javadoc/source/checksum của một version chỉ vì client đã resolve POM.

Một số file metadata có lịch refresh/cache khác với file artifact. Lỗi proxy upstream, negative cache và permission có thể làm POM tải được nhưng JAR vẫn lỗi hoặc ngược lại.

### 7.3. Group: endpoint hợp nhất để đọc, không tạo version mới

Group `maven-public` có thể đặt hosted trước proxy. Khi client gửi một GET vào group, Nexus dùng các member để tìm asset. Điều này **không biến một GAV thành hai component chỉ vì có group**. Khi cần xác định dữ liệu thực sự lưu ở đâu, kiểm tra hosted/proxy member và đường dẫn nguồn.

Nếu cùng GAV tồn tại ở hosted và proxy với nội dung khác nhau, group order và quy tắc metadata có thể ảnh hưởng kết quả resolve. Vì vậy nên tránh **trùng GAV với nội dung khác** giữa những kho được group phục vụ.

| Tình huống | Hành vi nên hiểu | Bước kiểm tra |
|---|---|---|
| Hosted có POM + JAR | Một GAV với các asset đã publish | UI/REST ở hosted |
| Proxy chỉ cache POM | Component/asset có thể xuất hiện chưa đầy đủ | URL proxy; kiểm tra request JAR trực tiếp |
| Group GET được JAR | Client nhận bytes từ một member | Member nào phục vụ, checksum của JAR |
| Group có nhiều member chứa cùng GAV | Có nguy cơ xung đột nguồn | Group order, policy namespace, checksum |
| Hosted mới publish sources JAR | Thêm asset variant vào version đã có nếu deployment policy cho phép | Quan sát assets trong component và quyền publish |

## 8. Xem component và assets trong Nexus UI

Tùy Nexus One UI hay Classic UI, nhãn menu có thể khác đôi chút. Quy trình thao tác chung:

1. Mở **Browse** và chọn repository Maven cụ thể như `maven-releases`, `maven-central-proxy`; có thể xem group để biết đường đọc nhưng điều tra dữ liệu lưu nên ưu tiên member.
2. Tìm namespace `com.acme.payments`, artifact `payment-sdk`, version `1.4.0`.
3. Chọn component hoặc version để xem **Group, Name, Version** và danh sách **assets**.
4. Nhấp từng asset để đối chiếu tên file, đường dẫn, extension, classifier, kích thước, checksum và download URL (những trường hiển thị phụ thuộc UI/permission/phiên bản).
5. So sánh cách Maven yêu cầu file với asset có thực: `.pom`, `.jar`, `-sources.jar`, metadata snapshot.
6. Khi xem qua group có kết quả khó hiểu, truy tiếp member hosted hoặc proxy để xác định nguồn/nguồn cache.

UI Search có thể tìm theo tọa độ component hoặc file asset. Đừng so sánh số lượng trong UI nếu filter/pagination khác nhau hoặc các repository được chọn không giống nhau.

### 8.1. Câu hỏi tự kiểm tra trong giao diện

Giả sử UI báo:

~~~text
Repository: maven-releases
Component:  com.acme.payments : payment-sdk : 1.4.0
Assets:
  payment-sdk-1.4.0.pom
  payment-sdk-1.4.0.jar
  payment-sdk-1.4.0-sources.jar
  payment-sdk-1.4.0-javadoc.jar
~~~

Kết luận đúng:

- Số component đang xét: **1**.
- Số asset thuộc component trong danh sách này: **4**.
- File `sources` và `javadoc` không làm version thành `1.4.0-sources` hay `1.4.0-javadoc`.
- Chưa có thông tin để khẳng định asset checksum hay repository metadata có được lưu ở đâu, có file chữ ký hay không; cần xem API/UI hoặc đường dẫn thực.

## 9. Tra cứu bằng REST API: hai cấp danh sách

Nexus Repository có endpoint REST khác nhau cho component và asset. Đường dẫn minh họa dưới đây dùng địa chỉ quản trị nội bộ; thay base URL/repo bằng cấu hình thật và dùng credential có quyền **đọc** thích hợp.

### 9.1. Liệt kê component trong một repository

~~~http
GET /service/rest/v1/components?repository=maven-releases
~~~

Ví dụ dùng `curl`:

~~~bash
# Sẽ được hỏi mật khẩu nếu chỉ nhập username.
# Không đưa token hay password vào lệnh trong log CI.
curl --fail-with-body --user "$NEXUS_USER" \
  'https://nexus.example.org/service/rest/v1/components?repository=maven-releases'
~~~

Response minh họa **rút gọn**, chỉ giữ các trường quan trọng:

~~~json
{
  "items": [
    {
      "id": "opaque-component-id",
      "repository": "maven-releases",
      "format": "maven2",
      "group": "com.acme.payments",
      "name": "payment-sdk",
      "version": "1.4.0",
      "assets": [
        {
          "id": "opaque-pom-asset-id",
          "path": "com/acme/payments/payment-sdk/1.4.0/payment-sdk-1.4.0.pom",
          "maven2": {
            "extension": "pom",
            "groupId": "com.acme.payments",
            "artifactId": "payment-sdk",
            "version": "1.4.0"
          }
        },
        {
          "id": "opaque-jar-asset-id",
          "path": "com/acme/payments/payment-sdk/1.4.0/payment-sdk-1.4.0.jar",
          "maven2": {
            "extension": "jar",
            "groupId": "com.acme.payments",
            "artifactId": "payment-sdk",
            "version": "1.4.0"
          }
        }
      ]
    }
  ],
  "continuationToken": null
}
~~~

ID là opaque identifier do Nexus cấp, **không nên tự tạo bằng cách ghép GAV**; các giá trị `opaque-...` trong ví dụ không phải ID API hợp lệ để gọi thật. Trường `assets` cho thấy quan hệ component → asset. Với classifier, metadata Maven2 của asset có thể có thêm `classifier`. Một asset còn có thể chứa `downloadUrl`, `contentType`, `checksum` và thuộc tính khác tùy endpoint/bản triển khai.

**Pagination:** endpoint trả `items` và `continuationToken`. Khi token khác `null`, cần gọi trang sau với token đó mới có danh sách đầy đủ. **Không dùng số item của trang đầu làm tổng component**. Tương tự, không mặc định thứ tự trả về là theo tên hoặc version.

Có thể dùng endpoint chi tiết:

~~~http
GET /service/rest/v1/components/{id}
~~~

### 9.2. Liệt kê assets độc lập

~~~http
GET /service/rest/v1/assets?repository=maven-releases
~~~

~~~bash
curl --fail-with-body --user "$NEXUS_USER" \
  'https://nexus.example.org/service/rest/v1/assets?repository=maven-releases'
~~~

Response rút gọn:

~~~json
{
  "items": [
    {
      "id": "opaque-pom-asset-id",
      "repository": "maven-releases",
      "format": "maven2",
      "path": "com/acme/payments/payment-sdk/1.4.0/payment-sdk-1.4.0.pom",
      "downloadUrl": "https://nexus.example.org/repository/maven-releases/com/acme/payments/payment-sdk/1.4.0/payment-sdk-1.4.0.pom",
      "checksum": {
        "sha1": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      },
      "maven2": {
        "extension": "pom",
        "groupId": "com.acme.payments",
        "artifactId": "payment-sdk",
        "version": "1.4.0"
      }
    }
  ],
  "continuationToken": null
}
~~~

`/assets` thường hữu ích khi cần tìm một file theo path hoặc kiểm tra checksum/download URL. `/components` hữu ích khi cần đánh giá một version và **các file liên quan**. Endpoint chi tiết cho asset:

~~~http
GET /service/rest/v1/assets/{id}
~~~

Hai endpoint đều có phân trang. Đối với repository lớn, có thể dùng API **Search components/assets** để lọc, thay vì tải mọi trang từ mọi repository. Tên tham số tìm kiếm và khả năng truy cập phụ thuộc phiên bản; đối chiếu Swagger/API Reference ngay trên Nexus đang vận hành.

### 9.3. Đối chiếu API với yêu cầu tải file

Một client request thực tế:

~~~http
GET /repository/maven-releases/com/acme/payments/payment-sdk/1.4.0/payment-sdk-1.4.0-sources.jar
~~~

Để xử lý, kiểm tra:

1. `repository` trong kết quả API có đúng hosted/proxy member được yêu cầu?
2. `assets[].path` có khớp file `-sources.jar`?
3. `maven2.classifier` có phải `sources`, `extension` có phải `jar` (nếu trường xuất hiện)?
4. Asset có `downloadUrl` đúng và tài khoản client được quyền đọc không?
5. Client đang đi **group** hay repository member trực tiếp, có bị cache tại client không?

Không dùng tài khoản admin cho một job chỉ cần liệt kê/đọc. Tránh đưa mật khẩu/token vào command line trong log, ảnh chụp hay tài liệu.

## 10. Liên hệ với Maven build và publish

### 10.1. Một lệnh Maven deploy có thể tạo nhiều asset

Với project `packaging=jar` và `distributionManagement` trỏ hosted:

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

Maven build/publish:

~~~bash
mvn -B clean deploy
~~~

`deploy` đưa artifact, POM và attachment (nếu có) lên remote hosted theo Maven Deploy Plugin và build lifecycle. `mvn install` chỉ đưa artifact vào **local Maven repository** theo lifecycle, không publish lên Nexus hosted. Nếu CI chạy `install` thành công nhưng chưa chạy `deploy`, Nexus có thể chưa có asset mới nào.

Trên môi trường production, dùng service account và cơ chế secret của CI; ID `nexus-releases` trong `distributionManagement` phải khớp cấu hình `<server>` trong Maven settings để lấy credential deploy.

### 10.2. Làm sao có sources và Javadoc?

Maven JAR Plugin tạo JAR chính trong workflow thông thường. Để publish source/Javadoc JAR, dùng plugin phù hợp, chẳng hạn `maven-source-plugin` và `maven-javadoc-plugin` ở pha/lifecycle phù hợp. Các plugin đính kèm asset với classifier tương ứng.

Ví dụ phần cấu hình đính kèm sources:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-source-plugin</artifactId>
      <version>3.3.1</version>
      <executions>
        <execution>
          <id>attach-sources</id>
          <goals>
            <goal>jar-no-fork</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Đây là **ví dụ** cần kiểm tra tính tương thích plugin/JDK và build hiện tại. Nếu dự án đang dùng release plugin hoặc quy trình kiểm soát nguồn riêng, cần đặt đúng lifecycle để artifacts xuất hiện trước bước deploy.

**Với release bất biến:** khi đã publish `1.4.0` mà thiếu sources JAR, chính sách hosted có thể từ chối việc thêm/ghi bổ sung cho cùng version theo cách triển khai. Hãy kiểm tra deployment policy và chuẩn phát hành; đừng mở quyền ghi đè release lâu dài chỉ để sửa một lần. Có thể cần phát hành phiên bản mới hoặc kế hoạch khắc phục được phê duyệt.

### 10.3. Maven tải assets bằng dependency coordinate nào?

Ví dụ dependency bình thường:

~~~xml
<dependency>
  <groupId>com.acme.payments</groupId>
  <artifactId>payment-sdk</artifactId>
  <version>1.4.0</version>
</dependency>
~~~

Maven thường tìm POM để đọc metadata dependency và lấy JAR khi cần. Để kiểm tra asset riêng qua Maven Dependency Plugin (đã có cấu hình mirror phù hợp):

~~~bash
# Lấy artifact chính; tham số artifact có thể gồm packaging/classifier
mvn -B dependency:get -Dartifact=com.acme.payments:payment-sdk:1.4.0

# Chỉ thử nếu sources.jar đã được publish
mvn -B dependency:get -Dartifact=com.acme.payments:payment-sdk:1.4.0:jar:sources
~~~

Nếu sources không tồn tại, lệnh thứ hai có thể lỗi dù component và JAR chính vẫn hợp lệ. Một 404 ở classifier `sources` **không chứng minh** phiên bản thư viện bị mất.

## 11. Quản lý vòng đời: xóa component khác xóa asset

Nexus REST API có thao tác trên từng component hoặc từng asset. Trước khi làm cleanup, cần biết đối tượng ảnh hưởng:

| Đối tượng thao tác | Phạm vi logic | Rủi ro nếu hiểu sai |
|---|---|---|
| **Component** | Một GAV/version và các asset liên quan trong repository | Xóa cả JAR/POM/sources của version đang được CD sử dụng |
| **Asset** | Một file/đường dẫn cụ thể | Để component thiếu file bắt buộc hoặc gây metadata không nhất quán |
| **Maven metadata** | Thông tin giúp tìm version/SNAPSHOT | Resolver không tìm được snapshot/latest dù file binary còn |
| **Cleanup policy** | Loại dữ liệu theo tiêu chí cấu hình | Xóa release cần rollback hoặc giữ lại file không còn hữu ích |
| **Blob store** | Nơi lưu bytes và dữ liệu phụ trợ | Xóa thủ công có thể phá dữ liệu và index của nhiều repository |

Không sửa trực tiếp database/blob store hoặc xóa file bằng filesystem để “điều chỉnh số asset”. Sử dụng cơ chế quản trị và cleanup được Sonatype hỗ trợ; kiểm chứng ảnh hưởng tới repository và consumer. Các tác vụ dọn dẹp có thể cần thêm bước thu hồi dung lượng ở blob store theo phiên bản/cấu hình.

**Lưu ý vận hành:** Asset source hoặc Javadoc có thể ít được sử dụng khi deploy nhưng vẫn quan trọng với IDE, điều tra sự cố và audit. Cleanup và retention nên theo chính sách có chủ đích, không chỉ nhìn số lần tải.

### 11.1. Không biến component count thành phép đo dung lượng

Một component `A` gồm POM 2 KB và JAR 20 KB; component `B` gồm POM 12 KB và WAR 700 MB. Cả hai cùng được tính một component logic nhưng dung lượng rất khác. Để lập kế hoạch lưu trữ, cần đo kích thước asset/blob, version, checksum và dữ liệu bị cache, thay vì chỉ đếm component.

Đối với proxy, asset có thể được cache theo nhu cầu và có metadata refresh/negative cache; số lượng file cũng biến động theo thói quen sử dụng của client. Đối với hosted, publish thêm attached assets có thể tăng dung lượng mà không thêm GAV version mới.

## 12. Khắc phục sự cố theo component và asset

| Hiện tượng | Cách hiểu đúng | Kiểm tra |
|---|---|---|
| Nexus hiển thị component nhưng Maven báo không tìm thấy JAR | Component có thể chỉ có POM hoặc JAR chưa được publish/cache | `assets[]` và `downloadUrl` cho `.jar`; `packaging` |
| Maven build được nhưng IDE không tải sources | Thiếu classifier `sources`, không phải thiếu component | Tìm `-sources.jar` và cấu hình Source Plugin |
| Có `.jar` nhưng dependency tree sai | POM sai/missing hoặc Maven dùng metadata khác | So sánh POM thực tế và dependency graph |
| GET `maven-metadata.xml` 404 | File metadata/negative cache/upstream, không nhất thiết thiếu mọi version | URL metadata, proxy TTL, upstream và request log |
| SNAPSHOT path dự đoán bị 404 | Remote file dùng timestamped snapshot | Đọc `maven-metadata.xml` và đường file thật |
| Hai repo có cùng GAV nhưng checksum khác | Nguồn/lần publish khác nhau, nguy cơ không tái lập | Repo member, group order, nội dung và provenance |
| Nexus API chỉ thấy POM trên proxy | Proxy chưa cache JAR hoặc client chưa yêu cầu | Yêu cầu JAR bằng client, đọc request/upstream log |
| `/components` và `/assets` đếm khác nhau | Một component nhiều asset; có metadata/pagination riêng | Duyệt đủ trang và phân loại asset |
| Maven deploy POM thành công nhưng JAR lỗi | Upload nhiều HTTP request, thất bại một phần | Log Maven Deploy Plugin, quyền, deployment policy, path |
| Delete component làm sources/JAR biến mất | Thao tác cấp component ảnh hưởng nhiều asset | Kiểm tra phạm vi thao tác và bản sao lưu |
| JAR tải được nhưng checksum không khớp | Byte khác, cache hoặc nội dung bị thay đổi/hỏng | So checksum asset, kiểm tra upstream và nguồn phát hành; không tắt validation tùy tiện |

### 12.1. Ví dụ điều tra thực tế

**Tình huống A — Maven báo `Could not find artifact ...:jar:1.4.0`**

1. Xác định đúng `repository/group` được client dùng. Kiểm tra Maven settings và mirror; tránh kết luận từ URL giả định.
2. Tra API `/components` tìm GAV `com.acme.payments:payment-sdk:1.4.0` trong repository member tương ứng.
3. Xem `assets[]`: có `.pom` và `.jar` không? Nếu chỉ có POM, kiểm tra `packaging` và log publish.
4. Nếu cả hai có, thử GET trực tiếp JAR bằng identity của consumer; xem mã 401/403/404/5xx.
5. Đối chiếu cache local `~/.m2/repository`, proxy upstream và Maven log để xác định lỗi ở đâu.

**Tình huống B — Một component có sáu asset, liệu có sáu version?**

Không. GAV là danh tính version. Cần đọc tên file để thấy POM, main JAR, sources, javadoc, checksum hoặc attachment khác. Đếm version bằng cách nhóm theo GAV **trong phạm vi repository**, không đếm số file.

**Tình huống C — POM và JAR ở hosted có checksum khác với proxy**

Nếu cùng GAV nhưng binary khác, cần xem lại nguồn và chính sách bảo vệ namespace, group order, immutable release. Không tự chọn file theo “file mới hơn” mà không có chuẩn provenance. Tốt nhất đặt quy định tránh trùng GAV công cộng và nội bộ, đồng thời kiểm soát đường publish.

## 13. Bài thực hành: kiểm kê một Maven component

### 13.1. Môi trường và dữ liệu mẫu

Giả sử có một Nexus Repository 3 môi trường lab, các repo:

~~~text
maven-releases      (hosted)
maven-central-proxy (proxy)
maven-public        (group)
~~~

Một component trong `maven-releases`:

~~~text
com.acme.payments:payment-sdk:1.4.0

payment-sdk-1.4.0.pom
payment-sdk-1.4.0.jar
payment-sdk-1.4.0-sources.jar
payment-sdk-1.4.0-javadoc.jar
~~~

**Nhiệm vụ 1 — Phân loại:**

| File | Component mới? | Asset? | Nhận xét |
|---|---|---|---|
| `payment-sdk-1.4.0.pom` | Không | Có | POM mô tả cùng GAV |
| `payment-sdk-1.4.0.jar` | Không | Có | Main artifact |
| `payment-sdk-1.4.0-sources.jar` | Không | Có | Classifier `sources` |
| `payment-sdk-1.4.0-javadoc.jar` | Không | Có | Classifier `javadoc` |
| `maven-metadata.xml` | Không | Có thể được lưu/cung cấp dưới dạng asset metadata | Không phải version GAV mới |
| `payment-sdk-1.4.0.jar.sha1` | Không | Có thể có file checksum riêng | Không thay thế `checksum` của JAR trong REST response |

**Nhiệm vụ 2 — Xác minh bằng UI/REST:**

1. Duyệt `maven-releases` qua **Browse/Search**, xác nhận `Group`, `Name`, `Version`.
2. Lấy JSON component từ API list hoặc API get-by-id, ghi lại số asset của GAV.
3. Đọc riêng `/assets` cho cùng repository; lọc theo path. Chú ý pagination và metadata.
4. Thử download POM/JAR bằng account chỉ đọc; khi cần, kiểm tra source JAR.
5. Đối chiếu `maven-public` để hiểu đường tải qua group, xác định member phục vụ thực tế.

**Nhiệm vụ 3 — Một lỗi có chủ đích trong lab:**

Tạo một Maven project `packaging=pom` với GAV khác, publish đúng hosted lab. Quan sát rằng component **có thể hợp lệ mà không có JAR**. Sau đó thử tải JAR theo coordinate ấy để thấy lỗi “không tìm thấy file” **không đồng nghĩa** “component không tồn tại”.

### 13.2. Phiếu ghi kết quả

| Trường | Giá trị người học cần điền |
|---|---|
| Repository thực tế | ... |
| GAV | ... |
| Component ID do Nexus cấp | ... |
| Số asset trong component | ... |
| Danh sách `path`/classifier/extension | ... |
| Có POM? Có main JAR? | ... |
| Có sources/Javadoc? | ... |
| Các file checksum/chữ ký nếu có | ... |
| Metadata/version snapshot nếu có | ... |
| Đã duyệt hết pagination? | ... |
| Client đã tải được asset nào? | ... |
| Chứng cứ log/API/screenshot | ... |

**PASS** nếu người học xác định đúng **một component theo GAV và các asset liên quan**, giải thích được trường hợp POM-only, không nhầm metadata với artifact, và chứng minh được đường tải JAR/source từ đúng hosted/proxy/group.

## 14. Ghi nhớ nhanh

1. **Component Maven trong Nexus = một GAV (trong phạm vi repository).** GroupId + ArtifactId + Version là danh tính logic.
2. **Asset = một file có path/download URL.** Cùng GAV có thể có POM, JAR, sources, Javadoc, checksum hoặc chữ ký.
3. **Classifier và extension chọn file trong cùng component**, không sinh version mới.
4. **BOM/parent POM có thể không có main JAR**, đó là hành vi bình thường.
5. **`maven-metadata.xml` khác POM của version**: giúp Maven khám phá release và SNAPSHOT.
6. **Proxy có thể cache không đầy đủ assets** vì client chỉ tải file cần dùng.
7. **Group là đường đọc hợp nhất**, không phải nơi bạn nên publish hoặc nơi mặc định nhân đôi bytes.
8. **Xóa component khác xóa asset** và có thể ảnh hưởng nghiêm trọng tới pipeline/deployment.
9. **Đếm component để hiểu số package/version; đếm/đo asset và blob để hiểu dữ liệu và dung lượng.**

## Tài liệu tham khảo chính thức

- [Sonatype: Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html) — định nghĩa component, asset, kho hosted/proxy/group.
- [Sonatype: How Components are Defined within Nexus Repository](https://help.sonatype.com/en/nexus-repository-component-definitions.html) — Maven component dựa trên GAV và nhiều file cùng component.
- [Sonatype: Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — nguyên tắc repository Maven và cách Browse/Search.
- [Sonatype: Components API](https://help.sonatype.com/en/components-api.html) — liệt kê/đọc component, cấu trúc `assets` và phân trang.
- [Sonatype: Assets API](https://help.sonatype.com/en/assets-api.html) — liệt kê/đọc asset, `path`, checksum, download URL.
- [Sonatype: API Reference](https://help.sonatype.com/en/api-reference.html) — tham khảo REST API theo Nexus version đang chạy.
- [Apache Maven: Repository Layout](https://maven.apache.org/repository/layout.html) — chuyển tọa độ thành đường dẫn, classifier, extension và SNAPSHOT.
- [Apache Maven: Repository Metadata](https://maven.apache.org/repositories/metadata.html) — ý nghĩa `maven-metadata.xml` và metadata các cấp.
- [Apache Maven: Artifacts](https://maven.apache.org/repositories/artifacts.html) — GAV, classifier, extension và baseVersion.

*Toàn bộ tên tổ chức, GAV, đường dẫn, response JSON và checksum trong ví dụ mang tính minh họa; khi áp dụng, kiểm tra đúng phiên bản Nexus, repository format, quyền đọc/ghi, cấu hình Maven/CI và chính sách retention thực tế.*
