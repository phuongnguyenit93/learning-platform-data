# Distinguishing Site Generation from Site Publishing via `site-deploy`

> Part of the **Documentation and Site** topic in Maven. This lesson guides you on generating a documentation website **locally** and **publishing** that website to a configured destination, while clarifying the difference between a phase name and a goal name.

## 1. Nature of Maven Site

Maven Site Plugin is a tool that generates project documentation HTML pages, often combining manually authored docs with build reports. It uses **Doxia** to convert supported document formats (such as Markdown, APT, XDoc, FML) into HTML content, and uses a site renderer/skin to assemble the pages into a website.

There are **two completely different actions**:

- **Generate site**: creates HTML/CSS/asset files inside the build workspace. Typical command: `mvn site`. Default output is the **`target/site/`** directory.
- **Deploy site**: transfers the **already generated** website files to `distributionManagement.site.url`, typically over a protocol supported by **Maven Wagon**. Typical goal: `mvn site:deploy`.

There is also a Maven **phase** named **`site-deploy`**, invoked with `mvn site-deploy`: when running that phase, Maven goes through `site` first and then `site-deploy`, meaning **generate and deploy in one invocation**.

```text
pom.xml + src/site/markdown + site.xml + reporting plugins
                             |
                             | mvn site
                             v
                     target/site/
                     index.html
                     guide.html
                     css/...
                             |
                 +-----------+-------------+
                 |                         |
                 | mvn site:stage          | mvn site:deploy
                 v                         v
          target/staging/           distributionManagement
          local preview              .site.url
                                      |
                                      v
                                site publication

mvn site-deploy  ==>  site lifecycle phase:
                      pre-site -> site -> post-site -> site-deploy
                      (generate then publish)
```

**Do not extrapolate:** `mvn site` reporting `BUILD SUCCESS` does not mean the webpage on the Internet changed. Even when `site:deploy` reports success, you still must verify that the target address actually serves the right website, with no permission, relative link, or caching errors.

### Lesson Objectives

After completing this lesson, you will be able to:

1. Distinguish **`mvn site`**, **`mvn site:site`**, **`mvn site:deploy`**, **`mvn site-deploy`**, **`mvn site:stage`**, **`mvn site:stage-deploy`**, **`mvn site:run`**, and **`mvn deploy`**.
2. Understand the inputs: `src/site`, site descriptor `site.xml`, and `<reporting>` configuration.
3. Build a Maven site from a **Java 17** project with a POM, Java sources, JUnit tests, Markdown docs, and menus.
4. Inspect output files in `target/site` **before publishing**.
5. Test publishing to a **local `file:///tmp/...`** without needing real server permissions.
6. Use `distributionManagement.site.id` with `settings.xml` properly when authentication is required, without putting secrets in the POM.
7. Design a CI pipeline with staging, URL/link checks, and separation of publish permissions from build permissions.
8. Handle multi-module link layout, site URL inheritance, stale output errors, and accidental deployment scenarios.

## 2. Command Table: Phase Differs from Goal

| Command | Type | Action | Output/side effect |
| --- | --- | --- | --- |
| `mvn site` | `site` phase of site lifecycle | Renders website | Writes `target/site/`; **does not publish** |
| `mvn site:site` | Site Plugin goal `site` | Renders site for a project | Writes `target/site/`; does not publish |
| `mvn site:stage` | Site Plugin goal `stage` | Builds preview site tree matching destination layout | Writes `target/staging/` or specified dir; does not upload to production |
| `mvn site:run` | Site Plugin goal `run` | Previews site via Jetty preview server | Starts preview process; does not upload |
| `mvn site:deploy` | Site Plugin goal `deploy` | **Transfers already-generated website** | Writes to `distributionManagement.site.url` |
| `mvn site-deploy` | **`site-deploy` phase** of site lifecycle | **Generates then deploys** | Writes `target/site` and destination |
| `mvn site:stage-deploy` | Site Plugin goal `stage-deploy` | Transfers site to staging destination | Has **staging publish** side effect |
| `mvn deploy` | `deploy` phase of **default** lifecycle | Publishes JAR/WAR/POM to Maven repository | **Not site website deployment** |
| `mvn clean site` | Clean + `site` phase | Deletes old output then generates site | Fresh site in `target/site`; does not upload |
| `mvn package` | Default lifecycle phase | Builds Java artifact | Creates `.jar`/`.war`; does not create website by default |

Quick tip: the colon `:` in `site:deploy` indicates **`plugin:goal`**; the hyphen `-` in `site-deploy` is part of a **lifecycle phase** name. The two spellings have different consequences because invoking a phase executes the phases preceding it.

## 3. Understand Maven Lifecycles to Avoid Confusing with `mvn deploy`

Maven has three main lifecycles:

- **default**: `compile -> test -> package -> verify -> install -> deploy` (these are representative milestones; there are intermediate phases as well).
- **clean**: `pre-clean -> clean -> post-clean`.
- **site**: `pre-site -> site -> post-site -> site-deploy`.

