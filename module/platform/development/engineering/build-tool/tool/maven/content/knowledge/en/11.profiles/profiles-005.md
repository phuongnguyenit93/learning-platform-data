# activeByDefault and the Impact of Other Profiles in the Same POM

## 1. The Problem: Why Does the "Default" Profile Suddenly Lose Effect?

In Maven, a **build profile** is a set of configuration changes applied only when the profile is activated: properties, dependencies, repositories, plugin configuration, plugin executions, build options, and more. One way to activate a profile is by writing `<activeByDefault>true</activeByDefault>` inside `<activation>` of a profile in `pom.xml`.

However, `activeByDefault` **does not mean the profile is always active**. Maven uses it as a fallback configuration: if **no other profile is activated in the same POM**, profiles marked `activeByDefault=true` can take effect. When **another profile in that same POM** is activated explicitly or conditionally, profiles that are only active-by-default in that POM are **automatically deactivated**.

For example, suppose a team defines:

- `local`: default for developers.
- `ci`: explicitly enabled with `-Pci` when running the pipeline.
- `cloud`: automatically enabled when the CLI property `-Dtarget.env=cloud` is present.

If `local` is active-by-default, Maven can behave as follows:

~~~text
No -P, no other trigger
    -> local is active

-Pci
    -> ci is active; local turns off automatically

-Dtarget.env=cloud
    -> cloud is active; local turns off automatically

-Pci -Dtarget.env=cloud
    -> ci and cloud are both active; local turns off automatically

