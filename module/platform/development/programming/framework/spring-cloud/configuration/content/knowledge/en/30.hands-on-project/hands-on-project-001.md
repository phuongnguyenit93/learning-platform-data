# Building a Config Server with Two Clients Using Shared and Service-Specific Configuration

In this hands-on lab, you will build a small system consisting of one Spring Cloud Config Server and two Spring Boot Config Clients: `order-service` and `inventory-service`. Both services receive baseline configuration from `application.yml`, then receive their own configuration by application name and profile. All configuration data is stored in a Git repository so it can be reviewed, committed, and version-selected using labels.

The end result is two services running on different ports, displaying the same banner and environment from shared configuration while having their own owner, order limit, and inventory threshold. You will also modify Git, instruct each client to refresh, and observe the new values without stopping the applications.

## 1. Objectives and Architecture

After completing this lab, you will be able to:

- Create a Config Server with `@EnableConfigServer` and configure a Git backend.
- Create two Config Clients using `spring.config.import`.
- Organize shared configuration and per-application, per-profile configuration.
- Understand precedence among `order-service-dev.yml`, `application-dev.yml`, `order-service.yml`, and `application.yml`.
- Verify configuration via the HTTP Environment API and each client's endpoint.
- Update Git, commit changes, and refresh each client using Actuator.
- Select different profiles and Git labels to reproduce a configuration version.

Lab architecture:

```text
                         Git config-repo
                    application.yml
                    application-dev.yml
                    order-service*.yml
                    inventory-service*.yml
                              |
                              | Git backend
                              v
                    +--------------------+
                    | Config Server      |
                    | localhost:8888     |
                    +---------+----------+
                              |
                   Config Data over HTTP
                     /                \
                    v                  v
          +----------------+  +--------------------+
          | order-service  |  | inventory-service  |
          | localhost:8081|  | localhost:8082     |
          +----------------+  +--------------------+
```

Config Server reads Git and returns an `Environment` for a given application/profile/label. Each client uses `spring.application.name` to request its own configuration. The client does not need to know the Git repository structure; it only needs the Config Server address and the selectors to use.

## 2. Versions and Tools

The example uses the current GA releases at the time of writing:

| Component | Version |
|---|---:|
| Java | 21 |
| Spring Boot | 4.2.0 |
| Spring Cloud release train | 2026.0.0 (Paddington) |
| Spring Cloud Config | 5.1.0, managed by BOM |
| Maven | 3.9 or later |
| Git | Version supporting `git init -b main` |

Spring Cloud 2026.0.0 is compatible with Spring Boot 4.2.0. Keep the Spring Cloud BOM so modules use the same release train; do not specify an explicit version for `spring-cloud-config-server` or `spring-cloud-starter-config`.

The lab machine requires JDK 21, Maven, Git, `jq` (for Bash API assertions), and a terminal. Commands include both Windows PowerShell and Linux/macOS Bash examples for configuring the Git URI.

## 3. Create the Multi-Module Maven Structure

Create the project directory `spring-cloud-config-lab` with the following structure:

```text
spring-cloud-config-lab/
├── pom.xml
├── config-repo/                 # Git repository containing configuration
│   ├── application.yml
│   ├── application-dev.yml
│   ├── application-prod.yml
│   ├── order-service.yml
│   ├── order-service-dev.yml
│   ├── order-service-prod.yml
│   ├── inventory-service.yml
│   ├── inventory-service-dev.yml
│   └── inventory-service-prod.yml
├── config-server/
│   ├── pom.xml
│   └── src/main/
│       ├── java/com/example/configserver/ConfigServerApplication.java
│       └── resources/application.yml
├── order-service/
│   ├── pom.xml
│   └── src/main/java/com/example/orders/...
└── inventory-service/
    ├── pom.xml
    └── src/main/java/com/example/inventory/...
```

`config-repo` is a Git repository independent from the application source code repository. In production, the config repo is typically hosted on an internal Git server. For this lab, use a local Git repository so no remote Git account is needed.

### Root POM

