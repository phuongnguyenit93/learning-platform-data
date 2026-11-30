# Java runtime, custom runtime và đóng gói function trên Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học thực hành xây dựng và vận hành ứng dụng trên Alibaba Cloud: quản trị tài khoản và RAM, VPC/ECS/OSS, cơ sở dữ liệu, container, serverless, tích hợp sự kiện, bảo mật, giám sát và kiểm soát chi phí. Bài thuộc chương **Serverless và nền tảng ứng dụng** này hướng dẫn cách đóng gói và triển khai mã **Java** lên **Alibaba Cloud Function Compute (FC)** mà không nhầm lẫn giữa **built-in Java runtime**, **custom runtime** và **custom container**.

Một nền tảng học tập cần hai chức năng khác nhau:

- Khi file bài nộp được upload lên OSS, một **event function Java** đọc metadata, xác minh thông tin và ghi trạng thái xử lý. Workload này phù hợp **built-in Java runtime**, không phải duy trì HTTP server.
- Một API Spring Boot trả trạng thái hồ sơ học viên và cung cấp endpoint nội bộ cho frontend. Workload này phù hợp **web function + custom runtime** hoặc **custom container**, vì Spring Boot là một HTTP server có vòng đời và phụ thuộc riêng.

**Nguyên tắc cốt lõi:** chọn **kiểu function** trước (Event, Web, Task…), chọn **runtime environment** tiếp theo, rồi mới quyết định **định dạng artifact** (JAR, ZIP, layer hoặc container image). Đừng lấy một Spring Boot executable JAR rồi kỳ vọng built-in Java event handler tự hiểu cách chạy ứng dụng HTTP, hoặc đưa một JAR chứa `StreamRequestHandler` vào custom runtime mà không khởi chạy HTTP server.

> **Phạm vi phiên bản:** theo tài liệu Function Compute cập nhật năm 2026, **built-in Java runtime được liệt kê cho Java 8 và Java 11 (Linux x86_64)**. Nếu dự án cần **Java 17/21** hoặc các phiên bản JDK khác không có trong danh sách built-in của Region đang dùng, cần chọn **custom runtime có JRE/JDK tương thích được cung cấp qua code package/layer**, hoặc **custom container**. Không mặc định Spring Boot 3 (yêu cầu Java 17+) chạy được với built-in Java 11.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả ba lớp **function type → runtime → code artifact** trên Function Compute 3.0.
2. Nêu khi nào dùng **built-in Java 8/11**, **custom runtime chạy HTTP** hoặc **custom container image**.
3. Viết handler Java theo `StreamRequestHandler` hoặc `PojoRequestHandler<I,O>`; cấu hình đúng `package.Class::method`.
4. Build **Maven JAR có dependencies** và triển khai built-in event function bằng JAR/ZIP; phân biệt regular JAR, shaded JAR và Spring Boot executable JAR.
5. Cấu hình **custom runtime startup command**, `/code/bootstrap`, `/code`, port **9000** và HTTP listener `0.0.0.0`.
6. Đóng gói Spring Boot Web Function bằng **ZIP + runtime phù hợp**, hoặc **Dockerfile + ACR + custom container**.
7. Sử dụng **layers** để tái sử dụng dependencies/JRE, biết cách xử lý `CLASSPATH` trong custom runtime.
8. Kiểm soát IAM/RAM execution role, env vars, secrets, kết nối VPC/OSS/RDS và file tạm.
9. Phân tích **cold start**, instance reuse, concurrency, timeout, memory/CPU, monitoring và chi phí.
10. Kiểm thử package bằng lệnh build/list nội dung, test function và HTTP endpoints; xử lý lỗi handler, classpath, port và quyền truy cập.
11. Đề xuất pipeline build/release có version, kiểm tra bảo mật dependencies, rollback và cleanup tài nguyên lab.

## 2. Ba lớp quyết định khi triển khai Java serverless

### 2.1. Function type: chức năng được gọi như thế nào?

Theo tài liệu **Function Compute 3.0** hiện hành, FC cung cấp nhiều function types. Những loại quan trọng với Java:

| Function type | Mô hình invocation | Kịch bản Java | Runtime đề xuất theo FC |
| --- | --- | --- | --- |
| **Event Function** | Sự kiện OSS, MQ, SLS hoặc event payload | Quét metadata sau upload, xử lý JSON, tác vụ ngắn | **Built-in Runtime** |
| **Web Function** | HTTP request/response | API Spring Boot, BFF, website, dịch vụ REST | **Custom Runtime** |
| **Task Function** | Tác vụ bất đồng bộ có quản lý trạng thái giai đoạn theo dịch vụ | Xử lý media, ETL, scheduled/long-running tasks theo hỗ trợ | **Built-in Runtime** |
| **GPU Function** | Yêu cầu tính toán GPU | Model inference trong container | **Custom Container** |
| **Sandbox Function** | Môi trường tương tác giữ session | Code execution/browser automation theo môi trường được phép | **Custom Container** |

**Function type** và **runtime** không phải cùng một khái niệm. Ví dụ, Web Function có thể chạy ứng dụng Java trên custom runtime hoặc custom container; Event Function built-in Java chạy handler từ một JAR, không nhất thiết có HTTP listener.

### 2.2. Runtime environment: ai chịu trách nhiệm chạy chương trình?

~~~mermaid
flowchart TB
  FC["Function Compute 3.0"]
  FC --> BI["Built-in Java Runtime"]
  FC --> CU["Custom Runtime"]
  FC --> CC["Custom Container"]
  BI --> HAND["JAR/ZIP: fc-java-core handler\nFC cung cấp JVM Java 8/11"]
  CU --> HTTP["ZIP: HTTP server + startup\nJava/JRE từ môi trường hoặc layer/code"]
  CC --> IMG["ACR image: OS/JRE + ứng dụng\nENTRYPOINT/CMD và HTTP listener"]
  HAND --> EVT["Event/Task processing"]
  HTTP --> WEB["Spring Boot Web API"]
  IMG --> WEB
~~~

| Đặc điểm | Built-in Java | Custom Runtime | Custom Container |
| --- | --- | --- | --- |
| Cách khởi chạy | FC gọi **handler** Java | FC khởi chạy **HTTP server** từ startup command/bootstrap | FC chạy **container image** với entrypoint/command |
| Runtime JVM | FC cung cấp **Java 8/11** theo danh sách hỗ trợ 2026 | Phải bảo đảm Java mong muốn **thực sự tồn tại** | Tự xác định JRE/JDK trong image |
| Artifact | JAR/ZIP chứa class và dependencies | ZIP có server artifact và file/runtime khởi động | OCI/Docker image trong **Alibaba Cloud Container Registry (ACR)** |
| Cần `fc-java-core`? | **Có** cho handler Java | Không bắt buộc cho Spring Boot HTTP server | Không bắt buộc cho HTTP server |
| Cần listener port? | Không cho event handler thường | **Có** | **Có** |
| Cách điều khiển startup | Handler `package.Class::method` | `customRuntimeConfig.command/args` hoặc `/code/bootstrap` | Dockerfile `ENTRYPOINT/CMD` hoặc FC startup config |
| Kích thước/tốc độ khởi động | Gọn nếu code nhẹ | Có thể lớn hơn, khởi động JVM/web framework | Có thêm image pull; tối ưu image/layers |
| Dùng Java 17+ | **Không giả định hỗ trợ** | Có, nếu tự cung cấp JVM tương thích | Có, nếu chọn base image phù hợp |
| Độ kiểm soát môi trường | Thấp hơn, đơn giản | Trung bình | Cao nhất; phải bảo trì image/OS |

**Nhầm lẫn hay gặp:** “custom runtime” không đồng nghĩa “custom container”. **Custom runtime** dùng **code package**, còn **custom container** dùng **image từ ACR**. Cả hai cần một HTTP server tương thích giao thức gọi của FC khi phục vụ Web Function.

### 2.3. Cold start và tái sử dụng instance

Khi không có môi trường thực thi sẵn, FC phải chuẩn bị sandbox, tải artifact/image, khởi tạo JVM và framework trước invocation đầu tiên. Đây là **cold start**. Các lần gọi sau có thể dùng lại instance **warm**, nhưng không có cam kết mỗi invocation dùng đúng instance trước đó.

- **Static variables, connection pool, JIT cache** có thể tồn tại giữa các lần gọi trong một instance, giúp giảm chi phí init.
- Trạng thái trong **RAM hoặc local filesystem** của instance **không phải storage bền vững** và không được dùng làm nguồn dữ liệu nghiệp vụ duy nhất.
- FC có thể đóng băng/thu hồi instance sau invocation; **background threads** không được bảo đảm tiếp tục chạy khi response đã trả.
- Java/Spring Boot thường có cold start lớn hơn một handler nhẹ; phải đo `init duration`, `execution duration` và p95/p99 latency.

## 3. Built-in Java runtime: cấu hình và handler contract

### 3.1. Phiên bản và giới hạn

Theo trang **Java Runtime** của Alibaba Cloud (cập nhật **04/06/2026**), built-in Java hỗ trợ:

| Java version | Hệ điều hành | Architecture | Ghi chú |
| --- | --- | --- | --- |
| **Java 8** | Linux | x86_64 | Dành cho mã legacy tương thích, cần xem kế hoạch nâng cấp và security |
| **Java 11** | Linux | x86_64 | Lựa chọn built-in hiện hành cho mã handler tương thích Java 11 |