-Plocal,ci
    -> local is explicitly enabled and ci is also active
       (no longer relying solely on local's activeByDefault)
~~~

This behavior is critical when the `local` profile sets a property the team assumes "always exists". When `ci` is enabled, that property can vanish or fall back to the base POM value, changing the build's behavior.

## 2. Correct activeByDefault Syntax in pom.xml

A profile is declared under `<profiles>` in the POM:

~~~xml
<profiles>
    <profile>
        <id>local</id>
        <activation>
            <activeByDefault>true</activeByDefault>
        </activation>
        <properties>
            <demo.mode>local</demo.mode>
        </properties>
    </profile>
</profiles>
~~~

This is a **POM fragment**; it must be placed inside the root `<project>` element of a valid `pom.xml`.

Explanation of each element:

- `<id>local</id>`: profile identifier, used to select it via `-Plocal` or explicitly deactivate it.
- `<activation>`: group of rules determining when Maven selects the profile.
- `<activeByDefault>true</activeByDefault>`: the profile is a default candidate **if no other profile is activated in the same POM**.
- `<properties>`: part of the profile's effect when active. In this example, `demo.mode` is set to `local`.

If `activeByDefault` is omitted, its default value is `false`. Maven does not automatically activate a profile just because it appears first in the file or is named `local`/`default`.

**Distinction from `settings.xml`:** a profile can be activated via `<activeProfiles>` in settings, but that is an **explicit activation**, not the same meaning as `activeByDefault` placed in a POM. How profiles from different sources are resolved should be checked according to the exact "profile container" and Maven version.

## 3. Core Rule: Another Profile in the Same POM Disables activeByDefault

Suppose a single POM contains three profiles:

~~~xml
<profiles>
    <profile>
        <id>local</id>
        <activation>
            <activeByDefault>true</activeByDefault>
        </activation>
        <properties>
            <demo.mode>local</demo.mode>
        </properties>
    </profile>

    <profile>
        <id>ci</id>
        <properties>
            <demo.mode>ci</demo.mode>
        </properties>
    </profile>

    <profile>
        <id>cloud</id>
        <activation>
            <property>
                <name>target.env</name>
                <value>cloud</value>
            </property>
        </activation>
        <properties>
            <demo.mode>cloud</demo.mode>
        </properties>
    </profile>
</profiles>
~~~

This is also a **POM fragment**, not a complete `pom.xml`. We can deduce:

1. `local` is only active-by-default. If no other profile in this POM is active, Maven uses it.
2. `ci` has no `<activation>`; when running `mvn -Pci ...`, it is **explicitly** enabled.
3. `cloud` has property-based activation; when Maven sees `target.env=cloud` from an appropriate source (such as CLI `-Dtarget.env=cloud`), this profile activates automatically.
4. When `ci` or `cloud` is active, `local` is turned off if **it was only enabled via activeByDefault**.
5. If a user re-enables `local` via `-Plocal`, it becomes an **explicitly active** profile and can coexist with `ci` or `cloud`.
6. If both `ci` and `cloud` are active, Maven **merges the effects of both**; there is no rule saying "pick only one profile".

**Important: "same POM" scope.** Profiles in a child POM, parent POM, `settings.xml`, or another module do not inherently have the same mutual-exclusion relationship with an active-by-default profile in any given POM. Analyze activation within the **POM declaring the profile**, then inspect the resulting effective model; do not assume all profiles across the reactor belong to a single mutually exclusive group.

## 4. Table of Activation Scenarios in the Same POM

Using the exact order of the three profiles `local`, `ci`, `cloud` in Section 3, assuming no additional environment or settings activations:

| Command | Effective Profiles in Example POM | Reason |
| --- | --- | --- |
| `mvn verify` | `local` | No other profile active; `local` is chosen by default. |
| `mvn -Pci verify` | `ci` | `ci` is explicitly enabled; `local` auto-offs. |
| `mvn -Dtarget.env=cloud verify` | `cloud` | Property activates `cloud`; `local` auto-offs. |
| `mvn -Pcloud verify` | `cloud` | Explicitly specifies `cloud`, no property trigger needed. |
| `mvn -Pci -Dtarget.env=cloud verify` | `ci` + `cloud` | Both activation sources take effect; `local` auto-offs. |
| `mvn -Plocal,ci verify` | `local` + `ci` | `local` is **explicitly** enabled, not relying solely on default. |
| `mvn -P=-local verify` | None of the three profiles active | Syntax to disable `local`; assuming no other triggers. |
| `mvn -Pci,cloud verify` | `ci` + `cloud` | Activates two profiles via CSV list. |

In the `-P=-local` row, **base properties outside profiles** still exist. "No profile active" does not mean Maven loses the entire `pom.xml` or the Super POM.

In practice, profiles may also be enabled by `settings.xml`, JDK, OS, files, or other properties; therefore, states outside the example must be **verified with tools** rather than guessed from the command alone.

## 5. Complete Runnable Example Using Maven and Java 17

The small example below lets you observe directly how `activeByDefault` is affected: three profiles modify `demo.mode`; Maven filters the expression in a resource during the build; a Java 17 program reads that resource and prints the result.

The project uses compatible Maven 3.9.x, JDK 17+, and pinned versions of the Maven Compiler Plugin and Resources Plugin. No external Java libraries are used.

Directory structure:

~~~text
maven-profile-default-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── org/example/ProfileApp.java
        └── resources/
            └── app.properties
~~~

### 5.1. Complete pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>maven-profile-default-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <demo.mode>base</demo.mode>
    </properties>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
            </resource>
        </resources>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>local</id>
            <activation>
                <activeByDefault>true</activeByDefault>
            </activation>
            <properties>
                <demo.mode>local</demo.mode>
            </properties>
        </profile>

        <profile>
            <id>ci</id>
            <properties>
                <demo.mode>ci</demo.mode>
            </properties>
        </profile>

        <profile>
            <id>cloud</id>
            <activation>
                <property>
                    <name>target.env</name>
                    <value>cloud</value>
                </property>
            </activation>
            <properties>
                <demo.mode>cloud</demo.mode>
            </properties>
        </profile>
    </profiles>
</project>
~~~

In this POM:

- `demo.mode=base` sits in the **base model**, outside any profile. It is the fallback value when `local` is inactive and no other profile reassigns it.
- `local` has `activeByDefault=true` and sets `demo.mode=local` when selected.
- `ci` is activated only explicitly via `-Pci` or an applicable activation source.
- `cloud` has the property condition `target.env=cloud`, requiring no `-Pcloud` when the condition is met.
- All three profiles modify only a single easy-to-observe property; none actually deploy or access a real cloud.

### 5.2. Resource to Filter: app.properties

Create `src/main/resources/app.properties`:

~~~properties
mode=${demo.mode}
~~~

The Maven Resources Plugin with `filtering=true` replaces `${demo.mode}` with the value Maven determines for the build. This is **build-time resource filtering**: the Java program reads the processed file and does not participate in evaluating profiles.

### 5.3. Java Source: ProfileApp.java

Create `src/main/java/org/example/ProfileApp.java`:

~~~java
package org.example;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class ProfileApp {
    private ProfileApp() {
    }

    public static void main(String[] args) throws IOException {
        Properties config = new Properties();
        try (InputStream input =
                     ProfileApp.class.getResourceAsStream("/app.properties")) {
            if (input == null) {
                throw new IllegalStateException("app.properties not found");
            }
            config.load(new InputStreamReader(input, StandardCharsets.UTF_8));
        }
        System.out.println("mode=" + config.getProperty("mode"));
    }
}
~~~

This is a standalone Java class with `main`, matching package name and directory path; it compiles with Java 17 and uses no external libraries.

### 5.4. Scenario A: Only the Default Profile

From the directory containing `pom.xml`:

~~~bash
mvn -B -ntp clean package
java -cp target/classes org.example.ProfileApp
~~~

In an environment with no other activations, the `local` profile is active. **Exact stdout of just the `java` command**:

~~~text
mode=local
~~~

The Maven command produces its own logs; the example does not fix Maven logs because they vary by version/plugin/cache.

### 5.5. Scenario B: Enabling Another Profile with -P

~~~bash
mvn -B -ntp -Pci clean package
java -cp target/classes org.example.ProfileApp
~~~

`ci` is explicitly enabled. Because `local` is only active-by-default, it turns off automatically. `demo.mode` comes from `ci`; stdout of just the Java command:

~~~text
mode=ci
~~~

### 5.6. Scenario C: Enabling Another Profile via Property

~~~bash
mvn -B -ntp -Dtarget.env=cloud clean package
java -cp target/classes org.example.ProfileApp
~~~

`target.env=cloud` satisfies the activation condition for `cloud`; `local` is turned off. Stdout of the Java command:

~~~text
mode=cloud
~~~

Note: the `target.env` property is used to **activate a profile**; it does not turn Maven into a cloud deployment tool. In this example, only resource processing occurs.

### 5.7. Scenario D: Disabling local Without Enabling Another Profile

~~~bash
mvn -B -ntp -P=-local clean package
java -cp target/classes org.example.ProfileApp
~~~

With a Maven version supporting profile deactivation syntax and no other activation sources, `local` is excluded. None of the three profiles supplies `demo.mode`; the base value `base` remains in effect. Java stdout:

~~~text
mode=base
~~~

`-P=-local` is the syntax for deactivating the `local` profile (the form with `=` avoids CLI parsing issues when a value starts with a minus sign). On Bash/Zsh, the `!` prefix can also be used but must be quoted/escaped due to history expansion; `-P=-local` is simpler.

**Why must `clean package` be run before each `java` command?** The application reads `target/classes/app.properties` generated by Maven during the build. If you only change `-P` without rebuilding, Java may continue reading the resource from the previous run, leading to wrong conclusions about the profile.

## 6. Observing Active Profiles: help:active-profiles

Do not guess profiles from XML files when parent POMs, `settings.xml`, or CI are involved. The Maven Help Plugin provides the goal:

~~~bash
mvn help:active-profiles
~~~

Test with the same sample project:

~~~bash
mvn -Pci help:active-profiles
mvn -Dtarget.env=cloud help:active-profiles
mvn -Pci -Dtarget.env=cloud help:active-profiles
mvn -P=-local help:active-profiles
~~~

Without other activation sources, you will see lists corresponding to `ci`, `cloud`, `ci + cloud`, or none of the three example profiles respectively. The Help Plugin may print additional project info, source paths, and logs depending on Maven version, so **do not assert fixed entire stdout**.

To inspect a specific property:

~~~bash
mvn -q -Dexpression=demo.mode -DforceStdout help:evaluate
mvn -q -Pci -Dexpression=demo.mode -DforceStdout help:evaluate
mvn -q -Dtarget.env=cloud -Dexpression=demo.mode -DforceStdout help:evaluate
~~~

With the sample setup, the **evaluated values** are `local`, `ci`, and `cloud` respectively. This is a quick check before running the full lifecycle, though the plugin still needs to be downloaded and Maven must resolve the POM.

Inspect the effective model:

~~~bash
mvn -Pci help:effective-pom
mvn -Dtarget.env=cloud help:effective-pom
~~~

`help:effective-pom` is a useful tool to view properties, plugin executions, repositories, and changes after applying profiles. It does not replace running actual tests: an active profile does not guarantee all plugin goals will succeed.

## 7. When Multiple Profiles in the Same POM Are Active: Does the Later-Enabled One Win?

**You cannot simply use the order in which a user types `-P` to determine precedence.** Maven merges the effects of multiple active profiles; when defining the same scalar value such as a property within the same POM, **the profile declared later in the POM can override the earlier one** for colliding elements.

In the sample POM, the declaration order is:

~~~text
1. local
2. ci
3. cloud
~~~

The following examples assume no `-Ddemo.mode=...` or other override sources.

| Activation Method | Active Profiles | Resulting `demo.mode` | Explanation |
| --- | --- | --- | --- |
| `mvn -Pci,cloud ...` | `ci` + `cloud` | `cloud` | In the POM, `cloud` is declared after `ci`. |
| `mvn -Pcloud,ci ...` | `cloud` + `ci` | `cloud` | Reversing CSV order in `-P` does not reverse POM declaration order. |
| `mvn -Pci -Dtarget.env=cloud ...` | `ci` + `cloud` | `cloud` | `cloud` is activated by property and also sets `demo.mode`. |
| `mvn -Plocal,ci ...` | `local` + `ci` | `ci` | `local` is explicitly enabled, but `ci` appears later in the POM. |
| `mvn -Plocal,cloud ...` | `local` + `cloud` | `cloud` | The colliding value from the later-declared profile applies. |

Example run:

~~~bash
mvn -B -ntp -Pci,cloud clean package
java -cp target/classes org.example.ProfileApp
~~~

Stdout of the Java command, using the exact sample POM:

~~~text
mode=cloud
~~~

**Limitation of the precedence rule:** not everything is "last profile wins everything". Dependency lists, repositories, plugins, executions, and XML configurations have different **merge** rules. One profile may append elements rather than replacing them entirely. When conflicts arise, inspect `help:effective-pom` and observe which goals actually run.

Another case is **multiple profiles with `activeByDefault=true` in the same POM**. If no other profile is activated, they can all be active together. If they override the same property name, their order in the POM affects the outcome. Do not rely on names like `default1`/`default2` to assume only one default profile exists.

## 8. How Do -P and Activation Conditions Differ?

There are several ways a profile becomes active:

| Mechanism | Example | Things to Remember |
| --- | --- | --- |
| `activeByDefault` | `<activeByDefault>true</activeByDefault>` | Fallback when no other profile is active in the same POM. |
| CLI `-P` | `mvn -Pci verify` | Explicitly activates a profile by id. |
| CLI property | `mvn -Dtarget.env=cloud verify` | Works only when a profile has a matching `<activation><property>`. |
| `settings.xml` activeProfiles | `<activeProfiles><activeProfile>ci</activeProfile></activeProfiles>` | Activates a profile via settings and its corresponding id scope. |
| JDK | `<jdk>[17,)</jdk>` | Matches the JDK used by Maven; check version/order in official docs. |
| OS | `<os><family>Windows</family></os>` | Condition depends on the host environment. |
| File | `<file><exists>...` or `<missing>...` | Condition based on file state when the model is built. |

Merely defining a `target.env` property inside `<properties>` of the POM will not make it immediately usable as an activation condition in Maven 3: profile activation happens early, and values used for activation have restrictions on sources and interpolation. In Maven 3, the reliable way to demonstrate property activation is passing `-Dtarget.env=cloud` or using an appropriate system property source; **Maven 4.1 adds cascading activation** between profiles in the same POM, so consult documentation matching your exact version when using newer releases.

If a profile has multiple activation conditions of the same or different types, combination behavior and support depend on the Maven version; do not arbitrarily stack multiple `<property>` tags into one profile assuming Maven supports that syntax.

**Key impact:** `activeByDefault` is not a strategy to "always add common properties" to every profile. When invariants are needed, place shared configuration **outside `<profiles>`** or in parent/pluginManagement; use profiles for environment-varying parts.

## 9. Good POM Design: Put Baseline Outside Profiles, Override Inside Profiles

This pattern is usually easier to maintain if you have both shared and environment-specific configurations.

**Pattern prone to surprises:**

~~~xml
<profiles>
    <profile>
        <id>local</id>
        <activation>
            <activeByDefault>true</activeByDefault>
        </activation>
        <properties>
            <maven.compiler.release>17</maven.compiler.release>
            <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        </properties>
    </profile>
</profiles>
~~~

When running `-Pci` where `ci` is another profile in the same POM, `local` automatically turns off. If `ci` does not redeclare the needed settings, the build can lose the expected Java release/encoding configuration.

**Safer pattern:**

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <demo.mode>base</demo.mode>
</properties>
<profiles>
    <profile>
        <id>local</id>
        <activation>
            <activeByDefault>true</activeByDefault>
        </activation>
        <properties>
            <demo.mode>local</demo.mode>
        </properties>
    </profile>
    <profile>
        <id>ci</id>
        <properties>
            <demo.mode>ci</demo.mode>
        </properties>
    </profile>
</profiles>
~~~

This is an **XML fragment** placed inside `<project>`; it is the design principle applied in the complete POM in Section 5.

- Java release and source encoding are **a baseline always present in the model**, independent of the default profile.
- Profiles only change `demo.mode`, which is data meant to vary.
- When neither `local` nor `ci` is active, `demo.mode=base` remains a valid value.
- When adding a new profile, you are not forced to duplicate every shared property into it.

For critical configurations like code signing, license scanning, or CI policies, do not rely **solely** on an active-by-default profile assuming the task always runs. Place policies in shared configuration or mandatory check steps depending on project requirements.

## 10. Parent POM, Child POM, settings.xml, and Multi-Module Projects

The "same POM" rule becomes even more important in a multi-module build:

~~~text
root/pom.xml                <-- Parent / aggregator POM
├── <profiles>
│   └── parent-default (activeByDefault)
│
├── library/pom.xml         <-- Child POM
│   └── <profiles>
│       ├── local (activeByDefault)
│       └── ci
│
└── service/pom.xml         <-- Another Child POM
    └── <profiles>
        └── service-ci
~~~

**Inheritance** and **aggregation** do not mean profile definitions are copied intact from parent to child:

- Profile definitions are not inherited as monolithic blocks. **The effects of already active profiles** in the parent can be inherited into the child model.
- `local` and `ci` declared in `library/pom.xml` interact under `library`'s **same POM** rule.
- `service-ci` in `service/pom.xml` does not automatically disable `local` in `library/pom.xml` just for being in the same reactor.
- `parent-default` in `root/pom.xml` must be evaluated in the parent context rather than treating activation across all children as a single global switch.
- A profile in `settings.xml` has its own configuration scope. Do not assume every active settings profile automatically turns off active-by-default profiles in all POMs. What must be verified is **which profiles are actually active in the POM containing the default**, along with actual Maven/settings activation mechanics.

From the reactor root, you can inspect the model per module:

~~~bash
mvn -pl :library help:active-profiles
mvn -pl :library help:effective-pom
mvn -pl :service help:active-profiles
~~~

These are **illustrative commands** for an actual project having `library`/`service` modules as in the diagram; they are not commands runnable in the single-module sample project from Section 5.

**Profiles with the same id across multiple POMs** are not automatically the same definition. When using `-Pci` in a reactor, Maven may apply activation wherever matching ids exist; read logs for each module rather than concluding from a single summary line.

## 11. Explicitly Disabling a Profile and Shell Quoting Notes

Maven allows deactivating a profile with the `!` or `-` prefix before the id. A convenient cross-shell form is:

~~~bash
mvn -P=-local help:active-profiles
~~~

In Bash/Zsh, `!` can trigger history expansion, so if you use `!local`, you must **quote or escape** it. Do not blindly copy commands containing `!` from CMD to Bash.

The `-P=-local` syntax is useful when:

1. You want to inspect base POM values without applying the default profile.
2. You need to disable an automatically activated profile while keeping other profiles.
3. You want to test a profile combination without editing `pom.xml`.

If you want to **re-enable the default profile alongside another profile**, use `-Plocal,ci` as in Section 4. The `activeByDefault` flag only controls the **default** state; it does not forbid explicit activation of that profile.

With Maven 4, selecting a **nonexistent** profile id may cause the build to be rejected. Maven 4 documentation provides the `?profile-id` syntax to mark an optional profile. Do not use this syntax haphazardly on Maven 3 or treat missing profiles as valid configuration.

## 12. CI Practice: Select Profiles Explicitly Instead of Relying on Defaults

Example for a sample project with Maven Wrapper and JDK 17 on GitHub Actions:

~~~yaml
name: Verify Maven profiles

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
      - name: Display active profiles
        run: ./mvnw -Pci help:active-profiles
      - name: Build with explicit CI profile
        run: ./mvnw -B -ntp -Pci clean verify
~~~

This illustrative workflow assumes the repository has committed `mvnw`/`mvnw.cmd` and an appropriate Wrapper config. `setup-java` selects the JDK; Maven Wrapper pins the Maven version. `-Pci` determines the desired profile. Because `ci` is active, the `local` active-by-default profile in the same POM is not included.

With property activation:

~~~yaml
- name: Build cloud mode
  run: ./mvnw -B -ntp -Dtarget.env=cloud clean verify
~~~

This command activates `cloud` per the sample POM; it **does not deploy the application to the cloud**. Deployment requires suitable plugins/pipelines and secure credentials.

To avoid developer-machine vs. CI discrepancies:

- Document the profiles executed in docs, scripts, and CI.
- Pin plugin versions in the POM and Maven version via Wrapper if used by the project.
- Avoid placing critical invariant values solely in an active-by-default profile.
- Do not pass secrets via `-Dpassword=...` as they can leak into shell history or CI logs.
- Use `help:active-profiles`/`help:effective-pom` when behavior differs from expectations.

## 13. Common Errors and Diagnostics

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Without `-Pci`, `local` runs fine; with `-Pci`, Java release is missing | Java release was only set in `local` active-by-default, which turned off when `ci` activated in the same POM. | Put shared release outside profiles or add proper config; compare effective POMs. |
| `local` loses effect when passing `-Dtarget.env=cloud` | Property activates another profile `cloud` in the same POM, causing `local` to auto-off. | Run `help:active-profiles` and check `cloud`'s activation. |
| `-Plocal,ci` makes both active | `local` was explicitly selected; no longer relying solely on the default flag. | Verify both profiles in `help:active-profiles`. |
| `-Pci,cloud` and `-Pcloud,ci` yield the same property | Declaration order in the POM outweighs CSV order in `-P` when merging colliding names. | Inspect `pom.xml` and `help:effective-pom`. |
| Two active-by-default profiles both activate | No other profile is activated in that POM, and both are marked default. | Check active profiles list and inspect overlapping configs. |
| Changing `settings.xml` does not affect a module's profile as expected | Profile sources and container scopes differ. | Run `help:active-profiles` per module and check real activations. |
| Running a single module differs from running from the root reactor | Parent, settings, profile activation, or dependency context differs. | Use the same Maven version, options, JDK, and compare effective POMs. |
| Changed `-P` but Java still prints the previous build's mode | Maven Resources Plugin/`package` was not re-run. | Run `clean package` then run Java; inspect `target/classes/app.properties`. |
| `-P!local` fails or drops characters in Bash | `!` can trigger shell history expansion. | Use `-P=-local` or proper shell quoting/escaping. |
| `-Punknown` does not behave as expected | Profile id does not exist or Maven version rules differ. | Check profile/id list; Maven 4 enforces stricter validation. |
| `help:active-profiles` fails to download | Help Plugin is not cached or repository error occurred. | Check Maven/plugin/repository; do not jump to conclusions about activation. |

When investigating errors, follow this order: **identify the POM/module declaring the profile** → **list active profiles** → **identify activation sources** → **read the effective POM** → **run a clean build and inspect results**. This distinguishes activation issues from configuration merge issues or stale `target/` files.

## 14. Checklist for Safe activeByDefault Configuration

- [ ] Profile has a clear `<id>` and concrete purpose.
- [ ] `activeByDefault` is used only for fallback configuration, not for mandatory policies that must run everywhere.
- [ ] Mandatory settings like source encoding, Java release, or baseline plugin versions are placed **outside the default profile** if needed across all environments.
- [ ] Every profile that can be activated in the **same POM** has been reviewed for its effect of disabling the default.
- [ ] If multiple profiles write the same property, declaration order and merge results have been verified.
- [ ] CI invokes `-P` or explicit activation conditions rather than relying on ambiguous default state.
- [ ] `help:active-profiles` and `help:effective-pom` have been checked on the target module/POM.
- [ ] Outputs or tests are re-verified after changing profiles; never draw conclusions from stale `target/` data.
- [ ] For multi-module parent/child setups, profile definitions are distinguished from inherited effects.
- [ ] If users need to disable the default profile, `-P=-profile-id` has been tested on the project's Maven version.

## 15. Self-Check Questions

1. **`local` has `activeByDefault=true`. Running `mvn -Pci verify` with `ci` in the same POM, does `local` remain active?**  
   No, if `local` was only activated by the default flag. Explicitly active `ci` causes `local` to turn off automatically.

2. **Can `local` and `ci` be forced to be active together?**  
   Yes: `mvn -Plocal,ci verify`. Both are explicitly selected. When they write to the same property, merge rules apply rather than just looking at the active list.

3. **When `cloud` is enabled via `-Dtarget.env=cloud`, what happens to `local`?**  
   In the sample POM, `cloud` activates by property and `local` (active-by-default) is turned off.

4. **When no profile is active, do values in `<properties>` outside `<profiles>` disappear?**  
   No. That is the base configuration. In the Section 5 example, `demo.mode=base` remains in effect.

5. **Do `mvn -Pci,cloud` and `mvn -Pcloud,ci` necessarily give opposite precedence?**  
   No. For profiles in the same POM with colliding property names, declaration order inside the POM determines precedence under Maven rules.

6. **Does running `mvn -Ddemo.mode=custom ...` necessarily activate `ci` or `cloud`?**  
   No. It sets a user property, whereas the sample POM profiles have their own conditions: `cloud` requires `target.env=cloud`, and `ci` requires explicit activation. Another property does not activate them.

7. **Why do differences arise when enabling a profile in a child while the default profile lives in the parent?**  
   Because profiles are evaluated within their respective container/POM; profile definitions are not copied verbatim into a single shared list. Check each POM's state and inherited effects.

8. **What is the right way to inspect actual state instead of guessing from profile names?**  
   `mvn help:active-profiles` to see which profiles are active, `mvn help:effective-pom` to inspect final model values, and running build/test commands to confirm behavior.

## 16. Official References

- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html) — sections *Active by default*, *Explicit profile activation*, *Profile Order*, and *Profile Inheritance*.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html) — profiles and `<activeProfiles>` in `settings.xml`.
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html) — POM relationships, parent, and aggregation.
- [Apache Maven Help Plugin — active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html) — listing active profiles.
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html) — inspecting the applied model.
- [Apache Maven Help Plugin — evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html) — inspecting a property after profiles apply.
- [Apache Maven Resources Plugin — filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html) — resource interpolation mechanism used in the example.

**Remember:** `activeByDefault=true` means **default when no other profile is active in the same POM**, not "always on". A profile activated via `-P` or a condition can automatically disable that POM's default profile. When multiple profiles are active simultaneously, Maven merges configurations according to model rules and declaration order. Put shared critical settings outside profiles, and verify with `help:active-profiles` and `help:effective-pom`.