Create `spring-cloud-config-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>spring-cloud-config-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>config-server</module>
        <module>order-service</module>
        <module>inventory-service</module>
    </modules>

    <properties>
        <java.version>21</java.version>
        <spring-cloud.version>2026.0.0</spring-cloud.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.cloud</groupId>
                <artifactId>spring-cloud-dependencies</artifactId>
                <version>${spring-cloud.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

The parent POM manages Spring Boot, Java, and the Spring Cloud BOM. The three modules inherit these versions and do not repeat version declarations for Spring Cloud dependencies.

## 4. Create the Config Server

### Dependencies

Create `config-server/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example</groupId>
        <artifactId>spring-cloud-config-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>config-server</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-config-server</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

### Main Class

Create `config-server/src/main/java/com/example/configserver/ConfigServerApplication.java`:

```java
package com.example.configserver;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.config.server.EnableConfigServer;

@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

`@EnableConfigServer` enables the HTTP API and Environment Repository backends of Spring Cloud Config Server.

### Configure the Git Backend

Create `config-server/src/main/resources/application.yml`:

```yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          default-label: main
          refresh-rate: 0

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

Meaning:

- `server.port=8888`: the standard default port for Config Server.
- `spring.cloud.config.server.git.uri`: the Git repository the server will read; the value is passed via an environment variable so the URI is machine-independent.
- `default-label=main`: uses branch `main` when the client does not specify a label.
- `refresh-rate=0`: with remote Git, the server fetches on every request; positive values throttle fetch frequency in seconds and negative values disable repository refresh. This lab uses a `file:` URI so Config Server reads the local working tree directly without cloning or fetching; therefore `refresh-rate` and `clone-on-start` are not exercised here.
- `health,info`: exposes only basic Actuator endpoints on Config Server for the lab.

## 5. Create the Git Config Repository

From the project root directory, create the repository and `main` branch:

```bash
mkdir config-repo
cd config-repo
git init -b main
```

If your Git version is too old to support `git init -b`, run `git init` and then create the branch with `git switch -c main`.

### Shared Configuration for All Applications

Create `config-repo/application.yml`:

```yaml
platform:
  banner: "Shared configuration for the entire system"
  support-email: "support@example.test"
  environment: "default"
  audit-enabled: true
```

The name `application` is the shared context. Both `order-service` and `inventory-service` can receive the `platform.*` properties from this file.

### Shared Configuration by Profile

Create `config-repo/application-dev.yml`:

```yaml
platform:
  environment: "development"
  audit-enabled: false
  precedence-probe: "from-shared-dev"
```

Create `config-repo/application-prod.yml`:

```yaml
platform:
  environment: "production"
  audit-enabled: true
```

These two files partially override the shared configuration when clients use the corresponding profile. They do not need to repeat `banner` or `support-email` because those keys are still loaded from `application.yml`.

### Service-Specific Configuration for order-service

Create `config-repo/order-service.yml`:

```yaml
service:
  owner: "order-team"

platform:
  precedence-probe: "from-order-default"

orders:
  max-items: 25
  currency: "VND"
  reservation-window: 15m
```

Create `config-repo/order-service-dev.yml`:

```yaml
orders:
  max-items: 50
  reservation-window: 30m
```

Create `config-repo/order-service-prod.yml`:

```yaml
orders:
  max-items: 100
  reservation-window: 5m
```

### Service-Specific Configuration for inventory-service

Create `config-repo/inventory-service.yml`:

```yaml
service:
  owner: "inventory-team"

inventory:
  low-stock-threshold: 5
  reservation-ttl: 15m
```

Create `config-repo/inventory-service-dev.yml`:

```yaml
inventory:
  low-stock-threshold: 12
  reservation-ttl: 30m
```

Create `config-repo/inventory-service-prod.yml`:

```yaml
inventory:
  low-stock-threshold: 25
  reservation-ttl: 10m
```

### File Precedence Diagram

When `order-service` requests the `dev` profile, Config Server looks up sources in order of specificity:

```text
High precedence
  order-service-dev.yml   (application + profile)
  application-dev.yml     (shared + profile)
  order-service.yml       (application)
  application.yml         (shared)
Low precedence
```

For `inventory-service`, the corresponding order is `inventory-service-dev.yml`, `application-dev.yml`, `inventory-service.yml`, then `application.yml`. If multiple sources declare the same key, the source appearing earlier wins. The lab intentionally defines `platform.precedence-probe` in both `application-dev.yml` (`from-shared-dev`) and `order-service.yml` (`from-order-default`). When `order-service` runs with the `dev` profile, `from-shared-dev` must win because the shared profile-specific source has higher precedence than the application-specific default source.