In the site lifecycle, Maven binds `site:site` to the `site` phase and `site:deploy` to the `site-deploy` phase by default.

```text
default lifecycle                    site lifecycle
-----------------                    --------------
compile                              pre-site
test                                 site       -> site:site
package                              post-site
verify                               site-deploy-> site:deploy
install
deploy -> deploy:deploy
```

Therefore:

- `mvn test` only runs up to the `test` phase of the default lifecycle; it does not generate documentation pages.
- `mvn verify` executes checks bound to the default lifecycle; it does not upload docs.
- `mvn deploy` typically deploys **JAR/WAR/POM** artifacts to the repository declared in `distributionManagement.repository` or `snapshotRepository`.
- `mvn site` builds the **documentation website**.
- `mvn site-deploy` publishes the website via `distributionManagement.site`.
- There is no default rule that "`mvn deploy` invokes `site-deploy`", nor that "`mvn site` runs all JUnit tests".

A project can simultaneously have a **released artifact** with an **unpublished site**, or an **updated site** while the Java artifact is still older. In CI, track the two output types separately.

## 4. Which Pages Are Included in the Site?

Maven Site Plugin reads POM info, source docs, and reporting plugins:

```text
project/
├── pom.xml                     # project metadata, build, reporting, site URL
└── src/
    └── site/
        ├── site.xml            # menu, navigation, skin, breadcrumbs
        ├── markdown/
        │   ├── index.md        # homepage
        │   └── guide.md        # user guide
        ├── apt/                # APT markup, if any
        ├── xdoc/               # XDoc XML, if any
        ├── fml/                # FAQ markup, if any
        └── resources/          # images, CSS, or static resources
```

Sources typically map as follows:

| Input | Site output |
| --- | --- |
| `src/site/markdown/index.md` | `target/site/index.html` |
| `src/site/markdown/guide.md` | `target/site/guide.html` |
| `src/site/apt/faq.apt` | `target/site/faq.html` |
| `src/site/resources/images/logo.png` | `target/site/images/logo.png` |
| `<reporting>` + Project Info Reports | POM info HTML pages like Dependencies, Summary, License... depending on config |

**`README.md` at the project root does not automatically become `index.html`.** Place Markdown in the proper `src/site/markdown` location for Doxia to recognize it per Site Plugin structure.

### Report Config Differs from Build Goal Config

```xml
<build>
    <plugins>
        <!-- Example: maven-site-plugin, compiler, surefire -->
    </plugins>
</build>

<reporting>
    <plugins>
        <!-- Example: maven-project-info-reports-plugin -->
    </plugins>
</reporting>
```

This is a fragment explaining two POM sections, not a complete project POM. Plugins under `build/plugins` are used for **build goals/executions**. Reporting plugins under `reporting/plugins` specify **report goals** for Site Plugin to include in the website. Do not assume that merely having a report-capable plugin in `build/plugins` will automatically make HTML report pages appear on the site.

## 5. Hands-On Project: Java 17, Markdown, and Site Plugin

The example uses **Java 17**, **Maven 3.9.x**, **Maven Site Plugin 3.22.0**, **Project Info Reports Plugin 3.9.0**, and **JUnit Jupiter 5.11.4**. The project runs locally without connecting to a database or external API.

The goal of this section is to verify **two independent products**: an executable Java JAR and an HTML site bundle. Java is just a minimal example showing `mvn verify` differs from `mvn site`.

### 5.1. Complete File Structure

```text
maven-site-boundaries/
├── pom.xml
├── src/
│   ├── main/java/dev/lesson/site/SiteApp.java
│   ├── test/java/dev/lesson/site/SiteAppTest.java
│   └── site/
│       ├── site.xml
│       └── markdown/
│           ├── index.md
│           └── guide.md
└── target/                         # Generated by Maven, no need to pre-create
```

### 5.2. Complete POM — `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>maven-site-boundaries</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Maven Site Boundaries</name>
    <description>Compare building Maven sites with publishing them</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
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
                            <mainClass>dev.lesson.site.SiteApp</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-site-plugin</artifactId>
                <version>3.22.0</version>
            </plugin>
        </plugins>
    </build>

    <reporting>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-project-info-reports-plugin</artifactId>
                <version>3.9.0</version>
                <reportSets>
                    <reportSet>
                        <reports>
                            <report>index</report>
                            <report>dependencies</report>
                        </reports>
                    </reportSet>
                </reportSets>
            </plugin>
        </plugins>
    </reporting>

    <!-- ONLY for POSIX local demonstration; use a permitted directory.
         On Windows change URL to file:///C:/temp/maven-site-boundaries-public -->
    <distributionManagement>
        <site>
            <id>local-site-demo</id>
            <url>file:///tmp/maven-site-boundaries-public</url>
        </site>
    </distributionManagement>
