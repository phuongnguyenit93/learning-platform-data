# Viết template tạo dịch vụ Java với catalog descriptor và tài liệu ban đầu

Trong bài thực hành này, bạn sẽ xây dựng một **Software Template** của Backstage để thành viên nhóm tạo dịch vụ Java mới theo một quy trình tự phục vụ thống nhất. Người dùng nhập tên dịch vụ, mô tả, owner, system, tổ chức GitHub và phiên bản Java. Scaffolder dùng các giá trị đó để tạo repository từ skeleton, sinh `catalog-info.yaml`, thêm tài liệu TechDocs ban đầu, chạy quy trình publish repository và đăng ký Component vào Software Catalog.

Kết quả là một repository Java có cấu trúc ban đầu nhất quán, có người sở hữu rõ ràng, xuất hiện trong catalog và có tài liệu vận hành để nhóm tiếp tục hoàn thiện. Bài tập tập trung vào việc nối các thành phần của Backstage thành một luồng tạo dịch vụ hoàn chỉnh: **Software Templates → Scaffolder actions → Git repository → Software Catalog → TechDocs**.

## 1. Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

1. Giải thích vai trò của Template entity, Scaffolder, skeleton và action.
2. Khai báo form tham số có kiểm tra dữ liệu và picker lấy owner/system từ catalog.
3. Tạo skeleton cho một Java service có Maven, health endpoint, CI workflow và Dockerfile.
4. Sinh `catalog-info.yaml` với `kind: Component`, owner, system, lifecycle và TechDocs annotation.
5. Viết `mkdocs.yml` cùng tài liệu khởi đầu để TechDocs có thể xây dựng trang tài liệu.
6. Cấu hình bước publish repository và register Component bằng Scaffolder.
7. Kiểm thử template, kiểm tra quyền, secret và xử lý các lỗi thường gặp.

## 2. Kiến trúc của luồng tự phục vụ

Template được lưu trong repository do Platform Engineering quản lý. Backstage đọc file template và hiển thị form trong mục Create. Khi người dùng gửi form, Scaffolder chạy lần lượt các bước: lấy skeleton, thay các biến mẫu, tạo repository GitHub, sau đó đăng ký descriptor của repository vào Software Catalog.

```mermaid
flowchart TD
    U[Developer mở Backstage Create] --> F[Điền form Java service]
    F --> T[Software Template]
    T --> S[Scaffolder task]
    S --> A[fetch:template]
    A --> G[Skeleton Java + catalog-info + docs]
    G --> P[publish:github]
    P --> R[Repository GitHub]
    R --> C[catalog:register]
    C --> SC[Software Catalog Component]
    SC --> TD[TechDocs đọc docs/]
    SC --> D[Developer mở trang Component]
```

Mỗi phần có một trách nhiệm:

| Thành phần | Trách nhiệm |
|---|---|
| Software Template | Mô tả form, tham số, bước thực hiện và kết quả hiển thị |
| Scaffolder | Điều phối task, truyền tham số và gọi các action đã đăng ký |
| `fetch:template` | Sao chép skeleton và render biến mẫu |
| `publish:github` | Tạo repository và đẩy nội dung đã render lên GitHub |
| `catalog:register` | Đăng ký descriptor của Component vào catalog |
| `catalog-info.yaml` | Khai báo metadata, owner, system và annotation của Component |
| TechDocs | Xây dựng tài liệu từ Markdown và cấu hình MkDocs trong repository |

Template entity và Component entity là hai loại entity khác nhau. Template mô tả cách tạo phần mềm; Component mô tả dịch vụ cụ thể được tạo ra. `catalog:register` trong luồng này đăng ký Component mới, còn chính template cần được đưa vào catalog như một `kind: Template` để xuất hiện trong giao diện Create.

## 3. Chuẩn bị môi trường và repository template

### 3.1. Điều kiện tiên quyết

Bạn cần một Backstage instance thử nghiệm có:

