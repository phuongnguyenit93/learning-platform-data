# Thử nghiệm cache, phân quyền và lỗi xuất bản thường gặp

Bài thực hành này dựng một môi trường Nexus Repository Manager (Nexus) cô lập để kiểm tra ba tình huống vận hành thường gặp: proxy repository lưu cache nội dung từ upstream, người dùng chỉ được cấp đúng quyền cần thiết và pipeline xử lý được lỗi khi xuất bản artifact. Người học sẽ tạo repository thử nghiệm, dùng client Maven/npm/Docker để tạo lưu lượng, quan sát kết quả trong Nexus và ghi lại bằng chứng.

Các thao tác được thiết kế cho một instance lab hoặc repository sandbox riêng. Không thay đổi cache, quyền, deployment policy hay dữ liệu trên Nexus đang phục vụ production để hoàn thành bài này.

## 1. Kết quả cần đạt

Sau khi hoàn thành, người học có thể:

- Phân biệt hosted, proxy và group repository qua hành vi tải và xuất bản.
- Làm ấm cache của Maven proxy, kiểm tra asset được lưu và giải thích ảnh hưởng của cache age, metadata age và negative cache.
- Tạo tài khoản consumer và publisher với quyền giới hạn theo repository; chứng minh thao tác đọc, upload và xóa được cho phép hoặc từ chối đúng chính sách.
- Xuất bản một Maven artifact vào hosted repository, kiểm tra metadata và tải lại artifact.
- Tái hiện các lỗi sai thông tin xác thực, thiếu quyền, sai version policy, sai endpoint và redeploy phiên bản release.
- Nhận diện cách kiểm tra tương tự cho npm và Docker registry.
- Tổng hợp bằng chứng để quyết định một lần publish đã thành công hay cần dừng pipeline.

## 2. Chuẩn bị môi trường lab

### 2.1. Thành phần và quyền cần có

Chuẩn bị:

| Thành phần | Yêu cầu |
|---|---|
| Nexus Repository Manager | Một instance Nexus 3 dùng riêng cho lab; tài khoản quản trị chỉ dùng để tạo repository, role và user |
| Maven client | Maven 3.x và JDK tương thích với project mẫu |
| npm client | Node.js và npm; chỉ cần nếu làm phần mở rộng npm |
| Docker client | Docker Engine hoặc Docker Desktop; chỉ cần nếu làm phần mở rộng Docker |
| Công cụ kiểm tra | `curl`, trình duyệt và công cụ tính SHA-256 như `sha256sum` hoặc `Get-FileHash` |
| Thông tin kết nối | URL HTTPS của Nexus, tài khoản lab và CA tin cậy nếu instance dùng chứng thư nội bộ |

Tạo trước một DNS name hoặc URL HTTPS có chứng thư hợp lệ. Nếu lab dùng CA nội bộ, cài CA vào trust store của client. Không tắt kiểm tra TLS hoặc dùng `curl -k` để vượt qua lỗi chứng thư.

### 2.2. Sơ đồ repository

Tạo các repository Maven với tên sau (có thể dùng tên khác, nhưng phải thay đồng nhất trong các ví dụ):

~~~text
                         +------------------------+
                         |     Maven Central      |
                         |  https://repo.maven... |
                         +-----------+------------+
                                     |
                                     v
                         +------------------------+
                         | maven-central-proxy    |
                         | Type: proxy            |
                         +-----------+------------+
                                     |
                                     v
+--------------------+     +------------------------+
| maven-releases     |---->|                        |
| Type: hosted       |     | maven-public           |
| Version: Release   |     | Type: group            |
+--------------------+     | Members:               |
                           | maven-releases         |
+--------------------+     | maven-central-proxy    |
| maven-snapshots    |     +-----------+------------+
| Type: hosted       |                 |
| Version: Snapshot |                 v
+--------------------+           Maven clients
~~~

Cấu hình trong **Administration → Repository → Repositories** (tên menu có thể khác theo phiên bản):