**Không suy ra Java 17/21 là built-in vì laptop có JDK mới.** Build Java 17 rồi chạy built-in Java 11 có thể lỗi `UnsupportedClassVersionError`. Dù cùng mã nguồn, phải chọn đúng **`--release 11`** hoặc compile target tương thích.

Built-in Java không có trình biên dịch tại môi trường chạy. Bạn phải **biên dịch và upload artifact sẵn**; Java code không được chỉnh và compile trực tiếp bằng Console như một số ngôn ngữ script.

### 3.2. Handler name và các interface

Handler phải có dạng:

~~~text
<package>.<ClassName>::<methodName>

Ví dụ:
com.learning.fc.SubmissionHandler::handleRequest
~~~

Các interface do `com.aliyun.fc.runtime:fc-java-core` cung cấp:

| Interface | Input/Output | Khi sử dụng |
| --- | --- | --- |
| `StreamRequestHandler` | `InputStream` và `OutputStream` | Cần đọc bytes event, payload không cố định hoặc tự parse |
| `PojoRequestHandler<I, O>` | Java POJO được map từ JSON | Dữ liệu có schema rõ và được serial hóa thành/ra JSON |

Handler nhận thêm `com.aliyun.fc.runtime.Context`, có thông tin invocation/runtime và credentials tạm thời theo execution role. **Đừng đưa credentials vào output hoặc logs**; SDK có cơ chế lấy credentials từ runtime/role khi dùng dịch vụ khác.

**Một handler Java không bắt buộc có `public static void main(String[] args)`.** FC gọi phương thức đã cấu hình, khác với chạy Spring Boot bằng `java -jar`.

### 3.3. Ví dụ `StreamRequestHandler` cho event bài nộp

Ví dụ xử lý payload event nhỏ. Để minh họa contract mà không phụ thuộc Jackson, handler giới hạn input **64 KiB**, nhận bytes và trả kết quả JSON đơn giản. Trong ứng dụng thật, phải parse event OSS/SMQ theo schema được chọn và lấy object qua SDK:

~~~java
package com.learning.fc;

import com.aliyun.fc.runtime.Context;
import com.aliyun.fc.runtime.StreamRequestHandler;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

public class SubmissionHandler implements StreamRequestHandler {
    private static final int MAX_BYTES = 64 * 1024;

    @Override
    public void handleRequest(
            InputStream input,
            OutputStream output,
            Context context
    ) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        byte[] block = new byte[4096];
        int n;
        int total = 0;
        while ((n = input.read(block)) != -1) {
            total += n;
            if (total > MAX_BYTES) {
                throw new IOException("Event payload exceeds lab limit");
            }
            buffer.write(block, 0, n);
        }

        // Lab chỉ xác minh nhận event; KHÔNG khẳng định file đã được scan.
        String response = "{\"ok\":true,\"eventBytes\":" + total + "}";
        output.write(response.getBytes(StandardCharsets.UTF_8));
        output.flush();
    }
}
~~~

**Giải thích:**

- `InputStream` chứa payload của invocation, **không tự động là toàn bộ bytes của OSS object**.
- `MAX_BYTES` là giới hạn **do ví dụ đặt ra**, không phải quota chính thức FC; cần dùng quota dịch vụ theo loại invocation và mô hình upload thật.
- Nếu định chuyển một object nhiều MB, nên chỉ đưa **bucket/key/version** trong event, đọc object ở storage bằng streaming với hạn mức và deadline.
- Trong production, không chỉ trả `ok:true` sau khi đếm byte; phải validate schema, chống duplicate, xử lý lỗi và chỉ xác nhận thành công khi state bền vững được commit.

### 3.4. Ví dụ `PojoRequestHandler` với JSON có schema

~~~java
package com.learning.fc;

import com.aliyun.fc.runtime.Context;
import com.aliyun.fc.runtime.PojoRequestHandler;

public class GreetingHandler
        implements PojoRequestHandler<GreetingHandler.Request,
                                      GreetingHandler.Response> {

    public static class Request {
        private String name;

        public Request() {}
        public String getName() { return name; }
        public void setName(String name) { this.name = name; }
    }

    public static class Response {
        private String message;

        public Response() {}
        public Response(String message) { this.message = message; }
        public String getMessage() { return message; }
        public void setMessage(String message) { this.message = message; }
    }

    @Override
    public Response handleRequest(Request request, Context context) {
        String name = request == null || request.getName() == null
                ? "visitor" : request.getName();
        return new Response("Xin chào, " + name);
    }
}
~~~

Event JSON thử:

~~~json
{"name":"Alibaba Cloud"}
~~~

Handler của class trên: `com.learning.fc.GreetingHandler::handleRequest`. POJO phải có constructor và getters/setters phù hợp serializer mà runtime hỗ trợ. Đối với dữ liệu không cố định hoặc event rất lớn, dùng stream handler với parser thích hợp.

## 4. Đóng gói Java built-in runtime với Maven

### 4.1. Cấu trúc project

~~~text
learning-fc-handler/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── learning/
                    └── fc/
                        ├── SubmissionHandler.java
                        └── GreetingHandler.java
~~~

Bạn không phải triển khai cả hai handler trong một function. Có thể đóng gói chung artifact, rồi tạo những function riêng trỏ đến handler tương ứng; mỗi function có IAM, memory, timeout và event trigger riêng.

### 4.2. `pom.xml` tối thiểu dùng Maven Shade

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>
    <groupId>com.learning</groupId>
    <artifactId>learning-fc-handler</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>11</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.aliyun.fc.runtime</groupId>
            <artifactId>fc-java-core</artifactId>
            <version>1.4.1</version>
        </dependency>
        <!-- Tuỳ chọn khi xử lý event classes tích hợp:
             com.aliyun.fc.runtime:fc-java-event:1.2.0
             Kiểm tra artifact/version hiện hành trước khi thêm. -->
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.2.1</version>
                <executions>
                    <execution>
                        <phase>package</phase>
                        <goals>
                            <goal>shade</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`fc-java-core:1.4.1` và cách dùng **maven-shade-plugin** là các giá trị tài liệu FC nêu ở bản cập nhật năm 2026; khi sản xuất nên kiểm tra security advisories và dùng phiên bản được dự án phê duyệt.

**Vì sao Shade?** Một regular JAR mặc định chủ yếu chứa **class dự án**; những thư viện không có trong runtime có thể vắng mặt, gây `NoClassDefFoundError`. **Shaded/fat JAR** gom phần mã và dependencies cần thiết vào một artifact để built-in Java FC tìm được chúng trong classpath. Với project có signed JARs, service loader, resource duplicate hoặc native library, cần cấu hình merge/filter riêng, không chỉ thêm Shade rồi giả định mọi framework hoạt động.

### 4.3. Build, kiểm tra artifact và kết nối Handler

Trong thư mục project **do người học tạo tại máy phát triển/CI**:

~~~bash
java -version
mvn -version

# Dùng toolchain JDK phù hợp --release 11.
mvn clean verify

# Xem class handler và dependencies có nằm trong artifact không.
jar tf target/learning-fc-handler-1.0.0.jar | grep 'com/learning/fc/'
jar tf target/learning-fc-handler-1.0.0.jar | grep 'com/aliyun/fc/runtime/'

# Kiểm tra tên class thực tế ở package.
jar tf target/learning-fc-handler-1.0.0.jar | grep 'SubmissionHandler.class'
~~~

**Lưu ý:** lệnh build là hướng dẫn thực hành, **không có xác nhận đã chạy** trong bài này. Maven cần truy cập repository và JDK được cài đúng. Với Java 11, chọn FC built-in Java 11 và Handler chính xác:

~~~text
Code package: target/learning-fc-handler-1.0.0.jar
Runtime: Java 11
Handler: com.learning.fc.SubmissionHandler::handleRequest
Payload thử: {"source":"manual-test","objectKey":"source/test.txt"}
~~~

### 4.4. Upload JAR/ZIP và test invocation

Trong **Function Compute Console (FC 3.0)**:

1. Tạo **Event Function** và chọn **Built-in Runtimes → Java 11**, nếu còn được hỗ trợ ở Region/tài khoản.
2. Chọn **Upload ZIP/JAR** hoặc upload code package lên OSS rồi chọn OSS object theo khả năng Console.
3. Chọn JAR được build, nhập Handler `com.learning.fc.SubmissionHandler::handleRequest`.
4. Cấu hình memory, timeout, execution role, network và logging; chỉ cấp quyền OSS nếu handler thực sự đọc object.
5. Mở **Test/Invoke**, gửi JSON nhỏ, xem kết quả `{"ok":true,"eventBytes":...}` và function logs.
6. Gắn trigger OSS/SMQ/SLS theo bài nghiệp vụ; kiểm tra **event shape thật** chứ không xem một test JSON thủ công là bằng chứng trigger hoạt động.
7. Tạo version/alias phù hợp trước khi chuyển traffic production và có phương án rollback.

Function Compute **không** tự chạy `mvn package` hay compile các file `.java` được upload. Với **Serverless Devs**, cấu hình template đúng có thể tự build Maven trong pipeline trước khi deploy; đừng suy ra mọi lệnh `s deploy` luôn build nếu template/build hook khác nhau.

