# Quản lý xung đột phiên bản và đồng bộ các mô-đun Netty

Netty được chia thành nhiều artifact Maven/Gradle. Một ứng dụng có thể dùng trực tiếp `netty-transport`, `netty-codec-http` và `netty-handler`, đồng thời nhận thêm các artifact Netty thông qua framework hoặc thư viện nội bộ. Khi các nhánh dependency yêu cầu những phiên bản khác nhau, công cụ build phải chọn phiên bản đưa vào classpath. Nếu lựa chọn đó không tương thích với mã đã biên dịch hoặc các module còn lại, ứng dụng có thể biên dịch thành công nhưng lỗi khi khởi động hay xử lý request.

Quản lý phiên bản Netty vì vậy cần được thực hiện trên toàn bộ dependency graph của từng ứng dụng. Mục tiêu là chọn một release đã được kiểm tra, áp dụng nhất quán cho các artifact Netty cùng dòng, hiểu rõ dependency bắc cầu nào đưa chúng vào và xác minh classpath thực tế lúc chạy.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao một ứng dụng Netty có thể nhận nhiều phiên bản từ các dependency bắc cầu.
- Dùng Netty BOM hoặc dependency constraints để đồng bộ các artifact trong Maven và Gradle.
- Tổ chức cấu hình phiên bản dùng chung cho dự án nhiều module.
- Phân tích dependency tree, chọn cách xử lý xung đột và tránh loại bỏ dependency một cách tùy tiện.
- Kiểm tra native transport, classpath runtime và các lỗi liên kết thường gặp.

## 1. Vì sao các module Netty cần được đồng bộ?

Netty là một bộ thư viện mạng có cấu trúc module. Một số artifact thường gặp gồm:

| Artifact | Vai trò khái quát |
|---|---|
| `netty-common` | Các kiểu dữ liệu, tiện ích và thành phần nền tảng dùng chung |
| `netty-buffer` | `ByteBuf`, allocator và cơ chế quản lý bộ nhớ đệm |
| `netty-transport` | `Channel`, `EventLoop`, bootstrap và các abstraction transport |
| `netty-resolver` | API phân giải địa chỉ và tên miền |
| `netty-codec` | Các abstraction encoder, decoder và codec |
| `netty-handler` | Các handler và thành phần xử lý trong pipeline |
| `netty-codec-http` | Codec cho HTTP và các giao thức liên quan |
| `netty-resolver-dns` | Phân giải DNS qua Netty |
| `netty-transport-native-epoll` | Transport native dựa trên epoll cho Linux |
| `netty-transport-native-kqueue` | Transport native dựa trên kqueue cho macOS/BSD |

Danh sách trên chỉ là các module tiêu biểu; một ứng dụng chỉ cần khai báo những phần phục vụ chức năng của nó. Các module có quan hệ phụ thuộc với nhau. Chẳng hạn, codec cần các abstraction transport và buffer; handler có thể sử dụng codec và transport. Vì thế, chọn phiên bản riêng lẻ cho từng artifact có thể tạo ra một tổ hợp mà Netty chưa được phát hành hoặc kiểm tra như một release thống nhất.

Giả sử dependency graph có các nhánh sau:

```text
gateway-service
├── netty-codec-http: 4.1.a
├── internal-client
│   └── netty-handler: 4.1.b
└── third-party-sdk
    └── netty-transport: 4.1.c
```

Mỗi thư viện có thể được phát triển và kiểm thử với một phiên bản Netty khác nhau. Maven hoặc Gradle sẽ giải quyết các yêu cầu đó theo quy tắc của công cụ build. Kết quả có thể là một phiên bản được chọn cho từng module, nhưng lựa chọn này không đảm bảo các API mà mọi dependency đã biên dịch đều tương thích với nhau.

Các triệu chứng thường gặp gồm:

- `NoSuchMethodError`: mã đã biên dịch gọi một method không tồn tại trong class được nạp lúc chạy.
- `NoClassDefFoundError` hoặc `ClassNotFoundException`: class cần thiết không có trong classpath hoặc không thể khởi tạo do một lỗi trước đó.
- `AbstractMethodError`: mã gọi một method mà implementation được nạp không cung cấp theo hợp đồng mà caller mong đợi.
- `LinkageError`: JVM phát hiện sự không tương thích khi liên kết class hoặc method.
- `UnsatisfiedLinkError`: native library không tải được, sai nền tảng hoặc không cung cấp symbol cần thiết.

Không phải mọi lỗi trên đều do xung đột phiên bản Netty. Tuy nhiên, khi lỗi xuất hiện sau khi thêm một SDK, nâng framework hoặc thay đổi dependency, việc kiểm tra các artifact Netty trong classpath là bước chẩn đoán quan trọng.

## 2. Hiểu cách công cụ build chọn phiên bản

### Maven

Maven dùng dependency mediation để chọn phiên bản khi cùng một artifact xuất hiện qua nhiều nhánh. Quy tắc gần nhất trong cây dependency thường quyết định; nếu độ sâu bằng nhau, thứ tự khai báo có thể ảnh hưởng kết quả. `dependencyManagement` cho phép dự án quản lý phiên bản được áp dụng cho dependency trực tiếp và bắc cầu trong phạm vi project.

Điều này có nghĩa là chỉ nhìn vào phiên bản được khai báo trong một module là chưa đủ. Một thư viện có thể không khai báo Netty trực tiếp nhưng vẫn đưa `netty-handler` hoặc `netty-transport` vào ứng dụng thông qua dependency bắc cầu.

### Gradle

Với cấu hình mặc định, Gradle giải quyết xung đột phiên bản bằng cách chọn phiên bản cao hơn trong các yêu cầu tương thích mà nó thu thập được. Kết quả vẫn chịu ảnh hưởng của constraints, rich versions, platforms, resolution rules và metadata của dependency. Vì vậy, kết quả “phiên bản cao nhất” không tự động đồng nghĩa với một tổ hợp Netty đã được kiểm thử tương thích.

Gradle version catalog giúp tập trung tên và phiên bản dependency, nhưng chỉ khai báo alias trong catalog không tự động đồng bộ mọi dependency bắc cầu. Muốn quản lý một nhóm artifact cùng release, hãy dùng platform hoặc constraints.

### BOM giải quyết phần nào?

BOM (Bill of Materials) là một POM mô tả các phiên bản dependency được quản lý như một bộ. Netty cung cấp artifact `io.netty:netty-bom`. Khi import BOM, dự án có thể dùng cùng một release cho các artifact Netty mà không lặp lại version ở từng dependency.

BOM giúp đồng bộ quyết định phiên bản trong dependency graph của build. Nó không sửa được một ứng dụng đang nạp hai bản Netty từ hai classloader cô lập, không tự cung cấp native library cho hệ điều hành và cũng không đảm bảo một phiên bản Netty phù hợp với mọi framework. Những điều đó vẫn cần được kiểm tra riêng.

## 3. Đồng bộ Netty trong Maven

### 3.1. Khai báo một phiên bản tại POM gốc

Trong dự án nhiều module, đặt version property và import Netty BOM tại POM cha hoặc POM quản lý dependency chung:

```xml
<properties>
    <!-- Chọn release đã được dự án kiểm tra và phê duyệt. -->
    <netty.version>4.1.118.Final</netty.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.netty</groupId>
            <artifactId>netty-bom</artifactId>
            <version>${netty.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Phiên bản trong ví dụ chỉ minh họa cú pháp. Khi áp dụng vào dự án thực tế, hãy chọn release đang được hỗ trợ và tương thích với Java runtime, framework cùng các thư viện tích hợp của dự án. Đừng sao chép một version minh họa mà không kiểm tra chính sách nâng cấp hiện hành.

Các module con khai báo dependency mà không lặp version:

```xml
<dependencies>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport</artifactId>
    </dependency>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-codec-http</artifactId>
    </dependency>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-handler</artifactId>
    </dependency>