</project>
```

Explanation:

1. `packaging=jar` and Compiler/JAR/Surefire plugins serve the **Java build**.
2. `maven-site-plugin` is pinned at version `3.22.0` to generate/publish docs.
3. Project Info Reports Plugin `3.9.0` sits in `reporting`; the two report goals `index`/`dependencies` provide project info pages.
4. `<project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>` preserves Vietnamese characters when rendering.
5. `distributionManagement.site.url` is the **site deployment destination**, **not** a Java artifact repository.
6. In the hands-on POM, the URL is `file:///tmp/maven-site-boundaries-public`: a **local file write target** suitable for Linux/macOS. On Windows, change it to `file:///C:/temp/maven-site-boundaries-public` and ensure write permissions.
7. This POM intentionally omits `distributionManagement.repository`. While studying the site lesson, **you do not need to call `mvn deploy`** to upload the Java artifact to a remote repository.
8. The POM puts no passwords/tokens in source, and does not point to a production server. In real usage, separate review/authorization is required.

### 5.3. Java Source — `src/main/java/dev/lesson/site/SiteApp.java`

```java
package dev.lesson.site;

public final class SiteApp {
    private SiteApp() {
    }

    public static String greeting(String name) {
        return "Hello, " + name + "!";
    }

    public static void main(String[] args) {
        System.out.println("SITE=" + greeting("Maven"));
    }
}
```

The source uses the Java standard library with no runtime dependencies. JAR Plugin is configured with `Main-Class`, so `java -jar` can invoke `main` directly.

### 5.4. JUnit Test — `src/test/java/dev/lesson/site/SiteAppTest.java`

```java
package dev.lesson.site;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class SiteAppTest {
    @Test
    void greets() {
        assertEquals("Hello, Maven!", SiteApp.greeting("Maven"));
    }
}
```

The test belongs to the default build lifecycle `test` phase. **`mvn site` is not the default way to run all JUnit tests**; if you want the site to reflect test results, run tests first and declare the corresponding reporting plugin.

### 5.5. Markdown Page — `src/site/markdown/index.md`

```markdown
# Maven Site Boundaries

This is a documentation page generated by Maven Site Plugin.

## Actions

- `mvn site`: renders HTML under `target/site/`.
- `mvn site:deploy`: copies rendered HTML pages to the destination.
- `mvn site-deploy`: runs the site lifecycle up to the publish phase.

See the [Guide](guide.html) to learn step by step.
```

Content inside this code block is the **source Markdown file content**. When rendered, Maven creates `target/site/index.html`. The link `guide.html` is the output HTML corresponding to `guide.md`.

### 5.6. Markdown Page — `src/site/markdown/guide.md`

```markdown
# Guide

## Generate

Run `mvn site`, then inspect `target/site/index.html`.

## Publish

Check `distributionManagement.site.url` first.
Only after verifying the destination should you run `mvn site:deploy`.

## Verify

Compare the contents in `target/site/` with the copy at the destination.
```

After rendering, the expected file is `target/site/guide.html`.

### 5.7. Site Descriptor — `src/site/site.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="Maven Site Boundaries">
    <body>
        <menu name="Documentation">
            <item name="Home" href="index.html"/>
            <item name="Guide" href="guide.html"/>
        </menu>
        <menu ref="reports"/>
    </body>
</project>
```

The site descriptor determines menus/navigation, not the deploy destination. `<menu ref="reports"/>` creates a menu for report pages when `<reporting>` is configured.

For projects with more configuration, you can declare the XML namespace and decoration model schema per Maven Doxia docs. This section intentionally keeps descriptor config simple so learners focus on the difference between **generate and `site-deploy`**.

## 6. Build Java and Generate Site: Two Steps with Different Outputs

### Step 1 — Java Build/Test/JAR

At root `maven-site-boundaries/`:

```bash
mvn -version
mvn -B -ntp clean verify
```

When the build succeeds, key outputs:

```text
target/classes/dev/lesson/site/SiteApp.class
target/surefire-reports/
target/maven-site-boundaries-1.0.0.jar
```

Run the Java artifact:

```bash
java -jar target/maven-site-boundaries-1.0.0.jar
```

**Exact stdout of the application:**

```text
SITE=Hello, Maven!
```

This verifies the Java JAR. It **does not prove the HTML site was generated**.

### Step 2 — Generate Site

```bash
mvn -B -ntp site
```

Site Plugin generates a static website, typically under:

```text
target/site/
├── index.html
├── guide.html
├── dependencies.html
├── project-info.html
├── css/
└── ... other resources/reports
```

This is an **illustrative layout of verification targets**, without guaranteeing that output always has the exact same list of report files across all report/plugin configs. `index.html` and `guide.html` are the primary outputs from Markdown; the report plugin produces project info pages if the goals succeed.

**Status here: `SITE_GENERATED`, not yet `SITE_PUBLISHED`.** Having `file:///tmp/...` declared in the POM does not cause `mvn site` to write there automatically.