- Catalog và Scaffolder đã được cài đặt, chạy được.
- Một nhóm owner, ví dụ `group:default/platform-engineering`, đã có trong catalog.
- Ít nhất một `System` để chọn trong form.
- GitHub integration đã được cấu hình và backend có quyền tạo repository trong tổ chức thử nghiệm.
- TechDocs đã được cấu hình để build và publish tài liệu.
- Một tài khoản developer có quyền chạy Scaffolder task.

Tên package và cách đăng ký backend module có thể khác giữa Backstage backend kiểu cũ và backend mới. Dùng các package cùng release line với phiên bản Backstage đang chạy; không trộn package của các release khác nhau.

### 3.2. Cấu trúc repository

Tạo một repository quản lý template, ví dụ `platform-templates`, với cấu trúc:

```text
platform-templates/
└── templates/
    └── java-service/
        ├── template.yaml
        └── skeleton/
            ├── catalog-info.yaml
            ├── pom.xml
            ├── Dockerfile
            ├── README.md
            ├── mkdocs.yml
            ├── .gitignore
            ├── .github/
            │   └── workflows/
            │       └── ci.yml
            ├── docs/
            │   ├── index.md
            │   └── runbook.md
            └── src/
                ├── main/java/com/example/Application.java
                └── test/java/com/example/ApplicationTest.java
```

Thư mục `skeleton` chứa file sẽ được sao chép vào repository dịch vụ. File `template.yaml` nằm bên ngoài skeleton vì nó mô tả cách Scaffolder tạo repository, không phải file runtime của Java service.

### 3.3. Đăng ký template repository với Backstage

Đưa `template.yaml` vào catalog bằng một trong các cách mà tổ chức cho phép: thêm catalog location có kiểm soát trong cấu hình, dùng luồng import của catalog hoặc quản lý location qua repository/platform automation.

Ví dụ catalog location trỏ tới file template trên GitHub:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme-platform/platform-templates/blob/main/templates/java-service/template.yaml
      rules:
        - allow: [Template]
```

Thay `acme-platform` bằng tổ chức thật. Cấu hình trên chỉ là ví dụ cho một location được quản trị; không thêm URL tùy ý do người dùng cung cấp vào catalog config. Sau khi đăng ký, xác minh catalog có entity `kind: Template` với tên `java-service-template` và template xuất hiện trong giao diện Create.

Khi cập nhật template, refresh location tương ứng trong Catalog để Backstage ingest phiên bản mới; nếu không, giao diện Create có thể tiếp tục hiển thị metadata hoặc nội dung template cũ.

## 4. Viết Software Template

Tạo `templates/java-service/template.yaml` với nội dung sau. Đây là ví dụ sử dụng API template `scaffolder.backstage.io/v1beta3`; hãy xác nhận API version và action versions tương thích với Backstage instance của bạn.

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: java-service-template
  title: Java service
  description: Tạo Java service với Maven, catalog metadata và TechDocs
  tags:
    - java
    - maven
    - service
    - techdocs
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Thông tin dịch vụ
      required:
        - description
        - owner
        - system
        - repoUrl
      properties:
        description:
          title: Mô tả
          type: string
          minLength: 12
          maxLength: 180
        owner:
          title: Nhóm sở hữu
          type: string
          description: Nhóm chịu trách nhiệm vận hành dịch vụ
          ui:field: OwnerPicker
          ui:options:
            allowArbitraryValues: false
            catalogFilter:
              - kind: Group
        system:
          title: System
          type: string
          description: System mà dịch vụ này là một phần
          ui:field: EntityPicker
          ui:options:
            allowArbitraryValues: false
            catalogFilter:
              - kind: System
            defaultKind: System
    - title: Nơi lưu repository và runtime
      required:
        - repoUrl
        - javaVersion
      properties:
        repoUrl:
          title: GitHub repository
          type: string
          description: Chọn organization và tên repository trong danh sách được phép
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
            allowedOwners:
              - acme-platform
        javaVersion:
          title: Java version
          type: string
          enum:
            - '17'
            - '21'
          default: '21'
  steps:
    - id: fetch
      name: Tạo project từ skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.repoUrl | parseRepoUrl | pick('repo') | lower }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}
          system: ${{ parameters.system }}
          githubOrg: ${{ parameters.repoUrl | parseRepoUrl | pick('owner') }}
          repoUrl: ${{ parameters.repoUrl }}
          javaVersion: ${{ parameters.javaVersion }}

    - id: publish
      name: Tạo GitHub repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: ${{ parameters.description }}
        defaultBranch: main
        repoVisibility: private

    - id: register
      name: Đăng ký Component vào catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

  output:
    links:
      - title: Mở GitHub repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Mở Component trong catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
```