| Repository | Recipe/type | Cấu hình chính |
|---|---|---|
| `maven-central-proxy` | Maven 2 (proxy) | Remote storage: `https://repo.maven.apache.org/maven2/` |
| `maven-releases` | Maven 2 (hosted) | Version policy: Release; Deployment policy: Disable redeploy |
| `maven-snapshots` | Maven 2 (hosted) | Version policy: Snapshot; deployment policy phù hợp cho snapshot |
| `maven-public` | Maven 2 (group) | Thành viên: `maven-releases`, `maven-central-proxy` |

Đặt `maven-releases` trước proxy trong danh sách thành viên group để nội dung nội bộ được ưu tiên khi có tọa độ trùng. Không đưa `maven-snapshots` vào group public của bài này; client publish snapshot phải dùng endpoint snapshot riêng.

Đặt các URL dùng trong lab vào biến môi trường. Ví dụ Bash:

~~~bash
export NEXUS_URL="https://nexus.lab.example"
export MAVEN_GROUP_URL="$NEXUS_URL/repository/maven-public/"
export MAVEN_RELEASES_URL="$NEXUS_URL/repository/maven-releases/"
export MAVEN_SNAPSHOTS_URL="$NEXUS_URL/repository/maven-snapshots/"
~~~

Ví dụ PowerShell:

~~~powershell
$NEXUS_URL = "https://nexus.lab.example"
$MAVEN_GROUP_URL = "$NEXUS_URL/repository/maven-public/"
$MAVEN_RELEASES_URL = "$NEXUS_URL/repository/maven-releases/"
$MAVEN_SNAPSHOTS_URL = "$NEXUS_URL/repository/maven-snapshots/"
~~~

Không đưa mật khẩu vào file project, Git hoặc lệnh được lưu trong log. Lấy thông tin xác thực từ secret store hoặc biến môi trường của phiên lab.

## 3. Thực hành 1 — Quan sát proxy cache

### 3.1. Làm ấm cache bằng một artifact có thật

Mở trình duyệt Nexus và vào **Browse**. Trước lần tải đầu tiên, kiểm tra `maven-central-proxy` để xác nhận tọa độ thử nghiệm chưa xuất hiện trong cache.

Dùng một POM công khai đã biết trên Maven Central để tạo yêu cầu qua group:

~~~bash
curl --fail --location \
  --output commons-lang3-3.14.0.pom \
  "$MAVEN_GROUP_URL"org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom

sha256sum commons-lang3-3.14.0.pom
~~~

Nếu dùng PowerShell:

~~~powershell
$POM_URL = "$($MAVEN_GROUP_URL)org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom"
Invoke-WebRequest -Uri $POM_URL -OutFile .\commons-lang3-3.14.0.pom
Get-FileHash .\commons-lang3-3.14.0.pom -Algorithm SHA256
~~~

Mở lại `maven-central-proxy` trong Browse và tìm đường dẫn `org/apache/commons/commons-lang3/3.14.0`. Xác nhận component/asset đã xuất hiện. Lưu lại tên asset, kích thước và checksum nếu giao diện/API hiển thị.

Gửi lại cùng yêu cầu:

~~~bash
curl --fail --location \
  --output commons-lang3-3.14.0-second.pom \
  "$MAVEN_GROUP_URL"org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom

sha256sum commons-lang3-3.14.0.pom commons-lang3-3.14.0-second.pom
cmp commons-lang3-3.14.0.pom commons-lang3-3.14.0-second.pom
~~~

Hai file phải có nội dung giống nhau. Kết quả này xác nhận client nhận được cùng nội dung qua endpoint group; việc Browse proxy repository cho thấy Nexus đã cache asset từ upstream.

### 3.2. Quan sát cấu hình cache

Mở cấu hình `maven-central-proxy` và ghi lại các trường liên quan:

- **Maximum component age**: khoảng thời gian Nexus chờ trước khi kiểm tra lại component đã cache với upstream.
- **Maximum metadata age**: thời gian cache metadata của repository proxy.
- **Negative cache** và thời gian lưu kết quả không tìm thấy: ảnh hưởng đến những yêu cầu trước đó trả về not found.