</dependencies>
```

Maven lấy version được quản lý từ BOM. Khi thêm một module Netty mới, hãy kiểm tra BOM của release đang dùng có quản lý artifact đó hay không. Nếu artifact không được BOM quản lý, cần quyết định version rõ ràng và xem xét lý do nó nằm ngoài bộ dependency chuẩn.

### 3.2. Đặt BOM ở đúng cấp

Với Maven multi-module, cấu hình chung nên nằm trong parent POM được các module ứng dụng kế thừa. Cách này giúp các module như `gateway`, `tcp-client`, `admin-api` dùng cùng một chính sách phiên bản.

```text
platform-parent
├── dependencyManagement
│   └── io.netty:netty-bom
├── gateway-service
│   ├── netty-codec-http
│   └── internal-client
├── tcp-client
│   └── netty-transport
└── admin-api
    └── dependency bắc cầu từ framework
```

Hãy để parent quản lý version, còn module con khai báo các artifact mà nó thực sự sử dụng. Tránh đặt những version Netty khác nhau trong từng POM con vì cách đó làm chính sách bị phân tán và khó rà soát khi nâng cấp.

Một lưu ý khi phát hành thư viện dùng lại: `dependencyManagement` trong parent POM nội bộ không tự động trở thành chính sách quản lý dependency của mọi ứng dụng tiêu thụ thư viện đó. Ứng dụng cuối cùng vẫn nên sở hữu quyết định alignment, hoặc tiêu thụ một BOM/platform được công bố rõ ràng. Thư viện dùng lại cần khai báo metadata dependency phù hợp để consumer có thể giải quyết graph một cách xác định.

### 3.3. Quản lý native transport

Native transport là phần phụ thuộc thêm vào hệ điều hành và kiến trúc CPU. Ví dụ, ứng dụng có thể dùng epoll trên Linux hoặc kqueue trên macOS/BSD. Artifact native và classifier tương ứng phải phù hợp với môi trường triển khai.

Ví dụ dependency Maven cho một môi trường Linux x86-64 có thể được khai báo như sau; version được kế thừa từ BOM nếu artifact/classifier được BOM quản lý:

```xml
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-transport-native-epoll</artifactId>
    <classifier>linux-x86_64</classifier>
    <scope>runtime</scope>
</dependency>
```

Classifier và cách đóng gói native artifact có thể thay đổi theo release. Hãy kiểm tra metadata của đúng phiên bản Netty đang dùng và cấu hình profile theo môi trường build/deploy. Không đưa binary Linux vào image chạy macOS hoặc Windows. Nếu ứng dụng hỗ trợ nhiều nền tảng, hãy kiểm tra riêng từng profile hoặc cung cấp cấu hình runtime phù hợp.

Nên có đường fallback NIO nếu ứng dụng yêu cầu khả năng chạy trên môi trường không hỗ trợ native transport. Việc fallback cần được kiểm tra và ghi log rõ ràng để đội vận hành biết transport nào đang hoạt động.

## 4. Đồng bộ Netty trong Gradle

### 4.1. Dùng platform của Netty

Khai báo một version property ở build chung, sau đó import Netty BOM bằng `platform`:

```kotlin
val nettyVersion = "4.1.118.Final"