### Commit Initial Configuration

Inside `config-repo`, commit the files:

```bash
git config --local user.name "Config Lab"
git config --local user.email "config-lab@example.test"
git add .
git commit -m "Add shared and service configuration"
git tag v1.0.0
```

Set `user.name` and `user.email` at the repository level so Git has author information for commits; replace them with values suited to your lab environment. Tag `v1.0.0` is created immediately after the initial commit so it preserves a configuration snapshot before subsequent changes.

Verify the branch, commit, and tag:

```bash
git branch --show-current
git log -1 --oneline
git rev-parse HEAD
git rev-parse v1.0.0
```

The branch must be `main`; right after the first commit, both `rev-parse` commands must return the same commit ID.

## 6. Point Config Server to the Local Git Repository

Config Server needs an absolute Git URI readable from the running process. Open a new terminal at the `spring-cloud-config-lab` root directory.

### Windows PowerShell

```powershell
$repoPath = (Resolve-Path .\config-repo).Path.Replace('\', '/')
$env:CONFIG_REPO_URI = ([System.Uri]::new($repoPath)).AbsoluteUri
mvn -pl config-server spring-boot:run
```

`System.Uri.AbsoluteUri` produces a valid file URI and percent-encodes spaces and reserved path characters, such as `#` to `%23` and `?` to `%3F`.

### Linux/macOS Bash

```bash
repo_path="$(cd ./config-repo && pwd -P)"
case "$repo_path" in
  *[[:space:]#?]*) echo "Use a path without spaces, # or ? for this lab URI example." >&2; exit 1 ;;
esac
export CONFIG_REPO_URI="file://${repo_path}"
mvn -pl config-server spring-boot:run
```

The Bash example requires a path without spaces, `#`, or `?`; if you must use those characters, percent-encode them in the URI (for example `%20`, `%23`, `%3F`). Keep this terminal open. If `CONFIG_REPO_URI` is missing or the URI is invalid, Config Server cannot read the Git repository.

With a `file:` URI, Config Server reads the Git repository directly at the local path and does not clone the repository into a separate working copy. New commits on the local repo are visible on the next request. Therefore this lab does not verify initial cloning, `clone-on-start`, or the `refresh-rate` fetch interval; to practice those behaviors, switch `uri` to a remote Git repository over HTTPS/SSH. A local `file:` repository is only suitable for labs; production should use a remote Git repository with managed credentials.

## 7. Verify Config Server Before Running Clients

Call the Environment API directly:

```bash
curl http://localhost:8888/order-service/dev/main
curl http://localhost:8888/inventory-service/dev/main
```

In PowerShell:

```powershell
Invoke-RestMethod http://localhost:8888/order-service/dev/main |
    ConvertTo-Json -Depth 10
```

The response is JSON containing `name`, `profiles`, `label`, `version`, and `propertySources`. Verify:

- The order request returns `name=order-service` and profile `dev`.
- The inventory request returns `name=inventory-service` and profile `dev`.
- Both include the shared property sources from `application.yml` and `application-dev.yml`.
- Each response includes the dedicated property sources of the respective service.
- `orders.max-items` and `inventory.low-stock-threshold` have values specific to each service/profile.

You can assert exact values in `propertySources[].source` with `jq`. The example below takes the first value of a key according to property source order while confirming both conflicting sources are present:

```bash
curl --fail --silent --show-error http://localhost:8888/order-service/dev/main \
  | jq -e '
      def effective($key): [.propertySources[] | .source[$key]? | select(. != null)][0];
      .name == "order-service"
      and .profiles == ["dev"]
      and .label == "main"
      and effective("platform.banner") == "Shared configuration for the entire system"
      and effective("orders.max-items") == 50
      and any(.propertySources[]; (.name | contains("application-dev.yml")) and .source["platform.precedence-probe"] == "from-shared-dev")
      and any(.propertySources[]; (.name | contains("order-service.yml")) and .source["platform.precedence-probe"] == "from-order-default")
      and effective("platform.precedence-probe") == "from-shared-dev"
    '
```

For `inventory-service`, you can verify its specific configuration and shared values:

```bash
curl --fail --silent --show-error http://localhost:8888/inventory-service/dev/main \
  | jq -e '
      def effective($key): [.propertySources[] | .source[$key]? | select(. != null)][0];
      .name == "inventory-service"
      and .profiles == ["dev"]
      and effective("platform.precedence-probe") == "from-shared-dev"
      and effective("inventory.low-stock-threshold") == 12
    '
```

The Git backend populates the commit it read in `Environment.version`. Compare it against `HEAD` of the local config repository to confirm Config Server is returning the expected commit:

```bash
expected_version="$(git -C config-repo rev-parse HEAD)"
actual_version="$(curl --fail --silent --show-error http://localhost:8888/order-service/dev/main | jq -r '.version')"
test "$actual_version" = "$expected_version" && echo "Config Server version matches Git HEAD"
```

If the endpoint returns HTTP 200 with empty `propertySources`, check `name`, profile, label, and repository. By default `spring.cloud.config.server.accept-empty=true`, so a non-existent application normally returns an empty `Environment` with HTTP 200. Only when `spring.cloud.config.server.accept-empty=false` is set does a non-existent application return HTTP 404. A non-existent label and backend errors are separate cases; inspect the response and logs to determine the cause instead of attributing every HTTP 404 to the same error.

If Config Server has not started properly, inspect the repository-reading logs rather than continuing to run the clients.

## 8. Create order-service

### POM

Create `order-service/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example</groupId>
        <artifactId>spring-cloud-config-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>order-service</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-config</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

### Main Class

Create `order-service/src/main/java/com/example/orders/OrderServiceApplication.java`:

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class OrderServiceApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrderServiceApplication.class, args);
    }
}
```

### Class Binding Shared Configuration

Create `order-service/src/main/java/com/example/orders/config/PlatformProperties.java`:

```java
package com.example.orders.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "platform")
public class PlatformProperties {

    private String banner;
    private String supportEmail;
    private String environment;
    private boolean auditEnabled;

    public String getBanner() { return banner; }
    public void setBanner(String banner) { this.banner = banner; }
    public String getSupportEmail() { return supportEmail; }
    public void setSupportEmail(String supportEmail) { this.supportEmail = supportEmail; }
    public String getEnvironment() { return environment; }
    public void setEnvironment(String environment) { this.environment = environment; }
    public boolean isAuditEnabled() { return auditEnabled; }
    public void setAuditEnabled(boolean auditEnabled) { this.auditEnabled = auditEnabled; }
}
```

### Classes Binding Service-Specific Configuration

Create `order-service/src/main/java/com/example/orders/config/ServiceProperties.java`:

```java
package com.example.orders.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "service")
public class ServiceProperties {

    private String owner;

    public String getOwner() { return owner; }
    public void setOwner(String owner) { this.owner = owner; }
}
```

Create `order-service/src/main/java/com/example/orders/config/OrderProperties.java`:

```java
package com.example.orders.config;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders")
public class OrderProperties {

    private int maxItems;
    private String currency;
    private Duration reservationWindow;

    public int getMaxItems() { return maxItems; }
    public void setMaxItems(int maxItems) { this.maxItems = maxItems; }
    public String getCurrency() { return currency; }
    public void setCurrency(String currency) { this.currency = currency; }
    public Duration getReservationWindow() { return reservationWindow; }
    public void setReservationWindow(Duration reservationWindow) {
        this.reservationWindow = reservationWindow;
    }
}
```

These classes use JavaBean getters/setters so Spring Boot can bind properties and Spring Cloud can rebind configuration upon refresh.

### Controller Exposing Bound Configuration

Create `order-service/src/main/java/com/example/orders/OrderConfigController.java`:

```java
package com.example.orders;

import java.util.Map;
import com.example.orders.config.OrderProperties;
import com.example.orders.config.PlatformProperties;
import com.example.orders.config.ServiceProperties;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/demo")
public class OrderConfigController {

    private final PlatformProperties platform;
    private final ServiceProperties service;
    private final OrderProperties orders;

    public OrderConfigController(PlatformProperties platform,
                                 ServiceProperties service,
                                 OrderProperties orders) {
        this.platform = platform;
        this.service = service;
        this.orders = orders;
    }

    @GetMapping("/config")
    public Map<String, Object> config() {
        return Map.of(
                "banner", platform.getBanner(),
                "supportEmail", platform.getSupportEmail(),
                "environment", platform.getEnvironment(),
                "auditEnabled", platform.isAuditEnabled(),
                "owner", service.getOwner(),
                "maxItems", orders.getMaxItems(),
                "currency", orders.getCurrency(),
                "reservationWindow", orders.getReservationWindow().toString()
        );
    }
}
```