## 5. Hiểu đúng JAR, ZIP, layer và Spring Boot executable JAR

### 5.1. Bốn dạng package dễ nhầm

| Artifact | Nội dung điển hình | Cách triển khai đúng |
| --- | --- | --- |
| **Regular JAR** | Class code, `META-INF/MANIFEST.MF`, không gom đầy đủ third-party deps | Chỉ phù hợp nếu classpath/runtime cung cấp đủ deps |
| **Shaded/fat JAR (Maven Shade)** | Class handler + dependencies trong classpath | Built-in Java event function, Handler `Class::method` |
| **Spring Boot executable JAR** | `BOOT-INF/classes`, `BOOT-INF/lib` và launcher | `java -jar app.jar` dưới **custom runtime/custom container** |
| **ZIP package** | Các file code, thư viện, startup script và có thể JRE | Built-in theo cấu trúc được FC hỗ trợ; custom runtime có `bootstrap` hoặc startup config |
| **Layer ZIP** | Phụ thuộc dùng chung/Java runtime dưới `/opt` | Tham chiếu layer và thiết lập classpath/runtime chính xác |
| **Container image** | Base OS/JRE + app + config/entrypoint | Push lên **ACR**, tạo Custom Container Function |

**Không nhầm “fat JAR” và “Spring Boot executable JAR”.** Cả hai đều có thể chứa dependencies, nhưng **cấu trúc classloader và điểm khởi chạy khác nhau**. Với built-in Java handler, hãy làm theo packaging contract của FC; với Spring Boot server, dùng Boot plugin để build executable JAR và chạy bằng Java command.

### 5.2. Layers cho dependencies và vấn đề classpath

Function Compute **layers** chứa các thư viện hoặc runtime dùng chung. Theo tài liệu FC, layer được trích vào `/opt`. Với built-in Java, convention:

~~~text
my-java-layer.zip
└── java/
    └── lib/
        ├── commons-lang3.jar
        └── jackson-databind.jar

Runtime sẽ thấy:
/opt/java/lib/commons-lang3.jar
/opt/java/lib/jackson-databind.jar
~~~

Built-in Java tự tìm dependencies ở vị trí chuẩn theo tài liệu. **Custom runtime thì khác:** FC **không tự thêm** đường dẫn layer vào Java classpath. Nếu dùng Java libraries từ layer, cần thêm:

~~~bash
# Ví dụ startup khi chạy bằng classpath, không dùng -jar.
java -cp "/code/classes:/code/app.jar:/opt/java/lib/*" \
  com.learning.CustomServer
~~~

**Không dùng `-jar` và `-cp` cùng lúc rồi hy vọng thư viện từ layer được nạp:** khi dùng `java -jar`, Java launcher bỏ qua thiết lập classpath phía dòng lệnh. Nếu Spring Boot executable JAR dùng custom runtime, hãy đóng gói dependencies đúng kiểu Boot, hoặc thiết kế một launcher/classpath riêng được kiểm chứng.

### 5.3. Quy tắc khi tự đóng gói

- Dùng JDK compile/target phù hợp runtime **Java 11** hoặc JVM được bundle.
- Nếu có **JNI/native libraries**, build đúng **Linux x86_64**, libc/architecture và hệ điều hành được hỗ trợ; đừng đưa binary Mac/Windows vào ZIP rồi deploy.
- Không commit AccessKey/private certificates vào JAR/ZIP/layer/image. Secrets phải đến từ **RAM role, KMS/Secrets Manager và config**.
- Quét dependencies và image theo CVE, pin phiên bản; không dựa vào `latest` cho production.
- Chọn artifact size theo giới hạn upload/OSS/image của FC; package lớn có thể tăng cold start.
- Kiểm tra nội dung sau build bằng `jar tf`, `unzip -l`, `docker inspect` hoặc công cụ tương ứng.
- Code package có thể được tái sử dụng khi execution environment còn warm; **không ghi state quan trọng duy nhất vào thư mục code/local disk**.

## 6. Custom Runtime: chạy HTTP server Java/Spring Boot

**Custom runtime** của Function Compute là môi trường chạy tùy biến dùng **code package**. Với **Web Function**, FC **khởi động một HTTP server của ứng dụng** trong lúc cold start, sau đó chuyển request đến server đó. Đây là lựa chọn khi muốn giữ một ứng dụng Spring Boot gần với cách triển khai truyền thống nhưng không muốn tự xây image Docker.

### 6.1. HTTP server contract

Theo tài liệu **Custom Runtime Principles**:

| Yêu cầu | Giá trị/diễn giải | Triệu chứng khi vi phạm |
| --- | --- | --- |
| Thư mục code | `/code` | Startup command không tìm thấy JAR/bootstrap |
| Startup | `customRuntimeConfig.command/args`; nếu không đặt thì dùng `/code/bootstrap` | Không khởi động được ứng dụng |
| Bind address | **`0.0.0.0`** hoặc `*`, **không chỉ `127.0.0.1`** | `FunctionNotStarted`, connection refused |
| Listening port | Phải khớp **CAPort**, mặc định **9000** | FC health ping thất bại |
| Startup readiness | Server phải sẵn sàng trong khoảng **120 giây** theo tài liệu cơ chế custom runtime | Timeout khi JVM/Spring Boot khởi động quá lâu |
| HTTP connection | Hỗ trợ **keep-alive** và timeout phù hợp request dài | Connection bị đóng sớm |
| Runtime binaries | JVM đúng version/architecture/OS **thực sự tồn tại** | `java: not found`, binary không chạy, class version lỗi |
| Dependencies | Boot JAR/layer/classpath chính xác | `ClassNotFoundException` khi startup |

Không gán sẵn tính năng Java 17 cho mọi custom runtime: bản custom runtime dựa trên một Debian image cụ thể có thể **không cài JRE mong muốn**. Nếu muốn chạy Spring Boot 3/Java 17, **đưa Java 17 Linux x86_64 JRE vào ZIP/layer theo hỗ trợ**, hoặc dùng **custom container** để kiểm soát chính xác JVM.

### 6.2. Ứng dụng Spring Boot Web ví dụ

Giả sử dùng **Spring Boot 3.x với Java 17**, generate project `jar` bằng Spring Initializr trong môi trường đã kiểm tra phiên bản Spring Boot được hỗ trợ và cập nhật bản vá bảo mật.

~~~text
learning-web/
├── pom.xml
├── src/
│   └── main/
│       ├── java/
│       │   └── com/
│       │       └── learning/
│       │           └── web/
│       │               └── LearningWebApplication.java
│       └── resources/
│           └── application.properties
└── target/
    └── learning-web-1.0.0.jar    # Sau khi build
~~~

`LearningWebApplication.java`:

~~~java
package com.learning.web;

import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class LearningWebApplication {
    public static void main(String[] args) {
        SpringApplication.run(LearningWebApplication.class, args);
    }
}

@RestController
class StatusController {
    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/greet")
    public Map<String, String> greet(
            @RequestParam(defaultValue = "student") String name) {
        return Map.of("message", "Xin chào, " + name);
    }
}
~~~

Cấu hình `src/main/resources/application.properties`:

~~~properties
# Khớp đúng port Function Compute Web Function.
server.port=9000

# Quan trọng: FC phải kết nối được HTTP server bên trong container.
server.address=0.0.0.0

# Đối với production: bổ sung error handling, metrics, auth và config riêng.
~~~

Phần cần có trong `pom.xml` (giả sử file đã dùng Spring Boot parent/plugin management từ Initializr):

~~~xml
<properties>
    <java.version>17</java.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>

<build>
    <finalName>learning-web-1.0.0</finalName>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

Đoạn XML này là **mảnh cấu hình** thêm vào POM do Initializr tạo, **không phải file POM hoàn chỉnh**; dependency versions do Spring Boot parent/BOM đã chọn quản lý. Không trộn plugin Shade của handler vào project Boot mà chưa kiểm chứng cấu trúc launcher.

Build và thử trên máy phát triển có Java 17:

~~~bash
java -version
mvn -version
mvn clean verify

# Khởi chạy local (một terminal riêng):
java -jar target/learning-web-1.0.0.jar

# Terminal khác:
curl -i http://127.0.0.1:9000/health
curl -i 'http://127.0.0.1:9000/greet?name=FC'
~~~

Khi chạy local có thể gọi bằng `127.0.0.1`, nhưng **Java server phải bind `0.0.0.0`** khi được FC truy cập trong môi trường sandbox. URL `/health` nên trả `200`, `/greet?name=FC` trả JSON.

### 6.3. Đóng gói ZIP cho custom runtime có Java 17

Giả sử môi trường Custom Runtime đã chọn **không đi kèm JRE17**. Cấu trúc ZIP minh họa:

~~~text
function.zip
├── bootstrap              # Có quyền thực thi Linux
├── app.jar                # Spring Boot executable JAR
└── jre/                   # Runtime Java 17 Linux x86_64, đã kiểm tra binary
    ├── bin/java
    └── lib/...
~~~

`bootstrap`, đặt ở **root của ZIP**:

~~~bash
#!/bin/sh
set -eu
cd /code

# Java 17 runtime phải được package đầy đủ và tương thích với OS/CPU.
exec /code/jre/bin/java \
  -XX:MaxRAMPercentage=70.0 \
  -jar /code/app.jar \
  --server.address=0.0.0.0 \
  --server.port=9000