dependencies {
    implementation(platform("io.netty:netty-bom:$nettyVersion"))

    implementation("io.netty:netty-transport")
    implementation("io.netty:netty-codec-http")
    implementation("io.netty:netty-handler")
}
```

Đây là ví dụ minh họa; hãy thay version bằng release đã được dự án kiểm tra. Với dự án multi-project, có thể đưa version và platform vào convention plugin hoặc cấu hình build dùng chung để các subproject áp dụng cùng chính sách.

`platform(...)` thêm các constraints từ BOM vào quá trình giải quyết dependency. Nếu cần áp đặt nghiêm ngặt hơn, Gradle có `enforcedPlatform(...)`; tuy nhiên, lựa chọn này có thể ép phiên bản xuống các dependency khác trong graph của ứng dụng tiêu thụ. Chỉ dùng khi dự án chủ động chấp nhận hành vi đó, đặc biệt thận trọng khi xây dựng thư viện được publish cho nhiều consumer.

### 4.2. Dùng constraints khi cần kiểm soát cụ thể

Nếu dự án có lý do cần quản lý một artifact riêng, có thể khai báo constraint:

```kotlin
dependencies {
    constraints {
        implementation("io.netty:netty-handler") {
            version {
                strictly(nettyVersion)
            }
            because("Giữ netty-handler cùng release đã kiểm thử với các module Netty khác")
        }
    }
}
```

Constraint không thay thế việc hiểu dependency graph. Nếu một số artifact Netty khác vẫn được chọn từ release khác, cần mở rộng cách quản lý hoặc dùng BOM để đồng bộ toàn bộ nhóm. Tránh thêm từng constraint rời rạc khi BOM đã mô tả đúng bộ phiên bản cần dùng.

### 4.3. Khóa dependency để build có thể tái lập

Sau khi chọn và kiểm thử một graph dependency, Gradle dependency locking có thể lưu các phiên bản đã giải quyết. Ví dụ:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Tạo hoặc cập nhật lock state bằng task phù hợp với quy trình build, ví dụ:

```bash
./gradlew dependencies --write-locks
```

Locking giúp các lần build sau không âm thầm thay đổi phiên bản do metadata hoặc dependency mới. Khi nâng Netty, cần chủ động cập nhật lock state, xem diff và chạy lại các kiểm tra runtime. Lock file là bằng chứng về graph đã được chọn, không phải bằng chứng rằng graph đó tương thích.

## 5. Quy trình tìm và xử lý xung đột

Hãy xử lý theo thứ tự để tìm được dependency đưa phiên bản không mong muốn vào ứng dụng.

### Bước 1: Xác định cấu hình đang gặp lỗi

Ghi nhận module, task và môi trường xảy ra lỗi. Phân biệt lỗi ở compile classpath, test runtime, application runtime hay chỉ xuất hiện trong container triển khai. Một dependency có thể có mặt ở `testRuntimeClasspath` nhưng không có ở `runtimeClasspath`, hoặc ngược lại do scope/configuration khác nhau.

### Bước 2: In dependency tree

Với Maven:

```bash
mvn dependency:tree -Dverbose -Dincludes=io.netty
mvn help:effective-pom
```

Lệnh đầu cho thấy các nhánh dependency Netty và những version bị loại do mediation. Lệnh thứ hai giúp kiểm tra cấu hình thực tế sau khi Maven hợp nhất parent POM, profile và `dependencyManagement`.

Với Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency netty-handler --configuration runtimeClasspath
./gradlew dependencyInsight --dependency netty-transport --configuration runtimeClasspath
```

`dependencyInsight` cho biết dependency nào yêu cầu artifact, version nào được chọn và rule/constraint nào ảnh hưởng quyết định. Thay `runtimeClasspath` bằng configuration đang cần điều tra, chẳng hạn `testRuntimeClasspath`, nếu lỗi chỉ xảy ra trong test.

### Bước 3: Tìm nguồn đưa Netty vào graph

Đối chiếu từng nhánh với các thư viện tích hợp như HTTP client, RPC framework, reactive networking hoặc SDK của nhà cung cấp. Ghi lại:

- Artifact Netty được yêu cầu.
- Version được yêu cầu và version cuối cùng được chọn.
- Dependency cha đưa artifact đó vào graph.
- Module nào cần API tương ứng.
- Version được framework hoặc SDK hỗ trợ theo tài liệu của nhà phát hành.

Không nên chỉ nhìn vào một dòng `netty-all` hay `netty-handler`. Hãy xác định toàn bộ artifact `io.netty` hiện diện trong runtime graph và nguồn của chúng.

### Bước 4: Chọn release đích

Chọn release theo các yếu tố: chính sách hỗ trợ và cập nhật bảo mật, phiên bản Java, framework tích hợp, API mà ứng dụng sử dụng, native transport và kết quả kiểm thử. Phiên bản cao hơn có thể chứa sửa lỗi mới nhưng vẫn cần xác nhận khả năng tương thích với các thư viện phụ thuộc.

Không nâng một artifact đơn lẻ chỉ để làm mất cảnh báo xung đột. Hãy chọn một release Netty thống nhất, sau đó để BOM hoặc platform quản lý tất cả artifact được sử dụng.