The controller reads the configuration beans directly. The endpoint returns only non-sensitive values so you can observe the Config Client result.

### Local Configuration for order-service

Create `order-service/src/main/resources/application.yml`:

```yaml
server:
  port: 8081

spring:
  application:
    name: order-service
  profiles:
    active: dev
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      label: main

management:
  endpoints:
    web:
      exposure:
        include: health,refresh
```

`spring.config.import` has no `optional:` prefix, making Config Server a required dependency in the lab: if configuration cannot be retrieved, the application fails at startup. `spring.application.name` determines the service-specific files Config Server looks up. `spring.profiles.active=dev` activates profile-specific files. `spring.cloud.config.label=main` selects the `main` branch in Git.

## 9. Create inventory-service

### POM

Create `inventory-service/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example</groupId>
        <artifactId>spring-cloud-config-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>inventory-service</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-config</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

### Main Class

Create `inventory-service/src/main/java/com/example/inventory/InventoryServiceApplication.java`:

```java
package com.example.inventory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class InventoryServiceApplication {

    public static void main(String[] args) {
        SpringApplication.run(InventoryServiceApplication.class, args);
    }
}
```

### Configuration Classes

Create `inventory-service/src/main/java/com/example/inventory/config/PlatformProperties.java`:

```java
package com.example.inventory.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "platform")
public class PlatformProperties {

    private String banner;
    private String supportEmail;
    private String environment;
    private boolean auditEnabled;

    public String getBanner() { return banner; }
    public void setBanner(String banner) { this.banner = banner; }
    public String getSupportEmail() { return supportEmail; }
    public void setSupportEmail(String supportEmail) { this.supportEmail = supportEmail; }
    public String getEnvironment() { return environment; }
    public void setEnvironment(String environment) { this.environment = environment; }
    public boolean isAuditEnabled() { return auditEnabled; }
    public void setAuditEnabled(boolean auditEnabled) { this.auditEnabled = auditEnabled; }
}
```

Create `inventory-service/src/main/java/com/example/inventory/config/ServiceProperties.java`:

```java
package com.example.inventory.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "service")
public class ServiceProperties {

    private String owner;

    public String getOwner() { return owner; }
    public void setOwner(String owner) { this.owner = owner; }
}
```

Create `inventory-service/src/main/java/com/example/inventory/config/InventoryProperties.java`:

```java
package com.example.inventory.config;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "inventory")
public class InventoryProperties {

    private int lowStockThreshold;
    private Duration reservationTtl;

    public int getLowStockThreshold() { return lowStockThreshold; }
    public void setLowStockThreshold(int lowStockThreshold) {
        this.lowStockThreshold = lowStockThreshold;
    }
    public Duration getReservationTtl() { return reservationTtl; }
    public void setReservationTtl(Duration reservationTtl) {
        this.reservationTtl = reservationTtl;
    }
}
```

### Controller Exposing Bound Configuration

Create `inventory-service/src/main/java/com/example/inventory/InventoryConfigController.java`:

```java
package com.example.inventory;

import java.util.Map;
import com.example.inventory.config.InventoryProperties;
import com.example.inventory.config.PlatformProperties;
import com.example.inventory.config.ServiceProperties;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/demo")
public class InventoryConfigController {

    private final PlatformProperties platform;
    private final ServiceProperties service;
    private final InventoryProperties inventory;

    public InventoryConfigController(PlatformProperties platform,
                                     ServiceProperties service,
                                     InventoryProperties inventory) {
        this.platform = platform;
        this.service = service;
        this.inventory = inventory;
    }

    @GetMapping("/config")
    public Map<String, Object> config() {
        return Map.of(
                "banner", platform.getBanner(),
                "supportEmail", platform.getSupportEmail(),
                "environment", platform.getEnvironment(),
                "auditEnabled", platform.isAuditEnabled(),
                "owner", service.getOwner(),
                "lowStockThreshold", inventory.getLowStockThreshold(),
                "reservationTtl", inventory.getReservationTtl().toString()
        );
    }
}
```

### Local Configuration for inventory-service

Create `inventory-service/src/main/resources/application.yml`:

```yaml
server:
  port: 8082