### 4.1. Đọc hiểu form parameters

`repoUrl` dùng `RepoUrlPicker` để chọn host, organization và tên repository; ví dụ này chỉ cho phép `github.com` và organization `acme-platform`. Thay allowlist bằng tổ chức đã được platform team phê duyệt. Template dùng filter `parseRepoUrl` và `pick` để tách tên repository và organization thành các giá trị skeleton.

`owner` dùng `OwnerPicker` với `catalogFilter` để chỉ hiển thị Group có trong catalog và không cho nhập giá trị tùy ý. `system` dùng `EntityPicker` và lọc chỉ các entity `System`, tránh nhập một tên không có trong catalog.

`RepoUrlPicker` giới hạn host và organization hiển thị trong form; quyền thực tế vẫn do GitHub integration identity và policy của organization quyết định. `javaVersion` giới hạn các baseline được platform team hỗ trợ.

### 4.2. Đọc hiểu các bước Scaffolder

1. `fetch:template` đọc thư mục `skeleton`, thay các biểu thức `{{ values.* }}` và tạo workspace của task.
2. `publish:github` tạo repository theo `repoUrl`, rồi publish nội dung workspace. Action trả về URL repository và URL nội dung repository.
3. `catalog:register` dùng `repoContentsUrl` để tìm `catalog-info.yaml` trong repository mới và đăng ký Component.

Các step được tham chiếu bằng `id`. Biểu thức `${{ parameters.* }}` đọc dữ liệu form; `${{ steps.publish.output.* }}` đọc output của step publish. Không nhầm cú pháp biểu thức Scaffolder `${{ ... }}` với cú pháp render file skeleton `{{ values.* }}`.

Repository đã tồn tại có thể khiến bước publish thất bại. Template cần có quy tắc tên repository và hướng dẫn xử lý khi chạy lại; không tự xóa repository hoặc ghi đè nội dung có sẵn để làm cho task chạy qua.

## 5. Sinh catalog descriptor cho dịch vụ

Trong `skeleton/catalog-info.yaml`, khai báo Component của dịch vụ được tạo:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: {{ values.name }}
  description: {{ values.description | dump }}
  tags:
    - java
    - maven
  annotations:
    github.com/project-slug: {{ values.githubOrg }}/{{ values.name }}
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: {{ values.owner | dump }}
  system: {{ values.system | dump }}
```

Các trường quan trọng:

- `metadata.name` là định danh Component trong catalog và phải ổn định, duy nhất trong namespace tương ứng.
- `metadata.description` giúp người đọc hiểu dịch vụ làm gì.
- `github.com/project-slug` liên kết Component với repository GitHub theo convention của GitHub integration.
- `backstage.io/techdocs-ref: dir:.` yêu cầu TechDocs lấy tài liệu từ thư mục gốc của repository.
- `spec.owner` liên kết dịch vụ với nhóm chịu trách nhiệm.
- `spec.system` đặt dịch vụ vào đúng hệ thống nghiệp vụ/kỹ thuật.
- `lifecycle: experimental` phản ánh trạng thái ban đầu; owner cập nhật khi dịch vụ đạt tiêu chí production của tổ chức.

Filter `dump` giúp serialize giá trị chuỗi thành dạng YAML an toàn hơn, đặc biệt với mô tả có dấu nháy hoặc dấu hai chấm. Kiểm tra output đã render bằng YAML parser trước khi publish. Owner và system phải là entity reference hợp lệ, không phải display name tự do.

## 6. Tạo Java service skeleton

### 6.1. Maven project

Tạo `skeleton/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>{{ values.name }}</artifactId>
  <version>0.1.0-SNAPSHOT</version>
  <name>{{ values.name }}</name>

  <properties>
    <maven.compiler.release>{{ values.javaVersion }}</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <junit.version>5.11.4</junit.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>${junit.version}</version>
      <scope>test</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
        <configuration>
          <release>${maven.compiler.release}</release>
        </configuration>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.5.2</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-jar-plugin</artifactId>
        <version>3.4.2</version>
        <configuration>
          <archive>
            <manifest>
              <mainClass>com.example.Application</mainClass>
            </manifest>
          </archive>
        </configuration>
      </plugin>
    </plugins>
  </build>