### Bước 5: Áp dụng alignment ở cấp ứng dụng

Import Netty BOM trong Maven hoặc Gradle platform trong Gradle. Nếu một dependency cụ thể vẫn không tương thích, xem xét nâng phiên bản thư viện cha, thay thế SDK hoặc chọn release Netty khác được cả hai bên hỗ trợ.

### Bước 6: Chỉ exclude khi đã xác định dependency thay thế

Maven có thể loại một dependency bắc cầu bằng `exclusions`; Gradle có `exclude`. Đây là công cụ xử lý một nhánh không mong muốn, không phải cách mặc định để làm dependency tree trông sạch hơn.

Ví dụ Maven:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-network-client</artifactId>
    <version>2.3.0</version>
    <exclusions>
        <exclusion>
            <groupId>io.netty</groupId>
            <artifactId>netty-handler</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

Chỉ áp dụng exclusion nếu ứng dụng hoặc dependency khác cung cấp đúng artifact thay thế với version tương thích. Sau khi exclude, kiểm tra cả compile và runtime graph; nếu module bị loại chứa class mà thư viện cha thực sự cần, ứng dụng có thể chuyển từ lỗi version conflict sang `NoClassDefFoundError`.

### Bước 7: Xác minh lại graph và hành vi

Chạy lại dependency tree sau khi thay đổi. Xác nhận các artifact Netty cùng dòng đã được căn chỉnh, native artifact đúng nền tảng và không còn dependency ngoài dự kiến. Sau đó chạy kiểm thử module, integration test và đóng gói ứng dụng để xác minh classpath cuối cùng.

## 6. Đồng bộ trong dự án nhiều module và thư viện dùng chung

Một dự án có nhiều module Java thường có hai tầng quản lý:

1. **Tầng build chung:** nơi khai báo BOM/platform, version property, dependency constraints và lock state.
2. **Tầng module:** nơi khai báo các artifact thực sự cần cho chức năng của module, không tự quyết định version riêng nếu đã có chính sách chung.

Ví dụ một cấu trúc Gradle:

```text
network-platform/
├── build-logic/
│   └── convention plugin quản lý dependency chung
├── gateway-service/
│   └── dùng netty-codec-http và netty-handler
├── tcp-client/
│   └── dùng netty-transport
├── protocol-library/
│   └── dùng netty-codec
└── integration-tests/
    └── kiểm tra giao tiếp giữa các module
```

Các subproject nên nhận cùng platform từ build logic hoặc cấu hình gốc. Nếu mỗi subproject tự khai báo một BOM khác nhau, một ứng dụng ghép các module đó vẫn có thể gặp graph không nhất quán.

Khi `protocol-library` được publish để ứng dụng khác sử dụng, hãy xác định rõ chiến lược dependency của thư viện. Thư viện nên khai báo những artifact Netty mà API công khai của nó thực sự cần và công bố thông tin version/constraint phù hợp. Ứng dụng cuối cùng cần có quyền kiểm soát alignment với framework và SDK còn lại. Nếu tổ chức muốn mọi ứng dụng dùng cùng một bộ version, hãy publish một BOM hoặc Gradle platform dùng chung và yêu cầu các ứng dụng import nó.

Không cần ép các service độc lập trong những process khác nhau phải dùng cùng một version chỉ vì chúng nằm trong một repository. Điều cần đồng bộ là các artifact cùng tham gia một dependency graph và classloader của một ứng dụng. Các service vẫn cần tuân theo chính sách tương thích và cập nhật chung của tổ chức.

## 7. Một số trường hợp dễ bị bỏ sót

### `netty-all` và các artifact module

Không nên giả định rằng thêm `netty-all` sẽ giải quyết mọi khác biệt dependency. Cách đóng gói artifact tổng hợp có thể khác nhau giữa các dòng/release Netty, và native binary vẫn có thể cần artifact riêng. Tránh trộn một bản `netty-all` đóng gói class với các artifact module có cùng class nếu không hiểu rõ nội dung JAR; class trùng lặp có thể khiến kết quả phụ thuộc thứ tự classpath.