spring:
  application:
    name: inventory-service
  profiles:
    active: dev
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      label: main

management:
  endpoints:
    web:
      exposure:
        include: health,refresh
```

Both clients use the same Config Server, profile, and label. Their different application names cause them to receive different service-specific property sources.

## 10. Start the Entire System

You need three terminals. Make sure Config Server is already running in the first terminal.

### Terminal 2: order-service

At the Maven project root directory:

```bash
mvn -pl order-service spring-boot:run
```

The service listens on `http://localhost:8081`.

### Terminal 3: inventory-service

```bash
mvn -pl inventory-service spring-boot:run
```

The service listens on `http://localhost:8082`.

If a client stops during the Config Data phase, check the logs to see whether it failed to connect to Config Server, had the wrong profile/label, or could not find configuration. Because the import is mandatory, the client will not silently start with a missing configuration set.

## 11. Verify the Output of Both Clients

Call both endpoints:

```bash
curl http://localhost:8081/demo/config
curl http://localhost:8082/demo/config
```

PowerShell:

```powershell
Invoke-RestMethod http://localhost:8081/demo/config |
    ConvertTo-Json -Depth 5
Invoke-RestMethod http://localhost:8082/demo/config |
    ConvertTo-Json -Depth 5
```

Expected output for `order-service` looks like:

```json
{
  "banner": "Shared configuration for the entire system",
  "supportEmail": "support@example.test",
  "environment": "development",
  "auditEnabled": false,
  "owner": "order-team",
  "maxItems": 50,
  "currency": "VND",
  "reservationWindow": "PT30M"
}
```

Expected output for `inventory-service` looks like:

```json
{
  "banner": "Shared configuration for the entire system",
  "supportEmail": "support@example.test",
  "environment": "development",
  "auditEnabled": false,
  "owner": "inventory-team",
  "lowStockThreshold": 12,
  "reservationTtl": "PT30M"
}
```

`PT30M` is the ISO-8601 representation of 30 minutes used by `java.time.Duration`. Both services share the same banner, email, environment, and audit flag because those come from shared configuration. `owner`, the order limit, and the low-stock threshold differ because they come from each application's own files.

## 12. Observe Property Source Ordering

Query Config Server for each client:

```bash
curl http://localhost:8888/order-service/dev/main
curl http://localhost:8888/inventory-service/dev/main
```

In `propertySources`, you will see service-specific sources and shared sources. For `order-service`, the order typically looks like:

```text
order-service-dev.yml
application-dev.yml
order-service.yml
application.yml
```

For `inventory-service`:

```text
inventory-service-dev.yml
application-dev.yml
inventory-service.yml
application.yml
```

An earlier source has higher precedence. `orders.max-items` appears in both `order-service-dev.yml` and `order-service.yml`, so the value `50` from the application-profile source overrides `25` from the application-default source. More importantly, `platform.precedence-probe` appears in both `application-dev.yml` and `order-service.yml`; the value `from-shared-dev` from the shared-profile source overrides `from-order-default` from the application-default source. Meanwhile, `platform.banner` is absent from the service-specific files, so it is resolved from `application.yml`.

Inspect the actual response to confirm the property source ordering of your running version/backend.

## 13. Modify Configuration and Refresh Clients

### Update Shared Configuration

Open `config-repo/application.yml` and change the banner:

```yaml
platform:
  banner: "Shared configuration has been updated"
  support-email: "support@example.test"
  environment: "default"
  audit-enabled: true
```

Commit the change in `config-repo`:

```bash
git add application.yml
git commit -m "Update shared platform banner"
```

Because the lab uses a `file:` URI, Config Server reads the local repository directly, so the next request sees the new commit without needing to fetch. `refresh-rate: 0` only applies to remote Git. Verify the server first:

```bash
curl http://localhost:8888/order-service/dev/main
```

Look for the new banner in the response. If the server does not reflect the change yet, check the commit, `main` branch, Git URI, and Config Server logs.

### Refresh Each Client

Actuator has been added to both clients and the `refresh` endpoint is exposed. Send an empty POST request:

```bash
curl -X POST http://localhost:8081/actuator/refresh
curl -X POST http://localhost:8082/actuator/refresh
```

PowerShell:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8081/actuator/refresh
Invoke-RestMethod -Method Post -Uri http://localhost:8082/actuator/refresh
```

Call both `/demo/config` endpoints again. Both services should display the new banner. In this lab, you trigger refresh on each client individually. When multiple instances exist, Spring Cloud Bus can broadcast a refresh event to many clients via a message broker; Bus is a follow-on extension and is unnecessary for this basic project.

## 14. Try the `prod` Profile

Both clients are currently using the `dev` profile. To see a different profile's configuration, stop the running `order-service` and restart it with the `prod` profile.

PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "prod"
mvn -pl order-service spring-boot:run
```

Bash:

```bash
SPRING_PROFILES_ACTIVE=prod mvn -pl order-service spring-boot:run
```

Call the `order-service` endpoint. Expected values:

- `environment=production` and `auditEnabled=true` from `application-prod.yml`.
- `maxItems=100` and `reservationWindow=PT5M` from `order-service-prod.yml`.
- `owner=order-team` and `currency=VND` still come from `order-service.yml`.
- `banner` and `supportEmail` still come from `application.yml`.

After testing, stop the service and clear the environment variable in PowerShell:

```powershell
Remove-Item Env:SPRING_PROFILES_ACTIVE
```

A profile selects an environment-specific configuration variant. It is not a label and does not create a new Git branch.

## 15. Try a Git Label to Reproduce Configuration

A Git backend label can be a branch, tag, or commit ID. Tag `v1.0.0` was created right after the initial configuration commit in step 5. Do not re-create the tag after changing the banner. After committing the new banner on branch `main`, verify that the tag still points to the old snapshot:

```bash
git rev-parse v1.0.0
git rev-parse HEAD
curl http://localhost:8888/order-service/dev/main
curl http://localhost:8888/order-service/dev/v1.0.0
```

After committing the new banner, `git rev-parse v1.0.0` and `git rev-parse HEAD` must differ. The response using `main` receives the new configuration; the response using `v1.0.0` still receives the snapshot from the initial commit. To make a client use the tag, set `spring.cloud.config.label: v1.0.0` in local configuration or pass the corresponding property at startup.

Profile `dev` selects the environment variant; label `v1.0.0` selects the Git revision. Both can be combined to reproduce an application's configuration for a specific environment and repository version.

## 16. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Config Server cannot read repository | `CONFIG_REPO_URI` is missing/incorrect, directory is not a Git repo, or branch does not exist | Check the environment variable, `git status`, `main` branch, and `file:///...` URI |
| Config Server returns HTTP 200 with empty Environment | Application does not exist and `accept-empty` defaults to `true`, or no matching property sources | Check `name`, profile, label, and repository; set `spring.cloud.config.server.accept-empty=false` if non-existent applications should return 404 |
| Config Server returns 404 | `accept-empty=false` may be set, invalid label/backend, or wrong request path | Check `accept-empty`, `/{application}/{profile}/{label}` URL, backend logs, and filenames |
| Client fails to start | Config Server is not running or mandatory import cannot connect | Start Config Server first, verify `localhost:8888`, and check client logs |
| Client calls wrong `localhost:8888` | Client runs in a different container or host | Use a hostname/service name reachable from the client environment |
| Shared configuration works but service-specific configuration is missing | Incorrect `spring.application.name` or misnamed application-specific file | Use exact `order-service`/`inventory-service` names with proper hyphens |
| Profile does not override values | Profile is not active or profile-specific file is misnamed | Check `spring.profiles.active` and `*-dev.yml`/`*-prod.yml` filenames |
| Client receives stale values after Git commit | Config Server has not read the new revision or client has not refreshed | With a `file:` URI, check local HEAD and server response; then POST `/actuator/refresh` |
| One client updates while the other does not | Only one client was refreshed | Send refresh to the remaining client; Bus is not enabled in this lab |
| `Duration` fails to bind | Value uses invalid duration syntax | Use valid forms such as `15m`, `30s`, `2h`, or ISO-8601 |
| `application.yml` overrides service-specific file | Unexpected filename or property source order | Inspect `propertySources` in Config Server's response and fix filenames/context |
| Tag label returns 404 | Tag was not created or server cannot see the tag | Run `git tag --list` in the config repo and verify URI/branch |

