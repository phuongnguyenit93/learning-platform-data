# Phân biệt namespace, groupId và tên package Java

Khi xuất bản thư viện JVM lên Maven Central, ba tên thường trông giống nhau nhưng phục vụ ba mục đích khác nhau: **namespace** xác định phạm vi mà nhà xuất bản được quyền sử dụng, **`groupId`** là một phần định danh artifact để Maven/Gradle tìm đúng phiên bản, còn **tên package Java** tổ chức các lớp và xác định tên đầy đủ của kiểu dữ liệu trong mã nguồn. Phân biệt được chúng giúp tránh lỗi bị từ chối khi publish, phụ thuộc không tải được và những thay đổi API không chủ ý.

Sau bài này, người học có thể:

- Giải thích vai trò và quan hệ giữa namespace đã xác minh trên Central Portal, `groupId` trong POM và khai báo `package` trong Java.
- Chọn `groupId` thuộc phạm vi được phép xuất bản, kể cả khi nhóm chứa nhiều thư viện.
- Đọc tọa độ `groupId:artifactId:version`, đường dẫn artifact trên repository và đường dẫn lớp bên trong JAR mà không nhầm lẫn.
- Nhận biết tác động khác nhau khi đổi `groupId`, `artifactId` hoặc package Java.

## 1. Ba lớp định danh và một artifact

| Khái niệm | Được khai báo/quản lý ở đâu? | Trả lời câu hỏi nào? | Ví dụ |
| --- | --- | --- | --- |
| **Namespace** | Đăng ký, xác minh và cấp quyền trong **Sonatype Central Portal** | Nhà xuất bản được phát hành dưới tiền tố định danh nào? | `com.acme` |
| **`groupId`** | Metadata Maven POM; cấu hình publishing của Maven/Gradle | Artifact thuộc nhóm nào trong kho phụ thuộc? | `com.acme.libs` |
| **`artifactId`** | Maven POM; cấu hình publication của Gradle | Thư viện/artifact cụ thể tên gì? | `text-codec` |
| **Java package** | Câu lệnh `package` ở đầu tệp `.java` | Lớp hoặc interface có tên đầy đủ gì? | `com.acme.text.codec` |

Ví dụ xuyên suốt bài: giả sử tổ chức có quyền xuất bản dưới namespace **`com.acme`** trên Maven Central. Tổ chức tạo thư viện mã hóa văn bản với các giá trị:

```text
Namespace đã xác minh : com.acme
groupId               : com.acme.libs
artifactId            : text-codec
version               : 1.4.0
Java package          : com.acme.text.codec
Tên lớp công khai     : com.acme.text.codec.TextCodec
```

Ở đây, `groupId` và package Java không giống hệt nhau. Điều đó **hợp lệ** vì chúng thuộc hai cơ chế định danh độc lập.

```mermaid
flowchart TD
    N["Central Portal: namespace com.acme đã xác minh"] -->|"Cho phép phát hành dưới tiền tố"| G["POM: groupId com.acme.libs"]
    G --> A["Tọa độ: com.acme.libs:text-codec:1.4.0"]
    A --> J["JAR: text-codec-1.4.0.jar"]
    P["Java source: package com.acme.text.codec"] -->|"Lớp được biên dịch và đóng gói"| J
```

**Điểm cần nhớ:** công cụ quản lý phụ thuộc tra cứu artifact bằng tọa độ Maven; trình biên dịch và JVM tham chiếu lớp bằng tên lớp đầy đủ (fully qualified class name). Việc một JAR được tải về từ đâu không quyết định các tên package bên trong JAR đó.

## 2. Namespace: quyền sử dụng một tiền tố khi xuất bản

Trên Maven Central, namespace giúp chứng minh nhà xuất bản có quyền dùng một không gian định danh, nhằm hạn chế việc người khác phát hành thư viện dưới tên của tổ chức không thuộc về họ. Trong hệ sinh thái Maven, tài liệu Sonatype cũng gọi namespace là `groupId` ở cấp đăng ký; khi quản lý nhiều thư viện, có thể hiểu namespace đã xác minh như **tiền tố được cấp quyền** cho các `groupId` cụ thể.

Thông thường, namespace dựa trên tên miền mà tổ chức kiểm soát, viết theo thứ tự đảo ngược:

```text
Tên miền tổ chức quản lý : acme.com
Namespace đề xuất       : com.acme
groupId có thể sử dụng  : com.acme
                          com.acme.libs
                          com.acme.tools.build
```