Ưu tiên khai báo các module cần dùng và quản lý chúng qua BOM. Nếu dự án chủ động dùng artifact tổng hợp, hãy kiểm tra nội dung JAR và dependency metadata của đúng release đó.

### Netty native transport và `netty-tcnative`

`netty-transport-native-epoll`, `netty-transport-native-kqueue` và các native transport khác gắn với nền tảng hệ điều hành. Phiên bản artifact cần phù hợp với release Netty, classifier cần khớp OS/CPU và image triển khai cần chứa thư viện native tương thích.

`netty-tcnative` là dự án native liên quan đến TLS, được quản lý như dependency riêng. Không giả định version của `netty-tcnative` phải bằng version của Netty core. Hãy theo dõi ma trận tương thích và hướng dẫn của release tương ứng, rồi kiểm tra TLS thực tế trên môi trường triển khai.

### Shading và classloader

Một số SDK có thể đóng gói hoặc relocate class Netty bên trong JAR riêng. Dependency tree thông thường không luôn thể hiện đầy đủ các class đã được shade. Ứng dụng plugin, container hoặc server có classloader cô lập cũng có thể nạp nhiều bản thư viện trong những phạm vi khác nhau.

Khi dependency tree trông nhất quán nhưng vẫn có lỗi liên kết, kiểm tra nội dung JAR, cấu hình shading, classloader và thứ tự nạp class. Alignment của Maven/Gradle chỉ kiểm soát graph mà build tool biết; nó không tự sửa class đã được đóng gói lại trong một artifact khác.

## 8. Kiểm tra phiên bản Netty lúc chạy

Dependency tree cho biết kết quả giải quyết ở thời điểm build. Có thể bổ sung log phiên bản được Netty nhận diện khi ứng dụng khởi động để hỗ trợ điều tra môi trường runtime:

```java
import io.netty.util.Version;

public final class NettyVersionLogger {

    private NettyVersionLogger() {
    }

    public static void logVersions() {
        Version.identify().forEach((artifact, version) ->
            System.out.printf("Netty artifact %s: %s%n", artifact, version));
    }
}
```

Gọi `logVersions()` ở giai đoạn khởi tạo ứng dụng hoặc trong diagnostic endpoint nội bộ. Kết quả phụ thuộc các metadata phiên bản có mặt trên classpath và classloader đang được dùng. Nếu ứng dụng có nhiều classloader, hãy kiểm tra từ đúng classloader của thành phần gặp lỗi.

Thông tin runtime này bổ sung cho dependency tree; nó không thay thế việc xem dependency graph hoặc kiểm tra artifact đã được đóng gói trong JAR/container.

## 9. Kiểm thử sau khi đồng bộ

Sau mỗi lần thay đổi BOM hoặc version constraint, cần xác minh các lớp hành vi mà ứng dụng đang dùng:

| Phạm vi | Nội dung cần kiểm tra |
|---|---|
| Dependency graph | Các artifact Netty trong runtime graph được căn chỉnh theo release đã chọn |
| Compile | Mã của tất cả module biên dịch với API được quản lý |
| Pipeline và codec | Encoder/decoder, thứ tự handler và xử lý frame hoạt động đúng |
| Transport | Khởi tạo server/client, kết nối, đóng channel và xử lý lỗi hoạt động đúng |
| ByteBuf | Reference counting, release và ownership không phát sinh leak hoặc double release |
| TLS | Handshake, certificate, hostname verification và đóng kết nối hoạt động đúng |
| Native | Native library được nạp trên đúng OS/CPU; fallback NIO hoạt động nếu được hỗ trợ |
| Đóng gói | Runtime classpath trong artifact hoặc container giống với cấu hình đã kiểm tra |

`EmbeddedChannel` hữu ích để kiểm thử handler và codec trong môi trường cô lập. Tuy nhiên, kiểm thử này không xác nhận native transport, socket hệ điều hành hoặc TLS handshake thực tế. Hãy bổ sung integration test khởi tạo server/client thật trên các profile triển khai cần hỗ trợ.

