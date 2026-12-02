# Đọc tài liệu và Javadoc đúng phiên bản đang sử dụng

## 1. Vì sao cùng một ví dụ Spring AI lại chạy ở máy này nhưng lỗi ở máy khác?

Giả sử nhóm phát triển đang xây chatbot có ghi nhớ hội thoại bằng `ChatClient`, `MessageChatMemoryAdvisor` và `ChatMemoryRepository`. Một thành viên sao chép mẫu Java trên mạng nhưng IDE báo `Cannot resolve method 'conversationId'`. Người khác sửa lại được, ứng dụng khởi động, đến khi gọi memory thì nhận `IllegalArgumentException` vì chưa truyền conversation ID. Trên môi trường staging, lỗi thứ ba xuất hiện: `NoSuchMethodError` ở một lớp Spring AI dù code đã biên dịch.

Ba lỗi này có thể cùng bắt nguồn từ việc **đọc ví dụ của một phiên bản, nhưng build hoặc chạy một phiên bản khác**.

Trong module **SPRING_AI_MEMORY_ADVISORS**, chương **Tương thích phiên bản**, bài **“Đọc tài liệu và Javadoc đúng phiên bản đang sử dụng”** hướng dẫn một quy trình có thể lặp lại để xác nhận chính xác:

1. Dự án đang **khai báo**, **resolve** và **chạy** Spring AI/Spring Boot phiên bản nào.
2. Trang Reference Documentation đang hiển thị phiên bản nào, có phải stable, milestone hay snapshot.
3. Javadoc có đúng **class, package, method, tham số, giá trị mặc định** của binary đang dùng không.
4. Mã nguồn theo **release tag** có tương ứng với JAR đã phát hành hay không.
5. Ví dụ memory, advisor, tool loop, Vector Store và repository có đổi API hoặc đổi **hành vi** giữa các nhánh không.
6. Cách viết kiểm thử và checklist trước khi lấy một đoạn code trên Internet vào dự án thực tế.

**Bối cảnh thời điểm biên soạn:** Tháng 11/2026, các nhánh thường gặp là Spring AI **1.1.x, 2.0.x và 2.1.x**. Bài sử dụng những ví dụ đã đối chiếu với tài liệu chính thức của Spring AI đến **2.1.0**. Không suy ra rằng một phiên bản phát hành trong tương lai sẽ có cùng API; người học phải kiểm tra lại artifact và Javadoc khi thực hành.

> **Nguyên tắc gốc:** *Phiên bản thư viện mà trình build đã resolve* là đối tượng cần đối chiếu; trang web mới nhất chỉ là một nguồn tham khảo, không phải bằng chứng rằng code của dự án có API đó.

## 2. Phân biệt năm khái niệm “phiên bản”

| Khái niệm | Ví dụ | Trả lời câu hỏi |
| --- | --- | --- |
| **Phiên bản khai báo** | `spring-ai-bom:2.1.0` trong `pom.xml` hoặc Gradle | Nhóm muốn dùng nhánh nào? |
| **Phiên bản được resolve** | `spring-ai-model:2.1.0` trong dependency tree | Build thực sự dùng artifact nào, sau BOM và dependency conflict resolution? |
| **Phiên bản runtime** | JAR được classloader nạp trong artifact triển khai | Container thực sự chạy bytecode nào? |
| **Phiên bản tài liệu Reference** | Header `Spring AI 2.1.0` trên docs | Hướng dẫn, kiến trúc và ví dụ đang mô tả release nào? |
| **Phiên bản Javadoc/source** | Javadoc `Spring AI Parent 2.1.0 API`, tag `v2.1.0` | Chữ ký method/package và implementation thuộc bản nào? |

Ba dòng đầu **có thể khác nhau**. Ví dụ:

- Dự án khai BOM 2.1.0 nhưng một dependency khác khai explicit version 2.0.x, dẫn tới graph có module Spring AI lệch phiên bản.
- IDE còn cache dependency cũ, trong khi CI resolve lại.
- Một Spring Boot fat JAR cũ được deploy sau khi mã nguồn đã cập nhật.
- Docs dạng `/reference/` chuyển sang phiên bản mới nhất, còn dự án vẫn ở 1.1.
- Javadoc đường `/docs/2.1.x/` có thể chỉ tới **bản patch đang được xuất bản**, không phải mọi patch đã phát hành.

**Không đủ** nếu chỉ đọc `<spring-ai.version>` trong build file. Hãy xác nhận **dependency graph** và **artifact deploy**.

## 3. Sơ đồ quy trình chọn đúng nguồn

```mermaid
flowchart TD
    A["Bắt đầu: ví dụ không chạy / cần API memory"] --> B["Xác định build Maven hay Gradle"]
    B --> C["Đọc version Spring AI BOM + Spring Boot"]
    C --> D["Dependency tree / dependencyInsight"]
    D --> E{"Các module Spring AI cùng nhánh?"}
    E -->|"Không"| F["Sửa BOM/overrides/exclusions và build lại"]
    E -->|"Có"| G["Đọc Reference, kiểm tra banner version"]
    G --> H["Mở Javadoc class + Builder + interface"]
    H --> I{"Method/package thật sự tồn tại?"}
    I -->|"Không"| J["Chọn API đúng version hoặc nâng cấp có kế hoạch"]
    I -->|"Có"| K["Đối chiếu upgrade notes + release-tag source"]
    K --> L["Compile + deterministic tests + runtime smoke"]
    F --> D
    J --> L
    L --> M["Ghi lại evidence: version, link, test result"]
```

Quy trình này được áp dụng cho mọi câu hỏi dạng:

- “Tại sao `MessageChatMemoryAdvisor.Builder` không có method trong blog?”
- “Vì sao API `ChatMemory.CONVERSATION_ID` báo thiếu?”
- “Làm thế nào lưu tool calls qua nhiều lượt?”
- “Tại sao JDBC memory đổi thứ tự sau upgrade?”
- “`SessionAdvisors` ở dependency nào?”
- “Tài liệu đang nói `order(...)` hay `advisorOrder(...)`?”

## 4. Chọn cặp Spring AI – Spring Boot phù hợp

Theo bảng tương thích hiện tại của dự án Spring AI:

| Nhánh Spring AI | Nhánh Spring Boot được dự án ghép tương ứng | Hướng dẫn chọn tài liệu |
| --- | --- | --- |
| **1.1.x** | **3.5.x** | Reference 1.1 và Javadoc 1.1.x |
| **2.0.x** | **4.1.x** trong bảng dự án; tài liệu Getting Started cũng nêu hỗ trợ 4.0.x | Release/upgrade notes 2.0, đối chiếu Javadoc/build cụ thể |
| **2.1.x** | **4.2.x** | Reference 2.1, Javadoc 2.1.x, Session Memory |

Đây là **bảng mapping nhánh ở thời điểm biên soạn**, không phải cam kết mọi bản patch tương thích với mọi bản patch khác. Khi nâng Spring AI, hãy kiểm tra Spring Boot, Java, Spring Framework, starter và driver database tương ứng.

Spring AI BOM và Spring Boot BOM **khác vai trò**:

- `spring-ai-bom` quản lý phiên bản những artifact thuộc Spring AI.
- Spring Boot parent POM hoặc `spring-boot-dependencies` BOM quản lý hệ sinh thái Spring Boot và nhiều thư viện phụ thuộc.
- Cập nhật **chỉ** Spring AI BOM lên 2.1.0 nhưng giữ Boot 3.5.x **không phải kế hoạch nâng cấp được khuyến nghị**.
- Dùng phiên bản milestone/snapshot có thể cần repository riêng và có API thay đổi; không lẫn bản preview với bản GA.