~~~

Build package (trên Linux x86_64 hoặc môi trường có cơ chế giữ execute bit):

~~~bash
# Sau khi build Spring Boot, copy đúng artifact và Java runtime tương thích.
mkdir -p package/jre
cp target/learning-web-1.0.0.jar package/app.jar

# Copy JRE Linux x86_64 đã được kiểm tra (path là ví dụ).
# cp -a /path/to/linux-amd64-jre17/. package/jre/

cp bootstrap package/bootstrap
chmod 755 package/bootstrap
# Xác minh runtime có tồn tại trước khi zip:
test -x package/jre/bin/java

# ZIP root phải có bootstrap, app.jar, jre/ (không lồng package/).
cd package
zip -r ../function.zip bootstrap app.jar jre
cd ..
unzip -l function.zip | head -n 30
~~~

**Không dùng JRE từ macOS/Windows**. Cần chọn Linux x86_64 và kiểm tra **glibc, native libraries, architecture, permissions và phiên bản runtime** với Debian target thực tế. Nếu ZIP vượt giới hạn FC hoặc phần JRE không tương thích, dùng **public/custom layer được hỗ trợ**, hoặc **custom container** (Mục 7) để quản lý image nhất quán.

Đối với custom runtime, có thể cấu hình Startup Command trực tiếp mà không cần bootstrap, ví dụ khi binary `java` đã tồn tại trong môi trường:

~~~yaml
# Ví dụ mô hình cấu hình, KHÔNG phải file deploy FC 3.0 hoàn chỉnh.
customRuntimeConfig:
  command:
    - "/code/jre/bin/java"
  args:
    - "-jar"
    - "/code/app.jar"
    - "--server.address=0.0.0.0"
    - "--server.port=9000"
  port: 9000
~~~

Ở **FC Console Web Function** chọn **Custom Runtime**, upload ZIP (hoặc chọn code trong OSS), đặt **Listening Port = 9000** và **Startup Command/Args** phù hợp. Nếu startup không chỉ định, FC tìm `/code/bootstrap`. Không nhầm các trường YAML API minh họa với file Serverless Devs có syntax hoàn toàn tương tự — tùy công cụ có schema riêng.

### 6.4. Java 8/11 trong custom runtime

Có thể chạy Java 8 hoặc 11 với custom runtime nếu ứng dụng dùng framework tương thích và JRE đã được cung cấp. Ví dụ tài liệu FC có dạng:

~~~yaml
customRuntimeConfig:
  command: ["java"]
  args: ["-jar", "demo.jar"]
~~~

**Giới hạn ví dụ:** lệnh chỉ chạy được nếu `java` có trong `PATH` của custom runtime đã chọn; không có bảo đảm mọi image Debian của FC đã cài Java. Nếu dependency nằm trong layer, cần thiết lập classpath hoặc launcher phù hợp, không dùng `-jar` kèm `-cp` rồi mong layer được đọc.

### 6.5. Kiểm tra startup và health

Khi Function báo `FunctionNotStarted`:

1. Xác nhận artifact ZIP có `bootstrap` tại root hoặc startup command là đường dẫn thật.
2. Xác nhận script có executable bit và dòng đầu `#!/bin/sh` đúng; trên Windows tránh CRLF gây `bad interpreter`.
3. Xác nhận JRE phù hợp Linux x86_64 và có đủ `lib`; thử khởi động trong container Linux mô phỏng runtime.
4. Xác nhận Spring Boot chạy `0.0.0.0:9000`; port trên Console và app phải giống nhau.
5. Đo **thời gian startup**; Java/Spring quá chậm hoặc chờ kết nối DB trước khi mở port có thể vượt giới hạn.
6. Xem initialization/startup logs và health checks, không tăng timeout mù quáng khi lỗi là sai port.
7. Kiểm tra `memory`, CPU share và các env vars cần thiết, RAM role/VPC nếu init cần truy cập external service.

**Đừng dùng health endpoint trả 200 ngay cả khi dependency bắt buộc chưa sẵn sàng**. Cân bằng giữa liveness (process sống) và readiness (có thể phục vụ) để tránh request được gửi quá sớm.

## 7. Custom Container: Docker image + ACR cho Spring Boot

### 7.1. Khi nào nên chuyển sang container image?

Chọn **custom container** khi bạn cần:

- Java 17/21+ với **base image đã được kiểm thử và quản lý CVE**.
- Native dependencies, font, media tool hoặc thư viện hệ điều hành đặc thù.
- Cơ chế build container sẵn có trong CI/CD với SBOM, image signing, vulnerability scan.
- Kích thước package/layer phức tạp khó quản lý bằng ZIP.
- Chính sách deployment pin image digest, rollback và kiểm tra tương thích rõ ràng.

**Trade-off:** image thường nặng hơn ZIP và cold start có thể gồm bước image pull; cần vận hành ACR registry, quyền pull, image provenance và base image patches.

### 7.2. Dockerfile cho Spring Boot Java 17

Dùng executable JAR đã build, ví dụ `target/learning-web-1.0.0.jar`:

~~~dockerfile
# Ví dụ lab; production nên pin image bằng digest và cập nhật patch thường xuyên.
FROM eclipse-temurin:17-jre-jammy

WORKDIR /app
COPY target/learning-web-1.0.0.jar /app/app.jar

EXPOSE 9000

ENTRYPOINT ["java", "-XX:MaxRAMPercentage=70.0", "-jar", "/app/app.jar", "--server.address=0.0.0.0", "--server.port=9000"]
~~~

Ở môi trường có build engine và quyền ACR:

~~~bash
# Biến môi trường IMAGE là repository ACR của tài khoản lab đã tạo.
# Ví dụ ký hiệu, chưa phải tên registry thật.
IMAGE="<ACR_REGISTRY>/<NAMESPACE>/learning-web:1.0.0"

mvn clean verify
docker build --platform linux/amd64 -t "$IMAGE" .
docker push "$IMAGE"

# Có thể kiểm tra image architecture và metadata:
docker inspect "$IMAGE"
~~~

**Alibaba Cloud FC Custom Container hiện yêu cầu image `linux/amd64`** cho các loại hỗ trợ nêu trong tài liệu. Khi build từ máy ARM (Apple Silicon), dùng `--platform linux/amd64` và xác minh image manifest. Phải chọn repository **ACR tương thích FC, tài khoản/Region**, không giả định mọi edition hoặc cross-account pull đều được hỗ trợ. FC cần quyền lấy image qua cấu hình dịch vụ.

### 7.3. Triển khai Custom Container Function

1. Tạo **Web Function** với Runtime = **Custom Container**.
2. Trỏ tới **ACR repository/image tag hoặc digest** đã push.
3. Đặt `Listening Port/CAPort = 9000`, khớp `server.port`.
4. Chọn startup command theo image **ENTRYPOINT/CMD** hoặc override có chủ đích.
5. Cấu hình execution role (nếu cần OSS/RDS), VPC/vSwitch/security group, env vars, timeout, memory, concurrency, logs.
6. Bật health check policy khi loại function hỗ trợ, ví dụ HTTP `/health`, phân biệt health với readiness nghiệp vụ.
7. Test HTTP trigger/function URL theo quyền đã cấp; nếu function có Internet exposure, thêm authentication/API Gateway/WAF phù hợp.
8. Tạo release/version/alias theo hỗ trợ, sử dụng pinned digest và kiểm thử rollback.

**Custom runtime và custom container đều phục vụ HTTP**, nhưng container image mang theo OS/runtime; ZIP custom runtime phụ thuộc environment base + runtime/layer. Nếu phải chuẩn hóa một Spring Boot API có nhiều native dependencies hoặc cần Java 21, custom container thường dễ tái lập hơn.

### 7.4. Khi giữ image nhỏ và cập nhật an toàn

- Dùng **runtime-only JRE image**, tránh đóng gói Maven/compiler/test files vào runtime image.
- Chọn base image được hỗ trợ và quét CVE, **pin digest** ở production; không dùng `latest` như một bản release bất biến.
- Không đặt secrets bằng `ARG`/`ENV` trong Dockerfile rồi push image ra registry.
- Chia build và runtime stages nếu có build tool trong Docker, giảm image pull/cold start.
- Kiểm thử image hoạt động khi không có quyền đặc biệt và với runtime data chỉ ghi vào đường cho phép.
- Giữ SBOM, digest, checksum của JAR, tags và kết quả scan trong release manifest.

## 8. Event invocation khác Web HTTP invocation như thế nào?

### 8.1. Event Java handler: payload và context

~~~mermaid
sequenceDiagram
  participant OSS as OSS event source
  participant FC as Function Compute
  participant JVM as Built-in Java Handler
  participant OUT as OSS/RDS/metadata
  OSS->>FC: Event ObjectCreated
  FC->>JVM: Gọi StreamRequestHandler/PojoRequestHandler
  JVM->>OUT: Validate, GetObject, cập nhật idempotent
  JVM-->>FC: Trả kết quả handler hoặc báo lỗi
~~~

Trong mô hình này, **function invocation nhận event payload**, không phải một REST request Spring MVC. Chỉ nhận thông tin object trong event **không** đồng nghĩa toàn bộ object bytes được đưa vào Java InputStream. Khi xử lý tệp OSS cần dùng **OSS SDK** và execution role đúng.

