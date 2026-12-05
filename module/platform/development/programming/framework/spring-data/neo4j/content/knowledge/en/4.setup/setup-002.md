# Declaring spring-boot-starter-data-neo4j and Managing Dependencies

Spring Data Neo4j (SDN) provides the entity model, repository abstraction, and mapping mechanism between Java objects and nodes/relationships in Neo4j. In a Spring Boot application, the standard way to get started is to declare the starter with the coordinates:

~~~text
org.springframework.boot:spring-boot-starter-data-neo4j
~~~

The starter aggregates the dependencies required to integrate Spring Data Neo4j with Spring Boot, including Spring Data Neo4j and Neo4j Java Driver matching the version set managed by Spring Boot. As a result, the application can use repositories and Spring Boot auto-configuration without manually assembling each underlying library.

This lesson covers how to declare the starter with Maven and Gradle, how to let Spring Boot manage library versions, and how to verify dependencies after adding them to the project.

## 1. Choose the Spring Boot Version Before Adding the Starter

The starter belongs to the Spring Boot ecosystem. Its version must match the Spring Boot version used by the project. Spring Boot provides a tested and coordinated set of versions via Spring Boot dependency management (BOM). This BOM also manages the versions of Spring Data and many other foundational libraries.

When creating a new project, identify:

- The Spring Boot version compatible with your JDK and deployment platform.
- The Neo4j Server version the application will connect to.
- The build tool used by the project: Maven or Gradle.

Next, select a Spring Boot version that supports your project's JDK and check the compatibility matrix between Neo4j Java Driver and Neo4j Server. The driver is usually managed transitively through the Spring Boot BOM; do not manually pick another driver version just because it is the latest release.

Do not arbitrarily mix Spring Boot, Spring Data Neo4j, and Neo4j Java Driver versions. Overriding dependencies can cause runtime linkage errors such as NoSuchMethodError or NoClassDefFoundError, even if the project compiles cleanly.

## 2. Declaring the Dependency with Maven

### 2.1. Using the Spring Boot Parent

If the project can inherit from the Spring Boot parent, declare the parent in pom.xml. Replace the placeholder version with the Spring Boot version chosen for your project:

~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.x.y</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-neo4j</artifactId>
    </dependency>
</dependencies>
~~~

Notice that the starter dependency does not declare a version tag. The Spring Boot parent already imports the BOM and provides dependency management, so Maven automatically selects the version matching the Spring Boot version in use.

If the project already has an organizational parent POM and cannot declare another parent, you cannot put two parent elements in the same POM. In that case, use the BOM import approach in the next section.

### 2.2. Importing the Spring Boot BOM Without the Spring Boot Parent

A POM can directly inherit from only one parent. For projects with their own parent, you can import the Spring Boot BOM inside dependencyManagement. For example:

~~~xml
<properties>
    <spring-boot.version>3.x.y</spring-boot.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-neo4j</artifactId>
    </dependency>
</dependencies>
~~~

The value 3.x.y is a placeholder in the example; replace it with the actual Spring Boot version of your project. The BOM is imported with scope import and type pom. From then on, dependencies managed by the BOM can omit the version tag in the dependencies section.

If the project needs to be packaged and run using Spring Boot conventions, you can configure spring-boot-maven-plugin under build/plugins. The application packaging plugin and the BOM for dependency version management serve two related but distinct roles.

### 2.3. Multi-Module Maven Projects

In a multi-module project, place the Spring Boot version and BOM import in the shared parent POM. Modules that need Neo4j access only declare the starter:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-neo4j</artifactId>
    </dependency>
</dependencies>
~~~

This structure ensures all modules share the same version set, reducing the risk of different modules pulling in conflicting Spring Data or Neo4j Driver versions.

## 3. Declaring the Dependency with Gradle

Gradle can use the Spring Boot plugin together with the Spring Boot BOM to manage dependencies. Example with build.gradle using the Groovy DSL:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.x.y'
}

dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:3.x.y')
    implementation 'org.springframework.boot:spring-boot-starter-data-neo4j'
}
~~~

Replace both 3.x.y values with the same chosen Spring Boot version. The platform line imports the BOM into Gradle's dependency configuration, so the starter receives the version managed by the BOM. If the project already has a dependency management mechanism provided by a convention plugin or internal platform, check that mechanism before importing another BOM.

With Kotlin DSL in build.gradle.kts, the corresponding syntax is:

~~~kotlin
plugins {
    java
    id("org.springframework.boot") version "3.x.y"
}

dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.x.y"))
    implementation("org.springframework.boot:spring-boot-starter-data-neo4j")
}
~~~

