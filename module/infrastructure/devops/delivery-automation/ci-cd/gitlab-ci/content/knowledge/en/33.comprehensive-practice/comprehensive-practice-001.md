# Creating a Java Pipeline to Run Tests and Output a JAR

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. This lab combines those components into a Java pipeline usable in a Maven project: GitLab CI runs automated tests, displays JUnit results, and produces a JAR artifact only when tests succeed.

## Objectives and Assumptions

After this lab, learners will be able to:

- Prepare a Java Maven project with source code and automated tests.
- Declare a Java/Maven image, stages, jobs, and pipeline creation conditions in `.gitlab-ci.yml`.
- Use caching to reduce Maven dependency download times across runs.
- Export JUnit reports to view test results in GitLab.
- Package a JAR file as an artifact, verify the file, and download it from the job.
- Distinguish between a dependency cache and a pipeline output artifact.

The example uses Java 21, Maven, and JUnit 5. The repository has the following minimal structure:

```text
hello-ci/
├── .gitlab-ci.yml
├── pom.xml
└── src/
    ├── main/java/com/example/App.java
    └── test/java/com/example/AppTest.java
```

The pipeline uses an official Maven Docker image with JDK 21, so the GitLab Runner must support the Docker or Kubernetes executor and be able to pull the image. If the project uses the Shell executor, the `image` configuration will not install Java/Maven on the runner machine; in that case, the runner host must have compatible tools preinstalled, and the jobs must be adjusted for that environment.

## Preparing the Maven Project

The `pom.xml` file declares the project coordinates, Java version, JUnit, and plugins used for compiling, running tests, and creating the JAR:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example</groupId>
  <artifactId>hello-ci</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>21</maven.compiler.release>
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
              <mainClass>com.example.App</mainClass>
            </manifest>
          </archive>
        </configuration>
      </plugin>
    </plugins>
  </build>
</project>
```

Main source file `src/main/java/com/example/App.java`:

```java
package com.example;