Nguồn: [Spring AI GitHub — README / compatibility](https://github.com/spring-projects/spring-ai), [Spring AI — Getting Started](https://docs.spring.io/spring-ai/reference/getting-started.html), [Upgrading to 2.1.0](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html).

## 5. Bước một: đọc BOM và dependency tree trong Maven

### 5.1. Ví dụ Maven cho Spring AI 2.1.0

```xml
<properties>
    <java.version>17</java.version>
    <spring-ai.version>2.1.0</spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

**Đây là đoạn `pom.xml` minh họa, không phải toàn bộ POM chạy độc lập**; dự án vẫn phải dùng Spring Boot parent/BOM phù hợp (ví dụ Boot 4.2.x với Spring AI 2.1.x) và cấu hình provider. Giá trị Java 17 ở đây minh họa baseline; kiểm tra yêu cầu của đúng bản Spring Boot/JDK đang triển khai.

Nguyên tắc quan trọng: khi BOM đã quản lý một dependency, thường **không ghi `<version>` cho từng starter Spring AI**. Nếu cần override có chủ đích, hãy ghi lý do, phạm vi và test lại toàn bộ graph.

### 5.2. Tìm phiên bản Maven thực sự dùng

```bash
# Chạy trong thư mục dự án CỦA BẠN, không phải ví dụ này.
./mvnw dependency:tree -Dincludes=org.springframework.ai

# Kiểm tra POM sau khi kế thừa parent và import dependencyManagement.
./mvnw help:effective-pom

# Kiểm tra riêng version đã resolve cho module cụ thể.
./mvnw dependency:tree -Dincludes=org.springframework.ai:spring-ai-model
```

Trên Windows có Maven Wrapper, dùng `mvnw.cmd` thay `./mvnw`; nếu dự án không có wrapper, dùng `mvn` phù hợp. Với dự án nhiều module, chạy tại module ứng dụng đúng hoặc chọn module bằng `-pl`; không lấy dependency tree của một module khác rồi suy ra runtime của server.

Ví dụ kết quả **minh họa**:

```text
org.springframework.ai:spring-ai-starter-model-openai:jar:2.1.0
  \- org.springframework.ai:spring-ai-openai:jar:2.1.0
  \- org.springframework.ai:spring-ai-model:jar:2.1.0
```

Mục tiêu không phải tên mọi artifact phải xuất hiện giống đúng ba dòng trên (cây thật phức tạp hơn), mà là **phiên bản các module Spring AI được resolve phải nằm trên nhánh mà bạn chủ đích dùng**.

### 5.3. Nếu POM khai 2.1.0 nhưng runtime vẫn dùng 2.0.x?

Kiểm tra theo thứ tự:

1. Có dependency Spring AI nào khai version **tường minh** ở một submodule khác không?
2. Có parent/BOM khác quản lý hoặc ghi đè cùng artifact không?
3. Có dependency bắc cầu kéo module Spring AI cũ vào không?
4. CI và IDE có resolve từ cùng settings/mirror, repository, profile và lock/cached artifact không?
5. Artifact được deploy có đúng phiên bản vừa build không?

**Không dùng `-U`/xóa toàn bộ cache như phản xạ đầu tiên.** Trước hết xem graph và provenance, sau đó mới quyết định refresh cache có kiểm soát.

## 6. Bước một với Gradle: platform và dependencyInsight

Ví dụ `build.gradle` Groovy DSL:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform(
        'org.springframework.ai:spring-ai-bom:2.1.0')
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

Đây là **ví dụ dành cho nhánh Spring AI 2.1.x**, không phải hướng dẫn thay version trong mọi dự án; xem lại plugin Java/Boot, dependency management và quy định Gradle wrapper của repo đang dùng.

Xem graph:

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
    --dependency spring-ai-model \
    --configuration runtimeClasspath

./gradlew dependencyInsight \
    --dependency spring-ai-session-advisor \
    --configuration runtimeClasspath
```

Trên Windows, dùng `gradlew.bat` và đặt lệnh `dependencyInsight` trên **một dòng** hoặc dùng cú pháp xuống dòng hợp lệ của PowerShell/cmd; ký tự `\` phía trên dùng để xuống dòng trong shell Unix. Kiểm tra cả `compileClasspath` và `runtimeClasspath` nếu nghi lệch phiên bản compile/runtime.

### Cách đọc `dependencyInsight`

- `Selected by rule`/`By constraint`/`By conflict resolution` cho biết Gradle chọn version từ đâu.
- Nếu graph cho thấy một Spring AI module 2.0.x trong khi các module khác 2.1.x, đừng bắt đầu bằng việc đổi imports tùy tiện.
- `implementation platform(...)` đảm bảo version constraints theo BOM, nhưng explicit dependency/force/constraints khác vẫn có thể ảnh hưởng graph.
- Ở dự án multi-project, chạy `:my-app:dependencyInsight ...` hoặc chọn module chạy runtime, không chỉ root project.

### Chốt version trong build reproducible

Ngoài BOM, có thể sử dụng dependency locking, version catalog và CI validation của Gradle. Đặc biệt **không** đưa dependency `2.1.1-SNAPSHOT` vào production chỉ vì reference hiện đang hiển thị mã mới hơn. Snapshot có thể thay đổi mà không đổi tên version.

## 7. Bước hai: chọn đúng trang Reference Documentation

### 7.1. Reference không phải Javadoc

**Reference Documentation** giải thích kiến trúc, use case, cấu hình, hành vi và những giới hạn của một tính năng. Ví dụ trang Chat Memory trình bày:

- Sự khác nhau giữa memory window và full chat history.
- `MessageChatMemoryAdvisor` đưa lịch sử thành typed messages.
- `VectorStoreChatMemoryAdvisor` đưa ký ức gần nghĩa vào system text.
- Cách `conversationId` được truyền theo từng request.
- Repository có thể lưu lại những loại message nào.

**Javadoc** trả lời câu hỏi ở mức chữ ký Java: class thuộc package nào, có builder/method/constant nào, kiểu tham số và return type là gì, `@Deprecated` từ phiên bản nào.

**Upgrade Notes** giải thích vì sao một API bị đổi, ảnh hưởng và cách migrate.

**Release notes/GitHub tag** bổ sung trạng thái phát hành, bug fixes, implementation và commit tương ứng.

Để sửa một lỗi cụ thể, thường phải dùng **cả bốn**. Chỉ đọc một bài blog hoặc tài liệu “latest” là chưa đủ.

### 7.2. Link quan trọng và cách kiểm tra header

| Nguồn | Điểm bắt đầu | Phải tự kiểm tra |
| --- | --- | --- |
| Reference mới nhất | https://docs.spring.io/spring-ai/reference/ | Header thực tế; nó có thể đổi sang release mới |
| Reference nhánh 1.1 | https://docs.spring.io/spring-ai/reference/1.1/index.html | Header release 1.1.x được chọn |
| Reference nhánh 2.0 | https://docs.spring.io/spring-ai/reference/2.0/index.html | **Không chỉ tin URL:** xem header/milestone thực tế |
| Reference 2.1 | Chọn bản stable 2.1.0 từ selector trên trang Reference | Header có phải 2.1.0 hay một SNAPSHOT? |
| Javadoc 1.1.x | https://docs.spring.io/spring-ai/docs/1.1.x/api/ | Header “Spring AI Parent” và patch được xuất bản |
| Javadoc 2.1.x | https://docs.spring.io/spring-ai/docs/2.1.x/api/ | Header class cụ thể, chữ ký và `Since` |
| Upgrade Notes | https://docs.spring.io/spring-ai/reference/upgrade-notes.html | Năm/nhánh thay đổi và context của mục |
| Release tags | https://github.com/spring-projects/spring-ai/tags | Tag nào tương ứng artifact đang dùng? |

**Ví dụ bẫy đã kiểm chứng:** Tại thời điểm biên soạn, đường `/reference/2.0/index.html` có thể trả header `Spring AI 2.0.0-RC2` dù phần điều hướng liệt kê 2.0.2 là stable. Tương tự, `/reference/2.1-SNAPSHOT/` có header `2.1.1-SNAPSHOT`, **không phải** 2.1.0 GA. Vì vậy sau khi mở link phải đọc **header và cảnh báo “still in development”**, không chỉ slug URL.

**Quy tắc xử lý khi docs không khớp:** Dùng Javadoc của artifact/patch phù hợp và **release-tag source** để quyết định chữ ký API; dùng Reference gần nhất trong cùng nhánh để hiểu semantics nhưng ghi rõ bất kỳ khác biệt nào. Đừng sửa build theo một trang RC/SNAPSHOT khi dự án chạy GA.

### 7.3. Đọc nhãn stable, preview, snapshot

| Nhãn | Ý nghĩa | Cách dùng đúng |
| --- | --- | --- |
| **GA/stable** (`2.1.0`) | Artifact phát hành ổn định | Mặc định cho hệ thống production, theo chính sách hỗ trợ |
| **RC/Milestone** (`2.1.0-RC1`) | Bản thử trước GA; API vẫn có thể thay đổi | Chỉ dùng khi chủ động tham gia đánh giá, không suy ra API GA giống hệt |
| **SNAPSHOT** (`2.1.1-SNAPSHOT`) | Bản phát triển chưa cố định theo cùng version string | Chỉ tham khảo roadmap hoặc thử nghiệm có khóa artifact/commit |
| **Nhánh x** (`1.1.x`, `2.1.x`) | Alias tới patch hiện được xuất bản trong nhánh | Phải kiểm tra patch cụ thể và JAR đã resolve |
| **latest/current** | Alias chuyển theo thời gian | Phù hợp để khám phá, không đủ làm nguồn duy nhất khi sửa bug legacy |

## 8. Bước ba: đọc Javadoc từ package đến method

Một đường Javadoc thường có cấu trúc:

```text
https://docs.spring.io/spring-ai/docs/<version>/api/
    org/springframework/ai/chat/client/advisor/
    MessageChatMemoryAdvisor.html

.../MessageChatMemoryAdvisor.Builder.html
```

Đọc lần lượt:

1. **Header/version**: `Spring AI Parent 1.1.8 API` hay `2.1.0 API`?
2. **Package**: copy đúng `package org.springframework.ai....`; tên class giống nhưng package khác có thể khiến import sai.
3. **Declaration**: `class`, `interface`, `final`, extends/implements?
4. **Since/Deprecated**: được giới thiệu từ phiên bản nào, có `forRemoval` hay replacement không?
5. **Nested Class Summary**: builder nằm ở nested class hay class khác?
6. **Method Summary và Details**: method có overload nào, tham số `String` hay `PromptTemplate`, return builder hay value?
7. **Inherited methods**: method có thể đến từ interface/superclass; tìm cả trang Javadoc của supertype.
8. **Mô hình hành vi**: Javadoc mô tả contract, chưa chắc nêu hết side effects — phải xem Reference/source/test khi quan trọng.

### Một ví dụ Javadoc cụ thể

Ở [Javadoc `MessageChatMemoryAdvisor` 1.1.x](https://docs.spring.io/spring-ai/docs/1.1.x/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.html), header hiển thị `Spring AI Parent 1.1.8 API`. Ở [Builder 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.Builder.html), danh sách method có `build()`, `order(int)`, `scheduler(Scheduler)`; **không có `conversationId(String)`**.

Kết luận đúng:

- Với **artifact 2.1.0**, không tự gọi `.conversationId("abc")` trên builder.
- Phải truyền ID ở **request advisor context** khi dùng API này.
- Nếu tìm thấy ví dụ cũ có `.conversationId(...)`, hãy kiểm tra **chữ ký và release chính xác của ví dụ đó**. Upgrade notes nêu method này đã bị loại bỏ ở 2.0; một số ví dụ cũ hoặc trang tài liệu dùng alias có thể không phản ánh patch đang resolve.
- Không suy rằng **mọi** bản patch 1.1.x có cùng builder chỉ dựa vào một bài blog: chính Javadoc hiện tại của 1.1.x cũng cần đọc header patch.

Đặc biệt: **`@Deprecated` không có nghĩa method lập tức không tồn tại**. Nó có thể vẫn compile và chạy trong phiên bản hiện tại nhưng có lộ trình loại bỏ. Ngược lại, một method **đã removed** thường gây lỗi compile ngay.

## 9. Ví dụ đổi API thật: conversation ID giữa 1.1 và 2.0

Upgrade Notes của Spring AI 2.0 ghi nhận:

- `ChatMemory.DEFAULT_CONVERSATION_ID` bị loại bỏ.
- `MessageChatMemoryAdvisor` và `VectorStoreChatMemoryAdvisor` **yêu cầu** `ChatMemory.CONVERSATION_ID` ở mỗi request; thiếu ID gây `IllegalArgumentException`.
- Builder method `.conversationId(String)` để gắn ID mặc định đã bị loại bỏ.
- `BaseChatMemoryAdvisor.getConversationId(context, default)` đổi sang phương thức chỉ nhận context.

Đoạn code theo **hướng áp dụng Spring AI 2.0.x**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String answer = client.prompt()
        .user("Giải thích bộ nhớ hội thoại")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId))
        .call()
        .content();
```

`chatModel`, `chatMemory` và `authorizedConversationId` là các dependency/tham số của ứng dụng; **ID phải được server xác minh quyền sở hữu**, không phải default chung. Đoạn code này minh họa **cách gọi API**, chưa phải một class Java có đầy đủ bean/security config.

Code không nên sao chép sang Spring AI 2.0+:

```java
// SAI trên phiên bản đã bỏ method/constant.
var memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .conversationId("default")
        .build();

String id = ChatMemory.DEFAULT_CONVERSATION_ID;
```

**Cách đọc lỗi:** Nếu compiler báo `cannot find symbol: method conversationId(java.lang.String)`, đối chiếu `MessageChatMemoryAdvisor.Builder` của JAR đang resolve; không cần cài thêm thư viện chỉ để “tạo lại” method đã bị loại bỏ. Nếu compile được nhưng gọi `.call()` thiếu `ChatMemory.CONVERSATION_ID` gây lỗi runtime, đó là **điều kiện hợp đồng request** — không liên quan tới việc dùng JDBC hay InMemory.

## 10. Ví dụ đổi kiến trúc thật: Chat Memory → Session Memory 2.1

Ở Spring AI 2.1.0, `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và các repository Chat Memory tích hợp được **deprecated**, dự kiến bỏ ở **3.0.0**. `VectorStoreChatMemoryAdvisor` **không** nằm trong nhóm deprecated đó.

### Cách cũ: Chat Memory 1.1.x/2.0.x

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(10)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String answer = client.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedId))
        .call()
        .content();
```

### Hướng mới: Session Memory 2.1.0+

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = client.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

`sessionService` phải được cấu hình từ `SessionRepository` phù hợp (ví dụ starter JDBC Session trên Spring AI 2.1). Session Memory lưu **event log append-only** và dựng **active view**, không chỉ là thay tên `ChatMemoryRepository`.

| Thành phần cũ | Tương đương về mục đích trên 2.1 | Lưu ý |
| --- | --- | --- |
| `MessageChatMemoryAdvisor.builder(memory)` | `SessionAdvisors.builder(sessionService).build()` | Hai session advisors cùng quản lý turn và memory |
| `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` hoặc `SessionAdvisors.session(id)` | Key tương thích về giá trị nhưng không tự phân quyền |
| `MessageWindowChatMemory.maxMessages(n)` | Event filter/window/compaction | **Không** phải đơn giản thay `maxMessages` bằng một field mới |
| `ChatMemory.get/add/clear` | `SessionService` active messages / append / delete | Semantics log khác snapshot |
| `JdbcChatMemoryRepository` | `JdbcSessionRepository` | Bảng và migration khác nhau |

**Không được kết luận “deprecated = lỗi runtime”.** API Chat Memory cũ vẫn dùng được trong Spring AI 2.1.0, nhưng nên có kế hoạch migration khi tính toán tuổi thọ sản phẩm. Nếu ứng dụng đang chạy 2.0.x, ví dụ `SessionAdvisors` là **API phiên bản khác** chứ không phải một import cần tự sửa.

Và **không** đổi starter rồi nghĩ lịch sử cũ tự xuất hiện: `JdbcSessionRepository` không tự đọc bảng `SPRING_AI_CHAT_MEMORY`. Phải thiết kế migration dữ liệu, test replay, kiểm tra quyền, backup và rollback.

## 11. Những thay đổi hành vi mà chữ ký Javadoc không nói hết

Người học thường tập trung vào “code compile không?” nhưng có thể bỏ qua **behavioral compatibility**. Một số ví dụ thực:

| Khía cạnh | Thay đổi theo nhánh | Test bắt buộc |
| --- | --- | --- |
| `conversationId` | Từ 2.0 bắt buộc trên từng call với memory advisors | Gọi thiếu ID phải lỗi; ID hợp lệ không lẫn |
| Advisor order | Spring AI 2.0 điều chỉnh default memory order thành `HIGHEST_PRECEDENCE + 200` | Quan sát prompt/chain order; kiểm tra before/after |
| `ToolCallingAdvisor` | 2.0 tool loop di chuyển vào advisor; order mặc định `+300` | Kiểm tra history trong và ngoài vòng tool |
| Tool transcript | Với memory ngoài tool loop, thường chỉ ghi user và assistant final | Test repository sau tool, không suy từ prompt round hai |
| `MessageWindowChatMemory` | Cắt theo message nhưng giữ **ranh giới lượt** | Test window/role, nhất là nhiều tool messages |
| JDBC ordering | 2.0 thêm `sequence_id` bên cạnh timestamp | Schema migration và test nhiều message liên tiếp |
| Mongo ordering | 2.0 sửa kết quả từ reverse order sang chronological | Bỏ `Collections.reverse` workaround cũ nếu có |
| `ChatOptions` trong ChatClient | 2.0 thay quy ước nhận builder cho `.options(...)` | Kiểm tra overload và builder trên Javadoc |
| `PromptChatMemoryAdvisor` | Removed trong 2.0; dùng `MessageChatMemoryAdvisor` | Compile và so role/text trong prompt |
| `MessagePart` | 2.1 thêm nội dung có thứ tự/parts cho message | Kiểm tra tool/media/reasoning và equality |
| Session Memory | 2.1 đưa event log, active view và session advisors | Test lifecycle, tool replay, repository contract |

**Ví dụ JDBC:** Một database có thể biên dịch/chạy tốt khi nâng Spring AI, nhưng schema cũ chưa có `sequence_id` sẽ làm câu query hoặc insert thất bại. Đây là **schema compatibility**, không phải lỗi Javadoc. Kiểm tra upgrade notes, schema script, migration Flyway/Liquibase và thứ tự dữ liệu trước khi deploy.

**Ví dụ MongoDB:** Nếu ứng dụng từng tự `Collections.reverse(...)` vì bản cũ trả newest-to-oldest, khi repository được sửa trả oldest-to-newest, workaround sẽ làm lịch sử **đảo lần nữa**. Không thể phát hiện lỗi này chỉ bằng việc gọi method cùng tên.

## 12. Advisor order và tool loop: kiểm tra tài liệu theo bản

Spring AI 2.0+ đưa `ToolCallingAdvisor` vào advisor chain. Ở cấu hình 2.0/2.1 thường gặp:

```text
MessageChatMemoryAdvisor: HIGHEST_PRECEDENCE + 200
ToolCallingAdvisor:       HIGHEST_PRECEDENCE + 300
```

Advisor có **order nhỏ hơn chạy vòng ngoài**; với thứ tự mặc định, Memory Advisor nằm ngoài tool loop:

```mermaid
sequenceDiagram
    participant U as User
    participant M as MemoryAdvisor +200
    participant T as ToolCallingAdvisor +300
    participant L as ChatModel
    participant X as Tool
    U->>M: Turn mới + conversationId
    M->>M: Nạp history một lần
    M->>T: Forward prompt
    T->>L: Model round 1
    L-->>T: Tool call
    T->>X: Execute
    X-->>T: Tool result
    T->>L: Model round 2 (internal history)
    L-->>T: Assistant final
    T-->>M: Final response
    M->>M: Ghi user + assistant cuối
    M-->>U: Answer
```

Nếu chuyển memory advisor **vào** tool loop, nó có thể lưu tool messages nhưng cần cấu hình tránh prompt bị lặp giữa internal history và memory. API, tên builder method, auto-registration và mức hỗ trợ của repository **phải được đối chiếu với Javadoc đúng patch**.

Một ví dụ đặc biệt cho việc **không tin blog cũ**:

- Có tài liệu mô tả builder method `.advisorOrder(...)`.
- Javadoc `MessageChatMemoryAdvisor.Builder` của Spring AI **2.1.0** lại hiển thị `.order(int)`.
- **Chỉ dùng tên method mà Javadoc artifact đang dùng thực sự cung cấp**. Đọc đoạn hướng dẫn trước–sau của upgrade notes để biết ngữ cảnh, không bỏ qua mâu thuẫn này.

Với code của dự án dùng 2.1.0:

```java
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.core.Ordered;

var innerAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(Ordered.HIGHEST_PRECEDENCE + 400)
        .build();
```

Đây chỉ là **một phần cấu hình**; muốn history trong tool loop chính xác còn phải kiểm soát `ToolCallingAdvisor`, cách auto-register và repository tool-message support. **Không** lấy `.order(+400)` làm “thuốc sửa” khi chưa có integration test.

## 13. VectorStoreChatMemoryAdvisor: builder template khác phiên bản

`VectorStoreChatMemoryAdvisor` lưu/truy hồi ký ức theo vector và đưa memory vào text của system prompt. Nó khác `MessageChatMemoryAdvisor` ở cách dựng prompt, khả năng giữ role/thứ tự và chi phí embedding.

Trong Javadoc Spring AI **2.1.0**, builder ở package:

```text
org.springframework.ai.chat.client.advisor.vectorstore
    .VectorStoreChatMemoryAdvisor
```

Javadoc liệt kê:

```java
VectorStoreChatMemoryAdvisor.builder(vectorStore)
        .defaultTopK(4)
        .systemPromptTemplate(memoryTemplate)
        .build();
```

Trong đó `memoryTemplate` là `PromptTemplate` có các placeholder yêu cầu `{instructions}` và `{long_term_memory}` theo bản 2.1.0. Nếu gặp blog gợi ý `promptTemplate(...)` hay `withTopK(...)`, **đừng tự tin dùng** khi chưa kiểm tra method summary của Builder đúng phiên bản.

Lộ trình xác minh:

1. Mở [Javadoc VectorStoreChatMemoryAdvisor.Builder 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.Builder.html).
2. Xác định package, `systemPromptTemplate(PromptTemplate)` và `defaultTopK(int)`.
3. Mở Reference 2.1 về định dạng memory entry, XML escaping và placeholders.
4. Kiểm tra phiên bản `spring-ai-vector-store-advisor` đã resolve, không chỉ `spring-ai-model`.
5. Viết test template + metadata filter `conversationId` và quyền sở hữu tenant; code compile **không** chứng minh tránh rò dữ liệu.

## 14. Phân biệt lỗi compile, lỗi linkage và lỗi behavior

| Triệu chứng | Nguyên nhân cần ưu tiên nghi ngờ | Cách xác minh |
| --- | --- | --- |
| `Cannot resolve symbol SessionAdvisors` | Dự án chưa ở 2.1 hoặc thiếu `spring-ai-session-advisor` | Dependency tree, Javadoc Since=2.1.0, đúng starter |
| `Cannot find symbol conversationId(...)` | Builder version hiện tại không có method | Javadoc Builder của exact JAR, upgrade notes |
| `ClassNotFoundException` hoặc `NoClassDefFoundError` | Class không nằm trong runtime classpath hoặc đã chuyển module | Runtime dependency graph, packaged JAR, import/package |
| `NoSuchMethodError` | Compile với API có method nhưng runtime nạp class không có method tương ứng | So compile/runtime dependency versions, duplicate JAR, deployment |
| `NoSuchFieldError` | Field/constant không khớp binary runtime | Javadoc field, binary signatures, dependency conflict |
| `IllegalArgumentException: conversationId missing` | Request không truyền key bắt buộc, dù class/method tồn tại | Trace advisor context theo mỗi call |
| `UnsatisfiedDependencyException` | Starter/bean condition hoặc Boot–AI mismatch | Auto-config report, dependency graph và starter docs |
| `SQL column sequence_id not found` | JDBC schema chưa migrate cho Spring AI 2.0+ | Schema catalog, Flyway/Liquibase, upgrade notes |
| Tool transcript mất | Memory ngoài tool loop hoặc repository không lưu tool types | Order, prompt round capture, repository readback |
| Model đọc history sai thứ tự | Workaround cũ, backend/order thay đổi | Test exact role/order trên repository mới |
| Hai prompt giống nhau trong một turn | Manual history + advisor nạp trùng hoặc nhiều tool rounds | Capture prompt, đếm advisor executions và request ID |

**`NoSuchMethodError` không nên chữa bằng cách sửa ngay câu lệnh Java** nếu source đã compile. Nó thường là **binary incompatibility ở runtime**: phải xác định JAR thực được nạp từ classpath/container.

### Tìm binary class thực tế (không chỉnh code trước)

Trong một Java project có quyền debug, có thể xem đường nạp class:

```java
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;

public final class SpringAiBinaryProbe {

    public static void main(String[] args) {
        Class<?> type = MessageChatMemoryAdvisor.class;
        var source = type.getProtectionDomain().getCodeSource();

        System.out.println("Class: " + type.getName());
        System.out.println("Loaded from: " +
                (source == null ? "unknown" : source.getLocation()));

        Package pkg = type.getPackage();
        String version = pkg == null
                ? null : pkg.getImplementationVersion();
        System.out.println("Manifest version: " + version);
    }
}
```

**Lưu ý:** `getImplementationVersion()` có thể trả `null` nếu JAR/manifest không cung cấp thuộc tính tương ứng. Không coi giá trị null là lỗi. `getCodeSource()` và đường dẫn có thể không phản ánh đầy đủ nested JAR/classloader của mọi hình thức deploy; kết hợp với build artifact listing và dependency graph.

Nếu cần kiểm tra chữ ký ở JAR đã resolve, công cụ JDK `javap` có thể hỗ trợ:

```bash
# Thay path-to-exact-jar.jar bằng JAR cụ thể đã resolve.
javap -classpath path-to-exact-jar.jar \
  'org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor$Builder'
```

**Không dùng output Javadoc “current” để bác bỏ `javap` của JAR thực đang chạy**. Nếu `javap` cho thấy method vắng mặt, code phải dùng API đúng bản hoặc phải đổi artifact có kế hoạch.

## 15. Checklist khi đọc một ví dụ trên mạng

Giả sử bạn tìm một đoạn code:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();
```

Đoạn này có thể tương thích với nhiều phiên bản, nhưng **chưa đủ để đưa vào production**. Hãy điền bảng provenance:

| Câu hỏi | Cách xác minh | Evidence cần giữ |
| --- | --- | --- |
| Ví dụ viết cho bản nào? | Header URL, commit/tag trong bài viết | Link chính xác và ngày kiểm tra |
| Dự án đang chạy bản nào? | BOM, Maven/Gradle resolved graph | Module versions thực |
| Class ở package nào? | Javadoc class declaration | Fully qualified class name |
| Builder có method này không? | Javadoc nested Builder và `javap` | Method signature |
| Có cần conversation ID không? | Reference + upgrade notes | Request precondition |
| Có thay đổi default order không? | Javadoc/Reference/tool loop docs | Expected advisor chain |
| Repository lưu được những message types nào? | Repository docs + round-trip tests | Backend support matrix |
| Có data migration không? | Upgrade Notes, schema script | Migration plan |
| Lỗi ở compile hay runtime? | Build log, loaded JAR | Error class và root cause |
| Security/isolation đã đúng chưa? | Test cross-tenant và tool auth | Test results, không dùng dữ liệu thật |

Không nên suy luận “API có mặt nên chức năng tự động được bật”. Ví dụ có `MessageChatMemoryAdvisor` trong classpath không có nghĩa ứng dụng đã gắn advisor vào `ChatClient`; có `JdbcChatMemoryRepository` không có nghĩa schema/index đã được migrate; có `SessionAdvisors` không có nghĩa dữ liệu cũ tự chuyển sang Session.

## 16. Kiểm chứng bằng compile và test độc lập với LLM

Sau khi chọn đúng API, hãy kiểm chứng ở ba lớp:

### 16.1. Kiểm tra chữ ký ở compile time

Ví dụ với **Spring AI 2.0.x**:

```java
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

public final class MemoryAdvisorApiCheck {

    public static MessageChatMemoryAdvisor build(ChatMemory memory) {
        return MessageChatMemoryAdvisor.builder(memory).build();
    }
}
```

Code compile giúp xác minh **class/method hiện có trong compile classpath**; nó **không** bảo đảm runtime load đúng cùng JAR. Với `SessionAdvisors`, tạo test compile riêng chỉ trên module 2.1.x; không dùng code này làm nguồn import cho dự án 1.1/2.0.

### 16.2. Kiểm tra hợp đồng conversation ID

Với `ChatClient` có `MessageChatMemoryAdvisor` trên Spring AI 2.0+, một test đơn giản dùng `ChatModel` giả:

```java
package com.example.versionchecks;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class ConversationIdContractTest {

    @Test
    void requiresConversationIdOnEachCall() {
        ChatModel model = mock(ChatModel.class);
        when(model.call(any(Prompt.class))).thenReturn(
                ChatResponse.builder()
                        .generations(List.of(
                                new Generation(new AssistantMessage("OK"))))
                        .build());

        ChatMemory memory = MessageWindowChatMemory.builder().build();
        ChatClient client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();

        assertThrows(IllegalArgumentException.class, () ->
                client.prompt().user("Xin chào").call().content());
    }
}
```

**Phạm vi:** Test này dùng API từ 2.0.x trở lên, không áp ngược cho mọi bản 1.1.x. Nó kiểm tra điều kiện bắt buộc; nên thêm positive test truyền `ChatMemory.CONVERSATION_ID` đúng và test hai conversation keys không trộn lịch sử.

### 16.3. Kiểm tra hành vi khi có tool, DB và stream

Sau compile/test cơ bản, chạy các test tương ứng sản phẩm:

- Một lượt không tool → repository có đúng user/final assistant.
- Một lượt có tool → kiểm tra **mấy model rounds** và **những message types thực sự được lưu** theo advisor order.
- JDBC schema từ 1.x nâng 2.0 → có `sequence_id`, thứ tự role đúng và metadata timestamp không làm equality test thất bại ngoài dự kiến.
- Hai conversation IDs thuộc hai người khác nhau → không có cross-tenant leak.
- `.stream()` hoàn tất, lỗi hoặc cancel → không tuyên bố assistant final đã persist khi chưa xác minh.
- Với 2.1 Session Memory → đọc active messages, event log, tool replay và phiên bản repository; kiểm tra migration dữ liệu thực.

**Không dùng lời đáp ngẫu nhiên của LLM làm assertion duy nhất.** Capture prompt gửi model, repository readback và số lần gọi model; test behavior nên có khả năng tái hiện khi đổi provider.

## 17. Quy trình nâng cấp phiên bản không mất dữ liệu

### Tình huống giả định

Ứng dụng đang có:

```text
Spring Boot 3.5.x
Spring AI 1.1.x
ChatMemory + MessageChatMemoryAdvisor
JdbcChatMemoryRepository (lưu nhiều conversation IDs)
```

Nhóm muốn chuyển lên Spring AI 2.1.x với Session Memory và Spring Boot 4.2.x.

Không nên xem đây là một thao tác “đổi số version trong POM”; cần chia thành các giai đoạn:

1. **Chụp baseline:** Ghi resolved dependencies, schema/index, số message/conversation, test role/window/tool behavior.
2. **Đọc upgrade notes 1.1 → 2.0:** Tìm `PromptChatMemoryAdvisor` removed, `conversationId` bắt buộc, `ToolCallingAdvisor` và `sequence_id`.
3. **Đọc upgrade notes 2.0 → 2.1:** Tìm Session Memory, deprecation, `MessagePart`, builder/properties và Spring Boot 4.2.
4. **Lập ma trận dependency:** Spring AI BOM, Boot parent/plugin, model provider, vector starter, JDBC driver và test dependencies phải phù hợp.
5. **Chạy compile/unit test ở nhánh nâng cấp:** Sửa imports và builder methods theo Javadoc của exact version.
6. **Làm migration schema và dữ liệu:** JDBC Chat Memory → Session JDBC không chung bảng. Thực hiện trên bản sao, verify order/role/tool types, có backup/rollback.
7. **Test hành vi kết hợp:** tool loop, streaming, concurrency, cross-tenant, retention, token budget.
8. **Canary:** So read/write latency, error rate, prompt tokens, correctness và số lượt mất/trùng.
9. **Cutover có kiểm soát:** Chỉ đưa lên production sau khi dữ liệu và API mới đã được xác minh.

Một sơ đồ ngắn:

```mermaid
flowchart LR
    A["1.1.x + Boot 3.5"] --> B["Đọc upgrade 2.0: API + sequence_id"]
    B --> C["2.0.x + Boot 4.1: chạy tests"]
    C --> D["Đọc upgrade 2.1: Session + MessagePart"]
    D --> E["2.1.x + Boot 4.2: migration"]
    E --> F["Contract tests + canary"]
    F --> G["Cutover / rollback-ready"]
```

**Cân nhắc:** Không nhất thiết phải **deploy sản phẩm trung gian 2.0** nếu đội có thể test/migrate tuần tự trong nhánh nâng cấp, nhưng phải đọc và xử lý đầy đủ **cả hai tập breaking changes**. Việc đi thẳng 1.1 → 2.1 chỉ qua một lần đổi BOM dễ bỏ sót lỗi tiềm ẩn.

## 18. Ma trận tra cứu nhanh cho bài thực hành

| ID | Câu hỏi / lỗi | Trang đầu tiên nên đọc | Bằng chứng tiếp theo |
| --- | --- | --- | --- |
| V01 | `ChatMemory.CONVERSATION_ID` có bắt buộc không? | Reference Chat Memory đúng nhánh | Upgrade Notes 2.0 và test missing ID |
| V02 | `conversationId(...)` không compile | Javadoc Builder đúng patch | Dependency tree, removed API |
| V03 | `PromptChatMemoryAdvisor` ở đâu? | Upgrade Notes 2.0 | Javadoc 1.x và replacement |
| V04 | `SessionAdvisors` không tìm thấy | Javadoc 2.1, Session Reference | BOM, dependency `spring-ai-session-advisor` |
| V05 | Không biết `.order` hay `.advisorOrder` | Javadoc exact Builder | `javap` của resolved JAR |
| V06 | Tool call được lưu khác nhau | Tool Calling Loop theo version | Capture prompts, repository/tool tests |
| V07 | JDBC báo thiếu `sequence_id` | Upgrade Notes 2.0 | Schema migration + SQL catalog |
| V08 | MongoDB lịch sử bị đảo | Upgrade Notes 2.0 | Repository round-trip test |
| V09 | `VectorStoreChatMemoryAdvisor` thiếu template method | Javadoc vectorstore Builder | Module version/required placeholders |
| V10 | `getText()` không còn đủ cho message | Upgrade Notes 2.1 MessagePart | Test ordered parts/media/tool |
| V11 | `NoSuchMethodError` ở production | Dependency tree + runtime classpath | Loaded code source, `javap` |
| V12 | `NoClassDefFoundError` sau nâng starter | Modules/Starters Reference | Runtime classpath/auto-config report |
| V13 | Lịch sử biến mất sau đổi Session JDBC | Migrating to Session Memory | Kiểm tra bảng cũ/mới và dữ liệu migration |
| V14 | Memory context quá dài | Chat Memory/Session Memory version đúng | Window/compaction, token usage |
| V15 | Hai user có cùng conversation ID | Memory API + kiến trúc phân quyền | Test ACL trước gọi memory/model |
| V16 | Snapshot hoặc Javadoc nói khác blog | Javadoc patch / release tag | API contract test và ghi chú mâu thuẫn |

### Bài tập 1 — Xác định version từ build

Với một dự án Maven/Gradle thử nghiệm, ghi lại Spring Boot version, Spring AI BOM version, version thực của `spring-ai-model` và module advisor. Ghi chính xác command/bằng chứng, phân biệt version **khai báo** và **được resolve**.

### Bài tập 2 — Đối chiếu hai Javadocs

Mở Javadoc `MessageChatMemoryAdvisor.Builder` ở 1.1.x và 2.1.x. Ghi header version, package, method summary, method `order(int)` và việc có/không có `conversationId(String)` trên những patch đang được xuất bản. Đối chiếu Upgrade Notes 2.0 và giải thích vì sao **không nên kết luận theo một đường URL chứa “x”**.

### Bài tập 3 — Viết test missing conversation ID

Trên Spring AI 2.0.x/2.1.0, dùng mock `ChatModel`, `MessageChatMemoryAdvisor` và `ChatClient`. Test một request thiếu `ChatMemory.CONVERSATION_ID` phải ném lỗi; test request có key được cấp quyền thì thành công.

### Bài tập 4 — Tìm thay đổi behavior

Đọc upgrade notes về `sequence_id` của JDBC và thứ tự MongoDB. Tạo fixture nhiều user/assistant messages, kiểm tra role/order sau reload. Giải thích vì sao “code compile” không phải đủ để xác nhận migration thành công.

### Bài tập 5 — Phân biệt snapshot Chat Memory và event log Session

Trên Spring AI 2.1.0, đặt `SessionAdvisors` vào một ứng dụng thử và ghi một lượt có tool read-only. So event log/active view với `MessageWindowChatMemory` cũ. Chứng minh cần migration dữ liệu và ACL riêng, không chỉ thay class.

## 19. Checklist cuối cùng và tài liệu tham khảo

### Checklist 10 điểm trước khi sao chép một ví dụ

- [ ] Đã xác định **Spring AI version khai báo, được resolve và runtime**.
- [ ] Đã xác định **Spring Boot version**, mapping compatibility và dependency management.
- [ ] Đã mở Reference đúng nhánh và **đọc header**, không chỉ nhìn URL.
- [ ] Đã phân biệt GA/RC/Milestone/SNAPSHOT và alias `current`/`x`.
- [ ] Đã mở Javadoc của **class, nested Builder, interface và package** liên quan.
- [ ] Đã so method signatures/overloads/`Since`/`Deprecated` với JAR đang dùng.
- [ ] Đã đọc upgrade notes cho **mọi bước phiên bản trung gian**.
- [ ] Đã kiểm tra advisor order, repository capability, conversation ID và tool loop.
- [ ] Đã test compile, request preconditions, history isolation, DB schema và runtime.
- [ ] Đã ghi lại **nguồn + version + ngày kiểm tra + kết quả test** để người khác tái lập.

### Tài liệu chính thức để tiếp tục

1. [Spring AI Reference — bản hiện hành](https://docs.spring.io/spring-ai/reference/): chọn đúng release trong version selector; **đọc header** trước khi dùng.
2. [Spring AI Reference — 1.1](https://docs.spring.io/spring-ai/reference/1.1/index.html): ví dụ API trên nhánh 1.1 và tài liệu tương ứng.
3. [Spring AI Reference — 2.0](https://docs.spring.io/spring-ai/reference/2.0/index.html): lưu ý URL nhánh có thể hiện banner bản RC; phải đối chiếu Javadoc/patch.
4. [Spring AI — Getting Started và BOM](https://docs.spring.io/spring-ai/reference/getting-started.html): dependency management và repository dùng cho GA/snapshot.
5. [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): breaking changes về `conversationId`, advisor, tool loop, Mongo/JDBC, Session.
6. [Spring AI — Upgrading to 2.1.0](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html): Spring Boot 4.2, `MessagePart`, deprecation và Session Memory; xem banner để tránh nhầm snapshot với GA.
7. [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): mapping API cũ/mới và lưu ý không chung bảng.
8. [Javadoc `MessageChatMemoryAdvisor` — 1.1.x](https://docs.spring.io/spring-ai/docs/1.1.x/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.html): chữ ký class và Builder theo patch.
9. [Javadoc `MessageChatMemoryAdvisor.Builder` — 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.Builder.html): `order(int)`, `scheduler(Scheduler)`, `build()`.
10. [Javadoc `VectorStoreChatMemoryAdvisor.Builder` — 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.Builder.html): `systemPromptTemplate(PromptTemplate)` và `defaultTopK(int)`.
11. [Javadoc `SessionAdvisors` — 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/advisor/SessionAdvisors.html): class có `Since: 2.1.0` và cách cấu hình session.
12. [Spring AI GitHub — Tags](https://github.com/spring-projects/spring-ai/tags): đối chiếu source của release, không dùng branch `main` làm bằng chứng duy nhất cho bản cũ.

**Kết luận:** Học Spring AI Memory Advisors bền vững đòi hỏi đọc đúng **phiên bản của build và binary**, không chỉ phiên bản của một trang hướng dẫn. Khi Reference, Javadoc, upgrade notes và dependency tree cùng chỉ về một release, bạn mới có cơ sở chắc chắn để quyết định tên API, package, cấu hình advisor, hợp đồng repository và chiến lược nâng cấp. Kết thúc bằng **kiểm thử hành vi**, vì có những thay đổi như tool loop, message ordering và schema database không thể phát hiện qua chữ ký Java đơn thuần.