### 8.2. Web Function: HTTP routing trực tiếp tới ứng dụng

~~~mermaid
sequenceDiagram
  participant B as Browser/API Client
  participant G as HTTP trigger/domain/API Gateway
  participant FC as FC Web Function
  participant APP as Spring Boot server
  B->>G: GET /greet?name=student
  G->>FC: HTTP request
  FC->>APP: Route tới 0.0.0.0:9000
  APP-->>FC: HTTP 200 + JSON
  FC-->>G: HTTP response
  G-->>B: Response
~~~

Đây là **HTTP server contract**, khác handler `package.Class::handleRequest`. Spring Boot `@RestController` tự xử lý path/query/HTTP headers theo framework. Nếu bạn muốn dùng built-in Java handler cho **HTTP trigger**, cần triển khai đúng **HTTP event/response schema** mà FC truyền cho handler; không mặc định một `StreamRequestHandler` trả JSON tùy ý sẽ được hiểu là HTTP response chuẩn.

### 8.3. Chọn synchronous và asynchronous

| Mô hình | Phù hợp | Điều cần nhớ |
| --- | --- | --- |
| **Synchronous HTTP** | REST API trả kết quả ngay | Client timeout, cold start, auth, latency SLO |
| **Event-triggered** | OSS/MQ/log ingestion | Event retry/deduplication, xử lý idempotent, DLQ |
| **Asynchronous task** | Media, ETL, xử lý lâu | State/timeout/checkpoint, status endpoint, xử lý retry |
| **Web → queue → worker** | API nhận job rồi xử lý nền | HTTP trả `202 Accepted` + job ID, kết quả lưu bền vững |

Không khởi chạy một thread nền trong Web Function sau khi đã trả HTTP `200` rồi coi job chắc chắn hoàn tất: khi invocation kết thúc, instance có thể bị freeze. Đưa job vào **SMQ/EventBridge/Task Function/worker** và lưu trạng thái ngoài instance.

## 9. Tích hợp OSS/RDS, cấu hình runtime và bảo mật

### 9.1. Execution role và credentials

Function Compute có thể assume một **RAM execution role** để cung cấp credentials tạm thời cho mã chạy. Thiết kế:

- Event function đọc object từ bucket: cấp `oss:GetObject` trên **source prefix**; chỉ thêm `oss:PutObject` khi thật sự ghi output.
- Web Function cần truy cập RDS: cấu hình VPC/network, DB user/password từ secret store, security group tối thiểu; không cấp quyền quản trị cơ sở dữ liệu.
- Deployer CI/CD: quyền tạo/update function và publish code, tách khỏi quyền ứng dụng truy cập dữ liệu.
- Event source trigger: vai trò kích hoạt function có thể **khác execution role**; không trộn quyền gửi event với quyền xử lý dữ liệu.
- Không hardcode **AccessKey ID/Secret** vào `pom.xml`, JAR, layer, bootstrap, Dockerfile, environment được log hoặc repo.

### 9.2. Environment variables và secrets

Dùng env vars cho cấu hình **không bí mật** như Region, bucket, log level, feature flag:

~~~properties
# Config giá trị minh họa, nên inject từ môi trường deploy.
APP_OSS_BUCKET=learning-uploads-example
APP_REGION=ap-southeast-1
APP_LOG_LEVEL=INFO
~~~

Với secrets dùng **Secrets Manager/KMS** hoặc cơ chế quản lý bí mật đã phê duyệt. Không đặt secret dài hạn trong artifact hoặc ghi lại `System.getenv()` toàn bộ. Nếu SDK hỗ trợ default credentials chain/instance role, chọn nó thay vì tự quản long-lived credentials.

### 9.3. Network và filesystem

- **OSS**: với FC và OSS cùng Region, dùng endpoint phù hợp, RAM và bucket policy; internal endpoint có ràng buộc Region/network và không tự cấp quyền.
- **RDS trong VPC**: cấu hình FC VPC connectivity, vSwitch, security groups, DNS và network path. Quyền RAM không tự mở đường TCP vào database.
- **File tạm**: lưu tệp lớn vào OSS hoặc NAS khi cần bền vững; scratch space/local writable layer có giới hạn và có thể mất sau instance recycle.
- **DB connection pool**: mỗi function instance có thể giữ một pool; khi scale ra nhiều instance, tổng số kết nối có thể làm cạn `max_connections`. Đặt pool size nhỏ theo concurrency, dùng RDS proxy/cơ chế phù hợp.
- **Outbound Internet/NAT**: nếu function cần Internet egress, kiểm tra mạng/chi phí NAT; không mặc định mọi custom function có đường Internet tự do.

### 9.4. Không tin event hoặc HTTP request

Handler Java cần kiểm tra payload event, bucket, object key, event source, kích thước, MIME và quyền tenant. Một filename `../../secret` không được nối thẳng vào path trên local disk; object key cần được quản lý chặt.

Web Function cần:

- Xác thực JWT/session/API key ở gateway/backend theo security model.
- Kiểm soát CORS, HTTPS, rate limiting, input validation, upload size, error messages.
- Không đưa stack trace hoặc credential vào HTTP response.
- Với public endpoint, cân nhắc Alibaba Cloud API Gateway/WAF phù hợp và bảo vệ chống abuse.
- Mã hóa dữ liệu truyền/lưu và chính sách audit theo yêu cầu pháp lý.

## 10. Cold start, instance concurrency và hiệu năng Java

### 10.1. Các pha cold start

~~~mermaid
flowchart TD
  REQ["Invocation mới"] --> WARM{"Có instance warm rảnh?"}
  WARM -->|"Có"| RUN["Invoke handler / HTTP"]
  WARM -->|"Không"| PREP["FC chuẩn bị sandbox + tải code/image"]
  PREP --> JVM["Khởi tạo JVM, class loading, JIT, Spring context"]
  JVM --> INIT["Tạo clients, network, initializer/health"]
  INIT --> RUN
  RUN --> RESULT["Trả kết quả và metric"]
  RESULT --> REUSE["Instance có thể tái sử dụng hoặc bị thu hồi"]
~~~

Java có bước class loading/JIT và Spring Boot có autoconfiguration, tạo beans, kết nối và load libraries nên cold start có thể lớn. Tối ưu:

1. **Giảm dependencies và kích thước package/image**; loại bỏ test resources/unused libraries.
2. Dùng handler **built-in** cho sự kiện nhẹ; không tải toàn bộ Spring context nếu chỉ parse một JSON.
3. Khởi tạo **OSS client, HTTP client và connection pool** một lần mỗi instance khi có thể, có retry và thread safety.
4. Phân biệt việc bắt buộc khi startup với khởi tạo có thể lazy; không kết nối DB chặn web port quá lâu nếu không cần.
5. Cấu hình memory/CPU theo workload; tăng memory có thể cấp thêm CPU và giảm khởi động, nhưng tăng đơn giá.
6. Với latency nhạy cảm, cân nhắc **minimum/provisioned instances**, đo chi phí giữ sẵn capacity.
7. Đo p50/p95/p99, cold start frequency, invocation duration và timeout thay vì tối ưu theo cảm giác.

### 10.2. Per-instance concurrency

Theo tài liệu **Function Compute 2026**, **custom runtime và custom container** hỗ trợ **instance concurrency 1–200** (theo quota sản phẩm). Built-in runtimes không dùng cơ chế concurrency đó theo cùng cách.

| Workload | Cấu hình gợi ý để thử nghiệm | Vì sao |
| --- | --- | --- |
| Handler Java event CPU-bound | Một invocation/instance theo built-in | Dễ cô lập trạng thái, tránh tranh CPU trong cùng JVM |
| Spring Boot HTTP I/O-bound | Concurrency >1 sau load test | Nhiều request chờ mạng cùng chia instance, giảm cold starts |
| CPU-heavy image processing | Concurrency thấp | Tránh GC, CPU contention, OOM |
| Long-running streaming | Concurrency cân đối tài nguyên/connection | Cẩn thận memory, timeout và backpressure |
| DB-heavy API | Concurrency giới hạn + connection pool nhỏ | Tránh cạn DB connection và gây cascade failure |

**Không mặc định đặt 200** là tối ưu. Nếu một instance có 1 GiB RAM và mỗi request giữ 50 MiB, concurrency quá cao có thể OOM trước khi đạt quota. Theo dõi GC time, heap, thread count, latency và request queue.

### 10.3. Initializer, PreStop và đời sống của instance

FC có **instance lifecycle hooks** như Initializer và PreStop theo loại function/runtime được hỗ trợ. Có thể dùng để:

- Initializer: làm nóng clients, nạp metadata/cache nhỏ, chuẩn bị kết nối.
- PreStop: best-effort flush/cleanup theo thời hạn cấu hình.
- Với Java built-in, tài liệu yêu cầu `fc-java-core >= 1.4.0` để hỗ trợ PreStop; project ví dụ dùng 1.4.1.

**Đừng coi PreStop là backup.** Instance có thể bị thu hồi/crash hoặc mất trước khi hook chạy; persistent state cần được commit trước khi trả kết quả và có retry. Khi invocation kết thúc, threads nền có thể bị freeze, không nên dùng để thay task queue.

### 10.4. Timeout và quyền tính phí