</project>
```

Các phiên bản Maven plugin và JUnit trong ví dụ là baseline minh họa có pin version. Khi đưa template vào sử dụng chung, platform team nên quản lý dependency version qua parent POM hoặc BOM đã được phê duyệt, cập nhật định kỳ và kiểm tra tương thích với Java runtime được chọn.

### 6.2. Java application có health endpoint

Tạo `skeleton/src/main/java/com/example/Application.java`:

```java
package com.example;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class Application {
    private static final String DEFAULT_SERVICE_NAME = "{{ values.name }}";

    private Application() {}

    static String serviceName() {
        return System.getenv().getOrDefault("SERVICE_NAME", DEFAULT_SERVICE_NAME);
    }

    static String healthPayload() {
        return "{\"status\":\"UP\",\"service\":\"" + serviceName() + "\"}";
    }

    public static void main(String[] args) throws IOException {
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));
        HttpServer server = HttpServer.create(new InetSocketAddress("0.0.0.0", port), 0);
        server.createContext("/health", exchange -> respond(exchange, 200, healthPayload()));
        server.createContext("/", exchange -> respond(
                exchange,
                200,
                "{\"service\":\"" + serviceName() + "\",\"message\":\"Java service is running\"}"));
        server.start();
        System.out.printf("%s listening on port %d%n", serviceName(), port);
    }

    private static void respond(HttpExchange exchange, int status, String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "application/json; charset=utf-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (var output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }
}
```

Đây là service HTTP tối giản dùng `jdk.httpserver` có sẵn trong JDK, phù hợp để minh họa cấu trúc do template sinh ra. Khi phát triển dịch vụ thật, thay phần handler bằng framework và chuẩn API mà tổ chức sử dụng; bổ sung timeout, graceful shutdown, logging, metrics, tracing, authentication và readiness/liveness semantics phù hợp. Endpoint `/health` ở ví dụ chỉ chứng minh process có thể trả lời HTTP, chưa phải kiểm tra đầy đủ dependency.

### 6.3. Unit test khởi đầu

Tạo `skeleton/src/test/java/com/example/ApplicationTest.java`:

```java
package com.example;

import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ApplicationTest {
    @Test
    void healthPayloadReportsUpAndServiceName() {
        String payload = Application.healthPayload();

        assertTrue(payload.contains("\"status\":\"UP\""));
        assertTrue(payload.contains("\"service\":\""));
    }
}
```

Test này xác minh payload cơ bản của skeleton. Nó không thay thế integration test hoặc health check chạy trên container/cluster.

### 6.4. Dockerfile

Tạo `skeleton/Dockerfile`:

```dockerfile
FROM maven:3.9-eclipse-temurin-{{ values.javaVersion }}-alpine AS build
WORKDIR /workspace
COPY pom.xml .
COPY src ./src
RUN mvn -B -ntp clean verify

FROM eclipse-temurin:{{ values.javaVersion }}-jre
WORKDIR /app
COPY --from=build /workspace/target/{{ values.name }}-0.1.0-SNAPSHOT.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Kiểm tra tag image builder/runtime mà container registry và nền tảng của tổ chức cho phép. Trong môi trường production, nên pin image theo digest, chạy bằng user không đặc quyền, quét image, giới hạn quyền runtime và cung cấp SBOM/provenance theo chính sách.

## 7. Thêm README và TechDocs ban đầu

### 7.1. README.md

Tạo `skeleton/README.md`:

````markdown
# {{ values.name }}

{{ values.description }}

## Local development