Tên trường và giá trị mặc định phụ thuộc phiên bản Nexus. Không áp dụng một con số cố định cho mọi hệ thống. Trong lab, thay đổi từng giá trị một, ghi lại giá trị cũ, quan sát hành vi và khôi phục sau thử nghiệm.

Phân biệt ba trường hợp:

1. **Đã cache:** artifact đã được tải thành công trước đó. Nexus có thể phục vụ nội dung đã cache khi upstream tạm thời không truy cập được, tùy trạng thái cache và chính sách.
2. **Chưa cache:** Nexus cần lấy artifact từ upstream. Nếu upstream không sẵn sàng, client có thể nhận lỗi tải.
3. **Negative cache:** một yêu cầu không tìm thấy có thể được ghi nhớ trong thời gian cấu hình. Nếu artifact vừa được thêm vào upstream, proxy có thể tiếp tục trả kết quả not found cho đến khi cache hết hạn hoặc được invalidate theo thao tác quản trị được hỗ trợ.

Không chủ động ngắt Maven Central để mô phỏng outage. Nếu cần kiểm tra hành vi outage/negative cache, hãy dùng một upstream HTTP thử nghiệm do nhóm lab kiểm soát và chỉ thay đổi cấu hình proxy trong sandbox.

### 3.3. Đối chiếu truy cập qua proxy và group

Tải cùng POM trực tiếp qua proxy và qua group:

~~~bash
curl --fail --location \
  --output via-proxy.pom \
  "$NEXUS_URL/repository/maven-central-proxy/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom"

curl --fail --location \
  --output via-group.pom \
  "$MAVEN_GROUP_URL"org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom

sha256sum via-proxy.pom via-group.pom
~~~

Nếu một đường dẫn không truy cập được do chính sách quyền, ghi nhận kết quả đó và dùng endpoint group làm endpoint tiêu thụ chính. Client ứng dụng thường chỉ cần biết URL group; người vận hành vẫn phải xác định repository thành viên khi truy vết nguồn artifact.

**Câu hỏi kiểm tra:** Vì sao lần tải thứ hai vẫn thành công khi upstream chậm? Điều gì khác nhau giữa asset đã cache và một tọa độ chưa từng được yêu cầu? Negative cache có thể làm chậm việc nhìn thấy một asset vừa được thêm lên upstream như thế nào?

## 4. Thực hành 2 — Tạo user và kiểm chứng quyền

### 4.1. Tạo role theo nhiệm vụ

Vào **Administration → Security → Roles** và tạo hai role thử nghiệm. Privilege repository trong Nexus 3 thường có dạng `nx-repository-view-{format}-{repository}-{action}`; chọn đúng privilege từ giao diện của instance.

| Role | Privilege cần cấp | Mục đích |
|---|---|---|
| `LAB_MAVEN_CONSUMER` | `nx-repository-view-maven2-maven-public-browse`, `nx-repository-view-maven2-maven-public-read` | Tìm và tải artifact qua group |
| `LAB_MAVEN_PUBLISHER` | `nx-repository-view-maven2-maven-public-browse`, `nx-repository-view-maven2-maven-public-read`, `nx-repository-view-maven2-maven-releases-browse`, `nx-repository-view-maven2-maven-releases-read`, `nx-repository-view-maven2-maven-releases-add` | Đọc qua group và publish artifact mới vào hosted release |

Publisher không cần quyền `delete` để phát hành artifact mới. Chỉ thêm `edit` nếu quy trình cụ thể cần cập nhật tài nguyên có thể thay đổi và đã được đánh giá. Không cấp quyền quản trị toàn cục cho các tài khoản này.

Tạo hai user riêng, ví dụ `lab-consumer` và `lab-publisher`, rồi gán đúng role. Tài khoản quản trị chỉ dùng để cấu hình ban đầu và xử lý sự cố. Nếu instance bật anonymous access, ghi nhận trạng thái đó trước khi kiểm thử; không thay đổi cấu hình anonymous toàn cục của hệ thống dùng chung.