Trang FC 3.0 2026 nêu thời lượng function tối đa có thể đến **86.400 giây** cho những loại CPU/GPU được hỗ trợ, nhưng **mặc định khi tạo thường 60 giây** và khả năng cấu hình phụ thuộc function type, quota và Region. Không suy ra một HTTP client/gateway sẽ chờ 24 giờ chỉ vì function timeout lớn.

Tổng chi phí có thể gồm:

\[
C_{\text{total}} =
C_{\text{compute/instance-time}}
+ C_{\text{invocations}}
+ C_{\text{provisioned capacity}}
+ C_{\text{network}}
+ C_{\text{OSS/SMQ/RDS}}
+ C_{\text{logs/monitoring}}.
\]

Đơn giá và cách meter chính xác phụ thuộc loại FC instance, elasticity mode, Region và phương án pricing. **Không khẳng định ZIP nhỏ hơn luôn rẻ hơn**; phải đo cold start, memory, CPU, thời gian xử lý, tần suất invoke và số bản provisioned.

## 11. Quy trình build, release và rollback có kiểm soát

### 11.1. Pipeline CI/CD tổng quát

~~~mermaid
flowchart LR
  GIT["Git commit / review"] --> TEST["Unit test + integration test"]
  TEST --> BUILD["Maven build -jar/-zip/-image"]
  BUILD --> SCAN["Scan CVE, SBOM, secrets, license"]
  SCAN --> ART["Artifact immutable: version + digest + checksum"]
  ART --> STAGE["Deploy FC staging"]
  STAGE --> E2E["Test event/HTTP + OSS/RDS + alerts"]
  E2E --> APPROVE{"Approve production?"}
  APPROVE -->|"Có"| CANARY["Publish version/alias và rollout từng phần"]
  CANARY --> MON["Theo dõi p95 latency, errors, duration/cost"]
  MON -->|"Regression"| ROLLBACK["Rollback alias về version trước"]
  MON -->|"Ổn"| PROMOTE["Promote release"]
~~~

Không nên deploy bằng cách thủ công kéo một file JAR ngẫu nhiên từ laptop production lên FC Console rồi không biết được source commit. Mỗi release nên có:

| Thuộc tính | Ví dụ | Lợi ích |
| --- | --- | --- |
| **Source commit** | Git SHA được CI ghi nhận | Truy vết phiên bản mã nguồn |
| **Artifact version** | `learning-handler-1.0.0.jar` | Nhận dạng package |
| **SHA-256 digest** | Kết quả `sha256sum` | Đối chiếu file trước/sau upload |
| **Runtime** | Built-in Java 11 / Custom Java 17 / ACR digest | Tránh chạy JAR trên JVM sai |
| **Handler/port** | `com.learning.fc.SubmissionHandler::handleRequest` / `9000` | Tránh classpath/startup mismatch |
| **Config version** | Non-secret env/config manifest | Biết chính xác tính năng/region đã áp dụng |
| **RAM role** | Role chỉ được phép GetObject vào prefix phù hợp | Dễ audit least privilege |
| **Test evidence** | Unit test, event sample, HTTP, cold-start test | Cho phép phê duyệt có căn cứ |
| **Rollback target** | Version/alias hoặc image digest trước đó | Phục hồi nhanh khi deployment lỗi |

### 11.2. Công cụ triển khai

Có thể chọn:

- **Function Compute Console:** phù hợp lab và quan sát từng cấu hình; upload JAR/ZIP, chọn OSS object hoặc ACR image tùy runtime.
- **Serverless Devs:** dùng template/config của Function Compute, có thể build Maven và deploy bằng `s deploy` khi template hỗ trợ. Cần kiểm tra cấu trúc manifest và plugin/runtime version hiện hành.
- **Terraform/ROS/API/SDK:** phù hợp hạ tầng quản lý bằng code, review sự thay đổi function, RAM role, trigger, VPC, config, version/alias.
- **CI pipeline:** quản lý build, tests, image scanning, artifact signing và phê duyệt release.

Không đưa vào bài một file `s.yaml` giả định chạy được cho mọi phiên bản Serverless Devs; syntax và tên component có thể thay đổi. Hãy khởi tạo template chính thức bằng `s init` hoặc xem tài liệu mới nhất của component rồi kiểm tra `s deploy` ở **staging**.

### 11.3. Cấu hình và rollback

1. **Tách config khỏi code:** cùng JAR có thể chạy staging/prod bằng vai trò, endpoint, memory và env vars khác, nhưng không mang secrets trực tiếp.
2. **Version hóa function:** publish version bất biến và gắn alias theo cơ chế Function Compute hỗ trợ, không chỉ cập nhật bản mặc định rồi không có điểm quay lại.
3. **Canary hoặc phased rollout:** gửi traffic một phần đến phiên bản mới nếu trigger/HTTP path hỗ trợ cách đó; không giả định mọi event trigger có phân chia traffic giống HTTP.
4. **Rollback:** chuyển alias/trigger về version trước, **kiểm tra DB schema và message replay compatibility**; rollback code không tự rollback side effects đã ghi.
5. **Xóa artifact:** chỉ khi release khác không còn tham chiếu; image/layer/version còn được một function dùng sẽ gây lỗi nếu bị xóa quá sớm.

### 11.4. Tích hợp event từ OSS

Pipeline ví dụ:

~~~mermaid
sequenceDiagram
  participant U as Browser
  participant OSS as OSS private bucket
  participant FC as Built-in Java event function
  participant DB as RDS metadata
  U->>OSS: Upload bài nộp
  OSS->>FC: ObjectCreated event phù hợp
  FC->>OSS: HeadObject/GetObject được cấp quyền
  FC->>DB: Idempotent commit trạng thái đã xác minh
  FC-->>OSS: Success hoặc báo lỗi để retry theo cơ chế trigger
~~~

Trong production, **thông báo từ OSS có thể đến trễ hoặc trùng**. Handler cần idempotency key theo bucket/key/generation hoặc version, retry và DLQ/đối soát theo nguồn sự kiện. Không để function ghi output vào prefix chính là đầu vào trigger, tránh **recursive invocation loop** và chi phí tăng đột biến.

## 12. Monitoring, logging và xử lý sự cố

### 12.1. Quan sát ba giai đoạn

| Giai đoạn | Metrics/logs | Câu hỏi |
| --- | --- | --- |
| **Deploy/Initialization** | Package size, image pull, classpath errors, init duration, startup logs | JVM/JAR/bootstrap có load được không? |
| **Execution** | Invoke count, duration, memory, CPU, HTTP latency, 4xx/5xx, retries | Handler/app làm đúng việc và đủ nhanh không? |
| **Dependency/Operations** | OSS Get/Put, RDS errors, queue backlog/DLQ, VPC network, cost | Lỗi ở FC hay do downstream? |

Trong môi trường Alibaba Cloud, cân nhắc **Function Compute Logs, Simple Log Service (SLS), CloudMonitor**, tracing và audit theo tài khoản/Region. Không khẳng định mọi metric đã được bật nếu chưa cấu hình integration. Với Java, theo dõi thêm **heap used, GC pause, thread count, connection pool** và thời gian init để phân biệt cold start với lỗi application.

### 12.2. Bảng chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Built-in Java trả `HandlerNotFound` hoặc tương đương | Handler string sai package/class/method, class không đóng gói | `jar tf` xác nhận class; handler đúng `package.Class::method` |
| `ClassNotFoundException` | Artifact không có class hoặc classloader không tìm thấy | Kiểm tra JAR structure, package, Shade/ZIP contents |
| `NoClassDefFoundError` | Thiếu dependency ở runtime | Đóng gói dependency bằng Maven Shade hoặc layer đúng `/opt/java/lib` |
| `UnsupportedClassVersionError` | Build bằng JDK 17/21 nhưng runtime Java 11/8 | Compile với `--release 11` hoặc dùng runtime/container chứa JRE mới |
| `NoSuchMethodError` | Dependencies xung đột phiên bản | Rà soát `mvn dependency:tree`, exclusions và Shade |
| `ServiceConfigurationError` | ServiceLoader files bị trùng/mất khi Shade | Dùng transformer/merge `META-INF/services` phù hợp |
| Java handler bị timeout | Parse chậm, downstream chậm, timeout cấu hình thấp | Đo handler duration và OSS/RDS latency, tối ưu hoặc thay task type |
| Custom Runtime `FunctionNotStarted` | HTTP server chưa bind port/có lỗi bootstrap | Kiểm tra logs, `0.0.0.0:9000`, Startup Command |
| `java: not found` | Custom runtime image không cài JRE hoặc `PATH` sai | Bundle JRE hoặc layer/runtime phù hợp; custom container |
| `bad interpreter` khi chạy bootstrap | Script CRLF Windows hoặc thiếu execute bit | Dùng LF, `chmod +x bootstrap` trên Linux và ZIP đúng |
| `Exec format error` | Nhầm ARM64/macOS binary trong runtime Linux x86_64 | Build Linux AMD64, kiểm tra `file`/image architecture |
| `java.lang.OutOfMemoryError` / OOM killed | Heap/metadata/threads vượt memory FC | Tối ưu workload, memory/heap, concurrency |
| Spring Boot local chạy nhưng FC 502 | Nghe `127.0.0.1` hoặc port 8080 trong khi FC 9000 | Đặt bind `0.0.0.0`, port trùng CAPort |
| Custom runtime init vượt timeout | Spring context lớn, tải config/DB chậm | Giảm startup, phân tách init, kiểm tra network và CPU |
| HTTP 401/403 | Trigger auth, gateway, RAM/bucket policy, RDS auth | Phân biệt HTTP auth với quyền của execution role |
| HTTP event handler trả lỗi schema | Dùng raw JSON thay vì HTTP response object chuẩn của trigger | Chọn handler adapter đúng HTTP trigger hoặc Web Function |
| Function không đọc được OSS object | Role thiếu `GetObject`, bucket policy hoặc Region endpoint sai | Kiểm tra RAM role, bucket key, VPC/OSS endpoint |
| Function không kết nối RDS | VPC/vSwitch/security group, DNS, credentials, DB connection limit | Kiểm tra networking và pool size |
| Nhiều request nhưng memory tăng | Per-instance concurrency quá cao, leak, giữ cache/global state | Heap dump/GC metrics có kiểm soát, giảm concurrency |
| 429 khi tăng traffic | Concurrency quota, instance growth rate, downstream throttling | CloudMonitor, giới hạn burst, retry backoff, provisioned capacity |
| Chi phí còn sau khi hết traffic | Provisioned/min instances, logs, NAS/EIP, artifacts, storage | Kiểm tra từng resource và billing, điều chỉnh theo retention |
| OSS event tạo lặp function | Trigger output prefix trùng input hoặc nguồn event phát trùng | Chia prefix/bucket, idempotency, tránh wildcard quá rộng |
| Local JAR test pass nhưng deploy fail | JDK/OS khác, missing env/layer/native libs, wrong handler | So sánh build reproducibility, test môi trường Linux AMD64 |