Requirements: JDK {{ values.javaVersion }} and Maven 3.9 or compatible.

```bash
mvn clean verify
mvn package
java -jar target/{{ values.name }}-0.1.0-SNAPSHOT.jar
```

Health endpoint: `http://localhost:8080/health`.

## Ownership

- Owner: `{{ values.owner }}`
- System: `{{ values.system }}`

See [TechDocs](docs/index.md) for the service overview and operational notes.
````

### 7.2. MkDocs configuration

Tạo `skeleton/mkdocs.yml`:

```yaml
site_name: {{ values.name }}
nav:
  - Tổng quan: index.md
  - Runbook: runbook.md
plugins:
  - techdocs-core
```

TechDocs sử dụng MkDocs để build tài liệu. Build environment cần có plugin `techdocs-core`; trong cấu hình chuẩn, plugin được cung cấp bởi TechDocs builder image. Nếu tổ chức dùng custom builder, cài và pin plugin theo quy trình quản lý dependency của platform.

### 7.3. Trang tổng quan

Tạo `skeleton/docs/index.md`:

```markdown
# {{ values.name }}

{{ values.description }}

## Ownership and context

- **Owner:** `{{ values.owner }}`
- **System:** `{{ values.system }}`
- **Runtime:** Java {{ values.javaVersion }}
- **Repository:** [{{ values.githubOrg }}/{{ values.name }}](https://github.com/{{ values.githubOrg }}/{{ values.name }})

## Local verification

Run `mvn clean verify` to compile the service and execute unit tests.

Run the packaged application and request `/health` to check the starter endpoint.

## Before production

Complete the team's service readiness checklist: API contract, authentication,
secrets, dependency health, resource limits, telemetry, alerting, backup and
operational ownership.
```

### 7.4. Runbook ban đầu

Tạo `skeleton/docs/runbook.md`:

```markdown
# Operational runbook

## Health check

The starter service exposes `GET /health`. This endpoint reports process-level
availability only. Add dependency-aware readiness checks before production use.

## Build and test

Run `mvn -B -ntp clean verify` in CI. Review test output and dependency scan
results before merging a release.

## Configuration

The starter reads `SERVICE_NAME` and `PORT` from environment variables.
Inject credentials through the approved secret manager; never commit secret
values to this repository or to TechDocs.

## Incident response

Record the release identifier, symptom, affected routes and relevant logs.
Follow the owning team's incident process and escalation path. Add service-
specific rollback, dependency and data recovery instructions before launch.
```

Tài liệu này là điểm bắt đầu, không phải runbook production hoàn chỉnh. Nhóm sở hữu phải bổ sung dashboard, alert, dependency, escalation, backup/restore và rollback thực tế.

## 8. Thêm CI workflow và file cấu hình cơ bản

Tạo `skeleton/.github/workflows/ci.yml`:

```yaml
name: Java CI

on:
  push:
    branches:
      - main
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '{{ values.javaVersion }}'
          cache: maven
      - name: Build and test
        run: mvn -B -ntp clean verify
```

Workflow dùng quyền `contents: read` tối thiểu cho build cơ bản. Nếu pipeline cần publish artifact, sign image hoặc deploy, cấp quyền bổ sung riêng cho job và dùng credential qua secret/OIDC theo chính sách. Không đưa token GitHub của Backstage vào repository mới.

Tạo `skeleton/.gitignore`:

```gitignore
target/
.idea/
*.iml
.vscode/
.DS_Store
```

## 9. Cấu hình Scaffolder backend và GitHub integration

Template YAML chỉ gọi được action đã được đăng ký trong Scaffolder backend. Đảm bảo backend có Scaffolder core và module GitHub tương thích với phiên bản Backstage.

Với backend mới, module GitHub thường được thêm vào backend entrypoint theo mô hình module:

```ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));
```

Tên package và cách cài đặt cần theo release line đang sử dụng. Nếu dự án dùng backend cũ, đăng ký GitHub actions theo cấu trúc backend cũ được hỗ trợ bởi phiên bản đó. Sau khi cấu hình, kiểm tra startup log để xác nhận các action `fetch:template`, `publish:github` và `catalog:register` đã được đăng ký.