Để xuất bản bằng Central Portal, tổ chức cần có namespace đã được xác minh và tài khoản/thiết lập publishing có quyền sử dụng namespace đó. Với namespace dựa trên tên miền, Sonatype hỗ trợ xác minh quyền sở hữu bằng bản ghi DNS TXT. Một số namespace dựa trên tài khoản dịch vụ lưu trữ mã nguồn, chẳng hạn `io.github.<ten-tai-khoan>`, có quy trình xác minh riêng; đăng nhập bằng GitHub có thể được cấp sẵn namespace tương ứng khi đủ điều kiện.

Khi kiểm tra `groupId` dự kiến:

- `com.acme` và `com.acme.libs` nằm trong tiền tố `com.acme`.
- `com.other.libs` **không** nằm trong tiền tố `com.acme`.
- `com.acmeother` cũng **không** phải nhóm con của `com.acme`: nhóm con phải tiếp tục bằng dấu chấm, như `com.acme.other`.

Không thể tự nhận quyền xuất bản dưới `org.apache`, `com.google` hay namespace của một tổ chức khác chỉ bằng cách viết giá trị đó trong `pom.xml`. Cấu hình build có thể hợp lệ về cú pháp nhưng bị từ chối tại bước publish vì thiếu quyền namespace.

**Lưu ý về dấu gạch nối:** Sonatype cho phép `groupId` phản ánh chính xác tên miền có dấu `-`, ví dụ `my-domain.com` có thể dẫn đến `com.my-domain`. Dấu `-` này không hợp lệ trong thành phần tên package Java. Vì vậy, khuyến nghị chọn `groupId` gần với quy tắc đặt tên package Java là **quy ước**, không phải yêu cầu hai chuỗi phải hoàn toàn giống nhau.

## 3. `groupId`: phần định danh của thư viện trong hệ thống phụ thuộc

Một artifact Maven thường được gọi bằng bộ ba tọa độ **GAV**:

```text
groupId:artifactId:version
com.acme.libs:text-codec:1.4.0
```

- `groupId` phân nhóm artifact và thường mang tiền tố đảo ngược của tên miền hoặc danh tính dự án.
- `artifactId` phân biệt các sản phẩm trong cùng nhóm, ví dụ `text-codec`, `text-codec-json` hoặc `text-codec-test-utils`.
- `version` phân biệt các lần phát hành của cùng cặp `groupId:artifactId`.

Trong Maven, ba giá trị nằm trong POM. Ví dụ sau minh họa phần tọa độ của một `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.libs</groupId>
    <artifactId>text-codec</artifactId>
    <version>1.4.0</version>
    <packaging>jar</packaging>
</project>
```

Đây chỉ là POM **tối thiểu để nhận diện tọa độ**, chưa phải POM hoàn chỉnh để phát hành lên Maven Central. Một bản phát hành thực tế còn cần metadata bắt buộc như thông tin dự án, giấy phép, nhà phát triển, SCM cùng artifact cần ký và các bước kiểm chứng phát hành theo quy trình publishing.

Với Gradle Kotlin DSL, thông tin tương ứng có thể cấu hình như sau:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.libs"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "text-codec"
        }
    }
}
```

Trong cấu hình này, `group` của Gradle được dùng làm `groupId` của publication, `artifactId` được đặt rõ ràng, và `version` là phiên bản phát hành. Với dự án thực tế, cần kiểm tra **publication và POM sinh ra**, vì `artifactId` của publication không nhất thiết trùng tên thư mục dự án.

Khi lưu artifact theo bố cục Maven repository, `groupId` được chuyển từ dấu chấm thành thư mục; `artifactId` và `version` tạo thành các cấp tiếp theo:

```text
com/acme/libs/
└── text-codec/
    └── 1.4.0/
        ├── text-codec-1.4.0.pom
        └── text-codec-1.4.0.jar
```

Các file bổ sung như chữ ký, checksum, source JAR hoặc Javadoc JAR có thể nằm cùng vị trí. **Đường dẫn repository ở trên được tính từ GAV**, không suy ra từ `package` của Java.

## 4. Package Java: danh tính của lớp và cấu trúc mã nguồn

Package Java được khai báo trực tiếp trong mã:

```java
// src/main/java/com/acme/text/codec/TextCodec.java
package com.acme.text.codec;