### 4.2. Kiểm tra consumer

Đăng nhập hoặc cấu hình client bằng `lab-consumer`, sau đó tải POM qua `maven-public`. Ví dụ:

~~~bash
curl --fail --location \
  --user "$LAB_CONSUMER_USER:$LAB_CONSUMER_PASSWORD" \
  --output consumer-test.pom \
  "$MAVEN_GROUP_URL"org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
~~~

Kết quả mong đợi: consumer tải được artifact qua group.

Tiếp theo, tạo bản sao `settings-consumer.xml` của file cấu hình Maven ở phần 5.2 và đặt username của consumer cho các server ID `nexus-public`, `nexus-releases` và `nexus-snapshots`. Chạy `mvn --settings settings-consumer.xml --batch-mode clean deploy` với project mẫu. Kết quả mong đợi: thao tác publish vào `maven-releases` bị từ chối vì consumer chỉ có quyền đọc group. Không xem một lỗi tải xuống là bằng chứng về quyền upload; phải thử đúng thao tác ghi để xác nhận.

### 4.3. Kiểm tra publisher

Dùng `lab-publisher` để tải artifact đã có qua group và publish một phiên bản mới vào `maven-releases`. Kết quả mong đợi:

- Đọc được nội dung được cấp quyền.
- Upload được component mới vào hosted release.
- Không xóa được asset.
- Không có quyền quản trị repository hoặc user khác.

Thử truy cập trực tiếp `maven-snapshots` và repository khác mà role không được cấp quyền. Kết quả phải phù hợp chính sách từ chối của instance.

Mã HTTP có thể là 401 khi chưa xác thực hoặc thông tin xác thực không hợp lệ, và 403 khi đã xác thực nhưng thiếu quyền. Một số endpoint hoặc cấu hình có thể che giấu tài nguyên và trả 404. Hãy kết hợp kết quả client, tài khoản đang dùng, quyền của role và log Nexus; không kết luận chỉ từ một mã HTTP.

### 4.4. Ma trận kết quả mong đợi

| Tài khoản | Tải qua `maven-public` | Publish `maven-releases` | Xóa asset |
|---|---:|---:|---:|
| Consumer | Cho phép | Từ chối | Từ chối |
| Publisher | Cho phép | Cho phép | Từ chối |
| Không xác thực | Theo chính sách anonymous; mặc định lab nên từ chối | Từ chối | Từ chối |
| Administrator | Cho phép | Cho phép | Có thể được phép theo quyền quản trị |

Ghi lại user, role, repository, thao tác, kết quả mong đợi và kết quả thực tế. Nếu publisher xóa được asset hoặc consumer publish được, dừng bài thực hành và sửa role trước khi tiếp tục.

## 5. Thực hành 3 — Publish Maven và tái hiện lỗi

### 5.1. Tạo project thử nghiệm

Tạo một Maven project tối giản với cấu trúc:

~~~text
cache-permission-demo/
├── pom.xml
├── settings-lab.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── acme/
                    └── lab/
                        └── Demo.java
~~~

