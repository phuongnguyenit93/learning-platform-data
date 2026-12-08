# Configuring Project Name, Navigation, and Page Content with Maven Site Plugin

## 1. Overview: A Documentation Website Is a Maven Product

A Maven project can publish a **documentation website** alongside its JAR/WAR and test reports. A site is not written as a standalone HTML file dropped into `target/`: Apache Maven Site Plugin orchestrates site generation from **POM metadata**, the **site descriptor**, and **source content** converted into HTML by Apache Maven Doxia.

Three primary source groups:

1. **`pom.xml`:** project name and description (`name`, `description`, `url`), organization/developer/SCM/license info when present, and Site Plugin and reporting plugin configurations.
2. **`src/site/site.xml`:** site name, theme/skin, banners, breadcrumbs, links, and menus pointing to HTML pages.
3. **`src/site/markdown/`**, `apt/`, `fml/`, `xdoc/`, and `resources/`: authored guides, FAQs, images/CSS, and static files.

The learning goal is to configure names, navigation, and content so they **match**. For example, if a menu says "Usage Guide" with `href="usage.html"`, there must be a `usage.html` page generated from its corresponding source, typically `src/site/markdown/usage.md`.

**Scope:** this lesson uses Maven 3.9.x, Java 17, and a pinned version of Maven Site Plugin (`3.22.0`) for illustration. Theme/appearance and exact report HTML filenames may vary when changing plugin/skin versions; do not blindly apply Site Plugin 2.x examples with the legacy DECORATION schema.

## 2. Three Different Configuration Layers

| Source | Function | Example |
| --- | --- | --- |
| POM `<name>` | Project display name, often the default site title. | `Greeting Service - Demo` |
| POM `<description>` | Project metadata, shown in corresponding reports. | `Maven website for Java 17` |
| POM `<url>` | Intended public web address for the project. | `https://example.org/greeting/` |
| POM `groupId:artifactId:version` | Maven artifact coordinates, **not a menu label**. | `org.example.docs:greeting-site:1.0.0` |
| `site.xml` attribute `site@name` | Custom site title, may differ from POM name. | `Greeting Service Documentation` |
| `site.xml` `body/menu/item` | Navigation label and path. | `Usage Guide → usage.html` |
| `site.xml` `links/breadcrumbs` | General links and navigation hierarchy. | Home → Greeting |
| `site.xml` `skin` | Page rendering template/CSS/theme. | Maven Fluido Skin |
| `src/site/markdown/*.md` | Authored documentation content. | `index.md`, `usage.md` |
| `src/site/resources/*` | Logos, images, CSS/static assets. | `images/greeting.svg` |
| POM `reporting/plugins` | Reports auto-generated from the Maven project. | Summary, dependency info |
| `target/site` | **Generated** HTML/asset output, not source. | `index.html` |

**Do not confuse:** changing `<name>` does not change `artifactId`; changing `site@name` does not change Markdown filenames; changing `item@name` does not change `href`; `project.url` is not by default where Maven deploys the site.

## 3. Structure of a Project with Documentation and Java Code

The hands-on project has a complete POM, Java source, site descriptor, and four Markdown pages:

~~~text
greeting-site/
├── pom.xml
└── src/
    ├── main/java/org/example/docs/Main.java
    └── site/
        ├── site.xml
        ├── markdown/
        │   ├── index.md
        │   ├── usage.md
        │   ├── architecture.md
        │   └── faq.md
        └── resources/
            └── images/greeting.svg
~~~

After running `mvn site`, typical key outputs are:

~~~text
target/site/
├── index.html
├── usage.html
├── architecture.html
├── faq.html
├── images/greeting.svg
├── css/
└── ... other assets and reports ...
~~~

**Processing flow:**