import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class TextCodec {
    private TextCodec() {}

    public static String encode(String input) {
        return Base64.getEncoder().encodeToString(input.getBytes(StandardCharsets.UTF_8));
    }
}
```

Một ứng dụng dùng thư viện có thể tham chiếu lớp bằng:

```java
import com.acme.text.codec.TextCodec;

class Demo {
    public static void main(String[] args) {
        System.out.println(TextCodec.encode("  hello  "));
    }
}
```

Tên đầy đủ của lớp là `com.acme.text.codec.TextCodec`, gồm **package + tên lớp**. Bên trong JAR, lớp được đóng gói tại đường dẫn tương ứng:

```text
text-codec-1.4.0.jar
└── com/
    └── acme/
        └── text/
            └── codec/
                └── TextCodec.class
```

Một thư viện có thể chứa **nhiều package**, ví dụ `com.acme.text.codec`, `com.acme.text.codec.json` và `com.acme.text.internal`. Ngược lại, một package cũng có thể xuất hiện trong nhiều JAR, nhưng điều này thường gây khó khăn về classpath hoặc xung đột *split package* khi dùng Java Platform Module System (JPMS).

Maven/Gradle không bắt buộc tên package phải bằng `groupId`. Nên chọn package có tiền tố phù hợp với quyền kiểm soát của dự án và duy trì tính nhất quán, nhưng không nên sửa package chỉ để làm cho nó khớp từng ký tự với đường dẫn Maven Central. Ngoài ra, thành phần package Java phải là định danh Java hợp lệ: ví dụ `textcodec` và `text_codec` hợp lệ, còn `text-codec` thì không.

## 5. Một thư viện, hai cách sử dụng tên

Giả sử artifact đã được xuất bản với tọa độ `com.acme.libs:text-codec:1.4.0`. Người dùng Maven thêm dependency:

```xml
<dependency>
    <groupId>com.acme.libs</groupId>
    <artifactId>text-codec</artifactId>
    <version>1.4.0</version>