### Step 3 — Check Local Output

Linux/macOS:

```bash
ls -la target/site/
grep -n 'Maven Site Boundaries' target/site/index.html
grep -n 'Guide' target/site/guide.html
```

Windows PowerShell:

```powershell
Get-ChildItem target\site
Select-String -Path target\site\index.html -Pattern 'Maven Site Boundaries'
Select-String -Path target\site\guide.html -Pattern 'Guide'
```

Besides text checks, open `target/site/index.html` to check menus/CSS/links. If the browser restricts certain resources due to `file://` policies, use a preview server (Site Plugin `site:run`) to evaluate.

**Checking a site is checking documentation**, different from Java unit tests. A site that generates successfully can still have 404 links, missing images, or wrong version content.

## 7. Mechanism of `mvn site:deploy`

Site Plugin's `site:deploy` goal transfers **existing** content from the site output directory (default `project.reporting.outputDirectory`, usually `target/site`) to the destination in:

```xml
<distributionManagement>
    <site>
        <id>local-site-demo</id>
        <url>file:///tmp/maven-site-boundaries-public</url>
    </site>
</distributionManagement>
```

- `id` is the deployment destination identifier, used to look up authentication info if needed.
- `url` is the location where HTML docs are written.
- `file://` writes to the filesystem, `scp://` typically uses an SSH/Wagon provider, and other transports require corresponding configuration.
- The goal **is not synonymous with Maven's default lifecycle deploy**.
- The goal **does not automatically run `mvn site` beforehand** like a phase invocation. Official docs require the **site to already be generated**.

### Safe Local Filesystem Publishing Practice

**Only on Linux/macOS, inside the demo project, and on a machine permitted to write to `/tmp`:**

```bash
mvn -B -ntp site
mvn -B -ntp site:deploy
```

When successful, the local destination may look like:

```text
/tmp/maven-site-boundaries-public/
├── index.html
├── guide.html
├── dependencies.html
├── css/
└── ...
```

Depending on plugin, transport, and destination directory, files/report names may differ. **Do not assume the destination is completely wiped**: some old files may remain; files with matching names may be overwritten. Run only in a location guaranteed not to contain other docs you need to keep.

Verify **after deploy**:

```bash
ls -la /tmp/maven-site-boundaries-public/
grep -n 'Maven Site Boundaries' /tmp/maven-site-boundaries-public/index.html
grep -n 'Guide' /tmp/maven-site-boundaries-public/guide.html
```

Observed difference:

- After `mvn site`: `target/site/index.html` exists.
- After `mvn site:deploy`: **files also exist at the destination**. That is the publishing action.

**This is not an Internet website**; `file:///tmp` is only a local file destination. If you want a public page, you need a web server/storage/CDN serving the published files, along with DNS/TLS/permissions/caching.

### What If You Run `mvn clean` Between the Two Steps?

```bash
mvn site
mvn clean
mvn site:deploy
```

`clean` usually deletes `target/site`. The subsequent `site:deploy` goal **no longer has fresh output to transfer**, leading to failure or missing content. The right approach:

```bash
mvn clean site
mvn site:deploy
```

or use `mvn site-deploy` so the site lifecycle generates and then deploys in a single invocation.

## 8. How Does `mvn site-deploy` Differ from `mvn site:deploy`?

An example to memorize by **meaning, not just spelling**:

```bash
mvn -B -ntp site:deploy
```

Has a colon `:`, so it invokes Site Plugin's **deploy goal**. **The site must already be created beforehand**.

Conversely:

```bash
mvn -B -ntp site-deploy
```

Has a hyphen `-`, so it runs the **`site-deploy` phase** of the site lifecycle:

```text
pre-site
    |
site          -> site:site creates target/site
    |
post-site
    |
site-deploy   -> site:deploy pushes site to target URL
```

Because a phase includes preceding phases, `mvn site-deploy` is the **generate-and-publish** choice.

### One Invocation Yet Still Two Actions

```bash
mvn -B -ntp site site:deploy
```

This command invokes the **`site` phase** then the **`site:deploy` goal** in order. It makes both steps explicit in one command, though it is not an alternate spelling of the `site-deploy` phase.

**In learning and review:** run `mvn site` and inspect `target/site` first, because publishing commands have external effects. **In CI with approvals and controlled destinations:** you can use `mvn site-deploy` to generate and publish in one pass, while still performing post-deploy checks.

## 9. `project.url`, `distributionManagement.site`, and Maven Repository

A POM can have multiple URLs with **different purposes**:

```xml
<url>https://docs.example.invalid/project/</url>

<distributionManagement>
    <repository>
        <id>artifacts</id>
        <url>https://repo.example.invalid/releases/</url>
    </repository>
    <site>
        <id>docs-production</id>
        <url>scp://docs.example.invalid/var/www/docs/project/</url>
    </site>
</distributionManagement>
```