~~~text
pom.xml metadata + reporting
src/site/site.xml (title, menu, skin)
src/site/markdown/*.md (Doxia source)
src/site/resources/** (static assets)
            |
            v
      Maven Site Plugin
            |
            v
      target/site/*.html
~~~

Do not edit `target/site/index.html` directly expecting changes to persist: `target/` is build output and will be overwritten on subsequent builds/cleans. To update content, edit the appropriate file under `src/site/` and rebuild.

## 4. Complete POM: Project Name, Site Plugin, and Reporting

File `greeting-site/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.docs</groupId>
    <artifactId>greeting-site</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Greeting Service - Demo</name>
    <description>Maven documentation website for a Java 17 application.</description>
    <url>https://example.org/greeting/</url>

    <organization>
        <name>Example Documentation Team</name>
        <url>https://example.org/</url>
    </organization>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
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
                        <id>project-overview</id>
                        <reports>
                            <report>summary</report>
                            <report>dependency-info</report>
                            <report>plugins</report>
                        </reports>
                    </reportSet>
                </reportSets>
            </plugin>
        </plugins>
    </reporting>
</project>
~~~

This POM is a **complete file**, independent of any external corporate parent or BOM. The namespace `org.example.docs` is fictional and does not represent an artifact on Maven Central. The URL `https://example.org/greeting/` is a documentation-reserved example domain, **not a deployed website**; the local website builds fine even if that URL serves no content.

Meaning:

- `groupId/artifactId/version` is the Maven artifact identity. `<name>` is metadata and does not affect GAV.
- `<description>` and `<organization>` populate project info and relevant reports, without replacing authored Markdown content.
- `maven.compiler.release=17` requires a compatible JDK toolchain; it does not install a JDK.
- `maven-site-plugin:3.22.0` has its version pinned in `build/plugins` so site generation does not unexpectedly change plugin versions.
- `maven-project-info-reports-plugin:3.9.0` belongs in **`reporting/plugins`** to generate report content.
- `reportSets` chooses three representative reports instead of trying to generate every possible report.
- `project.reporting.outputEncoding=UTF-8` keeps text output preserving Unicode characters when supported by plugins.
- There is no `distributionManagement.site`, so no remote deployment is configured.

In Maven, `reporting` and `build/plugins` **are not synonymous**: reporting plugins generate site report content, whereas build plugin configurations govern Maven goals/lifecycles.

## 5. Site Descriptor: Complete `src/site/site.xml` File

File `greeting-site/src/site/site.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<site xmlns="http://maven.apache.org/SITE/2.1.0"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://maven.apache.org/SITE/2.1.0
        https://maven.apache.org/xsd/site-2.1.0.xsd"
      name="Greeting Service Documentation">

    <bannerLeft href="index.html">
        <image src="images/greeting.svg" alt="Greeting Service"/>
    </bannerLeft>

    <skin>
        <groupId>org.apache.maven.skins</groupId>
        <artifactId>maven-fluido-skin</artifactId>
        <version>2.1.0</version>
    </skin>

    <publishDate position="right"/>
    <version position="left"/>

    <body>
        <breadcrumbs>
            <item name="Example" href="https://example.org/"/>
            <item name="Greeting Service" href="index.html"/>
        </breadcrumbs>

        <links>
            <item name="Apache Maven" href="https://maven.apache.org/"/>
            <item name="Java 17" href="https://docs.oracle.com/en/java/javase/17/"/>
        </links>

        <menu name="Getting Started">
            <item name="Overview" href="index.html"/>
            <item name="Usage Guide" href="usage.html"/>
        </menu>

        <menu name="Reference">
            <item name="Architecture" href="architecture.html"/>
            <item name="FAQ" href="faq.html"/>
        </menu>

        <menu ref="reports"/>
    </body>
</site>
~~~

This is the **complete site descriptor** for the example. The schema uses Maven Site Plugin's site descriptor v2; do not mix legacy `DECORATION` examples into the same XML without reading the migration guide.

### `site@name` and `project.name`

`site@name="Greeting Service Documentation"` **overrides the website title** even though POM `<name>Greeting Service - Demo</name>`. If you omit the `name` attribute in the descriptor, the plugin can use `project.name` as the default site title.

**The two files are not conflicting:** project name and website title serve different display layers. Meanwhile, `artifactId=greeting-site` remains unchanged.

### `bannerLeft` and `skin`

`bannerLeft/image@src` points to the **resource path in the output site**, `images/greeting.svg`, not `src/site/resources/images/greeting.svg`. `skin` determines the template/CSS bundle. Maven Fluido Skin is provided by Maven in the Apache ecosystem; the example pins `2.1.0` for consistency.

### `links`, `breadcrumbs`, `menu`

`links` creates a general link bar; `breadcrumbs` provides the hierarchical trail; `menu` contains navigation items. **Changing the label** `item@name` does not change the URL; `href` must match the generated HTML page.

### Report Menu

`<menu ref="reports"/>` contains no manual links; Maven populates it based on generated reports. When no suitable reports exist or report building fails, do not expect the menu to contain expected items.

## 6. Homepage Markdown File: `index.md`

File `greeting-site/src/site/markdown/index.md`:

~~~markdown
# Greeting Service

Welcome to the **Greeting Service** documentation website.

This project demonstrates a Java 17 program managed with Maven
and a website generated with Maven Site Plugin.

## Getting Started

Read the [Usage Guide](usage.html) to compile and run Java.

## Documentation

- [Architecture](architecture.html)
- [FAQ](faq.html)
- [Apache Maven](https://maven.apache.org/)

## Maven Artifact

Example coordinates: org.example.docs:greeting-site:1.0.0.
~~~

`src/site/markdown/index.md` generates `target/site/index.html`. The H1 heading in the content is the page title, **not synonymous with `site@name`**. The page can have an H1 "Greeting Service", while the browser title contains "Greeting Service Documentation" along with the page title depending on the renderer/skin.

The version line `1.0.0` on the homepage is **static** text in the example. If you bump the version in the POM, Maven **does not automatically find and replace every `1.0.0` string** in Markdown. For dynamic content, an appropriate filtering/templating mechanism is required.

Internal links are written as `usage.html`, `architecture.html`, and `faq.html` because users browse the **generated HTML**, not the repository's `src/site/markdown/*.md`.

## 7. Guide File: `usage.md`

File `greeting-site/src/site/markdown/usage.md`:

~~~markdown
# Usage Guide

The application uses **JDK 17+** and Maven 3.9.x.

## Compilation

In the directory containing pom.xml, execute
`mvn -B -ntp clean verify`.

## Running the Program

After Maven compiles successfully, execute
`java -cp target/classes org.example.docs.Main`.

The program prints: **Greeting site demo ready**.

## Viewing the Documentation Website

Execute `mvn -B -ntp site`, then open `target/site/index.html`.

Return to [Home](index.html) or read [Architecture](architecture.html).
~~~

The ``...`` inside the example snippet will be replaced with backticks when creating the final Markdown for the Knowledge lesson; this is valid inline code syntax in `usage.md` and Doxia renders it as code spans. To avoid confusion with the displayed source file, **copy the exact content inside the Markdown block**; do not copy the outer `~~~markdown` fences.

The `mvn clean verify` command is for Java build/test, while `mvn site` builds documentation. The two workflows complement each other.

## 8. Architecture File: `architecture.md`

File `greeting-site/src/site/markdown/architecture.md`:

~~~markdown
# Architecture

The project has two outputs: a Java JAR and a documentation website.

## Responsibility Structure

- **pom.xml**: Maven GAV, Java release, plugins, project metadata.
- **Main.java**: simple Java program.
- **site.xml**: site title, skin, links, breadcrumbs, menus.
- **src/site/markdown/**: authored page content.
- **src/site/resources/**: static website assets.
- **target/site/**: HTML and reports generated by Maven.

## Documentation Build Flow

1. Maven loads the POM and site descriptor.
2. Doxia parses the Markdown files.
3. The skin renders HTML with menus and shared layout.
4. Reporting plugins add reports per POM configuration.

Read the [Usage Guide](usage.html) or return to [Home](index.html).
~~~

A real architecture page may include diagrams, constraints, design decisions, API dependency graphs, and links to source code. Do not write credentials, private configurations, or company secrets into a site that may be published publicly.

## 9. FAQ File: `faq.md`

File `greeting-site/src/site/markdown/faq.md`:

~~~markdown
# FAQ

## Do I need to run Maven Site to compile Java?

No. Use `mvn clean verify` or the appropriate phase to build Java.

## Why does the menu appear but clicking a link fails to open?

Check whether `href` in site.xml matches the generated HTML file
in `target/site`.

## Does changing project.name change artifactId?

No. The project name is metadata; artifactId is a Maven coordinate.

## Can I preview the website locally before publishing?

Yes. Run `mvn site`, then open `target/site/index.html`.
For multi-module projects, use `site:stage` when checking cross-module links.

[Home](index.html)
~~~

FAQs can use FML (`src/site/fml/faq.fml`) if a team wants Doxia's dedicated Q&A format, though Markdown suffices for the demo. **Do not create both a Markdown FAQ and an FML FAQ if both generate `faq.html`**, as the outputs may collide/overwrite each other.

## 10. SVG Logo and Static Resources

File `greeting-site/src/site/resources/images/greeting.svg`:

~~~xml
<svg xmlns="http://www.w3.org/2000/svg"
     viewBox="0 0 420 84" width="420" height="84"
     role="img" aria-label="Greeting Service">
    <rect x="2" y="2" width="416" height="80" rx="12" fill="#14365D"/>
    <text x="22" y="54" font-size="31"
          font-family="Arial, sans-serif" font-weight="bold"
          fill="#FFFFFF">Greeting Service</text>
</svg>
~~~

Maven Site Plugin copies the static resource file to `target/site/images/greeting.svg`. In `site.xml`, the banner points to `images/greeting.svg`, which is the **path in the generated website**.

You can also use `src/site/resources/css/site.css` for custom styles per Maven Site Plugin documentation. Be cautious with skin CSS selectors and the risk of degrading accessibility. In the demo, custom CSS is unnecessary; pin the skin version to reduce differences across builds.

The logo in the example is a self-created vector graphic using SVG markup, not downloaded from the Internet. If using a real company logo, verify brand permissions and ensure the logo file is copied to hosting; do not point to an absolute path on a developer's machine.

## 11. Java Source for Independent Maven Build Verification

File `greeting-site/src/main/java/org/example/docs/Main.java`:

~~~java
package org.example.docs;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Greeting site demo ready");
    }
}
~~~

This is a complete Java 17 program with no libraries outside the JDK. Run:

~~~bash
mvn -B -ntp clean verify
java -cp target/classes org.example.docs.Main
~~~

**Exact stdout of the Java command alone:**

~~~text
Greeting site demo ready
~~~

The Maven build has its own log; do not present that single Java output line as the entire stdout of `mvn clean verify`.

The program has no Java `Main-Class` written into the JAR manifest, so do **not** use `java -jar target/greeting-site-1.0.0.jar` as an equivalent test. `java -cp target/classes` invokes the fully qualified `Main` directly.

## 12. Generating the Website and Verifying Output Files

At the project root:

~~~bash
mvn -B -ntp site
~~~

When Site Plugin/reporting/skin dependencies resolve successfully, these key files appear:

~~~text
target/site/index.html
target/site/usage.html
target/site/architecture.html
target/site/faq.html
target/site/images/greeting.svg
~~~

Some reports may output additional HTML pages such as `summary.html`, `dependency-info.html`, and `plugins.html` depending on the reporting plugin/version. The output also includes skin CSS, images, and JS assets. The list above only describes key results.

To verify both code and documentation:

~~~bash
mvn -B -ntp clean verify
mvn -B -ntp site
~~~

**Distinguish lifecycles:** `mvn site` generates the website; do not treat it as a replacement for `mvn verify`. `mvn package` also does not generate full site documentation by default.

Open `target/site/index.html` in a browser and click each menu item. For single-module static pages, local preview is usually enough to inspect navigation. If `file://` restricts asset loading, use a permitted local HTTP server to preview. Multi-module projects require checking the staged layout, because individual `target/site` folders do not match the deployed tree.

## 13. Example `href` Map

| Button/label | `href` | Target that must exist |
| --- | --- | --- |
| Banner image | `images/greeting.svg` | `target/site/images/greeting.svg` |
| Breadcrumb `Greeting Service` | `index.html` | `target/site/index.html` |
| Menu "Overview" | `index.html` | `target/site/index.html` |
| Menu "Usage Guide" | `usage.html` | `target/site/usage.html` |
| Menu "Architecture" | `architecture.html` | `target/site/architecture.html` |
| Menu "FAQ" | `faq.html` | `target/site/faq.html` |
| Menu `ref="reports"` | generated by plugin | actual generated report HTML |
| Bar "Apache Maven" | `https://maven.apache.org/` | external website |

Changing `item name="FAQ"` to `item name="Help"` **does not require renaming `faq.md`**. It only changes the display label.

Conversely, renaming source `usage.md` to `how-to.md` leads to output `how-to.html`, so menus/hyperlinks still pointing to `usage.html` will break unless updated or redirected. This is a form of **documentation URL compatibility** that should be reviewed like API paths.

## 14. Links, Breadcrumbs, Menus, and Preset Reports

Four components with distinct positions and purposes:

~~~xml
<body>
    <breadcrumbs>
        <item name="Home" href="https://example.org/"/>
        <item name="Greeting" href="index.html"/>
    </breadcrumbs>

    <links>
        <item name="Apache Maven" href="https://maven.apache.org/"/>
    </links>

    <menu name="Getting Started">
        <item name="Overview" href="index.html"/>
        <item name="Guide" href="usage.html"/>
    </menu>

    <menu ref="reports"/>
</body>
~~~

This is a **snippet inside `site.xml`**, not standalone XML. With a supporting skin:

- `breadcrumbs` shows the project/site hierarchy position.
- `links` shows general links, typically near the banner.
- `menu` contains navigation groups, typically sidebar or topbar depending on skin config.
- `menu ref="reports"` generates a menu for reports that were produced.

Some preset menu refs:

~~~xml
<menu ref="reports"/>
<menu ref="parent"/>
<menu ref="modules"/>
~~~

`reports` links to reporting output; `parent` links to the parent site; `modules` is for child module site links when applicable. Legacy menu syntaxes like `${reports}`/`${modules}`/`${parent}` are marked deprecated in Site Plugin docs; prefer `ref` for new sites.

**Be careful:** `<menu ref="modules"/>` does not declare Maven reactor modules. `<modules><module>...</module></modules>` in the POM does that.

## 15. Reporting: Why Must It Be Configured in the POM?

Maven Project Info Reports Plugin has goals such as project summary, dependencies, dependency-info, licenses, SCM, plugins, and modules. They read the Maven project metadata/dependency model and generate HTML reports.

Example plugin in `<reporting>`:

~~~xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-project-info-reports-plugin</artifactId>
            <version>3.9.0</version>
            <reportSets>
                <reportSet>
                    <id>project-overview</id>
                    <reports>
                        <report>summary</report>
                        <report>dependency-info</report>
                        <report>plugins</report>
                    </reports>
                </reportSet>
            </reportSets>
        </plugin>
    </plugins>
</reporting>
~~~

This snippet matches the reporting section of the sample POM:

- `summary` is the overview report of project metadata.
- `dependency-info` provides dependency coordinate snippets for consumers.
- `plugins` shows the Maven build plugins used.

Bring report links into navigation with `<menu ref="reports"/>`. **Adding the menu alone does not make every target report exist**: you must have the reporting plugin, selected goals, successful plugin execution, and HTML output.

If the "Project Reports" menu is missing, inspect the module's effective POM, plugin version, `reportSets`, and Maven Site logs; do not manually enter `href="summary.html"` for a file that has not been generated.

## 16. Choosing Markdown, APT, FML, or XDoc?

Maven Doxia can read multiple markup languages; common source directories:

| Source | Purpose | Output |
| --- | --- | --- |
| `src/site/markdown/usage.md` | Modern guide documentation. | `usage.html` |
| `src/site/apt/legacy.apt` | Legacy Almost Plain Text documentation. | `legacy.html` |
| `src/site/fml/general.fml` | FML-formatted FAQ. | `general.html` |
| `src/site/xdoc/reference.xml` | XDoc/XML documentation. | `reference.html` |
| `src/site/resources/images/diagram.png` | Static asset bypassing markup conversion. | `images/diagram.png` |

Markdown is supported in modern Maven Site Plugin generations (since 3.3 per documentation). However, the parser **is not automatically equivalent to every GitHub-Flavored Markdown extension**, MDX/JSX, or Mermaid: verify against your Doxia/plugin version and add supported extensions when needed.

If two source files in different formats produce the **same target HTML filename**, a collision can occur. Therefore, do not create both `markdown/faq.md` and `fml/faq.fml` if both map to `faq.html`.

Markdown sources and media should be in version control; the final HTML in `target/site` can be saved as a CI artifact, not as the source of truth.

## 17. `site.xml` Is Not `sitemap.xml` or a Web Server Config

These three all involve "site" or "map" concepts but do not share roles:

- `src/site/site.xml`: **Maven Site Descriptor**, where site title, menus, links, breadcrumbs, and skin are configured.
- `sitemap.xml`: URL map for search engines/crawlers if the project publishes according to that standard.
- Nginx/Apache HTTP Server config: configuration for serving the website in a deployment environment, **outside the direct scope of Site Plugin**.

`mvn site` does not need to run a web server to output local HTML. Nor does it automatically generate `sitemap.xml` by default across all plugin versions. If a team needs a sitemap/SEO, configure an appropriate plugin or deployment pipeline after determining requirements; do not mistakenly place an XML sitemap at `src/site/site.xml`.

## 18. Skin, Banner, and Appearance Customization

A `skin` is a template/CSS/resources artifact. Example:

~~~xml
<skin>
    <groupId>org.apache.maven.skins</groupId>
    <artifactId>maven-fluido-skin</artifactId>
    <version>2.1.0</version>
</skin>
~~~

Pinning the skin version helps reduce unexpected changes in site output. If no skin is declared, Maven Site Plugin uses a default skin, though its exact appearance/version depends on the plugin and environment.

Some skins like Fluido have custom settings:

~~~xml
<custom>
    <fluidoSkin>
        <topBarEnabled>true</topBarEnabled>
        <sideBarEnabled>true</sideBarEnabled>
    </fluidoSkin>
</custom>
~~~

This is an **optional snippet** in the site descriptor, not part of the full demo `site.xml`. Other skins may not understand these properties; therefore, check the documentation for the chosen skin and inspect browser output. URLs in banners and `img src` must be valid relative paths or real HTTPS remote URLs.

When you want to change a color or font, use `src/site/resources/css/site.css` or supported skin settings; do not edit `target/site/css/*` directly because the output will be regenerated.

## 19. Website Name and Displayed Project Version

The descriptor has:

~~~xml
<publishDate position="right"/>
<version position="left"/>
~~~

`publishDate` and `version` allow displaying date and project version information per the renderer/skin. These are **display metadata**, not a release tag or certificate of a published artifact.

If you want to hide the build date to reduce output churn, the docs describe:

~~~xml
<publishDate position="none"/>
~~~

Depending on your goal, choose to display or hide it, then verify with the actual skin. If the website needs to guarantee provenance, record the source SHA/build ID in release records; merely displaying `version=1.0.0` does not prove which commit generated the files.

**Independent:** changing the Maven artifact version from `1.0.0` to `1.1.0` can update the version in the site header, whereas authored Markdown containing literal "1.0.0" will not change automatically unless you edit the text or enable filtering/templating.

## 20. Property Interpolation and Velocity Templates in Content

`site.xml` supports Maven expressions such as:

~~~text
${project.name}
${project.version}
${project.organization.name}
~~~

according to Site Descriptor interpolation rules. However, an ordinary Markdown file containing:

~~~text
Version: ${project.version}
~~~

**is not guaranteed by default** to substitute the value in every project/plugin config. To inject dynamic values into content, consult **Filtering Content** and templating in Maven Site Plugin.

With Velocity-based `.vm` content, there is a trap: Velocity treats `##` as a single-line comment, whereas Markdown uses `##` for level-two headings. Thus, Markdown templates like `.md.vm` require escaping or a compatible mechanism per Doxia/Velocity docs; otherwise headings may disappear from the HTML.

**Safe approach:** use templates/filtering only when truly needed, inspect the HTML output, and keep static pages as plain Markdown. Do not mix Maven/Velocity syntax without testing.

## 21. Generating, Staging, and Deploying a Site Are Three Separate Operations

- `mvn site`: generates the local site (by default under `target/site`).
- `site:stage`: places site output into a **staging tree** to verify layout/links according to the distribution structure, especially for multi-module projects.
- `site:deploy` or the `site-deploy` lifecycle: publishes the site to the `distributionManagement.site` destination with an appropriate protocol/auth.

**Illustrative-only** configuration example for a remote site:

~~~xml
<distributionManagement>
    <site>
        <id>project-docs</id>
        <url>scp://docs.example.org/var/www/greeting/</url>
    </site>
</distributionManagement>
~~~

`docs.example.org` is a documentation placeholder domain, not an authorized host in this lesson. `project.url` is the intended public address, not a publish command, and does not replace `distributionManagement.site`. Credentials normally belong in Maven settings/CI secret stores; **never hardcode passwords into the POM**.

**Do not run deploy against an unauthorized remote site.** The demo lesson only requires local generation and reading HTML. For GitHub Pages/SCM-based hosting, you can use Maven SCM Publish Plugin or a dedicated CI deployment; Maven Site Plugin does not automatically configure GitHub Pages merely because `<url>` points to GitHub.

## 22. Multi-Module Sites and Parent/Child Links

A Maven reactor has:

~~~text
my-project/
├── pom.xml                  (packaging=pom; aggregator)
├── api/pom.xml
└── cli/pom.xml
~~~

After `mvn site` from the root, modules usually have separate site outputs:

~~~text
my-project/target/site/
my-project/api/target/site/
my-project/cli/target/site/
~~~

These **local** paths differ from the **deployed multi-module tree**, so links from the parent site to child module sites may not work when opening individual `target/site` files alone.

Common preset menus in the site descriptor when appropriate:

~~~xml
<menu ref="parent"/>
<menu ref="modules"/>
~~~

They support navigation based on project relationships; **they do not create reactor modules**. Which modules exist is defined by `<modules>` in the POM. Apache Maven recommends using `site:stage` to verify the tree and cross-module links before deploying.

When building multi-module sites, consider making the parent content a product overview while child sites hold module-specific API/CLI documentation. Dependency/reporting outputs in each child are also that module's reports, not always identical to the root report.

## 23. Inheriting the Site Descriptor from a Parent POM

The site descriptor follows Maven site model inheritance, with menu merge rules separate from POM dependencies.

In Maven 3, if a child needs the site descriptor of an **installed/deployed parent POM**, you need to **attach the descriptor** to the parent artifact when appropriate. Maven documentation specifies the `site:attach-descriptor` goal; this is no longer triggered automatically in the Maven 3 lifecycle for every `pom`-packaged parent.

Example configuration snippet in a parent project:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-site-plugin</artifactId>
    <version>3.22.0</version>
    <executions>
        <execution>
            <id>attach-site-descriptor</id>
            <goals>
                <goal>attach-descriptor</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

This is **not a complete POM**, and is unnecessary in the single-module demo. When using a parent/shared site descriptor:

1. Ensure the child's `<parent>` points to the correct parent GAV.
2. Ensure the parent descriptor is attached/resolved properly in the build/repository context.
3. Check that `links` and `breadcrumbs` are inherited/accumulated according to rules.
4. For menus, attributes `inherit="top"`/`inherit="bottom"` exist for inherited menu placement per multi-module site docs.
5. Use `site:effective-site` to inspect the final descriptor after interpolation/inheritance.
6. Stage sites to verify parent/child `href`s in the right deployed layout.

Do not assume an aggregator using `<modules>` is the parent of every child; inheritance occurs only when a child explicitly specifies the appropriate `<parent>`.

## 24. Checking the Site Title with `help:evaluate` and `effective-site`

Two commands inspect two different layers:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.1:evaluate -Dexpression=project.name -q -DforceStdout
mvn -B -ntp org.apache.maven.plugins:maven-site-plugin:3.22.0:effective-site
~~~

The Help Plugin command on the demo project returns the Maven model value:

~~~text
Greeting Service - Demo
~~~

While the descriptor has the title:

~~~text
Greeting Service Documentation
~~~

They differ **intentionally**. The `site:effective-site` goal provides the effective descriptor (after inheritance/interpolation) to check the menu/skin/site name received by the renderer, which is especially useful with parents and multiple modules.

Do not try to "fix" the difference between the two names by changing the project's GAV.

## 25. Site Testing and Accessibility

A successfully generated site does not guarantee good navigation or safety to publish. Verify:

- **Existence** of `index.html`, `usage.html`, `architecture.html`, `faq.html`.
- **Correct target links** in menus, breadcrumbs, links, and across Markdown pages.
- **Asset paths** such as `images/greeting.svg` actually present in output.
- **Unicode/UTF-8 characters** displaying Vietnamese text properly.
- **Alt text** on images, clear H1/H2 headings, descriptive labels.
- **Contrast, keyboard focus, responsive layout** with the skin version in use.
- **Public information limits**: do not publish secret configs, private issue links, credentials, or sensitive reports.
- **Correct module reports** when building multiple modules.
- **No broken external links** caused by changed URLs or inaccessible test environments.
- **Version/provenance** managed separately from static pages.

A website generated from Markdown/POM does not automatically meet all accessibility or link integrity standards. For important docs, add a link checker/HTML tests and manually verify in a browser.

## 26. CI Workflow: Build and Archive the Site Without Auto-Publishing

An **illustrative** GitHub Actions workflow:

~~~yaml
name: Verify Maven Site
on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Verify Java build
        run: mvn -B -ntp clean verify
      - name: Generate site
        run: mvn -B -ntp site
      - name: Verify essential pages
        run: |
          test -f target/site/index.html
          test -f target/site/usage.html
          test -f target/site/architecture.html
          test -f target/site/faq.html
      - name: Upload docs artifact
        uses: actions/upload-artifact@v4
        with:
          name: greeting-site
          path: target/site/
~~~

This workflow only verifies a few files and uploads a **CI artifact for review**; it does not deploy a production website. The `test -f` commands work on an Ubuntu runner. In production, pin the Maven distribution via a committed Maven Wrapper or CI toolchain policy; the current example has not created `mvnw`, so do not assume that file exists.

To publish, add a separate step with approval, hosting permissions, branch protection, and link/security checks; do not promote `mvn site` into a deployment operation on its own.

## 27. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Site name differs from POM `<name>`. | `site@name` overrode it. | Check `site.xml` and `effective-site`. |
| Changed POM name, but browser title did not change. | Site has its own name, or site was not rebuilt. | Check descriptor and re-run `mvn site`. |
| Menu does not appear as expected. | Wrong `site.xml` path/schema, skin renders differently. | Check `src/site/site.xml`, logs, and browser. |
| Menu points to 404. | `item@href` does not match generated HTML. | Compare `href` with `target/site`. |
| Wrote `usage.md` in `src/main/resources` but no webpage. | Placed in wrong source directory. | Use `src/site/markdown/usage.md`. |
| Logo is missing. | Missing `resources/images` file or wrong banner `src`. | Compare `target/site/images` output and `image@src`. |
| `menu ref="reports"` is empty. | Reporting goal did not run/produce output. | Check `<reporting>`, logs, `reportSets`. |
| Markdown source has H1, but output page loses heading. | Using Velocity template `.vm` where `##` is treated as comment. | Escape per docs or use plain Markdown. |
| `${project.version}` appears literally on the page. | Site filtering/templating not enabled. | Choose the right mechanism; do not assume every property auto-renders. |
| Parent/child links break when opening local HTML. | Local multi-module output tree differs from deployed layout. | Stage the site before checking. |
| Child does not receive parent menu/skin. | Descriptor not attached/resolved or different menu inheritance config. | Check `site:attach-descriptor`, `effective-site`. |
| `mvn package` does not generate docs. | Site lifecycle is separate from default lifecycle. | Run `mvn site`. |
| `mvn site` passes, but Java integration tests have not passed. | Site generation does not replace `verify`. | Run two separate quality gates. |
| Local site is right, but remote does not publish. | Missing `distributionManagement.site`/credentials/protocol. | Configure with admin permissions; do not rely on `project.url`. |
| Page with Vietnamese diacritics has garbled font/encoding. | Source and reporting output encodings mismatch. | Check UTF-8 and rendered browser output. |
| 2 source files both output `faq.html`. | Markdown and FML output path collision. | Keep one canonical source per page. |
| Styles change after dependency/plugin upgrade. | Skin/plugin versions unpinned or incompatible. | Pin versions and check visual regression. |

**Debug in order:** `pom.xml` name/url/reporting → `src/site/site.xml` name/menu/href → `src/site/markdown/*` → `mvn site` logs → `target/site` → reports and skin → browser/stage preview.

## 28. Project Review Checklist

- [ ] POM `name/description/url` are intentional, not confused with GAV.
- [ ] Site title `site@name` is intentionally set or left to use POM name.
- [ ] Descriptor uses appropriate namespace/schema and well-formed XML.
- [ ] Skin and Site Plugin have compatible, pinned versions.
- [ ] All menu labels are meaningful and `href`s point to valid output HTML.
- [ ] `links`, `breadcrumbs`, and `menus` are checked independently against the skin.
- [ ] `index.md` has an H1 and links to needed pages.
- [ ] Markdown pages reside in `src/site/markdown/`.
- [ ] No two sources share the same output HTML filename.
- [ ] Logos/images/CSS are under `src/site/resources/`, with paths independent of a dev machine.
- [ ] Reporting goals are properly selected and `menu ref="reports"` has real data.
- [ ] UTF-8 is used and Vietnamese diacritics render accurately.
- [ ] `mvn clean verify` tested code and `mvn site` built docs; the two conditions are not conflated.
- [ ] Links/files in `target/site` have been clicked/checked after build.
- [ ] If multi-module, links have been verified in staging/deployed layout.
- [ ] If using a shared parent site, `attach-descriptor`/inheritance has been checked.
- [ ] Contains no secrets or content not approved for public release.
- [ ] CI archives generated docs for review before deploy.
- [ ] Public `project.url` and deployment target are managed separately.

## 29. Self-Check Questions

1. **Does POM `<name>` change Maven `artifactId`?** No; `name` is metadata, while `artifactId` is an artifact coordinate.
2. **Where does the site name come from?** It can come from POM `project.name` or be overridden via the `name` attribute of `<site>` in `site.xml`.
3. **What is the descriptor path?** `src/site/site.xml` under the default structure.
4. **What file does `src/site/markdown/usage.md` generate?** Typically `target/site/usage.html`.
5. **Does the menu point to `usage.md` or `usage.html`?** The generated HTML page, typically `usage.html`.
6. **Are `links` the same as `breadcrumbs`?** No: general links and hierarchical navigation serve different purposes.
7. **Does `menu ref="reports"` automatically run report plugins?** No; it links to reports that have been generated.
8. **Where are project-info reports configured?** Typically in POM `<reporting><plugins>...`.
9. **Does `skin` change compiled Java classes?** No; a skin is the website's template/CSS.
10. **Does `mvn site` automatically deploy to `project.url`?** No; publishing is a separate workflow.
11. **Why can parent/child links break in local `target/site`?** Because the output directory hierarchy differs from the site tree after stage/deploy.
12. **Why should two source files not both generate `faq.html`?** Outputs can collide or overwrite each other.
13. **How do you inspect the effective descriptor?** Use the `site:effective-site` goal with the appropriate plugin version.
14. **If `faq.md` is renamed to `help.md`, what must be done?** Update `href` and content links/redirect policy.
15. **Does adding `${project.version}` to Markdown automatically render the version?** Not by default; proper filtering/templating is needed.
16. **Does a successful site build prove JUnit/integration tests pass?** No; Java lifecycle quality gates are separate.
17. **How is a logo in `src/site/resources/images` accessed in output?** Via the output path `images/...`.
18. **Why should you not edit HTML in `target/site`?** Because it is generated output and will be overwritten on the next build.

## 30. Official References

- [Apache Maven Site Plugin — Introduction](https://maven.apache.org/plugins/maven-site-plugin/): architecture, lifecycle, and site goals.
- [Apache Maven Site Plugin — Configuring the Site Descriptor](https://maven.apache.org/plugins/maven-site-plugin/examples/sitedescriptor.html): site title, menus, links, breadcrumbs, banners, skin.
- [Apache Maven Site Plugin — Creating Content](https://maven.apache.org/plugins/maven-site-plugin/examples/creating-content.html): Markdown, APT, FML, XDoc, resources.
- [Apache Maven Site Plugin — Configuring Reports](https://maven.apache.org/plugins/maven-site-plugin/examples/configuring-reports.html): `reporting`, `reportSets`, and preset reports menu.
- [Apache Maven Site Plugin — Building a Multi-Module Site](https://maven.apache.org/plugins/maven-site-plugin/examples/multimodule.html): staging/deploy and descriptor inheritance.
- [Apache Maven Site Plugin — Filtering Content](https://maven.apache.org/plugins/maven-site-plugin/examples/filtering.html): property interpolation in pages.
- [Apache Maven — Guide to Creating a Site](https://maven.apache.org/guides/mini/guide-site.html): source structure, site output, and deployment.
- [Apache Maven — Multi-module Sites Guide](https://maven.apache.org/guides/mini/guide-multimodule-site.html): links and `site:stage`.
- [Apache Maven Project Info Reports Plugin](https://maven.apache.org/plugins/maven-project-info-reports-plugin/): reporting goals and metadata.
- [Apache Maven Fluido Skin](https://maven.apache.org/skins/maven-fluido-skin/): themes and options.
- [Apache Maven POM Reference](https://maven.apache.org/pom.html): project name/description/url/reporting/distributionManagement.
- [Apache Maven Site Descriptor Reference](https://maven.apache.org/doxia/doxia-sitetools/doxia-decoration-model/): descriptor schema and XML elements.

**Conclusion:** Website name, navigation tree, and project page content are three independent configuration layers that must stay consistent. Use `pom.xml` to supply Maven metadata and reports, `src/site/site.xml` to choose site title/skin/menus/links/breadcrumbs, and `src/site/markdown/*` to write content. Run `mvn site` to output `target/site`, and check every real URL; with multiple modules, add site staging checks. Never treat `project.url` as a deployment target or treat a pretty HTML page as proof that Java tests ran.