</dependency>
```

Trong Gradle Kotlin DSL, dependency tương đương là:

```kotlin
dependencies {
    implementation("com.acme.libs:text-codec:1.4.0")
}
```

Sau khi build tool tải đúng JAR, mã Java mới sử dụng tên package:

```java
import com.acme.text.codec.TextCodec;
```

Hai bước giải quyết hai câu hỏi:

1. **Dependency resolution:** `com.acme.libs:text-codec:1.4.0` cho công cụ build biết tải artifact nào.
2. **Code compilation:** `com.acme.text.codec.TextCodec` cho trình biên dịch biết dùng kiểu Java nào trong các artifact có trên classpath/module path.

Nếu khai báo dependency `com.acme.text.codec:text-codec:1.4.0` chỉ vì nhìn thấy package `com.acme.text.codec`, Maven sẽ tìm sang **tọa độ khác** và có thể báo không tìm thấy artifact. Nếu dependency đúng nhưng import `com.acme.libs.TextCodec`, trình biên dịch cũng có thể báo không tìm thấy lớp vì lớp không mang tên đầy đủ đó.

## 6. Những thay đổi nào ảnh hưởng đến người sử dụng?

| Thay đổi | Build tool nhìn thấy | Mã Java của người dùng nhìn thấy | Hệ quả cần xử lý |
| --- | --- | --- | --- |
| Đổi `groupId` từ `com.acme.libs` sang `com.acme.codec` | **Tọa độ artifact mới**, dù JAR có thể chứa cùng lớp | Import có thể giữ nguyên | Người dùng phải sửa dependency hoặc dùng cơ chế chuyển tiếp/phối hợp migration |
| Đổi `artifactId` từ `text-codec` sang `codec-core` | **Tọa độ artifact mới** | Import có thể giữ nguyên | Cập nhật dependency ở phía người dùng |
| Đổi `version` từ `1.4.0` sang `1.5.0` | Một bản phát hành khác của cùng thư viện | Import có thể giữ nguyên nếu API còn tương thích | Cập nhật phiên bản và kiểm thử tương thích |
| Đổi package từ `com.acme.text.codec` sang `com.acme.codec` | GAV có thể **không đổi** | **Tên lớp đầy đủ thay đổi** | Sửa import, API công khai, reflection và các tham chiếu chuỗi liên quan |
| Đổi namespace đã đăng ký hoặc chuyển sang tổ chức khác | Quyền publish cần được xác minh/điều chỉnh | Không tự động đổi tên lớp | Rà soát quyền với namespace cho mọi `groupId` dự định sử dụng |

Việc giữ nguyên GAV **không** bảo đảm tương thích mã nguồn; việc giữ nguyên tên package **không** bảo đảm người dùng sẽ tải được artifact nếu tọa độ Maven thay đổi. Vì vậy, khi thiết kế thư viện công khai, nên xem cả GAV và API Java là những hợp đồng có thể ảnh hưởng người dùng.

## 7. Tình huống dễ nhầm và cách xử lý

**Tình huống A — Có quyền `com.acme`, muốn xuất bản `com.acme.tools.cli`.** Đây là `groupId` nằm dưới namespace gốc; cần bảo đảm tài khoản/cấu hình publish có quyền tương ứng. Không cần tạo package Java mang chính xác tên `com.acme.tools.cli` nếu mã đã được tổ chức hợp lý theo cách khác.

**Tình huống B — Có quyền `com.acme`, muốn publish `com.acmeother.tool`.** Tên này không nằm dưới `com.acme.` và không được quyền từ namespace gốc `com.acme` bảo đảm. Phải chọn `groupId` phù hợp hoặc xác minh namespace riêng hợp lệ.

**Tình huống C — Namespace có dấu gạch nối, ví dụ `com.my-domain`.** Có thể dùng `com.my-domain.libs` làm `groupId` nếu đó là namespace đã được cấp quyền. Không dùng `package com.my-domain.libs;` trong Java vì cú pháp không hợp lệ. Chọn package Java hợp lệ, chẳng hạn `com.mydomain.libs`, và giữ ánh xạ hai tên rõ ràng trong tài liệu.

**Tình huống D — Chuyển một thư viện từ kho nội bộ sang Maven Central.** Trước hết xác định namespace tổ chức được quyền xuất bản; sau đó chọn GAV ổn định, kiểm tra tên package Java để tránh xung đột. Không giả định việc từng dùng một `groupId` trong repository nội bộ đồng nghĩa với quyền xuất bản tên đó lên Central.

## 8. Quy trình kiểm tra trước khi publish

1. **Xác nhận namespace:** namespace đã được xác minh trên Central Portal và tài khoản hoặc CI có quyền publish qua namespace này.
2. **Đối chiếu GAV:** `groupId` bằng namespace hoặc là nhóm con hợp lệ; `artifactId` mô tả đúng artifact; `version` là phiên bản định phát hành.
3. **Kiểm tra POM thực tế:** với Maven, dùng `mvn help:effective-pom` hoặc `mvn help:evaluate -Dexpression=project.groupId -q -DforceStdout` để xem `groupId` sau kế thừa; với Gradle, kiểm tra file POM tạo bởi tác vụ `generatePomFileForMavenJavaPublication` (nếu publication tên `mavenJava`).
4. **Kiểm tra nội dung JAR:** chạy `jar tf text-codec-1.4.0.jar`, xác định lớp công khai nằm ở package mong muốn; kiểm tra import từ một dự án dùng thử.
5. **Kiểm tra khi tích hợp:** trong dự án tiêu thụ, thử khai báo đúng dependency GAV và import đúng lớp Java. Hai kết quả kiểm tra trả lời hai vấn đề khác nhau.
6. **Hoàn thiện phát hành:** chuẩn bị metadata POM, source/Javadoc artifact, chữ ký và cấu hình CI/CD theo yêu cầu publish Maven Central; thực hiện bước kiểm chứng bản phát hành trước khi công bố.

### Tài liệu tham khảo chính thức

- [Sonatype Central — Register a Namespace](https://central.sonatype.org/register/namespace/): phạm vi namespace, xác minh quyền và ngoại lệ tên miền có dấu gạch nối.
- [Apache Maven — Naming Conventions of Maven Coordinates](https://maven.apache.org/guides/mini/guide-naming-conventions.html): quy ước đặt `groupId`, `artifactId` và `version`.
- [Apache Maven — Getting Started Guide](https://maven.apache.org/guides/getting-started/): ý nghĩa các phần tử POM và khai báo dependency.
- [Apache Maven — Maven Artifacts](https://maven.apache.org/repositories/artifacts.html): cách xác định tọa độ artifact từ POM hiệu lực.
- [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/): metadata POM, source/Javadoc JAR, checksum và chữ ký của bản phát hành.