Nội dung `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.lab</groupId>
  <artifactId>cache-permission-demo</artifactId>
  <version>1.0.0</version>
  <packaging>jar</packaging>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <url>https://nexus.lab.example/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <url>https://nexus.lab.example/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-deploy-plugin</artifactId>
        <version>3.1.3</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

Thay `nexus.lab.example` bằng hostname lab. Nội dung `Demo.java`:

~~~java
package com.acme.lab;

public class Demo {
    public static String message() {
        return "Nexus cache and permissions lab";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

### 5.2. Cấu hình Maven credentials

Tạo `settings-lab.xml` cục bộ, không commit file này. Ví dụ cấu trúc:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>LAB_PUBLISHER_USERNAME</username>
      <password>INJECT_FROM_SECRET_STORE</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>LAB_PUBLISHER_USERNAME</username>
      <password>INJECT_FROM_SECRET_STORE</password>
    </server>
    <server>
      <id>nexus-public</id>
      <username>LAB_PUBLISHER_USERNAME</username>
      <password>INJECT_FROM_SECRET_STORE</password>
    </server>
  </servers>
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.lab.example/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Các giá trị trong ví dụ là placeholder. Tạo file tạm bằng cơ chế secret injection của CI hoặc điền thông tin xác thực trong môi trường lab có kiểm soát; giới hạn quyền đọc file và xóa file sau khi thực hành. `id` trong phần `servers` phải khớp `id` mà Maven dùng cho mirror hoặc `distributionManagement`. File dùng để publish đặt publisher ở cả `nexus-public` và `nexus-releases`; khi thử consumer, tạo `settings-consumer.xml` với cùng server ID nhưng thay username/password bằng credentials của consumer. Không lưu mật khẩu trong `pom.xml`.

### 5.3. Publish phiên bản release

Đăng nhập bằng publisher, sau đó chạy từ thư mục project:

~~~bash
mvn --settings settings-lab.xml --batch-mode clean deploy
~~~

Kết quả mong đợi:

- Maven build được JAR và POM.
- Nexus nhận component `com.acme.lab:cache-permission-demo:1.0.0`.
- Repository `maven-releases` hiển thị các asset tương ứng.
- Publisher không cần quyền delete để hoàn thành upload.

Trong Nexus Browse, mở `maven-releases` và kiểm tra đường dẫn:

~~~text
com/acme/lab/cache-permission-demo/1.0.0/
~~~

Tải lại JAR từ repository và tính SHA-256:

~~~bash
curl --fail --location \
  --user "$LAB_CONSUMER_USER:$LAB_CONSUMER_PASSWORD" \
  --output downloaded-cache-permission-demo-1.0.0.jar \
  "$MAVEN_GROUP_URL"com/acme/lab/cache-permission-demo/1.0.0/cache-permission-demo-1.0.0.jar

sha256sum target/cache-permission-demo-1.0.0.jar \
  downloaded-cache-permission-demo-1.0.0.jar
~~~

Hai checksum phải giống nhau. Nếu không, dừng và xác minh URL, tọa độ, file build và repository trước khi tiếp tục.

### 5.4. Tái hiện bốn lỗi publish

Thực hiện từng trường hợp một trên sandbox. Sau mỗi lần thử, ghi lại log Maven, kết quả Nexus và nguyên nhân.

| Lỗi cần tạo | Cách tái hiện an toàn | Dấu hiệu cần quan sát |
|---|---|---|
| Sai credentials | Dùng một settings file thử nghiệm với mật khẩu sai hoặc user không tồn tại | Xác thực thất bại; kiểm tra server `id`, username và secret được cấp |
| Thiếu quyền ghi | Dùng `lab-consumer` chạy `mvn deploy` vào `maven-releases` | Upload bị từ chối; consumer vẫn có thể đọc qua group |
| Sai version policy | Đổi version thành `1.0.1-SNAPSHOT` nhưng giữ URL release, hoặc dùng version release với snapshot endpoint | Nexus từ chối do version không phù hợp chính sách repository |
| Redeploy release | Chạy lại publish cùng tọa độ `1.0.0` khi `maven-releases` đặt Disable redeploy | Nexus từ chối ghi đè phiên bản đã tồn tại; phát hành version mới theo quy trình |

Không thay deployment policy của repository production để làm thử nghiệm. Đối với lỗi redeploy, không bật lại quyền ghi đè để làm cho lệnh thành công; hãy tăng version, ví dụ `1.0.1`, rồi publish như một release mới sau khi đã cập nhật POM.

Một số lỗi khác cần nhận diện:

- URL sai tên repository hoặc thiếu `/repository/`: endpoint trả lỗi không tìm thấy hoặc sai phương thức.
- Maven `server id` không khớp `distributionManagement id`: client không gửi đúng credentials dù username/password có vẻ đúng.
- Project không tạo được JAR/POM: lỗi xảy ra ở build trước khi Nexus nhận upload.
- Upload thành công nhưng client không tải được: kiểm tra quyền read, group membership, repository URL và metadata.

## 6. Thực hành mở rộng — npm và Docker

Có thể làm một hoặc cả hai phần dưới đây nếu lab đã cấu hình repository tương ứng.

### 6.1. npm hosted và proxy

Tạo `npmjs-proxy` trỏ tới `https://registry.npmjs.org/`, `npm-hosted` cho package nội bộ và `npm-group` gồm hai repository đó. Dùng endpoint group để cài package công khai; dùng hosted để publish package nội bộ.