## 17. Extending and Moving the Pattern to Production

The lab uses a local Git repository and an unauthenticated Config Server to focus on the configuration flow. Before deploying to production:

- Move the config repo to a Git server with backups, auditing, and change review.
- Use HTTPS or SSH; verify TLS/SSH host keys and grant read-only credentials to Config Server.
- Never commit plaintext passwords, tokens, private keys, or sensitive data. Use Vault/a secret manager or an appropriate encryption mechanism.
- Protect the Config Server API with authentication and authorization per application/profile/label.
- Protect Actuator `/refresh`; expose it only on the management network and require authentication/authorization.
- Use `clone-on-start=true` with remote Git if you want repository errors detected immediately when Config Server starts.
- Deploy multiple Config Server instances when HA is needed; every instance must use the same Git repository and compatible backend settings.
- Monitor Git revisions, failed requests, configuration fetch latency, and per-client refresh status.
- When multiple clients must be refreshed simultaneously, add Spring Cloud Bus and a broker; verify event delivery instead of assuming one request updated every instance.

Do not use a local `file:` Git URI as a production backend for multiple Config Server replicas. Spring Cloud Config documentation recommends using remote Git over HTTPS/SSH so each server maintains its own working copy.

## 18. Lab Completion Checklist

| Item | Expected Result |
|---|---|
| Maven parent | Contains three modules and Spring Cloud BOM 2026.0.0 |
| Config Server | Starts on port 8888 and reads Git branch `main` |
| Config repository | Contains shared, service-specific, and profile-specific YAML |
| Order client | Uses application `order-service`, profile `dev`, port 8081 |
| Inventory client | Uses application `inventory-service`, profile `dev`, port 8082 |
| Config Data import | Both clients use `configserver:http://localhost:8888` |
| Shared values | Both clients receive the same banner, email, and environment |
| Private values | Each client receives its own owner and business parameters |
| Precedence | Application-profile > shared-profile > application-default > shared-default; tested with conflicting keys |
| Refresh | New Git commit is visible on server and received by both clients after refresh |
| Profile | Can switch from `dev` to `prod` |
| Label | Can read the same profile from different branches/tags |

## 19. Key Takeaways

- Config Server provides a centralized configuration API; Git is the storage and version control backend in this project.
- `spring.config.import=configserver:...` enables the Config Client in Config Data mode.
- `spring.application.name` selects service-specific configuration; active profiles select environment variants; labels select Git revisions.
- `application.yml` holds shared configuration; `<application>.yml` and `<application>-<profile>.yml` hold service-specific settings and overrides.
- Single-profile order: application-profile, shared-profile, application-default, shared-default; earlier sources win on key conflicts.
- Config Server can return Environment JSON for verification before starting clients.
- With the Git backend, `Environment.version` indicates the revision read and can be compared against `git rev-parse HEAD` when using a local repository.
- After Git changes, verify Config Server first, then refresh each client via `/actuator/refresh`.
- `@ConfigurationProperties` binds groups of properties into strongly typed Java beans.
- Actuator refresh is an administrative endpoint; it must be secured in production.
- Git labels and Spring profiles are distinct selectors that can be combined to reproduce configurations.

This project completes the core centralized configuration flow: one Git repository stores shared and service-specific settings, one Config Server serves them over HTTP, and two independent clients load their configuration by application name and profile. Once you can modify Git, verify the Environment response, refresh both clients, and reproduce an older tag, you have mastered the basic lifecycle of centralized configuration with Spring Cloud Config.

## References

- [Spring Cloud 2026.0.0 — Release notes and Boot compatibility](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/)
- [Spring Boot 4.2.0 — Release announcement](https://spring.io/blog/2026/11/19/spring-boot-4-2-0-available-now/)
- [Spring Cloud Config 5.1 — Quick Start](https://docs.spring.io/spring-cloud-config/reference/quickstart.html)
- [Spring Cloud Config 5.1 — Config Server](https://docs.spring.io/spring-cloud-config/reference/server.html)
- [Spring Cloud Config 5.1 — Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config 5.1 — Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Commons — Refresh Scope and `/actuator/refresh`](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