This is an **illustrative fragment**, not a replacement for the `distributionManagement` block in the demo POM:

- Project-level `<url>`: informational homepage path, potentially used by the renderer when generating links.
- `distributionManagement.repository`: destination for publishing Maven **JAR/WAR/POM** when running `mvn deploy`.
- `distributionManagement.site`: destination for publishing the **HTML website** when running `site:deploy`/`site-deploy`.
- `site.id`: key to look up credentials in `settings.xml`.
- `site.url`: URL to which Site Plugin/Wagon transfers files.

`docs.example.invalid` and `repo.example.invalid` are **illustrative hostnames, not functioning real services**. Remote `scp://` requires an appropriate provider, write permissions on the server, host key verification, and an existing/creatable remote path. Not every Maven installation guarantees support for every URL protocol by default.

**The `https://` case:** a website may be reachable over HTTPS yet not support uploads over Wagon HTTP transport. Do not merely swap `scp` for `https` if the server does not expose a corresponding PUT/WebDAV API. For S3/GitHub Pages/CDNs, you may need a publisher/extension or an entirely different CI workflow taking `target/site` as input.

## 10. Managing Credentials Without Putting Secrets in the POM

When a remote site URL requires authentication, configure credentials in Maven settings, a secrets manager, and controlled environments. `<server><id>` must match `distributionManagement.site.id`.

Example `settings.xml` structure (containing no real secrets):

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <servers>
        <server>
            <id>docs-production</id>
            <username>publisher</username>
        </server>
    </servers>
</settings>
```

This is a **sample explaining ID binding, not complete credentials**. In practice, passwords/SSH keys/tokens must be supplied from a secret store/credential helper or a protected private `settings.xml` per policy, never committed to Git.

Several principles:

- Local `file://` needs **filesystem permissions**, usually no remote credentials.
- `scp://` needs an SSH identity/host key trust and a suitable Wagon provider.
- Do not log plaintext secrets with `-X` or pass passwords directly on the CLI when safer mechanisms exist.
- Grant **production publish** permissions only to jobs on trusted branches/tags, not every Pull Request.
- Review POM and Site descriptor changes in PRs because they can alter the deploy URL or website content.
- Grant least privilege: a credential should only write to the project's site path, never use an admin-level account.

**Do not put sensitive information in Markdown docs**, because it will be converted into public HTML if the website is published.

## 11. Previewing with `site:run` or `site:stage`

### `site:run` — Preview HTTP Server

```bash
mvn -B -ntp site:run
```

Site Plugin has a goal that runs Jetty to preview the site, well-suited while editing documentation. The command can keep the terminal running until you stop it. Read the log for the **actual URL and port**; do not assume a fixed port unless configured.

**No production upload occurs** just because `site:run` runs successfully.

### `site:stage` — Assembling a Local Preview Site Tree

```bash
mvn -B -ntp site
mvn -B -ntp site:stage
```

Site Plugin stages based on the site distribution URL and project hierarchy, creating a preview by default in:

```text
target/staging/
```

You can specify an **absolute path**:

```bash
mvn -B -ntp site:stage -DstagingDirectory=/tmp/maven-site-preview
```

This is still **local filesystem staging**, not publication to production. `site:stage` requires an already-generated site; calling it alone after `clean` without generating may fail.

### `site:stage-deploy` — Publication to Staging, Not Local-Only

Do not confuse `site:stage-deploy` with `site:stage`. The `stage-deploy` goal uses Wagon to transfer to the configured **staging URL**. It has **remote side effects** if the target is remote, and also requires proper permissions/credentials.

A conceptual syntax example:

```bash
mvn site
mvn site:stage-deploy -DstagingSiteURL=scp://staging.example.invalid/var/www/docs-preview/
```

**Do not run verbatim:** placeholder URL and auth/transport are unconfigured. Choose a real authorized staging destination; check the plugin version and `stagingSiteURL` parameter via `site:help -Ddetail=true -Dgoal=stage-deploy` before using it in CI.

## 12. Multi-Module: Why Stage Before Publishing?

Suppose a Maven reactor:

```text
team-platform/
├── pom.xml       # aggregator + parent, packaging=pom
├── api/pom.xml
└── cli/pom.xml
```

Running:

```bash
mvn site
```

normally produces separate sites:

```text
team-platform/target/site/
team-platform/api/target/site/
team-platform/cli/target/site/
```

All three are valid as build files, yet **relative links between modules may be wrong** when opening `api/target/site/index.html` alone. That is not necessarily a report generation bug.

### Use `site:stage` to Check Final Website Layout

```bash
mvn site
mvn site:stage
```

Staging collects the sites according to the layout Maven intends to use on deploy so parent/child links can be checked. This matters because `mvn site` builds each project's site in its own `target/site`, which does not represent the final published structure.