Kiểm tra cache bằng cách truy vấn một package/version công khai qua group, ví dụ:

~~~bash
npm view lodash@4.17.21 version \
  --registry="https://nexus.lab.example/repository/npm-group/"
~~~

Mở Browse của `npmjs-proxy` để xác nhận metadata/tarball đã được cache theo cách Nexus biểu diễn đối với phiên bản đang dùng.

Tạo package nội bộ với tên có scope, chẳng hạn `@lab/cache-permission-demo`, và version `1.0.0`. Cấu hình scope trỏ đến `npm-hosted` trong `.npmrc`:

~~~ini
@lab:registry=https://nexus.lab.example/repository/npm-hosted/
~~~

Xác thực với npm registry theo phương thức được hỗ trợ bởi phiên bản Nexus và npm client của lab. Không đưa token hoặc mật khẩu thật vào file `.npmrc` được commit. Kiểm tra nội dung gói trước khi publish:

~~~bash
npm pack --dry-run
npm publish --registry="https://nexus.lab.example/repository/npm-hosted/"
~~~

Sau khi publish, xác nhận metadata và version:

~~~bash
npm view @lab/cache-permission-demo@1.0.0 \
  name version dist.tarball dist.integrity \
  --registry="https://nexus.lab.example/repository/npm-hosted/"
~~~

Thử lại publish cùng version khi chính sách không cho phép redeploy. Ghi nhận lỗi, kiểm tra quyền `add`/`edit` của role và dùng version mới để phát hành lần tiếp theo.

### 6.2. Docker hosted registry

Tạo Docker hosted repository trong Nexus sandbox. Cấu hình HTTPS endpoint qua connector port hoặc reverse proxy theo kiến trúc lab; ghi rõ hostname và port mà Docker client phải sử dụng. Không giả định mọi Nexus instance dùng cùng một port hoặc URL path.

Đăng nhập vào registry endpoint:

~~~bash
docker login nexus.lab.example:18443
~~~

Tag và push một image thử nghiệm (thay endpoint bằng connector thực tế):

~~~bash
docker pull busybox:1.36
docker tag busybox:1.36 nexus.lab.example:18443/lab/cache-permission-demo:1.0.0
docker push nexus.lab.example:18443/lab/cache-permission-demo:1.0.0
~~~

Xác nhận image xuất hiện trong Browse và ghi lại manifest digest. Kiểm tra role có quyền push vào hosted repository nhưng không có quyền xóa. Thử push bằng tài khoản consumer để xác nhận bị từ chối.

Các lỗi thường gặp gồm sai endpoint/port, chứng thư TLS không được tin cậy, credentials sai, thiếu quyền push, tag không hợp lệ hoặc repository không được cấu hình theo đúng kiểu Docker client yêu cầu. Thông báo `server gave HTTP response to HTTPS client` thường cho thấy client và endpoint không thống nhất về TLS; sửa cấu hình endpoint/chứng thư trong sandbox thay vì tắt xác minh TLS.

## 7. Chẩn đoán lỗi theo dấu hiệu