GitHub integration cần credential được quản lý ở backend, ví dụ cấu hình host và token lấy từ biến môi trường/secret manager:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

`GITHUB_TOKEN` là secret runtime do operator cấp. Không commit token vào `app-config.yaml`, không in token trong log và không chuyển token vào các giá trị template. Quyền token phải đủ để tạo repository ở đúng tổ chức nhưng không rộng hơn nhu cầu của Scaffolder.

Ngoài token, cần xem xét:

- Tổ chức GitHub cho phép tạo repository bởi integration identity.
- Repository mặc định tuân thủ visibility, branch protection và policy của tổ chức.
- Scaffolder task chỉ cho user được phép chạy template.
- OwnerPicker/EntityPicker chỉ trả về entity phù hợp trong catalog.
- Action không cho phép người dùng tự cung cấp URL hoặc target tùy ý để publish ra ngoài phạm vi đã duyệt.

## 10. Kiểm thử template trước khi cung cấp cho developer

Không nên đưa template vào Create chỉ vì YAML parse được. Kiểm tra cả render output, repository publish và catalog registration trong môi trường thử nghiệm.

### 10.1. Kiểm tra tĩnh

- [ ] `template.yaml` parse được và có `apiVersion`, `kind: Template`, `metadata` và `spec`.
- [ ] `name` tuân thủ pattern và không tạo repository name không hợp lệ.
- [ ] `owner` và `system` dùng picker với filter đúng.
- [ ] Tất cả `parameters.*` được truyền vào `fetch:template`.
- [ ] Các step ID duy nhất và step output được tham chiếu đúng.
- [ ] Các action cần thiết đã được đăng ký ở backend.
- [ ] Tất cả file skeleton có mặt và biến `values.*` được cung cấp.
- [ ] `catalog-info.yaml` sau render là YAML hợp lệ và owner/system tồn tại.
- [ ] `mkdocs.yml` và docs đủ để TechDocs build.

### 10.2. Chạy thử task

1. Đăng ký template trong catalog của Backstage test.
2. Mở Create và chọn Java service template.
3. Nhập dữ liệu thử, chọn owner/system hợp lệ và GitHub organization sandbox.
4. Chạy task và theo dõi log từng step.
5. Mở repository được tạo, kiểm tra nội dung đã render, đặc biệt `pom.xml`, `catalog-info.yaml`, Dockerfile và tài liệu.
6. Chạy `mvn -B -ntp clean verify` trong repository mới.
7. Kiểm tra `catalog-info.yaml` đã đăng ký đúng Component, owner, system và annotation.
8. Mở Component trong catalog và xác minh TechDocs được build/publish.

Không chạy task thử với repository production hoặc token cá nhân có quyền rộng. Dùng organization/repository sandbox và dữ liệu không nhạy cảm.

### 10.3. Kiểm tra kết quả mong đợi