public class App {
    public static String message() {
        return "Hello, GitLab CI";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

Test file `src/test/java/com/example/AppTest.java`:

```java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void returnsExpectedMessage() {
        assertEquals("Hello, GitLab CI", App.message());
    }
}
```

With this configuration, Maven generates `target/hello-ci-1.0.0.jar`. The manifest records `com.example.App` as the main class, so the example can be run with `java -jar target/hello-ci-1.0.0.jar`. The sample JAR does not bundle external dependencies; projects with runtime dependencies need to configure an appropriate plugin to build an executable/fat JAR, such as the Maven Shade Plugin or Spring Boot Maven Plugin.

Before pushing the source code to GitLab, you can verify it on a development machine:

```bash
mvn --batch-mode clean test
mvn --batch-mode package -DskipTests
java -jar target/hello-ci-1.0.0.jar
```

The first command runs the tests. The second packages the JAR after a separate test pass has already completed; `-DskipTests` skips running tests during this packaging step. The final command confirms that the JAR can launch for this example with no external runtime dependencies.

## Building `.gitlab-ci.yml`

Create a `.gitlab-ci.yml` file at the repository root with the following configuration:

```yaml
stages:
  - test
  - package

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_TAG'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'

image: maven:3.9.9-eclipse-temurin-21

variables:
  MAVEN_OPTS: "-Dmaven.repo.local=${CI_PROJECT_DIR}/.m2/repository"
  MAVEN_CLI_OPTS: "--batch-mode --no-transfer-progress"

cache:
  key:
    files:
      - pom.xml
  paths:
    - .m2/repository/
  policy: pull-push

test:
  stage: test
  script:
    - java -version
    - mvn $MAVEN_CLI_OPTS clean test
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml
    paths:
      - target/surefire-reports/
    expire_in: 1 week

package:
  stage: package
  script:
    - mvn $MAVEN_CLI_OPTS package -DskipTests
    - test -f target/hello-ci-1.0.0.jar
    - ls -lh target/*.jar
  artifacts:
    name: "${CI_PROJECT_NAME}-${CI_COMMIT_REF_SLUG}-${CI_COMMIT_SHORT_SHA}"
    paths:
      - target/*.jar
    expire_in: 1 week
```

The pipeline has two stages that run sequentially. The `test` job must succeed before GitLab runs the `package` job; if tests fail, the pipeline stops before producing a JAR for release. Jobs in the same stage can run in parallel, while the next stage only starts once the previous stage completes successfully under default behavior.

## Understanding Configuration Sections

**Image and Maven variables.** `maven:3.9.9-eclipse-temurin-21` provides Maven along with JDK 21 for each job. `MAVEN_CLI_OPTS` enables batch mode and reduces dependency download progress log noise. `MAVEN_OPTS` points the Maven local repository to `.m2/repository/` inside the project workspace so that directory can be cached.

**Workflow rules.** Pipelines are created for merge requests, tags, and branches. When a branch already has an open merge request, the `when: never` rule blocks the corresponding branch push pipeline to avoid running two duplicate pipelines; the merge request event pipeline is still created by the first rule. If a team wants to run both branch pipelines and merge request pipelines, adjust this rule according to project policy.

**Maven cache.** The cache key is based on `pom.xml`, since dependency changes can alter the contents of the Maven repository. GitLab stores `.m2/repository/` so subsequent runs can reuse downloaded libraries. Caching is only a performance optimization; the pipeline must still work when the cache is empty or invalidated.

**The test job and JUnit reports.** `mvn clean test` compiles the source code and runs tests. Maven Surefire writes XML reports into `target/surefire-reports/`. The `artifacts:reports:junit` section allows GitLab to display test results in the pipeline or merge request UI. `when: always` retains reports even when tests fail, helping the team inspect which tests failed. Reports expire after one week.

**The package job and JAR artifact.** This job runs after `test` succeeds. `mvn package -DskipTests` performs the steps needed for packaging without running tests a second time. `test -f` verifies that the expected JAR file was created; `ls -lh` prints the filename and size for easy log inspection. `artifacts:paths` instructs GitLab to store the JAR from `target/`, while `name` ties the artifact name to the project, ref, and commit. Users with job access can download the artifact from the job page within one week.

Cache and artifacts serve two different purposes. The cache holds Maven dependencies to speed up future builds. Artifacts hold outputs that need to be passed to users or other jobs—here, the packaged JAR. Never use the cache as a distribution channel for the JAR because caches can be overwritten or evicted.

## Running the Pipeline and Checking Results

1. Commit and push `pom.xml`, the `src/` directory, and `.gitlab-ci.yml` to the GitLab repository.
2. Open **Build > Pipelines** and select the pipeline for the commit you just pushed. Confirm that the pipeline was created for the expected event type (branch, merge request, or tag).
3. Open the `test` job. Verify that the log displays the Java version, Maven version, and `mvn clean test` results. Once tests succeed, check the JUnit report under the Tests tab or the pipeline test report.
4. Open the `package` job. Confirm that the Maven command completes successfully and the log lists `target/hello-ci-1.0.0.jar`.
5. In the Artifacts section of the `package` job, download and extract the artifact to confirm the JAR is present. If downloaded to a machine with a compatible JDK, run `java -jar` to test the sample application.
6. Intentionally introduce a failing test commit on a test branch. Confirm that the `test` job fails, the JUnit report is still saved, and the `package` job does not run. Then revert the change so the pipeline returns to green.

## Common Troubleshooting

| Symptom | Possible Cause | Inspection and Resolution |
|---|---|---|
| Job fails to start the image | Runner lacks a suitable Docker/Kubernetes executor or cannot pull the image | Check executor type, registry access permissions, and environment preparation logs |
| `mvn` or `java` is not recognized | Image is not being applied or job is running on a Shell executor | Check `image` and runner configuration; for Shell executors, preinstall JDK/Maven |
| Maven reports `pom.xml` not found | Job runs in a directory without the Maven project or pom is in a subdirectory | Place `pom.xml` at the root or configure `cd`/`-f` with the right path in the script |
| JUnit report not found | Tests did not run, test runner did not emit XML, or Surefire path differs | Check Maven logs and contents of `target/surefire-reports/`; adjust the report path |
| `test` job fails | Failing tests, compilation errors, or unreachable dependencies | Read the first error in Maven logs; run `mvn clean test` locally and check repository connectivity |
| `package` job cannot find the JAR | `artifactId`/`version` differs from example, packaging is not JAR, or build failed | Compare the filename in `target/` against `pom.xml`; update the check and `artifacts:paths` |
| Unable to download JAR from job | Incorrect artifact path, expired artifact, or insufficient download permissions | Check upload logs, `artifacts:paths`, `expire_in`, and job access permissions |
| Build remains slow despite caching | Cache miss due to `pom.xml` changes, different runner cache, or cache not restored | Inspect cache restore/save logs and cache key; check whether runners share a cache backend |

## Extending the Pipeline for Project Needs

Once the basic pipeline works, you can extend it in the following ways:

- **Testing multiple Java versions:** Use `parallel:matrix` to run the test job across multiple JDK images while keeping the package job on the Java version chosen for release.
- **Separating quality checks:** Add formatting, static analysis, or coverage jobs before the package stage. Order stages sequentially so quality failures block packaging.
- **Version-based artifact naming:** Use CI variables or Maven metadata to include the release version, ensuring the actual filename matches `artifacts:paths`.
- **Packaging an executable JAR with dependencies:** Add the Maven Shade Plugin or a framework-appropriate packaging plugin; verify the manifest and launch command after downloading the artifact.
- **Restricting release publishing:** Use `rules` to allow publish steps only on release tags or main branches, and protect secrets using masked/protected variables and appropriate environment permissions.

Do not place tokens, passwords, signing keys, or secret configuration files into JARs, logs, caches, or public artifacts. If the workflow requires signing the JAR or uploading to a registry, use protected CI/CD variables and grant least-privilege permissions to the job performing that action.

## Completion Checklist

- [ ] Maven project has `pom.xml`, Java source code, and at least one JUnit test.
- [ ] Runner is compatible with the declared Maven/JDK image.
- [ ] Pipeline is created appropriately for branches, merge requests, and tags per workflow rules.
- [ ] `test` job succeeds and GitLab ingests the JUnit report.
- [ ] Maven cache is restored/saved without affecting correctness when the cache is empty.
- [ ] `package` job runs only after tests succeed.
- [ ] File `target/hello-ci-1.0.0.jar` exists and is uploaded as an artifact.
- [ ] JAR has been downloaded and verified for structure or tested by running the sample application.