### URL Inheritance and Overwrite Risks

When children inherit the parent's site URL, Maven normally appends the child's `artifactId` to avoid colliding in the same directory:

```text
parent site: /docs/team-platform/
api site:    /docs/team-platform/api/
cli site:    /docs/team-platform/cli/
```

This is the typical pattern when URLs are not overridden. If you manually configure multiple projects to use **the same site URL without subdirectories**, `index.html`, `css/*`, etc. may overwrite one another. For multi-module reactors, inspect the effective site URL and staging tree before publishing.

One technical note: the `site:deploy` goal is not marked **thread-safe** in Site Plugin 3.22.0. Do not rely on `mvn -T 4 site-deploy` expecting safe concurrent uploads; for shared publish paths, run sequentially and verify results.

## 13. Generation and Publishing Should Be Split into Two CI Jobs

A practical website documentation pipeline might be:

```text
Commit/PR
  |
mvn -B -ntp clean verify site
  |
Check target/site/index.html, guide.html, reports, links
  |
Save target/site as CI artifact (with commit SHA)
  |
Stage preview if multi-module
  |
Review + approval + destination allowlist
  |
Trusted branch/tag + publish credentials
  |
mvn site:deploy or a compatible static-site publisher
  |
HTTP GET/permission/cache checks at destination
```

**Note:** `mvn clean verify site` runs Java tests/build and then Site Plugin, whereas `mvn site` alone does not guarantee Surefire/Failsafe passed. If the website includes test/coverage reports, ensure reports are generated first and `<reporting>` has the plugins that actually turn them into HTML pages.

### When Should `mvn site-deploy` Be Used in CI?

When the publisher has read access to source/POM and you want to **generate and publish in one invocation**, `mvn site-deploy` is convenient. However, if CI already QA'd the exact bytes in `target/site` in an earlier job, running `mvn site-deploy` in a different environment may regenerate slightly different content due to Maven/plugins/data/timestamps.

To publish **the exact reviewed output**:

- Store and pass site artifacts between jobs by checksum/commit.
- In the publish job, avoid unintended regeneration; use `site:deploy` on the generated site or a publisher that serves static files directly.
- Validate destination allowlists, upload permissions, directories, and versions.
- After deploy, read an actual file or HTTP endpoint to confirm content version.

### Versioned Docs Releases and Rollback

A risk-mitigating strategy:

```text
docs.example.invalid/team-platform/1.0.0/
docs.example.invalid/team-platform/1.1.0/
docs.example.invalid/team-platform/current/
```

Use versioned destinations and switch the `current` alias only after validation. `site:deploy` itself does not provide **atomic deployment**, versioned rollback, or automatic deletion of all old files. If file transfer fails halfway through, the destination may hold a mix of old and new pages. For production, organizations need staging uploads, atomic switch/symlink/CDN switching, backups, and post-switch checks.

## 14. "Site Built" Differs from "Site Has Fresh Content"

Site Plugin may optimize rendering based on timestamps. If Markdown sources did not change, it might skip regenerating docs even when `pom.xml`, `site.xml`, properties, or resources changed. Thus official docs recommend a clean generation when changes affect links/menus:

```bash
mvn clean site
```

However, **do not** run `mvn clean` **between** generate and deploy. Generate a fresh site and keep it intact until transfer.

Reasons for "site deployed yet content looks stale":

- CI checked out the wrong commit/tag.
- `target/site` held old output and was not cleaned when needed.
- New site output exists, but destination URL points to a different web root path.
- Transfer succeeded, yet CDN/browser cache still serves the old copy.
- A child module deployment wrote to the wrong directory.
- Site Plugin staging/publishing retained old files you assumed would be deleted.
- Links point to another site or an incorrect absolute URL in the descriptor.

**Build success is only an indicator of the build process**, not complete proof that users see the right content.

## 15. Verifying the Website After Publishing

Multi-layer verification is needed:

| Verification layer | Question | Method |
| --- | --- | --- |
| 1. Source | Are docs in the right place and menu `href`s accurate? | Check `src/site/markdown`, `src/site/site.xml` |
| 2. Render | Does `target/site` have proper HTML/assets? | Filesystem check, open in browser, link checker |
| 3. Staging | Is parent/child link layout right? | `site:stage`, preview aggregated tree |
| 4. Transfer | Did files appear at `distributionManagement.site.url`? | Listing/checksum at destination |
| 5. Hosting | Does the HTTP URL return 200, right `Content-Type`, valid TLS? | HTTP GET/headers/browser |
| 6. Freshness | Does documentation version match commit/release? | SHA/version marker, checksum |
| 7. Access | Can authorized users view pages; are internal pages kept private? | AuthZ/security review |
| 8. Cache | Did CDN/browser pick up the fresh copy? | Cache invalidation/URL versioning |

### Local File Verification Commands

Linux/macOS:

```bash
test -f target/site/index.html
test -f target/site/guide.html
grep -n 'Maven Site Boundaries' target/site/index.html
```

Windows PowerShell:

```powershell
Test-Path target\site\index.html
Test-Path target\site\guide.html
Select-String -Path target\site\index.html -Pattern 'Maven Site Boundaries'
```

If using real remote hosting, access the intended URL via browser or HTTP GET after deploy. When verifying `http://`/`https://`, use the **actual public URL of the site**, rather than taking an `scp://` deployment URL and assuming a browser can open it directly.

## 16. Common Errors and Resolutions

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `mvn site` passes, company website unchanged | Only generated locally, did not publish | Use `site:deploy` after review or `site-deploy` phase |
| `mvn site:deploy` finds no site | Not generated yet, or just ran `clean` | Run `mvn site` first, keep `target/site` |
| `mvn site-deploy` unexpectedly uploads docs | Command is a lifecycle phase including deploy | Distinguish `-` and `:`; verify permissions |
| `mvn deploy` succeeds, docs not updated | Publishing Java Maven artifacts | Use Site Plugin, not Maven Deploy Plugin |
| Plugin asks for site URL | Missing `distributionManagement.site.url` | Declare a valid site destination address |
| HTTP 404 despite uploaded files | Wrong web root path/routing/permissions | Check serving config, upload directory, public URL |
| Report does not appear | Plugin only in `build`, not in `reporting` | Declare reporting plugin/`reportSets`, regenerate |
| Guide file exists, no menu link | `site.xml` lacks `item` or wrong `href` | Declare `href="guide.html"`, do not use `guide.md` |
| 404 CSS/images | Wrong resources/relative prefix/skin path | Inspect `src/site/resources`, build/stage/public URL |
| Multi-module links fail locally | Sites in separate module directories | Use `site:stage`/check deployed layout |
| Two modules overwrite each other's index | Same site URL without subdirs | Use inherited URL/`artifactId` path or override |
| Stale site after changing POM/`site.xml` | Incremental generation/cache | `mvn clean site`, verify HTML output |
| `scp://` upload error | Credentials, host key, Wagon provider, or permissions | Check `settings.xml`, protocol/extension, SSH server |
| `site:deploy` succeeds, users see old version | CDN/browser cache or wrong URL | Check cache invalidation/HTTP GET and digest |
| `site:stage-deploy` writes to production by mistake | Wrong staging URL/scope | Check `stagingSiteURL`, server id, and allowlist |
| `site:run` starts server, site not public | It is only a preview | Publish separately if needed |
| Windows `file:///tmp` invalid | Using POSIX path in demo POM | Use `file:///C:/...` and valid Windows directory |
| `mvn site` does not run tests | Separate site lifecycle | Run `mvn verify site`, configure report plugin |
| CI publishes docs from another commit | Passed wrong build artifact/workspace | Pin commit SHA, use checksums |
| CI uses `-T` and deploy fails randomly | Site deploy goal is not thread-safe | Run serially, avoid concurrent writes to same publish path |
| Site report exposes internal info publicly | Project reports contain sensitive URLs/metadata | Review output and restrict public reports |

### Safer Debug Commands Before Deploying

```bash
mvn -version
mvn help:effective-pom
mvn -B -ntp site
mvn -B -ntp site:effective-site
mvn -B -ntp site:stage
mvn -B -ntp site:help -Ddetail=true -Dgoal=deploy
```

`site:effective-site` displays the effective site descriptor/menu after inheritance and interpolation. It **does not upload** site pages.

If you genuinely need to debug transfer:

```bash
mvn -B -ntp -e site:deploy
mvn -B -ntp -X site:deploy
```

**Warning:** the last two commands **perform a publish action**; do not run them against production just to inspect logs. `-X` may print endpoints, local paths, system properties, and sensitive configurations, which must be scrubbed before sharing.

## 17. Self-Check Questions

**Question 1:** `mvn site` produces `target/site/index.html`, so is the site on the Internet yet?

**Answer:** Not yet. It only generates output in the workspace without uploading.

**Question 2:** What is the core difference between `mvn site:deploy` and `mvn site-deploy`?

**Answer:** `site:deploy` is a **plugin goal** that deploys an already-generated site; `site-deploy` is a **lifecycle phase** that runs site generation and then deployment.

**Question 3:** Which command creates only a local preview with the full multi-module layout?

**Answer:** `mvn site` followed by `mvn site:stage`. `stage` does not publish to production.

**Question 4:** Does `mvn site:stage-deploy` necessarily create only local files?

**Answer:** No. It can publish to a staging URL via Wagon, having remote side effects.

**Question 5:** Is configuring `<distributionManagement><site>` enough for `mvn site` to upload automatically?

**Answer:** No. The configuration describes the destination, while the goal/phase determines when upload happens.

**Question 6:** Does `mvn deploy` upload `target/site/index.html` to the website?