| Hạng mục | Kết quả mong đợi |
|---|---|
| Repository | Được tạo ở đúng GitHub organization với tên đã nhập |
| Maven | `mvn clean verify` hoàn tất thành công |
| Java service | Ứng dụng khởi động và `/health` trả JSON `status=UP` |
| Catalog descriptor | Có `kind: Component`, tên, mô tả, owner và system đúng |
| GitHub annotation | Component liên kết tới repository vừa tạo |
| TechDocs | Trang tổng quan và runbook được build từ thư mục `docs/` |
| Scaffolder output | Có link repository và link Component trong catalog |

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| Template không xuất hiện trong Create | Template location chưa được catalog ingest hoặc entity lỗi | Kiểm tra catalog location, refresh entity và backend log |
| `fetch:template` không tìm thấy skeleton | URL tương đối sai hoặc skeleton không nằm cạnh template | Xác minh đường dẫn `./skeleton` trong repository template |
| File render còn `{{ values.name }}` | Giá trị chưa truyền vào `fetch:template` hoặc file bị loại khỏi render | Kiểm tra `input.values`, tên biến và cấu hình copy/render của action |
| YAML `catalog-info.yaml` không parse | Chuỗi có dấu nháy/dấu hai chấm chưa serialize an toàn | Dùng giá trị serialize đúng kiểu, parse YAML sau render và sửa template |
| Owner không được nhận diện | OwnerPicker trả entity ref không tồn tại hoặc sai kind | Kiểm tra entity owner trong catalog và policy picker |
| Component không được register | `repoContentsUrl` hoặc `catalogInfoPath` sai; quyền catalog thiếu | Kiểm tra output publish và log action `catalog:register` |
| GitHub publish bị 403 | Token thiếu quyền hoặc organization policy chặn | Kiểm tra secret runtime, quyền integration và policy org |
| Repository đã tồn tại | Tên trùng hoặc task trước đã publish thành công | Chọn tên khác hoặc xử lý repository hiện có theo quy trình; không xóa tự động |
| Maven build lỗi | Java version không khớp hoặc dependency/plugin baseline không tương thích | Kiểm tra `javaVersion`, JDK, Maven và dependency policy |
| TechDocs không có trang | Annotation, `mkdocs.yml`, docs path hoặc builder sai | Kiểm tra `backstage.io/techdocs-ref`, `techdocs-core` và build log |
| Component hiện nhưng thiếu GitHub link | Sai `github.com/project-slug` hoặc GitHub integration chưa cấu hình | Đối chiếu `org/repo` và integration host |

## 12. Bảo mật và quản trị template

Software Template là một luồng tạo tài nguyên và repository, vì vậy cần được quản trị như một capability có quyền thực thi.

- **Least privilege:** GitHub integration identity chỉ được cấp quyền cần thiết trong các organization/repository đích.
- **Input validation:** giới hạn tên, owner, system, tổ chức và các lựa chọn runtime; không nhận command, URL hay path tùy ý rồi đưa thẳng vào action.
- **Secret handling:** secret chỉ tồn tại trong backend secret store/environment; không render vào source code, docs, task output hoặc log.
- **Action allowlist:** chỉ đăng ký action được platform team phê duyệt; review action custom trước khi cho phép chạy.
- **Auditability:** giữ task log, user identity, template version, repository URL và release metadata theo chính sách lưu trữ.
- **Template ownership:** khai báo owner của Template entity để biết nhóm duy trì template và nhận yêu cầu sửa lỗi.
- **Versioning:** thay đổi template có review, changelog và kiểm thử regression; cân nhắc version/track template khi thay đổi phá tương thích.
- **Generated repository ownership:** Component mới phải có owner thực và system hợp lệ; không mặc định mọi service thuộc Platform Engineering.
- **Lifecycle:** `experimental` là trạng thái ban đầu. Owner cập nhật lifecycle khi đã đáp ứng tiêu chí vận hành của tổ chức.

Không cho phép người dùng tự nhập `catalogInfoPath` hoặc một URL tùy ý trong template này. Đường dẫn descriptor được cố định là `/catalog-info.yaml`; `RepoUrlPicker` giới hạn host ở `github.com` và organization theo allowlist. Đây là các ranh giới giúp hạn chế việc template bị dùng để đăng ký hoặc publish tài nguyên ngoài dự kiến.

## 13. Bài tập mở rộng

### Bài 1 — Bắt buộc metadata ownership

Một developer muốn tạo dịch vụ nhưng chưa có owner hoặc system phù hợp trong catalog. Bạn sẽ xử lý thế nào để metadata không trở thành chuỗi tự do hoặc gán nhầm owner?

**Gợi ý:** dừng tạo service cho tới khi entity owner/system được đăng ký hoặc chọn đúng entity hiện có. OwnerPicker và EntityPicker hỗ trợ chọn entity chuẩn; platform team cần quy trình tạo Group/System trước khi template được chạy.

### Bài 2 — Bổ sung lựa chọn database

Mở rộng form để người dùng chọn `postgres` hoặc `none`. Khi chọn `postgres`, skeleton thêm cấu hình kết nối mẫu và tài liệu dependency. Hãy mô tả cách bảo đảm template không tạo password hoặc credential mặc định.