| Dấu hiệu | Nhóm nguyên nhân | Cách kiểm tra |
|---|---|---|
| Proxy trả 502/503 hoặc timeout | Upstream không sẵn sàng, DNS, proxy mạng hoặc TLS | Kiểm tra URL remote storage, DNS, outbound network và log request Nexus |
| Artifact có trên upstream nhưng proxy vẫn trả not found | Negative cache hoặc metadata cache chưa hết hạn | Kiểm tra negative cache, metadata age và trạng thái invalidate/refresh theo phiên bản |
| Lần đầu tải chậm, lần sau nhanh hơn | Lần đầu phải lấy từ upstream; lần sau có thể dùng cache | So sánh thời gian, kiểm tra asset trong proxy repository và lặp lại cùng URL |
| GET bị từ chối | Anonymous/authentication hoặc thiếu browse/read | Xác minh user, role, privilege trên đúng repository và group |
| Upload trả 401/403 | Credentials sai hoặc thiếu privilege | Đối chiếu Maven server ID, user đang dùng và privilege add/edit |
| Upload release bị từ chối dù credentials đúng | Version policy sai hoặc redeploy bị khóa | Kiểm tra version có hậu tố `-SNAPSHOT`, repository đích và deployment policy |
| Maven build thành công nhưng publish thất bại | Sai distributionManagement, endpoint hoặc quyền ghi | Kiểm tra log deploy plugin và URL upload |
| Docker push thất bại trong khi pull thành công | Role chỉ có quyền đọc hoặc connector sai | Kiểm tra quyền add/edit, endpoint push và cấu hình TLS |
| npm install được nhưng npm publish thất bại | Client dùng group/proxy để publish hoặc user thiếu quyền hosted | Dùng hosted endpoint cho publish; kiểm tra scope registry và role |

Khi chẩn đoán, thu thập tối thiểu: thời điểm, client và version, repository URL, tọa độ/path, tài khoản/role (không ghi secret), thao tác, mã lỗi, thông báo client và log tương ứng trên Nexus. Phân biệt lỗi xảy ra trước khi kết nối, lỗi xác thực, lỗi phân quyền, lỗi policy và lỗi upstream.

## 8. Bằng chứng và tiêu chí hoàn tất

Tạo một biên bản lab với các cột:

| Hạng mục | Bằng chứng cần lưu | Tiêu chí đạt |
|---|---|---|
| Proxy cache | URL, thời điểm tải lần đầu/lần hai, asset trong Browse, checksum | Artifact tải được và được cache trong proxy |
| Group repository | URL group và kết quả client | Client đọc qua endpoint group theo chính sách |
| Consumer role | Role/privilege và kết quả GET/PUT thử nghiệm | Đọc được, publish và delete bị từ chối |
| Publisher role | Role/privilege và kết quả publish/delete | Publish được asset mới, không xóa được asset |
| Maven release | Log `mvn deploy`, tọa độ, asset, SHA-256 tải lại | Metadata đúng và checksum trùng |
| Publish failure | Log cho từng tình huống sai credentials/quyền/policy/redeploy | Xác định đúng nguyên nhân và cách khắc phục |
| npm/Docker (nếu làm) | Lệnh client, endpoint, version/tag, metadata/digest | Đọc/publish theo đúng quyền và repository |

Bài thực hành đạt khi người học giải thích được nguồn artifact qua proxy/group, chứng minh được ma trận quyền, publish và tải lại thành công một Maven release, đồng thời phân loại được các lỗi đã tái hiện. Phần npm và Docker được ghi rõ đã thực hiện hoặc chưa thực hiện.

## 9. Dọn dẹp sandbox

Sau khi lưu bằng chứng:

1. Xóa file credentials tạm và đăng xuất Docker/npm client nếu đã dùng tài khoản cá nhân.
2. Thu hồi hoặc vô hiệu hóa user lab khi không còn cần thiết.
3. Xóa repository thử nghiệm và dữ liệu lab theo quy trình quản trị sandbox; xác nhận không có người dùng khác đang dùng chúng.
4. Nếu cần thu hồi dung lượng blob store, thực hiện theo quy trình cleanup/compact được hỗ trợ bởi phiên bản Nexus và cửa sổ bảo trì của lab. Xóa component khỏi giao diện không đồng nghĩa blob store được thu hồi dung lượng ngay lập tức.
5. Không xóa cache hoặc artifact dùng chung ngoài phạm vi lab.