Với Maven, có thể thêm Enforcer `dependencyConvergence` vào CI để phát hiện dependency graph có nhiều version trên các đường dẫn khác nhau. Quy tắc này có thể phát hiện xung đột của cả dependency ngoài Netty, vì vậy cần xử lý các lỗi liên quan một cách có chủ đích.

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.5.0</version>
    <executions>
        <execution>
            <id>check-dependency-convergence</id>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <dependencyConvergence />
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
```

Với Gradle, có thể cân nhắc `failOnVersionConflict()` cho các configuration cần kiểm soát chặt:

```kotlin
configurations.configureEach {
    resolutionStrategy.failOnVersionConflict()
}
```

Rule này áp dụng cho mọi dependency conflict trong configuration, không chỉ Netty; nó có thể làm build thất bại vì xung đột ở thư viện khác. Dùng `dependencyInsight` để xác định nguyên nhân trước khi thay đổi resolution rule hoặc ép version.

Trong CI, hãy chạy kiểm tra trên JDK, OS và kiến trúc CPU tương ứng với môi trường phát hành. Build thành công trên máy phát triển không chứng minh native library sẽ tải được trong container production.

## 10. Tình huống thực hành

Một ứng dụng `gateway-service` dùng `netty-codec-http`. Ứng dụng cũng tích hợp `internal-client`, thư viện này kéo `netty-handler` từ một release cũ hơn. Sau đó, một SDK bên thứ ba đưa `netty-transport` từ release mới hơn vào graph. Ứng dụng khởi động được nhưng khi xử lý một loại request nhất định lại phát sinh `NoSuchMethodError` trong một class Netty.

Hãy xử lý theo quy trình sau:

1. Chạy `mvn dependency:tree -Dverbose -Dincludes=io.netty` hoặc `dependencyInsight` tương ứng để tìm mọi nhánh đưa Netty vào runtime graph.
2. Xác định class và method xuất hiện trong stack trace, artifact chứa class đó và phiên bản mà các dependency liên quan yêu cầu.
3. Kiểm tra release Netty được framework và SDK hỗ trợ; chọn một release thống nhất đáp ứng các yêu cầu tương thích và bảo mật của ứng dụng.
4. Import Netty BOM ở parent POM hoặc dùng Netty platform ở Gradle build chung.
5. Nếu SDK không tương thích với release đã chọn, nâng SDK hoặc thay thế phiên bản SDK; chỉ exclude dependency Netty của SDK khi đã xác minh artifact thay thế đáp ứng đầy đủ yêu cầu.
6. Kiểm tra lại runtime graph, log phiên bản lúc chạy và chạy integration test cho HTTP pipeline, kết nối, TLS cùng transport đang triển khai.

**Câu hỏi tự kiểm tra:**

1. Vì sao một module khai báo Netty trực tiếp đúng version vẫn có thể chạy với một tổ hợp Netty không tương thích?
2. Netty BOM khác gì so với việc khai báo cùng một version thủ công ở từng dependency?
3. Vì sao `enforcedPlatform` hoặc `force` có thể gây tác động ngoài dự kiến khi publish một thư viện dùng chung?
4. Khi nào cần kiểm tra native classifier và classloader bên cạnh dependency tree?
5. `EmbeddedChannel` xác minh được những phần nào của pipeline, và những phần nào cần integration test với socket thật?

## Nguyên tắc áp dụng trong dự án

- Quản lý các artifact Netty trong cùng một ứng dụng bằng một release đã được kiểm thử và một nguồn cấu hình phiên bản chung.
- Dùng Netty BOM trong Maven hoặc Netty platform trong Gradle; không phân tán version riêng ở từng module con.
- Kiểm tra runtime dependency graph sau khi thêm hoặc nâng framework, SDK và thư viện nội bộ.
- Chỉ exclude dependency bắc cầu khi đã xác định rõ artifact thay thế và kiểm thử đầy đủ.
- Kiểm tra native transport theo OS/CPU, quản lý `netty-tcnative` theo ma trận tương thích riêng và giữ đường fallback phù hợp.
- Xác minh classpath trong artifact/container và chạy integration test trên môi trường triển khai mục tiêu.