**Gợi ý:** dùng enum/conditional parameter step hoặc template conditional để tạo file cấu hình không chứa secret. Runtime lấy credential từ secret manager/workload identity. Không ghi secret value vào repository.

### Bài 3 — Tạo thêm TechDocs page

Thêm trang `architecture.md` vào navigation, mô tả request flow, dependency và data ownership. Xác minh TechDocs builder có thể tìm trang và navigation đúng.

**Gợi ý:** cập nhật `mkdocs.yml` và thêm file dưới `docs/`. Annotation `backstage.io/techdocs-ref: dir:.` vẫn trỏ đến repository root.

### Bài 4 — Publish thành công nhưng register thất bại

Task đã tạo repository GitHub nhưng `catalog:register` bị lỗi do descriptor sai. Bạn cần khắc phục và chạy lại thế nào để không tạo repository trùng hoặc mất nội dung đã publish?

**Gợi ý:** mở repository đã tạo, sửa descriptor/template hoặc task input theo quy trình review, sau đó đăng ký location/Component bằng luồng catalog phù hợp. Tách lỗi publish và lỗi register; không xóa repository tự động khi step sau thất bại.

### Bài 5 — Quản lý thay đổi template

Platform team muốn đổi cấu trúc skeleton và bắt buộc thêm trường `supportChannel`. Hãy xác định cách kiểm thử và phát hành thay đổi mà không làm hỏng các lần tạo service đang chạy.

**Gợi ý:** cập nhật template trong branch, chạy test render và task sandbox, kiểm tra repository mẫu, catalog descriptor, Maven và TechDocs. Review versioning/changelog và rollout theo policy; không sửa trực tiếp task đang chạy.

## 14. Checklist bàn giao template cho Platform Engineering

### Template và form

- [ ] Template entity có title, description, owner và tags dễ tìm.
- [ ] Form yêu cầu mô tả, owner, system và repository destination; tên Component được chuẩn hóa từ repository name.
- [ ] Input được validate và các picker chỉ chọn entity phù hợp.
- [ ] Template cố định action, host và đường dẫn descriptor trong phạm vi được duyệt.

### Repository skeleton

- [ ] Maven project build được với Java version được hỗ trợ.
- [ ] Có health endpoint, unit test và Dockerfile.
- [ ] Có CI workflow với quyền tối thiểu.
- [ ] README hướng dẫn chạy local và tài liệu TechDocs ban đầu.
- [ ] Không có secret, credential hoặc dữ liệu môi trường thật.

### Catalog và TechDocs

- [ ] `catalog-info.yaml` parse được sau render.
- [ ] Component có owner, system, type và lifecycle đúng.
- [ ] GitHub annotation trỏ đúng repository.
- [ ] TechDocs annotation và `mkdocs.yml` đúng.
- [ ] Trang docs được build và hiển thị từ Component page.

### Backend và vận hành

- [ ] Scaffolder core và GitHub actions đã đăng ký.
- [ ] GitHub integration secret được quản lý an toàn.
- [ ] Task sandbox publish và register thành công.
- [ ] Có audit, owner duy trì template và quy trình cập nhật.
- [ ] Có hướng xử lý task thất bại sau khi repository đã được tạo.

## Ghi nhớ

- Software Template mô tả quy trình tạo dịch vụ; Component descriptor mô tả dịch vụ được tạo ra.
- `fetch:template` render skeleton, `publish:github` tạo repository và `catalog:register` đăng ký Component.
- Owner và system nên được chọn từ Software Catalog để metadata có thể truy vết và dùng cho quản trị.
- `catalog-info.yaml` là điểm nối giữa repository, Software Catalog và TechDocs.
- `backstage.io/techdocs-ref: dir:.`, `mkdocs.yml` và thư mục `docs/` phải thống nhất.
- Skeleton cần tạo ra một dịch vụ có thể build, test và chạy; tài liệu khởi đầu phải nói rõ những gì chưa sẵn sàng cho production.
- Token GitHub và credential runtime phải được quản lý ở backend/secret manager, không đưa vào template hoặc repository.
- Chỉ cung cấp template cho developer sau khi đã kiểm thử toàn bộ luồng tạo repository, catalog registration và TechDocs.