You can declare the BOM version in a shared variable in build logic or a version catalog to avoid repetition. What matters is keeping the Spring Boot plugin version and the BOM version managed consistently.

## 4. What Does the Starter Provide?

When you add spring-boot-starter-data-neo4j, the project receives the foundational libraries needed for SDN integration. Common components include:

| Component | Role |
| --- | --- |
| Spring Data Neo4j | Maps nodes and relationships, provides the repository abstraction, and supports Cypher queries |
| Neo4j Java Driver | Establishes connections and exchanges data with Neo4j Server over the Bolt protocol |
| Spring Boot auto-configuration | Auto-configures Neo4j components based on dependencies and application properties |
| Spring Boot starter dependencies | Provides the core Spring components required for the application to run |

Because the starter already pulls in foundational dependencies using a compatible version set, applications typically do not need to declare spring-data-neo4j or neo4j-java-driver separately. Only add a specific library directly when there is a concrete technical requirement and compatibility has been verified.

The starter only handles adding libraries to the classpath and enabling the appropriate auto-configuration. It does not install Neo4j Server, create a database for the application, or replace configuring the connection address and credentials.

## 5. Configuring the Connection After Adding the Starter

Once the dependencies are in the project, the application needs to know the Neo4j address and how to authenticate. Example application.yml:

~~~yaml
spring:
  neo4j:
    uri: bolt://localhost:7687
    authentication:
      username: neo4j
      password: ${NEO4J_PASSWORD}
~~~

The address bolt://localhost:7687 is an example for Neo4j running on the same machine using the default Bolt port. Adjust the URI for your actual environment, such as a development server, test environment, or managed Neo4j service.

Store the password in the NEO4J_PASSWORD environment variable or your deployment environment's secret store. Never commit real passwords into source code or shared configuration files. If authentication settings are incorrect, dependencies may still resolve and the application may still compile, yet connecting will fail when the application accesses Neo4j.

## 6. Verifying Resolved Dependencies

After editing the build file, download dependencies and inspect the dependency tree.

With Maven:

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.springframework.data:spring-data-neo4j,org.neo4j.driver:neo4j-java-driver
mvn clean test
~~~

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-data-neo4j --configuration runtimeClasspath
./gradlew dependencyInsight --dependency neo4j-java-driver --configuration runtimeClasspath
./gradlew test
~~~

Verify that the starter appears on the runtime classpath, that Spring Data Neo4j and Neo4j Java Driver resolve to the expected versions, and that there are no unintended dependency conflicts. On Windows, you can use mvnw.cmd or gradlew.bat corresponding to the project's wrapper.

Checking the dependency tree does not prove that Neo4j Server is reachable. After a successful build, run the application in an environment with Neo4j and verify the connection with an appropriate data access operation.

## 7. Common Declaration Mistakes

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| Maven reports missing version for starter | POM does not inherit from Spring Boot parent or has not imported the BOM | Check parent and dependencyManagement |
| Gradle fails to resolve dependency | Incorrect artifact coordinates, repository, or BOM configuration | Check group, artifact, plugin version, and repositories |
| Spring Data Neo4j or driver has an unexpected version | Another dependency overrides it or multiple BOMs manage the same library | Inspect the dependency tree and remove unnecessary overrides |
| Build succeeds but application cannot connect | Incorrect URI, port, credentials, or Neo4j Server state | Check spring.neo4j configuration and server reachability |
| NoSuchMethodError or NoClassDefFoundError | Incompatible Spring Data, Spring Framework, or Neo4j Driver libraries | Use a version set managed by the same Spring Boot BOM, then re-check the dependency tree |

Avoid introducing multiple versions of the same library by declaring the starter and then adding a separate Spring Data Neo4j or Neo4j Driver version without a clear reason. If you must override a version for a known compatibility requirement, document the reason, check the compatibility matrix, and run integration tests against the target Neo4j Server.

## 8. Self-Check Exercises

1. Find the Maven coordinates of the starter used to integrate Spring Data Neo4j with Spring Boot.
2. In Maven, explain the difference between inheriting from spring-boot-starter-parent and importing the spring-boot-dependencies BOM.
3. Why does a starter dependency normally not need a version tag when the BOM is configured?
4. In Gradle, what role does platform play when importing the Spring Boot BOM?
5. Use the dependency tree to identify the exact versions of spring-data-neo4j and neo4j-java-driver that your project uses.
6. Explain why adding the starter successfully does not mean the application can already connect to Neo4j Server.

By completing this lesson, you should be able to add the right starter to Maven or Gradle, let Spring Boot manage library versions consistently, and verify resolved dependencies before moving on to configuring entities, repositories, and Cypher queries.