### 12.3. Quy trình điều tra có thứ tự

1. **Đúng function type/runtime?** Event + built-in Java hay Web + custom runtime/container?
2. **Đúng artifact?** Kiểm tra file SHA256, JAR/ZIP/image architecture, tag/digest đã deploy.
3. **Đúng entrypoint?** Built-in cần handler; custom cần bootstrap/startup và listener.
4. **Đúng Java version?** `javap -verbose`/compiler target, kiểm tra JVM thực tế trong runtime.
5. **Đúng config?** Memory, timeout, CAPort, concurrency, environment, trigger auth.
6. **Đúng identity/network?** Execution role, VPC, RDS SG, OSS bucket policy.
7. **Có downstream errors?** 403, 404, 429, timeout, DB saturation, OSS missing key.
8. **Có cold start hoặc resource bottleneck?** Init duration, GC, CPU, OOM, image pull.
9. **Có retry/duplicate?** Tracing by request ID, idempotency key, event logs/queue.
10. **Sau khắc phục**, chạy lại smoke/integration tests và so sánh SLO trước-sau; không chỉ nhìn invocation status.

### 12.4. Runbook trước khi tăng concurrency hoặc memory

Không thay đồng thời runtime version, image, memory, concurrency và instance count rồi không biết yếu tố nào đã giúp/hại. Đặt một baseline:

| Tham số | Kết quả baseline cần ghi |
| --- | --- |
| Runtime + code package | Phiên bản và SHA256 |
| Memory/CPU | Giá trị cấu hình |
| Instance concurrency | 1 hoặc mức đã chọn |
| Init duration p95 | Đo thật |
| Handler duration p95 | Đo thật |
| HTTP 5xx / error rate | Đo thật |
| GC pause, heap usage | Đo thật |
| Cost per 1.000 calls | Tính từ bill/metrics |
| RDS connections | Số peak |
| Recovery after restart | Kết quả test |

Sau đó tăng memory hoặc concurrency từng bước; load test 1, 5, 20, 50 concurrent requests tùy ngân sách, kiểm tra cả cold và warm paths, tránh gây tải không được phê duyệt vào production.

## 13. Bài thực hành tổng hợp hai đường triển khai Java

### 13.1. Bài A — Built-in Java Event Function

**Mục tiêu:** Java 11 handler nhận event JSON, trả phản hồi và không cần HTTP listener.

**Điều kiện:**

- Tài khoản Alibaba Cloud được phép tạo Function Compute lab trong Region có Java built-in.
- JDK 11 (hoặc JDK hỗ trợ compile `--release 11`), Maven, Console FC và quyền deploy.
- Source code `SubmissionHandler.java`, `GreetingHandler.java` và POM đã trình bày.
- Đặt memory/timeout thấp vừa đủ và tag tài nguyên để kiểm soát chi phí.

**Các bước:**

1. Tạo project Maven, đặt các class đúng package `com.learning.fc`.
2. Chạy `mvn clean verify` rồi kiểm tra `target/learning-fc-handler-1.0.0.jar`.
3. Mở `jar tf` và chứng minh có class handler lẫn dependencies cần thiết.
4. Tạo **Event Function – Built-in Java 11**, upload JAR/ZIP và đặt Handler `com.learning.fc.SubmissionHandler::handleRequest`.
5. Gửi test event `{"type":"course-submission","assetId":"lab-001"}`, ghi response JSON và request ID.
6. Thử đổi Handler sai class có kiểm soát trong môi trường lab; quan sát lỗi, rồi hoàn nguyên.
7. Tạo function thứ hai hoặc đổi Handler sang `GreetingHandler::handleRequest`, gửi `{"name":"student"}`, kiểm tra POJO mapping.
8. Nếu thêm OSS trigger, chọn event hoàn tất upload và xác minh role; không mở bucket public chỉ để thử.
9. Ghi thời gian cold/warm, memory, logs và số invocation thực tế.
10. Xóa hoặc hạ cấu hình tài nguyên lab sau khi hoàn tất.

**Bằng chứng PASS:** JAR build thành công, Handler mapping đúng, event response dự kiến, không có HTTP server listener yêu cầu, role không vượt quyền, có logs và biết cách rollback.

### 13.2. Bài B — Custom Runtime Web Function (Java 17)

**Mục tiêu:** Spring Boot Web Function chạy HTTP server ở port 9000 qua ZIP + JVM tương thích.

**Điều kiện:**

- Java 17 và Maven trên build machine.
- Spring Boot 3 project có `/health` và `/greet`.
- **Java 17 Linux x86_64 JRE** được duy trì/phê duyệt, đóng gói hoặc layer đúng để custom runtime có thể gọi; nếu vượt size/không tương thích thì chuyển sang Bài C.
- Bật Function Compute Web Function, quyền upload ZIP và logging.

**Các bước:**

1. Build executable Boot JAR, thử local `java -jar` và `curl`.
2. Chuẩn bị `package/app.jar`, `package/bootstrap`, `package/jre/`; xác minh JRE `bin/java` hoạt động trên Linux phù hợp.
3. Zip sao cho `bootstrap` ở root, giữ mode executable; dùng `unzip -l` để kiểm tra.
4. Tạo **Web Function → Custom Runtime**, upload `function.zip`, chọn startup mặc định `/code/bootstrap` hoặc startup config đã kiểm tra.
5. Đặt **Listening Port = 9000**, memory/timeout hợp lý, logging và execution role tối thiểu.
6. Gọi HTTP URL do Console cung cấp theo chế độ authentication thực tế: `GET /health` và `GET /greet?name=student`.
7. Ghi cold-start duration và thời gian trả JSON, xác nhận không có `FunctionNotStarted`.
8. Thử mô phỏng port sai **trong lab riêng** để xem error, sau đó khôi phục.
9. Kiểm tra concurrency 1 rồi tăng nhỏ theo load test được phép; so p95 latency và memory.
10. Kiểm tra logs không chứa secrets, xóa function/layer và artifact OSS riêng của lab theo chính sách.

**Bằng chứng PASS:** HTTP server bind `0.0.0.0:9000`, trả response, startup sẵn trong giới hạn, không lộ credential, JRE đúng Java 17/AMD64, có log và kế hoạch rollback.

### 13.3. Bài C — Custom Container cho cùng Spring Boot API

Đóng gói cùng `app.jar` thành image, build `linux/amd64`, push ACR, tạo Web Function Custom Container với `CAPort=9000`. Gọi cùng endpoint, đo cold start và chi phí. Đối chiếu:

| Tiêu chí | Custom Runtime ZIP+JRE | Custom Container |
| --- | --- | --- |
| Cần xây image | Không | Có |
| Java 17 dependency | Cung cấp qua ZIP/layer, kiểm tra OS ABI | Base image Java 17 từ ACR |
| Startup | Bootstrap hoặc config | ENTRYPOINT/CMD hoặc override |
| Artifact/version | ZIP hash + function version | OCI image digest + function version |
| Chia sẻ runtime | Layer theo thiết kế | Shared base image/layers |
| Debug startup | Bootstrap, port, executable bits, JRE | Entrypoint, image arch, pull permission, port |
| Kích thước | ZIP có thể lớn do JRE | Image có thể lớn do OS/JRE |
| Vận hành security patches | Quản lý JRE trong ZIP/layer | Quản lý base image/SBOM và rebuild |

**Không kết luận đường nào luôn nhanh/rẻ hơn.** Đo cold/warm latency, kích thước artifact, chi phí provisioned capacity và công việc CI/CD thực tế.

### 13.4. Tiêu chí đánh giá tất cả lab