**Answer:** Not by default. It uses the default lifecycle for Maven artifacts, distinct from the site lifecycle.

**Question 7:** Does setting a public URL in project-level `<url>` replace `distributionManagement.site.url`?

**Answer:** No. Project URL describes the homepage; site URL is the Wagon deployment location.

**Question 8:** Why is `site:stage` needed for multi-module projects?

**Answer:** Each module's site is built under its own `module/target/site`, so inter-module relative links may be wrong until assembled into the publish hierarchy.

**Question 9:** If `mvn site:deploy` reports success yet the public site returns 404, what should you check?

**Answer:** Compare the destination filesystem with web root/routing, permissions, URL prefix, TLS, and caching; transfer success does not guarantee proper HTTP serving.

**Question 10:** Why should production credentials not be placed in the POM?

**Answer:** The POM resides in source control and can be modified/exposed in PRs. Credentials belong in `settings.xml`/a secret manager and only appear in trusted publish jobs.

## 18. Checklist Before Concluding "Site Has Been Published"

- [ ] Clearly know whether you are **generating**, **staging**, or **publishing**.
- [ ] Do not confuse `mvn site` with `mvn site:deploy`.
- [ ] Do not confuse goal `site:deploy` with phase `site-deploy`.
- [ ] Do not use `mvn deploy` in place of website publishing.
- [ ] Site Plugin/report plugins have pinned versions compatible with Maven/JDK.
- [ ] Docs are under the right `src/site/<format>`, especially Markdown `index`/`guide`.
- [ ] `site.xml` links to valid output HTML, not `.md` sources.
- [ ] Reports are declared in `<reporting>` when needed.
- [ ] Tests/report data are generated before site if website content depends on them.
- [ ] `target/site/index.html` and main pages exist.
- [ ] Layout/menus/encoding/links/assets have been verified.
- [ ] Multi-module project has been staged and inter-module links verified.
- [ ] Do not publish stale output from an old workspace/commit.
- [ ] `distributionManagement.site.url` points only to an authorized destination.
- [ ] No modules/projects overwrite each other at the same site root.
- [ ] Wagon protocol provider/permissions and `settings.xml` server ID match.
- [ ] No secrets placed in POM, docs, or debug logs.
- [ ] Only trusted branches/tags and publish jobs hold credentials.
- [ ] Site has staging/versioned paths/rollback strategy when needed.
- [ ] Post-deploy verified files at the destination.
- [ ] If public site, verified HTTP URL/permissions/cache.
- [ ] Reporting separates **`SITE_GENERATED`** from **`SITE_DEPLOYED_VERIFIED`**.

**Conclusion:** `mvn site` generates the project website under **`target/site`**; `mvn site:deploy` transfers the **already-generated site** to **`distributionManagement.site.url`**; `mvn site-deploy` is a phase of the site lifecycle that **generates and then publishes**. `site:stage` serves local preview tree checking, `site:stage-deploy` can publish to staging, and `mvn deploy` belongs to the default lifecycle for releasing Java artifacts. To declare a website published, you must **verify the destination and the URL accessed by users**, rather than looking only at `BUILD SUCCESS`.

## Official Documentation

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Site Plugin 3.22.0 — Introduction](https://maven.apache.org/plugins/maven-site-plugin/)
- [Apache Maven Site Plugin — Usage: Generating, Deploying and Staging](https://maven.apache.org/plugins/maven-site-plugin/usage.html)
- [Apache Maven Site Plugin — site:site](https://maven.apache.org/plugins/maven-site-plugin/site-mojo.html)
- [Apache Maven Site Plugin — site:deploy](https://maven.apache.org/plugins/maven-site-plugin/deploy-mojo.html)
- [Apache Maven Site Plugin — site:stage](https://maven.apache.org/plugins/maven-site-plugin/stage-mojo.html)
- [Apache Maven Site Plugin — Creating Content](https://maven.apache.org/plugins/maven-site-plugin/examples/creating-content.html)
- [Apache Maven Site Plugin — Site Descriptor](https://maven.apache.org/plugins/maven-site-plugin/examples/sitedescriptor.html)
- [Apache Maven Site Plugin — Configuring Reports](https://maven.apache.org/plugins/maven-site-plugin/examples/configuring-reports.html)
- [Apache Maven — Building Multi-module Sites](https://maven.apache.org/guides/mini/guide-multimodule-site.html)
- [Apache Maven Site Plugin — Inheritance of Site Distribution Management](https://maven.apache.org/plugins/maven-site-plugin/examples/inheritance-site-distribution-management.html)
- [Apache Maven Project Info Reports Plugin](https://maven.apache.org/plugins/maven-project-info-reports-plugin/)

*This guide uses Java 17, Maven 3.9.x, Site Plugin 3.22.0, and Project Info Reports 3.9.0. File-based deployment examples are intended only for authorized local environments; publish commands have not been executed on a real server.*