| Nhóm | Bằng chứng |
| --- | --- |
| Chọn runtime | Built-in cho event handler, custom runtime/container cho HTTP Spring Boot |
| Đóng gói | JAR/ZIP/image đúng cấu trúc, version và checksum |
| Compatibility | Java class version tương thích JVM, image/runtime Linux x86_64 |
| Entrypoint | Handler `Class::method` hoặc startup/port HTTP đúng |
| Invocation | Test JSON hoặc HTTP request thật trả response mong đợi |
| Security | RAM role tối thiểu, không AK/SK trong artifact/log |
| Resilience | Event duplicate an toàn, DB/OSS dùng durable state |
| Observability | Có logs, duration, error rate, initialization time |
| Efficiency | Có baseline cold/warm và thử concurrency phù hợp |
| Operations | Có canary/rollback/cleanup và billing review |

## 14. Tình huống thiết kế và câu hỏi tự kiểm tra

### 14.1. Tình huống: nền tảng học trực tuyến có ba thành phần

Một đội Java vận hành:

- **Service A – Submission Checker:** nhận event sau khi PDF được upload, xử lý metadata trong vài giây.
- **Service B – Learning API:** Spring Boot 3, Java 17, trả REST API, có 60% thời gian chờ RDS/OSS.
- **Service C – Media Transcoder:** phụ thuộc FFmpeg/native codecs, xử lý video lâu và cần retry.

Yêu cầu: giảm chi phí máy chủ, bảo vệ credentials, p95 API dưới SLA nội bộ, không mất job khi execution environment bị thu hồi.

**Bài tập:**

1. Chọn built-in Java, custom runtime hay custom container cho mỗi service; giải thích sự khác nhau của **function type** và **runtime**.
2. Vì sao Service A không cần `java -jar` hoặc HTTP port?
3. Đưa ra Handler string đúng và mô tả cách đóng gói Maven shaded JAR cho Service A.
4. Vì sao Service B không thể mặc định chạy Spring Boot 3 dưới built-in Java 11?
5. Vẽ hai đường triển khai B: ZIP + Java17 runtime với bootstrap và Docker image Java17 từ ACR.
6. Giải thích vai trò `/code/bootstrap`, `customRuntimeConfig.command` và `CAPort`.
7. Phân biệt `-jar` và `-cp` khi muốn dùng library layer trong custom runtime.
8. Thiết kế execution role cho A đọc prefix OSS, B truy cập DB qua VPC và C ghi output; không cấp `oss:*` cho mọi chức năng.
9. Lập load test B với concurrency 1, 5, 20; theo dõi latency/heap và tổng DB connections.
10. Với C, làm thế nào đưa job vào queue/Task Function và lưu checkpoint thay vì tiếp tục chạy thread sau HTTP 202?
11. Lập pipeline immutable artifact, checksum, SBOM, staging, version/alias và rollback.
12. Viết runbook cho lỗi `UnsupportedClassVersionError`, `FunctionNotStarted` và `NoClassDefFoundError`.
13. Ước lượng chi phí khi giữ minimum instances >0 so với on-demand, cần đo những thành phần nào?
14. Liệt kê các hành động cleanup sau lab: FC function, trigger, versions, layers, ACR image, OSS artifact, logs, database và networking còn phí.

### 14.2. Câu hỏi tự kiểm tra

1. Built-in Java runtime của FC được liệt kê hỗ trợ những phiên bản nào theo tài liệu cập nhật 2026?
2. Handler Java có định dạng chuỗi gì?
3. `StreamRequestHandler` khác `PojoRequestHandler` ở đâu?
4. Upload file `.java` lên FC có khiến dịch vụ compile như Maven không?
5. Vì sao regular JAR dễ báo `NoClassDefFoundError` dù build local thành công?
6. Spring Boot executable JAR khác shaded handler JAR như thế nào?
7. Custom runtime có đòi hỏi một HTTP server cho Web Function không?
8. Tại sao listener chỉ bind `127.0.0.1:9000` gây lỗi?
9. Tại sao port 8080 trong Spring Boot không tự hoạt động nếu FC đang cấu hình CAPort 9000?
10. Một custom runtime Debian được chọn có chắc đã cài Java 17 không?
11. Cái gì phân biệt custom runtime và custom container?
12. Khi dùng layer Java với custom runtime, `java -jar` có sử dụng `-cp` không?
13. Tại sao không được lưu job state duy nhất vào `/tmp` hay static variables?
14. Instance concurrency 200 có luôn tốt hơn 1 không?
15. Provisioned/minimum instances giải quyết vấn đề gì, đổi lại điều gì?
16. Mã handler Java được cung cấp credentials bằng cách nào để đọc OSS an toàn?
17. Lỗi `UnsupportedClassVersionError` thường chỉ ra điều gì?
18. Vì sao một lần `curl` thành công chưa chứng minh OSS event trigger đã hoạt động?
19. Tại sao response HTTP 202 không bảo đảm background thread sau đó tiếp tục?
20. Khi code rollback, dữ liệu đã ghi vào RDS/OSS có tự rollback không?

**Định hướng đáp án:** (1) Java 8/11; (2) `package.Class::method`; (3) stream bytes vs POJO JSON; (4) không; (5) thiếu runtime dependency; (6) FC handler classpath vs Boot launcher/`java -jar`; (7) có; (8) FC cần kết nối qua `0.0.0.0`; (9) port lệch; (10) không; (11) ZIP + runtime env vs OCI image trong ACR; (12) không, `-jar` bỏ qua classpath; (13) instance có thể freeze/recycle; (14) không, giới hạn memory/DB; (15) giảm cold start, có phí duy trì capacity; (16) RAM role/temporary credentials; (17) class bytecode build cho Java mới hơn JVM; (18) chỉ chứng minh HTTP code path; (19) instance có thể freeze sau invocation; (20) không, cần compatibility/migration/compensating actions.

## 15. Tổng kết và tài liệu chính thức

**Java serverless trên Alibaba Cloud cần được thiết kế từ runtime contract.** Với event handler Java nhỏ, built-in runtime cho phép viết `StreamRequestHandler`/`PojoRequestHandler`, build JAR bằng Maven rồi cấu hình `Class::method`. Với Spring Boot Web API, custom runtime chạy HTTP server từ ZIP/bootstrap hoặc custom container chạy image ACR; cả hai phải bind `0.0.0.0` và đúng listening port. Runtime Java mới cần **JRE tương thích thật sự**, không phụ thuộc vào JVM mà người lập trình có trên máy cá nhân.

Trong sản xuất, ưu tiên **artifact bất biến, RAM least privilege, state bền vững ngoài instance, cold-start observability, concurrency theo thực đo, version/rollback** và kiểm tra chi phí theo invocation/resource usage thay vì chỉ nhìn kích thước JAR.

### Tài liệu Alibaba Cloud Function Compute để đối chiếu theo phiên bản hiện hành

- [Function Compute 3.0 — Technology selection (function types and runtimes)](https://www.alibabacloud.com/help/en/functioncompute/selection-of-method-to-create-functions)
- [Function Compute — Java runtime versions](https://www.alibabacloud.com/help/en/functioncompute/java/)
- [Function Compute — Java handlers, Stream/POJO contracts](https://www.alibabacloud.com/help/en/functioncompute/handlers-in-a-java-runtime)
- [Function Compute — Compile and deploy Java ZIP/JAR packages](https://www.alibabacloud.com/help/en/functioncompute/compile-and-deploy-code-packages)
- [Function Compute — Create an event-triggered function](https://www.alibabacloud.com/help/en/functioncompute/creating-an-event-function)
- [Function Compute — Create a web function](https://www.alibabacloud.com/help/en/functioncompute/creating-a-web-function)
- [Function Compute — Custom runtimes](https://www.alibabacloud.com/help/en/functioncompute/custom-runtime/)
- [Function Compute — Custom runtime HTTP server/startup principles](https://www.alibabacloud.com/help/en/functioncompute/principles-1)
- [Function Compute — Custom runtime configuration fields](https://www.alibabacloud.com/help/en/functioncompute/api-fc-2023-03-30-struct-customruntimeconfig)
- [Function Compute — Custom container runtime](https://www.alibabacloud.com/help/en/functioncompute/custom-container/)
- [Function Compute — Create custom container function](https://www.alibabacloud.com/help/en/functioncompute/create-a-custom-container-function-in-a-container-runtime)
- [Function Compute — Create a custom layer](https://www.alibabacloud.com/help/en/functioncompute/create-a-custom-layer-1)
- [Function Compute — Reference Java dependencies from custom-runtime layer](https://www.alibabacloud.com/help/en/functioncompute/how-to-reference-dependencies-in-a-layer-in-a-custom-runtime)
- [Function Compute — Cold start optimization](https://www.alibabacloud.com/help/en/functioncompute/best-practice-for-reducing-cold-start-latencies)
- [Function Compute — Instance concurrency](https://www.alibabacloud.com/help/en/functioncompute/configure-the-concurrency-of-a-single-instance)
- [Function Compute — Lifecycle hooks](https://www.alibabacloud.com/help/en/functioncompute/function-instance-lifecycle)
- [Function Compute — Quotas and limits](https://www.alibabacloud.com/help/en/functioncompute/limits-of-usage)
- [Function Compute — User responsibilities and execution environment reuse](https://www.alibabacloud.com/help/en/functioncompute/shared-responsibilities-1)
